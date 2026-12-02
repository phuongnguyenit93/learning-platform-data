# Phân biệt kiểm tra tại biên API với bảo vệ bất biến trong nghiệp vụ

## 1. Một request hợp lệ vẫn có thể gây trạng thái nghiệp vụ sai

Giả sử kho có **10 sản phẩm có thể bán**. Hai khách hàng cùng gửi yêu cầu giữ **7 sản phẩm**:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: reserve-customer-a-001

{
  "sku": "SKU-42",
  "quantity": 7
}
~~~

Cả hai request đều có thể vượt qua những kiểm tra rất hợp lý ở biên API:

- Header **Content-Type** là **application/json** được hỗ trợ.
- Body có JSON đúng cú pháp.
- **sku** là chuỗi không rỗng.
- **quantity** là số nguyên lớn hơn 0 và không vượt giới hạn một request.
- Caller đã xác thực và có quyền yêu cầu giữ tồn kho của kho tương ứng.

Nếu mỗi request đọc tồn kho **10**, kiểm tra **10 >= 7** rồi ghi trừ **7** mà không có cơ chế đồng bộ, cả hai đều có thể tưởng mình thành công. Kết quả có thể là **14 sản phẩm được hứa giữ trong khi chỉ có 10**. Một hệ thống cũng có thể bị **lost update** khi hai giao dịch cùng ghi đè số lượng còn lại từ 10 xuống 3, khiến dữ liệu tồn kho trông không âm nhưng các phiếu giữ hàng vẫn vượt 10.

**Vấn đề không nằm ở cú pháp hay kiểu dữ liệu của request.** Vấn đề là điều kiện nghiệp vụ **không được phép giữ vượt lượng có thể bán** phải được bảo vệ ở **thời điểm thay đổi trạng thái thật**, kể cả khi nhiều request đồng thời, có retry hoặc một hệ thống nội bộ gọi trực tiếp nghiệp vụ.

Đây là sự khác biệt cốt lõi:

- **Kiểm tra tại biên API (API boundary validation):** xác định yêu cầu đi vào có đúng định dạng, cấu trúc, ràng buộc đầu vào, điều kiện truy cập và các quy ước của hợp đồng hay không.
- **Bảo vệ bất biến nghiệp vụ (business invariant enforcement):** bảo đảm **mọi thay đổi trạng thái được chấp nhận** đều giữ được những điều kiện luôn phải đúng của miền nghiệp vụ, tại ranh giới ghi dữ liệu/commit phù hợp.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là hợp đồng giao tiếp giữa các hệ thống. Kiểm tra đầu vào và bất biến phải được thiết kế cùng nhau để request-response có ngữ nghĩa rõ, lỗi hữu ích, dữ liệu đúng dưới tải, thao tác cập nhật an toàn, xử lý retry đáng tin cậy và giữ tương thích giữa các phiên bản.

**Sau bài học, người học sẽ có thể:**

1. Phân biệt kiểm tra cú pháp, schema, authorization, quy tắc ứng dụng và bất biến nghiệp vụ.
2. Chỉ ra nơi phải thực thi một quy tắc: biên API, domain service, database, hoặc cơ chế phối hợp nhiều dịch vụ.
3. Giải thích vì sao kiểm tra rồi mới ghi (**check-then-act**) có thể thất bại khi có cạnh tranh đồng thời.
4. Dùng transaction, atomic conditional update, uniqueness, optimistic concurrency và idempotency để giữ trạng thái đúng.
5. Thiết kế HTTP error contract để client phân biệt **đầu vào sai**, **xung đột hiện trạng**, **mất quyền** và **kết quả chưa xác định**.
6. Kiểm thử tính đúng đắn của bất biến qua request đồng thời, retry, sự cố downstream và nhiều kênh ghi dữ liệu.

## 2. Định nghĩa “hợp lệ” theo các lớp khác nhau

Câu “request này có hợp lệ không?” có thể mang ít nhất năm ý nghĩa.

| Lớp | Câu hỏi | Ví dụ | Nơi kiểm tra điển hình |
| --- | --- | --- | --- |
| **Giao thức và media type** | Có hiểu được thông điệp HTTP/content không? | Content-Type không hỗ trợ, JSON hỏng | Gateway, HTTP parser, body parser |
| **Cấu trúc/schema** | Có đúng kiểu, required, giới hạn tĩnh không? | quantity là string, sku thiếu, số âm | API boundary, validator/schema |
| **Xác thực và phân quyền** | Ai gọi; người đó có quyền trên tài nguyên này không? | Client thuộc tenant khác | Gateway và service kiểm tra quyền |
| **Quy tắc ứng dụng/domain** | Dữ liệu có ý nghĩa và thao tác được phép ở trạng thái hiện tại không? | Không thể hủy đơn đã giao | Application/domain layer |
| **Bất biến khi commit** | Sau các thay đổi đồng thời, trạng thái được lưu có còn đúng không? | Tồn kho không âm; externalOrderId duy nhất | Transaction/aggregate/database/protocol phân tán |

Bảng mô tả **trách nhiệm**, không phải năm tầng hoàn toàn độc lập. Ví dụ **quantity > 0** vừa có thể thể hiện bằng JSON Schema để báo lỗi sớm, vừa là điều kiện đầu vào của domain command. Nếu domain được gọi qua queue hoặc batch mà bỏ qua HTTP, nó vẫn phải không cho phép **Reserve(quantity = -1)** làm tăng tồn kho.

### 2.1. Kiểm tra tại biên API bảo vệ hợp đồng đầu vào

Biên API biết được những điều liên quan tới request:

- HTTP method, URI, query, header và **Content-Type**.
- Body có parse được không và có đúng **JSON Schema/OpenAPI** không.
- Field có hiện diện không, đúng kiểu không, giá trị có nằm trong một miền tĩnh không.
- Client có credential/tenant context hợp lệ và có quyền thực hiện thao tác hay không.
- Request quá lớn, quá sâu hoặc vượt quota hay không.

Những kiểm tra này cho **phản hồi sớm, rõ ràng và hiệu quả**. Nhưng chúng không thể bảo đảm kết quả cuối chỉ từ một bản dữ liệu đọc trước đó.

### 2.2. Bất biến là điều kiện phải luôn đúng của trạng thái hợp lệ

Ví dụ bất biến trong hệ thống đơn hàng:

- **Không có phiếu giữ tồn kho hoạt động vượt số lượng thực sự có thể bán**, theo mô hình tồn kho được công bố.
- **Mỗi (tenantId, externalOrderId) ánh xạ tối đa một đơn logic** nếu hợp đồng tuyên bố tính duy nhất đó.
- **Không chuyển đơn đã giao thành chưa thanh toán** qua một lệnh cập nhật không hợp lệ.
- **Tổng số tiền được tính từ các dòng hàng, thuế và giảm giá theo công thức nghiệp vụ**, không lấy số tiền do client tùy ý tự khai.
- **Số dư khả dụng không nhỏ hơn ngưỡng cho phép** trong các thao tác ghi sổ.
- **Phiếu hoàn tiền không vượt số tiền còn được phép hoàn**, kể cả có nhiều yêu cầu hoàn đồng thời.

Bất biến phụ thuộc **trạng thái hiện tại và thao tác thay đổi trạng thái**. Chúng phải được giữ đúng ngay cả khi dữ liệu đến qua REST API, worker, webhook, message queue, công cụ quản trị hoặc tác vụ định kỳ.

### 2.3. Không đồng nghĩa “business rule” nào cũng là bất biến

Một quy tắc như “không nhận coupon sau 23:59” có thể quyết định một command được phép hay không. Một quy tắc như “tổng số giữ hàng không vượt số lượng có thể bán” là điều kiện phải giữ cho trạng thái hợp lệ. Cả hai thuộc logic nghiệp vụ, nhưng **bất biến** đặc biệt nhấn mạnh tính đúng đắn **sau các chuyển trạng thái**, bao gồm đồng thời và khôi phục.

Trong thực tế, ranh giới không nhất thiết cứng nhắc. Điều quan trọng là mỗi quy tắc có **nơi bảo vệ có thẩm quyền**, không chỉ tồn tại như một lời nhắc trong controller.

## 3. Phân biệt kiểm tra sớm với nơi bảo đảm cuối cùng

Một kiến trúc nhiều lớp thường đi theo luồng:

~~~mermaid
flowchart TD
    C["Caller / SDK"] --> G["Gateway: framing, rate limit, auth sơ bộ"]
    G --> P["API: parse, schema, quyền theo resource"]
    P --> A["Application service: điều phối use case"]
    A --> D["Domain: điều kiện chuyển trạng thái / invariant"]
    D --> T["Transaction và dữ liệu có thẩm quyền"]
    T --> E["Outbox / downstream theo hợp đồng"]
    E --> R["Response hoặc operation status"]
~~~

| Thành phần | Kiểm tra/phòng vệ chính | Điều không thể bảo đảm một mình |
| --- | --- | --- |
| **Client** | Validation giao diện, hướng dẫn sửa input sớm | Dữ liệu server hiện tại hoặc quyền cuối cùng |
| **Gateway** | Giới hạn byte, TLS, auth, quota, routing | Bất biến về tồn kho, trạng thái đơn |
| **HTTP controller** | Parse, Content-Type, schema, map lỗi | Đồng thời/atomicity hoặc consistency xuyên dịch vụ |
| **Application service** | Xác định use case, orchestration, tenant scope | Kết quả commit nếu không có transaction/coordination |
| **Domain layer** | Quy tắc và chuyển trạng thái hợp lệ | Chống race khi nhiều tiến trình cùng đọc/ghi nếu persistence không bảo vệ |
| **Database/transaction** | Constraint, locking, atomic update, commit | Mọi bất biến xuyên nhiều DB độc lập |
| **Worker/downstream** | Dedup, local invariant, state machine, retry | Chứng minh client ngoài cùng đã nhận response |

**Kiểm tra cùng một quy tắc ở nhiều lớp có thể hợp lý**, miễn có mục đích khác nhau:

- API kiểm tra **quantity >= 1** để trả lỗi trường ngay.
- Domain không thực hiện lệnh Reserve với quantity <= 0 từ bất kỳ kênh nào.
- Persistence dùng constraint thích hợp để dữ liệu bị ghi sai bởi một luồng khác cũng không phá hỏng trạng thái.

Đây không phải lặp lại code một cách máy móc; đó là **phòng vệ theo ranh giới tin cậy và ranh giới giao dịch**.

## 4. Một hợp đồng giữ tồn kho xuyên suốt bài học

Giả sử dịch vụ có tài nguyên **Inventory Reservation**:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-tenant-a-20261127-001

{
  "sku": "SKU-42",
  "quantity": 7,
  "externalOrderId": "partner-a-ord-42"
}
~~~

Hợp đồng đầu vào minh họa:

| Field | Kiểu | Quy tắc input | Liên hệ nghiệp vụ |
| --- | --- | --- | --- |
| **sku** | string | Bắt buộc, không rỗng, giới hạn độ dài | SKU phải thuộc catalog và có thể được giữ |
| **quantity** | integer | Bắt buộc, từ 1 đến 100 mỗi request | Không được giữ quá lượng có thể bán |
| **externalOrderId** | string | Bắt buộc, không rỗng, phạm vi tenant | Một intent tạo reservation có thể cần duy nhất theo khóa này |
| **Idempotency-Key** | HTTP header string | Theo chính sách API; cùng intent dùng cùng key | Chống xử lý trùng khi retry |
| **Tenant** | Từ ngữ cảnh xác thực đáng tin cậy | Không chỉ tin tenantId từ body | Xác định quyền và phạm vi dữ liệu |

**Quantity từ 1 đến 100** có thể được kiểm tra ngay tại biên. Nhưng **availableQuantity >= quantity** phải được xác minh **đúng thời điểm cập nhật nguồn dữ liệu có thẩm quyền**.

### 4.1. Response khi reservation được tạo

~~~http
HTTP/1.1 201 Created
Location: /v1/inventory-reservations/res_42
Content-Type: application/json

{
  "id": "res_42",
  "sku": "SKU-42",
  "quantity": 7,
  "status": "ACTIVE",
  "externalOrderId": "partner-a-ord-42"
}
~~~

201 chỉ có ý nghĩa khi tài nguyên reservation đã được tạo theo cam kết hợp đồng. Nếu API mới **xếp hàng cho worker xử lý**, thường cần trả **202 Accepted** kèm **operationId/statusUrl**, hoặc trả 201 cho một **job resource** thực sự được tạo và nói rõ chưa tạo reservation.

### 4.2. Response khi không đủ tồn kho

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Không thể giữ số lượng yêu cầu",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "requestId": "req-42"
}
~~~

**409** là một lựa chọn khi request hợp lệ về cú pháp/kiểu nhưng xung đột với **trạng thái tồn kho hiện tại**. Một số hệ thống có thể dùng mã khác theo semantics nghiệp vụ; quan trọng là error contract nhất quán và client không hiểu nhầm thành lỗi JSON cần sửa format.

Không mặc định gửi chính xác số hàng của tenant/kho khác trong error body; thông tin tồn kho có thể nhạy cảm.

## 5. Kiểm tra ở biên: kiểu dữ liệu, ràng buộc tĩnh và lỗi sớm

### 5.1. Parse được không, đúng schema không?

Ba request sau có vấn đề khác nhau.

**JSON sai cú pháp:**

~~~http
POST /v1/inventory-reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-42","quantity":7,}
~~~

Một lựa chọn tự nhiên: **400 Bad Request**, vì không parse được JSON.

**Media type không được hỗ trợ:**

~~~http
POST /v1/inventory-reservations HTTP/1.1
Content-Type: text/plain

{"sku":"SKU-42","quantity":7}
~~~

Nếu endpoint chỉ nhận **application/json**, có thể trả **415 Unsupported Media Type**. Body trông như JSON không làm kiểu nội dung khai báo trở thành JSON.

**JSON hợp lệ nhưng sai schema:**

~~~json
{
  "sku": "SKU-42",
  "quantity": "bảy"
}
~~~

Parser JSON đọc được object, nhưng **quantity** sai kiểu. Theo chính sách ví dụ, API dùng **422 Unprocessable Content**. Một API khác có thể chọn 400 cho schema validation; hai lựa chọn cần được công bố, không đổi tùy hứng giữa các endpoint.

### 5.2. Thường nên kiểm tra những gì trước khi vào domain?

- Bắt buộc/có mặt: **sku**, **quantity**, **externalOrderId**.
- Kiểu: quantity là integer thực sự, không phải chuỗi **"7"** hoặc **7.5** nếu hợp đồng không cho phép.
- Ranh giới tĩnh: 1 <= quantity <= 100.
- String: độ dài, tập ký tự, định dạng định danh khi cần.
- Object: field không được phép, cấu trúc array/nested, số phần tử tối đa.
- Nội dung: loại media type, content coding, kích thước byte, mức lồng.
- Header/query: tên/tham số được hỗ trợ, giá trị có thể parse, giới hạn thời gian.
- Tenant context: xác thực caller, quyền truy cập cơ bản, không nhận quyền từ body tự khai.

Các kiểm tra sớm này giảm tải cho domain/database và giúp client biết nên sửa gì. Tuy nhiên, **không đưa toàn bộ dữ liệu nghiệp vụ hiện tại vào một bộ validation chạy trước transaction rồi cho rằng đã bảo vệ bất biến**.

### 5.3. Không tự ép kiểu gây đổi ý nghĩa

Nếu schema yêu cầu integer, server không nên tùy tiện biến:

~~~json
{"quantity": "7"}
~~~

thành integer **7** trừ khi hợp đồng tuyên bố rõ chấp nhận kiểu chuỗi. Lỗi tự ép kiểu có thể nguy hiểm hơn với **"0"**, **null**, **true** hoặc số cực lớn.

Với ID, **"00042"** và **42** có thể khác nhau; ID dạng string phải được giữ nguyên. Với tiền, tránh Number nhị phân khi cần decimal chính xác. Một validator “thuận tiện” nhưng âm thầm sửa input có thể làm client không nhận ra mình đang vi phạm hợp đồng.

## 6. Domain invariant: chuyển trạng thái phải được bảo vệ tại nguồn sự thật

Đặt mô hình tồn kho đơn giản:

~~~text
availableQuantity >= 0
reservedQuantity >= 0
soldQuantity >= 0

Reserve(q):
    q > 0
    availableQuantity >= q
    availableQuantity := availableQuantity - q
    reservedQuantity := reservedQuantity + q
~~~

Các phương trình trên là **mô hình minh họa**, chưa mô tả đủ mọi trạng thái như hàng hỏng, tồn kho an toàn, backorder hoặc tồn kho theo nhiều kho. Nhưng nó làm rõ bất biến: **không thể làm availableQuantity âm bằng một reservation được chấp nhận**.

Nếu controller kiểm tra **quantity >= 1**, nhưng domain service nhận **quantity = -5** từ message queue rồi trừ số âm, hệ thống có thể tăng tồn kho sai. Domain cần bảo vệ tiền điều kiện của command **ở tất cả entry point**.

Nếu controller kiểm tra **availableQuantity >= q** trước, nhưng có hai request cạnh tranh, **điều kiện có thể không còn đúng khi ghi**. Domain và persistence cần bảo vệ được ranh giới này.

### 6.1. “Lúc đọc đúng” không đảm bảo “lúc ghi vẫn đúng”

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant DB as Inventory DB
    A->>DB: SELECT available = 10
    B->>DB: SELECT available = 10
    Note over A,B: Cả hai cùng thấy đủ 7
    A->>DB: Ghi giữ 7
    B->>DB: Ghi giữ 7
    Note over DB: Có nguy cơ oversell hoặc lost update
~~~

Đây là kiểu lỗi **TOCTOU (time-of-check to time-of-use)**: thông tin hợp lệ tại thời điểm kiểm tra không bảo đảm vẫn hợp lệ ở thời điểm dùng.

### 6.2. Thẩm quyền của rule phải được xác định

Nếu **Inventory Service** là nguồn sự thật của lượng có thể bán, **Order API** có thể hỏi tồn kho để **hiển thị gợi ý** trước khi tạo đơn, nhưng không thể biến kết quả đọc đó thành cam kết giữ hàng. Chỉ thao tác reserve được Inventory Service thực thi nguyên tử theo hợp đồng mới có thể đưa ra xác nhận có thẩm quyền.

Tương tự, việc kiểm tra giá ở client để hiển thị không cho phép client tự tuyên bố tổng tiền có hiệu lực. **Pricing/Order domain** phải tái tính và bảo vệ quy tắc tính giá tại thời điểm nghiệp vụ thích hợp.

## 7. Phương pháp bảo vệ bất biến trong một database

Khi dữ liệu có thể thay đổi đồng thời, không nên viết logic kiểu:

~~~text
available = SELECT available_quantity FROM inventory WHERE sku = ?
if available >= requested:
    UPDATE inventory SET available_quantity = available - requested
    INSERT reservation
~~~

Nếu nhiều transaction cùng đọc rồi ghi, kiểm tra trong code có thể bị vượt qua. Cần chọn một cơ chế đồng bộ phù hợp với database và miền dữ liệu.

### 7.1. Cập nhật có điều kiện nguyên tử

Với database quan hệ hỗ trợ tính nguyên tử của câu lệnh và transaction phù hợp, có thể cập nhật có điều kiện:

~~~sql
-- PostgreSQL-style SQL, chạy bên trong transaction.
UPDATE inventory
SET available_quantity = available_quantity - :requested,
    reserved_quantity = reserved_quantity + :requested
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available_quantity >= :requested
RETURNING sku, available_quantity, reserved_quantity;
~~~

**Ý nghĩa:** chỉ trừ số lượng khi điều kiện còn đúng tại thời điểm thực thi cập nhật. Nếu không có row được trả về, có thể SKU không tồn tại, không thuộc tenant hoặc không đủ tồn kho; service cần phân biệt với quyền và trạng thái nghiệp vụ theo cách không làm rò rỉ dữ liệu.

Điểm quan trọng là **check và mutation diễn ra trong cùng thao tác có bảo vệ concurrency**, không phải hai bước đọc/ghi độc lập trên dữ liệu cũ. Cơ chế khóa hàng và mức cô lập của database ảnh hưởng chi tiết triển khai; cần kiểm chứng theo hệ quản trị cụ thể.

### 7.2. Giữ các ghi liên quan trong cùng transaction

Một reservation gồm cả **giảm tồn kho** và **ghi bản ghi reservation**. Không thể gọi là hoàn tất nếu một việc đã commit còn việc kia chưa, trừ khi hợp đồng chủ động cho phép trạng thái trung gian và có phục hồi.

Ví dụ mức khái niệm:

~~~text
BEGIN TRANSACTION

1. Nhận diện idempotency key / operation key, xử lý cạnh tranh cùng key.
2. Atomic conditional UPDATE inventory.
3. Nếu không cập nhật được: ROLLBACK, phân loại thiếu tồn kho hoặc lý do khác.
4. INSERT inventory_reservation(status=ACTIVE).
5. INSERT outbox_event nếu cần thông báo downstream.
6. Ghi kết quả của operation để các lần retry đối soát.
7. COMMIT.

Trả 201 sau khi commit thành công theo contract.
~~~

Các bước phải được cài bằng **transaction, unique constraints và cơ chế đồng bộ đúng với database**. Việc “đọc key trước” rồi tự tin rằng key chưa tồn tại vẫn có thể race; xem phần idempotency bên dưới.

Nếu transaction thất bại giữa chừng, rollback phải trả các thay đổi cục bộ về trạng thái nhất quán. **Không bao gồm tác dụng phụ ở dịch vụ độc lập khác** vào một transaction cục bộ trừ khi đã triển khai cơ chế phối hợp giao dịch phù hợp.

### 7.3. Database constraints là lớp bảo vệ cuối cho những rule phù hợp

Ví dụ DDL minh họa:

~~~sql
-- Cú pháp minh họa theo PostgreSQL.
CREATE TABLE inventory (
  tenant_id text NOT NULL,
  sku text NOT NULL,
  available_quantity bigint NOT NULL DEFAULT 0,
  reserved_quantity bigint NOT NULL DEFAULT 0,
  PRIMARY KEY (tenant_id, sku),
  CHECK (available_quantity >= 0),
  CHECK (reserved_quantity >= 0)
);

CREATE TABLE inventory_reservation (
  id text PRIMARY KEY,
  tenant_id text NOT NULL,
  external_order_id text NOT NULL,
  sku text NOT NULL,
  quantity bigint NOT NULL,
  status text NOT NULL,
  CHECK (quantity > 0),
  UNIQUE (tenant_id, external_order_id)
);
~~~

Các **CHECK** và **UNIQUE** giúp bảo vệ những điều kiện cục bộ ngay cả khi một luồng ghi khác đi qua ORM/controller. Nhưng:

- **CHECK (available_quantity >= 0)** không tự chứng minh tổng reservation, số đã bán và tồn kho vật lý khớp nhau.
- **UNIQUE** chỉ bảo vệ tính duy nhất theo những cột và semantics đã khai báo. Nếu một externalOrderId được phép có nhiều lần giữ hàng thì constraint phải thiết kế khác.
- **FOREIGN KEY**, nếu phù hợp, giúp bảo vệ quan hệ tham chiếu nhưng không thay phân quyền tenant.
- Database constraints không thể tự áp đầy đủ những bất biến trải qua nhiều dịch vụ/broker riêng biệt.

**Domain rule diễn đạt ngữ nghĩa; transaction và constraint bảo vệ tính đúng đắn trước race và đường ghi khác.** Cả hai cần được thiết kế phù hợp nhau.

## 8. Optimistic concurrency: version, ETag và cập nhật có điều kiện

Không phải mọi cập nhật đều là giữ tồn kho. Với đơn hàng hoặc cấu hình, vấn đề thường gặp là **lost update**: hai người đọc cùng phiên bản, rồi người sau vô tình ghi đè thay đổi của người trước.

### 8.1. Ví dụ đọc và cập nhật một đơn hàng

Client A đọc:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

Server trả:

~~~http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "CREATED",
  "note": "Giao giờ hành chính"
}
~~~

A cập nhật bằng một request có điều kiện:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"note":"Giao buổi sáng"}
~~~

Nếu phiên bản tài nguyên đã đổi trước khi A cập nhật, **If-Match** không còn khớp và server có thể trả **412 Precondition Failed**.

### 8.2. Điều kiện phải được áp dụng trong cùng ranh giới cập nhật

Một phương án persistence có version:

~~~sql
UPDATE orders
SET note = :note,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND version = :expected_version
RETURNING id, version;
~~~

Nếu **0 row được cập nhật**, phải phân biệt tài nguyên không tồn tại/không có quyền với version đã đổi theo chính sách bảo mật; không tự kết luận một lý do duy nhất từ số row.

Việc controller **GET version rồi UPDATE không có điều kiện** vẫn có thể lost update. **Version check phải gắn với mutation có bảo vệ concurrency**. ETag ở tầng HTTP cần được ánh xạ chính xác sang điều kiện cập nhật của representation tương ứng; nó không nhất thiết phải là chuỗi **order-v7** như trong ví dụ.

### 8.3. Phân biệt 412, 409 và 422

| Tình huống | Lỗi phù hợp thường gặp |
| --- | --- |
| **If-Match** được gửi nhưng không khớp validator hiện tại | **412 Precondition Failed** |
| Service yêu cầu mọi cập nhật phải có điều kiện nhưng request thiếu | Có thể **428 Precondition Required** |
| Chuyển trạng thái **SHIPPED → DRAFT** bị cấm | Cân nhắc **409 Conflict** hoặc lỗi domain theo hợp đồng |
| Body cập nhật có **quantity = -3** | **422** hoặc **400** theo chính sách validation |
| Content-Type của PATCH không được hỗ trợ | **415 Unsupported Media Type** |

**Đừng biến mọi xung đột thành 422**. Một payload có thể hoàn toàn hợp lệ nhưng không còn áp dụng được vì trạng thái tài nguyên đã thay đổi.

### 8.4. Version của một tài nguyên không bảo vệ mọi bất biến

If-Match trên **Order** có thể bảo vệ việc ghi đè trường của đơn, nhưng không tự bảo vệ tồn kho dùng chung bởi nhiều đơn. Nếu invariant liên quan **Inventory** hoặc một tập nhiều row, cần concurrency control ở đúng nguồn dữ liệu/aggregate, không chỉ ETag của một Order.

## 9. Bất biến là quy tắc chuyển trạng thái, không chỉ kiểm tra trường

Một command hợp lệ về schema vẫn có thể không được phép trong trạng thái hiện tại.

Ví dụ trạng thái đơn hàng:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm
    DRAFT --> CANCELLED: cancel
    CONFIRMED --> PAID: recordPayment
    CONFIRMED --> CANCELLED: cancel nếu được phép
    PAID --> SHIPPED: ship
    PAID --> REFUND_PENDING: requestRefund
    REFUND_PENDING --> REFUNDED: refundSucceeded
    SHIPPED --> DELIVERED: markDelivered
~~~

Sơ đồ là **một mô hình nghiệp vụ ví dụ**, không phải state machine bắt buộc của mọi hệ thống. Một đơn đã **DELIVERED** có thể không được phép quay về **DRAFT** chỉ qua PATCH:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/json

{"status":"DRAFT"}
~~~

Dù JSON đúng và **DRAFT** nằm trong enum, **chuyển trạng thái có thể bị cấm**.

### 9.1. Controller không nên cho cập nhật tự do state machine

Cách xử lý rủi ro:

~~~text
order.status = request.status
repository.save(order)
~~~

Cách tổ chức tốt hơn ở mức ý tưởng:

~~~text
command = ConfirmOrder(orderId, actor, expectedVersion)
order = repository.loadForUpdate(command.orderId)

order.confirm(actor):
    require currentStatus == DRAFT
    require requiredBusinessDataIsComplete
    transition DRAFT -> CONFIRMED

repository.saveAtomically(order, expectedVersion)
~~~

Domain là nơi diễn đạt quy tắc và thông điệp nghiệp vụ. Persistence chịu trách nhiệm đảm bảo command không bị cạnh tranh đồng thời làm vô hiệu điều kiện đã kiểm tra. Nếu một action cần cập nhật nhiều aggregate, phải xác định transaction boundary và cơ chế phối hợp đúng.

### 9.2. Trường hợp tự mâu thuẫn giữa các field

Một đơn có thể có các cờ/field:

~~~json
{
  "status": "CANCELLED",
  "shippedAt": "2026-11-27T10:00:00Z",
  "paidAmountMinorUnits": "0"
}
~~~

Mỗi field có thể đúng kiểu riêng, nhưng tổ hợp này có thể vi phạm nghiệp vụ theo policy. Kiểm tra schema không đủ nếu các field tương tác.

Không phải tổ hợp trên luôn sai: một đơn có thể đã gửi hàng rồi bị hoàn trả và chuyển trạng thái khác. **Domain phải định nghĩa chính xác** điều kiện hợp lệ, không chỉ dựa vào trực giác từ tên trường.

## 10. Kiểm tra input tại thời điểm cập nhật: missing, null, rỗng và giá trị 0

Với cập nhật một phần, việc “trường có hợp lệ không?” còn phụ thuộc **ý nghĩa sự hiện diện của trường**.

Giả sử Order có **note**:

~~~json
{}
~~~

~~~json
{"note": null}
~~~

~~~json
{"note": ""}
~~~

Ba body này đều là JSON đúng cú pháp, nhưng có thể diễn đạt ba ý định khác nhau.

### 10.1. JSON Merge Patch và JSON Patch có quy tắc khác nhau

Với **application/merge-patch+json** theo RFC 7396, một member **null** là chỉ thị loại bỏ member trong đối tượng đích. Do đó:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json

{"note":null}
~~~

thường có nghĩa **xóa member note** trong biểu diễn được merge, không đơn thuần “đặt giá trị note thành null” theo một kiểu domain tùy ý.

Với **application/json-patch+json** theo RFC 6902, hành động được diễn đạt rõ:

~~~json
[
  {"op":"remove","path":"/note"}
]
~~~

hoặc:

~~~json
[
  {"op":"replace","path":"/note","value":null}
]
~~~

Ý nghĩa của **null** trong thao tác replace có thể khác remove nếu schema/domain cho phép giá trị null.

**Do đó, bộ validation phải biết media type của PATCH**, không chỉ validate DTO giống POST. Một API tự định nghĩa PATCH dạng JSON khác hai media type này phải công bố semantics rõ, không mượn tên JSON Merge Patch rồi xử lý sai chuẩn.

### 10.2. Giá trị không đồng nghĩa với ý định

~~~json
{"quantity": 0}
~~~

Có thể sai đối với **Reserve(quantity)** vì lệnh giữ 0 sản phẩm vô nghĩa; nhưng 0 có thể hợp lệ khi đặt **newStockThreshold = 0** trong một thao tác cấu hình. Không dùng quy tắc validation toàn cục kiểu “mọi số phải > 0” cho tất cả field cùng tên/hình dạng.

~~~json
{"isEnabled": false}
~~~

Giá trị false là boolean hợp lệ, không phải thiếu input. Validator sử dụng kiểm tra “falsy → missing” có thể loại nhầm false và 0, gây lỗi dữ liệu.

## 11. Ranh giới tin cậy: xác thực, phân quyền và nguồn dữ liệu đáng tin cậy

Một request có schema đúng vẫn có thể đến từ chủ thể không có quyền.

~~~json
{
  "sku": "SKU-42",
  "quantity": 7,
  "tenantId": "tenant-other",
  "isAdmin": true
}
~~~

Nếu server lấy **tenantId** hoặc **isAdmin** trực tiếp từ body rồi tin tưởng, validation schema không thể bảo vệ dữ liệu cross-tenant. Cần xác định **tenant từ thông tin xác thực và nguồn tin cậy**, sau đó kiểm tra quyền đối với SKU, kho, đơn và reservation.

### 11.1. Bảo vệ khỏi mass assignment

Không nên bind JSON request trực tiếp vào entity chứa các trường server-managed như **availableQuantity**, **reservedQuantity**, **status**, **createdBy** rồi lưu toàn bộ.

Thay vào đó:

- DTO request chỉ công bố những field caller được phép đặt.
- Dữ liệu do server quản lý được tạo ở application/domain.
- Domain chịu trách nhiệm quyết định state transition.
- Persistence chỉ commit trạng thái đã được kiểm soát.
- Phân quyền theo đối tượng vẫn được kiểm tra ở nguồn dữ liệu có thẩm quyền.

### 11.2. Khi trả lỗi, không tiết lộ trạng thái bị cấm truy cập

Nếu caller không có quyền với **SKU-SECRET** thuộc tenant khác, server không nên trả chi tiết “còn đúng 3 sản phẩm” trước khi xác thực quyền. Có thể trả **403**, hoặc **404** nếu có chính sách che giấu tồn tại tài nguyên.

Không lấy việc trả 409/422 sớm là lý do bỏ qua kiểm tra quyền. Việc ưu tiên auth, parse, quota, media type và validation phụ thuộc kiến trúc, nhưng cần không làm lộ thông tin nhạy cảm.

## 12. Quy tắc liên nhiều row: transaction và isolation phải phù hợp invariant

Một số bất biến có thể bảo vệ bằng **CHECK/UNIQUE** trên một row hoặc một index. Những bất biến khác liên quan **nhiều row** hoặc nhiều thao tác.

Ví dụ một quy tắc: “Tổng reservation hoạt động của SKU không vượt tổng tồn kho được cấp phát”.

~~~text
SUM(active_reservation.quantity) <= allocated_quantity
~~~

Một transaction chỉ chạy **SELECT SUM(...)**, thấy còn chỗ rồi **INSERT reservation** có thể bị **write skew** nếu hai transaction cùng thấy cùng kết quả và ghi hai row khác nhau.

### 12.1. Cần chọn chiến lược concurrency cho tập dữ liệu

Tùy database, các lựa chọn có thể gồm:

- **Khóa một row tổng hợp có thẩm quyền** và cập nhật bộ đếm trong cùng transaction.
- **Atomic conditional update** trên row Inventory như phần 7.
- **Pessimistic locking** của những row cần bảo vệ bằng transaction.
- **Optimistic locking** qua version và retry giới hạn khi conflict.
- **Serializable isolation** khi phù hợp, kèm retry transaction bị abort đúng cách.
- **Unique/exclusion constraints** hoặc cơ chế constraint phù hợp cho rule về tính duy nhất/không trùng khoảng.

Không có giải pháp chung nào đúng cho mọi database và tải. Ví dụ, dùng isolation mạnh có thể tăng contention; khóa rộng có thể giảm throughput; optimistic retry khi xung đột cao có thể làm tăng tải. **Tính đúng đắn phải được chứng minh trước, sau đó mới tối ưu hiệu năng bằng đo đạc.**

### 12.2. Transaction cần bọc đúng tập thao tác

Nếu giảm tồn kho rồi commit, sau đó mới insert reservation trong transaction khác, một crash có thể khiến hệ thống giảm tồn kho nhưng không có reservation để tra cứu. Nếu quy tắc đòi hai dữ liệu luôn nhất quán, chúng cần nằm **trong một transaction cục bộ** hoặc có thiết kế trạng thái trung gian/đối soát rõ.

Không mở transaction dài rồi gọi HTTP downstream đồng bộ mà không hiểu nguy cơ giữ lock và timeout. Với giao dịch trải qua nhiều hệ thống, thường cần mô hình khác thay vì cố kéo một transaction DB qua mạng.

## 13. Nhiều dịch vụ: không thể bảo vệ bất biến toàn cục chỉ bằng validation ở gateway

Giả sử Order API cần:

1. Tạo Order.
2. Gọi Inventory để giữ hàng.
3. Gọi Payment để ủy quyền thanh toán.
4. Phát event để Fulfillment thực hiện giao hàng.

Các hệ thống này có database và transaction riêng.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order API
    participant I as Inventory
    participant P as Payment
    C->>O: POST /orders
    O->>O: Validate request
    O->>I: Reserve(sku, quantity, operationId)
    I->>I: Commit reservation
    I--xO: Response bị mất
    Note over O: Không chắc đã reserve thành công chưa
    O->>P: Không nên thực hiện tùy tiện
    O-->>C: Kết quả tạm thời / pending theo contract
~~~

Order API không thể coi **Inventory đã không giữ hàng** chỉ vì timeout. Nếu retry Reserve bằng operationId mới, có thể giữ trùng. Tương tự, Payment có thể đã ủy quyền thanh toán dù Order API không nhận response.

### 13.1. Bất biến cục bộ và cam kết xuyên dịch vụ

- **Inventory** bảo vệ không oversell theo nguồn tồn kho có thẩm quyền.
- **Payment** bảo vệ không ghi nhận thanh toán/hoàn tiền ngoài trạng thái và số tiền cho phép của nó.
- **Order** bảo vệ state machine đơn và quan hệ kết quả theo hợp đồng.
- **Application orchestration** quản lý trạng thái tổng thể như **PENDING_RESERVATION**, **CONFIRMED**, **FAILED**, **RECONCILING**.
- **Saga/compensation** có thể hủy/hoàn tác ở mức nghiệp vụ khi một bước sau thất bại.
- **Outbox** có thể giúp phối hợp thay đổi DB cục bộ với việc phát sự kiện một cách phục hồi được; consumer vẫn cần chống trùng.

Bất biến “mọi Order CONFIRMED phải có inventory reservation và payment authorization tương ứng” có thể đòi một **protocol xác nhận trước khi chuyển CONFIRMED**. Nếu các hệ thống có eventual consistency, hợp đồng phải phân biệt rõ **chưa hoàn tất**, **đã xác nhận**, **đang bù** và **cần đối soát**.

### 13.2. Compensation cũng cần kiểm tra bất biến

Nếu Order gửi lệnh hủy reservation mà nhận timeout, không được kết luận chắc chắn Inventory đã giải phóng hàng. Lệnh bù là một command nghiệp vụ với trạng thái, lỗi và idempotency riêng. Một hệ thống đáng tin cậy cần đối soát sau sự cố, không chỉ log “đã gọi hàm cancel”.

## 14. Idempotency: bảo vệ kết quả của một ý định qua nhiều request

Ngay cả khi database chống âm tồn kho, retry có thể tạo **hai reservation khác nhau** nếu mỗi attempt có ID riêng. Invariant tồn kho không âm sẽ khiến một attempt có thể bị từ chối khi hết hàng, nhưng điều đó **không thay thế yêu cầu mỗi đơn chỉ giữ một lần**.

### 14.1. Phân biệt request ID, intent ID và khóa nghiệp vụ

| Định danh | Dùng để làm gì? |
| --- | --- |
| **requestId** | Truy vết một HTTP attempt; retry có thể dùng requestId mới |
| **Idempotency-Key** | Nối nhiều attempt với cùng một ý định nghiệp vụ |
| **externalOrderId** | Mã đơn do đối tác cấp, có uniqueness theo phạm vi đã công bố |
| **reservationId** | Tài nguyên reservation do API cấp |
| **downstreamOperationId** | ID ổn định để Inventory/Payment nhận diện lệnh nội bộ khi retry |

Nếu caller timeout sau khi server đã commit reservation, caller nên **tra cứu bằng externalOrderId/operationId** hoặc retry **cùng Idempotency-Key** khi hợp đồng hỗ trợ. Gửi key mới cho cùng intent có thể tạo thêm side effect.

### 14.2. Tranh chấp hai request cùng idempotency key

Bộ xử lý đơn giản kiểu:

~~~text
if idempotencyKey not found:
    processCommand()
    saveIdempotencyKey()
~~~

là **không an toàn dưới concurrency**. Hai request có thể cùng thấy key chưa tồn tại, cùng thực hiện command rồi cùng cố ghi key.

Một thiết kế phù hợp cần:

- **Unique constraint/claim nguyên tử** cho key trong phạm vi tenant/operation.
- Ràng buộc key với một **fingerprint của intent/payload** theo chính sách.
- Xử lý request thứ hai khi lần đầu **đang chạy** mà không tạo intent mới.
- Lưu trạng thái **IN_PROGRESS/COMPLETED/FAILED hoặc RECONCILING** với quy tắc timeout phục hồi.
- Ghi kết quả đủ bền vững để retry có thể tra cứu/trả lại cùng outcome.
- Thời hạn key và đường đối soát khi retry quá muộn.

Nếu hai request cùng key nhưng payload khác, thường trả **409 Conflict** hoặc lỗi cụ thể theo hợp đồng. Không dùng logic “cùng key thì luôn bỏ qua thay đổi” khi điều đó che giấu lỗi client.

### 14.3. Idempotency không thay invariant và ngược lại

**Invariant** “availableQuantity không âm” ngăn oversell.

**Idempotency** “cùng intent không tạo hai reservation” ngăn lặp tác dụng phụ.

**Authorization** “chỉ tenant có quyền mới giữ được SKU” bảo vệ phạm vi truy cập.

Cần cả ba nếu nghiệp vụ yêu cầu. Không có một header hay một constraint đơn lẻ thay thế mọi lớp.

## 15. Thiết kế error contract giúp caller sửa đúng vấn đề

Các status cần phản ánh **loại nguyên nhân** chứ không chỉ “xử lý thất bại”.

| Tình huống | Status thường phù hợp | Điều client cần hiểu |
| --- | --- | --- |
| HTTP request/JSON sai cú pháp | **400 Bad Request** | Sửa cú pháp hoặc tham số, không retry y nguyên |
| Request Content-Type không được hỗ trợ | **415 Unsupported Media Type** | Sửa media type/content coding |
| quantity là string hoặc <= 0 | **422 Unprocessable Content** hoặc **400** theo contract | Sửa schema/giá trị |
| Thiếu/sai chứng thực | **401 Unauthorized** | Chứng thực lại hợp lệ |
| Không có quyền với tenant/SKU | **403 Forbidden** hoặc **404** theo bảo mật | Không suy luận dữ liệu tenant khác |
| Reservation cho order đã tồn tại với intent khác | **409 Conflict** | Đối soát/giải quyết xung đột |
| Tồn kho không đủ tại thời điểm reserve | **409 Conflict** là một lựa chọn | Không retry liên tục cùng số lượng khi hiện trạng chưa đổi |
| If-Match không khớp | **412 Precondition Failed** | Đọc lại tài nguyên/version |
| Thiếu precondition bắt buộc | Có thể **428 Precondition Required** | Bổ sung điều kiện như If-Match |
| Request body vượt byte limit | **413 Content Too Large** | Giảm body hoặc dùng luồng phù hợp |
| Vượt quota | **429 Too Many Requests** | Giảm tốc, xem Retry-After |
| Downstream/gateway timeout | **504 Gateway Timeout** hoặc mã theo ngữ cảnh | Outcome của lệnh ghi có thể chưa rõ |
| Tạm thời quá tải | **503 Service Unavailable** | Retry có giới hạn nếu an toàn |
| Bị lỗi sau khi side effect đã commit | Có thể **5xx/mất response** | Tra cứu kết quả và idempotency, không khẳng định chưa commit |

### 15.1. Problem Details cho lỗi validation tại biên

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-004

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request content không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "requestId": "req-004",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity phải từ 1 đến 100."
    }
  ]
}
~~~

**code/requestId/errors** là các extension theo hợp đồng ví dụ; chuẩn Problem Details không bắt buộc mọi API dùng các tên này. **path** có thể theo JSON Pointer để chỉ field trong body.

### 15.2. Problem Details cho conflict của domain

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Yêu cầu không phù hợp với trạng thái tồn kho hiện tại",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "requestId": "req-005"
}
~~~

Client không nên parse nội dung tiếng Việt của **title** để quyết định xử lý. Dựa vào **HTTP status**, **type/code** ổn định và trạng thái operation nếu có.

**409 không có nghĩa request sai schema.** Nó có thể hoàn toàn hợp lệ khi được tạo nhưng không còn áp dụng được ở thời điểm commit.

### 15.3. Không để lỗi rò rỉ thông tin nội bộ

Nếu thiếu tồn kho, không trả stack trace hay câu lệnh SQL. Nếu không có quyền, không tiết lộ số lượng của tenant khác. Nếu gặp unique violation ở DB, map thành lỗi nghiệp vụ ổn định, không đưa tên unique index nội bộ ra public response.

## 16. OpenAPI 3.1 ghi điều kiện ở biên; domain giữ nguồn sự thật

Ví dụ rút gọn về **POST /v1/inventory-reservations**:

~~~yaml
openapi: 3.1.0
info:
  title: Inventory Reservation API
  version: 1.0.0
paths:
  /v1/inventory-reservations:
    post:
      summary: Giữ tồn kho theo một ý định nghiệp vụ
      description: >
        Kiểm tra schema của request và quyền sử dụng SKU.
        Reservation chỉ được tạo nếu Inventory bảo vệ thành công
        các điều kiện tồn kho tại thời điểm commit.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
          description: >
            Khóa ổn định cho cùng ý định reserve; quy tắc TTL và
            xung đột payload được công bố trong tài liệu API.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateReservationRequest'
      responses:
        '201':
          description: Reservation đã được tạo theo hợp đồng.
          headers:
            Location:
              description: URI của reservation đã tạo.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Reservation'
        '400':
          description: Request sai cú pháp HTTP/JSON.
        '401':
          description: Thiếu hoặc sai chứng thực.
        '403':
          description: Không được phép truy cập SKU.
        '409':
          description: Thiếu tồn kho hoặc xung đột intent hiện tại.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '412':
          description: Precondition không đạt nếu endpoint yêu cầu.
        '413':
          description: Request content vượt giới hạn.
        '415':
          description: Media type không được hỗ trợ.
        '422':
          description: Request content đúng cú pháp nhưng sai schema/domain input.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '429':
          description: Vượt hạn mức request.
        '503':
          description: Dịch vụ tạm thời không thể tiếp nhận.
components:
  schemas:
    CreateReservationRequest:
      type: object
      additionalProperties: false
      required: [sku, quantity, externalOrderId]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 100
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 128
    Reservation:
      type: object
      additionalProperties: false
      required: [id, sku, quantity, status, externalOrderId]
      properties:
        id:
          type: string
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
        status:
          type: string
          enum: [ACTIVE, RELEASED, CONSUMED]
        externalOrderId:
          type: string
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

### 16.1. Điều OpenAPI/JSON Schema biểu diễn được

- **Content-Type request** và cấu trúc object.
- **required**, **type**, **minimum**, **maximum**, **maxLength**.
- Header **Idempotency-Key** và response statuses.
- Response body schemas, enum và tài nguyên vừa tạo.
- Ví dụ lỗi cho client và SDK khi được bổ sung.

### 16.2. Điều OpenAPI đơn lẻ không thể bảo vệ

- availableQuantity không âm trước nhiều request đồng thời.
- Một externalOrderId chỉ tạo một reservation dưới transaction isolation thực tế.
- Phân quyền theo SKU/tenant và nguồn identity đáng tin cậy.
- Chuyển trạng thái reservation hợp lệ khi lệnh release/consume cạnh tranh.
- Outbox/queue và side effect ở dịch vụ khác không bị thất lạc/trùng.
- Điều gì xảy ra khi response mất sau commit.
- Quy tắc TTL idempotency, lưu trạng thái và đối soát.

Dùng OpenAPI như **mô tả hợp đồng**, không xem code generator/JSON Schema là bộ bảo đảm transaction. Domain và data layer phải thực thi phần còn lại.

## 17. Lộ trình thực thi trong application service

Pseudo-code sau tập trung vào **phân chia trách nhiệm**, không khóa chặt vào ngôn ngữ hoặc framework nào.

~~~text
reserveInventory(httpRequest):
    1. Parse, media type, byte limit, JSON Schema.
       Nếu sai: trả 400/415/413/422 theo chính sách.

    2. Xác thực actor và tenant context.
       Kiểm tra quyền truy cập SKU.
       Nếu sai: 401/403/404 theo chính sách bảo mật.

    3. Map request DTO -> ReserveInventoryCommand.
       Không map trực tiếp client JSON lên Inventory entity.

    4. Application service thực hiện command qua domain/repository.
       - Kiểm tra quantity > 0, SKU có thể reserve.
       - Xác định operation key/idempotency.
       - Bảo vệ invariant trong transaction phù hợp.
       - Ghi Inventory + Reservation + Outbox nếu áp dụng.

    5. Nếu commit thành công: trả 201 + Location hoặc outcome đã lưu.
       Nếu conflict dữ liệu hiện tại: trả lỗi domain, ví dụ 409.
       Nếu thất bại mà outcome chưa rõ: giữ khả năng đối soát,
       không tự tuyên bố chắc chắn chưa xử lý.

    6. Log request/operation/commit events an toàn; theo dõi metrics.
~~~

### 17.1. Đừng phụ thuộc vào controller để giữ domain đúng

Một hệ thống còn có thể có:

~~~text
HTTP REST -> InventoryApplicationService
Message queue -> InventoryApplicationService
Scheduled reconciliation -> InventoryApplicationService
Admin tool -> InventoryApplicationService
~~~

Nếu chỉ HTTP controller chạy validation, ba luồng sau có thể bỏ qua guard. Domain service phải kiểm soát các tiền điều kiện liên quan bất biến cho mọi command. Đồng thời, mỗi adapter (HTTP/queue/admin) vẫn phải bảo vệ **hợp đồng và ranh giới tin cậy riêng**.

### 17.2. Kiểm tra trước để tăng UX, kiểm tra lại tại commit để đảm bảo

Một client có thể gọi **GET /v1/inventory/SKU-42** để hiển thị “còn 10”. Giá trị này phù hợp cho UX nhưng có thể stale. Lúc user nhấn **Reserve 7**, domain phải đánh giá ở nguồn trạng thái mới nhất và thực thi nguyên tử.

Không hứa “còn hàng” là cam kết cuối nếu chưa có reservation thực sự. API có thể phân biệt **availability estimate** với **reservation confirmed** ngay trong tên field/response schema.

## 18. Hiệu năng và mức cô lập: bảo vệ invariant mà vẫn phục vụ được tải

Kiểm tra sớm giúp loại request lỗi trước khi tốn DB/network. Nhưng lạm dụng đọc nhiều lần để “chắc chắn” có thể tạo tải lớn mà vẫn không giải quyết race.

### 18.1. Chi phí kiểm tra tại biên

- Parse JSON có giới hạn kích thước/depth.
- Validation schema kiểu, required, enum, miền giá trị.
- Rate limiting trước khi xử lý tốn CPU.
- Authorization có cache/lookup phù hợp nhưng không dựa vào dữ liệu đã hết hiệu lực.
- Không log nguyên body nhạy cảm để debug mọi request.

Một validation nặng như truy vấn nhiều service để xác định “request hợp lệ” trước khi vào domain có thể tăng latency và vẫn dễ stale. Hãy xác định **kiểm tra nào được làm sớm để UX**, kiểm tra nào phải bảo vệ **ngay lúc commit**.

### 18.2. Cạnh tranh đồng thời và throughput

| Cơ chế | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| **Atomic conditional update** | Giữ điều kiện và mutation trong một thao tác | Contention trên SKU nóng; cần xử lý 0 affected rows |
| **Row lock trong transaction** | Diễn đạt logic phức tạp trên dữ liệu được khóa | Lock wait, deadlock, transaction dài |
| **Optimistic version** | Hợp với cạnh tranh thấp, ít giữ lock dài | Nhiều retry khi xung đột cao |
| **Serializable isolation** | Bảo vệ mạnh hơn một số anomaly | Aborts, overhead; cần retry transaction đúng cách |
| **Unique/Check constraint** | Bảo vệ dữ liệu ở DB, đơn giản cho rule phù hợp | Không đủ cho bất biến xuyên nhiều bảng/hệ thống |
| **Queue tuần tự theo key** | Có thể giảm contention cho một aggregate/SKU | Cần bảo đảm ordering/dedup và xử lý worker crash |

Cơ chế nào đúng phụ thuộc mô hình dữ liệu, database và tải. Không nên khẳng định row lock hoặc serializable tự động giải quyết **mọi vấn đề phân tán**; thử trên các interleaving thực tế của ứng dụng.

### 18.3. Hot key và backpressure

Nếu hàng nghìn request cùng giữ một SKU rất hot, row của SKU có thể trở thành bottleneck. Vẫn không được bỏ điều kiện tồn kho để tăng throughput. Có thể cân nhắc:

- Giới hạn concurrency theo SKU/tenant.
- Queue/partition theo SKU nếu kiến trúc phù hợp và vẫn có guard khi commit.
- Retry transaction với backoff có giới hạn khi gặp serialization conflict.
- Tối ưu transaction ngắn và index.
- Kiểm soát quota, body size, lịch sử idempotency và TTL.

**Tính đúng đắn là ràng buộc, hiệu năng là bài toán tối ưu trong ràng buộc đó.**

## 19. Quan sát: log đúng nơi bất biến được kiểm tra

Nếu dashboard chỉ đếm HTTP 400/422, bạn có thể không phát hiện hàng nghìn conflict do tồn kho thay đổi cạnh tranh. Nên quan sát cả input validation và kết quả domain.

### 19.1. Những chỉ số hữu ích

| Metric/event | Ý nghĩa |
| --- | --- |
| **http_requests_total** theo status/route | Phân bố lỗi ở biên và response |
| **schema_validation_failures** theo lỗi cấu trúc | Client nào gửi input sai hợp đồng |
| **authorization_denied** theo phạm vi an toàn | Lỗi quyền |
| **inventory_reservation_conflicts** | Số lần guard tồn kho từ chối |
| **optimistic_lock_conflicts** | Có cạnh tranh cập nhật cùng version |
| **idempotency_replays / conflicts** | Retry trùng intent và key dùng sai |
| **transaction_rollbacks / serialization_failures** | Tình trạng contention hoặc bất thường |
| **reconciling_operations_age** | Công việc có kết quả downstream chưa rõ |
| **compensation_failures** | Tác dụng phụ chưa được bù xong |
| **invariant_violation_alerts** | Kiểm tra hậu kiểm phát hiện trạng thái bất thường |

### 19.2. Log mốc thật, không chỉ ghi “đã xử lý”

Ví dụ:

~~~json
{
  "event": "reservation_committed",
  "service": "inventory-api",
  "requestId": "req-42",
  "operationId": "reserve-42",
  "tenantScope": "tenant-a",
  "sku": "SKU-42",
  "quantity": 7,
  "transactionOutcome": "committed",
  "durationMs": 38
}
~~~

Ví dụ là dữ liệu giả. Trong sản phẩm thật, SKU/tenant có thể là thông tin nhạy cảm; cần xem xét chính sách log và quyền truy cập. Không log access token, thông tin cá nhân, dữ liệu thanh toán hoặc body đầy đủ theo mặc định.

Một sự kiện **transactionOutcome: committed** nên chỉ được ghi sau khi có bằng chứng commit thành công. Log “started reservation” không đủ để khẳng định đã tạo reservation. Và server biết đã commit không có nghĩa client đã nhận 201; cần giữ requestId/operationId để đối soát.

## 20. Kiểm thử phải chứng minh invariant dưới lỗi và concurrency

Chạy unit test cho **quantity >= 1** là cần, nhưng **chưa đủ** để chứng minh không oversell. Cần kiểm thử nhiều entry point, nhiều transaction, retry và hệ thống phụ thuộc.

### 20.1. Ma trận kiểm thử 30 tình huống

| # | Tình huống | Điều phải xác minh |
| --- | --- | --- |
| 1 | Request JSON sai cú pháp | Trả lỗi parse theo hợp đồng, không tạo reservation |
| 2 | Content-Type text/plain trên endpoint chỉ nhận JSON | 415, không chạy logic giữ tồn |
| 3 | Thiếu sku | 400/422 theo policy, không commit |
| 4 | quantity là string **"7"** | Không tự ép kiểu nếu contract yêu cầu integer |
| 5 | quantity = 0 | Bị từ chối ở input và domain command |
| 6 | quantity = -1 từ worker không đi qua HTTP | Domain vẫn từ chối |
| 7 | quantity vượt giới hạn request 100 | Bị từ chối trước truy vấn DB tốn kém |
| 8 | SKU không tồn tại | Lỗi ổn định và không lộ tenant khác |
| 9 | Tenant A cố reserve SKU riêng của tenant B | Bị từ chối, không sửa dữ liệu B |
| 10 | Client tự gửi **tenantId** khác trong body | Không ghi đè tenant context đáng tin cậy |
| 11 | Client gửi field **availableQuantity** | Không mass-assign số tồn kho |
| 12 | Có 10 hàng, một request reserve 7 | Tạo một reservation và còn 3 |
| 13 | Có 10 hàng, hai request đồng thời reserve 7 | Không có hai reservation active 7; tổng không vượt 10 |
| 14 | 50 request đồng thời trên cùng SKU | Bất biến vẫn đúng, không lost update |
| 15 | Cạnh tranh 7 và 3 trên tồn kho 10 | Hai lệnh có thể thành công nếu concurrency được bảo vệ đúng |
| 16 | Crash trước commit transaction | Không tồn kho bị trừ mà thiếu reservation |
| 17 | Crash sau commit trước khi gửi 201 | Retry/đối soát không tạo intent mới |
| 18 | Hai POST cùng Idempotency-Key đồng thời | Không tạo hai reservation cho cùng intent |
| 19 | Cùng key nhưng payload khác | Lỗi conflict theo hợp đồng |
| 20 | Một reservation được release hai lần | Không hoàn hàng hai lần |
| 21 | Release và consume tranh chấp cùng reservation | Chỉ một transition hợp lệ thắng |
| 22 | Cập nhật Order với If-Match hợp lệ | Thay đổi đúng version, ETag mới |
| 23 | Hai PATCH cùng ETag cũ | Chỉ một update thắng nếu điều kiện xung đột |
| 24 | PATCH thiếu If-Match khi bắt buộc | 428 hoặc lỗi theo contract |
| 25 | PATCH note = null bằng Merge Patch | Đúng semantics của RFC 7396, không lẫn thiếu field |
| 26 | Nội dung status hợp schema nhưng chuyển trạng thái bị cấm | Domain từ chối; trạng thái không đổi |
| 27 | Event/queue message bị giao lại sau worker crash | Consumer không thực hiện side effect trùng |
| 28 | Inventory commit nhưng response downstream mất | Orchestrator đối soát cùng operation ID |
| 29 | Compensation bị timeout | Theo dõi trạng thái chưa rõ, không tự coi đã hoàn tất |
| 30 | Tải lớn, SKU nóng, retry transaction | Đúng invariant và đáp ứng SLO phù hợp hoặc trả lỗi kiểm soát |

### 20.2. Tách ba tầng test để không bỏ sót lỗi

**Boundary tests** kiểm tra HTTP status, Content-Type, required, nullability, field validation, auth và schema.

**Domain tests** kiểm tra quy tắc và state machine bằng nhiều tổ hợp command, không cần HTTP. Ví dụ: Reserve với quantity âm, Consume sau Release, hoàn tiền vượt mức.

**Integration/concurrency tests** kiểm tra transaction/constraint/unique under real database, interleaving song song, failpoints giữa các bước, retry, crash, duplicate delivery và đối soát. Các bug race nhiều khi **không xuất hiện trong unit test đơn luồng dùng mock repository**.

### 20.3. Kiểm thử property-based và bất biến hậu kiểm

Với mô hình tồn kho minh họa, một bộ test có thể sinh ngẫu nhiên các chuỗi **Reserve/Release/Consume** và sau mỗi bước xác minh:

~~~text
availableQuantity >= 0
reservedQuantity >= 0
Không có reservation nào bị consume/release hai lần trái hợp đồng.
Tổng thay đổi số lượng khớp các sự kiện nghiệp vụ đã commit.
Mỗi (tenant, externalOrderId) có tối đa một reservation theo policy.
~~~

Đây là những **thuộc tính cần diễn đạt dựa trên mô hình nghiệp vụ thực tế**, không phải công thức chung cho mọi hệ thống tồn kho. Nếu tồn kho có xuất nhập, hủy hàng, backorder hoặc nhiều kho, công thức bảo toàn phải tính cả những giao dịch đó.

Khi phát hiện bất biến bị vi phạm, cần có alert và quy trình sửa/đối soát có kiểm soát; không im lặng chỉnh số trong DB mà bỏ qua audit và nguyên nhân.

## 21. Bài tập tình huống: validation đã qua nhưng đơn vẫn bị hủy

Một nhóm triển khai POST tạo đơn với quy trình:

~~~text
A. Controller kiểm tra quantity > 0, sku tồn tại.
B. Controller GET inventory thấy available = 5.
C. Controller gọi OrderService.createOrder().
D. OrderService INSERT Order và trả 201.
E. Worker sau đó gọi Inventory.reserve(quantity = 5).
F. Inventory báo không đủ hàng vì một Order khác đã giữ trước.
G. Order được chuyển thành CANCELLED.
~~~

Client báo: “Tại sao API trả **201 Created** nhưng đơn sau đó bị hủy? Validation không chạy đúng sao?”

### 21.1. Phân tích nguyên nhân

- Kiểm tra **sku tồn tại** và **quantity > 0** ở A là đúng nhưng chỉ bảo vệ input tĩnh.
- Đọc **available = 5** ở B là ảnh chụp trạng thái nhất thời; không phải reservation.
- D ở bước D đã tạo **Order resource**; nếu hợp đồng 201 chỉ cam kết tài nguyên Order tồn tại, response không nhất thiết sai. Nhưng nếu hợp đồng nói **“201 nghĩa là đã giữ hàng và xác nhận đơn”**, đây là vi phạm semantics.
- E/F cho thấy **invariant tồn kho** phải được bảo vệ ở Inventory khi commit. Inventory từ chối không nhất thiết là bug; đó có thể là guard hoạt động chính xác.
- G đòi **state machine** và thông tin trạng thái cho client: Order có thể chuyển **PENDING_STOCK → CONFIRMED/CANCELLED**.

### 21.2. Một thiết kế có thể rõ hơn

Lựa chọn 1 — **Tạo và xác nhận đồng bộ**:

- Order API gọi Inventory.reserve với operationId ổn định, nhận kết quả rõ.
- Chỉ trả **201** với trạng thái đã xác nhận theo hợp đồng khi các điều kiện cần đã hoàn tất.
- Nếu timeout downstream, không đoán kết quả; lưu trạng thái cần đối soát và có đường tra cứu.

Lựa chọn 2 — **Tạo Order ở trạng thái pending, xử lý hậu kỳ**:

- POST tạo Order resource **201 Created** với **status: PENDING_STOCK**, nếu đây đúng là cam kết hợp đồng.
- Client được hướng dẫn GET Order để biết **CONFIRMED** hay **CANCELLED**, hoặc nhận event/webhook.
- Không hiển thị “đơn đã xác nhận” chỉ vì resource Order đã được tạo.

Lựa chọn 3 — **Khởi tạo job tạo đơn**:

- POST tạo operation/job bền vững và trả **202 Accepted + operationId/statusUrl** theo chính sách.
- Job tiến qua các bước, trạng thái cuối cung cấp orderId hoặc lỗi.
- Client phân biệt **accepted** với **completed**.

Không có một lựa chọn đúng cho mọi doanh nghiệp. Điều bắt buộc là **validation, invariant, mốc commit và phản hồi HTTP cùng nói một ngôn ngữ hợp đồng**.

### 21.3. Câu hỏi tự đánh giá

1. Vì sao kiểm tra **available = 5** trước khi tạo Order không bảo đảm Inventory sẽ giữ được 5 lúc worker chạy?
2. Nếu hai request Reserve cùng đọc 10, cần cơ chế gì để không chấp nhận hai lần 7?
3. JSON Schema quantity >= 1 bảo vệ được điều kiện tồn kho nào?
4. Khi controller không nhận response Inventory sau timeout, có được coi là chưa giữ hàng không?
5. Vì sao unique constraint của **(tenantId, externalOrderId)** khác với invariant tồn kho không âm?
6. Nếu Order đã chuyển **SHIPPED**, request PATCH muốn đưa lại **DRAFT** là lỗi validation kiểu nào?
7. Khi client PATCH với If-Match cũ, mã 412 mang ý nghĩa gì?
8. Với queue worker, vì sao domain invariant vẫn phải được kiểm tra dù REST controller đã validate?
9. Một response 201 cần mô tả mức hoàn tất nào để client không hiểu nhầm?
10. Khi một saga compensation thất bại, tại sao không thể chỉ ghi “đã rollback”?

**Gợi ý:** (1) Dữ liệu có thể đổi giữa check và commit. (2) Conditional update/transaction/isolation/locking phù hợp. (3) Chỉ tiền điều kiện tĩnh của request, không bảo đảm tồn kho. (4) Không. (5) Chống trùng ý định khác với kiểm soát tổng số lượng. (6) Rule chuyển trạng thái nghiệp vụ. (7) Tiền điều kiện version không còn đúng. (8) Queue là entry point khác, có thể bypass HTTP. (9) Tài nguyên mới, trạng thái domain và downstream đã hoàn tất tới đâu. (10) Compensation là thao tác mới cũng có thể lỗi/chưa rõ kết quả.

## 22. Checklist thiết kế và review

Khi bổ sung một endpoint cập nhật hoặc tạo tài nguyên có tác dụng phụ, hãy kiểm tra:

1. **Ranh giới request:** HTTP/media type/body size, schema/required/type/min/max, null/empty/missing đã rõ chưa?
2. **Nguồn quyền:** actor/tenant lấy từ đâu; có bị client giả mạo qua body không?
3. **Danh sách field được ghi:** có tách request DTO khỏi entity server-managed để chống mass assignment không?
4. **Quy tắc nghiệp vụ:** các tiền điều kiện command và chuyển trạng thái nào cần domain bảo vệ?
5. **Bất biến thật:** điều gì phải luôn đúng sau mọi commit, kể cả từ worker/admin/event?
6. **Nguồn sự thật:** hệ thống/bảng/aggregate nào có quyền quyết định trạng thái?
7. **Concurrency:** check-then-act có race không; đã dùng transaction, lock, version hoặc atomic update chưa?
8. **Database constraints:** UNIQUE/CHECK/FK có bảo vệ đúng các rule phù hợp không?
9. **Phạm vi transaction:** các ghi liên quan có được commit nhất quán không?
10. **Đa dịch vụ:** có operationId, idempotency, outbox, compensation, reconciliation khi một bước timeout không?
11. **Semantics HTTP:** 201/202, 400/415/422, 409/412/428, 401/403, 429/5xx phản ánh đúng nguyên nhân và mức hoàn tất không?
12. **Update semantics:** PATCH media type, If-Match, missing/null/empty và version của tài nguyên có rõ không?
13. **Retry:** khi response mất sau commit, client có thể tra cứu hoặc retry cùng intent an toàn không?
14. **Khả năng quan sát:** log được mốc transaction thật, metrics conflict/retry/reconciling và traceId an toàn không?
15. **Hiệu năng:** hot SKU/row, lock contention, transaction aborts và body limits có được đo dưới tải không?
16. **Bảo mật:** lỗi có lộ tồn kho tenant khác hoặc dữ liệu nhạy cảm không; parser có chống DoS không?
17. **Khả năng tương thích:** đổi status/error code/rule validation có làm client cũ xử lý sai không?
18. **Kiểm thử:** có test race, crash, retry, queue redelivery và side effect downstream, không chỉ happy path không?

## 23. Ghi nhớ

- **Validation tại biên API** làm rõ hợp đồng request: định dạng, media type, schema, quyền và các giới hạn đầu vào. Nó giúp từ chối lỗi sớm nhưng **không đủ để bảo đảm trạng thái nghiệp vụ đúng**.
- **Bất biến nghiệp vụ** là điều kiện phải giữ được qua **mọi chuyển trạng thái được chấp nhận**, kể cả request đồng thời, worker và event. Domain diễn đạt rule, persistence/transaction bảo vệ nó ở ranh giới ghi.
- **Check-then-act có thể race**. Cần atomic conditional update, transaction, lock/version/isolation và constraints phù hợp để tránh oversell, lost update hoặc ghi trùng.
- **Unique constraint, idempotency và invariant trạng thái là các cơ chế khác nhau**; không có một cơ chế tự thay thế tất cả.
- **PATCH và cập nhật có điều kiện** đòi phân biệt missing/null/rỗng và kiểm tra If-Match ở cùng ranh giới mutation, nếu không dễ ghi đè dữ liệu.
- **Qua nhiều dịch vụ**, không thể xem transaction cục bộ là rollback toàn bộ. Cần hợp đồng trạng thái, operation ID, outbox, compensation, reconciliation và idempotent downstream khi phù hợp.
- **HTTP status và error body phải diễn đạt đúng lớp lỗi**: input không parse được, media type sai, giá trị không hợp lệ, xung đột hiện trạng, tiền điều kiện thất bại hoặc kết quả chưa xác định sau timeout.
- **Kiểm thử concurrency và sự cố là thiết yếu**. Một validator và một bộ unit test đơn luồng có thể đều “PASS” trong khi dữ liệu vẫn hỏng dưới tải thật.

**Tài liệu chuẩn tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) và [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

Một API đáng tin cậy không chỉ nói **“tôi hiểu request này”** mà còn phải giữ được lời hứa **“kết quả nghiệp vụ của request này không phá vỡ những điều hệ thống luôn phải bảo đảm”**. Hai trách nhiệm đó bổ sung cho nhau nhưng cần được thực thi ở **đúng ranh giới**.
