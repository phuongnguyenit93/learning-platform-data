# Đối soát trạng thái sau timeout và kết quả chưa xác định

Một hệ thống tích hợp gửi yêu cầu tạo đơn hàng, thu tiền hoặc cập nhật tồn kho rồi gặp **timeout**. Client không nhận được phản hồi thành công, nhưng điều đó **không chứng minh thao tác đã thất bại**. Server có thể đã ghi dữ liệu, cổng thanh toán có thể đã thu tiền, hoặc công việc nền vẫn đang chạy sau khi kết nối HTTP đóng.

Đây là bài toán **kết quả chưa xác định** (*unknown outcome*). Để xử lý an toàn, API cần một cách nhận diện ý định nghiệp vụ, lưu trạng thái bền vững, tra cứu kết quả, đối soát với nguồn sự thật và quyết định có nên tiếp tục xử lý hay không. Nếu chỉ thấy timeout rồi tạo request mới, hệ thống có nguy cơ tạo đơn trùng, thu tiền hai lần, phát hai sự kiện hoặc ghi sai sổ đối soát.

Bài học thuộc chương **Độ tin cậy và hành vi khi có sự cố** trong module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, chúng ta sẽ liên kết ngữ nghĩa request-response, HTTP status, idempotency, phiên bản dữ liệu, bảo mật, hiệu năng và khả năng tương thích để đưa ra quy trình đối soát đáng tin cậy.

Sau bài học, người học có thể:

- Phân biệt *request timeout*, *business failure*, *processing* và *unknown outcome*.
- Thiết kế mã định danh giao dịch cho phép tra cứu ngay cả khi phản hồi tạo ban đầu bị mất.
- Xác định nguồn sự thật, chính sách polling, webhook và thứ tự ghi nhận kết quả.
- Xây state machine và workflow đối soát để không kết luận sai “thất bại” hoặc thực hiện trùng tác dụng phụ.
- Xử lý 404, 409, 202, 5xx và các trạng thái chưa nhất quán theo hợp đồng.
- Kiểm thử timeout trước/sau commit, crash, webhook lặp, trạng thái lỗi thời và đối soát thủ công.

## 1. Timeout không tương đương thất bại nghiệp vụ

Xét một ứng dụng gọi API thanh toán:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "checkout-482-attempt-1"

{
  "clientOperationId": "op_client_482_1",
  "orderId": "ord_482",
  "amountMinor": 450000,
  "currency": "VND"
}
```

Client chờ 5 giây rồi hết thời gian chờ. Có ít nhất bốn diễn biến khác nhau có thể dẫn đến cùng hiện tượng đó:

| Diễn biến thực tế | Trạng thái nghiệp vụ có thể có | Client chỉ quan sát được |
|---|---|---|
| Request chưa đến API server | Chưa tiếp nhận | Timeout/lỗi kết nối |
| API nhận request nhưng chưa bắt đầu gọi provider | Đã tiếp nhận, đang chờ | Timeout |
| Provider đã thu tiền, nhưng phản hồi bị mất trên đường về | **Đã thanh toán** | Timeout |
| Provider nhận thao tác nhưng trả kết quả chậm hoặc chưa chốt | **Đang xử lý / chưa xác định** | Timeout |

Một HTTP `504 Gateway Timeout` cũng có thể xuất hiện khi proxy đợi upstream quá lâu. Mã `504` cho biết vấn đề **trong vai trò gateway/proxy**, không xác nhận provider hoặc database đã rollback.

### Ba trục cần tách riêng

| Trục | Ví dụ | Câu hỏi |
|---|---|---|
| **Truyền thông** | Kết nối thành công, timeout, reset | Client có nhận được response không? |
| **Tiến độ thực thi** | Chưa tiếp nhận, queued, processing, completed | Hệ thống đã đi tới bước nào? |
| **Kết quả nghiệp vụ** | Thành công, thất bại cuối, chưa biết | Có thật sự tạo đơn/thu tiền/ghi dữ liệu không? |

Đừng dùng một cờ boolean `success=false` để biểu diễn cả ba trục. **Không biết kết quả** phải là một trạng thái riêng, vì hướng xử lý an toàn khác hoàn toàn với **đã xác minh thất bại**.

## 2. Hình dung cửa sổ bất định trên dòng thời gian

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as Database
  participant P as Payment Provider
  C->>A: POST /payments (key K, operation O)
  A->>D: Ghi nhận ý định O
  D-->>A: Commit
  A->>P: Tạo thanh toán (reference O)
  P-->>P: Thu tiền thành công
  Note over P,A: Response của provider bị chậm hoặc thất lạc
  Note over C,A: Kết nối HTTP tới client hết thời gian chờ
  C--xA: Timeout (không biết kết quả)
  A->>D: Ghi UNKNOWN / cần đối soát
  C->>A: GET /payment-operations/by-client-id/O
  A-->>C: 200 status=unknown
  A->>P: Tra cứu giao dịch theo reference O
  P-->>A: Giao dịch đã thành công
  A->>D: Chốt SUCCEEDED và paymentId
  C->>A: GET /payment-operations/by-client-id/O
  A-->>C: 200 status=succeeded
```

Sơ đồ mô tả một khả năng. API không phải lúc nào cũng có cơ hội ghi `UNKNOWN`: tiến trình có thể crash trước bước ghi cuối. Vì vậy phải có **ý định thao tác được ghi bền vững trước side effect quan trọng**, hoặc một ràng buộc nghiệp vụ cho phép phát hiện lại thao tác khi phục hồi.

Điểm quan trọng không phải HTTP request đã kết thúc như thế nào, mà là **nguồn sự thật nào xác nhận tác dụng đã xảy ra**.

## 3. Xác định nguồn sự thật cho từng bước nghiệp vụ

Đối soát không thể bắt đầu bằng một câu trả lời chung chung “hãy kiểm tra log”. Trước hết phải biết hệ thống nào có quyền xác nhận trạng thái của từng tác dụng.

Ví dụ tạo đơn kèm thanh toán và giữ tồn kho:

| Bước | Nguồn sự thật phù hợp | Cần đối soát gì? |
|---|---|---|
| Tạo đơn hàng | Bảng order và transaction nội bộ | Đã có đơn theo client reference chưa? |
| Giữ tồn kho | Reservation record của inventory service | Đã giữ bao nhiêu, còn hiệu lực không? |
| Thu tiền | Giao dịch/ledger của payment provider hoặc hệ thống thanh toán có thẩm quyền | Đã thu, từ chối, chờ xử lý hay hoàn tiền? |
| Gửi sự kiện | Outbox/event store, consumer deduplication state | Sự kiện đã phát/được xử lý chưa? |
| Gửi email | Message provider và bản ghi notification | Đã tiếp nhận/gửi hay kết quả chưa rõ? |

Không nên kết luận **“chưa thanh toán”** chỉ vì bảng payment nội bộ chưa có trạng thái `succeeded`. Nếu provider đã nhận và xử lý request, nguồn sự thật cần bao gồm **trạng thái phía provider** và một tham chiếu chung có thể tra cứu.

Tương tự, một log có dòng `"sendPayment started"` không xác nhận đã thu tiền; một log báo timeout không chứng minh provider từ chối giao dịch.

### 3.1. Kết quả kỹ thuật và kết quả nghiệp vụ có thể khác nhau

Ví dụ `HTTP 200` từ provider có thể nghĩa là **đã tiếp nhận một job xử lý** chứ chưa phải tiền đã được thu. Client tích hợp phải xem **schema response và trạng thái nghiệp vụ**, không suy luận chỉ từ status HTTP.

Ngược lại, một response `5xx` có thể xuất hiện sau khi server đã ghi DB thành công nhưng gặp lỗi ở bước tạo response hoặc logging. Vì vậy **status HTTP là một quan sát của một lần trao đổi**, không phải bản ghi sổ cái thay thế nguồn sự thật.

## 4. Định danh thao tác phải tồn tại trước timeout

Một API chỉ trả `paymentId` trong response `201` có điểm yếu: nếu response đó bị mất, client chưa biết ID để truy vấn kết quả. Cách thiết kế đáng tin hơn là có một **tham chiếu ổn định từ trước lần gửi đầu tiên**.

Ví dụ:

```text
orderId            = ord_482
clientOperationId  = op_client_482_1
idempotencyKey     = checkout-482-attempt-1
serverOperationId  = op_7AD (có thể chỉ biết sau khi API ghi nhận)
providerReference  = payref_op_client_482_1
```

Các khái niệm không nhất thiết đồng nhất:

| Định danh | Ai tạo? | Mục đích | Lưu ý |
|---|---|---|---|
| `requestId` | Gateway/server | Theo dấu **một lần gọi HTTP** | Mỗi retry có thể có request ID khác |
| `clientOperationId` | Client | Nhận diện **một ý định nghiệp vụ** | Được tạo/lưu trước khi gọi lần đầu |
| `Idempotency-Key` | Client theo hợp đồng API | Nhận diện các lần thử của cùng ý định | Có scope và thời hạn deduplication |
| `serverOperationId` | Server | Truy vấn trạng thái job/giao dịch bên trong API | Có thể không đến tay client nếu response mất |
| `providerReference` | API hoặc provider theo hợp đồng | Tra cứu side effect ở dịch vụ ngoài | Phải được truyền/lưu ổn định, có thể khác key HTTP |
| `paymentId` | Hệ thống thanh toán | Tài nguyên thanh toán đã hình thành | Chưa chắc có khi trạng thái còn unknown |

**Sai lầm thường gặp:** Lấy `requestId` của từng HTTP attempt làm ID giao dịch. Khi retry, request ID thay đổi, nên không còn cách liên kết về cùng ý định.

### 4.1. Phạm vi định danh và bảo mật

Một ID không tự cấp quyền xem dữ liệu. Endpoint tra cứu cần kiểm tra danh tính, tenant, quan hệ với đơn và scope của thao tác. Server phải tránh để hai tenant cùng `clientOperationId` bị trộn kết quả.

Có thể đặt unique constraint theo bộ:

```text
(
  authenticated_tenant_id,
  client_application_id,
  canonical_operation_type,
  client_operation_id
)
```

Đây là mô hình minh họa; phạm vi thực tế có thể khác, nhưng phải được công bố và thực thi bằng **nguồn danh tính đáng tin**, không dựa vào header tenant tự khai.

## 5. Đăng ký ý định bền vững trước side effect

Một endpoint có thể chia thành hai giai đoạn:

1. **Tiếp nhận ý định:** validate, xác thực, kiểm tra quyền, lưu operation record và outbox event trong một DB transaction; chỉ khi commit thành công mới coi là đã tiếp nhận bền vững.
2. **Thực thi:** worker xử lý, cập nhật tiến độ, gọi provider qua reference ổn định, đối soát kết quả, chốt trạng thái.

```mermaid
flowchart TD
  A["POST có operation ID/key"] --> B["Auth, quyền, validate, fingerprint"]
  B --> C{"Đã có operation cùng scope?"}
  C -->|Chưa| D["Transaction: tạo operation + outbox"]
  D --> E["Commit bền vững"]
  E --> F["202 Accepted + status URL, nếu còn kết nối"]
  C -->|Có, cùng fingerprint| G["Trả trạng thái/kết quả đã ghi"]
  C -->|Có, khác fingerprint| H["Từ chối mismatch"]
  E --> I["Worker nhận job có claim"]
  I --> J["Gọi provider với reference ổn định"]
  J --> K{"Kết quả?"}
  K -->|Rõ thành công| L["SUCCEEDED"]
  K -->|Rõ thất bại cuối| M["FAILED_FINAL"]
  K -->|Timeout/không rõ| N["UNKNOWN / RECONCILING"]
  N --> O["Tra cứu provider, webhook và ledger"]
  O --> K
```

**Một operation record bền vững không tự tạo exactly-once ở provider.** Nếu worker crash sau khi gọi provider nhưng trước khi ghi kết quả, lần phục hồi vẫn cần tham chiếu truy vấn hoặc cơ chế idempotency do provider hỗ trợ.

### 5.1. Khi nào không nên tách thành job?

Đối với cập nhật cục bộ ngắn trong một DB transaction, server có thể hoàn tất đồng bộ và lưu kết quả idempotency cùng transaction. Nếu commit đã xảy ra nhưng response thất lạc, client dùng cùng key để lấy lại kết quả. Điều quan trọng là **business write và record kết quả phải không có khoảng hở không được bảo vệ**.

Với tác vụ gọi nhiều dịch vụ, xử lý lâu hoặc có mạng không ổn định, mô hình operation/job bền vững thường dễ quan sát và phục hồi hơn giữ kết nối HTTP mở đến khi tất cả hệ thống hoàn tất.

## 6. State machine cho đối soát kết quả

Không nên gom `processing`, `unknown` và `failed` vào cùng một trạng thái `error`. Một mô hình minh họa:

| Trạng thái | Ý nghĩa | Có phải kết quả cuối? |
|---|---|---|
| `RECEIVED` | Đã ghi nhận ý định, chưa bắt đầu thực thi | Chưa |
| `QUEUED` | Đang chờ tài nguyên xử lý | Chưa |
| `PROCESSING` | Đang có worker/nhà cung cấp xử lý | Chưa |
| `UNKNOWN` | Đã gặp sự cố; không thể xác định chắc side effect | Chưa |
| `RECONCILING` | Đang đối chiếu với provider/ledger/nguồn dữ liệu | Chưa |
| `SUCCEEDED` | Có bằng chứng nghiệp vụ hoàn tất theo hợp đồng | Có |
| `FAILED_FINAL` | Có bằng chứng chắc thất bại cuối, không còn tác dụng dở dang | Có |
| `MANUAL_REVIEW` | Tự động chưa thể kết luận, cần nghiệp vụ kiểm tra | Không nên xem là thành công/thất bại |
| `CANCELLED` (nếu có) | Hủy theo chính sách đã xác nhận | Chỉ cuối khi tác dụng đã được xử lý/đối soát đúng |

**Không suy ra `FAILED_FINAL` từ việc số lần retry đã hết.** “Đã hết ngân sách tự động” chỉ là trạng thái vận hành; side effect ngoài có thể vẫn thành công.

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> QUEUED
  QUEUED --> PROCESSING
  PROCESSING --> SUCCEEDED
  PROCESSING --> FAILED_FINAL
  PROCESSING --> UNKNOWN: timeout / crash / mất response
  UNKNOWN --> RECONCILING
  RECONCILING --> SUCCEEDED: có bằng chứng thành công
  RECONCILING --> FAILED_FINAL: có bằng chứng thất bại cuối
  RECONCILING --> MANUAL_REVIEW: hết khả năng đối chiếu tự động
  MANUAL_REVIEW --> RECONCILING: bổ sung bằng chứng
```

Trong triển khai thật, callback đến muộn, refund hoặc chargeback có thể yêu cầu **trạng thái nghiệp vụ tiếp theo** sau khi `SUCCEEDED`, chẳng hạn `REFUNDED`; đó là nghiệp vụ mới hoặc sự kiện điều chỉnh, không nên âm thầm biến thanh toán thành `FAILED_FINAL` mà làm mất lịch sử đã thành công.

### 6.1. Chỉ ghi trạng thái theo chuyển tiếp hợp lệ

Một webhook cũ báo `processing` không được ghi đè record đã `succeeded`. Có thể sử dụng:

- Phiên bản record (*optimistic concurrency/version column*).
- Số thứ tự sự kiện hoặc mốc thời gian đáng tin từ provider nếu có bảo đảm.
- State-transition policy kiểm tra cặp trạng thái cũ/mới.
- Unique constraint cho provider transaction/reference và deduplication theo event ID.
- Transaction ghi nhận kết quả cùng audit/outbox tương ứng.

Đừng giả định callback đến theo thứ tự hay chỉ đến một lần. Nhiều provider dùng cơ chế giao lại *at least once*; webhook lặp phải được xử lý có tính lũy đẳng.

## 7. Hợp đồng HTTP để client tự tra cứu sau timeout

Vì response khởi tạo có thể thất lạc, API nên cung cấp một **endpoint trạng thái truy vấn bằng tham chiếu đã biết trước**.

Ví dụ khởi tạo:

```http
POST /v1/payment-operations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "checkout-482-attempt-1"

{
  "clientOperationId": "op_client_482_1",
  "orderId": "ord_482",
  "amountMinor": 450000,
  "currency": "VND"
}
```

Khi ý định đã được nhận bền vững nhưng chưa hoàn tất, response có thể là:

```http
HTTP/1.1 202 Accepted
Location: /v1/payment-operations/op_7AD
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "clientOperationId": "op_client_482_1",
  "status": "processing",
  "statusUrl": "/v1/payment-operations/op_7AD"
}
```

`202 Accepted` chỉ thể hiện **đã tiếp nhận để xử lý**, không khẳng định thanh toán thành công. Nếu response mất trước khi client biết `op_7AD`, client vẫn có thể truy vấn bằng `clientOperationId` hoặc dùng cơ chế tra cứu idempotency được API công bố:

```http
GET /v1/payment-operations/by-client-id/op_client_482_1 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "clientOperationId": "op_client_482_1",
  "status": "reconciling",
  "result": null,
  "lastCheckedAt": "2026-11-27T10:12:30Z",
  "retryAfterSeconds": 5
}
```

`retryAfterSeconds` là **trường ứng dụng minh họa**, không phải header HTTP chuẩn. Tài liệu phải nói rõ nó dùng cho **lần tra cứu trạng thái tiếp theo**, không phải yêu cầu gửi lại POST bằng một key mới.

### 7.1. Một phản hồi đã đối soát thành công

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "status": "succeeded",
  "result": {
    "paymentId": "pay_381",
    "orderId": "ord_482",
    "amountMinor": 450000,
    "currency": "VND"
  },
  "finalizedAt": "2026-11-27T10:12:35Z"
}
```

Client có thể đánh dấu thao tác thành công **sau khi có kết quả cuối đáng tin**, không chỉ vì request đã được chấp nhận. Nếu status đã thành công nhưng đơn hàng sau đó chuyển sang trạng thái khác, cần đọc tài nguyên nghiệp vụ hiện tại khi cần; status operation phản ánh kết quả thực thi ý định đã định danh.

### 7.2. Status endpoint có thể trả 200 khi operation thất bại

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_7AD",
  "status": "failed_final",
  "failure": {
    "code": "PAYMENT_DECLINED",
    "message": "Giao dịch bị từ chối."
  }
}
```

`200 OK` ở đây có nghĩa **lệnh GET trạng thái đã thực hiện thành công**, không phải nghiệp vụ thanh toán thành công. Client cần kiểm tra `status` và `failure.code`.

Việc mô tả đúng hai cấp kết quả này tránh lỗi phổ biến “HTTP 200 nghĩa là tiền đã thu”.

## 8. Ý nghĩa 404 khi tra cứu kết quả chưa rõ

Khi client gọi `GET /operations/by-client-id/{id}` và nhận `404 Not Found`, có ít nhất ba khả năng trong kiến trúc thực tế:

1. Operation chưa từng được ghi nhận.
2. Operation vừa được ghi nhận nhưng dữ liệu tra cứu chưa đồng bộ tới nơi đang đọc.
3. Client không được phép xem, và API cố ý trả 404 để che giấu tài nguyên.

Vì vậy **404 không tự động chứng minh chưa có side effect**. Điều này đặc biệt quan trọng nếu API có replica chậm, cache danh sách hoặc provider chỉ công bố giao dịch sau một khoảng thời gian.

### 8.1. Làm thế nào để 404 có ý nghĩa chặt chẽ hơn?

Một hợp đồng có thể đưa ra bảo đảm:

> Khi một operation đã được tiếp nhận và có khả năng gây tác dụng phụ, record tham chiếu của nó phải được ghi bền vững và có thể tra cứu qua kênh nhất quán trước khi phát side effect.

Để thực hiện lời hứa đó, cần đọc từ nguồn dữ liệu có tính nhất quán phù hợp, hoặc quy trình đăng ký bền vững và ràng buộc chặt với worker thực thi. Chỉ đặt `clientOperationId` vào request mà không có cơ chế đăng ký/đọc nhất quán không tạo được bảo đảm.

Nếu hệ thống không thể hứa một 404 đáng tin, tài liệu nên nói rõ **cửa sổ quan sát và chính sách kiểm tra lại**:

- Trong một khoảng ngắn sau POST timeout, 404 có thể mang nghĩa “chưa nhìn thấy trong hệ thống tra cứu”.
- Client có thể polling có giới hạn, nhưng không được tự suy ra giao dịch thất bại.
- Sau ngưỡng thời gian/đối soát, nếu vẫn không có bằng chứng, chuyển sang xử lý nghiệp vụ được công bố; không tự đưa kết quả thành `failed_final` chỉ vì hết thời gian.

### 8.2. 404 từ provider cũng cần hiểu theo hợp đồng provider

Một endpoint provider có thể trả `not found` khi giao dịch chưa được index, reference đang chờ xử lý hoặc không thuộc phạm vi account. Nếu provider không bảo đảm rằng `404` là bằng chứng giao dịch **không tồn tại và không thể được tạo sau đó**, không được dùng nó làm cơ sở gửi một khoản thu mới.

**Không thể suy ra bảo đảm của provider từ tên HTTP status**; cần hiểu tài liệu của provider và trạng thái giao dịch của họ.

## 9. Quy trình đối soát theo ba mức bằng chứng

Một chiến lược thực dụng là phân loại bằng chứng:

| Bằng chứng | Mức tin cậy trong ví dụ | Quyết định |
|---|---|---|
| Có record success đã commit và provider transaction reference khớp | Cao khi record và provider phù hợp | Chốt `SUCCEEDED` nếu chưa chốt |
| Provider query xác nhận giao dịch thành công theo reference | Cao nếu provider có thẩm quyền và API tra cứu đáng tin | Chốt `SUCCEEDED`, lưu reference |
| Provider xác nhận thất bại cuối và không có tác dụng phụ | Cao theo bảo đảm hợp đồng provider | Chốt `FAILED_FINAL` |
| API server đã gửi request tới provider, không có response | Không đủ | `UNKNOWN` |
| Provider query trả `processing/pending` | Chưa cuối | Tiếp tục đối soát có giới hạn |
| Provider query trả 404 trong cửa sổ nhất quán cuối | Không đủ | Kiểm tra lại/đối chiếu bổ sung |
| Log chỉ có timeout hoặc HTTP `504` | Không đủ | Không suy ra thành công/thất bại |
| Provider query và webhook mâu thuẫn | Cần xác minh thứ tự/bằng chứng | Không ghi đè tùy tiện; có thể manual review |

**“Bằng chứng cao” phụ thuộc hợp đồng cụ thể của hệ thống nguồn.** Chẳng hạn, một provider có trạng thái `authorized` nhưng chưa `captured` không nên được coi là “đã thu tiền cuối cùng” nếu nghiệp vụ yêu cầu capture.

### 9.1. Phân biệt trạng thái tài chính

Với thanh toán, các trạng thái thường có thể gồm:

- `created`: có bản ghi ý định.
- `authorized`: số tiền được ủy quyền/giữ theo quy trình.
- `captured`: tiền đã được thu theo định nghĩa provider.
- `settled`: hoàn tất đối soát/settlement theo chu kỳ.
- `declined`: từ chối.
- `refunded` hoặc `reversed`: hoàn/đảo giao dịch sau một trạng thái trước đó.

Không nên gộp tất cả thành `success=true`. Cần định nghĩa **điểm thành công nghiệp vụ** của chính API: tạo ý định, ủy quyền, capture hay quyết toán, vì mỗi mốc dẫn đến hành động tiếp theo khác nhau.

## 10. Phối hợp polling, webhook và đối soát định kỳ

Ba cơ chế có vai trò khác nhau:

| Cơ chế | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| **Polling** từ client tới status endpoint | Client chủ động, dễ triển khai và xử lý sau mất callback | Tốn request; có thể đọc trạng thái chưa cập nhật |
| **Webhook/callback** từ provider tới backend | Thông báo nhanh khi provider thay đổi trạng thái | Có thể đến chậm, lặp, sai thứ tự hoặc bị mất |
| **Reconciliation job** tại backend | Định kỳ tìm operation chưa chốt và đối chiếu nguồn sự thật | Cần quota, checkpoint và chiến lược tránh xử lý trùng |

Một hệ thống có thể kết hợp cả ba: webhook cập nhật nhanh, polling giúp client theo dõi, và reconciliation job xử lý những operation webhook bị thiếu hoặc callback không đủ thông tin.

### 10.1. Webhook không phải bằng chứng đáng tin nếu chưa xác minh

Khi nhận webhook, backend cần:

1. Xác thực chữ ký/HMAC, mTLS hoặc cơ chế bảo vệ mà provider công bố.
2. Kiểm tra timestamp/nonce hoặc chính sách chống replay khi được hỗ trợ.
3. Kiểm tra reference, merchant account, amount và currency so với operation nội bộ.
4. Deduplicate event bằng ID ổn định và unique constraint tương ứng.
5. Áp state transition hợp lệ; không đảo `SUCCEEDED` về `PROCESSING` vì callback cũ.
6. Ghi trạng thái và outbox/audit trong transaction phù hợp.
7. Trả response callback theo hướng dẫn provider để hạn chế retry không cần thiết.

Không tin JSON webhook chỉ vì đến đúng endpoint hoặc chứa một `paymentId` có vẻ hợp lệ. **Webhook giả có thể khiến backend chốt sai kết quả nếu thiếu xác thực và kiểm tra nghiệp vụ.**

### 10.2. Polling có hạn mức và backoff

Một status endpoint có thể được gọi thường xuyên bởi nhiều client, vì vậy API cần công bố chu kỳ gợi ý và giới hạn tải. Ví dụ:

```text
Lần tra cứu 1: sau 2 giây
Lần tra cứu 2: sau 4 giây
Lần tra cứu 3: sau 8 giây
Các lần sau: 15–30 giây theo chính sách, có jitter
Dừng tự động sau deadline; vẫn lưu operation ở trạng thái unresolved
```

Các con số chỉ là **minh họa**. Với thao tác tương tác, polling có thể có deadline ngắn; với batch/import, công việc có thể kéo dài nhiều phút hoặc giờ. Khi client dừng polling, server **không được tự coi nghiệp vụ đã hủy**.

Nếu provider/gateway trả `429` hoặc `503` kèm `Retry-After`, tầng đối soát phải tôn trọng chính sách chờ và retry budget thay vì tạo bão truy vấn.

### 10.3. Tránh hai worker đối soát cùng một operation

Nhiều instance có thể cùng nhìn thấy `UNKNOWN`. Chúng cần một cơ chế phân quyền xử lý:

- Claim job bằng unique row/compare-and-swap/transaction hoặc lease có fencing khi cần.
- Bảo toàn `operationId` và provider reference.
- Cập nhật trạng thái với version để tránh lost update.
- Cho phép phục hồi nếu worker chết giữa quá trình.
- Không xóa record chưa xác minh chỉ vì lease hết hạn.

Hai worker cùng **chỉ đọc** trạng thái provider có thể gây thêm tải, nhưng hai worker cùng quyết định **thực thi lại side effect** có rủi ro nghiêm trọng hơn. Vì vậy thao tác “đối soát” cần tách rõ **tra cứu** và **khởi chạy lại**.

## 11. Không tự thực hiện lại khi kết quả vẫn chưa rõ

Giả sử API không biết provider đã thu tiền chưa. Có ba lựa chọn:

| Lựa chọn | Khi nào hợp lý? | Điều kiện an toàn |
|---|---|---|
| **Đối soát bằng truy vấn** | Provider có API tìm giao dịch bằng reference | Dùng tham chiếu bền vững, xác minh amount/currency/account |
| **Gửi lại cùng ý định có idempotency** | Provider hỗ trợ deduplication đúng scope/TTL và thao tác phù hợp | Dùng cùng key/reference, không đổi payload, hiểu contract provider |
| **Dừng tự động, yêu cầu kiểm tra thủ công** | Không thể biết giao dịch đã xảy ra và provider không hỗ trợ an toàn | Không tự charge lại; cung cấp hồ sơ/bằng chứng cho đối soát |

**Không bao giờ dùng timeout làm lý do tự tạo một idempotency key mới cho cùng khoản thanh toán**. Đổi key có thể khiến provider xem đây là giao dịch hoàn toàn mới.

Tương tự, nếu hệ thống định kỳ quét `UNKNOWN` và tự gọi `POST /payments` một lần nữa bằng request mới, đó không còn là đối soát mà là **thực thi lại**; cần cơ sở nghiệp vụ và cơ chế chống trùng rất chặt.

### 11.1. Khi nào có thể kết luận chưa thực hiện?

Có thể sau khi đối chiếu, hệ thống chứng minh một operation **chưa được khởi chạy**, chẳng hạn:

- Ý định vẫn ở trạng thái bền vững `RECEIVED`.
- Không có worker nào đã claim và không có side effect ngoài nào có thể được gọi trước khi trạng thái claim được commit.
- Có cơ chế lease/transaction bảo đảm worker cũ không còn quyền thực thi.
- Trạng thái nguồn đủ nhất quán để loại bỏ khả năng thao tác “đang tới” hoặc callback muộn.

Chỉ khi các điều kiện cần thiết được chứng minh và hợp đồng cho phép, hệ thống mới cân nhắc retry có kiểm soát. Một câu `SELECT status='received'` đơn lẻ thường không đủ để chứng minh chưa có side effect nếu code có cửa sổ ghi trạng thái sai thứ tự.

## 12. Mô hình DB và thuật toán đối soát minh họa

Bảng operation có thể lưu:

```sql
CREATE TABLE payment_operations (
  operation_id         TEXT PRIMARY KEY,
  tenant_id            TEXT NOT NULL,
  client_operation_id  TEXT NOT NULL,
  idempotency_key      TEXT NOT NULL,
  request_fingerprint  TEXT NOT NULL,
  order_id             TEXT NOT NULL,
  amount_minor         BIGINT NOT NULL,
  currency             TEXT NOT NULL,
  state                TEXT NOT NULL,
  provider_reference   TEXT NOT NULL,
  provider_payment_id  TEXT,
  version              BIGINT NOT NULL DEFAULT 1,
  last_checked_at      TIMESTAMPTZ,
  created_at           TIMESTAMPTZ NOT NULL,
  updated_at           TIMESTAMPTZ NOT NULL,
  UNIQUE (tenant_id, client_operation_id),
  UNIQUE (tenant_id, idempotency_key),
  UNIQUE (provider_reference)
);
```

Đây là SQL minh họa cho một phạm vi operation cố định. Trong hệ thống có nhiều client application hoặc nhiều loại operation, **unique key phải phản ánh đúng namespace** của hợp đồng; không áp bộ unique minh họa như tiêu chuẩn cho mọi nền tảng.

Một record có thể ở trạng thái:

```json
{
  "operationId": "op_7AD",
  "tenantId": "tenant_A",
  "clientOperationId": "op_client_482_1",
  "state": "UNKNOWN",
  "providerReference": "payref_op_client_482_1",
  "providerPaymentId": null,
  "version": 4,
  "lastCheckedAt": "2026-11-27T10:12:30Z"
}
```

Những trường như `tenantId`, provider reference hoặc metadata nội bộ **không nhất thiết được trả hết** trong public status response.

### 12.1. Mã giả xử lý UNKNOWN

```javascript
async function reconcilePayment(operationId) {
  const op = await operationStore.getForReconciliation(operationId);
  if (!op || isTerminal(op.state)) return;

  // Chỉ tra cứu bằng reference đã lưu từ ý định đầu tiên.
  const result = await provider.lookupByReference({
    reference: op.providerReference,
    merchantAccount: trustedMerchantAccount(op.tenantId)
  });

  if (result.kind === "confirmed_captured") {
    assertSameAmountCurrencyAndAccount(op, result);
    await operationStore.finalizeIfVersionMatches({
      id: op.operationId,
      expectedVersion: op.version,
      nextState: "SUCCEEDED",
      providerPaymentId: result.paymentId
    });
    return;
  }

  if (result.kind === "confirmed_final_failure") {
    await operationStore.finalizeIfVersionMatches({
      id: op.operationId,
      expectedVersion: op.version,
      nextState: "FAILED_FINAL",
      failureCode: result.code
    });
    return;
  }

  // Pending / lookup timeout / inconclusive: không tạo charge mới.
  await operationStore.markReconcilingIfVersionMatches({
    id: op.operationId,
    expectedVersion: op.version,
    checkedAt: nowUtc(),
    nextCheckAt: calculateBoundedBackoff(op)
  });
}
```

Mã này là **pseudocode**: `provider.lookupByReference`, `finalizeIfVersionMatches` và các hàm khác phải được hiện thực theo API/DB thực tế. Cần bổ sung xử lý provider error, webhook đến đồng thời, transaction/audit và quyền quản lý job. Nếu provider trả trạng thái mơ hồ hoặc dữ liệu không khớp amount/account, **không chốt tùy tiện**.

### 12.2. Chuyển trạng thái bằng compare-and-swap

Giả sử webhook đã chốt `SUCCEEDED` khi job đối soát còn đang chạy. Job không nên ghi đè kết quả bằng một bản đọc cũ. Một cập nhật có điều kiện theo version và state có thể giúp:

```sql
UPDATE payment_operations
SET state = 'SUCCEEDED',
    provider_payment_id = :payment_id,
    version = version + 1,
    updated_at = :now
WHERE operation_id = :operation_id
  AND version = :expected_version
  AND state IN ('PROCESSING', 'UNKNOWN', 'RECONCILING');
```

Nếu không cập nhật dòng nào, worker phải đọc lại trạng thái và quyết định theo dữ liệu mới, không cố ghi đè bằng update vô điều kiện.

Việc chuyển trạng thái này chỉ là **phần cập nhật cục bộ**; nếu cần phát sự kiện `PaymentCaptured`, nên dùng outbox trong cùng transaction để không phát event mà thiếu record trạng thái hoặc ngược lại.

## 13. Webhook và polling có thể chạy đua

Ví dụ:

```text
T0: Job query provider -> nhận "pending"
T1: Provider gửi webhook "captured"
T2: API lưu state=SUCCEEDED
T3: Job của T0 cố ghi lại state=RECONCILING
```

Nếu code ở T3 dùng update không có điều kiện, trạng thái đã thành công bị ghi lùi. Cần:

- Deduplicate webhook bằng event ID/provider reference.
- Kiểm tra state transition và version khi commit.
- Không để quan sát cũ ghi đè quyết định mới.
- Khi hai bằng chứng **mâu thuẫn thực chất**, lưu sự kiện và đưa vào đối soát; không chỉ chọn dữ liệu đến cuối.
- Tránh dùng timestamp từ client hoặc máy cục bộ thiếu bảo đảm làm nguồn duy nhất để xác định thứ tự giao dịch.

Một webhook `captured` hợp lệ không nhất thiết có nghĩa tất cả các bước nghiệp vụ khác hoàn tất: cập nhật order, gửi email hoặc cấp quyền sử dụng vẫn có thể đang chờ. Cần phân tách **kết quả thanh toán** và **tiến độ workflow tổng**.

## 14. Đối soát nhiều bước khi có thành công một phần

Giả sử workflow:

```text
1. Tạo order     → SUCCEEDED
2. Giữ tồn kho   → SUCCEEDED
3. Thu tiền      → UNKNOWN
4. Gửi email     → NOT_STARTED
```

Không thể gọi toàn bộ workflow là “thất bại” chỉ vì một bước timeout. Trạng thái tổng nên phản ánh **phần nào đã hoàn tất và phần nào còn chưa chắc chắn**.

| Bước | Trạng thái hiện tại | Hành động tiếp theo |
|---|---|---|
| Order | Đã tạo | Không tạo đơn mới khi retry |
| Inventory | Đã giữ | Theo dõi thời hạn reservation, tránh giữ hai lần |
| Payment | Unknown | Tra cứu provider/reference trước |
| Email | Chưa bắt đầu | Chờ kết quả thanh toán được xác minh |

Nếu cuối cùng thanh toán thất bại, hệ thống có thể cần **bù trừ** như hủy reservation hoặc chuyển đơn về trạng thái chờ thanh toán. Đây là mô hình saga/workflow có hành động bù, **không phải rollback nguyên tử xuyên nhiều dịch vụ**.

Nếu thanh toán đã thành công nhưng cập nhật order thất bại, không gọi thu tiền lần nữa; cần **hoàn tất bước cập nhật order** bằng message/event có thể phát lại an toàn hoặc đối soát.

### 14.1. Compensation không thể xóa lịch sử tác dụng

Hoàn tiền là một giao dịch mới, không làm việc thu tiền ban đầu “chưa từng xảy ra”. Gửi email đính chính không xóa email đã gửi. Do đó hệ thống nên lưu **lịch sử sự kiện và trạng thái chuyển tiếp**, tránh sửa record thành “failed” rồi xóa dấu vết các side effect đã xảy ra.

Với nghiệp vụ tài chính, cần cân nhắc sổ cái, tham chiếu giao dịch, phân quyền phê duyệt hoàn tiền và audit.

## 15. Xử lý trạng thái quá lâu và kiểm tra thủ công

Không phải mọi sự cố đều có thể giải quyết tự động. Có thể thiếu API tra cứu provider, provider trả trạng thái mâu thuẫn hoặc đã hết thời hạn truy vấn lịch sử.

Khi quá trình đối soát không thể kết luận trong ngân sách cho phép:

1. Giữ trạng thái `MANUAL_REVIEW` hoặc `UNRESOLVED`, không tự đổi thành `FAILED_FINAL`.
2. Ghi lý do, thời điểm, số lần thử, reference, bằng chứng đã thu thập và các bước đã chạy — **không lưu credentials hay dữ liệu bí mật không cần thiết**.
3. Thông báo kênh vận hành hoặc bảng công việc có quyền phù hợp.
4. Cho phép người có thẩm quyền xem kết quả từ provider/ledger và xác nhận trạng thái với bằng chứng.
5. Ghi audit người thực hiện, thời điểm, quyết định và nguồn bằng chứng.
6. Chỉ tạo bù trừ/hoàn tiền hoặc thực thi lại theo một workflow được phê duyệt và có idempotency riêng.

**Hết timeout, hết polling budget hoặc hết TTL không phải bằng chứng thất bại.** Mục tiêu là giữ hệ thống ở trạng thái đúng và có thể điều tra, thay vì hiển thị một kết luận chắc chắn nhưng sai.

### 15.1. Thời hạn lưu operation khác thời hạn giữ idempotency key

Một idempotency record có thể được lưu 24 giờ theo chính sách minh họa, trong khi payment/ledger cần tra cứu lâu hơn. Nếu operation chưa được chốt, việc xóa mọi tham chiếu khi TTL hết có thể khiến đối soát không thể thực hiện.

Nên phân biệt:

- **Deduplication retention:** khoảng thời gian khóa được dùng để nhận diện retry.
- **Operation status retention:** thời gian client được tra cứu tiến độ/kết quả.
- **Business record retention:** thời gian lưu giao dịch và audit theo yêu cầu nghiệp vụ/pháp lý.
- **Unresolved retention:** chính sách giữ bằng chứng cho operation chưa rõ, có thể cần dài hơn TTL bình thường.

Các mốc cụ thể phải được công bố và phù hợp với nghĩa vụ bảo mật/quyền riêng tư. **Không tự đặt thời hạn lưu dữ liệu nhạy cảm dài vô hạn chỉ để dễ debug.**

## 16. Khi nào nên cho client gửi lại POST?

Nếu API hỗ trợ idempotency và client không biết kết quả, có thể gửi lại **cùng key, cùng nội dung nghiệp vụ** để server:

- Phát lại kết quả đã chốt.
- Trả trạng thái đang xử lý hoặc `409` theo hợp đồng.
- Trả endpoint/job ID để client theo dõi.
- Từ chối mismatch nếu payload không còn là cùng ý định.

Nhưng chỉ an toàn nếu server thực sự có **atomic claim**, fingerprint, trạng thái bền vững và bảo vệ side effect ở những nơi cần thiết. Việc client tự thêm `Idempotency-Key` vào một API chưa hỗ trợ không tạo được lũy đẳng.

Với thao tác thanh toán, thường nên ưu tiên **GET trạng thái hoặc đối soát provider** nếu outcome vẫn không chắc và API chưa đảm bảo deduplication trên toàn tuyến.

| Tình huống | Có nên gửi lại POST? |
|---|---|
| Request đầu chắc chắn chưa được tiếp nhận, theo bảo đảm tin cậy | Có thể theo chính sách |
| Operation đang processing | Thường không cần tạo mới; dùng status endpoint hoặc cùng key theo hợp đồng |
| Operation đã succeeded | Không tạo mới; sử dụng kết quả đã chốt |
| Operation failed_final, người dùng muốn thử thanh toán mới | Là **ý định mới**, sau khi workflow cho phép |
| Operation unknown, provider không có idempotency/tra cứu đáng tin | **Không tự gửi lại** |
| Operation unknown, provider hỗ trợ deduplication theo cùng reference/key và TTL còn hiệu lực | Có thể theo hợp đồng provider/API, nhưng vẫn cần kiểm soát trạng thái |
| Idempotency TTL hết, kết quả vẫn không rõ | Đối soát/kiểm tra thủ công trước; không coi là request mới vô hại |

Không dùng quy tắc “timeout hơn 10 giây nghĩa là chưa xử lý” nếu không có bằng chứng giao dịch và bảo đảm hệ thống đi kèm.

## 17. HTTP status và lỗi khi đối soát

| HTTP response | Ý nghĩa trao đổi HTTP | Điều client nên hiểu |
|---|---|---|
| `202 Accepted` khi tạo operation | Đã chấp nhận để xử lý | Chưa có kết quả cuối, theo dõi status |
| `201 Created` khi tạo xong tài nguyên | Đã tạo theo contract | Có thể dùng resource ID; nếu response mất vẫn cần lookup |
| `200 OK` của GET status | Đọc trạng thái thành công | Xem `status` nghiệp vụ trong body |
| `404 Not Found` của GET status | Không tìm thấy/không công bố tài nguyên tại endpoint | Không mặc định chứng minh nghiệp vụ chưa xảy ra |
| `409 Conflict` của POST trùng đang chạy | Xung đột với trạng thái thực thi hiện tại theo API | Giữ cùng key; chờ/poll thay vì tạo key mới |
| `422 Unprocessable Content` do key mismatch | Khóa gắn với payload khác | Không retry bằng payload mới trong cùng intent |
| `429 Too Many Requests` | Quá tần suất/quota | Giảm polling, tuân thủ backoff/Retry-After |
| `500`, `502`, `503`, `504` | Lỗi server/gateway hoặc không sẵn sàng | Chưa xác định nghiệp vụ đã commit hay chưa |
| `401 Unauthorized`, `403 Forbidden` | Vấn đề xác thực/phân quyền | Không tiết lộ trạng thái/đối soát ngoài quyền |

Một số API chọn `200` với `status: "unknown"` trên GET; số khác dùng một response khác có chủ đích. Điều quan trọng là **hợp đồng nhất quán**, không ép client đoán trạng thái nghiệp vụ chỉ từ HTTP status.

### 17.1. Ví dụ thông báo khi chưa thể xác minh

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "status": "unknown",
  "message": "Chưa thể xác minh kết quả. Không khởi tạo giao dịch mới.",
  "nextAction": "poll_status",
  "retryAfterSeconds": 10
}
```

Đây là mô hình response do API tự định nghĩa. Nếu việc tra cứu thất bại vì service trạng thái tạm ngưng, server có thể trả `503` kèm Problem Details; **lỗi của truy vấn trạng thái** không làm thay đổi kết quả đã xảy ra tại provider.

## 18. Bảo mật trong quá trình đối soát

Một endpoint tra cứu trạng thái có thể tiết lộ sự tồn tại của thanh toán, số tiền, danh tính người trả hoặc tài nguyên khác tenant. Cần:

- Xác thực caller và kiểm tra quyền theo tenant, order và operation.
- Không dùng `clientOperationId` hoặc `Idempotency-Key` như **bearer token** cho phép xem dữ liệu.
- Đánh giá khả năng đoán ID, rate limit và chống enumeration.
- Không trả provider credentials, full transaction payload hoặc thông tin bí mật trong JSON lỗi.
- Che thông tin tài chính/cá nhân theo quyền; một status chung có thể đủ cho một số vai trò.
- Không ghi token, payment details nhạy cảm hay response provider thô vào log/tracing.
- Dùng TLS được xác minh giữa client, API, provider và các dịch vụ nội bộ phù hợp.
- Bảo vệ webhook bằng chữ ký và policy truy cập.
- Với operation riêng tư, cân nhắc `Cache-Control: no-store`, tránh shared cache trả dữ liệu người khác.

Có thể dùng một `requestId` cho từng lượt truy vấn, một `operationId` cho toàn bộ ý định và một `providerReference` trong log nội bộ được bảo vệ. Mỗi loại phục vụ mục đích khác nhau; không cần công bố tất cả cho caller.

## 19. Độ tin cậy và chi phí vận hành của reconciliation

Đối soát không được trở thành nguyên nhân gây sự cố mới. Nếu 100.000 giao dịch `UNKNOWN` cùng xuất hiện sau khi provider gián đoạn, worker phải có giới hạn tải:

- Backoff với jitter và hỗ trợ `Retry-After`/quota provider.
- Hạn mức số operation đang đối soát đồng thời.
- Tách ưu tiên giữa giao dịch mới và giao dịch cần tra cứu.
- Checkpoint và queue bền vững để phục hồi sau crash.
- Retry budget theo operation và theo provider.
- Cảnh báo backlog/tuổi của operation chưa chốt.
- Circuit breaker khi provider liên tục không đáp ứng, nhưng không làm mất reference chưa xử lý.

Một trạng thái `MANUAL_REVIEW` có thể được chuyển đến hàng đợi vận hành, còn `PROCESSING`/`RECONCILING` vẫn có thể được cập nhật bằng webhook. Quy trình phải tránh “đóng” một record theo kết luận không chắc chỉ để giảm số lượng unresolved trên dashboard.

### 19.1. Các chỉ số cần theo dõi

| Chỉ số | Mục đích |
|---|---|
| Số operation đang `UNKNOWN/RECONCILING` | Phát hiện tắc nghẽn hoặc lỗi kết nối |
| Tuổi lớn nhất và các phân vị thời gian unresolved | Đo tác động người dùng và vận hành |
| Tỷ lệ unknown chuyển thành succeeded/failed_final | Đánh giá hiệu quả đối soát |
| Số callback đến muộn, trùng, sai thứ tự | Kiểm soát race và chất lượng provider |
| Số provider lookup, retry, 429/503 | Tránh khuếch đại tải |
| Số payment/business reference trùng | Phát hiện nguy cơ side effect trùng |
| Số operation cần manual review và thời gian giải quyết | Đánh giá khả năng phục hồi thủ công |
| Số trường hợp ledger và trạng thái nội bộ không khớp | Phát hiện lệch sổ |
| Số operation tạo ra nhiều provider transaction | Cảnh báo lỗi nghiêm trọng cần điều tra |

Log có cấu trúc nên chứa correlation IDs, state transition và mã kết quả, **không ghi nguyên token hay số liệu bí mật không cần thiết**.

## 20. Kiểm thử timeout và đối soát từ nhiều góc nhìn

Chỉ thử “client nhận `504`” không đủ. Phải xác minh trạng thái nội bộ và hệ thống ngoài **sau từng điểm ngắt**.

| Ca kiểm thử | Cách gây tình huống | Bất biến cần kiểm chứng |
|---|---|---|
| Mất kết nối trước khi server nhận request | Chặn kết nối ở edge | Không suy ra đã tiếp nhận; tra cứu theo contract |
| Timeout sau khi operation record commit | Làm mất response `202` | Client vẫn lookup bằng `clientOperationId` |
| Timeout sau khi business DB commit | Ngắt response `201` | Lookup tìm đúng order/payment; không tạo trùng |
| Provider thành công, response mất | Giả lập provider charge rồi timeout | Operation UNKNOWN → đối soát SUCCEEDED, không charge lại |
| Provider từ chối cuối | Trả declined có thẩm quyền | Chốt FAILED_FINAL, không treo mãi |
| Provider trả pending lâu | Mô phỏng giao dịch bất đồng bộ | Không kết luận failed chỉ vì đợi lâu |
| Provider trả 404 tạm | Có delay indexing | Không gửi giao dịch mới dựa riêng vào 404 |
| Provider không có lookup | Outcome unknown | Manual review, không auto-recharge |
| Crash trước side effect | Dừng worker sau durable claim | Phục hồi an toàn theo trạng thái |
| Crash sau side effect trước ghi DB | Dừng worker đúng cửa sổ | Dùng provider reference/idempotency để phục hồi |
| Webhook đến trước polling | Callback chốt trạng thái | Poll không ghi đè kết quả cuối |
| Webhook trùng | Gửi event ID giống nhau nhiều lần | Không phát side effect/event nghiệp vụ trùng |
| Webhook sai thứ tự | `succeeded` rồi `processing` | Không hạ trạng thái đã chốt |
| Webhook giả | Chữ ký/merchant sai | Bị từ chối, không thay trạng thái |
| Hai worker cùng đối soát | Gây race trên cùng operation | Update có version/claim; không ghi đè |
| Replica chậm | Read-after-write chưa thấy record | Client không xem 404 là kết luận thất bại |
| TTL idempotency hết | Operation chưa rõ | Không xóa bằng chứng hoặc tự thực hiện lại |
| Timeout polling client | Không nhận GET status response | Retry GET có hạn mức; không tạo POST mới |
| Status 200 nhưng failed_final | GET trả trạng thái cuối thất bại | Client không đánh dấu thanh toán thành công |
| Partial workflow | Đơn và tồn kho xong, payment unknown | Không tạo lại đơn/giữ tồn kho |
| Compensation | Payment failed, cần hủy reservation | Hành động bù được ghi audit và không lặp trái phép |
| Quyền bị thu hồi | Caller retry GET status sau revoke | Không lộ dữ liệu đã bảo vệ |
| Lệch provider amount | Provider trả amount/currency khác | Không chốt thành công tự động |
| Quá tải provider | Lookup trả 429/503 | Backoff, circuit breaker và quota đúng |
| Nhiều thao tác cùng order | Hai operation khác nhau tranh trạng thái | Business constraint và concurrency control đúng |

### 20.1. Kiểm tra hậu quả thực tế

Sau test, cần đối soát:

1. Có bao nhiêu business object được tạo?
2. Provider có bao nhiêu giao dịch thực tế cho cùng ý định?
3. Ledger nội bộ và provider khớp amount, currency, reference không?
4. Có reservation hoặc email/event nào bị lặp?
5. Mọi operation UNKNOWN có đường phục hồi hoặc manual review không?
6. Có callback nào ghi lùi trạng thái cuối không?
7. Client có nhận được chỉ dẫn không khởi tạo thao tác mới khi chưa rõ kết quả không?

Một hệ thống chỉ trả response “đẹp” nhưng tồn tại hai khoản thu tiền vẫn **không đạt yêu cầu độ tin cậy**.

## 21. Những nhầm lẫn cần tránh

**“Timeout nghĩa là request thất bại.”** Sai: chỉ biết chưa nhận response đủ điều kiện. Server có thể đã commit.

**“Nhận 504 từ gateway tức provider chưa xử lý.”** Sai: gateway có thể timeout sau khi upstream đã thực hiện side effect.

**“Không tìm thấy payment trong DB nội bộ nghĩa là chưa thu tiền.”** Sai nếu provider có thể đã xử lý mà nội bộ chưa ghi kết quả.

**“404 từ status endpoint luôn chứng minh giao dịch chưa từng tồn tại.”** Sai khi có eventual consistency, khác quyền hoặc chưa có bảo đảm đăng ký bền vững.

**“Cứ retry POST với key mới để vượt qua UNKNOWN.”** Có nguy cơ tạo thêm giao dịch.

**“Idempotency key tự đảm bảo exactly-once ở mọi hệ thống.”** Phải xét downstream, TTL, unique business reference và crash recovery.

**“Đã chờ đủ lâu thì UNKNOWN trở thành FAILED_FINAL.”** Thời gian trôi qua không phải bằng chứng nghiệp vụ.

**“Webhook thành công thì tất cả workflow đã thành công.”** Các bước order, inventory, notification vẫn có thể chưa hoàn tất.

**“Webhook tới sau là trạng thái mới hơn.”** Có thể là event giao lại hoặc sai thứ tự; cần state transition/version.

**“Manual review tức operation thất bại.”** Đây là trạng thái chưa thể kết luận, không phải lỗi cuối.

**“Chỉ lưu requestId để đối soát.”** RequestId thay đổi qua retry và không đủ liên kết tới một ý định nghiệp vụ.

**“GET status trả 200 là thanh toán thành công.”** 200 chỉ xác nhận truy vấn HTTP; phải đọc business status trong body.

## 22. Bài tập tình huống: một lần thanh toán không có phản hồi

Ứng dụng A tạo payment cho đơn `ord_700` với số tiền 900.000 VND. Client đặt `clientOperationId=op_order700_pay1` và idempotency key K trước khi gửi. Sau 5 giây, client nhận timeout. Payment provider có API tra cứu giao dịch theo merchant reference, nhưng có thể mất vài giây để cập nhật chỉ mục tìm kiếm.

Dữ liệu quan sát:

```text
T0: API ghi operation=PROCESSING, outbox commit
T1: Worker gửi provider reference R
T2: Client timeout
T3: Provider lookup R trả NOT_FOUND (chưa chắc là kết luận cuối)
T4: Provider webhook báo CAPTURED
T5: Job reconcile cũ chuẩn bị ghi UNKNOWN
```

**Câu hỏi:**

1. Tại T2 client có nên tạo payment mới không?
2. Tại T3 có thể chốt FAILED_FINAL chỉ vì NOT_FOUND không?
3. Tại T4 backend cần kiểm tra gì trước khi ghi SUCCEEDED?
4. Tại T5 cần làm gì để không ghi lùi từ SUCCEEDED về UNKNOWN?
5. Nếu T4 không bao giờ đến và provider vẫn không tra cứu được, trạng thái/đường xử lý nên là gì?

**Hướng giải:**

1. Không. Dùng `clientOperationId`/K để tra cứu; giữ nguyên ý định.
2. Không, trừ khi hợp đồng provider chứng minh NOT_FOUND là phủ định cuối cho reference đó; ở đây đã biết chỉ mục có độ trễ.
3. Xác minh webhook/chữ ký, merchant account, reference, amount, currency, uniqueness event và quyền chuyển trạng thái.
4. Dùng version/compare-and-swap và policy state transition, đọc lại khi có conflict; không overwrite vô điều kiện.
5. Giữ UNKNOWN/RECONCILING với backoff theo hạn mức, rồi MANUAL_REVIEW nếu không đủ bằng chứng, không tự thực hiện lại khoản thu.

Bài tập làm rõ **đối soát là thu thập bằng chứng để quyết định trạng thái**, không chỉ là gửi lại request đến khi gặp HTTP 2xx.

## 23. Checklist thiết kế đối soát sau timeout

- [ ] Timeout và 5xx được phân biệt với kết quả nghiệp vụ thất bại đã xác minh.
- [ ] Client có định danh ý định ổn định **trước lần gửi đầu**, không chỉ requestId nhận sau.
- [ ] Scope định danh/idempotency ràng buộc tenant, client và operation từ danh tính tin cậy.
- [ ] Operation/ý định được ghi bền vững trước side effect theo mô hình phù hợp.
- [ ] Business reference/ID được truyền ổn định tới provider và có thể tra cứu.
- [ ] Có trạng thái UNKNOWN/RECONCILING tách khỏi FAILED_FINAL.
- [ ] Có định nghĩa rõ thế nào là SUCCEEDED/FAILED_FINAL theo nguồn sự thật nghiệp vụ.
- [ ] Status endpoint cho phép tra cứu sau khi response khởi tạo bị mất.
- [ ] 202/200 của HTTP được phân biệt với kết quả nghiệp vụ trong body.
- [ ] 404 từ API/replica/provider không bị coi là phủ định tuyệt đối nếu contract không bảo đảm.
- [ ] Polling có backoff, jitter, deadline và quota; dừng polling không đồng nghĩa hủy job.
- [ ] Webhook được xác thực, deduplicate và kiểm soát thứ tự/state transition.
- [ ] Worker đối soát dùng claim/version để không ghi đè trạng thái cuối.
- [ ] Provider timeout không tự động dẫn tới charge lại; nếu thực thi lại phải dựa trên bảo đảm idempotency/đối soát.
- [ ] Có outbox/transaction cho thay đổi cục bộ và cơ chế phục hồi sau crash.
- [ ] Workflow nhiều bước có thể hiển thị partial progress và compensation có audit.
- [ ] Có đường MANUAL_REVIEW với bằng chứng và quyền quyết định rõ ràng.
- [ ] TTL idempotency và thời hạn giữ operation/business/audit được phân biệt.
- [ ] Cache, log, trạng thái và webhook không làm lộ dữ liệu khác tenant.
- [ ] Có kiểm thử điểm ngắt trước/sau commit, callback trùng/chậm và lỗi đọc replica.
- [ ] Monitoring đo tuổi của UNKNOWN, backlog, lệch ledger, tần suất manual review và side effect trùng.
- [ ] Tài liệu API và SDK mô tả hành vi sau timeout và trạng thái chưa xác định, không để client tự suy đoán.

**Kết luận:** Với API có tác dụng phụ, **không nhận được response không phải bằng chứng thao tác chưa xảy ra**. Một tích hợp đáng tin phải định danh ý định trước khi gửi, lưu dấu vết bền vững, đối chiếu kết quả với nguồn sự thật, xử lý callback và polling không ghi lùi trạng thái, và có phương án kiểm tra thủ công khi chưa đủ bằng chứng. Đối soát đúng giúp hệ thống duy trì nhất quán mà không biến một timeout thành hai giao dịch.

### Tài liệu tham khảo

- **RFC 9110 — HTTP Semantics**, HTTP status, đặc biệt `202 Accepted`, `409 Conflict`, `503 Service Unavailable` và `504 Gateway Timeout`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**, phản hồi lỗi có cấu trúc: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 6585 — Additional HTTP Status Codes**, `429 Too Many Requests`: https://www.rfc-editor.org/rfc/rfc6585
- **RFC 9111 — HTTP Caching**, bảo vệ representation và hiểu tính mới khi tra cứu trạng thái: https://www.rfc-editor.org/rfc/rfc9111
- **OWASP API Security Top 10 (2023)**, phân quyền đối tượng và giới hạn tài nguyên: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **PostgreSQL — INSERT / ON CONFLICT**, unique constraint và atomic conflict handling cho lưu ý định: https://www.postgresql.org/docs/current/sql-insert.html
