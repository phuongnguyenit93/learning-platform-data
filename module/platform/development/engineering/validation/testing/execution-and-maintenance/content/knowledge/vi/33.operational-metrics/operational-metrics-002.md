# Theo dõi thời lượng, hàng đợi và các test chậm nhất

Một bộ kiểm thử có thể chứa hàng nghìn test nhưng vẫn chạy nhanh nếu mỗi test có thời lượng hợp lý, worker được phân bổ cân bằng và công việc được đưa vào hàng đợi đúng cách. Ngược lại, chỉ một nhóm test chậm, một worker thiếu tài nguyên hoặc một hàng đợi bị dồn ứ cũng có thể kéo dài pipeline, làm chậm phản hồi của nhóm phát triển và khiến kết quả kiểm thử đến quá muộn để hỗ trợ quyết định phát hành.

Theo dõi thời lượng, hàng đợi và các test chậm nhất giúp nhóm trả lời ba câu hỏi vận hành:

1. Thời gian đang được tiêu thụ ở đâu: chờ runner, chuẩn bị môi trường hay thực thi test?
2. Những test nào đóng góp nhiều nhất vào thời gian chạy và độ trễ của pipeline?
3. Thay đổi nào sẽ rút ngắn thời gian phản hồi mà vẫn giữ độ tin cậy và phạm vi kiểm thử?

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, các số liệu này là một phần của hoạt động tổ chức và vận hành đợt kiểm thử: chúng cần được thu thập nhất quán, gắn với phiên bản mã nguồn và môi trường, phân tích theo xu hướng, rồi dùng để cải thiện test suite và quy trình CI/CD. Mục tiêu không phải là làm cho mọi test chạy nhanh bằng mọi giá. Mục tiêu là cung cấp kết quả đúng lúc, có thể tái lập và truy vết được.

## 1. Phân biệt thời lượng test, thời gian chờ và thời gian pipeline

Trước khi tạo dashboard, cần thống nhất ranh giới của từng phép đo. Nhiều báo cáo trông có vẻ mâu thuẫn vì một nơi tính thời gian từ lúc pipeline được kích hoạt, nơi khác chỉ tính lúc test bắt đầu chạy.

### Thời lượng thực thi test

**Thời lượng thực thi (test execution duration)** là khoảng thời gian từ lúc một test bắt đầu thực thi đến khi test kết thúc. Cần quy định rõ phép đo có bao gồm setup, teardown, khởi tạo fixture và thu thập kết quả hay không. Nếu framework cung cấp riêng các mốc này, hãy lưu riêng từng phần để có thể xác định đúng nguồn gây chậm.

Ví dụ, một test có thể gồm:

- Setup: tạo dữ liệu và đăng nhập vào ứng dụng.
- Execution: thực hiện hành động và kiểm tra kết quả.
- Teardown: xóa dữ liệu, đóng kết nối và giải phóng tài nguyên.

Nếu chỉ ghi một con số tổng, nhóm khó biết nên tối ưu phần kiểm tra, fixture hay khâu dọn dẹp. Nếu setup và teardown được tính vào duration, hãy áp dụng quy tắc đó nhất quán cho mọi test và ghi rõ trong tài liệu metric.

### Thời gian chờ hàng đợi

**Thời gian chờ hàng đợi (queue wait time)** là khoảng từ lúc một công việc được đưa vào hàng đợi đến lúc worker nhận công việc và bắt đầu xử lý. Trong CI/CD, công việc có thể là pipeline, job, shard hoặc một đơn vị test tùy kiến trúc thực thi.

Một job chờ lâu không có nghĩa bản thân test chậm. Nguyên nhân có thể là không còn runner khả dụng, giới hạn concurrency, worker đang bận, lịch ưu tiên hoặc tài nguyên dùng chung bị tranh chấp.

### Thời gian xử lý của worker

**Thời gian xử lý (worker service time)** là khoảng từ lúc worker nhận job đến khi hoàn thành job. Phạm vi này có thể gồm chuẩn bị môi trường, khởi chạy framework, thực thi test và đóng gói kết quả. Vì vậy, service time của job thường rộng hơn duration của một test.

### Thời gian đầu cuối của pipeline

**Thời gian pipeline (pipeline elapsed time)** là khoảng từ lúc pipeline được yêu cầu hoặc kích hoạt đến khi có kết quả cuối cùng. Một cách phân rã thường dùng là:

\[
T_{pipeline}=T_{queue}+T_{provision}+T_{setup}+T_{execution}+T_{teardown}+T_{publish}
\]

Trong đó:

- `T_queue`: thời gian chờ được cấp worker.
- `T_provision`: thời gian cấp hoặc khởi tạo runner, container hay môi trường.
- `T_setup`: chuẩn bị dữ liệu, cấu hình, dependency và fixture dùng chung.
- `T_execution`: khoảng thực thi bộ test trên đường chạy đầu cuối.
- `T_teardown`: dọn dẹp tài nguyên sau khi chạy.
- `T_publish`: tổng hợp, tải lên và công bố báo cáo hoặc artifact.

Đây là mô hình phân rã theo các giai đoạn nối tiếp. Nếu một pipeline chạy nhiều job song song, thời gian thực tế phụ thuộc vào đường găng (critical path), quan hệ phụ thuộc và mức độ cân bằng giữa các worker. Không thể lấy tổng duration của tất cả test rồi xem đó là thời gian pipeline. Ví dụ, bốn test chạy đồng thời trong khoảng 30 giây có thể tạo ra tổng thời lượng test là gần 120 giây nhưng chỉ chiếm khoảng 30 giây trên đồng hồ đầu cuối, chưa tính phần chờ và chuẩn bị.

## 2. Các chỉ số cần theo dõi

Không cần đưa mọi số liệu có thể thu thập lên một dashboard. Hãy chọn chỉ số gắn với câu hỏi vận hành, định nghĩa cách tính và xác định đơn vị đo.

| Nhóm | Chỉ số | Ý nghĩa và cách sử dụng |
|---|---|---|
| Thời lượng | Duration của từng test | Tìm test chạy lâu, theo dõi biến động qua các commit. |
| Thời lượng | Median (p50) | Mô tả lần chạy điển hình, ít bị một vài giá trị cực đoan chi phối. |
| Thời lượng | p90, p95 hoặc p99 | Cho biết phần đuôi phân phối; hữu ích khi một số lần chạy kéo dài bất thường. |
| Thời lượng | Tổng thời gian test | Ước lượng chi phí thực thi tích lũy trong một khoảng thời gian. |
| Thời lượng | Wall-clock duration | Đo thời gian thực tế từ đầu đến cuối của suite, job hoặc pipeline. |
| Hàng đợi | Queue wait p50/p95 | Đo mức độ phải chờ trước khi có worker. |
| Hàng đợi | Queue depth | Số job đang chờ tại một thời điểm; thể hiện backlog. |
| Hàng đợi | Age of oldest job | Tuổi của job chờ lâu nhất; giúp phát hiện job bị bỏ đói. |
| Hàng đợi | Throughput | Số job hoàn tất trong một đơn vị thời gian. |
| Tài nguyên | Worker utilization | Tỷ lệ thời gian worker bận; cần đọc cùng queue depth và throughput. |
| Độ tin cậy | Retry rate, failure rate, flaky rate | Cho biết thời gian có bị tiêu hao bởi lần chạy lại hoặc lỗi không ổn định hay không. |

### Median và percentile

Giả sử duration của một test qua nhiều lần chạy là 4, 4, 5, 5, 6 và 40 giây. Trung bình số học là 10,7 giây, trong khi median là 5 giây. Một lần chạy bất thường đã kéo trung bình lên đáng kể. Vì vậy, median thường mô tả trải nghiệm điển hình tốt hơn; p95 hoặc p99 cho thấy rủi ro ở phần đuôi.

Percentile p95 là giá trị mà khoảng 95% quan sát nằm bằng hoặc thấp hơn nó theo phương pháp tính percentile đã chọn. Các hệ thống có thể dùng phương pháp nội suy khác nhau, vì vậy cần nhất quán khi so sánh. Không nên so sánh p95 được tính từ một mẫu rất nhỏ như thể nó ổn định ngang với p95 từ hàng nghìn lần chạy.

Trung bình vẫn hữu ích khi tính tổng chi phí hoặc lập kế hoạch năng lực. Không có một thống kê duy nhất phù hợp cho mọi mục đích:

- Dùng median để mô tả lần chạy thông thường.
- Dùng p90/p95 để quan sát độ trễ cao và các trường hợp đuôi.
- Dùng tổng duration để tìm phần test tiêu tốn nhiều tài nguyên tích lũy.
- Dùng wall-clock để đánh giá thời gian phản hồi mà người phát triển thực sự chờ.

### Đo hàng đợi theo nhiều chiều

Queue depth chỉ là ảnh chụp số job đang chờ. Một hàng đợi có 20 job trong vài giây có thể ít nghiêm trọng hơn hàng đợi chỉ có 5 job nhưng tồn tại trong nhiều phút. Vì vậy, hãy xem queue depth cùng queue wait, tuổi job lâu nhất và throughput.

Trong một hệ thống ổn định, định luật Little mô tả quan hệ giữa số lượng công việc trung bình trong hệ thống, tốc độ đến và thời gian lưu lại:

\[
L=\lambda W
\]

Trong đó `L` là số công việc trung bình trong hệ thống, `λ` là tốc độ công việc đến trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Khi áp dụng, cần dùng cùng một ranh giới hệ thống và cùng đơn vị thời gian. Đây là quan hệ trung bình trong điều kiện ổn định, không phải công thức dự báo chính xác cho một đợt tăng tải đột ngột.

Nếu tốc độ job đến kéo dài ở mức bằng hoặc lớn hơn năng lực xử lý, backlog có xu hướng tăng. Tăng số worker có thể giúp, nhưng chỉ khi runner, license, database, môi trường test và các dịch vụ phụ trợ còn đủ năng lực. Nếu tất cả worker cùng tranh chấp một database nhỏ, tăng concurrency có thể làm từng test chậm hơn và tổng thời gian còn xấu đi.

## 3. Chuẩn hóa dữ liệu đo lường

Metric chỉ có giá trị khi có thể liên kết về đúng lần chạy và tái lập cách tính. Mỗi bản ghi nên có một định danh ổn định và những trường đủ để phân tích nguyên nhân.

| Trường dữ liệu | Nội dung cần lưu |
|---|---|
| `run_id` | Định danh duy nhất của pipeline hoặc lần chạy suite. |
| `job_id`, `shard_id`, `worker_id` | Xác định job, shard và worker thực thi. |
| `test_id` | Định danh test ổn định qua các lần đổi tên file hoặc sắp xếp lại suite nếu framework hỗ trợ. |
| `test_name`, `file_path`, `suite` | Tên hiển thị, vị trí và nhóm test để điều tra. |
| `commit_sha`, `branch`, `build_id` | Phiên bản mã nguồn và bản build liên quan. |
| `environment`, `runner_type` | Môi trường, hệ điều hành, cấu hình runner hoặc loại máy. |
| `attempt`, `retry_of` | Số lần thử và liên kết tới lần chạy trước nếu có retry. |
| `status` | Passed, failed, skipped, cancelled hoặc timed out. |
| `queued_at`, `worker_started_at`, `finished_at` | Các mốc thời gian dùng để tính queue wait và service time. |
| `test_started_at`, `test_finished_at` | Mốc bắt đầu và kết thúc thực thi test. |
| `duration_ms`, `queue_wait_ms` | Giá trị duration và queue wait đã chuẩn hóa về mili giây. |
| `setup_ms`, `teardown_ms`, `artifact_ms` | Thời lượng các giai đoạn riêng nếu có thể đo. |
| `resource_context` | CPU, memory, container hoặc thông tin tài nguyên cần thiết để điều tra. |

`test_id` nên bền vững. Nếu dùng toàn bộ tên test hoặc số thứ tự trong file làm khóa, việc đổi tên hay di chuyển test có thể tạo ra một chuỗi lịch sử mới, khiến dashboard tưởng rằng test cũ biến mất và test mới xuất hiện. Hãy lưu cả ID ổn định và tên hiển thị để người đọc vẫn tìm được test trong mã nguồn.

Đối với phép đo thời lượng trong cùng một tiến trình, nên dùng đồng hồ monotonic để tránh sai lệch khi đồng hồ hệ thống được đồng bộ hoặc điều chỉnh. Với sự kiện được ghi từ nhiều máy, lưu timestamp UTC để đối chiếu, đồng thời ghi nhận nguồn thời gian và độ lệch đồng hồ nếu cần. Không tính duration bằng cách trừ timestamp từ hai máy chưa được đồng bộ mà không kiểm soát clock skew.

Mỗi lần thử phải là một quan sát riêng. Nếu một test thất bại rồi được retry thành công, hãy giữ lại duration và kết quả của cả hai attempt. Đồng thời có thể tính thời gian đầu cuối của test case, gồm các lần thử và khoảng chờ retry, để đánh giá trải nghiệm pipeline. Hai phép đo trả lời hai câu hỏi khác nhau và không nên ghi đè lên nhau.

## 4. Tính các chỉ số một cách nhất quán

Với các mốc thời gian đã chuẩn hóa, những phép tính cơ bản gồm:

\[
T_{queue}=t_{worker\_started}-t_{queued}
\]

\[
T_{test}=t_{test\_finished}-t_{test\_started}
\]

\[
T_{worker}=t_{finished}-t_{worker\_started}
\]

\[
Throughput=\frac{\text{số job hoàn tất trong cửa sổ}}{\text{độ dài cửa sổ thời gian}}
\]

Ví dụ, nếu 240 job hoàn tất trong 10 phút, throughput trung bình là 24 job/phút. Con số này cần được phân đoạn theo loại job hoặc queue nếu các job có kích thước rất khác nhau; 24 job nhỏ/phút không nhất thiết tương đương 24 job kiểm thử tích hợp/phút.

Để tìm test chậm, hãy tính ít nhất median, p95, số lần chạy và tổng duration trong cùng một cửa sổ thời gian. Một bảng xếp hạng hữu ích có thể gồm:

- `p50_duration`: thời lượng điển hình.
- `p95_duration`: thời lượng ở phần đuôi.
- `run_count`: số quan sát được dùng để tính.
- `total_duration`: tổng thời gian tiêu thụ.
- `change_vs_baseline`: thay đổi so với giai đoạn nền đã chọn.
- `failure_rate` và `retry_rate`: mức độ không ổn định đi kèm.

Không nên chỉ xếp hạng theo một cột. Test chạy 80 giây nhưng chỉ chạy một lần mỗi tháng có thể ít tác động hơn test chạy 12 giây nhưng xuất hiện hàng trăm lần mỗi ngày. Ngược lại, test 80 giây có thể nằm trên đường găng của pipeline phát hành và cần được ưu tiên dù tần suất thấp. Hãy xem cả duration, tần suất, vị trí trong luồng và mức độ quan trọng của kết quả.

### Phân biệt test chậm nhất và test tiêu tốn nhiều thời gian nhất

Hai bảng xếp hạng này thường khác nhau:

1. **Test chậm nhất theo mỗi lần chạy:** sắp xếp theo median hoặc p95 duration. Dùng để tìm các test có độ trễ cá nhân cao.
2. **Test có chi phí tích lũy cao nhất:** sắp xếp theo tổng duration trong cửa sổ. Dùng để tìm test tiêu thụ nhiều tài nguyên do chạy thường xuyên.

Một chỉ số hỗ trợ ưu tiên là `total_duration = sum(duration của các attempt)`. Với các test nằm trên đường găng, tổng duration không phản ánh trực tiếp mức tăng của wall-clock; cần xem dependency graph, shard và lịch chạy thực tế.

## 5. Truy vấn tìm test chậm và hàng đợi lâu

Ví dụ dưới đây giả định dữ liệu đã được lưu trong bảng `test_execution_events`, mỗi dòng đại diện cho một attempt. Tên bảng và cột có thể thay đổi theo hệ thống; điều quan trọng là giữ nguyên định nghĩa của metric.

```sql
-- Các test có p50, p95 và tổng thời gian cao trong 30 ngày gần nhất.
SELECT
    test_id,
    test_name,
    COUNT(*) AS run_count,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms,
    SUM(duration_ms) AS total_duration_ms
FROM test_execution_events
WHERE test_started_at >= CURRENT_TIMESTAMP - INTERVAL '30 days'
  AND status IN ('passed', 'failed', 'timed_out')
  AND duration_ms IS NOT NULL
GROUP BY test_id, test_name
HAVING COUNT(*) >= 10
ORDER BY p95_ms DESC
LIMIT 20;
```

Điều kiện `HAVING COUNT(*) >= 10` chỉ là ví dụ để tránh xếp hạng một test từ quá ít quan sát. Ngưỡng phù hợp phụ thuộc tần suất chạy và mức độ rủi ro. Với test chạy ít, hãy mở rộng cửa sổ thời gian hoặc hiển thị rõ cỡ mẫu thay vì âm thầm loại bỏ.

Truy vấn dưới đây tổng hợp queue wait theo loại runner:

```sql
SELECT
    runner_type,
    COUNT(*) AS job_count,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY queue_wait_ms) AS queue_p50_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY queue_wait_ms) AS queue_p95_ms,
    MAX(queue_wait_ms) AS queue_max_ms
FROM job_execution_events
WHERE queued_at >= CURRENT_TIMESTAMP - INTERVAL '7 days'
  AND queue_wait_ms IS NOT NULL
GROUP BY runner_type
ORDER BY queue_p95_ms DESC;
```

Khi đọc kết quả, kiểm tra xem các runner có cùng loại workload và cùng chính sách ưu tiên hay không. Một runner chuyên chạy test UI có thể có thời gian chờ khác runner chạy unit test; gộp chúng thành một percentile có thể che khuất vấn đề của từng nhóm.

## 6. Thiết kế dashboard vận hành

Dashboard nên giúp người trực ca hoặc người phụ trách CI/CD đi từ tín hiệu tổng quan đến test hoặc job cụ thể. Một bố cục thực tế có thể gồm bốn vùng.

### Tổng quan pipeline

Hiển thị wall-clock p50/p95, số pipeline hoàn tất, tỷ lệ thành công, số lần retry và xu hướng theo ngày hoặc theo tuần. Nếu có mục tiêu thời gian phản hồi, đặt giá trị hiện tại cạnh mục tiêu và hiển thị giai đoạn đo.

### Hàng đợi và năng lực xử lý

Hiển thị queue depth theo thời gian, queue wait p50/p95, tuổi job lâu nhất, throughput, số worker khả dụng và utilization. Một biểu đồ queue depth tăng liên tục trong khi throughput không tăng là dấu hiệu cần điều tra năng lực xử lý hoặc điểm nghẽn dùng chung.

### Test chậm nhất

Hiển thị top test theo p50 và p95, đồng thời cho phép xem tổng duration, số lần chạy, tỷ lệ retry, tỷ lệ lỗi và xu hướng qua các commit. Mỗi dòng nên dẫn về test report hoặc vị trí mã nguồn để người điều tra có thể mở đúng bằng chứng.

### Phân tích theo nhóm

Cho phép lọc theo branch, commit, suite, loại test, môi trường, runner, shard và trạng thái. So sánh unit test, integration test, API test và UI test riêng khi chúng có đặc tính thực thi khác nhau. Tránh so sánh trực tiếp duration giữa hai môi trường có cấu hình tài nguyên khác nhau mà không gắn nhãn.

Một dashboard có thể dùng các biểu đồ sau:

- Đường xu hướng p50 và p95 theo thời gian để nhận ra tăng trưởng hoặc đột biến.
- Biểu đồ queue depth và throughput theo cùng trục thời gian để thấy backlog có được giải quyết hay không.
- Bảng top-N test chậm, có thể sắp xếp theo p95 hoặc tổng duration.
- Heatmap theo suite và shard để tìm shard mất cân bằng.
- Phân rã pipeline thành queue, provisioning, setup, execution và publish.

Đặt bộ lọc và khoảng thời gian mặc định rõ ràng. Khi mở một biểu đồ, người đọc cần biết số liệu là của nhánh nào, môi trường nào, cửa sổ nào và có bao gồm retry hay không. Dashboard không có ngữ cảnh dễ dẫn tới kết luận sai.

## 7. Quy trình điều tra khi thời gian tăng

Khi pipeline chậm hơn bình thường, hãy lần lượt khoanh vùng thay vì tối ưu ngay test đứng đầu bảng.

### Bước 1: Xác nhận tín hiệu

So sánh với baseline cùng loại branch, suite, runner và môi trường. Xác minh cửa sổ thời gian, cỡ mẫu, phiên bản công cụ và cách tính metric không thay đổi. Kiểm tra xem thay đổi là một lần đột biến hay xu hướng kéo dài.

### Bước 2: Tìm giai đoạn tăng thời gian

Đối chiếu queue wait, provisioning, setup, execution và publish. Nếu queue wait tăng nhưng test duration ổn định, ưu tiên kiểm tra runner và chính sách hàng đợi. Nếu execution tăng, chuyển sang phân tích test, dữ liệu và tài nguyên. Nếu publish tăng, kiểm tra kích thước artifact, lưu trữ và bước tổng hợp báo cáo.

### Bước 3: Phân đoạn dữ liệu

So sánh theo commit, suite, shard, worker, môi trường và loại test. Nếu mọi test trên một worker đều chậm, nguyên nhân có thể nằm ở máy hoặc tài nguyên dùng chung. Nếu chỉ một test chậm trên nhiều worker, hãy xem xét logic test, fixture, truy cập mạng hoặc dữ liệu của test đó.

### Bước 4: Mở bằng chứng của test hoặc job

Đọc log, trace, report, retry history và thông tin tài nguyên. Xác định test đang chờ sleep cố định, gọi dịch vụ bên ngoài, truy vấn database lớn, tạo fixture lặp lại hay tranh chấp dữ liệu. Đối với timeout, phân biệt thời gian thực thi thực tế với thời gian bị chặn đến hết timeout.

### Bước 5: Chọn thay đổi có tác động

Ưu tiên thay đổi có thể đo được và có rủi ro kiểm soát được, chẳng hạn tái sử dụng fixture an toàn, loại bỏ chờ cố định bằng điều kiện đồng bộ, giảm dữ liệu không cần thiết, cân bằng shard hoặc tăng năng lực runner khi có bằng chứng về thiếu công suất. Không bỏ assertion, giảm phạm vi quan trọng hoặc vô hiệu hóa test chỉ để làm đẹp dashboard.

### Bước 6: Xác minh sau thay đổi

Chạy cùng tập test trong điều kiện tương đương, so sánh median, p95, wall-clock, tỷ lệ lỗi và retry với baseline. Kiểm tra cả kết quả chức năng để bảo đảm tối ưu không làm giảm khả năng phát hiện lỗi. Ghi lại commit, môi trường, cấu hình và bằng chứng trước/sau.

## 8. Nhận diện các kiểu điểm nghẽn thường gặp

| Dấu hiệu quan sát | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Queue wait tăng, duration test ổn định | Thiếu runner, giới hạn concurrency, backlog hoặc ưu tiên queue | Kiểm tra số job đến, throughput, worker khả dụng, giới hạn tài khoản và lịch chạy. |
| Nhiều test trên cùng worker cùng chậm | CPU/memory thiếu, I/O chậm, máy bị noisy neighbor hoặc dịch vụ dùng chung quá tải | So sánh utilization, memory pressure, I/O và thời gian phản hồi dependency theo worker. |
| Một test luôn chậm trên nhiều worker | Logic test tốn thời gian, truy vấn dữ liệu lớn, fixture nặng hoặc phụ thuộc mạng | Dùng trace và log để phân rã từng bước; chạy lặp trong môi trường kiểm soát. |
| p50 ổn định nhưng p95 tăng | Outlier, môi trường không ổn định, contention hoặc phụ thuộc bên ngoài | Phân tích các attempt ở phần đuôi; đối chiếu worker, thời điểm và dependency. |
| Tổng duration test tăng nhưng wall-clock ít đổi | Nhiều test chạy song song hoặc số test tăng | Kiểm tra concurrency, critical path và chi phí tài nguyên; chưa chắc pipeline đang chậm hơn. |
| Wall-clock tăng dù tổng duration ít đổi | Queue, provisioning, dependency tuần tự hoặc shard mất cân bằng | Phân rã các giai đoạn và xác định job nằm trên critical path. |
| Test thường xuyên retry | Flaky test, timeout thiếu hợp lý hoặc dependency không ổn định | Đo riêng attempt, retry delay và tỷ lệ flaky; điều tra nguyên nhân gốc. |
| Một shard luôn hoàn tất cuối cùng | Phân chia test không cân bằng hoặc test nặng tập trung | So sánh tổng duration và wall-clock từng shard; cập nhật chiến lược phân bổ. |

### Queue chậm không đồng nghĩa cần tăng concurrency

Trước khi tăng số worker, hãy kiểm tra giới hạn thực tế của hệ thống. Database, dịch vụ xác thực, license test, tài khoản dùng chung, địa chỉ IP hoặc môi trường staging có thể là tài nguyên giới hạn. Tăng concurrency khi dependency đã bão hòa thường làm response time tăng, phát sinh timeout và tạo thêm retry.

Thay đổi concurrency nên được thử nghiệm theo từng bước. Theo dõi queue wait, throughput, duration, lỗi và tài nguyên của dependency trong cùng một đợt. Chỉ giữ cấu hình mới khi throughput hoặc wall-clock cải thiện mà độ tin cậy vẫn đạt yêu cầu.

### Test chậm do đồng bộ và phụ thuộc bên ngoài

Các lệnh sleep cố định thường làm test chờ lâu ngay cả khi điều kiện đã sẵn sàng. Có thể thay bằng polling có timeout và khoảng nghỉ phù hợp, nhưng cần giới hạn tổng thời gian chờ và tạo thông báo lỗi có ngữ cảnh. Với dịch vụ bên ngoài, ghi lại thời gian gọi, mã phản hồi và dependency; cân nhắc dùng service ảo hoặc dữ liệu kiểm soát được khi mục tiêu test cho phép.

### Flaky test và chi phí retry

Một test có duration bình thường ở lần đầu nhưng thường xuyên thất bại rồi retry có thể tạo ra chi phí pipeline lớn. Theo dõi riêng:

- Duration của từng attempt.
- Số lần retry trên mỗi test case.
- Tổng thời gian retry và khoảng chờ giữa các lần thử.
- Tỷ lệ test chuyển từ fail sang pass sau retry.
- Tỷ lệ lỗi theo worker, môi trường và dependency.

Retry có thể giúp pipeline tiếp tục trong ngắn hạn, nhưng không sửa được nguyên nhân flaky. Hãy giữ kết quả lần chạy đầu để dashboard không che giấu sự thiếu ổn định bằng trạng thái cuối cùng là pass.

## 9. Baseline, ngưỡng cảnh báo và ngân sách thời gian

Baseline là mốc so sánh được xác định trong điều kiện tương đương. Có thể dùng một giai đoạn gần đây có chất lượng vận hành ổn định, hoặc một nhóm commit đã được xác nhận. Không nên chọn baseline tùy tiện sau khi thời gian đã tăng vì sẽ bình thường hóa sự suy giảm.

Một quy tắc phát hiện hồi quy có thể kết hợp mức tăng tuyệt đối và phần trăm:

\[
\Delta T=T_{current}-T_{baseline}
\]

\[
\Delta T_{percent}=\frac{T_{current}-T_{baseline}}{T_{baseline}}\times100\%
\]

Ví dụ, p95 tăng từ 20 giây lên 26 giây là tăng 6 giây, tương đương 30%. Quy tắc cảnh báo có thể yêu cầu mức tăng vượt cả ngưỡng phần trăm lẫn ngưỡng tuyệt đối, đồng thời có đủ số lần chạy. Điều này giúp tránh cảnh báo vì một biến động nhỏ ở test vốn chỉ chạy trong vài mili giây.

Ngưỡng cần dựa trên mục tiêu phản hồi và đặc tính workload. Có thể đặt ngân sách riêng cho:

- Queue wait p95 của pipeline quan trọng.
- Wall-clock p95 của suite kiểm thử trước khi merge.
- Thời lượng tối đa hoặc mức hồi quy cho test quan trọng.
- Tỷ lệ retry hoặc flaky test.
- Thời gian từ khi test kết thúc đến khi báo cáo sẵn sàng.

Không áp một ngưỡng duration giống nhau cho unit test, UI test và kiểm thử hiệu năng. Hãy phân loại theo mục đích và mức độ quan trọng. Với test ít được chạy, hiển thị số quan sát và dùng cảnh báo theo xu hướng thay vì kết luận từ một mẫu đơn lẻ.

Để tránh cảnh báo nhiễu, có thể yêu cầu điều kiện tồn tại qua nhiều cửa sổ liên tiếp hoặc qua một số lần chạy tối thiểu. Cảnh báo nên dẫn tới dashboard và runbook có liên quan, nêu rõ metric, baseline, mức thay đổi và nhóm chịu trách nhiệm.

## 10. Ví dụ đọc số liệu của một pipeline

Giả sử một pipeline kiểm thử có các số liệu minh họa sau:

| Giai đoạn | Thời gian |
|---|---:|
| Chờ runner | 90 giây |
| Cấp môi trường | 40 giây |
| Setup chung | 30 giây |
| Thực thi suite theo wall-clock | 360 giây |
| Teardown | 20 giây |
| Tổng hợp và tải báo cáo | 15 giây |
| **Tổng đầu cuối** | **555 giây (9 phút 15 giây)** |

Trong cùng pipeline, tổng duration cộng dồn của các test là 1.080 giây vì nhiều test chạy song song. Không có mâu thuẫn: 1.080 giây là tổng thời gian thực thi của các test, còn 360 giây là khoảng thời gian thực tế của giai đoạn execution trên đồng hồ đầu cuối.

Dashboard cho thấy queue wait p95 trong tuần là 75 giây, cao hơn baseline 25 giây. Trong khi đó, p50 duration của test gần như không đổi. Nhận định ban đầu hợp lý là cần điều tra năng lực runner hoặc chính sách hàng đợi trước khi sửa test.

Một bảng top test minh họa khác cho thấy:

| Test | Số lần chạy | p50 | p95 | Tổng duration |
|---|---:|---:|---:|---:|
| `checkout_e2e` | 45 | 72 giây | 81 giây | 54 phút |
| `catalog_search` | 12 | 48 giây | 64 giây | 9,6 phút |
| `invoice_pdf` | 8 | 30 giây | 120 giây | 6 phút |
| `user_import` | 100 | 22 giây | 27 giây | 36,7 phút |

`checkout_e2e` là test có duration điển hình cao nhất trong bảng, còn `user_import` có chi phí tích lũy lớn do tần suất chạy cao. `invoice_pdf` có khoảng cách lớn giữa p50 và p95, gợi ý một số lần chạy bất thường cần điều tra. Nhóm nên xem thêm critical path trước khi quyết định test nào ảnh hưởng nhiều nhất đến wall-clock.

Từ dữ liệu trên, nhóm có thể mở ba nhánh điều tra: backlog runner, chi phí của `checkout_e2e` và độ biến động của `invoice_pdf`. Sau khi thay đổi, cần chạy lại trong cùng điều kiện và đối chiếu queue wait, p50/p95, wall-clock, retry rate và kết quả chức năng.

## 11. Những sai lầm làm sai lệch kết luận

1. **Gộp queue wait vào test duration:** khiến nhóm tối ưu sai thành phần. Hãy lưu riêng các giai đoạn.
2. **Chỉ dùng trung bình:** một vài outlier có thể che khuất thời lượng điển hình hoặc làm biến động khó giải thích. Kết hợp median, percentile và tổng duration.
3. **Xếp hạng mà không hiển thị cỡ mẫu:** một test mới chạy một lần không nên được coi là chậm ổn định. Luôn hiển thị `run_count`.
4. **Gộp mọi môi trường và runner:** khác biệt tài nguyên hoặc cấu hình có thể làm kết quả không thể so sánh. Phân đoạn hoặc chuẩn hóa rõ ràng.
5. **Chỉ xem test chậm nhất:** bỏ qua test chạy thường xuyên, retry nhiều hoặc nằm trên critical path. Xem đồng thời duration, tần suất, retry và dependency.
6. **Chỉ ghi kết quả cuối cùng sau retry:** làm mất dấu hiệu flaky và đánh giá thấp thời gian thực tế. Lưu từng attempt.
7. **Tăng worker mà không đo dependency:** có thể làm hệ thống dùng chung quá tải và tạo thêm lỗi.
8. **Dùng timestamp từ nhiều máy mà bỏ qua clock skew:** có thể tạo duration âm hoặc sai. Dùng monotonic clock trong tiến trình và kiểm soát đồng bộ thời gian giữa máy.
9. **Thay đổi cách đo nhưng vẫn so với baseline cũ:** tạo ra xu hướng giả. Phiên bản hóa định nghĩa metric và đánh dấu điểm thay đổi.
10. **Tối ưu thời lượng bằng cách bỏ kiểm tra cần thiết:** làm giảm khả năng phát hiện lỗi. Mọi tối ưu phải giữ yêu cầu kiểm thử và được xác minh bằng kết quả.

## 12. Checklist vận hành định kỳ

### Trước mỗi đợt kiểm thử

- Xác nhận runner, môi trường, dữ liệu và dependency sẵn sàng.
- Kiểm tra queue, concurrency limit và lịch chạy có thể ảnh hưởng đợt kiểm thử.
- Bảo đảm `run_id`, commit, branch, môi trường và test ID được ghi nhận.
- Xác nhận timestamp, đơn vị duration và quy tắc tính retry đang nhất quán.

### Trong khi chạy

- Theo dõi queue depth, queue wait, throughput và worker utilization.
- Theo dõi wall-clock cùng duration của test và shard.
- Kiểm tra job lâu bất thường, worker mất kết nối và retry tăng.
- Lưu log, report, trace và artifact gắn với đúng lần chạy.

### Sau khi chạy

- Đối chiếu pipeline elapsed với các giai đoạn thành phần.
- Xem top test theo p50/p95 và tổng duration; kiểm tra cỡ mẫu.
- Xem test retry, flaky, timeout và các shard hoàn tất muộn.
- So sánh với baseline tương đương, ghi nhận hồi quy và bằng chứng.
- Giao việc cải thiện có người phụ trách, mức ưu tiên và tiêu chí xác minh.

### Theo dõi xu hướng

- Rà soát dashboard và cảnh báo theo lịch vận hành của nhóm.
- Cập nhật baseline khi có thay đổi kiến trúc hoặc cấu hình đã được xác nhận.
- Kiểm tra các test chậm mới xuất hiện và test có chi phí tích lũy tăng.
- Đánh giá hiệu quả của thay đổi qua nhiều lần chạy, không chỉ một lần thành công.

## 13. Kết quả cần lưu để truy vết

Một phân tích thời lượng có thể tái lập nên lưu tối thiểu: khoảng thời gian lấy mẫu, bộ lọc branch/suite/environment, định nghĩa metric, truy vấn hoặc phiên bản dashboard, baseline được dùng, danh sách test/job liên quan, commit và bằng chứng log/report. Nếu đã thay đổi runner hoặc concurrency, lưu cấu hình trước và sau cùng thời điểm áp dụng.

Khi mở defect hoặc công việc cải thiện, mô tả tác động bằng dữ liệu cụ thể: queue wait p95 tăng bao nhiêu, test nào có p95 tăng, shard nào trở thành đường găng, retry chiếm bao nhiêu thời gian và điều kiện tái hiện. Sau khi xử lý, liên kết kết quả đo trước/sau với cùng định nghĩa metric. Cách làm này giúp nhóm phân biệt một cải thiện bền vững với biến động ngẫu nhiên.

Theo dõi thời lượng, hàng đợi và các test chậm nhất là hoạt động liên tục gắn với mỗi đợt kiểm thử. Khi dữ liệu có ngữ cảnh, phép đo nhất quán và kết quả được liên kết với bằng chứng, nhóm có thể xác định đúng điểm nghẽn, cải thiện tốc độ phản hồi CI/CD và duy trì một test suite đáng tin cậy.
