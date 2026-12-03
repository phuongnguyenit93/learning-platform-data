# Ảnh hưởng đến thời gian làm nóng, độ trễ và tính đại diện của phép đo

## 1. Vì sao tối ưu mã phải xét trạng thái runtime và cách đo?

Một thay đổi được gọi là tối ưu không tự động làm chương trình nhanh hơn trong mọi tình huống. Nó có thể giảm thời gian xử lý sau khi hệ thống đã ổn định nhưng làm tăng thời gian khởi động; cải thiện độ trễ trung bình nhưng khiến một số request chậm hơn; hoặc tạo kết quả benchmark đẹp trong môi trường thử nghiệm nhưng không phản ánh workload thực tế.

Hiệu năng quan sát được phụ thuộc vào nhiều yếu tố cùng lúc:

- Trạng thái runtime: cold start, warm-up, steady state hoặc vừa trải qua một thay đổi cấu hình.
- Cơ chế thực thi: interpreter, JIT, AOT, native code, cache và scheduler.
- Trạng thái hệ thống: CPU frequency, page cache, filesystem cache, network connection, memory pressure và tải nền.
- Đặc điểm workload: kích thước dữ liệu, phân bố request, concurrency, tỷ lệ cache hit/miss và pattern truy cập.
- Cách đo: clock được chọn, vị trí đặt mốc, số mẫu, percentile và thời gian quan sát.

Vì vậy, khi đánh giá một tối ưu, cần hỏi: **nó cải thiện giai đoạn nào, đối với workload nào, trên phân phối độ trễ nào và trong trạng thái runtime nào?**

Bài thuộc chương **Tối ưu mã** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các khái niệm áp dụng cho interpreter, JIT/AOT runtime, native service, VM, process, worker, server và ứng dụng desktop/mobile; JIT chỉ là một nguồn warm-up có thể có, không phải giả định bắt buộc.

Sau bài này, người học có thể:

- Phân biệt cold start, warm-up và steady state.
- Nhận diện các nguồn làm nóng ngoài JIT như cache, kết nối và lazy initialization.
- Hiểu warm-up ảnh hưởng đến latency distribution và throughput như thế nào.
- Phân biệt latency, throughput, CPU time và resource cost.
- Thiết kế benchmark đại diện cho workload thực tế.
- Chọn cách đo, số mẫu và percentile phù hợp.
- Nhận diện observer effect, coordinated omission và các sai lệch phổ biến.
- Đánh giá trade-off giữa startup, steady-state performance và tail latency.
- Xác minh tối ưu bằng phép đo lặp lại và kiểm tra hồi quy.

## 2. Cold start, warm-up và steady state

Một chương trình có thể thể hiện hiệu năng khác nhau tùy thời điểm kể từ khi khởi động:

- **Cold start:** chương trình hoặc thành phần vừa được khởi tạo, nhiều trạng thái cần thiết chưa có.
- **Warm-up:** hệ thống đang tích lũy trạng thái giúp xử lý hiệu quả hơn, chẳng hạn cache được lấp đầy, kết nối được thiết lập hoặc code được tối ưu.
- **Steady state:** các chỉ số và hành vi đã tương đối ổn định trong một khoảng quan sát với workload tương tự.

~~~mermaid
flowchart LR
    A["Cold start"]
    B["Warm-up"]
    C["Steady state"]
    A --> B --> C
~~~

Ba giai đoạn không phải lúc nào cũng tách biệt rõ. Một service có thể ổn định ở CPU nhưng cache dữ liệu vẫn tiếp tục nóng lên; một worker pool có thể đã tạo đủ thread nhưng connection pool chưa đạt kích thước mục tiêu.

Không nên lấy một request đầu tiên làm đại diện cho steady-state latency. Cũng không nên bỏ qua cold start nếu người dùng thực sự thường xuyên khởi động ứng dụng, tạo serverless instance hoặc scale từ zero.

## 3. Các nguồn tạo ra warm-up

Warm-up không chỉ là JIT compilation. Các nguồn thường gặp gồm:

| Nguồn | Điều thay đổi theo thời gian | Ví dụ |
| --- | --- | --- |
| JIT/compiler | Code được biên dịch hoặc tối ưu sau khi quan sát hành vi. | Hot method được compile thành machine code. |
| Runtime metadata | Metadata, type hoặc binding được resolve lần đầu. | Lazy class/type loading. |
| Application cache | Kết quả hoặc dữ liệu được giữ lại. | Cache cấu hình, template, query plan. |
| OS cache | Trang dữ liệu hoặc executable được đưa vào page cache. | Đọc file lần đầu so với lần sau. |
| Connection setup | Kết nối và phiên được thiết lập. | DNS, TCP, TLS, database connection. |
| Memory allocator | Arena, pool và heap có trạng thái tái sử dụng. | Allocation đầu tiên mở rộng heap. |
| Worker/scheduler | Thread, task và queue được tạo hoặc điều chỉnh. | Thread pool khởi tạo theo nhu cầu. |
| Hardware | CPU cache, branch predictor và power state thay đổi. | Request đầu tiên sau idle có thể chậm hơn. |

Các nguồn này có thể tương tác. Ví dụ, JIT compile tạo thêm áp lực CPU và allocation; trong lúc đó request latency tăng dù code sau compile có thể chạy nhanh hơn.

## 4. Warm-up trong interpreter, JIT và AOT

Các runtime có chiến lược thực thi khác nhau:

- **Interpreter:** có thể phải resolve opcode, lookup type, tạo metadata hoặc lấp cache nội bộ trong quá trình chạy.
- **JIT:** có thể compile code khi đủ điều kiện, rồi tiếp tục tối ưu dựa trên profile.
- **AOT (ahead-of-time):** một phần hoặc toàn bộ code được biên dịch trước khi chạy; vẫn có thể có lazy loading, linking, cache và initialization lúc runtime.
- **Native executable:** không cần JIT vẫn có cold-start cost từ loader, page fault, relocation, dynamic library initialization và cache.

JIT runtime có thể trải qua nhiều tầng tối ưu. Một đoạn code ban đầu chạy ở chế độ ít tối ưu; sau khi đủ nóng, runtime compile phiên bản nhanh hơn. Nếu giả định chỉ đo sau warm-up, ta có thể bỏ qua chi phí compile và memory footprint tăng thêm.

Ngược lại, không nên áp đặt quy trình warm-up JIT lên runtime không có JIT. Hãy xác định nguồn warm-up thực tế của hệ thống đang đo.

## 5. Lazy initialization và chi phí lần gọi đầu tiên

Lazy initialization trì hoãn tạo một tài nguyên tới lần đầu cần dùng. Điều này có thể giảm startup time và tránh tạo thành phần không cần thiết, nhưng chuyển chi phí sang request đầu tiên chạm vào thành phần đó.

Ví dụ:

- Nạp schema hoặc metadata lần đầu.
- Tạo connection pool khi có request đầu tiên.
- Compile regular expression hoặc query plan lần đầu.
- Mở file, thiết lập TLS context hoặc load plugin khi feature được dùng.
- Tạo worker hoặc cache theo nhu cầu.

Nếu người dùng đầu tiên chịu chi phí này, p50/p95 của nhóm request đầu có thể xấu dù steady state rất tốt. Nếu hệ thống chủ động preload, startup time tăng nhưng request đầu tiên có thể nhanh hơn.

## 6. Warm-up là một chính sách, không chỉ là thao tác benchmark

Một service có thể chủ động warm-up trước khi nhận traffic:

1. Khởi tạo module và dependency.
2. Load metadata hoặc plugin cần thiết.
3. Tạo connection pool.
4. Nạp cache quan trọng.
5. Chạy request kiểm tra hoặc workload đại diện.
6. Xác nhận readiness rồi mới nhận traffic.

~~~mermaid
flowchart TD
    A["Process start"]
    B["Initialize dependencies"]
    C["Load / compile / connect"]
    D["Warm-up workload"]
    E{"Readiness checks pass?"}
    F["Accept traffic"]
    G["Report not ready / retry / fail"]
    A --> B --> C --> D --> E
    E -->|"Có"| F
    E -->|"Không"| G
~~~

Warm-up cần có giới hạn thời gian và tài nguyên. Một vòng warm-up quá nặng có thể làm chậm rollout, làm nóng cache bằng dữ liệu không đại diện hoặc gây tải đột biến lên dependency dùng chung.

## 7. Định nghĩa rõ giai đoạn cần tối ưu

Trước khi benchmark, hãy xác định mục tiêu:

- **Startup latency:** từ lúc yêu cầu khởi động tới khi process sẵn sàng.
- **First-request latency:** độ trễ của request đầu tiên.
- **Warm-up duration:** thời gian cần để đạt trạng thái mục tiêu.
- **Steady-state latency:** độ trễ khi runtime và hệ thống đã ổn định.
- **Recovery latency:** thời gian trở lại trạng thái ổn định sau deploy, restart, cache eviction hoặc failover.

Một tối ưu có thể cải thiện một chỉ số và làm xấu chỉ số khác. Ví dụ, preload toàn bộ cache làm tăng startup nhưng giảm latency sau readiness. Không thể kết luận tốt/xấu nếu chưa biết mục tiêu sản phẩm.

## 8. Latency là một phân phối

Latency là thời gian từ mốc bắt đầu tới mốc hoàn tất theo định nghĩa của phép đo. Trong thực tế, mỗi request có thể có thời gian khác nhau do cache hit/miss, scheduler, I/O, contention, garbage collection, network và tải nền.

Do đó, latency nên được xem như một phân phối thay vì một giá trị đơn:

- **Minimum:** mẫu nhanh nhất, thường ít đại diện cho trải nghiệm phổ biến.
- **Mean:** trung bình số học; nhạy với outlier.
- **Median / p50:** một nửa mẫu nhanh hơn hoặc bằng giá trị này.
- **p90/p95/p99:** các percentile mô tả phần đuôi chậm hơn.
- **Maximum:** mẫu chậm nhất trong khoảng đo; nhạy với thời gian quan sát và outlier.

~~~mermaid
flowchart LR
    A["Request samples"]
    B["Latency distribution"]
    C["p50"]
    D["p95"]
    E["p99"]
    A --> B
    B --> C
    B --> D
    B --> E
~~~

Hai phiên bản có mean giống nhau vẫn có thể có tail latency rất khác. Một tối ưu giảm p50 nhưng tăng p99 có thể làm phần lớn request nhanh hơn trong khi một nhóm nhỏ người dùng chịu độ trễ rất lớn.

## 9. Tail latency và hiệu ứng của warm-up

Tail latency là phần đuôi chậm của phân phối, thường được theo dõi qua p95, p99 hoặc percentile cao hơn tùy quy mô và mục tiêu hệ thống.

Warm-up có thể làm tail latency giảm khi:

- Cache miss giảm.
- Code hot path được compile hoặc tối ưu.
- Connection pool đã sẵn sàng.
- Metadata và resource đã được load.

Nhưng warm-up cũng có thể tạo spike:

- JIT compile cạnh tranh CPU với request.
- Cache fill tạo nhiều I/O.
- Nhiều connection được mở cùng lúc.
- Worker pool tăng kích thước và tranh chấp lock.
- GC xử lý allocation tạm trong warm-up.

Vì vậy, hãy đo latency theo thời gian và theo nhóm request, thay vì chỉ lấy một histogram gộp toàn bộ vòng đời.

## 10. Throughput và latency không thể thay thế nhau

- **Latency:** thời gian một đơn vị công việc hoàn tất.
- **Throughput:** số đơn vị công việc hoàn tất trong một đơn vị thời gian.
- **Concurrency:** số công việc đang được xử lý đồng thời.
- **Utilization:** mức sử dụng tài nguyên như CPU, memory, disk hoặc network.

Một hệ thống có thể tăng throughput bằng cách tăng concurrency nhưng làm latency tăng do queueing và contention. Ngược lại, giảm concurrency có thể cải thiện latency nhưng làm giảm tổng throughput khi tài nguyên chưa được tận dụng hết.

### 10.1. Queueing và độ trễ

Khi arrival rate tiến gần hoặc vượt khả năng phục vụ, hàng đợi tăng. Request phải chờ trước khi được xử lý; latency tổng gồm queue wait và service time.

~~~text
total_latency = queue_wait + service_time
~~~

Tối ưu code làm service time giảm nhưng nếu hệ thống tiếp tục nhận nhiều request hơn khả năng phục vụ, queue wait vẫn có thể chi phối latency.

## 11. Đo thời gian đúng clock

Để đo duration, timeout hoặc latency trong cùng process, nên dùng monotonic clock theo semantics nền tảng. Wall-clock có thể bị điều chỉnh, dẫn tới duration sai hoặc âm.

~~~text
start = monotonic_now()
run_workload()
end = monotonic_now()
elapsed = end - start
~~~

Timestamp wall-clock phù hợp để liên hệ sự kiện với lịch hoặc đối chiếu log nhiều hệ thống, nhưng không phải lựa chọn mặc định để tính elapsed time cục bộ.

Nếu đo trên nhiều máy, cần hiểu clock skew và đồng bộ thời gian. Không trừ monotonic timestamp của máy này với monotonic timestamp của máy khác.

## 12. Xác định điểm bắt đầu và kết thúc phép đo

Latency chỉ có ý nghĩa khi mốc bắt đầu và kết thúc phản ánh đúng trải nghiệm cần đo.

Ví dụ một request:

1. Client tạo request.
2. Request chờ trong client queue.
3. Gửi qua network.
4. Server queue và xử lý.
5. Server gửi response.
6. Client nhận và parse response.

Nếu chỉ đo thời gian xử lý trong server, kết quả không bao gồm client queue, network hoặc response transfer. Đó có thể là service time hữu ích, nhưng không phải end-to-end latency.

Hãy ghi rõ:

- Đo ở client, server hay cả hai đầu.
- Có tính queue wait không.
- Có tính serialization/deserialization không.
- Có tính connection setup không.
- Đo tới byte đầu tiên, response đầy đủ hay thời điểm application commit.
- Có tính retry và timeout không.

## 13. Benchmark cold-start và benchmark steady-state

Hai bài benchmark này trả lời hai câu hỏi khác nhau:

| Loại benchmark | Quy trình | Chỉ số chính |
| --- | --- | --- |
| Cold-start | Tạo process/runtime mới, đo từ startup đến readiness hoặc request đầu. | Startup time, first-request latency, resource spike. |
| Warm-up | Chạy workload khởi tạo có kiểm soát và quan sát quá trình chuyển trạng thái. | Warm-up duration, latency theo thời gian, compile/cache activity. |
| Steady-state | Đạt điều kiện ổn định trước khi lấy mẫu. | Latency distribution, throughput, CPU/memory. |
| Recovery | Restart hoặc làm mất cache/kết nối rồi đo phục hồi. | Time-to-ready, recovery latency, backlog. |

Không nên gộp các loại benchmark này thành một phép đo duy nhất. Nếu production có scale-to-zero, cold start là chỉ số sản phẩm. Nếu service chạy liên tục nhiều ngày, steady-state có thể chiếm phần lớn thời gian.

## 14. Warm-up workload phải đại diện

Warm-up bằng một request đơn giản có thể làm nóng sai đường code. Một workload đại diện cần phản ánh:

- Tỷ lệ các loại request.
- Kích thước input và output.
- Phân bố dữ liệu và mức độ lặp lại.
- Cache hit/miss ratio.
- Số client và concurrency.
- Pattern đọc/ghi.
- Các nhánh code phổ biến và hiếm.
- Dependency và trạng thái kết nối thực tế.

Nếu chỉ warm-up một endpoint, các endpoint khác vẫn có thể cold khi nhận traffic. Nếu chỉ dùng dữ liệu lặp lại, cache có thể đạt hit rate cao hơn nhiều so với production.

## 15. Đại diện không có nghĩa sao chép toàn bộ production

Benchmark cần đại diện cho đặc tính quan trọng, nhưng không nhất thiết sao chép mọi chi tiết production. Có thể chọn workload rút gọn nếu giữ được:

- Phân phối kích thước request.
- Tỷ lệ đường code.
- Tỷ lệ cache hit/miss.
- Mức concurrency và arrival pattern.
- Tỷ lệ lỗi, retry và timeout.
- Đặc điểm dữ liệu và dependency.

Hãy nêu rõ phần nào được mô phỏng, phần nào được bỏ qua và vì sao. Một benchmark nhỏ nhưng có mô hình rõ ràng hữu ích hơn workload lớn nhưng không biết nó đại diện cho điều gì.

## 16. Closed-loop và open-loop load generation

Hai mô hình tạo tải có thể cho kết quả khác nhau:

- **Closed-loop:** client gửi request, chờ response rồi mới gửi request tiếp theo. Khi server chậm, tốc độ phát request tự giảm.
- **Open-loop:** request được phát theo lịch arrival độc lập với response. Khi server chậm, backlog có thể tăng.

Closed-loop dễ tạo hiệu ứng coordinated omission: trong lúc client chờ request trước hoàn tất, nó không phát các request lẽ ra phải đến trong thời gian server bị chậm. Latency được ghi nhận có thể trông tốt hơn trải nghiệm của một hệ thống có arrival rate cố định.

Open-loop phản ánh tốt hơn một số workload có arrival rate độc lập, nhưng cần giới hạn backlog và tránh để load generator tự trở thành bottleneck.

## 17. Coordinated omission

Coordinated omission xảy ra khi công cụ đo không ghi nhận các request lẽ ra đã được gửi trong lúc hệ thống đang bị chậm, thường vì generator chỉ gửi request tiếp theo sau khi request trước hoàn tất.

Ví dụ, một service bị pause 1 giây. Closed-loop client đang chờ response nên không gửi thêm request trong khoảng pause. Histogram có thể thiếu những mẫu latency lớn tương ứng với request đáng lẽ đến trong thời gian đó.

Để giảm sai lệch:

- Chọn load model phù hợp với arrival pattern thực tế.
- Ghi nhận scheduled arrival time và actual completion time nếu cần.
- Báo cáo backlog và số request chưa được phát/đang chờ.
- Dùng công cụ có cách hiệu chỉnh coordinated omission được hiểu rõ.
- Không diễn giải percentile nếu không biết cách generator tạo tải.

## 18. Cỡ mẫu và độ tin cậy thống kê

Một benchmark chỉ có vài chục request không đủ để kết luận chắc chắn về p99. Percentile càng cao càng cần nhiều mẫu để quan sát phần đuôi.

Hãy xem xét:

- Số mẫu hoàn tất.
- Thời gian đo và số lần lặp độc lập.
- Variance giữa các lần chạy.
- Outlier và nguyên nhân của chúng.
- Confidence interval hoặc phương pháp ước lượng uncertainty.
- Tỷ lệ request timeout/lỗi bị loại khỏi histogram.

Không nên xóa outlier chỉ vì chúng làm kết quả xấu. Trước tiên cần xác định outlier là lỗi đo, nhiễu môi trường hay hành vi thực tế mà người dùng có thể gặp.

### 18.1. So sánh nhiều lần chạy

Chạy lặp lại trên cùng cấu hình giúp thấy mức biến thiên. Nếu một phiên bản nhanh hơn 1% nhưng độ dao động giữa các lần chạy là 5%, chưa đủ bằng chứng để kết luận tối ưu có hiệu quả.

Hãy báo cáo median của các lần chạy, khoảng biến thiên hoặc confidence interval phù hợp, cùng số mẫu và điều kiện đo.

## 19. Chọn percentile và mục tiêu hiệu năng

Percentile cần gắn với mục tiêu sản phẩm:

- p50 mô tả request điển hình ở giữa phân phối.
- p90/p95 thường hữu ích để quan sát phần lớn người dùng nhưng vẫn chú ý nhóm chậm.
- p99 hoặc cao hơn có thể quan trọng với hệ thống có quy mô lớn hoặc request quan trọng.

Không nên chỉ tối ưu p99 nếu số mẫu quá ít khiến ước lượng không ổn định. Cũng không nên chỉ báo cáo mean vì nó che khuất tail.

Một báo cáo benchmark nên nêu ít nhất số mẫu, thời gian đo, p50, p95, p99, throughput và error/timeout rate nếu các chỉ số đó liên quan.

## 20. Tách warm-up samples khỏi steady-state samples

Nếu mục tiêu là steady-state, có thể loại bỏ giai đoạn warm-up khỏi tập mẫu chính, nhưng phải công bố:

- Warm-up kéo dài bao lâu hoặc điều kiện nào xác định kết thúc.
- Bao nhiêu mẫu bị loại.
- Runtime có thực sự ổn định hay chỉ chạy qua một khoảng cố định.
- Các hoạt động compile/cache/connection có tiếp tục trong lúc đo không.

Không nên loại bỏ warm-up samples rồi tuyên bố hệ thống luôn nhanh như steady state. Nếu startup hoặc first-request quan trọng, cần báo cáo riêng các mẫu đó.

### 20.1. Tiêu chí steady state

Có thể dùng cửa sổ quan sát để kiểm tra:

- Latency percentile không còn xu hướng tăng/giảm rõ.
- Throughput và CPU utilization tương đối ổn định.
- Cache size/hit ratio gần trạng thái mục tiêu.
- JIT compile hoặc lazy initialization giảm xuống mức thấp nếu có.
- Connection/worker pool đã đạt cấu hình dự kiến.

Một khoảng thời gian cố định có thể không đủ. Tiêu chí cần phù hợp workload và runtime.

## 21. Kiểm soát môi trường benchmark

Các yếu tố môi trường có thể lớn hơn tác động của thay đổi code:

- CPU model, core count và frequency scaling.
- Thermal throttling và power profile.
- Memory size, NUMA placement và page fault.
- OS version, kernel và filesystem.
- Runtime version, compiler flags và GC configuration.
- Background process, antivirus, indexing và backup.
- Container quota, CPU limit và memory limit.
- Network path, DNS, TLS và trạng thái dependency.

Ghi lại cấu hình và giữ nó nhất quán giữa baseline và candidate. Nếu môi trường thay đổi, hãy chạy lại baseline trên cùng môi trường mới thay vì so sánh hai số được đo ở điều kiện khác nhau.

## 22. Cache state và tính công bằng của phép đo

Cache có thể nằm ở nhiều tầng:

- CPU cache và branch predictor.
- Runtime/JIT cache.
- Application cache.
- Filesystem page cache.
- Database buffer/cache.
- DNS và connection pool.

Benchmark có thể chọn:

- **Warm-cache test:** đo hành vi khi dữ liệu thường đã có trong cache.
- **Cold-cache test:** đo hành vi khi cache chưa được lấp hoặc đã được làm sạch theo cách kiểm soát.
- **Mixed-cache test:** mô phỏng hit/miss theo phân phối production.

Không nên so baseline ở cold cache với candidate ở warm cache. Nếu không thể reset cache an toàn, hãy dùng quy trình đối xứng, luân phiên thứ tự chạy hoặc chạy đủ lâu để trạng thái hội tụ.

## 23. Observer effect: phép đo có thể làm thay đổi hệ thống

Instrumentation có chi phí:

- Ghi log mỗi request tạo I/O và lock contention.
- Profiling sampling tiêu thụ CPU.
- Trace span làm tăng allocation và memory pressure.
- Debug build thay đổi tối ưu compiler.
- Benchmark harness tạo thêm thread và network traffic.

Đây là observer effect: công cụ quan sát có thể thay đổi đối tượng được quan sát.

Để giảm tác động:

- Dùng sampling thay vì log mọi sự kiện khi phù hợp.
- Đo overhead của instrumentation riêng.
- So sánh với và không có profiler.
- Giữ cùng cấu hình build giữa các phiên bản.
- Tránh thêm debug assertion hoặc logging chỉ ở một bên so sánh.

Không nên loại bỏ mọi instrumentation; hãy hiểu và định lượng overhead của nó.

## 24. CPU frequency, thermal và power state

CPU có thể thay đổi frequency và power state theo tải, nhiệt độ và chính sách năng lượng. Một benchmark ngắn có thể chạy lúc CPU đang boost; một benchmark dài có thể chạm giới hạn nhiệt và giảm xung.

Kết quả phụ thuộc:

- Power profile và governor.
- Nhiệt độ ban đầu.
- Thermal throttling.
- CPU package power limit.
- Core migration và scheduling.
- Các tác vụ nền dùng chung CPU.

Với benchmark cần so sánh chính xác, giữ điều kiện nguồn/nhiệt ổn định và theo dõi frequency/temperature nếu chúng có ảnh hưởng. Không nên tắt cơ chế bảo vệ nhiệt để làm kết quả đẹp hơn.

## 25. Tối ưu startup có thể làm steady state chậm hơn

Một số kỹ thuật đánh đổi startup và steady state:

| Kỹ thuật | Lợi ích có thể có | Chi phí/rủi ro |
| --- | --- | --- |
| Lazy loading | Startup nhanh, chỉ tạo thứ cần dùng. | First-use latency tăng. |
| Preloading | Request đầu nhanh hơn. | Startup dài, memory tăng. |
| JIT warm-up | Hot path chạy nhanh hơn về sau. | CPU/latency spike trong warm-up. |
| AOT compilation | Giảm compile runtime. | Binary/build pipeline lớn hơn; có thể mất tối ưu theo profile runtime. |
| Aggressive cache | Giảm repeated work. | Memory footprint và invalidation cost. |
| Large worker pool | Tăng concurrency khi có tải. | Startup, memory và contention cao hơn. |

Đánh giá cần xem cả vòng đời: thời gian tới readiness, first-use latency, steady-state và chi phí tài nguyên.

## 26. Tối ưu p50 có thể làm p99 xấu đi

Một tối ưu có thể tăng tốc đường phổ biến nhưng làm đường hiếm chậm hơn:

- Cache nhanh cho hit nhưng miss phải thực hiện thêm lookup hoặc rebuild.
- Batch tăng throughput nhưng request đầu trong batch phải chờ đủ nhóm.
- Lock-free fast path giảm chi phí bình thường nhưng retry loop gây tail khi contention.
- Background compaction cải thiện memory locality nhưng tạo pause.
- Lazy initialization giảm startup nhưng request đầu chịu chi phí lớn.

Vì vậy, phải phân tích latency theo loại request, cache state, concurrency và giai đoạn runtime. Một con số trung bình có thể che khuất trade-off quan trọng.

## 27. Benchmark trước và sau tối ưu

Một quy trình so sánh có thể thực hiện:

1. Xác định hypothesis và metric mục tiêu.
2. Chốt workload, môi trường và load model.
3. Đo baseline nhiều lần.
4. Thực hiện thay đổi.
5. Chạy cùng quy trình với candidate.
6. So sánh latency distribution, throughput, error rate và resource usage.
7. Lặp lại nếu chênh lệch gần mức nhiễu.
8. Kiểm tra workload khác để tìm regression.

~~~mermaid
flowchart TD
    A["Define hypothesis / metrics"]
    B["Fix workload and environment"]
    C["Measure baseline"]
    D["Apply optimization"]
    E["Measure candidate"]
    F{"Improvement exceeds noise?"}
    G["Check regressions and trade-offs"]
    H["Revise hypothesis / repeat"]
    I["Record evidence and decision"]
    A --> B --> C --> D --> E --> F
    F -->|"Có"| G --> I
    F -->|"Chưa rõ"| H --> B
~~~

Nếu thay đổi nhiều yếu tố cùng lúc, khó biết yếu tố nào tạo ra cải thiện hoặc regression. Khi có thể, thay đổi từng yếu tố hoặc dùng thiết kế thử nghiệm có kiểm soát.

## 28. Benchmark không nên chỉ chạy một lần

Một lần chạy có thể bị ảnh hưởng bởi:

- Background task.
- CPU cache state.
- Network jitter.
- Garbage collection.
- Compilation hoặc lazy initialization.
- Scheduler timing.

Chạy lặp lại và báo cáo độ biến thiên. Nếu có thể, dùng alternating order (A/B/B/A hoặc randomized order) để giảm ảnh hưởng của nhiệt độ và drift theo thời gian.

Nếu candidate luôn được chạy sau baseline, candidate có thể được hưởng lợi từ cache đã nóng; hoặc bị bất lợi do máy đã nóng và throttle. Thứ tự chạy cũng là một biến của thí nghiệm.

## 29. Regression cần kiểm tra ngoài metric mục tiêu

Tối ưu latency không được bỏ qua:

- CPU time và utilization.
- Peak/steady memory.
- Allocation rate và GC activity.
- Throughput và queue length.
- Error/timeout/retry rate.
- Startup time và warm-up duration.
- Tail latency theo endpoint hoặc tenant.
- Chi phí hạ tầng và năng lượng nếu liên quan.

Một tối ưu giảm latency 5% nhưng tăng memory gấp đôi có thể làm hệ thống dễ OOM khi scale. Một tối ưu tăng throughput nhưng tăng p99 có thể không phù hợp với tương tác người dùng.

## 30. Tính đại diện của dữ liệu và workload

Workload không chỉ là số request mỗi giây. Cần phản ánh:

- Phân bố input size.
- Phân bố key và mức độ locality.
- Tỷ lệ dữ liệu mới/cũ.
- Tỷ lệ cache hit/miss.
- Burst và idle period.
- Mix giữa read/write.
- Số client và concurrency.
- Dependency latency và failure.
- Request cancellation, retry và timeout.

Một workload dùng cùng một key liên tục có thể tạo cache hit gần như tuyệt đối. Production có thể có key cardinality lớn khiến cache miss thường xuyên. Kết quả benchmark không thể đại diện nếu pattern dữ liệu khác đáng kể.

## 31. Benchmark trong môi trường container và máy ảo

Container có thể bị giới hạn CPU quota, memory limit hoặc I/O bandwidth. VM có thể chia sẻ host, bị oversubscribe hoặc chịu ảnh hưởng từ hypervisor scheduling.

Điều này tác động đến:

- Thời gian warm-up và JIT compile.
- Scheduler latency và timer dispatch.
- GC pause và memory pressure.
- CPU frequency/steal time.
- I/O và network throughput.

Ghi lại giới hạn tài nguyên thực tế thay vì chỉ ghi số CPU nhìn thấy trong guest. Baseline và candidate cần chạy trong cùng quota/host class hoặc có cách chuẩn hóa hợp lý.

## 32. Báo cáo benchmark có thể tái lập

Một báo cáo nên ghi:

| Nhóm | Thông tin |
| --- | --- |
| Software | Commit/build ID, runtime version, compiler flags, dependency version. |
| Hardware | CPU, memory, storage, network và kiến trúc. |
| Environment | OS/kernel, VM/container, quota, power profile. |
| Workload | Input distribution, arrival model, concurrency, duration. |
| Warm-up | Quy trình, điều kiện kết thúc và số mẫu bị loại. |
| Measurement | Clock, start/end boundary, sampling và histogram method. |
| Results | p50/p95/p99, mean, throughput, error rate, CPU/memory. |
| Repetition | Số lần chạy, order, variance và uncertainty. |
| Caveats | Phần production chưa mô phỏng hoặc giới hạn của phép đo. |

Một kết quả chỉ có thể được so sánh công bằng khi người khác hiểu cách nó được tạo ra.

## 33. Chẩn đoán kết quả benchmark bất thường

Khi kết quả không ổn định hoặc mâu thuẫn với production, hãy kiểm tra:

| Dấu hiệu | Điều cần kiểm tra |
| --- | --- |
| Lần chạy đầu chậm, sau nhanh | Cold start, lazy init, JIT, cache và connection setup. |
| Mean tốt nhưng p99 xấu | Tail latency, GC, lock contention, queueing và background work. |
| Benchmark nhanh nhưng production chậm | Workload/load model không đại diện, dependency và cache state khác. |
| Throughput cao nhưng latency tăng | Concurrency, queue length và saturation. |
| Kết quả thay đổi theo thứ tự chạy | Cache, thermal state, frequency scaling và environment drift. |
| CPU thấp nhưng latency cao | I/O wait, lock, queue, network hoặc scheduler delay. |
| Warm-up không ổn định | Workload chưa đủ đại diện hoặc runtime vẫn compile/load/cache. |
| Candidate chỉ nhanh ở một endpoint | Workload mix hoặc code path không cân bằng. |
| Startup tốt nhưng first request chậm | Lazy initialization hoặc preload chưa hoàn tất. |
| p99 thay đổi mạnh giữa lần chạy | Sample size, tail events, noise hoặc coordinated omission. |

### 33.1. Câu hỏi trước khi chấp nhận một kết quả

- Có đo đúng clock và đúng boundary không?
- Có tách cold-start với steady-state không?
- Có đủ mẫu để ước lượng percentile mục tiêu không?
- Load generator có phát đủ request theo arrival model không?
- Baseline và candidate có cùng cache/environment state không?
- Có loại bỏ lỗi/timeout khỏi thống kê không?
- Có kiểm tra CPU, memory và error rate cùng lúc không?
- Workload có đại diện cho production không?

## 34. Những nhầm lẫn thường gặp

**“Warm-up chỉ là JIT compile.”** Không. Cache, lazy initialization, connection, page fault, allocator và hardware state đều có thể tạo warm-up.

**“Đo sau warm-up là đủ cho mọi ứng dụng.”** Không. Cold start và first request có thể là trải nghiệm quan trọng của người dùng.

**“Một request đầu tiên đại diện cho hiệu năng.”** Không. Nó có thể chịu chi phí initialization và cache miss.

**“Mean latency mô tả toàn bộ trải nghiệm.”** Không. Tail latency có thể rất khác dù mean tương tự.

**“Throughput cao hơn nghĩa là mọi request nhanh hơn.”** Không. Queueing và concurrency có thể làm latency tăng.

**“Benchmark cùng số request/giây luôn công bằng.”** Không. Arrival model, input distribution, concurrency và cache state cũng phải tương đồng.

**“Bỏ warm-up samples thì không cần báo cáo warm-up.”** Không. Cần báo rõ phần bị loại và đo riêng nếu cold start quan trọng.

**“Percentile cao có thể kết luận từ ít mẫu.”** Không. p99 cần đủ dữ liệu và vẫn có uncertainty.

**“Profiler không ảnh hưởng kết quả.”** Không. Instrumentation có thể tiêu thụ CPU, memory và I/O.

**“Candidate chạy sau baseline nên so sánh trực tiếp được.”** Không. Cache, nhiệt độ và trạng thái máy có thể thay đổi theo thứ tự.

**“Một benchmark tổng hợp đại diện cho mọi workload.”** Không. Cần xác định phạm vi mà benchmark mô phỏng và kiểm tra workload khác.

## 35. Tình huống tự kiểm tra

**Tình huống A — First request.** Một service có request đầu tiên chậm 800 ms, các request sau mất 20 ms. Cần điều tra gì? **Lazy initialization, JIT, cache, connection setup và page fault; báo cáo first-request riêng với steady state.**

**Tình huống B — Warm-up JIT.** Sau một thời gian, hot path nhanh hơn nhưng CPU spike trong warm-up. Điều này có mâu thuẫn không? **Không.** Chi phí compile có thể làm giai đoạn warm-up nặng hơn trong khi steady-state code nhanh hơn.

**Tình huống C — Tail regression.** Candidate giảm p50 10% nhưng p99 tăng 40%. Có thể kết luận tối ưu thành công không? **Chưa.** Cần hiểu nhóm request chậm, workload và mục tiêu SLO.

**Tình huống D — Closed-loop.** Server pause 2 giây; client chỉ gửi request mới sau khi request trước hoàn tất. Benchmark có thể bỏ sót điều gì? **Các arrival đáng lẽ xảy ra trong lúc pause, gây coordinated omission.**

**Tình huống E — Throughput.** Tăng concurrency làm throughput tăng nhưng p95 tăng mạnh. Điều gì có thể xảy ra? **Queueing, contention hoặc saturation đang tăng.**

**Tình huống F — Cache fairness.** Baseline đo cold cache, candidate đo warm cache. So sánh có công bằng không? **Không.** Cần quy trình cache đối xứng hoặc workload mixed-cache giống nhau.

**Tình huống G — Startup trade-off.** Preload làm startup tăng 300 ms nhưng giảm first-request latency 500 ms. Có tốt hơn không? **Tùy mục tiêu readiness và trải nghiệm.** Cần đánh giá toàn bộ lifecycle và cách traffic được đưa vào.

**Tình huống H — Sample size.** Chỉ có 100 mẫu nhưng muốn kết luận p99. Có đủ không? **Không đủ để ước lượng tail đáng tin cậy; cần nhiều mẫu hơn và báo uncertainty.**

**Tình huống I — Observer effect.** Bật verbose logging làm candidate chậm hơn baseline dù code giống nhau. Cần làm gì? **Đo overhead logging và giữ instrumentation giống nhau giữa hai bên.**

**Tình huống J — Workload đại diện.** Benchmark chỉ lặp một key, production có hàng triệu key. Rủi ro gì? **Cache locality/hit ratio không đại diện; kết quả có thể đánh giá quá cao hiệu năng.**

**Tình huống K — Container quota.** Benchmark chạy trên máy có 16 CPU nhưng container chỉ được cấp 2 CPU. Cần báo cáo gì? **CPU quota/limit thực tế, không chỉ số CPU host hoặc guest nhìn thấy.**

**Tình huống L — Nhiều lần chạy.** Candidate nhanh hơn 1%, nhưng biến thiên giữa các lần chạy 4%. Có đủ bằng chứng không? **Chưa.** Cần kiểm soát nhiễu, tăng số lần lặp hoặc cải thiện độ nhạy phép đo.

## 36. Ghi nhớ

Hiệu năng phụ thuộc trạng thái runtime và giai đoạn quan sát. Cold start, warm-up và steady state có thể khác nhau do JIT, lazy initialization, cache, connection, allocator, scheduler và phần cứng. Hãy xác định rõ đang tối ưu startup, first request, warm-up, steady state hay recovery.

Latency là một phân phối; cần xem p50 và tail như p95/p99 cùng throughput, error rate và resource cost. Dùng monotonic clock để đo duration, xác định chính xác start/end boundary và chọn load model phù hợp để tránh coordinated omission. Workload, cache state, môi trường và sample size phải đại diện và được ghi lại để benchmark có thể tái lập.

Một tối ưu tốt cần được xác minh trên nhiều lần chạy, nhiều đường request và các giai đoạn runtime liên quan. Đừng chỉ chọn con số trung bình đẹp: hãy đánh giá trade-off giữa startup, first-use latency, steady-state, tail latency, throughput, memory và độ ổn định trong môi trường thực tế.
