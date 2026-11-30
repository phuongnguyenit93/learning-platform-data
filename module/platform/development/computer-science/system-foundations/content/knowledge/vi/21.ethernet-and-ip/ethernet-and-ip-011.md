# VLAN, miền quảng bá và phân đoạn mạng

Trong mạng Ethernet, switch chuyển tiếp frame dựa trên địa chỉ MAC. Khi một thiết bị gửi frame quảng bá (broadcast), switch cần phân phối frame đó đến các cổng thuộc cùng miền quảng bá. Nếu toàn bộ thiết bị trong một mạng LAN lớn cùng nằm trong một miền quảng bá, các thông điệp như ARP và một số loại lưu lượng khám phá dịch vụ có thể lan đến rất nhiều thiết bị, đồng thời các nhóm người dùng khác nhau cùng chia sẻ một miền lớp 2.

**VLAN (Virtual LAN)** cho phép chia một hạ tầng chuyển mạch vật lý thành nhiều mạng LAN logic ở lớp liên kết dữ liệu. Mỗi VLAN tạo một miền quảng bá riêng. Các thiết bị thuộc cùng VLAN có thể trao đổi frame ở lớp 2 thông qua các switch, kể cả khi chúng kết nối vào những switch vật lý khác nhau. Frame của VLAN này không được switch chuyển sang VLAN khác nếu không có thiết bị lớp 3 thực hiện định tuyến.

VLAN là một công cụ quan trọng để tổ chức và phân đoạn mạng. Tuy nhiên, việc tạo VLAN mới chỉ thiết lập ranh giới lớp 2. Để kiểm soát thiết bị nào được phép liên lạc qua ranh giới đó, mạng còn cần định tuyến liên VLAN, ACL, firewall và các chính sách bảo mật phù hợp.

## 1. Miền quảng bá trong Ethernet

**Miền quảng bá (broadcast domain)** là tập hợp các thiết bị lớp 2 có thể nhận frame broadcast được phát ra trong miền đó. Trong Ethernet, frame broadcast sử dụng địa chỉ MAC đích **FF:FF:FF:FF:FF:FF**. Switch sẽ chuyển tiếp frame broadcast ra các cổng phù hợp trong cùng miền lớp 2, ngoại trừ cổng nhận frame.

Một số loại lưu lượng thường gắn với miền quảng bá:

- **ARP trong IPv4:** máy gửi ARP Request để tìm địa chỉ MAC tương ứng với địa chỉ IPv4 cùng mạng cục bộ. Request thường được phát broadcast.
- **DHCP ban đầu:** thiết bị chưa có địa chỉ IP có thể gửi DHCP Discover broadcast để tìm máy chủ DHCP.
- **Một số giao thức khám phá hoặc điều khiển lớp 2:** có thể sử dụng broadcast hoặc multicast trong phạm vi liên kết.

Switch lớp 2 không mặc định chuyển tiếp broadcast Ethernet sang mọi mạng khác. Router hoặc thiết bị lớp 3 tạo ranh giới giữa các mạng IP và thường không chuyển tiếp broadcast lớp 2. Một số dịch vụ như DHCP có thể vượt ranh giới này thông qua DHCP relay, tức thiết bị lớp 3 nhận yêu cầu trong một mạng rồi chuyển tiếp thông tin đến máy chủ DHCP ở mạng khác.

Ngoài broadcast, switch còn có thể flood frame unicast chưa biết địa chỉ đích (unknown unicast) hoặc một số frame multicast theo cấu hình. Việc flood này thường cũng được giới hạn trong VLAN tương ứng. Vì vậy, VLAN xác định phạm vi chuyển tiếp lớp 2 mà switch áp dụng cho các frame.

### 1.1. VLAN tạo miền quảng bá riêng

Khi các cổng switch được gán vào các VLAN khác nhau, switch duy trì trạng thái chuyển tiếp riêng theo từng VLAN. Có thể hình dung bảng MAC của switch được tra cứu theo cả VLAN và địa chỉ MAC, vì cùng một địa chỉ MAC có thể xuất hiện trong những miền lớp 2 độc lập.

Ví dụ, một switch có ba VLAN:

| VLAN | Nhóm thiết bị | Miền quảng bá |
|---|---|---|
| VLAN 10 | Máy trạm nhân viên | Riêng VLAN 10 |
| VLAN 20 | Máy chủ nội bộ | Riêng VLAN 20 |
| VLAN 30 | Thiết bị khách | Riêng VLAN 30 |

Nếu máy trạm trong VLAN 10 gửi ARP Request, switch chỉ flood frame trong VLAN 10. Các cổng thuộc VLAN 20 và VLAN 30 không nhận broadcast đó. Thiết bị ở VLAN khác muốn liên lạc với máy trạm phải gửi gói IP đến gateway và được định tuyến theo chính sách lớp 3.

VLAN là một phân đoạn logic. Nhiều VLAN có thể cùng tồn tại trên một switch vật lý, và một VLAN có thể trải qua nhiều switch nếu các liên kết giữa chúng mang lưu lượng của VLAN đó.

### 1.2. Phân biệt VLAN, subnet và mạng vật lý

Ba khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Lớp hoạt động | Vai trò |
|---|---|---|
| Mạng vật lý | Hạ tầng kết nối | Cáp, cổng, switch, router và thiết bị thực tế |
| VLAN | Lớp 2 | Chia miền chuyển tiếp Ethernet thành các mạng LAN logic |
| Subnet IP | Lớp 3 | Chia không gian địa chỉ IP và xác định phạm vi định tuyến |

Trong thiết kế doanh nghiệp, người ta thường ánh xạ một VLAN người dùng với một subnet IP và một gateway lớp 3 tương ứng. Cách tổ chức này giúp quản trị rõ ràng, nhưng VLAN và subnet vẫn là hai khái niệm khác nhau: VLAN xác định miền lớp 2, còn subnet xác định phạm vi địa chỉ và định tuyến IP.

Ví dụ, hai máy có thể ở cùng VLAN nhưng được cấu hình sai địa chỉ IP khiến chúng không giao tiếp IP bình thường. Ngược lại, hai máy thuộc hai VLAN khác nhau có thể sử dụng các subnet khác nhau và liên lạc qua router hoặc switch lớp 3 nếu có tuyến đường và chính sách cho phép.

## 2. VLAN hoạt động với thẻ IEEE 802.1Q

Một switch cần biết frame đi qua liên kết nào thuộc VLAN nào. Trên một liên kết chỉ mang một VLAN, switch có thể suy ra VLAN từ cấu hình cổng. Trên liên kết mang nhiều VLAN, frame cần mang thông tin nhận diện VLAN. Cơ chế phổ biến là gắn thẻ VLAN theo chuẩn **IEEE 802.1Q**.

Thẻ 802.1Q dài 4 byte được chèn vào frame Ethernet sau địa chỉ MAC nguồn và trước trường EtherType/Length. Thẻ gồm hai phần 16 bit:

- **TPID (Tag Protocol Identifier):** thường có giá trị **0x8100** để nhận diện thẻ 802.1Q.
- **TCI (Tag Control Information):** chứa các trường điều khiển và VLAN ID.

Trong TCI có:

- **PCP (Priority Code Point), 3 bit:** biểu thị mức ưu tiên lớp 2, có thể được dùng cho QoS.
- **DEI (Drop Eligible Indicator), 1 bit:** chỉ báo mức độ có thể bị loại khi mạng tắc nghẽn.
- **VID (VLAN Identifier), 12 bit:** xác định VLAN mà frame thuộc về.

12 bit VID biểu diễn 4096 giá trị. VID 0 được dùng cho frame chỉ mang thông tin ưu tiên (priority-tagged) và không chỉ định một VLAN thông thường; VID 4095 được dành riêng. Vì vậy, dải VID thông thường có thể cấu hình là 1 đến 4094, nhưng thiết bị và nền tảng cụ thể có thể dành riêng một số ID cho mục đích hệ thống.

Khi switch nhận frame có thẻ, nó đọc VID để xác định VLAN. Khi frame rời cổng trunk, switch thường giữ thẻ để switch kế tiếp tiếp tục phân loại đúng VLAN. Khi frame đi ra cổng access, switch thường bỏ thẻ để thiết bị đầu cuối nhận frame Ethernet thông thường.

### 2.1. Cổng access và cổng trunk

Hai kiểu cổng thường gặp trong mạng VLAN là access và trunk.

**Cổng access** thường kết nối máy tính, máy in hoặc thiết bị đầu cuối chỉ tham gia một VLAN dữ liệu. Switch gán cổng vào một VLAN cụ thể. Thiết bị đầu cuối thường gửi và nhận frame không gắn thẻ; switch phân loại frame nhận được vào VLAN của cổng và gửi frame ra theo dạng không thẻ.

**Cổng trunk** thường kết nối switch với switch khác, router, access point hoặc máy chủ ảo hóa cần mang lưu lượng của nhiều VLAN. Trên trunk, frame thường được gắn thẻ 802.1Q để phía nhận xác định VLAN. Danh sách VLAN được phép đi qua trunk nên được cấu hình rõ ràng.

| Đặc điểm | Access port | Trunk port |
|---|---|---|
| VLAN được mang | Thường một VLAN dữ liệu | Nhiều VLAN |
| Frame từ thiết bị đầu cuối | Thường không gắn thẻ | Thường có thẻ VLAN |
| Đối tượng kết nối phổ biến | PC, máy in, thiết bị đầu cuối | Switch, router, AP, hypervisor |
| Cách xác định VLAN | Cấu hình VLAN trên cổng | VID trong thẻ, cùng quy tắc xử lý frame không thẻ |

Một số thiết bị hỗ trợ voice VLAN hoặc nhiều loại lưu lượng trên cùng cổng access. Khi đó, cổng có thể phân loại frame có thẻ và không thẻ theo cấu hình riêng. Cần xem đúng khả năng của thiết bị thay vì giả định mọi cổng access chỉ xử lý một loại frame.

### 2.2. Native VLAN và frame không gắn thẻ trên trunk

Trên nhiều hệ thống, trunk có một VLAN được gọi là **native VLAN** hoặc VLAN mặc định cho frame không thẻ. Frame không gắn thẻ đi vào trunk được gán vào VLAN này; trong một số cấu hình phổ biến, frame của native VLAN khi đi ra trunk cũng được gửi không thẻ. Cách xử lý cụ thể phụ thuộc chuẩn, nền tảng và cấu hình thiết bị.

Hai đầu của một trunk cần thống nhất cách xử lý frame không thẻ và native VLAN. Nếu hai đầu cấu hình khác nhau, frame có thể bị phân loại vào VLAN sai, gây lỗi kết nối khó chẩn đoán hoặc tạo rủi ro bảo mật.

Trong mạng doanh nghiệp, thường nên dành một VLAN không dùng cho người dùng làm native VLAN, không sử dụng VLAN mặc định cho lưu lượng người dùng và chỉ cho phép những VLAN cần thiết đi qua trunk. Một số thiết bị hỗ trợ gắn thẻ cả native VLAN; nếu dùng tính năng này, cần cấu hình nhất quán ở hai đầu.

### 2.3. Ví dụ frame đi qua hai switch

Giả sử máy A thuộc VLAN 10 kết nối vào Switch 1, máy B thuộc VLAN 10 kết nối vào Switch 2. Hai switch được nối với nhau bằng trunk cho phép VLAN 10 và VLAN 20.

1. Máy A gửi frame broadcast hoặc frame unicast đến máy B qua cổng access của Switch 1.
2. Switch 1 phân loại frame vào VLAN 10.
3. Khi chuyển frame qua trunk, Switch 1 gắn thẻ VLAN 10.
4. Switch 2 đọc VID 10 và xử lý frame trong VLAN 10.
5. Nếu frame được chuyển đến máy B qua cổng access, Switch 2 bỏ thẻ trước khi gửi ra cổng đó.

Nếu trunk không cho phép VLAN 10, lưu lượng VLAN 10 sẽ không đi qua liên kết giữa hai switch, dù cả hai cổng đầu cuối đều được gán đúng VLAN 10.

## 3. Giao tiếp giữa các VLAN: định tuyến liên VLAN

VLAN tạo ra các miền lớp 2 riêng biệt. Một switch lớp 2 không chuyển tiếp frame trực tiếp từ VLAN 10 sang VLAN 20. Khi hai thiết bị thuộc các subnet khác nhau cần liên lạc, gói IP phải đi qua thiết bị định tuyến lớp 3.

Quá trình đó được gọi là **định tuyến liên VLAN (inter-VLAN routing)**. Thiết bị định tuyến có thể là router hoặc switch lớp 3.

Hai mô hình phổ biến:

- **Router-on-a-stick:** một cổng vật lý của router kết nối với trunk. Router tạo nhiều subinterface logic, mỗi subinterface gắn với một VLAN và thường có một địa chỉ IP gateway cho subnet đó.
- **Switch lớp 3 với SVI:** switch tạo giao diện VLAN (Switched Virtual Interface) cho từng VLAN cần định tuyến. Mỗi SVI có thể làm default gateway cho các thiết bị trong subnet tương ứng.

~~~mermaid
flowchart TB
    A["PC A - VLAN 10"] --> S1["Switch lớp 2"]
    B["PC B - VLAN 20"] --> S1
    S1 -->|"Trunk 802.1Q"| L3["Router hoặc switch lớp 3"]
    L3 --> G10["Gateway / SVI VLAN 10"]
    L3 --> G20["Gateway / SVI VLAN 20"]
    G10 <-->|"Định tuyến lớp 3"| G20
~~~

Sơ đồ minh họa hai VLAN được nối với cùng một thiết bị lớp 3. Khi PC A gửi gói đến PC B ở subnet khác, PC A gửi frame đến địa chỉ MAC của default gateway VLAN 10. Thiết bị lớp 3 nhận frame, kiểm tra gói IP, tra bảng định tuyến và chuyển tiếp gói ra giao diện VLAN 20 nếu có tuyến và chính sách cho phép. Frame mới được tạo với địa chỉ MAC phù hợp cho chặng tiếp theo.

Định tuyến liên VLAN không đồng nghĩa mọi VLAN được phép truy cập lẫn nhau. ACL hoặc firewall có thể giới hạn giao thức, cổng dịch vụ, nguồn và đích. Ví dụ, VLAN khách có thể được phép truy cập Internet nhưng bị chặn truy cập subnet máy chủ nội bộ.

### 3.1. Gateway, subnet và DHCP

Trong một thiết kế phổ biến, mỗi VLAN người dùng có một subnet IP riêng và một default gateway thuộc subnet đó. Ví dụ minh họa:

| VLAN | Subnet | Gateway |
|---|---|---|
| VLAN 10 — Nhân viên | 10.20.10.0/24 | 10.20.10.1 |
| VLAN 20 — Máy chủ | 10.20.20.0/24 | 10.20.20.1 |
| VLAN 30 — Khách | 10.20.30.0/24 | 10.20.30.1 |

Khi máy khách chưa có địa chỉ IP, DHCP Discover có thể được gửi broadcast trong VLAN của máy. Nếu máy chủ DHCP nằm ở VLAN khác, router hoặc switch lớp 3 có thể dùng DHCP relay để chuyển tiếp yêu cầu đến máy chủ. Relay giúp dịch vụ DHCP hoạt động qua ranh giới broadcast mà không cần kéo một miền lớp 2 rộng khắp mạng.

Với IPv6, Neighbor Discovery sử dụng multicast theo phạm vi liên kết thay vì ARP broadcast. VLAN vẫn tạo ranh giới lớp 2; các thông điệp multicast liên kết cục bộ không được router chuyển tiếp như lưu lượng IP thông thường.

## 4. Phân đoạn mạng bằng VLAN

**Phân đoạn mạng (network segmentation)** là cách chia mạng thành các vùng có phạm vi kết nối và chính sách riêng. VLAN là một phương tiện phân đoạn ở lớp 2. Một tổ chức có thể chia thiết bị theo vai trò, chức năng, mức độ tin cậy hoặc loại dịch vụ.

Ví dụ:

| Phân đoạn | Mục đích | Chính sách truy cập điển hình |
|---|---|---|
| Người dùng nội bộ | Máy tính nhân viên | Truy cập các dịch vụ công việc theo quyền |
| Máy chủ | Ứng dụng và cơ sở dữ liệu | Chỉ nhận kết nối từ các nhóm cần thiết |
| Thoại IP | Điện thoại và hệ thống thoại | Ưu tiên lưu lượng thoại, giới hạn truy cập quản trị |
| Khách | Thiết bị khách hoặc BYOD | Truy cập Internet, hạn chế vào mạng nội bộ |
| Quản trị | Giao diện quản trị switch, router và máy chủ | Chỉ cho phép từ máy hoặc nhóm quản trị được ủy quyền |

### 4.1. Lợi ích

- **Giới hạn broadcast:** broadcast của một VLAN không lan sang VLAN khác, giúp giảm phạm vi lưu lượng quảng bá.
- **Tổ chức theo chức năng:** nhóm thiết bị theo vai trò có thể được duy trì dù chúng kết nối ở các vị trí vật lý khác nhau.
- **Hỗ trợ chính sách bảo mật:** ranh giới VLAN tạo điểm rõ ràng để áp dụng ACL, firewall và kiểm soát truy cập giữa các vùng.
- **Quản lý dịch vụ:** có thể áp dụng QoS hoặc quy tắc vận hành khác nhau cho thoại, máy chủ, khách và thiết bị quản trị.
- **Tách biệt lỗi và thay đổi:** một số sự cố hoặc thay đổi ở một miền lớp 2 có thể được giới hạn trong VLAN tương ứng.

### 4.2. Giới hạn bảo mật của VLAN

VLAN tự nó không mã hóa frame và cũng không xác thực danh tính người dùng. Các thiết bị trong cùng VLAN vẫn có thể giao tiếp ở lớp 2 theo chính sách chuyển mạch. Nếu một thiết bị bị xâm nhập, kẻ tấn công có thể tìm cách liên lạc với các thiết bị khác trong cùng miền hoặc lợi dụng cấu hình sai ở ranh giới VLAN.

VLAN cũng không thay thế firewall hay kiểm soát truy cập. Để phân đoạn có ý nghĩa bảo mật, cần kết hợp:

- ACL hoặc firewall để giới hạn luồng liên lạc giữa các VLAN.
- Kiểm soát truy cập mạng để xác định thiết bị hoặc người dùng được phép kết nối.
- Bảo vệ cổng switch, xác thực quản trị và cập nhật firmware.
- Giám sát lưu lượng, ghi log và cảnh báo hành vi bất thường.
- Phân tách mạng quản trị khỏi mạng người dùng và giới hạn nguồn được phép truy cập giao diện quản trị.

Một số kiểu cấu hình trunk không an toàn có thể mở đường cho VLAN hopping, tức thiết bị gửi frame nhằm khiến lưu lượng đi vào VLAN khác ngoài VLAN được phép. Các nguyên nhân thường liên quan đến cổng tự động thương lượng trunk, native VLAN không nhất quán hoặc cho phép VLAN không cần thiết trên trunk. Có thể giảm rủi ro bằng cách cấu hình access/trunk tĩnh, tắt thương lượng trunk không cần thiết, giới hạn danh sách VLAN trên trunk, dùng native VLAN không dành cho người dùng và đồng bộ cấu hình hai đầu.

Phân đoạn VLAN nên được xem là một lớp trong mô hình phòng thủ nhiều lớp. Với yêu cầu cô lập cao, tổ chức có thể cần firewall, VRF, mạng vật lý riêng hoặc các cơ chế phân đoạn sâu hơn.

## 5. Thiết kế VLAN có kiểm soát

Một thiết kế VLAN tốt bắt đầu từ nhu cầu liên lạc và chính sách, sau đó mới chọn VLAN ID và cấu hình cổng. Việc tạo quá nhiều VLAN mà không xác định rõ mục tiêu sẽ làm tăng độ phức tạp vận hành.

Một quy trình thiết kế có thể gồm:

1. **Xác định nhóm thiết bị và mức độ tin cậy.** Phân loại người dùng, máy chủ, thiết bị khách, thiết bị IoT, thoại và hệ thống quản trị.
2. **Vẽ luồng giao tiếp cần thiết.** Xác định nhóm nào cần truy cập dịch vụ nào, giao thức và cổng nào cần mở, luồng nào phải bị chặn.
3. **Xác định ranh giới lớp 2.** Quyết định thiết bị nào cùng VLAN, VLAN nào được phép trải qua các switch và vị trí nào cần định tuyến.
4. **Lập kế hoạch địa chỉ IP.** Thường gán một subnet cho mỗi VLAN người dùng, chọn gateway, DHCP scope, DNS và địa chỉ tĩnh cần thiết.
5. **Lập danh sách VLAN được phép trên trunk.** Chỉ đưa các VLAN cần đi qua liên kết đó vào allowed VLAN list.
6. **Cấu hình chính sách lớp 3.** Áp dụng ACL hoặc firewall theo nguyên tắc chỉ mở những luồng cần thiết.
7. **Kiểm thử và giám sát.** Xác minh broadcast được giới hạn, thiết bị nhận đúng địa chỉ IP, gateway hoạt động và các luồng bị cấm thực sự bị chặn.

Một số nguyên tắc vận hành hữu ích:

- Đặt tên VLAN dễ hiểu và thống nhất giữa các switch.
- Duy trì tài liệu ánh xạ VLAN ID, subnet, gateway, DHCP scope và mục đích sử dụng.
- Tránh dùng VLAN mặc định cho lưu lượng người dùng nếu nền tảng cho phép tổ chức VLAN riêng.
- Giới hạn VLAN trên trunk thay vì cho phép tất cả VLAN đi qua mọi liên kết.
- Tắt hoặc đưa các cổng không sử dụng vào trạng thái không hoạt động theo quy trình vận hành.
- Bảo vệ VLAN quản trị, không cho người dùng thông thường truy cập giao diện quản trị thiết bị.
- Kiểm tra tính nhất quán của native VLAN, danh sách VLAN trunk và cấu hình spanning tree.

### 5.1. Ví dụ thiết kế cho một văn phòng

Một văn phòng có máy trạm nhân viên, máy chủ ứng dụng, điện thoại IP và mạng khách. Có thể phân chia như sau:

| VLAN ID | Tên | Subnet minh họa | Gateway | Mục đích |
|---:|---|---|---|---|
| 10 | USERS | 10.20.10.0/24 | 10.20.10.1 | Máy trạm nhân viên |
| 20 | SERVERS | 10.20.20.0/24 | 10.20.20.1 | Máy chủ ứng dụng |
| 30 | VOICE | 10.20.30.0/24 | 10.20.30.1 | Điện thoại IP |
| 40 | GUEST | 10.20.40.0/24 | 10.20.40.1 | Thiết bị khách |
| 99 | MGMT | 10.20.99.0/24 | 10.20.99.1 | Quản trị hạ tầng |
| 998 | PARKING | Không cấp subnet người dùng | Không dùng làm gateway người dùng | VLAN cách ly cổng chưa sử dụng |
| 999 | NATIVE | Không cấp subnet người dùng | Không dùng làm gateway người dùng | VLAN native trên trunk theo chính sách |

Đây chỉ là phương án minh họa. VLAN 998 và VLAN 999 không tự động trở thành vùng an toàn chỉ vì có số ID cao; cần bảo đảm cổng không sử dụng được vô hiệu hóa hoặc cách ly đúng cách, không gán cổng người dùng vào VLAN native và cấu hình native VLAN nhất quán.

Chính sách liên lạc có thể đặt như sau:

- USERS được truy cập các dịch vụ ứng dụng cần thiết trong SERVERS.
- GUEST chỉ được truy cập Internet và dịch vụ hạ tầng tối thiểu như DHCP, DNS theo thiết kế.
- VOICE được phép liên lạc với hệ thống tổng đài và các dịch vụ thoại.
- MGMT chỉ cho phép máy quản trị đã được xác thực truy cập thiết bị mạng.
- SERVERS chỉ mở dịch vụ đến các nguồn được phê duyệt.

VLAN tạo các vùng lớp 2. ACL hoặc firewall trên thiết bị lớp 3 mới thực thi các quy tắc giao tiếp giữa các vùng.

## 6. Theo dõi đường đi của frame và gói tin

Phân biệt rõ frame lớp 2 và gói IP lớp 3 giúp hiểu tại sao hai thiết bị cùng VLAN có thể giao tiếp trực tiếp, còn hai thiết bị khác VLAN phải qua gateway.

### 6.1. Hai thiết bị cùng VLAN

Giả sử PC A và PC B cùng thuộc VLAN 10 và cùng subnet IP:

1. PC A kiểm tra địa chỉ IP đích và xác định PC B nằm trong subnet cục bộ.
2. Nếu chưa biết MAC của PC B, PC A phát ARP Request broadcast trong VLAN 10.
3. Switch flood ARP Request đến các cổng thuộc VLAN 10 và các trunk đang mang VLAN 10.
4. PC B nhận yêu cầu và trả lời bằng ARP Reply.
5. PC A gửi frame unicast đến MAC của PC B. Switch chuyển tiếp frame dựa trên bảng MAC của VLAN 10.

Gói IP không cần đi qua router vì hai thiết bị ở cùng mạng IP và có thể trao đổi trực tiếp ở lớp 2.

### 6.2. Hai thiết bị khác VLAN

Giả sử PC A thuộc VLAN 10, PC B thuộc VLAN 20 và hai VLAN có subnet khác nhau:

1. PC A so sánh địa chỉ IP đích với subnet mask và nhận ra PC B ở mạng khác.
2. PC A tìm MAC của default gateway VLAN 10 bằng ARP.
3. PC A gửi frame đến MAC gateway; địa chỉ IP nguồn và đích trong gói IP vẫn là PC A và PC B.
4. Router hoặc switch lớp 3 nhận frame, xử lý gói IP và tra bảng định tuyến.
5. Nếu được phép, thiết bị lớp 3 chuyển gói ra VLAN 20, đóng gói vào frame Ethernet mới phù hợp với chặng tiếp theo.
6. Switch VLAN 20 chuyển frame đến PC B.

Địa chỉ MAC thay đổi theo từng chặng Ethernet được định tuyến, trong khi địa chỉ IP nguồn và đích thường được giữ nguyên nếu không có NAT. ACL hoặc firewall có thể chặn gói ở thiết bị lớp 3 trước khi nó đến VLAN đích.

## 7. Chẩn đoán sự cố VLAN và phân đoạn mạng

Khi một thiết bị không thể liên lạc, cần kiểm tra lần lượt từ cấu hình cổng, VLAN, trunk đến định tuyến và chính sách.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Hai thiết bị cùng nhóm không thấy nhau | Cổng access gán sai VLAN, VLAN chưa được tạo hoặc bảng MAC học sai | Kiểm tra VLAN của cổng, trạng thái link và MAC table theo VLAN |
| Thiết bị ở switch khác không liên lạc được dù cùng VLAN | VLAN bị thiếu trong allowed list của trunk hoặc trunk không hoạt động | Kiểm tra trạng thái trunk, danh sách VLAN được phép và cấu hình hai đầu |
| Một số frame bị phân loại sai | Native VLAN/PVID không nhất quán hoặc frame không thẻ được xử lý khác dự kiến | Kiểm tra cấu hình native VLAN và cách xử lý frame untagged |
| Cùng VLAN liên lạc được nhưng khác VLAN không được | Thiếu gateway, SVI/subinterface chưa hoạt động, thiếu route hoặc ACL chặn | Kiểm tra địa chỉ IP, default gateway, giao diện lớp 3, bảng định tuyến và ACL |
| Máy không nhận được địa chỉ DHCP | DHCP scope sai, VLAN không có relay hoặc trunk không mang VLAN | Kiểm tra DHCP server, relay, VLAN và đường đi broadcast/relay |
| Mạng có broadcast hoặc mất gói bất thường | Vòng lặp lớp 2, storm broadcast hoặc cấu hình spanning tree không phù hợp | Kiểm tra STP, trạng thái cổng, lưu lượng broadcast và log switch |

Một quy trình kiểm tra thực tế:

1. Xác nhận cáp, trạng thái link và tốc độ/duplex của cổng.
2. Xác nhận thiết bị đầu cuối nhận đúng VLAN và địa chỉ IP/subnet.
3. Kiểm tra default gateway có hoạt động và thiết bị có thể ARP gateway hay không.
4. Kiểm tra trunk giữa các switch có mang VLAN cần thiết và hai đầu có thống nhất cấu hình hay không.
5. Kiểm tra SVI hoặc subinterface, bảng định tuyến và ACL/firewall nếu lưu lượng đi qua VLAN khác.
6. Kiểm tra DHCP relay, DNS và các dịch vụ phụ thuộc nếu kết nối IP cơ bản đã hoạt động.
7. Đối chiếu log, bảng MAC, bảng ARP, thống kê broadcast và trạng thái spanning tree để tìm nguyên nhân ở lớp 2.

Các lệnh quan sát tùy hệ điều hành và hãng thiết bị. Những thông tin cần thu thập thường gồm danh sách VLAN, chế độ switchport, trạng thái trunk và VLAN được phép, MAC address table theo VLAN, trạng thái SVI, bảng định tuyến, bảng ARP/Neighbor và trạng thái spanning tree.

## Kết luận

Miền quảng bá xác định phạm vi các frame broadcast được chuyển tiếp trong mạng lớp 2. VLAN chia hạ tầng Ethernet thành nhiều miền quảng bá logic, cho phép nhóm thiết bị theo chức năng và giới hạn phạm vi lưu lượng lớp 2. Thẻ IEEE 802.1Q giúp nhận diện VLAN trên các liên kết trunk mang nhiều VLAN, còn cổng access thường kết nối thiết bị đầu cuối vào một VLAN cụ thể.

Các VLAN giao tiếp với nhau thông qua định tuyến lớp 3. Đây là vị trí thích hợp để áp dụng ACL, firewall và chính sách kiểm soát luồng dữ liệu. VLAN giúp tổ chức và phân đoạn mạng, nhưng không tự cung cấp mã hóa hay bảo đảm an toàn tuyệt đối. Một thiết kế tốt cần kết hợp VLAN, subnet, gateway, danh sách VLAN trên trunk, kiểm soát truy cập và giám sát vận hành.

Khi phân tích một mạng, hãy lần theo frame trong VLAN, xác định ranh giới broadcast, kiểm tra thẻ 802.1Q trên trunk và xác định nơi gói IP được định tuyến giữa các VLAN. Cách nhìn theo từng lớp giúp giải thích rõ vì sao một lưu lượng được chuyển tiếp, bị giới hạn hoặc bị chặn trong hệ thống Ethernet và IP.
