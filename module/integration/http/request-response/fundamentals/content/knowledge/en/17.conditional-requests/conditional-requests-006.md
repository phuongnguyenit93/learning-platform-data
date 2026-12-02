# Ghép metadata phản hồi 304 với nội dung đã có trong bộ nhớ đệm

Một client từng tải tài liệu JSON qua `GET /manual` và giữ nó trong bộ nhớ đệm (*cache*). Khi tài liệu cần được kiểm chứng lại, client gửi một request kèm `If-None-Match` hoặc `If-Modified-Since`. Nếu server xác định representation chưa thay đổi theo điều kiện, nó trả `304 Not Modified` với **các HTTP fields nhưng không có response content**.

Vấn đề lập tức xuất hiện: **ứng dụng cần hiển thị JSON nào khi response mới không có body?** Câu trả lời không phải “đọc body của `304`” và cũng không phải “giữ nguyên mọi thứ của bản cũ”. Bên nhận phải **tìm đúng stored response**, **cập nhật metadata của bản đó từ response `304`** theo quy tắc HTTP caching, rồi **tái sử dụng representation data đã lưu** khi những điều kiện sử dụng lại được đáp ứng.

Đây là ý nghĩa của việc **ghép (combine/update) một phản hồi `304` với nội dung đã có trong cache**. Bài học đi từ một HTTP trace cụ thể, qua thao tác chọn và cập nhật stored response, đến các tình huống nhiều ETag, `Vary`, thời gian freshness, HTTP/1.1–HTTP/3 và triển khai Java minh họa.

## 1. Phân biệt ba đối tượng trước khi ghép

| Đối tượng | Chứa gì? | Vai trò |
| --- | --- | --- |
| **Stored response** | Status, các response fields, representation body và thông tin phục vụ cache | Bản `200 OK` trước đó đã được lưu |
| **Revalidation request** | Method, URI, các request fields lựa chọn, điều kiện như `If-None-Match` | Hỏi origin xem biểu diễn hiện tại còn khớp bản đã lưu không |
| **`304 Not Modified` response** | Status `304` và các response fields thích hợp, **không có body** | Xác thực lại và có thể cập nhật metadata của stored response |

Một ví dụ:

```mermaid
flowchart TD
    A["Stored response: 200, ETag v3, JSON body"] --> B["Cache cần revalidate"]
    B --> C["GET + If-None-Match v3"]
    C --> D{"Origin trả gì?"}
    D -->|"304"| E["Tìm đúng stored response"]
    E --> F["Cập nhật metadata theo RFC 9111"]
    F --> G["Giữ representation body đã lưu"]
    D -->|"200 + body mới"| H["Lưu/thay thế response nếu được phép"]
    G --> I["Phục vụ dữ liệu cho yêu cầu phù hợp"]
    H --> I
```

**Nguyên tắc trung tâm:** Response `304` **không phải một bản JSON mới dài 0 byte**. Nó là thông điệp xác thực lại, có thể cung cấp thông tin để **cập nhật một stored response đã tồn tại**.

## 2. Ví dụ xuyên suốt: bản 200 có nội dung trong cache

Giả sử client gọi một tài nguyên có URI `https://docs.example.test/manual` và muốn bản tiếng Việt dạng JSON.

**Request đầu tiên:**

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

**Response đầu tiên từ origin:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v3"
Last-Modified: Tue, 10 Nov 2026 08:55:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

Ở đây, `{"title":"HTTP"}` dài **16 byte ASCII**. `Content-Length: 16` mô tả độ dài body của response HTTP/1.1 này; dấu xuống dòng của code block không được tính là byte bổ sung của body.

### 2.1. Cache cần lưu những gì?

Trong một mô hình học tập đơn giản, cache có thể ghi nhận:

| Thuộc tính đã lưu | Giá trị minh họa |
| --- | --- |
| URI / method | `GET https://docs.example.test/manual` |
| Request fields tham gia lựa chọn | `Accept: application/json`, `Accept-Language: vi` |
| Status của stored response | `200 OK` |
| Content | 16 byte `{"title":"HTTP"}` |
| Representation metadata | `Content-Type: application/json`, `Content-Language: vi` |
| Validator | `ETag: "manual-json-vi-v3"`, `Last-Modified: ...08:55:00 GMT` |
| Cache directives | `Cache-Control: public, max-age=60` |
| Response date | `Tue, 10 Nov 2026 09:00:00 GMT` |
| Biến thể | `Vary: Accept, Accept-Language` |
| Thông tin thời gian bổ sung | Thời điểm nhận request/response, Age nếu có, các dữ liệu để tính tuổi |

Một HTTP cache thực tế có thêm trạng thái quản lý để tính **current age**, **freshness lifetime**, lựa chọn bản phù hợp và áp dụng các điều kiện khác của RFC 9111. **Không đủ** nếu chỉ lưu mỗi `URL → body`, và cũng không đủ nếu chỉ lưu `URL → ETag`.

### 2.2. Cache còn fresh khác với cache cần revalidation

Ở ví dụ, `max-age=60` chỉ định thời hạn freshness theo quy tắc caching. Khi response còn fresh và được phép tái sử dụng, cache có thể phục vụ bản lưu **không hỏi origin**.

Khi cần kiểm chứng lại (ví dụ bản đã stale, client buộc revalidate hoặc policy liên quan), cache gửi request có điều kiện. Response `304` xuất hiện trong **trao đổi kiểm chứng lại**, không phải trong mọi lần cache được sử dụng.

## 3. Revalidation request: hỏi origin về đúng biểu diễn

Giả sử đến 09:03:00 GMT, cache quyết định kiểm chứng bản đã lưu. Request có thể là:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "manual-json-vi-v3"

```

Đọc request theo lớp ngữ nghĩa:

1. `GET` tiếp tục yêu cầu biểu diễn của tài nguyên đích, không phải một method HTTP mới.
2. `/manual` và `Host` xác định target URI, cùng ngữ cảnh scheme của kết nối.
3. `Accept` và `Accept-Language` giữ việc chọn **biểu diễn JSON tiếng Việt** tương ứng.
4. `If-None-Match` mang **validator đã lưu** để hỏi biểu diễn hiện tại còn khớp hay không.
5. Đây là request không có body trong ví dụ; dòng trống kết thúc header section.

Vì `If-None-Match` dùng **weak comparison**, một matching entity tag có thể dẫn tới `304` trên `GET`, kể cả khi ETag là weak theo cú pháp `W/"..."`. Không tự thay giá trị validator hoặc bỏ dấu nháy.

### 3.1. Response 304 có metadata mới

Origin xác định selected representation vẫn phù hợp với ETag đó, rồi trả:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:03:00 GMT
Cache-Control: public, max-age=300
ETag: "manual-json-vi-v3"
Vary: Accept, Accept-Language

```

**Điều quan sát được:**

- Status bây giờ là **`304 Not Modified`**; đây là kết quả của request kiểm chứng.
- `Date` cho biết thời điểm của response mới.
- `Cache-Control` được origin cung cấp lại với `max-age=300`; nó có thể ảnh hưởng đến freshness của stored response sau khi cập nhật.
- `ETag` vẫn nhận diện selected representation phù hợp.
- `Vary` tiếp tục mô tả các request fields ảnh hưởng đến lựa chọn representation.
- Sau dòng trống **không có body**. Origin không gửi lại 16 byte JSON.

**Bên nhận chưa thể phục vụ content chỉ bằng cách parse response này.** Nó phải tìm stored response tương ứng, cập nhật metadata theo RFC 9111, sau đó sử dụng **16 byte JSON đã lưu**.

## 4. Ghép từng phần: metadata mới và body cũ

Để hiểu rõ, hãy so sánh stored response trước kiểm chứng với dữ liệu sau cập nhật.

| Thành phần | Bản đã lưu trước 304 | Response 304 từ origin | Stored response sau khi ghép |
| --- | --- | --- | --- |
| **Status được lưu** | `200 OK` | `304 Not Modified` | **Vẫn là response `200` đã lưu** |
| **Date** | `09:00:00 GMT` | `09:03:00 GMT` | Cập nhật theo metadata mới |
| **Cache-Control** | `public, max-age=60` | `public, max-age=300` | Cập nhật theo field mới |
| **ETag** | `"manual-json-vi-v3"` | Cùng tag | Tiếp tục dùng validator tương ứng |
| **Vary** | `Accept, Accept-Language` | Cùng giá trị | Giữ/điều chỉnh lựa chọn bản theo field mới |
| **Content-Type** | `application/json` | Không có trong 304 ví dụ | **Giữ từ stored response** |
| **Content-Language** | `vi` | Không có trong 304 ví dụ | **Giữ từ stored response** |
| **Last-Modified** | `08:55:00 GMT` | Không có trong 304 ví dụ | **Giữ từ stored response** |
| **Representation body** | `{"title":"HTTP"}` | **Không có** | **Giữ nguyên 16 byte đã lưu** |

### 4.1. Stored response có thể được hình dung như sau

Sau khi cập nhật, một cache có thể biểu diễn **bản đã lưu được xác thực lại** như:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:03:00 GMT
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v3"
Last-Modified: Tue, 10 Nov 2026 08:55:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

Đây là **minh họa một stored response sau khi metadata đã được cập nhật**, không phải response `200` mà origin đã gửi lại tại 09:03. Thực tế origin chỉ gửi **`304` không có body**; cache đã giữ content từ lần tải đầu.

### 4.2. Quy tắc thay field không đồng nghĩa “chép mọi header tùy ý”

Theo RFC 9111, cache cập nhật các stored header fields bằng field tương ứng từ response `304` theo quy tắc cập nhật stored responses. Trong bài này:

- Một field có trong `304` như `Cache-Control` có thể **thay giá trị cũ** trong stored response theo quy tắc HTTP, không nối bừa `max-age=60` và `max-age=300` thành hai chính sách cùng tồn tại.
- Field không xuất hiện ở `304` như `Content-Type` có thể **tiếp tục lấy từ stored response** trong ví dụ.
- **Representation body không bị thay bằng body rỗng của `304`**.
- Phải áp dụng **ngoại lệ và ngữ nghĩa riêng của từng field**, đặc biệt là field về framing, freshness, validator và trường hợp `Vary` thay đổi.

Một response `304` không có body **không thể tự khôi phục** content nếu cache đã mất hoặc không tìm được bản phù hợp.

## 5. Bước bắt buộc trước khi ghép: chọn đúng stored response

Cache có thể có **nhiều stored responses cho cùng URI**. Chúng có thể khác nhau theo `Accept`, `Accept-Language`, `Accept-Encoding` hoặc những yếu tố khác. Vì vậy, thao tác ghép không phải “tìm URL rồi sửa tất cả”.

### 5.1. Ví dụ có ba biến thể trong cache

| Stored response | Request lựa chọn tương ứng | Validator | Body |
| --- | --- | --- | --- |
| A | `Accept: application/json`, `Accept-Language: vi` | `"manual-json-vi-v3"` | JSON tiếng Việt |
| B | `Accept: application/json`, `Accept-Language: en` | `"manual-json-en-v2"` | JSON tiếng Anh |
| C | `Accept: text/html`, `Accept-Language: vi` | `"manual-html-vi-v7"` | HTML tiếng Việt |

Giả sử `304` xác thực lại biểu diễn A và có ETag `"manual-json-vi-v3"`. **Không được cập nhật nhầm B hoặc C** rồi coi những body này là bản đã được kiểm chứng chỉ vì cả ba cùng có URI `/manual`.

```mermaid
flowchart LR
    A["GET /manual + Accept JSON + lang vi"] --> B{"Chọn stored response phù hợp theo Vary"}
    B --> C["A: JSON vi, ETag vi-v3"]
    B --> D["B: JSON en, ETag en-v2"]
    B --> E["C: HTML vi, ETag html-v7"]
    C --> F["Revalidate If-None-Match vi-v3"]
    F --> G["304: chọn bản phù hợp để cập nhật"]
    G --> H["Giữ body JSON vi, cập nhật metadata"]
```

### 5.2. Vai trò của validator khi chọn bản được cập nhật

RFC 9111 §4.3.4 đưa ra các quy tắc xác định **những stored responses nào được 304 xác thực và cập nhật**. Cách đọc thực tế:

1. Nếu `304` chứa **strong validator**, dùng strong validator để nhận diện những stored responses phù hợp với biểu diễn đã được xác thực.
2. Nếu `304` chứa **weak validator**, phải áp dụng quy tắc chọn stored response phù hợp với validator yếu, thay vì suy rằng mọi bản có chuỗi giống nhau đều được cập nhật như thể có strong validator.
3. Nếu `304` **không có validator**, chỉ có thể cập nhật khi trường hợp chọn bản được xác định **không mơ hồ** theo RFC 9111; không tùy ý chọn đại một bản cùng URL.
4. Nếu **không xác định được stored response hợp lệ**, **không ghép** metadata của `304` với một body không liên quan.

Đây là lý do cache phải lưu đủ thông tin validator, request selection và thời điểm của response. **Nhiều bản lưu với cùng một URI không đồng nghĩa một response `304` xác thực tất cả.**

### 5.3. Strong và weak ETag khác nhau

```http
ETag: "manual-json-vi-v3"
```

là strong entity tag theo cú pháp. Trong khi:

```http
ETag: W/"manual-json-vi-v3"
```

là weak entity tag. Cả hai có thể dùng cho `If-None-Match` vì field này dùng **weak comparison**, nhưng **cách cache chọn stored responses để cập nhật sau `304`** phải theo quy tắc RFC 9111, không đơn thuần suy từ việc request dùng weak comparison.

**Không bỏ `W/`**, không tự thay chữ hoa/thường trong opaque tag và không biến ETag thành một khóa nhận diện tài nguyên duy nhất trên toàn hệ thống.

### 5.4. 304 không có ETag hoặc không còn stored response

Origin có thể gửi một response `304` hợp lệ mà không chứa ETag trong những ngữ cảnh thích hợp. Tuy nhiên, cache không được **ghép bừa** chỉ dựa vào tên URL. RFC 9111 đặt quy tắc cho trường hợp không có validator để tránh nhầm những stored responses khác nhau.

Nếu ứng dụng chỉ giữ lại mốc ngày `Last-Modified` nhưng đã xóa body khỏi bộ nhớ, thì dù request kèm `If-Modified-Since` có thể nhận `304`, ứng dụng vẫn **không có representation để hiển thị**.

**Giải pháp thông thường:** Gửi lại `GET` không kèm điều kiện cũ để lấy response đầy đủ, hoặc để một HTTP cache thực sự xử lý các quy tắc lựa chọn và tái xác thực. Đừng tạo JSON giả hoặc trộn metadata từ `304` vào một body không liên quan.

## 6. Cần cập nhật những metadata nào?

Response `304` có thể mang một số field cần thiết cho việc tái sử dụng stored response. Những ví dụ điển hình gồm:

| Field | Nếu xuất hiện trong 304 | Vì sao quan trọng |
| --- | --- | --- |
| `Date` | Có thể thay giá trị cũ trong stored metadata | Đánh giá tuổi response, kết hợp với các thông số thời gian |
| `Cache-Control` | Cập nhật chỉ dẫn cache | Ảnh hưởng freshness, điều kiện lưu/tái sử dụng |
| `Expires` | Cập nhật thông tin thời hạn khi áp dụng | Có thể quyết định khi nào response hết fresh |
| `ETag` | Giúp nhận diện và duy trì validator | Xác thực tiếp những lần sau |
| `Last-Modified` | Có thể tiếp tục phản ánh thời điểm sửa đổi | Hỗ trợ điều kiện bằng ngày khi thích hợp |
| `Vary` | Ảnh hưởng quy tắc lựa chọn stored response | Tránh dùng body sai ngôn ngữ/media type/encoding |
| `Content-Location` | Metadata liên quan biểu diễn khi được cung cấp | Không nhầm với `Location` dùng trong redirect |
| `Age` | Là dữ liệu về tuổi response theo ngữ nghĩa cache | Cần tính freshness/age theo quy tắc, không bỏ qua |

**Không phải `304` nào cũng chứa tất cả các field trên.** Khi cập nhật, phải xét field có mặt, các điều kiện cho phép cập nhật và quy tắc cụ thể của cache. Một response 304 không phải bản sao toàn bộ headers của response 200 trước đó.

### 6.1. 304 và Content-Length: một bẫy khi đọc trace

Theo HTTP semantics, `304` **không có response content**, kể cả nếu nó có `Content-Length` hợp lệ theo quy tắc đặc biệt.

Ví dụ:

```http
HTTP/1.1 304 Not Modified
ETag: "manual-json-vi-v3"
Content-Length: 16

```

Trong tình huống được phép, `Content-Length: 16` nêu độ dài content **mà response `200 OK` tương ứng sẽ có**, không yêu cầu client đọc 16 byte sau dòng trống của `304`. Body trên đường truyền của `304` vẫn **không có**.

Do đó:

- **Sai:** chờ 16 byte body mới của `304`, rồi coi connection bị cắt nếu không thấy.
- **Sai:** dùng `Content-Length: 0` để kết luận biểu diễn cũ có 0 byte mà không kiểm tra ngữ nghĩa/status.
- **Đúng:** xác định body length của `304` từ **status code**; áp dụng các quy tắc field và stored response khi cập nhật metadata.

Một stored response `200` cũ vẫn mang **body 16 byte** được lưu. Khi serve lại content, việc tạo response mới phải có framing phù hợp với số byte thực tế sẽ gửi.

### 6.2. Content-Type và Content-Encoding không phải body

Nếu `304` không chứa `Content-Type`, không có nghĩa representation cũ mất media type. Cache có thể giữ metadata cũ theo quy tắc cập nhật.

Nếu response `200` trước đó có `Content-Encoding: gzip`, body được lưu có thể là **representation data đã áp dụng gzip**. Không được tự giải nén rồi vẫn giữ `Content-Encoding: gzip` và `Content-Length` của bản nén, vì điều đó khiến metadata không khớp content được phục vụ.

**Quy tắc nhất quán:** Khi cache phục vụ representation đã lưu, các field mô tả nội dung phải tương thích với **đúng những byte đang gửi**.

## 7. Freshness sau 304: không đơn giản là “đếm lại từ 0”

Một phản hồi `304` có thể cập nhật `Cache-Control: max-age=...`, `Date`, `Expires` hoặc `Age`. Nhưng một cache không được coi “vừa nhận 304” là lý do tự động xóa mọi thông tin tuổi và cho response fresh thêm nguyên thời hạn mới mà không tính toán.

RFC 9111 quy định cách tính **current age** và **freshness lifetime**. Thông tin có thể tham gia gồm:

- `Date` của response.
- `Age` nếu có và dữ liệu liên quan tới tuổi hiện tại.
- Thời điểm cache đã gửi request và nhận response.
- `Cache-Control: max-age`, `s-maxage` hoặc `Expires` theo trường hợp.
- Các quy tắc cache khác, như `no-cache`, `must-revalidate` và các trường hợp chỉ được heuristic freshness.

### 7.1. Ví dụ thay đổi Cache-Control

Trước revalidation:

```http
Cache-Control: public, max-age=60
Date: Tue, 10 Nov 2026 09:00:00 GMT
```

Sau khi `304` tới:

```http
Cache-Control: public, max-age=300
Date: Tue, 10 Nov 2026 09:03:00 GMT
```

Cache có thể cập nhật các fields tương ứng để xác định freshness mới. **Không** giữ đồng thời hai chỉ dẫn `max-age=60` và `max-age=300` như hai giá trị độc lập của cùng directive.

### 7.2. Những chỉ dẫn cache không được làm mất ý nghĩa

| Directive | Điều cần nhớ |
| --- | --- |
| `max-age=N` | Giới hạn freshness theo thời gian, tính với current age |
| `no-cache` | Có thể lưu, nhưng phải xác thực lại trước khi tái sử dụng theo phạm vi chỉ dẫn |
| `no-store` | Cấm lưu response theo quy tắc, không phải “lưu lại rồi kiểm tra sau” |
| `private` | Giới hạn khả năng lưu của shared cache đối với response theo ngữ nghĩa directive |
| `must-revalidate` | Không tự dùng bản stale ngoài điều kiện cho phép chỉ vì muốn tránh mạng |
| `Vary` | Ảnh hưởng việc request nào được phép sử dụng cùng stored response |

**Sai lầm phổ biến:** Coi response `304` như một “vé gia hạn vô điều kiện” cho mọi bản trong cache. Nó chỉ giúp **những stored responses được xác thực đúng** và không vượt qua các ràng buộc cache khác.

## 8. 304 không giống 200 body rỗng hoặc 204 No Content

| Status / tình huống | Có body ở response hiện tại? | Ghép với bản đã lưu như thế nào? |
| --- | --- | --- |
| `304 Not Modified` | **Không có response content** | Xác thực stored response phù hợp và cập nhật metadata theo HTTP caching |
| `200 OK`, `Content-Length: 0` | Có thể có body **0 byte** | Đây là một response `200` mới; không tự dùng body của bản `200` cũ |
| `200 OK`, JSON `[]` | Có **2 byte ASCII** | JSON array rỗng là content mới, không phải `304` |
| `204 No Content` | **Không có content** | Trả kết quả thành công không có response body; không tự coi là revalidation `304` |
| `206 Partial Content` | Có thể có **một phần** representation data | Áp dụng quy tắc range; không tự ghép với cache như `304` |
| `412 Precondition Failed` | Có thể có hoặc không | Precondition thất bại; không phải chỉ thị giữ body cũ như một `304` |

### 8.1. 304 và conditional GET có liên quan thế nào?

`304` được dùng cho **conditional `GET` hoặc `HEAD`**, khi điều kiện phù hợp khiến server không gửi lại representation content.

Client có thể dùng:

```http
If-None-Match: "manual-json-vi-v3"
```

hoặc:

```http
If-Modified-Since: Tue, 10 Nov 2026 08:55:00 GMT
```

`If-None-Match` có ưu tiên cao hơn `If-Modified-Since` nếu cả hai được gửi. `If-None-Match` dùng weak comparison của ETag, còn `If-Modified-Since` đánh giá điều kiện theo mốc sửa đổi của selected representation.

**Cả hai không đảm bảo luôn có `304`.** Nếu biểu diễn đã thay đổi, điều kiện không có hiệu lực, hoặc request không phù hợp với precondition, server có thể trả status khác theo HTTP semantics.

## 9. Cache trung gian có thể phục vụ 200 sau khi nhận 304

Đừng nhầm status của **giao dịch origin–cache** với status của **giao dịch cache–client**.

Ví dụ: Client gửi một `GET` thông thường đến reverse proxy. Proxy có stored response nhưng cần revalidate. Proxy gửi một conditional `GET` đến origin:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Shared cache / proxy
    participant O as Origin
    C->>P: GET /manual
    Note over P: Có 200 + JSON đã lưu nhưng cần revalidate
    P->>O: GET /manual + If-None-Match "v3"
    O-->>P: 304 + metadata, không có body
    Note over P: Chọn đúng stored response, cập nhật fields
    P-->>C: 200 + JSON body đã lưu (nếu được phép)
```

Ở đây, origin thật sự chỉ chuyển `304` và metadata, nhưng client có thể nhận **`200 OK` với body** do cache đã phục vụ response được xác thực. Nếu client **tự gửi một conditional request** tới proxy, proxy còn phải xét điều kiện của client và có thể trả `304` khi phù hợp.

**Không thể suy chỉ từ DevTools hoặc log của một chặng rằng mọi chặng đều cùng status.** Hãy xác định rõ **ai gửi request, ai gửi response và cache đang đứng ở đâu**.

## 10. Quy trình triển khai an toàn khi nhận 304

Một thuật toán đọc để thiết kế cache:

```text
1. Nhận 304 từ origin cho conditional GET/HEAD.
2. Xác định ngữ cảnh request và tập stored responses có thể liên quan.
3. Chọn stored response được xác thực theo quy tắc validator của RFC 9111.
4. Nếu không có stored response hợp lệ: KHÔNG ghép body tùy ý.
5. Nếu tìm được: cập nhật các response header fields theo quy tắc RFC 9111.
6. KHÔNG thay representation body bằng body rỗng của 304.
7. Tính lại Age, freshness và xét Vary/các điều kiện lưu, dùng lại.
8. Đáp ứng request của client với status, fields và content phù hợp.
```

### 10.1. Pseudocode ngắn

```text
stored = findMatchingStoredResponse(
    request.uri, request.method, request.selectionFields, response304
)

if stored == null:
    doNotCombine304WithArbitraryBody()
    fetchFullRepresentationIfNeeded()
else:
    updatedHeaders = updateStoredHeadersPerRFC9111(
        stored.headers, response304.headers
    )
    updated = StoredResponse(
        status = stored.status,
        headers = updatedHeaders,
        body = stored.body,
        cacheTiming = recomputeTiming(...)
    )
    serveIfEligible(updated, clientRequest)
```

**Pseudocode không phải một thuật toán cache chuẩn đầy đủ.** Các hàm đại diện cho nhiều quy tắc của RFC 9111, bao gồm việc lựa chọn stored response, age/freshness, kết hợp field và điều kiện cache khác.

### 10.2. Điểm cần đặc biệt lưu ý trong ứng dụng thực tế

- **Phân biệt URL và selected representation:** không gộp bản `vi` với bản `en`.
- **Đừng thay body:** `304` không cung cấp content mới.
- **Không đảo ngược Content-Encoding:** body gzip phải đi kèm metadata mô tả đúng bytes đã lưu.
- **Không coi ETag là thông tin xác thực:** quyền truy cập vẫn được kiểm tra theo hệ thống bảo mật.
- **Không bỏ qua cache directives:** nếu `no-store` hoặc restriction khác không cho lưu/tái sử dụng, không cố “merge để dùng tạm”.
- **Không dùng lại bản chưa hoàn chỉnh:** response `200` bị ngắt truyền hoặc thiếu byte body không tự trở thành representation đầy đủ chỉ vì nhận được `304`.

## 11. Ví dụ Java 11+: giữ body, cập nhật metadata từ 304

Ví dụ dưới đây là **demo với một URI và một biến thể duy nhất**: `GET` lấy JSON, lưu body cùng một số fields, rồi gửi revalidation bằng ETag. Khi server trả `304`, chương trình **không thay `body`** mà chỉ cập nhật những metadata hiển thị.

Code **không triển khai đầy đủ HTTP cache RFC 9111** (không có selection theo `Vary`, Age, tất cả validators, authorization, concurrency hay chính sách lưu).

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class Merge304Example {

    static final class Stored {
        final byte[] body;
        String etag;
        String date;
        String cacheControl;
        String contentType;

        Stored(HttpResponse<byte[]> response) {
            this.body = response.body().clone();
            this.etag = response.headers().firstValue("ETag").orElse(null);
            this.date = response.headers().firstValue("Date").orElse(null);
            this.cacheControl = response.headers()
                    .firstValue("Cache-Control").orElse(null);
            this.contentType = response.headers()
                    .firstValue("Content-Type").orElse(null);
        }

        void mergeForDemonstration(HttpResponse<byte[]> response304) {
            if (response304.statusCode() != 304) {
                throw new IllegalArgumentException("Not a 304");
            }

            // Chi cap nhat field thuc su co trong 304.
            // KHONG gan body = response304.body()!
            response304.headers().firstValue("Date")
                    .ifPresent(value -> date = value);
            response304.headers().firstValue("Cache-Control")
                    .ifPresent(value -> cacheControl = value);
            response304.headers().firstValue("ETag")
                    .ifPresent(value -> etag = value);
            response304.headers().firstValue("Content-Type")
                    .ifPresent(value -> contentType = value);
        }
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient(); // Java 11+
        URI uri = URI.create("http://localhost:8080/manual");

        HttpRequest initialRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("Accept-Language", "vi")
                .GET()
                .build();

        HttpResponse<byte[]> initial = client.send(
                initialRequest, HttpResponse.BodyHandlers.ofByteArray());
        if (initial.statusCode() != 200) {
            System.out.println("HTTP " + initial.statusCode());
            return;
        }

        Stored stored = new Stored(initial);
        if (stored.etag == null) {
            System.out.println("Server khong cung cap ETag.");
            return;
        }

        HttpRequest conditionalRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("Accept-Language", "vi")
                .header("If-None-Match", stored.etag)
                .GET()
                .build();
        HttpResponse<byte[]> checked = client.send(
                conditionalRequest, HttpResponse.BodyHandlers.ofByteArray());

        if (checked.statusCode() == 304) {
            // Demo gia dinh ETag chon dung mot stored response.
            stored.mergeForDemonstration(checked);
            System.out.println("Date da cap nhat: " + stored.date);
            System.out.println("Cache-Control: " + stored.cacheControl);
            System.out.println("Body da luu: "
                    + new String(stored.body, StandardCharsets.UTF_8));
        } else if (checked.statusCode() == 200) {
            stored = new Stored(checked);
            System.out.println("Body moi: "
                    + new String(stored.body, StandardCharsets.UTF_8));
        } else {
            System.out.println("HTTP " + checked.statusCode());
        }
    }
}
```

**Giới hạn học thuật quan trọng:** `mergeForDemonstration` chỉ minh họa nguyên lý **field mới cập nhật, body cũ giữ nguyên**. Nó không kiểm tra đầy đủ việc 304 khớp stored response, không xử lý toàn bộ field values/multiple values, `Vary`, age/freshness, phân loại các chỉ dẫn `private`/`no-store`, hay quy tắc cập nhật chi tiết trong RFC 9111. Không nên lấy class này làm HTTP cache production.

## 12. Thực hành quan sát bằng curl

Cần một origin thử nghiệm hỗ trợ `ETag` và revalidation ở `http://localhost:8080/manual`. Ví dụ:

```bash
# Gọi GET lần đầu để quan sát ETag, body và Cache-Control
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  http://localhost:8080/manual

# Revalidate bằng ETag thực tế server đã gửi
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "manual-json-vi-v3"' \
  http://localhost:8080/manual
```

Khi nhìn output:

1. Lần đầu có thể trả `200`, fields và JSON body.
2. Lần hai có thể trả `304` **không body** nếu ETag tương ứng vẫn phù hợp.
3. Dùng `curl -i` để nhìn response headers và `-v` để quan sát request.
4. Phải thay ETag mẫu bằng giá trị do server thật sự cung cấp; không bịa ETag và mong `304`.
5. Hai lệnh này **không tự tạo bộ cache cho ứng dụng**; để thấy kết hợp metadata/body, cần một HTTP cache hoặc code minh họa có khả năng lưu stored response.

Nếu chạy trên PowerShell, dùng `curl.exe` và điều chỉnh dấu nháy theo shell. Với trace có cookie, `Authorization` hoặc token, cần xóa thông tin nhạy cảm trước khi chia sẻ.

## 13. Cùng ngữ nghĩa trên HTTP/1.1, HTTP/2 và HTTP/3

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Request `GET` | Request line `GET /manual HTTP/1.1` | `:method: GET` và các pseudo-header | Pseudo-header tương tự |
| Validator | Dòng `If-None-Match: ...` với CRLF | Field trong HEADERS block, nén HPACK | Field trong HEADERS block, nén QPACK |
| Response status | `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| Response content của 304 | **Không có** | **Không có** | **Không có** |
| Content của stored response | Byte body theo framing HTTP/1.1 | DATA frames khi bản 200 được gửi | DATA frames trên QUIC stream khi bản 200 được gửi |
| Cache merge | Ngữ nghĩa theo RFC 9111 | **Không đổi** | **Không đổi** |

HTTP/1.1 dùng các dòng `CRLF`, `Content-Length` hoặc transfer coding như chunked trong những trường hợp thích hợp. HTTP/2 và HTTP/3 dùng HEADERS/DATA frames và streams thay cho cấu trúc raw text HTTP/1.1. **Không được xem một response `304` của HTTP/2/3 là có content chỉ vì một stream vừa được đóng**.

Khi có CDN/proxy chuyển HTTP/3 từ client sang HTTP/2 hoặc HTTP/1.1 ở phía origin, cache có thể nằm tại một chặng trung gian. Vì vậy trạng thái `304` và response `200` có body sau cache có thể được quan sát ở những chặng khác nhau.

## 14. Lỗi thường gặp khi ghép 304 và stored response

| Triệu chứng | Sai lầm thường gặp | Cách xử lý đúng |
| --- | --- | --- |
| Ứng dụng hiển thị rỗng sau 304 | Thay stored body bằng body của 304 | **Giữ representation data** từ stored response hợp lệ |
| Cache giữ `max-age=60` dù 304 có `max-age=300` | Không cập nhật stored metadata | Áp dụng quy tắc cập nhật header fields |
| Cache giữ cả hai `max-age` | Nối trường cũ/mới mà không phân biệt | Thay giá trị field phù hợp theo chuẩn |
| JSON tiếng Anh xuất hiện sau revalidation của bản Việt | Chọn stored response chỉ theo URL | Xét `Vary` và selected representation |
| Trả 200 từ cache nhưng không có body | Chỉ lưu ETag mà không lưu representation | Lấy full response hoặc dùng HTTP cache phù hợp |
| Nhận 304 có `Content-Length: 16` rồi chờ 16 byte | Nhầm body length của 304 | Status 304 quy định **không có content** |
| Client nhận 200 dù proxy nhận 304 | Nhầm hai chặng HTTP | Proxy có thể phục vụ stored 200 đã được kiểm chứng |
| Cache dùng response cũ dù có `no-store` | Bỏ qua restriction của cache | Tôn trọng cache directives |
| Response 304 không có validator, có nhiều bản lưu | Ghép bừa với bản “gần nhất” | Áp dụng quy tắc xác định stored response của RFC 9111 |
| Dùng byte body gzip nhưng báo Content-Encoding identity | Metadata không khớp dữ liệu được lưu | Giữ consistent representation metadata và body |
| Tưởng vừa nhận 304 là Age = 0 | Bỏ qua các thông số tuổi HTTP cache | Tính freshness/age theo RFC 9111 |
| Stored 200 bị cắt truyền nhưng vẫn dùng sau 304 | Xem 304 như cơ chế “chữa” content thiếu byte | Không thay thế kiểm tra message completeness |

**Quy trình chẩn đoán:** (1) xem request URI/method và các field lựa chọn; (2) kiểm tra ETag/Last-Modified từ stored response; (3) xác định `304` do origin hay cache gửi; (4) chọn đúng stored response; (5) kiểm tra metadata nào cập nhật; (6) xác nhận body cũ được giữ; (7) tính lại freshness và xét hạn chế cache; (8) kiểm tra status và content thực tế phục vụ client.

## 15. Bài tập tự kiểm tra có đáp án

**Câu 1.** Vì sao `304 Not Modified` không mang JSON body nhưng ứng dụng vẫn có thể hiển thị JSON?

**Đáp án:** Vì client/cache **đã lưu representation body** từ response trước. `304` xác thực bản đó và có thể cập nhật metadata; nội dung ứng dụng được lấy từ **stored response phù hợp**.

**Câu 2.** Cache có `200` với `Content-Length: 16` và body `{"title":"HTTP"}`. 304 chỉ trả `Date` và `Cache-Control` mới. Body sau khi ghép là gì?

**Đáp án:** Vẫn là **16 byte** `{"title":"HTTP"}`; thay đổi metadata thích hợp, **không xóa body**.

**Câu 3.** Stored response có `Cache-Control: max-age=60`, response `304` có `max-age=300`. Cache nên giữ đồng thời cả hai chỉ dẫn?

**Đáp án:** **Không.** Cache phải cập nhật các stored header fields theo RFC 9111; không nối bừa hai `max-age` vào cùng một chính sách.

**Câu 4.** Có hai biến thể của `/manual`: JSON tiếng Việt và HTML tiếng Anh. 304 xác thực ETag JSON tiếng Việt. Có thể cập nhật bản HTML tiếng Anh theo cùng 304 không?

**Đáp án:** **Không tự động.** Cache phải chọn stored responses theo validator và các quy tắc lựa chọn, trong đó có `Vary`; không ghép chỉ dựa vào URI giống nhau.

**Câu 5.** `304` có `Content-Length: 16` thì phải đọc thêm bao nhiêu byte response body?

**Đáp án:** **0 byte.** Field đó trong 304, khi được phép, mô tả độ dài của response `200 GET` tương ứng, không phải body hiện tại.

**Câu 6.** Client giữ ETag nhưng đã xóa body. Origin trả `304`. Client có thể khôi phục JSON từ 304 không?

**Đáp án:** Không. Cần một stored response phù hợp có content hoặc gửi `GET` không điều kiện để lấy full representation.

**Câu 7.** Response 304 có `Date` mới. Có được tự đặt mọi stored response thành Age = 0 không?

**Đáp án:** Không. Cần tính current age và freshness theo quy tắc HTTP caching; nhận `304` không phải lý do bỏ qua Age hay thông tin thời gian khác.

**Câu 8.** Client gửi `GET` thường đến proxy, proxy revalidate origin và nhận `304`. Client có thể nhận status nào?

**Đáp án:** Có thể nhận **`200 OK` với content đã cache** sau khi proxy ghép metadata; client không nhất thiết nhìn thấy `304` trên chặng proxy–origin.

**Câu 9.** `Vary: Accept-Language` có ảnh hưởng gì tới việc ghép metadata?

**Đáp án:** Nó giúp xác định request nào phù hợp với một stored response. Cache không được dùng bản tiếng Anh cho request tiếng Việt nếu điều kiện lựa chọn không thỏa mãn.

**Câu 10.** `304` có strong ETag `"v3"`, nhưng cache chỉ có bản gắn `"v4"`. Có thể ghép metadata vào bản `v4`?

**Đáp án:** **Không.** Không có stored response được xác định đúng bằng validator phù hợp thì không được cập nhật một body bất kỳ.

**Câu 11.** `304` có thể làm thay đổi `Content-Type` hoặc `Vary` của stored response không?

**Đáp án:** Các header fields có thể được cập nhật theo quy tắc HTTP caching khi 304 mang giá trị mới; nhưng phải giữ sự nhất quán của **representation body đã lưu** và các điều kiện lựa chọn response.

**Câu 12.** `200` với body 0 byte có được coi giống `304` với body không tồn tại không?

**Đáp án:** Không. `200` là response thông thường (có thể có content dài 0); `304` xác thực representation đã lưu và **không có response content**.

**Câu 13.** Nếu body đã lưu là gzip và cache trả lại body đó, có được bỏ `Content-Encoding: gzip` mà không giải nén không?

**Đáp án:** Không. Metadata phải tương ứng với **byte representation đang phục vụ**. Muốn thay encoding phải chuyển đổi nội dung và metadata phù hợp.

**Câu 14.** Phép so ETag ở `If-None-Match` có phải luôn là strong comparison không?

**Đáp án:** Không. `If-None-Match` dùng **weak comparison**. Nhưng việc **chọn stored response để cập nhật sau `304`** vẫn phải tuân theo thuật toán RFC 9111, không phải cứ cùng URL thì ghép.

## Ghi nhớ

- Response **`304 Not Modified` không có body**. Việc tái sử dụng content phải dựa vào **stored response phù hợp** đã có trong cache.
- Ghép 304 có **hai nhiệm vụ độc lập**: **chọn đúng stored response** rồi **cập nhật metadata** theo RFC 9111, trong khi **giữ representation body đã lưu**.
- Những response fields như `Date`, `Cache-Control`, `ETag` và `Vary` có thể ảnh hưởng đến freshness, validator hoặc khả năng dùng lại stored response; không nối field một cách tùy tiện.
- **`Content-Length` trong 304 không có nghĩa 304 gửi body**. Không tự thay body cũ bằng chuỗi rỗng, cũng không dùng body từ một biến thể khác.
- **`Vary`, selected representation, Age và cache directives** vẫn phải được xét sau khi revalidation. `304` không tự làm mọi bản trong cache fresh.
- Proxy có thể nhận **`304` từ origin** nhưng gửi **`200` với body đã lưu** tới client; hãy phân biệt chặng HTTP khi phân tích trace.
- HTTP/1.1, HTTP/2 và HTTP/3 có cách framing khác nhau nhưng **ngữ nghĩa 304 và quy tắc HTTP caching không đổi**.

### Tài liệu chuẩn

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): §3 về lưu/đánh giá response và cập nhật header fields; §4.2 về freshness; §4.3 về validation, đặc biệt **§4.3.4 Updating Stored Responses upon Validation**.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `304 Not Modified`, `ETag`, `If-None-Match`, `If-Modified-Since` và các điều kiện request.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, `Content-Length` và phân định response body.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn HTTP message bằng HEADERS/DATA frames và streams.
