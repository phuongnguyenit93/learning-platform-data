# Giới hạn thời gian chờ và tránh hàng đợi phân tích kéo dài

Trong continuous inspection, lệnh scanner thường chỉ gửi dữ liệu phân tích tới một dịch vụ xử lý phía sau. Server có thể xếp task vào hàng đợi, chờ worker, phân tích source, tính metric và đánh giá quality gate rồi mới trả kết quả cuối. Vì vậy, scanner upload thành công không có nghĩa analysis đã hoàn tất. Nếu pipeline chờ vô hạn, polling quá dày hoặc gửi nhiều task trùng nhau, thời gian phản hồi sẽ kéo dài và runner bị giữ chỉ để đợi.

Muốn kiểm soát thời gian chờ, cần đo riêng thời gian xếp hàng và thời gian xử lý, đặt timeout theo từng giai đoạn, poll theo lịch có backoff, giới hạn số analysis đồng thời và tạo backpressure khi dịch vụ gần quá tải. Mục tiêu là giữ phản hồi CI trong giới hạn dự đoán được, đồng thời bảo đảm không kết luận quality gate khi server chưa hoàn tất.

## 1. Hiểu vòng đời của một analysis bất đồng bộ

Một lần phân tích thường đi qua nhiều trạng thái. Tên trạng thái cụ thể tùy scanner/server, nhưng luồng khái quát như sau:

~~~text
CI build + tests + scanner
          |
          v
    Submit analysis
          |
          v
  Server accepts task
          |
          v
    Waiting in queue
          |
          v
   Analysis worker starts
          |
          v
  Index source / compute metrics
          |
          v
  Persist analysis result
          |
          v
  Evaluate quality gate
          |
          v
  Task completed / failed
          |
          v
      CI reads result
~~~

Điểm quan trọng là submit, queue, processing và gate evaluation là các giai đoạn khác nhau. Một API trả về mã thành công sau khi nhận task chỉ xác nhận request đã được tiếp nhận. Pipeline vẫn cần theo dõi task tới trạng thái cuối.

### 1.1. Các khoảng thời gian cần phân biệt

| Khoảng thời gian | Bắt đầu | Kết thúc | Ý nghĩa |
| --- | --- | --- | --- |
| Submit latency | CI gửi request | Server chấp nhận hoặc từ chối task | Thời gian upload và tạo task. |
| Queue wait | Task được chấp nhận | Worker bắt đầu xử lý | Thời gian chờ tài nguyên phân tích. |
| Processing time | Worker bắt đầu | Kết quả analysis được lưu | Thời gian scanner engine xử lý source và metrics. |
| Gate evaluation time | Analysis sẵn sàng | Gate có kết quả | Thời gian áp dụng điều kiện chất lượng. |
| Polling overhead | Lần poll đầu | CI nhận trạng thái cuối | Thời gian chờ do lịch poll và độ trễ API. |
| End-to-end analysis time | CI submit | CI nhận kết quả cuối | Tổng thời gian liên quan tới analysis. |

Không nên gọi toàn bộ end-to-end time là scanner processing time. Nếu queue wait tăng nhưng processing time ổn định, vấn đề thường nằm ở năng lực xử lý hoặc tải đồng thời. Nếu processing time tăng, cần xem kích thước source, rule/profile, server resource hoặc thay đổi engine.

### 1.2. Trạng thái task cần được biểu diễn rõ

Một mô hình trạng thái chung có thể gồm:

| Trạng thái | Ý nghĩa | Hành động của CI |
| --- | --- | --- |
| Submitted/Accepted | Server đã nhận task và cấp định danh. | Lưu task ID, bắt đầu theo dõi. |
| Queued/Pending | Task đang chờ worker. | Poll theo lịch; theo dõi queue age. |
| Processing | Worker đang phân tích. | Tiếp tục chờ trong deadline. |
| Completed | Analysis đã hoàn tất. | Đọc kết quả và gate của đúng task. |
| Failed | Server báo lỗi xử lý. | Thu thập lỗi, quyết định retry theo loại lỗi. |
| Cancelled | Task đã bị hủy. | Không coi là pass; xác minh lý do và revision. |
| Expired/Unknown | Task không còn truy vấn được hoặc trạng thái không rõ. | Đối chiếu server/log trước khi gửi task mới. |

Một số hệ thống không công khai trạng thái queue riêng. Khi đó, có thể suy ra queue wait từ thời điểm accepted và thời điểm processing bắt đầu nếu API/log có các timestamp tương ứng. Nếu không có, ghi nhận giới hạn quan sát và tránh khẳng định queue wait chính xác.

## 2. Vì sao hàng đợi phân tích kéo dài?

Queue dài thường là triệu chứng của mất cân bằng giữa tốc độ tạo task và năng lực xử lý. Nguyên nhân có thể nằm ở tải, cấu hình, kích thước analysis hoặc sự cố phụ thuộc.

### 2.1. Tạo task nhanh hơn khả năng xử lý

Khi nhiều pull request được push cùng lúc, mỗi event có thể tạo một analysis. Nếu server chỉ xử lý được một số task đồng thời, phần còn lại phải chờ. Một đợt merge lớn hoặc retry hàng loạt sau sự cố có thể tạo burst traffic.

### 2.2. Nhiều task không còn cần thiết

Một pull request có thể nhận nhiều commit liên tiếp. Nếu analysis của mọi commit đều chạy đến cuối, queue chứa task cũ dù kết quả của chúng không còn giúp reviewer ra quyết định. Các run cũ cũng có thể tiêu thụ worker trước khi task mới nhất được xử lý.

### 2.3. Analysis nặng hoặc phạm vi tăng

Queue có thể kéo dài khi mỗi task cần nhiều thời gian hơn:

- Số file hoặc module tăng.
- Scanner bật thêm rule hoặc analyzer.
- Build tạo thêm generated source hoặc bytecode.
- Dependency graph lớn hơn.
- Report coverage hoặc test artifacts tăng.
- Full branch scan bị chạy cho mọi pull request.
- Server phải phân tích lại dữ liệu lớn do cache/index không hiệu quả.

### 2.4. Năng lực server hoặc worker giảm

CPU, memory, disk I/O, database, network hoặc license/concurrency limit có thể giới hạn throughput. Worker restart, garbage collection kéo dài, database lock hoặc storage chậm cũng làm processing time tăng.

### 2.5. Polling và retry tạo thêm tải

Nếu mọi pipeline poll mỗi giây, số request trạng thái có thể lớn hơn nhiều so với số analysis. Khi API chậm, CI có thể retry đồng loạt và tạo thêm tải. Retry submit sau timeout không rõ trạng thái có thể tạo task trùng.

## 3. Đặt timeout theo từng giai đoạn

Một timeout tổng thể duy nhất khó giúp chẩn đoán. Nên có giới hạn cho submit, queue wait, processing wait, gate retrieval và toàn bộ job. Các giá trị cụ thể cần dựa trên số liệu thực tế và SLA của dịch vụ.

### 3.1. Các lớp timeout

| Timeout | Phạm vi | Hết thời gian thì làm gì? |
| --- | --- | --- |
| Submit timeout | Upload report và tạo task | Xác minh request có được server nhận trước khi submit lại. |
| Queue wait timeout | Thời gian task nằm chờ | Ghi nhận queue timeout, xem tải server và chính sách hủy. |
| Processing wait timeout | Thời gian worker xử lý | Kiểm tra task server-side; không giả định task đã dừng. |
| Gate retrieval timeout | Lấy kết quả quality gate sau analysis | Poll/retry đọc kết quả có giới hạn, dùng task identity. |
| API request timeout | Một lần gọi status/result endpoint | Retry có backoff nếu lỗi tạm thời. |
| Job/workflow timeout | Toàn bộ phần CI liên quan analysis | Kết thúc job với trạng thái chưa có kết quả nếu deadline hết. |

Timeout của client không nhất thiết hủy task phía server. Ví dụ, CI ngừng chờ sau 10 phút nhưng worker vẫn có thể tiếp tục phân tích và hoàn tất ở phút thứ 12. Nếu pipeline gửi task mới ngay, server có thể xử lý cả hai. Vì vậy cần tách ngừng chờ khỏi hủy task và kiểm tra trạng thái trước khi tạo analysis thay thế.

### 3.2. Phân bổ timeout budget

Ví dụ minh họa cho một PR pipeline:

| Giai đoạn | Budget minh họa |
| --- | ---: |
| Submit/upload | 2 phút |
| Queue wait | 4 phút |
| Processing | 8 phút |
| Đọc quality gate và hoàn tất callback | 1 phút |
| Dự phòng cho API retry/overhead | 2 phút |
| Tổng budget chờ analysis | 17 phút |

Đây không phải ngưỡng dùng chung. Một repository nhỏ có thể cần ít thời gian hơn; full branch scan có thể cần nhiều hơn. Hãy đo p50/p90/p95 theo loại analysis rồi đặt budget phù hợp.

### 3.3. Deadline tổng và timeout con

Mỗi bước nên nhận biết thời gian còn lại của deadline tổng. Nếu job chỉ còn 30 giây, không nên bắt đầu một lần poll với timeout 2 phút. Timeout con không được vượt thời gian còn lại.

Logic khái niệm:

~~~text
deadline = start_time + total_budget

while current_time < deadline:
    remaining = deadline - current_time
    request_timeout = min(api_timeout, remaining)
    status = poll_task(task_id, request_timeout)

    if status is completed:
        return fetch_gate(task_id)
    if status is failed:
        return ANALYSIS_FAILED

    wait(min(next_poll_delay, remaining))

return ANALYSIS_WAIT_TIMEOUT
~~~

Trong code thực tế, nên dùng monotonic clock để đo khoảng thời gian, tránh thay đổi đồng hồ hệ thống làm deadline nhảy lùi hoặc tiến. Deadline cần được truyền qua các bước để retry không vô tình kéo dài tổng thời gian vượt budget.

### 3.4. Timeout không phải kết quả chất lượng

Khi hết timeout, kết quả phải thể hiện INCOMPLETE hoặc trạng thái hạ tầng tương ứng. Không tự động coi analysis chưa trả về là gate pass hoặc gate fail. Gate chỉ được đánh giá khi có kết quả cuối và đủ bằng chứng.

## 4. Polling task theo lịch có kiểm soát

Polling là cách CI hỏi server xem task đã hoàn tất chưa. Poll quá dày tạo tải không cần thiết; poll quá thưa làm người dùng chờ thêm dù analysis đã xong.

### 4.1. Tránh polling theo vòng lặp ngắn cố định

Không nên gọi status endpoint liên tục trong vòng lặp không có delay. Một nhóm 500 pipeline poll mỗi giây có thể tạo 500 request/giây chỉ để hỏi trạng thái, dù số analysis thực tế ít hơn nhiều.

Thay vào đó:

- Đặt khoảng poll ban đầu hợp lý.
- Tăng dần khoảng chờ nếu task còn pending.
- Thêm jitter để các pipeline không poll đồng bộ.
- Tuân thủ Retry-After nếu server cung cấp.
- Giới hạn tổng thời gian và số request.
- Dừng polling ngay khi task vào trạng thái cuối.

### 4.2. Exponential backoff và jitter

Một lịch poll minh họa:

| Lần poll | Khoảng chờ trước lần tiếp theo |
| --- | --- |
| 1 | 2 giây |
| 2 | 4 giây |
| 3 | 8 giây |
| 4 | 12 giây |
| 5 trở đi | Tối đa 15 giây, có jitter |

Có thể dùng công thức:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + jitter
\]

Trong đó \(d_0\) là khoảng chờ ban đầu, \(d_{\max}\) là giới hạn trên và jitter là độ lệch ngẫu nhiên trong phạm vi được chọn. Cần chặn delay theo thời gian còn lại của deadline.

Backoff giảm request khi task chậm. Jitter tránh hiện tượng nhiều pipeline cùng poll ở các mốc giống nhau sau một đợt server phục hồi.

### 4.3. Tôn trọng Retry-After và rate limit

Nếu status API trả Retry-After hoặc thông tin rate limit, hãy tuân thủ. Không retry nhanh hơn chỉ vì CI muốn có kết quả sớm. Nếu API trả HTTP 429, cần giảm tốc độ gọi và ghi nhận throttling.

### 4.4. Phân biệt lỗi poll và trạng thái task

Một lần gọi status API bị timeout không có nghĩa task analysis bị timeout. Đây là hai việc khác nhau:

- API request timeout: CI chưa đọc được trạng thái.
- Task wait timeout: deadline tổng để đợi analysis đã hết.
- Task failed: server đã xác nhận xử lý thất bại.

Giữ riêng ba trạng thái giúp quyết định retry API, tiếp tục chờ hay điều tra scanner engine.

## 5. Tránh gửi analysis trùng

Một trong những nguyên nhân làm queue phình nhanh là nhiều pipeline cùng gửi một analysis tương đương.

### 5.1. Dùng task identity

Sau khi submit thành công, lưu task ID ngay cùng:

- Project key.
- Branch hoặc pull request ID.
- Commit SHA.
- Analysis type (PR, main, full scan).
- Scanner/tool version.
- Build/run ID.
- Thời điểm submit.

Nếu CI mất kết nối ngay sau khi submit và không nhận được response, hãy kiểm tra server/task history theo metadata trước khi gửi lại. Không thể giả định request chưa được nhận chỉ vì client không nhận được response.

### 5.2. Idempotency và deduplication

Nếu API hỗ trợ idempotency key, dùng khóa gắn với project, revision và loại analysis. Nếu không, có thể triển khai deduplication ở orchestration layer bằng cách kiểm tra task đang hoạt động cho cùng identity.

Không deduplicate chỉ dựa trên branch name. Hai commit khác nhau trên cùng branch cần được phân biệt. Ngược lại, hai webhook lặp cho cùng commit và cùng loại analysis có thể không cần tạo hai task.

### 5.3. Hạn chế retry submit mù quáng

Retry submit chỉ phù hợp khi biết request chưa được tiếp nhận hoặc thao tác có tính idempotent. Nếu trạng thái không rõ:

1. Giữ request/run ID và thời điểm gửi.
2. Tra cứu task theo project/revision nếu API hỗ trợ.
3. Chờ một khoảng ngắn có giới hạn để server ghi nhận task.
4. Chỉ submit lại khi xác định không có task tương ứng hoặc đã có quyết định thay thế.

Nếu không thể xác minh, báo trạng thái UNKNOWN_SUBMISSION để điều tra thay vì tự tạo thêm task.

## 6. Quản lý concurrency và backpressure

Timeout và polling kiểm soát thời gian chờ của một task. Concurrency và backpressure kiểm soát số task được tạo và đưa vào server.

### 6.1. Giới hạn số analysis đồng thời

Có thể giới hạn theo:

- Repository.
- Pull request.
- Project key.
- Nhóm runner.
- Loại analysis.
- Năng lực scanner server.

Giới hạn quá thấp làm queue ở CI tăng; giới hạn quá cao đẩy queue sang scanner server và làm mọi task chậm hơn. Hãy đo throughput và queue wait trước khi thay đổi concurrency.

### 6.2. Latest-wins cho pull request

Với PR, commit mới thường thay thế commit cũ trong cùng pull request. Có thể chỉ giữ một analysis đang được ưu tiên cho PR đó và hủy/đánh dấu superseded các run cũ nếu nền tảng hỗ trợ.

Không áp dụng latest-wins cho mọi loại task. Nightly scan, release analysis, audit và benchmark có thể cần lưu từng lần chạy. Dùng concurrency group riêng theo loại workflow.

### 6.3. Backpressure ở phía CI

Khi scanner server quá tải, CI có thể:

- Giới hạn số task được submit cùng lúc.
- Xếp hàng submit ở orchestration layer.
- Tạm dừng tạo task mới khi queue age vượt ngưỡng.
- Ưu tiên PR cần review trước release theo policy.
- Hợp nhất trigger trùng revision.
- Giảm tần suất full scan và chuyển một số kiểm tra sang lịch định kỳ.

Backpressure cần có timeout và fairness. Nếu chỉ chặn task mới mà không có hàng đợi công bằng, một repository lớn có thể chiếm toàn bộ slot.

### 6.4. Tách loại analysis theo mức cần phản hồi

| Loại analysis | Chính sách gợi ý |
| --- | --- |
| PR analysis | Ưu tiên phản hồi sớm, giới hạn một run mới nhất cho mỗi PR. |
| Main branch analysis | Bảo đảm chạy sau merge, không bị bỏ qua bởi PR burst. |
| Nightly/full scan | Xếp lịch ngoài giờ cao điểm, có concurrency riêng. |
| Release analysis | Có slot và deadline theo lịch phát hành. |
| Ad hoc/manual scan | Giới hạn quota hoặc ưu tiên thấp hơn công việc bắt buộc. |

Không nên để các scan thủ công hoặc full scan chiếm hết worker khiến PR checks phải chờ quá lâu.

## 7. Ước lượng năng lực xử lý

Để tránh queue kéo dài, cần hiểu mối quan hệ giữa tốc độ tạo task, số worker và thời gian xử lý.

### 7.1. Arrival rate và service rate

Gọi:

- \(\lambda\): số analysis đến trung bình trong một đơn vị thời gian.
- \(\mu\): năng lực xử lý trung bình của một worker trong cùng đơn vị.
- \(c\): số worker xử lý đồng thời.

Tổng năng lực xử lý lý thuyết là \(c\mu\). Khi \(\lambda\) tiến gần hoặc vượt \(c\mu\), queue sẽ tăng. Trong thực tế, thời gian xử lý có biến động và tài nguyên dùng chung có thể làm throughput thấp hơn ước lượng đơn giản.

Hệ số sử dụng gần đúng:

\[
\rho = \frac{\lambda}{c\mu}
\]

Khi \(\rho\) tiến sát 1, một lượng tải tăng nhỏ cũng có thể làm queue wait tăng mạnh. Không nên vận hành lâu dài ở mức gần 100% capacity nếu cần phản hồi ổn định cho PR.

### 7.2. Little's Law

Trong hệ thống ổn định, định luật Little mô tả:

\[
L = \lambda W
\]

Trong đó \(L\) là số task trung bình trong hệ thống, \(\lambda\) là throughput/arrival rate và \(W\) là thời gian trung bình một task ở trong hệ thống. Nếu throughput gần như cố định mà số task tồn đọng tăng, thời gian chờ trung bình cũng tăng.

Ví dụ minh họa: nếu server xử lý trung bình 12 analysis mỗi giờ và có trung bình 6 task trong hệ thống, thời gian lưu trung bình xấp xỉ 0,5 giờ. Con số này bao gồm queue và processing theo phạm vi hệ thống được đo; không phải riêng thời gian xử lý của worker.

### 7.3. Dùng percentile thay vì chỉ average

Average có thể che các task rất chậm. Theo dõi:

- p50: trải nghiệm điển hình.
- p90/p95: thời gian của phần lớn task chậm.
- p99: đuôi phân phối và các trường hợp rất chậm.

Đo riêng queue wait và processing time theo PR/main/nightly, project size, scanner version và branch. Timeout nên dựa trên percentile cùng mức dự phòng, không chỉ dựa trên một giá trị trung bình.

## 8. Xác định SLO cho thời gian analysis

SLO là mục tiêu vận hành để đánh giá chất lượng dịch vụ, ví dụ tỷ lệ PR analysis hoàn tất trong một khoảng thời gian. SLO cần phản ánh nhu cầu review và khả năng xử lý thực tế.

Một SLO minh họa:

| Chỉ số | Mục tiêu ví dụ |
| --- | --- |
| PR analysis completed trong 10 phút | 90% |
| PR analysis completed trong 15 phút | 98% |
| Queue wait p95 | Dưới 3 phút |
| Analysis task failed do server | Dưới 1% |
| Task stale/superseded | Theo dõi, không tính như analysis lỗi nếu chính sách chủ động hủy |

Các con số chỉ là ví dụ, không phải chuẩn chung. Nhóm cần thống nhất:

- Đo từ thời điểm submit hay từ lúc build bắt đầu?
- Có tính thời gian runner queue không?
- Task bị superseded có nằm trong mẫu số không?
- Full scan có chung SLO với PR analysis không?
- Task lỗi hạ tầng được phân loại thế nào?

Không nên thay đổi cách tính SLO giữa các tháng mà không ghi nhận, vì xu hướng sẽ mất ý nghĩa.

### 8.1. Error budget

Nếu SLO không đạt, nhóm có thể tạm ưu tiên cải thiện độ ổn định và capacity thay vì thêm nhiều rule hoặc tăng scan scope cùng lúc. Error budget giúp xác định mức độ có thể chấp nhận của các lần chậm/lỗi trước khi cần thay đổi vận hành.

Ví dụ, nếu PR analysis p95 vượt SLO liên tục, có thể:

- Giảm task trùng do webhook/retry.
- Chuyển full scan sang lịch riêng.
- Tăng worker hoặc tối ưu database nếu có bằng chứng bottleneck.
- Tối ưu scanner configuration và cache.
- Điều chỉnh concurrency theo loại analysis.

## 9. Tối ưu thời gian processing

Queue wait không phải lúc nào cũng là nguyên nhân. Nếu processing time tăng, cần giảm công việc không cần thiết hoặc cải thiện tài nguyên và cấu hình.

### 9.1. Chọn đúng phạm vi phân tích

- PR analysis tập trung vào mã mới/diff theo khả năng của scanner.
- Main branch analysis chạy theo chính sách branch.
- Full scan chạy theo lịch hoặc khi có thay đổi cấu hình lớn.
- Module độc lập có thể phân tích song song nếu scanner và report aggregation hỗ trợ.

Không thu hẹp source scope tới mức bỏ sót mã cần kiểm tra chỉ để đạt timeout. Phạm vi phải tuân theo policy chất lượng.

### 9.2. Cache và incremental analysis

Cache có thể giảm thời gian tải dependency, build hoặc index. Cần xác minh cache key bao gồm những input ảnh hưởng kết quả như commit/source, tool version, rule profile, compiler và dependency lockfile.

Cache không được thay thế bằng chứng bắt buộc. Nếu scanner không hỗ trợ incremental analysis an toàn hoặc cache bị invalid, chạy lại đầy đủ theo cơ chế được hỗ trợ.

### 9.3. Tối ưu dữ liệu gửi lên

- Không upload artifact không liên quan tới analysis.
- Tránh gửi report trùng hoặc report của revision cũ.
- Dùng compression/transport phù hợp nếu scanner hỗ trợ.
- Tách report theo module khi server có cơ chế tổng hợp đúng.
- Giữ bytecode và coverage report cần thiết cho semantic analysis.

### 9.4. Profile và rule cost

Một số rule/analyzer có chi phí cao hơn. Không tắt rule quan trọng chỉ để giảm thời gian. Có thể phân loại:

- Rule bắt buộc trong PR.
- Rule chuyên sâu chạy trên main/nightly.
- Kiểm tra dependency/security cần lịch riêng nếu không ảnh hưởng yêu cầu release.

Mọi thay đổi phải bảo đảm policy vẫn được đáp ứng. Nếu chuyển một kiểm soát khỏi PR sang nightly, nhóm cần đánh giá rủi ro của khoảng thời gian trước khi phát hiện.

## 10. Xử lý task cũ, stale và cancellation

Task cũ có thể tiếp tục xử lý sau khi pipeline đã hết thời gian chờ hoặc commit mới đã được push. Cần có chính sách task lifecycle rõ ràng.

### 10.1. Không nhầm timeout client với cancellation server

Client timeout chỉ kết thúc việc chờ của client. Để hủy server task, cần API hoặc cơ chế cancellation được scanner hỗ trợ. Nếu không có, task có thể tiếp tục và tiêu thụ capacity.

### 10.2. Xác minh trước khi submit task thay thế

Nếu task cũ đang pending hoặc processing:

- Kiểm tra task thuộc commit nào.
- Xác định task còn cần thiết không.
- Nếu revision đã bị thay thế, đánh dấu stale/superseded theo policy.
- Hủy server-side nếu được hỗ trợ và an toàn.
- Nếu không hủy được, ngăn kết quả cũ cập nhật trạng thái của revision mới.

### 10.3. Ngăn stale result

Khi task hoàn tất, so sánh commit SHA trong metadata analysis với head SHA hiện tại của PR/branch. Chỉ publish gate cho revision tương ứng. Một task cũ hoàn tất muộn không được ghi đè trạng thái của commit mới.

### 10.4. Cleanup và retention

Task bị hủy hoặc hết hạn vẫn có thể để lại log, temporary data hoặc record trên server. Cần biết retention policy, cách truy vấn task cũ và cách dọn tài nguyên theo hướng dẫn của nền tảng. Không xóa dữ liệu audit cần thiết để điều tra.

## 11. Ví dụ CI orchestration có timeout và backoff

Ví dụ YAML khái niệm:

~~~yaml
inspection:
  submit:
    request-timeout-seconds: 120
    idempotency-key: PROJECT-COMMIT-ANALYSIS_TYPE

  wait:
    total-timeout-seconds: 900
    initial-poll-seconds: 2
    max-poll-seconds: 15
    backoff: exponential
    jitter: true
    respect-retry-after: true

  concurrency:
    pr-group: PROJECT-PULL_REQUEST_ID
    max-active-per-pr: 1
    cancel-superseded: true

  result:
    require-task-completed: true
    require-revision-match: true
    missing-result: INCOMPLETE
    timeout-result: INCOMPLETE
~~~

Tên field chỉ minh họa ý tưởng, không phải cú pháp chung của một CI provider. Khi triển khai, dùng concurrency, timeout và cancellation mechanism mà nền tảng hỗ trợ.

Pseudo-code:

~~~text
task = submit_analysis(revision, idempotency_key)

if task is accepted:
    save(task.id, revision, submitted_at)
else if submission_state_is_unknown:
    task = lookup_existing_task(project, revision)
    if task is not found:
        return UNKNOWN_SUBMISSION

deadline = monotonic_now() + total_wait_budget
delay = initial_poll_delay

while monotonic_now() < deadline:
    remaining = deadline - monotonic_now()
    response = get_task_status(task.id, min(api_timeout, remaining))

    if response.status == completed:
        if response.revision != expected_revision:
            return STALE
        return get_quality_gate(task.id)

    if response.status in [failed, cancelled]:
        return map_terminal_status(response)

    wait_with_jitter(min(delay, remaining))
    delay = min(delay * 2, max_poll_delay)

return INCOMPLETE
~~~

Trong triển khai thật, xử lý riêng HTTP 429, 5xx, authentication failure và task status unknown. Không áp dụng cùng retry policy cho lỗi xác thực cố định và lỗi mạng tạm thời.

## 12. Quan sát queue và tìm bottleneck

Để giảm queue wait, cần đo cả phía CI và server.

### 12.1. Metrics nên thu thập

| Metric | Ý nghĩa |
| --- | --- |
| Queue depth | Số task đang chờ xử lý. |
| Oldest queue age | Tuổi của task chờ lâu nhất. |
| Queue wait p50/p95/p99 | Phân phối thời gian chờ worker. |
| Processing time p50/p95/p99 | Thời gian engine thực sự xử lý. |
| End-to-end latency | Từ submit tới kết quả cuối. |
| Arrival rate | Số task được submit trong một khoảng thời gian. |
| Completion throughput | Số task hoàn tất trong một khoảng thời gian. |
| Active workers | Số worker đang xử lý. |
| Worker utilization | Mức sử dụng tài nguyên worker. |
| Failure/timeout rate | Tỷ lệ task hoặc request lỗi. |
| Poll request rate | Số request kiểm tra trạng thái. |
| Duplicate task rate | Tỷ lệ task trùng project/revision/type. |
| Superseded task count | Task bị thay thế trước khi hoàn tất. |

### 12.2. Phân tích queue age

Queue depth chỉ cho biết có bao nhiêu task chờ, không cho biết task lâu nhất đã chờ bao lâu. Một queue có 20 task mới có thể ít nghiêm trọng hơn queue có 2 task đã chờ 40 phút.

Theo dõi oldest queue age và số task vượt ngưỡng. Nếu queue depth thấp nhưng queue age cao, có thể worker bị treo, task bị lock hoặc một loại analysis không được scheduler chọn.

### 12.3. Correlate theo task ID

Mỗi log phía CI nên có:

- Pipeline/workflow run ID.
- Commit SHA và branch/PR.
- Project key.
- Analysis task ID.
- Thời điểm submit, accepted, first processing và completed nếu có.
- Poll attempt count và API status.
- Timeout budget và thời gian còn lại.
- Scanner, server và adapter version.

Task ID là khóa tương quan giữa CI log, scanner log và server processing record. Nếu không có task ID, việc phân biệt request timeout với task failure rất khó.

## 13. Phân tích tình huống queue kéo dài

### Tình huống A: Queue wait tăng, processing time ổn định

Triệu chứng:

- p95 queue wait tăng từ 1 phút lên 12 phút.
- Processing time vẫn quanh 5 phút.
- Arrival rate tăng sau khi nhiều nhóm bật PR analysis.

Khả năng: task đến nhanh hơn năng lực worker. Hành động:

1. Kiểm tra task trùng và run cũ.
2. Giới hạn concurrency theo PR/repository.
3. Tách full scan khỏi queue PR.
4. Đánh giá thêm worker hoặc capacity.
5. Theo dõi queue age và p95 sau thay đổi.

### Tình huống B: Queue wait thấp, processing time tăng

Triệu chứng:

- Task bắt đầu xử lý nhanh.
- Processing time tăng sau khi nâng scanner hoặc bật thêm rule.
- CPU/memory/DB load tăng.

Khả năng: mỗi task nặng hơn hoặc server resource bị giới hạn. Hành động:

1. So sánh tool/profile version.
2. Kiểm tra source file/LOC/module count.
3. Xem rule/analyzer có chi phí cao.
4. Kiểm tra database, storage và worker resource.
5. Benchmark trên cùng revision để xác định regression.

### Tình huống C: CI timeout nhưng task vẫn chạy trên server

Triệu chứng:

- Job CI kết thúc với timeout.
- Task ID vẫn ở trạng thái processing.
- Retry tạo thêm task cho cùng commit.

Khả năng: client timeout bị nhầm với server cancellation. Hành động:

1. Tra cứu task theo ID và revision.
2. Không submit lại khi trạng thái task cũ chưa rõ.
3. Dùng API cancellation nếu có và được phép.
4. Đặt idempotency/deduplication.
5. Tách trạng thái wait timeout khỏi task failure.

### Tình huống D: Queue đầy sau một đợt retry

Triệu chứng:

- Scanner server phục hồi sau outage.
- Nhiều CI job cùng retry trong một thời điểm.
- Queue tăng nhanh hơn throughput.

Khả năng: retry storm. Hành động:

1. Dùng exponential backoff và jitter.
2. Tuân thủ rate limit/Retry-After.
3. Giới hạn số lần retry và concurrency.
4. Ưu tiên task cần thiết cho merge/release.
5. Tạm ngừng retry tự động khi circuit breaker mở.

## 14. Retry, circuit breaker và bảo vệ dịch vụ

Retry giúp vượt qua lỗi tạm thời nhưng có thể làm tình trạng quá tải tệ hơn nếu mọi client retry đồng thời.

### 14.1. Chỉ retry lỗi phù hợp

| Lỗi | Hành động |
| --- | --- |
| HTTP 429 / rate limit | Chờ theo Retry-After, giảm tốc độ gọi. |
| HTTP 5xx tạm thời | Retry có giới hạn, backoff và jitter. |
| Network timeout khi poll | Retry poll trong deadline tổng. |
| Authentication/authorization failure | Không retry liên tục; sửa credentials/permission. |
| Invalid project/scope/configuration | Không retry; sửa cấu hình. |
| Analysis task failed do source/tool error | Xem lỗi cụ thể; không submit lại mù quáng. |
| Client wait timeout nhưng task vẫn processing | Tra cứu task cũ trước khi submit mới. |
| Quality gate failed | Không retry như lỗi hạ tầng; xử lý finding/metric. |

### 14.2. Circuit breaker

Circuit breaker tạm ngừng gọi một dịch vụ khi tỷ lệ lỗi vượt ngưỡng, cho phép hệ thống phục hồi và tránh tạo thêm tải. Các trạng thái thường gồm:

- Closed: request được phép đi qua.
- Open: tạm chặn request mới trong thời gian cooldown.
- Half-open: cho một số request thử để kiểm tra dịch vụ đã phục hồi chưa.

Khi circuit breaker mở, CI phải ghi trạng thái analysis chưa thể đánh giá và xử lý theo policy. Không chuyển gate thành pass chỉ vì scanner endpoint đang lỗi.

### 14.3. Giới hạn retry tổng thể

Retry cần có:

- Số lần thử tối đa.
- Deadline tổng.
- Backoff và jitter.
- Phân loại lỗi retryable/non-retryable.
- Idempotency hoặc tra cứu trạng thái trước khi lặp side effect.
- Log attempt và nguyên nhân.

Không kết hợp nhiều tầng retry không kiểm soát. Ví dụ HTTP client retry 3 lần, wrapper retry 3 lần và CI retry job 3 lần có thể tạo tới 27 request/task cho một thao tác.

## 15. Thiết kế dashboard và cảnh báo vận hành

Dashboard nên giúp phân biệt queue bottleneck với processing bottleneck.

Một bảng theo loại analysis:

| Loại | Queue wait p95 | Processing p95 | End-to-end p95 | Số task chờ |
| --- | ---: | ---: | ---: | ---: |
| PR | 3 phút | 6 phút | 10 phút | 18 |
| Main | 4 phút | 8 phút | 13 phút | 7 |
| Nightly | 9 phút | 22 phút | 34 phút | 31 |

Số liệu minh họa. Dashboard thực tế cần lọc theo project, repository, branch, scanner version và thời gian.

Cảnh báo có thể kích hoạt khi:

- Oldest queue age vượt ngưỡng.
- Queue depth tăng liên tục qua nhiều chu kỳ.
- Queue wait p95 vượt SLO.
- Completion throughput thấp hơn arrival rate kéo dài.
- Active worker giảm bất thường.
- Error/timeout hoặc HTTP 429 tăng.
- Poll request rate tăng đột biến.
- Duplicate task rate cao.

Không nên chỉ cảnh báo khi queue depth vượt một con số cố định. Cần kết hợp age, throughput, loại analysis và thời điểm cao điểm.

## 16. Những lỗi thiết kế thường gặp

**Dùng một timeout rất dài cho toàn bộ workflow:** lỗi treo khó phát hiện và runner bị chiếm lâu. Đặt timeout theo giai đoạn và deadline tổng.

**Coi upload thành công là analysis hoàn tất:** server mới chỉ nhận task. Chờ đúng task ID tới trạng thái cuối.

**Poll mỗi giây:** tạo tải lớn khi có nhiều pipeline. Dùng backoff, jitter và Retry-After.

**Retry submit sau mọi timeout:** có thể tạo task trùng nếu server đã nhận request. Tra cứu task trước khi submit lại.

**Nhầm API timeout với task timeout:** một request status lỗi không chứng minh analysis thất bại. Giữ trạng thái riêng.

**Đặt concurrency quá cao:** queue chuyển sang server và processing chậm hơn. Đo throughput và utilization trước khi tăng.

**Đặt concurrency quá thấp:** task chờ ở CI dù server còn capacity. Tối ưu theo loại analysis và fairness.

**Cho full scan tranh slot với PR:** reviewer phải chờ tác vụ không cần phản hồi tức thời. Tách queue hoặc lịch.

**Hủy task chỉ vì client ngừng chờ:** task có thể vẫn cần thiết hoặc đang xử lý. Kiểm tra revision và server-side cancellation semantics.

**Dùng average để đặt timeout:** các task đuôi dài bị timeout liên tục. Theo dõi p90/p95/p99.

**Không đo queue wait riêng:** không biết chậm do scheduler hay engine. Ghi timestamp từng giai đoạn.

**Retry nhiều tầng:** tạo retry storm. Đặt một chính sách retry tổng và giới hạn attempt.

**Cho gate pass khi task chưa có kết quả:** thiếu bằng chứng bị hiểu nhầm là đạt. Trả INCOMPLETE/ERROR/STALE.

## 17. Checklist giới hạn thời gian chờ và tránh queue kéo dài

- [ ] Mỗi analysis có task ID và metadata project/branch/commit.
- [ ] Submit, queue wait, processing, gate retrieval và end-to-end time được đo riêng.
- [ ] Có timeout riêng cho request, queue wait, processing wait và job tổng.
- [ ] Deadline tổng được truyền xuống các bước poll/retry.
- [ ] Client wait timeout được phân biệt với server-side task cancellation.
- [ ] Polling có backoff, jitter, giới hạn request và tôn trọng Retry-After.
- [ ] Không poll liên tục trong vòng lặp không delay.
- [ ] Trạng thái task accepted, queued, processing, completed, failed và cancelled được phân biệt.
- [ ] Khi submit response không rõ, tra cứu task trước khi gửi lại.
- [ ] Có idempotency/deduplication theo project, revision và analysis type nếu hỗ trợ.
- [ ] PR concurrency group giới hạn run trùng và xử lý superseded theo policy.
- [ ] Nightly, release, main và PR analysis có concurrency policy phù hợp.
- [ ] Backpressure bảo vệ scanner server khi queue age hoặc utilization tăng.
- [ ] Queue depth, oldest age, arrival rate, throughput và active workers được theo dõi.
- [ ] Queue wait và processing time có p50/p95/p99.
- [ ] SLO được định nghĩa riêng theo loại analysis và cách tính rõ ràng.
- [ ] Retry phân loại lỗi, có max attempts, backoff, jitter và deadline.
- [ ] Circuit breaker không biến lỗi hạ tầng thành gate pass.
- [ ] Kết quả chỉ được publish cho đúng commit/revision và analysis task.
- [ ] Task timeout, stale hoặc thiếu kết quả được thể hiện là chưa đủ bằng chứng.
- [ ] Dashboard có thể phân biệt queue bottleneck, processing bottleneck và retry storm.

Giới hạn thời gian chờ hiệu quả cần kết hợp timeout, polling có kiểm soát, deduplication, concurrency và backpressure. Đo riêng queue wait với processing time giúp xác định đúng bottleneck; task ID và revision giúp tránh gửi trùng hoặc dùng kết quả cũ; SLO và percentile giúp đặt timeout dựa trên dữ liệu. Khi pipeline không nhận được kết quả cuối trong deadline, trạng thái phải thể hiện rõ là chưa đủ bằng chứng để đánh giá quality gate.
