# Cache lạnh và tải dồn lên nguồn dữ liệu

Cache giúp giảm độ trễ và số lần truy cập database hoặc dependency. Nhưng khi cache lạnh, bị xóa, restart hoặc nhiều key hết hạn cùng lúc, request không còn được phục vụ từ cache mà dồn về nguồn dữ liệu. Nếu nhiều request cùng tải một key mà không có cơ chế phối hợp, mỗi request có thể tự truy vấn origin. Hiện tượng này thường được gọi là cache stampede hoặc thundering herd. Một cache được thiết kế để giảm tải có thể trở thành nguyên nhân khiến database quá tải đúng lúc hệ thống cần phục hồi.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, kiểm thử cache và trạng thái tạm cần xem cache miss như một failure mode có thể khuếch đại tải. Bài học này giải thích vì sao cache lạnh tạo áp lực lên nguồn dữ liệu, cách bảo vệ origin, cách làm nóng cache có kiểm soát và cách thiết kế reliability test để đo SLI/SLO, tính đúng đắn dữ liệu và quá trình phục hồi.

## 1. Cache lạnh và hiện tượng tải dồn

Cache lạnh (cold cache) là trạng thái cache chưa có các entry cần thiết cho workload hiện tại. Trạng thái này có thể xuất hiện khi:

- Ứng dụng hoặc cache cluster vừa khởi động lại và bộ nhớ cache trống.
- Cache bị flush trong quá trình bảo trì hoặc thay đổi schema/key version.
- Nhiều entry hết TTL cùng lúc.
- Một node cache bị mất và traffic chuyển sang node hoặc shard khác chưa có dữ liệu nóng.
- Deployment đổi namespace/cache key khiến dữ liệu cũ không còn được tái sử dụng.
- Workload thay đổi đột ngột, truy cập nhiều key mới hoặc một nhóm tenant mới.
- Cache eviction xảy ra do thiếu memory hoặc chính sách eviction.

Khi cache hit, request thường được phục vụ nhanh từ cache. Khi cache miss, ứng dụng phải đọc từ origin như database, service khác hoặc object store. Nếu một key nóng vừa hết hạn và hàng trăm request cùng đến, tất cả có thể đồng thời tải cùng một dữ liệu. Nếu nhiều key cùng hết hạn, lượng truy vấn đến origin có thể tăng trên diện rộng.

Các thuật ngữ liên quan:

- **Cold cache:** cache thiếu các entry cần cho workload.
- **Cache stampede:** nhiều request đồng thời tải lại cùng một entry đang thiếu/hết hạn.
- **Thundering herd:** nhiều client hoặc worker cùng thức dậy và gọi một dependency sau một sự kiện chung.
- **Cache avalanche:** nhiều entry hết hạn gần cùng thời điểm, làm miss rate tăng đột ngột trên nhiều key.
- **Hot key:** một key nhận tỷ trọng request lớn; miss hoặc refresh key này có thể tạo tải đáng kể.

## 2. Vì sao cache miss có thể khuếch đại tải

Giả sử ứng dụng nhận 8.000 request/giây. Khi cache nóng, hit ratio là 98%, nên chỉ một phần nhỏ request cần đọc origin. Nếu cache lạnh và hit ratio giảm về 20%, lượng request cần đọc origin tăng mạnh. Nếu mỗi lần tải dữ liệu còn gọi thêm nhiều dependency hoặc nhiều request cùng tải một key, fan-out thực tế còn cao hơn.

Có thể ước lượng đơn giản:

\[
Origin\ QPS \approx Incoming\ QPS \times Miss\ Ratio \times Read\ Fanout
\]

Trong đó `Read Fanout` là số lần gọi origin trung bình cho mỗi cache miss trước khi tính đến request trùng lặp, retry hoặc batching. Công thức chỉ là ước lượng tổng quát; với stampede, cần thêm hệ số khuếch đại do nhiều loader cùng tải một key.

Ví dụ: 8.000 request/giây, miss ratio 80%, mỗi miss gọi trung bình 1,5 truy vấn origin thì tải ước tính là 9.600 truy vấn/giây. Nếu cùng một hot key có 200 request đồng thời và mỗi request tự tải, một lần cache miss logic có thể tạo 200 truy vấn trùng thay vì một truy vấn.

Điều này tạo vòng lặp nguy hiểm:

1. Cache miss tăng, origin nhận nhiều truy vấn.
2. Origin chậm hơn, thời gian tải cache entry kéo dài.
3. Request chờ lâu hơn và nhiều request mới tiếp tục miss.
4. Thread pool, connection pool hoặc queue của ứng dụng bị chiếm dụng.
5. Timeout và retry làm tải tăng thêm.
6. Origin quá tải, cache không thể được làm nóng lại và tỷ lệ miss tiếp tục cao.

Do đó, hit ratio đơn lẻ không đủ để đánh giá khả năng chịu lỗi. Cần đo origin QPS, số loader đồng thời, thời gian chờ refresh, queue, latency và trạng thái nguồn dữ liệu.

## 3. Phân biệt cold start, stampede và cache avalanche

Ba hiện tượng có liên quan nhưng cách xử lý khác nhau:

| Hiện tượng | Mẫu hình | Rủi ro chính | Biện pháp ưu tiên |
|---|---|---|---|
| Cold start | Cache trống sau restart/deploy | Nhiều key cần được nạp lại | Warm-up có giới hạn, rate limit, mở traffic theo giai đoạn |
| Stampede | Nhiều request đồng thời tải cùng key | Truy vấn origin trùng lặp | Request coalescing, singleflight, lock có kiểm soát |
| Avalanche | Nhiều key hết hạn gần cùng lúc | Miss ratio tăng trên diện rộng | TTL jitter, refresh-ahead, stale serving, bảo vệ origin |

Một hệ thống có thể gặp cả ba cùng lúc. Ví dụ, cache cluster restart tạo cold start; TTL được thiết lập giống nhau khiến nhiều key hết hạn đồng thời; các key phổ biến lại bị stampede khi request đồng loạt tới.

## 4. Request coalescing và singleflight

Request coalescing (hay singleflight) gộp nhiều yêu cầu tải cùng một key thành một lần tải. Request đầu tiên trở thành loader; các request còn lại chờ kết quả hoặc nhận stale value nếu policy cho phép.

Luồng cơ bản:

1. Request đọc cache theo key.
2. Nếu có entry hợp lệ, trả về cache hit.
3. Nếu miss, kiểm tra xem đã có loader đang xử lý key này chưa.
4. Nếu có, đăng ký làm waiter và chờ kết quả trong giới hạn.
5. Nếu chưa có, request hiện tại trở thành loader và đọc origin.
6. Loader ghi entry vào cache theo cách an toàn, sau đó thông báo kết quả cho các waiter.
7. Nếu loader thất bại, waiter nhận lỗi hoặc stale value theo policy; không tạo một đợt loader mới không giới hạn.

Singleflight trong một process chỉ gộp request trên cùng instance. Nếu ứng dụng có 20 instance, mỗi instance vẫn có thể tạo một loader cho cùng key. Với hot key có tải lớn, cần cân nhắc phối hợp giữa instance qua distributed lock, refresh service hoặc cơ chế cache hỗ trợ atomic coordination.

Không nên dùng distributed lock một cách máy móc. Lock có thể hết lease khi loader còn chạy; loader cũ và loader mới có thể cùng ghi. Nếu dùng lock, cần token/owner identity, thời hạn hợp lý, thao tác release có kiểm tra token và cơ chế fencing/version để ngăn loader cũ ghi đè dữ liệu mới. Khi không thể bảo đảm các điều kiện này, request coalescing theo shard hoặc stale serving có thể an toàn hơn.

## 5. TTL jitter để tránh nhiều key hết hạn cùng lúc

Nếu mọi cache entry được tạo cùng lúc với TTL giống nhau, chúng có thể hết hạn đồng loạt. TTL jitter thêm độ ngẫu nhiên vào thời gian sống để phân tán thời điểm refresh.

Ví dụ:

\[
TTL_{effective} = TTL_{base} + Random(-j, +j)
\]

Trong đó `j` là biên độ jitter được chọn theo policy. Có thể dùng jitter theo tỷ lệ phần trăm thay vì số giây cố định. Jitter cần giữ TTL trong giới hạn freshness cho phép; không được kéo dài dữ liệu vượt quá thời gian nghiệp vụ chấp nhận.

TTL jitter giúp giảm avalanche giữa nhiều key. Nó không ngăn stampede trên một hot key đơn lẻ khi key đó hết hạn. Với hot key, cần kết hợp request coalescing, stale-while-revalidate hoặc refresh-ahead.

## 6. Stale-while-revalidate và stale-if-error

Với dữ liệu cho phép cũ trong một khoảng thời gian, hệ thống có thể tiếp tục trả stale value trong khi một loader cập nhật cache.

- **Stale-while-revalidate:** entry đã qua soft TTL nhưng chưa qua hard TTL vẫn được trả cho caller; một loader nền làm mới dữ liệu.
- **Stale-if-error:** khi origin lỗi, hệ thống có thể trả entry cũ trong giới hạn đã định thay vì làm request thất bại.
- **Soft TTL / hard TTL:** soft TTL đánh dấu lúc nên refresh; hard TTL xác định giới hạn cuối cùng mà dữ liệu không còn được phép phục vụ.

Ví dụ, trang catalog có thể chấp nhận giá trị mô tả sản phẩm cũ vài chục giây, trong khi giá thanh toán hoặc số dư tài khoản có thể cần đọc từ nguồn nhất quán hơn. Không được dùng stale value nếu nó có thể gây quyết định nghiệp vụ sai, vi phạm quyền truy cập hoặc thực hiện giao dịch với giá/trạng thái không còn hợp lệ.

Mỗi cache entry nên mang metadata đủ để xác định freshness: `created_at`, `soft_expires_at`, `hard_expires_at`, version hoặc source revision. Không nên chỉ dựa vào TTL của cache backend nếu ứng dụng cần phân biệt fresh và stale.

## 7. Refresh-ahead và cache warming có kiểm soát

**Refresh-ahead** làm mới entry trước khi hết hạn, thường dựa trên độ phổ biến, thời gian tải origin hoặc xác suất entry sắp được truy cập. Cách này giảm số request gặp miss nhưng có thể lãng phí tải nếu refresh mọi key.

**Cache warming** nạp trước một tập key dự kiến được truy cập sau restart, deployment hoặc chuyển traffic. Warming nên dựa trên danh sách hot key hoặc dữ liệu quan trọng, không quét toàn bộ database một cách không giới hạn.

Nguyên tắc warming an toàn:

- Chọn tập key dựa trên traffic thực tế, phân bố tenant và hành trình quan trọng.
- Giới hạn concurrency và QPS tới origin.
- Chia batch, có pause/backoff khi origin latency hoặc error rate tăng.
- Ưu tiên dữ liệu có lợi ích cao và có thể cache an toàn.
- Không làm nóng bằng cách ghi đè entry mới hơn bằng dữ liệu cũ từ job chạy chậm.
- Đo tiến độ, lỗi, cache hit ratio và origin load trong suốt quá trình.
- Mở traffic dần khi cache và origin ổn định.

Warming không nên là điều kiện duy nhất để hệ thống sẵn sàng. Nếu cache warm-up chưa xong, ứng dụng vẫn cần bảo vệ origin và có degraded behavior hợp lý.

## 8. Bảo vệ origin khi cache lạnh

Ngay cả khi có coalescing và TTL jitter, cache miss vẫn có thể vượt khả năng nguồn dữ liệu. Cần các giới hạn bảo vệ ở đường gọi origin:

- **Concurrency limit:** giới hạn số truy vấn cache fill đồng thời.
- **Rate limit:** giới hạn QPS theo dependency, key class hoặc tenant.
- **Bulkhead:** tách pool/thread cho cache fill khỏi request path quan trọng.
- **Bounded queue:** giới hạn số refresh đang chờ; từ chối hoặc bỏ refresh ít quan trọng khi đầy.
- **Circuit breaker:** tạm ngừng gọi origin khi lỗi/latency vượt ngưỡng.
- **Load shedding:** từ chối sớm request không thể phục vụ an toàn thay vì giữ worker vô hạn.
- **Timeout và deadline:** giới hạn thời gian tải; không để loader treo vô thời hạn.
- **Retry budget với backoff/jitter:** tránh retry storm khi origin suy giảm.
- **Admission control:** chỉ cho phép refresh khi còn capacity và quota phù hợp.

Khi queue đầy, hệ thống phải có policy rõ: trả stale value, trả lỗi tạm thời hoặc bỏ refresh nền. Không nên xếp hàng vô hạn vì queue chỉ chuyển quá tải thành độ trễ và tiêu thụ memory.

## 9. Negative caching và key cardinality

Một nguồn dữ liệu có thể bị tải quá mức bởi những key không tồn tại. Nếu mọi request cho một ID không hợp lệ đều đi xuống database, kẻ gọi hoặc lỗi ứng dụng có thể tạo ra nhiều truy vấn vô ích.

Negative caching lưu kết quả “không tìm thấy” trong thời gian ngắn để giảm truy vấn lặp. Cần cẩn trọng:

- TTL thường ngắn hơn dữ liệu tồn tại thật để bản ghi mới có thể xuất hiện đúng lúc.
- Phân biệt not-found với lỗi timeout/5xx; không cache lỗi tạm thời như thể dữ liệu không tồn tại.
- Giới hạn key cardinality để tránh attacker tạo vô số key ngẫu nhiên làm đầy cache.
- Áp dụng authorization trước khi trả cache entry; cache key phải bao gồm tenant/permission scope nếu dữ liệu phụ thuộc quyền.
- Khi tạo mới resource, invalidation hoặc versioning phải làm negative entry cũ mất hiệu lực.

Key design cần ổn định, có namespace và chứa đủ chiều phân biệt dữ liệu. Key thiếu tenant hoặc locale có thể trả dữ liệu sai; key chứa tham số không chuẩn hóa có thể làm tăng cardinality và giảm hit ratio.

## 10. Invalidation và tính đúng đắn của dữ liệu cache

Cache protection không chỉ là giữ origin khỏe. Một cache được làm nóng nhanh nhưng chứa dữ liệu sai có thể gây lỗi nghiệp vụ. Cần định nghĩa consistency model:

- Cache-aside: ứng dụng đọc cache; miss thì tải origin và ghi cache.
- Write-through: thay đổi dữ liệu và cache theo cơ chế đồng bộ đã thiết kế.
- Write-behind: ghi cache trước rồi cập nhật origin sau; cần xử lý durability và replay riêng.
- Event-driven invalidation: thay đổi ở origin phát event để xóa hoặc cập nhật cache.
- Versioned key: đưa version vào key để entry cũ không còn được tham chiếu sau thay đổi.

Với cache-aside, thứ tự write/invalidation quan trọng. Nếu ghi origin xong nhưng invalidation thất bại, cache cũ có thể tiếp tục được trả. Nếu xóa cache trước rồi một loader cũ hoàn tất sau đó, loader có thể ghi lại dữ liệu cũ. Có thể dùng version, compare-and-set hoặc fencing token để tránh stale loader ghi đè entry mới.

Các invariant cần xác định:

- Dữ liệu nhạy cảm theo tenant/user không bị chia sẻ nhầm cache key.
- Dữ liệu sau invalidation không quay lại từ một loader cũ.
- Stale value không vượt hard freshness limit.
- Negative cache không che giấu resource vừa được tạo.
- Cache không trở thành nguồn dữ liệu duy nhất cho state quan trọng nếu durability không được bảo đảm.

## 11. Cache là trạng thái tạm: điều gì được phép mất?

Cache thường có thể được tái tạo từ nguồn dữ liệu chuẩn. Nhưng không phải mọi trạng thái trong bộ nhớ tạm đều có thể mất an toàn. Cần phân biệt:

| Trạng thái | Có thể tái tạo? | Điều cần xác minh |
|---|---|---|
| Cache catalog | Thường có, từ database/search index | Freshness, key scope và tải warming |
| Cache session | Tùy kiến trúc | Người dùng có bị đăng xuất hoặc mất workflow không? |
| Idempotency/deduplication record | Không nên coi là cache thông thường nếu còn trong retry window | Record cần durability và retention phù hợp |
| Distributed lock/lease | Có thể hết hạn hoặc được tái tạo theo protocol | Owner/fencing token ngăn hai bên cùng thực hiện |
| Local queue/checkpoint | Có thể không tái tạo được nếu chưa persist | Không mất message/công việc đã được ACK |
| Rate-limit counter | Tùy policy | Restart có làm bỏ qua giới hạn hoặc tạo burst không? |

Không đặt idempotency record, trạng thái thanh toán hoặc checkpoint duy nhất trong cache dễ bị flush. Nếu cache chứa state có ý nghĩa nghiệp vụ, phải xem nó như dữ liệu có yêu cầu durability/consistency riêng, không áp dụng chính sách eviction như cache đọc thông thường.

## 12. Thiết kế reliability test cho cache lạnh

Một giả thuyết có thể kiểm chứng:

> Khi cache trống hoặc một nhóm hot key đồng loạt hết soft TTL dưới workload đã định, cơ chế coalescing và giới hạn refresh giữ origin QPS/concurrency trong ngưỡng; request quan trọng vẫn đáp ứng SLO; stale data không vượt hard TTL; cache được làm nóng lại mà không tạo dữ liệu sai.

Các pha test:

1. **Baseline:** chạy workload đại diện khi cache nóng; đo hit ratio, origin QPS, latency và resource utilization.
2. **Cold start:** xóa hoặc cô lập cache trong môi trường test theo phạm vi được duyệt; xác minh entry thực sự mất.
3. **Burst:** phát workload với phân bố key và concurrency đã định; gồm hot key và nhiều key mới.
4. **Expiry wave:** làm nhiều key hết soft TTL gần nhau để kiểm tra avalanche; thử thêm một hot key có nhiều waiter.
5. **Origin degradation:** tăng latency hoặc giới hạn capacity origin để xem circuit breaker, stale serving và bounded queue.
6. **Recovery/warm-up:** khôi phục origin, mở refresh theo rate limit và tiếp tục workload.
7. **Verify:** kiểm tra cache hit, origin QPS, queue drain, freshness, dữ liệu đúng và SLI/SLO.

Nên dùng open-loop load nếu mục tiêu là mô phỏng request arrival độc lập với response time. Nếu dùng closed-loop, throughput có thể tự giảm khi request chậm và che giấu mức tải đến. Ghi rõ offered load, achieved throughput và generator scheduling delay.

## 13. Kịch bản kiểm thử cụ thể

| Kịch bản | Fault hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| Cache cluster restart | Làm cache trống hoặc mất một shard | Warming có giới hạn; origin không vượt capacity; ứng dụng phục hồi hit ratio |
| Hot key hết TTL | Nhiều request cùng key đến đồng thời | Một loader hoặc số loader bị giới hạn; waiter không fan-out xuống origin |
| Nhiều key hết TTL cùng lúc | Tạo expiry wave | TTL jitter/refresh policy phân tán tải; origin QPS nằm trong ngưỡng |
| Origin latency tăng | Làm database/service chậm | Timeout, bulkhead và circuit breaker bảo vệ worker; stale chỉ được dùng trong freshness limit |
| Cache backend unavailable | Ngắt cache connection | Miss fallback không tạo tải vô hạn; origin protection vẫn hoạt động |
| Loader chậm hơn lock lease | Cho refresh vượt thời hạn lock | Loader cũ không ghi đè entry mới; fencing/version có hiệu lực |
| Cache chứa negative entry | Tạo resource mới sau not-found | Invalidation/version làm resource mới nhìn thấy đúng lúc |
| Nhiều tenant/key ngẫu nhiên | Tăng cardinality và miss rate | Cache memory và origin được giới hạn; không ảnh hưởng tenant khác |

Không chỉ test cache nóng và một lần miss đơn lẻ. Failure mode quan trọng là nhiều request cùng miss, cache backend không sẵn sàng hoặc origin chậm trong khi workload vẫn tiếp tục.

## 14. Metric và SLI/SLO cần theo dõi

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| Cache | Hit/miss ratio, eviction, entry age, memory usage | Cache lạnh đến mức nào và có eviction bất thường không? |
| Refresh | Refresh attempts, active loaders, coalesced waiters, refresh errors | Bao nhiêu lần tải trùng và bao nhiêu request được gộp? |
| Origin | QPS, concurrency, latency p95/p99, connection pool, error rate | Origin có bị tải dồn hoặc quá capacity không? |
| Application | Request success, p95/p99, timeout, thread/worker utilization | Người dùng bị ảnh hưởng thế nào? |
| Queue | Refresh queue depth, oldest age, drain rate | Công việc làm nóng có bị backlog không? |
| Correctness | Stale age, version mismatch, invalidation lag, wrong-tenant hit | Dữ liệu trả ra có đúng scope và freshness không? |
| Recovery | Time to stable hit ratio, origin load normal, SLI restored | Cache và origin mất bao lâu để ổn định? |

Định nghĩa hit ratio theo loại request và key class. Một hit ratio trung bình cao có thể che giấu hot key quan trọng bị miss liên tục. Theo dõi phân bố hit/miss theo endpoint, tenant class hoặc cache namespace; tránh đưa từng key có cardinality cao thành metric label.

Origin amplification có thể đo bằng tỷ lệ origin reads trên incoming requests, nhưng cần phân biệt truy vấn hợp lệ, refresh nền, retry và request trùng. Theo dõi active loader count và waiter count cho hot key để phát hiện stampede trực tiếp.

## 15. Tiêu chí PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Cache cold/miss condition được xác minh đúng theo kịch bản.
- Origin QPS, concurrency và queue không vượt ngưỡng an toàn đã duyệt.
- Coalescing/refresh policy giới hạn số loader cho cùng key theo thiết kế.
- Request quan trọng đạt SLI/SLO hoặc degraded behavior đã định.
- Stale data không vượt hard freshness limit; cache key và tenant scope đúng.
- Cache được làm nóng lại và origin trở về mức tải ổn định trong mục tiêu.
- Không có mất dữ liệu nguồn chuẩn hoặc state quan trọng bị lưu duy nhất trong cache tạm.

**FAIL** khi có bằng chứng stampede làm origin quá tải, retry/refresh khuếch đại sự cố, request vượt SLO, stale data vượt giới hạn, loader cũ ghi đè dữ liệu mới hoặc cache trả dữ liệu sai tenant.

**INCONCLUSIVE** khi load generator không đạt arrival rate, cache không thực sự lạnh, telemetry origin/refresh bị thiếu hoặc fault injector không tác động đúng phạm vi; chưa có vi phạm bắt buộc khác được xác minh.

Không kết luận PASS chỉ vì cache hit ratio cuối test đã cao. Cần xem cả đỉnh origin QPS, latency trong giai đoạn cold, số loader trùng, dữ liệu được phục vụ và thời gian ổn định.

## 16. Điều kiện dừng và giới hạn an toàn

Cache test có thể đẩy database hoặc service dùng chung đến quá tải. Trước khi chạy, giới hạn namespace, tenant, key set, origin endpoint, thời lượng và concurrency.

Các điều kiện dừng có thể gồm:

- Origin CPU/connection pool/replication lag vượt ngưỡng an toàn.
- Error rate hoặc p99 vượt stop threshold.
- Queue refresh tăng liên tục hoặc oldest age vượt giới hạn.
- Phát hiện stale data vượt hard TTL hoặc dữ liệu sai tenant.
- Fault injector tác động nhầm môi trường hoặc cache namespace.
- Load generator/collector không còn đáng tin cậy.

Khi dừng, ngừng fault/refresh burst theo runbook, giữ lại metric/log, khôi phục cache/origin trong phạm vi test và xác minh dữ liệu nguồn chuẩn không bị thay đổi sai. Không flush cache production hoặc tạo cold start trên hệ thống dùng chung chỉ để có một kết quả rõ ràng.

## 17. Ví dụ thực hành: catalog cache lạnh sau deployment

Một cửa hàng trực tuyến triển khai phiên bản mới và dùng namespace cache mới. Ngay sau khi mở traffic, cache gần như trống. Nhiều người dùng truy cập cùng nhóm sản phẩm phổ biến; mỗi request miss và gọi catalog database.

**Thiết kế test:** dùng môi trường test với tập key đại diện, bao gồm hot product và key ít phổ biến. Chạy baseline cache nóng, sau đó chuyển sang namespace trống. Giữ arrival rate và phân bố key không đổi để so sánh.

**Quan sát:** đo hit/miss, origin QPS, query concurrency, database CPU, connection pool wait, p99 catalog latency, active refresh loader và queue depth. Xác minh một hot key chỉ có số loader giới hạn và waiter được coalesce.

**Bảo vệ:** bật TTL jitter, stale-while-revalidate cho dữ liệu catalog được phép stale, giới hạn refresh concurrency và mở traffic theo giai đoạn. Khi database latency tăng, circuit breaker và bounded queue phải ngăn refresh tiếp tục dồn vào origin.

**Phục hồi:** tiếp tục workload trong lúc warming; theo dõi hit ratio tăng, origin QPS giảm về mức ổn định, queue drain và p99 trở lại SLO. Kiểm tra sản phẩm vừa cập nhật không bị loader cũ ghi đè bằng version/revision.

Nếu hit ratio tăng nhưng database vẫn quá tải do refresh job quét quá nhiều key, warming policy chưa đạt. Nếu p99 đạt nhưng giá sản phẩm cũ vượt freshness limit, kết quả vẫn FAIL theo invariant dữ liệu.

## 18. Mẫu kế hoạch kiểm thử cache lạnh

```yaml
cache_reliability_experiment:
  experiment_id: catalog-cold-cache-01
  cache_scope:
    namespace: isolated-test-namespace
    key_profile: approved_catalog_key_distribution
    initial_state: cold
  workload:
    model: open_loop
    arrival_rate: approved_rate
    hot_key_share: approved_distribution
    continue_during_recovery: true
  protection:
    request_coalescing: enabled
    ttl_jitter: approved_policy
    stale_while_revalidate: approved_for_catalog_only
    origin_concurrency_limit: approved_limit
    refresh_queue_limit: approved_limit
    circuit_breaker: approved_policy
  fault:
    type: cache_cold_start_and_expiry_wave
    fault_id: cold-cache-fault-01
  measurements:
    - cache_hit_miss_ratio
    - active_loader_and_waiter_count
    - origin_qps_and_concurrency
    - origin_latency_and_error_rate
    - request_p99_and_success_rate
    - stale_age_and_version_mismatch
    - refresh_queue_depth_and_oldest_age
  acceptance:
    origin_within_capacity: true
    critical_journey_within_slo: true
    stale_age_within_hard_limit: true
    cache_and_origin_recover: true
  stop_conditions:
    - origin_safety_threshold_exceeded
    - out_of_scope_impact
    - data_scope_or_freshness_violation
```

Các giá trị `approved_*` cần được thay bằng giới hạn đo từ capacity test và hợp đồng freshness của dịch vụ. Không dùng template này như cấu hình mặc định cho production.

## 19. Những sai lầm thường gặp

- **Chỉ đo hit ratio.** Không thấy origin amplification, loader trùng hoặc đỉnh latency.
- **Warming toàn bộ cache cùng lúc.** Job làm nóng có thể tự tạo quá tải cho database.
- **Dùng TTL giống nhau cho mọi key.** Nhiều entry có thể hết hạn đồng thời.
- **Chỉ dùng singleflight trong process.** Nhiều instance vẫn có thể cùng tải một hot key.
- **Dùng distributed lock không có fencing.** Loader cũ có thể ghi đè dữ liệu mới sau khi lease hết hạn.
- **Phục vụ stale không giới hạn.** Có thể trả dữ liệu cũ gây sai quyết định nghiệp vụ.
- **Retry cache fill không có budget.** Origin chậm làm số truy vấn tăng thêm.
- **Queue refresh không giới hạn.** Backlog tiêu thụ memory và kéo dài recovery.
- **Cache negative cho lỗi tạm thời.** Timeout/5xx có thể bị giữ như dữ liệu không tồn tại.
- **Đặt state quan trọng duy nhất trong cache.** Flush/eviction có thể làm mất idempotency, checkpoint hoặc trạng thái nghiệp vụ.
- **Không tiếp tục workload qua recovery.** Không đo được khả năng vừa phục vụ request mới vừa làm nóng cache.
- **Không kiểm tra invalidation/version.** Loader cũ có thể đưa dữ liệu stale trở lại cache.

Cache lạnh không chỉ là tình trạng hit ratio thấp; đó là một điều kiện có thể khuếch đại tải và làm suy giảm nguồn dữ liệu. Reliability test cần tái hiện cold start, expiry wave và hot-key stampede dưới workload liên tục, đồng thời đo origin pressure, request latency, freshness và correctness. Request coalescing, TTL jitter, stale serving có giới hạn, warming theo rate và các cơ chế bảo vệ origin giúp hệ thống phục hồi mà không biến cache miss thành sự cố dây chuyền.
