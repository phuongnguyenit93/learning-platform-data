# Vai trò của DNS, kết nối TCP, TLS và HTTP trong một lần gọi

## 1. Một lời gọi API đi qua những bước nào?

Giả sử hệ thống bán hàng cần tra cứu đơn hàng qua API của một dịch vụ khác:

```http
GET https://api.shop.example/v1/orders/ORD-1042?expand=items
```

Về mặt nghiệp vụ, lập trình viên thường hình dung “gửi request, nhận response”. Tuy nhiên, với một **lời gọi HTTPS mới qua HTTP/1.1 hoặc HTTP/2 chạy trên TCP**, trước khi server có thể đọc request, client thường phải:

1. Hiểu URL và xác định host, port, path, query.
2. Tìm địa chỉ mạng để kết nối, thường thông qua **DNS**.
3. Thiết lập **kết nối TCP** đến đích.
4. Thực hiện **TLS handshake** để xác thực máy chủ và thiết lập kênh mã hóa.
5. Gửi **thông điệp HTTP request**; server hoặc gateway xử lý rồi gửi HTTP response.

Đây là luồng khái quát cho một kết nối mới, **không phải chuỗi bắt buộc lặp lại ở mọi request**: DNS có thể đã được cache, kết nối TCP/TLS có thể được tái sử dụng, và **HTTP/3 dùng QUIC trên UDP thay vì TCP**. Proxy, load balancer, CDN hay service mesh cũng có thể bổ sung các chặng riêng.

```mermaid
sequenceDiagram
    participant C as API Client
    participant D as DNS Resolver
    participant S as HTTPS Server / Gateway
    C->>D: Tra cứu IP cho api.shop.example (nếu cần)
    D-->>C: A/AAAA hoặc lỗi DNS
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: TLS ClientHello (SNI, ALPN...)
    S-->>C: TLS handshake, certificate, key agreement
    C->>S: HTTP GET /v1/orders/ORD-1042?expand=items
    S-->>C: HTTP 200 / 4xx / 5xx, headers, body
    Note over C,S: Luồng giản lược cho HTTPS qua TCP, kết nối mới
```

**Mỗi tầng giải quyết một vấn đề khác nhau.** DNS giúp tìm đích, TCP truyền byte tin cậy theo luồng, TLS bảo vệ kết nối, HTTP xác định ý nghĩa của request và response. Hiểu ranh giới này giúp phân biệt lỗi **không kết nối được** với lỗi **API đã phản hồi**, từ đó thiết kế timeout, retry, bảo mật và quan sát đúng.

## 2. Đọc URL trước khi dùng mạng

Với URL minh họa:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?expand=items
└─┬─┘   └───────┬───────┘└┬─┘└──────────┬─────────┘└─────┬─────┘
scheme         host      port         path              query
```

| Thành phần | Giá trị | Vai trò trong lần gọi |
| --- | --- | --- |
| Scheme | `https` | Chỉ cơ chế HTTPS; client phải thiết lập kết nối bảo mật tới đích. |
| Host | `api.shop.example` | Tên đích dùng cho DNS, kiểm tra danh tính TLS và định tuyến HTTP theo host. |
| Port | `8443` | Cổng dịch vụ TCP trong ví dụ; nếu không ghi, HTTPS thường mặc định cổng 443. |
| Path | `/v1/orders/ORD-1042` | Nhận diện tài nguyên hoặc tuyến API theo hợp đồng dịch vụ. |
| Query | `expand=items` | Tham số bổ sung mà API có thể dùng để điều chỉnh response. |

Một URL **không nói đủ** thao tác nghiệp vụ: cùng path có thể hỗ trợ `GET`, `PATCH` hoặc `DELETE` với quyền và hành vi khác nhau. **Method, URL, headers, body, response và lỗi** mới tạo nên hợp đồng API có thể triển khai.

Không phải mọi URL đều cần DNS. Nếu host được viết là địa chỉ IP, client có thể kết nối trực tiếp đến IP đó. Nếu có proxy, client có thể phải phân giải **host của proxy**, còn việc phân giải host đích có thể diễn ra ở proxy. Vì vậy, các bước phía dưới là mô hình điển hình, cần đối chiếu với hạ tầng thật.

## 3. DNS: ánh xạ tên dịch vụ đến địa chỉ mạng

**Domain Name System (DNS)** giúp client tìm địa chỉ IP liên quan đến tên như `api.shop.example`. Một hostname có thể dẫn đến nhiều địa chỉ, và địa chỉ có thể thay đổi theo vùng, môi trường, chính sách phân phối tải hoặc thời điểm tra cứu.

Ví dụ kết quả giả định:

```text
api.shop.example.   A      192.0.2.10
api.shop.example.   AAAA   2001:db8::10
```

Hai IP trên thuộc không gian dành cho tài liệu, chỉ dùng minh họa. Bản ghi **A** trả địa chỉ IPv4, **AAAA** trả IPv6; **CNAME** có thể trỏ đến một tên chuẩn khác để tiếp tục phân giải. DNS không mang nội dung `/v1/orders`, không quyết định HTTP method hay giá trị JSON trả về.

### 3.1. Resolver và cache

Trong thực tế, một truy vấn tên miền có thể được đáp ứng bởi cache trong ứng dụng, hệ điều hành, thư viện mạng hoặc DNS resolver; nếu chưa có dữ liệu phù hợp, resolver có thể cần truy vấn các máy chủ tên. **TTL** của bản ghi là thông tin phục vụ chính sách cache, nhưng khả năng nhìn thấy thay đổi DNS trên thực tế còn phụ thuộc resolver, chính sách cache, kết nối đã mở và hạ tầng.

```mermaid
flowchart LR
    C["Client: api.shop.example"] --> L["Cache / DNS Resolver"]
    L -->|"chưa có dữ liệu phù hợp"| DNS["Hệ thống DNS"]
    DNS --> L
    L --> IP["A / AAAA và thông tin liên quan"]
    IP --> C
```

Client có thể thử kết nối bằng IPv6 và IPv4 theo chiến lược thư viện mạng, không nhất thiết chỉ chọn bản ghi xuất hiện đầu tiên. Việc thay IP đằng sau DNS **không tự buộc** mọi kết nối đang sống chuyển ngay sang IP mới.

### 3.2. Các lỗi DNS thường gặp

| Dấu hiệu | Ý nghĩa có thể có | Hướng kiểm tra |
| --- | --- | --- |
| `NXDOMAIN` | Tên được hỏi không tồn tại theo câu trả lời DNS. | Kiểm tra chính tả, hostname và cấu hình zone. |
| `SERVFAIL` | Resolver/chuỗi phân giải không thể hoàn tất truy vấn. | Kiểm tra DNS resolver, DNSSEC nếu áp dụng, log DNS. |
| DNS timeout | Không nhận câu trả lời trong thời gian cho phép. | Kiểm tra kết nối tới resolver, cấu hình mạng và timeout. |
| Trả IP cũ/sai mong đợi | Cache, cấu hình DNS hoặc môi trường đang khác dự kiến. | Đối chiếu bản ghi, TTL, resolver đang dùng và DNS của từng môi trường. |

Nếu phân giải tên thất bại trước khi có kết nối, client thường nhận **lỗi mạng/DNS của thư viện**, **không có HTTP status `404` hay `500`**. `404 Not Found` chỉ có nghĩa khi một thành phần HTTP đã nhận request và phát response tương ứng.

### 3.3. DNS liên quan đến bảo mật nhưng không thay thế TLS

Một câu trả lời DNS sai có thể làm client thử kết nối đến máy chủ ngoài ý muốn. Với HTTPS được cấu hình đúng, client còn kiểm tra **chứng chỉ TLS và danh tính host**, vì thế việc chỉ thay IP thường chưa đủ để giả mạo dịch vụ. Tuy vậy, TLS không khắc phục mọi rủi ro như DNS downtime, lừa đảo bằng tên miền khác hoặc việc ứng dụng tắt xác minh chứng chỉ.

Khi một server nhận URL để gọi ra bên ngoài, chỉ kiểm tra hostname lúc đầu là chưa đủ để phòng **SSRF**: cần xem cả địa chỉ IP cuối cùng, redirect, DNS rebinding, các dải IP bị hạn chế và chính sách mạng. Đây là mối quan tâm bảo mật ở lớp ứng dụng, ngoài chức năng tra cứu DNS cơ bản.

## 4. TCP: thiết lập đường truyền byte tin cậy

Với HTTPS qua HTTP/1.1 hoặc HTTP/2 truyền trên TCP, client cần mở kết nối tới **địa chỉ IP và port** đã chọn (thường là `443` với HTTPS). TCP là giao thức truyền luồng byte có cơ chế đánh số, xác nhận, truyền lại khi mất gói, kiểm soát luồng và kiểm soát tắc nghẽn.

Một kết nối TCP mới thường mở bằng **three-way handshake**:

```text
Client                             Server
  | -------- SYN ------------------> |
  | <------- SYN + ACK ------------- |
  | -------- ACK ------------------> |
  |        Kết nối TCP đã thiết lập  |
```

Handshake xác lập trạng thái kết nối giữa hai đầu TCP. Nó **không chứng minh** dịch vụ HTTP bên trên hoạt động đúng, chứng chỉ TLS hợp lệ hoặc ứng dụng có quyền truy cập tài nguyên.

### 4.1. TCP giải quyết điều gì?

- **Đúng trình tự byte:** ứng dụng đọc luồng byte theo thứ tự TCP cung cấp.
- **Phát hiện và truyền lại dữ liệu mạng bị mất** theo quy tắc TCP (khi còn có thể phục hồi kết nối).
- **Flow control:** tránh bên gửi truyền quá nhanh so với khả năng nhận.
- **Congestion control:** điều chỉnh tốc độ gửi theo tình trạng mạng.
- **Kết nối nhiều yêu cầu:** một kết nối TCP có thể được giữ mở để gửi thêm request trong điều kiện protocol và thư viện hỗ trợ.

TCP **không xác định** thông điệp HTTP, không biết JSON và không cung cấp mã hóa hay xác thực danh tính máy chủ. Một TCP connection thành công nhưng TLS handshake thất bại là tình huống hoàn toàn có thể xảy ra.

### 4.2. Các kiểu lỗi ở giai đoạn TCP

| Dấu hiệu | Diễn giải thường gặp |
| --- | --- |
| `Connection refused` | Đích hoặc một thành phần mạng chủ động từ chối kết nối; có thể chưa có dịch vụ lắng nghe port. |
| Connect timeout | Không thiết lập được kết nối trước deadline; có thể do mất gói, firewall hoặc mạng không tới được đích. |
| `Connection reset` | Kết nối TCP đã bị đặt lại; phải xem xảy ra trước hay sau khi request được gửi. |
| Kết nối bị đóng giữa chừng | Server, proxy, mạng hoặc giới hạn idle có thể khiến luồng bị ngắt. |

**Không suy luận nguyên nhân duy nhất từ một thông báo ngắn**: reset có thể do server, load balancer hoặc middlebox; timeout không nhất thiết là server chết. Cần đối chiếu log và thời điểm lỗi theo từng giai đoạn.

## 5. TLS: bảo vệ kết nối HTTPS và xác minh máy chủ

Khi kết nối TCP đã sẵn sàng, HTTPS qua TCP thường tiến hành **TLS (Transport Layer Security) handshake** trước khi gửi dữ liệu ứng dụng HTTP. TLS cung cấp:

1. **Confidentiality:** bên nghe lén đường truyền không dễ đọc nội dung được mã hóa.
2. **Integrity:** phát hiện việc sửa đổi dữ liệu được bảo vệ trong quá trình truyền.
3. **Server authentication:** client kiểm chứng danh tính máy chủ dựa trên chứng chỉ và tên đích, khi áp dụng xác minh đúng.

Với TLS 1.3, handshake thông thường có thể hoàn thành với một vòng khứ hồi mạng cho việc đàm phán (không tính các bước DNS/TCP và trường hợp ngoại lệ). Các phiên bản, cơ chế resume và kiểu kết nối có đặc tính khác; không nên lấy một số RTT cố định làm lời hứa thời gian cho mọi môi trường.

### 5.1. Những thông tin quan trọng trong TLS handshake

| Khái niệm | Vai trò |
| --- | --- |
| `ClientHello` | Client đề xuất phiên bản TLS, cipher suites và các extension cần thiết. |
| **SNI** (*Server Name Indication*) | Thông báo tên host mà client muốn kết nối, giúp máy chủ có nhiều virtual host chọn cấu hình/chứng chỉ phù hợp. |
| **Certificate chain** | Máy chủ cung cấp bằng chứng danh tính qua chứng chỉ; client xác minh chuỗi tin cậy, thời hạn và các ràng buộc liên quan. |
| **SAN / DNS name** | Danh tính trong chứng chỉ phải phù hợp với host yêu cầu theo quy tắc xác minh tên; đúng IP chưa đủ. |
| **Key agreement** | Các bên thiết lập khóa để mã hóa phiên làm việc. |
| **ALPN** (*Application-Layer Protocol Negotiation*) | Các bên thỏa thuận giao thức ứng dụng trên kết nối TLS, ví dụ `h2` hoặc `http/1.1`. |

Ví dụ một website có `api.shop.example` và `admin.shop.example` cùng dùng chung IP. **DNS giúp tìm IP**, còn **SNI, xác minh chứng chỉ và Host/authority HTTP** có vai trò riêng trong việc chọn và xác minh dịch vụ. Chúng không thay thế nhau.

**Không tắt kiểm tra chứng chỉ** chỉ để “sửa” lỗi kết nối trong môi trường production. Nếu certificate hết hạn, chain thiếu hoặc hostname không khớp, hãy sửa chứng chỉ, trust store hoặc hostname theo đúng chính sách. Việc bỏ xác minh certificate có thể biến một lỗi cấu hình thành khả năng bị nghe lén/giả mạo.

### 5.2. TLS không đồng nghĩa xác thực quyền gọi API

Chứng chỉ TLS phía server thường giúp client tin đang nói chuyện với đúng **dịch vụ đích**. Nó **không tự cấp quyền** cho client đọc đơn hàng hoặc chuyển tiền. API còn cần xác thực/phân quyền ứng dụng, chẳng hạn OAuth 2.0 access token trong header `Authorization` và chính sách phân quyền theo tenant/tài nguyên.

**mTLS (mutual TLS)** có thể bổ sung xác thực danh tính client bằng chứng chỉ ở tầng TLS. Ngay cả khi đã có mTLS, ứng dụng vẫn cần quyết định client được phép thao tác gì theo nghiệp vụ.

TLS cũng có thể kết thúc ở API gateway hoặc load balancer. Lúc đó HTTPS bảo vệ đoạn client–gateway; đoạn gateway–backend cần **chính sách riêng** về mã hóa, xác thực và tin cậy. Không được suy từ biểu tượng khóa HTTPS bên ngoài rằng mọi chặng nội bộ đều mã hóa.

## 6. HTTP: diễn đạt yêu cầu, trả kết quả và lỗi nghiệp vụ

Khi kênh HTTPS sẵn sàng, client gửi request theo giao thức HTTP. Với HTTP/1.1 đi trực tiếp đến origin server, một request ví dụ:

```http
GET /v1/orders/ORD-1042?expand=items HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>

```

`Host` xác định authority theo ngữ cảnh HTTP/1.1; path và query thường xuất hiện trong **origin-form request target**. Fragment `#section` nếu có ở URL phía client **không được gửi trong request target**.

Ví dụ response giả định:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "currency": "VND"
}
```

| Thành phần HTTP | Cần hiểu đúng |
| --- | --- |
| **Method** (`GET`, `POST`, `PATCH`...) | Cho biết thao tác mong muốn và một phần ngữ nghĩa an toàn/idempotent. |
| **Target URI/path/query** | Định danh tài nguyên và tham số áp dụng. |
| **Request headers** | Metadata, xác thực, thương lượng biểu diễn, điều kiện cache, correlation ID. |
| **Request body** | Dữ liệu cần gửi, ví dụ JSON cho thao tác tạo hoặc cập nhật; không phải mọi request đều có body. |
| **Response status** (`200`, `404`, `503`...) | Phân loại kết quả xử lý HTTP tại thành phần phát response. |
| **Response headers/body** | Kiểu dữ liệu, cache, retry hint và dữ liệu/lỗi trả về theo contract. |

Không nên tự động đồng nhất `200 OK` với “toàn bộ tác vụ nghiệp vụ thành công”: API có thể trả tài nguyên job đang xử lý `{"status":"processing"}`. Tương tự, `202 Accepted` nói yêu cầu đã được nhận để xử lý, chưa bảo đảm kết quả cuối. **HTTP status và trường nghiệp vụ** cần được diễn giải cùng hợp đồng API.

### 6.1. HTTP/2 thay đổi cách đóng gói, không đổi mục tiêu hợp đồng

HTTP/2 vẫn diễn đạt method, authority, path, headers, response và status, nhưng truyền theo **frame và stream** trên kết nối thay vì request line dạng text giống HTTP/1.1. Các pseudo-header ví dụ:

```text
:method     GET
:scheme     https
:authority  api.shop.example
:path       /v1/orders/ORD-1042?expand=items
```

Với HTTP/2 qua TLS/TCP, client có thể sử dụng nhiều stream trên một kết nối, giúp giảm nhu cầu mở kết nối mới. Tuy nhiên, **mất gói ở TCP có thể ảnh hưởng các stream chung kết nối** do đặc tính truyền byte theo thứ tự của TCP.

## 7. Nhìn theo thời gian: DNS, TCP, TLS, gửi và đợi response

Một yêu cầu trên **kết nối mới** có thể có các giai đoạn:

```text
Client                                                   Server
  |---- DNS --------|
                   |---- TCP connect ----|
                                       |---- TLS handshake ----|
                                                            |--- HTTP request --->|
                                                                                |--- xử lý ---|
                                                            |<-- HTTP response ----------------|
```

Một mô hình ước lượng đơn giản là:

\[
T_{total} \approx T_{DNS} + T_{TCP} + T_{TLS} + T_{send} + T_{server} + T_{receive}
\]

Đây chỉ là **mô hình học tập**; trong thực tế một số bước có thể đồng thời, bị cache, được gộp trong protocol hoặc được đo bằng mốc thời gian tích lũy. Không nên cộng các chỉ số đo tích lũy hai lần.

Ví dụ giả định cho một request cold connection:

| Giai đoạn | Thời gian minh họa |
| --- | ---: |
| DNS lookup | 20 ms |
| TCP connect | 40 ms |
| TLS handshake | 50 ms |
| Gửi request + đợi server xử lý đến byte đầu | 170 ms |
| Nhận phần body còn lại | 20 ms |
| **Tổng minh họa** | **300 ms** |

Các số này **không phải chuẩn SLA hay thời gian bắt buộc của Internet**. Độ trễ thật phụ thuộc DNS, số vòng khứ hồi, băng thông, kích thước payload, khoảng cách mạng, kiến trúc gateway, tải server, cache và kết nối đã được giữ mở.

### 7.1. Vì sao request thứ hai có thể nhanh hơn?

Sau một request, client/connection pool có thể tái sử dụng TCP connection và phiên TLS còn hoạt động. Khi đó request tiếp theo không nhất thiết tốn thêm thời gian DNS, TCP handshake và TLS handshake. Với HTTP/2, một kết nối còn có thể phục vụ nhiều stream đồng thời.

Tuy vậy, idle timeout, deploy, NAT/firewall, proxy hoặc giới hạn kết nối có thể khiến client phải kết nối lại. **Không được giả định** mọi request sẽ reuse connection hay một connection luôn còn sống.

## 8. HTTP/1.1, HTTP/2 và HTTP/3 đi qua mạng khác nhau ra sao?

| Thuộc tính | HTTP/1.1 với HTTPS | HTTP/2 với HTTPS | HTTP/3 với HTTPS |
| --- | --- | --- | --- |
| Transport thường dùng | TCP | TCP | **QUIC trên UDP** |
| Bảo mật | TLS trên TCP | TLS trên TCP | **TLS 1.3 tích hợp trong QUIC** |
| Mô hình truyền | Thông điệp HTTP/1.1 trên byte stream | Nhiều HTTP stream/frame trên một kết nối TCP | Nhiều stream của QUIC |
| Multiplexing nhiều request | Hạn chế theo connection và cách dùng HTTP/1.1 | Có | Có |
| Ảnh hưởng mất gói | TCP có thể giữ dữ liệu đến sau trong cùng connection | Mất gói TCP có thể chặn các stream chung kết nối | QUIC giảm chặn giữa các stream khi mất gói |

**Ngoại lệ quan trọng:** không thể nói “mọi HTTPS request đều thiết lập TCP trước rồi TLS sau”. Quy trình đó áp dụng cho các kết nối HTTPS qua TCP. **HTTP/3 dùng QUIC trên UDP**, nơi việc thiết lập transport và TLS 1.3 được phối hợp trong handshake QUIC. HTTP/3 vẫn thường cần DNS để tìm đích, vẫn có định danh HTTPS, method, path, headers, body và các quy tắc ứng dụng HTTP.

Đôi khi client chọn giao thức thông qua ALPN/khả năng server và thông tin quảng bá như `Alt-Svc`. Nếu HTTP/3 không khả dụng do mạng chặn UDP hoặc chính sách client, có thể có cơ chế thử HTTP/2/HTTP/1.1 tùy client. Lựa chọn protocol không nên làm thay đổi ý nghĩa nghiệp vụ của endpoint.

QUIC có cơ chế khôi phục mất gói và quản lý kết nối riêng; điều đó **không có nghĩa HTTP/3 luôn nhanh hơn** trong mọi môi trường. Khả năng triển khai, loại mạng, middlebox, CPU và cách cấu hình có thể làm kết quả khác nhau.

## 9. Bốn tầng, bốn nhóm lỗi cần phân biệt

Một lỗi xuất hiện “khi gọi API” có thể xảy ra ở bất kỳ giai đoạn nào. Khả năng nhận **HTTP response** là dấu hiệu phân biệt rất hữu ích.

| Vị trí lỗi | Ví dụ | Client thường quan sát được | Có HTTP status không? |
| --- | --- | --- | --- |
| **DNS** | Tên không tồn tại, resolver timeout. | `Could not resolve host`, `ENOTFOUND`, DNS timeout. | **Không**, nếu chưa đến được thành phần HTTP. |
| **TCP / transport** | Port từ chối, không tới được đích, connection reset. | `ECONNREFUSED`, connect timeout, `ECONNRESET`. | Thường **không**, nếu chưa nhận response. |
| **TLS** | Chứng chỉ hết hạn, hostname mismatch, handshake thất bại. | Certificate verify failed, handshake error. | Thường **không**. |
| **HTTP** | Không có quyền, không tìm thấy, server quá tải, gateway timeout. | Status như `401`, `403`, `404`, `429`, `500`, `502`, `503`, `504`. | **Có**, do một thành phần HTTP trả. |

**Phải phân biệt “request thất bại tại client” và “server chưa xử lý request”.** Khi client bị ngắt mạng lúc đang chờ response, server có thể đã nhận và thực hiện thao tác. Thiếu HTTP response **không chứng minh** server chưa xử lý.

### 9.1. HTTP 4xx/5xx không phải lỗi DNS hoặc TLS

- `401 Unauthorized`: yêu cầu thiếu hoặc có thông tin xác thực không hợp lệ theo quy tắc tài nguyên.
- `403 Forbidden`: server hiểu yêu cầu nhưng từ chối thực hiện theo chính sách.
- `404 Not Found`: phía HTTP không tìm thấy hoặc không muốn tiết lộ tài nguyên; không kết luận rằng tên DNS sai.
- `429 Too Many Requests`: vượt giới hạn gửi yêu cầu theo chính sách; có thể kèm `Retry-After`.
- `500 Internal Server Error`: phía server gặp lỗi không được xử lý thành kết quả thành công.
- `502 Bad Gateway`: gateway/proxy nhận phản hồi không hợp lệ từ upstream trong vai trò gateway.
- `503 Service Unavailable`: dịch vụ tạm thời không đáp ứng, có thể do quá tải hoặc bảo trì.
- `504 Gateway Timeout`: gateway/proxy không nhận upstream response đúng hạn.

`504` là **mã phản hồi HTTP do gateway tạo**, khác với **connect/read timeout ở thư viện client** có thể không trả status. `408 Request Timeout` cũng là response HTTP từ server, không phải tên chung cho mọi lỗi timeout mà client gặp.

### 9.2. Proxy và gateway làm thay đổi nơi phát lỗi

```mermaid
flowchart LR
    C["Client"] --> G["API Gateway / Load Balancer"]
    G --> S["Application Server"]
    S --> D[("Database")]
```

Client có thể kết nối TCP/TLS thành công đến gateway, gửi HTTP request đúng, nhưng gateway trả `502` hoặc `504` do upstream lỗi. Trái lại, server ứng dụng có thể trả `404` rất nhanh. Để chẩn đoán, cần xác định **thành phần nào tạo status** thông qua gateway logs, trace ID và log backend.

## 10. Timeout: đặt giới hạn cho từng giai đoạn và toàn bộ yêu cầu

Thư viện HTTP thường có nhiều nhóm timeout; tên cấu hình thay đổi theo ngôn ngữ, library và proxy.

| Timeout / deadline | Bảo vệ giai đoạn nào? | Khi hết hạn, biết được điều gì? |
| --- | --- | --- |
| DNS resolution timeout | Phân giải tên. | Không có kết quả phân giải trong thời gian cho phép. |
| Connect timeout | Thiết lập kết nối transport đến đích. | Không kết nối được đúng hạn; chưa chứng minh server ứng dụng lỗi. |
| TLS handshake timeout | Hoàn tất thương lượng TLS. | Chưa thiết lập xong kênh TLS; kiểm tra network/certificate/protocol. |
| Write / send timeout | Gửi request đến peer. | Có thể chỉ một phần request đã đến đích. |
| Response/read timeout | Chờ dữ liệu phản hồi hoặc giữa các lần đọc. | Có thể server đã nhận và xử lý request. |
| **Overall deadline** | Tổng thời gian client cho phép request chạy, thường bao gồm nhiều giai đoạn. | Client dừng chờ; không nói chắc kết quả nghiệp vụ ở server. |

Một số HTTP client không tách đầy đủ các loại timeout hoặc có cơ chế timeout theo **thời gian không có I/O** thay vì toàn bộ response; cần đọc đúng tài liệu client đang dùng.

### 10.1. Ngân sách thời gian qua nhiều dịch vụ

Giả sử một request bên ngoài phải qua gateway, service A rồi service B. Nếu mỗi tầng chờ 10 giây, tổng thời gian có thể vượt mức client cho phép. Thiết kế tốt truyền **deadline tổng** hoặc phân bổ ngân sách hợp lý cho các call con, bao gồm retry:

```text
Client deadline: 1500 ms
  -> Gateway xử lý/định tuyến: một phần ngân sách
  -> Service A gọi Service B: chỉ dùng thời gian còn lại
  -> Retry (nếu có): phải nằm trong thời gian còn lại
```

Các giá trị chỉ minh họa. Không dùng retry để kéo dài vô hạn một request có deadline cố định; cần quy định khi nào trả lỗi sớm, khi nào chuyển sang xử lý bất đồng bộ có trạng thái.

## 11. Retry và idempotency sau một lỗi không rõ kết quả

Xét thao tác tạo thanh toán:

```text
1. Client gửi POST /v1/payments, request đã đến server.
2. Server tạo giao dịch thành công và lưu vào database.
3. Đường mạng bị ngắt trước khi response quay lại client.
4. Client thấy timeout, không biết thanh toán đã được tạo hay chưa.
```

Nếu client gửi lại cùng `POST` mà server không chống trùng, hệ thống có thể tạo **hai giao dịch**. Đây là vấn đề quan trọng ở ranh giới lỗi mạng: **timeout không đồng nghĩa thao tác chưa diễn ra**.

Một hợp đồng thích hợp có thể hỗ trợ `Idempotency-Key`:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.org
Authorization: Bearer <access-token>
Idempotency-Key: customer-42-order-1042-payment
Content-Type: application/json

{"orderId":"ORD-1042","amount":125000,"currency":"VND"}
```

Provider cần công bố quy tắc **phạm vi khóa, thời gian lưu, xử lý request cùng khóa nhưng payload khác, trạng thái khi hai request đến đồng thời** và cách truy vấn giao dịch cuối cùng. Header này **không tự động tạo bảo đảm idempotency chỉ vì client gửi nó**.

### 11.1. Khi nào có thể retry?

- Với **GET** được triển khai đúng ngữ nghĩa safe/idempotent, retry có thể phù hợp khi gặp lỗi tạm thời, nhưng vẫn cần giới hạn.
- Với **PUT**, **DELETE** có ngữ nghĩa idempotent theo HTTP, cần xem hành vi và hợp đồng của API cụ thể; idempotency không có nghĩa response mọi lần giống nhau.
- Với **POST** tạo dữ liệu hoặc trừ tiền, không tự retry sau timeout/response mơ hồ nếu chưa có cơ chế chống trùng và đối soát.
- Với `429`, `503` hoặc lỗi tạm thời, cân nhắc `Retry-After`, exponential backoff, jitter, giới hạn số lần và deadline.
- Với `401`, `403`, lỗi dữ liệu `4xx` cố định, retry nguyên request thường không giúp ích; cần xử lý nguyên nhân.

Một HTTP `500` sau khi server ghi transaction thành công cũng có thể là tình huống mơ hồ đối với side effect. Vì vậy, chiến lược retry phải dựa trên **ngữ nghĩa nghiệp vụ và khả năng xác định kết quả**, không chỉ dựa vào danh sách status code.

## 12. Bảo mật: mỗi tầng bảo vệ một phần khác nhau

| Tầng | Kiểm soát phù hợp | Không nên giả định |
| --- | --- | --- |
| DNS | Quản lý bản ghi, resolver tin cậy, giám sát thay đổi, DNSSEC nơi phù hợp. | Có IP đúng là đã xác thực danh tính server. |
| TCP/UDP & mạng | Firewall, network policy, hạn chế port, kết nối ra ngoài theo chính sách. | Chặn port là đủ cho phân quyền ứng dụng. |
| TLS | HTTPS, certificate/hostname validation, cấu hình TLS hiện hành, mTLS nếu cần. | TLS tự kiểm tra quyền truy cập từng tài nguyên. |
| HTTP/API | Authorization, OAuth scopes, rate limiting, schema validation, phân quyền theo tenant, audit. | Có token nghĩa là có mọi quyền nghiệp vụ. |

**Độ tin cậy và bảo mật có liên hệ:** tải vượt giới hạn hoặc kết nối mở quá lâu có thể làm cạn pool; retry thiếu giới hạn có thể tạo bão lưu lượng. Quản lý timeout, queue, connection pool và rate limit vừa giúp hiệu năng vừa giảm khả năng hệ thống bị quá tải.

Tuy TLS mã hóa nội dung trao đổi trên đoạn kết nối được bảo vệ, dữ liệu có thể được **giải mã ở nơi kết thúc TLS**, và URL/headers còn có thể đi vào access log, trace hoặc monitoring. Không đưa access token hay dữ liệu bí mật vào query; tránh log toàn bộ header `Authorization` và payload nhạy cảm.

## 13. Chẩn đoán theo tầng bằng công cụ và telemetry

Khi một API “gọi không được”, kiểm tra theo thứ tự từ **địa chỉ và kết nối** lên **HTTP và nghiệp vụ** giúp khoanh vùng nhanh.

### 13.1. Các công cụ minh họa

```bash
# Kiểm tra tên miền và địa chỉ được resolver trả về
nslookup api.example.org

# Xem quá trình kết nối, thương lượng TLS và response HTTP
curl -v https://api.example.org/health

# Đo các mốc thời gian tích lũy (môi trường Unix-like)
curl -sS -o /dev/null -w "dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" https://api.example.org/health
```

Trên Windows PowerShell, dùng `curl.exe` nếu `curl` là alias khác, và có thể thay `/dev/null` bằng `NUL` theo môi trường. Các domain trên chỉ minh họa. **Không chạy với endpoint production có side effect** khi chưa chắc method an toàn; ví dụ trên chỉ dùng GET.

Ý nghĩa các chỉ số `curl -w`:

| Chỉ số | Đo đến mốc nào kể từ khi bắt đầu request? |
| --- | --- |
| `time_namelookup` | Hoàn tất bước tra tên theo cách libcurl thực hiện. |
| `time_connect` | Kết nối đến đích/proxy ở mức transport được thiết lập. |
| `time_appconnect` | Hoàn tất handshake giao thức ứng dụng như TLS, nếu áp dụng. |
| `time_starttransfer` | Nhận byte đầu tiên của response. |
| `time_total` | Kết thúc toàn bộ việc truyền tải. |

**Các chỉ số này thường là mốc tích lũy, không phải các khoảng thời gian độc lập.** Để ước lượng riêng từng giai đoạn trên một kết nối mới, cần xem hiệu giữa các mốc thích hợp. Redirect, proxy, connection reuse, HTTP/3 và đặc điểm phiên bản libcurl có thể ảnh hưởng cách diễn giải; đối chiếu verbose log và cấu hình client.

### 13.2. Kiểm tra theo giả thuyết

1. **Không resolve được hostname:** kiểm tra URL, DNS resolver, DNS records và môi trường; đừng vội sửa controller HTTP.
2. **Có IP nhưng connect thất bại:** kiểm tra port, firewall, network route, proxy, listener, security group; chưa phải lỗi JSON.
3. **TCP connect được nhưng TLS lỗi:** kiểm tra hostname, chain, certificate validity, SNI, TLS version và trust store; không bỏ qua certificate verification.
4. **TLS thành công nhưng nhận `401/403`:** xác thực, scopes, policy và token; không chỉnh DNS để sửa lỗi quyền.
5. **Nhận `502/504`:** tìm gateway phát response, request/correlation ID, upstream health, backend timeout và trace liên tầng.
6. **Nhận `200` nhưng dữ liệu không đúng:** kiểm tra contract, tham số, nguồn dữ liệu, cache, phân quyền tenant và logic nghiệp vụ.

Để phân biệt các bước giữa proxy/gateway và backend, cần **distributed tracing** hoặc correlation ID đi xuyên request, logs có timestamp và metrics của từng chặng. Một kết quả `ping` có thể hữu ích với ICMP ở một số mạng, nhưng **không xác nhận** cổng TCP 443, TLS hoặc HTTP endpoint hoạt động.

### 13.3. Các câu hỏi cần ghi trong incident

| Câu hỏi | Dữ liệu cần tìm |
| --- | --- |
| Client gọi chính xác URL, method, port nào? | Request metadata đã che secret; môi trường và phiên bản client. |
| Request dừng ở giai đoạn nào? | DNS/TCP/TLS/HTTP timings, loại exception, HTTP status nếu có. |
| Có proxy/gateway hoặc fallback HTTP/3 không? | Topology, access log, ALPN/connection diagnostics. |
| Server có nhận request chưa? | Correlation ID, trace, request log, idempotency key. |
| Có side effect đã hoàn tất không? | Bản ghi giao dịch, business operation ID, kết quả đối soát. |
| Vấn đề có lặp lại và theo vùng không? | DNS resolver, IP đích, tỷ lệ lỗi, p95/p99 latency, connection pool. |

Đừng ghi toàn bộ payload hoặc token vào log chỉ để debug. Sử dụng ID có thể đối chiếu và che/mã hóa dữ liệu nhạy cảm theo chính sách.

## 14. Tình huống tích hợp: tra cứu thành công nhưng tạo đơn bị timeout

Một client quan sát:

- `GET /v1/products/SKU-1042` trả `200` nhanh.
- `POST /v1/orders` đôi khi timeout sau 8 giây.
- Có trường hợp người dùng bấm lại và thấy hai đơn được tạo.

Diễn giải theo tầng:

**Bước 1 — Không kết luận lỗi DNS ngay:** GET cùng host thành công chứng minh một số request có thể đến server, nhưng không bảo đảm mọi kết nối hoặc mọi đường đi đều tốt. Xem lỗi POST xảy ra khi DNS, connect, TLS, gửi body hay chờ response.

**Bước 2 — Đo thời gian xử lý:** nếu TTFB cao và log server cho thấy request đã đến, xem các phụ thuộc như giữ hàng, thanh toán, DB lock hoặc queue. Việc nâng connect timeout không sửa một nghiệp vụ xử lý chậm.

**Bước 3 — Xử lý sự không chắc chắn:** client timeout **không chứng minh** đơn chưa được tạo. API cần `clientOrderId` hoặc `Idempotency-Key` có cam kết server-side, endpoint tra trạng thái theo operation ID hoặc cơ chế đối soát. Client tránh bấm lại mù quáng.

**Bước 4 — Cải thiện hợp đồng:** nếu tạo đơn thực sự lâu, cân nhắc thiết kế xử lý bất đồng bộ:

```http
POST /v1/order-requests HTTP/1.1
Host: orders.example.org
Idempotency-Key: order-request-1042
Content-Type: application/json

{"externalOrderId":"EXT-1042","items":[{"sku":"SKU-1042","quantity":2}]}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/order-requests/REQ-1042
Content-Type: application/json

{"requestId":"REQ-1042","status":"accepted"}
```

Client có thể gọi `GET /v1/order-requests/REQ-1042` để biết `processing/completed/failed` theo contract. Mã `202` chỉ thể hiện request được chấp nhận để xử lý, **chưa có nghĩa đơn đã tạo thành công**. Provider vẫn phải bảo đảm ghi nhận yêu cầu bền vững và có cơ chế công bố job tin cậy.

Tình huống này minh họa lý do thiết kế API cần xét **cả tầng giao thức mạng lẫn ngữ nghĩa nghiệp vụ**: nâng timeout có thể giảm lỗi nhìn thấy trong một số lần gọi, nhưng không tự giải quyết tạo trùng hoặc quá tải.

## 15. Checklist thiết kế API theo vòng đời request–response

Trước khi công bố một API tích hợp, nên xác định:

1. **Đích truy cập:** hostname, port, HTTPS requirement, base URL cho từng môi trường; DNS/proxy ảnh hưởng như thế nào.
2. **Trust boundary:** nơi TLS kết thúc, cách client kiểm tra certificate, xác thực/ủy quyền nào áp dụng giữa các chặng.
3. **Protocol:** hỗ trợ HTTP/1.1, HTTP/2 hay HTTP/3; có yêu cầu tương thích đặc biệt với gateway/client không.
4. **Ngân sách thời gian:** connect, TLS, read, overall deadline; hành vi khi client ngắt giữa chừng.
5. **Mã lỗi:** phân biệt lỗi không có HTTP response với HTTP 4xx/5xx; mô tả JSON lỗi ổn định nếu có response.
6. **Retry:** tình huống được thử lại, idempotency key hoặc operation ID, `Retry-After`, giới hạn và backoff.
7. **Hiệu năng:** connection pooling, tái sử dụng kết nối, HTTP multiplexing, cache, p95/p99, tải đồng thời.
8. **Quan sát:** correlation ID, logs không lộ secret, metrics theo tầng, trace xuyên gateway và backend.
9. **Tương thích:** thay domain, port, TLS configuration, proxy hay HTTP version có ảnh hưởng consumer nào; quy trình chuyển đổi và kiểm thử liên thông.

Một hợp đồng API tốt không bắt consumer tự biết cụ thể mọi TCP packet. Nó **công bố những yêu cầu và hành vi mà consumer có thể dựa vào**, đặc biệt là timeout, lỗi, quyền truy cập và cách xác minh kết quả khi mạng không ổn định.

## 16. Bài tập tự kiểm tra

**Bài 1.** Client gọi `https://api.example.org/orders` và gặp `Could not resolve host`. Đã có HTTP `404` chưa? Nên kiểm tra tầng nào trước?

**Bài 2.** Client kết nối TCP đến port 443 thành công nhưng báo `certificate verify failed: hostname mismatch`. Vì sao việc đổi HTTP method từ GET sang POST không giải quyết lỗi?

**Bài 3.** Gateway trả `504 Gateway Timeout` trong khi backend có thể vẫn đang xử lý. `504` khác gì lỗi read timeout của client mà không có response?

**Bài 4.** Một lập trình viên viết: “HTTPS luôn đi qua TCP nên mọi API có HTTPS đều thực hiện TCP three-way handshake.” Nhận định này đúng hoàn toàn không? Nêu ngoại lệ.

**Bài 5.** `POST /payments` timeout sau khi gửi body. Client có thể tự động retry ngay 5 lần không? Phải bổ sung gì ở hợp đồng để retry an toàn?

**Bài 6.** Thời gian đo bởi libcurl: `time_namelookup=0.020`, `time_connect=0.060`, `time_appconnect=0.110`, `time_starttransfer=0.280`, `time_total=0.300` giây. Có thể cộng tất cả thành 0.770 giây không? Hãy ước lượng thời gian giữa connect và TLS hoàn tất trong ví dụ đơn giản.

<details>
<summary>Đáp án tham khảo</summary>

1. Chưa. DNS không resolve được nên client chưa có HTTP response. Kiểm tra hostname, resolver và cấu hình DNS.
2. TLS handshake/kiểm tra danh tính host thất bại trước khi gửi HTTP request. Cần sửa hostname/certificate trust hoặc cấu hình TLS; đổi method không thay đổi lỗi.
3. `504` là **HTTP response** do gateway phát khi upstream không kịp đáp ứng. Read timeout của client có thể xảy ra mà không nhận được bất kỳ HTTP status nào, và cũng không xác định chắc server đã xử lý hay chưa.
4. Không. HTTPS với HTTP/1.1 hoặc HTTP/2 thường dùng TLS trên TCP; **HTTP/3 dùng QUIC trên UDP** với TLS 1.3 tích hợp trong QUIC.
5. Không nên retry mù quáng vì payment có thể đã được ghi. Cần idempotency key được server thực thi với phạm vi/TTL rõ, mã giao dịch để tra cứu hoặc đối soát, và retry theo deadline/backoff.
6. Không, các mốc là **tích lũy**. Tổng thời gian là `0.300` giây. Trong ví dụ kết nối mới, khoảng từ kết nối transport xong đến TLS xong xấp xỉ `0.110 - 0.060 = 0.050` giây; cần xem thêm cấu hình và tính chất đo thực tế.

</details>

## 17. Tài liệu chuẩn và điểm ghi nhớ

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034): cách tổ chức và phân giải tên trong DNS.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): định dạng bản ghi và giao thức DNS.
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): kết nối, độ tin cậy và cơ chế TCP.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshake và bảo vệ phiên truyền.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): kiểm tra danh tính dịch vụ trong TLS.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, status code, HTTPS, cache và ngữ nghĩa HTTP.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): các phiên bản HTTP liên quan.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) và [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001): transport và TLS cho HTTP/3.

**Ghi nhớ:** DNS giúp xác định địa chỉ, TCP (hoặc QUIC cho HTTP/3) vận chuyển dữ liệu, TLS bảo vệ kết nối, còn HTTP mang hợp đồng request–response. Khi một lời gọi lỗi, hãy xác định **giai đoạn hỏng**, **client đã nhận response hay chưa** và **server có thể đã thực hiện side effect không** trước khi chọn retry hoặc sửa cấu hình.
