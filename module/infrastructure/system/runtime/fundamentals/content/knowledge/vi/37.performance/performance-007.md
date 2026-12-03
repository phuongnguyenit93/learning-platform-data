# Đo khởi động lạnh, giai đoạn làm nóng và trạng thái ổn định

Một chương trình có thể mất vài giây mới sẵn sàng sau khi khởi chạy, request đầu tiên có thể chậm hơn các request tiếp theo, và hiệu năng sau một thời gian chạy có thể khác đáng kể so với lúc vừa khởi động. Nếu chỉ đo một request hoặc chỉ lấy một con số trung bình, ta dễ kết luận sai về hiệu năng. Muốn đánh giá đúng cần tách **khởi động lạnh (cold start)**, **giai đoạn làm nóng (warm-up)** và **trạng thái ổn định (steady state)**, đồng thời định nghĩa rõ thời điểm bắt đầu, điều kiện kết thúc và trạng thái môi trường.

Bài thuộc chương **Hiệu năng** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài giải thích các loại cold start, nguyên nhân khiến lần chạy đầu khác các lần sau, cách tạo workload warm-up, cách nhận biết steady state và cách thiết kế phép đo lặp lại được. Mục tiêu là phân biệt thời gian khởi động của process với thời gian sẵn sàng phục vụ, phân biệt warm-up hợp lệ với cache được làm nóng quá mức, và tránh lấy số liệu chưa ổn định để đại diện cho hiệu năng dài hạn.

Sau bài học, bạn có thể:

- Phân biệt cold start, warm start, warm-up và steady state.
- Xác định cold start ở cấp process, container, host, runtime hoặc dependency.
- Tách thời gian khởi tạo process, thời gian readiness và latency của request đầu tiên.
- Nhận diện các nguồn warm-up như filesystem/page cache, DNS, connection pool, application cache, JIT và runtime metadata.
- Thiết kế workload warm-up an toàn, có thể lặp lại và gần với workload thật.
- Xác định steady state bằng nhiều chỉ số thay vì chỉ chờ một khoảng thời gian cố định.
- Đo p50/p95/p99, throughput, CPU, memory, GC, queue và error rate theo từng giai đoạn.
- Kiểm soát cache state, dữ liệu thử nghiệm, concurrency và môi trường giữa các lần chạy.
- Phân biệt hiệu năng cold-start với hiệu năng steady-state khi so sánh phiên bản.
- Tránh các sai lệch do warm-up làm thay đổi dữ liệu hoặc che giấu vấn đề vận hành.

## 1. Ba giai đoạn cần phân biệt

Một lần chạy phần mềm có thể được quan sát theo ba giai đoạn:

- **Cold start:** chương trình bắt đầu từ một trạng thái ít hoặc chưa có trạng thái runtime được chuẩn bị trước. Một số cache, kết nối, metadata hoặc dữ liệu hệ thống có thể chưa được nạp.
- **Warm-up:** chương trình đã khởi chạy và đang tích lũy trạng thái cần thiết để xử lý workload hiệu quả hơn. Các cache được lấp đầy, connection được tạo, code path được thực thi và runtime có thể hoàn tất một số công việc tối ưu hóa.
- **Steady state:** workload và các chỉ số quan trọng đã đạt vùng vận hành tương đối ổn định trong điều kiện tải xác định.

~~~mermaid
flowchart LR
    A["Cold start<br/>Trạng thái ban đầu"] --> B["Warm-up<br/>Cache / connection / runtime"]
    B --> C["Steady state<br/>Hành vi ổn định theo workload"]
    C --> D["Sustained operation<br/>Theo dõi drift và tải dài hạn"]
~~~

Đây là mô hình quan sát, không phải mọi ứng dụng đều có ranh giới rõ ràng giữa các giai đoạn. Một số chương trình đạt trạng thái ổn định rất nhanh; một số khác có nhiều đợt warm-up hoặc thay đổi trạng thái theo chu kỳ.

### 1.1. Cold start không có một định nghĩa duy nhất

“Cold” phải được định nghĩa theo trạng thái nào đang được làm mới. Ví dụ:

- Process mới nhưng host đã chạy lâu.
- Container mới trên node đang có filesystem/page cache nóng.
- Host hoặc VM vừa khởi động.
- Runtime mới nhưng dependency và database đã có connection/cache.
- Serverless instance mới được tạo nhưng image/runtime artifact đã được cache ở hạ tầng.

Các tình huống này không có cùng chi phí khởi động. Khi báo cáo kết quả, cần nói rõ cold start ở cấp nào.

### 1.2. Warm-up không nhất thiết là một bước riêng

Warm-up có thể diễn ra:

- Tự nhiên qua traffic thật.
- Chủ động bằng synthetic request hoặc tác vụ nền.
- Trong quá trình startup trước khi readiness được công bố.
- Sau khi instance nhận traffic, khi một số code path hoặc cache chưa được sử dụng.

Một hệ thống có thể sẵn sàng phục vụ trước khi warm-up hoàn tất. Khi đó request đầu tiên vẫn có thể chậm hơn.

### 1.3. Steady state không có nghĩa mọi chỉ số đứng yên

Trong steady state, CPU, memory, request rate và latency vẫn dao động. Ý nghĩa là các chỉ số có phân phối hoặc xu hướng ổn định trong workload và cửa sổ quan sát đã chọn, không phải mọi giá trị đều bằng nhau.

## 2. Định nghĩa mốc thời gian trước khi đo

Một benchmark chỉ có ý nghĩa khi biết đồng hồ bắt đầu và kết thúc đang đo điều gì.

Các mốc thường gặp:

1. Process creation requested.
2. Process bắt đầu thực thi.
3. Runtime initialization bắt đầu/kết thúc.
4. Application initialization bắt đầu/kết thúc.
5. Listener/socket bắt đầu nhận kết nối.
6. Readiness check thành công.
7. Request đầu tiên được chấp nhận.
8. Request đầu tiên hoàn tất.
9. Warm-up workload hoàn tất.
10. Các metric đạt steady-state criteria.

### 2.1. Startup time

Startup time có thể được đo từ lúc process được tạo tới một milestone đã chọn, chẳng hạn application initialization complete hoặc readiness success.

Không nên dùng từ “startup time” mà không nói milestone. Thời gian từ process creation tới readiness khác thời gian tới request đầu tiên hoàn tất.

### 2.2. Time to ready và time to first useful response

- **Time to ready:** thời gian từ mốc bắt đầu đã định nghĩa tới khi instance được phép nhận traffic theo readiness policy.
- **Time to first response:** thời gian tới khi request đầu tiên hoàn tất.
- **Time to first useful response:** thời gian tới khi một request nghiệp vụ thực tế hoàn tất với chất lượng chấp nhận được.

Readiness có thể thành công trong khi cache hoặc connection pool vẫn lạnh. Nếu người dùng bị ảnh hưởng bởi request đầu tiên, cần đo cả first-response latency.

### 2.3. Warm-up duration

Warm-up duration là khoảng từ khi warm-up bắt đầu tới khi thỏa điều kiện kết thúc. Điều kiện có thể dựa trên số request, thời gian, cache hit rate, latency hoặc nhiều metric kết hợp.

### 2.4. Steady-state observation window

Sau khi xác định steady state, cần có một cửa sổ đo đủ dài để bao phủ biến động tải và chu kỳ nền. Đo vài giây có thể bỏ lỡ GC cycle, batch, refresh cache hoặc tác vụ định kỳ.

## 3. Các loại cold start

Cold start có thể phát sinh ở nhiều tầng, và nhiều tầng có thể cùng xảy ra.

| Phạm vi | Trạng thái lạnh | Chi phí có thể xuất hiện |
|---|---|---|
| Process | Process mới, chưa có state nội bộ | Parse config, tạo thread, khởi tạo module |
| Runtime | Runtime mới hoặc chưa tối ưu | Load metadata, JIT, class/type initialization |
| Container | Container mới | Mount namespace, load image layer, setup network |
| Host/VM | Máy vừa khởi động | Kernel, service, filesystem và page cache |
| Application cache | Cache rỗng hoặc hết hạn | Đọc dữ liệu nguồn, tính toán, populate cache |
| Connection | Pool chưa có connection | DNS, TCP, TLS, authentication, handshake |
| Dependency | Database/service vừa khởi động hoặc cache lạnh | Recovery, query plan, buffer/cache population |

### 3.1. Process cold start

Process mới có thể phải đọc cấu hình, load module, tạo thread, mở file, thiết lập logging, khởi tạo client và kết nối dependency. Số lượng thành phần khởi tạo và việc chúng có chạy tuần tự hay song song ảnh hưởng startup time.

### 3.2. Runtime cold start

Runtime có thể cần nạp metadata, chuẩn bị allocator, khởi tạo garbage collector, tạo code cache hoặc thực hiện tối ưu hóa khi code được sử dụng. Các chi tiết cụ thể phụ thuộc runtime; không phải mọi runtime đều có JIT hoặc GC.

### 3.3. Container và host cold start

Container mới không đồng nghĩa host lạnh. Image layer, filesystem page cache, DNS cache hoặc connection ở node có thể đã được sử dụng trước đó. Nếu muốn đo cold start toàn máy, cần kiểm soát cả trạng thái host/VM và hạ tầng liên quan.

### 3.4. Dependency cold start

Ứng dụng có thể khởi động nhanh nhưng request đầu tiên chậm vì database vừa thức dậy, DNS chưa cache, connection pool chưa mở hoặc remote service cần khởi tạo. Cần đo riêng dependency latency để không quy mọi chi phí cho application startup.

## 4. Vì sao lần chạy đầu thường chậm hơn?

Các nguyên nhân phổ biến gồm:

- Đọc cấu hình, schema, file hoặc module lần đầu.
- Page cache chưa chứa dữ liệu cần thiết.
- DNS lookup và connection handshake.
- TLS negotiation và authentication.
- Connection pool chưa có kết nối sẵn.
- Cache ứng dụng chưa được populate.
- Query plan hoặc prepared statement chưa được tạo.
- Runtime/JIT chưa quan sát đủ code path để tối ưu.
- Metadata, type, plugin hoặc resource chưa được load.
- Allocator, thread pool hoặc worker pool chưa đạt cấu hình vận hành.
- Dependency cần recovery hoặc warm-up nội bộ.

### 4.1. Không phải mọi lần đầu đều chậm vì JIT

JIT là một nguồn warm-up trong một số runtime, nhưng không phải lời giải thích mặc định cho mọi chương trình. Một ứng dụng native không có JIT vẫn có thể chậm ở request đầu do filesystem cache, connection pool, DNS hoặc application cache.

### 4.2. Cache có nhiều tầng

Một lần request có thể chạm:

- CPU cache và memory hierarchy.
- OS page cache.
- Runtime metadata/code cache.
- Application cache.
- Database buffer/query cache.
- DNS cache.
- Connection pool.
- CDN hoặc remote service cache.

“Cache nóng” phải chỉ rõ cache nào. Một cache nóng không đảm bảo cache khác cũng nóng.

### 4.3. Warm-up có thể cải thiện một metric và làm xấu metric khác

Populate cache có thể giảm latency request nhưng làm tăng memory. Mở nhiều connection có thể giảm handshake latency nhưng tăng file descriptor và tải lên dependency. JIT có thể cải thiện throughput sau một thời gian nhưng tiêu tốn CPU trong warm-up.

## 5. Đo startup theo từng milestone

Thay vì chỉ ghi một tổng thời gian, nên đo các đoạn chính trong startup.

Ví dụ:

| Milestone | Timestamp tương đối | Ý nghĩa |
|---|---:|---|
| Process created | 0 ms | Mốc bắt đầu |
| Runtime ready | 180 ms | Runtime hoàn tất phần khởi tạo ban đầu |
| Configuration loaded | 260 ms | Đọc và xác thực cấu hình |
| Dependencies initialized | 900 ms | Client/dependency sẵn sàng |
| Listener accepting | 980 ms | Có thể nhận kết nối |
| Readiness passed | 1.050 ms | Được phép nhận traffic |
| First useful response | 1.420 ms | Request nghiệp vụ đầu tiên hoàn tất |

Các con số chỉ minh họa. Khi instrument, nên dùng monotonic clock để đo duration và gắn wall-clock timestamp riêng nếu cần tương quan với log bên ngoài.

### 5.1. Tách initialization tuần tự và song song

Nếu startup gồm nhiều task song song, tổng thời gian không bằng tổng duration của tất cả task. Một task chậm nhất có thể nằm trên critical path; các task khác có thể chạy đồng thời.

Tracing startup giúp thấy:

- Task nào chạy song song.
- Task nào chặn readiness.
- Task nào chạy nền sau readiness.
- Dependency nào chi phối critical path.

### 5.2. Readiness và liveness có mục tiêu khác nhau

- **Readiness:** instance có đủ khả năng nhận traffic theo policy hay chưa.
- **Liveness:** process có còn hoạt động và cần tiếp tục chạy hay không.

Không nên dùng liveness để thay thế readiness. Một process còn sống nhưng chưa load cấu hình hoặc chưa kết nối dependency cần thiết có thể chưa sẵn sàng.

### 5.3. Đừng trì hoãn readiness chỉ để che latency

Chờ warm-up hoàn toàn trước khi nhận traffic có thể làm tăng time-to-ready và kéo dài rollout. Cần quyết định phần warm-up nào là bắt buộc trước traffic, phần nào có thể diễn ra dần sau khi instance nhận traffic.

## 6. Thiết kế warm-up workload

Warm-up workload nên kích hoạt các đường xử lý quan trọng và chuẩn bị tài nguyên cần thiết mà không tạo side effect ngoài ý muốn.

### 6.1. Chọn code path đại diện

Chọn operation theo:

- Tần suất sử dụng.
- Mức độ quan trọng với latency.
- Chi phí khởi tạo lần đầu.
- Các dependency cần thiết.
- Loại dữ liệu và kích thước request.

Không nhất thiết phải warm-up mọi endpoint. Những code path hiếm hoặc không quan trọng có thể để tự khởi tạo khi được gọi.

### 6.2. Dùng dữ liệu thử nghiệm an toàn

Warm-up nên dùng dữ liệu synthetic hoặc fixture được thiết kế cho mục đích này. Tránh:

- Tạo giao dịch thật.
- Gửi email/SMS cho người dùng.
- Tạo đơn hàng hoặc thanh toán.
- Thay đổi trạng thái nghiệp vụ.
- Làm tăng quota của dependency.
- Ghi dữ liệu thử vào production dataset mà không có cleanup.

Nếu cần gọi endpoint nghiệp vụ, phải có cơ chế idempotency, test tenant hoặc chế độ dry-run phù hợp.

### 6.3. Warm-up không nên tạo tải đột biến

Nếu mọi replica cùng lúc mở connection hoặc gửi request warm-up, dependency có thể bị quá tải. Có thể dùng:

- Jitter hoặc stagger theo instance.
- Giới hạn concurrency.
- Rate limit riêng cho warm-up.
- Backoff khi dependency bận.
- Warm-up theo mức ưu tiên.

### 6.4. Warm-up theo giai đoạn

Một trình tự có thể gồm:

1. Khởi tạo runtime và cấu hình bắt buộc.
2. Mở một số connection tối thiểu.
3. Nạp metadata/schema cần thiết.
4. Chạy operation nhẹ để xác nhận dependency.
5. Warm-up các code path quan trọng.
6. Tăng dần concurrency tới mức dự kiến.
7. Theo dõi latency, error, CPU, memory và queue.
8. Kết thúc khi tiêu chí warm-up đạt hoặc timeout.

Trình tự cụ thể phải dựa trên dependency graph của ứng dụng.

## 7. Warm-up cache và connection pool

Cache và connection pool là hai nguồn khác biệt thường gây first-request latency.

### 7.1. Application cache

Cache có thể được populate bằng:

- Tải danh mục hoặc cấu hình cần thiết.
- Đọc các key có tần suất truy cập cao.
- Tính trước dữ liệu tổng hợp.
- Nạp metadata và lookup table.

Cần xác định cache nào có thể warm-up an toàn, cache nào quá lớn hoặc phụ thuộc dữ liệu cá nhân/tenant.

### 7.2. Cache stampede

Khi cache rỗng hoặc hết hạn, nhiều request cùng lúc có thể tính/tải lại cùng dữ liệu. Đây là cache stampede. Warm-up chủ động có thể giảm khả năng xảy ra, nhưng cần cơ chế single-flight, request coalescing hoặc refresh có kiểm soát.

### 7.3. Connection pool

Connection pool có thể khởi tạo lazy khi request đầu tiên đến. Có thể mở sẵn một số connection để giảm latency ban đầu, nhưng không nên luôn mở tối đa ngay lúc startup.

Kiểm tra:

- Minimum/maximum pool size.
- Connection lifetime và idle timeout.
- TLS/authentication cost.
- Database/server connection limit.
- Số replica cùng khởi động.
- Retry/backoff khi dependency chưa sẵn sàng.

### 7.4. Warm connection không bảo đảm query nhanh

Một connection đã mở không có nghĩa query plan, buffer cache, data page hoặc transaction state đều nóng. Đo riêng connect time và operation time.

## 8. Runtime warm-up và JIT

Một số runtime thực hiện công việc tối ưu hóa dựa trên code path đã được thực thi. Trong trường hợp có JIT, code có thể bắt đầu ở dạng chưa tối ưu, sau đó được biên dịch hoặc tối ưu khi runtime thu thập đủ thông tin.

### 8.1. Các giai đoạn có thể gặp

- Load code/module/type.
- Thực thi lần đầu và khởi tạo metadata.
- Thu thập profile hoặc execution feedback.
- Compile/optimize code nếu runtime hỗ trợ.
- Chuyển sang phiên bản code được tối ưu.

Các bước này phụ thuộc runtime và có thể không xuất hiện ở mọi hệ thống.

### 8.2. Warm-up JIT cần workload đại diện

Nếu warm-up chỉ gọi một endpoint đơn giản, runtime có thể không tối ưu code path của các endpoint quan trọng. Nếu input shape trong warm-up khác production, profile có thể không đại diện cho workload thật.

### 8.3. Warm-up có thể tiêu thụ CPU

JIT compilation hoặc initialization có thể tạo CPU spike. Nếu warm-up quá mạnh, instance có thể bị throttled hoặc làm ảnh hưởng node và dependency. Cần theo dõi tài nguyên trong warm-up, không chỉ latency sau khi hoàn tất.

### 8.4. Không áp dụng giả định JIT cho mọi runtime

Một số runtime không dùng JIT; một số dùng ahead-of-time compilation; một số có interpreter, bytecode hoặc cơ chế tối ưu khác. Khái niệm chung là runtime có thể cần thời gian để chuẩn bị trạng thái thực thi, nhưng cơ chế cụ thể phải được xác định theo nền tảng.

## 9. Định nghĩa steady state

Steady state là vùng mà hệ thống có hành vi đủ ổn định để đo và so sánh trong workload đã chọn.

Không nên định nghĩa steady state chỉ bằng “đã chạy 30 giây” hoặc “đã gửi 1.000 request” nếu không có bằng chứng rằng các metric đã ổn định.

### 9.1. Dùng nhiều tín hiệu

Có thể xem xét:

- Throughput ổn định trong các cửa sổ liên tiếp.
- p50/p95/p99 latency không còn xu hướng tăng/giảm rõ rệt.
- CPU per operation tương đối ổn định.
- Allocation rate và GC behavior ổn định.
- Cache hit rate đạt vùng mục tiêu.
- Connection pool đã đạt trạng thái dự kiến.
- Queue depth/age không tăng liên tục.
- Error rate không có spike warm-up.

### 9.2. Steady state theo workload class

Một service có thể ổn định với request đọc nhưng chưa ổn định với request ghi hoặc endpoint ít dùng. Cần xác định steady state cho loại workload mà benchmark muốn đánh giá.

### 9.3. Steady state có thể không tồn tại

Với workload thay đổi liên tục, autoscaling, cache eviction, batch hoặc traffic theo mùa, hệ thống có thể không có một plateau rõ ràng. Khi đó nên đo theo workload phase hoặc phân phối theo thời gian thay vì ép kết luận rằng hệ thống đã đạt steady state.

## 10. Cách xác định warm-up hoàn tất

Một chính sách warm-up cần điều kiện kết thúc có thể kiểm tra.

Ví dụ điều kiện kết hợp:

- Đã chạy ít nhất một tập request đại diện.
- Cache hit rate vượt ngưỡng mục tiêu.
- Connection pool có số connection tối thiểu.
- Latency p95 của warm-up request nằm trong vùng cho phép qua nhiều cửa sổ liên tiếp.
- CPU throttling không tăng bất thường.
- Queue không tích lũy backlog.
- Không có lỗi khởi tạo hoặc dependency.

### 10.1. Dùng cửa sổ liên tiếp

Một cửa sổ đơn lẻ có thể bị may mắn hoặc nhiễu. Có thể yêu cầu nhiều cửa sổ liên tiếp đạt tiêu chí trước khi đánh dấu warm-up complete.

### 10.2. Có timeout và fallback

Warm-up có thể không hoàn tất do dependency lỗi hoặc cache quá lớn. Cần xác định:

- Timeout tối đa.
- Instance có được nhận traffic một phần không.
- Có retry hay chuyển sang degraded mode không.
- Có đánh dấu unhealthy hoặc rollback không.
- Ai nhận cảnh báo khi warm-up không đạt.

### 10.3. Không warm-up vô hạn

Nếu tiêu chí quá nghiêm ngặt, instance có thể không bao giờ được readiness. Cần phân biệt điều kiện bắt buộc với mục tiêu tối ưu; phần warm-up không thiết yếu có thể tiếp tục nền sau khi nhận traffic.

## 11. Metrics cần thu thập theo giai đoạn

Không chỉ đo latency. Cần thu thập những metric giải thích được nguyên nhân.

| Nhóm | Metric gợi ý | Ý nghĩa |
|---|---|---|
| Startup | Process start, runtime init, ready time | Chi phí khởi động |
| Request | First request latency, p50/p95/p99 | Trải nghiệm request |
| Throughput | Requests/second, operations/second | Năng lực xử lý |
| CPU | CPU time, utilization, throttling | Chi phí thực thi và giới hạn |
| Memory | RSS, heap used/committed, allocation rate | Chi phí và tăng trưởng bộ nhớ |
| GC | Count, pause, promotion, collection duration | Ảnh hưởng của thu gom |
| Cache | Hit/miss, fill rate, eviction | Mức độ warm cache |
| Connection | Pool size, creation time, wait time | Mức sẵn sàng dependency |
| Queue | Depth, age, enqueue/dequeue rate | Backlog và chờ |
| Errors | Error rate, timeout, retry | Độ ổn định |

### 11.1. Gắn nhãn giai đoạn

Metric nên có cách xác định phase như cold-start, warm-up, steady-state hoặc post-deploy. Nếu không, dashboard có thể trộn các giai đoạn và làm percentile khó diễn giải.

### 11.2. Không tạo cardinality quá cao

Không nên gắn request ID, user ID hoặc key động vào metric labels. Dùng trace/log để điều tra từng request; metric nên tổng hợp theo endpoint class, instance hoặc workload class phù hợp.

### 11.3. Theo dõi cả per-instance và aggregate

Aggregate service metrics có thể che giấu một replica vừa khởi động và một replica đã nóng. Cần quan sát tuổi instance, phase và phân phối tải.

## 12. Đo latency đúng cách

### 12.1. First request riêng biệt

Không gộp latency của request đầu tiên với steady-state latency nếu mục tiêu là phân biệt cold path. Báo cáo riêng:

- First request latency.
- Các request trong warm-up.
- Steady-state latency.

### 12.2. Dùng histogram và percentile

Average không thể hiện tail latency. Một số ít request đầu rất chậm có thể bị che trong average của hàng nghìn request nhanh. Báo cáo p50, p95, p99 và sample count.

### 12.3. Percentile cần đủ mẫu

p99 từ một tập rất nhỏ không ổn định. Cần đủ số request và nhiều lần chạy để ước lượng tail. Khi số mẫu không đủ, ghi rõ giới hạn thay vì diễn giải quá mức.

### 12.4. Tách latency client và server

Client-observed latency có thể gồm DNS, connection setup, TLS, network transit và server processing. Server-side span có thể chỉ đo phần sau khi request tới process. Cần chọn metric theo câu hỏi benchmark.

## 13. Thiết kế benchmark cold start

Cold-start benchmark cần kiểm soát trạng thái ban đầu và lặp lại nhiều lần.

### 13.1. Xác định coldness

Ghi rõ:

- Process mới hay host mới?
- Image/layer có sẵn không?
- Filesystem/page cache có được giữ không?
- DNS cache được reset hay không?
- Connection pool mới hay dùng chung?
- Application cache rỗng hay được restore?
- Dependency có được restart/reset không?

Không nên gọi benchmark là “cold start” nếu chỉ restart process nhưng giữ toàn bộ cache ở host và dependency mà không nêu điều đó.

### 13.2. Reset có chọn lọc

Reset host hoặc dependency có thể gây ảnh hưởng lớn và làm phép đo khó lặp lại. Chỉ reset những thành phần cần cho giả thuyết đang kiểm tra, ghi lại thao tác và bảo đảm môi trường test an toàn.

### 13.3. Lặp nhiều lần

Cold-start latency có thể biến động do scheduling, disk, network và hạ tầng chia sẻ. Chạy nhiều lần trên môi trường tương đương, báo median và phân phối; tránh chỉ chọn lần nhanh nhất.

### 13.4. Ghi nhận trạng thái môi trường

Ghi phiên bản binary/runtime, cấu hình, image, OS/kernel, CPU/memory limit, node class, dependency version, cache state và workload. Nếu không, chênh lệch giữa các lần chạy có thể đến từ môi trường.

## 14. Thiết kế benchmark warm-up và steady state

### 14.1. Warm-up workload

Chọn workload đại diện về:

- Endpoint/operation mix.
- Payload size và data shape.
- Read/write ratio.
- Concurrency.
- Cache key distribution.
- Dependency access pattern.

Warm-up quá đơn giản có thể làm nóng sai cache hoặc code path.

### 14.2. Steady-state load

Sau warm-up, giữ workload ổn định trong cửa sổ đo. Kiểm soát arrival rate hoặc concurrency để các lần chạy có thể so sánh.

### 14.3. Tránh coordinated omission

Nếu load generator chỉ gửi request mới sau khi request trước hoàn tất, khi hệ thống chậm nó cũng giảm tốc độ gửi và có thể đánh giá thấp latency. Chọn mô hình open-loop hoặc closed-loop có hiểu rõ semantics; nếu dùng closed-loop, ghi rõ và xem xét coordinated omission.

### 14.4. Không để warm-up và measurement chồng lấn ngoài ý muốn

Đánh dấu rõ thời điểm warm-up kết thúc. Nếu warm-up request vẫn đang chạy trong lúc đo steady state, latency/throughput sẽ bị trộn và tài nguyên bị cạnh tranh.

## 15. So sánh phiên bản và cấu hình

Khi so sánh hai bản build, cần tách cold-start performance với steady-state performance.

Ví dụ:

| Chỉ số | Phiên bản A | Phiên bản B |
|---|---:|---:|
| Time to ready | 1,2 s | 0,9 s |
| First request p95 | 480 ms | 520 ms |
| Warm-up duration | 35 s | 50 s |
| Steady-state p95 | 90 ms | 72 ms |
| CPU per request | 4,2 ms | 4,6 ms |

Ví dụ cho thấy B sẵn sàng nhanh hơn và steady-state latency tốt hơn, nhưng first request và warm-up lại chậm hơn; CPU per request cũng tăng. Không thể kết luận B tốt hơn trên mọi tiêu chí.

### 15.1. Chọn metric theo mục tiêu sản phẩm

- Serverless hoặc autoscaling nhanh: cold start và time-to-ready có thể quan trọng.
- Service chạy lâu: steady-state throughput, latency và resource cost có thể quan trọng hơn.
- Interactive desktop/CLI: time-to-first-useful-action có thể quan trọng.
- Worker/batch: warm-up overhead và tổng thời gian hoàn thành job có thể quan trọng.

### 15.2. So sánh cùng workload và capacity

Giữ cùng CPU/memory quota, số instance, dependency, request mix và dữ liệu. Nếu thay đổi nhiều yếu tố cùng lúc, không thể quy kết nguyên nhân cho riêng phiên bản.

### 15.3. Báo cáo trade-off

Một phiên bản có thể startup nhanh hơn nhưng tiêu thụ memory lớn hơn; warm-up lâu hơn nhưng steady-state nhanh hơn; hoặc first request chậm hơn do tối ưu hóa lazy. Báo cáo nên trình bày các trade-off thay vì chỉ chọn một chỉ số thuận lợi.

## 16. Warm-up trong production và rollout

Warm-up production có thể giảm latency cho người dùng, nhưng cần phối hợp với rollout và capacity.

### 16.1. Readiness gate

Deployment controller có thể chỉ đưa instance vào load balancer khi readiness pass. Nếu warm-up là điều kiện bắt buộc, readiness có thể chờ một phần warm-up.

### 16.2. Warm-up traffic

Warm-up request có thể:

- Chạy nội bộ trên instance.
- Được gửi từ deployment controller.
- Được gửi qua load balancer nhưng gắn nhãn và không tạo side effect.
- Dùng endpoint chuyên biệt.

Phải tránh để warm-up request vô tình tác động tới dữ liệu thật hoặc được tính như traffic khách hàng trong quota/billing.

### 16.3. Rolling deployment và thundering herd

Khi nhiều replica cùng restart, chúng có thể đồng thời:

- Tải config và secret.
- Mở connection database.
- Nạp cache.
- Chạy migration/check.
- Gửi warm-up request.

Điều này có thể tạo thundering herd lên dependency. Dùng rollout giới hạn, jitter, connection ramp-up và warm-up concurrency cap.

### 16.4. Giữ capacity phục vụ trong lúc rollout

Nếu tất cả instance mới đều chưa warm nhưng instance cũ đã bị drain, hệ thống có thể thiếu capacity. Cần tính surge capacity, readiness policy và tốc độ rollout để vẫn phục vụ tải.

## 17. Những sai lệch và bẫy thường gặp

### 17.1. Đo cold start nhưng không reset state

Restart process nhưng giữ application cache ngoài process hoặc connection proxy có thể khiến kết quả không phải cold ở cấp dependency.

### 17.2. Warm-up quá ít

Chỉ gọi health endpoint có thể không làm nóng các code path nghiệp vụ, connection pool hoặc cache quan trọng.

### 17.3. Warm-up quá nhiều

Warm-up toàn bộ dataset hoặc tất cả endpoint có thể làm tăng startup time, memory pressure và tải dependency mà người dùng thực tế không cần.

### 17.4. Dùng thời gian cố định làm tiêu chí duy nhất

Một thời gian warm-up cố định không đảm bảo cache đã đủ nóng hoặc runtime đã ổn định. Cần metric và điều kiện kết thúc.

### 17.5. Bỏ qua first-request latency

Readiness pass không đảm bảo request đầu tiên nhanh. Nếu người dùng đầu tiên chịu chi phí warm-up, cần đo và quyết định có warm-up trước hay chấp nhận lazy initialization.

### 17.6. Chỉ báo cáo average

Cold start có phân phối biến động lớn. Một vài lần chạy nhanh không thể đại diện cho p95/p99 hoặc độ tin cậy.

### 17.7. Warm-up che giấu lỗi

Warm-up có thể tạo cache state không giống production, làm dependency được giữ nóng liên tục hoặc che một bug lazy initialization. Cần test cả instance mới, cache miss và trạng thái sau idle.

## 18. Kế hoạch đo mẫu

Một kế hoạch thực nghiệm có thể ghi như sau:

| Thành phần | Quy định |
|---|---|
| Mục tiêu | Đo time-to-ready, first-request latency và steady-state p95 |
| Đơn vị thử | Một process/container mới |
| Cold state | Process mới; node và dependency giữ nguyên |
| Workload warm-up | Tập request đọc đại diện, không tạo side effect |
| Warm-up stop | 3 cửa sổ liên tiếp đạt latency/cache criteria hoặc timeout |
| Steady-state load | Arrival rate cố định, request mix đã định nghĩa |
| Measurement window | 10 phút sau warm-up |
| Repetitions | Nhiều lần độc lập trên capacity tương đương |
| Metrics | Ready time, first request, p50/p95/p99, throughput, CPU, memory, GC, queue, errors |
| Report | Median, spread/percentile, sample count và môi trường |

Các giá trị trong bảng là ví dụ để minh họa cách ghi kế hoạch; cần chọn theo hệ thống thực tế.

### 18.1. Mẫu báo cáo kết quả

Một báo cáo tốt nên có:

- Định nghĩa cold state.
- Mốc bắt đầu/kết thúc của từng duration.
- Phiên bản ứng dụng và runtime.
- Cấu hình tài nguyên và môi trường.
- Workload và số lần lặp.
- Warm-up criteria.
- Kết quả theo từng phase.
- Metric distribution và sample count.
- Các sai lệch hoặc lần chạy bị loại cùng lý do.
- Trade-off và giới hạn kết luận.

## 19. Ví dụ tổng hợp: service autoscaling

Một service có thể scale từ 2 lên 10 replica khi traffic tăng. Replica mới khởi động nhanh nhưng request đầu tiên gọi database chậm do connection pool chưa mở và cache chưa được nạp.

### 19.1. Triệu chứng

- Time-to-ready khoảng 1 giây.
- First request p95 cao hơn nhiều so với replica cũ.
- Sau vài chục giây, latency giảm.
- CPU có spike trong warm-up.
- Database connection count tăng đột ngột khi scale-out.

### 19.2. Phân tích

Tách các giai đoạn:

1. Process/runtime startup.
2. Database connection creation.
3. Cache population.
4. First request.
5. Steady-state request.

Trace cho thấy phần lớn first-request latency nằm ở connection establishment và cache miss. CPU spike chủ yếu do deserialize dữ liệu cache.

### 19.3. Cải thiện có kiểm soát

- Mở một số connection tối thiểu với ramp-up.
- Warm-up cache theo tập key đại diện và giới hạn concurrency.
- Dùng jitter giữa replica.
- Đặt readiness theo các dependency bắt buộc, cho phép phần warm-up còn lại tiếp tục nền.
- Theo dõi first-request latency theo tuổi replica.

### 19.4. Xác minh

Chạy lại scale-out test với cùng traffic profile. So time-to-ready, first-request p95, warm-up duration, database connection spike, CPU và steady-state latency. Cải thiện chỉ được xem là đạt nếu không làm tăng lỗi hoặc tạo quá tải dependency.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Cold start chỉ là thời gian tạo process.” | Nó có thể gồm runtime, container, host, cache và dependency cold state. |
| “Restart process luôn tạo cold environment.” | Page cache, DNS, proxy, database và cache ngoài process có thể vẫn nóng. |
| “Readiness pass nghĩa là request đầu tiên nhanh.” | Instance có thể nhận traffic trước khi cache/connection/code path được warm. |
| “Warm-up chỉ cần gọi health check.” | Health check có thể không kích hoạt workload path quan trọng. |
| “Warm-up càng nhiều càng tốt.” | Warm-up quá mức làm tăng startup time, memory và tải dependency. |
| “Steady state là mọi metric đứng yên.” | Chỉ cần phân phối/xu hướng ổn định trong workload và cửa sổ đã định nghĩa. |
| “Đợi một khoảng thời gian cố định là đủ.” | Cần criteria dựa trên metric, workload và timeout. |
| “JIT là nguyên nhân của mọi cold start.” | Filesystem, DNS, connection, cache và dependency cũng có thể chi phối. |
| “CPU spike trong warm-up là lỗi.” | Có thể là chi phí chuẩn bị; cần xem mức độ và ảnh hưởng capacity. |
| “Cache nóng ở app nghĩa là mọi cache đều nóng.” | Cache tồn tại ở nhiều tầng độc lập. |
| “Warm-up request không ảnh hưởng dữ liệu.” | Request có thể tạo giao dịch, gửi thông báo, dùng quota hoặc làm thay đổi state. |
| “Average latency đủ để so sánh.” | Cần percentile, sample count và nhiều lần chạy. |
| “Steady-state benchmark đại diện cho serverless cold start.” | Hai mục tiêu đo khác nhau và cần báo cáo riêng. |
| “Tăng replica không ảnh hưởng dependency.” | Replica mới có thể tạo connection và warm-up load đồng thời. |

## 21. Ghi nhớ và áp dụng

Khi đo cold start, warm-up và steady state, hãy hỏi:

1. **Cold ở tầng nào?** Process, runtime, container, host, cache hay dependency?
2. **Mốc đo là gì?** Process creation, runtime ready, readiness, first response hay first useful response?
3. **Warm-up làm nóng gì?** Code path, cache, connection, metadata hay dependency?
4. **Workload có đại diện không?** Request mix, payload, concurrency và data shape có gần production?
5. **Warm-up có side effect không?** Có ghi dữ liệu, gửi thông báo, dùng quota hoặc tạo giao dịch?
6. **Có gây thundering herd không?** Nhiều instance có đồng thời warm-up dependency?
7. **Khi nào warm-up hoàn tất?** Có nhiều metric, cửa sổ liên tiếp và timeout không?
8. **Steady state được xác định ra sao?** Throughput, latency, CPU, memory, GC, cache và queue có ổn định?
9. **Phép đo có lặp lại được không?** Cold state, môi trường, workload và resource limits có được ghi nhận?
10. **Đã tách kết quả theo phase chưa?** Startup, first request, warm-up và steady state có được báo cáo riêng?
11. **Có đủ mẫu không?** Percentile và số lần chạy có đủ tin cậy?
12. **Có trade-off nào?** Startup nhanh hơn có làm tăng memory, CPU hoặc dependency load không?

**Cold start** mô tả chi phí bắt đầu từ một trạng thái cụ thể. **Warm-up** là giai đoạn runtime và ứng dụng chuẩn bị cache, connection, code path hoặc dữ liệu cần thiết. **Steady state** là vùng vận hành có phân phối metric tương đối ổn định dưới workload xác định. Đo riêng từng phase và nêu rõ trạng thái môi trường giúp benchmark phản ánh đúng trải nghiệm khởi động lẫn hiệu năng dài hạn.

Trong **RUNTIME_FUNDAMENTALS**, hiệu năng runtime thay đổi theo trạng thái của chương trình, hệ điều hành, môi trường triển khai và dependency. Định nghĩa mốc thời gian, kiểm soát warm-up và xác minh steady state giúp so sánh công bằng giữa phiên bản/cấu hình, đồng thời phát hiện chi phí ẩn ở lần chạy đầu — độc lập với ngôn ngữ lập trình.
