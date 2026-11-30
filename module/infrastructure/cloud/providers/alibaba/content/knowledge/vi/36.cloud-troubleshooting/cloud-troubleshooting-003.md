# Lỗi DNS hoặc TLS trên đường truy cập ứng dụng

> **Chương:** Khắc phục sự cố  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Spring Boot, ECS/ACK, VPC, OSS, RDS, container và các dịch vụ Alibaba Cloud. Trọng tâm bài học là truy tìm nguyên nhân truy cập thất bại trên đường DNS → kết nối mạng → TLS → HTTP, đồng thời bảo đảm an toàn, tính sẵn có, khả năng quan sát và chi phí xử lý sự cố hợp lý.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi **phân giải tên miền**, **TCP/network**, **TLS handshake/chứng chỉ**, **HTTP routing** và **backend application**.
2. Vẽ đường truy cập thực từ client qua DNS, CDN/WAF, ALB/SLB, ECS/ACK đến ứng dụng; nhận ra mỗi chặng có thể có tên miền và phiên TLS riêng.
3. Dùng các lệnh **dig, nslookup, Resolve-DnsName, curl, OpenSSL và kubectl** ở chế độ đọc/kiểm tra phù hợp để thu thập bằng chứng.
4. Chẩn đoán bản ghi **A/AAAA/CNAME/NS/TXT**, delegation, TTL, negative cache, DNSSEC, split-horizon DNS và Private Zone của Alibaba Cloud.
5. Kiểm tra **certificate SAN, hiệu lực, chain, SNI, TLS version/cipher, HTTP Host** và hiểu tại sao dùng IP thay domain làm sai kết quả.
6. Xác định certificate được trình bày bởi **ALB**, **CDN/WAF edge** hay **ECS/Nginx origin**, tránh sửa nhầm tầng.
7. Chẩn đoán lỗi **502/503/504**, HTTPS redirect loop, origin fetch HTTPS, mTLS và Java `SSLHandshakeException`.
8. Đưa ra quy trình giảm thiểu an toàn, xác nhận lại sau thay đổi, lưu bằng chứng và phòng ngừa tái diễn.
9. Thực hiện một bài lab không đụng vào domain/bucket/production của người khác.

**Tình huống xuyên suốt:** API đặt hàng `api.shop.example.com` được phục vụ từ ứng dụng Spring Boot trên ACK hoặc ECS, phía trước có ALB; có thể bật CDN/WAF cho website. Một buổi sáng, khách báo lúc không tìm thấy máy chủ, lúc nhận cảnh báo chứng chỉ, lúc trả 502. Các lỗi có vẻ giống nhau từ phía người dùng nhưng **đòi hỏi cách chẩn đoán khác nhau**. Bài học hướng dẫn xác định chặng hỏng trước khi thay cấu hình.

> **Lưu ý an toàn:** Tất cả host `example.com` và IP `203.0.113.10`, `198.51.100.20` trong ví dụ đều là tên/địa chỉ dành cho tài liệu. Chỉ thay bằng domain/IP của **hệ thống bạn được phép kiểm tra**. Các lệnh kiểm tra là ví dụ quan sát; không được vô hiệu hóa xác minh TLS, quét diện rộng hoặc thay DNS production chỉ để “thử cho biết”.

## 2. Mô hình đường truy cập: đừng gộp mọi lỗi thành “mạng”

Một request HTTPS thường phải đi qua nhiều giai đoạn:

~~~mermaid
flowchart LR
    U["Browser / Mobile / Java Client"] --> R["Recursive DNS Resolver"]
    R --> NS["Authoritative DNS / Alibaba Cloud DNS"]
    U --> EDGE["CDN / WAF / ESA (nếu có)"]
    EDGE --> ALB["ALB / NLB / Gateway"]
    ALB --> APP["ECS / ACK Spring Boot"]
    APP --> DB["RDS / Tair / OSS"]
    U -. "Không có edge: trực tiếp" .-> ALB
    APP --> PRIV["Private Zone / internal DNS"]
    PRIV --> DB
~~~

**Bốn giai đoạn bắt buộc phân biệt:**

| Giai đoạn | Điều phải thành công | Dấu hiệu nếu thất bại |
| --- | --- | --- |
| **DNS** | Resolver trả kết quả phù hợp cho hostname và record type | `NXDOMAIN`, `SERVFAIL`, `Could not resolve host` |
| **IP/TCP** | Client nối được đến IP và cổng cần thiết | Connection timed out, refused, no route |
| **TLS** | Hai bên thỏa thuận phiên bản/cipher, server trình chứng chỉ hợp lệ, client xác minh thành công | `certificate verify failed`, `ERR_CERT_COMMON_NAME_INVALID`, handshake alert |
| **HTTP/app** | Request có Host/path đúng, được route tới backend khỏe và trả response phù hợp | 301/302 sai, 403, 404, 502, 503, 504, 500 |

**HTTP 502 nghĩa là đã có một tầng HTTP trả lời** (ví dụ CDN hoặc ALB). Trong tình huống đó DNS/TCP/TLS của chặng **client → tầng trả 502** thường đã hoạt động. Sự cố có thể nằm ở **chặng tầng đó → origin/backend**, chứ không nhất thiết DNS public hỏng.

**HTTPS timeout không luôn là “SSL lỗi”.** Nếu TCP handshake chưa thiết lập thì chưa có TLS handshake để phân tích; trước hết kiểm tra DNS, route, listener, Security Group, firewall, NACL và đường mạng.

### 2.1. Một yêu cầu có thể có nhiều phiên TLS

Ví dụ website bật CDN với HTTPS origin fetch:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant DNS as DNS
    participant E as CDN/WAF Edge
    participant ALB as ALB HTTPS Listener
    participant O as Spring Boot Origin
    C->>DNS: Query api.shop.example.com
    DNS-->>C: CNAME / IP edge
    C->>E: TLS #1, SNI=api.shop.example.com
    E-->>C: Edge certificate
    E->>ALB: TLS #2, origin SNI phù hợp
    ALB-->>E: ALB certificate
    ALB->>O: HTTP hoặc HTTPS tùy backend
    O-->>ALB: HTTP response
    ALB-->>E: Response
    E-->>C: Response
~~~

Nếu **edge certificate** đã hết hạn, browser báo lỗi trước khi đến ALB. Nếu **origin certificate** không khớp SNI, người dùng có thể nhận 502 từ CDN dù browser thấy **certificate edge vẫn hợp lệ**. Nếu ALB dùng HTTP đến backend, sẽ **không có TLS giữa ALB và app**; muốn end-to-end encryption phải cấu hình đúng từng chặng và đánh giá giới hạn sản phẩm.

## 3. Triage ban đầu: thu thập bằng chứng rồi mới sửa

Khi có incident, cần ghi **thời điểm, triệu chứng và phạm vi**, không thử nhiều thay đổi đồng thời.

| Câu hỏi | Ý nghĩa chẩn đoán |
| --- | --- |
| Ai lỗi? | Tất cả người dùng hay chỉ một ISP, region, VPC, thiết bị hoặc Java client? |
| Lỗi bắt đầu khi nào? | Sau chỉnh DNS/NS, cấp chứng chỉ, deploy ALB, bật CDN, cập nhật WAF hay sau renew? |
| Chính xác thông báo gì? | `NXDOMAIN` khác `ERR_CERT_DATE_INVALID`, `502` khác `Connection refused` |
| Domain nào? | `api.example.com`, `www.example.com` hay hostname nội bộ? |
| Lớp truy cập nào đang trả lời? | Edge CDN/WAF, ALB, ECS/Nginx, Ingress, Spring Boot |
| Dữ liệu log có correlation không? | Request ID, trace ID, timestamp UTC, edge/ALB/backend status |
| Có thể tái hiện từ đâu? | Client ngoài Internet, một ECS trong VPC, ACK Pod, máy trực |
| Hành động gần nhất? | ActionTrail, pipeline deploy, DNS modification, certificate binding |

**Mục tiêu 5–10 phút đầu:** phân loại **DNS / TCP / TLS / HTTP / backend**, xác định **blast radius** và **thay đổi gần nhất**. Đây là mục tiêu vận hành đề xuất, không phải cam kết thời gian xử lý.

### 3.1. Ma trận triệu chứng nhanh

| Triệu chứng | Nghi phạm đầu tiên | Kiểm tra mở đầu |
| --- | --- | --- |
| `Could not resolve host` | DNS, resolver, record, Private Zone | `dig A/AAAA/CNAME` hoặc `Resolve-DnsName` |
| `NXDOMAIN` | Không có tên tại DNS đáp ứng, delegation, negative cache | Authoritative NS, exact hostname |
| `SERVFAIL` | Resolver/upstream, DNSSEC validation, quyền/trục trặc DNS | So sánh resolver, `dig +dnssec`, authoritative |
| Resolve ra IP cũ | Resolver cache, TTL cũ, NS chưa đổi, split DNS | So authoritative với resolver đang dùng |
| `Connection timed out` | Network, firewall, listener không reachable | Test TCP 443, route, SG, NACL |
| `Connection refused` | Port không lắng nghe hoặc middlebox từ chối | Listener/backend process |
| `ERR_CERT_COMMON_NAME_INVALID` | SAN không chứa hostname, sai SNI/cert tầng edge | `openssl s_client -servername` |
| `ERR_CERT_DATE_INVALID` | Expired/not-yet-valid cert hoặc clock client | NotBefore/NotAfter + thời gian UTC |
| `unable to get local issuer certificate` | Missing intermediate/CA trust khác nhau | `-showcerts`, chain và trust store |
| `handshake failure` | TLS protocol/cipher, mTLS, SNI, key/cert, policy | OpenSSL/curl và TLS security policy |
| HTTP `502` | Lỗi edge→origin hoặc ALB→backend | Layer trả 502 + access/upstream logs |
| HTTP `503` | Không có backend khỏe, bảo trì/quota hoặc upstream unavailable | ALB server group, health checks |
| HTTP `504` | Upstream timeout | Backend response time và timeout chain |
| `ERR_TOO_MANY_REDIRECTS` | Redirect loop giữa edge, ALB và origin | Chuỗi `Location`, X-Forwarded-Proto |
| Chỉ lỗi từ Java | JVM truststore, SNI/TLS policy, proxy | Java exception và so sánh curl từ cùng host |

Các mã HTTP có thể được tạo bởi app hoặc một tầng proxy. Luôn xác định **server nào phát sinh status**, đừng mặc định mọi 502 đều do ALB.

## 4. DNS cơ bản đủ để khắc phục sự cố

### 4.1. Những record cần biết

| Record | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **A** | Hostname → địa chỉ IPv4 | `api.example.com → 203.0.113.10` |
| **AAAA** | Hostname → địa chỉ IPv6 | `api.example.com → 2001:db8::10` |
| **CNAME** | Hostname là alias đến canonical name khác | `www.example.com → customer-cdn.example.net` |
| **NS** | Nameserver có thẩm quyền cho zone/delegation | `example.com → ns1...` |
| **SOA** | Metadata zone, liên quan negative caching | Serial và trường TTL liên quan |
| **TXT** | Xác minh domain, SPF, một số thử thách chứng chỉ | `_acme-challenge.example.com TXT ...` |
| **CAA** | Chính sách CA được phép phát hành chứng chỉ | `example.com CAA ...` |
| **DS / DNSKEY** | Chuỗi xác thực DNSSEC | Dùng kiểm tra chain-of-trust |

**CNAME không được đồng thời có A/AAAA hay những record khác cùng owner name** theo nguyên tắc DNS; có các biến thể ALIAS/ANAME ở một số nhà cung cấp, nhưng không được suy rằng Alibaba Cloud DNS có cú pháp giống mọi provider. Đặc biệt với zone apex (`example.com`), cần kiểm tra khả năng record của đúng sản phẩm trước khi dùng CNAME.

### 4.2. Ba tầng dữ liệu DNS hay bị nhầm

1. **Registrar/registry delegation:** Domain đang trỏ tới NS nào? Có vừa đổi DNS provider không?
2. **Authoritative zone:** DNS provider thực sự có bản ghi gì và routing line nào đang áp dụng?
3. **Recursive resolver/client cache:** Máy người dùng hiện nhận dữ liệu gì, TTL còn lại và có DNS nội bộ/DoH/hosts file không?

Nếu authoritative record đã đúng nhưng một số resolver vẫn cũ, chưa chắc Alibaba Cloud DNS bị lỗi: recursive resolver lưu kết quả theo **TTL của bản cũ**. Nếu authoritative bản thân không có record đúng, **chờ cache không giải quyết được cấu hình sai**.

**“DNS propagation” không phải một công tắc toàn cầu.** Kết quả có thể khác giữa ISP, mạng doanh nghiệp, các recursive resolver và bộ nhớ cache của trình duyệt/hệ điều hành. Khi đổi NS/delegation, cache ở các lớp cha và registrar có thể tồn tại lâu hơn thay đổi một record A.

### 4.3. Phân biệt NXDOMAIN, NODATA và SERVFAIL

- **NXDOMAIN:** tên được truy vấn không tồn tại theo câu trả lời DNS hiện hành.
- **NOERROR nhưng không có answer thuộc type yêu cầu:** tên có thể tồn tại nhưng **không có A**, dù có AAAA/TXT hoặc bản ghi loại khác. Không gọi đây là NXDOMAIN.
- **SERVFAIL:** resolver không hoàn thành việc phân giải; có thể do DNSSEC validation, upstream hoặc lỗi tạm. Không mặc định là hostname không tồn tại.
- **REFUSED:** server không chấp nhận truy vấn theo chính sách; thử đúng DNS server/zone trước khi nghi ngờ tên bị xóa.

**DNSSEC** cần chuỗi chữ ký hợp lệ. DS ở registrar không khớp DNSKEY của authoritative zone có thể gây SERVFAIL tại validating resolver ngay cả khi authoritative trả record nhìn có vẻ đúng.

## 5. Quy trình kiểm tra DNS public bằng lệnh read-only

Thực hiện trên máy Linux/macOS có `dig` hoặc một máy ECS được phép kiểm tra. Những lệnh này chỉ truy vấn DNS; tránh chạy trong vòng lặp dày đặc vào production.

### 5.1. Kiểm tra A, AAAA, CNAME và NS

~~~bash
# Thay bằng domain thuộc hệ thống được phép kiểm tra.
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Xác định authoritative nameservers của zone cha.
dig example.com NS
dig +trace api.example.com A
~~~

**Cách đọc:**

 - `status: NOERROR` kèm `ANSWER SECTION` phù hợp: có record, nhưng chưa chứng minh IP/backend truy cập được.
- `status: NXDOMAIN`: tra lại **exact FQDN**, delegation, Private Zone và cache âm.
- `+trace`: xem đường delegation khi có thể; một số mạng/firewall chặn truy vấn cần thiết, kết quả có thể thiếu.
- **A và AAAA cùng tồn tại**: một nhóm client có thể chọn IPv6, nhóm khác IPv4. Phải kiểm tra cả hai.

### 5.2. So sánh authoritative với recursive

~~~bash
# Ví dụ public recursive resolver; chỉ dùng nếu chính sách mạng cho phép.
dig @1.1.1.1 api.example.com A
dig @8.8.8.8 api.example.com A

# Sau khi xác minh đúng NS có thẩm quyền qua delegation:
dig @ns1.example-dns.net api.example.com A
~~~

**`ns1.example-dns.net` chỉ là placeholder**. Dùng tên authoritative **thực tế** tra được từ zone/registrar, không nhập một NS tùy ý rồi coi kết quả đó đại diện cho Alibaba Cloud DNS. Với geolocation/line-based routing, các DNS server hoặc requester có thể nhận answer khác có chủ đích; phải so với **chính sách routing thực tế**.

### 5.3. Kiểm tra record mục tiêu và cache

~~~bash
# Kiểm tra kết quả CNAME và các cấp alias:
dig www.example.com CNAME
dig www.example.com A

# Kiểm tra TXT cho thao tác xác minh domain/chứng chỉ:
dig _acme-challenge.example.com TXT

# Kiểm tra TTL còn lại của response từ resolver:
dig api.example.com A +noall +answer
~~~

TTL hiển thị trong answer từ recursive resolver là **thời gian còn lại theo góc nhìn của resolver đó**, không phải chắc chắn giá trị TTL mới được cấu hình tại authoritative. Với **negative caching**, tên vừa được tạo có thể vẫn bị một resolver coi là không tồn tại cho đến khi negative cache hết hạn.

### 5.4. Công cụ Windows

~~~powershell
# PowerShell có Resolve-DnsName trên Windows tương thích.
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Resolve-DnsName example.com -Type NS

# Kiểm tra kết nối cổng TCP, không kiểm chứng TLS certificate.
Test-NetConnection api.example.com -Port 443

# Dùng nslookup nếu không có dig.
nslookup -type=CNAME www.example.com
~~~

Kết quả `TcpTestSucceeded: True` chỉ cho biết có thể mở kết nối TCP; **chưa chứng minh TLS hoặc HTTP hoạt động**. Không gọi PowerShell alias `curl` mà không xác định phiên bản: trên Windows PowerShell cũ, `curl` có thể là alias cho `Invoke-WebRequest`; dùng `curl.exe` nếu có bản curl thực.

## 6. Alibaba Cloud DNS public: nguyên nhân thường gặp

Theo tài liệu Alibaba Cloud DNS năm 2026, các nhóm lỗi nổi bật:

1. **Domain expired/suspended:** registrar chặn hoạt động hoặc domain hết hạn.
2. **Sai NS delegation:** console Alibaba Cloud DNS có record nhưng registrar vẫn chỉ tới provider khác.
3. **Thay NS chưa hoàn tất:** nhà cung cấp cũ và mới chưa đồng bộ record; người dùng nhận kết quả khác.
4. **Sai subdomain/delegation:** `shop.example.com` có NS riêng nên không dùng record của parent zone.
5. **Không có default DNS line:** một số requester không khớp line cụ thể và thiếu fallback.
6. **Record conflict:** CNAME xung đột với A/AAAA hoặc nhiều record sai host.
7. **TTL/cache cũ:** authoritative mới đúng nhưng recursive chưa hết TTL từ trước.
8. **CNAME đích sai hoặc không tồn tại:** alias tới endpoint CDN/ALB đã đổi, disable hoặc xóa.
9. **DNSSEC chain lỗi:** trả SERVFAIL ở resolver xác minh, người khác có thể thấy record.
10. **IPv6 AAAA lỗi:** máy IPv4 hoạt động nhưng client ưu tiên IPv6 kết nối hỏng.

### 6.1. Phân biệt đổi record và đổi DNS provider

**Đổi record A/CNAME:** cần xác nhận authoritative zone đúng, sau đó theo dõi các resolver cache dựa trên TTL trước thay đổi.

**Đổi NS provider:** phải cấu hình record tương thích trên **cả provider cũ và mới** trong giai đoạn chuyển, kiểm tra email MX/TXT, CAA, DNSSEC, CDN CNAME và các subdomain delegation. Tài liệu Alibaba Cloud cho biết thay NS có thể mất đến khoảng **48 giờ** tùy chuỗi cache/delegation; không mặc định mọi client sẽ cập nhật ngay.

### 6.2. Quy trình xử lý record không có hiệu lực

~~~text
Người dùng nhận IP sai/không có record
   ↓
Kiểm tra registrar NS có trỏ đúng nơi quản lý?
   ├─ Không → sửa delegation theo change plan, đồng bộ cả 2 DNS provider
   └─ Có
       ↓
Kiểm tra authoritative answer theo đúng FQDN/record type/routing line
       ├─ Sai → sửa record/chính sách authoritative có phê duyệt
       └─ Đúng
           ↓
So sánh recursive tại khu vực lỗi, TTL và cache âm
           ├─ Cache cũ → theo dõi TTL, không sửa liên tục
           └─ Vẫn lỗi → DNSSEC, ISP, private resolver, DoH, hosts file
~~~

**Đừng xóa record cũ rồi tạo lại nhiều lần khi chưa phân biệt authoritative và cache.** Việc này tạo thêm thay đổi, khó rollback và làm tăng thời gian xác định nguyên nhân.

## 7. Private Zone và split-horizon DNS trong VPC

Một hệ thống chạy trên ECS/ACK có thể dùng **Alibaba Cloud DNS Private Zone** cho hostname nội bộ. Tên giống nhau có thể cho kết quả khác giữa Internet và VPC:

~~~text
Internet:
  db.example.com → public DNS answer hoặc không tồn tại

ECS trong VPC được gắn Private Zone:
  db.example.com → 10.30.2.15

ECS trong VPC khác chưa liên kết zone:
  db.example.com → public answer, NXDOMAIN hoặc DNS forwarding path khác
~~~

Đây là **split-horizon DNS** có chủ đích, không tự động là lỗi. Tuy nhiên nếu Private Zone không có record hoặc gắn **effective scope** sai, ứng dụng trong VPC có thể không phân giải được dù máy bên ngoài nhìn thấy bản public đúng.

### 7.1. Những điều cần kiểm tra

- Zone đã được tạo trong **đúng account và region/scope** chưa?
- VPC đang chạy ECS/ACK có nằm trong **Effective Scope** của zone không?
- Có record đúng **type, hostname, private IP** hay không?
- Có **private/public zone trùng tên** và private zone đang che các record public không?
- Hệ thống dùng DNS resolver mặc định VPC, custom recursive resolver, CoreDNS hay DNS forwarder?
- Query có bị chặn bởi network ACL/security appliance hay quy tắc forwarding tới IDC không?
- Khi kết nối hybrid, on-prem DNS có forwarding rule đúng tới Alibaba Cloud private DNS không?

Tài liệu Private Zone ghi rằng **record private có thể ghi đè public trong scope** và **gắn zone nhưng không có record** có thể khiến truy vấn từ VPC thất bại, tùy cấu hình recursive fallback. Do đó không lấy kết quả `dig` trên laptop Internet để kết luận về DNS mà ACK Pod đang dùng.

### 7.2. Kiểm tra từ đúng nguồn xảy ra lỗi

~~~bash
# Chạy bên trong ECS được cấp quyền tại VPC xảy ra lỗi.
getent hosts db.example.com
dig db.example.com A

# Kiểm tra resolver hệ thống; không in thông tin nhạy cảm ra kênh công cộng.
cat /etc/resolv.conf
~~~

Trên Kubernetes, file `/etc/resolv.conf` của Pod thường trỏ tới **cluster DNS (CoreDNS)**. DNS policy, search domains, `ndots` và custom DNSConfig cũng ảnh hưởng kết quả; không đồng nhất hostname đủ FQDN với short name của Service.

~~~bash
# Chỉ dùng namespace/Pod test mà bạn được phép truy cập.
kubectl -n shop-dev exec deploy/shop-api -- cat /etc/resolv.conf

# Nếu image có công cụ DNS:
kubectl -n shop-dev exec deploy/shop-api -- nslookup db.example.com
~~~

**Chú ý:** image container có thể không cài `nslookup`, `dig` hoặc shell; việc lệnh thiếu binary **không chứng minh DNS lỗi**. Không thêm quyền đặc biệt hoặc cài tiện ích trực tiếp vào production container nếu chưa duyệt; dùng Pod debug đã được cấp quyền và dữ liệu thử.

## 8. Tách lỗi TCP/network khỏi DNS và TLS

Sau khi DNS cho IP, ứng dụng phải kết nối đúng **đích và cổng**.

### 8.1. Kiểm tra TCP 443

~~~bash
# Kiểm tra endpoint HTTPS, không gửi payload nghiệp vụ.
curl -v --connect-timeout 5 --max-time 15 \
  -o /dev/null https://api.example.com/health

# Với một công cụ thường có trên Linux:
nc -vz -w 5 api.example.com 443
~~~

`curl -v` hiển thị địa chỉ IP kết nối, ALPN/TLS và HTTP; có thể in URL, headers, cookie nếu có. Chỉ dùng endpoint test và **không đưa Authorization token hoặc PII vào lệnh/log**. `nc` không phải máy nào cũng được cài; trên Windows dùng `Test-NetConnection`.

### 8.2. Những lớp mạng cần rà soát trên Alibaba Cloud

| Lớp | Lỗi điển hình |
| --- | --- |
| Public domain → endpoint | Trỏ nhầm EIP, instance đã xóa, CNAME cũ |
| EIP/NAT/network path | Không có route/Internet exposure đúng; NAT dùng cho outbound không tự cung cấp inbound |
| ALB/NLB listener | Chưa có listener `443` hoặc protocol sai |
| ECS Security Group | Chặn port backend từ đúng nguồn ALB |
| VPC route/NACL | Chặn đường tới ECS/ACK hoặc response traffic |
| ACK Service/Ingress | Service targetPort sai, endpoints trống hoặc Ingress controller lỗi |
| App process | Spring Boot không bind đúng address/port, crash hoặc không Ready |
| Proxy/enterprise egress | Firewall outbound, HTTP proxy, TLS inspection ảnh hưởng client |

**Phân loại lỗi:** DNS trả IP đúng nhưng TCP 443 timeout → xử lý network/listener trước. TCP mở được nhưng OpenSSL handshake fail → đi vào TLS. TLS thành công nhưng HTTP 502 → kiểm tra proxy/backend/health check.

**Ping không phải phép thử cổng HTTPS.** ICMP bị chặn không chứng minh TCP 443 hỏng; ngược lại ping thành công không bảo đảm listener 443 hoạt động.

## 9. TLS căn bản: biết đang kiểm tra điều gì

Một TLS handshake thường gồm:

1. Client gửi **ClientHello** với phiên bản/cipher/ALPN và thường có **SNI hostname**.
2. Server chọn protocol/cipher, trình **certificate chain**, chứng minh sở hữu private key và hoàn tất các bước theo TLS version.
3. Client xác minh **hostname trong SAN**, thời hạn chứng chỉ, chain tới trust anchor, chính sách CA/trust, và các yêu cầu bảo mật khác.
4. Nếu có **mTLS**, server còn yêu cầu và xác minh certificate của client.
5. Khi kênh TLS thành công, tầng HTTP mới gửi **Host/:authority, path, headers và body**.

**SNI khác Host header:**

- **SNI** thuộc TLS; giúp phía nhận chọn **certificate** và virtual server trong handshake.
- **HTTP Host** (HTTP/1.1) hoặc **:authority** (HTTP/2) dùng để định tuyến request khi TLS đã thiết lập.
- Có thể cùng là `api.example.com`, nhưng hai giá trị **không tự đồng nhất**.
- Kết nối đến một **IP** không kèm hostname/SNI đúng có thể nhận **default certificate**, gây chẩn đoán sai.

### 9.1. Phân biệt cert name, validity và chain

| Thành phần | Câu hỏi xác minh |
| --- | --- |
| **SAN (Subject Alternative Name)** | Host người dùng truy cập có trong SAN/wildcard hợp lệ không? |
| **NotBefore / NotAfter** | Chứng chỉ đã có hiệu lực và chưa hết hạn tại UTC client/server? |
| **Intermediate chain** | Server đã gửi đủ intermediate mà client cần để xây trust path? |
| **Root CA trust** | Client/JVM/OS có tin CA gốc hoặc CA nội bộ? |
| **Private key match** | Chứng chỉ triển khai có khớp khóa riêng được dùng? |
| **TLS version/cipher** | Client và server có bộ giao thức chung được phép? |
| **SNI** | Client/edge/origin có gửi đúng hostname để chọn cert? |
| **mTLS** | Server có yêu cầu client cert? Client có đúng cert và key? |

**Wildcard:** `*.example.com` thường bao phủ `api.example.com`, nhưng **không** tự bao phủ `example.com` hoặc `v2.api.example.com`; kiểm tra SAN thực thay vì suy diễn.

## 10. Kiểm tra TLS bằng OpenSSL và curl

### 10.1. Xem chứng chỉ thật sự được trình bày

~~~bash
# Dùng đúng hostname ở SNI và hostname verification.
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -showcerts < /dev/null
~~~

Phân tích đầu ra:

- **Server certificate/SAN**: có khớp tên người dùng truy cập?
- **Issuer/chain**: trung gian có thiếu?
- **Verification/Verify return code**: kết quả kiểm tra theo trust store của máy chạy OpenSSL.
- **Protocol / Cipher**: phiên bản TLS và cipher đã thương lượng.
- **TLS alert/handshake failure**: cần kiểm tra phiên bản, SNI, policy và mTLS.

OpenSSL có khác biệt theo phiên bản; nếu tham số `-verify_hostname` không được hỗ trợ trên môi trường cũ, **không thay bằng “bỏ xác minh và coi thành công”**. Dùng phiên bản công cụ phù hợp hoặc xác minh bằng client có trust store được quản lý.

### 10.2. Chỉ trích xuất trường chứng chỉ để xem hạn

~~~bash
# Chỉ in thông tin công khai của leaf certificate, không in private key.
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com < /dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Lệnh này hữu ích cho leaf certificate, nhưng **không tự chứng minh chain đầy đủ** vì phần `openssl x509` chỉ đọc một certificate. Muốn kiểm tra chain phải xem `s_client -showcerts` hoặc dùng công cụ đánh giá toàn bộ chuỗi.

### 10.3. Thử TLS 1.2 và TLS 1.3

~~~bash
# Kiểm thử protocol support tại endpoint được ủy quyền.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_2 < /dev/null

openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_3 < /dev/null
~~~

**Một lần test không thành công** có thể do OpenSSL build trên máy client thiếu TLS 1.3, middlebox hoặc policy endpoint, không nhất thiết server không hỗ trợ. Không bật TLS 1.0/1.1 trở lại chỉ để chữa thiết bị cũ mà chưa đánh giá chính sách bảo mật và phương án nâng cấp client.

### 10.4. Phân biệt DNS sai và TLS sai bằng `--resolve`

~~~bash
# IP TEST-NET-3 là placeholder; thay bằng một IP của endpoint được phép kiểm thử.
curl -v --connect-timeout 5 --max-time 15 \
  --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
~~~

`--resolve` buộc client kết nối tới IP cụ thể **trong lần thử đó**, nhưng vẫn dùng hostname trong URL cho **SNI/Host và kiểm tra certificate**. Nó giúp xác định DNS đang trỏ nhầm hay endpoint mới có vấn đề, đồng thời **không phải thay file hosts toàn hệ thống**.

**Giới hạn quan trọng:** Trỏ thẳng vào origin để bỏ qua CDN/WAF chỉ được làm trên **endpoint đã được owner cho phép**, vì có thể vượt cơ chế bảo vệ sản xuất và gây kết luận sai về đường đi thật. Không dùng `curl -k` / `--insecure` làm phương án khắc phục TLS production; tùy chọn đó bỏ qua xác minh và che lỗi chứng chỉ thực sự.

## 11. Certificate Management Service và ALB HTTPS listener

Trong Alibaba Cloud, **Certificate Management Service** quản lý certificate; **ALB** có HTTPS/QUIC listeners cần bind certificate phù hợp. **Chứng chỉ đã được cấp** không đồng nghĩa đã **được triển khai trên mọi listener**.

### 11.1. Checklist ALB

1. Mở **ALB Console → Instances → đúng instance → Listeners**.
2. Chọn listener HTTPS đúng **port, region, VPC và account**.
3. Kiểm tra **default server certificate** và **additional certificates** (nếu multi-domain/SNI).
4. Xác minh SAN, hiệu lực, issuer và certificate binding.
5. Kiểm tra **TLS security policy**, phiên bản TLS/cipher hỗ trợ cho client.
6. Kiểm tra nếu bật **mTLS**, client CA bundle và phạm vi edition/tính năng.
7. Kiểm tra listener forwarding rule tới **server group/backend**, health check, backend protocol và port.
8. Đối chiếu kết quả `openssl s_client` từ bên ngoài với certificate trên listener.

Theo tài liệu ALB cập nhật 2026, listener có thể gắn **default certificate** và additional certs cho nhiều hostname. ALB dùng **SNI** để chọn certificate theo hostname; **exact match** thường được ưu tiên hơn wildcard trong các điều kiện lựa chọn. Nếu client không gửi SNI hoặc dùng tên không có cert tương ứng, có thể nhận **default cert** và báo domain mismatch.

### 11.2. Vì sao “đã renew rồi” vẫn thấy chứng chỉ cũ?

- Đã gia hạn **quyền sử dụng/đặt mua**, nhưng **certificate mới chưa được CA cấp**.
- Certificate mới đã cấp nhưng **ALB listener vẫn bind certificate cũ**.
- Chỉ cập nhật ALB, còn client thực tế đi qua **CDN/WAF edge** vẫn dùng cert khác.
- Có **nhiều ALB listeners, region hoặc account**; chỉ sửa một nơi.
- Một số client vẫn kết nối tới IP/edge cũ do DNS cache.
- Có **ECS/Nginx HTTPS termination** độc lập chưa reload cấu hình.

Tài liệu Certificate Management Service nhấn mạnh: **renewal không tự đồng nghĩa phát hành/deploy certificate mới**; tự động hóa phụ thuộc tính năng managed/hosting và đích triển khai. Cần xem trạng thái **Issued, Deployed, Bound Domains** và kiểm tra **certificate mà client thật sự nhận**.

### 11.3. mTLS không phải lỗi certificate thông thường

Nếu ALB listener hỗ trợ và đã bật **mutual TLS**, server có thể yêu cầu client certificate. Client không cung cấp certificate hợp lệ có thể nhận TLS alert hoặc lỗi xác thực **dù server certificate hoàn toàn đúng**.

Cần xác minh:

- Tính năng mTLS có được bật đúng edition/listener hỗ trợ?
- CA certificate/trust policy nào ALB dùng để xác thực client?
- Client có cert + private key + chain đúng và chưa hết hạn?
- Client TLS library có gửi cert khi được yêu cầu?
- Có phân biệt certificate **phục vụ server** và certificate **phục vụ client** trong hồ sơ?

Không tắt mTLS cho toàn bộ production như cách “chữa nhanh” khi chưa có approval bảo mật.

## 12. CDN/WAF/edge: hai lớp chứng chỉ và origin fetch

Khi domain public CNAME tới **CDN hoặc WAF ở chế độ proxy**, browser không trực tiếp thương lượng TLS với ECS/ALB origin trong mọi trường hợp.

~~~mermaid
flowchart LR
    C["Browser"] -->|"DNS CNAME / TLS Client→Edge"| E["CDN/WAF Edge"]
    E -->|"Origin fetch HTTP hoặc HTTPS"| O["ALB / Nginx Origin"]
    O --> APP["Application"]
    E -->|"Edge SSL certificate"| CERT1["Certificate edge"]
    O -->|"Origin SSL certificate nếu HTTPS"| CERT2["Certificate origin"]
~~~

### 12.1. Lỗi ở edge certificate

**Triệu chứng:** Trình duyệt báo `ERR_CERT_DATE_INVALID` hoặc `ERR_CERT_COMMON_NAME_INVALID` ngay khi truy cập site, bất kể backend ứng dụng có đang khỏe hay không.

**Kiểm tra:**
1. `dig` xác định domain đi qua CNAME/edge đúng chưa.
2. `openssl s_client` đến domain public để lấy cert **edge**.
3. Trong CDN/WAF Console, xem certificate **đã gắn đúng accelerated/protected domain** chưa.
4. Kiểm tra cả apex và `www`/`api`; cert cho `www.example.com` không mặc nhiên bao phủ `example.com`.
5. Nếu đổi chứng chỉ, xác minh từ nhiều vantage point và theo dõi thời gian phân phối cấu hình.

**Sửa origin certificate đơn lẻ không chữa edge certificate hết hạn.**

### 12.2. Lỗi ở origin HTTPS

**Triệu chứng:** Browser thấy cert edge hợp lệ, nhưng CDN trả **502** hoặc origin fetch failure khi edge kết nối qua HTTPS.

**Nguyên nhân phổ biến theo tài liệu CDN:**

- Origin chỉ nghe HTTP/80, trong khi edge cố fetch HTTPS/443.
- Port origin fetch không đúng.
- Origin dùng virtual host theo **SNI**, nhưng edge gửi sai hoặc không gửi SNI.
- Origin Host khác hostname mà web server route; trả 400/404 hoặc chọn site sai.
- Origin certificate hết hạn, thiếu intermediate, self-signed không được trust hoặc không chứa hostname edge dùng để xác minh.
- Security Group/firewall chỉ cho client trực tiếp nhưng chặn IP nguồn origin fetch.
- Timeout/overload tại origin.

### 12.3. Phân biệt Origin Host và Origin SNI

| Giá trị | Tầng | Dùng làm gì? |
| --- | --- | --- |
| **Origin SNI** | TLS ClientHello từ CDN đến origin | Chọn chứng chỉ/vhost TLS |
| **Origin Host** | HTTP request từ CDN đến origin | Chọn virtual host và routing ứng dụng |
| **Origin address** | IP/DNS nơi CDN kết nối | Xác định đích TCP |
| **Origin protocol** | HTTP hay HTTPS | Xác định có TLS tại origin hay không |

Ví dụ origin thực sự phục vụ `origin.shop.example.com` với cert cho tên đó. Nếu edge gửi **SNI=api.shop.example.com** nhưng origin chỉ có cert `origin.shop.example.com`, xác minh TLS có thể thất bại. Phải **khớp SNI với SAN và virtual host** của origin; không đổi bừa Host/SNI nếu app route theo hostname khác.

### 12.4. Kiểm tra nguồn không qua edge

~~~bash
# Chỉ sử dụng khi có quyền test trực tiếp origin/IP.
curl -v --resolve origin.shop.example.com:443:198.51.100.20 \
  https://origin.shop.example.com/health
~~~

So sánh:

- **Public hostname lỗi, origin tốt:** điều tra CDN/WAF edge, CNAME, origin SNI/Host, edge→origin path.
- **Origin cũng lỗi TLS:** điều tra cert/listener/Nginx/ALB tại origin.
- **Origin TLS tốt nhưng 502 vẫn có:** xem edge source IP allowlist, Host header, backend errors hoặc timeout.

**Không công bố IP origin nhạy cảm trong ticket public.** Nếu hệ thống dùng WAF/CDN để bảo vệ production, phép thử origin phải được duyệt và không dùng để truy cập dữ liệu khách.

## 13. HTTPS termination tại ECS/Nginx hoặc ACK Ingress

Không phải ứng dụng nào cũng terminate TLS tại ALB. Một số kiến trúc dùng Nginx trên ECS hoặc ingress controller trong ACK.

### 13.1. Nginx: cấu hình tham khảo

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    # Path được quản lý bởi hệ thống cấp cert của tổ chức.
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    # Chính sách TLS phải phù hợp với tiêu chuẩn tổ chức/client.
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

**Đây chỉ là đoạn cấu hình học tập.** Chưa bao gồm đầy đủ proxy headers, bảo vệ header tin cậy, timeout, logging, security hardening và thực tế triển khai của từng phiên bản Nginx. **Private key không được đưa vào Git hoặc log**.

Khi được ủy quyền thay cert trên máy Nginx:

1. Xác minh cert và private key khớp, file fullchain có intermediate đúng.
2. Kiểm tra quyền file: web server phải đọc được cert/key, user khác không được quyền quá rộng.
3. Chạy `nginx -t` sau khi đổi cấu hình trên host được phép.
4. Chỉ reload/restart trong change window hoặc theo quy trình vận hành.
5. Test **từ bên ngoài** với đúng SNI/Host; xác minh NotAfter và SAN thực chạy.

**Đã chép PEM mới lên disk nhưng không reload Nginx** có thể khiến TLS listener tiếp tục dùng cert cũ. Nếu SSL nằm ở ALB thì **sửa Nginx origin sẽ không thay cert client nhận từ ALB**.

### 13.2. ACK Ingress và Kubernetes TLS Secret

Với ACK, controller có thể terminate TLS qua Ingress hoặc Gateway:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-api
  namespace: shop-dev
spec:
  tls:
    - hosts:
        - api.example.com
      secretName: shop-api-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-api
                port:
                  number: 8080
~~~

**Lưu ý:** Đây là ví dụ cấu trúc Kubernetes Ingress phổ biến, không cam kết mọi **ALB Ingress Controller** hay mọi lớp ACK xử lý đúng cùng annotation/TLS Secret theo cách này. Chọn ingress class/controller và cơ chế certificate binding đúng tài liệu controller cụ thể; khi ALB controller terminate TLS tại ALB, certificate có thể được quản lý qua **Certificate Management Service/ALB resource**, không đơn giản là Secret như Nginx Ingress.

Kiểm tra read-only:

~~~bash
kubectl -n shop-dev get ingress shop-api
kubectl -n shop-dev describe ingress shop-api
kubectl -n shop-dev get service shop-api
kubectl -n shop-dev get endpoints shop-api
~~~

**Không in giá trị Kubernetes TLS Secret/private key** vào log/ticket. Nếu cần xác minh certificate đã dùng, xem metadata/thumbprint phù hợp và certificate mà client nhận qua `openssl s_client`, không dump cả Secret.

## 14. Backend trả 502/503/504: DNS và TLS có thể đã qua

Tài liệu ALB 2026 hướng dẫn dùng **access logs và upstream_status** để phân biệt trạng thái backend và trạng thái ALB trả cho client.

| Mã | Ý nghĩa chung | Hướng kiểm tra |
| --- | --- | --- |
| **400** | Header/SNI/Host hoặc request không hợp lệ; có thể do origin virtual host | Host/Origin SNI, HTTP headers |
| **403** | WAF/ACL/ứng dụng từ chối; cũng có thể do backend health check bị chặn | WAF rules, SG, app auth |
| **404** | Route/path/host không khớp, health path sai | ALB rule, ingress, Spring Boot mapping |
| **502** | Proxy/ALB không nhận response hợp lệ hoặc backend tự trả 502 | Layer phát sinh, `upstream_status`, origin TLS |
| **503** | Không có backend khỏe, hết capacity hoặc maintenance | Server group, health checks, replica |
| **504** | Proxy đợi upstream quá thời hạn | App latency, DB, network, timeout |
| **500** | Backend application exception hoặc proxy tạo lỗi | Correlate request ID và application logs |

### 14.1. ALB health check không giống truy cập người dùng

ALB health check có thể dùng **protocol, port, path và Host riêng**. Một Spring Boot app trả 200 khi client gửi `Host: api.example.com` nhưng trả 404 cho health check nếu health check domain sai.

Checklist:

1. Đúng **HTTP hay HTTPS**? Đừng dùng HTTP health check với backend chỉ nhận HTTPS.
2. Đúng **backend port** và đường đi VPC/SG?
3. Đúng **health check path**, ví dụ `/actuator/health/readiness` nếu endpoint được bật?
4. Đúng **Host header/health check domain** nếu vhost routing yêu cầu?
5. Backend trả mã HTTP nào, mất bao lâu? Có quá tải?
6. Có health check từ tất cả AZ/đường ALB liên quan không?

**Không coi 401/403/404 là “healthy” chỉ để chuyển status xanh** khi ứng dụng thực sự lỗi; điều chỉnh endpoint health cho chính xác và bảo vệ phù hợp.

### 14.2. Client-facing TLS OK nhưng backend TLS fail

Nếu ALB listener HTTPS forward tới backend HTTPS, đó là **hai chặng TLS riêng**. Cần kiểm tra chính sách giữa load balancer và backend theo tính năng hiện hành: backend SSL/TLS version, port, certificate expectations và SNI/host nếu hỗ trợ. Không nhầm việc browser tin ALB cert với việc ALB có thể kết nối backend.

## 15. Lỗi redirect, HSTS và mixed content

### 15.1. Redirect loop do thiếu thông tin scheme

Một kiến trúc thường gặp:

~~~text
Browser HTTPS → CDN/ALB HTTPS termination
                       ↓
                HTTP đến Nginx/App
                       ↓
App tưởng request là HTTP, redirect sang HTTPS
                       ↓
Browser lại HTTPS → lặp
~~~

Nếu app dựa vào **X-Forwarded-Proto**, phải cấu hình đúng ở load balancer/proxy và chỉ tin những proxy được ủy quyền. Không cho client tùy ý cung cấp header này để đánh lừa scheme/security decisions.

Dùng:

~~~bash
# Chỉ kiểm tra headers/redirect công khai, tránh endpoint có dữ liệu cá nhân.
curl -sS -D - -o /dev/null --max-redirs 0 https://api.example.com/
curl -sS -L -D - -o /dev/null --max-redirs 5 https://api.example.com/
~~~

Kiểm tra từng `HTTP/1.1 301` hoặc `302` và `Location`. Lệnh `-L` có thể theo nhiều redirect; dùng `--max-redirs` để không rơi vào loop dài. Với API dùng POST, redirect có thể ảnh hưởng method/body; không thử POST thật chỉ để kiểm chứng.

**Trường hợp cụ thể ALB:** Tài liệu ALB cảnh báo cấu hình redirect HTTP→HTTPS dùng biến `port` sai có thể tạo URL `https://domain:80/`. Với HTTPS chuẩn, cấu hình redirect port phù hợp là **443**, không phải giữ 80 từ request nguồn.

### 15.2. HSTS và cache của browser

- **HSTS** khiến browser nâng HTTP thành HTTPS theo policy đã nhận trước đó, kể cả khi tester nhập `http://`.
- Browser có thể cache DNS, connection, HSTS hoặc kết quả 301; thử **client sạch/incognito** và so sánh lệnh CLI.
- HSTS **preload** là quyết định lâu dài có tác động lớn tới subdomains; không bật/chỉnh `includeSubDomains` bừa khi một số subdomain chưa có HTTPS.
- Nếu HTTPS chưa hoạt động, một domain đã được preload có thể khó dùng HTTP tạm để cứu ngay; ưu tiên sửa TLS.
- **Mixed content:** trang HTTPS nhúng HTTP script, ảnh, iframe hoặc API khiến browser chặn/cảnh báo; không phải lỗi TLS handshake của trang gốc.

### 15.3. TLS certificate hợp lệ nhưng browser vẫn “Not secure”

Ngoài cert/chain, có thể có mixed content, form đăng nhập qua HTTP, chuyển hướng về origin không an toàn hoặc nội dung từ third-party. Xem **browser developer tools → Security/Console/Network** để biết request nào bị chặn; không sửa toàn bộ cert khi chỉ một asset HTTP bị lỗi.

## 16. Java/Spring Boot: lỗi TLS từ ứng dụng gọi ra ngoài

Một hướng lỗi khác: **khách truy cập Spring Boot qua HTTPS thành công**, nhưng **Spring Boot gọi RDS/Redis/API đối tác qua TLS lại thất bại**.

### 16.1. Các ngoại lệ đáng chú ý

| Lỗi trong Java | Nghi phạm | Kiểm tra |
| --- | --- | --- |
| `UnknownHostException` | DNS resolver trong container/JVM, Private Zone, CoreDNS | Kiểm tra FQDN tại Pod và namespace |
| `ConnectException: Connection refused` | Port/service chưa lắng nghe | Endpoint/SG/listener |
| `SocketTimeoutException: connect timed out` | Route, firewall, network | Đường TCP từ nơi chạy app |
| `SSLHandshakeException: PKIX path building failed` | JVM truststore không tin CA/intermediate | Certificate chain, truststore được áp dụng |
| `CertificateExpiredException` | Server cert hết hạn hoặc clock sai | NotBefore/NotAfter và thời gian |
| `No subject alternative DNS name matching` | SAN không khớp hostname | SNI/URL, cert SAN |
| `handshake_failure` | Protocol/cipher, mTLS, client cert | TLS policy, JDK và endpoint |
| `No appropriate protocol` | Java client không hỗ trợ hoặc đã disable version yêu cầu | JDK config và TLS security policy |

**Cẩn thận:** `PKIX path building failed` có thể xảy ra ngay cả khi trình duyệt trên laptop hoạt động, vì **JVM truststore khác OS/browser trust store**, hoặc app dùng JDK/truststore tùy biến chưa cập nhật CA.

### 16.2. Quy trình điều tra Java không làm lộ secret

1. Ghi **full exception class**, thông điệp đầu tiên, source host, đích FQDN/port, JDK version, không ghi credentials.
2. Từ **chính ECS/Pod đang lỗi**, kiểm tra DNS và TCP.
3. Dùng OpenSSL/curl với đúng hostname để xác định cert/chain mà host có thể thấy.
4. Kiểm tra **JVM truststore path**, certificates đã tin, proxy/SSL inspection và Java TLS version.
5. Với private CA, nhập đúng CA vào truststore theo change control; không dùng trust-all certificate manager hoặc vô hiệu hóa hostname verification.
6. Kiểm tra mTLS nếu API đối tác yêu cầu client certificate.
7. Kiểm tra connection pooling, DNS cache của JVM và sự thay đổi endpoint nếu issue chỉ xuất hiện sau DNS cutover.
8. Kiểm thử trong dev/staging bằng chứng chỉ và đường truy cập tương đương; redeploy/restart khi thay truststore/runtime cần thiết.

**Không bật `javax.net.debug=all` lâu dài trên production**: log handshake có thể rất nhiều và tùy ngữ cảnh làm lộ metadata/chi tiết không nên công khai. Nếu được phép thu debug, dùng phạm vi hẹp, thời gian ngắn, mask/redact và retention riêng.

### 16.3. Một phép kiểm tra quan trọng: cùng vantage point

Nếu test laptop chạy `curl` thành công nhưng ACK Pod lỗi, **không** kết luận API đối tác luôn khỏe. Pod có thể:

- Dùng Private Zone/cluster DNS khác.
- Đi qua NAT/egress IP khác (đối tác có IP allowlist).
- Dùng proxy outbound/TLS inspection.
- Có JDK truststore hoặc phiên bản TLS khác.
- Bị NetworkPolicy, Security Group hoặc egress firewall chặn.

Luôn tái hiện từ **nơi chính request lỗi được thực hiện** và so với một nơi khỏe.

## 17. DNSSEC, IPv6 và những lỗi khó tái hiện

### 17.1. DNSSEC gây SERVFAIL theo vùng

Nếu DNSSEC đang bật, cần đồng bộ **DS record ở registrar** và **DNSKEY/RRSIG ở authoritative**. Khi đổi DNS provider, DS cũ có thể không khớp khóa của nhà cung cấp mới: validating resolver trả SERVFAIL, một số resolver khác vẫn phân giải được.

~~~bash
dig example.com DS +dnssec
dig example.com DNSKEY +dnssec
dig api.example.com A +dnssec
~~~

**Không tắt DNSSEC tùy tiện trên production.** Khi cần chuyển DNS provider, theo quy trình chính thức để quản lý DS và khóa; việc bật/tắt sai thứ tự có thể gây outage. Tài liệu Alibaba Cloud nhấn mạnh cần xử lý DS ở registrar theo thứ tự khi vô hiệu hóa DNSSEC.

### 17.2. IPv6 AAAA sai

- Browser/OS hiện đại có thể thử IPv6 và IPv4 theo chính sách kết nối riêng.
- A record đúng nhưng AAAA trỏ tới IP chưa có listener, security policy hoặc route có thể gây lỗi không đồng đều.
- Đo riêng IPv4/IPv6, kiểm tra **IPv6 support** của CDN/ALB và backend theo region/edition.

~~~bash
# Chỉ thử endpoint được phép, giới hạn thời gian.
curl -4 -v --connect-timeout 5 --max-time 15 https://api.example.com/health
curl -6 -v --connect-timeout 5 --max-time 15 https://api.example.com/health
~~~

`curl -6` thất bại cũng có thể do **mạng client không có IPv6**, không tự kết luận AAAA hoặc server hỏng.

### 17.3. DNS over HTTPS (DoH), VPN và file hosts

Khi chỉ một máy lỗi:

- Kiểm tra DNS resolver được hệ điều hành hoặc browser dùng.
- Browser dùng **DoH** có thể bỏ qua DNS nội bộ, gây khác biệt.
- VPN/enterprise DNS có thể trả private IP không reachable khi ở ngoài mạng.
- File hosts có thể ghim IP cũ, bỏ qua DNS thật.
- Proxy có thể tự phân giải DNS ở phía proxy, không phải ở máy client.
- Các cache TLS/HTTP/301 có thể khiến thay DNS không hiện hiệu ứng ngay.

Thử từ một client độc lập giúp khoanh vùng nhưng **không được kết luận “ISP lỗi” nếu chưa có dữ liệu từ resolver/network cùng khu vực**.

## 18. Quy trình điều tra end-to-end theo tầng

Đây là **runbook đọc/quan sát** cho một incident HTTPS. Chỉ làm hành động ghi/sửa sau change approval.

~~~mermaid
flowchart TD
    S["Nhận sự cố: domain, thời điểm, client, mã lỗi"] --> DNS{"DNS trả đúng? A/AAAA/CNAME/NS"}
    DNS -->|"Không"| D1["Kiểm tra authoritative, TTL, delegation, Private Zone, DNSSEC"]
    DNS -->|"Có"| TCP{"TCP tới endpoint:443 hoạt động?"}
    TCP -->|"Không"| N1["Route, SG, NACL, listener, public/private path"]
    TCP -->|"Có"| TLS{"TLS handshake và hostname verify PASS?"}
    TLS -->|"Không"| T1["Certificate, SAN, chain, SNI, trust, mTLS, cipher"]
    TLS -->|"Có"| HTTP{"HTTP status/redirect đúng?"}
    HTTP -->|"Không"| H1["Edge→origin, ALB health, Host, backend, timeout, app"]
    HTTP -->|"Có"| OK["Kiểm tra nghiệp vụ, monitor nhiều vantage point"]
    D1 --> V["Thay đổi có phê duyệt, xác minh lại"]
    N1 --> V
    T1 --> V
    H1 --> V
    V --> DNS
~~~

### 18.1. Checklist 12 bước

1. Ghi **incident ID**, client/vantage point, timezone, lỗi gốc, request ID và thời điểm.
2. Xác định **hostname chính xác** và request path (không đính kèm secret/query PII).
3. Tra **NS/delegation**, A/AAAA/CNAME từ authoritative và recursive resolver.
4. Nếu lỗi VPC-only, kiểm tra **Private Zone effective scope, CoreDNS và DNS forwarding**.
5. Đo TCP tới **đúng endpoint** và cổng.
6. Dùng `openssl s_client` với **SNI chính xác**, kiểm tra SAN, chain, validity, version/cipher.
7. Xác định **tầng terminate TLS**: edge, ALB, ECS/Nginx hay Ingress.
8. Nếu qua CDN/WAF, kiểm tra **origin protocol, port, Host, SNI** và origin certificate.
9. Nếu TLS ổn, phân tích **status HTTP, redirects, ALB/CDN upstream_status**.
10. Kiểm tra **backend health, Service endpoints, Spring Boot health và database/dependency**.
11. Chỉ sửa **một lớp đã khoanh vùng**, có rollback/approval; tránh đồng thời đổi NS, cert và routing.
12. Xác minh từ **client đang lỗi, client khỏe và vị trí khác**; lưu bằng chứng và cập nhật runbook.

## 19. Bốn tình huống sự cố thực tế

### 19.1. Case A — Đổi NS sang Alibaba Cloud DNS, khách ở một ISP bị NXDOMAIN

**Bối cảnh:** Tổ chức chuyển authoritative DNS provider trong tối qua. Người vận hành thấy record A ở Alibaba Cloud DNS đúng nhưng một số khách vẫn không vào được.

**Giả thuyết có thể kiểm chứng:**

- Registrar/registry delegation chưa đồng nhất; một số recursive resolver dùng NS cũ.
- DNS provider cũ không còn record trước khi hết thời gian cache/delegation.
- Negative cache còn giữ NXDOMAIN.
- DNSSEC DS cũ không khớp key mới, làm một số resolver SERVFAIL.
- Một subdomain có NS riêng không được chuyển đủ.

**Cách xử lý:**

1. So sánh NS tại registrar, parent delegation và authoritative thực.
2. Query trực tiếp **cả old/new authoritative** từ vùng được phép.
3. Xem TTL và câu trả lời NXDOMAIN/SERVFAIL thực của ISP lỗi.
4. Khôi phục record tương thích ở provider cũ trong thời gian chuyển nếu quy trình cho phép.
5. Nếu DNSSEC liên quan, xử lý DS/key theo đúng hướng dẫn và phê duyệt.
6. Theo dõi nhiều resolver đến khi thống nhất, tránh thay NS liên tục.

**Không kết luận:** “TTL 60 giây nên toàn bộ Internet đã cập nhật sau 60 giây”. NS/delegation và cache âm có hành vi khác.

### 19.2. Case B — Renew certificate nhưng browser vẫn nhận cert hết hạn

**Bối cảnh:** Certificate Management Service đã cấp cert mới. ALB listener được cập nhật, nhưng browser vẫn báo `ERR_CERT_DATE_INVALID`.

**Đường điều tra:**

~~~text
DNS query:
  api.example.com → CNAME tới CDN edge
Browser TLS peer:
  CDN edge certificate (đã hết hạn)
ALB origin TLS peer:
  ALB certificate (đã cập nhật mới)
Root cause:
  Chưa deploy certificate mới trên CDN edge
~~~

**Khắc phục:** Dùng quy trình quản lý certificate của CDN/WAF đúng domain; kiểm tra SAN, NotAfter, TLS handshake từ client; thiết lập owner cho **mọi endpoint terminate TLS** và cảnh báo expiry. Không đổi ALB certificate nhiều lần khi bằng chứng chỉ ra edge.

### 19.3. Case C — CDN HTTPS trả 502, ALB trực tiếp chạy tốt

**Bối cảnh:** Edge HTTPS handshake thành công, CDN trả 502. Đội backend kiểm tra ứng dụng và database đều khỏe.

**Phát hiện có thể xảy ra:**

- CDN origin fetch HTTPS, ALB origin listener 443 có cert cho `origin.shop.example.com`.
- CDN gửi `Origin SNI=api.shop.example.com`; cert origin không chứa hostname đó.
- Origin SSL validation thất bại, edge trả 502.

**Khắc phục:** Kiểm tra origin SNI/Host và certificate SAN; cấu hình **đúng hostname được origin phục vụ**, giữ TLS validation, test từ đường được phép. Đồng thời rà soát backend health/port và CDN origin logs để phân biệt từ chối TLS với timeout.

**Không dùng:** Tắt verify certificate hoặc chuyển toàn bộ traffic khách hàng về origin public để chữa tạm khi chưa đánh giá bảo mật.

### 19.4. Case D — Chỉ ACK Pod không phân giải được internal DB hostname

**Bối cảnh:** Laptop truy cập public `db.example.com` bình thường, nhưng `shop-api` trên ACK bị `UnknownHostException` sau khi chuyển VPC.

**Điểm phát hiện:**

- Private Zone `example.com` có effective scope gắn VPC cũ.
- ACK cluster nằm trong VPC mới không được gắn zone.
- Hoặc zone đã gắn VPC mới nhưng thiếu record `db`, che kết quả public.
- CoreDNS/forwarding rule khác vì team đã thay DNS policy.

**Khắc phục:** Kiểm tra authoritative Private Zone, effective scope theo VPC/account/region, record và DNS của Pod. Thay đổi sau review, test từ **Pod trong cùng namespace/VPC** và kiểm tra lại kết nối TCP/TLS DB; không sửa public DNS khi lỗi chỉ nằm trong private resolution.

## 20. Giảm thiểu sự cố mà không tạo thêm rủi ro

### 20.1. Ưu tiên biện pháp có thể đảo ngược

| Vấn đề đã xác minh | Biện pháp có thể cân nhắc | Điều kiện |
| --- | --- | --- |
| Authoritative record sai | Sửa record về endpoint đúng | Có owner approval, ghi before/after và TTL |
| New NS chưa hoàn tất | Giữ zone tương thích trên old/new provider | Không xóa record cũ vội |
| Certificate edge hết hạn | Deploy cert mới đúng domain vào edge | Cert SAN/chain hợp lệ, xác minh handshake |
| ALB thiếu additional certificate | Bind certificate đúng SNI | Rà listener và edition, tránh chạm domain khác |
| Origin SNI sai | Chỉnh origin SNI/Host theo cert/vhost | Không vô hiệu hóa TLS validation |
| TLS policy quá chặt cho client được phép | Nâng client; đánh giá policy tương thích | Không tự hạ chuẩn trên toàn production |
| mTLS client thiếu cert | Cấp đúng client credential/trust | Không tắt mTLS cho mọi người |
| Private Zone scope sai | Gắn VPC/forwarder đúng | Test từ trong VPC, không phát tán private info |
| Redirect loop | Sửa scheme/proxy trust/redirect port | Không làm lộ HTTP plain-text |
| ALB backend Unhealthy | Sửa path/protocol/port/SG hoặc app health | Không “allow” mọi status lỗi |

### 20.2. Điều tuyệt đối tránh trong xử lý nhanh

- Không dùng `curl -k` hoặc Java trust-all làm **giải pháp lâu dài**.
- Không thay DNS trực tiếp trên registrar theo kiểu thử nhiều lần mà không backup zone.
- Không mở `0.0.0.0/0` vào port quản trị/backend chỉ để test.
- Không chuyển WAF/CDN sang bypass public origin nếu không có phương án bảo vệ tương đương.
- Không xóa HSTS preload hoặc tắt HTTPS mà chưa hiểu tác động đến client.
- Không paste **private key, JWT, database password, cookie hoặc URL chứa PII** vào ticket, chat và pipeline logs.
- Không coi test thành công trên một máy là khẳng định mọi ISP/VPC/IPv6 đều ổn.
- Không dùng restart hàng loạt backend khi bằng chứng cho thấy **DNS authoritative** hoặc **edge cert** lỗi.

## 21. Quan sát, log và bằng chứng sau xử lý

### 21.1. Nguồn dữ liệu nên liên kết

| Thành phần | Bằng chứng cần thu |
| --- | --- |
| Public DNS | NS, A/AAAA/CNAME, answer, TTL, rcode theo resolver/vùng |
| Private Zone | Effective Scope, zone/record, forwarding, query source |
| CDN/WAF | CNAME, edge TLS cert, origin protocol/SNI/Host, response status |
| ALB | Listener/cert/TLS policy, access logs, upstream status, health checks |
| ECS/ACK | Security Group, Service/Ingress/Endpoints, Pod logs, app readiness |
| Spring Boot | Exceptions, latency, correlation ID, outbound DNS/TLS errors |
| Certificate Management | Issued/Deployed, SAN, NotBefore/NotAfter, renewal/hosting |
| ActionTrail/CI | Thay đổi gần nhất, người thực hiện, rollback/approval |
| CloudMonitor/SLS/ARMS | Availability, 5xx, TLS fail/health check, traces và alert |

**Tài liệu lưu bằng chứng** cần tránh xuất response body nhạy cảm. Ưu tiên công cụ chỉ đọc, filter theo khoảng thời gian, request ID, source region và mã lỗi. Không đăng tải toàn bộ HAR có cookie/Authorization nếu chưa mask.

### 21.2. Mẫu incident report

~~~yaml
# Mẫu quản lý sự cố nội bộ, không phải API Alibaba Cloud.
incident_id: "INC-DNS-TLS-EXAMPLE-003"
start_time_utc: "2026-11-29T04:15:00Z"
service: "shop-api"
hostname: "api.example.com"
scope:
  affected_clients: "Một phần người dùng IPv6 / ISP cụ thể"
  regions: ["region-A"]
symptom:
  client_error: "ERR_CERT_COMMON_NAME_INVALID"
  http_status: null
  observed_stage: "TLS handshake Client -> CDN"
evidence:
  authoritative_dns: "NS và CNAME phù hợp"
  recursive_dns: "Kết quả resolver được ghi ở phụ lục bảo vệ"
  certificate_san: "Không chứa api.example.com"
  tls_peer: "CDN edge"
  last_change: "Thay certificate binding lúc 04:00 UTC"
hypothesis: "Edge certificate không phủ domain"
remediation:
  change_id: "CHG-EXAMPLE"
  action: "Bind cert đã phát hành phù hợp SAN lên CDN"
verification:
  tls_hostname_check: "PASS"
  dns_check: "PASS"
  synthetic_https: "PASS"
  time_to_detect_minutes: 5
  time_to_recover_minutes: 24
follow_up:
  - "Expiry/SAN monitoring cho mọi TLS termination point"
  - "Pre-deploy check multi-host SAN"
owner: "platform-sre"
~~~

Các mốc thời gian và dữ kiện chỉ **minh họa**. Trong thực tế phải ghi từ log/ticket đã kiểm chứng, không điền PASS khi chưa quan sát. Không lưu raw private key, PII hoặc secret bên trong evidence.

## 22. Phòng ngừa lỗi DNS/TLS bằng thay đổi có kiểm soát

### 22.1. Trước khi đổi DNS/NS

1. Export/copy **đủ các record và routing policies**: A, AAAA, CNAME, MX, TXT, CAA, NS, SRV, DNSSEC.
2. Kiểm tra **registrar delegation**, subdomain delegation và chính sách DNSSEC.
3. Chuẩn bị authoritative zone mới và kiểm chứng **trực tiếp** trước cutover.
4. Hạ TTL **trước change window đủ sớm** nếu được phép; cache cũ vẫn tuân TTL cũ.
5. Lập danh sách client/ISP/vantage points và business smoke tests.
6. Có kế hoạch coexistence old/new provider và rollback; tránh dual-writer DNS thiếu quản lý.

### 22.2. Trước khi thay certificate/TLS policy

1. Tìm **mọi termination points**: CDN, WAF, ALB, Nginx, Ingress, gateway và origin.
2. Kiểm tra full **SAN list** bao phủ apex/`www`/`api`/subdomains cần thiết.
3. Kiểm tra CA chain, thuật toán, TLS policy, hỗ trợ client cũ được phép.
4. Xác định mTLS/CA client nếu có.
5. Kiểm tra certificate **Issued** và **Deployed**, không chỉ renewal paid.
6. Thay đổi có staged verification và rollback an toàn.
7. Từ nhiều mạng kiểm tra `openssl s_client`/browser và synthetic requests.
8. Duy trì cảnh báo sắp hết hạn **30/14/7 ngày** là ví dụ policy; chọn cadence phù hợp CA/Managed Service và đội trực.

### 22.3. Monitoring chủ động

| Canary/monitor | Tín hiệu |
| --- | --- |
| DNS public | Kết quả NS/A/AAAA/CNAME từ nhiều resolver, rcode, TTL |
| DNS private | Resolve thành công từ ECS/ACK trong từng VPC trọng yếu |
| TLS handshake | Kết quả hostname verification, SAN/chain và ngày hết hạn |
| HTTPS synthetic | Truy cập domain/path bằng SNI và Host thực, HTTP status |
| Origin fetch | CDN/WAF 5xx, ALB upstream_status và backend health |
| App | p95/p99, error rate, SSLHandshakeException/UnknownHostException |
| Security | Thay DNS record, NS, certificate binding, TLS policy, SG |
| Cost | Số lượng check, log retention, CDN/WAF HTTPS traffic và region probe |

Không nên cấu hình monitor “tin mọi cert” hoặc chỉ kiểm tra TCP 443 rồi báo site xanh. Một probe HTTPS nên **kiểm chứng CA/hostname** và thực hiện một request an toàn có thể xác định kết quả.

## 23. Bài thực hành: chẩn đoán DNS và TLS trong môi trường lab

**Mục tiêu:** Xác định tầng lỗi và thu thập bằng chứng trước khi đề xuất sửa. Không cần tạo endpoint công khai có phí; có thể thực hành một phần chỉ bằng ví dụ log/response giả lập.

### Phần A — Thiết kế đường truy cập

Giả sử:

- `api.example.com` là public hostname.
- DNS public có CNAME đến CDN.
- CDN origin fetch HTTPS tới ALB.
- ALB proxy tới Spring Boot chạy trên ECS/ACK.
- `db.internal.example.com` được resolve trong Private Zone của VPC.
- Một số client IPv6 không truy cập được.

Hãy vẽ đủ **DNS public/private**, **TLS Client→Edge**, **TLS Edge→ALB**, **HTTP/TLS ALB→App** và **App→DB**. Ghi mỗi lớp certificate, DNS owner và log source.

### Phần B — Chẩn đoán qua bằng chứng giả lập

| Bài thử | Kết quả giả lập | Phân loại đúng |
| --- | --- | --- |
| `dig api.example.com A` | NOERROR, đúng CNAME/answer | DNS public cơ bản hoạt động |
| `curl -4` | HTTPS 200 | IPv4 path hoạt động |
| `curl -6` | Timeout | Cần phân biệt IPv6 client/network và AAAA/endpoint |
| `openssl s_client -servername api.example.com` | Cert SAN chỉ có `www.example.com` | TLS hostname mismatch |
| CDN access log | 502 origin fetch | Edge→origin hoặc backend, không tự là DNS |
| ALB health | Unhealthy, health path trả 404 | Backend health path/Host sai |
| ECS trong VPC B | Private Zone NXDOMAIN | Scope/record/forwarding cần xem |
| Java log | PKIX path building failed | JVM truststore/chain khác browser |

Hãy viết **bằng chứng cần thêm** cho từng dòng, tránh sửa ngay khi mới có một quan sát.

### Phần C — Lệnh kiểm tra không phá hủy

Với domain và endpoint **được cấp quyền**:

1. Dùng `dig/nslookup/Resolve-DnsName` xem A/AAAA/CNAME/NS.
2. So authoritative và recursive; ghi TTL, rcode, tên resolver.
3. Dùng `curl -v` xác định IP kết nối và HTTP status.
4. Dùng `openssl s_client -servername` xác minh hostname, NotAfter, issuer/chain.
5. Dùng `curl --resolve` với IP test để so DNS path và origin path nếu được ủy quyền.
6. Đối chiếu listener/certificate tại ALB hoặc CDN ở chế độ **read-only**.
7. Nếu thử Private Zone, chạy DNS lookup từ một ECS/Pod lab **cùng VPC**.
8. Lưu kết quả đã redact và ghi **giả thuyết, phép thử bác bỏ, kết luận**.

Không yêu cầu người học dùng `--insecure`, xóa cert, sửa DNS production hoặc tắt WAF/TLS để làm lab.

### Phần D — Diễn tập change và post-change verification trên giấy

Case 1: NS cũ và mới có record khác nhau → soạn kế hoạch đồng bộ/cutover theo TTL, DNSSEC và rollback.

Case 2: Certificate vừa renew nhưng edge vẫn trả cert cũ → xác định termination point và thủ tục deploy.

Case 3: CDN origin 502 do SNI sai → mô tả cách đặt origin Host/SNI phù hợp cert mà không bỏ xác minh.

Case 4: Chỉ Java client lỗi PKIX → phân biệt JVM truststore với browser truststore và thử từ cùng VPC.

Case 5: ALB trả `https://domain:80/` khi redirect → xác định redirect port có thể sai.

### Phần E — Tiêu chí đạt

Bài đạt khi người học:

- Phân loại đúng **DNS vs TCP vs TLS vs HTTP/backend**.
- Chỉ ra đúng **lớp phát sinh certificate hoặc response**.
- Biết so sánh **authoritative và recursive DNS** và giải thích TTL/negative cache.
- Biết dùng SNI trong phép kiểm OpenSSL và `curl --resolve` khi có quyền.
- Giải thích được **edge cert vs origin cert**, **Origin SNI vs Origin Host**.
- Có biện pháp khắc phục **không vô hiệu hóa bảo mật**.
- Ghi được bằng chứng trước/sau, kiểm chứng từ nhiều vantage points và một kế hoạch rollback.

## 24. Những sai lầm thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách đúng hơn |
| --- | --- | --- |
| Gọi mọi lỗi HTTPS là “DNS lỗi” | Sửa nhầm NS/record khi cert hết hạn | Chia DNS → TCP → TLS → HTTP |
| Sửa cert origin khi edge trả cert cũ | Browser vẫn lỗi | Xác định TLS termination thực |
| Dùng IP trong URL HTTPS để kiểm tra cert | Thiếu SNI, Host và hostname verify | Dùng domain hoặc `--resolve` |
| Sử dụng `curl -k` làm cách chữa | Che MITM/CA/SAN errors | Sửa chain/hostname/trust |
| Chỉ hỏi một recursive resolver | Bỏ cache/ISP/split DNS | So nhiều resolver và authoritative |
| Coi record Alibaba console là authoritative bất kể NS | Thay sai provider | Kiểm tra registrar/delegation |
| Giảm TTL sau đổi NS rồi chờ 60 giây | Không tác dụng trên cache cũ | Hạ trước change window, giữ old provider |
| Bỏ qua AAAA record | Một nhóm client IPv6 lỗi | Kiểm thử hai address families |
| Nhầm NXDOMAIN với NODATA | Xóa/đổi record không cần thiết | Đọc RCODE và record type |
| Không kiểm tra DNSSEC khi SERVFAIL | Không xác định DS/key mismatch | Xem chain và quy trình registrar |
| Dùng public DNS kết luận Private Zone đã đúng | ECS/ACK vẫn không resolve | Test từ VPC và effective scope |
| Bật Private Zone trùng domain nhưng không thêm record | Che public record trong VPC | Kiểm tra recursive fallback/scope |
| Cho rằng ALB cert hợp lệ nghĩa là CDN cert hợp lệ | Client vẫn cảnh báo | Kiểm tra mọi TLS hop |
| Không phân biệt SNI và Host | 502/400/404 khi origin fetch | Kiểm tra TLS SNI và HTTP Host riêng |
| Thấy 502 rồi restart Spring Boot liên tục | Tăng ảnh hưởng khi origin TLS sai | Access/upstream log và health check |
| Coi TCP 443 mở là HTTPS hoạt động | Không phát hiện cert/redirect | TLS verify + business smoke |
| Chấp nhận HTTP 200 nhưng không xét mixed content | Browser vẫn cảnh báo | Devtools Security/Console |
| Tắt mTLS để client cũ truy cập | Mất biện pháp xác thực | Sửa client certificate/CA |
| Chỉ test từ laptop | Bỏ PrivateZone/JVM/egress khác | Tái hiện từ nguồn lỗi |
| Dump TLS key và HAR vào ticket | Rò dữ liệu và secrets | Chỉ lưu metadata/redacted evidence |
| Bật TLS policy yếu vĩnh viễn | Tăng rủi ro bảo mật | Nâng client, thay đổi có kiểm soát |
| Không post-change verify đa vùng | Một ISP/edge vẫn lỗi | Multi-vantage synthetic + monitoring |

## 25. Câu hỏi tự kiểm tra

1. Vì sao HTTP 502 từ CDN thường cho biết DNS/TLS client→edge đã hoạt động?
2. Phân biệt **NXDOMAIN**, **NOERROR không có A** và **SERVFAIL**.
3. Tại sao bản ghi A đã đúng ở console nhưng khách vẫn thấy IP cũ?
4. Khi đổi authoritative NS, vì sao phải giữ record tương thích trên provider cũ và mới trong giai đoạn chuyển?
5. Private Zone được liên kết với VPC A nhưng ACK cluster nằm trong VPC B. Điều gì có thể xảy ra?
6. DNSSEC DS ở registrar không khớp DNSKEY gây hiện tượng gì?
7. Vì sao test `https://203.0.113.10` có thể báo sai certificate dù `https://api.example.com` hợp lệ?
8. SNI và HTTP Host header dùng ở các tầng nào?
9. Chứng chỉ `*.example.com` có bao phủ `v2.api.example.com` không?
10. Vì sao chứng chỉ được cấp mới chưa chắc certificate người dùng nhận đã đổi?
11. Nếu browser nhận cert CDN hợp lệ nhưng CDN 502 khi origin HTTPS, ba nghi phạm là gì?
12. Cách kiểm tra origin SNI có cần bỏ xác minh TLS không?
13. Cần kiểm tra gì khi ALB health check trả 404, còn ứng dụng trực tiếp trả 200?
14. Tại sao `curl -k` làm mất giá trị của phép kiểm TLS?
15. Làm thế nào phân biệt lỗi TCP timeout với TLS handshake failure?
16. Java `PKIX path building failed` có thể xảy ra khi Chrome hoạt động bình thường không? Vì sao?
17. Khi đổi ConfigMap/DNS của ACK, tại sao cần test từ Pod/ECS cùng VPC?
18. Một hệ thống chỉ lỗi trên IPv6 cần thêm bằng chứng gì?
19. Vì sao HSTS có thể làm browser tự truy cập HTTPS dù người dùng gõ HTTP?
20. Thế nào là bằng chứng đủ mạnh để đóng incident: chỉ HTTP 200 trên một laptop, hay cần nhiều phép kiểm?
21. Khi client nhận URL `https://domain:80/` sau redirect, điểm nào cần xem ở ALB?
22. Có nên tắt mTLS khi một client không gửi certificate? Vì sao?
23. Sau khi khắc phục certificate, những cảnh báo nào giúp tránh tái diễn?
24. Vì sao một lần `nslookup` từ Internet không chứng minh DNS forwarding từ IDC tới VPC đúng?
25. Khi hai thay đổi DNS và certificate xảy ra gần nhau, làm sao tránh sửa sai tầng?

**Gợi ý:** (1) Edge đã trả HTTP. (2) Tên không tồn tại, tên có nhưng không có type, resolver thất bại. (3) TTL/cache/sai NS. (4) Delegation/cache không đồng thời. (5) Private resolution sai/NXDOMAIN. (6) Validation SERVFAIL. (7) Thiếu SNI/hostname. (8) TLS vs HTTP. (9) Không. (10) Binding/edge/origin khác. (11) Origin protocol, SNI/Host, cert/port. (12) Không. (13) Path/Host/protocol. (14) Bỏ CA/hostname verify. (15) TCP test rồi OpenSSL. (16) JVM truststore khác. (17) Resolver/scope khác. (18) A/AAAA, client IPv6, route/listener. (19) Browser upgrade. (20) Multi-vantage, TLS verify, nghiệp vụ/log. (21) Redirect port phải là 443. (22) Không, phải cấp đúng client cert. (23) Expiry/SAN/chain/deployment checks. (24) Private Zone/forwarder. (25) Triage từng chặng, lưu before/after.

## 26. Tài liệu tham khảo chính thức

Các liên kết được đối chiếu với **Alibaba Cloud Documentation Center năm 2026**. Khi triển khai thực tế cần kiểm tra đúng region, edition, console path, tính năng listener/SSL và chính sách tổ chức. Tài liệu không thay thế quy trình phê duyệt thay đổi ở hệ thống production.

1. [Alibaba Cloud DNS — Troubleshoot DNS resolution issues](https://www.alibabacloud.com/help/en/dns/pubz-quick-troubleshooting-of-problems-not-effective) — phân loại vấn đề authoritative/recursive, cache và region.
2. [Alibaba Cloud DNS — DNS resolution FAQ](https://www.alibabacloud.com/help/en/dns/pubz-parse-does-not-take-effect-unable-to-access-website-faq) — lỗi record, TTL, CNAME, TXT và xác minh.
3. [Alibaba Cloud DNS — Why is my domain not resolving?](https://www.alibabacloud.com/help/en/dns/why-does-domain-name-resolution-not-take-effect) — domain expiry, NS/delegation, subdomain, default line.
4. [Alibaba Cloud DNS — Private Zone effective scope](https://www.alibabacloud.com/help/en/dns/pvtz-effective-scope-settings) — zone/VPC association.
5. [Alibaba Cloud DNS — Private Zone quick start](https://www.alibabacloud.com/help/en/dns/pvtz-quickly-use-the-built-in-domain-name-resolution) — private authoritative records và fallback.
6. [Alibaba Cloud DNS — DNSSEC](https://www.alibabacloud.com/help/en/dns/pubz-dnssec) — DS/DNSKEY và thứ tự tắt khi migration.
7. [Alibaba Cloud DNS — Migrate DNS with minimal interruption](https://www.alibabacloud.com/help/en/dns/pubz-how-to-smoothly-migrate-domain-name-resolution-to-alibaba-cloud-dns) — đồng bộ NS/records và kiểm chứng.
8. [Certificate Management Service — Troubleshoot certificate deployment](https://www.alibabacloud.com/help/en/ssl-certificate/troubleshoot-ssl-certificate-deployment-failures) — domain mismatch, chain, key và các proxy.
9. [Certificate Management Service — Incomplete certificate chain](https://www.alibabacloud.com/help/en/ssl-certificate/the-certificate-chain-is-incomplete) — kiểm tra bằng OpenSSL `s_client`.
10. [Certificate Management Service — Renewal and expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal) — renewal không đồng nghĩa deploy.
11. [ALB — Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates) — default/additional certs, SNI và mTLS.
12. [ALB — Create and manage listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners) — HTTPS/QUIC listener và security policies.
13. [ALB — TLS security policies](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies) — protocol/cipher và client compatibility.
14. [ALB — Troubleshoot health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — Host/path/protocol và backend.
15. [ALB — Error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description) — upstream_status, 502/503/504.
16. [CDN — HTTPS troubleshooting guide](https://www.alibabacloud.com/help/en/cdn/user-guide/https-troubleshooting-guide) — cert, TLS, mixed content, redirect và origin fetch.
17. [CDN — Configure origin SNI](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-sni) — Origin SNI khác Origin Host.
18. [CDN — Troubleshoot origin fetch](https://www.alibabacloud.com/help/en/cdn/user-guide/back-to-origin-troubleshooting) — 502 và origin certificate.
19. [CDN — Configure HTTPS certificate](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-an-ssl-certificate) — cert trên edge.
20. [CDN — Configure origin protocol](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-origin-protocol-policy) — HTTP/HTTPS edge→origin.
21. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — Pod DNS policy, CoreDNS.
22. [OpenSSL — s_client manual](https://docs.openssl.org/3.0/man1/openssl-s_client/) — tham số SNI, certificate verification.
23. [curl — Command line options](https://curl.se/docs/manpage.html) — `--resolve`, `-v`, TLS verify và redirect.

---

**Ghi nhớ:** Khắc phục lỗi DNS/TLS không bắt đầu bằng restart ứng dụng hay thay chứng chỉ ngẫu nhiên. Hãy xác định **hostname và vantage point**, kiểm tra **DNS authoritative/recursive**, **TCP**, **TLS peer/certificate/SNI**, rồi **HTTP route và backend**. Với Alibaba Cloud có thể tồn tại **nhiều tầng terminate TLS** và **nhiều phạm vi DNS public/private**; chỉ sửa đúng tầng đã được chứng minh, giữ xác minh bảo mật và xác nhận bằng **bằng chứng trước/sau cùng phép thử từ nhiều nguồn**.
