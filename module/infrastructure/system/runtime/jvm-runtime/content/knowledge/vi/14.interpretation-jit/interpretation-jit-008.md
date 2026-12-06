# Ảnh hưởng của warm-up đến độ trễ và thông lượng

Một ứng dụng Java có thể phản hồi chậm trong những request đầu tiên rồi nhanh hơn khi tiếp tục chạy. Hiện tượng này thường được gọi là **warm-up**. JVM cần thời gian nạp và khởi tạo lớp, thực thi bytecode, thu thập profiling và biên dịch các đường code nóng thành mã máy. Ứng dụng cũng có thể cần khởi tạo connection pool, cache, serializer, truy vấn hoặc dữ liệu cấu hình.

Warm-up ảnh hưởng trực tiếp đến hai chỉ số hiệu năng thường được theo dõi:

- **Độ trễ (latency):** thời gian một thao tác hoặc request hoàn tất.
- **Thông lượng (throughput):** số thao tác hoàn tất trong một đơn vị thời gian.

Ở giai đoạn đầu, latency có thể cao và throughput thấp vì interpreter, class loading, JIT compilation và khởi tạo tài nguyên cùng diễn ra. Sau khi các đường code và tài nguyên thường dùng đã sẵn sàng, hiệu năng có thể ổn định hơn. Tuy nhiên, warm-up không phải một quá trình luôn cải thiện đơn điệu: JIT có thể deoptimize khi profile thay đổi, GC có thể gây pause, cache có thể bị thay thế và workload thực tế có thể khác workload warm-up.

Bài học này giải thích warm-up ở cả JVM và tầng ứng dụng, cách nó làm thay đổi latency/throughput, cách đo đúng cold start và steady state, và cách chuẩn bị ứng dụng Java để nhận traffic mà không tạo ra đợt tăng latency khó dự đoán.

## 1. Cold start, warm-up và steady state

Ba trạng thái thường được dùng khi phân tích hiệu năng:

- **Cold start:** tiến trình vừa khởi động hoặc chưa thực hiện đường nghiệp vụ cần đo. Nhiều lớp, cache và tài nguyên có thể chưa được chuẩn bị.
- **Warm-up:** khoảng thời gian ứng dụng thực thi workload đại diện để runtime thu thập profile, JIT biên dịch code và các thành phần ứng dụng chuẩn bị trạng thái cần thiết.
- **Steady state:** giai đoạn các chỉ số quan trọng tương đối ổn định trong một workload và môi trường xác định.

~~~mermaid
flowchart LR
    A["Cold start"] --> B["Warm-up"]
    B --> C["Steady state"]
    A1["Class loading<br/>Initialization<br/>Interpreter"] -.-> A
    B1["Profiling<br/>C1/C2 compilation<br/>Cache/pool fill"] -.-> B
    C1["Mã máy ổn định hơn<br/>Tài nguyên đã sẵn sàng<br/>Workload đều"] -.-> C
~~~

Steady state không có nghĩa mọi phương thức đều đã được biên dịch hoặc mọi cache đã chứa tất cả dữ liệu. Nó chỉ có nghĩa các metric được quan sát đã đạt trạng thái đủ ổn định cho mục tiêu đo. Một ứng dụng có nhiều đường code hiếm có thể chỉ warm-up một phần.

### 1.1. Warm-up của JVM và warm-up của ứng dụng

Hai hoạt động thường xảy ra đồng thời nhưng có mục tiêu khác nhau:

| Loại | Ví dụ | Tác động thường thấy |
|---|---|---|
| JVM warm-up | Interpreter thực thi, invocation/backedge counters tăng, C1/C2 compilation, profiling | Giảm chi phí thực thi của các đường code nóng sau khi có compiled code |
| Class/runtime warm-up | Load class, verify, link, initialize, tạo proxy hoặc reflection metadata | Giảm công việc lần đầu khi một kiểu hoặc framework được dùng |
| Application warm-up | Tạo connection pool, nạp cache, chuẩn bị serializer, compile query | Giảm latency do khởi tạo tài nguyên hoặc tải dữ liệu lần đầu |
| Platform warm-up | OS page cache, CPU cache, DNS cache, TLS session hoặc network path | Có thể giảm chi phí I/O và kết nối ở các lần sau |

Không nên quy mọi cải thiện sau vài request cho JIT. Một request thứ hai nhanh hơn có thể do connection đã được tái sử dụng hoặc dữ liệu đã vào cache, ngay cả khi method chưa được biên dịch bằng C2.

## 2. Vì sao những request đầu tiên thường chậm?

Một request đầu tiên có thể kích hoạt nhiều công việc:

1. JVM nạp lớp của controller, service, DTO, serializer hoặc driver.
2. JVM verify và link class, resolve các symbolic reference cần dùng.
3. Lớp được initialize; static initializer có thể tạo registry hoặc đọc cấu hình.
4. Interpreter thực thi bytecode khi các method chưa đủ hot.
5. Runtime thu thập profiling về call site, nhánh và kiểu receiver.
6. Compiler thread biên dịch các method nóng thành mã máy.
7. Ứng dụng tạo kết nối DB, TLS session, HTTP client connection hoặc thread.
8. Cache ứng dụng nạp dữ liệu lần đầu.

Ví dụ:

~~~java
public Report generate(Request request) {
    Template template = templateCache.get(request.templateId());
    return renderer.render(template, request.data());
}
~~~

Lần đầu chạy, ứng dụng có thể phải load class của renderer, tạo template parser, nạp template, khởi tạo cache và mở kết nối đến nguồn dữ liệu. Những lần sau có thể tái sử dụng template và connection, trong khi JIT cũng có thêm profile để tối ưu các method thường chạy.

### 2.1. Chi phí khởi tạo không chỉ nằm trong method nghiệp vụ

Một endpoint đơn giản có thể gọi sâu vào framework:

~~~text
HTTP request
  -> framework dispatch
  -> dependency injection proxy
  -> authentication
  -> JSON deserialization
  -> service method
  -> ORM query
  -> JDBC driver
  -> connection pool
~~~

Đường đi này có thể làm nhiều class và method trở nên hot cùng lúc. Vì vậy, latency của request đầu tiên không phản ánh riêng hiệu năng của method service.

## 3. JIT warm-up thay đổi chi phí thực thi như thế nào?

HotSpot thường bắt đầu bằng interpreter và có thể chuyển method qua các tier biên dịch. Khi runtime thu thập đủ dữ liệu, C1 hoặc C2 tạo mã máy cho những đường code được đánh giá là nóng.

Warm-up có thể giúp:

- Giảm chi phí diễn giải bytecode trên đường code đã được biên dịch.
- Inline các lời gọi nhỏ, giảm overhead call và mở cơ hội tối ưu liên phương thức.
- Tối ưu nhánh dựa trên profiling thực tế.
- Loại bỏ một số phép tính hoặc kiểm tra dư thừa.
- Tối ưu cách dùng register và truy cập dữ liệu.

Ví dụ:

~~~java
static int normalize(int value) {
    return value < 0 ? 0 : value;
}

static long sum(int[] values) {
    long result = 0;
    for (int value : values) {
        result += normalize(value);
    }
    return result;
}
~~~

Nếu `sum` và `normalize` được gọi thường xuyên, JIT có thể biên dịch chúng và inline `normalize` vào loop. Khi đó, đường code nóng có thể chạy với ít overhead hơn so với interpreter.

JIT không nhất thiết biên dịch toàn bộ ứng dụng. Các method hiếm khi được gọi có thể vẫn được interpreter thực thi. Vì thế, warm-up chỉ cải thiện những đường code đã được thực thi đủ và có profile phù hợp.

### 3.1. Compilation cũng tiêu thụ tài nguyên

Warm-up không miễn phí. Trong khi compiler thread phân tích và biên dịch:

- CPU được dùng cho compilation.
- Compiler queue có thể tích lũy yêu cầu.
- Code cache được dùng để lưu mã máy.
- Profiling và class loading có thể tạo thêm công việc runtime.
- Nếu warm-up đồng thời với traffic thật, request và compiler có thể cạnh tranh CPU.

Do đó, một số hệ thống có thể thấy latency tăng hoặc throughput giảm trong giai đoạn warm-up, trước khi đạt hiệu năng tốt hơn. Mức độ ảnh hưởng phụ thuộc số method cần biên dịch, CPU còn trống, cấu hình tiered compilation và tải ứng dụng.

## 4. Warm-up và độ trễ (latency)

Latency là thời gian từ lúc một thao tác bắt đầu đến khi hoàn tất. Với HTTP, có thể đo từ lúc server nhận request đến lúc gửi response; với hệ thống đầu cuối, cần xác định rõ điểm bắt đầu và kết thúc.

Trong warm-up, latency có thể cao do:

- Class loading hoặc initialization diễn ra ngay trên đường request.
- Method còn chạy bằng interpreter hoặc tier thấp.
- JIT compilation cạnh tranh CPU với request.
- Connection pool chưa có connection sẵn.
- DNS, TLS handshake hoặc kết nối DB xảy ra lần đầu.
- Cache miss khiến ứng dụng truy vấn nguồn dữ liệu chậm.
- Heap mở rộng hoặc GC xử lý allocation tăng trong workload đầu.

### 4.1. Không chỉ nhìn latency trung bình

Latency thường được xem qua phân phối và percentile:

| Metric | Ý nghĩa |
|---|---|
| p50 | 50% request hoàn tất không lâu hơn giá trị này; thể hiện mức điển hình |
| p90 | 90% request hoàn tất không lâu hơn giá trị này |
| p95 | 95% request hoàn tất không lâu hơn giá trị này |
| p99 | 99% request hoàn tất không lâu hơn giá trị này; nhạy với tail latency |
| max | Request chậm nhất trong tập đo; rất nhạy với outlier và số lượng mẫu |
| mean | Trung bình số học; có thể bị một số request rất chậm kéo lên |

Ví dụ giả định:

| Giai đoạn | p50 | p95 | p99 |
|---|---:|---:|---:|
| Cold start | 180 ms | 650 ms | 1.2 s |
| Sau warm-up | 35 ms | 80 ms | 150 ms |

Các con số chỉ minh họa. Khi đọc số liệu thực tế, cần giữ cùng workload, số lượng mẫu, timeout, phần cứng và điều kiện đo. p99 từ 100 request không ổn định như p99 từ hàng trăm nghìn request.

### 4.2. Tail latency có thể còn cao sau warm-up

Warm-up không loại bỏ mọi nguyên nhân gây tail latency. Sau khi JIT đã ổn định, p99 vẫn có thể tăng do:

- Stop-the-world GC hoặc công việc GC gây cạnh tranh CPU.
- Lock contention và thread scheduling.
- I/O chậm, DB query hoặc downstream service.
- Cache eviction và cache miss.
- Safepoint hoặc hoạt động runtime khác.
- CPU throttling hoặc noisy neighbor trong môi trường chia sẻ.

Vì vậy, nếu p50 giảm nhưng p99 vẫn cao, cần phân tích từng nhóm request chậm thay vì tiếp tục tăng thời gian warm-up một cách mù quáng.

## 5. Warm-up và thông lượng (throughput)

Throughput đo số lượng thao tác hoàn tất trong một đơn vị thời gian, ví dụ request/second hoặc operation/second.

Ở giai đoạn đầu, throughput có thể thấp vì mỗi request tốn nhiều công việc khởi tạo và code chưa được tối ưu. Khi JIT biên dịch các đường code nóng, cache được nạp và pool có connection sẵn, cùng một lượng CPU có thể xử lý nhiều request hơn.

Ví dụ giả định:

| Giai đoạn | Throughput | CPU utilization |
|---|---:|---:|
| Cold start | 450 req/s | 65% |
| Warm-up | 700 req/s | 88% |
| Steady state | 1.200 req/s | 82% |

Số liệu chỉ minh họa cho một workload. Throughput không nhất thiết tăng mãi: khi đạt giới hạn CPU, DB, network hoặc lock, throughput có thể bão hòa dù warm-up đã hoàn tất.

### 5.1. Throughput và latency có quan hệ nhưng không thay thế nhau

Một hệ thống có thể tăng throughput bằng cách xử lý nhiều request đồng thời, nhưng điều đó không bảo đảm latency của từng request giảm. Khi concurrency tăng:

- CPU có thể được sử dụng hiệu quả hơn cho đến một điểm.
- Queue chờ có thể dài hơn.
- Thread contention và context switching có thể tăng.
- Downstream service có thể bị quá tải.

Để đánh giá đúng, cần đo cả throughput và latency percentiles ở cùng mức tải.

~~~mermaid
flowchart TD
    A["Tăng concurrency"] --> B["Tăng số request đang chạy"]
    B --> C{"Còn tài nguyên?"}
    C -- "Còn" --> D["Throughput có thể tăng"]
    C -- "Cạn / bão hòa" --> E["Queue và contention tăng"]
    D --> F["Theo dõi latency cùng throughput"]
    E --> F
~~~

### 5.2. Đo tại nhiều mức tải

Một phép đo chỉ ở tải thấp có thể không phát hiện bottleneck. Nên thử một số mức concurrency đại diện, từ tải nhẹ đến gần mức mục tiêu. Quan sát:

- Throughput có còn tăng khi concurrency tăng không?
- p95/p99 có tăng nhanh sau một điểm không?
- CPU có bão hòa không?
- GC time, allocation rate và thread count thay đổi thế nào?
- DB pool hoặc downstream có queue chờ không?

Nếu throughput đã bão hòa nhưng latency tiếp tục tăng, hệ thống có thể đang nhận nhiều request hơn khả năng xử lý. Warm-up không thể giải quyết một bottleneck năng lực như vậy.

## 6. Warm-up không phải lúc nào cũng làm metric tốt lên

Hiệu năng có thể dao động trong quá trình warm-up vì runtime thích nghi với workload:

- JIT biên dịch method mới khi traffic chuyển sang đường code khác.
- Profiling ban đầu không đại diện cho workload về sau.
- Một giả định speculative bị phá vỡ và gây deoptimization.
- Code cache hoặc compiler queue tạo áp lực.
- Heap tăng, allocation rate cao hoặc GC chạy.
- Cache ứng dụng bị nạp rồi eviction khi dữ liệu vượt capacity.
- Connection pool khởi tạo nhiều connection cùng lúc và gây tải DB.
- CPU frequency thay đổi theo nhiệt độ và power policy.

Một ứng dụng có thể đạt hiệu năng tốt cho loại request A sau warm-up, nhưng chậm lại khi workload chuyển sang loại request B chưa từng được thực thi. Warm-up cần đại diện cho workload thực tế, không chỉ lặp lại một endpoint đơn giản.

### 6.1. Profile có thể thay đổi

Giả sử một call site ban đầu chỉ nhận `FastParser`, JIT có thể tối ưu dựa trên profile đó. Sau khi plugin mới được bật, call site bắt đầu nhận thêm `StrictParser`. Runtime có thể cần guard, deoptimization hoặc biên dịch lại.

Vì vậy, warm-up không tạo ra một mã máy “tối ưu cho mọi tình huống”. Nó tạo ra profile và compiled code phù hợp với những gì runtime quan sát được.

## 7. Phân biệt startup time với thời gian warm-up

Hai chỉ số này thường bị gộp nhầm:

- **Startup time:** thời gian từ lúc bắt đầu tiến trình đến khi ứng dụng sẵn sàng theo tiêu chí đã định.
- **Time to steady state:** thời gian từ lúc bắt đầu đến khi hiệu năng đạt trạng thái ổn định theo metric và workload đã chọn.

Ví dụ, ứng dụng có thể mở cổng HTTP sau 3 giây nhưng cần thêm 30 giây để JIT và cache đạt trạng thái ổn định. Ngược lại, một ứng dụng nhỏ có thể đạt steady state gần như ngay sau startup.

Health check chỉ trả lời ứng dụng có sẵn sàng phục vụ theo hợp đồng hay không. Nếu hệ thống cần warm-up trước khi nhận traffic, cần định nghĩa readiness rõ ràng và không đánh đồng “process đang sống” với “đã warm-up đủ”.

### 7.1. Readiness và liveness

- **Liveness:** tiến trình còn hoạt động, không bị treo hoặc ở trạng thái cần restart.
- **Readiness:** instance có thể nhận traffic theo yêu cầu vận hành.
- **Warm-up completion:** một tiêu chí nội bộ có thể được dùng để quyết định readiness, ví dụ cache quan trọng đã nạp và các đường code đại diện đã chạy.

Không nên làm liveness thất bại chỉ vì warm-up đang diễn ra; điều đó có thể khiến orchestrator liên tục restart instance và không bao giờ cho nó đủ thời gian chuẩn bị. Readiness có thể giữ false trong thời gian chuẩn bị nếu kiến trúc triển khai yêu cầu.

## 8. Thiết kế warm-up workload

Một warm-up workload tốt cần đại diện cho các đường code và tài nguyên thường gặp trong production.

Các bước thiết kế:

1. Chọn những use case chiếm tỷ trọng lớn trong traffic.
2. Bao gồm các kiểu dữ liệu, nhánh và kích thước payload phổ biến.
3. Bao gồm các đường code hiếm nhưng có tác động lớn đến latency nếu xuất hiện ngay sau khi nhận traffic.
4. Chuẩn bị cache, serializer, ORM metadata hoặc connection pool theo nhu cầu.
5. Giữ tải warm-up trong giới hạn không làm quá tải DB hoặc downstream.
6. Đo latency và throughput trong quá trình warm-up để xác định thời điểm ổn định.

Ví dụ workload cho một dịch vụ thanh toán có thể gồm:

| Use case | Thành phần cần làm nóng |
|---|---|
| Đọc trạng thái giao dịch | Controller, DTO, JSON serializer, cache |
| Tạo giao dịch | Validation, service, ORM, DB connection |
| Kiểm tra hạn mức | Rule engine, cấu hình, cache hạn mức |
| Xác minh chữ ký | Crypto provider, key metadata, native/JCA path |
| Xuất báo cáo | Template engine, query path, renderer |

Không cần chạy toàn bộ tổ hợp input có thể có. Hãy chọn tập đại diện theo tần suất và mức độ quan trọng, đồng thời bảo đảm dữ liệu warm-up an toàn và có thể lặp lại.

## 9. Chiến lược warm-up khi triển khai production

Một số chiến lược thường dùng:

### 9.1. Warm-up trước khi nhận traffic

Instance mới khởi động, chạy một tập request nội bộ hoặc tác vụ chuẩn bị, sau đó mới chuyển readiness sang true.

Ưu điểm:

- Giảm khả năng người dùng đầu tiên phải chịu chi phí cold path.
- Dễ đo thời gian warm-up trước khi instance nhận traffic.

Rủi ro:

- Warm-up có thể tạo tải lên DB hoặc dịch vụ downstream.
- Request chuẩn bị có thể gây side effect nếu không dùng dữ liệu an toàn.
- Một số JIT profile chỉ phản ánh warm-up workload, không phản ánh traffic thực.

### 9.2. Warm-up bằng traffic shadow

Một bản sao traffic hoặc workload đã ghi nhận được phát vào instance mới nhưng response không gửi đến người dùng. Cách này giúp mô phỏng workload thực tế.

Cần loại bỏ hoặc giả lập an toàn các thao tác ghi, thanh toán, gửi email, phát event và side effect khác. Không phát lại request production tùy tiện vào môi trường có dữ liệu thật.

### 9.3. Warm-up sau khi nhận một phần traffic

Instance mới nhận một phần nhỏ traffic trong canary hoặc rollout có kiểm soát. Tỷ lệ traffic tăng khi latency, error rate và tài nguyên nằm trong giới hạn.

Ưu điểm là profile phản ánh traffic thật. Nhược điểm là một số người dùng đầu tiên vẫn có thể gặp latency cao, nên cần giới hạn tỷ lệ và có cơ chế rollback.

### 9.4. Chia sẻ cache hoặc chuẩn bị dữ liệu ngoài tiến trình

Một số dữ liệu có thể được nạp trước vào cache dùng chung hoặc tạo artifact chuẩn bị sẵn. Cách này giảm công việc khởi tạo nhưng cần kiểm soát version, invalidation và dữ liệu nhạy cảm.

Không phải trạng thái runtime nào cũng có thể chia sẻ giữa process. JIT profile, object heap và connection thường gắn với vòng đời instance.

## 10. Warm-up và triển khai nhiều instance

Trong hệ thống autoscaling hoặc rolling deployment, nhiều instance có thể khởi động cùng lúc. Nếu tất cả cùng warm-up bằng cách nạp cache hoặc mở connection, downstream có thể bị spike.

Một số biện pháp:

- Giới hạn số instance warm-up đồng thời.
- Giãn thời điểm nạp cache.
- Dùng jitter để tránh tất cả instance gọi downstream cùng lúc.
- Giới hạn concurrency của warm-up task.
- Tái sử dụng dữ liệu đã được chuẩn bị nếu có thể.
- Theo dõi connection pool và DB saturation trong rollout.
- Chỉ tăng traffic khi instance vượt readiness gate.

~~~mermaid
flowchart TD
    A["Deploy instance mới"] --> B["Start process"]
    B --> C["Warm-up workload giới hạn"]
    C --> D{"Latency/error/resource đạt tiêu chí?"}
    D -- "Chưa" --> E["Tiếp tục warm-up hoặc điều tra"]
    E --> D
    D -- "Đạt" --> F["Readiness = true"]
    F --> G["Tăng traffic theo rollout"]
    G --> H{"Metric xấu đi?"}
    H -- "Có" --> I["Giảm traffic / rollback"]
    H -- "Không" --> J["Tiếp tục rollout"]
~~~

Các tiêu chí trong sơ đồ cần được định nghĩa theo service. Không nên dùng một khoảng thời gian cố định làm readiness gate nếu thời gian warm-up thay đổi đáng kể theo tải, cấu hình hoặc kích thước cache.

## 11. Warm-up có thể tương tác với GC và heap

Warm-up thường tạo nhiều object:

- Class metadata và framework metadata được nạp.
- Cache và collection được điền dữ liệu.
- Serializer hoặc proxy có thể tạo object hỗ trợ.
- Connection pool và client tạo object quản lý kết nối.
- JIT và runtime tạo metadata hoặc cấu trúc native phục vụ compilation.

Allocation rate cao trong giai đoạn này có thể kích hoạt GC. Nếu heap ban đầu nhỏ, JVM có thể phải mở rộng heap hoặc thực hiện GC sớm. Một số ứng dụng sau warm-up giữ lại nhiều cache nên live set tăng so với cold start.

Khi đánh giá warm-up, theo dõi:

- Heap used và committed.
- Allocation rate.
- GC count, pause duration và GC time.
- Live set sau các chu kỳ GC.
- Metaspace và code cache.
- Native memory nếu ứng dụng dùng direct buffer hoặc JNI.

Đừng coi việc heap used tăng trong warm-up tự động là leak. Cache có thể đang được nạp đúng chủ đích. Hãy kiểm tra xu hướng sau khi workload ổn định và xem retained object graph nếu nghi ngờ dữ liệu bị giữ không giới hạn.

## 12. Thiết kế benchmark để đo warm-up đúng

Một benchmark cần phân biệt rõ:

- Thời gian cold start.
- Đường cong warm-up.
- Hiệu năng steady state.
- Chi phí compilation và GC trong thời gian đo.

Nếu chỉ chạy một lần và lấy trung bình, kết quả có thể trộn tất cả các giai đoạn. Một phép đo có thể không đại diện cho cold start hoặc steady state.

### 12.1. Dùng JMH cho microbenchmark

JMH hỗ trợ warm-up iteration, measurement iteration và fork process. Ví dụ:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {
    private String input;

    @Setup(Level.Trial)
    public void setup() {
        input = "{\"id\":42,\"status\":\"ready\"}";
    }

    @Benchmark
    public Object parse() {
        return Parser.parse(input);
    }
}
~~~

Trong ví dụ:

- `@Warmup` định nghĩa các iteration warm-up trước measurement.
- `@Measurement` định nghĩa số iteration dùng để ghi kết quả.
- `@Fork(3)` chạy các JVM fork riêng để giảm ảnh hưởng trạng thái từ lần chạy trước.
- `@Setup(Level.Trial)` chuẩn bị input ngoài phần benchmark được đo.

Số iteration và thời lượng chỉ là ví dụ. Cần điều chỉnh theo thời gian warm-up thực tế và độ ổn định của benchmark. Nếu benchmark tạo side effect hoặc kết quả có thể bị tối ưu bỏ, hãy dùng `Blackhole` hoặc trả kết quả phù hợp để bảo đảm phép tính được quan sát.

JMH phù hợp cho microbenchmark một method hoặc một đoạn code. Nó không tự mô phỏng đầy đủ startup của ứng dụng web, DB, network, autoscaling hoặc tail latency ở production.

### 12.2. Đo startup và warm-up của cả ứng dụng

Với service hoàn chỉnh:

1. Tạo process mới cho mỗi lần đo cold start.
2. Ghi thời điểm process bắt đầu, port mở và readiness thành true.
3. Phát workload warm-up có kiểm soát.
4. Ghi latency distribution và throughput theo từng cửa sổ thời gian.
5. Ghi JFR, GC log và compilation log trong cùng khoảng thời gian.
6. Xác định tiêu chí steady state trước khi chạy thử.
7. Lặp lại nhiều lần để đo biến thiên giữa các process.

Không nên dùng một process đã chạy lâu để đo cold start. Cũng không nên dùng một lần chạy warm-up duy nhất để kết luận mọi deployment đều có cùng thời gian chuẩn bị.

## 13. Chọn tiêu chí steady state

Steady state nên được xác định bằng metric thay vì cảm giác “đã chạy đủ lâu”.

Ví dụ tiêu chí cho một workload cố định:

- Throughput trung bình trong các cửa sổ liên tiếp không còn thay đổi vượt ngưỡng đã chọn.
- p50 và p95 ổn định trong một khoảng thời gian.
- Error rate nằm trong giới hạn.
- CPU, allocation rate và GC time không có xu hướng tăng bất thường.
- Compiler activity giảm về mức thấp hơn sau giai đoạn biên dịch chính.

Một tiêu chí minh họa:

~~~text
Steady state khi:
  throughput của 5 cửa sổ liên tiếp sai khác < 5%
  p95 của 5 cửa sổ liên tiếp sai khác < 10%
  error rate nằm dưới ngưỡng dịch vụ
  không có xu hướng tăng liên tục ở heap/queue
~~~

Các ngưỡng trên chỉ là ví dụ để thiết kế phép đo, không phải chuẩn áp dụng cho mọi hệ thống. Cửa sổ cần đủ dài và đủ request để percentile có ý nghĩa.

### 13.1. Tránh coordinated omission

Một load generator kiểu closed-loop chỉ gửi request mới sau khi request trước hoàn tất. Khi server bị chậm, chính load generator cũng giảm tốc độ gửi; histogram có thể bỏ sót một phần thời gian mà request đáng lẽ đã được gửi nhưng phải chờ.

Đây là hiện tượng **coordinated omission**. Với phép đo latency ở tải cao, hãy chọn công cụ và mô hình phát tải phù hợp, có thể dùng lịch gửi request theo thời gian (open-loop) hoặc hiệu chỉnh histogram theo khả năng của công cụ. Ghi rõ mô hình load generation trong báo cáo.

## 14. Đọc dữ liệu runtime trong lúc warm-up

Nên kết hợp nhiều nguồn:

| Nguồn | Câu hỏi có thể trả lời |
|---|---|
| Latency histogram | Request đầu có chậm hơn không? p95/p99 ổn định khi nào? |
| Throughput theo thời gian | Năng lực xử lý tăng, bão hòa hay giảm? |
| JIT compilation log | Method nào được biên dịch và ở tier nào? |
| JFR | Compilation, CPU, allocation, GC và thread activity diễn ra khi nào? |
| GC log | Warm-up có tạo GC pause hoặc allocation spike không? |
| Thread dump | Có thread chờ lock, pool hoặc I/O trong giai đoạn chuẩn bị không? |
| jcmd VM.flags | Cấu hình JIT và JVM thực tế là gì? |
| Code cache/metaspace stats | Có giới hạn bộ nhớ runtime ảnh hưởng compilation hoặc class loading không? |

### 14.1. Compilation log

Trên HotSpot, có thể dùng:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -jar app.jar
~~~

Log giúp thấy method được biên dịch và tier tương ứng. Ký hiệu OSR có thể xuất hiện cho loop đang chạy. Định dạng và chi tiết phụ thuộc JDK.

### 14.2. JFR

Có thể ghi JFR bằng jcmd:

~~~bash
jcmd <pid> JFR.start name=warmup settings=profile duration=180s filename=warmup.jfr
~~~

Trong Java Mission Control, xem các nhóm event liên quan:

- Execution sample và CPU load.
- Compilation và compiler phase nếu cấu hình hỗ trợ.
- Allocation và GC.
- Thread park, monitor contention và socket/file I/O.

Event có sẵn và mức chi tiết phụ thuộc JDK và recording settings. JFR là bằng chứng để tương quan thời gian, không phải lời giải tự động cho mọi latency spike.

### 14.3. GC log

Trên HotSpot có unified logging:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Đối chiếu thời điểm latency tăng với GC pause, safepoint và allocation rate. Nếu request chậm trùng với GC pause, cần phân tích collector và live set. Nếu latency tăng nhưng không có GC hoặc compilation event đáng kể, kiểm tra downstream, lock và cache.

## 15. Những chiến lược giảm tác động warm-up

Không có một kỹ thuật phù hợp cho mọi ứng dụng. Có thể kết hợp:

### 15.1. Warm-up có kiểm soát

Chạy các đường nghiệp vụ đại diện trước khi instance nhận đầy đủ traffic. Giới hạn concurrency và side effect để tránh tạo tải đột biến.

### 15.2. Giữ instance sống và rollout từ từ

Rolling deployment, canary và gradual traffic shifting cho instance mới có thời gian warm-up. Cần có readiness gate và rollback nếu metric xấu đi.

### 15.3. Class Data Sharing (CDS)

CDS có thể chia sẻ một số dữ liệu class đã chuẩn bị để giảm thời gian nạp lớp và footprint ở một số tình huống. CDS không tương đương với JIT warm-up: nó không bảo đảm các method đã được biên dịch tối ưu cho workload cụ thể.

### 15.4. Ahead-of-Time (AOT) và native image

Các cơ chế AOT hoặc native image có thể giảm một số chi phí startup hoặc thay đổi cách thực thi. Trade-off phụ thuộc công nghệ, profile, khả năng runtime optimization và yêu cầu ứng dụng. Không nên coi AOT là thay thế trực tiếp cho mọi lợi ích của adaptive JIT.

### 15.5. Giảm việc khởi tạo đồng bộ trên request đầu

Nếu có thể, hãy chuẩn bị metadata, serializer hoặc connection pool trong giai đoạn startup riêng. Tuy nhiên, không nên khởi tạo tất cả mọi thứ vô điều kiện; làm vậy có thể kéo dài startup, tăng memory footprint và tạo tải downstream.

## 16. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả |
|---|---|
| Đánh dấu readiness ngay khi port mở dù cache/pool thiết yếu chưa sẵn sàng | Request đầu có thể chịu latency rất cao hoặc lỗi tạm thời |
| Warm-up chỉ một endpoint đơn giản | Profile không đại diện cho các đường nghiệp vụ khác |
| Tất cả instance cùng nạp cache cùng lúc | DB/downstream bị spike |
| Replay request ghi dữ liệu production để warm-up | Tạo giao dịch hoặc side effect ngoài ý muốn |
| Chờ một số giây cố định rồi coi là steady state | Workload và phần cứng khác nhau có thể cần thời gian khác |
| Hạ JIT threshold để chữa mọi cold latency | Tăng compilation overhead và không xử lý class loading, DB hay cache |
| Chỉ đo mean latency | Bỏ qua tail latency và outlier |
| Chạy benchmark trong một JVM dùng lại giữa các lần đo | Profile và compiled code từ lần trước làm sai cold-start measurement |
| Warm-up bằng dữ liệu quá đồng nhất | JIT profile không phản ánh kiểu và nhánh thực tế |
| Bỏ qua GC và downstream trong lúc warm-up | Gán nhầm nguyên nhân latency cho JIT |

## 17. Quy trình thực hành: đo ảnh hưởng warm-up

Một thí nghiệm có thể thực hiện theo các bước:

### Bước 1: Xác định câu hỏi

Ví dụ: “Warm-up giúp p95 của endpoint tính giá ổn định sau bao lâu?” hoặc “Throughput tăng bao nhiêu giữa cold start và steady state ở 100 concurrent clients?”

### Bước 2: Cố định môi trường

Ghi lại:

- JDK vendor/version.
- JVM flags, heap size, GC và tiered compilation.
- CPU, memory, container limits và OS.
- Phiên bản ứng dụng và cấu hình.
- DB/downstream và trạng thái cache.

### Bước 3: Định nghĩa workload

Chọn endpoint, payload, tỷ lệ request, concurrency và thời lượng. Dùng dữ liệu kiểm thử an toàn; tránh side effect thật.

### Bước 4: Đo cold start

Khởi chạy process mới. Ghi startup time, readiness time, latency và throughput từ request đầu tiên.

### Bước 5: Quan sát warm-up

Chạy workload đại diện. Thu thập latency histogram theo cửa sổ, throughput, JFR, compilation log và GC log.

### Bước 6: Xác định steady state

Dùng tiêu chí metric đã định nghĩa trước, không chọn điểm kết thúc sau khi nhìn kết quả theo cách có lợi.

### Bước 7: Lặp lại

Chạy nhiều fork/process mới. Báo cáo median và độ biến thiên giữa các lần chạy; không chỉ chọn lần nhanh nhất.

### Bước 8: Diễn giải nguyên nhân

Tương quan latency/throughput với compilation, GC, class loading, cache fill và downstream. Tách các yếu tố nếu cần bằng thí nghiệm riêng.

## 18. Ví dụ báo cáo kết quả

Một báo cáo ngắn có thể có dạng:

| Giai đoạn | p50 | p95 | Throughput | Ghi chú |
|---|---:|---:|---:|---|
| 0–10 giây | 140 ms | 520 ms | 300 req/s | Class loading, cache miss, interpreter |
| 10–30 giây | 75 ms | 240 ms | 650 req/s | C1 compilation, pool được điền |
| 30–60 giây | 42 ms | 110 ms | 950 req/s | C2 compilation và profile ổn định hơn |
| 60–120 giây | 40 ms | 105 ms | 980 req/s | Metric tương đối ổn định |

Đây là số liệu giả định để minh họa cách trình bày. Một báo cáo thực tế nên thêm p99, error rate, CPU, GC pause, allocation rate, số request mỗi cửa sổ, số lần lặp và cấu hình JVM.

Kết luận nên chỉ ra:

- Thời điểm readiness và thời điểm steady state có khác nhau không.
- Đường code hoặc tài nguyên nào gây chi phí ban đầu.
- JIT compilation có tương quan với cải thiện latency/throughput không.
- Có tail latency spike trong warm-up hay không.
- Chiến lược warm-up có tạo tải bất thường lên downstream không.
- Mức cải thiện có lặp lại giữa các process không.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Warm-up chỉ là JIT compile | Còn class loading, initialization, cache, pool, DNS, TLS và platform cache. |
| Port mở nghĩa là ứng dụng đã warm-up | Port/liveness không chứng minh các đường nghiệp vụ đã sẵn sàng. |
| Chạy một request là đủ warm-up | Một request không đại diện cho mọi method, nhánh, kiểu dữ liệu và cache. |
| Warm-up luôn làm latency giảm đều | Compilation, GC, profile change và downstream có thể tạo dao động. |
| Throughput tăng thì latency chắc chắn giảm | Queue và concurrency có thể làm tail latency tăng dù throughput tăng. |
| p50 tốt nghĩa là mọi request đều nhanh | p95/p99 có thể vẫn cao do GC, lock hoặc I/O. |
| Steady state là mọi method đã được compile | Chỉ là metric mục tiêu ổn định; code hiếm có thể vẫn chưa hot. |
| CDS thay thế JIT warm-up | CDS chủ yếu giảm một số chi phí class loading; không tạo profile JIT cho workload cụ thể. |
| JMH đo được toàn bộ startup của service | JMH chủ yếu dành cho microbenchmark; startup/service load cần phép đo tích hợp. |
| Tăng warm-up duration luôn tốt | Có thể kéo dài rollout, tăng chi phí và tạo tải không cần thiết. |

## Ghi nhớ

Warm-up là giai đoạn JVM và ứng dụng thích nghi với workload. Class loading, initialization, interpreter, profiling, C1/C2 compilation, cache, connection pool và các tài nguyên nền tảng đều có thể ảnh hưởng đến latency và throughput. Khi các đường code thường dùng được biên dịch và tài nguyên đã sẵn sàng, hiệu năng có thể ổn định hơn, nhưng workload thay đổi, deoptimization, GC và contention vẫn có thể làm metric dao động.

Đo warm-up cần tách cold start, warm-up và steady state; theo dõi latency percentiles cùng throughput ở tải đại diện; và tương quan kết quả với JFR, compilation log, GC log và trạng thái ứng dụng. Với production, dùng warm-up workload an toàn, readiness gate, traffic shifting có kiểm soát và giới hạn tải lên downstream. Với microbenchmark, dùng JMH và nhiều fork để tránh trộn trạng thái giữa các lần đo.
