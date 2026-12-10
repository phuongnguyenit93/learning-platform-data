# Thiết kế lần chạy đối chứng không có lỗi

*Chương: Thiết kế thí nghiệm*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy đánh giá khả năng duy trì chất lượng dịch vụ khi tải thay đổi, dependency suy giảm, thành phần gặp sự cố và dữ liệu cần được phục hồi. Để biết một cơ chế bảo vệ như timeout, retry, circuit breaker hoặc failover có thực sự cải thiện khả năng chịu lỗi hay không, nhóm cần có một mốc so sánh đáng tin cậy. Mốc đó thường được tạo bằng **lần chạy đối chứng không inject lỗi (control run)**.

Control run là lần chạy trong đó hệ thống thực hiện cùng luồng nghiệp vụ và hồ sơ tải dự kiến, trong điều kiện vận hành bình thường đã xác định, không chủ động tạo fault đang được nghiên cứu. Kết quả cung cấp đường cơ sở (baseline) cho các lần chạy có fault injection. Nếu không có control run được thiết kế tốt, nhóm khó phân biệt suy giảm do fault với biến động vốn có của tải, môi trường, dữ liệu hoặc hệ thống quan sát.

Bài học này trình bày cách xác định mục tiêu, giữ điều kiện so sánh công bằng, chuẩn bị dữ liệu và tải, thu thập chỉ số, lặp lại lần chạy và kết luận từ bằng chứng.

## 1. Vai trò của control run trong kiểm thử độ tin cậy

### 1.1. Control run là gì?

Một thí nghiệm độ tin cậy thường có ít nhất hai loại lần chạy:

- **Control run:** chạy luồng nghiệp vụ trong điều kiện bình thường, không chủ động inject fault đang nghiên cứu.
- **Treatment run:** chạy cùng luồng nghiệp vụ và hồ sơ tải, đồng thời tạo fault theo kịch bản đã định.

Ví dụ, nhóm muốn đánh giá liệu circuit breaker có giới hạn ảnh hưởng khi database tăng latency hay không. Control run tạo tải đại diện với database hoạt động bình thường. Treatment run dùng cùng cấu hình ứng dụng và tải, sau đó inject latency vào database. So sánh hai kết quả giúp xác định tác động của fault và hành vi của cơ chế bảo vệ.

Control run không có nghĩa hệ thống được bảo đảm tuyệt đối không xuất hiện bất kỳ lỗi nào. Nó chỉ có nghĩa nhóm không chủ động tạo fault mục tiêu. Những lỗi nền, biến động hạ tầng hoặc sự kiện ngoài dự kiến vẫn có thể xuất hiện; chúng phải được ghi nhận để đánh giá lần chạy có còn hợp lệ làm đối chứng hay không.

### 1.2. Vì sao cần một mốc so sánh?

Control run giúp trả lời các câu hỏi:

- Khi không inject fault, SLI và tài nguyên của hệ thống có ổn định không?
- Mức latency, error rate và throughput thông thường là bao nhiêu?
- Tải tạo ra có đúng hồ sơ dự kiến và máy phát tải có đủ năng lực không?
- Có lỗi nền hoặc cảnh báo đã tồn tại trước khi fault injection không?
- Khi inject fault, chỉ số nào thay đổi so với mức bình thường?
- Sau khi bỏ fault, hệ thống có trở lại vùng hành vi của control run không?

Một con số đo trong treatment run đứng riêng lẻ thường không đủ để kết luận. Ví dụ p95 tăng lên 500 ms có thể do database fault, nhưng cũng có thể do tải thực tế tăng, cache lạnh hoặc host đang tranh chấp CPU. Control run giúp xác định khoảng biến động bình thường và phát hiện các yếu tố gây nhiễu.

### 1.3. Quan hệ giữa baseline và control run

**Baseline** là tập dữ liệu đường cơ sở dùng để mô tả hành vi thông thường của hệ thống. **Control run** là một lần chạy có thiết kế cụ thể nhằm thu thập hoặc cập nhật baseline trong điều kiện đối chứng.

Baseline có thể được hình thành từ nhiều control run lặp lại, dữ liệu vận hành đã được chọn lọc hoặc cả hai. Không nên lấy một lần chạy duy nhất làm chuẩn tuyệt đối nếu hệ thống có biến động theo thời gian, theo vùng hoặc theo loại nghiệp vụ.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Control run | Một lần chạy không inject fault mục tiêu | Chạy 60 phút ở 100 request/giây, dependency khỏe |
| Baseline | Vùng hành vi bình thường được mô tả từ dữ liệu đối chứng | p95, error rate, throughput và CPU trong nhiều lần chạy |
| Treatment run | Lần chạy có tạo fault theo giả thuyết | Cùng tải nhưng database bị tăng latency |
| Comparison | Phân tích khác biệt giữa treatment và control | p95 tăng, timeout tăng, pool wait tăng bao nhiêu |

## 2. Xác định câu hỏi và giả thuyết trước khi chạy

Control run phải phục vụ một câu hỏi kiểm thử cụ thể. Trước khi chuẩn bị môi trường, hãy viết rõ điều muốn biết và kết quả nào sẽ được dùng để kết luận.

Ví dụ giả thuyết:

> Khi chạy 100 request/giây với phân bố nghiệp vụ cố định và không inject fault, dịch vụ duy trì p95 dưới 250 ms, tỷ lệ lỗi dưới 0,1%, không có giao dịch mất hoặc trùng và queue không tăng liên tục.

Từ giả thuyết này, nhóm có thể xác định:

- Luồng nghiệp vụ được thử.
- Mức tải và thời gian quan sát.
- SLI và ngưỡng chấp nhận.
- Chỉ số tài nguyên và dependency cần theo dõi.
- Quy tắc xác minh dữ liệu.
- Điều kiện làm lần chạy không hợp lệ.
- Cách so sánh với treatment run.

### 2.1. Xác định mục tiêu đo được

Không dùng mục tiêu mơ hồ như “dịch vụ chạy bình thường”. Hãy chuyển thành các chỉ số có mẫu số, đơn vị và cửa sổ đo rõ ràng.

| Mục tiêu | Ví dụ chỉ số | Cách định nghĩa cần ghi |
|---|---|---|
| Khả dụng | Tỷ lệ request hợp lệ thành công | Request nào thuộc mẫu số, loại lỗi nào được tính |
| Độ trễ | p50, p95, p99 | Đo từ mốc nào đến mốc nào, phân đoạn theo luồng nào |
| Năng lực | Request/second, message/second | Số request phát, nhận và hoàn tất |
| Tài nguyên | CPU, bộ nhớ, I/O, connection pool | Đơn vị, cách lấy mẫu, giới hạn và host/instance |
| Hàng đợi | Queue depth, tuổi message lâu nhất | Partition/queue nào, điểm lấy mẫu và trạng thái ban đầu |
| Tính đúng đắn | Giao dịch thiếu, trùng, sai trạng thái | Khóa đối soát, invariant và nguồn dữ liệu chuẩn |
| Ổn định | Xu hướng tài nguyên và lỗi theo thời gian | Cửa sổ so sánh và thời lượng cần bao phủ |

Nếu SLO production là 99,9% trong 30 ngày, một control run ngắn không chứng minh được SLO tháng. Nó chỉ cung cấp bằng chứng rằng hệ thống đáp ứng tiêu chí trong điều kiện và cửa sổ đã thử. Cần ghi rõ giới hạn suy rộng của kết quả.

### 2.2. Chọn đơn vị quan sát và mẫu số

Các lần chạy chỉ so sánh được khi định nghĩa sự kiện nhất quán. Ví dụ, tỷ lệ lỗi nên tính trên số request hợp lệ đã được xác định trước; không thay mẫu số giữa control và treatment. Nếu một request bị từ chối do dữ liệu đầu vào sai, phải có quy tắc rõ về việc tính hoặc loại trừ.

Với hệ thống bất đồng bộ, cần phân biệt:

- Message được publish.
- Message được broker xác nhận.
- Message được consumer nhận.
- Message được xử lý thành công.
- Tác dụng phụ nghiệp vụ được ghi bền vững.

Nếu chỉ đo số message publish, nhóm có thể bỏ qua consumer backlog hoặc lỗi xử lý. Control run nên thu thập các mốc cần thiết để xác định throughput thực tế và độ trễ đầu-cuối.

## 3. Giữ điều kiện so sánh công bằng

Giá trị của control run phụ thuộc vào mức độ tương đồng với treatment run. Mục tiêu là giữ các điều kiện không liên quan đến giả thuyết càng ổn định càng tốt, để khác biệt quan sát được có thể gắn với biến thử nghiệm.

### 3.1. Những điều kiện cần giữ cố định

| Nhóm điều kiện | Thông tin cần ghi và giữ tương đương |
|---|---|
| Ứng dụng | Commit, build, runtime, feature flag, schema version |
| Cấu hình | Timeout, retry, pool size, circuit breaker, autoscaling |
| Hạ tầng | Loại host, CPU/memory limit, số replica, storage, vùng triển khai |
| Dependency | Phiên bản, topology, quota, connection limit và chính sách timeout |
| Dữ liệu | Snapshot, dung lượng, phân bố, cardinality, trạng thái cache |
| Tải | Tốc độ đến, concurrency, request mix, payload, burst và tác vụ nền |
| Quan sát | Metric, log, trace, sampling, nhãn và chu kỳ lấy mẫu |
| Thời gian | Warm-up, ramp-up, steady-state, thời lượng và cửa sổ phân tích |

Nếu treatment run cần thay đổi một cấu hình bảo vệ, hãy ghi rõ đó là biến độc lập của thí nghiệm. Các cấu hình còn lại nên giữ nguyên. Nếu nhiều biến cùng thay đổi, kết quả sẽ khó chỉ ra thay đổi nào tạo ra khác biệt.

### 3.2. Phân biệt biến độc lập, biến phụ thuộc và biến kiểm soát

- **Biến độc lập:** điều kiện nhóm chủ động thay đổi, ví dụ có hoặc không có fault injection.
- **Biến phụ thuộc:** kết quả được đo, ví dụ p95, error rate, queue age, số giao dịch trùng.
- **Biến kiểm soát:** điều kiện cần giữ tương đương, ví dụ build, request mix, dữ liệu, số replica và thời gian chạy.

Ví dụ thí nghiệm đánh giá ảnh hưởng của database latency:

| Loại biến | Giá trị |
|---|---|
| Độc lập | Latency database bình thường hoặc được inject thêm 200 ms |
| Phụ thuộc | p95 API, timeout rate, pool wait, throughput hoàn tất |
| Kiểm soát | Build, dữ liệu, 100 request/giây, request mix, số replica, thời lượng |
| Điều kiện an toàn | Môi trường thử nghiệm, ngưỡng dừng, injector có thể tắt |

Trong thiết kế này, control run không inject thêm latency; treatment run inject latency. Nếu đồng thời đổi request mix hoặc tăng số replica, nhóm không thể quy khác biệt cho riêng latency.

### 3.3. Giữ topology và tài nguyên ổn định

Kiểm tra vị trí workload, số replica, autoscaling và giới hạn tài nguyên trước mỗi lần chạy. Nếu control run chạy trên host nhàn rỗi còn treatment run chạy trên host đang tranh chấp CPU, kết quả không còn so sánh công bằng.

Nếu autoscaling là một phần của câu hỏi kiểm thử, hãy giữ chính sách autoscaling giống nhau ở cả hai lần chạy và ghi lại hành vi scale. Nếu mục tiêu là đo riêng năng lực ở số replica cố định, có thể tắt autoscaling trong môi trường thử nghiệm theo kế hoạch. Không thay đổi chính sách giữa hai lần chạy mà không coi đó là một biến thử nghiệm riêng.

### 3.4. Kiểm soát dữ liệu và cache

Dữ liệu nhỏ hoặc phân bố không đại diện có thể khiến control run đẹp hơn thực tế. Cần ghi:

- Số lượng bản ghi, dung lượng và phân bố dữ liệu.
- Cardinality, tỷ lệ dữ liệu nóng/lạnh và mức độ trùng lặp.
- Index, partition, schema và trạng thái migration.
- Cache warm hay cold và cách tạo trạng thái đó.
- Queue hoặc topic có backlog ban đầu hay không.
- Snapshot hoặc seed dùng để tái tạo dữ liệu.

Nếu treatment run bắt đầu với cache warm còn control run cache cold, latency có thể khác đáng kể dù không có fault. Có thể chọn một trong hai cách: chuẩn hóa cùng trạng thái trước từng lần chạy, hoặc thiết kế thí nghiệm riêng để đo ảnh hưởng của cache state. Không trộn hai điều kiện rồi diễn giải như một phép so sánh duy nhất.

## 4. Thiết kế hồ sơ tải cho control run

Control run cần tạo tải đại diện với hình dạng đủ rõ để có thể lặp lại. Không nên chỉ cấu hình một con số request/giây rồi bỏ qua concurrency, request mix, payload và tác vụ nền.

### 4.1. Mô tả workload

Một hồ sơ tải tối thiểu nên nêu:

- Tốc độ request hoặc message đến theo thời gian.
- Số client hoặc mức concurrency.
- Tỷ lệ các luồng nghiệp vụ đọc/ghi.
- Kích thước payload và phân bố dữ liệu.
- Think time hoặc khoảng nghỉ nếu mô hình client cần.
- Tác vụ nền chạy cùng lúc.
- Thời gian warm-up, ramp-up, steady-state và recovery.
- Mức tải thực tế bộ tạo tải đã phát và dịch vụ đã nhận.

Ví dụ hồ sơ:

| Giai đoạn | Tốc độ mục tiêu | Thời lượng | Mục đích |
|---|---:|---:|---|
| Warm-up | 20 request/giây | 10 phút | Nạp cache và tạo kết nối |
| Baseline thấp | 50 request/giây | 15 phút | Quan sát mức tải thông thường |
| Ramp-up | Tăng từ 50 lên 100 | 10 phút | Kiểm tra quá trình tăng tải |
| Steady-state | 100 request/giây | 60 phút | Thu thập số liệu đối chứng chính |
| Giảm tải | 20 request/giây | 10 phút | Quan sát queue và tài nguyên trở về mức nền |

Đây là ví dụ minh họa. Thay các con số bằng dữ liệu telemetry, dự báo hoặc yêu cầu năng lực của dịch vụ. Nếu mục tiêu thí nghiệm chỉ là một cửa sổ steady-state, hãy ghi rõ các giai đoạn khác chỉ để chuẩn bị hoặc phục hồi, không gộp vào cửa sổ phân tích.

### 4.2. Chọn mô hình phát tải

**Open workload** phát request theo tốc độ đến đã định, tương đối độc lập với thời gian phản hồi. Mô hình này hữu ích khi cần giữ traffic ở mức cố định ngay cả khi dịch vụ chậm.

**Closed workload** dùng số lượng client hoặc virtual user cố định; client thường gửi yêu cầu tiếp theo sau khi yêu cầu trước hoàn tất. Khi dịch vụ chậm, tốc độ request có thể tự giảm.

Control run và treatment run cần dùng cùng mô hình tải. Nếu dùng closed workload, ghi rõ số client, think time và tốc độ thực tế; đừng chỉ báo tốc độ mục tiêu. Nếu dùng open workload, theo dõi bộ tạo tải để xác nhận nó không bị nghẽn và thực sự phát đủ request.

### 4.3. Xác minh bộ tạo tải không trở thành nút thắt

Máy phát tải cũng là một thành phần của thí nghiệm. Theo dõi CPU, bộ nhớ, network, số socket và số request đang chờ trên máy phát. So sánh số request dự kiến, đã phát, dịch vụ nhận và hoàn tất.

Nếu bộ tạo tải chỉ phát được 70 request/giây dù cấu hình 100, control run không chứng minh được hệ thống xử lý 100 request/giây. Ghi rõ chênh lệch và xử lý năng lực máy phát trước khi dùng kết quả.

## 5. Chuẩn bị môi trường và trạng thái ban đầu

Trước khi bắt đầu control run, lập một bản ghi môi trường có thể tái tạo. Không cần mọi môi trường giống production tuyệt đối, nhưng các khác biệt phải được ghi để hiểu phạm vi kết luận.

### 5.1. Preflight trước lần chạy

- Xác nhận build và cấu hình đúng với kế hoạch.
- Kiểm tra health và readiness của service, host và dependency.
- Xác nhận đủ capacity cho hồ sơ tải.
- Kiểm tra quota, giới hạn kết nối và giới hạn tài nguyên.
- Kiểm tra dữ liệu đầu vào và snapshot.
- Đưa queue về trạng thái ban đầu theo quy tắc đã định.
- Chuẩn hóa cache state.
- Xác minh dashboard, log, trace và đồng bộ thời gian.
- Kiểm tra bộ tạo tải và kết nối mạng.
- Xác nhận điều kiện dừng và người có quyền dừng.

Preflight phải được lưu như bằng chứng. Nếu một dependency đã có lỗi hoặc telemetry bị mất trước khi chạy, không nên ghi kết quả đó là control run hợp lệ.

### 5.2. Ghi nhận baseline trước tải

Trước khi phát tải, ghi lại trạng thái nền:

- CPU, memory, disk I/O và network.
- Số process, replica và connection.
- Queue depth và tuổi message lâu nhất.
- Dependency latency và error rate.
- Cache hit/miss và trạng thái replication.
- Error rate và latency của probe nghiệp vụ.
- Các cảnh báo hoặc sự kiện hạ tầng đang mở.

Trạng thái nền giúp nhận ra hệ thống đã có vấn đề trước khi bắt đầu. Nó cũng giúp phân biệt biến động do warm-up với hành vi steady-state.

### 5.3. Làm sạch và tái tạo trạng thái

Nếu mỗi lần chạy cần bắt đầu từ cùng một dữ liệu, dùng snapshot hoặc quy trình reset đã kiểm chứng. Ghi rõ dữ liệu nào được tạo mới, dữ liệu nào được giữ lại và cách xử lý kết quả của lần chạy trước.

Không xóa dữ liệu dùng chung hoặc dữ liệu ngoài phạm vi thử nghiệm. Chỉ dùng tài khoản và tập dữ liệu được phép. Nếu không thể reset hoàn toàn, hãy đo và ghi trạng thái ban đầu để đánh giá ảnh hưởng của khác biệt.

## 6. Quy trình chạy control run

### Bước 1: Đăng ký run ID và cấu hình

Tạo mã lần chạy duy nhất. Ghi build, cấu hình, topology, snapshot, hồ sơ tải, cửa sổ đo và người vận hành. Run ID cần xuất hiện trong log, trace hoặc nhãn metric nếu hệ thống hỗ trợ.

### Bước 2: Hoàn tất preflight

Kiểm tra môi trường, dependency, dữ liệu, cache, queue, telemetry và máy phát tải. Nếu một điều kiện bắt buộc không đạt, hoãn chạy và ghi lý do.

### Bước 3: Ghi trạng thái nền

Thu thập metric trước khi phát tải. Lưu ảnh chụp hoặc truy vấn dữ liệu theo run ID và timestamp để có thể đối chiếu sau này.

### Bước 4: Warm-up

Phát tải warm-up theo kế hoạch. Giai đoạn này giúp cache, connection pool, JIT hoặc autoscaling đạt trạng thái dự kiến. Đánh dấu rõ cửa sổ warm-up và không gộp vào steady-state nếu mục tiêu là đo hiệu năng ổn định.

### Bước 5: Phát tải đối chứng

Chạy workload đã định mà không inject fault mục tiêu. Giữ nguyên request mix, payload, concurrency và tác vụ nền. Không thay đổi cấu hình giữa chừng trừ khi dừng lần chạy và ghi rõ lý do.

### Bước 6: Quan sát steady-state

Thu thập SLI, tài nguyên, dependency và dữ liệu nghiệp vụ trong cửa sổ đã chọn. Ghi các sự kiện ngoài dự kiến, thay đổi hạ tầng hoặc cảnh báo xuất hiện.

### Bước 7: Giảm tải và theo dõi phục hồi

Giảm tải theo kế hoạch, quan sát queue, connection pool và tài nguyên trở về mức nền. Xác minh không có backlog hoặc tác vụ chưa hoàn tất bị bỏ sót.

### Bước 8: Đóng lần chạy và lưu bằng chứng

Ghi thời điểm kết thúc, tổng số request phát/nhận/hoàn tất, lỗi, dữ liệu đối soát và artifact. Tính các chỉ số theo đúng định nghĩa đã thống nhất.

~~~mermaid
flowchart TD
    A["Chốt giả thuyết và SLI/SLO"] --> B["Chuẩn hóa môi trường, dữ liệu, cấu hình"]
    B --> C["Preflight và baseline nền"]
    C --> D["Warm-up"]
    D --> E["Chạy workload không inject fault"]
    E --> F["Đo steady-state và xác minh dữ liệu"]
    F --> G["Giảm tải và kiểm tra trạng thái"]
    G --> H["Lưu bằng chứng và đánh giá tính hợp lệ"]
    H --> I["Dùng làm đối chứng cho treatment run"]
~~~

## 7. Thu thập và phân tích số liệu đối chứng

### 7.1. Các nhóm chỉ số cần lưu

| Nhóm | Chỉ số | Cách sử dụng |
|---|---|---|
| SLI | Availability, error rate, p50/p95/p99 | Mô tả chất lượng phục vụ trong control |
| Throughput | Request/s, message/s, completed transactions/s | Xác nhận tải thực tế và năng lực xử lý |
| Tài nguyên | CPU, memory, GC, I/O, network | Nhận diện saturation hoặc xu hướng tích lũy |
| Pool | Connection, thread, worker, file descriptor | Xác định mức sử dụng và thời gian chờ |
| Queue | Depth, oldest age, arrival/processing rate | Xác định backlog có ổn định không |
| Dependency | Latency, timeout, quota, error rate | Xác nhận dependency khỏe trong control |
| Data | Missing, duplicate, invariant violation, reconciliation | Xác nhận kết quả nghiệp vụ đúng |
| Generator | CPU, memory, network, sent/completed count | Loại trừ máy phát tải thành nút thắt |

Thu thập cùng một tập chỉ số ở control và treatment. Nếu treatment thiếu trace hoặc metric mà control có, so sánh sẽ bị lệch. Nếu thay đổi sampling rate hoặc dashboard giữa các lần chạy, phải ghi nhận vì nó có thể làm thay đổi số liệu quan sát.

### 7.2. Dùng percentile và cửa sổ thời gian

Trung bình có thể che khuất nhóm request chậm. Hãy lưu p50, p95 và p99 cùng histogram hoặc dữ liệu phân bố khi có thể. Dùng cùng cách tính percentile và cùng cửa sổ phân tích ở mọi lần chạy.

Không so sánh p95 toàn bộ 60 phút của control với p95 chỉ trong 5 phút cao điểm của treatment. Hãy phân tích theo các cửa sổ tương ứng, đồng thời giữ riêng các giai đoạn warm-up, ramp-up, steady-state và recovery.

### 7.3. So sánh theo tỷ lệ và độ chênh

Có thể tính chênh lệch tuyệt đối:

\[
\Delta X = X_{\text{treatment}} - X_{\text{control}}
\]

Và chênh lệch tương đối khi giá trị control khác 0:

\[
\Delta X_{\%} =
\frac{X_{\text{treatment}} - X_{\text{control}}}
{X_{\text{control}}}
\times 100\%
\]

Ví dụ, p95 control là 200 ms và p95 treatment là 320 ms:

- Chênh lệch tuyệt đối: 120 ms.
- Chênh lệch tương đối: 60%.

Với error rate, throughput hoặc số giao dịch lỗi, cần báo cả số tuyệt đối và mẫu số. Nếu control có 0 lỗi, không chia để tạo phần trăm tăng vô hạn; hãy báo số lỗi treatment, số request và khoảng quan sát.

### 7.4. Ví dụ bảng so sánh

Giả sử control và treatment dùng cùng build, dữ liệu và hồ sơ tải 100 request/giây. Treatment inject thêm latency vào database.

| Chỉ số | Control không fault | Treatment có fault | Chênh lệch |
|---|---:|---:|---:|
| Request hoàn tất/giây | 99,8 | 92,0 | -7,8 |
| API p95 | 210 ms | 480 ms | +270 ms |
| API p99 | 350 ms | 1.100 ms | +750 ms |
| Error/timeout rate | 0,02% | 1,4% | +1,38 điểm % |
| Connection pool wait p95 | 4 ms | 85 ms | +81 ms |
| Queue oldest age | 0,8 giây | 18 giây | +17,2 giây |
| Giao dịch trùng | 0 | 0 | Không đổi |

Đây là số liệu minh họa, không phải ngưỡng chuẩn. Kết quả cho thấy fault làm latency và lỗi tăng, throughput giảm và queue tồn đọng nhiều hơn. Nếu treatment có circuit breaker, nhóm cần so sánh thêm hành vi của breaker, tỷ lệ fallback và khả năng phục vụ các luồng độc lập.

## 8. Kiểm tra tính ổn định và khả năng lặp lại

Một control run đơn lẻ có thể bị ảnh hưởng bởi nhiễu ngẫu nhiên. Hãy chạy lặp lại trong điều kiện tương đương để hiểu vùng biến động bình thường.

### 8.1. Lặp lại lần chạy

Số lần lặp phụ thuộc mức biến động, chi phí chạy và độ hiếm của sự kiện. Với một workload ổn định, có thể bắt đầu bằng vài lần chạy đối chứng rồi xem mức dao động giữa các lần. Nếu số liệu thay đổi lớn, tìm nguyên nhân trước khi kết luận treatment gây ra khác biệt.

Ghi riêng từng run ID. Không gộp dữ liệu từ nhiều lần chạy nếu cấu hình, dữ liệu, host hoặc thời gian quan sát khác nhau mà không có phương pháp chuẩn hóa.

### 8.2. Thứ tự chạy và hiện tượng drift

Nếu luôn chạy control trước rồi treatment sau, hệ thống có thể thay đổi theo thời gian do cache, tác vụ nền, nhiệt độ host, quota hoặc hoạt động của nhóm khác. Với môi trường có thể kiểm soát, cân nhắc đổi thứ tự chạy giữa các cặp hoặc xen kẽ control và treatment. Mỗi lần vẫn cần khôi phục cùng trạng thái ban đầu.

Nếu không thể đổi thứ tự, hãy ghi nhận yếu tố thời gian và dùng control run gần thời điểm treatment nhất có thể. Tránh dùng baseline cũ khi phiên bản, topology hoặc dữ liệu đã thay đổi đáng kể.

### 8.3. Phân biệt biến động bình thường với thay đổi có ý nghĩa

Xem phân bố và xu hướng giữa các lần control. Ví dụ p95 có thể dao động trong khoảng 190–220 ms khi tải và môi trường tương đương. Treatment ở 215 ms có thể nằm trong vùng biến động bình thường; treatment ở 480 ms cần điều tra thêm.

Không chỉ nhìn một giá trị tổng hợp. Hãy xem time series, số mẫu, lưu lượng, lỗi theo từng luồng và các sự kiện hạ tầng. Nếu cần kết luận thống kê, chọn phương pháp phù hợp với phân bố và số lượng mẫu; không tự suy ra ý nghĩa thống kê từ một cặp số.

### 8.4. Khi nào baseline cần được tạo lại?

Tạo control run mới khi có thay đổi đáng kể như:

- Build hoặc runtime thay đổi.
- Cấu hình timeout, retry, pool hoặc autoscaling thay đổi.
- Topology, số replica hoặc loại host thay đổi.
- Schema, dữ liệu hoặc phân bố request thay đổi.
- Dependency hoặc quota thay đổi.
- Công cụ tạo tải hoặc pipeline telemetry thay đổi.

Baseline cần có phiên bản và thời điểm. Không dùng một baseline cũ như chuẩn cố định cho một hệ thống đã thay đổi.

## 9. Xác minh dữ liệu trong control run

Control run là cơ hội xác lập mức đúng đắn thông thường của nghiệp vụ trước khi thêm fault. Cần xác minh dữ liệu chứ không chỉ đo latency.

### 9.1. Chọn invariant nghiệp vụ

Ví dụ:

- Một request tạo đơn hàng có một kết quả cuối cùng theo idempotency key.
- Một payment ID không có hai lần ghi nhận thanh toán.
- Số lượng tồn kho không âm nếu nghiệp vụ không cho phép.
- Tổng tiền ở chi tiết và tổng đơn khớp theo quy tắc làm tròn.
- Message đã xác nhận được xử lý theo semantics đã định.
- Dữ liệu đọc lại đáp ứng consistency contract.

Ghi quy tắc và truy vấn hoặc công cụ đối soát có thể lặp lại. Control run nếu đã phát sinh duplicate hoặc missing record thì không thể dùng làm bằng chứng “không có fault” cho treatment.

### 9.2. Dữ liệu thử nghiệm và tính tái lập

Dùng ID duy nhất cho từng lần chạy hoặc từng giao dịch. Ghi seed nếu dữ liệu được sinh ngẫu nhiên. Nếu dùng dữ liệu cố định, ghi snapshot và phiên bản. Có cách dọn dẹp hoặc tái tạo trạng thái mà không tác động dữ liệu ngoài phạm vi.

Với hệ thống bất đồng bộ, chờ đến khi các tác vụ trong phạm vi hoàn tất hoặc ghi rõ phần còn pending. Không coi số lượng message đã publish là số lượng nghiệp vụ đã hoàn thành.

### 9.3. Kiểm tra sự kiện ngoài dự kiến

Nếu control run xuất hiện lỗi nền, hãy xác định:

- Lỗi có thuộc luồng đang đo không?
- Nó có vượt ngưỡng SLI/SLO hoặc ảnh hưởng kết quả nghiệp vụ không?
- Nguyên nhân có liên quan đến môi trường dùng chung hay tác vụ nền không?
- Có đủ dữ liệu để phân biệt lỗi nền với lỗi do workload không?
- Lần chạy còn hợp lệ làm đối chứng hay cần đánh dấu inconclusive?

Không xóa các lỗi khỏi dữ liệu chỉ để baseline trông đẹp. Nếu có quy tắc loại trừ sự kiện đã được công bố trước, áp dụng nhất quán và lưu cả dữ liệu thô lẫn dữ liệu sau loại trừ.

## 10. Điều kiện để chấp nhận hoặc loại control run

Không phải lần chạy không inject fault nào cũng là một control hợp lệ. Nhóm cần tiêu chí đánh giá chất lượng lần chạy.

| Trạng thái | Điều kiện ví dụ | Cách xử lý |
|---|---|---|
| Valid control | Môi trường, build, tải và dữ liệu đúng; telemetry đầy đủ; không có sự kiện gây nhiễu trọng yếu | Đưa vào baseline và so sánh |
| Valid with caveat | Có biến động nhỏ đã ghi nhận nhưng không làm sai mục tiêu đo | Giữ kết quả kèm giới hạn |
| Invalid | Máy phát tải nghẽn, sai cấu hình, dependency đã lỗi, dữ liệu đầu vào sai hoặc telemetry mất trọng yếu | Không dùng làm control chính; khắc phục và chạy lại |
| Inconclusive | Có sự kiện ngoài dự kiến nhưng chưa đủ bằng chứng xác định mức ảnh hưởng | Giữ artifact, điều tra và quyết định chạy lại |

### 10.1. Các điều kiện làm lần chạy không hợp lệ

- Build hoặc cấu hình không khớp kế hoạch.
- Tải thực tế lệch đáng kể so với hồ sơ đã định.
- Máy phát tải bị saturation hoặc mất kết nối.
- Dependency có incident hoặc thay đổi ngoài kế hoạch.
- Cache, queue hoặc dữ liệu ban đầu khác điều kiện yêu cầu.
- Có tác vụ nền bất thường làm thay đổi tải.
- Telemetry thiếu ở cửa sổ đo chính.
- Đồng hồ lệch khiến không thể nối timeline.
- Người vận hành thay đổi cấu hình giữa lần chạy mà không ghi nhận.

### 10.2. Điều kiện dừng an toàn

Control run cũng cần giới hạn an toàn. Dừng hoặc hủy lần chạy nếu:

- Lưu lượng vượt phạm vi được phép.
- Error rate hoặc latency vượt ngưỡng dừng đã định.
- Tài nguyên tiến gần giới hạn nguy hiểm.
- Có nguy cơ ảnh hưởng hệ thống dùng chung hoặc người dùng thật.
- Dữ liệu thử nghiệm có dấu hiệu sai lệch hoặc lan ra ngoài phạm vi.
- Mất telemetry khiến không thể giám sát an toàn.
- Bộ tạo tải hoặc công cụ điều phối không còn kiểm soát được.

Ghi lại lý do dừng, thời điểm và trạng thái cuối. Một lần chạy bị dừng vẫn là bằng chứng hữu ích, nhưng không nên tính như một control hoàn chỉnh nếu cửa sổ đo chưa đạt yêu cầu.

## 11. Control run trong thiết kế thí nghiệm fault injection

### 11.1. So sánh cặp control/treatment

Một thiết kế dễ diễn giải là tạo các cặp lần chạy:

| Thuộc tính | Control | Treatment |
|---|---|---|
| Build và cấu hình | Cùng phiên bản | Cùng phiên bản |
| Dữ liệu và trạng thái đầu | Cùng snapshot hoặc seed | Cùng snapshot hoặc seed |
| Workload | Cùng request mix và tốc độ | Cùng request mix và tốc độ |
| Dependency | Không inject fault | Inject fault đã chọn |
| Thời lượng | Cùng cửa sổ đo | Cùng cửa sổ đo hoặc ghi rõ khác biệt |
| Mục tiêu | Đo hành vi bình thường | Đo tác động và cơ chế bảo vệ |

Nếu treatment kiểm tra một cơ chế bảo vệ mới, chỉ thay đổi cấu hình đó theo thiết kế và ghi rõ. Có thể cần ba nhóm: control không fault với cấu hình hiện tại, treatment có fault với cấu hình hiện tại, và treatment có fault với cấu hình bảo vệ mới. Thiết kế này giúp phân biệt tác động của fault với lợi ích của cơ chế bảo vệ.

### 11.2. Ví dụ: đánh giá circuit breaker

Giả sử nhóm muốn biết circuit breaker có hạn chế tác động khi API định giá bên ngoài bị chậm hay không.

- **Control A:** API định giá hoạt động bình thường, circuit breaker bật theo cấu hình dự kiến, tải 80 request/giây.
- **Treatment B:** cùng điều kiện nhưng inject latency vào API định giá.
- **Treatment C (nếu cần):** cùng fault và tải, nhưng thay đổi cấu hình circuit breaker theo giả thuyết đang đánh giá.

Đo p95/p99, timeout rate, số lần gọi dependency, số request fallback, throughput của luồng độc lập, queue và kết quả nghiệp vụ. Nếu circuit breaker giảm số cuộc gọi đến dependency nhưng làm tỷ lệ fallback sai tăng, không thể kết luận cơ chế đã cải thiện toàn diện độ tin cậy.

### 11.3. Kiểm tra phục hồi sau khi bỏ fault

Sau treatment, bỏ fault và tiếp tục quan sát. Có thể dùng một control window sau fault để xem hệ thống trở lại vùng baseline hay không. Ghi thời điểm injector dừng, thời điểm dependency khỏe lại, thời điểm circuit breaker đóng, thời điểm backlog giảm và thời điểm SLI trở về ngưỡng.

Không giả định trạng thái phục hồi giống control run ban đầu. Retry queue, cache, connection pool hoặc dữ liệu pending có thể khiến hệ thống tiếp tục khác baseline một thời gian.

## 12. Mẫu đặc tả control run

Mẫu sau giúp ghi lại một lần chạy đối chứng. Thay placeholder bằng giá trị thực của dịch vụ:

~~~yaml
experiment:
  id: "<experiment-id>"
  service: "<service-name>"
  question: "<câu hỏi cần kiểm chứng>"
  hypothesis: "<giả thuyết có thể đo>"
  run_id: "<unique-run-id>"
  run_type: "control"
  fault_injection: "none"

application:
  build: "<commit-or-version>"
  runtime: "<runtime-version>"
  config_version: "<config-reference>"
  feature_flags: "<flag-state>"
  schema_version: "<schema-version>"

environment:
  topology: "<host, replica, zone, region>"
  resource_limits: "<cpu, memory, storage>"
  dependency_versions: "<database, cache, broker, external API>"
  autoscaling_policy: "<policy and limits>"

data:
  snapshot_or_seed: "<snapshot-id-or-seed>"
  record_volume: "<record count and size>"
  distribution: "<data profile>"
  cache_state: "warm | cold | controlled"
  initial_queue_state: "<depth and oldest age>"

workload:
  model: "open | closed"
  arrival_rate: "<requests per second>"
  concurrency: "<number>"
  request_mix: "<business flow ratios>"
  payload_profile: "<payload size and distribution>"
  background_jobs: "<jobs enabled and schedule>"

observation:
  warmup: "<duration>"
  ramp_up: "<steps and duration>"
  steady_state: "<duration>"
  recovery_window: "<duration>"
  sampling_interval: "<interval>"
  sli_definitions: "<numerator, denominator, thresholds>"

acceptance:
  load_deviation_limit: "<allowed deviation>"
  telemetry_completeness: "<required coverage>"
  data_invariants: ["<invariant>"]
  stop_conditions: ["<condition>"]

results:
  sent_requests: "<count>"
  received_requests: "<count>"
  completed_requests: "<count>"
  error_rate: "<value>"
  latency_p95_p99: "<values>"
  throughput: "<value>"
  resource_summary: "<summary>"
  reconciliation: "<pass/fail and evidence>"
  run_validity: "valid | valid_with_caveat | invalid | inconclusive"
~~~

Nếu dùng mẫu cho treatment run, tạo bản ghi riêng với cùng trường kiểm soát và bổ sung **fault_injection** gồm loại fault, cường độ, thời điểm, thời lượng và phạm vi. Không sửa bản ghi control để biến nó thành treatment; mỗi run cần ID và artifact riêng.

## 13. Những sai lầm thường gặp

- **Chỉ chạy một control ngắn:** không thấy tác vụ định kỳ hoặc xu hướng tài nguyên. Chọn thời lượng theo chu kỳ và rủi ro cần quan sát.
- **Dùng tải mục tiêu thay cho tải thực tế:** bộ tạo tải có thể không phát đủ request. Ghi số request phát, nhận và hoàn tất.
- **Không chuẩn hóa cache và dữ liệu:** khác biệt ban đầu làm sai lệch latency và throughput. Dùng cùng snapshot hoặc quy trình chuẩn hóa.
- **Đổi nhiều biến cùng lúc:** không biết biến nào tạo ra thay đổi. Xác định biến độc lập và giữ các biến kiểm soát.
- **So sánh hai cửa sổ không tương đương:** treatment đo peak nhưng control đo steady-state. Dùng cùng cửa sổ và cùng cách phân đoạn.
- **Bỏ qua máy phát tải:** nhầm giới hạn của generator với giới hạn dịch vụ. Theo dõi tài nguyên và số request thực tế.
- **Loại lỗi nền khỏi dữ liệu:** baseline trông tốt giả tạo. Ghi lỗi thô và áp dụng quy tắc loại trừ đã định trước.
- **Dùng baseline cũ sau thay đổi lớn:** môi trường không còn tương đương. Tạo baseline mới khi build, topology hoặc workload thay đổi đáng kể.
- **Không lặp lại lần chạy:** một kết quả có thể bị ảnh hưởng bởi nhiễu. Đánh giá mức dao động giữa nhiều run.
- **Không kiểm tra dữ liệu:** chỉ số latency tốt nhưng nghiệp vụ có thể mất hoặc tạo trùng bản ghi. Luôn đối soát invariant.

## 14. Checklist xác nhận control run hợp lệ

- [ ] Câu hỏi thí nghiệm và giả thuyết được viết trước khi chạy.
- [ ] Control run không inject fault mục tiêu và mọi sự kiện nền được ghi nhận.
- [ ] Build, cấu hình, topology và dependency đúng với kế hoạch.
- [ ] Dữ liệu, cache, queue và trạng thái ban đầu được chuẩn hóa.
- [ ] Hồ sơ tải gồm tốc độ, concurrency, request mix và payload.
- [ ] Máy phát tải đủ năng lực và số request thực tế đã được xác minh.
- [ ] Warm-up, steady-state và recovery window được phân tách.
- [ ] SLI, mẫu số, percentile và cửa sổ đo nhất quán.
- [ ] Metric, log, trace và timestamp đầy đủ trong cửa sổ phân tích.
- [ ] Giao dịch và invariant dữ liệu được đối soát.
- [ ] Điều kiện dừng và giới hạn an toàn được xác định.
- [ ] Run ID, cấu hình, snapshot và artifact được lưu.
- [ ] Các biến kiểm soát tương đương với treatment run.
- [ ] Lần chạy được phân loại valid, valid with caveat, invalid hoặc inconclusive.

Control run là mốc để hiểu hành vi bình thường của dịch vụ trong một điều kiện được mô tả rõ. Khi giữ nhất quán build, cấu hình, dữ liệu, workload và cách đo; xác minh máy phát tải; đối soát kết quả nghiệp vụ; và lặp lại đủ lần để hiểu biến động, nhóm có thể dùng baseline đáng tin cậy để đánh giá tác động của fault injection và hiệu quả của cơ chế bảo vệ.
