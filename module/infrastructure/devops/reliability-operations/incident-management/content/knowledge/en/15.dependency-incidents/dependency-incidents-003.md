# Kiểm tra DNS, TLS, kết nối và timeout trên đường gọi

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Lúc 08:12, tỷ lệ hoàn tất thanh toán trả trước tại region A giảm. Checkout ghi nhiều lỗi 504, Payment Adapter báo “upstream timeout”, nhưng trang trạng thái của nhà cung cấp thanh toán vẫn xanh. Một nửa pod đang chạy tiếp tục gọi API thành công, còn các pod vừa khởi động gặp lỗi phân giải tên. Sau khi đội mạng thay cấu hình egress, một số request vượt qua DNS nhưng dừng ở TLS handshake. Có kỹ sư đề xuất tăng timeout lên 60 giây, kỹ sư khác đề xuất chuyển toàn bộ giao dịch sang nhà cung cấp B. Cả hai phương án đều có thể gây hậu quả mới nếu chưa biết request bị kẹt **ở pha nào** và giao dịch **đã được chấp thuận bên ngoài hay chưa**.

Trong sự cố phụ thuộc, câu “không kết nối được upstream” là **triệu chứng**, chưa phải root cause. Một request qua nhiều lớp: tên miền, resolver/cache, định tuyến, kết nối mạng, TLS, proxy, connection pool, request/response và ghi kết quả nghiệp vụ. Lỗi hoặc timeout ở mỗi lớp có **phép kiểm tra, chủ sở hữu và biện pháp khác nhau**.

Bài học này giúp người học thuộc **DEVOPS_INCIDENT_MANAGEMENT** truy tìm sự cố từ phát hiện → phân cấp ảnh hưởng → Incident Command → điều tra → giảm thiểu → kiểm chứng khôi phục, đồng thời truyền thông đúng mức chắc chắn, cải tiến runbook và diễn tập không đổ lỗi.

**Kết quả học tập:** Sau bài, người học có thể:

1. Vẽ đúng đường đi request và phân biệt DNS resolution, TCP/QUIC connect, TLS handshake, gửi request, chờ byte đầu và nhận response.
2. Phân biệt **NXDOMAIN, SERVFAIL, timeout DNS, sai bản ghi, TTL/cache, split-horizon** và giới hạn của các phép thử DNS.
3. Kiểm tra **TLS trust chain, SNI, ALPN, hostname, hạn chứng thư, mTLS, thời gian hệ thống và chính sách TLS** mà không vô hiệu hóa xác thực.
4. Nhận diện **connection refused, reset, SYN timeout, NAT/conntrack exhaustion, egress ACL, proxy, pool starvation** và sự khác nhau giữa network reachability với khả năng xử lý nghiệp vụ.
5. Thiết kế **timeout budget, deadline, per-attempt timeout, retry/backoff/jitter** theo chuỗi nhiều hop và rủi ro tác dụng phụ.
6. Thu thập bằng chứng theo phase, nguồn phát lỗi, region, version, instance, egress và độ mới telemetry trước khi quy lỗi vendor.
7. Tiến hành thử nghiệm **read-only/synthetic** có phạm vi, quyền và stop conditions để tìm chỗ đứt; biết giới hạn của công cụ dig, curl, openssl và trace.
8. Điều phối nhiều owner trong incident có shared DNS/network/Identity, ghi giả thuyết có thể bác bỏ và xác nhận khôi phục dựa trên kết quả người dùng.

## 1. “Đường gọi” gồm những gì?

Với một HTTP API bên ngoài, luồng thường bao gồm:

1. **Ứng dụng** lấy endpoint từ cấu hình và chọn account, vùng, API version.
2. **Resolver** tìm địa chỉ từ hostname; cache/hosts file/service discovery có thể tham gia.
3. **Client** chọn IPv4/IPv6, địa chỉ proxy/egress và thiết lập kết nối TCP, hoặc QUIC/UDP với HTTP/3.
4. **TLS handshake** kiểm tra danh tính máy chủ, chứng thư, SNI/ALPN và có thể xác thực client bằng mTLS.
5. **HTTP request** được gửi qua kết nối; ứng dụng phía đích và những hop trung gian xử lý.
6. **Response** trở lại hoặc kết nối kết thúc/reset/timeout.
7. **Ứng dụng nghiệp vụ** kiểm tra kết quả, ghi DB, phát event, hoàn tất hành trình người dùng.

Luồng này có thể đi qua **sidecar/service mesh, load balancer, gateway, DNS forwarding, NAT, CDN, WAF, egress proxy, private endpoint**. Vì vậy cần biết *request đã thật sự đi qua những hop nào*, chứ không suy từ sơ đồ kiến trúc được thiết kế trước.

### 1.1. Sơ đồ phân pha

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as App / SDK
    participant R as DNS resolver
    participant E as Egress / Proxy
    participant P as Provider endpoint
    participant D as DB / business state
    U->>A: Yêu cầu nghiệp vụ
    A->>R: Resolve hostname
    R-->>A: A/AAAA/CNAME hoặc lỗi
    A->>E: Thiết lập kết nối
    E->>P: TCP SYN / QUIC path
    P-->>E: Transport established
    E->>P: TLS handshake (SNI, cert, ALPN)
    P-->>E: TLS authenticated
    A->>P: HTTP request qua tunnel/connection
    P-->>A: Response / stream / reset
    A->>D: Ghi kết quả / đối soát
    D-->>U: Kết quả hành trình
~~~

**Đây là sơ đồ logic**, không mô tả chính xác mọi lần bắt tay trong mọi proxy. Chẳng hạn TLS có thể được terminate tại edge/proxy rồi tái thiết lập một TLS connection khác tới origin; QUIC/HTTP/3 kết hợp cơ chế thiết lập khác TCP+TLS truyền thống; kết nối có thể được **tái sử dụng** nên không phải mỗi request đều DNS/connect/TLS lại.

### 1.2. Một request có thể thất bại ở nhiều thời điểm

| Pha | Thành phần có thể lỗi | Dấu hiệu | Điều không nên kết luận vội |
| --- | --- | --- | --- |
| **Endpoint selection** | Service config, feature flag, region routing | Gọi sai hostname/account | “Vendor down” |
| **Name resolution** | Stub resolver, cache, recursive/authoritative DNS | NXDOMAIN, SERVFAIL, DNS timeout | API đích bị hỏng |
| **Connection setup** | Routing, firewall, NAT, proxy, server listener | SYN timeout, refused, reset | TLS/certificate sai |
| **TLS** | CA chain, hostname, SNI, clock, mTLS | Certificate verify, handshake failure | Đã gửi HTTP request |
| **Request write** | Socket, proxy, protocol | Connection broken/partial write | Provider chắc chắn chưa nhận request |
| **Response wait/read** | Server processing, queue, proxy, idle timeout | Read timeout, 502/504, reset | Provider chắc chắn không commit |
| **Business commit** | Adapter, DB, event, callback | 200 từ provider nhưng thiếu đơn | Người dùng đã thành công |

**Nơi nhìn thấy lỗi** (ví dụ Checkout trả 504) khác với **nơi lỗi phát sinh** (ví dụ adapter tự hết deadline, egress proxy trả 504, hoặc provider thật sự phát response 504).

## 2. Một request qua nhiều hop và phạm vi trách nhiệm

Hành trình “đặt hàng trả trước” có thể phụ thuộc Checkout API nội bộ, Payment Adapter nội bộ, DNS và egress dùng chung, TLS ở endpoint nhà cung cấp, một PSP bên ngoài và Order Database. Nhà cung cấp vận hành endpoint của mình; đội Platform vận hành một phần network; đội Payments chịu trách nhiệm SDK, key, timeout/retry; đội Data chịu trách nhiệm nhất quán trạng thái đơn/tiền.

| Lớp | Chủ sở hữu thường gặp | Cần ghi trong dependency catalog |
| --- | --- | --- |
| **Business API / SDK** | Service/integration owner | service_id, version, timeout, retry, idempotency, source route |
| **Service discovery / DNS** | Platform, cloud hoặc DNS provider; có thể nhiều bên | zone, hostname, resolver chain, split-horizon, TTL, namespace/region |
| **Proxy / egress / NAT** | Network/Platform hoặc managed provider | Route, egress IP, ACL, connection limits, pool, subnet/AZ |
| **TLS / trust / mTLS** | Security, integration owner và provider | CA/trust store, cert rotation, SNI, ALPN, client identity |
| **Provider API** | Vendor + internal vendor liaison | endpoint, method, region/account, status/support route, rate limits |
| **Data / callback** | Data + integration owner, provider cho phần callback gửi | transaction reference, durable inbox/outbox, reconciliation |

**Shared responsibility không đồng nghĩa mập mờ trách nhiệm:** Mỗi bên phải trả lời được một phần quan sát và trạng thái mà họ quản lý. Một endpoint bên ngoài trả chậm có thể là lỗi vendor; client của mình vẫn có thể góp phần khuếch đại bằng retry storm.

## 3. Chẩn đoán bắt đầu từ người dùng và nguồn dữ liệu

Trong Incident Management, độ nghiêm trọng của lỗi không được suy từ số lượng NXDOMAIN hay TLS error một mình. Trước tiên xác định **hành trình nào không hoàn tất**, với mức độ và thời gian nào.

### 3.1. Bộ câu hỏi triage ban đầu

1. **Ai bị ảnh hưởng?** Region, tenant, nhóm khách, app version, loại giao dịch, new session vs existing session.
2. **Điều gì thất bại?** Login mới, payment authorize/capture, tạo đơn, truy vấn read-only, gửi SMS hay cập nhật DB?
3. **Từ lúc nào?** first impact ước lượng, alert detected, thay đổi mạng/certificate/release gần đó; có timezone rõ không?
4. **Dữ liệu đáng tin không?** Timestamp mới nhất, sampling, thiếu collector/region, volume và mẫu số.
5. **Lỗi xuất hiện ở pha nào?** DNS, connect, TLS, write, read, proxy HTTP status hay business commit?
6. **Phụ thuộc chung nào?** DNS resolver, egress, NAT, SSO, CA/KMS, service mesh, cloud region?
7. **Rủi ro dữ liệu gì?** Request write/payment có thể đã commit bên provider nhưng client hết hạn không?
8. **Ai phụ trách?** Consumer owner, platform/network, DNS, security/cert, vendor liaison và IC theo chính sách?

Không cần xác định root cause mới được tuyên bố incident. Nếu ảnh hưởng người dùng đủ theo policy, người trực **tuyên bố/điều phối trước**, rồi lần lượt bác bỏ giả thuyết.

### 3.2. Ghi ba lớp phạm vi

| Lớp | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Observed impact** | 27% paid-checkout valid requests lỗi ở region A theo dashboard còn mới | Đã quan sát được |
| **Potential blast radius** | Hai service khác cũng dùng DNS/egress của region A | Có thể bị ảnh hưởng, cần kiểm tra |
| **Unknown exposure** | Khách ít traffic, background jobs, region B khi failover | Chưa có đủ bằng chứng |

**Không phát biểu “toàn bộ PSP hỏng”** khi mới có timeout từ một egress. Ngược lại, không nói “chỉ Checkout lỗi” nếu công cụ đo những service khác đang đứng dữ liệu.

## 4. DNS: phân giải tên không phải một bước đơn giản

DNS (Domain Name System) biến tên thành những bản ghi thích hợp cho định tuyến dịch vụ. Trong ứng dụng thực tế, đường phân giải có thể đi qua:

**Application cache → OS stub resolver → local caching resolver → recursive resolver → forwarding zone → authoritative nameservers**.

Kubernetes có thể thêm CoreDNS, search domains và ndots; service mesh/cloud có thể dùng private DNS, split-horizon hoặc discovery tùy môi trường. Client đôi khi dùng địa chỉ IP có sẵn từ connection pool, nên **không phải mọi HTTP request đều thực hiện DNS query**.

### 4.1. Những bản ghi liên quan

| Bản ghi/cơ chế | Vai trò | Sự cố có thể gây |
| --- | --- | --- |
| **A** | IPv4 của hostname | Trỏ IP cũ/sai hoặc không reachable |
| **AAAA** | IPv6 của hostname | Một số client chọn IPv6 không hoạt động |
| **CNAME** | Alias dẫn tới tên khác | Chain lỗi, target không tồn tại, cache theo nhiều TTL |
| **SRV** | Service discovery theo service/port trong những hệ thống dùng SRV | Sai target/priority/port |
| **TXT** | Metadata/xác minh chính sách cho một số tích hợp | Auth/config integration không được xác minh |
| **NS/SOA** | Quyền quản lý zone và metadata | Delegation/split-horizon sai |
| **DNSSEC** | Xác thực dữ liệu DNS khi triển khai | Validation failure, chain of trust, thời gian/signed zone |
| **TTL/cache** | Khoảng cho phép cache bản ghi | Chuyển IP không hội tụ cùng lúc; negative cache tồn tại |

**Không mọi API client đều hỗ trợ SRV hoặc dùng DNSSEC.** Việc kiểm tra bản ghi phải theo cấu hình thực, không chạy danh sách truy vấn vô điều kiện rồi kết luận thiếu một record là lỗi.

### 4.2. NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED và timeout

| Kết quả DNS | Diễn giải thường gặp | Nên kiểm tra |
| --- | --- | --- |
| **NOERROR + answer** | Resolver trả lời hợp lệ cho loại bản ghi được hỏi | IP/target có đúng vùng, môi trường, TTL không? |
| **NOERROR không có bản ghi loại yêu cầu (NODATA)** | Tên có thể tồn tại nhưng không có A/AAAA hoặc loại đã hỏi | Loại bản ghi, dual stack, CNAME chain, search suffix |
| **NXDOMAIN** | Tên được truy vấn không tồn tại theo câu trả lời của resolver | Hostname/search domain, zone, negative cache, split-horizon |
| **SERVFAIL** | Resolver không hoàn tất xử lý truy vấn | Upstream recursive/forwarder, DNSSEC validation, network, authoritative issue |
| **REFUSED** | Server từ chối truy vấn theo policy | ACL, nguồn IP, zone/recursion policy |
| **Timeout/no answer** | Client không nhận được câu trả lời trong giới hạn | UDP/TCP reachability, resolver saturation, packet loss, client timeout |
| **Trả IP cũ/sai** | Có answer nhưng đường dẫn không đúng với deployment hiện tại | TTL, cache, split-horizon, record update, resolver path |

**NXDOMAIN không đồng nghĩa mạng đứt**: resolver đã có thể trả về một kết quả âm. **SERVFAIL không đồng nghĩa hostname không tồn tại**. **Timeout DNS không chứng minh authoritative server hỏng** vì local resolver hoặc đường mạng cũng có thể lỗi.

### 4.3. Phải phân biệt hostname đầu vào với tên thực được hỏi

Ứng dụng gọi payment.example.test có thể bị resolver thử thêm search suffix theo cấu hình, hoặc gọi tên tương đối. Log chỉ ghi “lookup payment” không đủ để xác định QNAME/FQDN thực. Kiểm tra:

- Endpoint đã cấu hình chính xác, environment, namespace và hostname có trailing dot/absolute semantics khi cần.
- DNS search domains, ndots, resolver list và cách library chọn resolver.
- Bản ghi A/AAAA, CNAME và TTL như client thực nhận; có IPv6 hay không?
- Private/public zones trùng tên (split-horizon), conditional forwarding và account/network path.
- Negative caching sau NXDOMAIN và các cache của app, OS, proxy hoặc service mesh.

**Không sửa cấu hình DNS production dựa trên kết quả từ một laptop không nằm cùng mạng.** Câu trả lời từ local resolver phụ thuộc vị trí, view, identity và đường kết nối.

## 5. TTL, cache, negative caching và hội tụ thay đổi DNS

Thay một DNS record không làm mọi client chuyển ngay. Cùng một thời điểm:

- Một instance giữ **TCP/TLS connection cũ** và không resolve lại.
- Instance khác giữ **positive DNS cache** theo TTL.
- Một client mới chỉ thấy **NXDOMAIN đã được negative-cache** từ trước khi record được tạo.
- Resolver A và B đang có **view khác nhau**, hoặc forwarding chain chỉ một bên cập nhật.
- Một số client ưu tiên AAAA/IPv6, số khác chọn A/IPv4 hoặc thực hiện Happy Eyeballs.

### 5.1. Tại sao ảnh hưởng chỉ ở pod mới?

Giả sử pod cũ giữ kết nối tới API vendor; pod mới cần resolve hostname. Khi DNS forwarding suy giảm, pod mới không tạo được connection, còn pod cũ vẫn gọi qua connection có sẵn. Nếu chỉ kiểm tra pod cũ, đội có thể bỏ sót **startup-time dependency**.

### 5.2. Đo hiệu quả thay đổi DNS đúng cách

| Phép đo | Cần xem |
| --- | --- |
| **Resolver-level answers** | Câu trả lời A/AAAA, RCODE, TTL tại các resolver phục vụ production |
| **Client-level name resolution** | Ứng dụng/library thực dùng resolver nào, có cache riêng không? |
| **Connection reuse** | Kết nối giữ bao lâu, có còn trỏ IP cũ không? |
| **Traffic destination** | Request thực chảy tới IP/region nào sau thay đổi? |
| **End-to-end journey** | Hành trình có đúng ở từng cohort, không chỉ lookup thành công |
| **Error during convergence** | Tỷ lệ DNS/connect/TLS errors theo thời gian |

TTL thấp không bảo đảm mọi client luôn tôn trọng hoàn toàn: ứng dụng, proxy, connection pool và resolver có cơ chế khác. **Không hứa thời gian chuyển vùng bằng đúng TTL** nếu chưa đo hành vi client.

### 5.3. Rủi ro khi flush cache hoặc ép resolver

Flush DNS cache toàn cụm hay thay resolver có thể gây **thundering herd**, tăng tải DNS và che dấu nguyên nhân. Thay record cho mọi consumer có thể làm lỗi lan rộng. Cần scope, owner, phê duyệt, phép kiểm tra trước/sau và stop condition. Trong incident, thử theo **một pod/canary/read-only** trước khi xét thay đổi diện rộng nếu phù hợp.

## 6. Quy trình kiểm tra DNS từ cùng môi trường bị lỗi

Một phép kiểm tra DNS có giá trị khi ghi được **nguồn truy vấn, resolver, QNAME, QTYPE, thời điểm, kết quả và nơi client thật chạy**.

### 6.1. Trình tự

1. **Xác minh lỗi lookup từ app:** exception class, hostname thực và request/correlation ID, không đoán dựa vào 504.
2. **Chọn vị trí thử tương đồng:** cùng region/network/namespace/pod role hoặc máy chẩn đoán được ủy quyền.
3. **Quan sát resolver client dùng:** OS config, stub, proxy, CoreDNS/forwarder và caching layer.
4. **Thử đúng QNAME và record types:** A, AAAA, CNAME khi liên quan, với resolver mặc định và resolver cụ thể đã được cho phép.
5. **So sánh nhiều nguồn:** pod cũ/pod mới, region A/B, resolver A/B; ghi sự khác biệt trong env, cache và egress.
6. **Kiểm tra resolver chain:** Nếu authoritative trả đúng nhưng recursive sai, nghi cache/forwarder/validation; nếu tất cả sai, xem zone/delegation/chính sách.
7. **Ghi bằng chứng và owner:** RCODE, TTL, response time, source, timestamp và test giới hạn.

### 6.2. Ví dụ lệnh chẩn đoán read-only (minh họa)

Các tên **api.example.invalid** và **192.0.2.53** là placeholder, không phải endpoint đang hoạt động. Chỉ chạy trong môi trường được phép, không chứa token/secret. Lệnh có thể cần điều chỉnh theo OS và công cụ thực tế.

~~~sh
# Xem record qua resolver mặc định (phép thử DNS, không xác nhận HTTP)
dig api.example.invalid A
dig api.example.invalid AAAA

# So sánh với một resolver được tổ chức cho phép truy vấn
dig @192.0.2.53 api.example.invalid A

# Quan sát RCODE, answer/TTL và thời gian từ đầu ra của dig
dig +time=2 +tries=1 api.example.invalid A

# Kiểm tra lời giải tên theo giao diện hệ điều hành, nếu có
getent ahosts api.example.invalid
~~~

**Giới hạn quan trọng:**

- **dig** thường truy vấn DNS trực tiếp; **getent** đi qua cơ chế phân giải của OS (NSS trên Linux) nên có thể khác app runtime.
- Không dùng **dig +trace** như phép chuẩn cho private/split-horizon zone; truy vấn authoritative trên Internet có thể không biết vùng private.
- Truy vấn một resolver công cộng khác có thể **không đại diện production**, thậm chí làm lộ tên nội bộ; chỉ dùng resolver được phép và đúng view.
- Không dùng **/etc/hosts override** hoặc ép ứng dụng đổi IP production để “đi đường tắt” khi chưa có thẩm quyền, kiểm tra TLS/SNI và phụ thuộc dữ liệu.
- Một câu trả lời DNS hợp lệ **không chứng minh** kết nối TCP/TLS hoặc kết quả nghiệp vụ đã thành công.

### 6.3. Mẫu bảng kết quả DNS

| Nguồn thử | Resolver | QNAME/QTYPE | RCODE | Answer/TTL | Thời gian | Kết luận giới hạn |
| --- | --- | --- | --- | --- | --- | --- |
| Pod cũ region A | Resolver nội bộ A | api.../A | NOERROR | IP cũ, TTL còn | 12 ms | Có thể dùng cache/route cũ |
| Pod mới region A | Resolver nội bộ A | api.../A | SERVFAIL | Không có | 210 ms | Cần điều tra forwarding/validation |
| Pod mới region B | Resolver nội bộ B | api.../A | NOERROR | IP mới | 18 ms | Vùng B khác; chưa chứng minh provider khỏe |

Số liệu chỉ là giả định. Dùng **bản ghi thực, kèm timestamp và scope** trong incident record; không gửi hostname hoặc IP riêng tư ra kênh công khai nếu policy không cho phép.

## 7. TLS: Kết nối được không đồng nghĩa đã xác thực được

TLS tạo kênh bảo vệ và xác thực danh tính ở mức phù hợp. Với HTTPS thông thường, TLS handshake gồm thương lượng phiên bản/cipher, trình bày chứng thư máy chủ, xác minh chuỗi tin cậy và hostname; các triển khai có thể sử dụng **SNI**, **ALPN**, session resumption và **mutual TLS (mTLS)** để xác thực client.

### 7.1. Những kiểm tra TLS thường gặp

| Thành phần | Vai trò | Lỗi thường thấy |
| --- | --- | --- |
| **SNI (Server Name Indication)** | Giúp server/proxy chọn virtual host và chứng thư theo hostname | Trả cert sai hostname hoặc route nhầm |
| **Certificate hostname / SAN** | Xác minh tên đích khớp chứng thư | Hostname mismatch |
| **CA chain/trust store** | Xác thực người ký/chứng thư tin cậy | Unknown CA, missing intermediate, trust store quá cũ |
| **Certificate validity** | Chứng thư trong thời gian hợp lệ | Expired, not yet valid; clock lệch |
| **TLS version/cipher suites** | Hai bên thống nhất thuật toán và phiên bản hỗ trợ | Protocol version/cipher mismatch |
| **ALPN** | Chọn giao thức ứng dụng (h2, http/1.1, v.v.) | Đàm phán/proxy không tương thích |
| **mTLS client certificate** | Server yêu cầu định danh client | Client cert thiếu/hết hạn, private key/quyền sai |
| **Revocation/OCSP theo policy** | Xử lý trạng thái thu hồi chứng thư nếu triển khai | Stapling, reachability, validation policy issue |
| **Session reuse/resumption** | Giảm chi phí handshake | Lỗi chỉ ở kết nối mới hoặc sau rotation |

**TLS handshake success chưa chứng minh HTTP API thành công.** Server có thể trả 403 vì account không có quyền; provider có thể 5xx; DB nội bộ vẫn có thể ghi thất bại.

### 7.2. SNI và Host header khác nhau

- **SNI** được gửi trong TLS handshake để chọn danh tính/virtual host trước HTTP.
- **HTTP Host header hoặc :authority** thuộc lớp HTTP, có thể được gửi sau TLS và dùng để route request.

Một proxy có thể thiết lập TLS tới một tên và gửi Host/:authority khác. Việc chỉ thay Host header không tự sửa được lỗi chứng thư nếu SNI/hostname dùng để xác minh vẫn sai. Khi chẩn đoán, cần biết **hostname dùng cho TLS verification, SNI, địa chỉ kết nối và authority của HTTP**; không tắt certificate verification để vượt qua lỗi.

### 7.3. Vì sao lỗi TLS chỉ xuất hiện sau rollout?

Pod cũ có TLS session hoặc trust store khác; pod mới sử dụng base image CA bundle mới/cũ hơn; proxy thay SNI/ALPN; client SDK đổi TLS stack hoặc provider mới rotate certificate. Nếu chỉ “kiểm tra cert hết hạn chưa”, có thể bỏ lỗi **CA chain, hostname, mTLS policy hoặc ALPN**.

### 7.4. Ghi đúng nơi TLS kết thúc

Một request có thể đi:

**Client —TLS→ Edge —TLS hoặc HTTP→ App —TLS→ Egress Proxy —TLS→ Provider**.

Mỗi đoạn có **certificate, trust store, SNI, client identity và owner riêng**. Lỗi TLS trên **app → provider** không phải lỗi chứng thư public của **client → edge**. Sơ đồ runbook cần ghi rõ **đoạn kết nối** để không điều tra nhầm.

## 8. Quy trình kiểm tra TLS an toàn

### 8.1. Bước kiểm tra

1. Xác định **hostname thực, IP đã resolve, port, source region, proxy route, TLS termination point**.
2. Phân biệt **DNS/connect failure** với TLS alert/verification failure; nếu TCP chưa nối được, chưa kết luận certificate.
3. Ghi **SNI, tên cần verify, certificate SAN/issuer/expiry, chain và trust store của client**.
4. Kiểm tra **TLS version, cipher, ALPN, mTLS requirements** tương ứng hợp đồng.
5. So sánh stable/canary, pod cũ/mới và phiên bản runtime có kiểm soát.
6. Kiểm tra mốc rotation certificate/CA, system clock/NTP và các thay đổi gateway/proxy.
7. Thử trên nguồn **được ủy quyền, read-only**, giữ TLS verification đúng chính sách và log không chứa secret.

### 8.2. Ví dụ lệnh tham khảo

~~~sh
# Ví dụ khám phá TLS cho hostname được phép; không gửi credential.
# Thay <HOST> và <PORT> bằng đích đã được phê duyệt.
openssl s_client -connect api.example.invalid:443 -servername api.example.invalid -verify_return_error

# Kiểm tra hostname chứng thư nếu phiên bản OpenSSL hỗ trợ.
openssl s_client -connect api.example.invalid:443 -servername api.example.invalid -verify_hostname api.example.invalid -verify_return_error
~~~

**Lưu ý:** s_client dùng trust store/cách kiểm tra của chính công cụ OpenSSL, **không nhất thiết giống** Java, Go, Node, trình duyệt, sidecar hay SDK ứng dụng. Kết quả “Verify return code: 0” từ công cụ **không thay thế** phép thử TLS của client thật, nhất là khi mTLS/proxy/ALPN khác nhau. Một số môi trường dùng proxy bắt buộc nên kết nối trực tiếp từ máy test có thể không đi cùng đường production.

### 8.3. Những việc không làm để “sửa nhanh” TLS

- Không dùng tùy chọn **bỏ qua TLS certificate verification** trong production chỉ để đạt một HTTP 200.
- Không copy private key/client certificate vào chat, ticket, log hoặc máy cá nhân.
- Không thay trust root toàn hệ thống hoặc mở cấu hình mTLS mà không có thẩm quyền và đánh giá blast radius.
- Không ép IP/Host/SNI khác nhau để “đánh lừa” gateway khi chưa được Security và service owner phê duyệt.
- Không coi thay certificate là vô hại nếu có service mesh/shared ingress và nhiều consumer chung.

Khi certificate của vendor có vấn đề thật, cần vendor liaison xử lý và cân nhắc biện pháp **giảm chức năng an toàn**, không đánh đổi bảo mật để che incident.

## 9. Kết nối mạng: TCP, QUIC và những lỗi khác nhau

Sau DNS, client cần **đường truyền tới địa chỉ đích**. Với HTTP/1.1 hoặc HTTP/2 phổ biến, kết nối thường dùng TCP; HTTP/3 dùng QUIC trên UDP. Các mô hình lỗi khác nhau; không áp dụng câu “TCP connect thành công” cho mọi request QUIC.

### 9.1. TCP connect không phải phản hồi ứng dụng

- **SYN timeout:** Không thấy hoàn tất bắt tay TCP trong budget; có thể do packet loss, firewall drop, route, server không reachable hoặc quá tải.
- **Connection refused (RST khi connect):** Đầu đích hoặc thiết bị trung gian chủ động từ chối; gợi ý không có listener hoặc chính sách từ chối, nhưng cần biết **ai tạo RST**.
- **Connection reset sau khi đã nối:** Server/proxy/firewall hoặc endpoint có thể đóng; cần kiểm tra lúc xảy ra và ai phát reset.
- **Kết nối tồn tại nhưng không có response:** Có thể server queue, app lock, proxy buffering, pool starvation hoặc client timeout; mạng “ping được” không giải thích nghiệp vụ.
- **Packet loss/retransmission:** Làm tăng tail latency, có thể theo AZ, route, MTU/path hoặc load; cần telemetry phù hợp.

**Ping/ICMP thành công không chứng minh TCP 443 hoạt động**, vì ICMP khác policy và đường xử lý; **ping thất bại không chứng minh API không reachable** vì ICMP có thể bị chặn hợp lệ.

### 9.2. QUIC/HTTP/3

QUIC dùng UDP và tích hợp bảo mật TLS 1.3 theo cơ chế giao thức, nên không phải “TCP connect rồi TLS handshake” như HTTP/2 trên TCP. Khi HTTP/3 thất bại nhưng HTTP/2 thành công, kiểm tra **UDP filtering, QUIC policy, proxy support, ALPN và fallback behavior**. Không mặc định chuyển sang HTTP/2 luôn an toàn hoặc hỗ trợ mọi tính năng giống nhau; cần kiểm tra contract và client thực.

### 9.3. Đường đi có thể không đối xứng

Request đi qua egress A, phản hồi về route khác; stateful firewall/NAT có thể gây reset hoặc drop. Một API ngoài có thể chỉ reachable từ subnet/egress IP nằm trong allowlist. Khi thử từ laptop cá nhân hoặc một runner CI khác, không có nghĩa ứng dụng production có cùng khả năng kết nối.

## 10. NAT, firewall, conntrack và connection pool

Một phụ thuộc ngoài có thể báo “timeout”, nhưng nguyên nhân nằm ở **tài nguyên đường ra chung** của tổ chức.

### 10.1. Những điểm nghẽn thường gặp

| Nguồn | Cơ chế | Biểu hiện |
| --- | --- | --- |
| **NAT port exhaustion** | Quá nhiều kết nối/tổ hợp đích tiêu thụ cổng nguồn khả dụng | Connect timeout/reset tăng khi concurrency cao |
| **Conntrack table pressure** | Thiết bị/node thiếu chỗ theo dõi phiên | Packet drop hoặc kết nối thất thường |
| **Firewall/ACL** | Quy tắc mới chặn nguồn/đích/port | Chỉ một subnet/region bị lỗi, có thể timeout hoặc rejected |
| **Proxy connection cap** | Shared proxy hết số phiên/backend connection | 503/502/timeout ở một số consumer |
| **Client pool exhaustion** | Thread/connection pool không cấp được kết nối đúng hạn | Chờ lấy pool connection, upstream chưa nhận request |
| **Ephemeral port pressure** | Client không còn nguồn port cho những connection mới | Lỗi connect/bind tùy runtime/OS |
| **DNS/proxy sidecar overload** | Shared sidecar/resolver bão hòa | Tail latency cao cho nhiều dependency |
| **MTU/path issue** | Một số payload hoặc handshake gói lớn thất bại | Kết nối nhỏ thành công, request lớn treo |

### 10.2. Phân biệt “chờ pool” với “chờ nhà cung cấp”

Giả sử HTTP client timeout sau 3 giây nhưng 2,7 giây đầu **chờ connection pool nội bộ**, rồi 0,3 giây dành cho provider. Log tổng ghi “PSP timeout” sẽ khiến đội điều tra sai. Telemetry cần tách:

**pool_wait → DNS (khi cần) → connect → TLS → request_write → server/first_byte → response_read → business_commit**.

Đôi khi DNS/connect/TLS được thực hiện **lúc tạo connection** chứ không mỗi request, nên cần quan sát cả **connection lifecycle** và **request lifecycle**.

### 10.3. Đánh giá shared egress

Nếu nhiều ứng dụng gọi API bên ngoài đều timeout sau một thay đổi NAT, đây là **candidate common-mode failure**. Nhưng không tự kết luận tất cả vendor hỏng: đo theo egress IP, subnet, AZ, NAT metrics, connection churn, retries và các nguồn API không liên quan. IC cần gọi **Network/Platform owner** và các consumer owners để đo riêng impact người dùng.

## 11. HTTP/1.1, HTTP/2, gRPC và connection reuse

Một client có thể mở nhiều kết nối HTTP/1.1, multiplex nhiều stream trên HTTP/2 hoặc dùng gRPC với deadline và status riêng. Khi lỗi:

- **HTTP/2 stream reset** khác với TCP connection reset; có thể một stream lỗi trong khi connection còn hoạt động.
- **gRPC DEADLINE_EXCEEDED** là trạng thái client/server về deadline, **không tự chỉ ra pha mạng hay commit state**.
- **Connection reuse** làm một request mới dùng connection cũ tới IP/endpoint cũ dù DNS record đã đổi.
- **Idle timeout** của LB, proxy, server và client không đồng bộ có thể gây reset ở request đầu trên connection lâu không dùng.
- **GOAWAY/draining** có thể là phần bình thường của rollout, nhưng nếu client retry không an toàn có thể ảnh hưởng nghiệp vụ.
- **Head-of-line blocking** và giới hạn stream/connection có thể làm tail latency tăng dù server upstream không quá tải toàn cục.

**Không chuyển client giữa HTTP/1.1, HTTP/2 và HTTP/3 như một phép sửa tùy tiện** khi chưa biết hợp đồng, proxy và đường đo. Đối với gRPC, ghi method, deadline, status code, trailers và stream lifecycle.

## 12. Timeout là nhiều đồng hồ, không phải một con số

Mỗi lớp có thể có một timeout khác nhau:

| Timeout/deadline | Mục đích | Khi hết hạn có thể thấy |
| --- | --- | --- |
| **DNS lookup timeout** | Giới hạn chờ tên miền | DNS timeout/lookup failure |
| **Pool acquisition timeout** | Giới hạn chờ lấy client connection | Pool exhausted/lease timeout |
| **Connect timeout** | Giới hạn thiết lập transport | Connect timeout, route/ACL issue hypothesis |
| **TLS handshake timeout** | Giới hạn thương lượng/xác minh TLS | Handshake timeout/error |
| **Write timeout** | Giới hạn gửi request body | Partial send hoặc connection broken |
| **Response-header / first-byte timeout** | Giới hạn chờ phản hồi đầu | Read/response timeout, backend/proxy processing hypothesis |
| **Read/idle timeout** | Giới hạn khoảng trống nhận dữ liệu | Stream idle timeout; có thể response một phần |
| **Per-attempt timeout** | Giới hạn một lần thử | Retry có thể lặp nếu policy cho phép |
| **Overall deadline** | Giới hạn tổng thời gian một operation/request | DEADLINE_EXCEEDED hoặc app-level timeout |
| **Gateway/ingress timeout** | Bảo vệ một hop trung gian | 504 do gateway/proxy phát ra |
| **Business deadline** | Giới hạn người dùng có thể chờ hoặc hạn xử lý nghiệp vụ | Request có thể bị từ chối/degrade dù API vẫn hoàn tất muộn |

### 12.1. Mối quan hệ giữa các đồng hồ

**Overall deadline** bao trùm cả local queue, DNS/connect/TLS, nhiều attempts, backoff và ghi kết quả. Đặt mọi hop timeout bằng 30 giây có thể làm request trải qua **nhiều lần 30 giây**, vượt thời gian người dùng có thể chờ.

Ví dụ giả định một hành trình có **deadline 6 giây**:

- App validation + pool wait: 0,5 giây.
- DNS/connect/TLS khi cần: 1 giây.
- Provider attempt: 3 giây.
- Budget cho cập nhật DB/response: 1 giây.
- Biên dự phòng: 0,5 giây.

Không phải mọi request đều theo thứ tự thời gian cố định, và các budget không đơn giản cộng đúng với tail latency ở thực tế. Nhưng **tổng tối đa hợp lý** phải không vượt mục tiêu hành trình khi có thể. Không đặt timeout con bằng nguyên deadline cha rồi cho phép nhiều retry nối tiếp vô giới hạn.

### 12.2. Phân biệt timeout với cancellation

Client có thể **hủy chờ** khi hết deadline, nhưng provider hoặc DB có thể **vẫn đang xử lý** nếu protocol/ứng dụng không bảo đảm cancellation lan truyền và được tôn trọng. Một request bị client cancel không phải bằng chứng provider rollback transaction. Với nghiệp vụ có side effect, phải có **status query, idempotency và reconciliation**.

## 13. Thiết kế timeout budget cho đường nhiều dịch vụ

Giả sử hành trình tạo đơn gồm:

**Edge → Checkout → Payment Adapter → PSP → Order Database → client response.**

Nếu Edge có deadline 8 giây nhưng Checkout gọi Payment Adapter với timeout 10 giây, một kết quả muộn của Payment Adapter có thể đến **sau khi Edge đã ngừng chờ**. Khi đó người dùng thấy timeout, trong khi PSP đã chấp thuận và Order DB có thể đã/đang commit.

### 13.1. Nguyên tắc budget từ trên xuống

1. **Đặt deadline end-to-end** theo kết quả người dùng/SLO và giới hạn sản phẩm được duyệt.
2. **Phân bổ phần còn lại** cho từng hop, bao gồm queue wait, DNS/connect/TLS, xử lý upstream, ghi dữ liệu, phản hồi và biên dự phòng.
3. **Truyền deadline còn lại** tới child calls khi giao thức/SDK hỗ trợ; không tự tạo deadline mới dài hơn ở hop sâu.
4. **Dành khoảng cho kết thúc có kiểm soát**: ghi trạng thái UNKNOWN, durable event, trả lời rõ tình trạng cho người dùng.
5. **Ràng buộc retries vào cùng overall budget**, tính cả backoff, jitter và việc chờ pool.
6. **Tách read-only/idempotent và write-side-effect operations**; có thể dùng chính sách retry khác nhau.
7. **Đo latency distributions** và các phân đoạn, không chọn timeout chỉ từ mean latency.

### 13.2. Timeline minh họa khi budget lệch

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge (deadline 5s)
    participant A as Checkout (upstream 8s)
    participant P as PSP
    participant D as Order DB
    C->>E: Tạo đơn trả trước
    E->>A: Request
    A->>P: Authorize payment
    Note over P: PSP xử lý chậm
    E-->>C: 504 khi hết 5 giây
    P-->>A: Authorized sau 6 giây
    A->>D: Thử commit đơn
    Note over A,D: Client không còn chờ, trạng thái cuối có thể chưa rõ
~~~

Sơ đồ chỉ minh họa một trường hợp; khi client cancel, hệ thống có thể chặn/tiếp tục downstream theo thiết kế. **Không mặc định** PSP/DB chắc chắn hoàn tất như hình nếu chưa có chứng cứ.

### 13.3. Bảng kiểm budget

| Thành phần | Deadline/timeout phải biết | Chỉ số cần đo |
| --- | --- | --- |
| Client/mobile | User-facing timeout, chính sách retry | Tỷ lệ người dùng bấm lại, duplicate intent |
| Edge/API gateway | Request timeout, idle timeout, retry policy | 504 origin, upstream duration |
| Checkout | Overall deadline và thời gian chờ local | Request queue age, time remaining |
| Payment Adapter | Pool wait, connect/TLS, per-attempt và overall | Timing per phase, attempts/operation |
| PSP | Contracted timeout/latency, status query semantics | Provider request ID, processing state |
| Order DB | Transaction/lock timeout, commit semantics | Commit success, lock wait, transaction ID |

**Không có một timeout “chuẩn” cho mọi dịch vụ.** Hợp đồng provider, yêu cầu sản phẩm, phân phối tail latency và tính an toàn của retries quyết định giá trị cụ thể.

## 14. Retry, backoff, jitter và retry storm

Một lần timeout không nhất thiết được giải quyết bằng “thử thêm”. Khi nhiều lớp cùng retry, tổng attempts có thể tăng theo cấp số nhân.

### 14.1. Minh họa khuếch đại

Một request logic đi qua **Client → Checkout → Adapter → PSP**. Nếu client retry tối đa 3 lần, Checkout retry 3 lần cho mỗi attempt, Adapter retry 3 lần cho mỗi attempt, **một ý định có thể tạo tối đa 27 provider attempts** trong điều kiện xấu. Đây là ví dụ biên, không phải số đo mặc định.

| Tầng | Số lần tối đa minh họa | Tác động nếu không phối hợp |
| --- | --- | --- |
| Client | 3 | Người dùng thấy timeout nên thử lại |
| Checkout | 3 trên mỗi client attempt | Tăng số lần gọi Adapter |
| Adapter | 3 trên mỗi Checkout attempt | Tạo lưu lượng lớn tới PSP |
| Tổng tiềm năng | 3 × 3 × 3 = 27 | Tăng quota, 429 và nguy cơ side effect |

**Không phải cứ thêm backoff là an toàn.** Với payment, phải có idempotency key, phạm vi key và status query; khi trạng thái đã UNKNOWN, retry thường phải bị chặn hoặc xử lý qua flow reconciliation theo contract.

### 14.2. Thiết kế retries có kỷ luật

- **Retry budget thống nhất:** Một đường gọi có tổng số attempts/time budget, tránh nhiều tầng nhân nhau.
- **Exponential backoff với jitter:** Phân tán các lần thử, giảm đồng bộ tải.
- **Retry only on classified errors:** Lỗi DNS/TLS/401/invalid payload có thể không tự khỏi khi retry; 429 cần tôn trọng chỉ dẫn provider khi phù hợp.
- **Idempotency cho write operations:** Dùng cùng business intent ID/key, query status nếu không biết outcome.
- **Circuit breaker, bulkhead và concurrency limits:** Ngăn một dependency chậm chiếm hết thread/pool.
- **Metrics:** Original operations, retries, attempts, retry reason, provider 429, pool wait, outcome cuối.
- **Stop conditions:** Nếu tăng 429, pending payment, duplicated effects hoặc saturation, dừng tăng retry.

### 14.3. Kết luận về HTTP response sau timeout

Ngay cả khi retry trả **200**, không tự kết luận lần trước đã thất bại. Có thể cả hai attempts đã được chấp thuận nếu hệ thống không bảo đảm idempotency. Khi xác nhận phục hồi, cần **đối soát giao dịch, đơn hàng, webhook và tác dụng phụ**.

## 15. Phân biệt lỗi HTTP 502/503/504 và timeout transport

### 15.1. Truy đúng nguồn trả mã

| Điều nhìn thấy | Có thể xảy ra ở đâu | Câu hỏi |
| --- | --- | --- |
| **502 Bad Gateway** | Gateway/proxy gặp upstream response không hợp lệ hoặc lỗi kết nối | Gateway nào tạo mã, upstream có thật sự gửi HTTP không? |
| **503 Service Unavailable** | App/gateway/provider quá tải, unavailable, circuit open | Có ai chủ động từ chối; quota hay capacity? |
| **504 Gateway Timeout** | Một gateway/proxy không nhận response đúng hạn | Hop proxy nào, deadline nào, provider có thấy request không? |
| **Client read timeout exception** | SDK không nhận byte/response trong thời hạn | Có HTTP response provider hay chỉ exception local? |
| **Connection reset/broken pipe** | Socket bị đóng trong khi gửi/đọc | Đóng ở proxy, server hay network; request đã gửi đủ chưa? |
| **gRPC DEADLINE_EXCEEDED** | Deadline của RPC hết hạn | Deadline ở client/server nào; side effect cuối ra sao? |

Không có quy tắc “504 nghĩa là vendor timeout” hoặc “502 nghĩa là provider 502”; các gateway và SDK có thể **dịch lỗi**. Log cần ghi **error_origin, proxy_upstream_status, provider_response_observed, transport_phase, elapsed time**.

### 15.2. Một dòng log chưa đủ

**Không đạt:** “Payment provider error: 504.”

**Có ích hơn:** “09:17:32+07, region A, sdk v3, source egress X, logical_operation=authorize, attempt=2, DNS=12ms, pool_wait=80ms, connect=31ms, TLS=70ms, response_wait=2100ms, overall_deadline=2300ms, provider_http_response_observed=false, error_origin=client_read_timeout, transaction_status=UNKNOWN.”

Ví dụ trên mô tả lỗi **read timeout cục bộ**, không nói PSP đã phát HTTP 504. Các giá trị minh họa; trong hệ thống thật cần xác minh tính chính xác của instrumentation, clock và timing boundaries.

## 16. Quan sát đa tầng: từ client tới kết quả nghiệp vụ

### 16.1. Mô hình bốn cấp

| Cấp | Mục tiêu | Tín hiệu |
| --- | --- | --- |
| **User journey** | Xác định severity và kết quả cần khôi phục | Login mới hợp lệ, checkout completion, tạo lịch đúng, SMS delivered theo cam kết |
| **Application/SDK** | Đo phase, config và hành vi tự khuếch đại | Error origin, attempts, pool wait, DNS/connect/TLS/read, circuit state |
| **Network/provider** | Định vị egress, route, endpoint và tình trạng bên ngoài | Resolver RCODE, NAT metrics, firewall drop, TLS alerts, vendor status/request ID |
| **Data/callback** | Xác định side effects và hậu quả tồn | Provider ledger, DB commit, idempotency, webhook age, DLQ |

Một dashboard không đủ. **User SLI** xác định tác động; các tầng còn lại giúp khoanh vùng và chọn biện pháp; **data/callback SLI** ngăn tuyên bố recovered sai.

### 16.2. Nhãn phân đoạn cần có

- service_id, environment, version/config_revision;
- region, AZ, subnet hoặc egress route;
- dependency_id, endpoint/API method, vendor account/tenant;
- connection reuse vs new connection;
- source pod/node và thời gian từ lúc khởi động;
- IP family IPv4/IPv6 nếu có;
- error origin, DNS RCODE, transport phase;
- protocol version h1/h2/h3, TLS version/ALPN khi có giá trị;
- retry attempt index, overall deadline, timeout category;
- business operation class và outcome state;
- metrics freshness/coverage, sample count.

**Tránh nhãn metric cardinality cao:** Không dùng raw transaction ID, user ID, email, token hoặc request ID làm metric label. Với chi tiết per-request, dùng structured logs/traces có quyền truy cập phù hợp và correlation được bảo vệ.

### 16.3. Theo dõi độ mới dữ liệu

Collector lỗi có thể khiến dashboard **đứng yên với trạng thái xanh**. Ghi:

1. Last sample timestamp và ingest delay;
2. sampling coverage, missing spans/regions;
3. counter reset/cold start, low traffic cohort;
4. clock synchronization giữa client, proxy, provider;
5. nguồn đo độc lập nếu telemetry chính không tin cậy.

Không dùng “không thấy lỗi” như bằng chứng khỏe khi không chắc **đã quan sát được yêu cầu thực**.

## 17. Mẫu sự kiện đo phase cho một đường gọi

Đoạn YAML minh họa schema **log/tracing đã được lọc nhạy cảm**, không phải cấu hình collector có thể dùng trực tiếp:

~~~yaml
dependency_call:
  event_version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-245
  service_id: payment-adapter
  environment: production
  region: region-a
  release: sdk-v3
  dependency_id: psp-a
  endpoint_class: payment-authorization

  routing:
    hostname_class: approved-provider-host
    ip_family: ipv4
    egress_route_id: egress-a
    reused_connection: false

  timing_ms:
    pool_wait: 80
    dns: 12
    connect: 31
    tls_handshake: 70
    request_write: 6
    first_byte_wait: null
    observed_response_wait: 2100
    total_elapsed: 2299
    overall_deadline: 2300

  dns:
    qtype: A
    rcode: NOERROR
    resolver_class: internal-recursive
  tls:
    verification_status: SUCCESS
    sni_class: provider-host
    alpn: h2
    mutual_tls: false

  result:
    provider_http_response_observed: false
    application_http_status_emitted: 504
    error_origin: client_read_timeout
    business_operation_status: UNKNOWN
    logical_operation_count: 1
    attempt_number: 2
    idempotency_reference_present: true
    reconciliation_required: true

  evidence:
    trace_ref: "<protected trace reference>"
    provider_request_ref: "<protected reference or unavailable>"
    clock_and_data_freshness_verified: true
~~~

**Giới hạn ví dụ:** Bộ số timing có thể không cộng chính xác như stopwatch vì instrumentation có overlapping intervals, connection reuse hoặc asynchronous operations. Trong triển khai thật, phải định nghĩa mỗi trường và không buộc giá trị âm/0 để lấp phần không đo được. Với phase chưa bắt đầu hoặc không có phép đo, dùng **null/NOT_OBSERVED**, không coi là 0 ms.

### 17.1. Nếu client tái dùng connection?

Khi reused_connection=true, DNS/connect/TLS của **request hiện tại** thường không diễn ra mới; không được kết luận “DNS khỏe 0 ms”. Cần dùng metric connection creation và resolver health riêng để kiểm tra khả năng lập kết nối mới, nhất là khi rollout/autoscale/failover.

## 18. Công cụ chẩn đoán read-only và giới hạn của chúng

Không nhất thiết một hệ điều hành có đủ mọi công cụ. Người trực nên biết **khả năng và giới hạn** của từng cách kiểm tra, thay vì copy lệnh thay đổi production từ Internet.

### 18.1. Bảng công cụ

| Công cụ/nguồn | Kiểm tra tốt | Không chứng minh |
| --- | --- | --- |
| **dig/nslookup** | DNS record, RCODE, TTL từ resolver được chỉ định | Ứng dụng dùng đúng resolver đó hoặc TLS/API khỏe |
| **getent / OS resolver diagnostics** | Cơ chế phân giải tên theo OS ở môi trường tương ứng | Runtime app cache/sidecar luôn giống OS |
| **curl -v / timing** | DNS/connect/TLS/HTTP trên một đường thử với cấu hình rõ | Provider đã commit business transaction, app SDK giống hệt curl |
| **openssl s_client** | TLS handshake/certificate/chain/SNI/ALPN trên đường thử | mTLS/proxy/trust store của SDK thật giống kết quả |
| **ss / netstat** | Socket states, connections và local pressure | Route toàn mạng hoặc provider khỏe |
| **Traceroute/mtr theo policy** | Hints về đường hop và loss/latency | ICMP hop loss tự động đồng nghĩa request TCP lỗi |
| **Cloud NAT/Firewall metrics** | Quota, dropped packets, connection pressure | Ảnh hưởng trực tiếp một business operation |
| **Service mesh/proxy stats** | Upstream reset, response flags, pending requests, circuit state | Trạng thái ledger/provider đã commit |
| **Distributed traces** | Timings/spans và causal context có instrumentation | Toàn bộ traffic nếu sampling/trace gaps |
| **Vendor request/status API** | Transaction/account status theo contract | Order DB/notification đã đúng |

### 18.2. Ví dụ kiểm tra HTTPS không có side effect

Các lệnh sau **minh họa syntax**. Chỉ dùng endpoint health/read-only hoặc synthetic đã được phê duyệt; không bao gồm authorization headers, token, customer payload. Không dùng request POST/payment thật để “test connection”.

~~~sh
# GET vào một endpoint chỉ đọc do tổ chức/nhà cung cấp cho phép
curl --verbose --connect-timeout 3 --max-time 8 https://api.example.invalid/health

# In timing từ curl khi phiên bản hỗ trợ các biến tương ứng.
# Phải xem -w docs của phiên bản curl trước khi dùng.
curl --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  --connect-timeout 3 --max-time 8 https://api.example.invalid/health
~~~

**Giải thích:** Các biến timing của curl thường là **mốc tích lũy từ đầu request**, không phải mọi biến đều là “thời lượng phase độc lập”. Ví dụ gần đúng: DNS duration ~ time_namelookup; connect increment ~ time_connect − time_namelookup; TLS increment ~ time_appconnect − time_connect; server/first-byte gồm nhiều phần khác. Khi có proxy, connection reuse, HTTP/3 hoặc redirect, mốc này phải được hiểu theo đường thực.

**Không dùng curl -k/--insecure, không gửi token vào câu lệnh lộ trong shell history**, và không cho rằng GET /health của vendor luôn được phép hoặc phản ánh API business. Với production, có thể dùng **approved synthetic endpoint và SDK instrumentation** thay cho CLI.

### 18.3. HEAD, GET và status code có thể khác

Một số API chỉ hỗ trợ GET/POST, không hỗ trợ HEAD; nếu thử HEAD và nhận 405, **không phải provider outage**. Một health endpoint 200 không bảo đảm payment authorize hoạt động. Tránh chọn một phép thử có semantics khác rồi kết luận toàn bộ tích hợp khỏe.

## 19. Thử so sánh có kiểm soát mà không gây sự cố mới

### 19.1. Các cặp so sánh giúp phân biệt lỗi

| So sánh | Nếu khác biệt | Yếu tố gây nhiễu cần kiểm tra |
| --- | --- | --- |
| **Pod cũ vs pod mới** | Cache/connection reuse, image, CA bundle, DNS config, startup dependency | Node/AZ, traffic, account, app version |
| **Region A vs B** | Resolver/egress/network/provider endpoint theo vùng | Account, quota, release, IP family, dữ liệu |
| **Stable vs canary SDK** | Regression trong timeout/pool/TLS settings | Feature flags, cohort, traffic mix |
| **Một API ngoài vs các API ngoài khác qua cùng egress** | Shared network path có thể lỗi | DNS, protocol, auth, lượng tải khác |
| **Client SDK vs synthetic approved** | Phân biệt config/runtime với đường chung | Credentials, TLS trust, SNI, proxy, method |
| **IPv4 vs IPv6 theo thiết kế** | Dual-stack path có thể khác | DNS AAAA, client choice, network policy |
| **Fresh DNS lookup vs reused connection** | Lỗi resolver/connection establishment có thể ẩn | Version, pool, cache và age |

### 19.2. Quy trình thử

1. Đặt **giả thuyết có thể bác bỏ**: “Nếu DNS forwarding region A lỗi thì pod mới A sẽ có SERVFAIL, trong khi pod cũ reuse connection vẫn có thể thành công”.
2. Xác định **biến cần giữ tương đồng**: hostname, API method, account, workload, source network.
3. Chọn **phép thử an toàn nhất**: read-only query, synthetic không side effect, log/tracing hiện có.
4. Ghi **phạm vi và thời điểm**; không lộ bí mật hoặc PII.
5. Xác nhận telemetry đủ mới và công cụ đo không bị chung failure domain đang thử.
6. Đánh dấu kết quả **CONFIRMED/CREDIBLE/HYPOTHESIS/UNKNOWN**, cùng giới hạn.
7. Chỉ quyết định thay đổi production theo **runbook, quyền, stop conditions và impact**.

Nếu không thể thử một nhánh an toàn, ghi **NOT TESTED** và chuyển cấp chủ sở hữu; không thao tác nguy hiểm chỉ để có kết luận.

## 20. Tránh các chẩn đoán sai phổ biến

| Quan sát | Kết luận vội cần tránh | Kiểm tra có giá trị hơn |
| --- | --- | --- |
| Lookup thành công từ laptop | DNS trong pod production khỏe | Resolver trong pod/node, split-horizon, cache |
| Ping đến IP thành công | TCP 443/TLS/HTTP hoàn tất | App-level reachability và từng phase |
| TLS handshake thành công từ OpenSSL | SDK đã xác thực được | Trust store, mTLS, SNI/ALPN của SDK |
| curl health 200 | Tạo payment/đơn thành công | Synthetic business path, idempotency, reconciliation |
| HTTP 504 ở Edge | Vendor timeout | 504 origin, gateway timeout và upstream trace |
| Không có DNS error trong logs | DNS chắc chắn không lỗi | Cache/reuse, resolver metrics, app log coverage |
| Chỉ pod mới lỗi | Release code mới có bug | Startup-time DNS/KMS/cert dependency |
| B tăng tải sau failover | A đã ngừng ghi và mọi dữ liệu ở B đúng | Replication, fencing, writer ownership, session |
| Timeout hết khi tăng budget | Upstream khỏe | User latency, pool pressure, pending operations, backpressure |
| Provider status xanh | Toàn bộ API/region/account khỏe | Client-side user SLI, vendor-specific IDs, scope |
| DNS TTL đặt 30 giây | Traffic hội tụ đúng 30 giây | Connection reuse, cache, resolver và routing thực |
| 429 từ vendor | Vendor bị sự cố | Original QPS, attempts, account quota và throttling contract |

**Kỷ luật bằng chứng** giúp tổ chức không “sửa” bằng các thao tác gây nguy cơ cao: tắt TLS verification, flush toàn bộ DNS, tăng retry, đổi provider khi trạng thái payment chưa rõ hoặc mở quyền network không giới hạn.

## 21. Cây quyết định xác định pha lỗi

~~~mermaid
flowchart TD
    A["Hành trình người dùng lỗi/timeout"] --> B["Xác minh impact, scope và freshness"]
    B --> C{"Client có resolve đúng hostname/IP không?"}
    C -->|"Không"| D["DNS: QNAME/QTYPE/RCODE/cache/forwarder/region"]
    C -->|"Có / reuse connection"| E{"Transport connection established?"}
    E -->|"Không"| F["Connect: route/firewall/NAT/port/pool/QUIC"]
    E -->|"Có"| G{"TLS authenticated (nếu dùng TLS)?"}
    G -->|"Không"| H["TLS: chain/hostname/SNI/mTLS/ALPN/clock"]
    G -->|"Có"| I{"Provider HTTP response observed?"}
    I -->|"Không"| J["Write/read timeout: hop, deadline, queue, proxy"]
    I -->|"Có"| K["Xem response origin/status/contract, không gán mọi lỗi vendor"]
    D --> L["Ghi hypothesis + owner + test an toàn"]
    F --> L
    H --> L
    J --> L
    K --> L
    L --> M{"Operation có side effect/trạng thái UNKNOWN?"}
    M -->|"Có"| N["Giữ ID; idempotency và reconciliation, không retry mù"]
    M -->|"Không"| O["Đánh giá giảm tác động theo runbook, quyền, stop conditions"]
    N --> P["IC điều phối impact/mitigation/communication"]
    O --> P
    P --> Q["Xác minh end-to-end, dữ liệu, queue và các cohort"]
~~~

**Lưu ý về connection reuse:** Khi client tái sử dụng connection cũ, không cần resolve/TCP/TLS lại cho mỗi request. Nhánh “đã có connection” **không đủ để loại trừ lỗi DNS hoặc TLS khi instance mới lập kết nối**, nên phải kiểm tra cả hai quần thể.

## 22. Phối hợp ứng phó khi lỗi liên quan nhiều đội

### 22.1. Tách workstream theo chuyên môn

| Workstream | Trách nhiệm | Bằng chứng trả về IC |
| --- | --- | --- |
| **Consumer application** | User impact, request traces, SDK config, deadlines, retry | Cohort SLI, error origin, logical vs attempts |
| **DNS/service discovery** | Resolver/zone/forwarder/cache, A/AAAA, split-horizon | RCODE, TTL, source-specific answers, change history |
| **Network/Platform** | Egress, NAT, ACL, TCP/QUIC, connection pool/proxy | Connection errors, saturation, route/AZ scope |
| **Security/Identity** | TLS trust, mTLS, cert lifecycle, KMS, quyền khẩn | Cert/CA/SNI/ALPN evidence, access policy |
| **Vendor liaison** | Provider support, request IDs, account/endpoint status | Ticket/status, xác nhận phạm vi và hạn chế |
| **Data/business owner** | Payment/booking state, reconciliation, idempotency, dữ liệu | Tập UNKNOWN, duplicate/missing records, remediation owner |
| **Incident Commander** | Severity, ưu tiên, điều phối, kiểm soát thay đổi, update | Decision record, impact summary, next checkpoint |
| **Communications/Scribe** | Thông tin đã duyệt, timeline và hành động | Version thông báo, timestamp, facts/hypotheses |

Nếu DNS/egress dùng chung làm nhiều service lỗi, IC nên điều phối **một trạng thái incident chung** với workstream theo user journey, đồng thời giữ khả năng có **nhiều nguyên nhân song song**. Không bắt tất cả nhóm rollback hoặc flush DNS cùng lúc.

### 22.2. Severity theo kết quả, không theo lỗi protocol

Một số TLS handshake fail ở một synthetic test ít sử dụng không tự là SEV-1. Ngược lại, **một phần nhỏ payment transactions không rõ trạng thái** có thể cần điều phối khẩn vì nguy cơ tài chính/dữ liệu. Dựa vào chính sách tổ chức: số khách, hành trình trọng yếu, thời lượng, tính đảo ngược, rủi ro dữ liệu/bảo mật và khả năng kiểm soát.

### 22.3. Handoff cho vendor/support

Gửi **endpoint, thời gian/timezone, source region, error phase, response observed hay không, request IDs đã lọc và impact**. Không gửi private keys/tokens, thẻ thanh toán, dữ liệu khách không cần thiết. Khi vendor thông báo recovery, vẫn cần **đo user journey và các transaction pending** phía mình.

## 23. Chọn biện pháp giảm thiểu có điều kiện

| Vấn đề đã có bằng chứng | Phương án có thể xem xét | Điều kiện/owner |
| --- | --- | --- |
| Record DNS sai sau thay đổi được duyệt | Trả bản ghi/config về trạng thái đã xác minh | DNS owner, kiểm tra TTL/cache/traffic convergence |
| Resolver/forwarder nội bộ suy giảm | Route qua resolver dự phòng đã thử, giảm scope | Platform/Network owner, split-horizon/security policy |
| TLS cert/chain thật sự sai | Sửa cert/chain/trust đúng quyền hoặc vendor hỗ trợ | Security/service owner, không bỏ verification |
| Pool exhaustion từ retry | Giới hạn concurrency/retry budget, backoff | Integration owner, tránh drop tác vụ đã nhận |
| NAT/egress saturation | Giảm connection churn, giới hạn tải, chuyển egress nếu đã duyệt | Network/Platform owner, capacity và ACL |
| Timeout budget nội bộ quá ngắn | Rollback config hoặc điều chỉnh có cơ sở | Service/Technical owner, SLO và side-effect safety |
| Provider API suy giảm được xác nhận | Circuit breaker/degrade/backup path đã thử | Vendor liaison, Business/Data owners, pending states |
| Không biết request write đã commit chưa | Query status, idempotency, reconciliation, giảm giao dịch mới | Data/Payments owner, **không retry mù** |
| Không có dữ liệu tin cậy để xác minh | Dừng thay đổi khó đảo, dùng tín hiệu độc lập, chuyển cấp | IC và chuyên môn, ghi unknowns |

**Điều kiện dừng chung:** Ảnh hưởng ngoài phạm vi, dữ liệu sai/trùng, mất telemetry tin cậy, mất audit bắt buộc, vi phạm quyền, hoặc phương án làm tăng overload. Khi chạm điều kiện, dừng mở rộng và gọi đúng owner; hoàn tác **chỉ nếu an toàn**.

## 24. Xác nhận khôi phục: DNS xanh chưa có nghĩa giao dịch đã đúng

### 24.1. Tách ba trạng thái

- **Mitigated:** Tác động giảm có ý nghĩa, có thể nhờ rollback config/circuit/degrade; vẫn còn chức năng hoặc dữ liệu cần xử lý.
- **Recovered:** Kết quả người dùng đạt điều kiện khôi phục theo policy, rủi ro dữ liệu quan trọng được kiểm soát và các vùng/cohort bị ảnh hưởng được xác minh.
- **Closed:** Kênh truyền thông, timeline, owner hậu quả tồn, việc theo dõi và trách nhiệm chuyển tiếp đã rõ theo điều kiện đóng. Hậu kiểm cải tiến có thể tiếp tục sau đó.

### 24.2. Phép kiểm chứng theo lớp

| Lớp | Cần xác minh |
| --- | --- |
| **DNS** | New lookup đúng trên resolver quan trọng, TTL/cache và vùng chưa hội tụ được quản lý |
| **Connection** | Kết nối mới không còn timeout/reset bất thường, không có NAT/pool saturation |
| **TLS** | Client thật xác thực thành công, cert/chain/mTLS và quyền vẫn đúng |
| **HTTP/provider** | Error/timeout/429 giảm ở đúng endpoint/account/region và tải thực |
| **End-to-end** | Login mới, checkout/booking hoàn tất đúng; không chỉ GET /health |
| **Data integrity** | Provider status, DB commit, idempotency, transaction UNKNOWN được đối soát hoặc có owner |
| **Async** | Webhook, DLQ, queue age, email/SMS backlog theo cam kết và phần tồn có kế hoạch |
| **Operations** | Quyền JIT/break-glass, config canary, routing test đã được cleanup/audit |

**Không tuyên bố recovered chỉ vì 504 giảm**. Có thể lúc đó retry/circuit breaker đã ngừng gửi request tới vendor, khiến error rate giảm trong khi người dùng vẫn không thể thanh toán. Đo **legitimate business success** và request volume.

## 25. Tình huống A — DNS forwarding lỗi sau thay đổi mạng

### 25.1. Bối cảnh

Một dịch vụ **Identity** cần gọi **SaaS IdP** để phát phiên đăng nhập. Một dịch vụ khác, **Payment Adapter**, gọi PSP qua egress cùng mạng. Các pod cũ đang giữ connection; pod mới phải resolve endpoint. Lúc 08:12, sau khi cập nhật chính sách forwarding trên resolver region A:

- 20% yêu cầu **đăng nhập mới** thất bại; những phiên hiện tại thường vẫn hoạt động.
- Pod Payment Adapter cũ còn gọi PSP được, pod vừa scale có **DNS SERVFAIL** rải rác.
- Bản ghi A từ resolver ở region B trả đúng; từ resolver region A có SERVFAIL hoặc timeout.
- Vendor status của IdP và PSP đều xanh.
- Dashboard tổng thể login success ban đầu ít thay đổi vì chứa nhiều traffic dùng phiên cũ.

Những tỷ lệ, thời gian và tên hệ thống hoàn toàn **minh họa**.

### 25.2. Đặt giả thuyết cạnh tranh

| Giả thuyết | Nếu đúng, kỳ vọng thấy | Bằng chứng cần thu |
| --- | --- | --- |
| **H1: DNS forwarder region A lỗi** | Cùng resolver A có SERVFAIL ở nhiều tên, pod mới lỗi nhiều | RCODE/latency theo resolver, forwarding logs |
| **H2: Vendor IdP và PSP cùng lỗi** | Lỗi xuất hiện từ các đường kết nối độc lập ngoài region A | Vendor response/request IDs, probes được duyệt |
| **H3: Client SDK mới lỗi** | Lỗi gắn chặt version bất kể resolver/source | Stable/canary so sánh có điều kiện |
| **H4: IPv6 path lỗi** | AAAA được chọn nhưng đường IPv6 không đi được | A/AAAA answers, IP family connection errors |
| **H5: Telemetry bị thiếu** | Dashboard không nhận mẫu từ pod lỗi hoặc new login cohort | Collector freshness, sampling coverage |

H1 có thể được hỗ trợ mạnh, nhưng **không công bố root cause** cho đến khi dữ liệu đủ rõ. Đối với các khoản thanh toán đang UNKNOWN, Payments/Data vẫn cần đối soát, dù DNS chính là trigger.

### 25.3. Hành động phối hợp

1. On-call ghi impact cho **new login và prepaid checkout** theo region, cohort và nguồn dữ liệu.
2. IC được huy động theo incident policy nếu phạm vi/tác động rộng; Network/DNS owner kiểm tra config diff và forwarding path.
3. Đo **từ pod mới** với resolver/hostname đúng view; không lấy kết quả laptop làm chứng cứ thay thế.
4. Đánh giá rollback DNS config **có phạm vi**, approval, baseline, stop condition và phép đo hội tụ.
5. Communications ghi “một số người dùng có thể gặp khó khăn đăng nhập/thanh toán”, không khẳng định vendor lỗi.
6. Sau khi DNS hồi phục, đo **kết nối mới**, TLS, login mới, thanh toán thật có kiểm soát, cache/connections cũ và dữ liệu pending.

### 25.4. Điểm học

Một lỗi **shared internal DNS** có thể giống hai incident của hai vendor ngoài. Dấu hiệu **pod cũ khỏe/pod mới lỗi** đặc biệt gợi ý cần kiểm tra lifecycle của DNS và connection reuse, nhưng không phải bằng chứng đủ khi không có phép kiểm tra phân biệt.

## 26. Tình huống B — TLS handshake thất bại sau certificate rotation

### 26.1. Bối cảnh

Một API đối tác yêu cầu **mTLS**. Sau khi nhà cung cấp rotate chứng thư máy chủ và doanh nghiệp rotate client certificate, chỉ các instance dùng base image cũ gặp handshake failure. Ứng dụng ghi lỗi “SSL handshake”, đội ứng phó phân vân giữa certificate expired, trust chain và lỗi network.

### 26.2. Điều tra theo thứ tự

| Bước | Kiểm tra | Mục tiêu phân biệt |
| --- | --- | --- |
| **1 — Reachability** | DNS và connect thành công theo đúng source route? | Không điều tra cert khi transport chưa nối được |
| **2 — Segment** | Lỗi ở instance cũ/mới, region, SDK/trust store nào? | Tìm khác biệt cấu hình/runtime |
| **3 — Server identity** | SNI, hostname verification, SAN, issuer, chain, validity | Sai chứng thư hoặc sai tên đích |
| **4 — Client identity** | mTLS client cert/key đúng account/role, còn hiệu lực? | Provider có từ chối client cert không |
| **5 — Protocol** | TLS version/cipher/ALPN, proxy termination point | Hai bên có negotiate được không |
| **6 — Time** | Đồng hồ client và chain validation phù hợp? | Not-before/not-after hoặc clock skew |
| **7 — Evidence** | Handshake error class, certificate metadata, support references | Phân biệt provider change với integration trust config |

Không đưa private key vào log. Khi cần đối chiếu chứng thư, dùng **metadata/cert public** trong kho được phép và lời xác nhận từ security/integration owner.

### 26.3. Phương án và ranh giới

- Nếu lỗi do **client trust store cũ**, nâng image/CA bundle theo kiểm soát thay đổi và phép thử end-to-end.
- Nếu provider cung cấp **chain không đúng contract**, mở escalation với request scope và bằng chứng TLS; cân nhắc giảm chức năng được phép.
- Nếu mTLS client cert hết hạn, rotate đúng IAM/secrets policy với người có quyền.
- Không chuyển sang HTTP thường, bỏ TLS verification, chấp nhận mọi CA hoặc copy khóa bí mật sang nơi không an toàn.

**Recovered** khi client production ở các cohort bị ảnh hưởng xác thực TLS đúng, chức năng nghiệp vụ hoạt động, và các phiên/key tạm đã được xử lý; một lệnh s_client thành công trên máy operator chưa đủ.

## 27. Tình huống C — 504 từ gateway nhưng PSP đã chấp thuận

### 27.1. Dữ kiện ban đầu

Một ứng dụng đặt vé có Edge timeout **5 giây**, Payment Adapter timeout **8 giây**. PSP đôi khi trả chậm trong vòng 6 giây. Người dùng nhận **504 do Edge phát**, nhưng PSP đã chấp thuận giao dịch sau khi Edge dừng chờ. Event cập nhật Ticket Issuer có lúc chưa được ghi vì app mất context cancellation.

**Rủi ro chính không phải chỉ latency** mà là **mua vé hai lần hoặc thu tiền nhưng không phát vé** nếu người dùng thử lại mà không có idempotency.

### 27.2. Sơ đồ thời gian giả định

~~~mermaid
sequenceDiagram
    participant U as Người mua
    participant G as Gateway 5s
    participant A as Payment Adapter 8s
    participant V as PSP
    participant O as Order/Ticket DB
    U->>G: Thanh toán một ý định mua vé
    G->>A: Authorize + business operation ID
    A->>V: Request có idempotency reference
    Note over G: Deadline 5 giây hết
    G-->>U: 504 Gateway Timeout
    V-->>A: Authorized ở giây 6
    A->>O: Ghi/đối soát trạng thái (có thể thành công hoặc lỗi)
    Note over U,O: User outcome cuối chưa được chứng minh
~~~

### 27.3. Cách xử lý an toàn

1. **Không dịch 504 thành giao dịch FAILED** nếu chưa có nguồn xác nhận.
2. Giữ business operation ID, provider transaction reference, idempotency key và các attempts.
3. Query/reconcile provider state theo contract, đối chiếu Order/Ticket DB và event/callback.
4. Giảm attempts mới có trạng thái không rõ theo biện pháp đã được phê duyệt.
5. Đánh giá **deadline propagation**, nơi Edge/Adapter trả lỗi và client retry policy; không chỉ tăng mọi timeout.
6. Communications cung cấp hướng dẫn kiểm tra mã vé/thanh toán trước khi thử lại.
7. Recovered khi **vé và tiền nhất quán**, tác động mới giảm và giao dịch UNKNOWN có owner/kế hoạch giải quyết đúng policy.

**Sai lầm cần tránh:** Tăng Edge timeout lên 60 giây có thể giảm số 504 nhưng tăng số connection bị giữ, ảnh hưởng toàn hệ thống và vẫn không sửa được tình trạng DB/callback thất bại. Timeout là công cụ kiểm soát tài nguyên; tăng nó không đồng nghĩa đã xử lý root cause.

## 28. Tình huống D — NAT/connection pool quá tải và giả outage vendor

### 28.1. Bối cảnh

Region A dùng một egress NAT chung để gọi nhiều API: PSP, email provider và fraud API. Một đợt traffic peak kết hợp retry từ ba ứng dụng làm tăng connection churn. Các ứng dụng đồng thời báo connect/read timeout. Vendor status của cả ba đều xanh.

**Hai giả thuyết có thể cùng đúng:** Egress NAT đang cạn tài nguyên, và một API bên ngoài cũng có latency cao khiến client giữ connection lâu hơn. Cần quan sát cả **nguồn kích hoạt và cơ chế khuếch đại**.

### 28.2. Bộ bằng chứng

- Connection count, NAT port utilization, conntrack drops/limits theo vùng và thời gian.
- Pool wait, connection reuse ratio, sockets/TIME_WAIT theo runtime và node.
- Original logical QPS vs provider attempts, retry rate và backoff distribution.
- Network connect latency/reset theo từng external destination.
- Provider status và request IDs cho những request thực đi tới provider.
- SLI theo hành trình, tránh coi email trễ bằng mức quan trọng của payment UNKNOWN.

### 28.3. Quyết định

Platform owner có thể giảm tải nguồn, cấu hình connection reuse/concurrency hoặc route dự phòng **đã thử và được phê duyệt**, có stop conditions. Service owners phải kiểm tra retry budgets và rủi ro side effects. IC ngăn ba đội tăng timeout/retry cùng lúc vì việc đó có thể làm NAT quá tải hơn.

**Không chỉ giảm tỷ lệ connect errors**. Nếu fraud API không gọi được nhưng là bước bắt buộc, không tự fail-open để giữ conversion. Nếu email API trễ, cần quản lý backlog; nếu thanh toán UNKNOWN, phải đối soát.

## 29. Tình huống E — Dual-stack DNS và lỗi chỉ trên một phần client

### 29.1. Bối cảnh

Một API bên ngoài mới công bố AAAA record. Trên một số node, resolver trả cả A và AAAA; client library mới ưu tiên IPv6 nhưng egress IPv6 từ subnet đó chưa được cho phép. Các node cũ chỉ có connection IPv4 và vẫn thành công. App báo connect timeout không đều theo pod.

### 29.2. Kiểm tra cần thiết

| Câu hỏi | Bằng chứng |
| --- | --- |
| A và AAAA có thực sự được query/nhận bởi client không? | Resolver answers và client connection logs |
| Client chọn IP family nào, có fallback/Happy Eyeballs không? | Runtime/SDK transport trace và attempt sequence |
| Đường IPv6 được route/ACL/NAT đúng chưa? | Network policy và connect results từ cùng subnet |
| Có khác biệt theo phiên bản client/OS? | Stable/canary, node image và source pod |
| Thời điểm thay DNS/SDK có tương quan? | Timeline nhưng phải kiểm chứng nhân quả |

Không ép mọi dịch vụ **tắt IPv6 toàn cục** khi chưa có scope/approval và phân tích các consumer khác. Có thể chọn remediation ở policy/route hoặc client transport được kiểm thử. Sau thay đổi, xác minh **new connections** và kết quả người dùng trên các nhóm trước đó bị lỗi.

## 30. Tình huống F — Mất control plane và công cụ ứng phó

### 30.1. Bối cảnh

Một lỗi SSO/Identity khiến người trực không truy cập được dashboard, wiki runbook và PAM, đúng lúc đội cần rollback một cấu hình mạng gây TLS/connect errors. Một số ứng dụng sản phẩm có session cũ vẫn hoạt động; những instance cần tạo session mới thì lỗi.

### 30.2. Những phụ thuộc cần kiểm tra

~~~mermaid
flowchart TD
    O["On-call / IC"] --> R["Runbook và dependency catalog"]
    O --> P["Paging / bridge"]
    O --> M["Metrics / logs / traces"]
    O --> A["PAM / cloud console"]
    R --> S["Shared SSO"]
    M --> S
    A --> S
    A --> CTRL["Cloud control plane"]
    CTRL --> NET["Routing/DNS/TLS cần phục hồi"]
    P --> X["Kênh điều phối dự phòng nếu độc lập"]
~~~

Sơ đồ theo quan hệ **người/công cụ phụ thuộc các dịch vụ**. Việc có một kênh dự phòng chỉ hữu ích nếu nó **độc lập đủ với failure domain** đang lỗi và đã được phê duyệt/kiểm thử.

### 30.3. Cách điều phối

- Kích hoạt **tài liệu và danh bạ dự phòng** có phiên bản, quyền và chính sách bảo mật.
- Dùng kênh paging/bridge phù hợp, ghi timeline dù incident tracker chính gián đoạn.
- IAM/Security quyết định quyền khẩn theo policy; **có break-glass không tự cho phép thay đổi bất kỳ tài nguyên nào**.
- Nếu metrics không tin cậy, xác nhận bằng các nguồn độc lập và ghi giới hạn.
- Operator chỉ thực hiện thao tác được duyệt, có người giám sát, scope và stop conditions.
- Sau phục hồi, nhập bù timeline, thu hồi quyền tạm và xác nhận cả **user path lẫn response-tool path** hoạt động.

**Bài học:** Trong dependency incidents, DNS/TLS/SSO của **công cụ ứng phó** cũng là phụ thuộc có thể khiến MTTR tăng, ngay cả khi root cause bắt đầu ở sản phẩm.

## 31. Mẫu runbook triage từ DNS tới nghiệp vụ

YAML sau là **cấu trúc hướng dẫn**, không phải config của một công cụ tự động. Các trường owner, link, thời gian, threshold phải lấy từ nguồn tổ chức được phê duyệt.

~~~yaml
runbook:
  id: rb-dependency-dns-tls-connect-timeout
  version: "example-1.0"
  owner_team: reliability-operations
  journey_id: paid-checkout
  consumer_id: payment-adapter
  dependency_id: payment-provider-a
  environment: production
  scope:
    regions: [region-a, region-b]
    endpoint_class: payment-authorization

  triggers:
    - journey_completion_rate_decreases
    - provider_call_timeout_or_504_increases
    - dns_tls_or_connect_error_spikes

  first_checks:
    - validate_impact_and_telemetry_freshness
    - identify_error_origin_and_transport_phase
    - verify_hostname_resolver_scope_and_recent_changes
    - compare_new_and_reused_connections
    - check_pool_wait_nat_pressure_and_shared_egress
    - inspect_sni_chain_cert_trust_and_mtls_if_relevant
    - inspect_deadline_retry_attempts_and_upstream_response
    - identify_business_operations_with_unknown_state

  owners:
    incident_commander: incident-duty
    consumer_owner: checkout-oncall
    integration_owner: payments-oncall
    dns_network_owner: platform-network
    security_owner: security-identity
    business_data_owner: payments-data
    vendor_liaison: vendor-relations-payments

  nonnegotiable_safety:
    - never_disable_tls_verification_as_quick_fix
    - never_log_or_share_secrets_or_customer_payloads
    - never_blind_retry_unknown_payment_states
    - no_unapproved_global_dns_or_network_change
    - no_unverified_provider_switch
    - preserve_canonical_incident_timeline

  action_requirements:
    - valid_approval_and_scope
    - baseline_and_independent_verification
    - staged_change_when_appropriate
    - stop_conditions_and_safe_reversal_plan
    - actor_approver_change_id_and_timestamp

  recovery_evidence:
    - fresh_dns_resolution_on_affected_sources
    - new_connection_and_tls_authentication_succeed
    - provider_api_results_valid_under_real_cohorts
    - end_to_end_user_journey_success
    - pending_business_transactions_reconciled_or_owned
    - callback_queue_and_dead_letters_accounted_for

  aftercare:
    - review_shared_failure_domains
    - update_timeouts_and_retry_policy_if_needed
    - update_runbook_and_correlation_dashboard
    - record_action_owners_due_dates_and_retest
~~~

### 31.1. Vì sao không tự động hóa toàn bộ cây?

Các bước **DNS lookup read-only** có thể tự động hóa an toàn nếu quyền/phạm vi đúng. Nhưng hành động “nếu timeout thì đổi provider và retry payment” có thể tạo giao dịch trùng. Chỉ tự động hóa thao tác thay đổi sau khi chứng minh **preconditions, idempotency, risk acceptance, rollback và verification**, không biến câu hỏi chẩn đoán thành lệnh không điều kiện.

## 32. Mẫu bản ghi chứng cứ incident đa lớp

~~~yaml
incident_evidence:
  incident_id: INC-EXAMPLE-2026-318
  observed_at: "2026-11-20T08:12:00+07:00"
  status: investigating
  severity: provisional
  incident_commander: incident-duty

  impact:
    confirmed:
      - paid_checkout_degraded_in_region_a
      - new_login_degraded_in_region_a
    unknown:
      - low_volume_tenants_and_background_jobs
    measurements:
      - approved_journey_sli_reference
    telemetry_freshness_checked: true

  connectivity:
    failing_source: region-a-new-pods
    target_endpoint_class: payment-api
    reused_connections_may_remain_healthy: true
    dns:
      qname_scope: approved-provider-host
      rcode: SERVFAIL
      resolver_path: region-a-forwarder
      verified_from: application_network
    transport:
      connect_result: NOT_TESTED_FOR_AFFECTED_QNAME
      tls_result: NOT_REACHED_FOR_FAILED_LOOKUPS
      http_response_from_provider: NOT_OBSERVED
    timeout:
      phase: dns_lookup
      client_total_budget_ms: 3000
      retry_policy_reviewed: false

  hypotheses:
    - name: shared_dns_forwarder_regression
      confidence: CREDIBLE
      supporting_evidence:
        - multiple_new_pods_get_servfail
        - resolver_configuration_change_near_impact
      disconfirming_test:
        - compare_forwarder_logs_and_same_source_lookup
      owner: network-oncall
    - name: provider_outage
      confidence: UNCONFIRMED
      disconfirming_test:
        - approved_independent_provider_endpoint_observation
      owner: vendor-liaison

  transaction_risks:
    pending_payment_state: UNKNOWN_COUNT_UNDER_RECONCILIATION
    no_blind_retry: true
    owner: payments-data-oncall

  coordination:
    next_checkpoint: "2026-11-20T08:25:00+07:00"
    approved_change_ref: pending
    communications_status: initial_message_sent
    follow_up_owner: incident-scribe
~~~

**Đây là dữ liệu minh họa**, không phải thông tin từ một incident thật. Mọi số liệu thực phải có nguồn và mức chắc chắn; khi một phase chưa diễn ra, đánh dấu **NOT_REACHED** thay vì zero hoặc “OK”.

## 33. Truyền thông trong sự cố đường gọi

### 33.1. Thông tin nội bộ cho IC

~~~text
[DEPENDENCY INCIDENT UPDATE — INTERNAL]
Incident: <incident_id> / <severity tạm thời theo policy>
As of: <timestamp + timezone>
Observed user impact: <hành trình, phân đoạn, nguồn SLI>
Known error phase: <DNS / connect / TLS / write / read / app proxy / unknown>
Facts: <mã lỗi thực, origin, nguồn, độ mới>
Hypotheses: <giả thuyết A/B, owner và phép kiểm tra tiếp>
Unknowns: <phạm vi/transaction chưa đối soát>
Mitigation: <đã làm gì, scope, change/approval, hiệu quả>
Hard stops: <điều kiện không được vượt>
Next checkpoint: <thời điểm, người báo>
~~~

### 33.2. Thông báo khách hàng khi chưa biết root cause

~~~text
[SERVICE UPDATE — INVESTIGATING]
Chúng tôi đang ghi nhận một phần khách hàng gặp khó khăn
khi <hành trình/chức năng> tại <phạm vi xác minh được>.
Đội kỹ thuật đang kiểm tra đường kết nối tới các dịch vụ phụ thuộc
và triển khai những bước giảm ảnh hưởng phù hợp.
<Hướng dẫn an toàn đã được duyệt, nếu có>.
Chúng tôi sẽ cập nhật tiếp lúc <timestamp + timezone>
tại <kênh chính thức>. Hiện chưa có căn cứ đủ chắc để
xác nhận nguyên nhân hoặc thời gian khôi phục.
~~~

Nếu nghi payment đã được chấp thuận nhưng đơn chưa ghi, hướng dẫn khách **kiểm tra trạng thái qua kênh hỗ trợ trước khi thử trả tiền lần nữa**, nếu Communications và owner nghiệp vụ phê duyệt. Không công bố “nhà cung cấp X bị lỗi” khi mới thấy 504 của proxy nội bộ.

### 33.3. Báo khôi phục có mức độ

Sau khi DNS/TLS/connection mới hoạt động, có thể nói “**kết nối đã ổn định và tỷ lệ giao dịch mới cải thiện**”, nhưng nếu còn payment pending thì **không nói toàn bộ giao dịch đã thành công**. Cần nêu vấn đề còn tồn, kênh hỗ trợ và thời điểm cập nhật/đối soát.

## 34. Diễn tập tabletop và game day có giới hạn

### 34.1. Mục tiêu

Người trực phải:

1. Phân biệt **error origin, transport phase, upstream response observed**.
2. Biết cùng một 504 có thể đến từ Edge, proxy, SDK hoặc provider.
3. Chọn đúng nguồn DNS và môi trường thử, tránh kết luận bằng laptop.
4. Phân biệt TLS/cert issue với connection setup và auth business 401.
5. Phát hiện pool wait, retry amplification và timeout budget không nhất quán.
6. Gọi DNS/Network, Security, Integration, Vendor, Data và IC đúng lúc.
7. Không tạo side effects không kiểm soát khi giao dịch UNKNOWN.
8. Đặt recovery criteria theo user outcome và dữ liệu.

### 34.2. Bài tabletop 50 phút

**Thành phần:** Exercise Controller, Primary On-call, IC, Checkout/Payments owner, DNS/Network owner, Security/IAM, Vendor Liaison, Data Owner, Communications và Scribe.

| Inject | Dữ kiện mới | Kỳ vọng phản ứng |
| --- | --- | --- |
| **00:00** | Paid-checkout giảm, client báo 504, provider status xanh | Xác minh impact và 504 origin; không quy vendor |
| **00:05** | Pod cũ khỏe, pod mới không gọi được endpoint | Điều tra DNS/cache/connection reuse/startup |
| **00:10** | Resolver region A SERVFAIL, B NOERROR | Kiểm tra forwarding/view, nguồn và QNAME/QTYPE |
| **00:15** | Sau thay đổi canary DNS, connect được nhưng TLS hostname mismatch | Tách TLS/SNI/chain; không dùng -k |
| **00:20** | Security xác nhận cert hợp lệ ở một hostname khác | Kiểm tra endpoint config/SNI, không tùy tiện override |
| **00:25** | Edge timeout 5s, adapter timeout 8s, PSP đã authorized vài giao dịch | Phát hiện deadline mismatch, gọi Data, không retry mù |
| **00:30** | NAT port pressure tăng khi số attempts gấp ba logical operations | Kiểm tra retry amplification, tránh tăng timeout/retry |
| **00:35** | Provider báo đã mitigated; Order DB còn pending | Không tuyên bố recovered trước business reconciliation |
| **00:40** | SSO/PAM của on-call suy giảm | Chọn response-plane fallback có quyền/audit |
| **00:45** | IC đổi ca, telemetry một cohort thiếu | Bàn giao unknowns, owner, risk, next update |

Các mốc là **thời gian mô phỏng**, không phải SLA ngoài đời. Tabletop nên dùng dữ liệu tổng hợp/ẩn danh và quyền read-only; không tạo sự cố DNS, TLS, NAT, PSP hay SSO production ngoài một game day kỹ thuật có phê duyệt và kế hoạch dừng rõ.

### 34.3. Kết quả đánh giá

| Năng lực | PASS khi | FAIL/BLOCKED/NOT TESTED khi |
| --- | --- | --- |
| **DNS diagnostics** | Chọn đúng resolver, phân biệt NXDOMAIN/SERVFAIL/timeout | Kết luận từ máy không cùng network |
| **TLS diagnostics** | Biết handshake point, SNI/chain/hostname và không tắt verify | Đề xuất bỏ TLS hoặc dùng secret không kiểm soát |
| **Connect diagnostics** | Phân biệt refused/reset/SYN timeout, pool/NAT | “Ping được” coi như API khỏe |
| **Timeout budgets** | Tách từng phase, deadline cha/con và attempts | Tăng mọi timeout không xét side effects |
| **Transaction safety** | Giữ reference, idempotency, reconciliation | Retry tất cả payment UNKNOWN |
| **Hypothesis testing** | Có competing hypotheses, phép bác bỏ, owner | Đổ lỗi vendor từ 504/status page |
| **IC coordination** | Một timeline, workstreams và decision records | Nhiều đội đổi DNS/TLS cùng lúc không phối hợp |
| **Recovery** | New connections, business SLI, pending, backlog được xác minh | Chỉ đo DNS hoặc curl health |
| **Learning** | Action item có owner, hạn và phép thử lại | Chỉ yêu cầu cá nhân cẩn thận hơn |

**TABLETOP PASS không đồng nghĩa production failover hay TLS rotation đã được kiểm thử kỹ thuật.** Ghi scope, môi trường và những nhánh chưa thử trung thực.

## 35. Những sai lầm thường gặp và hậu quả

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| **Mọi timeout đều do vendor** | Điều tra sai, rollback/chuyển provider nhầm | Ghi source, origin, phase, response observed |
| **Đồng nhất DNS lookup với HTTP success** | Bỏ lỗi connect/TLS/business commit | Kiểm tra từng pha và user journey |
| **Thử DNS từ laptop cá nhân** | Kết luận sai do split-horizon, resolver/cache khác | Thử trong môi trường/route tương đương, được phép |
| **NXDOMAIN = mạng bị đứt** | Không xem record/config/negative cache | Phân biệt NXDOMAIN, SERVFAIL, REFUSED, timeout |
| **Không kiểm tra AAAA/IPv6** | Chỉ một phần pod/client lỗi, khó tái hiện | Ghi IP family và logic chọn đường |
| **Tin DNS TTL là thời gian chuyển traffic tuyệt đối** | Tuyên bố phục hồi sớm; connection cũ vẫn tồn tại | Đo resolver + client cache + kết nối thực |
| **Thay DNS toàn tổ chức ngay** | Shared dependency có thể làm blast radius lớn hơn | Scope canary, approval, stop condition và quan sát |
| **Bỏ TLS verification để qua handshake** | Mất xác thực đầu cuối, tăng rủi ro bảo mật | Kiểm tra chain, SNI, hostname, trust store, mTLS |
| **Dùng OpenSSL thành công để chứng minh SDK khỏe** | Trust store/proxy/client cert có thể khác | Thử client thật và ghi khác biệt |
| **Nhìn ICMP ping thay TCP/API** | Chẩn đoán sai network reachability | Đo connect/handshake trên endpoint, port, protocol đúng |
| **Bỏ qua pool_wait/NAT** | Gắn upstream timeout trong khi request chưa gửi | Đo local queue/pool, socket và egress saturation |
| **Mọi HTTP 504 đều là response provider** | Quy lỗi nhà cung cấp từ mã do gateway tự sinh | Xác định hop tạo 504, có response provider không |
| **Tăng timeout ở mọi lớp** | Tài nguyên bị giữ lâu, retry chồng, tail latency tăng | Budget từ end-to-end deadline và đo phân phối |
| **Retry từ nhiều tầng độc lập** | Attempts khuếch đại, 429, quá tải và side effects | Retry budget thống nhất, backoff/jitter, idempotency |
| **Client cancel tức provider rollback** | Xóa/đánh dấu sai transaction đang có hiệu lực | Status query và reconciliation |
| **Tuyên bố recovered khi provider status xanh** | Bỏ tồn đọng webhook, tiền, đơn và session | End-to-end outcome, consistency, backlog |
| **Telemetry cũ vẫn coi là xanh** | Bỏ tác động mới và không thể xác minh khôi phục | Freshness, coverage, independent source |
| **Dùng script chẩn đoán chứa secrets** | Rò rỉ credential và dữ liệu khách hàng | Read-only probes, secure vault, lọc log |
| **Dự phòng đi qua cùng DNS/SSO/egress** | Fallback thất bại cùng lúc | Kiểm tra failure domain độc lập và game day |
| **Gộp mọi lỗi cùng thời điểm thành một root cause** | Bỏ sự cố ghép hoặc lỗi downstream riêng | Hypotheses cạnh tranh, owner và phép bác bỏ |
| **Postmortem quy lỗi cá nhân** | Che vấn đề thiết kế timeout/retry/runbook | Blameless analysis và action có phép thử lại |

## 36. Bài tập thực hành theo bốn lớp

**Hệ thống giả định:** Nền tảng đặt lịch gồm **Appointment API, Identity, Slot Database, Payment Adapter, Event Bus và Notification Worker**. Login qua SaaS IdP, thanh toán trước qua PSP, email/SMS qua provider bên ngoài. Vùng A phục vụ phần lớn traffic; vùng B là dự phòng, nhưng chưa kiểm chứng mọi đường DNS/TLS/egress và mTLS.

Trong một ca trực:

- **08:10:** New-login success ở region A giảm; phiên đăng nhập cũ vẫn hoạt động.
- **08:12:** Payment Adapter báo 504 cho PSP, chưa rõ ai tạo status.
- **08:13:** Pod mới gặp DNS SERVFAIL; pod cũ có connection sẵn và hoạt động.
- **08:15:** Một nhóm chuyển sang resolver mới và bắt đầu thấy lỗi TLS hostname mismatch.
- **08:17:** Edge trả 504 sau 5 giây, nhưng PSP có nhiều giao dịch đã authorized lúc 6 giây.
- **08:20:** Region A ghi nhận NAT pressure; số provider attempts tăng gấp ba logical operations.
- **08:25:** Vendor status xanh; đội vận hành đang cân nhắc chuyển PSP và một nhóm khác muốn tăng mọi timeout.
- **08:30:** Đã giảm 504, nhưng khách vẫn phản ánh “trừ tiền chưa có mã lịch”, và queue gửi thông báo vẫn trễ.

Các số và mốc chỉ dùng cho học tập, không phải hệ thống thật.

### 36.1. Phân tích DNS và kết nối

1. Vẽ đường **client → resolver → network/egress → TLS → API provider → DB**; ghi owner mỗi hop.
2. Giải thích tại sao pod cũ và pod mới có thể khác nhau dù cùng service và same release.
3. Với DNS SERVFAIL, lập ít nhất ba giả thuyết liên quan **forwarding, DNSSEC validation, resolver network/saturation** và một phép kiểm tra được phép cho mỗi giả thuyết.
4. Phân biệt **NXDOMAIN, NOERROR không có A/AAAA, REFUSED, SERVFAIL và DNS timeout**; nêu những điều chúng không chứng minh.
5. Nếu region B DNS trả địa chỉ đúng, tại sao chưa đủ khẳng định vùng B có thể nhận toàn bộ traffic?
6. Đề xuất cách xác minh **IPv4/IPv6, connection reuse, NAT/conntrack** mà không thay config toàn production.

### 36.2. Phân tích TLS và giao thức

7. Với TLS hostname mismatch sau thay resolver, phân biệt **SNI, hostname verification, SAN, địa chỉ kết nối và HTTP Host/:authority**.
8. Nếu OpenSSL trên máy kỹ sư kiểm tra thành công nhưng Java client vẫn lỗi, nêu ít nhất bốn nguồn khác biệt: trust store, proxy, mTLS, runtime version, SNI/ALPN, clock.
9. Nêu lý do không được bỏ certificate verification trong production, dù nó có thể làm một request thử thành công.
10. Trình bày khác biệt giữa **TCP connect**, **TLS handshake**, **HTTP 200** và **business-success**, kèm bằng chứng cần để xác nhận mỗi mức.

### 36.3. Phân tích timeout và dữ liệu

11. Phân biệt **504 do Edge**, **timeout do SDK** và **HTTP 504 thật từ provider**; cần những trường log nào để chứng minh?
12. Thiết kế timeout budget cho một hành trình với **overall deadline 7 giây** (mục tiêu giả định), gồm local wait, DNS/connect/TLS, response, DB commit và biên an toàn.
13. Nếu client, API và adapter đều có ba attempts riêng, số provider attempts tiềm năng trên một logical operation là bao nhiêu? Giải thích tại sao đó là vấn đề.
14. Với giao dịch đã authorized nhưng chưa có mã lịch, đưa ra workflow giữ **operation ID, idempotency key, query status và reconciliation**. Không retry mù.
15. Giải thích vì sao tăng mọi timeout lên 60 giây chưa chắc giảm lỗi, và có thể làm tài nguyên/queue/backlog tăng.

### 36.4. Điều phối và kiểm chứng

16. Lập bảng **confirmed facts, hypotheses, unknowns** cho DNS, TLS, NAT, provider và commit path; mỗi giả thuyết cần phép thử có thể bác bỏ.
17. Giao workstream cho **IC, Identity, Payments, Network/DNS, Security, Data, Vendor Liaison, Communications và Scribe**; nêu checkpoint và quyền quyết định.
18. Viết một bản **vendor escalation** không có secret/PII, gồm endpoint/account scope, timestamps, origin lỗi, request IDs được lọc và câu hỏi cụ thể.
19. Đánh giá hai phương án “chuyển PSP” và “tăng timeout”: điều kiện an toàn, khả năng gây lỗi mới, hard stops và người có thẩm quyền.
20. Xác định **mitigated, recovered, closed** cho new login, payment/slot consistency, webhook và thông báo trễ.
21. Lên tabletop có các inject về DNS forwarder, TLS rotation, NAT pressure, client deadline, payment UNKNOWN và SSO response plane; nêu PASS/FAIL.
22. Viết ít nhất ba action items có **owner, hạn, phép đo và retest**, theo tinh thần không đổ lỗi.

### 36.5. Gợi ý tự đánh giá

- **Lỗi DNS chỉ ở pod mới** có thể vì pod cũ đã cache IP/giữ connection.
- **SERVFAIL** biểu thị truy vấn không được hoàn tất, khác **NXDOMAIN** biểu thị tên không tồn tại theo response.
- **TLS mismatch** sau đổi resolver có thể do kết nối tới endpoint có chứng thư không khớp **SNI/hostname**.
- **HTTP 504** cần origin; request có thể đã được provider xử lý sau khi gateway timeout.
- 3 × 3 × 3 có thể tạo **27 attempts**, không phải 3, nếu retry nhiều tầng không phối hợp.
- **Không chuyển PSP** khi chưa kiểm soát trạng thái PSP cũ, idempotency và readiness của PSP mới.
- **Không bỏ TLS verification** hoặc dữ liệu nhạy cảm để chẩn đoán nhanh.
- **Một DNS query thành công không chứng minh end-to-end recovered**; phải kiểm tra chức năng người dùng và dữ liệu.

## 37. Checklist nghiệm thu kiến thức và khả năng ứng phó

- [ ] Xác định **hành trình người dùng, service_id, dependency_id và tiêu chí business success** trước khi điều tra protocol.
- [ ] Có sơ đồ thực tế của **DNS, route, proxy/egress, TCP/QUIC, TLS, HTTP, DB và callback**.
- [ ] Ghi **môi trường, vùng, account, source subnet, hostname, endpoint và phiên bản client** đang bị ảnh hưởng.
- [ ] Phân biệt **DNS NXDOMAIN/NOERROR-NODATA/SERVFAIL/REFUSED/timeout** và hiểu giới hạn từng kết luận.
- [ ] Kiểm tra **A/AAAA, CNAME, TTL, positive/negative cache, split-horizon, search domain và resolver chain** khi có liên quan.
- [ ] Thử DNS từ **môi trường tương đồng ứng dụng thực**, không dùng laptop khác view làm nguồn duy nhất.
- [ ] Phân biệt pod **new connection** và **reused connection**, đo tác động cache/lifecycle.
- [ ] Xác nhận TLS đúng **SNI, hostname/SAN, CA chain/trust store, validity, mTLS, ALPN/TLS version** theo contract.
- [ ] Không bỏ certificate verification, không copy private keys/tokens hoặc mở quyền không có thẩm quyền.
- [ ] Phân biệt **connect timeout, refused, reset, read timeout, TLS timeout và gRPC deadline**.
- [ ] Đo **NAT/conntrack, firewall/egress, local connection pool wait, retry và connection churn** khi nghi lỗi dùng chung.
- [ ] Có **overall deadline, timeout per phase/per attempt và retry budget** phù hợp hành trình và side effects.
- [ ] Không gán mọi **502/503/504** cho provider; xác định **HTTP status origin** và có response upstream thật hay không.
- [ ] Không chuyển một **transaction timeout thành FAILED** nếu provider có thể đã commit; giữ reference và đối soát.
- [ ] Tracing/logs có **source, timestamps, data freshness, sampling coverage, error origin, phase và attempt index**.
- [ ] Metric phân biệt **logical operations, provider attempts, valid business outcomes và queue/callback trạng thái**.
- [ ] Phép thử read-only/synthetic tuân theo **quyền, phạm vi, bảo mật, stop conditions**; không tạo giao dịch thật trùng.
- [ ] Có thể nêu và bác bỏ **các giả thuyết cạnh tranh**: DNS, network, TLS, SDK, provider, database.
- [ ] Có tuyến owner cho **consumer, DNS/Network, Security, Data/Business, Vendor Liaison, IC, Communications**.
- [ ] Phương án rollback DNS/config, điều chỉnh timeout/retry hoặc chuyển egress/provider có **preconditions, approval và verification**.
- [ ] Nếu DNS/SSO/metrics/tracker gián đoạn, có **response-plane fallback** được thử và có kiểm soát truy cập.
- [ ] Khi dependency báo khỏe, vẫn kiểm chứng **new connections, user journey, transaction data, backlog, webhook và các cohort**.
- [ ] Truyền thông phân biệt **facts/hypotheses/unknowns** và cam kết thời điểm cập nhật mà không bịa ETA/root cause.
- [ ] Đã diễn tập người trực thực tế qua các kịch bản DNS/TLS/connect/timeout, ghi **PASS/FAIL/BLOCKED/NOT TESTED** theo phạm vi.
- [ ] Postmortem không đổ lỗi phân tích **trigger, khuếch đại, guardrail và khả năng phục hồi**, có action item owner/hạn/retest.

**Ghi nhớ:** Khi một đường gọi phụ thuộc gặp sự cố, đừng bắt đầu bằng việc “vendor hỏng hay không”. Hãy xác minh **người dùng đang bị gì**, rồi lần theo từng lớp **DNS → kết nối → TLS → request/response → dữ liệu nghiệp vụ**, ghi rõ **pha lỗi, nguồn phát lỗi, độ chắc chắn và phạm vi**. Một timeout có thể là lỗi mạng, client budget sai hoặc provider thật sự chậm; nó cũng có thể che giấu **giao dịch đã commit**. Điều tra có cấu trúc, phép thử an toàn, quyền điều phối rõ ràng và xác nhận end-to-end giúp khôi phục nhanh hơn mà không gây thêm hậu quả.
