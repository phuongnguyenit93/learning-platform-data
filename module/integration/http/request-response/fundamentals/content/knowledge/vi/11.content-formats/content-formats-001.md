# Kiểu phương tiện (media type) và cách đọc type/subtype cùng tham số

Trong hành trình HTTP request–response, URL xác định tài nguyên, method diễn đạt thao tác, status code cho biết kết quả, còn **media type** mô tả **dạng biểu diễn của nội dung** được gửi trong thông điệp. Nhờ thông tin này, client và server biết nên diễn giải các byte của body như JSON, HTML, văn bản thuần, ảnh hay dữ liệu nhiều phần.

Bài này thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trọng tâm là đọc chính xác `type/subtype` và các tham số trong `Content-Type`, đồng thời liên hệ chúng với `Accept`, xử lý request–response, content negotiation và lỗi truyền tải thường gặp.

## 1. Media type trả lời câu hỏi gì?

Một body HTTP về bản chất là một dãy byte. Chỉ nhìn byte không đủ để xác định chắc chắn ý nghĩa của nội dung. Ví dụ, chuỗi `{"ok":true}` có thể là một tài liệu JSON hoặc chỉ là đoạn chữ mà người dùng muốn lưu nguyên văn. Media type cung cấp ngữ cảnh để bên nhận chọn cách xử lý phù hợp.

Media type thường xuất hiện trong header `Content-Type`:

```http
Content-Type: application/json
```

Dòng này nói rằng **phần nội dung của thông điệp** được biểu diễn bằng JSON. Nó không nói request dùng method nào, response thành công hay thất bại, nội dung có bị nén hay không, và cũng không đảm bảo body là JSON hợp lệ.

Hai chiều giao tiếp đều dùng `Content-Type`:

- **Request:** client cho server biết định dạng dữ liệu mình gửi, ví dụ `application/json` khi gọi API tạo đơn hàng.
- **Response:** server cho client biết định dạng dữ liệu trả về, ví dụ `text/html` cho trang web hoặc `application/problem+json` cho thông tin lỗi theo một cấu trúc chuẩn.

Đừng suy đoán media type từ phần đuôi URL. Endpoint `/users.json` vẫn có thể trả HTML trong trường hợp lỗi; endpoint `/users` hoàn toàn có thể trả JSON. Cần xem header thực tế và kiểm tra nội dung nhận được.

## 2. Cú pháp: `type/subtype` và tham số

Hình thức tổng quát của một media type là:

```text
type/subtype; parameter-name=parameter-value; another=value
└─┬─┘ └──┬──┘   └────────────┬─────────────┘
  │      │                    └─ Tham số bổ sung (có thể không có)
  │      └─ Định dạng cụ thể trong nhóm
  └─ Nhóm phương tiện cấp cao nhất
```

Ví dụ:

```http
Content-Type: text/html; charset=UTF-8
```

| Thành phần | Giá trị | Cách hiểu |
|---|---|---|
| Header field | `Content-Type` | Header mô tả dạng biểu diễn nội dung |
| Type | `text` | Nhóm nội dung dạng văn bản |
| Subtype | `html` | Nội dung là tài liệu HTML |
| Tên tham số | `charset` | Khai báo bộ mã ký tự cho loại nội dung này |
| Giá trị tham số | `UTF-8` | Các ký tự được mã hóa bằng UTF-8 |

Dấu `/` ngăn cách type với subtype; dấu `;` ngăn cách các tham số. Phần `type/subtype` là bắt buộc khi khai báo một media type; tham số chỉ có nếu định nghĩa của loại media đó cần hoặc cho phép.

Có thể đọc theo ba bước:

1. Xác định **cặp type/subtype** đứng trước dấu chấm phẩy đầu tiên nằm ngoài chuỗi được đặt trong dấu nháy kép.
2. Đọc từng tham số `tên=giá trị` phía sau, có xét đến dấu nháy kép.
3. Tra ý nghĩa tham số theo **đặc tả của media type tương ứng**; không tự mặc định mọi subtype đều hiểu các tham số giống nhau.

### Những quy tắc cú pháp dễ nhầm

- Type, subtype và **tên tham số** không phân biệt chữ hoa/chữ thường theo cú pháp media type: `Application/JSON` và `application/json` chỉ cùng một media type.
- **Giá trị tham số** có thể phân biệt chữ hoa/chữ thường tùy theo đặc tả từng tham số. Với `charset=UTF-8`, tên bộ mã `UTF-8` không phân biệt hoa/thường; không được áp dụng suy luận đó cho mọi giá trị khác.
- Giá trị có thể là token hoặc quoted-string: `charset=UTF-8` và `charset="UTF-8"` đều có thể đọc được. Khi giá trị có ký tự đặc biệt, dấu nháy kép có thể là bắt buộc.
- Một tên tham số không được xuất hiện hai lần trong cùng một media type; ví dụ `text/plain; charset=UTF-8; charset=ISO-8859-1` là khai báo không hợp lệ.
- Không tách tham số bằng thao tác `split(";")` một cách mù quáng: dấu chấm phẩy có thể nằm **bên trong** giá trị được bao bởi nháy kép, chẳng hạn minh họa cú pháp `application/example; note="a;b"`. Một bộ phân tích đúng cần nhận biết nháy kép và ký tự escape.

Các dấu `*` hoặc `*/*` thường xuất hiện trong **media range** của `Accept`, không phải một media type cụ thể để dán cho body trong `Content-Type`.

## 3. Những type/subtype thường gặp

| Media type | Nội dung thường mang | Lưu ý khi xử lý |
|---|---|---|
| `text/plain` | Văn bản thuần | Chú ý `charset` nếu nội dung có ký tự |
| `text/html` | Tài liệu HTML | Trình duyệt có thể render thành trang |
| `text/css` | Stylesheet CSS | Dùng khi tải tài nguyên CSS |
| `text/csv` | Dữ liệu dạng bảng phân tách bằng dấu phẩy | Quy ước cột/escape còn phụ thuộc định dạng CSV và hợp đồng dữ liệu |
| `application/json` | Dữ liệu JSON | Parse cú pháp JSON rồi mới kiểm tra schema/ngữ nghĩa |
| `application/problem+json` | Thông tin lỗi theo Problem Details | Vẫn là cú pháp JSON nhưng có cấu trúc và ý nghĩa riêng |
| `application/xml` | Tài liệu XML | Dùng XML parser và áp dụng quy tắc bảo mật tương ứng |
| `application/pdf` | Tài liệu PDF | Không diễn giải như text/HTML |
| `application/octet-stream` | Byte nhị phân tổng quát | Không khẳng định một định dạng tệp cụ thể |
| `image/png`, `image/jpeg`, `image/svg+xml` | Hình ảnh | Các subtype có cách giải mã và rủi ro bảo mật khác nhau |
| `audio/mpeg`, `video/mp4` | Âm thanh, video | Media type chưa thay thế kiểm tra codec/container chi tiết |
| `application/x-www-form-urlencoded` | Dữ liệu form theo cặp khóa–giá trị | Giải mã percent-encoding và dấu `+` cho khoảng trắng |
| `multipart/form-data` | Form có nhiều phần, có thể chứa tệp | Cần tham số `boundary` để tách các phần |

Một số **top-level type** phổ biến gồm `text`, `application`, `image`, `audio`, `video`, `multipart` và `message`. Subtype quyết định định dạng chi tiết bên trong từng nhóm. Danh sách loại và subtype đã đăng ký được quản lý trong **IANA Media Types Registry**.

### Nhìn subtype có hậu tố `+json` hoặc `+xml`

Ngoài các tên subtype quen thuộc, HTTP còn có **structured syntax suffix** như `+json` và `+xml`:

```http
Content-Type: application/problem+json
Content-Type: image/svg+xml
```

- `application/problem+json` biểu diễn dữ liệu theo cú pháp JSON, đồng thời dùng cấu trúc Problem Details. Có thể dùng JSON parser để đọc cú pháp, nhưng vẫn cần xử lý các trường theo chuẩn Problem Details.
- `image/svg+xml` thuộc nhóm hình ảnh, dùng cú pháp XML để biểu diễn SVG.
- Tên ví dụ như `application/vnd.example.order+json` minh họa kiểu subtype dành cho nhà cung cấp và hậu tố `+json`. Hậu tố giúp nhận biết cú pháp chung; phần đứng trước hậu tố mới mô tả ngữ nghĩa chuyên biệt.

**Không được tự xóa phần subtype trước dấu `+`** rồi coi mọi dữ liệu đều cùng một schema. `application/json` và `application/problem+json` có thể cùng được JSON parser đọc nhưng không có cùng hợp đồng dữ liệu.

## 4. Tham số của media type có ý nghĩa gì?

### `charset`: mã hóa ký tự

```http
Content-Type: text/plain; charset=utf-8
```

`charset` cho biết cách giải mã byte thành ký tự khi media type hỗ trợ tham số này. Nếu gửi tiếng Việt bằng UTF-8 nhưng phía nhận dùng sai bộ mã, chữ có thể bị lỗi hiển thị.

Không phải mọi media type đều định nghĩa tham số `charset`. Đặc biệt, đăng ký `application/json` trong RFC 8259 **không định nghĩa tham số `charset`**; JSON trao đổi giữa các hệ thống không nằm trong một hệ sinh thái đóng phải được mã hóa UTF-8. Vì vậy nên gửi:

```http
Content-Type: application/json
```

và encode body bằng UTF-8. Đừng xem `charset=UTF-8` là tham số bắt buộc của JSON hoặc trông chờ nó khắc phục body JSON bị mã hóa sai.

### `boundary`: ranh giới các phần của multipart

```http
Content-Type: multipart/form-data; boundary=upload123
```

`boundary` là chuỗi đánh dấu điểm bắt đầu/kết thúc các phần trong multipart. Bên nhận phải dùng đúng giá trị khai báo để phân tách body. Nếu header nói `boundary=upload123` mà body lại dùng `--different`, server thường không tách được các trường và có thể báo request không hợp lệ.

Với `multipart/form-data`, tham số `boundary` là bắt buộc. Giá trị có thể cần được đặt trong nháy kép tùy ký tự được dùng.

### Các tham số khác

Không có quy tắc chung rằng `version=2`, `profile=...` hoặc `format=...` luôn được mọi media type hiểu. Ý nghĩa và tính hợp lệ của tham số phụ thuộc **đặc tả subtype hoặc hợp đồng API**. Muốn thay đổi định dạng hay phiên bản, cần tham chiếu tài liệu của media type/API cụ thể.

## 5. Đọc một request–response thực tế

Ví dụ rút gọn về một API nhận và trả dữ liệu JSON. Ở đây `Content-Length` được đặt cho body ASCII minh họa:

```http
POST /notes HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 17

{"title":"Hello"}
```

Server trả về:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /notes/42
Content-Length: 25

{"id":42,"title":"Hello"}
```

Đọc lần lượt:

1. `POST /notes` cho biết client đang gửi yêu cầu tạo ghi chú; đó là **ngữ nghĩa method/URL**, độc lập với media type.
2. `Content-Type: application/json` của **request** cho biết body client gửi phải được đọc như JSON.
3. `Accept: application/json` là **mong muốn của client** về định dạng response.
4. `201 Created` là kết quả thành công của thao tác tạo tài nguyên; nó không xác định body thuộc định dạng gì.
5. `Content-Type: application/json` của **response** cho biết body server trả về là JSON.

Dù hai bên cùng dùng `application/json`, request và response vẫn có thể có cấu trúc dữ liệu khác nhau. Kiểm tra schema, trường bắt buộc, kiểu dữ liệu và điều kiện nghiệp vụ là bước riêng sau khi parse JSON.

## 6. `Content-Type` khác `Accept` như thế nào?

Đây là sự khác biệt quan trọng nhất khi debug API:

| Header | Phía thường gửi | Câu hỏi nó trả lời |
|---|---|---|
| `Content-Type` | Cả request và response | **Body đang gửi** có định dạng gì? |
| `Accept` | Client trong request | **Response muốn nhận** có những định dạng nào? |
| `Accept-Encoding` | Client trong request | Có thể nhận cách mã hóa/nén nội dung nào, như `gzip`? |
| `Content-Encoding` | Bên gửi nội dung | Nội dung đã được áp dụng mã hóa/nén nào, như `gzip`? |

Ví dụ client gửi JSON nhưng muốn lấy response HTML là hoàn toàn có thể diễn đạt bằng:

```http
Content-Type: application/json
Accept: text/html
```

Server có hỗ trợ tổ hợp này hay không là chuyện khác. Cả hai header đều không tự chuyển đổi nội dung.

### `Accept` dùng media range và trọng số `q`

```http
Accept: application/json;q=0.9, text/html;q=0.5, */*;q=0.1
```

Thông điệp trên cho biết client ưu tiên JSON hơn HTML và có thể chấp nhận các media type khác với mức ưu tiên thấp hơn.

- `application/json` chỉ đúng một media type.
- `text/*` chấp nhận các subtype trong nhóm `text`.
- `*/*` chấp nhận mọi media type theo cú pháp media range.
- `q` là trọng số chất lượng trong `Accept`, từ `0` đến `1`; không ghi `q` thì mặc định là `1`. `q=0` nghĩa là không chấp nhận media range tương ứng, có xét các quy tắc đối sánh cụ thể.

Khi chọn response, server phải xét cả khả năng hỗ trợ, mức ưu tiên, độ cụ thể của media range và các tham số liên quan. **`q` không phải tham số mô tả body của `Content-Type`**; viết `Content-Type: application/json;q=0.9` để diễn đạt mức ưu tiên là sai mục đích.

Nếu một URL có thể trả các dạng nội dung khác nhau tùy header `Accept`, server thường cần trả `Vary: Accept` để cache phân biệt các biến thể tương ứng.

## 7. Hai kiểu form body cần nhận diện

### Form URL-encoded

```http
Content-Type: application/x-www-form-urlencoded

name=Minh+An&city=H%C3%A0+N%E1%BB%99i
```

Sau khi giải mã đúng quy tắc form, nội dung tương ứng là `name = "Minh An"` và `city = "Hà Nội"`. Dấu `&` phân tách cặp khóa–giá trị, dấu `=` phân tách khóa với giá trị, chuỗi `%HH` biểu diễn byte đã percent-encode; dấu `+` trong kiểu mã hóa form này biểu diễn khoảng trắng.

Đừng áp dụng tùy tiện quy tắc `+` thành khoảng trắng cho mọi URI hoặc mọi định dạng body; đó là ngữ nghĩa riêng của dữ liệu form URL-encoded.

### Form multipart

Ví dụ một form chứa lời mô tả và một file văn bản. Trong thông điệp thật, các dòng multipart được ngăn cách bằng CRLF (ví dụ dưới đây dùng xuống dòng để dễ đọc):

```http
Content-Type: multipart/form-data; boundary=upload123

--upload123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Báo cáo
--upload123
Content-Disposition: form-data; name="file"; filename="note.txt"
Content-Type: text/plain

hello
--upload123--
```

Cần chú ý:

- Giá trị `boundary=upload123` trong header khớp với các dòng ngăn cách `--upload123` trong body.
- Dòng cuối `--upload123--` đánh dấu kết thúc các phần.
- Mỗi part có thể có header riêng như `Content-Disposition` và `Content-Type`.
- `Content-Type` của **toàn bộ request** là `multipart/form-data`; `Content-Type` bên trong part chỉ áp dụng cho **part đó**.
- Khi dùng `FormData` của trình duyệt hoặc thư viện HTTP, thường nên để thư viện tự tạo `boundary` và header phù hợp; tự đặt `multipart/form-data` mà thiếu `boundary` dễ gây lỗi.

## 8. Media type không phải mọi thông tin về body

Một số thuộc tính khác dễ bị nhầm với `Content-Type`:

| Thuộc tính | Header/khái niệm liên quan | Phân biệt |
|---|---|---|
| Định dạng nội dung | `Content-Type: application/json` | Nội dung được hiểu như JSON |
| Mã hóa ký tự | `charset` (nếu được media type định nghĩa) | Chuyển byte thành ký tự |
| Nén nội dung | `Content-Encoding: gzip` | Cần giải nén trước khi đọc representation ở dạng nguyên gốc |
| Ngôn ngữ tự nhiên | `Content-Language: vi` | Cho biết ngôn ngữ của nội dung, không phải charset |
| Truyền tải/framing | `Content-Length`, `Transfer-Encoding` trong HTTP/1.1 | Xác định cách phân định body trên đường truyền, không quyết định JSON/HTML |
| Tên file gợi ý khi tải xuống | `Content-Disposition: attachment; filename="report.pdf"` | Cách trình bày/tải xuống, không thay thế media type |

Ví dụ:

```http
Content-Type: application/json
Content-Encoding: gzip
```

Đây vẫn là **một tài liệu JSON**, nhưng các byte biểu diễn đã được nén gzip. Bên nhận xử lý content coding trước rồi mới parse JSON. Ngược lại, `application/gzip` là một media type cho một tệp gzip: hai cách khai báo có ý nghĩa khác nhau.

Ở HTTP/1.1, HTTP/2 và HTTP/3, ý nghĩa của `Content-Type` vẫn là mô tả dạng biểu diễn. Khác biệt về frame, kết nối hay cách truyền header giữa các phiên bản giao thức không biến JSON thành một media type khác.

## 9. Các tình huống lỗi và hướng chẩn đoán

| Hiện tượng | Khả năng liên quan đến media type | Cách kiểm tra |
|---|---|---|
| `415 Unsupported Media Type` | Server không hỗ trợ `Content-Type` hoặc content coding của request | Đọc yêu cầu endpoint, header thực tế và định dạng byte đã gửi |
| `406 Not Acceptable` | Server không có biến thể response phù hợp với `Accept` theo cách nó thực hiện negotiation | Nới `Accept` hoặc chọn định dạng server hỗ trợ |
| `400 Bad Request` khi gửi JSON | Body JSON lỗi cú pháp, body/trình phân tích không khớp, hoặc multipart thiếu boundary | Kiểm tra cả header và raw body; 400 không tự chứng minh sai media type |
| JSON parser báo lỗi khi client đọc response | Response thực tế có thể là HTML/plain text, rỗng hoặc JSON lỗi | Kiểm tra status, `Content-Type` và body trước khi gọi JSON parser |
| Tiếng Việt thành ký tự lạ | Sai byte encoding hoặc giải mã ký tự | Kiểm tra byte thực tế và quy tắc charset của media type |
| Upload thiếu trường/file | Header `boundary` không khớp body multipart hoặc part bị tạo sai | Xem raw request hoặc để HTTP library tự thiết lập multipart |

**415** nói về định dạng request không được server hỗ trợ; **406** thường nói về định dạng response mà client yêu cầu. Hai mã này không hoán đổi vai trò. Ngoài ra, server có thể bỏ qua `Accept` trong một số trường hợp thay vì trả `406`, nên luôn xem response thực tế.

Một response `204 No Content` không mang response body. Với request `HEAD`, server không gửi body dù header vẫn có thể mô tả representation tương ứng của một request `GET`. Vì vậy không thể kết luận có body chỉ từ sự xuất hiện của `Content-Type`.

### An toàn khi xử lý nội dung

- Đừng tin rằng header đúng thì body chắc chắn đúng. Parse, giới hạn kích thước và kiểm tra dữ liệu theo schema sau khi nhận.
- Khi server trả nội dung do người dùng tải lên, cấu hình media type phù hợp và cân nhắc `X-Content-Type-Options: nosniff` để hạn chế trình duyệt tự suy diễn loại nội dung trong các ngữ cảnh được bảo vệ.
- Đừng tự động render dữ liệu chưa tin cậy thành HTML chỉ vì chuỗi của nó trông giống markup; việc render HTML hoặc SVG có thể tạo nguy cơ thực thi nội dung không mong muốn.

## 10. Quy trình đọc header khi debug

Giả sử API trả response không như dự đoán, hãy kiểm tra theo thứ tự:

1. Xem **status code** và method; xác định có thực sự phải có body hay không.
2. Đọc `Content-Type` của **response**; lấy đúng `type/subtype` và từng tham số.
3. Đọc `Content-Encoding` nếu có; đảm bảo dữ liệu đã được giải nén phù hợp.
4. Xác định parser tương ứng: JSON, HTML, XML, multipart, văn bản, nhị phân…
5. Xem `Accept` của request và `Vary` của response nếu server hỗ trợ nhiều representation.
6. Nếu lỗi, so sánh **header đã gửi thực tế**, nội dung byte thực tế và yêu cầu của API. Công cụ thường tự thêm hoặc sửa header, đặc biệt khi gửi form.

Ví dụ lệnh kiểm tra một API (thay URL minh họa bằng endpoint thực tế):

```bash
curl -i 'https://api.example.test/notes' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"title":"Hello"}'
```

`-i` giúp hiển thị response headers cùng body. Khi dùng trình duyệt, mở **Developer Tools → Network → chọn request → Headers/Payload/Response** để xem hai chiều. Lưu ý trình duyệt hay thư viện có thể tự giải nén/giải mã trước khi hiển thị, nên phần đang thấy không nhất thiết trùng các byte trên đường truyền.

## 11. Tự kiểm tra cách đọc media type

**Tình huống A**

```http
Content-Type: TEXT/HTML; Charset="utf-8"
```

Đây là HTML được mã hóa UTF-8. Việc viết hoa `TEXT/HTML` và `Charset` không đổi ý nghĩa.

**Tình huống B**

```http
Accept: application/json
Content-Type: text/plain; charset=utf-8
```

Nếu cả hai header nằm trong **một request**, client muốn response là JSON nhưng đang gửi body dạng văn bản thuần. Không được tự hiểu body request là JSON chỉ vì `Accept` có `application/json`.

**Tình huống C**

```http
Content-Type: multipart/form-data; boundary="abc123"
```

Body phải sử dụng dòng phân cách `--abc123` cho các part và `--abc123--` để kết thúc. Nháy kép thuộc cú pháp khai báo giá trị, không phải một phần của boundary khi đối sánh.

**Tình huống D**

```http
Content-Type: application/problem+json
```

Body có cú pháp JSON và mang ngữ nghĩa của Problem Details. JSON parser chỉ là bước đầu; ứng dụng phải đọc các trường lỗi theo hợp đồng của định dạng này.

## Ghi nhớ

**`Content-Type` mô tả nội dung đang gửi; `Accept` mô tả loại response mong muốn.** Trong `Content-Type`, cặp `type/subtype` nhận diện định dạng chính, còn tham số bổ sung chi tiết được định nghĩa riêng cho định dạng đó. Khi gặp lỗi tích hợp HTTP, hãy đọc **cả headers và body thực tế**, phân biệt định dạng với charset, nén, framing và kiểm tra cú pháp dữ liệu trước khi xử lý nghiệp vụ.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Type và Accept](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html)
- [RFC 6839 — Structured Syntax Suffixes](https://www.rfc-editor.org/rfc/rfc6839.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml)
