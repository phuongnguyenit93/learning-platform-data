# Thiết kế cập nhật có điều kiện khi nhiều phía cùng chỉnh sửa dữ liệu

Trong một hệ thống tích hợp, cùng một tài nguyên có thể được cập nhật từ nhiều nơi: nhân viên thay đổi thông tin trên trang quản trị, hệ thống ERP đồng bộ giá bán, ứng dụng đối tác sửa mô tả và một tiến trình nền điều chỉnh trạng thái. Nếu hai bên cùng đọc dữ liệu cũ rồi lần lượt ghi lại, cập nhật sau có thể **âm thầm ghi đè** công việc của bên trước. Đây là lỗi *lost update* — một vấn đề về tính đúng đắn của hợp đồng API, không chỉ là lỗi hiển thị.

Bài học sử dụng một tình huống xuyên hệ thống để thiết kế API cập nhật có điều kiện (*conditional update*). Trọng tâm gồm HTTP `ETag` và `If-Match`, mã trạng thái khi xung đột, cách xử lý ở cơ sở dữ liệu, lựa chọn `PUT`/`PATCH`, khôi phục sau lỗi mạng và kiểm thử hợp đồng giữa các client. Mục tiêu là tạo ra một thiết kế mà **mọi người gọi đều biết khi nào dữ liệu mình đọc đã lỗi thời**, đồng thời dịch vụ nghiệp vụ vẫn kiểm soát quyền và quy tắc cập nhật.

## 1. Tình huống: ERP và CMS cùng chỉnh sửa một sản phẩm

Giả sử Product service quản lý một sản phẩm:

```json
{
  "id": "p-42",
  "name": "Bình giữ nhiệt",
  "description": "Giữ nhiệt 6 giờ",
  "price": {
    "amount": 380000,
    "currency": "VND"
  },
  "status": "active"
}
```

Lúc 09:00, hệ thống **ERP** và giao diện quản trị nội dung (**CMS**) đều tải phiên bản 17 của tài nguyên. ERP dự kiến đổi giá thành 365.000 VND; CMS dự kiến đổi mô tả thành “Giữ nhiệt 8 giờ”.

Nếu API chấp nhận cập nhật vô điều kiện, một chuỗi thao tác có thể xảy ra:

| Thời điểm | ERP | CMS | Trạng thái có thể xảy ra ở server |
| --- | --- | --- | --- |
| T0 | Đọc giá 380.000, mô tả 6 giờ | Đọc cùng dữ liệu | Phiên bản 17 |
| T1 | Gửi tài nguyên đầy đủ với giá 365.000 | Chưa lưu | Giá 365.000, mô tả 6 giờ |
| T2 | — | Gửi bản dữ liệu cũ nhưng sửa mô tả thành 8 giờ | Giá bị ghi lại 380.000, mô tả 8 giờ |
| T3 | Tưởng giá mới đã được lưu | Tưởng mô tả đã cập nhật | Thay đổi giá của ERP bị mất |

Đây là nguy cơ rõ nhất với `PUT` thay thế toàn bộ trạng thái tài nguyên, nhưng `PATCH` cũng có thể gây lỗi khi cùng sửa một trường, khi thay đổi phụ thuộc vào giá trị cũ hoặc khi server tính toán dựa trên snapshot không còn mới.

**Yêu cầu nghiệp vụ:** Không bên nào được ghi đè âm thầm một phiên bản đã thay đổi sau thời điểm họ đọc. Client phải được biết cập nhật của mình bị từ chối vì dữ liệu đã cũ, có thể đọc bản mới và quyết định gửi lại thay đổi.

## 2. Ba chiến lược cạnh tranh và lựa chọn cho bài toán

| Chiến lược | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| *Last write wins* | Request đến sau ghi đè kết quả đến trước | Dễ triển khai nhưng có thể làm mất thay đổi mà không cảnh báo |
| *Pessimistic locking* | Client hoặc server giữ khóa trong khi sửa | Giảm cạnh tranh nhưng có rủi ro khóa lâu, timeout và khó vận hành qua mạng |
| *Optimistic concurrency control* | Client gửi phiên bản đã đọc; server chỉ cập nhật nếu phiên bản vẫn khớp | Phù hợp API HTTP độc lập, đổi lại client cần xử lý xung đột |

Với ERP, CMS và đối tác gọi API qua mạng, lựa chọn thường hợp lý là **kiểm soát cạnh tranh lạc quan** (*optimistic concurrency control*). Không giữ khóa cơ sở dữ liệu xuyên suốt thời gian một người đang mở màn hình sửa. Thay vào đó, mỗi tài nguyên có một dấu hiệu phiên bản và mọi yêu cầu thay đổi phải mang điều kiện.

Hệ thống có thể triển khai điều kiện theo số phiên bản ứng dụng, nhưng khi thiết kế một HTTP API dùng chung, `ETag` kết hợp `If-Match` là cơ chế tiêu chuẩn thuận tiện để diễn đạt điều này ở giao thức.

## 3. Hợp đồng HTTP: lấy ETag, cập nhật bằng If-Match

### Bước 1 — Hai client cùng đọc tài nguyên

```http
GET /v1/products/p-42 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p42-v17"
Cache-Control: private, no-cache

{
  "id": "p-42",
  "name": "Bình giữ nhiệt",
  "description": "Giữ nhiệt 6 giờ",
  "price": { "amount": 380000, "currency": "VND" },
  "status": "active"
}
```

`ETag` là **validator** của phiên bản biểu diễn đã chọn. Giá trị nằm trong dấu ngoặc kép; ở đây `"product-p42-v17"` chỉ là token minh họa, client phải coi nó là giá trị **opaque** và lưu nguyên chuỗi. Trong hệ thống thực, server có thể sinh token từ phiên bản tài nguyên kết hợp định dạng biểu diễn hoặc từ hash thích hợp; client không nên tách chuỗi để tự suy ra số phiên bản.

`Cache-Control: private, no-cache` ở ví dụ cho phép bộ nhớ đệm riêng lưu nhưng phải xác thực lại trước khi dùng lại; chính sách cache thực tế phụ thuộc dữ liệu và yêu cầu bảo mật. Nếu biểu diễn chứa dữ liệu nhạy cảm không được phép lưu đệm, có thể cần `no-store`. Dù có cache hay không, client vẫn phải lấy được validator tương ứng dữ liệu mình đang chỉnh sửa.

### Bước 2 — ERP cập nhật giá khi phiên bản còn khớp

ERP gửi **JSON Patch** với `If-Match` mang ETag đã đọc:

```http
PATCH /v1/products/p-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "product-p42-v17"
Authorization: Bearer <access-token>

[
  { "op": "replace", "path": "/price/amount", "value": 365000 }
]
```

Product service kiểm tra danh tính, quyền sửa giá, tính hợp lệ nghiệp vụ và điều kiện phiên bản. Vì tài nguyên vẫn ở phiên bản 17, dịch vụ lưu giá mới và phát hành phiên bản 18.

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p42-v18"

{
  "id": "p-42",
  "name": "Bình giữ nhiệt",
  "description": "Giữ nhiệt 6 giờ",
  "price": { "amount": 365000, "currency": "VND" },
  "status": "active"
}
```

Một lựa chọn khác là `204 No Content` kèm ETag mới khi client không cần body. Dù chọn cách nào, contract phải nói rõ response nào mang biểu diễn mới, client sẽ lấy validator mới từ đâu và body có cấu trúc gì.

### Bước 3 — CMS gửi cập nhật từ phiên bản cũ

CMS vẫn giữ `"product-p42-v17"`, dù chỉ muốn đổi mô tả:

```http
PATCH /v1/products/p-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "product-p42-v17"
Authorization: Bearer <access-token>

[
  { "op": "replace", "path": "/description", "value": "Giữ nhiệt 8 giờ" }
]
```

Server thấy phiên bản hiện tại đã là 18 và **không thực hiện thay đổi**:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-representation",
  "title": "Tài nguyên đã thay đổi",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "detail": "Hãy tải lại tài nguyên trước khi gửi cập nhật.",
  "traceId": "req-84fb2"
}
```

CMS cần tải lại bản mới, so sánh phần mình định sửa với dữ liệu hiện tại, rồi tạo request có `If-Match: "product-p42-v18"`. Nếu người dùng xác nhận cập nhật mô tả, request mới có thể thành công và tạo phiên bản 19. Không được âm thầm thay ETag cũ bằng ETag mới trong khi giữ nguyên một bản `PUT` cũ, vì như vậy vô hiệu hóa mục tiêu phát hiện cập nhật bị mất.

### Luồng tổng thể

```mermaid
sequenceDiagram
    participant E as ERP
    participant C as CMS
    participant P as Product API
    E->>P: GET /products/p-42
    P-->>E: 200 + ETag "v17"
    C->>P: GET /products/p-42
    P-->>C: 200 + ETag "v17"
    E->>P: PATCH giá + If-Match "v17"
    Note over P: So sánh và ghi nguyên tử
    P-->>E: 200 + ETag "v18"
    C->>P: PATCH mô tả + If-Match "v17"
    P-->>C: 412 Precondition Failed
    C->>P: GET /products/p-42
    P-->>C: 200 + ETag "v18"
    Note over C: So sánh và quyết định áp dụng lại
    C->>P: PATCH mô tả + If-Match "v18"
    P-->>C: 200 + ETag "v19"
```

## 4. Hiểu đúng các điều kiện HTTP và mã phản hồi

| Tình huống | Phản hồi thường dùng | Lý do |
| --- | --- | --- |
| `PATCH`/`PUT` có ETag hiện hành và dữ liệu hợp lệ | `200 OK` hoặc `204 No Content` | Cập nhật thành công, trả phiên bản mới nếu phù hợp |
| Request thiếu `If-Match`, trong khi API quy định bắt buộc | `428 Precondition Required` | Buộc client nêu điều kiện trước khi thay đổi |
| `If-Match` gửi ETag cũ, không còn khớp | `412 Precondition Failed` | Điều kiện HTTP đã thất bại; không ghi dữ liệu |
| ETag hợp lệ, nhưng quy tắc nghiệp vụ xung đột (ví dụ đơn đã khóa) | `409 Conflict` hoặc mã khác theo hợp đồng | Đây là xung đột trạng thái nghiệp vụ, không nhất thiết là validator cũ |
| Body có schema không hợp lệ | `400 Bad Request` hoặc `422 Unprocessable Content` tùy loại lỗi | Phân biệt cú pháp với ngữ nghĩa |
| Client thiếu quyền sửa tài nguyên hoặc trường dữ liệu | `403 Forbidden`, đôi khi `404 Not Found` theo chính sách không tiết lộ tồn tại | Kiểm tra quyền độc lập với điều kiện phiên bản |
| Tài nguyên không tồn tại | `404 Not Found` nếu phù hợp chính sách truy cập | Không đồng nhất tự động với tình huống ETag cũ |
| Request không có thông tin xác thực hợp lệ | `401 Unauthorized` | Trả lỗi xác thực theo hợp đồng, không lộ dữ liệu |

Chính sách “mọi cập nhật phải có điều kiện” có thể trả:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Thiếu điều kiện cập nhật",
  "status": 428,
  "code": "IF_MATCH_REQUIRED"
}
```

**Những khác biệt cần nhớ:**

- `412 Precondition Failed` nói rằng **điều kiện gắn trong request HTTP không còn thỏa**. Nó khác `409 Conflict` do ràng buộc nghiệp vụ, dù hai tình huống đều có thể cần người dùng can thiệp.
- `If-Match` dùng **strong comparison**. Một weak ETag như `W/"product-p42-v17"` không thể dùng để so khớp mạnh cho `If-Match`; server không được coi nó như strong ETag cùng nội dung.
- `If-Match: *` chỉ kiểm tra có biểu diễn hiện hành của tài nguyên, **không ràng buộc phiên bản cụ thể**. Nó không chống lost update theo cách bài học yêu cầu; nếu API bắt buộc token phiên bản cụ thể, cần quy định rõ cách từ chối wildcard trong contract.
- `If-None-Match` thường gặp khi kiểm tra cache hoặc tạo tài nguyên có điều kiện; không thay thế `If-Match` cho việc chống ghi đè phiên bản đã đọc. `GET` với `If-None-Match` có thể nhận `304 Not Modified` khi dữ liệu chưa thay đổi.
- `If-Unmodified-Since` có thể dùng khi không có ETag phù hợp, nhưng mốc thời gian HTTP thường có độ chính xác thấp và khó xử lý nhiều cập nhật sát nhau; strong ETag được ưu tiên cho trường hợp cần phát hiện cạnh tranh chặt chẽ.

Không đưa ETag hoặc nội dung của một tài nguyên chưa được phép đọc vào thông báo lỗi. API nên xác thực và ủy quyền nhất quán trước khi cung cấp thông tin về phiên bản hiện tại.

## 5. Thiết kế PUT hay PATCH để giảm rủi ro ghi đè?

`PUT` biểu đạt việc thay thế trạng thái của tài nguyên đích theo biểu diễn được gửi (trong phạm vi hợp đồng); `PATCH` gửi một tài liệu mô tả phép thay đổi. Cả hai đều cần cơ chế phát hiện phiên bản cũ khi có nhiều người sửa cùng dữ liệu.

| Khía cạnh | `PUT` | `PATCH` |
| --- | --- | --- |
| Ý nghĩa | Cập nhật/thay thế biểu diễn đích theo hợp đồng | Thực hiện tập thay đổi đối với tài nguyên |
| Body | Thường là biểu diễn tài nguyên được phép ghi | JSON Patch, JSON Merge Patch hoặc định dạng patch do API định nghĩa |
| Nguy cơ vô tình ghi đè trường không sửa | Cao nếu gửi lại bản đầy đủ đã cũ | Thấp hơn với patch theo trường, nhưng vẫn có cạnh tranh và điều kiện nghiệp vụ |
| Tính idempotent theo ngữ nghĩa phương thức | `PUT` là phương thức idempotent | `PATCH` không được bảo đảm idempotent cho mọi loại phép biến đổi |
| Kiểm soát cạnh tranh | Kèm `If-Match` | Kèm `If-Match`, có thể kết hợp điều kiện trong patch khi thích hợp |

Trong ví dụ, sử dụng `application/json-patch+json` giúp thể hiện chính xác thao tác thay trường:

```json
[
  { "op": "replace", "path": "/description", "value": "Giữ nhiệt 8 giờ" }
]
```

JSON Patch cũng có phép `test` để kiểm tra giá trị một đường dẫn trước khi thay đổi:

```json
[
  { "op": "test", "path": "/status", "value": "active" },
  { "op": "replace", "path": "/description", "value": "Giữ nhiệt 8 giờ" }
]
```

`test` là kiểm tra một giá trị cụ thể ở thời điểm áp dụng patch và phải được thực hiện nguyên tử cùng patch; nó **không phải** thay thế chung cho `If-Match` trong chính sách cập nhật theo toàn bộ phiên bản tài nguyên. Nếu `test` không thỏa, cách ánh xạ sang HTTP error cần được API định nghĩa. Với JSON Merge Patch (`application/merge-patch+json`), trường có giá trị `null` có ý nghĩa xóa thành viên, và mảng thường được thay toàn bộ; đây là điểm quan trọng khi cập nhật một phần dữ liệu.

Nếu ERP và CMS thường xuyên cập nhật hai phần hoàn toàn độc lập, kiểm tra ETag của **toàn bộ sản phẩm** có thể dẫn đến xung đột dù nội dung hai bên không đụng nhau. Có thể cân nhắc tách nguồn tài nguyên theo ranh giới nghiệp vụ, ví dụ `/products/p-42/pricing` và `/products/p-42/content`, với validator riêng và quyền sở hữu rõ ràng. Cần đảm bảo màn hình tổng hợp có hợp đồng nhất quán; đừng tách chỉ để né việc giải quyết xung đột nghiệp vụ thực.

## 6. Điều kiện HTTP chỉ có ích nếu thao tác kiểm tra và ghi là nguyên tử

Một lỗi triển khai phổ biến:

```text
1. SELECT version FROM products WHERE id = 'p-42'  -> 17
2. So sánh với If-Match -> khớp
3. Request khác cũng đọc được version 17 và so sánh -> khớp
4. Cả hai UPDATE mà không có điều kiện phiên bản
5. Một thay đổi bị ghi đè
```

Server đã “kiểm tra ETag” nhưng vẫn có *race condition*. Quyết định và thao tác ghi phải được nối bằng một cơ chế **atomic compare-and-set**, chẳng hạn khóa bản ghi trong giao dịch hoặc câu `UPDATE ... WHERE version = :expected_version`.

Ví dụ SQL mang tính minh họa:

```sql
-- Chỉ chạy sau khi xác thực, kiểm tra quyền sửa giá,
-- phân tích If-Match và xác thực dữ liệu đầu vào.
UPDATE products
SET price_amount = :new_amount,
    version = version + 1
WHERE product_id = :product_id
  AND version = :expected_version;
```

Nếu số bản ghi bị cập nhật là **1**, phiên bản đã khớp tại thời điểm ghi. Nếu là **0**, có thể đã xảy ra cạnh tranh hoặc tài nguyên không còn tồn tại; server cần kiểm tra trạng thái thực tế và chính sách truy cập để trả lỗi phù hợp. Không được xem kết quả bằng 0 như thành công.

Một lộ trình triển khai ở Product service:

1. **Xác thực request:** kiểm tra credentials, quyền truy cập tài nguyên và quyền sửa **từng trường**. ERP có thể được sửa giá, CMS chỉ được sửa nội dung.
2. **Kiểm tra hợp đồng:** xác nhận phương thức, media type, cú pháp `If-Match`, schema patch và các path được phép thay đổi. Thiếu điều kiện thì trả `428`.
3. **Lấy snapshot có thẩm quyền:** xác định biểu diễn hiện hành và ánh xạ validator sang phiên bản lưu trữ hợp lệ. Không sử dụng bản cache cũ để quyết định cập nhật.
4. **Kiểm tra điều kiện trước khi có tác dụng phụ:** nếu không khớp thì trả `412`. Kiểm tra điều kiện và ghi phải an toàn trước thay đổi đồng thời.
5. **Kiểm tra bất biến nghiệp vụ:** tính hợp lệ của giá, trạng thái sản phẩm, phạm vi tenant, quy định thay đổi trường; thực hiện trên trạng thái phù hợp với giao dịch.
6. **Ghi nguyên tử:** áp dụng thay đổi và tăng version cùng giao dịch/cơ chế CAS. Nếu CAS thất bại do một request khác thắng, trả `412` theo contract.
7. **Phát hành biểu diễn và ETag mới:** trả `200` + body, hoặc `204`; ghi log/trace, phát event bằng cơ chế nhất quán như transactional outbox nếu cần.

```mermaid
flowchart TD
    A["Nhận PUT/PATCH"] --> B{"Có điều kiện phiên bản cụ thể?"}
    B -- "Không" --> R428["428 Precondition Required / lỗi contract phù hợp"]
    B -- "Có" --> C["Xác thực, phân quyền, kiểm tra schema"]
    C --> D{"Phiên bản hiện tại khớp?"}
    D -- "Không" --> R412["412 Precondition Failed"]
    D -- "Có" --> E["Kiểm tra quy tắc nghiệp vụ"]
    E --> F{"Hợp lệ?"}
    F -- "Không" --> R409["Lỗi nghiệp vụ phù hợp"]
    F -- "Có" --> G["Ghi atomically với version = expected"]
    G --> H{"Ghi thành công?"}
    H -- "Không, bị cạnh tranh" --> R412
    H -- "Có" --> OK["200/204 + ETag mới"]
```

Sơ đồ đơn giản hóa thứ tự để nhấn mạnh điều kiện cập nhật. Triển khai thực tế cần xử lý xác thực/ủy quyền trước khi tiết lộ tình trạng tồn tại hay phiên bản, và kiểm tra dữ liệu trong cùng ranh giới giao dịch thích hợp.

**Cảnh báo về ETag và biểu diễn:** HTTP ETag xác thực **biểu diễn được chọn**, không phải mặc định là một cột version dùng chung cho mọi response. Nếu API hỗ trợ nhiều biểu diễn, định dạng/`Content-Encoding` hoặc tập trường, các biến thể khác byte không được tùy tiện dùng chung một strong ETag chỉ vì cùng bản ghi. Thiết kế token cần phù hợp với cách sinh biểu diễn, cơ chế `Vary` khi có content negotiation và so khớp mạnh của `If-Match`. Số version trong DB là công cụ thực hiện CAS; HTTP validator phải tuân theo ngữ nghĩa của biểu diễn bên ngoài.

## 7. Client xử lý 412 như thế nào để không mất thay đổi?

Không phải mọi xung đột đều cần một hộp thoại. Nhưng client phải phân biệt **sửa được một cách chắc chắn** với **cần người dùng quyết định**.

Quy trình gợi ý cho CMS:

1. Lưu **snapshot gốc**, ETag và **ý định chỉnh sửa** của người dùng, ví dụ “đổi mô tả từ 6 giờ thành 8 giờ”.
2. Gửi `PATCH` hoặc `PUT` có `If-Match` tương ứng.
3. Nếu `2xx`: dùng body/ETag mới trả về hoặc đọc lại tài nguyên theo contract.
4. Nếu `412`: `GET` bản mới và so sánh **snapshot gốc – bản hiện tại – thay đổi người dùng**.
5. Nếu bản hiện tại chỉ thay đổi các trường độc lập, có thể đề xuất áp dụng lại patch trên bản mới; chỉ tự động thực hiện khi quy tắc merge đã được kiểm chứng là an toàn.
6. Nếu cùng một trường thay đổi, ví dụ CMS A sửa mô tả “8 giờ” còn CMS B sửa “10 giờ”, cần chọn giữ bản mới, sửa tiếp hoặc yêu cầu người dùng quyết định.
7. Gửi yêu cầu tiếp theo với **ETag mới**, có thể gặp thêm xung đột nếu có bên thứ ba sửa trong lúc xử lý.

```text
Snapshot gốc (v17)     Hiện tại (v18)         Ý định của CMS
price = 380000         price = 365000         không đổi giá
description = 6 giờ    description = 6 giờ    description = 8 giờ

=> Có thể đề xuất giữ price=365000 và đổi description=8 giờ.

Snapshot gốc (v17)     Hiện tại (v18)         Ý định của CMS
description = 6 giờ    description = 10 giờ   description = 8 giờ

=> Trùng trường sửa: cần quy tắc phân giải hoặc quyết định của người dùng.
```

Với hệ thống đồng bộ tự động, không nên retry `412` vô hạn bằng cách tải ETag mới rồi gửi lại cùng toàn bộ nội dung cũ. Cần một chính sách xung đột xác định được: quyền ưu tiên nguồn dữ liệu, hợp nhất theo trường, hàng đợi phê duyệt hoặc chuyển trạng thái “cần đối soát”. Mọi lần retry phải có giới hạn thời gian và số lần thử; xung đột kéo dài nên tạo sự kiện để vận hành xử lý.

## 8. Phân biệt ba vấn đề: stale version, request trùng và thay đổi nghiệp vụ

Khi tích hợp qua mạng, người gọi có thể gặp ba trường hợp độc lập:

| Vấn đề | Biểu hiện | Công cụ chính |
| --- | --- | --- |
| **Stale version** | Client sửa dựa trên phiên bản cũ | `If-Match`, ETag, CAS, `412` |
| **Yêu cầu lặp lại** | Client không nhận được response, gửi request lần nữa | Idempotency theo ngữ nghĩa và/hoặc khóa idempotency có cơ chế lưu kết quả |
| **Xung đột quy tắc nghiệp vụ** | Trạng thái mới vi phạm điều kiện, dù ETag hiện hành | Kiểm tra nghiệp vụ, mã lỗi nhất quán, có thể là `409` |

Ví dụ, ERP cập nhật giá thành công nhưng response bị mất giữa đường. ERP không được kết luận rằng server chưa ghi; gửi lại `PATCH` với ETag cũ có thể nhận `412` vì **chính request trước đó đã tăng version**. Client cần truy vấn trạng thái mới, xác định giá đã là 365.000 hay chưa, rồi mới quyết định thao tác tiếp theo.

Nếu API hỗ trợ `Idempotency-Key`, server phải mô tả phạm vi khóa, thời gian lưu, cách nhận diện cùng payload và cách trả lại kết quả cho request gửi lặp. Chỉ thêm header mà không lưu và tra soát khóa ở server không tạo ra idempotency. `If-Match` và idempotency có thể bổ sung cho nhau, nhưng phục vụ hai mục tiêu khác nhau.

Một tình huống khác: CMS có ETag mới nhất, nhưng sản phẩm đã bị khóa vì chương trình khuyến mãi. Request không được sửa giá dù phiên bản khớp. Đó là quyết định của Product service theo chính sách nghiệp vụ, không thể bỏ qua nhờ ETag hợp lệ.

## 9. Các ranh giới khó: gateway, BFF, cache và nhiều dịch vụ

### Gateway và BFF phải giữ nguyên ý nghĩa điều kiện

API gateway có thể xác thực, giới hạn lưu lượng, định tuyến và ghi trace, nhưng không nên âm thầm bỏ `If-Match`. Nếu BFF biến đổi response cho ứng dụng mobile, cần xác định ETag nào thuộc **biểu diễn BFF**, ETag nào thuộc **biểu diễn của Product service**. Không tùy tiện sao chép strong ETag của một JSON nội bộ sang JSON được biến đổi rồi coi chúng hoàn toàn tương đương.

Một thiết kế hợp lệ là BFF phát hành version token thuộc hợp đồng của nó, ánh xạ đúng về revision có thẩm quyền khi gửi thay đổi và giải quyết race bằng điều kiện nguyên tử ở Product service. Nếu BFF chỉ forward nguyên dạng biểu diễn và ETag, nó cần bảo đảm các điều kiện của HTTP validator vẫn đúng. Không để BFF tự `GET` ETag mới nhất rồi gắn vào request có nội dung cũ chỉ nhằm làm request vượt qua `412`.

### Cache và replica đọc có thể làm client nhìn thấy phiên bản cũ

Client có thể lấy một response được cache hợp lệ, sau đó tài nguyên được bên khác thay đổi. `If-Match` vẫn bảo vệ cập nhật nếu server so sánh với bản có thẩm quyền tại thời điểm ghi. Ngược lại, nếu server so sánh trên read replica đang chậm rồi ghi ở primary không dùng CAS, điều kiện có thể được đánh giá sai.

Để đảm bảo đúng, lớp ghi cần một cơ chế kiểm tra phiên bản nguyên tử với nguồn dữ liệu chủ; không dựa vào dữ liệu cache hoặc replica không đồng bộ làm quyết định cuối cùng. Có thể yêu cầu dữ liệu GET mới đủ tính nhất quán cho loại tác vụ đang hỗ trợ, nhưng ngay cả khi đọc rất mới, update vẫn cần kiểm tra cạnh tranh.

### Một ETag không giải quyết giao dịch xuyên nhiều dịch vụ

Giả sử thao tác “xác nhận đơn” vừa cập nhật Order service, vừa yêu cầu Inventory giữ hàng và Payment thu tiền. ETag của Order resource chỉ bảo vệ điều kiện phiên bản của **Order**; nó không tự làm cả ba hệ thống commit nguyên tử.

Cần phân định quy trình nghiệp vụ: service nào sở hữu trạng thái, thao tác nào đồng bộ, trạng thái trung gian như `PENDING`/`CONFIRMED`/`FAILED`, idempotency giữa các bước, phát sự kiện bằng outbox, và hành động bù trừ/đối soát khi dependency lỗi. Đặc biệt, timeout ở Payment không chứng minh giao dịch chắc chắn thất bại; phải kiểm tra trạng thái với mã tương quan thay vì gửi lệnh thu tiền mới không kiểm soát.

## 10. Bộ kiểm thử hợp đồng cho cập nhật có điều kiện

Chỉ kiểm tra request thành công là chưa đủ. Cần cố tình tạo xung đột để chứng minh rằng API không đánh mất dữ liệu:

| Kịch bản kiểm thử | Kỳ vọng | Điểm cần xác minh |
| --- | --- | --- |
| `GET` trả tài nguyên hiện hành | `200` với strong `ETag` đúng biểu diễn | Body và validator đồng bộ |
| Cập nhật với `If-Match` khớp | `200`/`204`, phiên bản mới | Giá trị lưu đúng, ETag mới và version tăng |
| Thiếu `If-Match` khi policy bắt buộc | `428`, không ghi | Không phát side effect hoặc event nghiệp vụ |
| Cập nhật bằng ETag cũ | `412`, không ghi | Dữ liệu bên thắng giữ nguyên |
| Hai client PATCH đồng thời với cùng ETag | Tối đa một update thành công trên version đó | CAS nguyên tử, không lost update |
| Weak ETag trong `If-Match` | Không được khớp như strong validator | Chính sách báo lỗi nhất quán |
| `If-Match: *` | Không được xem như bảo vệ version cụ thể | Contract từ chối hoặc xử lý theo chính sách rõ |
| Client không có quyền sửa giá | `403`/`404` theo chính sách | Không lộ dữ liệu và không thay đổi giá |
| ETag đúng nhưng giá âm hoặc trạng thái bị khóa | Lỗi validation/nghiệp vụ phù hợp | Bất biến nghiệp vụ được giữ |
| Response sau khi update bị mất | Client đọc lại, giải quyết request mơ hồ an toàn | Không cập nhật trùng có tác dụng phụ |
| BFF chuyển tiếp request | Điều kiện không bị bỏ, mã `412` đến client | Contract trên từng hop phù hợp |
| Client gửi `PATCH` nhiều thao tác, một thao tác lỗi | Patch thất bại theo ngữ nghĩa định dạng, không lưu một nửa | Tính nguyên tử của áp dụng patch |
| Có nhiều biến thể response | ETag strong không sai ngữ nghĩa của biểu diễn | Vary/serialization/định dạng phù hợp |

Một kiểm thử cạnh tranh đáng giá là cho hai request đọc cùng version, rồi dùng barrier hoặc công cụ kiểm thử đồng thời để cả hai bắt đầu ghi gần như cùng lúc. Sau khi hoàn tất, xác minh kết quả lưu và số bản ghi cập nhật thay vì chỉ nhìn mã HTTP. Nếu một request trả `200` và request còn lại trả `412`, đồng thời trạng thái cuối đúng và không có side effect thừa, hành vi đã phù hợp với chính sách “một cập nhật thắng trên một version”.

## 11. Bài tập rà soát thiết kế

Hãy xem đề xuất sau của một nhóm phát triển:

> “Cho CMS gửi `PUT /products/p-42` với toàn bộ JSON. Nếu có `409`, BFF sẽ tự gọi GET lấy ETag mới nhất rồi gửi lại đúng JSON cũ. Gateway sẽ gắn thêm `If-Match` cho các request chưa có để mobile không cần quản lý phiên bản.”

Đề xuất có ba vấn đề:

1. **Gateway tự gắn phiên bản mới nhất:** client không còn chứng minh rằng mình đã chỉnh sửa trên phiên bản nào. Điều kiện bị biến thành hình thức và không bảo vệ lost update.
2. **BFF tự retry toàn bộ JSON cũ:** dữ liệu khác vừa được ERP cập nhật vẫn có thể bị ghi đè sau khi BFF dùng ETag mới. Client phải quyết định merge hoặc giải quyết xung đột.
3. **Không phân biệt lỗi:** `409` có thể là xung đột nghiệp vụ; ETag cũ phải được xử lý theo `412`. Dùng chung mọi mã lỗi khiến client xử lý sai.

Phương án sửa là giữ ETag đúng với biểu diễn mà client đọc, bắt buộc `If-Match` khi cập nhật, kiểm tra quyền/điều kiện/ghi nguyên tử ở Product service, và thiết kế nhánh xử lý `412` rõ ràng trong CMS. Với dữ liệu có chủ sở hữu theo lĩnh vực khác nhau, cân nhắc API cập nhật và quyền sửa theo ranh giới đó.

## 12. Checklist cho bản thiết kế cuối

Trước khi thông qua hợp đồng cập nhật một tài nguyên dùng chung, nhóm cần trả lời:

- **Nguồn chân lý:** dịch vụ nào sở hữu tài nguyên và quyền đổi từng trường? Có bên nào đang đồng bộ giá trị theo chiều ngược lại khiến phiên bản thay đổi liên tục không?
- **Validator:** `GET` có trả strong ETag tương ứng biểu diễn không? Mọi đường cập nhật có dùng điều kiện phiên bản cụ thể không? ETag có được quản lý đúng khi thay đổi định dạng hoặc phiên bản API không?
- **Phương thức và body:** chọn `PUT` hay `PATCH` vì ngữ nghĩa nào? Các đường dẫn patch được phép là gì? Thao tác trên mảng, `null` và dữ liệu thiếu được hiểu thế nào?
- **Atomicity:** server có CAS/transaction bảo đảm không có khoảng trống giữa so sánh và ghi không? Nếu CAS thất bại, có tránh mọi tác dụng phụ không?
- **Mã lỗi:** phân biệt thiếu điều kiện (`428`), điều kiện không khớp (`412`), xung đột nghiệp vụ (`409`) và lỗi xác thực/phân quyền không?
- **Client sau xung đột:** có giữ bản gốc, ý định sửa và trạng thái hiện tại để merge có kiểm soát? Có giới hạn retry và cảnh báo đồng bộ lỗi kéo dài không?
- **Độ tin cậy:** có xử lý mất response sau commit, retry và idempotency? Có bảo vệ dữ liệu khi BFF/gateway/cache/read replica tham gia không?
- **Kiểm thử:** đã chạy đồng thời hai request cùng ETag và xác minh trạng thái cuối, side effect, event và phản hồi chưa?

**Điểm cần ghi nhớ:** Khi nhiều hệ thống cùng chỉnh sửa một tài nguyên, “request hợp lệ” chưa đủ để cho phép ghi. Client cần trình bày **phiên bản mà mình đã đọc**, server cần **so khớp và cập nhật nguyên tử**, còn hợp đồng API phải giúp người gọi **nhận diện và xử lý xung đột**. `ETag` + `If-Match` cùng một cơ chế lưu trữ có điều kiện giúp bảo vệ dữ liệu khỏi cập nhật bị mất mà không phải giữ khóa mạng xuyên suốt thời gian người dùng chỉnh sửa.
