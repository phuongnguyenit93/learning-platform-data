# Đọc một cặp yêu cầu–phản hồi thô và xác định từng thành phần

Một API client báo “gọi endpoint thành công” thường chỉ cho ta status code hoặc object đã parse. Nhưng để hiểu **vì sao server xử lý request theo cách đó**, cần biết đọc cặp thông điệp HTTP ở dạng gần với dữ liệu truyền trên đường kết nối: method, URL đích, phiên bản giao thức, các HTTP fields, dòng phân cách, body và quy tắc xác định điểm kết thúc.

Bài này lấy một giao dịch **`POST /orders` → `201 Created`** làm ví dụ xuyên suốt. Ta sẽ đọc từng dòng request và response, liên hệ các thành phần qua hai chiều giao tiếp, kiểm tra độ dài body theo byte, rồi luyện phân tích tình huống cache, redirect, content negotiation và lỗi truyền tải. Các ví dụ dùng cú pháp **HTTP/1.1**, sau đó đối chiếu với cách biểu diễn trong HTTP/2 và HTTP/3.

**Sau bài học, bạn có thể:**

1. Phân biệt request với response khi chỉ nhìn vào dòng đầu của thông điệp.
2. Chỉ ra chính xác **start-line**, **header section**, **dòng trống phân cách**, **message body** và **điểm kết thúc thông điệp**.
3. Kết hợp method, request target, `Host`, status và fields để hiểu đúng ý nghĩa giao dịch.
4. Kiểm tra `Content-Length` theo **byte**, nhận diện trường hợp không có body và các cơ chế framing khác.
5. Dùng cùng phương pháp để phân tích `304`, redirect, content negotiation và lỗi truyền tải.

## 1. Quy ước đọc thông điệp “thô” trong bài

Một HTTP/1.1 message thông thường có cấu trúc khái quát:

```text
START-LINE\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
[MESSAGE-BODY nếu có]
```

Đây là **ký hiệu trình bày**, không phải một message được gửi nguyên cả dấu ngoặc vuông. `\r\n` là cách viết cho hai byte **CR** (`0D` hệ 16) và **LF** (`0A` hệ 16). Chúng kết thúc start-line và từng dòng field. Một `CRLF` đứng riêng sau các field tạo **dòng trống** kết thúc header section.

Trong các khối code `http` bên dưới, các dòng được hiển thị bằng cách xuống hàng cho dễ đọc. **Khi thực sự gửi HTTP/1.1, ký tự phân cách dòng cú pháp là CRLF**, và nội dung body gồm đúng các byte được mô tả — không tự tính thêm dấu xuống hàng mà trình hiển thị Markdown tạo ra sau JSON.

| Thành phần | Vị trí | Cách nhận diện |
| --- | --- | --- |
| **Request line** | Dòng đầu request | `METHOD request-target HTTP/1.1` |
| **Status line** | Dòng đầu response | `HTTP/1.1 status-code reason-phrase` |
| **HTTP fields** | Giữa start-line và dòng trống | Các dòng `Name: value` |
| **Header terminator** | Sau field cuối | Một dòng chỉ chứa `CRLF` |
| **Body** | Sau dòng trống, nếu có | Dãy byte được xác định theo framing |
| **Message boundary** | Sau byte body cuối cùng, hoặc ngay sau header nếu không có body | Không thể suy chỉ từ lần đọc socket hay số dòng text |

> **Không nhầm hai chiều:** Request do client gửi và response do server gửi là **hai HTTP messages riêng biệt**. Đặt chúng trong hai code block không có nghĩa chuỗi byte response được nối trực tiếp sau request theo cùng một chiều kết nối.

## 2. Cặp thông điệp gốc: tạo đơn hàng

Giả sử client gửi yêu cầu tạo đơn gồm mã hàng `B7` và số lượng `2`. Những tên host/path bên dưới chỉ phục vụ học tập, không khẳng định có máy chủ thật tại địa chỉ đó.

### 2.1. Client → Server: request

```http
POST /orders?source=mobile HTTP/1.1
Host: api.example.test
User-Agent: LearningClient/1.0
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"B7","qty":2}
```

### 2.2. Server → Client: response

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19
Cache-Control: no-store
ETag: "order-42-v1"

{"id":42,"ok":true}
```

Trong ví dụ này, client không gửi trailer; response cũng không có trailer. Cả hai thông điệp đều có body được phân định bằng `Content-Length`. Server chọn status `201` để báo tài nguyên mới đã được tạo; `Location` chỉ ra URI tham chiếu đến tài nguyên đó.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /orders?source=mobile + fields + JSON 20 byte
    Note over S: Đọc request line, Host, fields, body
    Note over S: Xử lý tạo đơn và gán ID 42
    S-->>C: 201 Created + Location + JSON 19 byte
    Note over C: Kiểm tra status, metadata và parse JSON
```

### 2.3. Bảng ghép hai chiều của giao dịch

| Câu hỏi | Request trả lời thế nào? | Response trả lời thế nào? |
| --- | --- | --- |
| Ai khởi tạo? | Client | Server phản hồi yêu cầu đã nhận |
| Muốn làm gì / kết quả ra sao? | `POST` yêu cầu xử lý nội dung để tạo đơn | `201 Created` báo tài nguyên được tạo |
| Nhắm đến đâu? | `/orders?source=mobile` và `Host: api.example.test` | `Location: /orders/42` cho tài nguyên mới |
| Muốn nhận kiểu gì / thực tế trả gì? | `Accept: application/json` | `Content-Type: application/json` |
| Nội dung đi qua là gì? | JSON đầu vào `{"sku":"B7","qty":2}` | JSON kết quả `{"id":42,"ok":true}` |
| Độ dài body được phân định thế nào? | `Content-Length: 20` | `Content-Length: 19` |
| Có metadata khác không? | `User-Agent` nhận diện phần mềm gửi | `Cache-Control`, `ETag` phục vụ xử lý tiếp theo |

**Ý nghĩa quan trọng:** Body request và body response **không phải cùng một đối tượng**. Request body là dữ liệu mà phương thức `POST` yêu cầu server xử lý; response body là dữ liệu server lựa chọn để mô tả kết quả. Server có thể trả `201` mà không buộc phải lặp lại toàn bộ JSON đầu vào.

## 3. Bước 1 — Xác định start-line và thông tin điều khiển

### 3.1. Request line

```text
POST /orders?source=mobile HTTP/1.1
│    │                     │
│    │                     └── HTTP version
│    └── request target
└── method
```

Giải nghĩa:

- **`POST`:** method cho biết client muốn tài nguyên đích xử lý dữ liệu đi kèm theo ngữ nghĩa của nó. Đây không phải `GET`; chỉ thay method đã có thể làm thay đổi hành vi server.
- **`/orders?source=mobile`:** request target dạng **origin-form**. Path là `/orders`, query là `source=mobile`. Phần query thuộc **target URI**, không phải một HTTP field và cũng không phải JSON body.
- **`HTTP/1.1`:** phiên bản giao thức được khai báo trong request line. Ở HTTP/2 và HTTP/3, các thành phần tương đương không xuất hiện dưới dạng dòng này.
- Các thành phần trong request line được phân cách bằng dấu cách (`SP`) theo cú pháp HTTP/1.1 và dòng kết thúc bằng `CRLF`.

Request line origin-form không ghi sẵn scheme và authority đầy đủ. Trong ví dụ, `Host: api.example.test` xác định host của request; scheme như `http` hay `https` còn phụ thuộc bối cảnh giao tiếp, kết nối và quy tắc xác định target URI. **Không suy đoán chắc chắn là HTTPS chỉ vì thấy một tên host.**

### 3.2. Status line

```text
HTTP/1.1 201 Created
│        │   │
│        │   └── reason phrase
│        └── status code
└── HTTP version
```

- **`HTTP/1.1`** là phiên bản xuất hiện trong status line.
- **`201`** là status code ba chữ số. Trong tình huống này, nó cho biết việc tạo tài nguyên thành công.
- **`Created`** là reason phrase dễ đọc. Nó **không quyết định ngữ nghĩa**; một client phải dựa vào số `201`, không parse chữ `Created` để kết luận thành công.

**Phân biệt:** Request line **có method và request target**, không có status code. Status line **có status code**, không chứa method hoặc URI request. Nếu log hiển thị URL ngay cạnh status, đó có thể là **thông tin bổ sung của công cụ**, không phải cú pháp status line HTTP/1.1.

## 4. Bước 2 — Đọc từng HTTP field mà không đánh đồng vai trò

### 4.1. Các request fields

| Dòng field | Tên trường | Giá trị | Ý nghĩa khi đọc |
| --- | --- | --- | --- |
| `Host: api.example.test` | `Host` | `api.example.test` | Authority đích trong request HTTP/1.1; cần hợp lệ và nhất quán |
| `User-Agent: LearningClient/1.0` | `User-Agent` | `LearningClient/1.0` | Thông tin về phần mềm tạo request |
| `Accept: application/json` | `Accept` | `application/json` | Client ưu tiên/chấp nhận response dạng JSON |
| `Content-Type: application/json` | `Content-Type` | `application/json` | Request content được mô tả là JSON |
| `Content-Length: 20` | `Content-Length` | `20` | Body request dài đúng 20 byte khi field được dùng cho framing |

Chú ý hai trường đều chứa `application/json` nhưng khác mục đích:

- `Accept` nói về **loại biểu diễn client có thể nhận trong response** (*content negotiation*).
- `Content-Type` nói về **media type của content/representation data gắn với message đang xét**. Ở request hiện tại, nó mô tả JSON gửi lên.

`Content-Type` chỉ là metadata. Server vẫn phải kiểm tra body có thực sự là JSON hợp lệ và đáp ứng quy tắc nghiệp vụ hay không.

### 4.2. Các response fields

| Dòng field | Tên trường | Giá trị | Ý nghĩa khi đọc |
| --- | --- | --- | --- |
| `Location: /orders/42` | `Location` | `/orders/42` | URI reference của tài nguyên mới trong ngữ cảnh `201` |
| `Content-Type: application/json` | `Content-Type` | `application/json` | Response content được mô tả là JSON |
| `Content-Length: 19` | `Content-Length` | `19` | Body response được phân định bằng 19 byte |
| `Cache-Control: no-store` | `Cache-Control` | `no-store` | Chỉ dẫn cache không lưu theo phạm vi quy định |
| `ETag: "order-42-v1"` | `ETag` | `"order-42-v1"` | Validator liên quan đến biểu diễn được chọn |

**`Location` không phải request line mới.** Nó cung cấp URI reference để client biết vị trí tài nguyên vừa tạo; với redirect `3xx`, cùng field này mang đích điều hướng theo ngữ nghĩa status tương ứng.

**`ETag` không phải body và không phải status.** Client có thể sử dụng validator cho những request có điều kiện về sau, nhưng không được mặc định giá trị này có thể so sánh với mọi biến thể hay URI khác.

### 4.3. Quy tắc cú pháp khi đọc field

Một HTTP/1.1 field line có dạng:

```text
Field-Name: field value\r\n
```

- Tên field là token hợp lệ và **không phân biệt chữ hoa/thường**: `Content-Type` và `content-type` cùng tên.
- Không có khoảng trắng giữa tên và dấu `:`. `Content-Type : application/json` là cú pháp request HTTP/1.1 không hợp lệ.
- Khoảng trắng tùy chọn (`OWS`) quanh giá trị được xử lý theo cú pháp; **ý nghĩa giá trị** tùy từng field.
- Không tự gộp mọi field lặp tên bằng dấu phẩy: những field như `Set-Cookie` có quy tắc riêng.
- Không sửa tùy tiện chữ hoa/chữ thường **trong giá trị**; ví dụ phần opaque của `ETag` có quy tắc so sánh riêng.

## 5. Bước 3 — Tìm dòng trống và điểm bắt đầu body

Ở cấp byte, đoạn đầu request có thể được mô tả như sau:

```text
POST /orders?source=mobile HTTP/1.1\r\n
Host: api.example.test\r\n
User-Agent: LearningClient/1.0\r\n
Accept: application/json\r\n
Content-Type: application/json\r\n
Content-Length: 20\r\n
\r\n
{"sku":"B7","qty":2}
```

Đọc theo thứ tự:

1. `CRLF` sau `HTTP/1.1` kết thúc **request line**.
2. Mỗi `CRLF` tiếp theo kết thúc **một field line**.
3. `CRLF` **đứng riêng** sau field cuối kết thúc **header section**.
4. Byte đầu tiên sau dòng trống là điểm **bắt đầu body**, nếu có.
5. **Body kết thúc theo quy tắc framing**, ở đây đọc chính xác **20 byte**, không phải tìm một dòng trống kế tiếp.

Phần response tương ứng:

```text
HTTP/1.1 201 Created\r\n
Location: /orders/42\r\n
Content-Type: application/json\r\n
Content-Length: 19\r\n
Cache-Control: no-store\r\n
ETag: "order-42-v1"\r\n
\r\n
{"id":42,"ok":true}
```

Sau dòng trống, response body có **19 byte**. Nếu kết nối HTTP/1.1 vẫn mở, byte nhận được sau 19 byte ấy **không thuộc body của response này**.

> **Mẹo đọc raw HTTP:** Chuỗi `\r\n\r\n` sau field line cuối thường biểu diễn “hết field + một dòng rỗng”. Nó giúp tìm **ranh giới header/body**, không phải quy tắc tổng quát để tìm điểm kết thúc mọi body. Body có thể chứa CRLF, dấu hai chấm, thậm chí các dòng trông như header.

## 6. Bước 4 — Kiểm tra độ dài body theo byte

Trong ví dụ chính, cả request và response dùng JSON ASCII, nên có thể kiểm tra bằng cách đếm từng phần:

**Request body:** `{"sku":"B7","qty":2}`

| Đoạn | Số byte ASCII |
| --- | ---: |
| `{` | 1 |
| `"sku":"B7"` | 10 |
| `,` | 1 |
| `"qty":2` | 7 |
| `}` | 1 |
| **Tổng** | **20** |

**Response body:** `{"id":42,"ok":true}`

| Đoạn | Số byte ASCII |
| --- | ---: |
| `{` | 1 |
| `"id":42` | 7 |
| `,` | 1 |
| `"ok":true` | 9 |
| `}` | 1 |
| **Tổng** | **19** |

Ở bảng thứ hai, tổng số byte là **1 + 7 + 1 + 9 + 1 = 19**; giá trị này khớp với `Content-Length: 19` của response. Hãy luôn kiểm tra độ dài byte bằng công cụ thay vì ước lượng từ mắt nhìn.

Để tránh nhầm trong code, ví dụ Java:

```java
import java.nio.charset.StandardCharsets;

public class BodyLengthDemo {
    public static void main(String[] args) {
        String requestBody = "{\"sku\":\"B7\",\"qty\":2}";
        String responseBody = "{\"id\":42,\"ok\":true}";

        System.out.println(requestBody.getBytes(StandardCharsets.UTF_8).length);  // 20
        System.out.println(responseBody.getBytes(StandardCharsets.UTF_8).length); // 19
    }
}
```

**Không dùng `String.length()` để tự điền `Content-Length` trong mọi trường hợp.** Độ dài chuỗi Java tính theo đơn vị UTF-16, còn HTTP cần số **byte được truyền**. Ví dụ `Xin chào` có 8 ký tự hiển thị nhưng dài **9 byte UTF-8**. Nếu body có ký tự xuống dòng, byte `CR`/`LF` thật sự nằm trong body cũng phải được tính.

### 6.1. Nếu `Content-Length` không khớp thì sao?

- **Khai báo dài hơn thực tế:** nếu request/response phải có 20 byte mà kết nối dừng sau 15 byte, message **chưa hoàn chỉnh**. Bên nhận có thể chờ thêm, phát hiện đóng kết nối sớm hoặc báo lỗi.
- **Khai báo ngắn hơn thực tế:** các byte thừa có thể bị hiểu như byte mở đầu message kế tiếp, gây sai phân tích và rủi ro bảo mật.
- **Vừa có `Content-Length` vừa có `Transfer-Encoding`:** đây là trường hợp nguy hiểm; bên gửi HTTP/1.1 không được tạo message mang cả hai, và bên nhận phải xử lý theo quy tắc RFC 9112.

Ví dụ minh họa một response **không hoàn chỉnh**:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Content-Length: 5\r\n
\r\n
Hi
[kết nối bị ngắt]
```

Client mới nhận **2/5 byte** mà server tuyên bố sẽ gửi. Đây là lỗi framing/truyền tải, **không phải** một response content hợp lệ dài 2 byte.

## 7. Bước 5 — Xác định ngữ nghĩa của cả giao dịch

Khi đã tách được từng dòng và body, ta đọc **quan hệ giữa hai message**, không chỉ đọc từng message riêng:

1. **Target:** client gửi `POST` đến tài nguyên `/orders` với query `source=mobile` trên authority `api.example.test`.
2. **Input:** client khai báo và gửi JSON gồm `sku`, `qty`. Server cần kiểm tra nội dung theo quy tắc API.
3. **Result:** server trả `201 Created`, biểu thị một hoặc nhiều tài nguyên được tạo theo ngữ nghĩa response.
4. **Reference:** `Location: /orders/42` chỉ URI tham chiếu của tài nguyên mới, có thể được client dùng ở một request sau.
5. **Output:** server trả một JSON **khác** mô tả kết quả. Client chỉ parse sau khi HTTP layer nhận đủ 19 byte và giải các lớp encoding nếu có.
6. **Caching:** `Cache-Control: no-store` có ý nghĩa khác `no-cache`; không coi mặc định response `201` được dùng lại tùy ý chỉ vì `ETag` xuất hiện.
7. **Kết nối:** status `201` không bắt buộc kết nối TCP đóng. Với HTTP/1.1, kết nối có thể được duy trì; phân định đúng `Content-Length` giúp đọc message tiếp theo mà không ghép nhầm byte.

Nếu server thay response bằng `400 Bad Request` hoặc `422 Unprocessable Content`, đó là **kết quả khác** của request, không chứng minh rằng request line hay body bị thay đổi trên đường truyền. Hãy đọc status và nội dung lỗi thực tế để xác định lớp có vấn đề.

## 8. Cùng phương pháp với những cặp request–response khác

### 8.1. Cache validation: `GET` → `304 Not Modified`

**Request:**

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v3"
Accept: application/json

```

**Response:**

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v3"
Cache-Control: max-age=120

```

**Đọc từng thành phần:** `GET` nhắm đến `/catalog`; `If-None-Match` gửi validator của bản đã lưu; `304` cho biết response có điều kiện không gửi lại representation content; `ETag` và `Cache-Control` là **response fields phục vụ cache**. Response `304` **không có body**, nên dòng trống kết thúc header cũng kết thúc thông điệp.

Không đọc `304` thành `200` với JSON rỗng. Cache có thể dùng representation đã lưu phù hợp sau khi xử lý metadata theo quy tắc.

### 8.2. Redirect: `GET` → `307 Temporary Redirect`

**Request:**

```http
GET /old-report HTTP/1.1
Host: docs.example.test

```

**Response:**

```http
HTTP/1.1 307 Temporary Redirect
Location: /new-report
Content-Length: 0

```

**Đọc từng thành phần:** request target là `/old-report`; status `307` là tín hiệu chuyển hướng tạm thời; `Location` là URI reference của đích tiếp theo. `Content-Length: 0` nói response body có độ dài 0 trong trường hợp này. Nếu client tự theo redirect, `307` yêu cầu **giữ nguyên method** (khác với một số hành vi lịch sử của `301`/`302`). Bản thân `Location` không phải một request line mới.

### 8.3. Content negotiation: `Accept` khác `Content-Type`

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Content-Length: 16

{"title":"HTTP"}
```

**Đọc từng thành phần:** request fields `Accept` và `Accept-Language` nêu ưu tiên client; response fields `Content-Type` và `Content-Language` mô tả biểu diễn server chọn. `Vary` giúp cache biết những request fields ảnh hưởng việc chọn biến thể. JSON `{"title":"HTTP"}` chứa **16 byte ASCII**. Nếu content được nén bằng `Content-Encoding: gzip`, `Content-Length` (khi dùng để framing) tính **số byte đã mã hóa**, không phải số ký tự JSON sau giải nén.

### 8.4. Response không có content: `HEAD` và `204`

```http
HEAD /report.pdf HTTP/1.1
Host: files.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

Response của `HEAD` **không có body**. Giá trị `Content-Length: 4096`, khi được gửi hợp lệ, có thể mô tả độ dài content của response `GET` tương ứng, **không phải** số byte client cần đọc sau dòng trống. Tương tự, `204 No Content` không có response body và không được gửi `Content-Length` trong HTTP/1.1.

### 8.5. Response tạm thời: `100 Continue` trước kết quả cuối

Với request có `Expect: 100-continue`, client có thể nhận:

```http
HTTP/1.1 100 Continue

```

Sau đó mới nhận response cuối cùng như `201 Created`. `100` là một **response thông tin**, không có body và không tự kết thúc toàn bộ giao dịch nghiệp vụ. Khi đọc raw trace, không gộp hai status line thành một message.

## 9. Không có `Content-Length` thì đọc body thế nào?

Đừng suy rằng mọi body được phân định bằng `Content-Length`. Bên nhận HTTP/1.1 phải áp dụng **thứ tự ưu tiên của RFC 9112**, xét cả method/status.

| Trường hợp | Cách xác định ranh giới body |
| --- | --- |
| Response của `HEAD`; status `1xx`, `204`, `304` | Không có response body |
| Response `2xx` cho `CONNECT` thành công | Sau header chuyển sang tunnel |
| Message dùng `Transfer-Encoding` với final coding là `chunked` | Đọc chunk cuối `0`, trailer section nếu có và dòng trống cuối |
| Message có `Content-Length: N` hợp lệ và được phép | Đọc đúng N byte |
| Request thiếu cả `Transfer-Encoding` và `Content-Length` | Body dài 0 byte |
| Response có thể mang body nhưng không được phân định bằng hai field trên | Có thể kéo dài đến khi kết nối đóng (*close-delimited*) |

### 9.1. Ví dụ chunked: các dòng kích thước không phải content

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Server-Timing

4
Wiki
5
pedia
0
Server-Timing: app;dur=5

```

Ở tầng byte, phần chunked body được diễn giải:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
Server-Timing: app;dur=5\r\n
\r\n
```

`4` và `5` là kích thước chunk **hệ thập lục phân**; `0` là last-chunk; `Server-Timing` là trailer field đến **sau content**. Sau giải chunked framing, ứng dụng chỉ nhận `Wikipedia` (**9 byte ASCII**). Trailer không phải một phần của chuỗi text này.

### 9.2. Response close-delimited

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

done
```

Nếu response có thể mang body và không có `Content-Length` hay `Transfer-Encoding`, server có thể đóng kết nối để đánh dấu kết thúc body. Cần nhớ **đóng kết nối sớm vì lỗi mạng** có thể khó phân biệt với đóng kết nối bình thường trong trường hợp close-delimited.

## 10. HTTP/2 và HTTP/3: cùng ngữ nghĩa nhưng không có raw text HTTP/1.1

Khi hệ thống chuyển phiên bản, ngữ nghĩa method, URI, status, fields và content vẫn được giữ theo HTTP semantics; **cách mã hóa trên đường truyền thay đổi**.

| Thành phần logic của ví dụ `POST /orders` | HTTP/1.1 | HTTP/2 và HTTP/3 |
| --- | --- | --- |
| Method | `POST` trong request line | Pseudo-header `:method: POST` |
| Scheme | Theo target URI/ngữ cảnh kết nối | Pseudo-header `:scheme` với request thông thường |
| Authority | `Host: api.example.test` | Thường ở `:authority: api.example.test` |
| Path và query | `/orders?source=mobile` trong request line | `:path: /orders?source=mobile` |
| Status | `HTTP/1.1 201 Created` | `:status: 201`, không có reason phrase `Created` |
| Header fields | Dòng `Name: value` kết thúc CRLF | Header block trong HEADERS frame, nén HPACK (h2) / QPACK (h3) |
| Content | HTTP/1.1 message body với framing phù hợp | DATA frame(s) trên stream |
| Kết thúc | Theo framing/method/status | Kết thúc stream hoặc chiều của stream |

Ví dụ **biểu diễn logic** của giao dịch tương ứng trên HTTP/2 hoặc HTTP/3:

```text
REQUEST HEADERS:
  :method: POST
  :scheme: https
  :authority: api.example.test
  :path: /orders?source=mobile
  accept: application/json
  content-type: application/json
  content-length: 20
REQUEST DATA:
  {"sku":"B7","qty":2}

RESPONSE HEADERS:
  :status: 201
  location: /orders/42
  content-type: application/json
  content-length: 19
RESPONSE DATA:
  {"id":42,"ok":true}
```

Khối trên là **sơ đồ dành cho người đọc**, không phải byte truyền nguyên dạng. HTTP/2 dùng frames và streams trên TCP; HTTP/3 dùng HTTP frames trên QUIC streams. Cả hai **không dùng `Transfer-Encoding: chunked`** kiểu HTTP/1.1. Nếu có trailer, chúng được gửi trong **trailing HEADERS** chứ không theo sau last-chunk text.

Khi xem DevTools/curl trên HTTPS, thông tin HTTP được trình bày sau khi công cụ xử lý TLS; việc thấy dòng text `content-type: application/json` không chứng minh rằng cùng chuỗi ký tự đó hiện diện nguyên trạng trong gói tin mã hóa.

## 11. Thực hành đọc raw trace với `curl`

Với một API kiểm thử do bạn quản lý, có thể gửi request tương tự ví dụ chính:

```bash
curl --http1.1 -v -i \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  --data-binary '{"sku":"B7","qty":2}' \
  http://localhost:8080/orders
```

**Lưu ý:** `localhost:8080` chỉ là một endpoint kiểm thử, sẽ không chạy nếu bạn chưa có server tương ứng. Trên PowerShell, hãy dùng `curl.exe` và xử lý dấu nháy chuỗi JSON theo cú pháp shell thực tế.

Khi đọc output:

1. Dùng `-v` để nhìn thông tin request/response; dấu `>` và `<` trong log verbose là **ký hiệu do công cụ hiển thị**.
2. Dùng `-i` để thấy response headers cùng body khi có.
3. Dùng `--http1.1` để yêu cầu dùng HTTP/1.1; xác nhận giao thức thực tế nếu kết nối qua proxy/redirect.
4. Kiểm tra request method do `curl` thực sự gửi; với `--data-binary` nó thường chọn `POST` nếu chưa có method khác.
5. Kiểm tra `Content-Length` và **byte body thực**, đừng suy từ số dòng in trên terminal.
6. Kiểm tra status, `Location`, `Content-Type` và response body; đừng mặc định server trả đúng JSON giống ví dụ.
7. Lược bỏ `Authorization`, `Cookie`, token và thông tin cá nhân trước khi chia sẻ trace.

### 11.1. Checklist phát hiện lỗi qua cặp message

| Triệu chứng | Nên đọc lại phần nào? | Ví dụ nguyên nhân |
| --- | --- | --- |
| Server trả `404` | Request target, `Host`, method | Sai path/query hoặc authority |
| Server trả `400` ngay đầu | Request line, cú pháp field, dòng trống, framing | Thiếu/không hợp lệ `Host`, header malformed |
| Server trả `415` | `Content-Type` của request và body | Media type request không được hỗ trợ |
| Server trả `406` | `Accept` và lựa chọn representation | Không chọn được response phù hợp, tùy chính sách server |
| Server trả `304` không có JSON | Status, `If-None-Match` và cache | Đây có thể là kết quả xác thực lại bình thường |
| Không thấy redirect | `3xx`, `Location`, chính sách client | Client không tự follow hoặc thiếu target hợp lệ |
| JSON parser báo EOF | Framing và số byte nhận | Body bị cắt hoặc body vốn dài 0 byte |
| Client chờ mãi sau header | `Content-Length`/chunked/trailer | Thiếu byte hoặc thiếu last-chunk |
| HTTP/2 không có request line | Pseudo-header, HEADERS/DATA | Công cụ trình bày khác wire format |

**Quy tắc chẩn đoán:** Nếu body thiếu byte so với framing, hãy kiểm tra tầng truyền tải trước khi đổ lỗi cho JSON. Nếu body đã đầy đủ nhưng sai media type/cú pháp, hãy kiểm tra tầng representation/ứng dụng. Nếu status không mong đợi, hãy đối chiếu method, URI, fields và server behavior.

## 12. Bài tập đọc thông điệp kèm đáp án

### Bài tập 1 — Tách request thành bốn vùng

```http
PUT /profile/7 HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Content-Length: 3

abc
```

**Câu hỏi:** Start-line, header fields, dòng trống và body lần lượt là gì?

**Đáp án:** Start-line là `PUT /profile/7 HTTP/1.1`. Header fields gồm `Host`, `Content-Type` và `Content-Length`. Dòng trống nằm sau `Content-Length: 3`. Body là ba byte `abc`; `PUT` vẫn là method dù body chỉ có ba byte.

### Bài tập 2 — Phân biệt request target và `Host`

```http
GET /books/7?lang=vi HTTP/1.1
Host: docs.example.test

```

**Câu hỏi:** Path, query, host và method nằm ở đâu?

**Đáp án:** Method là `GET`; path là `/books/7`; query là `lang=vi` — cả path/query trong **request line**. Host là `docs.example.test` trong **header field `Host`**. Không suy ra chắc chắn scheme chỉ từ hai dòng này.

### Bài tập 3 — Vì sao không được đợi body sau `HEAD`?

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

**Câu hỏi:** Nếu đây là response cho `HEAD`, có 4.096 byte body theo sau không?

**Đáp án:** **Không.** Response `HEAD` không có content. Giá trị `Content-Length` có thể nêu kích thước response `GET` tương ứng khi hợp lệ.

### Bài tập 4 — Response cache có phải JSON rỗng?

```http
HTTP/1.1 304 Not Modified
ETag: "v5"

```

**Câu hỏi:** Client có parse body thành `{}` không?

**Đáp án:** **Không.** `304` không có response content. `ETag` nằm trong header; cache có thể dùng representation đã lưu phù hợp.

### Bài tập 5 — Đếm ranh giới body

```text
POST /echo HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Length: 5\r\n
\r\n
HelloGET /health HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
```

**Câu hỏi:** Byte `G` sau `Hello` thuộc request nào?

**Đáp án:** Request đầu có body chính xác **5 byte** `Hello`. Byte `G` bắt đầu **request kế tiếp** trên cùng chiều kết nối. Không bắt buộc có `CRLF` chen giữa hai HTTP messages khi body trước đã kết thúc theo framing.

### Bài tập 6 — Dữ liệu ứng dụng và chunk framing

```text
HTTP/1.1 200 OK\r\n
Transfer-Encoding: chunked\r\n
Content-Type: text/plain\r\n
\r\n
3\r\n
abc\r\n
0\r\n
\r\n
```

**Câu hỏi:** Byte content ứng dụng là gì? Dấu `0` có nằm trong content không?

**Đáp án:** Content là **3 byte** `abc`. `3` là kích thước chunk, `0` là last-chunk, các CRLF thuộc framing; không đưa chúng vào nội dung text trả cho ứng dụng.

### Bài tập 7 — Cùng status, khác cách mã hóa

**Câu hỏi:** Ở HTTP/1.1, `HTTP/1.1 201 Created`; ở HTTP/2, `:status: 201`. Có khác ngữ nghĩa tạo tài nguyên không?

**Đáp án:** **Không.** Cùng status code `201` nên cùng ngữ nghĩa HTTP về việc tạo tài nguyên. HTTP/2/3 chỉ mã hóa thông tin điều khiển bằng pseudo-header thay vì status line text.

### Bài tập 8 — Content negotiation và kết quả

**Câu hỏi:** Client gửi `Accept: application/json`, server trả `Content-Type: text/html` cùng status `200`. Có thể kết luận request body không phải JSON không?

**Đáp án:** **Không.** `Accept` liên quan đến loại response client muốn; `Content-Type` ở response mô tả nội dung được trả. Cần xem ngữ cảnh lựa chọn biểu diễn và từng message; hai field không xác định request body bằng cách suy ngược.

## Ghi nhớ

- Bắt đầu từ **start-line**: request có **method + request target + version**; response có **version + status code + reason phrase**.
- Đọc **HTTP fields** theo từng dòng `Name: value`; `Host` xác định authority ở HTTP/1.1, `Accept` khác `Content-Type`, `Location` và `ETag` có ngữ nghĩa riêng.
- Một **dòng trống CRLF** kết thúc header section, **không tự kết thúc body**. Dùng method/status và framing như `Content-Length` hay chunked để xác định byte cuối.
- Luôn tính **byte UTF-8 thực tế**, không lấy số ký tự nhìn thấy trên màn hình để đo body.
- Hiểu **hai chiều giao tiếp cùng nhau**: input của request, kết quả/status của response, cache/redirect/content negotiation và điều kiện kết nối.
- HTTP/2–HTTP/3 có cùng ngữ nghĩa request–response nhưng dùng **pseudo-header, HEADERS/DATA frames và streams**, không có các dòng raw HTTP/1.1 trên đường truyền.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, target URI, status code, HTTP fields, content, redirect và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache validation, freshness và `Vary`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): start-line, CRLF, field lines, `Content-Length`, chunked và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA, pseudo-header, multiplexing và streams.
