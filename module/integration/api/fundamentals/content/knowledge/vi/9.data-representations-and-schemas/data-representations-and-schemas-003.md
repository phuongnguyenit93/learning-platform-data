# Vai trò của Content-Type và Accept trong thương lượng nội dung

Khi hai hệ thống trao đổi dữ liệu qua HTTP, chúng cần thống nhất không chỉ **tài nguyên và thao tác** mà còn **cách biểu diễn dữ liệu**. Một hệ thống có thể gửi JSON, hệ thống khác chỉ đọc XML, hoặc cùng endpoint có thể phục vụ nhiều định dạng tùy khả năng của client. Hai header quan trọng để thể hiện hợp đồng này là **`Content-Type`** và **`Accept`**.

Bài học thuộc chương **Biểu diễn dữ liệu và hợp đồng schema** của module `INTEGRATION_API_FUNDAMENTALS`, nơi API được xem như hợp đồng giao tiếp giữa các hệ thống. Mục tiêu là hiểu ngữ nghĩa HTTP về định dạng nội dung, biết cách thương lượng biểu diễn, thiết kế phản hồi lỗi và thử nghiệm các tình huống không tương thích; đồng thời cân nhắc bảo mật, hiệu năng, độ tin cậy và khả năng tiến hóa của API.

**Thông điệp cốt lõi:** `Content-Type` mô tả **nội dung của thông điệp hiện tại**; `Accept` mô tả **những kiểu biểu diễn client sẵn sàng nhận trong phản hồi**. Hai header giải quyết hai câu hỏi khác nhau, vì vậy không nên tráo đổi hoặc dùng một header để suy ra nghĩa của header kia.

## 1. Hai chiều độc lập trong một lần gọi HTTP

Một request có thể có **request body** gửi từ client tới server và một **response body** đi từ server về client. Mỗi phía có thể sử dụng định dạng khác nhau.

```mermaid
sequenceDiagram
    participant C as Client tích hợp
    participant S as API Server
    C->>S: POST /v1/orders<br/>Content-Type: application/json<br/>Accept: application/xml
    Note over S: Đọc request body theo JSON<br/>và kiểm tra hợp đồng đầu vào
    Note over S: Chọn XML nếu hỗ trợ<br/>và phù hợp Accept
    S-->>C: 201 Created<br/>Content-Type: application/xml<br/>Body XML
```

Trong sơ đồ này:

- Request `Content-Type: application/json` nói rằng **body client đang gửi là JSON**.
- Request `Accept: application/xml` nói rằng client **ưu tiên/cho phép nhận XML**, theo các media range được ghi.
- Response `Content-Type: application/xml` cho biết **body server trả về là XML**.
- HTTP status `201 Created` nói rằng tài nguyên đã được tạo; status không tự mô tả định dạng body.
- Việc API thực tế có hỗ trợ request JSON và response XML hay không là **quyết định hợp đồng của server**, không phải HTTP tự chuyển đổi.

Một cặp request/response minh họa:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/xml

{"customerId":"cus_17","items":[{"sku":"SKU-51","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/xml

<order>
  <id>ord_2048</id>
  <status>draft</status>
</order>
```

Nếu server chỉ hỗ trợ trả JSON và không thể đáp ứng yêu cầu nhận XML, kết quả phải theo **chính sách thương lượng** đã công bố; server có thể trả `406 Not Acceptable` hoặc trong một số tình huống lựa chọn phản hồi mặc định, như sẽ phân tích ở phần sau.

## 2. Media type là gì và vì sao phải công bố rõ?

Giá trị thường gặp của `Content-Type` hay `Accept` là **media type**, chẳng hạn `application/json`, `application/xml`, `text/csv`, `image/png` hoặc `application/pdf`.

Cấu trúc khái quát:

```text
type/subtype; parameter=value
```

Ví dụ:

| Media type | Thường mô tả | Điều cần hiểu |
|---|---|---|
| `application/json` | JSON | Phải có hợp đồng về tên trường, kiểu, đơn vị, null và dữ liệu hợp lệ |
| `application/xml` | XML | Có thể cần namespace, XSD, quy tắc parsing và charset |
| `text/plain` | Văn bản thuần | Không tự cung cấp cấu trúc dữ liệu nghiệp vụ |
| `text/csv` | Dữ liệu CSV | Phải thỏa thuận delimiter, header, encoding, quoting và schema cột |
| `application/octet-stream` | Byte nhị phân chung | Không tự cho client biết đó là ảnh, PDF hay định dạng riêng |
| `application/pdf` | PDF | Dữ liệu tài liệu, không phải đối tượng JSON |
| `application/problem+json` | Lỗi theo cấu trúc Problem Details | Có trường chuẩn và có thể có extension |
| `application/vnd.example.order+json` | Media type ứng dụng có cấu trúc JSON | Cần hợp đồng và tài liệu công bố cụ thể |

Media type **không thay thế schema**. `application/json` chỉ cho biết cách parse dữ liệu thành giá trị JSON; nó không nói `totalAmount` là số nguyên VND hay số thập phân USD, `status` có những giá trị nào hoặc `customerId` có bắt buộc không.

Ví dụ hai body cùng là JSON:

```json
{"amount":250000,"currency":"VND"}
```

```json
{"amount":"250000 VND"}
```

Cả hai đều là JSON hợp lệ nhưng **không cùng schema**. Server và client phải chia sẻ hợp đồng biểu diễn tương ứng; các trường hợp sai schema được xử lý khác với trường hợp sai media type.

## 3. Content-Type trên request: server sẽ diễn giải body theo kiểu nào?

`Content-Type` của **request** là lời mô tả nội dung client đang gửi. Server có thể dùng nó để:

1. Chọn bộ giải mã (JSON parser, XML parser, multipart parser...).
2. Xác định có hỗ trợ định dạng này trên **endpoint và thao tác cụ thể** không.
3. Kiểm tra các tham số media type có liên quan.
4. Parse, kiểm tra schema rồi mới thực hiện nghiệp vụ.
5. Từ chối nội dung không tương thích thay vì “đoán” dựa trên một vài byte đầu.

### Ví dụ server nhận JSON

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "customerId": "cus_17",
  "items": [{"sku": "SKU-51", "quantity": 2}]
}
```

Nếu endpoint công bố chỉ nhận `application/json` cho request body, server phải xử lý đúng các trường hợp:

| Trường hợp | Vấn đề chính | Phản hồi thường phù hợp |
|---|---|---|
| `Content-Type: application/json` và body hợp lệ | Định dạng được hỗ trợ, parse thành công | Tiếp tục kiểm tra schema/nghiệp vụ |
| `Content-Type: application/xml` nhưng endpoint chỉ nhận JSON | Định dạng đầu vào không được hỗ trợ | `415 Unsupported Media Type` |
| `Content-Type: application/json` nhưng body không parse được | Cú pháp JSON không hợp lệ | `400 Bad Request` |
| Body là JSON hợp lệ nhưng thiếu trường bắt buộc | Vi phạm schema/điều kiện dữ liệu | `400` hoặc `422 Unprocessable Content` theo hợp đồng |
| Dữ liệu hợp lệ nhưng hành động trái state tài nguyên | Xung đột với trạng thái nghiệp vụ | Có thể là `409 Conflict` |

**Phân biệt quan trọng:** `415` nói về **kiểu nội dung đầu vào không được hỗ trợ** (và trong một số trường hợp content coding không được hỗ trợ). Nó không phải nhãn chung cho mọi lỗi validation.

### Không gửi Content-Type rồi hy vọng server tự đoán

Nếu request có body nhưng thiếu `Content-Type`, HTTP không tự bảo đảm server biết nội dung thuộc định dạng nào. Server có thể định nghĩa cách xử lý mặc định cho một endpoint, nhưng với API tích hợp công khai, **nên yêu cầu định dạng đầu vào rõ ràng** và tài liệu hóa hành vi khi header bị thiếu.

Ví dụ:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test

{"customerId":"cus_17"}
```

Đây là request có body nhưng **không công bố media type**. Nếu client chỉ dựa vào việc server hôm nay tự đoán đó là JSON, tích hợp có thể hỏng khi proxy hoặc framework thay đổi. Hãy gửi `Content-Type: application/json` nếu thực sự gửi JSON.

### Request không có body

Một GET thông thường không có request body thì **không cần `Content-Type`** chỉ để đọc response JSON. Cần đặt `Accept` nếu client muốn biểu thị kiểu phản hồi mong đợi. Không nên thêm `Content-Type: application/json` vào mọi GET một cách máy móc rồi hiểu nó có nghĩa “tôi muốn nhận JSON”.

## 4. Content-Type trên response: client thực sự nhận được gì?

`Content-Type` của **response** mô tả media type của **nội dung phản hồi đang được gửi**. Client nên dùng thông tin này, cùng hợp đồng của endpoint, để chọn parser phù hợp.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/xml

<order><id>ord_2048</id><status>confirmed</status></order>
```

Cùng tài nguyên và status `200` nhưng **hai biểu diễn khác nhau**. Nếu client cố JSON.parse response XML chỉ vì endpoint “thường trả JSON”, lỗi có thể xảy ra. Client tốt nên:

- Kiểm tra HTTP status và `Content-Type` trước khi giải mã payload.
- Chấp nhận những media type được hợp đồng hỗ trợ; không parse tùy tiện.
- Phân biệt response thành công và lỗi; body lỗi có thể dùng `application/problem+json`.
- Kiểm tra schema sau khi parse, vì parse đúng JSON không đảm bảo dữ liệu đúng nghiệp vụ.

**Không phải mọi response đều có body.** `204 No Content` không được gửi response content; `304 Not Modified` cũng không mang response content theo cùng cách với `200`. Không nên bắt client parse JSON rỗng chỉ vì API thông thường trả JSON, và cũng không cần bịa một body để khớp `Accept` ở những phản hồi không có nội dung.

### Header có thể tồn tại ở cả hai phía

`Content-Type` trên request mô tả **request body**; `Content-Type` trên response mô tả **response body**. Hai giá trị không phải phản chiếu nhau. API nhận `multipart/form-data` để tải file có thể trả `application/json` chứa ID của file được lưu.

## 5. Accept trên request: client có thể nhận những định dạng nào?

`Accept` là request header cho biết **media range** mà client mong muốn hoặc sẵn sàng nhận trong response. Đó là tín hiệu cho cơ chế **proactive/server-driven content negotiation**: server xem khả năng của mình cùng với các sở thích client gửi và quyết định representation.

Ví dụ cơ bản:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Nếu API có bản JSON, server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":"ord_2048","status":"confirmed"}
```

`Vary: Accept` trong ví dụ có ý nghĩa khi **server thực sự chọn biểu diễn theo Accept** và cùng URI còn có thể trả những representation khác. Nếu endpoint chỉ có duy nhất một representation cố định, có thể không cần `Vary: Accept`.

### Accept không cho biết kiểu request body

`Accept: application/json` **không xác nhận** rằng body client gửi là JSON. Request dưới đây nói rõ: input XML, output JSON được mong đợi.

```http
POST /v1/orders/import HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<import><orderId>ord_2048</orderId></import>
```

Server có thể hỗ trợ tổ hợp này hoặc không. Hai chiều phải được kiểm tra độc lập; một server hỗ trợ response JSON **không nhất thiết** nhận request JSON trên mọi endpoint.

### Nếu client không gửi Accept thì sao?

Theo ngữ nghĩa HTTP, **vắng mặt `Accept` nghĩa là client chấp nhận bất kỳ media type nào trong response**. Điều này không có nghĩa response chắc chắn là JSON; server có thể chọn default theo hợp đồng.

Vì vậy:

- Client có parser cố định nên gửi `Accept` cụ thể và kiểm tra `Content-Type` thực nhận.
- Server nên công bố media type mặc định khi không có `Accept`.
- Nếu API chỉ hỗ trợ JSON, vẫn có thể trả JSON cho request không có `Accept`.
- Đừng đánh đồng header vắng mặt với `Accept: application/json`.

## 6. Media range, wildcard và hệ số chất lượng q

`Accept` có thể chứa nhiều media range, ngăn cách bằng dấu phẩy; mỗi range có thể kèm **quality value** (`q`) để biểu thị mức ưu tiên.

Ví dụ:

```http
Accept: application/json;q=1.0, application/xml;q=0.6, text/plain;q=0.2
```

Cách hiểu: client ưu tiên JSON nhất, chấp nhận XML ở mức thấp hơn và chấp nhận văn bản thuần nếu cần. Server vẫn chỉ có thể chọn representation **mà chính endpoint hỗ trợ**.

### Quy tắc q cơ bản

| Cách viết | Diễn giải |
|---|---|
| `Accept: application/json` | Chấp nhận JSON, `q` ngầm định bằng `1` |
| `Accept: application/json;q=0.9` | JSON có mức ưu tiên `0.9` |
| `Accept: application/xml;q=0.5` | XML có mức ưu tiên `0.5` |
| `Accept: application/json;q=0` | JSON bị đánh dấu **không chấp nhận được** |
| `Accept: */*` | Chấp nhận tất cả media type |
| `Accept: application/*` | Chấp nhận các subtype thuộc `application` |
| `Accept: text/*;q=0.3` | Các kiểu thuộc `text` có q `0.3` |

Giá trị `q` thông thường nằm trong khoảng **0 đến 1**, với cú pháp giới hạn **tối đa ba chữ số sau dấu thập phân**. Ví dụ `q=0.875` hợp lệ; `q=2` không hợp lệ. Không có `q` thì mặc định `1`.

**`q=0` có nghĩa là không chấp nhận**, không phải “ít ưu tiên hơn một chút”. Nếu client ghi `application/json;q=0`, một wildcard có giá trị lớn hơn cũng **không tự khôi phục** việc chấp nhận JSON, vì khi nhiều range khớp thì sự khớp cụ thể hơn được xét trước.

### Tính cụ thể của media range

Khi xác định `q` áp dụng cho một representation, **range cụ thể hơn có ưu tiên hơn wildcard bao trùm**.

Ví dụ:

```http
Accept: application/*;q=0.7, application/json;q=0.2
```

Đối với `application/json`, `q` có hiệu lực là `0.2` vì `application/json` cụ thể hơn `application/*`. Đối với `application/xml`, range `application/*` có thể áp dụng `q=0.7`. Nếu server hỗ trợ cả JSON và XML và không có ràng buộc khác, XML có thể được chọn dù JSON được nêu tên tường minh.

Ví dụ chặn JSON:

```http
Accept: application/json;q=0, */*;q=1
```

`application/json` bị loại bởi range cụ thể `q=0`; một định dạng khác có thể được chấp nhận theo `*/*`.

### Không tùy tiện tạo wildcard không chuẩn

Cú pháp `Accept: application/*+json` **không phải cơ chế wildcard suffix chuẩn trong thương lượng media range HTTP thông thường**. Client muốn chấp nhận một media type vendor cụ thể như `application/vnd.example.order+json` cần nêu media type phù hợp hoặc một range chuẩn rộng hơn, sau đó vẫn kiểm tra `Content-Type` thực nhận. Dấu hậu tố cấu trúc `+json` giúp mô tả đặc tính định dạng nhưng **không có nghĩa mọi server tự hiểu một mẫu wildcard mới**.

## 7. Server chọn representation thế nào?

Một server có thể hỗ trợ nhiều representation cho cùng tài nguyên, ví dụ:

- `application/json` — biểu diễn cho ứng dụng.
- `application/xml` — dành cho đối tác legacy.
- `text/csv` — dành cho tính năng xuất danh sách, nếu đó là hợp đồng thực tế.

Khi nhận Accept, server cần xem **các media type mình có thể tạo**, xác định media range nào khớp và mức ưu tiên có hiệu lực; sau đó chọn theo chính sách (ví dụ ưu tiên q cao hơn, cân nhắc khả năng tạo và chi phí server).

```mermaid
flowchart TD
    A["Nhận request<br/>và đọc Accept"] --> B{"Có Accept?"}
    B -->|Không| C["Chọn representation mặc định<br/>theo hợp đồng endpoint"]
    B -->|Có| D["Liệt kê các media type<br/>response server hỗ trợ"]
    D --> E["Xác định media range khớp,<br/>độ cụ thể và q hiệu lực"]
    E --> F{"Có representation<br/>chấp nhận được?"}
    F -->|Có| G["Chọn theo q và chính sách server"]
    F -->|Không| H{"Chính sách đòi<br/>tôn trọng Accept nghiêm ngặt?"}
    H -->|Có| I["406 Not Acceptable"]
    H -->|Không| J["Có thể trả representation mặc định<br/>và công bố rõ hành vi"]
    C --> K["Trả response + Content-Type đúng"]
    G --> K
    J --> K
```

Sơ đồ mô tả **proactive negotiation** phổ biến, không phải thuật toán chọn duy nhất cho mọi HTTP server. Khi nhiều representation có cùng q, server có thể áp dụng thứ tự ưu tiên nội bộ hoặc tiêu chí khác. Nếu quyết định này ảnh hưởng consumer, hãy tài liệu hóa quy tắc.

### Ví dụ chọn representation

Giả sử server hỗ trợ **chính xác JSON và XML** cho `GET /v1/orders/{id}`:

| Accept của client | JSON được chấp nhận? | XML được chấp nhận? | Lựa chọn dự kiến |
|---|---|---|---|
| `application/json` | Có | Không | JSON |
| `application/xml` | Không | Có | XML |
| `application/json;q=0.9, application/xml;q=0.5` | Có, q 0.9 | Có, q 0.5 | JSON |
| `application/*;q=0.7, application/json;q=0.2` | Có, q 0.2 | Có, q 0.7 | XML |
| `application/json;q=0, application/xml;q=0.4` | Không | Có, q 0.4 | XML |
| `text/plain` | Không | Không | Thường 406 nếu API tôn trọng Accept nghiêm ngặt |
| `*/*` | Có | Có | Server chọn mặc định, ví dụ JSON |
| *Không gửi Accept* | Được xem là chấp nhận bất kỳ media type | Tương tự | Server chọn mặc định |

**Đừng suy luận rằng `Accept` buộc server luôn trả đúng định dạng mong muốn trong mọi hoàn cảnh.** HTTP cho phép origin server **bỏ qua Accept và trả response không phù hợp sở thích client**, hoặc trả `406` khi không đáp ứng. Với API tích hợp nghiêm ngặt, nên thỏa thuận một chính sách rõ để client xử lý được, thường là chọn representation phù hợp hoặc trả `406`.

## 8. Phân biệt 415 và 406: hai chiều thương lượng đối lập

Đây là cặp HTTP status dễ bị nhầm nhất.

| Status | Câu hỏi cần trả lời | Header liên quan chủ yếu | Ví dụ |
|---|---|---|---|
| **`415 Unsupported Media Type`** | **Server có hiểu/cho phép media type của dữ liệu client gửi không?** | `Content-Type` của request; đôi khi `Content-Encoding` | Client gửi XML vào endpoint chỉ nhận JSON |
| **`406 Not Acceptable`** | **Server có representation response nào được client chấp nhận không?** | `Accept` của request và các khả năng response | Client chỉ nhận XML nhưng endpoint chỉ xuất JSON |

### 8.1. Ví dụ 415: request body sai định dạng

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<order><customerId>cus_17</customerId></order>
```

Giả sử endpoint `POST /v1/orders` chỉ hỗ trợ request JSON:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-content-type",
  "title": "Unsupported request media type",
  "status": 415,
  "detail": "This operation accepts application/json.",
  "code": "UNSUPPORTED_REQUEST_MEDIA_TYPE"
}
```

Server có thể trả metadata chỉ dẫn định dạng hỗ trợ theo contract; URL `type` và trường `code` ở đây chỉ là ví dụ. Việc server trả body lỗi `application/problem+json` không có nghĩa nó hỗ trợ request body `application/problem+json`.

### 8.2. Ví dụ 406: response không có representation phù hợp

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

Giả sử endpoint này chỉ công bố response JSON, và chính sách yêu cầu tuân thủ Accept:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/no-acceptable-representation",
  "title": "No acceptable representation",
  "status": 406,
  "detail": "The requested representation is unavailable.",
  "code": "NOT_ACCEPTABLE"
}
```

**Chú ý:** response lỗi `406` cần chọn biểu diễn lỗi sao cho client có thể hiểu trong phạm vi khả năng thực tế. Ví dụ trên minh họa một chính sách của API dùng Problem Details JSON cho lỗi ngay cả khi request chỉ chấp nhận XML; theo HTTP, server có thể lựa chọn trả thông tin lỗi như vậy. Nếu mục tiêu của tích hợp là không bao giờ trả nội dung ngoài Accept, server có thể dùng một cơ chế lỗi khác được các bên đã thỏa thuận, kể cả response không có body. Cần **công bố rõ chính sách response lỗi**, không ngầm hứa mọi lỗi đều tuân theo cùng media type với response thành công.

### 8.3. Nếu cả hai chiều cùng không phù hợp?

Ví dụ client gửi XML nhưng chỉ muốn nhận CSV, trong khi server chỉ nhận và trả JSON. Server có thể phát hiện lỗi input trước hoặc lỗi negotiation trước tùy triển khai. Không nên để consumer suy ra thứ tự nội bộ chỉ từ một status. Hợp đồng nên mô tả **những lỗi có thể có và cách xử lý**, đồng thời tránh để việc thông báo định dạng hỗ trợ làm lộ thông tin nhạy cảm trước khi xác thực/phân quyền.

## 9. Content-Type và Accept không thay thế validation hay schema

Hãy xem chuỗi các bước xử lý request:

```mermaid
flowchart TD
    A["Request đến"] --> B["Xác thực / phân quyền<br/>theo chính sách endpoint"]
    B --> C["Kiểm tra Content-Type<br/>và content coding"]
    C --> D{"Định dạng đầu vào<br/>được hỗ trợ?"}
    D -->|Không| E["415"]
    D -->|Có| F["Parse body"]
    F --> G{"Cú pháp hợp lệ?"}
    G -->|Không| H["400 hoặc lỗi cú pháp tương ứng"]
    G -->|Có| I["Validate schema và quy tắc nghiệp vụ"]
    I --> J{"Dữ liệu và trạng thái<br/>cho phép thao tác?"}
    J -->|Không| K["400 / 422 / 409 tùy lỗi"]
    J -->|Có| L["Thực hiện thao tác và tạo kết quả"]
    L --> M["Chọn representation theo Accept"]
    M --> N["Response với Content-Type phù hợp"]
```

Sơ đồ đơn giản hóa luồng xử lý: trong thực tế, thứ tự kiểm tra negotiation, quyền và công việc nghiệp vụ cần được thiết kế sao cho an toàn. **Đặc biệt với POST có tác dụng phụ, server nên kiểm tra khả năng tạo phản hồi chấp nhận được trước khi thực hiện thao tác không thể đảo ngược**, nếu chính sách endpoint yêu cầu trả 406. Không nên commit tạo đơn rồi báo 406 mà không có cách tra cứu kết quả, vì client có thể retry và tạo trùng.

Tách lớp lỗi giúp hợp đồng rõ ràng:

1. **Media type / content coding (`415`):** server không hỗ trợ cách client biểu diễn request.
2. **Parsing (`400`):** server hỗ trợ media type nhưng nội dung sai cú pháp.
3. **Schema (`400` hoặc `422`):** nội dung parse được nhưng sai cấu trúc, giá trị hoặc ràng buộc.
4. **Nghiệp vụ/trạng thái (`409` hoặc mã phù hợp):** dữ liệu hợp lệ nhưng trạng thái hiện tại không cho thực hiện.
5. **Thương lượng response (`406`):** server không thể cung cấp representation được chấp nhận theo chính sách.

Với một tài liệu JSON, `Content-Type: application/json` không đảm bảo trường `items` tồn tại; với XML, `Content-Type: application/xml` không đảm bảo XSD hợp lệ. Cả hai cần schema và validation riêng.

## 10. Content-Type với tham số charset và các media type đặc biệt

Không phải mọi media type đều chỉ có `type/subtype`; một số có **tham số** mang ý nghĩa riêng.

### JSON và Unicode

Một HTTP body JSON thường được gửi với:

```http
Content-Type: application/json
```

Theo quy tắc về JSON trao đổi giữa các hệ thống không thuộc hệ sinh thái khép kín, **JSON phải dùng UTF-8** để tương thích. Đăng ký media type `application/json` không định nghĩa một tham số `charset` mang ý nghĩa thay đổi encoding; vì vậy **`application/json; charset=utf-8` là dạng thường gặp trong thực tế nhưng tham số này không có ngữ nghĩa chuẩn để làm đổi cách diễn giải JSON cho các phía tuân chuẩn**. API nên công bố `application/json` và dùng UTF-8, tránh phụ thuộc vào việc client tự chọn encoding khác.

Tên trường và giá trị chuỗi Unicode có thể xuất hiện trong JSON, nhưng **byte-level encoding và schema** vẫn là hai vấn đề khác nhau. Ví dụ chuỗi `"Hà Nội"` là dữ liệu văn bản trong JSON, không phải một media type riêng.

### XML và charset

Một XML response có thể gửi:

```http
Content-Type: application/xml; charset=utf-8
```

XML còn có khai báo encoding bên trong tài liệu. Server phải tạo dữ liệu nhất quán giữa byte thực, khai báo và metadata HTTP; nếu mâu thuẫn, client có thể parse sai hoặc từ chối. Những API trao đổi XML nên thống nhất namespace, schema và quy tắc encoding.

### Multipart/form-data cho upload

Khi upload nhiều phần, client thường gửi:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=----api-boundary-123
Accept: application/json

------api-boundary-123
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"purpose":"invoice"}
------api-boundary-123
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

[binary PDF bytes]
------api-boundary-123--
```

Ví dụ mang tính **minh họa cấu trúc**; dòng `[binary PDF bytes]` là placeholder giải thích, không phải bytes của một file PDF hợp lệ, và body thật phải dùng ranh giới/CRLF theo chuẩn multipart. `boundary` là tham số quan trọng để parser tách các part; không nên tự gán header `multipart/form-data` mà quên boundary nếu thư viện HTTP đang tự xây body và header cho bạn.

Từng part có thể có **Content-Type riêng**, độc lập với Content-Type tổng thể `multipart/form-data`.

### Dữ liệu nhị phân

Khi API nhận PDF trực tiếp:

```http
POST /v1/documents HTTP/1.1
Content-Type: application/pdf
Accept: application/json

[PDF file bytes]
```

`application/pdf` diễn đạt cụ thể hơn `application/octet-stream`. Nếu API nhận nhiều loại file, phải có allowlist media type, kiểm tra nội dung thực và quy tắc lưu trữ an toàn; header do client tự công bố **không phải bằng chứng đáng tin cậy** về loại file.

## 11. Phân biệt Content-Type với Content-Encoding và Accept-Encoding

Hai cặp header diễn đạt hai tầng khác nhau:

| Header | Bên thường gửi | Nói điều gì? |
|---|---|---|
| **`Content-Type`** | Request hoặc response | Media type của representation, ví dụ JSON/XML/PDF |
| **`Accept`** | Request | Các media type client sẵn sàng nhận ở response |
| **`Content-Encoding`** | Request hoặc response | Nội dung đã được mã hóa thêm bằng content coding nào, ví dụ `gzip` |
| **`Accept-Encoding`** | Thường request | Client có thể giải mã những content coding nào ở response, ví dụ `gzip`, `br` |
| **`Content-Language`** | Request hoặc response | Ngôn ngữ tự nhiên dự định cho nội dung, nếu phù hợp |
| **`Accept-Language`** | Request | Ngôn ngữ tự nhiên mà client ưu tiên |

Ví dụ một response chứa JSON nhưng được nén gzip:

```http
GET /v1/reports/summary HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept, Accept-Encoding

[gzip-compressed JSON bytes]
```

**`Content-Type` vẫn là `application/json`** vì representation sau khi giải mã nén là JSON; `Content-Encoding: gzip` cho biết cần giải mã gzip để lấy nội dung JSON. Không biến thành `application/gzip` chỉ vì JSON đã được nén, trừ khi chính **tài nguyên được trao đổi** là một file gzip như định dạng ứng dụng độc lập.

`Accept: application/json` **không nói** client có giải mã gzip được không; việc này thuộc `Accept-Encoding`. Tương tự, `Accept-Encoding: gzip` không làm server hiểu client muốn nhận JSON thay vì XML.

Trong giao thức HTTP mới, `Transfer-Encoding` có vai trò khác và **không phải** header thương lượng media type. Đừng nhầm chunked framing trong HTTP/1.1 với compression của representation.

## 12. Cache và Vary: đừng trả nhầm biến thể biểu diễn

Khi cùng một URI có thể trả JSON hoặc XML, cache cần biết **request header nào ảnh hưởng việc chọn representation**.

Ví dụ hai client:

```http
GET /v1/products/SKU-51 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
GET /v1/products/SKU-51 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

Nếu server thực sự thương lượng theo `Accept` và response có thể được lưu cache, nên trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept

{"sku":"SKU-51","name":"Notebook"}
```

`Vary: Accept` nói với cache rằng **nội dung response được chọn dựa trên header Accept của request**, vì vậy không thể dùng bản JSON như thể nó phù hợp với một request chỉ chấp nhận XML. Với các biến thể nén, `Vary: Accept-Encoding` cũng có thể cần thiết.

### Những điểm cần thiết kế nhất quán

- Nếu server thương lượng theo `Accept`, cấu hình CDN/gateway/cache phải hỗ trợ phân biệt các variant tương ứng.
- `Vary` **không** tự bảo vệ dữ liệu của người dùng; response cá nhân cần chính sách cache phù hợp, thường `private` hoặc `no-store` tùy yêu cầu.
- `ETag` phải có ý nghĩa với representation cụ thể và các biến thể encoding; không nên dùng strong ETag sai quy tắc cho byte khác nhau.
- `304 Not Modified` là kết quả của **conditional GET**, không phải `406` hay `415`. Cache cần dùng đúng validator/variant.
- Nếu API luôn trả JSON, không cần cố thêm `Vary: Accept` như một vật trang trí; nó có thể làm giảm hiệu quả cache nếu không có variant thực.

Tối ưu hiệu năng phải xét cả chi phí serialize JSON/XML, nén, cache hit rate, khả năng streaming, kích thước payload và latency. Thêm nhiều biến thể định dạng **có thể** tăng nhu cầu lưu cache, kiểm thử và bảo trì schema.

## 13. Thiết kế hợp đồng khi hỗ trợ nhiều biểu diễn

Không phải API nào cũng cần nhiều định dạng. Hỗ trợ thêm XML hay CSV chỉ để “phòng hờ” có thể làm tăng chi phí triển khai và tương thích.

### Phạm vi hỗ trợ cần công bố theo từng thao tác

Ví dụ một hợp đồng giả định:

| Endpoint | Request Content-Type hỗ trợ | Response Content-Type thành công | Ghi chú |
|---|---|---|---|
| `GET /v1/orders/{id}` | Không có request body | `application/json`, `application/xml` | Chọn theo `Accept` |
| `POST /v1/orders` | `application/json` | `application/json` | Tạo đơn; nếu chỉ nhận XML thì có thể 406 |
| `POST /v1/files` | `multipart/form-data` | `application/json` | Cần boundary đúng |
| `GET /v1/reports/{id}/file` | Không có request body | `text/csv`, `application/pdf` | Phụ thuộc định dạng báo cáo đã tạo |
| `GET /v1/health` | Không có request body | `application/json` hoặc không body theo status | Không nhất thiết đa định dạng |

**Không nên suy ra** vì server trả XML ở endpoint GET nên nó cũng nhận XML trong POST, hoặc vì có CSV trong xuất báo cáo nên mọi tài nguyên có thể được thương lượng thành CSV.

### Contract-first và OpenAPI

Khi dùng OpenAPI, phần `requestBody.content` mô tả **media type request** được hỗ trợ; phần `responses[status].content` mô tả **media type response** của từng status. Ví dụ rút gọn:

```yaml
paths:
  /v1/orders:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '415':
          description: Unsupported request media type
        '406':
          description: No acceptable response representation
```

Ví dụ này **chỉ minh họa nơi khai báo media type**; một hợp đồng production còn phải mô tả authorization, Location header, status khác, schema lỗi, điều kiện idempotency và mọi hành vi phụ thuộc nghiệp vụ.

### Media type vendor và versioning

Một hệ thống có thể công bố:

```http
Accept: application/vnd.example.order-v2+json
```

Khi đó **server và consumer phải thống nhất chính xác ý nghĩa media type này**. Không phải cứ thêm `+json` là được quyền xem mọi schema giống nhau, và không phải mọi client/proxy tự hiểu phiên bản vendor.

Có thể version hợp đồng bằng URI (`/v2/...`), media type hoặc cơ chế khác. Điều quan trọng không phải hình thức mà là **tính tương thích với consumer hiện hữu**, chính sách thay đổi trường, enum, lỗi và giai đoạn hỗ trợ song song.

## 14. Bảo mật: không tin tuyệt đối vào header và tránh content sniffing

Client tự gửi `Content-Type`, vì vậy server **không được coi header là bằng chứng dữ liệu an toàn**. Những rủi ro phổ biến:

1. **Parser confusion:** server hoặc proxy xử lý `Content-Type` khác nhau, dẫn đến parse sai hoặc bỏ qua validation. Duy trì allowlist và hành vi từ chối nhất quán.
2. **File upload giả mạo:** file chứa script nhưng khai báo `image/png`. Kiểm tra định dạng thực, giới hạn dung lượng, không thực thi nội dung upload; quét nếu policy yêu cầu.
3. **XML parser nguy hiểm:** khi hỗ trợ XML, vô hiệu hoặc hạn chế external entities/DTD, kiểm soát tài nguyên parser để giảm XXE và entity expansion.
4. **Content sniffing ở browser:** đối với nội dung không cần suy đoán media type, cân nhắc `X-Content-Type-Options: nosniff` và `Content-Type` đúng, đặc biệt khi phục vụ file/asset.
5. **Chuyển đổi định dạng không an toàn:** XML/CSV/JSON có quy tắc escape khác nhau. Nếu xuất CSV dùng cho bảng tính, cần phòng chống công thức độc hại (CSV injection) theo ngữ cảnh consumer.
6. **Rò rỉ dữ liệu qua cache variant:** phải tách nội dung theo user/quyền và header thích hợp; `Vary: Accept` không thay thế `Cache-Control`, auth hay kiểm soát access.
7. **Từ chối dịch vụ parser:** giới hạn body size, độ sâu JSON/XML, số phần tử và thời gian xử lý; không mở tất cả media type nếu không phục vụ nhu cầu đã xác nhận.

Bảo mật gắn với **chuỗi tiếp nhận–parse–validate–xử lý–serialize**. Nếu server bỏ qua `Content-Type` và cố parse body theo nhiều bộ giải mã tuần tự, hành vi có thể khó dự đoán và khó giám sát.

## 15. Kiểm thử và chẩn đoán lỗi thương lượng nội dung

Một bộ kiểm thử tốt cần bao gồm cả hai chiều request và response.

### Bộ test gợi ý

| Test | Request chính | Kết quả cần xác minh |
|---|---|---|
| JSON vào, JSON ra | `Content-Type: application/json`, `Accept: application/json` | Parse/validate đúng, response Content-Type đúng |
| JSON vào, XML ra | `Content-Type: application/json`, `Accept: application/xml` | Đúng nếu endpoint hỗ trợ; nếu không, xử lý theo policy |
| XML đầu vào không được hỗ trợ | `Content-Type: application/xml` cho POST chỉ nhận JSON | `415` hoặc hành vi từ chối được công bố |
| Chỉ chấp nhận kiểu response không hỗ trợ | `Accept: text/plain` trên GET chỉ xuất JSON | `406` nếu endpoint áp dụng strict negotiation |
| Không có Accept | GET không có `Accept` | Chọn default theo hợp đồng, không suy ra tự động JSON từ HTTP |
| q=0 từ chối JSON | `Accept: application/json;q=0, */*;q=1` | Không chọn JSON nếu tuân thủ preference |
| Wildcard và q cụ thể | `Accept: application/*;q=0.8, application/json;q=0.1` | JSON có q hiệu lực 0.1; kiểm tra representation khác |
| Content-Type đúng nhưng body sai | JSON media type + JSON không parse được | Lỗi cú pháp, không nhầm với 415 |
| Schema không đúng | Body JSON hợp lệ nhưng sai field/kiểu | Lỗi validation, không nhầm 406 |
| Có gzip | `Accept-Encoding: gzip` | Đúng `Content-Encoding`, parser xử lý sau giải nén |
| Cache có variant | GET JSON và GET XML cùng URI | `Vary`/cache key phù hợp, không trả sai định dạng |
| Response không có body | Response `204` | Client không cố parse JSON |

### Ví dụ thử bằng curl

```bash
# Client yêu cầu JSON
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders/ord_2048'

# Client yêu cầu XML
curl -i \
  -H 'Accept: application/xml' \
  'https://api.example.test/v1/orders/ord_2048'

# Gửi JSON tới endpoint tạo đơn
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"customerId":"cus_17","items":[{"sku":"SKU-51","quantity":2}]}' \
  'https://api.example.test/v1/orders'
```

Các lệnh dùng domain `api.example.test` minh họa, không phải máy chủ hoạt động. Khi thử API thật cần URL, token và dữ liệu thử nghiệm phù hợp; **không sử dụng khóa hoặc thông tin nhạy cảm trong log/câu lệnh chia sẻ công khai**.

### Ghi log để chẩn đoán

Trong gateway/server, log có chọn lọc:

- HTTP method, route và status code.
- Request `Content-Type`, `Accept` và response `Content-Type`.
- Representation được chọn, media type không được hỗ trợ, số lần gặp `406`/`415`.
- Correlation ID, thời gian parse/serialize và lỗi schema theo loại.

Không ghi request body nhạy cảm chỉ để debug negotiation. Khi lỗi, phản hồi nên gợi ý định dạng hỗ trợ theo mức thông tin được phép công bố.

## 16. Bài tập thực hành

Giả sử có API minh họa: `GET /v1/products/{id}` hỗ trợ response `application/json` và `application/xml`, default là JSON; `POST /v1/orders` **chỉ nhận request JSON và chỉ trả response JSON**. Với những endpoint đó, hãy trả lời từng tình huống.

**Câu 1.** Client gọi GET sản phẩm với `Content-Type: application/json` nhưng không có `Accept`. Header Content-Type này có buộc server trả JSON không?

**Câu 2.** Client gọi GET sản phẩm với `Accept: application/xml;q=0.8, application/json;q=0.5`. Nếu không có ràng buộc khác, server nên chọn gì?

**Câu 3.** Client gọi GET sản phẩm với `Accept: application/json;q=0, */*;q=1`. Server có nên chọn JSON không?

**Câu 4.** Client POST đơn với body XML, `Content-Type: application/xml` và `Accept: application/json`. Lỗi nào phù hợp?

**Câu 5.** Client POST đơn với body JSON hợp lệ nhưng `Accept: application/xml`. Nếu server bắt buộc tôn trọng Accept, kết quả thương lượng response phải thế nào? Có nên tạo đơn trước khi phát hiện sự không tương thích không?

**Câu 6.** Client POST đơn với `Content-Type: application/json` nhưng body `{"items": [}`. Có nên dùng `415` vì request bị lỗi không?

**Câu 7.** Server trả JSON nén gzip với `Content-Type: application/json` và `Content-Encoding: gzip`. Client cần làm gì trước khi parse JSON?

**Câu 8.** Một CDN cache phản hồi JSON của GET sản phẩm. Client tiếp theo chỉ nhận XML nhưng CDN trả JSON. Thiếu hoặc cấu hình sai điều gì?

**Câu 9.** Client gửi `Accept: application/json;q=0.2, application/*;q=0.9`. Nếu server còn có XML, nên so sánh mức ưu tiên như thế nào?

**Câu 10.** Một file chứa HTML/script được upload với `Content-Type: image/png`. Server có thể tin header để coi file an toàn không?

### Đáp án và giải thích

1. **Không.** Request Content-Type mô tả body request nếu có; GET không có body thì header không mang ý nghĩa yêu cầu response JSON. Khi Accept vắng mặt, server chọn default theo hợp đồng (ở ví dụ là JSON).
2. **XML**, vì q hiệu lực của XML (0.8) cao hơn JSON (0.5), giả sử cả hai representation đều được hỗ trợ và không có tiêu chí khác.
3. **Không nên chọn JSON** khi tuân thủ Accept: range `application/json` cụ thể với q=0 loại JSON; `*/*` không ghi đè được sự từ chối cụ thể. Có thể chọn XML.
4. **`415 Unsupported Media Type`**, vì endpoint POST chỉ nhận JSON; Accept JSON không sửa được vấn đề input XML.
5. **`406 Not Acceptable`** theo chính sách strict vì endpoint chỉ trả JSON. Nên kiểm tra khả năng thương lượng **trước khi thực hiện side effect không thể đảo ngược**, hoặc phải có cơ chế idempotency/tra cứu kết quả rõ.
6. **Không.** `Content-Type` chỉ đúng media type; body JSON sai cú pháp thì thường là **`400 Bad Request`**, không phải 415.
7. **Giải mã gzip trước**, sau đó parse body được chỉ định là JSON. `Accept-Encoding` và `Content-Encoding` khác `Accept` và `Content-Type`.
8. Cần kiểm tra **`Vary: Accept`**, cache key/behavior tương ứng và chính sách phân phối các variant. Nếu response phụ thuộc Accept, cache không được dùng nhầm bản JSON cho request chỉ chấp nhận XML.
9. JSON có **q hiệu lực 0.2** theo range cụ thể; XML có thể khớp `application/*;q=0.9`. Nếu hỗ trợ cả hai và không có điều kiện khác, **XML** được ưu tiên.
10. **Không.** Header do client khai báo; cần giới hạn media type, kiểm tra nội dung, kiểm soát lưu trữ và không thực thi file tùy tiện.

## 17. Checklist khi công bố hợp đồng biểu diễn dữ liệu

- [ ] Mỗi endpoint ghi rõ **request media type được chấp nhận** và **response media type có thể trả**.
- [ ] Phân biệt request `Content-Type`, request `Accept` và response `Content-Type`.
- [ ] Không gửi Content-Type cho GET chỉ với mục đích yêu cầu JSON.
- [ ] Khi response có nhiều kiểu, định nghĩa default, wildcard, q và chính sách `406`.
- [ ] Dùng `415` cho kiểu/coding của request không được hỗ trợ; tách khỏi `400`/`422` và `409`.
- [ ] Không để thao tác có tác dụng phụ commit rồi báo lỗi thương lượng khiến client vô tình tạo trùng.
- [ ] Xác minh client kiểm tra response Content-Type trước khi parse, kể cả với lỗi.
- [ ] JSON/XML/CSV/file có schema, encoding, parser và giới hạn dữ liệu thích hợp.
- [ ] Phân biệt Content-Type với Content-Encoding và Accept với Accept-Encoding.
- [ ] Khi cache có negotiated variants, dùng `Vary` và cache policy đúng.
- [ ] Kiểm tra bảo mật upload, parser XML, content sniffing và nguy cơ lộ dữ liệu.
- [ ] Tài liệu OpenAPI mô tả media type theo từng operation và từng response status.
- [ ] Có contract test cho q=0, wildcard, sai media type, sai cú pháp, thiếu Accept, 204, gzip và cache.

**Kết luận:** `Content-Type` trả lời **“thông điệp này chứa dữ liệu được biểu diễn theo kiểu nào?”**, còn `Accept` trả lời **“client sẵn sàng nhận những kiểu dữ liệu nào từ server?”**. Thiết kế tốt xử lý hai chiều độc lập, thương lượng rõ ràng, phân biệt đúng `415` với `406` và không đồng nhất media type với schema. Khi kết hợp với validation, kiểm soát cache, bảo mật parser và thử nghiệm tương thích, API sẽ giao tiếp đáng tin cậy dù các consumer sử dụng những định dạng khác nhau.
