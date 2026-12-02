# Phân biệt thông báo sự kiện với yêu cầu thực hiện lệnh

> **Chương:** Các kiểu API và mô hình tương tác  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Trong tích hợp giữa các hệ thống, hai thông điệp có thể cùng được gửi qua HTTP, hàng đợi hoặc một nền tảng message broker nhưng mang ý nghĩa hoàn toàn khác nhau: **“Đơn hàng đã được đóng gói”** và **“Hãy tạo vận đơn cho đơn hàng này”**. Thông điệp thứ nhất công bố một sự kiện đã xảy ra; thông điệp thứ hai yêu cầu một bên thực hiện hành động mới. Nhầm lẫn hai ý nghĩa có thể dẫn tới trách nhiệm không rõ, gửi lại thao tác gây trùng, xác nhận thành công quá sớm hoặc thiết kế lỗi không có đường phục hồi.

API trong học phần này được xem là **hợp đồng giao tiếp giữa các hệ thống**. Vì vậy, ngoài mô hình request–response, dữ liệu và HTTP, người thiết kế phải diễn đạt được mục đích của thông điệp, quyền ra lệnh, nguồn phát sự kiện, thời điểm kết quả có hiệu lực, xử lý lỗi, độ tin cậy và khả năng tương thích.

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **command** (yêu cầu thực hiện hành động) và **event notification** (thông báo sự kiện đã xảy ra).
2. Nhận diện thông điệp bằng **ngữ nghĩa và trách nhiệm**, thay vì dựa vào giao thức, tên topic, HTTP method hoặc định dạng JSON.
3. Thiết kế luồng phối hợp command → kết quả → event, kể cả trường hợp xử lý bất đồng bộ.
4. Nêu những cam kết cần có cho xác thực, idempotency, nhận/trả kết quả, lỗi, retry, thứ tự và phát lại sự kiện.
5. Chọn mô hình tương tác và viết tiêu chí chấp nhận bám sát ca sử dụng tích hợp.

## 1. Câu hỏi đầu tiên: “Đã xảy ra” hay “Hãy thực hiện”?

Giả sử hệ thống kho xác nhận một đơn hàng đã đóng gói và hệ thống quản lý đơn hàng cần hãng vận chuyển cấp mã vận đơn. Có ba thông điệp khác nhau:

| Thông điệp | Loại | Ý nghĩa |
| --- | --- | --- |
| `OrderPacked` – “Đơn đã đóng gói” | **Event** | Hệ thống kho công bố một sự thật đã được ghi nhận trong phạm vi trách nhiệm của nó. |
| `CreateShipment` – “Tạo vận đơn” | **Command** | Dịch vụ điều phối giao nhận yêu cầu hệ thống có thẩm quyền tạo một vận đơn; kết quả chưa được đảm bảo tại thời điểm gửi. |
| `ShipmentCreated` – “Vận đơn đã được tạo” | **Event** | Hệ thống vận chuyển công bố kết quả nghiệp vụ đã xảy ra sau khi xử lý thành công. |

Sự khác nhau cơ bản nằm ở **ý định và hợp đồng**:

- **Command** diễn đạt *một điều mà bên gửi muốn bên nhận làm*. Nó có bên chịu trách nhiệm xử lý được xác định, điều kiện cho phép và kết quả thành công/thất bại cần được hiểu rõ.
- **Event** diễn đạt *một điều mà bên phát biết đã xảy ra*. Bên phát không cần biết hoặc điều khiển tất cả bên quan tâm tới thông tin đó; mỗi consumer quyết định phản ứng phù hợp trong phạm vi nghiệp vụ của mình.

Một event có thể **kích hoạt** command: khi `OrderPacked` xảy ra, dịch vụ điều phối quyết định gửi `CreateShipment`. Điều đó không biến `OrderPacked` thành command. Ngược lại, kết quả một command có thể sinh ra một hoặc nhiều event. Đó là cách phối hợp thường gặp giữa các hệ thống.

### 1.1. Phân biệt với truy vấn

Còn một loại tương tác quan trọng là **query**: yêu cầu đọc thông tin mà không chủ định tạo ra thay đổi nghiệp vụ.

| Câu nói | Loại | Kết quả mong muốn |
| --- | --- | --- |
| “Vận đơn của đơn 1001 hiện ở đâu?” | Query | Trả dữ liệu có độ mới và quyền truy cập theo hợp đồng. |
| “Hãy tạo vận đơn cho đơn 1001.” | Command | Hệ thống có thẩm quyền chấp nhận hoặc từ chối việc tạo. |
| “Vận đơn 1001 đã được tạo lúc 09:30.” | Event | Các hệ thống khác được thông báo về thay đổi đã hoàn tất. |

Một lần `GET` có thể phục vụ query; một lần `POST` có thể phục vụ command **hoặc** nhận event qua webhook. Chính **ngữ nghĩa** mới quyết định loại tương tác, không phải chỉ nhìn vào HTTP method.

## 2. Đối chiếu command và event trên hợp đồng giao tiếp

| Tiêu chí | Command – yêu cầu thực hiện lệnh | Event – thông báo sự kiện |
| --- | --- | --- |
| **Thông điệp nói về điều gì?** | Điều **cần được thực hiện**. | Điều **đã xảy ra/đã được ghi nhận**. |
| **Người gửi** | Bên có nhu cầu và quyền yêu cầu thao tác. | Bên có thẩm quyền công bố sự kiện trong phạm vi dữ liệu/nghiệp vụ của mình. |
| **Bên nhận** | Thường có một bên xử lý logic chịu trách nhiệm rõ; hạ tầng có thể có nhiều bản sao worker. | Có thể không có, có một hoặc nhiều consumer độc lập. |
| **Tên dễ hiểu** | Động từ mệnh lệnh: `ReserveStock`, `CreateShipment`, `CancelBooking`. | Sự kiện ở thì đã xảy ra: `StockReserved`, `ShipmentCreated`, `BookingCancelled`. |
| **Kết quả** | Có thể được chấp nhận, hoàn tất, từ chối hoặc thất bại; bên yêu cầu thường cần biết kết quả. | Không phải yêu cầu hành động của subscriber; mỗi subscriber tự có kết quả xử lý riêng. |
| **Thời điểm hiệu lực** | Sau khi bên nhận xử lý và xác nhận theo hợp đồng, có thể bất đồng bộ. | Sự kiện mô tả sự thật đã được nguồn ghi nhận trước khi công bố. |
| **Quyền hạn** | Cần kiểm tra bên yêu cầu có quyền ra lệnh đối với tài nguyên đó. | Cần xác minh nguồn phát, phạm vi sự kiện và quyền subscriber được nhận dữ liệu. |
| **Gửi trùng** | Có thể tạo tác dụng phụ trùng; cần idempotency hoặc cách nhận biết cùng ý định. | Có thể làm consumer áp dụng phản ứng trùng; cần deduplication và handler an toàn. |
| **Lỗi** | Lỗi nghiệp vụ cần trả hoặc công bố kết quả phù hợp cho requester. | Lỗi xử lý của một subscriber không làm thay đổi sự thật đã phát tại nguồn. |
| **Phát lại** | Phát lại command có thể yêu cầu thực hiện lại thao tác; phải kiểm tra tính an toàn. | Phát lại event giúp xây lại bản sao hoặc phục hồi consumer, nếu handler chịu được trùng/sai thứ tự. |
| **Phát triển hợp đồng** | Giữ ổn định đầu vào, điều kiện, kết quả và lỗi của thao tác. | Giữ ổn định ngữ nghĩa sự kiện, cấu trúc payload, phiên bản và khả năng consumer hiểu sự kiện cũ/mới. |

**Lưu ý về fan-out:** Có thể truyền một command tới hàng đợi với nhiều worker cùng cạnh tranh xử lý, nhưng **trách nhiệm logic** vẫn là một thao tác được giao cho một hệ thống. Event lại thường cho phép nhiều hệ thống phản ứng **độc lập** với cùng sự thật. Vì vậy, số lượng instance nhận message không đủ để phân biệt command và event.

### 2.1. Câu hỏi xác định loại thông điệp

Khi nhìn vào một message, hãy hỏi:

1. **Ai chịu trách nhiệm quyết định nghiệp vụ?** Bên gửi yêu cầu một hệ thống khác thực hiện, hay bên phát công bố điều chính nó đã xác nhận?
2. **Thông điệp có thể bị từ chối theo quy tắc nghiệp vụ không?** Nếu “hết hàng, không được giữ”, đó là dấu hiệu của command.
3. **Bên gửi cần biết một kết quả cụ thể để tiếp tục không?** Nếu có, cần thiết kế hợp đồng phản hồi/trạng thái của command.
4. **Có nhiều subscriber độc lập cùng quan tâm một sự thật không?** Đây là mô hình tự nhiên cho event.
5. **Nếu một consumer không hoạt động, sự kiện nguồn có còn đúng không?** Sự thật nghiệp vụ đã xảy ra không được coi là chưa xảy ra chỉ vì consumer chậm.

## 3. Một hành trình tích hợp kết hợp cả hai

Trong ví dụ sau, hệ thống kho là nguồn có thẩm quyền về việc đóng gói; dịch vụ điều phối giao nhận quyết định bắt đầu gửi hàng; hệ thống vận chuyển là bên có thẩm quyền tạo vận đơn. Giả sử luồng nhận/gửi qua HTTP và sự kiện đều được hai bên hỗ trợ.

```mermaid
sequenceDiagram
    autonumber
    participant W as Hệ thống kho
    participant B as Broker / webhook
    participant F as Điều phối giao nhận
    participant S as API vận chuyển
    participant O as Hệ thống đơn hàng
    W->>W: Ghi nhận đơn order-1001 đã PACKED
    W-->>B: Event OrderPacked (v5)
    B-->>F: Chuyển event OrderPacked
    F->>F: Kiểm tra đơn đủ điều kiện giao
    F->>S: Command CreateShipment (idempotency key)
    S-->>F: 202 Accepted + operationId
    Note over F,S: 202 chỉ xác nhận tiếp nhận, chưa tạo xong
    S->>S: Xử lý, tạo vận đơn ship-501
    S-->>B: Event ShipmentCreated
    B-->>F: Chuyển event ShipmentCreated
    B-->>O: Chuyển event ShipmentCreated
    F->>F: Đánh dấu luồng giao đã hoàn tất
    O->>O: Gắn mã vận đơn vào bản sao đơn hàng
```

Diễn giải theo **ranh giới trách nhiệm**:

1. **Kho phát `OrderPacked`** sau khi ghi nhận sự kiện đúng quy tắc của kho. Đây là sự thật đã xảy ra, không phải “yêu cầu ai đó đóng gói”.
2. **Điều phối nhận sự kiện** và tự quyết định có cần tạo vận đơn không. Nó có thể kiểm tra địa chỉ, quyền hoặc trạng thái đơn trước khi yêu cầu.
3. **Điều phối gửi `CreateShipment`**. Đây là command nhắm tới hệ thống vận chuyển. Hệ thống vận chuyển có quyền từ chối nếu dữ liệu không hợp lệ hoặc không được phép.
4. **Hệ thống vận chuyển chấp nhận xử lý** nhưng `202 Accepted` chưa chứng minh vận đơn đã được tạo.
5. **Khi vận đơn thực sự được tạo, nguồn phát `ShipmentCreated`**. Nhiều consumer có thể cập nhật bản sao, thông báo hoặc kích hoạt các bước tiếp theo.

Luồng này có thể dùng hàng đợi để gửi command thay vì HTTP. **Đổi transport không làm thay đổi bản chất của command**. Tương tự, một webhook là HTTP POST nhưng payload thông báo `ShipmentCreated` vẫn là event.

### 3.1. Hành trình thất bại cần được thể hiện

Giả sử địa chỉ nhận hàng không hợp lệ. Hệ thống vận chuyển có thể từ chối command ngay nếu xác thực đồng bộ, hoặc chấp nhận xử lý rồi phát kết quả thất bại ở giai đoạn sau. Hai khả năng phải được thiết kế rõ:

- **Từ chối khi nhận command:** trả mã HTTP lỗi và cấu trúc lỗi có thể hành động, hoặc gửi thông báo từ chối command theo giao thức hàng đợi.
- **Chấp nhận rồi thất bại khi xử lý:** cập nhật `operationId` sang `FAILED`, có mã lý do; nếu dùng sự kiện kết quả, có thể phát `ShipmentCreationFailed` theo quy ước đã công bố.

Tên `ShipmentCreationFailed` ở đây mô tả **sự thật rằng một lần xử lý yêu cầu đã thất bại**. Nó không đồng nghĩa vận đơn bị “xóa” hoặc đơn hàng đã bị hủy. Consumer cần hiểu rõ đối tượng và lần xử lý nào được đề cập.

## 4. Thiết kế payload: thông điệp giống JSON nhưng khác ý nghĩa

Một **command envelope** nên đủ thông tin để bên nhận biết **ai yêu cầu gì, đối tượng nào, ý định duy nhất nào, cần xử lý trong phạm vi nào**.

Ví dụ command bất đồng bộ dưới dạng JSON:

```json
{
  "messageId": "msg-cmd-208",
  "messageType": "CreateShipment",
  "schemaVersion": "1.0",
  "commandId": "cmd-create-ship-order-1001",
  "correlationId": "flow-order-1001",
  "requestedAt": "2026-11-27T08:00:00Z",
  "requestedBy": "fulfillment-service",
  "targetService": "shipping-service",
  "payload": {
    "shipmentRequestId": "shipreq-order-1001",
    "orderId": "order-1001",
    "packageWeightGrams": 850
  }
}
```

Ví dụ **event** chỉ nên được phát sau khi nguồn đã xác nhận việc tạo vận đơn:

```json
{
  "eventId": "evt-shipment-501-created",
  "eventType": "ShipmentCreated",
  "schemaVersion": "1.0",
  "source": "shipping-service",
  "subject": "shipments/ship-501",
  "subjectVersion": 1,
  "correlationId": "flow-order-1001",
  "causationId": "cmd-create-ship-order-1001",
  "occurredAt": "2026-11-27T08:00:09Z",
  "data": {
    "shipmentId": "ship-501",
    "shipmentRequestId": "shipreq-order-1001",
    "orderId": "order-1001",
    "status": "CREATED"
  }
}
```

Các trường và định dạng ở đây **chỉ là hợp đồng minh họa**, không phải schema bắt buộc cho tất cả message broker hoặc nhà cung cấp. Quan trọng là ngữ nghĩa rõ:

| Trường | Dùng để làm gì? | Lưu ý |
| --- | --- | --- |
| `messageId` | Nhận diện một message ở lớp truyền tải. | Retry có thể tạo message mới cùng ý định nghiệp vụ; đừng dùng làm khóa nghiệp vụ duy nhất nếu hợp đồng không quy định. |
| `commandId` hoặc `shipmentRequestId` | Liên kết những lần gửi lại của **cùng một ý định**. | Quy tắc idempotency cần định nghĩa phạm vi, thời hạn và trường hợp cùng khóa nhưng payload khác. |
| `eventId` | Nhận diện một sự kiện đã được công bố; hỗ trợ dedup/replay. | Một sự kiện có thể được giao nhiều lần. |
| `eventType` / `messageType` | Cho biết ý nghĩa nghiệp vụ và schema cần hiểu. | Tên không thay cho hợp đồng về điều kiện phát hoặc nhận. |
| `source` | Hệ thống có thẩm quyền công bố event. | Bên nhận phải xác thực nguồn bằng cơ chế truyền tải phù hợp, không chỉ tin chuỗi trong JSON. |
| `subject` và `subjectVersion` | Xác định tài nguyên và phiên bản có thể so sánh trong phạm vi nguồn. | Không suy ra thứ tự toàn cục từ version của hai đối tượng khác nhau. |
| `correlationId` | Ghép các tương tác thuộc cùng một hành trình. | Phục vụ truy vết; không tự tạo idempotency. |
| `causationId` | Liên kết event với thao tác/sự kiện có liên quan gây ra nó. | Dùng để điều tra nguyên nhân; không bắt buộc với mọi event. |
| `requestedAt` / `occurredAt` | Mốc yêu cầu được tạo / sự kiện nghiệp vụ đã xảy ra. | Đồng hồ các hệ thống có thể lệch; không mặc định timestamp là thứ tự tuyệt đối. |
| `schemaVersion` | Consumer biết cách giải mã cấu trúc. | Version schema khác với version trạng thái của tài nguyên. |

### 4.1. Command cần điều kiện trước và mục tiêu cụ thể

Một command hiệu quả không nên là “`DoSomething`” hoặc “`RunProcess`” quá chung. Hãy đặt tên theo nghiệp vụ và làm rõ:

- **Đối tượng:** tạo vận đơn cho `order-1001` hay cho một lần giao riêng của đơn hàng?
- **Điều kiện trước:** đơn đã đóng gói, chưa có vận đơn hoạt động cho cùng lần giao, bên gửi có quyền.
- **Quy tắc nghiệp vụ:** có được tạo trùng? Khi địa chỉ sai có cho sửa và gửi lại?
- **Kết quả:** mã vận đơn, trạng thái `SUCCEEDED/FAILED`, cách tra cứu và thời hạn giữ kết quả.
- **Hạn xử lý:** thời điểm cần phản hồi/kết quả, timeout, hết hạn lệnh nếu hệ thống hỗ trợ.

Một command hợp lệ về cú pháp vẫn có thể **bị từ chối đúng nghiệp vụ**. API phải phân biệt việc từ chối theo quy tắc với lỗi kỹ thuật tạm thời.

### 4.2. Event cần xác định sự thật đã được công bố là gì

Event `ShipmentCreated` phải được phát khi điều kiện “vận đơn đã được tạo” **thực sự đúng theo nguồn**. Nếu provider chỉ mới đưa yêu cầu vào hàng đợi, tên đúng hơn cho một sự kiện công bố ở mốc ấy có thể là `ShipmentRequestAccepted`, nếu việc tiếp nhận là một trạng thái nghiệp vụ mà consumer cần biết. Hai sự kiện này **không thể dùng thay nhau**.

Mô hình event cần làm rõ:

- Sự thật nào thuộc nguồn dữ liệu nào, được xác nhận ở bước nào?
- Event chứa **chỉ định danh** hay **ảnh chụp một phần dữ liệu** để giảm truy vấn ngược?
- Consumer có được dùng event để cập nhật read model hay cần truy vấn lại API nguồn?
- Event là **notification** về một thay đổi, hay **event-carried state transfer** (mang đủ phần trạng thái cần đồng bộ)?
- Có thể sửa/hủy kết quả sau đó không; nếu có, event tiếp theo biểu đạt sự thay đổi đó thế nào?

Một event chứa đủ trạng thái cho subscriber có thể giảm số lượt API đọc, nhưng tăng trách nhiệm quản trị schema và dữ liệu nhạy cảm. Chọn payload theo nhu cầu consumer, không tự đưa toàn bộ đối tượng nội bộ lên bus sự kiện.

## 5. Không phân loại thông điệp theo HTTP, Kafka hay queue

Một số hình thức truyền tải minh họa:

| Giao thức/cơ chế | Command có thể truyền thế nào? | Event có thể truyền thế nào? |
| --- | --- | --- |
| **HTTP** | Client `POST` yêu cầu tạo vận đơn. | Provider `POST` webhook `ShipmentCreated` đến consumer. |
| **gRPC/RPC** | Gọi phương thức `CreateShipment` với request và response định kiểu. | Stream sự kiện hoặc subscription theo hợp đồng phù hợp. |
| **Message broker** | Gửi `CreateShipment` đến điểm nhận có một bên chịu trách nhiệm xử lý logic. | Publish `ShipmentCreated` cho nhiều subscription quan tâm. |
| **Hàng đợi tác vụ** | Worker nhận command, thực hiện rồi công bố kết quả. | Có thể chuyển sự kiện cho một consumer qua queue riêng của subscription. |

**HTTP POST không mặc định là command**; webhook gửi event cũng dùng POST. Ngược lại, message trong Kafka không mặc định là event; một topic có thể vận chuyển command nếu các bên định nghĩa nó như vậy. Cần nhìn vào **ý định, quyền ra lệnh, phản hồi và vòng đời**.

### 5.1. Ví dụ HTTP command: yêu cầu tạo vận đơn

Giả sử provider xử lý tạo vận đơn bất đồng bộ:

```http
POST /v1/shipment-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-1001-shipment-attempt-1

{
  "shipmentRequestId": "shipreq-order-1001",
  "orderId": "order-1001",
  "packageWeightGrams": 850
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/shipreq-order-1001

{
  "requestId": "shipreq-order-1001",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/shipment-requests/shipreq-order-1001"
}
```

`202 Accepted` có nghĩa yêu cầu đã được chấp nhận để xử lý theo hợp đồng, **chưa có nghĩa vận đơn đã tồn tại**. Consumer cần tra cứu theo `requestId` hoặc nhận kết quả cuối qua cơ chế đã thỏa thuận. Khi xử lý hoàn tất đồng bộ và trả tài nguyên đã tạo, provider có thể chọn `201 Created` theo ngữ nghĩa phù hợp.

### 5.2. Ví dụ HTTP event: nhận webhook tạo vận đơn

Provider vận chuyển gửi:

```http
POST /webhooks/shipping-events HTTP/1.1
Content-Type: application/json
X-Event-Id: evt-shipment-501-created
X-Signature: <example-signature>

{
  "eventId": "evt-shipment-501-created",
  "eventType": "ShipmentCreated",
  "source": "shipping-service",
  "subject": "shipments/ship-501",
  "subjectVersion": 1,
  "occurredAt": "2026-11-27T08:00:09Z",
  "data": {
    "shipmentId": "ship-501",
    "orderId": "order-1001",
    "status": "CREATED"
  }
}
```

Nếu phía nhận đã **xác thực webhook và ghi nhận bền vững để xử lý tiếp**, một hợp đồng có thể quy định trả `202 Accepted`. Nếu chỉ trả `200 OK`/`204 No Content` sau khi đã xử lý xong, cũng có thể phù hợp với hợp đồng khác. **HTTP 2xx là mức xác nhận giao nhận mà hai bên quy định**, không tự chứng minh mọi consumer đã đồng bộ hoặc nghiệp vụ phía nhận đã hoàn tất.

Khi có chữ ký hoặc cơ chế xác thực webhook, phải quy định chính xác dữ liệu được ký, cách xác minh, thời hạn chống replay và cách xoay khóa. Chuỗi `X-Signature` trên chỉ là placeholder, **không phải một thuật toán xác thực đủ dùng**.

### 5.3. Cùng một dữ liệu, khác hướng trách nhiệm

So sánh:

```json
{ "type": "CancelShipment", "shipmentId": "ship-501", "reason": "ORDER_CANCELLED" }
```

```json
{ "type": "ShipmentCancelled", "shipmentId": "ship-501", "reason": "ORDER_CANCELLED" }
```

`CancelShipment`: bên gửi **muốn hủy**; bên nhận có thể từ chối nếu kiện hàng đã bàn giao hoặc không có quyền hủy. `ShipmentCancelled`: bên phát **xác nhận đã hủy** theo quy tắc nguồn; các consumer cập nhật trạng thái phù hợp. Chỉ khác vài chữ trong `type` nhưng hoàn toàn khác về thời điểm sự thật có hiệu lực, cách xử lý lỗi và trách nhiệm.

## 6. Vòng đời command: “đã nhận” không phải “đã làm xong”

Với command có thời gian xử lý dài, cần mô hình vòng đời rõ. Đây là một phương án minh họa:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Nhận yêu cầu hợp lệ ở lớp giao tiếp
    RECEIVED --> REJECTED: Từ chối theo điều kiện đầu vào/quyền
    RECEIVED --> PENDING: Chấp nhận để xử lý
    PENDING --> PROCESSING: Worker bắt đầu
    PROCESSING --> SUCCEEDED: Hoàn tất tác động nghiệp vụ
    PROCESSING --> FAILED: Lỗi nghiệp vụ hoặc không thể hoàn tất
    PENDING --> FAILED: Quá hạn/chấm dứt theo chính sách
    REJECTED --> [*]
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Không phải hệ thống nào cũng phải công bố tất cả trạng thái này. Tuy nhiên, hợp đồng cần trả lời: **đã nhận ở mức nào**, có được retry không, khi nào consumer được coi thao tác hoàn tất, làm sao lấy mã lỗi cuối và ai xử lý các yêu cầu bị kẹt.

| Thông tin | Command đồng bộ | Command bất đồng bộ |
| --- | --- | --- |
| Kết quả tại lần gọi đầu | Có thể trả kết quả hoàn tất hoặc lỗi ngay. | Thường chỉ nhận thông tin tiếp nhận/ID theo dõi. |
| Cách biết kết quả cuối | Đọc response theo hợp đồng. | Poll status, nhận event kết quả hoặc callback đã thống nhất. |
| Timeout | Có thể không biết provider đã xử lý chưa. | Có thể không biết command đã được tiếp nhận chưa; còn cần theo dõi tiến trình sau đó. |
| Retry an toàn | Phụ thuộc tính idempotent của thao tác hoặc khóa idempotency. | Vẫn cần cùng một quy tắc; cộng thêm xử lý message trùng. |
| Trạng thái hiển thị | Có thể báo thành công ngay nếu response chứng minh nghiệp vụ xong. | Phải phân biệt `PENDING/PROCESSING` với `SUCCEEDED`. |

### 6.1. Đừng dùng event làm phản hồi chỉ vì có “eventual” trong tên kiến trúc

Kết quả cuối của command có thể được **trả qua response**, **truy vấn theo ID**, **gửi callback** hoặc **công bố sự kiện nghiệp vụ**. Cần chọn theo thời gian xử lý, số lượng consumer, khả năng mạng và nhu cầu truy vết.

Ví dụ, `ShipmentCreated` có thể vừa là thông tin nhiều bên cần biết vừa là tín hiệu giúp requester xác định command hoàn tất. Nhưng requester vẫn cần đường phục hồi khi event bị mất: `GET /v1/shipment-requests/{requestId}` hoặc một cơ chế đối soát được hỗ trợ. **Không nhận event không chứng minh command chưa được thực hiện**.

## 7. Idempotency và xử lý trùng: hai phía đều có trách nhiệm

Mạng có thể đứt giữa lúc provider thực hiện command và gửi phản hồi. Broker có thể giao lại event khi chưa nhận acknowledgement. Vì vậy một hệ thống thường phải chấp nhận **khả năng nhận trùng**, kể cả khi bình thường mỗi message chỉ được gửi một lần.

### 7.1. Command bị gửi lại: tránh tác dụng phụ lặp

Ví dụ hai request:

```text
Lần 1: CreateShipment(commandId=cmd-1001, requestId=shipreq-1001)
        → provider đã tạo ship-501; response bị mất
Lần 2: CreateShipment(commandId=cmd-1001, requestId=shipreq-1001)
        → provider nhận lại cùng ý định, trả kết quả đã có
```

Yêu cầu nghiệp vụ có thể là “một lần giao chỉ tạo **một vận đơn hoạt động**”. Để thực hiện, provider cần chốt phạm vi khóa chống trùng, thời hạn ghi nhớ, chính sách so sánh payload và hành vi khi cùng khóa nhưng dữ liệu khác. Consumer cũng phải **giữ nguyên khóa cho cùng ý định**, thay vì tạo khóa mới cho mỗi lần retry.

Idempotency không có nghĩa hệ thống không bao giờ có hai vận đơn cho một đơn hàng: nghiệp vụ có thể cho phép nhiều **lần giao** hoặc tạo lại sau hủy. Khóa phải phản ánh đúng đối tượng nghiệp vụ, ví dụ `shipmentAttemptId`, không mù quáng coi mọi `orderId` là duy nhất mãi mãi.

### 7.2. Event được giao lại: tránh áp dụng cùng tác động hai lần

Ví dụ `ShipmentCreated(eventId=evt-501)` được giao hai lần; consumer không được gửi hai email giống nhau hoặc ghi hai bản vận đơn ngoài ý muốn. Một cách thực hiện là consumer lưu `eventId` đã xử lý trong phạm vi dữ liệu và nghiệp vụ phù hợp, và bảo đảm thay đổi trạng thái cùng thao tác ghi nhận xử lý an toàn khi cạnh tranh.

Khi handler có tác dụng phụ ra hệ thống thứ ba (gửi email, thanh toán, ghi ngoài DB), chỉ ghi “đã xử lý” trong DB cục bộ **không tự bảo đảm** tác dụng phụ diễn ra đúng một lần. Cần thiết kế idempotency ở đích hoặc cơ chế gửi/đối soát phù hợp.

### 7.3. Giao lại, thứ tự và mất message

| Vấn đề | Ảnh hưởng đến command | Ảnh hưởng đến event |
| --- | --- | --- |
| **Giao trùng** | Có thể thực hiện hành động hai lần. | Consumer có thể cập nhật hoặc gửi thông báo hai lần. |
| **Mất response/ack** | Bên gửi không biết command đã tới/đã thực hiện chưa. | Nguồn không biết subscriber đã nhận bền vững chưa và có thể gửi lại. |
| **Đến sai thứ tự** | Hai command phụ thuộc nhau có thể bị xử lý sai điều kiện. | Trạng thái cũ có thể ghi đè mới khi consumer cập nhật bản sao. |
| **Chậm rất lâu** | Command có thể không còn hợp lệ theo trạng thái hiện tại. | Event có thể vẫn có giá trị lịch sử nhưng phải áp dụng theo phiên bản/quy tắc nguồn. |
| **Không thể xử lý** | Cần ghi trạng thái FAILED/reject, báo requester và đường phục hồi. | Cần retry có kiểm soát, cách cô lập message lỗi và đối soát dữ liệu. |

Với event có `subjectVersion`, consumer có thể bỏ qua phiên bản đã áp dụng hoặc cũ hơn, **nếu** nguồn bảo đảm phiên bản tăng theo một đối tượng và định nghĩa cách xử lý khoảng trống. Không tự coi timestamp là thứ tự tuyệt đối vì đồng hồ có thể lệch hoặc sự kiện đến muộn.

### 7.4. “Exactly once” cần hiểu theo phạm vi

Một nền tảng nhắn tin có thể quảng bá một số bảo đảm xử lý một lần trong **phạm vi cụ thể** của broker và transaction. Điều đó không mặc nhiên bảo đảm mọi tác dụng phụ qua HTTP, cơ sở dữ liệu, email và nhiều đối tác đều đúng một lần. Trong hợp đồng tích hợp, nên diễn đạt **bất biến nghiệp vụ quan sát được** (ví dụ không tạo thêm vận đơn cho cùng ý định) và xác định cơ chế idempotency/đối soát để chứng minh nó.

## 8. Trách nhiệm khi lỗi: command có thể thất bại, event đã xảy ra vẫn đúng

Một command không phải sự thật hoàn tất cho đến khi bên có thẩm quyền quyết định và xác nhận kết quả. Một event được công bố phải biểu đạt một sự thật mà nguồn có trách nhiệm duy trì hoặc sửa bằng sự kiện bổ sung theo quy tắc.

| Tình huống | Cách hiểu và xử lý phù hợp |
| --- | --- |
| Lệnh `CreateShipment` bị từ chối vì địa chỉ sai | Provider công bố lỗi validation có thể hành động; requester sửa rồi gửi ý định thích hợp. |
| Lệnh được tiếp nhận nhưng provider chưa cấp mã | Requester giữ trạng thái đang xử lý, truy vấn hoặc chờ kết quả cuối; không tự báo vận đơn đã tạo. |
| `ShipmentCreated` được phát nhưng consumer email đang lỗi | Vận đơn **vẫn đã tạo**; consumer email retry hoặc xử lý lại phản ứng của mình. |
| Event `ShipmentCreated` bị gửi trùng | Consumer áp dụng an toàn, không tạo thông báo hay cập nhật trùng ngoài ý muốn. |
| Nguồn phát nhầm `ShipmentCreated` do lỗi nghiệp vụ | Nguồn cần cơ chế sửa và công bố điều chỉnh/hủy phù hợp; không yêu cầu consumer lén “xóa sự thật” bằng giả định. |
| Lệnh hủy giao đến sau khi kiện đã giao | Provider từ chối hoặc chuyển sang quy trình bù trừ/hoàn hàng theo nghiệp vụ; không coi lệnh hủy là sự kiện `ShipmentCancelled`. |

### 8.1. Choreography và orchestration

Hai cách phối hợp phổ biến:

- **Orchestration (điều phối):** một thành phần theo dõi tiến trình, quyết định lúc nào gửi `CreateShipment`, nhận kết quả và xử lý lỗi. Trách nhiệm luồng tổng thể tập trung rõ ràng, nhưng cần theo dõi trạng thái điều phối.
- **Choreography (phối hợp bằng sự kiện):** các thành phần phản ứng với event mà chúng quan tâm, ví dụ `OrderPacked` kích hoạt một consumer tiến hành giao hàng. Việc liên kết phụ thuộc và đường lỗi giữa nhiều consumer cần được thiết kế cẩn thận để tránh luồng nghiệp vụ khó quan sát.

Không phải orchestration chỉ có command hoặc choreography chỉ có event. Trong một hành trình thực tế, cả hai có thể phối hợp. Điều quan trọng là **ai quyết định và chịu trách nhiệm cho hành động**, ai chỉ công bố sự thật, ai khôi phục khi có bước thất bại.

### 8.2. Hành động bù trừ không đảo ngược lịch sử

Giả sử tạo vận đơn xong rồi đơn hàng bị hủy. Không nên xóa bỏ bằng chứng `ShipmentCreated` đã từng xảy ra. Nếu điều kiện cho phép, hệ thống điều phối có thể gửi command `CancelShipment`; khi provider thực sự hủy, nó phát event `ShipmentCancelled`. Việc bù trừ tạo **thay đổi mới có thể kiểm toán**, không làm sự kiện quá khứ trở nên chưa từng xảy ra.

## 9. Độ tin cậy khi xuất bản sự kiện và nhận lệnh

Khi nguồn thay đổi dữ liệu và cần phát event, phải tránh tình huống “ghi DB đã xong nhưng message không bao giờ được công bố”. Một phương án là **transactional outbox**: trong một giao dịch cục bộ, ghi trạng thái nghiệp vụ và bản ghi sự kiện chờ phát, sau đó tiến trình riêng công bố từ outbox. Nó giảm khoảng trống giữa ghi nguồn và tạo event, nhưng bên nhận vẫn cần chịu được **gửi trùng**.

Ở phía nhận, có thể dùng **inbox/deduplication** hoặc lưu event vào queue bền vững trước khi acknowledgement. Tuy nhiên, mức bảo đảm phải được định nghĩa theo hệ thống cụ thể; tránh khẳng định chỉ cần queue là không bao giờ mất dữ liệu.

```mermaid
flowchart LR
    C[Command CreateShipment] --> H[Command handler]
    H --> V{Điều kiện hợp lệ?}
    V -- Không --> F[Trả lỗi / ghi FAILED]
    V -- Có --> T[Transaction ghi vận đơn và outbox]
    T --> R[Trả SUCCEEDED hoặc trạng thái theo hợp đồng]
    T --> P[Publisher đọc outbox]
    P --> B[Broker: ShipmentCreated]
    B --> S1[Consumer đơn hàng]
    B --> S2[Consumer thông báo]
    S1 --> D1[Dedup + cập nhật bản sao]
    S2 --> D2[Dedup + gửi thông báo]
```

Sơ đồ chỉ minh họa một lựa chọn triển khai. Với hệ thống vận chuyển thật, việc cấp vận đơn có thể gồm các bước ngoài transaction DB; khi đó cần định nghĩa rõ **điểm xác nhận nghiệp vụ** và cách phục hồi từng bước.

### 9.1. Retry phải có giới hạn và đường thoát

Thiết kế nên đề cập:

1. Lỗi nào có thể retry (mạng tạm thời, quá tải) và lỗi nào cần sửa dữ liệu/quyền trước.
2. Giới hạn số lần, khoảng chờ tăng dần và jitter phù hợp để tránh khuếch đại quá tải.
3. Hạn xử lý command, điều kiện command không còn hợp lệ, quy tắc bỏ qua command cũ.
4. Nơi lưu message không xử lý được hoặc hồ sơ yêu cầu thất bại, cách phân loại và hỗ trợ.
5. Đường truy vấn/đối soát để requester biết kết quả cuối khi acknowledgement hoặc event kết quả bị mất.

Một thông điệp bị đưa vào dead-letter queue **chưa phải đã được xử lý nghiệp vụ**. Hệ thống cần trách nhiệm vận hành để kiểm tra, sửa hoặc phát lại có kiểm soát.

## 10. Bảo mật, quyền ra lệnh và quyền nhận thông báo

Command và event đều cần bảo mật, nhưng ranh giới quyền hạn khác nhau:

| Chủ đề | Command | Event |
| --- | --- | --- |
| **Xác thực** | Xác định bên gửi lệnh, danh tính dịch vụ/người dùng đại diện. | Xác minh provider thực sự là nguồn phát (chữ ký, mTLS, xác thực broker theo thỏa thuận). |
| **Phân quyền** | Bên gửi có quyền yêu cầu thao tác đối với đối tượng và tenant đó không? | Subscriber có quyền biết sự kiện/dữ liệu của đối tượng và tenant đó không? |
| **Chống phát lại** | Idempotency, giới hạn thời gian, kiểm soát yêu cầu cũ và credential hợp lệ. | Chữ ký, timestamp/nonce phù hợp, eventId và cơ chế dedup; chống tái phát độc hại. |
| **Dữ liệu nhạy cảm** | Chỉ gửi dữ liệu cần thiết để thực hiện hành động. | Chỉ công bố dữ liệu cần thiết cho các subscriber có quyền; hạn chế fan-out PII. |
| **Ghi vết** | `commandId`, người yêu cầu, kết quả, lý do từ chối. | `eventId`, nguồn, đối tượng, phiên bản, consumer áp dụng/thất bại. |

**Không tin một trường JSON như `requestedBy` hoặc `source` chỉ vì nó có mặt trong payload.** Danh tính và quyền phải đến từ cơ chế xác thực/kết nối đã kiểm chứng và được đối chiếu với dữ liệu thông điệp.

Ví dụ một hệ thống bán hàng có thể được phép yêu cầu tạo vận đơn cho đơn hàng thuộc tenant của nó, nhưng không có quyền hủy vận đơn của tenant khác. Tương tự, một consumer phân tích có thể nhận các sự kiện đã được lược bỏ địa chỉ/người nhận, trong khi dịch vụ vận hành được cấp quyền nhận thông tin chi tiết cần thiết.

## 11. Hiệu năng, độ mới dữ liệu và tương thích

Chọn command hay event **không trực tiếp quyết định** đồng bộ/bất đồng bộ, nhanh/chậm hoặc mạnh/yếu về nhất quán. Những thuộc tính ấy phụ thuộc giao thức và cách triển khai được chốt trong hợp đồng.

| Ràng buộc | Điều cần làm rõ |
| --- | --- |
| **Thời gian cần kết quả** | Requester cần biết kết quả ngay để tiếp tục hay có thể chờ với trạng thái `PENDING`? |
| **Số lượng bên quan tâm** | Một bên ra lệnh cho một owner, hay nhiều consumer cần biết một sự thật đã xảy ra? |
| **Khả năng chịu chậm/mất kết nối** | Có queue, retry, deadline và cơ chế đối soát phù hợp không? |
| **Mức cập nhật** | Event tới subscriber muộn bao lâu được chấp nhận? Kênh đọc phản ánh nguồn khi nào? |
| **Tải và giới hạn** | Lưu lượng command cao điểm, tốc độ phát event, khả năng consumer bị backlog? |
| **Tương thích** | Nếu thêm trường, đổi enum, đổi thời điểm phát event hay quy tắc hoàn tất command, consumer cũ có xử lý đúng không? |

Versioning cần xét **ngữ nghĩa**:

- Đổi `ShipmentCreated` từ “đã cấp mã” thành “đã tiếp nhận yêu cầu tạo mã” sẽ **phá vỡ ý nghĩa**, ngay cả khi JSON không đổi.
- Thêm giá trị `status` mới có thể khiến consumer dùng switch/case xử lý sai nếu không có chiến lược tương thích.
- Bổ sung trường tùy chọn thường dễ tương thích hơn nếu consumer được yêu cầu bỏ qua trường không biết; nhưng cần kiểm chứng thực tế.
- Thay đổi yêu cầu bắt buộc hoặc quyền ra lệnh có thể làm command của consumer cũ bị từ chối; phải có chính sách chuyển đổi.

Có thể tài liệu hóa HTTP API bằng **OpenAPI** và giao tiếp message/event bằng **AsyncAPI** khi phù hợp. Công cụ đặc tả giúp mô tả cấu trúc và điểm kết nối, còn **quy tắc nghiệp vụ, trạng thái cuối, lỗi và điều kiện phát sự kiện** vẫn phải được diễn đạt đủ rõ để kiểm thử.

## 12. Cách chọn command, event hay query cho một nhu cầu

| Nhu cầu thực tế | Nên bắt đầu với | Lý do |
| --- | --- | --- |
| Người dùng muốn xem trạng thái vận đơn | **Query** | Cần đọc sự thật hiện tại theo độ mới/nguồn được cam kết. |
| Hệ thống kho muốn hãng vận chuyển tạo vận đơn | **Command** | Yêu cầu tác động mới từ bên có quyền quyết định. |
| Hãng vận chuyển muốn báo đã tạo vận đơn | **Event** | Công bố sự thật đã xảy ra, có thể có nhiều bên quan tâm. |
| Thanh toán cần thu tiền cho một ý định giao dịch | **Command** | Có tác dụng phụ nhạy cảm, cần idempotency và kết quả cuối. |
| Thanh toán ghi nhận tiền đã thu thành công | **Event** | Sự thật nghiệp vụ có thể kích hoạt kế toán, giao hàng, thông báo. |
| Kho nhận yêu cầu giữ hàng | **Command** | Phải kiểm tra tồn và quyết định chấp nhận/từ chối. |
| Kho công bố hàng đã được giữ | **Event** | Các bên dùng trạng thái mới để tiếp tục quy trình. |
| Nền tảng cần các dịch vụ đồng bộ thay đổi hồ sơ | **Event**, có thể kèm query | Các consumer tự cập nhật bản sao; query giúp phục hồi khi mất sự kiện. |
| Quản trị viên yêu cầu hủy đơn | **Command** | Không thể coi “đã hủy” cho đến khi hệ thống có thẩm quyền xử lý. |

### 12.1. Cây quyết định nhanh

```mermaid
flowchart TD
    A[Hệ thống cần giao tiếp vì mục đích gì?] --> B{Chỉ cần lấy thông tin?}
    B -- Có --> Q[Query: xác định nguồn, quyền và độ mới]
    B -- Không --> C{Muốn hệ thống khác thực hiện hành động?}
    C -- Có --> CMD[Command: xác định owner, quyền, kết quả và retry]
    C -- Không --> D{Công bố một sự thật đã ghi nhận?}
    D -- Có --> EVT[Event: xác định nguồn, thời điểm phát, subscriber và replay]
    D -- Không --> R[Làm rõ lại yêu cầu và trách nhiệm]
```

Đây là công cụ định hướng, **không phải bộ phân loại mọi tình huống phức tạp**. Một luồng có thể bắt đầu bằng query, sau đó gửi command, rồi được thông báo qua event. Đầu ra của bài toán là **hợp đồng của từng tương tác**, không phải chỉ một nhãn kiến trúc.

## 13. Ví dụ bổ sung: giảm trừ tồn kho và cảnh báo hết hàng

Giả sử cửa hàng có yêu cầu:

- “Khi người mua checkout, phải giữ đủ sản phẩm hoặc từ chối.”
- “Khi số lượng khả dụng giảm xuống dưới ngưỡng, nhóm mua hàng cần được thông báo.”

Hai yêu cầu dẫn đến hai kiểu khác nhau:

**Command `ReserveStock`** phải đến hệ thống quản lý tồn kho có thẩm quyền. Provider kiểm tra số lượng khả dụng, xử lý cạnh tranh đồng thời và bảo đảm không giữ vượt tồn. Trả kết quả giữ thành công hoặc lỗi thiếu hàng. Retry phải giữ nguyên ý định và không giữ hai lần.

**Event `StockBelowThreshold`** được hệ thống kho phát **sau khi** phát hiện và ghi nhận điều kiện ngưỡng theo quy tắc. Dịch vụ mua hàng có thể mở đề nghị nhập hàng; dịch vụ cảnh báo có thể gửi tin nhắn; hệ thống thống kê có thể ghi nhận. Không consumer nào được tự coi một notification này là lệnh bắt buộc phải mua hàng.

Khi nhóm mua hàng quyết định đặt bổ sung hàng, đó lại là một **command** `CreatePurchaseOrder` tới hệ thống mua hàng; khi đơn mua được tạo thành công, hệ thống đó có thể phát **event** `PurchaseOrderCreated`.

```mermaid
flowchart LR
    A[Checkout] -->|Command ReserveStock| I[Inventory]
    I -->|Event StockReserved| F[Fulfillment]
    I -->|Event StockBelowThreshold| N[Notification]
    I -->|Event StockBelowThreshold| P[Procurement policy]
    P -->|Command CreatePurchaseOrder| PO[Procurement system]
    PO -->|Event PurchaseOrderCreated| E[Reporting]
```

**Bài học về quyền ra quyết định:** event “tồn thấp” cung cấp dữ kiện; quy tắc có nên nhập hàng hay không nằm ở chủ thể chịu trách nhiệm quyết định. Thiết kế không nên để một event mang ý nghĩa “đề nghị” bị hiểu thành “cam kết đã mua hàng”.

## 14. Tiêu chí chấp nhận: kiểm tra đúng ngữ nghĩa

Các ví dụ dưới đây dùng cú pháp Given–When–Then để kiểm thử **hành vi có thể quan sát**, không áp đặt công nghệ lưu trữ hay broker.

### AC-01 — Lệnh chỉ được coi hoàn tất khi có kết quả nghiệp vụ

```gherkin
Given đơn order-1001 đã đóng gói và chưa có vận đơn cho lần giao này
When dịch vụ điều phối gửi command CreateShipment
And API trả 202 Accepted và trạng thái PENDING
Then dịch vụ điều phối không đánh dấu vận đơn đã tạo xong
And chỉ chuyển sang hoàn tất khi nhận hoặc tra cứu kết quả SUCCEEDED
And có cách xử lý kết quả FAILED hoặc quá hạn
```

### AC-02 — Gửi lại cùng command không tạo tác động trùng

```gherkin
Given provider đã tạo vận đơn cho commandId cmd-create-ship-order-1001
And response lần đầu bị mất do lỗi mạng
When requester gửi lại cùng ý định với khóa idempotency theo hợp đồng
Then provider không tạo vận đơn thứ hai cho cùng lần giao
And requester có thể xác định kết quả hoặc mã vận đơn đã tạo
```

### AC-03 — Event đã phát không phụ thuộc một consumer

```gherkin
Given nguồn đã tạo vận đơn ship-501 và phát event ShipmentCreated
And consumer thông báo đang tạm thời không hoạt động
When hệ thống đơn hàng nhận và áp dụng event
Then hệ thống đơn hàng vẫn ghi nhận vận đơn đã tạo
And consumer thông báo có thể phục hồi theo cơ chế giao lại hoặc đối soát
And lỗi của consumer thông báo không làm đảo ngược sự thật ShipmentCreated tại nguồn
```

### AC-04 — Event trùng và cũ không làm trạng thái bị lùi

```gherkin
Given consumer đã áp dụng eventId evt-501 và trạng thái nguồn phiên bản 8
When eventId evt-501 được gửi lại
And một event phiên bản 7 đến sau phiên bản 8
Then consumer không tạo tác động nghiệp vụ lặp từ evt-501
And không ghi đè trạng thái phiên bản 8 bằng phiên bản 7
And hệ thống ghi nhận việc bỏ qua/đối soát theo hợp đồng
```

### AC-05 — Quyền và lỗi của command được kiểm tra

```gherkin
Given consumer A không có quyền tạo vận đơn cho đơn thuộc tenant B
When consumer A gửi command CreateShipment cho đơn đó
Then provider từ chối theo chính sách phân quyền
And không tạo vận đơn hay phát ShipmentCreated cho yêu cầu bị từ chối
And response không làm lộ thông tin nhạy cảm của tenant B
```

## 15. Sai lầm thường gặp khi chọn mô hình tương tác

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đặt tên mọi message là `SomethingEvent` dù thực chất yêu cầu hành động | Trách nhiệm xử lý/khả năng từ chối bị che khuất. | Xác định bên có thẩm quyền và đặt tên command/event theo ý nghĩa. |
| Coi mọi `POST` là command | Phân loại sai webhook thông báo sự kiện. | Xét ý định và ngữ nghĩa, không suy từ giao thức. |
| Coi message trong broker luôn là event | Không thiết kế kết quả cho command bất đồng bộ. | Nêu rõ target, commandId, trạng thái và cách truy vấn kết quả. |
| Phát `ShipmentCreated` ngay khi nhận yêu cầu | Consumer tưởng nghiệp vụ đã hoàn tất và hiển thị sai. | Chỉ phát sự kiện khi điều kiện nghiệp vụ đã đúng; dùng trạng thái tiếp nhận riêng. |
| Retry command với ID mới mỗi lần | Tạo nhiều tác động cho một ý định. | Giữ khóa idempotency ổn định và quy định xung đột payload. |
| Coi HTTP 2xx của webhook là mọi subscriber đã hoàn tất | Mất khả năng phát hiện xử lý chậm/sai. | Xác định rõ mức ack, giám sát và đối soát. |
| Chỉ dedup event, không xử lý sai thứ tự | Bản sao có thể quay lại trạng thái cũ. | Có version/sequence phù hợp và quy tắc chuyển trạng thái. |
| Không có đường tra cứu khi mất event kết quả | Requester chờ mãi dù command đã hoàn tất. | API trạng thái, replay hoặc đối soát bằng định danh ổn định. |
| Publish event trước khi thay đổi nguồn bền vững | Consumer quan sát điều chưa xảy ra hoặc bị rollback. | Chốt mốc phát và cơ chế công bố đáng tin cậy. |
| Broadcast thông tin cá nhân qua event bus | Consumer nhận dữ liệu vượt nhu cầu hoặc quyền. | Phân quyền subscriber, giảm dữ liệu, kiểm soát retention và audit. |
| Đổi ý nghĩa event nhưng giữ nguyên tên/schema | Consumer cũ xử lý sai trạng thái nghiệp vụ. | Quản lý version ngữ nghĩa và kế hoạch tương thích. |

## 16. Bài thực hành: cấp chứng chỉ sau khi hoàn thành khóa học

**Bối cảnh:** Nền tảng học tập ghi nhận học viên đạt điều kiện hoàn thành khóa. Dịch vụ chứng chỉ riêng có quyền cấp số chứng chỉ và sinh tệp PDF. Việc sinh PDF có thể mất thời gian; đôi khi cùng sự kiện hoàn thành được chuyển lại, và một số học viên được phép học lại để có chứng chỉ mới. Học viên cần thấy trạng thái “đang cấp” trước khi có liên kết tải.

Thực hiện các yêu cầu:

1. Viết tên **hai event** và **một command** phù hợp trong hành trình; nêu hệ thống có thẩm quyền phát hoặc xử lý từng thông điệp.
2. Vẽ trình tự từ “hoàn thành khóa” đến “học viên tải chứng chỉ”, gồm trạng thái trung gian và một nhánh thất bại.
3. Thiết kế ví dụ JSON cho một event và một command với trường nhận diện nguồn, subject, mã yêu cầu, correlation và version thích hợp.
4. Giải thích cách tránh cấp trùng khi nhận cùng sự kiện hai lần nhưng vẫn hỗ trợ *học lại hợp lệ*. Nêu khóa nghiệp vụ đề xuất và câu hỏi cần chủ nghiệp vụ xác nhận.
5. Quy định rõ `202 Accepted` của lệnh cấp chứng chỉ, event `CertificateIssued` và phản hồi trên API tra cứu có ý nghĩa khác nhau thế nào.
6. Viết ít nhất ba tiêu chí Given–When–Then: command lặp, event trùng, và dịch vụ cấp chứng chỉ thất bại sau khi tiếp nhận.

### Gợi ý đối chiếu

| Thành phần | Phương án có thể xem xét |
| --- | --- |
| Event đầu vào | `CourseCompleted` do hệ thống học phát **sau khi** xác nhận hoàn thành theo quy tắc. |
| Command | `IssueCertificate` do hệ thống điều phối gửi tới dịch vụ chứng chỉ có thẩm quyền; cần `completionAttemptId` hoặc định danh ý định ổn định. |
| Event kết quả thành công | `CertificateIssued` do dịch vụ chứng chỉ phát khi chứng chỉ đã có hiệu lực và sẵn sàng theo hợp đồng. |
| Event kết quả lỗi | `CertificateIssuanceFailed` nếu kiến trúc chọn công bố thất bại như một sự kiện nghiệp vụ của lần cấp. |
| Trạng thái hiển thị | `PENDING` / `PROCESSING` / `ISSUED` / `FAILED` theo hợp đồng; nút tải chỉ xuất hiện khi bản PDF thực sự sẵn sàng và người dùng có quyền. |
| Phân biệt học lại | Có thể dùng `(learnerId, courseId, completionAttemptId)`, **nếu** chủ nghiệp vụ xác nhận quy tắc một chứng chỉ cho mỗi lần hoàn thành. |
| Đường phục hồi | Tra cứu theo `issuanceRequestId`, idempotency ở dịch vụ chứng chỉ, đối soát nếu event kết quả mất. |

Một hệ thống được coi đúng không phải vì dùng Kafka hay HTTP, mà vì **lời hứa của command được thực hiện có thể kiểm chứng và sự thật được event công bố đúng mốc**, với quyền truy cập, xử lý lỗi và khả năng phục hồi đã được xác định.

## 17. Checklist trước khi chốt hợp đồng

- [ ] Mỗi tương tác được xác định là query, command hoặc event theo **mục đích nghiệp vụ**.
- [ ] Command có bên xử lý có thẩm quyền, điều kiện trước, quyền yêu cầu, kết quả và cách trả lỗi.
- [ ] Event có nguồn công bố, điều kiện sự thật đã xảy ra, đối tượng/phiên bản và ý nghĩa thời điểm phát.
- [ ] Phân biệt ack tiếp nhận với kết quả nghiệp vụ hoàn tất, nhất là với `202 Accepted`.
- [ ] Requester có thể xác định kết quả cuối khi response hoặc event bị mất.
- [ ] Khóa idempotency cho command cùng ý định và mã event để dedup đã được thống nhất.
- [ ] Có cách xử lý message trùng, cũ, sai thứ tự và không thể xử lý.
- [ ] Đã xác định trách nhiệm phát event tin cậy, độ trễ, backlog, replay và đối soát.
- [ ] Không dùng việc một consumer xử lý thất bại để phủ nhận sự kiện đã được nguồn xác nhận.
- [ ] Quyền ra command và quyền nhận event được phân biệt; thông tin nhạy cảm được giảm thiểu.
- [ ] Đã xem xét lựa chọn HTTP/RPC/broker dựa trên thời gian cần kết quả, tải, tính sẵn sàng và nhu cầu fan-out.
- [ ] Version schema và **ý nghĩa nghiệp vụ** được quản lý cùng chính sách tương thích.
- [ ] Mỗi message quan trọng có tiêu chí chấp nhận kiểm thử cả thành công, bị từ chối và lỗi mạng.

**Ghi nhớ:** **command là lời đề nghị thực hiện một thay đổi**, còn **event là thông báo về một sự thật đã xảy ra**. Command có thể bị từ chối hoặc thất bại; event cần có nguồn và mốc phát đáng tin cậy. Một hệ thống tích hợp tốt thường dùng cả hai, kết hợp query khi cần xác định kết quả, và biến sự khác biệt về ý nghĩa thành hợp đồng rõ ràng về request–response, dữ liệu, HTTP, lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.
