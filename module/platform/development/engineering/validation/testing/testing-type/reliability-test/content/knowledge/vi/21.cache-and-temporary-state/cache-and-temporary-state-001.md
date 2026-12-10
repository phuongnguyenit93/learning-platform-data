# Cache mất kết nối, bị xóa hoặc khởi động lại

## Mục tiêu bài học

Cache giúp giảm độ trễ và tải lên hệ thống lưu trữ chính, nhưng thường là trạng thái có thể mất hoặc được tái tạo. Khi cache mất kết nối, bị xóa dữ liệu hoặc khởi động lại, ứng dụng cần tiếp tục bảo vệ tính đúng đắn của nghiệp vụ, giới hạn tải fallback và phục hồi cache có kiểm soát.

Một cache outage có thể gây ra nhiều tác động hơn việc tăng cache miss. Nếu tất cả request đồng loạt chuyển sang database, hệ thống nguồn có thể quá tải. Nếu cache chứa session, idempotency key, rate-limit counter hoặc lock tạm, việc mất cache còn có thể ảnh hưởng hành vi nghiệp vụ và an toàn dữ liệu. Sau khi cache khởi động lại, nhiều key nóng cùng được nạp lại có thể tạo ra một đợt tải đột biến.

Kiểm thử độ tin cậy cần mô phỏng riêng các tình huống mất kết nối, mất dữ liệu và restart, sau đó đo hành vi fallback, consistency, tải nguồn và thời gian phục hồi. Bài học này tập trung vào cách xác định vai trò của cache, thiết kế kịch bản lỗi và xác minh bằng chứng sau phục hồi.

Sau bài học, bạn có thể:

- Phân biệt cache outage, cache flush/eviction, restart và failover.
- Xác định dữ liệu nào có thể tái tạo và dữ liệu tạm nào có ảnh hưởng đến nghiệp vụ.
- Thiết kế fallback khi cache không khả dụng mà không làm quá tải nguồn dữ liệu.
- Kiểm soát cache stampede, hot key, stale data và reconnect storm.
- Kiểm thử cache cold-start, restart, partial loss và phục hồi cluster.
- Đo cache hit ratio, fallback load, goodput, latency và thời gian warm-up.
- Xác minh dữ liệu và trạng thái nghiệp vụ sau khi cache trở lại.

## 1. Vai trò của cache trong hệ thống

Cache giữ bản sao hoặc trạng thái có thời hạn để tăng tốc truy cập. Cache có thể nằm trong process, trên một node riêng, trong cluster phân tán hoặc tại CDN/edge. Cách xử lý khi cache mất phụ thuộc vào dữ liệu được lưu và vai trò của cache trong kiến trúc.

### 1.1. Cache không phải lúc nào cũng chỉ chứa dữ liệu có thể bỏ

Phân loại dữ liệu trước khi thiết kế fault test:

| Loại dữ liệu | Ví dụ | Hệ quả khi mất cache |
|---|---|---|
| Bản sao có thể tái tạo | Product details, cấu hình đọc, kết quả truy vấn | Tăng tải nguồn và độ trễ khi nạp lại |
| Dữ liệu dẫn xuất | Search result, aggregate, computed view | Cần rebuild hoặc đọc lại từ nguồn chuẩn |
| Session/temporary state | Session người dùng, wizard state | Người dùng có thể mất phiên hoặc phải xác thực lại |
| Idempotency/deduplication state | Key chống gửi trùng, dấu đã xử lý | Có thể tạo side effect lặp nếu không có nguồn bền vững khác |
| Rate-limit counter | Bộ đếm request theo tenant hoặc API key | Giới hạn có thể bị reset hoặc áp dụng không đồng đều |
| Lock/lease tạm | Distributed lock, leader lease | Có nguy cơ hai worker cùng nghĩ mình sở hữu công việc |
| Queue/buffer tạm | Buffer trước khi ghi bền vững | Có thể mất công việc chưa được lưu ở nguồn chính |

Không nên mặc định mọi dữ liệu trong Redis hoặc một cache store đều có thể mất an toàn. Tên sản phẩm không xác định semantics. Cần biết mỗi key được tạo bởi ai, nguồn chuẩn ở đâu, TTL bao lâu, có persistence hay không và hậu quả khi key biến mất.

### 1.2. Cache và source of truth

Với cache-aside thông thường, database hoặc hệ thống lưu trữ chính là nguồn chuẩn. Cache miss khiến ứng dụng đọc nguồn chuẩn rồi nạp lại cache. Nếu cache chứa dữ liệu duy nhất hoặc trạng thái điều phối quan trọng, cần xem nó như một thành phần lưu trữ trạng thái có yêu cầu durability/consistency riêng, không thể áp dụng chính sách mất cache chung.

Ghi rõ cho từng nhóm key:

- Source of truth và cách tái tạo.
- TTL, eviction policy và freshness requirement.
- Hành vi khi cache read/write thất bại.
- Có được phép dùng stale value hay phải fail closed.
- Có thể mất key mà không tạo side effect sai hay không.
- Quy trình phục hồi nếu key không thể tái tạo từ nguồn chuẩn.

### 1.3. Các pattern cache phổ biến

| Pattern | Cách hoạt động | Rủi ro khi cache mất |
|---|---|---|
| Cache-aside | Ứng dụng đọc cache; miss thì đọc nguồn và nạp cache | Nhiều miss đồng thời có thể dồn tải về nguồn |
| Read-through | Cache layer tự nạp dữ liệu khi miss | Cache layer hoặc loader có thể trở thành điểm lỗi |
| Write-through | Ghi cập nhật vào cache và nguồn theo một quy trình đồng bộ | Lỗi một phía có thể tạo trạng thái không đồng nhất |
| Write-behind | Cache nhận ghi trước rồi ghi nguồn sau | Restart/loss có thể làm mất write chưa flush |
| Local/in-process cache | Mỗi instance giữ bản sao riêng | Restart làm mất cache của instance; các node có thể lệch nhau |
| Distributed cache | Nhiều instance dùng chung cache service | Outage có blast radius rộng và fallback đồng thời |

Pattern quyết định cách xử lý khi cache không khả dụng. Ví dụ, với write-behind, phải xác định dữ liệu nào đã được flush bền vững trước khi restart; không thể coi cache chỉ là bản sao đọc.

## 2. Phân biệt mất kết nối, xóa dữ liệu và restart

Các tình huống này có biểu hiện và bằng chứng khác nhau. Một test chỉ dừng cache process chưa chắc kiểm tra được hành vi khi network partition hoặc khi cache khởi động với dữ liệu rỗng.

### 2.1. Cache mất kết nối

Ứng dụng không thể thiết lập hoặc duy trì kết nối tới cache. Nguyên nhân có thể là network failure, DNS, TLS/authentication, firewall, connection limit, node unavailable hoặc client pool lỗi.

Các câu hỏi cần kiểm tra:

- Client có deadline và timeout hữu hạn không?
- Request có bị treo chờ reconnect không?
- Cache error có làm request nghiệp vụ thất bại theo đúng policy không?
- Fallback có được kích hoạt không và có giới hạn concurrency không?
- Khi kết nối trở lại, client có tạo reconnect storm không?

### 2.2. Cache bị xóa hoặc mất key

Cache service vẫn hoạt động nhưng key hoặc toàn bộ dataset biến mất. Tình huống này có thể do flush, eviction, TTL hết hạn, lỗi thao tác, data corruption hoặc restore từ snapshot cũ.

Ứng dụng có thể thấy miss hợp lệ và không nhận biết rằng nhiều key đã biến mất cùng lúc. Vì vậy, cần quan sát miss rate và backend load, không chỉ error rate của cache client.

### 2.3. Cache khởi động lại

Process hoặc node cache dừng rồi chạy lại. Tùy persistence, replication và cấu hình, cache có thể khởi động với toàn bộ dữ liệu, một phần dữ liệu hoặc trạng thái rỗng. Cluster có thể cần thời gian bầu primary, đồng bộ replica hoặc khôi phục slot/shard.

Kiểm tra cả:

- Thời gian cache endpoint sẵn sàng.
- Thời gian cluster đạt trạng thái healthy.
- Dữ liệu được khôi phục hoặc bị mất theo cấu hình.
- Client reconnect và refresh topology.
- Tải warm-up và tác động lên source of truth.

### 2.4. Failover và partial failure

Failover có thể chuyển traffic sang node khác nhưng không bảo đảm tất cả key đã được replicate. Một số shard có thể sẵn sàng trong khi shard khác chưa sẵn sàng. Client có thể kết nối được endpoint nhưng một số command hoặc key range vẫn lỗi.

Không chỉ kiểm tra ping hoặc TCP connect. Chạy các thao tác đại diện trên nhiều key partition và xác minh kết quả theo semantics của cache engine.

## 3. Hành vi ứng dụng khi cache không khả dụng

Fallback cần được thiết kế theo loại dữ liệu và criticality. Mục tiêu là duy trì chức năng trong giới hạn an toàn, không biến một cache outage thành sự cố của database hoặc dịch vụ downstream.

### 3.1. Cache-aside fallback

Với dữ liệu có nguồn chuẩn bền vững, ứng dụng có thể bỏ qua cache và đọc trực tiếp nguồn. Tuy nhiên, cần kiểm soát số request fallback và thời gian chờ.

Ví dụ logic khái niệm:

```java
public Product getProduct(String id) {
    try {
        Product cached = cache.get(id);
        if (cached != null) {
            return cached;
        }
    } catch (CacheUnavailableException ex) {
        metrics.increment("cache.read.failure");
    }

    return productRepository.findByIdWithDeadline(id)
        .orElseThrow(ProductNotFoundException::new);
}
```

Đoạn mã minh họa việc fallback khi cache read lỗi. Trong hệ thống thực tế, cần thêm request coalescing, giới hạn concurrency, deadline, circuit breaker và cách xử lý cache write failure. Không nên bắt mọi exception rồi âm thầm coi như cache miss; lỗi lập trình hoặc lỗi dữ liệu cần được phân biệt với cache unavailable.

### 3.2. Khi nào dùng stale value?

Một số dữ liệu có thể tiếp tục dùng bản sao cũ trong một khoảng thời gian nếu nghiệp vụ cho phép. Ví dụ, danh mục sản phẩm hoặc nội dung ít thay đổi có thể dùng stale-while-revalidate. Nhưng dữ liệu tồn kho, quyền truy cập, giá giao dịch hoặc trạng thái thanh toán có thể cần đọc nguồn chuẩn.

Định nghĩa rõ:

- Tuổi tối đa của stale value.
- Nhóm dữ liệu được phép stale.
- Hành vi khi vượt stale limit.
- Cách đánh dấu/ghi nhận response stale.
- Điều kiện refresh và fallback nếu refresh thất bại.

Không dùng một chính sách stale chung cho mọi key.

### 3.3. Fail open và fail closed

Fail open có nghĩa tiếp tục chức năng khi cache không khả dụng; fail closed có nghĩa từ chối hoặc hạn chế thao tác để bảo vệ correctness/security.

| Trường hợp | Hành vi thường phù hợp |
|---|---|
| Cache bản sao danh mục công khai | Có thể đọc nguồn hoặc dùng stale value trong giới hạn |
| Cache quyết định quyền truy cập | Đọc nguồn kiểm soát hoặc fail closed khi không thể xác minh |
| Cache rate-limit counter | Có policy fallback rõ để tránh bỏ qua giới hạn hoặc chặn toàn bộ traffic |
| Cache idempotency key | Dựa vào kho bền vững hoặc cơ chế khác để ngăn side effect trùng |
| Cache distributed lock | Không giả định lock còn hiệu lực; dùng lease/fencing và xác minh owner |
| Cache session | Chuyển sang re-authentication hoặc khôi phục session theo policy |

Quyết định fail open/closed phải được đưa ra theo tác động nghiệp vụ và bảo mật, không chỉ theo mong muốn giữ availability.

## 4. Cache stampede và tải dồn về nguồn

Khi cache mất kết nối hoặc bị xóa, nhiều key cùng miss. Nếu mỗi request đều truy vấn database để nạp lại, nguồn có thể nhận một lượng request đột biến. Đây là cache stampede hoặc thundering herd.

### 4.1. Dấu hiệu

- Cache hit ratio giảm mạnh.
- Backend QPS tăng đột ngột.
- Database connection pool hoặc CPU tăng.
- p95/p99 latency tăng ở cả chức năng vốn không lỗi.
- Nhiều request đồng thời tải cùng một key.
- Retry hoặc timeout ở database tăng.

### 4.2. Request coalescing/single-flight

Với cùng một key, chỉ một request thực hiện load từ nguồn trong khi các request khác chờ kết quả chung hoặc nhận stale value nếu policy cho phép. Cơ chế này giảm số truy vấn trùng.

Trong môi trường nhiều instance, single-flight cục bộ chỉ gộp request trong một process. Nếu cần gộp toàn cluster, cần cơ chế phân tán có lease/fencing và xử lý khi owner chết. Không để distributed lock tạo thêm một điểm lỗi không có timeout.

### 4.3. TTL jitter và refresh trước hạn

Nếu nhiều key được nạp cùng lúc với TTL giống nhau, chúng có thể hết hạn cùng thời điểm. Thêm jitter vào TTL giúp phân tán thời điểm expiry. Với key nóng, có thể refresh trước hạn hoặc dùng stale-while-revalidate.

### 4.4. Giới hạn tải fallback

- Dùng bulkhead/semaphore cho số request đọc nguồn.
- Đặt timeout ngắn, hữu hạn cho fallback.
- Rate limit theo key, tenant hoặc endpoint khi cần.
- Ưu tiên chức năng nghiệp vụ quan trọng.
- Dùng circuit breaker khi source of truth đang quá tải.
- Trả degraded response hoặc lỗi có kiểm soát khi không thể bảo vệ nguồn.

Fallback không giới hạn có thể làm outage cache lan thành outage database.

## 5. Cache warm-up sau restart hoặc data loss

Sau khi cache trở lại, không nên luôn nạp lại toàn bộ dữ liệu ngay lập tức. Warm-up cần có kế hoạch để cân bằng tốc độ phục hồi và tải lên nguồn.

### 5.1. Các chiến lược warm-up

- **Lazy warm-up:** chỉ nạp key khi có request. Đơn giản nhưng latency miss cao trong giai đoạn đầu.
- **Pre-warm:** nạp trước tập key quan trọng dựa trên danh sách hoặc thống kê truy cập.
- **Background warm-up:** nạp theo batch với concurrency và tốc độ giới hạn.
- **Read-through:** để cache loader tự nạp khi miss, kết hợp coalescing và deadline.
- **Hybrid:** pre-warm key nóng, các key khác nạp theo nhu cầu.

### 5.2. Chọn dữ liệu warm-up

Ưu tiên dựa trên:

- Tần suất truy cập và độ nóng của key.
- Chi phí truy vấn nguồn.
- Tác động nếu key chưa có cache.
- Freshness requirement và TTL.
- Kích thước dữ liệu, memory budget và eviction policy.
- Tenant/region có workload quan trọng.

Không warm-up toàn bộ dataset nếu dữ liệu lớn hơn cache capacity hoặc nhiều key ít được dùng. Việc nạp quá mức có thể đẩy key nóng ra khỏi cache và làm miss rate tăng.

### 5.3. Kiểm soát tải trong warm-up

Đặt batch size, concurrency, rate limit và pause/resume. Theo dõi backend QPS, replication lag, cache memory, eviction và latency. Warm-up cần dừng hoặc giảm tốc khi nguồn vượt ngưỡng.

### 5.4. Xác nhận warm-up hoàn tất

Không chỉ dựa vào số lượng key đã nạp. Đo hit ratio theo workload đại diện, latency miss/hit, backend load và trạng thái các key trọng yếu. Cache có thể đạt 90% số key nhưng vẫn thiếu 10% key nóng chiếm phần lớn traffic.

## 6. Tính nhất quán và dữ liệu stale

Cache thường có độ trễ cập nhật so với source of truth. Khi mất kết nối, write invalidation hoặc refresh có thể thất bại và dữ liệu cũ tiếp tục tồn tại.

### 6.1. Cache invalidation

Khi dữ liệu nguồn thay đổi, hệ thống có thể xóa key, cập nhật cache hoặc phát event invalidation. Nếu event bị mất trong lúc cache outage, key cũ có thể vẫn còn sau khi kết nối phục hồi.

Các cách giảm rủi ro:

- TTL có giới hạn phù hợp với freshness requirement.
- Version hoặc generation number trong cache key/value.
- Reconciliation sau khi cache reconnect.
- Event log/outbox bền vững để phát lại invalidation bị bỏ lỡ.
- Đọc nguồn chuẩn cho các quyết định cần freshness cao.

### 6.2. Race giữa write và refill

Một request có thể đọc dữ liệu cũ từ database, trong khi request khác cập nhật database và xóa cache. Request đầu sau đó ghi giá trị cũ vào cache, khiến stale value tồn tại đến TTL.

Có thể giảm rủi ro bằng version check, conditional write, fencing token, write-through có kiểm soát hoặc invalidation theo generation. Cơ chế phù hợp tùy semantics và cache engine.

### 6.3. Cache reconnect không có nghĩa dữ liệu đã đồng bộ

Sau khi cache kết nối lại, client có thể thao tác được nhưng key vẫn thiếu hoặc stale. Cần xác minh replication state, version, invalidation backlog và warm-up. Không đánh dấu recovery hoàn tất chỉ vì ping hoặc health endpoint trả OK.

## 7. Temporary state: session, idempotency, rate limit và lock

Cache outage có tác động khác nhau tùy temporary state được lưu. Đây là phần cần được kiểm tra riêng trong reliability test.

### 7.1. Session

Nếu session lưu trong cache, mất key có thể làm người dùng bị đăng xuất hoặc mất tiến trình đang thực hiện. Cần xác định trải nghiệm chấp nhận được, thời gian session, cơ chế re-authentication và cách tránh session fixation hoặc khôi phục nhầm người dùng.

Không khôi phục session chỉ dựa trên key không còn được xác thực. Quy trình re-authentication và authorization phải tiếp tục có hiệu lực khi cache mất.

### 7.2. Idempotency và deduplication

Nếu idempotency key chỉ lưu trong cache, restart có thể làm mất dấu request đã xử lý. Client retry có thể tạo side effect trùng. Với thao tác quan trọng, idempotency record nên nằm trong kho bền vững hoặc có unique constraint ở nguồn chuẩn; cache có thể tăng tốc tra cứu nhưng không phải lớp bảo vệ duy nhất.

### 7.3. Rate limit

Nếu counter mất, một client có thể tạm thời gửi vượt quota. Nếu fallback fail closed, một outage cache có thể chặn mọi request hợp lệ. Xác định policy cho từng loại API, mức giới hạn tạm thời và cách đồng bộ lại counter.

### 7.4. Distributed lock và lease

Cache restart có thể làm mất lock hoặc lease. Worker cũ có thể tiếp tục chạy trong khi worker mới lấy lock, dẫn đến hai owner cùng thực hiện công việc. Dùng lease có expiry, fencing token hoặc cơ chế ownership ở nguồn chuẩn. Không coi một lock key còn tồn tại là bằng chứng worker vẫn sở hữu quyền hợp lệ.

### 7.5. Queue và write-behind buffer

Nếu cache được dùng làm buffer trước khi ghi bền vững, cần kiểm tra persistence, replication và acknowledgement semantics. Xác định rõ khi nào producer được phép báo thành công. Một write chỉ tồn tại trong memory cache chưa chắc đã được bảo vệ khi process hoặc node restart.

## 8. Thiết kế fault-injection scenarios cho cache

Mỗi scenario cần giả thuyết, phạm vi, loại fault, thời lượng, workload, guardrail và tiêu chí phục hồi.

### 8.1. Ma trận kịch bản

| Kịch bản | Fault/điều kiện | Kết quả cần xác minh |
|---|---|---|
| Cache connection loss | Chặn kết nối từ một nhóm app instance đến cache | Timeout hữu hạn, fallback có giới hạn, chức năng quan trọng giữ đúng behavior |
| Cache latency | Tăng latency read/write | Deadline và bulkhead ngăn thread/pool bị giữ quá lâu |
| Key eviction | Xóa một tập key test | Cache miss được xử lý, nguồn không bị stampede |
| Full flush | Xóa dataset của cache cô lập | Backend load có kiểm soát, warm-up và goodput phục hồi |
| Cache restart | Restart node/service test | Client reconnect, topology refresh và dữ liệu theo persistence policy |
| Partial shard failure | Làm một shard/partition không khả dụng | Lỗi được giới hạn theo key range; các shard khác tiếp tục đúng |
| Failover | Chuyển primary/replica theo cơ chế sản phẩm | Client theo topology mới, consistency được xác minh |
| Reconnect storm | Cho nhiều app instance reconnect đồng thời | Backoff/jitter và connection limit ngăn quá tải |
| Cold cache load | Khởi động với cache rỗng và workload đại diện | Source of truth chịu tải trong giới hạn; hit ratio tăng ổn định |
| Stale invalidation | Bỏ lỡ invalidation event trong test | Reconciliation/TTL/version phát hiện hoặc sửa stale value |
| Temporary-state loss | Xóa session/idempotency/lock test keys | Hành vi đúng theo policy, không tạo quyền hoặc side effect sai |

### 8.2. Phạm vi và thứ tự tăng cường độ

Bắt đầu bằng một key hoặc một client trong môi trường test. Sau khi xác minh fallback, mở rộng đến một service hoặc một shard. Chỉ diễn tập restart/flush toàn cache khi scope, dữ liệu, owner và recovery path đã được xác nhận.

Không flush cache dùng chung hoặc production chỉ để kiểm tra hành vi. Dùng namespace, cluster hoặc dataset riêng và allowlist target. Kill switch phải độc lập với cache đang bị tác động.

### 8.3. Baseline trước fault

Ghi lại:

- Cache hit/miss ratio và latency read/write.
- Connection count, command rate, memory, eviction và replication lag.
- Backend QPS, connection pool và latency.
- Goodput, request rate, error rate và p95/p99 latency.
- Queue depth, retry, stale-read và dữ liệu tạm quan trọng.
- Tập key hoặc version marker cần đối soát.

Không có baseline thì khó phân biệt tác động của fault với biến động workload bình thường.

## 9. Quy trình kiểm thử cache outage và recovery

### 9.1. Chuẩn bị

1. Xác định cache pattern và source of truth cho từng nhóm key.
2. Chọn environment, namespace, tenant và dataset cô lập.
3. Chuẩn bị workload đại diện và marker để đối soát.
4. Xác định timeout, fallback limit, stop condition và thời lượng fault.
5. Xác minh telemetry, kill switch và quy trình restore/reconnect.
6. Chạy baseline đủ lâu để có số liệu so sánh.

### 9.2. Áp dụng fault

Tạo một fault tại một ranh giới đã xác định, ví dụ chặn network từ một nhóm app instance đến cache test. Ghi thời điểm fault có hiệu lực và xác minh đúng target bị tác động.

Không giả định lệnh fault thành công chỉ vì công cụ trả exit code 0. Kiểm tra từ góc nhìn client bằng kết nối/command đại diện và xác minh các thành phần ngoài scope vẫn khỏe.

### 9.3. Quan sát trong fault window

Theo dõi cache errors, fallback QPS, database pool, goodput, latency, queue, retry và correctness. Kiểm tra xem circuit breaker có mở đúng, request có timeout đúng và các luồng không liên quan có tiếp tục hoạt động.

Nếu backend vượt ngưỡng, stop condition phải kích hoạt trước khi database hoặc dịch vụ khác bị ảnh hưởng nghiêm trọng.

### 9.4. Gỡ fault và reconnect

Sau khi gỡ fault:

- Xác minh cache endpoint và các shard cần thiết sẵn sàng.
- Kiểm tra client refresh topology và connection pool.
- Quan sát reconnect rate và lỗi authentication/TLS.
- Xác minh invalidation backlog hoặc version mismatch.
- Chạy warm-up có giới hạn nếu cần.
- Theo dõi backend load cho đến khi trở về baseline.

### 9.5. Đối soát sau phục hồi

Kiểm tra key quan trọng, TTL, version và dữ liệu so với source of truth. Với session, idempotency hoặc lock, xác minh hành vi nghiệp vụ chứ không chỉ sự tồn tại của key. Đối chiếu operation ID để tìm side effect trùng hoặc thiếu.

Recovery chỉ hoàn tất khi chức năng đầu-cuối đạt tiêu chí, dữ liệu đúng, backlog được xử lý và tài nguyên trở về vùng ổn định.

## 10. Đo SLI/SLO trong cache failure

Cache hit ratio hữu ích nhưng không phải chỉ số mục tiêu duy nhất. Một hệ thống có hit ratio thấp nhưng fallback nhanh và đúng có thể vẫn đáp ứng SLO; ngược lại, hit ratio cao vẫn có thể che giấu stale data hoặc lỗi correctness.

### 10.1. Các chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Cache hit/miss ratio | Tỷ lệ request lấy được dữ liệu từ cache |
| Cache command error rate | Tỷ lệ thao tác cache lỗi |
| Cache read/write latency | Độ trễ của cache operation |
| Fallback request rate | Số request chuyển sang source of truth |
| Backend QPS/latency | Tác động của cache failure lên nguồn dữ liệu |
| Goodput | Số logical operation hoàn tất đúng và đúng hạn |
| Stale response rate | Tỷ lệ response dùng dữ liệu cũ theo policy |
| Reconnect rate | Số kết nối được tạo lại sau outage |
| Warm-up completion | Mức phục hồi của tập key quan trọng |
| Eviction/memory pressure | Áp lực bộ nhớ và tốc độ loại bỏ key |
| Data reconciliation errors | Sai lệch giữa cache và source of truth |

### 10.2. Định nghĩa SLI theo hành trình nghiệp vụ

Ví dụ với trang sản phẩm:

- Request hoàn tất đúng hạn dù cache mất.
- Dữ liệu hiển thị không cũ quá giới hạn freshness.
- Fallback không làm database vượt capacity.

Với tạo đơn hàng:

- Operation không tạo đơn trùng khi idempotency cache mất.
- Giá và tồn kho được xác minh theo nguồn có thẩm quyền.
- Goodput của thao tác tạo đơn đạt mục tiêu hoặc trả lỗi có kiểm soát.

Không đánh giá tất cả endpoint bằng cùng một cache fallback policy.

### 10.3. Ví dụ tiêu chí đạt

Một test có thể đặt tiêu chí như:

- Cache read timeout không vượt deadline đã định.
- Backend QPS không vượt fallback budget.
- Goodput của luồng quan trọng giảm không quá mức đã thống nhất.
- Không có duplicate operation hoặc consistency violation.
- Sau reconnect, hit ratio và latency trở về vùng baseline trong recovery window.
- Không còn reconnect storm hoặc backlog tăng kéo dài.

Ngưỡng cụ thể cần lấy từ baseline và SLO của dịch vụ, không dùng số mặc định chung.

## 11. Ví dụ: cache-aside khi cache bị restart

Giả sử Catalog API dùng cache-aside. Database là nguồn chuẩn; cache lưu product detail với TTL. Khi cache restart và dữ liệu rỗng, mọi request đầu tiên có thể trở thành miss.

### 11.1. Luồng mong đợi

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Catalog API
    participant C as Cache
    participant D as Catalog DB
    U->>A: GET /products/42
    A->>C: GET product:42
    C-->>A: Cache unavailable / miss
    A->>D: Read with deadline and fallback limit
    D-->>A: Product 42
    A-->>U: Product response
    A->>C: Best-effort SET with TTL
    Note over A,C: Cache reconnects and warms gradually
```

Luồng này minh họa cache là bản sao có thể tái tạo. Với dữ liệu yêu cầu consistency mạnh, API cần kiểm tra nguồn chuẩn hoặc không trả stale value.

### 11.2. Rủi ro khi nhiều request cùng miss

Nếu 500 request cùng hỏi `product:42`, không có request coalescing thì database có thể nhận 500 truy vấn giống nhau. Dùng single-flight theo key, giới hạn fallback concurrency và cache kết quả sau khi tải thành công.

Nếu một key không tồn tại, có thể cân nhắc negative caching với TTL ngắn để tránh truy vấn lặp. Negative cache cũng cần invalidation khi dữ liệu mới được tạo.

### 11.3. Tiêu chí xác minh

- Cache outage không làm request chờ vô hạn.
- Database QPS không vượt fallback budget.
- Cùng một key nóng không tạo truy vấn trùng vượt giới hạn.
- Product response không vượt freshness policy.
- Sau reconnect, cache được nạp lại và hit ratio phục hồi.
- Khi database quá tải, fallback dừng hoặc degraded theo policy thay vì khuếch đại lỗi.

## 12. Ví dụ kiểm thử temporary state

### 12.1. Mất idempotency key

Tạo một operation thanh toán giả lập trong môi trường test. Sau khi operation commit, xóa cache key idempotency rồi gửi lại cùng request. Kết quả cần chứng minh nguồn chuẩn hoặc unique constraint ngăn side effect thứ hai. Nếu hệ thống tạo thanh toán trùng, cache đang là lớp bảo vệ duy nhất và thiết kế cần được xem xét.

### 12.2. Mất distributed lock

Giữ một job test bằng lease, sau đó restart cache node. Kiểm tra worker cũ có tiếp tục chạy không, worker mới có lấy quyền không và fencing token có ngăn hai worker cùng ghi kết quả hay không. Chỉ xác minh key lock đã biến mất là chưa đủ.

### 12.3. Mất session

Xóa session test hoặc restart cache. Xác minh người dùng được yêu cầu đăng nhập lại hoặc khôi phục theo policy, quyền truy cập vẫn được kiểm tra và không thể dùng session cũ đã hết hiệu lực.

## 13. Runbook khi cache gặp sự cố

Một runbook thực tế cần chỉ rõ:

1. Cách xác định cache outage, partial failure hay data loss.
2. Service, shard, tenant và loại key bị ảnh hưởng.
3. Source of truth và fallback policy cho từng luồng.
4. Giới hạn fallback load và ngưỡng bảo vệ database.
5. Cách ngăn cache stampede và reconnect storm.
6. Điều kiện failover/restart và người có quyền thao tác.
7. Cách warm-up và kiểm tra replication/topology.
8. Cách đối soát session, idempotency, lock và dữ liệu stale.
9. Điều kiện phục hồi hoàn tất và cách quay lại chế độ bình thường.
10. Bằng chứng cần lưu theo incident/run ID.

Nếu cache outage kéo dài, có thể cần giảm chức năng không thiết yếu, dùng stale data trong giới hạn hoặc từ chối một số thao tác để bảo vệ nguồn chuẩn. Quyết định phải dựa trên business impact và correctness.

## 14. Những sai lầm thường gặp

- **Coi cache là nguồn chuẩn mà không nhận diện:** restart làm mất trạng thái duy nhất của nghiệp vụ.
- **Fallback không giới hạn:** database bị quá tải khi cache mất.
- **Chỉ kiểm tra ping:** endpoint sống nhưng một shard hoặc key range vẫn lỗi.
- **Không test cold cache:** cache restart gây stampede và latency tăng mạnh.
- **Warm-up toàn bộ dữ liệu đồng loạt:** backend bị quá tải hoặc key nóng bị eviction.
- **Không có TTL jitter:** nhiều key hết hạn cùng lúc.
- **Dùng stale data cho mọi loại key:** có thể trả sai quyền, giá, tồn kho hoặc trạng thái giao dịch.
- **Không xử lý invalidation bị mất:** cache reconnect nhưng giữ dữ liệu cũ.
- **Dùng cache làm lớp duy nhất chống duplicate:** mất idempotency key có thể tạo side effect trùng.
- **Tin lock key sau restart:** worker cũ có thể vẫn chạy sau khi lock biến mất.
- **Retry reconnect quá nhanh:** app instances tạo reconnect storm.
- **Đánh dấu recovery khi cache ping thành công:** dữ liệu, hit ratio và dependency có thể chưa phục hồi.
- **Không đối soát sau outage:** bỏ sót operation thiếu/trùng hoặc trạng thái tạm không nhất quán.

## 15. Checklist hoàn thành

- [ ] Đã phân loại key theo source of truth, TTL, freshness và hậu quả khi mất.
- [ ] Đã phân biệt cache connection loss, key eviction/flush, restart và partial failover.
- [ ] Đã xác định fail-open/fail-closed cho từng luồng nghiệp vụ.
- [ ] Fallback có deadline, concurrency limit, rate limit và circuit breaker phù hợp.
- [ ] Có request coalescing/single-flight hoặc cơ chế tương đương cho key nóng.
- [ ] TTL, refresh và warm-up tránh tạo đỉnh tải đồng loạt.
- [ ] Cache invalidation và stale data có version/TTL/reconciliation rõ ràng.
- [ ] Session, idempotency, rate-limit counter và lock có kế hoạch khi mất cache.
- [ ] Fault test chạy trong scope cô lập với allowlist và stop condition.
- [ ] Đã kiểm tra cold cache, reconnect storm, partial shard failure và restart.
- [ ] Đã đo cache metrics cùng backend load, goodput, latency và correctness.
- [ ] Đã xác minh warm-up, data consistency và backlog sau khi cache phục hồi.
- [ ] Đã lưu timeline, fault profile, metric, log, trace và kết quả đối soát.
- [ ] Runbook có owner, recovery path và điều kiện kết thúc incident.

Cache mất kết nối, bị xóa hoặc khởi động lại là các điều kiện lỗi khác nhau và cần được kiểm tra riêng. Khi xác định rõ dữ liệu nào có thể tái tạo, bảo vệ temporary state quan trọng, giới hạn fallback và warm-up có kiểm soát, hệ thống có thể phục hồi cache mà không biến cache outage thành sự cố dây chuyền ở database hoặc các dịch vụ phụ thuộc.
