# Chẩn đoán MTU, quyền bắt gói và container thiếu công cụ kiểm tra

## Mục tiêu bài học

Trong chương **Docker và container** thuộc mô-đun **NETWORK_TROUBLESHOOTING**, bài học này rèn quy trình chẩn đoán ba tình huống rất dễ bị nhầm lẫn:

1. **Gói TCP nhỏ đi được nhưng HTTPS, gRPC hoặc truyền dữ liệu lớn bị treo:** có thể liên quan MTU/Path MTU Discovery (PMTUD), encapsulation và MSS; cũng có thể là timeout tầng TLS/HTTP, không được mặc định là MTU.
2. **`tcpdump` báo “Permission denied/Operation not permitted”:** đó có thể là hạn chế Linux capabilities, user namespace, seccomp, container runtime hoặc điểm bắt gói; không phải bằng chứng đường mạng bị chặn.
3. **Trong container không có `ping`, `curl`, `ip` hoặc thậm chí `sh`:** đó thường là đặc điểm image tối giản/distroless, không phải DNS/IP của container đã hỏng; phải lựa chọn cách quan sát không làm thay đổi image sản xuất.

Bài nằm trong định hướng của dịch vụ **NETWORK_TROUBLESHOOTING**: bắt đầu từ triệu chứng và phạm vi tác động, đối chiếu DNS, IP, routing, TCP, TLS, HTTP, gói tin và log, rồi khoanh vùng bằng chứng thay vì sửa cấu hình theo phỏng đoán.

Sau bài học, bạn có thể:

- Vẽ được đường packet qua container network namespace, veth, Linux bridge, Docker NAT, host physical interface, overlay/tunnel và đích.
- Phân biệt **link/interface MTU**, **path MTU**, **TCP MSS**, IPv4 Don't Fragment (DF), IPv4 ICMP Fragmentation Needed và IPv6 ICMPv6 Packet Too Big.
- Tính payload ICMP cho phép thử MTU theo đúng IPv4/IPv6 header, lý giải overhead của VXLAN/VPN và tránh áp một MTU cố định cho mọi tunnel.
- Xác minh sự cố **PMTUD black hole** bằng kích thước packet, SYN MSS, TCP sequence/ACK, ICMP feedback, hai điểm packet capture và client/server logs.
- Phân biệt **CAP_NET_RAW** với **CAP_NET_ADMIN**, quyền root trong container, user namespace, rootless Docker, seccomp/AppArmor/SELinux và hạn chế file/PCAP storage.
- Chẩn đoán `tcpdump` lỗi quyền mà **không chạy mặc định `--privileged`**, không tắt seccomp và không thêm capability vượt nhu cầu.
- Dùng `docker inspect`, `docker network inspect`, `docker exec`, `ip`, `ss`, `tracepath`, `tcpdump`, `nsenter` hoặc debug container có phê duyệt đúng theo nơi thực sự chứa network namespace.
- Làm việc với image thiếu tool hoặc shell bằng logs, runtime metadata, host-side namespace diagnostics và công cụ debug **đã phê duyệt**, thay vì cài `apt`/`apk` vào container đang chạy.
- Phân biệt lỗi Docker bridge, rootless networking, Docker Desktop VM, overlay, Kubernetes/CNI và firewall ngoài host.
- Viết báo cáo theo cấp độ **Observed / Inferred / Unknown**, với bước thử bác bỏ giả thuyết, phạm vi thu thập dữ liệu và phương án xác minh cuối.

> **Quy tắc cốt lõi:** “Không ping được”, “không có tcpdump”, “gói lớn không đi được” là **ba loại quan sát khác nhau**. Không lấy lỗi công cụ/quyền/khả năng ghi file làm bằng chứng packet đã mất trên đường truyền.

## 1. Tình huống mở đầu: container gọi API nhanh với health check, treo khi tải lớn

Giả sử container ứng dụng `orders-worker` trên Docker Linux host gọi `https://api.example.com`:

- DNS giải được và kết nối TCP/443 thường hoàn tất.
- Lệnh lấy response nhỏ hoặc `/health` đôi khi thành công.
- Request gửi body lớn hoặc TLS handshake có certificate chain lớn lại timeout; packet capture ở host cho thấy nhiều TCP retransmission.
- Một kỹ sư chạy `docker exec orders-worker tcpdump ...` thì thấy `executable file not found`.
- Kỹ sư khác cài được `tcpdump` trong một container thử nghiệm, nhưng lệnh capture lại báo `Operation not permitted`.

Không có bằng chứng nào trong các dòng trên tự xác nhận “MTU chắc là 1500 đang sai” hoặc “Docker firewall làm rơi packet”. Cần tách **ba vấn đề độc lập**:

| Hiện tượng | Nhóm nghi vấn | Bước kiểm chứng đầu |
|---|---|---|
| Packet nhỏ OK, lớn timeout | MTU/PMTUD, MSS, tunnel overhead, TLS/HTTP flow | Thu packet sizes, MSS, ICMP/ICMPv6 PTB và điểm mất |
| `tcpdump` không tồn tại | Image tối giản/thiếu package | Đọc image/runtime metadata, dùng host-side hoặc debug container được phép |
| `tcpdump` tồn tại nhưng không được mở interface | Capability, userns, seccomp/LSM, interface, filesystem | Đọc quyền effective, lỗi chính xác, interface/namespace, policy owner |
| `ping` không tồn tại/không có quyền | Tool image hoặc CAP_NET_RAW, ping implementation | Không suy network unreachable; thử TCP/DNS bằng công cụ khác |
| Chỉ một đường qua VPN lỗi | Path MTU, routing, return path, policy khác | So direct path với VPN/overlay, đồng bộ endpoint captures |
| HTTPS nhận HTTP 413/403/504 | Phản hồi HTTP/proxy/application, không đơn thuần MTU | Đọc status, request ID, upstream logs và TCP/TLS timeline |

**Đích của điều tra:** xác định đoạn path bị ảnh hưởng, layer gây lỗi và phép đo nào có thể bác bỏ suy luận đó. Không “chữa” bằng `docker network rm`, giảm MTU toàn host, mở firewall toàn bộ hoặc `--privileged`.

## 2. Đường packet trong Docker: phải tìm đúng network mode

### 2.1. Ba lớp cần quan sát

Một container không có “một đường Ethernet thần kỳ”. Thường cần phân biệt:

- **Namespace bên trong container:** `eth0` hoặc interfaces khác, local IP, route, socket, DNS config.
- **Host/VM chứa Docker Engine:** veth peer, Linux bridge, forwarding/NAT/filtering/conntrack, physical NIC, overlay/VPN.
- **Các lớp ngoài host:** cloud security groups, router/firewall, load balancer, DNS resolver và remote endpoint.

Ví dụ cho Docker bridge trên Linux native:

```mermaid
flowchart LR
  A["Ứng dụng container<br/>netns: eth0"] --> V["veth peer trên host"]
  V --> B["Linux bridge<br/>bridge network"]
  B --> F["Host routing + NAT/conntrack<br/>iptables/nftables"]
  F --> N["Host NIC / VPN / Overlay"]
  N --> R["Firewall / Internet / Remote API"]
  R -. "ACK, ICMP PTB hoặc reply" .-> N
```

Sơ đồ là mô hình khái niệm. Docker có thể dùng userspace proxy hoặc mode khác; **host**, **none**, **macvlan**, **ipvlan**, **overlay**, **rootless** và Docker Desktop không tuân thủ cùng chuỗi veth-bridge-NAT.

### 2.2. Inventory network mode không sửa container

```bash
# Docker CLI phải nói với daemon/engine đúng môi trường.
docker context show

# Định danh container được giao kiểm tra.
docker ps --no-trunc

# Network mode, host PID của container, trạng thái process.
docker inspect --format \
  'name={{.Name}} mode={{.HostConfig.NetworkMode}} pid={{.State.Pid}} running={{.State.Running}}' \
  orders-worker

# Những network attachments (không xuất toàn bộ môi trường/secret).
docker inspect --format \
  '{{range $name, $net := .NetworkSettings.Networks}}network={{$name}} ip={{$net.IPAddress}} gateway={{$net.Gateway}} {{end}}' \
  orders-worker

# Chỉ xem network hiện được container gắn, khi đã xác minh tên:
docker network inspect app-net
```

Các tên như `orders-worker` và `app-net` chỉ là ví dụ. `docker inspect` đầy đủ có thể chứa biến môi trường, mount, labels hoặc dữ liệu nhạy cảm; ưu tiên `--format` xuất đúng trường cần. Nếu container stop, `State.Pid` thường không còn là một namespace PID có thể dùng để quan sát.

### 2.3. Những network modes cần phân biệt

| Docker network mode/driver | Đặc điểm quan trọng khi chẩn đoán | Bẫy |
|---|---|---|
| **bridge** trên Linux | Container có netns, veth/bridge; egress thường NAT/forward | `eth0` trong container khác `eth0` trên host |
| **host** | Container dùng network namespace của host trong mode tương ứng | Host route/socket/capture có thể là cùng namespace |
| **none** | Không có kết nối mạng do Docker tạo ngoài loopback theo mode | Thiếu external route không nhất thiết là firewall drop |
| **overlay** | Traffic liên host có thể bọc VXLAN hoặc encapsulation khác | Inner MTU phải xét overhead của underlay |
| **macvlan/ipvlan** | IP và datapath khác bridge/NAT thông thường | Không mặc định có veth peer/bridge Docker |
| **rootless engine** | Networking có thể qua user-mode stack như slirp4netns/pasta, tùy setup | Host-side veth/iptables/caps khác rootful Docker |
| **Docker Desktop** | Engine thường chạy trong Linux VM trên macOS/Windows | Host shell không trực tiếp thấy Linux VM netns/veth |

Không suy topology chỉ từ tên `eth0` hoặc prefix IP `172.17.0.0/16`. Docker networks tùy cấu hình; Kubernetes/CNI, Swarm/overlay và Desktop có các datapaths riêng.

### 2.4. Published port không phải container application port

Ví dụ:

```text
Client TCP -> Docker host:8443
                   |
             DNAT / forwarding / proxy (tùy cấu hình)
                   |
             Container:8080
```

Một packet khi vào host có dest port 8443; trong container sau mapping có thể là 8080. BPF filter ở container dùng `tcp port 8443` có thể **không match**. Với egress SNAT, source IP/port nhìn thấy ngoài host khác source trong container. Ghi rõ **tuple ở từng điểm**, không dùng một filter IP/port cho tất cả captures.

## 3. MTU, MSS và Path MTU: ba con số khác nhau

### 3.1. MTU trên interface

**MTU (Maximum Transmission Unit)** thông thường là kích thước tối đa của **packet lớp IP** có thể truyền trên một link/interface mà không cần phân mảnh IP trên đường cụ thể. Nó không bao gồm mọi loại header lớp 2 và không phải throughput/bytes per second.

Ví dụ Ethernet interface MTU 1500 có thể mang một IPv4 packet tổng cộng 1500 bytes (IPv4 header + TCP header + TCP payload), chưa tính Ethernet framing. Nhưng veth, bridge, VXLAN, VPN tunnel hoặc underlay đều có overhead và giới hạn riêng.

### 3.2. Path MTU

**Path MTU** là kích thước packet IP lớn nhất có thể đi qua đường từ nguồn tới đích **theo hình thức encapsulation thực** mà không cần fragmentation trên các hop thích hợp. Bằng trực giác, nó không thể lớn hơn giới hạn hiệu quả thấp nhất trên path.

Một interface `eth0 MTU=1500` **không chứng minh** toàn đường từ container qua VPN chỉ hỗ trợ 1500. Một tunnel có thể dùng outer IP/UDP/VXLAN/IPsec/WireGuard headers khiến payload bên trong phải nhỏ hơn.

### 3.3. MSS cho TCP

**Maximum Segment Size (MSS)** là lượng TCP payload tối đa trong một segment theo thỏa thuận TCP, liên quan tới PMTU và overhead IP/TCP. Với IPv4 không có options:

```text
IPv4 path MTU 1500:
  IPv4 header 20 bytes
  TCP header  20 bytes
  TCP MSS ≈ 1500 - 20 - 20 = 1460 bytes

IPv6 path MTU 1500:
  IPv6 base header 40 bytes
  TCP base header 20 bytes
  TCP MSS ≈ 1500 - 40 - 20 = 1440 bytes
```

MSS thực có thể thấp hơn do TCP/IP options, IPv6 extension headers, encapsulation, policy hoặc MSS clamping. Không suy MSS chính xác chỉ bằng phép trừ 40/60 trong mọi packet. TCP MSS option thường được quảng bá trong SYN; hai phía có thể đề xuất MSS khác nhau.

### 3.4. Điểm khác biệt sống còn

- **MTU 1500** không phải ứng dụng truyền tối đa 1500 bytes cho mỗi request.
- **MSS 1460** không phải kết nối chỉ truyền được một segment.
- **Path MTU nhỏ** không có nghĩa toàn bộ TCP traffic sẽ timeout: TCP có thể hoạt động nếu sender dùng segment phù hợp và PMTUD nhận feedback đúng.
- **TCP có throughput thấp** không đồng nghĩa MTU là nguyên nhân: window, cwnd, queue, CPU, application, TLS/HTTP cũng có thể giới hạn.

## 4. Encapsulation và overhead của overlay/VPN

### 4.1. Vì sao tunnel làm mất “không gian payload”

Một packet inner có thể được bọc:

```text
Outer Ethernet
  Outer IPv4/IPv6
    Outer UDP (nếu có)
      VXLAN / VPN headers
        Inner Ethernet/IP/TCP
          Application data
```

Nếu outer underlay IP MTU là 1500, inner packet không thể luôn là 1500 **cộng thêm header tunnel** mà vẫn vừa outer path; cần MTU nhỏ hơn hoặc cơ chế fragmentation/PMTUD thích hợp.

### 4.2. Ví dụ VXLAN overhead

Trong trường hợp VXLAN thông thường với outer IPv4 không có options:

```text
Outer IPv4 header = 20 bytes
Outer UDP header  =  8 bytes
VXLAN header      =  8 bytes
Inner Ethernet    = 14 bytes
--------------------------------
Overhead          = 50 bytes

Underlay IP MTU 1500 -> inner IP MTU tối đa khoảng 1450 bytes
```

Nếu outer IPv6:

```text
Outer IPv6 base   = 40 bytes
UDP               =  8 bytes
VXLAN             =  8 bytes
Inner Ethernet    = 14 bytes
--------------------------------
Overhead          = 70 bytes

Underlay IP MTU 1500 -> inner IP MTU tối đa khoảng 1430 bytes
```

Đây là **ước lượng với encapsulation cụ thể**, chưa tính VXLAN extensions, VLAN trên underlay (có thể thay đổi framing/layer-2 constraints), IPsec/WireGuard headers hay thiết kế tunnel phức tạp. **Không** đặt “mọi Docker overlay MTU=1450” từ phép tính này; phải kiểm tra engine/network driver, underlay MTU và options thực.

### 4.3. VPN và đường cloud

VPN client, WireGuard, IPsec/ESP, GRE, cloud overlay và service mesh datapath có overhead khác nhau. Một đường đã có một tunnel còn có thể thêm tunnel khác; MTU được quảng bá ở container không tự phản ánh **effective path MTU** đến remote endpoint. Chẩn đoán cần biết:

- Inner interface MTU (container/veth).
- Bridge/overlay interface MTU.
- Host egress interface hoặc VPN tunnel MTU.
- Underlay/bottleneck MTU, đoạn ECMP/link có giới hạn khác.
- IP family của outer tunnel, fragmentation policy và ICMP feedback.

## 5. PMTUD: packet lớn bị mất nhưng packet nhỏ vẫn OK

### 5.1. IPv4 DF và ICMP Fragmentation Needed

Với IPv4 packet có **Don't Fragment (DF)** set, router không thể forward packet qua link MTU nhỏ hơn mà không fragment. Router thường phải loại packet và trả **ICMP Destination Unreachable — Fragmentation Needed** (type 3, code 4), kèm thông tin MTU phù hợp.

```text
Container -> Host -> VPN -> Router [bottleneck MTU nhỏ]
   |                          |
   | ---- IPv4 DF, size 1500 ->X
   |                          |
   |<--- ICMP frag needed ----|
   |
   +-- TCP điều chỉnh packetization nếu feedback tới sender
```

Khi ICMP feedback bị chặn, không đi đúng đường về hoặc không được sender xử lý, dữ liệu lớn có thể retransmit lặp lại. Trường hợp này thường được gọi **PMTUD black hole**.

### 5.2. IPv6 Packet Too Big

IPv6 routers **không fragment packet khi forwarding**. Khi packet quá lớn để đi qua link, một router có thể trả **ICMPv6 Packet Too Big (type 2)** cho nguồn. Chặn loại ICMPv6 này có thể làm IPv6 path MTU discovery gặp vấn đề nghiêm trọng.

Không áp logic IPv4 DF bit lên IPv6; không nói “tắt toàn bộ ICMP/ICMPv6” là fix MTU. Ngoài ping/tracepath, cần nhìn ICMPv6 PTB, TCP MSS, packet sizes và TCP ACK timeline.

### 5.3. PLPMTUD và khác biệt implementation

Một số TCP stacks có cơ chế **Packetization Layer PMTUD (PLPMTUD)** hoặc MTU probing để phát hiện black hole dù ICMP không đủ tin cậy. Tuy nhiên **không mặc định mọi container/host/kernel đều bật và thành công với PLPMTUD**. Các sysctl và hành vi kernel còn phụ thuộc platform/implementation.

**Không** xem việc request cuối cùng thành công sau nhiều retransmits là chứng minh PMTUD tốt; có thể stack đã giảm segment size sau timeout, gây tail latency rất lớn.

### 5.4. Dấu hiệu nghi PMTUD black hole

- SYN/SYN-ACK/ACK nhỏ thành công, nhưng **TLS certificate flight, HTTP response body lớn hoặc upload lớn** bị đứng.
- Nhiều retransmissions của **cùng TCP sequence range và segment size tương tự**.
- Gói lớn rời điểm A nhưng không tới điểm B; gói nhỏ thì qua.
- Có ICMP IPv4 frag-needed/ICMPv6 PTB bị drop hoặc đi về đường khác.
- Lỗi chỉ xuất hiện khi đi **VPN/overlay/tunnel**, không gặp trên direct path cùng endpoint.
- Một flow ứng dụng tương tự qua route khác hoặc gói nhỏ hơn thành công.

Những dấu hiệu này **chỉ tạo giả thuyết**, vì TLS certificate/HTTP body lớn cũng có thể bị proxy size policy, application stall, WAF, timeout hoặc congestion ảnh hưởng. Cần bằng chứng kích thước packet và điểm mất.

## 6. Tính payload cho phép thử MTU: không nhầm kích thước

### 6.1. IPv4 ping với DF trên Linux

Nếu một đường thật có IPv4 IP MTU 1500 và dùng IPv4 header 20 B + ICMP Echo header 8 B:

```text
ICMP Echo payload = 1500 - 20 - 8 = 1472 bytes
```

Thử trên **host/container có công cụ và quyền phù hợp**, chỉ tới endpoint được phép:

```bash
# Ví dụ địa chỉ documentation, thay bằng đích lab/endpoint được phép.
ping -4 -M do -s 1472 -c 3 198.51.100.20

# Nhỏ hơn để so tương quan.
ping -4 -M do -s 1372 -c 3 198.51.100.20
```

`-M do` là tùy chọn Linux iputils liên quan DF/PMTU; không tương đương trên mọi bản BusyBox, Windows hay tool khác. Trên một số môi trường, ping dùng raw/dgram ICMP với quyền khác nhau. **Ping thất bại không chứng minh MTU**: ICMP Echo có thể bị policy chặn hoặc rate-limited; một kết quả thành công chỉ kiểm chứng **đường đi của probe đó**, chưa chắc TCP/443 cùng route/QoS/ECMP.

### 6.2. IPv6 Echo kích thước tương ứng

Với IPv6 base header 40 B và ICMPv6 header 8 B:

```text
IPv6 MTU 1500 -> ICMPv6 Echo payload ≈ 1500 - 40 - 8 = 1452 bytes
```

Một phép thử minh họa:

```bash
ping -6 -s 1452 -c 3 2001:db8:20::20
```

Địa chỉ `2001:db8::/32` dùng cho tài liệu. IPv6 có semantics về fragmentation/MTU khác IPv4, và ICMPv6 Echo thành công/thất bại không đủ một mình để định vị PTB black hole. Đọc **packet sizes, ICMPv6 Packet Too Big, route và capture**; đừng suy từ test này rằng mọi TCP/IPv6 flow mang được 1500 B.

### 6.3. `tracepath` có thể hỗ trợ nhưng không phải bằng chứng tuyệt đối

```bash
# Chỉ dùng nếu tool có sẵn và endpoint được phép.
tracepath -n 198.51.100.20

# Với nhiều bản, -p chọn port probe; không phải TCP handshake.
tracepath -n -p 443 198.51.100.20
```

`tracepath` thường dùng UDP probes/ICMP feedback để gợi ý PMTU; firewall có thể block responses, ECMP có thể chọn route khác TCP application và tool output phụ thuộc OS/version. Không đọc một dấu `pmtu 1500` thành kết luận mọi TCP paths đều dùng 1500.

### 6.4. Bộ kích thước probe cần ghi thành bảng

| Probe | Payload | Kích thước IPv4 giả định | Quan sát | Giới hạn |
|---|---:|---:|---|---|
| Echo nhỏ | 1200 B | 1228 B | Thành công/thất bại thực | ICMP policy và route |
| Echo giữa | 1372 B | 1400 B | So tương quan | IPv4 options nếu có |
| Echo lớn | 1422 B | 1450 B | So tương quan | Không tự xác nhận TCP MSS |
| Echo sát 1500 | 1472 B | 1500 B | So tương quan | DF/fragmentation tool semantics |

Dùng tăng/giảm kích thước có kiểm soát, không spam probes. Nếu phép thử gây ảnh hưởng hoặc bị policy chặn, chuyển sang TCP capture/endpoint telemetry thay vì tiếp tục quét ICMP.

## 7. TCP MSS và SYN: định hướng điều tra packet lớn

### 7.1. MSS được quảng bá khi bắt tay

Trong TCP SYN và SYN-ACK, mỗi phía có thể công bố **MSS option** cho dữ liệu mà nó muốn nhận. Một middlebox có thể **clamp MSS** để tránh packet inner vượt MTU của VPN. Nếu kiểm tra capture từ giữa connection, bạn có thể **không thấy SYN/MSS** nên không thể tự suy MSS đã thỏa thuận.

Ví dụ:

```text
Container client SYN:
  MSS=1460, WS=7, SACK permitted
Host egress over tunnel:
  MSS có thể được clamp thành 1360 (nếu policy có)
Server SYN,ACK:
  MSS=1360
```

Số chỉ minh họa; mỗi chiều có MSS riêng và chiều dữ liệu cần được đọc đúng. **MSS clamp không được tự áp dụng cho mọi TCP flow và không thay thế kiểm tra ICMP/PTB hoặc underlay MTU**.

### 7.2. Quan sát không phải can thiệp

Dùng Wireshark hoặc `tshark` để đọc SYN/MSS:

```bash
# Chỉ phân tích file PCAP đã có; không thay môi trường.
tshark -r /secure/incident/client.pcap \
  -Y 'tcp.flags.syn == 1' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.options.mss_val

# Đọc segment lengths, retransmissions và ICMP ở đúng file.
tshark -r /secure/incident/client.pcap \
  -Y 'tcp.analysis.retransmission || icmp || icmpv6' \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.len -e ipv6.plen -e tcp.seq -e tcp.len
```

Tùy Wireshark version, tên trường và khả năng dissect có thể khác. IPv4 `ip.len` là total length theo IP header, IPv6 `ipv6.plen` thường là payload length **không gồm 40-byte base IPv6 header**. Không đặt hai trường bằng nhau khi tính IP packet sizes.

### 7.3. MSS 1460 không chứng minh tunnel đang mang packet 1500

Sender có thể gửi payload TCP thực nhỏ hơn MSS, hoặc dùng PLPMTUD, segmentation offload, ACK pacing hoặc proxy. Muốn chứng minh packet kích thước lớn rơi, cần **dữ liệu và ACK packet thật tại đúng điểm**.

## 8. Offloading: gói “siêu lớn” trên host PCAP không chắc ở trên dây

Các cơ chế TSO/GSO có thể cho host capture thấy “packet” TCP/IP lớn hơn link MTU trước khi NIC chia segments. GRO/LRO có thể hợp nhất packets ở receive path trước nơi capture.

| Cơ chế | PCAP có thể trông như | Không nên suy |
|---|---|---|
| **TSO/GSO** | Outbound TCP segment lớn hơn MTU interface | Router đã gửi giant Ethernet frame |
| **GRO/LRO** | Inbound packets được gộp ở host | Ứng dụng nhận một giant wire packet |
| **Checksum offload** | Outbound checksum nhìn như “bad” | Dây cáp/NIC chắc chắn làm hỏng packet |
| **Virtual switch/VPN encapsulation** | Inner/outer packet headers không giống nhau | Hai capture không thuộc cùng flow |

Không tắt offload production chỉ để Wireshark “hết cảnh báo”. Nếu cần xác minh on-wire sizes, dùng capture ở **điểm phù hợp sau segmentation**, NIC/switch mirror hoặc peer ingress, đồng bộ timestamps và kiểm gói bị capture loss.

## 9. Khoanh vùng IP/route/interface MTU bằng những phép đọc an toàn

### 9.1. Trong container khi có công cụ

```bash
# Ví dụ chạy trong container có iproute2; chỉ xem, không sửa.
ip -br address
ip -d link show
ip -4 route show
ip -6 route show
ip -4 route get 198.51.100.20
ss -tn
```

`ip -d link show` cho MTU và chi tiết các interfaces container nhìn thấy. `ip route get` cho route dự kiến trong namespace/scope hiện hành, nhưng không đảm bảo đúng khi ứng dụng dùng proxy, SO_MARK, policy routing, alternate source hoặc namespace khác.

### 9.2. Từ host Docker trên Linux native

```bash
# Xem host interfaces và MTU, bridge/veth/overlay nếu có.
ip -d link show

# Chỉ đọc danh sách networks Docker.
docker network ls

# Xem network cụ thể theo tên đã xác minh.
docker network inspect app-net
```

Docker bridge interface có thể mang tên `docker0` hoặc `br-...`; container veth peer có tên phát sinh. **Không tự giả định** một interface là peer thật chỉ vì tên trông quen. Kết hợp interface index/peer mapping, Docker metadata, namespace và route khi cần.

### 9.3. Những MTU khác nhau có thể vẫn là đúng

```text
Container eth0    MTU 1500
Host docker bridge MTU 1500
Host tun0 VPN      MTU 1380
Physical NIC       MTU 1500
Remote path        PMTU 1380 hoặc thấp hơn
```

Kết quả này chưa chứng minh có lỗi: TCP có thể tự điều chỉnh MSS/PMTUD để vận hành tốt. Cần kiểm xem **traffic container qua tun0 thực không**, và ICMP/PTB + MSS feedback có đến sender không.

### 9.4. Docker network MTU option là cấu hình, không thay bằng chứng

Một số Docker network drivers cho phép MTU theo network options; default, key options và cách container kế thừa còn phụ thuộc engine version, driver và cấu hình daemon. Thấy network option absent **không kết luận MTU=1500** trên mọi trường hợp.

Không sửa `/etc/docker/daemon.json`, tạo lại network hoặc restart Docker để “test MTU” khi chưa xác minh bottleneck; thay đổi có thể gây downtime cho nhiều containers.

## 10. Linux network namespace: “eth0” ở đâu?

### 10.1. Host và container là hai điểm nhìn

Bên trong container:

```text
eth0 (container netns)
  -> veth peer trên host
  -> Linux bridge / routing/NAT
  -> host egress interface
```

Lệnh `tcpdump -i eth0` chạy trong container bắt một điểm khác lệnh `tcpdump -i eth0` trên host. Nếu host chạy Docker Desktop, daemon nằm trong Linux VM; `ip link` trên macOS/Windows host **không tự thấy các veth của Linux VM**.

### 10.2. Lấy PID và quyền quan sát đúng namespace

```bash
# Từ Docker engine trên Linux native; container phải running.
docker inspect --format '{{.State.Pid}}' orders-worker

# Nếu host có quyền và PID thực là 12345:
sudo nsenter -t 12345 -n ip -d link show
sudo nsenter -t 12345 -n ip route show
sudo nsenter -t 12345 -n ss -tn
```

Các lệnh `nsenter` này **chỉ đọc trạng thái mạng**, nhưng vào network namespace của process khác có thể cần quyền host đặc biệt, và `12345` chỉ là PID minh họa. Không sử dụng PID không được xác minh hoặc trên host không có quyền sở hữu. Khi Docker chạy rootless, trong user namespace, trên Docker Desktop hoặc daemon remote, host PID và quyền `nsenter` có thể không tương ứng như ví dụ.

### 10.3. Không nhầm quyền nhìn thấy namespace với quyền sửa

Có quyền chạy `docker exec` hoặc `nsenter` không có nghĩa được phép thay IP, MTU, route, iptables, sysctl hoặc live process. **Đọc trước, giữ hiện trường**, và xin approval nếu cần thay cấu hình.

## 11. Quyền bắt gói: CAP_NET_RAW, CAP_NET_ADMIN và root

### 11.1. `tcpdump` cần gì trên Linux?

Trên Linux, libpcap/`tcpdump` thường mở packet sockets (ví dụ `AF_PACKET`). **CAP_NET_RAW** là capability thường liên quan việc tạo raw/packet sockets. **CAP_NET_ADMIN** liên quan nhiều thao tác quản trị network/interface và một số chế độ capture như promiscuous interface configuration. Những quyền thực cần còn phụ thuộc kiểu capture, kernel, LSM/seccomp và cấu hình môi trường.

**Điều quan trọng:**

- **Root trong container ≠ root trên host** và không tự có mọi capabilities.
- Mặc định Docker rootful cấp một tập capabilities giới hạn; `NET_RAW` có thể có nhưng `NET_ADMIN` thường không, tùy engine/policy.
- **CAP_NET_RAW không bảo đảm** rằng tool được phép truy cập interface hoặc ghi PCAP.
- **CAP_NET_ADMIN không cần thiết cho mọi kiểu đọc/capture**, không cấp nếu `NET_RAW` và capture non-promiscuous đã đủ.
- `--privileged` cấp phạm vi quyền rất rộng, vượt hẳn nhu cầu điều tra một flow; không dùng như shortcut mặc định.

### 11.2. Những triệu chứng thường gặp

| Triệu chứng | Điều có thể xảy ra | Kiểm tra tiếp |
|---|---|---|
| `tcpdump: command not found` | Image không có binary | Image/tool inventory, host namespace/debug image |
| `tcpdump: Operation not permitted` | Thiếu capability, seccomp/LSM, namespace | Effective capabilities, runtime policy, điểm capture |
| `tcpdump: Permission denied` khi tạo PCAP | File directory/volume permission, read-only filesystem | `-w` path, mount ACL, disk/quota |
| `tcpdump: No such device` | Interface không tồn tại trong netns | `ip link`/`tcpdump -D` ở đúng namespace |
| Capture chạy nhưng không có packets | Sai BPF, route, namespace, NAT, offload hoặc traffic chưa phát | Flow/path, two-point capture, drop counters |
| `ping: permission denied` | ICMP socket/capabilities/sysctl/tool behavior | Dùng TCP connect và log trước khi quy network |

Một lệnh có thể có hơn một nguyên nhân lỗi. Đọc nguyên văn **stderr, image, UID, caps, seccomp/LSM, interface name và capture output path**, không chỉ giữ một chữ “denied”.

### 11.3. Kiểm tra capability hiệu lực, không tự thay

```bash
# Nếu có procfs và quyền đọc trong container:
grep -E '^(Name|Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status

# Kiểm cấu hình Docker liên quan caps/security opts từ host.
docker inspect --format \
  'cap_add={{.HostConfig.CapAdd}} cap_drop={{.HostConfig.CapDrop}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  orders-worker

# Nếu capsh có sẵn trên host/debug environment:
capsh --decode=00000000a80425fb
```

Hex string trong `capsh` **chỉ minh họa cách decode**, không phải caps mặc định chắc chắn của mọi container; thay bằng `CapEff` thực. `CapAdd` rỗng không chứng minh container có đầy đủ quyền; `CapDrop`, effective set, user namespace, daemon/rootless và security policies đều có vai trò. Những lệnh `grep`/`capsh` có thể không tồn tại trong distroless image.

### 11.4. Quyền capture khác quyền truy cập output file

Ví dụ:

```bash
# Khi đã có quyền bắt gói, chỉ in metadata ra terminal:
tcpdump -ni eth0 -p -s 128 -c 20 'tcp port 443'

# Việc dùng -w sẽ ghi file: cần directory được phép, ACL, quota,
# thời hạn thu thập và kế hoạch xóa theo chính sách.
tcpdump -ni eth0 -p -s 128 -c 100 \
  -w /secure/incident/short-capture.pcap \
  'host 198.51.100.20 and tcp port 443'
```

`-p` yêu cầu không bật promiscuous mode, hữu ích để giảm nhu cầu/ảnh hưởng trong một số setup, **không bảo đảm** vượt mọi hạn chế. Chỉ chạy lệnh capture trên hệ thống/flow được phép; `/secure/incident` là đường minh họa, không tự tạo hay xuất dữ liệu ở nơi không bảo vệ.

## 12. Seccomp, AppArmor/SELinux, user namespace và rootless

### 12.1. Capabilities là một lớp, không phải toàn bộ quyền

Linux có các cơ chế độc lập:

- **Capabilities:** ví dụ CAP_NET_RAW cho packet socket, CAP_NET_ADMIN cho network administration.
- **User namespace/rootless Docker:** mapping UID/GID và khả năng thực thi quyền trong namespace; không tương đương host root.
- **Seccomp:** filter syscalls; tùy profile có thể ảnh hưởng tools hoặc socket options.
- **AppArmor/SELinux:** mandatory access control, có thể giới hạn hành vi truy cập.
- **Read-only root filesystem, mounts, ACL, quota:** có thể làm PCAP write thất bại dù packet socket được mở.
- **Runtime/orchestrator policy:** có thể không cho thêm capability/host namespace/debug containers.

**Không khuyến nghị** `--security-opt seccomp=unconfined`, `--privileged` hay tắt AppArmor/SELinux trên production chỉ để tcpdump chạy. Nếu cần ngoại lệ, security owner phải đánh giá scope, duration và rollback.

### 12.2. Rootless Docker

Rootless mode có thể dùng user-mode networking (slirp4netns/pasta tùy engine), khiến route/MTU, port mapping và capture point khác rootful Linux bridge. `nsenter` từ host có thể không vào được namespace như rootful daemon, hoặc chỉ thấy một lớp của user-mode forwarding. Cần xác định Docker context/daemon rootless rồi chọn công cụ observability hỗ trợ. Không tự suy packet “mất ở iptables Docker” khi traffic không đi qua path đó.

### 12.3. Docker Desktop

Trên Windows/macOS, Engine chạy trong Linux VM hoặc cơ chế ảo hóa tương ứng. `docker exec` thao tác container bên trong engine, nhưng Linux host-side `ip link`/`nsenter` cần môi trường VM đúng. Chạy `nsenter -t <pid>` trong Windows PowerShell host **không phải cách truy cập netns của Linux VM**. Dùng tooling/platform owner được cấp phép hoặc debug container được kiểm soát.

## 13. Container không có `ping`, `curl`, `ip`, `ss` hay shell

### 13.1. Image tối giản là tính năng, không phải bug

Nhiều production images dùng `scratch`, distroless, Alpine slim hoặc multi-stage builds để giảm kích thước và attack surface. Chúng có thể **không có**:

- `bash`, `sh` hoặc package manager.
- `ping`, `traceroute`, `tracepath`, `curl`.
- `ip`/iproute2, `ss`, `netstat`, `tcpdump`.
- `nslookup`/`dig` hoặc file utilities.

`docker exec orders-worker sh` thất bại vì `sh` không tồn tại **không đồng nghĩa container đã crash hay network unreachable**. `ping: not found` chỉ chứng minh công cụ chưa có trong filesystem/runtime tương ứng.

### 13.2. Không cài package vào production container để “debug nhanh”

```text
docker exec ... apk add tcpdump
docker exec ... apt-get install iproute2
docker exec ... sh -c 'curl | sh'
```

Đây là **những hành vi cần tránh theo mặc định**, không phải lệnh thực hành. Cài package trong container đang chạy có thể:

- Thất bại do distroless/không có shell/không có root.
- Thay đổi workload đang điều tra, làm mất tính tái lập và audit.
- Vi phạm read-only rootfs/network egress policy.
- Dùng repository không được phê duyệt, gây supply-chain risk.
- Biến mất sau container recreate, không đi vào image build chính thức.

Ưu tiên logs, Docker metadata, host-side namespace tools hoặc debug image **đã được phê duyệt**. Không “cứ thêm curl vào image sản xuất” nếu security posture cấm.

### 13.3. Những quan sát không phụ thuộc tool bên trong container

```bash
# Từ host có Docker CLI và quyền scope đúng.
docker ps --no-trunc

# Network mode, PID, state, không in Environment secrets.
docker inspect --format \
  'name={{.Name}} mode={{.HostConfig.NetworkMode}} pid={{.State.Pid}}' \
  orders-worker

# Logs của workload nếu owner cho phép xem.
docker logs --since 10m --tail 100 orders-worker

# Port mapping nhìn từ Docker metadata (khác listener thực).
docker port orders-worker

# Xem network metadata.
docker network inspect app-net
```

`docker logs` có thể chứa tokens, URL query secrets và dữ liệu khách hàng; chỉ dùng log scope được phép. `docker port` cho biết published port mapping, không chứng minh service listen hoặc network ingress rule đã cho phép.

### 13.4. “Không có tool” không có nghĩa mất quan sát

Một ứng dụng có thể có health/readiness metrics, structured error logs, built-in HTTP client tracing, socket telemetry hoặc OpenTelemetry spans. Dùng chúng để biết DNS/TCP/TLS/HTTP stage. Khi phải nhìn raw packets, chọn **capture từ host/VM đúng namespace** hoặc **temporary debug container** theo policy. Nếu Docker Engine ở Desktop hoặc remote daemon, không áp host native commands mù quáng.

## 14. Ba phương án debug khi container không có công cụ

Chọn theo thứ tự **ít xâm lấn trước**. Một image thiếu `sh`/`tcpdump` không có nghĩa điều tra dừng lại.

### 14.1. Phương án A — Metadata, application logs và telemetry

Dùng `docker inspect --format` để xác định network mode, địa chỉ IP, PID và published ports; `docker logs`/tracing để xem DNS/TCP/TLS/HTTP stage. Nếu ứng dụng log remote socket/exception và request ID, có thể đủ thông tin khoanh vùng. Ưu tiên logs đã được phân loại, không xuất nguyên Environment vì có thể lộ token.

### 14.2. Phương án B — Host tools vào netns trên Linux native

Trên Docker Engine **rootful Linux native**, người được cấp quyền có thể dùng tool của host trong network namespace của container:

```bash
# Container cần đang running; xác minh PID từ engine đúng.
PID="$(docker inspect --format '{{.State.Pid}}' orders-worker)"
printf 'Container init PID: %s\n' "$PID"

# Các phép đọc network namespace khi đã có quyền.
sudo nsenter -t "$PID" -n ip -d link show
sudo nsenter -t "$PID" -n ip -4 route show
sudo nsenter -t "$PID" -n ss -tn

# Capture ngắn, non-promiscuous, chỉ trong phạm vi được duyệt.
sudo nsenter -t "$PID" -n tcpdump -ni eth0 -p -s 128 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```

**Giới hạn:** `PID` có thể thay đổi khi container restart; kiểm tra nonempty/đúng process và không dùng PID giả. `nsenter -n` chỉ đổi **network namespace**, dùng filesystem/công cụ trên host, không cài `ip`/`tcpdump` vào target. Việc vào namespace cần quyền Linux host và vẫn chịu kiểm soát an ninh. Không áp dụng máy móc cho rootless, Docker Desktop hoặc remote daemon.

### 14.3. Phương án C — Approved debug container chung network namespace

Docker có thể cho debug container dùng network namespace của container đích qua `--network container:<target>`. Ví dụ sau **chỉ dùng khi đã được platform/security owner duyệt**, với trusted image/digest và giới hạn quyền:

```bash
# $APPROVED_DEBUG_IMAGE do owner cung cấp; không dùng image ngẫu nhiên.
docker run --rm \
  --network container:orders-worker \
  --cap-drop ALL \
  --cap-add NET_RAW \
  --security-opt no-new-privileges \
  "$APPROVED_DEBUG_IMAGE" \
  tcpdump -ni eth0 -p -s 128 -c 60 \
  'host 198.51.100.20 and tcp port 443'
```

Đây **là hành động tạo container mới**, không phải phép đọc-only trên hệ thống. Debug container chia sẻ **network namespace**, nhưng **không tự chia sẻ filesystem, process namespace hoặc environment của target**. `/etc/resolv.conf` trong debug image có thể khác cấu hình mount mà ứng dụng thật nhìn thấy. `CAP_NET_RAW` thường là quyền tối thiểu cho packet socket; seccomp/LSM/rootless vẫn có thể ngăn capture. Không tự thêm `NET_ADMIN`/`SYS_ADMIN`, `--privileged` hoặc host networking khi chưa có căn cứ và approval. Debug container có thể thấy traffic nhạy cảm trong netns chung; giới hạn filter và thời gian.

Không có `docker exec -u root` nào tự biến container đang chạy thành một workload có thêm capabilities. Nếu image được pull từ registry, cần policy supply-chain, phiên bản/digest và phê duyệt kết nối registry. `--rm` chỉ xóa debug container sau khi kết thúc, không tự xóa mọi PCAP trên mounts ngoài nó.

### 14.4. Khi thuộc Kubernetes hoặc Docker Desktop

- **Kubernetes:** ephemeral debug container có thể hữu ích nếu RBAC/admission policy cho phép. Không mặc định debug image có CAP_NET_RAW hoặc được host namespace.
- **Docker Desktop:** Engine thường chạy trong Linux VM; shell trên Windows/macOS host không trực tiếp có host PID/netns Linux để dùng `nsenter`.
- **Rootless Docker:** user-mode network stack có thể thay capture point; lệnh `nsenter` với quyền host theo rootful không tương đương.
- **Không được phép capture:** dùng application logs, proxy metrics và flow logs; không lén cấp quyền để “lấy bằng chứng”.

### 14.5. Ma trận quyết định

| Tình trạng | Cách quan sát ưu tiên | Không nên làm |
|---|---|---|
| Cần biết lỗi DNS/TCP/TLS | App logs/traces/inspect | Cài nhiều tools vào image |
| Host Linux có quyền netns | Host `nsenter -n` + tools | Sửa route/MTU trong netns |
| Host không được phép vào netns | Approved debug container hoặc platform observability | `--privileged` |
| Capture stdout OK, `-w` fail | Kiểm filesystem/volume/ACL | Cấp NET_ADMIN không liên quan |
| Container distroless không có shell | Host/runtime diagnostics | `docker exec sh` lặp lại |
| Docker Desktop/remote daemon | Debug thông qua đúng Engine/VM | `nsenter` trên host khác OS |
| Không được phép PCAP | Metrics/logs/flow data sẵn có | Bật full capture không phê duyệt |

## 15. Bắt gói hai điểm trong Docker/NAT/tunnel

### 15.1. Mỗi điểm bắt trả lời một câu hỏi khác

| Điểm quan sát | Điều có thể biết | Điều chưa biết |
|---|---|---|
| Container `eth0` | Flow/tuple, TCP SYN/MSS, data/ACK trong netns | Host NAT, packet đã rời host chưa |
| Host veth/bridge | Packet đã qua bridge/forwarding chưa | Đã tới remote peer chưa |
| Host egress/VPN | Outer/translated tuple, encapsulation, packet size | Peer thật đã nhận chưa |
| Remote peer ingress | Đã thấy data ở phía nhận chưa | Return ACK có tới sender không |
| ICMP/PTB reply | Path feedback quay về nguồn chưa | Application xử lý/đã giảm segment size chưa |

Không phải incident nào cũng cần bắt mọi điểm. Chọn **hai điểm phân biệt một giả thuyết** và mở rộng nếu chưa đủ chứng cứ.

### 15.2. BPF filter phải đúng IP family và NAT tuple

```text
Container: 172.18.0.2:51500 -> 203.0.113.80:443
Host sau SNAT: 198.51.100.25:62000 -> 203.0.113.80:443
Return: 203.0.113.80:443 -> 198.51.100.25:62000
Reverse NAT: 203.0.113.80:443 -> 172.18.0.2:51500
```

Filter `host 172.18.0.2` ở physical NIC sau SNAT có thể rỗng dù packet đã rời host. Nếu là overlay/VPN, physical capture còn có **outer tunnel tuples** khác inner TCP. Chọn filter theo tuple tại điểm đo, ghép conntrack/NAT mappings và thời gian.

### 15.3. Ví dụ capture metadata ngắn khi được phép

```bash
# Chỉ trên đúng netns/interface và flow được phép.
# Giữ cả ICMP/ICMPv6 để không bỏ lỡ PTB do router gửi.
tcpdump -ni eth0 -p -s 128 -c 100 \
  '(host 203.0.113.80 and tcp port 443) or icmp or icmp6'

# Có ghi PCAP: cần directory đã cấp phép, ACL/quota/retention.
tcpdump -ni eth0 -p -s 160 -c 200 \
  -w /secure/incident/container-flow.pcap \
  '(host 203.0.113.80 and tcp port 443) or icmp or icmp6'
```

`/secure/incident` chỉ là ví dụ. `-p` tránh yêu cầu bật promiscuous mode nhưng không loại bỏ mọi yêu cầu quyền. `icmp6` là cú pháp libpcap thường gặp; kiểm phiên bản tool nếu cần. Không filter ICMP/PTB chỉ theo source server vì router trung gian phát ICMP với IP của chính nó. `-s 160` vẫn có thể chứa dữ liệu nhạy cảm trong packet nhỏ; cần hạn chế chia sẻ.

### 15.4. Kiểm capture artifacts

- `tcpdump -i any` trên host forwarder có thể nhìn cùng packet ở ingress/egress → duplicate frames, Wireshark có thể đánh dấu retransmission giả.
- TSO/GSO và GRO/LRO làm kích thước packet nhìn trên host khác wire.
- Capture buffer drops khiến `Previous segment not captured` không tự là network loss.
- File bắt giữa flow thiếu SYN/MSS/window scaling.
- Packet bên ngoài VXLAN/IPsec có thể chỉ xuất hiện như UDP/ESP, không match `tcp port 443`.
- Clock/NAT/policy route khác khiến hai file không thể ghép chỉ bằng `tcp.stream` (ID nội bộ file).

Không định vị hop bị drop nếu chưa xác minh hai capture có cùng flow, đủ packet và đúng thời gian.

### 15.5. Không đếm packet để suy throughput qua offload

Container capture có thể thấy nhiều nhỏ segments, còn host capture thấy coalesced packets hoặc ngược lại. So **byte/sequence ranges, ACK, retransmission và application outcome** thay vì chỉ số lượng frames. Với encrypted tunnel, không tự giải mã payload ngoài phạm vi cho phép.

## 16. Cách đọc TLS/HTTP và TCP khi nghi PMTUD

### 16.1. Timeline giả định

```text
09:10:00.000 C -> S SYN MSS=1460
09:10:00.025 S -> C SYN,ACK MSS=1460
09:10:00.026 C -> S ACK
09:10:00.030 C -> S TLS ClientHello (nhỏ)
09:10:00.055 S -> C TLS ServerHello (nhỏ)
09:10:00.060 S -> C data seq=5000 len=1460
09:10:01.060 S -> C retransmit seq=5000 len=1460
09:10:03.060 Client TLS handshake timeout
```

Các frame trên chưa đủ kết luận MTU. Cần xác định:

1. SYN/MSS được nhìn từ **đầu flow** và đúng chiều không?
2. Server có gửi bytes 5000..6459? Bên nhận có ACK/SACK cho bytes đó không?
3. Data/ACK mất trên chiều nào, tại điểm nào? Có điểm capture bị loss không?
4. Packet sizes **on-wire** sau tunnel/segmentation có vượt path MTU thực không?
5. Có IPv4 ICMP frag-needed hoặc IPv6 PTB; sender có nhận được không?
6. Có proxy terminate TCP hoặc reconnect khác tạo sequence numbers mới không?
7. Client/proxy/server TLS logs báo certificate/SNI/ALPN hay chỉ transport timeout?

Nếu peer ingress nhận đầy đủ data và client báo certificate verify failure, giải thích “MTU làm mất data” không phù hợp. Nếu server egress có data lớn, VPN ingress có, VPN egress không và PTB bị chặn, giả thuyết PMTUD được củng cố.

### 16.2. Những triệu chứng giống nhau nhưng khác nguyên nhân

| Quan sát | Giả thuyết nên kiểm | Chứng cứ phân biệt |
|---|---|---|
| Packet nhỏ OK, TCP payload lớn treo qua tunnel | PMTU/MSS/ICMP | sizes, DF/PTB, 2 PCAP |
| RTT tăng dưới tải, nhiều retransmissions đủ kích thước | Congestion/queue/policer | RTT, qdisc drops/marks, ACK/SACK |
| HTTP upload lớn trả **413** | Body-size policy ở gateway | HTTP status/proxy logs |
| TLS báo hostname mismatch | Cert/SNI/trust problem | TLS verification logs |
| HTTP 504 từ gateway | Upstream transport/backend timeout | Proxy→backend leg và app logs |
| Chỉ DNS không giải được | Resolver/search/cache/DoH | DNS query/reply và app resolver |
| Idle TCP reuse lỗi, fresh TCP OK | Conntrack/NAT expiry/FIN race | Session logs, idle timing, FIN/RST |
| TCP/IPv4 OK, IPv6 lớn treo | IPv6 PMTU/PTB/route | IPv6 packet sizes, PTB, path |
| Không thấy HTTP status trong PCAP TLS | Nội dung mã hóa | Proxy/app logs, không đoán |

### 16.3. Không cần TLS private key để đọc TCP

Dù TLS application data bị mã hóa, vẫn có thể đọc TCP flags/seq/ACK/packet sizes/time. Nhưng **không nhìn thấy HTTP response trong PCAP mã hóa không chứng minh server không trả HTTP**. Không tự bật TLS key logging hoặc thu private keys để chẩn đoán MTU.

## 17. Firewall, conntrack và return path có thể giống MTU

### 17.1. Đọc trạng thái, không xóa rule

```bash
# Chỉ đọc trên Linux host khi được cấp quyền.
sudo iptables -V
sudo iptables -S
sudo iptables -t nat -S
sudo nft -a list ruleset

# Công cụ có thể không được cài.
sudo conntrack -S
sudo conntrack -L -p tcp
```

Đọc `iptables` một mình không đủ vì nft/legacy backends, Docker network drivers, rootless stack và CNI eBPF có thể xử lý khác nhau. Rule INPUT của host thường không bao quát hết forwarded container traffic.

### 17.2. Tại sao cần xem chiều về?

Một SYN/data packet có thể rời container/host thành công, nhưng ACK/SYN-ACK bị stateful firewall không có conntrack state hoặc NAT return mapping hợp lệ chặn. Khi sender retransmit, không thể quy MTU từ retransmission count một mình. Xem original/reply tuples, NAT state, route ở remote peer và packet capture chiều về.

### 17.3. Hành vi cần tránh

```text
conntrack -F
iptables -F
nft flush ruleset
systemctl restart docker
docker network rm ...
ip link set dev eth0 mtu ...
```

Các dòng trên là **ví dụ lệnh rủi ro không được chạy khi chưa có change approval**. Flush state/restart Docker/đổi MTU có thể gián đoạn nhiều workloads, xóa dấu vết và tạo lỗi mới. Chỉ thay đúng lớp sau khi có owner, impact analysis và rollback.

## 18. Các môi trường cần runbook khác nhau

### 18.1. Linux rootful bridge

Có thể dùng Docker metadata, container netns, host veth/bridge/NAT, `nsenter -n` có quyền và hai điểm packet capture để quy đoạn. Nhưng vẫn phải biết Docker Engine version/driver và route thật.

### 18.2. Rootless Docker

User-mode networking như slirp4netns/pasta (tùy cấu hình) có MTU, packet forwarding và capability model khác. Không mặc định có Docker bridge/iptables path như rootful. Host capture có thể nhìn translated user-mode flow thay vì inner packet; cần observability đúng ngữ cảnh.

### 18.3. Docker Desktop Linux VM

Engine thường nằm trong Linux VM trên Windows/macOS; host CLI vẫn điều khiển daemon nhưng Linux netns không nằm trong host OS namespace. Không áp `nsenter -t PID` trên Windows host. Chọn approved engine/VM observability hoặc debug container đúng context.

### 18.4. Swarm overlay, Kubernetes và CNI

Overlay có thể mang VXLAN overhead, trong khi Kubernetes CNI có thể dùng eBPF/direct routing/tunnel khác. Kubernetes NetworkPolicy có thể chặn trước các netfilter hooks Docker đang đọc. Các nguyên tắc **MTU/MSS/ACK/PTB/capabilities/least privilege** vẫn đúng, nhưng cần xác minh driver/owner và điểm đo riêng.

## 19. Runbook 12 bước cho sự cố nghi MTU trong container

### Bước 1 — Chốt symptom

Ghi service, request ID, giờ/timezone, remote hostname/IP:port, payload kích thước nào lỗi, tải/khung giờ, tỷ lệ và phạm vi ảnh hưởng. Không dùng cụm “network flaky” thay bằng chứng.

### Bước 2 — Xác định endpoint thực

DNS A/AAAA, proxy, app socket, IPv4/IPv6 và network protocol (TCP hay QUIC/UDP). URL hostname chưa chắc là TCP remote IP nếu ứng dụng dùng forward proxy.

### Bước 3 — Xác định Docker context/driver/mode

`docker context show`, `docker inspect --format`, `docker network inspect`. Phân biệt rootful/rootless, Linux native/Desktop VM, bridge/host/overlay/macvlan và container đã running hay chưa.

### Bước 4 — Vẽ đường container→đích

Container eth0 → veth/bridge/NAT hoặc user-mode path → host VPN/physical NIC → tunnel/underlay → remote endpoint, có return path. Xác định ai sở hữu từng lớp.

### Bước 5 — Đo MTU ở từng interface có liên quan

`ip -d link show` trên đúng namespace/host, Docker network driver options, VPN/tunnel MTU và underlay. Link MTU=1500 không đồng nghĩa path MTU=1500.

### Bước 6 — Đọc SYN/MSS

Bắt từ handshake nếu có thể, đọc MSS hai chiều, IPv4/IPv6, NAT tuples, TCP sequence. Không tự suy SYN options từ file bắt giữa flow.

### Bước 7 — Xác định packet size gây stall

Chọn data ranges thực retransmit, IP total lengths và TCP lengths, tránh TSO/GRO false giants. So request nhỏ/lớn cùng endpoint, cùng path và dưới tải tương đương.

### Bước 8 — Đọc ICMP/PTB

IPv4 ICMP Fragmentation Needed, IPv6 Packet Too Big, quote packet và nơi feedback được tạo/nhận. Ping/tracepath chỉ là phép đo phụ thuộc ICMP policy và route.

### Bước 9 — Capture hai phía

Ở container egress và peer ingress hoặc trước/sau tunnel, giữ NAT mapping và clock sync. Kiểm dropped packets và đúng filter trước khi nói “không thấy nghĩa packet rơi”.

### Bước 10 — Loại trừ nguyên nhân cạnh tranh

RTT under load/queueing, ACK/SACK/conntrack, TLS verification, proxy 413/504, HTTP/2 flow-control, app logs và endpoint CPU. Một TCP retransmission không chỉ ra nguyên nhân.

### Bước 11 — Viết phép thử bác bỏ

Giả thuyết “effective VPN MTU 1380 và PTB không về sender” dự đoán data packet lớn rời A nhưng không tới B; PTB có thể phát ở bottleneck và không tới sender. Nếu B thực nhận data original và ACK, phải xem lại giả thuyết loss data.

### Bước 12 — Chỉ thay đổi qua owner, rồi kiểm end-to-end

Thay MTU/MSS/PMTUD rules chỉ sau khi đã xác định lớp và có approval, rollback, số liệu trước/sau. Xác minh TLS handshake, HTTP/gRPC request lớn, error rate, RTT và service khác không bị regress.

## 20. Runbook khi không có tool hoặc không được capture

### Bước 1 — Phân loại lỗi trước khi cấp quyền

```text
tcpdump: not found
tcpdump: socket: Operation not permitted
tcpdump: eth0: No such device
tcpdump: /capture/out.pcap: Permission denied
docker exec: "sh": executable file not found
```

“Binary thiếu”, “socket operation denied”, “interface sai” và “file write denied” là những vấn đề khác nhau.

### Bước 2 — Đọc effective context

Docker mode/context, container process state/PID, `CapEff/CapBnd`, CapAdd/CapDrop, userns/rootless, runtime seccomp/LSM và read-only rootfs. Không giả định `uid=0` có mọi capabilities.

### Bước 3 — Chọn phương pháp least privilege

App logs/metrics trước, host-side `nsenter` được cấp quyền nếu phù hợp, sau đó approved debug container có CAP_NET_RAW tối thiểu khi thật cần. Không bật `--privileged`, `seccomp=unconfined` hoặc cấp NET_ADMIN theo thói quen.

### Bước 4 — Xác minh capture có đúng flow

Network namespace, interface, NAT IP/port, DNS result/IPv6, start time, BPF, TCP/UDP outer/inner, capture drops, offload. Một PCAP rỗng không đủ kết luận gói không có.

### Bước 5 — Hạn chế dữ liệu

Chỉ thu 5-tuple/flags/MTU/ICMP trong khung thời gian ngắn. Lưu PCAP đúng ACL/retention, không ghi TLS keys hoặc body khách hàng nếu không cần. Không gửi raw PCAP ra vendor/AI ngoài chính sách.

### Bước 6 — Báo cáo những điều chưa quan sát được

Ví dụ “Container distroless không có iproute2; hiện chỉ có Docker metadata và client application log. Chưa có PCAP vì security policy không cho CAP_NET_RAW”. Đây là báo cáo trung thực, **không phải lý do khẳng định Docker networking đã hỏng**.

## 21. Tám tình huống chẩn đoán thực tế

### Tình huống A — VXLAN inner 1500 qua underlay 1500

**Triệu chứng:** Docker overlay giữa hai nodes, request nhỏ OK, upload lớn timeout. Container `eth0 MTU=1500`, underlay 1500, có VXLAN outer IPv4.

**Giả thuyết:** Encapsulation overhead khoảng 50 B khiến inner packet 1500 không vừa outer IP MTU 1500 nếu không có cơ chế packetization/PMTUD phù hợp.

**Phép thử:** Bắt inner và outer sizes, DF/PTB, SYN MSS, ACK/SACK, capture quality và actual tunnel options. Đừng áp 1450 cho mọi mạng nếu thêm VPN/outer IPv6/extra encapsulation.

**Hướng xử lý:** Owner đánh giá inner MTU/MSS và underlay, thay cấu hình network driver theo change process nếu chứng minh nguyên nhân.

### Tình huống B — IPv4 PTB bị firewall chặn

**Triệu chứng:** Handshake TCP qua VPN thành công, TLS data lớn retransmit. Router trước low-MTU hop tạo ICMP Fragmentation Needed, nhưng sender capture không thấy.

**Giả thuyết:** PMTUD black hole do feedback bị chặn hoặc return route sai.

**Phép thử:** Capture nơi PTB được tạo và nơi sender dự kiến nhận; kiểm type=3 code=4, quoted packet, flow/timestamp, outer MTU và ACK. Nếu có deny logs cùng PTB, có căn cứ để owner điều chỉnh đúng type/path, không mở toàn bộ ICMP tùy tiện.

### Tình huống C — IPv6 Packet Too Big bị coi là gói lỗi

**Triệu chứng:** IPv4 HTTPS tốt; IPv6 TCP handshake OK, response lớn thất bại; firewall có log chặn ICMPv6 type 2.

**Phân tích:** IPv6 routers không fragment khi forward; PTB có vai trò bắt buộc để nguồn giảm packet size.

**Phép thử:** IPv6 data sizes, PTB, route/source, TCP MSS/ACK và hai điểm capture. Không kết luận chỉ vì IPv4 ping thành công. Chính sách phải qua security owner.

### Tình huống D — tcpdump đọc packet được, ghi file không được

**Triệu chứng:** `tcpdump -ni eth0 -p -c 20` in packets, nhưng thêm `-w /captures/out.pcap` báo Permission denied.

**Giải thích:** Packet socket hoạt động, lỗi có thể ở read-only filesystem, bind mount ACL, directory owner hoặc quota. Kiểm path theo policy; không thêm NET_ADMIN hoặc `--privileged` vì chưa có bằng chứng thiếu quyền network.

### Tình huống E — Distroless không có shell

**Triệu chứng:** `docker exec orders-worker sh` báo executable not found, `ping`/`curl`/`tcpdump` cũng không có.

**Giải thích:** Image tối giản chủ đích không có utilities. Chọn app logs/Docker metadata, host namespace diagnostics hoặc trusted debug container; không cài package trong production target.

### Tình huống F — Có CAP_NET_RAW nhưng capture vẫn bị denied

**Triệu chứng:** Debug container có CAP_NET_RAW theo deployment, nhưng `tcpdump` báo Operation not permitted.

**Giả thuyết:** Effective capability/bounding set, userns/rootless, seccomp/LSM, interface permission hoặc capture mode không khớp.

**Phép thử:** `CapEff`/`CapBnd`, runtime security config, đúng netns/interface, thử non-promiscuous khi được phép. Không tự leo lên `SYS_ADMIN` hay `--privileged`.

### Tình huống G — Container thấy TCP, host uplink thấy UDP

**Triệu chứng:** `tcpdump` ở container thấy TCP/443, nhưng trên host physical NIC với filter `tcp port 443` không có packet, trong khi overlay dùng UDP encapsulation.

**Giải thích:** Uplink có thể nhìn outer UDP tunnel; filter TCP chỉ tìm outer TCP nên rỗng. Xem driver/outer UDP tuple, decode inner packet đúng lớp và đồng bộ thời gian. Không gọi đó là TCP packet loss.

### Tình huống H — Retransmission sau idle do stateful NAT

**Triệu chứng:** Reused HTTPS connection sau 90 giây idle timeout, fresh connection OK; packets liên quan không đặc biệt lớn.

**Giả thuyết ưu tiên:** NAT/conntrack idle expiry, stale keepalive hoặc return path/state asymmetry, không phải PMTUD.

**Phép thử:** Theo dõi FIN/RST, tuple/state logs, fresh-vs-idle, MSS/packet size, ACK phía nhận. Không đổi MTU chỉ vì thấy retransmissions.

## 22. Bảng quyết định nhanh

| Bằng chứng | Ưu tiên kiểm tra | Không kết luận vội |
|---|---|---|
| Container MTU 1500 | Host bridge/tunnel/underlay path | Path MTU luôn 1500 |
| VXLAN IPv4 overhead 50 B | Effective inner MTU và PMTUD | Mọi overlay phải MTU 1450 |
| DF ping 1472 fail | ICMP policy, PMTU và route | TCP/443 chắc mất vì MTU |
| IPv6 PTB blocked | IPv6 PMTUD và routing | ICMPv6 có thể chặn hết |
| Outbound giant segments trong host PCAP | TSO/GSO, on-wire capture | Wire MTU bị vượt chắc chắn |
| `tcpdump not found` | Image thiếu binary | Network unreachable |
| `tcpdump Operation not permitted` | Capabilities/userns/LSM/seccomp | Cần `--privileged` |
| `tcpdump -w Permission denied` | Volume/rootfs/quota/ACL | Cần NET_ADMIN |
| `docker exec sh` thất bại | Distroless/scratch image | Container đã chết |
| Rootless mode | User-mode networking/capture points | Host Docker bridge luôn hiện diện |
| Physical NIC không thấy TCP/443 | Outer tunnel filter/encapsulation | Packet bị mất |
| `-i any` có trùng TCP seq | Multi-interface observation | Sender retransmit thật |
| HTTP response **413** | Proxy/body-size policy | MTU gây lỗi |
| TLS hostname mismatch | Certificate/SNI/endpoint | Tunnel làm mất packet |
| Idle TCP reuse lỗi, fresh OK | NAT/conntrack/FIN/reply path | MTU bắt buộc phải đổi |

## 23. Mẫu báo cáo sự cố

Các tên và số liệu sau chỉ để thực hành, **không phải kết quả đo có thật**:

```text
Incident ID         : DOCKER-MTU-DEBUG-DEMO-009
Service             : orders-worker -> api.example.com HTTPS/443
Time window         : 2026-12-08 09:10–09:30 ICT (+07:00)
Docker context      : Linux Docker rootful bridge (đã xác minh)
Container           : orders-worker; running PID/namespace xác nhận
Network mode        : bridge; network app-net
Container IP/MTU    : 172.18.0.2/16, eth0 MTU 1500
Host bridge/veth    : Peer/route đã match, MTU 1500
VPN interface       : tun0 MTU 1380
Physical uplink     : MTU 1500
Original TCP tuple  : 172.18.0.2:51500 -> 203.0.113.80:443
SNAT tuple          : 198.51.100.25:62000 -> 203.0.113.80:443
Small response      : Thành công qua cùng path
Large response      : Timeout, cùng endpoint được xác minh
TCP SYN MSS         : 1460 trong container PCAP (minh họa)
Packet evidence     : Một số TCP seq ranges dài bị retransmit
ICMP/PTB evidence   : Chưa thu đủ trên sender/underlay
Debug tools         : Image thiếu sh/tcpdump, app logs có sẵn
Capture permission  : Host nsenter/NET_RAW được owner phê duyệt
Capture quality     : Time synced; đúng netns, capture drops=0
Observed            : Lỗi phụ thuộc kích thước, VPN MTU nhỏ hơn inner
Inferred            : PMTUD/MSS mismatch đáng nghi; chưa confirmed
Unknown             : Packet lớn rơi ở chặng nào, PTB quay về không
Next discriminator  : Capture before/after VPN và ICMP PTB cùng flow
Not performed       : Chưa sửa MTU/MSS/firewall, không restart Docker
Post-fix check      : Request lớn TLS/HTTP OK, ACK/RTT/retrans phù hợp
Data handling       : Metadata PCAP ngắn, ACL và retention theo policy
```

### 23.1. Ba cấp phát biểu

- **Observed:** “Container eth0 MTU 1500, host tun0 MTU 1380; request lớn timeout và có TCP retransmission.”
- **Inferred:** “Tunnel có effective MTU thấp; PMTUD/MSS không phù hợp là giả thuyết cần kiểm chứng.”
- **Confirmed:** “Data packet gốc rời A nhưng không tới B trong hai captures hợp lệ; PTB bị chặn ở đoạn xác định và thay đổi được phê duyệt khôi phục flow.” Chỉ viết mức này khi evidence đủ trực tiếp.

### 23.2. Checklist bàn giao

```text
[ ] Symptom theo request/time/size, client/server IP và giao thức
[ ] Docker context/engine, driver/network mode và rootless/Desktop
[ ] Container/veth/bridge/tunnel/underlay MTU và route thực
[ ] IPv4/IPv6, MSS SYN, DF/PTB, data seq/len và ACK/SACK
[ ] Capture point, timestamps, NAT tuple, offload, capture drops
[ ] Tool missing hay permission denied; stdout vs -w file permission
[ ] CapEff/CapBnd, userns/rootless, seccomp/LSM nếu liên quan
[ ] Phương pháp debug least privilege đã được owner cho phép
[ ] Application/TLS/HTTP/proxy logs và các thử nghiệm đối chứng
[ ] Mức tin cậy, phép thử bác bỏ, owner, approval và rollback
[ ] Chính sách chia sẻ PCAP/metadata, lưu giữ và xóa
```

## 24. Những sai lầm rất thường gặp

- **“Container MTU=1500 nghĩa path MTU=1500.”** Tunnel/underlay có thể nhỏ hơn.
- **“Cứ VXLAN là MTU 1450.”** Outer IPv6, VPN, extensions và underlay khác thay đổi overhead.
- **“MSS luôn MTU-40.”** IPv6, TCP options và encapsulation làm phép tính thay đổi.
- **“IPv6 dùng DF giống IPv4.”** IPv6 routers không fragment; ICMPv6 PTB có vai trò riêng.
- **“Ping DF 1472 fail là TCP chắc mất MTU.”** ICMP policy/route khác TCP.
- **“tracepath báo pmtu 1500 là mọi flow đạt 1500.”** Probe path và transport có thể khác.
- **“Chặn hết ICMP để an toàn.”** Có thể phá PMTUD.
- **“TCP retransmission chứng minh MTU.”** Congestion, reordering, ACK loss, idle NAT cũng gây retransmit.
- **“TLS lỗi là do cert hoặc luôn do MTU.”** Cần handshake logs và packet path.
- **“HTTP 413 là gói lớn không đi được.”** Có HTTP body-size policy.
- **“Host thấy 64 KiB TCP segment trên dây.”** TSO/GSO có thể tạo capture artifact.
- **“Host NIC chỉ thấy UDP nên container TCP bị drop.”** Overlay/VPN encapsulation đổi outer protocol.
- **“Container thiếu ping nghĩa DNS hỏng.”** Công cụ và kết nối là hai vấn đề.
- **“Image không có shell nghĩa container crash.”** Distroless có thể không có shell.
- **“Cài tcpdump/curl vào container production là vô hại.”** Sửa hiện trường, tăng attack surface.
- **“UID 0 trong container có mọi caps.”** Userns/capabilities/LSM/seccomp có thể giới hạn.
- **“CAP_NET_RAW chắc đủ cho mọi capture.”** Phụ thuộc interface, runtime, mode và file permission.
- **“Thiếu NET_ADMIN thì cứ dùng --privileged.”** Quyền quá rộng và rủi ro cao.
- **“Permission denied khi -w là không mở được packet socket.”** Có thể chỉ do filesystem.
- **“TCP không thấy trong -i any là chưa hề phát.”** Sai filter/netns/NAT/capture drop còn khả dĩ.
- **“`eth0` host là `eth0` container.”** Khác network namespace.
- **“Docker Desktop có Linux netns trên Windows host.”** Engine thường ở Linux VM.
- **“Rootless networking giống Docker rootful bridge.”** Có user-mode stack và privilege model khác.
- **“Debug container --network container chia sẻ target filesystem.”** Chỉ dùng chung network namespace.
- **“Debug image trên Internet nào cũng an toàn.”** Cần trust/digest/approval.
- **“docker port chứng minh app LISTEN.”** Published mapping không tạo listener.
- **“iptables INPUT trống là container không bị firewall.”** FORWARD/NAT/nft/CNI còn.
- **“Restart Docker/flush conntrack để test.”** Có thể làm gián đoạn nhiều workloads.
- **“Raw PCAP headers không nhạy cảm.”** IP, topology, DNS và metadata vẫn cần bảo vệ.
- **“Gói nhỏ ping OK thì HTTP request lớn chắc OK.”** Cần kiểm TCP/TLS/HTTP nghiệp vụ thật.
- **“Thay MTU trên toàn host trước để xem có hết.”** Che nguyên nhân và có thể gây outage.

## 25. Bài tập tự đánh giá

### Bài tập 1 — MSS IPv4

IPv4 IP MTU 1500, IPv4/TCP headers tối thiểu 20+20 B. MSS lý tưởng gần đúng?

**Đáp án:** **1460 bytes**; MSS thực có thể thấp hơn do options/tunnel/PMTU.

### Bài tập 2 — MSS IPv6

IPv6 base header 40 B và TCP base header 20 B trên đường MTU 1500. MSS gần đúng?

**Đáp án:** **1440 bytes** với giả định đơn giản; extension/options có thể làm khác.

### Bài tập 3 — VXLAN outer IPv4

Outer IPv4 20 B, UDP 8 B, VXLAN 8 B, inner Ethernet 14 B. Underlay MTU 1500. Inner MTU gần đúng?

**Đáp án:** 1500 - 50 = **1450 bytes** trong ví dụ; không áp đại trà.

### Bài tập 4 — VXLAN outer IPv6

Thay outer IPv4 header 20 bằng IPv6 40, overhead ~70 B. Inner MTU gần đúng?

**Đáp án:** **1430 bytes** với các giả định khác giữ nguyên.

### Bài tập 5 — Payload ping IPv4 DF

IPv4 IP MTU=1500, IPv4 header=20, ICMP Echo header=8. Payload Echo bao nhiêu cho full-size packet?

**Đáp án:** **1472 bytes**, nhưng ping fail không tự chứng minh TCP PMTU lỗi.

### Bài tập 6 — PMTUD black hole

TCP handshake OK, data lớn retransmit, gateway phát frag-needed nhưng sender không nhận. Giả thuyết?

**Đáp án:** PMTUD feedback có thể bị chặn/sai đường; cần capture hai phía/return ICMP, sizes và ACK correlation.

### Bài tập 7 — ICMPv6 PTB

IPv6 payload lớn treo và firewall chặn ICMPv6 type 2. Có nên chặn tiếp toàn bộ ICMPv6?

**Đáp án:** Không; PTB quan trọng cho IPv6 PMTUD. Kiểm type/flow và owner policy.

### Bài tập 8 — TSO/GSO

Host outbound PCAP thấy segment >1500 B, remote peer ACK bình thường. Có chắc Ethernet đã phát frame vượt MTU?

**Đáp án:** Không. TSO/GSO có thể sinh giant pre-segmentation packet tại host capture.

### Bài tập 9 — Tool không tồn tại

`docker exec orders-worker tcpdump` báo executable not found. Có chứng minh Docker chặn network không?

**Đáp án:** Không. Image có thể thiếu tool. Dùng logs/host-side/approved debug image.

### Bài tập 10 — CAP_NET_RAW

Quyền nào thường liên quan mở Linux packet socket, và có phải luôn cần NET_ADMIN?

**Đáp án:** **CAP_NET_RAW**. NET_ADMIN chỉ liên quan một số thao tác network/interface/capture mode, không mặc định mọi capture.

### Bài tập 11 — UID=0 nhưng denied

Container process UID=0, tcpdump vẫn Operation not permitted. Có mâu thuẫn không?

**Đáp án:** Không; CapEff/CapBnd, userns/rootless, LSM/seccomp và interface policy có thể ngăn.

### Bài tập 12 — -w failed

tcpdump in stdout được nhưng `-w /captures/a.pcap` Permission denied. Kiểm gì?

**Đáp án:** Volume/read-only FS/path ACL/quota; không vội cấp NET_ADMIN.

### Bài tập 13 — Distroless

`docker exec orders-worker sh` không tồn tại. Nên điều tra thế nào?

**Đáp án:** Docker metadata/logs, approved host `nsenter -n` hoặc trusted debug container; không cài shell vào production.

### Bài tập 14 — Debug chung netns

`--network container:orders-worker` chia sẻ thứ gì, không tự chia sẻ gì?

**Đáp án:** Chia sẻ **network namespace**, không tự chia sẻ filesystem/PID namespace/environment; quyền capture riêng vẫn phải được xem xét.

### Bài tập 15 — Outer UDP

Container thấy TCP/443, physical NIC host không thấy TCP khi lọc bằng BPF nhưng overlay dùng UDP. TCP bị drop chắc không?

**Đáp án:** Không. Outer tunnel có thể là UDP; cần capture đúng lớp và filter theo outer tuple.

### Bài tập 16 — Stale socket

Reused TCP sau 90 giây idle bị timeout, fresh connection OK, packet sizes nhỏ. Nghi gì?

**Đáp án:** NAT/conntrack idle expiry, stale keepalive hoặc reply path trước; không suy MTU chỉ từ retransmission.

### Bài tập 17 — Rootless

Docker Engine rootless và host capture không thấy veth Docker như mong. Có bằng chứng packet loss không?

**Đáp án:** Không. User-mode networking và namespace/capture points khác rootful; xác minh context/driver.

### Bài tập 18 — Thay MTU toàn cluster?

Ping DF 1472 fail, ping 1200 OK, HTTPS request lớn timeout. Có đủ để chỉnh MTU toàn cluster?

**Đáp án:** Chưa. Cần đúng path/flow, TCP MSS/data sizes, PTB, hai điểm capture và log, approval/rollback; ICMP policy có thể gây false conclusion.

---

**Kết luận:** Khi **chẩn đoán MTU, quyền bắt gói và container thiếu công cụ kiểm tra**, trước hết phải biết container thực chạy **ở Docker Engine và network namespace nào**. Với packet lớn treo, đối chiếu **inner/outer MTU, MSS, ICMP/PTB, TCP sequence/ACK và hai capture points** trước khi đổi MTU. Với `tcpdump` lỗi, tách **thiếu binary, CAP_NET_RAW/NET_ADMIN, seccomp/LSM/userns, sai interface và quyền ghi file** trước khi nâng quyền. Với image tối giản, dùng logs/host tools hoặc debug container có phê duyệt, không thay workload để thêm công cụ. Chỉ đưa ra kết luận khi có flow, timestamp, capture quality và phép thử bác bỏ phù hợp; **không sửa cấu hình mạng hoặc quyền bảo mật theo phỏng đoán**.





