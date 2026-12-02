# Tên trường không phân biệt hoa thường và quy tắc của từng giá trị

Trong hành trình HTTP request–response, client và server trao đổi các **trường HTTP (HTTP header fields)** để mô tả biểu diễn nội dung, thương lượng định dạng, điều khiển cache, xác thực và truyền tải. Có hai quy tắc rất dễ bị lẫn lộn:

1. **Tên trường (field name) được so sánh không phân biệt chữ hoa–chữ thường.**
2. **Giá trị trường (field value) phải được hiểu theo định nghĩa của *chính trường đó*.** Có giá trị không phân biệt hoa–thường, có giá trị phải giữ chính xác từng ký tự, có giá trị là số hoặc danh sách, và có giá trị chứa nhiều thành phần với quy tắc so sánh khác nhau.

Bài học thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, gắn với mục tiêu đọc đúng request, response, header, body, phiên bản giao thức, caching, redirect và content negotiation. Bạn sẽ học cách nhận diện tên trường nhất quán và tránh các lỗi khi phân tích giá trị dù thông điệp đi qua browser, Java HTTP client, server hay proxy.

## 1. Một ví dụ đủ để thấy hai quy tắc là khác nhau

Đây là phần đầu của **một** HTTP/1.1 request; ví dụ cố ý dùng hai cách viết khác nhau của cùng tên trường:

~~~http
GET /articles HTTP/1.1
Host: api.example
Accept: application/json
aCcEpT: text/plain;q=0.4
If-None-Match: "ReleaseA"
~~~

- `Accept` và `aCcEpT` là **cùng một tên trường**. Chúng không phải hai loại dữ liệu khác nhau do cách viết hoa.
- `application/json` và `text/plain;q=0.4` là **hai giá trị** của trường `Accept`. Vì `Accept` có cú pháp danh sách, hai dòng có thể được diễn giải tương đương `Accept: application/json, text/plain;q=0.4` nếu giữ nguyên thứ tự.
- Với `If-None-Match`, entity tag `"ReleaseA"` **khác** `"releasea"`. Quy tắc không phân biệt hoa–thường của *tên* header không áp dụng sang chuỗi nhận diện phiên bản bên trong *giá trị*.

Một đoạn response khác minh họa điều tương tự:

~~~http
HTTP/1.1 200 OK
CONTENT-TYPE: APPLICATION/JSON; CHARSET=UTF-8
ETag: "BuildA"
Cache-Control: MAX-AGE=60
~~~

`CONTENT-TYPE` là cùng tên với `content-type`; media type `APPLICATION/JSON` tương đương `application/json`, trong khi `ETag: "BuildA"` không tương đương `ETag: "builda"`. `MAX-AGE` là tên chỉ thị cache và được xử lý theo quy tắc riêng của `Cache-Control`.

> **Nguyên tắc:** Hãy chuẩn hóa **tên trường để tra cứu**, rồi phân tích **giá trị theo cú pháp của trường ấy**. Không viết một hàm “chuyển tất cả header và giá trị về lowercase” cho mọi mục đích.

## 2. Field name: chính xác điều gì không phân biệt hoa–thường?

Theo HTTP Semantics (RFC 9110), tên trường là một **token** ASCII, và khi so sánh hai tên trường, chữ cái ASCII viết hoa được coi tương đương chữ thường.

~~~text
Content-Type   == content-type   == CONTENT-TYPE
ETag           == etag           == eTaG
Accept-Language == ACCEPT-LANGUAGE
Content-Type   != Content-Encoding
~~~

Dấu `==` trong đoạn trên biểu thị “cùng field name theo HTTP”, **không** có nghĩa là chuỗi trong lập trình được so sánh byte-for-byte bằng nhau.

### 2.1. Tên trường hợp lệ

Tên được cấu thành từ ký tự cho phép trong cú pháp `token`: các chữ ASCII, chữ số và một số ký tự đặc biệt như `-`, `_`, `.`. Hai ví dụ hợp lệ là `Content-Type` và `X-Request-ID`. Các trường hợp dưới đây không phải tên trường HTTP/1.1 hợp lệ:

~~~text
Content Type: application/json     # sai: tên có khoảng trắng
Content-Type : application/json    # sai: khoảng trắng trước dấu hai chấm
Content/Type: application/json     # sai: ký tự "/" không thuộc token
~~~

Không phải mọi tên hợp lệ về **cú pháp** đều đã được tiêu chuẩn hóa về **ngữ nghĩa**. Ví dụ `X-Request-ID` có thể do hệ thống quy ước; muốn biết chính xác ý nghĩa, cần xem hợp đồng của hệ thống đó. Không mặc định tiền tố `X-` là bắt buộc cho custom header.

Từ HTTP/1.1, một dòng field có dạng khái quát:

~~~text
field-name ":" OWS field-value OWS
~~~

`OWS` (*optional whitespace*) là khoảng trắng tùy chọn (SP hoặc HTAB) bao quanh giá trị. Khi phân tích trường HTTP/1.1, khoảng trắng tùy chọn ở đầu/cuối **giá trị** được bỏ qua theo quy tắc cú pháp; khoảng trắng **bên trong** giá trị có thể mang ý nghĩa và phải được giữ để parser của trường xử lý.

### 2.2. So sánh tên bằng ASCII, không dựa vào thiết lập ngôn ngữ

Tên HTTP có cú pháp ASCII. Nếu tự xây dựng parser hoặc cấu trúc dữ liệu, hãy dùng cơ chế so sánh tên không phân biệt hoa–thường dành cho ASCII hoặc API HTTP đã triển khai đúng chuẩn. Không cần biến tên thành chuỗi Unicode theo locale của người dùng.

Ví dụ ở mức logic:

~~~text
lookupField("content-type") truy được cả "Content-Type" và "CONTENT-TYPE"
lookupField("etag") truy được cả "ETag" và "ETAG"
lookupField("content-type") không tự truy "Content-Encoding"
~~~

**Tên của một field không đổi ngữ nghĩa khi đổi cách viết hoa.** Vì thế nếu server xử lý `Authorization` và `authorization` theo hai chính sách xác thực khác nhau, hoặc proxy chỉ chặn đúng chuỗi `Content-Length` mà bỏ sót `content-length`, đó là lỗi triển khai đáng sửa.

### 2.3. HTTP/1.1 khác HTTP/2 và HTTP/3 ở hình thức truyền

HTTP/1.1 cho phép tên trường viết hoa hay thường, mặc dù tên vẫn được so sánh không phân biệt hoa–thường.

HTTP/2 và HTTP/3 yêu cầu **tên field ở dạng chữ thường khi truyền trong field block**. Chúng cũng sử dụng **pseudo-header** riêng, ví dụ `:method`, `:path`, `:authority` và `:status`, chứ không gửi request line/status line dạng HTTP/1.1.

Ví dụ *biểu diễn logic*, không phải dữ liệu frame thô:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /articles
accept: application/json
if-none-match: "ReleaseA"
~~~

Khi đọc log HTTP/2, thấy `accept` thay cho `Accept` là **bình thường**. Ngược lại, việc gửi tên field viết hoa trong field block HTTP/2/HTTP/3 là không hợp lệ. Dấu hai chấm ở đầu `:method` thuộc cú pháp pseudo-header của giao thức, không phải một phần của tên field thông thường.

## 3. Field value: không có quy tắc đổi hoa–thường chung

Sau dấu hai chấm, mỗi field có định nghĩa riêng về **cú pháp** và **ngữ nghĩa**. Các mức cần phân biệt là:

- **Từ khóa/token được quy định không phân biệt hoa–thường:** chẳng hạn media type `application/json` hoặc chỉ thị `max-age`.
- **Giá trị opaque (chuỗi nhận diện không được tự diễn giải):** chẳng hạn entity tag `"RevisionA"` và bearer token; phải giữ chính xác.
- **Giá trị dạng số:** chẳng hạn `Content-Length: 100` hoặc `max-age=60`; cần phân tích thành số và xác thực phạm vi.
- **Giá trị có cấu trúc:** có thể chứa danh sách, tham số, dấu ngoặc kép, escape hoặc thành phần có quy tắc so sánh khác nhau.
- **Giá trị theo cú pháp đặc thù:** ngày HTTP, URI, cookie, thử thách xác thực, validator, v.v.

Không thể nói “toàn bộ HTTP value đều phân biệt hoa–thường” hoặc “toàn bộ đều không phân biệt” mà vẫn đúng.

### 3.1. Bảng quy tắc của các trường thường gặp

| Field | Ví dụ | Quy tắc quan trọng |
|---|---|---|
| `Content-Type` | `APPLICATION/JSON; CHARSET=UTF-8` | Tên media type/subtype và tên tham số không phân biệt hoa–thường; cách so sánh **giá trị tham số** phụ thuộc định nghĩa tham số. |
| `Accept` | `application/json, text/plain;q=0.5` | Có cú pháp danh sách media range, mỗi mục có thể có tham số và trọng số `q`. |
| `Accept-Encoding` | `gzip, br;q=0.8` | Tên content coding không phân biệt hoa–thường; giá trị `q` là trọng số. |
| `Content-Encoding` | `gzip` | Tên content coding được nhận diện không phân biệt hoa–thường, nhưng byte nội dung được nén phải được giải mã đúng cách. |
| `Accept-Language` | `vi-VN, en;q=0.6` | Thẻ ngôn ngữ được so sánh không phân biệt hoa–thường theo quy tắc language tag. |
| `Cache-Control` | `No-Store, max-age=60` | Tên directive không phân biệt hoa–thường; từng directive định nghĩa tham số và ý nghĩa riêng. |
| `ETag` | `"RevisionA"` | Chuỗi opaque của entity tag **phân biệt hoa–thường**; có quy tắc so sánh mạnh/yếu. |
| `If-None-Match` | `W/"RevisionA"` | Chứa entity tag hoặc `*`; điều kiện được so sánh theo quy tắc validator của HTTP. |
| `Authorization` | `Bearer REDACTED_TOKEN` | Tên authentication scheme không phân biệt hoa–thường; thông tin xác thực là dữ liệu cần giữ nguyên. |
| `Cookie` | `session=AbC; theme=dark` | Cookie name/value cần được xử lý theo cú pháp cookie; không tự viết thường hay tách bằng dấu phẩy. |
| `Set-Cookie` | `session=AbC; HttpOnly; Secure` | Một field đặt một cookie; tên thuộc tính cookie được xử lý theo quy tắc cookie; không gộp nhiều field bằng dấu phẩy. |
| `Content-Length` | `123` | Chuỗi số thập phân không âm chỉ số byte theo ngữ cảnh; không phải token tùy ý. |
| `Date` | `Sun, 29 Nov 2026 09:00:00 GMT` | Giá trị theo cú pháp ngày HTTP; không phải danh sách dù có dấu phẩy. |
| `Location` | `/Docs/Start` | URI reference; quy tắc so sánh phụ thuộc từng thành phần URI và server. |
| `Vary` | `Accept-Language, Accept-Encoding` | Danh sách **tên trường request**; những tên bên trong được so sánh không phân biệt hoa–thường. |

Các mục sau sẽ giải thích vì sao từng dòng không thể được thay bằng một thao tác `toLowerCase` hoặc `split(",")` chung.

## 4. Phân tích giá trị có cấu trúc: token, tham số, danh sách

### 4.1. `Content-Type`: phần này không phân biệt hoa–thường, phần kia tùy định nghĩa

~~~http
Content-Type: APPLICATION/JSON; CHARSET=UTF-8
~~~

Trong ví dụ:

- `APPLICATION/JSON` có cùng media type với `application/json`.
- `CHARSET` là cùng tên tham số với `charset`.
- `UTF-8` và `utf-8` là cùng tên mã hóa ký tự.

Điều đó **không** đồng nghĩa mọi tham số của mọi media type đều có giá trị không phân biệt hoa–thường. Có tham số do media type hoặc đặc tả riêng quy định giá trị phân biệt hoa–thường, chẳng hạn một chuỗi định danh. Parser phải biết định nghĩa của tham số đang xử lý.

Một dấu chấm phẩy `;` trong `Content-Type` thường phân cách tham số. Dấu chấm phẩy xuất hiện trong một giá trị được bao bởi dấu ngoặc kép có thể là **dữ liệu**, không phải dấu phân cách. Hãy dùng parser tuân thủ ngữ pháp thay vì tách chuỗi tùy tiện.

### 4.2. `Accept` và `Accept-Encoding`: danh sách cùng trọng số

~~~http
Accept: application/json, text/html;q=0.5
Accept-Encoding: gzip, br;q=0.8
~~~

Trong `Accept`, client thể hiện muốn nhận JSON và cũng chấp nhận HTML với mức ưu tiên thấp hơn. Trong `Accept-Encoding`, client cho biết các content coding có thể nhận.

Giá trị `q` là *quality value*, thường dùng từ `0` đến `1`; cú pháp HTTP giới hạn tối đa ba chữ số ở phần thập phân. `q=0` có nghĩa mức chất lượng bằng 0, tức là không chấp nhận mục đó trong phạm vi quy tắc trường tương ứng. Không đọc `q=0.8` như chuỗi định danh tùy ý, và đừng đổi thứ tự các mục khi thứ tự có thể ảnh hưởng cách chọn phương án.

Đặc biệt, `Accept: application/json` **không** khai báo rằng request body là JSON. Field mô tả media type **đang gửi** là `Content-Type`. Sự phân biệt này áp dụng tương tự cho `Accept-Encoding` và `Content-Encoding`.

### 4.3. `Cache-Control`: tên chỉ thị không phân biệt hoa–thường

~~~http
Cache-Control: PRIVATE, Max-Age=60
~~~

`PRIVATE` và `private` là cùng chỉ thị; `Max-Age` và `max-age` cũng vậy. Giá trị `60` cần hiểu là **60 giây theo ngữ nghĩa của `max-age`**, không phải chuỗi tự do hoặc thời gian giữ kết nối.

Các chỉ thị khác biệt ngữ nghĩa dù đều là token:

- `no-cache`: cache có thể lưu trong những điều kiện cho phép nhưng phải xác thực lại với origin theo quy tắc trước khi tái sử dụng.
- `no-store`: cache không được lưu request/response theo phạm vi chỉ thị tương ứng.
- `private`: giới hạn việc lưu ở shared cache theo ngữ nghĩa của chỉ thị.

Đổi `NO-STORE` thành `no-store` khi **phân tích tên directive** có thể hợp lệ. Nhưng đổi toàn bộ giá trị thành chữ thường trước khi biết thành phần nào là tên directive, tham số hay chuỗi mở rộng có thể làm sai các field được mở rộng bởi ứng dụng.

### 4.4. `Vary`: giá trị lại là các *tên trường*

~~~http
Vary: ACCEPT-LANGUAGE, Accept-Encoding
~~~

`Vary` cho cache biết rằng các field của **request** được liệt kê có ảnh hưởng đến lựa chọn response. Vì giá trị gồm **field names**, `ACCEPT-LANGUAGE` tương đương `accept-language`. Tuy nhiên, sau khi tìm đúng request field, cache phải tuân theo quy tắc chọn/so sánh giá trị phù hợp; không thể mặc định mọi header value đều tương đương sau khi chuyển lowercase.

`Vary: *` có ngữ nghĩa đặc biệt: cache không thể tái sử dụng response cho request khác bằng cách đối chiếu một tập field hữu hạn. Đừng coi ký tự `*` là một tên request header thông thường.

## 5. Những giá trị bắt buộc giữ nguyên hoặc xử lý theo kiểu riêng

### 5.1. `ETag` và `If-None-Match`: phân biệt hoa–thường

Entity tag là validator của biểu diễn. Phần định danh opaque trong entity tag phân biệt chính xác chữ hoa–thường:

~~~http
ETag: "RevisionA"
~~~

`"RevisionA"` khác `"revisiona"`. Nếu client gửi:

~~~http
If-None-Match: "revisiona"
~~~

Không được coi điều kiện đã khớp `"RevisionA"` chỉ vì hai chuỗi tương tự khi so sánh không phân biệt hoa–thường.

HTTP còn có **weak ETag** bắt đầu bằng `W/`:

~~~http
ETag: W/"RevisionA"
~~~

Trong so sánh **mạnh**, validator yếu không được xem là tương đương validator mạnh. Trong so sánh **yếu**, `W/"RevisionA"` có thể khớp `"RevisionA"` vì cùng phần opaque tag; nhưng `W/"revisiona"` vẫn có phần opaque tag khác. `If-None-Match` dùng quy tắc so sánh yếu cho điều kiện của nó theo HTTP Semantics; với `GET`, điều kiện phù hợp thường có thể dẫn đến `304 Not Modified`.

> **Cần nhớ:** Tên field `ETag`/`etag` giống nhau. Chữ cái bên **trong dấu ngoặc kép của giá trị ETag** không được tự sửa.

### 5.2. `Authorization`: scheme và credentials là hai phần khác nhau

~~~http
Authorization: Bearer REDACTED_TOKEN
~~~

Trong ngữ pháp xác thực HTTP, **tên authentication scheme** như `Bearer` không phân biệt hoa–thường. Do đó `Bearer` và `bearer` chỉ cùng scheme. Tuy nhiên, credentials đi sau là dữ liệu do scheme quy định; bearer token là một giá trị opaque cần giữ nguyên.

Ví dụ về nguyên tắc:

~~~text
Bearer AbCdEf  → scheme Bearer, credentials AbCdEf
bearer AbCdEf  → cùng scheme, cùng credentials
Bearer abcdef  → cùng scheme, credentials khác
~~~

Không đưa token thật vào tài liệu, log hoặc lỗi trả về client. Không viết thường toàn bộ `Authorization` khi kiểm tra quyền, và không dùng so sánh không phân biệt hoa–thường cho credentials trừ khi đặc tả của chính cơ chế xác thực yêu cầu.

### 5.3. `Cookie` và `Set-Cookie`: tên field giống nhau chưa đủ

~~~http
Cookie: session=AbC123; theme=dark
~~~

`Cookie` và `cookie` là cùng field name; nhưng tên cookie `session`, giá trị `AbC123` và các thành phần cookie có quy tắc riêng. Không được tự hạ `AbC123` thành `abc123`, vì làm vậy có thể biến một session hợp lệ thành session khác hoặc không hợp lệ.

Server có thể gửi:

~~~http
Set-Cookie: session=AbC123; Secure; HttpOnly; Path=/
Set-Cookie: theme=dark; SameSite=Lax; Path=/
~~~

- Hai dòng `Set-Cookie` tạo ra hai chỉ dẫn thiết lập cookie; **không được ghép hai dòng này bằng dấu phẩy** như danh sách `Accept`.
- Tên thuộc tính `Secure`, `HttpOnly`, `SameSite` hoặc `Path` được phân tích theo cú pháp cookie, có thể có quy tắc so sánh khác nhau với cookie name/value.
- Dấu `;` tách các thành phần cookie trong những ngữ cảnh thích hợp; dấu phẩy trong `Expires` của cookie là một ví dụ vì sao việc tách mọi header theo dấu phẩy là sai.

### 5.4. `Location`: URI không có một quy tắc chữ hoa chung

~~~http
HTTP/1.1 302 Found
Location: https://EXAMPLE.com/Docs/Start
~~~

`Location` chứa tham chiếu URI. Tên miền trong host thường được so sánh không phân biệt hoa–thường; đường dẫn `/Docs/Start` có thể **khác** `/docs/start` tùy hệ thống phục vụ tài nguyên. Tham số query và fragment cũng có ngữ nghĩa riêng.

Vì vậy, không hạ toàn bộ giá trị `Location` thành chữ thường chỉ vì phần hostname không phân biệt hoa–thường. Đồng thời, `Location` có thể xuất hiện cùng `201 Created` để chỉ địa chỉ tài nguyên vừa tạo; cần kết hợp **status code** để hiểu ngữ nghĩa, thay vì kết luận cứ có `Location` là redirect.

### 5.5. `Date`, `Retry-After` và `Content-Length`: phải kiểm tra kiểu dữ liệu

~~~http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: 120
Content-Length: 123
~~~

- `Date` sử dụng cú pháp ngày HTTP; dấu phẩy trong `Sun, ...` **không** biến nó thành danh sách field values. Bên gửi phải tuân theo định dạng ngày chuẩn khi tạo giá trị.
- `Retry-After` chấp nhận thời điểm theo cú pháp ngày HTTP **hoặc** số giây không âm, tùy dạng giá trị; `120` là gợi ý trì hoãn 120 giây. Field này có thể xuất hiện trong những response như `503` hoặc `429`.
- `Content-Length` chỉ nhận giá trị dạng số thập phân không âm; ngữ nghĩa số byte phụ thuộc method, status và cách thông điệp được đóng khung. `Content-Length: twelve` không hợp lệ.

Không quyết định HTTP body chỉ dựa vào `Content-Length`: response của `HEAD` và `304 Not Modified` có quy tắc riêng, và `204 No Content` không mang message content. Ngoài ra, trong HTTP/1.1 cần kiểm tra tương tác giữa `Content-Length` và `Transfer-Encoding` theo quy định đóng khung để tránh hiểu sai ranh giới thông điệp.

## 6. Cùng tên xuất hiện nhiều lần: quy tắc của field quyết định cách xử lý

Đôi khi một HTTP field section chứa hai dòng có tên khác cách viết hoa nhưng thực chất là **cùng field**:

~~~http
Accept: application/json
accept: text/plain;q=0.5
~~~

Với `Accept`, đây là dạng có thể diễn giải theo cú pháp danh sách, tương đương về ý nghĩa với:

~~~http
Accept: application/json, text/plain;q=0.5
~~~

Ngược lại, hai dòng sau **không** phải hai loại field khác nhau:

~~~http
Content-Length: 12
content-length: 17
~~~

Đây là hai giá trị **xung đột của cùng tên `Content-Length`**. Không chọn ngẫu nhiên một số, không coi dòng viết thường là “header khác”, và không sửa ngầm cho khớp body. Phải xử lý theo quy tắc xác thực và đóng khung HTTP/1.1; sự bất đồng giữa proxy và server về độ dài có thể dẫn đến lỗi nghiêm trọng, trong đó có request smuggling.

Trong một số tình huống, `Content-Length` trùng giá trị có thể được chuẩn hóa hoặc thông điệp bị từ chối theo quy tắc áp dụng. Điều này **không** cho phép mọi trường trùng tên được ghép tùy ý.

### 6.1. Bảng quyết định nhanh

| Tình huống | Có gộp tự động bằng dấu phẩy? | Cần làm gì? |
|---|---|---|
| Hai dòng `Accept` | Có thể, theo cú pháp danh sách | Giữ thứ tự và phân tích media range, quality value |
| Hai dòng `Cache-Control` | Có thể khi tuân thủ định nghĩa trường | Phân tích từng chỉ thị, xử lý chỉ thị xung đột theo chuẩn |
| Hai dòng `Set-Cookie` | **Không** | Giữ riêng từng chỉ dẫn thiết lập cookie |
| Hai dòng `Content-Length` | **Không xử lý như danh sách tổng quát** | Kiểm tra nghiêm ngặt giá trị trùng/xung đột và cách đóng khung |
| `Date` có dấu phẩy | **Không** | Parse cú pháp ngày HTTP |
| `Vary` có nhiều tên | Theo cú pháp danh sách tên field | So sánh các tên field bên trong không phân biệt hoa–thường |

### 6.2. Vì sao `split(",")` thường sai?

Dấu phẩy đôi khi là dấu tách danh sách, nhưng cũng có thể là một ký tự trong cú pháp khác:

~~~http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Content-Disposition: attachment; filename="report,a.csv"
Set-Cookie: sid=abc; Expires=Sun, 29 Nov 2026 09:00:00 GMT; Path=/
~~~

Ba dấu phẩy trên không có cùng vai trò với dấu phẩy phân tách media ranges trong `Accept`. Một parser chung phải hiểu cấu trúc field và cú pháp chuỗi được đặt trong dấu ngoặc kép; tốt hơn là dùng parser chuyên dụng do thư viện HTTP cung cấp.

## 7. Cách triển khai tra cứu header trong Java

Với Java 11+, `java.net.http.HttpHeaders` biểu diễn các header dưới dạng tập các tên và danh sách giá trị. Các phương thức tra cứu như `firstValue` và `allValues` dùng tên trường không phân biệt hoa–thường. Ví dụ dưới đây tạo header cục bộ, **không gửi network request**:

~~~java
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Map;

public class HeaderNamesDemo {
    public static void main(String[] args) {
        HttpHeaders headers = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("APPLICATION/JSON"),
                "ETag", List.of("\"RevisionA\""),
                "Accept", List.of("application/json", "text/plain;q=0.5")
            ),
            (name, value) -> true
        );

        // Tên field tra cứu không phân biệt chữ hoa–chữ thường.
        String mediaType = headers.firstValue("content-type").orElseThrow();
        String etag = headers.firstValue("ETAG").orElseThrow();
        List<String> acceptable = headers.allValues("aCcEpT");

        System.out.println(mediaType);  // APPLICATION/JSON
        System.out.println(etag);       // "RevisionA"
        System.out.println(acceptable); // hai giá trị Accept

        // Đây là minh họa đúng riêng cho media type không có tham số.
        System.out.println(mediaType.equalsIgnoreCase("application/json")); // true

        // Opaque validator giữ nguyên chữ hoa–chữ thường.
        System.out.println(etag.equals("\"revisiona\"")); // false
    }
}
~~~

Ví dụ dùng `equalsIgnoreCase` riêng cho một **media type đơn giản không có tham số**. Đừng áp dụng phương thức này để “parse” mọi trường `Content-Type`, vì giá trị thật có thể chứa tham số, dấu ngoặc kép và quy tắc riêng. Khi xử lý `Accept` nhiều giá trị, hãy giữ danh sách và dùng parser có hiểu quality value; khi xử lý `Set-Cookie`, phải giữ riêng từng dòng.

Trong code application, nếu nhận dữ liệu từ framework HTTP khác, hãy kiểm tra hợp đồng API: có API trả **giá trị đầu tiên**, có API trả **tất cả giá trị**, có API trả chuỗi đã ghép. Tra cứu tên đúng chưa đủ nếu làm mất các giá trị trùng tên.

## 8. Quy trình xử lý một field an toàn và nhất quán

Khi xây parser, middleware, gateway hoặc code đọc response, có thể áp dụng quy trình:

1. **Xác định phiên bản giao thức và vị trí field.** Trong HTTP/1.1 đọc các dòng header sau start-line; trong HTTP/2/HTTP/3 đọc field block và các pseudo-header đúng ngữ cảnh.
2. **Xác thực cú pháp tên field.** Với HTTP/1.1, tên là token ASCII không có khoảng trắng trước dấu hai chấm; với HTTP/2/HTTP/3, field name thông thường phải viết thường.
3. **Tra cứu theo tên không phân biệt hoa–thường.** Dùng API HTTP hoặc quy tắc ASCII case-insensitive; không phân biệt `Host` và `host` chỉ vì hình thức chữ.
4. **Giữ nguyên giá trị cho tới khi biết field nào đang xử lý.** Loại bỏ khoảng trắng bao quanh khi được ngữ pháp cho phép; không thay đổi chữ hoa–thường, dấu ngoặc kép hay ký tự phân cách một cách vô điều kiện.
5. **Phân tích bằng định nghĩa của trường.** Có phải danh sách không? Tên token và tham số có quy tắc nào? Giá trị có phải số, ngày, URI, cookie hay opaque token không?
6. **Xử lý field lặp theo từng trường.** Không tự ghép `Set-Cookie`; từ chối hoặc xử lý hợp lệ các `Content-Length` trùng; không bỏ qua dòng chỉ vì tên có cách viết hoa khác.
7. **Áp dụng ngữ nghĩa theo method/status/request/response.** `Content-Type` mô tả content gửi đi, `Accept` là ưu tiên nhận về; `Location` phụ thuộc status; `ETag` tương tác với request có điều kiện và cache.
8. **Giữ đúng ranh giới bảo mật.** Không ghép giá trị header từ dữ liệu có CR/LF tùy ý, không log credentials; proxy phải thống nhất quy tắc tên trường và loại field chỉ dành cho kết nối theo chuẩn.

Ví dụ một proxy chỉ áp dụng policy cho chuỗi `Content-Length` nhưng lại chuyển tiếp nguyên văn `content-length` có thể tạo khác biệt giữa proxy và origin trong cách phân tích thông điệp. **Mọi tầng xử lý cần có cùng cách hiểu tên trường và quy tắc đóng khung**.

## 9. Tình huống thực hành có lời giải

### Tình huống A — Hai tên hay hai field?

~~~http
Accept-Language: vi
accept-language: en;q=0.5
~~~

**Hỏi:** Client gửi một field hay hai field hoàn toàn khác nhau?

**Đáp:** Cùng một *field name* (`Accept-Language`) xuất hiện hai lần, với hai giá trị. Vì cú pháp của nó là danh sách, các giá trị có thể được kết hợp tương đương `vi, en;q=0.5` khi tuân thủ thứ tự và cú pháp.

### Tình huống B — Có thể viết thường ETag để dễ so sánh?

~~~http
ETag: "ReleaseA"
If-None-Match: "releasea"
~~~

**Hỏi:** Hai validator có khớp không?

**Đáp:** Không. Phần opaque của entity tag phân biệt hoa–thường. Hơn nữa, hai field xuất hiện trong cùng đoạn minh họa này chưa tạo thành một quy trình điều kiện hoàn chỉnh: thực tế `ETag` thường ở response, `If-None-Match` ở request tiếp theo. Phải kiểm tra đúng hai chiều và ngữ nghĩa điều kiện.

### Tình huống C — Media type và đường dẫn

~~~http
Content-Type: APPLICATION/JSON
Location: /Docs/Intro
~~~

**Hỏi:** Có được đổi cả hai giá trị thành chữ thường không?

**Đáp:** Khi so sánh media type, `APPLICATION/JSON` tương đương `application/json`. Nhưng `/Docs/Intro` có thể chỉ tài nguyên khác `/docs/intro` trên server. Không hạ giá trị `Location` một cách tùy ý.

### Tình huống D — Hai field độ dài xung đột

~~~http
Content-Length: 5
content-length: 9
~~~

**Hỏi:** Chọn giá trị ở dòng đầu vì viết hoa “đúng chuẩn”?

**Đáp:** Không. Hai dòng có cùng tên theo HTTP và giá trị mâu thuẫn. Parser HTTP/1.1 phải xử lý thông điệp không hợp lệ theo quy tắc đóng khung; không được chọn ngẫu nhiên một dòng.

### Tình huống E — Gộp Set-Cookie bằng dấu phẩy?

~~~http
Set-Cookie: session=Aa1; HttpOnly; Path=/
set-cookie: theme=dark; Path=/
~~~

**Hỏi:** Có thể hợp nhất thành `Set-Cookie: session=Aa1; ..., theme=dark; ...`?

**Đáp:** Không. Hai dòng `Set-Cookie` cần được giữ riêng để client xử lý từng cookie. Tên field viết hoa khác nhau không thay đổi quy tắc ngoại lệ này.

### Tình huống F — Authorization scheme và token

~~~text
Bearer AbC12
bearer AbC12
Bearer abc12
~~~

**Hỏi:** Cặp nào có cùng scheme? Cặp nào cùng credentials?

**Đáp:** Cả ba dùng cùng scheme `Bearer`. Hai dòng đầu có cùng credentials `AbC12`; dòng thứ ba có credentials khác. Quy tắc không phân biệt hoa–thường của tên scheme không áp dụng sang bearer token.

## 10. Những điều cần ghi nhớ

| Câu hỏi khi đọc header | Trả lời đúng |
|---|---|
| `Content-Type` và `content-type` có phải cùng field name không? | **Có.** Field name so sánh không phân biệt hoa–thường. |
| HTTP/2 hoặc HTTP/3 có thể truyền `Content-Type` với chữ `C` và `T` viết hoa không? | **Không.** Field name trên wire phải dùng chữ thường. |
| Mọi field value có thể `toLowerCase()` trước khi đọc không? | **Không.** Mỗi field có cú pháp và quy tắc giá trị riêng. |
| `APPLICATION/JSON` có giống `application/json` không? | **Có** về media type. Các tham số đi kèm phải xử lý theo định nghĩa của chúng. |
| `"RevisionA"` và `"revisiona"` trong `ETag` có giống nhau không? | **Không.** Opaque tag phân biệt hoa–thường. |
| Mọi dòng trùng tên có thể ghép bằng dấu phẩy không? | **Không.** `Set-Cookie` là ngoại lệ quan trọng; `Content-Length` cần kiểm tra đặc biệt. |
| Có thể tách mọi field value tại dấu phẩy không? | **Không.** `Date`, giá trị trong dấu ngoặc kép và cookie có quy tắc riêng. |

Để hiểu đúng HTTP request–response, hãy nhớ mạch xử lý: **xác định tên trường → tra cứu không phân biệt hoa–thường → đọc giá trị theo đặc tả riêng → đối chiếu với method, status, body, cache, redirect và phiên bản giao thức**.

### Tham chiếu quy phạm

- [RFC 9110 — HTTP Semantics, mục 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): tên trường, giá trị, field section và quy tắc kết hợp.
- [RFC 9110 — Content-Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3), [ETag](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3), [Authorization](https://www.rfc-editor.org/rfc/rfc9110.html#section-11.6.2): ví dụ về giá trị có ngữ nghĩa khác nhau.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): cú pháp thông điệp, field line và đóng khung.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field block, pseudo-header và yêu cầu tên viết thường.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary` và validator.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cú pháp `Cookie` và `Set-Cookie`; đối chiếu thêm các cập nhật mới khi triển khai cookie.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): tra cứu tên trường và tài liệu định nghĩa.
