# Chẩn đoán PMTUD bị gián đoạn khi thông điệp ICMP cần thiết bị chặn

Một nhóm người dùng truy cập website nội bộ vẫn phân giải DNS được, TCP/443 bắt tay thành công, thậm chí nhận một trang trạng thái ngắn. Nhưng khi đăng nhập, tải tệp hoặc nhận một phản hồi TLS/HTTP lớn hơn, ứng dụng **đứng chờ rồi timeout**. Qua mạng văn phòng thì hoạt động, qua VPN lại lỗi. Có người suy đoán “firewall chặn HTTPS”, người khác đề xuất tăng timeout hoặc hạ MTU tất cả máy. Trước khi thay đổi cấu hình, cần kiểm một cơ chế ít nhìn thấy: **Path MTU Discovery (PMTUD) bị gián đoạn vì thông điệp ICMP báo gói quá lớn không tới được bên gửi**.

Bài thuộc chương **MTU và phân mảnh**, module **NETWORK_TROUBLESHOOTING**. Trọng tâm là xác định triệu chứng và phạm vi ảnh hưởng; đo theo từng tầng DNS → IP/routing → TCP/UDP → TLS → HTTP; thu packet capture, log firewall và thông tin đường đi để khoanh vùng nguyên nhân thay vì sửa cấu hình theo phỏng đoán.

> **Phạm vi và an toàn:** Các IP `192.0.2.10`, `198.51.100.20`, `203.0.113.25`, tên `app.lab.test` và log trong bài đều **giả lập**. Các phép thử kích thước gói có thể sinh ICMP error hoặc tải mạng; chỉ chạy trên nguồn/đích được phép, ít gói, trong cửa sổ được kiểm soát. Không thay MTU, MSS, sysctl, firewall hay đường đi sản xuất trước khi xác nhận nguyên nhân và được phê duyệt.

## 1. Mục tiêu học tập

Sau bài này, bạn sẽ có khả năng:

1. Giải thích **MTU của interface**, **path MTU**, **PMTUD**, **DF bit IPv4**, **fragmentation** và **ICMP báo gói quá lớn** là các khái niệm khác nhau.
2. Phân biệt **IPv4 ICMP Destination Unreachable Type 3 Code 4 — Fragmentation Needed** với **IPv6 ICMPv6 Type 2 — Packet Too Big**, và nêu đúng bên cần nhận chúng.
3. Nhận biết biểu hiện **PMTU black hole**: gói nhỏ/handshake thành công, payload lớn bị mất hoặc phải retransmit, bên gửi không biết nên giảm kích thước.
4. Tính kích thước probe và giới hạn MSS trong ví dụ IPv4/IPv6 đơn giản, có tính tới IP/TCP/ICMP/UDP overhead và tunnel overhead.
5. Chạy các phép quan sát phù hợp trên Linux/Windows, dùng `ping` có DF với IPv4, `tracepath` khi khả dụng, `curl`, `ss`, `ip route get`, packet capture và firewall logs.
6. Phân biệt **ICMP thực sự bị chặn** với ICMP không được tạo, ICMP sai tuple, đường về lỗi, PMTU cache, fragmentation loss, TLS/backend timeout hoặc một flow ECMP khác.
7. Thiết kế đối chứng hai chiều, báo cáo mức độ chắc chắn và kiểm chứng sau biện pháp thay đổi đã được duyệt.

## 2. MTU, Path MTU và MSS không giống nhau

### 2.1. MTU tại một link và PMTU end-to-end

**MTU (Maximum Transmission Unit)** của một interface L3 là độ dài tối đa của một packet IP có thể được truyền trên link đó theo cấu hình/định nghĩa interface. Với mạng Ethernet thông dụng, MTU IP là **1500 byte**; đây **không phải** chiều dài toàn bộ Ethernet frame vì frame còn có header/trailer ở tầng liên kết.

Một đường đi có nhiều chặng:

```text
Client ── LAN (MTU 1500) ── R1 ── Tunnel (MTU 1400) ── R2 ── LAN (MTU 1500) ── Server
                                      ^
                          Chặng nhỏ nhất trên path
```

**Path MTU (PMTU)** là kích thước packet IP lớn nhất có thể đi hết **đường đang xét** mà không cần fragmentation trên các chặng không hỗ trợ packet lớn hơn. Trong sơ đồ đơn giản, PMTU theo một chiều có thể là 1400 byte, dù cả client và server đều báo interface MTU 1500.

PMTU có thể **khác theo chiều đi và về**, source/destination, VRF, VPN/tunnel, 5-tuple dùng ECMP, IPv4/IPv6 và thời điểm failover. Không suy PMTU ngược chiều từ một phép ping chiều đi.

### 2.2. MSS TCP và dữ liệu ứng dụng

**TCP MSS (Maximum Segment Size)** giới hạn lượng **TCP payload** trong một TCP segment; nó không phải IP packet MTU. Trong ví dụ **không có IP/TCP options hoặc extension headers**:

| Điều kiện | IP header | TCP header cơ bản | TCP payload tối đa theo số học |
|---|---:|---:|---:|
| IPv4 MTU 1500 | 20 B | 20 B | 1460 B |
| IPv4 PMTU 1400 | 20 B | 20 B | 1360 B |
| IPv6 MTU 1500 | 40 B | 20 B | 1440 B |
| IPv6 PMTU 1400 | 40 B | 20 B | 1340 B |

Công thức lý tưởng:

```text
MSS ≤ IP PMTU − IP header length − TCP header length

IPv4, PMTU 1400, header cơ bản:
    1400 − 20 − 20 = 1360 byte TCP payload

IPv6, PMTU 1400, header cơ bản:
    1400 − 40 − 20 = 1340 byte TCP payload
```

**Giới hạn quan trọng:** TCP options (như timestamps), IPv4 options, IPv6 extension headers, IPsec và các lớp encapsulation có thể làm header thực lớn hơn. Hệ điều hành TCP thường điều chỉnh kích thước segment với các option nó gửi. MSS được quảng bá trong SYN/SYN-ACK là đặc tính **hướng nhận**; không được cộng/trừ lặp các header hoặc lấy MSS của một chiều làm bằng chứng đường ngược lại đã thông.

Một HTTP response 50 KB **không đồng nghĩa** một IP packet 50 KB trên dây. TCP chia dữ liệu thành nhiều segment; TSO/GSO trên host có thể làm capture thấy một buffer lớn dù NIC chia thành các packet MTU-size trên wire. Phải phân biệt **application message**, **TCP segment** và **IP packet on-wire**.

### 2.3. PMTUD không phải “tự phân mảnh tất cả gói”

**PMTUD** giúp bên gửi khám phá giới hạn đường đi và điều chỉnh kích thước packet. Ở IPv4, packet có **DF=1 (Don't Fragment)** không được router phân mảnh; nếu next-hop MTU không đủ, router **loại packet** và cần phát ICMP báo fragmentation needed. Bên gửi nhận được thông điệp hợp lệ có thể hạ PMTU mà nó dùng cho đích/flow.

Với IPv4 **DF=0**, router trên một số đường có thể **fragment** packet, nhưng điều đó không phải bằng chứng PMTUD hoạt động tốt: fragment có thể bị lọc/mất, NAT có thể xử lý fragment khác, reassembly có thể timeout. Không khuyến nghị “tắt DF toàn mạng” như giải pháp chung.

Với **IPv6, router trung gian không fragment packet**. Nếu packet lớn hơn MTU chặng ra, router loại và gửi **ICMPv6 Packet Too Big** cho nguồn. Nếu cần fragmentation IPv6, việc tạo fragment thuộc **bên gửi**, không thuộc router trung gian. ICMPv6 PTB vì vậy thiết yếu đối với nhiều luồng IPv6.

## 3. ICMP nào cần đi qua để PMTUD hoạt động?

### 3.1. IPv4: Destination Unreachable, Type 3 Code 4

```text
IPv4 sender 203.0.113.25       Router R1                Receiver 198.51.100.20
             |                     |                               |
             | IP packet 1500 DF=1 |                               |
             |-------------------->| next-hop MTU chỉ 1400         |
             |                     X Không thể forward packet lớn |
             |<--- ICMPv4 Type 3 Code 4: Frag Needed; MTU≈1400    |
             |                                                     |
             | Retry bằng IP packet nhỏ hơn (nếu sender xử lý PTB) |
             |---------------------------------------------------->|
```

Thông điệp IPv4 này thuộc **ICMP Destination Unreachable Type 3, Code 4**, thường được gọi `Fragmentation Needed and DF set`. Trong các triển khai hỗ trợ RFC 1191, nó có thể mang **Next-Hop MTU**. Một số thiết bị/trace cũ không điền rõ thông số MTU; đừng mặc định mọi ICMP error đều ghi chính xác một giá trị.

**Nguồn ICMP thường là router không forward được gói**, không nhất thiết là server ứng dụng. Nếu firewall chỉ cho ICMP từ IP server đích mà chặn mọi ICMP từ router trên đường, sender có thể không nhận được tín hiệu PMTUD quan trọng.

### 3.2. IPv6: Packet Too Big, Type 2 Code 0

```text
IPv6 sender                  Router (next-hop MTU 1280)        IPv6 receiver
    |                                   |                          |
    | IPv6 packet 1500                 |                          |
    |---------------------------------->|                          |
    |                                   X router không fragment   |
    |<------- ICMPv6 Type 2 Code 0, MTU=1280 --------------------- |
    |                                                              |
    | Gửi lại với packet size phù hợp theo đường/PMTU             |
    |------------------------------------------------------------->|
```

**ICMPv6 Packet Too Big (Type 2, Code 0)** là loại riêng, không phải ICMPv4 Type 3 Code 4. IPv6 có giới hạn **minimum link MTU 1280 byte** trong mô hình thông thường; mạng tunnel/encapsulation phức tạp phải được thiết kế để đáp ứng yêu cầu IPv6. **Không áp phép thử DF của IPv4 cho IPv6** vì IPv6 không có DF bit theo cách IPv4.

### 3.3. ICMP Echo và ICMP báo lỗi là hai việc khác nhau

| Loại ICMP | Dùng để làm gì | Có phải tín hiệu PMTUD cần thiết? |
|---|---|---|
| ICMPv4 Echo Request/Reply (ping) | Thử reachability/RTT bằng ICMP | Không phải chính thông điệp báo bottleneck |
| ICMPv4 Type 3 Code 4 | Báo IPv4 packet DF không qua được MTU của next hop | **Có**, đối với traditional IPv4 PMTUD |
| ICMPv6 Echo Request/Reply | Thử IPv6 reachability | Không thay thế Packet Too Big |
| ICMPv6 Type 2 Code 0 | Báo IPv6 packet vượt MTU ở chặng ra | **Có**, đối với traditional IPv6 PMTUD |
| ICMPv4 Type 3 Code 3 | Port Unreachable, thường liên quan UDP | Không tương đương PMTU error |
| ICMPv6 Destination Unreachable Type 1 | Mạng/host/port/policy unreachable tùy code | Không phải Packet Too Big |
| ICMP Time Exceeded | TTL/hop limit hết | Dùng trong traceroute, không phải phản hồi PTB |

Một mạng có thể **chặn ping nhưng cho phép ICMP Fragmentation Needed/PTB**, khi đó PMTUD vẫn có thể hoạt động. Ngược lại, **ping nhỏ thành công** không chứng minh PTB cần thiết được cho phép. Không yêu cầu mở toàn bộ ICMP vô điều kiện; cần **cho phép các thông điệp lỗi ICMP cần thiết theo chính sách stateful, kiểm tra embedded packet và chống giả mạo**.

### 3.4. Bên nào nhận ICMP và tại sao chiều về quan trọng?

Nếu client gửi packet lớn, ICMP PTB cần trở về **client**. Nếu server gửi response lớn, ICMP PTB cần trở về **server**. Do đó các log chỉ nhìn firewall **phía client** có thể bỏ qua trường hợp server egress lớn gặp bottleneck rồi ICMP bị chặn **trên đường về server**.

Thông điệp ICMP error thường kèm phần đầu của packet gây lỗi, giúp bên nhận ghép với connection/flow. Trong NAT/conntrack hoặc đường có proxy/tunnel, embedded header có thể là tuple trước/sau translation; ICMP response cần được xử lý đúng để tới **bên gửi packet bị loại**. Chỉ lọc ICMP theo IP server/client cố định trong capture có thể bỏ qua **router phát ICMP**.


## 4. PMTU black hole xảy ra như thế nào?

### 4.1. Chuỗi sự kiện điển hình

```text
Sender                 R1, link MTU 1400            Receiver
   |                           |                       |
   | TCP SYN nhỏ --------------+---------------------->|
   |<-------------------------+--------- SYN-ACK nhỏ    |
   | TCP ACK ------------------+---------------------->|
   |                           |                       |
   | TCP data IP size 1500, DF |                       |
   |-------------------------->X gói lớn bị loại       |
   |                           |                       |
   |         ICMP Frag Needed <+                       |
   |         bị firewall chặn ở chiều về sender         |
   |                           |                       |
   | Retransmit packet 1500 -->X                       |
   | ... ứng dụng timeout                               |
```

Đường đi truyền được các gói nhỏ nhưng không truyền được packet quá PMTU. Router cần gửi báo lỗi kích thước; nếu thông báo này **không tới được bên gửi**, bên gửi có thể tiếp tục thử kích thước quá lớn và tạo một **PMTU black hole**.

Tên “black hole” chỉ **hiện tượng packet lớn bị mất không có thông tin phản hồi hữu ích tới bên phát**, không phải bằng chứng tự thân rằng firewall đã lọc ICMP. PMTUD cũng có thể thất bại nếu router **không phát PTB**, gửi PTB malformed, có NAT/route làm phản hồi không về đúng nguồn, sender bỏ qua PTB, hoặc tunnel xử lý kích thước sai. Đừng đặt nhãn “ICMP blocked” khi chưa kiểm được nơi thông điệp bị mất.

### 4.2. Vì sao handshake hoặc trang nhỏ vẫn hoạt động?

TCP SYN/SYN-ACK/ACK rất nhỏ. Request HTTP header ngắn, DNS answer nhỏ hoặc response health-check ngắn cũng có thể nằm dưới giới hạn đường đi. Khi tới **TLS certificate chain dài, HTTP payload lớn, tệp tải về, upload, API JSON lớn** hoặc stream gửi nhiều segment đầy MSS, packet mới vượt bottleneck.

Tuy nhiên **độ dài dữ liệu ứng dụng không dự đoán trực tiếp IP packet size**. TLS records được TCP segmentation; một request nhỏ vẫn có thể bị gói cùng dữ liệu khác; response lớn có thể được phân thành segment nhỏ đủ lọt PMTU. Hãy quan sát **IP Total Length/payload TCP on-wire và retransmission** thay vì kết luận từ file “lớn hơn 1 MB”.

### 4.3. Đường bị nghẽn theo một chiều, không phải hai chiều

| Hướng | Điều quan sát được | Phép thử tiếp |
|---|---|---|
| Client → server có packet vượt MTU | Server không nhận một số request/upload | Capture client egress, tunnel ingress/egress, ICMP về client |
| Server → client có response lớn vượt MTU | Client nhận handshake/TLS nhưng tải nội dung treo | Capture server egress, router cần gửi PTB về server |
| Cả hai chiều có vấn đề | Upload và download đều lỗi khi payload tăng | Tách flow hai chiều, NAT/ICMP/PMTU cache |
| Chỉ một mạng VPN/IPv6/ECMP hash lỗi | Path khác có bottleneck khác | Cố định IP, source network, connection tuple và thời điểm |

Một phép ping do **client chủ động gửi** thường đo giới hạn theo **client→server** và độ tin cậy của ICMP Echo Reply chiều về. Nó **không đủ** chứng minh PMTU của server→client khi chiều ngược là nơi gặp lỗi. Với đường bất đối xứng, cần phép thử đảo chiều hoặc capture từ bên đang thực sự gửi packet quá lớn.

### 4.4. Những cơ chế khác có thể tránh black hole mà không cần ICMP liên tục

Một số TCP stack có cơ chế dò black hole/giảm MSS sau nhiều lần retransmit. Ứng dụng có thể có **PLPMTUD** (Packetization Layer Path MTU Discovery) chủ động dò kích thước qua phản hồi tầng vận chuyển, ví dụ các biến thể theo RFC 4821/RFC 8899, không phụ thuộc hoàn toàn vào ICMP trên mọi nhánh. QUIC có thể áp dụng **DPLPMTUD** và cơ chế dò gói theo transport.

Bởi vậy hai OS/công cụ khác nhau có thể cho kết quả khác dù cùng đường: một bên giảm size rồi hồi phục, bên kia timeout. Điều đó **không biến việc chặn ICMP cần thiết thành một chính sách tốt**; các giao thức, giai đoạn khởi tạo, endpoint và giới hạn phục hồi rất khác nhau.

## 5. Cách phân biệt PMTUD bị gián đoạn với các lỗi khác

| Quan sát | Có thể phù hợp PMTU black hole? | Điều cần loại trừ |
|---|---|---|
| DNS OK, TCP connect OK, tải tệp lớn treo | Có | HTTP backend, storage, rate-limit, TCP receive window |
| TLS handshake dừng sau một flight lớn | Có | Cert chain/TLS alert, ALPN, TLS version/cipher |
| TCP SYN timeout | Không phải dấu hiệu điển hình của packet lớn | Firewall/route/listener, SYN có thực sự lớn? |
| Ứng dụng trả HTTP 403/503 ngay | Không đủ để gọi PMTU | Auth/WAF/upstream/backend |
| Ping 56-byte OK, ping DF lớn fail | Gợi ý giới hạn size/MTU | ICMP Echo policy/rate-limit, thiếu path tương đương |
| Traceroute có `* * *` ở một hop | Không đặc hiệu | ICMP rate-limit hoặc ECMP probe đi đường khác |
| Chỉ VPN lỗi, direct OK | Có thể do tunnel overhead | Split DNS/proxy, source ACL, VPN auth, routing |
| TCP retransmit packet đầy MSS, không thấy ACK | Có thể do drop oversize | Congestion/loss, receiver drops, packet capture offload |
| ICMP PTB thực tế đến bên gửi, PMTU không giảm | Không chỉ là “ICMP bị chặn” | PTB malformed, tuple không khớp, sender policy/cache |
| Router báo đã phát PTB nhưng sender không nhận | Bằng chứng mạnh về ICMP return path | Log sai flow, capture/filter sai, spoof protection |
| Một request nhỏ và lớn đều thất bại giống nhau | Ít đặc hiệu | DNS/routing/TLS/auth/endpoint khác |

**Quy tắc:** cần đủ bằng chứng về **kích thước packet**, **điểm không forward được**, **sự tồn tại/không tồn tại của ICMP PTB có liên quan** và **hành vi bên gửi**. Nếu chỉ có dòng “HTTP timeout”, hãy để nguyên nhân là *chưa xác định*.

## 6. Thiết kế phép thử đối chứng theo kích thước, nguồn và hướng

### 6.1. Ma trận đối chứng tối thiểu

Giả sử một HTTPS server `198.51.100.20:443`, client văn phòng C1 và client VPN C2:

| Nguồn / tải | GET health nhỏ | GET nội dung lớn | POST payload lớn |
|---|---|---|---|
| C1 — LAN, cùng FQDN/IP | HTTP 200 | HTTP 200 | HTTP 200 |
| C2 — VPN, cùng FQDN/IP | HTTP 200 | Timeout giữa response | Upload treo |

Đây là **dữ liệu giả lập**, không được lấy làm số liệu thực. Ma trận ưu tiên giả thuyết **khác biệt theo đường VPN và kích thước packet**, nhưng có nhiều biến: proxy/VPN route, HTTPS LB backend, session stickiness, auth, ứng dụng tải dữ liệu và HTTP method. Cần dùng **cùng địa chỉ đích/SNI, account được phép, các endpoint có tải kiểm thử phù hợp và thời điểm gần nhau**, cộng capture để xem gói nào mất.

### 6.2. Cố định đúng endpoint và hướng gửi

- Nếu DNS trả nhiều A/AAAA, ghi **IP thực**; dùng `curl --resolve` khi được phép để giữ FQDN/SNI nhưng kiểm đúng IP.
- Nếu client dùng forward proxy, server upstream hoặc CDN, packet thực có thể đi qua **nhiều chặng TCP/TLS**. Ghi chặng nào đang đo, không xem request client→proxy là packet client→origin.
- Dùng cùng TLS version/ALPN hoặc ghi nếu HTTP/3/QUIC khác HTTP/2/TCP.
- Đừng so GET tệp từ cache với POST vào backend khác rồi quy mọi khác biệt cho MTU.
- Thu **packet size, DF/IPv6, retransmission, ICMP, trạng thái TCP/QUIC** ở cả hai phía để bổ sung ứng dụng-level timing.

## 7. Tính kích thước probe ICMP cho một path đơn giản

### 7.1. IPv4 ping: ICMP payload khác IP packet size

Đối với **IPv4 không có IP options**, ICMP Echo header cơ bản dài 8 byte, IPv4 header cơ bản 20 byte:

```text
IPv4 Total Length = ICMP data bytes + 8 ICMP header + 20 IPv4 header

Cần packet 1500 byte: ping payload = 1500 - 28 = 1472
Cần packet 1400 byte: ping payload = 1400 - 28 = 1372
```

Ví dụ Linux, **có quyền gửi ICMP đến endpoint lab**:

```bash
# 1472 B dữ liệu ICMP tạo IPv4 packet 1500 B (header cơ bản), DF
ping -4 -n -c 3 -M do -s 1472 198.51.100.20

# Thử packet khoảng 1400 B
ping -4 -n -c 3 -M do -s 1372 198.51.100.20

# Cạnh trên (nếu MTU/path thiết kế cho phép): packet 1401 B
ping -4 -n -c 3 -M do -s 1373 198.51.100.20
```

`-M do` yêu cầu Linux thiết lập kiểm soát PMTU/DF cho IPv4 và tuân theo PMTU cache; một số phép thử có thể **lỗi ngay tại host** trước khi phát packet vì route/PMTU đã biết. Kết quả “Message too long” tại host **không** tự chứng minh router vừa gửi ICMP. Cần capture client egress và ICMP receive, kiểm cache/route để phân biệt.

Nếu ICMP Echo bị host/firewall chặn, ping có thể timeout dù TCP hoạt động; phép thử **không** định nghĩa “kích thước UDP/TCP chắc chắn lớn nhất”. Xem nó là probe hỗ trợ, không thay cho traffic ứng dụng.

### 7.2. IPv6 ping: không có DF bit IPv4

Với IPv6 base header 40 B và ICMPv6 Echo header 8 B, **không có extension header**:

```text
IPv6 packet 1280 B: ICMPv6 payload ~ 1280 - 40 - 8 = 1232 B
IPv6 packet 1500 B: ICMPv6 payload ~ 1500 - 40 - 8 = 1452 B
```

Ví dụ Linux (khả năng triển khai `ping` và quyền ICMPv6 có thể khác nhau):

```bash
ping -6 -n -c 3 -s 1232 2001:db8:100::20
ping -6 -n -c 3 -s 1452 2001:db8:100::20
```

`2001:db8::/32` là dải IPv6 tài liệu. **Không dùng `-M do` như bằng chứng IPv6 có DF giống IPv4.** ICMPv6 Packet Too Big mới là thông điệp báo giới hạn của router IPv6. Header mở rộng, encapsulation và cách stack đặt fragment headers có thể ảnh hưởng kích thước thực, phải xem capture/trace.

### 7.3. Kết quả thực nghiệm không phải “đo chính xác PMTU” nếu thiếu bằng chứng

Nếu một probe size 1372 thành công nhưng 1373 timeout, **không đủ** khẳng định PMTU chính xác 1400. Host đích có thể áp policy ICMP Echo theo size, rate-limit, đường ECMP cho các probe khác nhau, hoặc fragment/ICMP error bị lọc. Muốn kết luận 1400, cần xác nhận packet IP thực dài bao nhiêu, router bottleneck nào phát PTB ghi MTU gì, đường đi-về và hành vi ứng dụng cùng path.

Cần giới hạn số probe trên production: ICMP Echo kích thước lớn hoặc liên tục có thể bị rate-limit, ảnh hưởng giám sát và gây báo động an ninh. Không chạy flood, quét nhiều host/port hay thay routing chỉ để “tìm đúng MTU”.


## 8. Linux: quan sát interface MTU, route và PMTU cache

### 8.1. Xem trạng thái local trước

```bash
# Interface và MTU đang cấu hình; đây là local link MTU, không phải PMTU
ip -br link
ip -d link show
ip -4 route
ip -6 route

# Route và IP nguồn dự kiến tới endpoint lab
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

# Trạng thái interface và counters nếu cần
ip -s link show
```

Kết quả `mtu 1500` trên `eth0` chỉ nói **interface đó** nhận packet theo cấu hình, không chứng minh tunnel/gateway có cùng PMTU. `ip route get` có thể hiển thị exception hoặc hint MTU đã được cache trên một số hệ thống/kernel, nhưng không phải công cụ đo PMTU end-to-end chắc chắn. Nếu ứng dụng chạy trong **container, network namespace, VRF hoặc VPN**, phải kiểm context của chính tiến trình; route trên host mặc định có thể khác.

### 8.2. tracepath — công cụ gợi ý PMTU của một loại probe

```bash
# Khi được cài; hoạt động phụ thuộc ICMP response và quyền trên mạng
tracepath -n 198.51.100.20

# IPv6 nếu đường lab được cấu hình
tracepath -n 2001:db8:100::20
```

`tracepath` thường dùng UDP probe và các ICMP error để ước lượng đường và thông tin pmtu. Một dòng `pmtu 1400` có thể là hint hữu ích nhưng phải xác định **probe dùng transport nào, route nào, tại thời điểm nào, có PTB nhận được ở đâu**. Không mặc định TCP/443 ứng dụng dùng đúng hash path/MTU như UDP probe của tracepath, đặc biệt dưới ECMP, NAT hoặc policy routing.

Nếu `tracepath` không có hoặc không được phép, **không cần cài hay sửa môi trường sản xuất** chỉ để dùng công cụ; `ping` có size/DF, route, capture và telemetry thiết bị có thể đủ để đặt giả thuyết.

### 8.3. Socket TCP thực và dấu hiệu retransmit

```bash
# Quan sát trạng thái socket TCP và thông tin TCP mà kernel hiển thị
ss -tin

# Thống kê networking tổng quát, nếu nstat có mặt
nstat -az

# Tùy kernel, kiểm chế độ TCP MTU probing ở mức READ ONLY
sysctl net.ipv4.tcp_mtu_probing
```

`ss -ti` có thể hiển thị các trường như `pmtu`, `mss`, `advmss`, retrans, RTT và congestion state. Các trường cụ thể tùy kernel/phiên và **không phải một cuộc đo path độc lập**. Xem **đúng socket tới đúng IP/port** và cửa sổ đang xảy ra lỗi, không đọc một kết nối khác rồi quy cho incident.

`net.ipv4.tcp_mtu_probing` liên quan cơ chế thăm dò TCP trong một số kernel Linux (thường có các chế độ disabled/black-hole responsive/always). **Chỉ đọc** để hiểu vì sao Linux có thể tự phục hồi khác một hệ điều hành khác; không thay sysctl production hay bật cơ chế probing hàng loạt khi chưa có kế hoạch đo/rollback.

Counter `nstat` là tích lũy trên host và cách đặt tên khác nhau; muốn biết có liên quan flow lỗi phải đo **delta trước/sau** và kết hợp capture. Một số counters fragmentation/drop cao có thể do workload khác, không tự chứng minh ICMP PTB bị chặn.

## 9. Windows: phép thử DF IPv4 và giới hạn của công cụ

### 9.1. Xem MTU và route cục bộ

```powershell
# IP/interface, IPv4/IPv6 MTU và các tuyến có liên quan
Get-NetIPConfiguration
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, InterfaceMetric
Get-NetRoute

# Cách xem MTU IPv4 của subinterface nếu cần
netsh interface ipv4 show subinterfaces
```

`NlMtu` là giá trị interface L3, **không phải Path MTU** sau VPN/tunnel. Đảm bảo kiểm interface được ứng dụng dùng, không chỉ card Ethernet khi VPN đang bật.

### 9.2. IPv4 ping có DF với payload cụ thể

Trên Windows, `-f` yêu cầu **Don't Fragment** cho IPv4; `-l` là kích thước phần **ICMP Echo data**:

```powershell
# Packet IPv4 khoảng 1500 B nếu không có IP options
ping -4 -f -l 1472 -n 3 198.51.100.20

# Packet IPv4 khoảng 1400 B trong mô hình header cơ bản
ping -4 -f -l 1372 -n 3 198.51.100.20

# Kiểm khác biệt đúng 1 B trong lab, không flood
ping -4 -f -l 1373 -n 3 198.51.100.20
```

Một thông báo tương tự `Packet needs to be fragmented but DF set` có thể xuất phát từ hệ điều hành dựa trên MTU local hoặc do router trả ICMP; **không phân loại nguồn tín hiệu từ câu chữ đó**. Nếu không có echo reply, có thể ICMP Echo bị chặn, không nhất thiết PMTUD của TCP hỏng.

Không dùng `ping -f` cho IPv6 theo giả định IPv6 có DF bit như IPv4. Khi cần thử IPv6, chọn công cụ IPv6 phù hợp, ghi extension-header/size và ICMPv6 PTB thay vì áp máy móc số 1472.

### 9.3. Test-NetConnection chỉ kiểm kết nối TCP cơ bản

```powershell
# Chỉ xác nhận TCP connect, không kiểm được payload lớn/PMTUD
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed

# Cố định hostname/IP khi phiên bản curl.exe hỗ trợ --resolve
curl.exe -v --connect-timeout 5 --max-time 20 --resolve app.lab.test:443:198.51.100.20 https://app.lab.test/health
```

`TcpTestSucceeded=True` có thể đi cùng một sự cố black hole khi server bắt tay tốt nhưng **data segments lớn không đến client**. Nếu browser và curl khác nhau, kiểm proxy, IPv4/IPv6, TLS/HTTP version, connection reuse và cert chain; đừng đồng nhất bất kỳ timeout sau connect là MTU lỗi.

Capture Windows có thể dùng Wireshark/Npcap, Packet Monitor (`pktmon`) hoặc công cụ doanh nghiệp cho phép. Một số thao tác cần quyền quản trị hoặc tạo file chứa thông tin nhạy cảm. Thu theo interface, timestamp, source/destination và flow đang lỗi; tránh vô hiệu hóa firewall hoặc thay MTU để “thử vận may”.

## 10. Đọc packet capture: gói bị loại và PTB đi về đâu?

### 10.1. Chọn bộ lọc không loại mất ICMP từ router

Ví dụ tại Linux client hoặc server (thay interface theo môi trường):

```bash
# TCP/443 của endpoint và tất cả ICMP/ICMPv6 tại điểm đo
# Không lọc ICMP theo 'host server' vì ICMP có thể từ router trung gian.
sudo tcpdump -ni eth0 -tttt -vvv -c 200 \
  '(tcp and host 198.51.100.20 and port 443) or icmp or icmp6'

# Chỉ ICMPv4 Fragmentation Needed và ICMPv6;
# nếu có quyền capture để đối chiếu rõ lỗi kích thước
sudo tcpdump -ni eth0 -tttt -vvv -c 120 \
  '(icmp and icmp[0] == 3 and icmp[1] == 4) or icmp6'
```

Lưu ý các bộ lọc trên giả định capture ở điểm nhìn thấy IPv4/IPv6 **chưa bị encapsulation thay đổi**. Trên gateway VPN, muốn thấy outer ICMP cần capture ở interface underlay; để thấy packet IP trong tunnel cần capture overlay. Tránh filter chỉ theo TCP source/dest port khi IP fragmentation đã khiến fragment sau không có header vận chuyển.

### 10.2. Wireshark display filters gợi ý

```text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
ip.flags.df == 1
ip.len > 1400
tcp.analysis.retransmission
tcp.analysis.lost_segment
```

Filter này chỉ giúp **tìm ứng viên**, không tự chứng minh nhân quả. `ip.len` là kích thước **IPv4 packet**, không phải `frame.len`; IPv6 packet size cần đọc IPv6 header + payload và extension headers. TCP analysis có thể phân loại retransmission theo những packet nhìn thấy tại điểm capture; khi capture mất gói, nhãn `lost_segment` không chứng minh packet thật bị mất trên mạng.

### 10.3. Phải ghép ICMP PTB với gói gây lỗi

Một log có thể ghi:

```text
10:00:01.100 server -> client: IPv4 length 1500, DF=1, TCP:443 -> :53124
10:00:01.102 router -> server: ICMP Type 3 Code 4, next-hop MTU 1400
                    quoted packet: server:443 -> client:53124
```

Phần **quoted original packet** trong ICMP dùng để đối chiếu IP/protocol/port hoặc thông tin đủ để định danh flow. Nếu ICMP về trễ hoặc trích dẫn thiếu bytes, việc ghép có thể khó; không lấy một PTB của connection khác làm bằng chứng cho incident. NAT có thể đổi header trích dẫn; cần session translation log để ghép.

Một ICMP PTB có thể bị giả mạo trên Internet; OS/firewall có thể xác thực nội dung error với state và loại bỏ **PTB không khớp**. Nếu sender nhìn thấy raw PTB ở capture mà không cập nhật PMTU, cần xem security policy, source validation, quoted headers và xử lý của TCP/QUIC stack, **không đơn giản nói “ICMP không bị chặn vậy mọi thứ OK”**.

### 10.4. Host offloading có thể làm kích thước nhìn thấy sai

TSO/GSO (trên sender) hoặc GRO/LRO (trên receiver) có thể làm capture trên host thấy buffer/segment vượt MTU vật lý. Điều đó **không có nghĩa** packet IP 64 KB đã đi trên cáp Ethernet MTU 1500. Khi cần chứng minh **packet on-wire**, ưu tiên capture ở điểm phù hợp bên ngoài NIC (SPAN/TAP), gateway/tunnel dataplane hoặc quan sát IP Total Length sau segmentation; đánh dấu rõ vị trí capture và cấu hình offload.

Không tắt offload trên hệ thống sản xuất chỉ để “làm đẹp PCAP”; thay đổi ấy có thể ảnh hưởng CPU/tải/throughput và làm hiện tượng khác đi. Nếu cần đối chứng offload trong lab, phải có kế hoạch và ghi rõ điều kiện thay đổi.

## 11. Chứng minh ICMP PTB bị chặn, không chỉ suy từ timeout

Giả sử router R1 là bottleneck MTU 1400, server S phát packet 1500 DF tới client C. Thiết kế bằng chứng **hai chiều**:

| Điểm đo | Bằng chứng mong đợi | Suy luận |
|---|---|---|
| **Server egress** | Packet IPv4 length 1500 DF=1 thực sự rời server | Có packet đủ lớn để kích hoạt bottleneck |
| **R1 ingress** | Nhận chính packet đó | Biết packet tới chặng cần kiểm |
| **R1 forwarding** | Không forward do next-hop MTU 1400; counter/trace có lý do size | Khác với firewall ACL drop/congestion |
| **R1 ICMP egress** | Phát ICMP Type 3 Code 4, quoted packet khớp, MTU 1400 | Router tạo tín hiệu PMTUD |
| **Firewall ICMP ingress** | Nhận ICMP từ R1 nhưng rule drop/deny khớp | **Chứng cứ trực tiếp ICMP bị chặn** |
| **Server ICMP ingress** | Không nhận thông điệp này trong cửa sổ được đồng bộ | Phù hợp với PTB bị mất trên đường về |
| **Server TCP** | Re-transmit packet cùng size hoặc không hạ PMTU | Hành vi của bên gửi giải thích timeout |

Nếu R1 **không phát ICMP** thì lỗi không thể được mô tả đơn giản là “firewall đã chặn ICMP được gửi”; cần điều tra chính R1/tunnel/ICMP generation/rate limiting. Nếu firewall thấy **allow** nhưng server không nhận, kiểm routing/NAT/zone sau firewall. Nếu server **có nhận PTB** nhưng vẫn gửi packet lớn, xem sender stack, quote validity, PMTU cache/PLPMTUD, offload và flow khác.

Một firewall có thể xử lý ICMP error theo quy tắc **related/established** dựa trên quoted packet; nếu packet error đi qua NAT không được map về đúng flow, nó có thể bị coi là invalid. Vì vậy không chỉ kiểm “allow ICMP type3/code4” mà phải xác nhận rule/policy **cho flow thực và chiều thực**, kèm logs/counters. Không tắt tất cả kiểm tra ICMP source hoặc mở toàn bộ ICMP không giới hạn để sửa nhanh.

## 12. MTU trong tunnel, overlay và VPN

### 12.1. Vì sao interface 1500 nhưng tunnel chỉ mang inner packet nhỏ hơn?

Tunnel encapsulation chèn **outer IP/UDP/GRE/IPsec/VXLAN/WireGuard headers, encryption/authentication overhead**, làm giảm khoảng trống còn lại cho packet IP bên trong khi underlay MTU cố định.

```text
Underlay IP MTU = 1500 (ví dụ)
Encapsulation overhead toàn bộ = 60 byte (chỉ ví dụ)
=> Inner packet MTU hữu dụng xấp xỉ 1440 byte

Client gửi inner packet 1500 DF
    |
VPN/Tunnel gateway muốn thêm 60 byte outer headers
    |
Outer packet sẽ vượt 1500 -> cần xử lý MTU/PMTUD phù hợp
```

Không dùng `60 byte` như hằng số cho mọi tunnel. Overhead thay theo IPv4/IPv6 underlay, chế độ ESP, UDP encapsulation, VLAN, VXLAN, GRE, WireGuard, option/tag và thiết kế vendor. Một tunnel có thể hỗ trợ fragment/reassembly ở lớp ngoài hoặc phát ICMP cần thiết về nguồn inner; hành vi phải kiểm bằng capture **cả inner và outer**.

### 12.2. Đường truyền/encapsulation không đồng nhất giữa hai chiều

```text
C1 -> R1 -- VPN tunnel A (effective MTU 1400) --> R2 -> S
C1 <- R1 <-- another path / failover ------------ R2 <- S
```

Tunnel MTU đã cấu hình trên hai đầu có thể khác; ECMP/hardware offload đổi đường và PMTU thay khi failover. ICMP từ dưới tunnel đôi khi trích dẫn **outer packet**; gateway phải xử lý và chuyển thông tin cần thiết về đúng bên gửi inner packet theo cơ chế tunnel. Khi thấy ICMP ở underlay mà client inner không thấy, cần kiểm **gateway có chuyển/diễn giải tín hiệu** hay không, không đổ ngay cho firewall cuối.

### 12.3. IPv6 và yêu cầu minimum MTU

IPv6 thường giả định link có MTU tối thiểu **1280 byte**. Nếu underlay/tunnel có hạn chế khiến inner IPv6 không thể mang packet tối thiểu, triển khai tunnel cần xử lý fragmentation/encapsulation phù hợp ở **đầu cuối** theo chuẩn và thiết kế. Router IPv6 trung gian **không** fragment IPv6 packet; ICMPv6 PTB phải được xử lý an toàn để sender điều chỉnh kích thước.

Không giảm MTU IPv6 tùy tiện dưới ngưỡng 1280 như workaround thông thường; trước hết xác định encapsulation overhead, PMTUD, route và khả năng tunnel cung cấp đường IPv6 đúng chuẩn.


## 13. MSS clamping: giải pháp có điều kiện, không phải cách “mở PMTUD”

### 13.1. Vì sao sửa MSS trong SYN có thể làm TCP chạy?

Một thiết bị trên đường có thể điều chỉnh **TCP MSS option** trong SYN/SYN-ACK theo PMTU/tunnel đã biết, để TCP peer chọn segment payload nhỏ đủ lọt đường. Với ví dụ IPv4 PMTU 1400 và header cơ bản, giá trị MSS 1360 là **mức tính toán lý tưởng**; options và policy thực tế cần được tính thêm bởi stack/thiết bị.

```text
Client ---- TCP SYN, advertised MSS 1460 ----> VPN gateway
VPN gateway (MSS clamp theo chính sách) ----> Server thấy MSS ≤1360

Server gửi TCP data segments nhỏ theo MSS nhận được
  => các IPv4 packets thường không vượt giới hạn tunnel 1400
```

Nếu server→client thường có TCP segment quá lớn và các ICMP Frag Needed bị chặn, MSS clamping có thể làm **triệu chứng TCP hết timeout**. Tuy vậy thao tác đó không làm ICMP PTB “chạy lại”, mà chỉ **tránh tạo quá nhiều packet vượt PMTU cho các flow TCP có MSS negotiation**.

### 13.2. Giới hạn phải ghi rõ

- MSS là option **TCP SYN/SYN-ACK**, không áp cho UDP/QUIC, ICMP, nhiều traffic IP không dùng TCP; không chữa mọi packet-size issue.
- Thiết bị phải thấy được handshake và áp chính sách đúng chiều/đúng tunnel. TCP connection đã tồn tại thường không tự thay advertised MSS vì rule mới.
- MTU thay khi chuyển route, VPN roaming/failover, ECMP hoặc tunnel overhead thay đổi; MSS cố định có thể **quá cao hoặc quá thấp** cho một số đường.
- MSS quá thấp có thể tăng số segment/overhead và ảnh hưởng throughput; không đặt MSS cực nhỏ trên toàn hệ thống theo phỏng đoán.
- Một số traffic ở tunnel nhiều lớp, IPsec hoặc offload không được mô tả đúng chỉ bằng MSS tại một gateway.

**Thứ tự ưu tiên:** xác định bottleneck và ICMP feedback, sửa chính sách cho **ICMP PTB/Fragmentation Needed hợp lệ** theo thiết kế. Chỉ chọn MSS clamping hoặc điều chỉnh MTU **có phạm vi** khi kiến trúc/thiết bị yêu cầu, đã đo và có phương án rollback.

### 13.3. Tại sao giảm MTU trên client có thể che nguyên nhân?

Nếu client đổi interface MTU từ 1500 xuống 1400, client có thể không phát packet lớn trên **đường client→server**; ứng dụng được phục hồi trong lần thử đó. Nhưng server vẫn có thể gửi packet lớn về client khi server không nhận PMTU feedback. Đồng thời các ứng dụng không qua tunnel hoặc các flow khác sẽ dùng MTU nhỏ hơn, tăng overhead.

Vì vậy “đổi MTU client xong hết lỗi” là **đối chứng hỗ trợ giả thuyết kích thước**, không đủ để quy root cause cho **ICMP bị chặn**. Phải xác minh server→client và router/firewall thực tế đã xử lý PTB thế nào.

## 14. PMTUD theo giao thức: TCP, TLS, DNS, QUIC và UDP

### 14.1. TCP retry và black-hole probing

TCP có retransmission khi không thấy ACK. Nếu packet bị loại do MTU quá nhỏ mà feedback PTB mất, sender có thể gửi lại cùng segment size nhiều lần. Một số stack có cơ chế giảm size sau timeout hoặc thăm dò PMTU mà không chỉ dựa vào ICMP; khác biệt phiên bản OS và config khiến triệu chứng từ **treo dài** đến **chậm rồi hồi phục**.

```text
Server: TCP data 1460 B trong IPv4 packet size 1500 DF=1
Router: next-hop MTU 1400 -> discard + ICMP Needed
ICMP:  bị chặn trước server
Server: retransmit cùng packet lớn hoặc áp cơ chế black-hole detection
Client: chờ dữ liệu, sau timeout ứng dụng có thể báo lỗi
```

Không coi một nhãn `tcp.analysis.retransmission` đơn lẻ là bằng chứng MTU. Congestion, queue overflow, wireless loss, delayed ACK, capture drop cũng có thể tạo TCP retransmission.

### 14.2. TLS certificate chain và HTTPS “chỉ tải được trang nhỏ”

Một TLS handshake có nhiều flight. Certificate chain và các thông điệp liên quan có thể lớn hơn handshake ban đầu; ở TLS 1.3, Certificate thường được **mã hóa** sau ServerHello nên capture thụ động không nhất thiết đọc được cert. Khi một flight bị TCP mất do packet quá PMTU, người dùng có thể thấy `SSL handshake timeout` dù chứng thư hoàn toàn hợp lệ.

Phải phân biệt:

| Quan sát TLS | Hướng điều tra |
|---|---|
| Không có TCP SYN-ACK | Trước TLS; route/firewall/listener |
| TCP tốt, handshake im lặng kèm large TCP data/retransmission | PMTU, packet loss, tunnel, TCP receive path |
| Có TLS alert hoặc verify error rõ ràng | Cert/chain, SNI/ALPN, TLS policy và clock |
| TLS thành công, HTTP 503/504 trả ngay | Proxy/backend/upstream, không quy mặc định MTU |
| TLS thành công, response lớn chậm/treo nhưng nhỏ OK | PMTU/transport là giả thuyết; cần so packet sizes |

Không dùng `curl --insecure` hoặc tắt TLS verification làm “sửa MTU”. Nếu TLS cert lỗi thật, bỏ validation chỉ che lỗi bảo mật.

### 14.3. DNS UDP lớn và EDNS(0)

DNS query và answer nhỏ có thể qua UDP/53 tốt; answer DNSSEC/record lớn có thể cần UDP payload lớn hơn, phân mảnh IPv4 hoặc không đi qua firewall/tunnel. Client DNS có thể timeout dù các tên nhỏ vẫn resolve.

Nếu server trả DNS response có **TC=1 (truncated)**, resolver có thể thử lại qua TCP/53. Đây là cơ chế DNS ứng xử với giới hạn kích thước, **không chứng minh ICMP PTB bị chặn**. Với EDNS(0), kích thước UDP receive buffer được quảng bá ảnh hưởng kích thước response; giá trị **1232 byte** thường được sử dụng để giảm rủi ro fragmentation trên đường IPv6 MTU tối thiểu khi không có extension headers, nhưng không phải phép sửa chung cho mọi mạng.

Kiểm DNS response có tới được client không, UDP/IP fragments, ICMP cần thiết, fallback TCP và resolver logs; đừng đổi EDNS buffer cho toàn tổ chức trước khi xác định đường lỗi.

### 14.4. QUIC/HTTP3 và giới hạn minimum Initial

QUIC chạy trên UDP. Trong **QUIC v1**, datagram mang **client Initial** cần có **UDP payload ít nhất 1200 byte**; với IPv4/IPv6 cơ bản, tổng packet tương ứng xấp xỉ **1228/1248 byte**, chưa tính extension/encapsulation. Điều này có thể đi qua path MTU thông thường nhưng gặp vấn đề khi tunnel hoặc firewall xử lý UDP lớn sai.

**Không có TCP MSS clamping cho QUIC.** QUIC dùng cơ chế vận chuyển riêng, packet loss detection, connection ID và có thể DPLPMTUD theo implementation. Một phép HTTP/2/TCP chạy được **không chứng minh HTTP/3/UDP chạy được**, và ngược lại; CDN/LB/policy cũng có thể phục vụ hai đường khác nhau.

```bash
# Xem curl build có HTTP3 hay không
curl -V

# Chỉ khi công cụ hỗ trợ và endpoint lab có HTTP/3
curl --http3-only -v --connect-timeout 5 --max-time 20 \
  https://app.lab.test/health

# Đối chứng HTTP/2 qua TCP/TLS
curl --http2 -v --connect-timeout 5 --max-time 20 \
  https://app.lab.test/health
```

`--http3-only` giúp tránh fallback âm thầm sang TCP; nếu curl build không hỗ trợ HTTP3 thì đó là **giới hạn công cụ**, không phải UDP timeout. Khi QUIC handshake có packet hai chiều nhưng HTTP3 trả lỗi ứng dụng, không đồng nhất với PMTU black hole.

## 15. Tường lửa: cho phép ICMP cần thiết nhưng vẫn duy trì chính sách an toàn

### 15.1. Không phải quy tắc “cho phép mọi ICMP”

ICMP PTB/Fragmentation Needed là **error feedback** của một flow. Firewall bảo mật tốt cần cho phép **các ICMP error hợp lệ** qua đúng zone/hướng theo chính sách, kiểm quoted header với flow nếu stateful, giới hạn rate hợp lý và chống spoof.

| Policy thường gặp | Rủi ro vận hành | Cách kiểm |
|---|---|---|
| Deny tất cả inbound ICMP | Chặn cả PTB/Frag Needed cần cho sender | Log ICMP Type/Code, source router, quoted tuple |
| Chỉ allow ICMP Echo | Ping được nhưng PMTUD vẫn bị chặn | Tìm type3/code4 hoặc ICMPv6 type2 |
| Allow ICMP từ đúng server IP | PTB phát từ router khác IP bị drop | Liệt kê router source hợp lệ và verify packet |
| NAT không xử lý related ICMP error | Feedback không được map về flow sau NAT | Conntrack/session translation, quoted packet |
| ICMP rate limit quá mạnh | Một số PTB cần thiết không đến dưới tải | Counters, matched drop/time window |
| Allow không kiểm tra nội dung | Rủi ro spoofed ICMP ảnh hưởng session/PMTU | Stateful validation/anti-spoofing policy |

Không dựa riêng vào câu `icmp denied`: cần **loại, mã, nguồn phát, hướng đi, IP và phần header gốc được quote**. Lỗi có thể phát từ link MTU nội bộ nhưng đi qua một firewall ở **chiều về sender**, khác với luồng dữ liệu đang xét.

### 15.2. IPv6 PTB có tính đặc biệt

ICMPv6 được dùng trong các chức năng nền tảng khác ngoài PMTUD (Neighbor Discovery, Router Advertisement, v.v.). Một chính sách “chặn mọi ICMPv6” có thể phá cả reachability lẫn PMTUD; nhưng “mở ICMPv6 hoàn toàn” không đồng nghĩa an toàn. Theo chính sách tổ chức, cho phép **ICMPv6 Type 2 Packet Too Big** hợp lệ, cùng các loại ICMPv6 thiết yếu, với kiểm tra nguồn/flow và rate control.

Nếu có IPv6 firewall trên VPN gateway, cần kiểm cả **inner IPv6 PTB** và **outer ICMP/ICMPv6** liên quan tunnel, vì feedback có thể cần được relay từ underlay về sender bên trong.

### 15.3. Chứng minh nơi PTB bị chặn

Một ca đủ bằng chứng thường có: R1 nhận oversized DF packet → R1 phát PTB tương ứng → firewall F nhận và log **drop** PTB khớp → sender **không nhận** → sender tiếp tục phát packet vượt MTU. Khi đó kết luận “F chặn ICMP cần cho PMTUD” có cơ sở tốt hơn nhận xét “ping gói lớn timeout”.

Nếu F log allow nhưng sender không nhận, theo dõi qua firewall egress, route chiều về, NAT translation và host OS. Nếu sender nhận ICMP nhưng không giảm kích thước, xem kiểm tra quoted header/source, cache và sender implementation; không kết luận firewall là nguyên nhân.

## 16. Khả năng giữ trạng thái qua NAT, firewall HA và ECMP

### 16.1. ICMP phải được ghép về đúng flow

Một NAT gateway có thể đổi source IP/port của packet TCP/UDP. ICMP PTB phát trên đường có **quoted packet header theo tuple sau NAT**; thiết bị NAT cần đối chiếu mapping để chuyển feedback về đúng endpoint trong mạng riêng. Nếu conntrack zone/state sai, NAT không biết phiên hoặc ICMP bị policy coi là invalid, sender gốc có thể không nhận PTB.

Conntrack entry xuất hiện chưa đủ chứng minh ICMP feedback được forward; cần xem **ICMP ingress/egress cùng quoted tuple** tại NAT. Không xóa conntrack table để kiểm một giả thuyết vì có thể phá mọi session.

### 16.2. Đường ECMP hoặc failover không đồng nhất

Một ứng dụng có thể kết nối tốt từ client A nhưng lỗi từ client B vì ECMP hash chọn tunnel khác MTU. Ngay trong cùng nguồn/đích, thay source port làm flow đi nhánh khác. Traceroute UDP/ICMP có thể **không** theo cùng next-hop như TCP/443.

Trong cụm firewall HA, packet dữ liệu có thể qua node F1 còn PTB return qua F2 không có state tương ứng. Lúc đó lỗi là **ICMP state/routing** hơn là “tất cả ICMP đã bị tắt”. Thu HA state sync, session IDs và flow path trước khi sửa chính sách.

### 16.3. PMTU cache và thời gian đo

Sender có thể giữ PMTU estimate một thời gian; sau route/failover thay đổi, lần thử khác có thể dùng size khác. Một HTTP request thành công sau vài lần retry không chứng minh ICMP đã được mở, vì TCP/PLPMTUD có thể tự dò lại. Khi thu dữ liệu cần ghi **đúng thời điểm connection mới, PMTU đã được cache hay chưa, packet size và path**. Không xóa toàn bộ routing/PMTU cache trên production để ép tái hiện.


## 17. Case study A — VPN giảm PMTU, firewall chặn ICMP Frag Needed

**Bối cảnh giả lập:** nhân viên tại chi nhánh gọi API qua VPN. Cùng FQDN/IP `app.lab.test → 198.51.100.20`, TCP/443 và HTTP health-check thành công nhưng tải tài liệu hoặc POST JSON lớn treo. Từ mạng trực tiếp ngoài VPN thì tốt.

### 17.1. Timeline có bằng chứng

```text
10:10:00.000 Client C 203.0.113.25:53124 -> Server S 198.51.100.20:443
             TCP SYN/SYN-ACK/ACK hoàn tất qua tunnel
10:10:00.040 Client gửi IPv4 TCP data length 1500 DF=1
10:10:00.043 Router R1: link egress tunnel có effective MTU 1400
             discard data packet, phát ICMPv4 Type 3 Code 4 MTU=1400
10:10:00.044 Firewall F nhận ICMP từ R1 tới C, log DROP ICMP T3/C4
10:10:00.050 Client C không nhận PTB; TCP tiếp tục retransmit segment lớn
10:10:15.000 Application timeout
```

Ở đây payload upload phía **client→server** là hướng lỗi. Phép đo gồm capture client egress, tunnel R1 ingress, R1 PTB egress, firewall ingress/drop và client ICMP ingress; quoted header của PTB khớp flow TCP đang lỗi. Điều đó **chứng minh cụ thể** điểm feedback bị chặn, không chỉ phỏng đoán từ việc “VPN có overhead”.

### 17.2. Phép đối chứng và hành động

- Cùng client, cùng IP/SNI qua đường trực tiếp: large request hoàn thành.
- Cùng VPN, phép gửi packet nhỏ đi qua; packet vượt MTU bị loại tại R1.
- Đo một connection mới khác vẫn xuất hiện cùng pattern, không chỉ TCP connection cache cũ.
- Nhóm mạng xác nhận policy F có **được phép forward ICMP error hợp lệ** tới bên gửi theo quy định và điều chỉnh trong change đã duyệt, giữ anti-spoof validation.

**Hậu kiểm:** client nhận PTB hợp lệ, giảm packet size hoặc transport điều chỉnh, upload lớn hoàn tất; HTTP/2/TCP, QUIC nếu có và các mạng đối chứng không suy giảm. Không tự hạ MTU mọi laptop hoặc allow toàn bộ ICMP từ Internet.

## 18. Case study B — Ping chiều client tốt nhưng TLS response lớn từ server treo

**Bối cảnh giả lập:** client `203.0.113.25` truy cập web `198.51.100.20`. TCP handshake và request ngắn qua client→server thành công. Server bắt đầu gửi TLS handshake flight/certificate chain lớn hoặc HTTP response có nhiều data; client không nhận được một số segment.

### 18.1. Chỉ nhìn client dễ gây nhầm

```text
Client -> Server: SYN, ACK, ClientHello nhỏ đều tới
Server -> Client: TCP data segments dài
Một gateway trên Server -> Client có MTU 1400
Router không forward được IPv4 packet length 1500 DF=1
Router gửi ICMP Fragmentation Needed trở về SERVER (bên gửi data)
Firewall phía server chặn ICMP feedback
Server tiếp tục retransmit, client chờ TLS/HTTP
```

Client chạy `ping -M do -s 1472` tới server có thể **thành công** theo hướng client→server và đường của ICMP Echo. Điều đó không loại trừ PMTU nhỏ trên hướng **server→client**. Kể cả ping chiều ngược, nếu server/CDN dùng flow path riêng, cũng cần packet capture traffic ứng dụng.

### 18.2. Cần chứng minh điều gì?

1. Log client cho thấy dừng ở bước nào: chưa TCP, đang handshake TLS, hay đã HTTP.
2. Server egress gửi packet IP kích thước bao nhiêu, DF ra sao và retransmission thế nào?
3. Router nào trên **server→client** không forward được gói?
4. Router có phát PTB về **server**? Firewall ở đâu log drop?
5. Server nhận PTB không và TCP PMTU/MSS có thay đổi không?

**Lưu ý TLS 1.3:** Certificate có thể được mã hóa trên dây; capture không giải mã không đủ kết luận cert “chưa được gửi”. Cần TLS endpoint logs và packet TCP sizes. Nếu có TLS alert `certificate expired` thật, đó là vấn đề verification, không phải PMTUD.

## 19. Case study C — IPv6 Packet Too Big bị coi nhầm là ICMP không cần thiết

**Bối cảnh giả lập:** hệ thống dual-stack, IPv4 HTTPS hoạt động bình thường, IPv6 kết nối TCP tới `2001:db8:100::20` tốt với gói nhỏ nhưng tải dữ liệu lớn treo.

### 19.1. Bằng chứng giả lập

```text
IPv6 sender -> router R6: packet size 1500
R6 outgoing path MTU 1280
R6 -> sender: ICMPv6 Packet Too Big, Type=2 Code=0 MTU=1280
Firewall IPv6: rule "block ICMPv6 error", action DROP
Sender: không thấy PTB, gửi lại packet quá lớn
```

Trong IPv6, router **không fragment** packet. Đây không phải IPv4 ICMP Type 3 Code 4, cũng không phải một lệnh ping IPv4 `-f`. Hệ thống có thể vẫn làm Neighbor Discovery, TCP handshake và ICMPv6 Echo nhỏ bình thường nhưng không có **Packet Too Big** được phép quay lại sender.

### 19.2. Hành động theo chính sách

Chủ quản trị xác nhận ICMPv6 **Type 2** từ router về sender bị chặn và quoted packet hợp lệ. Điều chỉnh rule **đúng hướng/zone/type, chống giả mạo và rate limit phù hợp**. Kiểm sender giảm packet size và giao tiếp IPv6/HTTPS thành công, đồng thời xác nhận ND/RA và các nhóm IPv6 khác không bị ảnh hưởng.

Không chuyển mọi client sang IPv4 như “giải pháp dài hạn” khi IPv6 là phần được hỗ trợ của hệ thống. Nếu IPv6 path thực sự không thể mang packet 1280 tối thiểu, xem thiết kế tunnel/link thay vì cứ giảm MTU thấp hơn.

## 20. Case study D — ICMP tới sender nhưng sender bỏ qua vì không khớp flow

**Bối cảnh giả lập:** một firewall NAT đổi IP nguồn/port của client; router upstream gửi ICMP Fragmentation Needed về public IP đã NAT. Capture tại bên ngoài NAT nhìn thấy PTB, nhưng phía client không nhận; log firewall báo invalid related ICMP.

### 20.1. Vì sao “ICMP có mặt trên dây” chưa đủ?

```text
Client inside:   10.20.0.30:53124 -> 198.51.100.20:443
NAT outbound:    203.0.113.25:62010 -> 198.51.100.20:443
Router PTB:      ICMP tới 203.0.113.25
Quoted header:   203.0.113.25:62010 -> 198.51.100.20:443
NAT state:       bị xóa, khác zone hoặc không map được quoted tuple
Result:          ICMP không tới client 10.20.0.30
```

Đường dữ liệu có thể đi qua một stateful device A, PTB quay về qua B; B không có session mapping. Trường hợp này không chỉ là **một rule chặn toàn bộ ICMP**, mà là **khả năng dịch/đối chiếu ICMP error với conntrack/session state**.

### 20.2. Chẩn đoán theo điểm đo

- Thu PTB ingress NAT, xác nhận Type/Code, IP đích, quoted tuple đúng flow bị loại.
- Thu NAT session/conntrack entry cùng timestamp, original/translated tuple và zone.
- Xem policy xử lý **related ICMP error**, có bị đánh dấu INVALID không.
- Kiểm NAT egress về client; nếu packet đã tới client nhưng OS bỏ qua, xem quoted packet/source validity và stack logs.
- Khi có HA/asymmetric routing, so node giữ state và node nhận PTB.

**Không khắc phục bằng cách tắt hết kiểm tra ICMP**. Policy nên xử lý PTB hợp lệ, stateful và chống spoof đúng, đồng thời bảo đảm route/session đưa feedback về sender.

## 21. Case study E — Đã có HTTP error, không phải PMTUD

**Bối cảnh giả lập:** client qua VPN phàn nàn “gửi tệp không được”. Kỹ sư nghi PMTU vì file lớn hơn các request khác. Nhưng capture và log cho thấy:

```text
TCP SYN/SYN-ACK/ACK: OK
TLS handshake:    OK, certificate trusted
Client POST:      server/proxy nhận đầy đủ request
HTTP response:    413 Content Too Large từ reverse proxy
Large packet DF discard: không thấy trong cửa sổ đo
```

`HTTP 413` là **phản hồi tầng HTTP có ý nghĩa**, thường cho biết giới hạn kích thước request theo policy/server. Client đã nhận phản hồi; không có bằng chứng về ICMP PTB bị chặn. Điều tra proxy upload limit, app request size, logging và policy, thay vì đổi MTU/ICMP.

Một tình huống tương tự là server trả `403` vì WAF, `503` vì backend, hoặc TLS verify error rõ ràng. Các lỗi này có thể cùng tồn tại với PMTU khác trên một đường, nhưng **không được coi chúng là bằng chứng MTU chỉ vì request chứa nhiều byte**.

## 22. Case study F — MSS clamping làm TCP tốt nhưng QUIC vẫn gặp lỗi

**Bối cảnh giả lập:** mạng VPN có PMTU thấp. Nhóm vận hành đã cấu hình TCP MSS clamp theo thiết kế, HTTP/2 qua TCP/443 hoạt động tốt dù ICMP feedback về một số nguồn chưa phù hợp policy. Trình duyệt thử HTTP/3 qua UDP/443 vẫn timeout.

### 22.1. Ma trận khác giao thức

| Phép thử cùng FQDN/IP khi được hỗ trợ | Kết quả giả lập | Không nên suy |
|---|---|---|
| TCP/443 SYN, MSS được clamp | TCP hoàn tất | Tất cả PMTUD đã phục hồi |
| HTTP/2/TCP, GET response lớn | HTTP 200 | UDP/443 cũng chắc chắn ổn |
| QUIC/HTTP3, UDP/443 Initial | Initial bị drop theo policy/MTU hoặc không có reply | TCP MSS clamp có thể xử lý lỗi QUIC |
| ICMP PTB của flow UDP | Log deny trong một zone | Phải mở mọi ICMP trên mọi interface |

**MSS clamping không áp dụng cho UDP.** QUIC sử dụng logic gói/PMTU riêng; UDP payload size, QUIC Initial, token/Retry, anti-amplification và NAT session có thể tác động. Cần client HTTP3-only thực, capture Initial/response, underlay MTU và ICMP error **đúng flow UDP**.

### 22.2. Kiểm toàn bộ sau thay đổi

Nếu nhóm vận hành thay policy ICMP theo chuẩn và giữ MSS clamp, đo **cả TCP/HTTP2 và UDP/HTTP3** trên mạng liên quan, không chỉ kiểm TCP. Đừng cho rằng QUIC fail luôn do PMTU: endpoint có thể không hỗ trợ HTTP/3, UDP/443 bị cấm có chủ đích, version mismatch hoặc policy anti-DDoS. Phân biệt rõ lỗi vận chuyển và chính sách mong đợi.

## 23. Case study G — Tunnel tạo gói vượt underlay nhưng router không tạo PTB

**Bối cảnh giả lập:** tunnel R1→R2 gói inner IP 1450, thêm encapsulation ~60 byte nên outer packet vượt underlay MTU 1500. Tuyến đang có packet loss lớn nhưng capture bên trong tunnel không nhìn thấy ICMP PTB tới client.

### Bước kiểm có chứng cứ

1. Xác định **inner/outer interface MTU** và overhead đo thực theo mode tunnel.
2. Capture tại R1 trước encapsulation và underlay R1 egress: có tạo outer packet, size on-wire bao nhiêu?
3. Router underlay có nhận outer packet lớn, đặt DF hoặc áp IPv6 rule nào, có phát đúng PTB không?
4. Nếu R1 nhận PTB cho **outer flow**, R1 đã xử lý/giảm outer packet size hoặc thông báo bên gửi **inner flow** thế nào?
5. Nếu không có PTB được tạo, kiểm **tunnel endpoint xử lý PMTUD, cấu hình encapsulation/fragment, offload và counters**, không khẳng định firewall đã chặn một ICMP không tồn tại.

Phương án đúng có thể là cấu hình tunnel MTU/PMTUD/fragmentation hoặc điều chỉnh endpoint theo thiết kế, **không phải** chỉ mở inbound ICMP ở client. Đường IPv6 tối thiểu và khả năng gói QUIC Initial cần được kiểm sau thay đổi.

**Điểm học:** phải biết **packet ở lớp nào vượt MTU** và **ai cần nhận feedback**. Sự vắng ICMP tại client không có nghĩa mọi ICMP bị lọc; đôi khi tunnel gateway mới là nơi feedback được nhận hoặc bị xử lý sai.


## 24. Quy trình chẩn đoán theo bằng chứng: từ timeout đến kết luận

### 24.1. Mười bước thu hẹp nguyên nhân

1. **Xác định triệu chứng:** source/client, FQDN và IP thực, URL, ứng dụng, VPN/IPv4/IPv6, mốc giờ, lỗi ở TCP/TLS/HTTP hay dữ liệu.
2. **Chọn đối chứng:** cùng đích/SNI, cùng thời điểm qua LAN và VPN; cùng app với request nhỏ/lớn; chia upload và download thành hai hướng.
3. **Kiểm đường căn bản:** DNS, địa chỉ A/AAAA, routing, TCP connect và certificate validation; tránh quy MTU cho lỗi DNS/TCP SYN không tới.
4. **Xác định packet gây nghi ngờ:** IPv4 Total Length/DF hay IPv6 packet size, source/dest/port/sequence, hướng đi; không lấy dung lượng file làm kích thước IP.
5. **Tìm bottleneck:** interface/tunnel MTU, underlay overhead, route/VRF/ECMP, điểm packet quá lớn đầu tiên không forward được.
6. **Kiểm ICMP generation:** router có tạo đúng Type/Code/MTU và quote packet gây lỗi không, hay drop khác nguyên nhân?
7. **Theo đường phản hồi:** ICMP PTB đi qua firewall/NAT/tunnel nào, có log drop hay state invalid, đến sender chưa?
8. **Kiểm sender:** có nhận thông báo và cập nhật PMTU/segment size? TCP có retransmit cùng size hay chủ động dò giảm? Capture offload có gây hiểu nhầm?
9. **Đánh giá giải pháp:** sửa policy ICMP error hợp lệ, tunnel MTU, routing/state; MSS clamp/PLPMTUD khi hợp thiết kế; kiểm security và ảnh hưởng app.
10. **Hậu kiểm:** cùng các flow tốt/lỗi, packet size và PTB flow, TCP/TLS/HTTP thật, IPv4/v6, TCP/UDP theo yêu cầu; ghi kết quả trước/sau.

### 24.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["HTTPS/VPN/UDP lỗi hoặc timeout"] --> B["Ghi FQDN/IP thực, nguồn, giao thức, đường và thời điểm"]
    B --> C{"Đã DNS và TCP/QUIC handshake phù hợp?"}
    C -->|"Chưa"| D["Khoanh DNS, route, firewall, listener, TLS/QUIC"]
    C -->|"Rồi"| E["So request nhỏ/lớn và hướng gửi, capture packet size"]
    E --> F{"Có packet vượt link/PMTU trên đường?"}
    F -->|"Chưa chứng minh"| G["Kiểm tunnel/route/ECMP, application logs và capture"]
    F -->|"Có"| H{"Router có phát PTB đúng flow?"}
    H -->|"Không"| I["Kiểm router/tunnel generation, rate-limit hoặc drop khác"]
    H -->|"Có"| J{"PTB có tới sender?"}
    J -->|"Không"| K["So capture/firewall/NAT/related ICMP, return path"]
    J -->|"Có"| L{"Sender giảm packet size và thử lại?"}
    L -->|"Không"| M["Kiểm quoted tuple, PMTU cache, stack, offload"]
    L -->|"Có"| N["Kiểm lại TCP/UDP/TLS/HTTP và bottleneck còn khác"]
    D --> O["Báo cáo giả thuyết/bằng chứng, không sửa mù"]
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
    O --> P["Change có duyệt và chạy lại toàn ma trận đối chứng"]
```

**Không coi sơ đồ là máy tự tìm root cause:** một đường có thể vừa bị mất PTB vừa có TLS cert sai hoặc backend HTTP 503. Khi lỗi đầu tiên được khắc phục, phải chạy lại luồng nghiệp vụ để phát hiện vấn đề tiếp theo.

## 25. Bài tập tự kiểm tra kèm đáp án

**Bài 1.** Một Ethernet interface báo MTU 1500. Có thể kết luận packet IPv4 1500 byte đi hết đường VPN không?

*Đáp án:* Không. MTU của interface không phải PMTU; tunnel/overlay có overhead khiến bottleneck nhỏ hơn. Cần route/encapsulation, packet capture và thông điệp PTB nếu gói vượt giới hạn.

**Bài 2.** Với IPv4 header 20 B, ICMP Echo header 8 B và không có IP options, `ping -s 1472` tạo IP packet xấp xỉ bao nhiêu byte?

*Đáp án:* `1472 + 8 + 20 = 1500` byte. Trên Linux dùng `ping -4 -M do -s 1472` để thử DF IPv4 khi được phép; output cần được phân biệt lỗi local với ICMP router.

**Bài 3.** Nếu PMTU IPv4 thực là 1400, TCP header cơ bản 20 B, IPv4 header 20 B, MSS payload tính toán tối đa là bao nhiêu?

*Đáp án:* `1400 − 20 − 20 = 1360` byte trong mô hình **không options**. TCP/IP options và tunnel xử lý thực tế có thể khiến hiệu dụng khác.

**Bài 4.** Phản hồi ICMP nào báo IPv4 DF packet không thể đi qua next-hop MTU?

*Đáp án:* **ICMPv4 Destination Unreachable Type 3 Code 4** — Fragmentation Needed. Router có thể kèm next-hop MTU.

**Bài 5.** Loại ICMP nào là tín hiệu kích thước cho IPv6 PMTUD?

*Đáp án:* **ICMPv6 Packet Too Big Type 2 Code 0**. Router IPv6 không tự fragment packet trên đường.

**Bài 6.** Ping ICMP Echo 56 B thành công nhưng HTTPS response lớn timeout. Có chứng minh firewall chặn PTB không?

*Đáp án:* Chưa. Ping nhỏ không kiểm feedback PMTUD; cần chứng minh packet lớn DF vượt bottleneck, router phát PTB, PTB mất trên đường về sender và sender không giảm kích thước.

**Bài 7.** Router R1 ghi phát PTB có quoted TCP flow chính xác, firewall F log deny PTB đó, server không thấy PTB và retransmit packet 1500 DF qua link MTU 1400. Mức kết luận nào phù hợp?

*Đáp án:* Có bằng chứng mạnh rằng **F chặn feedback PMTUD cho flow đã đo**, giải thích packet lớn bị retransmit. Xác nhận chính sách mong đợi và hành động có duyệt, không kết luận mọi ICMP trên tất cả mạng đều bị chặn.

**Bài 8.** Server gửi packet lớn tới client, nhưng client→server ping DF 1472 thành công. PMTU black hole ở chiều server→client đã được loại trừ chưa?

*Đáp án:* Chưa. PMTU có thể khác theo chiều và hash path. Cần capture và thử từ **server/bên gửi data**, kiểm ICMP quay về server.

**Bài 9.** Wireshark trên server thấy “TCP segment 64 KB” trong khi NIC MTU 1500. Có đủ chứng minh router làm rơi IP packet 64 KB không?

*Đáp án:* Không. Có thể do **TSO/GSO/GRO/LRO** làm capture ở host thấy buffer lớn trước/sau offload. Kiểm on-wire packet size ở điểm phù hợp.

**Bài 10.** HTTP/2 qua TCP hoạt động sau MSS clamping, nhưng QUIC/HTTP3 qua UDP/443 vẫn timeout. Có nghĩa MSS clamp thất bại?

*Đáp án:* Không. MSS clamp chỉ áp TCP SYN/SYN-ACK, không tác động QUIC/UDP. Kiểm QUIC client/endpoint thật, UDP path, ICMP PTB, MTU và policy độc lập.

**Bài 11.** Client gửi 1500-byte DF packet, sender nhận ICMP Type3/Code4 nhưng vẫn giữ kích thước. Có thể gọi lỗi là “ICMP bị chặn” không?

*Đáp án:* Không đơn thuần. Cần kiểm PTB có **quoted packet khớp** với flow, nguồn có tin cậy, cách NAT chuyển thông báo, cache/OS và stack đã xử lý hay chưa.

**Bài 12.** Gói UDP DNS lớn bị mất nhưng DNS response nhỏ bình thường. Vì sao chưa thể khẳng định PMTU black hole?

*Đáp án:* Có thể do fragmentation/reassembly loss, EDNS buffer, DNS TCP fallback, policy theo payload/size hoặc congestion. Thu packet fragments, ICMP, DNS flags và log resolver trước khi kết luận.

**Bài 13.** Trong IPv6, một router gửi Packet Too Big nêu MTU 1280 nhưng firewall chỉ allow Echo. Phép sửa nào theo nguyên tắc?

*Đáp án:* Xem và cho phép **ICMPv6 Type 2 PTB hợp lệ** qua đúng hướng/zone theo policy, có state/quoted-flow validation và rate limit; không “mở mọi ICMPv6 cho mọi nguồn”.

**Bài 14.** Traceroute UDP báo `pmtu 1400` nhưng TCP/443 từ cùng client đi qua ECMP hash khác. Có thể dùng ngay giá trị 1400 cho mọi TCP flow không?

*Đáp án:* Không. UDP probe có thể dùng 5-tuple khác, chọn next-hop khác. Cần xác nhận actual TCP flow path, packet sizes và PMTU trên đường đó.

**Bài 15.** Khi tunnel gateway nhận PTB của **outer packet** nhưng client phía trong không nhận gì, cần điều tra ở đâu?

*Đáp án:* Ở tunnel gateway và cơ chế xử lý/relay PMTU feedback về **inner sender**, cùng encapsulation overhead, capture inner/outer và chính sách ICMP. Không tự kết luận firewall sát client chặn một PTB vốn chỉ đến tunnel endpoint.


## 26. Mẫu biên bản sự cố PMTUD bị mất ICMP

Dưới đây là **biên bản giả lập**, minh họa cách viết kết luận từ nhiều nguồn bằng chứng thay vì ghi ngay “MTU lỗi” khi ứng dụng timeout.

| Trường | Ví dụ điền |
|---|---|
| Incident, thời điểm/múi giờ | INC-PMTUD-005, 2026-12-08T10:10:00+07:00 |
| Triệu chứng | Qua VPN TCP/443 thành công; POST dữ liệu lớn timeout |
| Phạm vi | Một nhóm client VPN, đối chứng LAN trực tiếp hoạt động |
| Nguồn đã kiểm | Client `203.0.113.25:53124`, VPN profile Corp |
| Đích | `app.lab.test → 198.51.100.20:443/TCP`, SNI khớp |
| Chặng gây giới hạn | Router R1 sau encapsulation, effective PMTU 1400 |
| Local interface MTU | 1500, **không phải** PMTU của tunnel |
| Gói bị loại | IPv4 Total Length 1500, DF=1, TCP đúng flow |
| Router log/capture | R1 ingress thấy packet, không forward, phát ICMPv4 T3/C4 ghi MTU 1400 |
| Quoted header trong ICMP | Khớp IP/protocol/port/flow TCP đã đo |
| Firewall log | F ingress nhận PTB, action=deny, rule cụ thể |
| Client capture | Không có PTB trong thời gian đo |
| Hành vi sender | Retransmit packet lớn; không thấy giảm size trước timeout |
| Đối chứng | Cùng app qua LAN OK; request nhỏ qua VPN OK |
| Kết luận đã chứng minh | PTB từ R1 bị F chặn trên đường trở về sender đối với flow này |
| Điều chưa biết | IPv6, QUIC/UDP và các VPN profile khác chưa đo |
| Hành động được đề xuất | Owner xem policy cho related ICMP error có xác thực flow; change ID/rollback |
| Xác minh sau sửa | Sender nhận PTB, packet size phù hợp, POST thành công, đường đối chứng OK |
| Rủi ro cần theo dõi | ICMP spoof/rate limit, ảnh hưởng NAT state, tunnel MTU, app latency |

### 26.1. Một kết luận ngắn có thể kiểm chứng

> Trong cửa sổ đo, phía client VPN phát TCP packet IPv4 1500 byte có DF=1 qua link mà R1 xác nhận next-hop MTU 1400. R1 phát ICMP Type 3 Code 4 chứa quoted header khớp flow; firewall F ghi drop đúng thông điệp này, còn bên gửi không nhận feedback và tiếp tục retransmit packet lớn. Đối chứng LAN và request nhỏ không có lỗi. Với các bằng chứng đa điểm, **feedback PMTUD bị chặn tại F** giải thích timeout của flow đã thử. Cần sửa policy đúng chiều với kiểm tra hợp lệ và thử lại cả đường dữ liệu lẫn ICMP.

Nếu **chưa có log F hoặc capture PTB**, nên viết: “Nghi PMTU black hole; chưa xác định ICMP không được tạo, bị chặn hay không được sender xử lý.” Đây không phải báo cáo kém chất lượng; nó ghi **mức chắc chắn trung thực** và phép đo còn thiếu.

### 26.2. Tiêu chí xác minh phục hồi

Khi thay đổi được phê duyệt, kiểm ít nhất:

- Luồng **trước đây lỗi** có cùng nguồn/đích/FQDN/SNI, giờ gần nhau, payload tương đương và packet size được ghi.
- Gói quá PMTU được xử lý phù hợp: sender nhận PTB hợp lệ và hạ kích thước, **hoặc** path đã được thiết kế lại để packet không vượt giới hạn.
- TCP bắt tay, TLS xác thực, HTTP response và nghiệp vụ thực sự thành công, **không dùng `curl -k`**.
- Đường tốt trước thay đổi vẫn tốt: LAN/direct, VPN khác, IPv4/IPv6 và UDP/QUIC nếu được hỗ trợ.
- Firewall tiếp tục ngăn ICMP giả mạo/không liên quan, không mở rộng quyền quá mức.
- Nếu điều chỉnh MSS/MTU, đo ảnh hưởng throughput, segment count, CPU/tunnel overhead và ứng dụng không dùng TCP.
- Theo dõi sau idle, VPN reconnect, tunnel failover và các khung giờ tải cao nếu lỗi xuất hiện theo thời gian.

Không đóng incident chỉ với một lần `ping -M do` thành công sau sửa: ICMP Echo có thể chọn đường khác, không đảm bảo flow TCP/TLS/HTTP thực cũng đã hồi phục.

## 27. Checklist kết thúc bài

- [ ] Đã tách **interface MTU**, **PMTU theo hướng**, **TCP MSS** và application payload size.
- [ ] Đã xác định IP nguồn/đích, FQDN, route/VRF/VPN, protocol, 5-tuple, thời gian và proxy.
- [ ] Đã phân biệt DNS, TCP handshake, TLS verify, HTTP/application error với packet-size loss.
- [ ] Biết IPv4 **DF=1** dẫn tới ICMPv4 **Type 3 Code 4** khi router không forward được packet quá MTU.
- [ ] Biết IPv6 router **không fragment**, thông báo cần là **ICMPv6 Type 2 Packet Too Big**.
- [ ] Không nhầm ICMP Echo Reply thành ICMP feedback PMTUD; ping nhỏ thành công **không đủ**.
- [ ] Có đối chứng **request nhỏ/lớn**, VPN/direct, upload/download và IPv4/IPv6 khi liên quan.
- [ ] Đã tính kích thước ping theo IP header + ICMP header, không nhầm `-s`/`-l` với MTU.
- [ ] Đã ghi on-wire IP packet size, DF/IPv6 và vị trí capture, xét tác động TSO/GSO/GRO/LRO.
- [ ] Đã xác định bottleneck MTU/tunnel overhead hoặc lý do packet size không forward được.
- [ ] Nếu nghi ICMP bị chặn, đã tìm **ICMP có được tạo**, Type/Code/MTU, quoted packet và nguồn phát.
- [ ] Đã so ICMP egress của router với firewall ingress/egress và ICMP ingress của **bên gửi data**.
- [ ] Đã kiểm return path, NAT/conntrack state, firewall related errors, ECMP/HA và chính sách chống spoof.
- [ ] Đã xác định sender có cập nhật PMTU/retransmission/PLPMTUD không; tránh suy từ một counter.
- [ ] Biết **MSS clamping chủ yếu giúp TCP**, không phải giải pháp cho UDP/QUIC hay mọi ICMP.
- [ ] Không đổi MTU, MSS, firewall, sysctl hoặc xóa PMTU/conntrack state sản xuất theo phỏng đoán.
- [ ] Có bản ghi sự cố phân biệt quan sát, giả thuyết, kết luận được chứng minh và phần chưa rõ.
- [ ] Sau change có duyệt, đã kiểm **cả hai chiều** và **tầng ứng dụng thật**, cùng đối chứng vốn tốt.

### Ghi nhớ

**PMTUD hoạt động khi bên gửi biết kích thước packet nào có thể qua đường thực**, dựa trên thông điệp lỗi ICMP phù hợp hoặc cơ chế dò kích thước ở tầng vận chuyển. Một đường có thể “mở TCP/443”, ping tốt và vẫn không chuyển được packet lớn. Nếu router loại packet DF/IPv6 quá MTU nhưng thông điệp **Fragmentation Needed / Packet Too Big** không đến đúng bên gửi, ứng dụng có thể rơi vào tình trạng **PMTU black hole**.

Cách chẩn đoán đáng tin cậy là theo dõi **gói quá lớn → router bottleneck → ICMP được tạo → firewall/NAT/đường về → sender nhận và điều chỉnh packet size**, rồi kiểm nghiệm lại TLS/HTTP hoặc QUIC ở luồng thực. Một timeout không tự chứng minh firewall chặn ICMP; cần so packet capture/log của nhiều chặng, đưa ra kết luận đúng mức độ chắc chắn và chỉ can thiệp theo chính sách đã phê duyệt.







