# Làm nóng có chọn lọc sau triển khai hoặc đổi phiên bản

> **Chương:** Làm mới dữ liệu  
> **Module:** DATA_CACHING

Một phiên bản dịch vụ vừa được triển khai. Mọi health check đều xanh, nhưng độ trễ trang sản phẩm đột ngột tăng từ vài chục lên hàng trăm mili giây. Nguyên nhân không nhất thiết nằm trong code mới: cache Caffeine của các instance mới còn **lạnh**, trong khi phiên bản cache key hoặc định dạng dữ liệu cũng có thể đã thay đổi. Hàng nghìn request đầu tiên phải truy vấn database, gọi API nguồn và tạo lại dữ liệu dẫn xuất cùng lúc.

**Làm nóng cache** (*cache warm-up / prewarming*) là chủ động nạp một số entry **trước hoặc trong giai đoạn tăng lưu lượng**, thay vì đợi request đầu tiên tự nạp. Tuy nhiên, nạp toàn bộ dữ liệu vào cache có thể đắt, làm cache đầy, tăng eviction và thậm chí khiến database quá tải ngay trong lúc triển khai. Bài học này tập trung vào **làm nóng có chọn lọc**: ưu tiên những key có khả năng được dùng sớm và tạo lợi ích thực tế, đồng thời giữ an toàn về độ mới, nhất quán và dung lượng.

Chủ đề thuộc module **DATA_CACHING**: thiết kế cache giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán bằng Caffeine, Redis, Spring Cache rồi đo hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **cold cache** xuất hiện sau deploy, autoscale, failover, thay đổi key/schema hoặc khởi động lại một tầng cache.
2. Phân biệt **warm-up**, **refresh**, **invalidation**, **migration** và việc nạp theo nhu cầu (*lazy loading*).
3. Chọn tập key cần warm-up bằng hotness, xác suất được đọc lại, chi phí miss, kích thước value và mức độ nhạy cảm.
4. Lên kế hoạch warm-up **có ngân sách** theo QPS nguồn, concurrency, memory, thời gian và khả năng rollback.
5. Phối hợp warm-up với rolling/canary/blue-green deploy, cache L1 Caffeine, L2 Redis và Spring Cache.
6. Tránh công bố bản stale khi có ghi nguồn đồng thời, replica lag hoặc format dữ liệu thay đổi.
7. Kiểm thử và quan sát tỷ lệ hoàn thành, cache hit, nguồn tải, p95/p99, eviction, lỗi và độ mới.

## 2. Phân biệt làm nóng với các cơ chế khác

| Cơ chế | Khi nào kích hoạt | Mục tiêu chính | Điều cần cảnh giác |
| --- | --- | --- | --- |
| **Lazy loading/cache-aside** | Request gặp cache miss | Chỉ nạp dữ liệu thực sự cần | Lượt đọc đầu chịu độ trễ; stampede nếu nhiều request cùng miss |
| **Selective warm-up** | Trước hoặc khi tăng traffic sau deploy/version change | Đưa **key ưu tiên** vào cache sớm | Nạp key không dùng đến làm tốn nguồn và bộ nhớ |
| **Refresh** | Theo thời gian, lịch hoặc request kích hoạt | Cập nhật entry đã có khi giá trị cần mới hơn | Không đồng nghĩa expiration; loader có thể lỗi |
| **Expiration/TTL** | Entry vượt deadline | Ngừng phục vụ giá trị quá tuổi theo policy | Hết hạn hàng loạt có thể gây dồn tải |
| **Eviction** | Cache bị áp lực capacity | Thu hồi chỗ cho entry khác | Key vừa warm-up có thể bị loại trước khi sử dụng |
| **Invalidation** | Nguồn dữ liệu đổi hoặc version bị thay | Tránh trả giá trị mất hiệu lực | Xóa một nhóm key có thể tạo hàng loạt miss |
| **Cache migration** | Thay schema/key/serializer hoặc kiến trúc | Chuyển cách biểu diễn hoặc namespace | Không được đọc payload phiên bản cũ bằng code không tương thích |

Warm-up chỉ **điền sẵn cache**. Nó **không tự chứng minh** value đã mới nhất, không thay thế invalidation sau commit, và không bảo đảm cache giữ entry tới lúc có request. TTL, capacity và quyền truy cập vẫn áp dụng như khi nạp theo nhu cầu.

## 3. Các tình huống gây cold cache

### 3.1. Rolling deployment làm mất cache cục bộ

Với Caffeine trong JVM:

~~~text
Trước deploy:
  app-A: Caffeine đầy hot set
  app-B: Caffeine đầy hot set
  app-C: Caffeine đầy hot set

Rolling deploy:
  app-A mới: Caffeine trống
  app-B cũ:  Caffeine còn hot set
  app-C cũ:  Caffeine còn hot set
~~~

App-A mới có thể gây nhiều miss về Redis hoặc database khi bắt đầu nhận traffic. Một lần làm nóng app-A **không làm nóng app-B/app-C** vì Caffeine là cache cục bộ. Nếu autoscaler mở 20 instance cùng lúc, chúng có thể cùng cố nạp một tập key giống nhau.

### 3.2. Đổi schema hoặc namespace cache

Giả sử phiên bản cũ dùng:

~~~text
product:v1:tenant:acme:id:42
  -> {"id":42,"name":"Bàn phím","price":159000}
~~~

Phiên bản mới bổ sung version nguồn và currency:

~~~text
product:v2:tenant:acme:id:42
  -> {"id":42,"name":"Bàn phím","price":159000,
      "currency":"VND","sourceVersion":18}
~~~

Các key `v1` trong Redis có thể còn đầy dữ liệu, nhưng code mới **không nên tự ý diễn giải** chúng thành `v2`. Nếu code v2 chỉ đọc key v2, tập cache của nó bắt đầu lạnh dù Redis vẫn có dữ liệu v1.

### 3.3. Cache bị làm trống hoặc mất phần dữ liệu

Redis restart, failover, eviction vì thiếu memory, thay đổi cluster topology hoặc thao tác flush có thể làm nhiều key biến mất. Warm-up có thể giúp phục hồi **một phần** working set quan trọng, nhưng không nên dùng lệnh đổ dữ liệu ồ ạt khi nguồn đang có sự cố.

### 3.4. Đổi thuật toán dẫn xuất

Khi thay logic tính gợi ý sản phẩm, ranking hoặc chính sách giá, dữ liệu cache cũ có thể **hợp lệ về mặt serializer** nhưng **sai về mặt nghiệp vụ**. Key/generation mới cần phản ánh phiên bản thuật toán, và warm-up phải dùng **logic mới** từ nguồn có thẩm quyền.

## 4. “Có chọn lọc” nghĩa là không nạp tất cả

Một kế hoạch warm-up tốt trả lời đồng thời:

- **Ai sẽ đọc?** Những tenant, nhóm người dùng hoặc endpoint nào thực sự có traffic?
- **Đọc cái gì?** Top product detail, trang danh mục đầu, cấu hình quan trọng, hay hàng triệu kết quả tìm kiếm tùy biến?
- **Đọc khi nào?** Trong 5 phút đầu rollout, giờ cao điểm, hay chỉ một lần mỗi tuần?
- **Miss đắt tới mức nào?** Một query index 2 ms hay phép tổng hợp 800 ms?
- **Value tốn bao nhiêu bộ nhớ?** Entry nhỏ vài KiB hay payload 20 MiB?
- **Có thể lưu dữ liệu này không?** Có ràng buộc tenant, quyền, PII, thời hạn và cache key hợp lệ không?
- **Có bảo đảm được độ mới không?** Nguồn đọc có thể từ replica chậm, hay đã được cập nhật theo event?

Ví dụ:

| Nhóm key | Khả năng ưu tiên | Lý do |
| --- | --- | --- |
| Cấu hình chung, nhỏ, được request nào cũng đọc | **Cao** | Rất dễ dùng ngay; chi phí warm thấp |
| Top 100 sản phẩm đang bán chạy | **Cao**, nếu số liệu hotness đáng tin | Giảm cold miss ở đường đọc trọng điểm |
| Trang 1 của 10 danh mục lớn | **Vừa–cao** | Được truy cập nhiều; cần tính đúng sort/filter |
| Search query tùy biến có hàng triệu tổ hợp | **Thấp**, trừ một số query phổ biến | Cardinality cao; không thể prewarm toàn bộ |
| Báo cáo nặng hiếm khi mở | **Tùy thời điểm** | Dễ tạo công việc lãng phí nếu không có phiên sử dụng gần |
| Kết quả theo từng token/quyền cá nhân | **Thường không warm-up diện rộng** | Rủi ro bảo mật, cardinality và vòng đời ngắn |
| Negative cache cho ID không tồn tại | **Thường không nạp trước** | Dễ chiếm chỗ vì key lạnh hoặc ID ngẫu nhiên |

**Không dùng dữ liệu lịch sử về key hotness một cách mù quáng.** Sự kiện ra mắt sản phẩm, đổi menu, khuyến mãi và thay phiên bản thuật toán có thể khiến tập key nóng mới khác hôm qua.

## 5. Chọn candidate từ dữ liệu quan sát

Các nguồn tín hiệu hợp lý gồm:

1. **Read frequency theo nhóm key:** số request đọc hoặc số hit/miss trong các cửa sổ gần đây.
2. **Recency:** key có được dùng trong 5–30 phút gần nhất không?
3. **Chi phí khi cache miss:** thời gian load, số truy vấn database, chi phí external API.
4. **SLO quan trọng:** key dùng cho endpoint được ưu tiên trước lúc traffic chuyển sang instance mới.
5. **Kích thước và TTL:** value quá lớn hoặc TTL quá ngắn có thể không đáng làm nóng.
6. **Độ mới và quyền truy cập:** chỉ đưa vào tập ứng viên những key có thể được cache đúng scope.

Thông thường nên lấy **top K** theo cache group hoặc tenant/quy mô truy cập, không lấy top K toàn hệ thống nếu điều đó khiến một tenant lớn chiếm hết ngân sách của các nhóm khác.

### Một công thức ưu tiên đơn giản

Giả sử mỗi key chỉ cần **một lượt nạp trước lần đọc đầu** trong cửa sổ xét. Đặt:

- `p_i`: xác suất key `i` có ít nhất một lượt đọc trước khi warm value hết TTL.
- `L_miss_i`: latency của lượt đọc đầu nếu phải load nguồn.
- `L_hit_i`: latency nếu đã warm và hit.
- `C_warm_i`: chi phí warm-up ở nguồn (CPU/I/O/network), **không cùng đơn vị** với latency nếu chưa quy đổi.
- `S_i`: số byte/weight dự kiến chiếm cache.

Có thể ước lượng **lợi ích latency kỳ vọng của lượt đọc đầu**:

\[
B_i = p_i \times \left(L_{\mathrm{miss},i} - L_{\mathrm{hit},i}\right)
\]

Để ưu tiên khi bộ nhớ có giới hạn, dùng chỉ số định hướng:

\[
\mathrm{priority}_i = \frac{B_i}{\max(S_i,\epsilon)}
\]

Chỉ số này là **latency tránh được trên đơn vị cache size**, không phải mô hình tài chính hoàn chỉnh. Phải đánh giá **chi phí nguồn để prewarm** riêng: nếu một key không được đọc, prewarming tạo thêm một lần load không cần thiết. Ngay cả khi key được đọc, prewarm thường **dời lần load từ lúc có request sang trước lúc nhận traffic**, không nhất thiết làm giảm tổng số query nguồn.

## 6. Ví dụ chọn key trong ngân sách giới hạn

Giả sử sau deploy chỉ được warm tối đa **50 MiB payload ước lượng** và tối đa **200 lượt gọi nguồn**, với dữ liệu thống kê giả định:

| Nhóm | Candidate | Xác suất được đọc sớm | Miss latency | Payload trung bình | Quyết định thử |
| --- | ---: | ---: | ---: | ---: | --- |
| Feature configuration | 10 | 99% | 30 ms | 2 KiB | Nạp tất cả 10 |
| Product detail hot | 100 | 85% | 60 ms | 12 KiB | Nạp 100 |
| Category page đầu | 20 | 70% | 200 ms | 80 KiB | Nạp 20 |
| Search hiếm | 20.000 | 1% | 150 ms | 40 KiB | Không nạp hàng loạt |
| Báo cáo tháng | 50 | 5% | 2.000 ms | 3 MiB | Chỉ nạp nếu có lịch sử truy cập/sự kiện rõ |

10 + 100 + 20 = **130 candidate** theo phương án ban đầu. Payload ước lượng:

~~~text
10 × 2 KiB       =     20 KiB
100 × 12 KiB     =  1.200 KiB
20 × 80 KiB      =  1.600 KiB
--------------------------------
Tổng payload     =  2.820 KiB ≈ 2,75 MiB
~~~

Con số này **không phải footprint heap/Redis**: còn key, metadata, serializer, allocator và dữ liệu tạm. Có thể warm 130 key trong ngân sách 200 lượt gọi, nhưng vẫn phải tôn trọng **QPS/concurrency của nguồn**, khả năng dữ liệu thay đổi trong lúc warm và đường điền cache có version đúng.

Một báo cáo 3 MiB được đọc 5% trường hợp có thể không đáng warm chỉ vì miss latency 2 giây; nếu 50 bản báo cáo đều được warm, tải nguồn và memory tăng đáng kể dù hầu hết không ai sử dụng.

## 7. Tạo một warm-up manifest có kiểm soát

Nên tách **kế hoạch candidate** khỏi **hành động nạp**. Ví dụ manifest logic:

~~~yaml
release: 2026-12-05-catalog-v2
cache_schema: product-details-v2
scope:
  tenant: acme
groups:
  - name: config
    max_keys: 10
  - name: hot-products
    max_keys: 100
  - name: category-first-pages
    max_keys: 20
limits:
  max_source_concurrency: 4
  max_source_qps: 20
  max_total_keys: 130
  deadline_seconds: 30
  stop_if_origin_error_rate_above: 0.05
~~~

Đây là **ví dụ biểu diễn kế hoạch**, không phải file cấu hình có sẵn hay giao thức runtime bắt buộc. Các ngưỡng là giả định để minh họa.

Manifest cần xác định:

- Phiên bản release, schema key/payload và cache group.
- Danh sách hoặc cách tạo candidate **có giới hạn**.
- Tenant/authorization scope và policy tránh PII.
- Ưu tiên nạp, ngân sách **QPS nguồn**, concurrency, timeout và retry.
- Budget cache memory/weight và số key tối đa.
- Điều kiện **ngừng warm-up** khi nguồn lỗi, quá tải hoặc cache eviction tăng.
- Cách đánh giá thành công, giảm phạm vi hoặc rollback.

Không nên coi manifest là một danh sách cứng dùng mãi. Sau một lần deploy mới, hot set và traffic có thể thay đổi; cập nhật candidate theo số liệu gần đây và bối cảnh release.

## 8. Luồng warm-up an toàn theo vòng đời triển khai

~~~mermaid
flowchart TD
    A[Nhận diện release / version cache mới] --> B[Chọn hot candidates có budget]
    B --> C[Kiểm tra schema và source consistency]
    C --> D[Warm có concurrency / QPS limit]
    D --> E{Value hợp lệ và đúng generation?}
    E -->|Có| F[Ghi cache với TTL và version]
    E -->|Không| G[Bỏ value cũ, ghi lỗi hoặc retry có kiểm soát]
    F --> H[Đo coverage, memory, error và origin QPS]
    G --> H
    H --> I{SLO và budget trong ngưỡng?}
    I -->|Có| J[Tăng traffic từng bước / tiếp tục rollout]
    I -->|Không| K[Dừng hoặc giảm warm-up; giữ lazy fallback]
~~~

### Trình tự điển hình

1. **Trước rollout:** quan sát traffic thực, chọn candidate và xác định key schema/version mới.
2. **Khởi động instance mới:** tạo cache, mở metrics và health check; không khởi động hàng nghìn tác vụ cùng lúc.
3. **Warm nhóm nhỏ quan trọng:** cấu hình, vài key hot và dữ liệu cần cho tuyến request quan trọng.
4. **Đánh giá nguồn:** theo dõi connection pool, latency, timeout, cache hit và memory.
5. **Tăng traffic theo canary/rolling:** nếu p95/p99 tăng, giảm warm-up concurrency hoặc tạm dừng.
6. **Khi rollout ổn định:** kết thúc warm-up batch, trở lại cache-aside/lazy load bình thường.

**Readiness không đồng nghĩa warm-up phải xong 100%.** Có thể cho instance nhận traffic sau khi đã đáp ứng những điều kiện kỹ thuật tối thiểu, rồi nạp tiếp nền. Chỉ đặt một phần warm-up thành điều kiện readiness khi chúng thật sự cần thiết, có thời hạn rõ và có fallback; nếu chờ vô hạn, rollout có thể tự gây outage.

## 9. Canary, rolling và blue-green: warm-up đúng tầng

### 9.1. Rolling deployment

Mỗi instance Caffeine mới cần làm nóng **một tập nhỏ cục bộ** nếu traffic sắp đến. Không nên để mọi instance cùng lúc gọi database để nạp toàn bộ top K. Các lựa chọn:

- Warm theo batch nhỏ tại từng instance với **ngân sách cluster**.
- Nếu có Redis L2, các instance ưu tiên lấy giá trị đúng schema từ Redis rồi populate L1.
- Chỉ warm key có khả năng được instance đó phục vụ, nếu có routing/partition thực tế.
- Cho traffic tăng dần để lazy loading và single-flight tự phát hiện hot set.

### 9.2. Canary deployment

Canary nhận một phần nhỏ traffic và có thể dùng cache schema mới. Trước khi tăng traffic 1% → 10% → 50%, đo:

- Hit rate và origin load của canary so với baseline.
- p95/p99 read latency, warm-up QPS, cache write errors.
- Version mismatch và serializer errors.
- Memory/eviction hoặc khả năng gây ảnh hưởng tới Redis dùng chung.

Không nên warm hàng triệu key v2 cho một canary 1% traffic khi phần lớn key chưa được đọc. Có thể bắt đầu với vài chục key và mở rộng nếu số liệu cho thấy có lợi.

### 9.3. Blue-green deployment

Với blue v1 vẫn phục vụ traffic, green v2 có thể warm **namespace mới**:

~~~text
Blue:
  product:v1:tenant:acme:id:42

Green:
  product:v2:tenant:acme:id:42
~~~

Không cần `FLUSHDB` để “dọn cache phiên bản cũ” trước khi green sẵn sàng. Key v1 và v2 có thể cùng tồn tại với TTL/giới hạn dung lượng phù hợp, giúp rollback an toàn hơn. Tuy nhiên, việc giữ hai namespace cùng lúc có thể **nhân đôi footprint** của hot set, vì thế phải quy hoạch headroom và eviction.

## 10. Khi đổi phiên bản: version hóa key khác version của dữ liệu nguồn

Cần tách **hai loại version**:

| Version | Biểu diễn | Công dụng |
| --- | --- | --- |
| **Cache schema/algorithm version** | `product:v2:...` | Bảo đảm format/value/logic tính phù hợp với code mới |
| **Source data version** | `sourceVersion=18` | Biết bản ghi nguồn đã thay đổi đến trạng thái nào |

Một key `v2` **không bảo đảm** dữ liệu nguồn mới: nó có thể chứa `sourceVersion=17` trong khi DB đã commit version 18. Ngược lại, dữ liệu nguồn version 18 cũng không tự phù hợp với serializer của v2.

### Migration không phải “sao chép mọi value cũ”

Nếu v2 chỉ thêm trường được dựng từ một bảng khác, copy JSON v1 rồi gắn trường default có thể tạo dữ liệu **sai**. Có thể lựa chọn:

1. **Recompute từ nguồn đủ mới** cho tập key ưu tiên.
2. **Chuyển đổi format** khi chứng minh được phép biến đổi bảo toàn ngữ nghĩa.
3. **Lazy migration:** đọc v1 và kiểm tra/chuyển đổi có điều kiện, rồi lưu v2.
4. **Dual read/dual write có kế hoạch:** giai đoạn chuyển tiếp để tránh cold miss, nhưng phải xử lý cùng transaction/version, không sinh dữ liệu mâu thuẫn.

Với bản sao có quyền riêng/PII, phải xác minh cả **quy tắc truy cập mới**, không chỉ cấu trúc bytes. Không copy value từ tenant này sang namespace tenant khác.

## 11. Tránh trùng công việc trong toàn cụm

Giả sử có 10 instance mới, mỗi instance warm top 500 product bằng cách gọi database:

~~~text
10 instance × 500 source loads = 5.000 source calls
~~~

Trong khi chỉ có 500 key duy nhất. Một chiến lược có Redis L2 và single-flight cục bộ có thể giảm nhiều công việc, nhưng **single-flight cục bộ không có nghĩa toàn cụm chỉ một loader**.

Một số cách tổ chức:

- **Một orchestrator cluster-wide** warm Redis L2 trước, các instance mới populate Caffeine từ L2 khi cần.
- **Sharding candidate set** theo key hoặc instance để không nhiều node nạp cùng source.
- **Distributed coordination** ở số key thực sự đắt; nếu dùng lock/lease phải xử lý timeout, fencing và leader crash.
- **Rate limiter chung** áp dụng lên nguồn, không chỉ giới hạn 4 thread trong mỗi instance.
- **Deduplication trong hàng đợi warm** để một key/generation có tối đa một job đang chạy.

Đánh đổi: điều phối toàn cụm thêm độ phức tạp và metadata. Nếu warm chỉ vài chục key rẻ, triển khai đơn giản có thể tốt hơn. Quyết định dựa trên tải nguồn, không đặt distributed lock cho mọi key chỉ vì có nhiều instance.

## 12. Chống warm-up trở thành cache stampede

Warm-up chính là các **lượt load chủ động**; nếu chạy thiếu giới hạn, nó có thể tạo stampede dù traffic người dùng còn thấp.

| Biện pháp | Vì sao cần |
| --- | --- |
| **Bounded candidate set** | Không tạo một job cho mọi bản ghi database |
| **Rate limit QPS nguồn** | Giữ tổng request tới DB/API dưới ngân sách |
| **Concurrency limit** | Không chiếm hết connection pool và CPU |
| **Batch nhỏ có backpressure** | Không tạo hàng triệu future chờ trong RAM |
| **Single-flight theo key** | Gộp warm job với live request đang miss cùng key |
| **TTL jitter** | Tránh tất cả entry vừa warm hết hạn lại cùng thời điểm |
| **Timeout và retry budget** | Không treo deployment khi nguồn lỗi |
| **Circuit breaker / kill switch** | Ngừng warm-up nhanh khi nguồn bất ổn |

Ví dụ giả định nguồn có capacity an toàn 200 query/giây và đang phục vụ 160 query/giây cho traffic thật. Warm-up **không** được mặc định dùng trọn 200 query/giây thêm vào. Một hạn mức riêng như 20 query/giây chỉ mang tính minh họa; phải có **headroom** cho traffic thật, biến động và retry.

### Warm không nên cạnh tranh công bằng với request thật

Nếu cả warm-up và user request dùng chung semaphore 8 permit, warm-up có thể chiếm cả 8 permit trong giai đoạn đỉnh. Nên dành ưu tiên cho **traffic người dùng**, ví dụ có limiter/queue riêng cho warm hoặc cấp một phần nhỏ tổng ngân sách cho công việc nền. Khi nguồn tải cao, tự giảm warm QPS hoặc tạm ngưng.

## 13. Caffeine: làm nóng cache cục bộ

Với Caffeine, warm-up một key bằng loader có thể giống một cache miss được chủ động kích hoạt:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

final class ProductLocalCache {
    private final ProductRepository repository;
    private final Cache<Long, ProductDto> products = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

    ProductLocalCache(ProductRepository repository) {
        this.repository = repository;
    }

    ProductDto getProduct(long id) {
        return products.get(id, repository::loadDetail);
    }

    void warmOne(long id) {
        // Nếu key đã có, dùng hit; nếu chưa có, chạy loader theo key.
        products.get(id, repository::loadDetail);
    }
}
~~~

Trong ví dụ, repository và DTO là thành phần giả định; loader phải tuân thủ version/nguồn đọc và xử lý not found phù hợp. `Cache.get(key, mappingFunction)` giúp đồng bộ tính giá trị cho **cùng key trong cache Caffeine đó**, nhưng không giới hạn tổng số key khác nhau đang nạp và không điều phối giữa các JVM.

### Chạy warm-up có giới hạn

Một vòng warm-up có thể được điều phối như sau:

~~~text
candidateIds = top 100 ID đã xác minh
maxConcurrentLoads = 4
maxWarmQps = 20
maxDuration = 30 giây

for mỗi batch tối đa 4 ID:
    nếu nguồn lỗi nhiều hoặc hết budget -> dừng
    chỉ nạp key còn thiếu hoặc không đạt version yêu cầu
    ghi metric success/miss/failure/bytes
    cho phép user request ưu tiên dùng tài nguyên
~~~

Đây là **pseudocode của scheduler**, không phải API Caffeine. Không tạo hàng nghìn future trong một `ExecutorService` có queue vô hạn rồi chỉ giới hạn 4 worker: số job chờ vẫn có thể làm tốn bộ nhớ. Giới hạn cả **số job trong queue** và số lượt thực thi.

### Từng JVM có working set riêng

Khi app-A và app-B đều warm top 100, hai Caffeine instance chứa **bản sao riêng**, tiêu thụ bộ nhớ riêng. Nếu Redis L2 đã có value đúng phiên bản, nên cân nhắc đưa L2 vào loader để giảm database load, nhưng vẫn phải kiểm tra độ mới.

## 14. Redis: warm trước namespace mới mà không xóa namespace cũ

Một ví dụ lệnh Redis cho release v2:

~~~redis
# V2 dùng serializer và cache key mới. Payload đã được lấy từ nguồn
# và kiểm tra nguồn/phiên bản trước khi ghi.
SET product:v2:tenant:acme:id:42 \
  '{"id":42,"price":149000,"currency":"VND","sourceVersion":18}' EX 267

SET product:v2:tenant:acme:id:43 \
  '{"id":43,"price":89000,"currency":"VND","sourceVersion":11}' EX 294
~~~

Backslash ở đây là ký hiệu xuống dòng khi trình bày; khi chạy Redis CLI thực tế có thể đặt mỗi `SET` trên một dòng. TTL 267/294 giây chỉ minh họa **jitter riêng từng entry** để các key warm cùng lúc không lại hết hạn cùng thời điểm.

### Không ghi đè bản mới hơn

Trong lúc warm:

~~~text
T1  Warm job đọc database/replica, nhận product 42 sourceVersion=18.
T2  Writer cập nhật nguồn, commit version 19.
T3  Live request cập nhật cache v2 thành version 19.
T4  Warm job cũ SET v2 thành version 18.

Kết quả: cache bị ghi lùi nếu không có bảo vệ.
~~~

**Warm-up là một writer cache**, nên phải tuân thủ cùng cơ chế nhất quán như mọi loader:

- Lấy dữ liệu từ nguồn đủ mới theo contract, tránh replica lag khi cần version.
- Kiểm tra generation/schema trước khi công bố.
- Nếu cache chứa version mới hơn, **không overwrite bằng version cũ**.
- Dùng compare-and-set nguyên tử hoặc generation/fencing phù hợp khi nhiều writer cạnh tranh.
- Không coi `SET NX` là bằng chứng về độ mới: `NX` giúp không thay entry hiện có nhưng vẫn có thể điền **bản cũ vào key đang trống** nếu không kiểm soát phiên bản nguồn.

Redis `MULTI/EXEC` chỉ nhóm lệnh Redis, không làm database transaction và Redis trở thành một commit nguyên tử chung. Nếu nguồn dữ liệu vừa thay đổi, invalidation/update đúng sau commit vẫn bắt buộc.

## 15. Spring Cache: làm nóng qua đúng proxy và đúng CacheManager

Spring Cache thường được kích hoạt bởi `@Cacheable`:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetailsV2", key = "#p0 + ':' + #p1")
    public ProductDto getDetail(String tenantId, Long productId) {
        return repository.loadDetail(tenantId, productId);
    }
}

@Component
public class ProductWarmup {
    private final ProductQueryService queryService;

    public ProductWarmup(ProductQueryService queryService) {
        this.queryService = queryService;
    }

    public void warmOne(String tenantId, Long productId) {
        // Gọi qua Spring bean được proxy, không tự gọi nội bộ.
        queryService.getDetail(tenantId, productId);
    }
}
~~~

Ví dụ giả định Spring đã bật cache, `CacheManager` có cache name `productDetailsV2` và key/TTL được cấu hình đúng. **Đừng gọi method `@Cacheable` từ một phương thức khác trong cùng object** rồi nghĩ cache proxy chắc chắn chạy: self-invocation thường bỏ qua proxy mặc định.

### Nạp qua annotation hay put trực tiếp?

**Gọi `@Cacheable` qua proxy** có ưu điểm dùng cùng loader/key logic như read path. Nhưng phải xác minh đường đọc thật, transaction, Redis/Caffeine provider, null, exception và TTL. Nếu warm-up cần thêm metadata như version, có thể dùng `CacheManager.getCache(...).put(key, value)` hoặc adapter chuyên dụng sau khi xác minh correctness; **đừng dựng key khác với key do `@Cacheable` sử dụng**.

### Khi dùng RedisCacheManager

Cache name `productDetailsV2` cần prefix và TTL rõ:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(5))
        .computePrefixWith(name -> "app:" + name + ":");

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .cacheDefaults(config)
        .build();
~~~

Thời hạn này là **cố định** theo cấu hình, chưa phải jitter per-entry. Tùy Spring Data Redis/provider có thể hỗ trợ TTL động theo entry hoặc dùng một adapter Redis chủ động đặt `Duration`. Cần tránh việc một nhánh warm-up dùng TTL ngẫu nhiên nhưng nhánh `@Cacheable` vẫn dùng TTL cố định khiến nhiều entry hết hạn đồng loạt.

## 16. Làm nóng không có nghĩa bypass quyền truy cập

Warm-up thường chạy bằng **tài khoản hệ thống** thay vì một người dùng thật. Điều này có rủi ro nếu value được cache theo scope người dùng:

~~~text
Sai:
  warm với quyền admin -> key "dashboard:42"
  user thường đọc "dashboard:42" -> nhận dữ liệu admin đã cache

Đúng về nguyên tắc:
  key và dữ liệu được phân tách theo tenant, scope/permission
  và mọi tham số có thể làm thay đổi kết quả.
~~~

Chỉ prewarm **dữ liệu có quyền chia sẻ phù hợp** (public/tenant-scoped hoặc role-scoped đã được kiểm soát). Đối với dữ liệu riêng theo user, cần một chính sách đặc biệt có ủy quyền rõ ràng; không warm hàng loạt hồ sơ cá nhân, token, phiên đăng nhập hoặc kết quả chứa PII chỉ để tăng hit rate.

Thêm một guard hữu ích: trong manifest, mỗi nhóm cache ghi rõ **data classification**, tenant scope, key policy và chủ sở hữu nghiệp vụ. Không để một job chạy nền “đọc được tất cả” vô tình biến thành kênh công bố dữ liệu cho các request khác.

## 17. Warm-up, TTL và thời điểm hết hạn đồng loạt

Nếu chủ động ghi 10.000 key với TTL 300 giây trong 2 giây, ta lại tạo một nhóm deadline tập trung **sau 5 phút**. Warm-up có thể chỉ chuyển đợt dồn tải từ lúc rollout sang sau TTL.

Biện pháp:

1. **TTL jitter theo entry:** ví dụ mỗi key lấy 240–300 giây nếu 300 giây là giới hạn tuổi sau ghi.
2. **Dàn batch warm:** không nạp tất cả vào cùng mili giây.
3. **Refresh có kiểm soát:** chỉ làm mới nhóm key thực sự nóng, phân tán thời gian gọi nguồn.
4. **Single-flight theo key:** khi một key cuối cùng hết hạn, các request cùng miss chia sẻ lượt load.
5. **Giới hạn tổng số source loads:** vừa cho live requests vừa cho warm/refresh jobs.

**TTL jitter chỉ phân tán thời điểm hết hạn của nhiều key**, không ngăn hàng trăm request cùng miss **một hot key**. Nó cũng không thay thế invalidation khi dữ liệu nguồn đổi.

## 18. Khi dữ liệu nguồn thay đổi ngay trong lúc warm

Ví dụ một danh sách sản phẩm được warm trước khi ứng dụng green nhận traffic:

~~~text
T1  Green bắt đầu tải category keyboard (snapshot S1).
T2  DB commit chuyển product 42 từ keyboard sang accessory (snapshot S2).
T3  Event invalidation cho keyboard được xử lý.
T4  Warm job vẫn đang xây S1, rồi ghi category v2 bằng snapshot cũ.
T5  Green nhận traffic và có thể trả S1.
~~~

Đây là **stale repopulation**: thao tác invalidation đúng nhưng một loader cũ ghi trở lại sau event.

### Cách xử lý

- **Generation trong key:** warm job đọc generation trước khi tải và chỉ ghi dưới **key của generation đó**; sau event, request mới dùng generation mới.
- **Kiểm tra version/snapshot watermark:** nếu warm result không đạt mốc yêu cầu, không công bố.
- **Version-aware compare-and-set:** không để value cũ ghi đè value mới hơn, kể cả khi completion đến muộn.
- **Read source đủ mới:** replica chậm có thể trả snapshot cũ ngay cả khi cache đã tăng generation.
- **TTL hữu hạn:** giảm thời gian tồn tại bản sai trong chính sách eventual consistency, nhưng không bảo đảm người dùng vừa ghi thấy bản mới.

Với query danh sách/search, chỉ theo dõi ID đang có trong kết quả **không đủ** khi bản ghi mới lọt vào filter hoặc đổi vị trí sort. Cần dependency theo predicate/group hoặc snapshot generation cho nhóm query.

## 19. Các trường hợp warm-up không nên chạy hoặc nên dừng

Warm-up phải có **điều kiện ngừng**:

- Nguồn đang vượt ngưỡng CPU, DB connection usage hoặc p95 load latency.
- Redis gần `maxmemory` và eviction tăng cao: warm key mới đang đẩy mất working set hiện tại.
- Cache schema/serializer mới có lỗi: warm chỉ nhân rộng payload không dùng được.
- Source replica quá trễ so với version yêu cầu.
- Lượng candidate vượt ngân sách hoặc dữ liệu lịch sử hotness đã quá cũ.
- Lỗi quyền/tenant mapping, PII hoặc không xác minh được scope dữ liệu.
- Release bị rollback hoặc generation không còn là active.
- Một incident đang xảy ra: tiếp tục warm chỉ làm hạ tầng khó phục hồi.

**Không nên rollback database hay dừng toàn bộ service chỉ vì nạp một số key nền bị lỗi**, trừ khi đã có contract rõ rằng ứng dụng không thể hoạt động an toàn nếu thiếu tập dữ liệu đó. Thông thường, warm-up lỗi sẽ được ghi nhận, dừng/giảm tốc và request sau đó tiếp tục dùng lazy loading với timeout/fallback phù hợp.

## 20. Theo dõi kết quả warm-up: coverage không phải hit rate

Một dashboard hữu ích:

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `warmup_candidates_total` | Kế hoạch có bao nhiêu key cần thử? |
| `warmup_started_total` | Bao nhiêu job thực sự được bắt đầu? |
| `warmup_success_total` | Bao nhiêu key đã được điền/được xác nhận hợp lệ? |
| `warmup_failure_total` | Lỗi nguồn, cache write, serializer, version hay timeout? |
| `warmup_skipped_total` | Có bao nhiêu key đã nóng sẵn, quá lớn, sai scope hoặc hết budget? |
| `warmup_duration_seconds` | Mất bao lâu để đạt nhóm key ưu tiên? |
| `warmup_source_qps` và concurrent loads | Warm-up có tạo quá tải nguồn không? |
| `warmup_bytes_estimated` | Bao nhiêu memory/weight được tạo thêm? |
| Cache L1/L2 hit/miss | Những entry vừa warm có thực sự được tái sử dụng? |
| `origin_load_total`, origin QPS peak | Load đỉnh khi chuyển traffic có giảm không? |
| p50/p95/p99 API latency | Độ trễ người dùng thay đổi ra sao? |
| Eviction count, heap/GC, Redis memory | Warm-up có đẩy mất key hữu ích khác không? |
| Stale hit / version mismatch | Warm-up có công bố snapshot đã cũ không? |

**Coverage** có thể được tính là:

\[
\mathrm{warmup\ coverage}
= \frac{\mathrm{candidate\ keys\ được\ xác\ nhận\ hợp\ lệ}}
{\mathrm{candidate\ keys\ đủ\ điều\ kiện}}
\]

Ví dụ 90/100 candidate đạt thì coverage 90%. Nhưng **90% coverage không chứng minh 90% traffic hit**: 10 key chưa warm có thể chứa 80% request. Nên đo thêm **traffic-weighted coverage** hoặc hit rate của endpoint thực tế khi ramp-up.

### Một phép đo trước/sau giả định

~~~text
Không warm-up:
  60 giây đầu: origin peak = 350 QPS
  GET product p99 = 420 ms

Selective warm-up với budget 20 source QPS:
  60 giây đầu: origin peak = 210 QPS
  GET product p99 = 180 ms

Đổi lại:
  130 lượt load được thực hiện chủ động trước chuyển traffic
  Redis/Caffeine memory tăng theo số entry thật giữ lại
~~~

Đây là **số liệu minh họa**. Muốn xác định tác động thật cần so sánh cùng release, traffic, trạng thái Redis/source, memory và tần suất cập nhật. Không được kết luận giảm origin peak nghĩa là tổng source calls đã giảm.

## 21. Kiểm thử warm-up theo tình huống rollout

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Caffeine instance mới trống | Chỉ warm candidate, không đòi copy toàn bộ cache instance cũ |
| Redis L2 đã có value v2 hợp lệ | Không truy vấn DB thừa; có thể dùng L2 để warm L1 |
| Redis chỉ có v1, code green dùng v2 | Không deserialize v1 bằng logic v2 không tương thích |
| Warm batch có 100 key nhưng concurrency limit 4 | Không vượt số lượt load nguồn đồng thời được cấp |
| Nguồn vượt ngưỡng latency/error | Warm giảm tốc hoặc dừng, không làm nghẽn live requests |
| Hai instance cùng warm một hot key | Có cơ chế dedup/giới hạn tải phù hợp hoặc số tải trùng nằm trong ngân sách |
| Writer commit version 19 trong khi warm đọc 18 | Không ghi đè value 19 bằng snapshot 18 |
| Danh sách bị đổi membership giữa lúc warm | Generation/snapshot check tránh trả danh sách cũ trái contract |
| Negative cache ABSENT từ trước khi INSERT | Không warm và giữ ABSENT cũ sau khi sản phẩm được tạo |
| Warm timeout hoặc Redis write lỗi | Job được ghi nhận, có fallback lazy, không báo hoàn tất giả |
| Payload vượt size limit | Bỏ qua hoặc đưa vào nhóm cache phù hợp; không đẩy hot set ra hàng loạt |
| Rollback green sang blue | Blue vẫn đọc namespace v1 đúng; key v2 có TTL/cleanup |
| Health check khi warm còn chạy | Readiness theo contract, không treo vô hạn do một key lạnh |
| Tenant có dữ liệu riêng | Không lộ dữ liệu qua key scope sai hoặc thông qua token hệ thống |

### Kiểm thử race có kiểm soát

Đặt barrier/latch để tạo đúng thứ tự:

~~~text
1. Warm leader bắt đầu source read cho product:42, giữ kết quả version 18.
2. Writer khác commit version 19.
3. Invalidation/update cache version 19 hoàn thành.
4. Thả warm loader để nó cố ghi version 18.
5. Kiểm tra cache không bị ghi lùi và read có minVersion=19 không thấy 18.
~~~

Một test tuần tự “chạy warm rồi update” không bắt được lỗi stale repopulation; phải tạo race về **thứ tự hoàn tất**.

## 22. Bài tập thực hành

### Bài A — Chọn 3 nhóm warm ưu tiên

Sau deploy, ứng dụng có config key 5 KiB được mọi request dùng, 100 product detail đang hot, 20.000 query tìm kiếm ít lặp và 30 báo cáo 4 MiB. Bạn chỉ được dùng 100 MiB ngân sách và 300 source calls. Chọn tập ưu tiên đầu.

**Gợi ý:** config và một số product detail hot thường đáng warm trước; search tùy biến và báo cáo hiếm sử dụng không nên được chọn chỉ vì miss đắt. Cần dữ liệu p(read soon), size và source cost để chốt.

### Bài B — Đổi serializer

Cache v1 chứa DTO không có `currency`, v2 bắt buộc có `currency`. Có nên copy JSON v1 sang key v2 và tự đặt `currency="VND"` cho mọi sản phẩm?

**Gợi ý:** không khi chưa chứng minh dữ liệu nguồn luôn dùng VND và giá trị cũ phù hợp logic mới. Nên recompute từ nguồn hoặc biến đổi được kiểm chứng bằng schema/version.

### Bài C — Mười instance cùng prewarm

Mỗi instance warm 500 key giống nhau qua database. Có thể có bao nhiêu source calls nếu không có tầng cache chung hoặc điều phối? Đề xuất hai cách giảm tải.

**Gợi ý:** có thể tới 5.000 lượt; warm Redis L2 một lần rồi populate L1, phân chia candidate theo instance, dùng rate limiter cluster hoặc dedup job.

### Bài D — Warm-up làm tăng hit rate nhưng tăng eviction

Sau warm, hit rate tăng 2 điểm phần trăm, nhưng Redis eviction tăng gấp đôi và các key quan trọng bị tải lại liên tục. Có nên xem warm-up thành công?

**Gợi ý:** chưa. Đo origin load, p95/p99, memory, eviction hot key và độ mới; giảm tập candidate hoặc tách ngân sách cache group.

### Bài E — Dữ liệu vừa thay đổi

Warm job đọc version 10, writer khác commit version 11 rồi cache `SET` version 11. Warm job sau đó ghi version 10. Vì sao `SET NX` không giải quyết tất cả các trường hợp?

**Gợi ý:** `NX` ngăn overwrite nếu key **đang tồn tại**, nhưng khi key trống, value cũ vẫn có thể được công bố. Cần version/generation/fencing và nguồn đủ mới.

### Bài F — Readiness và timeout

Startup phải warm 5.000 entry, nhưng database bị quá tải và mỗi entry mất 2 giây. Nếu readiness đợi tất cả 5.000 entry vô hạn, chuyện gì xảy ra khi rollout?

**Gợi ý:** instance mới không sẵn sàng, số instance cũ có thể giảm trong rolling deploy, làm giảm capacity phục vụ và kéo dài outage. Chỉ bắt buộc minimal critical set, có timeout/abort và lazy fallback.

### Bài G — TTL sau warm

Một batch 10.000 key được warm trong 2 giây với cùng TTL 300 giây. Việc warm có loại được dồn tải sau 5 phút không?

**Gợi ý:** không; có thể chỉ dời đỉnh tải tới lúc TTL hết. Dùng TTL jitter theo entry, dàn batch và single-flight cho hot key.

## 23. Checklist triển khai production

- [ ] Xác định rõ **lý do cache lạnh**: local cache instance mới, namespace mới, Redis mất dữ liệu hay thuật toán dẫn xuất đổi.
- [ ] Có hot-key candidates dựa trên read frequency/recency, chi phí miss, size và xác suất được đọc sớm.
- [ ] Phân nhóm và đặt ngân sách theo tenant, endpoint, cache group; không warm toàn bộ database.
- [ ] Manifest nêu rõ release/schema version, giới hạn QPS, concurrency, memory/weight và deadline.
- [ ] Cơ chế warm có kill switch, retry budget, timeout và ưu tiên traffic người dùng.
- [ ] Không chặn readiness vô thời hạn; chỉ warm tập tối thiểu thực sự bắt buộc trước nhận traffic.
- [ ] Caffeine L1 được xét theo từng JVM; Redis L2 theo shared keyspace và cluster budget.
- [ ] Có cách dedup/coalesce warm job với live cache miss khi cùng key.
- [ ] Với đổi schema, cache key hoặc serializer được version hóa; rollback không cần flush toàn Redis.
- [ ] Value warm dùng nguồn dữ liệu đủ mới; kiểm tra source version/generation khi có ghi đồng thời.
- [ ] Không để warm loader cũ ghi đè entry mới hơn; chống stale repopulation.
- [ ] Giữ key đúng tenant, quyền và tham số; tránh warm PII/session/personalized results không được phép.
- [ ] TTL, jitter, eviction và capacity được đánh giá để warm không đẩy mất hot set.
- [ ] Có fallback lazy loading khi warm lỗi và không giả vờ cache đã sẵn sàng.
- [ ] Đo coverage, hit L1/L2, source QPS peak, p95/p99, memory, eviction, lỗi và stale result.
- [ ] Kiểm thử canary/rolling/blue-green, warm song song nhiều instance, rollback và concurrency race.

## Tổng kết

**Làm nóng có chọn lọc sau triển khai hoặc đổi phiên bản** là đưa **những cache entry có xác suất được sử dụng và lợi ích latency cao nhất** vào cache trước khi traffic thật tạo cold misses. Nó đặc biệt hữu ích khi JVM/Caffeine vừa khởi động, Redis thay namespace, schema/serializer hoặc thuật toán dẫn xuất thay đổi. Tuy nhiên, warm-up **không phải nạp toàn bộ dữ liệu**: cần hotness, size, source cost, deadline, rate limit, concurrency, memory budget và đường rollback rõ ràng. Với Caffeine, mỗi instance có cache riêng; với Redis L2, nhiều instance có thể chia sẻ kết quả nhưng vẫn cần điều phối; với Spring Cache, phải warm qua đúng loader/proxy và đúng key. Mọi warm job cần tuân thủ **version/generation, invalidation sau commit, quyền truy cập và TTL** để không công bố dữ liệu stale. Hãy đánh giá theo **traffic-weighted coverage, origin peak, p95/p99, eviction, cache memory và độ mới thực tế**, không chỉ số key đã được nạp.
