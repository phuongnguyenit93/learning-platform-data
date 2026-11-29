# DNS, TCP, TLS và HTTP trong một kết nối web

Khi người dùng mở một địa chỉ như `https://app.example.com/orders?id=42`, trình duyệt phải tìm ra máy chủ đang phục vụ tên miền, thiết lập đường truyền đến máy chủ, xác thực đầu bên kia, tạo kênh truyền được bảo vệ rồi mới gửi yêu cầu HTTP. Ở phía máy chủ, nếu ứng dụng chạy trên Apache Tomcat, yêu cầu đi qua connector và chuỗi xử lý của servlet container trước khi tới servlet hoặc controller của ứng dụng.

DNS, TCP, TLS và HTTP giải quyết bốn vấn đề khác nhau:

| Thành phần | Câu hỏi nó trả lời | Vai trò chính |
|---|---|---|
| DNS | Tên `app.example.com` trỏ tới địa chỉ nào? | Phân giải tên miền thành địa chỉ IP và thông tin liên quan |
| TCP | Hai đầu có thể trao đổi một luồng byte tin cậy không? | Thiết lập kết nối, truyền dữ liệu có thứ tự và xử lý mất gói |
| TLS | Làm sao biết đang kết nối đúng máy chủ và bảo vệ dữ liệu trên đường truyền? | Xác thực, mã hóa và bảo đảm tính toàn vẹn |
| HTTP | Client muốn máy chủ làm gì và máy chủ trả lời ra sao? | Quy định request, response, header, body và mã trạng thái |

Các thành phần này thường được xếp thành nhiều lớp. DNS thường chạy trước kết nối tới máy chủ; TCP tạo đường truyền; TLS bảo vệ đường truyền; HTTP mang nội dung trao đổi bên trong TLS. Đây là mô hình phổ biến của HTTPS qua HTTP/1.1 hoặc HTTP/2. HTTP/3 là trường hợp khác: nó chạy trên QUIC qua UDP, còn QUIC tích hợp TLS 1.3 và chức năng truyền tin cậy.

## 1. Theo dấu một lần truy cập HTTPS

Giả sử người dùng nhập URL sau:

```text
https://app.example.com:443/orders?id=42
```

Trình duyệt đọc được các thành phần:

- `https` là scheme, cho biết HTTP được bảo vệ bằng TLS.
- `app.example.com` là hostname cần phân giải.
- `443` là cổng đích; đây là cổng mặc định của HTTPS nên thường được lược khỏi URL.
- `/orders` là đường dẫn tài nguyên.
- `id=42` là query string gửi thêm dữ liệu định danh đơn hàng.

Một lượt truy cập mới, chưa có kết nối dùng lại, có thể diễn ra theo trình tự sau:

```mermaid
sequenceDiagram
    autonumber
    participant B as Trình duyệt
    participant D as DNS resolver
    participant S as Máy chủ hoặc reverse proxy
    participant T as Tomcat
    participant A as Ứng dụng Java

    B->>D: Hỏi địa chỉ của app.example.com
    D-->>B: Trả về địa chỉ IP (A/AAAA)
    B->>S: TCP SYN tới IP:443
    S-->>B: TCP SYN-ACK
    B->>S: TCP ACK
    Note over B,S: Kết nối TCP đã được thiết lập
    B->>S: TLS ClientHello (SNI, ALPN, key share)
    S-->>B: TLS ServerHello, chứng thư và Finished
    B->>S: TLS Finished
    Note over B,S: Hai bên có khóa phiên và kênh TLS
    B->>S: HTTP GET /orders?id=42
    S->>T: Chuyển tiếp yêu cầu nếu có proxy
    T->>A: Filter và servlet/controller xử lý
    A-->>T: Kết quả ứng dụng
    T-->>S: HTTP response nếu có proxy
    S-->>B: HTTP response qua TLS
```

Sơ đồ mô tả một luồng đơn giản. Trong thực tế, trình duyệt có thể lấy kết quả DNS từ cache, tái sử dụng kết nối TCP/TLS đang mở, kết nối tới CDN hoặc load balancer, hoặc dùng HTTP/3. Nếu TLS kết thúc tại reverse proxy, Tomcat có thể nhận HTTP nội bộ hoặc một kết nối HTTPS thứ hai. Vì vậy, một lần người dùng mở trang không nhất thiết tạo đúng một truy vấn DNS, một kết nối TCP và một phiên TLS mới.

## 2. DNS: tìm địa chỉ của máy chủ

Con người dễ nhớ `app.example.com` hơn một địa chỉ IP. Máy tính cần địa chỉ IP để gửi gói tin đến đích. DNS (Domain Name System) cung cấp cơ chế phân giải tên miền thành các bản ghi như IPv4, IPv6 hoặc bí danh.

### 2.1. Đường đi của một truy vấn DNS

Thông thường, hệ điều hành có stub resolver gửi câu hỏi tới recursive resolver do mạng, nhà cung cấp dịch vụ hoặc người dùng cấu hình. Recursive resolver tìm câu trả lời từ cache; nếu chưa có, nó có thể lần lượt hỏi các máy chủ DNS root, máy chủ TLD (chẳng hạn `.com`) và máy chủ authoritative của `example.com`.

Máy chủ authoritative trả lời bản ghi có thẩm quyền cho vùng DNS đó. Resolver lưu câu trả lời theo TTL rồi trả kết quả cho client. Các truy vấn thực tế có thể được rút ngắn nhờ cache ở trình duyệt, hệ điều hành, router hoặc recursive resolver.

```text
Trình duyệt / hệ điều hành
          |
          v
    Stub resolver
          |
          v
  Recursive resolver ---- cache còn hạn? ---- Có ----> Trả lời
          |
          +----> Root DNS
          |         |
          +----> TLD DNS (.com)
          |         |
          +----> Authoritative DNS (example.com)
                    |
                    v
             Bản ghi A / AAAA / CNAME
                    |
                    v
             Trả địa chỉ cho client
```

Các loại bản ghi thường gặp:

| Bản ghi | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| `A` | Ánh xạ hostname tới địa chỉ IPv4 | `app.example.com -> 203.0.113.10` |
| `AAAA` | Ánh xạ hostname tới địa chỉ IPv6 | `app.example.com -> 2001:db8::10` |
| `CNAME` | Bí danh trỏ tới hostname khác | `www.example.com -> app.example.com` |
| `MX` | Máy chủ nhận email cho một miền | `example.com -> mail.example.com` |
| `NS` | Máy chủ DNS có thẩm quyền cho một vùng | `example.com -> ns1.example.net` |
| `TXT` | Dữ liệu văn bản, thường dùng cho xác minh và chính sách email | SPF, DKIM hoặc giá trị xác minh miền |

Trình duyệt thường quan tâm tới A và AAAA khi cần mở kết nối. Một hostname có thể có nhiều địa chỉ để phục vụ cân bằng tải, dự phòng hoặc định tuyến theo vị trí. DNS không quyết định HTTP sẽ dùng đường dẫn nào và cũng không tự chọn cổng TCP của ứng dụng; cổng thường đến từ scheme và URL.

### 2.2. TTL và cache

TTL (Time To Live) cho biết một câu trả lời DNS có thể được cache trong bao lâu. TTL dài giúp giảm số lần truy vấn và độ trễ phân giải, nhưng thay đổi địa chỉ IP có thể mất thời gian mới lan tới các cache. TTL ngắn giúp thay đổi có hiệu lực nhanh hơn, đổi lại tạo nhiều truy vấn DNS hơn.

DNS cache cũng giải thích vì sao hai lần mở cùng một trang có thể khác nhau: lần đầu phải phân giải tên miền; lần sau trình duyệt hoặc hệ điều hành có thể dùng kết quả còn hạn. Cache hết hạn không đồng nghĩa máy chủ web đã ngừng hoạt động; nó chỉ có nghĩa client cần hỏi lại DNS.

### 2.3. DNS dùng giao thức nào?

DNS truyền thống thường dùng UDP cổng 53 cho truy vấn thông thường. TCP cổng 53 cũng được dùng, ví dụ khi phản hồi bị cắt ngắn hoặc trong một số hoạt động truyền vùng. DNS over TLS (DoT) và DNS over HTTPS (DoH) bảo vệ truy vấn DNS trên đường tới resolver. DoH có thể dùng cổng HTTPS thông thường, nhưng nội dung DNS vẫn là một giao thức riêng bên trong HTTP.

DNS phân giải hostname thành địa chỉ. Nó chưa chứng minh máy chủ đó là máy chủ hợp lệ của website; việc xác thực hostname và chứng thư diễn ra trong TLS.

## 3. TCP: tạo luồng truyền dữ liệu tin cậy

Sau khi có địa chỉ IP, trình duyệt cần kết nối tới địa chỉ và cổng của dịch vụ, ví dụ `203.0.113.10:443`. Với HTTPS chạy trên HTTP/1.1 hoặc HTTP/2, TCP thường là giao thức vận chuyển bên dưới TLS.

### 3.1. Bắt tay ba bước

TCP thiết lập kết nối bằng three-way handshake:

```text
Client                                  Server
  |                                       |
  | -------- SYN -----------------------> |
  | <------- SYN + ACK ----------------- |
  | -------- ACK -----------------------> |
  |                                       |
  |        Kết nối TCP đã sẵn sàng        |
```

1. Client gửi `SYN` để yêu cầu mở kết nối và trao đổi số thứ tự ban đầu.
2. Server trả `SYN-ACK`, xác nhận yêu cầu và gửi số thứ tự của phía server.
3. Client gửi `ACK` để xác nhận. Hai bên có thể bắt đầu truyền dữ liệu.

Ba bước này giúp hai đầu đồng bộ trạng thái kết nối và số thứ tự byte. Nó không phải là một lần trao đổi HTTP; ở thời điểm này, TCP mới cung cấp kênh vận chuyển.

### 3.2. TCP bảo đảm điều gì?

TCP cung cấp luồng byte hai chiều, tin cậy và có thứ tự. Các cơ chế chính gồm:

- **Đánh số thứ tự và xác nhận:** bên nhận xác nhận dữ liệu đã nhận để bên gửi biết phần nào đã tới đích.
- **Truyền lại:** dữ liệu bị mất hoặc không được xác nhận có thể được gửi lại.
- **Kiểm soát luồng:** điều chỉnh lượng dữ liệu gửi theo khả năng tiếp nhận của bên nhận.
- **Kiểm soát tắc nghẽn:** điều chỉnh tốc độ gửi theo tình trạng mạng để tránh làm mạng quá tải.
- **Phân đoạn và ghép luồng:** chia dữ liệu thành các segment khi truyền và ghép lại thành luồng byte ở đầu nhận.

TCP không hiểu ranh giới của một HTTP request. Nếu ứng dụng ghi hai lần vào socket, phía nhận có thể đọc dữ liệu thành nhiều lần hoặc gộp trong một lần đọc. Lớp HTTP phải tự phân tích cú pháp để xác định request, header và body.

### 3.3. Giữ kết nối để tái sử dụng

Thiết lập TCP có độ trễ. Nếu trình duyệt phải mở một kết nối mới cho từng ảnh, CSS, JavaScript và API, chi phí bắt tay sẽ tăng. HTTP/1.1 hỗ trợ kết nối persistent (thường gọi là keep-alive), cho phép nhiều request/response lần lượt đi qua cùng một kết nối TCP. HTTP/2 còn cho phép nhiều stream HTTP đồng thời trên một kết nối TCP.

Keep-alive của TCP/HTTP không giống session đăng nhập của ứng dụng. Một kết nối có thể được đóng trong khi người dùng vẫn đăng nhập; ngược lại, một kết nối được giữ mở có thể phục vụ nhiều request của nhiều thao tác khác nhau.

## 4. TLS: xác thực và bảo vệ dữ liệu

TLS (Transport Layer Security) thường nằm giữa HTTP và TCP trong HTTPS truyền thống. TLS giải quyết ba yêu cầu:

1. **Bí mật:** người quan sát trên đường truyền không đọc được nội dung HTTP đã mã hóa.
2. **Toàn vẹn:** dữ liệu bị sửa đổi trái phép có thể được phát hiện.
3. **Xác thực:** client kiểm tra chứng thư để xác nhận đang kết nối với hostname dự kiến; tùy hệ thống, server cũng có thể yêu cầu chứng thư client.

TLS không thay thế DNS hoặc TCP. DNS giúp tìm địa chỉ, TCP cung cấp luồng byte, còn TLS tạo một kênh bảo mật trên luồng đó.

### 4.1. Bắt tay TLS 1.3 ở mức khái quát

Với một kết nối TLS 1.3 mới, trình tự phổ biến được giản lược như sau:

1. **ClientHello:** client gửi phiên bản TLS hỗ trợ, nhóm thuật toán, key share và các extension. `server_name` (SNI) thường cho biết hostname client muốn truy cập; `ALPN` cho biết các giao thức ứng dụng client hỗ trợ, chẳng hạn `h2` hoặc `http/1.1`.
2. **ServerHello:** server chọn tham số phù hợp và gửi key share của mình. Hai bên có thể tính ra bí mật dùng để dẫn xuất khóa phiên.
3. **Chứng thư và bằng chứng sở hữu khóa:** server gửi certificate chain và thông điệp xác minh chữ ký trong handshake. Client kiểm tra chuỗi chứng thư, hostname, thời hạn và các điều kiện tin cậy.
4. **Finished:** hai bên xác nhận các thông điệp bắt tay. Khi hoàn tất, dữ liệu ứng dụng được bảo vệ bằng các khóa phiên đã dẫn xuất.

TLS 1.3 thường hoàn tất bắt tay đầy đủ trong một vòng khứ hồi mạng sau khi TCP đã kết nối. TLS 1.2 có trình tự và số vòng trao đổi khác. Khi kết nối lại, TLS session resumption có thể giảm chi phí bắt tay; TLS 1.3 còn định nghĩa 0-RTT cho dữ liệu sớm trong một số trường hợp. Dữ liệu 0-RTT có rủi ro bị phát lại, vì vậy chỉ nên dùng cho thao tác phù hợp và có khả năng chống replay.

### 4.2. Trình duyệt kiểm tra chứng thư như thế nào?

Chứng thư máy chủ thường được một CA (Certificate Authority) ký. Trình duyệt hoặc hệ điều hành kiểm tra chuỗi từ chứng thư máy chủ tới một CA gốc được tin cậy. Việc kiểm tra còn bao gồm:

- Hostname trong URL phải khớp với tên trong Subject Alternative Name (SAN) của chứng thư.
- Chứng thư còn hiệu lực theo thời gian hiện tại.
- Chữ ký và chuỗi CA hợp lệ, thuật toán được chấp nhận.
- Các chính sách bổ sung của trình duyệt hoặc môi trường doanh nghiệp, nếu có.

Một chứng thư hợp lệ cho `api.example.com` không tự động hợp lệ cho `admin.example.com`, trừ khi SAN bao gồm tên đó hoặc một wildcard phù hợp. Chứng thư hết hạn, hostname không khớp hoặc thiếu CA trung gian đều có thể khiến trình duyệt từ chối kết nối.

### 4.3. SNI và ALPN

Một địa chỉ IP có thể phục vụ nhiều website HTTPS. SNI cho phép client gửi hostname mong muốn ngay trong ClientHello để server chọn cấu hình TLS và chứng thư phù hợp. ALPN cho phép hai bên thống nhất giao thức ứng dụng sau TLS, ví dụ HTTP/2 (`h2`) hoặc HTTP/1.1.

SNI và ALPN là extension của TLS, không phải header HTTP. Chúng được trao đổi trước khi HTTP request được gửi. Trong một số cấu hình mới có Encrypted ClientHello (ECH), thông tin ClientHello nhạy cảm như hostname có thể được che giấu tốt hơn; khả năng hỗ trợ phụ thuộc client, DNS và server.

### 4.4. TLS kết thúc ở đâu?

Nếu Tomcat trực tiếp nhận HTTPS, connector của Tomcat tiếp nhận kết nối TCP và thực hiện TLS handshake. Nếu hệ thống đặt reverse proxy hoặc load balancer phía trước, TLS thường kết thúc tại proxy:

```text
Trình duyệt -- HTTPS/TLS --> Reverse proxy -- HTTP hoặc HTTPS --> Tomcat
```

Ở mô hình này, proxy chịu trách nhiệm chứng thư công khai và mã hóa chặng từ client đến proxy. Nếu chặng proxy tới Tomcat dùng HTTP, dữ liệu trên mạng nội bộ không được TLS bảo vệ; cần đánh giá ranh giới mạng và yêu cầu bảo mật. Nếu dùng HTTPS nội bộ, hai chặng có hai phiên TLS độc lập.

## 5. HTTP: gửi yêu cầu và nhận phản hồi

Khi TCP và TLS sẵn sàng, trình duyệt gửi HTTP request. HTTP định nghĩa cách mô tả tài nguyên, phương thức, metadata, nội dung và kết quả xử lý.

### 5.1. Một request HTTP/1.1 minh họa

```http
GET /orders?id=42 HTTP/1.1
Host: app.example.com
Accept: application/json
Accept-Language: vi-VN,vi;q=0.9
Cookie: JSESSIONID=abc123
Authorization: Bearer <access-token>
```

Request gồm:

- **Method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE` và các phương thức khác mô tả ý định của client.
- **Request target:** đường dẫn và query string xác định tài nguyên hoặc thao tác.
- **Header:** metadata như host, loại nội dung mong muốn, cookie, thông tin xác thực và cache.
- **Body:** dữ liệu gửi lên, thường gặp ở `POST`, `PUT` hoặc `PATCH`; ví dụ JSON hoặc multipart form.

Với HTTP/2, dữ liệu không được gửi dưới dạng dòng văn bản như ví dụ HTTP/1.1. HTTP/2 dùng frame và stream; các pseudo-header như `:method`, `:scheme`, `:authority`, `:path` biểu diễn thông tin tương ứng.

### 5.2. Response và mã trạng thái

Máy chủ trả response gồm status code, header và có thể có body:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":42,"status":"PAID"}
```

Một số nhóm mã trạng thái:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| `1xx` | Thông tin trong quá trình xử lý | `100 Continue` |
| `2xx` | Yêu cầu thành công | `200 OK`, `201 Created`, `204 No Content` |
| `3xx` | Chuyển hướng hoặc dùng cache | `301 Moved Permanently`, `302 Found`, `304 Not Modified` |
| `4xx` | Vấn đề từ request hoặc quyền của client | `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found` |
| `5xx` | Lỗi khi server hoặc thành phần upstream xử lý | `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` |

HTTP là giao thức không lưu trạng thái ứng dụng giữa các request theo mặc định. Cookie, token hoặc session giúp ứng dụng liên kết nhiều request với cùng người dùng. Ví dụ, Tomcat có thể tạo `HttpSession` và gửi mã định danh trong cookie `JSESSIONID`. Trình duyệt gửi lại cookie ở request tiếp theo để ứng dụng tra cứu session tương ứng.

### 5.3. HTTP/1.1, HTTP/2 và HTTP/3

| Phiên bản | Giao thức vận chuyển thường dùng | Đặc điểm chính |
|---|---|---|
| HTTP/1.1 | TCP; HTTPS thường thêm TLS | Request/response dạng văn bản; keep-alive; một kết nối không xử lý nhiều response song song theo cách multiplexing của HTTP/2 |
| HTTP/2 | TCP + TLS trong triển khai trình duyệt phổ biến | Frame nhị phân, multiplex nhiều stream trên một kết nối, nén header HPACK |
| HTTP/3 | QUIC trên UDP, tích hợp TLS 1.3 | Multiplex stream ở tầng QUIC, giảm ảnh hưởng head-of-line blocking giữa các stream khi mất gói ở tầng truyền tải |

HTTP/2 multiplexing nhiều stream nhưng vẫn chia sẻ một luồng TCP. Khi một TCP segment bị mất, TCP phải khôi phục thứ tự byte trước khi chuyển phần dữ liệu tiếp theo lên trên; điều này có thể làm chậm các stream cùng kết nối. HTTP/3 dùng QUIC với luồng độc lập hơn ở tầng vận chuyển, nên mất dữ liệu của một stream ít gây chặn các stream khác. Vì HTTP/3 chạy trên QUIC/UDP, không nên mô tả mọi kết nối HTTPS đều bắt buộc có TCP handshake.

## 6. Yêu cầu đi vào Apache Tomcat như thế nào?

Apache Tomcat là servlet container. Nó tiếp nhận kết nối theo cấu hình connector, chuyển byte HTTP thành đối tượng request/response và điều phối yêu cầu tới ứng dụng web đã triển khai. Tomcat không chịu trách nhiệm phân giải DNS cho trình duyệt; DNS thường diễn ra ở phía client hoặc resolver. Tomcat cũng không nhất thiết là điểm kết thúc TLS nếu hệ thống có reverse proxy.

### 6.1. Connector và đường đi trong container

Khi Tomcat trực tiếp nhận HTTP/1.1, connector lắng nghe trên một cổng TCP, chẳng hạn `8080`. Với HTTPS, connector được cấu hình TLS, chẳng hạn cổng `8443`. Sau khi nhận và phân tích request, Tomcat chuyển xử lý vào phần Catalina. Ở mức khái quát, đường đi gồm:

1. **Connector:** tiếp nhận kết nối, xử lý giao thức và chuyển dữ liệu thành request/response nội bộ. Với HTTPS trực tiếp, connector còn thực hiện TLS.
2. **Engine:** điểm vào của bộ máy xử lý Catalina.
3. **Host:** chọn virtual host dựa trên tên máy chủ hoặc cấu hình mặc định.
4. **Context:** chọn ứng dụng web tương ứng, thường gắn với một context path.
5. **Pipeline và Valve:** thực hiện các xử lý ở mức container theo cấu hình.
6. **Filter chain:** chạy các servlet filter của ứng dụng, ví dụ xác thực, logging hoặc CORS.
7. **Servlet/controller:** xử lý request, gọi service và truy cập các thành phần nghiệp vụ.

Tên lớp và thứ tự chi tiết có thể thay đổi theo cấu hình hoặc framework tích hợp, nhưng mô hình này giúp xác định vị trí cần kiểm tra khi request đã tới Tomcat.

### 6.2. Cấu hình HTTPS trực tiếp trên Tomcat

Ví dụ sau minh họa connector HTTPS. Đường dẫn keystore, loại chứng thư và mật khẩu phải được điều chỉnh theo môi trường thực tế:

```xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="CHANGE_ME"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Ý nghĩa các thuộc tính đáng chú ý:

- `port`: cổng TCP mà connector lắng nghe.
- `protocol`: implementation của connector; ví dụ NIO là lựa chọn phổ biến.
- `SSLEnabled`: bật xử lý TLS cho connector.
- `scheme` và `secure`: giúp request phản ánh đúng rằng client sử dụng HTTPS.
- `SSLHostConfig`: nhóm cấu hình TLS cho một host.
- `Certificate`: chỉ định chứng thư và private key được lưu trong keystore.
- `protocols`: giới hạn phiên bản TLS được cho phép theo chính sách triển khai.

Đây là cấu hình minh họa, cần đối chiếu với phiên bản Tomcat đang dùng và tài liệu cấu hình tương ứng. Không đưa mật khẩu keystore thật vào Git hoặc file cấu hình chia sẻ; hãy cấp bí mật bằng cơ chế quản lý secret của môi trường triển khai. Private key cần được bảo vệ quyền truy cập chặt chẽ.

### 6.3. Tomcat ở sau reverse proxy

Trong production, proxy hoặc load balancer thường đứng trước Tomcat để xử lý chứng thư công khai, cân bằng tải, giới hạn kết nối, nén hoặc định tuyến:

```text
Internet
   |
   | HTTPS :443
   v
Reverse proxy / Load balancer
   |
   | HTTP :8080 hoặc HTTPS :8443 trong mạng nội bộ
   v
Tomcat Connector
   |
   v
Web application
```

Proxy có thể gửi thông tin gốc của request qua các header như `Forwarded` hoặc `X-Forwarded-Proto`, `X-Forwarded-For`. Ứng dụng và Tomcat chỉ nên tin các header này khi request đến từ proxy đáng tin cậy đã cấu hình. Nếu chấp nhận header do client bên ngoài tự gửi, thông tin IP hoặc scheme có thể bị giả mạo. Cấu hình nhận diện proxy đúng cũng giúp ứng dụng tạo redirect HTTPS và ghi log địa chỉ client chính xác.

## 7. Quan sát và kiểm tra từng lớp

Khi website không truy cập được, hãy xác định lớp đầu tiên bị lỗi. Không nên bắt đầu bằng việc sửa servlet nếu request chưa phân giải được DNS hoặc chưa tạo được kết nối TCP.

### 7.1. Kiểm tra DNS

```bash
dig app.example.com A
dig app.example.com AAAA
nslookup app.example.com
```

Kiểm tra câu trả lời, TTL và resolver đang được sử dụng. Nếu kết quả khác nhau giữa các mạng, hãy kiểm tra cache, split-horizon DNS, cấu hình VPN hoặc DNS của doanh nghiệp.

### 7.2. Kiểm tra TCP và TLS

```bash
# Kiểm tra cổng TCP có thể kết nối hay không
nc -vz app.example.com 443

# Xem quá trình bắt tay TLS, chứng thư và ALPN
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -alpn h2
```

`nc` chỉ giúp kiểm tra khả năng mở kết nối TCP tới cổng. `openssl s_client` cho phép quan sát chứng thư server, kết quả xác minh và giao thức được chọn qua ALPN. Khi chạy trong môi trường production, cần lưu ý rằng việc kết nối bằng IP mà không gửi SNI có thể khiến server trả về chứng thư mặc định của một virtual host khác.

### 7.3. Kiểm tra HTTP

```bash
# Xem chi tiết request/response và dùng HTTP/1.1
curl -v --http1.1 https://app.example.com/orders?id=42

# Yêu cầu HTTP/2 nếu curl và server hỗ trợ
curl -v --http2 https://app.example.com/orders?id=42

# Bỏ qua DNS để kiểm tra một IP cụ thể nhưng vẫn giữ hostname/SNI
curl -v --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/orders?id=42
```

`curl -v` hiển thị quá trình phân giải, kết nối, TLS và header HTTP ở mức đủ để định vị nhiều lỗi. `--resolve` hữu ích khi cần thử một IP cụ thể mà vẫn giữ hostname trong URL, nhờ đó SNI và kiểm tra hostname của chứng thư tiếp tục dùng `app.example.com`.

### 7.4. Đối chiếu với log Tomcat

Nếu DNS, TCP, TLS và HTTP đều thành công nhưng ứng dụng trả lỗi, kiểm tra access log, log của Tomcat và log ứng dụng theo cùng thời điểm, request path hoặc correlation ID. Access log giúp xác nhận request đã tới Tomcat và ghi lại status, thời gian xử lý, byte trả về. Log ứng dụng giúp xác định lỗi ở filter, servlet/controller, service hoặc phụ thuộc bên ngoài.

Khi cần điều tra sâu TLS hoặc JVM, có thể bật logging chẩn đoán trong một khoảng thời gian ngắn theo hướng dẫn của phiên bản đang chạy. Các log này có thể rất lớn và chứa thông tin nhạy cảm; cần giới hạn thời gian, quyền truy cập và dữ liệu được ghi.

## 8. Phân biệt các lỗi thường gặp

| Triệu chứng | Lớp cần kiểm tra trước | Ví dụ nguyên nhân |
|---|---|---|
| `NXDOMAIN` | DNS | Tên miền không tồn tại hoặc truy vấn sai vùng |
| `SERVFAIL` | DNS | Resolver không lấy được câu trả lời hợp lệ từ authoritative server |
| `Connection timed out` | TCP / mạng | Firewall chặn, route lỗi, máy chủ không phản hồi hoặc cổng bị lọc |
| `Connection refused` | TCP / dịch vụ | Máy đích tới được nhưng không có tiến trình lắng nghe ở cổng đó hoặc firewall chủ động từ chối |
| Chứng thư hết hạn hoặc hostname không khớp | TLS | Chứng thư cũ, SAN sai, cấu hình SNI/virtual host không đúng |
| `protocol_version` hoặc lỗi cipher | TLS | Hai bên không có phiên bản hoặc bộ thuật toán chung theo chính sách cấu hình |
| `301` / `302` lặp lại | HTTP / proxy | Redirect giữa HTTP và HTTPS hoặc cấu hình forwarded scheme sai |
| `401` / `403` | HTTP / bảo mật ứng dụng | Thiếu thông tin xác thực hoặc không đủ quyền |
| `404` | HTTP / định tuyến ứng dụng | Sai context path, route hoặc tài nguyên không tồn tại |
| `500` | Ứng dụng / Tomcat | Exception trong filter, servlet, controller hoặc tầng nghiệp vụ |
| `502` / `503` / `504` | Proxy / upstream | Tomcat không sẵn sàng, quá tải hoặc proxy không nhận được phản hồi đúng hạn |

Một mã lỗi có thể được tạo bởi nhiều thành phần. Ví dụ `502` thường do proxy báo lỗi upstream, nhưng nguyên nhân gốc có thể là connector Tomcat không lắng nghe, kết nối nội bộ bị từ chối hoặc ứng dụng không phản hồi. Hãy dùng log của proxy và Tomcat cùng timestamp để tìm điểm đứt.

## 9. Tác động tới độ trễ và hiệu năng

Thời gian tải trang là tổng của nhiều giai đoạn: phân giải DNS, thiết lập kết nối, bắt tay TLS, thời gian xử lý HTTP ở server và thời gian truyền response. Một trang có nhiều hostname bên ngoài có thể phát sinh thêm nhiều lần phân giải và kết nối.

Các cách giảm chi phí phổ biến gồm:

- **Cache DNS hợp lý:** giảm truy vấn lặp, đồng thời đặt TTL phù hợp với chiến lược thay đổi IP.
- **Tái sử dụng kết nối:** keep-alive và connection pooling tránh lặp lại TCP/TLS handshake cho từng request.
- **TLS session resumption:** giảm chi phí bắt tay khi client kết nối lại, nếu cấu hình và chính sách bảo mật cho phép.
- **HTTP/2 hoặc HTTP/3:** multiplex nhiều request trên ít kết nối hơn; cần kiểm tra hỗ trợ thực tế từ client, proxy và server.
- **Đặt proxy/CDN phù hợp:** đưa điểm kết nối gần người dùng hơn, cache nội dung tĩnh và giảm tải cho Tomcat.
- **Theo dõi thời gian theo từng lớp:** phân biệt DNS time, connect time, TLS time, time to first byte và thời gian tải toàn bộ response.

Tăng số lượng thread Tomcat không khắc phục được lỗi DNS, handshake TLS hoặc nghẽn mạng. Ngược lại, tăng timeout ở mọi tầng có thể khiến kết nối lỗi chiếm tài nguyên lâu hơn. Cần xác định lớp gây chậm và quan sát số liệu tương ứng trước khi thay đổi cấu hình.

## 10. Quy trình chẩn đoán theo thứ tự

Khi một URL HTTPS không hoạt động, có thể đi theo chuỗi kiểm tra sau:

1. **Xác minh URL:** hostname, scheme, port và path có đúng không?
2. **Xác minh DNS:** hostname có trả về địa chỉ IP phù hợp không? Có khác biệt giữa các resolver hoặc mạng không?
3. **Xác minh TCP:** client có mở được kết nối tới IP và port đích không?
4. **Xác minh TLS:** server có trả đúng chứng thư cho hostname không? Phiên bản TLS và ALPN có được thương lượng thành công không?
5. **Xác minh HTTP:** request có được gửi, status code và header response là gì?
6. **Xác minh đường vào Tomcat:** request có xuất hiện trong access log không? Connector, context path và filter chain có hoạt động không?
7. **Xác minh ứng dụng:** servlet/controller, service, cơ sở dữ liệu và các dịch vụ phụ thuộc có xử lý thành công không?

Thứ tự này giúp khoanh vùng theo ranh giới giao thức. Nếu `curl` chưa hoàn thành TLS handshake thì việc sửa controller thường không giải quyết được vấn đề. Nếu Tomcat access log đã ghi nhận request với status `500`, DNS và kết nối mạng nhiều khả năng đã hoàn thành; lúc đó cần tập trung vào log của container và ứng dụng.

## 11. Những điểm cần nhớ

- DNS tìm địa chỉ cho hostname; kết quả có thể được cache và có thể chứa nhiều IP.
- TCP thiết lập luồng byte tin cậy cho HTTP/1.1 và HTTP/2; bắt tay TCP không phải là bắt tay HTTP.
- TLS xác thực server và bảo vệ dữ liệu; chứng thư phải khớp hostname và chuỗi tin cậy.
- HTTP định nghĩa request/response. HTTP/1.1 và HTTP/2 thường chạy trên TCP; HTTP/3 chạy trên QUIC/UDP và tích hợp TLS 1.3.
- Tomcat nhận request qua connector rồi chuyển vào pipeline của servlet container. TLS có thể kết thúc tại Tomcat hoặc reverse proxy.
- Khi xử lý sự cố, kiểm tra lần lượt DNS, TCP, TLS, HTTP, connector Tomcat và mã ứng dụng để tìm đúng lớp gây lỗi.
