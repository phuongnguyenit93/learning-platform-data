# Unicast, broadcast, multicast và các phạm vi mạng

## 1. Vì sao cần nhiều kiểu truyền dữ liệu?

Khi một tiến trình gửi dữ liệu qua mạng, nó có thể muốn liên lạc với đúng một thiết bị, tất cả thiết bị trong một miền mạng, hoặc một nhóm thiết bị đã đăng ký quan tâm đến nội dung. Cách chọn đích truyền ảnh hưởng đến số bản sao gói tin, tải mạng, cách router và switch xử lý, cũng như khả năng mở rộng của ứng dụng.

Ba mô hình cơ bản:

- **Unicast**: một nguồn gửi đến một đích cụ thể.
- **Broadcast**: một nguồn gửi đến mọi thiết bị trong phạm vi broadcast được xác định.
- **Multicast**: một nguồn gửi đến một nhóm người nhận đã tham gia nhóm.

Đây là các mô hình phân phối gói tin, không phải ba loại cáp hay ba giao thức ứng dụng. Ethernet, IP, UDP và các giao thức quản lý thành viên nhóm phối hợp để thực hiện chúng ở các tầng khác nhau.

Chủ đề thuộc chương Nền tảng mạng của Computer Science System Foundations. Nó kết nối địa chỉ MAC/IP, switch, router, VLAN, subnet, IGMP, MLD và multicast routing để giải thích một gói tin được phân phối đến ai, phạm vi của nó kết thúc ở đâu và khi nào nên chọn từng mô hình.

## 2. Phân biệt tầng liên kết dữ liệu và tầng mạng

Unicast, broadcast và multicast có thể xuất hiện ở cả tầng liên kết dữ liệu (Layer 2) và tầng mạng (Layer 3), nhưng phạm vi và cách xử lý khác nhau.

| Tầng | Địa chỉ đích | Thiết bị xử lý chính | Phạm vi thường gặp |
|---|---|---|---|
| Ethernet / Layer 2 | MAC unicast, broadcast hoặc multicast | Switch, bridge, NIC | Một VLAN hoặc broadcast domain |
| IP / Layer 3 | IPv4/IPv6 unicast hoặc multicast; IPv4 còn có broadcast | Router, host IP stack | Một subnet, một link hoặc nhiều mạng được định tuyến |

Một Ethernet broadcast thường được switch phát ra các cổng trong cùng VLAN, nhưng router không chuyển tiếp frame đó sang mạng khác. IP multicast có thể được định tuyến qua nhiều subnet nếu các router và mạng được cấu hình hỗ trợ multicast.

Vì vậy, khi nói “broadcast đến cả mạng”, cần hỏi đang nói đến broadcast Ethernet, IPv4 broadcast hay một cơ chế broadcast ở tầng ứng dụng.

## 3. Unicast: một nguồn đến một đích

**Unicast** là mô hình truyền một-một. Gói tin có địa chỉ đích xác định một interface hoặc endpoint cụ thể.

Ví dụ:

- Trình duyệt kết nối đến địa chỉ IP của một web server.
- Một máy client gửi truy vấn DNS unicast đến resolver.
- Một máy chủ gửi phản hồi TCP đến client đã mở kết nối.
- Một thiết bị gửi log đến một collector cụ thể.

~~~mermaid
flowchart LR
    S["Nguồn"] --> D["Đích A"]
~~~

### 3.1. Địa chỉ unicast

Ở Ethernet, MAC unicast thường nhận diện một interface mạng. Ở IP, địa chỉ unicast được gán cho một interface hoặc được định tuyến đến interface đó. Một địa chỉ IP có thể thay đổi theo DHCP, cấu hình hoặc di chuyển workload.

Unicast không nhất thiết có nghĩa chỉ một người dùng cuối nhận dữ liệu: server có thể đứng sau load balancer, NAT hoặc anycast. Ở tầng IP, gói tin vẫn được gửi đến một địa chỉ đích cụ thể.

### 3.2. Ưu điểm và chi phí

Ưu điểm:

- Dễ kiểm soát đường đi và quyền truy cập đến từng đích.
- Tương thích rộng với TCP và phần lớn ứng dụng client-server.
- Có thể áp dụng định tuyến, firewall, QoS và giám sát theo endpoint.

Chi phí:

- Nếu gửi cùng nội dung đến nhiều người nhận, nguồn có thể phải tạo nhiều luồng hoặc nhiều bản sao.
- Số kết nối và lượng dữ liệu phát ra có thể tăng theo số người nhận.
- Một nguồn duy nhất có thể trở thành nút thắt băng thông.

## 4. Broadcast ở tầng Ethernet

Ethernet broadcast sử dụng địa chỉ MAC đích:

~~~text
FF:FF:FF:FF:FF:FF
~~~

Switch nhận frame broadcast sẽ flood frame ra các cổng phù hợp trong cùng VLAN, ngoại trừ cổng nhận frame. Mọi thiết bị trong broadcast domain có thể nhận frame và quyết định ở network stack hoặc ứng dụng xem có cần xử lý hay không.

~~~mermaid
flowchart TD
    S["Máy A phát broadcast"] --> SW["Switch trong VLAN 10"]
    SW --> B["Máy B"]
    SW --> C["Máy C"]
    SW --> D["Máy D"]
    SW --> E["Máy E"]
~~~

### 4.1. Broadcast domain

Broadcast domain là phạm vi Layer 2 mà frame broadcast được phân phối. VLAN thường tạo ranh giới broadcast domain trên switch được quản lý.

Một switch có thể có nhiều VLAN độc lập. Frame broadcast của VLAN 10 không được flood sang VLAN 20 chỉ vì cả hai VLAN nằm trên cùng switch.

### 4.2. Router không chuyển tiếp Ethernet broadcast

Router kết thúc frame Layer 2 ở interface nhận, xử lý gói IP bên trong và tạo frame mới cho link tiếp theo. Nó không chuyển tiếp frame Ethernet broadcast nguyên trạng sang interface khác.

Điều này giới hạn broadcast Layer 2 trong broadcast domain, trừ các cơ chế relay ở tầng cao hơn.

### 4.3. Broadcast không có nghĩa mọi host đều xử lý

NIC hoặc kernel có thể nhận frame nhưng host vẫn lọc theo protocol, địa chỉ đích, socket và firewall. “Được phân phối đến link” không đồng nghĩa ứng dụng trên mọi host đều nhận được dữ liệu.

## 5. IPv4 broadcast

IPv4 có hai dạng broadcast thường được nhắc đến:

1. **Limited broadcast**: địa chỉ `255.255.255.255`, chỉ dùng trên link cục bộ và không được router chuyển tiếp.
2. **Directed broadcast**: địa chỉ có phần host của một subnet gồm toàn bit 1, ví dụ `192.0.2.255` đối với subnet `192.0.2.0/24`.

### 5.1. Limited broadcast

Một host có thể dùng `255.255.255.255` khi chưa biết địa chỉ subnet hoặc cần phát thông điệp trong link hiện tại, ví dụ một số bước đầu của DHCP.

Router không chuyển tiếp limited broadcast sang mạng khác.

### 5.2. Directed broadcast

Với subnet `192.0.2.0/24`:

- Network address: `192.0.2.0`.
- Host address có thể gán: `192.0.2.1` đến `192.0.2.254`.
- Directed broadcast: `192.0.2.255`.

Về mặt khái niệm, directed broadcast nhắm đến mọi host của một subnet đích. Tuy nhiên, router hiện đại thường tắt forwarding directed broadcast theo mặc định vì nguy cơ bị lạm dụng trong tấn công khuếch đại như Smurf.

### 5.3. Broadcast không phải địa chỉ host thông thường

Không gán địa chỉ broadcast làm địa chỉ unicast cho một host trong subnet. Với subnet mask khác nhau, địa chỉ broadcast cũng khác nhau; cần tính theo prefix thực tế thay vì luôn giả định octet cuối là `255`.

## 6. IPv6 không có broadcast

IPv6 loại bỏ broadcast ở tầng IP. Các chức năng cần khám phá hoặc gửi đến nhiều node sử dụng multicast.

Ví dụ:

- Neighbor Discovery dùng multicast thay cho ARP broadcast.
- Một số thông điệp điều khiển gửi đến nhóm all-nodes hoặc all-routers.
- DHCPv6 và các cơ chế discovery sử dụng multicast theo quy tắc riêng.

Việc bỏ broadcast giúp tránh buộc mọi node trên link xử lý mọi loại yêu cầu broadcast. Tuy nhiên, multicast vẫn có thể tạo tải nếu nhóm quá rộng hoặc switch không kiểm soát phân phối hiệu quả.

## 7. Multicast: một nguồn đến một nhóm

**Multicast** là mô hình một-nhiều theo nhóm. Nguồn gửi một luồng dữ liệu đến địa chỉ nhóm; mạng phân phối dữ liệu đến những nơi có receiver đã tham gia nhóm đó.

~~~mermaid
flowchart TD
    S["Nguồn multicast"] --> R["Mạng multicast"]
    R --> A["Receiver A: đã join"]
    R --> B["Receiver B: đã join"]
    R --> C["Receiver C: đã join"]
~~~

Nếu receiver D không tham gia nhóm, mạng có thể không chuyển luồng multicast đến nhánh chứa D, tùy cơ chế multicast và cấu hình switch/router.

### 7.1. Group membership

Receiver đăng ký quan tâm đến một multicast group. Giao thức quản lý membership thông báo trạng thái tham gia/rời nhóm cho mạng:

- IGMP dùng trong IPv4.
- MLD dùng trong IPv6.

Các giao thức này giúp router và switch biết có receiver nào trên một link quan tâm đến nhóm. Chúng không tự mang nội dung video, audio hoặc dữ liệu ứng dụng.

### 7.2. Multicast không tạo một kết nối riêng cho từng receiver

Nguồn thường phát một luồng đến group address. Router tạo các nhánh phân phối khi cần, thay vì yêu cầu nguồn gửi một bản sao độc lập cho từng receiver.

Multicast có thể tiết kiệm băng thông trên các nhánh mạng dùng chung, nhưng không loại bỏ chi phí tại receiver, router, switch hoặc hệ thống quản lý membership.

## 8. Địa chỉ IPv4 multicast

IPv4 multicast dùng dải địa chỉ Class D:

~~~text
224.0.0.0/4
~~~

Tương đương từ `224.0.0.0` đến `239.255.255.255`.

Một số dải và nhóm thường gặp:

| Địa chỉ hoặc dải | Ý nghĩa |
|---|---|
| `224.0.0.0/24` | Multicast link-local cho control traffic; router không forward như multicast thông thường |
| `224.0.0.1` | All Systems trên link |
| `224.0.0.2` | All Routers trên link |
| `224.0.0.251` | mDNS |
| `232.0.0.0/8` | Source-Specific Multicast (SSM) |
| `239.0.0.0/8` | Administratively scoped multicast |

Địa chỉ trong bảng là địa chỉ nhóm, không phải địa chỉ unicast của máy chủ hay receiver.

### 8.1. Link-local multicast

Nhóm trong `224.0.0.0/24` được dành cho các giao thức điều khiển trên link. Router không chuyển tiếp loại multicast link-local này sang link khác.

Ví dụ `224.0.0.251` được mDNS dùng để khám phá dịch vụ trong link cục bộ. Nó không phải cách gửi mDNS toàn Internet.

### 8.2. Administratively scoped multicast

Dải `239.0.0.0/8` được dành cho phạm vi quản trị. Tổ chức có thể phân chia và giới hạn việc định tuyến nhóm trong mạng nội bộ theo chính sách.

Administratively scoped không có nghĩa router tự động chặn mọi gói tin. Quản trị viên phải cấu hình ranh giới và chính sách multicast phù hợp.

### 8.3. Source-Specific Multicast

Trong SSM, receiver đăng ký một cặp nguồn và nhóm (S,G), thay vì chỉ đăng ký nhóm G. Nhờ vậy, mạng biết receiver muốn nhận luồng từ nguồn nào.

IPv4 SSM thường dùng dải `232.0.0.0/8`. SSM giảm nhu cầu rendezvous point trong mô hình PIM-SSM và giúp tránh nhận luồng từ nguồn không mong muốn trong cùng group.

## 9. Địa chỉ IPv6 multicast và scope

IPv6 multicast dùng prefix:

~~~text
FF00::/8
~~~

Địa chỉ multicast có các trường biểu diễn flags và scope. Scope xác định phạm vi mà nhóm có ý nghĩa, ví dụ node-local, link-local, site-local, organization-local hoặc global.

Sau byte prefix `FF`, phần đầu địa chỉ chứa 4 bit flags và 4 bit scope; 112 bit còn lại nhận diện multicast group. Một số giá trị scope thường gặp:

| Scope nibble | Tên phạm vi |
|---:|---|
| 1 | Interface-local |
| 2 | Link-local |
| 3 | Realm-local |
| 4 | Admin-local |
| 5 | Site-local |
| 8 | Organization-local |
| E | Global |

Scope 0 và F được dành riêng. Việc dùng các scope rộng hơn link-local phụ thuộc cấu hình và chính sách mạng; không nên giả định mọi router đều chuyển tiếp chúng.

Một số nhóm phổ biến:

| Địa chỉ | Ý nghĩa |
|---|---|
| `FF02::1` | All Nodes trên link |
| `FF02::2` | All Routers trên link |
| `FF02::1:FF00:0/104` | Prefix của solicited-node multicast |

`FF02` biểu thị multicast có link-local scope. Router không forward gói tin đến nhóm link-local sang link khác.

### 9.1. Solicited-node multicast

Mỗi địa chỉ unicast IPv6 thường tương ứng với một solicited-node multicast address được tạo từ 24 bit thấp của địa chỉ unicast. Neighbor Discovery dùng nhóm này để tìm node sở hữu địa chỉ IPv6 mà không phải broadcast đến mọi node.

Nhiều địa chỉ unicast có thể ánh xạ vào cùng solicited-node group do chỉ dùng 24 bit thấp. Host vẫn kiểm tra target address trong Neighbor Solicitation để xác định thông điệp có liên quan đến mình hay không.

### 9.2. Scope không phải TTL

IPv6 multicast có scope trong địa chỉ và còn có Hop Limit trong header. Scope quy định phạm vi logic của nhóm; Hop Limit giới hạn số lần chuyển tiếp ở Layer 3.

Không nên coi hai trường này là một. Hop Limit thấp không thay thế việc chọn multicast scope hoặc cấu hình ranh giới mạng đúng.

## 10. Ánh xạ IP multicast sang Ethernet MAC

Trên Ethernet, multicast IP cần được mang trong frame có MAC multicast tương ứng.

### 10.1. IPv4 multicast MAC

IPv4 multicast MAC có dạng:

~~~text
01:00:5E:xx:xx:xx
~~~

Ánh xạ sử dụng 23 bit thấp của địa chỉ IPv4 multicast. Vì IPv4 multicast group có 28 bit biến thiên, 5 bit bị bỏ qua trong ánh xạ. Do đó, nhiều địa chỉ IPv4 multicast khác nhau có thể ánh xạ đến cùng một MAC multicast.

NIC hoặc IP stack cần kiểm tra địa chỉ IP multicast bên trong frame để lọc nhóm thực sự.

### 10.2. IPv6 multicast MAC

IPv6 multicast MAC Ethernet có dạng:

~~~text
33:33:xx:xx:xx:xx
~~~

Bốn byte cuối được lấy từ 32 bit thấp của địa chỉ IPv6 multicast. Ánh xạ này cũng có thể có nhiều IPv6 group cùng MAC do chỉ dùng 32 bit thấp.

### 10.3. Hệ quả của ánh xạ nhiều-một

Switch hoặc NIC lọc ở tầng MAC có thể nhận một frame có MAC phù hợp nhưng địa chỉ IP group bên trong không phải nhóm mà host thực sự đăng ký. IP stack sẽ tiếp tục lọc.

Vì ánh xạ MAC không duy nhất, việc chỉ quan sát MAC multicast không đủ để xác định group IP đích.

## 11. IGMP trong IPv4

**Internet Group Management Protocol (IGMP)** quản lý membership multicast IPv4 trên một link. Host dùng IGMP để báo cho multicast router biết nó muốn nhận hoặc không còn muốn nhận một nhóm.

IGMP không định tuyến luồng multicast giữa các router. Việc xây dựng cây phân phối liên mạng thuộc các giao thức multicast routing như PIM.

### 11.1. IGMP membership report

Khi ứng dụng tham gia một nhóm, host có thể gửi Membership Report. Multicast router hoặc IGMP snooping switch dùng thông tin đó để quyết định nhánh nào cần nhận multicast.

### 11.2. IGMP querier

Một router hoặc thiết bị mạng có hỗ trợ IGMP querier trên VLAN có thể định kỳ gửi Membership Query để kiểm tra còn receiver quan tâm đến nhóm không. Thiết bị làm querier không nhất thiết phải thực hiện multicast routing.

Host phản hồi report theo quy tắc IGMP. Cơ chế này giúp thiết bị mạng cập nhật membership khi ứng dụng rời nhóm hoặc host tắt đột ngột.

### 11.3. Các phiên bản IGMP

| Phiên bản | Khả năng khái quát |
|---|---|
| IGMPv1 | Membership query/report cơ bản |
| IGMPv2 | Có Leave Group và cơ chế query cụ thể hơn |
| IGMPv3 | Hỗ trợ source filtering, nền tảng cho SSM |

Thiết bị mạng cần hỗ trợ phiên bản phù hợp với host và mô hình multicast được triển khai.

## 12. MLD trong IPv6

**Multicast Listener Discovery (MLD)** là cơ chế quản lý membership multicast của IPv6. MLD hoạt động dựa trên ICMPv6 và có vai trò tương tự IGMP trong IPv4.

- MLDv1 hỗ trợ báo cáo membership cơ bản.
- MLDv2 hỗ trợ source filtering, phục vụ các mô hình như SSM.
- Router gửi query để xác định còn listener trên link.
- Host gửi listener report khi tham gia hoặc thay đổi membership.

Switch hỗ trợ MLD snooping có thể theo dõi report để chỉ chuyển frame multicast đến các cổng có listener phù hợp.

## 13. IGMP snooping và MLD snooping

Nếu switch không biết cổng nào có receiver multicast, nó có thể flood frame multicast trong VLAN như một dạng traffic chưa biết đích. **IGMP snooping** và **MLD snooping** cho phép switch quan sát thông điệp membership để xây dựng bảng group-to-port.

~~~mermaid
flowchart TD
    S["Nguồn multicast"] --> SW["Switch có IGMP snooping"]
    SW --> A["Port 1: có receiver"]
    SW --> B["Port 2: có receiver"]
    SW -. "không chuyển nếu không có membership" .-> C["Port 3: không có receiver"]
~~~

### 13.1. Snooping không phải routing

Snooping chỉ điều khiển việc chuyển frame multicast trong Layer 2 domain. Nó không tạo đường multicast qua router và không thay thế PIM hoặc giao thức định tuyến multicast.

### 13.2. Querier và trạng thái membership

Một số switch cần có IGMP/MLD querier hoạt động trên VLAN để membership được duy trì và hết hạn đúng. Nếu không có querier, bảng snooping có thể stale hoặc hết hạn theo hành vi riêng của thiết bị.

### 13.3. Fast leave

Một số switch hỗ trợ fast-leave để xóa ngay port membership khi nhận Leave. Tùy chọn này cần thận trọng nếu phía sau một port có nhiều receiver: một host rời nhóm có thể khiến luồng bị ngắt cho host khác còn đang tham gia.

## 14. Multicast routing

Để multicast đi qua nhiều subnet, router cần biết nhánh nào có receiver và xây dựng cây phân phối. Multicast routing khác với unicast routing: thay vì chọn một next hop cho một đích đơn, router có thể sao chép packet sang nhiều interface cần thiết.

### 14.1. PIM

**Protocol Independent Multicast (PIM)** sử dụng thông tin từ unicast routing table hoặc RPF check để xây dựng đường multicast. “Protocol independent” nghĩa là PIM không tự cung cấp một giao thức unicast routing riêng; nó dựa vào thông tin định tuyến unicast hiện có.

### 14.2. Reverse Path Forwarding check

RPF check giúp ngăn multicast packet đi vòng lặp. Router kiểm tra packet có đến từ interface mà nó dùng để đi ngược về source theo unicast routing hay không. Nếu không phù hợp, packet có thể bị loại.

### 14.3. Sparse mode và rendezvous point

PIM Sparse Mode thường xây shared tree qua một **Rendezvous Point (RP)** trong giai đoạn đầu. Router gần receiver gửi yêu cầu tham gia cây hướng về RP; router gần nguồn đăng ký nguồn với RP bằng PIM Register. Sau đó, router có thể chuyển sang source-specific shortest-path tree tùy chính sách.

RP là điểm điều phối trong mô hình ASM; nó không nhất thiết nằm trên đường dữ liệu tối ưu lâu dài.

### 14.4. SSM

PIM-SSM dùng cặp (S,G), tức receiver nêu rõ source và group. Nó tránh một số phức tạp của RP và thường phù hợp khi ứng dụng biết địa chỉ nguồn multicast.

### 14.5. Multicast không tự động đi qua Internet

Dù địa chỉ multicast là địa chỉ IP, không có nghĩa mọi ISP hoặc router trên Internet đều chuyển tiếp nó. Multicast routing liên miền không được triển khai phổ biến như unicast routing; phần lớn multicast thực tế được giới hạn trong mạng doanh nghiệp, nhà cung cấp hoặc hạ tầng chuyên biệt.

## 15. TTL, Hop Limit và phạm vi truyền

IPv4 dùng TTL trong header IP; IPv6 dùng Hop Limit. Mỗi router giảm giá trị khi chuyển tiếp. Khi giá trị về 0, packet bị loại.

Đối với multicast, TTL/Hop Limit có thể giới hạn phạm vi phân phối, nhưng không thay thế địa chỉ group scope hoặc chính sách router.

- IPv4 multicast link-local control group có quy tắc không forward riêng.
- IPv6 link-local multicast scope không được router chuyển tiếp.
- Multicast administratively scoped cần ranh giới quản trị được cấu hình.
- Một TTL thấp có thể giới hạn số hop nhưng không đảm bảo đúng ranh giới tổ chức nếu topology thay đổi.

Không nên dùng TTL như cơ chế xác thực hoặc bảo mật. ACL, multicast boundary và chính sách membership vẫn cần thiết.

## 16. Các phạm vi mạng thường gặp

Từ “scope” có thể chỉ phạm vi địa chỉ, phạm vi chuyển tiếp hoặc ranh giới quản trị. Cần phân biệt:

| Phạm vi | Ý nghĩa | Ví dụ |
|---|---|---|
| Host-local | Chỉ trong cùng host | Loopback `127.0.0.1`, `::1` |
| Link-local | Một link Layer 2, không qua router | IPv4 `169.254.0.0/16`, IPv6 `fe80::/10`, IPv6 multicast `ff02::/16` |
| Subnet | Một prefix IP | `192.0.2.0/24` |
| Broadcast domain | Phạm vi Ethernet broadcast | Một VLAN |
| Routed network | Nhiều subnet nối qua router | Mạng campus hoặc doanh nghiệp |
| Administrative scope | Phạm vi được tổ chức quản lý | IPv4 multicast `239.0.0.0/8` |
| Global | Phạm vi định tuyến toàn cầu theo chính sách | Unicast public IP; IPv6 multicast global scope khi được hỗ trợ |

Subnet và broadcast domain thường được thiết kế tương ứng trong LAN, nhưng không phải khái niệm đồng nhất. Một VLAN có thể chứa nhiều subnet IP; một subnet cũng có thể được kéo qua hạ tầng Layer 2 phức tạp.

### 16.1. Link-local không có nghĩa host-local

Link-local cho phép giao tiếp với các node khác trên cùng link. Host-local chỉ cho phép giao tiếp bên trong một máy. Ví dụ `fe80::/10` là IPv6 unicast link-local, không phải loopback.

### 16.2. Phạm vi multicast IPv6

Scope field trong IPv6 multicast biểu thị phạm vi như interface-local, link-local, realm-local, admin-local, site-local, organization-local và global. Các router cần tuân thủ scope và cấu hình boundary tương ứng.

Một số scope cũ hoặc ít dùng có thể không được triển khai đồng nhất. Khi thiết kế, hãy dùng scope được định nghĩa và hỗ trợ bởi thiết bị trong mạng.

## 17. Broadcast, multicast và các giao thức quen thuộc

| Giao thức/tình huống | Mô hình thường dùng | Lý do |
|---|---|---|
| ARP request trong IPv4 LAN | Ethernet broadcast | Tìm MAC của IPv4 target trong link |
| DHCP Discover | IPv4 broadcast trong giai đoạn client chưa có cấu hình | Tìm DHCP server hoặc relay |
| DHCP relay | Unicast giữa relay và server | Chuyển yêu cầu qua ranh giới subnet |
| mDNS | Multicast link-local | Khám phá dịch vụ trong link |
| IPv6 Neighbor Discovery | IPv6 multicast | Tìm neighbor và router |
| OSPF trên broadcast-capable network | IP multicast cho một số thông điệp | Trao đổi thông tin với router trên link |
| IPTV trong mạng nhà cung cấp | Multicast | Phân phối cùng luồng đến nhiều thuê bao |
| Web/API thông thường | Unicast | Request/response với endpoint cụ thể |

### 17.1. ARP

Khi host IPv4 cần tìm MAC của một địa chỉ cùng subnet, nó gửi ARP Request dưới dạng Ethernet broadcast. Host có IP đích trả lời thường bằng unicast đến requester.

ARP không được router chuyển tiếp sang subnet khác. Nếu đích ở mạng khác, host tìm MAC của default gateway thay vì ARP trực tiếp cho host ở xa.

### 17.2. DHCP

Client chưa có địa chỉ IP có thể phát DHCP Discover bằng broadcast. DHCP relay agent nhận yêu cầu ở subnet client và chuyển tiếp đến DHCP server qua unicast hoặc cơ chế relay phù hợp.

DHCP cho thấy một ứng dụng có thể dùng broadcast ở đoạn đầu và unicast ở các đoạn sau.

### 17.3. mDNS và service discovery

mDNS dùng multicast link-local để các thiết bị trong cùng link hỏi và trả lời tên hoặc dịch vụ. Nếu cần khám phá qua nhiều subnet, thường cần DNS-SD với unicast DNS hoặc một cơ chế gateway/reflector được cấu hình rõ ràng.

Không nên mở rộng multicast link-local một cách tùy tiện vì điều đó làm thay đổi ranh giới khám phá và có thể tạo rò rỉ thông tin dịch vụ.

## 18. Multicast và UDP

IP multicast thường được dùng cùng UDP vì UDP hỗ trợ datagram không thiết lập kết nối và một luồng có thể được nhận bởi nhiều receiver.

TCP được thiết kế cho kết nối unicast giữa hai endpoint; không có cơ chế TCP multicast tiêu chuẩn tương đương một kết nối gửi đến nhiều receiver.

### 18.1. UDP multicast không tự bảo đảm tin cậy

UDP không đảm bảo:

- Mọi receiver đều nhận packet.
- Packet đến đúng thứ tự.
- Không có packet trùng.
- Receiver đủ nhanh để xử lý dữ liệu.
- Packet bị mất sẽ được truyền lại.

Ứng dụng streaming hoặc telemetry có thể chấp nhận mất một số packet. Nếu cần độ tin cậy, ứng dụng có thể bổ sung sequence number, FEC, NACK, repair server hoặc cơ chế truyền lại phù hợp.

### 18.2. Một nguồn, nhiều receiver

Nếu nguồn gửi cùng một video đến 1.000 receiver bằng unicast, nguồn hoặc hạ tầng phân phối phải tạo nhiều luồng dữ liệu. Với multicast, nguồn có thể phát một luồng và mạng sao chép ở các điểm phân nhánh.

Multicast tiết kiệm băng thông trên các liên kết chung, nhưng receiver cuối vẫn cần băng thông để nhận toàn bộ luồng.

## 19. Anycast khác unicast, broadcast và multicast

**Anycast** dùng cùng một địa chỉ IP unicast được quảng bá từ nhiều vị trí. Hệ thống định tuyến chọn một vị trí theo metric và chính sách routing.

~~~mermaid
flowchart TD
    C["Client"] --> R["Hệ thống định tuyến"]
    R --> A["Server location A"]
    R --> B["Server location B"]
    R --> D["Server location C"]
~~~

Một client thường được đưa đến một instance trong số nhiều instance có cùng địa chỉ, không phải tất cả instance cùng nhận một packet.

| Mô hình | Đích logic | Số nhóm nhận |
|---|---|---|
| Unicast | Một endpoint | Một |
| Broadcast | Mọi node trong phạm vi | Tất cả node trong scope |
| Multicast | Một group | Các thành viên group |
| Anycast | Một trong nhiều endpoint cùng địa chỉ | Một endpoint được routing chọn |

Anycast thường được dùng cho DNS resolver, CDN edge và dịch vụ cần đưa client đến điểm phục vụ phù hợp.

## 20. Hiệu năng và khả năng mở rộng

### 20.1. Unicast

Chi phí phát dữ liệu thường tăng theo số receiver nếu nguồn phải gửi một bản sao riêng cho mỗi người. Load balancer, CDN và cache có thể phân phối tải, nhưng vẫn cần tài nguyên cho từng luồng.

### 20.2. Broadcast

Broadcast tạo tải cho mọi node trong broadcast domain, kể cả node không quan tâm đến nội dung. Khi số thiết bị và tần suất broadcast tăng, CPU host và switch có thể chịu áp lực.

### 20.3. Multicast

Multicast có thể giảm số bản sao trên các liên kết dùng chung. Mạng chỉ phân phối đến các nhánh có receiver nếu membership và multicast routing hoạt động đúng.

Tuy nhiên:

- Router và switch phải hỗ trợ, cấu hình multicast.
- Membership phải được duy trì chính xác.
- Luồng multicast có thể cạnh tranh băng thông với unicast.
- Mất packet có thể ảnh hưởng đồng thời nhiều receiver.
- Debug và observability phức tạp hơn unicast.

## 21. Bảo mật và rủi ro vận hành

### 21.1. Broadcast storm

Broadcast storm xảy ra khi broadcast traffic tăng rất lớn, thường do loop Layer 2, thiết bị lỗi hoặc ứng dụng phát quá nhiều. Nó có thể chiếm băng thông và làm CPU switch/host quá tải.

Biện pháp:

- Thiết kế topology Layer 2 tránh loop và dùng STP/RSTP phù hợp.
- Giới hạn broadcast domain bằng VLAN hợp lý.
- Dùng storm control theo chính sách.
- Theo dõi broadcast rate và port utilization.

### 21.2. Smurf và directed broadcast

Smurf là kiểu tấn công khuếch đại cũ, trong đó attacker giả mạo địa chỉ nguồn của nạn nhân rồi gửi ICMP Echo Request đến directed broadcast. Nhiều host phản hồi về nạn nhân.

Tắt directed-broadcast forwarding trên router biên là biện pháp quan trọng để giảm nguy cơ này. Firewall và chống spoofing ở mạng biên cũng cần được cấu hình phù hợp.

### 21.3. Multicast leakage

Nếu multicast boundary hoặc ACL cấu hình sai, luồng có thể đi đến nơi không mong muốn. Điều này có thể làm lộ video, audio, dữ liệu telemetry hoặc nội dung nội bộ.

### 21.4. Membership không phải xác thực

IGMP/MLD join chỉ cho biết host muốn nhận group. Nó không xác minh danh tính người dùng hoặc quyền xem nội dung.

Nếu nội dung nhạy cảm, cần xác thực và mã hóa ở tầng ứng dụng hoặc cơ chế bảo vệ phù hợp. Không coi việc group address khó đoán là một ranh giới bảo mật.

### 21.5. Kiểm soát thực tế

- Dùng ACL và multicast boundary để giới hạn nguồn, nhóm và phạm vi.
- Chỉ bật multicast routing ở nơi cần thiết.
- Giám sát membership, source và traffic rate.
- Giới hạn tốc độ broadcast/multicast khi thiết bị hỗ trợ.
- Mã hóa nội dung nhạy cảm ở tầng ứng dụng.
- Không xem IGMP snooping là firewall hoặc cơ chế xác thực.

## 22. Quan sát và chẩn đoán

Các công cụ Linux hữu ích:

~~~bash
ip addr
ip route
ip maddr show
ip -6 maddr show
ip link show
bridge mdb show
tcpdump -ni eth0 'ether broadcast or multicast'
tcpdump -ni eth0 'igmp or icmp6'
~~~

Ý nghĩa:

- `ip maddr` hiển thị địa chỉ multicast mà interface tham gia.
- `bridge mdb` hiển thị multicast database trên bridge hỗ trợ snooping.
- `tcpdump` giúp quan sát frame broadcast/multicast, IGMP và ICMPv6.
- `ip route` cho biết đường unicast; nó không tự cho biết đầy đủ multicast forwarding state.

Trên router hoặc switch chuyên dụng, cần kiểm tra thêm IGMP/MLD membership table, querier state, multicast routing table, RPF interface và PIM neighbor.

### 22.1. Kiểm tra frame và địa chỉ IP

Khi capture Ethernet, hãy xem cả:

- Destination MAC.
- EtherType.
- Destination IP.
- TTL/Hop Limit.
- UDP port hoặc protocol payload.

MAC multicast không xác định duy nhất IPv4/IPv6 multicast group vì ánh xạ MAC có thể nhiều-một.

### 22.2. Vì sao receiver không nhận multicast?

Các nguyên nhân thường gặp:

- Ứng dụng chưa join đúng group/interface.
- Chọn sai network interface hoặc source address.
- IGMP/MLD report không đến được querier.
- Switch snooping không có querier hoặc membership đã hết hạn.
- Router không có multicast route hoặc RPF check thất bại.
- ACL/firewall chặn group hoặc UDP port.
- TTL/Hop Limit hoặc scope không đủ.
- Nguồn không phát hoặc phát sai địa chỉ/port.

## 23. Chọn mô hình truyền theo tình huống

| Nhu cầu | Mô hình thường phù hợp | Lý do |
|---|---|---|
| Client gọi API hoặc web server | Unicast | Một request đến endpoint cụ thể |
| Host tìm MAC của IPv4 neighbor | Broadcast ở Layer 2 | Chưa biết MAC đích |
| Client chưa có IP tìm DHCP server | Broadcast và/hoặc relay | Discovery ban đầu trong subnet |
| Khám phá dịch vụ trong LAN nhỏ | Link-local multicast | Chỉ các host cùng link tham gia |
| Phát IPTV đến nhiều thuê bao trong mạng được quản lý | Multicast | Chia sẻ luồng trên liên kết chung |
| Gửi log riêng đến collector | Unicast | Cần định tuyến và kiểm soát đích |
| Cập nhật trạng thái đến mọi node trong VLAN | Broadcast nếu payload thực sự cần mọi node; nếu không, cân nhắc group | Tránh phát thừa |
| Đưa client đến điểm dịch vụ gần theo routing | Anycast | Một trong nhiều instance phục vụ request |

Đừng chọn broadcast chỉ vì nó dễ lập trình. Nếu chỉ một nhóm nhỏ cần dữ liệu, multicast hoặc một hệ thống pub/sub ở tầng ứng dụng thường phù hợp hơn.

## 24. Tự kiểm tra

1. Unicast, broadcast và multicast khác nhau về tập người nhận như thế nào?
2. Ethernet broadcast dùng MAC đích nào?
3. Broadcast domain thường liên hệ với VLAN ra sao?
4. Router có chuyển tiếp Ethernet broadcast không?
5. Limited broadcast IPv4 khác directed broadcast như thế nào?
6. Vì sao IPv6 không dùng broadcast?
7. IPv4 multicast dùng dải địa chỉ nào?
8. Dải `224.0.0.0/24` có đặc điểm gì?
9. Địa chỉ `239.0.0.0/8` dùng cho mục đích nào?
10. IPv6 multicast dùng prefix nào và scope được biểu diễn ra sao?
11. IGMP và MLD làm nhiệm vụ gì?
12. IGMP snooping khác multicast routing như thế nào?
13. Vì sao cần querier?
14. PIM và RPF tham gia vào multicast routing ra sao?
15. TTL/Hop Limit khác multicast scope như thế nào?
16. Anycast khác multicast như thế nào?
17. Vì sao UDP multicast không tự bảo đảm reliable delivery?
18. Những nguyên nhân nào khiến receiver không nhận được multicast?
19. Vì sao multicast group membership không phải xác thực?
20. Khi nào nên dùng unicast thay cho broadcast?

**Gợi ý trả lời:** Unicast gửi đến một đích, broadcast đến mọi node trong scope, multicast đến group member; Ethernet broadcast dùng FF:FF:FF:FF:FF:FF; VLAN thường tạo broadcast domain; router không chuyển tiếp frame broadcast; limited broadcast chỉ trong link còn directed broadcast nhắm subnet; IPv6 dùng multicast cho discovery thay broadcast; IPv4 multicast là 224.0.0.0/4; 224.0.0.0/24 là link-local control; 239/8 là administratively scoped; IPv6 multicast là FF00::/8 với scope field; IGMP/MLD quản lý membership; snooping kiểm soát port trong Layer 2 còn PIM định tuyến giữa subnet; querier duy trì membership; PIM xây cây và RPF kiểm tra hướng nguồn; TTL/Hop Limit đếm hop còn scope quy định phạm vi logic; anycast chọn một instance theo routing còn multicast phân phối đến group; UDP không có ACK/retransmission mặc định; join/interface/querier/snooping/RPF/ACL/TTL đều có thể gây lỗi; membership không xác minh quyền; unicast phù hợp khi có đích cụ thể hoặc cần kiểm soát từng phiên.

## 25. Kết luận

Unicast, broadcast và multicast mô tả ba cách phân phối dữ liệu với tập người nhận khác nhau. Unicast phù hợp cho giao tiếp endpoint-to-endpoint; broadcast hữu ích cho discovery trong một phạm vi cục bộ nhưng có thể tạo tải cho mọi node; multicast gửi một luồng đến nhóm receiver và có thể tiết kiệm băng thông khi mạng hỗ trợ membership và routing. Cần phân biệt broadcast Layer 2 với IPv4 broadcast, multicast group với địa chỉ host, IGMP/MLD membership với multicast routing, và scope với TTL/Hop Limit. IPv6 không có broadcast mà dùng multicast cho các chức năng như Neighbor Discovery. Lựa chọn đúng mô hình đòi hỏi hiểu topology, phạm vi mạng, khả năng thiết bị, consistency, bảo mật và cách quan sát lưu lượng.
