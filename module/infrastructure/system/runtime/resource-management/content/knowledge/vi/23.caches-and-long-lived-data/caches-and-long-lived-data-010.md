# Thiết kế cache theo tenant và ngăn chiếm dụng ngân sách chung

## Vì sao cache dùng chung cần giới hạn theo tenant?

Trong ứng dụng multi-tenant, nhiều khách hàng dùng chung heap, direct memory, CPU và cache. Cache giảm truy vấn database hoặc gọi downstream, nhưng một tenant có thể tạo nhiều key, lưu value lớn hoặc có traffic nóng bất thường. Nếu cache chỉ có một giới hạn tổng, tenant hoạt động nhiều có thể chiếm phần lớn capacity và đẩy dữ liệu của tenant khác ra ngoài.

Rủi ro có hai mặt:

- **Noisy neighbor**: một tenant chiếm bộ nhớ cache, làm tenant khác hit rate giảm và tăng tải database.
- **Data isolation failure**: key không chứa tenant scope hoặc cache dùng chung value đã gắn authorization context, khiến dữ liệu tenant A có thể được trả cho tenant B.

Thiết kế tốt cần bảo vệ cả correctness lẫn capacity. Tenant identity phải được xác định tin cậy; key phải phân biệt phạm vi dữ liệu; cache phải có global memory budget và tenant quota; admission/eviction cần công bằng; metrics phải cho biết tenant nào đang giữ capacity.

## 1. Phân biệt cache isolation và cache capacity isolation

Hai yêu cầu này liên quan nhưng không thay thế nhau:

| Yêu cầu | Câu hỏi | Cơ chế chính |
|---|---|---|
| Data isolation | Tenant B có thể đọc nhầm value của tenant A không? | Tenant-aware key, authorization scope, invalidation đúng namespace |
| Capacity isolation | Một tenant có thể chiếm hết cache không? | Per-tenant quota, global budget, fair admission/eviction |
| Workload isolation | Một tenant có thể làm cache CPU/loader quá tải không? | Per-tenant concurrency, rate limit, single-flight và load shedding |
| Lifecycle isolation | Dữ liệu của tenant đã bị xóa có còn được giữ không? | Invalidation, TTL, cleanup và chính sách retention |

Chỉ thêm tenantId vào key không giới hạn memory. Chỉ đặt maximumWeight toàn cache không ngăn một tenant chiếm gần hết ngân sách. Cần kết hợp các lớp này.

## 2. Xác định tenant identity đáng tin cậy

Tenant ID dùng cho key và quota phải đến từ authentication/authorization context đã xác minh, không lấy trực tiếp từ query parameter, request header tùy ý hoặc payload chưa kiểm tra.

Luồng xử lý nên là:

1. Xác thực caller.
2. Xác định tenant mà caller được phép truy cập.
3. Tạo một tenant context bất biến cho request.
4. Truyền context đó tới cache service.
5. Cache service tự tạo key và áp dụng quota cho tenant tương ứng.

Không để caller tự truyền một tenantId khác để đọc cache. Nếu người dùng được phép truy cập nhiều tenant, authorization layer phải xác định tenant đang được chọn và kiểm tra quyền trước khi cache lookup.

### 2.1. Tenant scope trong cache key

Một key cache cần bao gồm mọi yếu tố làm thay đổi kết quả:

\[
K=(tenantId, namespace, resourceId, version, locale, authorizationScope)
\]

Không phải cache nào cũng cần đủ các thành phần trên. Chỉ đưa vào những dimension thực sự ảnh hưởng đến value; nhưng nếu bỏ sót tenant hoặc permission scope, cache có thể trả dữ liệu sai người dùng.

Ví dụ:

    record ProductCacheKey(
            String tenantId,
            String productId,
            String locale,
            long catalogVersion) {}

Nếu product data hoàn toàn public và giống nhau giữa tenant, có thể dùng shared namespace có chủ đích. Nếu giá, tồn kho, discount hoặc visibility phụ thuộc tenant, tenant phải nằm trong key hoặc trong một namespace riêng được kiểm soát.

### 2.2. Tránh key collision do nối chuỗi tùy tiện

Không tạo key bằng phép nối chuỗi thiếu delimiter/escaping như tenant + productId. Các cặp giá trị khác nhau có thể tạo cùng một chuỗi. Dùng record/value object có equality rõ ràng hoặc encoding có length-prefix/canonical form.

Không dùng raw user input làm cache namespace không giới hạn. Giới hạn độ dài key, chuẩn hóa định dạng và tránh tạo hàng triệu namespace chỉ từ giá trị tùy ý.

## 3. Thiết lập global memory budget

Cache là một phần của ngân sách runtime, không được phép dùng hết heap hoặc container memory. Trước khi chọn cache limit, trừ ngân sách cho:

- Heap của request, domain object và framework.
- Thread stack, queue và in-flight task.
- Direct buffer, TLS/network buffer và native memory.
- Connection pool, metadata và observability.
- GC headroom, startup burst và biến động traffic.

Ví dụ process có heap tối đa 4 GiB không có nghĩa cache được phép chiếm 4 GiB. Nếu dành 1 GiB cho cache, phần còn lại vẫn phải đủ cho workload và object allocation khác.

### 3.1. Count limit và weight limit

Giới hạn số entry (**maximumSize**) phù hợp khi các value có kích thước tương đối đồng đều. Nếu một entry có thể là 1 KiB còn entry khác là 10 MiB, count limit không phản ánh memory thực tế.

Với value có kích thước khác nhau, dùng weight gần đúng:

\[
W_{cache}=\sum_{e\in entries}weight(e)
\]

Weight có thể ước lượng từ payload bytes, số phần tử hoặc chi phí memory đã đo. Nó không nhất thiết bằng chính xác retained heap size vì còn object header, map node, key, reference, alignment và metadata của cache.

### 3.2. Ví dụ Caffeine giới hạn weight tổng

    Cache<ProductCacheKey, ProductView> cache = Caffeine.newBuilder()
            .maximumWeight(512L * 1024) // 512 MiB nếu một weight unit là 1 KiB
            .weigher((ProductCacheKey key, ProductView value) ->
                    Math.max(1, value.estimatedWeightKiB()))
            .recordStats()
            .build();

Ví dụ đặt giới hạn weight tổng 512 MiB theo hàm ước lượng của ứng dụng, với một weight unit tương đương 1 KiB. Weigher của Caffeine trả về int cho từng entry, còn maximumWeight nhận giới hạn tổng dạng long. **maximumWeight** là guardrail cho toàn cache; Caffeine không tự hiểu tenant và không tự áp quota riêng cho từng tenant. Cần admission layer theo tenant nếu muốn giới hạn noisy neighbor.

estimatedWeightKiB() phải trả weight dương trong miền int; nếu value vượt max entry weight, reject trước khi đưa vào cache. Weight là ước lượng theo đơn vị KiB, không phải phép đo heap chính xác và không thay thế heap profiling.

### 3.3. Dành headroom và giới hạn entry lớn

Một entry đơn lẻ có thể gần bằng toàn bộ cache budget. Đặt **maxEntryWeight** riêng để từ chối value quá lớn hoặc lưu ở object storage thay vì heap cache.

Nếu cache dùng maximumWeight, mỗi entry phải có weight dương và không vượt giới hạn do ứng dụng cho phép. Cần tính cả key và metadata trong ước lượng, đồng thời giữ headroom cho eviction/callback và allocation khi thay entry.

## 4. Phân bổ quota theo tenant

### 4.1. Hard quota và soft quota

Mỗi tenant có thể có:

- **Hard quota**: mức weight tối đa tenant không được vượt.
- **Soft quota**: mục tiêu capacity; tenant có thể mượn shared headroom khi còn dư.
- **Minimum/reserved capacity**: phần được bảo đảm cho tenant quan trọng hoặc workload có SLO.
- **Admission policy**: quyết định cache entry mới hay bỏ qua cache khi quota đầy.

Ví dụ global cache budget 1.000 MiB. Tenant A có hard cap 300 MiB, B 200 MiB, C 100 MiB; 400 MiB còn lại là shared headroom. Tổng hard cap không nhất thiết phải cộng bằng global budget, nhưng mọi reservation thực tế vẫn phải nằm dưới global cap.

### 4.2. Quota theo weight, không chỉ theo số key

Một tenant có 1.000 key nhỏ không nhất thiết tốn hơn tenant có 10 value lớn. Quota nên dựa trên weight ước lượng hoặc byte thực tế nếu có thể.

Có thể bổ sung giới hạn số entry để ngăn key cardinality quá lớn, dù weight nhỏ. Ví dụ mỗi tenant vừa có **maxWeight=100 MiB**, vừa có **maxEntries=100_000**.

### 4.3. Tenant mới và tenant ít hoạt động

Không nên cấp toàn bộ quota ngay khi tenant được tạo nếu tenant chưa có workload. Có thể dùng soft quota động, cấp capacity khi có nhu cầu và thu hồi dần khi idle. Nhưng nếu tenant có SLO cần warm cache, reserved capacity có thể hợp lý.

Đừng để một tenant tạo vô hạn cache instance hoặc partition. Tenant registry cần bounded lifecycle; tenant đã inactive lâu phải giải phóng cache metadata và reservation.

## 5. Các mô hình triển khai cache theo tenant

### 5.1. Một cache chung với tenant-aware key

Tất cả tenant dùng cùng cache object; key chứa tenant ID. Ưu điểm là ít overhead, dễ dùng global eviction và có một nơi đo tổng weight.

Nhược điểm: eviction policy toàn cache không mặc nhiên công bằng theo tenant. Một tenant có traffic lớn có thể tạo nhiều entry và đẩy entry tenant khác ra ngoài, trừ khi admission/quota layer ngăn điều đó.

### 5.2. Một cache riêng cho mỗi tenant

Mỗi tenant có cache instance với maximumWeight riêng. Điều này dễ diễn đạt per-tenant cap và giúp eviction nội bộ tenant.

Nhược điểm: số cache instance, scheduler, stats và metadata tăng theo tenant. Nếu tenant count lớn hoặc không giới hạn, overhead của cache registry có thể trở thành vấn đề. Tổng quota của các cache cũng phải được điều phối dưới global budget.

### 5.3. Partition/shard theo nhóm tenant

Chia tenant vào một số partition cố định. Mỗi partition có cache và weight cap; tenant-aware admission vẫn theo dõi quota riêng bên trong partition.

Ưu điểm là giới hạn số cache instance. Nhược điểm là tenant trong cùng shard có thể tranh capacity của shard nếu chỉ có quota tổng. Cần thêm per-tenant accounting hoặc hashing/placement có kiểm soát.

### 5.4. Chọn mô hình

| Mô hình | Phù hợp khi | Rủi ro chính |
|---|---|---|
| Shared cache + tenant key + admission | Nhiều tenant, muốn giảm object overhead | Cần quota/fairness layer riêng |
| Cache per tenant | Số tenant hữu hạn, quota khác nhau rõ | Nhiều cache instance và tổng budget khó phối hợp |
| Partitioned cache | Tenant nhiều, cần giới hạn số shard | Tenant cùng shard có thể noisy-neighbor |

Không có một mô hình đúng cho mọi hệ thống. Chọn theo tenant count, kích thước value, workload skew, SLO, eviction behavior và chi phí metadata.

## 6. Admission control: quyết định entry nào được cache

Khi tenant chạm quota, cache không nhất thiết phải tiếp tục insert rồi hy vọng eviction toàn cục xử lý công bằng. Admission control có thể từ chối lưu entry mới trong khi vẫn trả kết quả vừa lấy từ source of truth cho caller.

Quy trình đề xuất:

1. Xác định tenant từ context đã xác thực.
2. Tính key và weight ước lượng trước khi insert.
3. Từ chối entry vượt maxEntryWeight.
4. Kiểm tra tenant hard quota và global budget atomically.
5. Nếu đủ capacity, reserve weight rồi publish entry.
6. Nếu không đủ, evict entry của tenant theo policy hoặc bypass cache.
7. Khi entry bị remove/replace/expire, giải phóng reservation đúng một lần.
8. Theo dõi rejected admission, eviction và reservation drift.

### 6.1. Không reserve bằng phép check-then-act rời rạc

Đoạn logic **if (used + weight <= quota) { used += weight; }** không an toàn nếu nhiều thread cùng chạy mà không đồng bộ. Hai request có thể cùng thấy capacity còn rồi cùng insert, làm vượt quota.

Reservation phải atomic bằng lock, CAS loop hoặc coordinator transaction. Tính cả reservation đang chờ publish để các request đồng thời không overcommit.

### 6.2. Pseudocode cho weighted reservation

    reserve(tenant, key, newWeight):
        reject if newWeight <= 0 or newWeight > maxEntryWeight
        lock budget coordinator
            old = accounting[key]
            delta = newWeight - old.weight if old exists else newWeight
            if tenant.used + delta > tenant.hardQuota:
                try evict eligible entries owned by tenant
            if global.used + delta > global.limit:
                try fair eviction from tenants above reserved floor
            if either limit still exceeded:
                unlock and reject cache admission
            reserve delta for tenant and global
            replace accounting[key] with new reservation generation
        unlock
        publish cache entry
        if publish fails or entry is immediately removed:
            release reservation for that generation

Đây là thuật toán khung; implementation cần xử lý race giữa publish, replace và removal callback. Reservation nên gắn generation/token để callback cũ không release nhầm weight của entry mới cùng key.

### 6.3. Xử lý replace và removal callback

Khi value cùng key được thay thế, accounting cũ và mới phải được điều chỉnh như một thao tác logic. Không cộng toàn bộ weight mới mà quên trừ weight cũ; cũng không để callback removal của value cũ trừ nhầm reservation mới.

Một cách an toàn là mỗi entry có reservation token riêng; release chỉ thành công một lần cho đúng token/generation. Nếu cache phát notification removal bất đồng bộ, accounting có thể tạm thời giữ weight cũ lâu hơn và từ chối admission sớm; điều này an toàn hơn việc release quá sớm rồi overcommit.

Nếu yêu cầu quota cứng theo byte, coordinator phải là nguồn sự thật của reservation. **maximumWeight** của cache là guardrail bổ sung, không thay thế coordinator vì cache có thể evict theo policy riêng.

## 7. Fair eviction và tránh noisy neighbor

Eviction toàn cục thường tối ưu hit rate tổng thể, không nhất thiết tối ưu fairness giữa tenant. Tenant có traffic cao có thể liên tục đẩy entry tenant ít hoạt động ra ngoài.

Các policy có thể kết hợp:

- Evict trước từ tenant vượt soft quota.
- Bảo vệ reserved floor của tenant có SLO.
- Giới hạn max share để tenant lớn không chiếm gần toàn bộ global budget.
- Dùng per-tenant LRU/LFU hoặc admission frequency trong partition.
- Giữ shared pool để tenant ít tải có thể mượn capacity chưa dùng.
- Áp dụng priority/weight theo tier dịch vụ nhưng có upper bound.

Không nên giữ reserved capacity quá lớn cho tenant không dùng đến; phần đó làm global utilization thấp. Có thể cho phép borrow shared headroom nhưng thu hồi dần khi tenant khác cần capacity.

### 7.1. Evict theo share thay vì chỉ theo tuổi

Một lựa chọn là xác định tenant nào đang vượt share trước, rồi chọn victim trong tenant đó theo LRU/LFU. Cách này giữ locality nội bộ tenant mà vẫn bảo vệ phần capacity chung.

Khi mọi tenant đều dưới quota nhưng global budget đầy, dùng global policy hoặc shared headroom victim selection. Định nghĩa rõ thứ tự ưu tiên để không có tenant nào bị starvation vô hạn.

### 7.2. Admission frequency và scan pollution

Một batch scan có thể đọc hàng triệu key chỉ một lần và đẩy dữ liệu thường dùng ra khỏi cache. Admission policy có thể yêu cầu key có tần suất/hit evidence nhất định trước khi chiếm cache, hoặc bypass cache cho workload scan/export.

Phân biệt cacheable read với streaming/export. Không cache payload lớn, one-time hoặc tenant-specific data nếu chi phí lưu lớn hơn lợi ích hit rate.

## 8. TTL, TTI và phân tán thời điểm hết hạn

TTL giới hạn tuổi tối đa kể từ lúc ghi; TTI giới hạn khoảng không được truy cập. TTL giúp dữ liệu stale tự hết hạn; TTI giúp dữ liệu ít dùng được thu hồi. Cả hai không thay thế invalidation khi dữ liệu thay đổi và không nhất thiết giải phóng memory chính xác tại millisecond hết hạn.

### 8.1. TTL khác max weight

TTL kiểm soát freshness/lifetime; max weight kiểm soát capacity. Entry có TTL dài vẫn phải chịu eviction khi cache đầy. Entry TTL ngắn vẫn có thể gây memory spike nếu traffic insert nhanh hơn tốc độ expire/cleanup.

### 8.2. TTL jitter

Nếu hàng triệu entry được tạo cùng một đợt với TTL đúng 10 phút, chúng có thể hết hạn gần cùng lúc và tạo load spike lên database/downstream. Có thể thêm jitter:

\[
TTL_{effective}=TTL_{base}-U(0,j),\quad 0<j<TTL_{base}
\]

Trong đó U là giá trị ngẫu nhiên trong khoảng jitter; cách trừ này làm các entry hết hạn rải đều nhưng không vượt freshness deadline gốc. Không áp dụng jitter nếu business yêu cầu một thời điểm hết hạn chính xác; khi đó cần refresh/invalidation chủ động.

### 8.3. Stale-while-revalidate

Với dữ liệu cho phép stale ngắn hạn, có thể trả value cũ trong một cửa sổ và refresh nền. Phải giới hạn refresh concurrency theo tenant/key và không cho nhiều request cùng kích hoạt một lượt tải mới.

Không dùng stale data cho authorization, entitlement, số dư, trạng thái bảo mật hoặc dữ liệu mà stale có thể gây sai nghiệp vụ nghiêm trọng.

## 9. Cache stampede và single-flight theo tenant

Cache miss ở key nóng có thể làm hàng trăm request cùng query database. Single-flight gộp các request cùng key để chỉ một loader chạy, những request còn lại chờ kết quả chung.

Single-flight key phải chứa tenant scope. Nếu bỏ tenant, request tenant B có thể chờ future của tenant A và nhận value sai. Loader cũng phải dùng tenant context đã xác thực.

Giới hạn số loader đồng thời theo tenant và global. Nếu source of truth chậm, không để future map hoặc pending queue tăng vô hạn; đặt timeout, cancellation và cleanup entry khi loader kết thúc.

### 9.1. Negative caching

Cache kết quả “không tồn tại” có thể giảm truy vấn lặp, nhưng cần TTL ngắn và invalidation khi resource được tạo. Negative cache cũng tiêu thụ quota và có thể bị lợi dụng bằng cách gửi nhiều key ngẫu nhiên.

Đặt max entry count/weight, rate limit cho key mới và chỉ cache negative result của namespace được phép. Không cache lỗi tạm thời như timeout database thành “not found”.

## 10. Invalidation và tenant lifecycle

Khi tenant bị disable, xóa dữ liệu hoặc đổi quyền, cache cần có quy trình invalidation rõ:

1. Chặn request mới hoặc cập nhật authorization state.
2. Invalidate namespace/key liên quan.
3. Hủy refresh task/single-flight đang chạy nếu không còn hợp lệ.
4. Giải phóng reservation và tenant metadata sau khi entry được remove.
5. Xác nhận không còn stale value có thể được trả từ replica/local cache.

TTL chỉ là lớp bảo vệ cuối, không phải cơ chế duy nhất để xóa dữ liệu nhạy cảm ngay khi tenant bị thu hồi quyền.

Nếu dùng local cache ở nhiều application replica, invalidation phải lan tới tất cả replica hoặc version key phải khiến entry cũ không thể được truy cập. Event invalidation cần idempotent và có retry/monitoring.

## 11. Ví dụ Caffeine với tenant-aware key và global weight

Ví dụ dưới đây minh họa cache chung có key chứa tenant và giới hạn weight toàn cục:

    record TenantProductKey(String tenantId, String productId, String locale) {}

    Cache<TenantProductKey, ProductView> cache = Caffeine.newBuilder()
            .maximumWeight(512L * 1024 * 1024)
            .weigher((TenantProductKey key, ProductView value) ->
                    Math.max(1, value.estimatedBytes()))
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();

    ProductView findProduct(TenantContext tenant, String productId, String locale) {
        TenantProductKey key = new TenantProductKey(
                tenant.verifiedTenantId(), productId, locale);
        return cache.get(key, ignored -> loadProduct(tenant, productId, locale));
    }

TenantContext.verifiedTenantId() đại diện API lấy tenant đã xác thực; không lấy tenant ID tùy ý từ request. cache.get(key, loader) hỗ trợ atomic loading cho cùng key theo semantics Caffeine, nhưng không giới hạn số loader khác key của cùng tenant.

Ví dụ này mới bảo vệ namespace và global weight. Để ngăn một tenant chiếm ngân sách chung, thêm tenant-aware admission/quota coordinator trước khi publish value hoặc dùng partition có per-tenant maximumWeight và global allocator.

### 11.1. Cấu hình per-tenant cache khi tenant count hữu hạn

Nếu số tenant được kiểm soát và tương đối nhỏ, có thể giữ cache riêng cho từng tenant với maximumWeight riêng. Tổng quota phải được allocator bảo đảm:

\[
\sum_{t=1}^{T}Quota_t\le GlobalCacheBudget
\]

Khi tạo cache mới, allocator cấp quota từ global budget; khi tenant bị retire, đóng/clear cache và trả reservation. Không tạo cache instance vô hạn cho tenant ID bất kỳ.

## 12. Capacity, fairness và workload theo tenant

Cache memory chỉ là một chiều. Tenant có thể tạo cache miss storm, refresh storm hoặc key churn dù weight không cao.

Nên đặt:

- Max cache weight/entries per tenant.
- Max concurrent loader per tenant.
- Max refresh task và pending refresh.
- Rate limit cho key mới hoặc cache miss.
- Max value size và max key length.
- Max tenant count/partition count trong cache registry.
- Global loader concurrency và global refresh budget.

Khi tenant chạm quota, có thể bypass cache và đọc source of truth nếu downstream còn capacity; nếu downstream cũng quá tải, reject hoặc queue bounded. Không biến cache quota rejection thành vô hạn database load.

## 13. Metrics và chẩn đoán cache theo tenant

### 13.1. Global metrics

- Estimated cache weight và maximum weight.
- Entry count và eviction count.
- Hit/miss/load success/load failure.
- Load latency p50/p95/p99.
- Refresh count và refresh failure.
- Cache memory/retained heap estimate.
- Admission rejected và quota reservation failure.
- Pending single-flight/loader count.

### 13.2. Per-tenant metrics

| Metric | Ý nghĩa |
|---|---|
| Tenant estimated weight | Tenant đang chiếm bao nhiêu cache budget |
| Tenant entry count | Cardinality key theo tenant |
| Tenant quota utilization | Tỷ lệ dùng soft/hard quota |
| Admission reject count | Tenant bị từ chối cache entry mới |
| Tenant eviction count | Entry tenant bị evict |
| Tenant hit/miss ratio | Cache hiệu quả với workload tenant |
| Loader concurrency | Số source load đang chạy |
| Refresh queue depth | Backlog refresh của tenant |

Không gắn raw tenant ID làm label metric nếu tenant count lớn hoặc không giới hạn; cardinality cao có thể làm chính hệ thống metrics tốn memory. Dùng tier/segment hoặc top-N reporting, và log tenant ID có kiểm soát khi điều tra.

### 13.3. Dấu hiệu noisy neighbor

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Một tenant chiếm phần lớn weight | Thiếu hard quota/admission | Tenant weight và max share |
| Global eviction cao, hit rate tenant nhỏ giảm | Tenant nóng đẩy tenant khác ra | Fair eviction, reserved floor, partition |
| Miss/load tăng đột biến | Stampede hoặc key churn | Single-flight, key cardinality, loader concurrency |
| Cache weight thấp nhưng heap cao | Weight estimate thiếu overhead hoặc object graph lớn | Heap profiling/retained size |
| Tenant bị quota reject liên tục | Quota nhỏ hoặc workload/value lớn | Phân tích SLO và value size trước khi tăng quota |
| Invalidation xong vẫn trả stale value | Replica chưa nhận event hoặc key version không đổi | Invalidation lag, versioned key, event retry |

## 14. Kiểm thử isolation và quota

Các test cần bao gồm:

1. Tenant A và B dùng cùng resource ID nhưng nhận đúng value theo tenant.
2. Caller không thể đổi tenant ID để đọc namespace khác.
3. Tenant A chạm hard quota nhưng B vẫn có thể cache trong quota của B.
4. Nhiều thread cùng reserve không làm vượt global hoặc tenant quota.
5. Replace cùng key điều chỉnh weight cũ/mới đúng một lần.
6. Expire, evict, invalidate và removal callback release reservation đúng generation.
7. Một tenant tạo nhiều key ngẫu nhiên không làm tenant registry tăng vô hạn.
8. Value lớn hơn max entry weight bị từ chối trước khi chiếm cache.
9. Cache miss đồng thời cùng key chỉ tạo loader theo policy single-flight.
10. Loader failure/timeout/cancel giải phóng pending state.
11. TTL jitter tránh expire đồng loạt trong workload burst.
12. Tenant disable/invalidation lan tới mọi replica theo contract.
13. Global cache weight, heap retained size và RSS được so sánh sau load test.
14. Tenant lớn và tenant nhỏ chạy cùng lúc; đo fairness, hit rate và p95/p99.

Test concurrency nên dùng barrier để nhiều thread cùng reserve tại một thời điểm, sau đó xác nhận globalUsed <= globalLimit và tenantUsed <= tenantQuota ở mọi trạng thái quan sát được.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Key không chứa tenant scope | Rò dữ liệu giữa tenant | Tenant-aware key hoặc namespace riêng |
| Tenant ID lấy từ header chưa xác thực | Caller truy cập cache namespace khác | Lấy từ authenticated context |
| Chỉ đặt global maximumWeight | Một tenant có thể chiếm gần hết cache | Per-tenant hard/soft quota và admission |
| Chỉ đặt per-tenant cache limit | Tổng nhiều cache vượt global budget | Global allocator/reservation |
| Dùng maximumSize cho value rất khác kích thước | Memory không được giới hạn theo byte | maximumWeight và max entry weight |
| Cộng weight không atomic | Concurrent put vượt quota | Atomic reservation/coordinator |
| Removal callback trừ nhầm entry mới | Accounting thấp hơn thực tế | Reservation token/generation, release-once |
| Eviction policy toàn cục được coi là fair | Tenant nóng đẩy tenant nhỏ | Fair admission/partition/reserved floor |
| TTL cùng thời điểm cho hàng triệu key | Expiration/load spike | TTL jitter hoặc refresh có điều phối |
| Single-flight key thiếu tenant | Chia sẻ future/value sai scope | Tenant-aware single-flight key |
| Cache miss bị từ chối gây DB storm | Source of truth quá tải | Loader concurrency/rate limit/bulkhead |
| Metric label raw tenant vô hạn | Metrics cardinality tăng mạnh | Tier/top-N/aggregation |
| Chỉ dùng TTL để xóa dữ liệu tenant bị disable | Stale data còn truy cập được | Explicit invalidation và versioning |

## 16. Checklist thiết kế cache theo tenant

Trước khi triển khai, hãy xác nhận:

1. Tenant identity lấy từ authenticated/authorized context chưa?
2. Cache key chứa mọi dimension ảnh hưởng tới value, đặc biệt tenant và permission scope chưa?
3. Có phân biệt data isolation và capacity isolation không?
4. Global cache budget đã trừ headroom cho heap/native/runtime chưa?
5. Weight estimate có tính key, value và object overhead hợp lý không?
6. Có max entry weight và max key length/cardinality không?
7. Mỗi tenant có hard quota, soft quota và admission policy không?
8. Reservation global/per-tenant có atomic và release đúng generation không?
9. Eviction có bảo vệ tenant khỏi noisy neighbor và tránh starvation không?
10. Tenant registry/cache partition có bounded lifecycle không?
11. TTL/TTI, jitter và invalidation có phù hợp freshness/security không?
12. Single-flight/loader/refresh có tenant scope và concurrency limit không?
13. Cache miss/rejection có thể làm database overload không?
14. Metrics có global và per-tenant aggregate mà không tạo cardinality vô hạn không?
15. Đã test cross-tenant isolation, concurrent reservation, eviction, invalidation và tenant disable chưa?

## Kết luận

Cache multi-tenant cần bảo vệ đồng thời namespace dữ liệu và capacity. Tenant ID phải đến từ context đã xác thực và nằm trong key khi value phụ thuộc tenant; global weight limit bảo vệ process, còn hard/soft quota và admission coordinator ngăn một tenant chiếm hết ngân sách. Caffeine maximumWeight chỉ giới hạn toàn cache, vì vậy cần thêm quota layer hoặc partitioning nếu yêu cầu fairness theo tenant.

Hãy tính weight thay vì chỉ đếm key khi value có kích thước khác nhau, reserve atomically, release theo generation, giới hạn loader/refresh và dùng fair eviction. TTL, jitter và invalidation kiểm soát freshness; single-flight theo tenant hạn chế stampede. Theo dõi global weight, tenant share, quota rejection, eviction, hit/miss và loader concurrency để phát hiện noisy neighbor trước khi cache gây áp lực lên database hoặc bộ nhớ runtime.
