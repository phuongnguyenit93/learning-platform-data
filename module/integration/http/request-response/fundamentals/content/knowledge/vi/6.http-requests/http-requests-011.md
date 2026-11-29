# Tách dữ liệu do người gọi cung cấp với thông tin trung gian bổ sung

Khi một HTTP request đến ứng dụng Java, bạn có thể thấy `Host`, `Origin`, `Authorization`, `X-Forwarded-For`, `Forwarded`, `Via`, `traceparent` và một địa chỉ IP của kết nối. Nếu coi tất cả những dữ liệu đó là “thông tin gốc về người dùng” thì dễ đưa ra quyết định sai về **định tuyến, phân quyền, cache, redirect và bảo mật**. Ngược lại, nếu coi mọi header bắt đầu bằng `X-Forwarded-` là do proxy đáng tin tạo ra, một client có thể tự gửi header giả để đánh lừa ứng dụng.

**Nguyên tắc trung tâm:** cần phân biệt **dữ liệu người gọi đã khai báo**, **thông tin quan sát được ở kết nối hiện tại**, **metadata do từng trung gian bổ sung hoặc biến đổi**, và **ngữ cảnh đã được một thành phần đáng tin xác minh**. Đây không đơn thuần là chuyện đọc tên header; là thiết kế **ranh giới tin cậy (trust boundary)** giữa client, CDN, proxy, gateway và origin server.

Bài thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu học phần là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, đồng thời thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Chủ đề này nối các phần đó bằng câu hỏi: **“Ai đã nói điều này, nói tại chặng nào, và server có căn cứ gì để tin?”**

Sau bài học, bạn sẽ:

- Phân biệt dữ liệu **do caller gửi** với dữ liệu **do intermediary bổ sung**, đồng thời hiểu vì sao một header vẫn có thể bị giả mạo.
- Đọc `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `Via` và metadata truy vết đúng phạm vi.
- Hiểu sự khác biệt giữa **remote peer IP**, **địa chỉ client được khai báo**, **scheme/authority công khai** và **danh tính đã xác thực**.
- Thiết kế chính sách proxy đáng tin: **chặn đường đi vòng**, **loại bỏ header không đáng tin**, **tái tạo metadata**, và **kiểm tra quyền** ở nơi thích hợp.
- Tránh lỗi host-header poisoning, giả IP, open redirect, nhầm tenant, rò rỉ token và cache sai biến thể.
- Thực hành quan sát bằng HTTP, `curl` và Java/Spring Boot.

## 1. Một request có thể chứa nhiều “lớp nguồn gốc”

Giả sử browser trên mạng của người dùng gửi HTTPS tới CDN, CDN chuyển tới reverse proxy, rồi mới tới Java backend:

```mermaid
flowchart LR
    U["Người gọi / Browser"] -->|"HTTPS request"| C["CDN / WAF"]
    C -->|"HTTP hop 2"| P["Reverse proxy"]
    P -->|"HTTP hop 3"| A["Java API"]
    U -. "Method, URI, body, nhiều request fields" .-> C
    C -. "Forwarded metadata, trace context" .-> P
    P -. "Metadata được chuẩn hóa / bổ sung" .-> A
```

Ứng dụng có thể thấy những nhóm thông tin sau:

| Nhóm | Ví dụ | Nguồn thực tế và độ tin cậy |
|---|---|---|
| **Dữ liệu yêu cầu nghiệp vụ** | Method `POST`, path `/orders`, query, JSON body | Do client tạo hoặc chịu ảnh hưởng từ trung gian; **phải kiểm tra cú pháp, schema và quyền**. |
| **HTTP field do caller cung cấp** | `Accept`, `Authorization`, `Origin`, `User-Agent` | Nhận từ HTTP request; bản thân tên field **không chứng minh** ai đã đặt nó. |
| **Đặc điểm của kết nối hiện tại** | IP peer, TLS trên chặng proxy → app | Do transport stack của **chặng hiện tại** quan sát; không mặc nhiên là kết nối trực tiếp từ người dùng cuối. |
| **Metadata chuyển tiếp** | `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` | Có thể được proxy thêm; cũng có thể được client tự khai nếu ingress không lọc. |
| **Metadata proxy/tuyến** | `Via`, định danh edge, ID request nội bộ | Do intermediary quản lý theo chính sách; vẫn cần xác minh nguồn tin cậy. |
| **Ngữ cảnh được xác thực** | Principal sau xác thực, tenant đã kiểm tra, claims token hợp lệ | Kết quả của **cơ chế xác thực/phân quyền**, không phải giá trị header bất kỳ. |

Đặc biệt, **“đã xuất hiện trong request tại backend” không có nghĩa “do caller ban đầu gửi”**, và **“nằm trong header Forwarded” không có nghĩa “do proxy tin cậy xác nhận”**. Phần lớn HTTP fields đều có thể được client không phải browser tự tạo.

### 1.1. “Origin” có hai cách dùng khác nhau

Trong HTTP, **origin server** là server có trách nhiệm cuối cùng đối với tài nguyên đích. Trong bảo mật trình duyệt, **web origin** lại là bộ ba **scheme, hostname, port** của một ngữ cảnh web, như `https://app.example.test`.

Header `Origin: https://app.example.test` mô tả web origin của ngữ cảnh khởi tạo request ở những trường hợp trình duyệt gửi field này; nó **không định danh origin server nhận request** và **không xác thực tài khoản người dùng**.

Giải thích hai nghĩa này trước khi đọc trace sẽ tránh nhầm “origin của trang web” với “origin backend” trong cấu hình proxy.

## 2. Những gì người gọi thường cung cấp: method, target và content

Một HTTP/1.1 request thông thường:

```http
POST /v1/orders?notify=true HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Authorization: Bearer TOKEN_REDACTED

{"sku":"sku-7","quantity":2}
```

Đây là **biểu diễn logic dễ đọc**, lược bỏ framing content. Khi gửi HTTP/1.1 thật, thư viện phải tạo `Content-Length` đúng theo byte hoặc cơ chế framing hợp lệ khác.

| Thành phần | Ý nghĩa khi đọc request | Cần xác minh tại backend |
|---|---|---|
| `POST` | Client yêu cầu xử lý content theo ngữ nghĩa endpoint | Method có được hỗ trợ, có cần quyền thực hiện không? |
| `/v1/orders?notify=true` | Target URI và tham số ứng dụng | URL encoding đúng, tham số hợp lệ, route đúng? |
| `Host` | Authority đích ở HTTP/1.1 | Có thuộc danh sách host công khai hợp lệ và đúng route không? |
| `Accept` | Loại biểu diễn **response** mong muốn | Endpoint hỗ trợ loại nào, cần `Vary` không? |
| `Content-Type` | Media type của **request body** | Body thực sự đúng loại và schema không? |
| `Authorization` | Credentials caller trình cho origin server | Token hợp lệ không, issuer/audience/scope/quyền thế nào? |
| JSON body | Dữ liệu nghiệp vụ cần xử lý | Schema, quy tắc nghiệp vụ, object-level authorization, transaction? |

**Đừng đánh đồng “dữ liệu caller gửi” với “dữ liệu đáng tin”**. Ngay cả method và path đúng cú pháp vẫn có thể chứa request giả mạo truy cập object của người khác. Header `Authorization` chỉ trở nên hữu ích sau khi server xác thực credentials; JSON body không bao giờ tự chứng minh quyền của một tài khoản.

### 2.1. Header do browser quản lý cũng không phải chứng cứ danh tính

Browser thường tự tạo hoặc kiểm soát nhiều headers như `Origin`, `Referer`, `Sec-Fetch-Site`, `Sec-Fetch-Mode` và một số header bị giới hạn không cho JavaScript đặt tùy ý. Chúng có thể hữu ích để **bảo vệ trình duyệt, CORS, CSRF** và mô tả ngữ cảnh.

Tuy nhiên, một client dòng lệnh hoặc phần mềm HTTP độc lập có thể tạo những header tương tự. Vì thế:

- `Origin`/`Referer` **không phải authentication credential**.
- `Sec-Fetch-*` là tín hiệu bảo vệ bổ sung, **không phải cơ chế cấp quyền**.
- `User-Agent` là mô tả phần mềm do client khai, có thể giả.
- `X-Tenant-Id` từ client không chứng minh người dùng có quyền vào tenant đó.

## 3. Peer IP quan sát được khác client IP được khai báo

Hãy xét ba chặng:

```text
Client 192.0.2.60
    → CDN 198.51.100.9
    → Reverse proxy 203.0.113.8
    → Java backend
```

Các địa chỉ trên nằm trong dải dành cho **tài liệu minh họa**, không phải IP thực cần tra cứu.

Tại chặng reverse proxy → Java backend, **remote peer** của kết nối thường là **`203.0.113.8`**, vì đó là tiến trình tạo kết nối trực tiếp tới backend. Nó **không nhất thiết là IP của người dùng cuối**.

Một proxy có thể gửi thêm:

```http
X-Forwarded-For: 192.0.2.60, 198.51.100.9
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test

```

Theo quy ước thường dùng của `X-Forwarded-For`, mỗi proxy có thể nối địa chỉ của peer mà nó nhận request từ vào cuối danh sách. Nhưng giá trị đầu tiên **chỉ đáng tin khi đường đi và quy tắc xử lý được kiểm soát**. Nếu một caller gửi sẵn `X-Forwarded-For: 127.0.0.1` tới một ingress không lọc, backend có thể đọc nhầm IP giả là IP gốc.

### 3.1. Bốn giá trị cần ghi rõ nguồn

| Giá trị | Là gì? | Có thể dựa vào để cấp quyền không? |
|---|---|---|
| **Remote peer IP** ở backend | Địa chỉ đối tác kết nối TCP/QUIC trực tiếp đến backend | Chứng minh peer của **chặng mạng hiện tại**, không nhận diện người dùng cuối. |
| **Forwarded client IP** | Địa chỉ được chuỗi proxy khai báo hoặc tính ra | Chỉ đáng tin nếu toàn bộ quy tắc trust chain được xác minh. |
| **User identity** | Principal sau đăng nhập hoặc token đã kiểm chứng | Có thể dùng làm đầu vào phân quyền, nhưng vẫn kiểm tra quyền trên tài nguyên. |
| **Tenant/account ID** | Định danh phạm vi dữ liệu | Phải gắn với principal/quyền; không tin header hoặc query tự khai. |

Địa chỉ IP gốc còn có thể đại diện cho NAT, mạng doanh nghiệp, VPN hoặc proxy của người dùng. Ngay cả địa chỉ IP có nguồn đáng tin cũng không phải định danh duy nhất của con người.

### 3.2. Đừng mặc định đọc phần tử đầu tiên của `X-Forwarded-For`

Ví dụ client độc hại gửi:

```http
GET /v1/admin HTTP/1.1
Host: api.example.test
X-Forwarded-For: 127.0.0.1

```

Nếu edge chỉ nối địa chỉ peer mà không loại bỏ phần caller tự tạo, chuỗi có thể trở thành:

```text
X-Forwarded-For: 127.0.0.1, 192.0.2.60, 198.51.100.9
```

**Phần tử trái nhất `127.0.0.1` là lời khai không đáng tin** trong ví dụ này. Ứng dụng có rule “IP bắt đầu bằng `127.0.0.1` được làm admin” sẽ bị đánh lừa nếu chọn sai nguồn.

Có hai chiến lược phổ biến, tùy mô hình hạ tầng:

1. **Biên public xóa và ghi lại metadata:** chặn mọi `Forwarded`/`X-Forwarded-*` do caller đưa vào, sau đó tạo giá trị mới từ kết nối và thông tin đã xác minh.
2. **Phân tích chain dựa trên trusted proxies:** đi từ peer trực tiếp và các hop bên phải về phía trái, chỉ tiếp tục khi hop đang xét là proxy được cấu hình tin cậy; dừng tại địa chỉ đầu tiên không thuộc chuỗi proxy tin cậy.

Chiến lược thứ hai phải xử lý cú pháp, IPv6, khoảng trắng, giá trị không hợp lệ và chính sách số hop. Không thể thay thế bằng “lấy phần tử đầu tiên” hay “lấy phần tử cuối cùng” cho mọi hệ thống.

**Nếu backend cho phép caller kết nối trực tiếp bỏ qua ingress**, ngay cả quy tắc trên proxy cũng không đủ: caller có thể tự mang header đã giả tới backend. Cần khóa đường đi mạng, định danh peer tin cậy và thực thi trust boundary.

## 4. `Forwarded` chuẩn và họ `X-Forwarded-*`

### 4.1. `Forwarded` theo RFC 7239

`Forwarded` là HTTP field tiêu chuẩn để trung gian mô tả thông tin về các lần forward. Một giá trị ví dụ:

```http
Forwarded: for=192.0.2.60;proto=https;host=api.example.test

```

Các tham số phổ biến:

| Tham số | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| `for` | Thông tin về peer đã kết nối tới proxy ở một hop | Có thể là IP, tên obfuscated hoặc `unknown`; không phải lúc nào cũng là IPv4. |
| `by` | Định danh interface của proxy nhận request | Có thể được làm mờ để tránh lộ hạ tầng nội bộ. |
| `host` | Authority nhận được tại hop được mô tả | Có thể dùng cho URL công khai nếu nguồn đã tin cậy và được xác nhận. |
| `proto` | Scheme giao thức được proxy quan sát/được đại diện | Không phải chứng cứ có TLS end-to-end đến backend. |

Nhiều hop có thể được biểu diễn bằng **các phần tử phân cách bởi dấu phẩy**:

```http
Forwarded: for=192.0.2.60;proto=https;host=api.example.test, for=198.51.100.9

```

Với IPv6, cú pháp có quy tắc quote, ví dụ:

```http
Forwarded: for="[2001:db8::17]";proto=https

```

Đừng tự parse `Forwarded` chỉ bằng cách cắt chuỗi ở dấu phẩy/chấm phẩy mà không xét quoted-string và escape. Quan trọng hơn, **RFC chuẩn hóa cú pháp, không bảo đảm tính xác thực**: một client tự tạo header `Forwarded` vẫn có thể đưa dữ liệu giả nếu gateway không loại bỏ.

### 4.2. `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`

Các trường truyền thống thường gặp:

```http
X-Forwarded-For: 192.0.2.60, 198.51.100.9
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Forwarded-Port: 443

```

Ý nghĩa thường được các hệ thống triển khai:

- **`X-Forwarded-For`**: chuỗi địa chỉ được các proxy bổ sung.
- **`X-Forwarded-Proto`**: scheme công khai ở một chặng, thường giúp backend sau TLS termination tạo link HTTPS.
- **`X-Forwarded-Host`**: authority/hostname công khai trước khi proxy rewrite `Host`.
- **`X-Forwarded-Port`**: port liên quan tới endpoint công khai theo quy ước sản phẩm.

Đây là **quy ước phổ biến**, không phải bảo đảm tất cả sản phẩm tạo hoặc diễn giải chúng hoàn toàn giống nhau. Một số stack ưu tiên `Forwarded`, số khác ưu tiên họ `X-Forwarded-*`. Nếu cả hai hiện diện mà mâu thuẫn, ứng dụng cần **chính sách ưu tiên hoặc từ chối rõ ràng** ở biên tin cậy; không cộng dồn ngẫu nhiên các nguồn.

### 4.3. `Via` mô tả đường qua intermediary, không xác thực client

Theo HTTP Semantics, các proxy tạo/chuyển tiếp message có nghĩa vụ xử lý `Via` phù hợp để mô tả các protocol hops. Ví dụ:

```http
Via: 1.1 edge.example.test, 2 gateway.example.test

```

`Via` có thể giúp chẩn đoán loop, phiên bản giao thức và hành trình đi qua proxy. Tuy nhiên:

- Không phải mọi thiết bị/tuyến trong môi trường thực đều để lộ đường đi đầy đủ.
- Giá trị `Via` có thể bị client tự thêm trước khi vào biên public nếu không bị lọc.
- Không dùng `Via` để chứng thực danh tính, quyền admin hoặc nguồn IP người dùng.

Khác với `Forwarded`, `Via` chủ yếu nói về **các intermediary/protocol hops**, không nhằm mô tả một bản ghi danh tính đã được xác minh.

### 4.4. PROXY protocol nằm ngoài HTTP header

Một số load balancer hoặc reverse proxy truyền địa chỉ kết nối ban đầu cho upstream bằng **PROXY protocol** (v1/v2). Đây là metadata ở tầng kết nối, **không phải field `Forwarded` hay `X-Forwarded-For`**, và chỉ hoạt động khi cả hai đầu kết nối được cấu hình tương thích.

**Không bật chế độ tin PROXY protocol trên một cổng public cho bất kỳ peer nào**: người gửi có thể giả metadata nếu server không giới hạn peer được phép gửi. Tương tự header HTTP, phải kết hợp **network isolation và danh sách trusted peers**.

## 5. Trường end-to-end và trường theo từng hop

Một intermediary có thể chuyển tiếp phần lớn request fields tới origin, nhưng HTTP cũng có những field dùng **chỉ trên một chặng kết nối**.

### 5.1. `Connection` và các trường hop-by-hop ở HTTP/1.1

Ví dụ request HTTP/1.1:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Hop-Debug
X-Hop-Debug: edge-only
Accept: application/json

```

Proxy HTTP/1.1 khi forward phải xử lý `Connection` và các field được liệt kê trong đó theo quy tắc hop-by-hop. `X-Hop-Debug` trong ví dụ được liệt kê để áp dụng cho **chặng hiện tại**, không phải metadata end-to-end mà backend chắc chắn phải nhận.

Các trường liên quan tới quản lý kết nối/transfer như `Connection`, `Keep-Alive`, `Proxy-Connection` (không chuẩn nhưng từng được dùng), `Transfer-Encoding` và `Upgrade` có những quy tắc đặc biệt; **không chuyển tiếp mù quáng**. `TE` có ngoại lệ/giới hạn riêng, đặc biệt khi HTTP/2 chỉ cho phép giá trị liên quan `trailers` theo quy tắc giao thức.

HTTP/2 và HTTP/3 **không dùng Connection và các connection-specific fields như HTTP/1.1**; một gateway chuyển đổi phiên bản phải lọc/chuyển các field đó đúng quy tắc. Cơ chế đóng khung dữ liệu HTTP/2/3 bằng DATA frames khác `Transfer-Encoding: chunked` của HTTP/1.1.

### 5.2. “End-to-end” không có nghĩa không thể bị thay đổi

Một field như `Accept` hoặc `Authorization` mang ý nghĩa giữa client và origin, nhưng intermediary vẫn có thể:

- Áp chính sách từ chối hoặc yêu cầu xác thực.
- Thay đổi một số metadata theo cấu hình được cho phép.
- Xử lý cache, nén/giải nén và điều chỉnh headers của response theo quy tắc HTTP.
- Rewrite authority/path khi reverse proxy vào một upstream khác.

Nếu trust boundary cho phép intermediary thay đổi dữ liệu, backend phải hiểu **nó đang nhận bản request do intermediary xây dựng**, không nhất thiết là bản byte ban đầu client đã gửi.

| Loại dữ liệu | Nên dùng cho việc gì? | Không nên giả định |
|---|---|---|
| `Accept`/`Accept-Language` | Thương lượng biểu diễn | Đây là dấu hiệu danh tính đáng tin. |
| `Authorization` | Credentials để xác minh với origin | Proxy không bao giờ đọc/sửa hoặc log nhầm chúng. |
| `Forwarded`/`X-Forwarded-*` | Metadata định tuyến/nguồn gọi nếu được kiểm soát | Tự có tính xác thực vì tên header. |
| `Via` | Mô tả một số hop trung gian | Danh sách bất biến và đầy đủ của mọi thiết bị. |
| `Connection` và các field liệt kê | Điều khiển hop HTTP/1.1 | Có thể chuyển nguyên xi qua H2/H3. |

## 6. TLS termination và thông tin về scheme/Host công khai

Giả sử browser gọi `https://api.example.test/v1/orders`. TLS được kết thúc tại CDN, sau đó CDN nói HTTP nội bộ với reverse proxy và backend:

```text
Browser ──HTTPS──> CDN ──HTTP hoặc TLS nội bộ──> Proxy ──HTTP──> Backend
```

Backend có thể quan sát kết nối trực tiếp là **HTTP**, trong khi người dùng đã sử dụng **HTTPS ở chặng public**. Nếu ứng dụng chỉ nhìn scheme của kết nối nội bộ, nó có thể tạo sai redirect:

```http
HTTP/1.1 302 Found
Location: http://api.example.test/login
Content-Length: 0

```

Trong thiết kế đúng, gateway có thể chuyển metadata scheme công khai qua một cơ chế đáng tin:

```http
Forwarded: for=192.0.2.60;proto=https;host=api.example.test

```

Hoặc các trường `X-Forwarded-Proto` và `X-Forwarded-Host` theo contract nội bộ. Ứng dụng có thể dùng **public base URL được cấu hình rõ** hoặc metadata đã được ingress **xác thực, lọc và chuẩn hóa** để tạo redirect/link HTTPS.

### 6.1. Host header poisoning và URL giả

Một request từ client ngoài trình duyệt có thể khai:

```http
GET /v1/password-reset/link HTTP/1.1
Host: attacker.example.test
X-Forwarded-Host: attacker.example.test

```

Nếu ứng dụng tạo liên kết email đặt lại mật khẩu bằng `X-Forwarded-Host` không tin cậy, kẻ tấn công có thể khiến server sinh URL dẫn tới host sai. Đây là một dạng **host-header poisoning**; tác động cụ thể tùy ứng dụng và cách dùng token/link.

Biện pháp:

1. **Giới hạn/kiểm tra Host hợp lệ** ở edge và ứng dụng theo domain công khai được sở hữu.
2. **Xóa các forwarded host/proto do caller tự khai** ở điểm nhận request từ Internet.
3. Chỉ lấy scheme/host từ **metadata đã xác minh** hoặc **cấu hình public base URL** khi tạo URL nhạy cảm.
4. Kiểm tra redirect target và không tự chuyển thông tin xác thực sang origin ngoài danh sách cho phép.

**`Host` là authority của request, không phải cơ chế xác thực danh tính người dùng**. Trong HTTP/2/3, `:authority` cũng cần được quản lý nhất quán; gateway không được tin các trường authority mâu thuẫn và dùng chúng cho mục tiêu bảo mật mà không kiểm tra.

### 6.2. Không dùng `X-Forwarded-Proto: https` để suy ra mọi chặng đều an toàn

`X-Forwarded-Proto: https` chỉ thể hiện **một lời khai về scheme**. Nó không chứng minh kết nối proxy → backend được mã hóa hay không, token có bị lộ trên một chặng nội bộ hay không, hoặc client thật sự đi qua HTTPS nếu gateway không kiểm chứng nguồn. Muốn bảo vệ credentials cần thiết kế TLS, mTLS hoặc cơ chế mạng nội bộ phù hợp cho các chặng liên quan.

## 7. Ranh giới tin cậy: nơi nào được phép tạo metadata?

Một mô hình rõ ràng là:

```mermaid
flowchart TD
    U["Internet / Caller không đáng tin"] --> B["Public edge: trust boundary"]
    B --> C["Vùng backend chỉ nhận từ edge đáng tin"]
    B -. "Loại bỏ forwarded headers của caller" .-> D["Chuẩn hóa client IP, scheme, host"]
    D --> C
    C --> E["Xác thực credentials và gắn principal"]
    E --> F["Phân quyền trên tài nguyên"]
```

Để đạt được mô hình này, không thể chỉ thêm một dòng code đọc `X-Forwarded-For`. Cần thiết kế **cả nguồn metadata và kênh truyền**:

1. **Xác định ingress public duy nhất hoặc các ingress được cho phép.** Backend không được để Internet truy cập trực tiếp qua cổng khác không có bộ lọc.
2. **Cho phép backend chỉ nhận kết nối từ trusted peers** (ví dụ nhóm reverse proxy, service mesh hoặc kết nối đã xác thực phù hợp).
3. **Tại public edge, xác định những field do caller có thể đặt** và xóa/ghi đè các forwarding fields mà backend dự định tin.
4. **Tạo metadata từ nguồn quan sát được:** peer IP, TLS/scheme ở chặng public, host đã kiểm tra theo allowlist và các giá trị đã được xác thực.
5. **Nếu có nhiều proxy**, mỗi hop phải biết ai đã đặt trường nào và quy tắc nối/ghi đè; tránh việc một proxy tin mù quáng lời khai từ phía trước không được quản lý.
6. **Phân tách dữ liệu nhận diện với dữ liệu quyền:** resolve identity/tenant từ authentication và kiểm tra quyền đối với resource, không lấy “client IP/header” làm admin.
7. **Log có nguồn gốc:** phân biệt peer transport, client IP đã suy ra theo trusted chain và raw untrusted header nếu có nhu cầu chẩn đoán.

### 7.1. Chính sách ví dụ ở public reverse proxy

Đoạn cấu hình **minh họa**, không phải mẫu an toàn đầy đủ cho mọi hệ thống Nginx:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    # ssl_certificate / ssl_certificate_key và các kiểm soát TLS
    # phải được cấu hình hợp lệ ở triển khai thực.

    location / {
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header Forwarded "";
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://backend;
    }
}
```

Giả định của ví dụ: **Nginx là edge trực tiếp nhận HTTPS từ người gọi**, `$remote_addr` ở đây thực sự là peer public, hostname hợp lệ đã được xác định, và upstream `backend` chỉ nhận lưu lượng từ edge này. Nếu có CDN trước Nginx, `$remote_addr` có thể là **IP của CDN**, không phải IP người dùng; cấu hình phải dựa trên danh sách CDN/trusted peers và cơ chế chuyển tiếp được quản lý.

Trong Nginx, việc đặt một header upstream thành chuỗi rỗng có thể khiến nó không được chuyển tiếp; cú pháp và tính tương thích phải kiểm tra với **phiên bản proxy thật**. Đây không phải lệnh bảo đảm đã xử lý mọi kiểu metadata (ví dụ `X-Real-IP`, vendor-specific headers, PROXY protocol hoặc routing đặc biệt). Cần chính sách tường minh cho toàn bộ đường đi và kiểm thử giả mạo header.

### 7.2. Vì sao `proxy_add_x_forwarded_for` không phải mặc định an toàn cho mọi biên?

Một số proxy cung cấp cách **nối** địa chỉ vào `X-Forwarded-For` thay vì **thay thế**. Nối là hữu ích **bên trong một chuỗi proxy đã tin cậy** để giữ các hop, nhưng ở biên Internet có thể giữ lại một giá trị do caller giả mạo.

Nếu backend chọn phần tử trái nhất mà không xác minh trust chain, nó sẽ nhầm địa chỉ caller tự khai. Bởi vậy, cần quyết định rõ **chỗ nào xóa chuỗi cũ**, **chỗ nào nối**, và **backend sẽ phân tích theo danh sách proxy đáng tin như thế nào**.

## 8. Xác thực, phân quyền và multi-tenant không thể dựa vào header chuyển tiếp

Ví dụ ứng dụng nhận:

```http
GET /v1/tenants/t-99/invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
X-Tenant-Id: t-99
X-Forwarded-For: 127.0.0.1

```

Điều **không được làm**:

- Nếu `X-Forwarded-For` là loopback thì tự cấp admin.
- Nếu `X-Tenant-Id` là `t-99` thì tự cho phép đọc hóa đơn của tenant đó.
- Nếu caller gửi một token dạng JWT trông hợp lệ thì tin ngay các claims mà không xác minh chữ ký, issuer/audience, hạn dùng và scope.

Điều **cần làm**:

1. Xác thực credential theo cơ chế hệ thống.
2. Ràng buộc principal với tenant/quyền đã được cấp.
3. Kiểm tra quyền **trên object/endpoint cụ thể**, kể cả khi ID xuất hiện trong path, query, body hoặc header.
4. Áp chính sách IP allowlist nếu thực sự cần như **một lớp bổ sung**, sử dụng địa chỉ đã được xác định qua trusted network metadata.
5. Log sự kiện từ chối với mã máy và correlation ID, không ghi bí mật.

### 8.1. `Authorization` khác `Proxy-Authorization`

`Authorization` truyền credential tới **origin server** theo scheme được hỗ trợ. `Proxy-Authorization` hướng đến **proxy cần xác thực**, thường gắn với response `407 Proxy Authentication Required` và `Proxy-Authenticate`.

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

Proxy không nên tự trộn credentials dành cho nó vào credentials của origin. Khi có nhiều chặng, phải quản lý rõ token nào được gửi cho bên nào. Header nhận từ client chỉ trở thành credential đáng tin **sau quy trình xác thực của đúng bên nhận**, không phải vì proxy đã chuyển tiếp.

### 8.2. `Origin`, CORS và CSRF không thay thế authentication

`Origin: https://app.example.test` nói về ngữ cảnh khởi tạo trong trình duyệt khi header được gửi. `Access-Control-Allow-Origin` trong response quyết định liệu JavaScript từ một origin có được đọc response cross-origin theo chính sách browser.

**CORS không phải danh sách user được phép**. Một HTTP client ngoài browser không bị JavaScript same-origin policy giới hạn và có thể tự đặt `Origin`. Ngược lại, ứng dụng dùng cookie phiên còn cần bảo vệ **CSRF** cho thao tác thay đổi trạng thái, thông qua SameSite, CSRF token và/hoặc kiểm tra nguồn theo mô hình phù hợp.

## 9. Tracing và correlation ID: ai có quyền chọn định danh?

Để tìm một request đi qua nhiều hop, các dịch vụ thường trao đổi một hoặc nhiều field quan sát:

```http
X-Request-ID: req-812
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

`traceparent` theo W3C Trace Context mang thông tin trace và parent span, hỗ trợ liên kết các spans khi tracing phân tán; `tracestate` có thể mang metadata theo hệ sinh thái tracing. `baggage` của W3C là cơ chế **truyền metadata ứng dụng giữa các chặng**. `X-Request-ID` là quy ước triển khai phổ biến, không phải header authentication chuẩn.

Các vấn đề an toàn:

- Caller có thể **chủ động gửi** `traceparent` hoặc `X-Request-ID`; đừng coi chúng là nguồn xác thực.
- Ingress có thể chọn **giữ hoặc tạo lại** trace ID theo chính sách và chuẩn hóa format/size. Nếu giữ trace từ bên ngoài, phải giới hạn rủi ro giả mạo ID, sampling không mong muốn và chi phí tracing.
- `baggage` có thể đi qua nhiều dịch vụ; **không đưa token, mật khẩu, dữ liệu cá nhân hoặc claims quyền nhạy cảm** vào đó.
- Trace ID và request ID dùng cho **correlation**, không phải chìa khóa truy cập dữ liệu. Endpoint xem log/trace vẫn phải có phân quyền.
- Khi log raw header, phải có redaction, length limits và xử lý ký tự điều khiển để chống log injection.

### 9.1. Tách giá trị nguyên thủy và giá trị đã xác minh trong log

Một log hữu ích có thể ghi các trường riêng:

```text
requestId=req-edge-812
traceId=4bf92f3577b34da6a3ce929d0e0e4736
transportPeer=203.0.113.8
resolvedClientIp=192.0.2.60
resolvedClientIpSource=trusted-edge-chain
authenticatedPrincipal=user-42
tenantId=t-12
httpMethod=GET
targetPath=/v1/tenants/t-12/orders
responseStatus=200
```

Đây là **định dạng log do ứng dụng tự thiết kế**, không phải bộ trường HTTP chuẩn. Chỉ ghi `resolvedClientIpSource=trusted-edge-chain` khi thực sự có một cơ chế xác minh chuỗi proxy đáng tin; đừng dùng nhãn này để che giấu việc đơn thuần đọc `X-Forwarded-For`.

IP, ID tài khoản và thông tin request có thể là dữ liệu cá nhân: cần quyền truy cập log, thời hạn lưu phù hợp và không ghi token/cookie/bodies nhạy cảm.

## 10. HTTP cache, redirect và content negotiation bị ảnh hưởng thế nào?

### 10.1. Cache nhìn target URI và các trường chọn biến thể

HTTP cache thường phân biệt response dựa trên **method và target URI**, kết hợp quy tắc cache và request fields được `Vary` chỉ định. Những trường như `Accept`, `Accept-Language`, `Accept-Encoding` có thể ảnh hưởng biểu diễn được chọn:

```http
GET /docs/start HTTP/1.1
Host: docs.example.test
Accept-Language: vi
Accept-Encoding: gzip

```

Response có thể mang:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=300

```

Đây là **đoạn minh họa response headers**, không hiển thị body đầy đủ. `Vary` hướng dẫn cache phân biệt các biến thể tương ứng; nó **không chứng minh giá trị header đến từ caller thật hay proxy**.

### 10.2. Mâu thuẫn authority có thể làm sai cache hoặc tạo redirect

Nếu CDN dùng một host làm cache key, proxy rewrite `Host` và ứng dụng lại lấy `X-Forwarded-Host` không đáng tin để tạo response, nội dung/cookie/redirect có thể mang domain không đúng. Cần:

- Xác định **public authority chuẩn** và danh sách host hợp lệ.
- Chống route/caching bị trộn giữa các virtual host.
- Chỉ dùng forwarded host/proto đã qua trusted boundary.
- Không tạo redirect/absolute URL từ trường caller có thể giả mạo mà không validate.

Một số proxy còn thêm thông tin cache như `Age`, `Via` hoặc `Cache-Status` trong response theo quy tắc/triển khai. Chúng giúp quan sát xử lý **của trung gian**, nhưng **không chứng minh tài khoản được xác thực** và có thể khác nhau giữa các dịch vụ.

### 10.3. Response chứa dữ liệu riêng tư

Khi response phụ thuộc credentials/cookie/tenant, shared cache cần thực thi quy tắc cache HTTP phù hợp; các API thường dùng `Cache-Control: private` hoặc `no-store` theo nhu cầu. Không mặc định rằng có `Vary: Authorization` là đủ để mọi shared cache có thể phục vụ response chứa dữ liệu người dùng một cách an toàn.

Nếu CDN thực hiện authentication và inject header nội bộ, phải kiểm tra backend **chỉ tin header ấy khi nó đến từ đường đi được bảo vệ**; đồng thời tránh cho phép client ngoài bypass CDN và tự gửi header tương tự.

## 11. Java/Spring Boot: đọc dữ liệu nhưng không ngầm tin

### 11.1. Forwarded headers và cách Spring tạo URL

Trong Spring Boot 3, hệ thống có thể cấu hình cách áp dụng forwarded headers. Ví dụ:

```yaml
server:
  forward-headers-strategy: framework
```

Cấu hình này yêu cầu framework tham gia xử lý forwarded headers để thể hiện scheme/host/client metadata theo khả năng và phiên bản được dùng. **Nó không tự xác thực proxy** và **không đảm bảo caller không thể giả header**. Nếu ingress public chuyển nguyên vẹn `Forwarded` hoặc `X-Forwarded-*` từ Internet, việc bật cơ chế này có thể khiến ứng dụng sử dụng dữ liệu giả khi tạo absolute URL hoặc lấy thông tin request.

Các lựa chọn cấu hình ở Spring Boot còn có thể là cách xử lý của servlet container (`native`), xử lý ở framework hoặc không sử dụng forwarded headers. Tên property, mặc định và phạm vi ảnh hưởng cần được kiểm tra theo **phiên bản Spring Boot và web server thực tế**.

**Lựa chọn an toàn trước hết là cấu hình mạng và proxy:** chỉ cho backend nhận từ trusted ingress; ingress xóa/ghi lại forwarding metadata; kiểm soát host/proto; sau đó mới bật xử lý forwarded fields nếu ứng dụng thật sự cần.

### 11.2. `HttpServletRequest.getRemoteAddr()` có ý nghĩa theo cấu hình

Trong môi trường servlet, `request.getRemoteAddr()` thường mô tả địa chỉ phía gọi trên kết nối mà container quan sát. Nhưng **filter/valve/wrapper xử lý forwarded headers có thể làm giá trị API này phản ánh địa chỉ client được suy ra**, không còn là IP peer vật lý ban đầu.

Do đó, trước khi đặt tên biến `trustedClientIp` cho kết quả `getRemoteAddr()`, phải biết có những filter/native handlers nào được bật. Nếu cần so sánh **transport peer** với **resolved client address**, hãy thiết kế logging/observability ở đúng tầng có cả hai, không tự suy diễn từ một API sau khi request đã được wrap.

### 11.3. Controller đọc header không phải controller xác thực header

Ví dụ Spring MVC:

```java
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderView> get(
            @PathVariable String orderId,
            Principal principal) {
        // Chỉ thực thi sau khi security filter xác thực principal.
        // Service phải kiểm tra quyền trên chính orderId.
        if (principal == null) {
            throw new IllegalStateException(
                    "Endpoint requires authenticated principal");
        }
        return ResponseEntity.ok(
                service.findVisibleOrder(principal.getName(), orderId));
    }
}
```

`OrderService` và `OrderView` là kiểu ứng dụng giả định. Đoạn code tập trung vào việc **không lấy identity từ `X-User-Id` hoặc `X-Tenant-Id` caller tự đặt**. Trong ứng dụng thật, Spring Security phải cấu hình endpoint yêu cầu authentication, còn service/policy layer phải thực thi authorization đúng cách. Nhánh `IllegalStateException` chỉ minh họa rằng không nên âm thầm coi principal rỗng là user; một API production nên trả lỗi `401` phù hợp qua security chain.

### 11.4. Nếu proxy truyền danh tính đã xác thực bằng header thì sao?

Một số kiến trúc dùng API gateway để xác thực JWT/session rồi bổ sung header nội bộ như `X-Authenticated-User`. Thiết kế này **có thể hoạt động**, nhưng yêu cầu chặt chẽ:

1. Gateway phải **loại bỏ header cùng tên từ caller**, kể cả trường hợp trùng field hoặc biến thể được parser xử lý khác.
2. Backend **không nhận request trực tiếp từ Internet**, chỉ nhận từ gateway đã xác thực/được phép.
3. Kênh gateway → backend phải được bảo vệ theo mô hình tin cậy (mạng riêng, mTLS hoặc cơ chế tương đương).
4. Danh tính/tenant/claims phải được chuẩn hóa và có hợp đồng rõ; backend vẫn kiểm tra quyền cần thiết.
5. Nếu có nhiều gateways hoặc đường đi bypass, mọi hop phải có cùng chính sách.

Nếu không đảm bảo được những điều này, caller có thể gửi `X-Authenticated-User: admin` và đánh lừa backend. **Tên header không phải bằng chứng đã xác thực**.

## 12. Thực hành với `curl`: quan sát và thử giả mạo an toàn

Các ví dụ chỉ áp dụng cho **server thử nghiệm do bạn sở hữu/được phép kiểm thử** tại `http://localhost:8080`. Không thử giả mạo header vào dịch vụ của bên thứ ba, và không sử dụng token/cookie thật trong trace được chia sẻ.

### 12.1. Gửi request bình thường

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/orders/o-149'
```

Quan sát method, target URI, `Host`, status và các response fields. Nếu request đi qua proxy, so sánh log tại **proxy** và **ứng dụng** để biết trường nào đã được thêm hoặc rewrite.

### 12.2. Thử `X-Forwarded-For` do caller tự khai

```bash
curl --http1.1 -i -v \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: https' \
  'http://localhost:8080/v1/debug/request-context'
```

Endpoint `/v1/debug/request-context` là **giả định**, chỉ nên dựng trong môi trường test có hạn chế quyền và không công khai metadata nhạy cảm. Điều cần kiểm tra:

- Nếu đi qua **public edge**, các header giả có bị xóa/ghi đè không?
- Backend nhận giá trị nào và biết nó đến từ đâu?
- Quyết định authentication/authorization có bị ảnh hưởng bởi `127.0.0.1` không?
- Ứng dụng có tạo absolute link như HTTPS dù kết nối local chỉ là HTTP vì tin header giả không?

**Kỳ vọng an toàn:** metadata không đáng tin **không thể cấp thêm quyền** hoặc khiến ứng dụng chấp nhận origin/scheme/host không được kiểm soát.

### 12.3. Thử `Forwarded` và `Host` mâu thuẫn

```bash
curl --http1.1 -i -v \
  -H 'Forwarded: for=192.0.2.60;proto=https;host=unexpected.example.test' \
  'http://localhost:8080/v1/debug/request-context'
```

Không kết luận rằng vì output controller hiển thị `unexpected.example.test` thì header đó đáng tin. Mục tiêu là xác định **framework có đang dùng forwarded host/proto không** và liệu ingress có lọc hay không. Với một API public, chỉ dùng host công khai được phép để tạo link/redirect sau khi xác minh.

### 12.4. Gửi `Origin` để xem CORS, không phải authentication

```bash
curl --http1.1 -i \
  -H 'Origin: https://app.example.test' \
  'http://localhost:8080/v1/public-catalog'
```

`curl` vẫn có thể đọc response ngay cả khi không có `Access-Control-Allow-Origin` vì **nó không thực thi JavaScript CORS policy của browser**. `Origin` là thông tin ngữ cảnh, không phải quyền truy cập; nếu endpoint cần auth thì vẫn phải xác thực và phân quyền riêng.

### 12.5. So sánh truy vết nhiều hop

Trong môi trường test có edge và backend, gửi hai request với `X-Request-ID` do client đặt:

```bash
curl --http1.1 -i \
  -H 'X-Request-ID: caller-chosen-123' \
  'http://localhost:8080/v1/orders/o-149'
```

Kiểm tra edge **giữ, chuẩn hóa, hay thay bằng ID do nó tạo** theo policy. Đối chiếu ID trong log giữa các hop. Không được coi `X-Request-ID` do caller tự chọn là credential hoặc mã bí mật để truy cập log.

## 13. Tình huống chẩn đoán thực tế

| Hiện tượng | Giả thuyết và bước kiểm tra | Điều không nên kết luận vội |
|---|---|---|
| Backend log `127.0.0.1` cho client public | Request dùng `X-Forwarded-For` giả, framework tin chain sai, hoặc backend chạy local/proxy. | “Caller thật đang ở localhost.” |
| Backend tạo redirect `http://...` dù website dùng HTTPS | TLS termination ở proxy, thiếu/sai forwarded proto hoặc cấu hình public base URL. | “Client đã gửi HTTP không mã hóa.” |
| Redirect hoặc email link trỏ tới host lạ | `Host`/`X-Forwarded-Host` không được validate, proxy rewrite sai. | “Host do proxy thêm nên chắc an toàn.” |
| Chỉ request qua CDN thất bại CORS | Edge thay đổi `Origin`/response `Vary`/CORS headers, hoặc preflight được xử lý khác. | “Token người dùng sai.” |
| Tracing xuất hiện trace ID khó hiểu | Caller đặt `traceparent`, gateway giữ/đổi ID, sampling khác nhau. | “Trace ID xác thực được caller.” |
| Client nhận `403` nhưng curl gửi Origin khác lại thấy kết quả | Ứng dụng có thể dùng sai Origin làm cơ chế phân quyền. | “CORS chính là authentication.” |
| Shared cache phục vụ nhầm biến thể của hai host | Cache key, authority rewrite, `Vary` hoặc chính sách tenant cache sai. | “Chỉ cần tăng TTL cache.” |
| Spring `getRemoteAddr()` khác IP socket được proxy log | Filter/native forwarded handler đã rewrite effective request metadata. | “Servlet container hỏng.” |
| Một hop báo HTTP/2, backend báo HTTP/1.1 | Gateway chuyển đổi giao thức. | “Client và backend phải cùng phiên bản HTTP.” |
| Không có HTTP status tại backend | CDN/WAF/proxy có thể chặn trước, hoặc lỗi DNS/TLS/transport. | “Chắc controller đã trả `500`.” |

### 13.1. Quy trình điều tra ngắn gọn

1. **Chọn một request ID** và tìm nó ở client, edge, proxy và backend nếu hệ thống có hỗ trợ correlation.
2. **Ghi lại từng hop:** source peer IP, destination authority, scheme/TLS, HTTP version, path rewrite và response source.
3. **Phân biệt raw input và effective context:** caller gửi những gì, proxy lọc/ghi đè gì, framework suy ra gì.
4. **Đối chiếu trusted proxies và network access:** backend có đường bypass hay không.
5. **Kiểm tra authorization độc lập:** user/tenant từ cơ chế xác thực nào, đã kiểm tra quyền trên tài nguyên chưa.
6. **Xem cache/redirect/CORS** nếu response khác giữa đường trực tiếp và đường qua edge.
7. **Che secrets và dữ liệu cá nhân** trước khi chia sẻ log hay trace cho bên khác.

## 14. Bài tập tình huống và đáp án

### Bài 1 — IP thật ở đâu?

Client `192.0.2.60` đi qua CDN `198.51.100.9` và reverse proxy `203.0.113.8` vào backend. Ứng dụng có kết nối trực tiếp từ `203.0.113.8`, còn `X-Forwarded-For` chứa `192.0.2.60, 198.51.100.9`. `getRemoteAddr()` mặc định có chắc là IP client?

**Đáp án:** Không. Nếu chưa có handler forwarding thay đổi effective request, remote peer thường là reverse proxy `203.0.113.8`. Nếu Spring/container bật forwarded handling, API có thể trả địa chỉ đã suy ra; phải biết cấu hình. Client IP chỉ đáng tin theo trusted chain đã kiểm tra.

### Bài 2 — Header giả do caller gửi

Một người gọi tự thêm `X-Forwarded-For: 127.0.0.1`. Backend thấy loopback và cho vào admin panel. Lỗi nằm ở đâu?

**Đáp án:** Backend đã biến **metadata do caller có thể tự khai** thành **bằng chứng phân quyền**. Phải kiểm tra danh tính/quyền đúng cơ chế, chỉ tin forwarding metadata từ trusted ingress và xóa giá trị giả ở biên; không dùng IP loopback khai trong header để cấp admin.

### Bài 3 — `Forwarded` chuẩn có luôn đáng tin hơn `X-Forwarded-For`?

Một ứng dụng chuyển từ `X-Forwarded-For` sang `Forwarded` RFC 7239 và tin mọi giá trị `for`. Có hết nguy cơ giả mạo không?

**Đáp án:** Không. RFC 7239 chuẩn hóa **cú pháp/ý nghĩa**, không xác thực người tạo field. Client vẫn có thể gửi `Forwarded` giả nếu edge không lọc. Trust boundary quan trọng hơn tên field.

### Bài 4 — Vì sao cả `Host` và `Origin` đều xuất hiện?

`Host: api.example.test` và `Origin: https://app.example.test` trong cùng request có mâu thuẫn không?

**Đáp án:** Không. `Host` biểu diễn **authority đích**; `Origin` có thể biểu diễn **web origin khởi tạo request**. Chúng thường khác nhau trong CORS; cả hai không tự chứng minh danh tính user.

### Bài 5 — Hệ thống HTTPS ngoài, HTTP trong

Browser gọi HTTPS, backend thấy HTTP và tạo URL `http://api.example.test/login`. Có nên tin ngay `X-Forwarded-Proto: https` do request gửi?

**Đáp án:** Chỉ khi field được **trusted proxy** tạo/chuẩn hóa và không thể do client giả hoặc bypass. Có thể cấu hình public base URL tin cậy. Header không tự bảo đảm TLS ở mọi chặng.

### Bài 6 — Header nào là hop-by-hop?

Request HTTP/1.1 có `Connection: X-Hop-Debug` và `X-Hop-Debug: edge-only`. Reverse proxy có nên tự động chuyển `X-Hop-Debug` tới backend không?

**Đáp án:** Không. Proxy phải xử lý các field được liệt kê trong `Connection` theo quy tắc hop-by-hop; chúng không tự trở thành metadata end-to-end. HTTP/2/3 còn có hạn chế với connection-specific fields.

### Bài 7 — Tạo link reset password

Backend dùng `X-Forwarded-Host` chưa xác minh làm hostname cho link reset password. Rủi ro?

**Đáp án:** Caller có thể giả header để làm ứng dụng tạo link trỏ tới hostname do attacker kiểm soát. Cần allowlist host/public base URL, trusted ingress, lọc field đầu vào và kiểm soát link nhạy cảm.

### Bài 8 — Proxy gắn `X-Authenticated-User`

API gateway xác thực JWT rồi gắn `X-Authenticated-User: user-42`. Backend có thể dùng field đó làm identity khi nào?

**Đáp án:** Chỉ khi gateway **xóa header trùng từ client**, backend chỉ nhận request từ gateway được xác thực/cho phép, đường truyền bảo vệ, claim được chuẩn hóa và backend thực hiện phân quyền thích hợp. Nếu caller bypass được gateway, field đó không còn đáng tin.

### Bài 9 — `Via` và `traceparent`

Một request có `Via: 1.1 edge` và `traceparent`. Hai trường có chứng minh ai là user đã đăng nhập không?

**Đáp án:** Không. `Via` hỗ trợ mô tả protocol hops; `traceparent` phục vụ correlation/tracing và có thể do caller cung cấp. Danh tính phải đến từ authentication, còn quyền phải được kiểm tra riêng.

### Bài 10 — CORS có cấp quyền không?

Client ngoài browser dùng curl đặt `Origin: https://trusted.example.test` và đọc được response từ API thiếu authentication. Vậy CORS đã bảo vệ API chưa?

**Đáp án:** Không. CORS chủ yếu giới hạn **JavaScript ở browser đọc cross-origin response**; curl không bị browser CORS policy cưỡng chế. API nhạy cảm phải xác thực và phân quyền độc lập.

### Bài 11 — Dùng giá trị nào để log?

Ứng dụng ghi `clientIp=X-Forwarded-For[0]` và `verified=true`. Tại sao dễ sai?

**Đáp án:** Phần tử trái nhất có thể do caller giả. Cờ `verified=true` chỉ đúng khi đã xác minh trusted chain. Log nên phân biệt peer transport, raw forwarded claim và client IP được xác định từ chính sách proxy đáng tin.

### Bài 12 — Backend không thấy lỗi từ chối ở CDN

Client nhận `431 Request Header Fields Too Large`, nhưng không có log controller. Điều đó có thể xảy ra không?

**Đáp án:** Có. CDN/WAF/reverse proxy có thể trả `431` khi request fields quá lớn **trước khi** backend nhận request. Cần kiểm tra response source và log tại chặng đã từ chối, không giả định controller xử lý mọi lỗi HTTP.

## 15. Checklist triển khai ranh giới dữ liệu caller và intermediary

| Câu hỏi kiểm tra | Kết quả mong muốn |
|---|---|
| Có sơ đồ các hop và vùng tin cậy? | Biết client, CDN, ingress, service mesh, backend và kết nối nào được phép. |
| Backend có thể bị gọi vòng qua edge? | Không, hoặc mọi đường đều có chính sách tương đương. |
| Header forwarding do client tự đặt có bị xử lý? | Bị xóa/ghi đè ở biên hoặc phân tích theo trusted chain rõ ràng. |
| Ai tạo `Forwarded`/`X-Forwarded-*`? | Có contract, danh sách trusted peers và chiến lược mâu thuẫn rõ. |
| IP transport và client IP đã suy ra có bị nhầm? | Không; nguồn và cách tính của mỗi giá trị được ghi rõ. |
| Scheme/Host dùng tạo redirect đã được xác minh? | Có allowlist/public base URL và metadata TLS đáng tin. |
| Header hop-by-hop có bị forward mù quáng? | Không; `Connection`/framing được xử lý đúng phiên bản HTTP. |
| Token, cookie và tenant có được bảo vệ? | Có authentication, authorization theo tài nguyên, TLS và redaction. |
| Metadata identity do gateway cấp có chống giả? | Gateway lọc caller header; backend chỉ tin kênh gateway đã bảo vệ. |
| Tracing/baggage có giới hạn và được kiểm tra? | Có chính sách định dạng/kích thước, không mang secrets. |
| Cache và CORS có được xử lý độc lập khỏi auth? | Có; `Vary`/cache policy, Origin/CORS và quyền người dùng không lẫn nhau. |
| Có kiểm thử giả mạo header ở môi trường test? | Có, không thể nâng quyền/đổi host/giả IP bằng header do caller gửi. |
| Có log đa hop đủ chẩn đoán? | Có correlation ID, nguồn response và phân biệt raw/effective context. |

## Ghi nhớ

**HTTP request đi qua trung gian không còn đơn giản là “bản gốc client gửi” được chuyển nguyên xi.** Proxy có thể bổ sung, loại bỏ hoặc thay đổi metadata để định tuyến, đo lường, xử lý cache hoặc mô tả nguồn kết nối. `Forwarded`, `X-Forwarded-*`, `Via` và tracing headers hữu ích để vận hành, **nhưng tên header không tự tạo sự tin cậy**.

Muốn dùng thông tin trung gian để xác định IP client, scheme/host public hoặc identity đã xác thực, phải có **trusted network path, quy tắc lọc ở ingress, cấu hình proxy nhất quán, và kiểm tra quyền độc lập**. Phân biệt rõ **raw caller input**, **transport peer**, **forwarded claim** và **verified context** giúp hệ thống Java nhận đúng request, tạo redirect chính xác, cache an toàn và chống giả mạo metadata trên HTTP/1.1, HTTP/2 và HTTP/3.

**Nguồn chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: target URI, HTTP fields, intermediaries, Via, authentication); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 7239 (*Forwarded HTTP Extension*); RFC 6454 (*The Web Origin Concept*); RFC 9457 (*Problem Details for HTTP APIs*). Với `traceparent`/`tracestate`/`baggage`, tham khảo W3C Trace Context và W3C Baggage; với Spring Boot, Nginx và PROXY protocol, cần đối chiếu tài liệu phiên bản triển khai thực tế.
