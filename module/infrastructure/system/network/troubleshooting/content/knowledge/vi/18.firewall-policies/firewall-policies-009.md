# Kiểm chứng một thay đổi chính sách có phạm vi thay vì vô hiệu hóa toàn bộ lớp bảo vệ

Một dịch vụ không kết nối được tới backend qua TCP/8443. Kỹ sư nhìn thấy timeout và đề nghị “tắt firewall vài phút để xem có hết lỗi không”. Nếu vô hiệu hóa toàn bộ firewall, lưu lượng có thể hoạt động trở lại, nhưng kết quả đó **không chỉ ra rule nào, chiều nào, security zone nào hay cơ chế NAT/connection tracking nào gây lỗi**; đồng thời ta đã loại bỏ hàng loạt ranh giới bảo vệ cho những kết nối không liên quan. Một thay đổi rộng như vậy còn làm sai lệch điều kiện thử, che tác động của cơ chế khác và tạo nguy cơ truy cập trái phép.

Cách đúng là đặt giả thuyết **có thể kiểm chứng**, thu bằng chứng từ cùng đường đi và đường về, giới hạn thay đổi theo **nguồn, đích, giao thức, cổng, chiều, danh tính và thời gian**, thử trên một nhóm lưu lượng đại diện, kèm **negative control** để chứng minh traffic không được phép vẫn bị chặn. Chỉ khi có số liệu trước/sau, log quyết định của thiết bị và kết quả ứng dụng, ta mới có căn cứ kết luận policy là nguyên nhân hoặc loại trừ giả thuyết đó.

Bài thuộc chương **Firewall và chính sách** của mô-đun **NETWORK_TROUBLESHOOTING**. Phương pháp xuyên suốt là xác định triệu chứng và phạm vi ảnh hưởng, rồi đối chiếu DNS, IP/routing, TCP/UDP, TLS và HTTP/gRPC; dùng công cụ đo, packet capture và log để khoanh vùng thay vì thay đổi cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **tắt toàn bộ firewall**, mở `any/any` hoặc cho phép `0.0.0.0/0` không phải phép thử tối thiểu an toàn.
2. Biến một lỗi kết nối thành giả thuyết có thể kiểm chứng với **5-tuple**, đường đi/đường về, policy zone và security identity cụ thể.
3. Phân biệt network ACL/stateless filter, stateful firewall/conntrack, host firewall, cloud security group, NAT, proxy và WAF.
4. Xác định đúng **chính sách nào áp trên chặng nào** và các quy tắc ưu tiên, shadowing, explicit/implicit deny, logging/counters.
5. Thu số liệu baseline bằng `ip route`, `ss`, `tcpdump`, `nft`, `iptables`, PowerShell, firewall flow logs và ứng dụng log mà không làm thay đổi cấu hình.
6. Thiết kế **một thay đổi hẹp, có owner, giới hạn thời gian, canary, tiêu chí thành công/thất bại và rollback**.
7. Chứng minh hiệu quả bằng **positive test** đúng luồng và **negative tests** xác nhận traffic ngoài phạm vi vẫn bị chặn.
8. Đánh giá tác động với IPv4/IPv6, DNS nhiều IP, NAT/SNAT/DNAT, kết nối đã tồn tại, cloud policy propagation và TLS/HTTP/gRPC.
9. Viết biên bản trước/sau có bằng chứng, kết luận đúng mức chắc chắn và kế hoạch hoàn tác an toàn.

Các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là địa chỉ dành cho tài liệu. Các địa chỉ private bên dưới chỉ dùng để minh họa một lab; không phải cấu hình có thể tự áp lên hệ thống thật. Chỉ thử trên môi trường được cho phép và theo quy trình thay đổi của tổ chức.

## 2. Vì sao vô hiệu hóa cả lớp bảo vệ là một phép thử kém?

Giả sử chỉ một client ở subnet `10.40.16.0/28` cần gọi backend `10.60.20.25:8443/TCP`. Các “thử nghiệm” quá rộng như tắt firewall toàn host, tắt security group hoặc tạo allow mọi nguồn tới mọi đích có ba vấn đề:

- **Rủi ro bảo mật:** mở cả dịch vụ quản trị, east-west traffic, đường ra Internet hoặc các dải nguồn không liên quan; mất nguyên tắc quyền tối thiểu.
- **Giá trị chẩn đoán thấp:** hàng trăm rules/inspection stages bị thay đồng thời. Nếu lỗi hết, vẫn không biết rule cụ thể, sai hướng, NAT mapping hay một module inspection nào đã chặn.
- **Khó rollback và khó so sánh:** connection tracking, cache, route, TLS session reuse, health state và traffic load có thể thay đổi trong lúc hệ thống mở rộng quyền; sau khi bật lại firewall, sự cố có thể không tái hiện theo điều kiện cũ.

**Nguyên tắc:** Chỉ thay phần nhỏ nhất cần kiểm chứng, trong cửa sổ được duyệt, có bằng chứng rule hit và hành vi traffic tương ứng. Nếu không thể làm thay đổi an toàn, dùng logs/counters/packet capture hoặc thiết lập môi trường lab, **không thay bằng phép thử mở toàn bộ**.

### 2.1. Ba câu hỏi tách biệt

| Câu hỏi | Ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| **Đường mạng có hoạt động?** | Client có gửi SYN đến IP đích không? | Route, capture ở hai điểm, TCP handshake. |
| **Chính sách có cho phép luồng cụ thể?** | Firewall có deny source/port/zone này không? | Policy match, rule ID, log action, hit counters. |
| **Ứng dụng có hoạt động sau khi được cho phép?** | TLS, HTTP, gRPC có đáp ứng đúng không? | SNI/ALPN, certificate, HTTP status, gRPC trailers và app logs. |

Allow đúng luồng chỉ giúp packet đi qua bộ lọc; không đảm bảo có listener, backend route đúng hoặc chứng chỉ TLS hợp lệ.

## 3. Mô hình đường đi: một kết nối đi qua nhiều lớp

~~~mermaid
flowchart LR
    C["Client / Pod"] --> H["Host firewall / egress policy"]
    H --> N["NAT / router / network firewall"]
    N --> L["LB / WAF / reverse proxy"]
    L --> B["Backend ingress firewall"]
    B --> A["Application TCP/TLS/HTTP"]
    A --> D["DB / downstream"]
~~~

Sơ đồ chỉ minh họa. Trong môi trường thực có thể có cloud security groups, subnet ACL, Kubernetes NetworkPolicy, service mesh authorization, firewall hypervisor, edge firewall và WAF. **Không phải mọi lớp đều có mặt hoặc hoạt động theo thứ tự giống sơ đồ.**

Một packet có thể bị chặn ở:

- **Egress của client/container:** host firewall, network policy hoặc egress gateway.
- **Network firewall giữa hai zone:** chặn source/dest/port/identity, kiểm tra stateful/NAT.
- **Ingress của backend:** security group, OS firewall hoặc endpoint policy.
- **L7 gateway/WAF:** TLS handshake, HTTP method/path/headers, API token, bot/rate rules.
- **Ứng dụng:** listener chưa mở, mTLS sai, auth 403, route không tồn tại hoặc dependency timeout.

Đừng quy mọi `timeout` cho firewall: một SYN-ACK không trở về, SYN backlog đầy, địa chỉ DNS lỗi, service không listen, packet loss hoặc NAT mapping sai cũng có thể tạo hiện tượng tương tự.

### 3.1. Lưu lượng đi và lưu lượng về

~~~text
Client 10.40.16.4:53142                    Backend 10.60.20.25:8443
          | SYN -----------------------------------> |
          | <-------------------------------- SYN-ACK |
          | ACK -----------------------------------> |
          | TLS ClientHello -----------------------> |
          | <--------------------- TLS ServerHello... |
          | HTTPS request -------------------------> |
          | <------------------------- HTTP response |
~~~

Đường tới server và đường về **có thể khác hop/zone**; stateful firewall phải nhìn thấy trạng thái phù hợp, hoặc tuyến bất đối xứng có thể khiến packet bị coi là `INVALID`/out-of-state. Khi capture hai điểm, so timestamp, 5-tuple và các địa chỉ đã NAT, không mặc định “thấy SYN phía client” nghĩa backend đã nhận SYN.

### 3.2. 5-tuple và metadata chính sách

TCP flow thường được nhận diện theo:

~~~text
(src IP, src port, dst IP, dst port, transport protocol)
(10.40.16.4, 53142, 10.60.20.25, 8443, TCP)
~~~

Chính sách có thể cần thêm **chiều ingress/egress, interface/zone, user/workload identity, tags, VPC/VNet, IPv4/IPv6, thời gian và connection state**. Port nguồn `53142` thường được OS cấp tự động; trong firewall **stateful**, không nên mở toàn bộ inbound ephemeral ports chỉ để cho gói phản hồi của outbound TCP.

### 3.3. NAT làm 5-tuple khác nhau ở các điểm đo

Ví dụ một gateway thực hiện SNAT:

~~~text
Trước SNAT:
10.40.16.4:53142 -> 10.60.20.25:8443

Sau SNAT:
10.50.0.8:41005 -> 10.60.20.25:8443
~~~

Rule ở trước và sau gateway có thể thấy **source IP/source port khác nhau**. DNAT ở load balancer hoặc firewall làm thay destination tương tự. Một số thiết bị đánh giá rule trước NAT, một số sau NAT hoặc có nhiều hook; không đoán theo tên trường. Cần xác định **policy match stage theo tài liệu sản phẩm và logs thực**.

## 4. Phân biệt các lớp chính sách để không sửa sai chỗ

| Lớp | Đặc trưng | Ví dụ lỗi | Bằng chứng mạnh |
| --- | --- | --- | --- |
| Host firewall Linux/Windows | Rule trên máy/namespace, thường thấy ingress/egress | Chặn TCP/8443 trên backend | Counters, rule match, host packet capture/log |
| Subnet network ACL | Có thể **stateless**, áp lên subnet ingress và egress | Chặn gói trả về đến cổng tạm của client | ACL hit/log và capture ở cả hai hướng |
| Stateful network firewall | Theo dõi connections/flows, policy zones, conntrack | SYN không match allow, asymmetry gây invalid state | Session table, deny reason, rule ID, cả hai hướng |
| Cloud security group | Thường stateful, gắn ENI/instance/service theo provider | Egress client hoặc ingress backend không có allow | Resource attachment, flow logs, matched policy/telemetry |
| Kubernetes NetworkPolicy | Cấp pod/namespace, implement bởi CNI; mặc định phụ thuộc isolate/allow policies | Pod egress tới service bị chặn | Policy selector, endpoint labels, CNI flow verdict |
| Service mesh/sidecar | Identity, mTLS, L7 authorization/routing | Proxy deny dù TCP tới pod | Sidecar access logs, response flags, identity |
| WAF/API gateway | HTTP path/method/headers/body, rate/bot rules | Chỉ một API trả 403/429 | Request ID, WAF rule ID, action, HTTP details |
| Proxy/LB | Chọn backend, TLS termination, upstream pool | 502/504 do backend connect/timeout | Selected upstream, connect error, retries |

Một hệ có thể có nhiều lớp cùng lúc. Nếu WAF chặn HTTP POST với 403, mở TCP/443 trên OS firewall không thay policy WAF. Ngược lại, một TCP SYN bị drop trước TLS sẽ không có HTTP request cho WAF xử lý. Chọn đúng lớp bằng **thời điểm thất bại đầu tiên**.

### 4.1. Stateful và stateless: rule cho chiều về

Stateful filter ghi nhớ connection đã được cho phép theo trạng thái; response packet phù hợp có thể được cho qua mà không cần rule inbound trên toàn bộ ephemeral range. Stateless ACL có thể yêu cầu quy tắc riêng cho chiều phản hồi, được giới hạn theo source/destination/port phù hợp với architecture.

**Không sao chép mù quáng:** Tập port/chiều của một cloud ACL stateless không tương đương security group stateful. UDP không có TCP handshake nhưng nhiều firewall dùng timeout/state pseudo-connection; các ICMP error cần thiết cho Path MTU Discovery cũng có thể bị chặn và tạo lỗi khó thấy.

### 4.2. Default deny, thứ tự và shadowed rules

Một thiết bị có thể dùng `first match wins` theo thứ tự, hoặc kết hợp chain priorities, tags và policy engines khác. Rule mới chèn sau một deny rộng có thể **không bao giờ được đánh giá**; một allow rộng đặt trước deny cụ thể có thể làm deny bị shadow.

Ví dụ:

~~~text
Rule 10: DENY  src=10.40.0.0/16 dst=10.60.20.25 tcp/8443
Rule 20: ALLOW src=10.40.16.0/28 dst=10.60.20.25 tcp/8443
Default: DENY
~~~

Nếu firewall xử lý theo thứ tự và dừng ở match đầu, rule 20 **không có tác dụng** vì rule 10 đã match. Ở sản phẩm khác, thứ tự/precedence có thể khác. Phải dùng rule trace/decision logs hoặc cơ chế policy simulation của nền tảng trước khi suy một rule “đã tạo” là “được áp”.

### 4.3. Từ policy đến dataplane có độ trễ

Cloud rules, distributed firewall, CNI policies và LB config có thể mất thời gian propagate. API trả “update thành công” chưa chắc tất cả dataplane instances đã áp rule. Ghi thời điểm commit, revision/config hash, điểm triển khai, trạng thái apply và lúc traffic test để tránh sai lệch before/after.

## 5. Thu thập thông tin trước khi động vào rule

### 5.1. Xác định triệu chứng và phạm vi

Hỏi:

1. Client nào bị lỗi? Một host, pod, tenant, VPC, zone, subnet hay toàn bộ?
2. Hostname, IP đích và cổng nào? DNS A/AAAA có nhiều giá trị hoặc thay đổi theo TTL không?
3. Lỗi xảy ra **liên tục, gián đoạn, dưới tải**, sau deploy hay sau thay policy?
4. Kết nối fail ở DNS, TCP SYN, TLS handshake, HTTP/gRPC hay backend dependency?
5. Luồng đã hoạt động trước đây chưa? Nếu có, rule/policy revision nào thay gần thời điểm?
6. Lỗi chỉ trên IPv6 hay IPv4, một VPN/ISP, một AZ hoặc một source identity?
7. Có NAT, proxy, service mesh, WAF hoặc client-side proxy không?
8. Có đủ thẩm quyền để quan sát và thực hiện một change hẹp? Ai là owner của rule?

Một phép thử đơn lẻ `curl` từ laptop không đại diện traffic từ pod trong cluster vì IP nguồn, routing, proxy, mTLS, security identity và DNS có thể hoàn toàn khác.

### 5.2. Mẫu mô tả flow cần kiểm chứng

~~~text
SERVICE: inventory-api, production
REQUEST: GET /health (read-only, có quyền)
SOURCE: workload inventory-worker trong subnet 10.40.16.0/28
SOURCE_IDENTITY: service-account/SG/tag đúng thực tế nếu áp dụng
DESTINATION: inventory-backend, 10.60.20.25:8443
TRANSPORT: TCP, TLS với SNI inventory.example.com
DIRECTION: client egress -> backend ingress; response phải được phép theo state
EXPECTED: TCP + TLS + HTTP 200 và body/schema hợp lệ
ACTUAL: TCP SYN timeout trên 30% attempts
POLICY CANDIDATE: fw-app-prod rule-group revision r17
WINDOW: UTC 09:00–09:15
EVIDENCE: request IDs, 5-tuples, firewall deny log, packet captures
~~~

Đây là **thông tin giả định**. Khi một FQDN có nhiều IP, một rule IP đơn lẻ chỉ phù hợp nếu điểm đích đã được xác định và quản lý đúng vòng đời. Tránh dùng hostname làm nguồn sự thật duy nhất cho IP khi firewall không hỗ trợ FQDN objects ổn định.

### 5.3. Baseline cần đo

| Trước thay đổi | Ghi lại |
| --- | --- |
| Flow/control | Source và destination thực, 5-tuple, NAT mapping, zone/interface, IPv4/IPv6 |
| Rule/policy | Rule ID, action, priority, hit counter, revision, owner, expiry |
| Network | SYN/SYN-ACK, retransmission, RST, ICMP errors, route hai chiều |
| TLS/HTTP | TCP success, TLS verify/SNI/ALPN, HTTP status và latency |
| Firewall verdict | ALLOW/DENY/DROP/REJECT, reason, policy engine, state table |
| Tải | Connect/s, failure rate, request/s, p95/p99 và health của backend |
| Negative controls | Những nguồn/cổng ngoài phạm vi hiện bị chặn |
| Timeline | Đồng hồ UTC đồng bộ, thời điểm lấy mẫu, version/deploy |

Không chụp riêng **tổng số deny packets** của toàn firewall rồi kết luận rule gây lỗi; cần filter theo source/destination, cổng, policy/zone và thời gian. Counter tích lũy phải đo **delta** trong các cửa sổ tương đương.

## 6. Công cụ Linux đọc trạng thái mà không đổi chính sách

### 6.1. Kiểm tra DNS, route và listener

~~~bash
date -u +%FT%TZ

# Nếu dig có sẵn; ghi resolver và TTL từ kết quả thật.
dig inventory.example.com A
dig inventory.example.com AAAA

# Từ đúng network namespace của nguồn khi có quyền.
ip -4 route get 10.60.20.25
ip -6 route get 2001:db8::25

# Kiểm tra TCP listener ở backend được phép.
ss -lntp
ss -tan state syn-sent
ss -tan state established
~~~

`ip route get` của shell quản trị không nhất thiết đại diện route của pod/container hay host đang có sự cố. `ss` cho biết trạng thái socket tại thời điểm quan sát; nếu chưa có TCP SYN, lỗi có thể ở ứng dụng trước khi gọi connect hoặc ở DNS/proxy.

### 6.2. Chỉ đọc nftables và iptables

Với Linux dùng nftables:

~~~bash
sudo nft list ruleset
sudo nft -a list ruleset
~~~

Với hệ dùng iptables (legacy/nft compatibility phụ thuộc distro):

~~~bash
sudo iptables -S
sudo iptables -L -n -v
sudo iptables -t nat -L -n -v

# Chỉ khi IPv6 dùng ip6tables tương ứng.
sudo ip6tables -S
~~~

Các lệnh trên để **đọc**. Không tự đặt lại counter bằng lệnh zero, không flush table và không thay chain khi chỉ thu baseline. `iptables` và `nftables` có thể là các frontend khác nhau cho cùng netfilter ruleset hoặc triển khai song song; phải xác định backend, table/hook/priority đang thực thi thay vì thấy “không có rule” ở một CLI rồi kết luận host không lọc.

Rule hit counter tăng cho thấy **rule đã match packets** theo định nghĩa counter, chưa chứng minh request nghiệp vụ thành công. Một rule có thể thấy nhiều packets do retransmissions, không phải từng request. Một deny counter không tăng cũng chưa loại trừ rule nếu traffic chưa tới hook hoặc log/counter bị sampling.

### 6.3. Host packet capture: SYN, ACK, RST

~~~bash
# Trong lab/host có quyền, thay interface cho đúng.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.60.20.25 and port 8443'

# Tách SYN không kèm ACK để theo dõi connect attempts.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.60.20.25 and port 8443 and tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
~~~

Quan sát hai điểm (client-side và server-side) khi có thể:

| Client-side | Server-side | Hướng điều tra |
| --- | --- | --- |
| SYN không rời source | Không thấy SYN | App/host route/egress policy hoặc capture sai interface |
| SYN rời source | Không thấy SYN | Đường đi: firewall/NAT/route/ACL giữa hai điểm |
| SYN tới server, không có SYN-ACK | SYN tới | Server listener, host firewall, backlog, local route |
| SYN-ACK rời server, client không thấy | Thấy SYN/SYN-ACK | Đường về, NAT/asymmetric routing/stateful inspection |
| TCP handshake hoàn tất | Có TCP thành lập | Điều tra TLS/HTTP/gRPC thay vì chỉ TCP allow |

Một capture không nhìn thấy packet **không đủ** khẳng định packet không tồn tại: có thể sai interface, namespace, capture filter, offload, packet loss của công cụ hoặc thời điểm không trùng. Ghi capture vantage và clock sync.

## 7. Windows và hạ tầng đám mây: xác định nguồn quyết định

### 7.1. Windows Firewall: đọc rules thay vì tắt

Ví dụ PowerShell (cần quyền tương ứng):

~~~powershell
Get-NetFirewallProfile

Get-NetFirewallRule -Enabled True |
  Select-Object DisplayName, Direction, Action, Profile

# Dùng tên rule thật đã xác định nếu cần đọc filter chi tiết.
Get-NetFirewallRule -DisplayName "Inventory Backend TCP 8443" |
  Get-NetFirewallPortFilter

Get-NetFirewallRule -DisplayName "Inventory Backend TCP 8443" |
  Get-NetFirewallAddressFilter

Get-NetTCPConnection -State SynSent
~~~

`Get-NetFirewallRule` hiển thị thông tin rule và các filter liên kết; tên rule trong ví dụ chỉ là minh họa. GPO/MDM policy, firewall profile (Domain/Private/Public), local versus centrally managed rules và IPsec có thể ảnh hưởng effective policy. Không dùng `Set-NetFirewallProfile -Enabled False` làm phép thử thông thường.

### 7.2. Cloud security groups, NACL và workload identity

Trong cloud cần thu:

- Resource cụ thể (instance, ENI, subnet, security group, route table, NAT gateway);
- Ingress/egress policy và attachment hiệu lực;
- Flow logs hoặc policy analyzer/log phù hợp;
- Stateful hay stateless semantics của lớp đang xem;
- Các thay đổi recent revision/audit trail;
- Identity/tag/source group nếu rule dùng object references thay CIDR.

**Không có một lệnh CLI chung cho mọi provider.** Trước khi thay đổi, xác định đúng cloud/project/account/region và permission; tuyệt đối không dùng một thao tác “allow all 0.0.0.0/0” trên security group chung cho nhiều workload chỉ để xác định fault.

### 7.3. Kubernetes NetworkPolicy và CNI

Nếu source/destination là pod, policy match có thể dựa vào namespace labels, pod selectors, IPBlock và transport ports. CNI implementation quyết định logs/flow visibility và nhiều hành vi chi tiết. Việc service DNS resolve `ClusterIP` nhưng pod egress bị chặn không chứng minh DNS lỗi.

Kiểm tra selector có match **đúng pod labels vào thời điểm đó**; xem policy của namespace nguồn và ingress namespace đích, node-level routing/SNAT và CNI logs. Một rule NetworkPolicy cho phép pod giao tiếp chưa bảo đảm cloud security group ngoài cluster cũng cho qua.

## 8. Xây dựng giả thuyết có thể bác bỏ

Giả thuyết yếu: **“Firewall đang chặn, tắt firewall sẽ hết.”**

Giả thuyết kiểm chứng được: **“Từ workload inventory-worker trong namespace X, TCP SYN tới 10.60.20.25:8443 trong giờ lỗi đi qua firewall fw-app-prod và match DENY rule R142 do source-zone mismatch. Nếu bổ sung ngoại lệ hẹp đúng source identity và destination TCP/8443 ở đúng chain/priority, SYN sẽ được cho qua; TCP/TLS/HTTP thành công, trong khi cùng source tới 8444 và nguồn không được phép tới 8443 vẫn bị chặn.”**

Giả thuyết này có các phần:

1. **Đối tượng:** source workload, destination/port/protocol và chặng firewall.
2. **Nguyên nhân dự kiến:** rule/priority/zone cụ thể, có deny log/hit counters.
3. **Thay đổi thử:** đúng ngoại lệ nhỏ nhất, không thay các rule khác.
4. **Dấu hiệu thành công:** tăng ALLOW match cho đúng tuple, TCP/TLS/HTTP success.
5. **Dấu hiệu bác bỏ:** không còn deny nhưng vẫn SYN timeout hoặc lỗi TLS/HTTP độc lập.
6. **Negative controls:** traffic ngoài phạm vi vẫn bị deny.
7. **Rollback:** có thể hoàn tác rule, khôi phục baseline và xác minh.

Một giả thuyết càng rõ phạm vi càng dễ chứng minh. Nếu logs chỉ nói “connection timed out” mà không có rule ID/packet path, chưa có đủ lý do áp allow; cần tiếp tục quan sát đúng điểm.



## 9. Thiết kế thay đổi chính sách tối thiểu

### 9.1. Mô tả flow contract, không chỉ “mở port”

Yêu cầu “mở port 8443” chưa chỉ ra ai được kết nối tới ai, qua firewall nào và chiều nào. Thông tin tối thiểu:

| Thuộc tính | Giá trị giả định | Ý nghĩa |
| --- | --- | --- |
| Owner / ticket | `INC-2026-042`, người duyệt network/security | Trách nhiệm và rollback |
| Source | `10.40.16.0/28` hoặc workload identity đúng | Chỉ client cần quyền |
| Destination | `10.60.20.25/32` | Không mở cả subnet đích |
| Transport / destination port | `TCP/8443` | Không mở UDP hay mọi cổng |
| Zone/direction | `prod-app-egress → prod-backend-ingress` | Đúng enforcement point |
| NAT match stage | Source/destination trước/sau NAT | Rule match IP thật sự nhìn thấy |
| Precedence | Rule allow hẹp có hiệu lực; giữ default deny | Không bị shadow và không mở rộng |
| Observability | Rule ID, verdict logs, counters, UTC | Có bằng chứng trước/sau |
| Change window | Cửa sổ được duyệt, owner và thời hạn | Không có ngoại lệ vô thời hạn |
| Rollback | Hoàn tác chính rule/revision mới | Không ảnh hưởng rule khác |

Nếu FQDN trả nhiều IP, phải biết tập endpoints và cơ chế identity/FQDN objects được hỗ trợ. Không mở `0.0.0.0/0` chỉ vì DNS thay đổi.

### 9.2. Một bản change để review

~~~yaml
change_id: INC-2026-042
policy: fw-app-prod
change_type: narrow_allow
match:
  source_identity: inventory-worker
  source_cidr: 10.40.16.0/28
  destination_cidr: 10.60.20.25/32
  destination_port: 8443
  transport: tcp
  direction: client_egress_to_backend_ingress
  zone: prod-app-to-prod-backend
verification:
  exact_rule_match: required
  negative_controls: required
  keep_default_deny: true
  rollback_and_expiry: required
~~~

Đây là **pseudocode mô tả phạm vi**, không phải cú pháp triển khai một sản phẩm. Không tự chạy như một command. Nếu có nhiều firewall trên đường, có thể phải xét nhiều enforcement points, nhưng mỗi thay đổi phải thuộc cùng flow contract và được review riêng.

### 9.3. Những cách thử cần tránh

~~~text
KHÔNG làm:
  DISABLE toàn bộ host firewall hoặc WAF
  FLUSH toàn bộ ruleset hoặc reset conntrack
  ALLOW any source -> any destination any port/protocol
  ALLOW 0.0.0.0/0 -> management services

Thử có phạm vi:
  ALLOW inventory-worker -> 10.60.20.25 TCP/8443
  đúng zone, đúng identity, có log, owner và rollback
~~~

Source ephemeral port thường đổi mỗi lần connect nên rule phải tính đến stateful return traffic; không vì thế mở toàn bộ inbound ephemeral range ở firewall stateful. Một allow trên firewall A cũng không thay thế ingress rule của backend B.

## 10. Xác nhận rule match trước khi commit

### 10.1. Policy simulation và thứ tự ưu tiên

Nếu thiết bị có policy simulator/packet tracer, nhập source IP/identity/zone, destination IP/port, transport, chiều, state và NAT perspective. Thu **matched rule ID và action**, không chỉ “configuration valid”.

Một deny rộng ở priority cao hơn có thể shadow allow hẹp. Không kéo hoặc xóa deny rộng nếu nó bảo vệ các workloads khác; dùng ngoại lệ được duyệt đúng vị trí và kiểm chứng effective rule match.

### 10.2. Effective policy khác file đã sửa

Một cloud security group có thể chưa attach ENI, CNI selector không match pod, Windows Firewall đang dùng profile khác hoặc distributed dataplane chưa nhận revision. Ghi target resource, policy revision, apply timestamp, active node và rule hit. Simulation PASS **không thay dataplane test**.

Nếu change và đồng thời restart app/chuyển VIP, kết quả after không chứng minh riêng firewall là root cause. Cố giữ các biến ngoài phạm vi ổn định.

## 11. Positive và negative controls

### 11.1. Positive test cho luồng hợp lệ

Sau rule hẹp, chính source `10.40.16.4` tới `10.60.20.25:8443/TCP` phải được ALLOW theo rule ID cụ thể; TCP connect, TLS certificate verification, HTTP/gRPC và kết quả ứng dụng read-only được kiểm tra riêng.

### 11.2. Negative controls chứng minh ranh giới còn nguyên

Chọn **các flows đã được xác nhận baseline là DENY** và được cấp phép thử:

| Flow | Trước | Sau | Bằng chứng |
| --- | --- | --- | --- |
| `10.40.16.4 → 10.60.20.25:8443/TCP` | DENY R142 | ALLOW rule mới | Firewall verdict và app outcome |
| `10.40.17.20 → 10.60.20.25:8443/TCP` | DENY | DENY | Deny log đúng source |
| `10.40.16.4 → 10.60.20.25:8444/TCP` | DENY | DENY | Port restriction còn đúng |
| `10.40.16.4 → 10.60.20.26:8443/TCP` | DENY | DENY | Destination restriction còn đúng |
| Luồng khác được phép trước đó | ALLOW | ALLOW | Không gây regression |

HTTP 403 từ ứng dụng **không** phải bằng chứng network deny, vì TCP/TLS/HTTP đã có thể đi qua. Timeout đơn lẻ cũng chưa định vị được firewall cụ thể. Negative tests chỉ chạy với endpoint và tần suất được phê duyệt; không quét cổng bừa bãi.

### 11.3. Giữ điều kiện đo tương đương

So trước/sau cùng client/namespace/identity, destination IP/port, NAT path, Host/SNI, TLS trust/ALPN, HTTP method/path và payload read-only, tải và thời gian UTC. Nếu DNS trả nhiều A/AAAA, ghi IP đích thật của từng attempt.

## 12. Phép thử TCP/TLS/HTTP có kiểm soát

### 12.1. Thử một kết nối mới từ đúng nguồn

~~~bash
date -u +%FT%TZ

curl --resolve inventory.example.com:8443:10.60.20.25 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} peer=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://inventory.example.com:8443/health
printf 'curl_exit=%s\n' "$?"
~~~

`--resolve` giữ hostname trong URL để SNI/certificate/HTTP Host phù hợp nhưng ép IP của kết nối trực tiếp. Với forward proxy, proxy có thể tự resolve và làm khác đường thử; phải kiểm tra đường đi. Không bỏ qua TLS verification bằng `-k` rồi coi HTTPS pass. Các mốc thời gian cURL không được cộng như các thời lượng độc lập.

### 12.2. Theo dõi từng tầng

~~~text
DNS/endpoint được chọn?
  -> IP route/NAT tới đúng policy?
  -> TCP SYN / SYN-ACK / ACK thành công?
  -> TLS SNI/certificate trust/ALPN phù hợp?
  -> HTTP response hoặc gRPC-status hợp lệ?
  -> Business contract read-only thành công?
~~~

Nếu trước change SYN timeout còn sau change TLS hostname mismatch, có thể đã chứng minh firewall transport được mở nhưng **ứng dụng vẫn chưa phục hồi**. Không tiếp tục mở cổng khác để sửa lỗi chứng chỉ. Nếu endpoint thật có POST gây side effect, dùng sandbox/test tenant với idempotency và cleanup hoặc logs production có sẵn; không tạo transaction production trái phép.


## 13. Đo sự khác biệt bằng rule counters và log

### 13.1. Counter delta thay vì số tổng

Giả sử firewall ghi lại:

~~~text
09:00 UTC, trước thay đổi:
  rule R142 DENY total = 120450 packets
09:10 UTC, cùng flow/tải:
  rule R142 DENY total = 120510 packets
  delta DENY = 60 packets / 10 phút

09:20 UTC, sau thay đổi + test:
  rule R142 DENY total = 120512 packets
  rule CHG-INV-8443 ALLOW total = 84 packets
~~~

Đây là **số giả định**; packet counters không tương đương số HTTP requests. Một TCP connection gồm SYN/ACK, TLS records, retransmissions và nhiều requests nếu keep-alive. Một số firewall chỉ log packet đầu, sampling hoặc tổng theo session. Cần so **cùng rule ID, cùng policy revision, không reset counters, cùng thời lượng và traffic mix tương đương**.

### 13.2. Bảng đối chiếu trước/sau

| Tín hiệu | Trước | Sau | Giá trị chứng cứ |
| --- | --- | --- | --- |
| Client SYN rời nguồn | Có | Có | Client đã thử kết nối |
| Backend nhận SYN | Không | Có | Luồng tới backend đã khác |
| Rule R142 deny match | Có, đúng tuple | Giảm/không còn trên flow được allow | Ủng hộ policy mismatch |
| Rule mới allow match | Chưa có | Có, đúng source/port/dst | Chứng minh rule được áp |
| TCP handshake | Timeout | Thành công | Chặng transport tiến triển |
| TLS verify/SNI | Chưa tới TLS | Thành công hoặc lỗi riêng | Tách TLS khỏi network |
| HTTP/gRPC | Không có response | Kết quả theo hợp đồng | Xác minh ứng dụng |
| Negative controls | Bị DENY | Vẫn DENY | Quyền ngoài phạm vi còn nguyên |

Nếu counter allow tăng nhưng backend vẫn không thấy SYN, có thể capture sai điểm, một chặng firewall khác drop, NAT mapping sai hoặc một chính sách sau rule vẫn chặn. “Rule matched” không đồng nghĩa “end-to-end flow thành công”.

### 13.3. Các lưu ý quan trọng khi đo

- **Connection đã established trước change:** stateful firewall có thể vẫn cho qua theo conntrack, khiến test không đo đúng rule cho `NEW` flow. Thử **kết nối mới** có 5-tuple và timestamp nhận diện được.
- **Đừng xóa conntrack hàng loạt:** thao tác này có thể cắt mọi connection production; chọn flow test mới hoặc chờ state timeout tự nhiên theo thiết kế.
- **Log/metrics propagation:** dashboard cloud hoặc SIEM có thể trễ; đồng bộ UTC, dùng raw verdict log nếu được phép.
- **NAT:** tuple trong firewall logs có thể là IP trước/sau SNAT/DNAT khác client capture. Cần mapping/hook stage.
- **Port nguồn động:** số port sẽ đổi giữa các connections, không coi khác source port là khác loại yêu cầu.
- **Lỗi dưới tải:** phải đo khi traffic tái hiện, không so 10 phút giờ cao điểm với 10 phút gần như không có requests.

## 14. Thay đổi canary và rollback có kỷ luật

### 14.1. Điều kiện tiên quyết

Một change record nên có mục tiêu, giả thuyết, rule ID, owner của network/security/app, phê duyệt, phạm vi blast radius, cửa sổ UTC, cách đo baseline, allowed source cohort, negative controls, ngưỡng rollback, policy revision và thông báo sau change.

Có thể canary theo service-account test, source subnet nhỏ, zone hoặc một backend IP; tùy firewall, không phải mọi nền tảng đều hỗ trợ kiểm chứng rule theo request riêng. Chọn đơn vị canary để **toàn bộ packets của một flow** đi qua chính sách nhất quán, tránh tình huống SYN được allow nhưng packet sau bị áp rule khác.

### 14.2. Tiêu chí rollback

Cần hoàn tác **đúng ngoại lệ mới**, không tắt/reset toàn firewall, nếu:

1. Negative control bất ngờ được cho phép.
2. Rule match nguồn/đích/port ngoài flow contract.
3. Lưu lượng không liên quan xuất hiện tăng lỗi hoặc p95/p99 bất thường.
4. Firewall CPU, session table, conntrack hoặc NAT pressure tăng ngoài giới hạn.
5. Không có bằng chứng flow hợp lệ cải thiện trong cửa sổ thử đã duyệt.
6. Không còn kiểm soát được expiry/owner hoặc monitoring quan trọng bị mất.
7. Có cảnh báo bảo mật yêu cầu kết thúc ngoại lệ.

Rollback không chỉ là xóa rule rồi kết thúc: xác minh policy revision đã áp, negative controls vẫn DENY, các requests hợp lệ trước đây không bị regression và các connections đang mở được xử lý theo chính sách.

### 14.3. Rule tạm thời phải có vòng đời

Một allow hẹp được tạo để chẩn đoán có thể cần được review để chuyển thành policy production chính thức. Nếu rule phải tự hết hạn, cần thông báo trước cho owner để không làm dịch vụ ngừng hoạt động khi expiry. Nếu thử nghiệm không chứng minh giả thuyết, hãy rollback và tiếp tục điều tra, **không để allow “phòng hờ”**.

## 15. Những yếu tố dễ làm tưởng firewall là nguyên nhân

### 15.1. DNS và nhiều endpoint

Nếu hostname có hai A records `10.60.20.25` và `10.60.20.26`, client có thể connect đến một IP khác giữa hai lần thử. Một rule đúng cho .25 không tự giải quyết .26. Đừng mở cả CIDR không liên quan; xác định DNS result thực theo client, split DNS, IPv4/IPv6 và service discovery.

### 15.2. Return path, asymmetric routing và NAT

Một SYN có thể đến backend đúng allow, nhưng SYN-ACK quay về bằng đường khác. Stateful firewall thứ hai không thấy SYN đầu có thể chặn response là out-of-state. Cần capture **hai phía** và NAT mapping. Không tắt stateful inspection hay mở toàn bộ ephemeral inbound ports để chữa sai thiết kế đường về.

### 15.3. TLS/HTTP/gRPC là lớp tiếp theo

Khi TCP connect thành công, TLS có thể lỗi SAN/chain, SNI, mTLS, TLS version hoặc ALPN. `openssl s_client` giúp phân tích đúng TLS peer:

~~~bash
openssl s_client \
  -connect 10.60.20.25:8443 \
  -servername inventory.example.com \
  -verify_hostname inventory.example.com \
  -verify_return_error \
  -alpn h2,http/1.1 </dev/null
~~~

OpenSSL handshake không tự gửi HTTP/2 request hợp lệ. Với TLS 1.3, ALPN server chọn nằm trong phần EncryptedExtensions đã mã hóa; PCAP không giải mã có thể không thấy. HTTP 403 từ WAF sau TLS cần WAF rule ID; gRPC HTTP/2 status 200 còn phải đọc `grpc-status` trailers. Không tiếp tục mở cổng khi log đã định vị lỗi ở tầng sau.

### 15.4. Network policy IPv4 không tự cấp quyền IPv6

Source IPv6 có thể dùng AAAA endpoint hoặc client Happy Eyeballs chọn IPv6. Rule IPv4 `10.40.16.0/28` không bao phủ IPv6. Phải xác nhận chính sách IPv6 và phép thử tương ứng; không vô hiệu hóa IPv6 hay mở toàn bộ `::/0` để né lỗi một service.

### 15.5. UDP và ICMP khác TCP

DNS UDP/53 và HTTP/3 QUIC UDP/443 không có TCP SYN/SYN-ACK. Một rule TCP/443 không cho QUIC/UDP/443. Stateful UDP có pseudo-state/timeout theo thiết bị. ICMP/ICMPv6 messages cho PMTU Discovery có thể quan trọng; chặn toàn bộ ICMP gây PMTU black hole: probe nhỏ pass nhưng TLS lớn/upload bị treo. Đừng coi ping fail là bằng chứng TCP/8443 deny hoặc ping pass là chứng minh HTTP hoạt động.

## 16. Những dấu hiệu làm giả thuyết firewall yếu đi

| Tín hiệu | Tại sao không nên tiếp tục mở rule | Hướng kiểm tra |
| --- | --- | --- |
| TCP handshake và TLS đã hoàn tất | L3/L4 đường đó cho qua ở thời điểm thử | HTTP/gRPC, WAF/app logs |
| HTTP 401/403 có request ID tại backend | Có thể do authentication/authorization | Ai trả status và lý do |
| Server listener không mở trên đích | Không có tiến trình nhận connection | `ss -lntp`, service startup |
| Firewall cho phép và backend thấy SYN | Chặng filter đó đã xử lý flow | Return path và lớp tiếp theo |
| Chỉ lỗi khi DB pool đầy | Resource có thể là nguyên nhân | App/DB latency, FD, pool metrics |
| Chỉ lỗi payload lớn | Có thể PMTU, proxy limit, TCP retransmissions | MTU/MSS, packet capture, HTTP framing |
| Chỉ lỗi sau đổi certificate | TLS identity/trust có thể sai | SNI/SAN, mTLS, chain |
| Chỉ một backend canary fail | Node/config/version có thể khác | Target selection và app logs |
| DNS trả IP khác tại client | Rule theo IP cũ không match | DNS thật, TTL/AAAA/split-horizon |

**Không có deny log** không bác bỏ được policy nếu logging bị sample/tắt hoặc packet không tới đúng hook. **Có deny log** cũng chưa chứng minh deny liên quan incident nếu không khớp 5-tuple, UTC và rule ID.

## 17. Tình huống A — Chỉ một subnet client bị deny TCP/8443

**Bối cảnh giả định:** hai nhóm ứng dụng gọi `inventory.example.com:8443`. Client `10.40.16.4` ở subnet A timeout, client `10.40.32.4` ở subnet B thành công. Health backend và DNS đúng.

**Baseline:**

~~~text
UTC 09:00
Client A SYN 10.40.16.4:53142 -> 10.60.20.25:8443
Firewall fw-app-prod verdict DENY rule R142, zone mismatch
Backend capture: không thấy SYN tương ứng
Client B đến cùng IP:8443: TCP/TLS/HTTP 200
~~~

**Giả thuyết:** R142 deny nhầm identity/zone của workload A. Không có lý do mở quyền cho toàn bộ users hoặc tắt firewall.

**Thay đổi được duyệt:** allow narrow source `10.40.16.0/28`, destination `10.60.20.25/32`, TCP/8443, đúng zone và effective priority, có log/expiry. Kiểm tra nguồn sau SNAT và policy precedence trước commit.

**Xác minh:** packet A đi qua đúng rule ID, backend thấy SYN, TLS và GET read-only trả kết quả đúng. Source không thuộc subnet A và port 8444/đích khác **vẫn DENY** theo policy baseline. Nếu kết nối vẫn fail, tìm enforcement point tiếp theo thay vì mở rule rộng.

**Rollback:** hoàn tác rule mới khi negative control bất ngờ pass hoặc traffic không liên quan bị ảnh hưởng; xác minh effective policy revision.

## 18. Tình huống B — Security group đã allow nhưng NACL chiều về chặn

**Bối cảnh giả định:** cloud VM source kết nối backend:5432/TCP. Ingress security group backend cho phép nguồn, nhưng một NACL stateless ở subnet client không cho return traffic tới source ephemeral port range phù hợp.

**Quan sát:**

~~~text
Client -> Backend SYN: nhìn thấy tại backend
Backend -> Client SYN-ACK: rời backend
Client capture: không nhận SYN-ACK
NACL/flow log: drop return packet ở đúng subnet/chiều
~~~

**Kết luận:** đây không phải lý do disable security group. Chính sách stateless chiều về hoặc route/NAT mới là điểm cần kiểm chứng. Cần xác minh NACL thực, source ephemeral range và tuple sau NAT trước khi thiết kế rule.

**Thay đổi:** ngoại lệ stateless hướng phản hồi được giới hạn theo subnet, protocol, port range thực sự cần và policy baseline, có owner và review. Cần tránh mặc định mở mọi inbound ports ở mọi subnet; stateless return rule phải theo cơ chế platform và blast radius được duyệt.

**Xác minh:** đúng TCP connection mới hoàn tất, negative controls ở nguồn/cổng không liên quan còn DENY, backend application query/read-only thành công. Nếu không thấy SYN-ACK ở client dù NACL allow, tiếp tục route/NAT/firewall chặng khác.

## 19. Tình huống C — Allow một IP nhưng DNS chuyển đích

**Bối cảnh giả định:** service `api.example.com` có IP `10.60.20.25` và `10.60.20.26`. Rule đã allow .25, một nửa requests theo DNS lựa chọn .26 bị timeout.

**Bằng chứng:** client logs và `curl` ghi remote destination của từng attempt; policy log .26 vẫn deny; phía .25 TLS/HTTP hoàn tất. Health của cả hai endpoint có thể riêng.

**Cách xử lý:** xác định tập backend endpoints theo service discovery/identity, policy trên từng chặng và vòng đời thay IP. Nếu đúng hợp đồng cả .25 và .26, mở **đúng hai đích cần thiết** theo identity/object được quản lý, không mở cả `10.60.0.0/16` hoặc `0.0.0.0/0`.

**Xác minh:** request tới từng IP được phép đều pass TLS/HTTP, mọi negative controls còn DENY; DNS failover/rotation đã được test trong phạm vi cho phép.


## 20. Tình huống D — HTTP 403 do WAF, không phải TCP firewall

**Bối cảnh giả định:** client HTTPS tới `shop.example.com:443` bắt tay TLS thành công, `GET /products` trả 200, nhưng `POST /api/orders` trả 403. Có đề nghị mở TCP/443 rộng hơn vì “firewall chặn”.

**Bằng chứng:**

~~~text
Client DNS/TCP/TLS: PASS, certificate hợp lệ
GET /products -> HTTP 200
POST /api/orders -> HTTP 403, request-id R902
WAF log R902 -> BLOCK, policy rule API-PAYLOAD-47
Network firewall -> ALLOW TCP/443
Backend app -> không thấy POST R902
~~~

**Phân tích:** lớp ngăn request là **WAF/HTTP policy**; L3/L4 đã cho traffic TCP qua. Mở TCP/443 cho nhiều nguồn hơn không sửa WAF verdict, lại tăng exposure.

**Kiểm chứng an toàn:** đối chiếu WAF rule ID, HTTP method/path, trusted identity và request ID. Nếu có false positive thật, review ngoại lệ chỉ cho trường hợp hợp lệ, giới hạn theo route/rule/identity, có TTL và negative controls; không tắt WAF toàn site hoặc phát payload thử tấn công trên production.

**Xác minh:** yêu cầu hợp lệ được xử lý thành công, các trường hợp bị chặn đúng theo chính sách vẫn bị chặn.

## 21. Tình huống E — Stateful firewall và đường về bất đối xứng

**Bối cảnh giả định:** SYN đi từ client qua F1 đến backend, nhưng SYN-ACK quay về qua F2 (ECMP/route asymmetry). F2 chưa thấy SYN đầu nên coi phản hồi là out-of-state.

~~~text
Client: gửi SYN, retransmit, không nhận SYN-ACK
Backend: nhận SYN, gửi SYN-ACK
F1: thấy SYN và cho phép NEW flow
F2: drop SYN-ACK, reason INVALID/out_of_state
~~~

**Phân tích:** nguyên nhân cần điều tra là **route, NAT và session state**, không phải đơn giản thiếu inbound rule cho mọi ephemeral ports. Tắt stateful inspection hoặc mở all return traffic có thể làm mất bảo vệ.

**Thay đổi có kiểm soát:** chỉnh đường về hoặc state synchronization theo kiến trúc đã duyệt, kiểm tra đúng cặp 5-tuple/zone; nếu có một ACL stateless khác thì tách thành policy change riêng theo semantics của nó.

**Xác minh:** capture hai chiều thấy SYN/SYN-ACK/ACK hoàn tất, TLS/HTTP hoạt động và negative controls vẫn bị DENY.

## 22. Tình huống F — IPv4 được allow nhưng IPv6 bị bỏ sót

**Bối cảnh giả định:** dịch vụ có A và AAAA. Rule mới chỉ cho `10.60.20.25:443/TCP`, nhưng một client chọn `2001:db8:20::25` qua IPv6, rồi timeout.

**Bằng chứng:** logs client cho thấy destination IPv6 khi fail; IPv6 firewall có deny match, trong khi cURL thử `-4` thành công. Những client có fallback khác nhau có thể có độ trễ/tỷ lệ lỗi khác nhau.

**Hướng xử lý:** xác minh dịch vụ thực sự hỗ trợ IPv6, cấu hình identity/source/dest IPv6 hẹp, đúng port và zone theo policy. Không mở `::/0` hoặc vô hiệu hóa lớp bảo vệ IPv6.

**Xác minh:** IPv4 và IPv6 đều có kết quả mong đợi từ đúng nguồn; negative controls cho mỗi IP family còn nguyên.

## 23. Tình huống G — Probe nhỏ pass, payload lớn bị treo

**Bối cảnh giả định:** `GET /health` luôn 200, nhưng upload hoặc TLS response lớn thường timeout. Có nghi ngờ một firewall chặn ICMP/ICMPv6 messages dùng cho Path MTU Discovery.

**Điều tra:** kiểm tra MSS/MTU, ICMP Packet Too Big/Fragmentation Needed, retransmissions, packet sizes và timeout; đồng thời loại trừ proxy body limits, TCP receive window, server memory và application timeouts. Chỉ “lỗi với file lớn” chưa chứng minh firewall.

**Thay đổi được duyệt:** nếu đã có bằng chứng loại ICMP thiết yếu bị chặn, thiết kế rule **chỉ những types/codes cần thiết** và phạm vi source/destination/zone hợp lý, logging/rate limit theo kiến trúc. Không mở mọi ICMP từ mọi nguồn.

**Xác minh:** PMTU và transfer đủ payload hoạt động, retransmissions giảm, lưu lượng ngoài phạm vi vẫn được xử lý theo policy.

## 24. Tình huống H — Kết nối cũ làm sai kết luận về rule mới

**Bối cảnh giả định:** HTTP/2 connection từ trước change đang ESTABLISHED và vẫn gửi requests thành công. Kết nối mới từ pod B lại timeout, trong khi dashboard thấy “lưu lượng đang chạy”.

**Phân tích:** stateful conntrack có thể tiếp tục xử lý existing connection theo session state cũ; điều này chưa chứng minh allow rule được áp cho NEW flows. Pod B cũng có thể thuộc source CIDR/identity khác.

**Kiểm chứng:** tạo một **connection mới** được phép từ chính pod B, ghi tuple/UTC và matched-rule ID; kiểm tra policy attachment, NAT source và backend, không flush toàn bộ conntrack. Phân biệt existing connections vs new connections trên báo cáo.

**Xác minh:** kết nối mới đúng phạm vi thành công; negative controls còn DENY; không có regression đối với established flows.


## 25. Bài tập tự kiểm tra và đáp án

### Bài 1 — Vì sao không tắt toàn firewall?

Chỉ một client không kết nối tới TCP/8443. Vì sao “disable firewall 5 phút” là một phép thử yếu?

**Đáp án:** Nó mở rộng quyền cho vô số flows không liên quan, thay nhiều biến cùng lúc và không xác định rule/zone/chiều nào đã chặn. Cần rule logs/counters, packet capture và ngoại lệ hẹp cho đúng flow có rollback.

### Bài 2 — Định nghĩa flow

Kết nối `10.40.16.4:53142 → 10.60.20.25:8443/TCP` có những yếu tố nào cần ghi?

**Đáp án:** Source IP/port, destination IP/port và protocol; thêm direction, interface/zone, NAT mapping và workload identity nếu policy dùng chúng.

### Bài 3 — NAT đổi source IP

Client `10.40.16.4` được SNAT thành `10.50.0.8`. Firewall sau NAT có thể match source IP nào?

**Đáp án:** Có thể là IP sau SNAT; tùy thiết bị match ở hook/stage nào. Phải đọc rule semantics, NAT session mapping và flow logs thay vì tự đoán theo source client.

### Bài 4 — Stateful khác stateless

NACL stateless chặn SYN-ACK về cổng nguồn động của client, còn security group stateful đã allow flow. Có nên tắt security group để kiểm tra?

**Đáp án:** Không. Phải xử lý đúng rule/chiều return traffic của NACL stateless và route/NAT, giới hạn theo platform và negative controls. Stateful group có cơ chế response tracking riêng.

### Bài 5 — Rule shadowing

DENY rộng ở rule 10, ALLOW hẹp ở rule 20. Với engine first-match-wins, rule 20 có tác dụng không?

**Đáp án:** Không nếu DENY match trước. Cần simulation/decision log và ngoại lệ đúng priority/zone được review; không tùy tiện xóa deny rộng.

### Bài 6 — Positive test pass chưa đủ

Sau change, API GET health từ source hợp lệ trả 200. Đã chứng minh firewall vẫn giữ least privilege chưa?

**Đáp án:** Chưa. Phải xác minh negative controls ngoài CIDR, destination, port và IP family vẫn bị DENY bởi đúng policy, đồng thời không có regression flows hợp lệ cũ.

### Bài 7 — HTTP 403

TCP/TLS đã thành công; WAF log BLOCK rule W55, client nhận 403. Có nên allow TCP/443 rộng hơn?

**Đáp án:** Không. Lỗi nằm ở WAF/application-layer policy; kiểm tra request ID, method/path, principal và rule; ngoại lệ WAF chỉ khi false positive được chứng minh.

### Bài 8 — Counter không phải request

Allow counter tăng 90 packets. Có thể báo “90 requests đã thành công” không?

**Đáp án:** Không. Một request có thể có nhiều packets/flows, retransmits, hoặc counters được sampling. Cần xác định semantics counter, 5-tuple, TCP/TLS/HTTP và application outcomes.

### Bài 9 — Kết nối cũ

Một HTTP/2 connection ESTABLISHED tiếp tục hoạt động sau thay rule, nhưng NEW connection timeout. Điều đó chứng minh gì?

**Đáp án:** Chưa chứng minh rule mới cho NEW flow. Conntrack có thể giữ state cũ; thử connection mới từ đúng source/identity, không xóa toàn bộ state table.

### Bài 10 — DNS nhiều IP

Hostname trả hai A records nhưng rule chỉ allow một IP; một phần requests timeout. Nên làm gì?

**Đáp án:** Ghi destination thực từng attempt, xác nhận tập service endpoints và policy hẹp cho những IP/identity cần thiết. Không mở 0.0.0.0/0 hoặc cả mạng lớn để né DNS rotation.

### Bài 11 — IPv4 và IPv6

Rule chỉ cho IPv4, nhưng client chọn AAAA/IPv6 và lỗi. Phép thử phù hợp?

**Đáp án:** Phân tích IPv6 address/route/firewall, rồi test cùng protocol/port theo chính sách IPv6 được duyệt; không mở `::/0` hay vô hiệu hóa bảo vệ IPv6.

### Bài 12 — TCP pass nhưng TLS fail

Sau allow, TCP handshake OK nhưng cURL báo `certificate hostname mismatch`. Có cần mở thêm firewall?

**Đáp án:** Không mặc định. Transport đã tiến triển; kiểm tra TLS SNI/SAN/trust đúng endpoint và ứng dụng. Không dùng `-k` để che lỗi cert mà kết luận thành công.

### Bài 13 — Đường về bất đối xứng

Backend nhận SYN và gửi SYN-ACK, client không nhận được; F2 log out-of-state. Hướng điều tra?

**Đáp án:** Route return, NAT, ECMP/asymmetry và session state của F1/F2; không mở mọi ephemeral inbound ports hoặc tắt stateful inspection.

### Bài 14 — PMTU và ICMP

Probe nhỏ thành công, payload lớn treo, capture cho thấy ICMP Packet Too Big bị firewall deny. Có nên mở mọi ICMP?

**Đáp án:** Không. Chỉ đánh giá allow loại ICMP types/codes cần thiết theo source/destination/zone, với security review, telemetry và negative controls.

### Bài 15 — Negative control bất ngờ pass

Rule mới cho đúng API hoạt động, nhưng host ngoài subnet được duyệt cũng kết nối được tới port trước đây bị deny. Quyết định?

**Đáp án:** Dừng canary/rollback theo điều kiện đã duyệt, điều tra rule precedence, identity match hoặc NAT, xác minh policy vẫn deny ngoài phạm vi.

### Bài 16 — Thời hạn ngoại lệ

Một rule tạm còn tồn tại sau incident, không owner/expiry. Vì sao không đạt nghiệm thu?

**Đáp án:** Thiếu lifecycle/audit, có thể mở quyền lâu dài không cần thiết. Review để chuyển thành policy chính thức có owner và tái xác minh hoặc rollback rule.

### Bài 17 — QUIC và TCP

TCP/443 hoạt động, HTTP/3 qua QUIC/UDP/443 fail. Mở thêm TCP/443 có ích không?

**Đáp án:** Không mặc định. QUIC dùng UDP, phải kiểm tra UDP/443 path, endpoint QUIC và policy riêng; phân biệt fallback HTTP/2/TCP.

### Bài 18 — Kết luận nhân quả

Rule thay đổi cùng lúc DNS đổi và backend được restart; sau đó app phục hồi. Có thể chắc do rule không?

**Đáp án:** Không. Nhiều biến thay đồng thời; cần matched-rule logs, 5-tuple, packet path, timestamp và kiểm thử đối chứng để xác định tác động; phải ghi rõ giới hạn bằng chứng.

### Bài 19 — Một chặng allow, chặng sau deny

Firewall A log ALLOW, firewall B log DENY cùng flow sau NAT. Nên mở gì trước?

**Đáp án:** Xác minh tuple/NAT stage của B và chính sách cụ thể ở B, thiết kế ngoại lệ hẹp đúng flow theo phê duyệt; A allow không chứng minh cả đường thông.

### Bài 20 — Canary đã pass nhưng production fail theo nguồn khác

Source test A hoạt động sau change, nhưng một pod khác vẫn timeout. Có thể kết luận change thất bại?

**Đáp án:** Chưa. Pod khác có thể dùng source identity/NAT/zone và DNS đích khác; phân tích đúng flow thực và xem change có đáp ứng hợp đồng phạm vi đã duyệt không. Không mở rộng quyền vô điều kiện.

## 26. Mẫu biên bản thay đổi/điều tra

~~~text
INCIDENT / CHANGE:
Ticket, người yêu cầu, owner network/security/app:
Thời điểm UTC, cửa sổ baseline/canary/post-change:
Dịch vụ/hostname, môi trường, phạm vi client lỗi:
Triệu chứng và lỗi nguyên văn, tỷ lệ lỗi/tải:
Lịch sử deploy/DNS/route/policy changes liên quan:

FLOW CONTRACT:
Source IP/CIDR và workload identity đã xác minh:
Source port nếu cần ghi để trace 5-tuple:
Destination IP/CIDR/port, transport, IPv4/IPv6:
Source/destination zone, interface, ingress/egress:
NAT/SNAT/DNAT IP và cổng trước/sau:
DNS answers, resolver/client vantage, TTL:
TLS SNI, trust/ALPN và HTTP/gRPC route/test:

BASELINE EVIDENCE:
Route đi và về, packet capture vantage:
Client SYN, server SYN/SYN-ACK, retransmissions/RST:
Firewall rule ID/action/deny reason, hit counter:
Stateless ACL vs stateful conntrack semantics:
Policy revision, attachment, precedence/shadowing:
Application response/error, request ID, p95/p99:
Negative controls baseline và kỳ vọng đúng:

CHANGE SPECIFICATION:
Hypothesis và dấu hiệu bác bỏ:
Chính sách/enforcement point cần đổi:
Source/dest/port/identity/zone/protocol cụ thể:
Rule priority, policy revision, logging/expiry:
Approvals, blast radius, canary group:
Tiêu chí success/stop/rollback và owner:

POST-CHANGE:
Dataplane apply/version/time được xác minh:
Matched ALLOW rule ID, counter delta, flow/session ID:
Positive flow: TCP/TLS/HTTP/gRPC + business result:
Negative controls vẫn DENY đúng policy:
Regression tests các flows hợp lệ khác:
Các lỗi còn lại ở DNS, route, TLS, app?
Network/firewall resource/CPU/conntrack thay đổi?
Kết quả canary, rollback nếu có, kiểm tra sau rollback:

CONCLUSION:
Nguyên nhân đã được chứng minh với bằng chứng nào?
Giả thuyết còn thiếu dữ liệu và giới hạn phép đo:
Đã khắc phục hay chỉ mitigation?
Thời hạn ngoại lệ/review và trách nhiệm cleanup:
Theo dõi hết giờ cao điểm/cửa sổ tái hiện lỗi:
~~~

**Ví dụ kết luận có chứng cứ:** “Từ 09:00–09:10 UTC, workload inventory-worker (10.40.16.4) gửi SYN tới 10.60.20.25:8443/TCP và firewall fw-app-prod log deny rule R142; backend không nhận SYN. Trong canary đã duyệt, ngoại lệ CHG-INV-8443 chỉ cho source 10.40.16.0/28 tới đúng backend/port được áp và hit counter tăng theo 5-tuple kiểm thử. Sau thay đổi, backend nhận SYN, TCP/TLS handshake và GET /health trả 200. Negative controls từ 10.40.17.20, port 8444 và destination 10.60.20.26 tiếp tục DENY. Điều này ủng hộ R142 là điểm ngăn flow đã kiểm tra; cần theo dõi thêm các workload cùng hợp đồng và thời hạn review ngoại lệ.”

## 27. Checklist nghiệm thu

- [ ] Đã xác định client/source identity, destination IP/port/protocol, direction, zone và NAT stage chính xác.
- [ ] Có baseline triệu chứng, UTC, lỗi nguyên văn và flow/packet/rule logs tương ứng.
- [ ] Đã phân biệt DNS, route/return path, TCP, TLS và HTTP/gRPC; không dùng timeout đơn lẻ làm kết luận firewall.
- [ ] Rule/policy nghi vấn có matched rule ID, action, priority, effective attachment và counters.
- [ ] Phân biệt stateful và stateless ACL, tránh mở inbound ephemeral ports diện rộng khi không cần.
- [ ] Không vô hiệu hóa toàn host firewall/WAF, flush ruleset hoặc tạo allow any/any.
- [ ] Change được giới hạn theo source, destination, protocol, port, zone, identity, thời gian và owner.
- [ ] Có security/application/network approval, blast radius, canary và rollback cụ thể.
- [ ] Kiểm tra rule shadowing, attachment, NAT perspective và dataplane policy revision.
- [ ] Positive tests được chạy từ đúng vantage và ghi chính xác selected IP/tuple; kiểm tra NEW flow.
- [ ] Negative controls ngoài phạm vi vẫn bị DENY, có rule verdict và không quét mạng ngoài quyền.
- [ ] Rule counters được so theo delta và đúng semantics, không đánh đồng packets với requests.
- [ ] Không xóa toàn bộ conntrack; xem tác động đến established sessions/draining.
- [ ] Có kiểm thử IPv4/IPv6, TCP/UDP/QUIC hoặc ICMP/PMTU khi giao thức thực yêu cầu.
- [ ] Đã kiểm tra TLS SNI/certificate/ALPN và kết quả HTTP/gRPC/app sau TCP connect.
- [ ] Nếu fail, rollback đúng rule mới và xác minh effective policy lẫn các flows không liên quan.
- [ ] Ngoại lệ có expiry/review và cleanup owner, không để rule thử tồn tại vô thời hạn.
- [ ] Báo cáo phân biệt “policy đã cho qua flow” với “dịch vụ nghiệp vụ đã phục hồi”, nêu phần chưa chắc chắn.
- [ ] Giám sát qua cửa sổ từng gây lỗi và mức tải/nguồn mạng liên quan trước khi đóng incident.

**Nguyên tắc cốt lõi:** **Không đánh đổi toàn bộ lớp bảo vệ chỉ để kiểm tra một kết nối.** Một phép thử chính sách đáng tin phải có **flow contract cụ thể, rule ID và bằng chứng packet path, allow có giới hạn, positive test, negative controls, rollback và đo kết quả ứng dụng**. Tách từng chặng DNS → IP/routing/NAT → TCP/UDP → TLS → HTTP/gRPC, giữ các biến ngoài phạm vi không đổi và ghi rõ điều đã chứng minh. Nhờ vậy, một thay đổi firewall được xác minh bằng dữ liệu thay vì phỏng đoán, đồng thời ranh giới bảo vệ không liên quan vẫn còn nguyên.
