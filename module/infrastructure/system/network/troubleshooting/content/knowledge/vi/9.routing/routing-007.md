# Nhận diện tác động của ECMP khi chỉ một số luồng gặp lỗi

Một ứng dụng nội bộ đôi khi truy cập được, đôi khi `TCP connection timed out`. Đáng chú ý, hai máy cùng VLAN, cùng truy cập một IP đích và cổng 443, nhưng máy A hoạt động còn máy B liên tục thất bại. Hoặc cùng một máy, kết nối mới này thành công trong khi kết nối mới khác bị treo. Không thể khẳng định “mạng chập chờn” chỉ từ triệu chứng ấy. Một giả thuyết cần kiểm tra là **ECMP (Equal-Cost Multi-Path)**: thiết bị định tuyến có nhiều next-hop cùng chi phí và chọn một đường cho từng luồng theo thuật toán phân phối. Nếu chỉ một nhánh có vấn đề, những luồng được ánh xạ tới nhánh đó có thể gặp lỗi còn các luồng khác vẫn hoạt động.

Bài thuộc chương **Định tuyến** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn cách xác định triệu chứng và phạm vi ảnh hưởng, dùng đo đạc, route/FIB, packet capture, firewall/NAT log để khoanh vùng sự cố qua IP/routing, TCP, TLS, HTTP và DNS khi liên quan; thay đổi cấu hình chỉ sau khi có bằng chứng. Tất cả địa chỉ, thiết bị và đầu ra trong bài là **dữ liệu giả lập để học tập**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích ECMP, next-hop, FIB, vai trò hash và khác biệt giữa phân phối **theo luồng** với phân phối **theo gói**.
2. Nêu cách một nhóm luồng được hash sang nhánh tốt, nhóm khác sang nhánh lỗi dù cả hai dùng cùng địa chỉ đích.
3. Nhận diện giới hạn của `ping`, `traceroute`, `mtr`, kiểm tra TCP/443 và thử lại nhiều lần.
4. Thu thập đủ đặc trưng luồng (5-tuple), thời điểm, bảng định tuyến/forwarding, trạng thái next-hop và bằng chứng tại các nhánh.
5. Phân biệt lỗi nhánh ECMP với ACL/NAT, MTU/PMTUD, đường về bất đối xứng, load balancer và lỗi backend.
6. Đề xuất phép thử đối chứng có thể lặp lại và chứng minh ứng dụng đã phục hồi sau thay đổi.

## 2. ECMP hoạt động như thế nào?

### 2.1. Một đích, nhiều next-hop cùng chi phí

Thiết bị định tuyến thông thường tra cứu đích theo **longest-prefix match**, sau đó chọn forwarding entry trong FIB (Forwarding Information Base). Khi có nhiều đường tới **cùng prefix** với chi phí/tính ưu tiên tương đương được cài vào FIB, thiết bị có thể triển khai **ECMP** để phân phối lưu lượng giữa nhiều next-hop. Số đường được chọn, trọng số, hash và khả năng phát hiện lỗi phụ thuộc router, hệ điều hành mạng, line card, ASIC, protocol và cấu hình.

```text
                  ECMP tới 10.50.0.0/24
                      ┌─────────────┐
Client 10.10.20.25 ──►│ Router R1   │
                      │ FIB: 2 NH   │
                      └──────┬──────┘
                             │
                  ┌──────────┴───────────┐
                  │                      │
            Nhánh A: R2-A          Nhánh B: R2-B
             192.0.2.2             192.0.2.6
                  │                      │
                  └──────────┬───────────┘
                             ▼
                     VIP 10.50.0.20:443
```

Nếu nhánh A có ACL chặn TCP/443 hoặc lỗi đường về, chỉ các luồng được chọn vào nhánh A có thể thất bại. Nhánh B vẫn chuyển tiếp tốt, nên việc “có một kết nối HTTPS thành công” không loại trừ lỗi ở nhánh A.

**Quan trọng:** ECMP là khả năng sử dụng nhiều **đường định tuyến có cost tương đương**. Nó không có nghĩa mọi router tự động tạo ECMP; cũng không có nghĩa tất cả đường có năng lực giống nhau, được dùng 50/50 trong một mẫu nhỏ hoặc có chất lượng như nhau. Một số hệ thống triển khai UCMP (unequal-cost multipath), ECMP với trọng số hoặc cơ chế resilient hashing: cần xem cấu hình thiết bị thật.

### 2.2. Hash theo luồng và 5-tuple

Nhiều thiết bị chọn next-hop thông qua một giá trị hash của các trường trong gói. Một mô hình phổ biến là **5-tuple**:

| Trường | Ví dụ | Tác động có thể có |
|---|---|---|
| IP nguồn | `10.10.20.25` | Hai máy nguồn khác nhau có thể vào hai nhánh |
| IP đích | `10.50.0.20` | Đích khác có thể đổi nhánh, ngay cả khi cùng máy nguồn |
| Giao thức IP | `TCP` (số 6), `UDP` (số 17) | Ping ICMP và TCP/443 có thể không cùng nhánh |
| Cổng nguồn | `55001` | Hai TCP connection mới có thể được hash khác nhau |
| Cổng đích | `443` | TCP/443 và TCP/8443 có thể chọn nhánh khác |

Đây là **mô hình khái niệm**. Không phải router nào cũng hash đủ 5 trường: có thiết bị dùng IP nguồn/đích, địa chỉ MAC, VLAN, nhãn MPLS, inner/outer header của tunnel hoặc các trường khác; ECMP seed có thể khác nhau ở từng router/thiết bị. Các hash thường được triển khai để giữ **các gói của một flow** trên cùng đường, hạn chế packet reordering.

**Ví dụ giả lập:**

```text
TCP 10.10.20.25:55001 -> 10.50.0.20:443  => hash nhánh A (lỗi)
TCP 10.10.20.25:55002 -> 10.50.0.20:443  => hash nhánh B (tốt)
TCP 10.10.20.26:55001 -> 10.50.0.20:443  => hash nhánh B (tốt)
ICMP Echo 10.10.20.25 -> 10.50.0.20      => có thể đi nhánh B
```

Bảng mô phỏng này **không phải cách tính hash thực tế**. Không thể nhìn cổng `55001` rồi tự xác định chắc chắn đi nhánh nào nếu chưa có thông tin FIB/hash/counters của hệ thống. Cổng nguồn có thể được **NAT thay đổi** trước vị trí ECMP, làm hash downstream khác với 5-tuple quan sát ở client.

### 2.3. Per-flow, per-packet và flowlet

| Kiểu phân phối | Nguyên tắc | Hệ quả khi chẩn đoán |
|---|---|---|
| **Per-flow / per-connection** (phổ biến) | Cùng flow được giữ trên một next-hop theo hash | Một TCP connection có thể lỗi ổn định; connection mới dùng source port khác có thể tốt |
| **Per-packet** | Các packet của cùng flow có thể được chia nhiều next-hop | Có thể tạo reordering và khó suy “flow X thuộc nhánh A”; không mặc định là chế độ mạng đang dùng |
| **Flowlet/adaptive** (một số hệ thống) | Chuyển nhóm packet theo khoảng ngắt hoặc tải | Cùng flow có thể đổi nhánh theo thời gian; cần telemetry/cấu hình riêng |
| **Resilient hashing** | Giảm số flow bị chuyển next-hop khi membership thay đổi | Không loại trừ nhánh lỗi; giúp giảm xáo trộn trong một số tình huống thay đường |

Cơ chế cụ thể có thể thay đổi sau khi router reboot, đổi số next-hop, thay FIB hoặc khi thiết bị tái cân bằng. Đừng quy tắc hóa rằng **cùng 5-tuple sẽ mãi mãi đi cùng đường** trên mọi thiết bị và mọi thời điểm.

### 2.4. ECMP khác LACP và load balancer ứng dụng ra sao?

- **ECMP** chọn đường ở tầng IP/forwarding giữa các next-hop định tuyến.
- **LACP/port-channel** gộp các liên kết Ethernet thành nhóm logic. Chính LAG cũng có thể hash theo flow, nên triệu chứng “một số luồng lỗi” **có thể do member LAG hỏng**, không phải ECMP.
- **Load balancer L4/L7** chọn backend hoặc proxy dựa trên kết nối, cookie, hostname, HTTP request... Một backend lỗi cũng khiến một tỷ lệ kết nối thất bại dù ECMP hoàn toàn bình thường.
- **NAT/stateful firewall** có thể phân biệt luồng theo trạng thái kết nối; lưu lượng đến và về qua những thiết bị stateful khác nhau có thể bị drop dù route tồn tại.

Vì thế cần xác định **vị trí lần đầu hai luồng tốt/lỗi đi khác nhau** trước khi khẳng định lỗi thuộc ECMP.

## 3. Các triệu chứng gợi ý nhánh ECMP có vấn đề

| Hiện tượng đã đo | Vì sao nghĩ tới ECMP? | Còn cần loại trừ gì? |
|---|---|---|
| Cùng IP/port đích, một nhóm client luôn tốt, nhóm khác luôn timeout | Hash khác theo IP nguồn | Policy theo mạng nguồn, ACL, NAT, proxy, DNS khác |
| Cùng client, một số TCP connection mới thành công, số khác không | Source port mới có thể thay hash | Backend pool, ephemeral port/NAT, firewall state, server limit |
| Ping IP đích tốt nhưng TCP/443 thất bại chọn lọc | ICMP và TCP có thể hash khác hoặc chịu policy khác | Chặn ICMP/TCP, chính sách port, TLS/app |
| Traceroute các lần cho nhánh trung gian khác nhau | Có nhiều đường hoặc probe thay đổi hash | Load balancing theo probe, ECMP không hiện rõ, ICMP response policy |
| Lỗi bắt đầu sau khi thêm ECMP next-hop/đổi routing | Membership/hash có thể thay | ACL route mới, interface/MTU, thay đổi backend cùng lúc |
| Một số flow có SYN retransmission, số khác đủ handshake | Có thể nhánh làm mất SYN hoặc SYN-ACK | Stateful firewall, route về, listener, NAT |
| Kết nối bắt tay được nhưng truyền payload lớn kẹt theo nhóm | Nhánh có PMTU hoặc congestion khác | PMTUD, TCP MSS, TLS/app timeout, backend tải |
| Chỉ HTTP/3/QUIC lỗi, HTTP/2 trên TCP tốt | UDP và TCP có thể đi/được xử lý khác | Firewall UDP/443, QUIC migration, NAT timeout |

**Triệu chứng gợi ý chưa phải kết luận.** Mức ảnh hưởng thực tế còn tùy traffic mix, hash input, số nhánh và chính sách ở các hop. Không dùng “khoảng một nửa request bị lỗi” để khẳng định router có chính xác hai next-hop.

### 3.1. Flow và request không luôn là một

Một kết nối TCP có thể chở **nhiều HTTP request** nhờ keep-alive, HTTP/2 multiplexing hoặc kết nối lâu dài. Nếu toàn bộ các request trên cùng một TCP connection đều tốt, còn khi ứng dụng mở connection mới thì thất bại, sự khác biệt ECMP theo 5-tuple là một giả thuyết hợp lý.

Ngược lại, nếu **một HTTP request trên một TCP connection đang chạy bình thường** trả `503` trong khi request trước trả `200`, không nên mặc định ECMP chọn lại nhánh cho từng request. Cần xem backend, proxy, app và việc kết nối thực sự có bị mở lại hay không.

## 4. Chốt phạm vi và nhận dạng flow trước khi thử

Ghi lại tối thiểu:

1. **Triệu chứng và thời gian:** timeout ở bước DNS, TCP connect, TLS handshake, HTTP, hay dữ liệu tải về? Có tần suất và khung giờ cụ thể không?
2. **Nguồn/đích thực tế:** IP nguồn, IP đích, IPv4/IPv6, client interface/VPN/proxy, cùng FQDN có trả nhiều IP không?
3. **5-tuple của luồng:** protocol, địa chỉ/cổng nguồn và đích, timestamp bắt đầu, trạng thái handshake; với NAT cần cả 5-tuple **trước/sau NAT** nếu có.
4. **Điểm so sánh:** một flow thành công và một flow thất bại có cùng dịch vụ/IP đích, khoảng thời gian gần nhau và điều kiện tương tự.
5. **Topo:** router nào có nhiều next-hop, uplink/port-channel/firewall/VRF nào giữa nguồn và đích, route chiều về ra sao.
6. **Thay đổi gần đây:** thêm/xóa next-hop, bật ECMP, cập nhật ACL/NAT, đổi MTU, thay thành viên LAG, chuyển backend, nâng cấp router.

Không sử dụng chỉ số “lỗi 30%” nếu chưa biết số mẫu, mẫu chọn, số kết nối khác nhau và mối liên hệ giữa connection với request. Một thử nghiệm lặp lại 100 request trên **một** HTTP/2 connection có thể thực chất chỉ kiểm tra **một hash flow**.

### 4.1. Mẫu bảng nhật ký có thể đối chiếu

| Thời điểm | Nguồn:port | Đích:port | Giao thức | Kết quả TCP/TLS/HTTP | Next-hop được xác nhận |
|---|---|---|---|---|---|
| 09:10:01 | `10.10.20.25:55001` | `10.50.0.20:443` | TCP | SYN timeout | R2-A theo forwarding telemetry |
| 09:10:05 | `10.10.20.25:55002` | `10.50.0.20:443` | TCP | TCP + TLS + HTTP 200 | R2-B theo forwarding telemetry |
| 09:10:12 | `10.10.20.26:55003` | `10.50.0.20:443` | TCP | HTTP 200 | R2-B theo forwarding telemetry |

**Cảnh báo:** cột next-hop trong bảng là **giả định đã được xác nhận bởi thiết bị/điểm capture**, không được tự điền dựa vào ping hoặc cổng nguồn. Khi chưa biết đường chọn, ghi “chưa xác định” để tránh dùng suy đoán làm bằng chứng.

## 5. Chọn phép thử đúng với flow cần kiểm tra

### 5.1. DNS, route và giao thức phải được cố định

Trước hết kiểm tra hostname có thật sự đến cùng IP:

**Linux:**

```bash
getent ahosts app.internal.test
ip -br addr
ip -4 route
ip -4 rule show
ip -4 route get 10.50.0.20
```

**Windows PowerShell:**

```powershell
Resolve-DnsName -Name app.internal.test -Type A
Resolve-DnsName -Name app.internal.test -Type AAAA
Get-NetIPConfiguration
route print
Test-NetConnection -ComputerName 10.50.0.20 -Port 443 -InformationLevel Detailed
```

Kết quả `ip route get` trên máy khách chỉ cho biết **tuyến mà máy khách dự định dùng và next-hop gần nhất**, không cho thấy router trung gian R1 sẽ phân phối ECMP tới R2-A hay R2-B. Nếu mạng dùng proxy/VPN, đường đi thực tế có thể không bắt đầu từ interface/đích như dự tính.

Dùng IP đích cố định để tránh CDN/load balancing theo DNS che giả thuyết. Nếu kiểm HTTPS với IP riêng nhưng vẫn cần đúng hostname cho **SNI, chứng chỉ và HTTP Host**, có thể sử dụng `curl --resolve` ở nơi được phép.

### 5.2. Thử nhiều kết nối TCP mới có kiểm soát

Trên Linux, ví dụ dùng curl có sẵn và đúng IP đích; cần kiểm tra không có proxy làm thay đường:

```bash
# Mỗi dòng chạy trong một tiến trình curl mới, dùng cùng IP, hostname, protocol và port đích
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health

curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health
```

Mỗi tiến trình thường mở một connection mới, nhưng **source port do OS/NAT chọn có thể khác**; cần dùng capture/log để biết nó là gì. Nếu curl kết nối qua proxy, `--resolve` không nhất thiết ép IP ở tuyến client→proxy; kiểm tra biến môi trường và chính sách `NO_PROXY`/proxy trước khi diễn giải.

Trong **lab có quyền**, có thể chủ động đặt source port cụ thể để tạo các 5-tuple khác nhau:

```bash
curl -4 -v --connect-timeout 4 --max-time 15 \
  --local-port 55001 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health

curl -4 -v --connect-timeout 4 --max-time 15 \
  --local-port 55002 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health
```

`--local-port` có thể gặp port đã sử dụng hoặc TIME_WAIT; hai phép thử **không bảo đảm** đi hai nhánh khác nhau vì hash phụ thuộc thiết bị. NAT có thể đổi source port, proxy có thể tạo connection riêng và một số thiết bị hash theo IP mà bỏ qua port. Không dùng lệnh này để tạo tải lớn hoặc ép hành vi trên hệ thống sản xuất.

**Windows:** `curl.exe` cũng hỗ trợ `--local-port` tùy phiên bản; `Test-NetConnection` là phép thử TCP thuận tiện nhưng **không cho phép tùy chọn source port theo cách tương tự**. Khi cần xác định port thật, lấy từ packet capture/log hoặc socket table trong thời điểm kết nối đang tồn tại.

### 5.3. Tách các mốc TCP, TLS, HTTP

```bash
curl -4 -sS -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  --resolve app.internal.test:443:10.50.0.20 \
  -w 'remote=%{remote_ip} local=%{local_ip} sport=%{local_port} code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://app.internal.test/health
```

Biến `%{local_port}` và một số format field cần phiên bản curl phù hợp. Các giá trị thời gian trên là **mốc tích lũy từ khi phép thử bắt đầu**, không phải các giai đoạn độc lập. `time_connect` có giá trị thì TCP đến endpoint đã hoàn thành; `time_appconnect` và mã HTTP giúp phân biệt TLS và xử lý ứng dụng. Nếu flow lỗi ở TCP SYN, chưa cần đi sửa chứng chỉ hay HTTP backend dựa trên giả thuyết thuần túy.

### 5.4. Đo từ đúng client và từ điểm đối chứng

Nếu một máy lỗi, một máy tốt, hãy ghi:

- IP nguồn thực, VLAN/VRF, subnet, policy route, NAT và VPN của mỗi máy.
- IP đích **giống hệt** và cổng/giao thức giống hệt.
- Lần thử có mở connection mới không? Dùng HTTP/2 keep-alive hay pooling?
- Timestamp đủ chính xác; cùng cửa sổ để tránh thay đổi định tuyến/tải ở thời điểm khác.
- Loại failure: SYN timeout, RST, TLS error, HTTP 403/502/503/504, tải payload lớn bị treo.

Không kết luận ECMP chỉ vì máy A và B khác kết quả: ACL theo subnet hoặc địa chỉ, DNS split-horizon và policy theo người dùng có thể giải thích tốt hơn.

## 6. Traceroute và MTR: rất hữu ích nhưng có thể đánh lừa

### 6.1. Vì sao traceroute có thể hiện ra nhiều nhánh?

Trên nhiều Linux, `traceroute` mặc định gửi UDP probe với **cổng đích thay đổi** theo TTL và thứ tự probe. Nếu ECMP hash dựa vào cổng, các probe của **cùng một lệnh** có thể theo những nhánh khác nhau. Kết quả in ra theo hop có thể ghép nhiều đường thực thành một đường tưởng tượng, kể cả hiển thị các router không nằm nối tiếp nhau trên một packet.

```text
Probe TTL 1: chọn nhánh A --> trả lời router A1
Probe TTL 2: chọn nhánh B --> trả lời router B2
Probe TTL 3: chọn nhánh A --> trả lời router A3

Hiển thị A1 -> B2 -> A3 không chứng minh đó là một tuyến liên tục!
```

Đối với ICMP, traceroute kiểu ICMP/Windows `tracert` cũng có thể bị hash dựa trên các trường/identifier khác nhau hoặc bị chính sách ICMP chi phối. Một dòng `* * *` nghĩa là không nhận phản hồi phù hợp trong timeout; router có thể rate-limit ICMP Time Exceeded, không nhất thiết đã drop lưu lượng ứng dụng.

### 6.2. Các lệnh truy vết tham khảo

**Linux (triển khai traceroute phổ biến):**

```bash
# UDP traceroute mặc định, không reverse DNS
traceroute -n -q 3 -w 2 -m 20 10.50.0.20

# ICMP Echo probe
traceroute -I -n -q 2 -w 2 10.50.0.20

# TCP SYN probe tới đúng cổng HTTPS, nếu bản traceroute có hỗ trợ
traceroute -T -p 443 -n -q 2 -w 2 10.50.0.20

# Theo dõi theo thời gian, nếu có mtr và được phép
mtr -n 10.50.0.20
```

**Windows:**

```powershell
# Windows tracert mặc định sử dụng ICMP Echo
tracert -d -h 20 -w 1500 10.50.0.20
```

Cú pháp, quyền và chế độ hỗ trợ khác nhau theo phiên bản/tool. `mtr` nhiều hệ thống dùng ICMP mặc định và hiển thị loss/RTT của phản hồi router; **loss ở hop trung gian nhưng đích không mất** thường phản ánh ICMP rate limiting/control-plane hơn là mất dữ liệu transit.

### 6.3. Paris traceroute và giữ các trường hash

Những công cụ như **Paris traceroute** được thiết kế để kiểm soát các trường ảnh hưởng đến lựa chọn ECMP, nhờ đó dễ đo một đường nhất quán hơn ở mạng dùng per-flow load balancing. Điều này giúp tránh một số đường “giả” do traceroute thay đổi UDP destination port.

Tuy nhiên công cụ cũng **không bảo đảm** mô phỏng chính xác 5-tuple của ứng dụng: router có thể hash dựa trên trường khác, NAT/tunnel sửa header, dòng gói thật dùng TCP/UDP port khác, hoặc network state thay đổi. Nếu hệ thống không có Paris traceroute, đừng tự cài lên production chỉ để suy đường đi; ưu tiên công cụ và telemetry được cấp quyền.

### 6.4. Giới hạn lớn nhất của traceroute

Traceroute cho biết **router nào đã phản hồi probe với TTL/Hop Limit tương ứng**. Nó không cho biết chắc:

- Mọi TCP/443 của ứng dụng đi đúng con đường được hiển thị.
- Một router có `*` là nơi mọi packet bị mất.
- RTT đến hop N là độ trễ của riêng **liên kết trước hop N**.
- Đường chiều về giống đường chiều đi.
- Router in ra là thiết bị có lỗi; địa chỉ phản hồi có thể là interface khác.

Nên dùng traceroute để **đặt giả thuyết về nhánh**, sau đó xác nhận bằng FIB/forwarding counters, firewall log và capture đúng lưu lượng.

## 7. Kiểm tra bảng định tuyến và FIB tại router

### 7.1. Đọc route trên Linux router (khi có quyền)

```bash
# Bảng route và chính sách của namespace/VRF đang dùng
ip -4 route show
ip -4 rule show
ip -4 route get 10.50.0.20
ip nexthop show

# Xem bộ đếm interface, lỗi và neighbor của next-hop
ip -s link
ip neigh show
```

Ví dụ cú pháp route ECMP minh họa trên Linux:

```text
10.50.0.0/24
  nexthop via 192.0.2.2 dev eth1 weight 1
  nexthop via 192.0.2.6 dev eth2 weight 1
```

**Không lấy bảng route làm bằng chứng mọi next-hop đang thực sự chuyển packet tốt.** Linux routing policy/VRF/network namespace có thể làm đường chọn khác theo nguồn/mark; FIB offload hoặc phần cứng có thể có hành vi riêng. `ip route get` với một địa chỉ đích có thể trả một đường cụ thể, nhưng cũng không mô tả tất cả hash inputs/flow hoặc trạng thái thiết bị tiếp theo. Một số phiên bản `iproute2` hỗ trợ các tùy chọn chọn mẫu `ipproto`, `sport`, `dport` khi tra `route get`; cần đọc help phiên bản trước khi dùng, và kết quả chỉ đúng tại thiết bị/namespace đó.

### 7.2. Trên thiết bị router/switch chuyên dụng

Cú pháp Cisco IOS/IOS-XE thường có những lệnh đọc như:

```text
show ip route 10.50.0.20
show ip cef 10.50.0.20
show interfaces
show logging
```

Một số nền tảng còn hỗ trợ lệnh tra cứu CEF/forwarding theo cặp địa chỉ nguồn/đích hoặc theo 5-tuple, ví dụ các biến thể của `show ip cef exact-route`. **Không tự suy rằng lệnh tra theo cặp IP đã xét cổng/giao thức**; độ chi tiết tùy platform và ASIC. Với Junos, EOS, NX-OS, FRR hoặc thiết bị SDN, dùng lệnh đọc route/FIB, next-hop group, ECMP hashing/flow selection và interface statistics tương đương theo tài liệu của thiết bị đang quản trị.

Quan trọng hơn việc nhớ cú pháp là thu đủ:

1. Prefix đích và **các next-hop thực sự được cài trong forwarding plane** tại thời điểm lỗi.
2. Trạng thái link, BFD/keepalive, adjacency/ARP-ND và độ sẵn sàng của từng nhánh.
3. Thuật toán/fields dùng để hash, số nhánh và thay đổi membership gần đây nếu telemetry có.
4. Counters/ACL drop, interface errors, queue discards, policer và NAT/conntrack ở mỗi nhánh.
5. VRF/policy route/tunnel và route chiều về của luồng.

Nếu có nhiều router ECMP liên tiếp, một flow có thể trải qua **nhiều phép chọn nhánh**. Hash tại R1 không chứng minh lựa chọn tại R3; phải xác định điểm rẽ thực trong hạ tầng đang dùng.


## 8. Packet capture và log: xác định nhánh đầu tiên làm mất dữ liệu

### 8.1. Chỉ bắt gói trên đúng luồng được phép kiểm tra

Giả sử một kết nối TCP được xác nhận là:

```text
Client:  10.10.20.25:55001
Server:  10.50.0.20:443
Proto:   TCP
Time:    09:10:01.123 GMT+7
Status:  SYN retransmission; no SYN-ACK at client
```

Trên máy nguồn Linux, khi có quyền:

```bash
# Ghi nhận đúng IP và cổng của kết nối giả lập
sudo tcpdump -ni eth0 -tttt \
  'tcp and src host 10.10.20.25 and src port 55001 and dst host 10.50.0.20 and dst port 443'

# Để thấy cả hai chiều TCP, dùng điều kiện host/port đối xứng hơn
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.10.20.25 and host 10.50.0.20 and port 443'
```

Bộ lọc thứ hai giữ các gói đúng cặp IP và có cổng 443 ở một đầu; nên thu hẹp theo `tcp.stream` trong Wireshark hoặc các port sau khi đã biết 5-tuple thực. Tại switch/router hoặc firewall, dùng mirror/SPAN, packet capture của thiết bị hay flow telemetry nếu được phép.

**Không phát tán payload chứa thông tin nhạy cảm**. Trong nhiều sự cố ECMP, header 5-tuple, TCP flags, timestamp và số gói đã đủ để phân biệt nhánh; payload HTTPS/TLS là dữ liệu đã mã hóa và không nên cố thu thêm khi không cần thiết.

### 8.2. Chọn các điểm quan sát theo chặng

```text
Client      R1              Nhánh A R2-A           Server/VIP
  |          |                |                        |
  | SYN -----|--------------->| ----- X ?               |
  |          |                |                        |
  |          |----- Nhánh B R2-B --------------------->|
  |          |                  <----- SYN-ACK --------|
```

Đặt mục tiêu trả lời **ba câu hỏi**:

1. **R1 nhận được SYN của flow lỗi không?** Nếu không, lỗi có thể nằm giữa client và R1, route khác, policy phía nguồn hoặc vị trí capture sai.
2. **R1 forward SYN sang nhánh A hay B?** Dùng egress counter/flow telemetry/capture ở interface nhánh, có xét NAT/tunnel và thời điểm chính xác.
3. **SYN có đến đích và SYN-ACK có về?** Nếu SYN đến server nhưng SYN-ACK không đến client, điều tra chiều về, firewall state, NAT hoặc policy; không quy toàn bộ vấn đề cho đường đi chiều đi.

Khi có **asymmetric routing**, SYN có thể đi nhánh A và SYN-ACK quay nhánh B. Điều này có thể hoàn toàn hợp lệ trong mạng định tuyến IP đơn giản, nhưng **stateful firewall** hoặc thiết bị NAT không chia sẻ trạng thái có thể bỏ gói hồi đáp. Đường bất đối xứng không tự động là lỗi; nguyên nhân cần chứng minh là **policy/state/NAT thực tế làm mất gói**.

### 8.3. Phân biệt “không thấy gói” với “gói bị drop”

Không nhìn thấy SYN trên một capture có nhiều khả năng: flow đi interface khác, traffic đã bị NAT/encapsulation, packet capture sai điểm, SPAN không đầy đủ, ASIC/offload, filter sai hoặc cửa sổ thời gian lệch. Muốn kết luận một chặng làm rơi gói, cần ghép bằng chứng vào/ra ở hai phía và log/counter phù hợp.

Ví dụ:

| Nguồn bằng chứng | Quan sát cùng flow và thời điểm | Suy luận có điều kiện |
|---|---|---|
| Client capture | SYN lặp lại, không SYN-ACK | Client chưa nhận phản hồi TCP |
| R1 ingress | Nhận SYN flow lỗi | Đường client→R1 đang chuyển gói |
| R1 egress nhánh A | Phát SYN ra A | R1 chọn nhánh A |
| Firewall A log | `deny tcp src 10.10.20.25:55001 dst 10.50.0.20:443` | Có policy deny khớp flow, cần xác nhận đúng rule/action |
| R2-B log của flow tốt | Connection allowed, handshake thành công | Nhánh B có kết quả đối chứng |
| Server capture | Không thấy SYN của flow lỗi | Phù hợp giả thuyết flow bị chặn trước server, nếu capture đúng |

Khi log firewall A chứng minh drop, không cần suy từ một dấu `*` của traceroute. Tuy nhiên địa chỉ/cổng ở firewall có thể khác phía client vì NAT; đối chiếu translation/session ID và flow direction. Các bản ghi đôi khi tổng hợp theo counter, có độ trễ và không chứa cổng nguồn; mức chắc chắn phải tương ứng bằng chứng thực tế.

## 9. Case study A: hai nhánh ECMP, một nhánh chặn TCP/443

**Bối cảnh giả lập:** Nhóm nhân viên từ `10.10.20.0/24` truy cập HTTPS `app.internal.test` có VIP `10.50.0.20`. Router R1 có hai next-hop ECMP tới prefix `10.50.0.0/24`. Người dùng báo có kết nối tới được, có kết nối TCP timeout. DNS, IP đích và cổng đều đã được cố định.

### Bước 1 — Thu kết quả đủ để nhận ra khác biệt giữa các flow

Giả sử trong một đợt thử kết nối riêng biệt, log TCP cho biết:

| Flow | Đích | Kết quả | Lưu ý |
|---|---|---|---|
| `10.10.20.25:55001` → `10.50.0.20:443` | TCP | SYN timeout | Không nhận SYN-ACK |
| `10.10.20.25:55002` → `10.50.0.20:443` | TCP | HTTP 200 | TLS và đường dẫn health thành công |
| `10.10.20.25:55003` → `10.50.0.20:443` | TCP | SYN timeout | Connection mới |
| `10.10.20.25:55004` → `10.50.0.20:443` | TCP | HTTP 200 | Connection mới |

Không kết luận các port lẻ đi nhánh A hay cổng chẵn đi nhánh B: chỉ là **mẫu quan sát giả lập**. Cần hỏi router/telemetry xác nhận **next-hop thực của từng flow**.

### Bước 2 — Kiểm route và FIB tại R1

Ví dụ đọc router cho thấy hai next-hop có cost tương đương, cùng được cài trong FIB:

```text
Prefix 10.50.0.0/24
  next-hop 192.0.2.2, interface Eth1 -> R2-A
  next-hop 192.0.2.6, interface Eth2 -> R2-B
  ECMP members: 2, both forwarding
```

“Both forwarding” chỉ nói **đường được router cài và sử dụng**, chưa xác nhận R2-A xử lý TCP/443 tốt. Log theo flow tại R1 giả lập cho thấy port `55001/55003` đi R2-A và `55002/55004` đi R2-B. Từ đó giả thuyết **nhánh A có vấn đề** được hỗ trợ.

### Bước 3 — Đối chiếu packet và policy tại nhánh A

Capture R1 egress A thấy SYN của flow lỗi; firewall A ghi:

```text
09:10:01.126 policy=deny src=10.10.20.25:55001 dst=10.50.0.20:443 proto=tcp
09:10:07.141 policy=deny src=10.10.20.25:55003 dst=10.50.0.20:443 proto=tcp
```

Capture server không thấy SYN cho flow lỗi, trong khi nhánh B có handshake và HTTP 200. Trên cơ sở này có thể kết luận **một policy deny trên nhánh A khớp với luồng lỗi**. Muốn kết luận **nguyên nhân gốc** cần kiểm thêm mục đích policy, zone/interface, thứ tự rule, thay đổi gần đây và lý do R2-B có chính sách khác.

### Bước 4 — Đề xuất sửa đúng phạm vi và xác minh

Chủ sở hữu firewall xác nhận đây là **sai lệch cấu hình** so với chính sách được phê duyệt, sau đó điều chỉnh rule cần thiết theo quy trình. Không mở rộng `allow any-any` hoặc xóa ECMP để làm lỗi “biến mất”: đó không phải bằng chứng sửa đúng nguyên nhân và có thể thay đổi an ninh/độ sẵn sàng.

Sau thay đổi, đo lại **các kết nối mới qua từng ECMP next-hop đã xác nhận** và các nhóm client; kiểm TCP handshake, TLS, HTTP body, log deny và counter. Nếu chỉ chạy một yêu cầu HTTPS thành công rồi đóng ca, nhánh còn lỗi vẫn có thể chưa được thử tới.

**Giới hạn kết luận:** trường hợp này chứng minh lỗi luồng chọn lọc liên quan tới một nhánh ECMP, nhưng lỗi thực nằm ở policy trên nhánh A; ECMP chỉ làm khác biệt biểu hiện giữa các flow.

## 10. Case study B: ECMP bất đối xứng qua firewall stateful

**Bối cảnh giả lập:** Hệ thống có hai firewall `FW-A`, `FW-B` làm next-hop ECMP của router, nhưng trạng thái session **không được chia sẻ** hoặc cấu hình yêu cầu đối xứng. SYN từ client đi qua FW-A tới server; route chiều về được hash qua FW-B.

```text
Client 10.10.20.25
     | SYN
     v
   R1 -- ECMP --> FW-A -- SYN --> Server
                     |
               state TCP trên FW-A

Server -- SYN-ACK --> FW-B -- drop? --> R1 --> Client
                       không có state cho SYN
```

Nếu FW-B có chính sách drop gói `SYN-ACK` không thuộc session đã biết, client sẽ retransmit SYN dù server đã phản hồi. Đây là mô hình minh họa; firewall HA có thể đồng bộ state hoặc hỗ trợ flow bất đối xứng tùy hệ thống, nên **không mặc định cứ ECMP qua firewall là lỗi**.

### Cách chứng minh

1. Capture phía client cho thấy SYN, không thấy SYN-ACK.
2. Capture server thấy SYN và gửi SYN-ACK.
3. Capture/log FW-A cho thấy đã nhận SYN chiều đi và tạo state.
4. Capture/log FW-B thấy SYN-ACK chiều về và drop với lý do state không tồn tại, nếu telemetry hỗ trợ.
5. Bảng route/FIB hai chiều giải thích vì sao luồng đi và về gặp hai firewall khác nhau.

Phép khắc phục tùy kiến trúc: tối ưu routing/policy để đảm bảo stateful path phù hợp, dùng HA/state synchronization được thiết kế đúng hoặc kiến trúc khác được chấp thuận. Không chỉ bật “allow established” bằng một rule mơ hồ khi chưa hiểu session/NAT/security model.

### NAT còn có thể làm lệch hash

SNAT/DNAT hoặc tunnel có thể thay đổi IP nguồn/đích, cổng nguồn/đích và tuyến được chọn. Thu **bản đồ translation** (original tuple ↔ translated tuple), xác định ECMP nằm **trước hay sau NAT**, rồi mới so hash/packet ở hai nhánh. Nếu IP/cổng đổi, lọc capture theo tuple ban đầu ở downstream có thể không thấy gói dù nó đang đi bình thường.

## 11. Case study C: chỉ flow tải lớn bị kẹt do PMTU ở một nhánh

**Bối cảnh giả lập:** Hai next-hop đều bắt tay TCP/443 tốt. Một số connection tải tệp lớn hoặc gửi payload HTTP lớn bị treo; request `/health` nhỏ luôn thành công. Nhánh A đi qua tunnel có PMTU hữu hiệu thấp hơn nhánh B.

### Cơ chế có thể xảy ra

Gói IP lớn hơn PMTU có thể bị drop khi **IPv4 cấm phân mảnh (DF)** hoặc ở IPv6 khi router không phân mảnh gói. Cơ chế Path MTU Discovery cần thông báo ICMP thích hợp (IPv4 `Fragmentation Needed`, IPv6 `Packet Too Big`) hoặc các cách dò khác. Nếu các thông báo bị lọc, ứng dụng có thể gửi lại segment/gói lớn rồi chờ timeout. Một số thiết bị có MSS clamping hoặc PLPMTUD tùy stack; kết quả cần đo thực tế.

**Triệu chứng gợi ý, chưa phải kết luận:** TCP SYN/SYN-ACK đi được, TLS ClientHello hoặc dữ liệu lớn bị chậm/treo ở một nhánh, trong khi flow cùng đích hash qua nhánh còn lại hoạt động. Phân biệt lỗi MTU với backend xử lý dữ liệu lớn chậm hoặc network congestion.

### Phép thử và dữ liệu bổ sung

```bash
# Linux, khảo sát đường IP; tracepath có thể không theo cùng ECMP hash của app
tracepath -n 10.50.0.20

# Probe IPv4 kích thước có DF trong lab phù hợp; 1472 + 8 ICMP + 20 IP = 1500
ping -4 -c 3 -M do -s 1472 10.50.0.20
ping -4 -c 3 -M do -s 1372 10.50.0.20
```

**Không dùng thành công/thất bại của ping làm xác nhận PMTU cho TCP flow**: ping là ICMP, hash có thể khác TCP/443; header IP options/tunnel và chính sách ICMP làm thay đổi phép thử. Cần xem TCP MSS, chiều packet, retransmission, ICMP phản hồi và packet capture **trên nhánh A và B**, cùng phép thử payload ứng dụng thật. Nếu chỉ nhánh A có MTU thấp, giải pháp có thể ở tunnel/PMTUD/MSS được cấu hình theo thiết kế, không phải giảm MTU tất cả máy tùy ý.

## 12. Phân biệt lỗi ECMP với các hiện tượng tương tự

| Tình huống | Vì sao có thể giống ECMP? | Bằng chứng phân biệt |
|---|---|---|
| **LAG member lỗi** | Hash theo flow gửi một số kết nối vào link member lỗi | Xem port-channel/member status, member errors, traffic counters; ECMP FIB có thể chỉ có một next-hop |
| **Load balancer có backend lỗi** | Một số connection được chọn vào backend A | LB session/target logs, health checks và backend capture; đường router có thể giống nhau |
| **DNS nhiều A/AAAA** | Client chọn IP đích khác nhau | Chốt IP đích, họ IPv4/IPv6, resolver/cache trước khi so |
| **ACL theo nguồn/port** | Một số client hay port bị chặn | Firewall rule, zone, policy logs; không cần có nhiều next-hop |
| **NAT port exhaustion / conntrack limit** | Connection mới thất bại không đều | NAT allocation/state counters, session table, lỗi theo thời gian/tải |
| **Congestion trên một link** | Flow đi nhánh đó RTT cao/loss | Interface queue/drop, tải link, RTT/packet retransmission theo nhánh |
| **Bất đối xứng qua stateful firewall** | SYN/SYN-ACK đi hai nhánh | Capture hai chiều, state table và deny log |
| **Routing policy/VRF khác** | Nguồn khác nhận đường đi khác | Source-based rules, VRF, policy route/mark, FIB từng context |
| **HTTP keep-alive và connection pooling** | Request lúc tốt lúc lỗi | Ghi TCP connection ID/5-tuple và backend request ID; số HTTP request không bằng số flow |
| **Lỗi TLS/HTTP ứng dụng** | Một số request/host/backend thất bại | TCP handshake đã hoàn tất, TLS alert hoặc mã HTTP, app/proxy log |

Vì có nhiều cơ chế tạo ra triệu chứng giống nhau, **bằng chứng quyết định** là quan sát cả đường lựa chọn trong FIB và packet/flow đi qua nhánh lỗi. Không chỉ dựa trên độ phân tán lỗi trong thống kê.

## 13. Một sơ đồ chẩn đoán thực dụng

```mermaid
flowchart TD
    A["Một số client/connection lỗi, số khác tốt"] --> B["Chốt DNS, IP đích, protocol, thời gian, có proxy/VPN/NAT?"]
    B --> C["Thu 5-tuple và so một flow tốt với một flow lỗi"]
    C --> D{"Lỗi ở TCP connect hay sau đó?"}
    D -->|"TCP SYN không đủ handshake"| E["Capture SYN và SYN-ACK hai chiều, kiểm ACL/NAT"]
    D -->|"TCP tốt; TLS/HTTP lỗi"| F["Xem TLS/proxy/backend và payload, vẫn so flow nếu cần"]
    E --> G["Tại router liên quan: có ECMP trong FIB?"]
    F --> G
    G --> H{"Flow tốt và lỗi có đi next-hop khác nhau?"}
    H -->|"Chưa rõ"| I["Đo FIB/hash/counter/capture tại điểm rẽ và nhánh"]
    H -->|"Có"| J["Đối chiếu firewall, MTU, uplink, route về ở từng nhánh"]
    H -->|"Không"| K["Kiểm policy/host/backend/common-path và ứng dụng"]
    I --> J
    J --> L["Xác nhận nguyên nhân với log hai phía và đối chứng"]
    K --> L
    L --> M["Sửa đúng phạm vi theo quy trình, thử nhiều flow và nghiệp vụ"]
```

Trong thực tế, mỗi bước phải ghi **quan sát, giả thuyết, phép thử để phân biệt, kết quả**. Mọi phép thử trên mạng thật tuân thủ quyền truy cập và giới hạn lưu lượng; tránh đo quá nhiều kết nối khiến sự cố nặng thêm.

## 14. Các bẫy suy luận cần tránh

1. **“Có hai next-hop thì chắc chắn đúng 50% connection đi mỗi nhánh.”** Hash có thể lệch, trọng số khác nhau, mẫu nhỏ, flow key lặp hoặc tài nguyên không đều.
2. **“Ping đích thành công nên cả hai ECMP path đều tốt.”** Ping ICMP thường chỉ lấy một hash/method; TCP/443 có thể đi nhánh khác.
3. **“Traceroute chỉ ra router X có dấu sao, X đang drop app.”** ICMP Time Exceeded có thể bị rate limit hoặc đi đường về khác; loại probe khác ứng dụng.
4. **“Nhiều HTTP request thành công chứng minh nhiều ECMP flow tốt.”** HTTP/2 hoặc keep-alive có thể giữ cùng TCP connection.
5. **“Đổi source port chắc chắn đổi nhánh.”** Router có thể bỏ qua port trong hash, NAT đổi port hoặc nhiều giá trị khác vẫn rơi cùng bucket.
6. **“ECMP luôn là lỗi khi các luồng khác kết quả.”** Thường nguyên nhân là policy, lỗi đường truyền, MTU hoặc thiết bị trên một nhánh; ECMP chỉ quyết định traffic nào tiếp xúc với lỗi.
7. **“Rút một nhánh ECMP ra khỏi FIB là chẩn đoán đủ.”** Thay route có thể ảnh hưởng traffic khác và che nguyên nhân; cần kết quả read-only trước và quy trình change.
8. **“Đường đi và về phải giống nhau.”** IP routing có thể bất đối xứng hợp lệ; chỉ khi stateful policy/NAT hoặc logic khác không hỗ trợ thì mới gây lỗi.
9. **“Không thấy packet tại capture phía đích nghĩa là nó đã bị drop ở router gần nhất.”** Capture có thể sai interface/filter, tunnel/NAT thay header, hoặc bị offload.
10. **“IP route có ECMP nên ASIC đang chia như bảng route in ra.”** Forwarding hardware, nexthop group, BFD/adjacency và policy có thể khác control plane; cần xác nhận FIB/telemetry.
11. **“Một path tốt lúc sáng sẽ mãi tốt sau thay đổi.”** Hash seed, next-hop membership, route policy, NAT mapping và tải có thể thay đổi theo thời gian.
12. **“HTTP 503 chắc chắn do ECMP.”** HTTP status gợi ý một thành phần ứng dụng/proxy đã phản hồi; cần log backend và request ID để phân biệt lỗi dịch vụ.

## 15. Bài luyện tập kèm lời giải

**Bài A.** Cùng client/đích/port 443, connection dùng port nguồn 55001 timeout, port 55002 nhận HTTP 200. Có đủ bằng chứng kết luận ECMP hash theo source port không?

*Gợi ý:* Chưa. Cần biết 5-tuple thực tế sau NAT và forwarding selection trên router; thử nhiều flow có kiểm soát, loại proxy/LB, so FIB/capture. Cổng khác nhau có thể chỉ là tương quan.

**Bài B.** Traceroute UDP hiển thị R2-A ở TTL 4, R3-B ở TTL 5. Có chắc R2-A nối trực tiếp R3-B không?

*Gợi ý:* Không. UDP probe thường đổi destination port/flow hash giữa TTL, nên mỗi dòng có thể thuộc nhánh khác nhau. Dùng trace giữ flow fields như Paris traceroute khi phù hợp, đối chiếu sơ đồ/FIB và packet capture.

**Bài C.** Firewall FW-A nhận SYN, server nhận SYN và gửi SYN-ACK, nhưng FW-B drop SYN-ACK vì không có session. Đâu là vấn đề và có bắt buộc tắt ECMP không?

*Gợi ý:* Đây là bất đối xứng qua stateful firewall không chia sẻ state/phù hợp chính sách; cần thiết kế routing/state sync/NAT đúng, không mặc định phải tắt ECMP.

**Bài D.** `/health` trả 200 ổn định nhưng upload 20 MB bị treo với các flow đi nhánh tunnel A. Bạn kiểm tra gì?

*Gợi ý:* PMTU, TCP MSS, DF/ICMP Fragmentation Needed hoặc IPv6 Packet Too Big, retransmission, capture và traffic tải lớn trên cả hai nhánh. Ping nhỏ không đủ.

**Bài E.** R1 chỉ có một next-hop tới server, nhưng hai đường vật lý trong port-channel; một số flow timeout. Có thể là ECMP không?

*Gợi ý:* Có thể là member LAG lỗi, không phải ECMP L3 tại R1. Xem hash/counters từng thành viên và forwarding telemetry.

**Bài F.** Ping tốt, TCP/443 SYN timeout, nhưng TCP/80 kết nối được; cả hai đi một IP. Có khẳng định port 443 đi ECMP nhánh lỗi không?

*Gợi ý:* Chưa. Hash có thể phân biệt destination port, nhưng ACL/firewall port 443 và listener cũng là giả thuyết. Xem policy/log và next-hop thực theo từng flow.

**Bài G.** Router có hai next-hop, firewall A deny một số flow. Sau khi đổi rule, một curl thành công. Đủ đóng sự cố?

*Gợi ý:* Chưa. Phải kiểm các flow được xác nhận hash qua cả A và B, TCP/TLS/HTTP, nhóm nguồn, log deny/counter, tải thực tế và hồi quy ứng dụng.

**Bài H.** Hai flow cùng 5-tuple theo góc nhìn client nhưng qua R1 lại có tuyến khác. Có phải router bị lỗi hash?

*Gợi ý:* Không nhất thiết. Phân biệt thời điểm (đổi FIB/nhánh), NAT/tunnel, VRF/mark, packet headers sau translation, flowlet/adaptive và telemetry. Cùng tuple **ở máy khách** không bảo đảm tuple giống ở router.

## 16. Mẫu báo cáo sự cố ECMP

| Trường | Ví dụ mô phỏng |
|---|---|
| Ticket / thời điểm | INC-ECMP-007, 09:10 GMT+7, ngày kiểm tra |
| Tác động | Một số TCP connection tới `app.internal.test:443` timeout |
| Nguồn và đích đã chốt | `10.10.20.25` → `10.50.0.20:443`, TCP/IPv4 |
| Đối chứng | Source port 55001/55003 lỗi, 55002/55004 tốt (đã đo) |
| DNS/proxy/NAT | DNS trả IP đích đã chốt; proxy không dùng; NAT cần xác nhận theo path |
| Router/ECMP FIB | R1 có next-hop `192.0.2.2` và `192.0.2.6` |
| Flow→nhánh đã xác nhận | Flow lỗi qua R2-A, flow tốt qua R2-B |
| Packet capture | Client SYN retransmit; R1 egress A có SYN; server không thấy SYN lỗi |
| Log xác nhận | Firewall A deny đúng 5-tuple/time, R2-B policy allow |
| Nguyên nhân được chứng minh | Policy deny sai trên nhánh A theo thiết kế đã xác nhận |
| Điều chưa biết | Tác động ngoài cổng 443, cơ chế drift cấu hình |
| Hành động và xác minh | Rule được duyệt; thử cả hai nhánh, TCP/TLS/HTTP, kiểm log và hồi quy |

### Checklist hoàn tất

- [ ] Có triệu chứng cụ thể, thời điểm, quy mô, protocol và loại failure.
- [ ] Chốt **IP đích/IPv4-IPv6**, hostname, VPN/proxy và DNS; biết connection có mới không.
- [ ] Thu đủ **5-tuple thực tế** cho ít nhất một flow tốt và một flow lỗi, trước/sau NAT khi có.
- [ ] Kiểm route/FIB tại đúng router, VRF và thời điểm, xác định ECMP members.
- [ ] Phân biệt hash theo flow/packet/flowlet và LAG/LB nếu liên quan; không giả định phân bố 50/50.
- [ ] Xem traceroute như manh mối, ghi rõ probe/giao thức/cổng và giới hạn đường hiển thị.
- [ ] Xác nhận **flow→next-hop bằng telemetry/counters/capture**, không tự suy từ source port.
- [ ] Ghép capture chiều đi/chiều về, trạng thái firewall/NAT, interface errors, drop và route trả lời.
- [ ] Kiểm PMTU/MSS khi lỗi chỉ ở payload lớn; phân biệt lỗi TCP với TLS/HTTP/backend.
- [ ] Có phép đối chứng cùng điều kiện, mô tả giả thuyết còn mở và phép thử tiếp theo.
- [ ] Nếu thay đổi đã được duyệt, thử **các flow được ánh xạ qua từng nhánh** và nghiệp vụ thực; kiểm ảnh hưởng với các nguồn khác.

**Thông điệp cốt lõi:** ECMP giải thích vì sao **cùng một dịch vụ có thể chỉ lỗi trên một số luồng**: mỗi flow được chọn next-hop theo cơ chế forwarding cụ thể. Để biết ECMP có liên quan trực tiếp hay không, phải chứng minh nhánh mà từng flow thực sự đi qua, tìm **điểm đầu tiên làm mất hoặc thay đổi lưu lượng** và đối chiếu các trạng thái TCP, TLS, HTTP. Tách được sự lựa chọn đường đi khỏi nguyên nhân gây lỗi trên đường đó là chìa khóa chẩn đoán chính xác.
