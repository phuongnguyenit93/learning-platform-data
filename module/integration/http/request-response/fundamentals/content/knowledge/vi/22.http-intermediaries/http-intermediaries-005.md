# Forwarded và các trường X-Forwarded-*: nguồn gốc, giao thức và địa chỉ gọi

Client gọi `https://api.example/v1/orders/42`. Request đi qua CDN, reverse proxy rồi API gateway trước khi tới service xử lý đơn hàng. Service nhìn thấy kết nối TCP đến từ gateway, chứ không phải địa chỉ IP của client; kết nối nội bộ cũng có thể dùng HTTP trong khi người dùng bên ngoài đã dùng HTTPS. Làm sao service biết **địa chỉ của bên gọi trước đó**, **scheme công khai**, **host mà client yêu cầu** để ghi log, định tuyến, xây URL hoặc áp dụng chính sách?

HTTP có trường chuẩn **`Forwarded`** (RFC 7239) và hệ sinh thái còn sử dụng các trường quy ước **`X-Forwarded-For`**, **`X-Forwarded-Proto`**, **`X-Forwarded-Host`** cùng một số biến thể. Chúng mô tả những gì proxy biết về request ở các chặng trước. Nhưng **đây không phải chứng cứ xác thực**. Client có thể tự gửi những dòng giống hệt proxy; nếu server tin chúng vô điều kiện, attacker có thể giả địa chỉ gọi, tạo redirect đến host khác, né rate limit hoặc tác động phân quyền.

Bài thuộc chương **Trung gian HTTP** trong mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mô-đun hướng đến việc hiểu hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Nội dung dưới đây tập trung vào **ngữ nghĩa các trường chuyển tiếp, cách bảo toàn thông tin công khai và cách xác định ranh giới tin cậy**.

Sau bài học, bạn có thể:

- Giải thích vì sao `remote address` của backend thường là proxy, **không đồng nghĩa IP của người dùng cuối**.
- Phân biệt tham số chuẩn `for`, `by`, `host`, `proto` của `Forwarded` với các trường `X-Forwarded-*` phổ biến.
- Đọc chuỗi nhiều proxy và hiểu khi nào phép suy từ phải sang trái có ích, khi nào **không xác định được client gốc**.
- Phân biệt `proto=https` (scheme trước một proxy) với **HTTP/1.1, HTTP/2, HTTP/3** và với TLS trên kết nối backend.
- Xử lý IPv4, IPv6, port, giá trị `unknown`, obfuscated identifier, dấu phẩy và giá trị có quote.
- Thiết kế một **trusted proxy boundary**: nhận đúng peer kết nối, lọc dữ liệu client tự khai, chỉ tin metadata do gateway được phép tạo.
- Phân tích ảnh hưởng tới `Host`/`:authority`, `Location`, cookie `Secure`, HSTS, CORS, cache, rate limiting và tracing.
- Nhận diện lỗi và giả mạo header trong hệ thống đa tầng; mô phỏng nguyên tắc xử lý bằng Java 11 **không gửi request mạng**.

## 1. Vì sao backend không tự biết địa chỉ và URL của client?

Giả sử một request đi qua ba điểm trung gian:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.77"] -->|"HTTPS"| E["CDN edge<br/>192.0.2.10"]
    E -->|"HTTPS"| G["Gateway<br/>203.0.113.20"]
    G -->|"HTTP/1.1"| O["Orders backend"]
~~~

Các địa chỉ trong sơ đồ thuộc những dải **dành cho tài liệu**, không phải địa chỉ thật.

Khi backend nhận một HTTP request trên kết nối từ gateway, những điều backend có thể quan sát trực tiếp gồm:

- **Socket peer:** địa chỉ của gateway mà backend thật sự kết nối/nhận kết nối, ví dụ `203.0.113.20`.
- **HTTP request target:** URI/path và field mà gateway đã tạo cho hop backend.
- **Scheme của kết nối hiện tại:** nếu upstream dùng HTTP cleartext, kết nối của backend không có TLS dù client đã dùng HTTPS ở phía ngoài.
- **Dữ liệu do gateway khai báo:** những field kiểu `Forwarded`, `X-Forwarded-*`, nếu có.

Không có quy tắc transport nào tự gửi địa chỉ của client từ kết nối C→E qua hai kết nối mới E→G và G→O. **Mỗi hop có peer riêng**. Nếu muốn bảo toàn thông tin về các hop trước, proxy phải tạo một thông điệp bổ sung với ngữ nghĩa rõ ràng.

### 1.1. Bốn khái niệm cần tách biệt

| Thông tin | Trả lời câu hỏi | Bằng chứng có thể dựa vào |
|---|---|---|
| **Remote peer** | Ai đang kết nối trực tiếp với server này? | Socket/transport, kèm xác thực peer nếu có |
| **Previous-hop node** | Proxy nhận request từ node nào ở hop trước? | Quan sát của proxy đang được tin cậy |
| **Public origin** | User agent yêu cầu tài nguyên qua scheme/authority nào? | Target URI, TLS/HTTP context tại trusted edge |
| **Authenticated principal** | Caller đã được xác thực là ai và có quyền gì? | Session, token, mTLS identity hoặc cơ chế auth được phép |

**Client IP không tự là authenticated principal.** Một IP có thể đại diện cho NAT, forward proxy hoặc nhiều người dùng; một người dùng cũng có thể thay IP. `Forwarded: for=...` không thay thế `Authorization` hoặc authorization của tài nguyên.

### 1.2. Forwarded metadata là lời khai của một intermediary

~~~text
Quan sát thực ở edge:
  Remote peer = 198.51.100.77
  Public request = https://api.example/v1/orders/42

Metadata edge có thể tạo cho upstream:
  Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Backend có thể dùng metadata ấy **chỉ khi tin đúng proxy gửi nó**. Nếu backend nhận đúng chuỗi trên từ một socket client Internet không kiểm soát, nó không có cơ sở xác thực sự thật của các giá trị.

## 2. `Forwarded` theo RFC 7239: một field, nhiều tham số

RFC 7239 định nghĩa một trường HTTP chuẩn mang thông tin về những intermediary và request trước đó:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Một phần tử (*element*) của `Forwarded` có các tham số ngăn cách bằng dấu chấm phẩy. Nhiều phần tử tương ứng với những bước trong chuỗi chuyển tiếp có thể được ngăn cách bằng dấu phẩy.

| Tham số | Ý nghĩa trong ngữ cảnh proxy | Ví dụ |
|---|---|---|
| `for` | Node đã gửi request **tới proxy** ở phía trước nó | `for=198.51.100.77` |
| `by` | Node/interface của proxy **nhận request** tại hop tương ứng | `by=192.0.2.10` |
| `host` | Thông tin host/authority của request trước khi proxy chuyển tiếp | `host=api.example` |
| `proto` | Scheme/protocol được dùng để thực hiện request **tới proxy** ở hop ấy | `proto=https` |

Mặc dù RFC 7239 dùng từ “protocol” cho `proto`, với HTTP ngữ nghĩa thực tế thường là **URI scheme** như `http` hoặc `https`. `proto=https` **không có nghĩa “backend nhận HTTP/2”**, và cũng không khẳng định tất cả các kết nối nội bộ dùng TLS.

### 2.1. `for`: node ở phía gọi đến một proxy

~~~http
Forwarded: for=198.51.100.77
~~~

Nếu một trusted edge trực tiếp quan sát peer `198.51.100.77` rồi tạo field này, giá trị có thể giúp downstream hiểu **địa chỉ peer trước edge**. Nhưng nếu client trước edge là một forward proxy/NAT, đó **không nhất thiết là địa chỉ thật của thiết bị người dùng**.

RFC cho phép các dạng không phải IP literal:

~~~http
Forwarded: for=unknown
Forwarded: for=_hidden-client
~~~

`unknown` nêu rằng địa chỉ node không xác định hoặc không được tiết lộ. Tên bắt đầu `_` có thể biểu diễn một **obfuscated identifier**. Đừng parse cả hai thành IPv4 hoặc tự suy một danh tính con người từ chúng.

### 2.2. `by`: node nhận request tại intermediary

~~~http
Forwarded: for=198.51.100.77;by=192.0.2.10
~~~

`by` có thể nêu interface/node của intermediary **nhận request**. Nó hữu ích cho chẩn đoán topology, nhưng cũng là **thông tin tự khai**; không thể chỉ đọc một giá trị `by` để chứng minh một proxy đã thật sự tham gia.

### 2.3. `host`: authority trước khi proxy tạo request mới

~~~http
Forwarded: for=198.51.100.77;host=api.example
~~~

`host` trong `Forwarded` thường giúp backend biết **public authority** mà client đã dùng, đặc biệt khi gateway gửi upstream với `Host: orders.internal`. Nó khác `Host`/`:authority` của **request HTTP hiện tại**.

Nếu có port, giá trị cần tuân thủ ngữ pháp field:

~~~http
Forwarded: host="api.example:8443";proto=https
~~~

Với URI scheme, host và port phải được xử lý nhất quán; không tự tin `api.example` và `api.example:8443` là cùng origin.

### 2.4. `proto`: scheme trước proxy, không phải phiên bản HTTP

~~~http
Forwarded: for=198.51.100.77;proto=https
~~~

Điều này có thể đúng trong kiến trúc:

~~~text
Browser --HTTPS/HTTP/3--> Edge --HTTP/2/TLS--> Gateway
         Edge tạo proto=https
~~~

Không thể suy client dùng H1, H2 hay H3 từ `proto=https`. Scheme cho biết loại URI/giao thức trao đổi HTTP ở cấp request, còn **ALPN và HTTP protocol version** là thông tin kết nối cần quan sát riêng.

### 2.5. Không phải element nào cũng cần đầy đủ bốn tham số

Một element có thể chỉ có `for` hoặc chỉ có những tham số mà proxy biết và được phép tiết lộ:

~~~http
Forwarded: for=198.51.100.77
~~~

Không có `proto` nghĩa là **không có assertion về proto trong element đó**, không có nghĩa chắc chắn là `http`. Không có `host` nghĩa là không thể suy ra public host chỉ từ field này. **Thiếu thông tin phải dẫn tới lựa chọn có kiểm soát**, không được “đoán cho đủ”.

## 3. Cú pháp Forwarded: list, dấu chấm phẩy và quoted-string

Với field chuẩn `Forwarded`, dấu phân cách có nhiều cấp:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10;by=203.0.113.20
~~~

Đọc theo ý tưởng:

~~~text
Element 1:
  for   = 198.51.100.77
  proto = https
  host  = api.example

Element 2:
  for   = 192.0.2.10
  by    = 203.0.113.20
~~~

Trong ví dụ, dấu **phẩy** chia elements; dấu **chấm phẩy** chia tham số trong một element. Tuy nhiên, không được đơn giản `split(",")` rồi `split(";")` trên raw field và xem đó là RFC parser: dấu phân cách có thể xuất hiện **trong quoted-string**, và quoted-string còn có escape.

### 3.1. IPv6 và port thường cần dấu ngoặc kép

Một địa chỉ IPv6 với port:

~~~http
Forwarded: for="[2001:db8:cafe::17]:4711";proto=https;host="api.example:8443"
~~~

Các dấu `[ ]` phân định IPv6 literal, còn `4711` là port theo dạng node được mô tả. Dấu `"..."` quan trọng vì chuỗi chứa `:` và `[ ]` không phải một token đơn giản theo ngữ pháp field.

**Không dùng `split(":")` để lấy host/port**: IPv6 chứa nhiều dấu hai chấm. Và không tự parse `for=unknown` hoặc `for=_hidden` thành địa chỉ IP.

### 3.2. Tên tham số và kiểu giá trị

RFC quy định cú pháp và cách so sánh phù hợp cho các tên tham số. **Tên `for`/`proto` không phân biệt chữ hoa–thường** trong ngữ nghĩa đăng ký tham số; không suy toàn bộ giá trị sau dấu `=` cũng không phân biệt hoa–thường:

- DNS hostname và URI scheme có quy tắc so sánh riêng.
- Obfuscated identifier là dữ liệu mang ngữ nghĩa riêng, không phải chữ tự do được chuyển lowercase tùy tiện.
- Nếu có quoted-string/escape, parser phải xử lý theo đúng grammar trước khi validate.

Trong production, ưu tiên thư viện/parser RFC-compatible, giới hạn kích thước và **từ chối giá trị malformed** thay vì tự chọn một cách parse lenient không được kiểm chứng.

### 3.3. Field lines lặp

Trong HTTP/1.1 có thể nhận nhiều field lines cùng tên khi field cho phép list:

~~~http
Forwarded: for=198.51.100.77;proto=https
Forwarded: for=192.0.2.10
~~~

Một intermediary/recipient cần xử lý ngữ nghĩa danh sách của field này, bảo toàn thứ tự các elements theo quy tắc. **Không được giả định chỉ dòng đầu tiên hoặc dòng cuối là đúng**.

Trong HTTP/2/3, field names phải truyền chữ thường. Một giá trị logic được hiển thị:

~~~text
forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

chỉ là cách đọc dễ hiểu của field block, không phải các byte H2/H3 trên wire.

### 3.4. Chuẩn cú pháp không tự tạo bằng chứng

Ngay cả một header được parse đúng 100%:

~~~http
Forwarded: for=127.0.0.1;proto=https;host=admin.example
~~~

vẫn có thể là **dữ liệu do attacker gửi**. Parser chỉ trả lời “chuỗi hợp lệ theo grammar không?”, không trả lời “ai đã quan sát nó?” hay “người gửi có quyền khai báo hay không?”.

## 4. Bộ trường X-Forwarded-* thông dụng và những giới hạn

Trước `Forwarded` chuẩn, nhiều proxy đã sử dụng các trường tự phát triển. Các convention **`X-Forwarded-*`** vẫn phổ biến trong hạ tầng, nhưng không có một ngữ pháp tổng thể chung đảm bảo mọi triển khai hiểu giống nhau.

~~~http
X-Forwarded-For: 198.51.100.77
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

| Tên trường | Ý nghĩa thường được triển khai | Lưu ý |
|---|---|---|
| `X-Forwarded-For` | Danh sách các node/IP của những hop trước | Cú pháp chuỗi, khoảng trắng, IPv6, port và thứ tự phụ thuộc proxy; phải có trust model |
| `X-Forwarded-Proto` | Scheme bên ngoài, thường `http` hoặc `https` | Không phải phiên bản HTTP, không tự chứng minh TLS |
| `X-Forwarded-Host` | Authority/host ban đầu client yêu cầu | Có thể bị client giả mạo; có thể kèm port |
| `X-Forwarded-Port` | Port public theo quy ước triển khai | Không có ý nghĩa/định dạng đồng nhất toàn hệ sinh thái |
| `X-Real-IP` | Thường nêu một địa chỉ client do proxy khai báo | Không có chuẩn chung; không tự đáng tin hơn `X-Forwarded-For` |
| `X-Forwarded-Ssl` / tên tương tự | Tín hiệu TLS legacy của một số hệ thống | Không đồng nhất với `X-Forwarded-Proto` và không nên suy quy tắc chung |

**RFC 6648** khuyến nghị tránh tạo mới tiền tố phân loại kiểu `X-` vì dễ gây khó khăn khi tiêu chuẩn hóa và tương thích. Điều đó **không có nghĩa** mọi triển khai cũ mang `X-Forwarded-*` phải bị coi là HTTP sai hoặc bị đổi tên ngay. Hãy dùng hợp đồng proxy hiện hữu có kiểm soát; khi thiết kế mới, cân nhắc `Forwarded` chuẩn hoặc một cơ chế identity chuyên biệt.

### 4.1. X-Forwarded-For thường là một danh sách

~~~http
X-Forwarded-For: 198.51.100.77, 192.0.2.10
~~~

Trong một đường đi có edge và gateway **thực sự append đúng cách**, hai địa chỉ có thể mô tả các previous peers. Nhưng **bên trái nhất không mặc định là client thật**: client cũng có thể tự gửi `X-Forwarded-For` trước khi đến proxy.

### 4.2. X-Forwarded-Host có thể chứa port

~~~http
X-Forwarded-Host: api.example:8443
X-Forwarded-Proto: https
~~~

Nếu backend dùng để tạo URL, cần xét scheme + host + port, không tự xóa port không mặc định. Nhưng các giá trị này chỉ được sử dụng khi **được tạo hoặc chuẩn hóa bởi trusted edge** và đi qua kênh được bảo vệ.

### 4.3. Không gộp bừa mọi field X-Forwarded

`X-Forwarded-For` thường có cú pháp gần danh sách địa chỉ, còn `X-Forwarded-Proto` thường là **một giá trị scheme**. Không áp dụng cùng một thuật toán `split(",")`, `firstValue()` hay “lấy cuối” cho tất cả các trường.

Với một cấu hình gateway yêu cầu **chính xác một proto/host đã chuẩn hóa**, giá trị lặp hoặc mâu thuẫn nên bị từ chối theo policy thay vì tùy tiện chọn một.

### 4.4. Không mặc định ánh xạ hoàn hảo sang Forwarded

Một số proxy có thể chuyển:

~~~http
X-Forwarded-For: 198.51.100.77
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

sang:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Nhưng chuyển đổi tổng quát cần xác định:

- Các giá trị X-header cùng mô tả **một hop** hay được append ở các thời điểm khác nhau?
- IPv6/port có phải quoted correctly không?
- Có dữ liệu client giả mạo chưa bị loại không?
- Tên `X-Forwarded-Host` có mô tả target công khai hay một upstream trung gian?
- Có nhiều giá trị proto/host nhưng chưa có quy tắc ưu tiên không?

Nếu chưa chứng minh được các điều kiện, **không tự chuyển thành một assertion chuẩn rồi tin nó**.

## 5. Chuỗi nhiều proxy: nhìn theo từng hop, không theo vị trí mù quáng

Một request có đường đi:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.77"] --> E["Edge<br/>192.0.2.10"]
    E --> G["Gateway<br/>203.0.113.20"]
    G --> O["Origin backend"]
~~~

Giả sử edge là điểm vào công khai đã **xóa metadata giả mạo do client gửi**, rồi tạo:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Gateway nhận request từ edge và **append** thông tin hop nó quan sát:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10;by=203.0.113.20
~~~

Backend nhận kết nối **trực tiếp** từ `203.0.113.20`. Nếu topology và hợp đồng đúng, ta có:

~~~text
Hop cuối tới backend:
  Socket peer: 203.0.113.20 (gateway)

Element do gateway thêm:
  for=192.0.2.10 (edge gửi tới gateway)
  by=203.0.113.20 (interface nhận tại gateway, minh họa)

Element do edge tạo:
  for=198.51.100.77 (peer mà edge quan sát)
  proto=https;host=api.example (public request edge quan sát)
~~~

**Đừng dùng sơ đồ này để suy “element đầu tiên luôn là user”.** Điều đó chỉ hợp lý khi đã có bằng chứng rằng **edge thực sự loại dữ liệu client không tin cậy** và các proxy tiếp theo append đúng hợp đồng.

### 5.1. Hãy phân biệt chuỗi thông tin với chuỗi kết nối

Header có thể chứa:

~~~http
Forwarded: for=198.51.100.77, for=192.0.2.10
~~~

nhưng bản thân nó **không xác thực được** rằng socket nào đã kết nối với socket nào. Dữ liệu này có thể bị sửa, cắt, bỏ hoặc tạo lại bởi intermediary; mạng có thể có nhiều nhánh, cache hit, load balancer hoặc TLS tunnels.

Khi debug, cần kết hợp:

- Socket peer **thực sự quan sát** trên hop hiện tại.
- Danh sách **trusted proxies**/mTLS peer identities đã cấu hình.
- Quy tắc **strip, replace hoặc append** của từng proxy.
- Logs/traces theo từng hop đã che dữ liệu nhạy cảm.

### 5.2. Nếu client tự chèn X-Forwarded-For trước edge

Client gửi vào public edge:

~~~http
GET /account HTTP/1.1
Host: api.example
X-Forwarded-For: 127.0.0.1

~~~

Một proxy chỉ append có thể tạo:

~~~http
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

Nếu backend **lấy địa chỉ bên trái cùng** và coi là client thật, attacker đã giả được `127.0.0.1`. Dữ liệu bên trái có thể là **lời khai của client**, không phải quan sát đã xác thực.

Thiết kế an toàn hơn là edge **strip/replace** incoming values rồi mới tạo metadata, hoặc backend có thuật toán kiểm chứng trusted chain phù hợp với topology.

### 5.3. Duyệt từ phải sang trái có phải cách chuẩn cho mọi trường hợp?

Với nhiều triển khai `X-Forwarded-For` kiểu append, một kỹ thuật thường dùng là **đi từ phía socket peer đáng tin về bên trái**, bỏ qua các proxy thuộc trust set rồi xác định **địa chỉ đầu tiên không còn thuộc tập proxy tin cậy**. Đây là một **thuật toán theo hợp đồng cấu hình**, không phải một định luật thay thế việc xác thực hop.

Ví dụ:

~~~text
socket peer             = 203.0.113.20 (gateway đã xác thực)
X-Forwarded-For          = 198.51.100.77, 192.0.2.10
trusted proxies          = gateway 203.0.113.20, edge 192.0.2.10

Đi từ phải:
  192.0.2.10   = trusted edge → qua tiếp
  198.51.100.77 = first untrusted peer → điểm quan sát ngoài trust boundary
~~~

Nhưng nếu trước `198.51.100.77` còn một forward proxy/NAT bên ngoài, đó có thể chỉ là **proxy gần nhất bên ngoài trust boundary**, không phải IP thiết bị người dùng. Và nếu có một hop **không append**, một hop đã bị bỏ hoặc một giá trị malformed, không thể dựng lại toàn bộ chuỗi một cách đáng tin.

### 5.4. Trộn Forwarded và X-Forwarded-For

Một request đôi khi mang cả:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

**Không có quy tắc HTTP tổng quát** nói trường nào tự động thắng trong mọi hạ tầng. Ứng dụng cần một **nguồn sự thật do trusted ingress tạo/chuẩn hóa**, tránh để auth dùng `Forwarded` nhưng rate limit dùng giá trị X-header client giả mạo.

## 6. Ranh giới tin cậy: điều kiện quan trọng hơn tên header

Một mô hình thực tế:

~~~mermaid
flowchart LR
    U["Internet client<br/>UNTRUSTED"] --> E["Public edge<br/>normalize headers"]
    E -->|"mTLS/TLS được kiểm soát"| G["Gateway<br/>TRUSTED"]
    G -->|"kênh bảo vệ"| B["Backend<br/>trust only gateway"]
~~~

**Nguyên tắc:** Chỉ khi một thành phần đáng tin **thật sự quan sát** thông tin của hop trước và **chủ động tạo/ghi đè** metadata, downstream mới có cơ sở sử dụng nó trong phạm vi cho phép.

### 6.1. Kiểm tra peer trực tiếp trước

Backend nên xác định **ai đang kết nối trực tiếp**:

- TCP/QUIC peer address từ transport.
- mTLS/service identity hoặc cơ chế xác thực proxy phù hợp khi dùng.
- Network policy không cho Internet bypass gateway để gọi backend.
- Danh sách proxy được phép gửi trusted forwarding metadata.

Nếu request không đến từ một peer được phép, **không dùng header do request đó gửi để tự chứng minh rằng nó đến từ proxy**.

### 6.2. Tại public edge: strip/normalize/replace

Một biên an toàn thường thực hiện:

1. Đọc raw request qua HTTP parser hợp lệ, validate target authority và kích thước field.
2. Xác định **socket peer** client mà edge quan sát.
3. Xác định **public scheme/host** từ kết nối, target URI và virtual-host policy đã kiểm chứng.
4. **Loại hoặc chuẩn hóa** inbound `Forwarded`/`X-Forwarded-*` không được phép đến từ client.
5. Tạo metadata mới theo một hợp đồng duy nhất (có thể `Forwarded` hoặc X-header tương ứng).
6. Forward qua kết nối được bảo vệ tới proxy/service được phép.

Tại edge cần xác định **điểm bắt đầu trust chain**; không nên chỉ append vào danh sách do Internet client cung cấp rồi để downstream đoán.

### 6.3. Ở proxy nội bộ: chỉ append khi đã xác minh nguồn

Gateway nên xác minh request thật sự đến từ edge được tin cậy, và khi append phải biết field nào do edge tạo với ngữ nghĩa nào. Nếu upstream có thể được truy cập trực tiếp từ Internet hoặc service không tin cậy, attacker vẫn có thể chèn forged metadata.

Với hệ thống có nhiều vùng mạng, trust set cần **nhỏ và cụ thể**. Không tin mọi địa chỉ `10.0.0.0/8` chỉ vì “nội bộ”, vì máy trong vùng ấy có thể do đối tác/tenant khác kiểm soát.

### 6.4. Ở backend: fail closed khi thiếu bằng chứng

Một backend có thể thiết kế:

| Request đến từ | Header Forwarded/X-Forwarded | Cách xử lý đề xuất |
|---|---|---|
| Gateway đã xác thực, đã chuẩn hóa metadata | Có, hợp lệ theo hợp đồng | Có thể sử dụng trong phạm vi phù hợp |
| Gateway đã xác thực nhưng header thiếu | Không có | Dùng fallback an toàn hoặc lỗi theo hợp đồng; không suy đoán client IP |
| Peer không được phép | Có hoặc không | Không tin metadata; thường từ chối kết nối/request |
| Gateway được tin nhưng field mâu thuẫn/trùng | Nhiều proto/host khác nhau | Từ chối hoặc xử lý theo policy rõ, không chọn tùy tiện |
| Client trực tiếp gửi `X-Forwarded-For: 127.0.0.1` | Có | Không coi là localhost |

Phân biệt **thông tin hữu ích cho observability** với **thông tin bắt buộc cho authorization**. Không phải một địa chỉ IP đủ để xác định danh tính user; nếu chính sách bảo mật yêu cầu xác thực, phải dùng cơ chế chuyên biệt.

### 6.5. Trust proxy theo hop count có rủi ro khi topology thay đổi

Một vài framework hỗ trợ cấu hình “tin đúng N proxy cuối”. Cách này chỉ an toàn khi **mọi request thực sự đi qua cùng số hop** và không tồn tại đường bypass. Nếu traffic đi hai đường khác nhau (CDN→gateway và client→gateway), attacker có thể lợi dụng sự khác biệt số hop.

Khi có thể, ưu tiên nhận diện **trusted peer identities/addresses cụ thể**, enforce network isolation, loại dữ liệu tại edge và kiểm thử mọi đường ingress. Nếu phải dùng hop count, cần chứng minh topology và chặn đường vào không phù hợp.

## 7. Địa chỉ gọi: IPv4, IPv6, NAT, proxy và tính riêng tư

Một IP literal trong `for` hoặc `X-Forwarded-For` là **địa chỉ node mà proxy khai báo đã quan sát**, không phải “địa chỉ người dùng cuối” có độ chắc chắn tuyệt đối.

### 7.1. IPv4 không chứng minh thiết bị

~~~http
Forwarded: for=198.51.100.77
~~~

Địa chỉ này có thể là:

- IP của thiết bị/mạng user khi kết nối trực tiếp tới edge.
- Public IP của router NAT mà nhiều người dùng chia sẻ.
- Exit address của corporate forward proxy hoặc VPN.
- Địa chỉ của một trung gian khác nằm **ngoài vùng proxy tin cậy**.

Do vậy không dùng một IP làm **khóa định danh duy nhất** cho tài khoản và không dựa chỉ vào IP để bỏ qua MFA/authorization.

### 7.2. IPv6 có dấu ngoặc và có thể kèm port

~~~http
Forwarded: for="[2001:db8::5]";proto=https
~~~

~~~http
Forwarded: for="[2001:db8::5]:51515";proto=https
~~~

Đây là cú pháp có quote của RFC 7239. Trong hệ `X-Forwarded-For` legacy, cách biểu diễn IPv6/port **không được chuẩn hóa thống nhất** giữa mọi proxy; nếu ứng dụng tự chia dấu phẩy/dấu hai chấm không kiểm soát, có thể ghi nhận sai địa chỉ.

### 7.3. IPv4-mapped IPv6 và canonicalization

Hệ điều hành và thư viện có thể biểu diễn các địa chỉ tương ứng dưới những dạng khác nhau. Nếu cấu hình trusted proxies bằng **đối sánh chuỗi** một cách tùy tiện, cùng một peer có thể được nhận diện khác nhau. Production nên dùng thư viện xử lý **địa chỉ IP literal và CIDR** phù hợp, tránh gọi DNS chỉ để xác nhận một IP được khai báo trong header.

Đặc biệt, không cho một chuỗi tùy ý như `localhost`, `127.0.0.1.example` hoặc obfuscated identifier được diễn giải thành trusted loopback.

### 7.4. Không biến Forwarded thành công cụ fingerprinting mặc định

Metadata client IP, port và chain có thể là dữ liệu nhạy cảm. Chỉ thu thập theo mục đích cần thiết (ví dụ chống abuse/chẩn đoán), kiểm soát quyền đọc logs, giới hạn retention, giảm dữ liệu cho analytics và tôn trọng chính sách bảo vệ dữ liệu.

`Forwarded: for=unknown` hoặc obfuscated identifiers có thể được sử dụng khi không muốn tiết lộ địa chỉ. Không buộc mọi tầng phải lưu IP gốc nếu nghiệp vụ không cần.

### 7.5. Rate limit và geo-IP

Rate limit theo IP **có thể hữu ích** khi không có danh tính đăng nhập, nhưng cần dùng **địa chỉ đã được xác thực nguồn từ trusted edge** và có chính sách cho NAT/IPv6. Nếu API đã xác thực principal, quota theo user/API key/tenant thường ổn định hơn. Geo-IP chỉ là **suy luận từ địa chỉ mạng**, không là chứng cứ vị trí chính xác hay quốc tịch.

## 8. `proto` và TLS termination: tại sao backend thấy HTTP?

Một reverse proxy kết thúc TLS:

~~~mermaid
flowchart LR
    C["Browser"] -->|"HTTPS / TLS A"| E["Edge"]
    E -->|"HTTP cleartext / hop B"| B["Backend"]
~~~

Browser thật sự gọi:

~~~text
https://api.example/login
~~~

Backend có thể thấy connection trực tiếp của nó là HTTP. Để backend dựng URL công khai và cookie chính xác, edge có thể gửi:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

hoặc theo hợp đồng legacy:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

**`proto=https` là lời khai về scheme đã được edge quan sát trước khi chuyển tiếp**, không mã hóa hop B thành HTTPS và không bảo đảm mọi proxy còn lại dùng TLS.

### 8.1. Redirect loop khi backend suy scheme từ kết nối nội bộ

~~~text
Browser GET https://api.example/login
  → Edge TLS termination, forward http://backend/login
  → Backend nhìn HTTP và nghĩ request công khai là HTTP
  → Trả 301 Location: https://api.example/login
  → Browser gọi lại cùng URL
  → Lặp
~~~

Khắc phục:

1. Định nghĩa **public base URL** hoặc proxy-awareness của backend.
2. Edge tạo thông tin scheme công khai tin cậy; không giữ dữ liệu spoof từ client.
3. Backend chỉ tin forwarded scheme từ trusted ingress.
4. Chỉ định rõ tầng nào tạo canonical HTTPS redirect.
5. Kiểm tra cả cache lưu response redirect, nhất là `301`/`308`.

### 8.2. Cookie Secure không phụ thuộc kết nối backend

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

Browser quyết định gửi cookie theo **URL công khai và chính sách cookie**, không phải theo việc edge gọi backend bằng HTTP hay HTTPS. Backend phải biết public scheme đáng tin để tạo cookie `Secure` phù hợp; không được bỏ `Secure` vì chỉ nhìn kết nối backend cleartext.

### 8.3. HSTS không bật TLS cho backend

~~~http
Strict-Transport-Security: max-age=31536000
~~~

HSTS điều chỉnh việc user agent sử dụng HTTPS cho public host theo điều kiện của chuẩn. Nó **không tạo TLS** giữa edge và origin. Nếu hệ thống cần bảo vệ hop B, hãy cấu hình HTTPS/mTLS upstream riêng và xác thực certificate identity.

### 8.4. `X-Forwarded-Proto` không chứng minh HTTP version

Đường đi có thể là:

~~~text
Client -- HTTP/3 qua QUIC/TLS --> CDN
CDN    -- HTTP/2 qua TLS      --> Gateway
Gateway -- HTTP/1.1 cleartext --> Backend
~~~

Tất cả có thể cùng truyền thông tin public `proto=https` mà không có mâu thuẫn. Nếu cần debug HTTP protocol, phải quan sát **ALPN/HTTP version trên từng hop**; đừng suy từ `proto`.

## 9. `host` và X-Forwarded-Host: public authority trước khi rewrite

Client gọi:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

Reverse proxy chọn upstream:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal:8080
Forwarded: for=198.51.100.77;proto=https;host=api.example

~~~

**`Host: orders.internal:8080`** mô tả authority của request backend nhận theo hợp đồng upstream; **`host=api.example`** trong `Forwarded` có thể mô tả public authority mà proxy nhận trước đó. Hai giá trị có thể khác nhau một cách có chủ đích.

### 9.1. Host của request hiện tại không phải Forwarded host

| Field hoặc nguồn | Ý nghĩa |
|---|---|
| HTTP/1.1 `Host` | Target authority của request trên hop hiện tại, theo quy tắc H1 |
| HTTP/2/3 `:authority` | Target authority trong field block của request tương ứng |
| `Forwarded: host=...` | Host/authority của request ở hop trước **do proxy khai báo** |
| `X-Forwarded-Host` | Convention tương tự nhưng cần hợp đồng rõ |
| `Origin` | Origin của ngữ cảnh tạo request theo browser/CORS, **không phải target authority** |
| TLS SNI | Tên gợi ý trong TLS handshake, **không chứa path** |

### 9.2. Redirect Location cần dùng URL public

Backend tạo tài nguyên:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal:8080/orders/42
Content-Length: 0

~~~

Client ngoài Internet có thể không truy cập hostname nội bộ. Backend hoặc gateway cần tạo Location theo public API contract:

~~~http
HTTP/1.1 201 Created
Location: https://api.example/v1/orders/42
Content-Length: 0

~~~

`201 Created` **không phải HTTP redirect tự động**; `Location` có thể nhận diện tài nguyên mới. Nếu response là `303`/`307`/`308` thì client sẽ xem xét tạo request mới theo redirect semantics tương ứng.

### 9.3. Không tạo Host từ một X-header bất kỳ

Một request do attacker gửi:

~~~http
GET /reset HTTP/1.1
Host: api.example
X-Forwarded-Host: attacker.example

~~~

Nếu backend sử dụng `X-Forwarded-Host` không đáng tin để xây link khôi phục tài khoản, attacker có thể gây **host header poisoning, reset-link poisoning hoặc open redirect**.

Đường an toàn là public origin **được cấu hình/allowlist** hoặc metadata được trusted ingress xác thực. Không chỉ kiểm tra chuỗi có dạng hostname hợp lệ rồi cho phép làm host public.

### 9.4. Port và scheme phải đi cùng nhau

~~~http
Forwarded: proto=https;host="api.example:8443"
~~~

Nếu public origin thật sự dùng cổng 8443, việc tự bỏ port có thể đưa client tới dịch vụ khác. Ngược lại, thêm port upstream như `8080` vào `Location` public có thể làm lộ đích nội bộ. URI builder phải xử lý **scheme, host, port, path và query** theo policy; tránh nối chuỗi `"https://" + host + path` với host chưa được kiểm tra.

## 10. Forwarded, Via, Connection và PROXY protocol: không cùng một việc

Các công nghệ dễ bị gọi chung “proxy header” nhưng có tầng và mục đích riêng:

| Thành phần | Chứa thông tin gì? | Ranh giới cần hiểu |
|---|---|---|
| `Forwarded` | for/by/host/proto do HTTP intermediary công bố | HTTP field; không tự đáng tin |
| `X-Forwarded-*` | Các convention tương tự từ hệ thống cũ | Không có một chuẩn grammar chung |
| `Via` | Thông tin về intermediary HTTP đã tham gia message forwarding | Không là chứng cứ authentication |
| `Connection` | Tùy chọn **chỉ cho hop hiện tại** trong HTTP/1.x | Không forward nguyên sang hop khác |
| **PROXY protocol** | Metadata kết nối ở tầng transport do một số load balancer gửi trước ứng dụng | **Không phải HTTP header**, chỉ dùng trên listener/trust boundary phù hợp |

### 10.1. Via không phải X-Forwarded-For

~~~http
Via: 1.1 edge-proxy
~~~

`Via` giúp mô tả intermediary/protocol, không nhất thiết cung cấp client IP. Nó không thay `Forwarded: for=...` và không tự xác thực identity của proxy.

### 10.2. Forwarded không phải connection-specific

~~~http
Connection: X-Hop-Debug, close
X-Hop-Debug: edge-7
Forwarded: for=198.51.100.77
~~~

Một intermediary HTTP/1.1 phải loại `Connection` và những field nó nêu trước khi forward. Nhưng `Forwarded` **không tự là hop-by-hop** vì chứa thông tin hop; nó có ngữ nghĩa riêng để truyền thông tin qua chuỗi proxy.

Không được gửi `Connection` hoặc `Transfer-Encoding: chunked` như fields H1 sang HTTP/2/3; chúng có cơ chế frames/streams riêng. `Forwarded` vẫn có thể tồn tại trong field block H2/H3 nếu phù hợp và được phép.

### 10.3. PROXY protocol không phải một header tùy biến

Một số L4 load balancer cần chuyển địa chỉ nguồn/đích qua transport connection mà không giải mã HTTP. Họ có thể dùng **PROXY protocol** khi cả hai phía thống nhất hỗ trợ. Nhưng:

- Không thể gửi PROXY protocol bytes vào một HTTP listener thông thường không hỗ trợ.
- Listener nhận PROXY protocol phải được **bảo vệ**, chỉ cho trusted load balancer kết nối; nếu không, attacker có thể giả metadata.
- Không suy một `Forwarded` HTTP field có thể thay hoàn toàn PROXY protocol ở tầng transport.

### 10.4. CONNECT tunnel

Với HTTPS qua forward proxy:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

Sau khi tunnel thành công, HTTP nằm trong TLS giữa client và TLS endpoint đích có thể **không hiển thị cho forward proxy**. Vì thế forward proxy tunnel không tự có đủ thông tin để tạo `Forwarded: host=...;proto=https` cho từng HTTP request bên trong nếu nó không giải mã HTTP.

TLS inspection/termination được ủy quyền là kiến trúc khác. Đừng nhầm hai loại proxy chỉ vì đều nằm giữa client và origin.

## 11. Cache, CORS và content negotiation khi proxy giữ thông tin origin

Proxy không chỉ forward request. CDN có thể trả response từ cache; API gateway có thể áp dụng CORS hoặc rate limit trước khi gọi origin. **Thông tin về client và public host/scheme có thể giúp lựa chọn policy**, nhưng không được biến thành cache key hoặc authorization source tùy tiện.

### 11.1. Cache key phải phân biệt tài nguyên công khai

Hai URL:

~~~text
https://tenant-a.example/profile
https://tenant-b.example/profile
~~~

khác **target authority** dù chung path `/profile`. Nếu reverse proxy thay upstream `Host` của cả hai thành `profiles.internal`, một shared cache không được tự coi chúng là một tài nguyên chỉ vì hop backend dùng chung host.

Nếu representation khác theo các request fields:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120

~~~

cache phải xét target URI, freshness, `Vary` và các hạn chế khác theo RFC 9111. **`Forwarded: host=...` không thay thế việc xác định target URI đúng**, vì giá trị có thể do client giả mạo nếu trust boundary sai.

### 11.2. Không thêm `Vary: X-Forwarded-For` máy móc

Một correlation/tracing hoặc địa chỉ client không tự tạo ra representation khác. Nếu phản hồi giống nhau cho mọi client, dùng:

~~~http
Vary: X-Forwarded-For
~~~

thường làm cache reuse rất kém và tăng cardinality không cần thiết. Nếu response **thực sự cá nhân hóa**, phải thiết kế authentication và cache policy phù hợp; việc đưa IP vào `Vary` **không biến shared cache thành an toàn cho dữ liệu người dùng**.

### 11.3. Request có Authorization và dữ liệu riêng

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Shared caches có những giới hạn đặc biệt khi request chứa `Authorization`. Với response tài khoản, một chính sách thường dùng:

~~~http
Cache-Control: private, no-store
~~~

`private` và `no-store` có ngữ nghĩa khác nhau theo HTTP Caching; không gộp hai khái niệm thành “cùng một cờ không cache”. Không dùng `Forwarded: for=...` hoặc `X-User-ID` chưa xác thực để quyết định ai được đọc response.

### 11.4. CORS Origin khác Forwarded host

Một browser có thể gửi:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example

~~~

- `Host` mô tả authority của **request đích**.
- `Origin` mô tả **origin của ngữ cảnh thực hiện request** theo quy tắc browser.
- `Forwarded: host=api.example`, nếu có, là lời khai về host trước proxy.

Không lấy `Forwarded: host=...` thay `Origin` để quyết định CORS. Nếu response CORS khác nhau theo Origin và có thể được cache, cần xét:

~~~http
Access-Control-Allow-Origin: https://app.example
Vary: Origin
~~~

Giá trị trên chỉ là minh họa cho một policy cho phép origin cụ thể. Với credentials, CORS còn có các ràng buộc riêng; không dùng wildcard tùy tiện. **CORS không phải authentication**: client ngoài browser có thể gửi `Origin` hoặc bỏ nó.

### 11.5. Cache hit làm đứt đường đi tới origin của request hiện tại

~~~mermaid
flowchart TD
    A["Client HTTPS GET"] --> E["Trusted CDN edge"]
    E --> C{"Cache có response hợp lệ?"}
    C -->|"Hit"| R["Trả từ cache"]
    C -->|"Miss / revalidate"| U["Tạo metadata và request upstream"]
    U --> O["Origin / API gateway"]
    O --> R
~~~

Nếu cache hit, backend **không nhận request**, nên không có `Forwarded` tương ứng trong backend log cho lần gọi ấy. Điều này không tự chứng minh mất request. Cần đọc log tại CDN và chính sách cache trước khi điều tra transport.

## 12. Các rủi ro bảo mật khi tin sai Forwarded/X-Forwarded-*

### 12.1. Giả IP loopback để né authorization

Client gửi:

~~~http
GET /admin HTTP/1.1
Host: api.example
X-Forwarded-For: 127.0.0.1

~~~

Nếu backend có logic “địa chỉ client là localhost thì cho quyền admin” mà đọc `X-Forwarded-For` không kiểm chứng, attacker có thể tự nhận localhost. **Địa chỉ trong header không phải socket peer đã xác thực**, càng không phải credential.

Biện pháp: không dùng IP spoofable để cấp quyền; chỉ tin forwarded address qua proxy boundary đúng; dùng authentication/authorization cho các tài nguyên nhạy cảm.

### 12.2. Giả proto để lừa HTTPS policy

~~~http
GET /sensitive HTTP/1.1
Host: api.example
X-Forwarded-Proto: https

~~~

Nếu server dùng giá trị client tự gửi để suy “request chắc chắn đã được bảo vệ TLS”, một request không được bảo vệ có thể lọt qua policy. **TLS state phải được quan sát ở trusted hop**; metadata downstream chỉ có giá trị khi trusted edge đã đo đạc và chuẩn hóa.

### 12.3. Giả host để tạo reset link hoặc redirect

~~~http
GET /reset-password HTTP/1.1
Host: api.example
Forwarded: host=attacker.example;proto=https

~~~

Một backend tin `host` mà client tự khai có thể sinh:

~~~http
HTTP/1.1 302 Found
Location: https://attacker.example/reset-password

~~~

Điều này có thể gây **open redirect, password-reset poisoning, cache poisoning hoặc link phishing**. Bảo vệ bằng public origin allowlist/config, validate host/port/scheme và chỉ nhận trusted proxy metadata trên kênh được phép.

### 12.4. Sai parse nhiều giá trị

~~~http
X-Forwarded-Proto: http, https
~~~

Vì convention X-header không có một grammar chung đảm bảo mọi sản phẩm hiểu giống nhau, việc tầng A lấy `http`, tầng B lấy `https` có thể gây bypass HTTPS policy hoặc redirect loop. Nếu hợp đồng yêu cầu một proto duy nhất do edge tạo, **không chấp nhận một danh sách mâu thuẫn**.

Tương tự, đừng cho routing lấy `X-Forwarded-Host` đầu tiên nhưng bộ kiểm tra host dùng giá trị cuối cùng. **Một thông tin quan trọng phải được xác định bằng một quy tắc duy nhất trong toàn pipeline.**

### 12.5. Header injection và CRLF

Đừng xây HTTP response bằng nối chuỗi:

~~~text
responseLine = "Location: https://" + untrustedForwardedHost + "/login\r\n"
~~~

Nếu dữ liệu nguồn chứa CR/LF và một stack không kiểm soát đúng, có thể gây header injection hoặc response splitting. Hãy dùng HTTP library, parser đúng grammar, validate output host/URI, giới hạn độ dài và không tự tạo raw header bytes.

### 12.6. Request smuggling là vấn đề khác nhưng cùng trust boundary

Một message HTTP/1.1 có:

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Sender không được tạo message mang đồng thời `Transfer-Encoding` và `Content-Length`. Nếu proxy và origin khác cách xác định ranh giới, có nguy cơ **request smuggling**. Không để giá trị `Forwarded` “hợp lệ” khiến gateway bỏ qua validation framing; cần xử lý từng lớp một.

### 12.7. Vùng tin cậy không được tự mở rộng vì headers “đúng format”

Một request có:

~~~http
Forwarded: for=198.51.100.77;by=192.0.2.10;proto=https;host=api.example
~~~

chỉ chứa **dữ liệu tự khai** nếu đến từ một peer không tin cậy. Ngay cả khi các địa chỉ `for`/`by` thuộc trusted proxy ranges, **kẻ tấn công vẫn có thể viết ra những chuỗi đó**. Trust phải bắt đầu từ kết nối/peer thực tế và chính sách tại ingress.

## 13. Những quyết định khác nhau phải dùng nguồn thông tin phù hợp

Thay vì dùng một biến `clientIp` hoặc `originalHost` cho mọi mục đích, hãy lập bản đồ dữ liệu theo nhu cầu:

| Quyết định | Nguồn phù hợp | Không nên dựa đơn độc vào |
|---|---|---|
| Gateway có được nhận request từ peer này? | Network/TLS/mTLS peer identity | `Forwarded: by=...` tự khai |
| Request hướng tới virtual host nào? | Target URI/`Host`/`:authority` đã validate | `X-Forwarded-Host` từ Internet |
| Public URL để tạo `Location`? | Public base URL/route được cấu hình, trusted metadata khi cần | Raw `Host` hoặc `Forwarded` chưa kiểm chứng |
| User nào được phép xem order 42? | Token/session, authorization theo tài nguyên | IP address hoặc `X-Authenticated-User` tự khai |
| Rate limit trước đăng nhập? | Địa chỉ từ trusted edge, hành vi request, policy chống abuse | `X-Forwarded-For` đầu tiên không validate |
| Rate limit sau đăng nhập? | Authenticated principal, API key, tenant quota | IP là danh tính duy nhất |
| Client ban đầu dùng HTTP hay HTTPS? | TLS/public listener tại trusted edge; metadata đã xác thực | `X-Forwarded-Proto` từ client |
| CORS cho browser? | `Origin` và policy CORS được kiểm tra | `Forwarded: host=...` thay Origin |
| Cache entry có thể tái dùng? | Target URI, cache policy, Vary và auth rules | Chỉ upstream Host hoặc forwarded IP |
| Tracing request qua nhiều proxy? | Correlation ID/tracing span được chuẩn hóa, logs ở các hop | `Via`/`Forwarded` như chứng cứ định danh |

### 13.1. “Original client IP” có thể không xác định

Trong nhiều môi trường, server chỉ có thể biết **IP của peer ngoài cùng đã kết nối với trusted edge**, không biết thiết bị/người dùng thực. Một request từ công ty đi qua forward proxy bên ngoài có thể dùng IP của proxy đó. Hãy mô tả dữ liệu đúng bản chất: **observed client-side peer at trusted edge**, không biến nó thành “người dùng đã được xác định”.

### 13.2. Khi cần định danh mạnh hơn

Đối với truy cập nhạy cảm, hãy dùng:

- `Authorization` với cơ chế token được xác minh và ủy quyền đúng scope/audience.
- Session/cookie được bảo vệ và xác minh, gắn với tài khoản/tenant.
- mTLS/service identity khi xác thực giữa các thành phần.
- Assertion danh tính có bảo vệ/được ủy quyền giữa gateway và backend.

`Forwarded` hữu ích cho routing/logging/observability nhưng **không tự trở thành một hệ thống danh tính**.

## 14. HTTP/1.1, HTTP/2, HTTP/3 và TLS trên từng chặng

Trường `Forwarded` mang ngữ nghĩa HTTP ở nhiều phiên bản:

~~~text
Client -- HTTP/3 / QUIC-TLS --> CDN
CDN    -- HTTP/2 / TLS      --> Gateway
Gateway -- HTTP/1.1 / TCP   --> Backend
~~~

Gateway có thể nhận:

~~~text
forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

trong H2 field block, rồi tạo H1 request:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10

~~~

Đây là **ví dụ logic**, không có nghĩa endpoint H3/H2 phát raw text như H1. Tên field trong H2/H3 phải truyền lowercase; các pseudo-header `:scheme`/`:authority`/`:path` mô tả request target, không phải ngữ pháp `Forwarded`.

### 14.1. `Forwarded: proto=https` không cho biết ALPN

Các trạng thái có thể cùng đúng:

- Public scheme `https`.
- HTTP/3 trên hop client→CDN.
- HTTP/2 trên hop CDN→gateway.
- HTTP/1.1 cleartext trên hop gateway→backend.

Muốn biết **HTTP version**, xem giao thức thật sự được thương lượng/quan sát theo hop, không đọc `proto`.

### 14.2. H2/H3 cấm connection-specific fields kiểu H1

Không gửi:

~~~text
connection: keep-alive
transfer-encoding: chunked
~~~

trong H2/H3 field block. Trong khi đó `Forwarded` có thể được dùng như một field HTTP có ngữ nghĩa riêng, nếu policy cho phép và nó hợp lệ. Khi gateway chuyển H1 chunked sang H2/H3, phải dechunk/tạo frames đúng, không chỉ bỏ `Transfer-Encoding` mà giữ chunk markers.

### 14.3. TLS passthrough và CONNECT hạn chế thông tin proxy có thể quan sát

Một L4 passthrough hoặc HTTP CONNECT tunnel thường **không đọc được HTTP request bên trong TLS**. Nó có thể biết socket peers, đích tunnel hoặc một phần handshake metadata, nhưng **không có bằng chứng trực tiếp về path, Cookie, Host của message HTTP mã hóa** nếu không giải mã.

Đừng bắt một thành phần chưa thấy HTTP tự khẳng định `Forwarded: host=...;proto=...` cho tất cả request logic. Nếu muốn metadata chính xác, cần đặt trách nhiệm ở điểm HTTP intermediary được ủy quyền và có khả năng quan sát phù hợp.

## 15. Java 11+: mô phỏng trusted edge, không đọc header giả làm sự thật

Ví dụ sau mô phỏng **hai ranh giới**: edge quan sát socket peer và URL public; backend chỉ chấp nhận một context đã được **gateway đáng tin chuyển qua kênh bảo vệ**. Mã dùng `HttpHeaders` để cho thấy một client có thể tự gửi `Forwarded` giả mạo, nhưng **không dùng giá trị ấy để xác định nguồn**.

Đây là **mô phỏng trong bộ nhớ**: không kết nối mạng, không mở HTTP server và không tạo TLS/mTLS thực. `TrustedContext` chỉ là đối tượng Java của ví dụ, không phải một header tự có chữ ký.

~~~java
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class ForwardedTrustBoundaryDemo {
    static final Set<String> ALLOWED_PUBLIC_HOSTS =
        Set.of("api.example", "docs.example");
    static final Set<String> ALLOWED_SCHEMES =
        Set.of("https");

    static final String TRUSTED_GATEWAY_PEER = "203.0.113.20";

    static final class TrustedContext {
        final String observedPeer;
        final String publicScheme;
        final String publicHost;

        TrustedContext(String observedPeer,
                       String publicScheme,
                       String publicHost) {
            this.observedPeer = observedPeer;
            this.publicScheme = publicScheme;
            this.publicHost = publicHost;
        }
    }

    // Giả lập dữ liệu edge quan sát TỪ KẾT NỐI THỰC, không phải header.
    static TrustedContext atPublicEdge(
        String directlyObservedSocketPeer,
        String verifiedListenerScheme,
        String validatedRequestAuthority,
        HttpHeaders untrustedIncomingHeaders
    ) {
        String scheme = verifiedListenerScheme.toLowerCase(Locale.ROOT);
        String host = validatedRequestAuthority.toLowerCase(Locale.ROOT);

        if (!ALLOWED_SCHEMES.contains(scheme)
                || !ALLOWED_PUBLIC_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Public origin not allowed");
        }

        // Cố ý KHÔNG đọc untrustedIncomingHeaders để suy client IP.
        // Edge thực phải loại/ghi đè các trường Forwarded do client gửi.
        return new TrustedContext(
            directlyObservedSocketPeer, scheme, host);
    }

    // Giả lập backend đã xác thực kết nối từ gateway trước khi nhận context.
    static TrustedContext atBackend(
        String directlyObservedUpstreamPeer,
        TrustedContext contextDeliveredByGateway
    ) {
        if (!TRUSTED_GATEWAY_PEER.equals(directlyObservedUpstreamPeer)) {
            throw new SecurityException("Untrusted gateway peer");
        }
        return contextDeliveredByGateway;
    }

    public static void main(String[] args) {
        // Mọi client đều có thể viết những header này.
        HttpHeaders attackerSupplied = HttpHeaders.of(
            Map.of(
                "Forwarded",
                List.of("for=127.0.0.1;proto=http;host=admin.example"),
                "X-Forwarded-For", List.of("127.0.0.1"),
                "X-Forwarded-Proto", List.of("http")
            ),
            (name, value) -> true
        );

        TrustedContext atEdge = atPublicEdge(
            "198.51.100.77",     // socket peer do edge quan sát
            "https",            // TLS/public listener ở edge
            "api.example",      // authority đã qua allowlist
            attackerSupplied
        );

        TrustedContext atService = atBackend(
            "203.0.113.20",      // peer gateway giả lập đã xác thực
            atEdge              // context qua kênh giả lập có bảo vệ
        );

        System.out.println(atService.observedPeer);
        // 198.51.100.77, KHÔNG phải 127.0.0.1
        System.out.println(atService.publicScheme);
        // https, KHÔNG phải http do client tự khai
        System.out.println(atService.publicHost);
        // api.example, KHÔNG phải admin.example

        System.out.println(
            attackerSupplied.firstValue("Forwarded").orElse(""));
        // Chỉ để chứng minh header giả vẫn tồn tại ở INPUT;
        // thực tế cần STRIP nó trước khi forward sang backend.
    }
}
~~~

### 15.1. Những gì ví dụ minh họa

1. **Socket peer** và **public scheme/host** phải được trusted edge quan sát hoặc xác minh, không lấy từ dữ liệu client gửi.
2. Backend cần xác minh **peer trực tiếp là gateway được phép**, không dựa vào `Forwarded: by=...` để tự chứng minh.
3. Input có `Forwarded` giả mạo không khiến context đổi thành localhost/HTTP/admin host.
4. Khi một assertion danh tính đi qua nhiều hop, phải có **kênh bảo vệ và cơ chế xác thực** thực sự; một object trong JVM không thay thế điều đó.

### 15.2. Vì sao đây không phải parser Forwarded hoàn chỉnh?

- Ví dụ **không parse RFC 7239**; parser production phải hiểu quoted-string, escaped delimiters, elements, IPv6, `unknown`, obfuscated node và giới hạn kích thước.
- So sánh `TRUSTED_GATEWAY_PEER` ở đây chỉ là minh họa; production nên dùng network isolation, authenticated proxy identity/mTLS hoặc trust policy phù hợp. Đối sánh string IP **không phải bảo đảm danh tính mạnh**.
- Không có listener H1/H2/H3, không kiểm tra duplicate `Host`, `:authority`, SNI hay TLS certificate.
- Không thiết lập `SSLContext`, không có credential, không gửi response, không thực thi rate limiting, caching, redirect hoặc authorization.
- `untrustedIncomingHeaders` được truyền để minh họa mối nguy, **không được forward nguyên bộ header này** cho service ở triển khai thật.
- Code chỉ cho phép `api.example`/`docs.example` và `https` theo một policy giả định; ứng dụng khác có thể có scheme/host/port hợp lệ khác.

### 15.3. Nếu muốn tự parse chain thì cần thêm gì?

Ít nhất cần:

1. Xác định **những hop nào được tin** bằng connection identity/đường ingress.
2. Xác định proxy nào đã **reset** hay **append** trường gì.
3. Parse đúng RFC 7239 hoặc đúng contract X-header của sản phẩm, không tự `split(",")` cho mọi header.
4. Xử lý địa chỉ IP literal IPv4/IPv6 và các dạng `unknown`/obfuscated.
5. Giới hạn số elements, số field lines, tổng byte và số bước trust chain.
6. Không chấp nhận proto/host mâu thuẫn hoặc không thuộc public origin allowlist.
7. Ghi lại lý do lựa chọn một địa chỉ thay vì lấy đại first/last.

Một framework có sẵn tính năng **trusted proxy/forwarded header handling** có thể thích hợp hơn parser tự viết, nhưng vẫn phải cấu hình số hop/proxy identity và kiểm thử đường ingress thực tế.

## 16. Quy trình debug thực tế qua CDN, gateway và backend

Giả sử browser hiển thị:

~~~text
https://api.example/v1/orders/42
~~~

nhưng backend log:

~~~text
remote_peer=203.0.113.20
scheme=http
host=orders.internal
~~~

Chỉ nhìn một dòng log không thể khẳng định request công khai là HTTP hoặc client IP là `203.0.113.20`. Hãy đối chiếu từng hop.

### 16.1. Bảng chụp trạng thái từng hop

| Chặng | Peer trực tiếp mà hop thấy | Giao thức trên hop | Target/metadata |
|---|---|---|---|
| Client → CDN | CDN quan sát `198.51.100.77` | HTTPS/H3 (minh họa) | Public `api.example`, path `/v1/orders/42` |
| CDN → gateway | Gateway quan sát `192.0.2.10` | HTTPS/H2 (minh họa) | `Forwarded` do CDN tạo sau strip |
| Gateway → backend | Backend quan sát `203.0.113.20` | HTTP/1.1 (minh họa) | `Host: orders.internal`, metadata đã xác minh |

Đừng giả định ví dụ này mô tả hệ thống thật. Thực tế có thể có forward proxy doanh nghiệp, CDN cache hit, gateway mTLS, backend H2 hay các chặng không có HTTP parser.

### 16.2. Checklist điều tra

1. **Ai là peer của backend?** Socket address, mTLS/service identity có khớp proxy tin cậy không?
2. **Public URL là gì?** Scheme, host, port, path, query từ request mà client thật gửi?
3. **TLS kết thúc ở đâu?** Edge có quan sát HTTPS trực tiếp hay qua tunnel/passthrough?
4. **Ai tạo `Forwarded`?** Edge strip/replace, gateway append, hay client tự chèn?
5. **X-header có cùng ngữ nghĩa không?** `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto` có phải nguồn tin cậy duy nhất?
6. **Đường ingress có bypass không?** Client có gọi trực tiếp gateway/backend không, khiến hop count assumption sai?
7. **Có nhiều giá trị/trùng field không?** IPv6 quote, unknown, duplicate proto/host đã được parse đúng chưa?
8. **Virtual host/routing đúng không?** `Host`/`:authority` của hop hiện tại có phù hợp target upstream?
9. **Redirect/cookie/HSTS đúng public origin không?** Có vòng 301/308 hay cookie thiếu Secure/sai Domain không?
10. **Cache/CORS liên quan không?** Có hit tại CDN khiến backend không nhận request? Có `Vary: Origin` khi policy khác theo Origin?
11. **Rate limit/auth đang lấy nguồn gì?** Có đọc IP/header dễ giả mạo không?
12. **Log có che secrets không?** Không log nguyên Authorization/Cookie/URL token hoặc toàn bộ forwarded chain không cần thiết.

### 16.3. Một kịch bản hai lần gọi khác nhau

**Lần 1 — CDN miss:**

~~~text
Client GET /docs → CDN → Gateway → Origin
  CDN strip inbound Forwarded
  CDN tạo Forwarded hợp lệ theo quan sát
  Gateway append hop của mình
  Origin ghi nhận request
~~~

**Lần 2 — CDN hit:**

~~~text
Client GET /docs → CDN cache → Client
  Không có request Gateway → Origin
  Origin không có log cho lần gọi này
~~~

Việc origin không thấy request lần 2 **không nhất thiết là mất packet**. `Cache-Control`, `Vary`, `Age` và edge logs quyết định lời giải thích.

## 17. Bảng lỗi và dấu hiệu cấu hình sai

| Triệu chứng | Giả thuyết chính | Hành động kiểm tra |
|---|---|---|
| Backend luôn thấy IP của gateway | Ứng dụng chỉ đọc remote socket peer | Kiểm tra trusted forwarded metadata và trust config |
| Client ghi `X-Forwarded-For: 127.0.0.1` được hưởng quyền nội bộ | Backend tin header chưa xác thực | Sửa trust boundary và authorization, không lấy header làm credential |
| Rate limit có thể bị né bằng đổi IP khai báo | Rate-limit key lấy từ XFF đầu chuỗi | Kiểm tra edge strip và cách chọn first untrusted |
| Sau TLS termination, redirect vòng HTTPS | Backend suy public scheme từ HTTP upstream | Trusted `proto=https` hoặc public base URL |
| Reset link trỏ đến domain lạ | Host/Forwarded host không được allowlist | Xóa spoofed headers và cấu hình canonical host |
| Cookie không được lưu | Domain/Path/Secure sai public origin | Kiểm tra response `Set-Cookie` trong browser |
| `400 Bad Request` sau thêm Forwarded | Cú pháp field malformed/trùng hoặc header parser | Quoted IPv6, dấu phẩy/chấm phẩy, invalid header values |
| `431 Request Header Fields Too Large` | Forwarding chain/tracing headers quá dài | Giới hạn kích thước/số hop, không append vô hạn |
| `403 Forbidden` chỉ qua proxy | WAF/authorization đọc sai source metadata | Phân biệt rule ở edge hay backend |
| `429 Too Many Requests` cho cả công ty | Nhiều user sau NAT/proxy chung IP | Chọn rate-limit key phù hợp và policy NAT |
| `421 Misdirected Request` trên H2 | Authority/connection/origin không phù hợp | `:authority`, TLS certificate, coalescing/routing |
| `502 Bad Gateway` khi bật TLS upstream | Gateway không xác thực được certificate/ALPN | Kiểm tra hop gateway→backend; Forwarded không sửa TLS |
| `503 Service Unavailable` | Gateway không có backend healthy/overload | Pool health, service discovery, capacity |
| `504 Gateway Timeout` | Upstream không phản hồi kịp | Deadline theo hop, logs, retry/idempotency |
| Origin không có log dù client nhận 200 | CDN/cache đã đáp ứng | Kiểm tra cache hit và `Vary` |
| HTTP/2 malformed fields | Connection-specific fields H1 lọt vào H2 | Protocol conversion, không copy `Connection` |

### 17.1. 400 và 431 là lỗi message, không xác thực lời khai

`400` có thể xuất hiện vì HTTP message malformed, `431` vì header section quá lớn. Nhưng khi một `Forwarded` được parse hợp lệ, điều đó **không làm nó đáng tin**. Syntax validation và security trust validation là hai cổng khác nhau.

### 17.2. 401 và 407 không liên quan trực tiếp client IP

`401 Unauthorized` yêu cầu HTTP authentication cho resource, `407 Proxy Authentication Required` yêu cầu xác thực với forward proxy. Không sửa hai lỗi này bằng cách thêm `X-Forwarded-For` hoặc `Forwarded: for=...`.

## 18. Bài tập thực hành có lời giải

### Bài A — Remote peer hay client gốc?

Backend nhận request từ TCP peer `203.0.113.20`; trusted gateway truyền `Forwarded: for=198.51.100.77`.

**Hỏi:** Backend đã kết nối trực tiếp với địa chỉ nào?

**Lời giải:** `203.0.113.20`. `198.51.100.77` là node trước đó **theo metadata do gateway khai báo**, không phải socket peer của backend.

### Bài B — Proto không phải HTTP version

~~~http
Forwarded: for=198.51.100.77;proto=https
~~~

**Hỏi:** Client chắc chắn đang dùng HTTP/2?

**Lời giải:** Không. `proto=https` nói về scheme ở hop được mô tả. Client có thể dùng H1, H2 hoặc H3 trên kết nối HTTPS tùy protocol negotiation.

### Bài C — Bốn tham số chuẩn

~~~http
Forwarded: for=198.51.100.77;by=192.0.2.10;host=api.example;proto=https
~~~

**Hỏi:** Từng tên biểu đạt thông tin gì?

**Lời giải:** `for`: node gửi tới intermediary; `by`: interface/node của intermediary nhận request; `host`: host/authority trước proxy; `proto`: scheme/protocol request tới proxy. Tất cả là metadata được **proxy khai báo**, cần trust boundary.

### Bài D — IPv6 với port

~~~http
Forwarded: for="[2001:db8::5]:51515"
~~~

**Hỏi:** Tách IP/port bằng dấu `:` đầu tiên có đúng không?

**Lời giải:** Không. IPv6 chứa nhiều dấu hai chấm; cần parser xử lý quote, dấu `[ ]` và port theo cú pháp RFC 7239.

### Bài E — Giá trị unknown

~~~http
Forwarded: for=unknown;proto=https
~~~

**Hỏi:** Có thể thay `unknown` bằng IP `0.0.0.0` rồi dùng đó làm khóa user?

**Lời giải:** Không. `unknown` nghĩa là không có IP cụ thể trong field này. Không tự tạo địa chỉ và không coi IP là user identity.

### Bài F — Bên trái nhất trong XFF

~~~http
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

**Hỏi:** Có nên coi `127.0.0.1` là client thực?

**Lời giải:** Không. Giá trị bên trái có thể do attacker gửi. Phải biết edge đã strip/replace hay append, ai là peer trực tiếp và trusted proxy set.

### Bài G — Nhìn chuỗi từ bên phải

Backend nhận từ gateway `203.0.113.20`, XFF là `198.51.100.77, 192.0.2.10`. Gateway và edge `192.0.2.10` đều đã xác thực; edge loại incoming XFF.

**Hỏi:** Điểm không còn thuộc trusted proxy set là gì?

**Lời giải:** `198.51.100.77`. Đó là **peer bên ngoài trust boundary** mà edge quan sát, không nhất thiết IP thiết bị cuối nếu còn NAT/forward proxy bên ngoài.

### Bài H — Không có metadata

Gateway tin cậy gửi request không có `Forwarded`/`X-Forwarded-*`, backend chỉ thấy socket peer.

**Hỏi:** Backend tự suy IP public client được không?

**Lời giải:** Không. Cần fallback “unknown”/dữ liệu peer hop hiện tại hoặc lỗi nếu contract bắt buộc, không bịa một client IP.

### Bài I — Hai header mâu thuẫn

~~~http
Forwarded: proto=https;host=api.example
X-Forwarded-Proto: http
X-Forwarded-Host: admin.example
~~~

**Hỏi:** Có HTTP rule mặc định bắt buộc tin `Forwarded` hơn X-header?

**Lời giải:** Không có quy tắc toàn cục giải quyết mọi trường hợp. Cần một nguồn sự thật đã chuẩn hóa tại trusted ingress, loại dữ liệu giả hoặc từ chối mâu thuẫn.

### Bài J — Backend HTTP, public HTTPS

Browser dùng HTTPS tới edge, edge dùng HTTP/1.1 tới backend.

**Hỏi:** `Forwarded: proto=https` có thể đúng không?

**Lời giải:** Có, nếu edge thật sự quan sát public HTTPS và tạo field. Nó **không chứng minh hop edge→backend đã mã hóa**.

### Bài K — Redirect vòng

Backend nhận HTTP upstream rồi trả `301 Location: https://api.example/login` cho chính URL client đã gọi.

**Lời giải:** Có thể backend chưa được cung cấp public scheme đúng hoặc nhiều tầng cùng redirect. Dùng public base URL/trusted proto và kiểm tra nơi phát sinh redirect.

### Bài L — Cookie Secure

Backend kết nối bằng HTTP nhưng browser truy cập HTTPS.

**Hỏi:** Bỏ `Secure` vì backend thấy HTTP có đúng không?

**Lời giải:** Không. Cookie scope và Secure policy của browser dựa trên public URL; backend cần biết scheme công khai từ cấu hình/trusted edge.

### Bài M — Forwarded host và Location

Client tự gửi `Forwarded: host=attacker.example;proto=https`.

**Hỏi:** Backend có được tạo reset-link trực tiếp từ giá trị này không?

**Lời giải:** Không. Phải validate public host bằng allowlist/trusted metadata và tách authentication khỏi header tự khai.

### Bài N — IP và authorization

~~~http
X-Forwarded-For: 127.0.0.1
~~~

**Hỏi:** Có cho quyền admin vì trông như loopback không?

**Lời giải:** Không. Header không là credential và có thể spoof. Authorization phải dựa trên principal/quyền đã xác thực.

### Bài O — CORS Origin

~~~http
Host: api.example
Origin: https://app.example
Forwarded: host=api.example;proto=https
~~~

**Hỏi:** CORS phải xét origin nào?

**Lời giải:** CORS dùng `Origin: https://app.example` theo chính sách browser/server; `Host` và `Forwarded host` mô tả target/forwarded target, không thay nó.

### Bài P — Cache key

CDN phục vụ `tenant-a.example/profile` và `tenant-b.example/profile` nhưng cache key chỉ là `/profile`.

**Lời giải:** Nguy cơ dữ liệu trộn tenant. Cần phân biệt target URI/authority, auth và `Vary` phù hợp; không xem forwarded host tự khai là một ranh giới cache đủ an toàn.

### Bài Q — Vì sao không Vary theo client IP?

Gateway thêm `X-Forwarded-For` nhưng response public không phụ thuộc IP.

**Lời giải:** Thêm `Vary: X-Forwarded-For` thường không cần thiết, làm giảm khả năng reuse và tăng cardinality. Chỉ Vary theo request field ảnh hưởng lựa chọn representation theo cache semantics.

### Bài R — H2 field names

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
forwarded: for=198.51.100.77;proto=https
~~~

**Hỏi:** Field `forwarded` có bị cấm vì chứa thông tin proxy?

**Lời giải:** Không tự bị cấm. Nó là HTTP field có ngữ nghĩa riêng; H2 cấm các connection-specific headers kiểu H1 như `connection`, `transfer-encoding`. Giá trị `forwarded` vẫn phải hợp lệ và theo trust policy.

### Bài S — Qua CONNECT tunnel

Một forward proxy mở tunnel TLS tới `api.example:443` nhưng không giải mã TLS bên trong.

**Hỏi:** Nó biết path `/account` của HTTP request không?

**Lời giải:** Không từ HTTP payload đã mã hóa trong tunnel thông thường. Nó biết đích tunnel/metadata phù hợp, không tự đọc được Host/path/body của request TLS bên trong.

### Bài T — XFF không đồng nhất với authenticated user

Một công ty có hàng trăm nhân viên đi Internet qua một NAT public IP.

**Hỏi:** IP đó có nhận diện được từng người dùng không?

**Lời giải:** Không. Nhiều người chia sẻ IP; user identity cần auth/session/token. Rate limit theo IP còn phải cân nhắc tác động tới cả nhóm.

### Bài U — PROXY protocol và Forwarded

**Hỏi:** Một TCP load balancer dùng PROXY protocol có thể gửi metadata bằng cách chèn raw `Forwarded` vào đầu byte stream TLS không?

**Lời giải:** Không. PROXY protocol có framing riêng ở transport và cần listener hỗ trợ/trust; `Forwarded` là HTTP field chỉ có nghĩa khi xử lý HTTP message đúng giao thức.

### Bài V — Header quá lớn

Do chuỗi XFF được append qua nhiều hop hoặc bị client bơm dài, server trả `431`.

**Lời giải:** Cần giới hạn tổng byte/số hop và loại dữ liệu client không tin ở edge. Không chỉ tăng header size vô hạn hoặc ghi toàn bộ chuỗi vào log.

### Bài W — Cache hit, backend không có log

Client nhận `200` từ CDN, nhưng backend không thấy request và không có `Forwarded` log.

**Lời giải:** Có thể CDN đã trả một response cacheable hợp lệ. Xem cache hit/freshness/`Vary` trước khi kết luận request bị mất.

### Bài X — Nguyên tắc quan trọng nhất

**Hỏi:** Điều kiện tối thiểu nào để backend được phép tin một `Forwarded: for=...;proto=...;host=...`?

**Lời giải:** Phải xác thực **peer gửi metadata**, có hợp đồng về cách edge quan sát/loại/ghi đè/append values và kiểm tra syntax, allowed origin, trust chain. Không đủ nếu chuỗi chỉ đúng cú pháp RFC 7239.

## 19. Checklist thiết kế và vận hành

Khi triển khai HTTP intermediary hoặc backend phía sau proxy:

1. **Vẽ topology thực:** Internet client, CDN, forward proxy, reverse proxy, gateway, service; đâu là điểm có quyền nhìn HTTP?
2. **Chỉ rõ socket peer:** Backend thấy địa chỉ kết nối thật nào, có được xác thực bằng mTLS/network policy không?
3. **Đặt trusted ingress:** Điểm nào loại/ghi đè incoming `Forwarded` và `X-Forwarded-*` từ nguồn không tin?
4. **Chọn một contract:** Dùng `Forwarded` RFC 7239 hay nhóm X-header cụ thể, tránh trộn tùy hứng hai nguồn khác ngữ nghĩa.
5. **Xác định strip/append:** Tầng nào tạo element đầu, tầng nào append và thứ tự ra sao?
6. **Parse đúng cú pháp:** Quote/escape, IPv6, port, unknown, obfuscated identifiers, duplicate fields, kích thước.
7. **Không suy client IP tuyệt đối:** NAT/proxy có thể làm thay đổi điểm quan sát; không dùng IP làm user identity.
8. **Tách scheme và HTTP version:** `proto=https` không chứng minh H2/H3 hay TLS upstream.
9. **Xác thực host công khai:** `Host`/`:authority`, `Forwarded host`, TLS SNI và public URL phải được giải thích theo từng tầng.
10. **Tránh redirect/cookie sai:** Dùng public base URL/trusted proto khi phát `Location`, `Set-Cookie`, HSTS.
11. **Bảo vệ cache/CORS:** Target URI, `Vary`, `Origin`, `Authorization`, cookie và tenant policy phải nhất quán.
12. **Bảo vệ rate limit/auth:** Không tin header IP/role do client tự khai; ưu tiên authenticated principal và policy theo route.
13. **Chặn đường bypass:** Internet không được gọi trực tiếp backend để giả metadata của gateway.
14. **Giới hạn kích thước và logs:** Không append vô hạn, che PII/secrets, giảm retention khi không cần.
15. **Kiểm thử nhiều phiên bản:** H1/H2/H3, TLS termination, CONNECT, HTTP header normalization và protocol conversion.
16. **Đọc từng hop khi debug:** Nguồn nào tạo status, cache hit hay origin call, giá trị nào do ai quan sát, không chỉ nhìn header cuối.

**Kết luận:** `Forwarded` và `X-Forwarded-*` giúp bảo toàn thông tin về **nguồn gọi, scheme và authority** khi HTTP message đi qua nhiều trung gian. Nhưng chúng là **metadata do proxy khai báo**, không phải chứng cứ có thể tự xác minh. Muốn dùng an toàn, phải bắt đầu từ **peer trực tiếp đã xác thực**, xác định cách trusted edge strip/normalize/append, parse đúng cú pháp và tách rõ public origin, request target, IP peer, user identity và protocol của từng kết nối.

## 20. Nguồn quy phạm và tài liệu đọc thêm

- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): cú pháp và ngữ nghĩa `Forwarded`, `for`, `by`, `host`, `proto`, node identifiers và nhiều proxy.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP fields, authority, origin, request forwarding, caching/representation và các status codes.
- [RFC 9110 — mục 7.6: Message Forwarding](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6): trách nhiệm của intermediary và connection-specific fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): `Host`, request target, framing và `Transfer-Encoding`/`Content-Length`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `:authority`, streams, field blocks và giới hạn connection-specific fields.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC, fields và giao thức trên từng hop.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): target URI, `Vary`, `Cache-Control` và response reuse.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): scheme, authority, host, port, path và URI reference.
- [RFC 6648 — Deprecating the X- Prefix](https://www.rfc-editor.org/rfc/rfc6648.html): khuyến nghị tránh tạo tiền tố `X-` cho tên protocol element mới.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS connections, peer authentication và handshake.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html): HSTS trên user agent và public origin.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie Domain, Path, Secure và các điều kiện của user agent.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và `431 Request Header Fields Too Large`.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connections/streams để hiểu HTTP/3.
- [PROXY Protocol Specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): định dạng metadata transport do load balancer/receiver phối hợp, **không phải HTTP field**.
