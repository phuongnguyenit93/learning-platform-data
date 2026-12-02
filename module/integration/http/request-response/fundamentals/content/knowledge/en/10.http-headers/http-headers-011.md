# Phân biệt trường chuyển tiếp đầu cuối với trường theo từng kết nối

Một HTTP request có thể đi qua nhiều tầng trước khi đến ứng dụng: trình duyệt → CDN → reverse proxy → API gateway → origin server. Response cũng có thể đi qua các tầng đó theo chiều ngược lại. Ở mỗi tầng, hệ thống có thể kết thúc kết nối HTTP hiện tại và tạo một kết nối mới. Do đó, **không phải mọi trường HTTP được nhận đều nên được chuyển tiếp nguyên vẹn**.

Trong bài này, ta phân biệt hai phạm vi thường được gọi là **end-to-end** (*mang ngữ nghĩa qua nhiều chặng*) và **hop-by-hop / connection-specific** (*chỉ liên quan đến một chặng hoặc kết nối hiện tại*). Điểm quan trọng là đây không phải hai chiếc hộp mà mọi tên header đều được đặt cố định mãi mãi. Một intermediary có thể xử lý, biến đổi, thêm hoặc bỏ một field khi **vai trò và quy tắc HTTP** cho phép. Chỉ nhìn tên header rồi quyết định “copy tất cả” hay “xóa tất cả” đều dễ gây lỗi.

Bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối, kiến thức về phạm vi trường giúp chúng ta hiểu proxy, caching, redirect, content negotiation, message framing và nguyên nhân của các lỗi truyền tải.

Sau khi học, bạn có thể:

- Phân biệt *message*, *hop*, *connection*, *end-to-end semantics* và *connection-specific information*.
- Giải thích tại sao một proxy phải xử lý `Connection` của HTTP/1.1 và mọi tên trường được liệt kê trong đó.
- Phân loại theo **ngữ nghĩa** các trường như `Accept`, `Authorization`, `Cookie`, `Cache-Control`, `Content-Type`, `ETag` so với `Connection`, `Keep-Alive`, `Upgrade`, `TE` và `Transfer-Encoding`.
- Phân biệt **lọc field của hop** với **chuyển đổi message/framing**, đặc biệt `Content-Length` và chunked.
- Hiểu cách HTTP/2 và HTTP/3 thay thế các field connection-specific kiểu HTTP/1.1 bằng cơ chế điều khiển kết nối/stream riêng.
- Phân tích tình huống qua proxy/CDN có biến đổi URI, content, authentication, cache, hoặc thêm `Via`/`Forwarded`.
- Viết một đoạn Java minh họa việc phân loại header an toàn ở mức ý tưởng, nhận diện những việc parser/gateway thực tế phải làm thêm.

## 1. Phạm vi của một trường HTTP: ba câu hỏi khác nhau

Hãy bắt đầu với một luồng đi qua ba kết nối:

~~~mermaid
flowchart LR
    C["Client"] -->|"Hop A: HTTP/2"| E["CDN / edge"]
    E -->|"Hop B: HTTP/1.1"| P["API gateway"]
    P -->|"Hop C: HTTP/1.1"| O["Origin"]
    O --> P
    P --> E
    E --> C
~~~

Request có thể vẫn được xem là “yêu cầu GET cùng một tài nguyên” về mặt ứng dụng, nhưng **các byte và field được truyền trên từng hop không nhất thiết giống nhau**.

Với mỗi header field, hỏi:

1. **Ai phải hiểu ngữ nghĩa này?** Client, origin, cache, proxy xác thực, hay hai endpoint của một kết nối?
2. **Intermediary được phép làm gì?** Chuyển nguyên giá trị, phân tích rồi tạo lại, biến đổi representation, thêm thông tin của chính mình, hay bắt buộc loại trước khi forward?
3. **Đang dùng phiên bản nào?** HTTP/1.1 dùng `Connection` và quy tắc framing bằng byte; HTTP/2/3 dùng field block và frame/stream riêng.

Ví dụ trong request:

~~~http
GET /catalog HTTP/1.1
Host: shop.example
Accept: application/json
Authorization: Bearer REDACTED_TOKEN
Connection: X-Edge-Trace
X-Edge-Trace: edge-123

~~~

- `Accept` nói client muốn nhận JSON. Đó là **ngữ nghĩa về lựa chọn biểu diễn**, thường vẫn cần thiết ở origin hoặc bộ phận thực hiện content negotiation.
- `Authorization` mang credentials cho tài nguyên; gateway có thể thực hiện xác thực thay origin **theo kiến trúc được ủy quyền**, nhưng nó không phải một trường dành riêng cho kết nối.
- `Connection` và `X-Edge-Trace` được nó nêu chỉ có hiệu lực ở **hop nhận request hiện tại**.
- `Host` xác định authority của request HTTP/1.1 và phải được xử lý đúng quy tắc định tuyến. Nó không thể bị loại vô điều kiện như một trace field; gateway có thể phải tạo lại authority cho hop tiếp theo.

**Phân biệt phạm vi không thay thế phân biệt chiều request/response.** `Accept` thường nằm trong request nhưng mang ngữ nghĩa end-to-end; `ETag` thường nằm trong response và cũng phục vụ các request có điều kiện qua cache. Cả request và response HTTP/1.1 đều có thể chứa `Connection`, nhưng mỗi giá trị áp dụng **riêng cho kết nối tương ứng**.

## 2. Khái niệm end-to-end: giữ **ngữ nghĩa**, không đồng nghĩa sao chép byte

Khi gọi một trường có vai trò **end-to-end**, ta muốn nói thông tin của nó có ý nghĩa đối với đích xử lý thông điệp hoặc các thành phần được giao chức năng xử lý HTTP ở nhiều hop. Đây là một mô hình tư duy hữu ích, **không phải quy tắc tổng quát rằng mọi proxy phải forward từng byte của mọi field như cũ**.

Một vài nhóm điển hình:

| Trường | Vai trò vượt qua một hop | Intermediary cần lưu ý |
|---|---|---|
| `Accept`, `Accept-Language`, `Accept-Encoding` | Mô tả khả năng/ưu tiên nhận biểu diễn của client | Proxy/content negotiation có thể tham gia lựa chọn biến thể |
| `Content-Type` | Media type của content đang được gửi | Nếu proxy thực sự biến đổi nội dung, metadata có thể phải cập nhật |
| `Content-Encoding` | Content coding của biểu diễn, như gzip | Không bỏ `gzip` nếu content vẫn đang gzip |
| `Content-Language` | Ngôn ngữ của biểu diễn | Nếu biến đổi/ngôn ngữ nội dung thay đổi, metadata có thể không còn đúng |
| `Authorization` | Credentials cho HTTP authentication của tài nguyên | Proxy xác thực được ủy quyền có thể xử lý; phải bảo vệ token và ranh giới tin cậy |
| `Cookie` / `Set-Cookie` | Cookie request / chỉ dẫn cookie response | Có quy tắc riêng; `Set-Cookie` không được gộp như danh sách bằng dấu phẩy |
| `Cache-Control`, `Vary` | Chính sách lưu/tái sử dụng và lựa chọn cache | Cache trung gian **cần đọc và tuân thủ**, không chỉ forward |
| `ETag`, `Last-Modified` | Validator và metadata phục vụ request có điều kiện | Khi biến đổi biểu diễn, phải xét lại validator |
| `Location` | URI tham chiếu trong response, theo ngữ nghĩa status | Gateway có thể rewrite theo cấu hình tin cậy; không dùng giá trị không kiểm tra |

Giả sử client gửi:

~~~http
GET /guides HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Một CDN có thể lấy biểu diễn đã lưu và trả trực tiếp mà không forward request tới origin. Điều này **không phá vỡ ngữ nghĩa end-to-end** của `Accept-Language` và `Accept-Encoding`; CDN đang đóng vai trò cache chọn response phù hợp theo `Vary` và caching semantics.

Vì vậy, phát biểu “một field end-to-end **phải tới tận origin trên wire**” là quá đơn giản. Nếu CDN trả response hợp lệ từ cache thì origin không hề nhận request đó. Điều phải giữ là **ngữ nghĩa HTTP và tính đúng đắn của response** tại client.

### 2.1. Copy header không bảo đảm giữ ngữ nghĩa

Một proxy giải nén gzip từ origin:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 80
ETag: "items-gzip-v3"
~~~

Giả sử sau khi giải nén, nội dung JSON là 200 byte. Nếu proxy gửi **JSON thô** cho client nhưng vẫn giữ `Content-Encoding: gzip` và `Content-Length: 80`, client sẽ giải nén sai và framing có thể không khớp.

Proxy muốn biến đổi content phải xét lại các field liên quan: `Content-Encoding`, `Content-Length`, `ETag`, `Content-Range` khi có range, `Vary`/cache metadata và các trường integrity nếu dùng. Mức độ được phép biến đổi còn phụ thuộc chính sách HTTP, yêu cầu bảo toàn nội dung và các chỉ thị như `Cache-Control: no-transform`.

**Bài học:** End-to-end nói về **mục đích và tính nhất quán ngữ nghĩa**, không phải cấm mọi phép biến đổi.

## 3. Khái niệm hop-by-hop: chỉ dành cho kết nối hiện tại

Trên HTTP/1.1, một field hoặc tùy chọn **connection-specific** chỉ phục vụ một kết nối giữa hai HTTP peers. Khi có proxy trung gian, điều đó không tự được chuyển thành tùy chọn của kết nối mới.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant O as Origin
    C->>P: GET + Connection: X-Hop-Only
    Note over P: Parse Connection, loại X-Hop-Only
    P->>O: GET không có field X-Hop-Only
    O-->>P: 200 OK
    P-->>C: 200 OK
~~~

Trong ví dụ, field `X-Hop-Only` có thể phục vụ tracing giữa client và proxy nhưng **không có ý nghĩa hợp lệ để tự copy** sang proxy–origin. Nếu origin có nhu cầu trace của chính hop B, proxy có thể tạo **metadata mới** theo một hợp đồng độc lập.

### 3.1. Connection-specific khác với “chỉ xuất hiện ở HTTP/1.1”

Một số field có mặt ở HTTP/1.1 nhưng mang ngữ nghĩa của representation, ví dụ `Content-Type`. Một số field có thể xuất hiện ở HTTP/2/3 và vẫn nói về truyền tải, như `Content-Length` trong ngữ cảnh hợp lệ. Do đó:

- **Phiên bản giao thức** cho biết field nào được phép trên wire.
- **Ngữ nghĩa field** cho biết điều gì cần được giữ/diễn giải.
- **Vai trò intermediary** quyết định cách xử lý trước khi forward.

Ba câu hỏi này phải được đặt độc lập, không chỉ dùng danh sách tên cố định “H1 headers” và “H2 headers”.

### 3.2. Các field thường liên quan một hop

| Field/tùy chọn | Ý nghĩa phổ biến trong HTTP/1.x | Hành vi khi forwarding |
|---|---|---|
| `Connection` | Danh sách connection options, tên các field chỉ dành cho hop | Không forward nguyên trường nhận được; phải xử lý các tên nó nêu |
| `Connection: close` | Kết nối không được tái sử dụng sau khi hoàn tất response/message theo quy tắc | Không có nghĩa kết nối kế tiếp cũng phải đóng |
| `Keep-Alive` | Tham số duy trì kết nối trong các cơ chế triển khai HTTP/1.x | Không chuyển nguyên qua proxy; không dùng cho HTTP/2/3 |
| `Proxy-Connection` | Di sản phi chuẩn ở một số client/proxy cũ | Không sử dụng như cơ chế chuẩn; gateway cần xử lý an toàn |
| `Upgrade` | Đề nghị đổi protocol trên kết nối hiện tại | Chỉ dùng qua handshake hợp lệ; không copy vào H2/H3 |
| `TE` | Request biểu thị khả năng transfer-coding/trailer theo ngữ cảnh hop | HTTP/1.1: xử lý cùng `Connection`; HTTP/2/3 có ngoại lệ giới hạn |
| `Transfer-Encoding` | Transfer coding của message HTTP/1.1, như `chunked` | Phải xử lý framing và tạo lại cho hop đầu ra |

**`Trailer` không phải từ đồng nghĩa với `TE` hoặc `Connection`.** Nó nêu tên những field có thể xuất hiện trong trailer section theo quy tắc message; intermediary phải xử lý riêng trailer và những giới hạn liên quan, không tự coi mọi field nói về trailer là connection-specific.

## 4. Quy tắc `Connection` trong HTTP/1.1

`Connection` là một **danh sách token** (connection options):

~~~http
Connection: keep-alive, X-Trace-Hop
X-Trace-Hop: edge-17
Accept: application/json
~~~

Trong đó:

- `keep-alive` là một tùy chọn kết nối có ngữ nghĩa/lịch sử tương ứng.
- `X-Trace-Hop` là **tên field** mà sender đánh dấu thuộc hop này.
- `Accept` không được liệt kê, nên không phải field bị loại theo `Connection`.

### 4.1. Các bước intermediary phải thực hiện

Với một HTTP/1.1 message hợp lệ, intermediary chuyển tiếp message phải:

1. **Parse toàn bộ `Connection`**, bao gồm nhiều field lines nếu có; field name không phân biệt hoa–thường.
2. **Xác định connection options**, gồm các tên field xuất hiện trong danh sách.
3. **Loại từng trường được `Connection` nêu tên** khỏi message sẽ được forward.
4. **Loại chính `Connection` nhận được** trước khi chuyển message sang hop kế tiếp.
5. **Loại hoặc xử lý các field connection-specific khác** theo quy tắc của chúng, kể cả khi sender cũ không liệt kê đúng.
6. **Tạo lại tùy chọn/framing mới** cho kết nối đầu ra, nếu cần và nếu phiên bản giao thức cho phép.

Đây là quy tắc ở **ranh giới hop**, không phải “xóa header ở origin sau khi đã xử lý xong”. Nếu proxy forward trước khi lọc, dữ liệu dành cho một kết nối đã lọt vào kết nối khác.

### 4.2. Ví dụ trước/sau khi forward

**Client → proxy:**

~~~http
GET /catalog HTTP/1.1
Host: api.example
Connection: X-Edge-ID, keep-alive
X-Edge-ID: edge-17
Accept: application/json
Cache-Control: no-cache
User-Agent: StudyClient/1.0

~~~

**Proxy → origin, một kết quả có thể hợp lệ:**

~~~http
GET /catalog HTTP/1.1
Host: api.example
Accept: application/json
Cache-Control: no-cache
User-Agent: StudyClient/1.0

~~~

Các điểm cần nhìn:

- `Connection` và `X-Edge-ID` **không còn** ở hop sau.
- `Accept` còn để origin hiểu kiểu biểu diễn muốn nhận.
- `Cache-Control` được giữ ngữ nghĩa yêu cầu cache; proxy có thể đã xử lý chỉ thị khi quyết định cache/revalidation.
- `Host` trong ví dụ được giữ vì target authority logic không đổi. Trong thực tế, proxy có thể sinh lại `Host` hoặc `:authority` phù hợp với upstream và quy tắc request target.

**Không coi đây là phép biến đổi duy nhất mà mọi proxy đều phải tạo.** Nếu proxy là cache, nó có thể trả response mà không forward. Nếu là gateway/chuyển giao thức, có thể cần chuyển lại request target, scheme, authority và framing.

### 4.3. Tên token và tên field không phân biệt chữ hoa–thường

~~~http
Connection: x-hop-info
X-Hop-Info: temporary
~~~

Trường `X-Hop-Info` vẫn được nêu bởi option `x-hop-info`. Proxy không được bỏ sót chỉ vì chuỗi viết hoa khác. Đồng thời, proxy cũng không được hạ lowercase **mọi giá trị của mọi field**: `ETag`, token, boundary và nhiều dữ liệu opaque có ngữ nghĩa phân biệt ký tự.

### 4.4. Nhiều dòng Connection

~~~http
Connection: keep-alive
connection: X-Hop-Info, TE
TE: trailers
X-Hop-Info: temporary
~~~

`Connection` có ngữ pháp list; intermediary phải xét **tất cả option**, không chỉ field line đầu tiên. Ví dụ này nêu `X-Hop-Info` và `TE`; proxy phải xử lý cả hai như chỉ dẫn của hop nhận.

Không áp dụng quy tắc tách bằng dấu phẩy này cho mọi field. Chẳng hạn `Set-Cookie` không phải danh sách comma-separated thông thường, và `Expires=Wed, ...` chứa dấu phẩy thuộc giá trị ngày.

### 4.5. Không tự biến field end-to-end thành hop-by-hop

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN

~~~

Đây là **request bất thường/sai chuẩn về mục đích của Connection option**. `Authorization` mang credentials cho tài nguyên đích; sender không được lợi dụng `Connection` để tuyên bố nó chỉ có nghĩa ở hop hiện tại. Nếu proxy và origin xử lý khác nhau, việc xác thực có thể bị sai lệch.

Một gateway an toàn nên **phát hiện và từ chối đầu vào sai/mâu thuẫn** theo chính sách, thay vì nghĩ rằng chỉ cần loại credentials khỏi hop sau là đủ. Tuy nhiên, khi xử lý một message có `Connection`, intermediary vẫn phải tuân thủ nghĩa vụ lọc các field được nêu nếu nó quyết định forward; không được cố giữ một field được nêu như thể `Connection` không tồn tại.

## 5. Vì sao “hop-by-hop” không có nghĩa “cứ bỏ header, giữ nguyên body”?

Các trường connection-specific có thể ảnh hưởng tới **cách byte HTTP/1.1 được đóng khung**. Nếu chỉ lọc header mà không biến đổi framing, bạn có thể làm sai content và thậm chí tạo nguy cơ bảo mật.

### 5.1. Content-Length xác định độ dài trong ngữ cảnh hợp lệ

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

Trong response thông thường này, content dài **5 byte ASCII**. `Content-Length` không phải một trường cần xóa vì nó “liên quan vận chuyển”. Nó có ngữ nghĩa xác định độ dài content và ảnh hưởng cách recipient tìm ranh giới message trong HTTP/1.1.

Nếu proxy giữ nguyên body `hello` và có thể truyền response bằng framing có `Content-Length: 5` hợp lệ, giá trị ấy có thể được giữ. Nếu proxy chuyển đổi content, ranh giới/framing phải được tái tạo phù hợp. Với method/status không có content như `204 No Content`, `304 Not Modified` hoặc response cho `HEAD`, phải áp dụng quy tắc riêng; **không suy rằng cứ có Content-Length là có body**.

### 5.2. Transfer-Encoding ở HTTP/1.1

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

~~~

Đây là **biểu diễn văn bản** cho message chunked. Trên wire HTTP/1.1, các dòng được phân cách bằng CRLF; body logic sau khi dechunk là năm byte `hello`, **không gồm `5`, `0` và các CRLF framing**.

Nếu gateway chuyển message này sang hop không dùng chunked:

- Nó phải **parse/dechunk** ở hop nhận.
- Nó phải tạo **body content đúng** ở hop gửi.
- Nó phải tạo framing hợp lệ cho phiên bản đầu ra, chẳng hạn `Content-Length: 5` nếu áp dụng HTTP/1.1 với độ dài đã biết, hoặc DATA frames nếu HTTP/2/3.
- Nó không được đơn giản xóa `Transfer-Encoding` mà vẫn gửi các dòng kích thước chunk như dữ liệu ứng dụng.

### 5.3. Content-Encoding là một lớp khác

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

Ở đây:

1. `Content-Type: application/json` nói biểu diễn là JSON.
2. `Content-Encoding: gzip` nói JSON bytes đã được mã hóa gzip, phải giải nén để đọc JSON.
3. `Transfer-Encoding: chunked` nói **message HTTP/1.1 được truyền theo chunked** trên hop hiện tại.

Nếu proxy chỉ **dechunk**, nó vẫn phải giữ metadata gzip vì byte content còn đang nén. Nếu proxy được phép **giải nén gzip**, nó phải cập nhật `Content-Encoding` và mọi metadata liên quan. **Transfer coding và content coding không thể đổi tên hoặc xóa thay nhau.**

### 5.4. Trường hợp nguy hiểm: cả Transfer-Encoding lẫn Content-Length

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

5
hello
0

~~~

Sender không được tạo HTTP/1.1 message mang đồng thời `Transfer-Encoding` và `Content-Length`. Đây là dấu hiệu framing mơ hồ, có thể được khai thác nếu front proxy và origin hiểu ranh giới message khác nhau.

Theo HTTP/1.1, khi cả hai xuất hiện, `Transfer-Encoding` được ưu tiên về framing; nhưng **không có nghĩa có thể chấp nhận bình thường và forward y nguyên**. Intermediary xử lý trường hợp này phải tuân thủ quy tắc loại `Content-Length` nhận được, dechunk/tái đóng khung phù hợp và có thể **từ chối** request để giảm nguy cơ request smuggling. Một gateway vững chắc thường từ chối thông điệp xung đột/thù địch trước khi tiếp tục.

## 6. Các tình huống qua proxy: không chỉ có lọc header

### 6.1. Forward proxy, reverse proxy và gateway khác nhau

| Vai trò | Điểm trung gian làm gì? | Ví dụ tác động lên field |
|---|---|---|
| **Forward proxy** | Client chủ động gửi request qua proxy để tới một đích khác | Xử lý absolute-form request target, tạo lại `Host` khi forward, lọc connection-specific fields |
| **Reverse proxy** | Nhận request như một điểm công khai đại diện cho origin | Chọn upstream, có thể rewrite authority, thêm metadata proxy, lọc các tùy chọn hop |
| **Gateway** | Đóng vai trò chuyển giao thức/giao diện giữa các hệ thống | Chuyển HTTP/1.1 ↔ HTTP/2/3, tạo framing và field block hợp lệ |
| **Cache/CDN** | Có thể trả một response đã lưu hoặc lấy từ origin | Diễn giải `Cache-Control`, `Vary`, `Age` và validators; không nhất thiết forward request |

Không nên viết logic “mọi proxy đều phải chuyển tất cả end-to-end fields đến origin” nếu proxy đang trả response từ cache hoặc đã được ủy quyền xử lý xác thực. Cần xác định **vai trò hợp lệ** trước.

### 6.2. Forward proxy và absolute-form

Client gửi qua forward proxy HTTP/1.1:

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: wrong.example
Accept: application/json

~~~

Đây là ví dụ cố ý chứa **Host không khớp request-target**. Khi nhận absolute-form request-target, proxy phải xác định authority từ **URI tuyệt đối** và tạo lại `Host` phù hợp khi forward, thay vì tin giá trị `Host` mâu thuẫn. Một thông điệp forwarded sau xử lý có thể có:

~~~http
GET /items HTTP/1.1
Host: api.example:8080
Accept: application/json

~~~

Đây là **chuyển đổi thông tin đích**, không phải dấu hiệu `Host` thuộc danh sách hop-by-hop giống `Connection`. `Host` vẫn quan trọng cho authority của hop gửi mới.

### 6.3. CDN trả response thay origin

Client:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

CDN có bản HTML tiếng Việt nén gzip đã lưu, với:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
Age: 15
~~~

Đây chỉ là các field minh họa. CDN cần áp dụng quy tắc cache để kiểm tra freshness, `Vary`, validator và quyền tái sử dụng. Khi đáp ứng hợp lệ từ cache, **request không tới origin**, nhưng client vẫn nhận biểu diễn có ngữ nghĩa thích hợp.

### 6.4. Proxy biến đổi nội dung

Giả sử proxy thay đổi HTML để chèn banner (chỉ khi chính sách cho phép). Ngoài byte nội dung, nó phải đánh giá tác động lên:

- `Content-Length` hoặc framing mới.
- `Content-Encoding` nếu trước đó nén gzip/Brotli hoặc proxy thay coding.
- `ETag` mạnh, `Last-Modified`, các điều kiện cache/validator.
- `Content-Range` nếu response liên quan range requests.
- Integrity/digest fields hoặc chữ ký thông điệp, nếu có.
- `Cache-Control: no-transform` khi áp dụng và các hạn chế bảo toàn representation.

**Không đổi body mà để metadata cũ**. Cũng không thể suy “proxy thấy field end-to-end thì tuyệt đối không được transform”: quyền transform phụ thuộc chuẩn và hợp đồng.

## 7. `Via` và `Forwarded`: thông tin **về** proxy không phải `Connection`

Đây là chỗ nhiều người nhầm: field do proxy thêm không đồng nghĩa field chỉ có ý nghĩa trên kết nối hiện tại.

### 7.1. Via: nhận diện các intermediary tham gia chuỗi HTTP

Một proxy có thể thêm thông tin về bản thân vào `Via` theo quy tắc HTTP. Ví dụ:

~~~http
Via: 1.1 edge-proxy
~~~

Nếu qua nhiều proxy, `Via` có thể cho thấy chuỗi các HTTP recipients/intermediaries. Mục đích là **thông tin về việc chuyển tiếp**, phục vụ chẩn đoán và ngăn vòng lặp. Nó **không phải** một field connection-specific cần xóa chỉ vì chứa từ “proxy”.

`Via` có ngữ pháp và nghĩa vụ của intermediary theo HTTP Semantics. Khi vận hành, đừng dựa vào một token `Via` tự khai báo như chứng cứ xác thực danh tính proxy; hãy kết hợp cấu hình network/trust.

### 7.2. Forwarded và X-Forwarded-*: mô tả đích/client gốc

Một reverse proxy có thể sử dụng:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=api.example
~~~

Hoặc các trường thực tế ngoài chuẩn như:

~~~http
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

Các giá trị minh họa nói rằng proxy tuyên bố có thông tin về client/protocol/host ở hop trước. Nhưng **client bên ngoài cũng có thể tự gửi các field cùng tên**. Một ứng dụng chỉ nên tin chúng khi:

1. Request đến từ proxy nằm trong **trust boundary** đã cấu hình.
2. Proxy biên đã **loại hoặc chuẩn hóa** giá trị do client không tin cậy gửi.
3. Chuỗi nhiều hop được diễn giải theo một thuật toán đã thống nhất, không lấy tùy tiện mục đầu/cuối.
4. Host, scheme và địa chỉ liên quan tiếp tục được kiểm tra theo policy đích.

Không dùng `Forwarded` hoặc `X-Forwarded-Host` chưa xác thực để tạo URL đặt lại mật khẩu, `Location` redirect, tenant routing hoặc kiểm soát truy cập.

### 7.3. Vì sao `Via` và `Forwarded` khác `Connection`?

| Field | Mục tiêu | Phạm vi quyết định |
|---|---|---|
| `Connection` | Tùy chọn của kết nối HTTP/1.x hiện tại | Bắt buộc xử lý/loại tại hop boundary |
| `Via` | Thông tin về những HTTP intermediary đã tham gia chuyển tiếp | Có thể được thêm/cập nhật qua các hop theo chuẩn |
| `Forwarded` | Thông tin do proxy khai báo về client/host/protocol trước đó | Chỉ đáng tin theo cấu hình proxy và chính sách kiểm chứng |
| `X-Forwarded-*` | Quy ước triển khai để truyền thông tin gốc | Không tự chuẩn hóa hay đáng tin vì có tiền tố “Forwarded” |

**Một field chứa thông tin “theo từng hop” trong ý nghĩa nghiệp vụ không có nghĩa nó là connection option theo `Connection`.** Phải xét quy định riêng của field và trách nhiệm của intermediary.

## 8. Bảo mật credentials khi đi qua nhiều hop

### 8.1. `Authorization` là credentials của tài nguyên, không mặc định hop-only

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Một reverse proxy có thể:

- Forward token tới origin qua kết nối bảo vệ, nếu kiến trúc yêu cầu origin xác thực.
- **Xác thực token tại edge** và truyền một khẳng định danh tính qua cơ chế **được bảo vệ, được ủy quyền** tới backend.
- Từ chối request ngay tại edge nếu không hợp lệ.

Trong mọi lựa chọn, phải có ranh giới tin cậy rõ. Nếu edge bỏ `Authorization` nhưng backend vẫn dùng một header `X-User-ID` do client có thể tự tạo, việc phân quyền rất nguy hiểm. Ngược lại, chuyển nguyên Bearer token qua nhiều hop không tin cậy hoặc log token cũng là rủi ro.

### 8.2. `Proxy-Authorization` thuộc xác thực proxy

Ở kiến trúc có forward proxy, `Proxy-Authorization` dành cho **proxy cần xác thực**, còn `Authorization` dành cho **origin**. Chúng có quy tắc khác nhau; proxy không được vô tình làm lộ credentials của proxy tới origin hoặc proxy khác không được phép.

Không gộp hai trường vào danh sách cứng “bỏ hết mọi trường bắt đầu Proxy-”. Cần tuân thủ ngữ nghĩa authentication và cấu hình chính sách cho từng hop.

### 8.3. `Cookie` và `Set-Cookie` không phải trường chỉ dành cho kết nối

~~~http
Cookie: sid=REDACTED; theme=dark
~~~

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
Set-Cookie: theme=dark; Path=/
~~~

Cookie có thể được client tự gửi theo scope và cookie policy, và `Set-Cookie` có thể được server gửi để cập nhật trạng thái lưu của user agent. Chúng **không được loại chỉ vì qua một proxy**, nhưng gateway/cache vẫn phải bảo vệ dữ liệu cá nhân và các trường này theo hợp đồng.

Đặc biệt, **không gộp nhiều dòng `Set-Cookie` thành một danh sách ngăn cách bằng dấu phẩy**. Cú pháp `Expires` thậm chí có dấu phẩy trong ngày; cách “join mọi header trùng tên” là không an toàn.

### 8.4. Redirect tạo một request mới, không phải forward cùng hop

Nếu server trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

Client có thể xem xét tạo request mới theo redirect policy; **đây không phải cùng một message được proxy chuyển từ hop này sang hop kia**. Nếu origin mới khác, không tự chuyển `Authorization`, cookie hay body chứa secrets sang đích mới. `307` yêu cầu giữ method nếu tự follow, nhưng không cấp quyền chia sẻ credentials.

Phân biệt **forwarding qua intermediary** và **redirect tạo request mới** giúp tránh rò token khi debug hành trình nhiều bước.

## 9. Cache, Vary, Age và Date: intermediary **xử lý** ngữ nghĩa end-to-end

Một cache không chỉ là đường ống chép byte. Nó là thành phần HTTP có trách nhiệm xem các chỉ thị lưu và lựa chọn response.

### 9.1. Cache-Control không điều khiển kết nối TCP

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Encoding
ETag: "guide-v4-gzip"
Content-Type: text/html
Content-Encoding: gzip
~~~

- `Cache-Control` nói cách response được lưu/tái sử dụng theo quy tắc cache.
- `Vary` nói request field nào đã ảnh hưởng lựa chọn biểu diễn.
- `ETag` là validator để request có điều kiện.
- `Content-Encoding` mô tả byte của biểu diễn.

Không field nào trong bốn field trên là `Connection: keep-alive`. `max-age=120` không bảo đảm socket tồn tại 120 giây.

### 9.2. CDN có thể thêm hoặc cập nhật Age

Response qua cache có thể có:

~~~http
Age: 25
Via: 1.1 edge-proxy
~~~

`Age` biểu thị tuổi ước tính của response theo HTTP caching, còn `Via` nêu intermediary. Việc giá trị thay đổi qua các hop không khiến chúng thành connection-specific headers: chúng phục vụ **ngữ nghĩa cache và thông tin chuyển tiếp**.

### 9.3. Request có Authorization cần quy tắc shared cache riêng

Shared cache không được tùy ý tái sử dụng response của request có `Authorization`; HTTP Caching định nghĩa các điều kiện ngoại lệ cho phép khi response có những chỉ thị cụ thể. Với dữ liệu người dùng nhạy cảm, API nên thiết lập chính sách rõ ràng, ví dụ:

~~~http
Cache-Control: private, no-store
~~~

Với request có `Cookie` hoặc response `Set-Cookie`, cũng không mặc định mọi cache bị cấm lưu; phải áp dụng quy tắc cache và tránh trộn dữ liệu giữa các principal. **`Vary: Cookie` không thay thế authentication, authorization hoặc cache policy an toàn.**

### 9.4. 304 Not Modified không mang content nhưng vẫn có field hữu ích

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v4-gzip"
Cache-Control: max-age=120
Vary: Accept-Encoding

~~~

`304` xác nhận điều kiện cache và không chứa response content. Những header trên vẫn có ý nghĩa để cache cập nhật metadata của biểu diễn đã lưu. Vì vậy, không đánh giá một field là hop-by-hop chỉ vì message hiện tại không có body.

## 10. HTTP/2 và HTTP/3: điều khiển kết nối không còn là `Connection`

HTTP/2 và HTTP/3 giữ ngữ nghĩa của nhiều HTTP fields, nhưng **field block và stream framing khác HTTP/1.1**.

| Chủ đề | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Start-line | Request line / status line | Pseudo-header `:method`, `:path`, `:status`... | Pseudo-header tương ứng |
| Tên field | So sánh case-insensitive; wire có thể viết hoa | Phải truyền lowercase | Phải truyền lowercase |
| `Connection` | Xác định connection options | **Bị cấm** | **Bị cấm** |
| `Keep-Alive`, `Proxy-Connection`, `Upgrade` | Có ngữ nghĩa/lịch sử trong HTTP/1.x | **Bị cấm** kiểu H1 | **Bị cấm** kiểu H1 |
| `Transfer-Encoding` | Có thể dùng chunked | **Bị cấm** | **Bị cấm** |
| `TE` | Dùng theo ngữ nghĩa H1, phải lưu ý `Connection` | Chỉ cho phép trong **request** với giá trị `trailers` | Ngoại lệ request `trailers` tương ứng |
| `Content-Length` | Có ngữ nghĩa độ dài và framing theo trường hợp | Có thể mang khi phù hợp, phải khớp content bytes | Tương tự |
| `Content-Encoding` | Có thể mô tả gzip/br | Vẫn là representation metadata | Vẫn là representation metadata |
| Điều khiển kết nối | Kết nối persistent/close, upgrade, framing H1 | Stream, frame, `GOAWAY`... | Stream và cơ chế QUIC, `GOAWAY`... |

### 10.1. Ví dụ field block HTTP/2 hợp lệ

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /reports
accept: application/json
te: trailers
~~~

Đây là **field block logic** do công cụ có thể hiển thị, không phải mã hóa byte thực của HTTP/2. `te: trailers` là **ngoại lệ** cho trường `TE` trong request H2; không có `connection: TE` ở đây.

### 10.2. Ví dụ không hợp lệ ở HTTP/2/3

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /reports
connection: keep-alive
transfer-encoding: chunked
~~~

Hai field `connection` và `transfer-encoding` bị cấm trong HTTP/2/3. Recipient/gateway không được nhận chúng như một cách tối ưu giữ kết nối hoặc chunking của HTTP/1.1. Đây là message malformed theo các quy tắc liên quan; không “fix” bằng cách đơn giản đọc chúng như trên HTTP/1.1.

### 10.3. Gateway chuyển đổi phiên bản phải làm gì?

Ví dụ client ↔ edge dùng HTTP/2, edge ↔ origin dùng HTTP/1.1:

1. Đọc pseudo-header H2 (`:method`, `:scheme`, `:authority`, `:path`), xác định target và tạo request-target/`Host` cho H1 đúng cú pháp.
2. Chuyển các field mang ngữ nghĩa ứng dụng/biểu diễn khi phù hợp.
3. Loại những field connection-specific không hợp lệ cho phiên bản đích.
4. Chuyển body từ DATA frames sang framing H1 hợp lệ (hoặc ngược lại).
5. Kiểm tra `Content-Length` nếu có và các điều kiện không có content.
6. Xử lý trailer theo khả năng của hai phía, không nhập nhằng với header quyết định framing.
7. Quản lý lifecycle riêng của kết nối H2 và H1, không suy `Connection: close` ở upstream tức phải đóng ngay kết nối client H2.

Đây là lý do một proxy chuyển đổi HTTP **phải hiểu giao thức**, không thể thực hiện bằng việc thay chuỗi `HTTP/1.1` thành `HTTP/2` và copy trường.

## 11. Sự cố bảo mật: xử lý header khác nhau giữa các tầng

### 11.1. Request smuggling do parsing không nhất quán

~~~http
POST /submit HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

5
hello
0

~~~

Nếu edge proxy xác định kết thúc request theo chunked, nhưng origin dùng `Content-Length` khác, dữ liệu dư hoặc thiếu có thể được ghép vào request tiếp theo. Đây là mô hình tổng quát của **HTTP request smuggling**.

Phòng vệ:

- Parser nghiêm ngặt ở mọi hop; từ chối framing mâu thuẫn.
- Không forward cả hai cách framing.
- Kiểm tra trùng/mâu thuẫn `Content-Length` và `Transfer-Encoding`.
- Dechunk/đóng khung lại khi đổi hop; không giữ byte transfer coding cũ như content.
- Kiểm thử sự nhất quán giữa CDN, ingress, gateway và origin khi nâng cấp.

### 11.2. Abuse của Connection option để bỏ credentials

~~~http
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN
~~~

Như đã phân tích, đây không phải cách hợp lệ để kiểm soát token. Nếu tầng A xác thực bằng `Authorization` rồi tầng B bỏ trường ấy trước khi forward nhưng tầng C lại tin một header nhận dạng khác, có thể sinh ra bất đồng kiểm soát truy cập.

**Giảm thiểu:** xác thực thông điệp theo một mô hình rõ; chỉ tin metadata danh tính do proxy được ủy quyền tạo trên kết nối bảo vệ; từ chối input bất thường; không để attacker tự kiểm soát quy tắc lọc credentials.

### 11.3. Host và Forwarded bị lợi dụng để đổi target

Nếu reverse proxy tạo URL tuyệt đối từ `Host` hoặc `X-Forwarded-Host` chưa xác thực, attacker có thể tác động `Location`, link reset password hoặc lựa chọn tenant. Cách giảm rủi ro:

- Allowlist authority hợp lệ theo ứng dụng/tenant.
- Proxy biên chuẩn hóa các forwarded fields từ nguồn tin cậy.
- Cấu hình public base URL cho luồng nhạy cảm.
- Kiểm tra host/scheme/port khi resolve redirect.

Đây là **trust boundary**, không phải chỉ đơn giản gắn nhãn `Host` là end-to-end rồi cho qua.

### 11.4. Header injection và giá trị trùng

Tên field HTTP **không phân biệt chữ hoa–thường**, nhưng cú pháp và khả năng gộp giá trị khác nhau:

- `Connection` là danh sách token; phải đọc mọi giá trị phù hợp.
- `Set-Cookie` là ngoại lệ, không gộp thành một danh sách dấu phẩy.
- `Host` trong HTTP/1.1 phải có đúng một dòng hợp lệ.
- `Content-Length` trùng/mâu thuẫn cần xử lý theo quy tắc framing, không chỉ chọn đại dòng đầu/cuối.
- `Authorization` và các field opaque không được bị chuẩn hóa giá trị tùy tiện.

Sự khác nhau giữa parser của proxy và origin có thể gây lỗi cả về bảo mật lẫn tương thích. Với input không hợp lệ, ưu tiên **từ chối rõ ràng**, không sửa ngầm theo một thứ tự không được chuẩn hóa.

## 12. Thực hành Java 11+: mô phỏng kế hoạch lọc field khi forward

Ví dụ sau minh họa cách một thành phần **đã có dữ liệu header được parse** có thể thu thập các tên được `Connection` liệt kê. Nó không kết nối mạng, không sửa byte HTTP và **không phải proxy hoàn chỉnh**.

~~~java
import java.net.http.HttpHeaders;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class HeaderForwardingScopeDemo {
    // Những tên field connection-specific cần xử lý riêng ở HTTP/1.1.
    private static final Set<String> HOP_NAMES = Set.of(
        "connection", "keep-alive", "proxy-connection",
        "te", "transfer-encoding", "upgrade"
    );

    static Set<String> namesToProcess(HttpHeaders headers) {
        Set<String> names = new LinkedHashSet<>(HOP_NAMES);

        // Chỉ dùng split(",") ở đây vì Connection là danh sách token.
        for (String line : headers.allValues("Connection")) {
            Arrays.stream(line.split(","))
                .map(String::trim)
                .filter(token -> !token.isEmpty())
                .map(token -> token.toLowerCase(Locale.ROOT))
                .forEach(names::add);
        }
        return names;
    }

    public static void main(String[] args) {
        HttpHeaders incoming = HttpHeaders.of(
            Map.of(
                "Connection", List.of("X-Hop-Trace, keep-alive"),
                "X-Hop-Trace", List.of("edge-17"),
                "Accept", List.of("application/json"),
                "Content-Type", List.of("application/json"),
                "Cache-Control", List.of("no-cache")
            ),
            (name, value) -> true
        );

        Set<String> hop = namesToProcess(incoming);
        List<String> otherNames = new ArrayList<>();

        incoming.map().forEach((name, values) -> {
            String lower = name.toLowerCase(Locale.ROOT);
            if (hop.contains(lower)) {
                System.out.println("PROCESS / REMOVE: " + name);
            } else {
                otherNames.add(name);
                System.out.println("NOT REMOVED AS HOP FIELD: " + name);
            }
        });
        System.out.println("Other names: " + otherNames);
    }
}
~~~

Kết quả về mặt ý tưởng:

- `Connection` và `X-Hop-Trace` được đánh dấu phải **xử lý/loại ở hop boundary**.
- `Accept`, `Content-Type` và `Cache-Control` **không** bị loại chỉ vì đi qua proxy.
- Danh sách `HOP_NAMES` nhận diện những field cần xử lý theo quy tắc H1, nhưng **không đủ** để xác định cách tạo một HTTP request/response mới.

### 12.1. Giới hạn của ví dụ

1. `HttpHeaders.of` chỉ dựng các giá trị ở mức API; nó **không xác nhận wire message hợp lệ**.
2. Dùng `String.split(",")` chỉ để **minh họa ngữ pháp danh sách token của Connection**; parser production cần xác thực token, giá trị rỗng, giới hạn byte và các trường không hợp lệ.
3. `namesToProcess` **không** được dùng để tự động loại `Host` hoặc `Authorization` nếu chúng bị attacker đưa vào `Connection`; message như vậy cần validation/rejection theo policy và chuẩn.
4. Nó không thực hiện framing conversion: `Transfer-Encoding: chunked` cần dechunk/reframe, không chỉ xóa dòng header.
5. Nó không xử lý `Set-Cookie`, trailer, forwarded fields, signature/integrity, authentication hoặc cache. Mỗi loại có quy tắc riêng.
6. Trên HTTP/2/3, field `Connection` và các connection-specific fields kiểu H1 bị cấm; **không chạy mô hình lọc H1 như thể chúng là H2 fields hợp lệ**.

### 12.2. Java HttpClient có tự quản lý kết nối

Một request Java hiện đại thường chỉ nêu dữ liệu ứng dụng:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://api.example/reports"))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

JDK HTTP client quản lý framing, pooling và nhiều connection-specific headers theo hợp đồng API. Không nên tự thêm `Connection: keep-alive` hay `Transfer-Encoding: chunked` vào request thông thường để tối ưu hiệu năng; chúng có thể bị thư viện hạn chế và còn phụ thuộc phiên bản đã thương lượng.

## 13. Quy trình debug qua nhiều hop

Một lỗi “header biến mất” chỉ có thể phân tích đúng sau khi xác định **header nào**, **hướng nào** và **hop nào**.

### 13.1. Các bước điều tra

1. **Đánh dấu đường đi**: browser → CDN → gateway → origin; response đi ngược qua các tầng nào?
2. **Ghi phiên bản mỗi hop**: HTTP/1.1, HTTP/2, HTTP/3; có downgrade/upgrade ở gateway không?
3. **Xác định trường và ngữ nghĩa**: target/authority, authentication, representation, cache, connection, trailer.
4. **Kiểm tra `Connection` chỉ trên H1**: mọi option và field được nêu đã được loại đúng trước khi forward chưa?
5. **Kiểm tra framing**: `Content-Length`, `Transfer-Encoding`, chunked, body bytes; có tái đóng khung khi đổi phiên bản không?
6. **Kiểm tra biến đổi**: proxy có giải nén, rewrite Location, cache, thay authority hoặc gắn forwarded fields không?
7. **Kiểm tra trust**: `Authorization`, `Cookie`, `Forwarded`, `X-Forwarded-*` có đúng nguồn và phạm vi không?
8. **Kiểm tra trạng thái/cache**: status code, `Vary`, `ETag`, `Cache-Control`, `Age`; có trả từ cache thay vì origin không?
9. **Đối chiếu hai phía của từng hop**, không chỉ nhìn một bản access log. Che token/session ID trong bản ghi.

### 13.2. Bảng triệu chứng

| Triệu chứng | Điều cần kiểm tra | Cách hiểu thường đúng |
|---|---|---|
| `X-Hop-Trace` không xuất hiện ở origin | `Connection: X-Hop-Trace` từ client | Proxy làm đúng khi bỏ field chỉ dành cho hop |
| `Accept-Encoding` biến mất ở origin | Proxy/content negotiation/recompression policy | Không mặc định field này là hop-by-hop; cần xác định vì sao bị đổi |
| Client nhận byte chunk-size như text | `Transfer-Encoding` ở H1 và framing conversion | Proxy bỏ header nhưng không dechunk body |
| H2 stream bị lỗi malformed message | `connection`, `keep-alive`, `transfer-encoding` | Field connection-specific H1 đã lọt vào H2 |
| `Content-Length` không khớp body | Biến đổi/nén/dechunk ở proxy | Framing/metadata không được tái tạo |
| Request nhận `400` ở edge | `Host` trùng, framing xung đột, Connection options không hợp lệ | Gateway từ chối input sai là hành vi mong đợi |
| Token hợp lệ nhưng origin từ chối | `Authorization`, auth termination policy | Edge có thể đã xác thực hoặc bỏ token; cần thống nhất mô hình trust |
| Client nhận dữ liệu của user khác | Shared cache, `Authorization`, `Cookie`, `Cache-Control` | Sai policy cache/authorization, không phải lỗi keep-alive |
| `X-Forwarded-Host` chứa domain lạ | Trusted proxy chain, client-injected fields | Không được tin forwarded fields chưa được biên chuẩn hóa |
| Response gzip lỗi JSON parser | `Content-Encoding` và body thực qua các hop | Proxy biến đổi body nhưng giữ metadata không phù hợp |
| `Via` thay đổi giữa các lần gọi | Chuỗi intermediary/caching | Via là thông tin chuyển tiếp, không giống Connection |
| HTTP/1.1 liên tục đóng socket | `Connection: close`, framing, idle timeout | Không đồng nghĩa user bị logout hoặc cookie hết hạn |

### 13.3. Ví dụ transcript qua hai hop

**Hop A — request client gửi:**

~~~http
GET /data HTTP/1.1
Host: api.example
Connection: X-Hop-ID
X-Hop-ID: client-proxy
Accept: application/json
Accept-Encoding: gzip

~~~

**Hop B — proxy gửi origin:**

~~~http
GET /data HTTP/1.1
Host: api.example
Accept: application/json
Accept-Encoding: gzip
Via: 1.1 edge-proxy

~~~

Điểm đáng chú ý là `X-Hop-ID` bị loại, nhưng `Via` được thêm theo ngữ nghĩa riêng của intermediary. `Accept-Encoding` vẫn cần để origin có thể chọn biến thể gzip khi phù hợp. Nếu response từ origin được cache tại proxy, luồng request sau có thể không đến origin; vẫn phải đúng cache semantics.

## 14. Bài tập thực hành có lời giải

### Bài A — Field nào bị loại khi forward?

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Local-Debug
X-Local-Debug: edge-only
Accept: application/json

~~~

**Hỏi:** Proxy forward sang origin có giữ `X-Local-Debug` không? `Accept` thì sao?

**Lời giải:** Phải bỏ `Connection` và `X-Local-Debug`; `Accept` vẫn mang ngữ nghĩa client chấp nhận JSON nên không bị bỏ chỉ vì đi qua một hop.

### Bài B — Không phân biệt hoa–thường

~~~http
Connection: x-edge-flag
X-Edge-Flag: 1
~~~

**Hỏi:** Hai tên có khớp không?

**Lời giải:** Có. HTTP field names và connection option token được so sánh không phân biệt chữ hoa–thường. Proxy phải xử lý `X-Edge-Flag` như field được Connection nêu.

### Bài C — Nhầm End-to-end với copy mọi byte

Proxy nhận response gzip, giải nén và gửi JSON thô nhưng giữ:

~~~http
Content-Encoding: gzip
Content-Length: 70
~~~

**Hỏi:** Cách làm này đúng không?

**Lời giải:** Sai. `Content-Encoding` và độ dài content phải khớp byte mà client thực nhận. Proxy có thể cần sửa metadata/framing, validator và các điều kiện cache khi biến đổi; không được giữ nguyên các field khiến thông điệp mâu thuẫn.

### Bài D — Connection: close qua proxy

Client gửi request HTTP/1.1 với `Connection: close` tới proxy; proxy kết nối origin bằng một pool persistent.

**Hỏi:** Có bắt buộc proxy cũng gửi `Connection: close` tới origin?

**Lời giải:** Không. `close` liên quan kết nối client–proxy. Proxy quản lý kết nối upstream độc lập và tạo connection options phù hợp cho hop của nó.

### Bài E — HTTP/2 nhận Connection

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /data
connection: keep-alive
~~~

**Hỏi:** Có hợp lệ không?

**Lời giải:** Không. HTTP/2 cấm `Connection` và connection-specific fields kiểu H1. Endpoint cần dùng cơ chế frame/stream riêng, không dùng `Connection: keep-alive`.

### Bài F — Ngoại lệ TE ở HTTP/2

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /stream
te: trailers
~~~

**Hỏi:** Có cần thêm `connection: TE` như HTTP/1.1 không?

**Lời giải:** Không. `TE: trailers` là ngoại lệ trong HTTP/2 request. `Connection` bị cấm; nếu thêm thì message không hợp lệ.

### Bài G — TE khác Accept-Encoding

Request có `TE: trailers` và `Accept-Encoding: gzip`.

**Hỏi:** Trường nào cho biết client có thể nhận content gzip?

**Lời giải:** `Accept-Encoding`. `TE` phục vụ transfer/trailer theo ngữ cảnh kết nối; không thay `Accept-Encoding`.

### Bài H — Chuyển chunked sang HTTP/2

Proxy nhận response H1 chunked, xóa `Transfer-Encoding` rồi gửi toàn bộ dòng `5`, `hello`, `0` vào một H2 DATA frame.

**Hỏi:** Điều này đúng không?

**Lời giải:** Sai. Proxy phải dechunk và chỉ gửi **byte content** (trong ví dụ là `hello`) qua H2 DATA frames, tạo field block hợp lệ của H2. Chunk markers của H1 không phải application content.

### Bài I — Transfer-Encoding và Content-Length cùng có mặt

~~~http
POST /submit HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 120
~~~

**Hỏi:** Có được chọn đại Content-Length để không cần giải mã chunked không?

**Lời giải:** Không. Sender không được tạo message có cả hai. Gateway nên từ chối input mâu thuẫn hoặc xử lý theo quy tắc framing rất nghiêm ngặt; không forward với hai cách hiểu khác nhau vì nguy cơ request smuggling.

### Bài J — Via có phải Connection-specific?

~~~http
Via: 1.1 edge-proxy
~~~

**Hỏi:** Vì thông tin được thêm bởi proxy, có phải xóa nó ở hop kế tiếp như `Connection` không?

**Lời giải:** Không. `Via` mang thông tin về chuỗi intermediary và có quy tắc riêng; nó không tự trở thành một field connection-specific chỉ vì proxy tạo ra.

### Bài K — Forwarded có tự đáng tin?

Client bên ngoài gửi:

~~~http
X-Forwarded-Host: admin.example
~~~

**Hỏi:** Backend có thể dùng ngay giá trị này để cấp quyền vào tenant admin không?

**Lời giải:** Không. Field có thể bị client giả mạo. Chỉ tin những giá trị đã được proxy tin cậy chuẩn hóa, cùng kiểm tra authority/tenant và authentication/authorization độc lập.

### Bài L — Cache không forward request

CDN phục vụ một bản đã cache hợp lệ theo `Vary: Accept-Language` mà không gọi origin.

**Hỏi:** Có vi phạm việc `Accept-Language` có ngữ nghĩa end-to-end không?

**Lời giải:** Không. Cache được phép trả một response hợp lệ theo HTTP Caching mà không chuyển tiếp request, miễn là đã xét đúng `Vary`, freshness, authorization và các điều kiện liên quan.

### Bài M — Cookie và Set-Cookie

Response từ origin có hai dòng:

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/
~~~

**Hỏi:** Gateway có thể gộp thành một dòng bằng dấu phẩy để “tối ưu” không?

**Lời giải:** Không. `Set-Cookie` có quy tắc cú pháp riêng; gộp comma-separated có thể làm hỏng cookie. Giữ riêng từng giá trị theo giao thức và API thư viện.

### Bài N — Authorization được proxy kiểm tra

Edge proxy xác thực Bearer token và không forward nguyên token tới origin, thay vào đó gửi danh tính trong một kênh upstream được kiểm soát.

**Hỏi:** Điều này có tự vi phạm “end-to-end field” không?

**Lời giải:** Không tự động. Proxy có thể được ủy quyền làm authentication service, nhưng phải có **hợp đồng tin cậy và bảo mật** giữa proxy–origin, không để client tự giả metadata danh tính. Nếu origin cần kiểm tra token trực tiếp, không được bỏ token mà không thay bằng cơ chế được thiết kế rõ ràng.

### Bài O — Đóng connection có xóa phiên đăng nhập?

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 2

OK
~~~

**Hỏi:** Client có phải xóa cookie/session sau response?

**Lời giải:** Không. `Connection: close` chỉ nói về lifetime kết nối H1 hiện tại. Cookie/session và quyền đăng nhập do cơ chế ứng dụng và các trường như `Set-Cookie` quản lý.

## 15. Checklist và nguồn tham khảo

Khi phân biệt trường chuyển tiếp đầu cuối với trường theo từng kết nối, hãy nhớ **ba lớp trách nhiệm**:

~~~text
1. MESSAGE SEMANTICS
   method, status, Accept, Content-Type, Authorization,
   Cookie, Cache-Control, ETag, Location...
   => Giữ đúng ý nghĩa theo vai trò của intermediary.

2. HOP / CONNECTION CONTROL
   HTTP/1.1: Connection options, Keep-Alive, Upgrade,
   TE, Transfer-Encoding...
   => Xử lý / loại ở hop boundary, tái tạo nếu cần.

3. FRAMING / PROTOCOL CONVERSION
   Content-Length, chunked, HTTP/2 DATA frames, HTTP/3 streams
   => Chuyển đổi byte và ranh giới đúng giao thức.
~~~

Checklist ngắn:

1. **Đúng phạm vi:** Trường này có ý nghĩa với tài nguyên/biểu diễn hay chỉ kết nối giữa hai HTTP peers?
2. **Đúng phiên bản:** HTTP/1.1 có thể mang `Connection`; HTTP/2/3 cấm các trường connection-specific kiểu H1.
3. **Đúng bước lọc:** Intermediary đã parse tất cả `Connection` và bỏ các field được nêu cùng chính `Connection` chưa?
4. **Đúng byte:** Có dechunk/reframe khi chuyển hop và sửa metadata nếu biến đổi body không?
5. **Đúng tin cậy:** `Authorization`, `Cookie`, `Forwarded`, `X-Forwarded-*` có được xử lý theo chính sách và nguồn đáng tin không?
6. **Đúng cache:** `Cache-Control`, `Vary`, `Age`, `ETag` có được diễn giải thay vì chỉ sao chép/bỏ đi không?
7. **Đúng thời điểm:** Đừng nhầm đóng kết nối với logout hay retry, và đừng nhầm redirect là proxy forwarding.

**Kết luận:** Thông tin end-to-end cần được giữ **ngữ nghĩa đúng** qua hệ thống HTTP, nhưng không nhất thiết được copy y nguyên qua mọi proxy. Thông tin connection-specific chỉ thuộc **kết nối hiện tại**, nên phải được xử lý tại ranh giới từng hop. Một gateway tốt không chỉ lọc tên field mà còn hiểu framing, phiên bản giao thức, cache và ranh giới bảo mật.

### Nguồn quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics, mục 7.6: Message Forwarding](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6): trách nhiệm của intermediary và việc chuyển tiếp message.
- [RFC 9110 — mục 7.6.1: Connection](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1): connection options, loại các trường được nêu và giới hạn sử dụng.
- [RFC 9110 — mục 6: Message Abstraction](https://www.rfc-editor.org/rfc/rfc9110.html#section-6): cấu trúc message, content và trailer fields.
- [RFC 9110 — mục 8: Representation Data and Metadata](https://www.rfc-editor.org/rfc/rfc9110.html#section-8): `Content-Type`, `Content-Encoding` và validators.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Transfer-Encoding`, `Content-Length`, persistent connections và an toàn khi parse.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): connection-specific header restrictions, `TE: trailers`, field blocks, DATA frames và streams.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): QUIC streams, field sections và quy tắc về connection-specific fields.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, `Age`, validators và cách cache chọn response.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): cú pháp và mô hình thông tin do proxy chuyển tiếp.
- [RFC 6455 — WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): ví dụ kết nối HTTP/1.1 sử dụng `Upgrade`.
