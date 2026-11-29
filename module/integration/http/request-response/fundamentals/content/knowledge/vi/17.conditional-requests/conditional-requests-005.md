# If-Modified-Since và quan hệ với phản hồi 304

Giả sử một ứng dụng đã tải tài liệu từ `GET /guides/http`. Khi người dùng mở lại trang sau vài phút, tài liệu trên server có thể vẫn giống như lúc trước. Nếu server gửi lại toàn bộ JSON, HTML hoặc file mỗi lần, hệ thống sẽ tiêu tốn băng thông và thời gian không cần thiết. HTTP hỗ trợ **yêu cầu có điều kiện (conditional request)**: client gửi `If-Modified-Since` để hỏi xem **biểu diễn được chọn đã sửa đổi sau một mốc thời gian hay chưa**.

Nếu biểu diễn không thay đổi sau mốc đó và những điều kiện của giao thức được đáp ứng, server có thể trả **`304 Not Modified`**, tức **không gửi lại response content**. Client/cache dùng representation đã lưu phù hợp và cập nhật metadata nếu cần. Nếu biểu diễn đã thay đổi, request thường nhận **`200 OK` với representation mới**.

Đây là một phần quan trọng của hành trình HTTP request–response: URL xác định tài nguyên, method quyết định thao tác, các header fields mang điều kiện và metadata, status code phản ánh kết quả, còn quy tắc body/framing cho biết dữ liệu nào thực sự được truyền. Bài học sẽ phân tích toàn bộ quy trình ấy qua HTTP/1.1 và đối chiếu với HTTP/2–HTTP/3.

**Sau bài này, bạn sẽ:**

1. Hiểu `Last-Modified` và `If-Modified-Since` khác vai trò như thế nào.
2. Đọc được luồng `GET → 200 → GET có điều kiện → 304/200`.
3. Biết vì sao `304` **không có body**, không đồng nghĩa với tài nguyên rỗng.
4. Áp dụng quy tắc so sánh **“đã sửa đổi sau mốc thời gian?”**, phân biệt với `If-Unmodified-Since`.
5. Hiểu ưu tiên `If-None-Match`, hạn chế độ chính xác một giây, `Vary` và cache freshness.
6. Thực hành với lệnh `curl`, Java HttpClient và các bài tập đọc HTTP trace.

## 1. Hai field khác nhau: Last-Modified và If-Modified-Since

**`Last-Modified`** là một **response field** do server cung cấp, chỉ thời điểm origin server tin rằng **selected representation** đã được sửa đổi lần cuối. **`If-Modified-Since`** là một **request field**: client gửi mốc thời gian để yêu cầu server đánh giá điều kiện trước khi gửi representation.

| Field | Chiều truyền | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- | --- |
| `Last-Modified` | Server → client | Biểu diễn được chọn sửa đổi lần cuối khi nào? | `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT` |
| `If-Modified-Since` | Client → server | Biểu diễn đã được sửa **sau** mốc này chưa? | `If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT` |
| `Date` | Thường server → client | Thông điệp HTTP được phát sinh lúc nào? | `Date: Tue, 10 Nov 2026 09:05:00 GMT` |
| `ETag` | Server → client | Entity tag để kiểm chứng biểu diễn | `ETag: "guide-v3"` |
| `If-None-Match` | Client → server | Selected representation có **không khớp** các entity tag đã biết không? | `If-None-Match: "guide-v3"` |

Một tài nguyên có thể được sửa lúc **09:00** nhưng được trả cho client lúc **09:05**. Bởi vậy, `Last-Modified` **không** phải `Date` và cũng **không** phải thời gian hết hạn của cache.

### 1.1. Mốc ngày thuộc biểu diễn nào?

Một URI có thể có nhiều biểu diễn: JSON hay HTML, tiếng Việt hay tiếng Anh, nén hoặc không nén. Server chọn một representation dựa trên ngữ nghĩa request và content negotiation. Validator thời gian được hiểu trong **ngữ cảnh selected representation**, không phải một thời gian toàn cục có thể áp dụng bừa cho mọi URI hoặc mọi biến thể.

Ví dụ:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept-Language: vi
Accept: application/json

```

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

Content JSON có **16 byte ASCII**. `Vary` thông báo rằng việc lựa chọn response liên quan tới các request fields `Accept` và `Accept-Language`. Cache phải xét các thông tin đó trước khi dùng lại biểu diễn đã lưu.

## 2. Quy trình đầy đủ: GET đầu tiên, kiểm chứng lại, nhận 304 hoặc 200

Hãy theo dõi một tài liệu tại `https://docs.example.test/guides/http`. Trong ví dụ, origin hỗ trợ kiểm chứng dựa trên thời gian.

### 2.1. Lần tải đầu: 200 OK mang representation và thời điểm sửa đổi

**Request ban đầu:**

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json

```

**Response ban đầu:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
Content-Length: 16

{"title":"HTTP"}
```

Nếu quy tắc lưu cache cho phép, client/cache giữ **representation data** `{"title":"HTTP"}` cùng các response fields, đặc biệt là `Last-Modified`. `Cache-Control: max-age=60` là thông tin về **freshness**; nó khác câu hỏi biểu diễn đã sửa đổi chưa.

### 2.2. Khi cần revalidate: gửi GET kèm If-Modified-Since

Giả sử sau đó cache phải xác thực lại bản đã lưu:

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

Client gửi **nguyên mốc HTTP-date** đã nhận, không tự thay bằng giờ hiện tại trên thiết bị. Câu hỏi gửi tới server là: “Biểu diễn sẽ được chọn cho request này đã sửa **sau 09:00:00 GMT** chưa?”

### 2.3. Nhánh A: chưa sửa sau mốc — 304 Not Modified

Nếu Last-Modified của selected representation hiện tại **sớm hơn hoặc bằng mốc yêu cầu**, việc kiểm chứng thường dẫn đến:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:07:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Cache-Control: max-age=60

```

**Response này hoàn chỉnh ngay sau dòng trống kết thúc header. Không có JSON body.**

Điều mà `304` cho biết:

- Server **không truyền lại representation content** vì điều kiện kiểm chứng có hiệu lực.
- Client/cache cần tìm **bản đã lưu phù hợp** để tiếp tục cung cấp dữ liệu ứng dụng.
- Metadata từ response `304` có thể được dùng để cập nhật stored response theo quy tắc HTTP caching.
- Response `304` **không có nghĩa tài nguyên dài 0 byte**, không có nghĩa JSON là `null` hay `[]`.

### 2.4. Nhánh B: đã sửa sau mốc — gửi representation mới

Nếu nội dung sửa lúc **09:06:00 GMT**, server có thể trả:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:07:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:06:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
Content-Length: 19

{"title":"HTTP v2"}
```

Body mới dài **19 byte ASCII**; client/cache có thể cập nhật representation và thời gian sửa đổi đã lưu nếu việc lưu được phép.

**Không suy ra rằng điều kiện không thỏa thì chắc chắn phải nhận `200`.** Nếu tài nguyên đã bị xóa, request không được phép truy cập hoặc có sự cố, server vẫn có thể trả một status khác theo ngữ nghĩa HTTP. Ví dụ `200` chỉ minh họa trường hợp vẫn có representation mới để gửi.

### 2.5. Sơ đồ của một vòng revalidation

```mermaid
sequenceDiagram
    participant C as Client / Cache
    participant S as Origin server
    C->>S: GET /guides/http
    S-->>C: 200 + Last-Modified 09:00 + JSON
    Note over C: Lưu body và validator nếu được phép
    C->>S: GET + If-Modified-Since 09:00
    alt Chưa sửa sau mốc
        S-->>C: 304 + metadata, không có body
        Note over C: Dùng bản phù hợp đã lưu
    else Đã sửa sau mốc
        S-->>C: 200 + Last-Modified mới + JSON mới
    end
```

## 3. Điều kiện được đánh giá theo thời điểm nào?

Ở mức khái niệm, với một selected representation có thông tin sửa đổi đáng tin cậy:

- **Last-Modified sau `If-Modified-Since`:** điều kiện “đã được sửa sau mốc” là **đúng**; server tiếp tục xử lý request thông thường, chẳng hạn trả `200` kèm content mới.
- **Last-Modified bằng hoặc trước `If-Modified-Since`:** biểu diễn **không được xem là đã sửa sau mốc đó**; một `GET`/`HEAD` có điều kiện thích hợp có thể được đáp bằng `304`.

| Last-Modified hiện tại | If-Modified-Since do client gửi | Đã sửa sau mốc? | Kết quả `GET` thường gặp |
| --- | --- | --- | --- |
| `09:00:00 GMT` | `09:00:00 GMT` | Không | `304` |
| `08:59:00 GMT` | `09:00:00 GMT` | Không | `304` |
| `09:01:00 GMT` | `09:00:00 GMT` | Có | `200` với biểu diễn mới |
| `09:00:01 GMT` | `09:00:00 GMT` | Có | `200` với biểu diễn mới |

Bảng trên giả định **`GET` hợp lệ, representation có Last-Modified được đánh giá, các precondition khác không chi phối và response nếu không có điều kiện là `200`**. RFC 9110 quy định thứ tự đánh giá precondition và các trường hợp phải bỏ qua field; không được áp dụng bảng như một quy tắc để ép mọi response thành `304`.

### 3.1. Vì sao “sau” khác “sau hoặc bằng”?

Nếu tài liệu được sửa lúc `09:00:00` và client đã có bản tại mốc `09:00:00`, gửi `If-Modified-Since: ... 09:00:00 GMT` nghĩa là **hỏi xem có sửa đổi xảy ra sau mốc**. Nếu mốc hiện tại bằng đúng giá trị ấy, về nguyên tắc server không cần gửi lại content.

Nếu viết logic so sánh ngày như `>=` thay cho `>` ở tình huống đơn giản này, server có thể gửi `200` và body dù không có thay đổi sau mốc. Tuy nhiên, việc triển khai HTTP thực tế phải xét thêm **độ tin cậy của Last-Modified**, các precondition khác và quy tắc chuẩn.

### 3.2. Nếu không có Last-Modified hoặc không xác định được thời điểm?

Không được tự trả `304` chỉ vì request có `If-Modified-Since`. Khi server **không có cơ sở thích hợp để đánh giá điều kiện thời gian**, nó cần xử lý request theo ngữ nghĩa thông thường thay vì khẳng định không có thay đổi.

Tương tự, `If-Modified-Since` **không phải** một lệnh “chỉ lấy phiên bản tài nguyên ở thời điểm đó”. Nó là **điều kiện đối với selected representation hiện tại**, không phải API truy vấn lịch sử.

## 4. HTTP-date: định dạng hợp lệ và giới hạn chính xác một giây

Giá trị của `If-Modified-Since` phải là **HTTP-date**. Bên gửi tạo giá trị theo dạng **IMF-fixdate**:

```http
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Thứ viết tắt | `Tue` | Thứ Ba |
| Ngày/tháng/năm | `10 Nov 2026` | Ngày dương lịch |
| Giờ/phút/giây | `09:00:00` | Thời gian với **độ phân giải giây** |
| Múi giờ | `GMT` | Dạng thời gian bắt buộc trong định dạng bên gửi |

Không gửi tùy ý chuỗi `2026-11-10T09:00:00+07:00` thay cho IMF-fixdate, dù đó là một thời điểm theo ISO 8601. Không gửi `yesterday`, `now`, số Unix epoch hoặc giờ địa phương không được mã hóa đúng thành HTTP-date.

### 4.1. Hạn chế trong cùng một giây

Giả sử cơ sở dữ liệu ghi hai phiên bản:

```text
09:00:00.120 GMT  Lưu bản v1
09:00:00.780 GMT  Lưu bản v2
```

Hai sự kiện khác nhau chỉ **660 mili giây** nhưng cả hai có thể xuất hiện với cùng:

```http
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
```

Client đã giữ bản v1 và gửi `If-Modified-Since` ứng với `09:00:00 GMT`. Nếu origin chỉ dựa vào timestamp bị làm tròn đến giây, nó có nguy cơ **không phát hiện v2** và trả `304` dù dữ liệu ứng dụng đã đổi.

**Do đó, Last-Modified không phải bộ đếm phiên bản tuyệt đối.** Với API có cập nhật thường xuyên, một **strong ETag** được server quản lý đúng thường giúp phân biệt phiên bản chính xác hơn.

### 4.2. Sai lệch đồng hồ và mốc thời gian tương lai

Trong hệ thống nhiều node, đồng hồ máy tạo nội dung, máy tạo response và cache có thể lệch nhau. Một timestamp trong tương lai hoặc timestamp không đáng tin không phải cơ sở để khẳng định representation chưa đổi.

**Cách xử lý thực hành:** Client nên lấy mốc `Last-Modified` **do server trả** và gửi lại nguyên vẹn, thay vì tạo `If-Modified-Since` bằng giờ trên máy client. Origin cần quản lý metadata thời gian nhất quán và đánh giá precondition theo RFC 9110.

Một HTTP-date sớm hơn hiện tại rất lâu **không tự bảo đảm** dữ liệu không đổi hay validator luôn đủ mạnh. HTTP còn có quy tắc cụ thể về mức độ mạnh/yếu của validator thời gian, nhất là khi dùng nó cho byte range.

## 5. Khi nào If-Modified-Since phải bị bỏ qua?

Một field hiện diện trong request không có nghĩa server phải dùng nó. Các trường hợp quan trọng trong RFC 9110:

| Trường hợp | Cách xử lý đúng | Vì sao? |
| --- | --- | --- |
| Method là `GET` | Có thể đánh giá field nếu hợp lệ và áp dụng được | Đây là phương thức đọc có thể nhận `304` |
| Method là `HEAD` | Có thể đánh giá field nếu hợp lệ và áp dụng được | `HEAD` có ngữ nghĩa kiểm chứng tương tự nhưng không có response content |
| Method là `POST`, `PUT` hoặc `DELETE` | **Bỏ qua `If-Modified-Since`** | Field được định nghĩa cho `GET`/`HEAD` |
| Request có cả `If-None-Match` và `If-Modified-Since` | **Bỏ qua `If-Modified-Since`** | ETag condition có mức ưu tiên cao hơn |
| Giá trị không phải HTTP-date hợp lệ | **Bỏ qua field** | Không có điều kiện ngày hợp lệ để đánh giá |
| Request vốn không thể nhận response `200` thích hợp khi bỏ điều kiện | Không tự ép thành `304` | Precondition phải được đánh giá theo thứ tự và quy tắc của RFC |

### 5.1. Field không hợp lệ không phải lời hứa trả 400 trong mọi trường hợp

Ví dụ request:

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
If-Modified-Since: yesterday

```

`yesterday` không phải HTTP-date hợp lệ. Với `If-Modified-Since`, quy tắc là **bỏ qua giá trị không hợp lệ**, không phải mặc định trả `304`, và cũng không có quy tắc chung bắt buộc trả `400` riêng vì field này.

### 5.2. POST kèm If-Modified-Since không biến thành conditional GET

```http
POST /jobs HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Length: 0

```

`POST` vẫn là `POST`. Server **bỏ qua** `If-Modified-Since` khi đánh giá precondition và xử lý method theo ngữ nghĩa của endpoint. Nếu muốn bảo vệ thao tác ghi dựa trên một phiên bản đã biết, hãy xem **`If-Match`** với strong ETag hoặc **`If-Unmodified-Since`** theo trường hợp áp dụng; không dùng `If-Modified-Since` để thay thế.

## 6. Ưu tiên If-None-Match khi có cả ETag và thời gian

Origin thường trả cả hai validator:

```http
HTTP/1.1 200 OK
ETag: "guide-v8"
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 16

{"title":"HTTP"}
```

Client/cache có thể gửi:

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
If-None-Match: "guide-v8"
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

**Quy tắc bắt buộc:** Khi request đã có **`If-None-Match`**, bên nhận **phải bỏ qua `If-Modified-Since`**. Không được so sánh cả hai rồi tự chọn bất kỳ kết quả nào dễ dùng.

Sự ưu tiên này đặc biệt quan trọng khi dữ liệu sửa **nhiều lần trong một giây**: timestamp có thể trùng dù representation đã thay đổi, trong khi một ETag được quản lý đúng có thể phân biệt phiên bản.

| Tình huống | Điều kiện thực sự có hiệu lực | Kết quả thường thấy trên `GET` |
| --- | --- | --- |
| Chỉ có `If-Modified-Since` | So ngày nếu điều kiện hợp lệ | `304` hoặc response thông thường |
| Chỉ có `If-None-Match` | So ETag theo **weak comparison** | `304` nếu selected representation khớp |
| Có cả hai | **`If-None-Match`** | Ngày bị bỏ qua |
| `If-None-Match` không khớp, ngày tình cờ bằng | **Không dùng kết quả ngày** | Xử lý `GET` thông thường; có thể `200` |

### 6.1. Vì sao If-None-Match dùng weak comparison?

`If-None-Match` hỗ trợ kiểm chứng xem một selected representation còn đủ tương đương để dùng bản lưu hay không. Nó dùng **weak comparison**:

```text
ETag hiện tại "v8"    so với If-None-Match "v8"     → khớp
ETag hiện tại W/"v8"  so với If-None-Match "v8"     → khớp
ETag hiện tại "v9"    so với If-None-Match "v8"     → không khớp
```

Phần opaque tag vẫn **phân biệt hoa/thường**. Một weak tag `W/"v8"` có thể phù hợp cho cache validation, nhưng không tự đủ để chống cập nhật mất dữ liệu bằng `If-Match`, vốn dùng **strong comparison**.

## 7. 304 không có body: xử lý response và cập nhật cache

Response `304 Not Modified` là **kết quả của conditional `GET`/`HEAD`**, không phải một representation mới dài 0 byte. Nó có thể mang các HTTP fields giúp cache cập nhật stored response.

### 7.1. Những điều không được làm

- **Không parse JSON trong `304`.** Không có byte body để parse thành `{}`, `[]` hay `null`.
- **Không xóa body đã lưu** chỉ vì response `304` không mang content.
- **Không dùng bản lưu bất kỳ cùng URL** nếu request khác biến thể theo `Vary`.
- **Không bỏ qua metadata mới** trong `304`; quy tắc RFC 9111 quyết định cách cập nhật.
- **Không coi `304` là lỗi transport** chỉ vì công cụ không hiển thị content.

Ví dụ, cache đã có representation cũ với `Cache-Control: max-age=60` và nhận:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:07:00 GMT
Cache-Control: max-age=120
ETag: "guide-v8"

```

Cache có thể cập nhật các metadata thích hợp của stored response, rồi tái sử dụng nội dung cũ nếu vẫn đáp ứng điều kiện. `max-age=120` ở ví dụ **không có nghĩa** representation body được gửi kèm `304`.

### 7.2. Nếu client chỉ giữ ngày mà không có body?

Giả sử ứng dụng lưu chuỗi `Tue, 10 Nov 2026 09:00:00 GMT` nhưng đã xóa JSON. Gửi conditional `GET` vẫn có thể nhận `304` khi điều kiện phù hợp, song ứng dụng **không có representation data để dùng lại**.

Trong tình huống đó, hãy gửi lại `GET` **không mang điều kiện kiểm chứng cũ** để lấy body đầy đủ, hoặc giao việc xử lý cho cache HTTP đúng chuẩn. **Không tự chế JSON** từ một response `304`.

### 7.3. Cache freshness không đồng nhất với Last-Modified

| Field hoặc khái niệm | Vai trò |
| --- | --- |
| `Cache-Control: max-age=60` | Freshness lifetime theo quy tắc cache |
| `Age` | Tuổi ước lượng của response tại cache |
| `Expires` | Thời điểm hết fresh khi áp dụng quy tắc tương ứng |
| `Last-Modified` | Validator của selected representation dựa trên thời gian sửa |
| `If-Modified-Since` | Điều kiện client gửi khi cần đánh giá xem có sửa đổi sau mốc |
| `ETag` / `If-None-Match` | Validator và điều kiện bằng entity tag |

Một response còn fresh có thể được cache phục vụ **không cần request mạng**. Một response stale có thể cần revalidation và nhận `304`. `Last-Modified` không tự định nghĩa TTL cho mọi tài nguyên; cache phải dùng quy tắc RFC 9111, kể cả khả năng heuristic freshness chỉ trong những trường hợp được phép.

## 8. Content negotiation và Vary: chọn đúng biểu diễn trước khi xét ngày

Một URI có thể có nhiều representation:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Length: 16

{"title":"HTTP"}
```

Ở request tiếp theo, nếu client chuyển `Accept: text/html` hoặc `Accept-Language: en`, selected representation có thể **khác**. Bản JSON tiếng Việt đã lưu không đương nhiên trở thành biểu diễn phù hợp cho request mới.

**Vai trò riêng:**

1. **`Vary`** cho cache biết các request fields ảnh hưởng tới việc dùng lại response đã lưu.
2. **`Last-Modified`** gắn với thời điểm sửa đổi của selected representation mà server cung cấp.
3. **`If-Modified-Since`** kiểm chứng ngày của representation được chọn cho request hiện tại, không truy vấn tự động mọi biến thể.
4. **`Content-Type`, `Content-Language`, `Content-Encoding`** mô tả representation data đã được chọn, nếu có content.

Ví dụ cùng `/manual` nhưng bản tiếng Anh được cập nhật sau bản tiếng Việt. Không nên lấy Last-Modified của tiếng Việt rồi kết luận mọi bản HTML/tiếng Anh của cùng URI đều chưa đổi. Một cache tuân thủ HTTP phải chọn stored response phù hợp trước khi đánh giá tái sử dụng và cập nhật theo `304`.

## 9. Phân biệt 304 với 200 body rỗng, 204 và 412

Các status này có thể cùng khiến client không thấy JSON, nhưng ngữ nghĩa **khác nhau**:

| Response / tình huống | Có response content không? | Ý nghĩa |
| --- | --- | --- |
| `304 Not Modified` do conditional `GET` | **Không** | Dùng lại biểu diễn đã lưu phù hợp; có thể cập nhật cache metadata |
| `200 OK`, `Content-Length: 0` | Body dài **0 byte** | Một `200` thông thường không mang byte dữ liệu trong ví dụ |
| `204 No Content` | **Không** | Yêu cầu thành công và không trả thêm content |
| `412 Precondition Failed` | Có thể có hoặc không | Điều kiện của request, như `If-Match` hoặc `If-Unmodified-Since`, đã thất bại |
| `404 Not Found` | Có thể có hoặc không | Không tìm thấy hoặc không muốn tiết lộ biểu diễn hiện tại |

Trong HTTP/1.1, **response `304` không có body** dù một số representation metadata vẫn có thể xuất hiện. `Content-Length` trong `304` nếu được phép phải phản ánh **độ dài content của response `200 GET` tương ứng**, **không phải** số byte cần đọc sau dòng trống của `304`.

### 9.1. Không nhầm với If-Unmodified-Since

```http
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

nghĩa là **đã sửa sau thời điểm đó thì cần xử lý request đọc thông thường**. Trong khi:

```http
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

nghĩa là **chỉ thực hiện thao tác nếu chưa bị sửa sau mốc đó**. Trường thứ hai có thể hữu ích với thao tác ghi như `PUT`, nhưng do hạn chế độ phân giải thời gian, muốn chống **lost update** chính xác thường nên dùng **`If-Match` với strong ETag**.

**`If-Modified-Since` không phải công cụ kiểm soát ghi đồng thời.** Một `PUT` không trở thành “ghi nếu chưa sửa” khi thêm field `If-Modified-Since`.

## 10. HTTP/1.1, HTTP/2 và HTTP/3: cùng ngữ nghĩa, khác biểu diễn

Các điều kiện HTTP được quy định ở tầng semantics, nên `If-Modified-Since` và `304` **giữ cùng ý nghĩa** trên HTTP/1.1, HTTP/2 và HTTP/3.

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method | `GET` trong request line | Pseudo-header `:method: GET` | Pseudo-header tương tự |
| Path/authority | Request target và `Host` | `:path`, `:authority` | `:path`, `:authority` |
| Field điều kiện | Dòng `If-Modified-Since: ...` | `if-modified-since` trong HEADERS (HPACK) | `if-modified-since` trong HEADERS (QPACK) |
| Status `304` | Status line `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| Response content của `304` | Không có | Không có | Không có |
| Body khi `200` | Theo framing của HTTP/1.1 | DATA frames trên stream | DATA frames trên QUIC stream |
| Độ phân giải ngày | Giây | Giây | Giây |

Ví dụ HTTP/1.1 ở mức byte:

```text
GET /guides/http HTTP/1.1\r\n
Host: docs.example.test\r\n
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT\r\n
\r\n
```

`\r\n` biểu diễn **hai byte CR và LF**. Dòng `CRLF` cuối kết thúc header; request không có body nếu không có các field framing xác định body khác.

Với HTTP/2 và HTTP/3, không có các dòng text HTTP/1.1 nguyên dạng trên wire. Ví dụ logic:

```text
REQUEST HEADERS:
  :method: GET
  :scheme: https
  :authority: docs.example.test
  :path: /guides/http
  if-modified-since: Tue, 10 Nov 2026 09:00:00 GMT

RESPONSE HEADERS:
  :status: 304
  date: Tue, 10 Nov 2026 09:07:00 GMT
  last-modified: Tue, 10 Nov 2026 09:00:00 GMT
  [stream kết thúc, không có response content]
```

HTTP/2 dùng HEADERS/DATA frames và HPACK trên TCP; HTTP/3 dùng HEADERS/DATA frames và QPACK trên QUIC. Sự thay đổi framing/transport **không làm độ chính xác Last-Modified thành mili giây** hay biến `304` thành một response mang JSON.

## 11. Thực hành bằng curl

Các lệnh sau dành cho API thử nghiệm mà bạn kiểm soát tại `localhost:8080`. Kết quả thực tế phụ thuộc việc endpoint có hỗ trợ `Last-Modified` và conditional requests hay không.

### 11.1. Quan sát response đầu tiên

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/http
```

Tìm `Last-Modified`, `Date`, `ETag`, `Cache-Control`, `Vary` và `Content-Type`. Nếu server không cung cấp `Last-Modified`, đừng tự chế timestamp từ giờ của client để giả định nó là validator của origin.

### 11.2. Gửi GET có điều kiện

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http
```

Nếu biểu diễn chưa thay đổi sau mốc này và các điều kiện khác phù hợp, bạn có thể thấy `304` cùng headers, **không có body**. Nếu biểu diễn đã đổi, server có thể gửi `200` và dữ liệu mới.

Một lựa chọn khác là dùng tính năng ngày có điều kiện của `curl`:

```bash
curl --http1.1 -i -z 'Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http
```

Tùy bản `curl` và cách diễn giải giá trị đối số, `-z`/`--time-cond` sẽ tạo điều kiện thời gian; hãy nhìn **request headers thực tế** trong `-v` thay vì suy từ câu lệnh. Khi cần minh họa chính xác field `If-Modified-Since`, dùng `-H` ở ví dụ trước.

### 11.3. Đối chiếu trường hợp có cả hai validator

```bash
curl --http1.1 -i -v \
  -H 'If-None-Match: "guide-v8"' \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http
```

Nếu request có cả hai, **`If-None-Match` chi phối; ngày bị bỏ qua**. Phải thay ETag mẫu bằng giá trị server thực sự đã cấp.

**Môi trường:** Các ví dụ dùng cú pháp Bash. Với Windows PowerShell, có thể dùng `curl.exe` và điều chỉnh dấu nháy. Trước khi chia sẻ trace, lược bỏ `Authorization`, cookie hoặc dữ liệu nhạy cảm.

## 12. Java 11+: tái sử dụng Last-Modified để gửi conditional GET

Đoạn Java sau lấy representation và header `Last-Modified` ở lần gọi đầu, sau đó gửi lần hai kèm `If-Modified-Since`. Đây chỉ là **demo hai lần gọi**, không phải HTTP cache đầy đủ.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfModifiedSinceExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/http");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest firstRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> first = client.send(
                firstRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (first.statusCode() != 200) {
            System.out.println("GET dau: HTTP " + first.statusCode());
            return;
        }

        String storedBody = first.body();
        String modified = first.headers()
                .firstValue("Last-Modified")
                .orElse(null);

        if (modified == null) {
            System.out.println("Server khong cung cap Last-Modified.");
            return;
        }

        // Dung nguyen HTTP-date cua origin; khong thay bang gio client.
        HttpRequest revalidate = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-Modified-Since", modified)
                .GET()
                .build();
        HttpResponse<String> second = client.send(
                revalidate,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (second.statusCode() == 304) {
            System.out.println("Khong co response content moi.");
            System.out.println("Dung ban da luu: " + storedBody);
        } else if (second.statusCode() == 200) {
            System.out.println("Nhan representation moi: " + second.body());
            // Ung dung that can cap nhat body va metadata da luu.
        } else {
            System.out.println("HTTP " + second.statusCode());
        }
    }
}
```

**Giới hạn:** Ví dụ lưu một chuỗi trong bộ nhớ, không xử lý đầy đủ freshness, `Age`, `Vary`, `ETag`, `Content-Encoding`, quyền truy cập hoặc cập nhật metadata của `304`. Ứng dụng thật nên sử dụng một cache HTTP phù hợp hoặc cài đặt theo RFC 9111. `304` chỉ có ý nghĩa tái sử dụng khi có **stored response tương ứng**, không phải lúc nào cũng có sẵn sau khi khởi động lại.

## 13. Checklist chẩn đoán khi kết quả không như mong đợi

| Hiện tượng | Nguyên nhân có thể | Nên kiểm tra |
| --- | --- | --- |
| Gửi `If-Modified-Since` nhưng vẫn nhận `200` | Biểu diễn đã sửa, condition bị bỏ qua hợp lệ, hoặc server có cách xử lý khác theo ngữ cảnh | Method, ngày, selected representation, các precondition khác |
| Nhận `304` nhưng ứng dụng không có dữ liệu | Không giữ được body cũ | Kiểm tra cache; lấy lại bằng `GET` không điều kiện |
| Nhận `304` nhưng tưởng body bị cắt | Nhầm status với lỗi truyền tải | `304` **không có response content** theo semantics |
| Gửi ngày ISO 8601 hoặc `yesterday` | Không phải HTTP-date hợp lệ | Dùng IMF-fixdate từ `Last-Modified` của server |
| Tài liệu thay đổi hai lần trong một giây nhưng nhận `304` | Validator dựa trên thời gian có thể không đủ chính xác | Xem độ phân giải metadata, dùng strong ETag khi phù hợp |
| Server trả `304` cho request không được phép | Quy trình kiểm tra quyền/precondition cần xem lại | Xác thực, ủy quyền và thứ tự đánh giá điều kiện |
| Client gửi cả `If-None-Match` và `If-Modified-Since` | Ngày bị bỏ qua theo quy tắc | So ETag, không ép áp dụng cả hai |
| Cache trả bản sai ngôn ngữ | Bỏ qua `Vary` hoặc request selection fields | `Accept-Language`, `Accept`, stored response phù hợp |
| HTTP/2 không có dòng `If-Modified-Since: ...\r\n` | HEADERS là binary framing, không phải text HTTP/1.1 | Header block và pseudo-header |
| Response `200` thiếu byte so với `Content-Length` | Lỗi framing hoặc kết nối | HTTP parser, TCP/QUIC stream, reset, timeout |
| Không thấy `304` dù cache hoạt động | Bản cache còn fresh nên không revalidate | `Cache-Control`, `Age`, mạng có phát sinh request không |
| `PUT` kèm `If-Modified-Since` vẫn cập nhật | Field không áp dụng cho method ghi | Dùng `If-Match` / `If-Unmodified-Since` khi cần |

**Quy trình ngắn khi đọc trace:** Xác định URI và method → kiểm tra `Last-Modified` gốc → xác nhận cú pháp `If-Modified-Since` → xem có `If-None-Match` không → đối chiếu selected representation và `Vary` → đọc status `200`/`304` → xử lý body đúng quy tắc → kiểm tra cache và truyền tải nếu còn lỗi.

## 14. Bài tập tự kiểm tra có đáp án

**Câu 1.** `Last-Modified` nằm ở request hay response? `If-Modified-Since` nằm ở đâu?

**Đáp án:** `Last-Modified` là **response field**, còn `If-Modified-Since` là **request field** chứa mốc kiểm chứng do client gửi.

**Câu 2.** Client giữ `Last-Modified: ... 09:00:00 GMT`, gửi `GET` với `If-Modified-Since: ... 09:00:00 GMT`. Biểu diễn hiện tại cũng sửa lúc 09:00:00. Kết quả thường là gì?

**Đáp án:** Nếu điều kiện được đánh giá phù hợp và không có điều kiện khác chi phối, server thường trả **`304 Not Modified`**, không có content.

**Câu 3.** Nếu Last-Modified hiện tại là 09:03:00 nhưng If-Modified-Since là 09:00:00, server có phải trả `304`?

**Đáp án:** Không. Biểu diễn đã được sửa **sau** mốc; `GET` được xử lý thông thường, thường trả **`200` với representation mới** nếu tài nguyên vẫn đọc được.

**Câu 4.** Một response `304` không có JSON body có nghĩa JSON tài nguyên là `null`?

**Đáp án:** Không. `304` **không có response content**, không phải JSON document rỗng. Client/cache cần dùng representation đã lưu phù hợp.

**Câu 5.** Client gửi `If-Modified-Since: yesterday`. Server phải trả `304` để báo không đổi?

**Đáp án:** Không. Đây không phải HTTP-date hợp lệ; bên nhận **bỏ qua điều kiện này**, xử lý request theo các quy tắc còn lại.

**Câu 6.** `POST` có `If-Modified-Since` có phải yêu cầu có điều kiện theo thời gian này được áp dụng?

**Đáp án:** Không. `If-Modified-Since` được định nghĩa cho **`GET`/`HEAD`**; với method khác, bên nhận phải bỏ qua nó.

**Câu 7.** Client gửi cả `If-None-Match` và `If-Modified-Since`. Field nào được dùng để xét điều kiện?

**Đáp án:** **`If-None-Match`**; `If-Modified-Since` bị bỏ qua theo thứ tự precondition trong RFC 9110.

**Câu 8.** Vì sao hai cập nhật trong cùng một giây có thể tạo vấn đề cho Last-Modified?

**Đáp án:** HTTP-date có độ phân giải **một giây**; hai phiên bản khác nhau có thể mang cùng mốc, khiến việc kiểm chứng bằng thời gian không đủ chính xác.

**Câu 9.** Cache đang giữ một bản còn fresh và không gửi request đến origin. Có nhận được response `304` không?

**Đáp án:** Không, vì **không có cuộc revalidation qua mạng**. Cache có thể tái sử dụng stored response theo quy tắc mà không cần `304`.

**Câu 10.** Nếu response `304` mang `Cache-Control: max-age=120`, cache có nên thay body đã lưu bằng chuỗi rỗng?

**Đáp án:** Không. Nó cần **cập nhật metadata** của đúng stored response theo RFC 9111 và giữ representation data đã lưu nếu việc tái sử dụng hợp lệ.

**Câu 11.** Vì sao `If-Modified-Since` không phải điều kiện thích hợp để chống lost update khi gửi `PUT`?

**Đáp án:** Field này không được đánh giá cho `PUT`. Muốn cập nhật dựa trên phiên bản đã đọc, thường dùng **`If-Match` với strong ETag**, hoặc `If-Unmodified-Since` khi thích hợp.

**Câu 12.** Một URI có JSON tiếng Việt và HTML tiếng Anh. Có thể dùng Last-Modified của bản JSON tiếng Việt để tự kết luận bản HTML tiếng Anh chưa thay đổi?

**Đáp án:** Không. Cần xét **selected representation** cùng metadata lựa chọn như `Vary`; những biến thể có thể được cập nhật khác thời điểm.

**Câu 13.** Khi chuyển từ HTTP/1.1 sang HTTP/3, `If-Modified-Since` có tăng độ chính xác lên mili giây?

**Đáp án:** Không. Các field giữ **cùng HTTP semantics**; ngày vẫn dùng HTTP-date với độ phân giải giây, dù framing chuyển thành HEADERS/DATA trên QUIC streams.

## Ghi nhớ

- **`Last-Modified`** mô tả mốc sửa đổi của selected representation; **`If-Modified-Since`** dùng mốc đó trong conditional `GET`/`HEAD` để hỏi liệu có sửa đổi **sau** thời điểm đã biết hay không.
- Khi không sửa sau mốc và điều kiện hợp lệ, server có thể trả **`304 Not Modified`** **không có response content**. Khi đã sửa, request thường nhận `200` cùng representation mới.
- **`304` phục vụ revalidation**, không có nghĩa tài nguyên rỗng; cache/client dùng **bản đã lưu phù hợp** và cập nhật metadata theo RFC 9111.
- HTTP-date có **độ phân giải giây**; clock skew và nhiều lần sửa trong một giây khiến validator thời gian có thể không đủ chính xác.
- Nếu request có **`If-None-Match`**, bên nhận **bỏ qua `If-Modified-Since`**. Với method khác `GET`/`HEAD` hoặc ngày không hợp lệ, `If-Modified-Since` cũng bị bỏ qua.
- **Cache freshness, Vary và validator là các vấn đề khác nhau**. Chuyển HTTP/1.1 sang HTTP/2/3 không thay đổi ngữ nghĩa của `If-Modified-Since` hay `304`.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8.2 về `Last-Modified`, §13.1.3 về `If-Modified-Since`, §13.2 về thứ tự đánh giá precondition và §15.4.5 về `304 Not Modified`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, cache validation, cập nhật stored response sau `304`, `Vary` và `Age`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field lines, CRLF và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP fields trong HEADERS, DATA và streams.
