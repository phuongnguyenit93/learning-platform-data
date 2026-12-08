# Đối chiếu kết nối IPv4 và IPv6 đến cùng dịch vụ

## Mục tiêu bài học

Trong chương **IPv6 và dual-stack** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này hướng dẫn điều tra trường hợp **cùng hostname và API nhưng kết quả truy cập bằng IPv4 và IPv6 không giống nhau**. Có hệ thống chạy tốt trên IPv4 nhưng timeout ở IPv6; có hệ thống chỉ lỗi trên một số máy do cách chọn địa chỉ; cũng có hệ thống “truy cập được” vì client âm thầm chuyển sang IPv4 dù đường IPv6 đã hỏng.

Một kết luận đáng tin không đến từ việc đổi DNS, tắt IPv6 hoặc mở firewall theo phỏng đoán. Ta cần đối chiếu **cùng dịch vụ logic**, cố định **IP family**, ghi lại **địa chỉ đích thực, source IP, route, listener, firewall, TCP/QUIC, TLS, HTTP/gRPC và backend** ở từng phép thử.

Sau khi học, bạn có thể:

- Phân biệt ý nghĩa bản ghi **A/AAAA**, địa chỉ IPv4/IPv6, **dual-stack thật** và cơ chế chuyển đổi như NAT64/DNS64.
- Giải thích vì sao **hostname có cả A và AAAA không đảm bảo** mọi client kết nối thành công qua cả hai stack.
- Hiểu cơ chế chọn địa chỉ, lựa chọn source address và chiến lược **Happy Eyeballs**, không nhầm fallback thành IPv6 đã khỏe.
- Tách lỗi IPv6 **default route, Router Advertisement (RA), Neighbor Discovery (NDP), firewall, ICMPv6 Packet Too Big, PMTUD** khỏi lỗi TCP/TLS/HTTP.
- Dùng `dig`, `getent`, `ip -4/-6 route`, `ip -6 neigh`, `curl -4/-6`, `--resolve`, `openssl s_client`, `ss`, `tcpdump` và Wireshark để tạo phép thử đối chứng lặp lại được.
- Nhìn rõ **TLS SNI/HTTP Host**, proxy/CDN, IPv4 VIP và IPv6 VIP có thể về **hai nhóm backend khác nhau** dù URL giống nhau.
- Ghi báo cáo có bảng IPv4/IPv6, bằng chứng tại từng chặng, giả thuyết và phép thử ít tác động, không tắt một protocol như cách “sửa chữa” đầu tiên.

**Nguyên tắc:** “HTTPS đến `api.example.com` thành công” là kết luận chưa đủ. Cần biết request đã tới **địa chỉ IPv4 hay IPv6 nào**, có fallback không, đã hoàn tất TCP/TLS/HTTP chưa và response đến từ **hệ thống backend nào**.

## 1. Tình huống khởi đầu: cùng URL, hai kết quả khác nhau

Giả sử API công khai là `https://api.example.com/health`. DNS được cấu hình trả hai nhóm địa chỉ:

```text
api.example.com.  A     203.0.113.80
api.example.com.  AAAA  2001:db8:20::80
```

Trên một máy Linux có cả IPv4 và IPv6:

```bash
curl -4 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health

curl -6 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

Kết quả minh họa:

```text
IPv4: TCP connected; TLS verified; HTTP 200; total 0.18s
IPv6: TCP connect timeout; no TLS ClientHello; no HTTP status
```

Từ dữ kiện này có thể nói **IPv4 hoạt động và IPv6 không hoàn tất TCP connect trong phép thử**, chứ **chưa đủ** để nói “IPv6 firewall chặn”, “bản ghi AAAA sai” hay “backend IPv6 không chạy”.

Các nguyên nhân cần phân biệt: máy nguồn không có route IPv6, chọn source IPv6 không phù hợp, NDP thất bại, IPv6 firewall/security group khác IPv4, IPv6 VIP chưa có listener, route chiều về thiếu, hoặc giữa đường bị drop TCP SYN/SYN-ACK. Nếu TCP IPv6 tốt nhưng TLS lỗi, cần chuyển sang SNI/chứng chỉ/TLS endpoint thay vì chỉ kiểm tra route.

### 1.1. Câu hỏi đầu tiên

1. **Cùng URL có được thử qua đúng hai family không?** Một request tự động có thể dùng IPv4 dù AAAA tồn tại.
2. **Mỗi family thật sự kết nối tới IP nào?** Hostname có thể có nhiều A/AAAA hoặc DNS split-horizon.
3. **Cùng máy nguồn, namespace và network path chưa?** Laptop, Pod, VM và proxy có route khác nhau.
4. **Mã lỗi nằm ở DNS, TCP, TLS hay HTTP?** IPv6 timeout sau SYN khác với HTTP 503 trên IPv6.
5. **Hai VIP có phục vụ cùng ứng dụng không?** Có thể IPv6 VIP trỏ nhầm pool, port, ingress hoặc certificate.

## 2. Dual-stack thật là gì?

Một môi trường **dual-stack** có khả năng sử dụng cả **IPv4 và IPv6** ở những thành phần cần thiết. Nhưng “dual-stack” có thể mô tả **một máy**, **một dịch vụ**, **một mạng**, **một proxy** hoặc **toàn bộ đường end-to-end**; không nên dùng từ đó mà không nêu phạm vi.

| Phạm vi | “Có IPv4/IPv6” nghĩa là gì? | Chưa chứng minh điều gì? |
|---|---|---|
| DNS hostname | Có A và AAAA hoặc cơ chế trả địa chỉ cho hai family | Máy client có route, firewall cho qua, listener đang nghe |
| Client host | Có interface/source IPv4 và IPv6 dùng được | Đường ra Internet IPv6 tới đích hoạt động |
| Server host | Có IPv4/IPv6 trên NIC/loopback | Process đã bind đúng địa chỉ/cổng và ingress đã mở |
| Load balancer | Nhận được traffic client qua IPv4 và IPv6 | Upstream sử dụng cùng IP family hoặc cùng backend pool |
| Proxy/API gateway | Có frontend IPv4/IPv6 | Có thể backend chỉ IPv4, hoặc dùng một tunnel/translation khác |
| Kubernetes cluster | Pod/Service hoặc node có dual-stack theo thiết kế | Egress, CNI, NetworkPolicy, LB và external DNS đều hỗ trợ đúng |
| Toàn tuyến | Có đường hoạt động cho mỗi family tới endpoint logic | TLS/HTTP/application semantics giống nhau ở mọi VIP |

### 2.1. Những loại địa chỉ IPv6 cần nhận biết

| Loại | Dải/đặc điểm | Ý nghĩa khi chẩn đoán |
|---|---|---|
| **Global Unicast** | Trong không gian global unicast, phổ biến `2000::/3` | Dùng cho kết nối được định tuyến toàn cục theo policy và quảng bá thực |
| **Unique Local Address (ULA)** | `fc00::/7`, thực tế thường dùng `fd00::/8` | Dùng trong nội bộ; route/peering/VPN phải cho phép, không mặc định ra Internet |
| **Link-local** | `fe80::/10` | Chỉ có phạm vi link; cần **zone/interface** khi đích không xác định được chỉ bằng IP |
| **Loopback** | `::1/128` | Tới host local, không chứng minh service truy cập từ ngoài |
| **Unspecified** | `::/128` | Không phải địa chỉ đích hợp lệ cho client thông thường; thường xuất hiện trong bind `[::]` |
| **IPv4-mapped IPv6** | `::ffff:192.0.2.10` | Cách API/socket biểu diễn địa chỉ IPv4 trong IPv6 address structure, không đồng nghĩa mạng IPv6 end-to-end |
| **Documentation** | `2001:db8::/32` | Chỉ dùng trong ví dụ/học tập, không phải public endpoint thật |

Địa chỉ có dấu `:` không có nghĩa máy đang có **IPv6 Internet connectivity**. Một interface thường tự có link-local IPv6, nhưng thiếu global IPv6, RA/default route hoặc firewall có thể khiến kết nối ra Internet thất bại.

### 2.2. IPv4 và IPv6 là hai datapath riêng

```text
                         CÙNG HOSTNAME
                        api.example.com
                              |
               +--------------+---------------+
               |                              |
          DNS A record                   DNS AAAA record
      203.0.113.80                    2001:db8:20::80
               |                              |
          IPv4 route                      IPv6 route
               |                              |
       FW/LB IPv4 policy                FW/LB IPv6 policy
               |                              |
      IPv4 listener/VIP                IPv6 listener/VIP
               +--------------+---------------+
                              |
                        Ứng dụng logic
```

Hai nhánh có thể hội tụ về cùng backend, nhưng cũng có thể đi vào **hai load balancers, hai pools hoặc hai cụm ingress**. Do đó cùng FQDN không đảm bảo có cùng route, timeout, firewall policy, TLS termination hoặc HTTP deployment.

## 3. DNS A và AAAA: kết quả tên không phải kết quả kết nối

### 3.1. Xác minh cả A và AAAA

```bash
# Query DNS bằng công cụ dig qua resolver được chọn.
dig api.example.com. A
dig api.example.com. AAAA

# In ngắn đáp án để so nhiều lần.
dig +short api.example.com. A
dig +short api.example.com. AAAA

# Resolver/NSS của máy dùng getent, gần hơn với một số ứng dụng.
getent ahosts api.example.com
```

Cần ghi IP, TTL, CNAME/chain, RCODE, server DNS trả lời và thời điểm. Nếu A đúng nhưng AAAA sai hoặc stale, một nhóm client có thể lỗi trong khi client khác tự fallback sang A.

**Giới hạn:** `dig` gửi truy vấn DNS theo cách riêng; `getent ahosts` dùng NSS/getaddrinfo theo môi trường. Chúng **không bắt buộc phản ánh** cache, resolver và thuật toán chọn địa chỉ của trình duyệt, Java runtime, ứng dụng Go, proxy hay DoH. Trên một số hệ thống, `getaddrinfo` với `AI_ADDRCONFIG` có thể không liệt kê IPv6 dù DNS có AAAA vì nguồn chưa được cấu hình IPv6 thích hợp.

### 3.2. Có AAAA chưa chắc là dual-stack hoạt động

DNS chỉ phát thông tin địa chỉ. Client kết nối IPv6 thành công còn phụ thuộc:

1. Client có địa chỉ IPv6 nguồn phù hợp.
2. Có route/prefix và next hop IPv6 tới địa chỉ AAAA.
3. Firewall/NAT/proxy/LB trên nhánh IPv6 cho phép flow.
4. TCP hoặc QUIC tới IPv6 VIP/port hoạt động.
5. TLS endpoint chọn certificate đúng SNI, thương lượng protocol.
6. HTTP/gRPC backend xử lý đúng Host/path/method.

Nếu AAAA trả một ULA như `fd12:3456::80` cho client ngoài VPN, không có route tới ULA có thể làm lỗi **theo bối cảnh split DNS**, không phải do bản thân định dạng AAAA.

### 3.3. A/AAAA có thể là tập nhiều IP

```text
A:
  203.0.113.80
  203.0.113.81

AAAA:
  2001:db8:20::80
  2001:db8:20::81
```

Một kết quả `curl -6` thành công có thể chỉ trúng `::80`; `::81` vẫn hỏng. Phép thử tin cậy cần ghi **remote IP** và kiểm tra theo từng endpoint nếu mục tiêu là xác minh cả pool. Tương tự CDN có thể thay IP theo vùng, resolver, TTL hoặc thời gian. Không dùng một lần lookup hiện tại để suy luận chắc đường của request cách đó 20 phút.

### 3.4. DNS64/NAT64 là trường hợp khác dual-stack đầy đủ

Trong mạng **IPv6-only có DNS64/NAT64**, resolver có thể tổng hợp AAAA từ một A record để client IPv6 tới dịch vụ IPv4 thông qua NAT64. Kết nối của client là IPv6 tới translator, nhưng backend cuối có thể chỉ IPv4.

```text
IPv6-only client -> DNS64 synthetic AAAA -> IPv6 NAT64 gateway
                                               |
                                               v
                                         IPv4 origin
```

Vì vậy, khi thấy một AAAA “lạ” cần xem DNS64 prefix và thiết kế; không mặc định đây là VIP IPv6 native của backend. Các cơ chế như **464XLAT** cũng có thể giúp ứng dụng IPv4 hoạt động trên mạng truy nhập IPv6-only; không diễn giải flow đó như hai đường native độc lập chỉ từ kết quả client.

## 4. Địa chỉ nào được client chọn? Happy Eyeballs và fallback

### 4.1. Trật tự địa chỉ không đơn giản là “IPv6 luôn trước”

Hệ điều hành và runtime có chính sách sắp xếp địa chỉ đích/nguồn (ví dụ theo tiêu chí RFC 6724 và các biến thể triển khai). Một số ứng dụng chạy **Happy Eyeballs**: thử kết nối giữa các family theo lịch có kiểm soát để tránh người dùng chờ quá lâu khi IPv6 hỏng.

Tùy client, resolver, network state và version:

- Client có thể chọn IPv6 trước.
- Client có thể khởi chạy IPv4 khi IPv6 chưa kết nối kịp, với độ trễ/racing tùy triển khai.
- Kết nối nhanh hơn có thể thắng; kết nối còn lại bị hủy.
- DNS cache và telemetry có thể ảnh hưởng lần chọn sau.
- Proxy có thể là bên thực hiện chọn origin IP, chứ không phải client.

**Không có một độ trễ fallback cố định cho mọi ứng dụng.** Không được nói “IPv6 hoạt động” chỉ vì mở website thành công; trình duyệt có thể đã dùng IPv4.

### 4.2. Vì sao bình thường thấy nhanh mà một ứng dụng cụ thể chậm?

Một trình duyệt có Happy Eyeballs có thể chuyển nhanh sang IPv4; thư viện HTTP cũ hoặc cấu hình ưu tiên IPv6 cứng có thể **chờ TCP timeout** trước khi thử IPv4. Cùng một mạng có thể có:

```text
Browser:
  AAAA -> IPv6 SYN timeout
  A    -> IPv4 connects quickly
  User: Trang vẫn mở, có thể độ trễ nhẹ

Legacy service:
  AAAA -> IPv6 SYN timeout
  Không fallback kịp trong deadline 3s
  User: API connection timeout
```

**Bước xác minh:** ép family với `curl -4`, `curl -6`, ghi TCP remote IP và log ứng dụng. Không dùng kết quả “browser hoạt động” để bác bỏ lỗi IPv6.

### 4.3. Không dùng đổi priority để che sự cố ngay lập tức

Thay chính sách chọn địa chỉ, xóa AAAA hoặc tắt IPv6 có thể khiến một client dùng IPv4 và giảm lỗi tạm thời, nhưng có thể **che routing/firewall/listener IPv6 đang hỏng** và gây ảnh hưởng cho khách IPv6-only. Việc rollback AAAA chỉ nên là quyết định vận hành có tác động được đánh giá, không phải bước chẩn đoán mặc định.

## 5. Khởi điểm IPv6 ở client: địa chỉ nguồn, RA, gateway và NDP

IPv4 thường được kiểm tra bằng IP/subnet/default gateway/ARP. IPv6 có nhiều thành phần cần đo riêng:

- **Địa chỉ global/ULA** đã được gán và ở trạng thái usable chưa?
- **Prefix length**, địa chỉ temporary/privacy và source-selection.
- **Default route IPv6** qua router link-local hoặc routing nội bộ.
- **Router Advertisement (RA)** cung cấp thông tin default router, prefix và flags theo cấu hình.
- **SLAAC** và/hoặc DHCPv6 cung cấp thông tin địa chỉ theo thiết kế.
- **Neighbor Discovery Protocol (NDP)** dùng ICMPv6 để tìm MAC của next-hop.
- Firewall/RA Guard/source validation có cho RA/NDP/ICMPv6 thiết yếu qua không?

### 5.1. IPv6 default gateway không vận hành giống DHCPv4 mặc định

Trong IPv6, default routers thường được học qua **Router Advertisements** hoặc cấu hình tĩnh; DHCPv6 tiêu chuẩn không cấp “default router option” giống DHCPv4 thông thường. Một client có địa chỉ IPv6 nhận từ DHCPv6 vẫn có thể **thiếu default route** nếu RA bị chặn hoặc không được xử lý theo policy.

Một gateway IPv6 thường xuất hiện trong route là **link-local**:

```text
default via fe80::1 dev eth0 proto ra metric 100
```

Đây là tình huống bình thường. Địa chỉ link-local chỉ có nghĩa trong một link/interface; phải biết interface để nhận diện next hop.

### 5.2. Lệnh kiểm tra trên Linux

```bash
# Kiểm tra cả hai family trên cùng nguồn thử.
ip -br -4 address
ip -br -6 address

# Các IPv6 route và rule có hiệu lực.
ip -6 route show table all
ip -6 rule show

# Tra route tới VIP IPv6 bằng đúng network namespace của ứng dụng.
ip -6 route get 2001:db8:20::80

# Xem NDP neighbor state cho next hop/peer trên link.
ip -6 neigh show

# Đối chứng IPv4 route.
ip -4 route get 203.0.113.80
```

Một ví dụ output route:

```text
2001:db8:20::80 via fe80::1 dev eth0 src 2001:db8:10::15 metric 1024
```

Ý nghĩa: kernel **dự kiến** gửi tới next hop `fe80::1` qua `eth0` và dùng source `2001:db8:10::15` trong ngữ cảnh tra cứu. Điều này **chưa chứng minh packet đã qua gateway**, NDP đã resolve hay firewall/đường về đã hoạt động.

### 5.3. Trạng thái địa chỉ IPv6

Linux có thể hiển thị trạng thái như `tentative` khi đang làm **Duplicate Address Detection (DAD)**, hoặc `deprecated` khi địa chỉ còn hợp lệ nhưng không còn được ưu tiên cho kết nối mới. Địa chỉ temporary có thể thay đổi và làm source address của hai phép thử không giống nhau.

Khi gặp “chỉ một host IPv6 lỗi”, ghi cụ thể:

- IPv6 source được chọn.
- Địa chỉ còn tentative, deprecated, dadfailed hoặc policy đặc biệt không?
- Có global source usable và route mặc định không?
- Interface có link-local và RA router thông tin phù hợp không?
- Neighbor entry của next hop là `REACHABLE`, `STALE`, `INCOMPLETE` hoặc `FAILED`?

NDP `STALE` không tự là lỗi; kernel có thể probe lại khi cần. `INCOMPLETE`/`FAILED` kéo dài cho next-hop cần xem Neighbor Solicitation/Advertisement và L2/RA policy.

### 5.4. Packet IPv6 không qua được ngay link đầu

Nếu không resolve neighbor của gateway, client có thể **không gửi TCP SYN thành công ra link đích**, dù `ip -6 route get` cho next hop đúng. Hãy bắt:

```bash
# Quan sát ICMPv6 và neighbor discovery trên interface đúng.
sudo tcpdump -ni eth0 -vv 'icmp6'
```

NDP dùng ICMPv6 Neighbor Solicitation (type 135) và Neighbor Advertisement (type 136); RA là type 134, Router Solicitation type 133. Những thông điệp này có vai trò đặc biệt và thường dùng link-local/multicast, nên **không thể áp dụng chính sách “chặn toàn bộ ICMPv6” như một cách cứng nhắc**.

## 6. So sánh TCP connect trên IPv4 và IPv6

### 6.1. Mẫu TCP handshake tương đương, nhưng địa chỉ và tuyến khác

```text
IPv4:
  10.10.1.15:51500 -> 203.0.113.80:443 SYN
  203.0.113.80:443 -> 10.10.1.15:51500 SYN,ACK
  10.10.1.15:51500 -> 203.0.113.80:443 ACK

IPv6:
  [2001:db8:10::15]:51502 -> [2001:db8:20::80]:443 SYN
  [2001:db8:20::80]:443 -> [2001:db8:10::15]:51502 SYN,ACK
  [2001:db8:10::15]:51502 -> [2001:db8:20::80]:443 ACK
```

TCP semantics về SYN/SYN-ACK/ACK tương tự, nhưng **các IP stacks, route tables, neighbor discovery, firewalls và listeners** có thể hoàn toàn khác nhau. Khác biệt ở IPv6 có thể nằm trước TCP, trong TCP hoặc sau TCP.

### 6.2. Lệnh TCP-only cho hai family

```bash
# Kiểm tra chỉ TCP connect, chưa đánh giá TLS/HTTP.
nc -4 -vz -w 3 203.0.113.80 443

nc -6 -vz -w 3 2001:db8:20::80 443

# Xem socket và listener theo family nếu có quyền.
ss -4 -tan
ss -6 -tan
ss -4 -ltnp 'sport = :443'
ss -6 -ltnp 'sport = :443'
```

Một `nc` kết nối thành công chứng minh **TCP port chấp nhận connect tại thời điểm đo**, không chứng minh TLS certificate, SNI, ALPN, HTTP status hay backend khỏe. Nếu `nc -6` timeout, ưu tiên route/NDP/firewall/IPv6 listener và đường về, không thay certificate ngay.

### 6.3. Kết nối IPv6 tới địa chỉ link-local cần scope/interface

Ví dụ link-local `fe80::1234` chỉ có ý nghĩa trên một link. Khi dùng công cụ, có thể cần zone ID như `%eth0`:

```bash
# Chỉ ví dụ phép đo trên cùng LAN, nếu công cụ hỗ trợ zone ID.
ping -6 -c 2 'fe80::1234%eth0'
```

Không dùng link-local như IP đích Internet. Không tự gán địa chỉ link-local của host khác vào URL public; mục tiêu kiểm tra dịch vụ qua global IPv6 phải dùng endpoint được công bố/route phù hợp.

## 7. Listener và load balancer: một dịch vụ có nghe cả hai stack không?

Không phải một ứng dụng bind port `443` trên IPv4 thì tự động nghe IPv6. Cần xác minh ở **đúng endpoint TCP/TLS** mà DNS AAAA trỏ tới (server, LB, ingress hoặc reverse proxy).

### 7.1. IPv4-only, IPv6-only và dual-stack socket

| Bind/listener | Ý nghĩa khả dĩ | Lưu ý |
|---|---|---|
| `0.0.0.0:443` | Listen trên tất cả địa chỉ IPv4 phù hợp | **Không đồng nghĩa** nghe IPv6 |
| `[::]:443` | IPv6 wildcard listener | Có chấp nhận IPv4-mapped connections hay không tùy `IPV6_V6ONLY`/OS/app |
| `203.0.113.80:443` | Bind IPv4 cụ thể | Chỉ valid khi IP có trên host/virtual config tương ứng |
| `[2001:db8:20::80]:443` | Bind IPv6 cụ thể | Không nhất thiết có IPv4 listener |
| LB frontend dual-stack | Hai listener/frontend hoặc cơ chế tương đương | Upstream có thể chỉ IPv4 hoặc chỉ IPv6 |

**Không suy từ việc thấy `[::]:443` rằng IPv4 cũng đang nghe**; nhiều OS và socket libraries có mặc định khác nhau về `IPV6_V6ONLY`. Dùng `ss -4`/`ss -6`, thử connect cụ thể và đọc cấu hình effective.

### 7.2. Hai VIP có thể về hai backend pools khác nhau

```mermaid
flowchart LR
  DNS["api.example.com DNS"]
  DNS -->|"A 203.0.113.80"| V4["LB IPv4 frontend"]
  DNS -->|"AAAA 2001:db8:20::80"| V6["LB IPv6 frontend"]
  V4 -->|"pool A / TCP 8080"| BA["Backend nhóm A"]
  V6 -->|"pool B / TCP 8443"| BB["Backend nhóm B"]
```

Nếu `curl -4` trả HTTP 200 còn `curl -6` trả HTTP 503, TCP/TLS IPv6 có thể đã hoạt động, nhưng **pool B không có healthy endpoints**. Lúc đó lỗi có thể nằm ở LB health check, backend port, network policy, deploy version hoặc TLS upstream. Không gán 503 thành “IPv6 routing hỏng” khi đã nhận HTTP status.

### 7.3. Reverse proxy có thể dịch giữa family

Một reverse proxy có frontend IPv6 nhưng upstream IPv4:

```text
IPv6 client -- TCP/TLS IPv6 --> Reverse proxy
                                     |
                                     | HTTP/TCP IPv4 upstream
                                     v
                                IPv4 backend
```

Client kiểm tra IPv6 end-to-proxy, **không phải IPv6 end-to-backend**. Nếu gateway báo HTTP 502 khi gọi upstream IPv4, lỗi nằm ở chặng đó dù frontend IPv6 đã hoạt động. Ghi **hai connection IDs/5-tuples**, vì proxy tách TCP/TLS sessions.

## 8. Firewall, security group và đường về: IPv4/IPv6 thường có policy riêng

### 8.1. Một allow rule IPv4 không mở IPv6

Ví dụ khái quát:

```text
IPv4 policy:
  ALLOW src 10.10.0.0/16 -> 203.0.113.80 tcp/443

IPv6 policy:
  [missing] src 2001:db8:10::/48 -> 2001:db8:20::80 tcp/443
```

Một hệ thống có thể chỉ cho TCP/443 trên IPv4 trong security group/NACL/firewall; IPv6 có rule khác hoặc **deny mặc định**. Ngược lại, một `inet` nftables rule có thể áp cả IPv4 và IPv6 trong những điều kiện phù hợp, nhưng phải đọc **cú pháp match** và hook effective. Không có quy tắc “hai family luôn độc lập hoàn toàn” hay “một rule tự cover cả hai”.

### 8.2. Đối chiếu log và capture theo family

| Dữ kiện | IPv4 | IPv6 |
|---|---|---|
| Địa chỉ nguồn | `10.10.1.15` | `2001:db8:10::15` |
| Đích VIP | `203.0.113.80` | `2001:db8:20::80` |
| Next hop L2 | ARP tới gateway IPv4 | NDP tới router link-local hoặc neighbor |
| Policy | IPv4/inet match | IPv6/inet match |
| Route | Bảng IPv4 | Bảng IPv6 |
| Return path | Có thể qua SNAT/NAT | Có thể global/ULA routed, hoặc NAT66/NAT64 tùy thiết kế |
| ICMP cần xét | ICMPv4/PMTUD | ICMPv6/NDP/PTB đặc biệt quan trọng |

IPv6 thường được triển khai **không cần NAT kiểu IPv4**, nhưng **không phải IPv6 không bao giờ có NAT**. NAT66, NPTv6, NAT64 có thể xuất hiện theo thiết kế; không suy có hay không khi chưa xem topology.

### 8.3. Đường về IPv6 cũng có thể bất đối xứng

```text
Client v6 --> FW-A (giữ connection state) --> IPv6 server
    ^                                          |
    +----------- FW-B <------------------------+
                    reply
```

Nếu server gửi SYN-ACK qua FW-B thay vì FW-A và FW-B yêu cầu stateful matching, reply có thể bị drop. Cần:

- Tra route từ server về **source IPv6 thực** mà server thấy.
- Xác định policy/VRF, ECMP và state ownership của firewall.
- Đọc rule/session log và capture hai hướng.
- Kiểm tra firewall HA có đồng bộ state không.

Đường bất đối xứng không tự là lỗi nếu architecture stateless hoặc state-sharing phù hợp; phải có bằng chứng tại điểm drop.

## 9. ICMPv6, Neighbor Discovery và PMTUD không phải “ping tùy chọn”

### 9.1. Những ICMPv6 quan trọng cho hoạt động mạng

| Chức năng | ICMPv6 type | Vì sao cần kiểm tra |
|---|---:|---|
| Destination Unreachable | 1 | Báo không tới đích hoặc bị từ chối theo ngữ cảnh |
| **Packet Too Big** | **2** | Cần thiết để điều chỉnh Path MTU cho IPv6 |
| Time Exceeded | 3 | Traceroute và lỗi Hop Limit |
| Parameter Problem | 4 | Lỗi trường/header IPv6 |
| Echo Request/Reply | 128/129 | Thử ICMP reachability; không đại diện hoàn toàn cho TCP |
| Router Solicitation/Advertisement | 133/134 | Khám phá router và thông tin mạng |
| Neighbor Solicitation/Advertisement | 135/136 | NDP phân giải neighbor, DAD và reachability |
| Redirect | 137 | Có thể hiện diện theo policy và thiết kế mạng |

Không nên đưa ra khuyến nghị **chặn toàn bộ ICMPv6** như cách “tăng bảo mật”; điều đó có thể làm vỡ NDP, RA, PMTUD và chẩn đoán. Tuy nhiên không có nghĩa mọi ICMPv6 từ mọi nguồn đều phải được cho phép không kiểm soát; cần policy đúng loại, hướng, rate limit, trust boundary và phòng chống RA giả mạo.

### 9.2. Vì sao TCP IPv6 connect OK nhưng TLS/HTTP treo?

Trong IPv6, router **không phân mảnh packet đang chuyển tiếp**. Khi packet quá lớn so với MTU chặng tiếp theo, router gửi **ICMPv6 Packet Too Big** để nguồn điều chỉnh kích thước. Nếu loại thông điệp này bị chặn, có thể xảy ra PMTUD black hole: gói nhỏ đi được nhưng gói lớn retransmit hoặc kết nối treo.

```text
IPv6 Client                  Tunnel / router MTU thấp       TLS Server
    |-- TCP SYN nhỏ ------------------------------->|
    |<----------------------------- SYN,ACK --------|
    |-- TLS ClientHello nhỏ ----------------------->|
    |<------ TLS handshake data lớn ----X           |
    |        Packet Too Big cần quay về nguồn       |
    |        nếu bị chặn -> retransmissions/timeout |
```

Đây là **ví dụ minh họa**, không phải cứ TLS certificate lớn là gây MTU issue: TCP có segmentation/MSS và endpoints có thể điều chỉnh đúng. Muốn quy lỗi PMTUD cần bắt packet **hai phía**, phân tích kích thước, TCP seq/ACK và ICMPv6 PTB, đồng thời loại trừ server slowness/firewall inspection.

IPv6 yêu cầu hỗ trợ **minimum link MTU 1280 byte** trong quy tắc giao thức; path MTU thực có thể lớn hơn và tunnel overhead làm thay đổi khả năng truyền payload. Không đề xuất giảm MTU tùy tiện trên production trước khi đo.

### 9.3. Traceroute và ping không chứng minh HTTPS

```bash
# ICMP Echo có thể bị chặn theo policy, nên chỉ dùng làm tín hiệu phụ.
ping -4 -c 2 203.0.113.80
ping -6 -c 2 2001:db8:20::80

# TCP probe tới đúng dịch vụ, nếu traceroute build hỗ trợ.
traceroute -4 -n -T -p 443 203.0.113.80
traceroute -6 -n -T -p 443 2001:db8:20::80
```

Không suy “mất IPv6 vì ping6 fail” nếu TCP/TLS 443 thành công. Router có thể rate-limit/không trả ICMP Time Exceeded dù vẫn forward traffic; traceroute chỉ cho thấy **các hop trả lời probe**, có thể khác path TCP ứng dụng do ECMP.

## 10. Tạo phép thử IPv4/IPv6 đối chứng công bằng bằng curl

### 10.1. Bắt đầu bằng cùng URL, ép IP family

```bash
# Cùng URL, method, path, timeout; khác đúng IP family.
curl -4 --http1.1 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health

curl -6 --http1.1 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

`--http1.1` giúp kiểm soát protocol ứng dụng trong đối chứng HTTP/TCP thông thường, tránh thay đổi ALPN giữa các lượt nếu không chủ đích. Nếu sản phẩm chỉ hoạt động trên HTTP/2, hãy kiểm tra HTTP/2 ở cả hai family với client hỗ trợ, không ép HTTP/1.1 làm kết quả sai.

Khi ghi log, đọc `Trying ...` và `Connected to ...` để biết địa chỉ. Nếu môi trường dùng explicit HTTP proxy, `curl -4/-6` có thể ảnh hưởng **địa chỉ proxy** được chọn, còn origin lookup/connect là việc của proxy. Cần ghi **proxy mode** trước khi coi đây là phép thử trực tiếp tới IPv4/IPv6 origin.

### 10.2. Cố định từng IP nhưng vẫn giữ hostname/SNI

```bash
# IPv4: host và TLS SNI vẫn là api.example.com, IP được cố định.
curl -4 --http1.1 -v \
  --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.80 \
  https://api.example.com/health

# IPv6: dùng cú pháp [IPv6] trong --resolve.
curl -6 --http1.1 -v \
  --connect-timeout 3 --max-time 15 \
  --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health
```

Đây là phép thử hữu ích vì URL luôn mang hostname `api.example.com`; client có thể kiểm tra TLS SNI, certificate hostname và HTTP Host/`:authority` đúng theo dịch vụ, đồng thời người điều tra chọn đích IP. Không cần đổi `/etc/hosts` hay sửa DNS production.

**Cần nhớ:**

- `--resolve` ghi một mapping host:port tại client curl; nó không bảo đảm backend phía sau LB giống nhau.
- Khi dùng HTTP proxy, request có thể vẫn tới proxy; kiểm tra verbose/proxy policy. Chỉ bỏ proxy trong lab hoặc khi được phép theo chính sách.
- Không dùng `-k`/`--insecure` như “fix” để bỏ lỗi certificate. Nếu chỉ dùng để cô lập lỗi trong một phép thử được phê duyệt, báo cáo rõ **đã tắt xác minh TLS**, không coi HTTPS hợp lệ.
- Kết quả IPv4 và IPv6 cần đo nhiều lần, ghi timestamp, địa chỉ, source và status. Một lần thành công không chứng minh tất cả AAAA/IP backend đều khỏe.

### 10.3. Kiểm tra từng IPv6 endpoint trong pool

Nếu có hai AAAA:

```bash
curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health

curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::81]' \
  https://api.example.com/health
```

Nếu `::80` tốt còn `::81` lỗi, đây là vấn đề **theo endpoint/pool** chứ không phải kết luận “mọi IPv6 đều không hoạt động”. Hãy kiểm tra LB listener, route, SG/firewall, backend health và TLS trên `::81`.

### 10.4. Đo thời gian và mã lỗi riêng

```bash
# Những mốc đo giúp phân biệt DNS, connect, TLS và HTTP.
curl -6 -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'family=IPv6 remote=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health

curl -4 -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'family=IPv4 remote=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
```

Các `time_*` là **mốc thời gian tích lũy** từ lúc bắt đầu transfer, không cộng trực tiếp. Nếu kết nối mới không có proxy, chênh lệch `time_connect - time_namelookup` xấp xỉ giai đoạn connect, `time_appconnect - time_connect` xấp xỉ TLS. Nhưng HTTP proxy, connection reuse, DNS nhiều địa chỉ và TLS backend khác nhau làm diễn giải phức tạp hơn.

**HTTP code `000` trong nhiều ví dụ curl không phải một mã HTTP chuẩn**; thường biểu thị chưa nhận được HTTP response để báo status. Đọc stderr và exit code để phân biệt `Could not resolve host`, TCP connect error, TLS error và response transfer bị cắt. Theo mặc định curl có thể exit 0 dù HTTP 404/500; phải đo cả exit code và HTTP code.

## 11. Kiểm tra TLS và HTTP cùng một hostname trên hai IP family

### 11.1. Vì sao kết nối thẳng tới literal IP có thể gây false positive?

Nếu thử:

```bash
curl -6 https://[2001:db8:20::80]/health
```

URL dùng **IP literal**, không còn hostname `api.example.com` để định tuyến virtual host và xác minh certificate DNS name. Nhiều TLS endpoints dùng SNI để chọn site/cert; client kết nối bằng IP literal có thể không gửi SNI mong muốn, hoặc certificate thiếu IP SAN nên báo mismatch. Đó **không tự chứng minh** dịch vụ `api.example.com` trên IPv6 hỏng.

Ưu tiên `curl -6 --resolve 'api.example.com:443:[IPv6]' https://api.example.com/...` hoặc `openssl s_client -servername`.

### 11.2. OpenSSL với IPv4 và IPv6, giữ SNI và xác minh hostname

```bash
# IPv4 tới IP đã chọn, SNI và hostname không đổi.
openssl s_client \
  -connect 203.0.113.80:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error -brief < /dev/null

# IPv6 dùng [address]:port, hỗ trợ tùy OpenSSL phiên bản.
openssl s_client \
  -connect '[2001:db8:20::80]:443' \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error -brief < /dev/null
```

Các flags `-verify_hostname`, `-verify_return_error` và `-brief` phụ thuộc phiên bản OpenSSL; dùng `openssl version`/help khi cần. Trust store của OpenSSL có thể khác Java/browser/OS client đang lỗi; kết quả phải đặt trong ngữ cảnh.

**Phân biệt lỗi:**

- IPv6 `connect: Network is unreachable` hoặc timeout trước TCP: chưa có TLS handshake.
- TCP IPv6 thành công nhưng TLS alert hoặc certificate mismatch: điều tra certificate/chain/SNI/TLS policy ở IPv6 endpoint.
- TLS IPv6 thành công, HTTP 404/503: kiểm tra HTTP Host, ingress route, backend pool, app, không gọi đó là lỗi TCP.
- TLS thành công nhưng gRPC `grpc-status` non-OK: đọc trailers và RPC semantics, không chỉ HTTP/2 `:status=200`.

### 11.3. ALPN, HTTP/2 và HTTP/3

IPv4 và IPv6 VIP có thể thương lượng khác nhau: một bên chọn `h2`, bên kia `http/1.1`; hoặc CDN ưu tiên HTTP/3 ở một số đường. Cần ghi TLS version, ALPN, HTTP version thực.

```bash
# So HTTP/1.1 vs HTTP/2 khi curl được build hỗ trợ.
curl -4 --http1.1 -v https://api.example.com/health
curl -6 --http1.1 -v https://api.example.com/health

curl -4 --http2 -v https://api.example.com/health
curl -6 --http2 -v https://api.example.com/health
```

Nếu người dùng gặp lỗi trên HTTP/3, traffic là **QUIC/UDP**, không thuộc TCP handshake. Lúc đó vẫn phải so IPv4/IPv6, nhưng dùng công cụ quan sát UDP/QUIC và không lấy capture TCP 443 làm bằng chứng vắng request.

## 12. Bắt gói IPv4/IPv6 và ICMPv6 tại đúng điểm

### 12.1. Capture từ trước phép thử

Ví dụ Linux với interface `eth0`, endpoint IPv4 `203.0.113.80` và IPv6 `2001:db8:20::80`:

```bash
# IPv4 TCP/443 tới endpoint chỉ định.
sudo tcpdump -ni eth0 -s 0 -w api-v4.pcap \
  'ip and host 203.0.113.80 and tcp port 443'

# IPv6 TCP/443 tới endpoint chỉ định.
sudo tcpdump -ni eth0 -s 0 -w api-v6.pcap \
  'ip6 and host 2001:db8:20::80 and tcp port 443'

# ICMPv6 bao gồm NDP, RA và Packet Too Big.
sudo tcpdump -ni eth0 -s 0 -w icmpv6-path.pcap \
  'icmp6'
```

Dùng hai session capture đồng thời nếu muốn so đúng cùng cửa sổ. Nếu Pod/VM/VPN thực sự gửi qua interface khác, capture tại `eth0` có thể bỏ lỡ. Nếu traffic qua proxy, IP đích TCP đầu tiên có thể là IP proxy. Nếu có tunnel, cần xác định packet được nhìn **trước hay sau encapsulation**.

### 12.2. Filter Wireshark và tshark

```text
# Display filters trong Wireshark:
ip.addr == 203.0.113.80 && tcp.port == 443
ipv6.addr == 2001:db8:20::80 && tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
icmpv6.type == 2
icmpv6.type == 135 || icmpv6.type == 136
tls.handshake.type == 1
```

```bash
# Trích timestamp, IP IPv4/IPv6, TCP ports, stream và flags.
tshark -r api-v6.pcap -Y 'tcp' -T fields \
  -e frame.time_epoch -e ipv6.src -e tcp.srcport \
  -e ipv6.dst -e tcp.dstport -e tcp.stream -e tcp.flags

# Tìm ICMPv6 Packet Too Big.
tshark -r icmpv6-path.pcap -Y 'icmpv6.type == 2' \
  -T fields -e frame.time_epoch -e ipv6.src -e ipv6.dst \
  -e icmpv6.type
```

Cần hiểu:

- `tcp.stream` chỉ là **ID nội bộ của một PCAP/dissector**, không được giả định đồng nhất giữa file v4 và v6 hoặc hai điểm bắt.
- Filter TCP analysis dựa trên heuristics và dữ liệu capture; capture loss/offload có thể làm nhãn retransmission sai.
- TLS mã hóa HTTP; không thấy HTTP status trong PCAP TLS chưa giải mã **không chứng minh server không gửi response**.
- Với TLS 1.3, nhiều handshake messages sau ServerHello đã mã hóa; cần client/proxy TLS log nếu muốn kết luận certificate/alert.
- Với IPv6, một số ICMPv6 essential messages có thể đi từ router/neighbor địa chỉ khác đích; nếu lọc `host endpoint` quá hẹp sẽ bỏ sót.

### 12.3. Bảng đối chiếu packets từng family

| Điểm kiểm tra | IPv4 PCAP | IPv6 PCAP | Hướng suy luận |
|---|---|---|---|
| Client gửi SYN? | Có/không | Có/không | Nếu IPv6 không gửi, xem address/route/NDP/proxy |
| SYN-ACK có về? | Có/không | Có/không | Nếu IPv6 SYN ra nhưng không có reply, xem path/firewall/return |
| Có RST/ICMP reject? | Loại, source, time | Loại, source, time | Tìm thiết bị thật phát reject |
| TCP established? | SYN/SYN-ACK/ACK | SYN/SYN-ACK/ACK | Chưa tự chứng minh TLS OK |
| TLS ClientHello/ServerHello? | Có/không | Có/không | Phân biệt lỗi TLS và TCP |
| HTTP/gRPC response? | Đọc client/log | Đọc client/log | Có thể khác backend pool/Host/TLS |
| Packet loss/PMTUD? | ICMPv4/retransmit | ICMPv6 PTB/retransmit | Xem MTU/tunnel/firewall path |

## 13. Matrix kiểm thử công bằng: family, source, đích và tầng

### 13.1. Chọn các phép thử tối thiểu

Một matrix đơn giản:

| Test | Source | Destination | Protocol | Kết quả cần ghi |
|---|---|---|---|---|
| 1 | Host A | IPv4 VIP `203.0.113.80` | TCP/TLS/HTTP | IP nguồn, connect, TLS verify, HTTP status/latency |
| 2 | Host A | IPv6 VIP `2001:db8:20::80` | TCP/TLS/HTTP | IP nguồn, route, SYN/ACK, TLS, HTTP |
| 3 | Host B | IPv4 VIP | Cùng request | Có khác source subnet/VPN/zone không |
| 4 | Host B | IPv6 VIP | Cùng request | Chỉ host/subnet B lỗi hay toàn IPv6 |
| 5 | Host A | AAAA thứ hai nếu có | Cùng request | Có một IPv6 endpoint hỏng không |
| 6 | Pod ứng dụng | A/AAAA | Cùng request | Source namespace/egress khác host không |

**Giữ cố định** URL/method/path, hostname/SNI, header được phép, application version, payload, timeout và thời gian gần nhau. Chỉ thay **một chiều phân biệt giả thuyết** tại mỗi lượt. Nếu cố tình đổi HTTP/1.1 và HTTP/2, đánh dấu đây là một trục khác của matrix, không gộp vào IP family.

### 13.2. Mẫu kết quả giả định

```text
date/time (ICT)   family  remote_ip             TCP    TLS     HTTP  total
09:00:01          v4      203.0.113.80          OK     OK      200   0.18s
09:00:02          v6      2001:db8:20::80       FAIL   N/A     none  3.00s
09:00:05          v4      203.0.113.81          OK     OK      200   0.17s
09:00:06          v6      2001:db8:20::81       OK     OK      200   0.20s
```

Từ matrix này, giả thuyết “toàn IPv6 không có route” **yếu đi**, vì `::81` hoạt động; cần xem cấu hình/cổng/route/policy cụ thể cho `::80`. Nếu kiểm tra chỉ một lần tới hostname bằng client fallback, rất dễ bỏ sót lỗi `::80`.

### 13.3. Đo nhiều lượt, tách attempts và request logical

Một service mesh/proxy/client có thể retry qua IP khác. Một logical API call có thể gồm:

```text
Logical request req-demo-42
  attempt #1 -> IPv6 2001:db8:20::80 -> timeout
  attempt #2 -> IPv4 203.0.113.80    -> HTTP 200
Final user result: HTTP 200
```

Nếu dashboard chỉ ghi final 200 sẽ không thấy IPv6 hỏng và latency/retry overhead. Cần quan sát **attempt family, IP, failure reason, retry count và elapsed time**, tránh nhầm một request với một connection.

## 14. Quy trình chẩn đoán từng giai đoạn

### Bước 1 — Ghi triệu chứng và phạm vi

Thay vì “IPv6 lỗi”, ghi: “Từ Pod orders tại node A, `curl -6` tới `api.example.com:443` timeout TCP sau 3 giây; `curl -4` từ đúng Pod nhận HTTP 200. Lỗi từ 09:00 đến 09:15, ảnh hưởng 8/10 attempts.” Ghi source, timestamp và kết quả của cùng request.

### Bước 2 — Kiểm tra DNS nhưng không suy từ DNS ra connectivity

`dig` A/AAAA, TTL, CNAME, split DNS, source resolver. Kiểm tra hostname có nhiều IP và endpoint/vùng nào khác. Nếu client dùng proxy, xác định **ai phân giải origin** và TCP đầu tiên tới ai.

### Bước 3 — Xác định IP, family và source thực

Trên client, dùng `curl -4/-6 -v` và `--resolve` nếu cần cố định IP; ghi `remote_ip/local_ip`. Kiểm tra địa chỉ IPv6 usable và source selection của đúng namespace/process. Không lấy source laptop thay cho Pod.

### Bước 4 — So route, NDP và gateway

`ip -4/-6 route get`, `ip -6 neigh`, RA/default router, VPN/VRF. Nếu IPv6 không có default route, hoặc neighbor next-hop ở `FAILED`, điều tra trước TCP/TLS. Xem route **chiều về** từ server/LB tới source IPv6 thực, không chỉ chiều đi.

### Bước 5 — Đo TCP connect riêng

`nc -4/-6` hoặc capture SYN/SYN-ACK/ACK. Nếu v6 có SYN nhưng không có SYN-ACK, chia path bằng capture ở client, firewall, VIP/server và reply. Nếu v6 nhận RST nhanh, xem listener, LB policy và ai phát RST.

### Bước 6 — Chỉ khi TCP tốt mới so TLS

Giữ **SNI và hostname verification** giống nhau; so certificate chain, TLS version/ALPN và mTLS policy trên IPv4/IPv6 endpoint. Không dùng IP literal rồi kết luận mismatch của hostname.

### Bước 7 — Đọc HTTP/gRPC và backend theo từng VIP

Nếu v6 TLS OK nhưng HTTP 503 hoặc gRPC UNAVAILABLE, xem ingress route, pool health, upstream TLS/HTTP và log cùng request ID. Không quy HTTP status thành SYN drop khi client đã nhận response.

### Bước 8 — Tìm khác biệt ICMPv6/MTU khi chỉ gói lớn thất bại

Nếu TCP connect và request nhỏ OK nhưng TLS handshake hoặc response lớn treo, bắt ICMPv6 Packet Too Big, TCP retransmission, path MTU và tunnel overhead ở hai điểm. Đừng tắt ICMPv6 bừa bãi hoặc thay MTU toàn mạng không có chứng cứ.

### Bước 9 — Giữ giả thuyết có thể bác bỏ

Ví dụ “IPv6 security group chưa cho ingress TCP/443 đến VIP `2001:db8:20::80`”. Dự đoán: client gửi IPv6 SYN, firewall log DROP đúng tuple, VIP/server không thấy SYN; IPv4 đi cùng LB OK. Nếu server thấy IPv6 SYN và gửi SYN-ACK, giả thuyết ingress DROP không còn đứng vững cho flow đó; chuyển sang đường về.

### Bước 10 — Kiểm chứng sau khắc phục

Đo lại cả A/AAAA và mọi IP quan trọng từ nhiều nguồn; xác nhận TCP/TLS/HTTP/gRPC, latency, error rates theo family, fallback và rollback path. Nếu xóa AAAA chỉ che lỗi, phải ghi rõ đây là mitigation với tác động IPv6-only, không được gọi là sửa xong IPv6.

## 15. Sáu tình huống thực tế

### Tình huống A — Có AAAA nhưng client không có IPv6 default route

**Triệu chứng:** DNS có A/AAAA. `curl -4` thành công, `curl -6` báo `Network is unreachable` hoặc không thể tạo connection.

**Bằng chứng cần thu:**

```bash
ip -br -6 address
ip -6 route get 2001:db8:20::80
ip -6 route show
ip -6 neigh show
```

Nếu client chỉ có `fe80::` link-local và không có global source/default route thích hợp, chưa có bằng chứng firewall ở server chặn. Kiểm tra RA, SLAAC/DHCPv6, gateway/VPN, policy route và namespace. Nếu có route nhưng next-hop NDP unresolved, bắt ICMPv6 NDP trên link đầu.

**Kết luận mẫu:** “Phép thử v6 không có route/source IPv6 usable trên máy nguồn; chưa tới giai đoạn TCP SYN/TLS.” Đừng thay certificate/VIP khi client chưa thể định tuyến tới nó.

### Tình huống B — IPv4 listener có, IPv6 VIP không nghe cổng 443

**Triệu chứng:** `curl -4` nhận 200. IPv6 SYN tới VIP và nhận TCP RST, hoặc kết nối IPv6 bị từ chối ở firewall/LB.

**Phép kiểm tra:** `ss -4/-6 -ltnp` trên TLS endpoint nếu có quyền; kiểm tra IPv6 frontend LB và SG/firewall rules, log RST, capture cả client/LB. Nếu IPv6 SYN tới endpoint và endpoint gửi RST vì không có listener, cần cấu hình frontend/listener đúng theo chủ sở hữu. Nếu RST do firewall reject, đó là một nguyên nhân khác.

**Bẫy:** Một process bind `0.0.0.0:443` không có nghĩa tự nghe `[::]:443`. Ngược lại, `[::]:443` có thể nhận IPv4-mapped tùy `IPV6_V6ONLY`; phải đo, không suy từ tên socket.

### Tình huống C — IPv6 TCP/TLS thành công nhưng HTTP 503

**Triệu chứng:** `curl -6` báo Connected, certificate verify OK, sau đó HTTP 503. `curl -4` nhận HTTP 200. IPv6 gateway/ingress log “no healthy upstream”.

**Phân tích:** Kết nối IPv6 client→gateway **đã đủ hoạt động**; lỗi nằm ở tầng HTTP/gateway hoặc pool backend phía sau IPv6 frontend. Xem hai VIP có dùng cùng routing rules, health checks, backend cluster, upstream ports/mTLS, deploy versions không.

**Kết luận:** Không sửa IPv6 route/firewall chỉ vì status 503 nếu packet và TLS client→gateway đều thành công. Điều tra proxy/LB health và upstream-specific errors.

### Tình huống D — Dual-stack fallback che IPv6 đang timeout

**Triệu chứng:** Browser mở trang bình thường, nhưng ứng dụng legacy thấy connection timeout. `curl -4` nhận 200, `curl -6` timeout khi connect.

**Phân tích:** Browser có thể fallback/race sang IPv4; client legacy có thể không fallback trước deadline. Cần capture/trace chỉ ra family thực và attempts của mỗi client. Không suy rằng client nào cũng tuân theo thứ tự IPv6-first hoặc cùng cơ chế Happy Eyeballs.

**Hướng xử lý:** Sửa nguồn hỏng IPv6 (route/VIP/listener/firewall/NDP) và đo lại latency/fallback; nếu cần giảm ảnh hưởng trước, mitigation DNS/selection phải được đánh giá tác động tới IPv6-only clients.

### Tình huống E — IPv6 connect OK nhưng TLS handshake treo qua VPN

**Triệu chứng:** `nc -6` thành công, TCP SYN/SYN-ACK/ACK bình thường; TLS handshake hoặc download lớn timeout khi đi VPN. IPv4 cùng dịch vụ ổn định.

**Giả thuyết:** Một chặng IPv6 qua tunnel có MTU/MSS hoặc ICMPv6 Packet Too Big handling không phù hợp, cũng có thể packet loss, TLS inspection hoặc firewall policy.

**Phép thử:** Capture v6 TCP và ICMPv6 tại hai đầu tunnel/LB; xem gói lớn rời server có đến client không, ACK/retransmission, PTB có đi ngược tới nguồn không. Giữ cùng hostname/SNI/TLS version và response size khi so family. Không mặc định “certificate IPv6 bị lỗi” nếu chưa chứng minh client đã nhận đủ handshake.

**Kết luận mẫu:** “TCP IPv6 thành công nhưng dữ liệu lớn qua tunnel không được xác nhận; nguyên nhân PMTUD đang được kiểm định.” Không tự hạ MTU hoặc mở mọi ICMPv6 ở production.

### Tình huống F — Một AAAA endpoint trỏ nhầm backend pool

**Triệu chứng:** A records đều nhận 200. Hai AAAA là `2001:db8:20::80` và `2001:db8:20::81`; `::80` trả HTTP 200, `::81` trả HTTP 404 hoặc 502.

**Phép kiểm tra:**

```bash
curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health

curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::81]' \
  https://api.example.com/health
```

Đối chiếu TLS SNI/ALPN, ingress Host/path route, backend pool, release/version và request ID. Nếu `::81` đưa tới ingress khác không có route `/health`, lỗi là cấu hình dịch vụ ở endpoint đó, **không phải toàn bộ IPv6 không định tuyến được**.

**Hướng xử lý:** Chủ hệ thống đồng bộ VIP/listener/routing/backend configuration và kiểm tra từng AAAA theo vùng/resolver, đồng thời giữ nguyên TLS verification.

## 16. Windows, container và các nguồn đo dễ gây nhầm

### 16.1. Windows PowerShell

```powershell
# Kiểm tra DNS theo family.
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA

# Địa chỉ/gateway và route IPv6.
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetNeighbor -AddressFamily IPv6

# Kiểm tra kết nối TCP tới từng IP (không phải TLS).
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
Test-NetConnection -ComputerName "2001:db8:20::80" -Port 443
```

`Test-NetConnection` là phép thử TCP/connectivity, **không chứng minh TLS certificate hợp lệ**. Các tùy chọn/trạng thái khác nhau theo phiên bản Windows/PowerShell. Nếu cần so TLS/HTTP, dùng `curl.exe -4/-6` (nếu curl.exe có sẵn và hỗ trợ), không nhầm alias `curl` của Windows PowerShell cũ với ứng dụng curl thật.

### 16.2. Container và Kubernetes

Một node dual-stack không đảm bảo mọi Pod dual-stack. Cần kiểm tra:

- Pod có một hay hai IP families theo CNI/cluster policy?
- DNS `ndots`, search domain và cluster DNS trả A/AAAA gì trong Pod?
- IP source/route của network namespace Pod.
- Egress gateway, NAT64/DNS64, node SNAT, NetworkPolicy IPv6 hay eBPF datapath.
- Service `ipFamilies`/`ipFamilyPolicy` và ingress/LB frontends theo cấu hình được chủ sở hữu xác minh.
- Node-specific issues: Pod node A lỗi, node B tốt; so RA/NDP/route/egress/firewall state của từng node.

Các lệnh `ip -6 route get` trên **node** có thể không đại diện network namespace của **Pod**, nhất là khi traffic qua sidecar, overlay hoặc egress gateway. Chạy phép thử từ cùng container/namespace khi được cấp quyền.

### 16.3. Corporate proxy và IPv6

Nếu ứng dụng dùng explicit HTTP proxy, client có thể kết nối IPv4 tới proxy, còn proxy kết nối IPv6 tới origin; hoặc ngược lại. Một lỗi IPv6 origin có thể **chỉ xuất hiện trong proxy logs**, trong khi client capture không thấy gói IPv6 tới origin.

```text
Client (IPv4) -> Proxy (TCP A, IPv4)
                       |
                       | Proxy DNS A/AAAA + address selection
                       v
                 Origin (TCP B, có thể IPv6)
```

Vẽ riêng TCP A và TCP B, DNS resolution owner, SNI và TLS termination. Không diễn giải `curl -6` từ client như chắc chắn đã cưỡng bức kết nối IPv6 **proxy→origin** nếu proxy thực hiện origin DNS độc lập.

## 17. Đo lường, lỗi thống kê và cách báo cáo

### 17.1. Đo tỷ lệ lỗi theo family và theo endpoint

Một dashboard chỉ ghi “HTTP 200 rate 99.9%” có thể che:

- IPv6 timeout nhưng fallback sang IPv4 thành công.
- IPv6 TCP/TLS OK nhưng HTTP 503 ở một VIP.
- Chỉ một IPv6 backend pool lỗi.
- Browser chuyển HTTP/3/QUIC qua một family trong khi ứng dụng HTTP/2 TCP dùng family khác.
- DNS64/NAT64 tạo đường IPv6 tới backend IPv4.

Nên thu tối thiểu:

| Nhóm | Trường hữu ích |
|---|---|
| DNS | Hostname, A/AAAA answers, resolver, TTL/cache khi có |
| Network | IP family, local/remote IP, interface/namespace, source route |
| Transport | TCP/QUIC connect success, reset/timeout, SYN retry, connection reused |
| TLS | Handshake complete, SNI, certificate verify, ALPN, TLS version |
| HTTP/gRPC | HTTP status, final gRPC status, stream completion |
| Backend | LB VIP/cluster/selected upstream, request/trace ID |
| Timings | DNS/connect/TLS/TTFB/total, deadline và retry |
| Kết quả | Thành công nghiệp vụ, error code, attempt count |

Giữ **attempt ID riêng** với logical request ID. Nếu một browser thử IPv6 thất bại rồi IPv4 thành công, nên ghi cả hai attempts để có IPv6 health metrics đáng tin.

### 17.2. Mẫu báo cáo tình huống đối chứng

Tất cả dữ liệu sau là ví dụ đào tạo:

```text
Incident ID         : IPV6-DEMO-001
Thời gian           : 2026-12-08 09:10–09:25 ICT (UTC+07:00)
Nguồn thử           : Pod orders 2001:db8:10::15 / 10.10.1.15
Hostname/method     : api.example.com, GET /health, HTTPS HTTP/1.1
DNS A               : 203.0.113.80
DNS AAAA            : 2001:db8:20::80, 2001:db8:20::81
Resolver/source DNS : Cùng namespace Pod; TTL và thời điểm được ghi
IPv4 test           : 203.0.113.80:443 TCP OK, TLS verify OK, HTTP 200
IPv6 test ::80      : TCP timeout; no HTTP status
IPv6 test ::81      : TCP OK, TLS verify OK, HTTP 200
Fallback behavior   : Browser chuyển sang IPv4; client CLI -6 không fallback
Source route v6     : qua fe80::1 dev eth0 (tra kernel)
Packet client ::80  : IPv6 SYN retransmissions, no SYN-ACK at client
Capture server ::80 : Chưa thu — chưa biết SYN có tới server không
IPv6 firewall log   : Chưa có — chưa thể xác định drop ở đâu
Giả thuyết          : Lỗi đường đi/listener/return path tới IPv6 VIP ::80
Không kết luận      : Không tuyên bố firewall chặn hoặc certificate lỗi
Phép thử kế tiếp    : Capture frontend ::80, route về source, SG/firewall log
Sau xử lý           : Thử từng A/AAAA, cả hai source networks,
                       TCP/TLS/HTTP, fallback latency, error rate và retry
```

### 17.3. Checklist bàn giao

- [ ] Đã ghi thời gian, timezone và máy/namespace nguồn.
- [ ] Đã lấy A và AAAA **cùng thời điểm lỗi**; phân biệt DNS64/split DNS nếu có.
- [ ] Đã thử ép IPv4/IPv6 và **cố định IP** khi có nhiều records.
- [ ] Đã ghi source/destination IP, route/gateway và IPv6 NDP/RA nếu liên quan.
- [ ] Đã xác minh TCP handshake riêng cho từng family.
- [ ] Đã so TLS SNI, certificate verify, ALPN và HTTP/gRPC status.
- [ ] Đã phân biệt LB/proxy frontend với upstream backend.
- [ ] Đã tìm ICMPv6 PTB/NDP khi có vấn đề MTU hoặc neighbor.
- [ ] Đã đối chiếu logs/capture ít nhất hai điểm nếu muốn quy lỗi đường truyền.
- [ ] Chưa sửa DNS, firewall hay tắt IPv6 khi chưa xác định nguyên nhân.
- [ ] Sau khắc phục đã đo lại cả hai family và xem ảnh hưởng client IPv6-only.

## 18. Những sai lầm phổ biến

- **“Có AAAA nghĩa là IPv6 đã hoạt động.”** DNS record không kiểm tra route, listener hay firewall.
- **“Website mở được nên IPv6 tốt.”** Happy Eyeballs có thể đã fallback sang IPv4.
- **“IPv6 luôn được thử trước IPv4.”** Phụ thuộc resolver/address selection/client implementation.
- **“IPv4 firewall rule tự mở IPv6.”** Phải đọc rule và effective family của policy.
- **“Máy có fe80:: là truy cập Internet IPv6 được.”** Link-local chỉ hoạt động trên link.
- **“DHCPv6 cấp IP nên chắc có default gateway.”** Cần kiểm tra RA/default route hoặc cấu hình tĩnh.
- **“ip -6 route get có next hop nên SYN chắc tới server.”** Neighbor discovery, firewall, route/return path vẫn có thể lỗi.
- **“Không ping6 được nghĩa TCP/443 bị chặn.”** ICMP Echo và TCP là phép thử khác; cần kết quả TCP.
- **“Chặn hết ICMPv6 để tăng bảo mật.”** Có thể phá NDP/RA/PMTUD, đặc biệt Packet Too Big.
- **“TCP IPv6 connect OK nên HTTPS OK.”** Vẫn còn TLS SNI/certificate/ALPN và HTTP backend.
- **“curl https://[IPv6]/ báo cert sai nghĩa hostname API sai cert.”** IP literal có thể không gửi SNI hostname và không có IP SAN.
- **“Một lần curl -6 thành công nghĩa mọi AAAA đều khỏe.”** Nhiều VIP có thể trỏ các pools khác nhau.
- **“Đổi DNS và firewall cùng lúc để nhanh.”** Làm mất khả năng biết biến nào gây khác biệt.
- **“Gỡ AAAA là sửa xong IPv6.”** Có thể chỉ che lỗi, làm IPv6-only clients không truy cập được.
- **“HTTP 503 qua IPv6 nghĩa IPv6 route hỏng.”** Có thể là backend health hoặc L7 routing.
- **“IPv6 không có NAT nên không có vấn đề return path.”** Stateful firewall, asymmetric routing, translation/proxy vẫn có thể tồn tại.
- **“Proxy frontend IPv6 nghĩa backend IPv6.”** Proxy có thể kết nối upstream IPv4.
- **“IPv6 TCP/443 capture không thấy traffic nên app không chạy.”** HTTP/3 có thể dùng QUIC/UDP 443 hoặc app đi proxy.
- **“Một lỗi gRPC UNAVAILABLE tương đương TCP IPv6 timeout.”** Cần đọc HTTP/2/QUIC transport và gRPC status.
- **“IPv4 và IPv6 cùng hostname sẽ tới cùng instance.”** LB/CDN/ingress/backend pools có thể khác nhau.
- **“Traceroute có * nghĩa router không forward.”** Có thể do ICMP time-exceeded bị lọc/rate limit.
- **“Bắt gói một điểm chứng minh firewall drop.”** Phải so ingress/egress, route, NAT và reply.
- **“Chỉ đo HTTP status mà không ghi family/IP.”** Không biết client đã dùng IPv4, IPv6 hay fallback.

## 19. Bài tập tự kiểm tra

### Bài tập 1 — Có A và AAAA nhưng một client lỗi

DNS trả A `203.0.113.80` và AAAA `2001:db8:20::80`. `curl -4` có HTTP 200, `curl -6` báo `Network is unreachable`. Nên điều tra gì trước?

**Đáp án:** Ở client cần xem IPv6 source/global address, default route, interface, VRF/VPN, RA và namespace. Thông báo no route xuất hiện trước TCP/TLS; chưa có căn cứ quy firewall đích hoặc certificate.

### Bài tập 2 — Browser thành công còn script timeout

Browser gọi API thành công nhưng script dùng IPv6-first kết nối chờ hết 5 giây rồi fail. `curl -4` thành công, `curl -6` timeout. Có mâu thuẫn không?

**Đáp án:** Không. Browser có thể dùng Happy Eyeballs và chuyển sang IPv4, còn script không fallback trong deadline. Cần ghi family thực ở mỗi client, đánh giá IPv6 path và retry/fallback; không coi browser thành công là chứng cứ IPv6 khỏe.

### Bài tập 3 — IPv6 listener

Server có `0.0.0.0:443` listener nhưng `ss -6 -ltnp 'sport = :443'` không thấy listener phù hợp. Có thể dựa vào IPv4 listener để khẳng định nhận IPv6 không?

**Đáp án:** Không. IPv4 bind riêng không mặc định nhận IPv6. Cần kiểm tra IPv6 listener/VIP, `IPV6_V6ONLY`, proxy/LB frontend và thử TCP IPv6 thật. Một IPv6 wildcard có thể chấp nhận IPv4 mapped tùy OS, nhưng không suy hai chiều từ tên socket.

### Bài tập 4 — IPv6 HTTP 503

`curl -6` kết nối TCP, TLS certificate verify thành công, nhận HTTP 503. `curl -4` trả 200. Có nên xử lý như thiếu IPv6 route?

**Đáp án:** Không. Frontend IPv6 đã đủ hoạt động để trả HTTP 503. Ưu tiên gateway/ingress backend health, upstream route, deployment và error logs, cùng request ID. Lỗi có thể ở L7/upstream của VIP IPv6.

### Bài tập 5 — ICMPv6 cần thiết

Một firewall cho phép TCP/443 nhưng chặn mọi ICMPv6; TCP connect tốt nhưng TLS response lớn qua tunnel bị treo. Giả thuyết nào hợp lý?

**Đáp án:** Path MTU Discovery có thể bị ảnh hưởng vì ICMPv6 Packet Too Big bị chặn. Cần bắt TCP retransmission, kích thước gói, ICMPv6 type 2 và path MTU ở hai phía trước khi kết luận. Đồng thời kiểm tra NDP/RA cho neighbor/router.

### Bài tập 6 — Cùng hostname, khác backend

A VIP trả 200, AAAA VIP trả 404. TCP/TLS đều tốt. Bạn phải kiểm tra gì?

**Đáp án:** HTTP Host/`:authority`, ingress virtual host/path routing, proxy frontend, backend pool, version deploy, health check và logs. Không kết luận DNS hoặc TCP IPv6 lỗi khi đã có HTTP response đầy đủ.

### Bài tập 7 — Cố định IPv6 nhưng giữ TLS hostname

Cần kiểm tra IPv6 `2001:db8:20::80` cho hostname `api.example.com` mà không làm SNI/Host chuyển sang địa chỉ literal. Viết lệnh.

**Đáp án:**

```bash
curl -6 -v \
  --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health
```

Phải chú ý proxy environment nếu có, và giữ TLS verify bật. Đây là cách tốt hơn so với URL dùng IP literal khi kiểm tra hostname-based HTTPS.

### Bài tập 8 — Một AAAA lỗi, một AAAA tốt

`::80` timeout TCP, `::81` HTTP 200. Có thể khẳng định toàn subnet IPv6 không có route không?

**Đáp án:** Chưa. Sự khác biệt theo VIP gợi ý listener, firewall, route, LB hoặc backend riêng của `::80`. Cần so route và capture từng IP, có thể dùng cùng nguồn và timestamp; tránh nói tất cả IPv6 hỏng.

### Bài tập 9 — Router Advertisement không tới client

Client có link-local IPv6 nhưng không có default IPv6 route. Packet capture không thấy RA trong cửa sổ đo. DHCPv6 cấp một IPv6 address. Có đủ để đi Internet IPv6 chưa?

**Đáp án:** Chưa. Default router thông thường qua RA hoặc cấu hình tĩnh; DHCPv6 address không tự cung cấp default gateway theo kiểu DHCPv4. Cần kiểm tra RA/route policy, gateway, SLAAC/DHCPv6 và khả năng default route theo kiến trúc, không tự mở toàn bộ RA từ nguồn không tin cậy.

### Bài tập 10 — Proxy làm origin DNS

Client dùng proxy IPv4 `10.20.0.10:3128`; proxy chọn AAAA của origin và mở TCP IPv6. Client chạy `curl -6` từ laptop rồi lỗi khi không có IPv6 route tới proxy. Có phải đã kiểm tra được đường IPv6 proxy→origin không?

**Đáp án:** Không. Client chỉ đang kiểm tra kết nối tới proxy của chính nó. Muốn kiểm tra proxy→origin IPv6 phải có log/capture và công cụ từ proxy/upstream datapath hoặc thử nghiệm do proxy owner thực hiện, ghép request ID. Không nhập nhằng frontend và upstream.

### Bài tập 11 — Không thấy SYN-ACK IPv6 ở client

Client capture cho thấy IPv6 SYN retransmissions tới VIP; server capture thấy SYN và đã gửi SYN-ACK. IPv4 hoạt động. Nên kiểm tra tiếp ở đâu?

**Đáp án:** IPv6 return path: source IPv6 mà server thấy, route từ server/LB về source, stateful firewall/SG/ACL, asymmetric routing, policy/VRF/ECMP và capture ở hai phía firewall. Không quay lại nghi DNS khi client đã gửi SYN tới đúng IP.

### Bài tập 12 — HTTP/3 làm phép thử TCP không khớp

Browser báo HTTP/3 qua IPv6 có lỗi, còn `curl -6 --http1.1` thành công. Có thể nói browser sai không?

**Đáp án:** Không. Hai phép thử dùng transport/protocol khác nhau: HTTP/3 qua QUIC/UDP và HTTP/1.1 qua TCP/TLS. Cần so đúng IP family, QUIC/UDP/443, TLS-in-QUIC, firewall policy và fallback; có thể dùng công cụ hỗ trợ HTTP/3 theo môi trường đã được phê duyệt.

---

**Điểm cần nhớ:** Khi đối chiếu **IPv4 và IPv6 đến cùng dịch vụ**, đừng chỉ so “truy cập được hay không”. Hãy đối chiếu tuần tự **A/AAAA và IP được chọn → nguồn và default route/neighbor → TCP hoặc QUIC connectivity → TLS SNI/certificate/ALPN → HTTP/gRPC response → proxy/backend và kết quả nghiệp vụ**, đồng thời quan sát **fallback, source IP, đường về và ICMPv6**. Chỉ thay đổi DNS, firewall, route, listener hay cấu hình ứng dụng sau khi có bằng chứng xác định đúng tầng và đúng nhánh địa chỉ.

