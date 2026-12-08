# Mô hình OSI và TCP/IP như bản đồ khoanh vùng sự cố

Khi một người dùng báo “không vào được ứng dụng”, câu đó mới mô tả **triệu chứng**, chưa xác định được lớp nào đang gặp lỗi. Kết nối Wi-Fi có thể bình thường nhưng máy không phân giải được tên miền; DNS có thể trả lời đúng nhưng TCP bị chặn; TCP kết nối được nhưng TLS bị từ chối; hoặc HTTP đã tới máy chủ nhưng ứng dụng trả lỗi `503`. Tư duy chẩn đoán là tách từng giả thuyết bằng **bằng chứng quan sát được**, thay vì đổi DNS, tắt tường lửa hay khởi động lại thiết bị theo phỏng đoán.

Bài học thuộc chương **Tư duy chẩn đoán** của module **NETWORK_TROUBLESHOOTING**: rèn quy trình xác định triệu chứng và phạm vi ảnh hưởng, kiểm tra DNS, IP, định tuyến, TCP, TLS, HTTP, rồi dùng công cụ đo đạc, phân tích gói tin và log để khoanh vùng nguyên nhân.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của mô hình **OSI 7 lớp** và **TCP/IP 4 lớp** như hai cách nhìn về cùng một luồng truyền thông.
2. Ánh xạ một triệu chứng sang một hoặc vài lớp đáng kiểm tra, nhưng không nhầm **nơi nhìn thấy lỗi** với **nguyên nhân gốc**.
3. Chọn phép thử ít xâm lấn, đọc đúng kết quả của `ping`, `traceroute`/`tracert`, `dig`, `Test-NetConnection`, `curl` và công cụ bắt gói tin.
4. Lập chuỗi bằng chứng từ máy khách đến dịch vụ, ghi lại kết luận, độ chắc chắn và bước kiểm chứng tiếp theo.

## 2. Hai mô hình dùng để làm gì?

### 2.1. OSI: chia vấn đề thành bảy góc quan sát

OSI là **mô hình tham chiếu** giúp đặt câu hỏi “kết nối đang hỏng ở chức năng nào?”. Không phải mọi giao thức hiện đại đều khớp cứng với một lớp; việc ánh xạ là công cụ tư duy, không phải một quy tắc triển khai bắt buộc.

| Lớp OSI | Chức năng chính | Ví dụ thường gặp | Dấu hiệu/phép kiểm tra gợi ý |
|---|---|---|---|
| **7 — Application (Ứng dụng)** | Giao thức và chức năng mà ứng dụng sử dụng | HTTP, DNS, SMTP, SSH | Mã HTTP, truy vấn DNS, log ứng dụng, log reverse proxy |
| **6 — Presentation (Trình diễn)** | Biểu diễn dữ liệu, mã hóa, giải mã | TLS thường được giảng ở lớp này để dễ hình dung | Lỗi chứng chỉ, xác thực tên máy chủ, lỗi bắt tay TLS |
| **5 — Session (Phiên)** | Duy trì/ngắt các phiên logic | Khái niệm phiên ứng dụng, phiên đăng nhập, tái sử dụng kết nối | Phiên hết hạn, đăng nhập lại, log quản lý phiên |
| **4 — Transport (Giao vận)** | Truyền giữa các tiến trình qua cổng; TCP đảm bảo thứ tự/tin cậy, UDP truyền datagram | TCP, UDP; QUIC chạy trên UDP | TCP SYN/SYN-ACK/RST, kết nối cổng, retransmission |
| **3 — Network (Mạng)** | Địa chỉ IP và chuyển tiếp giữa các mạng | IPv4, IPv6, ICMP, routing | IP nguồn/đích, default route, traceroute, bảng định tuyến |
| **2 — Data Link (Liên kết dữ liệu)** | Truyền frame trên liên kết cục bộ | Ethernet, Wi-Fi, VLAN, ARP cho IPv4 | Trạng thái link, MAC, VLAN, bảng neighbor/ARP, lỗi frame |
| **1 — Physical (Vật lý)** | Truyền tín hiệu trên môi trường vật lý | Cáp, sợi quang, sóng vô tuyến, cổng mạng | Mất carrier, cáp lỗi, tín hiệu Wi-Fi kém, bộ đếm lỗi vật lý |

**Lưu ý về lớp 5–7:** Trên Internet, ứng dụng thường tự xử lý nhiều chức năng phiên và biểu diễn dữ liệu. TLS phổ biến trong HTTPS không có nghĩa mọi hệ thống thực sự có một “thiết bị OSI lớp 6”. HTTP cookie là tính năng ứng dụng dù thể hiện khái niệm phiên. QUIC tích hợp các chức năng giao vận và mật mã trên UDP, nên việc ép nó vào duy nhất một ô OSI sẽ gây hiểu nhầm.

### 2.2. TCP/IP: cách nhóm phù hợp với mạng Internet thực tế

| Mô hình TCP/IP (4 lớp) | Các lớp OSI tương ứng theo cách dạy phổ biến | Câu hỏi khoanh vùng |
|---|---|---|
| **Application** | OSI 5–7 | Tên miền, TLS, HTTP, xác thực và logic dịch vụ có hoạt động không? |
| **Transport** | OSI 4 | Đúng giao thức TCP/UDP, đúng cổng, đúng trạng thái kết nối chưa? |
| **Internet** | OSI 3 | Gói IP có địa chỉ nguồn/đích hợp lý và đường đi tới đích không? |
| **Link / Network Access** | OSI 1–2 | Thiết bị có kết nối với mạng cục bộ và chuyển frame tới hop kế tiếp không? |

OSI dễ dùng để **đặt tên nhóm sự cố**; TCP/IP gần với **giao thức và thiết bị đang vận hành**. Hai mô hình bổ trợ nhau. Chẳng hạn, “lỗi HTTPS” có thể thuộc DNS, đường đi IP, TCP, TLS hoặc xử lý HTTP, chứ không thể mặc định là lỗi ở “lớp 7”.

### 2.3. Một yêu cầu HTTPS đi qua các bước nào?

Giả sử trình duyệt cần mở `https://app.example.test/health` (tên miền `.test` trong bài chỉ dùng cho ví dụ):

```text
Người dùng nhập URL
       |
       v
Xác định proxy/VPN và phân giải tên (DNS, cache hoặc hosts)
       |
       v
Chọn IP đích, IP nguồn, giao diện mạng và route
       |
       v
Truyền qua liên kết cục bộ, gateway, router, firewall, NAT...
       |
       v
Thiết lập transport (thường TCP:443; HTTP/3 dùng QUIC/UDP)
       |
       v
Xác thực và thiết lập kết nối bảo mật (TLS, nếu dùng HTTPS)
       |
       v
Gửi HTTP request -> proxy/load balancer -> ứng dụng
       |
       v
Nhận HTTP response hoặc lỗi tại một chặng
```

Với **HTTPS trên TCP**, thông điệp HTTP được bảo vệ trong TLS, truyền qua TCP segment, IP packet rồi frame của liên kết. Với **HTTP/3**, HTTP chạy trên QUIC/UDP và không có bắt tay TCP. DNS có thể được lấy từ bộ nhớ đệm, file hosts hoặc DNS-over-HTTPS, nên không phải mỗi lần tải trang đều có một truy vấn UDP/53 mới.

Một số lớp bị trung gian “kết thúc” rồi mở kết nối khác: trình duyệt nói chuyện với proxy; load balancer mở TCP/TLS mới tới backend. Vì vậy **thành công ở chặng client → proxy không chứng minh chặng proxy → ứng dụng cũng thành công**.

## 3. Định vị vấn đề trước khi thử công cụ

Ghi lại **năm thông tin** trước khi chạy lệnh:

- **Triệu chứng có thể đo:** thông báo chính xác, mã lỗi, khoảng thời gian, thời điểm bắt đầu, lỗi luôn xảy ra hay gián đoạn. “Không vào được” cần cụ thể hóa thành `DNS_PROBE_FINISHED_NXDOMAIN`, `Connection timed out`, lỗi chứng chỉ, `HTTP 502`...
- **Phạm vi ảnh hưởng:** một người hay cả phòng, một máy hay nhiều máy, một tên miền hay mọi dịch vụ, cùng VLAN/VPN/ISP hay không.
- **Đường truy cập:** IP nguồn, IPv4/IPv6, Wi-Fi/cáp, VPN, proxy, CDN, DNS resolver, cổng, giao thức và URL/path.
- **Mốc so sánh:** cùng dịch vụ từ mạng khác, cùng máy với dịch vụ khác, cùng VLAN với máy khác, bản ghi DNS trước/sau thời điểm lỗi.
- **Thay đổi gần đây:** release ứng dụng, thay chứng chỉ, thay DNS record, ACL/firewall, route, VPN, cấu hình proxy. Đây là manh mối, **chưa phải bằng chứng nguyên nhân**.

Một biểu mẫu ngắn dễ dùng khi xử lý sự cố:

| Mục | Ví dụ ghi nhận |
|---|---|
| Ai/ở đâu/khi nào | Nhân viên VLAN 20 tại văn phòng A; 09:10–09:30 |
| Đích cụ thể | `app.example.test:443`, đường dẫn `/health` |
| Hiện tượng | `curl` báo TCP timeout sau 5 giây |
| So sánh đối chứng | Cùng URL trên VPN khác kết nối được |
| Bằng chứng đã có | DNS trả `10.20.8.15`; route đi qua `10.10.0.1` |
| Chưa biết | Gói SYN bị chặn chiều đi hay SYN-ACK bị mất chiều về |
| Bước thử tiếp | Đối chiếu firewall log và capture hai đầu, cùng thời điểm |

**Nguyên tắc:** Mỗi phép thử nên phân biệt được ít nhất hai giả thuyết. Nếu kết quả không giúp thu hẹp câu hỏi, hãy chọn một phép thử khác.

## 4. Đi từ lớp thấp lên lớp cao, nhưng linh hoạt theo triệu chứng

Không cần kiểm tra tuần tự bảy lớp trong mọi sự cố. Khi đã nhận được `HTTP 503`, ta biết đã đi tới một thành phần HTTP; ưu tiên log ứng dụng và upstream hơn kiểm tra dây cáp của máy khách. Khi máy không nhận địa chỉ IP, hãy bắt đầu ở link, DHCP và mạng cục bộ.

### 4.1. Lớp 1–2: có liên kết và đi được tới hop cục bộ không?

**Linux:**

```bash
ip -br link                  # interface UP/DOWN, trạng thái link
ip -br addr                  # địa chỉ được gán trên interface
ip neigh show                # neighbor ARP/NDP đang biết
```

**Windows PowerShell:**

```powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-NetNeighbor
```

Kiểm tra adapter có link, đúng VLAN/SSID, IP/netmask và gateway mong đợi không. Với Wi-Fi, quan sát roaming, RSSI, nhiễu và số lần mất kết nối; với Ethernet, kiểm tra cổng/switch và bộ đếm lỗi khi có quyền truy cập. Bảng neighbor ở trạng thái `INCOMPLETE` hoặc `FAILED` có thể gợi ý lỗi đạt tới địa chỉ next-hop, nhưng còn tùy thời điểm và lưu lượng.

**Diễn giải thận trọng:** máy có link và có địa chỉ IP **không có nghĩa** có Internet; ping gateway thất bại cũng **không tự chứng minh** lớp 2 hỏng, vì gateway có thể chặn hoặc giới hạn ICMP.

### 4.2. Lớp 3: nguồn, đích và đường đi IP

**Linux:**

```bash
ip addr
ip route
ip route get 10.20.8.15
ping -c 4 10.20.8.15
traceroute 10.20.8.15       # nếu công cụ có sẵn
```

**Windows PowerShell/CMD:**

```powershell
ipconfig /all
route print
ping 10.20.8.15
tracert 10.20.8.15
```

`ip route get` đặc biệt hữu ích vì cho biết **interface, IP nguồn và next-hop** mà máy dự định dùng. Kiểm tra VPN/split tunnel, mạng nguồn hợp lệ, route cụ thể hơn default route và sự khác biệt IPv4/IPv6. Đường đi còn có thể bị NAT, policy routing hoặc firewall thay đổi.

`ping` kiểm tra khả năng nhận phản hồi **ICMP**, không kiểm tra TCP/443. `traceroute`/`tracert` cho biết một số router có phản hồi thông điệp TTL/hop-limit; dấu `*` có thể do thiết bị không phản hồi, lọc ICMP hoặc rate limit. Việc traceroute dừng tại một hop **không đủ** để khẳng định hop đó gây lỗi; phải so sánh thử kết nối thật và thông tin từ cả hai phía.

### 4.3. DNS: tên đích có được giải thành địa chỉ mong đợi không?

DNS thường được xếp vào **lớp ứng dụng**, dù hậu quả “không tìm được máy chủ” trông giống lỗi kết nối mạng.

**Linux/macOS (nếu đã cài công cụ):**

```bash
dig app.example.test A
dig app.example.test AAAA
nslookup app.example.test
getent ahosts app.example.test   # phổ biến trên Linux có glibc
```

**Windows PowerShell:**

```powershell
Resolve-DnsName -Name app.example.test -Type A
Resolve-DnsName -Name app.example.test -Type AAAA
ipconfig /all
```

Cần trả lời: truy vấn được gửi tới **resolver nào**; kết quả `A`/`AAAA` có đúng mạng và thời điểm không; bản ghi còn TTL bao nhiêu; DNS nội bộ qua VPN có khác DNS công cộng không; có trường hợp `NXDOMAIN` (không tồn tại tên), `SERVFAIL` (truy vấn không được xử lý thành công), hay timeout (không nhận câu trả lời) không.

**Phân biệt:** `dig` hỏi DNS theo cách của công cụ; ứng dụng có thể dùng cache, file hosts, DNS-over-HTTPS hoặc cơ chế phân giải khác. Vì vậy `dig` trả đúng **chưa chắc** trình duyệt dùng đúng IP. Ngược lại, thử `https://địa-chỉ-IP/` có thể thất bại dù kết nối tốt vì HTTPS cần **tên host cho SNI và xác thực chứng chỉ**. Với `curl`, tùy chọn `--resolve` giúp kiểm thử một IP cụ thể mà vẫn giữ hostname:

```bash
curl -v --connect-timeout 5 \
  --resolve app.example.test:443:10.20.8.15 \
  https://app.example.test/health
```

Thử nghiệm này chỉ phù hợp khi bạn được phép kết nối trực tiếp tới IP đó; proxy đang được cấu hình có thể làm thay đổi đường đi. Nó **không sửa DNS** và cũng không tự chứng minh mọi người dùng sẽ đi theo cùng route.

### 4.4. Lớp 4: kiểm tra đúng giao thức và cổng

Với dịch vụ chạy **HTTPS qua TCP/443**, phép thử có giá trị hơn ping là bắt tay TCP tới đúng IP/cổng.

**Linux:**

```bash
nc -vz -w 5 10.20.8.15 443
curl -v --connect-timeout 5 --max-time 15 \
  https://app.example.test/health
```

**Windows PowerShell:**

```powershell
Test-NetConnection -ComputerName app.example.test -Port 443 -InformationLevel Detailed
curl.exe -v --connect-timeout 5 --max-time 15 https://app.example.test/health
```

Trên Windows PowerShell cũ, `curl` có thể là bí danh của `Invoke-WebRequest`; dùng `curl.exe` để chạy đúng chương trình curl. `nc`/`dig`/`traceroute` không có sẵn trên mọi bản phân phối Linux; dùng công cụ tương đương đã được cấp phép nếu thiếu.

Một số kết quả quan trọng:

| Dấu hiệu | Diễn giải hợp lý | Chưa thể kết luận |
|---|---|---|
| TCP **SYN → SYN-ACK → ACK** | Bắt tay TCP tới điểm kết thúc kết nối đã thành công | TLS, HTTP hoặc backend có hoạt động không |
| TCP **SYN lặp lại**, không thấy SYN-ACK ở phía máy khách | Chưa nhận phản hồi bắt tay; nghi vấn đường đi, ACL/firewall, host không trả lời hoặc mất chiều về | Chính xác thiết bị nào chặn |
| Nhận TCP **RST** / “Connection refused” | Có thiết bị/điểm cuối chủ động từ chối hoặc reset kết nối | RST do máy đích hay thiết bị trung gian tạo ra |
| TCP kết nối được nhưng đọc dữ liệu timeout | Transport ban đầu hoạt động; có thể kẹt TLS, proxy, upstream hoặc ứng dụng | HTTP đã xử lý thành công |
| UDP không có phản hồi | Không nhận được câu trả lời với phép thử đang dùng | “UDP port đóng” nếu giao thức không có phản hồi bắt buộc |

Đối với HTTP/3, QUIC dùng **UDP/443**; phép thử TCP/443 không đại diện cho toàn bộ đường HTTP/3. Tương tự, kết nối được tới cổng không chứng minh giao thức ứng dụng phía sau cổng là đúng.

### 4.5. TLS và HTTP: kết nối được nhưng yêu cầu vẫn lỗi

**TLS** kiểm tra tính hợp lệ của chuỗi chứng chỉ, CA tin cậy, tên miền/SAN, thời hạn và thời gian hệ thống, SNI, phiên bản/cipher được hỗ trợ. Thử:

```bash
curl -vI https://app.example.test/
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -verify_return_error
```

`openssl s_client` kiểm thử TLS tới endpoint và báo chi tiết chuỗi chứng chỉ; kết quả phụ thuộc trust store và cấu hình OpenSSL trên máy thử. Nếu chứng chỉ hợp lệ nhưng ứng dụng vẫn lỗi, hãy xem HTTP và log phía sau. Đôi khi proxy TLS nội bộ thay chứng chỉ theo chính sách tổ chức; đối chiếu với đường đi thực tế.

Có thể dùng `curl -k` **chỉ để chẩn đoán có kiểm soát** nhằm so sánh hành vi khi bỏ qua xác thực chứng chỉ, nhưng phải ghi rõ kết quả đó **không chứng minh kết nối an toàn** và không nên biến `-k` thành cách khắc phục lâu dài.

**HTTP** xác nhận một máy chủ/proxy đã hiểu và phản hồi yêu cầu. Một số chỉ dấu:

| Kết quả | Bước chẩn đoán tiếp theo |
|---|---|
| `200` nhưng người dùng vẫn thấy sai | Kiểm tra **nội dung** trả về, phiên người dùng, URL, cache, JavaScript/API phụ thuộc; `200` chưa bảo đảm nghiệp vụ đúng |
| `301/302` lặp hoặc về sai host | Kiểm tra chuỗi redirect, hostname, proxy headers và cấu hình HTTPS |
| `401/403` | Kiểm tra auth, quyền, token, WAF/policy; không vội kết luận lỗi đường truyền |
| `404` | Xác minh path, route của ứng dụng, virtual host và version triển khai |
| `429` | Kiểm tra quota/rate limiting |
| `500` | Kiểm tra log/trace của ứng dụng xử lý yêu cầu |
| `502` | Kiểm tra gateway/reverse proxy và kết nối, giao thức, phản hồi từ upstream |
| `503` | Kiểm tra tình trạng dịch vụ, bảo trì, health-check, tài nguyên |
| `504` | Kiểm tra timeout giữa gateway và upstream, tải và độ trễ phía backend |

**Không suy luận quá mức từ mã HTTP:** chẳng hạn `502` có thể do upstream đóng kết nối, lỗi TLS giữa proxy và backend hoặc cấu hình sai. Mã lỗi cho biết **thành phần nào trả phản hồi**, sau đó cần log có timestamp và request/correlation ID để xác định chặng lỗi.

### 4.6. Nhìn cả độ trễ, không chỉ thành công/thất bại

Với yêu cầu HTTPS dùng curl:

```bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://app.example.test/health
```

Các mốc trên là **thời gian tích lũy từ đầu phép đo** tính bằng giây, không phải năm khoảng thời gian độc lập. Chẳng hạn `time_appconnect - time_connect` có thể gần với thời gian bắt tay TLS trong một kết nối mới. Proxy, cache, tái sử dụng kết nối và giao thức thực tế có thể khiến số đo khác dự kiến. Thực hiện nhiều lần, ghi thời điểm và so sánh cùng một điều kiện; phép đo từ một máy duy nhất không đại diện cho mọi nhóm người dùng.

## 5. Bảng chẩn đoán nhanh từ triệu chứng đến giả thuyết

| Quan sát đã xác nhận | Ưu tiên xem | Bằng chứng tiếp theo cần tìm |
|---|---|---|
| Adapter báo `Disconnected`, không có link | OSI 1–2 | Cáp, cổng switch, trạng thái Wi-Fi, lỗi vật lý |
| Có link nhưng IP/gateway bất thường | OSI 2–3 và DHCP (giao thức ứng dụng phục vụ cấp IP) | VLAN, DHCP lease, subnet mask, gateway, ARP/NDP |
| Tên miền không phân giải; IP trực tiếp hoạt động với giao thức phù hợp | DNS/application | Resolver, A/AAAA/CNAME, cache, split DNS, hosts |
| DNS đúng; TCP SYN liên tục không được đáp | IP/transport, chính sách mạng | Route hai chiều, ACL/firewall, packet capture phía nguồn/đích |
| TCP nhận RST ngay | Transport/điểm kết thúc | Listener cổng, firewall mode, load balancer |
| TCP thành công; TLS báo hostname mismatch/unknown CA | TLS | SNI, SAN, chain chứng chỉ, trust store, đồng hồ |
| TLS thành công; HTTP trả `401` | Application | Credentials, session, chính sách xác thực |
| HTTP trả `504` | Application/proxy và đường tới upstream | Proxy log, backend latency, timeout và TCP giữa hai thành phần |
| Chỉ một VLAN/VPN bị lỗi | Lớp 2–4 hoặc DNS/policy phụ thuộc mạng | So sánh IP nguồn, DNS, route, ACL, NAT, proxy với nhóm hoạt động |
| Chỉ IPv6 lỗi, IPv4 tốt | IP/đường IPv6 hoặc dịch vụ IPv6 | AAAA, route IPv6, firewall IPv6, khả năng nghe IPv6 của server |

Bảng này đề xuất **điểm khởi đầu**; không phải công thức “mỗi lỗi = một lớp”.

## 6. Thực hành có hướng dẫn: một nhóm truy cập ứng dụng nội bộ bị timeout

**Tình huống giả lập:** `app.internal.test` là ứng dụng HTTPS nội bộ. Nhóm VLAN 20 ở văn phòng A không mở được trang, nhưng nhóm ở mạng quản trị vẫn truy cập bình thường. Máy khách Linux trong VLAN 20 có IP `10.10.0.25`, gateway `10.10.0.1`; IP dịch vụ dự kiến là `10.20.8.15`. Các giá trị, log và kết quả dưới đây **được dựng để học tập**, không phải kết quả đo thật.

**Bước 1 — Xác nhận phạm vi và phân giải tên:**

```text
$ dig +short app.internal.test A
10.20.8.15

$ ip route get 10.20.8.15
10.20.8.15 via 10.10.0.1 dev eth0 src 10.10.0.25
```

**Kết luận có điều kiện:** máy có IP nguồn và route dự kiến, DNS trả đúng IP đã được hệ thống công bố. Ta chưa biết gói tới đích được hay không; chưa thể loại trừ route chiều về hoặc ACL.

**Bước 2 — Kiểm tra transport đúng cổng:**

```text
$ nc -vz -w 5 10.20.8.15 443
nc: connect to 10.20.8.15 port 443 (tcp) timed out
```

TCP/443 không hoàn thành bắt tay từ máy thử. Chưa nên thay chứng chỉ hoặc sửa HTTP vì TLS/HTTP chưa được kiểm tra thực chất qua kết nối này.

**Bước 3 — Bắt gói phía máy khách trong thời gian thực hiện lại phép thử:**

```bash
sudo tcpdump -ni eth0 'host 10.20.8.15 and tcp port 443'
```

```text
09:15:01  10.10.0.25.54120 > 10.20.8.15.443: Flags [S]
09:15:02  10.10.0.25.54120 > 10.20.8.15.443: Flags [S]
09:15:04  10.10.0.25.54120 > 10.20.8.15.443: Flags [S]
```

Máy khách đã **phát SYN** nhưng không thấy SYN-ACK tại điểm bắt gói này. Chẩn đoán tạm thời: sự cố ở đường đi/kiểm soát luồng TCP hoặc phía đích trước khi bắt tay hoàn tất. Để khoanh vùng chỗ rơi gói, yêu cầu quản trị viên so khớp:

- Capture tại interface máy chủ đích hoặc load balancer: SYN có tới không? Nếu tới, có SYN-ACK trả lại không?
- Firewall log/counter đúng IP nguồn, IP đích, protocol TCP, port 443, thời điểm và zone; có policy deny hay không?
- Routing chiều về tới `10.10.0.25`, ACL giữa VLAN, NAT và trạng thái listener của máy chủ.
- Phép thử cùng IP/port từ mạng quản trị đang hoạt động để xác định sự khác biệt **theo nguồn**.

**Bước 4 — Giả sử có thêm bằng chứng:** firewall log báo chính sách từ VLAN 20 tới `10.20.8.15:443` bị deny; đồng thời capture phía đích không thấy SYN từ VLAN 20. Khi đó mới đủ cơ sở đề xuất người quản trị kiểm tra và sửa **đúng rule được phê duyệt**, rồi xác nhận lại bằng TCP handshake, TLS và HTTP. Nếu firewall cho phép gói thì cần tiếp tục xem route chiều về và chính sách ở hop khác; không được mặc định firewall là thủ phạm từ ba dòng SYN.

**Bước 5 — Kiểm chứng sau thay đổi:** chạy lại cùng câu lệnh, ghi nhận thời gian bắt tay và mã HTTP, thử thêm từ nhóm đối chứng và kiểm tra log. Chỉ đóng sự cố khi **yêu cầu nghiệp vụ thực sự hoạt động**, không chỉ khi `ping` thành công.

### Tình huống đối lập: DNS và TLS

Giả sử hai máy ở cùng mạng có thể kết nối tới `10.20.8.15:443`, nhưng tên `app.internal.test` chỉ lỗi trên một máy. Kiểm tra file hosts/cache, resolver và `A`/`AAAA` của hai máy; dùng `curl --resolve` để xác định việc gắn đúng hostname với IP có làm HTTPS thành công hay không. Nếu transport qua hostname thành công nhưng `curl` báo `certificate verify failed`, tập trung vào chain/CA, SAN, SNI và đồng hồ của máy khách. **Không đổi route hay tắt firewall chỉ vì thông báo chung chung “không truy cập được”.**

## 7. Đọc packet capture và log đúng cách

Khi phép thử đầu cuối chưa đủ để xác định **gói mất ở đâu**, hãy bắt gói ở vị trí có ý nghĩa và so sánh các mốc thời gian. Chỉ capture hệ thống và luồng lưu lượng bạn được phép kiểm tra; tránh thu thập hoặc chia sẻ cookie, token, payload chứa thông tin nhạy cảm.

**tcpdump ví dụ:**

```bash
# Quan sát TCP/443 và UDP/443 (có thể có QUIC) tới một IP cụ thể
sudo tcpdump -ni eth0 'host 10.20.8.15 and (tcp port 443 or udp port 443)'

# Xem truy vấn DNS truyền thống trên interface đã chọn
sudo tcpdump -ni eth0 'port 53'
```

Bộ lọc hiển thị Wireshark hữu ích: `tcp.flags.syn == 1`, `tcp.analysis.retransmission`, `dns`, `tls`, `quic`, `http`. Bộ lọc `dns`/`port 53` không nhìn thấy nội dung truy vấn DNS đã được mã hóa bằng DoH/DoT theo cùng cách. Capture TCP có thể hiển thị việc bắt tay và retransmission dù payload HTTPS đã mã hóa.

| Mẫu quan sát | Cách suy luận thận trọng |
|---|---|
| Nhiều SYN, không có SYN-ACK tại máy khách | Có thể mất gói chiều đi/chiều về hoặc đích không trả lời; cần capture thêm tại hop đích |
| Có SYN tới server, server gửi SYN-ACK nhưng client không thấy | Tập trung vào đường về, NAT, asymmetric routing, firewall chiều về |
| Đủ TCP handshake, TLS alert xuất hiện | Xem loại alert, chứng chỉ, SNI, phiên bản/cipher ở cả hai đầu |
| Có HTTP response `502` từ reverse proxy | Tìm request ID trong proxy log và backend log; capture client chưa cho biết nguyên nhân backend |
| Retransmission nhiều và RTT tăng | Xem mất gói, nghẽn, Wi-Fi, MTU và đường đi; không kết luận nguyên nhân từ một dấu hiệu |

**Ba điều cần đồng bộ khi so log:** thời điểm (kèm múi giờ và chênh lệch đồng hồ), cặp IP/cổng cùng chiều lưu lượng, và mã định danh request/trace nếu có. Khi có NAT/proxy, địa chỉ nhìn thấy ở hai đầu có thể khác nhau. “Không thấy gói” cũng có thể vì bắt **sai interface**, sai bộ lọc, offload, thời điểm hoặc nhánh đường đi; đó chưa phải bằng chứng gói không tồn tại.

## 8. Các bẫy suy luận thường gặp

1. **“Ping không được tức là mạng hỏng.”** ICMP có thể bị chặn; thử đúng TCP/UDP và ứng dụng cần dùng.
2. **“Ping được tức là dịch vụ tốt.”** ICMP echo không đo TLS, cổng dịch vụ hay mã HTTP.
3. **“DNS trả IP đúng nên DNS chắc chắn không liên quan.”** Ứng dụng có thể dùng resolver/cache khác hoặc chọn IPv6 thay vì IPv4.
4. **“Truy cập HTTPS qua IP bị lỗi chứng chỉ thì máy chủ chết.”** SNI và tên trên chứng chỉ vẫn quan trọng; thử với hostname đúng.
5. **“Traceroute có dấu sao thì router đó làm rơi lưu lượng.”** Thiết bị có thể bỏ qua probe nhưng vẫn forward ứng dụng bình thường.
6. **“TCP port mở tức là API ổn.”** Reverse proxy có thể nhận kết nối trong khi upstream hỏng; phải kiểm chứng đường dẫn và nội dung trả về.
7. **“Báo lỗi ở lớp 7 thì nguyên nhân chỉ ở lớp 7.”** `502`/`504` có thể bắt nguồn từ TCP, DNS hoặc TLS **giữa proxy và backend**.
8. **“Đổi nhiều cấu hình cùng lúc sẽ nhanh hơn.”** Mất chuỗi bằng chứng, khó xác định thay đổi nào có tác dụng và khó rollback an toàn.

## 9. Bài luyện tập và đáp án gợi ý

**Bài A.** Máy nhận IP và ping được gateway; `dig` trả `NXDOMAIN` cho đúng tên ứng dụng, trong khi dịch vụ khác hoạt động. Bạn kiểm tra gì trước?

*Gợi ý:* xác nhận gõ đúng hostname và zone nội bộ/công cộng; kiểm tra resolver máy đang dùng, search suffix, VPN/split DNS, cache và bản ghi từ DNS có thẩm quyền. Không coi việc ping gateway thành công là bằng chứng ứng dụng hoạt động.

**Bài B.** `Test-NetConnection` báo `TcpTestSucceeded: True` cho cổng 443, nhưng `curl` báo chứng chỉ không khớp hostname. Lớp nào nên được ưu tiên và thử gì?

*Gợi ý:* TCP đã hoàn tất tới điểm kết thúc, tập trung TLS: hostname, SNI, SAN của chứng chỉ, virtual host, proxy TLS và thời gian máy. Không khuyến nghị tắt kiểm tra chứng chỉ để “sửa” lỗi.

**Bài C.** Người dùng nhận `HTTP 504` từ gateway, còn người dùng ở mạng khác nhận `200`. Có thể kết luận router phía client bị lỗi không?

*Gợi ý:* chưa. Client đã nhận một HTTP response từ gateway. So sánh route/proxy theo mạng và yêu cầu trong log gateway, kết nối tới upstream, timeout, DNS upstream, backend latency; gateway có thể định tuyến theo vùng/nguồn.

**Bài D.** Capture phía client thấy SYN lặp nhưng không có SYN-ACK. Bạn cần tối thiểu những dữ liệu nào trước khi đề xuất sửa ACL?

*Gợi ý:* timestamp, IP/cổng nguồn/đích, route hai chiều, capture/log ở firewall và đích, rule match/counter, phép thử đối chứng từ nguồn hoạt động. Các SYN lặp chỉ chứng minh máy khách chưa nhận được câu trả lời TCP tại điểm quan sát.

## 10. Checklist hoàn tất một phiên khoanh vùng

- [ ] Có mô tả triệu chứng **đo được**, thời điểm và phạm vi ảnh hưởng.
- [ ] Có sơ đồ đường đi thực tế: client, DNS, VPN/proxy, gateway, LB, upstream (nếu liên quan).
- [ ] Có ít nhất một **đối chứng** làm rõ sự khác biệt giữa trường hợp tốt và lỗi.
- [ ] Đã chọn phép thử phù hợp với giao thức thật: DNS, IP, TCP/UDP, TLS, HTTP.
- [ ] Mỗi nhận định quan trọng gắn với lệnh, log hoặc packet capture, không suy từ một thông báo mơ hồ.
- [ ] Đã ghi giả thuyết còn mở và phép thử tiếp theo để phân biệt chúng.
- [ ] Nếu thay cấu hình, có bằng chứng xác nhận nguyên nhân, người sở hữu thay đổi và phép kiểm chứng sau sửa.
- [ ] Kết quả cuối được xác nhận ở **mức chức năng người dùng cần**, không chỉ ở mức ICMP hoặc “port open”.

**Thông điệp cần nhớ:** OSI/TCP/IP là **bản đồ tư duy để chọn nơi quan sát**. Dùng chúng để hỏi “bằng chứng nào xác nhận một chặng đã hoạt động, và chặng tiếp theo bắt đầu thất bại ở đâu?”. Kết luận tốt luôn ghi rõ dữ kiện đã chứng minh, điều vẫn chưa biết và cách xác minh giả thuyết tiếp theo.
