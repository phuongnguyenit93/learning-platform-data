# Thu bằng chứng tuyến thực tế trước khi điều chỉnh cấu hình

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **tuyến mà hệ điều hành dự định dùng**, **đường đi do gói thăm dò quan sát được** và **đường thực tế của một luồng ứng dụng**.
- Xác định thông tin tối thiểu của flow: nguồn, đích, IPv4/IPv6, giao thức/cổng, thời điểm, interface, VPN/VRF/namespace và các điểm có NAT hoặc proxy.
- Dùng `ip route get`, `ip rule`, `traceroute`, `mtr`, `tcpdump`, `ss` trên Linux; `Find-NetRoute`, `Test-NetConnection`, `tracert`, `pathping` trên Windows đúng mục đích.
- Hiểu giới hạn của traceroute/MTR khi gặp ECMP, tunnel, bất đối xứng chiều về, rate limiting ICMP và firewall.
- Đối chiếu bằng chứng từ client, gateway, router/firewall, load balancer và server trước khi đề xuất sửa tuyến hoặc chính sách.
- Lập kế hoạch thay đổi an toàn, có baseline, tiêu chí thành công, người chịu trách nhiệm và rollback; không thay cấu hình chỉ vì phỏng đoán.

Bài thuộc chương **Định tuyến** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán lỗi mạng từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP, sử dụng công cụ đo, gói tin và log để khoanh vùng nguyên nhân. Trong bài này, trọng tâm là **thu bằng chứng tuyến thực tế trước khi thay đổi route, default gateway, firewall hoặc VPN**.

> **Nguyên tắc cốt lõi:** một kết quả `ip route get` cho biết *quyết định tra tuyến dự kiến* trong ngữ cảnh được hỏi; `traceroute` cho biết *phản hồi của gói thăm dò*; capture và log nhiều điểm mới giúp xác nhận *luồng đang lỗi thực sự đi tới đâu*. Không xem ba nguồn dữ liệu đó là tương đương.

## 1. Ba lớp bằng chứng cần phân biệt

Xét ứng dụng mở HTTPS tới `https://api.example.com/health`, tại thời điểm thử DNS chọn IP `203.0.113.20`, TCP/443:

```text
Client                   Gateway / Firewall           LB / Server
10.20.8.17:51842  -----> 10.20.8.1  ------------->   203.0.113.20:443
      |                         |                         |
  Route lookup           NAT + policy + FIB         Listener + app
  Socket / capture       Flow logs / capture       Capture / logs
      |                         |                         |
      +------------ cùng timestamp và flow ------------+
```

Địa chỉ `203.0.113.0/24` là dải dành cho tài liệu; ví dụ không mô tả hệ thống có thật. Ba lớp bằng chứng:

| Lớp | Câu hỏi trả lời được | Chưa thể khẳng định |
| --- | --- | --- |
| **Route lookup/RIB/FIB** | Từ host hoặc router đang xét, gói khớp rule/bảng nào, interface và next hop dự kiến là gì? | Gói thực đã đi qua interface, qua ACL, NAT hay đến đích chưa. |
| **Thăm dò đường đi** (`traceroute`, `tracepath`, MTR) | Những hop nào gửi phản hồi ICMP cho các probe với TTL/hop limit thay đổi? Độ trễ được nhìn thấy ở các probe này? | Mọi gói ứng dụng đi đúng cùng hop; hop không phản hồi nghĩa là hop đó làm rơi traffic. |
| **Luồng thật** (socket, capture, flow log, server log) | Trong một cửa sổ thời gian cụ thể, SYN/UDP/response đi vào và ra điểm đo nào, với IP/cổng nào? | Chỉ từ một điểm đo xác định được vị trí lỗi trên toàn tuyến hoặc nguyên nhân gốc. |

**Tuyến dự kiến** có thể khác **tuyến thực tế** do ứng dụng bind source/interface, rule theo mark/UID, VRF, container, VPN, ECMP, proxy hoặc NAT. Ngay cả capture phía client cũng chưa xác nhận gói đã ra khỏi gateway; cần quan sát thêm ở các hop nghi vấn.

### 1.1. Vì sao phải xác định đúng IP đích?

Một FQDN có thể trả nhiều bản ghi A/AAAA và ứng dụng có thể kết nối tới một IP khác với IP bạn tra DNS sau đó. Khi kiểm chứng một incident, lấy **remote IP của lần lỗi** từ log/socket/capture, đồng thời ghi FQDN để đối chiếu TLS SNI và HTTP Host.

Nếu client dùng HTTP(S) proxy, TCP socket trên client kết nối tới **IP:port của proxy**, không trực tiếp tới IP của trang web. Route lookup tới IP server có thể không liên quan. Nếu kết nối qua VPN, còn phải tách đường **bên trong tunnel** tới dịch vụ và đường **bên ngoài tunnel** tới VPN gateway.

## 2. Chuẩn bị ngữ cảnh trước khi chạy lệnh

Một phép chẩn đoán route đúng cần xác định ít nhất các trường sau:

| Dữ kiện | Ví dụ | Tại sao cần |
| --- | --- | --- |
| Nguồn thực hiện | `app-client-07`, interface `enp2s0`, IP `10.20.8.17` | Các host khác có route/policy khác. |
| Ngữ cảnh mạng | Linux host, namespace `default`, không VRF; có/không VPN và proxy | Route ở host chưa chắc là route của pod/container/process. |
| Đích của phiên lỗi | `api.example.com → 203.0.113.20` | Route quyết định theo **IP đích**, không chỉ hostname. |
| Giao thức và cổng | IPv4, TCP, nguồn `51842`, đích `443` | Firewall/NAT, ECMP và log thường xử lý theo 5-tuple. |
| Cửa sổ thời gian | `2026-12-08T09:42:17+07:00`–`09:42:25+07:00` | Ghép log các điểm đo; sự cố ngắt quãng có thể đã đổi tuyến. |
| Triệu chứng | TCP connect timeout, SYN retransmit, chưa có HTTP status | Phân biệt lỗi định tuyến với TLS/HTTP. |
| Phạm vi ảnh hưởng | Chỉ VPN A, hay cả site, subnet, thiết bị khác | Khoanh vùng nhánh nguồn/đường đích và mức khẩn cấp. |
| Điểm đo dự kiến | Client, gateway egress, router transit, server/LB | Một điểm capture không đủ chứng minh toàn đường. |
| Thay đổi gần đây | Route/ACL/VRF/VPN/BGP/OSPF/deploy và thời điểm | Đưa ra giả thuyết có thể kiểm chứng; chưa phải kết luận nhân quả. |

**Chú ý thời gian:** log các host có thể ở UTC hoặc giờ địa phương. Lưu timestamp ISO 8601 kèm offset và tình trạng đồng bộ đồng hồ; `2026-12-08T09:42:17+07:00` tương ứng `2026-12-08T02:42:17Z`. Đừng nối các sự kiện sai thứ tự khi máy có clock drift.

### 2.1. Không gộp IPv4 và IPv6

Một tên miền có thể trả A và AAAA. Hãy ghi IP family **đúng phiên lỗi**, ví dụ kết nối IPv6 `[2001:db8:100::20]:443` khác IPv4 `203.0.113.20:443`. Cùng một ứng dụng có thể chọn family khác giữa các lần do Happy Eyeballs, chính sách hệ điều hành và khả năng kết nối. Kết quả tra tuyến IPv4 tốt không loại trừ tuyến IPv6 lỗi.

## 3. Thu bằng chứng trên máy nguồn Linux

### Bước 1 — Ghi trạng thái địa chỉ, interface và route

```bash
date --iso-8601=seconds
ip -br link
ip -br -4 addr
ip -br -6 addr
ip -4 route show table main
ip -6 route show table main
ip rule show
```

Các lệnh này chỉ đọc. Kết hợp `ip route show table all` nếu có policy routing; một route trong bảng `main` chưa chắc được dùng khi rule chọn bảng khác.

Nếu bắt đầu từ FQDN:

```bash
getent ahosts api.example.com
```

`getent` phản ánh cơ chế phân giải tên mà hệ thống cung cấp (NSS/hosts/DNS/cache); ứng dụng có DNS client riêng hoặc proxy có thể có IP thực khác. Lấy địa chỉ từ **phiên kết nối đang lỗi**, không chỉ từ lệnh tra tên sau sự cố.

### Bước 2 — Tra tuyến cho đúng IP đích

```bash
ip -4 route get 203.0.113.20
```

Ví dụ rút gọn:

```text
203.0.113.20 via 10.20.8.254 dev enp2s0 src 10.20.8.17
    cache
```

Diễn giải:

- `via 10.20.8.254`: next hop được chọn tại thời điểm tra;
- `dev enp2s0`: interface đầu ra dự kiến;
- `src 10.20.8.17`: địa chỉ nguồn mà kernel đề xuất trong ngữ cảnh tra;
- `cache`: trường hiển thị có thể xuất hiện tùy kernel/iproute2, không dùng để khẳng định một route cache toàn cục tồn tại như các kernel cũ.

Nếu ứng dụng **đã bind địa chỉ nguồn** hoặc policy theo source, tra thêm:

```bash
ip -4 route get 203.0.113.20 from 10.20.8.17
ip -4 route show table all
ip rule show
```

Một số phiên bản `iproute2` có hỗ trợ ràng buộc protocol/cổng vào route lookup, nhưng đừng giả định mọi môi trường có cú pháp như nhau. Nếu policy dựa trên `fwmark`, UID, interface hoặc namespace, cần mô phỏng ngữ cảnh đó hoặc quan sát **flow thật**; một phép tra không chỉ rõ các điều kiện ấy có thể chọn đường khác ứng dụng.

Với IPv6:

```bash
ip -6 route get 2001:db8:100::20
ip -6 route show table all
```

Với container/netns/VRF, hãy thực hiện phép tra trong đúng ngữ cảnh mà ứng dụng chạy. Ví dụ *chỉ khi tồn tại namespace tương ứng*:

```bash
ip netns exec ns-app ip -4 route get 203.0.113.20
```

Đừng đọc `ip route get` ở host rồi mặc định nó đại diện cho pod Kubernetes hoặc container khác namespace. CNI, overlay, VRF và SNAT có thể làm kết quả sai lệch.

### Bước 3 — Ghi route cụ thể, metric và rule

Lưu mọi mục liên quan tới đích cùng với bảng chứa nó:

```bash
ip -4 route show table main
ip -4 route show table all
ip rule show
```

Để giải thích kết quả, chú ý:

1. **Longest-prefix match**: tuyến `203.0.113.0/24` cụ thể hơn default route `0.0.0.0/0` khi cùng quá trình tra bảng.
2. **Route metric**: thường so trong các lựa chọn tương đương theo quy tắc nền tảng; metric của default thấp không thắng route prefix cụ thể hơn.
3. **Policy routing**: rule có thể đưa flow sang bảng khác dựa vào source, mark, incoming interface hoặc ngữ cảnh process.
4. **Route type**: `blackhole`, `unreachable`, `prohibit` không phải tuyến chuyển tiếp bình thường.
5. **ECMP**: cùng route có thể có nhiều next hop; quyết định theo flow hash/cấu hình, không nhất thiết có một hop cố định cho mọi kết nối.

**RIB và FIB không phải một:** RIB là thông tin định tuyến/bảng route được hệ thống điều khiển duy trì; FIB là trạng thái chuyển tiếp thực được dùng để forward gói. Khi xử lý router/firewall, cần kiểm tra tuyến đã được lập trình xuống FIB/data plane chưa; chỉ đọc route từ control plane chưa đủ nếu có vấn đề lập trình phần cứng, adjacency hoặc next-hop resolution.

### Bước 4 — Quan sát socket và gói tin của ứng dụng

Tạo một phép thử nhỏ, tái hiện được, cùng FQDN/port và timeout:

```bash
date --iso-8601=seconds
curl --http1.1 -sS -o /dev/null \
  --connect-timeout 3 --max-time 10 \
  -w 'local=%{local_ip} remote=%{remote_ip} http=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Ghi cả **exit code** và thông báo lỗi. `http=000` khi TCP/TLS chưa hoàn tất không phải HTTP status từ server. `time_appconnect` là thời gian tích lũy đến khi TLS connect hoàn tất, không phải riêng thời lượng TLS. Nếu `curl` sử dụng proxy, `remote_ip` có thể là địa chỉ proxy; ghi cấu hình proxy trước khi suy đường tới origin.

Kiểm tra socket TCP (nếu còn tồn tại):

```bash
ss -ntp
```

Lệnh có thể không cho thấy một kết nối đã timeout hoặc kết thúc quá nhanh; kết quả socket là ảnh chụp tức thời. Nếu ứng dụng dùng QUIC/HTTP/3 (UDP/443), capture TCP/443 không phản ánh flow đó.

Bắt gói có giới hạn trên interface được dự đoán:

```bash
date --iso-8601=seconds
sudo tcpdump -i enp2s0 -nn -tttt -e -c 40 \
  'host 203.0.113.20 and tcp port 443'
```

Tùy hệ điều hành và link type, `-e` có thể hiển thị MAC nguồn/đích của frame, hỗ trợ xác định next hop **tại đoạn Ethernet được bắt**. Không thể đọc next hop L3 từ MAC khi capture ở interface tunnel hoặc pseudo-interface không có Ethernet header tương ứng. Ghi đúng interface, filter, timezone, thời điểm và quyền capture.

**Quan sát cần phân biệt:**

| Capture tại client | Ý nghĩa sơ bộ | Vẫn phải kiểm tra |
| --- | --- | --- |
| Không có SYN của phép thử | Có thể flow đi interface khác, IPv6, proxy, namespace khác, ứng dụng chưa gọi, filter sai. | Log app, route/source socket, interface và thời điểm. |
| SYN ra rồi SYN-ACK về, ACK hoàn tất | TCP handshake đã thành công ở lần đó. | TLS/HTTP hoặc lỗi phát sinh sau handshake. |
| SYN lặp, không thấy SYN-ACK | TCP chưa hoàn tất ở điểm đo; mất gói có thể trên chiều đi hoặc chiều về. | Capture tại gateway, firewall và server, rule/NAT/route ngược. |
| RST xuất hiện | Kết nối bị reset tại một điểm trên đường; có thể do server hoặc middlebox. | Nguồn phát RST, TTL, log và capture nhiều điểm. |
| ICMP unreachable có nguồn cụ thể | Thiết bị gửi ICMP báo một loại không tới được. | Type/code, policy, route/FIB tại thiết bị phát, sự kiện đồng thời. |

Không đưa PCAP thô chứa payload, cookie, token hoặc dữ liệu người dùng lên kênh công khai. Thu ít gói đủ trả lời câu hỏi và dùng kho lưu có phân quyền.

## 4. Dùng traceroute và MTR đúng giới hạn

### 4.1. Cơ chế quan sát hop

`traceroute` gửi các probe với TTL IPv4 hoặc Hop Limit IPv6 tăng dần. Router nơi TTL hết có thể trả ICMP Time Exceeded. Khi probe đến đích, kết quả phụ thuộc giao thức thăm dò (ICMP, UDP hoặc TCP), firewall và phản hồi của đích.

Một dòng `*` chỉ có nghĩa **không nhận được phản hồi cho probe trong giới hạn chờ**. Router có thể bỏ qua hoặc rate-limit ICMP do chính nó tạo, trong khi vẫn chuyển tiếp gói ứng dụng. Vì vậy:

- Một hop có `*` nhưng các hop sau hoặc đích vẫn trả lời **không chứng minh** mất kết nối tại hop đó.
- RTT cao ở hop trung gian mà các hop sau thấp và ổn định thường phản ánh cách router ưu tiên trả lời probe, không đủ để quy lỗi data plane.
- Traceroute có thể bị ECMP, MPLS, tunnel hoặc thay đổi chính sách định tuyến ảnh hưởng; một gói thăm dò không mô tả chính xác đường của tất cả lưu lượng.
- Kết quả chiều đi **không chứng minh** chiều về dùng cùng đường; asymmetric routing là chuyện có thể xảy ra.

### 4.2. Linux: ICMP, UDP và TCP probes

```bash
# Thăm dò mặc định (nhiều bản traceroute dùng UDP) với IP đích đã xác minh
traceroute -n 203.0.113.20

# Nếu phiên ứng dụng thực dùng TCP/443, thử probe TCP với port tương ứng
traceroute -n -T -p 443 203.0.113.20

# Công cụ tương đương nếu có
tracepath -n 203.0.113.20
```

Tùy distro, `traceroute`, `tracepath` hoặc quyền phát probe có thể không sẵn; ghi công cụ/version và trạng thái quyền. Probe TCP/443 giống **protocol/port đích** hơn phép UDP/ICMP thông thường, nhưng vẫn có thể có source port, TCP flags, IP options, pacing hoặc xử lý khác **flow ứng dụng**. Không diễn giải hai đường khác nhau là bằng chứng chắc chắn về router lỗi.

Ví dụ một trace:

```text
1   10.20.8.1       1.1 ms
2   10.90.0.1       3.5 ms
3   * * *
4   198.51.100.9   9.0 ms
5   203.0.113.20  10.4 ms
```

Ở đây probe tới đích **đã có phản hồi**, dù hop 3 không phản hồi. Không hợp lý khi kết luận “mạng đứt ở hop 3” chỉ dựa vào dòng này.

### 4.3. MTR dùng để theo dõi nhưng không được đọc sai

Ví dụ, trong môi trường được phép và có công cụ:

```bash
mtr -n -r -c 10 -T -P 443 203.0.113.20
```

`mtr` tổng hợp nhiều probe qua các hop. Các tỷ lệ loss ở hop giữa chỉ nói về phản hồi **từ hop đó**; có thể do router rate-limit ICMP. Nếu hop giữa báo loss 50% mà đích vẫn trả lời 100% các probe tương ứng, không được quy 50% packet loss cho traffic end-to-end.

Ghi cửa sổ thử, số probe, protocol, destination port, source/interface nếu đã ràng buộc được, và **mức loss/RTT tại đích**. Với tải hoặc sự cố production, không chạy MTR liên tục tần suất cao khi chưa được phép.

### 4.4. Windows: routing và hop probes

PowerShell:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
```

Command Prompt hoặc PowerShell:

```powershell
tracert -d 203.0.113.20
pathping -n 203.0.113.20
```

`tracert` truyền thống của Windows dùng ICMP Echo probes, không nhất thiết theo cùng chính sách với TCP/443. `pathping` có thể dùng nhiều ICMP probes; tỷ lệ loss ở router trung gian cũng có thể phản ánh giới hạn phản hồi control plane. `Test-NetConnection -Port 443` kiểm tra kết nối TCP, không xác thực TLS hay HTTP.

Với IPv6, xem bảng tuyến IPv6 và tra đúng IPv6 đích. Nếu ứng dụng đi qua proxy/VPN, các lệnh thăm dò trực tiếp có thể không theo cùng đường như ứng dụng.

## 5. Tái dựng đường của chính flow qua nhiều điểm đo

Khi dữ liệu client cho thấy SYN không nhận SYN-ACK, bước tiếp theo không phải đổi route ngay, mà là **xác minh gói xuất hiện ở đâu và dừng trước điểm nào**.

### 5.1. Ghép cùng một flow, không chỉ cùng IP

Bộ nhận dạng TCP ở một điểm đo thường là 5-tuple:

```text
(source IP, source port, destination IP, destination port, protocol)
(10.20.8.17, 51842, 203.0.113.20, 443, TCP)
```

Với NAT, tuple trước và sau NAT có thể **khác cả IP và cổng nguồn**. Đừng tìm `10.20.8.17:51842` nguyên xi trong log server Internet nếu egress đã SNAT. Cần ánh xạ NAT/connection tracking có timestamp và trạng thái phiên.

Có thể ghép thêm TCP sequence number/SYN option, trace ID hoặc log firewall tùy dữ liệu và quyền. Trong môi trường có load balancer/proxy, một yêu cầu ứng dụng có thể được thể hiện thành **hai TCP connection riêng**; lúc đó ghép theo request ID, upstream ID, thời điểm và log của proxy thay vì cho rằng cùng 5-tuple đi xuyên suốt.

### 5.2. Đối chiếu từng điểm theo cùng khoảng thời gian

| Điểm quan sát | Dữ liệu cần lấy | Câu hỏi quyết định |
| --- | --- | --- |
| Client NIC hoặc pod netns | `route get`, source socket, SYN, response, interface | Gói đã được tạo và ra đúng điểm đo chưa? |
| Gateway/egress phía vào | Packet capture hoặc flow log theo tuple trước NAT | Gateway có nhận đúng gói không? |
| Gateway/firewall phía ra | Route/FIB, next hop, ACL decision, NAT translation, packet capture | Gói có được cho phép và chuyển tiếp ra interface sau hay không? |
| Router transit liên quan | RIB/FIB, adjacency/ARP/ND, ECMP next hop, policy, interface error/drop | Next hop nào được data plane dùng, có drop/blackhole theo flow không? |
| LB/proxy đích | VIP listener, connection log, upstream target, request/trace ID | Traffic tới VIP rồi được đưa đi đâu? |
| Server/endpoint đích | Capture, socket listener, firewall host, TLS/HTTP log | SYN tới server không, server có gửi phản hồi? |
| Chiều trả về | Route/FIB, NAT state, capture của SYN-ACK hoặc UDP response | Phản hồi đã đi đâu và có quay về nguồn không? |

Các bước có thể cần nhóm khác truy cập. Mời **nhóm sở hữu điểm đo tiếp theo** kèm flow/timestamp rõ ràng, không chuyển ticket chỉ vì phán đoán “lỗi của network”.

### 5.3. Phân biệt mất chiều đi và chiều về

Giả sử tại client thấy SYN lặp, chưa có SYN-ACK. Hai kịch bản khác nhau:

```text
A. SYN chưa tới server
Client --SYN--> Gateway --?--> Transit --X--> Server

B. SYN tới server, SYN-ACK không quay về client
Client --SYN--> Gateway -------> Server
Client <--X--- Gateway <--?-- SYN-ACK
```

Chỉ capture phía client không phân biệt được A hay B. Cần đối chiếu trên gateway và tại đích (hoặc điểm gần đích), xem route chiều về/NAT state, ACL và thông tin ECMP. Nếu server nhận SYN và gửi SYN-ACK nhưng client không nhận, kiểm tra **đường trả về** trước khi đổ lỗi cho DNS, TLS hoặc ứng dụng.

### 5.4. RIB, FIB và thay đổi của giao thức định tuyến

Trên router, cần phân biệt:

- **RIB/control plane**: tuyến được chọn bởi static/OSPF/BGP hoặc policy; có thể đổi khi neighbor flap hoặc update đến.
- **FIB/data plane**: tuyến thực được cài vào phần cứng/forwarding engine; có thể gặp vấn đề lập trình, adjacency hoặc ECMP.
- **Neighbor/adjacency**: ARP/ND của next hop, tình trạng interface, VLAN/LAG, tunnel và trạng thái chính sách.
- **Telemetry thời gian**: route change/withdraw, BGP/OSPF neighbor event, FIB install failures, interface drops và counter delta trong lúc lỗi.

Lệnh cụ thể tùy hãng (Cisco/Juniper/Arista/HPE/Linux router), không nên suy từ một câu lệnh trên nền tảng khác. Chỉ đọc output của thiết bị được phép; không restart BGP, clear route, thay ACL hoặc tắt link để thử trước khi có baseline và phê duyệt.

## 6. Ví dụ điều tra: một route cụ thể dẫn tới next hop không chuyển tiếp

### 6.1. Bối cảnh giả định

Một máy khách `10.20.8.17` trong mạng VPN A gọi `203.0.113.20:443/TCP` lúc `2026-12-08T09:42:17+07:00` và bị timeout. Một client tại mạng văn phòng gọi được API cùng thời điểm. Đội trực nghi ngờ đường ra của VPN A nhưng chưa có bằng chứng xác định điểm mất gói.

Trên client, route ghi nhận:

```text
default via 10.20.8.1 dev enp2s0 metric 100
203.0.113.0/24 via 10.20.8.254 dev enp2s0 metric 50
```

`203.0.113.0/24` cụ thể hơn default, nên dự kiến gói tới `203.0.113.20` qua `10.20.8.254`. Chưa kết luận `.254` lỗi: cần chứng minh gói thực đi và được xử lý thế nào.

### 6.2. Chuỗi bằng chứng được thu

| Bước | Kết quả minh họa | Điều chứng minh / chưa chứng minh |
| --- | --- | --- |
| 1. `ip route get` trên client | `via 10.20.8.254 dev enp2s0 src 10.20.8.17` | Route lookup dự kiến dùng `.254`; chưa chứng minh gói đến gateway. |
| 2. Socket/capture tại client | SYN `10.20.8.17:51842 → 203.0.113.20:443` được phát lại, không có SYN-ACK tại client. | TCP connect chưa hoàn tất ở điểm này; chưa biết chiều nào lỗi. |
| 3. Capture tại interface vào `.254` | Thấy đúng SYN trong cùng cửa sổ. | Gateway `.254` nhận gói; loại trừ giả thuyết gói đã mất trước gateway. |
| 4. FIB/policy và capture interface ra `.254` | Nhánh chuyển tiếp cho prefix đích không hợp lệ và không thấy gói ra trên egress dự kiến. | Hỗ trợ mạnh giả thuyết vấn đề forwarding tại/ở ngay sau gateway; cần xác minh mọi đường egress có thể dùng và counter drop. |
| 5. Kiểm tra chính sách/route log tại `.254` | Ghi nhận một thay đổi tuyến gần lúc sự cố bắt đầu. | Có mối tương quan thời gian; phải đối chiếu cấu hình FIB/policy mới khẳng định nguyên nhân. |

**Kết luận hợp lệ ở thời điểm này:** có bằng chứng tuyến cụ thể đưa SYN tới next hop `.254`, và thiếu chứng cứ chuyển tiếp tiếp theo trên đường dự kiến; nhánh `.254` cần điều tra FIB/policy/drop. Không kết luận “đổi default route sang `.1` sẽ chắc chắn sửa hết” hoặc “server `203.0.113.20` hỏng”.

Nếu capture sau đó phát hiện gói thực đi ra interface khác do ECMP/policy, phải sửa giả thuyết. Nếu `.254` forward thành công nhưng server không thấy SYN, tiếp tục tìm ở hop sau. Nếu server thấy SYN và gửi SYN-ACK, điều tra chiều trở về.

### 6.3. Đề xuất thay đổi chỉ sau khi kiểm chứng

Một quyết định thay route hợp lệ nên dựa trên các bằng chứng:

1. Quy tắc route hiện tại, next hop và chính sách được mô tả rõ; đã xác nhận cấu hình này có thật ở thời điểm lỗi.
2. Capture/flow log ở hai phía gateway cho thấy chỗ gói không đi tiếp hoặc route/FIB không hợp lệ, và các giả thuyết chính khác đã được đánh giá.
3. Đã xác định đường thay thế `.1` hợp lệ **với đúng nguồn, đích, cổng và chiều trả về**; không chỉ dựa vào việc một mạng khác sử dụng `.1`.
4. Có quyền phê duyệt, phạm vi tác động, thời điểm, owner, kế hoạch rollback và phép đo trước/sau cùng flow.

**Chưa đến bước này thì chưa sửa routing table.** Mục đích bài không phải khuyến khích lệnh thêm/xóa tuyến, mà là chuẩn bị đủ bằng chứng để biết *có cần thay đổi hay không* và *đổi gì để giải quyết đúng nguyên nhân*.

## 7. Tránh suy luận sai từ traceroute và phép đo riêng lẻ

| Quan sát | Cách suy luận sai | Diễn giải đúng và phép đo bổ sung |
| --- | --- | --- |
| Traceroute dừng ở hop 4, các hop sau `*`. | “Hop 4 đang chặn ứng dụng.” | Có thể các router/đích không phản hồi probe; so TCP/443 thật, probe giao thức khác, capture hoặc flow log. |
| MTR báo 70% loss tại hop giữa, đích không loss. | “70% gói bị drop trên đường.” | Router có thể rate-limit phản hồi ICMP của chính nó; chưa thấy end-to-end loss tương ứng. |
| `ip route get` trả `dev eth0`. | “Gói chắc đã qua firewall.” | Lookup chỉ cho tuyến dự kiến; kiểm tra interface/source socket, capture và firewall flow log. |
| TCP traceroute khác UDP traceroute. | “Route thay đổi hỗn loạn.” | ECMP hoặc policy có thể phân loại theo protocol/cổng/flow; cần đo cùng 5-tuple hoặc telemetry tương ứng. |
| Capture client thấy SYN nhưng không có SYN-ACK. | “Firewall chiều đi chặn.” | Có thể mất chiều đi hoặc chiều về; cần quan sát gateway và server. |
| Server log thấy IP nguồn khác IP client. | “Client giả mạo IP.” | NAT hoặc proxy hợp lệ có thể đổi IP/cổng; tra NAT mapping và proxy logs. |
| Route trên host tốt, pod Kubernetes vẫn lỗi. | “Không phải routing.” | Pod có namespace/CNI/NAT/route riêng; tra đúng nguồn và điểm egress. |
| Ping gateway tốt, HTTPS timeout. | “Route ra Internet tốt.” | Ping chỉ kiểm tra ICMP ở một chặng/thời điểm; chưa xác nhận TCP/443, TLS, HTTP hoặc path xa. |
| Cùng FQDN nhưng lần trước IPv4 tốt, lần sau IPv6 lỗi. | “Lỗi không liên quan routing.” | IPv4/IPv6 có bảng tuyến và policy riêng; ghi remote IP và family của từng phiên. |
| Route thay đổi đúng lúc lỗi xảy ra. | “Thay đổi route chắc chắn gây lỗi.” | Tương quan thời gian là manh mối; đối chiếu FIB, packet path và phép thử đối chứng. |

### Các yếu tố cần ghi trong môi trường phức tạp

- **ECMP**: next hop có thể được chọn theo flow hash; đổi source port của traceroute có thể tạo đường khác. Giữ flow được xác minh khi so sánh.
- **Bất đối xứng**: chiều trả về có thể khác chiều đi; trace từ client tới server không phản ánh đường SYN-ACK.
- **NAT và proxy**: flow trước/sau thiết bị có các tuple khác, hoặc hai kết nối TCP tách rời.
- **VRF và network namespace**: bảng route phụ thuộc môi trường chạy; quan sát sai namespace có thể gây kết luận sai.
- **Tunnel/MPLS/overlay**: các hop vật lý bên trong tunnel có thể không hiện rõ trong traceroute.
- **Control-plane policing**: router có thể không trả lời ICMP nhưng forwarding vẫn bình thường.
- **Địa chỉ đích động**: DNS, CDN, load balancer và IP family có thể khiến mỗi lần thử đi tuyến khác.
- **Counter reset/đồng hồ lệch**: log và số đếm không đồng nhất thời gian sẽ làm sai timeline; ghi uptime, timezone và delta thay vì chỉ tổng số.

## 8. Cửa kiểm soát trước khi chỉnh route, ACL hoặc VPN

Trước khi mở thay đổi, hãy lập **change gate** gồm:

| Câu hỏi | Bằng chứng phải có |
| --- | --- |
| **Triệu chứng gì và đang ảnh hưởng ai?** | Thời điểm, phạm vi, tỷ lệ lỗi, dịch vụ và mức độ khẩn cấp. |
| **Flow nào thật sự lỗi?** | Nguồn/đích, 5-tuple trước/sau NAT nếu áp dụng, IP family, namespace và request ID khi có. |
| **Tuyến hiện tại là gì?** | Route lookup trên nguồn; FIB/ACL/NAT thực tại router/firewall liên quan. |
| **Gói dừng ở đâu, hoặc điều gì còn chưa biết?** | Capture/log tại ít nhất hai điểm phù hợp hoặc ghi rõ giới hạn quan sát. |
| **Giả thuyết thay đổi là gì?** | Dự đoán đo được: đổi một tham số thì flow nào sẽ đổi đường và chỉ số nào phải cải thiện? |
| **Có giả thuyết khác cần loại trừ?** | DNS, IP family, TCP listener, firewall chiều về, proxy, TLS và HTTP. |
| **Ai có quyền và ai chịu trách nhiệm?** | Owner/approval, phạm vi VLAN/VRF/route table, nguy cơ ảnh hưởng dịch vụ khác. |
| **Cách rollback và kiểm chứng?** | Trạng thái/cấu hình ban đầu được lưu, bước phục hồi, mốc giám sát và tiêu chí dừng. |

Nếu mức ảnh hưởng nghiêm trọng, kích hoạt điều phối incident theo quy trình mà **không chờ** xác định đầy đủ nguyên nhân; tuy nhiên không vì khẩn cấp mà bỏ việc ghi bằng chứng tối thiểu và người chịu trách nhiệm cho thay đổi rủi ro.

### 8.1. Phép kiểm chứng sau thay đổi

Khi đã có thay đổi được duyệt:

1. Ghi baseline của **cùng flow** và các flow liên quan trước thay đổi.
2. Chỉ đổi một yếu tố trong phạm vi được phê duyệt; ghi timestamp, người thực hiện và trạng thái FIB/route sau đó.
3. Lặp phép thử với cùng nguồn/đích/protocol/port và công cụ; kiểm tra source, next hop, packet capture, NAT mapping và ứng dụng.
4. Xác minh **chiều trả về** và những luồng không định thay đổi; không chỉ xem `ip route get` có khác.
5. Theo dõi lỗi, latency và tác động phụ trong cửa sổ phù hợp; nếu vi phạm tiêu chí dừng, rollback theo phương án đã phê duyệt.
6. Cập nhật ticket bằng bằng chứng trước/sau, điều chưa chắc và phần việc tiếp theo.

Một `curl` thành công từ laptop người vận hành không thay thế bằng chứng khôi phục của **nhóm người dùng/luồng ban đầu bị ảnh hưởng**. Nếu sửa tuyến nhưng HTTP vẫn 503, cần tiếp tục phân tích gateway/backend thay vì tiếp tục chỉnh mạng vô hạn.

## 9. Mẫu biên bản bằng chứng định tuyến

Mẫu YAML là **dữ liệu giả định** để hướng dẫn cách ghi nhận, không phải báo cáo hiện trường có thật:

```yaml
incident_id: NET-20261208-061
title: "TCP timeout tới API từ VPN A"
status: "investigating"
impact: "Một nhóm client VPN A; nguồn văn phòng truy cập được"
observed_window:
  start: "2026-12-08T09:42:17+07:00"
  end: "2026-12-08T09:42:25+07:00"
  clock_sync: "đang xác minh"
flow_before_nat:
  source_host: "app-client-07"
  namespace: "host"
  source_ip: "10.20.8.17"
  source_port: 51842
  destination_fqdn: "api.example.com"
  destination_ip: "203.0.113.20"
  destination_port: 443
  protocol: "TCP"
  ip_family: "IPv4"
route_lookup:
  command: "ip -4 route get 203.0.113.20"
  output_interface: "enp2s0"
  selected_source_ip: "10.20.8.17"
  next_hop: "10.20.8.254"
  matching_prefix: "203.0.113.0/24"
  policy_rules_checked: "đã thu output trong ticket"
capture_client:
  point: "enp2s0"
  observation: "SYN retransmit; không thấy SYN-ACK ở client"
capture_gateway:
  ingress: "Thấy SYN đúng tuple và timestamp"
  egress: "Chưa xác minh mọi nhánh egress"
  nat_mapping: "chưa xác minh"
routing_device:
  device: "gateway-254"
  fib_status: "đang đối chiếu với route và ACL"
  route_change_history: "có thay đổi gần đây; chưa kết luận nhân quả"
probe_evidence:
  tool: "traceroute TCP/443"
  scope: "probe path; không coi như path thực của mọi flow"
what_is_proven:
  - "Client route lookup chọn 10.20.8.254 qua enp2s0"
  - "SYN từ client tới IP đích đã đến interface vào gateway"
what_is_unproven:
  - "Chưa xác định nơi gói bị loại bỏ hoặc đường trả về"
  - "Chưa loại trừ nhánh egress khác, NAT và ACL"
proposed_next_observation: >-
  Đối chiếu RIB/FIB, ACL, NAT và capture các cổng ra có thể dùng trên
  gateway trong cùng cửa sổ; kiểm tra server nhận SYN và phản hồi không.
changes_made: "Không"
decision_to_change: "Chưa đủ bằng chứng để thay route"
owner: "đội routing/egress phối hợp ứng dụng"
```

Để bàn giao, đính kèm output lệnh **nguyên nghĩa**, tên thiết bị, interface, timestamp, điểm capture, log có quyền truy cập, request ID và phân biệt “đã quan sát” với “giả thuyết”. Nếu người nhận cần dữ liệu NAT, chỉ định cụ thể tuple trước NAT, khoảng thời gian và điểm cần tra. Không đưa PCAP hoặc log nhạy cảm lên kênh rộng.

## 10. Bài tập vận dụng và đáp án định hướng

### Bài A — Traceroute có dấu sao nhưng ứng dụng tốt

**Đề bài:** `traceroute` từ client tới `203.0.113.20` hiển thị hop 3 là `* * *`, hop 4 và đích có phản hồi. Đồng thời 20/20 lần `curl` tới HTTPS thành công, không có TCP retransmission bất thường.

**Đáp án định hướng:** Không có căn cứ để kết luận đường đứt tại hop 3. Router ở hop đó có thể không trả lời ICMP/TTL-expired hoặc bị rate-limit. Chưa có lý do chỉnh route; lưu kết quả và tiếp tục giám sát nếu có triệu chứng khác.

### Bài B — TCP timeout chỉ từ một mạng

**Đề bài:** Client VPN A bị TCP connect timeout; client văn phòng thành công. Trên VPN A, `ip route get` chọn gateway `.254`; capture tại client chỉ thấy SYN lặp.

**Yêu cầu:** Nêu tối thiểu bốn chứng cứ tiếp theo trước khi sửa route.

**Đáp án định hướng:** Đối chiếu flow theo 5-tuple và timestamp tại interface vào/ra gateway `.254`; kiểm tra FIB/adjacency, ACL/NAT và interface counter; xác minh SYN có tới LB/server và SYN-ACK có quay lại không; so IP đích, family, route, proxy/VPN giữa hai nguồn; kiểm tra thay đổi tuyến/ACL gần thời điểm lỗi. Capture một phía chưa phân biệt mất chiều đi và chiều về.

### Bài C — MTR báo packet loss giữa tuyến

**Đề bài:** MTR TCP/443 báo 60% loss ở hop thứ tư, nhưng đích trả 100% probe thành công và ứng dụng không có lỗi.

**Đáp án định hướng:** Không diễn giải 60% thành mất gói ứng dụng tại hop 4. Có thể thiết bị giới hạn trả ICMP hoặc xử lý probe ưu tiên thấp. Chỉ khi loss tại đích/capture/metric ứng dụng tương ứng mới điều tra nghi vấn data plane và đối chiếu thêm thiết bị trung gian.

### Bài D — Route trên host khác đường ứng dụng trong pod

**Đề bài:** `ip route get` trên node Kubernetes chọn `eth0`, nhưng traffic pod đi qua overlay và NAT egress. Người trực định sửa default route của node.

**Đáp án định hướng:** Chưa đủ cơ sở. Thu route trong network namespace/pod, CNI rules, policy, tunnel/overlay, IP trước/sau SNAT và capture tại điểm egress. Sửa default route của node có thể ảnh hưởng nhiều workload nhưng không giải quyết đúng flow.

### Bài E — Server thấy SYN nhưng client không nhận SYN-ACK

**Đề bài:** Capture tại server cho thấy SYN từ egress NAT IP và server đã phát SYN-ACK. Capture tại client chỉ thấy SYN retransmit. Điều này chứng minh gì và cần kiểm tra gì?

**Đáp án định hướng:** SYN đã tới server và server có phát phản hồi tại điểm capture; vấn đề có thể nằm trên đường trả về, NAT state, ACL, ECMP bất đối xứng hoặc đoạn kết nối về client. Cần ghép tuple trước/sau NAT và kiểm tra capture/flow logs chiều trả về tại firewall/gateway, không thay route chiều đi theo phỏng đoán.

## Checklist trước khi kết luận lỗi route

1. Đã xác định **nguồn, đích IP thực, protocol/cổng, IP family và timestamp của phiên lỗi** chưa?
2. Route lookup có được thực hiện từ đúng host/netns/VRF và với điều kiện source phù hợp không?
3. Đã đọc prefix, metric, policy rules, next hop và FIB chứ không chỉ default route chưa?
4. Probe `traceroute`/MTR có dùng giao thức/đích phù hợp, và đã ghi nhận giới hạn ECMP/ICMP chưa?
5. Có capture hoặc flow log của chính 5-tuple ở **ít nhất hai điểm liên quan** nếu cần xác định vị trí mất gói không?
6. Đã xác minh chiều trả về, NAT mapping, proxy/VPN và lựa chọn IPv4/IPv6 chưa?
7. Có giả thuyết khác ở TCP listener, TLS, HTTP, DNS hoặc backend chưa được loại trừ không?
8. Bằng chứng có timestamp, point-of-capture, quyền truy cập và phần “chưa xác minh” rõ ràng không?
9. Nếu cần sửa, đã có owner, phê duyệt, phạm vi, rollback và phép đo trước/sau chưa?
10. Sau kiểm chứng, người dùng bị ảnh hưởng đã được xác nhận phục hồi, thay vì chỉ thấy route thay đổi hay chưa?

## Ghi nhớ

**Đừng sửa bảng định tuyến chỉ vì traceroute có dấu sao hoặc TCP timeout tại một máy.** Trước hết, xác định flow thực, tra tuyến đúng ngữ cảnh, phân biệt RIB/FIB với probe, rồi ghép gói và log qua các điểm đo cùng thời gian để xác định nơi cần kiểm tra tiếp. Đường chiều về, NAT, proxy, VPN, ECMP và IPv4/IPv6 có thể làm kết quả không như dự đoán. Một thay đổi mạng chỉ nên xảy ra khi **giả thuyết được hỗ trợ bằng chứng, tác động được kiểm soát và có cách kiểm chứng/khôi phục**.
