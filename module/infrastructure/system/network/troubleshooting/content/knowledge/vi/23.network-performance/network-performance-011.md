# So sánh đường nội bộ, liên vùng và Internet bằng điều kiện đo nhất quán

Một doanh nghiệp có dịch vụ đặt tại mạng nội bộ, một trung tâm dữ liệu ở vùng khác và một endpoint truy cập qua Internet. Đội vận hành đo được RTT của mạng nội bộ là 1 ms, liên vùng là 38 ms, Internet là 85 ms, rồi kết luận: “Internet có vấn đề vì chậm gấp 85 lần LAN”. Kết luận ấy **không có cơ sở** nếu chưa nói rõ **đang đo thứ gì, từ đâu đến đâu, ở thời điểm nào và bằng phương pháp nào**. Đường Internet thường xa hơn, nhiều hop và nhiều nhà mạng hơn; RTT cao hơn **không tự chứng minh một sự cố**. Ngược lại, một đường liên vùng với RTT trung bình ổn định vẫn có thể gây timeout nếu mất gói thành từng đợt, có đỉnh p99 lớn hoặc băng thông bị giới hạn theo chiều upload.

Bài thuộc chương **Hiệu năng mạng** của module `NETWORK_TROUBLESHOOTING`. Chúng ta thiết kế phép đo có thể lặp lại để so sánh **LAN/nội bộ, liên vùng (inter-region/inter-site) và Internet**, đồng thời dùng kết quả để khoanh vùng DNS, IP, route, TCP, TLS và HTTP. Mục tiêu là nhận diện **chênh lệch vốn có của mỗi đường** và **suy giảm bất thường so với baseline hợp lệ**, thay vì điều chỉnh MTU, firewall, route hoặc timeout chỉ dựa trên một lệnh `ping`.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Định nghĩa đúng phạm vi **đường nội bộ, đường liên vùng và đường Internet**, kể cả khi chúng đi qua VPN, cloud backbone, private circuit, CDN hoặc proxy.
- Lập ma trận so sánh có kiểm soát: **nguồn đo, đích đo, họ địa chỉ, chiều, đường đi, protocol, payload, số mẫu, lịch đo và tải nền**.
- Tính và diễn giải **RTT p50/p95/p99, packet loss, jitter/delay variation, throughput, TCP goodput, HTTP TTFB và tổng thời gian giao dịch**, với đơn vị và mẫu số rõ ràng.
- Dùng `ip route`, `ping`, `mtr`/`traceroute`, `tracepath`, `ss`, `iperf3`, `curl` và `tcpdump` theo quyền được cấp để chẩn đoán nhiều lớp.
- So sánh đúng **TCP một luồng/nhiều luồng**, chiều gửi/ngược, ảnh hưởng **BDP, RTT, congestion control, MTU/PMTUD, NAT, TCP receive window và endpoint CPU**.
- Phân biệt **nút thắt mạng thực** với khác biệt DNS, TLS termination, CDN edge, HTTP backend, endpoint sizing, ISP route và ảnh hưởng do công cụ đo.
- Thiết kế thử nghiệm **lặp nhiều lần, xen kẽ thứ tự, ghi thời gian chuẩn, loại biến nhiễu**, kết luận có giới hạn và lập kế hoạch xác nhận sau khắc phục.

## 2. Trước tiên hãy xác định “ba đường” có nghĩa gì

Những từ “nội bộ”, “liên vùng” và “Internet” chỉ mô tả **kiểu kết nối ở mức khái quát**, không định nghĩa một lộ trình packet cố định.

| Nhóm đường | Ví dụ điển hình | Điểm có thể gây khác biệt | Điều không nên suy mặc định |
| --- | --- | --- | --- |
| **Nội bộ (LAN/on-prem/same zone)** | Client và server trong cùng site hoặc một VPC/zone | VLAN, switch, firewall nội bộ, virtual switch, overlay, host CPU | Không phải mọi đường “private” đều dưới 1 ms |
| **Liên vùng / liên site** | Site A đến site B qua MPLS, leased line, SD-WAN, cloud backbone hoặc VPN | Khoảng cách, peering, tunnel, route, QoS, shaping, thiết bị gateway, stateful failover | Không phải “private backbone” luôn nhanh hơn Internet mọi lúc |
| **Internet** | Client tới public API/VIP qua ISP và nhiều AS | Định tuyến BGP, peering, CDN, congestion, traffic engineering, NAT/CGNAT, ISP policy | Không phải endpoint public luôn xa hơn; CDN có thể gần client |

“Liên vùng” có thể chạy **trên mạng riêng** hoặc qua Internet mã hóa. “Internet” có thể dùng CDN edge chỉ cách client vài hop. Nếu không biết flow đi qua router/VPN/ISP nào thì nhãn phân loại **chỉ là giả thuyết**, chưa phải bản đồ đường thực.

### 2.1. Ba cách so sánh, ba câu hỏi khác nhau

1. **So trải nghiệm của người dùng:** Client thực gọi **cùng nghiệp vụ** đến ba vùng triển khai khác nhau. Kết quả phản ánh **mạng + backend + CDN/proxy + dữ liệu**, không được gọi thuần là hiệu năng đường truyền.
2. **So năng lực data path:** Các endpoint thử **đã được cấp quyền**, cấu hình phần cứng/tài nguyên tương đương, dùng cùng protocol và payload; tập trung RTT/loss/throughput của đường. Vẫn phải ghi overhead VPN, route, CPU/NIC và shaping.
3. **So một hệ thống qua hai route:** Cùng nguồn và **cùng đích**, thử qua route private và public được tổ chức hỗ trợ. Đây là phép đối chứng mạnh cho khác biệt **đường đi**, nhưng đường public/private có thể thay IP/NAT/proxy hoặc endpoint termination.

Không gộp ba mục tiêu trên thành một bảng rồi phán “đường A nhanh nhất” nếu **biến được đo khác nhau**.

### 2.2. Sơ đồ các ranh giới đo

~~~mermaid
flowchart LR
    C["Client đo tại site A<br/>host/pod thực"] --> LAN["LAN: local switch/firewall"]
    LAN --> L["Endpoint nội bộ<br/>same site/zone"]
    LAN --> P["Gateway private / VPN"]
    P --> R["Endpoint vùng B<br/>private/backbone"]
    LAN --> I["ISP / Internet / CDN"]
    I --> W["Public endpoint / VIP"]
    R -. "Có thể khác runtime/backend" .-> W
~~~

Nếu có reverse proxy/LB, đường **client → proxy** và **proxy → backend** là hai chặng cần phân tích riêng. Đừng so TCP RTT tới proxy rồi quy toàn bộ HTTP TTFB cho router giữa hai vùng.

## 3. Nguyên tắc đo nhất quán và công bằng

Một so sánh có giá trị cần giữ **những điều kiện có thể giữ giống nhau** và ghi rõ **những điều không thể giữ giống**.

| Biến | Cách kiểm soát khi thiết kế phép đo | Nếu không kiểm soát sẽ gây gì? |
| --- | --- | --- |
| **Nguồn đo** | Cùng host/pod/namespace, NIC, VPN, VRF, outbound policy; hoặc nhóm nguồn đồng cấu hình | Khác source route, firewall, CPU, địa chỉ IP |
| **Đích đo** | Endpoint thử có cấu hình CPU/NIC/server tương đương; biết LB/proxy/region | Server yếu làm throughput thấp dù mạng tốt |
| **DNS/IP thực** | Lưu hostname, A/AAAA, IP được chọn, TTL/cache, CDN POP; ép node khi có quyền | Mỗi lần chọn một backend hoặc một họ địa chỉ |
| **Họ địa chỉ** | IPv4 so IPv4, IPv6 so IPv6; thử riêng hai family | Đường IPv6 khác đường IPv4; fallback che lỗi |
| **Giao thức** | Tách ICMP, TCP, UDP/QUIC, HTTPS; dùng cùng cấu hình từng phép | ICMP thấp ưu tiên không phản ánh TCP app |
| **Hướng** | Client→server và server→client; upload/download, `iperf3 -R` | Shaping, routing và congestion bất đối xứng |
| **Payload** | Cùng cỡ packet, số kết nối, body, TLS config, compression/cache behavior | Request nhỏ và download lớn không so trực tiếp |
| **Thời điểm/tải nền** | Các cửa sổ gần nhau, xen kẽ hoặc đo đồng thời có kiểm soát, biết business peak | Busy hour so với ban đêm dễ sai |
| **Số mẫu/thời lượng** | Cùng số vòng/probe, warm-up, timeout và observation window | Sample ngắn làm p95/p99 mất ổn định |
| **Đồng hồ** | UTC, NTP/chrony/Windows Time, offset/uncertainty | Ghép sai packet drop với log/ngưỡng |
| **Công cụ/phiên bản** | Ghi `iperf3 -v`, `curl -V`, OS/kernel và chính sách công cụ | Thuật toán, TLS backend và options khác nhau |
| **Giới hạn vận hành** | Ràng buộc rate/duration, egress cost, quyền server thử | Load test làm chính đường sản xuất nghẽn |

**Công bằng không đồng nghĩa mọi đường phải có cùng RTT hoặc throughput.** Mục tiêu đúng là so với **baseline và yêu cầu SLO được định nghĩa riêng** cho từng loại đường, đồng thời dùng một quy trình đo **nhất quán** để phát hiện thay đổi.

## 4. Chọn KPI theo câu hỏi, đừng mặc định ping là đủ

| KPI | Đơn vị | Dùng để trả lời | Giới hạn |
| --- | --- | --- | --- |
| **RTT** | ms | Gói/probe đi và phản hồi hết bao lâu? | Gồm hai chiều, có thể khác RTT TCP do xử lý ICMP |
| **p50/p95/p99 RTT** | ms | Độ trễ điển hình và đuôi cao ra sao? | Ít mẫu làm p99 không đáng tin |
| **Packet loss** | mất / tổng probe, % | Bao nhiêu probe không nhận reply trong timeout? | ICMP rate limit/filter ≠ data-path loss |
| **Jitter / delay variation** | ms | Delay giữa các packet dao động như thế nào? | Có nhiều định nghĩa; phải ghi công thức/công cụ |
| **TCP throughput/goodput** | Mb/s, MiB/s | Sender/receiver truyền được bao nhiêu data theo thời gian? | Phụ thuộc TCP window, CPU, RTT, server, #streams |
| **UDP throughput/loss/jitter** | Mb/s, %, ms | Một tải UDP định trước có đến đúng và đều không? | Sender rate, receiver socket buffer, protocol khác TCP |
| **DNS lookup time** | ms | DNS của nhánh thử mất bao lâu? | Cache/CDN/resolver selection làm kết quả khác |
| **TCP connect time** | ms | Khoảng từ bắt đầu đến hoàn tất TCP connect? | Proxy/reuse/Happy Eyeballs ảnh hưởng |
| **TLS handshake time** | ms | Thêm bao nhiêu thời gian để hoàn tất TLS? | Version, session resumption, cert chain, CPU, RTT |
| **HTTP TTFB** | ms | Đến byte đầu tiên mất bao lâu? | Gồm network và server/proxy processing |
| **HTTP total / application latency** | ms | Giao dịch thực hoàn tất khi nào? | Payload, cache, DB/backend, streaming |
| **Error rate / success rate** | % trên số giao dịch | Dịch vụ có hoạt động ổn định không? | HTTP 200 từ cache chưa chắc đường tới origin tốt |

Với một sự cố “API chậm”, ít nhất nên tách **DNS → TCP → TLS → request → first byte → download body**. Một TCP connect nhanh nhưng TTFB cao có thể là backend; một TTFB tốt nhưng download chậm có thể do throughput, receive window, packet loss, rate limit hoặc body lớn.

### 4.1. Mục tiêu SLO minh họa

~~~text
Nội bộ:       RTT p95 <= 3 ms, TCP connect success >= 99.9%
Liên vùng:    RTT p95 <= 60 ms, request p95 <= 250 ms
Internet:     HTTPS p95 <= 800 ms, HTTP success >= 99.5%
~~~

Đây **chỉ là số minh họa** để giải thích việc đặt mục tiêu; không phải chuẩn hiệu năng mạng chung. SLO thật cần căn cứ địa lý, ISP, dịch vụ, payload, tuyến và ngân sách lỗi. Không được coi `RTT 90 ms` là vi phạm vì chỉ so với ngưỡng dành cho LAN.

## 5. Baseline: “bình thường” phải có bối cảnh

Một baseline hữu ích lưu cả **phân phối** và **điều kiện thử**, ví dụ “RTT p50/p95/p99 của nhánh IPv6 từ pod site A đến VIP vùng B, trong ca làm việc, giữa các ngày thứ Hai đến thứ Sáu, trên route private đang dùng”.

Đừng lấy một con số ping ở 02:00 làm mốc chung cho cả giờ cao điểm 10:00:

- Routing có thể thay đổi theo ngày do failover/traffic engineering.
- Autoscaling đổi endpoint, LB chọn zone hoặc backend khác.
- VPN/SD-WAN thay đường khi packet loss vượt ngưỡng.
- CDN caching/POP thay đổi theo DNS/Anycast.
- Một đường liên vùng có thể có shaping và peak-hour contention.
- CPU/GC/IO của server thử có thể thay đổi liên tục.

Ghi ít nhất: **source, destination, IP family, interface/VRF, path/POP, tool, protocol, #streams, payload, duration, time UTC, load/background traffic và phiên bản cấu hình**.

### 5.1. Mức độ tin cậy của baseline

| Dữ liệu | Có thể sử dụng thế nào? |
| --- | --- |
| 3 ping thành công | Kiểm tra reachability ban đầu, **không** đánh giá p99/loss ổn định |
| 30 ping | Ước lượng sơ bộ p50 và những bất thường rõ, **p99 rất thô** |
| 300–1.000 ping ở nhiều cửa sổ | Hữu ích hơn cho p95 và biến động loss; vẫn phải xem autocorrelation |
| Hàng nghìn mẫu qua ngày/giờ khác nhau | Có thể mô tả đuôi, peak hour và ngày bất thường nếu sampling đúng |
| Telemetry ứng dụng thực có request IDs | Hữu ích cho SLO nhưng có confounders backend/cache/traffic mix |

Một kết quả **0/100 packet mất** không chứng minh tỷ lệ packet loss thật bằng 0; đó là **ước lượng mẫu với độ bất định**. Ở n=30, p99 gần như chỉ là quan sát lớn nhất. Khi các mẫu liên tiếp phụ thuộc nhau (burst loss), “1.000 ping” cũng không tương đương 1.000 phép đo độc lập hoàn toàn.

## 6. Ma trận thiết kế thí nghiệm ba đường

Giả định tổ chức có quyền thử ba endpoint:

- **LAN-LAB:** `10.20.1.40`, cùng site với client.
- **REGION-B-LAB:** `10.60.20.40`, ở site/vùng B, truy cập qua private backbone.
- **PUBLIC-LAB:** `198.51.100.40`, public endpoint test do tổ chức quản lý, qua ISP.

`198.51.100.40` thuộc dải **TEST-NET chỉ để minh họa**, không phải IP Internet để chạy thử. Thay các địa chỉ bằng tài nguyên thực đã được cấp phép.

| Chiều & phép thử | Nội bộ | Liên vùng | Internet |
| --- | --- | --- | --- |
| Probe RTT | 300–1.000 probe từ **cùng client** | Cùng loại probe, interval/timeout | Cùng điều kiện, ghi ICMP policy |
| TCP connect | Cùng port dịch vụ/endpoint lab | Cùng port, IP family và method | Cùng port; ghi proxy/CDN/ISP |
| TCP data | `iperf3` 1 stream, 30 s + warm-up | 1 stream, 30 s + warm-up | 1 stream chỉ khi public server **do tổ chức vận hành** |
| Chiều ngược | `iperf3 -R` hoặc test download tương đương | Cùng cách | Cùng cách, phí egress có kiểm soát |
| Nhiều luồng | Thử `-P 4` như phép **bổ sung**, không trộn baseline 1 stream | Tương tự | Tương tự nếu được phê duyệt |
| UDP | Tải mục tiêu nhỏ/có giới hạn, ví dụ 5 Mb/s | Cùng tải, đo loss/jitter | Chỉ khi endpoint và chính sách cho phép |
| HTTPS | Cùng đường dẫn, body, auth/cache condition, TLS verify | Tương tự | Tương tự; ghi CDN edge |
| Quan sát mạng | NIC/queue/router/firewall counters | Thêm VPN/tunnel/backbone | Thêm ISP/peering/CDN telemetry nếu có |

**Điểm giới hạn không tránh được:** ba endpoint ở ba nơi **không phải một server duy nhất**. Ngay cả khi cùng loại VM, chúng có thể khác CPU shared tenancy, disk, TLS termination và congestion gần server. Vì vậy không gắn nhãn “chênh lệch thuần network” cho mọi sai khác. Nếu mục đích là xác định root cause ở một đường, hãy bổ sung phép thử tới **cùng một endpoint qua hai route** nếu hạ tầng cho phép.

### 6.1. Phép thử xen kẽ thay vì luôn A → B → C

Nếu đo tuần tự **LAN rồi liên vùng rồi Internet** trong 45 phút, đường Internet có thể luôn bị đo vào giờ bận hơn. Tốt hơn:

~~~text
Vòng 1: LAN → Region B → Internet
Vòng 2: Internet → LAN → Region B
Vòng 3: Region B → Internet → LAN

Giữ cùng duration, warm-up, payload, công cụ và source.
Ghi thời điểm bắt đầu/kết thúc UTC của từng phép thử.
Lặp nhiều vòng vào các khung giờ đại diện.
~~~

Đây là thứ tự **xen kẽ để giảm thiên lệch theo thời gian**, không phải ngẫu nhiên hóa hoàn chỉnh. Nếu phép thử bandwidth được chạy đồng thời, chúng có thể **cạnh tranh trên NIC/ISP của chính client**, khiến một đường có vẻ chậm. Chọn thử **sequential interleaved** hoặc đo song song **bằng nguồn độc lập đủ headroom**, tùy câu hỏi.

## 7. Xác minh DNS, IP, route và proxy trước khi đo

### 7.1. Một URL có thể tới ba thực thể khác nhau

Ví dụ `api.example.test` có cả `A` và `AAAA`; cùng URL nhưng client:

- Dùng IPv4 qua NAT44, IPv6 qua route riêng.
- Chọn CDN POP khác nhau vì geolocation/DNS policy.
- Dùng HTTP proxy trong một môi trường nhưng direct connect ở môi trường khác.
- Có connection reuse/HTTP/2 multiplexing nên request sau **không tạo TCP/TLS handshake mới**.
- Có DNS cache khác nếu dùng `dig`, `getent`, trình duyệt hoặc application resolver.

Trước khi gọi kết quả “Internet RTT của API”, cần ghi **remote IP, address family, hostname/SNI/Host, proxy path và POP/region** nếu biết. Đừng so ICMP RTT tới origin với HTTP latency qua CDN.

~~~bash
# Lệnh chỉ đọc / probe cơ bản trên Linux, thay hostname/IP được phép
getent ahosts api.example.test
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Lưu route được chọn tới đích cụ thể, xét đúng source/namespace
ip -4 route get 10.60.20.40
ip -6 route get 2001:db8:20::40
ip -br address
ip -br link
ip rule show

# Nếu cần xác minh có proxy môi trường (cẩn thận không để lộ bí mật)
env | grep -iE '^(http|https|all|no)_proxy='
~~~

`example.test` và `2001:db8::/32` là **dải/tên ví dụ**; thay bằng endpoint do tổ chức quản lý. Môi trường có thể không có `dig` hoặc `getent`. Một route lookup không thay thế actual packet capture; policy routing, firewall mark, VRF, namespace và tunnel có thể khiến lookup từ shell khác ứng dụng.

### 7.2. Ép họ địa chỉ để tránh dual-stack fallback che lỗi

~~~bash
# Giữ TLS hostname verification, đo riêng family
curl -4 -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health

curl -6 -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health
~~~

Nếu chỉ `curl -4` PASS, chưa thể gọi “API Internet tốt” cho client IPv6-only. Ngược lại, khi không có AAAA record, `curl -6` không chọn được địa chỉ **không phải** bằng chứng packet IPv6 bị firewall drop. Với proxy, `-4/-6` có thể chỉ tác động kết nối tới proxy; cần log của proxy để biết chặng tiếp.

## 8. Thời gian đo: đồng bộ và mốc của từng sự kiện

Trong chẩn đoán đường đi nhiều vùng, một cách so sai phổ biến là ghép log **10:20:00** ở site A với **10:20:00** ở site B khi hai server lệch đồng hồ 850 ms hoặc hiển thị timezone khác nhau.

Thu metadata thời gian:

~~~bash
# Linux: chỉ đọc mốc UTC và trạng thái đồng bộ nếu có
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status
chronyc tracking

# Log công cụ đo và capture phải ghi start/end UTC.
# Chỉ sử dụng công cụ có sẵn; không tự cài/đổi NTP trong incident.
~~~

Trên Windows, có thể đọc:

~~~powershell
Get-Date -Format o
w32tm /query /status
Get-TimeZone
~~~

**Hai loại thời gian khác nhau:**

- RTT của một probe được đo bằng **đồng hồ/timer tại cùng sender**, thường không cần đồng bộ clock giữa sender và receiver để tính round trip.
- **One-way delay** suy từ timestamp hai máy **bắt buộc** cần đồng bộ và ước lượng sai số; nếu clock sai ±10 ms, một delay 4 ms **không đủ độ tin cậy**.

Ghi rõ timezone, clock source, offset, uncertainty và **event time** so với **ingestion time** nếu logs đi qua collector. Với iperf3, RTT/TCP stats ở từng phía có thể có timing khác; không cộng các timestamp khác clock như một timeline tuyệt đối khi chưa hiệu chỉnh.

## 9. Đo RTT và packet loss bằng ping: cách dùng đúng

Đo tới endpoint **do bạn quản lý/có quyền đo**, không dùng một public IP bất kỳ làm máy thử hiệu năng. Ví dụ:

~~~bash
# LAN, Region B, Internet: các địa chỉ ví dụ
ping -4 -n -c 30 -i 1 -W 2 10.20.1.40
ping -4 -n -c 30 -i 1 -W 2 10.60.20.40
ping -4 -n -c 30 -i 1 -W 2 198.51.100.40

# IPv6 khi cả nguồn và đích được cấp quyền
ping -6 -n -c 30 -i 1 -W 2 2001:db8:20::40
~~~

Các tham số theo **Linux iputils** phổ biến: `-c` số probe, `-i` interval, `-W` timeout reply theo phiên bản, `-n` bỏ reverse lookup khi hiển thị. Chạy từ **đúng client** và ghi IP family; nếu firewall hạn chế ICMP hoặc thiết bị trả lời ở control plane bị rate limit, **RTT/loss của ping không đồng nhất với RTT/loss của TCP data**.

### 9.1. Các phép tính cần diễn giải rõ

Nếu gửi 1.000 Echo Requests, nhận 996 replies hợp lệ trong timeout:

\[
\mathrm{Observed\ probe\ loss}
=\frac{1000-996}{1000}\times100\%=0{,}4\%.
\]

Đây là **tỷ lệ probe không được phản hồi trong điều kiện timeout và policy đo**, không phải chứng nhận “0,4% mọi packet TCP trên đường bị mất”. Ping có thể bị rate-limit, server bận trả Echo, return path mất, hoặc probe delay vượt timeout.

### 9.2. RTT p50/p95/p99

Giả định đo được 1.000 RTT mẫu hợp lệ. Sort tăng và lấy quantiles theo một **quy ước nội suy/rank đã nêu**:

- **p50**: khoảng 50% mẫu RTT nhỏ hơn hoặc bằng giá trị này.
- **p95**: khoảng 95% mẫu RTT nhỏ hơn hoặc bằng giá trị này.
- **p99**: chỉ khoảng 1% mẫu cao hơn; đặc biệt cần đủ số mẫu.

Các thư viện khác nhau có cách nội suy percentile khác nhau; số p99 có thể chênh nhẹ nếu n nhỏ. **RTT bị timeout không có giá trị số để đưa vào quantile trực tiếp**; nếu chỉ tính quantile trên replies nhận được, phải báo kèm **loss rate**. Một p99 rất đẹp cộng với 5% timeout vẫn có thể là trải nghiệm không chấp nhận được.

### 9.3. So “jitter” cho đúng

Từ “jitter” có nhiều cách định nghĩa:

1. **Độ lệch chuẩn RTT**: mô tả phân tán mẫu RTT quanh trung bình.
2. **Biến thiên giữa hai RTT liên tiếp**, ví dụ `|RTT_i − RTT_(i−1)|`.
3. **Inter-arrival/transit delay variation** theo thuật toán RFC hoặc công cụ như iperf3 UDP; không bằng trực tiếp độ lệch chuẩn RTT.

Không so `mdev` của ping (thường liên quan độ phân tán RTT), `jitter` trong iperf3 UDP và `p95 RTT - p50 RTT` như thể cùng một metric. Ghi chính xác công thức, sampling interval, số mẫu, chiều packet và công cụ.

## 10. Traceroute, tracepath và mtr: dùng để khoanh path, không kết án từng hop

~~~bash
# Tham khảo đường đến endpoint được phép
tracepath -n 10.60.20.40
traceroute -n 10.60.20.40

# MTR report ngắn 30 vòng; tránh dùng liên tục/high-rate trên production
mtr -n -r -w -c 30 10.60.20.40

# Kiểm tra route TCP/443 bằng mode phù hợp nếu tool hỗ trợ và được phép
traceroute -T -p 443 -n 198.51.100.40
~~~

Các công cụ có thể **chưa cài** hoặc bị hạn chế quyền. `tracepath` thường dùng UDP probe và ICMP errors; `traceroute -T` sử dụng TCP SYN probe theo option hỗ trợ của bản cài. **Kết quả có thể khác đường TCP/TLS/HTTP thật** do ECMP hash trên protocol/port, NAT, firewall, VPN và load balancer.

### 10.1. Cách đọc đúng “một hop mất 80%”

Ví dụ:

~~~text
Hop 1   0% loss     RTT 1 ms
Hop 2  80% loss     RTT 3 ms
Hop 3   0% loss     RTT 4 ms
Hop 4   0% loss     RTT 42 ms  (destination)
~~~

**Không thể kết luận hop 2 làm mất 80% traffic transit** vì nó có thể **rate-limit phản hồi ICMP TTL exceeded tới chính nó** nhưng vẫn forward data bình thường. Nếu loss xảy ra **từ hop 2 trở đi và ở đích**, trong cùng probe method/time window, đây là tín hiệu đáng điều tra hơn, nhưng vẫn chưa biết nguyên nhân và có thể do route/load balancing.

### 10.2. Những giới hạn phải ghi

- Một số router **không phản hồi TTL exceeded** hoặc trả lời qua control-plane rate limit.
- Một hop bị ẩn sau MPLS/tunnel hoặc thay đổi theo ECMP.
- Đường từ đích quay về nguồn có thể không trùng chiều đi.
- ICMP/UDP/TCP probes có thể nhận chính sách firewall khác data TCP/443.
- RTT tại một hop gồm **thời gian forward probe và xử lý/phản hồi của chính router**, không phải độ trễ tăng thêm đơn giản so với hop trước.

Đừng đổi route chỉ vì một dòng `mtr` đỏ. Dùng traceroute để **định hướng điểm đặt capture/telemetry**, rồi chứng minh bằng packet data thật, queue/drop counters, path và timestamp.

## 11. Đo TCP throughput có kiểm soát bằng iperf3

`iperf3` là công cụ **tạo lưu lượng thử nghiệm** giữa client và iperf3 server. **Không chạy lên Internet server/người khác nếu chưa được cấp phép**, không tự mở cổng firewall, không triển khai test server ngoài phạm vi sở hữu, và không tạo tải hết băng thông trên production. Ưu tiên lab/dedicated test path và bảo đảm endpoint có đủ CPU/NIC/network headroom.

### 11.1. Điều kiện để so TCP một cách công bằng

- Cùng phiên bản iperf3 nếu có thể, ghi client/server version.
- Server thử được định cỡ tương đương, tránh virtualization noisy neighbor.
- **Một stream TCP** trước, cùng duration và startup/omit period.
- Cùng họ địa chỉ, DSCP/QoS nếu có, port và direction.
- Lặp nhiều vòng, **xen kẽ thứ tự** và ghi UTC.
- Thu cùng thời điểm CPU/NIC errors, TCP retransmits, TCP cwnd/window, route.
- Không so kết quả LAN 4 streams với Internet 1 stream rồi gọi Internet kém gấp bốn.

### 11.2. Lệnh lab minh họa

Tại endpoint thử do tổ chức quản lý, vận hành server theo quy trình phòng lab:

~~~bash
# Trên server lab, chỉ khi được phép mở listener TCP/5201
iperf3 -s -p 5201
~~~

Từ cùng client:

~~~bash
# Một luồng TCP chiều client → server; tổng 30 s, bỏ 5 s đầu khỏi thống kê
iperf3 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 1

# Cùng cặp endpoint, chiều server → client
iperf3 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 1 -R

# Phép bổ sung kiểm tra nhiều luồng, không trộn với baseline 1 luồng
iperf3 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 4

# Cố định họ địa chỉ khi endpoint có cả A/AAAA
iperf3 -4 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 1
~~~

`-R` là **reverse mode**: server gửi data về client, không phải phép đo “khứ hồi”. `-P 4` tạo **bốn parallel streams**; tăng tổng throughput có thể cho biết một stream bị hạn chế bởi congestion/window/CPU/flow hashing, **không chứng minh** mạng đã được “sửa”. Option `-O 5` bỏ một số giây đầu khỏi **báo cáo thống kê** theo cơ chế iperf3; luôn ghi rõ total duration và khoảng bị loại khi so.

### 11.3. Đọc output iperf3 thế nào?

Ví dụ giả định:

~~~text
TCP client → region B, one stream, 30s, omit 5s
[SUM/stream] receiver rate ~ 220 Mbits/sec
sender reported 225 Mbits/sec
Retr (sender, nếu được báo) = 8
~~~

- **Sender rate** và **receiver rate** có thể khác do buffer/time window/measurement implementation, đặc biệt test ngắn hoặc connection reset.
- **Retr** trong output TCP của iperf3 là số liệu TCP retransmission được báo trên nền tảng/hướng có hỗ trợ; không phải tỉ lệ packet loss trực tiếp.
- **220 Mb/s** là throughput ứng dụng thử TCP trong điều kiện endpoint/path/protocol đó, không phải link capacity chính xác hoặc SLO của HTTPS.
- TLS encryption/compression, database latency, HTTP/2 connection reuse và application response không được đo bởi iperf3 TCP thuần.

**Không làm “speed test” bằng `iperf3 -P 32` và kết luận production sẽ đạt tương tự**. Parallel streams có thể đẩy mạnh congestion, làm các ứng dụng khác đói băng thông, và không đại diện một HTTP request dùng một TCP connection.

## 12. UDP test: tách gửi nhanh, mất gói và delay variation

Với UDP, công cụ thử thường **chủ động phát ở một bitrate mục tiêu**. Nếu gửi 10 Mb/s thì kết quả “receive 10 Mb/s” chỉ có nghĩa đường có thể nhận tải thử đó trong điều kiện đo; nó **không xác định băng thông tối đa** của đường.

~~~bash
# Chỉ trên server lab được phép, giới hạn mức gửi 5 Mb/s
iperf3 -u -c 10.60.20.40 -p 5201 -b 5M -t 30 -O 5

# Thử chiều server → client (reverse UDP), sau khi endpoint cho phép
iperf3 -u -c 10.60.20.40 -p 5201 -b 5M -t 30 -O 5 -R
~~~

Các chỉ số thường được report: datagrams/loss, jitter ước lượng theo thuật toán của công cụ, bitrate và out-of-order nếu được hỗ trợ.

### 12.1. Đọc đúng kết quả UDP

~~~text
Target bitrate: 5 Mb/s
Datagrams sent (giả định): 12.000
Datagrams received theo báo cáo: 11.952
Reported lost: 48
Observed loss: 48 / 12.000 × 100 = 0,4%
Jitter reported: 2,6 ms
~~~

**Đây là mất datagram của thử nghiệm UDP ở bitrate 5 Mb/s, window và payload xác định.** Nó không tự đại diện QUIC/voice/application khác vì packet size, pacing, congestion control, receiver socket buffer, NAT timeout và queue có thể khác. Nếu receiver quá tải CPU hoặc socket buffer, báo cáo loss có thể tăng **dù network path vẫn đủ băng thông**.

### 12.2. UDP jitter khác RTT mdev

Không so trực tiếp `iperf3 jitter=2,6 ms` với `ping mdev=2,6 ms` rồi kết luận “độ dao động hai đường bằng nhau”. Công thức sampling, chiều truyền, packet size, bitrate và path khác nhau. Khi so ba đường UDP phải giữ **bitrate, datagram length, duration, direction và source/destination load** tương đương.

### 12.3. Đừng kiểm thử quá tải ngoài mục tiêu

Một test UDP bitrate lớn hơn capacity có thể chủ động tạo drop/latency và phá dịch vụ khác. Chọn mức nhỏ, nâng dần **chỉ trong môi trường thử có phê duyệt**, dừng khi thấy ảnh hưởng và ghi ngưỡng. Với Internet/cloud, cần tính **egress charges**; lệnh gửi 1 Gb/s trong nhiều phút có chi phí và tác động lớn.

## 13. Ứng dụng HTTPS: đo DNS, TCP, TLS, TTFB, total riêng

Khi đánh giá người dùng thật, không thể chỉ dựa trên `iperf3`. `curl` có thể ghi các mốc thời gian cho cùng giao dịch HTTPS:

~~~bash
# Chỉ endpoint HTTPS do bạn được phép kiểm tra
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 20 \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s code=%{http_code} verify=%{ssl_verify_result}\n' \
  https://api.example.test/health

# Kiểm riêng hai IP families với cùng URL/SNI
curl -4 -sS -o /dev/null -w 'remote=%{remote_ip} total=%{time_total}s code=%{http_code}\n' \
  https://api.example.test/health
curl -6 -sS -o /dev/null -w 'remote=%{remote_ip} total=%{time_total}s code=%{http_code}\n' \
  https://api.example.test/health
~~~

**Các mốc `time_*` là thời gian tích lũy tính từ đầu lần transfer theo định nghĩa của curl**, không phải những thành phần độc lập được cộng thẳng với nhau. Ví dụ:

| Curl field | Ý nghĩa khái quát |
| --- | --- |
| `time_namelookup` | Mốc hoàn tất name lookup theo lần transfer |
| `time_connect` | Mốc hoàn tất TCP connect đến endpoint mà curl kết nối |
| `time_appconnect` | Mốc hoàn tất kết nối TLS/SSL nếu sử dụng |
| `time_starttransfer` | Mốc bắt đầu nhận byte đầu tiên; có cả phần chờ server |
| `time_total` | Tổng thời gian transfer |
| `remote_ip` | IP peer được curl report; với proxy có thể là proxy |
| `http_code` | HTTP response status; 200 không xác nhận mọi nghiệp vụ tốt |
| `ssl_verify_result` | Kết quả TLS certificate verification theo backend/curl |

Để ước lượng thời gian giữa những mốc **của cùng transfer**, có thể lấy hiệu:

\[
\mathrm{TCP\ phase}\approx t_\mathrm{connect}-t_\mathrm{namelookup},
\]
\[
\mathrm{TLS\ phase}\approx t_\mathrm{appconnect}-t_\mathrm{connect},
\]
\[
\mathrm{Waiting\ after\ TLS\ to\ first\ byte}
\approx t_\mathrm{starttransfer}-t_\mathrm{appconnect}.
\]

**Giới hạn:** connection reuse, HTTP proxy, redirects, H2 multiplexing, session resumption, DNS cache, QUIC/HTTP3, TLS backend và request-body upload có thể làm ý nghĩa từng hiệu khác. Phép đo đầu và lần tiếp theo có thể **không cùng trạng thái cache hoặc connection**. Không gọi đơn giản `time_starttransfer - time_appconnect` là “thời gian server xử lý” khi mạng request/upload và proxy cũng đóng góp.

### 13.1. Giữ payload/cache condition giống nhau

Để so cùng endpoint/lớp:

- Ghi method, path, headers, auth scope, content type và response size.
- Với GET có cache/CDN, xác nhận **cache hit/miss** hoặc thử endpoint test ít biến động theo quy trình.
- Không đính kèm token nhạy cảm vào báo cáo hoặc PCAP.
- Không thêm ngẫu nhiên query parameter làm bypass CDN trừ khi điều đó **được thiết kế** cho phép thử và được ghi rõ.
- Tách request/response nhỏ (latency) khỏi transfer lớn (throughput).

Một health check 100 byte trả nhanh không chứng minh đường Internet đủ bandwidth cho download 100 MB; download lớn cũng không thể đại diện một RPC nhỏ yêu cầu p99 50 ms.

## 14. TCP và Bandwidth-Delay Product: đường xa không tự “kém”

Khi đường có RTT cao, số byte dữ liệu có thể “đang trên đường” lớn hơn. Một khái niệm hữu ích là **Bandwidth-Delay Product (BDP)**:

\[
\mathrm{BDP\ (bytes)}
=\frac{\mathrm{Target\ bandwidth\ (bit/s)}\times\mathrm{RTT\ (s)}}{8}.
\]

Ví dụ muốn duy trì **200 Mb/s** trên đường liên vùng với **RTT 80 ms = 0,08 s**:

\[
\mathrm{BDP}
=\frac{200\,000\,000\times0{,}08}{8}
=2\,000\,000\ \mathrm{byte}
\approx1{,}91\ \mathrm{MiB}.
\]

Điều này cho biết cần khoảng **2 MB dữ liệu in-flight** để giữ mức 200 Mb/s theo mô hình lý tưởng; **không** có nghĩa cài TCP receive buffer đúng 2 MB là đủ đạt 200 Mb/s. TCP congestion window, receive window (bao gồm window scaling), autotuning, packet loss, pacing, NIC/CPU, policy shaping và hiệu năng endpoint đều ảnh hưởng.

### 14.1. Một stream và nhiều streams khác nhau vì sao?

- Với RTT dài, một TCP stream có thể bị hạn chế bởi window, congestion control hoặc phản ứng khi mất gói.
- `iperf3 -P 4` dùng nhiều TCP connections, tổng in-flight/flow hashing có thể tăng throughput.
- Nếu nhiều stream tăng từ 80 Mb/s lên 220 Mb/s, đó là **dấu hiệu** một stream bị hạn chế trong điều kiện thử; **chưa xác định** đó là network bottleneck hay cấu hình window/CPU.
- Application HTTP/2 có thể multiplex nhiều streams trên **một TCP connection** nên hành vi khác 4 TCP connections độc lập.
- QUIC congestion control và UDP path có cơ chế khác TCP, không thể suy bằng TCP BDP một cách máy móc.

### 14.2. Kiểm tra window/retrans khi nghi throughput thấp

~~~bash
# Quan sát TCP sockets của endpoint hiện hành, có thể có rtt/cwnd/mss/pmtu/retrans
ss -ti

# Chỉ đọc interface counters và link MTU
ip -s link show dev eth0
ip -d link show dev eth0
~~~

Nếu sender bị giới hạn bởi receive window, cần nhìn **advertised window/window scaling, app receive rate và socket buffers**; nếu retransmission tăng, cần phân biệt packet loss, reordering, PMTU black hole, queue drop và capture artifact. Đừng tăng TCP buffers/MTU theo một phép tính BDP duy nhất trên production.

## 15. Các biến nhiễu thường làm so sánh sai

### 15.1. Đường mạng và endpoint

| Biến nhiễu | Triệu chứng | Cách phân biệt |
| --- | --- | --- |
| **Đích ở server khác cỡ** | Region B iperf thấp dù RTT ổn | So CPU, NIC, VM type, noisy neighbor, server app |
| **NAT/CGNAT/Firewall** | TCP new connections fail khi tải cao | Conntrack counts, state timeout, SNAT ports, rule logs |
| **VPN/IPsec/WireGuard** | Goodput thấp, CPU gateway cao | Tunnel overhead, crypto CPU, outer/inner MTU, counters |
| **MTU/PMTUD** | Gói nhỏ PASS, TLS/body lớn treo | ICMP Frag Needed/PTB, DF/size, packet trace hai phía |
| **QoS/shaping** | Rate plateau ở 20 Mb/s dù link 1 Gb/s | Policy, token bucket, queue counters, test classes |
| **ECMP/BGP route change** | RTT/loss chập chờn theo flow/source | Repeated traces, flow hashing, path telemetry |
| **CDN/cache/proxy** | Internet HTTP nhanh bất thường, origin xa chậm | Cache status, POP, remote IP, origin/app logs |
| **Dual-stack selection** | IPv4 khỏe, IPv6 fail và browser fallback | `curl -4/-6`, IP family, RA/ND/route/PTB |
| **Endpoint GC/CPU/disk** | TTFB cao nhưng TCP RTT vẫn ổn | Server APM/CPU/GC/IO, request IDs |
| **TSO/GSO/GRO capture** | Packet > MTU hoặc packet count lạ | Capture post-segmentation/peer, ethtool features |
| **Clock skew** | Gateway log drop sau packet đã về client | Đồng bộ UTC/offset/uncertainty, không suy one-way latency sai |
| **Probe bị hạn chế** | Ping loss 40% nhưng TCP tốt | Router ICMP rate limit, end-to-end data probe |

### 15.2. Bẫy đảo chiều upload/download

Tuyến client→region B và server→client không nhất thiết cùng năng lực: ISP upload shaping, asymmetric routing, NAT/ACL state, cloud egress policies và TCP receiver differences. Nếu throughput upload 180 Mb/s nhưng download 45 Mb/s:

- **Không** kết luận đường “mất 75% capacity” nếu chỉ so hai chiều của những sender khác nhau.
- Đọc `iperf3 -R`, TCP sender/receiver CPU, NIC, RTT/retrans, path chiều về.
- Kiểm tra proxy/CDN/TLS khác nhau giữa upload/download.
- Nếu có reverse route qua firewall khác, stateful filtering có thể drop một chiều.

### 15.3. Một phép thử throughput có thể làm hỏng chính kết quả HTTP

Chạy iperf3 saturating trong lúc đo HTTP p99 sẽ **tự tạo congestion**. Nếu mục tiêu là “đo p99 dưới tải X”, điều này có thể có giá trị **nếu tải X được định nghĩa và cấp phép**; nếu mục tiêu “đo baseline không tải”, đó là nhiễu phải loại trừ. Không coi traffic generator vô hại.

## 16. Đặt packet capture tại ranh giới khi số liệu mâu thuẫn

Nếu công cụ đầu cuối cho kết quả trái ngược, dùng packet capture có điều kiện và đúng phạm vi:

~~~bash
# TCP tới endpoint thử trong cửa sổ ngắn, giới hạn packet/snaplen
sudo tcpdump -i eth0 -nn -tttt -vvv -s 160 -c 300 \
  'tcp and host 10.60.20.40 and port 5201'

# ICMP/ICMPv6 errors để kiểm tra PMTUD/path (không chỉ lọc IP đích)
sudo tcpdump -i eth0 -nn -tttt -vvv -s 192 -c 150 \
  'icmp or icmp6'
~~~

Nếu làm trên gateway SNAT/tunnel:

- Đo **LAN ingress** trước NAT và **WAN egress** sau NAT, dùng đúng mapping private↔public.
- Đo **inner IP packet** và **outer encapsulated packet** nếu nghi MTU VPN.
- Đồng bộ clock hoặc ghi offset để đối chiếu hai sensor.
- Ghi capture filter, interface, direction, snaplen và số packet bị **dropped by capture**.
- Host TX có TSO/GSO/checksum offload có thể hiển thị packet lớn/bad checksum **trước NIC xử lý**; không suy wire jumbo/corruption.
- Một reverse proxy có thể tạo **hai TCP streams** với sequence khác nhau; không ghép trực tiếp bằng cùng TCP port.

### 16.1. Ma trận chứng minh packet mất ở đâu

| Client TX | Gateway ingress | Gateway egress | Server RX | Hướng chẩn đoán |
| --- | --- | --- | --- | --- |
| Có SYN | Không thấy | Không thấy | Không thấy | Client route, L2, local firewall hoặc capture sai |
| Có SYN | Có SYN | Không thấy | Không thấy | Gateway ACL/NAT/route/conntrack hoặc điểm đo |
| Có SYN | Có SYN | Có SYN | Không thấy | WAN/upstream/ISP/route/server-side policy |
| Có SYN | Có SYN | Có SYN | Có SYN | Tiếp tục xem SYN/ACK chiều về, listener, app |
| TCP established, data lớn lặp | Có data | Không thấy sau tunnel | Không thấy | PMTU/ICMP PTB, queue/policy hoặc capture/offload |

**Không thấy packet ≠ packet bị drop** nếu filter sai, SPAN oversubscription hoặc gói đã SNAT/chạy đường khác. Cần phối hợp **counter/log đúng thiết bị** để chứng minh.

## 17. Từ số đo đến chẩn đoán: logic theo từng pha

~~~mermaid
flowchart TD
    A["Người dùng thấy chậm / lỗi ở một đường"] --> B["Chốt source, destination, family, proxy, time"]
    B --> C["Lấy baseline từng loại đường bằng phép thử tương đương"]
    C --> D{"Pha nào khác chuẩn?"}
    D -->|"DNS / resolve"| E["Resolver, A/AAAA, cache, CDN/POP"]
    D -->|"Route / handshake"| F["Route, TCP SYN/reply, ACL, NAT, asymmetric path"]
    D -->|"RTT/loss/jitter"| G["Ping vs TCP/UDP, mtr, queue, capture, ICMP policy"]
    D -->|"TCP throughput"| H["One stream vs multi, reverse, BDP/window, CPU, shaping"]
    D -->|"TLS / TTFB / HTTP"| I["TLS cert/SNI, proxy, backend, cache, request logs"]
    E --> J["Ghép thời gian, packet, counters và event changes"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K{"Có bằng chứng định vị chặng?"}
    K -->|"Có"| L["Đề xuất thay đổi scope hẹp, được phê duyệt"]
    K -->|"Chưa"| M["Thiết kế đối chứng cùng endpoint/path, thu thêm bằng chứng"]
    L --> N["Đo lại same-condition và xác nhận SLO"]
    M --> N
~~~

### 17.1. Điều không nên làm

Không đổi DNS để “rút RTT”, tăng MTU lên 9000 vì iperf thấp, tắt IPv6 vì một `curl -6` fail, mở firewall all ports, giảm TCP timeout hàng loạt hoặc thay QoS khi chưa biết **đích thật, route, gói bị mất ở đâu và công cụ đo đã làm gì**.

## 18. Phân tích bộ số liệu mô phỏng

Giả định cả ba đích là **endpoint lab** đã cấp quyền. Cùng client, cùng IPv4, tất cả phép đo trong những khung giờ tương đương, CPU client/server không bão hòa theo telemetry đã thu. Mỗi đường có **1.000 ping probes**, **6 vòng iperf3 TCP 1-stream 30 s** và **500 request HTTPS nhỏ** (cùng method/path/body/cache condition theo khả năng triển khai); số liệu dưới đây là **minh họa**, không phải chuẩn SLO.

| Metric | LAN nội bộ | Liên vùng | Internet |
| --- | ---: | ---: | ---: |
| Ping RTT p50 | 0,8 ms | 34 ms | 86 ms |
| Ping RTT p95 | 1,5 ms | 48 ms | 128 ms |
| Ping RTT p99 trên replies | 2,3 ms | 65 ms | 190 ms |
| Ping probe mất / gửi | 0/1000 | 2/1000 | 7/1000 |
| TCP receive goodput median, 1 stream | 820 Mb/s | 205 Mb/s | 72 Mb/s |
| TCP receive goodput median, 4 streams (phép bổ sung) | 880 Mb/s | 290 Mb/s | 135 Mb/s |
| HTTPS TTFB p95 (500 requests) | 32 ms | 155 ms | 290 ms |
| HTTPS total p95 (500 requests) | 48 ms | 190 ms | 420 ms |
| TCP connect success (500 thử) | 500/500 | 498/500 | 493/500 |

### 18.1. Tính tỷ lệ mất probe

- LAN: `0/1000 = 0%` quan sát, **không chứng minh loss thật bằng 0 trong tương lai**.
- Liên vùng: `2/1000 = 0,2%`.
- Internet: `7/1000 = 0,7%`.

Lưu ý chỉ xét timeout trong cùng probe policy, không tự biến nó thành TCP retransmission rate hoặc HTTP failure rate. Nếu ping Internet bị ICMP rate-limit, giá trị 0,7% có thể phản ánh policy reply, chưa định lượng data-path loss.

### 18.2. Vì sao không kết luận Internet “xấu” vì RTT lớn?

Đường Internet có p50 86 ms so với LAN 0,8 ms. Chênh lệch có thể do **địa lý và nhiều hop**, không phải lỗi. Câu hỏi đúng là:

- RTT Internet **p50/p95/p99** có lệch baseline của **chính đường Internet** không?
- SLO của request thật trên Internet là bao nhiêu và error rate có vi phạm?
- Có **tail latency** hoặc burst loss tương quan với timeout và queue drops không?
- Có nên phân tách IPv6, ISP/POP hay endpoint public khác không?

Một CDN POP gần client có thể cho RTT Internet **thấp hơn** endpoint private ở vùng địa lý xa; **không có thứ tự tốc độ cố định LAN < liên vùng < Internet** trong mọi topology.

### 18.3. Đọc chênh p95–p50 để định hướng, không gọi đó là jitter chuẩn

- LAN: `1,5−0,8=0,7 ms`.
- Liên vùng: `48−34=14 ms`.
- Internet: `128−86=42 ms`.

Khoảng p95−p50 là **thước đo đơn giản độ rộng đuôi** của phân phối RTT, không phải định nghĩa jitter của mọi công cụ. Nhánh Internet có độ biến động tail lớn hơn trong mô phỏng; cần nhìn **series theo thời gian** và tải để xem có tập trung thành burst không.

### 18.4. Bốn TCP streams nhanh hơn một stream: hiểu gì?

Tỉ lệ cải thiện median từ 1→4 streams:

- LAN: `880/820 ≈ 1,07 lần`.
- Liên vùng: `290/205 ≈ 1,41 lần`.
- Internet: `135/72 ≈ 1,88 lần`.

Điều đó **gợi ý** một stream trên đường xa có thể bị giới hạn bởi TCP window/cwnd/loss, per-flow shaping/hash hoặc host, nhưng không biết điều nào là nguyên nhân. Cần đọc `ss -ti`/iperf retrans/receive window, endpoint CPU, policy shaping, route và packet capture; không suy “Internet cần 4 TCP streams để đạt đúng bandwidth”.

### 18.5. TCP connect fail và HTTP fail là các mẫu số khác

Internet connect success 493/500 = **98,6%**. Nếu HTTP metric chỉ tính trên **các requests thành công**, thì p95 HTTP ở bảng đang mô tả **latency có điều kiện**; kết hợp với 7 lần connect fail mới phản ánh trải nghiệm đầy đủ. Không được viết “HTTP p95 420 ms, vậy 100% requests trả trong 420 ms” khi 7 thử nghiệm **không kết nối được**.

### 18.6. Bất định của các con số

Các mẫu đo từ cùng host/đường có thể **phụ thuộc nhau theo thời gian**. Median của 6 iperf runs có thể dao động do scheduler, CPU, routing; 500 requests chưa đủ để p99 ổn định như quy trình SLA dài hạn. Với đường Internet và liên vùng, nên lặp ở nhiều khung giờ/ngày, giữ mẫu thô, báo số lần không thành công, xem confidence interval/bootstrapping phù hợp khi cần và tránh coi chênh vài ms là khác biệt thống kê chắc chắn.

## 19. Sáu tình huống thực tế và hướng chẩn đoán

### Tình huống A — LAN nhanh, liên vùng RTT tăng sau VPN rollout

**Triệu chứng:** LAN không đổi; RTT p95 liên vùng tăng 35→75 ms sau đợt thay VPN gateway. TCP 1-stream goodput giảm từ 230 xuống 90 Mb/s.

**Bằng chứng cần:** cùng source/destination/cửa sổ tải, route private trước/sau, CPU crypto của VPN, tunnel MTU/PMTUD, TCP retransmission, queue/drop counters và số users trên gateway.

**Kết luận phù hợp:** thay đổi VPN tương quan sự cố, **chưa đủ** nói MTU là nguyên nhân. Nếu large DF packets bị drop kèm ICMP Frag Needed bị chặn, nhánh PMTU mạnh hơn; nếu CPU gateway 100% với retrans nhỏ, điều tra crypto/processing capacity.

### Tình huống B — Internet ping mất 20%, HTTPS vẫn khỏe

**Triệu chứng:** MTR báo 20% loss ở hop trung gian, đích ping mất ít hoặc không; HTTPS p95 ổn.

**Giải thích khả dĩ:** router trung gian **rate-limit ICMP TTL exceeded**, nhưng forward data tốt. Đừng gọi 20% “mất gói ở hop”.

**Bước tiếp:** đo end-to-end đúng protocol/port, xem packet loss tại đích, TCP seq/retrans/ACK và ISP queue telemetry. Nếu loss kéo đến đích và app chậm cùng thời gian, mở rộng điều tra upstream.

### Tình huống C — Inter-region iperf3 1-stream thấp, -P 4 cao

**Triệu chứng:** 1 TCP stream đạt 80 Mb/s, 4 streams đạt 300 Mb/s với RTT 70 ms; LAN một stream đã đạt gần line rate.

**Giả thuyết:** BDP/window/cwnd, per-flow policer, packet loss hoặc TCP stack/endpoint. **Không chứng minh** inter-region capacity đúng 300 Mb/s hay iperf gây tăng năng lực thật.

**Bước tiếp:** xem `ss -ti`, autotuning, receiver window, retrans/RTT, CPU và path policy. So với workload ứng dụng thực: nếu API dùng một TCP flow với H2, 4 iperf streams không đại diện nghiệp vụ đó.

### Tình huống D — Internet HTTP chậm, nhưng TCP RTT và iperf bình thường

**Triệu chứng:** TCP RTT tới public VIP không tăng, iperf lab cùng ISP ổn; HTTP TTFB p95 tăng gấp ba.

**Bằng chứng:** proxy logs chỉ ra upstream response time tăng; cache miss hoặc database query chậm cùng thời điểm, không có retransmissions đáng kể trong flow lỗi.

**Kết luận:** ưu tiên **application/backend/CDN path**; một iperf server khác không chứng minh mọi network path tốt, nhưng dữ kiện chưa ủng hộ việc đổi firewall/MTU. So client→proxy và proxy→backend riêng.

### Tình huống E — IPv4 khỏe, IPv6 fail khi tải response lớn

**Triệu chứng:** `curl -4` hoàn tất, `curl -6` TCP connect OK nhưng TLS response/download treo; ping IPv6 cỡ nhỏ tốt.

**Bằng chứng:** inner IPv6 packet lớn vượt PMTU của VPN; router phát ICMPv6 PTB Type 2 Code 0, firewall chiều về drop PTB, sender retransmit gói quá lớn.

**Kết luận tạm:** **PMTUD IPv6 bị cản**, không phải “Internet chậm” nói chung. Test lại IPv6 riêng, bao gồm ICMP PTB, capture hai phía và TLS verify; MSS clamp chỉ hỗ trợ TCP, không tự sửa QUIC/UDP.

### Tình huống F — Speedtest chạy đồng thời gây chính incident

**Triệu chứng:** Trong giờ cao điểm, nhóm chạy song song ba phép `iperf3 -P 8` làm bão hòa uplink site A. Cùng lúc HTTP p99 Internet tăng mạnh, mất gói ở queue.

**Kết luận:** chính thiết kế thử nghiệm **đã gây tải nền** và không còn là baseline không tải. Cần dừng phép test theo kế hoạch, ghi khoảng tải đã tạo, đo lại ngoài giờ cao điểm hoặc rate limit trong môi trường thử, không gọi “ISP tự chậm” vì throughput tất cả đường đều giảm.

## 20. Bài lab xây dựng phép so sánh

### 20.1. Bài tập thiết kế

Bạn được giao tìm lý do **dịch vụ ở vùng B có p99 cao hơn dịch vụ cùng loại ở LAN**. Các endpoint lab đều do tổ chức quản lý. Hãy viết kế hoạch trả lời:

1. Lấy source từ **pod nào**, namespace/VRF nào và route hiện tại nào?
2. So hai nhánh theo **cùng IPv4 hay IPv6**? Có cần thử family còn lại riêng?
3. Có cần giữ endpoint server CPU/NIC/cấu hình tương đương không?
4. Chọn test **DNS → TCP → TLS → HTTP** nào, payload/headers/cache condition ra sao?
5. Khi đo throughput, **1 TCP stream** và **reverse** có cần không? `-P 4` thuộc baseline hay một phép bổ sung?
6. Chọn ping probes/sample window nào để p95/p99 có nghĩa?
7. Có cần mtr/tracepath để định hướng điểm đặt capture không? Dùng kết quả thế nào?
8. Các test có thể chạy song song mà không tranh uplink client không?
9. Bạn lưu đồng hồ UTC, version công cụ và source/destination tuple ra sao?
10. Khi thấy chênh, bạn cần bằng chứng nào trước khi đổi route/MTU/firewall?

**Khung đáp án:** Một nguồn đúng path, cùng họ IP; endpoint đồng cấu hình và telemetry CPU/NIC; nhiều vòng đo xen kẽ ở khung giờ tương đương; 1-stream/reverse là phép chính, 4-stream bổ sung; ping đủ mẫu kèm loss và timestamp; curl cùng URL/HTTP method/cache, TLS verify; log IP/route/clock/CPU; dùng mtr chỉ định hướng; capture và counters ở ranh giới trước khi quyết định thay đổi.

### 20.2. Lab số liệu ngắn có đáp án

Cho cửa sổ đo trong một lượt:

~~~text
Đường LAN:
  RTT p50=1 ms, p95=2 ms, 0/300 ping timeout
  1 TCP stream receiver goodput=800 Mb/s

Đường liên vùng:
  RTT p50=40 ms, p95=65 ms, 3/300 ping timeout
  1 TCP stream receiver goodput=160 Mb/s

Đường Internet:
  RTT p50=90 ms, p95=145 ms, 6/300 ping timeout
  1 TCP stream receiver goodput=50 Mb/s

TCP test liên vùng:
  4 streams aggregate receiver goodput = 270 Mb/s

Tất cả là kết quả lab giả định; endpoint capacity và CPU chưa xác minh.
~~~

**Câu 1.** Tính observed ping timeout tỷ lệ % liên vùng và Internet.

*Đáp án:* Liên vùng `3/300×100=1%`; Internet `6/300×100=2%`. Không mặc định là TCP packet loss.

**Câu 2.** Chênh p95−p50 của ba đường?

*Đáp án:* LAN `2−1=1 ms`; liên vùng `65−40=25 ms`; Internet `145−90=55 ms`. Đây **không phải** một định nghĩa jitter chính thức.

**Câu 3.** Đường Internet có p50 90 ms nghĩa là mạng lỗi không?

*Đáp án:* Không đủ dữ liệu; cần baseline/SLO theo khoảng cách, ISP, workload và endpoint.

**Câu 4.** 4-stream liên vùng đạt 270 Mb/s so 1-stream 160 Mb/s cải thiện bao nhiêu?

*Đáp án:* `270/160=1,6875 lần`, tăng **68,75%** về tổng receiver goodput trong phép thử. Không chứng minh link capacity chính xác hoặc lỗi một stream do MTU.

**Câu 5.** Với mục tiêu 160 Mb/s và RTT 40 ms, BDP tối thiểu lý tưởng khoảng bao nhiêu?

\[
\frac{160\,000\,000\times0{,}04}{8}=800\,000\ \mathrm{byte}
\approx0{,}76\ \mathrm{MiB}.
\]

*Đáp án:* Khoảng 800 KB thập phân, 0,76 MiB; không trực tiếp là giá trị socket buffer cần đặt.

**Câu 6.** Nếu mất 6 ping trên 300 probes ở Internet, p99 tính trên 294 replies có bảo đảm 99% request luôn về không?

*Đáp án:* Không. p99 conditional trên replies **loại các timeout**; cần công bố loss và HTTP success rate riêng.

**Câu 7.** Nếu chỉ dùng iperf3 trên endpoint khác với API đích, có kết luận API path không nghẽn được không?

*Đáp án:* Không. Route/peering, port/QoS, server/proxy và protocol có thể khác. Cần phép thử trực tiếp hoặc telemetry trên API path.

**Câu 8.** Nếu đo LAN lúc 01:00, Internet lúc 09:30 trong giờ cao điểm, bảng nào sai?

*Đáp án:* Không phải phép tính sai; **thiết kế so sánh không kiểm soát thời gian/tải**, nên không chứng minh khác biệt do loại đường. Đo xen kẽ/đồng thời có kiểm soát và ghi background utilization.

**Câu 9.** Vì sao `mtr` thấy một router trung gian 70% loss mà endpoint 0% loss chưa đủ kết luận router làm mất 70% packet data?

*Đáp án:* Router có thể rate-limit reply ICMP tới chính nó nhưng vẫn forward transit; cần xem loss tới đích và TCP/application data flow.

**Câu 10.** DNS time/TTFB khác giữa ba vùng có thể do những biến nào?

*Đáp án:* Resolver/cache/CDN POP, TCP RTT, TLS session reuse, proxy, backend/database, body/cache behavior và load; không chỉ route.

**Câu 11.** Khi dùng `curl -4/-6` cần ghi thông tin nào để so công bằng?

*Đáp án:* Resolved/remote IP, address family, source/network namespace, proxy, SNI/URL, TLS backend, request headers/cache, timing, status, thời gian và số lần thử.

**Câu 12.** Đường upload 200 Mb/s, download 40 Mb/s. Có thể chỉ tăng TCP MSS ở client để sửa?

*Đáp án:* Không. Kiểm tra shaping hai chiều, path bất đối xứng, TCP window/sender CPU, queue/retrans, NAT/firewall và PMTU trước. MSS chỉ liên quan giới hạn segment TCP, không phải công tắc tăng băng thông.

## 21. Quy trình thực địa 10 bước

1. **Đặt câu hỏi chính xác:** Muốn so user experience, network transport hay cùng endpoint qua hai route? Ghi SLO/threshold theo từng loại đường.
2. **Xác định endpoint:** source host/pod/VRF, hostname và IP thật, IPv4/IPv6, proxy, NAT, VPN, CDNs/LB, protocol/port.
3. **Xác định đường:** route mỗi family, next hop, inner/outer tunnel, path forward/reverse, thay đổi gần đây.
4. **Lập ma trận nhất quán:** tool/version, payload, #streams, duration/warm-up, hướng, sampling interval, timeout và load background.
5. **Thu baseline nhẹ:** DNS, TCP connect, HTTPS small request, ping/mtr số mẫu có giới hạn; không giả định ICMP cùng policy TCP.
6. **Thu throughput có quyền:** iperf3 một stream, reverse, sau đó nhiều streams bổ sung nếu được phê duyệt; cân nhắc UDP limited bitrate.
7. **Ghi đầy đủ thời gian:** start/end UTC, NTP/clock offset, interleaved rounds và biến đổi route/endpoint trong lúc đo.
8. **Đọc phân phối và context:** RTT/loss/jitter, p50/p95/p99, HTTP phases/error, throughput/goodput, BDP/window, CPU/NIC/queue counters.
9. **Khoanh nơi bất thường:** packet capture trước/sau gateway, TCP seq/ACK, ICMP PTB, NAT state, upstream/backend logs và ISP/route telemetry.
10. **Đề xuất/đánh giá lại:** thay đổi scope hẹp có phê duyệt/rollback; đo lại với **cùng điều kiện**, negative test theo policy và giám sát nhiều khung giờ.

## 22. Checklist trước khi công bố kết quả

| Câu hỏi cần trả lời | Có/Không/Ghi chú |
| --- | --- |
| Nguồn đo có cùng host/namespace/VRF/interface? | |
| Đích đo là cùng dịch vụ hoặc các endpoint tương đương đã xác minh? | |
| IP family, remote IP, CDN POP, proxy và NAT mapping có được lưu? | |
| Hướng upload/download và TCP 1-stream vs multi-stream có tách? | |
| Thời điểm UTC và tải nền có được ghi, thứ tự phép thử đã xen kẽ? | |
| Có latency distribution, loss mẫu số và success/error rate? | |
| Số mẫu đủ hỗ trợ p95/p99 hay cần tăng observation window? | |
| Đơn vị bits/s, bytes/s, MB/MiB và mẫu số thời gian có đúng? | |
| Có endpoint CPU/NIC/tunnel/queue metrics khi đo throughput? | |
| Đã phân biệt ICMP rate-limit với TCP data loss? | |
| Đã loại trừ offload/capture drops/MTU/NAT/firewall nếu có packet anomaly? | |
| Có baseline riêng cho LAN, region B, Internet và SLO thực? | |
| Có ghi giới hạn đo và giả thuyết còn mở thay vì khẳng định bừa? | |

## 23. Mẫu biên bản hiệu năng theo ba loại đường

~~~text
Incident / benchmark ID, chủ sở hữu, ngày UTC và timezone:
Mục tiêu: so user experience / pure-ish network path / alternative route:
Nguồn: host/pod/namespace/VRF/interface/VPN, OS, kernel:
Đích LAN / liên vùng / Internet, endpoint CPU/NIC/app equivalence:
Hostname, DNS A/AAAA, actual remote IP, region, CDN POP:
IPv4/IPv6, proxy, LB, NAT/SNAT, routing/ISP/ECMP:
Route và tunnel MTU/PMTU, policy QoS/shaping nếu biết:
Công cụ/phiên bản, sampling plan, warm-up/duration:
Hướng client→server/server→client, parallel stream count:
Payload/packet size, HTTP method/body/cache, TLS verify:
Thứ tự vòng thử, UTC start/end, background utilization:
RTT n, p50/p95/p99, min/max, timeout count/loss %:
UDP target bitrate, received bitrate, loss and jitter definition:
TCP receiver goodput, sender rate, Retr, CPU/RAM/queue/NIC counters:
HTTP DNS/connect/TLS/TTFB/total p50/p95/p99, HTTP error rate:
Application request/trace IDs và upstream/backend timings:
TAP/PCAP points, snaplen/filter, capture drops, offload state:
Path delta / baseline same-hour/week and confidence/uncertainty:
Evidence ủng hộ network/endpoint/policy/app hypotheses:
Điểm đầu tiên packet bị mất, ranh giới và counter/log khớp:
Kết luận có giới hạn; điều chưa đo; phụ thuộc mẫu/time window:
Đề xuất thay đổi có phê duyệt/rollback và mức ảnh hưởng:
Validation sau thay đổi cùng điều kiện và người xác nhận:
~~~

### Ví dụ cách viết kết luận tránh phán đoán

> **Phạm vi đo:** Từ pod thử ở site A, các bài test dùng IPv4 qua ba đường đến các endpoint lab được cấp quyền, xen kẽ nhiều vòng và dùng cùng duration/iperf3 client; endpoint capacity được theo dõi nhưng chưa chứng minh hoàn toàn đồng nhất.
>
> **Quan sát:** LAN RTT p50/p95 = 0,8/1,5 ms; liên vùng 34/48 ms; Internet 86/128 ms. Các mức khác nhau phù hợp một phần với khoảng cách/route. Internet ghi 7/1.000 ping probes timeout (0,7%), chưa kết luận TCP packet loss tương ứng. HTTP TTFB p95 Internet 290 ms với workload thử và IP đã lưu.
>
> **Vấn đề cần điều tra:** Trong một khung giờ cụ thể, tail RTT của Internet cao hơn baseline cùng route, đồng thời TCP retransmission và queue drops tăng trên egress gateway. Cần capture hai phía gateway, so với ISP/CDN POP và traffic background để chứng minh điểm nghẽn.
>
> **Kết luận tạm:** Có dấu hiệu suy giảm theo thời gian ở nhánh Internet, nhưng **RTT Internet lớn hơn LAN tự nó không phải lỗi**. Chưa có bằng chứng cần đổi MTU hoặc firewall. Đề xuất thu thêm dữ liệu trên đúng cửa sổ và đối chứng cùng đích, sau đó nghiệm thu bằng cùng phép đo.

## 24. Những sai lầm thường gặp

| Suy luận sai | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “RTT Internet cao hơn LAN nên Internet lỗi” | Khoảng cách/route vốn khác | So baseline/SLO riêng, theo thời gian |
| “Ping nhỏ PASS nghĩa data HTTPS lớn tốt” | PMTU/TLS/HTTP/data khác ICMP | Test TCP/TLS/HTTP và packet size thật |
| “Một lần speedtest nhanh là mạng luôn nhanh” | Tải, route, endpoint và thời gian thay đổi | Nhiều vòng/cửa sổ, phân phối và error |
| “MTR hop thứ 3 80% loss = 80% packet drop” | Hop có thể ICMP rate limit | Nhìn đích/data flow và counter |
| “p99 đẹp nên không có lỗi” | Timeout đã bị loại khỏi RTT replies | Báo loss/error cùng percentiles |
| “Goodput TCP = băng thông link” | TCP window/congestion/server limit | Phân biệt capacity, throughput, #streams |
| “4 TCP streams nhanh hơn nghĩa route đã tốt” | Streams thay đổi behavior/tải | So 1 vs 4 riêng, kiểm window/loss/shaper |
| “iperf3 hướng đi = download” | Mặc định client gửi; `-R` đảo chiều | Ghi direction của sender/receiver |
| “UDP loss = TCP loss” | Protocol/bitrate/pacing/queue khác | Thử riêng, báo target/load |
| “Đo LAN đêm, Internet trưa để so” | Tải nền/time effect không giống | Xen kẽ hoặc kiểm soát time/CPU |
| “curl time_connect là RTT ICMP” | TCP connect khác ICMP RTT/proxy/reuse | Ghi mốc và điều kiện TCP |
| “HTTP 200 xác nhận origin và VPN khỏe” | CDN/cache/proxy có thể trả | Kiểm tra POP, cache, upstream/request ID |
| “Một IP hostname đại diện cả dual-stack” | A/AAAA, CDN/Happy Eyeballs khác | Ép IPv4/IPv6 và ghi remote IP |
| “packet > MTU trong TX pcap = jumbo wire” | TSO/GSO/GRO offload | Capture sau segmentation/peer |
| “Không thấy packet ở egress = firewall drop” | Có thể NAT, route/capture khác | Mapping và hai capture/counter |
| “BDP=2 MB thì chỉnh socket buffer 2 MB sẽ nhanh” | cwnd, rwnd, TCP autotuning và loss | Thu TCP state, CPU, capacity trước |
| “Dùng iperf3 full rate sản xuất không ảnh hưởng gì” | Có thể bão hòa link và gây incident | Chỉ test được phép, rate/time bounded |

## 25. Ghi nhớ

**So sánh ba loại đường chỉ có ý nghĩa khi điều kiện đo được mô tả và kiểm soát.** Cùng công cụ chưa đủ: phải cùng cách chọn source/đích, address family, hướng, payload, sampling duration, khung giờ, phương pháp thống kê và hiểu giới hạn của endpoint/proxy/tunnel. **LAN, liên vùng và Internet có baseline khác nhau**, nên RTT/throughput tuyệt đối khác nhau chưa phải bằng chứng lỗi. **p50 cho tình trạng điển hình, p95/p99 cho đuôi**, nhưng phải báo kèm timeouts/loss; **throughput** phụ thuộc TCP/UDP, #streams và cửa sổ đo; **application latency** gồm nhiều bước hơn riêng network.

Quy trình thực hành: **xác định câu hỏi và đường thật → lập ma trận điều kiện nhất quán → thu DNS/route và RTT/loss nhiều mẫu → đo TCP/UDP theo hướng và tải có giới hạn → tách HTTPS DNS/TCP/TLS/TTFB/total → ghép route/packet/counters và app logs cùng UTC → loại trừ CPU, CDN, NAT, MTU, offload, proxy → so baseline/SLO từng đường → chỉ đề xuất thay đổi khi có bằng chứng ranh giới và nghiệm thu lại bằng cùng phép đo**.
