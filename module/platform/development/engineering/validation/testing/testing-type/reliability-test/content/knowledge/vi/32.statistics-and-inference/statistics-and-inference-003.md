# Tần suất lỗi thay đổi theo tải, tuổi tiến trình hoặc điều kiện vận hành

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa tần suất lỗi bằng mẫu số phù hợp với loại workload và mức phơi nhiễm.
- Phân biệt thay đổi tỷ lệ lỗi thực sự với thay đổi số request, thời gian chạy hoặc thành phần tải.
- Phân tích lỗi theo mức tải, tuổi tiến trình và điều kiện vận hành bằng cách phân tầng và so sánh các cửa sổ tương đương.
- Dùng khoảng tin cậy và mô hình thống kê phù hợp để đánh giá mức độ bất định của tần suất lỗi.
- Nhận biết yếu tố gây nhiễu, tương tác và Simpson's paradox khi tổng hợp dữ liệu từ nhiều điều kiện.
- Thiết kế thử nghiệm lặp lại để xác minh xu hướng và liên hệ kết quả với SLI/SLO.

## 1. Tần suất lỗi cần được đặt trong ngữ cảnh phơi nhiễm

Một hệ thống có thể ghi nhận nhiều lỗi hơn khi tải tăng chỉ vì nó xử lý nhiều request hơn. Điều đó chưa đủ chứng minh xác suất một request thất bại đã tăng. Ngược lại, tổng số lỗi có thể không đổi trong khi lượng request giảm mạnh, khiến tỷ lệ lỗi thực tế xấu đi.

Ví dụ:

| Giai đoạn | Request | Request lỗi | Tỷ lệ lỗi |
| --- | ---: | ---: | ---: |
| Tải thấp | 10.000 | 20 | 0,20% |
| Tải cao | 100.000 | 150 | 0,15% |

Tổng số lỗi tăng từ 20 lên 150, nhưng tỷ lệ lỗi trên mỗi request lại giảm từ 0,20% xuống 0,15%. Nếu chỉ nhìn số lỗi tuyệt đối, ta có thể kết luận sai rằng chất lượng đã xấu đi.

Vì vậy, mọi phân tích tần suất lỗi cần xác định rõ:

- **Numerator (tử số):** số lỗi theo định nghĩa cụ thể.
- **Denominator (mẫu số):** số request, transaction, operation, giờ chạy, node-hour hoặc đơn vị phơi nhiễm phù hợp.
- **Observation window:** khoảng thời gian và điều kiện được đưa vào phép đo.
- **Population:** endpoint, phiên bản, instance, loại request hoặc nhóm người dùng được phân tích.

Tần suất lỗi không có một mẫu số dùng chung cho mọi câu hỏi. Lỗi request thường được đo trên số request hợp lệ; lỗi tiến trình có thể được đo trên process-hour hoặc instance-hour; lỗi phần cứng có thể được đo trên node-hour; lỗi giao dịch có thể được đo trên số giao dịch nghiệp vụ đã bắt đầu hoặc đã xác nhận.

## 2. Chọn đúng chỉ số và mẫu số

### 2.1 Tỷ lệ lỗi theo request

Với mỗi request có kết quả nhị phân thành công/thất bại, có thể tính:

\[
\text{Error rate} = \frac{\text{Số request lỗi}}{\text{Tổng request hợp lệ}} 
\]

Phải định nghĩa “request lỗi” theo hợp đồng. Timeout, HTTP `5xx`, kết quả nghiệp vụ sai và request bị từ chối do quá tải có thể cần được báo cáo riêng. Một response `2xx` không nhất thiết là thành công đúng nếu dữ liệu bị ghi trùng hoặc trạng thái nghiệp vụ sai.

### 2.2 Tỷ lệ lỗi theo thời gian phơi nhiễm

Một số sự kiện không gắn trực tiếp với từng request, chẳng hạn process crash, node restart hoặc memory exhaustion. Khi đó có thể dùng:

\[
\text{Failure rate} = \frac{\text{Số sự kiện lỗi}}{\text{Tổng thời gian phơi nhiễm}}
\]

Ví dụ: 4 process crash trong 2.000 process-hour tương ứng 2 crash trên 1.000 process-hour. Cần ghi rõ cách cộng thời gian khi nhiều instance chạy đồng thời và cách xử lý instance bị thay thế.

### 2.3 Tỷ lệ lỗi theo transaction hoặc operation

Một luồng nghiệp vụ có thể gồm nhiều HTTP request. Nếu người dùng thực hiện một lần checkout tạo ra 5 request, mẫu số 5 request không tương đương một checkout. Hãy đo cả request-level SLI và business-operation SLI nếu câu hỏi liên quan tới kết quả người dùng.

| Câu hỏi | Mẫu số phù hợp |
| --- | --- |
| API có trả lỗi không? | Request hợp lệ được gửi tới API. |
| Checkout có hoàn tất đúng không? | Số lần checkout hợp lệ đã bắt đầu. |
| Process có crash thường xuyên hơn khi chạy lâu không? | Process-hour hoặc instance-hour, có phân tầng theo tuổi process. |
| Node có gặp lỗi ổ đĩa không? | Node-hour hoặc device-hour theo phạm vi quan sát. |
| Consumer có xử lý message thất bại không? | Message được nhận hoặc được thử xử lý, phân biệt retry và xử lý cuối cùng. |

Không thay đổi mẫu số giữa các giai đoạn mà không ghi rõ. Nếu một phép đo tính timeout vào tử số nhưng loại request timeout khỏi mẫu số, tỷ lệ sẽ bị sai lệch.

## 3. Phân tích tần suất lỗi theo tải

### 3.1 Tải có thể làm thay đổi xác suất lỗi

Khi tải tăng, hệ thống có thể tiến gần giới hạn CPU, memory, connection pool, thread pool, queue hoặc dependency. Các cơ chế này làm latency tăng, timeout xuất hiện và retry khuếch đại tải. Tần suất lỗi có thể tăng đột ngột sau một ngưỡng thay vì tăng tuyến tính.

Nên chia tải thành các mức có ý nghĩa, ví dụ:

- Low: dưới mức tải nền đại diện.
- Normal: mức tải dự kiến trong vận hành thường ngày.
- High: mức đỉnh dự kiến hoặc mức tải kiểm tra capacity.
- Overload: vượt năng lực xử lý có chủ đích trong môi trường thử nghiệm.

Các ngưỡng phải dựa trên workload profile và SLO của dịch vụ. Ghi cả arrival rate, concurrency, payload mix, cache hit, request type và thời gian giữ tải. Hai bài test cùng RPS nhưng payload hoặc tỷ lệ ghi/đọc khác nhau có thể tạo áp lực rất khác.

### 3.2 Phân tầng theo tải trước khi tổng hợp

Đo tỷ lệ lỗi riêng trong từng mức tải giúp tránh việc trộn các giai đoạn không tương đương. Ví dụ, so sánh hai phiên bản bằng một tỷ lệ lỗi chung có thể sai nếu phiên bản A nhận phần lớn traffic nhẹ còn phiên bản B nhận nhiều traffic nặng.

Nên phân tích thêm theo:

- Endpoint hoặc loại operation.
- Payload size và tỷ lệ read/write.
- Cache hit/miss và độ nóng của key.
- Dependency được gọi và latency của dependency.
- Region, zone, node pool hoặc loại instance.
- Arrival rate và concurrency thực tế.

### 3.3 Tìm điểm thay đổi hành vi

Không chỉ so sánh low với high. Vẽ error rate theo tải và quan sát nơi đường cong bắt đầu tăng. Đối chiếu với CPU throttling, queue depth, pool wait, memory pressure và p95/p99. Nếu error rate tăng cùng queue depth nhưng CPU còn thấp, nút thắt có thể nằm ở dependency hoặc giới hạn kết nối.

Đừng kết luận tải là nguyên nhân chỉ vì hai biến cùng tăng. Có thể một thay đổi khác xảy ra cùng lúc, chẳng hạn deployment mới, cache lạnh hoặc database failover. Cần giữ các điều kiện khác tương đương hoặc thiết kế thử nghiệm có kiểm soát.

## 4. Phân tích theo tuổi tiến trình

### 4.1 Tuổi tiến trình là một biến độc lập cần theo dõi

Một process mới khởi động có thể có latency hoặc lỗi cao do JIT chưa warm, cache trống, connection pool đang tạo kết nối và dependency chưa ổn định. Process chạy lâu có thể ổn định hơn nhờ trạng thái warm, nhưng cũng có thể tích lũy memory leak, thread leak, file descriptor, stale connection hoặc backlog.

Không nên chỉ so sánh “trước restart” và “sau restart” bằng hai cửa sổ bất kỳ. Hãy ghi tuổi process theo thời điểm của từng request hoặc từng cửa sổ đo, ví dụ:

- 0–5 phút sau startup.
- 5–30 phút.
- 30 phút–4 giờ.
- Trên 4 giờ hoặc các mốc phù hợp với chu kỳ vận hành.

Đây chỉ là ví dụ phân nhóm. Chọn khoảng thời gian dựa trên warm-up, chu kỳ job, connection lifetime và thời gian suy giảm dự kiến.

### 4.2 Phân biệt tuổi process với trạng thái warm/cold

Tuổi process không hoàn toàn đại diện cho trạng thái cache, database hoặc node. Một process mới có thể dùng cache ngoài đã nóng; một process cũ có thể vừa bị cache eviction hoặc dependency restart. Vì vậy, cần ghi riêng:

- Process start time và thời gian kể từ startup.
- Cache size, hit ratio và eviction.
- Heap after GC, RSS, allocation rate và GC pause.
- Thread count, file descriptor và connection pool.
- Số lần restart, deployment revision và node placement.
- Queue depth, retry backlog và lịch chạy tác vụ nền.

Nếu error rate tăng theo tuổi process cùng với heap after GC hoặc số connection tăng, đó là tín hiệu để điều tra suy giảm tích lũy. Nếu lỗi chỉ tăng ngay sau startup rồi giảm khi cache warm, đó có thể là startup effect.

### 4.3 Dùng cửa sổ tương đương

So sánh process mới và process cũ trên cùng workload, payload, cấu hình và tài nguyên. Có thể chạy nhiều instance song song ở các trạng thái tuổi khác nhau hoặc lặp lại thử nghiệm theo thứ tự luân phiên. Ghi nhận sự khác biệt về node, phiên bản, cache và dependency để tránh quy kết nhầm cho tuổi process.

## 5. Phân tích theo điều kiện vận hành

Tần suất lỗi có thể thay đổi theo điều kiện mà không phải do tải hoặc tuổi process. Một số biến quan trọng:

| Điều kiện | Cơ chế có thể ảnh hưởng | Dữ liệu cần phân tầng |
| --- | --- | --- |
| Region/zone/node | Network path, phần cứng, topology và capacity khác nhau | Region, zone, node, instance type. |
| Phiên bản ứng dụng | Thay đổi code, runtime, dependency hoặc cấu hình | Release, image digest, config revision. |
| Database state | Failover, replica lag, connection saturation hoặc maintenance | Endpoint, role, replication lag, session count. |
| Network condition | Latency, packet loss, reset hoặc DNS change | Route, endpoint, error class, RTT. |
| Thời điểm và lịch vận hành | Batch job, backup, autoscaling, certificate rotation | Event timeline, job window, scale event. |
| Dữ liệu đầu vào | Payload lớn, key nóng, tenant lớn hoặc dữ liệu bất thường | Payload class, tenant cohort, key distribution. |
| Tài nguyên | CPU throttling, memory pressure, disk I/O hoặc file descriptor | Resource utilization và limit. |

Nên ghi các điều kiện này đồng bộ với cửa sổ lỗi. Nếu chỉ có tổng error rate theo ngày, khó xác định lỗi tập trung ở một zone trong 10 phút hay phân bố đều trên toàn hệ thống.

## 6. Khoảng tin cậy và mức độ bất định

Một tỷ lệ lỗi là ước lượng từ một mẫu quan sát. Khi số request ít, tỷ lệ quan sát có thể dao động mạnh. Cần báo cáo cả số lượng và khoảng tin cậy thay vì chỉ đưa một phần trăm.

### 6.1 Khoảng tin cậy cho tỷ lệ lỗi

Nếu mỗi request được xem là một phép thử Bernoulli độc lập với xác suất lỗi tương đối ổn định, tỷ lệ lỗi mẫu là:

\[
\hat{p} = \frac{x}{n}
\]

Trong đó `x` là số request lỗi và `n` là tổng request được quan sát. Có thể dùng khoảng tin cậy Wilson hoặc phương pháp nhị thức chính xác, đặc biệt khi tỷ lệ lỗi nhỏ hoặc số lỗi ít. Khoảng Wald đơn giản dựa trên xấp xỉ chuẩn có thể cho kết quả kém khi `x` nhỏ hoặc gần 0.

Ví dụ, 2 lỗi trong 100 request cho tỷ lệ quan sát 2%, nhưng độ bất định còn lớn. 200 lỗi trong 10.000 request cũng là 2%, nhưng khoảng tin cậy hẹp hơn vì có nhiều quan sát hơn. Hai con số phần trăm bằng nhau không có nghĩa bằng nhau về độ chắc chắn.

### 6.2 Không thấy lỗi không có nghĩa xác suất bằng 0

Nếu quan sát `n` request độc lập và không có lỗi, quy tắc gần đúng “3/n” cho cận trên 95% của xác suất lỗi trong điều kiện mô hình nhị thức đơn giản:

\[
p_{upper} \approx \frac{3}{n}
\]

Ví dụ, không có lỗi trong 3.000 request chỉ hỗ trợ cận trên xấp xỉ 0,1% ở mức tin cậy 95% theo quy tắc này; nó không chứng minh tỷ lệ lỗi bằng 0. Quy tắc chỉ là xấp xỉ và giả định các phép thử độc lập, cùng điều kiện và xác suất lỗi ổn định. Request trong cùng một đợt sự cố thường có tương quan, nên số quan sát độc lập hiệu dụng có thể thấp hơn số request.

### 6.3 Khoảng tin cậy cho tần suất theo thời gian

Với sự kiện hiếm theo thời gian, có thể mô hình hóa số sự kiện bằng phân bố Poisson trong một khoảng phơi nhiễm nếu giả định phù hợp. Báo cáo số sự kiện và tổng process-hour/node-hour cùng khoảng tin cậy cho rate. Nếu lỗi tập trung theo burst hoặc có overdispersion, mô hình Poisson đơn giản có thể đánh giá thấp độ bất định.

Không nên dùng cùng một công thức cho request-level probability và crash-per-hour rate mà không kiểm tra giả định của mô hình.

## 7. So sánh các nhóm và tránh yếu tố gây nhiễu

### 7.1 So sánh tỷ lệ với cùng định nghĩa

Khi so sánh hai giai đoạn, cần thống nhất định nghĩa lỗi, mẫu số, population và observation window. Ví dụ, nếu phiên bản mới xử lý thêm loại request trước đây không được tính vào mẫu số, error rate tổng thể có thể thay đổi dù hành vi từng endpoint không đổi.

Nên báo cáo:

- Tử số và mẫu số của từng nhóm.
- Tỷ lệ lỗi và khoảng tin cậy.
- Thời lượng và điều kiện tải.
- Cơ cấu request theo endpoint/operation.
- Các thay đổi deployment, topology và dependency.

### 7.2 Simpson's paradox

Simpson's paradox xảy ra khi xu hướng trong từng nhóm có thể khác với xu hướng sau khi gộp nhóm, thường do tỷ trọng các nhóm thay đổi.

Ví dụ minh họa:

| Phiên bản | Tải nhẹ | Tỷ lệ lỗi tải nhẹ | Tải nặng | Tỷ lệ lỗi tải nặng |
| --- | ---: | ---: | ---: | ---: |
| A | 9.000 request | 1% | 1.000 request | 10% |
| B | 1.000 request | 0,5% | 9.000 request | 8% |

Trong cả tải nhẹ và tải nặng, B có tỷ lệ lỗi thấp hơn A. Nhưng tỷ lệ tổng có thể bị ảnh hưởng bởi việc B nhận nhiều request tải nặng hơn. Vì vậy, cần phân tầng theo mức tải hoặc chuẩn hóa theo cùng cơ cấu workload trước khi kết luận phiên bản nào tốt hơn.

### 7.3 Các yếu tố gây nhiễu

Một yếu tố gây nhiễu có thể ảnh hưởng cả biến giải thích lẫn tần suất lỗi. Ví dụ, process chạy lâu hơn thường cũng xử lý nhiều request hơn và có thể gặp nhiều batch job hơn. Nếu chỉ thấy lỗi tăng theo tuổi process, có thể nguyên nhân thật là tải tích lũy hoặc job định kỳ.

Để giảm nhiễu:

- Giữ workload và cấu hình tương đương khi so sánh tuổi process.
- Phân tầng theo endpoint, payload, region và dependency.
- Ghi deployment, autoscaling, failover và batch job theo timeline.
- Lặp lại thử nghiệm ở nhiều instance hoặc nhiều lần chạy.
- Nếu cần, dùng mô hình hồi quy có biến kiểm soát và kiểm tra tương tác.

## 8. Mô hình thống kê khi nhiều yếu tố cùng thay đổi

### 8.1 Logistic regression cho kết quả request thành công/thất bại

Nếu mỗi request có kết quả nhị phân, có thể mô hình hóa xác suất lỗi bằng logistic regression. Các biến giải thích có thể gồm tải, tuổi process, region, phiên bản, payload class và trạng thái dependency.

```text
logit(P(request_error)) =
    beta0
  + beta1 * load_level
  + beta2 * process_age
  + beta3 * dependency_latency
  + beta4 * release_version
  + beta5 * load_level * process_age
```

Hệ số tương tác `load_level * process_age` giúp kiểm tra liệu tác động của tải có thay đổi theo tuổi process hay không. Cần chọn cách mã hóa biến phù hợp, kiểm tra quan hệ phi tuyến và xem xét clustering nếu request trong cùng instance hoặc cùng burst có tương quan.

### 8.2 Poisson regression cho số lỗi theo mức phơi nhiễm

Khi phân tích số sự kiện lỗi trong các cửa sổ có thời lượng hoặc số request khác nhau, Poisson regression có thể dùng offset cho mức phơi nhiễm:

```text
log(expected_error_count) =
    beta0
  + beta1 * load_level
  + beta2 * process_age
  + beta3 * operating_condition
  + log(exposure)
```

`exposure` có thể là số request, process-hour hoặc node-hour tùy định nghĩa. Offset giúp so sánh rate thay vì chỉ so sánh số lỗi. Nếu phương sai lớn hơn nhiều so với trung bình (overdispersion), cần xem xét negative binomial, quasi-Poisson hoặc phương pháp robust phù hợp.

### 8.3 Mô hình không thay thế thiết kế thử nghiệm

Hồi quy có thể kiểm soát một số biến quan sát được, nhưng không tự loại bỏ mọi yếu tố gây nhiễu. Nếu release version luôn chạy ở tải cao còn phiên bản cũ luôn chạy ở tải thấp, dữ liệu có thể không đủ để tách tác động của version khỏi load. Cần thiết kế so sánh có overlap giữa các nhóm, thử nghiệm có kiểm soát hoặc rollout phân tầng khi phù hợp.

## 9. Thiết kế thử nghiệm để xác minh xu hướng

Một kế hoạch thực tế có thể gồm:

1. **Định nghĩa outcome:** request error, business transaction failure, crash hoặc sự kiện cụ thể.
2. **Chọn exposure:** request count, operation count, process-hour hoặc node-hour.
3. **Chọn yếu tố:** load level, process age và operating condition; ghi rõ biến nào được điều khiển và biến nào chỉ quan sát.
4. **Lập ma trận thử nghiệm:** kết hợp mức tải với các nhóm tuổi process và điều kiện môi trường.
5. **Giữ các yếu tố khác ổn định:** phiên bản, payload mix, cấu hình, node class và dependency state.
6. **Thu thập baseline và lặp lại:** chạy nhiều cửa sổ hoặc instance để ước lượng biến động tự nhiên.
7. **Phân tích theo nhóm trước:** tính tử số, mẫu số, rate và khoảng tin cậy từng nhóm.
8. **Phân tích tổng thể sau:** chuẩn hóa cơ cấu workload hoặc dùng mô hình phù hợp để kiểm tra tương tác.
9. **Kiểm tra cơ chế:** đối chiếu error rate với queue, CPU, memory, GC, pool wait, dependency latency và restart.
10. **Xác minh bằng thử nghiệm tiếp theo:** tái tạo điều kiện gây lỗi và kiểm tra biện pháp khắc phục.

Ma trận nhỏ minh họa:

| Tuổi process | Tải bình thường | Tải cao | Tải cao + dependency chậm |
| --- | --- | --- | --- |
| Mới khởi động sau warm-up | Đo baseline | Đo khả năng xử lý tải | Đo tương tác giữa tải và dependency |
| Chạy ổn định vài giờ | Đo xu hướng theo tuổi | Đo suy giảm dưới tải | Kiểm tra tích lũy và resilience |
| Chạy qua chu kỳ dài/job | Đo lỗi theo thời gian | Kiểm tra capacity lâu dài | Kiểm tra điều kiện kết hợp đã xác định |

Không nhất thiết phải chạy mọi tổ hợp nếu chi phí quá lớn. Chọn tổ hợp dựa trên rủi ro và giả thuyết; ghi rõ những điều kiện chưa được kiểm tra.

## 10. Ví dụ phân tích lỗi tăng theo tuổi process

Giả sử một API chạy trên 8 instance. Sau mỗi lần deploy, một số instance mới được đưa vào pool; các instance cũ tiếp tục phục vụ traffic. Dashboard cho thấy error rate tăng ở các instance chạy lâu hơn 8 giờ.

Một phân tích phù hợp:

1. Gắn mỗi request với instance ID, release, process start time và loại operation.
2. Tính error rate theo các nhóm tuổi process, đồng thời giữ riêng endpoint và payload class.
3. So sánh request volume, concurrency và dependency latency giữa các nhóm.
4. Kiểm tra heap after GC, RSS, thread count, connection pool pending và file descriptor theo tuổi.
5. Xem lỗi có tập trung sau batch job, token expiry hoặc connection max lifetime không.
6. Lặp lại với instance mới và instance đã chạy lâu trong cùng workload profile.
7. Nếu thấy pool wait và connection reset tăng theo tuổi, thử một kịch bản đóng connection idle để xác minh cơ chế.
8. Sau khi sửa, chạy lại đủ thời gian để bao phủ chu kỳ mà lỗi từng xuất hiện.

Ví dụ bảng số liệu giả định:

| Tuổi process | Request | Lỗi | Error rate |
| --- | ---: | ---: | ---: |
| 0–1 giờ | 120.000 | 96 | 0,08% |
| 1–4 giờ | 350.000 | 420 | 0,12% |
| 4–8 giờ | 360.000 | 720 | 0,20% |
| Trên 8 giờ | 300.000 | 900 | 0,30% |

Xu hướng tăng là tín hiệu đáng điều tra, chưa chứng minh tuổi process gây ra lỗi. Nếu nhóm trên 8 giờ nhận payload lớn hơn hoặc traffic từ một zone có vấn đề, cần phân tầng hoặc kiểm soát các biến đó trước khi kết luận.

## 11. Liên hệ với SLI/SLO và quyết định vận hành

Phân tích thống kê giúp đánh giá độ tin cậy của ước lượng, còn SLI/SLO xác định mức dịch vụ cần đạt. Hãy báo cáo:

- Tỷ lệ lỗi theo đúng SLI và cửa sổ SLO.
- Số lỗi tuyệt đối cùng exposure.
- Khoảng tin cậy hoặc độ bất định.
- Các nhóm tải, tuổi process và điều kiện vận hành.
- Mức độ ảnh hưởng tới giao dịch nghiệp vụ và error budget.
- Giới hạn dữ liệu hoặc giả định thống kê.

Nếu tỷ lệ lỗi quan sát thấp nhưng khoảng tin cậy vẫn rộng hơn ngưỡng SLO, chưa đủ bằng chứng để khẳng định đạt mục tiêu. Cần tăng exposure hoặc lặp lại thử nghiệm. Nếu tỷ lệ lỗi vượt SLO trong một nhóm nhỏ nhưng có rủi ro cao, không nên để tỷ lệ tổng tốt che khuất nhóm đó.

Khi dùng error budget, hãy tính theo định nghĩa SLO chính thức và cùng cửa sổ đo. Không lấy một phép thử ngắn để suy ra trực tiếp tỷ lệ lỗi của cả tháng nếu workload và điều kiện vận hành khác nhau.

## 12. Những lỗi thường gặp khi phân tích

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| So sánh số lỗi tuyệt đối giữa hai mức tải | Nhầm số request nhiều hơn với xác suất lỗi tăng. | Dùng mẫu số phơi nhiễm phù hợp và báo cả count lẫn rate. |
| Dùng mẫu số khác nhau mà không ghi rõ | Tỷ lệ không thể so sánh. | Chuẩn hóa định nghĩa request/transaction và loại trừ. |
| Chỉ nhìn tỷ lệ tổng | Bỏ qua nhóm endpoint, zone hoặc tuổi process có rủi ro cao. | Phân tầng và chuẩn hóa theo cơ cấu workload. |
| Kết luận từ vài lỗi hoặc một lần chạy | Ước lượng có độ bất định lớn. | Báo khoảng tin cậy, tăng exposure và lặp lại. |
| Coi không có lỗi là rate bằng 0 | Đánh giá quá cao bằng chứng. | Tính cận trên phù hợp và nêu giả định độc lập. |
| Bỏ qua request tương quan theo burst/instance | Khoảng tin cậy quá hẹp. | Phân tích theo cluster/window hoặc dùng sai số chuẩn robust. |
| Gán nguyên nhân cho tuổi process khi tải cũng tăng | Nhầm yếu tố gây nhiễu với nguyên nhân. | Giữ tải tương đương, phân tầng và kiểm tra biến tương tác. |
| Dùng hồi quy khi các nhóm không có overlap | Mô hình ngoại suy thiếu cơ sở. | Thiết kế thêm thử nghiệm có overlap hoặc rollout kiểm soát. |
| Không đối chiếu metric hệ thống | Không giải thích được cơ chế tăng lỗi. | Ghép rate với queue, resource, dependency và runtime metric. |

## 13. Checklist trước khi chấp nhận kết luận

- [ ] Định nghĩa lỗi, tử số, mẫu số, population và observation window rõ ràng.
- [ ] Mẫu số phản ánh đúng exposure của request, transaction hoặc thời gian vận hành.
- [ ] Đã phân tầng theo tải, tuổi process và điều kiện vận hành liên quan.
- [ ] Workload, payload mix, version và cấu hình được kiểm soát hoặc ghi nhận.
- [ ] Có count, rate và khoảng tin cậy; không coi không có lỗi là xác suất bằng zero.
- [ ] Đã đánh giá tương quan giữa request và overdispersion khi phù hợp.
- [ ] Đã kiểm tra yếu tố gây nhiễu, Simpson's paradox và tương tác giữa tải với tuổi process.
- [ ] Kết quả thống kê được đối chiếu với metric runtime, dependency và dữ liệu nghiệp vụ.
- [ ] Xu hướng quan trọng được tái hiện trong lần chạy hoặc nhóm instance khác.
- [ ] Kết luận được đặt trong ngữ cảnh SLI/SLO và nêu rõ giới hạn bằng chứng.

## Kết luận

Tần suất lỗi chỉ có ý nghĩa khi đi kèm định nghĩa lỗi, mẫu số phơi nhiễm và điều kiện quan sát. Tải, tuổi tiến trình và môi trường vận hành có thể làm thay đổi xác suất lỗi, nhưng cũng có thể làm thay đổi cơ cấu request hoặc thời gian phơi nhiễm. Hãy phân tầng dữ liệu, báo count cùng rate và khoảng tin cậy, kiểm tra yếu tố gây nhiễu và xác minh cơ chế bằng metric hệ thống. Nhờ vậy, kết luận reliability phản ánh xu hướng thực tế và có đủ cơ sở để so sánh với SLI/SLO.
