# Phân biệt tác vụ được tiếp nhận với tác vụ đã hoàn thành

Trong hệ thống bất đồng bộ, một request có thể được chấp nhận để xử lý trước khi công việc thực sự kết thúc. Ví dụ, người dùng gửi yêu cầu xuất báo cáo; API kiểm tra quyền, lưu yêu cầu vào hàng đợi và trả về mã tác vụ. Việc tạo file báo cáo có thể diễn ra sau đó vài giây hoặc vài phút. Nếu client hiểu response tiếp nhận là kết quả hoàn thành, giao diện có thể hiển thị thành công quá sớm, cho phép tải một file chưa tồn tại hoặc bỏ qua lỗi xảy ra trong quá trình xử lý.

Thiết kế test cần phân biệt rõ **request đã được tiếp nhận**, **tác vụ đang xử lý** và **tác vụ đã hoàn thành**. Mỗi trạng thái phải có ý nghĩa, điều kiện chuyển tiếp và cách quan sát được xác định trong hợp đồng. Test cần kiểm tra response ban đầu, tài nguyên theo dõi tác vụ, trạng thái cuối, kết quả nghiệp vụ và các side effect liên quan.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Bài viết này hướng dẫn mô hình hóa vòng đời tác vụ bất đồng bộ, thiết kế API và test cho trạng thái accepted/completed, xử lý polling hoặc callback, kiểm tra timeout/retry/cancel và kiểm soát các tình huống race condition.

## 1. Tiếp nhận không đồng nghĩa hoàn thành

Một request đồng bộ thường chỉ trả response sau khi thao tác chính đã hoàn tất hoặc thất bại. Với request bất đồng bộ, server có thể xác nhận đã nhận yêu cầu và sẽ xử lý sau. Hai mốc này khác nhau:

- **Accepted:** hệ thống đã tiếp nhận yêu cầu theo bảo đảm được hợp đồng công bố. Tác vụ có thể đang chờ hoặc chưa bắt đầu thực thi.
- **Queued:** tác vụ đã được đưa vào hàng đợi hoặc một cơ chế lập lịch.
- **Running:** worker đã bắt đầu thực hiện công việc.
- **Completed / Succeeded:** công việc kết thúc thành công và kết quả có thể được truy cập theo hợp đồng.
- **Failed:** công việc kết thúc với lỗi không thể tự phục hồi theo chính sách hiện tại.
- **Cancelled:** công việc đã được hủy và hệ thống xác nhận không tiếp tục thực hiện phần việc còn lại theo quy tắc.
  
Một response báo accepted không tự chứng minh rằng công việc đã chạy, càng không chứng minh kết quả đã sẵn sàng. Hợp đồng cần nêu accepted bảo đảm điều gì: request đã qua validation, job đã được lưu bền vững, job đã được publish, hay chỉ mới được đưa vào bộ lập lịch trong bộ nhớ.

Nếu server trả accepted nhưng mất job khi restart, đó có thể là vi phạm durability nếu hợp đồng hứa lưu bền vững. Nếu hợp đồng chỉ hứa tiếp nhận tạm thời, test phải phản ánh đúng mức bảo đảm đó. Không suy diễn guarantee chỉ từ tên trạng thái.

## 2. HTTP response cho thao tác bất đồng bộ

HTTP 202 Accepted thường được dùng khi request đã được chấp nhận để xử lý nhưng xử lý chưa hoàn tất. Response có thể chứa job ID, URL để theo dõi trạng thái và thông tin polling. 202 không có nghĩa tác vụ chắc chắn đã thành công; kết quả cuối cần được lấy qua cơ chế khác.

Ví dụ:

~~~http
POST /reports
Content-Type: application/json

{
  "reportType": "monthly",
  "month": "2026-11"
}
~~~

Response minh họa:

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/J-8421
Retry-After: 3
Content-Type: application/json

{
  "jobId": "J-8421",
  "status": "ACCEPTED",
  "statusUrl": "/jobs/J-8421"
}
~~~

Client truy vấn trạng thái:

~~~http
GET /jobs/J-8421
~~~

Khi đang chạy:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "J-8421",
  "status": "RUNNING",
  "progress": 45
}
~~~

Khi hoàn thành:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "J-8421",
  "status": "SUCCEEDED",
  "resultUrl": "/reports/R-192"
}
~~~

Đây chỉ là một mẫu hợp đồng. API có thể dùng response body hoặc header khác; test phải theo tài liệu thực tế.

### 2.1. Phân biệt các mã phản hồi

| Mã phản hồi | Ý nghĩa thường gặp | Điều cần kiểm tra |
|---|---|---|
| 200 OK | Request đã được xử lý và có response thành công | Kết quả đồng bộ đã sẵn sàng theo hợp đồng |
| 201 Created | Một resource đã được tạo | Resource được tạo là gì; việc tạo resource có đồng nghĩa job hoàn tất không |
| 202 Accepted | Request được chấp nhận để xử lý tiếp | Chưa kết luận thành công cuối; phải có cách theo dõi hoặc nhận kết quả |
| 400 Bad Request | Request sai cú pháp hoặc tham số | Không tạo job nếu validation thất bại trước tiếp nhận |
| 401 / 403 | Chưa xác thực hoặc không có quyền | Không tiếp nhận công việc trái phép |
| 409 Conflict | Request xung đột với trạng thái hoặc thao tác hiện tại | Xử lý duplicate, trạng thái không cho phép hoặc idempotency theo contract |
| 429 Too Many Requests | Vượt giới hạn tần suất | Không tạo job ngoài chính sách; có thể có Retry-After |
| 5xx | Lỗi phía server | Phân biệt lỗi trước khi tiếp nhận với lỗi sau khi job đã được ghi nhận |

Không nên chỉ dựa vào status code để kết luận job đã được tạo hay chưa. Ví dụ, client có thể nhận 500 do response bị lỗi sau khi job đã được lưu. Khi retry, server phải có chính sách idempotency hoặc khả năng truy vấn để tránh tạo job trùng.

### 2.2. Response ban đầu cần mang thông tin gì?

Tùy hợp đồng, response tiếp nhận có thể bao gồm:

- Job ID duy nhất.
- Trạng thái ban đầu.
- Status URL hoặc Location header.
- Retry-After hoặc gợi ý polling.
- Thời điểm tiếp nhận.
- Request/correlation ID.
- Thông tin idempotency hoặc replay nếu request đã được gửi trước đó.

Test cần xác minh các định danh này nhất quán. Job ID trong response phải truy vấn được; status URL phải trỏ tới đúng job; correlation ID cần nối được log tiếp nhận với log xử lý.

## 3. Mô hình vòng đời tác vụ

Một mô hình đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    RUNNING --> FAILED
    ACCEPTED --> CANCELLED
    QUEUED --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
~~~

Sơ đồ minh họa một số trạng thái phổ biến. Hệ thống thực tế có thể gộp ACCEPTED và QUEUED, hoặc có thêm SCHEDULED, PAUSED, EXPIRED, PARTIALLY_SUCCEEDED hay COMPENSATING. Cần lấy state machine từ yêu cầu và thiết kế thật.

### 3.1. Định nghĩa trạng thái rõ ràng

| Trạng thái | Ý nghĩa cần thống nhất | Có phải trạng thái cuối? |
|---|---|---|
| ACCEPTED | Request đã được tiếp nhận theo guarantee đã công bố | Không |
| QUEUED | Đang chờ worker hoặc thời điểm thực thi | Không |
| RUNNING | Công việc đang thực thi | Không |
| RETRY_WAIT | Chờ lần thử tiếp theo sau lỗi có thể retry | Không |
| CANCEL_REQUESTED | Đã nhận yêu cầu hủy nhưng chưa xác nhận dừng | Không |
| SUCCEEDED | Công việc hoàn thành thành công | Có |
| FAILED | Công việc kết thúc thất bại | Có, trừ khi có thao tác retry thủ công |
| CANCELLED | Hủy đã hoàn tất theo chính sách | Có |
| EXPIRED | Job hoặc kết quả hết thời hạn theo hợp đồng | Thường có |

Một số trạng thái có thể được gọi tên khác nhau. Điều quan trọng là xác định trạng thái nào chỉ mô tả việc tiếp nhận, trạng thái nào phản ánh đang thực thi và trạng thái nào chứng minh kết quả cuối.

### 3.2. Chuyển trạng thái hợp lệ và không hợp lệ

Test cần kiểm tra cả chuyển tiếp được phép lẫn chuyển tiếp bị cấm. Ví dụ:

- ACCEPTED sang QUEUED: hợp lệ nếu job được đưa vào lịch.
- QUEUED sang RUNNING: hợp lệ khi worker nhận việc.
- RUNNING sang SUCCEEDED: hợp lệ khi kết quả được commit.
- RUNNING sang FAILED: hợp lệ khi lỗi kết thúc và không còn retry.
- SUCCEEDED sang RUNNING: thường không hợp lệ nếu không có cơ chế tạo lần chạy mới.
- CANCELLED sang SUCCEEDED: không hợp lệ nếu cancellation đã được xác nhận hoàn tất.
- FAILED sang RETRY_WAIT: chỉ hợp lệ nếu lỗi retryable và policy cho phép.

Nếu hệ thống cho phép retry job đã FAILED, cần định nghĩa đó là cùng job có attempt mới hay một job mới liên kết với job gốc. Test không nên coi trạng thái terminal tự động quay lại RUNNING nếu chưa có quy tắc.

## 4. Tài nguyên theo dõi job và kết quả

Một API bất đồng bộ thường tách resource yêu cầu, job và kết quả. Chúng có thể có vòng đời khác nhau.

Ví dụ:

- Request tạo báo cáo được tiếp nhận.
- Job xử lý báo cáo đang chạy.
- Job hoàn tất và tạo report resource.
- Report có thể được tải trong thời hạn nhất định.
- Job metadata có thể được giữ lâu hơn hoặc ngắn hơn file kết quả.

Test cần xác định job status và result availability không bị đánh đồng.

### 4.1. Kiểm tra result readiness

Khi status là ACCEPTED, QUEUED hoặc RUNNING, result URL có thể chưa tồn tại hoặc chưa được phép truy cập. Khi status là SUCCEEDED, kết quả phải sẵn sàng theo guarantee công bố.

| Trạng thái job | Kết quả kỳ vọng với result endpoint |
|---|---|
| ACCEPTED | Chưa có kết quả; response theo contract, không trả file hoàn chỉnh giả |
| QUEUED | Chưa có kết quả |
| RUNNING | Chưa có kết quả cuối; có thể có progress hoặc partial output nếu hỗ trợ |
| SUCCEEDED | Kết quả tồn tại và có thể truy cập theo quyền |
| FAILED | Có thông tin lỗi an toàn; không trả kết quả thành công giả |
| CANCELLED | Không trả kết quả hoàn chỉnh nếu job bị hủy trước commit |
| EXPIRED | Trả trạng thái hết hạn hoặc lỗi resource theo hợp đồng |

Nếu job status chuyển SUCCEEDED trước khi file hoặc resource kết quả được commit và truy cập được, client có thể nhận trạng thái thành công nhưng tải kết quả thất bại. Test cần kiểm tra tính nhất quán giữa status cuối và availability của kết quả.

### 4.2. Job ID và quyền truy cập

Job ID không nên được coi là bằng chứng xác thực. Người dùng chỉ được xem trạng thái hoặc kết quả thuộc phạm vi quyền của họ. Test cần xác minh:

- User A không đọc được job của user B chỉ bằng cách đổi ID.
- Tenant scope được áp dụng cả trên status endpoint và result endpoint.
- Job ID không thể đoán dễ dàng nếu hợp đồng yêu cầu định danh khó đoán.
- Response không làm lộ dữ liệu đầu vào, lỗi nội bộ hoặc thông tin nhạy cảm.
- Khi quyền của người dùng bị thu hồi trong lúc job chạy, chính sách truy cập kết quả được áp dụng nhất quán.

## 5. Polling trạng thái

Polling là cách client định kỳ gọi status endpoint để biết job đã tiến triển đến đâu. Polling cần có quy tắc về chu kỳ, giới hạn, terminal state và xử lý response lỗi.

### 5.1. Hành vi polling

- Status endpoint trả trạng thái hiện tại của đúng job.
- Trạng thái có thể giữ nguyên giữa hai lần poll nếu chưa có tiến triển.
- Client không được diễn giải ACCEPTED hoặc RUNNING là hoàn tất.
- Khi status terminal, client dừng polling theo hợp đồng.
- Retry-After hoặc polling interval được tôn trọng nếu có.
- Polling quá nhanh không làm hệ thống tạo thêm job hoặc thay đổi trạng thái nghiệp vụ.
- Polling job không tồn tại hoặc hết hạn trả lỗi đúng contract.

### 5.2. Eventual consistency

Status store và worker có thể cập nhật ở các thành phần khác nhau. Vì vậy, ngay sau response 202, status endpoint có thể tạm thời chưa thấy job nếu kiến trúc cho phép độ trễ nhất định. Nhưng mức trễ và guarantee phải được định nghĩa.

Nếu hợp đồng hứa job có thể truy vấn ngay sau khi accepted, test phải xác minh điều đó. Nếu hệ thống có eventual consistency với thời gian hội tụ tối đa, test nên chờ trong giới hạn được quy định thay vì yêu cầu trạng thái mới xuất hiện ngay lập tức.

Không dùng sleep cố định làm oracle. Dùng polling có deadline, khoảng chờ tăng dần hoặc điều kiện đồng bộ có thể quan sát. Khi hết deadline, test phải báo lỗi rõ ràng kèm trạng thái cuối đã quan sát.

### 5.3. Polling không làm thay đổi job

GET status nên là thao tác đọc. Gọi nhiều lần không được tạo attempt mới, reset thời gian xử lý hoặc thay đổi tiến trình. Test có thể gọi lặp và xác minh số lần thực thi, trạng thái và side effect không thay đổi do việc đọc.

## 6. Callback, webhook và thông báo hoàn thành

Thay vì polling, hệ thống có thể gửi callback khi job hoàn tất. Callback giảm nhu cầu truy vấn liên tục nhưng tạo thêm các tình huống duplicate, retry và thứ tự sự kiện.

Test cần xác minh:

- Callback chỉ được gửi theo event và trạng thái quy định.
- Callback có job ID, event ID và correlation ID đúng.
- Chữ ký hoặc cơ chế xác thực được kiểm tra.
- Callback có thể được gửi lại khi endpoint nhận không phản hồi.
- Consumer xử lý callback trùng idempotent.
- Callback đến muộn không làm trạng thái terminal bị lùi.
- Callback báo SUCCEEDED chỉ được phát sau khi kết quả đã commit theo hợp đồng.
- Callback thất bại không làm job thành công bị biến thành FAILED nếu chỉ việc thông báo thất bại.

Nếu callback và polling cùng tồn tại, hai kênh phải phản ánh cùng một trạng thái nguồn. Có thể có độ trễ hiển thị, nhưng không được mâu thuẫn vô hạn hoặc cho phép trạng thái cũ ghi đè trạng thái mới.

## 7. Timeout: request timeout và job timeout

Cần phân biệt ít nhất hai loại timeout:

- **Request timeout:** client hoặc gateway ngừng chờ response của request tạo job. Job có thể đã được tiếp nhận hoặc thậm chí đã hoàn tất.
- **Execution timeout:** job vượt thời gian thực thi tối đa và bị dừng, đánh dấu timeout hoặc chuyển sang retry theo policy.

Một request timeout không chứng minh server chưa nhận job. Nếu client retry mù, job có thể bị tạo trùng. Test nên mô phỏng trường hợp server đã commit job nhưng response bị mất, sau đó client gửi lại cùng idempotency key.

### 7.1. Ma trận timeout

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| TIME-01 | Client timeout trước khi nhận response; server chưa tiếp nhận | Retry theo contract không tạo trạng thái mơ hồ |
| TIME-02 | Server đã lưu job nhưng response bị mất | Retry cùng key trả lại hoặc tham chiếu cùng job |
| TIME-03 | Job chạy vượt execution deadline | Chuyển trạng thái timeout/failure hoặc retry theo policy |
| TIME-04 | Worker mất kết nối trong khi chạy | Job được phục hồi, retry hoặc đánh dấu lỗi theo guarantee |
| TIME-05 | Status endpoint timeout | Client retry GET không tạo side effect |
| TIME-06 | Callback timeout ở phía receiver | Sender retry theo policy; receiver xử lý duplicate an toàn |

Không gộp request timeout và execution timeout thành một trạng thái chung nếu hệ thống cần phân biệt. Client cần biết request đã được tiếp nhận hay chưa; người vận hành cần biết job có vượt deadline xử lý hay không.

## 8. Retry và số lần thực thi

Retry có thể xảy ra ở client, API gateway, queue, worker hoặc dependency bên ngoài. Nếu không xác định lớp retry, một thao tác có thể được thực thi nhiều lần ngoài dự kiến.

Hợp đồng và thiết kế cần làm rõ:

- Loại lỗi nào được retry.
- Số lần retry tối đa.
- Backoff cố định hay exponential.
- Có jitter hay không.
- Thời gian tối đa từ lần đầu tới lần cuối.
- Job có giữ nguyên ID qua các attempt không.
- Attempt count có hiển thị cho client không.
- Lỗi cuối cùng được lưu và trả về thế nào.
- Side effect đã commit trước lỗi được bảo vệ ra sao.

### 8.1. Retry không đồng nghĩa tạo job mới

Nếu worker retry cùng job, status có thể đi qua RETRY_WAIT rồi RUNNING với attempt count tăng. Nếu client gửi lại request tạo job, server có thể replay job ID cũ theo idempotency key. Hai hành vi này khác nhau và cần test riêng.

### 8.2. Kiểm tra backoff và giới hạn

Nếu policy quy định tối đa 3 attempt, test cần xác minh không có attempt thứ tư. Nếu backoff có giới hạn, ghi nhận thời điểm bắt đầu và các lần thử theo clock có thể kiểm soát. Tránh test phụ thuộc vào thời gian thật dài; dùng clock giả lập hoặc scheduler test khi có thể.

## 9. Hủy tác vụ và race condition

Hủy job bất đồng bộ không phải lúc nào cũng tức thời. Request hủy có thể được tiếp nhận trong khi worker đang chạy. Hợp đồng cần phân biệt cancel requested với cancelled confirmed.

Ví dụ, người dùng gửi yêu cầu hủy khi job đang tạo file. Worker có thể đang ở giữa bước tạo tệp hoặc đã commit kết quả. Hệ thống phải xác định điểm nào còn có thể hủy và side effect nào cần cleanup hoặc compensation.

### 9.1. Các trường hợp cần kiểm tra

- Hủy khi job đang ACCEPTED hoặc QUEUED.
- Hủy khi job RUNNING và chưa tới điểm commit.
- Hủy đúng lúc job chuyển SUCCEEDED.
- Hủy sau khi job đã SUCCEEDED.
- Hủy job đã FAILED hoặc CANCELLED.
- Hai request hủy cùng lúc.
- Hủy trong lúc worker retry.
- Hủy sau khi một side effect không thể đảo ngược đã xảy ra.

### 9.2. Hủy cạnh tranh với hoàn thành

Nếu cancel và completion xảy ra gần như đồng thời, hệ thống cần một quy tắc xác định trạng thái cuối. Có thể một trong hai thắng theo điểm commit hoặc transaction ordering. Test cần điều khiển điểm đồng bộ để tái lập race, rồi xác minh:

- Chỉ một trạng thái terminal hợp lệ được ghi nhận.
- Result resource chỉ xuất hiện nếu job được xác nhận SUCCEEDED.
- Nếu CANCELLED thắng, side effect chưa commit phải được ngăn hoặc bù trừ theo policy.
- Nếu SUCCEEDED thắng, response hủy phải phản ánh job đã hoàn tất.
- Callback hoặc event không phát hai trạng thái terminal mâu thuẫn.

Không nên viết test yêu cầu cancel luôn thắng hoặc completion luôn thắng nếu đặc tả không quy định.

## 10. Dữ liệu tiến độ và trạng thái cuối

Một số job trả progress percentage, current step hoặc số lượng đã xử lý. Progress chỉ là thông tin quan sát; không phải bằng chứng hoàn thành trừ khi hợp đồng định nghĩa như vậy.

Test cần xác định:

- Progress có nằm trong miền từ 0 đến 100 không.
- Progress có giảm không, và trường hợp retry có reset hay không.
- 100% có đồng nghĩa SUCCEEDED không.
- Status có thể là RUNNING trong khi progress 100% chờ commit không.
- Partial result có được truy cập khi job chưa hoàn tất không.
- Tổng số item processed, succeeded và failed có nhất quán không.
- Job xử lý theo batch có hỗ trợ PARTIALLY_SUCCEEDED không.

Không suy luận job hoàn tất chỉ vì progress bằng 100. Trạng thái cuối phải phản ánh commit và điều kiện hoàn thành của nghiệp vụ.

## 11. Test case mẫu cho accepted và completed

Giả sử API tạo báo cáo dùng job resource, trả 202 khi tiếp nhận; status endpoint trả ACCEPTED, QUEUED, RUNNING, SUCCEEDED hoặc FAILED; result URL chỉ khả dụng khi SUCCEEDED. Đây là hợp đồng minh họa, cần thay bằng contract thực tế.

| Test ID | Đầu vào / hành động | Kết quả kỳ vọng |
|---|---|---|
| ASYNC-01 | Gửi request hợp lệ tạo báo cáo | 202, có job ID và status URL; status ban đầu là ACCEPTED hoặc trạng thái khởi tạo được quy định |
| ASYNC-02 | Poll ngay sau khi accepted | Không báo SUCCEEDED nếu công việc chưa hoàn tất |
| ASYNC-03 | Poll khi worker đang chạy | Status RUNNING; progress nếu có phải đúng contract |
| ASYNC-04 | Job hoàn tất thành công | Status SUCCEEDED và result URL truy cập được |
| ASYNC-05 | Worker gặp lỗi cuối | Status FAILED, có mã lỗi an toàn; không trả kết quả thành công |
| ASYNC-06 | Job đang queued | Chưa có result hoàn chỉnh |
| ASYNC-07 | GET status lặp nhiều lần | Không tạo attempt hoặc side effect mới |
| ASYNC-08 | Job ID không tồn tại | Trả lỗi not found theo contract |
| ASYNC-09 | Người dùng khác truy vấn job | Từ chối theo authorization policy |
| ASYNC-10 | Request tạo job lặp cùng idempotency key | Không tạo job nghiệp vụ trùng |
| ASYNC-11 | Response 202 bị mất sau khi job được lưu; client retry cùng key | Trả lại hoặc tham chiếu cùng job |
| ASYNC-12 | Hủy job đang queued | Chuyển CANCELLED theo policy; worker không thực thi job đã hủy |
| ASYNC-13 | Hủy cạnh tranh với completion | Một trạng thái cuối hợp lệ theo điểm commit |
| ASYNC-14 | Job quá execution deadline | Timeout/failure/retry theo policy; attempt count chính xác |
| ASYNC-15 | Callback gửi lại cùng event ID | Receiver xử lý idempotent; không lặp side effect |

### 11.1. Kiểm tra kết quả, không chỉ status

Với ASYNC-04, không dừng ở việc xác minh status SUCCEEDED. Cần kiểm tra result resource tồn tại, nội dung có thể đọc, metadata đúng, checksum hoặc số lượng bản ghi nếu hợp đồng có quy định, và quyền truy cập được áp dụng.

Với ASYNC-05, kiểm tra job không còn bị báo RUNNING vô hạn, lỗi được phân loại an toàn, tài nguyên tạm được cleanup và retry chỉ diễn ra nếu policy cho phép.

## 12. Kiểm tra tính bền vững của accepted

Một câu hỏi quan trọng là điều gì xảy ra nếu server hoặc worker restart ngay sau khi trả accepted.

Nếu hợp đồng bảo đảm job đã được lưu bền vững trước response, test cần:
1. Gửi request tạo job.
2. Nhận accepted và job ID.
3. Dừng hoặc restart worker/server theo cách kiểm thử được kiểm soát.
4. Truy vấn lại job bằng ID.
5. Xác minh job vẫn tồn tại và được tiếp tục hoặc phục hồi theo policy.
6. Kiểm tra không mất job và không tạo duplicate execution ngoài guarantee.

Nếu hệ thống dùng database và message broker, có thể có khoảng hở giữa commit job và publish message. Transactional outbox hoặc cơ chế tương đương có thể bảo đảm job được phát đi sau khi lưu. Test cần tạo lỗi tại ranh giới commit/publish để xác minh không mất việc.

Không mặc định mọi hệ thống accepted đều có durability giống nhau. Mức bảo đảm cần được mô tả trong contract và test đúng theo cam kết đó.

## 13. Tính nhất quán giữa status, event và result

Trạng thái có thể được cập nhật trong database, cache, queue và event stream. Khi các thành phần cập nhật không đồng thời, client có thể quan sát tạm thời các giá trị khác nhau.

Test cần xác định consistency guarantee:
- Status endpoint có đọc từ nguồn dữ liệu chuẩn hay cache?
- Event SUCCEEDED có được phát sau khi result commit không?
- Có thời gian hội tụ tối đa giữa status và result không?
- Event đến muộn có thể ghi đè status mới hơn không?
- Consumer có kiểm tra job version hoặc event sequence không?

Ví dụ, job đã SUCCEEDED ở database nhưng cache vẫn RUNNING trong một khoảng thời gian. Nếu contract cho phép eventual consistency, test phải xác minh hội tụ trong deadline. Nếu contract yêu cầu status endpoint phản ánh ngay trạng thái commit, stale cache là lỗi.

Dùng version hoặc sequence number để tránh event cũ làm lùi trạng thái. Test có thể phát event RUNNING sau event SUCCEEDED và xác minh trạng thái terminal không bị hạ cấp.

## 14. Thời gian, deadline và đồng hồ

Job bất đồng bộ thường phụ thuộc thời gian: schedule, deadline, lease, visibility timeout, retry backoff và thời hạn lưu kết quả.

Cần phân biệt:
- Thời điểm request được tiếp nhận.
- Thời điểm job bắt đầu.
- Thời điểm job hoàn tất.
- Execution deadline.
- Queue visibility/lease expiry.
- Result retention expiry.
- Callback delivery deadline.

Test nên kiểm tra trước, đúng và sau mốc thời gian theo quy tắc đã công bố. Dùng clock có thể điều khiển hoặc scheduler test để tránh chờ thời gian thật. Ghi rõ timezone, precision và nguồn clock nếu chúng ảnh hưởng tới kết quả.

Một job hoàn thành sau deadline có thể vẫn tạo result nhưng bị đánh dấu late, hoặc bị hủy và không tạo result; hai chính sách khác nhau. Expected result phải theo hợp đồng.

## 15. Thu thập bằng chứng và truy vết

Với bất đồng bộ, một test case thường trải qua nhiều request và nhiều thành phần. Cần lưu bằng chứng để nối toàn bộ vòng đời.

| Bằng chứng | Mục đích |
|---|---|
| Request ID / idempotency key | Nhận diện ý định ban đầu và retry |
| Job ID | Truy vấn đúng job |
| Correlation ID / trace ID | Nối log API, queue, worker và callback |
| Accepted timestamp | Xác định thời điểm tiếp nhận |
| State transition history | Dựng lại vòng đời |
| Attempt number | Xác minh retry policy |
| Worker ID / lease | Điều tra thực thi và phục hồi |
| Result ID / URL | Xác minh kết quả cuối |
| Error code / failure category | Xác minh phân loại lỗi |
| Callback event ID | Nhận diện callback trùng |
| Final state and side effects | Xác minh invariant nghiệp vụ |

Không lưu token, secret hoặc dữ liệu nhạy cảm trong artifact test. Có thể lưu định danh tham chiếu và dữ liệu tổng hợp.

## 16. Quy trình thiết kế test

1. **Xác định hợp đồng tiếp nhận:** request nào hợp lệ, điều kiện nào tạo job và accepted bảo đảm điều gì.
2. **Mô hình hóa state machine:** liệt kê trạng thái, chuyển tiếp, trạng thái terminal và transition bị cấm.
3. **Xác định job/result resource:** ID, status URL, result URL, metadata và quyền truy cập.
4. **Chọn cơ chế quan sát:** polling, callback, webhook hoặc kết hợp.
5. **Thiết kế test thành công:** accepted, queued, running, succeeded và result readiness.
6. **Thiết kế test lỗi:** validation, worker failure, timeout, retry exhaustion và dependency unavailable.
7. **Thiết kế duplicate/retry:** cùng idempotency key, response bị mất, callback/message gửi lặp.
8. **Thiết kế cancel/race:** hủy khi queued/running và cạnh tranh với completion.
9. **Kiểm tra durability/consistency:** restart, outbox, stale status, event đến sai thứ tự và deadline.
10. **Truy vết:** liên kết test với API contract, state transition, SLA và invariant nghiệp vụ.

### 16.1. Checklist review

- Accepted có được định nghĩa rõ và phân biệt với completed không?
- Response ban đầu có job ID và cách theo dõi không?
- Status endpoint có phân biệt trạng thái trung gian và terminal không?
- Result chỉ khả dụng khi điều kiện hoàn thành được đáp ứng không?
- State transition hợp lệ và không hợp lệ đã được kiểm tra chưa?
- Polling có dừng khi terminal và không tạo side effect không?
- Callback có xác thực, retry và deduplication không?
- Request timeout có được phân biệt với execution timeout không?
- Retry có giới hạn, backoff và attempt count rõ không?
- Cancel có xử lý race với completion không?
- Accepted có bảo đảm durability nào, và test restart đã phản ánh đúng không?
- Status, event và result có nhất quán theo guarantee không?
- Job/result có được bảo vệ theo tenant và quyền truy cập không?
- Có lưu correlation ID, transition history và bằng chứng cuối không?

## 17. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi 202 Accepted là job đã thành công | Client báo hoàn tất quá sớm | Poll hoặc nhận event trạng thái cuối |
| Không có job ID/status URL | Client không biết theo dõi công việc nào | Trả định danh và cơ chế tra cứu theo contract |
| Status SUCCEEDED trước khi result sẵn sàng | Client tải kết quả thất bại | Đồng bộ commit result và terminal status |
| Gộp request timeout với job timeout | Retry có thể tạo job trùng hoặc xử lý sai | Phân biệt hai deadline và dùng idempotency |
| Poll quá nhanh hoặc vô hạn | Tăng tải và tạo vòng lặp client | Retry-After, backoff và terminal condition |
| Callback không idempotent | Event gửi lại tạo side effect trùng | Deduplicate theo event/job ID |
| Hủy luôn được coi là tức thời | Worker vẫn chạy hoặc commit sau cancel | Phân biệt cancel requested và cancelled confirmed |
| Không kiểm tra restart sau accepted | Job có thể mất sau response | Test durability theo guarantee |
| Event cũ ghi đè trạng thái mới | Job terminal bị lùi về RUNNING | Dùng version/sequence và transition guard |
| Chỉ kiểm tra progress 100% | Nhầm tiến độ với hoàn thành | Dùng terminal status và xác minh result |

## 18. Kết luận

Tác vụ được tiếp nhận và tác vụ đã hoàn thành là hai mốc khác nhau trong hệ thống bất đồng bộ. Accepted xác nhận request đã được tiếp nhận theo một guarantee cụ thể; nó không tự chứng minh worker đã chạy hoặc kết quả đã sẵn sàng. Chỉ trạng thái terminal phù hợp cùng kết quả đã commit mới xác nhận công việc hoàn tất theo hợp đồng.

Một bộ test tốt mô hình hóa vòng đời job, kiểm tra response ban đầu, status resource, result readiness, polling/callback, timeout, retry, cancellation, durability và consistency. Hãy kiểm tra cả dữ liệu cuối và side effect, tạo race condition có kiểm soát và truy vết mọi bước bằng job ID/correlation ID. Khi các trạng thái và bảo đảm được định nghĩa rõ, client có thể phản ánh chính xác tiến trình và người kiểm thử có thể phát hiện lỗi ở cả thời điểm tiếp nhận lẫn quá trình hoàn thành.
