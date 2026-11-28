# Hợp đồng cú pháp, ngữ nghĩa và hành vi mà phía gọi có thể dựa vào

## 1. Vì sao JSON hợp lệ vẫn có thể là một API sai?

Một ứng dụng đặt hàng gọi API giữ hàng trong kho và nhận HTTP `201 Created` cùng JSON có đầy đủ trường được mô tả. Tuy nhiên, hệ thống kho lại lưu số **thùng** được giữ, trong khi ứng dụng đặt hàng tưởng đó là số **sản phẩm**. Yêu cầu đúng định dạng, phản hồi cũng đúng định dạng, nhưng kết quả nghiệp vụ sai.

Một lỗi khác: API giữ hàng thông báo thành công, sau đó khách hàng gửi lại đúng yêu cầu vì kết nối mạng bị ngắt. Máy chủ tạo thêm một lần giữ hàng. Nếu bên gọi được hướng dẫn có thể gửi lại yêu cầu với cùng khóa chống trùng, đây là lỗi **hành vi**, dù cả hai phản hồi đều là JSON hợp lệ và mỗi phản hồi riêng lẻ đều có ý nghĩa rõ ràng.

Trong thiết kế API cho tích hợp, **hợp đồng API** là các quy tắc mà bên cung cấp cam kết thực hiện và bên tiêu thụ được phép dựa vào. Để hiểu hợp đồng, có thể tách thành ba lớp bổ sung cho nhau:

| Lớp hợp đồng | Câu hỏi trả lời | Ví dụ ở API giữ hàng |
| --- | --- | --- |
| **Cú pháp (syntax)** | Gửi và nhận thông điệp **có hình dạng như thế nào**? | `POST /v1/reservations`, JSON có `sku`, `quantity` dạng số nguyên, `orderId` dạng chuỗi. |
| **Ngữ nghĩa (semantics)** | Các trường, mã và thao tác **có ý nghĩa gì**? | `quantity = 3` nghĩa là giữ **3 sản phẩm đơn lẻ**, không phải 3 thùng; `409` kèm `INSUFFICIENT_STOCK` là kho không đủ hàng. |
| **Hành vi (behavior)** | Với điều kiện, trạng thái và chuỗi yêu cầu cụ thể, hệ thống **sẽ phản ứng ra sao**? | Chỉ tạo giữ hàng khi đủ số lượng; giữ hàng thành công làm giảm tồn khả dụng; gọi lại cùng khóa trong thời hạn cam kết không tạo giữ hàng thứ hai. |

**Cú pháp cho phép hai chương trình hiểu cấu trúc thông điệp; ngữ nghĩa giúp hiểu đúng nội dung; hành vi giúp dự đoán kết quả khi các hệ thống tương tác theo thời gian.** Ba lớp có liên hệ nhưng không thay thế nhau. Một bản hợp đồng có thể còn quy định xác thực, phân quyền, giới hạn tải, phiên bản và các đặc tính vận hành quan trọng.

## 2. Hợp đồng cú pháp: phần nào máy có thể kiểm tra bằng cấu trúc?

Hợp đồng cú pháp mô tả bề mặt trao đổi: phương thức HTTP, URL, path/query parameters, header, media type, cấu trúc phần thân, kiểu dữ liệu và các điều kiện hình dạng có thể kiểm chứng.

Giả sử một dịch vụ kho công bố thao tác tạo giữ hàng như sau:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Idempotency-Key: order-5831-stock-1
Content-Type: application/json
Accept: application/json

{
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "warehouseId": "HCM-01",
  "quantity": 3
}
```

Trong ví dụ này, các cam kết cú pháp bao gồm:

- Dùng `POST` tới `/v1/reservations`; không thay bằng `GET` hoặc gửi sang một URL khác.
- `Content-Type: application/json` thể hiện phần thân là JSON; `Accept: application/json` cho biết định dạng phản hồi mong muốn.
- `orderId`, `sku`, `warehouseId` là chuỗi không rỗng; `quantity` là **số nguyên lớn hơn hoặc bằng 1**; các trường này đều bắt buộc.
- Header `Idempotency-Key` là một chuỗi không rỗng, bắt buộc cho thao tác này theo hợp đồng minh họa.
- Khi thành công, phản hồi có các trường được khai báo rõ kiểu, chẳng hạn `reservationId` dạng chuỗi và `expiresAt` dạng ngày giờ RFC 3339.

Một phản hồi thành công có thể là:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/RSV-9027

{
  "reservationId": "RSV-9027",
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "warehouseId": "HCM-01",
  "reservedQuantity": 3,
  "status": "ACTIVE",
  "expiresAt": "2026-11-27T09:40:00Z"
}
```

Sự khác biệt giữa `quantity: 3` và `quantity: "3"` là khác biệt về **kiểu dữ liệu**; thiếu trường bắt buộc là khác biệt về **cấu trúc**; ngày giờ `expiresAt` sai định dạng đã công bố là khác biệt về **cú pháp**.

### 2.1. Schema diễn tả được đến đâu?

Có thể dùng JSON Schema, OpenAPI hoặc một ngôn ngữ mô tả thông điệp thích hợp để biểu đạt phần lớn quy tắc hình dạng. Một đoạn OpenAPI 3.0.3 minh họa **một phần** yêu cầu:

```yaml
openapi: 3.0.3
info:
  title: Inventory Reservation API
  version: 1.0.0
paths:
  /v1/reservations:
    post:
      summary: Tạo một lượt giữ hàng
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orderId, sku, warehouseId, quantity]
              properties:
                orderId: { type: string, minLength: 1 }
                sku: { type: string, minLength: 1 }
                warehouseId: { type: string, minLength: 1 }
                quantity: { type: integer, minimum: 1 }
      responses:
        '201':
          description: Đã tạo lượt giữ hàng
          headers:
            Location:
              description: Đường dẫn của lượt giữ hàng mới
              schema: { type: string }
          content:
            application/json:
              schema:
                type: object
                required: [reservationId, orderId, sku, warehouseId, reservedQuantity, status, expiresAt]
                properties:
                  reservationId: { type: string }
                  orderId: { type: string }
                  sku: { type: string }
                  warehouseId: { type: string }
                  reservedQuantity: { type: integer, minimum: 1 }
                  status: { type: string, enum: [ACTIVE] }
                  expiresAt: { type: string, format: date-time }
        '400':
          description: Yêu cầu không hợp lệ
        '409':
          description: Xung đột trạng thái hoặc khóa chống trùng
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Đây là **đặc tả rút gọn để học**: muốn dùng trong sản phẩm thực tế còn cần bổ sung schema lỗi, những phản hồi khác, ví dụ, chính sách và mô tả ngữ nghĩa. Những ràng buộc như `minimum: 1` kiểm tra **giá trị số đầu vào** nhưng không thể chứng minh kho thực sự có đủ hàng hay giữ đúng số lượng.

### 2.2. Những điều schema không thể tự quyết định

Schema biết `reservedQuantity` là số nguyên; schema không biết số nguyên ấy đo bằng đơn vị nào, đã trừ tồn đang giữ chưa, hoặc có phải là lượng giữ thật trong hệ thống kho hay không. Schema cũng không chứng minh tính nguyên tử của thao tác đặt giữ hoặc quyết định khi hai khách hàng cùng lấy sản phẩm cuối cùng.

Vì thế, **validation theo schema là cần thiết nhưng chưa đủ**. API có thể vượt mọi bài kiểm tra cấu trúc mà vẫn vi phạm hợp đồng ngữ nghĩa hoặc hành vi.

## 3. Hợp đồng ngữ nghĩa: dữ liệu và trạng thái thực sự nói điều gì?

Hợp đồng ngữ nghĩa xác định **cách hiểu đúng** về các đối tượng và giá trị mà API trao đổi. Nếu hai bên cùng biết một trường là `integer` nhưng hiểu đơn vị hoặc cách tính khác nhau, tích hợp vẫn sai.

Với ví dụ giữ hàng, cần công bố rõ:

| Thành phần | Diễn giải ngữ nghĩa trong ví dụ |
| --- | --- |
| `orderId` | Mã đơn hàng do bên tiêu thụ cấp, dùng đối chiếu lượt giữ hàng với đơn. |
| `sku` | Mã định danh một loại sản phẩm bán được theo cách hệ thống kho định nghĩa. |
| `warehouseId` | Mã kho được yêu cầu giữ hàng; thao tác chỉ được phép trong phạm vi quyền truy cập của bên gọi. |
| `quantity` | Số **sản phẩm đơn lẻ** cần giữ, là số nguyên dương. |
| `reservedQuantity` | Số sản phẩm đã giữ **thành công** cho lượt giữ hàng này, không phải tổng tồn hoặc số lượng dự kiến. |
| `status: ACTIVE` | Lượt giữ hàng đang còn hiệu lực tại thời điểm tạo, trước khi được xác nhận, hủy hoặc hết hạn. |
| `expiresAt` | Mốc UTC mà quyền giữ hàng dự kiến hết hiệu lực nếu chưa có hành động hoàn tất theo hợp đồng. |
| `201 Created` | Dịch vụ đã tạo một tài nguyên giữ hàng mới; `Location` cho biết nơi định danh tài nguyên đó. |
| `409` / `INSUFFICIENT_STOCK` | Yêu cầu hợp lệ về hình dạng, nhưng không thể giữ đủ hàng do xung đột với tồn khả dụng hiện tại. |

### 3.1. Kiểu dữ liệu giống nhau, ý nghĩa khác nhau

Ví dụ, `quantity: 3` có thể bị diễn giải thành ba thùng, ba chiếc hoặc ba kiện. Cả ba đều thỏa mãn schema `integer` nhưng dẫn đến kết quả khác nhau. Ngữ nghĩa cần làm rõ **đơn vị**, **quy tắc tính**, **giá trị đặc biệt** (`0`, `null`, trường vắng mặt) và **thời điểm có hiệu lực**.

Trong API thanh toán, `amount: 100000` cần ghi rõ loại tiền và đơn vị nhỏ nhất; trong API đo lường, `temperature: 25` cần ghi rõ độ C hay độ F. Nếu đổi nghĩa một trường mà giữ nguyên tên và kiểu dữ liệu, client cũ có thể xử lý thành công về mặt kỹ thuật nhưng sai nghiệp vụ.

### 3.2. Mã trạng thái HTTP và mã lỗi nghiệp vụ

HTTP cung cấp ngữ nghĩa chung cho các mã trạng thái, nhưng một dịch vụ vẫn cần quy định rõ **lỗi nghiệp vụ nào thuộc trường hợp nào**. Ví dụ quy ước của API minh họa:

| Trường hợp | HTTP | `error.code` gợi ý | Bên gọi nên hiểu |
| --- | --- | --- | --- |
| Thiếu `sku`, JSON sai cú pháp hoặc sai kiểu `quantity` | `400` | `INVALID_REQUEST` | Sửa yêu cầu trước khi gọi lại. |
| Thiếu hoặc hết hiệu lực thông tin xác thực | `401` | `UNAUTHENTICATED` | Cần xác thực lại phù hợp. |
| Không có quyền giữ hàng ở kho yêu cầu | `403` | `WAREHOUSE_FORBIDDEN` | Không tiếp tục với quyền hiện tại. |
| SKU không tồn tại | `404` | `SKU_NOT_FOUND` | Dữ liệu định danh sản phẩm không tìm thấy. |
| SKU có tồn tại nhưng không đủ tồn khả dụng | `409` | `INSUFFICIENT_STOCK` | Cần giảm số lượng, chọn kho khác hoặc thay đổi quyết định nghiệp vụ. |
| Dùng lại cùng khóa chống trùng với payload khác | `409` | `IDEMPOTENCY_KEY_CONFLICT` | Không được gán hai thao tác khác nhau cho cùng khóa. |
| Vượt giới hạn yêu cầu đã công bố | `429` | `RATE_LIMITED` | Chờ theo chính sách retry, có thể dựa vào `Retry-After`. |
| Dịch vụ tạm thời không khả dụng | `503` | `SERVICE_UNAVAILABLE` | Có thể cân nhắc thử lại an toàn theo chính sách. |

Một lỗi mẫu:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Không đủ tồn khả dụng để giữ 3 sản phẩm",
    "requestId": "req-a731"
  }
}
```

Trong hợp đồng minh họa, lỗi này có nghĩa **không có lượt giữ hàng mới nào được tạo bởi yêu cầu thất bại**. Đây là một lời hứa về *hành vi* liên quan trực tiếp tới ngữ nghĩa của lỗi. Bên tiêu thụ nên xử lý dựa vào `error.code` ổn định, không nên so khớp chuỗi `message`, vì thông báo có thể được dịch hoặc thay đổi.

## 4. Hợp đồng hành vi: điều gì xảy ra với trạng thái và theo thời gian?

Cú pháp mô tả thông điệp; ngữ nghĩa diễn giải nó. Hợp đồng **hành vi** xác định mối liên hệ giữa yêu cầu, trạng thái trước đó, kết quả sau đó và những sự kiện xảy ra theo thời gian. Trong một API có thao tác ghi dữ liệu, lớp này thường quyết định độ tin cậy thật sự của tích hợp.

### 4.1. Tiền điều kiện, hậu điều kiện và bất biến

Có thể sử dụng tư duy **design by contract**:

- **Tiền điều kiện (precondition):** điều gì phải đúng trước khi thực hiện? Ví dụ: token hợp lệ, người dùng có quyền tại kho, SKU tồn tại và `quantity >= 1`.
- **Hậu điều kiện (postcondition):** khi thao tác báo thành công, trạng thái nào phải đúng? Ví dụ: có đúng một lượt giữ hàng mới cho yêu cầu, lượng tồn khả dụng đã được trừ đi tương ứng, lượt giữ hàng có mã để đối chiếu.
- **Bất biến (invariant):** điều gì phải được duy trì qua mọi thao tác? Ví dụ: số lượng giữ hàng không vượt quá tồn có thể phân bổ theo quy tắc kho; không được đồng thời phân bổ cùng một đơn vị tồn cho hai lượt giữ hàng còn hiệu lực.

Từng điều kiện cần được diễn đạt sao cho có thể kiểm chứng. Chẳng hạn, nếu hệ thống cho phép bán vượt tồn theo một chính sách đặc biệt thì chính sách đó phải được nêu rõ, thay vì áp dụng bất biến “không âm” một cách mù quáng.

### 4.2. Hai yêu cầu đến đồng thời

Giả sử kho chỉ còn 3 sản phẩm khả dụng. Hai client gần như đồng thời gửi yêu cầu giữ mỗi bên 3 sản phẩm. Nếu cả hai cùng thành công, hệ thống đã phân bổ 6 sản phẩm dù chỉ có 3; đó là lỗi hành vi liên quan tới **tính đồng thời**, dù mỗi request/response có thể hợp lệ về cú pháp.

Với hợp đồng ví dụ có cam kết không giữ vượt tồn, kết quả đúng phải là chỉ một yêu cầu được cấp đủ 3 sản phẩm, yêu cầu còn lại nhận `409 INSUFFICIENT_STOCK` (trừ trường hợp lượng hàng thực tế được bổ sung giữa hai thao tác). Bên cung cấp có thể dùng giao dịch, khóa, điều kiện cập nhật nguyên tử hoặc cơ chế khác để thực hiện lời hứa; **client được dựa vào kết quả đã cam kết, không phải cách triển khai bên trong**.

### 4.3. Gọi lại khi mất phản hồi: idempotency có điều kiện

`POST` theo ngữ nghĩa HTTP **không mặc nhiên idempotent**. Trong ví dụ này, hợp đồng có thể bổ sung một cơ chế do ứng dụng định nghĩa:

1. Bên tiêu thụ tạo một `Idempotency-Key` duy nhất cho **một ý định giữ hàng**, ví dụ `order-5831-stock-1`.
2. Máy chủ đặt phạm vi của khóa theo danh tính bên gọi và endpoint. Trong **24 giờ tính từ lần xử lý đầu tiên**, các yêu cầu có cùng khóa và cùng payload trả lại **kết quả tạo ban đầu** và không tạo lượt giữ hàng thứ hai.
3. Nếu cùng khóa nhưng payload khác, máy chủ trả `409 IDEMPOTENCY_KEY_CONFLICT`.
4. Nếu sau 24 giờ khóa hết hiệu lực, bên gọi **không được giả định** gửi lại sẽ an toàn; cần tra cứu trạng thái đơn/lượt giữ hàng qua cơ chế đối chiếu được cung cấp trước khi quyết định tạo mới.

**Hai mốc thời gian khác nhau:** lượt giữ hàng trong ví dụ có thể hết hạn sau 10 phút; còn khóa chống trùng được lưu 24 giờ. Việc phát lại kết quả tạo ban đầu không có nghĩa lượt giữ hàng vẫn còn `ACTIVE` ở thời điểm gọi lại. Nếu cần trạng thái hiện tại, bên tiêu thụ phải gọi một endpoint tra cứu trạng thái, chẳng hạn `GET /v1/reservations/{reservationId}` khi dịch vụ có công bố endpoint đó.

```mermaid
sequenceDiagram
    participant C as Bên tiêu thụ
    participant P as API giữ hàng
    C->>P: POST /reservations, key=K, quantity=3
    P->>P: Kiểm tra tồn, tạo lượt giữ RSV-9027
    P--xC: 201 Created (mất phản hồi trên mạng)
    Note over C: Không biết server đã xử lý hay chưa
    C->>P: POST giống hệt, key=K
    P-->>C: Trả lại kết quả tạo ban đầu, không tạo lần hai
    C->>P: GET /reservations/RSV-9027 (nếu cần)
    P-->>C: Trạng thái hiện tại của lượt giữ
```

Mô hình chỉ là **hợp đồng được đề xuất cho ví dụ**, không phải hành vi mặc định của mọi hệ thống hỗ trợ header `Idempotency-Key`. Nếu công bố cơ chế chống trùng, API phải nói rõ phạm vi nhận diện khóa, thời gian lưu, cách so sánh payload và cách trả lỗi.

### 4.4. Trạng thái và thứ tự sự kiện

Một lượt giữ hàng có thể có vòng đời được công bố:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Tạo thành công
    ACTIVE --> CONFIRMED: Xác nhận hợp lệ
    ACTIVE --> CANCELLED: Hủy hợp lệ
    ACTIVE --> EXPIRED: Quá hạn mà chưa xác nhận/hủy
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Các trạng thái và chuyển trạng thái ở đây chỉ mang tính minh họa. Hợp đồng cần quy định rõ: sau khi `EXPIRED` có được `CONFIRMED` nữa không, gọi `CANCELLED` nhiều lần có gây lỗi không, và khi hệ thống xử lý hết hạn trễ thì kết quả quan sát được được xác định thế nào. Với một API bất đồng bộ, còn cần nêu khi nào xử lý hoàn tất, làm sao truy vấn tiến độ và những trạng thái trung gian nào có thể xuất hiện. Chỉ riêng schema của trường `status` không trả lời đủ các câu hỏi đó.

## 5. Ba lớp cùng tạo nên một hợp đồng đáng tin cậy

Có thể hình dung luồng kiểm tra như sau:

```mermaid
flowchart TD
    R["Request từ consumer"] --> S{"Cú pháp hợp lệ?"}
    S -- Không --> E400["4xx: mô tả lỗi đầu vào"]
    S -- Có --> M{"Ngữ nghĩa và điều kiện nghiệp vụ hợp lệ?"}
    M -- Không --> E4xx["4xx thích hợp: quyền, không tồn tại, xung đột..."]
    M -- Có --> B["Thực hiện hành vi đã cam kết"]
    B --> O["Response + trạng thái nhất quán với hợp đồng"]
```

Đây là cách **phân tích trách nhiệm**, không nhất thiết phản ánh thứ tự kiểm tra nội bộ ở mọi máy chủ. Ví dụ, dịch vụ có thể xác thực trước khi đọc toàn bộ request; điều đó không làm thay đổi yêu cầu phải trả phản hồi phù hợp với hợp đồng công khai.

| Kiểu vi phạm | Ví dụ | Hậu quả phía gọi |
| --- | --- | --- |
| **Cú pháp** | API trả `reservedQuantity` là chuỗi thay vì số nguyên. | Bộ giải mã hoặc validator thất bại. |
| **Ngữ nghĩa** | API trả số lượng theo thùng thay vì đơn vị sản phẩm. | Client tính sai số lượng dù parse thành công. |
| **Hành vi** | API xử lý cùng khóa chống trùng thành hai lượt giữ hàng. | Đặt giữ trùng, sai tồn kho hoặc sai đơn hàng. |
| **Hành vi vận hành đã cam kết** | API từng công bố tối đa 15 giây trễ dữ liệu nhưng trả số liệu cũ hơn giới hạn đó. | Client đưa quyết định dựa vào dữ liệu không đúng độ tươi đã thỏa thuận. |

## 6. Hợp đồng giao tiếp phải tính tới HTTP, bảo mật và vận hành

Một API không chỉ trao đổi đối tượng JSON. Bên tiêu thụ còn cần biết cách gọi an toàn, xử lý lỗi mạng, và dùng dịch vụ trong giới hạn có thể đáp ứng.

### 6.1. HTTP tạo ra các kỳ vọng có sẵn

- `GET` có ngữ nghĩa đọc an toàn và idempotent; điều này **không bảo đảm** hai phản hồi ở hai thời điểm có cùng dữ liệu, vì trạng thái hệ thống có thể đổi.
- `PUT` và `DELETE` được định nghĩa là idempotent về tác động dự kiến, dù mã trạng thái hoặc phần thân trả về sau các lần gọi có thể khác nhau.
- `POST` không mặc nhiên idempotent; nếu cần retry an toàn cho thao tác tạo tài nguyên, thiết kế thêm cơ chế phù hợp và công bố rõ.
- `200`, `201`, `202`, `204` mang các ngữ nghĩa khác nhau: thành công có nội dung, tạo tài nguyên, tiếp nhận xử lý nhưng chưa hoàn tất, hoặc thành công không có phần thân. Không nên tùy tiện thay thế chúng nếu bên gọi đang dựa vào sự khác biệt đó.
- `400`, `401`, `403`, `404`, `409`, `429`, `503` phản ánh nhóm nguyên nhân khác nhau. Mã lỗi nghiệp vụ nên cung cấp chi tiết bổ sung ổn định để client lựa chọn cách xử lý.

### 6.2. Bảo mật là một phần của hành vi được phép

Hợp đồng cần xác định cơ chế xác thực, phạm vi quyền và khả năng nhìn thấy tài nguyên. Ví dụ, cùng một request hợp lệ về cú pháp có thể được phép với kho `HCM-01` nhưng bị từ chối với kho khác. **Server phải thực thi kiểm tra quyền**, kể cả khi client đã ẩn nút thao tác. Bên tiêu thụ không được suy diễn có quyền truy cập chỉ vì biết URL hoặc mã định danh tài nguyên.

Những thông tin như access token, dữ liệu cá nhân hoặc chi tiết nội bộ không nên xuất hiện trong thông báo lỗi có thể chia sẻ công khai. Khi cần truy vết, dùng `requestId` hoặc mã tương quan và cơ chế logging phù hợp.

### 6.3. Độ tin cậy, độ trễ và giới hạn phải có phạm vi rõ

Đôi khi hợp đồng nêu **rate limit**, kích thước payload tối đa, phân trang, độ tươi dữ liệu, timeout và khả năng retry. Chỉ tiêu độ trễ hoặc tính sẵn sàng cần kèm cách đo và phạm vi áp dụng nếu được xem là cam kết; một câu như “API rất nhanh” không đủ để client thiết kế hệ thống.

Khi gặp `429` hoặc `503`, bên gọi nên tôn trọng `Retry-After` nếu có và áp dụng backoff, giới hạn retry, timeout. Nhưng timeout hay lỗi mạng **không chứng minh server chưa xử lý request**; đặc biệt với thao tác ghi, cần dựa vào tính idempotent được công bố hoặc cơ chế đối chiếu trạng thái để tránh tác dụng phụ lặp.

## 7. Thay đổi gì làm phá vỡ hợp đồng?

**Tương thích ngược** trong API nghĩa là các client đang tuân thủ hợp đồng cũ vẫn có thể hoạt động đúng với phiên bản mới trong phạm vi bảo đảm trước đó. Phải đánh giá ở cả ba lớp, không chỉ so sánh hai tệp schema.

| Thay đổi | Lớp bị ảnh hưởng | Rủi ro tương thích |
| --- | --- | --- |
| Đổi `quantity` từ `integer` sang `string` | Cú pháp | Client đọc/kiểm tra kiểu cũ có thể thất bại. |
| Xóa `orderId` khỏi phản hồi bắt buộc | Cú pháp | Client phụ thuộc trường này không còn dữ liệu để đối chiếu. |
| Giữ `quantity` là số nhưng chuyển từ **sản phẩm** sang **thùng** | Ngữ nghĩa | Client parse được nhưng đặt sai lượng hàng. |
| Đổi `409 INSUFFICIENT_STOCK` thành `200` với `status: FAILED` mà không thông báo | Ngữ nghĩa và hành vi | Client cũ hiểu nhầm thất bại thành thành công. |
| Thay cơ chế giữ hàng từ nguyên tử sang xử lý cuối cùng có thể bán vượt tồn | Hành vi | Phá vỡ bất biến đã công bố ngay cả khi response không đổi. |
| Rút thời hạn khóa chống trùng từ 24 giờ còn 1 phút | Hành vi | Client retry sau 1 phút có thể tạo thao tác trùng. |
| Đổi cơ sở dữ liệu nhưng giữ chính xác các cam kết quan sát được | Triển khai nội bộ | Thường tương thích với bên gọi. |
| Thêm một trường **tùy chọn** vào response | Cú pháp mở rộng | Thường tương thích nếu hợp đồng cho phép consumer bỏ qua trường lạ; client kiểm tra quá chặt vẫn có thể bị ảnh hưởng. |

Đối với thay đổi không tương thích, có thể phát hành phiên bản mới, hỗ trợ song song theo một thời hạn, cung cấp hướng dẫn chuyển đổi và kiểm thử với bên tiêu thụ. **Thêm `/v2` không tự làm thay đổi an toàn**; cần ghi rõ những cam kết nào thay đổi, client nào bị ảnh hưởng và khi nào phiên bản cũ kết thúc hỗ trợ.

## 8. Biến hợp đồng thành những phép kiểm tra cụ thể

Kiểm thử hợp đồng không nên chỉ so khớp JSON với một ví dụ thành công. Với API giữ hàng, có thể lập ma trận sau:

| Kiểm thử | Lớp bảo vệ | Kỳ vọng |
| --- | --- | --- |
| Thiếu `sku`, `quantity` là chuỗi hoặc JSON sai định dạng | Cú pháp | Nhận `400 INVALID_REQUEST`, không tạo lượt giữ. |
| `quantity = 3` trong phản hồi | Ngữ nghĩa | Hệ thống hiểu và lưu **3 sản phẩm đơn lẻ**, không phải 3 thùng. |
| Kho có 5 sản phẩm, giữ 3 thành công | Hành vi | Tạo một lượt giữ; tồn khả dụng giảm theo đúng quy tắc. |
| Kho có 2 sản phẩm, yêu cầu giữ 3 | Ngữ nghĩa + hành vi | `409 INSUFFICIENT_STOCK`; không có lượt giữ mới. |
| Hai client đồng thời yêu cầu giữ toàn bộ 3 sản phẩm đang có | Hành vi | Không xảy ra phân bổ quá 3 sản phẩm theo bất biến đã công bố. |
| Sau khi tạo thành công nhưng mất phản hồi, gửi lại cùng payload và key trong 24 giờ | Hành vi | Không tạo thêm lượt giữ; nhận lại kết quả tạo ban đầu. |
| Dùng lại key với payload khác | Cú pháp hợp lệ; ngữ nghĩa + hành vi không hợp lệ | `409 IDEMPOTENCY_KEY_CONFLICT`. |
| Token không có quyền với kho chỉ định | Bảo mật + hành vi | `403`; không có tác dụng phụ. |
| Lượt giữ đã hết hạn rồi gọi xác nhận | Trạng thái + hành vi | Theo quy tắc chuyển trạng thái đã công bố; không âm thầm xác nhận lượt giữ hết hiệu lực. |

Ba cấp kiểm tra thường bổ sung cho nhau:

1. **Kiểm tra cấu trúc:** xác nhận request/response phù hợp OpenAPI/schema, header và mã trạng thái được hỗ trợ.
2. **Kiểm tra ví dụ nghiệp vụ:** xác nhận ý nghĩa và kết quả với dữ liệu biết trước, trường hợp biên, đơn vị đo, quyền và lỗi nghiệp vụ.
3. **Kiểm tra chuỗi tương tác:** kiểm tra retry, concurrency, timeout, chuyển trạng thái, idempotency, dữ liệu trễ và những điều kiện vượt ngoài một request đơn lẻ.

Phía cung cấp có thể chạy kiểm thử hợp đồng trong pipeline trước khi triển khai; phía tiêu thụ có thể lưu các kỳ vọng quan trọng và thực hiện kiểm thử tích hợp hoặc consumer-driven contract tests. Chúng là công cụ phát hiện sai khác sớm, nhưng không thể thay thế việc thống nhất những quy tắc chưa được ghi rõ.

## 9. Cách viết một hợp đồng đủ rõ để người khác dựa vào

Khi chuẩn bị công bố một endpoint cho hệ thống khác, hãy diễn đạt bằng ngôn ngữ có thể kiểm tra:

1. **Định danh thao tác.** Công bố phương thức HTTP, URL, định dạng yêu cầu/phản hồi và điều kiện xác thực.
2. **Định nghĩa dữ liệu.** Nêu từng trường bắt buộc, kiểu dữ liệu, miền giá trị, đơn vị đo, quy tắc làm tròn, ý nghĩa `null` và thời điểm dữ liệu có hiệu lực nếu liên quan.
3. **Quy định điều kiện và kết quả.** Mô tả khi nào thao tác thành công, điều kiện từ chối, ý nghĩa mã HTTP/mã lỗi và những tác động lên trạng thái hệ thống.
4. **Mô tả trường hợp khó.** Làm rõ yêu cầu đồng thời, retry, timeout, khóa chống trùng, chuyển trạng thái, tính nhất quán và độ tươi dữ liệu khi chúng có ảnh hưởng nghiệp vụ.
5. **Công bố ranh giới vận hành.** Xác thực, phân quyền, giới hạn tải, phân trang, SLA/SLO nếu có thỏa thuận, tương thích và chính sách phiên bản.
6. **Chứng minh bằng ví dụ và kiểm thử.** Có request/response thành công, lỗi, trường hợp biên và những kiểm thử hành vi để cả bên cung cấp lẫn bên gọi xác nhận cùng một cách hiểu.

Một cách kiểm tra câu chữ hữu ích là hỏi: *“Nếu thay hẳn database và ngôn ngữ lập trình phía máy chủ, bên tiêu thụ có thể dựa vào phát biểu này để tiếp tục hoạt động đúng không?”* Nếu có, đó nhiều khả năng là một cam kết quan sát được cần ghi trong hợp đồng. Nếu chỉ nói đến cách lưu bảng hay chia thread bên trong mà client không được bảo đảm, đó thường là chi tiết triển khai.

## 10. Câu hỏi tự kiểm tra

**Tình huống 1.** API vẫn trả `200` và trường `price` kiểu số, nhưng trước đây giá là VND còn bây giờ là USD. Đây là lỗi lớp nào? **Ngữ nghĩa**: kiểu dữ liệu và HTTP có thể vẫn đúng, nhưng đơn vị tiền tệ thay đổi làm sai cách sử dụng dữ liệu.

**Tình huống 2.** API bắt buộc thêm header mới mà client cũ không có. Đây là thay đổi gì? Chủ yếu là thay đổi **hợp đồng cú pháp/điều kiện gọi**, có thể gây phá vỡ tương thích vì yêu cầu cũ không còn được chấp nhận.

**Tình huống 3.** Hai request giữ cùng 3 sản phẩm, kho chỉ có 3, nhưng cả hai đều nhận `201`. Lỗi nào quan trọng nhất? **Hành vi**: hệ thống không giữ bất biến về tồn kho và xử lý đồng thời như cam kết.

**Tình huống 4.** Client gửi `POST` rồi gặp timeout. Có thể kết luận yêu cầu không được thực thi và gửi lại vô điều kiện không? **Không.** Timeout chỉ cho biết client không nhận phản hồi đúng hạn. Phải xem hợp đồng idempotency hoặc cơ chế tra cứu trạng thái trước khi quyết định thử lại.

**Tình huống 5.** API thêm trường response mới trong khi không thay đổi trường cũ. Có chắc tương thích ngược không? **Không chắc.** Cần biết hợp đồng cũ có cho phép trường mở rộng và các client có bỏ qua trường không biết hay không.

Một API thực sự có thể được sử dụng làm **hợp đồng giao tiếp giữa các hệ thống** khi bên gọi biết rõ **gửi gì** (cú pháp), **hiểu kết quả thế nào** (ngữ nghĩa) và **được quyền trông đợi điều gì theo trạng thái, thời gian và lỗi** (hành vi). Phần triển khai có thể thay đổi, nhưng những cam kết đã công bố phải được giữ hoặc được chuyển đổi có kiểm soát khi phát hành hợp đồng mới.
