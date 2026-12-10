# Xác định trạng thái ổn định bằng chỉ số có thể quan sát

## Mục tiêu

Trong một thí nghiệm kiểm thử độ tin cậy, hệ thống thường không đạt trạng thái đại diện ngay khi bắt đầu chạy. Ứng dụng cần khởi động, cache cần được làm nóng, worker cần nhận việc, kết nối cần được thiết lập và hàng đợi có thể cần thời gian để đạt nhịp xử lý bình thường. Nếu đo ngay từ đầu, kết quả có thể phản ánh quá trình khởi động thay vì hành vi ổn định của hệ thống.

Ngược lại, một hệ thống trông có vẻ ổn định trong vài phút vẫn có thể đang tích lũy rủi ro: bộ nhớ tăng dần, queue backlog lớn lên, replica lag kéo dài hoặc p99 latency xấu đi. Vì vậy, cần xác định trạng thái ổn định bằng các chỉ số có thể quan sát và các điều kiện được đặt trước khi chạy thí nghiệm.

Bài học này thuộc chương **Thiết kế thí nghiệm** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn:

- Phân biệt khởi động, warm-up, trạng thái ổn định, suy giảm và phục hồi.
- Chọn chỉ số phản ánh cả kết quả nghiệp vụ lẫn tình trạng tài nguyên.
- Xác định điều kiện vào và rời trạng thái ổn định bằng cửa sổ đo, ngưỡng và xu hướng.
- Thiết kế baseline và workload để kết quả có thể so sánh.
- Phát hiện suy giảm tích lũy trong kiểm thử chạy dài hạn.
- Dùng telemetry làm bằng chứng trong fault injection, failover và kiểm tra phục hồi.

## 1. Trạng thái ổn định có ý nghĩa gì?

Trong kiểm thử độ tin cậy, trạng thái ổn định (steady state) là khoảng thời gian hệ thống vận hành dưới điều kiện đã xác định, khi các chỉ số quan trọng dao động trong phạm vi dự kiến và không có xu hướng suy giảm ngoài giới hạn chấp nhận.

Ổn định không có nghĩa mọi giá trị đều đứng yên. CPU, latency, số request và queue depth luôn biến động theo tải. Điều cần xác định là mức dao động đó có nằm trong biên hợp lý hay không, và các chỉ số có giữ được hành vi dự kiến theo thời gian hay không.

Ví dụ, một API nhận tải đều có thể có:

- Throughput dao động quanh mức tải mục tiêu.
- p95 latency dao động trong một dải hẹp.
- Error ratio thấp và không tăng theo thời gian.
- CPU và bộ nhớ thay đổi theo tải nhưng không tăng liên tục.
- Số kết nối và thread pool không tiến dần tới giới hạn.
- Queue backlog không tăng kéo dài; tốc độ xử lý gần cân bằng tốc độ đưa việc vào.

Một hệ thống có CPU ổn định ở mức 95% chưa chắc đã ở trạng thái ổn định tốt. Nó có thể đang hoạt động sát giới hạn, không còn capacity để hấp thụ burst hoặc chịu lỗi. Tương tự, một queue depth giữ nguyên ở mức rất cao có thể là trạng thái cân bằng nhưng không đáp ứng deadline nghiệp vụ.

Do đó, cần phân biệt:

- **Steady state về vận hành:** các chỉ số ít thay đổi ngoài dao động thông thường.
- **Steady state đạt yêu cầu:** hệ thống vừa ổn định vừa đáp ứng các ngưỡng SLI/SLO và giới hạn tài nguyên đã xác định.
- **Degraded steady state:** hệ thống đã ổn định ở chế độ suy giảm, ví dụ chỉ xử lý một phần chức năng hoặc latency cao hơn mục tiêu. Trạng thái này hữu ích để phân tích nhưng không được xem là đạt SLO nếu các ngưỡng không được đáp ứng.

Một thí nghiệm cần nêu rõ nó đang tìm trạng thái ổn định nào. Không nên kết luận hệ thống khỏe chỉ vì đồ thị đã phẳng.

## 2. Phân biệt các giai đoạn trong một lần chạy

Một lần chạy kiểm thử thường trải qua nhiều giai đoạn. Mỗi giai đoạn trả lời một câu hỏi khác nhau và cần được đánh dấu trong dữ liệu.

~~~text
Khởi động
   |
   v
Warm-up
   |
   v
Đánh giá điều kiện ổn định
   |
   v
Steady state / Baseline
   |
   +----> Fault injection
   |          |
   |          v
   |       Degraded state
   |          |
   |          v
   |       Loại bỏ fault
   |          |
   |          v
   +------> Recovery
              |
              v
        Steady state mới
~~~

### Khởi động (startup)

Đây là giai đoạn tiến trình và hạ tầng bắt đầu hoạt động: container được tạo, ứng dụng nạp cấu hình, kết nối tới dependency, worker đăng ký consumer và health check được thực hiện.

Các chỉ số có thể biến động mạnh trong giai đoạn này. Không nên gộp startup vào cửa sổ đo steady state nếu mục tiêu của phép thử là đánh giá năng lực xử lý khi hệ thống đã sẵn sàng. Tuy nhiên, nếu yêu cầu nghiệp vụ có mục tiêu thời gian khởi động hoặc phục hồi, startup phải được đo như một chỉ số riêng.

### Warm-up

Warm-up là giai đoạn hệ thống tiếp nhận workload ban đầu để đưa các thành phần vào điều kiện vận hành đại diện. Ví dụ:

- Cache được lấp đầy.
- JIT compilation và các đường code thường dùng được thực thi.
- Connection pool được tạo đủ kết nối cần thiết.
- Database buffer pool và index có hoạt động truy cập đại diện.
- Worker xử lý một số task để loại bỏ chi phí khởi tạo ban đầu.
- Autoscaling hoàn thành việc thêm capacity nếu kịch bản yêu cầu.

Warm-up không có thời lượng cố định cho mọi hệ thống. Có thể dùng một khoảng thời gian tối thiểu, nhưng nên xác nhận bằng chỉ số: cache hit ratio đã đạt dải dự kiến, số instance đã ổn định, connection pool không còn tăng nhanh và throughput/latency không còn thay đổi chỉ do khởi động.

### Steady-state measurement

Đây là cửa sổ dùng để đánh giá hệ thống dưới điều kiện workload đã định. Các chỉ số được thu thập liên tục và so sánh với tiêu chí ổn định cùng ngưỡng đạt/rớt.

Cửa sổ đo phải đủ dài để quan sát được dao động bình thường, các chu kỳ xử lý và số lượng sự kiện cần thiết. Một vài điểm dữ liệu không đủ để đại diện cho p95/p99 hoặc tỷ lệ lỗi có ý nghĩa.

### Fault và degraded state

Khi fault được kích hoạt, hệ thống có thể rời trạng thái bình thường. Cần đánh dấu chính xác thời điểm bắt đầu, phạm vi và cường độ fault. Đo riêng mức suy giảm giúp xác định fault đã tác động tới thành phần nào và ảnh hưởng ra sao tới người dùng.

Một trạng thái suy giảm cũng có thể ổn định về mặt số liệu. Ví dụ, sau khi mất một worker, throughput giảm và backlog tăng đều. Đồ thị có thể trông mượt nhưng hệ thống đang không đáp ứng yêu cầu.

### Recovery

Sau khi fault được gỡ hoặc failover hoàn tất, hệ thống cần thời gian để phục hồi. Có thể phải khởi động lại thành phần, thiết lập kết nối, đồng bộ dữ liệu, xử lý backlog hoặc đóng circuit breaker.

Recovery chỉ hoàn tất khi các điều kiện phục vụ và dữ liệu được xác minh. Việc tiến trình báo healthy hoặc fault injection tool báo đã dừng không đủ để kết luận phục hồi thành công.

## 3. Chọn chỉ số để quan sát trạng thái ổn định

Không có một metric đơn lẻ nào chứng minh hệ thống ổn định. Nên kết hợp chỉ số kết quả nghiệp vụ, hiệu năng, tài nguyên, hàng đợi, dependency và tính đúng đắn dữ liệu.

### Chỉ số kết quả dịch vụ

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Success ratio | Tỷ lệ request hoặc tác vụ đạt kết quả được định nghĩa | Tỷ lệ giảm hoặc biến động theo thời gian |
| Error ratio | Tỷ lệ sự kiện xấu trên tổng sự kiện đủ điều kiện | Tăng đột ngột hoặc tăng dần |
| Throughput | Số request/task hoàn tất trong một đơn vị thời gian | Thấp hơn tải mục tiêu hoặc giảm dù đầu vào không đổi |
| p50/p95/p99 latency | Phân phối thời gian hoàn tất | Tail latency tăng trong khi trung bình ít đổi |
| Timeout rate | Tỷ lệ thao tác không hoàn tất trong deadline | Tăng theo thời gian hoặc tập trung ở dependency |
| Journey completion | Tỷ lệ hành trình người dùng đạt kết quả cuối | Request vẫn thành công nhưng journey thất bại |

Nên đo cả số lượng sự kiện và tỷ lệ. Khi traffic rất thấp, một error ratio có thể dao động mạnh do chỉ có vài request; khi traffic tăng, tỷ lệ có thể trông nhỏ dù số lỗi tuyệt đối rất lớn. Diễn giải cần có cả mẫu số và số sự kiện xấu.

### Chỉ số tài nguyên và saturation

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| CPU utilization | Tải xử lý có nằm trong năng lực dự kiến và còn headroom không? |
| Memory / heap | Bộ nhớ có tăng dần sau warm-up hoặc không trở về mức nền sau chu kỳ không? |
| Garbage collection | Pause và tần suất GC có làm tăng tail latency không? |
| Connection pool | Số kết nối đang dùng, chờ và timeout có tiến gần giới hạn không? |
| Thread/worker | Số luồng bận và hàng đợi chờ có tăng kéo dài không? |
| File descriptor / socket | Tài nguyên hệ điều hành có tăng hoặc gần giới hạn không? |
| Disk I/O | Latency, queue depth và throughput lưu trữ có thay đổi bất thường không? |
| Network | Packet loss, retransmission, bandwidth và connection reset có tăng không? |

Utilization cần được diễn giải cùng saturation và hiệu năng. CPU thấp có thể do hệ thống bị chặn ở database hoặc network; CPU cao có thể bình thường nếu throughput đạt mục tiêu và vẫn còn headroom. Không nên đặt một ngưỡng CPU duy nhất để đại diện cho mọi loại dịch vụ.

### Chỉ số hàng đợi và xử lý nền

Đối với kiến trúc bất đồng bộ, cần theo dõi:

- Queue depth hoặc số task đang chờ.
- Tuổi của message/task cũ nhất.
- Enqueue rate và completion rate.
- Retry rate và số task vào dead-letter queue.
- Số worker hoạt động và mức sử dụng worker.
- Thời gian chờ trước khi task bắt đầu.
- Thời gian drain backlog sau khi tải hoặc fault kết thúc.

Queue depth không tăng không nhất thiết là tốt. Nếu queue đã ở mức cao nhưng tốc độ enqueue và completion bằng nhau, backlog có thể không còn tăng nhưng người dùng vẫn phải chờ quá lâu. Vì vậy, queue age và end-to-end task latency thường quan trọng không kém số lượng message.

### Chỉ số dependency và dữ liệu

Với mỗi dependency quan trọng, đo:

- Success/error ratio và latency.
- Timeout, retry và connection failure.
- Circuit breaker state.
- Replication lag hoặc độ trễ đồng bộ.
- Tỷ lệ response không hợp lệ.
- Số lần validation hoặc invariant check thất bại.
- Số giao dịch chưa rõ kết quả hoặc cần reconciliation.

Một hệ thống có thể đạt throughput mục tiêu nhưng đang đọc dữ liệu cũ hoặc tạo tác dụng nghiệp vụ trùng. Tính đúng đắn dữ liệu cần được xem là một phần của trạng thái dịch vụ.

## 4. Xác định tiêu chí steady state trước khi chạy

Không nên nhìn đồ thị sau khi chạy rồi chọn một khoảng trông có vẻ phẳng. Tiêu chí phải được xác định trước, dựa trên mục tiêu nghiệp vụ và đặc tính hệ thống.

Một định nghĩa có thể gồm:

1. Workload đã đạt mức mục tiêu và duy trì trong phạm vi cho phép.
2. Success ratio và latency đáp ứng ngưỡng đã định.
3. Throughput phù hợp với lượng công việc được đưa vào.
4. Các chỉ số tài nguyên không có xu hướng tăng hoặc tiến sát giới hạn.
5. Queue backlog và queue age nằm trong dải chấp nhận.
6. Dependency không có dấu hiệu suy giảm ngoài phạm vi.
7. Dữ liệu đo đầy đủ, không có khoảng mất telemetry làm sai kết luận.
8. Các điều kiện trên giữ được trong một số cửa sổ liên tiếp và đủ thời gian quan sát.

### Bảng ví dụ tiêu chí

Các con số sau chỉ minh họa cách định nghĩa, cần được điều chỉnh theo hệ thống và SLO thực tế.

| Nhóm | Điều kiện ví dụ | Cách xác minh |
|---|---|---|
| Workload | Tải đạt 400 request/giây, dao động trong ±5% | Metric từ load generator và gateway |
| Thành công | Success ratio ít nhất 99,9% | Đếm good events và eligible events |
| Latency | p95 không quá 500 ms, p99 không quá 1 giây | Histogram theo cửa sổ |
| Throughput | Completion rate theo kịp tốc độ đầu vào | So sánh request/task nhận và hoàn tất |
| Bộ nhớ | Không có xu hướng tăng liên tục sau warm-up | Time series và slope theo cửa sổ |
| Queue | Backlog không tăng kéo dài; queue age dưới deadline | Queue metrics |
| Capacity | CPU, pool và worker còn headroom theo ngưỡng đã chọn | Saturation metrics |
| Telemetry | Không có khoảng mất dữ liệu trọng yếu | Kiểm tra scrape, event count và pipeline |

Tiêu chí phải phản ánh cả giới hạn cứng và biến động bình thường. Một giá trị p99 có thể dao động vì số lượng mẫu nhỏ; vì vậy, cần xác định tối thiểu bao nhiêu quan sát trước khi đánh giá percentile. Với workload thấp, có thể cần kéo dài cửa sổ hoặc dùng phép đo khác phù hợp hơn.

### Dùng nhiều điều kiện thay vì một metric

Ví dụ, CPU ổn định và throughput ổn định nhưng queue age tăng là dấu hiệu hệ thống chưa đạt steady state có ích. Ngược lại, bộ nhớ tăng nhẹ trong warm-up rồi ổn định, trong khi latency và queue đáp ứng mục tiêu, có thể là hành vi bình thường.

Một điều kiện tổng hợp nên có cả:

- Ngưỡng hiệu năng và chất lượng dịch vụ.
- Giới hạn tài nguyên.
- Điều kiện về xu hướng theo thời gian.
- Thời lượng duy trì.
- Điều kiện về tính đầy đủ của dữ liệu đo.

## 5. Dùng cửa sổ thời gian và xu hướng để xác định ổn định

Một metric tại một thời điểm chỉ là snapshot. Để xác định trạng thái, cần xem chuỗi quan sát theo thời gian.

### Cửa sổ đo

Cửa sổ đo là khoảng thời gian dùng để tổng hợp một nhóm quan sát, ví dụ 1 phút, 5 phút hoặc 15 phút. Lựa chọn cửa sổ phụ thuộc vào:

- Tần suất sự kiện.
- Độ trễ phản ứng cần quan sát.
- Chu kỳ workload.
- Mức độ nhiễu tự nhiên của metric.
- Thời lượng tổng thể của thí nghiệm.

Cửa sổ quá ngắn dễ phản ứng với nhiễu và tạo cảnh báo giả. Cửa sổ quá dài có thể che mất một đợt suy giảm ngắn nhưng nghiêm trọng. Có thể dùng cửa sổ ngắn để phát hiện nhanh và cửa sổ dài để đánh giá xu hướng.

Với request latency, dùng histogram và tính phân vị trên số lượng mẫu đủ lớn. Với task hoàn tất chậm, cần cửa sổ hoặc cohort đủ dài để task có thời gian đi đến trạng thái cuối. Không nên tính task chưa đến deadline là thất bại.

### Biên độ và độ biến động

Có thể quan sát các đại lượng như:

- Trung bình hoặc median theo cửa sổ.
- p95/p99 theo cửa sổ.
- Min/max để phát hiện spike, nhưng không dùng riêng min/max làm tiêu chí.
- Độ lệch chuẩn hoặc khoảng phân vị.
- Tỷ lệ sự kiện nằm trong ngưỡng.
- Số cửa sổ liên tiếp đạt điều kiện.

Không phải metric nào cũng có phân phối đối xứng. Latency thường lệch phải; median và percentile thường dễ diễn giải hơn trung bình và độ lệch chuẩn. Cần chọn thống kê phù hợp với bản chất dữ liệu.

### Xu hướng (trend)

Xu hướng giúp phát hiện suy giảm tích lũy. Ví dụ:

- Memory tăng thêm một lượng nhỏ mỗi 10 phút.
- Queue age tăng đều dù throughput không đổi.
- Replication lag ngày càng lớn.
- Retry rate tăng theo từng giai đoạn.
- p99 latency tăng trong khi p50 gần như không đổi.

Có thể dùng slope của chuỗi metric theo cửa sổ, so sánh đầu và cuối giai đoạn hoặc quan sát đường xu hướng. Điều quan trọng là xác định trước mức tăng nào đáng kể trong thời lượng thử. Một đường gần phẳng trong 10 phút không chứng minh memory không rò rỉ trong 8 giờ.

### Nhiều cửa sổ liên tiếp

Để tránh chuyển trạng thái chỉ vì một cửa sổ tình cờ đạt ngưỡng, có thể yêu cầu điều kiện được đáp ứng trong N cửa sổ liên tiếp và trong một thời lượng tối thiểu.

Ví dụ minh họa: hệ thống chỉ được đánh dấu steady state sau khi workload nằm trong dải mục tiêu, SLI đạt ngưỡng và các chỉ số backlog/tài nguyên đáp ứng điều kiện trong 5 cửa sổ liên tiếp, mỗi cửa sổ 1 phút. Con số này chỉ phù hợp nếu workload và tần suất sự kiện cho phép; bài chạy dài hạn có thể cần cửa sổ lớn hơn.

Dùng hysteresis để tránh trạng thái bật/tắt liên tục: điều kiện vào steady state có thể chặt hơn điều kiện giữ trạng thái, hoặc ngược lại tùy mục tiêu. Khi một ngưỡng bị vi phạm nghiêm trọng, hệ thống phải rời trạng thái ngay; không nên chờ đủ nhiều cửa sổ nếu có nguy cơ an toàn hoặc dữ liệu.

## 6. Phân biệt ổn định với cân bằng tải không đạt yêu cầu

Một hệ thống có thể đạt cân bằng nhưng không đáp ứng mục tiêu.

Ví dụ, workload tạo 500 task mỗi phút, worker chỉ hoàn tất 400 task mỗi phút. Queue tăng 100 task mỗi phút. Sau một thời gian, completion rate giữ ổn định ở 400 task/phút và CPU cũng ổn định. Các metric này có thể tạo cảm giác ổn định, nhưng backlog đang tăng đều và task sẽ quá deadline.

Một ví dụ khác: sau khi mất một replica, hệ thống tiếp tục hoạt động với p99 latency 4 giây trong khi SLO yêu cầu dưới 1 giây. Độ trễ có thể ổn định ở 4 giây, nhưng đây là degraded steady state và không đạt mục tiêu.

Do đó, luôn kiểm tra hai câu hỏi riêng:

1. Các chỉ số có ổn định theo thời gian không?
2. Giá trị của các chỉ số có nằm trong phạm vi chấp nhận được không?

Cần xem cả đầu vào và đầu ra. Nếu load generator không tạo đủ tải, throughput thấp và latency tốt không chứng minh năng lực xử lý. Nếu queue depth ổn định vì hệ thống đã từ chối phần lớn request, đó cũng không phải kết quả đạt.

### Cân bằng hàng đợi

Với một queue đơn giản:

\[
\Delta B = \text{Enqueue rate} - \text{Completion rate}
\]

Trong đó \(B\) là backlog. Nếu enqueue rate lớn hơn completion rate trong thời gian kéo dài, backlog tăng. Nếu completion rate lớn hơn enqueue rate, backlog giảm. Khi hai tốc độ gần nhau, backlog có thể ổn định, nhưng vẫn cần kiểm tra queue age và deadline.

Một queue depth không đổi có thể vẫn chứa các task rất cũ nếu hệ thống xử lý task mới trước task cũ hoặc một partition bị kẹt. Hãy theo dõi tuổi task theo phân vị, task cũ nhất và tiến độ từng partition khi cần.

## 7. Thiết kế baseline và workload đại diện

Baseline là phép đo tham chiếu trong điều kiện bình thường, dùng để so sánh với các giai đoạn fault hoặc thay đổi cấu hình.

Một baseline đáng tin cần ghi:

- Phiên bản ứng dụng và cấu hình.
- Topology và số lượng instance.
- Loại dữ liệu và kích thước dataset.
- Workload, concurrency, tỷ lệ đọc/ghi và phân phối request.
- Thời gian warm-up và cửa sổ đo.
- SLI và chỉ số tài nguyên.
- Số lần chạy và độ biến động giữa các lần.

### Workload phải đại diện

Tải tổng thể giống nhau không có nghĩa workload giống nhau. Hai bài test đều 400 request/giây có thể khác đáng kể nếu một bài chỉ đọc cache và bài kia ghi database, phát event, gọi payment và cập nhật tồn kho.

Hãy xem xét:

- Phân bố endpoint và loại giao dịch.
- Payload nhỏ/lớn và kích thước dữ liệu.
- Tỷ lệ cache hit/miss.
- Độ lệch phân bố tenant hoặc partition.
- Mức concurrency và thời gian suy nghĩ của người dùng.
- Burst, spike và khoảng tải thấp.
- Task nền, batch và lịch tác vụ định kỳ.
- Tỷ lệ lỗi đầu vào hoặc retry vốn có trong workload.

Nếu workload được tổng hợp từ dữ liệu vận hành, chỉ dùng dữ liệu đã loại thông tin nhạy cảm và tuân theo chính sách dữ liệu. Ghi lại cách biến đổi để người khác có thể tạo lại tập tải.

### Baseline trước và sau thay đổi

Khi so sánh cấu hình hoặc phiên bản:

- Giữ cùng workload, dữ liệu và môi trường nếu có thể.
- Chạy baseline trong điều kiện tương đương.
- Thay đổi một yếu tố chính hoặc ghi rõ mọi yếu tố thay đổi.
- Lặp lại đủ số lần để hiểu biến động tự nhiên.
- So sánh phân phối và xu hướng, không chỉ một điểm trung bình.
- Ghi lại khác biệt khiến kết quả không thể so sánh trực tiếp.

Nếu thay đổi số instance, CPU limit và retry policy cùng lúc, không thể dễ dàng quy kết hiệu quả cho một yếu tố riêng. Cần thiết kế thí nghiệm để giảm confounding hoặc ghi rõ giới hạn suy luận.

## 8. Xác định trạng thái ổn định trong kiểm thử chạy dài hạn

Soak test hoặc endurance test nhằm phát hiện vấn đề tích lũy theo thời gian. Trạng thái ổn định trong bài chạy dài hạn cần được đánh giá qua nhiều chu kỳ, không chỉ qua một cửa sổ ngắn.

### Các dấu hiệu suy giảm tích lũy

- Heap hoặc RSS tăng liên tục sau mỗi chu kỳ tải.
- Connection pool không giải phóng kết nối.
- Số thread, file descriptor hoặc socket tăng dần.
- Queue age và backlog tăng dù tải đầu vào không đổi.
- Log hoặc file tạm tăng nhanh hơn tốc độ dọn dẹp.
- Cache eviction hoặc miss rate thay đổi bất thường.
- Replication lag không trở về baseline sau burst.
- p99 latency tăng trong khi p50 không đổi.
- Task retry và dead-letter tăng theo thời gian.

Không phải mọi xu hướng tăng đều là lỗi. Cache có thể tăng đến giới hạn rồi ổn định; heap có thể dao động theo garbage collection; số lượng dữ liệu lưu trữ có thể tăng theo workload. Cần so sánh với thiết kế và giới hạn tài nguyên, đồng thời kiểm tra xem xu hướng có tiếp tục sau khi tải giữ nguyên hay không.

### Chọn thời lượng

Thời lượng soak test cần dựa trên:

- Tốc độ tích lũy của vấn đề muốn phát hiện.
- Chu kỳ tác vụ định kỳ.
- Tần suất backup, compaction, rotation hoặc cleanup.
- Tốc độ tăng dữ liệu.
- Thời gian cần để queue hoặc cache đạt trạng thái đại diện.
- Rủi ro và chi phí của môi trường thử.

Nếu một tác vụ chạy mỗi ngày, bài test 2 giờ không bao phủ tác vụ đó. Nếu cần đánh giá hành vi sau nhiều lần rotate log hoặc backup, hãy chạy đủ chu kỳ hoặc thiết kế kịch bản chuyên biệt. Ghi rõ các chu kỳ chưa được bao phủ.

### Theo dõi theo từng cửa sổ

Có thể chia bài chạy 8 giờ thành các cửa sổ 15 phút để so sánh:

- Throughput và success ratio.
- p95/p99 latency.
- Memory sau warm-up và sau GC.
- Queue age và completion rate.
- Connection pool và số thread.
- Replication lag.
- Retry và dead-letter count.

So sánh từng cửa sổ giúp thấy xu hướng. Tuy nhiên, cửa sổ 15 phút có thể che spike ngắn; nên giữ dữ liệu độ phân giải cao hơn cho điều tra và dùng cửa sổ tổng hợp cho đánh giá dài hạn.

## 9. Xác định steady state trong fault injection và failover

Khi thử lỗi, mục tiêu không phải luôn giữ steady state bình thường. Cần biết hệ thống chuyển qua các trạng thái nào và tiêu chí nào xác định mỗi chuyển đổi.

Một thí nghiệm có thể có:

1. Baseline steady state trước fault.
2. Fault onset khi lỗi được kích hoạt.
3. Detection khi hệ thống nhận biết hoặc nghi ngờ lỗi.
4. Degraded operation trong lúc fallback hoặc failover.
5. Recovery sau khi dependency hoặc node phục hồi.
6. Steady state mới khi workload và chỉ số đã ổn định trở lại.

### Đánh dấu sự kiện

Ghi timestamp có cùng chuẩn thời gian cho:

- Bắt đầu phát tải.
- Kết thúc warm-up.
- Bắt đầu cửa sổ baseline.
- Bắt đầu và kết thúc fault.
- Thời điểm phát hiện lỗi.
- Thời điểm quyết định failover.
- Thời điểm traffic chuyển sang node/vùng mới.
- Thời điểm giao dịch nghiệp vụ đầu tiên thành công sau chuyển đổi.
- Thời điểm backlog trở lại mức chấp nhận.
- Thời điểm các SLI trở lại ngưỡng.

Nếu đồng hồ giữa các hệ thống lệch nhau, timeline có thể sai. Dùng nguồn timestamp phù hợp, ghi nhận clock skew và ưu tiên duration đo bằng monotonic clock trong từng tiến trình.

### Tiêu chí phục hồi

Không nên định nghĩa recovery là “pod đã chạy” hoặc “health check đã xanh”. Cần kiểm tra:

- Request hợp lệ hoàn thành với tỷ lệ và latency đạt ngưỡng.
- Task mới được tiếp nhận và task cũ được xử lý.
- Queue backlog và queue age giảm về mức chấp nhận.
- Replica hoặc dữ liệu đã đồng bộ theo chính sách.
- Không có giao dịch trùng, mất hoặc trạng thái chưa rõ vượt giới hạn.
- Circuit breaker, connection pool và worker trở lại trạng thái hoạt động bình thường.
- Hành trình nghiệp vụ thực hiện được từ đầu đến cuối.

Recovery time có thể gồm thời gian phát hiện, chuyển đổi, kết nối lại, đồng bộ và drain backlog. Cần nêu rõ mốc bắt đầu/kết thúc theo định nghĩa RTO của hệ thống.

### Degraded steady state

Một hệ thống có thể duy trì trạng thái ổn định khi một node bị mất, nhưng capacity giảm. Hãy ghi rõ:

- Chức năng nào còn hoạt động.
- Chức năng nào bị giới hạn hoặc tạm dừng.
- SLI nào vẫn đạt và SLI nào không đạt.
- Capacity còn lại có đủ cho tải hiện tại không.
- Thời gian có thể duy trì chế độ suy giảm.
- Điều kiện để phục hồi hoặc kích hoạt thêm capacity.

Điều này giúp phân biệt “hệ thống không sụp đổ” với “hệ thống đáp ứng cam kết”.

## 10. Thiết kế quy trình xác định trạng thái bằng chỉ số

Một quy trình thực tế có thể triển khai theo các bước sau:

### Bước 1: Chọn mục tiêu và SLI

Xác định hành trình hoặc tác vụ cần bảo vệ. Chọn các chỉ số về thành công, latency, throughput, tài nguyên, backlog và tính đúng đắn dữ liệu.

### Bước 2: Đặt workload và điều kiện môi trường

Ghi cấu hình, dữ liệu, tải mục tiêu, tỷ lệ đọc/ghi, concurrency, thời lượng và các chu kỳ cần bao phủ.

### Bước 3: Định nghĩa warm-up

Xác định điều kiện kết thúc warm-up bằng tín hiệu có thể quan sát, ví dụ cache hit ratio đạt dải mục tiêu, instance đã sẵn sàng và connection pool không còn tăng nhanh.

### Bước 4: Định nghĩa điều kiện vào steady state

Đặt ngưỡng cho SLI, throughput, tài nguyên và backlog. Chọn cửa sổ đo, số cửa sổ liên tiếp và thời lượng tối thiểu.

### Bước 5: Thu thập baseline

Chạy workload không có fault. Xác nhận telemetry đầy đủ và các chỉ số đạt điều kiện. Lưu snapshot cấu hình và dữ liệu.

### Bước 6: Quan sát fault hoặc thay đổi

Đánh dấu chính xác sự kiện. Theo dõi metric ở độ phân giải đủ để thấy thời điểm suy giảm và sự khác biệt giữa các nhánh dependency.

### Bước 7: Đánh giá recovery

Gỡ fault hoặc thực hiện failover theo kịch bản. Kiểm tra SLI, dữ liệu, backlog và hành trình nghiệp vụ.

### Bước 8: Kết luận theo bằng chứng

Ghi thời gian từng trạng thái, tiêu chí đạt/rớt, mức biến động, các giả định và giới hạn. Không gộp toàn bộ thời gian chạy thành một tỷ lệ duy nhất nếu các giai đoạn có mục tiêu khác nhau.

## 11. Ví dụ: xác định steady state của API và worker

Giả sử một dịch vụ xử lý đơn có API đồng bộ và worker nền. Thí nghiệm muốn xác định trạng thái ổn định ở tải đại diện trước khi gây lỗi database.

### Điều kiện thử

- Tải tạo đơn: 300 request hợp lệ/giây.
- Worker nhận các task xác nhận và gửi event.
- Warm-up: tối thiểu 10 phút, sau đó đánh giá theo điều kiện chỉ số.
- Cửa sổ steady-state: 5 phút.
- Fault: tăng latency database trong một khoảng thời gian có kiểm soát.
- Recovery: gỡ fault và quan sát đến khi SLI cùng backlog trở lại ngưỡng.

Các giá trị chỉ minh họa cách thiết kế, cần được điều chỉnh theo workload và SLO thật.

### Điều kiện vào steady state

| Chỉ số | Điều kiện ví dụ |
|---|---|
| Workload | 300 request/giây, dao động không quá ±5% |
| API success ratio | Ít nhất 99,9% |
| API p95 latency | Không quá 500 ms |
| API p99 latency | Không quá 1 giây |
| Worker completion rate | Theo kịp tốc độ task được tạo |
| Queue age | Task cũ nhất dưới 30 giây |
| Memory | Không có xu hướng tăng liên tục qua các cửa sổ |
| Connection pool | Không có thời gian chờ kéo dài hoặc cạn pool |
| Telemetry | Metric và event đầy đủ trong toàn cửa sổ |

Chỉ đánh dấu steady state khi tất cả điều kiện quan trọng được đáp ứng trong các cửa sổ liên tiếp theo kế hoạch. Nếu API đạt latency nhưng queue age tăng, chưa thể xem toàn bộ hành trình đạt steady state.

### Quan sát khi database chậm

Trong fault window, nhóm ghi nhận:

- Database query p95/p99 tăng.
- Connection pool wait tăng.
- API p99 tăng và timeout rate bắt đầu tăng.
- Worker completion rate giảm.
- Queue age tăng dù API vẫn tiếp nhận một phần request.

Điều này cho thấy fault đã lan từ database tới cả API và worker. Nếu chỉ nhìn CPU của ứng dụng, nhóm có thể bỏ sót nguyên nhân vì ứng dụng đang chờ I/O.

### Quan sát phục hồi

Sau khi gỡ fault:

- Query latency trở về baseline.
- Connection pool wait giảm.
- API success ratio và p95/p99 đạt ngưỡng.
- Worker completion rate vượt enqueue rate trong một khoảng để drain backlog.
- Queue age trở lại dưới ngưỡng.
- Các đơn thử được đối soát, không trùng hoặc mất.

Mốc phục hồi chỉ được ghi khi các điều kiện nghiệp vụ và vận hành đã đạt. Nếu API đã bình thường nhưng queue vẫn chứa task quá hạn, hành trình chưa hoàn toàn phục hồi.

## 12. Kiểm tra chất lượng dữ liệu đo

Một hệ thống có thể trông ổn định vì pipeline telemetry bị mất dữ liệu. Trước khi kết luận, cần xác minh chất lượng phép đo.

Các câu hỏi cần trả lời:

- Load generator có gửi đủ lượng tải dự kiến không?
- Số request ở generator, gateway và ứng dụng có chênh lệch không?
- Metric scrape có khoảng trống hoặc reset counter không?
- Histogram có đủ bucket và số mẫu không?
- Log có bị sampling hoặc drop trong giai đoạn quá tải không?
- Trace sampling có làm mất các request lỗi hiếm không?
- Event task có bị trùng hoặc đến muộn không?
- Timestamp giữa các nguồn có đồng bộ đủ để dựng timeline không?
- Dashboard có tổng hợp đúng theo instance, vùng và loại request không?

### Metric counter và rate

Counter thường tăng liên tục và có thể reset khi tiến trình khởi động lại. Khi tính rate, cần xử lý reset đúng cách và tránh diễn giải một lần reset như throughput âm hoặc mất dữ liệu. So sánh số lượng ở nhiều điểm trong pipeline giúp phát hiện request bị rơi.

### Histogram và percentile

Để đánh giá p95/p99 toàn hệ thống, nên tổng hợp histogram bucket từ các instance rồi tính percentile trên tổng quan sát. Không lấy trung bình các percentile đã tính riêng từng instance vì cách đó có thể cho kết quả sai.

Khi traffic thấp, p99 có thể dựa trên rất ít quan sát. Ghi số mẫu và mức tin cậy; cân nhắc dùng cửa sổ dài hơn hoặc một chỉ số khác phù hợp.

### Log và trace

Metric cho xu hướng tổng hợp; log và trace giúp điều tra một request hoặc task cụ thể. Cần dùng correlation ID để liên kết các bước nhưng không đưa ID duy nhất vào label metric có cardinality cao.

Nếu log bị sampling, cần ghi rõ chính sách và không dùng số log mẫu làm mẫu số sự kiện. Dữ liệu metric hoặc event dùng để tính SLI cần có độ đầy đủ được kiểm tra riêng.

## 13. Những sai lầm thường gặp

**Đo ngay sau khi khởi động.** Cache, JIT, connection pool và autoscaling chưa ổn định. Tách startup và warm-up khỏi cửa sổ đo steady state, trừ khi mục tiêu chính là kiểm tra thời gian khởi động.

**Chọn warm-up chỉ bằng thời lượng cố định.** Mười phút có thể đủ cho một dịch vụ nhưng chưa đủ cho hệ thống có cache lớn hoặc task nền. Dùng tín hiệu quan sát được và thời lượng tối thiểu kết hợp.

**Dùng một metric duy nhất.** CPU ổn định không chứng minh hành trình hoàn tất. Kết hợp SLI, latency, throughput, saturation, backlog và tính đúng đắn dữ liệu.

**Nhầm trạng thái phẳng với trạng thái đạt.** Một hệ thống có thể ổn định ở error rate cao hoặc backlog lớn. Đánh giá độ ổn định và mức đáp ứng mục tiêu riêng biệt.

**Không theo dõi xu hướng dài hạn.** Memory hoặc replication lag có thể tăng chậm. So sánh các cửa sổ trong toàn bộ thời gian chạy.

**Dùng cửa sổ quá ngắn.** Percentile và error ratio có thể nhiễu do ít mẫu. Chọn cửa sổ theo tần suất sự kiện và số quan sát tối thiểu.

**Không đánh dấu thời điểm fault.** Không thể xác định chính xác latency và error bắt đầu thay đổi khi nào. Ghi event marker cho từng giai đoạn.

**Coi health check là bằng chứng phục hồi.** Node có thể healthy nhưng task chưa xử lý, dữ liệu chưa đồng bộ hoặc journey vẫn thất bại. Dùng giao dịch nghiệp vụ và đối soát.

**Bỏ qua chất lượng telemetry.** Khoảng mất metric hoặc log có thể tạo ra một đồ thị phẳng giả tạo. Kiểm tra completeness trước khi kết luận.

**So sánh hai lần chạy khác workload.** Khác dữ liệu, cache, concurrency hoặc cấu hình làm kết quả không tương đương. Ghi cấu hình và điều kiện để kiểm soát biến gây nhiễu.

## 14. Checklist xác định trạng thái ổn định

- [ ] Mục tiêu thí nghiệm và trạng thái cần đánh giá được định nghĩa.
- [ ] Startup, warm-up, steady state, degraded state và recovery được phân biệt.
- [ ] Workload, dữ liệu, cấu hình và môi trường được ghi lại.
- [ ] Baseline được thu thập trước khi gây fault hoặc thay đổi.
- [ ] SLI về success, error, latency và throughput được xác định.
- [ ] Tài nguyên, saturation, dependency và queue được theo dõi.
- [ ] Có ngưỡng, cửa sổ đo, số cửa sổ liên tiếp và thời lượng tối thiểu.
- [ ] Xu hướng tăng/giảm được kiểm tra trong bài chạy dài hạn.
- [ ] Degraded steady state được phân biệt với steady state đạt yêu cầu.
- [ ] Fault marker và timestamp cho từng giai đoạn được ghi nhận.
- [ ] Recovery được xác minh bằng hành trình nghiệp vụ, backlog và dữ liệu.
- [ ] Chất lượng telemetry, số mẫu và khoảng trống dữ liệu được kiểm tra.
- [ ] Kết luận nêu rõ phạm vi, điều kiện, giới hạn và bằng chứng.

Xác định trạng thái ổn định bằng chỉ số có thể quan sát giúp thí nghiệm đo đúng hành vi của hệ thống thay vì đo nhầm giai đoạn khởi động hoặc một trạng thái suy giảm kéo dài. Khi điều kiện steady state được định nghĩa trước, baseline có thể lặp lại và recovery được xác minh bằng cả SLI lẫn dữ liệu nghiệp vụ, nhóm có cơ sở rõ ràng để đánh giá độ tin cậy trong kiểm thử tải, chạy dài hạn và fault injection.
