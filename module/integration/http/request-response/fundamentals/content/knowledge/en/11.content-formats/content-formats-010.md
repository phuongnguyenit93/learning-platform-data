# Kiểm tra kiểu nội dung, lược đồ và giới hạn kích thước trước xử lý

Một endpoint HTTP có thể nhận được thông điệp có cú pháp vận chuyển hợp lệ nhưng **body lại không đúng định dạng**, **dữ liệu không đáp ứng hợp đồng** hoặc **quá lớn để xử lý an toàn**. Ví dụ client khai báo `application/json` nhưng gửi HTML, gửi JSON đúng cú pháp với `quantity=-100`, hoặc gửi body nén rất nhỏ nhưng sau giải nén chiếm hàng trăm megabyte. Nếu server chỉ phát hiện khi đã parse toàn bộ hoặc ghi dữ liệu vào cơ sở dữ liệu, hệ thống có thể tốn tài nguyên, phát sinh lỗi khó hiểu hoặc xử lý sai nghiệp vụ.

Bài này thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, ta sẽ thiết kế cách **kiểm tra sớm**, theo đúng tầng: media type và content coding → độ dài/giới hạn byte → cú pháp nội dung → lược đồ (schema) → ràng buộc nghiệp vụ và quyền truy cập. Phần thực hành có ví dụ JSON Schema, Java, JavaScript và `curl`, cùng cách chọn mã lỗi HTTP phù hợp.

## 1. Vì sao phải kiểm tra trước khi xử lý nghiệp vụ?

Giả sử API tạo đơn hàng yêu cầu:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

Bên nhận có thể gặp những tình huống khác nhau:

| Request nhận được | Vấn đề | Lớp phát hiện |
|---|---|---|
| `Content-Type: text/html` với HTML | Sai media type đối với endpoint chỉ nhận JSON | Kiểm tra header |
| `Content-Type: application/json` nhưng body `<p>Hi</p>` | Header và cú pháp thực tế không khớp | JSON parser |
| JSON `{"sku":"P-42","quantity":"2"}` | `quantity` là string, không phải integer | Schema/kiểu dữ liệu |
| JSON `{"sku":"P-42","quantity":-1}` | Số nguyên đúng kiểu nhưng không hợp lệ | Schema/validation |
| JSON có `quantity=2` nhưng SKU không tồn tại | Dữ liệu có thể hợp schema nhưng sai nghiệp vụ | Business validation |
| JSON dài hàng chục MB | Có thể vượt kích thước request cho phép | Giới hạn byte |
| JSON chỉ vài KB nhưng lồng cực sâu | Tiêu tốn parser/stack | Giới hạn parser |
| Body gzip nhỏ nhưng giải nén thành hàng GB | Khuếch đại tài nguyên | Giới hạn nội dung đã giải nén |

Không phải một bước kiểm tra duy nhất có thể giải quyết hết. **Phải kiểm soát tài nguyên trong lúc đọc và phân tích**, đồng thời từ chối dữ liệu sai kiểu, sai cấu trúc hoặc không được phép trước khi tạo tác dụng phụ.

### Mô hình pipeline

```mermaid
flowchart TD
    A["HTTP request đến"] --> B["Route, method, auth và header limits"]
    B --> C{"Content-Type và coding được hỗ trợ?"}
    C -->|Không| D["415 hoặc lỗi tương ứng"]
    C -->|Có| E["Chặn size đã khai báo; đếm byte khi stream"]
    E --> F{"Vượt giới hạn?"}
    F -->|Có| G["413 Content Too Large"]
    F -->|Không| H["Giải content coding có giới hạn"]
    H --> I["Parser đúng media type và giới hạn độ sâu"]
    I --> J{"Cú pháp hợp lệ?"}
    J -->|Không| K["400 Bad Request (theo hợp đồng)"]
    J -->|Có| L["Schema + kiểu + độ dài + ràng buộc"]
    L --> M{"Dữ liệu đáp ứng schema?"}
    M -->|Không| N["400 hoặc 422 theo hợp đồng"]
    M -->|Có| O["Authorization theo dữ liệu + nghiệp vụ"]
    O --> P["Thực hiện và trả response"]
```

Sơ đồ thể hiện **thứ tự logic**. Thực tế server/framework có thể kiểm tra một số điều kiện cùng lúc hoặc sớm hơn. Chẳng hạn xác thực trước khi nhận body lớn giúp tránh lãng phí, nhưng có hệ thống cần đọc một phần body để xác thực chữ ký. Quan trọng là phải có **giới hạn ở mỗi tầng** và chính sách rõ ràng cho trường hợp từ chối.

## 2. Đọc `Content-Type` đúng trước khi chọn parser

`Content-Type` là header mô tả **media type của representation**. Ví dụ:

```http
Content-Type: application/json
```

Endpoint chỉ nhận JSON có thể kiểm tra type/subtype trước khi đưa byte vào JSON parser. Nếu một client gửi:

```http
Content-Type: application/xml
```

trong khi endpoint không hỗ trợ XML, lựa chọn thông thường là trả **`415 Unsupported Media Type`**, thay vì thử parse XML bằng JSON parser hoặc tự đoán định dạng.

### `Content-Type` của request khác `Accept`

| Header | Ai gửi? | Câu hỏi được trả lời |
|---|---|---|
| `Content-Type` request | Client | “Body tôi gửi là định dạng nào?” |
| `Accept` request | Client | “Tôi mong response thuộc định dạng nào?” |
| `Content-Type` response | Server | “Body tôi trả về thực tế là định dạng nào?” |

Client có thể gửi JSON và muốn nhận HTML, hoặc gửi multipart và muốn nhận JSON. Vì vậy **đừng dùng `Accept` để quyết định cách parse request body**.

Nếu server không tạo được response phù hợp với `Accept` và quyết định từ chối theo content negotiation, mã thường gặp là **`406 Not Acceptable`**. Đây là vấn đề **định dạng response**, khác `415` của request.

### Media type và tham số

```http
Content-Type: text/plain; charset=utf-8
```

Media type là `text/plain`; `charset=utf-8` là tham số. Tên type/subtype và tên tham số không phân biệt chữ hoa/thường. Parser cần tôn trọng cấu trúc tham số và quoted-string thay vì tìm dấu `;` hoặc `=` bằng một phép tách chuỗi tùy tiện trong mọi trường hợp.

Đối với JSON:

```http
Content-Type: application/json
```

Định dạng JSON trao đổi giữa các hệ thống theo RFC 8259 dùng UTF-8; đăng ký media type `application/json` **không định nghĩa tham số `charset`**. Không cần đòi hỏi `charset=utf-8` như điều kiện bắt buộc của request JSON. Nếu môi trường có client cũ gửi thêm tham số, hãy có chính sách tương thích được công bố thay vì lặng lẽ suy luận.

Các media type có hậu tố `+json` như `application/problem+json` hoặc `application/vnd.example.order+json` sử dụng cú pháp JSON, nhưng **không nhất thiết có cùng schema và nghiệp vụ**. Chỉ chấp nhận những media type mà endpoint công bố; không tự chấp nhận mọi `*+json` chỉ vì parser JSON đọc được.

### Khi thiếu hoặc mâu thuẫn `Content-Type`

Nếu endpoint bắt buộc JSON và request mang body nhưng thiếu `Content-Type`, server không có cam kết định dạng từ client. Có thể **từ chối theo hợp đồng** thay vì đoán từ ký tự `{`; mã lỗi cụ thể phụ thuộc điều kiện và cách server triển khai.

Nếu header chứa giá trị sai cú pháp, lặp mâu thuẫn hoặc media type không được phép, cần xử lý rõ ràng, tránh để các lớp proxy, web server và ứng dụng **hiểu khác nhau** về dữ liệu. Quy tắc parsing HTTP chuẩn thuộc tầng giao thức; đừng tự “sửa” header mơ hồ bằng suy đoán.

## 3. Kiểm tra media type không đồng nghĩa với tin body

Giả sử request khai báo:

```http
Content-Type: application/json

<html>Not JSON</html>
```

Header là **lời khai báo** của bên gửi, không phải bằng chứng body hợp lệ. Server vẫn phải parse JSON và kiểm tra schema trước khi xử lý.

Tương tự một upload:

```http
Content-Type: image/png

[byte không phải ảnh PNG]
```

Server không thể kết luận đây là PNG an toàn chỉ dựa vào `Content-Type` hoặc tên file `avatar.png`. Phải kiểm tra định dạng thực bằng thư viện phù hợp khi nghiệp vụ yêu cầu, cùng giới hạn kích thước và loại file cho phép.

**Phân biệt ba câu hỏi:**

1. Header có khai báo **media type được hỗ trợ** không?
2. Byte thực tế có **đúng cú pháp/định dạng** của media type đó không?
3. Nội dung đã parse có **đúng schema, quy tắc nghiệp vụ và quyền** không?

Ba câu trả lời có thể khác nhau. Việc một file có chữ ký mở đầu (“magic bytes”) đúng cũng **chưa chứng minh toàn bộ file hợp lệ hoặc an toàn**; cần xác minh độ dài và cấu trúc theo định dạng thật.

## 4. Trước khi đọc body: `Content-Length` chỉ là một tín hiệu

HTTP request có thể kèm:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 1048577
```

Nếu API cho phép tối đa **1 MiB = 1.048.576 byte** JSON, một request khai báo `1.048.577` byte có thể bị từ chối **trước khi nạp toàn bộ body** với `413 Content Too Large`.

Tuy nhiên:

- `Content-Length`, khi hợp lệ và áp dụng, nêu **số byte của nội dung** theo ngữ nghĩa HTTP; không phải số ký tự Unicode và không phải số trường JSON.
- Header có thể **vắng mặt**. HTTP/1.1 có cơ chế framing khác; HTTP/2 và HTTP/3 vận chuyển body qua frame.
- Client có thể gửi dữ liệu theo streaming; server phải **đếm byte thực tế khi đọc**, không chỉ dựa trên giá trị đã khai báo.
- Một `Content-Length` mâu thuẫn với framing hoặc header HTTP khác là **vấn đề giao thức và an toàn**; giao cho HTTP server/proxy chuẩn xử lý, không tự đoán số byte trong business code.
- `Content-Length: 0` không tự có nghĩa JSON `null`. Nó cho biết body 0 byte, tức **không có JSON document** để parse.

Một số server sẽ kết thúc hoặc đóng kết nối khi từ chối body quá lớn. Client cần xử lý tình huống request chưa gửi hết body mà đã nhận lỗi hoặc bị ngắt kết nối.

### `Content-Length` không thay thế giới hạn stream

Đừng chỉ viết:

```java
// CHƯA ĐỦ: Content-Length có thể vắng mặt hoặc request còn data.
if (contentLength <= maxBytes) {
    processEverything();
}
```

Thay vào đó, **giới hạn số byte trong quá trình nhận**, kể cả khi không có `Content-Length` hoặc khi dùng framing không dựa vào độ dài đã khai báo. Đặt giới hạn ở tầng proxy/server và tại nơi ứng dụng tiêu thụ body để tránh một cấu hình bị bỏ sót.

## 5. Định nghĩa “kích thước tối đa” theo nhiều chiều

Một con số như “max request = 10 MB” thường **chưa đủ**. Có thể cần ít nhất các hạn mức:

| Loại giới hạn | Ví dụ chính sách cho endpoint minh họa | Mục đích |
|---|---|---|
| Tổng byte body HTTP | 1 MiB cho request JSON | Chặn request quá lớn |
| Byte sau giải nén | 2 MiB | Chặn nội dung nén khuếch đại |
| Số JSON property | Không vượt một ngưỡng công bố | Tránh object khổng lồ |
| Độ sâu JSON/XML | Tối đa 64 cấp lồng nhau | Giảm rủi ro parser/stack |
| Độ dài string | SKU tối đa 64 ký tự theo schema | Bảo vệ hợp đồng dữ liệu |
| Số phần tử array | Tối đa 100 dòng đơn hàng | Kiểm soát nghiệp vụ/CPU |
| Số part multipart | Tối đa 10 part | Tránh quá tải parser multipart |
| Kích thước mỗi file | Ví dụ tối đa 5 MiB | Quản lý lưu trữ và xử lý file |
| Số và độ dài header | Theo cấu hình server/proxy | Giảm rủi ro header flooding |
| Thời gian nhận body | Timeout theo loại endpoint | Chặn kết nối rất chậm |
| Tổng tài nguyên đồng thời | Giới hạn session/connection/upload | Bảo vệ hệ thống khi có nhiều request |

Các ngưỡng là **ví dụ**, không phải giới hạn do HTTP bắt buộc. Endpoint nhận avatar và endpoint nhập dữ liệu lớn có thể cần ngân sách hoàn toàn khác nhau.

### Byte, ký tự Unicode và phần tử dữ liệu là ba đơn vị khác nhau

Ví dụ `"Cà phê"` có sáu Unicode code point, nhưng các ký tự dấu trong UTF-8 có thể dùng nhiều byte. JSON body còn chứa dấu nháy, tên property, ký tự escape và dấu phân cách.

- Giới hạn **byte** dùng để bảo vệ truyền tải và bộ nhớ.
- Giới hạn **độ dài string** dùng cho hợp đồng, validation và lưu trữ.
- Giới hạn **số phần tử/cấu trúc** dùng để bảo vệ CPU, stack và nghiệp vụ.

**Không thay giới hạn byte bằng `String.length()` của Java.** `String.length()` đếm UTF-16 code unit, không phải byte UTF-8 và cũng không luôn là số Unicode code point.

## 6. Body nén: giới hạn trước và sau `Content-Encoding`

Một request có thể khai báo:

```http
POST /api/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip

[byte gzip của JSON]
```

Nếu endpoint hỗ trợ gzip request body, luồng xử lý là:

```text
Byte body đã được truyền và có thể content-encoded
    ↓ HTTP framing và giới hạn byte đầu vào
Byte gzip
    ↓ Giải Content-Encoding: gzip (có giới hạn)
Byte JSON UTF-8 chưa nén
    ↓ JSON parser (giới hạn độ sâu/size)
Giá trị JSON
    ↓ Schema và business validation
Dữ liệu được phép xử lý
```

**`Content-Encoding: gzip` không phải `Content-Type: application/gzip`.** Cái đầu nói representation đã được content-code; cái sau có thể nói body là một **tệp gzip** mà ứng dụng muốn lưu như định dạng dữ liệu.

### Decompression bomb

Một payload nhỏ sau nén có thể giải ra dữ liệu rất lớn. Vì thế:

1. Giới hạn **byte request đã mã hóa/nén**.
2. Giới hạn **byte giải nén đã tạo ra**.
3. Giới hạn thời gian, CPU và tỷ lệ khuếch đại nếu cần.
4. Ngừng giải nén ngay khi vượt giới hạn; không giải nén toàn bộ rồi mới kiểm tra.
5. Nếu endpoint không hỗ trợ một content coding được gửi, xử lý lỗi không hỗ trợ ở tầng thích hợp; `415 Unsupported Media Type` cũng có thể áp dụng cho content coding của request không được hỗ trợ.

Không nên bật giải nén tự động ở một tầng rồi **quên** cấu hình giới hạn trong tầng đó. Một backend kiểm tra byte chỉ sau khi proxy đã giải nén có thể vẫn gây áp lực tài nguyên cho proxy.

## 7. Chọn parser dựa trên media type thực tế

Giả sử endpoint chỉ chấp nhận JSON:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"sku":"P-42","quantity":2}
```

Sau bước media type và size, parser JSON phải kiểm tra **cú pháp**. Một số dữ liệu không phải JSON hợp lệ:

```javascript
// Ví dụ KHÔNG phải JSON chuẩn:
{sku: "P-42", quantity: 2} // Tên property không có nháy kép
{"quantity": 2,}           // Dấu phẩy cuối
{'quantity': 2}            // Nháy đơn
{"quantity": 2 /* note */} // Chú thích
```

Không được gọi trực tiếp parser JSON lên body `text/html` chỉ vì request URI là `/api/orders`; với HTML hoặc XML phải dùng parser khác nếu endpoint hỗ trợ. Ngược lại, không dùng parser form cho body JSON chỉ vì nó chứa các ký tự `=` hoặc `&`.

### JSON đúng cú pháp chưa chắc đúng schema

```json
{"sku":"P-42","quantity":"2"}
```

Parser JSON đọc được. Nhưng `quantity` là **string**, còn hợp đồng có thể yêu cầu **integer**.

```json
{"sku":"P-42","quantity":-3}
```

Cũng đúng cú pháp. Tuy nhiên giá trị có thể vi phạm quy tắc số lượng dương.

Đây là ranh giới giữa **parse thành công** và **validation thành công**. Nếu mapper tự chuyển `"2"` thành số 2, hệ thống có thể đang dùng một chính sách ép kiểu mà contract chưa cho phép.

### Một JSON document, không phải nhiều document nối nhau

Nếu hợp đồng mong một body JSON đơn lẻ, cần từ chối nội dung kiểu:

```text
{"sku":"P-42","quantity":2}
{"sku":"P-43","quantity":3}
```

Đây là hai JSON object ghép liên tiếp, **không phải một JSON document hợp lệ** theo kiểu request thông thường. Một parser stream có thể đọc object đầu và để sót object sau; hãy kiểm tra **trailing tokens** hoặc dùng cơ chế parse một document với kiểm tra hết dữ liệu.

Nếu API thật sự dùng NDJSON hoặc JSON stream, phải khai báo media type/hợp đồng riêng và giới hạn **từng record lẫn tổng dữ liệu**.

## 8. Lược đồ (schema) xác định hình dạng dữ liệu

Schema là mô tả có thể kiểm tra về **cấu trúc, kiểu và ràng buộc** của representation. Với JSON, một lựa chọn thông dụng là JSON Schema.

Hợp đồng request tạo đơn mẫu:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sku", "quantity"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "note": {
      "type": "string",
      "maxLength": 500
    }
  },
  "additionalProperties": false
}
```

Theo schema minh họa này:

- `sku` và `quantity` là hai property bắt buộc.
- `sku` phải là string không rỗng, tối đa 64 ký tự theo cách đếm của JSON Schema.
- `quantity` phải là integer nằm trong đoạn từ 1 đến 100.
- `note` là field tùy chọn; **nếu có** phải là string tối đa 500 ký tự. `null` không hợp lệ trừ khi schema nêu tường minh.
- `additionalProperties: false` từ chối những property không được khai báo.

Hai request:

```json
{"sku":"P-42","quantity":2}
```

và:

```json
{"sku":"P-42","quantity":2,"note":""}
```

đều phù hợp schema trên, vì `note` tùy chọn và string rỗng vẫn có `maxLength <= 500`. Nếu nghiệp vụ không chấp nhận ghi chú rỗng, cần thêm `minLength: 1` hoặc quy tắc validation khác.

### Schema không thay thế giới hạn byte

`maxLength` ở JSON Schema đếm độ dài chuỗi theo định nghĩa schema (đơn vị Unicode), **không phải tổng byte body HTTP**. JSON đã escape ký tự còn có thể có kích thước truyền tải khác với chuỗi đã parse.

`maxItems` hoặc `maxProperties` có thể giúp giới hạn cấu trúc, nhưng không thay thế **streaming byte limit**, timeout và parser constraints. Đặt cả hai loại kiểm soát.

### Chính sách field lạ và tương thích API

`additionalProperties: false` giúp hợp đồng strict nhưng có thể ảnh hưởng khả năng mở rộng: khi client mới gửi thêm field, server cũ sẽ từ chối. Khi thiết kế versioning, cần quyết định:

- Từ chối field lạ để phát hiện lỗi đánh máy và input bất ngờ?
- Hay bỏ qua field lạ để tăng tương thích tiến/lùi?

Không có một lựa chọn bắt buộc cho mọi API. **Dù chấp nhận field lạ, không tự ánh xạ chúng thành quyền hoặc thuộc tính nhạy cảm**. Dùng DTO/allowlist field và kiểm soát mass assignment.

## 9. Từ schema tới validation nghiệp vụ và quyền

Schema ở mức cấu trúc có thể cho biết `quantity` là integer dương. Nhưng nó không tự biết SKU có trong kho hay người gọi có quyền đặt sản phẩm.

Ví dụ request:

```json
{"sku":"P-42","quantity":2}
```

Những kiểm tra sau là khác tầng:

| Loại kiểm tra | Ví dụ | Kết quả khi sai |
|---|---|---|
| JSON syntax | Thiếu dấu `}` | Parser error |
| Schema/type | `"quantity":"2"` | Sai kiểu |
| Ràng buộc field | `"quantity":-2` | Ngoài miền giá trị |
| Tham chiếu dữ liệu | SKU `P-42` không có trong catalog | Sai trạng thái dữ liệu/điều kiện ứng dụng |
| Authorization | Người gọi không có quyền đặt cho tài khoản khác | Lỗi quyền |
| Cạnh tranh dữ liệu | Hàng đã hết do request khác mua trước | Xung đột hoặc quy tắc nghiệp vụ |
| Chống lặp | Client retry POST tạo đơn hai lần | Cần chính sách idempotency nếu yêu cầu |

Đừng xác thực **chỉ trên client**; JavaScript chạy trong trình duyệt có thể bị bỏ qua hoặc chỉnh sửa. Server phải kiểm tra lại những ràng buộc ảnh hưởng dữ liệu, quyền và tài nguyên.

Đồng thời, không coi việc deserialize DTO là authorization. JSON hợp lệ có `{"isAdmin":true}` vẫn phải bị chặn nếu field đó không thuộc request contract hoặc người gọi không có quyền thay đổi.

## 10. Null, missing, chuỗi rỗng và kiểu số trong schema

Bốn payload khác nhau:

```json
{}
```

```json
{"sku":null,"quantity":2}
```

```json
{"sku":"","quantity":2}
```

```json
{"sku":"P-42","quantity":0}
```

Với schema ở phần 8:

- `{}` sai vì thiếu hai field bắt buộc.
- `sku:null` sai vì `sku` phải là string.
- `sku:""` sai vì `minLength: 1`.
- `quantity:0` sai vì `minimum: 1`.

**Property vắng mặt khác property chứa `null`**; `required` trong JSON Schema kiểm tra sự hiện diện, còn `type` và những ràng buộc khác kiểm tra giá trị. Nếu field có thể null, schema phải diễn đạt rõ, ví dụ `"type": ["string", "null"]` cho field phù hợp.

### Số chính xác và datetime

Đối với tiền, JSON Schema `"type":"number"` không đảm bảo mọi client dùng decimal chính xác; nên quy định đơn vị tiền, scale, giới hạn và kiểu biểu diễn (`integer minor units` hoặc `decimal string` nếu hợp đồng chọn).

Với timestamp `"2026-11-29T09:00:00Z"`, có thể dùng `"format":"date-time"` và một JSON Schema validator được cấu hình hỗ trợ **format assertion** phù hợp. Nhưng trong các vocabulary/schema version, `format` có thể chỉ là **annotation** nếu không bật assertion. Vẫn cần kiểm tra offset, timezone, miền thời gian và quy tắc nghiệp vụ ở tầng ứng dụng.

### Trường chứa cấu trúc quá sâu

Một JSON document có thể đúng schema từng field nhưng gây quá tải trước cả khi schema validator hoàn tất. Chặn độ sâu parser, số phần tử, độ dài string và tổng body byte **trong khi parse**, không đợi sau khi tạo toàn bộ object.

## 11. Với XML, form và multipart: giới hạn phải theo định dạng

Kiểm tra kiểu nội dung không có nghĩa tất cả body đều được đưa vào JSON parser. Mỗi media type cần bộ kiểm soát phù hợp.

### XML

```http
Content-Type: application/xml

<order><sku>P-42</sku><quantity>2</quantity></order>
```

XML parser phải kiểm tra **well-formedness**; schema XML như XSD có thể kiểm tra cấu trúc và kiểu. Với dữ liệu XML từ bên ngoài, cấu hình parser hạn chế/không cho phép external entities, DTD và tải tài nguyên không cần thiết để giảm rủi ro **XXE** và mở rộng entity gây tiêu tốn tài nguyên.

Những giá trị `<quantity>2</quantity>` ở mức cú pháp XML là text; việc chuyển thành số nguyên phải theo schema/logic ứng dụng. Giới hạn kích thước, độ sâu và số node vẫn quan trọng.

### Form URL-encoded

```http
Content-Type: application/x-www-form-urlencoded

sku=P-42&quantity=2
```

Parser form phải percent-decode và giải mã charset phù hợp, **giới hạn số cặp và độ dài tên/giá trị**. Sau parse, `quantity` ban đầu là chuỗi `"2"`; ứng dụng phải chuyển sang integer theo hợp đồng rồi validate.

Tên trùng lặp `role=user&role=admin` có thể gây sai lệch nếu proxy, framework và business code chọn giá trị khác nhau. Hãy quy định khi nào nhiều giá trị hợp lệ; từ chối tên lặp bất thường với trường chỉ được gửi một lần.

### Multipart upload

```http
Content-Type: multipart/form-data; boundary=DemoB7

--DemoB7
Content-Disposition: form-data; name="description"

Ảnh sản phẩm
--DemoB7
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

[byte PNG gốc]
--DemoB7--
```

Đây là **minh họa cấu trúc**; multipart thực dùng CRLF và byte file thật thay cho placeholder.

Các giới hạn cần áp dụng gồm:

1. Tổng byte request multipart, bao gồm delimiter và header part.
2. **Số part** tối đa.
3. Kích thước và thời gian xử lý **mỗi part/file**.
4. Độ dài tên part, `filename` và header trong part.
5. Giới hạn bộ nhớ/file tạm và dung lượng lưu trên đĩa.
6. Kiểm tra loại file/định dạng thực nếu nghiệp vụ yêu cầu.
7. Bảo vệ tên file/path traversal; tạo tên lưu do server quản lý.

`multipart/form-data` cần tham số `boundary`; nếu thiếu hoặc không khớp body, parser sẽ thất bại. **Không tự chuyển toàn bộ multipart body sang UTF-8 String** để tách các file nhị phân.

## 12. Chống tải lên file giả mạo và dữ liệu không an toàn

Ví dụ client gửi:

```http
Content-Disposition: form-data; name="file"; filename="photo.png"
Content-Type: image/png

[byte của executable hoặc định dạng khác]
```

Cả `filename` và part `Content-Type` đều do bên gửi khai báo. Để bảo vệ upload:

- Dùng **allowlist định dạng** phù hợp nghiệp vụ, không chỉ kiểm tra phần mở rộng tệp.
- Kiểm tra **byte signature** và xác nhận cấu trúc bằng thư viện decode an toàn khi cần. Magic bytes chỉ là một chỉ dấu; không chứng minh file vô hại.
- Giới hạn số byte, thời gian xử lý, pixel/dimension với ảnh, số trang với PDF hoặc tài nguyên tiêu tốn nhiều CPU/RAM theo loại file.
- Không cho `filename` quyết định đường dẫn tuyệt đối hoặc thư mục cha; chuẩn hóa và tạo tên lưu riêng.
- Không tự động thực thi file, macro hoặc script; xử lý tệp không tin cậy trong môi trường hạn chế theo chính sách.
- Với dữ liệu từ người dùng phục vụ lại qua trình duyệt, cấu hình media type, `Content-Disposition`, `X-Content-Type-Options: nosniff` và các kiểm soát trình duyệt phù hợp.
- Giới hạn tài nguyên **sau giải nén/giải mã file**: một file ảnh/ZIP nhỏ có thể đòi hỏi bộ nhớ hoặc không gian đĩa rất lớn khi xử lý.

Cần phân biệt **định dạng hợp lệ** với **an toàn để sử dụng**. Một file PNG hợp lệ vẫn có thể quá lớn để decode hoặc chứa metadata không phù hợp chính sách; một file PDF hợp lệ có thể mang nội dung không mong muốn.

## 13. Kiến trúc kiểm tra theo tầng: proxy, HTTP server, parser, ứng dụng

Một thiết kế thực tế có nhiều lớp:

```text
Client
   │
   ▼
Reverse proxy / API gateway
   ├─ Giới hạn header/request size, timeout, rate
   └─ Chính sách route/auth cơ bản
   │
   ▼
HTTP server / framework
   ├─ Parse request line/header/framing chuẩn
   ├─ Nhận body stream, chặn upload quá lớn
   ├─ Xử lý content coding nếu hỗ trợ
   └─ Chọn parser từ Content-Type
   │
   ▼
Parser + schema validator
   ├─ Kiểm tra cú pháp/media subtype
   ├─ Giới hạn độ sâu, số phần tử, kích thước
   └─ Kiểm tra field/type/required/range
   │
   ▼
Ứng dụng
   ├─ Authorization theo tài nguyên
   ├─ Kiểm tra nghiệp vụ, tham chiếu, xung đột
   └─ Ghi dữ liệu / thực hiện tác vụ
   │
   ▼
HTTP response status + Content-Type + body theo hợp đồng
```

Không nên dựa **duy nhất** vào một limit ở API gateway rồi để backend nhận body vô hạn: đường gọi nội bộ, cấu hình proxy bị đổi hoặc hành vi giải nén có thể khiến hạn mức mất hiệu lực.

Ngược lại, chỉ kiểm tra trong controller sau khi framework đã bind toàn bộ body vào object cũng có thể là **quá muộn** đối với request lớn. Cần đặt hạn mức ở tầng thực sự tiêu thụ byte/allocate bộ nhớ.

### Khi nào dừng nhận dữ liệu?

Nếu đã biết media type không được hỗ trợ hoặc `Content-Length` vượt giới hạn, server có thể từ chối sớm. Tuy nhiên, client có thể đã bắt đầu gửi body và trạng thái kết nối có thể phức tạp. Hãy để HTTP server/framework quản lý việc **đọc bỏ, đóng stream/kết nối hoặc hủy request** an toàn; đừng tự viết framing HTTP.

`Expect: 100-continue` trong HTTP/1.1 có thể giúp client hỏi server trước khi gửi body lớn:

```http
POST /api/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Expect: 100-continue
Content-Length: 10485760
```

Server có thể đánh giá điều kiện và trả response cuối cùng `413` hoặc `415` thay vì `100 Continue`. Nhưng cơ chế này **không bảo đảm** client chưa gửi byte body; triển khai và thời điểm gửi có thể khác nhau. `100 Continue` cũng chỉ là phản hồi **tạm thời**, không phải xác nhận import thành công.

## 14. Chọn status code đúng loại lỗi

| Status | Ý nghĩa và hoàn cảnh thường gặp |
|---|---|
| `400 Bad Request` | Request sai cú pháp hoặc không đọc được theo cách server yêu cầu, ví dụ JSON malformed |
| `401 Unauthorized` | Request thiếu thông tin xác thực hợp lệ; tên mã là Unauthorized nhưng thực tế liên quan authentication |
| `403 Forbidden` | Server hiểu request nhưng từ chối vì quyền/chính sách |
| `406 Not Acceptable` | Không cung cấp được representation response thỏa các media range trong `Accept` và server chọn từ chối |
| `409 Conflict` | Xung đột với trạng thái hiện tại của tài nguyên |
| `411 Length Required` | Server yêu cầu Content-Length hợp lệ theo điều kiện của endpoint |
| `413 Content Too Large` | Nội dung request vượt giới hạn server chấp nhận |
| `414 URI Too Long` | URI/request target quá dài |
| `415 Unsupported Media Type` | Media type hoặc content coding của request không được hỗ trợ |
| `422 Unprocessable Content` | Media type/cú pháp hiểu được nhưng không thể xử lý chỉ dẫn chứa trong content |
| `429 Too Many Requests` | Giới hạn số lượng/tốc độ request |
| `431 Request Header Fields Too Large` | Header field quá lớn |
| `500 Internal Server Error` | Lỗi server ngoài dự kiến; không nên là mặc định cho lỗi input dự kiến |

**Không có một bảng ánh xạ bắt buộc giữa mọi lỗi schema và `400`/`422` cho mọi API.** Ví dụ một API dùng `400` cho trường bắt buộc bị thiếu; API khác phân biệt cú pháp sai bằng `400` và ràng buộc dữ liệu sai bằng `422`. Quan trọng là công bố quy tắc và giữ nhất quán.

Tên `413 Content Too Large` là cách gọi trong HTTP Semantics hiện đại; nhiều tài liệu cũ ghi `413 Payload Too Large`. Cùng số mã `413`.

### Ví dụ response khi gửi sai media type

Request:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

sku=P-42&quantity=2
```

Response có thể là:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "This endpoint accepts application/json."
}
```

Đây là body lỗi theo Problem Details (RFC 9457), không phải đơn hàng được tạo. **Response error có thể có media type khác request.** Client phải đọc status và `Content-Type` response thực tế trước khi gọi parser.

### Ví dụ response khi quá giới hạn

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Content Too Large",
  "status": 413,
  "detail": "Maximum request body size is 1048576 bytes."
}
```

Mức giới hạn trong ví dụ là chính sách riêng của endpoint. Nếu giới hạn tạm thời và có ngữ nghĩa phù hợp, server có thể dùng `Retry-After` theo HTTP semantics; không phải mọi `413` đều có thể giải quyết chỉ bằng việc gửi lại cùng body.

## 15. Java: đọc `InputStream` với giới hạn byte

Để minh họa lớp bảo vệ size, ví dụ Java dưới đây đọc **tối đa 1 MiB** từ một `InputStream`. Nó có thể được dùng cho body JSON nhỏ sau khi HTTP server đã xử lý framing và — nếu có — content coding theo chính sách.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedBodyReader {
    private static final long MAX_BYTES = 1024L * 1024L;

    public static byte[] readJsonBody(InputStream input) throws IOException {
        try (ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            long total = 0L;
            int count;

            while ((count = input.read(buffer)) != -1) {
                if (count > MAX_BYTES - total) {
                    throw new BodyTooLargeException(
                        "JSON body exceeds " + MAX_BYTES + " bytes"
                    );
                }
                output.write(buffer, 0, count);
                total += count;
            }
            return output.toByteArray();
        }
    }

    public static class BodyTooLargeException extends IOException {
        public BodyTooLargeException(String message) {
            super(message);
        }
    }
}
```

Đoạn code có các tính chất:

- **Đếm byte khi đọc** thay vì chỉ tin `Content-Length`.
- Dừng khi quá giới hạn, không tự nạp toàn bộ request vô hạn vào RAM.
- Chỉ phù hợp với **JSON nhỏ**; ở những endpoint rất lớn, nên dùng parser streaming có giới hạn thay vì `ByteArrayOutputStream`.
- Chưa tự động gửi HTTP status; tầng HTTP/controller phải bắt `BodyTooLargeException` và xử lý theo hợp đồng, thường là `413`.
- Không quản lý việc hủy kết nối/đọc bỏ body còn lại; trách nhiệm này thuộc HTTP server/framework.
- Nếu `InputStream` đã được framework **giải nén**, giới hạn này áp dụng cho **byte sau giải nén**; vẫn cần giới hạn byte truyền tải ở tầng trước.

**Cẩn trọng về thứ tự:** không gọi `readAllBytes()` trên request body lớn rồi kiểm tra `length`. Khi đó dữ liệu đã có thể chiếm hết bộ nhớ trước khi bị từ chối.

## 16. Java và Jackson: kiểm tra JSON syntax, kiểu và schema

Java JDK không tự cung cấp JSON Schema validator. Ví dụ sau dùng **Jackson Databind** (thư viện ngoài JDK) để minh họa parse JSON và kiểm tra một vài ràng buộc cơ bản. Đây **không phải** một trình thực thi toàn bộ JSON Schema ở mục 8.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;

public class OrderBodyValidator {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static JsonNode validate(byte[] body) throws IOException {
        try (JsonParser parser = MAPPER.createParser(body)) {
            JsonNode root = MAPPER.readTree(parser);

            if (root == null || parser.nextToken() != null) {
                throw new IllegalArgumentException(
                    "Expected exactly one JSON value"
                );
            }
            if (!root.isObject()) {
                throw new IllegalArgumentException(
                    "Request root must be an object"
                );
            }

            JsonNode sku = root.get("sku");
            JsonNode quantity = root.get("quantity");

            if (sku == null || !sku.isTextual()
                    || sku.textValue().isBlank()
                    || sku.textValue().length() > 64) {
                throw new IllegalArgumentException(
                    "sku must be a nonblank string within 64 UTF-16 units"
                );
            }

            if (quantity == null
                    || !quantity.isIntegralNumber()
                    || !quantity.canConvertToInt()
                    || quantity.intValue() < 1
                    || quantity.intValue() > 100) {
                throw new IllegalArgumentException(
                    "quantity must be an integer between 1 and 100"
                );
            }

            return root;
        }
    }
}
```

Những điểm cần đọc kỹ:

- Parser kiểm tra cú pháp JSON và code kiểm tra **một giá trị top-level duy nhất**, không bỏ qua dữ liệu thừa sau document.
- `quantity.isIntegralNumber()` kiểm tra kiểu số nguyên trước khi chuyển sang Java `int`; tránh ép ngầm string `"2"` hoặc số quá lớn.
- `sku.textValue().length()` trong Java đo UTF-16 code unit; ví dụ code ghi rõ điều đó. Nếu muốn tuân thủ **JSON Schema `maxLength`** theo số Unicode code point, phải dùng validator JSON Schema chuẩn hoặc cách đếm phù hợp.
- Code chưa kiểm tra `additionalProperties: false`, chưa xử lý `note`, chưa áp dụng parser depth constraints, chưa xác thực quyền hoặc SKU trong cơ sở dữ liệu. Đây là **minh họa kiểm tra một phần**.
- Với môi trường production, cấu hình parser/mapper và validator chuẩn phù hợp; áp dụng giới hạn **byte, độ sâu và tài nguyên** trước khi tạo toàn bộ `JsonNode`.

Ví dụ tích hợp tầng HTTP (mã giả):

```text
on POST /api/orders:
  xác thực và kiểm tra Content-Type request
  từ chối Content-Length vượt mức nếu khai báo đáng tin theo HTTP layer
  boundedRead(bodyStream) hoặc streaming parser có giới hạn
  parse đúng một JSON document
  validate schema + giới hạn field
  kiểm tra quyền, SKU, tồn kho
  chỉ sau đó mới thực hiện giao dịch tạo đơn
  trả status + Content-Type + JSON response đúng hợp đồng
```

### Các trường hợp body phải xử lý riêng

- JSON body **0 byte** không phải JSON `null`; nếu endpoint cần một object, từ chối rõ ràng.
- JSON `null` là một JSON value hợp lệ nhưng không đạt schema có `type: object`.
- JSON `{}` hợp cú pháp nhưng thiếu `sku` và `quantity`.
- JSON string `"{...}"` khác JSON object `{...}`.

## 17. Kiểm tra tại client: hỗ trợ sớm nhưng không thay server

Client JavaScript có thể validate trước khi gửi để báo lỗi giao diện nhanh:

```javascript
function validateOrder(order) {
  if (typeof order.sku !== "string"
      || order.sku.trim().length === 0
      || order.sku.length > 64) {
    throw new Error("SKU không hợp lệ");
  }
  if (!Number.isInteger(order.quantity)
      || order.quantity < 1
      || order.quantity > 100) {
    throw new Error("Số lượng phải từ 1 đến 100");
  }
}

async function submitOrder(order) {
  validateOrder(order);

  const json = JSON.stringify(order);
  const response = await fetch("/api/orders", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json"
    },
    body: json
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  return response.json();
}
```

Đây là validation **phía client** để cải thiện trải nghiệm, **không phải biện pháp bảo mật cuối cùng**. Client tùy ý có thể bỏ qua nó; server phải tự kiểm tra lại.

Ví dụ cũng giả định response thành công luôn có JSON body. Nếu API có thể trả `204 No Content`, cần xử lý status đó trước `response.json()`. Nếu server trả trang HTML lỗi hay `application/problem+json`, client phải đọc response lỗi theo **media type thực tế**.

Với form upload `FormData`, đừng tự đặt `Content-Type: multipart/form-data` thiếu boundary: hãy để trình duyệt tạo header/boundary phù hợp. Kiểm tra `file.size` ở client là hữu ích nhưng **không thay được giới hạn server**, và `file.type` cũng do client/metadata cung cấp nên không đủ để chứng minh nội dung hợp lệ.

## 18. Thực hành với `curl`: kiểm thử các trường hợp từ chối

Các URL `api.example.test` là ví dụ minh họa, không phải endpoint thật. Khi thực hành, thay bằng server bạn kiểm soát và đối chiếu hợp đồng của endpoint.

### A. Request JSON hợp lệ

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"P-42","quantity":2}'
```

Kỳ vọng khi endpoint chấp nhận: status thành công theo hợp đồng (ví dụ `201 Created`), response có media type phù hợp. Không thể tự khẳng định mọi server sẽ trả `201`.

### B. Gửi body có JSON nhưng khai báo sai media type

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: text/plain' \
  --data-binary '{"sku":"P-42","quantity":2}'
```

Nếu endpoint chỉ nhận `application/json` và kiểm tra chặt, có thể trả `415`. Việc byte trông giống JSON không đổi ý nghĩa của header.

### C. Media type đúng, cú pháp JSON sai

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"P-42","quantity":2,}'
```

Đây là JSON không hợp lệ vì dấu phẩy cuối. Một API có thể trả `400 Bad Request` và thông tin lỗi parse.

### D. JSON đúng cú pháp, schema không đạt

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"P-42","quantity":"2"}'
```

`quantity` là string thay vì integer; status có thể là `400` hoặc `422` tùy quy tắc của API.

### E. Body vắng mặt nhưng vẫn khai báo JSON

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary ''
```

Body không chứa một JSON document, kể cả khi header công bố JSON. Nếu endpoint yêu cầu object, xử lý như request thiếu nội dung hoặc sai định dạng theo hợp đồng.

### F. Thử giới hạn kích thước

Tạo một **file test** lớn hơn hạn mức của endpoint bằng công cụ phù hợp trên môi trường của bạn, rồi gửi:

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary @oversized.json
```

Kiểm tra response `413` và log server. Không nên dùng môi trường production hoặc gửi tải lớn lặp đi lặp lại; kiểm thử limit nên thực hiện có kiểm soát. `--data-binary` giữ byte tệp, không tự sửa cú pháp JSON.

### G. Quan sát response

Trong trình duyệt, mở **Developer Tools → Network** và đọc:

- Method, request URL, status code và các redirect;
- `Content-Type` và `Content-Encoding` request;
- Kích thước request/response và form/raw payload;
- `Content-Type` response thực tế, không chỉ `Accept` gửi lên;
- Nội dung lỗi, dấu hiệu body bị cắt và timeout.

Các công cụ có thể hiển thị body **đã giải nén hoặc đã decode**, nên không dùng duy nhất số ký tự trên màn hình để khẳng định số byte truyền tải.

## 19. Các lỗi thiết kế và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tin rằng `Content-Type` đúng thì body đúng | Parse lỗi, nhầm dữ liệu | Kiểm tra cú pháp và schema |
| Dùng `Accept` để parse request | Chọn sai parser | Dựa vào `Content-Type` request |
| Chỉ kiểm tra `Content-Length` | Stream không khai báo/không được đo | Đếm byte khi nhận |
| Chỉ giới hạn byte đã nén | Decompression bomb | Giới hạn cả byte giải nén |
| Đọc toàn bộ body rồi mới so size | OOM, tốn RAM | Bounded stream/read/parser |
| Chỉ kiểm tra string length | Array sâu, object nhiều property vẫn gây tải | Giới hạn cấu trúc và CPU/time |
| Tự ép `"2"` thành integer không có contract | Che lỗi client và không nhất quán | Schema strict, quy tắc chuyển kiểu rõ |
| Bỏ qua unknown field rồi bind vào entity | Mass assignment | Request DTO/allowlist |
| Chỉ kiểm tra extension file | File giả mạo, nguy cơ xử lý | Xác minh định dạng và giới hạn decode |
| Tự parse multipart bằng `String.split` | Mất byte file, sai boundary | Parser multipart streaming chuẩn |
| Trả `500` cho mọi lỗi client | Không phân biệt lỗi để sửa | Ánh xạ status theo tầng lỗi |
| Retry POST ngay sau timeout | Có thể tạo bản ghi trùng | Idempotency theo hợp đồng, xác minh trạng thái |
| Tin rằng JSON Schema thay authorization | Lộ hoặc sửa dữ liệu trái phép | Kiểm tra quyền theo tài nguyên/người dùng |
| Kiểm thử mỗi happy path | Lỗi boundary, null, 413, 415 không phát hiện | Test negative cases và limit |

### Lưu ý với cache và redirect

Nếu client request `Accept: application/json` nhưng tự đi theo redirect tới trang login HTML, response cuối có thể là `text/html` với status `200`. Gọi JSON parser ngay sẽ thất bại; đó **không nhất thiết là lỗi lược đồ của endpoint ban đầu**. Khi chẩn đoán, xem chuỗi `3xx`/`Location`, status cuối và `Content-Type` thực tế.

Cache cũng có thể trả representation khác biến thể mong muốn nếu `Vary: Accept` được cấu hình sai cho endpoint dùng content negotiation. Dù dữ liệu có từ cache hay từ server, client vẫn cần xác định media type trước khi deserialize.

## 20. Bài tập tự kiểm tra

**Câu 1.** Client gửi `Content-Type: application/json` nhưng body là `<h1>Hello</h1>`. Bước nào phát hiện lỗi?

**Đáp án:** Kiểm tra media type có thể cho phép bước đầu qua vì header công bố JSON. **JSON parser** mới phát hiện body không phải cú pháp JSON. Server không được tin header như bằng chứng nội dung hợp lệ.

**Câu 2.** Endpoint cho phép tối đa 1 MiB. Client không gửi `Content-Length`. Có nên bỏ qua kiểm tra size?

**Đáp án:** Không. Vẫn phải **đếm byte trong lúc nhận** và từ chối khi vượt hạn mức; HTTP framing có thể không dựa vào Content-Length đã khai báo.

**Câu 3.** Một request gzip 100 KiB giải nén thành 200 MiB. Chỉ giới hạn raw body 1 MiB có đủ không?

**Đáp án:** Không. Cần giới hạn byte sau giải nén và tài nguyên xử lý nén, nếu không có thể tạo decompression bomb.

**Câu 4.** JSON `{"sku":"P-42","quantity":"2"}` có parse được không? Có đạt schema yêu cầu integer không?

**Đáp án:** Parse JSON được; **không đạt** schema yêu cầu integer vì `"2"` là string.

**Câu 5.** `additionalProperties: false` trong JSON Schema giúp gì? Có nhược điểm gì?

**Đáp án:** Giúp từ chối field ngoài schema, phát hiện input bất ngờ; nhưng có thể khiến server cũ từ chối field mới và cần quy tắc versioning rõ.

**Câu 6.** File mang tên `avatar.png` và part `Content-Type: image/png`. Đã đủ chứng minh file hợp lệ chưa?

**Đáp án:** Chưa. Tên và header do client cung cấp; kiểm tra byte/định dạng, giới hạn kích thước và xử lý an toàn theo nghiệp vụ.

**Câu 7.** Request `multipart/form-data` có tổng body 6 MiB gồm file 5 MiB và các part khác. `Content-Length` có thể chỉ ghi 5 MiB không?

**Đáp án:** Không. `Content-Length`, nếu dùng để mô tả body, phải phản ánh **toàn bộ** byte multipart, gồm delimiter, header part, CRLF và dữ liệu.

**Câu 8.** `415` và `406` khác nhau thế nào?

**Đáp án:** `415` là server không hỗ trợ **media type/content coding của request**. `406` liên quan tới **response representation** không thỏa các ưu tiên được client đưa qua `Accept` khi server chọn từ chối.

**Câu 9.** Có thể xử lý mọi lỗi schema bằng `500 Internal Server Error` không?

**Đáp án:** Không phù hợp. Input không hợp lệ dự kiến thường cần mã `4xx` theo hợp đồng, ví dụ `400` hoặc `422`; `500` dành cho lỗi server ngoài dự kiến.

**Câu 10.** Vì sao cần kiểm tra quyền sau khi body đã đúng schema?

**Đáp án:** Vì cú pháp và kiểu dữ liệu hợp lệ **không chứng minh** người gọi có quyền tạo/sửa tài nguyên. Authorization và business rules là lớp kiểm tra độc lập.

## Ghi nhớ

- **Kiểm tra sớm theo tầng:** media type/content coding → giới hạn byte → parser → schema → nghiệp vụ và quyền. Header và schema **không thay thế nhau**.
- **`Content-Type` của request** dùng để chọn parser; `Accept` là yêu cầu định dạng **response**. Kiểm tra response status và media type thực tế trước khi deserialize.
- Giới hạn kích thước phải hoạt động **khi stream**, kể cả thiếu `Content-Length`. Với nội dung nén, giới hạn cả **byte trước và sau giải nén**.
- JSON Schema kiểm tra field, kiểu, required, min/max và cấu trúc; vẫn cần validation domain, authorization và bảo vệ khỏi input quá sâu/quá lớn.
- XML, form và multipart có rủi ro riêng: XXE, tên trùng, boundary sai, file giả mạo và file lớn. Dùng parser chuẩn cùng hạn mức phù hợp.
- Chọn lỗi HTTP rõ ràng: thường gặp **`400` (cú pháp), `413` (quá lớn), `415` (media type/coding), `422` (không xử lý được), `406` (response negotiation)**, với quy tắc riêng được công bố trong API contract.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Length, status 413/415/422](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1: Message Framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [JSON Schema: Draft 2020-12](https://json-schema.org/draft/2020-12)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)
- [Java SE 17 — InputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html)
- [Jackson Databind documentation](https://github.com/FasterXML/jackson-databind)
