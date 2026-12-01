# Lưu mã công việc và cho phép người dùng kiểm tra kết quả

## 1. Vì sao request workflow cần mã theo dõi?

Trong Internal Developer Platform (IDP), lập trình viên có thể gửi yêu cầu tạo repository, cấp database, dựng môi trường, thiết lập pipeline hoặc triển khai dịch vụ. Nhiều yêu cầu cần gọi nhiều hệ thống và mất từ vài giây đến vài phút mới hoàn tất. Người dùng có thể đóng portal, mất kết nối hoặc chuyển sang công việc khác trong lúc workflow vẫn đang chạy.

Nếu kết quả chỉ được trả về trong response của request ban đầu, người dùng có thể mất dấu công việc khi kết nối bị ngắt. Nếu phải gửi lại yêu cầu để hỏi trạng thái, hệ thống có nguy cơ thực hiện thao tác lần nữa và tạo tài nguyên trùng. Nếu chỉ hiển thị thông báo “đã tiếp nhận”, người dùng không biết công việc đang chờ, đang chạy, thất bại hay đã hoàn tất.

Giải pháp là tạo một **mã công việc (operation ID hoặc job ID)** ngay khi IDP tiếp nhận yêu cầu, lưu một bản ghi trạng thái bền vững và cung cấp cách tra cứu kết quả bằng mã đó. Mã theo dõi trở thành điểm tham chiếu xuyên suốt giữa portal, API, workflow engine, worker và các hệ thống nền tảng.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, cơ chế này là một phần của trải nghiệm self-service: người dùng gửi yêu cầu một lần, nhận mã theo dõi, xem tiến độ và lấy kết quả khi sẵn sàng. Đội nền tảng cũng có thể dùng mã để truy vết, hỗ trợ và kiểm toán.

## 2. Operation ID là gì và dùng để làm gì?

Operation ID là định danh duy nhất của một lần thực thi nghiệp vụ. Nó đại diện cho yêu cầu đã được IDP tiếp nhận và theo dõi qua vòng đời xử lý. Job ID thường được dùng với cùng ý nghĩa trong hệ thống hàng đợi hoặc bộ thực thi tác vụ; tùy kiến trúc, operation có thể chứa một hoặc nhiều job con.

Ví dụ, người dùng yêu cầu tạo một dịch vụ mới. IDP có thể tạo operation `op-7f31c2` để đại diện cho toàn bộ hành trình; bên trong có các job tạo repository, cấp database, cấu hình pipeline và triển khai. Người dùng theo dõi operation cấp cao, còn đội nền tảng có thể truy vấn từng job khi điều tra.

Một mã công việc tốt có các đặc điểm:

- **Duy nhất:** không trùng với operation khác trong phạm vi hệ thống.
- **Ổn định:** giữ nguyên trong toàn bộ vòng đời của yêu cầu.
- **Không mang ý nghĩa nhạy cảm:** không nhúng email, tên nhóm, tên dịch vụ hoặc thông tin bí mật vào mã.
- **Có thể tra cứu:** API hoặc giao diện có thể dùng mã để lấy trạng thái và kết quả.
- **Có kiểm soát truy cập:** biết mã không đồng nghĩa có quyền xem operation.
- **Có thể tương quan:** liên kết được với request ID, trace ID, workflow run và mã tài nguyên ở hệ thống nguồn.

Operation ID không nên được xem là mật khẩu hoặc cơ chế phân quyền. Người dùng phải được xác thực và kiểm tra quyền trên operation trước khi xem dữ liệu hoặc thực hiện hành động.

## 3. Tạo và lưu bản ghi operation

Khi nhận request, API nên xác thực người dùng, kiểm tra đầu vào và quyền cơ bản, sau đó ghi operation vào kho dữ liệu bền vững trước khi trả mã theo dõi. Việc ghi nhận cần đủ chắc chắn để worker có thể tiếp tục xử lý ngay cả khi API process khởi động lại.

Một bản ghi operation thường gồm:

| Nhóm thông tin | Trường ví dụ | Mục đích |
|---|---|---|
| Định danh | `operationId`, `requestId`, `correlationId` | Tra cứu và nối các log, event, workflow |
| Chủ thể | `requestedBy`, `ownerGroup`, `serviceId` | Xác định người yêu cầu và đối tượng chịu trách nhiệm |
| Loại công việc | `operationType`, `templateId`, `environment` | Cho biết workflow nào đang được thực hiện |
| Trạng thái | `status`, `currentStep`, `progressMessage` | Hiển thị tiến độ và kết quả |
| Thời gian | `createdAt`, `startedAt`, `updatedAt`, `completedAt` | Đo thời gian và phát hiện operation bị treo |
| Kết quả | `result`, `resourceRefs`, `resultLinks` | Trả thông tin tài nguyên hoặc liên kết sau khi hoàn tất |
| Lỗi | `errorCode`, `errorMessage`, `failedStep`, `retryable` | Hướng dẫn khắc phục và hỗ trợ điều tra |
| Kiểm soát | `idempotencyKey`, `attempt`, `expiresAt` | Chống tạo trùng, theo dõi lần thử và quản lý lưu trữ |

Ví dụ bản ghi minh họa:

```json
{
  "operationId": "op-7f31c2",
  "operationType": "service.create",
  "requestedBy": "user-1842",
  "ownerGroup": "team-commerce",
  "serviceId": "order-status-api",
  "status": "running",
  "currentStep": "provision-database",
  "createdAt": "2026-12-01T03:20:00Z",
  "updatedAt": "2026-12-01T03:20:24Z",
  "correlationId": "corr-92ac1"
}
```

Đây là ví dụ cấu trúc khái niệm, không phải schema bắt buộc. Tên trường và định dạng thời gian cần được chuẩn hóa trong API của IDP.

### 3.1. Lưu operation và đưa việc vào hàng đợi an toàn

Một lỗi thiết kế thường gặp là API ghi operation vào database rồi gửi message sang queue bằng hai thao tác độc lập. Nếu database ghi thành công nhưng publish message thất bại, operation sẽ ở trạng thái accepted nhưng không có worker xử lý. Nếu message được gửi trước rồi database rollback, worker có thể nhận một công việc không có bản ghi theo dõi.

Có thể dùng transactional outbox: trong cùng giao dịch dữ liệu, lưu operation và một outbox event; một publisher riêng đọc outbox rồi gửi message tới queue. Consumer cần idempotent vì message có thể được giao lại. Cách này giảm nguy cơ mất liên kết giữa bản ghi operation và công việc thực thi.

### 3.2. Không lưu dữ liệu nhạy cảm không cần thiết

Bản ghi operation thường tồn tại lâu hơn request ban đầu. Chỉ lưu dữ liệu cần để thực thi, hiển thị và kiểm toán. Không ghi password, token, private key hoặc payload chứa dữ liệu nhạy cảm vào progress message hay error detail. Với thông tin cấu hình, nên lưu secret reference thay vì giá trị secret.

## 4. Thiết kế vòng đời và trạng thái công việc

Trạng thái cần phản ánh rõ công việc đang ở đâu và người dùng có thể làm gì tiếp theo. Một state machine đơn giản có thể gồm:

| Trạng thái | Ý nghĩa | Cách hiển thị cho người dùng |
|---|---|---|
| `accepted` | Request đã được ghi nhận và có operation ID | Đã tiếp nhận yêu cầu |
| `queued` | Đang chờ worker hoặc năng lực xử lý | Đang chờ xử lý |
| `running` | Workflow đang thực hiện các bước | Đang thực hiện: tên bước hiện tại |
| `waiting_approval` | Cần người có thẩm quyền quyết định | Đang chờ phê duyệt |
| `succeeded` | Công việc hoàn tất và kết quả đã được ghi nhận | Hoàn tất, kèm liên kết kết quả |
| `failed` | Không thể hoàn tất sau các lần thử được phép | Thất bại, kèm nguyên nhân và hướng xử lý |
| `cancel_requested` | Người dùng yêu cầu hủy, hệ thống đang xử lý việc dừng an toàn | Đang xử lý yêu cầu hủy |
| `cancelled` | Công việc đã dừng theo quy tắc cho phép | Đã hủy |
| `expired` | Operation đã hết thời hạn theo chính sách | Hết hạn; xem hướng dẫn gửi yêu cầu mới nếu cần |

Trạng thái cần có quy tắc chuyển đổi. Ví dụ, operation có thể chuyển từ `accepted` sang `queued`, rồi `running`, sau đó `succeeded`. Nếu cần phê duyệt, nó chuyển từ `running` sang `waiting_approval`, rồi tiếp tục `running` khi được duyệt. Operation đã `succeeded` không nên quay lại `running` do một event cũ đến muộn.

```mermaid
stateDiagram-v2
    [*] --> accepted
    accepted --> queued
    queued --> running
    running --> waiting_approval
    waiting_approval --> running: approved
    waiting_approval --> failed: rejected
    running --> succeeded
    running --> failed
    accepted --> cancel_requested
    queued --> cancel_requested
    running --> cancel_requested
    cancel_requested --> cancelled
    running --> expired
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
    expired --> [*]
```

Đây là state machine tham khảo. Một hệ thống có thể có trạng thái chi tiết hơn như `partially_succeeded`, `compensating` hoặc `blocked`. Cần tránh tạo quá nhiều trạng thái khiến người dùng khó hiểu; các trạng thái kỹ thuật có thể được ánh xạ thành một số trạng thái trải nghiệm đơn giản.

## 5. API tiếp nhận và tra cứu kết quả

Một API bất đồng bộ thường tách thao tác tạo request khỏi thao tác lấy trạng thái.

### 5.1. Gửi yêu cầu

Client gửi request với idempotency key để tránh tạo operation trùng khi người dùng nhấn gửi nhiều lần hoặc client retry sau timeout:

```http
POST /api/v1/service-requests
Idempotency-Key: 4a2e-create-order-status
Content-Type: application/json

{
  "serviceName": "order-status-api",
  "owner": "team-commerce",
  "template": "http-service",
  "environment": "development"
}
```

Nếu request được tiếp nhận, API có thể trả:

```http
202 Accepted
Location: /api/v1/operations/op-7f31c2

{
  "operationId": "op-7f31c2",
  "status": "accepted",
  "statusUrl": "/api/v1/operations/op-7f31c2"
}
```

`202 Accepted` có nghĩa request đã được tiếp nhận để xử lý, không khẳng định repository hoặc tài nguyên đã sẵn sàng. Response nên trả operation ID và URL tra cứu ngay khi bản ghi đã được lưu bền vững.

### 5.2. Tra cứu trạng thái

Client gọi endpoint trạng thái bằng operation ID:

```http
GET /api/v1/operations/op-7f31c2
```

Response khi đang chạy có thể là:

```json
{
  "operationId": "op-7f31c2",
  "status": "running",
  "currentStep": "provision-database",
  "message": "Đang cấp database cho môi trường development",
  "createdAt": "2026-12-01T03:20:00Z",
  "updatedAt": "2026-12-01T03:20:24Z",
  "statusUrl": "/api/v1/operations/op-7f31c2"
}
```

Response khi hoàn tất có thể bổ sung kết quả:

```json
{
  "operationId": "op-7f31c2",
  "status": "succeeded",
  "completedAt": "2026-12-01T03:22:10Z",
  "result": {
    "serviceId": "order-status-api",
    "repositoryUrl": "https://git.example/commerce/order-status-api",
    "catalogUrl": "https://idp.example/catalog/order-status-api",
    "environment": "development"
  }
}
```

Không nên trả toàn bộ nội dung log hoặc cấu hình bí mật trong status response. Kết quả nên chứa các định danh và liên kết tới hệ thống có thẩm quyền, với quyền truy cập được kiểm tra riêng.

### 5.3. Tra cứu lịch sử và danh sách công việc

Ngoài tra cứu một operation, portal có thể cung cấp danh sách các yêu cầu gần đây của người dùng hoặc nhóm:

```http
GET /api/v1/operations?serviceId=order-status-api&limit=20
```

Danh sách nên hỗ trợ phân trang, lọc theo service, trạng thái, thời gian hoặc loại công việc. Không nên trả mọi operation cho mọi người dùng. Quyền xem có thể dựa trên người yêu cầu, service owner, nhóm sở hữu hoặc vai trò vận hành.

## 6. Hiển thị tiến độ và kết quả có ích

Người dùng cần hiểu operation đang làm gì, bước nào đã hoàn tất và kết quả cuối cùng nằm ở đâu. Chỉ hiển thị một spinner vô thời hạn không đủ để tạo niềm tin.

Một trang chi tiết operation có thể gồm:

- Mã operation và thời điểm gửi yêu cầu.
- Người gửi, service và môi trường liên quan.
- Trạng thái tổng thể và bước hiện tại.
- Danh sách bước với trạng thái, thời điểm và thông báo ngắn.
- Lỗi hoặc yêu cầu phê duyệt nếu có.
- Kết quả và liên kết tới repository, catalog, deployment, dashboard hoặc tài nguyên.
- Hành động được phép như xem log, thử lại hoặc yêu cầu hủy.

Ví dụ tiến độ:

| Bước | Trạng thái | Thông tin hiển thị |
|---|---|---|
| Kiểm tra request | Hoàn tất | Metadata và quyền hợp lệ |
| Tạo repository | Hoàn tất | Liên kết repository |
| Cấp database | Đang chạy | Đang chờ hệ thống cấp phát |
| Thiết lập pipeline | Chưa bắt đầu | Sẽ chạy sau khi database sẵn sàng |
| Triển khai development | Chưa bắt đầu | Chờ pipeline hoàn tất |

Progress message nên mô tả công việc và trạng thái, không tiết lộ chi tiết nội bộ không cần thiết. Nếu hệ thống không thể đo phần trăm chính xác, hãy hiển thị các bước và trạng thái thay vì một con số phần trăm giả tạo.

### 6.1. Kết quả cần có liên kết trực tiếp

Khi operation thành công, người dùng cần biết mình nhận được gì. Với yêu cầu tạo dịch vụ, kết quả có thể gồm repository URL, service catalog URL, pipeline URL và môi trường đầu tiên. Với yêu cầu cấp database, kết quả nên chứa resource reference, trạng thái và hướng dẫn lấy credential an toàn.

Liên kết cần có nhãn mô tả rõ đích đến. Tránh trả một danh sách URL không giải thích hoặc liên kết tới tài nguyên mà người dùng không có quyền xem.

### 6.2. Lỗi và bước tiếp theo

Khi operation thất bại, hãy chỉ ra bước lỗi, mã tham chiếu, nguyên nhân đã xác định và hành động có thể thực hiện. Phân biệt lỗi người dùng có thể sửa, lỗi cần phê duyệt và lỗi tạm thời của hệ thống nguồn.

Ví dụ: “Không thể cấp database vì quota storage của nhóm đã hết. Chọn profile nhỏ hơn hoặc gửi yêu cầu tăng quota. Mã tham chiếu: `op-7f31c2`.” Thông tin này hữu ích hơn một thông báo chung như “Provisioning failed”.

## 7. Cách cập nhật trạng thái: polling, event và push

Có nhiều cách để giao diện nhận thay đổi sau khi operation được tạo.

| Cách | Cơ chế | Ưu điểm | Lưu ý |
|---|---|---|---|
| Polling | Client định kỳ gọi status endpoint | Đơn giản, dễ phục hồi sau khi mở lại trang | Dùng backoff, giới hạn tần suất và dừng khi terminal state |
| Webhook | Server gửi callback tới hệ thống đăng ký | Hữu ích cho tích hợp giữa hệ thống | Cần xác thực, retry và xử lý event trùng |
| Event stream | Client hoặc consumer nhận event trạng thái | Cập nhật nhanh và phù hợp nhiều consumer | Cần xử lý mất kết nối, thứ tự và replay |
| Server-sent events/WebSocket | Server đẩy cập nhật tới portal | Trải nghiệm tiến độ trực tiếp | Vẫn cần API tra cứu bền vững khi kết nối mất |

Trong portal, polling là lựa chọn đơn giản cho phiên bản đầu. Có thể tăng khoảng thời gian giữa các lần gọi khi operation chạy lâu, tôn trọng `Retry-After` nếu có và dừng polling khi trạng thái đã kết thúc. Khi người dùng quay lại trang, portal lấy trạng thái mới nhất từ server thay vì dựa vào dữ liệu cũ trong trình duyệt.

Push hoặc event có thể cải thiện độ mới nhưng không nên là nguồn duy nhất của sự thật. Operation store vẫn cần giữ trạng thái hiện tại để client có thể truy vấn lại sau khi mất event.

## 8. Retry, hủy và xử lý công việc một phần

Các hành động trên operation phải được định nghĩa rõ ràng vì không phải công việc nào cũng có thể chạy lại hoặc hủy ở mọi thời điểm.

### 8.1. Retry

Retry phù hợp khi lỗi tạm thời và hệ thống biết cách tiếp tục an toàn. Có hai cách phổ biến:

- **Retry bước lỗi:** tiếp tục từ bước thất bại nếu các bước trước đã hoàn tất và kết quả còn hợp lệ.
- **Tạo operation mới:** dùng khi request cần thay đổi đầu vào hoặc operation cũ đã ở trạng thái kết thúc.

Không nên tạo một operation mới cho mỗi lần người dùng refresh hoặc nhấn lại khi request đầu chưa rõ kết quả. Idempotency key giúp trả lại operation đã được tạo cho cùng một ý định request. Mỗi attempt nên có số lần thử, thời điểm và kết quả riêng.

### 8.2. Hủy

Hủy là một yêu cầu điều khiển, không phải thao tác xóa bản ghi operation. Workflow cần kiểm tra bước hiện tại và xác định có thể dừng an toàn hay không. Nếu tài nguyên đã được tạo, hệ thống có thể cần chạy bước bù trừ hoặc giữ tài nguyên để điều tra.

Portal nên phân biệt “đã yêu cầu hủy” với “đã hủy”. Nếu một bước không thể hủy, cần giải thích lý do và cung cấp lựa chọn tiếp theo phù hợp.

### 8.3. Trạng thái một phần

Một workflow tạo repository thành công nhưng cấp database thất bại đã tạo ra kết quả một phần. Operation cần lưu các tài nguyên đã tạo và trạng thái bù trừ để người dùng hoặc đội vận hành không tạo trùng khi xử lý tiếp.

Có thể biểu diễn các bước đã hoàn tất và phần cần xử lý. Nếu workflow tự động bù trừ, hãy cập nhật tiến độ bù trừ và ghi lại tài nguyên đã được thu hồi. Nếu không thể bù trừ an toàn, đánh dấu operation cần can thiệp và chỉ rõ những gì còn tồn tại.

## 9. Phân quyền và bảo vệ thông tin operation

Operation record có thể chứa tên dịch vụ, owner, môi trường, tài nguyên, lỗi và liên kết nội bộ. Vì vậy, API tra cứu cần kiểm tra quyền ở mọi lần đọc hoặc hành động.

- Xác thực người dùng trước khi tra cứu operation.
- Kiểm tra người yêu cầu, service owner, nhóm hoặc vai trò có quyền xem.
- Không coi operation ID khó đoán là biện pháp phân quyền.
- Kiểm tra quyền riêng cho các liên kết tới log, deployment, secret hoặc tài nguyên nhạy cảm.
- Không để người dùng sửa `requestedBy`, owner hoặc trạng thái operation qua request tra cứu.
- Ghi audit cho phê duyệt, retry, cancel và truy cập kết quả nhạy cảm khi cần.
- Dùng service identity có quyền tối thiểu cho worker và connector.
- Giới hạn tốc độ tra cứu để tránh dò mã operation hoặc gây tải lên operation store.

Operation ID nên đủ ngẫu nhiên hoặc dùng định danh khó đoán để giảm khả năng liệt kê, nhưng điều này chỉ bổ sung bảo vệ. Authorization vẫn phải được thực thi ở server.

## 10. Lưu trữ, thời hạn và lịch sử công việc

Operation record cần tồn tại đủ lâu để người dùng kiểm tra kết quả và đội nền tảng điều tra sự cố. Thời hạn lưu phụ thuộc loại công việc, nhu cầu kiểm toán và chính sách dữ liệu.

Hãy phân biệt:

- **Trạng thái hiện tại:** thông tin tối thiểu để portal và API biết operation đang ở đâu.
- **Lịch sử bước:** các lần thực thi, trạng thái, thời gian và mã lỗi.
- **Kết quả:** resource reference, liên kết và metadata đầu ra.
- **Log chi tiết:** dữ liệu chẩn đoán có thể được lưu ở hệ thống logging riêng với quyền và retention riêng.

Không cần lưu toàn bộ log trong operation database. Có thể lưu log ở nền tảng observability và giữ liên kết có kiểm soát trong operation. Khi hết retention, xóa hoặc ẩn dữ liệu theo policy; nếu cần giữ audit lâu hơn, chỉ lưu những trường tối thiểu được phép.

Các operation đang chạy quá lâu cần được phát hiện qua heartbeat hoặc `updatedAt`. Một watchdog có thể đánh dấu operation stale, cảnh báo owner hoặc khởi động quy trình khôi phục. Không tự đánh dấu failed chỉ vì worker chưa cập nhật trong một khoảng ngắn nếu công việc có thể vẫn đang chạy ở hệ thống nguồn.

## 11. Ví dụ xuyên suốt: theo dõi yêu cầu tạo dịch vụ

Một lập trình viên chọn template HTTP service và gửi yêu cầu tạo `order-status-api`.

**Tiếp nhận:** IDP kiểm tra metadata và quyền, tạo operation `op-7f31c2`, lưu người yêu cầu, service ID, template version và idempotency key. API trả `202 Accepted` cùng status URL.

**Thực thi:** worker xử lý lần lượt tạo repository, đăng ký catalog, cấp database, thiết lập pipeline và triển khai development. Mỗi bước cập nhật trạng thái và thời gian. Khi database đang được cấp, portal hiển thị `running` cùng tên bước.

**Tra cứu:** người dùng đóng trình duyệt. Sau đó họ mở mục “Yêu cầu của tôi”, chọn operation `op-7f31c2`; portal gọi status endpoint và hiển thị trạng thái mới nhất. Không cần gửi lại yêu cầu tạo dịch vụ.

**Hoàn tất:** operation chuyển sang `succeeded`. Kết quả chứa repository URL, catalog URL, pipeline run và deployment development. Người dùng có thể mở từng liên kết để tiếp tục công việc.

**Nếu thất bại:** giả sử provisioning database gặp lỗi quota. Operation chuyển sang `failed` hoặc trạng thái cần can thiệp theo chính sách; giao diện hiển thị bước lỗi, mã tham chiếu và cách yêu cầu quota. Repository đã tạo vẫn được liệt kê để người dùng hiểu trạng thái một phần.

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant Store as Operation store
    participant Worker as Workflow worker
    participant Source as Platform systems
    Dev->>API: POST service request
    API->>Store: Save operation and outbox event
    API-->>Dev: 202 + operationId + statusUrl
    Worker->>Store: Claim operation
    Worker->>Source: Create repository / provision / deploy
    Source-->>Worker: Step result
    Worker->>Store: Update step and operation status
    Dev->>API: GET operation status
    API->>Store: Read latest authorized state
    Store-->>API: Status, progress, result links
    API-->>Dev: Operation response
```

## 12. Đo lường chất lượng theo dõi operation

Đội nền tảng nên đo cả khả năng thực thi lẫn khả năng người dùng tự tìm được kết quả.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Tiếp nhận | Tỷ lệ request có operation record; lỗi tạo operation | Không để request đã nhận nhưng mất mã theo dõi |
| Thực thi | Thời gian theo operation và từng bước; tỷ lệ thành công | Tìm bước gây chậm hoặc lỗi |
| Trạng thái | Operation stale, thời gian không có heartbeat, queue age | Phát hiện công việc bị treo |
| Trải nghiệm | Tỷ lệ người dùng xem được kết quả; số lần gửi trùng; ticket hỏi trạng thái | Người dùng có tự theo dõi được không? |
| Khả năng phục hồi | Retry thành công, operation một phần, lỗi bù trừ | Workflow có phục hồi an toàn không? |
| Bảo mật | Truy cập bị từ chối, truy cập bất thường, dữ liệu nhạy cảm trong response | Operation data có được bảo vệ không? |
| Lưu trữ | Số operation theo trạng thái, dung lượng, record quá hạn | Retention có phù hợp không? |

Nên theo dõi thời gian từ lúc submit đến khi người dùng nhận được kết quả hữu ích, không chỉ thời gian worker hoàn tất. Một operation có thể kết thúc nhanh nhưng người dùng vẫn phải tìm nhiều nơi để lấy repository, dashboard và thông tin tài nguyên.

## 13. Những sai lầm thường gặp

- **Chỉ trả mã job mà không lưu trạng thái bền vững:** API restart hoặc worker lỗi khiến không thể tra cứu. Hãy lưu operation record trước khi xác nhận tiếp nhận.
- **Coi operation ID là bí mật truy cập:** người biết mã có thể đọc thông tin của nhóm khác. Hãy xác thực và phân quyền mỗi lần tra cứu.
- **Chỉ hiển thị spinner:** người dùng không biết bước nào đang chạy. Hãy hiển thị trạng thái, bước hiện tại và thời điểm cập nhật.
- **Không trả liên kết kết quả:** người dùng biết công việc thành công nhưng vẫn phải tìm repository hoặc tài nguyên. Hãy lưu result references.
- **Tạo operation mới khi client timeout:** có thể cấp phát trùng. Hãy dùng idempotency key và cho phép tra cứu request trước.
- **Không lưu trạng thái từng bước:** khó xử lý workflow thất bại giữa chừng. Hãy lưu step history và tài nguyên đã tạo.
- **Retry hoặc cancel không có quy tắc:** có thể lặp tác dụng phụ hoặc bỏ lại tài nguyên. Hãy xác định thao tác nào an toàn và trạng thái nào cho phép.
- **Lưu toàn bộ log vào operation store:** làm phình dữ liệu và trộn quyền truy cập. Hãy lưu log riêng, liên kết bằng correlation ID.
- **Không có retention và watchdog:** dữ liệu cũ tích lũy hoặc operation bị treo không ai phát hiện. Hãy đặt thời hạn và giám sát stale state.

## 14. Kết luận

Mã công việc và bản ghi operation giúp IDP duy trì một điểm tham chiếu ổn định từ lúc tiếp nhận yêu cầu đến khi trả kết quả. Người dùng nhận operation ID cùng status URL, có thể rời giao diện rồi quay lại kiểm tra tiến độ, lỗi và tài nguyên được tạo. Đội nền tảng dùng cùng định danh để nối log, workflow, event và hệ thống nguồn.

Để cơ chế này tin cậy, cần lưu operation bền vững, xác định state machine, cập nhật tiến độ từng bước, cung cấp API tra cứu và result links, chống request trùng, kiểm soát retry/cancel, phân quyền dữ liệu và quản lý retention. Khi người dùng luôn biết yêu cầu đang ở đâu và kết quả nằm ở đâu, quy trình tự phục vụ trở nên minh bạch và dễ vận hành hơn.
