# Hành trình gói tin giữa hai tiến trình qua nhiều thiết bị mạng

Khi một ứng dụng gửi dữ liệu đến ứng dụng chạy trên máy khác, dữ liệu phải đi qua nhiều lớp của hệ điều hành và nhiều thiết bị mạng. Tiến trình gửi chỉ làm việc với socket và dữ liệu ứng dụng; nó không trực tiếp chọn từng dây mạng hay địa chỉ MAC trên toàn tuyến. Hệ điều hành đóng gói dữ liệu theo các giao thức, card mạng truyền tín hiệu lên đường truyền, switch chuyển frame trong mạng cục bộ và router chuyển tiếp gói IP giữa các mạng. Ở đầu kia, hệ điều hành nhận dữ liệu, tháo các lớp đóng gói và chuyển nội dung đến đúng socket của tiến trình đích.

Bài học này theo dõi một kết nối từ lúc tiến trình gửi gọi API socket cho đến khi tiến trình nhận đọc được dữ liệu. Qua hành trình đó, ta phân biệt vai trò của tiến trình, cổng, địa chỉ IP, địa chỉ MAC, switch, router, DNS, TCP và UDP; đồng thời hiểu vì sao địa chỉ MAC thay đổi theo từng chặng trong khi địa chỉ IP thường giữ nguyên từ đầu đến cuối.

## 1. Bối cảnh: hai tiến trình ở hai mạng khác nhau

Giả sử một máy khách chạy tiến trình trình duyệt và một máy chủ chạy tiến trình cung cấp dịch vụ HTTPS. Để dễ theo dõi, dùng các địa chỉ thuộc dải dành riêng cho tài liệu:

- Máy khách: IP `192.0.2.10/24`, cổng tạm thời TCP `51514`.
- Cổng mặc định của mạng máy khách: `192.0.2.1`.
- Máy chủ: IP `198.51.100.20/24`, cổng dịch vụ TCP `443`.
- Giữa hai mạng có các switch và router; ví dụ chỉ vẽ một router trung gian để đơn giản hóa.

Các địa chỉ trên chỉ minh họa, không phải địa chỉ máy chủ có thể truy cập trên Internet. Địa chỉ IP xác định giao diện mạng ở lớp Internet; cổng TCP xác định điểm cuối vận chuyển mà hệ điều hành dùng để phân phối dữ liệu cho socket. Một kết nối TCP thường được nhận diện bằng bộ bốn (địa chỉ IP nguồn, cổng nguồn, địa chỉ IP đích, cổng đích), cùng giao thức vận chuyển.

```mermaid
flowchart LR
  subgraph LAN_A["Mạng máy khách"]
    P1["Tiến trình gửi"] --> OS1["Socket và TCP/IP"]
    OS1 --> NIC1["NIC máy khách"]
    NIC1 --> SW1["Switch"]
  end
  SW1 --> R1["Router / cổng mặc định"]
  R1 --> R2["Router mạng trung gian"]
  R2 --> SW2["Switch mạng máy chủ"]
  subgraph LAN_B["Mạng máy chủ"]
    NIC2["NIC máy chủ"] --> OS2["IP / TCP và socket"]
    OS2 --> P2["Tiến trình nhận"]
  end
  SW2 --> NIC2
```

Một tuyến Internet thực tế có thể đi qua nhiều router, mạng nhà cung cấp, thiết bị cân bằng tải, tường lửa hoặc hệ thống NAT. Đường đi từ máy khách đến máy chủ cũng có thể khác đường về.

## 2. Tiến trình bắt đầu gửi dữ liệu qua socket

Ứng dụng thường dùng API socket để giao tiếp qua mạng. Với TCP, phía máy chủ tạo socket, gắn (bind) vào địa chỉ/cổng phù hợp và gọi `listen()` để chờ kết nối. Phía máy khách tạo socket và gọi `connect()` đến địa chỉ IP cùng cổng dịch vụ. Khi phân giải tên miền, ứng dụng hoặc thư viện hệ thống có thể hỏi DNS để tìm địa chỉ IP trước khi kết nối.

Một luồng thao tác điển hình:

1. Máy chủ tạo socket TCP và lắng nghe trên cổng 443.
2. Máy khách xác định địa chỉ IP của máy chủ, trực tiếp hoặc qua DNS.
3. Máy khách gọi `connect()`; hệ điều hành chọn địa chỉ nguồn và một cổng tạm thời phù hợp.
4. TCP thực hiện bắt tay ba bước để thiết lập kết nối.
5. Ứng dụng gửi dữ liệu bằng `send()` hoặc `write()`; phía nhận lấy dữ liệu bằng `recv()` hoặc `read()`.

Ứng dụng thao tác với một luồng byte của TCP. Một lần gọi `write()` không tương ứng bắt buộc với một segment TCP hay một gói IP. Hệ điều hành có thể gom nhiều lần ghi, chia dữ liệu thành nhiều segment hoặc phối hợp với tính năng offload của NIC. TCP bảo toàn thứ tự byte, nhưng không giữ ranh giới thông điệp mà ứng dụng tự chia.

Với UDP, ứng dụng gửi từng datagram bằng `sendto()` hoặc API tương đương. UDP không cần thiết lập kết nối trước, không tự đảm bảo giao hàng, thứ tự hay truyền lại. Ứng dụng dùng UDP phải tự xử lý những yêu cầu đó nếu cần.

## 3. DNS tìm địa chỉ IP trước khi gửi

Người dùng thường nhập tên như `service.example` thay vì nhớ địa chỉ IP. DNS là hệ thống phân giải tên thành bản ghi địa chỉ và nhiều loại thông tin khác. Ứng dụng có thể lấy kết quả từ cache, bộ phân giải của hệ điều hành hoặc gửi truy vấn đến DNS resolver đã cấu hình.

DNS là bước hỗ trợ tìm đích, không phải thiết bị chuyển tiếp dữ liệu ứng dụng. Sau khi có địa chỉ IP, gói tin IP được định tuyến dựa trên địa chỉ đó. Kết quả DNS có thể chứa nhiều địa chỉ IPv4/IPv6; ứng dụng và hệ điều hành có thể thử hoặc lựa chọn địa chỉ theo chính sách riêng.

Nếu DNS lỗi, ứng dụng có thể không tìm được địa chỉ để bắt đầu kết nối dù tuyến IP đến máy chủ vẫn hoạt động. Ngược lại, phân giải DNS thành công không chứng minh máy chủ đang lắng nghe hoặc đường truyền đến máy chủ không bị chặn.

## 4. Bắt tay TCP tạo kết nối đầu cuối

Trước khi truyền dữ liệu ứng dụng qua TCP, hai đầu thường thực hiện bắt tay ba bước:

```mermaid
sequenceDiagram
  participant C as Máy khách
  participant S as Máy chủ
  C->>S: SYN (seq = x)
  S->>C: SYN-ACK (seq = y, ack = x+1)
  C->>S: ACK (ack = y+1)
  Note over C,S: Kết nối TCP được thiết lập
  C->>S: Dữ liệu ứng dụng
  S-->>C: ACK xác nhận byte đã nhận
```

- **SYN:** máy khách đề nghị mở kết nối và gửi số thứ tự ban đầu.
- **SYN-ACK:** máy chủ xác nhận yêu cầu và gửi số thứ tự ban đầu của phía mình.
- **ACK:** máy khách xác nhận phản hồi của máy chủ.

Bắt tay cũng thương lượng hoặc trao đổi một số tham số như MSS và cửa sổ nhận. Sau khi kết nối được thiết lập, TCP đánh số byte, xác nhận dữ liệu đã nhận và truyền lại khi phát hiện mất dữ liệu. Cơ chế điều khiển luồng giúp bên gửi không làm tràn bộ đệm của bên nhận; điều khiển tắc nghẽn điều chỉnh tốc độ gửi theo tình trạng mạng.

TCP là giao thức đầu cuối giữa hai socket. Các router thông thường chuyển tiếp gói IP mà không tham gia vào việc xác nhận từng byte TCP.

## 5. Đóng gói dữ liệu qua các lớp

Khi tiến trình gửi ghi dữ liệu vào socket, hệ điều hành đưa dữ liệu qua ngăn xếp giao thức. Mỗi lớp thêm thông tin điều khiển của mình; tại đầu nhận, các lớp tương ứng tháo bỏ phần thông tin đó.

| Thành phần | Dữ liệu được mang | Vai trò |
|---|---|---|
| Dữ liệu ứng dụng | HTTP request, nội dung hoặc thông điệp ứng dụng | Ý nghĩa mà ứng dụng trao đổi |
| TCP segment hoặc UDP datagram | Header vận chuyển và dữ liệu ứng dụng | Cổng nguồn/đích; với TCP còn có số thứ tự, ACK, cửa sổ và cờ điều khiển |
| IP packet (datagram) | Header IP và dữ liệu vận chuyển | Địa chỉ IP nguồn/đích, TTL hoặc Hop Limit, thông tin phân mảnh và giao thức kế tiếp |
| Link-layer frame | Header/trailer của liên kết và gói IP | Địa chỉ lớp liên kết trên chặng hiện tại, loại payload và kiểm tra lỗi frame tùy công nghệ |
| Tín hiệu trên môi trường | Bit được mã hóa thành tín hiệu điện, quang hoặc vô tuyến | Truyền dữ liệu qua cáp đồng, cáp quang hoặc sóng vô tuyến |

```text
+---------------------------+
| Ethernet frame            |
|  +----------------------+ |
|  | IP packet            | |
|  |  +-----------------+ | |
|  |  | TCP segment     | | |
|  |  |  +------------+ | | |
|  |  |  | Dữ liệu app| | | |
|  |  |  +------------+ | | |
|  |  +-----------------+ | |
|  +----------------------+ |
+---------------------------+
```

Tên gọi “gói tin” đôi khi được dùng chung trong hội thoại. Khi cần chính xác, hãy nói rõ đang nhắc đến frame lớp liên kết, IP packet, TCP segment hay UDP datagram. Các đơn vị này nằm lồng nhau trong quá trình đóng gói, nhưng không nhất thiết có quan hệ một-một ở mọi lần gửi.

## 6. Máy gửi tìm chặng kế tiếp

Máy khách biết IP đích là `198.51.100.20`, nhưng trước khi gửi frame nó phải xác định gói IP cần đi ra giao diện nào và thiết bị kế tiếp trên liên kết là ai. Hệ điều hành tra bảng định tuyến (routing table) để chọn tuyến phù hợp theo địa chỉ đích, độ dài tiền tố, metric và các quy tắc định tuyến khác.

Với ví dụ trên, máy khách có địa chỉ `192.0.2.10/24`. Địa chỉ máy chủ không thuộc mạng `192.0.2.0/24`, vì vậy máy khách gửi gói đến cổng mặc định `192.0.2.1`. Cổng mặc định là router giúp máy khách đi đến các mạng ngoài mạng cục bộ.

Máy khách cần biết địa chỉ lớp liên kết của router trên LAN. Trong Ethernet IPv4, nó dùng ARP để hỏi địa chỉ MAC tương ứng với IP `192.0.2.1`. Nếu đã có thông tin trong neighbor cache thì có thể dùng ngay, không cần hỏi lại. Với IPv6, cơ chế Neighbor Discovery (NDP) dựa trên ICMPv6 được dùng thay ARP.

Điểm then chốt: máy khách cần MAC của **next hop** trên liên kết cục bộ, không cần MAC của máy chủ ở mạng xa. MAC không được định tuyến xuyên Internet như địa chỉ IP.

## 7. Switch chuyển frame trong mạng cục bộ

Sau khi có MAC của cổng mặc định, máy khách tạo frame Ethernet. Trong ví dụ:

- MAC nguồn: MAC của NIC máy khách.
- MAC đích: MAC của giao diện router nối vào LAN máy khách.
- Payload: IP packet có IP nguồn `192.0.2.10` và IP đích `198.51.100.20`.

Switch lớp 2 đọc địa chỉ MAC nguồn để học MAC đó đang nằm ở cổng nào, rồi tra bảng MAC/CAM để tìm cổng đi ra ứng với MAC đích. Nếu biết cổng đích, switch chuyển frame đến cổng đó. Nếu chưa biết MAC đích, switch có thể flood frame trong phạm vi VLAN, trừ cổng nhận, để tìm thiết bị đích. Switch cũng xử lý broadcast trong miền quảng bá tương ứng.

Switch thông thường không thay địa chỉ IP nguồn hoặc IP đích. Nó chuyển frame trong cùng miền lớp liên kết. VLAN có thể chia một hạ tầng switch vật lý thành nhiều miền quảng bá logic; việc đi từ VLAN này sang VLAN khác cần chức năng định tuyến lớp 3.

Nếu máy gửi và máy nhận cùng mạng con, switch có thể chuyển frame trực tiếp đến MAC của máy nhận. Khi hai máy ở hai mạng IP khác nhau như ví dụ, frame đầu tiên được gửi đến MAC của router.

## 8. Router chuyển tiếp gói IP qua từng chặng

Khi frame đến router, router kiểm tra frame và lấy IP packet bên trong. Router không tiếp tục chuyển nguyên frame Ethernet đầu vào sang mạng kế tiếp. Thay vào đó, nó xử lý gói IP:

1. Kiểm tra header IP và các điều kiện chuyển tiếp.
2. Giảm TTL của IPv4 hoặc Hop Limit của IPv6.
3. Tra bảng định tuyến để xác định next hop và giao diện đi ra.
4. Nếu cần, phân giải địa chỉ lớp liên kết của next hop trên mạng kế tiếp.
5. Đóng IP packet vào một frame mới phù hợp với liên kết đi ra rồi truyền tiếp.

Vì router tạo frame mới trên mỗi chặng, MAC nguồn và MAC đích thường thay đổi sau mỗi lần qua router. Địa chỉ IP nguồn và đích thường giữ nguyên từ máy gửi đến máy nhận, trừ khi có NAT, tunnel hoặc cơ chế chuyển đổi địa chỉ khác.

```mermaid
flowchart LR
  A["Máy khách"] -->|"Frame A: MAC máy khách → MAC router 1"| R1["Router 1"]
  R1 -->|"Frame B: MAC router 1 → MAC router 2"| R2["Router 2"]
  R2 -->|"Frame C: MAC router 2 → MAC máy chủ"| B["Máy chủ"]
  A -.->|"IP nguồn/đích của gói thường giữ nguyên"| B
```

Mỗi router thực hiện quyết định chuyển tiếp độc lập dựa trên bảng định tuyến của nó. Tuyến về có thể khác tuyến đi do chính sách định tuyến, cân bằng tải hoặc cấu trúc mạng. Nếu TTL/Hop Limit giảm về 0, router loại bỏ gói; với IPv4, thiết bị thường có thể gửi ICMP Time Exceeded về nguồn.

Router thường hoạt động ở lớp mạng, còn switch Ethernet thông thường hoạt động ở lớp liên kết. Thiết bị đa chức năng có thể đảm nhiệm cả hai vai trò, vì vậy nên phân biệt theo chức năng đang thực hiện thay vì chỉ dựa vào tên thiết bị.

## 9. NAT và tường lửa có thể tác động lên hành trình

Trong nhiều mạng gia đình và doanh nghiệp, router biên thực hiện NAT (Network Address Translation). Ví dụ, nhiều máy có địa chỉ IP riêng có thể dùng chung một địa chỉ IPv4 công cộng. Với NAT có dịch cổng (NAPT/PAT), thiết bị biên có thể thay địa chỉ IP nguồn và cổng nguồn, đồng thời cập nhật các checksum liên quan.

Minh họa:

| Vị trí | IP nguồn:cổng | IP đích:cổng |
|---|---|---|
| Trước NAT | `192.0.2.10:51514` | `198.51.100.20:443` |
| Sau NAT ví dụ | `203.0.113.5:62001` | `198.51.100.20:443` |

Địa chỉ `203.0.113.5` cũng thuộc dải dành riêng cho tài liệu. Ví dụ chỉ minh họa việc NAT đổi địa chỉ và cổng nguồn. Thiết bị NAT thường lưu trạng thái ánh xạ để dịch gói phản hồi về đúng máy nội bộ.

Tường lửa có thể lọc theo địa chỉ, cổng, giao thức, trạng thái kết nối hoặc quy tắc ứng dụng. Một gói có tuyến hợp lệ vẫn có thể bị tường lửa loại bỏ. Thiết bị cân bằng tải hoặc proxy có thể kết thúc kết nối TCP ở một điểm rồi tạo kết nối mới đến máy chủ phía sau; khi đó có hai kết nối vận chuyển riêng, không phải một kết nối TCP duy nhất xuyên suốt.

## 10. Máy chủ nhận frame và giao dữ liệu cho đúng tiến trình

Khi frame đến NIC của máy chủ, card mạng kiểm tra frame và chuyển dữ liệu vào bộ nhớ theo cơ chế DMA đã được driver thiết lập. Hệ điều hành xử lý dữ liệu nhận, thường kết hợp ngắt và cơ chế thăm dò như NAPI trên Linux để xử lý hiệu quả khi lưu lượng lớn.

Luồng xử lý khái quát:

1. NIC nhận frame và thông báo cho hệ điều hành theo cơ chế phần cứng/driver.
2. Hệ điều hành kiểm tra và tháo header lớp liên kết.
3. IP xử lý packet, kiểm tra địa chỉ đích và chuyển payload lên giao thức vận chuyển.
4. TCP kiểm tra segment, xử lý số thứ tự, ACK, truyền lại nếu cần và đưa byte vào receive buffer của socket.
5. Hệ điều hành xác định socket phù hợp dựa trên giao thức, địa chỉ IP và cổng; với TCP còn xét thông tin kết nối.
6. Tiến trình đang chờ có thể đọc byte bằng `recv()` hoặc `read()`.

Với máy chủ TCP, socket lắng nghe nhận yêu cầu kết nối mới. Sau khi bắt tay thành công, `accept()` trả về một socket kết nối riêng để trao đổi dữ liệu với máy khách. Nhiều kết nối có thể cùng dùng cổng dịch vụ 443 vì mỗi kết nối có bộ địa chỉ/cổng nguồn và đích riêng.

Nếu dữ liệu được bảo vệ bằng TLS, lớp TLS trong tiến trình hoặc thư viện ứng dụng xử lý mã hóa/giải mã sau khi dữ liệu được TCP chuyển đến. IP và router không cần hiểu nội dung HTTP bên trong TLS; chúng chủ yếu xử lý thông tin mạng và vận chuyển cần thiết để chuyển tiếp.

## 11. TCP và UDP đi cùng tuyến mạng nhưng cung cấp dịch vụ khác nhau

IP cung cấp chuyển phát theo kiểu best-effort: mạng cố gắng chuyển packet đến đích nhưng bản thân IP không bảo đảm packet sẽ đến, đến đúng thứ tự hay chỉ đến một lần. TCP và UDP bổ sung hai kiểu dịch vụ vận chuyển khác nhau trên IP.

| Đặc điểm | TCP | UDP |
|---|---|---|
| Thiết lập trước khi gửi | Có bắt tay kết nối | Không cần bắt tay |
| Đơn vị dữ liệu | Luồng byte | Datagram |
| Độ tin cậy | ACK, truyền lại và sắp xếp byte theo thứ tự | Không tự đảm bảo giao hàng hay thứ tự |
| Điều khiển luồng/tắc nghẽn | Có cơ chế tích hợp | Ứng dụng hoặc giao thức phía trên tự xử lý nếu cần |
| Trường hợp dùng | HTTPS, SSH, truyền tệp, nhiều giao thức ứng dụng | DNS thường dùng UDP, thoại/video thời gian thực, một số giao thức truyền tải mới |

UDP không có nghĩa là dữ liệu luôn nhanh hơn TCP. Ứng dụng dùng UDP có thể phải tự xây dựng xác nhận, truyền lại, điều khiển tốc độ hoặc xử lý mất gói. TCP cũng có thể đạt thông lượng cao khi được cấu hình và sử dụng phù hợp.

## 12. MTU, phân mảnh và kích thước dữ liệu

Mỗi liên kết có giới hạn kích thước frame hoặc payload lớp mạng mà nó có thể mang. **MTU (Maximum Transmission Unit)** thường chỉ kích thước tối đa của IP packet có thể đi qua một liên kết mà không cần xử lý đặc biệt. Ethernet thông thường có MTU IP 1500 byte, nhưng cấu hình thực tế có thể khác do jumbo frame, tunnel hoặc công nghệ liên kết.

TCP thường chọn MSS (Maximum Segment Size) để phần dữ liệu TCP phù hợp với MTU đường đi sau khi trừ header IP và TCP. Nếu đường đi có MTU nhỏ hơn dự kiến, packet quá lớn có thể bị loại bỏ hoặc phải xử lý theo cơ chế phân mảnh/Path MTU Discovery tùy phiên bản IP và cấu hình.

- IPv4 có cơ chế phân mảnh IP, nhưng nhiều mạng dùng cờ DF và Path MTU Discovery để tránh phân mảnh trên router.
- IPv6 router không phân mảnh packet trên đường đi; nguồn có thể điều chỉnh kích thước sau khi nhận thông báo ICMPv6 Packet Too Big.
- Tunnel và VPN thêm header, làm giảm phần dữ liệu còn lại trong MTU hiệu dụng.

Lỗi MTU đôi khi biểu hiện khó nhận ra: bắt tay TCP thành công và dữ liệu nhỏ đi qua, nhưng truyền tệp lớn hoặc một số phản hồi bị treo. Vì vậy, kiểm tra kết nối bằng một gói nhỏ không đủ để kết luận mọi kích thước dữ liệu đều hoạt động.

## 13. Quan sát hành trình bằng công cụ

Khi chẩn đoán, nên kiểm tra từng lớp từ máy gửi đến máy nhận thay vì kết luận ngay rằng “mạng bị lỗi”.

| Công cụ | Điều có thể quan sát |
|---|---|
| `ip addr` | Địa chỉ IP và trạng thái giao diện |
| `ip route` hoặc `ip route get <IP>` | Bảng định tuyến và tuyến được chọn đến một đích |
| `ip neigh` | Neighbor cache, ví dụ ánh xạ IP-next-hop sang MAC |
| `ss -tn` hoặc `ss -lun` | Socket TCP/UDP và trạng thái kết nối |
| `ping` | Khả năng trao đổi ICMP Echo nếu không bị chặn |
| `traceroute` hoặc `tracepath` | Một phần các router trên đường đi, tùy phản hồi ICMP/UDP |
| `tcpdump` hoặc Wireshark | Frame/packet, địa chỉ, cổng, cờ TCP, thời điểm và retransmission |
| `ethtool` | Trạng thái, tốc độ và một số thống kê của NIC |

Ví dụ trên Linux:

```bash
# Xem địa chỉ và tuyến được chọn
ip addr
ip route get 198.51.100.20

# Xem ánh xạ neighbor trên mạng cục bộ
ip neigh

# Xem socket TCP đang hoạt động
ss -tn

# Bắt gói trên giao diện (cần quyền phù hợp)
sudo tcpdump -ni eth0 'host 198.51.100.20 and tcp port 443'
```

Kết quả `ping` thất bại không nhất thiết chứng minh máy chủ không truy cập được: ICMP có thể bị lọc trong khi TCP 443 vẫn được cho phép. Tương tự, `traceroute` không hiện đủ hop có thể do router không gửi phản hồi TTL exceeded. Hãy kết hợp nhiều phép quan sát và kiểm tra ở cả hai đầu.

Khi đọc capture, cần nhớ NIC offload như TSO/GSO/GRO có thể khiến gói quan sát trên máy gửi hoặc máy nhận trông lớn hơn đơn vị thực sự truyền trên dây. Checksum cũng có thể xuất hiện chưa hoàn chỉnh trong capture trước khi NIC tính checksum. Đây không nhất thiết là lỗi truyền dữ liệu.

## 14. Những điểm thường gây nhầm lẫn

- **Địa chỉ IP và MAC có phạm vi khác nhau:** IP định danh giao diện ở lớp mạng và được router dùng để định tuyến; MAC được dùng để chuyển frame trên liên kết cục bộ.
- **MAC đích không phải lúc nào là MAC của máy chủ:** nếu máy chủ ở mạng khác, frame đầu tiên hướng đến MAC của router mặc định.
- **Switch và router không làm cùng một việc:** switch lớp 2 chuyển frame dựa trên MAC trong miền liên kết; router chuyển packet dựa trên IP giữa các mạng.
- **Cổng không phải cổng vật lý:** TCP/UDP port là số logic trong header vận chuyển để hệ điều hành phân phối dữ liệu đến socket.
- **Một lần ghi không phải một packet:** TCP là luồng byte; phân đoạn và gom dữ liệu do ngăn xếp mạng cùng NIC quyết định.
- **Đường đi không nhất thiết đối xứng:** router có thể chọn tuyến về khác tuyến đi.
- **Có IP đích không đồng nghĩa có dịch vụ:** máy chủ phải có tiến trình lắng nghe đúng địa chỉ/cổng, và firewall phải cho phép kết nối.
- **Mạng chuyển được packet không có nghĩa ứng dụng hiểu dữ liệu:** giao thức ứng dụng, TLS, định dạng và trạng thái phiên vẫn phải đúng.

## 15. Bài toán lần theo một kết nối

Một máy khách `192.0.2.10` mở kết nối TCP đến `198.51.100.20:443`. Cổng tạm thời được chọn là `51514`. Máy khách và máy chủ nằm ở hai mạng khác nhau.

Hãy lần theo hành trình:

1. Tiến trình máy khách gọi `connect()`; TCP bắt tay với máy chủ.
2. Tiến trình ghi dữ liệu; TCP đóng gói byte thành segment và IP tạo packet có nguồn `192.0.2.10`, đích `198.51.100.20`.
3. Bảng định tuyến cho biết đích ở mạng khác, nên máy khách chọn gateway `192.0.2.1`.
4. ARP tìm MAC của gateway; NIC gửi Ethernet frame có MAC đích là gateway và payload là IP packet hướng đến máy chủ.
5. Switch chuyển frame đến router. Router bỏ frame cũ, giảm TTL, tra tuyến và tạo frame mới trên liên kết kế tiếp.
6. Nếu router biên thực hiện NAT, địa chỉ/cổng nguồn có thể được dịch. Các router tiếp theo tiếp tục chuyển packet theo IP.
7. Router gần mạng máy chủ tìm MAC của máy chủ bằng ARP hoặc NDP, đóng packet vào frame cuối và chuyển qua switch đến NIC máy chủ.
8. Hệ điều hành máy chủ tháo các lớp header, TCP đưa byte vào receive buffer của socket kết nối; tiến trình đọc dữ liệu.

**Câu hỏi suy luận:** nếu capture ở máy khách thấy MAC đích là MAC gateway, còn capture tại mạng máy chủ thấy MAC đích là MAC máy chủ, điều đó có mâu thuẫn không? Không. Mỗi frame chỉ mang địa chỉ lớp liên kết cho chặng hiện tại. IP đích của packet vẫn hướng đến máy chủ trong suốt tuyến thông thường, trừ khi có cơ chế dịch địa chỉ hoặc đóng gói khác.

## 16. Ghi nhớ

Một thông điệp đi từ tiến trình này đến tiến trình khác phải đi qua nhiều tầng xử lý. Socket kết nối ứng dụng với TCP hoặc UDP; giao thức vận chuyển dùng cổng để phân phối dữ liệu; IP đưa packet qua các mạng; Ethernet hoặc công nghệ liên kết khác chuyển frame đến next hop. Switch chuyển frame trong mạng cục bộ, router chọn tuyến và đóng gói lại packet trên từng liên kết. Ở đầu nhận, hệ điều hành tháo các lớp đóng gói và phân phối dữ liệu đến đúng socket.

Khi phân tích một kết nối, hãy lần lượt hỏi: tiến trình có gửi đúng dữ liệu không, socket/cổng có đúng không, DNS có phân giải được không, tuyến IP chọn next hop nào, neighbor resolution có thành công không, switch/router/firewall có chuyển tiếp không, và tiến trình nhận có đọc được dữ liệu không. Cách nhìn theo từng chặng và từng lớp giúp khoanh vùng lỗi chính xác hơn.

## Câu hỏi tự kiểm tra

1. Vì sao máy khách ở mạng khác cần biết MAC của gateway thay vì MAC của máy chủ đích?
2. Khi một packet đi qua router, những thông tin nào của frame lớp liên kết được tạo lại?
3. Vì sao địa chỉ IP thường giữ nguyên qua nhiều router trong khi địa chỉ MAC thay đổi theo từng chặng?
4. NAT có thể thay đổi những trường nào trong kết nối IPv4 dùng TCP?
5. TCP cung cấp những cơ chế nào mà IP không đảm bảo?
6. Vì sao một lần gọi `write()` không nhất thiết tạo ra một TCP segment riêng?
7. Nếu kết nối hoạt động với dữ liệu nhỏ nhưng bị treo khi truyền dữ liệu lớn, MTU có thể liên quan như thế nào?

