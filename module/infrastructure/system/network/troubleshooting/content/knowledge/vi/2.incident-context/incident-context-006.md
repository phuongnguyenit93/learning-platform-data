# Ghi phiên bản hệ điều hành, ứng dụng và thành phần mạng liên quan

Một API bất ngờ trả HTTP 502 sau đợt triển khai. Máy của một nhóm người dùng lỗi, máy của nhóm khác vẫn chạy; traceroute và DNS không cho thấy khác biệt rõ. Kỹ sư kiểm tra log rồi nói “hôm qua có nâng cấp hệ điều hành nên chắc do bản vá”. Kết luận này thiếu hai loại dữ liệu: **phiên bản nào thực sự đang chạy tại mỗi điểm trên đường request**, và **bằng chứng nào liên kết khác biệt phiên bản với cơ chế lỗi**.

Bài học thuộc chương **Bối cảnh sự cố** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là lập hồ sơ phiên bản, build, patch và cấu hình hiệu lực của hệ điều hành, ứng dụng, runtime, container, router, firewall, DNS, VPN, load balancer và proxy; đối chiếu chúng với triệu chứng DNS, IP, routing, TCP, TLS, HTTP/gRPC để khoanh vùng lỗi thay vì đổi cấu hình theo phỏng đoán.

Các địa chỉ, hostname, build, ngày giờ và kết quả bên dưới đều là **ví dụ giảng dạy**. Chỉ thu thập thông tin tại hệ thống được phép truy cập; **ghi phiên bản không đồng nghĩa với nâng cấp**.

## 1. Vì sao cần ghi phiên bản ngay khi mở sự cố?

Hai máy có cùng IP/subnet và truy cập cùng hostname có thể hoạt động khác nhau khi:

- Client chạy hệ điều hành, kernel, trình duyệt, thư viện TLS hoặc VPN client khác bản.
- Một nhóm pod/backend đang dùng container image mới, nhóm khác vẫn chạy image cũ do rolling update.
- Firewall HA có firmware giống nhau nhưng một node chưa nhận policy revision.
- Driver hoặc firmware NIC có hành vi khác khi chịu tải, dù hai máy có cùng hệ điều hành.
- DNS resolver, ingress, service mesh sidecar hoặc reverse proxy khác build/cấu hình.
- Ứng dụng dùng một trust store hoặc runtime khác với công cụ curl trên cùng host.
- Cloud provider thay đổi thành phần managed mà người vận hành không nhìn thấy trực tiếp.

**Điểm mấu chốt:** khác biệt phiên bản là **manh mối**, không phải bằng chứng về nguyên nhân. Một bản phát hành mới cùng thời điểm lỗi có thể trùng với thay đổi tuyến, DNS, certificate, NAT hoặc tải. Hãy phân tách quan sát, giả thuyết và nguyên nhân được chứng minh.

| Mức kết luận | Cách ghi thích hợp | Cần chứng cứ nào tiếp theo? |
| --- | --- | --- |
| Quan sát | Node E1 chạy build A; E2 chạy build B; chỉ request tới E2 lỗi | Log từng request, đường vào pool |
| Giả thuyết | Build B có thể đổi upstream TLS verify name | Effective config và phép thử TLS từ E2 |
| Cơ chế trực tiếp | E2 xác minh theo IP nhưng cert backend chỉ có SAN DNS; log ghi hostname mismatch | Cert thực, SNI, verify name và log đúng thời gian |
| Nguyên nhân gốc | Thay đổi trong template release B đặt sai verify name, rollback được phê duyệt làm lỗi biến mất | Config diff, change ID, phép thử trước/sau |

## 2. Những thuộc tính khác nhau thường bị gọi chung là “version”

| Thuộc tính | Ý nghĩa | Ví dụ dữ liệu cần thu |
| --- | --- | --- |
| Product/version | Dòng sản phẩm hoặc bản phát hành | Tên OS và release, network OS train |
| Build/patch | Mức bản vá và build cụ thể | OS build, package revision, security hotfix |
| Running binary | Tệp thực thi **đang được process sử dụng** | PID, binary path, build SHA |
| Kernel/driver/firmware | Thành phần trực tiếp xử lý network I/O | Kernel release, NIC driver, router firmware |
| Runtime/library | Thành phần cung cấp TLS, HTTP, DNS client | JDK version, SSL backend, libcurl |
| Image/artifact ID | Danh tính bất biến của gói triển khai | SHA-256 digest, application commit |
| Configuration revision | Bộ quy tắc đang áp dụng | ACL/NAT version, listener SNI map, route policy |
| Feature flags | Tính năng/cơ chế được bật tại thời điểm lỗi | HTTP/2 upstream, TLS verification, retry policy |
| Negotiated protocol | Giao thức thực sự sử dụng | TLS 1.3, ALPN h2, HTTP/2, DNS-over-TLS |
| Deployment state | Phạm vi đã rollout và node phục vụ | 2/8 node chạy revision mới, active/standby |

**Installed không nhất thiết bằng running.** Một kernel đã được cài nhưng máy chưa reboot; package proxy đã nâng nhưng daemon cũ chưa restart; container tag đã đổi nhưng pod đang chạy image digest trước đó. **Desired không nhất thiết bằng effective.** Controller có thể yêu cầu policy mới nhưng data plane chưa nhận.

Do đó, đừng chỉ viết “Ubuntu 24”, “Windows 11” hoặc “Proxy 1.x”. Khi liên quan, cần build/patch cụ thể, bằng chứng process đang chạy và mốc thời gian. Cũng không thu tràn lan các thuộc tính không giúp phân biệt giả thuyết.

## 3. Xác định đúng các thành phần liên quan trên đường đi

Trước khi thu version, xác định luồng người dùng gặp lỗi:

~~~mermaid
flowchart LR
    C["Client<br/>OS/App/VPN/NIC"] --> D["DNS stub/resolver"]
    C --> G["Gateway / WAN<br/>Router / Firewall"]
    G --> E["CDN / WAF / Load balancer"]
    E --> P["Ingress / Service mesh"]
    P --> A["Ứng dụng / Runtime / Pod"]
    A --> B["Backend phụ thuộc"]
~~~

Sơ đồ chỉ là khung tham khảo. Luồng thực có thể không đi CDN, dùng proxy doanh nghiệp, IPv6 hoặc HTTP/3 QUIC/UDP. Phải ghi **đường quan sát được**, không sao chép topology cũ và giả định mọi request đi cùng nhánh.

Ví dụ hồ sơ khởi đầu:

~~~text
Sự cố: INC-LAB-006, 09:15 UTC+7
Client: ws-a, 10.20.1.10, VLAN 120, VPN bật
URL: https://api.example.test/v1/orders
DNS resolver: 10.20.0.53 -> VIP 192.0.2.10
Đường: client -> gateway -> firewall -> edge -> ingress -> app
Triệu chứng: HTTP 502 khoảng 20% request
Điểm đối chứng: ws-b cùng VLAN, cùng URL/method, lỗi 0%
~~~

Ghi version của thiết bị **nằm trên luồng lỗi và luồng đối chứng**; không lập danh sách toàn bộ thiết bị trong trung tâm dữ liệu nếu chúng không liên quan.

## 4. Bộ trường chuẩn của mỗi bản ghi phiên bản

Một bản ghi cho mỗi component nên có:

1. **Tên/ID, vai trò, vị trí:** client A, DNS R1, firewall F2, ingress I3; hostname/IP quản trị nếu được phép.
2. **Version đang chạy:** OS/kernel/firmware/app/runtime và patch cần thiết.
3. **Build hoặc artifact:** commit SHA, package revision, image digest.
4. **Effective configuration:** revision/hash và một số trường ảnh hưởng trực tiếp luồng.
5. **Trạng thái triển khai:** pod/node, active/standby, percent rollout, ngày khởi động.
6. **Protocol thực tế:** IP family, TLS/ALPN, HTTP/gRPC hay DNS transport nếu liên quan.
7. **Thời gian, timezone và nguồn đo:** lệnh/API/log, host thực thi và phạm vi node.
8. **Mức chắc chắn/unknown:** dữ liệu chưa truy cập được, chỉ thấy ở controller hay đã xác nhận trên data plane.

| Thành phần | Running version (minh họa) | Config/build | Đo ở đâu/khi nào? |
| --- | --- | --- | --- |
| Client A | OS build 226xx, browser 132.x | VPN policy v4 | Chính máy A lúc 09:30 |
| Resolver R1 | DNS daemon 9.x | Forwarding rev 23 | Resolver đang được A sử dụng |
| Firewall F1 | Firmware 10.x | Policy rev 884, HA active | F1 lúc 09:31 |
| Edge E1 | Proxy 1.2.3 | SNI map rev 40 | Node E1 trong pool |
| Edge E2 | Proxy 1.2.4 | SNI map rev 41 | Node E2 trong pool |
| Backend B1 | App 4.7.0/runtime 21.x | Image sha256:aaa... | Pod được chọn cho request ID |

Các version trên là placeholder, **không hàm ý bản nào có lỗi bảo mật hoặc lỗi tương thích**. Không thể suy bản 1.2.4 gây lỗi chỉ vì một nhóm request ở E2 thất bại.

## 5. Thu phiên bản OS và kernel trên Linux

Các lệnh chỉ đọc sau phù hợp nhiều hệ thống Linux; một số có thể không được cài trong container tối giản:

~~~bash
date -Is
hostname
cat /etc/os-release
uname -a
uname -r
uname -m
hostnamectl status
~~~

- **/etc/os-release** cung cấp bản phát hành của userland/distribution.
- **uname -r** cung cấp kernel release **đang chạy**, không phải kernel package mới nhất đã cài.
- **uname -m** cho biết kiến trúc nhìn từ kernel, có ích khi xem driver và binary.
- **hostnamectl** có thể không có trên hệ thống không dùng systemd.

Để ghi package revision (chỉ chạy lệnh của họ phân phối tương ứng):

~~~bash
# Debian/Ubuntu:
dpkg-query -W curl openssl iproute2

# Fedora/Red Hat và họ dùng RPM:
rpm -q curl openssl iproute
~~~

Không đồng nhất package OpenSSL trong OS với thư viện TLS của **mọi tiến trình**: Java có TLS stack riêng, Go có crypto/tls, container có thể đóng gói thư viện riêng, và một binary có thể link tĩnh.

### Khi ứng dụng chạy trong container

Trong container Linux, **uname -r thường phản ánh kernel host**, còn /etc/os-release phản ánh **userland của image**. Hai giá trị khác nhau không mâu thuẫn. Muốn điều tra lỗi package/runtime, chạy lệnh trong đúng container; muốn điều tra kernel/NIC, ghi trạng thái ở host và điểm mạng thực.

## 6. Thu OS build và patch trên Windows, macOS

PowerShell trên Windows:

~~~powershell
Get-Date -Format o
Get-ComputerInfo | Select-Object OsName, OsVersion, OsBuildNumber, OsArchitecture
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, OSArchitecture, LastBootUpTime
$PSVersionTable.PSVersion
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 20
~~~

**Get-HotFix không phải danh sách đầy đủ tất cả update và driver.** OS build, edition và bản vá cần được lấy theo chính sách kiểm kê phù hợp; trường không có dữ liệu thì ghi chưa xác minh, không đoán. PowerShell version khác OS version.

Khi cần ứng dụng desktop cụ thể, dùng đường dẫn binary đã xác minh:

~~~powershell
Get-Process | Select-Object -First 20 Name, Id, Path
(Get-Item "C:\Path\To\Application.exe").VersionInfo |
  Select-Object ProductVersion, FileVersion, ProductName
~~~

Đường dẫn trên là placeholder; đọc PID/path đúng process đang lỗi, lưu ý quyền truy cập và việc có nhiều bản cài đặt. FileVersion có thể khác version ứng dụng hiển thị hoặc build được phân phối nội bộ.

Trên macOS:

~~~bash
sw_vers
uname -r
uname -m
~~~

macOS product version và Darwin kernel release thuộc **hai hệ đánh số khác nhau**; nên ghi rõ nguồn, không ép chúng phải giống nhau.

## 7. Thu ứng dụng, runtime, thư viện và công cụ đo

Các lệnh version thường chỉ đọc:

~~~bash
curl --version
openssl version -a
ip -V
tcpdump --version
java -version
python3 --version
node --version
nginx -v
~~~

Chỉ chạy với binary thực sự có trên máy và liên quan điều tra. **curl --version** có thể cho biết tính năng HTTP/2/HTTP/3 và SSL backend của bản build, nhưng không chứng minh request thật đã sử dụng giao thức đó. **openssl version -a** ở shell không nhất thiết là TLS implementation của JVM hoặc proxy.

Đối với một ứng dụng phục vụ request, bổ sung:

- **Application version/build SHA** từ runtime metadata hoặc CI/CD artifact.
- **PID, binary path, process start time**, để xác minh có đang chạy build mới không.
- **Runtime và dependency** thực đang dùng: JVM, .NET, Node, Python package, sidecar proxy khi liên quan.
- **Config revision và feature flags** gắn với request, không chỉ file mẫu.
- **Client SDK và proto schema revision** cho lỗi gRPC, hoặc API version cho REST.
- **Deploy ID và rollback target** để so bản trước/sau khi có phê duyệt.

Không đưa toàn bộ environment của process vào ticket: có thể chứa token, database credentials, API keys và secrets. Chỉ trích trường cần thiết theo nguyên tắc quyền tối thiểu.

## 8. Container image, Kubernetes và rolling deployment

Một image tag như api:stable **không phải định danh bất biến**: tag có thể được gán lại trong registry trong khi pod cũ vẫn chạy image trước đó.

### Docker, khi có quyền quản trị

~~~bash
docker ps --no-trunc
docker inspect --format '{{.Id}} {{.Image}} {{.State.StartedAt}}' <container-id>
docker image inspect --format '{{json .RepoDigests}}' <image-id>
~~~

Các ID trong dấu ngoặc nhọn nhọn là placeholder. Output Docker inspect đầy đủ có thể lộ env và secrets; chỉ đọc những field cụ thể thay vì đính kèm raw JSON không kiểm soát.

### Kubernetes, trong đúng cluster/namespace

~~~bash
kubectl version --client
kubectl get deployments -n <namespace> -o wide
kubectl get pods -n <namespace> -o wide
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
~~~

**kubectl version --client chỉ nói version CLI**, không cho biết control plane, node kubelet hoặc ứng dụng đang chạy. Khi lấy pod status, kiểm tra kubeconfig/context, RBAC, namespace và có bao nhiêu pod thuộc mỗi revision. ImageID/digest của container đang chạy giúp phân biệt với tag mong muốn trong Deployment spec.

Nếu pod có Envoy/service mesh sidecar, cần ghi cả **sidecar version + data-plane configuration revision**, vì sidecar có thể thực hiện mTLS, retry, timeout hoặc routing. Không tự chạy rollout restart, delete pod, patch Deployment để “thử”; đây là thao tác thay đổi hiện trạng.

## 9. Router, switch, firewall, VPN và thiết bị mạng

Đối với thiết bị mạng, hãy thu **đúng thành phần xử lý luồng**:

| Thiết bị | Bản ghi ưu tiên | Liên hệ chẩn đoán |
| --- | --- | --- |
| Switch | Network OS, firmware, line card/ASIC nếu liên quan, config revision | VLAN, STP, link error, ARP/ND |
| Router | OS build, routing daemon, active route/PBR revision, interface | Next hop, ECMP, routing convergence, MTU |
| Firewall/NAT | Firmware, applied ACL/NAT policy, HA state, signature engine | TCP reset, drop, NAT, TLS inspection |
| VPN gateway/client | Gateway firmware, client version, tunnel/policy profile | DNS split, route, MTU, session |
| DNS resolver/appliance | Software/build, forwarding policy, zone serial/cache settings | Positive/negative cache, DNSSEC, stale answer |
| Load balancer/WAF | Data plane version, cert serial, SNI mapping, backend pool config | TLS handshake, HTTP 502, gRPC routing |
| Wireless | AP/controller firmware, SSID/VLAN policy | DHCP, roam, radio loss, client isolation |

Ví dụ lệnh **vendor-specific và chỉ đọc**, tùy hỗ trợ của từng hệ thống:

~~~text
# Một số nền tảng Cisco IOS/IOS XE:
show version
show inventory

# Một số nền tảng Junos:
show version
show system information
~~~

Không xem các lệnh là cú pháp dùng chung cho mọi vendor. Với chassis nhiều supervisor/line card và thiết bị HA, kiểm tra active/standby, firmware từng bộ phận, đồng bộ policy và thời điểm last apply. **Controller đã nâng cấp không có nghĩa mọi data-plane node đã nâng và nhận config**.

### Version và effective policy là hai phép đo khác nhau

~~~text
Firewall F1: firmware 10.x, policy rev 884, HA active trước failover
Firewall F2: firmware 10.x, policy rev 881, HA active sau failover
~~~

Nếu F2 thiếu một allow rule và log ghi drop TCP 443, khác biệt policy mới là cơ chế quan trọng; việc hai node cùng firmware không loại trừ lỗi. Phải kiểm tra log đúng flow, policy hit và trạng thái sync, không tự tắt firewall.

## 10. Thành phần managed/cloud không lộ version nội bộ

Với managed DNS, load balancer, CDN, WAF hoặc cloud networking, bạn có thể **không xem được firmware** hay bản vá bên dưới. Hãy ghi rõ:

- Service type, edition/tier, region/zone, resource ID ở mức được phép.
- Config/policy revision, listener/backend pool và thời điểm apply nếu API hiển thị.
- Provider maintenance event hoặc change history có thể xác minh.
- Header/log chứa version chỉ như **gợi ý**, không phải nguồn tuyệt đối; Server header có thể do proxy đặt hoặc ẩn.
- Giá trị không hiển thị ghi **unknown/not exposed**, không suy từ ngày release hay kiến trúc phỏng đoán.

Không thu thông tin tài khoản/khóa bí mật hoặc tải toàn bộ metadata cloud khi chỉ cần vài trường phục vụ chẩn đoán.

## 11. Phiên bản phần mềm khác giao thức thực sự thương lượng

| Lớp | Version cần biết | Bằng chứng hoạt động thực |
| --- | --- | --- |
| DNS | Resolver build, forwarder policy, zone serial | RCODE, TTL, A/AAAA, authoritative answer |
| IP/routing | OS/kernel/driver/router OS | Route lookup, next hop, ARP/ND, policy |
| TCP | Kernel stack, NIC firmware, middlebox build | SYN/SYN-ACK/ACK, retrans, RTT, counters |
| TLS | TLS library, proxy version, cert/CA revision | ClientHello SNI, negotiated TLS version/ALPN, SAN |
| HTTP | Browser/curl/proxy/app | HTTP/1.1–HTTP/3 thực, Host/:authority, path, status |
| gRPC | SDK, runtime, proto and gateway revision | HTTP/2 :path, grpc-status, trailers, GOAWAY |

Ví dụ, curl hỗ trợ HTTP/2 không chứng minh ứng dụng Java đang dùng HTTP/2. Một service mesh sidecar có thể downgrade/re-encrypt ở upstream. Một PCAP TLS 1.3 thụ động không đọc được Certificate message mã hóa; chứng thư thực cần được kiểm tra bằng TLS client hoặc log endpoint được cấp quyền.

Một phép thử HTTPS được phép:

~~~bash
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

URL chỉ minh họa; đổi thành health endpoint được phê duyệt, không gửi credential vào log. Không dùng --insecure để bỏ hostname/chain verification rồi kết luận TLS ổn. Nếu curl đi qua proxy, phải ghi proxy và đường thử khác với ứng dụng nếu có.

## 12. Dòng thời gian version, config và sự kiện lỗi

Một lịch sử giả định có ích:

~~~text
08:45  Edge pool rev 410, HTTP 502 rate ở mức nền
09:00  Bắt đầu canary config rev 411 tới 2/8 edge node
09:07  Request R-001 lỗi HTTP 502 lần đầu tại E2
09:10  E2 chạy rev 411; E1 rev 410 và request đối chứng OK
09:20  E2 log upstream TLS hostname mismatch
09:25  Diff rev 410/411: verify name đổi DNS hostname thành IP
09:35  Rollback được phê duyệt; kiểm thử cùng nguồn không còn lỗi
~~~

Dữ liệu này cho phép đề xuất nguyên nhân vì **request route, effective config và log lỗi cùng khớp**, không chỉ do bản mới xuất hiện trước sự cố. Nếu thiếu diff hoặc log upstream, chỉ ghi “nghi liên quan rollout”.

| Điều kiện | Nhóm lỗi | Nhóm tốt |
| --- | --- | --- |
| URL/method, thời gian | Giống nhau | Giống nhau |
| DNS VIP | 192.0.2.10 | 192.0.2.10 |
| Edge node | E2 | E1 |
| Config revision | 411 | 410 |
| TLS upstream log | Hostname mismatch | Verify OK |
| Backend app build | Cùng SHA | Cùng SHA |

Chú ý biến gây nhiễu như tải, vùng địa lý, IPv4/IPv6, DNS cache, certificate rotation, route, NAT, feature flags, proxy, browser và tỷ lệ phân phối traffic.

## 13. Độ tin cậy và nguồn của dữ liệu version

| Nguồn | Giá trị | Giới hạn |
| --- | --- | --- |
| Runtime endpoint/CLI trên **node đang phục vụ request** | Sát trạng thái thực | Version string có thể thiếu patch hoặc dữ liệu bị cache |
| Image digest/artifact checksum | Định danh binary bất biến hơn tag | Không mô tả external config/secret/feature flags |
| Running config/policy API | Gần trạng thái áp dụng | Controller có thể chưa đồng bộ với data plane |
| CI/CD metadata, config repository | Truy nguồn build và thay đổi | Desired state không đồng nghĩa process đã chạy |
| CMDB/inventory | Liên hệ thiết bị, chủ sở hữu, topology | Có thể cập nhật chậm |
| Application Server header | Có thể gợi ý software | Dễ ẩn/chỉnh sửa, đại diện cho proxy |
| Trí nhớ người vận hành | Định hướng tìm log | Không thay bằng chứng thời gian và cấu hình |

**Mọi version quan trọng phải đi kèm mốc thời gian và nguồn.** Nếu chưa được phép xem, ghi unknown hoặc “not verified” và lý do; không điền một phiên bản giả để làm bảng đẹp hơn.

## 14. Bảo mật thông tin và giữ nguyên chứng cứ

Thông tin OS, patch, firmware, mạng nội bộ và chính sách bảo mật nhạy cảm. Khi thu và chia sẻ:

1. Chỉ truy cập thiết bị thuộc phạm vi sự cố và quyền đã được cấp.
2. Chỉ trích trường cần thiết; không dán full env, private key, token, cookie, secret hoặc cấu hình chứa mật khẩu.
3. Ghi thời gian ISO 8601 có timezone, nguồn lệnh, node và phạm vi đọc.
4. Nếu cần PCAP/log, giới hạn duration, lưu an toàn, che thông tin cá nhân khi đưa vào ticket.
5. Phân biệt output gốc với kết luận, không sửa log/timestamp để khớp giả thuyết.
6. Không tự upgrade, restart, reload, clear cache, flush route hay đổi driver như một bước “thu version”.
7. Nếu thấy phiên bản cũ cần vá an ninh, báo rủi ro và quản lý thay đổi riêng, không suy nó gây sự cố mạng hiện tại.

**Phiên bản là bằng chứng phục vụ vận hành, không phải lời mời quét/hai thác lỗ hổng.** Tránh probing diện rộng hoặc phép thử gây quá tải ngoài phạm vi được phê duyệt.

## 15. Quy trình thu thập và đối chiếu có thứ tự

~~~mermaid
flowchart TD
    A["Xác định triệu chứng, phạm vi, timestamp"] --> B["Vẽ đường request thực và điểm termination"]
    B --> C["Chọn node lỗi và node đối chứng"]
    C --> D["Đọc running OS/kernel/app/firmware/image/config"]
    D --> E["Ghi DNS/IP/TCP/TLS/HTTP/gRPC thực tế"]
    E --> F{"Khác biệt nào liên quan lỗi?"}
    F -->|Chưa thấy| G["Kiểm tra route, cache, tải, log, time window"]
    F -->|Có| H["Lập giả thuyết về cơ chế cụ thể"]
    H --> I["Đối chiếu request ID, log, counters, capture và diff"]
    G --> I
    I --> J{"Đã có bằng chứng cơ chế trực tiếp?"}
    J -->|Chưa| K["Ghi chưa chắc chắn và chọn phép đo tiếp"]
    J -->|Có| L["Đề xuất xử lý có phê duyệt, rollback"]
    L --> M["Đo lại cùng thao tác, nguồn và điều kiện"]
~~~

Một hệ thống có thể cần mitigation khẩn cấp để giảm gián đoạn; khi đó hãy lấy snapshot trạng thái đủ an toàn trước thay đổi nếu có thể, lưu change ID và thời điểm để điều tra nguyên nhân sau.

## 16. Tình huống A — Hai pod cùng tag nhưng build khác nhau

**Bối cảnh:** 20% request HTTP 503 sau rolling update. Cả hai pod hiển thị image tag api:stable nhưng imageID/digest khác.

| Quan sát | Pod tốt | Pod lỗi |
| --- | --- | --- |
| Image tag | api:stable | api:stable |
| Image digest | sha256:aaa... | sha256:bbb... |
| App build SHA | a1b2c3d | b2c3d4e |
| Config revision | 410 | 410 |
| Backend log | Bình thường | Upstream timeout |

**Kết luận quan sát:** nhóm lỗi gắn với một build cụ thể trong cửa sổ đo. **Cơ chế chưa chứng minh:** build mới có thể đổi timeout hoặc kết nối phụ thuộc; cần so effective config, request ID, TCP/TLS upstream và diff code. Không quy “Kubernetes làm mất packet” chỉ vì pod mới lỗi.

## 17. Tình huống B — Firewall HA cùng firmware nhưng khác policy

**Bối cảnh:** sau failover, DNS hoạt động nhưng TCP 443 qua VPN timeout. Firmware hai node cùng 10.x, nhưng active F2 có policy rev 881, F1 rev 884.

**Bằng chứng:** F2 firewall log có drop đúng SYN/5-tuple, F1 có allow rule ở rev 884; route/next hop tương đương. **Nguyên nhân trực tiếp:** policy trên F2 drop luồng. **Nguyên nhân gốc cần xác minh:** HA policy sync thất bại hoặc rollout chưa apply đủ, thông qua sync logs và change history.

Không có lý do nâng firmware ngay nếu vấn đề nằm ở effective policy; thay đổi phải có phê duyệt và kiểm tra chiều đi-về.

## 18. Tình huống C — Curl tốt nhưng ứng dụng Java lỗi TLS

**Bối cảnh:** Java app trên máy A báo lỗi PKIX/CA khi truy cập api.example.test; curl trên chính máy A và Java app trên máy B thành công.

**Cách khoanh vùng:** thu Java runtime **đang dùng bởi process**, trust store của app, cert thực được trả, OpenSSL/curl TLS backend, proxy inspection và version của B. Curl và Java có thể dùng **hai trust stores khác nhau**, nên curl thành công không loại trừ lỗi trust path của app.

Nếu chứng minh CA phù hợp thiếu trong trust store JVM của A, đó là cơ chế trực tiếp. Nguyên nhân gốc có thể là quy trình triển khai trust bundle chưa áp dụng cho runtime A; chỉ xác nhận sau khi xem cấu hình/lịch sử. Không import CA từ nguồn không rõ.

## 19. Tình huống D — OS giống, NIC firmware khác và TCP retrans tăng

**Bối cảnh:** hai server cùng Linux release; A có TCP retrans và NIC errors khi tải cao, B ổn định. Khác driver/firmware NIC là một ứng viên.

Lệnh chỉ đọc tại Linux host:

~~~bash
uname -r
ethtool -i eth0
ethtool -k eth0
ip -s link show dev eth0
~~~

**Phép xác minh:** so interface CRC/drop, offload, link flap, capture ở hai đầu và tải theo thời điểm. Khác phiên bản driver **không tự chứng minh** driver gây mất gói. Không cập nhật firmware trên production nếu chưa có kế hoạch tương thích, maintenance và rollback.

## 20. Tình huống E — Proxy version mới nhưng gRPC lỗi do config

**Bối cảnh:** ingress mới trả gRPC UNAVAILABLE cho một nhóm client; ingress cũ tốt. Thu proxy binary, data-plane revision, TLS ALPN, upstream HTTP/2/h2c, grpc-status, request ID, :authority và :path.

Nếu log cho thấy config revision mới chuyển upstream thành HTTP/1.1 thường không tương thích gRPC thuần, **cơ chế trực tiếp** là mismatch giao thức upstream; không nhất thiết binary proxy mới có bug. Root cause có thể là template rollout tạo sai route, cần config diff và đối chứng.

## 21. Các ngộ nhận hay gặp

| Ngộ nhận | Điều nên kiểm tra |
| --- | --- |
| “Cùng OS nghĩa là network stack giống nhau.” | Kernel, driver, offload, VPN, runtime, policy |
| “Cài package mới thì process đã chạy bản mới.” | Running PID/binary, start time, container digest |
| “Cùng image tag thì cùng code.” | imageID/digest, build SHA |
| “Controller mới nghĩa là mọi node đã nâng cấp.” | Applied config và data-plane version từng node |
| “Firmware giống nhau thì firewall xử lý giống nhau.” | ACL/NAT/HA state/policy revision |
| “OpenSSL CLI version là TLS stack của app.” | Runtime/library và trust store của process thực |
| “Có rollout mới trước lỗi nên rollout là root cause.” | Request ID, cơ chế, diff, rollback đối chứng |
| “Managed service không lộ version thì cứ đoán.” | Ghi unknown và metadata xác minh được |
| “Một lệnh trên laptop phản ánh mọi node cluster.” | Đọc đúng node/namespace và thời điểm |
| “Lấy full config để chắc đủ bằng chứng.” | Chỉ trích field cần thiết, che bí mật |

## 22. Mẫu biên bản phiên bản cho incident

~~~text
Incident ID; thời điểm và múi giờ:
Triệu chứng và thao tác người dùng, tỉ lệ ảnh hưởng:
Nguồn: hostname/IP, OS release/build, kernel, driver/NIC:
Client app/browser, runtime và trust store nếu liên quan:
URL/FQDN, DNS resolver, A/AAAA và IP kết nối thực:
Route/next hop/VLAN/VPN, TCP port, TLS version/ALPN:
Các node thực nằm trên đường request:
Mỗi node: vai trò, running version/build/patch, firmware:
Binary path/PID hoặc container image digest:
Effective policy/config/feature flag, trạng thái rollout/HA:
Source of version (lệnh, API, log), timestamp và độ tin cậy:
Những thành phần không thể xác minh và lý do:
Nhóm đối chứng: cùng request, version/config và kết quả:
Change ID/deploy ID, lịch sử thay đổi trước khi lỗi:
Log/PCAP/counters và request ID liên hệ phiên lỗi:
Giả thuyết, phép đo bác bỏ và cơ chế trực tiếp:
Nguyên nhân gốc được xác minh (nếu có):
Biện pháp giảm tác động, phê duyệt, rollback:
Kết quả DNS/IP/TCP/TLS/HTTP/gRPC sau xử lý:
Phòng ngừa, người phụ trách và tiêu chí hoàn tất:
~~~

### Bảng đính kèm tối giản

| Node/role | Running version | Build/config revision | Observed at | Bằng chứng | Liên quan |
| --- | --- | --- | --- | --- | --- |
| Client A | OS + app/runtime | VPN policy vN | ISO timestamp | Local commands | Nguồn lỗi |
| Resolver R1 | DNS software | Forwarder rev N | ISO timestamp | Query/log | DNS path |
| Firewall F1 | Network OS/firmware | Applied ACL/NAT rev | ISO timestamp | Read-only CLI | TCP path |
| Ingress I2 | Proxy binary | Listener/TLS/route rev | ISO timestamp | Node API/log | Chọn upstream |
| App B1 | Build SHA/image digest | Config/flag rev | ISO timestamp | Runtime metadata | Xử lý request |

Ghi timestamp theo **ISO 8601 có timezone** để tránh nhầm log UTC và giờ địa phương. Dữ liệu thiếu nên để unknown, không tự điền để hoàn chỉnh bảng.

## 23. Bài tự luyện và gợi ý đáp án

### Bài 1 — Tag không phải digest

Hai pod cùng khai api:stable nhưng chỉ một pod có HTTP timeout. Những ID nào giúp phân biệt code thực?

**Gợi ý:** imageID/digest của từng pod và app build SHA. Thu thêm start time, config revision và request route; tag không bất biến.

### Bài 2 — Installed khác running

Linux đã cài kernel package mới nhưng uname -r còn version cũ. Khi điều tra TCP đang xử lý, ghi bản nào?

**Gợi ý:** kernel **đang chạy** từ uname -r, kèm version cài đặt để mô tả khác biệt. Không tự reboot để làm hai giá trị giống nhau.

### Bài 3 — Firmware và effective policy

Hai firewall HA cùng firmware, nhưng F2 active có policy revision cũ. TCP lỗi chỉ sau failover. Điều tra gì?

**Gợi ý:** applied ACL/NAT, HA sync, rule hit/drop, route hai chiều và change history. Firmware bằng nhau không loại trừ policy mismatch.

### Bài 4 — TLS theo ứng dụng

Java app báo certificate path error, curl cùng máy chạy tốt. Có thể khẳng định CA không liên quan?

**Gợi ý:** không. Thu JVM version/trust store thực, cert chain và đường proxy. Curl có thể dùng TLS backend/CA store khác.

### Bài 5 — Tương quan chưa phải nguyên nhân

HTTP 502 xuất hiện 3 phút sau rollout ingress. Bạn chỉ biết version mới và mốc deploy. Kết luận root cause được chưa?

**Gợi ý:** chưa. Cần request IDs qua node mới/cũ, effective config, upstream log và cơ chế cụ thể; so diff và kết quả sau rollback được duyệt.

### Bài 6 — Controller so với data plane

Controller báo bản mới nhưng một node chưa nhận policy. Bổ sung trường nào?

**Gợi ý:** running data-plane version, applied config revision, last sync/apply, vai trò HA và trạng thái rollout của node cụ thể.

### Bài 7 — Cloud không lộ firmware

Managed load balancer không công bố firmware. Có nên điền version đoán theo vùng cloud?

**Gợi ý:** không. Ghi unknown/not exposed, service tier/region/resource được phép, config revision và maintenance event có xác minh.

### Bài 8 — So đối chứng bị nhiễu

Nhóm lỗi vừa bật VPN vừa nâng browser, nhóm tốt không VPN và browser cũ. Kết luận browser gây lỗi được không?

**Gợi ý:** chưa. Cần thử theo cùng browser với VPN bật/tắt (nếu được phép), so DNS/route/proxy/TLS và request log để cô lập biến.

### Bài 9 — Quản lý bí mật trong output

Bạn định đính kèm full docker inspect và toàn bộ environment vào nhóm chat. Cách làm này có vấn đề gì?

**Gợi ý:** output có thể chứa secrets/credentials. Chỉ trích image digest, start time, build/config revision cần thiết, che dữ liệu nhạy cảm và sử dụng kênh incident phân quyền.

### Bài 10 — Router gây retransmission?

Một router trên WAN nghi làm TCP retrans; version router vừa đổi. Cần thêm bằng chứng gì trước khi quy nguyên nhân?

**Gợi ý:** interface/counter errors/drops, routing/PBR/ECMP, capture hai đầu chặng, return path, timestamp và config diff; bản mới chỉ là một giả thuyết.

### Bài 11 — gRPC HTTP 200

Sau nâng proxy, response HTTP/2 là 200 nhưng grpc-status 12. Nên thu gì?

**Gợi ý:** grpc-status/trailers, :authority, :path service/method, gRPC SDK/proto revision, proxy/sidecar version, upstream h2/h2c, backend log. HTTP 200 không chứng minh RPC thành công.

### Bài 12 — Viết lại mô tả sự cố

Đồng nghiệp ghi “mạng chậm từ lúc update máy chủ”. Hãy biến thành mô tả có thể tái hiện.

**Gợi ý:** ghi thời gian có timezone, nguồn/đích/port, thao tác, tỉ lệ lỗi, version/build/config trước–sau, đường đi, nhóm đối chứng, DNS/TCP/TLS/HTTP log và giới hạn kết luận. Không gọi update là nguyên nhân gốc nếu thiếu cơ chế.

## Ghi nhớ

**Thu phiên bản là thu bằng chứng bối cảnh, không phải tìm bản mới nhất để nâng cấp ngay.** Hãy ghi **running version** và build/patch của thành phần **thực nằm trên đường xảy ra lỗi**, gồm OS/kernel, ứng dụng/runtime, NIC/firmware, image digest, effective configuration, HA/rollout và timestamp. So nhóm lỗi với đối chứng, tách **installed/desired/running**, **version/config** và **khả năng phần mềm/hành vi giao thức thực**. Bản cập nhật trùng mốc sự cố chỉ tạo giả thuyết; cần log, packet capture, counters, change diff và phép đo DNS–IP–TCP–TLS–HTTP/gRPC trước–sau để xác nhận cơ chế và nguyên nhân gốc. Luôn bảo vệ bí mật và không thay đổi cấu hình chỉ để thu chứng cứ.
