# Cấu hình VLAN, bridge và bond trong Netplan

VLAN, bridge và bond cùng tạo ra các interface logic nhưng giải quyết ba vấn đề khác nhau. VLAN tách lưu lượng theo nhãn mạng; bridge chuyển tiếp Ethernet giữa các cổng; bond kết hợp nhiều đường liên kết thành một interface theo chế độ được chọn.

Khi ghép chúng, câu hỏi quan trọng nhất là **interface nào thuộc lớp nào và địa chỉ IP của host phải nằm ở đâu**. Việc chỉ thêm ba khối YAML mà không có sơ đồ thường dẫn tới IP đặt sai tầng, cùng một cổng tham gia nhiều master hoặc cấu hình switch không khớp.

Bài học dùng Ubuntu với renderer `networkd` cho các ví dụ chính. Mỗi ca có dữ kiện riêng và không được ghép nguyên các file với nhau. Các tên NIC, VLAN và địa chỉ là minh họa; phải đối chiếu với môi trường trước khi triển khai.

## Mục tiêu và điều kiện thực hành

Sau bài học, bạn có thể:

- Chọn đúng VLAN, bridge hoặc bond theo yêu cầu.
- Viết các khối `ethernets`, `vlans`, `bridges` và `bonds` có tham chiếu nhất quán.
- Đặt địa chỉ, route và DNS lên đúng interface lớp 3 của host.
- Phân biệt bond active-backup với 802.3ad/LACP.
- Đối chiếu cấu hình Linux với cổng switch hoặc mạng của hypervisor.
- Kiểm tra nguồn, file sinh, cấu trúc runtime và hành vi dự phòng.
- Nhận ra giới hạn của `netplan generate` và `netplan try`.

Phần kiểm tra file có thể thực hiện trong root lab riêng mà chưa áp dụng mạng. Phần triển khai thực tế chỉ dành cho VM hoặc máy lab có console độc lập, cấu hình upstream phù hợp và đường khôi phục đã chuẩn bị.

Đừng chuyển một NIC đang mang phiên SSH vào bridge/bond rồi mới tìm cách khôi phục. Việc di chuyển IP giữa các tầng là thay đổi kết nối quản trị thực sự.

## 1. Phân biệt ba công cụ

| Công cụ | Câu hỏi nó giải quyết | Không tự thực hiện |
|---|---|---|
| VLAN | Lưu lượng thuộc mạng Ethernet logic nào trên đường có tagging? | Mã hóa, định tuyến giữa VLAN, cấp IP |
| Bridge | Frame được chuyển giữa những cổng Ethernet nào? | NAT, chọn gateway, gộp băng thông uplink |
| Bond | Các NIC thành viên được dùng và dự phòng theo chế độ nào? | Tạo subnet, thay thế router, tự cấu hình switch |

### VLAN: tạo một điểm nối vào mạng có nhãn

Một interface VLAN như `vlan120` gắn với parent `enp1s0` và VLAN ID `120`. Nó cho host một điểm xử lý lưu lượng của VLAN đó.

Tên `vlan120` là tên interface do bạn chọn; ID `120` mới là tham số VLAN. Không suy luận rằng tên chứa số nào thì thiết bị chắc chắn dùng VLAN đó.

Host và phía bên kia phải thống nhất chỗ gắn/bỏ tag. Tạo interface VLAN không làm cổng switch tự chuyển sang chế độ trunk.

### Bridge: một switch Ethernet bằng phần mềm

Linux bridge chuyển tiếp frame theo địa chỉ MAC giữa các cổng thành viên. Đây là lớp 2; khi host cần tham gia mạng IP trên bridge, địa chỉ của host thường được đặt lên interface bridge. [Tài liệu Ethernet Bridging của Linux](https://docs.kernel.org/networking/bridge.html).

Một bridge có thể nối cổng uplink với tap của máy ảo. Bridge không tự tạo VM, tap, DHCP server hoặc NAT.

Một bridge không có IP vẫn có thể chuyển frame. Ngược lại, bridge có IP không trở thành router giữa mọi mạng được nối vào.

### Bond: một interface logic phía trên nhiều NIC

Bond trình bày nhiều NIC như một link logic; cách sử dụng thành viên tùy mode. Cần chọn mode tường minh thay vì dựa vào mặc định. [Tài liệu Linux bonding](https://docs.kernel.org/networking/bonding.html).

Nếu bond phục vụ chính host trực tiếp, IP có thể nằm trên bond. Nếu bond là parent của VLAN hoặc thành viên bridge, IP có thể chuyển lên lớp trên theo thiết kế.

Không cộng băng thông một cách máy móc: active-backup có một đường hoạt động chính, còn LACP phân phối lưu lượng theo chính sách, không hứa mọi kết nối đơn dùng tổng tốc độ mọi cổng.

## 2. Vẽ cấu trúc trước khi viết YAML

### Bốn cấu trúc độc lập

**Ca VLAN cho chính host:**

```text
cổng switch tagged VLAN 120
          |
       enp1s0
          |
      vlan120
          |
  IP của host trên VLAN 120
```

**Ca bridge với một uplink:**

```text
mạng Ethernet untagged
          |
       enp1s0
          |
         br0 ---- tap/vNIC của VM
          |
      IP của host
```

**Ca bond phục vụ host trực tiếp:**

```text
enp1s0 ----\
           bond0 ---- IP của host
enp2s0 ----/
```

**Ca kết hợp:**

```text
enp1s0 ----\
           bond0 ---- vlan120 ---- br120 ---- tap/vNIC của VM
enp2s0 ----/                         |
                              IP của host
```

Ở ca kết hợp, không đặt lại cùng IP trên `enp1s0`, `enp2s0`, `bond0` và `vlan120`. Những đối tượng ấy làm các lớp truyền dẫn phía dưới `br120`.

### Một bảng chủ sở hữu lớp 3

Trước khi cấu hình, điền:

| Đối tượng | Vai trò | Có IP của host không? |
|---|---|---|
| NIC vật lý/vNIC | Uplink hoặc thành viên bond | Theo sơ đồ, thường không khi đã làm cổng thành viên |
| Bond | Link logic kết hợp | Có nếu là điểm lớp 3 cuối; không nếu chỉ chở lớp trên |
| VLAN | Điểm kết thúc tag trên parent | Có nếu host dùng trực tiếp; không nếu làm cổng bridge |
| Bridge | Switch lớp 2 và điểm host tham gia | Có nếu host cần IP ở mạng đó |
| Tap của guest | Cổng của VM do nền tảng VM quản lý | IP của guest nằm trong guest |

Không có luật “mọi bridge phải có IP” hoặc “mọi bond đều không có IP”. Vị trí IP theo điểm lớp 3 được chọn cho từng mạng.

### Không dùng một cổng làm hai đường song song ngoài ý định

Nếu `enp1s0` và `enp2s0` đã là thành viên `bond0`, bridge phía trên nên nhận `bond0` hoặc VLAN trên bond theo thiết kế. Đừng thêm cả các NIC thành viên lẫn bond vào cùng bridge.

Cũng không đặt cùng một NIC làm thành viên của hai bridge độc lập. Nếu cần nhiều mạng logic trên một uplink, xác định ranh giới VLAN hoặc một thiết kế bridge có filtering phù hợp.

Bài dùng mô hình một interface VLAN làm cổng của một bridge cho từng VLAN, không triển khai một bridge trunk có VLAN filtering cho nhiều guest.

## 3. Đối chiếu với switch và hypervisor

Netplan chỉ cấu hình phía Linux. Một YAML hợp lệ không chứng minh đầu kia sẵn sàng.

### Tagged và untagged phải thống nhất

| Phía Linux dự kiến | Phía upstream cần xác nhận |
|---|---|
| Ethernet trực tiếp ở một mạng untagged | Cổng access/untagged đúng VLAN theo thiết kế |
| `vlan120` trên parent | VLAN 120 được chuyển tagged tới parent |
| Nhiều VLAN trên một parent | Danh sách VLAN được phép và chính sách native/untagged |
| VLAN trong guest | Hypervisor chuyển tag tới guest theo chính sách đã cấu hình |
| Hypervisor đã bỏ tag trước khi đưa vào guest | Guest nhận mạng tương ứng như untagged, trừ thiết kế khác rõ ràng |

Một vNIC đã được port group ánh xạ vào VLAN 120 có thể nhận frame untagged trong guest. Nếu guest lại thêm `vlan120` mà nền tảng không cho trunk, kết nối có thể sai. Phải biết tag kết thúc ở hypervisor hay ở Linux guest.

### Bond cần hai đầu thống nhất chế độ

Active-backup không yêu cầu một nhóm LACP, nhưng hai đường vẫn cần đến cùng mạng cần phục vụ, có VLAN/MTU và chính sách MAC phù hợp.

802.3ad yêu cầu thiết kế LACP tương ứng phía switch. Nếu đi qua hai switch, chúng phải có cơ chế được hỗ trợ để trình bày nhóm liên kết đúng; không coi hai switch độc lập bất kỳ là một LACP partner.

Không cung cấp lệnh cấu hình switch chung cho mọi hãng. Hãy ghi yêu cầu và đối chiếu với hướng dẫn của thiết bị cụ thể.

### Bridge của VM còn phụ thuộc chính sách MAC

Một host bridge có thể đưa frame của nhiều MAC guest ra uplink. Hypervisor hoặc switch upstream có thể áp dụng giới hạn MAC, port security hoặc chính sách chống giả mạo.

Nếu host liên lạc được nhưng guest không, đừng kết luận ngay bridge sai. Cần kiểm tra chính sách nền tảng và đường frame của MAC guest.

Không tắt toàn bộ các chính sách kiểm soát chỉ để thử. Xác định đúng yêu cầu của mạng lab và phạm vi cho phép.

## 4. Chuẩn bị nguồn Netplan và nhận diện thiết bị

Trên máy được phép quan sát:

```bash
ip -br link
ip -br addr
ip -d link show
sudo netplan get
```

Đọc tên runtime, MAC, loại đối tượng, master hiện có và IP/route đang phục vụ quản trị. Xác nhận `enp1s0`/`enp2s0` trong ví dụ tương ứng với adapter nào ở môi trường thật.

### ID cấu hình và tên runtime

Tham chiếu trong `interfaces` và `link` dùng các ID đã được định nghĩa trong cấu hình Netplan. Nếu bạn dùng ID logic kèm match cho NIC vật lý, phải tham chiếu ID đó nhất quán.

Các ví dụ chính dùng tên NIC trực tiếp làm ID để dễ theo dõi. Các tên thiết bị ảo như `bond0`, `vlan120` và `br120` biểu thị những thiết bị cần tạo.

Không thêm `set-name` chỉ để làm ví dụ giống tên máy mẫu. Đổi tên có thể ảnh hưởng tham chiếu ở firewall, monitoring hoặc hệ thống quản lý khác.

### Kiểm tra toàn bộ cây hợp nhất

Netplan có thể đọc nhiều file nguồn. Khi chuyển IP từ NIC lên bridge, chỉ tạo một file mới chưa chắc đã xóa địa chỉ hoặc DHCP do file cũ khai báo.

Đọc `netplan get` để tìm:

- DHCP còn bật ở NIC thấp hơn hay không.
- Địa chỉ cũ có vẫn hiện trên NIC hay không.
- Một interface có đang tham gia một master khác không.
- Route mặc định có bị nhân đôi ngoài ý định không.
- Renderer của các đối tượng liên quan có nhất quán không.

Trước khi sửa nguồn thật, xác định ai quản lý file: người vận hành, cloud-init hay hệ thống quản lý cấu hình. Không ghi đè một nguồn tự sinh rồi kỳ vọng thay đổi sẽ bền vững.


## 5. Ca A: VLAN trực tiếp trên một NIC

### Dữ kiện và ý định

Ca độc lập này có:

| Mục | Giá trị minh họa |
|---|---|
| Parent | `enp1s0` |
| VLAN được chuyển tagged | `120` |
| Interface VLAN | `vlan120` |
| IP host | `192.0.2.10/24` |
| Gateway | `192.0.2.1` |
| DNS | `192.0.2.53` |
| IP trên parent | Không có trong thiết kế ca |

Cổng switch/hypervisor đã được cấu hình để VLAN 120 tới Linux dưới dạng tagged. Không có nhu cầu mạng untagged trên parent.

### YAML của ca A

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
  vlans:
    vlan120:
      id: 120
      link: enp1s0
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
      nameservers:
        addresses:
          - 192.0.2.53
```

Đây là ca chỉ dùng IPv4 tĩnh đã chọn. Các thuộc tính tắt DHCPv6, RA và link-local làm ý định ở lớp IP rõ ràng trong ví dụ; không phải khuyến nghị tắt IPv6 cho mọi hệ thống.

`link: enp1s0` phải trỏ tới một định nghĩa Netplan có thật. `id: 120` diễn đạt VLAN, còn `vlan120` là tên interface logic cần tạo. [Tham chiếu VLAN của Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/#properties-for-device-type-vlans).

### Tại sao parent không có IP?

Ở ca A, parent chỉ vận chuyển frame tagged cho VLAN phía trên. Địa chỉ và default route phục vụ host nằm trên `vlan120`.

Trong một thiết kế khác, parent có thể đồng thời phục vụ một mạng untagged, nhưng phải có yêu cầu và hồ sơ rõ. Không tự giữ IP cũ trên parent “cho chắc” khi đang chuyển sang VLAN; điều đó tạo thêm một điểm lớp 3 ngoài ý định.

### Hai VLAN trên cùng parent

Muốn thêm một mạng dữ liệu riêng, có thể thêm định nghĩa VLAN thứ hai với ID và subnet riêng. Ví dụ đoạn bổ sung để đọc:

```yaml
vlans:
  vlan120:
    id: 120
    link: enp1s0
    addresses:
      - 192.0.2.10/24
  vlan220:
    id: 220
    link: enp1s0
    addresses:
      - 198.51.100.10/24
```

Đoạn này rút gọn, không thay cho toàn bộ cấu hình đã kiểm tra. Mạng dữ liệu không tự cần một default route khác. Cần quyết định đường ra theo thiết kế trước khi thêm gateway cho mọi VLAN.

Hai interface VLAN không tự định tuyến cho nhau. Nếu host được dự định làm router, cần cấu hình chuyển tiếp, route và chính sách riêng ngoài nội dung cơ bản của ca.

### Kiểm tra runtime sau khi đã triển khai trong lab

```bash
ip -d link show dev vlan120
ip -4 addr show dev vlan120
ip -4 route show
networkctl --no-pager status vlan120
```

Đối chiếu VLAN ID, parent thực tế, địa chỉ và route. `ip -d link` cung cấp chi tiết loại thiết bị và thông tin VLAN. [Tài liệu ip link](https://man7.org/linux/man-pages/man8/ip-link.8.html).

Tên hiển thị `vlan120@enp1s0` có thể bổ sung thông tin parent theo định dạng công cụ; phần quan hệ đó không nên bị chép máy móc thành tên interface mới.

Nếu link tồn tại nhưng không tới gateway, lần theo VLAN 120 trên đường upstream. Không thay ID ngẫu nhiên để tìm một mạng có thể ping.

## 6. Ca B: Bridge với một cổng uplink

### Dữ kiện và ý định

Đây là ca độc lập khác:

- `enp1s0` nối mạng untagged của lab.
- `br0` là Linux bridge.
- IP quản trị của host `192.0.2.10/24` nằm trên `br0`.
- Một nền tảng VM có thể gắn tap của guest vào `br0` sau này.
- Không có bond hoặc VLAN trong ca này.

Chỉ có một uplink Ethernet vật lý trong bridge. Không nối thêm cổng thứ hai về cùng mạng để “tăng tốc” nếu chưa có thiết kế chống loop.

### YAML của ca B

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
  bridges:
    br0:
      interfaces:
        - enp1s0
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
      nameservers:
        addresses:
          - 192.0.2.53
      parameters:
        stp: true
```

`interfaces` liệt kê ID các cổng tham gia bridge; chúng phải có định nghĩa tương ứng. IP, route và DNS thuộc bridge vì đây là điểm host tham gia mạng trong ca.

Không tạo tap của VM bằng cách tự đoán tên rồi thêm vào YAML. Tap thường được nền tảng VM tạo và gắn vào bridge theo vòng đời guest.

### Nếu dùng DHCP cho host

Ở một thiết kế lab có DHCP phù hợp, ý định có thể là bật `dhcp4: true` trên `br0` thay vì khối địa chỉ/route tĩnh của ca B. Không đồng thời bật DHCP trên `enp1s0` chỉ vì bridge dùng DHCP.

Khi host chuyển từ IP trực tiếp trên NIC sang IP trên bridge, cấu hình cũ trên NIC phải được giải quyết ở nguồn và trong cây hợp nhất. Đừng chỉ thêm bridge để lại hai điểm cấu hình lớp 3 cạnh nhau.

### STP là một lựa chọn thiết kế cần hiểu

Ví dụ bật `stp: true` tường minh. STP tham gia kiểm soát topology lớp 2 và có thể có thời gian hội tụ; không nên đánh giá trạng thái ngay trong khoảnh khắc đầu rồi tắt STP để làm kết quả xuất hiện nhanh.

Không đặt `forward-delay: 0` như một công thức phổ quát. Các timer, chế độ STP và chính sách BPDU của switch cần phù hợp với topology thực tế.

Nếu upstream có BPDU guard hoặc chính sách hạn chế bridge, phải phối hợp trước khi bật một cấu trúc phát BPDU. Đừng vô hiệu hóa bảo vệ upstream chỉ vì một ví dụ hoạt động khác với lab.

Các tham số bridge được mô tả theo cấu hình Netplan và backend. [Tham chiếu bridge của Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/#properties-for-device-type-bridges).

### Bridge không thay thế cấu hình VM

Sau khi bridge host tồn tại, guest còn cần:

| Lớp | Điều phải xác nhận |
|---|---|
| Host | Bridge đúng uplink, IP quản trị đúng tầng |
| Nền tảng VM | vNIC/tap gắn đúng bridge |
| Guest | Địa chỉ/DHCP và route của chính guest |
| Upstream | Cho phép MAC guest và mạng tương ứng |
| Chính sách | Firewall/filter phù hợp với đường frame |

Một host ping được gateway không chứng minh guest sẽ đi được. Host và guest có thể mang hai MAC và hai IP khác nhau, được kiểm soát bởi các chính sách khác nhau.

### Kiểm tra bridge

```bash
ip -d link show dev br0
ip link show master br0
bridge link show
bridge fdb show br br0
ip -4 addr show dev br0
networkctl --no-pager status br0
```

`bridge link show` giúp thấy trạng thái cổng; FDB cho thấy dữ kiện chuyển tiếp MAC đã biết. Một FDB rỗng hoặc ít mục cần được diễn giải theo thời điểm và lưu lượng, không tự chứng minh bridge sai. [Tài liệu bridge](https://man7.org/linux/man-pages/man8/bridge.8.html).

Trong ca B, `enp1s0` có `master br0` và không mang IP host là kết quả phù hợp. Đừng gọi nó là NIC chưa dùng chỉ vì `ip addr` không có địa chỉ trên cổng đó.


## 7. Ca C: Bond active-backup cho chính host

### Dữ kiện và ý định

Ca này có hai NIC `enp1s0`, `enp2s0` cùng tới mạng untagged của host. Không cấu hình LACP cho cặp cổng trong ca active-backup này. Phía switch vẫn phải cho phép cách sử dụng MAC và đường dự phòng theo thiết kế.

Host đặt `192.0.2.10/24` trên `bond0`. `enp1s0` là cổng ưu tiên. Không có bridge hoặc VLAN phía trên trong ca C.

### YAML của ca C

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
    enp2s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
  bonds:
    bond0:
      interfaces:
        - enp1s0
        - enp2s0
      parameters:
        mode: active-backup
        primary: enp1s0
        mii-monitor-interval: 100
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
      nameservers:
        addresses:
          - 192.0.2.53
```

Hai NIC thành viên được định nghĩa dưới `ethernets` và được tham chiếu trong `interfaces` của bond. Địa chỉ host nằm trên `bond0`.

Cách dùng `primary` trong active-backup giúp thể hiện cổng ưu tiên. Không dùng tham số này để cố điều khiển một nhóm LACP như thể đó là active-backup. [Ví dụ bonding của Netplan](https://netplan.readthedocs.io/en/stable/examples/#how-to-configure-interface-bonding).

### Hiểu đúng khoảng giám sát

Trong khai báo của bài, `mii-monitor-interval: 100` có đơn vị mili giây theo quy tắc của thuộc tính khi không có hậu tố thời gian. Nó không có nghĩa 100 giây và không phải thời gian khôi phục dịch vụ được bảo đảm.

MII monitoring quan sát carrier/link của thành viên. Một NIC vẫn có carrier trong khi một đường đi xa hơn đã hỏng, vì vậy phép kiểm tra này không chứng minh mọi dịch vụ đầu cuối còn truy cập được.

Thiết kế có thể cần cơ chế giám sát khác phù hợp mode và topology. Không bật đồng thời các loại monitor theo thói quen hoặc chép tham số ARP từ một ví dụ không cùng mode.

### Dự phòng cần được đo, không chỉ được khai báo

Có hai mục tiêu khác nhau:

| Mục tiêu | Bằng chứng phù hợp |
|---|---|
| Bond được tạo đúng mode/thành viên | Runtime của bond và cấu hình backend |
| Bond đổi đường khi một lỗi được kiểm soát xảy ra | Kiểm thử failover có ghi thời điểm, trạng thái và lưu lượng |
| Dịch vụ vẫn phục vụ sau lỗi | Kết quả ứng dụng/phiên làm việc theo tiêu chí đã chọn |
| Có dự phòng switch | Sơ đồ đường đi độc lập và phép thử phù hợp |

Hai cáp cắm vào cùng một switch vẫn chia sẻ lỗi của switch đó. Bond không tự tạo mức dự phòng mà topology vật lý không cung cấp.

### Đọc trạng thái bond

Sau triển khai lab:

```bash
ip -d link show dev bond0
ip link show master bond0
cat /proc/net/bonding/bond0
ip -4 addr show dev bond0
networkctl --no-pager status bond0
```

File `/proc/net/bonding/bond0` thường cho biết mode, cổng hoạt động, tình trạng thành viên và dữ liệu liên quan. Tên field cụ thể phụ thuộc mode/phiên bản.

Trong active-backup, đừng kết luận cả hai cổng đều đang chia lưu lượng chỉ vì cả hai link đều UP. Cần đọc cổng active và quan sát hành vi đúng với mode.

### MAC của bond và thành viên

Địa chỉ đang hoạt động của các thành viên có thể được xử lý theo chính sách bond. Việc cùng MAC xuất hiện trong cấu trúc đó chưa đủ để nói hai NIC bị clone.

Khi kiểm kê phần cứng, giữ MAC permanent và dữ kiện thiết bị riêng; khi kiểm tra bond, đọc MAC runtime trong bối cảnh thành viên/master.

Không tự đổi MAC để làm danh sách “không trùng” nếu sự giống nhau là hành vi có chủ đích của bond.

## 8. Ca D: Bond 802.3ad/LACP

### Khi nào chọn?

Dùng khi yêu cầu và hạ tầng hỗ trợ một nhóm liên kết LACP. Phải chuẩn bị cổng upstream cùng nhóm phù hợp, cùng chính sách VLAN và các thông số vật lý cần thiết.

Hai cổng link UP chưa chứng minh nhóm đang hoạt động đúng. Cần kiểm tra trạng thái aggregator và partner tương ứng.

### Biến thể cấu hình

Ca D dùng lại ý định IP trực tiếp trên bond của ca C nhưng là **một phương án thay thế độc lập**. Khối tham số của `bond0` được thiết kế cho 802.3ad:

```yaml
parameters:
  mode: 802.3ad
  mii-monitor-interval: 100
  lacp-rate: fast
  transmit-hash-policy: layer2+3
```

Các NIC thành viên và IP vẫn phải được khai báo đầy đủ trong một tài liệu Netplan đúng cấu trúc. Đoạn trên không phải toàn bộ file và không được đặt ngang hàng với `network`.

Không giữ `primary: enp1s0` từ ca active-backup như một tham số để chọn cổng truyền của LACP.

### Chính sách hash và giới hạn băng thông

LACP dùng việc chọn thành viên cho các luồng theo chính sách. Hai đường 1 Gb/s có thể tăng tổng khả năng phục vụ nhiều luồng, nhưng một kết nối đơn không được hứa đạt 2 Gb/s.

Phía nhận còn có chính sách phân phối của switch. Hash phía Linux không điều khiển toàn bộ chiều về.

Nếu kiểm thử chỉ có một TCP stream và thấy gần tốc độ một cổng, chưa đủ để nói bond không gộp được đường. Cần một kế hoạch đo nhiều luồng/đích phù hợp, đồng thời kiểm tra các giới hạn CPU, ứng dụng và đường truyền khác.

### lacp-rate không phải tốc độ dữ liệu

`lacp-rate: fast` liên quan nhịp trao đổi LACPDU. Nó không đổi tốc độ Ethernet của NIC và không bảo đảm ứng dụng khôi phục trong đúng một giây.

Các timer, trạng thái partner và thời gian hội tụ của mạng cùng ảnh hưởng kết quả. Không đưa một con số cấu hình vào SLA mà chưa đo trong topology thực.

### Kiểm tra hai đầu

Phía Linux:

```bash
cat /proc/net/bonding/bond0
ip -d link show dev bond0
ip -s link show dev enp1s0
ip -s link show dev enp2s0
```

Phía switch cần đối chiếu theo giao diện của thiết bị:

- Hai cổng thực sự ở đúng nhóm LACP.
- Partner và aggregator như dự kiến.
- Thành viên có trạng thái chuyển tiếp phù hợp.
- Allowed VLAN/native VLAN và MTU đồng nhất.
- Không có lỗi hoặc trạng thái bị treo do cấu hình không khớp.

Không sửa riêng một đầu thành static aggregation hoặc mode khác để tìm trạng thái “up”. Phải sửa theo thiết kế thống nhất.

## 9. Chọn bridge hay bond khi có hai uplink?

Một nhầm lẫn nguy hiểm là nối hai cổng cùng về một switch vào bridge rồi nghĩ đó là dự phòng tương đương bond.

Bridge xem chúng là các cổng chuyển tiếp lớp 2. Nếu tạo đường vòng, có thể xuất hiện loop và lưu lượng broadcast tăng mạnh. STP là một cơ chế quản lý topology, không biến bridge thành một nhóm LACP.

Bond trình bày cặp NIC như một link logic theo mode. Khi cần vừa dự phòng uplink vừa cung cấp bridge cho VM, cấu trúc thường được thiết kế là:

```text
NIC A ---\
          bond0 ---- br0 ---- các cổng VM
NIC B ---/
```

Hoặc có VLAN ở giữa theo yêu cầu. Việc chọn cấu trúc còn phụ thuộc upstream; không áp dụng một hình mẫu cho mọi hệ thống.

Trước khi thêm một uplink vào bridge, hỏi rõ nó tạo thêm đường lớp 2 nào và có khả năng khép vòng ở đâu. Sơ đồ phải mô tả cả phần switch, không chỉ các interface trong Linux.


## 10. Ca E: Kết hợp bond, hai VLAN và hai bridge

### Dữ kiện của ca kết hợp

Đây là một ca riêng, không ghép các file của ca A–D vào cùng thư mục nguồn.

Host có:

| Thành phần | Ý định |
|---|---|
| `enp1s0`, `enp2s0` | Hai uplink làm thành viên bond |
| `bond0` | Active-backup, cổng ưu tiên `enp1s0` |
| Upstream | Cả hai đường cho VLAN 120 và 220 tagged; không dùng LACP trong ca |
| `vlan120` | VLAN quản trị trên `bond0` |
| `vlan220` | VLAN dữ liệu trên `bond0` |
| `br120` | Bridge quản trị, host có `192.0.2.10/24` |
| `br220` | Bridge dữ liệu, host không có IP ở ca này |
| Default route | Chỉ trên `br120`, qua `192.0.2.1` |
| Guest | Có thể gắn vào bridge tương ứng bằng nền tảng VM |

Sơ đồ:

```text
enp1s0 ---\
          bond0 --- vlan120 --- br120 --- guest quản trị
enp2s0 ---/                      |
          |                 192.0.2.10/24
          |
          +------ vlan220 --- br220 --- guest dữ liệu
                                |
                          không có IP host
```

Hai VLAN được tách vào hai bridge riêng. Không thêm `bond0` trực tiếp vào một bridge chung trong cùng ca, và không nối hai VLAN vào cùng bridge nếu mục tiêu là giữ hai miền lớp 2 riêng.

### YAML hoàn chỉnh của ca E

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
    enp2s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []

  bonds:
    bond0:
      interfaces:
        - enp1s0
        - enp2s0
      parameters:
        mode: active-backup
        primary: enp1s0
        mii-monitor-interval: 100
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []

  vlans:
    vlan120:
      id: 120
      link: bond0
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
    vlan220:
      id: 220
      link: bond0
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []

  bridges:
    br120:
      interfaces:
        - vlan120
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
      nameservers:
        addresses:
          - 192.0.2.53
        search:
          - lab.example
      parameters:
        stp: true

    br220:
      interfaces:
        - vlan220
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
      parameters:
        stp: true
```

Mỗi lớp có nhiệm vụ riêng. `bond0` chỉ kết hợp hai uplink; `vlan120`/`vlan220` kết thúc tag tương ứng; bridge chuyển frame giữa interface VLAN và các cổng guest được gắn sau.

### Vì sao IP không nằm trên vlan120?

Trong ca E, `vlan120` là cổng của bridge `br120`. Điểm lớp 3 của host được đặt lên bridge.

Nếu bỏ bridge và chỉ để host dùng VLAN trực tiếp, IP có thể đặt trên `vlan120` như ca A. Hai cấu trúc đều có mục đích hợp lệ, nhưng không được chép IP lên cả hai để “hỗ trợ cả hai”.

Tương tự, `bond0` không có địa chỉ host trong ca E vì nó không phải điểm lớp 3 cuối của host trên VLAN quản trị.

### br220 không có IP vẫn có tác dụng

`br220` chỉ chuyển lưu lượng dữ liệu cho guest. Host không cần một IP dữ liệu chỉ để bridge thực hiện chuyển tiếp lớp 2.

Guest ở bridge này vẫn cần cấu hình IP hoặc DHCP của chính guest và dịch vụ mạng thích hợp ở VLAN 220. Netplan của host không cấp địa chỉ cho guest chỉ vì `br220` đã được tạo.

Nếu host sau này cần truy cập trực tiếp mạng dữ liệu, đó là một thay đổi yêu cầu riêng. Cần quyết định IP, route và chính sách, không tự thêm một gateway mặc định khác.

### VLAN không tự bảo đảm sự cô lập hoàn chỉnh

Hai bridge khác nhau và hai VLAN khác nhau giúp thể hiện ranh giới mạng của ca. Khả năng cô lập thực tế còn phụ thuộc:

- VLAN upstream được cấp đúng.
- Guest gắn đúng bridge.
- Host không có cấu hình routing/bridge ngoài ý định.
- Chính sách firewall và quyền quản trị đúng.
- Không có một đường nối khác khép hai miền lại.

Không coi VLAN là mã hóa hoặc thay thế mọi kiểm soát truy cập.

### Biến thể LACP phải là một thiết kế riêng

Nếu ca E dùng 802.3ad, phần bond và cấu hình upstream phải được thay đổi đồng bộ theo ca D. Các VLAN phía trên vẫn cần parent logic đã chọn, nhưng chế độ link không được đổi một phía.

Một hướng dẫn Netplan chính thức cũng mô tả mô hình host có bond, VLAN và bridge. Hãy dùng nó để so cấu trúc, đồng thời giữ dữ kiện của ca mình rõ ràng. [Mô hình host với bond và VLAN của Netplan](https://netplan.readthedocs.io/en/stable/multi-nic-vm-host-with-bonds-and-vlans/).

## 11. MTU, tên interface và những chi tiết dễ bỏ sót

### MTU phải được xét theo cả đường đi

Các ví dụ không yêu cầu jumbo frame. Khi một hệ thống thật dùng MTU khác mặc định, cần xét NIC thành viên, bond, interface VLAN, bridge, vNIC guest và thiết bị upstream theo khả năng của từng lớp.

VLAN thêm thông tin ở lớp Ethernet; điều này không có nghĩa mọi hệ thống phải đổi IP MTU thành 1496 hoặc mọi parent phải đặt một giá trị 1504. Khả năng mang frame và cách phần cứng/driver xử lý phải được xác nhận trong môi trường.

Đừng sửa MTU ở một interface để chữa triệu chứng của một đường đi nhiều lớp mà chưa đọc các giá trị còn lại. Một phép ping gói nhỏ thành công không kiểm chứng đầy đủ lưu lượng lớn.

### Tên hợp lệ không tự tạo quan hệ

Tên `bond0.120` gợi ý một VLAN trên bond, nhưng chính `id` và `link` mới tạo ra quan hệ. Tên `br120` không tự khiến nó chỉ nhận VLAN 120.

Bài dùng tên ngắn để dễ đọc. Khi chọn tên thật, kiểm tra giới hạn tên của kernel/backend, tránh va chạm với thiết bị hiện có và giữ nhất quán trong nguồn, inventory cùng cấu hình VM.

### optional không sửa lỗi mạng

Một interface được đánh dấu optional có thể làm thay đổi việc chờ trong boot tùy backend. Nó không tạo carrier, không sửa VLAN mismatch và không làm bond khỏe hơn.

Không gắn `optional: true` vào mọi đối tượng chỉ để boot nhanh khi chưa biết dịch vụ có thực sự phụ thuộc mạng đó hay không.

### Wi-Fi không thay thế Ethernet bridge một cách máy móc

Đưa một interface Wi-Fi ở chế độ client vào bridge có thể không đáp ứng kỳ vọng về chuyển frame cho nhiều MAC guest do giới hạn của chế độ/driver/hạ tầng.

Các ví dụ của bài dùng Ethernet/vNIC phù hợp. Nếu bài toán cần Wi-Fi, phải xác định thiết kế được nền tảng hỗ trợ thay vì thay `enp1s0` bằng `wlp...` rồi coi hai môi trường tương đương.


## 12. Kiểm tra cấu hình trước khi chạm mạng đang chạy

### Kiểm tra phiên bản và tùy chọn

Trên Ubuntu dùng gói hệ thống:

```bash
command -v netplan
dpkg-query -W -f='${Package} ${Version}\n' netplan.io
netplan generate --help
netplan get --help
```

Không mặc định mọi bản LTS có cùng thuộc tính mới nhất. Kiểm tra trợ giúp cục bộ và backend. Một cấu hình viết cho networkd không nên chuyển renderer chỉ để một lệnh hết báo lỗi.

### Sinh trong root lab riêng

Với phiên bản hỗ trợ `--root-dir`, có thể kiểm tra một ca mà không ghi các file backend vào root thật. Các lệnh sau dùng Bash:

```bash
NETPLAN_TOPOLOGY_ROOT="$(mktemp -d /tmp/netplan-topology.XXXXXX)"
printf 'Lab root: %s\n' "$NETPLAN_TOPOLOGY_ROOT"
test -d "$NETPLAN_TOPOLOGY_ROOT"

sudo install -d -o root -g root -m 700 \
  "$NETPLAN_TOPOLOGY_ROOT/etc/netplan"
```

Chỉ tiếp tục nếu thư mục đã tạo thành công. Dùng editor để đặt **đúng một ca hoàn chỉnh** vào:

```bash
sudoedit "$NETPLAN_TOPOLOGY_ROOT/etc/netplan/10-topology.yaml"
```

Sau khi lưu:

```bash
sudo chown root:root \
  "$NETPLAN_TOPOLOGY_ROOT/etc/netplan/10-topology.yaml"
sudo chmod 600 \
  "$NETPLAN_TOPOLOGY_ROOT/etc/netplan/10-topology.yaml"
sudo netplan get --root-dir "$NETPLAN_TOPOLOGY_ROOT"
```

Không chép đồng thời ca A, B, C và E vào các file khác nhau của cùng root lab. Chúng dùng lại tên/IP để giải thích những phương án thay thế.

`--root-dir` là lựa chọn phạm vi đường dẫn, không phải một VM hoặc cơ chế cô lập bảo mật. Bài giả định CLI của gói Ubuntu chạy trong phiên quản trị bình thường.

### Chạy generate và giữ mã thoát

```bash
if sudo netplan --debug generate \
  --root-dir "$NETPLAN_TOPOLOGY_ROOT" \
  >"$NETPLAN_TOPOLOGY_ROOT/generate.log" 2>&1
then
  NETPLAN_GENERATE_RC=0
else
  NETPLAN_GENERATE_RC=$?
fi

printf 'Generate rc=%s\n' "$NETPLAN_GENERATE_RC"
cat "$NETPLAN_TOPOLOGY_ROOT/generate.log"
```

Mã khác `0` cần được điều tra theo file, dòng, khóa và loại lỗi. Mã `0` có warning vẫn cần đánh giá warning.

Trong bối cảnh CLI thông thường, generate sinh cấu hình backend nhưng không thực hiện bước apply. Nó có ghi file sinh và không chứng minh upstream hay kết nối thực tế đúng. [Tài liệu netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

### Đọc cả .netdev và .network

Với networkd:

```bash
sudo find "$NETPLAN_TOPOLOGY_ROOT/run/systemd/network" \
  -maxdepth 1 -type f -print
```

Dùng danh sách thực để mở các file tương ứng. Không cố định rằng một YAML chỉ tạo đúng một file.

| Đối tượng | Điều cần tìm |
|---|---|
| Bond | Thiết bị bond, mode và tham số; cấu hình thành viên vào bond |
| VLAN | Thiết bị VLAN và ID; parent có quan hệ tạo VLAN phù hợp |
| Bridge | Thiết bị bridge; cổng tham gia bridge |
| IP host | Địa chỉ/route/DNS ở đúng đối tượng lớp 3 |
| NIC thấp hơn | Không có DHCP/địa chỉ host ngoài ý định |

Ca E cần được đối chiếu theo chuỗi:

```text
enp1s0/enp2s0
  -> bond0
     -> vlan120 -> br120 -> IP/route quản trị
     -> vlan220 -> br220 -> không có IP host
```

Nếu chỉ thấy `br120.netdev` mà chưa xem quan hệ cổng, bạn mới biết có định nghĩa tạo bridge, chưa biết đường đi của frame đã đúng.

### Root lab không kiểm tra toàn bộ bộ nguồn thật

Ca lab có thể thành công vì chỉ có một file sạch. Bộ nguồn thật còn file cloud-init hoặc cấu hình khác gây DHCP/địa chỉ thừa.

Trước triển khai, phải kiểm tra cây hợp nhất của bộ nguồn thật đã được chuẩn bị. [Tài liệu netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/). Không dùng kết quả root lab để nói mọi file trên máy thật đã qua kiểm tra.

### Generate không phát hiện mọi sai topology

Một VLAN ID hợp lệ nhưng sai số, một parent hợp lệ nhưng nhầm NIC hoặc một default gateway không tồn tại có thể vẫn được biểu đạt thành công.

Bằng chứng cần đủ ba lớp:

1. **Khai báo:** YAML hợp lệ và đúng quan hệ.
2. **Nền tảng:** NIC/vNIC, switch, VLAN và LACP phù hợp.
3. **Runtime:** Cấu trúc, IP/route và dịch vụ sau triển khai đáp ứng yêu cầu.

Không bỏ lớp thứ hai chỉ vì lớp thứ nhất trả mã `0`.

## 13. Chuẩn bị một lần triển khai trong VM hoặc máy lab

Phần này chỉ thực hiện khi đã có môi trường lab được phép thay mạng và kênh console độc lập. Nếu chỉ học cú pháp, có thể dừng sau kiểm tra root lab.

### Ghi trạng thái trước thay đổi

```bash
date --iso-8601=seconds
hostname
ip -br link
ip -br addr
ip -4 route show
ip -6 route show
sudo netplan get
```

Ghi thêm:

| Mục | Điều cần biết |
|---|---|
| Đường quản trị hiện tại | IP và interface/lớp đang phục vụ phiên quản trị |
| Console | Cách mở khi mạng không hoạt động |
| Bộ nguồn | File đang có hiệu lực và chủ sở hữu |
| Backup | Bản sao nguồn cùng quyền/owner cần phục hồi |
| Upstream | Cổng/VLAN/nhóm bond đúng thời điểm chuyển đổi |
| Tiêu chí đạt | Link, IP, route, DNS, guest và dự phòng cần kiểm tra |

Bản backup nên nằm ngoài các thư mục Netplan đang được đọc, hoặc có quy ước không tham gia đầu vào. Một file backup vẫn có đuôi `.yaml` trong thư mục cấu hình có thể tiếp tục được hợp nhất.

Không tự vô hiệu hóa cloud-init hay công cụ quản lý cấu hình. Thay đổi bền vững phải đi qua đúng nguồn quản lý.

### Chuẩn bị việc chuyển IP

Ví dụ đổi từ:

```text
enp1s0 -> 192.0.2.10/24
```

sang:

```text
enp1s0 -> br0 -> 192.0.2.10/24
```

phải giải quyết khai báo cũ trên NIC và thiết lập mới trên bridge trong cùng kế hoạch. Giữ cùng IP ở cả hai vì sợ mất kết nối có thể tạo một trạng thái khó chẩn đoán hơn.

Nếu đổi default route sang bridge mới, phải biết route nào phục vụ kết nối quản trị và cách xác nhận từ một máy bên ngoài. Một terminal local hiện tại không chứng minh máy từ xa vẫn vào được.

### Chọn cách áp dụng có hiểu giới hạn

Sau khi đã chuẩn bị nguồn thật trong lab, kiểm tra lần cuối:

```bash
sudo netplan get
sudo netplan --debug generate
```

Nếu kế hoạch phù hợp với khả năng của phiên bản, có thể dùng:

```bash
sudo netplan try --timeout 180
```

Lệnh try **có áp dụng mạng**, không phải kiểm tra chỉ đọc. Trong thời gian chờ, thực hiện các phép kiểm chứng đã định rồi mới xác nhận.

Bridge/bond và tham số tùy chỉnh có thể có giới hạn rollback. Nếu công cụ báo không hỗ trợ hoàn tác một phần, không dùng tùy chọn ép để bỏ qua rồi coi đã có bảo vệ. Dừng ở console và thực hiện theo kế hoạch thay đổi/khôi phục phù hợp.

Tài liệu Netplan lưu ý các vấn đề quanh thiết bị ảo và yêu cầu xác minh trạng thái thật sau timeout/cancel; STP cũng có thể cần thời gian hội tụ. Không coi timeout là cam kết mọi lớp đã trở về như trước. [Tài liệu netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

### apply cần một quyết định triển khai thực sự

Trong lab có console và kế hoạch rollback mà try không phù hợp, việc dùng `sudo netplan apply` là thao tác triển khai riêng. Đừng tự chạy apply ngay sau một try thất bại chỉ để “cố cho xong”.

Một lần try đã được xác nhận không cần được lặp bằng apply chỉ vì thói quen. Hãy đọc trạng thái và quy trình của môi trường.

### Khi bỏ một thiết bị ảo khỏi YAML

Xóa định nghĩa bridge/bond khỏi nguồn không nên được hiểu là mọi interface ảo cũ chắc chắn biến mất ngay. Tài liệu apply nêu hạn chế trong việc dọn các thiết bị ảo không còn khai báo. [Tài liệu netplan apply](https://netplan.readthedocs.io/en/stable/netplan-apply/).

Nếu thấy đối tượng cũ còn tồn tại, xác định nguồn sở hữu, trạng thái runtime và kế hoạch dọn dẹp. Không xóa hàng loạt mọi bridge/bond để làm danh sách giống sơ đồ mới; đối tượng đó có thể đang phục vụ VM hoặc đường quản trị.

Khôi phục cần tính đến cả nguồn và trạng thái runtime. Sau khi hoàn nguyên, kiểm tra lại thay vì chỉ đọc rằng file đã được copy về.


## 14. Kiểm chứng runtime theo từng tầng

Sau một triển khai lab đã được xác nhận, đừng bắt đầu bằng việc sửa YAML tiếp. Trước hết chụp trạng thái mới và so với sơ đồ.

Các lệnh bên dưới dùng tên của ca E. Với ca khác, thay đúng đối tượng tương ứng.

### Tầng 1: NIC và bond

```bash
ip -br link
ip link show master bond0
ip -d link show dev bond0
cat /proc/net/bonding/bond0
```

Kiểm tra:

- Đúng hai NIC là thành viên.
- Mode đúng active-backup hoặc mode đã thiết kế.
- Có thành viên active/aggregator phù hợp với mode.
- Không còn một NIC bị gắn vào bridge khác ngoài ý định.
- Carrier và lỗi thành viên phù hợp trạng thái đường vật lý.

Một interface tổng hợp UP không thay thế việc đọc trạng thái các thành viên.

### Tầng 2: Parent và VLAN ID

```bash
ip -d link show dev vlan120
ip -d link show dev vlan220
```

Trong ca E, cả hai phải dựa trên `bond0` với ID tương ứng. Nếu `vlan120` thực tế có parent `enp1s0`, lưu lượng có thể không đi theo đường dự phòng của bond như thiết kế.

Thấy tên VLAN đúng không đủ. Hãy đọc loại, ID và parent.

### Tầng 3: Bridge và cổng thành viên

```bash
ip link show master br120
ip link show master br220
bridge link show
bridge fdb show br br120
bridge fdb show br br220
```

Ca E mong `vlan120` ở `br120` và `vlan220` ở `br220`. Tap guest xuất hiện theo vòng đời guest và nền tảng VM.

Không lấy việc tap chưa xuất hiện khi guest chưa chạy làm lỗi Netplan. Ngược lại, tap có mặt nhưng gắn nhầm bridge là lỗi đường kết nối cần giải quyết ở lớp sở hữu nó.

### bridge vlan show không thay cho ip -d link của VLAN subinterface

```bash
bridge vlan show
```

Lệnh này đọc thông tin VLAN filtering của bridge/cổng theo cơ chế bridge. Mô hình trong bài dùng các interface VLAN riêng làm cổng bridge, không yêu cầu bảng đó phải hiển thị mọi ID đúng như tên `vlan120`/`vlan220`.

Nếu bảng không có con số bạn kỳ vọng, trước hết hỏi mình đang dùng mô hình nào. Không tự thêm PVID hoặc bật filtering trên runtime để làm output trông giống một hướng dẫn khác.

### Tầng 4: IP, route và DNS của host

```bash
ip -br addr
ip -4 route show
ip route get 192.0.2.20
networkctl --no-pager status br120
```

`192.0.2.20` là máy quản trị minh họa trong mạng lab. Trong một môi trường thật, dùng đích quản trị đã biết và được phép kiểm tra.

Ca E cần thấy IP host trên `br120`, route quản trị qua lớp đó và không có địa chỉ host thừa ở `vlan120` hoặc `bond0`.

`networkctl status` cho góc nhìn của systemd-networkd, gồm trạng thái và thông tin link. Nó không phải một phép kiểm tra ứng dụng từ xa. [Tài liệu networkctl](https://www.freedesktop.org/software/systemd/man/latest/networkctl.html).

Nếu dùng systemd-resolved, có thể đọc:

```bash
resolvectl status br120
```

Lệnh status hiển thị thiết lập DNS hiện có theo link. [Tài liệu resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html). Chỉ dùng khi hệ thống thực sự có thành phần đó. Không khởi động hoặc thay bộ resolver chỉ vì một lệnh đọc không phù hợp môi trường.

### Tầng 5: Kết nối và dịch vụ

Trong lab có gateway trả lời ICMP, có thể kiểm tra có mục tiêu:

```bash
ping -c 3 -I br120 192.0.2.1
```

Sau đó kiểm tra dịch vụ được yêu cầu từ đúng phía, như phiên quản trị mới từ máy ngoài hoặc truy cập dịch vụ của guest. Không chỉ giữ một phiên SSH cũ rồi coi toàn bộ đường mới đã đúng.

Ping không thành công chưa tự phân biệt được gateway chặn ICMP, sai VLAN hay lỗi route. Ping thành công cũng chưa chứng minh DNS, dịch vụ guest và failover đều đạt.

Ghi tên phép kiểm tra và kết quả cụ thể. “Mạng tốt” là một kết luận quá rộng nếu bạn mới thử một gói ICMP.

### Đọc log khi cấu trúc hoặc trạng thái không đúng

Với networkd:

```bash
journalctl -b -u systemd-networkd --no-pager -n 160
```

Đối chiếu thời điểm triển khai, tên đối tượng và thông báo. Đọc log trước khi restart dịch vụ; restart vừa có thể thay đổi trạng thái vừa không chữa được cấu hình switch sai.

Nếu một đối tượng do NetworkManager hoặc công cụ khác quản lý, đọc đúng backend thay vì mặc định mọi lỗi đều nằm trong networkd.

## 15. Kiểm thử dự phòng có kiểm soát

### Xác định điều muốn chứng minh

Với active-backup, bài kiểm thử tối thiểu có thể nhắm tới:

1. Cổng active ban đầu đúng như dự kiến.
2. Khi một thành viên bị mất link theo lỗi lab đã chọn, bond chọn đường còn lại.
3. Địa chỉ của host vẫn ở đúng interface lớp trên.
4. Lưu lượng/ứng dụng được chọn tiếp tục hoặc khôi phục trong giới hạn chấp nhận.
5. Khi đường ban đầu trở lại, hành vi reselect phù hợp chính sách.

Không đo mỗi việc `bond0` còn tồn tại. Một thiết bị logic có thể vẫn hiện nhưng không chuyển được lưu lượng.

### Chuẩn bị phép thử

Chỉ thử trong lab có console và được phép tác động đường mạng. Chọn một phương pháp lỗi có kiểm soát, như ngắt một vNIC lab bằng giao diện hypervisor hoặc ngắt một cổng lab đã được xác định.

Trước khi thử, ghi:

| Mục | Dữ liệu |
|---|---|
| Thành viên active | Từ trạng thái bond |
| Đích và dịch vụ kiểm tra | Một đích có ý nghĩa với yêu cầu |
| Thời điểm bắt đầu | Cùng chuẩn thời gian để đối chiếu |
| Lỗi được tạo | Chính xác cổng/đường nào |
| Điều kiện dừng | Mất console, ảnh hưởng ngoài lab hoặc không còn đường dự phòng |
| Cách phục hồi | Trả trạng thái đúng cho chính đường đã tác động |

Không tác động đồng thời cả hai cổng và không dùng sự cố sản xuất làm bài thực hành.

### Quan sát cả bond và dịch vụ

Trong lúc thử, đọc lại trạng thái bond, link và kết quả kết nối. Ghi thời gian mất/phục hồi theo phép đo thực tế, không lấy `mii-monitor-interval` làm kết quả.

Sau khi phục hồi thành viên, kiểm tra trạng thái ổn định và chính sách chọn lại cổng. Đừng mặc định mọi hệ thống phải lập tức quay về cổng cũ nếu cấu hình reselect khác.

### Một phép thử mất cáp không kiểm tra mọi lỗi

MII monitoring có thể phát hiện mất carrier ở thành viên nhưng không trực tiếp thấy một lỗi xa hơn vẫn giữ carrier. Vì vậy báo cáo phải ghi loại lỗi đã thử.

Không viết “chịu được lỗi switch và mọi đường mạng” nếu mới ngắt một vNIC. Giới hạn phép thử chính là giới hạn kết luận.

## 16. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Điều chưa nên làm |
|---|---|---|
| Generate báo ID chưa định nghĩa | `interfaces`/`link` có trỏ đúng ID không | Tự đổi tên runtime |
| VLAN tồn tại nhưng không tới gateway | ID/parent, allowed VLAN, chỗ kết thúc tag | Đổi VLAN ID ngẫu nhiên |
| Bridge có IP nhưng guest không đi được | Tap đúng bridge, IP guest, MAC policy upstream | Thêm IP host lên tap |
| Host mất IP sau khi thêm bridge | IP/DHCP đã chuyển lên bridge chưa; cây hợp nhất | Bật DHCP trên mọi tầng |
| Bond có hai link UP nhưng không chuyển đúng | Mode, active/aggregator, partner upstream | Coi UP là LACP đạt |
| Failover link được nhưng ứng dụng vẫn lỗi | Route, ARP/neighbor, đường xa hơn và dịch vụ | Cam kết monitor sai chỉ từ một triệu chứng |
| Cấu hình đã bỏ mà bridge cũ còn | Runtime và chủ sở hữu thiết bị ảo | Xóa mọi interface ảo |
| Nhiều default route ngoài ý định | Các file hợp nhất, DHCP và route từng lớp | Thêm metric ngẫu nhiên |
| Gói nhỏ đi được, lưu lượng lớn lỗi | MTU và toàn bộ đường đi | Ép jumbo frame một phía |
| Một NIC xuất hiện ở master sai | Nguồn quản lý và quan hệ runtime | Chữa bằng lệnh tạm rồi bỏ qua nguồn |

### Đi từ lớp thấp lên lớp cao

Khi không có kết nối ở `br120`, thứ tự hợp lý là:

```text
NIC/carrier
  -> bond/mode/thành viên
  -> VLAN/parent/tag upstream
  -> bridge/cổng/trạng thái
  -> IP/route/neighbor
  -> DNS và dịch vụ
```

Nếu thiếu lớp thấp hơn, sửa DNS không thể tạo carrier hoặc sửa VLAN mismatch.

Ngược lại, nếu mọi lớp chuyển tiếp và IP đúng nhưng chỉ một tên miền không phân giải, không cần dựng lại bond từ đầu. Dùng bằng chứng để chọn tầng cần chẩn đoán.


## 17. Bài tập tự làm

Các tình huống độc lập; không cộng dồn dữ kiện và không áp dụng các đoạn phân tích lên máy đang dùng.

### Tình huống 1: Đặt IP ở đâu?

Sơ đồ dự kiến:

```text
enp1s0/enp2s0 -> bond0 -> vlan120 -> br120 -> guest
                                         |
                                    IP host
```

Một bản nháp đặt `192.0.2.10/24` trên cả `bond0`, `vlan120` và `br120` vì người viết muốn host truy cập được ở mọi tầng.

**Yêu cầu:** Chọn vị trí IP cho đúng sơ đồ và giải thích nhiệm vụ của các tầng còn lại.

### Tình huống 2: Tag kết thúc ở đâu?

Hypervisor đã gán vNIC guest vào port group VLAN 120 và cung cấp mạng đó cho guest dưới dạng untagged. Người vận hành guest thêm `vlan120` trên vNIC để “đồng bộ số VLAN”.

**Yêu cầu:** Dữ kiện nào còn cần xác minh trước khi sửa? Vì sao số VLAN trong port group không tự buộc guest tạo cùng VLAN subinterface?

### Tình huống 3: Hai link UP trong LACP

Linux có bond `802.3ad` với hai NIC. Cả hai NIC báo carrier UP. Phía switch chưa được xác nhận cấu hình aggregation.

**Yêu cầu:** Có đủ bằng chứng nhóm LACP đạt không? Nêu các nguồn kiểm tra và vì sao không nên đổi mode ngẫu nhiên.

### Tình huống 4: Bridge dùng hai uplink

Một host thêm `enp1s0` và `enp2s0` trực tiếp vào `br0`, cả hai về cùng miền mạng của switch. Người viết gọi đó là bond dự phòng.

**Yêu cầu:** Chỉ ra sự nhầm lẫn và nguy cơ topology. Nếu yêu cầu là bond làm uplink cho VM, sơ đồ cần biểu đạt những lớp nào?

### Tình huống 5: File mới vẫn để DHCP cũ

Một file cũ bật DHCP trên `enp1s0`. File mới tạo `br0` với IP tĩnh và dùng `enp1s0` làm cổng. Người viết chỉ đọc file mới và cho rằng IP đã được di chuyển hoàn tất.

**Yêu cầu:** Cần xem dữ liệu nào để biết khai báo thực sự? Vì sao tạo bridge chưa đủ xóa hành vi cũ trên cổng?

### Tình huống 6: br220 không có IP

Trong ca E, `br220` đã có `vlan220` làm cổng, guest gắn đúng bridge. Người học thấy host không có IPv4 ở `br220` và định bật DHCP cho host để bridge chuyển được frame.

**Yêu cầu:** Việc không có IP host có tự là lỗi không? Ai cần cấu hình IP khi guest cần kết nối lớp 3?

### Tình huống 7: Monitor 100

Bond active-backup dùng `mii-monitor-interval: 100`. Một báo cáo ghi “mọi dịch vụ sẽ khôi phục trong 100 giây, kể cả lỗi đường Internet phía sau switch”.

**Yêu cầu:** Sửa hai ngộ nhận về đơn vị và phạm vi giám sát. Cần đo gì để báo cáo failover?

### Tình huống 8: Một TCP stream không tăng gấp đôi

Hai cổng 1 Gb/s trong nhóm LACP đã được xác nhận đúng. Một TCP stream đạt gần giới hạn một cổng, không đạt 2 Gb/s.

**Yêu cầu:** Kết quả này có tự chứng minh cấu hình sai không? Cần phân biệt tổng tải nhiều luồng và tốc độ một luồng thế nào?

### Tình huống 9: try hết thời gian

Một lần `netplan try` liên quan bridge/bond hết timeout. Người thực hiện đóng console vì nghĩ mọi thay đổi chắc chắn đã hoàn tác.

**Yêu cầu:** Cần xác minh thêm điều gì và vì sao không thể coi timeout là nghiệm thu rollback?

### Tình huống 10: VLAN sai parent

Trong ca kết hợp, nguồn mong `vlan120` trên `bond0`. Runtime cho thấy VLAN 120 thực tế trên `enp1s0`. Đường chính chạy được, nhưng khi đường đó hỏng, quản trị mất.

**Yêu cầu:** Vì sao tạo bond đúng vẫn chưa đủ? Cần nối dữ kiện nào từ sơ đồ, nguồn, output và runtime?

## 18. Tự đối chiếu lời giải

### Lời giải 1

IP host thuộc `br120` theo sơ đồ. `vlan120` là cổng của bridge, `bond0` kết hợp uplink, hai NIC là thành viên bond.

Không sao chép cùng IP lên mọi tầng. Nếu yêu cầu thay đổi để host dùng VLAN trực tiếp mà không bridge, cần một sơ đồ khác rồi chuyển cấu hình lớp 3 theo thiết kế mới.

### Lời giải 2

Cần xác nhận đúng chế độ của port group/vNIC: tag có được chuyển tới guest hay đã được kết thúc ở hypervisor, và có cho phép trunk không.

Một mạng VLAN được trình bày untagged cho guest có thể dùng interface Ethernet trực tiếp ở guest. Tạo thêm VLAN trong guest có thể làm frame bị gắn tag ngoài ý định. Không đổi cấu hình một phía trước khi biết ranh giới tagging.

### Lời giải 3

Chưa đủ. Carrier UP chỉ xác nhận một trạng thái link; cần đọc bond/aggregator/partner và đối chiếu nhóm LACP phía switch.

Giữ mode theo thiết kế và xử lý sai khác hai đầu. Đổi ngẫu nhiên sang active-backup hoặc static aggregation có thể che một phần triệu chứng nhưng tạo một hệ thống khác yêu cầu.

### Lời giải 4

Bridge và bond có mục đích khác nhau. Hai uplink trong bridge có thể tạo đường vòng lớp 2; STP và chính sách upstream phải được xem xét, không được gọi đó là LACP hoặc bond.

Với yêu cầu bond làm uplink cho VM, cấu trúc cần thể hiện NIC A/B → bond → bridge, hoặc NIC A/B → bond → VLAN → bridge nếu có mạng tagged. Các cổng thành viên không đồng thời được thêm trực tiếp vào bridge phía trên.

### Lời giải 5

Cần đọc cây hợp nhất bằng `netplan get` và kiểm tra bộ nguồn đang được quản lý, sau đó xem output/runtime đúng phạm vi. Một file mới không tự xóa mọi khóa được khai báo trong file cũ.

Kế hoạch di chuyển phải giải quyết DHCP/IP/route cũ trên NIC và cấu hình lớp 3 mới trên bridge. Không chỉ kiểm tra rằng tên `br0` đã xuất hiện.

### Lời giải 6

Không tự là lỗi. Bridge có thể chuyển frame mà host không có IP trên mạng đó; đây chính là ý định ca E cho mạng dữ liệu.

Guest cần IP/DHCP, prefix và route của chính guest theo mạng VLAN 220. Nếu có DHCP server, dịch vụ đó nằm ở một thành phần được thiết kế riêng, không tự được bridge tạo ra.

### Lời giải 7

Giá trị không có hậu tố của thuộc tính trong bài được hiểu là mili giây, nên `100` không phải 100 giây.

MII monitor quan sát link/carrier thành viên, không đảm bảo phát hiện mọi lỗi xa hơn. Cần đo thay đổi active member, mất/phục hồi lưu lượng và kết quả ứng dụng dưới một loại lỗi lab được ghi rõ.

### Lời giải 8

Không tự chứng minh sai. Việc phân phối theo luồng/hash thường giữ một cuộc trao đổi trên một đường, trong khi nhiều luồng có thể được phân phối khác nhau.

Bài đo tổng tải cần nhiều luồng/đích phù hợp và kiểm tra cả hai chiều. Không viết cam kết “hai cổng là mọi kết nối đều gấp đôi”.

### Lời giải 9

Cần xem nguồn trên đĩa, cấu trúc runtime, địa chỉ/route và khả năng quản trị/dịch vụ thực tế. Đặc biệt xem các thiết bị ảo và thay đổi nào phiên bản try không hoàn tác được.

Timeout là sự kiện của công cụ, chưa phải bằng chứng mọi lớp trở về trạng thái cũ. Giữ console cho tới khi đã xác nhận hoặc thực hiện kế hoạch khôi phục.

### Lời giải 10

VLAN đang bỏ qua lớp bond ở parent thực tế, nên nó có thể phụ thuộc riêng `enp1s0` dù bond tồn tại đúng.

Đối chiếu sơ đồ, `link` trong cây hợp nhất, quan hệ được sinh cho backend và `ip -d link` ở runtime. Không chỉ đọc file bond hoặc trạng thái UP để kết luận toàn bộ chuỗi đã đúng.

## 19. Bài thực hành hoàn chỉnh và mẫu biên bản

### Sản phẩm cần có

Chọn một ca phù hợp lab và hoàn thành:

1. Sơ đồ có cả Linux và upstream.
2. Bảng IP/route/DNS và chủ sở hữu lớp 3.
3. Bộ YAML nguồn của đúng ca.
4. Phiên bản công cụ và renderer.
5. Kết quả đọc cây hợp nhất.
6. Log/mã thoát generate và các file backend đã đối chiếu.
7. Nếu có triển khai: ảnh chụp trạng thái từng tầng cùng kết quả dịch vụ.
8. Nếu có thử dự phòng: lỗi được tạo, đường bị tác động, kết quả và trạng thái phục hồi.

Nếu chỉ hoàn thành root lab, ghi rõ chưa triển khai. Nếu không có switch/hypervisor phù hợp, không bịa kết quả runtime hoặc failover.

### Mẫu biên bản

```text
Host/VM:
Thời điểm:
Ca thực hành:
Phiên bản Netplan / renderer:

Sơ đồ:
- NIC/vNIC và vai trò:
- Bond mode / thành viên:
- VLAN ID / parent:
- Bridge / cổng thành viên:
- Nơi đặt IP host:
- Tap/guest do hệ thống nào quản lý:

Upstream:
- Tagged/untagged:
- Allowed VLAN/native VLAN:
- LACP có dùng hay không:
- Partner/nhóm liên kết:
- Chính sách MAC/BPDU và MTU cần thiết:

Nguồn:
- File và chủ sở hữu:
- Điểm khác so với trạng thái cũ:
- Cây hợp nhất đã đối chiếu:

Kiểm tra trước triển khai:
- Root lab hoặc root thật:
- Lệnh generate / mã thoát:
- Warning/error:
- File backend và quan hệ đã xác nhận:

Triển khai (nếu có):
- Console và phương án khôi phục:
- Cách áp dụng:
- Link/bond:
- VLAN/bridge:
- IP/route/DNS:
- Guest và dịch vụ:

Thử dự phòng (nếu có):
- Loại lỗi:
- Thành viên bị tác động:
- Active/aggregator trước và sau:
- Kết quả dịch vụ và thời gian đo:
- Trạng thái sau phục hồi:

Kết luận:
- Đã xác nhận:
- Chưa xác nhận:
- Điều kiện cần kiểm tra lại:
```

Cấu hình có thể kiểm tra được bắt đầu từ một sơ đồ rõ: mỗi interface có vai trò, mỗi IP có một nơi đặt phù hợp, mỗi VLAN có parent và upstream tương ứng, mỗi bond có mode cùng cách giám sát được hiểu đúng. YAML, file sinh và runtime cần cùng mô tả cấu trúc đó.
