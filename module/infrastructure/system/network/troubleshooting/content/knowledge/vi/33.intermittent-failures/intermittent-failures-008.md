# Dùng tệp bắt gói xoay vòng để giữ bằng chứng trước thời điểm lỗi

Một ứng dụng thỉnh thoảng báo **TCP connection reset**, **TLS handshake timeout** hoặc **DNS resolution chậm** trong vài giây rồi tự hồi phục. Khi nhận được cảnh báo và bắt đầu chạy tcpdump, sự cố đã kết thúc; một tệp PCAP được tạo *sau* thời điểm lỗi không thể trả lời liệu máy khách đã phát SYN, DNS resolver đã trả gì, hay proxy đã gửi RST trước đó. Bật ghi mọi gói liên tục vào **một tệp không giới hạn** lại có thể làm đầy đĩa, lộ dữ liệu nhạy cảm và gây thêm sự cố.

Giải pháp là **bắt gói trước khi lỗi xảy ra bằng tệp xoay vòng có giới hạn** (*rolling packet capture*, *ring buffer*): nhiều tệp nhỏ được tạo và **tệp cũ nhất bị ghi đè/xóa theo vòng** khi đạt giới hạn đã thiết kế. Khi tín hiệu lỗi xuất hiện, người vận hành phải **dừng hoặc đóng băng vòng xoay kịp thời**, lưu đủ khoảng **trước–trong–sau lỗi**, rồi đối chiếu với log ứng dụng, TCP counters, proxy logs và route. Đây là cách thu bằng chứng, **không phải bằng chứng tự động chứng minh root cause**.

Bài thuộc chương **Lỗi gián đoạn** của module **NETWORK_TROUBLESHOOTING**, rèn chẩn đoán từ triệu chứng/phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS và HTTP bằng gói tin, log và phép đo có kiểm soát. Đích minh họa **api.example.test**, địa chỉ **192.0.2.10**, **198.51.100.20**, **203.0.113.80** chỉ dành cho ví dụ. Việc thu gói trên hệ thống thật cần đúng quyền, mục đích, kiểm soát dữ liệu cá nhân và không vượt phạm vi được phê duyệt.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao **capture phải chạy trước incident**, và phân biệt *rotation* với **bounded ring buffer**.
2. Thiết kế số tệp, kích thước/thời lượng tệp, **thời gian giữ tối thiểu trước lỗi**, lưu lượng cực đại và dự trữ đĩa.
3. Dùng **tcpdump -C kết hợp -W** để xoay vòng theo kích thước, và hiểu tại sao **tcpdump -G kết hợp -W** có hành vi khác.
4. Dùng **dumpcap -b filesize/duration cùng -b files** để duy trì vòng xoay theo kích thước hoặc thời gian.
5. Chọn **capture interface, BPF filter, snaplen, buffer** đủ bảo toàn thông tin nhưng giảm dữ liệu không cần thiết.
6. Đọc **packet capture drop counters**, NIC/kernel counters và nêu rõ giới hạn khi không thấy gói.
7. Bảo toàn chứng cứ: **freeze ngay sau lỗi**, giữ tệp còn mở theo cách an toàn, ghi metadata, checksum và giới hạn truy cập.
8. Liên kết các mốc **SYN/SYN-ACK/RST, DNS query/response, TLS ClientHello, ICMP PTB, QUIC UDP** với log và phép thử.
9. Phân tích vòng lỗi ngắn, ít xảy ra, có tải biến thiên và có NAT/proxy/service mesh.
10. Viết kết luận có mức tin cậy phù hợp, thay đổi đúng cơ chế thay vì thay firewall/MTU/DNS tùy tiện.

## 2. Vì sao cần bằng chứng *trước* thời điểm lỗi?

~~~mermaid
flowchart LR
    A["08:59:30 hoạt động tốt"] --> B["09:00:01 DNS/TCP bắt đầu bất thường"]
    B --> C["09:00:03 client timeout"]
    C --> D["09:00:25 cảnh báo đến"]
    D --> E["09:00:40 kỹ sư đăng nhập"]
    E --> F["09:00:50 bắt gói thủ công quá muộn"]
    A -.-> G["Rolling PCAP đang chạy trước lỗi"]
    G -.-> B
    G -.-> C
    G -.-> H["Freeze và giữ 08:59:30–09:00:10"]
~~~

Nếu sự cố chỉ kéo dài 2 giây, **thời gian phát hiện + thông báo + phản ứng** có thể dài hơn incident hàng chục giây. Một capture chỉ chạy từ 09:00:50 sẽ không chứa sự kiện lúc 09:00:01. Trong hệ thống lỗi ngẫu nhiên, xác suất có được đúng mốc bằng thao tác tay rất thấp.

**Mục tiêu của vòng xoay** là giữ một “cửa sổ lịch sử” vừa đủ mà không để dung lượng tăng vô hạn. Vì thế **thời gian giữ được phải dài hơn độ trễ phát hiện và thao tác freeze**, cộng thêm khoảng baseline trước lỗi. Dung lượng đĩa chưa chắc phản ánh thời gian giữ nếu traffic biến thiên mạnh.

## 3. Rotation và ring buffer khác nhau thế nào?

| Cơ chế | Hành vi | Phù hợp khi nào |
| --- | --- | --- |
| **Một file ghi liên tục** | PCAP lớn dần vô hạn tới khi dừng/hết đĩa | Lab ngắn, traffic nhỏ, được giám sát |
| **Time rotation không giới hạn** | Tạo file mới mỗi N giây, file cũ vẫn còn | Có dịch vụ retention riêng, đủ disk |
| **Size rotation không giới hạn** | Tạo file mới khi đạt N bytes, file cũ vẫn còn | Capture có người giám sát/chính sách dọn tệp |
| **Bounded file ring** | Duy trì tối đa khoảng N file, ghi đè/xóa file cũ | Lỗi bất chợt, cần lịch sử trước lỗi |
| **Packet memory ring** | Lưu gói trong bộ nhớ/driver với thời lượng ngắn | Yêu cầu độ trễ thấp, tooling đặc biệt |
| **Triggered capture** | Bắt đầu khi sự kiện xảy ra | Hữu ích sau lỗi; **không giữ pre-event** nếu không có prebuffer |

Không phải mọi tùy chọn đặt tên **rotate** đều là **ring buffer**. Đặc biệt với tcpdump:

- **-C + -W**: trên các phiên bản tcpdump/libpcap phổ biến, đặt giới hạn số tệp và **quay lại ghi đè từ đầu** khi đủ số tệp.
- **-G + -W**: với rotation theo thời gian, **-W có thể giới hạn số lần tạo file rồi thoát**, **không đảm bảo quay vòng vĩnh viễn** như -C + -W.
- **dumpcap -b files:N** kết hợp điều kiện **-b filesize:...** hoặc **-b duration:...** hỗ trợ kiểu **ring buffer giới hạn số file** theo semantics của dumpcap.

**Không áp một câu lệnh từ blog sang production mà chưa kiểm tra phiên bản/cách đặt tên file và chính sách overwrite.** Tác động khi hiểu sai có thể là capture dừng trước khi incident hoặc xóa phần bằng chứng vừa xuất hiện.

## 4. Kiến trúc: capture chạy, trigger đến, freeze bằng chứng

~~~mermaid
flowchart TD
    A["Chọn host/interface/filter/snaplen"] --> B["Chạy ring buffer có giới hạn"]
    B --> C["Theo dõi disk, capture drops, process"]
    C --> D{"Có sự kiện lỗi?"}
    D -->|Chưa| B
    D -->|Có| E["Ghi UTC t0, source, destination, request ID"]
    E --> F["Giữ thêm post-event ngắn nếu được phép"]
    F --> G["Stop writer có kiểm soát hoặc freeze snapshot theo runbook"]
    G --> H["Xác nhận các file PCAP đóng/đọc được"]
    H --> I["Lưu metadata và checksum, phân quyền"]
    I --> J["Phân tích PCAP, log, counter, trace cùng time window"]
    J --> K["Kết luận có chứng cứ và giới hạn"]
~~~

Một **ring không tự biết lỗi xảy ra**. Cần cơ chế cảnh báo (HTTP timeout, connection error, health-check, synthetic probe, user report, anomaly metric) và người/hệ thống có quyền **stop/freeze** trước khi phần tiền sự kiện bị overwrite. Nếu thời gian giữ dự kiến chỉ 5 phút nhưng alert đến sau 15 phút, capture vòng xoay có thể **không còn sự kiện cần điều tra** dù hiện tại đang chạy tốt.

## 5. Chọn điểm quan sát dựa trên câu hỏi điều tra

| Câu hỏi | Điểm capture đầu tiên | Điểm thứ hai nếu cần |
| --- | --- | --- |
| Client có gửi DNS query không? | Client NIC/namespace hoặc DNS egress path | Resolver server |
| TCP SYN có tới backend không? | Client hoặc proxy upstream interface | Backend receive interface |
| Ai gửi RST? | Hai phía cùng TCP hop | Firewall/NAT/proxy log |
| TLS ClientHello có phát? | Client TCP leg; gần client | Proxy/LB TLS termination side |
| UDP/QUIC traffic chập chờn? | Client UDP leg | Server/LB UDP listener |
| MTU black hole? | Source/egress interface | Destination hoặc tunnel exit, ICMP path |
| Kubernetes cross-node lỗi? | Pod veth/host CNI egress | Node/Pod destination |
| VPN/mesh packet mất? | Inner tunnel interface | Outer interface/gateway decrypted side |

**Một điểm quan sát chỉ thấy một phần đường đi.** Khi proxy terminate TCP/TLS, client→proxy và proxy→backend là hai TCP connections khác, source IP/port có thể thay do NAT và không thể ghép TCP sequence numbers xuyên proxy. Cần request ID/proxy upstream_host/timestamp để liên kết.

## 6. Ghi phạm vi trước khi capture

~~~text
Ticket / change approval: INC-EXAMPLE
Time (UTC): 2026-12-08T09:00:00Z start
Source: node-a / interface ens5 / namespace host
Target flow: client 192.0.2.10 ↔ backend 198.51.100.20:443
Protocol: TCP/443 + ICMP cần thiết
Capture tool/version: tcpdump ... (ghi version thực)
Mode: bounded ring; max 12 files; ~50 MB/file
Snaplen: 192 B; payload may be truncated
Trigger: synthetic TCP timeout > 2 s trong 3 lần
Pre-event wanted: ≥15 phút
Expected alert-to-freeze delay: <2 phút
Retention/storage access: restricted, encrypted per policy
Stop/rollback owner: Network on-call
~~~

Ví dụ trên chứa thời gian và giới hạn minh họa, **không phải chính sách tổ chức**. Lưu lại thông tin trước khi bắt: tool version, timezone, interface, BPF, capture snaplen, file naming, quyền, lý do cần dữ liệu và thời điểm hết hạn.

## 7. Chọn đúng interface: host, Pod, bridge, tunnel

Trên Linux, các lệnh chỉ đọc:

~~~bash
ip -br addr
ip route get 198.51.100.20
tcpdump -D
~~~

**tcpdump -D** liệt kê capture interfaces theo libpcap (tùy OS/quyền); danh sách không chứng minh interface chứa flow cần tìm. **ip route get** cho biết một route lookup trong context của shell, nhưng proxy, container, VRF, policy routing hoặc NAT có thể khiến flow thực khác.

- **ens5/eth0**: thường thấy packets ở host NIC, có thể sau NAT hoặc với encapsulation.
- **veth/Pod eth0**: thấy traffic theo namespace của Pod, có thể trước CNI/host NAT.
- **tun0/wg0**: thường thấy *inner IP packet*, outer VPN packet ở physical NIC được mã hóa.
- **any** trên Linux: thuận tiện khi chưa rõ interface, nhưng có thể dùng cooked capture link type, thiếu chi tiết L2/chiều hoặc có duplicate packets trên nhiều interfaces; không thay việc chọn đúng điểm khi cần pháp chứng.
- **lo**: thấy loopback ứng dụng→sidecar/proxy nội bộ; không đại diện cho wire.

Với Windows, cần capture stack như **Npcap/Wireshark dumpcap** được cài và cấp quyền, dùng **dumpcap -D** liệt kê interface; tên/index có thể đổi. Trên macOS, interface *en0*, *utunN*, *lo0* phụ thuộc phiên. Không tự đoán interface index từ tài liệu ví dụ.

## 8. Capture filter BPF không phải display filter Wireshark

**Capture filter** (libpcap/BPF) quyết định packets nào được lưu. **Display filter** của Wireshark dùng cú pháp khác để lọc phần đã thu.

| Ý định | Capture filter BPF (ví dụ) | Display filter Wireshark |
| --- | --- | --- |
| TCP port HTTPS | **tcp port 443** | **tcp.port == 443** |
| TCP tới IP cụ thể | **tcp and host 198.51.100.20** | **tcp && ip.addr == 198.51.100.20** |
| DNS UDP/TCP | **port 53** | **dns** (nếu Wireshark giải mã DNS) |
| TCP SYN | **tcp[tcpflags] & tcp-syn != 0** | **tcp.flags.syn == 1** |
| ICMP IPv4 | **icmp** | **icmp** |
| ICMPv6 | **icmp6** | **icmpv6** |
| UDP/443 (QUIC candidate) | **udp port 443** | **udp.port == 443** |

**Một filter quá chặt là lỗi không thể sửa khi phân tích**: packets bị loại khỏi capture thì không thể khôi phục từ PCAP. Nếu chỉ capture **tcp port 443**, sẽ mất DNS query/response, ICMPv4 *Fragmentation Needed*, ICMPv6 *Packet Too Big* và có thể UDP/443 QUIC.

Một filter rộng vừa phải để điều tra HTTPS IPv4/IPv6 theo peer cụ thể:

~~~bash
tcpdump -i ens5 -nn -s 192 -c 40 \
  '((host 198.51.100.20) and (tcp port 443 or udp port 443)) or icmp or icmp6'
~~~

Lệnh này là **thử ngắn -c 40**, không phải ring buffer. **icmp or icmp6** có thể bắt nhiều traffic khác ngoài peer; trên interface bận cần scope/permissions phù hợp. Với VLAN tags/encapsulation hoặc link type khác, BPF matching có thể cần điều chỉnh; **không suy không có traffic khi filter không match như mong đợi**.

## 9. Vì sao chọn IP thay vì tên DNS trong filter?

Trong một số công cụ, filter **host api.example.test** được **resolve thành địa chỉ lúc capture bắt đầu**. Nếu dịch vụ đổi IP sau DNS TTL, backend failover, CDN hoặc Kubernetes rolling update, capture có thể **bỏ qua IP mới**.

Ngoài ra cần phân biệt:

- **Client→LB public IP** và **LB/proxy→backend private IP**.
- **Pre-NAT source/destination** và **post-NAT tuple** ở mỗi điểm.
- **IPv4 A** và **IPv6 AAAA** cùng hostname.
- HTTP proxy: client TCP tới proxy, không trực tiếp tới origin.

Khi IP biến động và chưa biết đích, ưu tiên capture có **filter protocol/port/scope vừa đủ** trong window ngắn hoặc capture tại proxy có known endpoints; ghi DNS answer và route theo thời gian. Không capture toàn node vô hạn rồi trông chờ xử lý dữ liệu khổng lồ sau.

## 10. Chọn snaplen: metadata đủ, payload tối thiểu

**Snaplen** là số byte đầu của **mỗi packet** được giữ lại. Các ví dụ như **-s 96**, **-s 192**, **-s 256**, **-s 512**, **-s 0** có trade-off:

| Snaplen | Có thể thấy | Hạn chế |
| --- | --- | --- |
| **96–128 B** | L2/L3/L4 headers ở nhiều gói đơn giản | VLAN/extension headers/TCP options có thể làm thiếu fields |
| **192–256 B** | Nhiều TCP flags/options và một ít TLS/application metadata | TLS ClientHello/SNI, DNS response dài vẫn có thể bị cắt |
| **512–1024 B** | Có thể chứa nhiều DNS records/TLS handshake metadata hơn | Dễ tăng dữ liệu nhạy cảm/kích thước |
| **-s 0/full packet** | Payload đầy đủ trong khả năng của capture | **Rủi ro lộ credentials/PII và đĩa tăng cao** |

Không có một snaplen an toàn/đủ cho mọi giao thức. IPv6 extension headers, QinQ, VXLAN, HTTP/2, TLS ClientHello dài hoặc packet fragmentation có thể làm packet truncated. Nếu mục tiêu chỉ xác định SYN/RST/retrans/RTT, **192 B** là điểm khởi đầu hợp lý trên nhiều mạng; nếu cần đọc DNS/SNI thì phải đánh giá lại theo phiên bản và quyền xử lý.

**TLS encryption không làm toàn bộ capture “vô hại”**: IP, ports, SNI trong nhiều triển khai, DNS plaintext, certificate metadata hoặc payload HTTP không mã hóa vẫn có thể lộ. Không mặc định thu full packet chỉ vì có HTTPS.

## 11. tcpdump: vòng xoay theo kích thước với -C và -W

Lệnh mẫu chạy trên một host Linux được cấp quyền, **thư mục đã được chuẩn bị bảo mật**, chỉ để ghi gói liên quan đến máy chủ và TCP/443:

~~~bash
umask 077
sudo tcpdump -i ens5 -nn -s 192 -B 4096 -U \
  -C 50 -W 12 \
  -w /secure/captures/incident/ring \
  'tcp and host 198.51.100.20 and port 443'
~~~

Giải thích:

- **-i ens5**: bắt đúng interface đã kiểm tra.
- **-nn**: không resolve tên hosts/port names khi hiển thị; tránh DNS lookup không cần thiết, **không tự loại DNS packets khỏi file**.
- **-s 192**: giới hạn bytes lưu cho mỗi packet.
- **-B 4096**: yêu cầu buffer capture kernel (thường theo KiB trong tcpdump, phụ thuộc OS); **không đảm bảo kernel áp đúng giá trị**.
- **-U**: cố gắng flush packet-buffered output theo hỗ trợ libpcap/tool; có thể tăng I/O.
- **-C 50**: xoay tệp khi vượt xấp xỉ **50 triệu bytes** theo semantics tcpdump -C (đơn vị decimal MB); kích thước file có thể vượt nhẹ tại ranh giới packet.
- **-W 12**: kết hợp -C giới hạn vòng **12 tệp** rồi **ghi đè tệp cũ** khi vòng quay tiếp tục trên các bản hỗ trợ.
- **-w PATH**: lưu **raw packets dạng capture file**, không phải plaintext transcript.
- Bộ lọc cuối: **capture filter BPF**, áp trên những packet đi qua interface này.

**Điểm then chốt:** bộ lệnh **-C 50 -W 12** tạo **size-bounded ring khoảng 600 MB** (cộng overhead/sai số), không có nghĩa luôn giữ 12 phút hay chính xác 600 MiB. Với lưu lượng đủ cao, cùng 12 tệp có thể chỉ chứa vài phút. Tên file thực và thứ tự suffix nên xác minh bằng một thử nghiệm nhỏ trên **đúng tcpdump version**; khi điều tra, không suy tên file đầu tiên là cũ nhất mà không xem timestamp.

Lưu ý **umask 077** chỉ áp dụng cho process/credentials và cách chạy tương ứng; với **sudo**, effective umask/ownership có thể bị chính sách sudo thay đổi. Phải **kiểm tra quyền thật của directory và file** sau khi tạo, không coi một dòng umask đã hoàn tất bảo mật.

## 12. tcpdump -C + -W: giới hạn theo dung lượng, không phải thời gian

Trong ví dụ trên, khi file hiện tại vượt ngưỡng -C, tcpdump chuyển sang file kế tiếp; sau khi đủ số slot -W, nó có thể quay lại **slot đầu và ghi đè lịch sử cũ**. Những hệ quả:

1. Độ dài một file phụ thuộc **packets match BPF/snaplen**; traffic cao khiến file đổi liên tục.
2. Không có sự kiện nào bảo đảm rotation đúng phút UTC, trừ khi trùng thời điểm đầy file.
3. Nếu flow lỗi **im lặng, không có packets**, file hiện tại có thể giữ nguyên lâu; PCAP file timestamp không bao trùm toàn bộ “thời gian không có traffic”.
4. Một packet duy nhất có thể làm file nhỉnh hơn ngưỡng; cần **dự trữ dung lượng**.
5. Nếu người vận hành đợi quá lâu, các slot chứa **trước lúc lỗi** có thể bị overwrite.
6. Nếu filter rất rộng hoặc có spike đột ngột, retention time giảm đúng lúc cần nhất.

**Không xem ring buffer là hệ thống lưu log đầy đủ thời gian dài**. Nó là bộ nhớ lịch sử ngắn, có mục tiêu chẩn đoán và hạn chế vận hành.

## 13. tcpdump -G: rotation theo thời gian nhưng -W có thể làm capture thoát

Một ví dụ **rotation theo 60 giây**:

~~~bash
sudo tcpdump -i ens5 -nn -s 192 \
  -G 60 \
  -w '/secure/captures/incident/flow-%Y%m%d-%H%M%S.pcap' \
  'tcp and host 198.51.100.20 and port 443'
~~~

**-G 60** yêu cầu tạo file mới theo chu kỳ thời gian; chuỗi **%Y%m%d-%H%M%S** được mở rộng khi đặt tên file. Nếu **không có một cơ chế retention khác**, số tệp có thể tăng mãi và làm đầy đĩa. Nếu tên tệp **không có chuỗi thời gian đủ phân biệt**, rotation có thể **ghi đè tên cũ** theo semantics platform/version và mất lịch sử không chủ ý.

Ví dụ **-G 60 -W 10** ở nhiều bản tcpdump dùng **-W như giới hạn số file rotation rồi thoát**, **không phải vòng ghi đè liên tục** kiểu -C + -W:

~~~bash
# Minh họa capture theo thời gian, GIỚI HẠN vòng đời rồi thoát:
sudo tcpdump -i ens5 -nn -s 192 \
  -G 60 -W 10 \
  -w '/secure/captures/incident/timed-%Y%m%d-%H%M%S.pcap' \
  'tcp port 443'
~~~

**Không áp lệnh này để canh lỗi ngẫu nhiên cả ngày rồi giả định nó là ring 10 file**: nó có thể kết thúc sau số vòng tương ứng và bỏ lỡ incident. Nếu **kết hợp -C, -G và -W**, ngữ nghĩa -W trong tcpdump có các hạn chế/khác biệt tùy phiên bản; **không dùng tổ hợp phức tạp này cho retention quan trọng khi chưa kiểm thử**.

Nếu cần **vòng xoay dựa thời gian và giới hạn file count**, cân nhắc **dumpcap ring buffer** hoặc giải pháp thu gói được tổ chức quản trị. Các thao tác shell để xóa file cũ cần thiết kế đồng bộ writer, không dùng lệnh xóa tùy tiện có nguy cơ xóa tệp chứng cứ.

## 14. dumpcap: vòng xoay theo thời lượng với -b duration và files

Wireshark phân phối công cụ **dumpcap** chuyên capture. Cú pháp mẫu:

~~~bash
dumpcap -D

dumpcap -i ens5 \
  -f 'tcp and host 198.51.100.20 and port 443' \
  -s 192 \
  -b duration:60 \
  -b files:20 \
  -w /secure/captures/incident/rolling.pcapng
~~~

Ý nghĩa:

- **-f** nhận **capture filter** BPF, không phải display filter của tshark/Wireshark.
- **-s 192** giới hạn snaplen theo bytes.
- **-b duration:60** thiết lập điều kiện chuyển file sau khoảng **60 giây** theo dumpcap.
- **-b files:20** giới hạn khoảng **20 tệp trong vòng**, khi vòng đạt ngưỡng dumpcap tái sử dụng/xóa các tệp cũ theo cơ chế ring.
- **-w** xác định đường dẫn/prefix đầu ra; dumpcap có thể thêm **sequence/timestamp** vào file names.

Trong điều kiện capture chạy liên tục và rotate đều, khoảng thời gian lưu **xấp xỉ 20 × 60 = 1.200 giây (20 phút)**, với giới hạn do start/stop, thời gian file hiện tại, implementation và tốc độ/quá trình flush. **Không cam kết chính xác 20 phút cho mọi sự cố**; kiểm tra timestamp đầu/cuối của các capture files thực tế.

Một điều quan trọng: **time-based ring không tự giới hạn chặt bytes của mỗi file**. Nếu lưu lượng vọt lên, 60 giây có thể chứa dữ liệu rất lớn. Khi yêu cầu **disk bound chặt**, dùng size-based ring hoặc tổ hợp điều kiện theo cơ chế dumpcap đã kiểm thử.

## 15. dumpcap: vòng xoay theo kích thước với -b filesize và files

~~~bash
dumpcap -i ens5 \
  -f '(tcp port 443 or udp port 443) and host 198.51.100.20' \
  -s 192 \
  -b filesize:50000 \
  -b files:12 \
  -w /secure/captures/incident/network.pcapng
~~~

**filesize:50000** được dumpcap hiểu theo **đơn vị mô tả trong help/manpage của phiên bản cài đặt** (thường tương đương cỡ vài chục MB). **Không giả định nó có cùng đơn vị decimal MB như tcpdump -C**; ghi nhận công cụ/version và kiểm tra file size thực trong lab.

Nếu muốn ràng buộc cả thời gian và kích thước, một số phiên bản cho phép nhiều điều kiện **-b duration:...** và **-b filesize:...** cùng **-b files:...**. Hiệu lực chuyển file khi **một điều kiện đạt trước** và hành vi với file mới cần được **kiểm thử đúng bản dumpcap**, vì tính toán retention theo phút sẽ thay đổi theo tải.

Ví dụ để kiểm thử trong lab:

~~~bash
dumpcap -i ens5 \
  -f 'tcp port 443' -s 192 \
  -b duration:120 -b filesize:50000 -b files:12 \
  -w /secure/captures/incident/hybrid.pcapng
~~~

Không mặc định chế độ kết hợp luôn cho **12 × 120 = 24 phút**: nếu file đầy trước 120 giây thì ring **giữ ngắn hơn**. **-b files:N không tự bắt gói nếu thiếu -w và một điều kiện rotation thích hợp**.

## 16. Wireshark GUI và tshark: chọn công cụ phù hợp

- **dumpcap**: công cụ capture thấp tầng, phù hợp chạy có giới hạn và quản lý ring file.
- **tshark**: CLI dựa Wireshark, hỗ trợ nhiều chế độ capture/analysis, nhưng cú pháp/hiệu năng phụ thuộc version.
- **Wireshark GUI**: thuận tiện đọc PCAP/cấu hình ring trong UI, nhưng không lý tưởng nếu để cửa sổ mở 24/7 trên server không có desktop.
- **tcpdump**: phổ biến trên Unix/Linux, BPF mạnh, size-bounded ring -C/-W đơn giản.

Nếu dùng **tshark** để vừa capture vừa phân tích, phải cân nhắc overhead của dissectors và telemetry. Đối với capture dài ở production, **dumpcap thường phù hợp hơn GUI decode toàn bộ** vì phạm vi capture rõ và khả năng ring buffer. Không bắt người quản trị cài GUI trên máy chủ chỉ để thu PCAP.

### Cách kiểm tra công cụ có sẵn

~~~bash
tcpdump --version
dumpcap --version
dumpcap -D
~~~

**Không cố chạy những lệnh cấu hình/capture khi chưa được phép**. Một số môi trường yêu cầu quyền capture capability/Npcap hoặc root; cần owner bảo mật phê duyệt, không mở quyền root toàn hệ thống cho mọi nhân viên.

## 17. Chọn chế độ xoay vòng theo mục tiêu

| Ràng buộc | Phù hợp hơn | Điều phải cảnh giác |
| --- | --- | --- |
| Giới hạn bytes/đĩa được ưu tiên | **tcpdump -C/-W** hoặc dumpcap filesize/files | Pre-event retention co lại khi traffic cao |
| Cần file mỗi phút để đối chiếu log | **dumpcap duration/files** | Disk có thể bùng nổ khi traffic burst |
| Muốn cả time và size cap | dumpcap nhiều -b conditions được kiểm thử | Không mặc định retention dựa thời gian |
| Chỉ cần một thử ngắn | tcpdump -c hoặc có thời hạn chạy | Không giữ được lỗi hiếm ngoài cửa sổ |
| Capture đa interface / remote / overlay | dumpcap/agent theo topology | Link type, duplicate và overhead |
| Cần truy lại sau cảnh báo trễ hàng giờ | Nâng dung lượng lưu hoặc giải pháp lưu tập trung được duyệt | Ring nhỏ sẽ overwrite bằng chứng |

Trước khi khởi chạy dài hạn, làm **thử nghiệm an toàn ở môi trường được phép** để xác nhận thứ tự file, độ lớn, thời gian giữ, filter, dropped counters và semantics của thao tác dừng.

## 18. Công thức tính thời gian giữ cho size-based ring

Gọi:

- **N**: số file slots trong ring.
- **S**: ngưỡng kích thước trung bình mỗi file, **bytes** (làm tròn/sai số thực tế).
- **R**: tốc độ ghi **bytes/giây sau capture filter và snaplen**, không phải băng thông tổng của NIC.
- **T**: thời gian lịch sử lý thuyết giữ được khi traffic gần ổn định.

\[
T \approx \frac{N \times S}{R}
\]

Ví dụ **tcpdump -C 50 -W 12** có tổng ngưỡng xấp xỉ **600 triệu bytes**. Nếu sau filter/snaplen ghi **1 MB/s**, lịch sử xấp xỉ:

\[
T \approx \frac{600\,000\,000}{1\,000\,000}=600\ \text{s}=10\ \text{phút}
\]

Nhưng nếu burst làm lưu lượng ghi lên **5 MB/s**, lịch sử có thể chỉ còn:

\[
T \approx \frac{600\,000\,000}{5\,000\,000}=120\ \text{s}
\]

**Không lấy băng thông ứng dụng 8 Mbit/s thay trực tiếp vào R khi snaplen cắt ngắn gói hoặc nhiều packets bị BPF lọc.** Đo bytes/s **thực của tệp** trong bài thử có quyền. Với traffic không ổn định, lấy kịch bản **đỉnh/burst hoặc percentile capacity thích hợp**, không chỉ trung bình ngày.

Trong thực tế, N×S chỉ là **ngân sách gần đúng** vì file headers, mỗi packet, file rotation, timestamp naming, write buffers và hạn chế file system. Dung lượng disk thực phải có dự trữ.

## 19. Tính retention từ tổng độ trễ phát hiện và phản ứng

Gọi:

- **P**: thời gian lịch sử *trước mốc bắt đầu lỗi* cần điều tra.
- **D**: thời gian từ lúc lỗi bắt đầu đến khi phát hiện.
- **F**: thời gian từ lúc phát hiện đến khi người/hệ thống freeze ring.
- **M**: biên an toàn cho traffic bursts, clock skew và thao tác.

Yêu cầu giữ gần đúng:

\[
T_{\text{retention}} \geq P+D+F+M
\]

Ví dụ cần **10 phút trước lỗi**, alert mất **3 phút**, thao tác freeze mất **2 phút**, biên **5 phút**:

\[
T_{\text{retention}} \geq 10+3+2+5=20\ \text{phút}
\]

Nếu tốc độ ghi khi lỗi đạt **5 MB/s**, ngân sách tối thiểu để giữ 20 phút là:

\[
5\ \text{MB/s}\times 1200\ \text{s}=6000\ \text{MB}\approx6\ \text{GB}
\]

Phải thêm dự trữ cho rotation, other logs, filesystem và tốc độ ghi có thể cao hơn dự kiến. **Không dùng 600 MB ring** trong ví dụ khi yêu cầu là 20 phút ở tải đỉnh: nó chỉ giữ khoảng 2 phút trong kịch bản đó.

Với dumpcap duration-based, giữ **N×duration** thời gian danh nghĩa nhưng storage có thể tăng đáng kể; cần **giới hạn disk/alerts** độc lập. Nếu phối hợp size/time, điều kiện file-size đạt trước sẽ **làm retention co lại**.

## 20. Sizing theo đơn vị, file count và disk reservation

| Thiết kế | Giới hạn danh nghĩa | R=1 MB/s | R=5 MB/s |
| --- | --- | --- | --- |
| 12 file × 50 MB | ~600 MB | ~10 phút | ~2 phút |
| 16 file × 250 MB | ~4 GB | ~66 phút | ~13 phút |
| 16 file × 500 MB | ~8 GB | ~133 phút | ~27 phút |
| 20 file × 60 giây | ~20 phút | ~1.2 GB | ~6 GB |

Các cột này là **tính toán minh họa theo tốc độ ghi không đổi**. File size/retention thực phải đo; định nghĩa MB và đơn vị của dumpcap có thể khác; các file có overhead. Một file 500 MB cũng làm **thời gian mở/đọc/di chuyển** chậm hơn và tăng khả năng copy dang dở khi sự cố.

### Ràng buộc vận hành bắt buộc

1. Dùng **filesystem/volume được phê duyệt**, tránh đầy root volume hoặc đè lên dữ liệu ứng dụng.
2. Giới hạn **free space reserve** cho OS, database, container log và các chức năng tối quan trọng.
3. Theo dõi **capture process sống, số file, dung lượng, tốc độ rotate, available bytes, CPU/I/O, dropped packets**.
4. Có **thời hạn ngừng capture và xóa theo retention policy**.
5. Kiểm tra **traffic spike/failover** có làm ring overwrite sớm hơn detection delay không.
6. Không dùng **external storage không mã hóa hoặc network share không được quản lý** để lưu packet data.
7. Capture **trên cả hai hops** chỉ khi thật cần; hai bản ghi có thể chứa dữ liệu nhân đôi và tạo thêm I/O.

## 21. Có hai kiểu mất dữ liệu khác nhau

**Overwritten history**: ring chạy đúng nhưng file cũ bị thay trước khi incident được freeze. Khi đọc PCAP, không còn khoảng thời gian cần điều tra.

**Packet capture loss**: công cụ/OS/driver không theo kịp packet rate, dẫn đến packets không có trong file dù thời gian tệp có bao phủ incident. Hệ điều hành và công cụ có thể báo **packets dropped by kernel/interface** sau capture; số liệu tùy libpcap/OS.

| Hiện tượng | Nguyên nhân ứng viên | Cách phân biệt |
| --- | --- | --- |
| Không còn file trước t0 | Ring đã overwrite vì retention ngắn | File timestamp first/last, rotate count |
| Có file đúng giờ nhưng mất vài gói | Capture buffer/CPU/I/O/driver/sampling | Capture drop counters, NIC counters, đối chứng hai phía |
| Chỉ thiếu DNS mặc dù TCP có | BPF filter quá hẹp hoặc DNS đi DoH | Filter, actual resolver/proxy flow |
| TLS handshake bị cắt | Snaplen nhỏ, session resumed, wrong leg | Packet caplen/origlen, TLS provider, conn context |
| Capture không có traffic | Sai interface, wrong namespace, NAT, silent flow | Route/Pod/5-tuple, control sample |
| Capture bị truncated cuối file | Writer chưa flush hoặc copy active file | Stop có kiểm soát, validate file format |

**Một PCAP rỗng không đủ chứng minh “gói không đi qua mạng”**; đầu tiên phải chứng minh capture đúng interface, đúng filter, đúng thời điểm và có control traffic đi qua đã được nhìn thấy.

## 22. BPF filter và packet rate: cân bằng overhead và bằng chứng

Capture filter được xử lý ở tầng capture stack (tùy OS/kernel/offload). BPF giúp giảm số packets được đưa lên writer nhưng không miễn hoàn toàn chi phí NIC/driver nhận traffic. **Snaplen nhỏ** giảm bytes ghi nhưng không nhất thiết giảm số packet events hoặc CPU cho mỗi packet theo tỷ lệ tương ứng.

Ba mức scope ví dụ:

~~~text
Hẹp:
  tcp and host 198.51.100.20 and port 443
  → Nhẹ, nhưng mất DNS, ICMP PMTU và flow tới IP backup

Vừa:
  (host 198.51.100.20 and (tcp port 443 or udp port 443)) or icmp or icmp6
  → Giữ nhiều tín hiệu, nhưng ICMP scope có thể rộng

Rộng:
  (tcp port 443 or udp port 443 or port 53 or icmp or icmp6)
  → Thích hợp cửa sổ ngắn, nhưng có thể thu nhiều dịch vụ khác
~~~

**Không có một filter “đúng cho mọi lỗi”**: nếu nghi DNS, phải giữ DNS query/response; nếu nghi ICMP PMTUD, phải giữ thông điệp ICMP liên quan; nếu nghi TCP RST, không lọc **chỉ SYN**. Đối với flow nhiều backend IP hoặc HTTP proxy, ưu tiên hiểu topology trước khi chọn capture filter.

### Kiểm tra filter trước khi canh lâu

Trong lab được cấp quyền, chạy thử với **-c N** và xem:

- Có thấy **control TCP handshake** hoặc một request synthetic được cho phép không?
- Có lẫn traffic quá nhiều người dùng khác không?
- Có đủ IP family (IPv4/IPv6), tags (VLAN) và đúng port/protocol không?
- Một packet cần phân tích có bị snaplen truncation không?
- Captured packet/s, bytes/s và dropped counters có trong giới hạn dự kiến không?

Sau đó mới bật vòng xoay dài hạn theo change plan.

## 23. Buffer và flush: tăng tính bền không có nghĩa loại hết loss

Trong ví dụ tcpdump, **-B 4096** yêu cầu kernel capture buffer; hiệu lực phụ thuộc libpcap/OS và quyền. **-U** yêu cầu kiểu ghi packet-buffered/flush thường xuyên hơn trên bản hỗ trợ, giúp giảm dữ liệu chưa được ghi khi dừng nhưng có thể làm tăng số lần I/O.

Đánh đổi:

- **Buffer nhỏ**: dễ drop khi spike/CPU scheduler bận.
- **Buffer lớn**: chịu burst tốt hơn nhưng dùng RAM, vẫn có thể drop khi disk/CPU không theo kịp lâu.
- **Flush rất thường xuyên**: có thể tăng I/O và ảnh hưởng disk latency.
- **Snaplen lớn**: nhiều dữ liệu hữu ích hơn nhưng tăng bytes/CPU/PII risk.
- **Capture nhiều interfaces cùng lúc**: tăng overhead và duplicate observations.

**Không dùng -B thật lớn như “chữa mọi capture drops”** nếu bottleneck là disk throughput, libpcap decode overhead, NIC PPS hoặc host CPU. Đo hiệu năng capture dưới tải tương tự, không chỉ thử lúc hệ thống nhàn.

## 24. Hiểu thống kê khi tcpdump kết thúc

Sau khi dừng có kiểm soát, tcpdump có thể báo:

~~~text
120000 packets captured
135000 packets received by filter
15000 packets dropped by kernel
~~~

Đây là **ví dụ minh họa**, và **không phải mọi phiên bản hiển thị cùng field/semantics**. Đặc biệt:

- **captured**: số packets đưa vào output/capture theo công cụ.
- **received by filter**: cách đếm tùy OS/libpcap, có thể không so trực tiếp với captured nếu có buffering.
- **dropped by kernel**: reports từ capture path; không nhất thiết bằng **network interface rx_dropped**, không tự xác định hop loss.
- **dropped by interface**: có thể được báo riêng trong một số môi trường; không luôn available.

**Capture loss là vấn đề chất lượng bằng chứng**. Nếu tỷ lệ drop đáng kể khi incident, đừng khẳng định “Server không gửi SYN-ACK vì PCAP không có” chỉ từ một file đã biết bị mất packets. Tăng scope quan sát hoặc capture hai phía hợp lý hơn là viết kết luận chắc chắn.

## 25. pcap, pcapng, timestamps và format metadata

**PCAP** và **PCAPNG** là định dạng capture thường dùng nhưng khác metadata. PCAPNG có thể chứa nhiều interface descriptions, comments và metadata capture được tool ghi; PCAP cổ điển có các hạn chế khác. Khả năng ghi/đọc và naming phụ thuộc tool/version.

Phải bảo toàn:

- **UTC start/end time** của từng file và timezone/local time setting.
- **Link-layer type**: Ethernet, Linux cooked capture, raw IP, 802.11...
- **Snaplen** và khả năng packet bị cắt (captured length vs original length).
- **Capture interface và direction**, namespace/node, kernel/network offload.
- **TCP/UDP 5-tuple**, IP family và NAT mapping.
- **Time precision** (microseconds/nanoseconds nếu tool cung cấp), clock sync.
- **Tool name/version, BPF filter, live capture drop stats**.

Một capture từ **-i any** có thể dùng **cooked link type** thay Ethernet và không hiển thị VLAN/MAC như capture NIC trực tiếp. **Không chuyển đổi format hoặc ghép file** trước khi giữ bản raw nguyên gốc cùng checksum.

## 26. Phân biệt thời điểm packet với thời điểm lỗi được ghi log

Một log **HTTP timeout at 10:00:05.000** thường là **kết thúc deadline**, không phải lúc packet đầu tiên sai. Ví dụ:

~~~text
10:00:00.000  Client starts request, start timeout=5s
10:00:00.010  TCP SYN sent
10:00:01.010  TCP SYN retransmission
10:00:03.010  Another SYN retransmission
10:00:05.000  Client logs timeout
~~~

Khi xem PCAP chỉ trong **10:00:04–10:00:06**, ta có thể bỏ lỡ **SYN đầu tiên và các retransmissions ban đầu**. Vì vậy trigger t0 từ log cần trừ đi **request start, connect timeout, retry policy** và khoảng lịch sử pre-event. Với TLS read timeout, phải xem **TCP established, ClientHello, server response** đã diễn ra trước deadline.

Sự cố có thể bắt đầu **trước cả lúc request thất bại** vì pool cạn, DNS cache hết hạn, BGP convergence hoặc CPU/disk pressure. Retention nên có baseline đủ so **trước/sau thay đổi**, không chỉ một packet cuối.

## 27. Freeze đúng lúc: không để ring ghi đè bằng chứng sau cảnh báo

Quy trình tối thiểu khi nhận cảnh báo:

1. **Ghi UTC event time**, hostname/service, client/proxy/backend, source IP:port nếu có và request/trace ID.
2. Xác định **writer process chính xác** và tên các file ring nó đang quản lý, không kill theo tên công cụ trên cả host.
3. Nếu policy cho phép, giữ **vài giây sau lỗi** để thấy recovery/SYN retrans/FIN/RST; thời gian post-event phải **ngắn hơn thời gian còn lại trước khi ring overwrite t0**.
4. **Dừng writer có kiểm soát**, để công cụ đóng file/ghi buffer và in capture statistics.
5. Kiểm tra **file cuối có thể mở**, danh sách file và timestamps thực.
6. Chuyển các tệp capture **đã đóng** sang kho sự cố được kiểm soát, ghi checksum và metadata.
7. **Không tự bật lại ring trên cùng filename set** trước khi đã bảo toàn bản cần giữ; writer mới có thể overwrite.
8. Khôi phục monitoring ở chế độ khác theo runbook nếu cần tiếp tục quan sát.

Ví dụ với **process ID đã được xác định chính xác**, được owner cho phép:

~~~bash
# Trong session đang chạy foreground: dùng Ctrl-C để dừng có kiểm soát.
# Nếu chạy dưới process manager: dùng stop chính thức của service.
# Chỉ khi runbook cho phép và PID đã xác minh:
sudo kill -INT 12345
~~~

**12345 chỉ là PID minh họa, không được copy vào hệ thống thật**. SIGINT thường cho tcpdump cơ hội flush/close, nhưng behavior tùy công cụ và process manager; **không dùng kill -9/SIGKILL** làm thao tác mặc định vì file cuối có thể thiếu flush/trailer/metadata và không có summary dropped packets.

Nếu writer vẫn đang mở file cuối, **copy file đang thay đổi** có thể tạo ảnh chụp không nhất quán. Ưu tiên stop/freeze theo hỗ trợ chính thức; nếu bắt buộc dùng snapshot filesystem hoặc capture agent hot-rotate, phải kiểm thử tính nhất quán trước và ghi giới hạn.

## 28. Cảnh báo tự động và freeze: tránh cuộc đua với vòng xoay

Một monitoring trigger có thể là:

~~~text
10:00:00  Một synthetic request timeout > 3 s
10:00:03  Alert rule chuyển sang firing
10:00:08  Automation nhận alert
10:00:11  Chụp metadata và kiểm tra ring coverage
10:00:15  Stop/freeze writer được phê duyệt
10:00:20  Copy các closed PCAP files + tạo manifest/checksum
~~~

**Không đồng bộ hóa bằng cách chỉ ghi “alert received at 10:00:08”**: cần mốc **test request bắt đầu, packet đầu tiên, deadline và alert evaluation**. Độ trễ monitoring có thể gồm scrape interval + evaluation interval + Alertmanager grouping + delivery + worker scheduling.

### Pseudocode mô hình, không phải script production

~~~text
on_alert(event):
    assert(event.source is authorized)
    save(event.start_time_utc, request_id, target, error)
    verify_capture_writer_and_current_retention()
    optionally_record_short_post_event_window()
    gracefully_stop_exact_writer_using_approved_control()
    verify_capture_files_closed_and_readable()
    preserve_all_files_covering_required_window()
    record_sha256_and_readonly_manifest()
    notify_security_and_incident_owner()
~~~

Một automation dừng capture có thể được trigger nhầm bởi transient alert hoặc malicious input; **phải có quyền hẹp, rate limit, idempotency và kiểm thử rollback**. Không tạo logic kill tất cả processes hoặc xóa vòng xoay dựa trên timestamp không đáng tin.

## 29. Tính time-to-overwrite tại lúc alert, không chỉ lúc triển khai

Một ring cỡ 600 MB ở tốc độ ghi 1 MB/s giữ xấp xỉ 10 phút. Nhưng nếu lỗi làm packet rate/retries tăng đột ngột đến 5 MB/s, **toàn bộ lịch sử có thể quay hết trong khoảng 2 phút**.

Nếu detection delay là 90 giây, còn 30 giây để người vận hành stop/freeze, cần **đánh giá alert-to-freeze SLO** như một thành phần của hệ thống quan sát. Bản thân sự cố tạo nhiều retrans/trace traffic có thể **ăn mòn khoảng giữ** đúng lúc cần nhất.

Các guardrails:

- Khi capture bytes/s tăng vượt ngưỡng, cảnh báo **retention estimate below P+D+F+M**, không chỉ disk free.
- Theo dõi số lần rotation và **oldest packet timestamp** thực, không chỉ file count.
- Trigger freeze **sớm** nếu interval còn lại nhỏ; theo owner, cân nhắc hy sinh post-event ngắn để giữ pre-event.
- Với sự cố cần điều tra nhiều ngày, không giữ vòng nhỏ một mình: cân nhắc **hệ thống remote capture/metadata retention** có thẩm quyền.

## 30. Kiểm tra, kiểm kê và xác thực tệp capture

Sau khi **writer đã dừng và file đóng**, với quyền đọc:

~~~bash
ls -lh /secure/captures/incident/
sha256sum /secure/captures/incident/*

# Nếu bộ công cụ Wireshark đã cài:
capinfos /secure/captures/incident/network-example.pcapng

# Đọc 20 bản ghi đầu từ một PCAP được chọn:
tcpdump -nn -tttt -c 20 \
  -r /secure/captures/incident/one-closed-file.pcap
~~~

**Không coi ls/stat mtime là thời gian packet đầu/cuối**: mtime thay đổi theo writer/copy; dùng **capinfos hoặc reader** để xem capture timestamps và link type. Không mở toàn bộ file lớn bằng GUI rồi kết luận “không lỗi” khi parser chỉ hiển thị vài giây đầu.

Kiểm tra:

- Tổng số file và **file nào chứa t0** theo packet timestamps.
- **Dấu hiệu truncation**: original packet length > captured length, malformed packet vì snaplen.
- **PCAP/PCAPNG validity**; file cuối có bị incomplete do SIGKILL/IO fail không.
- **Sequence/time gaps** giữa file rotations: rotation có thể có gaps ngắn; cần biết writer behavior.
- **Overlaps/duplicates** nếu capture nhiều interfaces hoặc mirror.
- Tool version, timezone, filter, snaplen, packet loss report đã ghi vào manifest.

**Không đổi tên/xóa tệp gốc** cho tới khi bản chứng cứ thô được hash và lưu đúng quyền. Các thao tác trim/merge/redact để chia sẻ phải tạo **bản dẫn xuất** và giữ checksum mapping về bản gốc.

## 31. SHA-256 và chain of custody: kiểm chứng tính toàn vẹn, không chứng minh nguồn

Ví dụ PowerShell (đúng Windows/Npcap capture folder đã được kiểm soát):

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\SecureCaptures\one-closed-file.pcapng'
Get-Item -LiteralPath 'C:\SecureCaptures\one-closed-file.pcapng' |
  Select-Object FullName, Length, LastWriteTimeUtc
~~~

Ghi **SHA-256, kích thước file, tool version, source host/interface, start/end packet time, time synchronization state, người thu và nơi lưu**. SHA-256 giúp phát hiện **file bị thay đổi giữa hai lần kiểm tra**, **không tự chứng minh** file được thu trên host/giờ được khai báo hoặc packet không bị chỉnh trước khi hash.

Trong môi trường compliance, chain of custody có thể yêu cầu **nhật ký truy cập, chuyển giao, chữ ký số, kho WORM hoặc quản lý chứng cứ** riêng. Không tự gán “forensic-grade evidence” chỉ vì đã chạy sha256sum.

### Lưu ý bảo vệ dữ liệu

- Đặt permissions **chỉ nhóm incident/security được phép đọc**, nơi lưu có mã hóa phù hợp.
- Không đưa **payload HTTP plaintext, cookies, API tokens, DNS nội bộ, địa chỉ khách hàng** lên ticket/chats công khai.
- Redact/pseudonymize **theo bản dẫn xuất**, giữ bản gốc trong kho hạn chế nếu chính sách yêu cầu.
- Thiết lập thời hạn xóa/retention, quyền xóa, và lưu ý **filesystem snapshots/backups** có thể còn chứa dữ liệu sau khi xóa bản chính.
- PCAP không phải ảnh chụp vô hại: nhiều ứng dụng vẫn gửi **HTTP, DNS, LDAP, MQTT, SMTP, FTP** không mã hóa hoặc metadata nhạy cảm.

## 32. Phân tích các file xoay vòng theo thứ tự thời gian thực

Một thư mục có thể chứa:

~~~text
ring0   first_packet=09:58:14  last_packet=09:58:43
ring1   first_packet=09:58:43  last_packet=09:59:15
ring2   first_packet=09:59:15  last_packet=09:59:44
ring3   first_packet=09:59:44  last_packet=10:00:11
...
ring11  first_packet=09:57:47  last_packet=09:58:14
~~~

Đây là **ví dụ giả định sau khi ring đã quay vòng**. File **ring11 có thể chứa thời gian cũ hơn ring0**. Không sort theo số suffix để khẳng định thứ tự thời gian. Dùng **first/last packet timestamps** của từng file và loại trừ clock jumps, writer restart và copy artifacts.

Đối với một incident **10:00:03** và request bắt đầu **09:59:58**, cần chọn **ring3** và có thể **ring2** để giữ request setup/DNS/proxy connection đã diễn ra trước đó. Nếu có ring4 post-event, giữ nếu policy cho phép.

### Khi đọc nhiều file

- **Tạo bản làm việc**, không sửa file evidence gốc.
- Dùng **capinfos** để lấy first/last packet times, **tshark/tcpdump -r** để lọc một TCP/UDP flow.
- **mergecap** có thể ghép các tệp dưới dạng dẫn xuất nếu tool/link types phù hợp; phải giữ metadata và ghi bản gốc nào tạo bản merged.
- Không dùng file mtime hoặc filename đơn thuần để suy start/end.
- Nếu file sau rotation có **hole**, xem writer timing, file I/O stalls và capture drops; không tự điền giả bằng packet timestamps.

## 33. Đồng bộ thời gian ở hai điểm capture

Nếu client capture ghi SYN lúc **10:00:00.100**, server capture ghi SYN nhận lúc **09:59:59.800**, không có nghĩa packet “đi ngược thời gian”. Có thể **clock skew 300 ms**.

~~~bash
timedatectl status
date -u
~~~

~~~powershell
w32tm /query /status
Get-Date -AsUTC
~~~

**Get-Date -AsUTC** khả dụng tùy PowerShell version; với Windows PowerShell 5.1 có thể dùng **(Get-Date).ToUniversalTime()**. **timedatectl** có thể không có trong minimal container. Điều cần ghi là **clock source/sync status và độ lệch ước lượng**, không chỉ gọi một lệnh.

Khi đồng hồ lệch, so **TCP sequence/ACK/flow tuple trên cùng hop, elapsed intervals, request IDs** và dùng capture start/end đã hiệu chỉnh cẩn trọng. Đừng suy network one-way delay bằng phép trừ timestamps của hai host **khi chưa biết clock error bound**.

## 34. Metadata cần thu cùng PCAP để không mất ngữ cảnh

~~~text
Incident ID, UTC t0 và source alert:
Capture host, role (client/proxy/backend/gateway):
OS/kernel, libpcap/tcpdump/dumpcap version:
Interface name/index/link type, namespace/Pod/node:
VLAN/VXLAN/VPN overlay và NAT/forwarding path:
Capture BPF, snaplen, buffer/flush parameters:
Rotation mode -C/-W hay -G, dumpcap -b settings:
Start/stop UTC, oldest/newest packet timestamps:
Per-file size, SHA-256, first/last packet, file count:
Dropped by capture/kernel/interface counts nếu báo:
Clock/NTP status, timezone, time synchronization caveats:
Actual source/destination IP:port và IP family:
DNS answers, hostname, route, proxy/LB upstream host:
TCP connection attempts/HTTP request IDs, retries:
App/proxy/backend logs and relevant counter deltas:
Who froze/transported files, storage ACL/retention:
Known gaps, truncated packets, filter exclusions:
~~~

Một PCAP file **không tự chứa tất cả những thông số này**. Nếu không giữ metadata, người phân tích sau đó có thể nhầm host capture, interface, timeout hoặc route selection, dẫn tới root cause sai.

## 35. TCP handshake: nhìn SYN, SYN-ACK, ACK qua hai điểm

Ví dụ một kết nối mới tới HTTPS:

~~~text
09:59:59.980  Client 192.0.2.10:53120 → Server 198.51.100.20:443  SYN
10:00:00.005  Server 198.51.100.20:443 → Client 192.0.2.10:53120  SYN,ACK
10:00:00.006  Client 192.0.2.10:53120 → Server 198.51.100.20:443  ACK
10:00:00.015  Client → Server  TLS ClientHello
~~~

Nếu PCAP trước lỗi ghi **SYN đầu, SYN retransmissions nhưng không SYN-ACK**, các giả thuyết gồm **forward loss**, server không nhận, server không trả, **return path** chặn SYN-ACK, capture filter/interface sai hoặc capture drops. **Một PCAP phía client không phân biệt các cơ chế ấy**.

Nếu server PCAP cũng thấy SYN và **phát SYN-ACK**, trong khi client không thấy, nghi đường về hoặc policy/NAT. Nếu server **không thấy SYN** mà capture source chứng minh SYN đã được phát ở wire-level point phù hợp, khoanh vùng chặng giữa hai điểm nhưng vẫn xét capture limitations.

Lệnh đọc offline minh họa:

~~~bash
tcpdump -nn -tttt -r /secure/captures/incident/one-closed-file.pcap \
  'tcp and host 198.51.100.20 and port 443'
~~~

**-tttt** hiển thị timestamp định dạng con người theo timezone của máy đọc; cần chuẩn hóa UTC. **-r** đọc file đã thu, không capture mới.

## 36. RST và FIN: ai đóng kết nối? không suy từ một cờ

Trong PCAP, **RST** nghĩa một TCP endpoint hoặc middlebox đã gửi reset theo cơ chế TCP. **FIN** thường thể hiện đóng kết nối có thứ tự. Nhưng phải hỏi:

- RST từ **IP source nào** trên đúng TCP hop? Có NAT/LB/proxy không?
- RST xảy ra **sau ClientHello**, sau timeout hay ngay khi SYN?
- Có **ACK/seq tương thích** với stream, hay packet bất thường?
- **TCP timestamp/TTL/window** có khác traffic trước đó không? Các thuộc tính chỉ là gợi ý, không định danh tuyệt đối source.
- Server app logs có **intentional close/reject** không?
- Capture tại cả hai đầu có xác nhận packet RST đi qua?

Một proxy có thể gửi RST trên **client-facing connection** sau khi một **upstream connection khác** timeout. Nếu chỉ xem IP/port của client, người vận hành có thể đổ lỗi proxy “đột nhiên reset” mà không thấy hậu quả ở backend.

**Không khẳng định gói RST do server sinh chỉ vì IP source là IP server**: NAT/firewall có thể inject hoặc translate; cần trace điểm quan sát và log tương quan.

## 37. Retransmission, Duplicate ACK và SACK: dấu hiệu cần ghép

TCP có thể phát lại khi sender không nhận ACK kịp. Trong Wireshark:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
~~~

Đây là **display filters/analysis annotations theo phiên bản Wireshark**, không phải capture filters và không phải bằng chứng pháp chứng tuyệt đối. Dữ liệu mất, reorder, duplicate capture, window scaling, offload hoặc packet bị lọc/truncated có thể làm heuristic sai.

Khi xác định một chặng:

1. Chọn đúng **TCP stream/5-tuple**.
2. Đọc **sequence number ranges và ACK/SACK** theo thời gian.
3. Ghi **thời điểm retrans** và **RTT** đã biết trong flow.
4. Đọc TCP stack counters/ss -ti ở host (nếu được phép) để kiểm tra state.
5. Đối chiếu **điểm gửi và điểm nhận** để phân biệt mất data, mất ACK hay capture gap.

**Không đồng nhất HTTP retries với TCP retransmissions**: retry ở HTTP/gRPC có thể sinh **request attempt hoặc connection mới**, làm tăng traffic và tạo vòng overload.

## 38. DNS gián đoạn: query, response, retry và cache

Một lỗi **UnknownHostException**, DNS timeout hoặc sai IP chỉ xảy ra vài lần mỗi giờ có thể do:

- Resolver/forwarder không phản hồi trong một số windows.
- **DNS UDP response bị mất** hoặc query UDP chuyển sang TCP sau truncation.
- DNS cache positive/negative TTL và record rotation.
- Split-horizon DNS, VPN change, client resolver switching.
- IPv4 A và IPv6 AAAA có TTL/answers khác.
- DNS-over-HTTPS/DoT không hiển thị plaintext trên UDP/53.

~~~text
09:59:58.100  Client → DNS 10.20.0.53 UDP/53 query A api.example.test
09:59:59.100  Client → DNS 10.20.0.53 UDP/53 retry query
10:00:00.100  Client logs DNS timeout
10:00:00.120  Resolver logs forward timeout to upstream
~~~

Ví dụ trên không chứng minh lỗi ở upstream cho tới khi **resolver egress capture/log** có evidence; client capture chỉ thấy **không có DNS reply tới client**. Nếu **DNS negative cache** trả NXDOMAIN tức thì, có thể không thấy network query trong cửa sổ lỗi vì **kết quả từ cache**.

Khi nghi DNS, filter cần bao gồm DNS traffic **tới resolver thực** và cả TCP/53 nếu fallback:

~~~bash
tcpdump -i ens5 -nn -s 512 -c 100 \
  'host 10.20.0.53 and port 53'
~~~

**10.20.0.53 là ví dụ**. Không giữ toàn bộ DNS queries của mọi users nếu không cần; đó có thể là dữ liệu hành vi riêng tư.

## 39. TLS gián đoạn: PCAP không đồng nghĩa log trust/hostname

Nếu client TCP established rồi phát **ClientHello**, có thể quan sát:

- ClientHello có được gửi tới **đúng TLS leg**?
- Server có trả **ServerHello**/TLS alert/FIN/RST không?
- Handshake có **delay lớn** so với baseline không?
- Connection dùng **TLS 1.2/1.3** hoặc **QUIC/HTTP3**?
- SNI có xuất hiện theo phiên bản/cấu hình không? ECH/proxy có thể làm nó khác dự kiến.

**TLS 1.3 mã hóa phần lớn handshake sau ServerHello**, bao gồm certificate payload trên wire trong nhiều trường hợp. Không thể luôn đọc certificate chain/SAN/PKIX từ PCAP chưa giải mã. Cần **JSSE/proxy/server TLS logs**, certificate inspection bằng công cụ hợp lệ và request ID.

Ví dụ:

~~~text
Client PCAP: TCP established → ClientHello → server sends encrypted flight
Java log:    PKIX path building failed
Server log:  client closed/received certificate_unknown alert
~~~

Phần nguyên nhân trust nằm ở **JVM TrustManager/PKI**, không tự suy từ TCP packet timing. Không bật insecure TLS, xuất session secrets hay key log file để giải mã PCAP ngoài chính sách; **bảo mật capture và trust material là hai kiểm soát riêng**.

## 40. QUIC/HTTP3: đừng chỉ bắt TCP/443

Một browser hiện đại có thể kết nối **QUIC trên UDP/443** trong khi TCP/443 hoạt động tốt. Khi QUIC bị chặn hoặc mất packet, ứng dụng có thể fallback sang TCP/TLS với latency tăng, tạo lỗi gián đoạn khó nhận diện.

Các điểm:

- BPF cần có **udp port 443** nếu câu hỏi liên quan QUIC/HTTP3.
- QUIC dùng **connection IDs**, packet numbers và loss recovery riêng, không có **TCP SYN/SYN-ACK** hoặc tcp.analysis.retransmission.
- QUIC payload được mã hóa; decoding đầy đủ có thể cần context/keys theo quy định.
- **NAT rebinding/migration** có thể đổi 5-tuple nhưng vẫn cùng logical QUIC connection.
- Proxy/load balancer UDP policy và route có thể khác TCP/443.

**Một PCAP chỉ có TCP/443 không đủ kết luận “client chưa kết nối”** nếu app thực dùng UDP/443. Cần ghép browser/client protocol negotiation/HTTP3 telemetry và server UDP logs.

## 41. PMTUD và MTU: packet nhỏ tốt, packet lớn treo

VPN, IPv6, overlay/VXLAN, IPsec hoặc cloud path có thể có **Path MTU** nhỏ hơn link LAN. Triệu chứng:

~~~text
TCP handshake: OK
GET /health (nhỏ): HTTP 200
Download lớn/TLS flight lớn: timeout
TCP: retransmission cùng sequence region
ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big có thể thiếu/chặn
~~~

Nếu filter chỉ **tcp port 443**, PCAP sẽ **không lưu** ICMP liên quan Path MTU. Khi được phê duyệt, có thể thêm **icmp or icmp6** theo scope, cùng captures ở sender/receiver và route MTU/MSS.

**ICMPv6 Packet Too Big** rất quan trọng cho PMTUD; không tắt/chặn toàn ICMPv6 như cách “làm sạch” capture. Một số ICMP packets có embedded original IP header/ports và có thể không match BPF host filter theo outer ICMP header; cần kiểm thử filter.

**Không tự chỉnh MTU/MSS clamp** chỉ vì payload lớn timeout; còn có proxy body limits, server application stalls, window scaling, congestion hoặc disk IO. Dùng bằng chứng phản hồi ICMP/PMTU, TCP MSS và kết quả thử có kiểm soát.

## 42. NAT, SNAT và connection tracking trong lỗi ngắn

Khi client đi qua NAT/proxy:

~~~text
Client:   192.0.2.10:53120  → 198.51.100.20:443
After NAT source:
          203.0.113.80:62001 → 198.51.100.20:443
~~~

Các capture ở hai điểm dùng **5-tuples khác nhau**. Cần:

- NAT mappings/state theo UTC time window.
- Public/source IP pool và ephemeral ports đã dùng.
- TCP SYN/RST từ client và NAT egress/return.
- Firewall/cloud flow logs theo translated address.
- Conntrack table pressure, port allocation failures, idle timeout/reuse nếu có evidence.

Nếu chỉ một phần clients hoặc destinations lỗi ngẫu nhiên trong giờ cao điểm, **SNAT port exhaustion** là giả thuyết quan trọng nhưng không được kết luận chỉ từ số lượng TIME_WAIT lớn. Đối chiếu **NAT allocation failures, mappings, port pool usage và tỷ lệ new connections/s**.

Không thay ephemeral port range, NAT timeout hoặc flush conntrack để thử mà không có owner/approval; thay đổi có thể ngắt nhiều flows đang tốt.

## 43. Proxy và service mesh: capture đúng TLS/TCP leg

Một yêu cầu từ browser tới backend qua ingress và sidecar:

~~~text
Leg #1  client → ingress :443       TLS/TCP or QUIC
Leg #2  ingress → service proxy     TCP/TLS khác
Leg #3  sidecar → backend :8080     TCP riêng hoặc local socket
Leg #4  backend → DB               Connection khác
~~~

Nếu client logs **HTTP 503**, PCAP leg #1 có thể chỉ thấy **TLS application data** rồi response, không chỉ ra backend unhealthy. Cần **ingress access log response origin, selected upstream_host, upstream_cx_connect_fail, retries** và, khi phù hợp, capture leg #2/#3.

Nếu backend log **không thấy request**, không mặc định packet bị mất giữa proxy và backend: proxy có thể **local reply 503 vì no healthy upstream**, policy deny hoặc pending overflow trước khi có upstream connection.

**Không capture plaintext local hop** nếu không có quyền truy cập dữ liệu ứng dụng; lựa chọn capture **encrypted/masked metadata** có thể đủ khi câu hỏi là TCP reset/retrans.

## 44. Kubernetes: Pod IP, node IP và CNI path thay đổi

Lỗi gián đoạn có thể chỉ xảy ra khi backend Pod được reschedule:

- Pod IP mới, **NetworkPolicy/EndpointSlice** cập nhật trễ.
- CNI route hoặc eBPF map cũ.
- Cross-node VXLAN MTU/fragmentation khác same-node.
- Load balancer/sidecar còn giữ connection tới endpoint bị xóa.
- Host NIC không có errors nhưng **Pod veth/CNI dataplane drop**.

Chọn **capture tại đúng Pod/network namespace và node hosting Pod khi incident**, ghi node/Pod UID, PodIP, Service VIP, backend endpoint, CNI version nếu được owner cung cấp. Nếu chỉ capture host ens5, overlay encap có thể khiến filter **host PodIP** không match do outer IP header; cần hiểu tunnel decapsulation và driver BPF matching.

Một ring capture ở node A không thấy packet tới node B chưa chứng minh “Kubernetes không gửi”: Pod có thể đã chuyển node hoặc proxy chọn backend khác. Liên kết với **request ID, upstream_host, EndpointSlice changes và rollout events**.

## 45. Windows/macOS: công cụ và quyền thu gói

Trên Windows, nhiều môi trường dùng **Wireshark/Npcap + dumpcap**. Một cú pháp minh họa:

~~~powershell
# Chỉ liệt kê giao diện khi đã cài công cụ:
dumpcap -D

# Chọn đúng index theo -D; dùng một dòng để dễ copy:
dumpcap -i 2 -f "tcp port 443" -s 192 -b duration:60 -b files:20 -w "C:\SecureCaptures\rolling.pcapng"
~~~

**Index 2 là giả định**, không đảm bảo đúng adapter trên hệ thống thật. Npcap privileges, driver capture access và Windows Defender/EDR policies có thể giới hạn chức năng. Không tắt EDR để bật capture.

Trên macOS, các interface như **en0, utunN, lo0** có thể chứa inner/outer VPN traffic; định danh bằng các lệnh hệ thống có quyền và capture metadata. **tcpdump** trên macOS có thể có options/semantics khác Linux, nhất là timestamp, buffer, capture interfaces và file rotation. **Không mang nguyên mọi flag Linux sang một bản BSD/macOS mà không xem help/version và thử trên lab.**

### Không tự động tạo quyền thu gói diện rộng

Một capture process có thể cần quyền đặc biệt vì đọc network interfaces. Sử dụng **capabilities, group/ACL hoặc delegated privileges** được tổ chức phê duyệt; không tạo tài khoản root chung, không đặt capture output world-readable và không thu lưu lượng người dùng không liên quan.

## 46. Khi PCAP có đúng thời gian nhưng không thấy flow, hỏi sáu câu

1. **Đúng host/namespace/interface?** Traffic có thể đang đi qua NIC khác, Pod khác, VPN tunnel hoặc backend mới.
2. **Đúng IP/port sau NAT/proxy?** 5-tuple thực có thể khác client log.
3. **Filter có match IPv4/IPv6/encapsulation?** Một BPF host IP cũ không thấy IP mới.
4. **Capture có drop/overflow?** Packet có thể không được ghi dù interface đã thấy.
5. **Flow có thật sự phát sinh?** App có thể hit local cache, fail trước DNS, bị rate limit trước socket, hoặc dùng connection đã mở.
6. **Thời điểm/clock đúng?** Request bắt đầu trước alert, timeout log ở cuối, writer files bị overwrite hoặc host clocks lệch.

Chỉ sau khi các câu này được đối chiếu bằng **control traffic, route/flow logs, request IDs và capture diagnostics**, một capture “không có SYN” mới là bằng chứng hỗ trợ cho giả thuyết app chưa gửi packet hoặc packet không đi qua điểm quan sát.

**Không bịa mất gói ở hop X vì không thấy trong PCAP X**. Nói rõ “không quan sát được packet tại điểm X với filter, time window và capture loss giới hạn như đã khai báo” nếu chưa có bằng chứng mạnh hơn.

## 47. Kiểm tra nhanh chất lượng file trước khi phân tích nội dung

| Kiểm tra | PASS khi | Nếu FAIL thì |
| --- | --- | --- |
| Đúng tool/format | Reader mở được PCAP/PCAPNG | Xem writer stop, truncation, version |
| Bao trùm pre-event | Oldest packet trước request start/baseline | Ring overwrite hoặc start muộn |
| Bao trùm incident | Có file chứa đúng UTC t0 | Kiểm tra clock, source alert và naming |
| Có control packets | Một flow đã biết được capture đúng | Xem interface/BPF/namespace |
| Drop rate được ghi | Có capture counters hoặc ghi rõ unknown | Không suy “packet vắng mặt = không tồn tại” |
| Snaplen đủ câu hỏi | TCP header/options hoặc metadata cần thấy | Thu lại nếu có thể; không phục hồi từ file đã cắt |
| NAT map/leg rõ | Biết source/destination thực tại capture | Đối chiếu proxy/NAT/server logs |
| Permission/retention | Raw file được bảo vệ | Không chia sẻ file nếu policy chưa rõ |
| Checksum file đóng | Có SHA-256, size và custodian | Freeze/validate trước copy/analyze |

Nên lập **quality summary** đi kèm PCAP. Nếu **không có event vì capture bắt đầu sau lỗi**, báo thẳng **UNOBSERVED**; không dùng file tốt sau lỗi để kết luận root cause ở trước lỗi.

## 48. Một sơ đồ ngắn về quan sát hai đầu

~~~mermaid
sequenceDiagram
    participant C as Client PCAP
    participant N as Network/NAT/Firewall
    participant S as Server PCAP
    Note over C,S: Cùng TCP leg, đồng bộ UTC và 5-tuple sau NAT
    C->>N: TCP SYN t0
    N->>S: SYN t0+...
    S-->>N: SYN-ACK t1
    Note over C,N: Nếu C không thấy SYN-ACK, kiểm tra return hop
    N--xC: Return bị chặn hoặc chưa quan sát được
    C->>N: SYN retransmission t2
    Note over C,S: Capture drop, clocks và offload vẫn là giới hạn
~~~

Sơ đồ chỉ một kịch bản, không phải kết luận mặc định. Khi có NAT, source IP:port server thấy khác client; khi có proxy, đây có thể là **hai TCP sessions** chứ không thể đối chiếu SYN sequence trực tiếp. Muốn biết gói biến mất ở đâu, cần **đặt captures ở hai phía cùng hop** và có đủ chứng cứ rằng thời gian/interface/filter hoạt động.

## 49. Tình huống A — Alert đến muộn, ring đã ghi đè t0

**Bối cảnh:** Ring **12×50 MB**, ghi trung bình 1 MB/s, giữ khoảng 10 phút. Client timeout lúc 10:00 nhưng monitoring gom cảnh báo và người vận hành freeze lúc 10:17. Các file cũ nhất bắt đầu từ 10:07.

**Kết luận đúng:** PCAP còn lại **không chứa incident lúc 10:00**; không thể viết “không phát hiện packet loss nên mạng tốt”. File rotation có thể đã hoạt động **đúng thiết kế**, còn **retention/detection SLO chưa đáp ứng**.

**Hành động:** xác minh oldest/newest packet timestamp, alert evaluation/grouper delays, bytes/s thực; thiết kế tăng capacity/giảm latency alert/auto-freeze theo approval. Trong báo cáo ghi **Evidence unavailable: pre-event overwritten**, không suy root cause từ capture sau lỗi.

## 50. Tình huống B — Burst làm retention co từ 10 phút xuống 2 phút

**Bối cảnh:** Vẫn ring 600 MB, trong giờ bình thường ghi 1 MB/s, nhưng sự cố tạo retries và PPS tăng khiến ghi 5 MB/s. Alert-to-freeze 3 phút. Sau sự cố, tệp đầu tiên chỉ cách lúc freeze 2 phút.

**Cơ chế:** vòng xoay theo **kích thước**, retention bằng bytes/tốc độ ghi và **co lại khi tải tăng**. Điều này có thể xảy ra đúng lúc cần capture nhất.

**Đối chứng:** file sizes/rotation count/first packet times, capture bytes/s và TCP retrans/retry rates. Nếu chỉ nhìn **số file=12** sẽ tưởng giữ 12 phút, sai.

**Khắc phục quan sát:** sizing theo **peak R và P+D+F+M**, cảnh báo retention estimate, ưu tiên dừng nhanh sau trigger. Không tăng dung lượng vô hạn lên root filesystem.

## 51. Tình huống C — tcpdump -G/-W kết thúc trước khi lỗi xuất hiện

**Bối cảnh:** Operator dùng **tcpdump -G 60 -W 10** tin rằng nó sẽ quay 10 file suốt 24 giờ. Sau khoảng 10 rotations, process thoát; incident xảy ra 3 giờ sau và không có file liên quan.

**Cơ chế:** ở các bản tcpdump thường dùng, **-W cùng -G giới hạn số file/rotations rồi thoát**, không phải perpetual ring kiểu **-C/-W**.

**Bằng chứng:** command line thực, tcpdump version/help, process exit timestamp, số file cuối, monitoring process liveness. Không kết luận tcpdump “crash” chỉ vì không còn process.

**Sửa:** chọn **-C/-W size ring** hoặc **dumpcap duration/files**, kiểm thử vòng ghi đè và giám sát writer sống. Nếu cần script quản lý timed files, phải được review để không xóa nhầm chứng cứ.

## 52. Tình huống D — Đọc tệp ring theo suffix gây sai thứ tự

**Bối cảnh:** Sau nhiều vòng ghi đè, operator xem **ring0, ring1, ... ring11** rồi giả định ring0 cũ nhất. Nhưng t0 nằm trong ring3, ring11 chứa packets cũ hơn ring0.

**Cơ chế:** tên slot **không đại diện thứ tự thời gian** sau wrap-around. File mtime cũng có thể thay bởi copy/restore.

**Đối chứng:** dùng **capinfos hoặc reader** xem first/last packet timestamps từng file, kiểm tra clock jumps, reader decode/linktype. Sắp xếp theo actual packet time rồi mới dựng TCP timeline.

**Rủi ro:** ghép flow sai thứ tự có thể khiến nhìn thấy “RST trước SYN” dù chỉ do files bị đọc theo tên.

## 53. Tình huống E — Snaplen 96 B làm thiếu TLS SNI

**Bối cảnh:** Ring được cấu hình **-s 96** vì chỉ muốn headers. Sau alert về TLS hostname mismatch, kỹ sư tìm SNI trong PCAP nhưng ClientHello bị truncated; Wireshark không decode được extension.

**Kết luận đúng:** **Không thấy SNI do dữ liệu chưa được lưu đủ**, không phải chứng minh client không gửi SNI.

**Bằng chứng:** captured length so với original length, snaplen metadata, BPF, TLS version/ClientHello length, client JSSE/proxy TLS logs. Nếu cần điều tra SNI tương lai, xin phép chọn snaplen lớn hơn vừa đủ hoặc thu TLS metadata từ endpoint, không mặc định **-s 0** toàn production.

**An toàn:** tăng snaplen làm tăng khả năng lưu dữ liệu nhạy cảm; phải cập nhật sizing/retention và data governance.

## 54. Tình huống F — Có file đúng giờ nhưng capture drop cao

**Bối cảnh:** TCP flow bị timeout lúc 10:00:12, PCAP phía server không có SYN. Nhưng tcpdump summary báo **packets dropped by kernel** tăng đáng kể trong phút đó; NIC/softirq bão hòa.

**Giải thích:** thiếu SYN có thể do **capture path mất packet**, không được dùng để khẳng định client không gửi hoặc firewall chặn trước server.

**Đối chứng:** BPF/filter thực, control traffic captured, kernel capture drops, per-core softirq, NIC rx_dropped, capture phía client/gateway, server TCP SYN counters. Capture từ nhiều điểm có thể bổ sung nhưng phải tránh tăng overhead lúc sự cố.

**Khắc phục:** giảm scope BPF, tối ưu snaplen, điều chỉnh capture buffer phù hợp, quan sát I/O và CPU với approval; **không tự động xem capture drop đồng nhất với wire packet loss**.

## 55. Tình huống G — DNS timeout 3 giây xảy ra một lần mỗi giờ

**Bối cảnh:** API Java thỉnh thoảng gặp DNS timeout. Vòng PCAP chỉ lọc **tcp port 443**; không có DNS packets nên người vận hành nói “DNS server không được gọi”.

**Vấn đề bằng chứng:** BPF đã **loại port 53**; DNS còn có thể nằm trong cache/DoH/DoT hoặc proxy. PCAP không thể chứng minh DNS query chưa phát.

**Cách điều tra:** một capture vòng mới có phạm vi **client↔resolver UDP/TCP 53** khi được phép, đồng thời log cache hits/misses, resolver forward path và app name-service behavior. Ghép query ID/source port/response/time. Nếu client gửi query 2 lần không có response, cần capture resolver để phân biệt request không tới hay response không về.

**Không sửa:** chuyển toàn hệ thống sang public resolver hoặc giảm DNS TTL theo phỏng đoán; có thể làm mất private DNS/split-horizon.

## 56. Tình huống H — Đổi IP backend làm BPF bỏ sót flow lỗi

**Bối cảnh:** Service api.example.test có IP A là 198.51.100.20, IP B là 198.51.100.21 sau failover. Ring BPF cố định **host 198.51.100.20** từ sáng; lỗi chỉ xuất hiện khi DNS trả IP B.

**Cơ chế quan sát:** capture được thiết kế cho **IP cũ**, không phải service dynamic endpoint. Không thấy SYN tới B vì filter không match, dù client có thể đã phát.

**Bằng chứng bổ sung:** DNS A/AAAA answers và TTL theo thời điểm, proxy upstream_host, route, connection logs, ring filter và capture tại backend B. So failover event/healthcheck với lỗi.

**Hướng thiết kế:** chọn capture scope theo set IP/current backend discovery hoặc protocol/port hẹp trong window được phê duyệt; đánh đổi quyền riêng tư/disk. Đừng dùng hostname trong BPF rồi giả định tool tự cập nhật khi DNS đổi.

## 57. Tình huống I — TLS ClientHello đến server nhưng một backend trả alert

**Bối cảnh:** Cùng FQDN, client lúc TLS OK, lúc **SSLHandshakeException**. Ring phía client cho thấy SYN/SYN-ACK/ACK, ClientHello; các lần lỗi kết thúc bằng TLS alert sau khi được route tới backend IP B.

**Giả thuyết:** TLS policy/certificate/SNI/ALPN của backend B khác A; vẫn còn khả năng proxy TLS termination hoặc rule theo source khác.

**Đối chứng:** correlate client connection tuple, LB selected backend, **server/JSSE/Envoy TLS logs**, negotiated versions/cipher/cert identity và deployment/rotation. Với TLS 1.3, không cố đọc certificate chain từ PCAP chưa giải mã nếu nó đã được mã hóa.

**Khắc phục đúng:** sửa TLS configuration/certificate consistency theo PKI/ingress owner; **không tắt hostname verification hoặc bật cipher yếu** chỉ để tránh lỗi ngẫu nhiên.

## 58. Tình huống J — Proxy gửi RST sau upstream timeout

**Bối cảnh:** Client PCAP thấy RST có source IP proxy sau 2 giây. Operator kết luận proxy “làm rớt TCP ngẫu nhiên”. Nhưng proxy access log của cùng request ID có **upstream timeout** tới backend B trước khi đóng downstream connection.

**Cơ chế ứng viên:** RST trên client-facing TCP là **hậu quả của upstream timeout**; còn điểm nghẽn có thể ở backend worker/DB hoặc proxy→backend TCP path.

**Đối chứng:** proxy selected upstream_host, response code details/flags, upstream TCP leg ring, backend accepted/handler logs và thread/DB metrics. So timestamps, lưu ý proxy có thể tạo **hai TCP connections khác nhau**.

**Không sửa:** thay TCP keepalive hoặc network MTU toàn hệ thống chỉ vì thấy RST mà không kiểm tra upstream.

## 59. Tình huống K — Server gửi SYN-ACK nhưng client vẫn timeout

**Bối cảnh:** Client PCAP trước lỗi ghi SYN 3 lần không thấy SYN-ACK. Server PCAP **cùng TCP leg**, cùng sequence context và thời gian, thấy SYN đến rồi phát SYN-ACK; cloud route sau NAT không trả đúng đường.

**Cơ chế ứng viên:** **return routing/firewall/NACL/NAT state** trên chiều server→client. Client capture một mình không định vị được lỗi; capture server giúp khoanh vùng.

**Bằng chứng:** source/destination trước/sau NAT, effective route từ server tới translated source, security policies hai chiều, packet counters ở các chặng và capture drops/clock skew. Nếu AWS NACL stateless, kiểm tra **return destination ephemeral port**, không chỉ server TCP/443.

**Không sửa:** mở mọi TCP ports hoặc restart backend khi app chưa nhận HTTP request. Áp dụng change least privilege đúng policy owner.

## 60. Tình huống L — Gói nhỏ tốt, TLS/application response lớn treo

**Bối cảnh:** VPN kết nối, TCP handshake và GET /health nhỏ đều thành công. Khi ứng dụng tải file lớn, PCAP vòng trước lỗi ghi retransmissions cùng TCP byte range và client deadline hết hạn.

**Giả thuyết:** PMTU black hole do tunnel overhead/ICMP PTB bị chặn, nhưng cũng có thể **receiver ZeroWindow, proxy buffering, storage slow, application backpressure**.

**Vấn đề capture:** ban đầu filter chỉ TCP/443 nên không có ICMP *Fragmentation Needed* hoặc ICMPv6 *Packet Too Big*. Không có ICMP trong PCAP **không chứng minh ICMP bị firewall chặn**.

**Đối chứng:** bổ sung capture ICMP theo scope và quyền cho lần tái hiện; kiểm tra MSS/PMTU, packet size/DF, TCP advertised window, endpoint app/IO logs và hai điểm capture. Chỉ điều chỉnh MTU/MSS nếu đã có bằng chứng rõ và đánh giá blast radius.

## 61. Tình huống M — Browser dùng QUIC/UDP còn capture chỉ có TCP

**Bối cảnh:** Trình duyệt thỉnh thoảng tải trang chậm rồi tự hồi phục. Ring lọc **tcp port 443** cho thấy không có SYN trong vài lần lỗi, nhưng access log edge ghi HTTP/3/QUIC attempts.

**Cơ chế quan sát:** browser có thể thử **UDP/443** trước, gặp loss/block rồi fallback TCP/443. Ring cũ không chứa QUIC vì BPF loại UDP.

**Đối chứng:** thử hợp lệ với capture **udp port 443** có giới hạn, browser/edge protocol selection logs, LB UDP policy, NAT rebinding/connection IDs và source IP/port thay đổi. Không suy QUIC broken chỉ từ một TCP capture không có gói.

**Hành động:** sửa UDP path/policy hoặc HTTP3 config theo owner nếu được chứng minh, không vô hiệu QUIC/trình duyệt trên toàn tổ chức theo phỏng đoán.

## 62. Tình huống N — SNAT port pressure chỉ trong giờ cao điểm

**Bối cảnh:** Client HTTPS đi qua NAT gateway, lỗi TCP connect tăng vào đầu giờ khi hàng nghìn clients reconnect. Client ring thấy SYN retrans; NAT metrics báo **port allocation failures** trong đúng thời gian, trong khi server logs nhận ít SYN hơn.

**Cơ chế ứng viên:** **SNAT ephemeral port allocation pressure** hoặc NAT mapping limit; client SYN chưa chắc được dịch/gửi tới đích. Cần xác nhận log/metric đúng NAT resource và source/destination pool.

**Bằng chứng:** client:53120 tuple, NAT translated source port mapping, failed allocation count, new connections/s, server egress/ingress capture và NAT health. **TIME_WAIT nhiều không tự chứng minh SNAT cạn**; NAT có port allocation/timeout semantics riêng.

**Khắc phục:** connection reuse, NAT capacity/source IP design, rate smoothing hoặc egress architecture theo owner; **không flush conntrack** hoặc thêm public IP bừa bãi.

## 63. Tình huống O — Kubernetes Pod đổi node, ring chỉ bắt node cũ

**Bối cảnh:** Một Service có ba Pods, Pod backend B bị reschedule từ node1 sang node3. Incident sau rollout chỉ ảnh hưởng requests chọn B. Ring trên node1 tiếp tục chạy và không thấy TCP flow lỗi.

**Vấn đề:** điểm capture **không còn chứa Pod B**. Host NIC của node1 sạch là dữ liệu về **node1**, không chứng minh flow tới B không được gửi.

**Đối chứng:** Pod UID/IP/node timeline, EndpointSlice/xDS selected upstream_host, ring files ở node3 hoặc proxy upstream, CNI flow logs, port/policy sau rollout. Nếu BPF lọc **PodIP cũ**, capture còn bỏ sót dù tool nằm đúng node.

**Khắc phục quan sát:** thiết kế auto-discovery/rotation theo workload identity, mapping metadata đúng time window, không mở rộng capture mọi Pods nếu chưa cần/phê duyệt.

## 64. Tình huống P — VPN roaming và tunnel peer path gián đoạn

**Bối cảnh:** Laptop chuyển Wi-Fi sang mobile hotspot, VPN reconnect. Trong 15 giây đầu, app nội bộ timeout rồi tự hồi phục. Capture chỉ ở **physical Wi-Fi interface cũ**, không có gói sau khi đổi interface.

**Cơ chế quan sát:** capture được đặt sai interface sau roaming; cũng có thể route/BGP/DNS/peer underlay chưa converged. **Không có packet trên Wi-Fi cũ** là hành vi có thể bình thường.

**Đối chứng:** route/interface changes, VPN virtual IP, tunnel up/Child SA state, new physical NIC capture hoặc authorized **any** với giới hạn, DNS/time and app retries. So **inner tunnel** với **outer VPN packet** để phân biệt route vào tunnel và transport tới peer.

**Không sửa:** default route, split tunnel hoặc VPN security policy chỉ vì ring ở interface cũ trống; xác định actual egress trước.

## 65. Tình huống Q — Lỗi IPv6 bị filter IPv4 bỏ qua

**Bối cảnh:** API hostname trả A và AAAA. IPv4 hoạt động; một phần client chọn IPv6 và timeout. Ring lọc **host 198.51.100.20** (IPv4 A) chỉ cho thấy các request thành công, không thấy lỗi.

**Vấn đề:** IPv6 flow tới **2001:db8::20** không match IPv4 host filter. Proxy hoặc LB có thể có listener/routing/firewall IPv6 khác IPv4.

**Đối chứng:** actual A/AAAA, source/destination family và port, IPv6 route, TCP SYN/SYN-ACK, ICMPv6 PTB, server/LB dual-stack logs, snaplen/extension headers. **Không vô hiệu IPv6 hay xóa AAAA** chỉ vì capture IPv4 sạch.

**Hướng xử lý:** điều tra riêng family với BPF/snaplen/permissions hợp lệ và sửa theo kiến trúc dual-stack.

## 66. Tình huống R — App timeout nhưng PCAP không có packet loss

**Bối cảnh:** Vòng PCAP trước lỗi đầy đủ, TCP connection đã established; request đi tới proxy/backend và nhận ACK bình thường. Trong 3 giây, server **không phát dữ liệu response**; client timeout. Proxy/backend traces ghi backend worker chờ DB pool.

**Cơ chế ứng viên:** nghẽn **backend application/dependency**, không phải TCP packet loss. Một PCAP không thấy response trong thời gian chờ chỉ cho biết **server chưa phát response qua điểm capture**, không nói tại sao.

**Đối chứng:** request ID, backend handler start/end, worker queue, DB pool acquire wait, GC/logs, TCP receiver window, upstream retries; chọn đúng HTTP/TLS leg và timestamp. Nếu TLS encrypted, PCAP có thể thấy **application data records** nhưng không decode HTTP response; logs/traces giải thích nội dung.

**Không sửa:** NIC ring size, MTU, DNS hoặc firewall khi chứng cứ cho thấy backend chưa hoàn thành công việc. Điều chỉnh DB/app đúng owner sau khi xác định nguyên nhân giữ connection.

## 67. Cây quyết định: có đủ bằng chứng trước lỗi chưa?

~~~mermaid
flowchart TD
    A["Lỗi gián đoạn được báo lúc t_alert"] --> B["Ghi t_start/t_end thực và client cohort"]
    B --> C{"Ring writer có chạy trước t_start?"}
    C -->|Không| D["Chưa có pre-event PCAP; thiết kế capture sớm hơn"]
    C -->|Có| E{"Oldest packet còn trước t_start - baseline?"}
    E -->|Không| F["Ring overwrite / alert delay / high capture rate"]
    E -->|Có| G["Freeze và validate PCAP + dropped counters"]
    G --> H{"Đúng interface, BPF, snaplen, 5-tuple?"}
    H -->|Không hoặc thiếu| I["Capture coverage gap; không quy lỗi mạng"]
    H -->|Có| J{"Client phát SYN/DNS/UDP/TLS packets?"}
    J -->|Không| K["App/cache/route/proxy khác hoặc capture gap"]
    J -->|Có| L{"Peer có nhận và trả response?"}
    L -->|Chưa rõ| M["Thu log/capture phía peer, NAT/proxy mapping"]
    L -->|Có| N["So response return / RST / RTT / retrans"]
    L -->|Không| O["Forward path, policy, peer listener / sender"]
    D --> P["Tổng hợp độ tin cậy và gap"]
    F --> P
    I --> P
    K --> P
    M --> P
    N --> P
    O --> P
    P --> Q["Change được phê duyệt + nghiệm thu"]
~~~

**Nếu PCAP không bao phủ event, nhánh điều tra chuyển sang log/telemetry hiện có và cải thiện capture design.** Không mô tả thiếu dữ liệu như thể là một *negative test* hợp lệ. Có thể cần hai vòng capture nhẹ ở hai đầu nhưng phải đánh giá overhead, retention và privacy ở từng nơi.

## 68. Quy trình thực hành 24 bước cho lỗi ngẫu nhiên

1. **Định nghĩa triệu chứng**: DNS failure, TCP timeout/RST, TLS handshake, HTTP 5xx, gRPC deadline hay slow download.
2. **Ghi đúng t0/t_end và request start** theo UTC, kèm source client và endpoint/FQDN/IP:port.
3. **Phân loại tần suất**: vài giây mỗi giờ, theo tải, theo failover, theo region, theo protocol hoặc theo client cohort.
4. **Vẽ đường đi**: client → DNS/proxy/LB/NAT/VPN/mesh → backend và return path.
5. **Chọn capture point** dựa trên hop nghi vấn, bao gồm namespace/interface, IP family và outer/inner tunnel.
6. **Xác định quyền và phân loại dữ liệu**: owner, approval, nơi lưu mã hóa, thời gian retention và người được đọc.
7. **Chọn capture filter BPF** đủ rộng cho DNS/TCP/TLS/ICMP/UDP cần thiết nhưng loại unrelated traffic.
8. **Chọn snaplen** đáp ứng fields cần thấy, không mặc định full payload.
9. **Đo capture bytes/s và packets/s** trên workload đại diện, bao gồm kịch bản burst.
10. **Tính budget N×S/R** hoặc chọn duration/files, đối chiếu **P+D+F+M** và disk free reserve.
11. **Chọn tool/semantics**: tcpdump -C/-W cho size ring; dumpcap -b duration/files hoặc filesize/files cho ring tương ứng.
12. **Kiểm thử rotation** bằng vài file nhỏ trong lab, xác nhận overwrite thật, naming và process liveness.
13. **Theo dõi writer**: disk space, file count/size, oldest/newest packet, capture drop counters và CPU/I/O.
14. **Định nghĩa trigger**: timeout threshold, alert source, debounce, source identity, clock và cách freeze trước overwrite.
15. **Chạy capture chỉ trong window/phạm vi được duyệt**; không bật mọi network interfaces hoặc payload vô hạn.
16. **Khi lỗi xuất hiện**, ghi alert/request ID và giữ thêm post-event ngắn nếu còn retention budget.
17. **Dừng writer có kiểm soát** hoặc freeze theo agent/runbook được kiểm thử; tránh kill -9.
18. **Đọc lại tệp**: capinfos/tcpdump -r, verify first/last packet timestamps, file completeness, snaplen/truncation.
19. **Lưu SHA-256 và manifest** sau khi file đóng, kiểm tra quyền/copy consistency; không phân tích trực tiếp trên raw master.
20. **Đánh giá evidence quality**: wrong interface/filter/clock, overwritten history, dropped packets, NAT mapping, missing session reuse.
21. **Phân tích flow theo từng hop**: DNS, TCP SYN/SYN-ACK/RST/ACK, TLS, QUIC, ICMP PMTU và app timeline.
22. **Đối chiếu proxy/backend/cloud logs** theo request ID/5-tuple/t0, bác bỏ các giả thuyết không phù hợp.
23. **Kết luận có giới hạn**, phân biệt symptom, cơ chế trực tiếp, root cause và yếu tố khuếch đại (retries, pool saturation).
24. **Khắc phục có approval/rollback và nghiệm thu** ở đúng source cohort, sau đó xoá/bảo quản PCAP theo retention policy.

### Quy tắc dừng sớm

Nếu đã thấy PCAP **không còn thời điểm lỗi**, không tốn công soi hàng nghìn packets không liên quan: ghi **NOT CAPTURED** và dùng log còn lại, cải thiện ring. Nếu TCP handshake hoàn tất và backend app trace đã chứng minh DB wait, đừng tăng capture đến full payload chỉ vì chưa “thấy HTTP” trong TLS encrypted.

## 69. Mẫu báo cáo sự cố kèm ring capture

~~~text
Incident ID, owner, ticket/changelog:
Symptoms, first affected request and UTC t0:
Client cohort, source IP/port, FQDN/actual A/AAAA:
Protocol TCP/UDP/QUIC, target/proxy/backend IP:port:
Baseline and incident windows, request IDs:
Point of capture: host, NIC, namespace, node, tunnel side:
Tool name/version/libpcap, command or effective options:
Filter BPF, snaplen, capture buffer, output format/link type:
Ring rotation mode/limits, files and expected retention:
Measured R bytes/s, peak R, N, S, P, D, F, M:
Writer start/stop/health and trigger implementation:
Capture counters: captured/received/dropped/unknown:
Oldest/newest packet time and event coverage verdict:
Per-file timestamps, sizes, SHA256, storage custody:
Clock/NTP state and estimated skew between endpoints:
NAT mappings, proxy upstream_host and source translation:
Per-flow SYN/SYN-ACK/RST/ACK/retrans/ZeroWindow timings:
DNS query/response/TTL/cache/proxy context:
TLS ClientHello/ServerHello/alert and JSSE/proxy logs:
ICMPv4/v6 PMTUD and MTU-related packet evidence:
QUIC UDP/443 path/connection IDs if relevant:
Relevant NIC/TCP/conntrack/HTTP application counters:
Hypotheses tested, supporting evidence and falsifiers:
Data gaps: overwrite, wrong filter, snaplen, capture loss:
Direct mechanism / root cause if proven / uncertainty:
Remediation scope, approval, rollback and owner:
Post-fix client cohort tests and SLO/error rate:
PCAP retention/deletion and access compliance:
~~~

### Ví dụ kết luận chưa có pre-event evidence

> “Service ghi connect timeout lúc 10:00:03 UTC. Ring capture còn giữ packets từ 10:07:10 UTC vì alert tới sau 17 phút, trong khi retention thực dưới 10 phút. **Không có bằng chứng PCAP cho sự kiện 10:00**. Chưa thể quy lỗi cho firewall, route hoặc server. Cần dựa trên proxy/flow logs có sẵn và thiết kế lại dung lượng hoặc auto-freeze để bảo toàn pre-event ở lần tái hiện.”

### Ví dụ kết luận thu gói hỗ trợ return-path failure

> “Client phát SYN lúc 10:00:00.010 và retrans lúc 10:00:01.020. Server PCAP cùng flow/tuple đã quy đổi NAT nhận SYN và phát SYN-ACK, nhưng client PCAP không thấy SYN-ACK; cả hai captures không báo loss đáng kể, đồng hồ đã đối chiếu. Điều này **khoanh vùng bất thường trên return path giữa hai điểm quan sát**, cần kiểm tra firewall/NAT/route của chiều server→client trước khi thay ứng dụng.”

### Ví dụ kết luận lỗi ở ứng dụng

> “Trong cửa sổ incident, TCP handshake đã hoàn tất và server PCAP nhận request-bearing TLS data; không có retransmission bất thường trên upstream TCP leg. Backend trace cùng request ID ghi 2,8 s chờ DB connection trước khi tạo response; client timeout sau 3 s. **Ứng viên mạnh là backend DB pool wait**, PCAP không chứng minh network loss. Cần xác minh connection holding/leak trước khi tăng DB pool.”

## 70. Ma trận khắc phục đúng cơ chế và không phá chứng cứ

| Vấn đề đã xác định | Hướng xử lý | Rủi ro cần tránh |
| --- | --- | --- |
| Alert đến sau retention | Giảm detection delay, auto-freeze có kiểm soát, tăng budget | Tăng size làm đầy root |
| -G/-W dừng thay vì ring | Chọn -C/-W hoặc dumpcap -b files | Tin sai vòng xoay và bỏ lỡ incident |
| BPF thiếu DNS/ICMP/UDP | Chọn scope filter phù hợp câu hỏi | Thu quá nhiều PII/payload |
| Snaplen cắt ClientHello | Tăng snaplen tối thiểu hoặc dùng TLS logs | Thu full payload mọi users |
| Capture drops cao | Giảm BPF scope, chọn điểm khác, buffer/CPU/IO theo kiểm thử | Coi capture loss là wire loss |
| Clock skew làm thứ tự sai | Đồng bộ NTP/đo skew, dùng sequence/request ID | Tính one-way latency sai |
| File cuối không được flush | Graceful stop, validate, giữ raw | SIGKILL/copy active file |
| TCP SYN mất trên đường | Phân tích hai phía, route/NAT/firewall theo tuple | Mở Any/Any, reset toàn gateway |
| TCP ZeroWindow | Điều tra receiver/app read/backpressure | Tăng bandwidth không liên quan |
| DNS fail theo cache/TTL | Sửa resolver/cache/forwarder/record policy | Đổi DNS tùy tiện |
| TLS alert theo backend | Sửa SNI/cert/protocol/mTLS đúng PKI owner | Tắt validation hoặc cipher policy |
| QUIC UDP blocked | Sửa UDP path/HTTP3 policy nếu được duyệt | Vô hiệu QUIC toàn tổ chức |
| PMTUD black hole | Sửa ICMP/MTU/MSS có chứng cứ | Chặn toàn ICMPv6 |
| SNAT port exhaustion | Connection reuse/NAT pool/egress capacity | Flush conntrack hoặc public exposure |
| Pod reschedule thay route | CNI/discovery/EndpointSlice/capture placement | Tắt NetworkPolicy |
| Backend DB/GC stall | Sửa app/dependency, không đổ lỗi mạng | Nới capture payload hoặc retries vô hạn |

**Không bật Wireshark GUI giải mã toàn production, tắt TLS/EDR, mở firewall Any/Any, chạy iperf3 tải nặng hoặc tự kill mọi tcpdump/dumpcap process** để làm phép thử. Những bước này có thể gây outage, mất bằng chứng và vi phạm phân quyền.

### Tiêu chí nghiệm thu

1. **Vòng xoay tiếp tục chạy** trong đúng thời hạn và phạm vi, không dừng bất ngờ khi đạt file limit.
2. **Oldest packet timestamp** đáp ứng yêu cầu **P+D+F+M** ở traffic peak đã thiết kế.
3. **Disk/CPU/I/O/capture loss** dưới giới hạn; capture không làm SLO xấu hơn.
4. Đủ **request trước lỗi, trong lỗi và sau lỗi** khi chạy một test được phép trong lab.
5. **File đã đóng đọc được**, SHA-256/manifest/metadata đầy đủ, quyền và retention đúng.
6. Sau sửa root cause, **source cohort từng lỗi** có request/TCP/TLS/HTTP outcomes và error rate cải thiện.
7. Các cohort lân cận không bị mở quyền hoặc ảnh hưởng từ network/PKI changes.
8. Chỉ giữ PCAP đến hết thời gian được phép; báo cáo phân biệt **evidence observed** với **unknown**.

## 71. Bài tự luyện và gợi ý đáp án

### Bài 1 — Vì sao capture sau lỗi chưa đủ?

Một timeout diễn ra 09:00:03, alert đến 09:00:25 và người vận hành mới chạy tcpdump lúc 09:00:50. Lúc 09:00:52 ứng dụng hoạt động tốt. Có thể dùng PCAP mới để khẳng định lỗi lúc 09:00:03 do server không trả SYN-ACK không?

**Gợi ý:** không. **Không có pre-event packet evidence**. Cần ring chạy từ trước và freeze khi sự kiện xảy ra; PCAP sau đó chỉ mô tả thời gian đã quan sát.

### Bài 2 — Rotation và ring khác nhau thế nào?

Một cron chạy tcpdump tạo file mới mỗi 60 giây nhưng không xóa file cũ. Nó đã là bounded ring buffer chưa?

**Gợi ý:** chưa. Đó là **time rotation không giới hạn**, có thể làm đầy disk. Ring cần giới hạn số tệp/dung lượng và cơ chế ghi đè/xóa tệp cũ được kiểm thử.

### Bài 3 — tcpdump -C/-W

Theo semantics tcpdump thường dùng, **-C 50 -W 12 -w /secure/ring** tạo cơ chế gì?

**Gợi ý:** size-based ring khoảng **12 tệp × 50 triệu bytes**, tối đa cỡ 600 MB cộng overhead; writer tiếp tục bằng cách tái sử dụng slots. Không suy chính xác thời gian giữ từ số tệp.

### Bài 4 — tcpdump -G/-W

Một operator dùng **-G 60 -W 10** rồi tin rằng công cụ sẽ liên tục giữ 10 file trong nhiều ngày. Sai lầm ở đâu?

**Gợi ý:** với tcpdump thông dụng, **-W cùng -G giới hạn số rotated files rồi process thoát**. Dùng dumpcap time-based ring hoặc thiết kế khác được thử nghiệm.

### Bài 5 — Tính retention theo kích thước

Ring 16 tệp × 100 MB; capture ghi ổn định 2 MB/s. Lịch sử xấp xỉ bao lâu?

**Gợi ý:** tổng khoảng 1600 MB / 2 MB/s = **800 giây ≈ 13 phút 20 giây**, chưa tính overhead.

### Bài 6 — Retention khi tải đột ngột tăng

Ring 600 MB giữ 10 phút khi R=1 MB/s. Lúc incident R=4 MB/s. Thời gian lịch sử ước tính còn bao nhiêu?

**Gợi ý:** 600 / 4 = **150 giây = 2 phút 30 giây**. Cần sizing theo peak traffic và freeze kịp trước overwrite.

### Bài 7 — Công thức thời gian phát hiện và phản ứng

Cần 8 phút pre-event, detection delay 4 phút, freeze delay 3 phút và safety margin 5 phút. Retention tối thiểu cần hướng tới là bao nhiêu?

**Gợi ý:** **8+4+3+5 = 20 phút**. Cần đo oldest packet time thực và đánh giá peak capture rate, không chỉ tính file count.

### Bài 8 — Sizing disk ở tải đỉnh

Muốn giữ 20 phút ở capture write rate 3 MB/s. Ngân sách data tối thiểu khoảng bao nhiêu, chưa tính overhead/reserve?

**Gợi ý:** 20×60×3 = **3600 MB ≈3,6 GB** decimal, thêm dự trữ disk. Không gộp MB với MiB tùy tiện.

### Bài 9 — dumpcap duration/files

**-b duration:60 -b files:20** là chế độ gì và điểm yếu chính?

**Gợi ý:** ring khoảng **20 tệp × 60 giây** thời lượng danh nghĩa. **Không giới hạn cứng bytes**, có thể gây disk spike khi traffic tăng.

### Bài 10 — dumpcap filesize/files

**-b filesize:50000 -b files:12** đảm bảo được 12 phút history không?

**Gợi ý:** không. Size-based ring có retention phụ thuộc **bytes/s sau filter/snaplen**; verify đơn vị filesize và behavior bằng version đã dùng.

### Bài 11 — BPF và display filter

Một người viết **tcp.port == 443** trong tham số **-f** của dumpcap. Đây là cú pháp filter phù hợp không?

**Gợi ý:** không. **-f dùng capture BPF**, ví dụ **tcp port 443**; **tcp.port == 443** là Wireshark display filter.

### Bài 12 — Thiếu ICMP trong capture

Một download lớn treo, ring chỉ bắt **tcp port 443**. Không thấy ICMP Fragmentation Needed/PTB. Có thể kết luận firewall đang chặn ICMP không?

**Gợi ý:** chưa. **ICMP đã bị capture filter loại trước khi lưu**. Cần capture ICMPv4/v6 có giới hạn và đối chiếu PMTU/TCP evidence ở hai phía.

### Bài 13 — Snaplen

PCAP có snaplen 96 B, TLS ClientHello packet có original length 1200 B. Không thấy SNI extension trong file. Vì sao không thể suy client không gửi SNI?

**Gợi ý:** **capture truncation** đã loại phần lớn TLS payload. Có thể dùng TLS client/proxy logs hoặc điều chỉnh snaplen tối thiểu được phép cho lần sau; không dùng -s 0 mặc định.

### Bài 14 — Dynamic backend IP

BPF được tạo với **host 198.51.100.20**, sau failover DNS trỏ **198.51.100.21**. PCAP không thấy request tới IP mới. Đây có phải bằng chứng app không phát packet?

**Gợi ý:** không. **IP mới không match filter cũ**. Ghép DNS/proxy selected endpoint và thiết kế filter/placement phù hợp failover.

### Bài 15 — Gói không thấy tại điểm capture

PCAP server không có SYN nhưng công cụ báo **packets dropped by kernel** cao. Có thể khẳng định firewall chặn SYN trước server không?

**Gợi ý:** chưa. Gói có thể **bị mất trong capture path**. So NIC/capture counters, control traffic, BPF và capture client/gateway.

### Bài 16 — Source port sau SNAT

Client gửi 192.0.2.10:53120 tới server:443; sau NAT server thấy 203.0.113.80:62001. Bạn có thể lọc capture server bằng **host 192.0.2.10** rồi kết luận không có packet không?

**Gợi ý:** không. Ở server, actual flow có **translated source 203.0.113.80:62001**. Đối chiếu NAT mapping/flow logs với timestamp và connection tuple.

### Bài 17 — Thứ tự các file slot

Ring đã quay vòng nhiều lần. ring11 có timestamp 09:58, ring0 09:59. Có nên đọc từ ring0→ring11 như chronological order chắc chắn không?

**Gợi ý:** không. Tên slot **không biểu diễn thứ tự thời gian sau overwrite**; dùng first/last packet timestamp từ capinfos/reader.

### Bài 18 — Freeze sau alert

Vòng capture giữ 3 phút ở tải đỉnh; alert đến sau 2 phút 40 giây và kỹ sư muốn chờ thêm 90 giây post-event. Nguy cơ chính?

**Gợi ý:** **pre-event packets sẽ bị overwrite** trước khi freeze. Ưu tiên bảo toàn lịch sử với thời gian post-event ngắn có kiểm soát; cải thiện sizing và detection.

### Bài 19 — Dừng writer

Đang ghi ring PCAP, người vận hành định dùng **kill -9** rồi copy file cuối. Vì sao không nên là bước đầu?

**Gợi ý:** writer có thể chưa flush/close, file cuối incomplete và thiếu drop stats. Dừng qua **Ctrl-C/service stop/SIGINT đúng process** theo runbook được duyệt.

### Bài 20 — SHA-256

File đã đóng được hash SHA-256 và chép sang kho incident; hash khớp. Điều đó chứng minh được gì và chưa chứng minh gì?

**Gợi ý:** chứng minh **bytes không đổi giữa hai lần tính hash** trong phạm vi giả định. **Không chứng minh** PCAP được thu đúng host/time, không bị sửa trước khi hash hoặc đầy đủ mọi packet; cần chain-of-custody/metadata.

### Bài 21 — TCP SYN/SYN-ACK ở hai phía

Client capture thấy SYN và SYN retrans; server capture cùng hop thấy SYN đến và SYN-ACK phát. Client không thấy SYN-ACK. Phần mạng nào đáng nghi hơn?

**Gợi ý:** **đường về server→client** hoặc policy/NAT/capture gap giữa hai điểm. Kiểm tra return route, SG/NACL, NAT, đồng hồ và drop counters.

### Bài 22 — TCP RST và proxy

Client thấy RST với source IP proxy; proxy log cùng request ID ghi **upstream timeout**. Có thể khẳng định proxy là root cause và server khỏe không?

**Gợi ý:** không. RST downstream có thể là hậu quả của **upstream backend/network**; xem connection leg thứ hai, backend logs và proxy response origin.

### Bài 23 — DNS query không có response

Client PCAP ghi ba DNS queries UDP/53 tới 10.20.0.53, không thấy response và báo timeout. Đủ kết luận resolver không xử lý được query chưa?

**Gợi ý:** chưa. Query có thể mất trên forward path hoặc response mất return path. Cần capture/log tại resolver và kiểm tra filtering/capture drops; cũng xem cache/DoH nếu có.

### Bài 24 — TLS 1.3 và certificate

PCAP thấy ServerHello và application encrypted records nhưng không decode được server certificate. Có thể kết luận server không gửi certificate không?

**Gợi ý:** không. Với **TLS 1.3**, nhiều handshake messages sau ServerHello được mã hóa, và session resumption còn làm chuỗi handshake khác. Dùng TLS client/server logs trong phạm vi được cấp quyền.

### Bài 25 — QUIC thay TCP/443

Browser báo intermittent HTTP/3 failure, ring BPF chỉ **tcp port 443** và không thấy gói. Bạn nên mở rộng gì trước?

**Gợi ý:** xác minh actual protocol/edge logs và cân nhắc **udp port 443** filter có giới hạn; không tự khẳng định browser không phát request.

### Bài 26 — Hai capture bị clock skew

Client PCAP ghi SYN 10:00:00.100, server PCAP ghi SYN 09:59:59.900. Có thể tính one-way latency là −200 ms không?

**Gợi ý:** không. **Clock skew/timezone/sampling** cần kiểm tra. Đồng bộ UTC, ghi uncertainty; ghép 5-tuple/TCP sequence và elapsed durations.

### Bài 27 — Worker canh bắt gói làm đầy disk

Một ring đã dùng giới hạn 8 GB, nhưng đang chạy trên root filesystem chỉ còn 6 GB free và ứng dụng database lưu WAL trên cùng volume. Có nên bật để “chắc thu được chứng cứ” không?

**Gợi ý:** không. **Disk budget vượt free space**, có thể gây outage. Dùng volume riêng có quyền, giới hạn nhỏ hơn/điểm capture khác, alert disk free và phê duyệt capacity.

### Bài 28 — Viết kết luận có giới hạn chứng cứ

Sự cố TCP timeout lúc 10:00:03. Ring hiện có timestamps 09:59:00–10:00:10. PCAP phía client có SYN retries, không thấy SYN-ACK; dropped-by-kernel của client capture 0 theo công cụ, chưa có server-side capture, NAT logs hay effective return route. Viết kết luận đúng mức.

**Gợi ý:** “Ring PCAP bao phủ thời điểm lỗi và client đã phát SYN/retrans, chưa quan sát SYN-ACK trong capture phía client. Kết quả phù hợp tình huống **không nhận được phản hồi TCP** nhưng **chưa định vị** forward drop, server không trả, return path/NAT/firewall hoặc giới hạn capture. Cần ghép server/gateway capture, NAT mapping, TCP counters và route/firewall logs trước khi thay cấu hình.”

## 72. Ghi nhớ

**Lỗi gián đoạn thường biến mất trước khi người điều tra kịp mở tcpdump.** Muốn có bằng chứng, phải **capture trước khi lỗi xuất hiện**, tạo các tệp nhỏ **xoay vòng có giới hạn**, rồi **freeze kịp thời** để giữ lịch sử **trước–trong–sau lỗi**. Trong tcpdump, **-C kết hợp -W** thường tạo vòng theo kích thước; **-G kết hợp -W** có thể kết thúc sau một số rotations, **không phải vòng ghi đè chạy mãi**. Với dumpcap, **-b duration/files** hoặc **filesize/files** cung cấp cơ chế ring theo ngữ nghĩa riêng của công cụ. Luôn xác minh tool/version và phép thử rotation thực.

**Độ dài lịch sử phụ thuộc tốc độ ghi thực sau filter/snaplen, không phụ thuộc mỗi số file.** Sizing theo **P+D+F+M**, dùng traffic peak/burst, giám sát oldest packet time, disk usage, capture drop counters và process liveness. Một PCAP không thấy packet có thể do **history overwrite, sai interface/namespace, BPF quá hẹp, wrong NAT IP, snaplen cắt, capture drops, clock skew hoặc traffic chưa hề phát sinh**; không được coi “không quan sát được” là bằng chứng chắc chắn “không có”.

Đọc PCAP theo **timestamps thực** và đúng TCP/UDP hop; ghép với **DNS answers, TCP SYN/SYN-ACK/RST/ACK, retransmissions, TLS alerts, QUIC/UDP, ICMP Path MTU, proxy upstream logs và backend traces**. Nếu cần kết luận nơi mất gói, ưu tiên **hai điểm quan sát cùng hop** và kiểm tra giới hạn từng nguồn. **Bảo toàn file đã đóng, ghi metadata và SHA-256, phân quyền/mã hóa/redaction và retention theo policy**. Không dùng capture để tự ý thu secrets, không tắt TLS/EDR/firewall hoặc sửa route theo phỏng đoán; mọi remediation phải có owner, approval, rollback và nghiệm thu từ nguồn từng lỗi.
