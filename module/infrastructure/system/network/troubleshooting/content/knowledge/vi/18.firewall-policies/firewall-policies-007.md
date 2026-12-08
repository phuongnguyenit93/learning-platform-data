# Kiểm tra chính sách egress, proxy bắt buộc và giới hạn truy cập đích

Ứng dụng A trong mạng doanh nghiệp gọi được API đối tác từ laptop, nhưng cùng URL từ máy chạy tác vụ lại báo `Connection timed out`. Trên laptop, người vận hành dùng `curl` và nhận HTTP 200. Trên máy chạy tác vụ, `curl` không tìm thấy đường ra Internet. Khi xem log, đội bảo mật xác nhận mạng chỉ cho phép lưu lượng HTTP/HTTPS **thông qua proxy được chỉ định**, còn kết nối trực tiếp từ subnet tác vụ bị chính sách egress chặn. Một nhóm khác thử thêm `--noproxy` và thấy lỗi nặng hơn, rồi vội kết luận proxy hỏng.

Câu hỏi cần trả lời không phải “mở port 443 chưa?”, mà là: **request xuất phát từ đâu, phải đi đường egress nào, proxy nào được bắt buộc, kiểm soát ở lớp nào, policy nào áp vào đích và bằng chứng ở từng ranh giới cho thấy điều gì?** Một mạng có thể cho phép TCP/443 tới proxy nhưng không cho phép TCP/443 trực tiếp tới API, chặn DNS ngoài resolver nội bộ, giới hạn các hostname/method/path, hoặc chỉ cho một danh tính dịch vụ truy cập danh mục đích được duyệt.

Bài thuộc chương **Firewall và chính sách** của module `NETWORK_TROUBLESHOOTING`. Theo định hướng module, chúng ta chẩn đoán từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP; dùng phép thử, packet capture và nhật ký để **khoanh vùng nguyên nhân dựa trên bằng chứng**, không sửa firewall, tắt proxy hoặc nới allowlist theo phỏng đoán.

## Mục tiêu sau bài học

Bạn sẽ có khả năng:

1. Phân biệt **egress policy** với firewall inbound, route, NAT, DNS, forward proxy, service mesh egress và kiểm soát truy cập tại đích.
2. Xây dựng sơ đồ chính xác cho request trực tiếp hoặc bắt buộc qua proxy; biết IP/port, hostname/SNI và danh tính mà mỗi policy nhìn thấy.
3. Phân loại kết quả: DNS fail, TCP timeout/refused, proxy `407`/`403`, CONNECT tunnel thành công nhưng TLS lỗi, HTTP/gRPC từ chối và timeout upstream.
4. Sử dụng những công cụ đọc-only như `curl`, `ip route get`, `ss`, `nft`/`iptables`, `tcpdump`, lệnh quan sát proxy và telemetry Kubernetes/cloud.
5. Kiểm tra chính sách theo **source identity**, subnet, namespace/workload, destination IP/FQDN, protocol/port, proxy route và thời gian.
6. Thiết kế phép thử có đối chứng khi nghi proxy bắt buộc, split DNS, HTTPS inspection, NAT egress IP, firewall state, UDP/QUIC hoặc sai quyền đích.
7. Viết biên bản với chứng cứ đủ để chủ sở hữu network/security, proxy và ứng dụng xử lý chính sách đúng phạm vi.
8. Xác minh sau sửa mà không vô hiệu hóa security control hay mở phạm vi truy cập rộng quá yêu cầu.

> **Nguyên tắc vận hành:** Các hostname `api.partner.example`, `proxy.corp.example`, `repo.corp.example` và dải địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` chỉ dùng để mô tả; không phải endpoint thực. Lệnh kết nối cần được cấp phép trên môi trường kiểm tra. Chỉ đánh giá đường direct/bypass proxy nếu người sở hữu chính sách cho phép. Không dùng VPN khác, proxy công cộng, tunneling, certificate bypass hay thay DNS nhằm vượt kiểm soát bảo mật.

---

## 1. Hiểu đúng “egress” và ranh giới quản trị

**Egress** là lưu lượng đi ra từ một hệ thống, workload, subnet, mạng hoặc vùng tin cậy tới một điểm đích. Một request HTTP có thể đi từ service nội bộ qua nhiều ranh giới:

```text
[Ứng dụng / container / máy chạy tác vụ]
             |
             | Application policy: URL, proxy mode, token, timeout
             v
[Host OS, resolver, routing, host firewall]
             |
             | Source IP, interface, namespace, DNS resolver
             v
[Subnet / Kubernetes CNI / cloud security boundary]
             |
             | NetworkPolicy, SG/NACL, egress ACL, route table
             v
[Corporate egress gateway / NAT / forward proxy]
             |
             | Source NAT, proxy authentication, CONNECT/FQDN policy
             v
[WAN / Internet / đối tác]
             |
             | Destination firewall, WAF, TLS/mTLS, HTTP authorization
             v
[API hoặc gRPC backend]
```

Không phải môi trường nào cũng có tất cả các lớp. Với một dịch vụ Kubernetes có egress gateway trong mesh, phiên TCP của ứng dụng có thể kết thúc ở sidecar; sidecar tạo phiên mới ra proxy. Với workload cloud, subnet route có thể tới NAT gateway và một firewall dịch vụ. Với laptop, trình duyệt có thể dùng PAC/WPAD, còn CLI curl dùng biến môi trường khác.

### 1.1. Egress firewall không chỉ là mở cổng 443

Một policy có thể được mô tả bởi nhiều trường:

| Chiều kiểm soát | Ví dụ | Điểm cần xác minh |
|---|---|---|
| Source IP/prefix | `10.20.4.0/24` | Source IP thực tại hook, NAT hay VPN có đổi không? |
| Source identity | User, service account, workload label | Policy là identity-based hay IP-based? |
| Destination IP/CIDR | `203.0.113.50/32` | DNS có nhiều A/AAAA, CDN thay IP không? |
| Destination hostname/FQDN | `api.partner.example` | FQDN được xác minh từ DNS, SNI hay proxy HTTP request? |
| Protocol | TCP, UDP, ICMP | TCP/443 thành công không chứng minh UDP/443 |
| Destination port | 443, 8443, 53 | Proxy TCP/8443 khác origin TCP/443 |
| Direction/state | NEW, ESTABLISHED, RELATED | Reply có được phép theo trạng thái không? |
| Time/rate | Giờ làm việc, quota/pps | Có lỗi chỉ theo giờ/tải không? |
| Action | ALLOW, DROP, REJECT, LOG, redirect-to-proxy | Counter/log ghi ở giai đoạn nào? |
| Additional inspection | SNI, URL path, HTTP method, TLS identity | Firewall L3 không tự có các trường HTTP |

**Không được giả định** một network ACL theo IP có khả năng chặn chính xác từng URL path. Kiểm soát hostname/path thường yêu cầu proxy hoặc L7 gateway hiểu giao thức; với TLS mã hóa, middlebox có những giới hạn về khả năng quan sát và chính sách.

### 1.2. Phân biệt nguyên nhân thuộc tầng nào

- **DNS:** không phân giải tên hoặc DNS trả IP khác trong VPN; có thể do resolver policy.
- **Routing:** không có đường tới proxy/origin hoặc chọn nhầm egress interface.
- **Host/network firewall:** chặn socket ra ngoài, chặn chiều về hoặc rate-limit.
- **NAT/conntrack:** sai public source, cạn state/port, hết idle mapping.
- **Forward proxy:** bắt buộc dùng, không xác thực được, CONNECT/hostname không được cấp quyền.
- **TLS/mTLS:** certificate/CA/SNI hoặc client identity không hợp lệ trên đúng phiên.
- **HTTP/gRPC:** route, token/scope, URL, HTTP status hay `grpc-status` bị từ chối.
- **Destination security:** allowlist public egress IP, WAF, API gateway policy hoặc upstream backend.

Chỉ từ câu `Connection timed out` chưa biết tầng nào gây ra. Cần quan sát **bước cuối cùng đã thành công** và điểm ranh giới kế tiếp.

## 2. Hai sơ đồ bắt buộc phân biệt: direct và proxy

### 2.1. Đường truy cập trực tiếp

```text
Client 10.20.4.18:53142
  |
  | DNS api.partner.example -> 203.0.113.50
  | TCP SYN dst=203.0.113.50:443
  v
Host firewall -> subnet ACL -> egress NAT
  |
  | SNAT 10.20.4.18:53142 -> 198.51.100.10:45001
  v
Partner firewall / API 203.0.113.50:443
  |
  | HTTPS/TLS, HTTP route/auth
  v
Response
```

Ở đây firewall trên client/subnet có thể match source private, firewall đích thấy public egress source `198.51.100.10`. Nếu ứng dụng trực tiếp dùng QUIC HTTP/3, transport có thể là **UDP/443**, không phải TCP/443.

### 2.2. Đường qua forward proxy

```text
Client 10.20.4.18
  |
  | TCP -> proxy.corp.example:8080
  | HTTP CONNECT api.partner.example:443
  v
Corporate forward proxy 10.30.0.8
  |
  | Proxy checks caller identity + requested destination
  | Proxy DNS resolves api.partner.example -> 203.0.113.50
  | Creates separate upstream TCP connection
  v
Corporate NAT / Internet
  |
  | Source public could be 198.51.100.20
  v
Partner API 203.0.113.50:443
```

**Hai phiên TCP độc lập** có thể tồn tại: client→proxy và proxy→origin. Nếu proxy HTTPS, còn một lớp TLS bảo vệ chặng client→proxy. Với CONNECT thông thường, sau khi proxy trả 200 Connection Established, client thiết lập TLS tới origin qua tunnel. Nếu proxy thực hiện TLS inspection theo chính sách, chuỗi certificate/trust và cách nhìn traffic còn khác.

**Hệ quả quan trọng:** lệnh `curl --resolve api.partner.example:443:203.0.113.50` từ client không đảm bảo **proxy** dùng IP đó, vì proxy có thể tự phân giải hostname trên chặng upstream.

### 2.3. Địa chỉ nào xuất hiện tại các chặng?

| Nơi ghi log | Source có thể thấy | Destination có thể thấy |
|---|---|---|
| Client socket | `10.20.4.18` | IP proxy nếu proxied; IP origin nếu direct |
| Host firewall client | IP private theo chặng local | Proxy hoặc origin |
| Corporate proxy access log | Source client và identity proxy auth | CONNECT authority/hostname và upstream |
| NAT/egress firewall | Source proxy hoặc client được dịch | IP thực do thiết bị/route chọn |
| Partner firewall | Public egress NAT IP | API VIP |
| Partner HTTP log | IP proxy/LB/NAT peer | Host/path/request ID |
| App log | User/service identity sau auth | Method/resource/result |

Không dùng một IP từ proxy access log để suy rằng API đích thấy đúng IP đó; có thể còn NAT, load balancer, double NAT hoặc nhiều egress pools.

## 3. Firewall DROP/REJECT khác proxy 403/407

Một triệu chứng “không truy cập được” có thể có các dấu vết rất khác nhau:

| Quan sát | Lớp ưu tiên điều tra | Bằng chứng cần tìm |
|---|---|---|
| DNS `Could not resolve host` | Resolver/split DNS/policy DNS | DNS server được dùng, answer, record và search domain |
| TCP SYN lặp lại, không SYN-ACK/RST | Route, DROP, asymmetric path, endpoint down | Capture ở source, proxy/origin, ACL/hit counters |
| TCP SYN nhận RST ngay | Listener đóng, REJECT tcp-reset hoặc middlebox | IP source RST, capture hai phía, rule log |
| TCP tới proxy mở, CONNECT trả **407** | Proxy authentication | Proxy auth realm, account/service identity, policy logs |
| CONNECT trả **403** | Proxy destination policy hoặc HTTP auth của proxy | Proxy log reason/rule/CONNECT hostname |
| CONNECT trả **200**, TLS origin thất bại | TLS to origin/inspection/SNI/CA/mTLS | Certificate chain, alert, proxy inspection mode |
| HTTP tới origin trả **403** | API/WAF/authorization/destination allowlist | Request ID, peer public IP, origin access log |
| HTTP **502/503/504** từ proxy/gateway | Upstream connect/TLS/read timeout/backend | Proxy upstream log, resolved IP, request path, timeout |
| TCP/443 khỏe, HTTP/3-only timeout | UDP/QUIC path/HTTP3 endpoint | QUIC client, UDP capture, policy UDP/443 |
| Lúc ít tải tốt, giờ cao điểm lỗi | Rate-limiting, state capacity, proxy quota | Counters drops, sessions, per-user rate, 5xx |
| Chỉ một namespace/pod lỗi | CNI/NetworkPolicy/service account/sidecar | Pod selector, policy, proxy injection và namespace |

**Proxy HTTP 403 khác HTTP 403 do API phía đích.** Cần xác định thành phần phát response: proxy trả lỗi trước CONNECT hay origin/gateway trả lỗi sau TLS; đọc `Via`/proxy error page, access logs và request ID khi có, không chỉ mã 403.

### 3.1. DROP và REJECT khác nhau

- **DROP:** gói bị loại không có phản hồi chủ động từ policy; client thường timeout/retransmit.
- **REJECT:** thiết bị phản hồi bằng ICMP error hoặc TCP reset theo cấu hình; client có thể báo refused/host prohibited.
- **LOG rồi ACCEPT/DROP:** log chỉ là ghi nhận ở điểm đó, chưa chắc phản ánh **kết quả cuối** nếu các hooks/chains khác tiếp tục xử lý.

Không suy ra một firewall chắc chắn là thủ phạm chỉ vì nó là thiết bị gần nhất. Xem **rule ID, direction, protocol, action, counters, packet** và cấu trúc policy.

### 3.2. Trạng thái cho chiều trả lời

Với stateful firewall, rule egress cho phép `NEW` có thể tự cho reply `ESTABLISHED/RELATED`, tùy triển khai. Với stateless ACL/NACL, phải hiểu **cả chiều outbound lẫn inbound**, kể cả ephemeral destination port ở gói trả lời.

Nếu SYN rời client nhưng reply SYN-ACK không về, không tự mở inbound TCP/443 cho máy client: reply về **ephemeral port của client**, không phải destination port 443. Tìm policy chiều về theo tuple thực.

## 4. Hiểu bắt buộc proxy là một chính sách kiến trúc

Khi doanh nghiệp yêu cầu mọi truy cập web phải qua proxy:

- Lưu lượng direct đến Internet có thể bị DROP ở subnet/firewall, dù cùng đích TCP/443.
- Proxy có thể kiểm tra **người dùng/danh tính service**, hostname/CONNECT port, URL category, policy, quota và audit logging.
- Proxy có thể yêu cầu authentication riêng, không liên quan bearer token của API origin.
- Proxy có thể dùng DNS riêng, public egress IP khác, route khác và trust store khác.
- Không phải ứng dụng nào cũng tự dùng system proxy; phải cấu hình từng runtime theo policy.
- Một số ứng dụng không hỗ trợ HTTP proxy cho non-HTTP/gRPC/QUIC như cách browser làm; phải kiểm tra khả năng sản phẩm.

**Direct không hoạt động trong môi trường bắt buộc proxy có thể là hành vi đúng thiết kế**, không phải lỗi cần “mở firewall”. Muốn phục hồi ứng dụng, cần đặt đúng proxy và identity, hoặc xin thay đổi policy qua quy trình.

### 4.1. Những nguồn cấu hình proxy thường gặp

| Nguồn | Ví dụ | Điểm hay bị nhầm |
|---|---|---|
| Biến môi trường của process | `https_proxy`, `HTTP_PROXY`, `NO_PROXY` | Process khác có env khác; shell test khác systemd service |
| System proxy | Windows Settings, macOS network service | Curl/runtime có thể không dùng mọi setting của browser |
| PAC/WPAD | Script chọn PROXY hoặc DIRECT theo URL | Curl thường không tự thực thi PAC như browser |
| Library config | Java JVM properties, Python requests settings, Node agent | Cần quan sát config **thực của runtime** |
| App-specific config | `proxyUrl` trong service config | Có thể override env/system proxy |
| Mesh/sidecar | Transparent interception / egress gateway | App socket có thể không nhìn thấy proxy như cấu hình truyền thống |
| Network enforcement | Egress ACL chỉ allow proxy subnet/port | Không cần app tự báo “proxy required” mới chứng minh |

### 4.2. NO_PROXY là ngoại lệ phải kiểm chứng

`NO_PROXY`/`no_proxy` chỉ định tập hostname/domain/IP mà một số client **không** gửi qua proxy. Cú pháp và hỗ trợ CIDR/wildcard/port có thể **khác giữa runtime và phiên bản**. Một chuỗi như `.corp.example` có thể match các tên theo quy tắc cụ thể của client, không có semantics thống nhất cho mọi ngôn ngữ.

Các sai lệch điển hình:

- App thêm quá rộng `NO_PROXY=*` nên bỏ qua proxy bắt buộc.
- App không đặt bypass cho một dịch vụ nội bộ chỉ reachable qua mạng private.
- Curl phiên bản này hiểu pattern CIDR, runtime khác không.
- IPv6 hoặc hostname có dấu chấm cuối làm so khớp khác.
- Service chạy không nhận env mới dù shell login đã có.

**Không thay NO_PROXY để vượt kiểm soát.** Đọc policy chính thức, kiểm tra phạm vi ngoại lệ được cấp và quan sát client thật đi qua proxy hay không.

### 4.3. Browser và curl không mặc định cùng đường

Browser có thể dùng system/PAC proxy, DoH, Alt-Svc/HTTP3 fallback và cookie/session; curl dùng các option và environment của process. Nếu browser 200 còn curl timeout, cần so **đường request** trước khi kết luận curl sai hoặc firewall chặn.

## 5. Tạo phép thử nền mà không làm yếu bảo mật

### 5.1. Ghi công cụ và URL gốc

```bash
# Xem khả năng HTTP/2, HTTP/3, TLS backend và phiên bản
curl -V

# Một phép thử GET có timeout và không bỏ TLS verification
curl -v \
  --connect-timeout 3 --max-time 12 \
  -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} version=%{http_version} total=%{time_total}\n' \
  https://api.partner.example/health
```

Trong Windows PowerShell, dùng `curl.exe` nếu `curl` là alias của lệnh khác. `-o /dev/null` chỉ bỏ body khỏi màn hình, không thay GET thành HEAD. Nếu API yêu cầu mTLS/token, phải dùng identity test được phép và tránh in secrets trong verbose log.

**Cảnh báo:** `curl -v` có thể ghi Authorization/cookie/URL nhạy cảm; không đưa output nguyên bản lên ticket/chat. Ưu tiên phần metrics khi đủ bằng chứng.

### 5.2. Xác định request đi proxy hay direct

Ở `curl -v`, tìm thông tin:

- Có dòng dùng proxy env hoặc kết nối tới `proxy.corp.example` không?
- Có request `CONNECT api.partner.example:443` không?
- Proxy trả `HTTP/1.1 200 Connection established`, `407` hay `403`?
- Sau CONNECT, TLS handshake tới origin có thành công không?
- `remote_ip` là IP của proxy hay origin?
- HTTP response cuối đến từ proxy hay API? Xem log/correlation ID.

Nếu proxy là HTTP truyền thống, HTTPS qua CONNECT thường có **hai giai đoạn**: thiết lập TCP tới proxy, CONNECT tạo tunnel, sau đó TLS với origin bên trong tunnel. **CONNECT 200 không phải HTTP 200 của API đích**.

### 5.3. Thử qua proxy được chỉ định

```bash
# HTTP forward proxy (bảo vệ kết nối origin bằng TLS sau CONNECT)
curl -v \
  --proxy http://proxy.corp.example:8080 \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health

# HTTPS proxy có TLS riêng ở chặng client -> proxy
curl -v \
  --proxy https://proxy.corp.example:8443 \
  --proxy-cacert proxy-root-ca.pem \
  --cacert origin-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

Với HTTPS proxy:

- `--proxy-cacert` cấu hình **CA để xác minh proxy HTTPS** (ở phiên bản/backend hỗ trợ).
- `--cacert` cấu hình **CA để xác minh chứng thư origin**.
- Proxy auth có thể độc lập hoàn toàn với origin auth.
- Nếu proxy có TLS inspection, certificate origin mà curl nhìn thấy có thể do proxy cấp theo policy; phải xác minh CA/điểm terminate có được tổ chức phê duyệt.

Không dùng `--proxy-insecure` hoặc `--insecure` để biến lỗi CA thành “thành công” giả.

### 5.4. Direct test chỉ là đối chứng khi được cho phép

Nếu đội network/security cho phép phép thử direct nhằm phân biệt proxy, curl có thể bypass proxy **chỉ trong test**:

```bash
# Chỉ sử dụng khi được phê duyệt; không phải giải pháp bypass policy
curl --noproxy '*' -v \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

Kết quả:

- **Proxy PASS, direct FAIL** có thể là **policy egress bắt buộc được thực thi đúng**.
- **Proxy FAIL, direct PASS** ủng hộ vấn đề ở proxy/identity/routing của proxy, **nhưng không cho phép bỏ proxy**.
- **Cả hai FAIL** chưa chứng minh cùng nguyên nhân; hai đường có thể bị chặn khác nhau.
- **Cả hai PASS** ở một máy chưa bảo đảm service account hoặc pod khác cũng PASS.

Nếu policy **cấm thử direct**, không chạy lệnh này; dùng log proxy, ACL/firewall counters và mô phỏng được đội sở hữu thực hiện.

## 6. DNS và FQDN-based egress: tên miền không phải IP tĩnh

### 6.1. DNS split horizon thay đổi IP đích

Cùng hostname có thể được phân giải thành IP khác tùy resolver, VPN, region hoặc namespace:

```text
Client inside VPN:
  api.partner.example -> 10.90.0.15 (private endpoint)

Client outside VPN:
  api.partner.example -> 203.0.113.50 (public edge)
```

Nếu một policy chỉ allow `203.0.113.50/32` trong khi service thật dùng `10.90.0.15`, request có thể bị chặn do **đích thực không khớp rule**, không phải DNS luôn sai.

Quan sát trên Linux:

```bash
# Địa chỉ mà resolver của host trả trong môi trường đang chạy
getent ahosts api.partner.example

# Nếu có systemd-resolved
resolvectl status
resolvectl query api.partner.example

# Route đến IP thực đã chọn
ip route get 203.0.113.50
```

Không mặc định `dig @8.8.8.8` là phép thử tương đương resolver nội bộ; làm vậy còn có thể vi phạm chính sách DNS doanh nghiệp. Chỉ dùng resolver được phép và ghi rõ tên nguồn.

### 6.2. Policy theo hostname có các giới hạn

Tùy sản phẩm, FQDN egress policy có thể dựa vào:

- DNS answer được proxy/firewall thấy và cache.
- CONNECT authority của HTTP proxy.
- TLS SNI hoặc metadata tương tự nếu truy cập được.
- L7 HTTP Host/URL khi proxy terminate hoặc inspect theo thiết kế.
- Danh sách IP được nhà cung cấp cập nhật.

Các phương pháp này **không tương đương**:

- CDN có nhiều IP và thời gian TTL ngắn.
- Client có thể dùng resolver riêng hoặc DNS cache khác firewall.
- SNI có thể không xuất hiện/không đọc được như dự kiến theo giao thức và cơ chế mã hóa mới; không dùng SNI như chỉ dấu danh tính luôn tuyệt đối.
- Một FQDN có thể dẫn tới nhiều vhost/path; allow hostname không nhất thiết cho mọi API method/tenant.
- DNS wildcard trong policy không giống wildcard trên HTTP path.

Muốn kết luận “FQDN policy đã allow đích”, cần xác nhận **cơ chế match cụ thể của sản phẩm, DNS answer thực, flow tuple và log rule**.

### 6.3. Đừng quên IPv6

Nếu hostname có cả A và AAAA, client có thể chọn IPv6 trước; firewall chỉ mở IPv4 dẫn đến lỗi chỉ ở một số runtime hoặc mạng. Thử có đối chứng khi được phép:

```bash
curl -4 -v --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health

curl -6 -v --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

Giữ đúng proxy/SNI/auth. Một số forward proxy có thể tự chọn IPv4/IPv6 cho origin và cờ `-4/-6` phía client không buộc họ IP của chặng proxy→origin theo cách bạn dự đoán. Ghi IP thực tại proxy/gateway.

## 7. Firewall policy theo thứ tự xử lý: chain/hook, state, chiều về

### 7.1. Linux host và gateway

Trong đường transit qua Linux, các điểm thường gặp:

```text
Ingress NIC
   |
   v
PREROUTING (có thể DNAT)
   |
   v
Routing decision
   |
   +--> INPUT: packet cho chính host
   |
   +--> FORWARD: packet đi xuyên host
          |
          v
      POSTROUTING (có thể SNAT)
          |
          v
       Egress NIC

Locally generated traffic:
process -> OUTPUT -> routing/POSTROUTING -> egress
```

Mô hình chỉ mang tính khái niệm: `nftables` có các chain với hook/priority khác nhau, còn cloud appliance, eBPF, iptables-nft, TC/XDP, offload hoặc service mesh có thể thêm điểm kiểm soát. **Không áp mô hình này cho mọi firewall sản phẩm**.

- Một `FORWARD ACCEPT` thông thường có thể nhìn thấy source private **trước SNAT**.
- Firewall đối tác bên ngoài có thể thấy public source **sau SNAT**.
- Một process chạy ngay trên gateway đi qua `OUTPUT`, không kiểm tra same FORWARD policy của client LAN.
- Với DNAT tại PREROUTING, destination trong FORWARD có thể đã chuyển sang backend private.
- Rule priority và default policy ảnh hưởng packet sau khi một rule đã log/ACCEPT.

### 7.2. Lệnh quan sát đọc-only

```bash
# Kiểm tra địa chỉ nguồn, route và policy route trên Linux
ip -br addr
ip rule show
ip route get 203.0.113.50

# Xem socket/trạng thái TCP (ảnh chụp thời điểm)
ss -tanp

# Xem nftables ruleset; nên lọc hẹp dữ liệu khi chia sẻ
sudo nft -a list ruleset

# Nếu môi trường dùng iptables / compatibility layer
sudo iptables -S
sudo iptables -t nat -S
sudo iptables -vnL OUTPUT
sudo iptables -vnL FORWARD
```

Có thể cần quyền admin; không chỉnh rule hay counter. Nếu host không dùng iptables mà dùng CNI/eBPF/cloud firewall, một bảng iptables trống **không chứng minh không có policy egress**.

### 7.3. Nhiều firewall nối tiếp có thể cho kết quả khác nhau

Ví dụ:

```text
Pod policy: ALLOW TCP to proxy:8443
Node firewall: ACCEPT
Corporate egress firewall: ALLOW source subnet to proxy:8443
Proxy: DENY CONNECT api.partner.example:443
Partner firewall: no request observed
```

Không nên đề xuất mở node firewall chỉ vì ứng dụng timeout/403. Ghi **ranh giới cuối cùng đã thấy request** và **ranh giới đầu tiên từ chối**; ở ví dụ này là proxy policy.

### 7.4. Quy tắc cho reply: stateful khác stateless

Stateful firewall/conntrack có thể liên hệ reply với flow đã cho phép; stateless ACL có thể cần rule cho chiều reply đến ephemeral port. Khi SYN rời host nhưng SYN-ACK không về, xét cả route và policy chiều ngược, NAT mapping và nguồn reply sau dịch. Một số cloud NACL stateless trong khi security group stateful; phải kiểm tra semantics thực của nền tảng chứ không suy chung.

## 8. NAT egress IP và allowlist tại đích

### 8.1. Máy nguồn private khác public source

Ví dụ direct:

```text
Client 10.20.4.18:53142
      |
      | SNAT gateway 198.51.100.10:45001
      v
Partner 203.0.113.50:443
```

Một firewall tại client có thể ALLOW source `10.20.4.18`, còn đối tác chỉ cho public `198.51.100.9` và DROP `198.51.100.10`. Hai log không mâu thuẫn.

Khi đi qua **proxy**, public source có thể là IP NAT của **proxy**, ví dụ `198.51.100.20`, khác IP NAT của client direct. Vì vậy để xin allowlist phải xác minh **đường egress thật của ứng dụng**.

### 8.2. Đọc conntrack để đối chiếu public tuple

Trên Linux NAT gateway có quyền, công cụ `conntrack` có thể ghi:

```text
tcp 6 ... ESTABLISHED
src=10.20.4.18 dst=203.0.113.50 sport=53142 dport=443
src=203.0.113.50 dst=198.51.100.10 sport=443 dport=45001
```

Tuple đầu là original direction, tuple sau là reply direction; destination trên reply tuple gợi public source/port sau SNAT. Hai tuple là **hai chiều của một entry**, không phải hai phiên TCP proxy.

```bash
# Chỉ đọc; phải giới hạn cửa sổ và phạm vi trong gateway lớn
sudo conntrack -L -p tcp \
  --orig-src 10.20.4.18 \
  --orig-dst 203.0.113.50

# Quan sát mức sử dụng bảng nếu các file hiện diện
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Không dùng `conntrack -D`/`-F` hay reset firewall state khi chỉ mới điều tra. Bảng đầy/insert_failed có thể làm lỗi kết nối mới, nhưng số count cao **một mình** chưa chứng minh root cause; phải ghép counters và packet/log theo thời gian.

### 8.3. Remote thấy IP nào?

- Direct NAT: public IP gateway egress.
- Forward proxy: IP của upstream proxy sau NAT.
- Service mesh egress gateway: egress gateway IP hoặc public NAT kế tiếp.
- Cloud NAT: IP public của NAT gateway/đường route hiện hành.
- Double NAT/CGNAT: IP public cuối cùng sau mọi lớp dịch.

Nếu remote access log chứa `X-Forwarded-For`, phân biệt header HTTP do proxy khai báo với **source IP transport**. Header không được xác minh trust chain có thể bị giả mạo.

## 9. Bộ công cụ xác định nguồn và điểm chặn

### 9.1. Linux: DNS, route, socket

```bash
# Đúng host/namespace của process gặp lỗi
ip -br address
ip rule show
ip route get 203.0.113.50
getent ahosts api.partner.example

# Socket đang kết nối tới proxy port hoặc trực tiếp origin port
ss -tanp

# Kernel log trong cửa sổ sự cố; có thể không bật firewall logging
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:20:00' --no-pager
```

`ip route get` cho source/route **địa phương**; nó không biết public IP sau gateway NAT. `ss` cho snapshot socket trên host/namespace; không chứng minh request HTTP thành công. Kernel log trống không chứng minh không có firewall DROP, vì logging có thể chưa bật/rate-limited hoặc policy ở thiết bị khác.

### 9.2. Linux: bắt gói có mục tiêu

Chỉ khi được phê duyệt, giả sử client kết nối trực tiếp origin:

```bash
# Source-side: xem TCP SYN/SYN-ACK/FIN/RST và timeout behavior
sudo tcpdump -ni enp1s0 -tttt -s 128 -c 100 \
  'host 203.0.113.50 and tcp port 443'
```

Nếu ứng dụng phải đi proxy:

```bash
# Không lọc origin IP nếu socket thực chỉ kết nối tới proxy
sudo tcpdump -ni enp1s0 -tttt -s 128 -c 100 \
  'host 10.30.0.8 and tcp port 8080'
```

Giới hạn interface, packet count, snaplen và thời gian. Khi proxy dùng TLS, capture không cho thấy CONNECT plaintext nếu đường client→proxy được mã hóa; khi đó dựa vào proxy log hoặc client library trace theo quyền. Một SYN rời client không chứng minh đến proxy; capture cần đặt **hai phía của ranh giới** khi muốn định vị chính xác.

### 9.3. Đối chiếu hai capture

| Client capture | Proxy/edge capture | Ý nghĩa ưu tiên |
|---|---|---|
| SYN đi, không phản hồi | Không có SYN tới | Route/ACL trước proxy/edge, điểm capture |
| SYN đi, proxy nhận, proxy không SYN-ACK | Proxy listener/host firewall/overload | Không suy API origin lỗi |
| TCP client↔proxy thiết lập, CONNECT 407 | Proxy log auth failed | Xác minh proxy identity |
| CONNECT 403 | Proxy log destination blocked | Chính sách hostname/port hoặc account |
| CONNECT 200, TLS alert | Proxy/edge TLS logs, server cert | CA, SNI, mTLS, inspection |
| CONNECT 200, upstream timeout | Proxy thấy SYN tới origin, không SYN-ACK | Proxy egress route/firewall/remote |
| Origin nhận và trả HTTP 403 | Application/WAF logs | Source public allowlist, token/scope |
| HTTPS/TCP tốt, QUIC không phản hồi | UDP/443 log/counter | Không suy TCP rule áp cho UDP |

Chú ý: lỗi “upstream timeout” ở proxy có thể tạo HTTP 502/503/504 tùy triển khai; nhìn riêng status không cho biết chắc ở connect hay read. Cần proxy error reason và gói trên chặng upstream.

## 10. Windows và macOS: cấu hình proxy có thể khác CLI

### 10.1. Windows PowerShell

```powershell
# DNS mà hệ thống nhìn thấy
Resolve-DnsName api.partner.example

# Route và interface (read-only)
Get-NetRoute -AddressFamily IPv4
Get-NetIPConfiguration

# Windows Defender Firewall rules có hiệu lực cần đối chiếu profile/policy
Get-NetFirewallRule -Direction Outbound |
  Select-Object DisplayName,Enabled,Action,Profile

# WinHTTP proxy khác một số system/browser proxy settings
netsh winhttp show proxy

# Proxy environment của process hiện tại
Get-ChildItem Env:*proxy*

# TCP connect test, KHÔNG chứng minh TLS/HTTP/proxy/UDP
Test-NetConnection 203.0.113.50 -Port 443 -InformationLevel Detailed
```

**Giới hạn:** `Get-NetFirewallRule` chỉ một nguồn policy; GPO, EDR, VPN, WFP callouts, third-party firewall và network ACL có thể tác động ngoài các rule hiển thị. `netsh winhttp show proxy` chỉ mô tả WinHTTP proxy context, không nhất thiết là proxy của browser hoặc curl đang chạy.

PowerShell có thể ánh xạ `curl` thành alias của `Invoke-WebRequest` ở phiên bản cũ; dùng `curl.exe` nếu muốn tùy chọn curl chính xác.

### 10.2. macOS

```bash
# Proxy settings và network service; service name thay theo máy
scutil --proxy
networksetup -getwebproxy Wi-Fi
networksetup -getsecurewebproxy Wi-Fi

# Route tới origin hoặc proxy đã xác minh
route -n get 203.0.113.50

# Socket TCP
lsof -nP -iTCP
```

PAC/autoproxy và một ứng dụng tự quản lý proxy có thể khác cấu hình của `curl`. Không dùng kết quả từ Safari/browser để chứng minh curl cũng qua cùng proxy nếu chưa xác minh.

### 10.3. Nguyên tắc so hai máy

Khi máy A thành công, máy B lỗi, đối chiếu:

- Proxy config/env/PAC, VPN state, source IP và DNS resolver.
- IPv4/IPv6 route, local firewall profile, certificate trust store.
- TLS backend (ví dụ curl OpenSSL vs Schannel), client cert selection.
- Account/service identity và proxy auth.
- Request HTTP version, redirect, URL, headers/body và thời gian.

Chỉ khi các điều kiện được giữ tương đương mới có cơ sở quy khác biệt cho mạng hoặc một policy riêng.

## 11. Kubernetes, CNI và egress policy theo workload

### 11.1. Kubernetes NetworkPolicy không phải firewall Internet toàn năng

Một Kubernetes `NetworkPolicy` chuẩn mô tả các luồng được cho phép theo pod/namespace selector, IPBlock, port và direction, **nếu CNI thực thi NetworkPolicy**. Các policy thường có tính cộng gộp: với một pod bị cô lập egress, tập kết nối được phép là hợp các rule allow áp vào nó; không có rule deny tùy ý trong API NetworkPolicy chuẩn.

Ví dụ **chỉ để đọc/hiểu**, không áp dụng:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-egress-approved
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: settlement-client
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.30.0.8/32
      ports:
        - protocol: TCP
          port: 8080
```

Ý nghĩa lý tưởng hóa: một policy chọn các pod có label tương ứng và cho outbound TCP tới `10.30.0.8:8080` (proxy). Nó **không tự** cho phép DNS tới resolver nếu DNS traffic cũng bị policy hạn chế. Độ chính xác và vị trí match (trước/sau NAT), hỗ trợ `ipBlock` với pod/service IP, hostNetwork và các extension egress gateway tùy CNI.

**Không copy ví dụ vào production.** Một policy như vậy có thể chặn DNS, telemetry và các dịch vụ cần thiết nếu không có các allow khác. Phải thiết kế theo chính sách thực và biết CNI enforcement.

### 11.2. Quan sát policy mà không sửa

```bash
# Từ kubectl context đúng và với quyền được cấp
kubectl -n payments get networkpolicy
kubectl -n payments describe networkpolicy app-egress-approved

# Ghi pod labels, node và IP đúng nguồn sự cố
kubectl -n payments get pods -o wide --show-labels
```

Lệnh đọc thông tin này có thể không cho biết policy nâng cao của CNI (ví dụ egress gateway/FQDN policy) nếu nó không thuộc NetworkPolicy chuẩn. Cần telemetry/chính sách của CNI đang dùng, nhưng trong quy trình này chỉ truy nguồn có thẩm quyền.

### 11.3. “Pod thử curl được” phải là đúng pod/namespace

- Một debug pod có service account/labels khác app có thể nhận policy khác.
- Test trên node thay pod có thể đi route và NAT khác.
- Sidecar/mesh egress có thể route traffic qua proxy trong app pod, nhưng debug container không có sidecar.
- DNS từ pod dùng ClusterDNS; host dùng resolver khác.
- Source public sau egress NAT của pod có thể khác node direct.

Kết quả test từ nguồn khác chỉ là **đối chứng**, không chứng minh policy áp lên workload thật.

### 11.4. DNS egress trong default-deny

Một sự cố thường gặp: NetworkPolicy sau triển khai default-deny egress cho pod nhưng chỉ allow TCP tới proxy, không allow DNS resolver. Ứng dụng cần resolve hostname proxy nhưng không hỏi DNS được.

Phép thử phân biệt:

1. Kiểm tra app đã biết IP proxy chưa, DNS query tới ClusterDNS có đi không.
2. Kiểm tra rules egress cho DNS **UDP/TCP 53** theo kiến trúc, hoặc resolver vận hành theo protocol khác.
3. Nếu proxy URL dùng IP đã cấu hình thì kết nối TCP tới proxy có thể vẫn chạy, nhưng đó không chứng minh DNS đã được sửa.
4. Đối chiếu DNS pod, CNI flow logs và Kubernetes policy selectors.

**Không** mở DNS outbound tới mọi resolver trên Internet theo phỏng đoán. Chỉ xin rule tới resolver được tổ chức duyệt.

## 12. Cloud firewall, security group, NACL và NAT gateway

### 12.1. Mỗi lớp có semantics khác nhau

Trong môi trường cloud, các thành phần có thể gồm:

- Workload/VM/pod firewall.
- Security group hoặc chính sách stateful gắn ENI/vNIC.
- Network ACL stateless tại subnet.
- Route table tới NAT gateway, internet gateway, private endpoint hoặc transit gateway.
- Managed firewall/egress appliance với rule IP/port/FQDN.
- NAT gateway chuyển private source thành public egress IP.
- Service-specific proxy hoặc private service access.

Không áp quy tắc “Linux FORWARD thấy source trước NAT” cho mọi cloud flow log. Provider có thể log ở ENI trước/sau NAT hoặc có cấu trúc trường riêng; phải xem tài liệu và vị trí telemetry của chính provider.

### 12.2. Private subnet không tự ra Internet chỉ vì đã mở 443

Giả sử VM không có public IP, subnet có egress rule TCP/443 nhưng route table không dẫn đến NAT gateway/egress appliance. Packet vẫn không đến API. Đây là lỗi **đường ra**, không phải lý do tăng dải port allow.

Chẩn đoán theo thứ tự: nguồn IP, route đích, SG/NACL/rules, NAT gateway presence, public source, return path, destination log. Nếu cloud NAT bị thiếu port allocation hoặc state capacity, tìm telemetry NAT/counters trong đúng thời gian thay vì kết luận từ một timeout.

### 12.3. Endpoint riêng và DNS nội bộ

Một API cloud có thể được truy cập qua private endpoint trong VPC/VNet, còn ngoài VPC dùng public endpoint. Nếu client resolve tới private IP mà route không reach, việc mở public egress 443 **không giải quyết được**. Cần đối chiếu DNS answer, endpoint association, routes và policy theo đường private.

## 13. Giới hạn truy cập đích ở nhiều lớp

### 13.1. Allowlist theo IP/CIDR

Một policy network ở proxy/firewall có thể chỉ cho TCP tới một tập IP hoặc port. Khi endpoint dùng CDN/dynamic IP, danh sách có thể đổi thường xuyên. Cần biết **địa chỉ thực client/proxy dùng ở thời điểm lỗi** và cơ chế cập nhật policy.

Không tự thêm `0.0.0.0/0` hoặc `::/0` để “cho hết lỗi”; mở rộng egress có thể tạo đường rò dữ liệu và vi phạm thiết kế kiểm soát.

### 13.2. Allowlist theo hostname/CONNECT target

Một proxy có thể chỉ chấp nhận:

```text
CONNECT api.partner.example:443
```

nhưng từ chối:

```text
CONNECT media.partner.example:8443
```

dù hai hostname có thể trỏ cùng IP. Quy tắc có thể phụ thuộc account, service identity, FQDN danh mục, port, URL category hoặc thời gian. Muốn kết luận policy từ chối, cần log **proxy rule ID, hostname/port yêu cầu, account và lý do**, không chỉ remote IP.

### 13.3. SNI và TLS inspection có giới hạn riêng

Một transparent firewall có thể đọc TLS SNI trong một số giao thức/cấu hình, nhưng HTTPS/TLS mới có cơ chế mã hóa và các tính năng như ECH có thể hạn chế khả năng quan sát tên. Khi chính sách dựa vào SNI, phải nắm **đúng khả năng sản phẩm và đường TLS**, không giả định SNI luôn hiện rõ hoặc tương đương HTTP Host.

Với TLS inspection, proxy có thể terminate/re-encrypt TLS theo chính sách được phép. Khi đó:

- Client kiểm tra certificate do proxy cấp thay mặt origin, cần trust CA đã được tổ chức chấp thuận.
- Proxy→origin là **phiên TLS riêng** với CA/SNI/config riêng.
- Một lỗi 502 do upstream TLS ở proxy không chứng minh client certificate bị sai.
- mTLS với origin có thể cần chính sách bypass/handling đặc thù được chủ hệ thống quyết định; không tự tắt mTLS hoặc inspection để thử.

### 13.4. HTTP authorization khác network egress

HTTP 401/403 của API có thể do token hết hạn, scope, user role, tenant, request path/method hoặc allowlist IP nguồn sau NAT. **Đã nhận HTTP response từ origin là bằng chứng có giao tiếp tầng trên**, không phải “TCP/443 bị chặn hoàn toàn”. Tuy vậy proxy có thể phát 403 riêng; cần xác định ai tạo response.

### 13.5. Dịch vụ gRPC

gRPC thường dùng HTTP/2 với metadata, deadlines và trailers. `curl --http2` tới root path chỉ kiểm tra HTTP/2 ingress, **không tái hiện RPC method/Protobuf**. Một call có HTTP/2 `:status 200` nhưng `grpc-status: 7` (PERMISSION_DENIED) có thể bị policy ứng dụng từ chối; status 14 (UNAVAILABLE) có thể do upstream transport. Để phân biệt egress với RPC, dùng client gRPC được cấp phép và log method/request identity.

## 14. Khi nào HTTP/3/QUIC làm kết luận sai?

HTTP/3 chạy trên QUIC/UDP, phổ biến UDP/443. Trong mạng chỉ cho TCP/443 qua proxy, browser có thể:

1. Nhận Alt-Svc/HTTPS DNS record thông báo HTTP/3.
2. Thử QUIC/UDP theo khả năng client/policy.
3. Không nhận phản hồi do UDP bị chặn hoặc server không hỗ trợ.
4. Chuyển sang HTTP/2/TCP thành công sau một độ trễ.

Một lệnh `curl --http1.1` thành công **không chứng minh** HTTP/3 đã đi qua. Với curl build có HTTP/3, có thể thử trong phạm vi được phép:

```bash
curl -V

# Chỉ có ý nghĩa khi curl có hỗ trợ HTTP/3 và đường thử được phê duyệt
curl --http3-only -v \
  --connect-timeout 4 --max-time 15 \
  https://api.partner.example/health
```

Nhưng nếu proxy bắt buộc chỉ hỗ trợ HTTP CONNECT/TCP, phép thử direct QUIC có thể bị chặn **đúng policy**. Không lách bằng tunneling hay dịch vụ relay. Cần xác định kiến trúc và chính sách hỗ trợ HTTP/3, sau đó mới thiết kế phép thử phù hợp; lỗi QUIC timeout không tự chứng minh firewall đang cấu hình sai.

## 15. Quy trình chẩn đoán mười bước

### Bước 1 — Mô tả triệu chứng có thể đo

Ví dụ: “Từ job runner ở subnet `10.20.4.0/24`, 14/20 lần gọi HTTPS tới `api.partner.example:443` timeout trong 10:05–10:15 ICT; cùng request từ laptop qua proxy công ty được 20/20 HTTP 200.”

Ghi URL, method, timeout, auth context không bí mật, protocol, source, thời điểm và số lượt.

### Bước 2 — Xác định đường egress **được thiết kế**

Hỏi owner network/security: đường **bắt buộc qua proxy**, direct, egress gateway mesh, private endpoint hay cloud NAT? Quyền source identity/subnet/namespace nào được cấp? Không lấy việc một máy direct chạy được làm bằng chứng tất cả workload được direct.

### Bước 3 — Ghi đường egress **thực tế**

Từ process gặp lỗi, quan sát proxy env/app config/sidecar, DNS answer, route, socket peer. Nếu app thực kết nối `proxy:8443`, đừng phân tích TCP SYN tới `origin:443` trên máy client như thể nó phải tồn tại.

### Bước 4 — Phân biệt DNS, connect, proxy và TLS

Dùng curl với timeout, log được che và metrics. Xác định bước cuối thành công: DNS proxy/origin, TCP tới proxy, CONNECT, TLS proxy, TLS origin, HTTP response. Không gọi chung mọi failure là “egress firewall”.

### Bước 5 — Quan sát firewall/ACL ở từng ranh giới

Xem rule ID, source/destination, port/protocol, direction, action, priority, state, counter và vị trí log. Với Kubernetes/cloud, kiểm tra chính sách của **đúng workload/subnet**.

### Bước 6 — Đối chiếu NAT/public egress IP

Nếu đích dùng allowlist, xác định public IP mà **partner thật thấy**, không suy từ IP private của client. Với proxy, có thể là public egress IP của proxy, không phải NAT pool direct.

### Bước 7 — So trường hợp khỏe và lỗi

Giữ URL/SNI/CA, method, auth, proxy, HTTP version, IP family, source network, timeout. Chỉ thay một biến: pod label, source subnet, proxy account, target FQDN, endpoint IP (ở đường cho phép), HTTP version…

### Bước 8 — Chọn giả thuyết cạnh tranh có dự đoán

H1 “proxy bắt buộc chưa được app dùng”: client SYN trực tiếp tới origin, network policy DROP; qua proxy được duyệt thì CONNECT thành công.

H2 “proxy từ chối hostname”: TCP tới proxy hoàn tất, CONNECT 403 và rule deny khớp.

H3 “partner allowlist thiếu NAT IP”: proxy upstream đến partner nhưng partner firewall DROP source public egress IP.

H4 “DNS của pod bị chặn”: không giải được proxy hostname, CNI flow log thấy DNS denied.

Chỉ tiến tới kết luận khi có bằng chứng phân biệt đúng giả thuyết.

### Bước 9 — Đề xuất sửa ở **đúng chủ sở hữu**

- App team: cấu hình proxy và credentials đúng theo standard.
- Network/security: rule egress/allowlist theo phạm vi tối thiểu.
- Proxy owner: CONNECT policy, trust, capacity, upstream DNS, authentication.
- Kubernetes/cloud: NetworkPolicy/CNI, route, egress gateway, SG/NACL/NAT.
- Partner owner: IP allowlist hoặc API/WAF policy.
- PKI/TLS owner: chain, CA, cert, mTLS/inspection configuration.

Không chỉnh đồng thời các lớp; luôn có kế hoạch rollback và đánh giá ảnh hưởng an ninh.

### Bước 10 — Xác minh đủ đường và nghiệp vụ

Sau thay đổi được duyệt:

- Đo đúng source/app/identity, đường proxy và IP remote.
- Kiểm tra DNS, TCP, CONNECT, TLS verification, HTTP status/body hoặc gRPC status.
- Ghi failure rate, latency, số lượt và khoảng tải.
- Đối chiếu counters/log ở ranh giới từng bị chặn.
- Xác minh không vô tình mở thêm những đích/port không thuộc yêu cầu.

**Đóng sự cố bằng bằng chứng ứng dụng hoạt động trong ngữ cảnh bảo mật đúng**, không phải chỉ một TCP connect thành công.

## 16. Ca thực hành A — direct bị chặn đúng policy, proxy thành công

### 16.1. Triệu chứng

Một batch job ở subnet `10.20.4.0/24` cố dùng HTTPS trực tiếp tới `203.0.113.50:443`, timeout. Chính sách yêu cầu mọi truy cập web outbound qua `proxy.corp.example:8080`.

Bằng chứng giả định:

```text
Client app (no proxy configured):
  10.20.4.18:53142 -> 203.0.113.50:443 SYN retransmits

Egress firewall:
  DROP rule ID WEB-OUT-PROXY-ONLY
  src=10.20.4.18 dst=203.0.113.50 tcp dport=443

Approved test via corporate proxy:
  TCP to proxy:8080 established
  CONNECT api.partner.example:443 -> HTTP/1.1 200 Connection established
  TLS verified for api.partner.example
  HTTP response from origin: 200
```

### 16.2. Kết luận và xử lý

Đây là trường hợp **direct bị chặn theo thiết kế**, không phải bằng chứng cần mở outbound 443 cho mọi máy. Hướng xử lý đúng là ứng dụng cấu hình proxy bắt buộc theo tiêu chuẩn, chọn đúng account/identity và xác minh thành công từ process thật.

Nếu app không hỗ trợ proxy, cần đánh giá kiến trúc hoặc yêu cầu ngoại lệ egress có phê duyệt; không tự dùng VPN/tunnel khác để vượt rule.

## 17. Ca thực hành B — CONNECT bị từ chối vì destination không trong allowlist

### 17.1. Dữ liệu

```text
Client -> proxy:8443             TLS to HTTPS proxy OK
Proxy authentication             Accepted
CONNECT api.partner.example:443  HTTP/1.1 403 Forbidden

Proxy access log:
  user=svc-report
  dst_host=api.partner.example
  dst_port=443
  rule=DEST-APPROVED-HOSTS
  decision=deny
  reason=destination_not_approved

Origin access log: no matching request
```

### 17.2. Phân tích

TCP và TLS **tới proxy** hoạt động; proxy từ chối CONNECT **trước khi lập tunnel tới origin**. Không quy cho certificate server origin hay partner firewall nếu chưa có request upstream.

Cần xem policy hostname/port, service identity, đúng virtual network và quy trình phê duyệt đích. Không sửa proxy authentication nếu auth đã pass; không thêm wildcard FQDN quá rộng để lấy 200.

## 18. Ca thực hành C — proxy 407 do service account thiếu quyền

### 18.1. Triệu chứng

Từ terminal admin, curl qua proxy chạy. Cùng URL từ systemd service báo:

```text
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
```

### 18.2. Điều tra

- Shell admin có credentials/session khác service process.
- Runtime service có thể không nhận biến proxy hoặc credential provider đúng.
- Token/Kerberos ticket/service account có thể hết hạn hoặc không được phép dùng proxy.
- WinHTTP/browser settings khác CLI settings, nếu trên Windows.
- Một số proxy hỗ trợ những cơ chế auth khác; không tự đính password vào URL.

Dùng proxy logs để xác minh account thực, realm, failure reason và thời gian. **Không cho rằng API origin từ chối token vì proxy 407**. Sau cấu hình credential đúng qua secret manager, kiểm tra lại CONNECT và HTTP request trên chính service account, không in credential.

## 19. Ca thực hành D — HTTPS proxy CA lỗi, origin CA hợp lệ

### 19.1. Quan sát

Client phải kết nối tới HTTPS proxy `proxy.corp.example:8443`, nhưng báo TLS certificate verify failed **trước CONNECT**. Nếu chạy direct từ mạng quản trị, origin TLS bình thường; điều này không giải quyết proxy trust.

### 19.2. Phép thử hợp lệ

```bash
curl -v \
  --proxy https://proxy.corp.example:8443 \
  --proxy-cacert proxy-root-ca.pem \
  --cacert origin-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

Nếu xác minh proxy certificate PASS nhưng origin certificate FAIL sau CONNECT, đó là **hai verifier khác nhau**. Đọc hostname/SAN/CA của từng TLS chặng; với TLS inspection, xem trust chain do proxy cấp có đúng policy. Không dùng bất kỳ cờ insecure nào để thay root cause.

## 20. Ca thực hành E — TCP tới proxy thành công nhưng upstream bị firewall chặn

### 20.1. Timeline

```text
10:12:00 Client TCP -> proxy established
10:12:00 CONNECT api.partner.example:443 requested
10:12:01 Proxy attempted TCP -> 203.0.113.50:443
10:12:04 Proxy reports upstream connect timeout / 504 (product dependent)

Client-side capture: only TCP to proxy
Proxy-side capture: SYN to 203.0.113.50, no SYN-ACK
Egress firewall from proxy subnet: DROP to 203.0.113.50:443
```

**Cần thận trọng:** một CONNECT proxy thông thường thường chỉ gửi `200 Connection established` khi đã thiết lập tunnel; nếu CONNECT ban đầu chưa 200 mà cuối cùng trả 504, không được mô tả là “200 rồi 504” trong cùng handshake. Ở case này, lỗi upstream connect xảy ra **trước** khi CONNECT hoàn tất; status cụ thể tùy proxy. Nếu có proxy khác gửi 200 trước khi upstream thực sự hoạt động, hành vi cần được xác minh theo sản phẩm.

### 20.2. Phân tích

Host client đã đến proxy; egress **của proxy** tới origin bị chặn. Không chỉnh firewall trên client theo source/dest của origin nếu client không tạo phiên đó. Rule cần đối chiếu phải match **source proxy subnet/NAT public IP và destination upstream**.

## 21. Ca thực hành F — partner allowlist sai public egress IP của proxy

### 21.1. Dữ liệu

Ứng dụng direct test (được phép) ra Internet bằng `198.51.100.10` và được đối tác allowlist. Production job lại đi proxy, egress public là `198.51.100.20`; đối tác ghi:

```text
src=198.51.100.20
dst=203.0.113.50:443
decision=deny
reason=source_ip_not_allowlisted
```

### 21.2. Hướng xử lý

Đối chiếu proxy upstream socket, NAT mapping và remote firewall log theo tuple/time. Nếu proxy egress IP nằm trong thiết kế, phối hợp partner security bổ sung **địa chỉ chính xác được duyệt**, không nới dải CIDR tùy ý. Không đề xuất app bỏ proxy để dùng source IP cũ.

Kết quả direct 200 không xác nhận đường production qua proxy cũng 200; đó là hai nguồn public khác nhau.

## 22. Ca thực hành G — NetworkPolicy chặn DNS tới proxy hostname

### 22.1. Triệu chứng

Pod áp chính sách egress chỉ cho TCP tới proxy IP `10.30.0.8:8080`. Ứng dụng cấu hình proxy bằng hostname `proxy.corp.example` nhưng không resolve được.

Log giả định:

```text
Application: lookup proxy.corp.example: no such host / i/o timeout
Pod DNS queries -> cluster resolver: dropped by CNI egress rule
Proxy access log: no request
```

### 22.2. Phân biệt

Không thể kết luận proxy không nhận kết nối do listener lỗi khi app chưa giải được hostname. Xác minh CNI policy **áp vào đúng pod labels**, resolver/namespace và egress cho DNS theo thiết kế (có thể UDP/TCP 53 tới ClusterDNS). Một debug pod khác không bị policy chọn có thể resolve bình thường; đó không bác bỏ lỗi app pod.

Sau khi chủ sở hữu cập nhật rule DNS tối thiểu, xác minh app **qua proxy** và HTTP request thật; không mở DNS tới Internet.

## 23. Ca thực hành H — IPv6 bị giới hạn dù IPv4 egress khỏe

### 23.1. Dữ liệu

Hostname có A và AAAA. Máy Linux ưu tiên IPv6 trên một đường, nhưng security policy chỉ allow IPv4 tới proxy/origin.

```text
A:    api.partner.example -> 203.0.113.50
AAAA: api.partner.example -> 2001:db8:50::50
curl -4: HTTPS 200
curl -6: connect timeout
```

### 23.2. Kết luận có giới hạn

Có vấn đề theo **IPv6 path hoặc endpoint**, không phải mọi truy cập tới hostname đều lỗi. Kiểm tra route IPv6, firewall `ip6/nft inet`, DNS/AAAA, proxy behavior và capture. Qua forward proxy, cờ IPv6 phía client có thể ảnh hưởng chặng tới proxy chứ không nhất thiết buộc proxy chọn IPv6 origin. Ghi flow ở đúng điểm.

Không vô hiệu hóa IPv6 toàn hệ thống chỉ vì một endpoint lỗi; cần policy và yêu cầu hoạt động song song có kiểm soát.

## 24. Ca thực hành I — HTTP 403 từ gateway ứng dụng, không phải proxy

### 24.1. Bối cảnh

Proxy auth và CONNECT thành công, TLS origin verified. Sau khi gửi GET, client nhận:

```text
HTTP/2 403 Forbidden
X-Request-ID: req-42
```

Origin gateway log ghi:

```text
request=req-42
client_public_ip=198.51.100.20
authn=success
authz=deny
reason=tenant_not_permitted
```

### 24.2. Phân tích

Network egress, proxy tunnel và TLS đã hoạt động đủ để gửi request và nhận HTTP response. Đây là **HTTP application authorization** từ chối theo tenant. Dù public IP có thể là một input của policy, log cụ thể cho thấy reason khác.

Không tiếp tục mở firewall/đổi NAT khi bằng chứng trỏ tới authz. Phối hợp owner application/identity và kiểm chứng user/service scope đúng.

## 25. Ca thực hành J — rate limiting chỉ xảy ra ở giờ cao điểm

### 25.1. Bằng chứng giả định

| Khung giờ | Request qua proxy | Success | Proxy deny/quota | Egress drops |
|---|---:|---:|---:|---:|
| 09:00–09:10 | 100 | 100 | 0 | 0 |
| 14:00–14:10 | 1.500 | 1.020 | 350 | 130 |
| 18:00–18:10 | 100 | 100 | 0 | 0 |

Các số liệu là ví dụ, không phải phép đo của hệ thống thật.

### 25.2. Phân tích

Cần xác định quota theo user, destination, connections per second, concurrent sessions, pps/bps hay CPU proxy. Lỗi giờ cao điểm có thể do proxy overload, firewall policer, NAT port/state exhaustion hoặc origin rate limit. Một dòng “timeout” không đủ phân biệt.

Thu counters theo giây, source identity, request rate, log HTTP 429/403/502 nếu có, TCP retransmission và thiết bị egress. Không tăng quota hoặc mở rate limit trước khi xem SLO, capacity và tác động tới các tenant khác.

## 26. Ca thực hành K — HTTP/3 không tương thích đường proxy bắt buộc

### 26.1. Triệu chứng

Browser thử QUIC tới origin qua UDP/443, nhưng mạng chỉ cho web egress thông qua forward proxy hỗ trợ HTTPS/TCP CONNECT. HTTP/2/TCP qua proxy hoạt động.

### 26.2. Cách điều tra đúng

- Xác minh browser có thực thử QUIC hay chỉ đang dùng HTTP/2.
- Ghi policy HTTP/3/proxy của tổ chức và loại proxy được hỗ trợ.
- Nếu được phép, dùng client HTTP/3 strict để kiểm tra đúng UDP path, nhưng không coi direct UDP fail là bug nếu policy chủ đích cấm.
- Kiểm tra mức độ ảnh hưởng fallback latency, protocol selected và các request thực.
- Nếu cần HTTP/3, đề xuất kiến trúc được chủ sở hữu security phê duyệt, không dùng relay/tunnel để vượt.

**Kết luận:** TCP/443 qua proxy thành công và UDP/443 direct bị chặn có thể hoàn toàn đúng thiết kế; câu hỏi là client/app có fallback phù hợp và policy có đáp ứng yêu cầu nghiệp vụ không.

## 27. Ma trận phép thử có đối chứng

| Giả thuyết | Dự đoán nếu đúng | Đối chứng có thể thu | Bằng chứng phản bác |
|---|---|---|---|
| Proxy bắt buộc, app không dùng | App kết nối trực tiếp origin và bị ACL DROP | Client socket/capture, firewall rule, test qua proxy đã duyệt | App thực gửi CONNECT tới proxy |
| Proxy auth sai | 407 trước tunnel, proxy account rejected | Proxy logs theo request/time | Proxy xác thực thành công rồi deny đích |
| Proxy destination policy deny | CONNECT 403, rule hostname/port khớp | Proxy rule ID, account, CONNECT authority | CONNECT 200 và origin HTTP 403 |
| Proxy upstream egress bị chặn | Client tới proxy, proxy SYN origin không được trả | Proxy-side capture, egress firewall counters | Proxy đã nhận HTTP response từ origin |
| Partner deny public IP | Remote log source public not allowlisted | NAT/proxy egress mapping và partner log | Remote đã allow source và reason HTTP tenant |
| CNI chặn DNS | Pod không resolve proxy hostname, DNS flow denied | Pod DNS result, NetworkPolicy/CNI log | DNS thành công nhưng TCP proxy bị DROP |
| IPv6 ACL thiếu | IPv4 OK, IPv6 timeout theo cùng origin | A/AAAA, route, capture và IPv6 firewall | Cả IPv4/IPv6 transport OK, HTTP auth khác |
| TLS trust ở HTTPS proxy sai | Fail TLS trước CONNECT | Proxy cert/CA, TLS verbose | CONNECT đã xong, lỗi thuộc origin TLS |
| NAT/conntrack pressure | Lỗi flow mới tương quan insert_fail/drops | State count/counters và packet | State tạo bình thường, proxy từ chối policy |
| HTTP authorization deny | TLS/HTTP tới origin OK, 403 có request ID | Authz logs, policy scope/tenant | Không có HTTP request tới origin |
| Proxy capacity limit | Lỗi tăng theo concurrency/quota | Per-account stats, latency/queue và quota log | Không có quota hit, firewall drop ở chặng khác |

**Lưu ý:** một phép thử có thể bác bỏ một giả thuyết nhưng chưa xác nhận giả thuyết khác. Khi đang thay nhiều biến, lập bảng từng lượt trước khi tổng hợp.

## 28. Các ngộ nhận cần tránh

| Ngộ nhận | Vì sao nguy hiểm hoặc sai | Cách làm đúng |
|---|---|---|
| “TCP/443 mở nên Internet HTTPS phải hoạt động” | Proxy/TLS/HTTP policy còn nhiều lớp | Test URL đúng, CONNECT/TLS/HTTP và logs |
| “Direct bị block là firewall cấu hình sai” | Mạng có thể yêu cầu proxy bắt buộc | Xác minh kiến trúc egress được duyệt |
| “Proxy trả 407 là API origin thiếu quyền” | 407 là proxy authentication | Kiểm tra identity tới proxy |
| “CONNECT 200 nghĩa API trả 200” | CONNECT chỉ thiết lập tunnel | Xem TLS origin và HTTP response tiếp theo |
| “HTTP 403 luôn do firewall network” | Có thể proxy hoặc API/WAF/authz | Xác định nơi phát status, request ID |
| “remote_ip trong curl luôn là API IP” | Qua proxy remote socket là proxy | Xem CONNECT/proxy upstream logs |
| “--resolve tại client buộc proxy chọn IP origin” | Proxy tự resolve hostname | Đối chiếu proxy DNS/edge |
| “Bỏ proxy để thành công là giải pháp” | Có thể vi phạm chính sách egress | Sửa config proxy/policy qua owner |
| “-k giúp chứng minh TLS khỏe” | Vô hiệu hóa certificate verification | Dùng CA/hostname đúng |
| “Allow IP origin là đủ cho CDN” | IP thay đổi, A/AAAA nhiều địa chỉ | Hiểu FQDN policy/cơ chế DNS và nhà cung cấp |
| “NO_PROXY giống nhau ở mọi runtime” | Pattern semantics khác nhau | Kiểm tra behavior runtime thật |
| “iptables trống nghĩa không có egress block” | CNI/cloud/eBPF/EDR/mesh có thể enforce | Liệt kê đúng mọi ranh giới |
| “NetworkPolicy trong Kubernetes chặn Internet của mọi pod” | Selector, CNI, hostNetwork và namespace quan trọng | Kiểm tra chính pod bị chọn và flow logs |
| “HTTP2 hoạt động nên QUIC được” | QUIC UDP khác TCP | Strict HTTP3 test có phê duyệt |
| “Firewall ACCEPT đã chứng minh origin nhận gói” | Còn route/NAT/chặng khác/return path | Capture hai phía và remote logs |
| “Một request 200 nghĩa đã sửa xong” | Có thể sai identity/edge hoặc lỗi gián đoạn | Nhiều lượt đúng nguồn, request và SLO |

## 29. Mẫu biên bản chẩn đoán egress/proxy

```text
Incident: outbound HTTPS fails from batch runner
Window: 2026-12-08T10:05:00+07:00 to 10:15:00+07:00
Source: batch-runner-07, private IP 10.20.4.18
Namespace/subnet: apps-prod / 10.20.4.0/24
Target: https://api.partner.example/health
Resolved target IP: 203.0.113.50
Protocol: HTTPS / HTTP/2 over TCP
Approved egress design:
    HTTP forward proxy proxy.corp.example:8080 is mandatory
Application config:
    no proxy configured at initial test
Observed client socket:
    SYN 10.20.4.18:53142 -> 203.0.113.50:443
Corporate egress firewall:
    DROP rule WEB-OUT-PROXY-ONLY for direct TCP/443
Approved proxy test:
    TCP to proxy:8080 established
    CONNECT api.partner.example:443 -> 200 Connection established
    TLS origin certificate verified
    HTTP response status: 200, request-id: req-901
Hypothesis supported:
    App attempts a direct path that policy intentionally blocks
Not yet established:
    Whether all service instances have same proxy configuration
Corrective owner:
    Application/configuration owner with network security review
Validation:
    Deploy approved proxy configuration; test from real service account
    Check direct-deny rule unchanged, proxy CONNECT/TLS/HTTP success,
    multiple requests, latency and failure rate
Sensitive handling:
    No proxy password, bearer token, session cookie or TLS key in report
```

Đây là dữ liệu **giả định**. Trong biên bản thật, ghi rõ phiên bản công cụ, source interface/namespace, route, rule ID/counter, timezone và độ lệch đồng hồ, IP sau NAT, điểm tạo 403/407, TLS verifier và request ID. Không sao chép raw proxy logs nếu chứa thông tin truy cập người dùng hoặc secret; chỉ chia sẻ phần cần thiết cho owner.

## 30. Bài tập áp dụng và đáp án

### Bài 1 — Direct timeout, proxy HTTPS 200

App phát SYN trực tiếp tới origin và bị firewall rule `PROXY-ONLY` DROP; qua proxy được duyệt CONNECT và TLS/HTTP đều PASS.

**Đáp án:** Direct bị chặn đúng policy; ứng dụng cần đi qua proxy bắt buộc. Không mở inbound/outbound Internet tùy tiện.

### Bài 2 — 407 khác 401 thế nào?

Proxy trả `407 Proxy Authentication Required` trước CONNECT; origin không thấy request.

**Đáp án:** Identity/credential của proxy thiếu hoặc không hợp lệ; HTTP 401 từ API origin là lớp khác. Xem proxy auth logs và account thực.

### Bài 3 — CONNECT 200 có nghĩa API đã trả 200?

**Đáp án:** Không. CONNECT 200 thường báo tunnel được thiết lập; sau đó còn TLS tới origin và HTTP request/response. Đọc từng giai đoạn.

### Bài 4 — Chỉ thấy TCP SYN đến proxy

Máy client bắt được TCP tới proxy:8080, không có SYN tới origin:443.

**Đáp án:** Bình thường khi dùng forward proxy: proxy tạo upstream connection. Điều tra chặng proxy→origin tại proxy, không đòi client phải SYN trực tiếp tới origin.

### Bài 5 — Direct test từ laptop được, pod production lỗi

**Đáp án:** Laptop và pod có source IP, namespace, DNS, CNI, NAT và proxy khác. Đo đúng pod/identity và đường egress thiết kế, không suy “mạng ổn cho tất cả”.

### Bài 6 — Proxy trả 403 cho CONNECT

Log proxy có `destination_not_approved` với đúng hostname/port và account.

**Đáp án:** Policy truy cập đích của proxy từ chối. Cần owner cấp quyền theo quy trình hoặc chỉnh request về hostname được phê duyệt; không nới wildcard rộng.

### Bài 7 — Origin HTTP 403 sau CONNECT/TLS

Gateway API trả request ID và log `tenant_not_permitted`.

**Đáp án:** TLS và đường proxy đã hoạt động; đây là tầng HTTP authz. Không thay firewall rule do 403.

### Bài 8 — --proxy-cacert dùng cho CA nào?

**Đáp án:** Dùng xác minh chứng thư **HTTPS proxy** (khi TLS backend hỗ trợ); `--cacert` xác minh origin. Hai hướng phải kiểm tra riêng.

### Bài 9 — Không phân giải được hostname proxy

CNI default-deny chỉ cho TCP tới proxy IP, không cho DNS tới ClusterDNS.

**Đáp án:** Xem NetworkPolicy/CNI egress DNS và resolver đúng pod; xin quyền DNS tới resolver được duyệt, không mở public DNS theo phỏng đoán.

### Bài 10 — A record tốt, AAAA bị chặn

Client IPv4 thành công, IPv6 timeout.

**Đáp án:** Khoanh IPv6 route/policy/endpoint, không kết luận toàn bộ HTTPS lỗi. Với proxy, xác minh IPv6 áp ở chặng nào.

### Bài 11 — Partner deny IP không có trong allowlist

Direct public IP là `198.51.100.10`, proxy egress public IP là `198.51.100.20`. Partner chỉ cho IP direct.

**Đáp án:** Production đi proxy nên partner thấy IP proxy egress. Cần xác minh mapping và phối hợp owner allowlist/egress; không bypass proxy để dùng IP cũ.

### Bài 12 — Firewall local ACCEPT nhưng timeout

**Đáp án:** ACCEPT tại một hook chưa chứng minh packet qua egress route/NAT/proxy/remote ACL và có reply. Bắt packet hai phía ranh giới và đọc counters/log.

### Bài 13 — TCP 443 được nhưng HTTP/3 lỗi

**Đáp án:** HTTP/3 thường dùng UDP/443, policy và client/proxy support khác TCP. Nếu được phép kiểm thử h3, dùng client hỗ trợ và capture UDP; không dùng TCP connect để chốt.

### Bài 14 — Nên thêm 0.0.0.0/0 vào egress allowlist khi lỗi?

**Đáp án:** Không. Mở toàn bộ đích tăng nguy cơ bảo mật và làm mất giá trị chẩn đoán. Xác định source, destination, protocol/port, policy owner và rule nhỏ nhất.

### Bài 15 — Chỉ nhìn IP remote trong curl đủ để xin allowlist?

**Đáp án:** Không nếu request qua proxy, load balancer hoặc NAT nhiều lớp. Cần public IP mà partner thực thấy và mapping đúng phiên; `remote_ip` từ curl có thể là proxy.

### Bài 16 — Một proxy auth success nhưng vẫn CONNECT 403

**Đáp án:** Authentication (ai được dùng proxy) đã PASS; destination authorization (được CONNECT host/port nào) vẫn có thể deny. Đọc log reason/rule thay vì đổi mật khẩu.

### Bài 17 — Một policy NetworkPolicy có egress đến proxy IP nhưng workload vẫn lỗi

**Đáp án:** Kiểm tra đúng pod selector, CNI enforcement, DNS cần thiết, proxy port/protocol, egress gateway, source pod và policy bổ sung. Allow IP proxy không chứng minh resolver/identity/upstream OK.

### Bài 18 — TCP to proxy được nhưng proxy upstream 504

**Đáp án:** Có thể proxy timeout khi connect/read upstream; cần log reason và capture/route từ proxy tới origin. 504 không tự định vị là firewall hay backend.

### Bài 19 — Browser được, curl lỗi

**Đáp án:** So PAC/system proxy, NO_PROXY, DNS/DoH, TLS trust, HTTP version và session auth. Browser và curl không bảo đảm dùng cùng đường.

### Bài 20 — Rate-limit theo giờ

Proxy log quota hits tăng đúng giờ tải cao; remote origin khỏe từ đường đối chứng.

**Đáp án:** Proxy quota/capacity là giả thuyết mạnh; đo concurrency/request rate, per-account policy, log và SLO trước khi đề xuất điều chỉnh. Không tắt toàn bộ quota.

## 31. Checklist trước khi báo cáo kết luận

- [ ] Ghi rõ **source process/pod/subnet**, source IP, namespace, identity và thời gian.
- [ ] Xác nhận egress **bắt buộc qua proxy** hay direct là thiết kế được phê duyệt.
- [ ] Ghi URL, hostname, DNS A/AAAA, route, đích socket thực, TCP/UDP port và HTTP version.
- [ ] So proxy env/app config/system/PAC/NO_PROXY của **runtime thật**, không chỉ shell admin.
- [ ] Đã phân biệt client→proxy và proxy→origin là hai kết nối nếu dùng forward proxy.
- [ ] Đọc đúng ý nghĩa proxy `407`, CONNECT `403`, CONNECT `200` và origin HTTP status.
- [ ] Phân biệt CA proxy, CA origin, TLS inspection, mTLS và HTTP authorization.
- [ ] Biết chính sách egress match source/identity/destination/protocol tại **ranh giới nào**.
- [ ] Xem route, firewall hook/priority, state, counters và **chiều trả lời**; không kết luận từ một ACCEPT.
- [ ] Với cloud/Kubernetes, kiểm tra đúng subnet, SG/NACL, CNI, NetworkPolicy và egress gateway.
- [ ] Khi nghi FQDN allowlist, đã xét DNS cache/split DNS/CDN, IPv4/IPv6 và cơ chế proxy SNI/CONNECT thực.
- [ ] Khi đối tác dùng allowlist, đã xác minh **public egress IP thực sau NAT/proxy**.
- [ ] Có packet capture hoặc log tại hai phía ranh giới nghi chặn; ghi timezone/tuple/request ID.
- [ ] Với HTTP/3, phân biệt UDP/QUIC với TCP/HTTPS và proxy support.
- [ ] Các phép thử direct/bypass chỉ thực hiện nếu có phê duyệt; không dùng `-k` hay mở allowlist rộng.
- [ ] Kết luận tách **đã quan sát**, **giả thuyết**, **chưa chứng minh**, **owner** và phép xác minh.
- [ ] Sau sửa có duyệt, xác minh đúng identity, proxy, TLS, HTTP/gRPC, SLO và không mở dư quyền.

**Kết luận:** Chính sách egress không chỉ là rule “cho TCP/443”. Nó có thể quyết định **ai được ra mạng, phải qua proxy nào, CONNECT tới hostname/port nào, nguồn public IP nào được đích chấp nhận và TLS/HTTP có tiếp tục được phép không**. Một request direct thất bại trong mạng proxy-only có thể đúng thiết kế, trong khi request qua proxy thất bại cần điều tra authentication, destination policy, upstream firewall, CA hoặc authorization ở origin. Muốn khoanh vùng chính xác, hãy giữ nguyên nguồn và ngữ cảnh bảo mật, đối chiếu tuple/route/DNS/proxy/CNI/cloud, đọc log đúng ranh giới và thử các giả thuyết có đối chứng. Đó là cách xử lý lỗi truy cập đích an toàn, dựa trên bằng chứng, thay vì nới firewall hay bypass proxy theo phỏng đoán.
