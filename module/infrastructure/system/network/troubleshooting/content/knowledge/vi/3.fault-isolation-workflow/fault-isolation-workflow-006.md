# Kiểm tra đường đi và đường về như hai phần riêng của kết nối

Một kết nối mạng có thể thất bại dù gói tin yêu cầu **đã đến đúng máy chủ**. Máy chủ còn phải tạo phản hồi, gửi nó tới đúng địa chỉ đích và đi qua các thiết bị cho phép gói phản hồi trở lại bên yêu cầu. Bởi vậy, khi chẩn đoán lỗi mạng, không thể chỉ hỏi “gói từ client có tới server không?”; phải kiểm tra độc lập **đường đi (forward path)** và **đường về (return path)**, đồng thời đối chiếu những biến đổi địa chỉ, cổng và trạng thái kết nối ở giữa.

Bài này thuộc chương **Quy trình khoanh vùng** của học phần **NETWORK_TROUBLESHOOTING**. Phương pháp được sử dụng xuyên suốt là xác định triệu chứng và phạm vi ảnh hưởng, thu thập bằng chứng ở DNS, IP, routing, TCP, TLS và HTTP, rồi khoanh vùng bằng lệnh đo, bản ghi thiết bị và gói tin trước khi cân nhắc sửa cấu hình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chiều gửi yêu cầu và chiều trả phản hồi của cùng một kết nối, kể cả khi đi qua NAT, load balancer hoặc proxy.
2. Giải thích vì sao gói đến được máy đích nhưng phiên TCP/TLS/HTTP vẫn timeout; phân biệt bất đối xứng đường đi hợp lệ với bất đối xứng gây lỗi.
3. Thiết kế phép kiểm tra hai chiều bằng địa chỉ quan sát thực tế, bảng route/policy, firewall state, packet capture và log.
4. Đối chiếu gói theo thời gian, địa chỉ/cổng và TCP sequence để xác định **chặng cuối nhìn thấy gói** trước khi điều tra hay thay đổi cấu hình.
5. Viết báo cáo sự cố nêu rõ đã xác nhận chiều nào, chiều nào chưa có bằng chứng, và cách kiểm tra kết quả sau sửa.

## 1. Một kết nối có ít nhất hai hành trình

### 1.1. Tách chiều yêu cầu và chiều phản hồi

Ví dụ máy trạm `10.10.1.25` mở HTTPS tới `203.0.113.80:443`:

- **Đường đi:** client phát TCP SYN tới server; khi bắt tay TCP xong, client gửi ClientHello của TLS và HTTP request. Mỗi gói qua các hop sẽ được định tuyến theo đích và theo chính sách hiện hành.
- **Đường về:** server gửi SYN-ACK, sau đó là các bản tin TLS và phản hồi HTTP. Trên từng hop của chiều về, quyết định chuyển tiếp dựa vào **địa chỉ đích mới** (client hoặc địa chỉ NAT/proxy mà server nhìn thấy), không bắt buộc đi qua chính những thiết bị đã gặp ở chiều đi.

Sơ đồ khái niệm:

~~~mermaid
flowchart LR
    C["Client 10.10.1.25"] -->|"Yêu cầu: SYN, TLS, HTTP"| A["Gateway A"]
    A --> F["Firewall/NAT"]
    F --> S["Server 203.0.113.80"]
    S -->|"Phản hồi: SYN-ACK, TLS, HTTP"| B["Gateway B"]
    B --> F
    F --> C
~~~

Gateway A và B trong sơ đồ có thể là những chặng khác nhau. Sơ đồ thể hiện **luồng logic**, không khẳng định hai gateway có cấu hình thực tế như nhau. Nếu các thiết bị trên đường đi cho phép luồng này, định tuyến bất đối xứng có thể hoạt động bình thường. Nếu firewall yêu cầu thấy cả hai chiều nhưng chỉ thấy một chiều, kết nối có thể bị loại bỏ.

Để tránh nhầm:

- “Gói yêu cầu tới server” phải có bằng chứng ở **ingress** của server hoặc load balancer đúng đích. Một câu lệnh DNS trả IP hay `ping` thành công không chứng minh điều đó.
- “Server đã trả lời” phải được xác nhận bằng capture **egress** hoặc counter/log tương ứng. Ứng dụng ghi “đã gửi” chưa bảo đảm gói đã ra interface.
- “Phản hồi về tới client” phải được kiểm tra tại interface nhận của client và, nếu có NAT, tại phía trong sau khi dịch địa chỉ.
- Hai chiều có thể đổi đường theo thời gian do ECMP, failover, BGP, policy routing, đường dự phòng hoặc dịch vụ trung gian. Không suy ra chiều về chỉ từ một sơ đồ route chiều đi.

### 1.2. Bắt tay TCP cho thấy điểm cần kiểm tra

Với TCP, ba gói khởi đầu có hướng rõ ràng:

~~~text
Client                           Server
  | ---- SYN  seq=x ------------> |  (đường đi)
  | <--- SYN-ACK seq=y ack=x+1 -- |  (đường về)
  | ---- ACK ack=y+1 -----------> |  (đường đi)
  |                               |
  | ---- TLS/HTTP request ------> |
  | <--- TLS/HTTP response ------ |
~~~

- Client liên tục gửi lại SYN nhưng không thấy SYN-ACK: có thể SYN chưa tới server, server không phản hồi, **hoặc SYN-ACK bị mất trên đường về**. Cần capture bổ sung để phân biệt.
- Server nhìn thấy SYN và phát SYN-ACK nhưng client không thấy SYN-ACK: bằng chứng nghiêng về sự cố **trên hành trình phản hồi** (route, NAT, ACL, firewall, đường truyền, tunnel...).
- Client thấy SYN-ACK và gửi ACK nhưng server không thấy ACK: **chiều đi của gói ACK** hoặc xử lý ở các hop có vấn đề; không được mặc định toàn bộ chiều đi đều tốt chỉ vì SYN trước đó tới được.
- TCP bắt tay xong nhưng TLS/HTTP timeout: phải xét các gói tiếp theo ở **cả hai chiều**, kích thước gói, PMTU/MSS, proxy, timeout và ứng dụng. Kết quả bắt tay TCP chỉ chứng minh một giai đoạn đã hoàn tất.

Đây là mô hình để suy luận. TCP có retransmission, sequence/ack, connection reuse và middlebox; nên đối chiếu **thời gian + 5-tuple + cờ TCP + seq/ack**, thay vì nối gói bằng timestamp một cách mơ hồ.

## 2. Địa chỉ và cổng có thể thay đổi giữa hai đầu

### 2.1. Phải theo dõi 5-tuple ở từng chặng

Một luồng TCP thường được nhận diện bằng bộ năm:

`(source IP, source port, destination IP, destination port, protocol)`

Ví dụ giả định khi truy cập HTTPS:

| Điểm quan sát | Gói SYN chiều đi | Gói SYN-ACK chiều về |
| --- | --- | --- |
| Client trước NAT | `10.10.1.25:52341 → 203.0.113.80:443` | `203.0.113.80:443 → 10.10.1.25:52341` |
| Cổng ngoài của NAT | `198.51.100.25:62010 → 203.0.113.80:443` | `203.0.113.80:443 → 198.51.100.25:62010` |
| Interface server | `198.51.100.25:62010 → 203.0.113.80:443` | `203.0.113.80:443 → 198.51.100.25:62010` |

Trong ví dụ, thiết bị NAT ánh xạ `10.10.1.25:52341` thành `198.51.100.25:62010` và phải dịch ngược khi nhận phản hồi. Các IP `198.51.100.0/24` và `203.0.113.0/24` là dải dành cho tài liệu; **không dùng chúng làm đích thử production**.

Điểm dễ bỏ sót: route chiều về của server thường phải dẫn tới **IP nguồn mà server thực sự nhìn thấy** (trong bảng là `198.51.100.25`), không phải IP private gốc của client. Khi có reverse proxy hoặc load balancer hoạt động ở tầng 7, backend có thể chỉ nhìn thấy **IP của proxy**; header `X-Forwarded-For` mô tả danh tính HTTP được chuyển tiếp, **không phải** IP đích thực sự của gói TCP phản hồi backend. Với L4 load balancer, cơ chế SNAT, DSR hoặc giữ nguyên IP nguồn sẽ quyết định đường về khác nhau.

### 2.2. NAT và firewall thường có trạng thái

Thiết bị NAT/firewall có trạng thái thường ghi mapping hoặc connection state khi thấy luồng khởi tạo. Phản hồi phải trở lại thiết bị giữ trạng thái tương ứng, hoặc hệ thống phải có cơ chế đồng bộ trạng thái phù hợp.

Một ví dụ:

~~~text
Client -> NAT-A -> Server        (NAT-A tạo mapping)
Server -> NAT-B -> Client        (NAT-B không có mapping)
~~~

Nếu NAT-B không có state và không biết dịch địa chỉ/cổng, gói trả về có thể bị bỏ. Một stateful firewall riêng biệt cũng có thể coi SYN-ACK không đi kèm phiên đã thấy trước đó là gói không hợp lệ. Tuy nhiên, **không phải mọi thiết bị đều cần đường đi đối xứng**: định tuyến IP thuần túy có thể cho phép hai đường khác nhau, một số hệ thống firewall có đồng bộ state, và nhiều kiến trúc mạng chủ động sử dụng đường bất đối xứng. Kết luận phải dựa trên chính sách và log tại thiết bị thực tế.

**Không nên** vội tắt stateful inspection hoặc vô hiệu hóa firewall để “thử xem có được không”. Phân tích bảng state, rule và log drop trước, sau đó sửa route/policy/NAT phù hợp bằng quy trình quản lý thay đổi.

## 3. Tại sao chỉ kiểm tra một chiều sẽ dẫn đến kết luận sai?

| Bằng chứng quan sát | Điều được phép kết luận | Điều chưa được phép kết luận |
| --- | --- | --- |
| DNS phân giải được IP đích | Tên đã được resolver trả lời; có IP để thử kết nối. | Cổng TCP mở hay phản hồi về được client. |
| Client `ping` được gateway | Đường ICMP tới gateway và phản hồi của gateway hoạt động tại lúc đo. | Đường tới server và ứng dụng HTTPS đều tốt. |
| `traceroute` từ client có nhiều hop phản hồi | Một số router phản hồi probe theo kiểu đã chọn. | Chiều về của kết nối TCP 443 đi cùng các hop đó. |
| Server capture thấy SYN | SYN vượt được đường đi đến vị trí capture. | TCP stack server xử lý SYN, hoặc SYN-ACK về tới client. |
| Server capture thấy SYN-ACK rời NIC | Server đã phát phản hồi tại điểm capture. | Firewall/NAT trung gian cho qua và client đã nhận. |
| Client capture thấy SYN-ACK | Phản hồi tới đúng vị trí capture. | Ứng dụng đã hoàn tất TCP/TLS/HTTP. |
| Client nhận HTTP 200 | Phản hồi HTTP tới client và endpoint trả mã 200 ở lần thử đó. | Mọi node/địa chỉ/ISP hoặc thời điểm khác đều không còn lỗi. |

Ngoài ra, traceroute thường tạo gói probe với source port, destination port, giao thức hoặc 5-tuple khác traffic sản xuất. Trên mạng có **ECMP** (chia tải theo hash), probe có thể đi tuyến khác. Router có thể ưu tiên thấp hoặc chặn ICMP Time Exceeded; việc một hop hiển thị dấu `*` không tự chứng minh hop đó làm rơi traffic ứng dụng.

## 4. Thiết lập một lần kiểm tra hai chiều có thể kiểm chứng

### Bước 1 — Xác định chính xác “ai nói chuyện với ai”

Ghi ít nhất:

- Client IP và interface ở nơi phát gói; client có dùng VPN, proxy, container hoặc nhiều bảng route không?
- Hostname, IP đích **thực tế** được kết nối, cổng TCP/UDP, phiên bản IPv4/IPv6 và giao thức ứng dụng.
- Thiết bị trung gian có thể dịch địa chỉ hoặc kết thúc kết nối: NAT, WAF, reverse proxy, L4/L7 load balancer, service mesh, VPN gateway.
- Mốc thời gian có múi giờ, số lần thử, lỗi hiển thị và **phạm vi ảnh hưởng**: chỉ một client, một subnet, một AZ/region, một ISP hay tất cả?
- Điểm capture/log có thể đọc trên client, ingress/egress gateway, firewall, load balancer và server.

Nếu qua proxy, client kết nối TCP tới proxy; proxy mở **một kết nối riêng** tới server. Hãy điều tra mỗi cặp kết nối thành hai luồng khác nhau, nối chúng bằng request ID/trace ID nếu có.

### Bước 2 — Kiểm tra quyết định định tuyến của từng phía

Trên Linux client có quyền quan sát, ví dụ:

~~~bash
# Xác định địa chỉ và interface cục bộ.
ip -br address

# Xem route thực tế dự kiến tới IP server.
ip route get 203.0.113.80

# Nếu máy có nhiều nguồn IP, chỉ rõ IP nguồn hợp lệ đang dùng.
ip route get 203.0.113.80 from 10.10.1.25

# Xem policy routing và các bảng route.
ip rule show
ip route show table all
~~~

Trên **máy chủ**, chạy phép kiểm tra tương ứng cho **IP nguồn sau NAT mà server nhìn thấy**:

~~~bash
# Ví dụ tại server, đường trả về tới địa chỉ NAT công cộng.
ip route get 198.51.100.25

# Khi có nhiều địa chỉ nguồn, chỉ rõ địa chỉ nguồn server đang dùng.
ip route get 198.51.100.25 from 203.0.113.80
ip rule show
ip route show table all
~~~

Những lệnh trên mô tả **quyết định định tuyến tại host, tại thời điểm gọi**, không mô tả toàn bộ mạng hoặc policy tại router trung gian. Chỉ dùng tùy chọn `from` với IP thật thuộc host trong bối cảnh hợp lệ; nếu IP là VIP không gắn trực tiếp vào máy, phải xem route trên thiết bị có VIP. Với policy routing theo mark, VRF, input interface hoặc tunnel, cần tái hiện đúng các thuộc tính có ảnh hưởng; một lệnh `ip route get` đơn giản có thể chưa mô phỏng đầy đủ luồng thực.

Để kiểm tra IPv6, dùng `ip -6 route get <IPv6_đích>` và xét riêng firewall, address selection, route IPv6. Không xem một lần thử IPv4 thành công là bằng chứng IPv6 hoạt động.

### Bước 3 — Đo tuyến bằng probe phù hợp và biết giới hạn

Trên hệ Linux có công cụ tương ứng:

~~~bash
# Traceroute ICMP/UDP truyền thống (tùy công cụ và nền tảng).
traceroute 203.0.113.80

# Dùng TCP SYN đến cổng dịch vụ để tăng độ tương đồng với HTTPS.
traceroute -T -p 443 203.0.113.80

# Đo nhiều probe theo thời gian nếu công cụ MTR hỗ trợ tùy chọn này.
mtr -n -T -P 443 203.0.113.80
~~~

Trong ví dụ, IP chỉ mang tính minh họa. Traceroute TCP vẫn chưa chắc trùng 5-tuple của kết nối lỗi và vẫn cần phản hồi ICMP từ router dọc đường. Lệnh `mtr` chạy liên tục nếu không giới hạn; dừng sau khoảng đo thích hợp, không tạo probe dày đặc trên mạng sản xuất.

**Muốn kiểm tra chiều về**, nếu được phép thực thi từ phía server hoặc điểm tương đương, hãy chạy probe **từ server về IP nguồn mà server thấy**. Với ví dụ NAT, đích probe là `198.51.100.25`, **không phải** `10.10.1.25`. Tuy nhiên, đường đo từ server tới IP NAT chỉ cho biết **một phép thử độc lập**: gói probe có thể khác giao thức/port và có thể nhận phản hồi ngay tại NAT. Nó không tự chứng minh reverse path của phiên TCP đang lỗi. Packet capture tại các điểm trung gian mới xác định được gói phản hồi thật đi đến đâu.

### Bước 4 — Bắt gói đồng thời ở hai đầu

Thử với một luồng TCP HTTPS mới, dùng cửa sổ thời gian ngắn và lưu timestamp. Trên client Linux (trước NAT):

~~~bash
# Thay eth0 bằng đúng interface và IP theo phiên cần điều tra.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 203.0.113.80 and port 443'
~~~

Trên server Linux, giả sử server nhìn thấy IP nguồn đã SNAT:

~~~bash
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 198.51.100.25 and port 443'
~~~

Hai filter **khác nhau có chủ đích** vì SNAT. Nếu có nhiều phiên đồng thời, bổ sung source port tương ứng, trace ID hoặc capture/flow log để không ghép nhầm các kết nối. Với máy dùng `-i any`, Linux có thể hiển thị bản sao gói qua nhiều interface và không phản ánh chính xác interface đã phát ra dây; nên chọn interface cụ thể khi cần xác định ingress/egress.

Để lưu PCAP cho phân tích sâu hơn, chỉ làm khi được phép và giới hạn thời lượng/filter:

~~~bash
# Thu ít gói, dừng khi đủ bằng chứng. File PCAP có thể chứa dữ liệu nhạy cảm.
sudo tcpdump -ni eth0 -s 128 -c 200 -w return-path.pcap \
  'tcp and host 198.51.100.25 and port 443'
~~~

`-s 128` chỉ giới hạn độ dài mỗi gói được lưu; không bảo đảm dữ liệu an toàn, và có thể không đủ payload để phân tích TLS/HTTP. Bảo vệ PCAP theo chính sách tổ chức, không chia sẻ lên dịch vụ công khai. Capture một chiều ở một điểm không đủ để xác minh toàn bộ đường hai chiều.

Đối với TCP SYN/SYN-ACK, có thể lọc quan sát handshake bằng Wireshark, ví dụ hiển thị SYN với `tcp.flags.syn == 1`; TCP SYN-ACK cũng có SYN nên cần kết hợp `tcp.flags.ack == 1` để phân biệt. So khớp source/destination IP và port theo NAT mapping, TCP sequence/acknowledgment và timestamp. Nếu đồng hồ giữa các điểm lệch, hiệu chỉnh hoặc ít nhất ghi lại sai lệch trước khi kết luận “gói nào đến trước”.

### Bước 5 — Đặt các điểm quan sát vào bảng hai chiều

Điền bảng theo **cùng một phiên TCP**, không so request của người dùng A với response của người dùng B:

| Điểm | Có thấy yêu cầu đi qua? | Có thấy phản hồi đi qua? | Bằng chứng |
| --- | --- | --- | --- |
| Client NIC | SYN phát ra | SYN-ACK nhận được? | Capture + 5-tuple trước NAT |
| NAT/firewall phía client, mặt trong | SYN từ private client | SYN-ACK sau dịch ngược? | Mapping, state, capture, drop log |
| NAT/firewall phía client, mặt ngoài | SYN sau SNAT | SYN-ACK tới IP/cổng công cộng? | Capture ngoài, translated tuple |
| Firewall/edge phía server | SYN hướng server | SYN-ACK quay ra? | Rule/state và log theo flow |
| Server NIC | SYN nhận vào? | SYN-ACK phát ra? | TCP flags/seq trên đúng interface |

Một điểm không quan sát thấy gói có thể do **gói không đi qua điểm ấy, filter sai, capture nhầm interface, SPAN bị mất gói hoặc đồng hồ/sampling khác nhau**. Xác minh điều kiện ghi nhận trước khi suy ra drop ở hop đó.

## 5. Ma trận chẩn đoán khi TCP handshake bị lỗi

Phân biệt lỗi TCP trước, sau đó mới mở rộng tới TLS/HTTP:

| Client capture | Server capture | Giải thích hợp lý | Việc cần kiểm tra tiếp |
| --- | --- | --- | --- |
| Có SYN gửi, không có SYN-ACK | Không thấy SYN | Vấn đề có thể ở đường đi, đích/route sai, ACL, NAT, hoặc capture chưa đúng chỗ. | Kiểm tra DNS/IP thực tế, route client và các điểm ingress trung gian. |
| Có SYN gửi, không có SYN-ACK | Có SYN đến, **không thấy** SYN-ACK rời NIC | Server không tạo/không phát phản hồi; có thể firewall host, service, kernel, route reply, reverse-path filtering. | Kiểm tra socket lắng nghe, firewall host, route về nguồn, kernel counters, log. |
| Có SYN gửi, không có SYN-ACK | Có SYN đến **và SYN-ACK rời** | Phản hồi mất giữa server và client hoặc không được NAT trả về đúng flow. | Capture theo chiều về ở firewall/NAT/tunnel và kiểm tra state/route. |
| Có SYN và SYN-ACK, ACK phát đi | Server có SYN, SYN-ACK nhưng **không thấy ACK** | ACK chiều đi không tới server, bị drop/route lệch, hoặc điểm capture thiếu. | Dò chặng đi của ACK, state firewall, NAT mapping, log drop. |
| Client và server đều thấy đủ 3 gói | Bắt tay TCP hoàn tất | Lỗi nằm sau handshake, hoặc ở những phiên khác. | Theo dõi TLS, dữ liệu HTTP, kích thước gói, proxy/backend. |

Cần so cùng phiên; một SYN được gửi lại có thể đi tuyến khác do failover. Nếu máy chủ có backlog đầy, firewall/synproxy hoặc SYN cookies, mô hình gói nhìn thấy có thể khác kết nối TCP thông thường. Những trường hợp đó cần số liệu kernel hoặc thiết bị liên quan để diễn giải chính xác.

## 6. Những nguyên nhân điển hình của bất thường đường về

### 6.1. Route chiều về sai hoặc thiếu

Server có hai interface: `eth0` đi mạng dịch vụ và `eth1` đi mạng quản trị. SYN tới `eth0` nhưng route tới địa chỉ nguồn client lại chọn `eth1` hoặc default gateway không có đường trở lại client. Khi đó server vẫn có thể nhận request; phản hồi sai tuyến có thể bị chặn hoặc mất.

Trình tự kiểm chứng:

1. Capture trên interface nhận SYN để xác định **IP nguồn thật** và **IP đích thật**.
2. Chạy `ip route get <IP_nguồn_nhìn_thấy>` trên server và xem `ip rule show`, VRF, route table, policy mark.
3. Capture **cả hai interface khả nghi**; kiểm tra có SYN-ACK ra interface khác hay không.
4. Kiểm tra route và ACL ở next hop được chọn. Nếu cần sửa route, ghi rõ đích cần tới và interface/gateway dự kiến, kế hoạch hoàn nguyên, rồi thử lại từ nguồn lỗi.

Route được chọn bởi kernel không nhất thiết phản ánh gói thực ra NIC nếu local firewall, tunnel, policy hoặc dịch vụ trung gian thay đổi đường đi. Kết hợp route với capture/counters.

### 6.2. Stateful firewall hoặc NAT mất mapping

Ở chiều đi, SYN đi qua firewall A; ở chiều về, SYN-ACK đi qua firewall B không chia sẻ trạng thái hoặc quay lại ngoài cổng NAT tương ứng. Thiết bị B có thể drop gói vì không thấy phiên khởi tạo.

Thu thập:

- NAT mapping: địa chỉ/cổng gốc và đã dịch, timeout mapping, thời điểm được tạo/hết hạn.
- Firewall flow/session table: chiều gói đã thấy, state, timeout, lý do drop.
- Route, ECMP hash, policy-based routing, HA failover của từng hướng.
- Capture mặt trong và ngoài của NAT; xác nhận SYN-ACK tới đúng IP/cổng ngoài và được dịch về client.

Trên Linux dùng conntrack, có thể quan sát các bản ghi liên quan khi có quyền thích hợp:

~~~bash
# Lệnh đọc trạng thái; kết quả và tùy chọn phụ thuộc phiên bản conntrack.
sudo conntrack -L -p tcp
~~~

Một entry gắn nhãn `UNREPLIED` nghĩa là conntrack **tại điểm quan sát ấy** chưa thấy phản hồi theo hướng đối ứng; đó không phải bằng chứng server hoàn toàn không phát phản hồi. Hạn chế in danh sách conntrack lớn trên hệ thống tải cao; ưu tiên lọc bằng địa chỉ/cổng và công cụ giám sát sẵn có.

### 6.3. Reverse path filtering trên Linux

Linux có tính năng `rp_filter` dùng để kiểm tra tính hợp lệ của đường đi về **địa chỉ nguồn** khi nhận gói IPv4. Ở chế độ strict, nếu route tốt nhất về IP nguồn không đi qua interface vừa nhận gói, kernel có thể loại **gói đi vào**. Dấu hiệu có thể là capture tầng interface nhìn thấy SYN nhưng TCP stack không gửi SYN-ACK.

Kiểm tra chế độ hiện hành, ví dụ:

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
~~~

Các giá trị thường gặp: `0` tắt kiểm tra; `1` strict; `2` loose. Linux áp dụng giá trị có hiệu lực dựa trên cấu hình `all` và interface tương ứng (tham khảo tài liệu kernel của phiên bản đang dùng). **Không tự ý đổi `rp_filter`** để làm qua lỗi; trước tiên xác nhận route bất đối xứng, interface nhận thực tế, counter/kernel log và yêu cầu bảo vệ nguồn giả mạo. `rp_filter` theo `net.ipv4` nói về IPv4, không coi đây là một cơ chế áp dụng y hệt cho IPv6.

### 6.4. ECMP, failover, nhiều ISP hoặc VPN

Hai chiều có thể chọn provider, next hop hoặc tunnel khác nhau. Sự cố chỉ xuất hiện ở một subset luồng hoặc ngay sau chuyển tuyến. Khi phân tích:

- Ghi 5-tuple của luồng lỗi và luồng thành công; thay source port có thể làm đổi nhánh ECMP.
- Đối chiếu BGP/OSPF/route policy, tunnel encapsulation, route advertisement, trạng thái link và thời điểm failover.
- So traffic trên đường dự kiến và đường thực tế; kiểm tra ACL, MTU và state tại mỗi nhánh.
- Không dựa vào một traceroute duy nhất để kết luận “gói phản hồi chắc chắn đi theo đường này”.

Nếu đường về được nhận qua tunnel, IP nguồn/đích của **gói ngoài (outer)** khác của **gói trong (inner)**. Khi bắt gói, ghi rõ điểm trước/sau đóng gói, nếu không dễ kết luận nhầm gói biến mất.

### 6.5. Đường về hoạt động với gói nhỏ nhưng lỗi với gói lớn

TCP handshake nhỏ có thể thành công; phản hồi HTTPS có kích thước lớn bị rớt do MTU hoặc PMTU discovery không hoạt động qua một hướng, nhất là qua VPN/tunnel. Triệu chứng thường là TLS handshake treo, HTTP response dở dang, retransmission tăng hoặc một số request nhỏ vẫn tốt.

Giả thuyết cần kiểm chứng:

- Gói lớn có bit Don't Fragment (IPv4) hoặc traffic IPv6 cần điều chỉnh kích thước nhưng thông báo ICMP cần thiết bị chặn.
- Đường đi và về có MTU khác nhau; tunnel làm tăng overhead.
- MSS negotiation và MTU route/interface không phù hợp; lỗi xuất hiện theo kích thước payload hơn là chỉ theo tải.

Trên Linux có thể dùng `tracepath <đích>` để quan sát gợi ý PMTU, nhưng kết quả vẫn phụ thuộc thiết bị cho ICMP đi qua và không tự chứng minh hướng lỗi. Ưu tiên so capture hai đầu với kích thước gói, TCP retransmission, ICMP Packet Too Big/Fragmentation Needed và cấu hình MTU/MSS. Không tắt kiểm tra TLS hoặc giảm MTU toàn mạng khi chưa có bằng chứng.

## 7. Phân tích cả chiều đi và về ở tầng DNS, TLS, HTTP

### DNS

DNS lookup cũng là trao đổi yêu cầu/phản hồi: client gửi truy vấn tới resolver rồi chờ trả lời (thường UDP/53, cũng có thể TCP, DoT/DoH tùy cấu hình). Truy vấn đi được tới resolver nhưng phản hồi bị chặn trên đường về sẽ tạo timeout; tuy nhiên NXDOMAIN/SERVFAIL là **phản hồi DNS đã nhận**, khác hẳn không nhận được gói trả về.

~~~bash
# DNS A/AAAA với thời gian chờ và số lần thử có giới hạn.
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA
~~~

Khi cần khoanh vùng, capture request và response tại client/resolver; kiểm tra DNS ID, IP/port, giao thức và resolver thật sự được dùng. Nếu thử `dig` trực tiếp, chú ý trình duyệt/ứng dụng có thể dùng cache hoặc DNS khác; đừng suy từ một `dig` ra tuyến DNS của tất cả ứng dụng.

### TLS

TLS handshake chỉ bắt đầu sau khi TCP tới đích (trong HTTPS/TCP). Client có thể gửi ClientHello thành công, nhưng không nhận ServerHello do gói chiều về mất hoặc do TLS stack/server từ chối. Cần xem cả packet timeline và TLS alert/log:

~~~bash
# In thông tin handshake; giữ kiểm tra SNI đúng hostname.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -brief </dev/null
~~~

Một TLS alert hoặc lỗi xác minh chứng chỉ là **phản hồi có nội dung**, không đồng nghĩa đứt đường về. Nếu handshake thất bại do cert/SNI, điều tra endpoint, certificate chain và thiết lập TLS. Nếu không thấy gói phản hồi tại client, dùng capture hai phía xác định mất ở đâu.

### HTTP

Một lần trả HTTP 502, 503 hoặc 504 chứng minh có **thành phần HTTP** đã phản hồi cho client, nhưng không tự chỉ ra server cuối cùng đã nhận request hay chưa. Gateway có thể nhận request từ client rồi thất bại trên **kết nối TCP khác** tới upstream; khi đó cần chia thành hai cặp đường đi/về:

~~~text
Client <-- TCP/TLS/HTTP A --> Gateway
Gateway <-- TCP/TLS/HTTP B --> Backend
~~~

Dùng request ID, upstream status, log gateway và trace để nối A với B. Nếu kết nối A tốt nhưng B bị lỗi đường về, việc chỉ `curl` trên client và xem mã 504 không đủ để định vị.

## 8. Ba ca thực hành khoanh vùng

### Ca A — SYN đến server, SYN-ACK không về client

**Bối cảnh giả định:** máy ở chi nhánh truy cập hệ thống HTTPS qua NAT của chi nhánh. Client timeout ở bước TCP connect; người vận hành thấy log tại server có SYN.

**Bằng chứng sau khi capture:**

| Điểm quan sát | Kết quả |
| --- | --- |
| Client private `10.10.1.25:52341` | Phát SYN ba lần, không thấy SYN-ACK. |
| NAT mặt ngoài `198.51.100.25:62010` | Thấy SYN đã SNAT đi ra. |
| Server `203.0.113.80:443` | Nhận SYN, phát SYN-ACK về `198.51.100.25:62010`. |
| NAT mặt ngoài | **Không thấy** SYN-ACK tương ứng. |

**Lập luận:** đường đi tới server và phản hồi rời server có bằng chứng. Khoảng chưa xác định bắt đầu **giữa server egress và NAT egress phía chi nhánh**. Không kết luận NAT làm rớt gói vì NAT chưa từng thấy gói ấy; cần capture/log tại các hop phía server, ISP, firewall và router trên chiều về. Nếu router phản hồi chọn default gateway sai, đó là giả thuyết cần chứng minh bằng route/capture ở hop tương ứng.

**Xác minh:** sau khi xử lý nguyên nhân đã chứng minh, chạy lại cùng luồng; thấy SYN-ACK tới NAT mặt ngoài, được dịch về client, TCP/TLS/HTTP hoàn tất ở nguồn từng lỗi.

### Ca B — Hai firewall không chia sẻ trạng thái

**Bối cảnh giả định:** mạng trung tâm dữ liệu dùng firewall A và B. Sau failover, request đi qua A nhưng response được định tuyến qua B. Các tuyến IP đều tồn tại; TCP vẫn timeout.

**Bằng chứng:**

1. Firewall A log nhận SYN và ghi connection state.
2. Server capture nhận SYN, phát SYN-ACK.
3. Firewall B log drop SYN-ACK với lý do state/flow không tồn tại (nguyên văn lý do tùy sản phẩm).
4. Client không nhận SYN-ACK; IP/cổng gốc và đã dịch được đối chiếu để loại khả năng ghép nhầm kết nối.

**Kết luận:** đường về đi qua firewall không có trạng thái cần thiết. Cần kiểm tra thiết kế HA/state sync, policy route và tính đối xứng yêu cầu của thiết bị. Phương án sửa phụ thuộc kiến trúc và phải được thực hiện theo quy trình, có rollback. Không mở rộng rule “allow any” để che vấn đề.

**Xác minh:** sau sửa, chiều đi và chiều về đều được chấp nhận theo policy; log state, capture hai đầu và giao dịch HTTPS xác nhận; kiểm tra lại khi failover, không chỉ trong trạng thái bình thường.

### Ca C — TCP bắt tay được, response lớn bị treo qua VPN

**Bối cảnh giả định:** qua VPN site-to-site, endpoint `/health` trả 200 nhưng tải báo cáo lớn bị treo. TCP handshake và TLS ban đầu thường thành công.

**Bằng chứng cần tìm:**

1. Ghi kích thước request/response và mức độ thành công theo payload.
2. Capture tại điểm trước và sau tunnel, phân biệt outer và inner packet.
3. So gói lớn, MSS, TCP retransmission, ICMP liên quan đến PMTU; xem đường đi/về và MTU từng interface.
4. Kiểm tra gateway/proxy/server logs xem backend đã phát response hay timeout xử lý.

**Kết luận tạm thời:** có dấu hiệu liên quan kích thước gói và đường tunnel, **chưa đủ để khẳng định PMTU** nếu chưa thấy gói bị drop hoặc thông báo ICMP bị chặn. Nếu phép đo xác nhận PMTU/MSS là nguyên nhân, mới điều chỉnh điểm phù hợp và kiểm thử lại từ client.

**Xác minh:** cả request nhỏ và tải lớn hoạt động với cùng VPN và đường truyền từng lỗi; không còn retransmission bất thường, timeout hoặc lỗi ứng dụng tương ứng.

## 9. Câu hỏi vận hành khi dữ liệu chưa rõ ràng

Khi chỉ có log từ một phía, dùng các câu hỏi này để yêu cầu bằng chứng chính xác:

1. **“Gói nào?”** SYN, SYN-ACK, ACK, TLS record, HTTP payload hay ICMP error? Từng gói có hướng khác nhau.
2. **“Nguồn và đích tại chính điểm đo là gì?”** NAT, load balancer, proxy hoặc tunnel có thể đổi địa chỉ/cổng. Đừng chỉ đọc IP ban đầu của người dùng.
3. **“Đã thấy gói vào và ra ở đâu?”** Một PCAP ở server ingress không chứng minh response đã đi ra đúng interface.
4. **“Đây có phải cùng một phiên?”** So 5-tuple đã dịch, seq/ack, timestamp và NAT mapping. Retry có thể tạo phiên mới với source port khác.
5. **“Route nào thực tế được chọn?”** Xem route get, rule/VRF, gateway policy và luồng sau failover; không chỉ nhìn default route.
6. **“Thiết bị nào cần trạng thái cả hai chiều?”** Firewall stateful, SNAT, load balancer, conntrack có thể tạo điểm phụ thuộc.
7. **“Dữ liệu capture có đáng tin không?”** Chọn đúng interface, filter, thời gian, mức mất gói khi capture và đồng bộ đồng hồ; hiểu giới hạn của SPAN hoặc cloud flow logs.
8. **“Đã phân biệt mạng và dịch vụ chưa?”** Kết nối TCP/TLS tốt vẫn có thể timeout do upstream/database; HTTP 503 có thể do ứng dụng hoặc gateway.

Không thay đổi cấu hình chỉ vì traceroute hiển thị một đoạn “mất hop”; chỉ thay khi giả thuyết có dự đoán rõ ràng và đã đối chiếu log/capture từ các điểm liên quan.

## 10. Mẫu ghi nhận sự cố và xác minh sau sửa

~~~text
Mã sự cố:
Thời gian bắt đầu/kết thúc, múi giờ:
Triệu chứng và phạm vi người dùng/địa điểm:
Endpoint, giao thức/phiên bản IP và thời gian timeout:
Client IP/port trước NAT:
IP/port phía ngoài NAT hoặc proxy quan sát được:
Đích thực tế IP/port tại server:
Các thiết bị trung gian, tunnel, VIP, VRF liên quan:

ĐƯỜNG ĐI:
- Gói request nào được gửi từ client (timestamp, 5-tuple)?
- Gói request cuối cùng được nhìn thấy tại đâu?
- Route/policy/NAT state chiều đi đã xác minh:
- Điểm nào chưa có capture hoặc log:

ĐƯỜNG VỀ:
- Server/proxy có tạo gói response không? Bằng chứng:
- Gói response cuối cùng được nhìn thấy tại đâu?
- Route/policy/firewall state/NAT mapping chiều về:
- Điểm nào chưa có capture hoặc log:

GIẢ THUYẾT / PHÉP THỬ:
- Nguyên nhân có thể:
- Dự đoán nếu giả thuyết đúng:
- Phép thử đối chứng và kết quả:
- Những kết luận còn chưa chắc chắn:

KHẮC PHỤC / XÁC MINH:
- Thay đổi đã thực hiện và cách hoàn nguyên:
- Đo lại cùng nguồn/đích/phiên bản IP, tải và endpoint:
- Có thấy cả request lẫn response ở hai đầu?
- TCP, TLS, HTTP và thao tác người dùng đã hoàn tất?
- Kiểm tra sau failover/cao điểm/chu kỳ từng gây lỗi:
~~~

Báo cáo tốt cần diễn đạt chính xác mức bằng chứng. Ví dụ: **“SYN tới server và SYN-ACK rời server lúc 10:12:05 UTC, nhưng chưa thấy SYN-ACK tại cổng ngoài NAT chi nhánh trong cùng phiên; đang kiểm tra route và firewall trên chiều về.”** Câu này xác định khoảng cần điều tra, không vội gán nguyên nhân cho một thiết bị chưa quan sát được.

## 11. Bài tập thực hành có đáp án gợi ý

**Bài 1.** Client thấy SYN gửi tới `203.0.113.80:443` nhưng không thấy SYN-ACK. Server thấy cả SYN và SYN-ACK trên interface dịch vụ. Kết luận mạnh nhất có thể đưa ra là gì?

*Đáp án gợi ý:* Đường đi của SYN tới server và việc server phát SYN-ACK có bằng chứng. SYN-ACK chưa tới điểm quan sát ở client; cần khoanh vùng các chặng chiều về, NAT và firewall state. Chưa thể nói chắc gói bị drop bởi NAT nếu không có capture hoặc log tại NAT.

**Bài 2.** Người dùng ở `10.10.1.25` truy cập qua SNAT `198.51.100.25` tới server. Kỹ sư chạy traceroute từ server về `10.10.1.25` và thấy không tới. Phép thử đó có xác nhận đường về của kết nối HTTPS hỏng không?

*Đáp án gợi ý:* Không. Server nhận IP nguồn sau SNAT là `198.51.100.25`, nên hướng phản hồi thực tế của TCP đi về IP/cổng đã dịch. Traceroute tới IP private chưa phản ánh flow đó; kể cả traceroute tới IP NAT công cộng cũng chỉ là probe độc lập. Cần đối chiếu mapping NAT và gói SYN-ACK thực tế qua các điểm.

**Bài 3.** Firewall A thấy SYN chiều đi, firewall B thấy SYN-ACK chiều về và log drop “no session”. Có cần cố buộc mọi chiều đi cùng một đường trong mọi kiến trúc không?

*Đáp án gợi ý:* Không. Đường bất đối xứng có thể hợp lệ, nhưng thiết bị trong ví dụ yêu cầu state mà B chưa có. Xác minh chính sách, thiết kế HA/state synchronization và route trước khi đề xuất cách sửa phù hợp. Bằng chứng “no session” ở B là trọng tâm hơn suy đoán chung rằng mạng luôn cần đối xứng.

**Bài 4.** TCP handshake thành công, TLS handshake với dữ liệu nhỏ thành công, nhưng response HTTP lớn treo qua VPN. Đề xuất ba bằng chứng cần thu thập.

*Đáp án gợi ý:* (1) Packet capture hai đầu và hai mặt tunnel cho gói lớn, retransmission, MSS/MTU và ICMP PMTU; (2) kiểm tra gateway/proxy/backend logs để biết response đã phát hay còn xử lý; (3) so sánh theo kích thước payload với cùng nguồn/đích/tunnel, rồi kiểm tra route và cấu hình MTU/MSS có liên quan. Không vội sửa MTU dựa vào triệu chứng duy nhất.

**Bài 5.** Một máy Linux có `rp_filter=1` ở interface nhận SYN và route tốt nhất về IP nguồn đi qua interface khác. Vì sao server có thể không gửi SYN-ACK dù `tcpdump` thấy SYN tới NIC?

*Đáp án gợi ý:* Reverse-path filtering chế độ strict có thể loại gói IPv4 **ở chiều ingress** khi tuyến ngược tới IP nguồn không phù hợp interface nhận. Cần đối chiếu giá trị cấu hình có hiệu lực, route/policy, log/counters và capture trên đúng interface. Không mặc định thay `rp_filter` trước khi xác nhận yêu cầu bảo mật và cấu trúc route.

## Tổng kết tư duy khoanh vùng

Một phiên mạng có thể có nhiều lần gửi và nhiều phản hồi khác nhau; mỗi gói lại có **đường đi riêng**, chịu tác động của route, policy, dịch địa chỉ, firewall state và thiết bị proxy. Cách điều tra đáng tin cậy là:

- Chọn **một phiên lỗi cụ thể** cùng thời gian và bộ địa chỉ/cổng thực tế.
- Theo dấu yêu cầu từ client tới server, sau đó theo dấu phản hồi từ server về client như **hai phép kiểm tra độc lập**.
- Xác định **điểm cuối còn thấy gói** và **điểm đầu không còn thấy**, kiểm tra giới hạn của capture trước khi quy trách nhiệm cho chặng giữa.
- Kiểm chứng nguyên nhân bằng route/state/log/capture, sửa có kiểm soát và đo lại **cả TCP, TLS, HTTP lẫn trải nghiệm người dùng**.

Mục tiêu không phải tìm được một lệnh traceroute trông đẹp, mà là giải thích được **gói nào đi đến đâu, gói nào quay về qua đâu, thiết bị nào xử lý nó và bằng chứng nào chứng minh kết nối đã thực sự khôi phục**.
