# ARP với IPv4, Neighbor Discovery với IPv6 và phân giải láng giềng

Khi một máy tính muốn gửi dữ liệu đến một địa chỉ IP trong mạng cục bộ, nó cần biết địa chỉ lớp liên kết của thiết bị nhận để tạo frame Ethernet. IPv4 dùng giao thức **Address Resolution Protocol (ARP)** để tìm địa chỉ MAC tương ứng với địa chỉ IPv4 trên cùng liên kết. IPv6 tích hợp chức năng này vào **Neighbor Discovery Protocol (NDP)**, một nhóm thông điệp ICMPv6 dùng multicast để tìm láng giềng và khám phá router.

Quá trình tìm địa chỉ lớp liên kết được gọi là **phân giải láng giềng** (*neighbor resolution*). Nó kết nối lớp mạng IP với lớp liên kết Ethernet: IP xác định địa chỉ đích và next hop, còn ARP hoặc NDP tìm địa chỉ MAC cần dùng để truyền frame trên liên kết hiện tại.

Một điểm rất quan trọng: máy gửi chỉ phân giải MAC của **next hop trên liên kết trực tiếp**. Nếu địa chỉ IP đích nằm ngoài mạng cục bộ, máy gửi thường tìm MAC của default gateway, không tìm MAC của máy đích ở mạng xa.

## 1. Vì sao cần phân giải địa chỉ IP sang MAC?

Địa chỉ IP và địa chỉ MAC phục vụ hai mục đích khác nhau:

- **Địa chỉ IP** xác định điểm cuối ở lớp mạng và hỗ trợ định tuyến qua nhiều mạng.
- **Địa chỉ MAC** xác định giao diện lớp liên kết trên một phân đoạn Ethernet để switch chuyển frame.

Giả sử máy A có IPv4 192.168.10.10/24 và muốn gửi gói IP đến máy B có IPv4 192.168.10.20/24. Hai máy thuộc cùng subnet. A cần biết MAC của B để đặt vào trường destination MAC của frame Ethernet.

Nếu A muốn gửi đến 192.168.20.30, địa chỉ đó nằm ngoài subnet 192.168.10.0/24. A sẽ gửi gói IP đến router mặc định. Khi đó, frame Ethernet có:

- Destination MAC: MAC của giao diện router trên mạng 192.168.10.0/24.
- Source MAC: MAC của A.
- Payload: gói IP có destination IP vẫn là 192.168.20.30.

Router nhận frame, xử lý gói IP và tạo frame mới trên liên kết tiếp theo. MAC nguồn và MAC đích thay đổi theo từng liên kết; địa chỉ IP nguồn và đích thường được giữ nguyên xuyên suốt quá trình định tuyến, trừ khi có cơ chế như NAT.

## 2. ARP làm việc với IPv4 như thế nào?

**Address Resolution Protocol (ARP)** ánh xạ địa chỉ IPv4 của một thiết bị trên liên kết cục bộ sang địa chỉ lớp liên kết, thường là MAC Ethernet. ARP được đóng gói trực tiếp trong frame Ethernet, không nằm bên trong gói IPv4 thông thường.

Với Ethernet và IPv4, các trường ARP cơ bản gồm:

| Trường | Ý nghĩa |
|---|---|
| Hardware type (HTYPE) | Loại mạng lớp liên kết; Ethernet có giá trị 1 |
| Protocol type (PTYPE) | Loại địa chỉ lớp mạng; IPv4 có giá trị 0x0800 |
| Hardware address length (HLEN) | Độ dài địa chỉ phần cứng; MAC Ethernet là 6 byte |
| Protocol address length (PLEN) | Độ dài địa chỉ giao thức; IPv4 là 4 byte |
| Operation (OPER) | Loại thông điệp; request là 1, reply là 2 |
| Sender hardware/protocol address | MAC và IPv4 của bên gửi |
| Target hardware/protocol address | MAC và IPv4 của bên đích |

### 2.1. ARP Request

Khi A chưa biết MAC của B, A gửi một **ARP Request** hỏi thiết bị nào đang sử dụng IPv4 đích. Frame Ethernet chứa ARP Request thường có destination MAC là địa chỉ broadcast:

    FF:FF:FF:FF:FF:FF

Nội dung ARP Request cho biết:

- Sender MAC: MAC của A.
- Sender IP: IPv4 của A.
- Target IP: IPv4 cần tìm, tức IPv4 của B.
- Target MAC: chưa biết nên thường được đặt bằng các byte 0.

Switch flood frame broadcast ra các cổng khác trong cùng VLAN. Các thiết bị nhận frame kiểm tra Target IP. Thiết bị có địa chỉ IPv4 phù hợp sẽ phản hồi; các thiết bị còn lại thường bỏ qua yêu cầu.

### 2.2. ARP Reply

B gửi **ARP Reply** để thông báo MAC tương ứng với IPv4 mà A đang tìm. Trong trao đổi thông thường, ARP Reply được gửi unicast về MAC của A.

A nhận reply và cập nhật bảng ARP/cache láng giềng:

    192.168.10.20  ->  00:11:22:33:44:55

Sau đó A có thể tạo frame Ethernet unicast gửi đến MAC của B. Những gói tiếp theo không cần thực hiện ARP lại nếu mục cache còn hợp lệ.

### 2.3. Luồng trao đổi tổng quát

    Máy A                         Switch                         Máy B
      |                              |                              |
      |-- ARP Request (broadcast) -->|----------------------------->|
      |                              |                              |
      |                              |<----- ARP Reply (unicast) ---|
      |<--------- ARP Reply ---------|                              |
      |                                                             |
      |------ Ethernet frame đến MAC của B ------------------------>|

Sơ đồ chỉ mô tả trao đổi cơ bản trong cùng VLAN. Nếu có router, proxy ARP hoặc các tính năng bảo mật lớp liên kết, đường đi và người trả lời có thể khác.

## 3. Cache ARP và thời gian lưu kết quả

Nếu mỗi gói IP đều phải gửi ARP Request, mạng sẽ phát sinh nhiều broadcast không cần thiết. Vì vậy, hệ điều hành lưu kết quả phân giải trong **ARP cache** hoặc bảng láng giềng.

Một mục cache thường liên kết:

- Địa chỉ IPv4.
- Địa chỉ MAC đã học.
- Giao diện mạng hoặc phạm vi liên kết.
- Trạng thái và thông tin thời gian liên quan.

Cache có thể được cập nhật khi nhận phản hồi ARP hợp lệ hoặc khi hệ điều hành quan sát được thông tin láng giềng mới theo chính sách của nó. Các mục động thường hết hạn hoặc được xác minh lại sau một khoảng thời gian. Mục tĩnh có thể được cấu hình thủ công và tồn tại theo cấu hình.

Thời gian tồn tại và cách chuyển trạng thái cache khác nhau giữa hệ điều hành. Một mục cũ không nhất thiết bị xóa ngay khi hết thời gian; hệ thống có thể thử xác minh lại trước khi loại bỏ.

### Ví dụ

Giả sử A gửi nhiều gói đến B:

1. Lần đầu, A chưa có mục MAC của B nên gửi ARP Request.
2. B trả lời; A lưu địa chỉ MAC của B.
3. Các gói tiếp theo dùng mục cache để tạo frame unicast.
4. Khi mục cache trở nên cũ, A có thể xác minh lại địa chỉ hoặc thực hiện ARP mới theo chính sách hệ điều hành.

Cache giảm broadcast và độ trễ của những lần gửi tiếp theo. Tuy nhiên, nếu ánh xạ IP–MAC thay đổi mà cache chưa được cập nhật, máy gửi có thể tạm thời gửi frame đến MAC cũ.

## 4. ARP chỉ phân giải trên liên kết cục bộ

ARP không phải giao thức định tuyến và không tìm MAC của một máy bất kỳ trên Internet. Nó chỉ giải quyết địa chỉ lớp liên kết trên phân đoạn mạng mà máy gửi đang tham gia.

Ví dụ:

| Máy gửi | IP đích | Quyết định | MAC cần phân giải |
|---|---|---|---|
| 192.168.10.10/24 | 192.168.10.20 | Cùng subnet | MAC của 192.168.10.20 |
| 192.168.10.10/24 | 192.168.20.30 | Khác subnet | MAC của default gateway |

Quyết định cùng subnet hay khác subnet dựa trên địa chỉ IP và subnet mask/prefix. Nếu đích ở mạng khác, bảng định tuyến xác định next hop; ARP chỉ tìm MAC của next hop đó trên giao diện ra.

Điều này cũng đúng với IPv6 NDP: địa chỉ MAC được tìm cho láng giềng trực tiếp trên liên kết, thường là host đích nếu cùng link hoặc router next hop nếu đích ở xa.

## 5. Các dạng ARP thường gặp

Ngoài Request và Reply thông thường, một số tình huống sử dụng ARP theo cách đặc biệt.

### Gratuitous ARP và ARP Announcement

**Gratuitous ARP** là ARP Request hoặc Reply được gửi để thông báo hay kiểm tra một ánh xạ địa chỉ của chính thiết bị gửi, thường không phải để trả lời một yêu cầu vừa nhận.

Các mục đích phổ biến:

- Thông báo rằng một địa chỉ IPv4 hiện được gắn với MAC mới, chẳng hạn sau khi máy ảo hoặc máy chủ dự phòng tiếp quản địa chỉ.
- Giúp các thiết bị lân cận cập nhật cache.
- Phát hiện xung đột địa chỉ IPv4 trong một số quy trình cấu hình địa chỉ.

Trong quy trình IPv4 Address Conflict Detection được mô tả trong RFC 5227, thiết bị có thể gửi **ARP Probe** trước khi sử dụng địa chỉ. Probe dùng địa chỉ sender IP 0.0.0.0 để hỏi xem địa chỉ mục tiêu đã có ai sử dụng chưa. Sau khi xác nhận không có xung đột theo quy trình, thiết bị có thể gửi ARP Announcement để thông báo việc sử dụng địa chỉ.

Các thuật ngữ Gratuitous ARP, ARP Probe và ARP Announcement có quan hệ nhưng không phải lúc nào cũng được dùng thay thế hoàn toàn cho nhau. Cần xem định dạng và mục đích cụ thể của thông điệp.

### Proxy ARP

**Proxy ARP** cho phép một router trả lời ARP thay cho một địa chỉ IPv4 khác. Router quảng bá MAC của chính nó như thể MAC đó có thể được dùng để gửi đến địa chỉ đích. Sau khi nhận frame, router định tuyến gói IP đến nơi phù hợp.

Proxy ARP có thể giúp các host giao tiếp trong một số thiết kế mạng mà không cần cấu hình gateway theo cách thông thường. Tuy nhiên, nó làm mờ ranh giới giữa các subnet và có thể khiến việc chẩn đoán mạng khó hơn. Chỉ nên dùng khi hiểu rõ phạm vi và tác động của nó.

## 6. IPv6 Neighbor Discovery Protocol (NDP)

IPv6 không dùng ARP. Thay vào đó, **Neighbor Discovery Protocol (NDP)** sử dụng thông điệp ICMPv6 để thực hiện phân giải địa chỉ lớp liên kết và nhiều chức năng quản lý láng giềng khác.

NDP được định nghĩa chủ yếu trong RFC 4861 và sử dụng ICMPv6. Các thông điệp quan trọng:

| ICMPv6 type | Tên | Chức năng chính |
|---:|---|---|
| 133 | Router Solicitation (RS) | Host hỏi router trên liên kết để nhận thông tin cấu hình |
| 134 | Router Advertisement (RA) | Router quảng bá sự hiện diện và thông tin cấu hình mạng |
| 135 | Neighbor Solicitation (NS) | Tìm địa chỉ lớp liên kết của láng giềng hoặc kiểm tra trùng địa chỉ |
| 136 | Neighbor Advertisement (NA) | Trả lời NS hoặc quảng bá thông tin láng giềng |
| 137 | Redirect | Router gợi ý next hop tốt hơn cho một đích cụ thể |

NDP dùng địa chỉ multicast thay cho broadcast Ethernet phổ quát. IPv6 không có broadcast ở lớp mạng; multicast giúp gửi truy vấn đến đúng nhóm thiết bị cần nhận.

Các thông điệp Neighbor Discovery phải được gửi với IPv6 Hop Limit bằng 255. Thiết bị nhận kiểm tra giá trị này và loại bỏ thông điệp có Hop Limit khác 255. Quy tắc giúp xác nhận thông điệp NDP không được chuyển tiếp từ một liên kết khác đến như thể nó được tạo ngay trên liên kết cục bộ.

## 7. Neighbor Solicitation và Neighbor Advertisement

### 7.1. Neighbor Solicitation để phân giải địa chỉ

Khi host A muốn gửi gói IPv6 đến B trên cùng liên kết nhưng chưa biết MAC của B, A gửi **Neighbor Solicitation (NS)** đến địa chỉ solicited-node multicast tương ứng với địa chỉ IPv6 đích.

Địa chỉ solicited-node multicast có dạng:

    FF02::1:FFxx:xxxx

Phần 24 bit cuối được lấy từ 24 bit thấp của địa chỉ IPv6 đích. Địa chỉ multicast Ethernet tương ứng thường có dạng:

    33:33:FF:xx:xx:xx

Nhờ vậy, switch chuyển frame multicast đến các cổng thuộc nhóm tương ứng thay vì broadcast đến toàn bộ thiết bị trong VLAN. Nhiều địa chỉ IPv6 có thể ánh xạ vào cùng một solicited-node multicast group do chỉ dùng 24 bit cuối, nên thiết bị nhận NS vẫn phải kiểm tra Target Address bên trong thông điệp.

NS thường chứa:

- Địa chỉ IPv6 đích cần phân giải trong trường Target Address.
- Source Link-Layer Address option nếu nguồn có địa chỉ IPv6 phù hợp và thông điệp không dùng địa chỉ nguồn unspecified.
- Các trường ICMPv6 và checksum theo định dạng NDP.

### 7.2. Neighbor Advertisement trả lời

Thiết bị sở hữu địa chỉ IPv6 đích gửi **Neighbor Advertisement (NA)** để thông báo địa chỉ lớp liên kết của nó. NA có thể được gửi unicast cho bên hỏi hoặc multicast tùy cờ và tình huống.

NA thường mang Target Link-Layer Address option, chứa MAC của thiết bị trả lời. Máy hỏi cập nhật neighbor cache rồi gửi các frame tiếp theo đến MAC đã học.

### 7.3. Luồng phân giải láng giềng IPv6

    Host A                         Switch                         Host B
      |                              |                              |
      |-- NS (solicited multicast) ->|----------------------------->|
      |                              |                              |
      |                              |<------ NA -------------------|
      |<------------- NA ------------|                              |
      |                                                             |
      |------- Ethernet frame đến MAC của B ----------------------->|

NDP không dùng ARP Request broadcast. Việc dùng solicited-node multicast thu hẹp phạm vi nhận truy vấn, dù một số thiết bị có thể cùng tham gia nhóm multicast đó.

## 8. Duplicate Address Detection (DAD)

Trước khi sử dụng một địa chỉ IPv6 unicast, host thường thực hiện **Duplicate Address Detection (DAD)** để kiểm tra xem địa chỉ đó đã được thiết bị khác trên cùng liên kết sử dụng hay chưa.

Quy trình khái quát:

1. Host chuẩn bị địa chỉ IPv6 ở trạng thái tentative (đang kiểm tra).
2. Host gửi Neighbor Solicitation với địa chỉ nguồn IPv6 unspecified (::), Target Address là địa chỉ đang kiểm tra.
3. Nếu nhận được Neighbor Solicitation hoặc Neighbor Advertisement cho biết địa chỉ đang được một thiết bị khác sử dụng, host phát hiện xung đột.
4. Nếu không nhận được phản hồi xung đột trong thời gian chờ theo quy định, host có thể chuyển địa chỉ sang trạng thái sử dụng.

Trong DAD, NS được gửi đến solicited-node multicast của địa chỉ đang kiểm tra. Vì địa chỉ nguồn là ::, thông điệp không chứa Source Link-Layer Address option theo quy tắc NDP.

DAD giúp phát hiện nhiều trường hợp trùng địa chỉ trên cùng link, nhưng không phải cơ chế bảo đảm tuyệt đối trước mọi lỗi hoặc hành vi độc hại. Việc mất gói, thiết bị không tuân thủ NDP hoặc các điều kiện mạng bất thường vẫn có thể ảnh hưởng kết quả.

IPv4 cũng có cơ chế phát hiện xung đột địa chỉ qua ARP Probe/Announcement theo RFC 5227. Cách trao đổi và định dạng khác IPv6 DAD, dù mục tiêu chung đều là tránh dùng địa chỉ đã bị chiếm trên liên kết.

## 9. Router Discovery và thông tin cấu hình IPv6

NDP không chỉ phân giải địa chỉ IP sang MAC. Nó còn giúp host tìm router và nhận một số thông tin cấu hình trên liên kết.

### Router Solicitation (RS)

Khi một host vừa kết nối mạng, nó có thể gửi RS đến nhóm multicast all-routers:

    FF02::2

RS yêu cầu các router trên liên kết gửi thông tin quảng bá sớm thay vì đợi chu kỳ RA định kỳ tiếp theo.

### Router Advertisement (RA)

Router gửi RA đến nhóm all-nodes:

    FF02::1

hoặc gửi unicast đến host yêu cầu. RA có thể chứa:

- Prefix và các cờ cho biết host có thể tự cấu hình địa chỉ bằng SLAAC hay cần DHCPv6.
- Thời gian sống và thông tin router mặc định.
- MTU của liên kết.
- Một số tham số phục vụ cấu hình và hoạt động IPv6.

NDP vì vậy kết hợp phân giải láng giềng với khám phá router, khám phá prefix và tham số liên kết. RA không phải bản thân gói DHCPv6; hai cơ chế có thể phối hợp trong quá trình cấu hình địa chỉ.

### Redirect

Router có thể gửi thông điệp Redirect để báo cho host rằng có next hop tốt hơn cho một đích cụ thể trên cùng liên kết. Host có thể cập nhật thông tin đích/next hop theo quy tắc NDP. Redirect cần được kiểm tra cẩn thận vì thông điệp giả mạo có thể thay đổi đường gửi của host.

## 10. Neighbor cache và Neighbor Unreachability Detection

IPv6 duy trì **neighbor cache** để lưu ánh xạ địa chỉ IPv6 sang địa chỉ lớp liên kết, tương tự vai trò của ARP cache trong IPv4. NDP còn có cơ chế **Neighbor Unreachability Detection (NUD)** để kiểm tra xem láng giềng đã học còn có thể tiếp cận hay không.

Các trạng thái NUD thường gặp theo mô hình RFC 4861:

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| INCOMPLETE | Đang chờ phản hồi cho quá trình phân giải địa chỉ |
| REACHABLE | Gần đây đã có xác nhận rằng láng giềng có thể tiếp cận |
| STALE | Mục đã cũ; chưa có bằng chứng mới về khả năng tiếp cận |
| DELAY | Đang chờ một khoảng thời gian trước khi gửi probe xác minh |
| PROBE | Đang gửi probe để kiểm tra khả năng tiếp cận |

Nếu không thể phân giải địa chỉ hoặc xác minh láng giềng sau số lần thử theo quy định, mục có thể chuyển sang trạng thái lỗi hoặc bị xóa tùy hệ điều hành. Linux còn hiển thị các trạng thái và cờ riêng như FAILED, PERMANENT, NOARP hoặc các trạng thái nội bộ khác; không nên coi danh sách trạng thái trong lệnh hệ điều hành là hoàn toàn trùng với tên trạng thái RFC.

NUD có thể dùng xác nhận từ các giao thức tầng cao, chẳng hạn TCP, hoặc gửi Neighbor Solicitation để kiểm tra. Vì thế, một mục STALE không nhất thiết có nghĩa láng giềng đã chết; nó chỉ cho biết thông tin xác nhận đã cũ.

## 11. So sánh ARP và NDP

| Tiêu chí | ARP với IPv4 | NDP với IPv6 |
|---|---|---|
| Mục tiêu phân giải | IPv4 sang địa chỉ MAC trên link | IPv6 sang địa chỉ lớp liên kết trên link |
| Cách đóng gói | ARP trực tiếp trong frame lớp liên kết | ICMPv6 trong gói IPv6 |
| Cơ chế tìm kiếm phổ biến | ARP Request broadcast | Neighbor Solicitation đến solicited-node multicast |
| Phản hồi | ARP Reply | Neighbor Advertisement |
| Cache | ARP cache/bảng láng giềng | Neighbor cache |
| Kiểm tra khả năng tiếp cận | Cơ chế và hành vi cache tùy hệ điều hành | NUD được định nghĩa trong NDP |
| Phát hiện trùng địa chỉ | ARP Probe/Announcement theo cơ chế IPv4 ACD | Duplicate Address Detection |
| Khám phá router | Không thuộc chức năng ARP | RS và RA |
| Chuyển hướng next hop | Không thuộc chức năng ARP | Redirect |
| Bảo mật cơ bản | Không có xác thực mật mã tích hợp trong ARP | NDP cơ bản cũng không tự cung cấp xác thực mật mã đầy đủ |

NDP có phạm vi chức năng rộng hơn ARP. ARP tập trung vào phân giải IPv4 sang địa chỉ lớp liên kết; NDP còn đảm nhiệm router discovery, prefix discovery, DAD, redirect và neighbor reachability.

## 12. Bảo mật: ARP spoofing và tấn công NDP

### ARP spoofing hoặc ARP poisoning

ARP truyền thống không có cơ chế xác thực mật mã để chứng minh một thông điệp reply thật sự đến từ chủ sở hữu địa chỉ IPv4. Kẻ tấn công cùng mạng lớp 2 có thể gửi ARP Reply giả, tuyên bố rằng IPv4 của gateway hoặc máy khác ánh xạ đến MAC của kẻ tấn công.

Nếu máy nạn nhân cập nhật cache theo thông tin giả, lưu lượng có thể bị chuyển qua thiết bị tấn công. Từ đó có thể xảy ra:

- **Man-in-the-middle:** kẻ tấn công đứng giữa hai bên và chuyển tiếp hoặc sửa lưu lượng.
- **DoS:** lưu lượng bị chuyển đến MAC không tồn tại hoặc thiết bị không chuyển tiếp.
- **Nghe lén hoặc thay đổi dữ liệu:** nếu giao thức ứng dụng không mã hóa và xác thực đầu cuối.

### Biện pháp giảm rủi ro IPv4

- **Dynamic ARP Inspection (DAI):** switch kiểm tra ARP trên các cổng không tin cậy dựa trên cơ sở dữ liệu binding, thường được tạo từ DHCP snooping. Với thiết bị dùng IP tĩnh, có thể cần ARP ACL hoặc cấu hình binding phù hợp.
- **DHCP snooping:** tạo thông tin liên kết giữa IP, MAC, VLAN và cổng cho các lease DHCP; dữ liệu này có thể được DAI sử dụng.
- **Port security và phân đoạn VLAN:** hạn chế thiết bị được phép kết nối và giảm phạm vi ảnh hưởng.
- **Mã hóa và xác thực đầu cuối:** TLS hoặc giao thức an toàn tương đương giảm khả năng đọc/sửa nội dung ngay cả khi lưu lượng bị chuyển hướng.
- **Giám sát ARP bất thường:** phát hiện nhiều ánh xạ thay đổi, ARP Reply không mong đợi hoặc MAC flapping.

Các tính năng như DAI phụ thuộc khả năng switch và cấu hình mạng. DHCP snooping không tự động bảo vệ mọi địa chỉ tĩnh nếu không có binding hoặc ACL phù hợp.

### Tấn công NDP và RA giả mạo

NDP cơ bản cũng không tự bảo đảm mọi thông điệp đều được xác thực. Kẻ tấn công cùng link có thể gửi Neighbor Advertisement giả để đầu độc neighbor cache, hoặc gửi Router Advertisement giả để khiến host chọn router mặc định hay prefix không mong muốn.

Biện pháp bảo vệ có thể gồm:

- **RA Guard:** switch lọc Router Advertisement trên các cổng không được phép làm router, theo chính sách và khả năng kiểm tra gói của thiết bị.
- **IPv6 Neighbor Discovery Inspection hoặc cơ chế tương đương:** kiểm tra thông điệp NDP dựa trên thông tin binding và chính sách mạng nếu nền tảng hỗ trợ.
- **SEND (Secure Neighbor Discovery):** mở rộng NDP với cơ chế xác thực mật mã, nhưng mức triển khai thực tế còn hạn chế.
- **Phân đoạn mạng, kiểm soát cổng và giám sát:** giới hạn ai có thể gửi thông điệp điều khiển và phát hiện thay đổi bất thường.
- **Bảo vệ lớp ứng dụng:** dùng TLS và xác thực đầu cuối để giảm tác động khi lớp liên kết bị thao túng.

RA Guard cần được cấu hình đúng để tránh bỏ sót thông điệp giả mạo hoặc chặn nhầm router hợp lệ. Một số kiểu tấn công có thể khai thác extension header hoặc cách phân mảnh gói; khả năng xử lý phụ thuộc phiên bản và cách triển khai thiết bị.

## 13. Quan sát ARP và neighbor cache

Có thể dùng công cụ hệ điều hành để xem thông tin phân giải láng giềng.

### Linux

    # Xem bảng láng giềng IPv4 và IPv6
    ip neigh show

    # Chỉ xem thông tin IPv4 trên giao diện eth0
    ip neigh show dev eth0

    # Xem neighbor cache IPv6
    ip -6 neigh show

    # Xem thông điệp ARP trong lúc tạo lưu lượng
    sudo tcpdump -ni eth0 arp

    # Xem các thông điệp ICMPv6, bao gồm NDP
    sudo tcpdump -ni eth0 icmp6

### Windows

    # Xem ARP cache IPv4
    arp -a

    # Xem bảng neighbor IPv6
    netsh interface ipv6 show neighbors

    # Xem cấu hình địa chỉ và giao diện
    ipconfig /all

Tên giao diện và quyền chạy lệnh có thể khác nhau. Một số lệnh bắt gói cần quyền quản trị. Kết quả hiển thị là trạng thái tại thời điểm quan sát; mục cache có thể thay đổi ngay sau đó.

### Quy trình chẩn đoán khi không liên lạc được với một host

1. Kiểm tra địa chỉ IP, subnet mask/prefix và giao diện mạng của máy gửi.
2. Xác định IP đích cùng link hay khác subnet.
3. Nếu cùng link, kiểm tra cache ARP hoặc neighbor cache có MAC tương ứng không.
4. Nếu khác subnet, kiểm tra route và địa chỉ next hop; xác minh MAC của gateway trên giao diện ra.
5. Bắt gói để xem ARP Request/Reply hoặc NS/NA có được gửi và nhận không.
6. Kiểm tra VLAN, switch port, firewall và các chính sách bảo vệ ARP/NDP.
7. Nếu có phản hồi nhưng giao tiếp vẫn thất bại, kiểm tra các lớp tiếp theo như IP routing, firewall và dịch vụ ứng dụng.

Không nên kết luận lỗi ARP/NDP chỉ vì ping thất bại. ICMP có thể bị lọc, route có thể sai hoặc dịch vụ đích có thể không phản hồi dù phân giải MAC đã thành công.

## 14. Ví dụ tổng hợp: gửi dữ liệu đến máy cùng mạng và máy ở mạng khác

Giả sử máy A có:

    IPv4: 192.168.10.10/24
    Gateway: 192.168.10.1
    MAC: AA:AA:AA:AA:AA:AA

Máy B có:

    IPv4: 192.168.10.20/24
    MAC: BB:BB:BB:BB:BB:BB

Máy C nằm ở mạng khác:

    IPv4: 192.168.20.30/24

**Khi A gửi đến B:**

1. A xác định 192.168.10.20 thuộc cùng subnet.
2. Nếu chưa có cache, A gửi ARP Request broadcast hỏi MAC của 192.168.10.20.
3. B gửi ARP Reply chứa MAC BB:BB:BB:BB:BB:BB.
4. A gửi frame đến MAC của B; gói IP bên trong có đích 192.168.10.20.

**Khi A gửi đến C:**

1. A xác định 192.168.20.30 không thuộc subnet cục bộ.
2. Bảng định tuyến chọn default gateway 192.168.10.1 làm next hop.
3. Nếu chưa có cache cho gateway, A gửi ARP Request hỏi MAC của 192.168.10.1.
4. Router trả lời bằng MAC của giao diện cục bộ.
5. A gửi frame đến MAC router; gói IP bên trong vẫn có đích 192.168.20.30.
6. Router định tuyến gói đến mạng tiếp theo và tạo frame mới trên liên kết kế tiếp.

Với IPv6, hai tình huống tương tự dùng neighbor cache và NS/NA để tìm MAC của host cùng link hoặc router next hop. Nếu chưa có thông tin router, host có thể dùng RS/RA để khám phá router mặc định.

## 15. Những nhầm lẫn thường gặp

- **ARP không tìm MAC của máy ở mạng xa.** Máy gửi phân giải MAC của next hop trên liên kết trực tiếp, thường là default gateway.
- **ARP không nằm trong gói IPv4 thông thường.** ARP được đóng gói trực tiếp trong frame lớp liên kết.
- **NDP không phải tên khác của ARP.** NDP dùng ICMPv6 và còn thực hiện router discovery, DAD, redirect và NUD.
- **IPv6 không dùng broadcast.** NDP sử dụng multicast như solicited-node multicast để tìm láng giềng.
- **Neighbor cache STALE không đồng nghĩa thiết bị đã chết.** Nó chỉ cho biết thông tin xác nhận đã cũ và có thể cần kiểm tra lại.
- **ARP Reply giả có thể làm sai cache.** ARP truyền thống không xác thực mật mã nguồn thông điệp.
- **RA giả có thể ảnh hưởng cấu hình IPv6.** Cần kiểm soát cổng được phép gửi Router Advertisement.
- **Ping thất bại chưa đủ kết luận phân giải láng giềng lỗi.** Cần kiểm tra route, cache, gói điều khiển và chính sách lọc.

## 16. Tự kiểm tra

1. Vì sao máy gửi cần địa chỉ MAC dù đã biết địa chỉ IP đích?
2. ARP Request và ARP Reply khác nhau ở vai trò và địa chỉ Ethernet đích như thế nào?
3. Vì sao máy gửi đến một IP ở subnet khác lại ARP cho default gateway?
4. ARP cache giúp giảm lưu lượng broadcast ra sao?
5. Gratuitous ARP, ARP Probe và Proxy ARP phục vụ những mục đích nào?
6. Neighbor Solicitation dùng solicited-node multicast để tìm MAC như thế nào?
7. Duplicate Address Detection kiểm tra điều gì trước khi host dùng địa chỉ IPv6?
8. Router Solicitation và Router Advertisement hỗ trợ host khám phá router ra sao?
9. Neighbor Unreachability Detection phân biệt REACHABLE và STALE như thế nào?
10. ARP spoofing và RA giả mạo có thể gây hậu quả gì, và DAI/RA Guard giúp giảm rủi ro ra sao?

Khi trả lời được các câu hỏi này, người học có thể mô tả chính xác cách IPv4 dùng ARP và IPv6 dùng NDP để tìm địa chỉ lớp liên kết, xác định đúng next hop, đọc được trạng thái neighbor cache và nhận diện các nguy cơ bảo mật trong quá trình phân giải láng giềng.
