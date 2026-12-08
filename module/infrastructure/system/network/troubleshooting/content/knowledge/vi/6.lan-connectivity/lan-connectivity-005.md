# Nhận diện sai VLAN bản địa hoặc VLAN không được phép qua trunk

Một đường uplink giữa hai switch có thể vẫn báo **link up**, các máy thuộc VLAN 20 hoạt động bình thường nhưng máy thuộc VLAN 10 không liên lạc được. Trong trường hợp khác, nhiều VLAN có gắn thẻ hoạt động, riêng lưu lượng không gắn thẻ bị đưa vào sai mạng. Hai hiện tượng trông giống «mạng LAN chập chờn», song có thể xuất phát từ hai lỗi cấu hình khác nhau: **VLAN cần truyền không nằm trong danh sách được phép trên trunk** hoặc **hai đầu trunk hiểu khác nhau về native VLAN**.

Bài học thuộc chương **Mạng cục bộ** của mô-đun **NETWORK_TROUBLESHOOTING**. Trọng tâm là đi từ triệu chứng và phạm vi ảnh hưởng đến bằng chứng về cổng switch, VLAN, 802.1Q, bảng MAC, ARP, spanning tree và gói tin, nhằm phân biệt chính xác nguyên nhân trước khi sửa cấu hình.

## 1. Nền tảng: access port, trunk và thẻ 802.1Q

**VLAN** chia một mạng Ethernet thành nhiều miền quảng bá lớp 2. Một cổng **access** thường gắn với một VLAN: máy tính thông thường gửi/nhận khung Ethernet không gắn thẻ VLAN (untagged); switch gán khung nhận từ cổng đó vào VLAN access. Một đường **trunk 802.1Q** có thể mang nhiều VLAN trên cùng liên kết vật lý hoặc port-channel bằng thẻ VLAN trong khung Ethernet.

~~~mermaid
flowchart LR
    PC1["PC-A\nVLAN 10"] --- A["Switch A"]
    PC2["PC-B\nVLAN 20"] --- A
    A <-->|"Trunk 802.1Q\nVLAN 10, 20"| B["Switch B"]
    B --- PC3["PC-C\nVLAN 10"]
    B --- PC4["PC-D\nVLAN 20"]
~~~

Trong đường trunk, cần phân biệt hai cấu hình:

- **Native VLAN** (hay cách diễn đạt theo thiết bị là *PVID* đối với khung vào không gắn thẻ): xác định VLAN được gán cho khung **untagged** đến trên cổng trunk 802.1Q. Trên nhiều switch, lưu lượng đi ra thuộc native VLAN được gửi **không gắn thẻ** theo mặc định; một số nền tảng cho phép hoặc yêu cầu gắn thẻ cả native VLAN. Cần xác nhận chế độ thực tế của hai đầu.
- **Allowed VLAN list**: tập VLAN mà trunk được phép chuyên chở. Khung của VLAN không được phép có thể bị loại bỏ hoặc không được chuyển qua cổng đó, tùy chiều đi và cách triển khai của switch. Danh sách này **khác** với tập VLAN đã được tạo, đang hoạt động hoặc đang ở trạng thái spanning-tree forwarding.

Các khái niệm không thay thế cho nhau: cấu hình native VLAN đúng **không tự thêm VLAN 10 vào allowed list**; thêm VLAN 10 vào allowed list **không tự sửa native VLAN bị lệch**.

### Khung nào được gắn thẻ?

Giả sử một cổng trunk dùng native VLAN 99, cho phép VLAN 10, 20 và 99, với hành vi 802.1Q thông thường là gửi native untagged:

| Khung gửi ra trunk thuộc VLAN | Hình thức trên dây | Thiết bị bên nhận phải hiểu |
| --- | --- | --- |
| VLAN 10 | 802.1Q tagged, VLAN ID 10 | Nhận vào VLAN 10 nếu được phép |
| VLAN 20 | 802.1Q tagged, VLAN ID 20 | Nhận vào VLAN 20 nếu được phép |
| VLAN 99 (native) | Untagged, theo hành vi mặc định đang giả định | Gán khung vào **native VLAN ở đầu nhận** |

Nếu cấu hình *tag native* được bật, hàng VLAN 99 có thể khác. Một packet capture **không thấy thẻ VLAN** không đủ để suy ra VLAN ID 99; số VLAN của khung không gắn thẻ được quyết định bởi cấu hình cổng nhận.

> **Điều cần phân biệt:** native VLAN/PVID là cách **phân loại khung không gắn thẻ**; allowed list là **chính sách VLAN được đi qua liên kết**. Cả hai phải được xác minh trên đúng hai cổng nối trực tiếp với nhau.

## 2. Lỗi thứ nhất: native VLAN mismatch

**Native VLAN mismatch** xảy ra khi hai đầu một trunk 802.1Q không thống nhất cách xử lý khung untagged. Ví dụ:

~~~text
Switch A                                       Switch B
Gi1/0/48                                      Gi1/0/48
Trunk, native VLAN 99        ────────────      Trunk, native VLAN 1
Allowed: 1,10,20,99                           Allowed: 1,10,20,99

A gửi khung untagged từ VLAN 99  ──────────>   B gán khung vào VLAN 1
A gán khung untagged vào VLAN 99 <──────────   B gửi khung untagged từ VLAN 1
~~~

**Điều xảy ra về mặt logic:** hai đầu đều đưa các khung untagged vào native VLAN **của chính mình**. Vì vậy trên liên kết này, lưu lượng thuộc VLAN 99 phía A có nguy cơ đi vào VLAN 1 phía B và ngược lại. Các VLAN khác được gắn thẻ, ví dụ VLAN 10 và 20, vẫn **có thể** hoạt động; lỗi không nhất thiết làm sập toàn bộ trunk.

Tác động tùy mô hình mạng và hành vi switch:

- **Rò rỉ hoặc nối nhầm miền lớp 2:** khung broadcast/ARP untagged có thể xuất hiện ở VLAN không mong đợi; kéo theo vấn đề phân đoạn mạng và chính sách truy cập.
- **Thiết bị ở native VLAN mất kết nối hoặc học nhầm địa chỉ MAC:** khi khung đi vào VLAN khác, gateway và máy cùng VLAN có thể không nhìn thấy ARP/broadcast như mong đợi.
- **Cảnh báo giao thức lân cận hoặc spanning tree:** một số thiết bị Cisco có thể báo `%CDP-4-NATIVE_VLAN_MISMATCH`. Trên một số chế độ spanning tree (đặc biệt các biến thể PVST/PVST+), sự không nhất quán PVID có thể khiến cổng bị đưa vào trạng thái không chuyển tiếp để bảo vệ topology. Không giả định tất cả hãng đều phát cùng cảnh báo hoặc phản ứng giống nhau.
- **Lưu lượng tagged còn tốt:** ping từ VLAN 10 vẫn thành công **không phủ định** native VLAN mismatch nếu VLAN 10 được tagged và chuyển tiếp bình thường.

Native VLAN mismatch liên quan cả **quy tắc gắn thẻ khi gửi** lẫn **quy tắc nhận khung untagged**. Nếu một đầu bật chế độ tag native còn đầu kia không, chỉ so sánh số VLAN ID trên cấu hình là chưa đủ: phải kiểm tra cả chính sách gắn/không gắn thẻ của từng nền tảng.

### Tín hiệu gợi ý lỗi native VLAN

| Quan sát | Mức độ gợi ý | Điều cần kiểm chứng tiếp |
| --- | --- | --- |
| Hai cổng đối diện báo native VLAN 99 và 1 | Bằng chứng cấu hình trực tiếp của mismatch | Kiểm tra cổng có đúng là hai đầu của cùng liên kết, hoạt động trunk và có chế độ tag native khác biệt không |
| Log CDP nêu native VLAN mismatch | Gợi ý mạnh trên nền tảng có hỗ trợ | Đối chiếu port ID, timestamp, cổng switch lân cận; CDP không phải giao thức được mọi hãng sử dụng |
| Chỉ lưu lượng untagged/native bị ảnh hưởng | Phù hợp với giả thuyết | So sánh VLAN tagged và map khung untagged tại hai đầu |
| STP báo PVID inconsistency hoặc cổng bị blocking | Có thể liên quan cấu hình VLAN/trunk | Đọc spanning-tree state và nguyên nhân cụ thể; không bỏ qua cảnh báo bằng cách tắt STP |
| Máy ở VLAN 10 truy cập được, VLAN native không | Chưa đủ một mình để kết luận | Kiểm tra allowed VLAN, gateway, DHCP, ARP và cấu hình native cả hai phía |

**Chú ý:** VLAN 1 không phải luôn là native VLAN; đó chỉ là mặc định phổ biến của một số dòng thiết bị. Không suy native VLAN từ tên model, kinh nghiệm cũ hoặc việc không thấy thẻ trong capture.

## 3. Lỗi thứ hai: VLAN cần thiết không nằm trong allowed list

Giả sử PC-A ở access VLAN 10 trên switch A, PC-C ở access VLAN 10 trên switch B. Hai switch nối bằng trunk:

~~~text
PC-A --access VLAN 10-- Switch A ==802.1Q trunk== Switch B --access VLAN 10-- PC-C
                             |                       |
                     allowed: 10,20              allowed: 20
                     native: 99                 native: 99
~~~

Hai đầu đều dùng native VLAN 99, nhưng **switch B không cho VLAN 10 đi qua trunk**. Khung thuộc VLAN 10 có thể bị chặn ở hướng đi vào hoặc không được phát ở hướng đi ra từ B tùy cách switch thực thi lọc VLAN. Điều quan trọng là **không tồn tại đường chuyển tiếp lớp 2 hợp lệ cho VLAN 10 qua liên kết này**.

Biểu hiện thường gặp:

- Liên kết vật lý và cổng trunk vẫn `up/up`, VLAN 20 đi qua bình thường.
- PC-A và PC-C có địa chỉ IP đúng subnet VLAN 10 nhưng không trao đổi ARP/ICMP với nhau qua trunk.
- Bảng MAC phía đối diện không học được MAC của host VLAN 10 qua uplink, **nếu không có nguồn học khác**.
- Danh sách allowed của một hoặc cả hai đầu thiếu VLAN 10; cổng có thể báo VLAN 10 «not allowed» hoặc không nằm trong «allowed and active», tùy dòng lệnh và trạng thái VLAN.

Không thể kết luận chỉ từ một dòng «không thấy MAC VLAN 10»: không có traffic, MAC aging, STP blocking, VLAN chưa được tạo, access port sai VLAN hoặc chính sách bảo mật cũng có thể khiến MAC không xuất hiện.

Với đường đi nhiều trunk, cần xét **từng chặng**:

~~~text
Host VLAN 10 ── SW-A ── trunk 1 ── SW-B ── trunk 2 ── SW-C ── Gateway VLAN 10
                              ^                       ^
                       allowed có 10            allowed thiếu 10
~~~

Để VLAN 10 đi hết tuyến lớp 2, **tất cả các chặng liên quan** phải thực sự cho VLAN 10 đi qua, đồng thời VLAN phải tồn tại/hoạt động và spanning tree phải cho phép chuyển tiếp ở đường cần thiết. Giao của các allowed list là một điều kiện cần, **chưa phải điều kiện đủ** để đảm bảo kết nối.

### So sánh hai dạng lỗi

| Tiêu chí | Native VLAN mismatch | Allowed VLAN mismatch |
| --- | --- | --- |
| Vấn đề cốt lõi | Hai đầu trunk gán khung untagged vào **hai VLAN khác nhau**, hoặc xử lý native tagging không tương thích | Một VLAN cần truyền bị loại khỏi **tập VLAN cho phép** trên ít nhất một chặng |
| Lưu lượng thường bị ảnh hưởng | Untagged/native, có thể kéo theo STP hoặc rò rỉ lớp 2 | VLAN bị chặn; các VLAN được phép khác vẫn có thể hoạt động |
| Khung 802.1Q tagged của VLAN 10 | Có thể vẫn chạy nếu VLAN 10 allowed và STP forwarding | Bị chặn nếu VLAN 10 không allowed ở một đầu/chặng |
| Bằng chứng chính | Native VLAN/PVID và chế độ tagging của **hai đầu** | Allowed list + operational VLAN state của **mọi chặng** |
| Hướng sửa có kiểm soát | Thống nhất native/PVID và quy tắc tagging theo thiết kế | Bổ sung đúng VLAN thiếu trong allowed list **nếu** thiết kế yêu cầu |

Hai lỗi **có thể cùng tồn tại**, nên nhận diện một lỗi chưa đủ để loại trừ lỗi còn lại.

## 4. Quy trình chẩn đoán: lần theo đường đi thay vì sửa đại trà

~~~mermaid
flowchart TD
    A["Ghi triệu chứng, VLAN bị ảnh hưởng, cặp host và thời điểm"] --> B["Xác định từng liên kết switch / port-channel trên đường L2"]
    B --> C{"Hai cổng thực sự up và ở trunk mode?"}
    C -- "Không" --> D["Điều tra physical, negotiation, port-channel, access/trunk mode"]
    C -- "Có" --> E{"Native VLAN/PVID và quy tắc tag native tương thích?"}
    E -- "Không" --> F["Khoanh vùng native VLAN mismatch"]
    E -- "Có" --> G{"VLAN cần truyền được phép ở mỗi đầu/chặng?"}
    G -- "Không" --> H["Khoanh vùng allowed VLAN mismatch"]
    G -- "Có" --> I{"VLAN active và STP forwarding?"}
    I -- "Không" --> J["Điều tra VLAN tồn tại, pruning, STP/guard và port-channel"]
    I -- "Có" --> K["Theo dấu MAC/ARP và capture có kiểm soát; kiểm tra IP/routing nếu cần"]
~~~

### Bước 1 — Mô tả triệu chứng và phạm vi

Ghi rõ những dữ kiện có thể tái hiện:

1. **Host nguồn/đích và VLAN dự kiến:** MAC, IP, cổng access, gateway, subnet. Không coi địa chỉ IP cùng subnet là bằng chứng hai host thực sự ở cùng VLAN.
2. **Đường đi lớp 2:** hai cổng nào nối nhau, có port-channel/LAG, switch trung gian, MLAG hoặc fabric overlay không. Số cổng trong ví dụ dưới đây chỉ là minh họa.
3. **VLAN nào hoạt động và không hoạt động:** so sánh VLAN 10 lỗi với VLAN 20 vẫn chạy trên cùng liên kết; ghi thời điểm và sự kiện thay đổi gần nhất nếu biết.
4. **Thông tin nguyên bản:** trạng thái link, bảng MAC, ARP, STP, cấu hình trunk, log native VLAN/PVID. Ghi kết quả hai đầu tại cùng thời điểm.

Trước khi tập trung trunk, hãy xác minh cổng host có thực sự thuộc VLAN dự kiến và host đang phát sinh lưu lượng. Trunk không thể khắc phục việc host cắm nhầm cổng access VLAN 20.

### Bước 2 — Đọc trạng thái trunk ở cả hai đầu

Ví dụ trên switch dùng cú pháp **Cisco IOS/IOS XE** (chế độ xem, không sửa cấu hình):

~~~text
show interfaces trunk
show interfaces gigabitEthernet1/0/48 switchport
show interfaces gigabitEthernet1/0/48 status
show vlan brief
show spanning-tree vlan 10
show spanning-tree vlan 99
show mac address-table dynamic vlan 10
show logging
~~~

Cú pháp, cách hiển thị và lệnh hỗ trợ thay đổi theo hãng, phiên bản và dòng thiết bị. Trên switch dùng port-channel, cần kiểm tra **interface logical port-channel và các member** theo thiết kế của nền tảng; đừng xem một thành viên vật lý rồi bỏ qua cấu hình trunk trên giao diện logical.

Trong `show interfaces trunk`, phân biệt ít nhất ba khái niệm có thể được tách thành các mục:

- **VLANs allowed on trunk:** những VLAN được cấu hình cho phép.
- **VLANs allowed and active in management domain:** những VLAN được cho phép **và đang hoạt động** trên switch theo cách nó báo cáo.
- **VLANs in spanning-tree forwarding state and not pruned:** những VLAN thực sự ở trạng thái có thể chuyển tiếp theo STP và cơ chế pruning của switch.

Ví dụ VLAN 10 có trong «allowed» nhưng không có trong «forwarding» thì **không đủ chứng cứ** để nói allowed list bị thiếu; cần xem VLAN có được tạo chưa, STP có chặn không hoặc có pruning khác. Kiểm tra hai phía, vì allowed list không nhất thiết được đồng bộ tự động qua trunk.

### Bước 3 — Xác nhận cặp cổng thật sự là hàng xóm

Trên thiết bị hỗ trợ có thể dùng các lệnh read-only kiểu:

~~~text
show cdp neighbors detail
show lldp neighbors detail
show interfaces status
show etherchannel summary
~~~

CDP/LLDP giúp đối chiếu tên thiết bị, local/remote port nhưng có thể bị tắt hoặc không hỗ trợ. Không thấy neighbor **không đồng nghĩa** cáp bị đứt. Với MLAG, LAG hoặc switch stack, kiểm tra cả logical interface và ánh xạ cổng member, tránh so nhầm trunk.

### Bước 4 — Đối chiếu native VLAN và allowed list

Ví dụ đọc ra:

~~~text
Switch A Gi1/0/48:
  Operational mode: trunk
  Native VLAN: 99
  Allowed VLANs: 10,20,99

Switch B Gi1/0/48:
  Operational mode: trunk
  Native VLAN: 1
  Allowed VLANs: 20,99
~~~

Từ dữ kiện này, có **hai phát hiện độc lập**:

- Native VLAN **99 ≠ 1**: hai đầu có nguy cơ phân loại lệch lưu lượng untagged, cần xác minh chế độ tag native và thiết kế.
- VLAN 10 **vắng trên switch B**: nếu ứng dụng cần VLAN 10 đi qua liên kết, đây là nguyên nhân có căn cứ gây mất liên lạc VLAN 10, bất kể việc native VLAN đang lệch.

Không chọn tùy tiện một lỗi làm «nguyên nhân duy nhất» khi bằng chứng chỉ ra cả hai.

### Bước 5 — Kiểm tra MAC, ARP và trạng thái chuyển tiếp

Mục tiêu là chứng minh khung của VLAN lỗi có tới đúng cổng không và có được học ở phía đối diện không:

~~~text
show mac address-table dynamic vlan 10
show interfaces gigabitEthernet1/0/48 counters
show spanning-tree vlan 10
~~~

Nếu có quyền trên host Linux của VLAN 10, dùng các phép thử đọc/giới hạn:

~~~bash
# Kiểm tra địa chỉ IP/interface và bảng láng giềng:
ip -br address
ip neigh show

# Gửi một số gói ICMP có kiểm soát tới host đích đã được phép kiểm tra:
ping -c 3 192.0.2.10
~~~

`192.0.2.10` thuộc dải địa chỉ tài liệu, hãy thay bằng IP đích thực tế. **Không dùng ping làm bằng chứng duy nhất**: host đích có thể chặn ICMP, trong khi ARP/MAC và lưu lượng khác vẫn có. Khi gói IP không đến gateway vì ARP chưa phân giải, ưu tiên điều tra lớp 2 trước khi suy luận lỗi routing.

Từ phía switch, một MAC không xuất hiện có thể do host chưa phát frame, MAC đã hết thời gian lưu, STP chặn, port-security hoặc ghi nhận ở cổng khác. Kết hợp bảng MAC với gói ARP có timestamp và hướng lưu lượng để đưa ra kết luận.

### Bước 6 — Nếu cần, dùng capture để thấy thẻ VLAN trên dây

Trên một máy Linux **được phép quan sát đúng đường trunk** (ví dụ cổng mirror/SPAN được cấu hình phù hợp):

~~~bash
# Thu giới hạn 50 khung, hiển thị thông tin Ethernet nếu libpcap/NIC cung cấp:
sudo tcpdump -eni eth1 -c 50 'vlan or arp'

# Chỉ quan sát những khung mà bộ lọc nhận diện là có 802.1Q:
sudo tcpdump -eni eth1 -c 50 'vlan'
~~~

Trong Wireshark có thể lọc theo `vlan`, `vlan.id == 10`, `arp` hoặc `stp`. Các giới hạn quan trọng:

- **Điểm capture:** máy cắm vào access port thông thường không nhìn thấy 802.1Q tag của trunk. Mirror/SPAN có thể giữ, bỏ hoặc thay đổi thông tin thẻ tùy cấu hình và thiết bị.
- **Offloading:** driver/NIC có thể tách VLAN tag khỏi nội dung gói hiển thị cho libpcap. Không thấy `vlan.id` trong capture **chưa chứng minh** khung trên dây không có thẻ.
- **Untagged:** capture có thể thấy khung Ethernet không có thẻ nhưng **không thể tự suy ra nó thuộc VLAN 1 hay 99**; phải đọc PVID/native VLAN trên cổng nhận.
- **Bộ lọc:** filter `vlan` có thể bỏ qua khung untagged; filter `arp` không đủ để phân biệt mạng nếu ARP bị phân loại sai VLAN. Dùng timestamp và MAC nguồn/đích để nối với bảng MAC trên switch.
- **Quyền và dữ liệu:** bắt gói có thể yêu cầu quyền/capability và có thể chứa thông tin nhạy cảm; giới hạn phạm vi/thời gian, giữ an toàn file capture.

Packet capture là **bằng chứng bổ sung** cho cấu hình và bảng chuyển mạch, không thay thế việc xác minh hai đầu trunk.

## 5. Hai bài toán ví dụ có số liệu quan sát

### Ví dụ A — VLAN 10 mất kết nối qua uplink, VLAN 20 vẫn chạy

**Sơ đồ:** PC-A thuộc VLAN 10 trên SW-A, gateway VLAN 10 ở SW-B. Hai switch kết nối bằng trunk Gi1/0/48.

**Kết quả đo giả định:**

~~~text
SW-A: trunk up, native 99, allowed 10,20,99
SW-B: trunk up, native 99, allowed 20,99
SW-A: học MAC PC-A tại VLAN 10 trên cổng access
SW-B: không học MAC PC-A trong VLAN 10 qua uplink khi PC-A đang tạo lưu lượng
SW-A/SW-B: VLAN 20 vẫn trao đổi bình thường
~~~

**Lập luận:** cổng vật lý hoạt động; native VLAN nhất quán; VLAN 20 đi qua, nhưng VLAN 10 thiếu trong allowed list ở đầu SW-B. Việc thiếu VLAN 10 là **nguyên nhân khả dĩ được hỗ trợ mạnh bằng cấu hình**. Trước khi thay đổi, đối chiếu thiết kế xem VLAN 10 có thật sự phải kéo tới SW-B hay không; kiểm tra VLAN 10 đang active và trạng thái STP trên cả hai đầu.

**Xác nhận sau khi khắc phục có phê duyệt:** hai đầu đều báo VLAN 10 allowed/active/forwarding; SW-B học MAC PC-A đúng VLAN qua uplink khi có lưu lượng; ARP từ PC-A đến gateway được giải và luồng ứng dụng thực tế hoạt động. Không coi «show allowed có 10» là đủ để kết luận sửa xong.

### Ví dụ B — Native VLAN sai nhưng các VLAN tagged vẫn hoạt động

**Sơ đồ:** SW-A native VLAN 99, SW-B native VLAN 1; VLAN 10 và 20 được phép ở cả hai đầu.

**Kết quả đo giả định:**

~~~text
SW-A Gi1/0/48: trunk up, native 99, allowed 1,10,20,99
SW-B Gi1/0/48: trunk up, native 1,  allowed 1,10,20,99
Log SW-A: %CDP-4-NATIVE_VLAN_MISMATCH ... (nếu nền tảng phát cảnh báo)
PC VLAN 10: truy cập xuyên trunk thành công
Thiết bị dùng lưu lượng untagged/native: ARP/broadcast xuất hiện sai VLAN
~~~

**Lập luận:** lưu lượng VLAN 10 tagged còn tốt không bác bỏ sai native. Khung untagged từ phía SW-A được SW-B phân loại vào VLAN 1, còn từ SW-B được SW-A phân loại vào VLAN 99. Cần xác minh chế độ native tagging, phạm vi khung thực tế và log của cả hai switch. Nếu STP đã khóa cổng do PVID inconsistency, xử lý nguyên nhân cấu hình thay vì tắt STP.

**Xác nhận sau khi khắc phục có phê duyệt:** hai đầu có native/PVID và chính sách tag native thống nhất theo thiết kế; không còn cảnh báo mismatch mới, STP ở trạng thái hợp lệ và các VLAN cần thiết vẫn được cách ly đúng.

## 6. Khắc phục có kiểm soát và rủi ro thao tác sai

Việc đổi native VLAN hoặc allowed list trên trunk đang dùng có thể ảnh hưởng hàng loạt VLAN, hệ thống quản trị và luồng giao tiếp giữa các switch. Cách sửa bắt đầu bằng **đối chiếu thiết kế**, sau đó thay đổi đúng cổng, đúng hai phía theo quy trình của đội vận hành và kiểm tra hậu thay đổi.

Trên thiết bị dùng cú pháp Cisco IOS/IOS XE, ví dụ **chỉ để minh họa** cho một trunk có thiết kế cho phép VLAN 10, 20, 99 và native VLAN 99:

~~~text
interface GigabitEthernet1/0/48
 switchport mode trunk
 switchport trunk native vlan 99
 switchport trunk allowed vlan 10,20,99
~~~

Không sao chép nguyên khối vào mạng thật nếu chưa đối chiếu cấu hình hiện tại, port-channel và chính sách thay đổi. Cú pháp `switchport trunk allowed vlan 10,20,99` trên một số switch **thay thế toàn bộ danh sách** hiện có; nếu mục tiêu chỉ là bổ sung VLAN 10, một số nền tảng hỗ trợ `switchport trunk allowed vlan add 10`. Cú pháp và hành vi phải kiểm tra theo đúng hệ điều hành mạng/phiên bản trước khi sử dụng. Một trunk có thể cố ý không mang VLAN 10 vì chính sách phân đoạn mạng: không được thêm VLAN chỉ vì thấy nó «thiếu».

Các nguyên tắc:

- **Thống nhất native VLAN/PVID và hành vi tagging ở hai đầu**; không chỉ đổi một phía rồi kết luận hoàn tất.
- **Chỉ cho phép những VLAN thực sự cần qua trunk**; giữ VLAN native riêng, không sử dụng cho máy đầu cuối nếu thiết kế cho phép và có chính sách phù hợp. Nhiều hệ thống chọn native VLAN không dùng và/hoặc tag native trên tất cả trunk, nhưng phải xác nhận tính tương thích giữa hai đầu.
- **Kiểm tra cổng uplink, port-channel/LAG và cổng quản trị trước thay đổi** để không tự cắt đường quản lý switch; xác định đường quay lui/console nếu cần.
- **Không tắt STP, bảo vệ BPDU, VLAN pruning hoặc bảo mật trunk** chỉ để làm cảnh báo biến mất. Các cơ chế đó có thể đang bảo vệ mạng khỏi loop hoặc rò rỉ lớp 2.
- **Đánh giá chiều ảnh hưởng** khi thay đổi: trunk cho VLAN 10 không chỉ tác động một PC, mà có thể mở đường giữa những miền lớp 2 trước đây được cố ý tách biệt.

## 7. Phân biệt với các nguyên nhân thường bị nhầm

| Triệu chứng | Giả thuyết thay thế cần loại trừ | Bằng chứng phân biệt |
| --- | --- | --- |
| VLAN 10 không đi qua uplink | VLAN 10 không được tạo/không active, hoặc bị prune/STP chặn | So sánh «allowed» với «active» và «STP forwarding», kiểm tra VLAN DB |
| VLAN 10 lỗi nhưng VLAN 20 tốt | Access port máy tính đang ở VLAN 20, dù IP đặt dải VLAN 10 | Kiểm tra switchport access của host, MAC học tại VLAN nào |
| Trunk mất toàn bộ VLAN | Một đầu ở access mode, trunk negotiation sai hoặc LAG không khớp | Xem operational mode, link, LACP/port-channel và log |
| Uplink có STP blocking | Loop bảo vệ hoặc PVID inconsistency, chưa chắc thiếu allowed VLAN | `show spanning-tree`, log, topology và native VLAN hai đầu |
| Không có MAC từ host phía xa | Host không gửi traffic, MAC aging, port-security, sai VLAN hoặc capture sai | Tạo lưu lượng hợp lệ, kiểm tra đồng thời bảng MAC/ARP và counter |
| Có IP/mạng đúng nhưng truy cập TCP thất bại | Có thể là routing, firewall, gateway, ACL sau khi lớp 2 đã thông | Chứng minh ARP/MAC và khả năng tới gateway trước khi kiểm TCP |
| Capture không hiện VLAN tag | Khung đúng là native/untagged, hoặc SPAN/NIC offload làm mất tag | Đối chiếu cổng mirror, tag mode và cấu hình PVID/802.1Q |

Một trunk còn có thể bị ảnh hưởng bởi VTP/pruning, VLAN translation, QinQ (802.1ad), private VLAN hoặc cơ chế fabric/overlay. Trong hệ thống có các tính năng này, phải xác nhận cách nền tảng ánh xạ VLAN thay vì mặc định mọi khung trên liên kết tuân theo mô hình trunk 802.1Q đơn giản.

## 8. Bài tập phân loại và đáp án

Đối với từng ca, chỉ ra **bằng chứng khẳng định**, **điều chưa chứng minh** và **kiểm tra kế tiếp**.

| Ca | Quan sát ban đầu | Hướng chẩn đoán hợp lý |
| --- | --- | --- |
| **1** | Hai đầu trunk native 99; SW-A allowed 10,20,99, SW-B allowed 20,99; VLAN 10 không liên lạc | **Allowed VLAN mismatch** đối với VLAN 10. Xác nhận thiết kế yêu cầu VLAN 10, VLAN active và STP state trước khi bổ sung |
| **2** | SW-A native 99, SW-B native 1; VLAN 10 tagged vẫn truyền được | **Native VLAN mismatch**. Kiểm tra untagged mapping, chế độ tag native và cảnh báo STP/CDP |
| **3** | Cả hai đầu allowed VLAN 10 nhưng `show interfaces trunk` không có VLAN 10 trong phần forwarding | Chưa đủ để quy lỗi allowed list; kiểm tra VLAN active, STP blocking và pruning |
| **4** | PC thuộc IP subnet VLAN 10 nhưng MAC hiện ở VLAN 20 tại cổng access | **Sai VLAN access/đấu nối**, chưa có bằng chứng trunk sai; kiểm tra switchport access của PC |
| **5** | Một SPAN capture không thấy tag VLAN nhưng hai đầu trunk báo native 99 | Chưa chứng minh tag bị mất hay native sai. Xác minh SPAN, offload, hướng khung và tagged/untagged |
| **6** | Sau thay đổi allowed list, gateway quản trị ở VLAN 30 mất kết nối | Nghi ngờ VLAN 30 bị loại do thao tác **thay thế toàn bộ danh sách**; kiểm tra cấu hình mới và đường quản trị theo quy trình khôi phục |

### Mẫu ghi nhận cho một ca sự cố

~~~text
Thời gian và múi giờ:
Triệu chứng / VLAN bị ảnh hưởng / VLAN đối chứng còn hoạt động:
Host nguồn / MAC / IP / cổng access / gateway:
Đường đi L2 và cặp port trunk hoặc logical port-channel:
Hai đầu trunk: operational mode, native VLAN/PVID, tag native:
Hai đầu trunk: allowed list, VLAN active, STP forwarding/pruning:
MAC/ARP và interface counters theo thời điểm:
CDP/LLDP, STP/PVID log hoặc packet capture (nếu có):
Bằng chứng xác nhận:
Giả thuyết chưa kiểm chứng:
Thay đổi được phê duyệt và tiêu chí xác nhận / quay lui:
~~~

## 9. Điều cần ghi nhớ

Để nhận diện đúng sự cố trunk, hãy hỏi **«khung này đang thuộc VLAN nào khi vào cổng, nó có được phép đi qua liên kết không, và đầu bên kia sẽ phân loại nó vào VLAN nào?»** Native VLAN mismatch làm hai đầu hiểu khác nhau về khung untagged; allowed VLAN mismatch chặn VLAN cần thiết trên một hoặc nhiều chặng. Hai cấu hình này độc lập và có thể cùng sai.

Một kết luận đáng tin cậy phải dựa trên **cả hai đầu trunk**, cổng và port-channel thực tế, trạng thái VLAN/STP, bảng MAC/ARP và phép đo đúng điểm quan sát. Khi đủ bằng chứng mới đối chiếu thiết kế và sửa phạm vi nhỏ nhất, thay vì thay VLAN hoặc tắt cơ chế bảo vệ theo phỏng đoán.
