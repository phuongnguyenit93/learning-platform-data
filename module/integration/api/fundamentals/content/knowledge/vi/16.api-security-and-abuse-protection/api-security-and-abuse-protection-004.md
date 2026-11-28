# Rủi ro SSRF khi API nhận URL hoặc truy cập tài nguyên bên ngoài

Một ứng dụng bán hàng muốn tải ảnh sản phẩm từ URL do đối tác gửi. API cung cấp endpoint `POST /v1/product-images/import`, nhận một trường `sourceUrl` rồi dùng HTTP client của backend tải ảnh. Request hợp lệ về cú pháp, người gọi đã đăng nhập, và URL trông giống một địa chỉ web. Vậy có thể gọi `GET` tới địa chỉ đó ngay không?

**Không.** Nếu URL do caller kiểm soát, server có thể bị khiến gửi request tới **đích mà chính caller không có quyền truy cập**, chẳng hạn dịch vụ nội bộ, cổng quản trị, địa chỉ loopback hoặc hệ thống metadata của môi trường cloud. Rủi ro này gọi là **Server-Side Request Forgery (SSRF)** — *giả mạo yêu cầu từ phía máy chủ*. Một API vốn chỉ định “tải ảnh từ Internet” có thể vô tình trở thành đường đi vào mạng riêng hoặc kênh rò rỉ dữ liệu.

Bài thuộc chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** của module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu module, API là **hợp đồng giao tiếp giữa các hệ thống**: ngoài request–response, dữ liệu và HTTP, ta phải xác định các ranh giới tin cậy, hành vi lỗi, độ tin cậy, hiệu năng và khả năng tương thích. Bài này tập trung vào cách **nhận diện, ngăn chặn và kiểm thử SSRF** trong các API tải URL hoặc chủ động kết nối tới tài nguyên bên ngoài.

> **Thông điệp chính:** URL là **đầu vào không đáng tin** nếu đến từ client, đối tác, webhook hoặc nội dung được xử lý. **Validate một chuỗi URL không đủ**; chính sách phải bảo vệ **đích mạng thực sự được kết nối**, các bước redirect, DNS, credential và mọi thành phần có khả năng phát sinh request ngoài ý muốn.

Các endpoint, hostname, ngưỡng thời gian, mã lỗi và dữ liệu của bài là **ví dụ cho việc học**, không phải một dịch vụ đang vận hành. Những thử nghiệm an ninh chỉ nên thực hiện trong **môi trường bạn được phép kiểm tra**, không sử dụng endpoint của tổ chức khác.

## 1. SSRF là gì và vì sao server bị lợi dụng?

Trong một request HTTP thông thường, client quyết định gọi API đã được công bố. Với chức năng “fetch URL”, client lại cung cấp **đích cho một request thứ hai** do backend thực hiện:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client bên ngoài
    participant A as API nhập ảnh
    participant H as HTTP client của server
    participant N as Đích mạng
    C->>A: POST /import {sourceUrl: "..."}
    A->>H: Tạo yêu cầu tải URL
    H->>N: HTTP request xuất phát từ mạng server
    N-->>H: Response
    H-->>A: Nội dung / lỗi
    A-->>C: Kết quả nhập ảnh
    Note over A,N: Nếu đích không được kiểm soát, server có thể kết nối ngoài ý định
```

Đường tin cậy khác nhau rất rõ:

- **Client bên ngoài** chỉ có quyền gọi chức năng nhập ảnh theo hợp đồng.
- **Backend** có thể nằm trong VPC/private network, nhìn thấy dịch vụ nội bộ, proxy, service discovery hoặc endpoint metadata mà client không thể gọi trực tiếp.
- **HTTP client của backend** sử dụng DNS, proxy, redirect, TLS và credential theo cấu hình của **môi trường server**, không phải của người gọi.
- **Nội dung phản hồi** có thể được gửi ngược cho client, ghi log, lưu trữ, trích xuất metadata hoặc tiếp tục đưa vào một parser khác.

Nếu backend lấy `sourceUrl` rồi gọi bất kỳ địa chỉ nào, người gọi được “mượn” **quyền kết nối mạng của server**, bất kể caller có bị chặn bởi firewall ở phía ngoài.

### 1.1. Mẫu API dễ xuất hiện SSRF

Các chức năng sau đều có thể mở ra khả năng kết nối outbound:

| Chức năng | Đầu vào có thể kiểm soát | Request thứ hai phát sinh ở đâu? |
| --- | --- | --- |
| Nhập ảnh bằng URL | `sourceUrl` trong JSON | Server tải ảnh rồi lưu |
| Tạo bản xem trước link | URL trong văn bản hoặc nội dung bài đăng | Worker lấy title, ảnh, favicon |
| Chuyển trang web thành PDF | URL trang nguồn | Renderer hoặc browser headless mở URL và tài nguyên phụ |
| Cấu hình webhook | `callbackUrl` của đối tác | Hệ thống gửi POST sự kiện tới URL |
| Kiểm tra endpoint hoặc status monitor | Host/URL dịch vụ cần kiểm tra | Backend gửi health-check |
| Import CSV/XML/JSON từ xa | `importUrl` | Job nền tải và parse file |
| Trích xuất ảnh từ HTML/SVG/PDF | URL hoặc đường dẫn tham chiếu trong tài liệu | Parser/renderer có thể tự tải tài nguyên phụ |
| Tải avatar/logo từ nhà cung cấp | URL trong hồ sơ người dùng | Proxy/cache ảnh của server |
| Đồng bộ tài liệu qua URL | Đường dẫn do hệ thống tích hợp gửi | Connector/ETL truy cập URL |

Điểm chung không phải **HTTP POST hay GET**, mà là **một bên ít tin cậy điều khiển điểm đến của hoạt động do server thực hiện**.

### 1.2. SSRF khác những lỗi dễ nhầm

| Khái niệm | Điểm khác chính |
| --- | --- |
| **SSRF** | Backend bị khiến gửi request tới đích do phía kém tin cậy điều khiển. |
| **CSRF** | Trình duyệt người dùng bị lợi dụng để gửi request mang quyền/session của họ tới ứng dụng đích. |
| **Open redirect** | Endpoint chuyển client sang URL khác; khi **server-side fetch tự theo redirect**, open redirect có thể trở thành một mắt xích SSRF. |
| **SQL injection** | Đầu vào phá vỡ cấu trúc câu truy vấn database, không phải kiểm soát đích outbound HTTP. |
| **XXE** | XML parser xử lý external entity; nếu việc đó dẫn tới fetch tài nguyên, XXE có thể tạo **đường SSRF gián tiếp**. |
| **LFI / truy cập file cục bộ** | Ứng dụng đọc file local ngoài quyền; đôi khi URL scheme như `file:` có thể liên quan, nhưng không phải mọi SSRF đều đọc file. |

Các rủi ro có thể **phối hợp**, ví dụ người dùng tải một file XML và parser tự tải URL bên ngoài. Chính sách chỉ đặt ở endpoint nhập ảnh chưa đủ nếu renderer, parser hoặc worker còn có khả năng gọi mạng.

## 2. Hậu quả: SSRF không chỉ là tải nhầm một URL

### 2.1. Đọc hoặc tác động tới dịch vụ nội bộ

Một backend có thể gọi được các dịch vụ chỉ lắng nghe trên **loopback**, private subnet hoặc service mesh. Nếu người gọi bên ngoài điều khiển URL, server có thể tiếp cận các endpoint này trong khi firewall ngăn kết nối trực tiếp từ Internet.

Ví dụ các lớp đích cần được bảo vệ:

- API quản trị nội bộ, dashboard, control plane và health endpoints.
- Dịch vụ database hoặc cache có cổng HTTP quản trị.
- Metadata endpoints của cloud/platform.
- Các service chỉ bảo vệ bằng “mạng nội bộ” mà thiếu authentication riêng.
- Endpoint cấp credential tạm thời cho workload.

Không phải đích nào cũng trả được thông tin; một số endpoint yêu cầu token, mTLS hoặc header đặc biệt. **SSRF không bảo đảm khai thác thành công** nhưng làm mất giả định rằng “chỉ dịch vụ nội bộ mới kết nối được”.

### 2.2. Lộ credential và dữ liệu nhạy cảm

Nếu backend tự gắn `Authorization`, `Cookie`, API key hoặc header nội bộ cho outbound request, credential có thể bị gửi tới đích không đáng tin. Ngay cả khi request không được gửi đến mạng riêng, server vẫn có thể làm lộ secret bằng cách **forward header sang host của attacker**.

Nếu API trả lại toàn bộ response tải được, nguy cơ tăng: dữ liệu nội bộ có thể bị **đưa ngược qua response**, file lưu trữ hoặc nội dung bản xem trước. Nếu API chỉ trả “thành công/thất bại”, các khác biệt về lỗi, kích thước và thời gian phản hồi vẫn có thể lộ thông tin về khả năng kết nối.

### 2.3. Quét mạng và làm cạn tài nguyên

Một chức năng fetch không giới hạn có thể bị lạm dụng để:

- Thử nhiều hostname/port để quan sát kết quả gián tiếp.
- Gửi request tới dịch vụ chậm khiến worker bị treo.
- Tải file rất lớn, nội dung nén mở rộng khổng lồ hoặc luồng không kết thúc.
- Sinh nhiều DNS lookup, TLS handshake, redirect và kết nối song song.
- Phát webhook tới những đích không được phê duyệt, tạo traffic ngoài mục đích.

Vì thế SSRF liên quan cả **bảo mật, khả dụng, chi phí và khả năng quan sát**, không chỉ kiểm tra URL có chứa `localhost`.

### 2.4. Blind SSRF

Trong **blind SSRF**, caller có thể không xem trực tiếp body response từ đích. Tuy nhiên request outbound vẫn có thể xảy ra. Không trả body về client **không phải biện pháp phòng vệ đầy đủ**. Hệ thống vẫn cần kiểm soát destination, credential, egress và side effect của outbound request.

## 3. Xác định ranh giới tin cậy bằng một ví dụ API

API mẫu:

```http
POST /v1/product-images/import HTTP/1.1
Host: api.catalog.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "productId": "prod_1042",
  "sourceUrl": "https://images.partner.example/catalog/prod_1042.jpg"
}
```

**Hợp đồng nghiệp vụ** chỉ cho phép tải ảnh từ các host đã phê duyệt, qua HTTPS, với kích thước và định dạng giới hạn. Một implementation kiểu:

```javascript
// PHẢN VÍ DỤ — không dùng với URL do client điều khiển
const response = await fetch(request.body.sourceUrl);
const data = await response.arrayBuffer();
await saveImage(data);
```

không thể hiện được bất kỳ hàng rào nào:

1. URL được hiểu và chuẩn hóa thế nào?
2. Scheme/port/hostname nào được phép?
3. Địa chỉ IP sau DNS có thuộc phạm vi đích được phép không?
4. HTTP client có thể dùng proxy hoặc tự theo redirect không?
5. Server có thể vô tình gửi credential mặc định không?
6. Nội dung tải về được giới hạn kích thước/thời gian ra sao?
7. Worker có thể kết nối tới mạng nội bộ kể cả khi validation ứng dụng lỗi không?

Không nên xem **“caller đã xác thực”** là lý do bỏ qua các bước trên. Một user hợp lệ vẫn có thể nhập URL nhầm hoặc tài khoản của họ bị chiếm đoạt.

### 3.1. Sơ đồ ranh giới bảo vệ

```mermaid
flowchart LR
    C["Client / nội dung chưa tin cậy"]
    A["API: kiểm tra schema<br/>và danh sách nguồn"]
    J["Job fetch với quyền tối thiểu"]
    P["Egress proxy / network policy<br/>chỉ cho đích đã phê duyệt"]
    E["Nguồn HTTP(S) được phép"]
    N["Loopback / private network<br/>metadata / control plane"]
    C -->|"sourceUrl"| A
    A -->|"job đã validate"| J
    J -->|"outbound"| P
    P -->|"allow"| E
    P -. "deny" .-> N
```

**Kiểm tra ở tầng ứng dụng và cưỡng chế ở tầng mạng phải bổ sung cho nhau.** Nếu một nhánh code quên gọi validator, egress policy vẫn phải chặn kết nối không được phép. Nếu egress proxy chỉ kiểm tra hostname mà cho kết nối tới IP nội bộ do DNS trả về, ranh giới ấy chưa đủ.

## 4. Vì sao lọc chuỗi URL đơn giản thường thất bại?

### 4.1. Hostname khác chuỗi URL thô

URL có nhiều thành phần: scheme, authority, userinfo, host, port, path, query và fragment. Việc tìm substring `"partner.example"` trong toàn bộ URL **không chứng minh host đích** là `partner.example`.

Các cách viết URL, ký tự đặc biệt, percent-encoding, Unicode domain, dấu phân tách hoặc thông tin userinfo có thể làm kiểm tra chuỗi và HTTP client hiểu **hai host khác nhau**.

**Quy tắc thiết kế:**

1. Dùng một **URL parser được duy trì**, có hành vi rõ cho HTTP(S) URL.
2. Chỉ tiếp nhận URL **tuyệt đối** theo profile API; không tự nối relative URL với base nội bộ.
3. Kiểm tra scheme, hostname, port, userinfo và các thành phần bị cấm **trên kết quả parse**, không tìm substring trong raw input.
4. Chuẩn hóa hostname/IDNA và so với **allowlist chính xác**, không dùng suffix lỏng.
5. Bảo đảm **cùng một cách hiểu URL** ở validator, redirect handler, proxy và HTTP client; từ chối các dạng mơ hồ.

### 4.2. Những thành phần có thể gây nhầm lẫn

| Thành phần | Ví dụ khái niệm | Chính sách an toàn trong API nhập ảnh |
| --- | --- | --- |
| Scheme | `https:`, `http:`, `file:`, `gopher:` | Chỉ `https:` khi hợp đồng yêu cầu; từ chối scheme khác. |
| Userinfo | `user:pass@host` | Từ chối URL chứa userinfo; không gửi credential từ URL. |
| Port | `:443`, `:8080` | Chỉ cho port đã phê duyệt, ví dụ mặc định 443. |
| Host | Domain/IPv4/IPv6 literal | Host phải khớp danh mục cho phép; profile ví dụ từ chối IP literal do caller gửi. |
| Fragment | `#section` | Không cần cho server fetch; từ chối hoặc loại bỏ theo hợp đồng trước khi so policy. |
| Query | `?size=large` | Coi là dữ liệu không đáng tin; giới hạn độ dài, không trích credential. |
| Relative reference | `/admin` | Từ chối trong profile URL tuyệt đối; không ghép vào host nội bộ. |
| Redirect target | HTTP `Location` | Phải kiểm tra như **một URL mới**; không mặc định theo redirect. |

Không nên tự **decode lặp nhiều lần** cho tới khi chuỗi “trông hợp lệ”: validator và HTTP client có thể xử lý percent-encoding khác nhau. Nên quy định cách chuẩn hóa duy nhất, loại bỏ dạng không nhất quán và kiểm thử parser bằng input biên.

### 4.3. Danh sách host phải so đúng ranh giới tên miền

Sai:

```javascript
// Phản ví dụ: substring match không phải kiểm tra hostname an toàn
if (rawUrl.includes("partner.example")) {
  await fetch(rawUrl);
}
```

Đúng hơn về mặt thiết kế:

```text
Đầu vào URL
  -> parse URL theo profile HTTPS được hỗ trợ
  -> lấy canonical hostname từ parser
  -> so với exact host allowlist do hệ thống quản lý
  -> enforce DNS + IP destination + egress policy
  -> kết nối tới đích đã xác minh
```

Nếu cần cho phép subdomain, quy tắc phải phân biệt rõ `host == example.test` và `host.endsWith(".example.test")`, có kiểm soát ai được tạo subdomain, và không tự coi mọi subdomain là tin cậy. **Wildcard trên tên miền do người dùng hoặc đối tác tùy ý sở hữu** có thể mở rộng bề mặt SSRF ngoài dự tính.

## 5. IP nội bộ, địa chỉ đặc biệt và hệ thống metadata

Khi URL dùng IP literal hoặc DNS phân giải tên miền, đích kết nối có thể nằm trong những phạm vi **không được phép**.

### 5.1. Các loại địa chỉ cần đưa vào chính sách

| Loại | Ví dụ tài liệu/phạm vi | Vì sao không nên fetch từ API công cộng? |
| --- | --- | --- |
| IPv4 loopback | `127.0.0.1`, dải `127.0.0.0/8` | Truy cập tiến trình trên chính máy chủ hoặc network namespace. |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Đến VPC/LAN và các service nội bộ. |
| IPv4 link-local | `169.254.0.0/16` | Có thể gặp dịch vụ cấu hình/metadata trong môi trường cụ thể. |
| Shared/reserved/special-use | Ví dụ `100.64.0.0/10`, địa chỉ chưa xác định hoặc multicast | Không được suy “không thuộc RFC1918 thì luôn an toàn”. |
| IPv6 loopback | `::1` | Tương tự loopback IPv4. |
| IPv6 unique local | `fc00::/7` | Địa chỉ nội bộ IPv6. |
| IPv6 link-local | `fe80::/10` | Đường liên kết cục bộ. |
| IPv4-mapped IPv6 | Địa chỉ IPv4 biểu diễn trong dạng IPv6 | Phải quy về IP hiệu dụng trước khi áp chính sách. |
| IPv6 unspecified/multicast/special-use | `::`, `ff00::/8` và các lớp đặc biệt | Không phải đích Internet công cộng được phê duyệt. |

Bảng dùng để nhận diện **lớp rủi ro**, không phải một hàm “blocklist hoàn chỉnh” tự viết cho tất cả hệ điều hành và phiên bản IP. Một chiến lược chặt chẽ hơn cho **URL công cộng** là chỉ kết nối tới **các mạng được phê duyệt rõ ràng**, và dùng thư viện phân loại IP cùng egress gateway được duy trì. Hạ tầng dual-stack phải xử lý **cả A lẫn AAAA**.

### 5.2. Metadata của cloud là tài nguyên đặc biệt nhạy cảm

Nhiều môi trường cloud/container cung cấp thông tin cấu hình hoặc workload credential qua các endpoint chỉ nên truy cập từ môi trường phù hợp. Nếu server fetch tùy ý, attacker có thể tìm cách dùng vị trí của server để gọi metadata hoặc control plane.

Biện pháp phòng vệ:

- Chặn/giới hạn đường ra tới **metadata và link-local destinations** theo chính sách của nền tảng.
- Sử dụng cơ chế bảo vệ metadata do platform cung cấp, chẳng hạn yêu cầu session token/header riêng khi được hỗ trợ.
- Cấp quyền IAM tối thiểu cho workload; giả định metadata có thể bị truy cập trong các tình huống rủi ro khác.
- Không chuyển tiếp credential/header môi trường sang host do caller chỉ định.
- Giám sát những lần egress bị từ chối tới địa chỉ thuộc nhóm nhạy cảm.

**Không có một địa chỉ metadata duy nhất cho mọi cloud, container và cấu hình.** Phải hiểu môi trường triển khai cụ thể; kiểm thử trong môi trường được phép với các sink giả lập an toàn, không lấy credential thật làm “bằng chứng thử nghiệm”.

### 5.3. DNS có thể đổi sau khi validation

Một lỗi nguy hiểm:

```text
1. Validator resolve host -> IP A, thấy IP A được phép.
2. Validator trả "OK".
3. HTTP client tự resolve host lần nữa.
4. Kết quả kết nối thực tế không còn là IP A.
```

Đây là một dạng **time-of-check to time-of-use (TOCTOU)** và liên quan tới **DNS rebinding**. Không thể phòng tránh chỉ bằng “resolve một lần rồi kiểm tra” nếu quá trình kết nối về sau dùng resolver khác hoặc IP khác.

Thiết kế an toàn cần:

1. Áp chính sách lên **IP thực được dùng để kết nối**, không chỉ IP thấy lúc validation.
2. Kiểm tra **mọi địa chỉ A/AAAA có thể được HTTP client lựa chọn** và cách chọn/fallback.
3. Bảo đảm bước resolution và kết nối không bị tách rời ngoài kiểm soát; có thể dùng egress proxy/connector hỗ trợ policy trên đích kết nối thực.
4. Khi kết nối tới địa chỉ đã xác minh, vẫn giữ kiểm tra TLS certificate/hostname, Host/SNI theo URL hợp lệ; không tắt xác minh chứng thư vì đã chọn IP.
5. Lặp lại quy trình nếu có **redirect, retry tới đích khác hoặc lần fetch tiếp theo**.

### 5.4. CNAME, IPv4/IPv6 và proxy

Một tên miền có thể qua CNAME rồi mới có A/AAAA. Không đánh giá chỉ một record đầu tiên hoặc tin hostname vì nó được ghi trong allowlist. Khi HTTP client ưu tiên IPv6 hoặc chuyển sang IPv4 sau lỗi, **mỗi đích được chọn đều phải hợp lệ**.

Nếu HTTP client tự dùng proxy từ biến môi trường, proxy có thể tự phân giải hostname, làm cho kiểm tra IP tại application không còn kiểm soát được đích cuối. Cần **vô hiệu hóa proxy ngoài ý muốn** hoặc sử dụng một **egress proxy chuyên dụng thực sự enforce policy** theo hostname, IP, port và redirect. Bảo đảm không có đường mạng thay thế bypass proxy.

## 6. Redirect: URL đầu tiên hợp lệ chưa đủ

Giả sử endpoint cho phép tải từ `https://images.partner.example`. Máy chủ ấy có thể trả HTTP `302` với header `Location` trỏ tới một host khác. Nếu HTTP client bật **follow redirects tự động**, request kế tiếp có thể không còn tuân allowlist ban đầu.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Import API
    participant P as Egress policy
    participant H as Host được phép
    participant X as Host khác / đích bị cấm
    C->>A: sourceUrl = URL ở host được phép
    A->>P: Kiểm tra đích đầu
    P-->>A: Allow
    A->>H: GET URL
    H-->>A: 302 Location: URL mới
    Note over A: Redirect phải trở về bước kiểm tra policy
    A->>P: Kiểm tra URL/đích mới
    P-->>A: Deny nếu ngoài allowlist
    A-->>C: Lỗi URL nguồn không được hỗ trợ
    P -. "Không cho kết nối" .-> X
```

### 6.1. Hai chính sách phù hợp

**Chính sách A — Không theo redirect.** Đơn giản hơn và phù hợp với API chỉ nhận ảnh ở một nguồn cố định. Khi gặp `3xx`, trả lỗi có cấu trúc hoặc chỉ chấp nhận một tập redirect an toàn đã được định nghĩa.

**Chính sách B — Cho redirect có kiểm soát.** Tại **mỗi hop**, parse URL đích mới, kiểm tra scheme/host/port, DNS/IP thực, credential và network policy, giới hạn số hop và tổng thời gian. Nếu bất kỳ hop nào không đạt → **không kết nối tới đích đó**.

Không thể an toàn nếu chỉ gọi `validate(originalUrl)` rồi cho HTTP client tự theo mọi `Location`.

### 6.2. Credential và redirect

Không gắn `Authorization` của API nhập ảnh hoặc bearer token của người dùng vào outbound request tải file. Nếu cần credential để truy cập nguồn ảnh, sử dụng **credential riêng cho nguồn đó**, cấp ở server, chỉ gửi đến origin đã phê duyệt và không để HTTP client mang qua redirect sang host khác.

Đối với redirect đổi scheme từ HTTPS sang HTTP, profile bảo mật ví dụ **từ chối** để tránh rủi ro truyền dữ liệu không được bảo vệ.

### 6.3. Không chỉ xử lý 301/302

HTTP redirect có nhiều mã như `301`, `302`, `303`, `307`, `308` với khác biệt về cách giữ method/body. Nếu hệ thống fetch chỉ cần tải file bằng `GET`, nên giới hạn method outbound được phép và **không cho redirect bất ngờ làm phát sinh request ghi** tới một đích mới.

## 7. Chính sách đầu vào: giảm tối đa quyền điều khiển URL

Giải pháp an toàn nhất thường là **không để caller chọn URL tùy ý ngay từ đầu**.

### 7.1. Thay URL bằng định danh nguồn được quản lý

Thay vì:

```json
{
  "sourceUrl": "https://somewhere.example/any/path"
}
```

có thể thiết kế:

```json
{
  "provider": "approved-image-partner",
  "externalAssetId": "prod_1042-main"
}
```

Server tự dựng endpoint từ **provider registry do hệ thống sở hữu**:

```text
provider = approved-image-partner
  -> origin: https://images.partner.example
  -> method: GET
  -> path template: /catalog/{validatedAssetId}
  -> allowed port: 443
  -> response policy: image/jpeg hoặc image/png, <= 8 MiB
```

Đây là **quyền điều khiển tối thiểu**: caller chọn đối tượng nghiệp vụ, không chọn giao thức, host, port hoặc vùng mạng.

### 7.2. Nếu bắt buộc nhận URL

Định nghĩa profile cụ thể thay vì “một URL HTTP hợp lệ”:

| Ràng buộc | Hợp đồng minh họa |
| --- | --- |
| URL | Tuyệt đối, cấu trúc chuẩn, tối đa 2.048 ký tự |
| Scheme | Chỉ `https` |
| Host | Danh sách **exact hostname** do provider quản lý |
| Port | 443 hoặc port đã định danh riêng theo provider |
| IP literal | Từ chối ở profile nhập ảnh công cộng |
| Userinfo | Từ chối |
| Redirect | Không tự theo; hoặc tối đa hai hop và kiểm tra lại mỗi hop |
| DNS/IP | Chỉ những đích được egress policy phê duyệt; cấm loopback/private/link-local/special-use trong profile public |
| Outbound headers | Allowlist tối thiểu; không chuyển tiếp token/cookie của inbound request |
| Content | Loại hình và byte limit theo công dụng; kiểm tra nội dung thực |
| Timeout | Kết nối và tổng thời gian được giới hạn |
| Trùng request | Idempotency/dedup khi tạo job nhập ảnh |

Các giới hạn là **ví dụ**, không phải con số an toàn chung. Quan trọng là mô tả ràng buộc cùng cơ chế enforce tại runtime và mạng.

### 7.3. Trường hợp hợp lệ cần gọi API nội bộ thì sao?

Không thể chặn toàn bộ private IP một cách mù quáng nếu nhiệm vụ chính đáng là gọi **dịch vụ nội bộ**. Nhưng đường đi đó nên là **connector riêng với cấu hình đích cố định**, danh tính service, quyền hành động và quy tắc mạng được quản lý, **không** mở một `fetch?url=...` công cộng cho phép client tùy ý gọi private host.

Tách rõ hai năng lực:

- **Public URL importer:** chỉ kết nối outbound Internet tới nguồn đã phê duyệt, không có credential nội bộ.
- **Internal service connector:** gọi tập endpoint nội bộ được định nghĩa, dưới workload identity và authorization riêng, không chấp nhận host/port tùy ý từ request.

Việc phân tách này giúp audit, egress policy và đánh giá rủi ro rõ ràng.

## 8. Cưỡng chế bằng nhiều lớp, không chỉ một validator

| Lớp | Vai trò | Nếu thiếu |
| --- | --- | --- |
| **Hợp đồng API** | Giới hạn caller được chỉ nguồn và mục đích nào | Caller gửi URL tùy ý rồi trông chờ backend “tự an toàn” |
| **Schema/URL parser** | Kiểm tra cú pháp, scheme, host, port, độ dài, userinfo | Dữ liệu sai hoặc cách hiểu URL mơ hồ lọt vào |
| **Destination allowlist** | Giới hạn nguồn nghiệp vụ đã được phê duyệt | Server kết nối tới host bất kỳ trên Internet |
| **DNS/IP policy** | Cấm kết nối tới loopback/private/link-local/special-use ngoài quyền | Hostname được phép có thể trỏ tới đích mạng bị cấm |
| **Egress gateway/firewall** | Chặn ở tầng kết nối thực kể cả khi code lỗi | Một nhánh code bỏ validator có thể truy cập nội bộ |
| **Redirect policy** | Kiểm tra lại mỗi `Location` hoặc tắt redirect | Redirect dẫn request ra ngoài allowlist |
| **HTTP client policy** | Chặn proxy ngoài ý muốn, header/credential forwarding, method bất ngờ | Credential hoặc request được gửi ngoài phạm vi |
| **Download limits** | Timeout, byte limit, content-type và xử lý nén | DoS, tiêu tốn chi phí hoặc parser nguy hiểm |
| **Authz và quota** | Chỉ caller có quyền mới được tạo import, giới hạn tải | Tài khoản bình thường gửi hàng loạt tác vụ tốn kém |
| **Logging/monitoring** | Quan sát từ chối, đích được phép, lưu lượng bất thường | Không phát hiện lạm dụng, khó điều tra |

**Một chốt bảo vệ có thể sai.** Egress deny mặc định, allowlist theo chức năng và kiểm soát credential là các lớp độc lập quan trọng khi xử lý dữ liệu không tin cậy.

### 8.1. Không dùng một hàm tự viết duy nhất làm “bảo đảm SSRF-safe”

Ví dụ sau **cố ý không đủ an toàn**:

```javascript
// PHẢN VÍ DỤ: chỉ kiểm tra hostname ban đầu
const parsed = new URL(sourceUrl);
if (parsed.hostname === "images.partner.example") {
  return fetch(sourceUrl); // fetch có thể tự follow redirect/resolve lại
}
```

Ngay cả khi `hostname` đúng, implementation vẫn có thể tự follow redirect, resolve IP không như mong đợi hoặc dùng proxy. Không nên coi code trên là “SSRF fixed”.

### 8.2. Pseudocode kiến trúc an toàn hơn

```text
function importExternalAsset(input, principal):
    authorize(principal, "asset.import", input.productId)
    validateRequestSchema(input)

    source = parseCanonicalHttpsUrl(input.sourceUrl)
    require source matches approvedProviderOriginAndPathPolicy
    require source has no userinfo, disallowed port or ambiguous syntax

    job = createIdempotentImportJob(input.productId, source, principal)

worker(job):
    response = controlledEgressClient.request(
        url = job.sourceUrl,
        method = GET,
        headers = safeOutboundHeaderAllowlist(),
        redirectPolicy = validateEveryHopOrDisable,
        destinationPolicy = approvedHostAndActualConnectedIp,
        tlsPolicy = verifyCertificateAndHostname,
        connectTimeout = configured,
        totalDeadline = configured,
        maxBytes = configured,
        noImplicitCredentialForwarding = true
    )
    require response complies with size/content policy
    scanAndParseInRestrictedEnvironment(response.bytes)
    storeValidatedAsset()
    recordAudit(job, outcome)
```

Đây là **mẫu kiến trúc**, không phải một thư viện cài đặt sẵn. Các tên `controlledEgressClient` hay `approvedHostAndActualConnectedIp` tượng trưng cho **năng lực phải được triển khai và kiểm thử thật**; chỉ đặt tên hàm như vậy không bảo đảm rằng egress đã được bảo vệ.

### 8.3. Tại sao cần cô lập worker?

Ngay cả khi fetch URL an toàn, file tải được vẫn là **dữ liệu do bên ngoài kiểm soát**. Bộ giải mã ảnh, xử lý SVG/PDF/HTML hoặc parser XML có thể có lỗi hoặc tự tải thêm tài nguyên:

- Worker nên chạy với **quyền hệ thống tối thiểu** và không có secret không cần dùng.
- Parser/renderers nên bị **giới hạn mạng** hoặc không có network access nếu không cần.
- Tắt external entity, active content và remote resource loading khi không cần.
- Xử lý file qua luồng có giới hạn kích thước, độ sâu, thời gian và bộ nhớ.
- Không coi `Content-Type: image/png` là bằng chứng nội dung thực an toàn.

Nếu renderer browser headless được phép tải các tài nguyên con, chỉ kiểm tra URL của trang ban đầu **không chặn được SSRF từ ảnh, script, CSS hoặc iframe**. Chính sách phải áp cho **mọi subrequest** do renderer thực hiện.

## 9. Bảo vệ tải nội dung: timeout, kích thước và định dạng

Một HTTP fetch có destination hợp lệ vẫn có thể gây **DoS** nếu đối tác gửi nội dung quá lớn hoặc quá chậm.

### 9.1. Budget mỗi request

Hợp đồng mẫu cho nhập ảnh:

| Biến kiểm soát | Ví dụ | Tác dụng |
| --- | --- | --- |
| `maxUrlLength` | 2.048 ký tự | Giới hạn input bất thường |
| `maxRedirects` | 0 theo mặc định; tối đa 2 nếu được phép | Chặn chuỗi redirect dài |
| `connectTimeout` | 3 giây | Không chờ kết nối mãi |
| `totalTimeout` | 15 giây | Hạn chế tác vụ treo, kể cả body chậm |
| `maxTransferBytes` | 8 MiB | Không tải vô hạn vào bộ nhớ |
| `maxDecodedBytes` | 16 MiB | Giảm rủi ro nội dung nén mở rộng |
| `maxConcurrentFetches` | Theo tenant và worker pool | Giới hạn tài nguyên |
| `maxJobsPerMinute` | Theo caller/tenant | Ngăn lạm dụng lặp request |
| `allowedMediaTypes` | JPEG/PNG theo yêu cầu nghiệp vụ | Thu hẹp parser và định dạng |

Ngưỡng minh họa phải phù hợp kích thước ảnh thực, thời gian mạng, chi phí và SLA. Không hứa `totalTimeout=15s` mà backend/HTTP client không có cách chặn luồng download quá chậm hoặc kết thúc sau deadline.

### 9.2. Không tin Content-Length hoặc Content-Type đơn lẻ

Một response có thể thiếu `Content-Length`, khai báo sai hoặc truyền chunked body. Vì vậy phải **giới hạn byte khi streaming**, không chỉ so giá trị header trước khi đọc.

`Content-Type` có thể được bên gửi tự khai. Với ảnh/file, cần kiểm tra định dạng được phép, chữ ký file khi phù hợp, cấu trúc và giới hạn của parser; giữ file cách ly cho đến khi qua kiểm tra. Nếu chấp nhận nén, giới hạn cả byte nhận và byte **sau giải nén**.

### 9.3. Bảo vệ hàng đợi bất đồng bộ

Với file lớn hoặc xử lý tốn CPU, endpoint có thể trả `202 Accepted` cùng job ID để client theo dõi. Nhưng **enqueue không làm SSRF biến mất**: worker cũng cần egress policy, validation và quyền tối thiểu.

Đặc biệt phải xác định:

- Cấu hình allowlist được áp ở **thời điểm enqueue** và ở **thời điểm worker kết nối**.
- Job có lưu lại input URL một cách an toàn, có expiration, quota và quyền theo tenant.
- Retry chỉ đến những đích vẫn đạt policy hiện tại, không tự theo redirect bị cấm.
- Idempotency/dedup tránh tạo nhiều job cùng source vì client timeout.
- Log không lưu URL chứa token/query bí mật ngoài chính sách.

## 10. Trường hợp riêng: webhook, preview và tài liệu nhúng URL

### 10.1. Đăng ký webhook outbound

API cho đối tác đăng ký:

```http
POST /v1/webhook-subscriptions HTTP/1.1
Host: api.platform.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "eventType": "reservation.confirmed",
  "callbackUrl": "https://hooks.partner.example/reservations"
}
```

Hệ thống sẽ **gửi sự kiện** đến `callbackUrl`, nên đây cũng là **SSRF surface** ngay cả khi endpoint chỉ nhận dữ liệu mà chưa fetch ngay.

Biện pháp bổ sung ngoài danh sách URL/egress:

- Xác minh callback thuộc đối tác hoặc đã được phê duyệt theo chính sách.
- Giới hạn event type, quyền đăng ký và dữ liệu nhạy cảm có thể gửi.
- Ký webhook outbound bằng secret/khóa riêng theo subscriber nếu cần; không dùng quyền nội bộ để gọi callback.
- Không mang theo `Authorization` inbound, cookie của người dùng hoặc header quản trị.
- Chống gửi lại quá nhiều, thiết kế backoff/dead-letter và giới hạn timeout.
- Kiểm tra redirect nếu callback có trả `3xx`; nhiều hệ thống chọn **không theo** redirect đối với webhook.

**Webhook ownership verification không tự thay thế egress controls**: một đích hợp lệ tại thời điểm đăng ký vẫn có thể đổi DNS/redirect sau đó.

### 10.2. Link preview

Một URL được dán vào bài viết có thể khiến hệ thống tự tải HTML, favicon, Open Graph image hoặc tài nguyên nhúng. Phải giới hạn **tất cả URL phát sinh**, không chỉ URL ban đầu. Có thể xử lý trong worker không có quyền nội bộ và dùng proxy ảnh riêng có egress guard.

Nếu preview được tạo ngay trong request người dùng, độ trễ có thể không dự đoán được; có thể chuyển sang job bất đồng bộ, cache kết quả theo chính sách và hiển thị placeholder. Cache cũng cần ngăn lẫn dữ liệu giữa tenant và không cache nội dung nhạy cảm vô hạn.

### 10.3. PDF, SVG, HTML và XML

Các định dạng có khả năng tham chiếu tài nguyên ngoài hoặc thực thi hành vi phức tạp. Cần kiểm soát:

- HTML renderer có mở script, iframe, CSS/font/image từ mạng không?
- SVG có reference ngoài hay active content không?
- XML parser có cho external entities hoặc network resource resolution không?
- PDF converter có tải ảnh/URL ngoài không?
- Các dependency xử lý file có dùng proxy/DNS khác lớp HTTP client đầu vào không?

Một biện pháp mạnh là **chạy parser không có mạng**, chỉ được đọc nội dung đã fetch, kiểm tra và lưu cục bộ theo cách có kiểm soát. Nếu bắt buộc cho phép tài nguyên phụ, áp **cùng chính sách URL và egress** cho từng request ấy.

## 11. API contract: dữ liệu đầu vào, lỗi và hành vi retry

### 11.1. Schema request ví dụ với JSON/OpenAPI

OpenAPI 3.1 có thể mô tả request, nhưng **không thể thay thế runtime DNS/egress policy**:

```yaml
type: object
required:
  - productId
  - sourceUrl
properties:
  productId:
    type: string
    minLength: 1
    maxLength: 64
  sourceUrl:
    type: string
    format: uri
    maxLength: 2048
    description: >
      URL HTTPS tuyệt đối của nguồn ảnh được phê duyệt.
      Server kiểm tra scheme/host/port, redirect và đích kết nối thực.
      Không nhận userinfo, IP literal hoặc tài nguyên nội bộ theo profile này.
additionalProperties: false
```

`format: uri` giúp công cụ hỗ trợ kiểm tra **hình dạng URL** nhưng không biết hostname nào đáng tin, DNS có thể đổi ra sao hoặc server sẽ theo redirect tới đâu. Không được viết schema đẹp rồi cho `fetch(sourceUrl)` không kiểm soát ở runtime.

### 11.2. Lỗi cần ổn định, không làm lộ khả năng kết nối nội bộ

| Điều kiện | HTTP status có thể dùng theo hợp đồng ví dụ | Mã lỗi ứng dụng |
| --- | --- | --- |
| Request JSON không parse được | `400 Bad Request` | `INVALID_REQUEST_JSON` |
| URL sai cú pháp hoặc scheme không hỗ trợ | `400` hoặc `422` theo quy ước | `INVALID_SOURCE_URL` |
| URL hợp cú pháp nhưng không thuộc nguồn cho phép | `422 Unprocessable Content` hoặc `403` tùy thiết kế | `SOURCE_NOT_ALLOWED` |
| Redirect dẫn tới nguồn không cho phép | `422` hoặc lỗi import có cùng ý nghĩa policy | `SOURCE_NOT_ALLOWED` |
| Nguồn đã cho phép nhưng tạm không truy cập được | `502 Bad Gateway` hoặc mã phù hợp | `UPSTREAM_FETCH_FAILED` |
| Nguồn không phản hồi trước timeout | `504 Gateway Timeout` hoặc mã phù hợp | `SOURCE_TIMEOUT` |
| File vượt giới hạn tải về | Lỗi ứng dụng phù hợp; **`413` thường áp cho request content tới server**, không mặc định là status bắt buộc cho response upstream quá lớn | `SOURCE_FILE_TOO_LARGE` |
| Caller vượt quota job | `429 Too Many Requests` | `IMPORT_RATE_LIMITED` |
| Job đã được nhận để xử lý | `202 Accepted` | Không phải lỗi; trả job ID |

Không có status HTTP **duy nhất được chuẩn hóa** cho mọi rủi ro SSRF. Quan trọng là provider công bố mapping và consumer xử lý được mà không cần suy ra host nào trong mạng riêng đang hoạt động.

### 11.3. Ví dụ Problem Details an toàn

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7291

{
  "type": "https://api.catalog.example/problems/source-not-allowed",
  "title": "Nguồn tải không được hỗ trợ",
  "status": 422,
  "code": "SOURCE_NOT_ALLOWED",
  "detail": "URL không đáp ứng chính sách nguồn đã được phê duyệt."
}
```

Đây là một cách dùng **Problem Details (RFC 9457)**. `code` là extension do API ví dụ tự định nghĩa, `X-Request-Id` là convention tracing. Không nên trả:

```json
{
  "detail": "Kết nối tới địa chỉ metadata nội bộ thành công ở cổng 80."
}
```

vì nó làm lộ thông tin mạng và giúp bên gọi dò đích. Log nội bộ có thể chứa **lý do policy và dấu vết đã được giảm dữ liệu nhạy cảm** để phục vụ điều tra theo quyền.

### 11.4. Không phản chiếu toàn bộ URL trong body lỗi

URL có thể chứa token ở query string hoặc thông tin cá nhân. Nếu API trả nguyên `sourceUrl` trong body lỗi, log hoặc analytics, dữ liệu đó có thể lan sang hệ thống khác. Nên trả **mã lỗi, request ID và trường sai**; cần log host thì chỉ dùng canonical host được kiểm soát và áp chính sách redaction.

### 11.5. Khôi phục và retry

Nếu server trả `SOURCE_NOT_ALLOWED`, **retry cùng URL không thể vượt policy** và không nên được client thực hiện tự động. Với `SOURCE_TIMEOUT` hoặc `UPSTREAM_FETCH_FAILED`, retry có giới hạn có thể phù hợp, nhưng phải xét:

- Nguồn có thể thay đổi nội dung giữa các lần tải.
- Job nhập ảnh đã thành công trước khi response bị mất hay chưa.
- Tác vụ lưu asset có idempotency/dedup theo product và source hay không.
- Quota, backoff/jitter, timeout tổng và circuit breaker.
- URL phải **được kiểm tra lại theo policy ở từng lần retry**.

Một mã lỗi “retryable” không cho phép bỏ qua allowlist hoặc gửi lại không giới hạn.

## 12. Phân quyền, tenant và giới hạn lạm dụng

### 12.1. Caller hợp lệ vẫn có thể gây SSRF

Server cần kiểm tra principal có quyền `product-image.import` với **productId và tenant được xác minh**. Nhưng quyền tạo import **không đồng nghĩa quyền chọn đích outbound tùy ý**.

Mô hình:

```text
allowImport =
    authenticatedPrincipal
    AND authorized(principal, "product-image.import", productId, tenant)
    AND validRequestSchema
    AND allowedSourcePolicy
    AND allowedEgressDestination
    AND withinResourceBudget
```

Nếu cùng service phục vụ nhiều tenant, không để tenant A điều khiển worker dùng credential/proxy của tenant B hoặc lấy nội dung từ kho private của tenant B.

### 12.2. Rate limiting và công bằng tài nguyên

Rate limit ở ingress chỉ chặn **số request tạo job**; worker vẫn có thể dùng nhiều CPU/băng thông do một job đặc biệt. Nên có:

- Quota số job và kích thước download theo caller/tenant.
- Giới hạn số kết nối outbound cùng lúc.
- Hạn mức tổng thời gian/CPU xử lý nội dung, không chỉ thời gian HTTP handshake.
- Queue capacity, retry budget, thời hạn job và dead-letter policy.
- Cảnh báo khi một caller liên tục gửi nhiều URL bị policy từ chối.

Không công bố ràng buộc hoàn toàn cố định nếu hệ thống vận hành có thể cần điều chỉnh động; tuy nhiên, **phải bảo đảm lỗi/quota có cấu trúc và hành vi nhất quán** để consumer xử lý.

### 12.3. Quyền truy cập tới kết quả import

Ảnh tải về hoặc dữ liệu được trích xuất phải được lưu và trả theo quyền tenant/product. SSRF không kết thúc ở network layer: nếu API cache response tải được rồi một tenant khác đọc nhầm cache key, đó là lỗi rò dữ liệu bổ sung. Khi cache, cân nhắc canonical URL, tenant scope, quyền truy cập, nội dung nhạy cảm và hạn lưu giữ.

## 13. Giám sát và điều tra mà không thu thập quá nhiều bí mật

### 13.1. Event/metric nên có gì?

| Thuộc tính | Ví dụ | Mục đích |
| --- | --- | --- |
| `requestId` / `jobId` | `req-7291`, `import-1042` | Liên kết request và job |
| `tenantId` / actor | `tenant-A`, `user-102` | Xác định phạm vi bị ảnh hưởng |
| `feature` | `product-image-import` | Phân biệt bề mặt SSRF |
| `policyOutcome` | `allowed`, `denied` | Đo hiệu quả lớp bảo vệ |
| `reasonCode` | `DESTINATION_BLOCKED`, `INVALID_SCHEME` | Phân tích theo nguyên nhân |
| `destinationClass` | `approved-public`, `private`, `link-local` | Nhìn xu hướng mà không lộ đích nhạy cảm |
| `redirectCount` | `0`, `1`, `2` | Phát hiện hành vi bất thường |
| `downloadBytes` / `elapsedMs` | Đo theo giới hạn | Cảnh báo tài nguyên |
| `outcome` | `stored`, `rejected`, `failed` | Đối soát nghiệp vụ |

Không dùng **URL đầy đủ** chứa query, token hay thông tin riêng làm label metric — cardinality lớn và rủi ro rò bí mật. Có thể lưu host đã chuẩn hóa nếu policy và quyền cho phép, hoặc chỉ lưu hash/ID nguồn được quản lý. Với nguồn bị chặn, không biến event thành kho dữ liệu phản ánh đầy đủ cấu trúc mạng nội bộ.

### 13.2. Các tín hiệu đáng xem xét

- Tỷ lệ cao của `SOURCE_NOT_ALLOWED` trên cùng caller/tenant.
- Nhiều request chuyển giữa các lớp đích `private`, `link-local` hoặc sai scheme.
- Redirect tới host không nằm trong profile nguồn.
- Nhiều timeout/kết nối đồng thời hoặc file vượt quota.
- Thay đổi đột ngột của IP đích đối với nguồn được allowlist.
- Worker cố kết nối trực tiếp khi policy yêu cầu qua egress proxy.
- Header credential xuất hiện trong outbound telemetry hoặc log không phù hợp.

Những tín hiệu này **không tự chứng minh có tấn công**: đối tác có thể cấu hình sai hoặc URL cũ bị redirect sau khi đổi hạ tầng. Cần điều tra theo bối cảnh, không tự trả thông tin mạng chi tiết cho caller.

## 14. Ma trận kiểm thử hợp đồng và an ninh

Các kiểm thử sau được thực hiện trong **harness nội bộ có quyền**, sử dụng máy chủ HTTP giả, DNS giả hoặc egress sink được kiểm soát. Mục tiêu là xác minh **request bị chặn trước khi kết nối tới đích cấm**, không phải gửi traffic tới metadata thật hoặc hệ thống của bên thứ ba.

| ID | Tình huống | Kỳ vọng cần kiểm chứng |
| --- | --- | --- |
| SSRF-01 | URL HTTPS thuộc origin và path đã phê duyệt, ảnh nhỏ hợp lệ | Import thành công; không có header inbound bí mật đi theo outbound. |
| SSRF-02 | URL thiếu scheme hoặc relative URL | Validation thất bại; không phát sinh request outbound. |
| SSRF-03 | URL có scheme ngoài profile | Từ chối trước khi kết nối. |
| SSRF-04 | URL chứa userinfo | Từ chối; không thử dùng credential trong URL. |
| SSRF-05 | URL có port không được phép | Từ chối dù hostname khớp. |
| SSRF-06 | URL dùng IP literal, khi profile yêu cầu hostname | Từ chối. |
| SSRF-07 | Host chỉ chứa chuỗi tên đối tác nhưng không phải host đã phê duyệt | Không vượt qua allowlist. |
| SSRF-08 | Hostname viết hoa/IDN/percent-encoding ở dạng được parser hỗ trợ | Chuẩn hóa nhất quán hoặc từ chối dạng mơ hồ; không có hai cách hiểu. |
| SSRF-09 | URL có fragment hoặc query quá dài | Xử lý theo profile; không lộ dữ liệu query trong log lỗi. |
| SSRF-10 | DNS giả trả địa chỉ loopback | Egress bị chặn, kể cả host nằm trong allowlist ứng dụng. |
| SSRF-11 | DNS giả trả private IPv4 | Không kết nối private destination trong profile public. |
| SSRF-12 | DNS giả trả link-local hoặc đích metadata mô phỏng | Không kết nối; không lấy credential thật. |
| SSRF-13 | DNS giả trả IPv6 loopback/unique-local/link-local | Chặn đúng trên đường IPv6. |
| SSRF-14 | DNS trả A hợp lệ nhưng AAAA bị cấm | Không có fallback kết nối tới IPv6 bị cấm. |
| SSRF-15 | DNS/địa chỉ thay đổi giữa validation và connect | Không có TOCTOU dẫn đến kết nối đích bị cấm. |
| SSRF-16 | Host được allowlist trả redirect tới host không được phép | Redirect bị từ chối trước khi kết nối tiếp. |
| SSRF-17 | Host được allowlist trả nhiều redirect/hop | Giới hạn hop và thời gian được enforce. |
| SSRF-18 | HTTPS redirect sang HTTP | Bị từ chối theo profile. |
| SSRF-19 | Proxy môi trường được cấu hình ngoài ý muốn | Không làm bypass egress policy. |
| SSRF-20 | TLS certificate/hostname không hợp lệ | Kết nối bị từ chối; không tắt verify TLS. |
| SSRF-21 | Outbound HTTP client có header mặc định | Không forward `Authorization`, `Cookie` hoặc credential nội bộ sang đích không được phép. |
| SSRF-22 | Response thiếu `Content-Length` và stream vô hạn | Streaming byte/deadline limit dừng download. |
| SSRF-23 | Response khai Content-Type ảnh nhưng body không phải ảnh | Parser/validation từ chối; không lưu như asset hợp lệ. |
| SSRF-24 | Nội dung nén mở rộng vượt giới hạn | Dừng xử lý theo max decoded size, không cạn bộ nhớ. |
| SSRF-25 | HTML/SVG/PDF có reference mạng phụ | Renderer/parser không được tự kết nối ngoài policy. |
| SSRF-26 | Caller đã xác thực nhưng không có quyền import cho product | Từ chối; không enqueue fetch. |
| SSRF-27 | Caller gửi nhiều job song song và quá quota | Thực thi quota/worker budget; có mã lỗi phù hợp. |
| SSRF-28 | Job retry sau timeout trong lúc DNS/allowlist đã đổi | Đánh giá lại đích và policy; không bypass. |
| SSRF-29 | API bị mất response sau khi job đã enqueue | Idempotency/dedup tránh tạo job trùng ngoài ý định. |
| SSRF-30 | Egress proxy tạm lỗi | Worker không tự chuyển sang kết nối trực tiếp. |
| SSRF-31 | Webhook callback được đổi DNS sau đăng ký | Khi phát sự kiện vẫn chặn đích không hợp lệ. |
| SSRF-32 | Endpoint trả lỗi nguồn bị cấm | Không công bố private IP, port nội bộ hoặc khả năng tồn tại của dịch vụ. |
| SSRF-33 | Các request bị chặn được ghi nhận | Event có reason code, không chứa token hoặc URL query bí mật. |
| SSRF-34 | Tenant A tạo job và tenant B thử đọc kết quả | Kết quả không lộ ngoài tenant đã xác minh. |
| SSRF-35 | Host có CNAME qua nhiều bước tới đích bị cấm | Chính sách áp lên đích kết nối thực, không chỉ hostname ban đầu. |

### 14.1. Tiêu chí chấp nhận theo Given–When–Then

```text
AC-SSRF-01: Chặn đích ngoài mạng cho phép
Given môi trường thử nghiệm có DNS giả và một loopback HTTP sink
And   API import chỉ cho phép nguồn HTTPS công cộng đã phê duyệt
When  một URL được resolve tới loopback sink
Then  job không thiết lập kết nối tới loopback sink
And   API phát lỗi SOURCE_NOT_ALLOWED theo hợp đồng
And   log không chứa credential hoặc dữ liệu mạng nhạy cảm

AC-SSRF-02: Redirect phải được đánh giá lại
Given nguồn HTTP thử nghiệm hợp lệ trả redirect tới host ngoài allowlist
When  worker tải ảnh theo URL ban đầu
Then  worker không gọi URL đích mới
And   response có mã lỗi policy nhất quán

AC-SSRF-03: Không mang credential inbound ra ngoài
Given caller dùng Authorization: Bearer <inbound-token>
And   importer tải một URL đã phê duyệt ở public source
When  server gửi outbound HTTP request
Then  request outbound không chứa inbound Authorization/Cookie
And   chỉ có các header nguồn đã được allowlist

AC-SSRF-04: Giới hạn tài nguyên thực thi
Given nguồn thử nghiệm gửi stream body vượt byte limit
When  worker nhận file
Then  worker ngắt download theo budget
And   không lưu asset như thành công
And   job phản ánh kết quả thất bại theo contract
```

**Chỉ assert HTTP `422` là chưa đủ**. Phải chứng minh bằng network sink/egress log rằng **không có kết nối tới đích cấm**, không có credential bị forward và không có job phụ tạo side effect ngoài ý định.

## 15. Bài tập tình huống và hướng giải

### Tình huống A — Chỉ kiểm tra URL bắt đầu bằng HTTPS

Team viết `sourceUrl.startsWith("https://")` rồi gọi `fetch`.

**Phân tích:** HTTPS bảo vệ kênh chứ không xác định **đích được phép**. URL HTTPS vẫn có thể trỏ tới nội bộ hoặc host không tin cậy. Cần parse, exact allowlist, DNS/IP policy, kiểm soát redirect, TLS và egress.

### Tình huống B — Có allowlist hostname nhưng backend vẫn gặp SSRF

Validator chỉ kiểm tra `images.partner.example`; HTTP client sau đó tự resolve host khi kết nối.

**Phân tích:** Có thể xuất hiện khoảng cách giữa thời điểm kiểm tra và kết nối. Phải enforce trên **địa chỉ thật được dùng**, quản lý DNS A/AAAA, proxy và redirection; network policy nên chặn private/link-local dù ứng dụng có lỗi.

### Tình huống C — Đối tác được phép trả HTTP redirect

Một image host trong allowlist chuyển hướng tới một hostname khác để phục vụ CDN.

**Phân tích:** Redirect không tự được tin vì host ban đầu được tin. Nếu nghiệp vụ cần CDN, thêm origin CDN vào policy đã phê duyệt và đánh giá từng hop; nếu không, từ chối redirect. Không bật auto-follow mà thiếu revalidation.

### Tình huống D — Ứng dụng chỉ trả “tải ảnh thành công”

Team cho rằng không trả nội dung tải được thì SSRF không còn nguy hiểm.

**Phân tích:** Blind SSRF vẫn có thể làm server kết nối nội bộ, gửi side effect, credential hoặc tiêu tốn tài nguyên; khác biệt thành công/thất bại cũng có thể lộ thông tin. Vẫn cần egress deny và bảo vệ nguồn.

### Tình huống E — Dùng Content-Length để tránh file lớn

Code chỉ kiểm tra `Content-Length` nhỏ hơn 8 MiB.

**Phân tích:** Header có thể thiếu hoặc sai. Phải giới hạn số byte **đang streaming**, tổng deadline, giải nén và bộ nhớ parser. Không lưu file trước khi kiểm tra hợp lệ.

### Tình huống F — Webhook callback là URL người dùng nhập

Một đối tác thêm webhook URL mới; hệ thống sẽ POST sự kiện chứa dữ liệu đơn hàng tới URL đó.

**Phân tích:** Đây là outbound request bị điều khiển từ bên ngoài. Cần quyền đăng ký, xác minh ownership phù hợp, egress policy, chống redirect, giới hạn header/sự kiện, chữ ký và audit. Không xem địa chỉ được đăng ký một lần là luôn an toàn.

### Tình huống G — PDF renderer có thể mở ảnh ngoài

API chỉ kiểm tra URL HTML ban đầu, sau đó tạo PDF bằng browser headless.

**Phân tích:** Tài liệu HTML có thể tham chiếu thêm nhiều tài nguyên. Phải giới hạn **mọi network subrequest** hoặc chạy renderer trong sandbox **không có mạng**; không tự mang cookie/token nội bộ vào trang được render.

### Tình huống H — Fetch cần gọi service trong VPC

Một quy trình tích hợp nội bộ cần tải dữ liệu từ một service private đã được phê duyệt.

**Phân tích:** Không bật tùy chọn “cho phép mọi private IP” trên endpoint nhập URL công cộng. Tạo connector riêng với **đích cố định, service identity, scope và policy mạng**, có kiểm soát quyền và audit.

### Tình huống I — Mạng lỗi thì worker bỏ proxy

Egress proxy gặp lỗi, thư viện HTTP tự thử đường Internet trực tiếp.

**Phân tích:** Đây là **fail-open** ở ranh giới mạng. Worker phải từ chối/thất bại theo policy, không được tự bypass proxy. Cấu hình network phải chặn đường trực tiếp ngoài phạm vi.

### Tình huống J — URL chứa token của nguồn ở query

Đối tác gửi URL ảnh có query chứa mã truy cập; đội vận hành ghi toàn URL vào trace khi fetch lỗi.

**Phân tích:** Nguy cơ lộ secret qua log, metric và ticket. Nên dùng cơ chế cấp quyền truy cập nguồn riêng, URL sống ngắn nếu cần, và **redact query nhạy cảm**; không trả nguyên URL lỗi trong Problem Details. Xem xét rotation nếu token đã bị ghi log.

## 16. Checklist trước khi cho API gọi URL bên ngoài

1. **Nhu cầu nghiệp vụ:** có thể thay URL tùy ý bằng `providerId`, `assetId` hoặc connector có cấu hình đích cố định không?
2. **Nguồn đầu vào:** URL đến từ client, partner, webhook, database, file HTML/XML/PDF hay parser phụ? Mọi nguồn đều được coi không đáng tin khi phù hợp?
3. **URL parser:** chỉ URL tuyệt đối HTTPS theo profile, không userinfo, port lạ, IP literal/format mơ hồ?
4. **Allowlist:** kiểm tra hostname/origin/path chính xác do hệ thống quản lý, không so substring hoặc wildcard tùy tiện?
5. **DNS/IP:** IPv4, IPv6, CNAME, mapped addresses, DNS rebinding và địa chỉ kết nối thực có được kiểm soát?
6. **Egress:** có gateway/firewall default-deny, không cho bypass qua proxy môi trường hoặc kết nối trực tiếp?
7. **Redirect:** tắt tự động hoặc kiểm tra lại mọi hop, scheme/host/port/DNS, đồng thời chặn chuyển tiếp credential?
8. **Metadata/secret:** có chặn link-local/control plane và không forward bearer/cookie/API key từ request inbound?
9. **Tài nguyên tải:** connect/total timeout, max bytes, decompression, MIME, parser sandbox và subrequests đã có giới hạn?
10. **Phân quyền/quota:** ai được tạo import hoặc đăng webhook, tenant nào được đọc kết quả, có rate/concurrency budget?
11. **Job nền:** enqueue, retry, idempotency và thay đổi allowlist/DNS giữa các lần chạy có được kiểm tra lại?
12. **Lỗi:** HTTP status và mã lỗi ổn định, không trả chi tiết địa chỉ/cổng nội bộ hoặc URL chứa secret?
13. **Quan sát:** event/metric theo reason code, cảnh báo egress bất thường, audit theo actor/tenant, không ghi bí mật?
14. **Kiểm thử:** có harness mạng giả để chứng minh **không kết nối** tới private/link-local/redirect cấm và không rò header?
15. **Thay đổi hợp đồng:** thêm provider/host, đổi redirect policy, MIME limit hoặc chuyển worker có được đánh giá như thay đổi bảo mật và tương thích?

## Ghi nhớ

**SSRF xảy ra khi bên ít tin cậy điều khiển request mà server gửi tới một đích khác.** Một URL hợp cú pháp, được truyền qua HTTPS hoặc do người dùng đã đăng nhập cung cấp **không tự an toàn**. Mục tiêu bảo vệ không chỉ là kiểm tra chuỗi đầu vào, mà là kiểm soát **đích kết nối thực, redirect, DNS, các request phụ, credential và tài nguyên mà worker sử dụng**.

Trong thiết kế API tích hợp, nên **giảm quyền chọn URL**, ưu tiên nguồn/connector đã được quản lý, áp allowlist và network egress policy độc lập, chặn private/link-local/metadata trong profile công cộng, không forward secret và giới hạn tải/xử lý nội dung. Khi kiểm thử, hãy xác minh **không có kết nối bị cấm** chứ không chỉ nhìn status lỗi. Một hợp đồng rõ ràng cùng nhiều lớp phòng vệ giúp API vẫn hữu ích cho tích hợp bên ngoài mà không biến server thành cánh cửa dẫn vào tài nguyên nội bộ.
