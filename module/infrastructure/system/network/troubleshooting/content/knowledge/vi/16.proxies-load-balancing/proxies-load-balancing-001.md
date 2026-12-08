# Xác định điểm nhận kết nối, điểm kết thúc TLS và backend thực xử lý

Một client gọi `https://api.demo.example/orders/42` và thấy địa chỉ IP của CDN. Kết nối TCP/443 hoặc QUIC/UDP/443 được thiết lập thành công, chứng chỉ TLS hợp lệ, nhưng request đôi khi trả 502, 404 hoặc chậm bất thường. Điều này **không chứng minh** ứng dụng phía sau đã nhận request, và **IP client kết nối tới không nhất thiết là IP backend xử lý request**. Trong kiến trúc proxy và cân bằng tải, ba câu hỏi cần trả lời riêng là:

1. **Điểm nhận kết nối** (*connection acceptance point*): thực thể nào nhận TCP SYN hoặc datagram UDP/QUIC đầu tiên mà client gửi?
2. **Điểm kết thúc TLS** (*TLS termination point*): thực thể nào hoàn tất TLS handshake, nắm session keys và giải mã dữ liệu HTTP trên chặng đó?
3. **Backend thực xử lý** (*request-serving backend*): tiến trình/instance/pod/service nào thực sự nhận, thực thi logic và tạo hoặc góp phần tạo response của **đúng request**?

Ba điểm có thể nằm trên **cùng một máy**, trên **ba lớp khác nhau**, hoặc request có thể **không đi đến backend** vì edge/WAF/cache đã trả lời. Bài học thuộc chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**: điều tra theo triệu chứng và phạm vi, kiểm tra DNS, IP, routing, TCP/TLS/HTTP, packet capture và log để khoanh vùng nguyên nhân thay vì đổi cấu hình theo phỏng đoán.

> **Dữ liệu ví dụ:** `api.demo.example`, `198.51.100.20`, `203.0.113.15` và `192.0.2.10` là giá trị dành cho tài liệu, không phải endpoint Internet dùng để thử thật. Dải địa chỉ riêng `10.50.0.0/16` trong bài là giả định của lab. Chỉ thực hiện phép đo trên dịch vụ, máy chủ và tài khoản mà bạn được phép kiểm tra.

## 1. Kết quả cần đạt

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt reverse proxy, forward proxy, L4 load balancer, L7 load balancer, ingress, CDN, WAF và service mesh, nêu vị trí chúng có thể nhận kết nối, giải mã TLS và gọi upstream.
2. Xác định **địa chỉ peer mà client thực sự kết nối**, hostname được DNS phân giải, TLS SNI/ALPN và HTTP Host/`:authority` mà không nhầm chúng với backend.
3. Nhận diện các mô hình **TLS passthrough**, **TLS termination**, **TLS re-encryption**, **mTLS** và HTTP/3 termination; kiểm tra bằng các điểm quan sát và log phù hợp.
4. Truy vết **một HTTP request** qua nhiều proxy tới target thật bằng request ID/trace ID, route name, upstream cluster, upstream host, service/pod identity, log ứng dụng và timestamp.
5. Phân biệt lỗi do edge tạo, lỗi được upstream trả về, lỗi do gateway viết lại và response từ cache, đồng thời nhận diện retries/failover hoặc connection pooling làm thay đổi backend.
6. Dùng công cụ Linux, Windows, `curl`, `openssl`, `tcpdump`, Wireshark và telemetry proxy với giới hạn diễn giải rõ ràng.
7. Xây dựng biên bản điều tra có bằng chứng và thử nghiệm xác minh lại đúng client, URL, method, protocol và identity.

## 2. Mô hình nhiều chặng: không có “một server” duy nhất

Giả sử có chuỗi triển khai:

```mermaid
flowchart LR
    C["Client C<br/>192.0.2.10"] --> D["DNS<br/>api.demo.example"]
    D --> E["CDN / WAF edge<br/>198.51.100.20"]
    E --> L["L7 load balancer / ingress<br/>10.50.1.10"]
    L --> G["API gateway / service mesh<br/>10.50.2.10"]
    G --> B1["Backend A<br/>10.50.3.11"]
    G --> B2["Backend B<br/>10.50.3.12"]
    B1 --> DB["Data service"]
    B2 --> DB
```

Ở một lần gọi cụ thể, có thể xảy ra:

- Client phân giải hostname thành IP edge `198.51.100.20` và mở kết nối TCP tới đó.
- Edge/WAF **kết thúc TLS của client**, kiểm tra request rồi tạo một **kết nối khác** tới ingress.
- Ingress kết thúc TLS (nếu edge→ingress dùng HTTPS), sau đó route theo `Host`/path đến gateway.
- Gateway dùng connection pool gọi backend B; đôi khi response do backend A, B hoặc gateway tự sinh.
- Edge có thể trả cache hit **mà không gọi ingress/backend**.

Đường đi của **kết nối** và của **HTTP request** vì vậy không nhất thiết trùng nhau 1:1. Một TCP connection có thể mang nhiều request HTTP/1.1 tuần tự, nhiều HTTP/2 streams đồng thời, hoặc một QUIC connection có nhiều HTTP/3 streams. Một proxy có thể dùng **một upstream connection chung** cho nhiều downstream requests; hoặc một downstream request tạo **nhiều upstream attempts** do retry.

### 2.1. Ba danh tính khác nhau

| Cần tìm | Ví dụ giả định | Phép đo mạnh nhất |
| --- | --- | --- |
| **Client TCP peer / UDP peer** | `198.51.100.20:443` | `curl` remote IP, OS socket table, pcap client |
| **TLS terminator ở từng chặng** | Edge cho client→edge; ingress cho edge→ingress | TLS listener config, handshake/connection log, pcap trước/sau và chứng cứ vận hành |
| **Backend được chọn/đã xử lý request R** | `orders-v2 pod-7 / 10.50.3.12:8080` | Proxy per-attempt upstream host + backend access/trace log trùng request ID |

Không dùng **IP được DNS trả**, chứng chỉ TLS, hay header `Server` làm bằng chứng duy nhất cho backend. Chúng thường chỉ thuộc lớp phía trước hoặc có thể bị sửa/ẩn.

## 3. Phân biệt reverse proxy, forward proxy và load balancer

| Thành phần | Nằm ở đâu và làm gì? | Điểm dễ nhầm |
| --- | --- | --- |
| **Reverse proxy** | Đứng trước dịch vụ, đại diện nhận request của client và gọi upstream | Có thể trả response ngay, cache, rewrite URI hoặc chuyển protocol |
| **Forward proxy** | Client gửi request **thông qua proxy** để tới đích; HTTP CONNECT có thể tạo tunnel | Client TCP peer có thể là **forward proxy**, không phải edge của website |
| **L4 load balancer** | Phân phối luồng theo địa chỉ/cổng/protocol, có thể dùng NAT, DSR hoặc TCP proxy | L4 **không mặc nhiên kết thúc TLS**; một L4 TLS listener thì có thể |
| **L7 load balancer** | Hiểu HTTP/gRPC, route theo host/path/header, có thể auth/retry/cache | Một request có thể bị chặn trước backend hoặc thử nhiều upstream |
| **CDN** | Edge gần client, cache và các chính sách HTTP/TLS | HTTP 200/403/404 có thể được phát ở edge không đi đến origin |
| **WAF** | Lọc request theo chính sách nội dung/identity/risk | Một WAF có thể trả HTTP 403; L3/L4 firewall thuần thường gây drop/reset, không tạo 403 HTTP |
| **Ingress/controller** | Đưa traffic từ bên ngoài vào service trong cụm, thường dùng một proxy data plane | `Service`/ingress route không chỉ ra pod cuối của từng request |
| **Service mesh sidecar** | Có thể proxy/mTLS giữa các workload | TLS có thể được terminate/re-encrypt ở sidecar thay vì code ứng dụng |

### 3.1. L4 forwarding khác L4 TCP proxy

Một L4 load balancer dùng **NAT/packet forwarding** có thể chuyển cùng một kết nối TCP tới backend, trong khi backend nhìn một tuple đã dịch địa chỉ. Một **TCP proxy** L4 tạo **hai kết nối TCP riêng**: client↔proxy và proxy↔backend. Cả hai đều có thể được gọi chung là “L4 LB”, nhưng dấu vết TCP sequence, local port, địa chỉ nguồn và cách đo RTT khác nhau.

Không kết luận “có L4 LB nên TLS chắc chạy tại backend”: LB có thể cấu hình **TCP passthrough**, TLS termination hoặc một listener ở tầng khác. Phải nhìn **listener mode của chặng thực tế**.

### 3.2. Forward proxy và HTTP CONNECT

Khi client dùng HTTPS qua HTTP forward proxy, nó có thể:

1. Kết nối TCP tới **proxy**.
2. Gửi `CONNECT api.demo.example:443 HTTP/1.1` (hoặc phương án tương đương trên HTTP/2).
3. Sau khi proxy chấp nhận tunnel, client thực hiện TLS tới server qua tunnel; nếu proxy chỉ chuyển byte, **TLS không kết thúc ở forward proxy**.

Nếu doanh nghiệp dùng TLS inspection, proxy có thể chủ động kết thúc TLS từ client và tạo TLS mới tới origin, với trust chain được quản trị. Đây là kiến trúc **khác** với CONNECT tunnel thuần. Không dùng `curl --noproxy` để né proxy/WAF quản lý nếu không được phép; hãy ghi chính sách và điểm kết nối thật.

## 4. Ba mô hình TLS cần phân biệt

### 4.1. TLS passthrough: backend hoặc terminator phía sau giữ khóa

```mermaid
flowchart LR
    C["Client"] --> T["L4 LB<br/>TCP passthrough"]
    T --> B["Backend hoặc ingress<br/>TLS endpoint"]
    C -. "Một phiên TLS end-to-end qua L4" .-> B
```

L4 LB có thể nhìn IP, cổng, byte counts, handshake packet headers ở mức phù hợp và đôi khi **SNI trong ClientHello chưa bị che**, nhưng **không giải mã HTTP payload** nếu thực sự passthrough và không có cơ chế inspect/decrypt. TLS terminator chính là backend hoặc ingress phía sau. L4 có thể route theo SNI mà vẫn passthrough; **đọc SNI không đồng nghĩa có session keys**.

### 4.2. TLS termination: edge giải mã, upstream có thể dùng HTTP

```mermaid
flowchart LR
    C["Client HTTPS"] == "TLS A" ==> E["Edge / ingress<br/>TLS terminator"]
    E --> B["Backend HTTP<br/>chặng nội bộ"]
```

Client chỉ thấy chứng chỉ và TLS handshake của **E**. Nếu chặng E→B dùng HTTP plaintext theo thiết kế nội bộ, thông tin ứng dụng có thể xuất hiện trong capture tại chặng đó. Đây là dữ liệu nhạy cảm; không khuyến khích mở thêm plaintext chỉ để debug.

### 4.3. TLS re-encryption: có hai hoặc nhiều TLS sessions

```mermaid
flowchart LR
    C["Client"] == "TLS A" ==> E["CDN / edge"]
    E == "TLS B" ==> I["Ingress"]
    I == "TLS C / mTLS" ==> B["Backend sidecar/service"]
```

Edge **kết thúc TLS A** và **khởi tạo TLS B**. Ingress có thể kết thúc TLS B rồi gọi upstream bằng TLS C. Có chứng chỉ hợp lệ trên cả hai chặng **không có nghĩa một TLS session duy nhất chạy end-to-end**. Mỗi chặng có thể có SNI, ALPN, certificate validation, mTLS identity và connection timeout khác nhau.

| Câu hỏi | Passthrough | Termination một lần | Re-encryption |
| --- | --- | --- | --- |
| Ai giải mã HTTP phía client? | TLS endpoint phía sau LB | Edge/ingress | Edge và có thể các proxy kế tiếp theo từng session |
| Client nhìn thấy chứng chỉ nào? | Chứng chỉ của endpoint sau LB | Chứng chỉ của edge | Chứng chỉ của edge cho TLS A |
| Backend có TLS riêng không? | Có, nếu backend là endpoint | Có thể không | Có ở chặng upstream được cấu hình |
| Capture trước LB đọc HTTP? | Không, nếu TLS bảo vệ | Không | Không |
| Capture sau edge đọc HTTP? | Phụ thuộc có TLS mới không | Có thể nếu upstream plaintext | Không nếu upstream đã re-encrypt |
| Một lỗi TLS upstream có thể thành HTTP 502? | Nếu LB/proxy sinh HTTP response được, tùy thiết kế | Có | Có, tại terminator/proxy của chặng upstream |

**Một lỗi TLS handshake ở client→edge trước khi có HTTP không được tự ghi là “HTTP 502”.** Nếu client thực sự nhận HTTP 502, đã có một HTTP-speaking component tạo response sau khi nhận request theo protocol của nó.

## 5. Điểm nhận kết nối: đọc DNS, route và socket đúng cách

Trước khi hỏi TLS nằm ở đâu, xác định **client đã gửi packet tới IP/port nào**, từ địa chỉ nguồn/interface nào và có forward proxy/VPN không.

### 5.1. DNS không phải bản đồ backend

Một hostname có thể:

- Trả nhiều A/AAAA records với TTL khác nhau.
- Được phân giải đến CDN/anycast hoặc load-balancer VIP, không phải IP VM.
- Bị thay đổi bởi **split-horizon DNS** giữa văn phòng, VPN và Internet.
- Dẫn tới khu vực edge khác nhau theo resolver, PoP, chính sách hoặc đường mạng.
- Chạy dual-stack IPv4/IPv6 với routing/policy khác nhau.

Trên Linux client:

```bash
# Chỉ đọc tên/IP và route cục bộ
getent ahosts api.demo.example
ip -br addr
ip -4 route get 198.51.100.20
ip -6 route show

# Khi dig được cài và resolver được phép
dig api.demo.example A
dig api.demo.example AAAA
```

Trên Windows PowerShell:

```powershell
Resolve-DnsName api.demo.example -Type A
Resolve-DnsName api.demo.example -Type AAAA
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
```

**Hạn chế:** DNS answer là tập địa chỉ *có thể* dùng. Happy Eyeballs, client cache, proxy, DoH, policy và kết nối tái sử dụng có thể khiến **IP thực kết nối** khác kết quả một lần `dig`. Luôn ghi **remote peer của đúng request** bằng log client/socket/pcap. Địa chỉ IP từ DNS cũng không chứng minh ai giữ khóa TLS.

### 5.2. Kiểm tra kết nối ở client

```bash
# Chỉ chạy trên endpoint được phép; bản curl phải phù hợp
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} http=%{http_code} version=%{http_version} total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

```powershell
# Dùng curl.exe để tránh alias curl trên các phiên PowerShell cũ
curl.exe -sS -D - -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} http=%{http_code} version=%{http_version} total=%{time_total}s\n' 'https://api.demo.example/health'

# Xem TCP sockets theo thời điểm, không phải lịch sử của mọi request
Get-NetTCPConnection | Where-Object { $_.RemotePort -eq 443 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
```

`remote_ip` và `remote_port` là peer mà **libcurl nhìn thấy**, không nhất thiết là backend nếu có proxy hoặc CDN. Với proxy, IP có thể là proxy. Với redirect và nhiều lần kết nối, cần xem `curl -v` và connection info của từng lần; với HTTP/3/QUIC, socket UDP cần điểm đo/log phù hợp thay vì dùng bảng TCP. `http_code=000` cho biết chưa có HTTP status được ghi nhận, phải xem exit code/stderr (DNS/TCP/TLS/timeout).

## 6. Định vị TLS terminator bằng bằng chứng của từng chặng

Một TLS handshake thành công chỉ xác nhận **hai endpoint của phiên TLS ấy**, không tự xác nhận mọi chặng upstream. Để tìm TLS terminator:

1. Xác định **peer IP/port** thực của phiên client bằng pcap/socket/curl.
2. Xác định **TLS ClientHello** có SNI nào (nếu không bị ECH che) và ALPN nào được đề xuất; xác nhận protocol **được chọn** từ client/TLS log.
3. Xác định listener trên edge/LB/ingress là **TCP passthrough**, **TLS terminated** hay **re-encrypt** bằng cấu hình và connection logs của thành phần đang quản lý.
4. Đối chiếu chứng chỉ mà client thấy với các TLS listeners liên quan. **Certificate identity chứng minh sự xác thực hostname theo trust chain, không định vị vật lý backend**.
5. Ở phía sau điểm nghi terminator, kiểm tra **có phiên TLS mới** hay là HTTP plaintext trên chặng được phép bắt, kèm trạng thái upstream TLS handshake của proxy.
6. Tìm upstream connection ID, source/destination, `upstream_tls_version`/SNI hoặc lỗi certificate validation trong proxy log theo khả năng hệ thống.

### 6.1. openssl s_client: xác minh TLS tới một peer được phép

```bash
# Phép thử TLS tới hostname được phép; không bỏ xác minh chứng chỉ
openssl s_client -connect api.demo.example:443 \
  -servername api.demo.example -alpn h2 \
  -verify_return_error -brief
```

`-servername` chỉ định SNI; `-alpn h2` đề xuất HTTP/2. Output thường cho biết TLS version, cipher, selected ALPN và kết quả xác minh nếu trust store phù hợp. **`openssl s_client` chuẩn kiểm tra TLS qua TCP**, không xác nhận QUIC/HTTP/3 trên UDP. Nếu forward proxy bắt buộc, phép thử thẳng tới hostname có thể đi sai đường/quyền; phải kiểm chính sách proxy.

Chứng chỉ có SAN `api.demo.example` không cho biết backend nào xử lý đơn hàng; certificate có thể nằm ở CDN, ingress hoặc backend. Với mTLS, client authentication có thể kết thúc tại edge/ingress; service phía sau có thể nhận danh tính qua kênh/metadata tin cậy thay vì trực tiếp xem client certificate.

### 6.2. Các loại lỗi TLS theo chặng

| Quan sát | Có thể thuộc chặng | Dữ liệu nên tìm |
| --- | --- | --- |
| Client báo `certificate verify failed`, không có HTTP status | Client→edge hoặc endpoint đang kết thúc TLS cho client | SNI, chain, SAN, trust store, clock, cert rotation |
| Client TLS OK, proxy trả HTTP 502 | Edge/ingress có thể lỗi kết nối/TLS tới upstream | Upstream host, TLS handshake failure reason, verify/SNI/CA, proxy retry |
| Gateway báo `upstream reset before response` | Proxy→backend hoặc một upstream trung gian | TCP reset, TLS handshake, idle timeout, app crash, proxy detail |
| mTLS deny ở service mesh | Sidecar↔sidecar/service | Peer identity, certificate policy, trust domain, mesh logs |
| HTTP/3 lỗi nhưng HTTP/2 tốt | QUIC/UDP edge termination hoặc đường UDP khác | Client protocol, UDP/443, QUIC qlog/handshake, policy/MTU |

**Không dùng `curl -k` hoặc `openssl` không xác minh cert như phương thức “khắc phục” mặc định.** Nếu kiểm thử có yêu cầu tạm bỏ verification trong lab, phải làm dưới quyền và ghi rõ thử nghiệm không chứng minh TLS an toàn; trong chẩn đoán vận hành ưu tiên xác thực đúng.

## 7. SNI, HTTP Host/:authority và upstream hostname không phải một

Các trường chọn đích có thể khác nhau:

- **DNS name:** tên mà client tìm IP để kết nối.
- **TLS SNI:** hostname gửi trong ClientHello khi dùng SNI và không bị ECH che; dùng để chọn TLS configuration/cert và đôi khi route.
- **HTTP/1.1 Host** hoặc **HTTP/2/HTTP/3 `:authority`:** authority của request, được gateway dùng chọn virtual host/route.
- **Upstream SNI/Host:** proxy có thể **giữ nguyên hoặc viết lại** khi gọi backend, tùy cấu hình.
- **Upstream address:** IP/port hoặc logical service target mà proxy thực sự kết nối.

Ví dụ:

```text
Client URL             https://api.demo.example/v2/orders/42
Client TCP peer        198.51.100.20:443
Client TLS SNI         api.demo.example
Client HTTP :authority api.demo.example
Edge upstream target   ingress.internal.example:443
Edge upstream TLS SNI  ingress.internal.example
Ingress route          /v2/orders/* -> orders-v2
Selected backend       10.50.3.12:8443
Backend TLS SNI        orders-v2.internal.example
```

Các trường trên được viết **theo một request giả định**. Nếu client báo 404, có thể route host/path của ingress sai dù client handshake TLS hoàn toàn hợp lệ. Nếu upstream TLS báo hostname mismatch, client→edge vẫn có thể hoạt động; lỗi nằm ở việc edge kết nối/verifying cert của upstream.

**ECH (Encrypted ClientHello):** một observer ở giữa đường có thể không nhìn thấy tên server nội bộ trong ClientHello; không kết luận “SNI không có” hoặc “chỉ có domain công khai nên request đúng host đó” nếu hệ thống dùng ECH. Trong log của terminator có quyền, tên được xử lý có thể khác metadata wire.

## 8. Kết thúc TLS không đồng nghĩa backend thực xử lý

Một proxy kết thúc TLS có thể:

- **Trả cache hit:** không gửi request mới tới backend.
- **Trả deny/challenge:** WAF/authorization policy tạo 401/403 trước backend.
- **Trả route-not-found 404:** không có upstream target.
- **Trả 502/503/504:** upstream connection/response gặp lỗi; backend có thể **chưa nhận request**, hoặc đã nhận nhưng trả không kịp.
- **Trả redirect:** HTTP→HTTPS, thêm slash hoặc login redirect theo chính sách.
- **Chọn upstream rồi retry:** một request từ client có nhiều attempts đến nhiều backend.
- **Phục vụ response được ghép:** gateway có thể gọi nhiều microservices, tổng hợp dữ liệu trước khi trả.

Vì vậy câu “TLS đã terminate ở ingress, nên ingress là backend xử lý” là sai: ingress **xử lý TLS/HTTP routing**, còn code nghiệp vụ có thể ở workload khác. Để biết backend thực, cần bằng chứng **per-request** từ upstream selection và chính service.

### 8.1. Có thể có nhiều “backend” theo góc nhìn của mỗi hop

CDN gọi một origin LB, LB gọi ingress, ingress gọi API gateway và gateway gọi service. Trong log CDN, **origin LB** là upstream/back-end của CDN; trong log ingress, **orders-v2 pod** mới là backend của HTTP request. Khi giao tiếp giữa các nhóm, ghi rõ:

> “Backend của **ingress route `orders-v2`** là pod `orders-v2-7`, chứ không phải origin target `10.50.1.10` của CDN.”

Không dùng một từ “backend” không kèm layer khi hệ thống có nhiều proxy.

## 9. Tìm backend thật bằng request ID, trace và upstream address

Định danh theo **request**, không chỉ theo **connection**. Một cách vận hành tốt:

1. Bắt đầu từ **HTTP request ở client**: method, URL đã redact, timestamp, request/trace ID, status và timing.
2. Tìm cùng ID ở **edge/CDN**: edge có trả từ cache/WAF không, có chọn origin không, chọn upstream nào?
3. Ở **ingress/gateway**: route name, upstream cluster, **upstream host:port**, response code, response flag/error detail, retry count.
4. Tại **backend**: đúng replica/pod/process đã ghi request ID, route handler, thời điểm nhận và kết quả logic.
5. Nếu request được **retry**, ghi **mỗi attempt** và backend tương ứng, không chỉ upstream cuối.
6. Đối chiếu timestamps và **clock skew**; timestamp từ hai máy chưa đồng bộ không dùng trực tiếp để kết luận latency hop.

### 9.1. Ví dụ log ba tầng có liên kết

```text
Client:
  10:12:01.010 GET /v2/orders/42  req_id=req-lab-9  HTTP 200  total=0.183s

Edge:
  10:12:01.018 req_id=req-lab-9 route=api-origin cache=MISS
  downstream_status=200 origin_status=200 origin=10.50.1.10

Ingress:
  10:12:01.040 req_id=req-lab-9 route=orders-v2
  upstream_cluster=orders-v2 upstream_host=10.50.3.12:8443
  upstream_status=200 attempts=1 downstream_status=200

Backend orders-v2-7:
  10:12:01.052 req_id=req-lab-9 pod=orders-v2-7
  method=GET route=/v2/orders/{id} status=200 duration_ms=81
```

**Kết luận có cơ sở:** với request `req-lab-9`, ingress chọn `10.50.3.12:8443` và backend `orders-v2-7` ghi đã xử lý route nghiệp vụ. Client peer vẫn là `198.51.100.20`; edge có thể là TLS terminator của client. **Không suy** tất cả request khác cùng connection hoặc hostname đều tới backend này.

### 9.2. Correlation ID có thể không đáng tin nếu do client tự cấp

Header `X-Request-ID`, `X-Correlation-ID` và `traceparent` có ích nhưng cần có **trust boundary**. Client có thể tự đặt ID, gửi trùng ID hoặc giả mạo. Gateway/trace collector nên sinh hoặc chuẩn hóa ID theo chính sách; khi chứng minh đường đi, so thêm timestamp, route, source context và upstream target. Log có thể bị sampling hoặc ingestion delay, vì vậy **không thấy log** chưa đủ chứng minh service không nhận request.

## 10. Header Forwarded và X-Forwarded-*: danh tính nguồn có thể bị giả

Khi proxy terminate kết nối rồi tạo upstream connection, backend có thể thấy **source IP của proxy**, không phải client thật. Proxy thường chuyển context qua:

- **`Forwarded`** (cú pháp chuẩn, ví dụ `for=`, `proto=`, `host=`).
- **`X-Forwarded-For`** chứa chuỗi địa chỉ các hop theo quy ước của triển khai.
- **`X-Forwarded-Proto`** có thể chỉ scheme client ban đầu.
- **`X-Forwarded-Host`**, `X-Real-IP` hoặc metadata tương đương.
- **PROXY protocol** (v1/v2) trên một số kết nối TCP khi hai đầu hỗ trợ, đưa thông tin địa chỉ nguồn/đích ngoài lớp HTTP.

### 10.1. X-Forwarded-For không phải bằng chứng IP nguồn được xác thực

Giả sử backend nhận:

```text
Remote TCP peer: 10.50.2.10
X-Forwarded-For: 192.0.2.10, 203.0.113.15
X-Forwarded-Proto: https
```

Không được chọn **IP đầu chuỗi** rồi mặc định đó là client thật. Client có thể đã tự gửi header; proxy có thể append, replace hoặc preserve. Cách đọc phải dựa trên **danh sách trusted proxies** và quy tắc sanitize/append ở **biên tin cậy**. Địa chỉ trong header không thể thay thế source packet mà thiết bị mạng thực sự thấy ở mỗi chặng.

Header `X-Forwarded-Proto=https` cũng **không chứng minh** proxy→backend có TLS. Nó có thể mô tả client-facing scheme dù upstream đang dùng HTTP plaintext. Nếu backend dùng giá trị không tin cậy để xây redirect/cookie URL, có thể gây HTTPS redirect loop hoặc policy sai. Việc thay đổi trusted-proxy settings là quyết định bảo mật, không phải mẹo khắc phục tùy tiện.

### 10.2. PROXY protocol và lỗi vì cấu hình không tương thích

PROXY protocol có thể truyền thông tin peer ban đầu đến service/LB kế tiếp, nhưng chỉ khi **sender và receiver cùng hỗ trợ và bật ở đúng listener**. Nếu một phía gửi header PROXY còn phía kia chờ TLS ClientHello hoặc HTTP request trực tiếp, kết nối có thể bị reject/reset, không hình thành HTTP response hợp lệ. Khi gặp lỗi, xem cấu hình listener ở hai phía và packet đầu của kết nối trên một môi trường được phép; không bật PROXY protocol chỉ vì muốn “giữ IP client”.

## 11. Cân bằng tải: cách chọn backend không cố định

Load balancer có thể dùng round robin, least connections, weighted routing, consistent hashing, source-IP affinity, cookie affinity, request headers, health state và chính sách failover. Từng loại chọn mục tiêu ở **thời điểm khác nhau**:

| Cơ chế | Đơn vị ảnh hưởng | Hậu quả khi chẩn đoán |
| --- | --- | --- |
| L4 flow hashing | Một flow TCP/UDP 5-tuple | Nhiều request HTTP/2 trên cùng flow có thể tới cùng L4 target, nhưng proxy L7 phía sau vẫn đổi backend |
| L7 round robin/weighted | Mỗi request hoặc stream theo cấu hình | Hai request trên cùng downstream connection có thể tới hai service replicas |
| Least connections | Kết nối hoặc request đang mở tùy sản phẩm | Kết quả thay theo tải, khó suy từ thứ tự request |
| Sticky session/cookie | Client/session theo policy | Có thể hết hạn, failover hoặc không áp dụng cho mọi route |
| Consistent hash | Header/key/cookie/IP | Key thay hoặc cluster membership thay có thể đổi target |
| Canary/blue-green | Route/header/weight/version | Chỉ một nhóm request lỗi ở backend mới |
| Active health checking | Sự tồn tại của backend trong pool khả dụng | “Healthy” không xác nhận route nghiệp vụ hoặc một request cụ thể tốt |

**Không dùng “round robin: request thứ 2 chắc vào pod B”** khi chưa có per-request upstream log. HTTP/2 multiplexing, connection reuse, retries, health state và nhiều LB tầng làm dự đoán ấy dễ sai.

### 11.1. Health check không đồng nghĩa request thực chạy được

Health probe có thể gọi `GET /health` trên một port, trong khi request khách hàng gọi `POST /orders` yêu cầu DB, auth và phiên bản schema khác. Một backend **healthy** cho probe vẫn có thể trả 404/500/timeout cho endpoint chính. Ngược lại, một probe không đủ quyền hoặc sai hostname có thể đánh dấu backend unhealthy dù service phục vụ route khác ổn.

Khi pool có lỗi, kiểm **health check target/method/port/Host/expected status**, trạng thái và lý do unhealthy, thời gian thay đổi, route của request thật, thay vì ép traffic tới một instance theo phỏng đoán.

### 11.2. Retry khiến một request có nhiều backend

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Backend A
    participant B as Backend B
    C->>G: GET /v2/orders/42 (req-lab-10)
    G->>A: Attempt 1
    A--xG: Reset / timeout
    G->>B: Attempt 2, retry
    B-->>G: HTTP 200
    G-->>C: HTTP 200
```

Client chỉ thấy **200** nhưng backend A đã được thử và có lỗi. Nếu report “backend B xử lý request thành công” thì đúng ở nghĩa B sinh response cuối; nếu nói “A chưa từng nhận request” thì **không có cơ sở**. Với POST/PUT hoặc thao tác không idempotent, retry tự động còn có rủi ro duplicate side effects; chỉ phân tích cơ chế retry theo policy, không tự bật retry cho mọi method.

## 12. Tìm vị trí tạo 4xx/5xx và hiểu upstream status

| Triệu chứng client | Những nguồn có thể tạo | Dữ kiện cần đối chiếu |
| --- | --- | --- |
| **400** | Edge/ingress HTTP parser, Host/:authority mismatch, app validation | Request framing, edge reason, upstream selected, service validation log |
| **401/403** | WAF/edge, auth proxy, gateway RBAC, app authorizer | Rule ID, principal, auth decisions, request ID và upstream hit |
| **404** | CDN negative cache, ingress route-not-found, app route/resource | Route match, cache status, upstream status, service trace |
| **502 Bad Gateway** | Proxy không nhận được response hợp lệ từ upstream; connect/TLS/reset/protocol failure | Upstream host, connect time, handshake reason, reset/error flags |
| **503 Service Unavailable** | Pool không có healthy target, overload/admission control hoặc app tự trả 503 | Health state, upstream target selection, source response log |
| **504 Gateway Timeout** | Proxy/gateway hết deadline chờ upstream | Request timeout policy, upstream attempt timing, app log, socket/route |
| **200 từ cache** | CDN/proxy phục vụ bản cache | Cache hit, Age, key, origin hit log |

**Bẫy:** status ở client có thể là status do **proxy viết lại**. Ví dụ backend trả 503, gateway chuyển thành 502 theo policy; hoặc backend trả 404 nhưng edge trả trang 200 từ cache trong một điều kiện khác. Ghi riêng **downstream status**, **upstream status** và **local reply reason** ở từng hop.

### 12.1. HTTP 502 không đủ kết luận backend “chết”

Một 502 có thể do:

- TCP connect tới upstream bị từ chối/reset, hoặc upstream không nghe cổng được chọn.
- Proxy không xác minh được **upstream TLS certificate** hoặc chọn sai SNI/ALPN.
- HTTP/2↔HTTP/1.1 protocol mismatch, malformed upstream headers.
- Backend đóng kết nối keepalive trước khi proxy tái sử dụng (race), hoặc reverse proxy xử lý sai connection state.
- Proxy còn route cũ tới pod đã rời pool, DNS/service discovery trễ cập nhật.
- Upstream trả response không hợp lệ; có thể lỗi ở **một proxy trung gian**, không phải service cuối.

Một log `upstream_status=502` không đồng nghĩa chính backend đã trả HTTP 502: với một số sản phẩm, trường này có thể phản ánh nỗ lực upstream hoặc local failure. Phải đọc **ngữ nghĩa trường log của sản phẩm** và reason flags; khi nghi, đối chiếu pcap và access log upstream.

## 13. Kiểm tra log NGINX, Envoy, HAProxy và cloud LB theo khái niệm

Phần này không giả định nền tảng đang dùng sản phẩm nào. Một số ví dụ tên field dưới đây là **định hướng đọc log**, không phải cấu hình có thể dán ngay lên production.

### 13.1. NGINX: các biến log thường hữu ích

Khi NGINX là reverse proxy/ingress, một số biến có thể được đưa vào access log:

```text
$remote_addr
$host
$request
$request_id
$status
$server_addr
$ssl_server_name
$ssl_protocol
$upstream_addr
$upstream_status
$upstream_connect_time
$upstream_header_time
$upstream_response_time
$request_time
```

**Không phải access log mặc định chứa tất cả biến.** `$upstream_addr` có thể có **nhiều giá trị** nếu có retry hoặc chuyển nhóm upstream; `$upstream_status` và các timing tương ứng cũng có thể chứa dãy giá trị. Phải đọc log format/thời điểm thực tế trước khi khẳng định một request chỉ đi một backend.

`$ssl_server_name` ghi SNI của connection client-facing theo điều kiện NGINX đang terminate TLS và có dữ liệu; nó không trực tiếp ghi SNI của TLS kết nối tới upstream. Muốn xác định upstream TLS, đọc `proxy_ssl_*` configuration/handshake logs hoặc các field liên quan theo vai trò sản phẩm. **Không mở rộng log bí mật/headers tùy tiện** chỉ để tìm thêm bằng chứng.

### 13.2. Envoy/service mesh: downstream khác upstream

Các log/telemetry của Envoy thường có những khái niệm:

| Nhóm trường | Ý nghĩa |
| --- | --- |
| Downstream remote/local address | Peer và listener mà Envoy nhận kết nối |
| Requested server name / downstream TLS metadata | SNI, TLS version/ALPN tại chặng downstream nếu áp dụng |
| Route name / virtual host | HTTP route được chọn |
| Upstream cluster / upstream host | Logical service và target attempt mà Envoy kết nối |
| Response code / response code details / response flags | Status và lý do local/upstream/timeout/reset theo cách Envoy ghi |
| Upstream transport failure reason | Dấu vết connect/TLS/protocol failure khi có |
| Duration / upstream timing | Tổng và một số pha chờ upstream |
| Request ID / trace IDs | Liên kết log và distributed trace giữa các hop |

Một field báo **upstream cluster=orders** chỉ cho biết nhóm đích được chọn, **chưa đủ** xác định pod thật; cần upstream host, endpoint identity và access log của pod. Nếu service mesh sidecar có inbound/outbound proxies, phải phân biệt **Envoy của ingress** với **sidecar của service**. Cả hai có thể terminate TLS/mTLS ở những chặng khác nhau.

### 13.3. HAProxy: log frontend và backend

HAProxy có thể vận hành ở chế độ TCP hoặc HTTP, terminate TLS hoặc passthrough; log thường mô tả frontend, backend, server selected, connection/queue/response timers và termination state. Cú pháp field thay theo `log-format`/mode/version. Một backend server label trong HAProxy không phải luôn là **process ứng dụng cuối** nếu sau nó còn một ingress/mesh gateway.

Với TCP mode, **không mặc định có HTTP status hoặc path** trong log; muốn biết application route cần log từ layer phía sau. Với TLS passthrough, HAProxy có thể thấy SNI qua inspect nhưng không giải mã HTTP data.

### 13.4. Cloud load balancer và CDN

Nền tảng cloud khác nhau về access logs, flow logs, target IDs và cơ chế TLS offload. Có thể có trường:

- Client/source address theo góc nhìn LB; VIP/listener/protocol.
- TLS version/cipher/hostname hoặc target TLS details khi có.
- Target group/target IP:port, selected target, health status.
- Frontend/target/backend status và thời gian xử lý từng chặng.
- Rule/route ID, WAF action, cache hit/miss và response flags.

**Flow log ACCEPT** chỉ nói chính sách ở điểm log đã chấp nhận flow, không bảo đảm proxy decrypt thành công hay backend đã tạo response. Một LB target **healthy** chưa chứng minh request của client tới nó. Ghi tên product/field theo log thực được đội vận hành cung cấp, không suy cấu trúc cloud chung cho mọi nhà cung cấp.

## 14. Packet capture: quan sát đâu và nhìn được đến đâu?

```mermaid
flowchart LR
    C["Client"] --> P1["Capture 1<br/>client→edge TLS"]
    P1 --> E["TLS edge"]
    E --> P2["Capture 2<br/>edge→ingress"]
    P2 --> G["Ingress / gateway"]
    G --> P3["Capture 3<br/>gateway→backend"]
    P3 --> B["Backend"]
```

### 14.1. Capturing trước điểm TLS termination

Ở chặng client→edge:

- Có thể thấy IP/port, TCP SYN/SYN-ACK/ACK, RTT TCP ước lượng, retransmission, TLS ClientHello metadata nếu không bị mã hóa/che.
- **Không đọc được HTTP path, cookie, status và body từ TLS encrypted payload** chỉ nhờ `tcpdump`.
- Nếu QUIC/HTTP/3, quan sát chủ yếu là UDP metadata và một số QUIC header fields; ACK/frames và HTTP/3 thường mã hóa.

### 14.2. Sau TLS terminator

Nếu upstream dùng HTTP plaintext theo kiến trúc, bản bắt trong mạng nội bộ **có thể** đọc HTTP. Nếu upstream tiếp tục dùng TLS/mTLS, bản bắt **vẫn mã hóa**; không suy “vẫn encrypted nên chưa terminate TLS ở edge”.

Một TLS-terminating proxy có thể giải mã để route rồi **mã hóa lại**, vì thế pcap ở hai phía đều có TLS nhưng là **hai handshake/sessions riêng**. Xác minh bằng per-hop listener/log và tuple, không chỉ bằng việc thấy hai cổng 443.

### 14.3. Cú pháp tcpdump minh họa

```bash
# Client side: thấy IP/port/TCP handshake với edge; chỉ chạy nơi được phép
sudo tcpdump -i eth0 -nn -s 0 -w client-edge.pcap \
  'host 198.51.100.20 and tcp port 443'

# Edge/ingress LAN: ví dụ quan sát phía upstream target
sudo tcpdump -i eth1 -nn -s 0 -w proxy-upstream.pcap \
  'host 10.50.1.10 and (tcp port 443 or tcp port 8080)'

# Nếu HTTP/3/QUIC dùng UDP/443, phải bắt UDP thay vì chỉ TCP
sudo tcpdump -i eth0 -nn -s 0 -w client-quic.pcap \
  'host 198.51.100.20 and (udp port 443 or icmp or icmp6)'
```

Các lệnh **minh họa**; phải thay interface/IP/port theo kết quả route/connection thực tế, không giả định mọi edge có `eth1`. Khi proxy dùng SNAT, pod NAT, overlay/veth, cloud offload hoặc service mesh, một packet có thể đổi source/port hoặc đi interface khác. Một bản bắt **không thấy packet** có thể do capture filter, interface hoặc offload, **chưa đủ** kết luận proxy drop.

Packet capture có thể chứa secrets ứng dụng khi chặng nội bộ plaintext, hoặc metadata nhạy cảm khi encrypted. Chỉ bắt trong phạm vi được cấp phép, giới hạn thời gian, bảo quản và redact đúng chính sách. Không xuất TLS session keys của khách hàng chỉ để xác định backend nếu log per-request đã đủ.

### 14.4. Wireshark và sự khác nhau giữa các kết nối

Các display filters hữu ích:

```text
tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.analysis.retransmission
tls.handshake.type == 1
tls.handshake.type == 2
http
http2
udp.port == 443
quic
```

Đây là **display filters** (chọn một biểu thức), khác capture filter BPF. Với HTTP/2/TLS, `http2` có thể không hiển thị nội dung nếu thiếu decryption keys; với HTTP/3, QUIC mã hóa HTTP data. Nếu edge terminate TLS rồi tạo **TCP connection mới**, **TCP sequence numbers/stream index trước và sau proxy không khớp nhau**; phải ghép bằng request ID, tuple, timestamp, access logs/trace. Khi chỉ có L4 NAT forwarding, cần phân biệt với TCP proxy trước khi so sequence.

## 15. Connection reuse, multiplexing và upstream pools

Trong HTTP/1.1 keep-alive, một TCP/TLS connection có thể phục vụ nhiều request tuần tự. Trong HTTP/2, một connection có thể mang nhiều request **streams đồng thời**. Trong HTTP/3, một QUIC connection cũng multiplex nhiều streams. Điều này có hệ quả:

- **Một client connection** không tương đương **một HTTP request**.
- **Một TLS handshake** không nhất thiết xảy ra cho mọi request, nên so request latency với handshake latency phải tách connection mới/cũ.
- **Một upstream connection** có thể phục vụ nhiều downstream requests; nếu proxy reuse pool, cùng một request ID không suy ra một TCP connection riêng.
- **Một request** có thể thử nhiều targets khi retry/hedging, dù client chỉ nhận một response cuối.
- **Session affinity** có thể giữ nhóm request đến cùng backend nhưng không bảo đảm khi scale, instance down, cookie expired hoặc cluster failover.
- **HTTP/2 stream resets/GOAWAY** có thể làm proxy thử lại/đóng luồng; không tự coi đây là TCP reset hoặc backend application crash.

### 15.1. Tác động lên việc đo tỷ lệ lỗi theo backend

Nếu backend B trả lỗi cho 5% request nhưng chỉ 1% connection đến B, đếm connection theo IP backend sẽ đánh giá sai mức ảnh hưởng. Báo cáo phải thống nhất đơn vị: **request**, **upstream attempt**, **connection**, **pod**, **bytes** hay **tỷ lệ traffic weight**. Với mỗi attempt, ghi target, status/error và thời gian; một request có thể có nhiều attempts.

## 16. Phân biệt kết nối hỏng với HTTP route hỏng

| Triệu chứng | Lớp đang có bằng chứng | Phép kiểm tiếp |
| --- | --- | --- |
| DNS không có A/AAAA, client không tạo socket | DNS/resolver | Truy vấn resolver, split DNS, IP family |
| TCP connect timeout tới VIP | IP/routing/firewall/L4 | Client pcap SYN, LB frontend packet/flow logs, route chiều về |
| TCP established, TLS handshake fail ở client | Client→terminator | SNI/ALPN/cert/mTLS/TLS logs của listener |
| TLS client thành công, HTTP 404 | Có một HTTP-speaking component tạo 404 | Virtual host/route, ingress log, upstream hit |
| HTTP 502 và upstream TLS verify error | Proxy→upstream TLS | Backend cert/SNI/trust chain, upstream listener |
| HTTP 503 no healthy upstream | LB/pool policy | Health check configs, pool membership, endpoint availability |
| HTTP 504 upstream timeout | Proxy chờ backend/dependency quá deadline | Upstream per-attempt duration, app log, network path |
| Client nhận HTTP 200 nhưng app báo lỗi nghiệp vụ | Application semantics | JSON/grpc status, backend trace, auth/service |
| gRPC HTTP/2 200 nhưng `grpc-status: 14` | gRPC application/transport status | Trailers, mesh/backend logs, deadline/endpoint |
| HTTP/3-only fail, HTTP/2 tốt | UDP/QUIC path hoặc protocol listener | UDP/443 capture, edge QUIC logs, MTU/policy |

**Không quy TCP SYN timeout thành HTTP 503** nếu client chưa nhận HTTP response. Và ngược lại, một 503 do LB phát **không chứng minh** backend đã chấp nhận TCP connection của request đó.

## 17. Các điểm khó trong service mesh, Kubernetes và cloud

Một route ở ingress có thể chọn Kubernetes Service (logical VIP/DNS) rồi được định tuyến tới **EndpointSlice/pod IP**, hoặc đi qua thêm Envoy sidecar trước khi vào tiến trình. Cần tách:

1. **Ingress listener** nhận kết nối từ edge/client.
2. **Ingress route** chọn service/cluster.
3. **Discovery layer** chọn endpoint/pod IP và port theo thời điểm.
4. **Sidecar inbound listener** có thể terminate mesh mTLS; nếu có TLS ở phía app thì lại thêm một TLS session.
5. **Application process** xử lý HTTP/gRPC và có access logs/traces.
6. **Dependency/service call** tiếp theo có thể ở nhiều backend khác, không phải target của ingress ban đầu.

**Không đủ:** “Ingress route tới service `orders`” để kết luận replica nào đã xử lý. Cần per-request upstream endpoint và pod trace/identity; trong một số kiến trúc, upstream address ở ingress là **local sidecar/hop khác**, chưa phải app cuối. Nếu sidecar mTLS hỏng, client có thể thấy 503/502 dù ingress TLS hoàn toàn bình thường.

### 17.1. Network namespace và capture trong container

Capture ở host NIC có thể không thấy đường loopback nội bộ của pod; capture ở pod có thể thấy veth traffic trước NAT và không giống gói trên uplink. Một node có nhiều containers và CNI overlay có thể thêm header/tunnel. Trước khi kết luận packet “mất” tại service mesh, phải xác định **capture point, namespace, interface, source/port sau NAT và đường trả lời**. Không tự vào namespace/pod production hoặc bật debug rộng nếu chưa được cấp quyền.

### 17.2. mTLS identity không tự lan đến ứng dụng

Mesh mTLS xác thực **workload identity giữa sidecar/proxy** theo thiết kế. Ứng dụng bên trong có thể nhận HTTP từ local sidecar trên loopback hoặc chặng khác; nó không nhất thiết tự nhận client certificate. Nếu auth middleware dựa vào identity headers, phải biết proxy nào **tin cậy, sanitize và ký/propagate** metadata. Không tin trực tiếp header identity do người dùng bên ngoài gửi.

## 18. HTTP/3 và gRPC: terminator có thể đổi giao thức

Một CDN/edge có thể nhận **HTTP/3/QUIC UDP/443** từ client, terminate QUIC/TLS rồi mở **HTTP/2/TCP/TLS** hoặc HTTP/1.1 tới origin. Vì vậy:

- Client pcap thấy **UDP**, origin pcap thấy **TCP**; đây có thể là chuyển đổi giao thức bình thường.
- QUIC Connection ID và packet numbers không xuất hiện trên TCP origin connection.
- Lỗi UDP/443 giữa client và edge không thể giải quyết bằng việc tìm TCP retransmission ở origin.
- HTTP/3 status ở client và HTTP/2 upstream status phải được ghép qua request/trace logs, không qua TCP stream number.

Đối với **gRPC**, nhiều triển khai dùng HTTP/2; một client có thể nhận `:status: 200` nhưng RPC thất bại với `grpc-status` trong trailers. Một ingress không hỗ trợ h2c hoặc chuyển gRPC thành HTTP/1.1 sai cấu hình có thể trả HTTP 404/502/protocol error. Khi xác định backend thực, cần ghi:

- Protocol ở **mỗi chặng** client→edge, edge→gateway và gateway→service.
- HTTP status vs gRPC `grpc-status`, trailers và deadline.
- gRPC path `/package.Service/Method` so với route match.
- Backend/sidecar nào đã ghi RPC method và application result.

**Không dùng HTTP 200 làm bằng chứng gRPC thành công**; cũng không lấy HTTP 404 của ingress làm bằng chứng resource bên trong gRPC service không tồn tại.

## 19. Khi có cache, WAF, auth hoặc redirect: backend có thể không được gọi

Một response HTTP hợp lệ có thể chỉ kết thúc ở edge:

| Kiểu xử lý tại edge | Client có thể nhận | Backend origin có thể nhận request mới? | Log chứng minh |
| --- | --- | --- | --- |
| **Cache HIT** | 200, 301, 404 hoặc response đã cache theo policy | Không nhất thiết | Edge cache status, Age/key, origin hit log |
| **WAF deny** | 403/4xx theo policy | Thường không, nếu local block | Rule/action/request ID, upstream not selected |
| **Auth challenge** | 401 hoặc redirect login | Có thể không tới API backend | Auth decision log, redirect chain |
| **No-route** | 404/503 tùy proxy | Không | Route match, local reply reason |
| **Redirect tại proxy** | 301/302/307/308 | Không nhất thiết | Config/policy redirect và edge log |
| **Request retry** | Mã cuối cùng có thể là 200 | Có thể nhiều backend đã được gọi | Per-attempt upstream logs |

HTTP cache có thể lưu một số 4xx/response theo chính sách; **cache hit không đồng nghĩa origin khỏe hoặc được gọi ở thời điểm đó**. `Age` hoặc vendor cache header là manh mối, không chứng minh origin chưa từng nhận một request tương tự. Cần xem cache key (Host/path/query/headers theo thiết kế), TTL và edge logs.

## 20. Tình huống A — Client thấy CDN IP nhưng app nhận request ở pod khác

**Dữ liệu giả định:**

- Client `curl` ghi `remote_ip=198.51.100.20` và HTTP 200.
- TLS certificate trên client hợp lệ cho `api.demo.example`.
- CDN log: `cache=MISS`, `origin=10.50.1.10`, `req_id=R11`.
- Ingress log: `upstream_host=10.50.3.12:8443`, `req_id=R11`.
- Backend `orders-v2-7` access log: `req_id=R11`, route `GET /v2/orders/{id}`, status 200.

**Kết luận:** client kết nối tới CDN edge; TLS client-facing được CDN terminate nếu cấu hình/log handshake xác nhận; request `R11` thực sự được backend `orders-v2-7` xử lý. CDN IP **không phải backend application**. Cần ghi riêng mỗi chặng TLS nếu có re-encryption, không chỉ chứng chỉ client.

## 21. Tình huống B — TLS passthrough khiến ingress không thấy HTTP path

**Dữ liệu giả định:** L4 LB có listener TCP passthrough và chọn backend theo SNI; trên LB thấy TLS ClientHello, nhưng log không có URL path; backend ghi đã terminate TLS và xử lý request. Một kỹ sư kết luận LB hỏng vì “không ghi HTTP path”.

**Giải thích:** với **TLS passthrough thật**, LB không có plaintext HTTP để log path. Đây không phải thiếu khả năng forward. Xác minh listener mode, pcap/connection logs, TLS certificate/handshake tại backend và request ID trong app logs. Không bật TLS decryption toàn hệ thống chỉ để có path tại LB.

## 22. Tình huống C — Client TLS tốt, gateway trả 502 vì upstream TLS

**Dữ liệu giả định:** Client handshake với edge TLS A thành công rồi nhận HTTP 502. Gateway log cùng request ID cho `upstream_connect_target=10.50.3.11:8443`, reason `upstream_tls_verify_failed`; app không có request hit, backend certificate SAN không khớp upstream SNI gateway đang dùng.

**Kết luận:** điểm lỗi có bằng chứng tại **gateway→backend TLS**, không phải client certificate. Cần kiểm route target, upstream SNI, cert SAN/chain/trust store và rotation; đội có quyền sửa cấu hình theo thiết kế, sau đó đo lại cả TLS B và HTTP response. Không dùng `-k` để che vấn đề xác thực.

## 23. Tình huống D — 503 do pool không có healthy endpoints

**Dữ liệu giả định:** Edge/ingress trả 503 và local reply reason `no_healthy_upstream`; service replica A/B đang chạy nhưng health probe yêu cầu sai path/Host. Client `curl` TCP/TLS tới ingress thành công. Không có upstream host cho request đó.

**Kết luận:** 503 được ingress tạo vì **pool đang không có target khả dụng theo health policy**, không chứng minh app đã xử lý request. Xem health check protocol/path/port/expected status, endpoint discovery, replica readiness và timestamps; sửa bằng cơ chế quản trị, rồi xác minh request thật cùng target và backend access log.

## 24. Tình huống E — Một request có hai upstream attempts

**Dữ liệu giả định:** Request `R12` được ingress gửi tới backend A và mất 200 ms chờ reset; gateway retry backend B, B trả 200 sau 40 ms. Client thấy HTTP 200 với tổng khoảng 280 ms. Backend A có partial request log; backend B ghi xử lý thành công.

**Kết luận:** B tạo response cuối, nhưng A cũng có thể đã nhận hoặc thực thi một phần. Không báo “chỉ B tham gia”. Đọc retry/attempt logs và idempotency semantics; nếu là nghiệp vụ thanh toán, phải kiểm được side effects/trạng thái theo policy thay vì bật thêm retry để giảm lỗi.

## 25. Tình huống F — X-Forwarded-Proto sai gây redirect loop

**Dữ liệu giả định:** Client dùng HTTPS tới CDN; CDN terminate TLS rồi gọi ingress bằng HTTP. Ingress/app không tin đúng proxy chain, coi request là HTTP và trả redirect về HTTPS; client tiếp tục HTTPS qua CDN, lặp nhiều lần.

**Kết luận:** có nghi vấn tại **trusted proxy scheme propagation / redirect policy**; TLS client-facing có thể hoàn toàn hợp lệ. Thu redirect chain, `Location`, CDN/ingress logs, `X-Forwarded-Proto` do trusted proxy thực sự đặt. Không tin header do client gửi hoặc bỏ enforcement HTTPS để “hết loop” mà chưa xác minh.

## 26. Tình huống G — Canary làm 5% request 404

**Dữ liệu giả định:** Ingress route chia 95% tới `orders-v1` và 5% tới `orders-v2`. `orders-v2` chưa triển khai handler `GET /v1/orders/{id}`; client nhận 404 ngẫu nhiên. Edge IP và TLS certificate luôn giống nhau.

**Kết luận:** xác định backend **theo từng request ID và upstream cluster**. Nếu tất cả 404 đi vào canary v2 và 200 vào v1, có bằng chứng mạnh về khác biệt ứng dụng/route ở v2. Đừng quy lỗi cho DNS hoặc edge TLS chỉ vì cùng hostname lúc được lúc không.

## 27. Tình huống H — HTTP/3 ở edge, HTTP/2 ở origin

**Dữ liệu giả định:** Browser báo HTTP/3; client pcap chỉ thấy UDP/443 tới edge. Ingress pcap/log lại cho HTTP/2/TCP tới backend. Người vận hành nghĩ “người dùng không thực sự chạy HTTP/3” vì origin không thấy UDP.

**Giải thích:** CDN có thể **terminate QUIC/TLS của HTTP/3** rồi dùng HTTP/2 cho chặng origin. Phải xem client HTTP version/edge protocol logs và upstream transport riêng. Không thể so QUIC packet numbers với TCP sequence ở origin; dùng request IDs và timestamps để ghép.

## 28. Tình huống I — Backend access log không thấy request

**Dữ liệu giả định:** Gateway ghi `upstream_host=10.50.3.12` và downstream 504. Service log của pod-7 không có request ID, nhưng gateway counter cho biết đã attempted connect đến IP pod. Một người kết luận pod không nhận packet.

**Giới hạn:** **không có application access log** có thể do sampling, request bị chặn trước middleware, pod khác gắn IP sau rollout, retry, hoặc event chưa ingest. Muốn kết luận, cần socket/sidecar logs, pcap ở pod/host, container identity và time window. Một attempted connect chưa chứng minh HTTP request đã tới process.

## 29. Những sai lầm nên loại bỏ

| Kết luận vội | Vì sao sai | Cách kiểm |
| --- | --- | --- |
| “DNS trả IP nào thì backend đó xử lý” | DNS thường trỏ VIP/CDN | Client peer + per-request upstream host + backend log |
| “Chứng chỉ trên client thuộc pod xử lý” | Có thể là CDN/ingress TLS terminator | Config/listener + TLS handshake của từng chặng |
| “Thấy SNI là đã decrypt TLS” | TLS passthrough có thể đọc SNI chưa mã hóa | Listener mode, key ownership, downstream HTTP logs |
| “Client TCP peer là final backend” | Có thể proxy/forward proxy/CDN | Per-hop connections và request trace |
| “Upstream cluster name cho biết pod” | Cluster là nhóm endpoint | Upstream host/IP:port + pod identity |
| “Một request luôn có một upstream attempt” | Gateway có retry/hedge/failover | Per-attempt log và retry count |
| “HTTP 200 chứng minh không backend nào lỗi” | Retry/cache có thể che lỗi | Cache status, attempt logs |
| “Không thấy app log nghĩa app không nhận request” | Sampling/log coverage/replica khác | Gateway trace/counters, pod/sidecar pcap |
| “X-Forwarded-For đầu chuỗi là client thật” | Header có thể bị giả | Trusted proxy chain, sanitize |
| “X-Forwarded-Proto=https chứng minh upstream TLS” | Chỉ thường mô tả client-facing scheme | Upstream TLS handshake log, listener mode |
| “TLS đã terminate rồi thì chặng sau plaintext” | Có thể re-encrypt/mTLS | Xem từng session và pcap/handshake logs |
| “HTTP 502 nghĩa backend process crash” | Có thể TLS verify, route, reset hoặc protocol mismatch | Upstream failure reason, TCP/TLS/backend logs |
| “Healthy target luôn xử lý API đúng” | Health path khác nghiệp vụ | Test endpoint thực và backend trace |
| “Chỉ có TCP ở origin nên không có HTTP/3” | Edge có thể chuyển QUIC→HTTP/2 | Per-hop protocol logs |
| “Cứ đổi LB weight để xác định lỗi” | Thay đổi trạng thái và có thể ảnh hưởng khách hàng | Quan sát request-target logs trước, chỉ thay khi có kế hoạch |

## 30. Quy trình triage có thể lặp lại

Thực hiện theo trình tự từ **client-facing đến application-facing**:

1. **Chốt request mục tiêu:** user/tenant được ẩn danh, method, hostname, path an toàn, thời điểm, error/status, protocol, request ID.
2. **Chốt IP peer của client:** DNS/route, forward proxy/VPN, TCP hoặc UDP endpoint; xác nhận bằng curl/browser/socket/pcap.
3. **Chốt client-facing TLS:** SNI/ALPN, handshake, cert/trust, listener mode của peer; nếu QUIC dùng QUIC/TLS endpoint logs.
4. **Đọc edge decision:** cache hit, WAF/auth deny, route to origin, local reply, upstream connect/error.
5. **Đọc ingress/gateway:** matched route, upstream cluster, host/IP:port, TLS mode, attempt/retry count, status và timing.
6. **Xác minh backend:** pod/process/version nhận đúng request ID, route handler, auth, dependency và response.
7. **So phản hồi chiều về:** upstream response có qua gateway/edge và có bị rewrite/cache không?
8. **Định vị latency:** DNS, TCP, TLS, TTFB, upstream connect/response, retries, backend processing; nếu cần đối chiếu packet capture và log.
9. **Giới hạn kết luận:** nơi nào đã thấy trực tiếp, nơi nào mới suy luận, chặng nào thiếu log/capture.
10. **Xác minh sau thay đổi được phép:** thử lại cùng URL, identity, protocol, site/region và kích thước, ghi per-request backend và kết quả.

### 30.1. Ma trận ranh giới

| Ranh giới | Nếu chưa thấy request | Bằng chứng để đi tiếp |
| --- | --- | --- |
| Client→edge | DNS, IP/route, proxy/VPN, firewall, capture point | Client socket/pcap, edge frontend accept |
| Edge TLS→HTTP | TLS certificate/SNI/ALPN/mTLS, QUIC listener | Handshake success và edge HTTP log |
| Edge→origin/ingress | CDN cache/WAF/local reply, upstream route/connect | Edge origin attempt log, ingress receive log |
| Ingress→gateway | Host/path rewrite, route, L4/L7 policy | Matched route, target cluster, gateway receive log |
| Gateway→backend | Health/endpoint discovery, upstream TLS/mesh, retry | Upstream host/attempt, sidecar/backend receive |
| Backend→response | Handler, auth, dependency, deadlines | Application trace/status, gateway upstream response |
| Response→client | Proxy rewrite/cache, body transfer, connection reset | Downstream status, pcap, client HTTP result |

## 31. Mẫu biên bản điều tra

```text
Incident ID, thời điểm ISO 8601/timezone:
Triệu chứng / phạm vi user, site, region, URL, protocol:
Client address/interface/VPN/forward proxy; DNS A/AAAA:
Client peer IP:port, TCP/UDP flow, curl exit code:
TLS client-facing: SNI, ALPN, TLS version, certificate validation:
Edge/CDN PoP and request ID, cache/WAF/auth/local reply:
Edge downstream status, origin target, upstream status/time:
Origin/LB listener IP:port, passthrough/terminate/re-encrypt:
Ingress route name, Host/:authority, path rewrite:
Gateway upstream cluster, chosen host:port, retry/attempt list:
Upstream TLS: SNI/cert verification, ALPN, handshake/error:
Service mesh inbound/outbound TLS identity nếu có:
Backend pod/process/version thực sự nhận request ID:
Backend handler/status/duration và dependencies:
HTTP/1.1 vs HTTP/2 vs HTTP/3; gRPC grpc-status nếu liên quan:
Trusted-proxy settings; Forwarded/XFF/XFP đã sanitize chưa:
Capture points, source/destination/NAT, offload và clock offset:
End-to-end DNS, TCP, TLS, TTFB, total; upstream timings:
Điểm đầu tiên tạo hoặc sửa response:
Điểm cuối đã quan sát trực tiếp request đi qua:
Giả thuyết, bằng chứng ủng hộ/phản bác và giới hạn:
Quyền thay đổi, owner, rollback:
Phép đo lại từ chính client, cùng request/identity/protocol:
```

## 32. Bài thực hành có lời giải

Các bài tập dùng **lab cô lập** hoặc hệ thống được phép quan sát; không tắt WAF, bỏ TLS verification, đổi LB weights, thêm header giả identity hoặc xem token thật để tái hiện.

### Bài 1 — Ba điểm có trùng nhau không?

**Dữ kiện:** Client peer là `198.51.100.20`. CDN có TLS handshake log với client, origin TLS tới `10.50.1.10`. Ingress ghi `upstream_host=10.50.3.12:8443`. Backend pod-7 ghi request ID.

**Câu hỏi:** đâu là điểm nhận kết nối, điểm kết thúc TLS, backend xử lý?

**Đáp án:** client kết nối tới edge `198.51.100.20`; CDN terminate phiên TLS client-facing và tạo phiên upstream khác. Nếu ingress terminate origin TLS thì đó là một điểm TLS khác. Backend request cụ thể là pod-7/`10.50.3.12` theo log ghép ID; không được gọi CDN IP là application backend.

### Bài 2 — L4 passthrough

**Dữ kiện:** TCP LB chỉ pass bytes, thấy ClientHello và SNI nhưng không có URL; backend TLS listener ghi handshake và request `GET /health`.

**Đáp án:** TLS terminate tại backend hoặc terminator sau LB, không phải L4 passthrough LB. Thiếu HTTP path ở LB là kỳ vọng, không chứng minh traffic bị drop.

### Bài 3 — 502 do chặng nào?

**Dữ kiện:** Client TLS thành công tới edge; nhận HTTP 502. Edge log ghi `upstream_tls_verify_failed` với target `10.50.3.11`.

**Đáp án:** nghi upstream TLS edge→target; xem cert SAN, upstream SNI, CA/trust chain, listener và TLS log phía backend. Client cert chỉ xác nhận chặng đầu, không chứng minh chặng sau.

### Bài 4 — Có upstream cluster chưa đủ

**Dữ kiện:** Gateway route to cluster `orders-v2` gồm 10 pod, không ghi `upstream_host`. Client báo 404 ngẫu nhiên.

**Đáp án:** chưa xác định được pod nào trả 404. Cần bổ sung telemetry per-attempt/endpoint, request ID và backend access log; không đoán theo round robin hoặc DNS kết quả.

### Bài 5 — Client luôn thấy 200, nhưng có backend lỗi

**Dữ kiện:** Ingress thử backend A, nhận reset, rồi retry B thành công; client thấy 200.

**Đáp án:** B sinh response thành công, nhưng A có một failed attempt. Phải báo cả retries và latency, cân nhắc idempotency/side effects. Một 200 không chứng minh toàn bộ upstream healthy.

### Bài 6 — X-Forwarded-For chứa IP lạ

**Dữ kiện:** Request client tự gửi `X-Forwarded-For: 1.2.3.4` rồi edge append `192.0.2.10`; backend remote TCP peer là IP proxy.

**Đáp án:** không được tin `1.2.3.4` là nguồn thật. Phải dựa trusted proxy chain, chính sách strip/append và source packet tại edge; không dùng header chưa tin cậy cho authorization/rate limit.

### Bài 7 — HTTP 503 khi service đang chạy

**Dữ kiện:** Ingress log `no_healthy_upstream`; pod đang chạy nhưng health check vào sai port/path.

**Đáp án:** 503 do ingress không có target được coi healthy tại thời điểm đó. Kiểm health probe, listener, readiness và endpoint discovery; chưa có bằng chứng request thật tới app.

### Bài 8 — HTTP/3 ở client, TCP ở backend

**Dữ kiện:** Browser xác nhận HTTP/3, edge QUIC log ghi client connection, ingress chỉ thấy HTTP/2/TCP.

**Đáp án:** edge có thể terminate QUIC/TLS và dùng HTTP/2/TCP upstream. Hai protocol khác nhau theo chặng; phải ghép bằng request ID/trace, không so UDP CID với TCP SEQ.

### Bài 9 — 404 do canary hay do edge?

**Dữ kiện:** 404 chỉ trên request được route tới `orders-v2`, service v2 ghi route_not_found. Edge cache MISS và chuyển tiếp đúng.

**Đáp án:** có bằng chứng ứng dụng/route của v2 gây 404; không phải edge DNS/TLS. Xem route/version compatibility, deployment config và so request v1/v2.

### Bài 10 — Redirect loop với HTTPS đã hợp lệ

**Dữ kiện:** Client HTTPS tới CDN thành công; ingress nhận HTTP nhưng app không tin `X-Forwarded-Proto` nên redirect HTTPS liên tục.

**Đáp án:** kiểm trusted scheme propagation và app redirect/cookie policy; client-facing TLS có thể bình thường. Không bỏ HTTPS enforcement hoặc tin header của client tùy tiện.

### Bài 11 — Một backend không có access log

**Dữ kiện:** Gateway đã attempt connect đến pod IP, app không có log request.

**Đáp án:** chưa kết luận app không nhận packet; xác minh connection, sidecar/host pcap, middleware log coverage, pod identity/rollout, timeout và retry trước kết luận.

### Bài 12 — gRPC status khác HTTP status

**Dữ kiện:** Edge ghi HTTP/2 200; backend gRPC trả `grpc-status: 7`, ứng dụng báo lỗi quyền.

**Đáp án:** RPC thất bại `PERMISSION_DENIED` dù HTTP 200; xem service authorizer/interceptor và grpc trailers. Không dùng HTTP status 200 làm bằng chứng handler hoàn tất thành công.

### Câu hỏi tự kiểm tra nhanh

1. **TLS handshake thành công tới VIP có chứng minh backend app nhận request?** Không; có thể edge terminate và trả response ngay.
2. **SNI nhìn thấy ở L4 LB có chứng minh LB giữ khóa TLS?** Không; passthrough có thể đọc ClientHello metadata.
3. **`remote_ip` của curl cho biết backend cuối?** Không nếu có proxy/CDN/LB.
4. **`X-Forwarded-Proto: https` chứng minh proxy→backend dùng TLS?** Không; thường nói scheme phía client.
5. **Một HTTP/2 connection có thể có nhiều backend requests khác nhau?** Có, nếu L7 proxy route theo request/stream.
6. **Một downstream request có thể gọi hai upstream hosts?** Có, nếu retry/hedging được cấu hình.
7. **Ingress upstream cluster đủ để xác định pod?** Không; cần per-request host/endpoint.
8. **TLS re-encryption có thể tạo ba sessions?** Có, nếu có nhiều TLS terminators.
9. **Flow log ACCEPT chứng minh app trả response?** Không; chỉ cho biết action ở điểm log.
10. **Không thấy app access log chứng minh chưa tới app?** Không nếu log/capture không đầy đủ.
11. **Health check HTTP 200 có bảo đảm mọi API thành công?** Không.
12. **Trong HTTP/3, origin chỉ thấy TCP có mâu thuẫn?** Không nếu edge chuyển QUIC→HTTP/2.

## 33. Tiêu chí hoàn thành và kết luận

Một ca điều tra **điểm nhận kết nối, điểm kết thúc TLS và backend thực xử lý** được xem là có thể bàn giao khi:

- **Đúng luồng và đúng request:** ghi client IP/interface, peer IP/port, hostname, protocol, method/path an toàn, timestamp/request ID.
- **Chỉ rõ điểm nhận kết nối:** xác minh socket/flow đến VIP, CDN, forward proxy hay LB nào; không chỉ dựa DNS.
- **Chỉ rõ TLS theo từng chặng:** passthrough/termination/re-encryption, SNI, ALPN, cert verification, mTLS/trust boundary; không suy từ certificate của client rằng backend cuối đã kết thúc TLS.
- **Chỉ rõ upstream và backend per-request:** route/cluster, từng attempt, host/port, pod/process/handler và app response; nếu edge/cache tạo response, ghi rõ **không có backend hit được chứng minh**.
- **Chỉ rõ nơi sinh status/latency:** local reply, WAF/cache, upstream response, reset/timeout/TLS failure và sự khác nhau giữa downstream/upstream statuses.
- **Nêu giới hạn bằng chứng:** log sampling, NAT/proxy/mesh, capture offload, clock lệch và nội dung TLS/QUIC mã hóa.
- **Xác minh phục hồi:** sau thay đổi được cấp quyền, thử lại từ client ban đầu với cùng URL/identity/protocol/site; kiểm HTTP/gRPC status, DNS/TCP/TLS timing, request ID, backend target và log.

Kết luận đạt chuẩn có thể là: **“Client kết nối TCP/443 tới CDN `198.51.100.20` và hoàn tất TLS tại CDN. Request `R11` không được trả từ cache; CDN chuyển tới ingress, ingress chọn backend `10.50.3.12:8443`, và pod `orders-v2-7` ghi cùng request ID với status 200. TLS của chặng origin được xác nhận riêng trong gateway log. Chưa có cơ sở suy toàn bộ request khác đều vào pod này.”** Cách diễn đạt này tách **kết nối**, **TLS** và **xử lý ứng dụng**, tạo nền tảng truy vết DNS, IP, routing, TCP, TLS, HTTP và log theo đúng mục tiêu **NETWORK_TROUBLESHOOTING**.
