# Nhận diện interface, địa chỉ và route bằng bộ lệnh ip

Khi một máy Ubuntu không truy cập được dịch vụ, câu hỏi đầu tiên chưa phải là “đổi DNS nào” hay “thêm default route ra sao”. Trước hết cần xác định máy đang có interface nào, địa chỉ nào được gắn trên từng interface và kernel dự kiến gửi lưu lượng qua đường nào.

Bài này dùng các thao tác quan sát của bộ lệnh `ip` thuộc iproute2. Bạn sẽ đọc trạng thái link, IPv4/IPv6, prefix, bảng route và kết quả tra một đích cụ thể. Kết quả cần đạt là một bản mô tả mạng có bằng chứng, đủ để tiếp tục chẩn đoán hoặc chuẩn bị cấu hình Ubuntu bằng công cụ quản lý phù hợp.

Các lệnh thực hành chính chỉ đọc trạng thái. Không cần hạ interface, thêm/xóa địa chỉ, xóa route hay áp dụng Netplan để học cách nhận diện.

## 1. Ba lớp thông tin phải tách riêng

| Lớp quan sát | Câu hỏi | Lệnh chính |
| --- | --- | --- |
| Link/interface | Thiết bị hoặc interface nào đang tồn tại, trạng thái ra sao? | `ip link show` |
| Address | IPv4/IPv6 nào đang gắn với interface, prefix và scope là gì? | `ip address show` |
| Route | Lưu lượng tới một prefix hoặc đích sẽ được xử lý theo đường nào? | `ip route show`, `ip route get` |

Một interface có thể tồn tại nhưng chưa có địa chỉ IP. Một interface có địa chỉ vẫn có thể thiếu route phù hợp. Một route có trong kernel vẫn chưa chứng minh gateway, dịch vụ đích hay đường đi ngược hoạt động.

Mô hình để đọc:

```text
Interface tồn tại?
       |
       v
Trạng thái quản trị và trạng thái hoạt động?
       |
       v
Địa chỉ đúng họ IP, prefix, scope và vòng đời?
       |
       v
Đích cụ thể khớp route nào?
       |
       v
Interface ra, next hop, nguồn dự kiến?
       |
       v
Cần bằng chứng kết nối nào ở bước chẩn đoán tiếp?
```

Không được bỏ qua họ địa chỉ. IPv4 có default route không đồng nghĩa IPv6 cũng có đường mặc định, và ngược lại.

## 2. Cú pháp và một phiên quan sát ban đầu

### 2.1. Đọc cú pháp theo thành phần

```text
ip [tùy chọn chung] đối-tượng thao-tác [bộ lọc]
```

Ví dụ:

```bash
ip -4 address show dev enp1s0
```

- `-4`: chọn IPv4.
- `address`: đối tượng địa chỉ.
- `show`: xem trạng thái.
- `dev enp1s0`: chỉ xem interface có tên đó.

Các tùy chọn thường dùng là `-4`, `-6`, `-br` để rút gọn, `-d` để thêm chi tiết, `-s` để xem thống kê và `-j` để xuất JSON. [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html).

Lệnh có thể được viết tắt như `ip a` hoặc `ip r`. Khi học và viết báo cáo, dạng đầy đủ giúp nhìn rõ đối tượng cùng thao tác, nhất là để phân biệt `show` với những thao tác thay đổi.

### 2.2. Ghi thời điểm và phiên bản

Trong terminal Ubuntu:

```bash
date -Is
ip -Version
uname -r
```

Ghi thêm bạn đang quan sát host, máy ảo hay container. Các interface và bảng route thuộc network namespace đang chạy lệnh; đầu ra trong container không phải bản liệt kê đầy đủ mạng của host.

Những đầu ra trong bài là dữ liệu giả định. Các khối IPv4 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và prefix IPv6 `2001:db8::/32` được dùng cho tài liệu, không phải đích Internet để thử kết nối. [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html), [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html).

### 2.3. Bộ lệnh nền

```bash
ip -br link show
ip -br address show
ip -4 route show table main
ip -6 route show table main
```

Phần lớn thao tác đọc này không cần `sudo` trong namespace hiện tại. Nếu môi trường hạn chế quyền hoặc không có giao diện cần xem, ghi giới hạn đó; không tự suy đầu ra thiếu thành “host không có mạng”.

Không dùng `ip ... flush`, `delete`, `replace` hay `link set ... down` trong phiên nhận diện. Chúng thay đổi trạng thái và có thể cắt kết nối SSH.

## 3. Nhận diện interface bằng ip link

### 3.1. Bắt đầu bằng dạng rút gọn

```bash
ip -br link show
```

Ví dụ:

```text
lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
enp1s0           UP             02:00:00:00:01:20 <BROADCAST,MULTICAST,UP,LOWER_UP>
wlp2s0           UP             02:00:00:00:02:30 <BROADCAST,MULTICAST,UP,LOWER_UP>
docker0          DOWN           02:00:00:00:03:01 <NO-CARRIER,BROADCAST,MULTICAST,UP>
```

Ba phần nên đọc riêng:

1. Tên interface.
2. Trạng thái hoạt động được hiển thị.
3. Địa chỉ link và các cờ.

`lo` là loopback. Các tên như `enp1s0`, `ens3`, `wlp2s0`, `eth0`, `br0` hoặc `tun0` phụ thuộc môi trường. Không lấy tên từ ví dụ rồi coi đó là interface thật trên máy bạn.

Tên theo sơ đồ đặt tên dự đoán được có thể dựa trên thuộc tính phần cứng và phiên bản chính sách. Tên vẫn có thể được tùy chỉnh; nó là đầu mối nhận diện, không đủ để kết luận đường cáp hoặc vai trò dịch vụ. [systemd: network naming scheme](https://www.freedesktop.org/software/systemd/man/latest/systemd.net-naming-scheme.html).

### 3.2. UP trong cờ và state UP không cùng một câu hỏi

`UP` trong nhóm cờ cho biết interface được bật về mặt quản trị. `LOWER_UP` phản ánh tín hiệu lớp dưới từ driver. Trạng thái hoạt động còn có thể là `DOWN`, `DORMANT`, `LOWERLAYERDOWN` hoặc `UNKNOWN`. [Kernel: operational states](https://docs.kernel.org/networking/operstates.html).

Trong ví dụ:

- `enp1s0` có admin UP và LOWER_UP; có cơ sở tiếp tục kiểm tra lớp IP.
- `docker0` có cờ UP nhưng state DOWN và NO-CARRIER; không được đọc cờ UP thành “mọi lớp đều hoạt động”.
- `lo` có state UNKNOWN nhưng vẫn là loopback hoạt động bình thường trong nhiều môi trường.

`UNKNOWN` không có nghĩa chắc chắn hỏng. `LOWER_UP` cũng không chứng minh đã nhận IP, có default route, phân giải DNS hoặc truy cập được dịch vụ.

### 3.3. Xem chi tiết một interface đã chọn

```bash
ip link show dev enp1s0
ip -d link show dev enp1s0
```

Ví dụ rút trích:

```text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000
    link/ether 02:00:00:00:01:20 brd ff:ff:ff:ff:ff:ff
```

| Thành phần | Cách dùng để nhận diện |
| --- | --- |
| `2:` | Chỉ số interface trong phạm vi đang quan sát; không phải số cổng switch |
| `enp1s0` | Tên dùng trong bộ lọc `dev` |
| `mtu 1500` | MTU cấu hình của interface; chưa kiểm tra được MTU toàn đường đi |
| `link/ether` | Kiểu link được hiển thị |
| Địa chỉ sau `link/ether` | Địa chỉ lớp link hiện hành, không phải địa chỉ IPv4 |
| `qdisc`, `qlen` | Thông tin hàng đợi; chưa cần chỉnh để xác định IP/route |

Các thông tin link và loại thiết bị được tra cứu bằng `ip link show`, có thể mở rộng qua chế độ chi tiết. [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html).

Chỉ số interface không nên được dùng như định danh bền vững xuyên mọi lần tạo lại hoặc khởi động. Khi báo cáo, giữ tên, kiểu, địa chỉ link và phạm vi thời gian.

## 4. Nhận ra interface ảo và quan hệ master

Một máy chủ có thể có bridge, bond, VLAN, veth, tunnel hoặc interface của container bên cạnh card vật lý.

Ví dụ giả định:

```text
br-app           UP
veth7a1@if9       UP
enp3s0           UP
```

Xem chi tiết:

```bash
ip -d link show
```

Nếu có dòng `master br-app`, interface đó đang thuộc một master tương ứng. Với bridge, địa chỉ IP của host thường được đặt trên bridge thay vì trên từng cổng thành viên; cổng thành viên không có IPv4 chưa đủ để nói máy bị thiếu địa chỉ.

Với tên hiển thị như `veth7a1@if9`, phần sau `@` là thông tin quan hệ link trong cách trình bày của công cụ; với veth nó thường giúp nhận diện đầu bên kia. Không coi `if9` là tên interface vật lý trên host, cũng không suy rằng đầu peer nhất định hiện trong namespace này.

Để đọc interface của ví dụ:

```bash
ip -d link show dev veth7a1
```

Dùng tên interface thực tế mà bạn đã xác nhận. Nếu thấy loại `vlan`, `bridge`, `veth` hoặc `vrf` trong chi tiết, giữ thông tin đó cho bước giải thích route.

Đặc biệt:

- Interface của VPN có thể mang route dù không giống Ethernet.
- Loopback có địa chỉ của chính máy, không phải cổng ra mạng ngoài.
- Một bridge không có cổng đang hoạt động có thể báo DOWN mà card khác vẫn dùng mạng bình thường.
- Trong container, `eth0` thường là đầu ảo; tên đó không chứng minh là card vật lý.

Không xóa interface “trông lạ” khi mới nhận diện. Nó có thể là thành phần của ứng dụng đang chạy.

## 5. Đọc IPv4 bằng ip address

### 5.1. Tổng quan rồi lọc đúng interface

```bash
ip -br -4 address show
ip -4 address show dev enp1s0
```

Ví dụ:

```text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    inet 192.0.2.20/24 brd 192.0.2.255 scope global dynamic enp1s0
       valid_lft 3600sec preferred_lft 3600sec
```

Đọc:

| Trường | Ý nghĩa trong ví dụ |
| --- | --- |
| `inet` | Địa chỉ IPv4 |
| `192.0.2.20` | Địa chỉ gắn trên interface |
| `/24` | Độ dài prefix |
| `brd 192.0.2.255` | Địa chỉ broadcast được báo cáo |
| `scope global` | Scope của địa chỉ theo Linux; chưa chứng minh truy cập Internet |
| `dynamic` | Cờ liên quan cách cấp địa chỉ/vòng đời; không phải tên DHCP server |
| `valid_lft`, `preferred_lft` | Các thời hạn được kernel báo cáo |

Một interface có thể có nhiều địa chỉ cùng họ IP. Cần giữ đủ địa chỉ liên quan, không chỉ lấy dòng `inet` đầu tiên. [ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html).

### 5.2. Địa chỉ không phải prefix mạng

Với `192.0.2.20/24` trong mạng broadcast IPv4 thông thường:

```text
Địa chỉ host:       192.0.2.20
Prefix mạng:        192.0.2.0/24
Subnet mask:        255.255.255.0
Broadcast:          192.0.2.255
```

Không đọc `/24` thành số lượng host đang kết nối. Prefix cho biết cách chia phần mạng và phần host.

Một phép so sánh cơ bản:

```text
192.0.2.20/24
192.0.2.99/24
```

cùng thuộc prefix `192.0.2.0/24`. Nhưng không kết luận hai máy chắc chắn liên lạc được: VLAN, bridge, link, neighbour, firewall và thiết bị phía ngoài vẫn có thể ảnh hưởng.

### 5.3. Ví dụ /26: cùng ba octet đầu vẫn có thể khác mạng

Tình huống độc lập:

```text
Địa chỉ máy: 192.0.2.130/26
Mask:         255.255.255.192
```

Một block `/26` có 64 địa chỉ. Các ranh giới octet cuối là 0, 64, 128 và 192. Vì 130 nằm trong block 128–191:

```text
Prefix mạng:       192.0.2.128/26
Broadcast:         192.0.2.191
Dải host thông thường: 192.0.2.129–192.0.2.190
```

Đích `192.0.2.200` nằm ngoài prefix đó dù có cùng phần `192.0.2`. Không dùng cách so ba octet đầu thay cho CIDR.

Phép tính host thông thường ở ví dụ này không được áp dụng máy móc cho `/31`, `/32` hoặc link point-to-point; các trường hợp đó có cách sử dụng riêng.

### 5.4. Không có IPv4 chưa đồng nghĩa không có mạng

Nếu `ip -4 address show dev ...` không có dòng `inet`, kiểm tra:

- Interface có vai trò lớp 2, chẳng hạn cổng của bridge hay không.
- Địa chỉ có được đặt trên master hay interface khác.
- Hệ thống có đang dùng IPv6.
- Bạn đang ở đúng namespace và đúng thời điểm chưa.
- Quá trình cấp địa chỉ có đang diễn ra hoặc bị lỗi.

Không tự gắn một IPv4 của mạng mẫu vào interface để “thử”. Bài này cần nhận diện trạng thái thực tế, chưa thay cấu hình.

## 6. Đọc IPv6 mà không bỏ qua scope và vòng đời

```bash
ip -br -6 address show
ip -6 address show dev enp1s0
```

Ví dụ giả định:

```text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP
    inet6 2001:db8:10::20/64 scope global dynamic
       valid_lft 7200sec preferred_lft 3600sec
    inet6 fe80::20/64 scope link
       valid_lft forever preferred_lft forever
```

Ở đây có hai địa chỉ với hai phạm vi khác nhau:

- `2001:db8:10::20/64` dùng trong ví dụ tài liệu với scope global.
- `fe80::20/64` là địa chỉ link-local, gắn với một link cụ thể.

Scope global trong đầu ra Linux không phải lời xác nhận địa chỉ được định tuyến công khai. Chẳng hạn một địa chỉ ULA cũng có thể được hiển thị scope global; dải địa chỉ, chính sách và route thực tế vẫn cần được xét.

### 6.1. Một interface có nhiều IPv6 là điều bình thường

Có thể gặp địa chỉ ổn định, temporary hoặc các địa chỉ phục vụ nhiều prefix. Đừng chọn một địa chỉ ngẫu nhiên rồi gọi đó là “IPv6 duy nhất của máy”.

Các cờ cần chú ý:

| Cờ hoặc trạng thái | Điều cần ghi nhận |
| --- | --- |
| `tentative` | Địa chỉ còn trong quá trình kiểm tra trùng lặp; chưa coi là nguồn bình thường đã sẵn sàng |
| `dadfailed` | Có vấn đề trong kiểm tra trùng địa chỉ; cần điều tra |
| `deprecated` | Không còn được ưu tiên cho kết nối mới theo cơ chế lựa chọn nguồn |
| `temporary` | Địa chỉ tạm theo chính sách của hệ thống |
| `noprefixroute` | Không giả định chỉ từ địa chỉ rằng luôn có route prefix tự sinh |

Lệnh xem chi tiết địa chỉ và vòng đời giúp tránh chỉ nhìn một chuỗi IPv6 mà bỏ qua trạng thái của nó. [ip-address: flags và lifetime](https://man7.org/linux/man-pages/man8/ip-address.8.html).

`preferred_lft` và `valid_lft` có vai trò khác nhau. Một địa chỉ hết thời gian được ưu tiên có thể vẫn còn hợp lệ trong một giai đoạn; không gọi hai trường là cùng một “thời gian còn sống”.

### 6.2. Link-local cần ngữ cảnh interface

Một địa chỉ như `fe80::1` có thể xuất hiện trên nhiều link khác nhau. Vì vậy chỉ ghi “gateway fe80::1” là chưa đủ; phải giữ cả interface.

Ví dụ thông tin cần ghi:

```text
gateway IPv6: fe80::1
interface:   enp1s0
```

Điều này đặc biệt quan trọng khi máy có Ethernet, Wi-Fi, bridge và VPN cùng lúc. Không suy từ một địa chỉ link-local rằng nó nằm trên mọi interface của máy.

Có địa chỉ link-local không đồng nghĩa có route IPv6 ra ngoài link. Cần bước route riêng.

## 7. Đọc bảng route IPv4

### 7.1. Bảng chính cho biết những đường nào?

```bash
ip -4 route show table main
```

Bộ dữ liệu giả định dùng xuyên phần 7–9:

```text
default via 192.0.2.1 dev enp1s0 proto dhcp src 192.0.2.20 metric 100
default via 198.51.100.1 dev wlp2s0 proto dhcp src 198.51.100.30 metric 600
192.0.2.0/24 dev enp1s0 proto kernel scope link src 192.0.2.20 metric 100
198.51.100.0/24 dev wlp2s0 proto kernel scope link src 198.51.100.30 metric 600
203.0.113.0/25 via 192.0.2.254 dev enp1s0 proto static metric 900
```

Các địa chỉ đang gắn:

```text
enp1s0:  192.0.2.20/24
wlp2s0:  198.51.100.30/24
```

Giả định phần này chỉ xét định tuyến thông thường qua bảng main, chưa có rule bổ sung, VRF hay multipath làm thay đổi phép chọn. Hai link đều đang đủ điều kiện sử dụng trong dữ liệu giả định.

### 7.2. Đọc một route theo các trường

Lấy dòng:

```text
203.0.113.0/25 via 192.0.2.254 dev enp1s0 proto static metric 900
```

| Thành phần | Câu hỏi được trả lời |
| --- | --- |
| `203.0.113.0/25` | Prefix đích mà route bao phủ |
| `via 192.0.2.254` | Next hop/gateway dự kiến |
| `dev enp1s0` | Interface ra |
| `proto static` | Nhãn nguồn gốc giao thức của route |
| `metric 900` | Giá trị ưu tiên để so trong điều kiện phù hợp |

`proto` không phải trạng thái kiểm tra kết nối. `proto dhcp` không nói DHCP server đang còn đáp ứng ngay lúc đọc; `proto kernel` không có nghĩa route đó sẽ đến được mọi dịch vụ.

Một trường `src` trên route gợi ý địa chỉ nguồn ưu tiên, không phải địa chỉ đích hoặc một địa chỉ vừa được tự gắn lên card. Ứng dụng ràng buộc nguồn, rule và các điều kiện khác có thể làm câu hỏi tra cứu cụ thể khác đi.

### 7.3. Route trực tiếp không cần via trong dòng hiển thị

```text
192.0.2.0/24 dev enp1s0 proto kernel scope link src 192.0.2.20 metric 100
```

Dòng này mô tả prefix được xử lý trực tiếp trên link trong điều kiện ví dụ. Với đích như `192.0.2.99`, không cần next hop router trong dòng route.

Thiếu `via` ở route kiểu này không phải thiếu gateway cần “sửa”. Máy cần cơ chế phân giải neighbour phù hợp để gửi trên link; đó là câu hỏi khác với việc có route.

### 7.4. Default không phải route áp dụng cho mọi đích bất kể phần còn lại

`default` tương ứng prefix `0.0.0.0/0` của IPv4. Nó bao phủ rộng nhất nhưng thường chỉ được dùng khi không có route phù hợp cụ thể hơn trong phép tra đang xét.

Trong bộ số liệu:

- `192.0.2.99` khớp route trực tiếp `192.0.2.0/24`.
- `198.51.100.90` khớp route trực tiếp trên Wi-Fi.
- `203.0.113.80` khớp route `203.0.113.0/25`.
- `203.0.113.200` không thuộc `203.0.113.0/25`, nên phải xét đường mặc định theo các giả định của ví dụ.

Không đọc dòng default đầu tiên rồi kết luận mọi gói đều đi qua interface đó.

## 8. Prefix cụ thể hơn được xét trước metric trong ví dụ cơ bản

### 8.1. Longest prefix match

Trong cùng phép tra của bảng đang xét, prefix có nhiều bit khớp hơn cụ thể hơn.

Với đích `203.0.113.80`:

```text
203.0.113.0/25   khớp, độ dài 25
0.0.0.0/0       khớp, độ dài 0
```

Route `/25` cụ thể hơn. Không chọn default metric 100 thay cho route `/25` metric 900 chỉ vì 100 nhỏ hơn 900.

Một thứ tự suy luận cho trường hợp đơn giản của bài:

```text
Đúng họ IP và phạm vi tra cứu
         |
         v
Những prefix nào bao phủ đích?
         |
         v
Chọn prefix cụ thể hơn
         |
         v
So các thuộc tính ưu tiên phù hợp giữa các route tương đương
         |
         v
Đối chiếu bằng ip route get
```

Không dùng sơ đồ này để bỏ qua policy routing; phần 11 sẽ bổ sung lớp rule.

### 8.2. Khi metric có ích trong bộ dữ liệu

Hai default trong bảng đều là `/0`:

```text
default via 192.0.2.1 dev enp1s0 metric 100
default via 198.51.100.1 dev wlp2s0 metric 600
```

Theo các giả định đã nêu, default metric 100 được ưu tiên hơn. Nhận định chỉ có nghĩa trong đúng điều kiện so sánh đó; metric không phải một điểm số toàn cục vượt qua mọi bảng route và mọi rule.

Hai route cùng metric cũng không buộc hệ thống chia lưu lượng đơn giản theo tỷ lệ 50/50. Multipath và chính sách có cơ chế riêng; dùng kết quả tra và cấu hình đầy đủ khi gặp trường hợp đó.

### 8.3. Tránh nhầm /25 khi đọc bảng

Prefix `203.0.113.0/25` bao phủ các địa chỉ có octet cuối 0–127. Vì thế:

```text
203.0.113.80  thuộc prefix /25 này
203.0.113.200 không thuộc prefix /25 này
```

Không sửa route chỉ vì thấy cả hai đích có cùng ba octet đầu. Cần tính đúng prefix trước khi cho rằng route “không ăn”.

## 9. Dùng ip route get cho một đích cụ thể

### 9.1. Route show và route get trả lời khác nhau

```bash
ip -4 route show table main
ip -4 route get 203.0.113.80
```

`show` liệt kê route; `get` yêu cầu kernel giải quyết phép tra cho các điều kiện đã cung cấp. Lệnh get này không gửi gói thử tới đích, nên không thay thế phép kiểm tra kết nối. [ip-route: route get](https://man7.org/linux/man-pages/man8/ip-route.8.html).

Dùng địa chỉ số trong bài để tách vấn đề route khỏi câu hỏi tên miền đang phân giải thành IP nào.

### 9.2. Đối chiếu bốn đích với cùng bảng

Đầu ra sau là dạng rút trích minh họa; phiên bản thực có thể thêm UID hoặc các trường khác.

```bash
ip -4 route get 192.0.2.99
```

```text
192.0.2.99 dev enp1s0 src 192.0.2.20
```

Đích được xử lý trực tiếp trên `enp1s0`.

```bash
ip -4 route get 198.51.100.90
```

```text
198.51.100.90 dev wlp2s0 src 198.51.100.30
```

Đích cùng prefix Wi-Fi đi qua `wlp2s0`, dù default ưu tiên nằm ở Ethernet.

```bash
ip -4 route get 203.0.113.80
```

```text
203.0.113.80 via 192.0.2.254 dev enp1s0 src 192.0.2.20
```

Đích dùng route `/25` cụ thể.

```bash
ip -4 route get 203.0.113.200
```

```text
203.0.113.200 via 192.0.2.1 dev enp1s0 src 192.0.2.20
```

Đích ngoài `/25` dùng default theo giả định.

Bản ghi tốt cần giữ: đích, họ IP, nguồn nếu đã cung cấp, interface ra, next hop nếu có và thời điểm. Đừng chỉ ghi “route OK”.

### 9.3. Nguồn cụ thể là một điều kiện khác

Nếu ứng dụng thực sự dùng một địa chỉ nguồn đã gắn trên máy, có thể đặt câu hỏi:

```bash
ip -4 route get 203.0.113.200 from 198.51.100.30
```

Đây là phép tra với nguồn được chỉ rõ. Nó không gắn địa chỉ mới và không chứng minh ứng dụng đang chọn nguồn đó.

Nếu không có policy phù hợp, nguồn được chỉ rõ cũng không mặc nhiên buộc gói ra interface đang giữ địa chỉ ấy. Cần đọc kết quả và kiểm tra rule; Linux không thể được mô tả chỉ bằng quy tắc “nguồn của card nào thì ra card đó”.

Các lựa chọn như `oif`, `mark`, `vrf`, giao thức và cổng có thể thay đổi điều kiện truy vấn trên phiên bản hỗ trợ. Không thêm `oif` để “xác minh lựa chọn tự nhiên” rồi quên rằng bạn đã ràng buộc đầu ra.

### 9.4. Không suy từ get sang kết nối thành công

Một kết quả có `via`, `dev` và `src` chưa kiểm tra:

- Gateway có phân giải neighbour và phản hồi hay không.
- Switch, Wi-Fi, VLAN hoặc đường hầm phía dưới có chuyển được dữ liệu.
- Firewall, NAT, đường về và dịch vụ đích.
- Phân giải DNS.
- MTU toàn đường đi.
- Điều kiện socket của ứng dụng thực tế.

Nếu có chữ `cache` trong đầu ra, không dùng nó làm bằng chứng có một bảng route IPv4 cache toàn cục theo các hướng dẫn cũ. Đó là chi tiết của kết quả đã giải quyết và phiên bản; không cần xóa cache để hoàn thành bước nhận diện.

## 10. Đọc route IPv6 riêng

```bash
ip -6 route show table main
```

Ví dụ giả định:

```text
2001:db8:10::/64 dev enp1s0 proto ra metric 100 pref medium
fe80::/64 dev enp1s0 proto kernel metric 256 pref medium
default via fe80::1 dev enp1s0 proto ra metric 100 pref medium
```

Ở đây gateway mặc định dùng địa chỉ link-local `fe80::1` cùng `dev enp1s0`. Điều đó không tự bất thường; giữ nguyên hai phần trong báo cáo.

Tra một đích IPv6 ngoài prefix kết nối trực tiếp:

```bash
ip -6 route get 2001:db8:20::80
```

Dạng kết quả minh họa:

```text
2001:db8:20::80 via fe80::1 dev enp1s0 src 2001:db8:10::20 metric 100
```

Nếu cần hỏi về chính một địa chỉ link-local trên link đã xác định:

```bash
ip -6 route get fe80::1 oif enp1s0
```

Trong câu hỏi thứ hai bạn đã chỉ rõ interface ra. Đây là cách thêm ngữ cảnh link, không phải bằng chứng kernel tự chọn `enp1s0` khi không có điều kiện đó.

IPv6 còn có các thuộc tính như route preference và thời hạn. Không mang phép so metric đơn giản từ một ví dụ IPv4 sang mọi tình huống IPv6 mà bỏ các thuộc tính liên quan. Cách tiếp cận vẫn là: đúng họ IP, đúng phạm vi, đích cụ thể, rồi đối chiếu kết quả.

## 11. Khi bảng main chưa giải thích được: xem rule và các bảng khác

### 11.1. Bảng route được chọn trong một chính sách

```bash
ip -4 rule show
ip -6 rule show
```

Một cấu hình cơ bản có thể hiển thị:

```text
0:      from all lookup local
32766:  from all lookup main
32767:  from all lookup default
```

Số ưu tiên thấp hơn được xét trước. Rule có thể chọn bảng theo nguồn, mark, interface và các điều kiện khác; lookup không phải lúc nào cũng kết thúc ngay tại rule đầu tiên. [ip-rule(8)](https://man7.org/linux/man-pages/man8/ip-rule.8.html).

Tên bảng `default` ở rule cuối không đồng nghĩa với dòng `default via ...` thường thấy trong bảng main. Một bên là tên bảng, một bên là prefix route mặc định. Đừng nhầm chúng khi đọc báo cáo.

Có thể xem bảng cụ thể:

```bash
ip -4 route show table local
ip -4 route show table main
ip -4 route show table all
```

`table all` giúp quan sát nhiều bảng; nó không biến các bảng thành một bảng phẳng để so metric toàn cục.

### 11.2. Một ví dụ policy routing độc lập

Giả sử có rule:

```text
0:      from all lookup local
1000:   from 198.51.100.30 lookup 100
32766:  from all lookup main
32767:  from all lookup default
```

Bảng 100:

```text
198.51.100.0/24 dev wlp2s0 scope link src 198.51.100.30
default via 198.51.100.1 dev wlp2s0
```

Bảng main vẫn có route cụ thể:

```text
203.0.113.0/25 via 192.0.2.254 dev enp1s0 metric 900
default via 192.0.2.1 dev enp1s0 metric 100
```

Với nguồn `198.51.100.30` và đích `203.0.113.80`, rule 1000 có thể chọn bảng 100, và default trong bảng này giải quyết được lookup. Khi đó không lấy route `/25` ở bảng main để phủ nhận kết quả chỉ vì nó cụ thể hơn: phép chọn bảng đã xảy ra ở lớp chính sách.

Đối chiếu:

```bash
ip -4 route get 203.0.113.80 from 198.51.100.30
```

Dạng kết quả:

```text
203.0.113.80 from 198.51.100.30 via 198.51.100.1 dev wlp2s0 table 100
```

Đây là lý do cần ghi đủ điều kiện của câu hỏi. Một phép tra không có `from` và một phép tra có nguồn cố định không nhất thiết giống nhau.

### 11.3. Đừng sửa rule chỉ để làm kết quả khớp một kỳ vọng

Nếu route get khác suy đoán:

1. Giữ nguyên đầu ra và thời điểm.
2. Xác nhận nguồn, họ IP, namespace và VRF nếu có.
3. Đọc rule và các bảng được rule trỏ tới.
4. Xem có route đặc biệt hoặc multipath.
5. So điều kiện truy vấn với socket thực tế của ứng dụng.

Không xóa rule VPN hoặc route của container chỉ vì nó không xuất hiện trong mô hình mạng đơn giản của bài.

## 12. Nhận ra bảng local và các route đặc biệt

### 12.1. Địa chỉ của chính máy được xử lý khác đích ngoài

Bảng local có thể có dòng:

```text
local 192.0.2.20 dev enp1s0 proto kernel scope host src 192.0.2.20
```

Đây là địa chỉ thuộc máy trong ví dụ. Khi tra đích là chính nó:

```bash
ip -4 route get 192.0.2.20
```

có thể thấy kết quả dùng xử lý local, thường hiển thị `dev lo` trong kết quả đã giải quyết:

```text
local 192.0.2.20 dev lo src 192.0.2.20
```

Không kết luận interface cấu hình sai vì bảng local nhắc card còn kết quả đi qua loopback. Hai đầu ra đang diễn tả vai trò khác nhau.

### 12.2. Route không chỉ có unicast qua gateway

Có thể gặp:

| Kiểu route | Hướng diễn giải |
| --- | --- |
| `local` | Đích thuộc máy hoặc được xử lý như local |
| `unreachable` | Có chính sách báo không tới được |
| `blackhole` | Có chính sách loại bỏ lưu lượng |
| `prohibit` | Có chính sách từ chối theo quyền/chính sách |
| `throw` | Có vai trò trong việc tiếp tục xử lý policy lookup |

Không gọi mọi dòng route là “đường cho phép đi ra”. Khi thấy route đặc biệt, đọc ngữ nghĩa loại route và chính sách liên quan trước. [Các loại route trong ip-route](https://man7.org/linux/man-pages/man8/ip-route.8.html).

Một lỗi `Network is unreachable` từ route get cần được ghi cùng điều kiện tra. Nó có thể phản ánh thiếu đường hoặc một kết quả chính sách; không tự biến thành kết luận dây mạng bị đứt.

Không có default cũng chưa đủ để nói máy hoàn toàn mất mạng. Máy vẫn có thể có route đến các mạng nội bộ hoặc đích cụ thể. Cần hỏi “tới đích nào?” trước khi chẩn đoán.

## 13. Neighbour là bước đối chiếu, không phải bảng route thứ hai

Sau khi đã biết interface và next hop dự kiến, có thể xem trạng thái neighbour:

```bash
ip -4 neighbour show
ip -6 neighbour show
```

Lọc theo interface thực tế:

```bash
ip -4 neighbour show dev enp1s0
ip -6 neighbour show dev enp1s0
```

Ví dụ giả định:

```text
192.0.2.1 dev enp1s0 lladdr 02:00:00:00:10:01 REACHABLE
192.0.2.254 dev enp1s0 lladdr 02:00:00:00:10:fe STALE
```

Neighbour giúp gắn địa chỉ của đích cùng link hoặc next hop với địa chỉ link và trạng thái phân giải. Với lưu lượng qua router, thường cần quan sát neighbour của gateway trên link, không phải MAC của máy ở xa.

| Trạng thái thường thấy | Cách đọc thận trọng |
| --- | --- |
| `REACHABLE` | Có xác nhận khả dụng theo cơ chế neighbour gần đây |
| `STALE` | Thông tin có thể còn dùng nhưng cần xác nhận lại khi thích hợp; không tự đồng nghĩa lỗi |
| `INCOMPLETE` | Quá trình phân giải chưa hoàn tất |
| `FAILED` | Nỗ lực xác nhận/phân giải đã thất bại trong trạng thái đang quan sát |
| `DELAY`, `PROBE` | Các giai đoạn kiểm tra khả dụng |

Các trạng thái neighbour không phải kết quả truy vấn DNS. Chúng cũng không chứng minh ứng dụng phía xa đang nghe cổng cần dùng. [ip-neighbour(8)](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html).

Bảng trống không đồng nghĩa tất cả máy cùng mạng đều mất. Có thể chưa có trao đổi liên quan hoặc entry đã hết vòng đời. `ip route get` không gửi gói để bắt buộc tạo một neighbour entry đang REACHABLE.

Không dùng `ip neighbour flush` như bước bắt buộc của nhận diện. Nó thay trạng thái và có thể tạo lại hoạt động phân giải, làm điều kiện đo khác đi.

## 14. Thống kê link và quan sát thay đổi theo thời gian

### 14.1. Xem bộ đếm của một interface

```bash
ip -s link show dev enp1s0
```

Đầu ra có thể gồm byte, packet, error và dropped ở chiều RX/TX. Một số trường phụ thuộc driver hoặc loại interface.

Dùng hai mẫu có khoảng thời gian xác định nếu muốn ước tính hoạt động:

```bash
date -Is
ip -s link show dev enp1s0
sleep 5
date -Is
ip -s link show dev enp1s0
```

Giả sử RX byte tăng từ 1.000.000 lên 3.500.000 trong đúng 5 giây:

```text
mức tăng = 3500000 - 1000000 = 2500000 byte
trung bình = 2500000 / 5 = 500000 byte/s
```

Đây là tốc độ trung bình ở phạm vi bộ đếm và cửa sổ đó, không phải tốc độ tối đa của card hoặc băng thông toàn đường đi.

Không lấy tổng byte từ một ảnh chụp chia cho một khoảng thời gian đoán sẵn. Bộ đếm có lịch sử riêng, có thể được đặt lại khi interface được tạo lại hoặc vì cơ chế khác. Nếu mức sau nhỏ hơn mức trước, xác định lại vòng đời thay vì ghi một tốc độ âm.

### 14.2. Error và dropped cần bối cảnh

Một số lỗi hoặc dropped tăng có thể là đầu mối điều tra. Chưa đủ để nói tất cả packet đó là mất gói end-to-end của ứng dụng đang quan sát.

Cần ghi:

- Interface chính xác và chiều RX/TX.
- Trường nào tăng, tăng bao nhiêu trong cửa sổ nào.
- Loại interface, driver và hoạt động cùng thời gian.
- Bằng chứng ở lớp dịch vụ nếu đang quy tác động cho ứng dụng.

MTU 1500 trong link show cũng không chứng minh toàn tuyến chấp nhận mọi gói theo kích thước đó. Tải VPN hoặc tunnel có thêm ngữ cảnh; không chỉnh MTU chỉ từ một ảnh chụp.

### 14.3. Theo dõi sự kiện mà không tạo thay đổi

Một phiên quan sát hữu hạn:

```bash
timeout 15s ip -ts monitor link address route
```

Lệnh theo dõi sự kiện link, address và route trong namespace hiện tại. Nó không tự hạ/mở card hoặc thay route. Nếu timeout kết thúc với mã 124 sau 15 giây, đó có thể chỉ là kết quả hết cửa sổ quan sát dự kiến.

`ip monitor` là luồng sự kiện, không thay cho snapshot ban đầu. Chụp `link/address/route show` trước, rồi mới đọc các thay đổi tiếp theo. [ip-monitor(8)](https://man7.org/linux/man-pages/man8/ip-monitor.8.html).

Không có dòng sự kiện trong cửa sổ chỉ cho biết chưa quan sát thấy thay đổi thuộc các nhóm theo dõi. Nó không chứng minh mọi dịch vụ hoặc đường mạng đều khỏe.

Không rút cáp, tắt Wi-Fi hoặc restart mạng trong phiên SSH để tạo một dòng sự kiện minh họa. Có thể dùng kết quả yên lặng hoặc dữ liệu giả định mà vẫn hoàn thành kỹ năng đọc.

## 15. Network namespace, VPN và VRF giới hạn phạm vi kết luận

### 15.1. Namespace đang ở đâu?

Một dòng nhận diện có ích trên Linux:

```bash
readlink "/proc/$$/ns/net"
```

Trong Bash tương tác, lệnh cho biết định danh namespace mạng của shell đang làm việc. Số hiển thị chỉ có ý nghĩa trong ngữ cảnh hệ thống và thời gian đó, không phải nhãn mạng bền vững để so giữa nhiều host.

Có thể xem các namespace đã được đặt tên:

```bash
ip netns list
```

Danh sách này không bao quát mọi network namespace đang tồn tại. Container có thể dùng namespace chưa được đặt tên theo cơ chế của `ip netns`. Danh sách trống không chứng minh hệ thống chỉ có một namespace.

Nếu cần quan sát một namespace đã được xác định và có quyền, cú pháp đọc có thể là:

```text
ip -n TEN_NAMESPACE -br address show
```

`TEN_NAMESPACE` là chỗ thay thế, không phải tên sẵn có. Bài cơ bản không yêu cầu chuyển namespace hoặc sửa mạng bên trong container.

### 15.2. VPN có thể đổi route mà không đổi địa chỉ card vật lý

Sau khi VPN được thiết lập, route cụ thể hoặc rule mới có thể xuất hiện trên interface đường hầm. Máy vẫn giữ địa chỉ Ethernet nhưng một số đích đi qua VPN.

Vì vậy báo cáo “IP card vẫn đúng” chưa trả lời đích nội bộ đang đi đường nào. Chạy lại route get với đúng đích và nguồn; giữ cả rule nếu policy có liên quan.

### 15.3. VRF là một ngữ cảnh định tuyến riêng

Nếu `ip -d link show` cho thấy interface VRF hoặc interface gắn vào VRF, phép tra của ứng dụng có thể phụ thuộc ngữ cảnh đó.

Các cú pháp như:

```text
ip route show vrf TEN_VRF
ip route get DIA_CHI_DICH vrf TEN_VRF
```

là các câu hỏi có ràng buộc VRF, không tương đương một phép tra mặc định không có VRF.

Không cần tạo VRF để học bài. Điều cần đạt là nhận ra khi mô hình “một bảng main cho cả máy” không đủ và ghi giới hạn quan sát.

## 16. Chọn định dạng đầu ra phù hợp

### 16.1. Brief để đọc, chi tiết để giải thích

```bash
ip -br link show
ip -br address show
ip -d link show dev enp1s0
ip -4 address show dev enp1s0
```

Dạng brief tiện kiểm kê nhưng có thể bỏ chi tiết về thời hạn, cờ hoặc quan hệ. Nếu kết luận phụ thuộc một trường, lấy thêm đầu ra chứa trường đó.

Không dùng “có thấy IPv6 trong brief” để xác nhận địa chỉ đã vượt DAD thành công nếu chưa đọc trạng thái chi tiết liên quan.

### 16.2. JSON khi cần xử lý dữ liệu

Nếu phiên bản hỗ trợ:

```bash
ip -j link show
ip -j address show
ip -j -4 route show table main
```

Để nhìn dễ hơn có thể thêm `-p`:

```bash
ip -j -p address show
```

Khi viết script, ưu tiên đọc khóa JSON thay vì tách cột cố định theo vị trí khoảng trắng. Một interface có thể có nhiều mục trong danh sách địa chỉ; không giả định một interface tương ứng đúng một IP.

Không có trường trong dữ liệu JSON không phải luôn bằng 0 hoặc false. Xem ngữ nghĩa của công cụ và xử lý trường tùy chọn.

Dữ liệu JSON cũng là snapshot theo lần gọi, không phải một giao dịch đồng thời với những lệnh khác. Nếu link vừa thay đổi giữa ba lần gọi, bản ghi cần cho phép nhận biết các thời điểm khác nhau.

### 16.3. Không cần phân giải tên để nhận diện route số

Bài không dùng `ip -r` để đổi địa chỉ thành tên. Tên có thể làm khó đối chiếu prefix số và đưa thêm câu hỏi về resolver.

Khi điều tra một tên miền ở bước khác, phải xác định nó đang trả IPv4 hay IPv6 nào, rồi tra từng đích liên quan. Việc một tên có nhiều địa chỉ cũng có thể khiến các lần kết nối chọn đường khác nhau.

## 17. Quy trình nhận diện một máy Ubuntu trong vài bước

### Bước 1 — Ghi ngữ cảnh

```bash
date -Is
ip -Version
readlink "/proc/$$/ns/net"
```

Ghi host/VM/container, cách truy cập máy và triệu chứng liên quan. Nếu đang dùng SSH, đó là lý do để giữ phiên này chỉ đọc; không phải lý do tự động giả định interface mang SSH là đường ra cho mọi đích.

### Bước 2 — Kiểm kê interface

```bash
ip -br link show
ip -d link show
```

Chọn những interface liên quan và ghi:

- Tên, kiểu và quan hệ master nếu có.
- Cờ quản trị, trạng thái hoạt động, LOWER_UP/NO-CARRIER nếu xuất hiện.
- MTU và địa chỉ link.
- Thành phần ảo, tunnel hoặc VRF cần lưu ý.

Không gọi mọi interface không dùng làm default là thừa.

### Bước 3 — Ghi địa chỉ theo từng họ

```bash
ip -br -4 address show
ip -br -6 address show
```

Sau đó lấy chi tiết đúng interface:

```text
ip -4 address show dev TEN_INTERFACE
ip -6 address show dev TEN_INTERFACE
```

Thay chỗ trống bằng tên đã xác nhận. Với mỗi địa chỉ, giữ địa chỉ/prefix, scope, cờ và thời hạn cần thiết. Ghi “không quan sát thấy IPv4 trên interface này” nếu đúng, thay vì “máy không có mạng”.

### Bước 4 — Xem route và rule

```bash
ip -4 route show table main
ip -6 route show table main
ip -4 rule show
ip -6 rule show
```

Nếu có bảng bổ sung hoặc dấu hiệu chính sách, đọc các bảng liên quan hoặc `table all`. Xác định default của từng họ IP nhưng đừng dừng ở đó.

### Bước 5 — Hỏi về một đích có nghĩa

Chọn địa chỉ số của một đích mà bạn được phép quan sát trong môi trường. Route get không gửi lưu lượng tới đích, nhưng vẫn cần ghi câu hỏi thực tế.

```text
ip -4 route get DIA_CHI_IPV4_DICH
ip -6 route get DIA_CHI_IPV6_DICH
```

Không chép các token viết hoa vào shell như địa chỉ thật. Với bài tập dữ liệu mẫu, dùng những địa chỉ mẫu đã có và phân tích đầu ra giả định.

Ghi interface ra, next hop nếu có, nguồn được chọn hoặc được chỉ rõ, bảng/policy liên quan. Nếu lỗi, giữ nguyên thông báo và điều kiện tra.

### Bước 6 — Đối chiếu lớp link khi cần

```text
ip neighbour show dev TEN_INTERFACE
ip -s link show dev TEN_INTERFACE
```

Đọc neighbour của next hop và bộ đếm đúng cửa sổ nếu đang điều tra hoạt động. Không dùng bước này để chứng minh DNS hoặc cổng dịch vụ đích.

### Bước 7 — Viết kết luận và việc còn thiếu

Một đoạn có ích:

> Trong namespace của máy ảo tại thời điểm đo, enp1s0 admin UP, có LOWER_UP và IPv4 192.0.2.20/24 trong dữ liệu minh họa. Lookup tới 203.0.113.80 chọn next hop 192.0.2.254 qua enp1s0, nguồn dự kiến 192.0.2.20. Điều này xác nhận quyết định route cho câu hỏi đã nêu; chưa kiểm tra gateway, firewall, đường về hoặc dịch vụ đích.

Không viết “mạng OK” cho một chuỗi chỉ quan sát cấu hình.

## 18. Những tình huống đọc sai thường gặp

### Tình huống A — Cờ UP nhưng NO-CARRIER

Dữ kiện:

```text
enp1s0: <NO-CARRIER,BROADCAST,MULTICAST,UP> state DOWN
```

Nhận định: interface được bật về quản trị nhưng lớp dưới chưa được báo sẵn sàng trong đầu ra đó. Cần xem loại interface và môi trường vật lý/ảo trước khi kết luận nguyên nhân.

Nếu là Ethernet vật lý, dây/cổng/switch là hướng kiểm tra. Nếu là bridge hoặc thiết bị ảo, cần xem thành viên và quan hệ link. Không dùng cùng một lời giải “rút cắm dây” cho mọi loại.

### Tình huống B — Default Ethernet nhưng đích đi Wi-Fi

Dữ kiện:

```text
default via 192.0.2.1 dev enp1s0 metric 100
198.51.100.0/24 dev wlp2s0 scope link src 198.51.100.30 metric 600
```

Đích là `198.51.100.90`. Trong mô hình bảng main đơn giản, route `/24` cụ thể hơn default. Đi Wi-Fi là phù hợp; metric 600 không tự làm route này thua default 100.

### Tình huống C — Chỉ có link-local IPv6

Dữ kiện trên interface:

```text
inet6 fe80::20/64 scope link
```

Không có thông tin route khác được cung cấp.

Nhận định: đã quan sát địa chỉ link-local, chưa đủ dữ kiện xác nhận có IPv6 ra ngoài link. Cần xem bảng route IPv6 và các địa chỉ khác. Không suy rằng IPv4 hoặc DNS chắc chắn lỗi.

### Tình huống D — Route get có đường nhưng ứng dụng vẫn không kết nối

Dữ kiện:

```text
203.0.113.80 via 192.0.2.254 dev enp1s0 src 192.0.2.20
```

Ứng dụng vẫn timeout.

Nhận định: quyết định định tuyến cho phép tra đã được quan sát, nhưng timeout còn có thể liên quan neighbour, đường dưới, firewall, dịch vụ đích, đường về hoặc điều kiện socket khác. Bước tiếp theo cần được chọn theo triệu chứng và phạm vi được phép, không tự thêm route thứ hai.

### Tình huống E — Bảng main thiếu default nhưng VPN vẫn có đường

Dữ kiện: máy có VPN, rule bổ sung và các bảng riêng; bảng main không chứa default.

Nhận định: chưa thể nói toàn bộ lưu lượng ngoài mạng cục bộ không có đường. Đọc rule/bảng tương ứng và tra đích cụ thể. Không chèn default mới vào main trước khi hiểu chính sách.

### Tình huống F — Container chỉ thấy lo và eth0

Dữ kiện: lệnh chạy bên trong container, danh sách interface chỉ có hai mục.

Nhận định: đó là trạng thái trong namespace container. Không dùng nó để báo host chỉ có một card mạng, và không đổi card host dựa trên tên `eth0` trong container.

## 19. Bảng sửa các phát biểu quá rộng

| Phát biểu | Cách viết có bằng chứng hơn |
| --- | --- |
| “Interface UP nên mạng hoạt động” | “Interface được bật; tiếp tục đối chiếu trạng thái dưới, địa chỉ và route” |
| “UNKNOWN nghĩa là lỗi” | “Trạng thái hoạt động chưa được biểu diễn như UP/DOWN; cần xét loại interface” |
| “Không có IPv4 trên card nên máy mất mạng” | “Chưa thấy IPv4 trên interface đó; kiểm tra vai trò, master và IPv6” |
| “Scope global nghĩa là IP public” | “Đây là scope Linux; tính công khai còn phụ thuộc dải địa chỉ và định tuyến” |
| “Gateway phải là .1” | “Gateway phải theo cấu hình mạng; không suy từ quy ước tên số” |
| “Hai IP cùng ba octet đầu là cùng subnet” | “Cần tính theo prefix CIDR của tình huống” |
| “Metric nhỏ nhất thắng mọi route” | “Xét chính sách, bảng và độ cụ thể trước điều kiện ưu tiên phù hợp” |
| “Default đầu tiên là đường của mọi đích” | “Tra từng đích và nguồn trong phạm vi thực tế” |
| “Có route get tức là ping/TCP sẽ thành công” | “Kernel đã giải quyết lookup; kết nối chưa được kiểm tra” |
| “Neighbour STALE tức là gateway hỏng” | “Entry cần được xác nhận theo cơ chế neighbour, chưa đủ kết luận hỏng” |
| “Không có neighbour entry nghĩa là không có máy đó” | “Có thể chưa phát sinh hoặc entry đã hết vòng đời” |
| “Dropped bằng số packet ứng dụng mất” | “Đó là bộ đếm ở interface; cần bối cảnh và bằng chứng end-to-end” |
| “Ip netns list rỗng nghĩa là không có container namespace” | “Chưa thấy namespace được đặt tên theo cơ chế này” |
| “Cấu hình runtime đúng nghĩa là đã lưu Netplan” | “Đã quan sát trạng thái kernel; chưa xác minh nguồn và tính bền vững” |

Không cần học thuộc mọi tên cờ trước khi làm việc. Điều quan trọng là biết trường nào hỗ trợ kết luận nào và tránh nhảy qua lớp còn chưa được đo.

## 20. Bài thực hành chỉ đọc

### Bài thực hành 1 — Một bản kiểm kê interface

1. Chạy bộ lệnh ghi phiên bản/thời điểm.
2. Lấy brief link và chi tiết link.
3. Chọn tối đa ba interface liên quan.
4. Ghi trạng thái quản trị, hoạt động, loại link và master nếu có.
5. Nêu một điều còn chưa xác nhận từ trạng thái link.

Sản phẩm: bảng ba dòng hoặc ít hơn, không cần làm xuất hiện đủ Ethernet, Wi-Fi và VPN.

### Bài thực hành 2 — Danh sách địa chỉ có scope

1. Lấy IPv4 và IPv6 riêng.
2. Chọn một interface đã có trong danh sách.
3. Ghi mọi địa chỉ liên quan của nó cùng prefix.
4. Phân biệt scope host/link/global và cờ vòng đời nếu có.
5. Tính prefix mạng cho một IPv4 thông thường của dữ liệu mẫu.

Nếu máy chỉ có loopback hoặc không có quyền xem môi trường mong muốn, ghi đúng phạm vi và dùng dữ liệu giả định cho phép tính.

### Bài thực hành 3 — Bảng route không phải kết nối

1. Lấy route main của cả IPv4 và IPv6.
2. Ghi các default nếu có.
3. Xác định ít nhất một route cụ thể hơn default nếu tồn tại.
4. Chạy route get với đích số phù hợp.
5. Giải thích kết quả mà không tuyên bố dịch vụ đích đã hoạt động.

Sản phẩm: một dòng cho đích, một dòng cho đường được chọn và một dòng giới hạn kết luận.

### Bài thực hành 4 — So một phép tra có nguồn cụ thể

Chỉ dùng một địa chỉ nguồn thực sự đang gắn trên máy:

```text
ip -4 route get DIA_CHI_DICH from DIA_CHI_NGUON_DA_CO
```

Đọc thêm rule. So câu hỏi này với lookup không có `from`. Nếu kết quả giống, ghi giống trong điều kiện đã thử; nếu khác, xác định bảng/rule liên quan mà không tự sửa chúng.

Sản phẩm: hai điều kiện tra và hai kết quả, không phải một lời khẳng định “card nguồn luôn quyết định đường ra”.

### Bài thực hành 5 — Theo dõi một cửa sổ ngắn

1. Lấy snapshot link/address/route.
2. Chạy monitor có timeout 15 giây.
3. Không gây gián đoạn để tạo sự kiện.
4. Ghi có hoặc không có sự kiện trong cửa sổ.
5. Nêu vì sao kết quả yên lặng chưa chứng minh kết nối end-to-end.

Sản phẩm: bản ghi thời gian và giải thích đúng phạm vi của monitor.

## 21. Câu hỏi tự kiểm tra

Trả lời trước khi xem phần gợi ý.

1. `ip link show`, `ip address show` và `ip route show` trả lời ba câu hỏi khác nhau nào?
2. Cờ UP và LOWER_UP có đủ để kết luận DNS hoạt động không?
3. Vì sao state UNKNOWN của loopback không tự là lỗi?
4. Với `192.0.2.130/26`, prefix mạng và broadcast trong ví dụ IPv4 thông thường là gì?
5. `192.0.2.200` có cùng prefix `192.0.2.128/26` với địa chỉ trên không?
6. Scope global có đủ để khẳng định địa chỉ là public Internet không?
7. Vì sao cần giữ interface khi ghi gateway IPv6 link-local?
8. Trong bảng main đơn giản, đích khớp `/25` metric 900 và default metric 100 sẽ chọn hướng nào?
9. Khi hai default cùng họ/bảng và điều kiện tương đương có metric 100/600, hướng nào được ưu tiên?
10. Vì sao quy tắc metric nhỏ không giải thích được mọi trường hợp policy routing?
11. Trong bộ dữ liệu phần 7, đích `203.0.113.80` và `203.0.113.200` dùng next hop nào?
12. Route get có gửi gói kiểm tra tới đích không?
13. Có `via`, `dev`, `src` trong kết quả đủ chứng minh TCP port đang mở không?
14. Vì sao route get tới địa chỉ chính máy có thể hiển thị `dev lo`?
15. `STALE` trong neighbour có đồng nghĩa “gateway không dùng được” không?
16. Một ảnh chụp RX byte có đủ để tính tốc độ hiện tại không?
17. `ip netns list` trống có loại trừ mọi network namespace khác không?
18. Có thể coi brief address là đủ để kiểm tra DAD và thời hạn của mọi IPv6 không?
19. Theo mô hình policy phần 11, tại sao nguồn Wi-Fi có thể dùng default bảng 100 thay vì route cụ thể trong main?
20. Khi lệnh đọc bị lỗi hoặc interface biến mất giữa hai lần gọi, nên ghi dữ liệu thế nào?

## 22. Gợi ý tự đối chiếu

1. Link: interface và trạng thái; address: địa chỉ/prefix thuộc interface; route: hướng xử lý lưu lượng theo bảng và điều kiện.
2. Không. Cần tách link, địa chỉ, định tuyến, resolver và kết nối ứng dụng.
3. Một số loại interface/driver không biểu diễn trạng thái như card vật lý; UNKNOWN không tự chứng minh không truyền được dữ liệu.
4. Prefix `192.0.2.128/26`, broadcast `192.0.2.191`.
5. Không. 200 thuộc block 192–255 của cách chia /26 này.
6. Không. Scope là một thuộc tính trong Linux; địa chỉ private/ULA vẫn cần được nhận diện đúng.
7. Link-local có phạm vi link; cùng một chuỗi có thể xuất hiện trên nhiều interface.
8. Route `/25` cụ thể hơn theo giả định thông thường của ví dụ; không lấy metric để chọn default trước.
9. Default metric 100 được ưu tiên theo các điều kiện đã nêu.
10. Rule có thể chọn bảng khác theo nguồn hoặc điều kiện khác trước khi main được xét.
11. 80 qua `192.0.2.254`; 200 qua default `192.0.2.1`, đều theo dữ liệu và giả định của phần đó.
12. Không. Nó hỏi kernel về phép tra route, chưa kiểm tra đường truyền bằng gói thử.
13. Không. Còn neighbour, firewall, đường đi/đường về và trạng thái dịch vụ.
14. Đích là local; việc phân phối trong host khác với gửi ra card, không tự là lỗi.
15. Không. Đây là một trạng thái xác nhận neighbour, không phải một kết luận toàn diện về kết nối.
16. Không. Cần chênh lệch hai mẫu trong khoảng thời gian thực đo và cùng vòng đời.
17. Không. Nó chủ yếu liệt kê namespace được đặt tên theo cơ chế của công cụ.
18. Không. Cần đầu ra chi tiết nếu kết luận phụ thuộc cờ và thời hạn.
19. Rule nguồn ưu tiên 1000 chọn bảng 100 và lookup tìm được route tại đó; không so route từ mọi bảng như một danh sách phẳng.
20. Giữ thông báo, thời điểm và giới hạn dữ liệu; không điền thành số 0 hoặc tạo trạng thái giả để làm bảng đầy đủ.

## 23. Mẫu báo cáo và tiêu chí hoàn thành

Một mẫu ngắn:

```text
Thời điểm / máy / phạm vi namespace:
Phiên bản iproute2:

Interface liên quan:
- Tên, kiểu, master:
- Admin / operstate / lower-layer:
- MTU và địa chỉ link:

Địa chỉ:
- IPv4/prefix, scope và thời hạn cần chú ý:
- IPv6/prefix, scope và cờ cần chú ý:

Định tuyến:
- Họ IP:
- Rule/bảng đã xem:
- Default hoặc route cụ thể liên quan:

Câu hỏi lookup:
- Đích:
- Nguồn/VRF/điều kiện nếu đã chỉ rõ:
- Interface ra:
- Next hop:
- Nguồn được trả về:

Đối chiếu:
- Neighbour hoặc thống kê nếu đã đọc:
- Thay đổi trong cửa sổ nếu đã monitor:
- Lỗi hoặc dữ liệu chưa lấy được:

Nhận định:
- Điều đã xác nhận:
- Điều chưa kiểm tra:
- Bước chẩn đoán tiếp có lý do:
```

Bạn hoàn thành bài khi có thể đọc đủ ba lớp link/address/route, tính prefix cơ bản, giải thích một lookup cụ thể và nhận ra lúc cần xem policy/namespace. Bạn cũng cần nói rõ vì sao một ảnh chụp cấu hình chưa chứng minh dịch vụ từ xa hoạt động.

Các thao tác trong bài quan sát trạng thái kernel hiện hành. Chúng chưa xác định nguồn cấu hình bền vững là Netplan, NetworkManager, systemd-networkd, cloud-init hay công cụ khác. Khi chuyển sang cấu hình, cần xác định đúng thành phần quản lý và kế hoạch áp dụng, đặc biệt trên máy truy cập từ xa.

## 24. Tài liệu tra cứu

- [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html): cú pháp và tùy chọn chung của iproute2.
- [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html): thông tin thiết bị, kiểu link và thống kê.
- [Kernel: operational states](https://docs.kernel.org/networking/operstates.html): trạng thái quản trị và hoạt động.
- [ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html): địa chỉ, scope, cờ và vòng đời.
- [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html): bảng route, loại route và lookup cụ thể.
- [ip-rule(8)](https://man7.org/linux/man-pages/man8/ip-rule.8.html): chính sách chọn bảng.
- [ip-neighbour(8)](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html): ánh xạ neighbour và trạng thái.
- [ip-monitor(8)](https://man7.org/linux/man-pages/man8/ip-monitor.8.html): theo dõi sự kiện mạng.
- [systemd: network naming scheme](https://www.freedesktop.org/software/systemd/man/latest/systemd.net-naming-scheme.html): nguồn gốc một số tên interface.
- [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) và [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html): các prefix dành cho ví dụ tài liệu.

Cách hiển thị và trường tùy chọn có thể khác theo phiên bản. Dùng `man ip`, `man ip-address`, `man ip-route` và trợ giúp tại máy để đối chiếu; giữ nguyên dữ liệu thực đo thay vì sửa đầu ra cho giống bài.
