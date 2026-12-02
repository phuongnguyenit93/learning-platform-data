# DHCP, cấu hình tự động IPv6 và thiết lập địa chỉ mạng

Một thiết bị muốn trao đổi dữ liệu qua mạng IP cần có địa chỉ phù hợp với mạng đang kết nối, biết cách gửi gói tin đến mạng khác và có thông tin cần thiết để tìm dịch vụ như DNS. Những thông tin này có thể được cấu hình thủ công hoặc cấp tự động. Trong mạng IPv4, DHCP là cơ chế phổ biến để cấp địa chỉ và các tham số mạng. Trong IPv6, thiết bị có thể tự tạo địa chỉ bằng SLAAC, nhận thông tin bổ sung qua DHCPv6 hoặc kết hợp cả hai.

Bài học này giải thích cách một máy trạm nhận cấu hình mạng, cách router quảng bá prefix IPv6, cách thiết bị kiểm tra địa chỉ trùng và cách chẩn đoán khi cấu hình tự động không hoạt động. Các ví dụ sử dụng dải địa chỉ dành cho tài liệu như 192.0.2.0/24 và 2001:db8::/32; không dùng các địa chỉ này làm cấu hình cho mạng Internet thực tế.

## 1. Những thông tin cần có để một thiết bị tham gia mạng IP

Một giao diện mạng có thể cần các tham số sau:

- **Địa chỉ IP và prefix:** xác định địa chỉ của giao diện và phần mạng mà địa chỉ thuộc về. Với IPv4, prefix thường được viết dưới dạng CIDR như /24 hoặc subnet mask như 255.255.255.0. Với IPv6, prefix thường được viết như /64.
- **Default gateway:** router tiếp theo mà thiết bị gửi gói tin khi đích không nằm trên các mạng được kết nối trực tiếp.
- **DNS resolver:** máy chủ phân giải tên miền thành địa chỉ IP và có thể cung cấp các loại bản ghi khác.
- **Thời hạn sử dụng:** trong cấu hình động, địa chỉ hoặc prefix có thể đi kèm lease hay lifetime để thiết bị biết khi nào cần gia hạn hoặc ngừng sử dụng.
- **Các tham số vận hành khác:** chẳng hạn domain search list, MTU hoặc máy chủ thời gian, tùy giao thức và chính sách mạng.

Ví dụ một máy trạm trong mạng IPv4 có thể được cấu hình như sau:

| Tham số | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| IPv4 address | 192.0.2.25 | Địa chỉ của máy |
| Prefix | /24 | Mạng cục bộ là 192.0.2.0/24 |
| Default gateway | 192.0.2.1 | Router để đi ra mạng khác |
| DNS resolver | 192.0.2.53 | Máy chủ phân giải tên |

Nếu máy chỉ có địa chỉ IP mà thiếu default route, nó có thể giao tiếp với một số thiết bị cùng mạng nhưng không biết gửi gói tin đến mạng bên ngoài qua đâu. Nếu thiếu DNS, truy cập bằng địa chỉ IP vẫn có thể hoạt động trong khi truy cập bằng tên miền thất bại.

### 1.1. Cấu hình thủ công và cấu hình tự động

**Cấu hình thủ công (static configuration)** đặt các tham số trực tiếp trên thiết bị hoặc qua hệ thống quản lý cấu hình. Cách này phù hợp với router, máy chủ, thiết bị hạ tầng và những nơi cần địa chỉ ổn định. Người quản trị phải quản lý tránh trùng địa chỉ, đồng bộ gateway, DNS và prefix giữa các thiết bị.

**Cấu hình tự động (dynamic configuration)** để thiết bị nhận thông tin từ máy chủ hoặc router. DHCPv4 và DHCPv6 cấp tham số theo chính sách; SLAAC cho phép thiết bị tự tạo địa chỉ IPv6 dựa trên prefix được router quảng bá.

Cấu hình tự động giảm thao tác thủ công và hỗ trợ quản lý tập trung. Tuy vậy, nó phụ thuộc vào máy chủ, relay, router advertisement, VLAN, chính sách bảo mật và thời hạn lease. Một thiết bị có thể giữ cấu hình cũ trong một khoảng thời gian sau khi máy chủ hoặc đường truyền gặp sự cố, nên việc kiểm tra trạng thái lease và route rất quan trọng.

## 2. DHCPv4: cấp địa chỉ động cho IPv4

### 2.1. Vai trò của DHCP

Dynamic Host Configuration Protocol phiên bản 4 (DHCPv4) cho phép máy khách nhận địa chỉ IPv4 và các tham số cấu hình từ máy chủ DHCP. Máy chủ thường quản lý một pool địa chỉ cho từng subnet, đồng thời có thể cấp các option như subnet mask, router, DNS resolver, domain name và thời hạn lease.

DHCPv4 sử dụng UDP:

| Thành phần | Cổng UDP |
|---|---:|
| DHCP server | 67 |
| DHCP client | 68 |

Khi máy khách chưa có địa chỉ IPv4, nó thường gửi broadcast trên mạng cục bộ vì chưa biết địa chỉ máy chủ DHCP. Router không tự động chuyển tiếp broadcast này sang subnet khác. Muốn máy khách ở subnet khác sử dụng máy chủ DHCP tập trung, mạng thường cần DHCP relay agent.

### 2.2. Chu trình DORA

Quy trình cấp lease cơ bản thường được mô tả bằng bốn thông điệp DORA:

1. **Discover:** máy khách phát DHCPDISCOVER để tìm máy chủ.
2. **Offer:** một hoặc nhiều máy chủ gửi DHCPOFFER, đề nghị địa chỉ và các tham số.
3. **Request:** máy khách gửi DHCPREQUEST để chọn một đề nghị và thông báo máy chủ được chọn.
4. **Acknowledge:** máy chủ được chọn gửi DHCPACK để xác nhận lease và cấu hình.

Sơ đồ trao đổi điển hình trong cùng một subnet:

    DHCP client                         DHCP server
         |                                   |
         |------ DHCPDISCOVER (broadcast) -->|
         |                                   |
         |<--------- DHCPOFFER --------------|
         |                                   |
         |------ DHCPREQUEST (broadcast) --->|
         |                                   |
         |<---------- DHCPACK ---------------|
         |                                   |
         |       Sử dụng địa chỉ lease       |

Các thông điệp có thể được truyền bằng broadcast hoặc unicast tùy trạng thái máy khách, cờ trong gói và khả năng của mạng. DORA mô tả luồng phổ biến khi máy khách cần thuê một địa chỉ mới; các tình huống khởi động lại với lease cũ hoặc gia hạn lease có thể bỏ qua một số bước.

DHCPREQUEST trong giai đoạn chọn máy chủ thường được broadcast để các máy chủ đã gửi offer biết máy khách chọn đề nghị nào. Các máy chủ không được chọn có thể thu hồi đề nghị đã dành tạm thời.

### 2.3. Lease và gia hạn địa chỉ

Địa chỉ DHCPv4 được cấp theo lease, tức quyền sử dụng địa chỉ trong một khoảng thời gian. Máy khách phải gia hạn trước khi lease hết hạn nếu muốn tiếp tục dùng địa chỉ.

DHCPv4 thường dùng hai mốc thời gian:

- **T1 (renewal time):** máy khách bắt đầu yêu cầu gia hạn với máy chủ đã cấp lease, thường bằng unicast. Nếu máy chủ còn khả dụng, nó có thể gửi DHCPACK để kéo dài lease.
- **T2 (rebinding time):** nếu chưa gia hạn được ở T1, máy khách chuyển sang giai đoạn rebinding và có thể broadcast DHCPREQUEST để tìm bất kỳ máy chủ phù hợp nào có thể gia hạn lease.

Nếu máy chủ không phản hồi và lease hết hạn, máy khách phải ngừng sử dụng địa chỉ đó rồi bắt đầu quá trình cấu hình lại. Trong nhiều triển khai, T1 thường được đặt khoảng 50% lease và T2 khoảng 87,5% lease khi máy chủ không cung cấp giá trị khác. Đây là các mốc mặc định thường gặp, không phải thời điểm cố định cho mọi cấu hình.

Chu kỳ trạng thái khái quát:

    BOUND
      |
      | đến T1
      v
    RENEWING ---- DHCPACK ----> BOUND (lease mới)
      |
      | đến T2 nếu chưa gia hạn
      v
    REBINDING ---- DHCPACK ---> BOUND (lease mới)
      |
      | lease hết hạn
      v
    cấu hình lại địa chỉ

Máy khách có thể gửi DHCPRELEASE khi chủ động nhường địa chỉ, chẳng hạn trước khi ngắt kết nối. Không phải mọi lần tắt máy đều gửi release; lease vẫn có thể tồn tại đến khi hết hạn.

### 2.4. Pool, reservation và DHCP options

Quản trị viên thường cấu hình một scope hoặc pool cho mỗi subnet. Ví dụ:

- Subnet: 192.0.2.0/24.
- Gateway: 192.0.2.1.
- DNS: 192.0.2.53.
- Pool động: 192.0.2.100 đến 192.0.2.199.
- Các địa chỉ hạ tầng và máy chủ được loại khỏi pool động.

Một **reservation** gắn một địa chỉ cụ thể với định danh máy khách, thường dựa trên MAC address hoặc client identifier. Reservation vẫn sử dụng DHCP để cấp cấu hình, nhưng địa chỉ được giữ ổn định theo chính sách. Điều này khác với việc tự đặt địa chỉ tĩnh trên thiết bị.

Các option quan trọng:

| Option | Nội dung |
|---|---|
| 1 | Subnet mask |
| 3 | Router/default gateway |
| 6 | DNS server |
| 15 | Domain name |
| 51 | IP address lease time |
| 53 | DHCP message type |
| 54 | DHCP server identifier |
| 58, 59 | T1 và T2 |

Không phải mọi máy chủ đều gửi mọi option. Máy khách cần xử lý cấu hình theo các option thực sự nhận được và chính sách của hệ điều hành.

### 2.5. DHCP relay giữa các subnet

DHCP relay giúp chuyển yêu cầu DHCP từ subnet của máy khách đến máy chủ ở subnet khác. Relay nhận broadcast trên giao diện client, chuyển tiếp thông điệp đến máy chủ và cung cấp thông tin về subnet nguồn, thường qua trường giaddr hoặc các thông tin relay tương ứng.

Máy chủ dùng thông tin này để chọn đúng scope. Phản hồi được relay chuyển lại về subnet của máy khách. Vì vậy, nếu một VLAN không nhận được địa chỉ, cần kiểm tra cả relay và đường đi đến máy chủ chứ không chỉ kiểm tra máy chủ DHCP.

Relay không phải router chuyển tiếp mọi broadcast tùy ý. Nó thực hiện chức năng cụ thể cho giao thức DHCP và cần được cấu hình đúng giao diện, địa chỉ máy chủ và chính sách bảo mật.

### 2.6. Xử lý địa chỉ trùng và lỗi cấp phát

Nếu máy khách phát hiện địa chỉ được cấp đã được một thiết bị khác sử dụng, nó có thể gửi DHCPDECLINE để báo máy chủ rằng địa chỉ đó có xung đột. Máy chủ có thể tạm loại địa chỉ khỏi pool để điều tra. Cách phát hiện và xử lý xung đột phụ thuộc vào client, server và môi trường mạng.

Các nguyên nhân phổ biến của lỗi DHCPv4:

- Không có DHCPDISCOVER đến được máy chủ do sai VLAN, cáp, Wi-Fi hoặc broadcast bị chặn.
- DHCP relay sai địa chỉ, thiếu helper hoặc relay đặt ở interface không đúng.
- Pool đã hết địa chỉ hoặc subnet mask của scope không phù hợp.
- Có máy chủ DHCP không được phép cấp địa chỉ trên cùng mạng.
- DHCP snooping hoặc ACL chặn gói tin hợp lệ.
- Máy khách giữ lease cũ, định danh client thay đổi hoặc cấu hình giao diện bị lỗi.

Một địa chỉ tự gán trong dải 169.254.0.0/16 thường là IPv4 link-local (APIPA). Nó cho phép một số giao tiếp trong cùng liên kết khi không nhận được cấu hình DHCP, nhưng không thay thế gateway để truy cập các mạng IP khác.

## 3. IPv6: địa chỉ, prefix và các cơ chế tự cấu hình

### 3.1. Các loại địa chỉ cần nhận biết

IPv6 dùng địa chỉ 128 bit và có nhiều loại địa chỉ phục vụ các phạm vi khác nhau:

- **Global unicast:** địa chỉ có thể được định tuyến toàn cục, tùy prefix được cấp và chính sách mạng.
- **Link-local:** thường thuộc dải fe80::/10, dùng trên một liên kết để trao đổi Neighbor Discovery, Router Advertisement và một số giao thức điều khiển. Router không chuyển tiếp gói link-local sang liên kết khác.
- **Unique local address (ULA):** thuộc fc00::/7, thường dùng trong phạm vi nội bộ và không được định tuyến trên Internet công cộng theo thiết kế thông thường.
- **Multicast:** gửi đến một nhóm giao diện; IPv6 dùng multicast thay cho broadcast.
- **Loopback:** ::1, đại diện cho chính thiết bị.

Một giao diện IPv6 thường có nhiều địa chỉ cùng lúc, chẳng hạn một link-local và một hoặc nhiều global unicast hoặc ULA. Địa chỉ có thể có trạng thái tentative, preferred, deprecated hoặc invalid tùy quá trình kiểm tra và lifetime.

Prefix IPv6 xác định phần mạng. Trong mạng LAN dùng SLAAC, prefix /64 rất phổ biến vì 64 bit còn lại thường được dùng làm interface identifier. Không nên mặc định mọi loại mạng IPv6 đều phải dùng /64; prefix phù hợp phụ thuộc mục đích, thiết kế subnet và giao thức được sử dụng.

### 3.2. Neighbor Discovery và Router Advertisement

IPv6 sử dụng ICMPv6 Neighbor Discovery Protocol (NDP) để tìm router, xác định thiết bị trên cùng liên kết và kiểm tra khả năng tiếp cận hàng xóm. Các thông điệp quan trọng gồm:

- **Router Solicitation (RS):** host hỏi router trên liên kết để nhận thông tin cấu hình sớm.
- **Router Advertisement (RA):** router quảng bá sự hiện diện, thời gian sống của router, prefix, các cờ cấu hình và một số tham số mạng.
- **Neighbor Solicitation (NS):** dùng để phân giải địa chỉ lớp liên kết hoặc kiểm tra địa chỉ trùng.
- **Neighbor Advertisement (NA):** phản hồi thông tin về hàng xóm hoặc thông báo địa chỉ đã được sử dụng.

Khi một giao diện hoạt động, host thường tạo địa chỉ link-local trước, thực hiện Duplicate Address Detection (DAD), sau đó có thể gửi RS để yêu cầu RA. Router cũng gửi RA định kỳ đến nhóm multicast all-nodes. RA có thể chứa nhiều Prefix Information Option và các tham số khác.

Default router IPv6 được học qua Router Advertisement. DHCPv6 thường không cấp default gateway; vì vậy một máy có địa chỉ IPv6 do DHCPv6 cấp vẫn cần RA để biết router mặc định.

### 3.3. Các cờ trong Router Advertisement

Một số cờ và trường trong RA quyết định cách host cấu hình:

| Cờ/trường | Ý nghĩa |
|---|---|
| M (Managed address configuration) | Cho biết host nên dùng DHCPv6 stateful để nhận địa chỉ |
| O (Other configuration) | Cho biết host có thể dùng DHCPv6 để nhận thông tin cấu hình khác |
| A (Autonomous) trong Prefix Information Option | Cho phép host dùng prefix đó để tự tạo địa chỉ qua SLAAC |
| L (On-link) trong Prefix Information Option | Cho biết các địa chỉ thuộc prefix được xem là trên cùng liên kết |
| Router Lifetime | Thời gian router có thể được xem là default router |

M và O là cờ trong RA; A và L nằm trong từng Prefix Information Option. Cần đọc đúng vị trí của chúng vì một RA có thể chứa nhiều prefix với các thuộc tính khác nhau.

Một số cấu hình thường gặp:

- **SLAAC:** prefix có A=1; host tự tạo địa chỉ. DNS có thể được cung cấp qua RDNSS trong RA hoặc một cơ chế khác.
- **SLAAC kết hợp DHCPv6 stateless:** host tạo địa chỉ qua SLAAC, còn cờ O=1 báo rằng có thể dùng DHCPv6 để nhận DNS hoặc các thông tin khác.
- **DHCPv6 stateful:** cờ M=1 cho biết host dùng DHCPv6 để nhận địa chỉ; SLAAC vẫn có thể được cho phép trên một prefix nếu RA đặt A=1.

Cờ M/O là chỉ dẫn cho máy khách, nhưng hành vi cụ thể còn phụ thuộc hệ điều hành và chính sách mạng. Không nên suy luận rằng chỉ cần M=1 là mọi cơ chế SLAAC trên giao diện đều bị tắt.

## 4. SLAAC: tự cấu hình địa chỉ IPv6

### 4.1. Quy trình cơ bản

Stateless Address Autoconfiguration (SLAAC) cho phép host tự tạo địa chỉ IPv6 từ prefix được router quảng bá. Host không cần máy chủ DHCPv6 giữ trạng thái cấp phát địa chỉ cho từng máy.

Quy trình điển hình:

1. Giao diện tạo địa chỉ link-local thuộc fe80::/10.
2. Host thực hiện DAD cho địa chỉ link-local để kiểm tra trùng lặp.
3. Host gửi Router Solicitation đến nhóm multicast router hoặc chờ RA định kỳ.
4. Router gửi RA chứa prefix, prefix lifetime, router lifetime và các cờ.
5. Nếu prefix cho phép SLAAC (A=1), host tạo địa chỉ bằng cách kết hợp prefix với interface identifier theo cơ chế được hệ điều hành hỗ trợ.
6. Host thực hiện DAD cho địa chỉ mới trước khi dùng bình thường.
7. Host cài default route nếu RA quảng bá router có Router Lifetime khác 0, đồng thời áp dụng DNS hoặc thông tin khác nếu được cung cấp.

Một địa chỉ có thể được tạo từ interface identifier theo nhiều cách. EUI-64 là một cơ chế từng được dùng để tạo identifier từ MAC address, nhưng nhiều hệ điều hành hiện đại dùng địa chỉ ổn định có tính riêng tư hoặc địa chỉ tạm thời để hạn chế theo dõi thiết bị. Vì vậy, không thể luôn suy ra MAC address từ phần host của IPv6 address.

### 4.2. Preferred lifetime và valid lifetime

Prefix Information Option trong RA có thể mang hai lifetime:

- **Preferred lifetime:** khoảng thời gian địa chỉ được xem là preferred để tạo kết nối mới.
- **Valid lifetime:** khoảng thời gian địa chỉ còn hợp lệ để sử dụng.

Khi preferred lifetime hết hạn nhưng valid lifetime vẫn còn, địa chỉ chuyển sang trạng thái deprecated. Các kết nối hiện có vẫn có thể tiếp tục sử dụng địa chỉ đó, nhưng ứng dụng nên ưu tiên địa chỉ preferred khác cho kết nối mới theo quy tắc lựa chọn địa chỉ.

Khi valid lifetime hết hạn, địa chỉ không còn hợp lệ và phải ngừng sử dụng. Cơ chế lifetime giúp mạng thay đổi prefix hoặc chuyển đổi địa chỉ theo thời gian mà không buộc mọi kết nối phải bị ngắt ngay lập tức.

### 4.3. Duplicate Address Detection (DAD)

DAD kiểm tra xem một địa chỉ IPv6 dự định sử dụng có đang được một node khác dùng trên cùng liên kết hay không. Host gửi Neighbor Solicitation với source address unspecified (::) đến địa chỉ multicast solicited-node tương ứng. Nếu nhận được phản hồi cho thấy địa chỉ đã được sử dụng, host phát hiện xung đột và không được dùng địa chỉ đó như địa chỉ bình thường.

DAD có thể được áp dụng cho địa chỉ link-local và các địa chỉ unicast khác trước khi chuyển sang trạng thái preferred. Cơ chế có thể bị tắt hoặc điều chỉnh trong một số môi trường đặc biệt, nhưng điều đó cần cân nhắc nguy cơ trùng địa chỉ.

DAD không phải cơ chế xác thực danh tính. Nó chỉ kiểm tra dấu hiệu có node khác sử dụng địa chỉ trên liên kết tại thời điểm kiểm tra; các vấn đề giả mạo Neighbor Discovery hoặc xung đột xuất hiện sau đó cần biện pháp bảo vệ khác.

### 4.4. Ưu điểm và giới hạn của SLAAC

SLAAC có một số ưu điểm:

- Không cần máy chủ DHCPv6 duy trì lease cho từng host.
- Host có thể tự cấu hình nhanh khi nhận RA.
- Router quảng bá prefix và default route tập trung.
- Hỗ trợ nhiều địa chỉ trên một giao diện và quá trình đổi prefix theo lifetime.

Các giới hạn cần lưu ý:

- Quản trị viên có ít thông tin tập trung về từng địa chỉ SLAAC hơn so với DHCPv6 stateful.
- Việc theo dõi thiết bị và cấp địa chỉ ổn định cần dựa vào log NDP, hệ thống quản lý endpoint hoặc cơ chế khác.
- SLAAC phụ thuộc RA và NDP trên liên kết; nếu các gói ICMPv6 cần thiết bị chặn, cấu hình có thể thất bại.
- DNS không phải lúc nào cũng có trong RA; cần RDNSS hoặc DHCPv6 hay cơ chế phân phối DNS khác.
- Địa chỉ tạm thời có thể thay đổi theo chính sách riêng tư, ảnh hưởng đến log và quy tắc truy cập dựa trên địa chỉ.

## 5. DHCPv6: cấp địa chỉ và tham số IPv6

### 5.1. Vai trò và cổng giao thức

DHCPv6 có thể cung cấp địa chỉ IPv6 theo trạng thái (stateful), hoặc chỉ cung cấp các thông tin cấu hình khác khi host đã có địa chỉ qua SLAAC (stateless). DHCPv6 cũng hỗ trợ cấp prefix cho router hoặc thiết bị mạng thông qua Prefix Delegation.

DHCPv6 dùng UDP:

| Thành phần | Cổng UDP |
|---|---:|
| DHCPv6 client | 546 |
| DHCPv6 server và relay | 547 |

Client và server thường trao đổi qua multicast trên liên kết, dùng nhóm ff02::1:2 cho all DHCP relay agents and servers. Relay có thể chuyển tiếp thông điệp giữa liên kết client và server, tương tự vai trò relay trong DHCPv4 nhưng dùng định dạng và cơ chế riêng của DHCPv6.

### 5.2. DHCPv6 stateful

Trong chế độ stateful, máy chủ quản lý việc cấp địa chỉ IPv6 cho client. Luồng cơ bản:

1. Client gửi **Solicit** để tìm server.
2. Server trả **Advertise** với đề nghị cấu hình.
3. Client gửi **Request** để chọn server và yêu cầu địa chỉ.
4. Server gửi **Reply** để cấp địa chỉ và thông tin lease.

Một số môi trường hỗ trợ Rapid Commit, cho phép rút ngắn trao đổi bằng cách client gửi Solicit có yêu cầu rapid commit và server phản hồi Reply trực tiếp nếu hỗ trợ. Client và server cần thống nhất hỗ trợ tính năng này.

DHCPv6 dùng các định danh như DUID (DHCP Unique Identifier) để nhận diện client hoặc server và IAID (Identity Association Identifier) để phân biệt các nhóm địa chỉ/association trên client. IA_NA thường đại diện cho một nhóm địa chỉ unicast non-temporary được cấp cho giao diện.

### 5.3. DHCPv6 stateless

Trong chế độ stateless, host tự tạo địa chỉ bằng SLAAC nhưng dùng DHCPv6 Information-request để hỏi máy chủ về các thông tin bổ sung, chẳng hạn DNS resolver hoặc domain search list. Máy chủ trả Reply với các option được yêu cầu.

Ví dụ một mạng có thể đặt:

- Prefix Information Option có A=1 để host tạo địa chỉ SLAAC.
- Cờ M=0 và O=1 trong RA để chỉ dẫn host lấy thông tin khác qua DHCPv6.
- DHCPv6 server trả DNS resolver và domain search list.

Cách này kết hợp tự tạo địa chỉ với quản lý tập trung một số tham số cấu hình. DNS cũng có thể được quảng bá trực tiếp trong RA bằng Recursive DNS Server (RDNSS) option, tùy khả năng hỗ trợ của router và host.

### 5.4. Prefix Delegation

DHCPv6 Prefix Delegation (DHCPv6-PD) cho phép một router hoặc thiết bị biên nhận một prefix từ nhà cung cấp hoặc máy chủ quản lý. Thiết bị nhận prefix có thể chia thành các subnet nhỏ hơn và quảng bá trên các liên kết nội bộ.

Ví dụ, một router gia đình nhận prefix /56. Nó có thể phân bổ các prefix /64 cho LAN chính, mạng khách và mạng thiết bị IoT. Router quảng bá từng /64 bằng RA để các host tự tạo địa chỉ bằng SLAAC, hoặc sử dụng DHCPv6 theo chính sách.

Prefix Delegation không giống cấp một địa chỉ host đơn lẻ. Nó cấp một khối địa chỉ để thiết bị nhận có thể quản lý việc đánh địa chỉ cho các mạng phía sau. Router cần theo dõi preferred/valid lifetime của prefix được ủy quyền và cập nhật các RA khi prefix thay đổi hoặc hết hạn.

### 5.5. DHCPv6 không thay thế Router Advertisement

DHCPv6 có thể cấp địa chỉ và nhiều option, nhưng thông thường không cung cấp default gateway IPv6. Host học default router từ Router Advertisement. Vì vậy, một cấu hình DHCPv6 thành công chưa chắc bảo đảm máy có đường đi đến mạng khác nếu RA không đến được hoặc router lifetime bằng 0.

Khi chẩn đoán IPv6, luôn kiểm tra cả:

- Địa chỉ trên giao diện và trạng thái của địa chỉ.
- Prefix và lifetime từ RA.
- Default route được cài từ RA.
- DNS được nhận từ RDNSS hoặc DHCPv6.
- Khả năng Neighbor Discovery đến gateway.

## 6. Kết hợp SLAAC, DHCPv6 và cấu hình tĩnh

### 6.1. Các mô hình triển khai

IPv6 cho phép nhiều cơ chế cấu hình cùng tồn tại. Một giao diện có thể có địa chỉ link-local, một địa chỉ SLAAC ổn định, một địa chỉ tạm thời và địa chỉ do DHCPv6 cấp.

| Mô hình | Cách cấp địa chỉ | Cách nhận thông tin khác | Trường hợp sử dụng |
|---|---|---|---|
| SLAAC | Host tự tạo từ prefix RA có A=1 | RA/RDNSS hoặc cơ chế khác | Mạng LAN đơn giản, ít cần quản lý lease từng host |
| SLAAC + DHCPv6 stateless | SLAAC | DHCPv6 cung cấp DNS/domain hoặc option khác | Muốn tự tạo địa chỉ nhưng quản lý DNS tập trung |
| DHCPv6 stateful | DHCPv6 server cấp địa chỉ | DHCPv6 và RA | Cần quản lý lease, định danh hoặc chính sách cấp địa chỉ |
| Static IPv6 | Quản trị viên đặt địa chỉ/prefix | RA hoặc cấu hình thủ công cho route/DNS | Router, server, hạ tầng hoặc thiết bị cần địa chỉ cố định |

SLAAC và DHCPv6 không loại trừ nhau. Host có thể sử dụng nhiều địa chỉ và chọn địa chỉ phù hợp theo chính sách lựa chọn địa chỉ IPv6. Ứng dụng và quản trị viên không nên giả định một giao diện chỉ có một địa chỉ.

### 6.2. Thiết lập địa chỉ tĩnh

Khi đặt địa chỉ tĩnh, cần xác định rõ:

1. Prefix thuộc subnet nào và có được cấp cho liên kết này không.
2. Địa chỉ đã được thiết bị khác sử dụng hay chưa.
3. Gateway có nằm trên cùng liên kết và có thể truy cập không.
4. Route và DNS có nhất quán với thiết kế mạng không.
5. Địa chỉ có xung đột với pool DHCP hoặc vùng địa chỉ SLAAC không.

Với IPv4, một cấu hình ví dụ:

    sudo ip address add 192.0.2.25/24 dev eth0
    sudo ip route replace default via 192.0.2.1 dev eth0

Với IPv6, một cấu hình ví dụ:

    sudo ip -6 address add 2001:db8:10::25/64 dev eth0
    sudo ip -6 route replace default via fe80::1 dev eth0

Địa chỉ 2001:db8::/32 dành cho tài liệu. Gateway fe80::1 là địa chỉ link-local minh họa và cần tồn tại trên cùng liên kết với eth0. Khi đặt default route IPv6 qua link-local, hệ thống cần biết giao diện đi kèm vì địa chỉ link-local chỉ có ý nghĩa trong phạm vi liên kết.

Các lệnh iproute2 trên Linux thay đổi cấu hình đang chạy và có thể không tồn tại sau khi khởi động lại. Trong môi trường thật, hãy cấu hình qua NetworkManager, systemd-networkd, netplan hoặc công cụ quản lý mạng mà hệ thống đang sử dụng. Không nên đồng thời để nhiều trình quản lý cấu hình ghi đè cùng một giao diện.

### 6.3. Kiểm tra cấu hình trên Linux và Windows

Một số lệnh kiểm tra hữu ích trên Linux:

    ip -4 address show dev eth0
    ip -6 address show dev eth0
    ip route
    ip -6 route
    resolvectl status

Các lệnh trên cho biết địa chỉ IPv4/IPv6, route và trạng thái DNS resolver trên hệ thống có systemd-resolved. Tên giao diện có thể không phải eth0; cần xác định bằng ip link.

Với NetworkManager, có thể xem cấu hình thiết bị bằng:

    nmcli device show eth0

Trên Windows:

    ipconfig /all
    ipconfig /renew
    ipconfig /release

ipconfig /all hiển thị địa chỉ, subnet mask, gateway, DNS và thông tin DHCP. /renew yêu cầu gia hạn hoặc lấy cấu hình DHCPv4; /release nhường lease IPv4 trên các giao diện phù hợp. Các lệnh IPv6 cụ thể và khả năng gia hạn DHCPv6 phụ thuộc phiên bản Windows và trạng thái giao diện.

## 7. Quy trình chẩn đoán cấu hình địa chỉ

### 7.1. DHCPv4 không nhận được địa chỉ

Bắt đầu từ máy khách:

1. Kiểm tra giao diện có link hay không, có kết nối đúng SSID/VLAN hay không.
2. Xem địa chỉ có thuộc 169.254.0.0/16 hay không; nếu có, máy có thể đã tự gán link-local do không nhận được lease.
3. Kiểm tra DHCPDISCOVER có được gửi và DHCPOFFER có quay lại hay không bằng packet capture.
4. Nếu client ở subnet khác server, kiểm tra DHCP relay, giaddr và đường đi UDP.
5. Kiểm tra scope có còn địa chỉ, đúng subnet mask, gateway và option DNS không.
6. Kiểm tra DHCP snooping, ACL, firewall hoặc chính sách Wi-Fi có chặn gói DHCP hay không.

Một số dấu hiệu trong packet capture:

| Dấu hiệu | Hướng điều tra |
|---|---|
| Có DHCPDISCOVER nhưng không có DHCPOFFER | Server, relay, VLAN, pool hoặc chính sách lọc |
| Có DHCPOFFER nhưng không có DHCPREQUEST | Client không nhận được offer, offer không phù hợp hoặc client gặp lỗi |
| Có DHCPREQUEST nhưng nhận DHCPNAK | Server không chấp nhận địa chỉ được yêu cầu hoặc trạng thái lease không hợp lệ |
| Có DHCPACK nhưng client không dùng địa chỉ | Kiểm tra xung đột địa chỉ, client identifier, cấu hình giao diện và route |
| Địa chỉ đúng nhưng không truy cập được mạng khác | Kiểm tra router option, route, VLAN và gateway |
| Truy cập IP được nhưng tên miền không được | Kiểm tra DNS option, resolver và search domain |

### 7.2. IPv6 không tự cấu hình được

Kiểm tra theo thứ tự:

- Giao diện có địa chỉ link-local fe80::/10 hay chưa.
- Host có nhận Router Advertisement hay không.
- RA có prefix phù hợp và A=1 nếu mong muốn SLAAC hay không.
- Prefix có lifetime hợp lệ và độ dài phù hợp với SLAAC hay không.
- DAD có phát hiện địa chỉ trùng không.
- Default route có được cài từ RA hay không.
- Nếu dùng DHCPv6, kiểm tra cờ M/O, DHCPv6 Solicit/Advertise/Request/Reply hoặc Information-request/Reply.
- Kiểm tra DNS qua RDNSS hoặc DHCPv6.
- Kiểm tra ICMPv6/NDP có bị firewall hoặc thiết bị mạng chặn không.

Không nên chặn toàn bộ ICMPv6 chỉ vì muốn hạn chế ping. NDP, Router Advertisement, Packet Too Big và các thông điệp ICMPv6 khác là thành phần quan trọng để IPv6 hoạt động. Firewall cần lọc theo loại thông điệp và phạm vi phù hợp.

### 7.3. Địa chỉ đúng nhưng lưu lượng không đi được

Khi máy có địa chỉ và prefix đúng, kiểm tra route:

- Địa chỉ đích có thuộc prefix trên-link không?
- Default route có tồn tại và trỏ đến gateway hợp lệ không?
- Gateway có trả lời Neighbor Discovery hoặc ARP không?
- Có route cụ thể hơn hoặc policy routing làm thay đổi đường đi không?
- Firewall có chặn lưu lượng không?
- Với IPv6, Path MTU Discovery có hoạt động và ICMPv6 Packet Too Big có được truyền không?

Một cấu hình địa chỉ đúng không tự động bảo đảm kết nối end-to-end. Cần tách vấn đề địa chỉ, phân giải hàng xóm, định tuyến, lọc gói và DNS.

## 8. Bảo mật và độ tin cậy của cấu hình tự động

### 8.1. Rogue DHCP server và DHCP starvation

Một DHCP server không được phép có thể cấp gateway hoặc DNS giả, khiến máy khách gửi lưu lượng qua thiết bị của kẻ tấn công hoặc phân giải tên miền đến địa chỉ độc hại. Đây là rogue DHCP server.

DHCP starvation là hành vi làm cạn pool bằng cách tạo nhiều yêu cầu với các định danh client giả. Khi pool hết, máy khách hợp lệ không thể nhận lease.

Các biện pháp phòng vệ thường gồm:

- DHCP snooping trên switch để xác định cổng tin cậy nối đến DHCP server hoặc relay hợp lệ.
- Giới hạn tốc độ DHCP trên các cổng không tin cậy.
- Giám sát pool, lease bất thường và số lượng client identifier.
- Dùng kiểm soát truy cập mạng và phân đoạn VLAN phù hợp.
- Kiểm tra log cấp phát và cảnh báo khi pool sắp hết.

DHCP snooping cần được cấu hình đúng trust boundary. Nếu đánh dấu nhầm cổng, switch có thể chặn phản hồi DHCP hợp lệ hoặc cho phép phản hồi giả đi vào mạng.

### 8.2. Rogue Router Advertisement

Trong IPv6, một thiết bị không được phép có thể gửi RA giả để quảng bá default router hoặc prefix sai. Host có thể cài route qua router giả hoặc tạo địa chỉ trong prefix không mong muốn.

Các biện pháp có thể dùng:

- RA Guard trên switch để chỉ cho phép RA từ cổng router được tin cậy.
- Kiểm soát thiết bị đầu cuối và phân đoạn mạng.
- Giám sát nguồn RA, prefix, router lifetime và thay đổi default route.
- Dùng cơ chế bảo vệ Neighbor Discovery phù hợp với năng lực thiết bị và mô hình mạng.

RA Guard cần được triển khai theo đúng đặc tính switch và topology. Những thiết bị có nhiều đường đi, tunnel hoặc extension header có thể cần cấu hình tương thích.

### 8.3. Bảo vệ NDP và ICMPv6

NDP là nền tảng để IPv6 tìm hàng xóm và router. Các biện pháp lọc quá rộng có thể làm hỏng SLAAC, DAD, phân giải hàng xóm và Path MTU Discovery. Hãy áp dụng chính sách firewall hiểu ICMPv6, cho phép các thông điệp cần thiết trong đúng phạm vi và giám sát bất thường thay vì tắt toàn bộ giao thức.

Cấu hình tự động cũng cần bảo vệ tính toàn vẹn của DNS và gateway. Trong mạng có yêu cầu cao, có thể kết hợp kiểm soát cổng, xác thực truy cập, giám sát RA/DHCP và quản lý cấu hình tập trung.

## 9. Checklist thiết kế và vận hành

Khi thiết kế mạng cấp phát địa chỉ, hãy kiểm tra:

1. Mỗi VLAN/subnet có scope DHCPv4 hoặc cơ chế IPv6 tương ứng chưa?
2. Pool có đủ dung lượng theo số lượng client cực đại và thời hạn lease không?
3. Địa chỉ tĩnh và reservation có nằm ngoài vùng cấp động hoặc được quản lý để tránh xung đột không?
4. DHCP relay có cấu hình đúng cho mọi subnet không?
5. Default gateway và DNS được cấp đúng theo từng mạng không?
6. IPv6 RA có quảng bá prefix, A/L flag, router lifetime và M/O flag phù hợp không?
7. Host có thể nhận RDNSS hoặc DHCPv6 DNS theo thiết kế không?
8. DAD, NDP và ICMPv6 cần thiết có được cho phép không?
9. DHCP snooping và RA Guard có đúng trust boundary không?
10. Có giám sát pool, lease, prefix lifetime, rogue server/router và lỗi cấu hình không?
11. Có kế hoạch đổi prefix hoặc thay máy chủ DHCP mà không gây gián đoạn ngoài dự kiến không?
12. Tài liệu có ghi rõ cơ chế cấu hình nào là nguồn có thẩm quyền cho từng tham số không?

Một thiết kế tốt xác định rõ ai cấp địa chỉ, ai quảng bá default route, ai cung cấp DNS và thiết bị xử lý xung đột hoặc hết hạn như thế nào. Điều này đặc biệt quan trọng trong mạng dual-stack, nơi IPv4 và IPv6 có thể dùng hai cơ chế cấp cấu hình khác nhau.

## 10. Câu hỏi tự kiểm tra

1. Vì sao DHCPv4 cần DHCP relay khi máy khách và máy chủ nằm ở các subnet khác nhau?
2. Bốn bước DORA diễn ra theo thứ tự nào và mỗi thông điệp có vai trò gì?
3. T1 và T2 khác nhau như thế nào trong vòng đời DHCPv4 lease?
4. DHCP reservation khác cấu hình địa chỉ tĩnh trên máy khách ở điểm nào?
5. Vì sao IPv6 dùng RA để quảng bá default router?
6. Cờ A trong Prefix Information Option có ý nghĩa gì? Cờ M và O trong RA khác nhau như thế nào?
7. SLAAC tạo địa chỉ từ những thông tin nào và DAD kiểm tra điều gì?
8. Preferred lifetime khác valid lifetime ra sao?
9. Khi nào nên dùng DHCPv6 stateful, stateless hoặc Prefix Delegation?
10. Vì sao DHCPv6 cấp địa chỉ thành công vẫn có thể không có default route?
11. Tại sao không nên chặn toàn bộ ICMPv6 trên mạng IPv6?
12. DHCP snooping và RA Guard giúp giảm những rủi ro nào?

Khi hiểu các cơ chế này, người học có thể giải thích cách thiết bị nhận địa chỉ, gateway và DNS trong mạng IPv4/IPv6, lựa chọn mô hình cấu hình phù hợp, và lần theo từng bước khi một giao diện không thể tham gia mạng hoặc không thể định tuyến đến đích.

