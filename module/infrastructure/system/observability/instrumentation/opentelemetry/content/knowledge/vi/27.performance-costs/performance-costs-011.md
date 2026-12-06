# Đo so sánh khi bật hoặc tắt instrumentation

OpenTelemetry instrumentation giúp ứng dụng Java/Spring Boot tạo traces, metrics và logs có ngữ cảnh, nhưng mỗi hoạt động đo lường đều có chi phí. Instrumentation có thể thêm công việc vào request path, tạo span và metric point, cấp phát object, cập nhật context, ghi log, serialize payload và gửi dữ liệu qua mạng. Collector và backend tiếp tục tiêu thụ CPU, memory, network, storage và chi phí ingest.

Muốn biết chi phí thực tế, cần đo cùng một workload trong hai trạng thái: instrumentation tắt và instrumentation bật. So sánh phải giữ ổn định phiên bản ứng dụng, dữ liệu, JVM, tài nguyên, tải và môi trường. Nếu thay đổi nhiều yếu tố cùng lúc, khó xác định phần chênh lệch đến từ instrumentation hay từ hệ thống thử nghiệm.

Bài này thuộc module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, tập trung vào đo lường overhead của instrumentation trong ứng dụng Java/Spring Boot và chi phí phát sinh trên toàn đường telemetry.

## 1. Mục tiêu của phép đo

Một phép đo có ích cần trả lời được các câu hỏi:

- Instrumentation làm tăng latency của request bao nhiêu?
- Throughput thay đổi thế nào ở cùng mức tài nguyên?
- CPU, heap, allocation rate và garbage collection thay đổi ra sao?
- Số thread, network traffic và kích thước payload tăng bao nhiêu?
- Collector cần thêm CPU, memory và queue capacity nào?
- Backend nhận thêm bao nhiêu telemetry và chi phí ingest/retention tăng thế nào?
- Sampling, batching và lọc instrumentation làm thay đổi chi phí ra sao?
- Overhead có còn chấp nhận được ở tải bình thường, burst và peak không?

Không chỉ đo CPU. Một cấu hình có thể dùng CPU tăng ít nhưng làm p99 latency tăng đáng kể, tạo nhiều allocation hoặc đẩy chi phí lưu trữ lên cao.

## 2. Phân biệt ba lớp chi phí

Đường telemetry có nhiều tầng. Cần phân biệt overhead trong ứng dụng với chi phí Collector và backend.

~~~mermaid
flowchart LR
    A["Spring Boot request"] --> B["Instrumentation + SDK"]
    B --> C["OTLP export"]
    C --> D["Collector"]
    D --> E["Backend ingest"]
    E --> F["Index / storage / retention"]
~~~

| Lớp | Thành phần tiêu thụ tài nguyên | Chỉ số cần đo |
|---|---|---|
| Ứng dụng/JVM | Agent, instrumentation hooks, SDK, span processors, metric readers, log bridge | Latency, throughput, CPU, heap, allocation, GC, thread |
| Đường truyền/Collector | Serialization, network, receiver, processor, exporter, queue, retry | Bytes, CPU, memory, queue, export latency, dropped data |
| Backend | Ingest, indexing, query, replication, retention | Ingest rate, cardinality, storage growth, query cost, retention cost |

Nếu chỉ nhìn CPU của Spring Boot, có thể bỏ sót chi phí chuyển sang Collector. Nếu chỉ nhìn backend ingest, có thể không thấy request latency bị ảnh hưởng ngay trong JVM.

Nên báo cáo cả chi phí theo từng tầng và tổng chi phí của topology đang vận hành.

## 3. Thiết kế phép so sánh A/B

Tạo hai cấu hình có cùng code và workload:

- **A — Baseline:** instrumentation không được khởi tạo hoặc không được kích hoạt.
- **B — Instrumented:** instrumentation được bật và telemetry được export theo cấu hình dự kiến.

~~~mermaid
flowchart TD
    W["Cùng workload và dữ liệu"] --> A["Run A: instrumentation OFF"]
    W --> B["Run B: instrumentation ON"]
    A --> MA["Đo latency / throughput / resources"]
    B --> MB["Đo latency / throughput / resources"]
    MA --> C["So sánh chênh lệch"]
    MB --> C
~~~

Nếu dùng OpenTelemetry Java Agent, có thể tạo baseline bằng cách chạy cùng application artifact mà không attach agent; ở nhánh B attach đúng phiên bản agent và cấu hình exporter mục tiêu. Nếu dùng SDK tự cấu hình, cần một cơ chế cấu hình để bật/tắt việc khởi tạo provider và instrumentation mà không thay đổi logic nghiệp vụ.

Giữ nguyên:

- Application build và dependency.
- JVM version, flags, heap size và garbage collector.
- Container image base và CPU/memory requests/limits.
- Số replica và cách phân phối request.
- Database, cache, downstream services và dữ liệu thử nghiệm.
- Load generator, concurrency, request mix và thời lượng.
- Network path và backend, trừ khi đang đo riêng tác động của từng tầng.

Không so sánh hai build khác nhau rồi quy toàn bộ chênh lệch cho instrumentation.

## 4. Tách chi phí instrumentation và chi phí export

Instrumentation và export là hai nguồn overhead liên quan nhưng khác nhau.

Có thể đo thêm các chế độ để tách nguyên nhân:

| Chế độ | Instrumentation | Export | Mục tiêu |
|---|---|---|---|
| A | Tắt | Không có | Baseline |
| B | Bật | Gửi đến Collector | Chi phí end-to-end dự kiến |
| C | Bật | Exporter/no-op hoặc export bị vô hiệu hóa theo cách SDK hỗ trợ | Ước lượng chi phí tạo context/span và hook trong process |
| D | Bật | Gửi với sampling/batching khác | Đánh giá trade-off cấu hình |

Chế độ C chỉ là phép đo phụ. No-op exporter không đại diện hoàn toàn cho cấu hình production vì serialization, queue, network và backpressure không còn giống nhau. Dùng nó để tách một phần chi phí trong JVM, không dùng thay cho phép đo B.

Không nên tắt exporter bằng cách đặt endpoint sai hoặc làm Collector unreachable để mô phỏng no-op. Cách đó tạo retry, timeout và queue pressure, khiến phép đo sai lệch.

## 5. Chuẩn bị workload đại diện

Workload phải phản ánh các đường code mà instrumentation sẽ quan sát:

- HTTP request đơn giản và request có nhiều bước xử lý.
- Database query và connection pool.
- HTTP client gọi service khác.
- Cache hit và cache miss.
- Async task hoặc message processing.
- Error path và exception logging.
- Request có payload nhỏ và payload lớn.
- Endpoint có tần suất cao và endpoint ít được gọi.

Nếu chỉ benchmark một endpoint rỗng, kết quả không đại diện cho service có database, network call và serialization.

Giữ tỷ lệ request giữa các nhóm ổn định trong mọi lần chạy. Nếu nhánh instrumentation bật có nhiều request lỗi hơn hoặc payload lớn hơn, chênh lệch không còn phản ánh riêng overhead.

## 6. Warm-up, JIT và thời gian đo

Java có class loading, JIT compilation, tiered compilation, connection pool initialization và cache warm-up. Đo ngay sau khi process khởi động thường cho kết quả không ổn định.

Một lượt benchmark nên có các giai đoạn:

1. Khởi động service và chờ health check ổn định.
2. Warm-up với workload đại diện để JIT và connection pool ổn định.
3. Chạy giai đoạn đo steady-state.
4. Chạy riêng một giai đoạn burst hoặc peak.
5. Dừng tải, chờ exporter flush và thu thập số liệu cuối.
6. Lặp lại nhiều lần để kiểm tra độ biến thiên.

Thời lượng warm-up và đo phụ thuộc ứng dụng. Không dùng một khoảng thời gian cố định cho mọi service; xác định trạng thái ổn định qua CPU, throughput, latency và compilation activity.

Chạy A và B theo thứ tự luân phiên hoặc ngẫu nhiên giữa các lần lặp để giảm ảnh hưởng của thay đổi nhiệt độ máy, cache backend, thời điểm tải cluster và các yếu tố môi trường.

## 7. Đo latency và throughput

Latency cần được đo ở phía client hoặc load generator để bao gồm thời gian người dùng thực sự chờ. Theo dõi:

- p50: latency trung vị.
- p90/p95: latency ở phần lớn request.
- p99: latency tail.
- Maximum latency: giá trị lớn nhất, dùng như tín hiệu bổ sung.
- Error rate và timeout.
- Throughput: request hoàn tất mỗi giây.

Không chỉ so sánh average latency. Instrumentation có thể ảnh hưởng chủ yếu đến tail latency do allocation, lock contention, export queue hoặc CPU contention.

Load generator phải nằm ngoài service được đo nếu mục tiêu là đo server overhead. Nếu load generator dùng chung CPU hoặc network với ứng dụng, kết quả sẽ bị nhiễu.

## 8. Đo CPU theo request

CPU utilization nên được ghi cùng throughput. CPU cao hơn có thể chỉ do hệ thống xử lý nhiều request hơn; để so sánh công bằng, đo CPU time trên mỗi request hoàn tất.

Một cách tính:

~~~text
CPU seconds per request =
    total process CPU seconds / completed requests
~~~

Ví dụ:

| Trạng thái | CPU time trong 60 giây | Request hoàn tất | CPU seconds/request |
|---|---:|---:|---:|
| OFF | 24 CPU-seconds | 12.000 | 0,0020 |
| ON | 27 CPU-seconds | 12.000 | 0,00225 |

Trong ví dụ, cùng số request được xử lý, CPU time/request tăng từ 0,0020 lên 0,00225 giây. Chênh lệch tương đối là 12,5%.

Cần đo CPU của process/container, không chỉ CPU tổng node. Nếu ứng dụng chạy nhiều replica, ghi cả tổng CPU và CPU trên mỗi replica.

## 9. Đo memory, allocation và garbage collection

Instrumentation có thể tạo thêm object cho span, attributes, events, context, metric aggregation và log correlation. Những object này làm tăng allocation rate và có thể thay đổi hành vi GC.

Theo dõi:

- Heap used sau GC.
- Heap committed và maximum heap.
- Non-heap memory.
- Process RSS/container memory.
- Allocation bytes per second.
- Object allocation rate nếu profiler hỗ trợ.
- GC count, pause time và total GC time.
- Số lần promotion và old-generation occupancy.
- OOM hoặc container memory pressure.

Heap used tại một thời điểm không đủ để kết luận memory overhead. Hai cấu hình có thể có heap sau GC gần nhau nhưng cấu hình instrumentation tạo allocation nhiều hơn, dẫn đến GC thường xuyên hơn.

Dùng Java Flight Recorder (JFR), GC logs hoặc profiler phù hợp để tìm allocation và hotspot. Không chạy profiler có overhead lớn trong toàn bộ benchmark production-like mà không ghi nhận tác động của profiler.

## 10. Đo thread và contention

Agent, SDK và exporter có thể tạo worker hoặc scheduler riêng. Instrumentation cũng có thể thêm callback và synchronization.

Theo dõi:

- Số thread theo tên và nhóm.
- Thread state và blocked time.
- Lock contention.
- Context switch.
- Executor queue depth.
- Rejected task.
- Deadlock hoặc thread leak.

Nếu instrumentation thêm nhiều thread nhưng workload không tăng, hãy xác định thread đó phục vụ batch export, metric collection hay logging. Không kết luận chỉ từ tổng số thread; cần xem thread nào tiêu thụ CPU hoặc bị block.

## 11. Đo network và kích thước telemetry

Khi instrumentation bật, ứng dụng có thể gửi OTLP định kỳ hoặc theo batch. Network overhead phụ thuộc số span, metric point, log record, attribute, event, compression và batch size.

Theo dõi:

- Bytes sent/received của application.
- Bytes giữa agent và gateway.
- Bytes từ gateway đến backend.
- Số request/batch export.
- Kích thước payload trung bình và p95.
- TLS handshake và connection reuse.
- Retry, timeout và retransmission.
- Queue occupancy và dropped telemetry.

Một trace có nhiều attributes hoặc exception stack trace dài có thể lớn hơn nhiều so với span đơn giản. Hãy đo payload thực tế thay vì chỉ đếm số span.

## 12. Đo overhead của từng loại signal

Traces, metrics và logs có đường xử lý khác nhau. Bật cả ba cùng lúc có thể che mất signal nào gây overhead.

Thiết kế các lượt chạy riêng:

| Lượt | Traces | Metrics | Logs | Mục tiêu |
|---|---|---|---|---|
| A | OFF | OFF | OFF | Baseline |
| B | ON | OFF | OFF | Chi phí tracing |
| C | OFF | ON | OFF | Chi phí metrics |
| D | OFF | OFF | ON | Chi phí log instrumentation |
| E | ON | ON | ON | Chi phí kết hợp |

Sau đó chạy thêm cấu hình thực tế có sampling, batching và filtering như production.

Tổng overhead của ba signal có thể không bằng tổng overhead đo riêng. Chúng có thể dùng chung thread, context, network connection hoặc resource; khi cùng bật, contention và allocation có thể tương tác.

## 13. Automatic instrumentation và custom instrumentation

Java Agent có thể tự instrument HTTP server/client, JDBC, messaging, framework và logging. Custom instrumentation có thể tạo thêm span và attributes cho logic nghiệp vụ.

Để đo đúng:

- Bật/tắt từng nhóm instrumentation nếu agent hỗ trợ.
- So sánh automatic instrumentation với custom spans riêng.
- Kiểm tra duplicate instrumentation trên cùng thư viện.
- Đếm span trên mỗi request.
- Đếm event và attributes trên mỗi span.
- Đo tỷ lệ span không có giá trị chẩn đoán.
- Kiểm tra instrumentation có tạo span cho health check, static asset hoặc endpoint không cần theo dõi.

Không xóa instrumentation chỉ vì nó tạo nhiều span; trước hết xác định span nào hữu ích cho chẩn đoán. Sau đó có thể loại trừ endpoint nhiễu hoặc giảm mức chi tiết phù hợp.

## 14. Sampling ảnh hưởng đến kết quả đo ra sao?

Sampling giảm lượng trace được ghi nhận/export, nhưng không loại bỏ mọi chi phí instrumentation.

- Head sampling tại SDK quyết định ghi nhận span ngay khi span được tạo. Trace không được sample vẫn có thể có một phần chi phí kiểm tra sampler và propagation context.
- Tail sampling tại Collector cần nhận span để đánh giá trace; nó có thể giảm lượng dữ liệu gửi backend nhưng vẫn tiêu thụ network, memory và CPU ở Collector.
- Parent-based sampling giúp giữ quyết định sampling nhất quán theo parent context trong các service.

Cần đo riêng các tỷ lệ sampling, ví dụ 100%, 25%, 10% và cấu hình production dự kiến. Không so sánh baseline OFF với cấu hình ON nhưng sampling quá thấp rồi kết luận instrumentation đầy đủ gần như miễn phí.

Khi giảm sampling, kiểm tra khả năng điều tra lỗi hiếm, trace completeness và policy giữ trace có lỗi hoặc latency cao. Sampling là trade-off giữa chi phí và độ bao phủ quan sát.

## 15. Cardinality làm tăng chi phí metrics

Metrics có chi phí phụ thuộc số series và tần suất điểm dữ liệu. Một metric với labels có giá trị biến thiên cao có thể tạo số series rất lớn.

Ví dụ các label rủi ro:

- request ID.
- user ID.
- order ID.
- session ID.
- URL đầy đủ có query string.
- SQL statement chứa giá trị động.

Nên dùng route template, method, status class và các dimension có tập giá trị giới hạn. Không đưa trace ID hoặc span ID vào metric labels; dùng exemplars hoặc liên kết trace phù hợp khi backend hỗ trợ.

Theo dõi active series, cardinality theo metric, samples per second và bytes ingest. Khi bật instrumentation metrics, kiểm tra các label do auto-instrumentation tạo ra trước khi mở rộng production.

## 16. Đo chi phí Collector riêng

Để tách chi phí ứng dụng khỏi Collector, đo resource usage của từng Collector instance hoặc deployment:

- CPU và memory.
- Received, accepted, refused và dropped telemetry.
- Queue size và queue utilization.
- Exporter send latency và failure.
- Số consumer/worker.
- Batch size và processor latency.
- Persistent queue disk I/O nếu dùng.
- Network bytes đến backend.

Một phép thử hữu ích là giữ nguyên application load và so sánh Collector với các mức instrumentation/sampling khác nhau. Nếu Collector CPU tăng mạnh khi bật traces nhưng application CPU chỉ tăng nhẹ, bottleneck có thể nằm ở processor, batch, exporter hoặc downstream network.

Không cộng CPU của application và Collector nếu chúng chạy trên cùng node mà không phân biệt phần phân bổ tài nguyên. Báo cáo cả theo container và tổng topology.

## 17. Đo chi phí ingest và retention của backend

Backend có thể tính phí theo GB ingest, số series, số spans, số logs, index, query hoặc thời gian retention. Cần quy đổi telemetry volume thành đơn vị chi phí mà nền tảng sử dụng.

Ước lượng bytes mỗi ngày:

~~~text
Daily telemetry bytes =
    average bytes per second x 86.400
~~~

Ước lượng dung lượng lưu trữ:

~~~text
Retention bytes =
    daily ingested bytes x retention days
~~~

Đây là ước lượng thô trước compression, indexing, replication, metadata và storage overhead. Dùng số liệu billing/usage thực tế của backend để tính chi phí cuối cùng.

Ví dụ minh họa:

| Cấu hình | Ingest trung bình | Ingest/ngày |
|---|---:|---:|
| Baseline telemetry tối thiểu | 0,5 MB/s | 43,2 GB |
| Instrumentation đầy đủ | 2 MB/s | 172,8 GB |
| Instrumentation + lọc payload | 1,2 MB/s | 103,68 GB |

Các số liệu chỉ để minh họa cách quy đổi. Payload thực tế phụ thuộc workload, sampling, attributes, log volume và compression.

## 18. Công thức tính overhead

Với chỉ số mà giá trị lớn hơn thường là xấu hơn, chẳng hạn latency, CPU/request hoặc memory:

~~~text
Overhead (%) =
    (value_on - value_off) / value_off x 100
~~~

Với throughput, giảm throughput là tác động bất lợi:

~~~text
Throughput degradation (%) =
    (throughput_off - throughput_on) / throughput_off x 100
~~~

Ví dụ latency p95:

| Trạng thái | p95 latency |
|---|---:|
| OFF | 80 ms |
| ON | 84 ms |

Latency overhead là 5%.

Ví dụ throughput:

| Trạng thái | Request/second |
|---|---:|
| OFF | 2.000 |
| ON | 1.940 |

Throughput degradation là 3%.

Nếu baseline bằng 0 hoặc rất nhỏ, phần trăm có thể vô nghĩa. Khi đó báo cáo chênh lệch tuyệt đối và giải thích đơn vị.

## 19. Dùng thống kê thay vì một lần chạy

Một lần chạy có thể bị ảnh hưởng bởi GC, noisy neighbor, cache, autoscaling hoặc backend maintenance. Nên lặp lại các lượt A/B và báo cáo:

- Median của các lần chạy.
- Range hoặc percentile giữa các lần chạy.
- Độ lệch chuẩn hoặc confidence interval nếu phương pháp thống kê phù hợp.
- Số lần lặp và thời lượng mỗi lượt.
- Các run bị loại và lý do loại.

Đối với request latency, giữ histogram hoặc raw distribution nếu có thể. Không lấy trung bình của các p99 từ nhiều run rồi xem đó là p99 tổng hợp; cần dùng dữ liệu phân phối phù hợp.

Nếu chênh lệch nhỏ hơn nhiễu giữa các lần chạy, kết luận phải ghi là chưa đủ bằng chứng để xác định overhead ổn định.

## 20. Ví dụ bảng kết quả A/B

Bảng dưới đây là số liệu giả định để minh họa cách báo cáo, không phải benchmark của một ứng dụng cụ thể.

| Chỉ số | OFF | ON | Chênh lệch |
|---|---:|---:|---:|
| Throughput | 2.000 req/s | 1.940 req/s | -3,0% |
| p50 latency | 22 ms | 23 ms | +4,5% |
| p95 latency | 80 ms | 84 ms | +5,0% |
| p99 latency | 140 ms | 151 ms | +7,9% |
| CPU/request | 2,0 ms | 2,25 ms | +12,5% |
| Heap sau GC | 420 MB | 448 MB | +6,7% |
| Allocation rate | 180 MB/s | 215 MB/s | +19,4% |
| Outbound telemetry | 0 | 1,4 MB/s | +1,4 MB/s |

Từ bảng giả định này có thể thấy p99 tăng nhiều hơn p50 và allocation rate tăng rõ hơn heap sau GC. Điều đó gợi ý cần xem JFR/GC và tail latency, không chỉ tăng heap limit.

## 21. Tối ưu theo bằng chứng đo được

Sau khi có baseline và số liệu instrumented, tối ưu theo nguồn chi phí:

- Giảm instrumentation không cần thiết hoặc duplicate instrumentation.
- Loại trừ health check và endpoint nhiễu khi phù hợp.
- Giảm span events/attributes không phục vụ chẩn đoán.
- Dùng route template thay URL động.
- Giới hạn cardinality metrics.
- Chọn sampling phù hợp với nhu cầu điều tra.
- Dùng batch exporter để giảm số lần gửi.
- Điều chỉnh queue và timeout theo throughput thực tế.
- Redact hoặc lọc payload log không cần thiết.
- Tách pipeline theo signal nếu backend có retention/cost khác nhau.

Mỗi thay đổi cần đo lại. Không tăng sampling, batch size hoặc queue chỉ để giảm một chỉ số mà chưa kiểm tra tác động đến trace completeness, latency, memory và data loss.

## 22. Các lỗi làm phép đo mất giá trị

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ chạy một lần | Nhiễu môi trường có thể lấn át overhead | Lặp lại và luân phiên A/B |
| Không warm-up JVM | JIT và class loading làm kết quả không ổn định | Warm-up trước khi ghi số liệu |
| A và B dùng build khác nhau | Không cô lập biến instrumentation | Dùng cùng artifact và cấu hình ngoài |
| Load generator chạy cùng node | CPU/network contention làm sai số liệu | Tách load generator |
| Chỉ đo CPU | Bỏ sót latency, memory, GC và network | Đo nhiều nhóm chỉ số |
| So OFF với ON có sampling thấp | Không đại diện cấu hình telemetry đầy đủ | Báo rõ sampling và đo nhiều tỷ lệ |
| Collector/backend dùng chung với traffic khác | Không tách được chi phí thử nghiệm | Dùng môi trường cô lập hoặc đánh dấu traffic |
| Chỉ đo application | Bỏ sót chi phí Collector/backend | Đo toàn pipeline |
| Bật profiler nặng trong một nhánh | Profiler tạo overhead không cân xứng | Dùng cùng profiler hoặc đo riêng |
| Dùng average latency | Che khuất tail latency | So p50/p95/p99 và histogram |

## 23. Quy trình benchmark đề xuất

1. Xác định endpoint, request mix, concurrency và throughput mục tiêu.
2. Ghi lại application build, JVM flags, container limits và topology.
3. Chọn baseline OFF và cấu hình ON giống production.
4. Chuẩn bị load generator độc lập và dữ liệu cố định.
5. Warm-up từng cấu hình đến khi steady-state.
6. Chạy A/B nhiều lần theo thứ tự luân phiên.
7. Ghi latency histogram, throughput và error rate.
8. Ghi CPU/request, memory, allocation và GC.
9. Ghi network bytes, telemetry volume và queue/drop.
10. Đo Collector resource và backend ingest riêng.
11. Tính overhead và throughput degradation.
12. Lặp lại với sampling/batching/instrumentation groups khác nhau.
13. Ghi nhận trade-off và chọn cấu hình đáp ứng SLO cùng ngân sách.

Không thay đổi nhiều tham số trong cùng một lần chạy. Khi cần tối ưu, thay một nhóm biến có chủ đích để xác định tác động.

## 24. Mẫu báo cáo benchmark

Một báo cáo có thể dùng cấu trúc:

| Trường | Nội dung cần ghi |
|---|---|
| Service/build | Tên service và commit/build |
| Runtime | JDK, JVM flags, heap, GC |
| Instrumentation | Java Agent/SDK version và nhóm instrumentation bật |
| Export | Protocol, endpoint, batch, timeout |
| Sampling | Head/tail policy và tỷ lệ |
| Workload | Request mix, concurrency, duration |
| Environment | CPU/memory limit, replica, database/backend |
| Latency | p50/p95/p99 và error rate |
| Throughput | Request/s |
| JVM cost | CPU/request, heap, allocation, GC |
| Collector cost | CPU, memory, queue, export failures |
| Backend cost | Bytes/day, series, retention |
| Conclusion | Overhead, SLO impact và quyết định |

Lưu cấu hình, lệnh chạy và dữ liệu kết quả để có thể tái lập benchmark sau khi nâng Java Agent, SDK hoặc Collector.

## 25. Checklist trước khi chấp nhận instrumentation

- [ ] Baseline OFF và ON dùng cùng application artifact.
- [ ] JVM, container resources và workload được giữ ổn định.
- [ ] Load generator không cạnh tranh tài nguyên với service.
- [ ] Có warm-up và nhiều lần lặp.
- [ ] Đã đo p50, p95, p99, throughput và error rate.
- [ ] Đã đo CPU/request, heap, allocation và GC.
- [ ] Đã đo thread, network và telemetry payload.
- [ ] Đã tách traces, metrics và logs để tìm nguồn overhead.
- [ ] Sampling và batching giống production hoặc được ghi rõ.
- [ ] Đã đo Collector và backend cost.
- [ ] Cardinality và retention được đánh giá.
- [ ] Có công thức và số liệu tính overhead.
- [ ] Chênh lệch được so với SLO và ngân sách.
- [ ] Kết quả có thể tái lập và có đủ số lần chạy.
- [ ] Đã ghi rõ giới hạn và nhiễu của phép đo.

## 26. Kết luận

Đo so sánh khi instrumentation bật hoặc tắt cần một baseline công bằng, workload đại diện và môi trường ổn định. Chỉ số cần xem gồm latency distribution, throughput, CPU/request, memory, allocation, GC, network và telemetry volume. Chi phí phải được tách thành overhead trong JVM, xử lý/export tại Collector và ingest/retention ở backend.

Instrumentation không có một mức overhead cố định cho mọi ứng dụng. Số lượng span, attributes, log volume, sampling, batching, cardinality, exporter và topology đều ảnh hưởng kết quả. Hãy benchmark theo nhiều mức tải, lặp lại A/B, đo cả p99 và resource cost, rồi điều chỉnh instrumentation dựa trên bằng chứng. Cấu hình được chấp nhận khi dữ liệu telemetry đủ hữu ích để chẩn đoán mà vẫn đáp ứng SLO và ngân sách vận hành.
