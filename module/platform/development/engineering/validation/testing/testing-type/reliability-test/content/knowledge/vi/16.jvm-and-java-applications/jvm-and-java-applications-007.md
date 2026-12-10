# Warmup và JIT trong giai đoạn khởi động hoặc phục hồi

## Phạm vi bài học

Bài học thuộc module VALIDATION_TESTING_TYPE_RELIABILITY_TEST — kiểm thử độ tin cậy. Nội dung tập trung vào tác động của warmup và Just-In-Time compilation (JIT) đối với ứng dụng Java khi khởi động, mở rộng số instance hoặc phục hồi sau sự cố.

Một ứng dụng Java có thể đã báo sẵn sàng nhưng hiệu năng vẫn chưa đạt trạng thái ổn định. Khi JVM mới khởi động, nhiều lớp còn chưa được nạp, code thường chạy qua interpreter hoặc các mức biên dịch ban đầu, profile thực thi chưa đầy đủ, cache ứng dụng còn lạnh và connection pool có thể chưa được thiết lập. HotSpot có thể biên dịch các phương thức nóng thành mã máy tối ưu hơn trong khi ứng dụng đang phục vụ tải. Quá trình đó cần CPU và có thể tạo ra biến động latency.

Vì vậy, kiểm thử độ tin cậy cần phân biệt thời gian tiến trình bắt đầu, thời gian đạt readiness, thời gian warmup và thời gian đạt hiệu năng ổn định. Khi failover hoặc restart, các instance mới có thể lặp lại giai đoạn khởi động lạnh đúng lúc hệ thống đang cần phục hồi tải. Nếu không đo phần này, báo cáo RTO có thể lạc quan hơn trải nghiệm thực tế.

Sau bài học, người học có thể:

- Giải thích vai trò của interpreter, tiered compilation, JIT profile và deoptimization.
- Phân biệt startup, readiness, warmup và steady state.
- Thiết kế warmup đại diện cho workload thực tế mà không tạo side effect nghiệp vụ.
- Đo compile activity, compilation queue, code cache, CPU, GC và latency.
- Kiểm thử cold start, scale-out, restart và failover dưới tải.
- Đánh giá warmup ảnh hưởng tới SLI/SLO, RTO và khả năng phục hồi.
- Chọn chính sách readiness và rollout dựa trên bằng chứng đo được.

## 1. Vì sao khởi động JVM có thể chậm hoặc biến động?

Khi một tiến trình Java bắt đầu, JVM và ứng dụng cần thực hiện nhiều công việc trước và trong khi nhận tải:

1. Khởi tạo runtime, heap, garbage collector và các thread nội bộ.
2. Nạp, verify, link và khởi tạo các class cần thiết.
3. Khởi tạo framework, dependency injection, cấu hình, serializer và client.
4. Thiết lập connection pool, cache và các kết nối tới dependency.
5. Thực thi bytecode qua interpreter hoặc các mức biên dịch ban đầu.
6. Thu thập profile của phương thức và nhánh được thực thi.
7. Biên dịch các đoạn code nóng thành mã máy tối ưu hơn.
8. Điều chỉnh profile hoặc deoptimize khi giả định tối ưu không còn đúng.

Các bước này không nhất thiết diễn ra tuần tự. Nhiều công việc chạy song song và một số chỉ phát sinh khi request đầu tiên chạm tới code path tương ứng. Do đó, một health check đơn giản có thể thành công trong khi các endpoint quan trọng vẫn chưa được warmup.

Khởi động process nhanh không đồng nghĩa với phục vụ tải tốt ngay lập tức. Ngược lại, một ứng dụng có warmup dài cũng không nhất thiết có startup kém nếu chính sách vận hành chủ động giữ instance ngoài traffic cho tới khi đạt điều kiện readiness đã định.

## 2. Interpreter và JIT compilation

Java bytecode có thể được thực thi bởi interpreter hoặc được biên dịch thành mã máy. Với HotSpot và cấu hình tiered compilation phổ biến, JVM sử dụng nhiều mức thực thi và biên dịch để cân bằng thời gian khởi động với hiệu năng dài hạn.

### 2.1. Interpreter

Interpreter thực thi bytecode mà không cần biên dịch toàn bộ phương thức thành mã máy tối ưu trước. Điều này cho phép ứng dụng bắt đầu chạy sớm và thu thập thông tin về hành vi thực tế.

Trong giai đoạn đầu, một số đường code có thể có latency cao hơn khi so với steady state. Tuy nhiên, interpreter vẫn có vai trò trong quá trình thu thập profile và thực thi các phương thức ít nóng.

### 2.2. Tiered compilation

Tiered compilation kết hợp các mức biên dịch khác nhau. Ở mức khái quát:

- Mức thực thi ban đầu ưu tiên khởi động và thu thập profile.
- C1 có thể biên dịch nhanh hơn với mức tối ưu phù hợp cho giai đoạn đầu.
- Các mức cao hơn có thể sử dụng profile để tối ưu mạnh hơn; C2 thường là compiler tối ưu của HotSpot trong cấu hình tiered phổ biến.

Không nên hiểu rằng mọi phương thức đều phải đi qua cùng một chuỗi mức hoặc cuối cùng đều được biên dịch tối ưu. JVM quyết định dựa trên tần suất thực thi, profile, ngưỡng và tài nguyên. Phương thức ít được gọi có thể tiếp tục được interpreter thực thi hoặc chỉ được biên dịch ở mức thấp.

### 2.3. Profile và tối ưu hóa

JIT có thể sử dụng dữ liệu runtime như:

- Tần suất gọi phương thức.
- Kiểu đối tượng thực tế tại call site.
- Nhánh điều kiện thường được chọn.
- Hành vi của vòng lặp.
- Phân bố kiểu và tính chất của dữ liệu.

Profile giúp compiler tối ưu các đường code phổ biến. Nếu workload warmup chỉ gọi một endpoint hoặc dùng dữ liệu quá đơn giản, profile tạo ra có thể không đại diện cho tải thật.

Ví dụ, một endpoint xử lý phần lớn request với một implementation của interface trong warmup, nhưng production lại có nhiều implementation. Giả định tối ưu về kiểu có thể không còn đúng và JVM có thể deoptimize hoặc biên dịch lại.

### 2.4. On-stack replacement và deoptimization

Một vòng lặp dài có thể được biên dịch trong lúc đang chạy thông qua on-stack replacement (OSR). Vì vậy, một phương thức không nhất thiết phải quay lại từ đầu mới được hưởng lợi từ JIT.

Deoptimization xảy ra khi một giả định tối ưu không còn hợp lệ. JVM có thể chuyển một số frame về dạng thực thi phù hợp hơn, cập nhật profile và biên dịch lại. Sự kiện này không mặc nhiên là lỗi, nhưng nếu xuất hiện thường xuyên trong một workload không ổn định, nó có thể góp phần làm biến động CPU và latency.

## 3. Các loại warmup cần phân biệt

Warmup là thuật ngữ rộng, không chỉ có JIT.

| Loại warmup | Công việc được làm nóng | Ví dụ |
|---|---|---|
| JVM/JIT warmup | Profile và mã máy của các đường code | Gọi lặp lại endpoint đại diện |
| Class warmup | Nạp và khởi tạo class | Khởi tạo serializer hoặc validator |
| Framework warmup | Metadata, dependency injection, reflection | Khởi tạo route và mapper |
| Connection warmup | Kết nối tới dependency | Mở một số connection hợp lệ |
| Cache warmup | Dữ liệu thường truy cập | Nạp danh mục hoặc cấu hình |
| Data-path warmup | Đường xử lý với payload thực tế | Serialize, deserialize và truy vấn mẫu |
| Runtime warmup | Thread, buffer và tài nguyên dùng chung | Khởi tạo executor và buffer pool |

Cần ghi rõ loại warmup trong test plan. Nếu chỉ đo endpoint nhanh hơn sau vài phút, không thể kết luận nguyên nhân là JIT; cache, connection pool hoặc dữ liệu đã được nạp cũng có thể giải thích sự thay đổi.

Có thể thiết kế thí nghiệm đối chứng để tách các yếu tố:

- Chạy với cache lạnh và cache nóng nhưng giữ tải tương tự.
- So sánh đường chạy có warmup nghiệp vụ với đường chạy không warmup.
- Thu thập JIT compilation log hoặc JFR để quan sát compile activity.
- Giữ connection pool được chuẩn bị giống nhau giữa các nhóm.
- Dùng endpoint hoặc workload không phụ thuộc cache để quan sát thay đổi do runtime.

## 4. Startup, readiness, warmup và steady state

Bốn mốc này phải được định nghĩa riêng.

- **Process start:** tiến trình JVM bắt đầu chạy.
- **Readiness:** ứng dụng đáp ứng điều kiện được phép nhận traffic theo chính sách triển khai.
- **Warmup complete:** các hoạt động warmup đã đạt tiêu chí đã định.
- **Steady state:** các chỉ số vận hành ổn định trong một cửa sổ xác nhận.

Một ứng dụng có thể readiness trước khi JIT warmup hoàn tất nếu hệ thống chấp nhận phục vụ với latency ban đầu cao hơn. Một hệ thống khác có thể giữ instance khỏi traffic cho tới khi warmup hoàn thành. Đây là lựa chọn vận hành cần dựa trên SLO và khả năng chịu tải của các instance còn lại.

Không nên dùng một endpoint health duy nhất để đại diện cho tất cả các trạng thái. Liveness chỉ cần cho biết tiến trình còn hoạt động theo tiêu chí thích hợp; readiness cần xác minh các dependency và khả năng phục vụ; warmup status có thể là một điều kiện riêng của controller hoặc deployment policy.

Ví dụ các mốc cần ghi:

| Mốc | Ý nghĩa | Nguồn đo |
|---|---|---|
| T0 | JVM process bắt đầu | Runtime/orchestrator |
| T1 | HTTP server bind port | Application log |
| T2 | Liveness pass | Probe |
| T3 | Readiness pass | Readiness probe |
| T4 | Warmup workload hoàn tất | Warmup controller |
| T5 | Hiệu năng đạt steady-state window | Metrics |
| T6 | Instance nhận đủ traffic mục tiêu | Load balancer/orchestrator |

Các mốc có thể trùng nhau tùy thiết kế. Điều quan trọng là không gộp chúng thành một con số startup duy nhất nếu mục tiêu là hiểu phục hồi dưới tải.

## 5. Thiết kế workload warmup đại diện

Warmup cần thực thi các code path mà ứng dụng thực sự sử dụng. Một bài warmup chỉ gọi root endpoint hoặc health endpoint thường không làm nóng các serializer, query, business rules và dependency client của luồng nghiệp vụ.

Một warmup profile nên xác định:

- Endpoint hoặc operation được phép gọi.
- Tỷ trọng thao tác gần với workload mục tiêu.
- Kích thước và phân bố payload đại diện.
- Kiểu dữ liệu và implementation thường gặp.
- Số request, concurrency và arrival rate.
- Thời gian tối đa và điều kiện hoàn tất.
- Các metric dùng để xác định warmup có hiệu quả.
- Cách tránh side effect và dữ liệu rác.

Ví dụ profile:

| Operation | Tỷ trọng warmup | Mục đích |
|---|---:|---|
| Đọc đơn hàng | 50% | Làm nóng mapping và read path |
| Tính giá | 20% | Làm nóng business logic |
| Kiểm tra tồn kho | 20% | Làm nóng client và serializer |
| Xác thực request | 10% | Làm nóng validation path |

Tỷ trọng chỉ minh họa. Profile cần được tạo từ telemetry hoặc workload model đã được review. Nếu production có nhiều loại payload hoặc tenant, warmup cần đại diện cho các nhóm quan trọng mà không đưa dữ liệu nhạy cảm vào test.

### 5.1. Tránh side effect nghiệp vụ

Warmup không được vô tình tạo đơn hàng thật, trừ tiền, gửi email, phát thông báo hoặc cập nhật dữ liệu không thể hoàn tác. Có thể dùng:

- Dataset riêng trong môi trường thử nghiệm.
- Read-only operation nếu đủ để làm nóng đường code.
- Synthetic request có tenant và resource dành riêng cho warmup.
- Idempotency key ổn định cho thao tác có thể retry.
- Transaction rollback hoặc cleanup đã được xác minh khi phù hợp.

Không dùng một request giả có cùng ID với dữ liệu production nếu có thể gây trùng lặp hoặc ghi đè. Nếu warmup cần thao tác ghi, phải có hợp đồng rõ về dữ liệu, side effect và cleanup.

### 5.2. Cường độ warmup

Tăng concurrency quá nhanh có thể làm instance mới quá tải trước khi nhận traffic bình thường. Warmup nên có ramp-up và giới hạn tài nguyên.

Một chiến lược minh họa:

1. Gọi một số request tuần tự để xác minh code path.
2. Tăng concurrency theo từng bước nhỏ.
3. Giữ tải ở mức vừa phải trong khi quan sát compile activity và latency.
4. Dừng tăng khi warmup đạt mục tiêu hoặc tài nguyên chạm ngưỡng.
5. Chờ cửa sổ xác nhận trước khi cho phép nhận traffic đầy đủ.

Không nên chỉ dùng số request cố định làm điều kiện hoàn tất. Hai lần chạy có thể có compile activity khác nhau do CPU, JDK, code version hoặc profile; cần kết hợp latency, throughput và metric runtime.

## 6. Đo JIT và hoạt động biên dịch

Cần quan sát cả kết quả bên ngoài và hoạt động nội bộ của JVM.

Các tín hiệu hữu ích:

- Số phương thức được compile theo thời gian.
- Số compile task đang chờ và thời gian compile nếu có thể thu thập.
- Số compiler thread và CPU tiêu thụ bởi compiler.
- Compilation level và các phương thức nóng.
- Deoptimization và uncommon trap nếu có công cụ hỗ trợ.
- Code cache đã dùng, phần còn trống và tình trạng full.
- JIT compilation time và các khoảng compile burst.
- Tỷ lệ request chạy qua các giai đoạn warmup và steady state.

JFR (Java Flight Recorder) có thể thu thập sự kiện runtime, compilation, CPU, thread và GC tùy JDK/version/cấu hình. JIT compilation log cũng hữu ích cho điều tra chi tiết. Công cụ và tên sự kiện có thể khác nhau theo phiên bản JDK và nhà cung cấp, vì vậy phải xác minh trên runtime đang kiểm thử.

Ví dụ lệnh chẩn đoán trong môi trường test:

    jcmd <pid> JFR.start name=warmup settings=profile duration=5m filename=warmup.jfr

Có thể dùng jcmd để xem các thông tin JVM hỗ trợ, nhưng không nên giả định mọi lệnh hoặc sự kiện giống nhau trên tất cả phiên bản. JFR profile có overhead; hãy đo overhead và chỉ bật mức chi tiết cần thiết cho thí nghiệm.

Một số cờ JVM có thể giúp chẩn đoán compilation trong môi trường thử nghiệm. Các cờ diagnostic hoặc logging cần được kiểm tra theo JDK đang dùng; không đưa cờ chẩn đoán nặng vào production chỉ vì chúng hữu ích trong một bài benchmark.

## 7. Code cache, compiler thread và CPU contention

JIT cần tài nguyên CPU để biên dịch. Khi nhiều instance khởi động cùng lúc hoặc tải tăng mạnh sau failover, compiler thread có thể cạnh tranh CPU với request thread.

Các hiện tượng cần quan sát:

- CPU tăng trong giai đoạn warmup dù throughput chưa tăng tương ứng.
- Compilation queue tích lũy khi CPU bị giới hạn.
- Request thread bị chậm vì CPU contention.
- Code cache tiến gần giới hạn hoặc xuất hiện cảnh báo liên quan.
- Deoptimization hoặc biên dịch lại khi profile thay đổi.
- GC và allocation rate thay đổi do workload warmup.

Không nên chỉ tăng số compiler thread để xử lý compile queue mà không đo tác động lên application thread. Tăng compiler parallelism có thể rút ngắn thời gian biên dịch nhưng tiêu thụ thêm CPU, làm latency của request đang phục vụ xấu đi.

Khi kiểm thử, ghi nhận CPU quota và throttling của container. Một JVM có thể hoạt động tốt trên máy phát triển nhưng warmup chậm trong container bị giới hạn CPU. Cần chạy đúng giới hạn tài nguyên của môi trường triển khai.

Code cache là vùng lưu mã máy đã biên dịch. Nếu tiến gần giới hạn hoặc bị phân mảnh theo tình huống runtime, hoạt động compilation có thể bị ảnh hưởng. Theo dõi code cache usage và cảnh báo từ JVM; không thay đổi kích thước chỉ để làm đẹp kết quả mà chưa hiểu nguyên nhân.

## 8. Warmup và garbage collection

Warmup tạo allocation thông qua request, framework, serializer và cache. Điều này có thể làm thay đổi heap occupancy và tần suất GC.

Cần đo:

- Allocation rate.
- Heap occupancy trước và sau warmup.
- GC count và pause duration.
- Concurrent GC activity nếu collector có.
- Promotion hoặc old-generation growth.
- Tác động của warmup tới latency request bình thường.

Nếu warmup nạp lượng lớn cache hoặc giữ lại object lâu dài, heap sau warmup có thể khác đáng kể so với heap lúc khởi động. Một instance có thể có latency tốt hơn nhưng memory headroom thấp hơn. Vì vậy, warmup chỉ được coi là tốt khi toàn bộ SLI và giới hạn tài nguyên vẫn đạt.

Không so sánh hai lần chạy khi collector, heap size, CPU quota hoặc data set khác nhau mà không ghi rõ. GC behavior phụ thuộc runtime, tải và object lifetime.

## 9. Warmup sau restart, scale-out và failover

Warmup trở thành vấn đề độ tin cậy khi hệ thống phải khởi tạo instance mới đúng lúc tải đang tăng hoặc một phần cụm đã mất.

### 9.1. Restart một instance

Khi một instance restart:

- Profile JIT trong process cũ không còn.
- Class initialization và framework startup diễn ra lại.
- Connection pool và local cache cần thiết lập lại.
- Instance mới có thể có latency cao trong những request đầu tiên.

Nếu load balancer đưa traffic vào quá sớm, request đầu tiên có thể chịu tail latency lớn. Nếu giữ instance ngoài traffic quá lâu, các instance còn lại phải gánh tải lâu hơn. Cần đo cả hai phía để chọn readiness policy.

### 9.2. Scale-out

Khi autoscaler thêm nhiều instance:

- Nhiều JVM cùng khởi động và warmup.
- Compiler thread và class loading có thể tạo CPU burst.
- Các instance mới cùng mở connection tới database hoặc dependency.
- Cache warmup có thể tạo tải đọc đồng thời.
- Load balancer có thể phân phối traffic không đều.

Đây là một dạng thundering herd. Cần giới hạn tốc độ scale-out, ramp warmup, giới hạn số kết nối mới và phân tán thời điểm prewarm nếu phù hợp.

### 9.3. Failover

Sau failover, các instance còn lại có thể nhận thêm traffic, trong khi instance thay thế vẫn ở trạng thái cold. Hệ thống có thể trải qua hai pha suy giảm:

1. Các instance còn sống bị tăng tải ngay sau khi mất một phần capacity.
2. Instance mới gia nhập nhưng chưa warmup, khiến hiệu năng phục hồi chậm hơn dự kiến.

Đo thời điểm failover, instance ready, warmup complete và steady state riêng. Nếu RTO được định nghĩa là thời gian hệ thống trở lại khả năng phục vụ theo SLO, warmup phải nằm trong phép đo RTO khi nó là điều kiện cần để đạt SLO.

## 10. Chính sách readiness và traffic admission

Readiness policy quyết định lúc nào một instance được phép nhận traffic. Có thể chọn một trong các cách:

- Nhận traffic ngay sau khi ứng dụng và dependency cơ bản sẵn sàng.
- Nhận một phần traffic rồi tăng dần theo canary/ramp.
- Chỉ nhận traffic đầy đủ sau khi warmup đạt tiêu chí.
- Dùng prewarming trước khi đưa instance vào pool phục vụ.

Không có một chính sách đúng cho mọi hệ thống. Nếu giữ instance ngoài traffic cho tới khi JIT hoàn tất mọi compilation, thời gian đưa capacity mới vào sử dụng có thể quá dài. Nếu đưa vào quá sớm, người dùng có thể chịu latency cao. Một lựa chọn thường cần cân bằng latency SLO, capacity dự phòng, tốc độ khởi động và chi phí tài nguyên.

Readiness probe không nên chạy workload nặng mỗi vài giây. Tách một warmup controller hoặc startup task có giới hạn và báo trạng thái rõ ràng. Probe cần có timeout, failure threshold và behavior khi warmup không đạt.

Nếu warmup không thể hoàn tất do dependency lỗi, instance không nên lặp vô hạn các request gây thêm tải. Phải có deadline, retry policy và trạng thái lỗi có thể quan sát.

## 11. Thiết kế ma trận kiểm thử

| Kịch bản | Điều kiện | Điều cần đo |
|---|---|---|
| Cold start | JVM mới, cache lạnh | Process start, readiness, latency đầu tiên |
| Warmup tuần tự | Profile đại diện, concurrency thấp | Đường latency và compile activity |
| Warmup tăng dần | Tăng tải theo pha | CPU, compile queue, p95/p99 |
| Steady state | Tải ổn định sau warmup | Baseline hiệu năng |
| Restart dưới tải | Thay một instance khi cụm đang phục vụ | Capacity, latency và readiness |
| Scale-out đồng thời | Thêm nhiều JVM trong thời gian ngắn | CPU burst, connection surge, warmup duration |
| Failover | Mất một phần capacity rồi thêm instance mới | RTO, SLO và recovery trajectory |
| Cold cache vs warm cache | Giữ JIT state tương đương nếu có thể | Tách ảnh hưởng cache và JIT |
| JIT profile thay đổi | Thay phân bố request hoặc kiểu dữ liệu | Deoptimization, compile lại, latency |
| CPU throttling | Giới hạn CPU container | Compile throughput và request latency |
| Long-running | Lặp restart/warmup nhiều chu kỳ | Drift, code cache, memory và ổn định |
| Warmup disabled | Không prewarm trước traffic | Đối chứng với chính sách warmup |

Mỗi kịch bản cần giữ cùng build, JDK, heap, GC, CPU quota, topology và workload trừ biến đang nghiên cứu. Lặp lại đủ lần để phân biệt biến động ngẫu nhiên với thay đổi có hệ thống.

## 12. Đo latency đúng cách

Latency trong giai đoạn khởi động có phân bố khác steady state. Một giá trị trung bình duy nhất có thể che mất các request đầu tiên rất chậm.

Nên thu thập:

- p50, p90, p95, p99 và max theo cửa sổ thời gian.
- Latency của request đầu tiên và các request đầu sau mỗi pha.
- Latency theo endpoint và loại payload.
- Throughput và error rate đồng thời.
- Số mẫu trong từng cửa sổ.
- Latency theo tuổi instance kể từ lúc start.

Tạo biểu đồ latency theo thời gian kể từ process start. Đánh dấu T_ready, T_warmup_complete, thời điểm compile burst và thời điểm steady state. Điều này cho phép xác định liệu latency giảm cùng lúc JIT compile hoàn tất, cache được nạp hay connection pool đã ổn định.

Không loại bỏ các request chậm đầu tiên khỏi báo cáo nếu người dùng thực sự có thể nhận chúng. Có thể báo riêng startup window và steady-state window, nhưng phải giữ cả hai kết quả.

Để so sánh, dùng cùng định nghĩa request, cùng sampling policy và cùng cửa sổ đo. Histogram aggregation cần dùng bucket phù hợp với SLO; nếu bucket quá thô, percentile có thể không đủ chính xác.

## 13. SLI/SLO và RTO cho giai đoạn khởi động hoặc phục hồi

Một bộ SLI có thể gồm:

- Startup duration: từ process start tới readiness.
- Warmup duration: từ readiness hoặc warmup start tới warmup complete theo định nghĩa.
- Time to stable performance: thời gian tới cửa sổ steady state.
- Request latency trong startup window.
- Error rate và timeout rate trong startup window.
- Capacity available trong quá trình rollout/failover.
- CPU và memory headroom trong lúc warmup.

Ví dụ mục tiêu minh họa:

| SLI | Mục tiêu ví dụ |
|---|---|
| Readiness | Trong 30 giây sau process start |
| Warmup complete | Trong 90 giây sau readiness |
| p95 sau warmup | Không vượt SLO endpoint |
| Error rate startup | Dưới ngưỡng đã công bố |
| Recovery capacity | Đủ capacity theo tải mục tiêu trong RTO |
| CPU headroom | Không duy trì throttling vượt giới hạn |

Các ngưỡng phải được lấy từ SLO thật. Không coi mốc 90 giây là chuẩn chung.

RTO cần có điểm kết thúc rõ. Nếu hệ thống chỉ được coi là phục hồi khi instance mới đã warmup và service đáp ứng SLO, T_stable mới là điểm kết thúc. Nếu nghiệp vụ cho phép phục vụ với capacity thấp trước khi warmup hoàn tất, có thể định nghĩa nhiều mốc: minimum service restored và full capacity restored.

RPO chủ yếu liên quan dữ liệu được bảo toàn sau sự cố, nhưng warmup cũng cần kiểm tra side effect. Nếu warmup gọi operation ghi hoặc phát event, phải chứng minh thao tác prewarm không tạo dữ liệu trùng, không phát event thật và không làm thay đổi trạng thái nghiệp vụ ngoài ý muốn.

## 14. JDK, CDS và các cách giảm startup cost

Có một số kỹ thuật có thể giảm chi phí khởi động, nhưng chúng giải quyết các phần khác nhau:

- **Class Data Sharing (CDS):** chia sẻ metadata class đã lưu trong archive để giảm một phần chi phí class loading và memory footprint. Khả năng và cách cấu hình phụ thuộc JDK.
- **AppCDS:** mở rộng archive cho class của ứng dụng trong các môi trường/JDK hỗ trợ.
- **AOT-related features:** có thể giảm một số chi phí runtime hoặc startup tùy JDK và công nghệ; phải xác minh cách triển khai cụ thể.
- **Native image:** thay đổi mô hình triển khai và startup/runtime characteristics; không tương đương với warmup JIT trên HotSpot thông thường.
- **Giảm classpath và initialization:** tránh khởi tạo class hoặc framework không cần thiết trên đường startup.
- **Lazy initialization có kiểm soát:** trì hoãn thành phần ít dùng, nhưng cần đo latency của lần gọi đầu và tác động tới readiness.

Không áp dụng một kỹ thuật chỉ dựa trên startup benchmark. Cần đo cả throughput, latency dài hạn, memory, CPU, compatibility và behavior sau restart. Một kỹ thuật giảm startup có thể thay đổi hiệu năng steady state hoặc cách profile được tạo.

## 15. Ví dụ quy trình warmup an toàn

Một quy trình có thể gồm:

1. Khởi động JVM và khởi tạo ứng dụng.
2. Xác minh dependency cơ bản và readiness.
3. Nạp dữ liệu cấu hình hoặc cache được phép.
4. Chạy warmup requests trên endpoint test hoặc dataset an toàn.
5. Thu thập latency, throughput và compile activity.
6. Kiểm tra ngưỡng CPU, heap và error rate.
7. Chờ một cửa sổ ổn định.
8. Đánh dấu instance warmup complete.
9. Đưa traffic vào theo ramp policy.
10. Tiếp tục quan sát latency và rollback admission nếu SLO bị vi phạm.

Pseudo configuration:

    warmup:
      enabled: true
      deadline: 90s
      profile: order-api-representative-v3
      concurrency:
        initial: 1
        maximum: 8
        rampStep: 2
      completion:
        minimumRequests: 500
        stableWindow: 30s
        p95Maximum: 250ms
        errorRateMaximum: 0.5%
      safety:
        cpuMaximum: 85%
        heapMaximum: 75%
      admission:
        mode: gradual

Các trường và đơn vị ở đây minh họa cho một runner giả định. Triển khai thực tế phải định nghĩa schema, cách tính percentile, số mẫu tối thiểu, điều kiện timeout và cách xử lý khi không đạt completion. Không nên chỉ dựa trên số request nếu workload chưa bao phủ đường code cần thiết.

## 16. Chạy dài hạn và kiểm tra nhiều chu kỳ

Một lần restart thành công chưa đủ chứng minh warmup ổn định. Có thể xuất hiện vấn đề tích lũy:

- Code cache hoặc memory không trở về mức nền.
- Connection pool mở nhiều connection sau mỗi chu kỳ.
- Warmup tạo cache không được giới hạn.
- Compiler thread cạnh tranh CPU khi nhiều instance khởi động đồng thời.
- JIT profile thay đổi liên tục theo traffic và gây compile/deoptimize lặp lại.
- Instance mới nhận traffic quá sớm trong một số lần rollout.
- Warmup controller bị treo hoặc retry không giới hạn.

Thiết kế soak test có chu kỳ restart, warmup, traffic ramp và recovery. Sau mỗi chu kỳ, lưu startup duration, warmup duration, time-to-steady-state, code cache, compile activity, CPU, GC, memory và latency. So sánh xu hướng qua nhiều chu kỳ, không chỉ từng lần riêng lẻ.

Nếu một chu kỳ không đạt tiêu chí, dừng hoặc đánh dấu run theo chính sách. Không tiếp tục tự động lặp fault để rồi che mất thời điểm đầu tiên xảy ra vi phạm.

## 17. Quy trình thực hiện bài kiểm thử

1. **Chốt giả thuyết:** xác định warmup cần cải thiện latency đầu, thời gian phục hồi hay capacity sau failover.
2. **Khóa môi trường:** ghi JDK vendor/version, JVM flags, heap, GC, CPU quota, image digest và topology.
3. **Chọn workload:** đại diện cho endpoint, payload, dữ liệu và phân bố request thực tế.
4. **Định nghĩa mốc:** process start, readiness, warmup start/end, traffic admission và steady state.
5. **Thiết lập telemetry:** metrics, JFR, compilation logs, trace và application logs.
6. **Chạy baseline:** cold start không warmup hoặc chính sách hiện tại, với tải kiểm soát.
7. **Chạy warmup:** áp dụng profile và chính sách admission đã định.
8. **Chạy restart/failover:** lặp lại trong điều kiện tải nền và mất capacity có kiểm soát.
9. **Đối soát:** kiểm tra latency, error, CPU, compile, GC, memory, connection và side effect.
10. **Đánh giá SLO/RTO:** tính thời gian tới stable performance theo định nghĩa đã khóa.
11. **So sánh:** dùng cùng build và điều kiện, thay một yếu tố chính mỗi lần.
12. **Báo cáo:** lưu config, run ID, JFR, metric, trace, timeline và giới hạn.

## 18. Lỗi thường gặp

- Coi readiness là bằng chứng JIT warmup đã hoàn tất.
- Chỉ gọi health endpoint trong warmup.
- Dùng workload không đại diện cho code path production.
- Tạo side effect nghiệp vụ trong quá trình prewarm.
- Đưa instance vào traffic đầy đủ trước khi xác minh latency.
- Giữ instance ngoài traffic quá lâu mà không tính tác động tới capacity của cụm.
- Chỉ nhìn tổng số compilation mà không xem latency và CPU.
- Tăng compiler thread khi chưa đo CPU contention.
- Bỏ qua code cache, GC và CPU throttling.
- So sánh các lần chạy khác JDK, heap, GC hoặc CPU quota mà không ghi rõ.
- Dùng JFR hoặc logging nặng mà không đo overhead.
- Bỏ các request đầu tiên khỏi báo cáo dù người dùng có thể nhận chúng.
- Gộp startup, warmup và recovery thành một mốc không giải thích được.
- Đánh dấu RTO hoàn tất ngay khi process hoặc health endpoint hoạt động.
- Không kiểm tra warmup lặp lại qua nhiều chu kỳ failover.

## 19. Checklist kiểm thử

**Trước khi chạy**

- [ ] Ghi JDK vendor/version và JVM flags.
- [ ] Ghi heap, GC, CPU/memory limit và topology.
- [ ] Định nghĩa process start, readiness, warmup và steady state.
- [ ] Chọn workload đại diện và dataset an toàn.
- [ ] Xác định warmup không tạo side effect ngoài ý muốn.
- [ ] Bật metrics, trace, JFR hoặc compilation diagnostics phù hợp.
- [ ] Chốt SLI/SLO, RTO và safety limits.

**Trong khi chạy**

- [ ] Đo latency theo tuổi instance.
- [ ] Ghi các mốc readiness và warmup.
- [ ] Theo dõi compile activity, code cache và compiler CPU.
- [ ] Theo dõi GC, heap, thread, pool và CPU throttling.
- [ ] Chạy endpoint đối chứng nếu có.
- [ ] Kiểm tra error rate và side effect.
- [ ] Ghi riêng cold start, warmup, traffic admission và steady state.

**Sau khi chạy**

- [ ] So sánh cold start với warmup policy.
- [ ] Xác minh SLO trong startup và recovery window.
- [ ] Tính RTO tới mốc phục hồi đã định nghĩa.
- [ ] Kiểm tra tài nguyên và code cache sau nhiều chu kỳ.
- [ ] Đối soát dữ liệu và side effect của warmup.
- [ ] Lưu run ID, build, JDK, config, JFR và fault timeline.
- [ ] Ghi rõ giới hạn và các giả định.

## 20. Mẫu báo cáo kết quả

| Trường | Nội dung cần ghi |
|---|---|
| Test ID / Run ID | Mã định danh lần chạy |
| Service build | Commit SHA và image digest |
| Runtime | JDK vendor/version, JVM flags, GC |
| Environment | CPU/memory quota, topology, replica |
| Warmup profile | Version, workload mix, seed, concurrency |
| Startup | T0 process start, T1 server ready, T2 readiness |
| Warmup | Start/end, request count, completion reason |
| Steady state | Window, p50/p95/p99, throughput, error rate |
| JIT | Compile activity, queue, deoptimization, code cache |
| Runtime resources | CPU, heap, GC, thread, connection |
| Scenario | Cold start, restart, scale-out hoặc failover |
| Recovery | Time to ready, time to warm, time to stable |
| SLO/RTO | Assertion, threshold, result và cách tính |
| Side effects | Dữ liệu hoặc event phát sinh và kết quả đối soát |
| Evidence | Metrics, JFR, logs, traces, config digest |
| Conclusion | PASS/FAIL/INVALID theo từng assertion |
| Limitations | Cửa sổ đo, sampling, môi trường và giả định |

Một run phải được đánh dấu INVALID nếu không xác định được mốc thời gian, workload không đạt điều kiện, telemetry thiếu nghiêm trọng hoặc cấu hình runtime thay đổi giữa các pha mà không được ghi nhận. FAIL nghĩa là phép thử hợp lệ nhưng hệ thống không đạt một hoặc nhiều assertion.

## Kết luận

Warmup và JIT ảnh hưởng trực tiếp tới latency trong những phút đầu sau khi JVM khởi động và có thể làm chậm quá trình phục hồi sau restart, scale-out hoặc failover. Để kiểm thử đúng, cần phân biệt process start, readiness, warmup complete và steady state; dùng workload đại diện; quan sát compilation, code cache, CPU, GC và latency theo tuổi instance.

Warmup cần được đánh giá cùng chính sách traffic admission và capacity của toàn cụm. Giữ instance ngoài traffic quá lâu có thể làm giảm capacity, còn đưa vào quá sớm có thể gây tail latency. Một bài kiểm thử hoàn chỉnh phải lặp lại cold start và recovery dưới tải, xác minh SLI/SLO và đo RTO tới khi dịch vụ thực sự ổn định. Bằng chứng cần lưu gồm JDK/build/config, warmup profile, metrics, JFR, trace, timeline và kết quả đối soát side effect.
