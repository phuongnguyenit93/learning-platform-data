# Hiểu network namespaces, bridge, VLAN và bonding

Một máy Ubuntu có thể vừa là host chạy container, vừa nối máy ảo vào bridge, vừa mang nhiều VLAN trên một bond. Các thành phần đó thường xuất hiện trong cùng một sơ đồ, nhưng chúng không thay thế nhau: namespace xác định phạm vi ngăn xếp mạng; bridge chuyển frame; VLAN phân chia miền lớp 2; bond kết hợp các link thành một interface logic.

Bài này hướng dẫn phân biệt vai trò, đọc quan hệ giữa các interface và chọn đúng nơi đặt địa chỉ IP. Phần thực hành tạo một bridge cùng các veth trong ba namespace riêng, chứng minh tác động của VLAN bằng các phép thử ngắn. Không đưa card vật lý của host vào lab và không thay default route của host.

Mục tiêu là đọc được một topology Linux từ dưới lên, biết lớp nào cần kiểm tra khi giao tiếp thất bại và tránh áp dụng thay đổi lớp 2 lên đường quản trị khi chưa có kế hoạch phục hồi.

## 1. Bốn cơ chế trả lời bốn câu hỏi

| Cơ chế | Câu hỏi chính | Ví dụ vai trò |
| --- | --- | --- |
| Network namespace | Tiến trình đang dùng ngăn xếp mạng nào? | Container có interface, route và socket riêng |
| Bridge | Frame cần được chuyển tới cổng nào trong mạng lớp 2? | Nối các đầu veth hoặc card ảo như switch phần mềm |
| VLAN | Frame thuộc miền lớp 2 nào trên hạ tầng dùng chung? | Tách VLAN ứng dụng và VLAN quản trị |
| Bonding | Các link thành viên được dùng thế nào dưới một interface logic? | Một link active và một link dự phòng, hoặc LACP |

Một chuỗi có thể kết hợp:

```text
card vật lý enp1s0 ─┐
                   ├─ bond0 ─ bond0.100 ─ br-app ─ veth ─ namespace ứng dụng
card vật lý enp2s0 ─┘
```

Đọc chuỗi:

1. Bond chọn cách dùng các link vật lý theo mode.
2. Interface VLAN xử lý VLAN 100 trên bond.
3. Bridge nối các cổng của mạng ứng dụng.
4. Veth nối một đầu trong bridge với một đầu ở namespace khác.
5. Tiến trình ứng dụng dùng địa chỉ/route/socket trong namespace của nó.

Không phải hệ thống nào cũng cần tất cả các lớp. Một server chỉ có một mạng đơn giản có thể không cần bridge hoặc bond. Một namespace cũng có thể giao tiếp qua veth trực tiếp mà không qua bridge.

## 2. Network namespace: một phạm vi mạng riêng

### 2.1. Những gì được tách

Namespace mạng tách các tài nguyên như interface, ngăn xếp IPv4/IPv6, route, luật firewall, nhiều tham số mạng và không gian socket/cổng. Một thiết bị mạng thuộc một network namespace tại một thời điểm. [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html).

Hệ quả thực hành:

- Hai namespace có thể cùng có interface tên `eth0`.
- Mỗi namespace có loopback của chính nó.
- Cùng số cổng TCP có thể được dùng độc lập trong hai namespace.
- Route và địa chỉ đọc bên trong container chưa phải trạng thái đầy đủ của host.
- Firewall trong một namespace không nên bị coi là bản sao của mọi namespace khác.

Không kết luận host thiếu default route từ một lệnh chạy trong namespace mới chỉ có loopback.

### 2.2. Namespace không phải máy ảo đầy đủ

Network namespace vẫn dùng cùng kernel của host. Nó không tự tách mọi tài nguyên filesystem, tài khoản, tiến trình hay tài nguyên CPU/RAM. Các loại namespace và cgroup khác có vai trò bổ sung.

Do đó `ip netns exec` không phải lệnh tạo một máy Linux mới hoàn chỉnh. Chương trình chạy có thể còn nhìn thấy nhiều tài nguyên host theo quyền và những namespace khác mà nó đang dùng.

Bài chỉ chạy các công cụ mạng đã biết với thời gian hữu hạn; không dùng shell root chạy nền trong namespace.

### 2.3. Đọc phạm vi hiện tại

Trong Bash tương tác:

```bash
readlink "/proc/$$/ns/net"
ip -br address show
ip -4 route show
```

Định danh dạng `net:[...]` giúp đối chiếu các tiến trình đang ở cùng hay khác namespace trên cùng hệ thống/thời điểm. Nó không phải tên bền vững để so giữa hai host.

Xem namespace đặt tên:

```bash
ip netns list
```

Danh sách này chủ yếu là các namespace được đặt tên theo cơ chế của công cụ, không liệt kê mặc nhiên mọi namespace container. Danh sách trống không chứng minh hệ thống không có namespace khác.

Để đọc một namespace đã xác định:

```text
ip -n TEN_NAMESPACE -br address show
ip -n TEN_NAMESPACE -4 route show
ip netns exec TEN_NAMESPACE ss -ltn
```

Các token viết hoa là chỗ thay thế. `-n` của ip trong cú pháp này chọn namespace, khác `-n` giữ số của một số công cụ khác.

### 2.4. Vòng đời không chỉ là tên

`ip netns delete` bỏ tên/tham chiếu được quản lý theo cơ chế đó. Nếu còn tiến trình hoặc tham chiếu khác, namespace có thể vẫn tồn tại.

Không chuyển card đang mang SSH vào một namespace thử rồi trông chờ xóa tên sẽ luôn đưa mọi thứ về đúng trạng thái ban đầu. Lab bên dưới chỉ dùng thiết bị ảo mới tạo, không di chuyển card host. [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html).

## 3. Veth: cặp đầu nối giữa các phạm vi

Veth luôn đi theo cặp. Frame gửi vào một đầu được nhận ở đầu kia; mỗi đầu có thể ở namespace khác nhau. [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html).

```text
namespace ứng dụng                 namespace mạng
      eth0  ======================  sw-a
             một cặp veth
```

Một đầu veth không phải đường Internet. Nếu đầu bên kia chưa được nối vào bridge, router hoặc cơ chế phù hợp, việc tạo cặp chưa tạo kết nối ngoài.

Hai điểm cần đọc:

- Trạng thái của peer có thể ảnh hưởng carrier của cặp.
- Xóa một đầu của cặp sẽ ảnh hưởng cả liên kết, không giống tháo một địa chỉ IP khỏi một interface độc lập.

Tên hiển thị như `eth0@if12` là đầu mối quan hệ link; số peer không nhất thiết là tên interface hiện trong namespace đang đọc. Dùng chi tiết link và topology đã tạo thay vì đoán từ mỗi tên.

Cặp veth nối các namespace vẫn khác việc route giữa chúng. Nếu cùng mạng lớp 2 qua bridge, không cần bật IP forwarding ở bridge chỉ để frame đi qua. Nếu cần đi giữa hai mạng IP khác nhau, cần thiết kế lớp 3 riêng.

## 4. Bridge: switch lớp 2 trong Linux

### 4.1. Bridge chuyển frame theo MAC

Bridge có các cổng thành viên và một forwarding database, thường gọi FDB. Nó học địa chỉ MAC nguồn trên cổng phù hợp rồi dùng thông tin để chọn cổng ra cho frame đích. Các trường hợp chưa biết đích, broadcast và multicast có cơ chế chuyển/phát tán riêng.

Bridge không chọn đường theo prefix IP như bảng route. [Kernel: Ethernet bridging](https://docs.kernel.org/networking/bridge.html).

```text
namespace A                 namespace switch                 namespace B
    eth0 === veth === sw-a ─┐
                           ├── br0
    eth0 === veth === sw-b ─┘
```

Nếu A và B ở cùng VLAN và có địa chỉ IP phù hợp, frame có thể đi qua bridge mà namespace switch không cần có địa chỉ IP trên br0.

### 4.2. IP của host thường đặt ở lớp nào?

Trong thiết kế bridge thông thường:

- Cổng vật lý hoặc veth thành viên là cổng lớp 2.
- Nếu host cần có mặt trong mạng IP của bridge, địa chỉ quản trị/dịch vụ được đặt trên interface bridge phù hợp.
- Nếu host chỉ chuyển frame, bridge có thể không cần IP.
- Với bridge VLAN-aware, điểm tham gia lớp 3 còn cần phù hợp VLAN membership của bridge/CPU port.

Không giữ cùng cấu hình IP cũ trên card thành viên rồi thêm một IP trùng lên bridge như một cách “bật bridge” tổng quát. Việc chuyển lớp sở hữu IP có thể làm mất kết nối quản trị.

Một cổng thành viên không có IPv4 không tự là lỗi. Nó có thể đang làm đúng vai trò lớp 2.

### 4.3. FDB khác bảng neighbour

| Nguồn dữ liệu | Quan hệ chính |
| --- | --- |
| Bridge FDB | MAC/VLAN và cổng bridge |
| ARP/IPv6 neighbour | Địa chỉ IP neighbour và địa chỉ link/trạng thái |
| Bảng route | Prefix/đích và hướng xử lý lớp 3 |

Không dùng một dòng FDB để suy rằng dịch vụ TCP đã mở. Không xóa neighbour để sửa một VLAN membership chưa đúng.

Các lệnh chỉ đọc:

```bash
ip -d link show type bridge
bridge link show
bridge fdb show
bridge vlan show
```

Dùng `bridge -n TEN_NAMESPACE ...` khi bridge nằm trong namespace đặt tên và bạn có quyền quan sát. [bridge(8)](https://man7.org/linux/man-pages/man8/bridge.8.html).

### 4.4. Loop lớp 2 và STP

Nếu tạo vòng qua nhiều bridge/switch mà không có thiết kế ngăn vòng, frame có thể quay vòng và tạo bão broadcast. Không cắm hai card vào cùng mạng rồi thêm chúng vào bridge để “tăng băng thông”.

STP và trạng thái cổng như blocking/learning/forwarding tồn tại để quản lý topology phù hợp. Cổng UP nhưng chưa forwarding có thể chưa chuyển dữ liệu người dùng như bạn dự kiến.

Lab đóng chỉ có một bridge và hai nhánh không vòng, nên chủ động dùng STP tắt để tránh giai đoạn chờ. Điều đó không phải khuyến nghị tắt STP trên mạng thật có nguy cơ loop.

## 5. VLAN: chia miền lớp 2 trên hạ tầng chung

### 5.1. VLAN ID không phải subnet hoặc địa chỉ IP

VLAN 10 và VLAN 20 là các miền lớp 2 theo cấu hình. Chúng không tự tạo:

- Địa chỉ IP.
- DHCP server.
- Default gateway.
- Route liên VLAN.
- Mã hóa dữ liệu.

Một quy ước “mỗi VLAN một subnet” giúp thiết kế dễ đọc nhưng hai khái niệm không đồng nhất. Đặt hai máy cùng `192.0.2.0/24` ở hai VLAN tách biệt không làm chúng tự nói chuyện trực tiếp được.

Ngược lại, hai subnet khác nhau trong cùng VLAN không tự tạo cách ly lớp 2. Muốn kiểm soát liên lạc lớp 3 cần router/firewall theo thiết kế.

### 5.2. Tagged, untagged và PVID

| Thuộc tính | Chiều cần nhớ | Vai trò |
| --- | --- | --- |
| Tagged | Thường được nhìn ở frame trên link | Mang thông tin VLAN để phân biệt nhiều VLAN |
| PVID | Nhận vào cổng | Gán VLAN cho frame untagged theo cấu hình |
| Egress untagged | Gửi ra cổng | Bỏ tag cho VLAN tương ứng khi rời cổng |
| Allowed VLAN/membership | Quyết định cổng tham gia VLAN | Xác định các VLAN được xử lý trên cổng |

PVID và untagged là hai thuộc tính liên quan nhưng không cùng nghĩa. Một cổng kiểu access thường có một VLAN vừa PVID vừa egress untagged; một cổng mang nhiều VLAN tagged thường được gọi trunk theo thuật ngữ thiết bị mạng.

Không suy VLAN chỉ từ việc frame “không có tag” ở endpoint. Switch có thể đã phân loại vào VLAN theo PVID và bỏ tag khi gửi ra.

### 5.3. Hai cách Linux thể hiện VLAN

**Interface VLAN:** một netdevice như `enp1s0.30` gắn trên interface cha với VLAN ID 30. Nó là điểm để host kết thúc VLAN đó và đặt IP hoặc nối vào thành phần phía trên.

**Bridge VLAN filtering:** membership/PVID/tagging được đặt trên cổng bridge để bridge chuyển frame theo VLAN. Không bắt buộc tạo một interface VLAN cho mỗi VLAN chỉ để bridge chuyển tiếp giữa các cổng.

Hai cách có thể kết hợp, nhưng không phải cùng một thao tác. Tạo `eth0.30` trong endpoint chưa tự cấu hình bridge/switch trên đường cho phép VLAN 30.

Bridge Linux không mặc nhiên lọc VLAN theo membership khi `vlan_filtering` tắt. Khi bật, VLAN trở thành một điều kiện quan trọng trong việc chuyển frame. [Kernel: bridge VLAN filtering](https://docs.kernel.org/networking/bridge.html#vlan).

### 5.4. Trunk và native VLAN phải khớp hai phía

Nếu phía host gửi tagged VLAN 30 nhưng switch port chỉ cho VLAN 10, link vẫn có thể UP mà dữ liệu VLAN 30 không qua.

Nếu untagged bị gán PVID khác nhau hai phía, lưu lượng có thể vào sai miền. Cần ghi đủ VLAN được phép, PVID và hành vi egress; nhãn “trunk” riêng lẻ không đủ.

VLAN là phân đoạn mạng, không thay mã hóa hoặc xác thực. Sai cấu hình trunk, router hoặc firewall có thể phá mục tiêu cách ly; không dùng một con số VLAN làm bảo đảm bảo mật toàn hệ thống.

## 6. Bonding: nhiều link thành một interface logic

### 6.1. Bond không phải bridge hoặc hai default route

Bond gom các interface thành viên để lớp phía trên nhìn thấy một interface như `bond0`. Chế độ bond quyết định khi nào và bằng cách nào chọn thành viên.

Bridge nối các cổng như switch, còn bond điều khiển các link thành viên của một đường logic. Hai default route là lựa chọn lớp 3 giữa các đường; chúng không tự tạo bond.

```text
enp1s0 ─┐
        ├── bond0 ── địa chỉ IP hoặc VLAN/bridge phía trên
enp2s0 ─┘
```

Trong cấu trúc thông thường, không đặt cùng cấu hình IP dịch vụ độc lập trên cả hai thành viên rồi gọi đó là bonding. Địa chỉ nằm trên bond hoặc lớp phía trên được chọn bởi thiết kế.

### 6.2. Hai mode cần nhận ra trước

| Mode | Mục tiêu và hành vi khái quát | Điều kiện phía mạng |
| --- | --- | --- |
| `active-backup` | Một thành viên active, thành viên khác có thể thay khi phát hiện lỗi | Các đường phải phục vụ cùng kết nối lớp 2 dự kiến; không cấu hình thành LACP chỉ vì có bond |
| `802.3ad` | Link aggregation dùng LACP với một nhóm link phù hợp | Switch/peer phải hỗ trợ và được cấu hình cùng nhóm logic |

Kernel còn có các mode khác, nhưng không cần quét lần lượt mọi mode để tìm cái “nhanh nhất”. Chọn theo topology và mục tiêu trước. [Kernel: bonding modes](https://docs.kernel.org/networking/bonding.html#bonding-driver-options).

Active-backup nối vào hai switch vẫn cần hai đường cung cấp cùng miền mạng/VLAN theo thiết kế. Hai switch độc lập có gateway/subnet không liên quan không tự trở thành một mạng chỉ vì host thêm bond.

LACP qua hai switch vật lý cần chúng trình bày một peer/group logic được thiết bị hỗ trợ, chẳng hạn một thiết kế stack hoặc MLAG phù hợp. Không gộp tùy tiện hai cổng của hai switch độc lập vào cùng bond 802.3ad.

### 6.3. Tổng băng thông và một luồng không phải cùng phép đo

Với LACP, cách băm thường giữ một luồng trên một thành viên để tránh làm đảo thứ tự gói. Nhiều luồng có thể được phân bố, nhưng không hứa một kết nối TCP đơn tự sử dụng tổng tốc độ của mọi link.

Ví dụ hai link danh nghĩa 1 Gbit/s:

- Không suy một lần truyền TCP đơn sẽ đạt 2 Gbit/s.
- Nhiều luồng có thể cùng rơi vào một thành viên theo hàm băm.
- Chiều nhận do peer/switch lựa chọn, khác với chính sách chiều gửi của host.
- Tốc độ ứng dụng còn bị giới hạn bởi CPU, đĩa, protocol và đường đi.

Một phép thử một luồng thấp hơn tổng danh nghĩa chưa chứng minh LACP hỏng. Kiểm tra trạng thái aggregator, thành viên đang phân phối, chính sách băm và tải đại diện trước.

### 6.4. Phát hiện lỗi phải khớp mục tiêu

Các tín hiệu có thể gồm carrier/MII hoặc kiểm tra phù hợp tới peer trong những mode hỗ trợ. Carrier còn UP không chứng minh router phía sau hoặc dịch vụ đích vẫn khỏe.

Khoảng monitor 100 ms cũng không bảo đảm ứng dụng chỉ gián đoạn tối đa 100 ms. Còn thời gian phát hiện thực tế, chuyển trạng thái, học MAC, phản hồi của thiết bị bên ngoài và ứng dụng.

Hai link vào cùng một switch có thể bảo vệ lỗi cáp/card nhưng vẫn giữ switch là điểm lỗi chung. Muốn đánh giá dư thừa, ghi các thành phần chia sẻ: switch, nguồn điện, uplink, chassis và đường vật lý.

### 6.5. Đọc bond đang tồn tại

Chỉ đọc trên host/namespace có bond thật:

```bash
ip -d link show type bond
ip -d link show dev bond0
ip link show master bond0
cat /proc/net/bonding/bond0
```

Nếu máy không có `bond0`, không cần tạo một bond host để làm đủ đầu ra.

Bản ghi nên giữ mode, thành viên, trạng thái link, thành viên active với active-backup hoặc thông tin aggregator/partner với LACP, phương pháp monitor và bộ đếm lỗi liên quan.

Không thấy tệp `/proc/net/bonding/bond0` không phải trạng thái “mọi link đều DOWN”; có thể không có bond tên đó trong phạm vi đang đọc.

Trên phiên bản networkd thích hợp, các thuộc tính như mode, MII monitoring và hash policy có biểu diễn cấu hình riêng. Không lấy tên tham số từ một công cụ rồi suy mọi công cụ khác có cú pháp giống nhau. [systemd.netdev](https://www.freedesktop.org/software/systemd/man/latest/systemd.netdev.html).

## 7. Ghép các lớp và đặt IP đúng nơi

### 7.1. Host có bond và hai VLAN

```text
enp1s0 ─┐
        ├─ bond0 ─┬─ bond0.100 ─ IP quản trị
enp2s0 ─┘         └─ bond0.200 ─ IP ứng dụng
```

Bond là đường mang chung; VLAN 100/200 tách mạng logic. Địa chỉ của từng mạng đặt trên interface VLAN tương ứng trong mô hình này.

Không đặt IP của VLAN 100 lên `enp1s0` chỉ vì nó là link active. Khi thành viên active đổi, địa chỉ phải còn nằm trên lớp logic phù hợp.

### 7.2. Host bridge cho máy ảo trên một VLAN

```text
bond0 ─ bond0.200 ─ br-app ─ tap của máy ảo
                        └─ veth của một namespace
```

Nếu host cần IP trong mạng này, đặt trên `br-app` theo mô hình bridge thông thường. `bond0.200` là cổng lớp 2 của bridge, không đồng thời giữ cấu hình IP dịch vụ trùng lặp.

Host không bắt buộc có IP trên br-app để guest nói chuyện qua bridge. Guest có IP của nó ở ngăn xếp guest, không phải một “địa chỉ phụ của host”.

### 7.3. Một bridge VLAN-aware

Một thiết kế khác dùng bridge hiểu VLAN và mang nhiều VLAN trên cổng trunk. Khi đó membership, PVID, egress tagging và điểm host tham gia VLAN phải được cấu hình nhất quán.

Không sao chép đồng thời cả mô hình “mỗi VLAN một interface/bridge” và mô hình VLAN-aware mà chưa xác định vai trò từng port. Hai thiết kế có thể đạt mục tiêu tương tự nhưng các điểm cấu hình và quan sát khác nhau.

### 7.4. Một interface có thể là lower của nhiều lớp, nhưng master cần rõ

Interface VLAN chỉ ra lower link. Một cổng bridge/bond có quan hệ master. Các từ “parent”, “master”, “member” trong báo cáo cần gắn với loại quan hệ thực.

Ví dụ `bond0.200@bond0` là VLAN trên bond; `master br-app` của bond0.200 là quan hệ thành viên bridge. Không gộp thành “bond0 là bridge”.

### 7.5. MTU phải phù hợp cả chuỗi

VLAN mang thêm thông tin lớp 2; khả năng frame đi qua còn phụ thuộc card, switch, offload và encapsulation khác. Không tự động trừ 4 byte khỏi MTU IP của mọi interface VLAN.

Với tunnel chồng trên các lớp này, cần kiểm tra MTU toàn đường và mục tiêu ứng dụng. Một ping nhỏ thành công chưa xác nhận mọi kích thước cần dùng đều qua được.

Bài lab dùng dữ liệu nhỏ và không tuning MTU. Ghi MTU như một thuộc tính cần đối chiếu khi có triệu chứng, không sửa hàng loạt để làm một phép ping chạy.

## 8. Bộ lệnh đọc topology theo lớp

### 8.1. Snapshot nền

```bash
date -Is
uname -r
ip -Version
bridge -Version
readlink "/proc/$$/ns/net"
ip -br link show
ip -br address show
```

Ghi namespace và thời điểm. Các lệnh gọi tuần tự không phải một snapshot nguyên tử; cấu hình có thể thay giữa các lần.

### 8.2. Từ tổng quan tới quan hệ cụ thể

```bash
ip -d link show
ip -d link show type vlan
ip -d link show type bridge
ip -d link show type bond
```

Sau khi xác định một master:

```text
ip link show master TEN_MASTER
bridge link show master TEN_BRIDGE
bridge vlan show
bridge fdb show br TEN_BRIDGE
```

Các token viết hoa là chỗ thay thế. Đừng lấy tên từ ví dụ làm đối tượng host mặc định.

### 8.3. Phân biệt bằng chứng cấu hình và bằng chứng hoạt động

| Đã quan sát | Xác nhận được | Chưa đủ xác nhận |
| --- | --- | --- |
| Có namespace đặt tên | Có đối tượng theo cơ chế đó | Mọi tiến trình container thuộc namespace nào |
| Có cặp veth | Có liên kết ảo và quan hệ peer | Đã nối ra mạng ngoài |
| Port thuộc bridge | Quan hệ membership | Port đang forwarding đúng VLAN |
| VLAN ID đúng trên netdevice | Host tạo điểm kết thúc VLAN đó | Switch/trunk cho VLAN đi qua |
| Bond có hai thành viên | Quan hệ aggregation ở host | Partner LACP, đường upstream và failover thực |
| Có MAC trong FDB | Bridge học/có entry trong phạm vi đó | TCP/TLS/ứng dụng khỏe |
| Ping nhỏ thành công trong lab | Mẫu ICMP đi/về được | Băng thông, tính bảo mật hoặc mọi protocol |

Đầu ra thiếu do quyền, kernel hoặc namespace phải được ghi thành thiếu dữ liệu. Không thay bằng số 0 hoặc “không có lỗi”.

## 9. Chuẩn bị lab bridge và VLAN tách khỏi host

Lab dùng ba namespace:

| Namespace | Vai trò | Interface |
| --- | --- | --- |
| `nl10-sw` | Switch phần mềm | br0, sw-a, sw-b |
| `nl10-a` | Endpoint A | eth0, sau đó eth0.30 |
| `nl10-b` | Endpoint B | eth0, sau đó eth0.30 |

Topology:

```text
nl10-a                             nl10-sw                         nl10-b
eth0 ═════ cặp veth ═════ sw-a ── br0 ── sw-b ═════ cặp veth ═════ eth0
```

Không có cổng từ br0 tới host, switch vật lý hoặc Internet. Không có IP quản trị trên br0. Không tạo default route cho ba namespace.

### 9.1. Điều kiện

Dùng VM Ubuntu do bạn quản trị có iproute2, ping và kernel hỗ trợ namespace/veth/bridge/VLAN. Một container bị hạn chế có thể từ chối thao tác; khi đó dừng phần tạo lab và dùng dữ liệu mẫu, không bỏ điều kiện bảo vệ.

Kiểm tra:

```bash
command -v ip
command -v bridge
command -v ping
ip netns list
```

Ba tên phải chưa thuộc công việc khác. Nếu đã tồn tại, không sửa/xóa chúng khi chưa biết chủ sở hữu. Chọn bộ tên khác và thay nhất quán hoặc xử lý lần thử cũ của chính bạn có chủ đích.

Ghi host trước lab:

```bash
ip -br address show
ip -4 route show table main
```

### 9.2. Tạo ba phạm vi mới

```bash
sudo ip netns add nl10-sw
sudo ip netns add nl10-a
sudo ip netns add nl10-b
```

Chỉ tiếp tục sau khi từng lệnh thành công. Nếu tạo được một phần rồi gặp lỗi, giữ danh sách đối tượng đã tạo để dọn đúng tên ở cuối; không tiếp tục trên một namespace có trạng thái chưa biết.

Bật loopback trong từng namespace:

```bash
sudo ip -n nl10-sw link set dev lo up
sudo ip -n nl10-a link set dev lo up
sudo ip -n nl10-b link set dev lo up
```

Việc này không gán địa chỉ/cấu hình của host vào namespace.

### 9.3. Tạo veth trực tiếp trong các namespace

```bash
sudo ip -n nl10-sw link add sw-a type veth peer name eth0 netns nl10-a
sudo ip -n nl10-sw link add sw-b type veth peer name eth0 netns nl10-b
```

Cùng tên `eth0` dùng được vì nằm ở hai namespace khác nhau. Hai đầu `sw-a/sw-b` nằm trong namespace switch; không có đầu veth mới nào chủ đích đặt trong namespace host.

Đọc:

```bash
sudo ip -n nl10-sw -d link show
sudo ip -n nl10-a -d link show
sudo ip -n nl10-b -d link show
```

Nếu dòng lệnh không được phiên bản công cụ hỗ trợ hoặc kernel từ chối, dừng và đối chiếu trợ giúp. Không thay bằng việc chuyển card vật lý của VM/host vào lab.

## 10. Pha A: bridge chuyển dữ liệu trong cùng VLAN

### 10.1. Tạo bridge có lọc VLAN ngay từ đầu

Trong namespace switch:

```bash
sudo ip -n nl10-sw link add br0 type bridge     vlan_filtering 1 vlan_default_pvid 0 stp_state 0

sudo ip -n nl10-sw link set dev sw-a master br0
sudo ip -n nl10-sw link set dev sw-b master br0
```

`vlan_default_pvid 0` tránh tự đưa các cổng vào một PVID mặc định có thể làm nhiễu lab. Bridge có lọc VLAN từ lúc tạo. STP tắt chỉ vì topology đóng của bài không có vòng.

Các thuộc tính bridge gồm lọc VLAN và default PVID được quản lý qua `ip link`; membership cụ thể dùng `bridge vlan`. [ip-link: bridge](https://man7.org/linux/man-pages/man8/ip-link.8.html#DESCRIPTION).

Gán hai cổng vào VLAN 10 dạng access:

```bash
sudo bridge -n nl10-sw vlan add dev sw-a vid 10 pvid untagged
sudo bridge -n nl10-sw vlan add dev sw-b vid 10 pvid untagged
```

Frame untagged từ endpoint được phân loại VLAN 10 khi vào bridge, và rời cổng kia dưới dạng untagged. Endpoint không cần interface VLAN riêng cho pha này.

Không thêm IP trên `sw-a`, `sw-b` hoặc `br0`. Namespace switch chỉ thực hiện vai trò lớp 2 trong lab.

### 10.2. Bật các link và đặt địa chỉ endpoint

```bash
sudo ip -n nl10-sw link set dev br0 up
sudo ip -n nl10-sw link set dev sw-a up
sudo ip -n nl10-sw link set dev sw-b up
sudo ip -n nl10-a link set dev eth0 up
sudo ip -n nl10-b link set dev eth0 up

sudo ip -n nl10-a address add 192.0.2.10/24 dev eth0
sudo ip -n nl10-b address add 192.0.2.20/24 dev eth0
```

Đọc lại cấu hình trước khi gửi dữ liệu:

```bash
sudo ip -n nl10-sw -d link show dev br0
sudo bridge -n nl10-sw link show
sudo bridge -n nl10-sw vlan show
sudo ip -n nl10-a -br address show
sudo ip -n nl10-b -br address show
```

Cần xác nhận:

- sw-a và sw-b cùng master br0.
- Các cổng có trạng thái cho phép forwarding trong topology này.
- VLAN 10 có PVID và Egress Untagged ở cả hai cổng.
- br0 có vlan_filtering bật.
- A và B có đúng địa chỉ/prefix trên eth0.

Không cần br0 có IPv4 để đánh dấu pha này được chuẩn bị.

### 10.3. Thử một trao đổi hữu hạn

```bash
sudo ip netns exec nl10-a ping -n -c 3 -W 1 -w 6 192.0.2.20
```

Lệnh chỉ gửi số gói nhỏ trong lab. Nếu có phản hồi, ghi kết quả thực tế; không yêu cầu độ trễ hoặc MAC giống bảng mẫu.

Đọc bằng chứng lớp 2/3:

```bash
sudo bridge -n nl10-sw fdb show br br0
sudo ip -n nl10-a neighbour show
sudo ip -n nl10-b neighbour show
```

Sau trao đổi, có thể thấy MAC động học trên sw-a/sw-b theo VLAN, cùng neighbour IP ở endpoint. FDB còn có entry local/permanent khác; không gọi mọi dòng là máy vừa gửi ping.

Kết luận phù hợp:

> Hai endpoint ở namespace khác nhau trao đổi ICMP qua bridge/VLAN 10 trong topology lab. Bridge không cần IP riêng hoặc bật IP forwarding cho đường lớp 2 này.

Không mở rộng thành “namespace không cách ly gì”: chúng vẫn có ngăn xếp riêng và chỉ giao tiếp vì ta đã nối bằng veth/bridge.

### 10.4. Nếu pha cùng VLAN chưa thành công

Dừng tại đây để đọc link, địa chỉ, bridge master, trạng thái port và VLAN. Không tiếp tục pha “khác VLAN phải thất bại” khi chưa có một baseline hoạt động; nếu cả hai đều thất bại, bạn chưa phân biệt được tác động của thay đổi VLAN.

Không bật IP forwarding, thêm default hoặc xóa firewall host để thử sửa đường trong lab này. Chúng không phải thành phần được thiết kế cho đường dữ liệu đang kiểm tra.

## 11. Pha B: cùng subnet nhưng khác VLAN

### 11.1. Chỉ đổi membership của B

Giữ nguyên địa chỉ hai endpoint. Trong namespace switch:

```bash
sudo bridge -n nl10-sw vlan del dev sw-b vid 10
sudo bridge -n nl10-sw vlan add dev sw-b vid 20 pvid untagged
sudo bridge -n nl10-sw vlan show
```

Đọc lại để xác nhận:

```text
sw-a: VLAN 10, PVID, Egress Untagged
sw-b: VLAN 20, PVID, Egress Untagged
```

Đây là dạng dữ liệu cần quan sát, không phải định dạng đầu ra phải khớp từng ký tự.

### 11.2. Lặp đúng phép thử

```bash
sudo ip netns exec nl10-a ping -n -c 3 -W 1 -w 6 192.0.2.20
```

Theo cấu hình lab, không còn đường lớp 2 cho hai endpoint khác VLAN trao đổi trực tiếp. Có thể nhận thông báo unreachable hoặc chỉ timeout tùy trạng thái neighbour/thời điểm; giữ thông báo thực tế.

Địa chỉ của A/B vẫn cùng `192.0.2.0/24`. Điều đó không đưa chúng trở lại cùng broadcast domain khi các cổng đã bị chia VLAN.

Không cần flush neighbour để ép thất bại. Dù endpoint còn nhớ MAC, bridge vẫn phải xử lý frame trong VLAN tương ứng; cache ARP không thay membership lớp 2.

### 11.3. Khôi phục B về VLAN 10 và thử lại

```bash
sudo bridge -n nl10-sw vlan del dev sw-b vid 20
sudo bridge -n nl10-sw vlan add dev sw-b vid 10 pvid untagged
sudo bridge -n nl10-sw vlan show

sudo ip netns exec nl10-a ping -n -c 3 -W 1 -w 6 192.0.2.20
```

Một chuỗi kết quả cùng VLAN hoạt động → đổi khác VLAN không hoạt động → khôi phục hoạt động, kèm cấu hình đọc lại ở từng bước, là bằng chứng rõ hơn một lần ping thất bại đơn lẻ.

Nếu pha khôi phục vẫn không hoạt động, không đánh dấu lab đạt. Kiểm tra thao tác, link và dữ liệu đã đọc; không thêm routing liên VLAN để làm kết quả “xanh” vì đó sẽ đổi mục tiêu.

## 12. Pha C: VLAN tagged 30 trên cùng các link

Sau khi pha B đã khôi phục về VLAN 10, hai cổng sw-a/sw-b đang mang untagged VLAN 10.

Mục tiêu mới:

```text
eth0 của endpoint:       untagged trên link -> PVID 10
eth0.30 của endpoint:    tagged VLAN 30
bridge:                 cho phép VLAN 30 trên cả hai cổng
```

### 12.1. Cho phép VLAN 30, giữ tag khi ra cổng

```bash
sudo bridge -n nl10-sw vlan add dev sw-a vid 30
sudo bridge -n nl10-sw vlan add dev sw-b vid 30
sudo bridge -n nl10-sw vlan show
```

VLAN 30 không có cờ `pvid untagged` trong các dòng vừa thêm. PVID 10 vẫn phục vụ frame untagged.

Đây là sự khác nhau giữa “VLAN được phép trên cổng” và “VLAN mặc định cho frame không tag”. Không đổi PVID sang 30 khi mục tiêu là thêm VLAN tagged song song.

### 12.2. Tạo interface VLAN ở endpoint

```bash
sudo ip -n nl10-a link add link eth0 name eth0.30 type vlan id 30
sudo ip -n nl10-b link add link eth0 name eth0.30 type vlan id 30

sudo ip -n nl10-a address add 198.51.100.10/24 dev eth0.30
sudo ip -n nl10-b address add 198.51.100.20/24 dev eth0.30

sudo ip -n nl10-a link set dev eth0.30 up
sudo ip -n nl10-b link set dev eth0.30 up
```

Các địa chỉ mới ở subnet khác để dễ phân biệt hai đường logic. Không xóa địa chỉ 192.0.2.x trên eth0; hai mạng đang tồn tại song song theo cấu hình của lab.

Đọc:

```bash
sudo ip -n nl10-a -d link show dev eth0.30
sudo ip -n nl10-b -d link show dev eth0.30
sudo ip -n nl10-a -br address show
sudo ip -n nl10-b -br address show
```

Xác nhận lower link là eth0 và VLAN ID thực sự là 30. Tên có dấu `.30` chỉ là quy ước đặt tên; VLAN ID trong cấu hình mới là bằng chứng.

### 12.3. Kiểm tra hai đường logic

```bash
sudo ip netns exec nl10-a ping -n -I eth0.30 -c 3 -W 1 -w 6 198.51.100.20
sudo ip netns exec nl10-a ping -n -I eth0 -c 3 -W 1 -w 6 192.0.2.20
```

Trong mô hình đã cấu hình đúng, cả VLAN 30 tagged và đường untagged/PVID 10 đều có thể hoạt động.

Các phép ping được giới hạn vào đúng interface để câu hỏi rõ ràng hơn. Không suy chúng xác nhận router liên VLAN: không có router hay default trong lab.

Đọc FDB/membership:

```bash
sudo bridge -n nl10-sw vlan show
sudo bridge -n nl10-sw fdb show br br0
```

Một MAC có thể liên quan nhiều VLAN tùy cách endpoint tạo frame. Không yêu cầu mỗi VLAN phải có MAC hoàn toàn khác để công nhận phân đoạn.

### 12.4. Đọc đúng ý nghĩa của lab

Lab đã minh họa:

- Namespace giữ phạm vi địa chỉ/route riêng.
- Veth là các cặp nối phạm vi.
- Bridge chuyển frame giữa các cổng.
- VLAN membership quyết định phân đoạn.
- Interface VLAN kết thúc tagged VLAN ở endpoint.
- PVID/egress untagged khác với cổng cho phép tagged VLAN.

Lab chưa kiểm tra:

- Trunk của switch vật lý.
- Offload phần cứng.
- LACP hoặc độ tin cậy bond.
- Throughput, MTU đầy đủ và tải nhiều máy.
- Firewall liên VLAN hoặc chính sách bảo mật hoàn chỉnh.

Không đặt kết quả bond thành PASS từ một lab chỉ dùng veth/bridge. Bond có bài kiểm tra riêng với peer và mode phù hợp.

## 13. Dọn đúng các namespace mới

### 13.1. Thu bằng chứng trước

Ghi sơ đồ, địa chỉ, trạng thái port, VLAN và kết quả từng pha. Nếu cần so FDB, lấy dữ liệu trước khi xóa vì cgroup không liên quan và không giúp phục hồi topology mạng đã xóa.

Không restart mạng host để dọn lab.

### 13.2. Kiểm tra tiến trình bên trong

```bash
sudo ip netns pids nl10-a
sudo ip netns pids nl10-b
sudo ip netns pids nl10-sw
```

Các phép ping hữu hạn nên đã kết thúc. Nếu có PID không mong đợi, xác định nó trước. Không kill mọi PID chỉ vì thuộc cùng namespace.

Kiểm tra tên/thiết bị đúng đối tượng của bài:

```bash
sudo ip -n nl10-sw -br link show
sudo ip -n nl10-a -br address show
sudo ip -n nl10-b -br address show
```

### 13.3. Xóa từng namespace đúng tên

Sau khi xác nhận chúng mới được tạo cho lab và không có công việc khác:

```bash
sudo ip netns delete nl10-a
sudo ip netns delete nl10-b
sudo ip netns delete nl10-sw
ip netns list
```

Các veth/bridge/VLAN chỉ thuộc các phạm vi đó được giải phóng theo vòng đời tương ứng. Không dùng `ip -all netns delete`.

Nếu một bước tạo trước đó thất bại, chỉ dọn các đối tượng thực sự đã được tạo bởi lần thử này. Thông báo “không có namespace” không phải lý do thử xóa interface cùng tên ở host.

Đọc host lại:

```bash
ip -br address show
ip -4 route show table main
```

Lab không chủ đích sửa host network. Các phần mềm khác có thể thay host trong lúc đó; nếu có chênh lệch, xác định nguồn/thời điểm thay vì ép runtime về snapshot cũ bằng lệnh xóa/thêm hàng loạt.

## 14. Xác nhận bonding bằng một kế hoạch riêng

Không cần tạo bond trên card đang mang phiên quản trị để hoàn thành bài. Với hệ thống thật, một lần kiểm tra bond phải được lên kế hoạch cùng phía switch và đường quản trị độc lập.

### 14.1. Active-backup

Một kế hoạch đo có thể gồm:

1. Ghi mode, thành viên active, trạng thái từng link, monitoring và topology.
2. Xác nhận hai đường phục vụ đúng VLAN/mạng cần thiết.
3. Có một luồng ứng dụng thử được phép và chỉ số gián đoạn.
4. Tạo đúng một lỗi link theo kế hoạch bảo trì.
5. Ghi thời điểm member active đổi, sự học MAC/neighbour và tác động ứng dụng.
6. Khôi phục link rồi kiểm tra chính sách chọn lại.
7. Kiểm tra cả đường dự phòng thật sự có dữ liệu, không chỉ carrier.

Không suy “bond0 vẫn UP” đủ chứng minh failover người dùng không gián đoạn. Cũng không hứa mọi phiên sẽ được bảo toàn nếu các thành phần ngoài bond không nhất quán.

### 14.2. LACP

Ngoài các bước về giám sát và ứng dụng, cần đối chiếu:

- Các cổng có cùng nhóm LACP/partner logic đúng.
- Trạng thái aggregator, collecting/distributing của thành viên.
- Tốc độ/duplex và VLAN allowed/native đúng hai phía.
- Chính sách phân bố chiều gửi của host và chiều nhận của switch.
- Số luồng, endpoint, kích thước và giới hạn của phương pháp đo.

Không đánh giá 2 × 1 Gbit/s bằng cách lấy một lần truyền một luồng rồi yêu cầu đạt 2 Gbit/s. Một bài đo aggregate phải có nhiều luồng phù hợp và vẫn có thể phân bố không đều.

### 14.3. Link failure và upstream failure là hai bài khác

Rút một cáp hoặc làm mất carrier kiểm tra một loại lỗi. Router upstream hỏng khi carrier còn UP là loại khác. Phương pháp giám sát chỉ nhìn carrier chưa tự bao phủ cả hai.

Ghi rõ loại lỗi đã thử và giới hạn bảo vệ đạt được. Một thiết kế dư thừa tốt cần hiểu những điểm lỗi chung còn lại, không chỉ đếm hai sợi cáp.

## 15. Đọc một mẫu Netplan kết hợp bond, VLAN và bridge

Mẫu sau dành cho một hệ thống thử nghiệm có topology vật lý/switch đã được chuẩn bị. Nó minh họa vị trí các lớp; không phải cấu hình để chép vào máy đang SSH và không phải cách lưu lại ba namespace của lab.

Giả định:

- enp1s0/enp2s0 là hai cổng dành riêng cho bond active-backup.
- Cả hai đường switch cho phép VLAN 100 và 200 theo cùng thiết kế.
- VLAN 100 là mạng quản trị IPv4.
- VLAN 200 phục vụ bridge ứng dụng.
- Host cần một IP trong mỗi mạng; chỉ mạng quản trị có default trong ví dụ.
- Cấu hình IPv6, DNS và công cụ quản lý khác phải được xem xét riêng khi triển khai thật.

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: false
      link-local: []
    enp2s0:
      dhcp4: false
      dhcp6: false
      link-local: []
  bonds:
    bond0:
      interfaces:
        - enp1s0
        - enp2s0
      dhcp4: false
      dhcp6: false
      link-local: []
      parameters:
        mode: active-backup
        primary: enp1s0
        mii-monitor-interval: 100ms
  vlans:
    vlan100:
      id: 100
      link: bond0
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
    vlan200:
      id: 200
      link: bond0
      dhcp4: false
      dhcp6: false
      link-local: []
  bridges:
    br-app:
      interfaces:
        - vlan200
      addresses:
        - 198.51.100.10/24
      parameters:
        stp: true
```

Đọc theo quan hệ:

| Lớp | Có IP dịch vụ trong mẫu? | Lý do |
| --- | --- | --- |
| Hai thành viên vật lý | Không | Chỉ mang bond |
| bond0 | Không | Mang các VLAN phía trên |
| vlan100 | Có | Host kết thúc mạng quản trị ở đây |
| vlan200 | Không | Là cổng lớp 2 của br-app |
| br-app | Có | Host tham gia mạng ứng dụng qua bridge |

Mẫu dùng các loại `bonds`, `vlans`, `bridges` và tham số bond theo cú pháp Netplan; cần đối chiếu phiên bản và renderer tại máy. [Netplan YAML reference](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

### 15.1. Những điều mẫu chưa tự làm

Mẫu không cấu hình switch ngoài, không tạo máy ảo/container và không gắn tự động mọi tap/veth của ứng dụng vào bridge. Công cụ quản lý guest/container phải tham gia đúng thiết kế.

Không đổi mode sang 802.3ad mà bỏ qua phía switch. Nếu dùng LACP, kế hoạch cần thay đổi cả partner/group, monitoring, chính sách băm và xác minh kết quả.

Địa chỉ IP quản trị chuyển sang lớp logic có thể làm mất phiên hiện tại trong quá trình áp dụng. Cần console hoặc đường quản trị độc lập, nội dung cấu hình gốc và kế hoạch hoàn tác trước khi đổi host thật.

### 15.2. Không quản lý cùng một đối tượng bằng hai nguồn cạnh tranh

Nếu Netplan sinh cấu hình networkd, không đồng thời sửa các tệp được sinh rồi trông chờ thay đổi bền vững. Nếu NetworkManager hoặc runtime container đang sở hữu interface, cần biết nguồn quản lý thực tế.

Các lệnh ip/bridge trong lab chỉ tạo runtime trong namespace. Chúng không tự ghi thành cấu hình qua reboot. Ngược lại, một YAML đã ghi chưa chứng minh kernel đang có đúng topology.

Một quy trình triển khai cần tách:

```text
Nguồn cấu hình -> sinh/kiểm tra backend -> áp theo kế hoạch
             -> đọc topology runtime -> kiểm tra dữ liệu/ứng dụng
             -> xác minh bền vững khi phù hợp
```

Với mạng từ xa, cơ chế áp thử có rollback vẫn cần đường phục hồi và xác minh trạng thái sau hủy/timeout. Đừng dùng reboot để thử cấu hình chưa biết đúng, nhất là khi các thiết bị ảo và địa chỉ quản trị đã đổi lớp.

## 16. Chẩn đoán theo đúng lớp

### 16.1. Bắt đầu từ phạm vi và sơ đồ

Trước khi chạy nhiều lệnh, viết:

```text
Tiến trình ở namespace nào?
Interface endpoint nối tới peer nào?
Peer thuộc bridge/bond nào?
VLAN đi vào/ra từng cổng thế nào?
IP và route nằm trên lớp nào?
Có thiết bị vật lý/switch nào trong đường đó?
```

Nếu chưa biết điểm quan sát, một lệnh `ip address` đúng cú pháp vẫn có thể cho câu trả lời của phạm vi sai.

### 16.2. Một thứ tự kiểm tra có thể dùng

| Bước | Nguồn dữ liệu | Câu hỏi |
| --- | --- | --- |
| Namespace | `readlink /proc/PID/ns/net`, công cụ runtime | Đang nhìn đúng ngăn xếp chưa? |
| Link/peer | `ip -d link` | Thiết bị có tồn tại, peer/lower/master đúng không? |
| Bridge port | `bridge link` | Port thuộc bridge đúng và đang forwarding chưa? |
| VLAN | `bridge vlan`, chi tiết netdevice VLAN | VID/PVID/egress/tagging có khớp? |
| FDB | `bridge fdb` | MAC được học/cấu hình ở VLAN/cổng nào? |
| Bond | `/proc/net/bonding/...`, switch | Mode/member/partner/monitor có đúng? |
| Lớp 3 | `ip address`, `ip route get`, neighbour | IP, prefix, next hop và đường về có hợp lý? |
| Socket/ứng dụng | `ss`, journal, phép thử hợp lệ | Đã tới đúng endpoint và xử lý được yêu cầu chưa? |

Không phải lúc nào cũng cần đi hết bảng. Dùng triệu chứng để chọn phần liên quan, nhưng không nhảy sang đổi firewall khi membership VLAN chưa đúng.

### 16.3. Link UP nhưng không qua được VLAN

Hướng xem:

- Hai đầu có cùng VLAN ID mong muốn không.
- Cổng switch/bridge cho VLAN đó hay chưa.
- PVID và egress untagged có cùng ý định.
- Endpoint đang gửi trên eth0 hay interface VLAN.
- Lớp địa chỉ/route có đang chọn đúng netdevice.
- Có lọc frame ở bridge hoặc lớp khác.

Link UP chỉ xác nhận một phần đường dưới. Không chứng minh allowed VLAN đúng.

### 16.4. FDB có MAC nhưng ping thất bại

FDB chỉ cho biết học/chuyển lớp 2 trong phạm vi. Cần xem prefix IP, neighbour, host nhận có địa chỉ đúng, route và luật lọc liên quan.

Cũng có thể entry còn từ giai đoạn trước. Ghi thời điểm và vòng đời; không lấy một MAC động cũ làm biên nhận cho gói mới.

### 16.5. Bond vẫn UP nhưng ứng dụng mất đường

Xác định:

- Bond có thành viên thực sự forwarding không.
- Thành viên active hoặc aggregator đã đổi chưa.
- VLAN allowed có khác trên đường dự phòng không.
- Switch/router upstream và bảng MAC có ổn định.
- Monitoring chỉ phát hiện carrier hay bao phủ loại lỗi đang gặp.
- Ứng dụng và đường về có duy trì được phiên.

Không chỉ tăng tần suất monitor khi nguồn lỗi nằm sau một switch vẫn giữ carrier.

### 16.6. Bridge không đồng nghĩa không có firewall

Linux có cơ chế lọc lưu lượng bridge và các đường tương tác với các hook firewall tùy cấu hình. Không giả định mọi frame bridge luôn bỏ qua mọi luật chỉ vì không route IP.

Ngược lại, không tắt toàn bộ firewall host để loại trừ khi lab đã được tách riêng. Xác định đúng namespace, family/hook và luật liên quan theo quyền quản trị trước.

## 17. Các tình huống độc lập để luyện suy luận

### Tình huống A — Namespace mới chỉ có loopback

Dữ kiện: đã tạo namespace nhưng chưa nối veth; `ip -n ... address` chỉ có lo.

Nhận định: phù hợp với một phạm vi mới chưa có đường nối. Không cần sửa route host hoặc DNS public để làm interface tự xuất hiện. Cần thiết kế kết nối namespace trước.

### Tình huống B — Hai endpoint cùng /24 nhưng ở VLAN khác nhau

Dữ kiện: A/B có 192.0.2.10/24 và 192.0.2.20/24, cổng access ở VLAN 10/20, không có router/bridge nối hai miền.

Nhận định: cùng prefix IP không vượt qua phân đoạn lớp 2. Việc thêm default không làm A tự gửi trực tiếp tới B theo cách mong muốn; cần sửa membership nếu chúng phải cùng mạng hoặc thiết kế liên VLAN riêng nếu chủ đích tách.

### Tình huống C — VLAN interface đúng, switch không cho VID

Dữ kiện: host có eth0.30, VID 30; link UP; switch port chỉ cho VLAN 10.

Nhận định: cấu hình endpoint chưa đồng nhất đường mang. Không cần đổi IP trước khi đối chiếu VID allowed/trunk.

### Tình huống D — Active-backup đổi member nhưng mạng ứng dụng mất

Dữ kiện: member dự phòng có carrier; bond đã chuyển active; chỉ đường chính cho VLAN ứng dụng.

Nhận định: bằng chứng failover link không đủ. Hai đường không tương đương về VLAN nên lớp trên bị ảnh hưởng. Cần thống nhất topology/policy phía switch.

### Tình huống E — Hai link LACP 1 Gbit/s, một luồng khoảng một link

Dữ kiện: aggregator/partner hợp lệ; một lần truyền đơn không vượt khả năng danh nghĩa của một thành viên.

Nhận định: chưa có mâu thuẫn với phân bố theo luồng. Cần phương pháp nhiều luồng và kiểm soát các giới hạn khác nếu mục tiêu đo aggregate.

### Tình huống F — Chuyển IP từ card sang bridge qua SSH

Dữ kiện: card đang mang IP quản trị được đưa vào bridge; IP trên lớp trên chưa áp đúng; mất SSH.

Nhận định: thay đổi topology đã tác động tới lớp sở hữu địa chỉ quản trị. Đây là lý do cần console, nguồn cấu hình gốc và kế hoạch áp/hoàn tác; không phải bằng chứng bridge luôn không dùng được với SSH.

## 18. Các phát biểu cần sửa

| Phát biểu | Cách hiểu phù hợp |
| --- | --- |
| “Namespace là một VM” | Nó tách phạm vi mạng, vẫn dùng kernel và cần cơ chế khác cho các tài nguyên khác |
| “Ip netns list cho mọi container namespace” | Nó chủ yếu liệt kê namespace được đặt tên theo cơ chế của công cụ |
| “Veth là một card ra Internet” | Nó là một cặp link, cần peer và topology phía sau |
| “Bridge cần IP để chuyển mọi frame” | Chuyển lớp 2 không bắt buộc bridge có IP host |
| “Cổng bridge thiếu IPv4 là lỗi” | Cổng có thể chỉ mang lớp 2, IP nằm ở bridge hoặc guest |
| “FDB là bảng route” | FDB chuyển theo MAC/VLAN/port, route thuộc lớp 3 |
| “Cùng /24 chắc chắn cùng mạng lớp 2” | VLAN hoặc topology có thể tách chúng |
| “PVID và untagged là cùng một cờ” | Một bên phân loại ingress, một bên điều khiển egress |
| “Tên .30 chứng minh VLAN 30” | Phải đọc VLAN ID thực, tên là quy ước |
| “Tạo VLAN interface là cấu hình xong trunk” | Còn switch/bridge membership và hai phía đường mang |
| “VLAN mã hóa dữ liệu” | Nó phân đoạn, không tự bảo mật nội dung bằng mã hóa |
| “Bond nối mọi card thành một mạng bất kể topology” | Thành viên và phía mạng phải phù hợp mode/thiết kế |
| “LACP luôn gấp đôi một luồng TCP” | Chính sách phân bố theo luồng không hứa tổng tốc độ cho một luồng |
| “Hai dây cùng switch loại bỏ mọi điểm lỗi” | Switch/uplink/nguồn vẫn có thể là điểm chung |
| “Carrier monitor kiểm tra được mọi dịch vụ upstream” | Nó chỉ quan sát phạm vi tín hiệu monitor tương ứng |
| “Xóa tên namespace luôn chấm dứt mọi tiến trình” | Tiến trình/tham chiếu khác có thể giữ phạm vi sống |
| “Lệnh ip runtime đã lưu qua reboot” | Cần nguồn cấu hình bền vững và thành phần quản lý phù hợp |

## 19. Bài tập và câu hỏi tự kiểm tra

Trả lời trước khi đọc phần gợi ý.

1. Hãy ánh xạ namespace, bridge, VLAN và bond vào bốn câu hỏi chính của bài.
2. Hai namespace cùng có eth0 và TCP port 8080 có nhất thiết xung đột không?
3. Vì sao bật lo trong một namespace mới không làm nó có Internet?
4. Cặp veth đóng vai trò gì khi hai đầu ở hai namespace?
5. Vì sao bridge của lab không cần địa chỉ IPv4?
6. FDB khác bảng neighbour và route ở điểm nào?
7. Hai cổng đều UP có đủ để xác nhận STP đã cho forwarding không?
8. PVID tác động ở chiều nào? Egress untagged tác động ở chiều nào?
9. Hai máy cùng /24 ở VLAN 10 và 20 không có router có tự trao đổi trực tiếp được không?
10. Tạo eth0.30 có tự làm switch cho phép VLAN 30 không?
11. Vì sao lab đặt vlan_default_pvid 0 rồi thêm membership rõ ràng?
12. Trong pha B, vì sao cần có baseline cùng VLAN hoạt động trước?
13. Nếu pha khác VLAN thất bại nhưng pha khôi phục cũng thất bại, có đủ bằng chứng lab đạt chưa?
14. Trong pha C, VLAN 10 untagged và VLAN 30 tagged có thể cùng đi trên một link không?
15. Bond active-backup khác bridge chứa hai card thế nào?
16. LACP qua hai switch độc lập cần điều kiện gì ở phía peer?
17. Hai link 1 Gbit/s có bảo đảm một TCP flow đạt 2 Gbit/s không?
18. Monitor carrier có xác nhận router upstream đang chuyển dữ liệu không?
19. Trong sơ đồ bond0 → vlan200 → br-app, IP host mạng ứng dụng thường đặt ở đâu?
20. Vì sao không chuyển card quản trị thật vào lab namespace?
21. Trước khi xóa namespace, cần kiểm tra những gì?
22. Một lần ping trong lab xác nhận điều gì và chưa xác nhận điều gì?
23. Nếu thấy VLAN ID đúng nhưng không có phản hồi, nên chọn dữ kiện tiếp nào thay vì đổi mọi IP?
24. Hãy nêu một điểm lỗi chung còn lại khi bond có hai cáp tới cùng switch.

Bài tập tổng hợp: vẽ một hệ thống có hai card thành bond active-backup, VLAN quản trị và VLAN ứng dụng, bridge cho hai guest. Đánh dấu nơi đặt IP host/guest, cổng switch cần mang các VLAN và nguồn dữ liệu dùng để xác minh từng lớp. Không cần triển khai lên host thật.

## 20. Gợi ý tự đối chiếu

1. Namespace: phạm vi ngăn xếp; bridge: cổng chuyển frame; VLAN: miền lớp 2; bond: cách dùng các link thành viên.
2. Không nhất thiết. Không gian mạng/socket được tách; cần xét cơ chế công bố ra ngoài nếu có.
3. Lo chỉ là loopback của phạm vi đó; chưa có link/route ra ngoài.
4. Nó tạo liên kết ảo giữa hai phạm vi; còn cần địa chỉ/topology phù hợp.
5. Chuyển frame giữa các port trong cùng VLAN là công việc lớp 2.
6. FDB gắn MAC/VLAN với port; neighbour gắn IP với link address/trạng thái; route chọn hướng lớp 3.
7. Chưa. Cần trạng thái port và cơ chế topology, không chỉ cờ link.
8. PVID phân loại untagged ingress; egress untagged điều khiển tag khi frame ra cổng.
9. Không theo topology đã nêu. Cùng IP prefix không phá ranh giới VLAN.
10. Không. Cần allowed VLAN/membership và cấu hình hai phía.
11. Tránh VLAN/PVID mặc định tạo đường ngoài ý định và làm phép thử khó giải thích.
12. Để biết thay đổi membership là biến có liên quan; nếu baseline đã hỏng, lần thất bại sau chưa phân biệt được nguyên nhân.
13. Chưa. Cần điều tra lỗi và ghi kết quả chưa xác nhận đầy đủ.
14. Có, khi PVID/egress/membership và endpoint cùng được thiết kế như pha C.
15. Bond chọn dùng link dưới một interface logic; bridge nối các port lớp 2 và có nguy cơ loop nếu dùng sai topology.
16. Peer phải trình bày một nhóm logic hỗ trợ thiết kế aggregation; không gộp tùy tiện hai switch rời.
17. Không. Phân bố/hash và các giới hạn đường dữ liệu quyết định.
18. Không. Nó quan sát carrier theo cơ chế được đặt, chưa là kiểm tra ứng dụng đầu-cuối.
19. Trên br-app trong mô hình bridge đã nêu; VLAN200 làm port lớp 2 của bridge.
20. Có thể cắt kết nối host và vòng đời/hoàn tác không đơn giản như lab thiết bị ảo mới.
21. Đúng tên/chủ sở hữu, đối tượng được tạo, tiến trình/tham chiếu liên quan và dữ liệu cần giữ.
22. Xác nhận các mẫu ICMP đi/về trong topology/cửa sổ đó; chưa đo mọi protocol, throughput, MTU hoặc tính bảo mật.
23. Namespace, peer/master, trạng thái bridge port, allowed VLAN/PVID/egress, neighbour và địa chỉ/route theo từng lớp.
24. Switch, nguồn điện, chassis hoặc uplink chung là các ví dụ.

## 21. Mẫu báo cáo topology và tiêu chí hoàn thành

```text
Môi trường:
- Máy, kernel, iproute2, thời điểm:
- Namespace/điểm quan sát:
- Thành phần quản lý cấu hình:

Sơ đồ:
- Endpoint và interface:
- Peer veth:
- Bridge và cổng thành viên:
- VLAN ID, PVID, egress tagging, allowed:
- Bond mode, thành viên, partner/active nếu có:
- Nơi đặt IP và route:

Bằng chứng:
- Link chi tiết và master/lower:
- Bridge port state:
- Membership và FDB:
- Trạng thái bond/monitor:
- Địa chỉ, neighbour, route:
- Phép thử có giới hạn và kết quả:

Nhận định:
- Lớp nào đã xác nhận:
- Lớp nào còn thiếu dữ liệu:
- Giới hạn của kết quả:
- Bước kiểm tra tiếp:

Kết thúc:
- Các đối tượng lab đã dọn:
- Có thay cấu hình bền vững hay không:
- Trạng thái quản trị và đường phục hồi:
```

Bạn hoàn thành bài khi phân biệt được bốn cơ chế, đọc được quan hệ lower/master/peer và giải thích nơi đặt IP trong topology. Bạn cũng cần xác nhận đúng phạm vi của lab, không báo kết quả bonding từ dữ liệu bridge/VLAN và không dùng một lần thất bại làm bằng chứng đầy đủ về cách ly.

## 22. Tài liệu tra cứu

- [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): tài nguyên mạng được tách.
- [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html): quản lý namespace đặt tên và vòng đời.
- [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html): cặp link ảo.
- [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html): loại netdevice và thuộc tính bridge/VLAN/bond.
- [bridge(8)](https://man7.org/linux/man-pages/man8/bridge.8.html): port, FDB và membership VLAN.
- [Kernel: Ethernet bridging](https://docs.kernel.org/networking/bridge.html): chuyển lớp 2 và VLAN filtering.
- [Kernel: bonding](https://docs.kernel.org/networking/bonding.html): mode, monitoring và yêu cầu peer.
- [systemd.netdev](https://www.freedesktop.org/software/systemd/man/latest/systemd.netdev.html): các kiểu thiết bị logic và biểu diễn cấu hình networkd.
- [Netplan YAML](https://netplan.readthedocs.io/en/stable/netplan-yaml/): bond, VLAN, bridge và tham số theo renderer.

Các trường/tùy chọn có thể khác theo kernel, iproute2 và Netplan của Ubuntu đang học. Nếu một lớp không được hỗ trợ, ghi giới hạn và dừng phần thử tương ứng; không bỏ namespace hoặc dùng card vật lý để thay thế cho cách tách lab.
