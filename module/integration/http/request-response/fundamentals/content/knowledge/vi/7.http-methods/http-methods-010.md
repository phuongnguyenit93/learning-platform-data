# Phương thức có tính lũy đẳng (idempotent): hiệu ứng khi lặp lại yêu cầu

Trong HTTP, **lũy đẳng (*idempotent*)** là thuộc tính của **ngữ nghĩa một phương thức**: *nhiều request giống hệt nhau dùng phương thức ấy có cùng tác động được yêu cầu lên server như một request duy nhất*. Vì thế, nếu một client gửi `PUT /profiles/u42` để đặt hồ sơ vào trạng thái xác định, việc gửi lại cùng PUT về cơ bản không yêu cầu một thay đổi trạng thái mới kiểu “cộng dồn”. Tương tự, gửi `DELETE /documents/42` lặp lại vẫn thể hiện một ý định: gỡ quan hệ giữa URI đích và chức năng hiện tại của tài nguyên.

Điểm quan trọng nhất: **idempotent không có nghĩa response luôn giống nhau, request không làm thay đổi dữ liệu, hay server tuyệt đối không có tác dụng phụ**. PUT và DELETE vừa có thể làm thay đổi trạng thái, vừa là phương thức idempotent. Lần đầu PUT có thể trả `201 Created`, lần sau trả `204 No Content`; lần đầu DELETE trả `204`, lần sau có thể trả `404 Not Found`. Những response khác nhau này **không tự làm mất tính lũy đẳng**.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, với mục tiêu hiểu hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải để client-server giao tiếp đúng ngữ nghĩa. Ta sẽ đi từ định nghĩa, bảng so sánh các method đến các tình huống retry khi timeout, request có điều kiện bằng ETag và thiết kế API chống thực hiện trùng.

Sau bài học, bạn có thể:

- Giải thích chính xác **hiệu ứng được yêu cầu (*intended effect*)**, điều kiện **nhiều request giống nhau** và vì sao response có thể khác nhau.
- Phân biệt **safe**, **idempotent** và **cacheable**, nhận diện các method được HTTP mặc định coi là idempotent.
- Phân tích PUT, DELETE, GET, HEAD, OPTIONS, TRACE cùng các trường hợp POST/PATCH có hoặc không có khả năng chống lặp.
- Hiểu tại sao **timeout, 502 hoặc 504 không chứng minh server chưa commit**, và cách retry có kiểm soát.
- Sử dụng `ETag`, `If-Match`, `If-None-Match: *`, idempotency key theo hợp đồng và cơ chế đối soát để hạn chế duplicate/lost update.
- Đọc status, headers, body, redirect, cache và lỗi kết nối qua ví dụ cURL và Java HttpClient.

## 1. Định nghĩa chuẩn: hiệu ứng được yêu cầu, không phải chuỗi response

Theo [RFC 9110, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2), một request method là **idempotent** nếu **tác động được yêu cầu trên server của nhiều request giống hệt nhau với method đó bằng tác động của một request**.

Hãy đọc kỹ ba ý:

1. **“Request giống hệt nhau”**: ta so sánh những lượt có cùng method, target URI, nội dung và các thông tin điều kiện liên quan. Nếu request body, URI hoặc precondition thay đổi, đó không còn là request giống hệt nhau.
2. **“Tác động được yêu cầu”**: xét điều mà client yêu cầu server thực hiện theo ngữ nghĩa method, **không xét tất cả hiệu ứng vật lý ngoài ý định**, như ghi log, metrics hoặc audit.
3. **“Một lần hay nhiều lần”**: gửi thêm bản sao của cùng yêu cầu về nguyên tắc không tích lũy thêm hành động mà client định yêu cầu, dù kết quả phản hồi có thể khác và trạng thái thực có thể bị request khác xen vào.

### 1.1. Mô hình trực quan

Nếu một thao tác lý tưởng trên trạng thái `S` là `f`, idempotency thường được minh họa bởi:

\[
f(f(S)) = f(S)
\]

Ví dụ một hàm “đặt trạng thái thành `ACTIVE`”:

```text
Trạng thái ban đầu: PENDING
Lần 1: đặt status = ACTIVE  → ACTIVE
Lần 2: đặt status = ACTIVE  → ACTIVE
Lần 3: đặt status = ACTIVE  → ACTIVE
```

Ngược lại, thao tác “tăng số lượng thêm 1”:

```text
Trạng thái ban đầu: quantity = 5
Lần 1: quantity = quantity + 1  → 6
Lần 2: quantity = quantity + 1  → 7
Lần 3: quantity = quantity + 1  → 8
```

**“Đặt bằng một giá trị”** thường phù hợp với tư duy idempotent; **“cộng thêm một lượng”** thường không. Nhưng công thức trên là **mô hình trực quan cho hiệu ứng được yêu cầu**, không phải quy tắc rằng một hệ thống HTTP thực phải có duy nhất một biến trạng thái hay không bao giờ bị concurrency, đồng hồ, phiên bản hoặc policy ảnh hưởng.

### 1.2. Idempotent không bắt buộc status hoặc body giống nhau

```text
PUT /documents/guide-v2 với cùng representation

Lần đầu: 201 Created        → tài nguyên được tạo
Lần sau: 204 No Content     → tài nguyên được đặt lại cùng trạng thái
```

```text
DELETE /documents/guide-v2

Lần đầu: 204 No Content     → tài nguyên được gỡ khỏi chức năng hiện tại
Lần sau: 404 Not Found     → tài nguyên hiện không được tìm thấy tại URI
```

Các chuỗi trên là **ví dụ về hành vi có thể phù hợp**, không phải mẫu status bắt buộc. API có thể trả `200` khi PUT cập nhật hoặc `204` cho một DELETE lặp tùy hợp đồng. Tác động được yêu cầu không tích lũy qua từng lượt mới là yếu tố cốt lõi.

### 1.3. Tác dụng phụ ngoài hiệu ứng được yêu cầu

Một server có thể ghi access log, metrics, lịch sử truy cập, audit hoặc kiểm tra quyền mỗi lần nhận PUT/DELETE. RFC 9110 không đòi các hoạt động phụ đó phải tự biến mất khi request được lặp. Tuy nhiên, nếu một endpoint định nghĩa “mỗi lần gọi PUT thì cộng thêm một khoản phí mới”, đó không còn là thao tác thay thế trạng thái như ngữ nghĩa PUT mong đợi.

**Thiết kế không nên dựa vào từ “idempotent” để bảo đảm không có thông báo trùng, không mất tiền hay đúng một lần ở mọi hệ thống phụ thuộc.** Những cam kết nghiệp vụ cần cơ chế riêng khi có side effect ở downstream.

## 2. Những HTTP method nào được mặc định coi là idempotent?

RFC 9110 xác định **mọi phương thức safe là idempotent**, đồng thời **PUT và DELETE cũng idempotent**. Không có bảo đảm idempotency mặc định ở cấp method cho POST, PATCH hoặc CONNECT.

| Method | Safe? | Idempotent theo HTTP? | Tác động được yêu cầu |
|---|---|---|---|
| **GET** | Có | **Có** | Lấy representation |
| **HEAD** | Có | **Có** | Lấy metadata tương ứng GET, không nhận content |
| **OPTIONS** | Có | **Có** | Hỏi lựa chọn giao tiếp |
| **TRACE** | Có | **Có** | Yêu cầu phản chiếu thông điệp HTTP đã nhận |
| **PUT** | Không | **Có** | Tạo hoặc thay thế trạng thái tại URI đích |
| **DELETE** | Không | **Có** | Gỡ quan hệ của URI đích với chức năng hiện tại |
| **POST** | Không | **Không mặc định** | Tài nguyên đích xử lý nội dung theo ngữ nghĩa riêng |
| **PATCH** | Không | **Không mặc định** | Áp dụng tập thay đổi theo patch document |
| **CONNECT** | Không | **Không mặc định** | Yêu cầu proxy thiết lập tunnel |

**Method không mặc định idempotent không có nghĩa mọi endpoint dùng nó chắc chắn tạo tác động lặp.** Một API POST được thiết kế có khóa chống trùng có thể đạt hành vi idempotent cho một loại thao tác, và một JSON Patch chỉ `replace` cùng giá trị có thể không tích lũy thay đổi. Nhưng client **không được suy ra** khả năng ấy cho mọi POST/PATCH chỉ từ tên method.

### 2.1. So sánh ba thuộc tính dễ nhầm

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| **Safe** | Client có yêu cầu thay đổi trạng thái nghiệp vụ không? | GET và HEAD là safe; PUT, DELETE không safe |
| **Idempotent** | Lặp cùng yêu cầu có cùng tác động được yêu cầu như một lần không? | PUT/DELETE idempotent dù có thay đổi trạng thái |
| **Cacheable** | Response có được lưu và tái sử dụng theo quy tắc HTTP cache không? | GET/HEAD có thể cache; PUT/DELETE response không cacheable |

**Safe không đồng nghĩa cacheable**: OPTIONS và TRACE safe/idempotent nhưng response không cacheable. **Idempotent không đồng nghĩa safe**: PUT và DELETE có thể thay đổi trạng thái. **Không safe cũng không đồng nghĩa không cacheable**: POST có những trường hợp caching giới hạn theo RFC 9110; PATCH có quy tắc riêng trong RFC 5789.

## 3. GET, HEAD, OPTIONS và TRACE: idempotency bắt nguồn từ tính safe

### 3.1. GET đọc representation

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

```

GET không yêu cầu thay đổi trạng thái nghiệp vụ. Gửi GET nhiều lần có thể khiến server ghi nhiều log hoặc trả dữ liệu khác do người khác vừa cập nhật sản phẩm; **nó vẫn idempotent** theo ngữ nghĩa method.

Ví dụ:

```text
GET /products/42 lần 1 → 200 OK, price=120000
Một admin đổi giá sản phẩm thành 130000 qua phương thức ghi
GET /products/42 lần 2 → 200 OK, price=130000
```

**Kết quả khác do thay đổi bên ngoài không biến GET thành non-idempotent.** GET vẫn chỉ yêu cầu đọc ở cả hai lần.

### 3.2. HEAD không nhận content

```http
HEAD /documents/manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v3"

```

HEAD có ngữ nghĩa tương ứng GET nhưng **không có response content**. `Content-Length` có thể mô tả độ dài content của GET tương ứng; client không nhận 5 MiB body từ HEAD. Gửi lại HEAD nhằm đọc metadata vẫn idempotent, dù validator thay đổi nếu tài liệu được chỉnh sửa ở giữa.

### 3.3. OPTIONS hỏi khả năng giao tiếp

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH

```

Request hỏi server hỗ trợ những method nào đối với tài nguyên. Nếu server đổi cấu hình khiến Allow thay đổi ở lượt tiếp theo, OPTIONS vẫn idempotent: không có thao tác ghi nghiệp vụ nào được client yêu cầu.

### 3.4. TRACE phản chiếu thông điệp, không được dùng để thực thi tác vụ

TRACE cũng safe/idempotent theo HTTP Semantics, nhưng nhiều server vô hiệu hóa do nguy cơ lộ header. Client không được gửi request content hoặc cố ý gửi header nhạy cảm qua TRACE. **Idempotent không thay thế bảo mật hay quyền truy cập.**

Đừng dùng GET/HEAD/OPTIONS/TRACE để kích hoạt hủy đơn, ghi nhận thanh toán, tạo job hoặc gửi email chỉ vì muốn được auto-retry. Điều đó vi phạm ngữ nghĩa safe; hãy chọn method nghiệp vụ phù hợp và thiết kế cơ chế chống trùng riêng nếu cần.

## 4. PUT: ví dụ điển hình của thao tác ghi nhưng idempotent

Theo RFC 9110, `PUT` yêu cầu trạng thái tài nguyên tại **URI đích** được tạo hoặc thay thế theo representation gửi lên. Đó là **thao tác ghi**, nhưng không phải “tăng dần trạng thái” mỗi lần gọi.

Giả sử client muốn thiết lập hồ sơ `/profiles/u42`:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

Nếu server chấp nhận body này là representation đầy đủ mà client được quyền thay thế, gửi lại **cùng URI + body** có cùng ý định: hồ sơ ở trạng thái được mô tả.

### 4.1. Lần đầu tạo mới và lần sau thay thế

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: PUT /profiles/u42 + representation S
    Note over S: URI chưa tồn tại, server cho phép tạo
    S-->>C: 201 Created
    C->>S: PUT /profiles/u42 + cùng representation S
    Note over S: URI đã tồn tại, thay thế trạng thái bằng S
    S-->>C: 204 No Content
```

Lần đầu `201`, lần sau `204` không mâu thuẫn với idempotency. Server cũng có thể trả `200` với response body cho PUT cập nhật. Client cần đọc **status** và hợp đồng response, không yêu cầu mỗi lượt phải trả cùng chuỗi JSON.

### 4.2. PUT không phải lệnh “tăng counter”

Ví dụ **sai ngữ nghĩa**:

```http
PUT /inventory/sku-42/increment HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"by":1}
```

Nếu server hiểu mỗi lượt PUT là “cộng 1 vào tồn kho”, cùng request gửi hai lần gây cộng 2. Đó là ngữ nghĩa lệnh cộng dồn không phù hợp với đặc tính idempotent của PUT. Nên cân nhắc một endpoint POST xử lý lệnh tăng số lượng, kèm idempotency key nếu thao tác quan trọng; hoặc dùng cơ chế cập nhật trạng thái đầy đủ/điều kiện phiên bản để tránh xung đột.

Một PUT đúng nghĩa hơn:

```http
PUT /inventory/sku-42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"quantity":42}
```

Lặp lại yêu cầu “đặt quantity thành 42” không chủ đích tăng thêm số lượng. Tuy nhiên, việc **client khác** cập nhật cùng tài nguyên giữa hai lần có thể khiến một PUT lặp lại ghi đè trạng thái mới; phần conditional request ở dưới sẽ giải quyết nguy cơ này.

### 4.3. PUT có thể kích hoạt side effect không?

Server có thể ghi audit, phát event nội bộ hoặc cập nhật search index khi xử lý PUT. Idempotency ở tầng method **không bảo đảm tất cả event downstream chỉ phát đúng một lần**. Nếu mỗi event gây tính phí hay gửi thông báo có ý nghĩa nghiệp vụ, server cần thiết kế transaction, outbox, de-duplication hoặc cơ chế riêng.

Trong hệ thống phân tán, không lấy tính idempotent của PUT để hứa “exactly once” xuyên qua DB, message broker và email service khi chưa có bằng chứng kỹ thuật.

## 5. DELETE: lặp lại yêu cầu gỡ tài nguyên không đồng nghĩa “xóa thêm lần nữa”

DELETE yêu cầu **loại bỏ quan hệ giữa tài nguyên đích và chức năng hiện tại**. HTTP không quy định phải xóa vật lý dữ liệu, xóa bản backup hay cascade tới mọi tài nguyên con.

Ví dụ:

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com

```

Một chuỗi kết quả hợp lý:

```text
Lần 1: 204 No Content
    → Tài nguyên tại URI không còn được phục vụ theo chức năng trước đó

Lần 2: 404 Not Found
    → Hiện không có tài nguyên được công bố tại URI

Lần 3: 404 Not Found
    → Không yêu cầu một kiểu xóa tích lũy mới
```

Một API khác có thể trả `204` cho cả ba lần, hoặc `410 Gone` khi tài nguyên được biết đã không còn. **Không có quy tắc idempotency yêu cầu status thứ hai phải giống status thứ nhất**.

### 5.1. URI được tái sử dụng là rủi ro thật khi retry

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: DELETE /documents/team-guide
    S-->>A: 204 No Content
    B->>S: PUT /documents/team-guide (tài nguyên mới)
    S-->>B: 201 Created
    A->>S: DELETE /documents/team-guide (retry cũ, vô điều kiện)
    Note over S: Có thể xóa tài nguyên mới của B
    S-->>A: 204 No Content
```

Hai request DELETE giống nhau vẫn mang **cùng ý định** gỡ quan hệ ở URI đích, nhưng request của B đã chen giữa và tạo một trạng thái mới. **Idempotency không phải khóa chống xung đột hay cơ chế ngăn tác động khi URI bị tái sử dụng.** Đối với tài nguyên quan trọng, dùng định danh không tái sử dụng, `If-Match` hoặc cơ chế xác minh version/operation phù hợp.

### 5.2. DELETE và trạng thái bất đồng bộ

Một DELETE có thể trả `202 Accepted` khi yêu cầu mới được đưa vào hàng đợi và chưa hoàn thành. Nếu client gửi lại, hệ thống nên xác định rõ sẽ trả lại job cũ, từ chối hay tạo job mới thế nào. **Method DELETE idempotent không tự động làm queue/job deduplicate.** API cần hợp đồng quản lý trạng thái khi có thao tác bất đồng bộ và tác dụng phụ khác.

## 6. POST: ngữ nghĩa xử lý thường không bảo đảm idempotency

`POST` yêu cầu tài nguyên đích xử lý request content theo ngữ nghĩa riêng của nó. Ví dụ một request tạo đơn hàng:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 44

{"customerId":17,"sku":"KB-01","quantity":1}
```

Nếu gửi hai request giống nhau, server **có thể tạo hai đơn hàng**:

```text
POST /orders lần 1 → 201 Created; Location: /orders/123
POST /orders lần 2 → 201 Created; Location: /orders/124
```

Đó không phải lỗi của HTTP: method POST **không được chuẩn bảo đảm idempotent**. Nhưng đối với thanh toán, gửi email, đặt vé hoặc tạo job, việc lặp lại có thể rất nghiêm trọng. Client và server cần thỏa thuận cơ chế chống trùng nếu muốn retry an toàn.

### 6.1. Idempotency key ở tầng API

Nhiều API hỗ trợ một **khóa định danh ý định nghiệp vụ** để server phân biệt retry của **cùng một thao tác** với yêu cầu mới:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-checkout-9a31
Content-Length: 44

{"customerId":17,"sku":"KB-01","quantity":1}
```

Mô hình thường gặp:

```text
Nhận POST + key + caller/tenant + fingerprint nội dung
  ├─ Chưa thấy key trong phạm vi áp dụng:
  │    giữ chỗ/ghi nhận key một cách nhất quán
  │    xử lý nghiệp vụ, lưu trạng thái/kết quả
  ├─ Đã thấy key, cùng ý định/nội dung:
  │    trả lại kết quả đã lưu hoặc trạng thái xử lý theo hợp đồng
  └─ Đã thấy key nhưng nội dung khác:
       từ chối để tránh trộn hai thao tác khác nhau
```

**Không mặc định mọi server hiểu `Idempotency-Key`.** Header, định dạng key, TTL, phạm vi theo người dùng/tenant, cách phản hồi request trùng đang chạy, cách trả lại lỗi và transaction safety đều phải được **API định nghĩa và triển khai**. Nếu server không hỗ trợ, tự thêm header không ngăn việc tạo hai đơn hàng.

Với **cùng một ý định nghiệp vụ**, client giữ nguyên key khi retry; với một đơn hàng hoàn toàn mới, dùng key mới. Server phải chống race khi hai request có cùng key đến gần như đồng thời. Khóa không thay thế authentication, authorization, chống CSRF hay transaction nhất quán.

### 6.2. Tìm kiếm bằng POST có thể không gây side effect nhưng method vẫn khác

Một API `POST /search` có thể chỉ xử lý bộ lọc và trả dữ liệu, không ghi database. Tuy nhiên POST vẫn **không được HTTP tuyên bố idempotent** cho mọi endpoint; nếu muốn client tự động retry, hợp đồng cần xác nhận rõ hành vi và cách kiểm soát hậu quả.

## 7. PATCH: idempotent hay không phụ thuộc định dạng và thao tác

PATCH áp dụng thay đổi từ **patch document**. Trong HTTP, PATCH **không được mặc định coi là idempotent** vì định dạng patch có thể biểu diễn thay đổi cộng dồn hoặc phụ thuộc trạng thái hiện tại.

### 7.1. JSON Patch đặt cùng giá trị

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

Nếu `displayName` hiện hữu, áp dụng lại `replace` thành cùng giá trị có thể không tích lũy thêm thay đổi ở trường ấy. Nhưng patch này vẫn có thể gặp precondition, validation, nghiệp vụ hoặc concurrency khi lặp lại. **Không nâng tính chất này thành bảo đảm mặc định của method PATCH.**

### 7.2. JSON Patch thêm phần tử vào cuối mảng

```http
PATCH /carts/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"add","path":"/items/-","value":"KB-01"}]
```

Nếu server nhận hai lần, mảng `items` có thể chứa `"KB-01"` hai lần. Đây là ví dụ **không idempotent**.

### 7.3. JSON Merge Patch và các giới hạn

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"timezone":"Asia/Ho_Chi_Minh"}
```

Trong một trạng thái object ổn định, lặp lại Merge Patch đặt cùng giá trị thường không tích lũy thay đổi. Nhưng Merge Patch có quy tắc riêng như `null` nghĩa là xóa thuộc tính và mảng bị thay cả mảng; server vẫn có thể có concurrency/tác dụng phụ. Idempotency của một workflow phải được xác định theo **toàn bộ hợp đồng và tác động được yêu cầu**, không chỉ theo hình thức JSON.

**JSON Patch** (`application/json-patch+json`) và **JSON Merge Patch** (`application/merge-patch+json`) là hai định dạng khác nhau. Không thể đổi mỗi header `Content-Type` rồi mong cùng body được hiểu tương đương.

### 7.4. Atomicity khác idempotency

Theo RFC 5789, PATCH phải được áp dụng **nguyên tử**: nếu không thể áp dụng toàn bộ tập thay đổi, server không được để lại thay đổi nửa chừng. Điều đó khác idempotency:

- **Atomicity:** một PATCH gồm nhiều bước → tất cả thành công hoặc không gì được áp dụng.
- **Idempotency:** nhiều PATCH giống hệt nhau → tác động được yêu cầu so với một PATCH thế nào?

Một PATCH có thể atomic nhưng vẫn thêm cùng phần tử vào mảng hai lần khi gửi hai request.

## 8. Conditional requests: If-Match, ETag và lost update

Idempotency **không tự bảo vệ khỏi thay đổi xen kẽ của client khác**. Muốn thay thế/xóa đúng phiên bản mà người dùng đã xem, dùng **conditional request** khi API hỗ trợ.

### 8.1. PUT có điều kiện với ETag mạnh

Giả sử GET trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan","timezone":"UTC"}
```

Client muốn thay thế representation và chỉ chấp nhận nếu tài nguyên vẫn ở phiên bản v7:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "profile-v7"
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

Nếu ETag mạnh hiện tại khớp và server chấp nhận, PUT cập nhật thành công, ví dụ:

```http
HTTP/1.1 204 No Content

```

**`If-Match` yêu cầu so khớp mạnh (*strong comparison*)**. ETag yếu như `W/"profile-v7"` không phù hợp để bảo vệ cập nhật bằng `If-Match`.

### 8.2. Khi retry cùng PUT có điều kiện trả 412

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: PUT /profiles/u42 + If-Match "v7" + state S
    S->>D: Commit state S, ETag đổi thành v8
    D-->>S: Thành công
    Note over S,C: Response thành công bị mất trên mạng
    C->>S: Retry y hệt PUT + If-Match "v7" + state S
    S-->>C: 412 Precondition Failed (v7 không còn khớp)
    Note over C: GET để kiểm tra liệu state S đã được áp dụng
```

**`412` không chứng minh lần PUT đầu tiên thất bại.** Nó chỉ cho biết precondition của lượt hiện tại không đạt trong trường hợp thông thường. Sau khi PUT lần đầu thành công, ETag có thể đổi, làm cho request *y hệt* ở lượt retry bị từ chối.

Tình huống này **không mâu thuẫn với idempotency của PUT**: request vẫn thể hiện ý định thiết lập trạng thái, còn precondition ngăn nó thực hiện khi trạng thái hiện tại không còn phù hợp. Khi không chắc, client GET lại, đối chiếu representation và quyết định có cần một thao tác mới hay không.

*Lưu ý chuẩn:* RFC 9110 còn cho phép một số cách phản hồi thành công khi server xác minh thay đổi được yêu cầu đã hoàn tất trước đó dù precondition không còn đúng. Vì vậy không cứng nhắc dựa vào một status duy nhất để kết luận mọi retry; hợp đồng API phải nêu cách đối soát phù hợp.

### 8.3. DELETE có điều kiện cũng cần đối soát

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com
If-Match: "document-v4"

```

Nếu một client khác đã chỉnh sửa tài liệu lên v5, DELETE nên không xóa tài liệu mới và có thể trả `412`. Nếu request đầu đã xóa thành công nhưng response mất, retry có thể nhận `404` hoặc `412` tùy trạng thái và cách xử lý precondition. **Không bỏ If-Match chỉ để retry**, vì URI có thể đã được dùng cho nội dung mới.

### 8.4. If-None-Match: * để tạo mới mà không ghi đè

Khi client muốn dùng PUT **chỉ tạo nếu URI chưa có representation hiện tại**:

```http
PUT /documents/http-guide HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-None-Match: *
Content-Length: 40

{"title":"HTTP guide","published":false}
```

Nếu URI chưa tồn tại và API cho phép tạo bằng PUT, server có thể trả `201 Created`. Nếu URI đã tồn tại, `412 Precondition Failed` là kết quả thông thường. Điều kiện này không phải idempotency key: nó giới hạn **thời điểm thao tác được phép áp dụng**, chứ không ghi nhớ toàn bộ kết quả nghiệp vụ của các lượt request.

## 9. Vì sao retry trở nên khó khi mất response?

HTTP giao tiếp qua các kết nối và intermediary. Client có thể gửi request, server commit xong, nhưng **response bị mất**. Khi client timeout, nó không biết request ban đầu đã thực thi đến đâu.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant S as Server
    C->>P: POST /orders
    P->>S: Chuyển request tới origin
    Note over S: Tạo đơn hàng và commit thành công
    S--xP: Response thất lạc hoặc kết nối lỗi
    P--xC: Client chỉ biết timeout/502/504 tùy trường hợp
    Note over C: Không thể kết luận đơn hàng chưa được tạo
```

Phải phân biệt:

- **Lỗi trước khi request được gửi đi**: có thể biết chắc server không nhận request nếu client có bằng chứng đáng tin cậy về thời điểm thất bại.
- **Lỗi trong khi gửi body hoặc chờ response**: request có thể đã đến server một phần hoặc toàn bộ.
- **Lỗi sau khi server commit nhưng trước khi client nhận response**: server đã đổi trạng thái dù client không thấy status thành công.
- **Gateway gửi `502`/`504`**: đây là HTTP response thực từ gateway, nhưng không chứng minh origin đã rollback hoặc chưa xử lý.

### 9.1. Nguyên tắc retry của HTTP

Theo RFC 9110, client có thể có chính sách **tự động retry** với idempotent methods sau các lỗi giao tiếp nhất định vì nhiều request giống nhau không được yêu cầu tích lũy tác động. Nhưng với **non-idempotent method**, client không nên tự retry trừ khi có bằng chứng method đó thực tế idempotent theo hợp đồng hoặc biết request đầu chưa hề được áp dụng.

Điều này **không có nghĩa mọi lỗi của GET/PUT/DELETE phải được retry**. Tùy status, thời hạn tác vụ, biến động dữ liệu, quyền và tài nguyên server, retry có thể không cần hoặc còn gây hại.

### 9.2. Bảng quyết định ban đầu

| Tình huống | Có thể retry y hệt không? | Lưu ý |
|---|---|---|
| GET/HEAD bị lỗi kết nối thoáng qua | Thường có thể, giới hạn số lần | Safe/idempotent, nhưng vẫn tốn tài nguyên |
| PUT vô điều kiện bị timeout | Có thể cân nhắc, nhưng xét concurrency | Có thể ghi đè cập nhật của client khác xen giữa |
| PUT có `If-Match` cũ bị timeout | Không bỏ điều kiện; đối soát khi gặp `412` | Lần đầu có thể đã commit |
| DELETE vô điều kiện bị timeout | Có thể cân nhắc, nhưng cẩn thận tái sử dụng URI | Có thể xóa tài nguyên mới nếu URI bị tái sử dụng |
| DELETE có `If-Match` bị timeout | Giữ điều kiện và xác minh trạng thái | `404`/`412` sau retry chưa đủ kết luận lần đầu |
| POST thanh toán/tạo đơn bị timeout | **Không retry mù** | Dùng idempotency key/tra cứu operation |
| PATCH thêm phần tử mảng bị timeout | **Không retry mù** | Có thể thêm trùng |
| `400`/`401`/`403`/`415` do request sai | Thường không retry y hệt | Sửa cú pháp, quyền hoặc media type |
| `429`/`503` | Xem `Retry-After` và chính sách | Chờ không đồng nghĩa retry unsafe là an toàn |
| `502`/`504` từ gateway | Kết quả origin có thể chưa rõ | Đối soát thao tác có side effect |

### 9.3. Backoff, deadline và Retry-After

Một chính sách retry phù hợp thường có:

1. **Giới hạn số lần thử** thay vì lặp vô hạn.
2. **Exponential backoff** và độ ngẫu nhiên nhỏ (*jitter*) để giảm nguy cơ nhiều client thử lại cùng lúc.
3. **Tổng deadline** theo trải nghiệm người dùng hoặc job.
4. **Tôn trọng `Retry-After`** ở các response phù hợp như `429` hoặc `503`, khi server gửi.
5. **Bộ phân loại lỗi**: phân biệt transport exception, HTTP status và lỗi validation/business.
6. **Quan sát kết quả** bằng request ID, ETag, operation ID hoặc idempotency key khi có.
7. **Điều kiện an toàn cho retry**: không dùng backoff như một cách thay thế bảo vệ non-idempotent operations.

**`Retry-After: 10` chỉ gợi ý khi nào thử lại**, không bảo đảm retry POST hoặc PATCH sẽ không gây trùng nghiệp vụ.

## 10. Retry qua redirect: một request mới không nhất thiết có tác động giống hệt

HTTP redirect tạo **một request mới** đến URI được chỉ bởi `Location`, nên cần xem method có thay đổi và body có được gửi lại không.

| Status | Ý nghĩa | Tác động đến method khi theo redirect |
|---|---|---|
| `301 Moved Permanently` | URI chuyển lâu dài | Có quy tắc tương thích đặc biệt cho POST ở một số client; kiểm tra hành vi |
| `302 Found` | Redirect tạm thời | Có quy tắc lịch sử đổi POST thành GET; không dựa vào suy đoán |
| `303 See Other` | Hướng client đọc kết quả qua URI khác | Thường chuyển sang GET để truy xuất kết quả |
| `307 Temporary Redirect` | Redirect tạm thời | **Không đổi method** |
| `308 Permanent Redirect` | Redirect lâu dài | **Không đổi method** |

### 10.1. POST/Redirect/GET (PRG)

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 OK + representation
    Note over C: Refresh trang xác nhận gọi GET, không gọi lại POST
```

PRG tách thao tác tạo đơn hàng (POST, không idempotent mặc định) khỏi việc xem kết quả (GET, safe/idempotent). Nó **không tự bảo vệ khỏi double submit hoặc retry do mất response trước khi nhận `303`**; API vẫn cần chiến lược chống trùng nếu nghiệp vụ quan trọng.

### 10.2. 307/308 giữ method, nhưng rủi ro vẫn còn

Nếu server trả `307` hoặc `308` khi client gửi PUT, request tiếp theo giữ PUT và body. Nhưng **URI đích đã thay đổi**, nên đây không còn là một request hoàn toàn giống hệt về target. Với POST/PATCH non-idempotent, việc tự gửi lại body đến một URI khác còn cần kiểm tra hợp đồng và khả năng body được phát lại.

Không tự follow redirect tới host không đáng tin cậy với `Authorization` hoặc body nhạy cảm. Chọn chính sách redirect phù hợp với HTTP client; idempotency không trao quyền bỏ qua kiểm soát đích.

## 11. Caching: idempotency không quyết định khả năng tái sử dụng response

Một response GET thường có thể cache theo `Cache-Control`, `ETag`, `Last-Modified`, `Vary` và các quy tắc HTTP caching. Nhưng **cùng một method idempotent không đồng nghĩa response được phép cache**.

### 11.1. GET conditional và 304 Not Modified

```http
GET /catalog/items HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

Nếu bản hiện tại vẫn khớp:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=60

```

`304` không có response body; nó hỗ trợ tái sử dụng representation từ cache. GET vẫn idempotent dù nhận `200` ở lượt đầu và `304` ở lượt sau. **Status có thay đổi không làm thay đổi thuộc tính method.**

### 11.2. PUT và DELETE làm cache cũ không còn hợp lệ

Theo RFC 9111, cache quan sát **non-error response** cho unsafe request như PUT/DELETE phải vô hiệu hóa các stored responses đối với target URI theo quy tắc áp dụng. Vì vậy PUT/DELETE có thể ảnh hưởng dữ liệu cache được dùng cho GET sau đó, dù **chính response PUT/DELETE không cacheable**.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant S as Origin
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42
    S-->>K: 200 + ETag "v7" + body cũ
    K-->>C: 200 + body cũ
    C->>K: PUT /profiles/u42 + body mới
    K->>S: PUT /profiles/u42 + body mới
    S-->>K: 204 No Content
    Note over K: Invalidate GET/HEAD đã cache tại target URI
    K-->>C: 204 No Content
    C->>K: GET /profiles/u42
    K->>S: GET vì representation cũ không còn hợp lệ
    S-->>K: 200 + body mới
```

Trong thực tế cache nhiều tầng, nếu request PUT đi qua một đường khác không được cache quan sát, một CDN vẫn có thể giữ bản GET cũ. Điều này là vấn đề consistency/invalidation của hệ thống, **không làm PUT mất thuộc tính idempotent**.

### 11.3. Content negotiation và Vary

| Header | Vai trò |
|---|---|
| Request `Accept` | Client chọn kiểu response mong muốn |
| Request `Accept-Language` | Client ưu tiên ngôn ngữ |
| Request `Accept-Encoding` | Client chấp nhận content coding |
| Request `Content-Type` | Định dạng body gửi lên đối với method có body |
| Response `Content-Type` | Định dạng response body thực tế |
| Response `ETag` | Validator của representation |
| Response `Cache-Control` | Chính sách lưu/tái sử dụng response |
| Response `Vary` | Header request nào ảnh hưởng chọn representation |

Hai request GET khác `Accept-Language` có thể nhận nội dung khác nhau mà vẫn idempotent. Cũng không được đồng nhất request `Content-Type: application/json` với response `Accept: application/json`: đây là hai chiều giao tiếp khác nhau.

**Cảnh báo dữ liệu riêng tư:** GET safe/idempotent vẫn có thể trả dữ liệu nhạy cảm. Cần kiểm tra authorization và `Cache-Control: private`/`no-store` khi phù hợp; idempotency không thay thế bảo mật cache.

## 12. HTTP/1.1, HTTP/2 và HTTP/3: transport không đổi ngữ nghĩa lũy đẳng

Các phiên bản HTTP thay đổi cách truyền thông điệp nhưng **không thay đổi định nghĩa method**.

| Phiên bản | Hình thức truyền | Liên hệ với retry |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; framing bằng `Content-Length` hoặc `Transfer-Encoding: chunked` theo trường hợp | Kết nối bị cắt giữa chừng có thể khiến client không biết server đã xử lý đến đâu |
| **HTTP/2** | Pseudo-headers và DATA/HEADERS frames trên nhiều stream qua TCP | Một stream lỗi/đóng không tự cho biết transaction nghiệp vụ đã commit hay chưa |
| **HTTP/3** | HTTP streams qua QUIC | Sự cố stream/kết nối vẫn cần phân biệt transport result với ứng dụng đã xử lý |

Ví dụ pseudo-header của một PUT trong HTTP/2/HTTP/3:

```text
:method = PUT
:scheme = https
:authority = api.example.com
:path = /profiles/u42
content-type = application/json
```

Body có thể được truyền qua nhiều frame, không tương ứng một lần đọc socket. Tính lũy đẳng thuộc **ngữ nghĩa method/request**, không được quyết định bởi TCP retransmission, HTTP/2 stream hay QUIC packet.

**TCP tự truyền lại packet không phải là client phát lại một HTTP request mới.** Đó là cơ chế tầng vận chuyển. Khi HTTP client quyết định gửi **một request HTTP thứ hai**, đặc tính idempotent và điều kiện của ứng dụng mới trở thành vấn đề trực tiếp.

### 12.1. Content-Length là số byte, không phải số lần retry

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

`Content-Length` mô tả số octet request body trong ví dụ ASCII. Nó không nói gì về số lần server đã xử lý. Với body Unicode tiếng Việt, byte UTF-8 có thể nhiều hơn số ký tự; nên để thư viện HTTP tính framing.

Không tự dựng HTTP/1.1 với `Content-Length` sai hoặc cùng lúc có các framing header mâu thuẫn; lỗi này có thể làm server đọc thiếu/thừa body và gây rủi ro request smuggling. HTTP client/framework chuẩn nên đảm nhận việc đóng gói thông điệp.

### 12.2. Lỗi ở đâu thì có HTTP status?

- **DNS/TCP/QUIC/TLS lỗi trước khi nhận response:** client không có HTTP status hợp lệ.
- **Gateway trả `502` hoặc `504`:** có response HTTP từ gateway, nhưng trạng thái xử lý của origin có thể chưa rõ.
- **Origin trả `412`, `409` hoặc `200`:** có HTTP response; đọc ý nghĩa status và error body.
- **Client mất response sau server commit:** có thể cần xác minh bằng GET, ETag, operation ID hoặc idempotency key.

Không dùng một ngoại lệ mạng duy nhất để kết luận server đã rollback.

## 13. An toàn nghiệp vụ: idempotency không phải authentication hay exactly-once

Idempotency là một công cụ thiết kế quan trọng, nhưng cần đặt cạnh:

1. **Authentication:** xác định caller; một request idempotent từ người không có quyền vẫn phải bị từ chối.
2. **Authorization:** kiểm tra caller có quyền thay thế/xóa đúng tài nguyên và tenant hay không.
3. **CSRF:** nếu ứng dụng dùng cookie trong browser, thao tác unsafe như PUT/DELETE/POST cần kiểm soát CSRF phù hợp. Idempotent PUT **không tự chống CSRF**.
4. **CORS:** chính sách browser cho cross-origin request/response, không phải bằng chứng quyền nghiệp vụ.
5. **TLS:** bảo vệ request/response trên đường truyền; method idempotent không tự mã hóa body.
6. **Transaction và uniqueness:** kiểm soát commit, cạnh tranh, định danh nghiệp vụ duy nhất và duplicate downstream.
7. **Logging/audit:** phân biệt request gửi nhiều lần với operation đã được thực hiện, giữ request ID và dấu vết an toàn.
8. **Idempotency-key scope:** không cho người gọi khác dùng cùng key để xem kết quả nhạy cảm; ràng buộc key với identity/tenant và nội dung liên quan theo hợp đồng.
9. **Timeout và retry policy:** không dùng retry vô hạn hoặc gửi lại request khi đã hết hạn nghiệp vụ.

### 13.1. Các mức bảo đảm thường bị đánh đồng

```text
Idempotent method:
  "Lặp cùng yêu cầu không chủ đích tích lũy hiệu ứng của method."

API-level deduplication:
  "Cùng operation key được xử lý theo quy tắc chống trùng của dịch vụ."

Exactly-once end-to-end:
  "Tác dụng nghiệp vụ qua các thành phần chỉ xảy ra một lần."
  → Cần nhiều bảo đảm riêng, không tự có nhờ HTTP method/key.
```

Một server có thể xử lý PUT đúng chuẩn nhưng phát hai event cho hai lần nhận request; consumer nếu tạo hai email mà không deduplicate thì người dùng vẫn nhận hai email. Muốn ngăn điều đó, thiết kế luồng event và consumer theo idempotent processing/outbox/deduplication phù hợp.

## 14. Thực hành với cURL: quan sát effect và response khác nhau

Các host `example.com`/`api.example.com` chỉ minh họa; **không chạy PUT/DELETE trên tài nguyên production** để kiểm tra bài học. Dùng môi trường test với quyền rõ ràng.

### 14.1. PUT cùng representation hai lần

```bash
# PUT lần một (có thể tạo hoặc thay thế)
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'

# Gửi lại chính request (chỉ thực hành trên tài nguyên test)
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'
```

Quan sát status có thể khác nhưng representation cuối cùng ở URI vẫn được yêu cầu giống nhau. **Không kết luận API idempotent chỉ từ hai response** nếu hệ thống có side effect phức tạp; cần kiểm tra cả hợp đồng và trạng thái nghiệp vụ.

### 14.2. GET sau PUT để quan sát trạng thái

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/profiles/u42'
```

GET giúp đối soát trạng thái hiện tại sau PUT khi client cần xác minh kết quả. Nếu GET đọc từ cache/replica trễ, phải xét mô hình consistency của hệ thống, không tự coi response cũ là bằng chứng PUT thất bại.

### 14.3. PUT có If-Match và create-only

```bash
# Lấy ETag thật từ GET trước khi dùng If-Match
curl -i 'https://api.example.com/profiles/u42'

# Ví dụ nếu GET trả ETag: "profile-v7"
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'

# Chỉ tạo khi chưa có tài nguyên (nếu endpoint hỗ trợ create-by-PUT)
curl -i -X PUT 'https://api.example.com/documents/http-guide' \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data-binary '{"title":"HTTP guide","published":false}'
```

`If-Match` bảo vệ phiên bản, `If-None-Match: *` bảo vệ create-only. Đây là các precondition của HTTP, **không phải lệnh retry tự động**.

### 14.4. DELETE có điều kiện và chỉ trên môi trường test

```bash
curl -i -X DELETE \
  'https://api.example.com/documents/http-guide' \
  -H 'If-Match: "document-v4"'
```

Giá trị ETag giả định chỉ minh họa. Trước khi dùng thật phải lấy ETag hiện tại theo hợp đồng API và xác minh được phép xóa tài nguyên. Không thử gửi lặp DELETE vô điều kiện lên môi trường thật để “xem có idempotent không”.

### 14.5. Quan sát redirect và timeout

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/catalog/latest'
```

`-v` giúp xem kết nối, request/response headers và redirect; `--max-time` giới hạn thời gian. Với request unsafe, timeout **không chứng minh giao dịch chưa thực hiện**. Khi cần theo redirect, chọn `-L` có chủ đích sau khi kiểm tra URI đích và phương thức được giữ/đổi.

Trong Windows PowerShell 5.1, gọi `curl.exe` để dùng cURL thực thay vì alias `curl`. Dấu `\` nối dòng trong ví dụ dùng shell Unix; trên PowerShell có thể viết một dòng hoặc dùng cú pháp nối dòng tương ứng.

## 15. Java HttpClient (Java 11+): điều kiện phiên bản và xử lý kết quả chưa rõ

Java `HttpClient` có `.PUT(...)`, `.DELETE()`, `.GET()` và hỗ trợ header `If-Match`. Ví dụ minh họa một luồng đọc rồi PUT có điều kiện; **không tự retry khi gặp IOException**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ConditionalPutExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("https://api.example.com/profiles/u42");
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest get = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> current = client.send(
                get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (current.statusCode() != 200) {
            System.out.println("GET chưa thành công: " + current.statusCode());
            return;
        }

        String etag = current.headers()
                .firstValue("ETag").orElse(null);
        if (etag == null || etag.startsWith("W/")) {
            System.out.println("Cần ETag mạnh trước khi cập nhật có điều kiện.");
            return;
        }

        // Ví dụ: representation đầy đủ theo hợp đồng tài nguyên.
        String json = "{\"displayName\":\"Linh\","
                + "\"timezone\":\"Asia/Ho_Chi_Minh\"}";

        HttpRequest put = HttpRequest.newBuilder()
                .uri(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("If-Match", etag)
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    put, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            int status = response.statusCode();

            if (status == 200 || status == 204) {
                System.out.println("PUT thành công: " + status);
            } else if (status == 412) {
                System.out.println(
                        "Precondition thất bại: GET lại và đối chiếu trạng thái.");
            } else if (status == 409) {
                System.out.println("Xung đột trạng thái tài nguyên.");
            } else {
                System.out.println("Cần xử lý status: " + status);
            }
        } catch (IOException e) {
            System.out.println("Không xác định được PUT đã commit hay chưa.");
            System.out.println("Cần GET/đối soát thay vì retry mù.");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.out.println("Luồng bị ngắt; cần đối soát nếu cần.");
        }
    }
}
```

**Phân tích:**

- `.GET()` đọc representation và ETag; GET safe/idempotent nhưng response có thể thay đổi nếu tài nguyên được cập nhật.
- `.PUT(...)` gửi representation mới đến URI đích. Việc thay thế trạng thái là idempotent theo method.
- `.header("If-Match", etag)` yêu cầu update dựa trên đúng phiên bản mạnh đã đọc.
- `statusCode()` chỉ có khi nhận được response HTTP; `412` yêu cầu giải quyết conflict, không chứng minh lần ghi trước đó chưa thành công.
- `IOException` có thể xuất hiện sau khi request đã gửi và server đã commit; không tự tạo một retry vô điều kiện.
- `Redirect.NEVER` giúp ứng dụng quan sát chuyển hướng thay vì tự phát lại body đến đích khác.
- Đoạn code mang tính minh họa; URI giả định không bảo đảm tồn tại. Trong sản phẩm thật, cần parse/validate representation đầy đủ và áp dụng schema, quyền, logging cũng như timeout phù hợp.

### 15.1. Vì sao không dùng một vòng lặp retry catch IOException đơn giản?

Ví dụ dưới đây là **mẫu nguy hiểm đối với POST thanh toán**:

```java
// Phản ví dụ, KHÔNG áp dụng cho nghiệp vụ có tác dụng phụ.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        client.send(paymentPost, HttpResponse.BodyHandlers.discarding());
        break;
    } catch (IOException e) {
        // Sai nếu request trước đó đã được xử lý nhưng response mất.
    }
}
```

Thay vào đó, cần xác định hợp đồng idempotency key, trạng thái transaction và phương thức tra cứu operation trước khi retry. Một vòng lặp kỹ thuật **không tự tạo idempotency**.

## 16. Bảng status code trong tình huống retry và lũy đẳng

| Status | Tình huống thường gặp | Vì sao không thể suy idempotency chỉ từ status? |
|---|---|---|
| `200 OK` | GET/PUT/POST thành công và có kết quả | POST tạo lệnh vẫn có thể không idempotent |
| `201 Created` | PUT tạo tại URI hoặc POST tạo resource mới | PUT lần sau có thể trả 200/204; POST lặp có thể tạo ID mới |
| `202 Accepted` | Thao tác được nhận để xử lý về sau | Chưa biết job đã hoàn tất hoặc bị lặp |
| `204 No Content` | PUT/DELETE thành công, không gửi body | Không nói gì về side effect downstream hoặc trạng thái sau retry |
| `304 Not Modified` | Conditional GET có cache validator phù hợp | GET idempotent, response khác lượt trước vẫn hợp lệ |
| `400 Bad Request` | Request sai cú pháp/không hợp lệ | Retry y hệt không sửa lỗi |
| `401` / `403` | Xác thực hoặc phân quyền không phù hợp | Idempotent không cấp quyền cho client |
| `404 Not Found` | Resource không tìm thấy/không được tiết lộ | Có thể là DELETE lặp hoặc URI sai từ đầu |
| `409 Conflict` | Xung đột với trạng thái hiện tại | Cần hiểu nghiệp vụ trước khi gửi lại |
| `412 Precondition Failed` | If-Match/If-None-Match không còn đạt | Lượt đầu có thể đã commit; cần đối soát |
| `429 Too Many Requests` | Rate limit | Retry sau chờ vẫn cần xem method có an toàn để retry không |
| `500` / `502` / `503` / `504` | Lỗi server/gateway/upstream | Origin có thể đã xử lý request trước khi response lỗi |

**Đọc cả headers và body lỗi**: `Location`, `ETag`, `Retry-After`, `Content-Type` và operation ID (nếu API định nghĩa) có thể giúp xác định bước tiếp theo. Không dùng bảng status như phép thử thay cho kiểm tra hiệu ứng nghiệp vụ thực tế.

## 17. Tình huống tự kiểm tra

**Câu 1.** Một PUT cùng URI và cùng body trả `201 Created` lần đầu, `204 No Content` lần sau. Có mất tính idempotent không?

*Đáp án:* Không. Idempotency nói về tác động được yêu cầu lên server, không đòi hỏi response status giống nhau. PUT lần đầu tạo mới, lần sau thay cùng trạng thái.

**Câu 2.** DELETE lần một trả `204`, lần hai `404`. Điều này có chứng minh server xử lý sai không?

*Đáp án:* Không. Sau khi quan hệ của tài nguyên với chức năng hiện tại đã bị gỡ, request lặp có thể nhận `404`; điều đó không tự mâu thuẫn với idempotency.

**Câu 3.** GET trả dữ liệu khác ở hai thời điểm vì admin vừa sửa sản phẩm. GET còn idempotent không?

*Đáp án:* Có. GET vẫn chỉ yêu cầu đọc. Tài nguyên có thể thay đổi do tác nhân khác giữa hai lượt.

**Câu 4.** PUT là idempotent; có thể coi nó safe và để browser prefetch không?

*Đáp án:* Không. PUT không safe vì yêu cầu thay đổi trạng thái; safe và idempotent là hai thuộc tính khác nhau.

**Câu 5.** POST đặt hàng bị timeout ngay sau khi server commit. Client có thể gửi lại POST giống hệt mà không cần kiểm tra không?

*Đáp án:* Không. POST không idempotent mặc định; server có thể tạo đơn hàng thứ hai. Cần idempotency key theo hợp đồng hoặc đối soát operation.

**Câu 6.** Client gửi PUT có `If-Match: "v7"`, server áp dụng thành công và đổi ETag. Response bị mất; retry y hệt nhận `412`. Lần đầu có chắc thất bại không?

*Đáp án:* Không. Lần đầu có thể đã thành công và làm ETag cũ không còn khớp. GET lại để xác minh trạng thái; không bỏ precondition để ép ghi.

**Câu 7.** Một API xử lý `PUT /counter/increment` bằng tăng 1 mỗi lần nhận. Có đúng ngữ nghĩa idempotent của PUT không?

*Đáp án:* Không phù hợp. Lặp cùng request tích lũy giá trị. Có thể dùng POST cho lệnh cộng hoặc thiết kế thao tác thiết lập trạng thái với concurrency control.

**Câu 8.** PATCH JSON Patch dùng `add /items/-` để thêm phần tử. Gửi lại cùng patch có chắc vô hại không?

*Đáp án:* Không. Lặp lại có thể thêm phần tử thứ hai. PATCH không mặc định idempotent.

**Câu 9.** POST dùng `Idempotency-Key` bất kỳ nhưng server không xử lý header đó. Có đạt idempotency không?

*Đáp án:* Không. Key chỉ hữu ích khi hợp đồng API và triển khai server hỗ trợ kiểm tra/ghi nhận kết quả trùng.

**Câu 10.** Server trả `Retry-After: 10` kèm `503` cho một POST thanh toán. Có nghĩa 10 giây sau gửi lại sẽ không trùng giao dịch không?

*Đáp án:* Không. Header gợi ý thời gian chờ; không thay thế cơ chế chống trùng và đối soát kết quả.

**Câu 11.** PUT có `If-None-Match: *` nhận `412` lần thứ hai. Có nghĩa method PUT mất idempotency?

*Đáp án:* Không. Create-only precondition khiến việc tạo lặp bị từ chối khi tài nguyên đã tồn tại; tác động được yêu cầu không bị tích lũy.

**Câu 12.** Response GET có thể cache, còn response PUT thì không. Điều đó có nghĩa chỉ GET idempotent?

*Đáp án:* Không. Cacheability là thuộc tính khác. PUT cũng idempotent, nhưng response PUT không cacheable theo HTTP Semantics.

**Câu 13.** Server phát hai email thông báo khi nhận hai PUT giống nhau. Có thể bảo đảm “exactly once” chỉ nhờ PUT không?

*Đáp án:* Không. Tính idempotent của method không tự deduplicate mọi side effect ở email service. Cần cơ chế xử lý event/lệnh trùng riêng.

**Câu 14.** Client thấy `504 Gateway Timeout` sau DELETE. Có thể chắc chắn origin chưa xóa không?

*Đáp án:* Không. Gateway có thể timeout khi origin đã commit. Cần kiểm tra trạng thái/định danh trước khi quyết định retry.

**Câu 15.** Một request GET bị TCP retransmit ở tầng mạng. Có phải client đã gửi hai GET HTTP mới?

*Đáp án:* Không nhất thiết. TCP retransmission là cơ chế gửi lại các đoạn dữ liệu ở tầng truyền tải, khác việc HTTP client tạo một lượt request mới.

**Câu 16.** Một DELETE vô điều kiện lặp lại có thể xóa tài nguyên mới tại cùng URI sau khi client khác tạo lại. Vậy tại sao DELETE vẫn idempotent?

*Đáp án:* Idempotency nói về ý định của những request giống nhau, không bảo đảm hệ thống không có thay đổi xen kẽ. Dùng định danh ổn định, `If-Match` hoặc policy hạn chế tái sử dụng URI để bảo vệ tài nguyên mới.

## 18. Ghi nhớ để áp dụng

**Idempotent = lặp nhiều request giống hệt nhau có cùng hiệu ứng được yêu cầu như một request.** Thuộc tính này **không** hứa response/status giống nhau, không tạo log/audit, không có thay đổi cạnh tranh, không có lỗi mạng, hay đảm bảo exactly-once xuyên qua mọi thành phần. Theo HTTP Semantics, **GET, HEAD, OPTIONS, TRACE, PUT và DELETE là idempotent**. **POST, PATCH và CONNECT không có bảo đảm mặc định**; một API có thể thiết kế hành vi chống trùng riêng.

Khi request thất bại hoặc timeout, phân biệt **status HTTP thực sự** với **lỗi trước khi nhận response**. Một origin có thể đã commit dù client không nhận status. Với PUT/DELETE, cân nhắc retry trong giới hạn nhưng kiểm tra concurrency, `If-Match`, URI tái sử dụng và trạng thái hiện tại. Với POST/PATCH có tác dụng lặp, cần idempotency key, operation ID hoặc cơ chế đối soát theo hợp đồng API thay vì retry mù.

Để giao tiếp client-server đúng ngữ nghĩa, hãy đọc **method + URI + headers + body**, theo dõi **status + response headers**, hiểu cache, redirect, content negotiation và sự khác biệt HTTP/1.1–HTTP/3. Tính lũy đẳng giúp thiết kế hệ thống chịu lỗi tốt hơn nhưng **chỉ hiệu quả khi server thực thi ngữ nghĩa method đúng và quản lý side effects một cách nhất quán**.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics, mục 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): định nghĩa idempotent và hướng dẫn retry.
- [RFC 9110 — mục 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): safe và tác dụng phụ ngoài hiệu ứng được yêu cầu.
- [RFC 9110 — mục 9.2.3 Methods and Caching](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.3): phân biệt idempotency với caching.
- [RFC 9110 — mục 9.3 Method Definitions](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3): GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS và TRACE.
- [RFC 9110 — mục 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): `ETag`, `If-Match` và `If-None-Match`.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `201`, `204`, `409`, `412`, `429`, `5xx` và các mã khác.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, invalidation sau unsafe method và cache validators.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html) và [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): ngữ nghĩa PATCH và các định dạng patch.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cùng ngữ nghĩa HTTP qua các cơ chế truyền khác nhau.
