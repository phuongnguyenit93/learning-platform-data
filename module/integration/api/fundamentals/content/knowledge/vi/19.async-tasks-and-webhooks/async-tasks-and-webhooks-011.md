# Phân biệt xác nhận đã nhận với hoàn tất xử lý nghiệp vụ

Một API có thể trả **HTTP 202 Accepted** ngay sau khi nhận yêu cầu xuất báo cáo, trong khi việc tổng hợp dữ liệu còn kéo dài vài phút. Một endpoint nhận webhook thanh toán cũng có thể trả **HTTP 200 OK** để nhà cung cấp biết thông báo đã được nhận, dù hệ thống nội bộ chưa cập nhật trạng thái đơn hàng. Nếu phía gọi hiểu những phản hồi này thành “nghiệp vụ đã hoàn tất”, người dùng có thể thấy kết quả sai, một giao dịch có thể bị xử lý lặp, hoặc hệ thống bỏ qua lỗi xảy ra sau response.

Điểm mấu chốt là: **xác nhận đã nhận một thông điệp không nhất thiết đồng nghĩa với hoàn tất tác dụng nghiệp vụ mà thông điệp yêu cầu**. Trong chương **Tác vụ dài, bất đồng bộ và webhook** của module **INTEGRATION_API_FUNDAMENTALS**, bài này đặt các phản hồi HTTP, trạng thái tác vụ, hàng đợi, webhook, lỗi và khả năng retry vào cùng một hợp đồng giao tiếp giữa các hệ thống.

Sau bài học, người học cần phân biệt chính xác **nhận được**, **tiếp nhận bền vững**, **bắt đầu xử lý**, **hoàn tất**, **thất bại** và **đã bù trừ**; thiết kế cách client kiểm tra trạng thái; và quyết định khi nào được trả response xác nhận mà không tạo kỳ vọng sai.

## 1. Một yêu cầu có nhiều mốc xác nhận khác nhau

Xét việc tạo báo cáo doanh thu:

~~~http
POST /v1/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: report-org-sun-20261127-001
Content-Type: application/json

{
  "type": "revenue",
  "from": "2026-11-01",
  "to": "2026-11-27"
}
~~~

Khi server nhận request này, có thể phân biệt ít nhất sáu sự kiện:

| Mốc | Điều đã xảy ra | Chưa được phép suy ra |
| --- | --- | --- |
| **1. HTTP request đã đến gateway** | Gateway nhận được byte từ client | Ứng dụng đã xác thực, chấp nhận hay lưu request |
| **2. Request đã được xác thực/kiểm tra đầu vào** | Cú pháp, danh tính và các điều kiện ban đầu hợp lệ | Công việc đã được lưu bền hoặc được thực hiện |
| **3. Công việc được tiếp nhận bền vững** | Operation/ý định xử lý được lưu vào nơi có cơ chế phục hồi theo hợp đồng | Worker đã chạy hoặc báo cáo đã có |
| **4. Đang thực hiện** | Worker bắt đầu tính toán hoặc gọi các dịch vụ phụ thuộc | Nghiệp vụ cuối cùng chắc chắn thành công |
| **5. Có kết quả cuối** | Công việc đạt trạng thái succeeded, failed, cancelled hoặc kết quả cuối được định nghĩa | Mọi hệ thống đọc phụ trợ đều thấy dữ liệu ngay nếu hợp đồng không hứa |
| **6. Client nhận và ghi nhận kết quả** | Phía gọi quan sát trạng thái cuối và xử lý nó | Mọi người dùng cuối đã xem, tải hay xác nhận kết quả |

Không phải hệ thống nào cũng hiển thị đủ sáu mốc ra ngoài. Nhưng **phía cung cấp phải biết ranh giới nào đã thực sự được bảo đảm khi trả response**, và **phía gọi phải biết một response xác nhận cho phép kết luận điều gì**.

### 1.1. Bốn khái niệm cần tách bạch

**Received** (*đã nhận*) có thể chỉ có nghĩa một lớp giao tiếp nhìn thấy thông điệp. Nếu chỉ tồn tại trong bộ nhớ của một process, thông điệp có thể mất khi process crash.

**Accepted** (*đã tiếp nhận*) nghĩa một hệ thống đã quyết định nhận yêu cầu để xử lý theo hợp đồng. Đối với tác vụ dài cần độ tin cậy, thường nên bảo đảm có **operation record hoặc message bền vững** trước khi xác nhận. Tuy nhiên, HTTP 202 tự nó **không quy định bắt buộc** rằng tác vụ đã được lưu trên một loại kho cụ thể; đó là cam kết kiến trúc mà nhà cung cấp phải xác định.

**Processing** (*đang xử lý*) nghĩa công việc đang được thực thi hoặc đã được lập lịch thực thi; chưa có kết quả cuối.

**Completed** (*đã hoàn tất*) là khái niệm nghiệp vụ, phải có điều kiện chính xác: báo cáo đã sẵn sàng tải, tiền đã được xác nhận thanh toán, hay toàn bộ workflow bao gồm kho và vận chuyển đã đạt trạng thái mục tiêu?

> Một thông điệp có thể được tiếp nhận thành công và **nghiệp vụ phía sau vẫn thất bại**. Đây không phải mâu thuẫn; đó là hai loại kết quả ở hai ranh giới khác nhau.

### 1.2. Ví dụ tuyến thời gian

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Operation Store
    participant W as Worker
    C->>A: POST /reports
    A->>A: Xác thực, kiểm tra quyền và payload
    A->>D: Lưu operation op_901 (queued)
    D-->>A: Ghi bền thành công
    A-->>C: 202 Accepted, Location /operations/op_901
    W->>D: Nhận operation và ghi running
    W->>W: Tổng hợp dữ liệu
    W->>D: Ghi succeeded + result URI
    C->>A: GET /operations/op_901
    A->>D: Đọc trạng thái
    D-->>A: succeeded
    A-->>C: 200 OK, status succeeded
~~~

**Mốc 202 nằm trước lúc worker hoàn thành**. Response 202 trong ví dụ xác nhận việc tiếp nhận để xử lý; response GET operation sau đó mới chứng minh trạng thái nghiệp vụ được lưu là **succeeded**. Nếu worker thất bại, operation phải phản ánh **failed** hoặc trạng thái khác phù hợp, thay vì cố thay đổi một HTTP response đã gửi từ nhiều phút trước.

## 2. Hiểu đúng các HTTP status trong luồng bất đồng bộ

HTTP status mô tả **kết quả xử lý request HTTP hiện tại theo hợp đồng endpoint**, không phải lời khẳng định tổng quát về toàn bộ workflow bên ngoài.

| Status | Điều thường được hiểu | Không nên suy ra |
| --- | --- | --- |
| **200 OK** | Request hiện tại được xử lý thành công theo semantics endpoint | Mọi tác vụ được khởi phát trước đó đều hoàn tất |
| **201 Created** | Một tài nguyên đã được tạo; có thể cung cấp Location | Công việc liên quan đến tài nguyên vừa tạo đã hoàn tất |
| **202 Accepted** | Request đã được chấp nhận để xử lý, việc xử lý **chưa hoàn tất** hoặc có thể chưa bắt đầu | Nghiệp vụ sẽ chắc chắn thành công hoặc sẽ luôn hoàn thành |
| **204 No Content** | Request hiện tại thành công và không trả body | Mọi tác dụng phụ bất đồng bộ cũng đã hoàn tất |
| **4xx** | Request không thể được chấp nhận hoặc thực hiện theo điều kiện client/policy ở thời điểm xử lý | Mọi hệ thống ngoài chắc chắn chưa từng thấy request |
| **5xx** | Server/gateway không hoàn thành request theo semantics phản hồi | Tác dụng phụ đã được rollback, hoặc công việc chưa hề bắt đầu |

Theo semantics HTTP, **202 là phản hồi không mang cam kết kết quả cuối**: xử lý được chấp nhận nhưng chưa hoàn thành và có thể về sau vẫn bị từ chối hoặc thất bại. Không có cơ chế HTTP tự động “gửi lại mã trạng thái cuối” để thay cho 202 đã trả. Do đó API thường cung cấp **tài nguyên theo dõi trạng thái** và/hoặc **thông báo hoàn tất**.

### 2.1. 201 tạo operation không đồng nghĩa báo cáo đã tạo xong

Một API có thể trả **201 Created** khi tạo **tài nguyên operation** thành công, trong khi operation ở trạng thái queued. Vì vậy phải xem **tài nguyên nào** được tạo:

- **201 Created** cho chính báo cáo đã tạo xong: report resource tồn tại và theo hợp đồng có thể sử dụng.
- **201 Created** cho operation/tracking resource: chỉ operation resource được tạo; báo cáo có thể chưa có.
- **202 Accepted** cho yêu cầu tạo báo cáo: thao tác được nhận để xử lý theo mô hình bất đồng bộ.

Chọn mã nào cần nhất quán với semantics thực tế của API. Không nên dùng **201** rồi mô tả “báo cáo đã thành công” nếu chỉ mới có một job trong queue.

### 2.2. 200 và 204 khi nhận webhook có ý nghĩa gì?

Nhiều webhook provider yêu cầu endpoint nhận trả một **2xx** để xác nhận đã tiếp nhận delivery theo chính sách của provider. Điều đó **không mặc nhiên cho biết toàn bộ nghiệp vụ ở consumer đã hoàn tất**.

Nếu endpoint webhook dùng **204 No Content** sau khi đã xác minh chữ ký và lưu sự kiện vào inbox bền vững, 204 có thể có nghĩa: “Thông điệp đã được nhận/ghi nhận theo cam kết của endpoint; nhà cung cấp không cần gửi lại delivery này.” Phần **cập nhật đơn hàng, ledger, notification** có thể xử lý sau.

Ngược lại, nếu endpoint chỉ parse JSON rồi trả 204 **trước khi lưu gì bền vững**, khi process crash event có thể mất mà provider không retry. Cùng là 204 nhưng mức độ tin cậy vận hành khác nhau; **hợp đồng nhận webhook phải chỉ rõ điểm xác nhận và trạng thái lưu trữ**.

### 2.3. Trạng thái HTTP và trạng thái nghiệp vụ là hai trục

Ví dụ GET một operation thất bại:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_901",
  "status": "failed",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Nguồn dữ liệu báo cáo không khả dụng."
  }
}
~~~

**HTTP 200** ở đây nghĩa việc **tra cứu trạng thái operation** thành công. Trường **status: failed** mới nói rằng nghiệp vụ tạo báo cáo **thất bại**. Không nên cho phía gọi chỉ kiểm tra response.ok rồi hiển thị “Báo cáo đã tạo xong”.

## 3. Thiết kế hợp đồng HTTP 202 có thể theo dõi

Một hợp đồng tốt trả 202 cần giúp client trả lời: **tôi vừa gửi ý định gì, nó có định danh nào, hiện ở đâu và khi nào phải kiểm tra lại?**

### 3.1. Response chấp nhận tác vụ

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Retry-After: 5
Content-Type: application/json

{
  "operation_id": "op_901",
  "status": "queued",
  "submitted_at": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/operations/op_901"
  }
}
~~~

Đây là **hợp đồng minh họa**, không phải response được HTTP chuẩn hóa bắt buộc cho mọi 202. **Location** được dùng để chỉ tài nguyên operation; **Retry-After: 5** là khuyến nghị chờ khoảng năm giây trước khi thử lại hoặc kiểm tra theo quy tắc API, nếu provider chọn sử dụng như vậy. Ở mã 202, cách dùng Retry-After để gợi ý polling là **quy ước hợp đồng phải nói rõ**, không được mặc định mọi API có 202 đều dùng nó theo nghĩa này.

Các thuộc tính nên công bố:

| Thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **operation_id** | Định danh ổn định của tác vụ | Phải ngăn client khác/tenant khác dùng ID để đọc dữ liệu trái quyền |
| **status** | Trạng thái ghi nhận hiện tại | Danh sách giá trị và chuyển trạng thái có hợp đồng |
| **submitted_at** | Mốc ghi nhận hoặc tiếp nhận theo quy ước | Cần nói rõ đây có phải lúc lưu bền hay chỉ lúc gateway nhận |
| **Location hoặc link self** | Địa chỉ theo dõi kết quả | Phải có quyền truy cập, retention và semantics |
| **Retry-After/next_check** | Tín hiệu điều tiết polling | Không phải cam kết tác vụ hoàn tất sau đúng khoảng đó |
| **expires_at** (nếu có) | Thời hạn còn truy vấn operation | Khác với thời hạn giữ kết quả và thời hạn xử lý |
| **Idempotency-Key** | Liên kết các retry cùng ý định | Phạm vi, TTL và xử lý trùng phải được công bố |

### 3.2. Một endpoint tra cứu trạng thái

~~~http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Khi chưa hoàn tất:

~~~json
{
  "operation_id": "op_901",
  "kind": "report.generate",
  "status": "running",
  "progress": {
    "phase": "aggregate",
    "percent": 40
  },
  "submitted_at": "2026-11-27T08:00:00Z",
  "updated_at": "2026-11-27T08:01:15Z"
}
~~~

**percent** chỉ nên xuất hiện khi có định nghĩa và cách đo đáng tin. Một tác vụ có thể ở 40% thời gian dài hoặc nhảy thẳng lên 100%; tiến độ không nhất thiết tăng tuyến tính với thời gian. Nếu không thể ước lượng, nên trả **phase/status** thay vì phần trăm giả.

Khi thành công:

~~~json
{
  "operation_id": "op_901",
  "status": "succeeded",
  "completed_at": "2026-11-27T08:04:20Z",
  "result": {
    "report_id": "rep_901",
    "download_url": "/v1/reports/rep_901/download"
  }
}
~~~

API phải định nghĩa **succeeded là thành công của việc gì**: trong ví dụ, báo cáo đã sẵn sàng tải qua endpoint có phân quyền. Nếu việc gửi email thông báo vẫn đang chờ, có thể không nên đưa email vào điều kiện succeeded, nhưng phải công bố ranh giới. Link tải vẫn phải kiểm tra quyền; không tự xem operation ID là bằng chứng sở hữu.

### 3.3. Khi nghiệp vụ thất bại sau 202

~~~json
{
  "operation_id": "op_901",
  "status": "failed",
  "completed_at": "2026-11-27T08:03:05Z",
  "error": {
    "code": "EXPORT_STORAGE_UNAVAILABLE",
    "message": "Không thể lưu kết quả xuất dữ liệu.",
    "retryable": true
  }
}
~~~

Trường **retryable** là extension theo hợp đồng, và cần giải thích rõ nghĩa: **có thể gửi lại cùng operation, tạo operation mới với key mới, hay yêu cầu hệ thống tự thử lại?** Nếu chưa có semantics như vậy, tránh dùng một boolean khiến client đoán sai. Một lỗi nghiệp vụ đã ghi vào operation cần có **mã ổn định**, mô tả an toàn và hướng phục hồi; không chỉ biến mất khi worker restart.

## 4. State machine: được nhận không có nghĩa sẽ kết thúc thành công

Một mô hình trạng thái giúp phía gọi không rút kết luận sai:

~~~mermaid
stateDiagram-v2
    [*] --> queued: Đã tiếp nhận bền vững
    queued --> running: Worker nhận việc
    queued --> cancelled: Hủy trước khi chạy
    queued --> expired: Hết thời hạn chờ theo chính sách
    running --> succeeded: Hoàn tất các điều kiện nghiệp vụ
    running --> failed: Lỗi cuối không thể tự phục hồi
    running --> retrying: Lỗi tạm thời
    retrying --> running: Tiếp tục cùng operation
    retrying --> failed: Hết ngân sách retry
    running --> cancelling: Yêu cầu hủy
    cancelling --> cancelled: Hủy có hiệu lực
    cancelling --> succeeded: Thực tế đã commit trước hủy
    failed --> [*]
    succeeded --> [*]
    cancelled --> [*]
    expired --> [*]
~~~

Sơ đồ là **mô hình minh họa**, không phải danh sách bắt buộc cho mọi API. Một số workflow cần trạng thái **payment_unknown**, **compensating**, **recovery_required**, **awaiting_approval** hoặc **partially_completed**. Điều quan trọng là phân biệt **trạng thái tạm thời** với **trạng thái cuối**, và định nghĩa điều kiện chuyển theo nghiệp vụ.

| Status | Ý nghĩa | Client nên làm gì? |
| --- | --- | --- |
| **queued** | Công việc được nhận, chưa chạy | Lưu operation ID; đợi hoặc polling có giới hạn |
| **running** | Đang thực hiện | Không tạo request cùng ý định khác; hiển thị đang xử lý |
| **retrying** | Hệ thống tự thử lại lỗi tạm thời | Đợi theo hướng dẫn, không retry chồng |
| **succeeded** | Các điều kiện hoàn tất đã được xác nhận | Dùng tài nguyên kết quả theo quyền và thời hạn |
| **failed** | Công việc kết thúc với lỗi | Đọc mã lỗi; quyết định có tạo lần thử mới không |
| **cancelling** | Yêu cầu hủy đã nhận nhưng chưa kết thúc | Chưa hiển thị “đã hủy” |
| **cancelled** | Đã áp dụng ngữ nghĩa hủy theo hợp đồng | Phân biệt với hoàn nguyên tất cả tác dụng phụ |
| **expired** | Operation không còn hợp lệ/không được tiếp tục theo chính sách | Tra cứu kết quả hoặc gửi yêu cầu mới theo chỉ dẫn |

### 4.1. “Hủy đã nhận” cũng khác “đã hủy”

~~~http
POST /v1/operations/op_901/cancel HTTP/1.1
Authorization: Bearer <access-token>
~~~

Nếu response chỉ xác nhận yêu cầu hủy đã được chấp nhận, không nên coi tác vụ lập tức bị rollback. Worker có thể đang gọi payment provider; khoản thu có thể đã hoàn thành ngay trước khi tín hiệu hủy đến.

Một API có thể dùng trạng thái **cancelling**, sau đó **cancelled** khi bảo đảm đã ngừng các bước được cho phép, hoặc trả **succeeded** nếu thao tác đã commit trước thời điểm hủy. Nếu cần bù trừ, nên công bố trạng thái **compensating/recovery_required** thay vì giả định cancellation là transaction rollback.

### 4.2. “Hoàn tất” cần có tiêu chí có thể kiểm chứng

Ví dụ với việc tạo báo cáo, điều kiện succeeded có thể là:

1. Query dữ liệu cần thiết đã chạy xong.
2. File kết quả đã được lưu bền và qua kiểm tra định dạng.
3. Metadata của file đã commit và liên kết đúng tenant.
4. Download endpoint có thể cấp kết quả theo chính sách quyền.

Nếu chỉ mới tính xong nhưng chưa lưu file, không nên đánh dấu succeeded trong hợp đồng yêu cầu “báo cáo sẵn sàng tải”. Với thanh toán, điều kiện succeeded phải dựa trên **trạng thái có thẩm quyền từ hệ thống thanh toán và đối soát phù hợp**, không dựa trên việc gửi HTTP request đi mà chưa có xác nhận kết quả.

## 5. Xác nhận khi nhận webhook: HTTP delivery và xử lý nghiệp vụ

Webhook đảo chiều giao tiếp: bên phát sự kiện chủ động gọi một HTTP endpoint do bên nhận quản lý. Ví dụ một nhà cung cấp thanh toán thông báo giao dịch thành công:

~~~http
POST /v1/webhooks/payments HTTP/1.1
Host: merchant.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: <signature-placeholder>

{
  "id": "evt_880",
  "type": "payment.succeeded",
  "created_at": "2026-11-27T08:02:00Z",
  "data": {
    "payment_id": "pay_901",
    "order_id": "ord_901",
    "amount": 500000,
    "currency": "VND"
  }
}
~~~

Các header và cấu trúc body **chỉ là ví dụ**. Một webhook thực tế cần tuân thủ thuật toán, canonicalization, định dạng chữ ký và chính sách retry **cụ thể của provider**, không tự suy ra từ tên header minh họa.

### 5.1. Ba loại xác nhận ở đường đi webhook

| Xác nhận | Chủ thể xác nhận | Được bảo đảm điều gì? |
| --- | --- | --- |
| **HTTP 2xx từ webhook receiver** | Endpoint bên nhận gửi cho provider | Delivery được xử lý tới ranh giới nhận đã công bố; chưa chắc nghiệp vụ nội bộ hoàn tất |
| **Thông điệp được lưu vào inbox/queue bền vững** | Hệ thống nhận hoặc message broker | Có record để worker xử lý/khôi phục theo mô hình lưu trữ |
| **Trạng thái đơn hàng được cập nhật, commit** | Hệ thống nghiệp vụ bên nhận | Các điều kiện nghiệp vụ cụ thể đã được thực hiện và lưu theo ranh giới của hệ thống |

Nếu provider chỉ quan sát HTTP status, nó **không nhìn thấy** các transaction nội bộ hoặc trạng thái đơn hàng của receiver. Trả 2xx đồng nghĩa provider có thể **dừng retry delivery**, tùy contract; nhưng không đồng nghĩa receiver đã thực hiện thành công việc đối soát, trừ khi endpoint đặt rõ **điểm xác nhận sau khi commit nghiệp vụ**.

### 5.2. Hướng xử lý an toàn: xác minh, lưu bền, rồi xác nhận

Một mẫu thiết kế phổ biến cho webhook có công việc nội bộ dài:

~~~mermaid
sequenceDiagram
    participant P as Webhook Provider
    participant R as Webhook Receiver
    participant I as Inbox / Store
    participant W as Worker
    participant B as Order / Payment DB
    P->>R: POST event evt_880
    R->>R: Xác minh chữ ký, thời gian và endpoint
    R->>I: Ghi event_id + payload đã xác minh, nguyên tử
    I-->>R: Lưu bền thành công hoặc đã có
    R-->>P: HTTP 204 theo hợp đồng provider
    W->>I: Lấy event chưa xử lý
    W->>B: Kiểm tra quyền, liên kết và trạng thái; cập nhật nguyên tử
    B-->>W: Commit thành công
    W->>I: Ghi processed / kết quả
~~~

Khi thao tác **lưu inbox** không thành công và không thể đảm bảo phục hồi, receiver không nên trả 2xx như thể đã tiếp nhận bền vững. Một response lỗi phù hợp khiến provider có cơ hội retry, theo chính sách thực tế của provider. Nếu provider không retry mã lỗi đó, hoặc số lần retry hữu hạn, bên nhận cần biết rõ và có kênh đối soát/phục hồi.

**Không cần giữ kết nối HTTP của webhook tới khi toàn bộ nghiệp vụ dài kết thúc**, nếu hợp đồng cho phép receiver xác nhận sau điểm lưu bền. Ngược lại, nếu provider bắt buộc dùng response như bằng chứng nghiệp vụ đã được xử lý, kiến trúc phải đáp ứng ranh giới khác và hiểu rõ timeout/side effect đi kèm.

### 5.3. Vì sao xác nhận quá sớm làm mất thông điệp?

Xem thứ tự sai:

~~~text
T0: Receiver nhận event, xác minh chữ ký
T1: Receiver trả 200 cho provider
T2: Provider đánh dấu delivery thành công, ngừng retry
T3: Receiver định ghi event vào memory queue
T4: Process crash, queue chưa lưu bền, event mất
~~~

Ở T1 bên nhận đã xác nhận trước khi có một nơi lưu event có thể phục hồi. Nếu event không đến qua đường khác, nghiệp vụ cập nhật đơn sẽ không bao giờ chạy. Sửa bằng cách **đặt mốc xác nhận sau khi event được ghi nhận bền vững theo contract**. Điều này không bảo đảm consumer không bao giờ lỗi; nó cho phép worker tiếp tục xử lý hoặc điều tra sau khi receiver trả response.

### 5.4. Vì sao xác nhận quá muộn cũng có rủi ro?

Xem thứ tự khác:

~~~text
T0: Receiver nhận event hợp lệ
T1: Receiver gọi 4 dịch vụ nội bộ và chờ hoàn tất
T2: Xử lý nội bộ lâu hơn webhook delivery timeout
T3: Provider coi delivery thất bại và gửi lại
T4: Receiver vẫn đang thực hiện bản gửi đầu tiên
~~~

Nếu mỗi delivery đều kích hoạt lại cùng side effect, có thể tạo **hai hóa đơn, gửi hai email, trừ điểm hai lần**. Nhận nhanh và ghi vào inbox thường giảm thời gian response, nhưng vẫn phải thiết kế **dedup, concurrency control và trạng thái xử lý** cho consumer.

### 5.5. Event trùng và request trùng không phải một

Một provider có thể gửi cùng sự kiện **evt_880** hai lần vì timeout. Chữ ký hoặc timestamp của lần gửi thứ hai có thể khác nếu provider ký lại delivery. Khi đó:

- **Webhook delivery ID / signature proof** giúp xác minh từng lần truyền.
- **Event ID** giúp nhận diện cùng sự kiện nghiệp vụ.
- **Payment ID hoặc operation ID** giúp áp dụng đúng tác dụng nghiệp vụ một lần.

Việc event ID trùng không tự chứng minh event là giả; retry hợp pháp là điều bình thường trong nhiều hệ thống webhook. Với một event **đã xác minh hợp lệ và đã tiếp nhận bền vững**, receiver có thể trả lại **2xx không tái thực hiện nghiệp vụ**, nếu đây là hành vi mà provider mong đợi.

Dedup chỉ được thực hiện **sau khi xác thực nguồn và tính toàn vẹn**. Nếu một caller không được phép có thể tự khai event ID và đặt nó vào inbox đã xử lý, họ có thể ngăn sự kiện thật tới sau.

## 6. Inbox, outbox và bảo đảm giao nhận không giống thành công nghiệp vụ

Một message broker có thể xác nhận “đã nhận message”, còn database có thể xác nhận “đã commit”. Đó là những ranh giới độc lập với hoàn tất toàn workflow.

### 6.1. Xác nhận hàng đợi ở broker

Khi publisher gửi message tới broker và nhận **publish acknowledgement**, ý nghĩa chính xác phụ thuộc giao thức, mức durability, replication và cấu hình broker. Không được coi một ACK bất kỳ là **message đã được xử lý thành công bởi consumer**.

Consumer cũng thường gửi **acknowledgement** cho broker sau khi xử lý một delivery. Nếu ack xảy ra trước khi nghiệp vụ commit, có nguy cơ **mất công việc**; nếu commit thành công nhưng ack bị mất, broker có thể **gửi lại message**, dẫn đến trùng. Đó là lý do cần thiết kế consumer theo hướng **idempotent** hoặc có ranh giới nguyên tử phù hợp.

~~~text
Publish ack      = broker tiếp nhận theo chính sách được cấu hình
Delivery ack     = consumer thông báo đã xử lý delivery theo contract broker
DB commit        = thay đổi cục bộ đã được lưu
Business success = điều kiện nghiệp vụ cuối cùng đã được thỏa
~~~

Không có quan hệ đồng nhất mặc định giữa bốn mốc trên.

### 6.2. Transactional inbox: không áp dụng sự kiện hai lần

Một consumer có thể giữ một bảng inbox với **khóa duy nhất (provider_id, event_id)**, trạng thái processing/succeeded/failed và thời điểm cập nhật. Khi event đến:

1. Xác minh event ở receiver hoặc ở ranh giới đáng tin phù hợp.
2. Ghi event chưa thấy bằng thao tác nguyên tử, hoặc nhận lại record đã tồn tại.
3. Worker lấy quyền xử lý một cách có kiểm soát để hai worker không cùng xử lý.
4. Kiểm tra dữ liệu và trạng thái hiện hành; cập nhật nghiệp vụ trong transaction phù hợp.
5. Ghi dấu đã xử lý và kết quả, hoặc trạng thái retry/recovery.

Ví dụ SQL minh họa cho một consumer xử lý event, giả định **bảng inbox_events** và **orders** nằm cùng một database có transaction:

~~~sql
BEGIN;

-- Worker đã claim một event hợp lệ theo cơ chế khóa/lease phù hợp.
SELECT status
FROM inbox_events
WHERE provider_id = :provider_id
  AND event_id = :event_id
FOR UPDATE;

-- Nếu đã succeeded, không áp dụng thay đổi lần nữa.
-- Nếu chưa, kiểm tra trạng thái, tenant và chuyển trạng thái hợp lệ.
UPDATE orders
SET payment_status = 'paid',
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND payment_status = 'pending';

-- Chỉ khi nghiệp vụ được xác định thành công hoặc event
-- hợp lệ được chứng minh là đã áp dụng, mới đánh dấu succeeded.
UPDATE inbox_events
SET status = 'succeeded'
WHERE provider_id = :provider_id
  AND event_id = :event_id;

COMMIT;
~~~

Đây chỉ là **khung SQL**, chưa phải triển khai có thể chạy độc lập: ứng dụng phải kiểm tra kết quả SELECT, trạng thái, affected rows, thứ tự event, payment ID, amount/currency và điều kiện ủy quyền trước khi cập nhật, rồi rollback khi không thỏa. Đặc biệt, không được đánh dấu event succeeded khi UPDATE không thay đổi dòng **chỉ vì một điều kiện khác bị sai**; cần phân biệt **đã áp dụng trước đó**, **chưa tới trạng thái phù hợp** và **dữ liệu mâu thuẫn**.

### 6.3. Transactional outbox: không mất ý định phát thông báo

Chiều ngược lại: Order Service commit một đơn hàng rồi cần gửi webhook cho đối tác. Nếu code làm:

~~~text
COMMIT order
POST webhook -> timeout hoặc process crash
~~~

thì có thể không gửi event, hoặc không biết đối tác đã nhận chưa. **Transactional outbox** giúp lưu **thay đổi nghiệp vụ và ý định phát sự kiện** trong cùng transaction cục bộ:

~~~sql
BEGIN;

UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND status = 'draft';

-- Chỉ ghi event khi transition thật sự đã thành công.
INSERT INTO outbox_events
    (event_id, tenant_id, event_type, aggregate_id, payload)
VALUES
    (:event_id, :tenant_id, 'order.confirmed', :order_id, :payload);

COMMIT;
~~~

Publisher đọc outbox để gửi webhook, lưu trạng thái retry và giao nhận. Nếu gửi thành công nhưng crash trước khi đánh dấu đã gửi, event có thể **gửi lại**; receiver phải chống trùng. Outbox bảo vệ **ý định phát event gắn với commit cục bộ**, không tự bảo đảm delivery đúng một lần hay phía nhận hoàn tất nghiệp vụ.

### 6.4. Ba tầng “ít nhất một lần”

Nhiều hệ thống hoạt động theo **at-least-once delivery**: khi không thấy ACK, bên gửi thử lại; kết quả là receiver có thể nhìn thấy cùng message nhiều lần. Bên cung cấp cần tách:

- **At-least-once delivery:** có thể nhận event trùng nhưng hệ thống cố giao theo chính sách.
- **At-most-once processing/side effect:** nghiệp vụ không bị thực hiện nhiều lần nhờ unique constraint và điều kiện ghi phù hợp.
- **Exactly-once end-to-end:** một bảo đảm mạnh, khó đạt khi có nhiều dịch vụ và tác dụng phụ ngoài transaction; không nên tuyên bố nếu không xác định rõ ranh giới chứng minh.

Ngay cả khi broker cung cấp một tính năng mang tên **exactly-once**, tính năng đó có thể chỉ bao phủ một **phần pipeline**. Email, payment provider, webhook receiver, database riêng hoặc thiết bị ngoài vẫn cần idempotency và đối soát tương ứng.

## 7. Timeout, retry và kết quả chưa xác định

Khi client không nhận được HTTP response, có ít nhất ba khả năng:

~~~text
Tình huống A: Request chưa đến API
Tình huống B: API đã nhận, lưu operation, nhưng response bị mất
Tình huống C: API đã chạy/commit nghiệp vụ, nhưng response bị mất
~~~

Client không thể phân biệt chắc chắn ba trường hợp **chỉ từ timeout**. Đặc biệt, timeout của client hoặc **504 Gateway Timeout** không đồng nghĩa server đã rollback hoặc chưa thực hiện side effect.

### 7.1. Idempotency-Key bảo vệ cùng ý định

Ví dụ client tạo báo cáo với:

~~~http
Idempotency-Key: report-org-sun-20261127-001
~~~

Nếu kết nối lỗi trước khi nhận 202, client có thể **retry cùng key và cùng tham số nghiệp vụ**, với điều kiện hợp đồng API hỗ trợ idempotency. Server tra cứu record theo **client/tenant/operation/key**, trả lại operation ID hoặc kết quả của cùng ý định thay vì tạo công việc trùng.

| Trường hợp | Cách server thường xử lý |
| --- | --- |
| Key mới, payload hợp lệ | Tạo và lưu operation một lần |
| Cùng key, cùng payload, operation đang chạy | Trả operation ID/trạng thái đang chạy |
| Cùng key, cùng payload, operation đã xong | Trả kết quả hoặc hướng tra cứu kết quả |
| Cùng key nhưng payload nghiệp vụ khác | Từ chối theo contract, ví dụ 409 |
| Key đã hết thời hạn dedup | Hành vi phải được công bố; có thể không còn nhận diện request cũ |

**Idempotency-Key không phải bằng chứng xác thực.** Một bên đoán được key không được quyền đọc operation của tenant khác. Key cũng không thay thế kiểm tra quyền hoặc chống spam. Nếu thao tác tạo thanh toán bên ngoài, service còn phải dùng cơ chế idempotency/tra cứu **của payment provider** để không thu tiền hai lần sau timeout.

### 7.2. HTTP retry và workflow retry có trách nhiệm khác nhau

- **Client retry request tạo operation:** chỉ để khôi phục việc mất ACK hoặc lấy lại ID của cùng ý định.
- **Server/worker retry một bước công việc:** để xử lý lỗi tạm thời, có thể với backoff và số lần thử riêng.
- **Provider retry webhook:** khi chưa nhận được xác nhận delivery đúng contract.
- **Consumer retry event:** khi bước nghiệp vụ chưa commit hoặc cần phục hồi.

Nếu bốn tầng tự retry không giới hạn, một sự cố nhỏ có thể nhân số lời gọi tới hệ thống phụ thuộc. Cần có **deadline, retry budget, exponential backoff và jitter** theo từng vai trò; không tự tạo operation mới mỗi khi thấy timeout.

### 7.3. Hành vi trước các lỗi phổ biến

| Lỗi | Khi tạo operation | Khi poll/truy vấn | Khi nhận webhook |
| --- | --- | --- | --- |
| **400/422** input sai | Sửa request, không retry nguyên dạng | Kiểm tra tham số truy vấn | Payload sai schema: theo chính sách provider và receiver |
| **401/403** xác thực/quyền | Khôi phục credential hoặc xin quyền hợp lệ | Không suy ra operation không tồn tại | Sai chữ ký/không được phép: không ghi sự kiện |
| **429** vượt giới hạn | Chờ/giảm nhịp theo Retry-After và contract | Giảm tần suất polling | Bên gửi cần hiểu chính sách retry và tải |
| **503** tạm thời không sẵn sàng | Retry có giới hạn và giữ cùng idempotency key | Backoff, giữ ID hiện có | Không ACK 2xx nếu chưa có bảo đảm tiếp nhận và provider có cơ chế retry |
| **504/timeout** | Trạng thái chưa rõ; retry cùng key hoặc tra cứu | Giữ ID, thử tra cứu lại | Provider có thể gửi lại delivery; receiver phải dedup |
| **409/412** xung đột/precondition | Phân biệt key trùng khác payload và xung đột dữ liệu | Có thể đọc lại trạng thái mới | Xử lý theo bất biến event, không tự chuyển trạng thái sai |

API cần công bố **HTTP status và lỗi ứng dụng** với ý nghĩa nhất quán. Một webhook provider có thể coi một số 4xx là lỗi vĩnh viễn, một số 5xx là lỗi tạm thời và có chính sách retry riêng; **không dựa vào giả định chung rằng mọi nhà cung cấp đều retry tất cả non-2xx**.

## 8. Phía gọi theo dõi hoàn tất như thế nào?

Sau 202, client cần một cách **xác định kết quả cuối**. Các cơ chế thường gặp:

| Cơ chế | Cách hoạt động | Trách nhiệm và giới hạn |
| --- | --- | --- |
| **Polling** | Client gọi GET operation theo chu kỳ | Dễ triển khai, nhưng cần backoff và giới hạn tần suất |
| **Long polling** | Server giữ request đọc trong một khoảng có giới hạn để chờ thay đổi | Cần timeout, handling reconnect và quyền truy cập |
| **Server-Sent Events (SSE)** | Server stream thông báo thay đổi cho client qua kết nối HTTP | Client vẫn cần lấy lại trạng thái khi ngắt kết nối |
| **WebSocket** | Hai bên trao đổi thông báo qua kết nối hai chiều | Kết nối có thể mất; cần resync và xác thực phù hợp |
| **Webhook callback** | Server gọi endpoint của client khi operation có kết quả | Cần xác minh nguồn, retry, dedup và bảo vệ dữ liệu |
| **Event/message broker** | Phát kết quả theo topic/queue | Bên nhận cần xử lý delivery trùng, sai thứ tự và mất kết nối |

Các phương thức thông báo giúp **giảm độ trễ nhận biết**, nhưng không nhất thiết là **nguồn sự thật duy nhất**. Với operation có yêu cầu độ tin cậy cao, thường nên duy trì **GET operation hoặc một endpoint tra cứu trạng thái cuối** để client đối chiếu sau khi bỏ lỡ notification.

### 8.1. Polling phải có deadline và điều kiện dừng

Một client polling không nên:

~~~text
while true:
    GET /operations/op_901
~~~

Vòng lặp đó có thể gây quá tải và không kết thúc khi worker bị kẹt. Thay vào đó:

1. Lưu **operation_id** ngay sau response được xác nhận.
2. Đặt **deadline tổng** cho việc theo dõi trong phiên hiện tại.
3. Dùng **poll interval**, backoff và jitter theo tài liệu API; tôn trọng 429/503/Retry-After.
4. Phân biệt **queued/running/retrying** với **succeeded/failed/cancelled**.
5. Khi không nhận được status trong deadline, hiển thị **“Chưa xác định, tiếp tục kiểm tra sau”**, không tự ghi failed.
6. Lưu operation ID/tenant/ý định để có thể tiếp tục theo dõi ở phiên sau.

Ví dụ TypeScript mô tả logic chính:

~~~typescript
type OperationStatus =
  | "queued" | "running" | "retrying" | "succeeded"
  | "failed" | "cancelled" | "cancelling" | "expired";

type Operation = {
  operation_id: string;
  status: OperationStatus;
  result?: { report_id: string };
  error?: { code: string; message: string };
};

const TERMINAL = new Set<OperationStatus>([
  "succeeded", "failed", "cancelled", "expired"
]);

function delay(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function waitForOperation(
  operationId: string,
  token: string,
  deadlineMs = 30000
): Promise<Operation | { status: "unknown"; operation_id: string }> {
  const until = Date.now() + deadlineMs;
  const path = "/v1/operations/" + encodeURIComponent(operationId);
  let interval = 1000;

  while (Date.now() < until) {
    let response: Response;
    try {
      const remaining = Math.max(1, until - Date.now());
      response = await fetch("https://api.example.test" + path, {
        headers: { Authorization: "Bearer " + token },
        signal: AbortSignal.timeout(Math.min(5000, remaining))
      });
    } catch {
      // Mất kết nối: trạng thái nghiệp vụ vẫn chưa biết.
      const remaining = until - Date.now();
      if (remaining <= 0) break;
      await delay(Math.min(remaining, interval));
      interval = Math.min(interval * 2, 8000);
      continue;
    }

    if (response.status === 401 || response.status === 403) {
      throw new Error("Không thể tra cứu operation với quyền hiện tại");
    }
    if (response.status === 404 || response.status === 410) {
      // Cần contract để biết ID không tồn tại, ngoài quyền hay đã hết hạn.
      throw new Error("Operation không tra cứu được theo hợp đồng");
    }
    if (response.ok) {
      const operation = (await response.json()) as Operation;
      if (operation.operation_id !== operationId) {
        throw new Error("OPERATION_ID_MISMATCH");
      }
      if (TERMINAL.has(operation.status)) return operation;
    } else if (response.status !== 429 && response.status !== 503) {
      throw new Error("OPERATION_LOOKUP_HTTP_" + response.status);
    }

    const remaining = until - Date.now();
    if (remaining <= 0) break;
    // Ví dụ chưa parse Retry-After: triển khai thật phải xử lý header này.
    await delay(Math.min(remaining, interval));
    interval = Math.min(interval * 2, 8000);
  }

  return { operation_id: operationId, status: "unknown" };
}
~~~

Mã minh họa cố ý giữ logic đơn giản, **chưa phải thư viện polling production**: thiếu parse Retry-After, cancellation từ caller, jitter, schema validation đầy đủ, xác minh endpoint được phép, cơ chế refresh token và resumption bền vững. Nếu cần status **unknown** ở client, đây là **trạng thái quan sát** khi chưa biết kết quả, không phải giá trị mà operation server nhất thiết có. Đặc biệt, **không tạo operation mới** khi vòng polling hết deadline.

### 8.2. Webhook báo hoàn tất cũng cần xác minh

Giả sử API report hỗ trợ client khai báo callback:

~~~json
{
  "type": "revenue",
  "from": "2026-11-01",
  "to": "2026-11-27",
  "callback": {
    "subscription_id": "sub_901"
  }
}
~~~

Khi báo cáo sẵn sàng, bên cung cấp phát event:

~~~json
{
  "id": "evt_990",
  "type": "report.succeeded",
  "operation_id": "op_901",
  "occurred_at": "2026-11-27T08:04:20Z",
  "data": {
    "report_id": "rep_901"
  }
}
~~~

Callback phải đến **đích đăng ký đã được xác minh và ủy quyền**, không phải URL tùy ý có thể gây SSRF hay rò dữ liệu. Receiver cần kiểm chứng chữ ký, timestamp, nguồn phát và quan hệ operation/tenant; sau đó lưu event bền vững và chống trùng.

Nếu client bỏ lỡ event **report.succeeded**, trạng thái operation vẫn có thể được **tra cứu lại**. Nếu nhận event nhưng GET operation còn tạm thời cho thấy running do replica chậm, hợp đồng phải nêu **nguồn sự thật, độ trễ và thứ tự cập nhật**, tránh client suy ra một trong hai hệ thống bị hỏng chỉ vì độ trễ đã được cho phép.

### 8.3. Giao diện người dùng không nên báo hoàn thành quá sớm

Các thông điệp nên gắn với trạng thái:

| Dữ kiện thật | Thông điệp đúng | Thông điệp dễ gây hiểu lầm |
| --- | --- | --- |
| Vừa nhận 202 | “Đã gửi yêu cầu tạo báo cáo.” | “Báo cáo đã tạo xong.” |
| Operation queued | “Đang chờ xử lý.” | “Kết quả đã sẵn sàng.” |
| Operation running | “Đang tổng hợp dữ liệu.” | “Đã hoàn thành 100%.” |
| Payment result unknown | “Đang xác minh kết quả thanh toán.” | “Thanh toán thất bại, hãy trả lại ngay.” |
| Operation succeeded | “Báo cáo đã sẵn sàng tải.” | “Đã gửi email thành công” nếu email chưa được xác nhận |
| Operation failed | “Không thể tạo báo cáo. Mã lỗi ...” | “Yêu cầu của bạn chưa bao giờ được tiếp nhận.” |
| Cancel requested | “Đang hủy tác vụ.” | “Tác vụ đã hủy” khi chưa có xác nhận cuối |

**Đã tiếp nhận** là tin tốt cho tiến trình xử lý, nhưng chưa phải điều kiện để **ghi nhận doanh thu, chuyển hàng, mở quyền hoặc gửi xác nhận tài chính**. Những quyết định đó phải dựa trên trạng thái nghiệp vụ có thẩm quyền.

## 9. Ranh giới nhất quán và nguồn sự thật

Một tác vụ đa hệ thống có thể trải qua:

~~~text
operation accepted
   -> lưu order pending
   -> giữ tồn kho thành công
   -> yêu cầu payment
   -> xác minh payment thành công
   -> order chuyển confirmed
   -> cập nhật search index
   -> gửi webhook order.confirmed
~~~

**“Hoàn tất” của một bước không bằng hoàn tất mọi bước.** Nếu API công bố trạng thái succeeded khi order đã confirmed trong database nguồn, thì search index cập nhật sau và webhook vẫn đang retry có thể là hậu quả **bất đồng bộ ngoài tiêu chí succeeded**. Hợp đồng phải chỉ ra ranh giới đó để client không kỳ vọng sai.

### 9.1. Định nghĩa nguồn sự thật và độ mới

| Thành phần | Nó có thể chứng minh | Điều còn phải xem thêm |
| --- | --- | --- |
| **Operation store** | Workflow đang queued/running/succeeded/failed theo điều kiện đã định nghĩa | Có chậm cập nhật so với source of truth hay không? |
| **Database giao dịch** | Trạng thái tài nguyên đã commit theo ranh giới DB | Các projection và notification đã bắt kịp chưa? |
| **Search index** | Dữ liệu phục vụ tìm kiếm đã được đồng bộ tới một mốc | Không nhất thiết là trạng thái mới nhất |
| **Payment provider** | Trạng thái thanh toán theo hệ thống có thẩm quyền | Đã được ghi nhận/đối soát nội bộ chưa? |
| **Webhook event** | Bên phát khẳng định có một sự kiện theo định dạng đã xác minh | Consumer đã xử lý, nghiệp vụ cuối đã đồng bộ chưa? |
| **HTTP 2xx cho webhook** | Receiver đã ACK delivery theo contract | Nghiệp vụ nội bộ đã hoàn tất chưa? |

Nếu order được đánh dấu confirmed nhưng search list còn chưa thấy, client có thể cần **GET order theo ID từ nguồn đọc có cam kết read-your-writes**, hoặc dựa vào operation status. Đừng khẳng định hệ thống “đã mất đơn” chỉ vì một view eventual-consistency chưa cập nhật.

### 9.2. Callback đến trước khi trạng thái đọc được cập nhật

Một service có thể publish callback trước khi ghi trạng thái cuối hoặc trước khi replica cập nhật. Kết quả: client nhận “succeeded” nhưng polling operation vẫn thấy “running” trong thời gian ngắn.

Thiết kế tốt cần quyết định:

1. Commit trạng thái cuối và thông điệp thông báo bằng **outbox** trong cùng transaction cục bộ khi có thể.
2. Chỉ phát callback sau khi nguồn trạng thái đã commit.
3. Công bố consistency của endpoint đọc, retry an toàn và quy tắc reconciliation.
4. Nếu callback và nguồn trạng thái bất đồng kéo dài, có cơ chế cảnh báo/đối soát chứ không tin vô điều kiện một tín hiệu.

Đối với workflow tài chính, **sự kiện báo thành công không thay thế kiểm tra điều kiện ledger/payment có thẩm quyền**, trừ khi chính contract chỉ định event đã xác minh là nguồn sự thật và mọi bất biến được bảo đảm phù hợp.

### 9.3. Sự kiện sai thứ tự và bản sao cũ

Receiver có thể nhận **order.confirmed** sau **order.cancelled** do retry hoặc trễ hàng đợi. Nếu chỉ dựa vào thời điểm event đến để ghi trạng thái, nó có thể làm đơn bị “xác nhận lại” sau khi đã hủy.

Cần kiểm tra **version/sequence**, luật chuyển trạng thái và ranh giới tenant, hoặc tra cứu lại source-of-truth khi cần. **Chống trùng event ID** giải quyết event lặp; nó **không tự giải quyết sự kiện khác ID nhưng sai thứ tự**.

## 10. Bảo mật khi công bố ACK và trạng thái operation

Một operation ID có thể nằm trong Location, log hoặc webhook payload. Nhưng **biết ID không tự cấp quyền đọc kết quả**. API cần kiểm tra danh tính và phân quyền với operation, report, file và tenant tương ứng.

### 10.1. Ranh giới tenant và dữ liệu đầu ra

Giả sử **op_901** thuộc tenant **org_sun**. Caller thuộc **org_moon** không được phép:

- GET trạng thái op_901 nếu không có quyền được chia sẻ rõ ràng.
- Dùng result URI của op_901 để tải file báo cáo org_sun.
- Tự gán callback subscription của org_sun để nhận event.
- Truy cập log hoặc lỗi có chứa dữ liệu báo cáo org_sun.

Server có thể chọn **403** hoặc **404** cho truy cập ngoài quyền theo chính sách tiết lộ sự tồn tại; phải nhất quán và không dùng ID khó đoán thay thế authorization. Signed download URL nếu được cấp cũng cần kiểm soát thời hạn, phạm vi và bảo vệ khỏi chia sẻ ngoài ý muốn.

### 10.2. Xác nhận webhook không được bỏ qua chữ ký

Không nên trả **204** cho mọi POST đến webhook endpoint trước khi xác minh nguồn. Với event giả, nhận vào inbox có thể gây ô nhiễm dữ liệu hoặc chiếm trước event ID của thông báo thật.

Quy trình hợp lý là **giới hạn kích thước và định dạng, xác minh raw body/chữ ký theo profile của provider, xác định tenant/sự kiện, kiểm tra thời hạn/replay, rồi mới ghi event hợp lệ**. Đối với token bearer, bên sở hữu token có thể gửi request trong quyền còn hiệu lực; nếu yêu cầu chống replay mạnh hơn, cần cơ chế proof, nonce/timestamp hoặc sender constraint phù hợp. Không tự chế một header ID rồi coi nó là bằng chứng nguồn gửi.

### 10.3. Thông tin lỗi phải an toàn

Một operation thất bại vì payment provider có thể có mã lỗi nội bộ hoặc dữ liệu nhạy cảm. Error response cho client chỉ nên gồm **code**, **message an toàn**, **request_id/operation_id** và hướng phục hồi thích hợp. Không trả raw secret, chi tiết thẻ thanh toán, thông tin tenant khác hoặc stack trace.

Sự kiện webhook nên chứa **dữ liệu tối thiểu cần thiết**; nếu receiver cần tài nguyên chi tiết, cho phép gọi API có phân quyền để lấy ở thời điểm xử lý. Không dùng webhook payload chứa toàn bộ dữ liệu riêng tư chỉ vì một hệ thống bên nhận có thể cần một phần nhỏ.

## 11. Khi workflow có nhiều tài nguyên, ACK càng không phải transaction

Một lệnh checkout có thể yêu cầu nhiều thay đổi:

~~~mermaid
flowchart TD
    A[Đã tiếp nhận checkout] --> B[Tạo order pending]
    B --> C[Giữ tồn kho]
    C --> D[Khởi tạo thanh toán]
    D --> E{Có kết quả xác thực?}
    E -->|Đã thanh toán| F[Order confirmed]
    E -->|Từ chối rõ ràng| G[Trả lại tồn kho]
    E -->|Chưa rõ do timeout| H[Đối soát payment]
    H -->|Thành công| F
    H -->|Thất bại| G
    H -->|Không thể tự kết luận| I[recovery_required]
    G --> J[Order cancelled]
~~~

Ngay cả khi **POST /checkouts** được ACK thành công, tác vụ có thể đang ở **pending**, **payment_unknown**, **compensating** hoặc **recovery_required**. Nếu ba dịch vụ có database khác nhau, không thể tự coi chúng nằm trong cùng một transaction chỉ vì client gửi một request.

### 11.1. Khi nào mới đánh dấu hoàn tất?

Với checkout, API có thể định nghĩa:

> **succeeded** khi order được confirmed trong database có thẩm quyền, tồn kho được giữ theo chính sách và thanh toán đã được xác nhận; việc gửi email và cập nhật search index được xử lý sau, không nằm trong điều kiện succeeded.

Hoặc doanh nghiệp có thể yêu cầu **đã gửi lệnh vận chuyển** mới được coi là hoàn tất. Hai chính sách khác nhau đều có thể hợp lệ, nhưng **không được để client tự suy từ tên succeeded nếu hợp đồng chưa chỉ ra điều kiện**.

Nếu một bước đã commit nhưng bước khác thất bại, **compensating action** là hành động nghiệp vụ mới, không phải rollback tức thời của mọi hệ thống. Ví dụ thanh toán đã thành công nhưng cần hủy đơn có thể cần **hoàn tiền**, không thể đơn giản xóa record giao dịch. Khi compensation thất bại, phải có trạng thái lỗi có thể quan sát và quy trình vận hành.

### 11.2. Partial success cần được diễn đạt riêng

Một job import 500 sản phẩm có thể thành công 480 và lỗi 20. Trạng thái **succeeded** chung chỉ đúng nếu hợp đồng định nghĩa “job hoàn tất xử lý, kể cả có item lỗi”, nhưng như vậy dễ gây hiểu lầm. Có thể dùng **completed_with_errors**, **partially_succeeded** hoặc trạng thái cuối **succeeded** kèm **summary** được công bố rõ:

~~~json
{
  "operation_id": "op_import_77",
  "status": "completed_with_errors",
  "summary": {
    "received": 500,
    "created": 480,
    "rejected": 20
  },
  "result": {
    "error_report_id": "rep_errors_77"
  }
}
~~~

Các tên trạng thái là **quy ước ví dụ**. Nếu hệ thống dùng batch all-or-nothing, phải công bố rằng lỗi của một item khiến **không item nào được commit** trong phạm vi được cam kết. Một HTTP 202 lúc tạo batch không nói trước batch sẽ all-or-nothing hay partial; quy tắc đó thuộc **hợp đồng xử lý batch**.

## 12. Chọn điểm ACK và thiết kế đường phục hồi

Khi xây dựng API bất đồng bộ, hãy đi ngược từ **khả năng mất dữ liệu**:

### 12.1. Bảng quyết định điểm xác nhận

| Thiết kế | Thời điểm trả ACK | Nếu crash ngay sau ACK | Mức tin cậy có thể công bố |
| --- | --- | --- | --- |
| Chỉ ghi vào biến RAM | Sau khi thêm item vào memory | Item có thể mất | Không nên hứa tiếp nhận bền vững |
| Ghi operation vào DB, sau đó trả 202 | Sau DB commit | Operation còn record để phục hồi theo tính bền của DB | Có thể cam kết operation đã được lưu bền trong phạm vi DB |
| Gửi message vào broker rồi trả 202 | Sau broker publish ACK được định nghĩa | Phụ thuộc độ bền/replication và xử lý của broker | Cần nêu semantics ACK của broker và cơ chế recover |
| Ghi DB rồi phát message riêng | Sau DB commit, trước publish | Có thể quên phát message nếu crash | Cần outbox hoặc quy trình quét/phục hồi |
| Ghi DB và outbox cùng transaction | Sau transaction commit | Event vẫn có record để publisher phục hồi | Ý định nghiệp vụ và phát event cùng commit cục bộ |
| Nhận webhook rồi trả 204 trước khi ghi | Trước khi persist event | Provider có thể ngừng retry dù event mất | Rủi ro mất event, không nên cho webhook cần độ tin cậy |
| Nhận webhook, xác minh và ghi inbox trước 204 | Sau khi inbox commit | Worker có thể tiếp tục xử lý khi restart | Phù hợp mô hình ACK delivery rồi xử lý bất đồng bộ |

**Độ bền luôn có phạm vi**: một DB có replicated storage hay broker quorum còn có giả định và failure mode riêng. Việc có record durable không loại bỏ lỗi xử lý, lỗi nghiệp vụ, disk corruption hoặc sự cố khôi phục toàn vùng. Vì vậy cần **backup, phục hồi, monitoring, retention và kiểm thử failover** phù hợp với cam kết.

### 12.2. Cửa sổ lỗi cần kiểm tra

~~~text
T0 Client gửi request
T1 API xác thực và kiểm tra quyền
T2 API commit operation/inbox bền vững
T3 API gửi ACK / 202 / 204
T4 Worker nhận công việc
T5 Worker thực hiện side effect
T6 Worker commit trạng thái cuối
T7 Thông báo completion được phát
T8 Client đọc/nhận và ghi nhận kết quả
~~~

Nếu crash **trước T2**, chưa có bảo đảm công việc được nhận; client cần retry/tra cứu an toàn. Nếu response mất **giữa T2–T3**, server đã nhận nhưng client chưa biết, vì vậy cần idempotency hoặc cách tra cứu operation.

Nếu crash **giữa T5–T6**, side effect có thể đã xảy ra nhưng operation chưa được đánh dấu succeeded; worker không được mù quáng lặp side effect nếu bên phụ thuộc không có idempotency. Nếu crash **giữa T6–T7**, nghiệp vụ hoàn tất nhưng notification chưa phát; outbox giúp phục hồi ý định phát. Nếu crash **sau T7 trước khi nhận ACK**, notification có thể bị gửi lại; receiver cần dedup.

### 12.3. Dead-letter và sự kiện gây lỗi lặp

Một event có chữ ký đúng nhưng không thể xử lý do lỗi dữ liệu hoặc trạng thái nghiệp vụ không phù hợp có thể bị retry hết lần này đến lần khác. Một queue có thể đưa nó vào **dead-letter queue (DLQ)** hoặc trạng thái **recovery_required** sau số lần thử hữu hạn.

Việc đưa vào DLQ **không có nghĩa nghiệp vụ đã hoàn tất**. Cần lưu mã lỗi, event ID, tenant, số lần thử, mốc thời gian, lý do và quy trình xử lý thủ công/tự động. Khi phát lại từ DLQ, vẫn phải kiểm tra **đã xử lý thành công trước đó hay chưa**, tránh tạo side effect trùng.

### 12.4. Phân biệt ba thời hạn

| Thời hạn | Ý nghĩa | Sai lầm hay gặp |
| --- | --- | --- |
| **Execution deadline** | Khoảng thời gian cho operation thực hiện hoặc được quyết định trạng thái | Coi hết deadline là đã rollback mọi side effect |
| **Status retention** | Khoảng thời gian tài nguyên operation còn được tra cứu | Xóa trạng thái quá sớm khiến client không thể đối soát |
| **Result retention** | Khoảng thời gian file/kết quả còn sẵn để tải | Giả định operation còn tra cứu được thì signed URL cũng còn hiệu lực |

Ví dụ operation hoàn thành sau 2 phút, status được giữ 30 ngày, file kết quả được giữ 7 ngày, còn signed download URL chỉ tồn tại 15 phút. Những giá trị minh họa này **không đồng nghĩa nhau**. Hợp đồng cần chỉ rõ cách gia hạn URL tải, hành vi 404/410 khi hết hạn và cách phân biệt “không tìm thấy” với “ngoài quyền”.

## 13. Quan sát, đo lường và phân loại thành công

Để vận hành đáng tin cậy, hệ thống phải đo riêng **tỷ lệ ACK thành công** và **tỷ lệ nghiệp vụ hoàn tất**. Nếu chỉ quan sát HTTP 2xx tại gateway, một queue có thể liên tục nhận request nhưng worker đã dừng nhiều giờ mà dashboard vẫn trông “xanh”.

| Chỉ số | Mô tả | Ý nghĩa khi xấu đi |
| --- | --- | --- |
| **Acceptance rate** | Tỷ lệ request hợp lệ được tiếp nhận theo contract | Gateway, xác thực, lưu operation hoặc queue có vấn đề |
| **Time to ACK** | Thời gian từ nhận request tới response xác nhận | Path tiếp nhận bị chậm/quá tải |
| **Queue wait time** | Thời gian operation chờ worker | Thiếu capacity, backlog hoặc starvation |
| **Time to completion** | Thời gian từ tiếp nhận tới trạng thái cuối | Phụ thuộc lỗi, workload hoặc retry tăng |
| **Business success rate** | Tỷ lệ operation đạt điều kiện succeeded | Nghiệp vụ/downstream gặp lỗi, dù ACK vẫn tốt |
| **Age of oldest pending** | Tuổi operation chưa có trạng thái cuối | Có nguy cơ job mắc kẹt hoặc worker không phục hồi |
| **Inbox duplicate rate** | Sự kiện hợp lệ đã gặp lại | Provider retry hoặc ACK có vấn đề |
| **Callback delivery latency** | Chậm từ sự kiện hoàn tất tới callback nhận được | Publisher/receiver bị chậm hoặc ngắt kết nối |
| **Compensation/recovery_required** | Operation cần bù trừ hoặc can thiệp | Có tác dụng phụ không thể tự hoàn tất |
| **Status polling 429 rate** | Lượt tra cứu trạng thái bị hạn chế | Client polling quá dày hoặc quota không phù hợp |

Định nghĩa SLI/SLO cho **request acceptance** khác với SLI/SLO cho **business completion**. Ví dụ: “99,9% POST hợp lệ nhận phản hồi trong 2 giây” **không tương đương** “99,9% báo cáo hoàn tất trong 2 giây”. Một SLA nếu có phải xác định phạm vi, điều kiện đo, ngoại lệ, thời gian và hậu quả theo thỏa thuận.

### 13.1. Correlation ID giúp nối hành trình request với operation

Một hệ thống có thể ghi:

~~~json
{
  "request_id": "req_901",
  "operation_id": "op_901",
  "tenant_id": "org_sun",
  "kind": "report.generate",
  "acceptance": "durably_accepted",
  "processing_state": "running",
  "worker_attempt": 2,
  "logged_at": "2026-11-27T08:01:00Z"
}
~~~

Không nên ghi **Authorization header, bearer token, webhook secret hoặc toàn bộ payload nhạy cảm** trong log. Event ID, request ID và operation ID cần được tương quan đủ để điều tra, nhưng người đọc log vẫn phải có quyền phù hợp, đặc biệt trong hệ thống đa tenant.

### 13.2. Phân biệt ACK SLA với completion SLA

Hợp đồng có thể có hai mục tiêu độc lập:

> **Acceptance objective:** Với request hợp lệ, API trả 202 hoặc lỗi có cấu trúc trong thời gian mục tiêu được công bố.

> **Completion objective:** Với operation đã tiếp nhận, một tỷ lệ xác định đạt trạng thái cuối trong thời gian mục tiêu được công bố, trừ các trường hợp được định nghĩa riêng.

Hai mục tiêu cần mẫu số và cách đếm riêng. Nếu worker kẹt, acceptance có thể vẫn đạt còn completion không đạt. Đây là tín hiệu quản trị quan trọng, không nên gộp vào một “tỷ lệ HTTP 200” chung.

## 14. Ma trận kiểm thử xác nhận nhận và hoàn tất

Kiểm thử phải **tiêm lỗi ở những mốc khác nhau** và quan sát cả HTTP response lẫn database, operation state và tác dụng phụ.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| POST hợp lệ, operation lưu bền thành công | Trả 202/Location đúng contract; trạng thái chưa bị ghi thành succeeded |
| Request sai schema hoặc thiếu quyền | Từ chối trước khi tạo operation trái phép |
| Crash trước commit operation | Không trả ACK bền vững giả; retry an toàn |
| Crash sau commit nhưng trước response | Cùng Idempotency-Key lấy lại cùng operation |
| Hai request cùng key đến hai node đồng thời | Chỉ một operation mới cho cùng ý định trong phạm vi key |
| Cùng key nhưng payload khác | Bị từ chối và không thay đổi operation đã lưu |
| Worker chưa nhận job | Operation vẫn queued, không báo succeeded |
| Worker đang xử lý | GET operation trả running; client không tạo job mới |
| Worker lỗi tạm thời | Trạng thái retrying/processing theo contract, có retry budget |
| Worker hết retry | Operation chuyển failed hoặc recovery_required theo policy |
| DB commit kết quả, response client mất | Có thể tra cứu kết quả; không thực thi lại tác dụng phụ |
| 202 rồi job bị từ chối bởi rule nghiệp vụ đến muộn | Operation phản ánh failed/rejected theo contract, không giữ running vĩnh viễn |
| Client GET operation đã failed | HTTP GET có thể 200, nhưng status nghiệp vụ failed; UI hiển thị đúng |
| Client gọi cancel khi worker đang commit | Kết quả hủy hoặc succeeded phản ánh race condition đúng policy |
| GET operation từ tenant khác | Từ chối; không rò kết quả hoặc metadata nhạy cảm |
| Webhook hợp lệ nhưng inbox persist thất bại | Không trả ACK nhận bền vững giả |
| Webhook hợp lệ đã vào inbox | Trả 2xx theo contract, không phụ thuộc worker dài |
| Webhook trùng event ID | Không tạo nghiệp vụ trùng; phản hồi theo provider contract |
| Webhook sai chữ ký nhưng event ID trùng | Không được ACK hoặc làm ô nhiễm inbox chỉ dựa vào ID |
| Worker crash sau side effect trước khi mark processed | Có idempotency/đối soát để không lặp side effect |
| Broker redeliver event sau mất ACK | Consumer có thể nhận lặp mà vẫn giữ bất biến nghiệp vụ |
| Event đến sai thứ tự | Không ghi đè trạng thái mới bằng trạng thái cũ |
| Callback completion bị mất | Client vẫn có thể GET operation để đối soát |
| Polling quá dày hoặc khi 503 | Client xử lý backoff và không retry vô hạn |
| Operation status hết hạn | Hành vi 404/410, retention và recovery đúng tài liệu |
| File kết quả hết hạn trước operation status | Metadata chỉ đúng tình trạng; có cách xin link mới nếu được hỗ trợ |

### 14.1. Không chỉ kiểm tra HTTP status

Một webhook receiver luôn trả **204** có thể vượt qua một test chỉ nhìn HTTP. Nhưng nếu worker không bao giờ xử lý event, nghiệp vụ vẫn lỗi. Test phải kiểm tra:

1. **Event được ghi bền trước ACK** theo policy và còn sau restart.
2. **Các event trùng không tạo side effect trùng**.
3. **Tác vụ có trạng thái cuối chính xác** khi kết thúc hoặc không thể tự phục hồi.
4. **Notification phản ánh đúng trạng thái**, không báo succeeded khi mới queued.
5. **Client có đường tiếp tục sau timeout**, dùng operation ID hoặc idempotency key.
6. **Quyền tenant, thời hạn và bí mật** được bảo vệ ở từng endpoint/trạng thái.

### 14.2. Thử nhiều loại lỗi thay vì chỉ cố tình làm worker throw exception

Nên kiểm tra cả **mất kết nối trước ACK, mất response sau commit, broker mất ACK, queue đầy, consumer crash, dependency trả timeout, callback thất bại, hệ thống lưu trữ hết dung lượng và sự kiện đến sai thứ tự**. Một lỗi vận hành có thể khiến trạng thái chưa rõ trong khi tác dụng phụ đã xảy ra; hệ thống phải có cách **tra cứu, đối soát và phục hồi**, không tự suy “thất bại thì chưa làm gì”.

## 15. Checklist công bố hợp đồng cho API bất đồng bộ và webhook

Một tài liệu tích hợp nên trả lời rõ các câu hỏi sau:

| Câu hỏi | Nội dung cần công bố |
| --- | --- |
| **Mốc ACK là gì?** | Đã nhận ở gateway, đã xác minh, đã lưu operation/inbox, hay đã commit nghiệp vụ? |
| **Response ban đầu dùng gì?** | 200/201/202/204 và ý nghĩa riêng; Location, operation ID, body/error schema |
| **Các trạng thái nghiệp vụ nào có thể xuất hiện?** | Queued, running, retrying, succeeded, failed, cancelled, partial/recovery nếu có |
| **Điều kiện nào làm operation succeeded?** | Các bước bắt buộc đã được xác minh; các side effect tùy chọn còn chờ không? |
| **Làm sao tra cứu?** | GET operation, polling interval, callback/event, URL và phân quyền |
| **Khi nào trả lỗi?** | Lỗi ngay lúc tiếp nhận so với lỗi bất đồng bộ được lưu trong operation |
| **Timeout nghĩa gì?** | Client có thể nhận lại operation theo key hay phải tra cứu bằng reference? |
| **Retry và idempotency như thế nào?** | Phạm vi key, thời hạn, cùng payload, xử lý concurrent requests |
| **Callback có phải nguồn sự thật không?** | Chữ ký, event ID, thứ tự, độ trễ và đường tra cứu khi mất callback |
| **Đã nhận webhook khi nào?** | Xác minh trước ACK, ghi bền trước 2xx, dedup và chính sách non-2xx |
| **Có thể thành công một phần không?** | Ranh giới nguyên tử, summary theo item và trạng thái bù trừ |
| **Hủy có ý nghĩa gì?** | Khi nào cancellable, hủy được nhận vs có hiệu lực, side effect không thể hoàn nguyên |
| **Dữ liệu và trạng thái tồn tại bao lâu?** | Retention của operation, result, signed URL, idempotency record, event |
| **Cam kết độ tin cậy nào?** | SLO acceptance, completion, thời gian xếp hàng và thông báo sự cố |
| **Ai được truy cập operation?** | Tenant, actor, phân quyền, bảo vệ secret và webhook destination |

Đừng chỉ ghi “request thành công khi nhận 202”; hãy bổ sung **điều kiện hoàn tất**, **cách quan sát kết quả cuối** và **hành vi khi không thể hoàn tất**. Đó là phần client phải dựa vào để thiết kế UI, scheduler, báo cáo và khôi phục lỗi.

## 16. Tình huống vận dụng: webhook thanh toán và tạo hóa đơn

Hệ thống bán hàng **Shop A** nhận webhook **payment.succeeded** của **Payment Provider**. Khi nhận event, Shop A cần (1) xác nhận thanh toán của đơn, (2) tạo hóa đơn, (3) trừ điểm khuyến mại và (4) gửi email cho khách.

Trong một đợt sự cố:

- Provider gửi event **evt_901** lúc 12:00.
- Receiver xác minh chữ ký rồi trả **200 OK** ngay, nhưng chưa lưu event.
- Receiver crash trước khi đưa event vào queue.
- Provider không gửi lại vì đã nhận 200.
- Đến 12:05, người dùng vẫn thấy trạng thái thanh toán **pending**.
- Bộ phận vận hành tự gọi lại endpoint cập nhật đơn trong khi chưa biết provider đã xác nhận thanh toán hay chưa.

**Yêu cầu phân tích:**

1. **200 OK lúc 12:00 đã xác nhận điều gì và đã không xác nhận điều gì?** Vì sao nó gây nguy cơ mất event?
2. Receiver nên đặt thao tác **ghi inbox bền vững** vào vị trí nào so với việc trả 2xx?
3. Nếu provider retry cùng **evt_901**, Shop A nên dùng khóa nào để chống xử lý trùng? Phải làm gì trước khi tin vào event ID?
4. Sau khi lưu inbox, nếu worker tạo hóa đơn thành công nhưng crash trước khi đánh dấu event processed, làm sao tránh tạo hóa đơn thứ hai?
5. Nếu trừ điểm khuyến mại bị lỗi sau khi xác nhận thanh toán, nên công bố trạng thái workflow và quy trình xử lý thế nào, thay vì giả định mọi việc rollback?
6. Nếu email xác nhận chưa gửi, trạng thái **payment.succeeded** có nghĩa email đã gửi thành công chưa?
7. Khi người dùng thấy **pending**, họ nên dựa vào **operation/status endpoint, payment provider đã xác minh hay event** nào để đối soát trước khi thử thanh toán lần nữa?
8. Hãy đề xuất ít nhất sáu test bao phủ **ACK sớm, event trùng, worker crash, webhook sai chữ ký, callback đến sai thứ tự và trạng thái cuối**.

**Hướng giải:** 200 ban đầu chỉ là xác nhận delivery theo cách provider hiểu, nhưng phía Shop A chưa có bản ghi bền nên không đủ bảo đảm xử lý. Receiver cần **xác minh nguồn, ghi inbox nguyên tử, sau đó mới ACK theo hợp đồng**. Consumer phải xử lý idempotent theo provider/event ID và **invoice/payment ID** ở ranh giới nghiệp vụ. Việc thanh toán đã thành công không tự kéo theo hóa đơn, điểm thưởng và email đều hoàn tất; có thể cần workflow trạng thái và bù trừ/đối soát. Khi thiếu sự kiện, phải tra cứu nguồn thanh toán có thẩm quyền trước khi tạo lệnh thanh toán mới. Test cần quan sát **database state và side effect**, không chỉ mã HTTP.

## 17. Tổng kết: hai loại thành công, hai loại trách nhiệm

- **ACK/HTTP success ở một bước giao tiếp** xác nhận thao tác nhận/giao thông điệp theo ranh giới đã định nghĩa; không tự khẳng định mọi nghiệp vụ phía sau hoàn tất.
- **HTTP 202 Accepted** nghĩa request được chấp nhận để xử lý nhưng chưa hoàn tất; cần operation ID hoặc cơ chế tra cứu kết quả cuối. **GET operation trả 200** có thể chứa nghiệp vụ **failed**.
- **Webhook 2xx** thường xác nhận delivery theo contract provider; nên xác minh và lưu bền trước khi ACK nếu receiver chịu trách nhiệm xử lý bất đồng bộ.
- **Inbox, outbox và acknowledgement của broker** bảo vệ các bước truyền/lưu có phạm vi cụ thể, không tự cung cấp exactly-once cho mọi hệ thống.
- **Retry, timeout và mất response** khiến phía gọi chưa biết kết quả; cần idempotency, ID ổn định và đường đối soát, không gửi lại thao tác nhạy cảm với ý định mới một cách mù quáng.
- **Business success** phải có điều kiện có thể đo và kiểm chứng: những dữ liệu hoặc side effect nào đã thực sự commit, những bước nào còn pending hoặc cần bù trừ.
- **Client và UI** cần phân biệt đã gửi, đã nhận, đang xử lý, thành công, thất bại, đang hủy và chưa xác định; không biến một response ACK thành lời khẳng định hoàn tất.

**Câu hỏi cần luôn đặt ra:** “Phản hồi này xác nhận **đã nhận được điều gì**, được ghi bền **ở đâu**, và cần chờ **bằng chứng nào** để nói nghiệp vụ đã hoàn tất?” Nếu hợp đồng API trả lời rõ ba ý đó, cả bên cung cấp lẫn bên tích hợp mới có thể xử lý tác vụ dài và webhook một cách đáng tin.
