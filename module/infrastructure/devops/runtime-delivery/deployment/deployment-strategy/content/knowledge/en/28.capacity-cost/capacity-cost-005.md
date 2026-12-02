# Đánh giá tải bổ sung từ shadow traffic, kiểm thử và làm nóng cache

> **Chương: Năng lực và chi phí.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn tính phần tải và chi phí phát sinh từ shadow traffic, load/performance testing và cache warm-up trước và trong release.

## 1. Vì sao phải tính tải ngoài traffic của người dùng?

Khi chuẩn bị một phiên bản mới, hệ thống thường tạo thêm request để kiểm tra hành vi trước khi chuyển toàn bộ traffic:

- **Shadow traffic:** sao chép một phần hoặc toàn bộ request thật sang candidate để quan sát kết quả.
- **Load/performance testing:** tạo request tổng hợp để đo latency, throughput, saturation và giới hạn chịu tải.
- **Cache warm-up:** chủ động truy cập dữ liệu thường dùng để lấp cache trước khi người dùng thật đi vào phiên bản hoặc pool mới.

Những request này không phải traffic production bổ sung từ người dùng, nhưng vẫn tiêu thụ CPU, memory, network, connection pool, database IOPS, cache capacity và quota. Nếu không tính chúng, một release có thể làm hệ thống vượt ngưỡng ngay cả khi traffic người dùng không tăng.

Ví dụ, production đang nhận 800 request/giây. Một đợt shadow copy 25% tạo thêm 200 request/giây cho candidate. Nếu đồng thời chạy load test 100 request/giây và warm-up 50 request/giây, candidate có thể nhận tổng cộng 350 request/giây. Nếu tất cả cùng truy cập database dùng chung, tải database cũng tăng theo số truy vấn thực tế của từng luồng.

Mục tiêu không chỉ là biết candidate có chạy được hay không. Cần biết toàn hệ thống có đủ headroom để vừa phục vụ người dùng vừa thực hiện các hoạt động kiểm chứng hay không, và chi phí tăng thêm có nằm trong ngân sách release không.

## 2. Phân biệt ba nguồn tải bổ sung

| Nguồn tải | Mục tiêu | Đặc điểm | Rủi ro chính |
| --- | --- | --- | --- |
| Shadow traffic | So sánh candidate với production bằng request đại diện | Request được sao chép; response candidate thường không trả cho người dùng | Nhân đôi xử lý, lộ dữ liệu, side effect trùng |
| Load/performance test | Đo năng lực, latency và giới hạn | Có thể tạo tải theo profile, ramp-up, spike hoặc soak | Làm quá tải dependency hoặc môi trường đang dùng chung |
| Cache warm-up | Làm nóng dữ liệu thường truy cập trước khi cutover | Tạo lượt đọc có chủ đích, thường tập trung vào hot keys | Cache stampede, database burst, eviction và tăng chi phí đọc |

Ba hoạt động có thể chạy cùng lúc, nhưng không nên mặc định chúng độc lập. Chúng có thể cùng dùng một database, cache, broker, API đối tác hoặc node pool. Cần tính tải tổng ở từng dependency, không chỉ nhìn CPU của candidate.

### 2.1. Shadow traffic khác Canary

- **Shadow:** request được sao chép sang candidate; response candidate bị bỏ qua hoặc chỉ dùng để so sánh. Người dùng vẫn nhận response từ stable.
- **Canary:** một phần request thật được route tới candidate và response candidate được trả cho người dùng.

Shadow giúp kiểm tra candidate mà không thay response production, nhưng không tự bảo đảm an toàn. Candidate vẫn có thể ghi database, gửi message, gọi payment API hoặc gửi email nếu các side effect chưa được vô hiệu hóa.

Canary đo được tác động thực tế tới người dùng, nhưng mức rủi ro trực tiếp cao hơn vì candidate phục vụ một phần traffic thật. Shadow và Canary có thể bổ sung cho nhau, nhưng phải được đo và kiểm soát riêng.

## 3. Mô hình tải tổng thể

Đặt:

- \(\lambda_p\): request rate production từ người dùng.
- \(\lambda_s\): request rate thực tế được sao chép sang candidate. Nếu lấy mẫu theo tỷ lệ \(s\) trên toàn ingress thì \(\lambda_s=s\lambda_p\); nếu chỉ sao chép phần traffic còn ở stable thì \(\lambda_s=s(1-c)\lambda_p\).
- \(\lambda_t\): request rate do load/performance test tạo ra.
- \(\lambda_w\): request rate từ cache warm-up.
- \(\lambda_c\): request rate Canary thực sự được route tới candidate nếu đang dùng progressive delivery.

Tải request mà candidate nhận có thể ước lượng:

\[
\lambda_{candidate} = \lambda_s + \lambda_t + \lambda_w + \lambda_c
\]

Đây là mô hình đơn giản. Cần tránh cộng trùng nếu load test hoặc warm-up đã được tính trong một nhóm khác; cũng cần tính các request nội bộ do một request sinh ra.

Nếu tỷ lệ \(c\) request production được route trực tiếp tới candidate theo Canary, stable tiếp tục nhận phần traffic còn lại:

\[
\lambda_{stable} \approx (1-c)\lambda_p
\]

Trong đó \(c\) là tỷ lệ Canary được route trực tiếp tới candidate. Shadow là bản sao nên không làm giảm traffic gốc mà stable xử lý. Cần ghi rõ điểm tạo bản sao và tránh cộng trùng request Canary vào shadow; nếu cùng một request vừa được route tới candidate vừa được mirror sang candidate thì candidate thực sự xử lý hai lượt.

### 3.1. Tính tải ở dependency

Một request API có thể tạo nhiều truy vấn database, cache lookup, message publish hoặc downstream call. Với dependency \(j\):

\[
\lambda_j = \sum_i \lambda_i \times f_{i,j}
\]

Trong đó:

- \(\lambda_i\) là request rate của luồng \(i\), ví dụ production, shadow, test hoặc warm-up.
- \(f_{i,j}\) là số lần trung bình luồng \(i\) gọi dependency \(j\) trên mỗi request.

Fan-out cần được đo theo trace hoặc profiling. Không giả định một request API bằng một database query.

Ví dụ, candidate nhận 200 request/giây nhưng mỗi request gọi database trung bình 3 lần thì database nhận khoảng 600 query/giây từ candidate. Nếu production stable còn tạo 2 query/request ở 800 request/giây, database có thể nhận tổng khoảng 2.200 query/giây trước khi tính background jobs và cache warm-up.

### 3.2. Tải đỉnh quan trọng hơn tải trung bình

Không chỉ tính trung bình trong một giờ. Cần xem:

- Peak RPS và burst duration.
- p95/p99 latency và thời gian xử lý.
- Batch size và concurrency.
- Retry storm khi dependency chậm.
- Cache miss rate sau deploy.
- Warm-up chạy đồng thời trên nhiều Pod/region.
- Autoscaler có độ trễ khi scale out.

Một đợt warm-up ngắn có thể tạo burst lớn hơn tải trung bình. Một test soak có thể giữ tải vừa phải nhưng gây tích lũy connection, memory hoặc queue backlog theo thời gian.

## 4. Ước lượng CPU, memory và concurrency

### 4.1. CPU theo request rate

Nếu một request tiêu thụ trung bình \(t_{cpu}\) giây CPU, lượng CPU cần thiết gần đúng:

\[
CPU\ cores \approx \lambda \times t_{cpu}
\]

Ví dụ candidate nhận 300 request/giây và mỗi request tiêu thụ 4 ms CPU:

\[
300 \times 0.004 = 1.2\ CPU\ cores
\]

Đây là mức CPU trung bình lý thuyết. Cần thêm headroom cho burst, garbage collection, background task, sidecar, kernel overhead và biến động dữ liệu.

### 4.2. Concurrency theo Little's Law

Số request đồng thời trung bình có thể ước lượng bằng:

\[
Concurrency \approx \lambda \times W
\]

Trong đó \(W\) là thời gian xử lý trung bình tính bằng giây.

Nếu candidate nhận 300 request/giây và thời gian xử lý trung bình là 0,2 giây, concurrency trung bình khoảng 60. Cấu hình connection pool, worker concurrency và giới hạn function concurrency phải đủ đáp ứng nhưng không vượt khả năng của dependency.

Không dùng p99 latency thay cho average response time trong công thức Little's Law nếu đang tính concurrency trung bình. Tuy nhiên, p95/p99 vẫn cần thiết để lập capacity cho tình huống đuôi dài và burst.

### 4.3. Memory và số instance

Memory không tăng tuyến tính hoàn toàn theo RPS. Nó phụ thuộc:

- Số request đồng thời và kích thước payload.
- Cache cục bộ trong process.
- Buffer, batch và queue nội bộ.
- Runtime heap, garbage collection và connection pool.
- Sidecar/proxy và agent.
- Cache warm-up có nạp dữ liệu vào memory hay không.

Khi scale một pool mới, mỗi Pod có thể khởi tạo cache cục bộ riêng. Nếu có 10 Pod mới cùng warm-up một tập hot keys, database có thể nhận 10 lần lượt đọc cho cùng một dữ liệu nếu không có request coalescing hoặc cache chia sẻ.

## 5. Shadow traffic: lợi ích và phần tải phải tính

Shadow traffic cho candidate thấy request gần với thực tế: phân bố endpoint, payload, tenant, header, query pattern và traffic mix. Điều này giúp phát hiện lỗi chỉ xuất hiện với dữ liệu production-like.

Tuy nhiên, shadow traffic tạo một bản xử lý bổ sung:

- Stable tiếp tục xử lý request gốc.
- Candidate xử lý bản sao.
- Candidate có thể tạo thêm dependency calls.
- Logging/tracing của cả hai luồng làm tăng ingestion.
- Payload copy có thể tăng network egress/ingress.

Nếu shadow 100% traffic, tầng xử lý application có thể phải chạy gần gấp đôi số lượt request so với chỉ có stable, chưa tính test và warm-up. Dependency có thể tăng ít hơn hoặc nhiều hơn tùy candidate có thực hiện cùng fan-out hay không.

### 5.1. Chọn tỷ lệ shadow

Không nhất thiết phải shadow 100% ngay từ đầu. Có thể tăng dần:

| Giai đoạn | Tỷ lệ shadow minh họa | Mục tiêu |
| --- | ---: | --- |
| Smoke | 0,1–1% | Kiểm tra wiring, payload và error cơ bản |
| Sample | 5% | Bao phủ nhiều loại request và tenant |
| Expanded | 10–25% | Quan sát latency, resource và dependency load |
| Broad | 50–100% | Chỉ khi capacity và privacy/side-effect controls đã được xác minh |

Các tỷ lệ chỉ là ví dụ để lập kế hoạch, không phải ngưỡng mặc định. Chọn sample dựa trên request volume, độ đa dạng traffic, chi phí và rủi ro.

### 5.2. Shadow phải kiểm soát side effect

Trước khi gửi request copy tới candidate:

- Tắt hoặc mock thao tác ghi có side effect.
- Không capture payment, tạo shipment, gửi email/SMS hoặc webhook thật.
- Không phát event production nếu event đó sẽ được consumer xử lý như giao dịch thật.
- Dùng test tenant hoặc namespace dữ liệu cô lập khi cần.
- Dùng idempotency key riêng cho shadow nếu downstream vẫn phải nhận request.
- Chặn candidate truy cập endpoint side effect bằng policy khi có thể.
- Gắn metadata shadow để downstream có thể từ chối hoặc phân loại.

Chỉ bỏ response candidate không đủ để bảo đảm an toàn. Function vẫn có thể ghi dữ liệu trước khi trả response.

### 5.3. Bảo vệ dữ liệu và quyền truy cập

Shadow payload có thể chứa PII, token, cookie, địa chỉ hoặc thông tin thanh toán. Cần:

- Loại bỏ hoặc thay thế credential và header nhạy cảm.
- Không copy access token production sang môi trường candidate nếu không cần.
- Giới hạn quyền candidate tới đúng dependency.
- Mã hóa payload khi truyền và giới hạn retention.
- Không log payload đầy đủ mặc định.
- Có cơ sở hợp lệ và quyền truy cập được kiểm soát cho dữ liệu production-like.

Nếu candidate chạy trong môi trường khác, phải kiểm tra network policy và data residency trước khi nhân bản traffic.

## 6. Load và performance testing: profile phải phản ánh hành vi thật

Các loại kiểm thử tạo tải có mục tiêu khác nhau:

| Loại test | Mục tiêu | Profile tải |
| --- | --- | --- |
| Smoke | Xác nhận service hoạt động | Ít request, thời gian ngắn |
| Load | Đo hệ thống ở tải dự kiến | Ramp tới mức tải bình thường/peak đã định |
| Stress | Tìm giới hạn và failure mode | Tăng vượt tải mục tiêu có kiểm soát |
| Spike | Kiểm tra burst đột ngột | Tăng tải nhanh rồi giảm |
| Soak | Phát hiện suy giảm theo thời gian | Giữ tải ổn định trong thời gian dài |
| Capacity | Tìm throughput tối đa đáp ứng SLO | Tăng dần tải và quan sát saturation |

Một test chỉ có giá trị khi profile mô phỏng được mix endpoint, payload size, read/write ratio, tenant distribution, cache hit rate, concurrency và think time phù hợp. Gửi một endpoint đơn giản với payload nhỏ không đại diện cho toàn bộ production.

### 6.1. Đừng để test runner trở thành bottleneck

Load generator cũng cần CPU, network và connection. Nếu runner không đủ capacity, kết quả có thể cho thấy service đạt giới hạn thấp hơn thực tế hoặc phát ra traffic không đều.

Kiểm tra:

- CPU/network của load generator.
- Số connection và ephemeral ports.
- DNS/client connection reuse.
- TLS handshake rate.
- Request pacing và open-loop/closed-loop behavior.
- Phân bố request theo generator.
- Clock synchronization và timestamp.

Với nhiều generator, đồng bộ lịch ramp-up để tránh một generator tạo burst lệch thời điểm.

### 6.2. Kiểm thử trong môi trường dùng chung

Không chạy stress test hoặc spike test vào production chỉ vì có thể gửi request tới endpoint. Nếu cần production validation:

- Có approval và maintenance/observation window.
- Có target RPS/concurrency tối đa.
- Có kill switch và người trực.
- Tách test tenant/data.
- Giới hạn endpoint và dependency được phép.
- Có dừng tự động khi SLO/guardrail bị vi phạm.
- Thông báo cho owner của database, broker và downstream.

Nếu môi trường staging dùng chung database, cache hoặc broker với production, test staging vẫn có thể ảnh hưởng người dùng production. Phải lập dependency map thay vì chỉ nhìn hostname môi trường.

## 7. Cache warm-up: làm nóng đúng dữ liệu, đúng tốc độ

Cache warm-up là việc chủ động nạp dữ liệu có xác suất được truy cập cao trước khi traffic thật tăng lên. Mục tiêu là giảm cold cache miss sau deploy hoặc scale-out.

Các loại cache thường gặp:

- **Process-local cache:** dữ liệu nằm trong memory của từng process/Pod.
- **Distributed cache:** Redis hoặc cache service dùng chung.
- **HTTP/CDN cache:** response hoặc object được cache ở edge.
- **Database buffer/cache:** page cache, query plan hoặc buffer pool.
- **Application data cache:** lookup, configuration, feature metadata hoặc reference data.

Warm-up một loại cache không có nghĩa các loại còn lại đã nóng. Ví dụ Redis đã có key nhưng Pod mới vẫn phải khởi tạo connection pool, JIT/runtime và local object cache.

### 7.1. Chọn tập hot keys

Không cần warm toàn bộ key. Chọn tập dữ liệu dựa trên:

- Tần suất truy cập lịch sử.
- Endpoint/tenant/region có traffic lớn.
- Dữ liệu có thời gian sống và kích thước phù hợp.
- Key được đọc nhiều nhưng ít thay đổi.
- Dữ liệu không nhạy cảm hoặc đã có quyền truy cập hợp lệ.
- Khả năng tái tạo và consistency requirement.

Có thể dùng top-N keys theo request count, weighted sampling hoặc danh sách nghiệp vụ được owner xác nhận. Tránh chỉ chọn key phổ biến toàn cục nếu traffic có phân bố rất khác nhau giữa tenant hoặc region.

### 7.2. Warm-up tạo tải đọc lên source of truth

Nếu cache miss dẫn tới database query, warm-up có thể chuyển một lượng lớn read vào database trong thời gian ngắn. Với \(K\) key, mỗi key có chi phí đọc trung bình \(q\), và warm-up trong \(T\) giây:

\[
Read\ rate \approx \frac{K \times q}{T}
\]

Ví dụ 60.000 key, mỗi key tạo trung bình 1,5 query, được nạp trong 300 giây:

\[
\frac{60.000 \times 1,5}{300} = 300\ queries/second
\]

Đây là 300 QPS bổ sung trong giai đoạn warm-up. Nếu truy vấn có fan-out hoặc mỗi key cần nhiều object, tải thực tế cao hơn.

### 7.3. Warm-up có giới hạn

Thiết kế warm-up với:

- Rate limit theo service và dependency.
- Concurrency cap.
- Batch size nhỏ.
- Backoff khi latency hoặc error tăng.
- Timeout và cancellation.
- Checkpoint để tiếp tục sau khi dừng.
- Ưu tiên hot keys có tác động lớn.
- Stop condition khi headroom giảm dưới ngưỡng.

Không chạy đồng thời một job warm-up toàn bộ cache trên mọi region nếu database hoặc origin chỉ đủ capacity cho một vùng.

## 8. Cache stampede, thundering herd và TTL

Cache stampede xảy ra khi nhiều request cùng lúc thấy một key hết hạn hoặc chưa có, rồi cùng truy vấn source of truth để tạo lại cache. Khi rollout tạo nhiều Pod mới hoặc invalidate cache đồng loạt, hiện tượng này có thể tạo burst lớn.

Biện pháp giảm:

- **Single-flight/request coalescing:** chỉ một request nạp key; các request khác chờ kết quả.
- **Jitter TTL:** thêm độ lệch ngẫu nhiên vào thời hạn để tránh nhiều key hết hạn cùng lúc.
- **Stale-while-revalidate:** cho phép dùng dữ liệu cũ trong giới hạn khi refresh.
- **Refresh ahead:** nạp lại trước khi key hết hạn.
- **Concurrency limit:** giới hạn số lượt cache miss được phép truy vấn origin.
- **Negative caching:** cache kết quả không tồn tại trong thời gian ngắn nếu semantics cho phép.
- **Backoff:** giảm tốc khi source of truth quá tải.

Không áp dụng stale data cho dữ liệu cần tính đúng tức thời như quyền truy cập, trạng thái thanh toán hoặc tồn kho nếu business rule không cho phép.

### 8.1. TTL jitter

Nếu 100.000 key được ghi cùng lúc với TTL 30 phút, nhiều key có thể hết hạn gần như đồng thời. Thêm jitter ngẫu nhiên, ví dụ cộng/trừ một khoảng thời gian được kiểm soát, giúp phân tán refresh. Giá trị cụ thể phụ thuộc freshness requirement và hệ thống.

### 8.2. Cache key và version namespace

Khi format hoặc semantics thay đổi, cache key nên phân biệt phiên bản khi cần:

- **product:v2:{id}** thay vì tái sử dụng key cũ với payload mới.
- Namespace theo release/schema nếu hai version không đọc được cache value của nhau.
- Có thời gian giữ key cũ để rollback nếu cần.

Không flush toàn bộ cache chỉ để đảm bảo version mới nhận dữ liệu. Invalidation diện rộng có thể tạo thundering herd lên database. Nếu buộc phải invalidate, chia theo namespace, tenant hoặc batch.

## 9. Đánh giá headroom và giới hạn an toàn

Capacity không nên chạy sát mức tối đa trước khi thêm shadow/test/warm-up. Cần dành headroom cho:

- Peak production traffic.
- Request fan-out và retry.
- Background jobs.
- Deployment surge và warm-up.
- Autoscaling delay.
- Node failure hoặc AZ/zone degradation.
- Dependency latency tăng.

Một cách đơn giản để tính headroom:

\[
Headroom = Safe\ capacity - Forecast\ peak\ load
\]

Tỷ lệ headroom:

\[
Headroom\% = \frac{Safe\ capacity - Forecast\ peak\ load}{Safe\ capacity}\times 100\%
\]

Safe capacity là giới hạn vận hành đã được kiểm chứng theo SLO, không nhất thiết bằng quota hoặc giới hạn lý thuyết của dịch vụ.

### 9.1. Ví dụ budget cho dependency

Giả sử:

- Database có safe budget 1.000 query/giây theo SLO hiện tại.
- Production tạo 800 query/giây.
- Shadow tạo thêm 100 query/giây.
- Load test tạo 50 query/giây.
- Cache warm-up tạo 40 query/giây.

Tổng tải dự kiến:

\[
800 + 100 + 50 + 40 = 990\ QPS
\]

Headroom còn 10 QPS, tương đương 1% safe budget. Dù chưa vượt ngưỡng, đây là khoảng dự phòng quá nhỏ cho burst, retry và biến động latency. Nên giảm một hoặc nhiều nguồn tải, chạy tuần tự hoặc tăng capacity đã kiểm chứng trước khi tiếp tục.

### 9.2. Headroom phải xét theo từng resource

Một release có thể còn CPU nhưng hết database connections; còn database QPS nhưng cạn network egress; cache còn memory nhưng origin bị quá tải khi miss. Theo dõi riêng:

- CPU utilization và throttling.
- Memory working set, OOM và GC pause.
- Network throughput, packet loss và connection count.
- Database QPS, connection pool, lock, IOPS và replication lag.
- Cache memory, eviction, hit/miss và origin fetch.
- Queue age, backlog, consumer lag và DLQ.
- Function concurrency, throttling và duration.
- Quota, rate limit và spend budget.

## 10. Chi phí bổ sung từ shadow, test và warm-up

### 10.1. Mô hình chi phí tổng

Chi phí bổ sung có thể được ước lượng:

\[
C_{extra} = C_{compute} + C_{database} + C_{cache} + C_{network} + C_{logging} + C_{test}
\]

Trong đó:

- Compute: CPU/memory/instance-hours hoặc function GB-seconds.
- Database: query, IOPS, storage, connection và read replica usage.
- Cache: node-hours, memory tier, request hoặc data transfer.
- Network: ingress/egress, cross-zone/cross-region transfer.
- Logging/observability: log volume, trace span, metric cardinality và retention.
- Test: load generator, test environment, test data và tooling.

Không có một đơn giá chung cho mọi cloud provider hoặc loại workload. Dùng rate card và billing dimension thực tế của nền tảng để tính tiền; công thức ở đây giúp xác định thành phần cần đo.

### 10.2. Compute cost trên VM/Kubernetes

Ước lượng:

\[
C_{compute} \approx \sum_r (vCPU_r \times rate_{cpu} + MemoryGB_r \times rate_{mem}) \times duration
\]

Với node-based pricing, chi phí có thể phát sinh theo cả node mới được scale lên, kể cả khi Pod chỉ dùng một phần tài nguyên. Cần tính thời gian node tồn tại, bin packing, autoscaler delay, minimum node count và capacity dự phòng.

Blue-Green có thể giữ hai pool trong rollback window, nên chi phí compute tăng gần theo phần capacity được nhân đôi trong thời gian overlap. Rolling Update thường chỉ cần surge capacity theo maxSurge, còn Recreate có thể giảm overlap nhưng có downtime/cold start.

### 10.3. Chi phí serverless

Với function-based platform, xem:

- Số invocation bổ sung.
- Memory allocation và duration.
- Provisioned concurrency nếu có.
- Data transfer và logging.
- Retry/duplicate invocation.
- Event source polling hoặc throughput.
- Warm-up invocation và test invocation.

Shadow 100% có thể gần như nhân đôi invocation count ở function candidate, nhưng chi phí thực tế phụ thuộc duration, memory, free tier, provisioned concurrency và giá của nền tảng.

### 10.4. Chi phí observability

Shadow traffic thường tạo log và trace gần gấp đôi ở các service được instrument. Nếu mỗi request tạo nhiều span hoặc payload lớn, chi phí ingestion và retention có thể tăng đáng kể.

Giảm chi phí bằng:

- Sampling theo tỷ lệ và theo lỗi.
- Gắn shadow marker để truy vấn riêng.
- Không log payload nhạy cảm.
- Giữ metric cardinality trong giới hạn.
- Giới hạn retention của dữ liệu test.
- Chỉ trace dependency quan trọng cho candidate.

Không giảm sampling tới mức mất khả năng xác định lỗi release. Giữ error trace và một mẫu đại diện có kiểm soát.

## 11. Tác động theo Recreate, Rolling Update, Blue-Green và Canary

| Chiến lược | Nguồn tải phát sinh | Chi phí/headroom cần tính | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Recreate | Startup burst, cache cold-start, warm-up sau khi pool mới lên | Capacity khởi động, warm-up read và thời gian outage | Cache miss tăng đột ngột, backlog dồn vào sau cutover |
| Rolling Update | Pod surge, hai version cùng chạy, warm-up trên từng Pod mới | maxSurge, connection pool song song, cache fill theo từng wave | Dependency bị tăng tải lặp khi mỗi Pod mới khởi động |
| Blue-Green | Hai pool chạy đồng thời, preview test, shadow vào Green | Compute gần gấp đôi trong overlap, cache riêng và shared dependency | Shadow/Green làm quá tải database hoặc side effect |
| Canary | Candidate pool nhỏ, traffic thật và có thể có shadow riêng | Candidate capacity, duplicated request, telemetry và test | Traffic candidate nhỏ nhưng dependency fan-out lớn hoặc sample bias |

### 11.1. Recreate

Recreate dừng pool cũ rồi khởi động pool mới. Có thể không cần duy trì hai pool đầy đủ, nhưng khi pool mới bắt đầu phục vụ, cache có thể lạnh và backlog/request retry có thể dồn tới cùng thời điểm. Nếu chạy warm-up trước khi mở traffic, phải tính thêm read load và thời gian startup.

### 11.2. Rolling Update

Rolling Update tạo surge Pod trong lúc Pod cũ vẫn chạy. Mỗi Pod mới có thể tạo cache cục bộ, mở connection pool và warm-up cùng một tập key. Nếu nhiều Pod được tạo nhanh, shared database có thể nhận burst. Điều chỉnh maxSurge, rollout pace, HPA và warm-up concurrency để giữ headroom.

### 11.3. Blue-Green

Blue và Green có thể cùng chạy đủ capacity. Nếu Green nhận shadow 100%, application compute của Green gần tương đương thêm một pool phục vụ toàn bộ request, dù response không trả cho user. Nếu cache Green riêng, warm-up có thể đọc source of truth với lượng lớn. Tính chi phí theo toàn bộ rollback window, không chỉ vài phút cutover.

### 11.4. Canary

Canary 5% traffic không đồng nghĩa chỉ tốn 5% tài nguyên. Candidate có thể cần minimum replica, startup overhead, cache warm-up và shadow copy lớn hơn traffic thực. Một request Canary có thể có fan-out cao hơn traffic trung bình. Đo theo resource/dependency thay vì suy ra capacity từ tỷ lệ traffic.

## 12. Lập lịch và phối hợp các hoạt động

Không nhất thiết chạy shadow, load test và warm-up cùng lúc. Có thể tuần tự để cô lập nguyên nhân và giảm peak:

1. Đo baseline production và dependency.
2. Deploy candidate với traffic bằng 0.
3. Chạy smoke test nhỏ.
4. Warm một tập hot keys giới hạn.
5. Bật shadow ở tỷ lệ thấp.
6. Tăng shadow nếu headroom và guardrail đạt.
7. Chạy load test trong cửa sổ riêng hoặc trên môi trường cô lập.
8. Đánh giá kết quả và quyết định Canary/cutover.
9. Theo dõi cache hit, origin load và business metric sau cutover.

Nếu cần chạy song song để rút ngắn lịch, tính tổng tải ở dependency và đặt budget riêng cho từng luồng.

### 12.1. Lịch mẫu

| Giai đoạn | Hoạt động | Gate trước khi tiếp tục |
| --- | --- | --- |
| T-60 phút | Đo baseline, xác nhận capacity và dependency health | Không có incident, headroom đủ |
| T-45 phút | Deploy candidate, chưa route traffic | Candidate Ready, config/permission hợp lệ |
| T-35 phút | Smoke test | Functional/contract test đạt |
| T-25 phút | Warm-up giới hạn | Origin QPS, cache memory và latency trong budget |
| T-15 phút | Shadow 1–5% | Side effect bị chặn, privacy controls đạt |
| T-5 phút | Đánh giá capacity và business diff | Sai khác nằm trong ngưỡng |
| T0 | Canary/cutover theo kế hoạch | Approval và release gates đạt |
| T+ | Observe | SLO, business outcome và dependency ổn định |

Thời gian trong bảng chỉ minh họa. Dữ liệu có TTL dài, event trễ hoặc workload batch có thể cần thời gian quan sát lâu hơn.

## 13. Quality gates cho tải bổ sung

Mỗi hoạt động nên có giới hạn và điều kiện dừng riêng:

| Hoạt động | Giới hạn nên cấu hình | Dừng khi |
| --- | --- | --- |
| Shadow | Tỷ lệ copy, max RPS, concurrency, allowed endpoints | Error/latency hoặc dependency load vượt budget; side effect xuất hiện |
| Load test | Target RPS, ramp rate, duration, tenant/data scope | SLO production bị ảnh hưởng hoặc test runner/dependency bão hòa |
| Warm-up | Key count, read QPS, concurrency, region, deadline | Origin latency/IOPS tăng, cache eviction bất thường hoặc headroom giảm |
| Canary | Traffic weight, observation window, min sample | Business/technical hard guardrail vi phạm hoặc telemetry thiếu |

### 13.1. Warning, pause và abort

- **Warning:** resource tăng hoặc cache hit chưa đạt kỳ vọng nhưng còn trong budget.
- **Pause:** headroom giảm dưới mức yêu cầu, telemetry chưa đủ hoặc dependency có dấu hiệu saturation; không tăng shadow/test/warm-up.
- **Abort:** production SLO/hard business guardrail vi phạm, side effect ngoài dự kiến hoặc hệ thống mất khả năng phục vụ an toàn; dừng luồng tải bổ sung và thực hiện recovery policy.

Không tự động rollback application chỉ vì load generator quá tải. Trước tiên xác định nguồn tải và failure domain. Có thể cần dừng test, giảm shadow hoặc ngắt warm-up trong khi giữ candidate không nhận user traffic.

### 13.2. Không coi cache hit rate là gate duy nhất

Cache hit rate cao không chứng minh hệ thống khỏe. Một warm-up có thể làm hit rate tăng nhưng đồng thời gây database spike, memory pressure hoặc cache eviction của dữ liệu quan trọng. Đánh giá cùng:

- Origin QPS và latency.
- Cache memory/eviction.
- Hit rate theo key/namespace/tenant.
- Freshness/staleness.
- Database connection/IOPS.
- Business correctness.

## 14. Quy trình đo trước, trong và sau release

### Trước release

1. Thu baseline theo peak và off-peak.
2. Đo request fan-out tới dependency.
3. Đo cache hit/miss, hot-key distribution và warm-up cost.
4. Xác định safe capacity theo SLO, không chỉ theo quota.
5. Ước lượng shadow/test/warm-up RPS và concurrency.
6. Ước lượng chi phí compute, database, network và observability.
7. Xác định side effect và dữ liệu nhạy cảm cần loại khỏi shadow.

### Trong release

1. Bắt đầu ở tỷ lệ/concurrency nhỏ.
2. Đo stable và candidate riêng.
3. Đo shared dependency tổng thể.
4. Kiểm tra retry, backlog, connection pool và cache eviction.
5. Tăng tải theo từng bước, chờ đủ thời gian quan sát.
6. Dừng hoặc giảm luồng bổ sung khi headroom không đạt.

### Sau release

1. So sánh actual cost với forecast.
2. Kiểm tra cache hit và origin load ổn định.
3. Dừng shadow/test/warm-up job không còn cần.
4. Xóa dữ liệu test theo retention.
5. Kiểm tra candidate không còn subscription hoặc trigger ngoài kế hoạch.
6. Lưu report capacity, peak load, cost và bài học cho lần release sau.

## 15. Bài thực hành: tính tổng tải từ shadow, test và warm-up

### Bối cảnh

Một API production có tải ổn định 800 request/giây. Trung bình mỗi request tạo 0,8 query database. Candidate được shadow 25%. Nhóm chạy load test 100 request/giây và warm-up 50 request/giây; cả hai luồng này cũng đi qua candidate và có fan-out database trung bình 0,8 query/request.

Database có safe budget 1.000 query/giây theo SLO hiện tại. Bỏ qua background jobs để đơn giản hóa.

### Nhiệm vụ

1. Tính request rate candidate.
2. Tính QPS database từ production.
3. Tính QPS database bổ sung từ shadow, test và warm-up.
4. Tính tổng QPS và headroom.
5. Đề xuất thay đổi kế hoạch nếu headroom quá thấp.

### Gợi ý lời giải

Candidate nhận:

\[
800 \times 25\% + 100 + 50 = 350\ requests/second
\]

Database từ production:

\[
800 \times 0,8 = 640\ QPS
\]

Database từ các luồng bổ sung:

\[
(200 + 100 + 50)\times 0,8 = 280\ QPS
\]

Tổng:

\[
640 + 280 = 920\ QPS
\]

Headroom còn:

\[
1.000 - 920 = 80\ QPS
\]

Tỷ lệ headroom là 8% safe budget. Mức này có thể không đủ cho peak, retry hoặc biến động fan-out. Nhóm có thể giảm shadow rate, chạy load test riêng thời điểm, giới hạn warm-up concurrency, hoặc tăng database capacity đã được kiểm chứng. Sau mỗi thay đổi phải đo lại actual QPS và latency.

## 16. Bài thực hành: chọn chiến lược warm-up cho Blue-Green

### Bối cảnh

Một service có Blue đang phục vụ production. Green có bốn Pod mới, mỗi Pod dùng local cache và cùng truy cập một database. Danh sách warm-up gồm 40.000 key; nhóm dự kiến chạy toàn bộ danh sách đồng thời từ cả bốn Pod. Database đang dùng 65% safe capacity.

### Nhiệm vụ

1. Phân tích vì sao chạy warm-up đồng thời trên cả bốn Pod có thể nhân số lượt đọc.
2. Đề xuất cách tránh mỗi Pod nạp trùng toàn bộ hot keys.
3. Đặt rate/concurrency limit và điều kiện dừng.
4. Xác định cache nào cần warm riêng và cache nào dùng chung.
5. Đề xuất cách giữ Blue/Green không làm mất freshness hoặc tạo cache stampede.

### Gợi ý lời giải

Nếu mỗi Pod chạy toàn bộ 40.000 key, hệ thống có thể tạo tới 160.000 lượt warm-up key request trước khi tính query fan-out. Có thể chia key thành partition, dùng một job warm-up có rate limit, hoặc để một Pod/worker điều phối rồi kiểm tra hiệu quả cache trên từng instance. Với local cache, dữ liệu phải được nạp vào từng Pod cần nó; với distributed cache, chỉ cần một lần nạp nếu key và namespace dùng chung.

Theo dõi database QPS, latency, IOPS, cache memory, eviction và hit rate theo slot. Dừng warm-up khi database vượt budget hoặc production latency xấu đi. Giữ Blue phục vụ trong lúc Green được warm; không invalidate toàn bộ shared cache nếu không cần. Kiểm tra TTL, versioned key và freshness trước khi cutover.

## 17. Checklist đánh giá tải và chi phí bổ sung

### Shadow traffic

- [ ] Tỷ lệ shadow, RPS và concurrency có giới hạn.
- [ ] Candidate response không được nhầm là response production.
- [ ] Side effect như payment, email, webhook và message publish đã bị chặn hoặc cô lập.
- [ ] Payload/credential/PII được bảo vệ và retention rõ.
- [ ] Dependency fan-out của candidate đã đo.
- [ ] Có marker để tách shadow khỏi production metric.

### Load/performance testing

- [ ] Test profile đại diện cho endpoint, payload và traffic mix.
- [ ] Load generator đủ capacity và được giám sát.
- [ ] Môi trường/dependency dùng chung đã được xác định.
- [ ] Target RPS, ramp rate, duration và stop condition rõ.
- [ ] Có approval, owner và kill switch khi test gần production.
- [ ] Không làm ảnh hưởng SLO của người dùng thật.

### Cache warm-up

- [ ] Hot keys được chọn theo dữ liệu truy cập và business impact.
- [ ] Warm-up QPS/concurrency có giới hạn.
- [ ] Không warm trùng toàn bộ key trên nhiều Pod nếu không cần.
- [ ] Có kiểm soát cache stampede, TTL và refresh.
- [ ] Origin/database capacity đủ trong suốt warm-up.
- [ ] Cache freshness và consistency được xác minh.
- [ ] Cache key namespace tương thích với rollback.

### Capacity và cost

- [ ] Tính tổng tải production + shadow + test + warm-up + canary.
- [ ] Tính fan-out tới database, cache, broker và downstream.
- [ ] Headroom được đánh giá theo CPU, memory, network, IOPS, connections và quota.
- [ ] Ước lượng compute, database, cache, network và observability cost.
- [ ] Có budget/alert và điều kiện pause/abort.
- [ ] Đã đo actual cost và tải sau release.

## Ghi nhớ

Shadow traffic, load testing và cache warm-up đều tạo tải bổ sung. Hãy tính riêng request rate của từng luồng, fan-out tới dependency, concurrency, cache origin load và chi phí observability. Shadow không đồng nghĩa an toàn side effect; load test có thể làm quá tải môi trường dùng chung; warm-up có thể gây cache stampede và database burst.

Chọn tỷ lệ, tốc độ và tập dữ liệu phù hợp với headroom đã kiểm chứng. Tính tải tổng theo peak, không chỉ theo trung bình; theo dõi từng resource và dependency. Recreate có thể tạo cold-start burst, Rolling Update tạo surge theo từng Pod, Blue-Green giữ hai pool trong rollback window, còn Canary có thể cần candidate capacity lớn hơn tỷ lệ traffic. Chỉ tăng tải hoặc cutover khi technical/business gate đạt và có đủ dữ liệu quan sát.
