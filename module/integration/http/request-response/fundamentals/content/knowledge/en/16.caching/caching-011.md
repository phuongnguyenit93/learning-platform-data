# ETag, Last-Modified và ý tưởng kiểm tra lại dữ liệu đã lưu

Trong giao tiếp HTTP request-response, một client thường yêu cầu lại cùng URL nhiều lần. Nếu phản hồi trước đó được lưu trong **bộ nhớ đệm (cache)**, client có thể dùng bản đã lưu để giảm dữ liệu truyền tải và thời gian chờ. Tuy nhiên, sau một khoảng thời gian, client cần biết bản đó còn phù hợp với trạng thái hiện tại trên server hay không.

**ETag** và **Last-Modified** là hai thông tin giúp thực hiện việc **kiểm tra lại (cache revalidation)**: client gửi một request có điều kiện, server trả lời rằng tài nguyên **chưa thay đổi** hoặc gửi một biểu diễn mới nếu đã thay đổi.

> **Phạm vi học phần:** Bài thuộc `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, học phần tìm hiểu hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối. Bài tập trung vào ý nghĩa các header điều kiện trong luồng trao đổi giữa client, cache và server.

## 1. Vì sao lưu cache vẫn cần kiểm tra lại?

Giả sử trình duyệt đã tải thông tin sản phẩm từ `GET /products/42`. Phản hồi có status `200 OK`, body JSON và header cho phép lưu cache. Sau đó người quản trị có thể sửa giá sản phẩm trên server. Khi mở lại trang, trình duyệt đứng trước ba tình huống:

1. **Bản cache còn mới (fresh):** Theo quy tắc HTTP caching, cache được phép dùng lại phản hồi đã lưu mà không cần hỏi server.
2. **Bản cache đã cũ (stale) hoặc bị yêu cầu xác thực lại:** Client/cache cần liên hệ server trước khi dùng bản đã lưu.
3. **Không có bản cache có thể dùng:** Client phải lấy phản hồi đầy đủ từ server.

Nếu đang ở tình huống thứ hai, việc tải lại toàn bộ body là lãng phí khi dữ liệu chưa đổi. **Conditional request** giải quyết vấn đề này: client mang theo thông tin về phiên bản đã lưu; server so sánh và có thể trả `304 Not Modified` thay vì gửi lại toàn bộ representation.

Cần phân biệt hai câu hỏi:

- **Tôi có được dùng ngay bản cache không?** — do các quy tắc freshness và cache policy quyết định, chẳng hạn `Cache-Control: max-age=60`.
- **Nếu cần hỏi server, bản của tôi còn là phiên bản hiện tại không?** — được kiểm tra qua validator như `ETag` và `Last-Modified`.

Có validator **không đồng nghĩa** phản hồi được phép lưu vô thời hạn. Ngược lại, một phản hồi còn fresh có thể được dùng lại mà **không cần** gửi validator ở mỗi request.

## 2. Hai validator: ETag và Last-Modified

### 2.1. ETag: nhãn phiên bản của biểu diễn

Server có thể gắn một **entity tag** lên biểu diễn tài nguyên:

~~~http
HTTP/1.1 200 OK
ETag: "product-42-v7"
Content-Type: application/json

{"id":42,"name":"Bình giữ nhiệt","price":250000}
~~~

`ETag` là **giá trị opaque**: client lưu và gửi lại nguyên giá trị, không tự suy diễn rằng nó là hash, số phiên bản hoặc thời điểm cập nhật. Server có thể tạo tag từ số revision, hash nội dung hay cơ chế riêng, miễn dùng đúng ngữ nghĩa so sánh mà HTTP yêu cầu.

HTTP phân biệt hai loại:

| Loại | Ví dụ | Ý nghĩa thực tế |
|---|---|---|
| **Strong ETag** | `"product-42-v7"` | Dùng khi server khẳng định hai biểu diễn tương ứng có tính tương đương ở mức cần cho so sánh mạnh, như khi xử lý byte range. |
| **Weak ETag** | `W/"product-42-v7"` | Cho biết hai biểu diễn tương đương về ngữ nghĩa dù byte có thể khác nhau; thích hợp cho nhiều tình huống kiểm tra cache. |

Tiền tố `W/` là một phần của cú pháp weak ETag; không tự thêm hoặc bỏ nó. Dấu ngoặc kép cũng là một phần của cú pháp ETag.

Ví dụ, server có thể xem hai trang HTML có nội dung người dùng nhìn thấy như nhau nhưng khác whitespace là **tương đương yếu**. ETag mạnh thường được thay đổi khi biểu diễn thay đổi ở mức byte có ý nghĩa với việc truyền tải.

**Điểm cốt lõi:** Trong `If-None-Match` cho `GET`/`HEAD`, HTTP sử dụng phép **so sánh yếu**. Vì vậy weak ETag vẫn hữu ích để xác nhận bản cache chưa cần thay thế. Ngược lại, `If-Match` sử dụng phép so sánh mạnh, thường phục vụ bảo vệ thao tác cập nhật dữ liệu; đừng nhầm hai mục đích này.

### 2.2. Last-Modified: thời điểm thay đổi gần nhất

Server cũng có thể gửi thời điểm tài nguyên được sửa đổi:

~~~http
HTTP/1.1 200 OK
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Content-Type: application/json

{"id":42,"name":"Bình giữ nhiệt","price":250000}
~~~

`Last-Modified` dùng định dạng **HTTP-date** (múi giờ GMT), không phải Unix timestamp hoặc chuỗi thời gian tùy ý. Client không cần suy luận thời gian từ máy mình; chỉ cần gửi lại giá trị trong điều kiện `If-Modified-Since`.

Hạn chế đáng chú ý:

- HTTP-date thường có **độ chính xác đến giây**; hai lần cập nhật trong cùng một giây có thể không được phân biệt.
- Thời gian ghi nhận có thể sai lệch do đồng hồ hệ thống hoặc nguồn dữ liệu.
- Timestamp là tín hiệu về thay đổi, không phải phép chứng minh nội dung byte giống nhau.

Vì vậy, khi server hỗ trợ cả hai, **ETag thường là validator chính xác hơn** để xác định phiên bản biểu diễn. `Last-Modified` vẫn hữu ích vì đơn giản, phổ biến và có thể dùng dự phòng.

## 3. Từ validator đến request có điều kiện

Client nhận và lưu validator trong phản hồi `200 OK`, rồi gửi lại ở **request tiếp theo**:

| Header trong response đã lưu | Header điều kiện client gửi | Câu hỏi gửi đến server |
|---|---|---|
| `ETag: "product-42-v7"` | `If-None-Match: "product-42-v7"` | “Biểu diễn hiện tại có còn trùng với tag tôi đang giữ không?” |
| `Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT` | `If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT` | “Biểu diễn có được thay đổi sau thời điểm này không?” |

Với yêu cầu `GET` hoặc `HEAD` thông thường:

- Điều kiện cho thấy **chưa thay đổi** → server có thể trả `304 Not Modified`, **không gửi body của tài nguyên**.
- Điều kiện cho thấy **đã thay đổi** → server trả phản hồi bình thường, thường là `200 OK` với body và validator mới.
- Nếu một điều kiện khác hoặc xử lý thông thường dẫn đến status lỗi, cần xét ngữ nghĩa status đó; không mặc định mọi request có điều kiện chỉ cho `200` hoặc `304`.

**Thứ tự ưu tiên:** Nếu request có cả `If-None-Match` và `If-Modified-Since`, server tuân thủ `If-None-Match` và bỏ qua `If-Modified-Since` khi đánh giá điều kiện này. Client có thể gửi cả hai để tương thích, nhưng không được xem chúng như hai “phiếu bầu” độc lập.

Lưu ý rằng `If-None-Match` còn có thể dùng với method khác; khi điều kiện này thất bại đối với method không phải `GET`/`HEAD`, status thông thường là `412 Precondition Failed`, **không phải `304`**. Bài này tập trung vào luồng cache của `GET`.

## 4. Ví dụ trọn hành trình: 200 → 304 → 200

Ví dụ sau giả định một trình duyệt đang truy cập API sản phẩm, có cache riêng và server hỗ trợ cả hai validator. Những timestamp chỉ dùng để minh họa quan hệ trước/sau.

### Bước A — Lần tải đầu, lưu representation

Client gửi:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: private, max-age=60
ETag: "product-42-v7"
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Vary: Accept-Language
Content-Type: application/json

{"id":42,"name":"Bình giữ nhiệt","price":250000}
~~~

Trong ví dụ này:

- `200 OK` chứa **body hiện tại** của sản phẩm.
- `private` cho phép lưu ở cache riêng như trình duyệt, không cho shared cache dùng phản hồi này theo cách thông thường.
- `max-age=60` cho biết thời gian freshness tối đa là 60 giây, được đánh giá bằng cơ chế tính tuổi phản hồi của HTTP (không chỉ dựa vào đồng hồ bắt đầu từ lúc nhận).
- `ETag` và `Last-Modified` là thông tin để **kiểm tra lại sau này**.
- `Vary: Accept-Language` báo rằng việc chọn representation còn phụ thuộc giá trị `Accept-Language`; không được dùng nhầm bản ngôn ngữ khác.

Trong thời gian bản cache còn fresh, một yêu cầu cùng biến thể có thể được đáp ứng từ cache mà không phát sinh request mạng.

### Bước B — Cache cần kiểm tra lại, tài nguyên chưa đổi

Giả sử cache không còn fresh. Client giữ nguyên body cũ và gửi request điều kiện:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "product-42-v7"
If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT
~~~

Server nhận thấy representation hiện tại vẫn khớp ETag và trả:

~~~http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: private, max-age=60
ETag: "product-42-v7"
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Vary: Accept-Language

~~~

`304` **không chứa response body**. Client/cache có thể cập nhật metadata của bản đã lưu theo các quy tắc caching, rồi dùng lại body JSON từ phản hồi `200` trước đó. Việc gửi validator và nhận `304` vẫn có **một lượt trao đổi mạng**, nhưng tránh truyền lại toàn bộ representation.

Đừng diễn giải `304` là “server không tìm thấy tài nguyên” hoặc “body hiện tại rỗng”. Nó chỉ có ý nghĩa trong ngữ cảnh request điều kiện, khi phía yêu cầu đang có một representation để tái sử dụng.

### Bước C — Dữ liệu thay đổi, phải nhận bản mới

Người quản trị sửa giá thành 270000 và server phát hành ETag mới. Lần kiểm tra sau:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "product-42-v7"
~~~

Response:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:04:00 GMT
Cache-Control: private, max-age=60
ETag: "product-42-v8"
Last-Modified: Sun, 29 Nov 2026 10:03:00 GMT
Vary: Accept-Language
Content-Type: application/json

{"id":42,"name":"Bình giữ nhiệt","price":270000}
~~~

Do ETag cũ **không còn trùng**, server gửi lại body và metadata mới; cache thay bản lưu tương ứng. Phía UI nhận được giá mới từ bản `200` này.

### Sơ đồ luồng

~~~mermaid
sequenceDiagram
    participant C as Client và cache
    participant S as Origin server
    C->>S: GET /products/42
    S-->>C: 200 OK + body + ETag "v7"
    Note over C: Lưu response; dùng khi còn fresh
    C->>S: GET + If-None-Match "v7"
    S-->>C: 304 Not Modified (không body)
    Note over C: Cập nhật metadata; dùng body đã lưu
    Note over S: Nội dung sản phẩm thay đổi
    C->>S: GET + If-None-Match "v7"
    S-->>C: 200 OK + body mới + ETag "v8"
    Note over C: Thay representation trong cache
~~~

## 5. Cache quyết định khi nào kiểm tra lại như thế nào?

ETag không tự động quyết định cache còn mới hay đã cũ. Client/cache phải xem quy tắc lưu trữ và thời hạn của response. Một luồng đơn giản hóa:

~~~text
Có response đã lưu cho URL và đúng biến thể cần dùng?
├─ Không → GET bình thường; cân nhắc lưu response nhận được.
└─ Có
   ├─ Vẫn fresh và quy tắc cho phép dùng lại?
   │  └─ Có → Dùng bản đã lưu; không cần request đến server.
   └─ Cần revalidate?
      ├─ Có ETag → GET với If-None-Match.
      ├─ Không ETag, có Last-Modified → GET với If-Modified-Since.
      └─ Không có validator phù hợp → GET thông thường.
         Sau request:
         ├─ 304 → Cập nhật metadata; dùng body đã lưu phù hợp.
         ├─ 200 → Dùng và có thể lưu body/metadata mới.
         └─ Status khác hoặc lỗi mạng → Xử lý theo status
            và quy tắc cache, không tự suy ra được phép dùng bản cũ.
~~~

Sơ đồ phản ánh con đường phổ biến của một `GET` thành công. HTTP thực tế còn có quy tắc về `Age`, shared cache, heuristic freshness, authorization, một số chỉ thị phục vụ dữ liệu stale và điều kiện nhiều representation.

### Những header dễ bị nhầm

| Header hoặc chỉ thị | Tác dụng | Có bắt buộc gửi request để xác nhận mỗi lần không? |
|---|---|---|
| `Cache-Control: max-age=60` | Thiết lập freshness lifetime 60 giây theo quy tắc tính tuổi response. | Không, khi cache còn fresh và được phép dùng lại. |
| `Cache-Control: no-cache` | Cho phép lưu, nhưng **phải revalidate thành công** trước khi dùng lại. | Có, nếu muốn dùng bản đã lưu. |
| `Cache-Control: no-store` | Yêu cầu cache không lưu request/response theo quy định. | Không có bản phù hợp để kiểm tra lại thông qua cache tuân thủ chỉ thị này. |
| `Cache-Control: must-revalidate` | Khi response đã stale, cache không được dùng lại nếu chưa xác thực thành công (trừ các quy tắc liên quan được tiêu chuẩn cho phép). | Khi stale và cần sử dụng response đó. |
| `ETag` | Validator theo tag cho biểu diễn. | Bản thân header này không quy định tần suất revalidation. |
| `Last-Modified` | Validator dựa trên thời gian sửa đổi. | Bản thân header này không quy định tần suất revalidation. |

Điểm thường sai nhất là **`no-cache` khác `no-store`**: `no-cache` không có nghĩa “cấm lưu”, mà là “không dùng lại nếu chưa xác nhận”; `no-store` mới là chỉ thị chống lưu trữ.

## 6. Những trường hợp phải xử lý cẩn thận

### 6.1. Một tài nguyên có nhiều representation

Cùng URL có thể trả tiếng Việt/tiếng Anh, JSON/HTML hoặc dạng nén khác nhau tùy các request header. Do đó, cache key, `Vary` và cách server tạo ETag phải nhất quán với **representation được chọn**.

Ví dụ:

~~~http
GET /articles/5 HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

Nếu response có `Vary: Accept-Language`, cache không được lấy tùy tiện body tiếng Việt để phục vụ request tiếng Anh chỉ vì URL giống nhau. ETag cũng phải được phát hành sao cho không xác nhận nhầm hai representation khác nội dung. Với biểu diễn có mã hóa nội dung khác nhau, strong ETag phải phản ánh đúng yêu cầu tương đương mạnh; không thể gán một strong tag duy nhất cho hai biểu diễn có byte khác nhau rồi coi chúng như một.

### 6.2. Cập nhật liên tiếp trong cùng một giây

Giả sử dữ liệu bị sửa hai lần lúc 10:03:00 và `Last-Modified` vẫn chỉ ghi thời điểm đó với độ phân giải giây. Client gửi `If-Modified-Since: Sun, 29 Nov 2026 10:03:00 GMT` có thể không phát hiện được khác biệt theo cách mong muốn. ETag dựa trên revision nội dung, ví dụ `"v8"` rồi `"v9"`, có thể phân biệt rõ hơn.

Không nên tạo Last-Modified chỉ từ giờ hệ thống hiện tại của mọi request: timestamp như vậy có thể khiến client tưởng dữ liệu luôn thay đổi dù body giữ nguyên.

### 6.3. Không có body cũ thì 304 không giúp tái dựng response

`304` không mang representation đầy đủ. Nếu client đã làm mất body từng lưu, chỉ giữ ETag, nó **không thể** lấy dữ liệu ứng dụng từ body của `304`. Cần thực hiện `GET` bình thường để tải một representation đầy đủ. Client/cache cũng cần cập nhật đúng metadata từ `304` cho response đã lưu tương ứng.

### 6.4. Phân biệt kiểm tra cache và bảo vệ ghi dữ liệu

`If-None-Match` với `GET` giúp hỏi “có cần tải lại biểu diễn không?”. Một vấn đề khác là **lost update**: hai người cùng sửa một tài nguyên.

Với `PUT`/`PATCH`, client có thể gửi `If-Match: "v8"` để yêu cầu chỉ cập nhật khi ETag hiện tại còn khớp theo **so sánh mạnh**. Nếu không khớp, server thường trả `412 Precondition Failed`. Đây là cơ chế optimistic concurrency control, không phải luồng nhận `304` của cache.

### 6.5. Lỗi mạng không tự biến bản stale thành hợp lệ

Nếu kết nối đến server lỗi trong lúc revalidation, không được mặc định rằng cache cũ luôn an toàn để trả. Việc dùng response stale phụ thuộc cache policy và các chỉ thị cho phép (ví dụ điều kiện của `stale-if-error` nếu có). Với dữ liệu nhạy cảm hoặc thay đổi nhanh, server phải lựa chọn cache directive phù hợp.

## 7. Cách đọc và kiểm tra một cuộc trao đổi HTTP

Khi xem tab **Network** trong Developer Tools hoặc log request/response, có thể đi theo thứ tự:

1. **Request đầu:** Ghi lại URL, method, các header chọn representation (ví dụ `Accept-Language`), status, `Cache-Control`, `ETag`, `Last-Modified`, `Vary`.
2. **Request sau:** Xác định response đã lưu còn fresh không; nếu có request mạng, tìm `If-None-Match` hoặc `If-Modified-Since`.
3. **Response sau:** Phân biệt `304` (không body, cần bản đã lưu phù hợp) với `200` (có thể chứa body và validator mới). Kiểm tra status thực sự đến từ mạng hay chỉ là response được phục vụ từ cache trong công cụ quan sát.
4. **Khi kết quả bất ngờ:** Kiểm tra `Vary`, phiên bản ETag, chính sách freshness, thời gian `Last-Modified` và middleware/proxy có thay đổi representation hay header không.

Có thể tự mô phỏng bằng công cụ gửi HTTP request. Sau khi nhận giá trị ETag thật từ một response, gửi request thứ hai với:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v7"
~~~

Nếu tài nguyên chưa đổi và điều kiện áp dụng, mong đợi `304`. Sửa tài nguyên trên server rồi gửi lại với ETag **cũ**, mong đợi phản hồi mang representation mới (thường là `200`). Giá trị `api.example.test` và dữ liệu trong ví dụ chỉ là địa chỉ minh họa.

## 8. Tự kiểm tra hiểu đúng ngữ nghĩa

**Tình huống A.** Response có `Cache-Control: max-age=120` và `ETag: "a1"`. Sau 20 giây, cache vẫn xác định response fresh và không có chỉ thị khác buộc revalidate. Có cần gửi `If-None-Match` không?

**Đáp án:** Không. Cache có thể dùng body đã lưu. ETag có sẵn để dùng khi cần kiểm tra lại.

**Tình huống B.** Cache stale, gửi `If-None-Match: "a1"`; server hiện vẫn dùng ETag `"a1"` cho cùng representation. Server nên trả gì khi xử lý `GET` thành công?

**Đáp án:** `304 Not Modified`, không gửi body mới. Cache cập nhật thông tin phù hợp và tái sử dụng representation đang lưu.

**Tình huống C.** Client gửi đồng thời `If-None-Match: "a1"` và `If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT`. Server hiện có ETag `"a2"`, nhưng Last-Modified vẫn là ngày cũ. Server nên dựa vào điều kiện nào?

**Đáp án:** `If-None-Match` được ưu tiên; tag không khớp nên request `GET` được xử lý bình thường và có thể trả `200`. Không dùng giá trị thời gian cũ để “ghi đè” kết quả so sánh ETag.

**Tình huống D.** Response có `Cache-Control: no-store` và `ETag: "a1"`. Có được xem ETag là giấy phép để lưu response trong cache rồi dùng về sau không?

**Đáp án:** Không. Validator không vô hiệu hóa chính sách `no-store`.

## 9. Ghi nhớ

- **Cache freshness** trả lời “được dùng bản đã lưu ngay chưa”; **revalidation** trả lời “bản đã lưu có còn khớp với server không”.
- **ETag** gắn nhãn cho representation; **Last-Modified** gắn thời điểm sửa đổi. ETag thường phân biệt phiên bản tốt hơn khi có nhiều cập nhật gần nhau.
- `If-None-Match` và `If-Modified-Since` biến `GET` thành request có điều kiện; nếu gửi cả hai, `If-None-Match` được ưu tiên.
- `304 Not Modified` tiết kiệm body vì phía nhận **đã có bản để dùng lại**; khi dữ liệu đổi, server thường trả `200` với body và validator mới.
- Quyết định lưu, dùng lại và tái xác nhận phải xét thêm `Cache-Control`, `Vary` và trạng thái response. Header validator **không thay thế** các quy tắc HTTP caching.

**Tài liệu chuẩn để tra cứu thêm:** RFC 9110 — *HTTP Semantics* (conditional requests, validators, `304`); RFC 9111 — *HTTP Caching* (freshness, cache revalidation và cập nhật response đã lưu).
