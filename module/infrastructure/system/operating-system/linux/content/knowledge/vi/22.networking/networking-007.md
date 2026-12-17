# Định tuyến cơ bản, nhiều interface và lựa chọn đường đi

Một máy Ubuntu có Ethernet, Wi-Fi, mạng nội bộ và VPN không tự chia lưu lượng theo tên interface. Kernel quyết định đường đi theo địa chỉ đích, chính sách định tuyến, bảng route và các điều kiện của phép tra. Địa chỉ nguồn cũng trở nên quan trọng khi máy có nhiều đường ra hoặc nhận kết nối qua nhiều mạng.

Bài này hướng dẫn đọc và giải thích quyết định đó, thiết kế một đường ra mặc định cùng các route cụ thể, phân biệt ưu tiên metric với dự phòng có kiểm tra sức khỏe, và nhận ra khi cần policy theo nguồn. Các ví dụ cấu hình bền vững dùng Netplan với renderer networkd để có phạm vi rõ ràng.

Phần quan sát chỉ đọc trạng thái máy hiện tại. Phần thực hành thay đổi route được đặt trong một network namespace mới với interface dummy, không nối mạng ngoài. Mục tiêu là hiểu và kiểm chứng lookup trước khi áp dụng chính sách cho máy thật.

## 1. Một câu hỏi định tuyến cần những dữ kiện nào?

Thay vì hỏi “máy dùng card nào?”, hãy hỏi:

> Trong namespace này, với đích D và nguồn S nếu đã được ràng buộc, kernel sẽ chọn bảng nào, next hop nào và interface nào?

Những thành phần cần giữ:

| Thành phần | Vai trò |
| --- | --- |
| Họ địa chỉ | IPv4 và IPv6 có các bảng/quyết định riêng |
| Network namespace/VRF | Xác định phạm vi ngăn xếp và định tuyến |
| Địa chỉ đích | Dùng để tìm prefix phù hợp |
| Nguồn đã biết nếu có | Có thể khớp policy hoặc điều kiện ứng dụng |
| Rule và bảng route | Quyết định ngữ cảnh tra cứu |
| Độ dài prefix | Xác định route cụ thể hơn trong bảng đang xét |
| Metric và thuộc tính khác | Ưu tiên trong điều kiện so sánh phù hợp |
| Interface/next hop | Đường ra mà lookup trả về |

Một lần `ip route get` không mô phỏng mọi thuộc tính của một socket thực. Nếu ứng dụng dùng mark, VRF, bind nguồn hoặc điều kiện khác, câu hỏi tra phải được điều chỉnh và giải thích tương ứng.

Không chọn đường đi dựa trên thứ tự tên `enp1s0`, `enp2s0` hoặc interface nào “được cắm trước”.

## 2. Route trực tiếp, route qua router và default

### 2.1. Route trực tiếp tới một prefix trên link

Giả sử interface có `192.0.2.10/24` và kernel tạo route:

```text
192.0.2.0/24 dev enp1s0 proto kernel scope link src 192.0.2.10
```

Đích thuộc prefix này được xử lý trực tiếp trên link theo route đó. Không có `via` trong dòng không đồng nghĩa thiếu gateway cần bổ sung.

Trong môi trường Ethernet, việc gửi tới đích trên link còn cần phân giải neighbour. Route chỉ mô tả đường xử lý dự kiến, chưa xác nhận peer đang hoạt động.

### 2.2. Route tới mạng khác qua next hop

```text
203.0.113.0/24 via 198.51.100.1 dev enp2s0 metric 500
```

Đích thuộc mạng đó được gửi tới next hop `198.51.100.1` trên `enp2s0`. Gateway là chặng kế tiếp, không cần là địa chỉ đích cuối.

Trong cấu hình Ethernet thông thường, cần có đường phù hợp để tới gateway trên interface đó. Nếu nhập sai prefix hoặc gateway, thêm một route không tự sửa được topology.

### 2.3. Default là route bao phủ rộng nhất

```text
default via 192.0.2.1 dev enp1s0 metric 100
```

Default IPv4 tương ứng `0.0.0.0/0`; IPv6 tương ứng `::/0`. Nó được dùng theo quá trình lookup khi không có route phù hợp hơn trong ngữ cảnh đang xét.

Không có default không có nghĩa máy không tới được bất kỳ đích nào. Một máy chỉ cần các mạng nội bộ đã biết có thể hoạt động bằng các route cụ thể.

Có default cũng không chứng minh Internet hoạt động. Gateway, đường upstream, firewall, nguồn và đường về vẫn là các điều kiện riêng.

Các loại route và tham số `via`, `dev`, `src`, `metric` được mô tả trong tài liệu iproute2. [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html).

## 3. Prefix cụ thể trước, rồi mới xét ưu tiên phù hợp

### 3.1. Longest prefix match trong một bảng

Giả sử cùng bảng có:

```text
default via 192.0.2.1 dev enp1s0 metric 100
203.0.113.0/24 via 198.51.100.1 dev enp2s0 metric 500
203.0.113.128/25 via 192.0.2.254 dev enp1s0 metric 900
```

Với đích `203.0.113.200`:

```text
/25 khớp: 203.0.113.128–203.0.113.255
/24 khớp: 203.0.113.0–203.0.113.255
/0  khớp: mọi IPv4
```

Trong trường hợp đơn giản này, route `/25` cụ thể nhất. Không lấy metric 100 của default để làm nó thắng mọi prefix khác.

Với đích `203.0.113.80`, `/25` trên không khớp; route `/24` phù hợp hơn default.

### 3.2. Metric không phải khoảng cách vật lý hoặc điểm sức khỏe

Một metric nhỏ hơn thường được ưu tiên giữa các route tương đương trong phạm vi phù hợp. Nó không tự đo:

- Độ trễ hiện tại.
- Băng thông còn trống.
- Số chặng thật trên Internet.
- Gateway có truy cập được đích cuối.
- Chi phí tiền của một nhà mạng.

Metric là thuộc tính ưu tiên, không phải một phép đo chất lượng tự cập nhật.

### 3.3. Không so metric xuyên mọi bảng như một danh sách phẳng

Trước khi xét route trong bảng, policy routing có thể chọn bảng theo rule. Một bảng được tra sớm và tìm được đường phù hợp có thể kết thúc lookup trước khi main được xét.

Vì vậy hai câu này có phạm vi khác nhau:

- “Trong bảng main, route `/25` cụ thể hơn default.”
- “Với nguồn S, rule chọn bảng 200 có default và giải quyết lookup ở đó.”

Không dùng câu thứ nhất để phủ nhận câu thứ hai. Cần đọc lớp chính sách trước khi áp quy tắc độ dài prefix.

## 4. Tình huống A: một uplink và một mạng chuyên dụng

Bộ dữ liệu dưới đây chỉ dùng cho bài học, không phải mạng công khai để thử kết nối:

| Interface | Địa chỉ | Vai trò |
| --- | --- | --- |
| `enp1s0` | `192.0.2.10/24` | Đường ra chung qua gateway `192.0.2.1` |
| `enp2s0` | `198.51.100.10/24` | Mạng chuyên dụng, router `198.51.100.1` tới mạng ứng dụng |
| Mạng ứng dụng | `203.0.113.0/24` | Cần đi qua router của mạng chuyên dụng |

Sơ đồ:

```text
                  đường ra chung
                        |
                  192.0.2.1
                        |
             enp1s0 192.0.2.10/24
                     Ubuntu
             enp2s0 198.51.100.10/24
                        |
                 198.51.100.1
                        |
                 203.0.113.0/24
```

Giả định: link hoạt động, không có rule bổ sung/VRF/multipath ảnh hưởng và các router được cấu hình phù hợp. Các kết quả sau chỉ giải thích lookup local, chưa chứng minh router chuyển được gói.

### 4.1. Bảng route dự kiến

```text
default via 192.0.2.1 dev enp1s0 proto static metric 100
192.0.2.0/24 dev enp1s0 proto kernel scope link src 192.0.2.10
198.51.100.0/24 dev enp2s0 proto kernel scope link src 198.51.100.10
203.0.113.0/24 via 198.51.100.1 dev enp2s0 proto static metric 500
```

Chỉ uplink có default. Mạng chuyên dụng không cần thêm một default để tới mọi nơi, vì mục tiêu đã được mô tả bằng route cụ thể.

### 4.2. Bốn câu hỏi đích

| Đích | Route trong mô hình | Interface/next hop |
| --- | --- | --- |
| `192.0.2.99` | Direct `192.0.2.0/24` | enp1s0, không qua router trong dòng route |
| `198.51.100.99` | Direct `198.51.100.0/24` | enp2s0 |
| `203.0.113.80` | Route ứng dụng `/24` | via 198.51.100.1, enp2s0 |
| `203.0.114.80` | Default | via 192.0.2.1, enp1s0 |

Địa chỉ cuối chỉ là một đích số để đặt câu hỏi lookup; bài không yêu cầu gửi lưu lượng tới nó.

Điểm quan trọng: interface phụ có metric 500 trên route ứng dụng vẫn được chọn cho đích phù hợp, vì route `/24` cụ thể hơn default metric 100.

### 4.3. Sai lầm “interface nào cũng cần gateway”

Nếu thêm default vào cả mạng chuyên dụng, bạn đã thêm một đường ứng viên cho mọi đích không được mô tả cụ thể. Điều đó khác mục tiêu “chỉ mạng ứng dụng đi qua đây”.

Một cổng lưu trữ, quản trị hoặc mạng không có đường Internet không nên nhận default chỉ để cấu hình nhìn đối xứng. Chính sách cần bám theo vai trò thật.

Không dùng DNS của một interface để suy ra default phải đi qua interface đó. Lựa chọn DNS server và định tuyến gói tới địa chỉ server là hai lớp cần đối chiếu riêng.

## 5. Quan sát quyết định trên máy hiện tại

### 5.1. Ghi môi trường và snapshot nền

```bash
date -Is
ip -Version
uname -r
readlink "/proc/$$/ns/net"
ip -br address show
ip -4 rule show
ip -4 route show table main
ip -6 rule show
ip -6 route show table main
```

Ghi host/VM/container và đích đang điều tra. Không áp các tên interface mẫu vào máy nếu chưa xác định.

### 5.2. Tra một đích bằng địa chỉ số

```bash
ip -4 route get 203.0.113.80
```

Với tình huống A, dạng kết quả rút trích là:

```text
203.0.113.80 via 198.51.100.1 dev enp2s0 src 198.51.100.10
```

`src` là nguồn dự kiến được chọn trong điều kiện đó. Nó không thực hiện NAT và không gắn thêm địa chỉ mới lên interface.

Nếu ứng dụng đã có nguồn local cụ thể:

```bash
ip -4 route get 203.0.113.80 from 192.0.2.10
```

là câu hỏi khác. Nguồn chỉ rõ không mặc nhiên bắt kernel dùng interface đang mang địa chỉ ấy. Đọc kết quả, rule và chính sách mạng thực tế.

`ip route get` giải quyết lookup mà không gửi gói kiểm tra tới đích. Vì vậy nó xác nhận quyết định đường đi theo điều kiện đã hỏi, không xác nhận kết nối thành công. [ip-route: get](https://man7.org/linux/man-pages/man8/ip-route.8.html#DESCRIPTION).

### 5.3. Bộ lọc không thay cho bảng đầy đủ khi có policy

```bash
ip -4 route show table all
ip -4 route show table 100
ip -4 route show table 200
```

Chỉ đọc các bảng liên quan thực sự; 100/200 là số mẫu trong bài, không phải bảng bắt buộc của Ubuntu.

Nếu không có bảng, không tự tạo nó khi đang điều tra. Giữ lỗi hoặc đầu ra trống cùng ngữ cảnh để phân biệt với một giá trị route đã được xác nhận.

### 5.4. Đối chiếu route với link và neighbour

```bash
ip link show dev enp2s0
ip -4 address show dev enp2s0
ip -4 neighbour show dev enp2s0
```

Lệnh chỉ có ý nghĩa sau khi xác nhận `enp2s0` là tên thật liên quan. Có route via gateway nhưng neighbour đang thất bại là một đầu mối ở lớp kế tiếp; có neighbour REACHABLE vẫn chưa chứng minh mạng phía sau router hoạt động.

Không xóa neighbour hoặc route để làm lại quan sát khi chưa có giả thuyết và quyền thay đổi.

## 6. Nhiều default route: ưu tiên không đồng nghĩa giám sát đường truyền

### 6.1. Tình huống B: hai uplink có thứ tự ưu tiên

Đây là tình huống độc lập với mạng chuyên dụng ở phần 4. Giả sử cả hai interface đều có gateway cho đường ra chung:

```text
default via 192.0.2.1 dev enp1s0 metric 100
default via 198.51.100.1 dev enp2s0 metric 600
```

Nếu cùng họ IP, cùng bảng và các điều kiện khác không thay đổi phép chọn, đường metric 100 được ưu tiên.

Không phải mỗi request sẽ đi luân phiên giữa hai đường. Cũng không phải hai tốc độ đường truyền tự được cộng lại. Thiết kế multipath, cân bằng tải và bonding có cơ chế riêng, không phát sinh chỉ vì có hai dòng default với metric khác nhau.

### 6.2. Route ưu tiên còn tồn tại nhưng upstream đã hỏng

Giả sử Ethernet vẫn có carrier, gateway vẫn còn trên link, nhưng nhà mạng phía sau gateway gặp sự cố. Default metric 100 có thể vẫn được xem là route phù hợp. Kernel không tự biết mọi đích Internet phía sau đã mất chỉ từ thuộc tính metric.

Cơ chế DHCP, NetworkManager, networkd, thiết bị upstream hoặc phần mềm giám sát có thể quản lý vòng đời route theo điều kiện riêng. Tuy vậy không được suy rằng hai default tĩnh tự chứa health check đầu-cuối.

Đường dự phòng thực tế cần xác định:

- Dùng tín hiệu nào để xác nhận đường chính không đáp ứng mục tiêu.
- Ai rút, thay hoặc điều chỉnh route.
- Cửa sổ và điều kiện phục hồi đường chính.
- Cách xử lý các kết nối đang tồn tại.
- Tác động tới nguồn, NAT và phiên ứng dụng.

### 6.3. Đổi đường không bảo đảm giữ kết nối cũ

Một kết nối TCP đang dùng địa chỉ nguồn của uplink A có thể không sống tiếp khi gói được đưa ra uplink B. Nhà cung cấp B có thể không chấp nhận nguồn A, NAT có trạng thái khác và đường về có thể không hợp lệ.

Do đó cần phân biệt:

```text
lookup mới chọn được đường khác
khác với
kết nối ứng dụng cũ tiếp tục không gián đoạn
```

Không dùng một lần route get sau khi đổi metric để chứng minh failover hoàn chỉnh. Cần phép kiểm tra phiên mới, phiên đang chạy và yêu cầu ứng dụng theo kế hoạch của hệ thống.

### 6.4. Không biến hai card cùng subnet thành uplink độc lập mặc định

Hai interface cùng một prefix trên host có thể làm việc chọn đường, nguồn và ARP trở nên khó đọc. Thêm nhiều default không tự giải quyết các quan hệ đó.

Nếu mục tiêu là dư thừa link hoặc gom băng thông, cần thiết kế đúng ở host và switch, chẳng hạn bond theo chế độ phù hợp. Nếu mục tiêu là tách mạng, dùng địa chỉ/prefix và topology phù hợp. Bài này không dùng hai card cùng subnet làm cách đơn giản để “nhân đôi đường đi”.

## 7. Nguồn của gói và đường về quan trọng thế nào?

### 7.1. Nguồn được chọn khác nguồn đã có từ trước

Với một kết nối mới chưa bind nguồn, kernel có thể chọn địa chỉ nguồn phù hợp với quyết định route và các quy tắc lựa chọn nguồn. Trường `src` của route/route get giúp quan sát câu trả lời trong điều kiện đó.

Với một gói trả lời cho kết nối tới địa chỉ `198.51.100.10`, địa chỉ local của kết nối thường đã xác định. Câu hỏi định tuyến lúc này phải xét nguồn đó, không chỉ hỏi “default nào nhỏ nhất”.

Đây là lý do máy hai uplink có thể nhận được yêu cầu qua B nhưng trả lời dự kiến qua A nếu chỉ có một default và không có chính sách phù hợp.

### 7.2. Một ví dụ đường đi bất đối xứng

```text
Client -> uplink B -> 198.51.100.10 trên Ubuntu
Ubuntu chọn default A cho phản hồi có nguồn 198.51.100.10
Phản hồi -> uplink A -> ?
```

Đường bất đối xứng không luôn là lỗi tự thân. Một số mạng cho phép nó; những mạng khác có kiểm tra nguồn, firewall có trạng thái hoặc NAT làm giao tiếp thất bại.

Không tắt firewall hoặc reverse path filtering chỉ vì phát hiện hai chiều khác interface. Trước hết xác định topology, nguồn hợp lệ và chính sách dự kiến.

### 7.3. Reverse path filtering là một điều kiện có thể liên quan

Để quan sát cấu hình IPv4 trên các interface thật đã xác định:

```text
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.TEN_INTERFACE.rp_filter
```

Ở đây `TEN_INTERFACE` là chỗ thay thế. Giá trị strict có kiểm tra đường ngược theo interface tốt nhất; loose kiểm tra khả năng có đường tới nguồn theo ngữ nghĩa giao diện. Giá trị áp dụng còn liên quan thiết lập `all` và interface. [Kernel: rp_filter](https://docs.kernel.org/networking/ip-sysctl.html#rp-filter).

Bài không yêu cầu đổi các giá trị này. Chúng chỉ là một hướng điều tra khi chính sách đa đường và kiểm tra nguồn không phù hợp. Không xem “đặt 0” là cách sửa tổng quát cho mọi máy nhiều card.

### 7.4. Route đúng ở máy này chưa đủ cho toàn tuyến

Router phía sau cần có đường về tới nguồn. Firewall và thiết bị NAT cần cho phép cùng luồng theo thiết kế. Một địa chỉ private hoặc địa chỉ thuộc một uplink không tự được nhà mạng khác chấp nhận.

Một báo cáo cần tách:

- Lookup local chọn đúng theo yêu cầu.
- Gateway/next hop có thể tới được.
- Thiết bị trung gian biết cách chuyển tiếp và trả về.
- Kết nối ứng dụng được xác minh.

Không gom bốn lớp đó vào một nhãn “routing OK”.

## 8. Policy routing theo nguồn: chọn bảng trước khi chọn route

### 8.1. Đọc rule trước

```bash
ip -4 rule show
```

Một chính sách cơ bản có:

```text
0:      from all lookup local
32766:  from all lookup main
32767:  from all lookup default
```

Rule được xét theo số ưu tiên tăng dần; số nhỏ hơn được xét trước. Selector có thể khớp nguồn, đích hoặc các thuộc tính khác. Một lookup không tìm được kết quả thích hợp có thể tiếp tục theo rule sau; các action/route đặc biệt cũng có ngữ nghĩa riêng. [ip-rule(8)](https://man7.org/linux/man-pages/man8/ip-rule.8.html).

Tên bảng `default` trong rule không phải chính dòng default route trong main.

### 8.2. Hai bảng cho hai địa chỉ nguồn

Trong mô hình hai uplink B, có thể đặt:

```text
1000: from 192.0.2.10/32 lookup 100
1010: from 198.51.100.10/32 lookup 200
```

Bảng 100 phục vụ nguồn A:

```text
192.0.2.0/24 dev enp1s0 scope link src 192.0.2.10
198.51.100.0/24 dev enp2s0 scope link src 198.51.100.10
default via 192.0.2.1 dev enp1s0
```

Bảng 200 phục vụ nguồn B:

```text
192.0.2.0/24 dev enp1s0 scope link src 192.0.2.10
198.51.100.0/24 dev enp2s0 scope link src 198.51.100.10
default via 198.51.100.1 dev enp2s0
```

Ví dụ đưa cả hai route trực tiếp vào mỗi bảng để lookup tới các mạng local không bị default riêng nuốt mất. Trong mạng thật, còn phải đưa đủ các route nội bộ, quản trị, VPN hoặc ngoại lệ mà nguồn đó cần.

Một bảng chỉ có default có thể được tra thành công cho cả đích mà bạn dự kiến đi qua mạng nội bộ khác. Đừng mặc định kernel sẽ quay về main để tìm route cụ thể hơn nếu bảng được chọn sớm đã có một default giải quyết lookup.

### 8.3. So ba câu hỏi

```bash
ip -4 route get 203.0.113.80 from 192.0.2.10
ip -4 route get 203.0.113.80 from 198.51.100.10
ip -4 route get 203.0.113.80
```

Theo mô hình:

| Điều kiện | Bảng/đường dự kiến |
| --- | --- |
| Nguồn A | Bảng 100, default A |
| Nguồn B | Bảng 200, default B |
| Chưa ràng buộc nguồn | Cần xét rule và default chung; không tự giả định chọn đều A/B |

Rule theo nguồn không tự chọn nguồn B cho mọi ứng dụng mới. Nó phát huy khi nguồn đó là điều kiện của gói/phép tra. Với ứng dụng không bind nguồn, phải hiểu cả quá trình lựa chọn nguồn và đường chung.

Nếu cần xem một phép tra lại sau khi công cụ chọn nguồn, tùy chọn `connected` của route get có ngữ nghĩa riêng được mô tả trong man page. Không nhầm việc đưa thêm điều kiện với một phép đo không ràng buộc ban đầu.

### 8.4. Ưu tiên rule phải rõ và không xung đột

Dùng số bảng và priority được quản trị trong phạm vi hệ thống; 100/200 và 1000/1010 chỉ là số mẫu. Chúng có thể đã được VPN hoặc công cụ khác dùng.

Không thêm rule cùng priority rồi dựa vào thứ tự ngẫu nhiên. Trước khi thay, ghi toàn bộ rule và các bảng liên quan, xác định chủ sở hữu cấu hình và lệnh hoàn tác chính xác.

Trong bài thực hành namespace mới, các số này được dùng vì đã biết trạng thái khởi tạo. Không chép lệnh thêm rule vào host đang vận hành mà chưa kiểm tra.

## 9. IPv6 phải được đánh giá riêng

Một máy có thể có đường mặc định IPv4 qua Ethernet và đường mặc định IPv6 qua một interface khác. Ứng dụng có cả địa chỉ A/AAAA có thể chọn đích/họ IP theo logic riêng, làm người quan sát tưởng rằng cùng một tên “đi sai card”.

Các lệnh cần có:

```bash
ip -6 address show
ip -6 rule show
ip -6 route show table main
ip -6 route get 2001:db8:20::80
```

Đích mẫu thuộc prefix tài liệu. Lookup không gửi gói thử; không dùng địa chỉ đó để đo Internet.

### 9.1. Default IPv6 có thể qua gateway link-local

Ví dụ:

```text
default via fe80::1 dev enp1s0 proto ra metric 100 pref medium
```

Giữ cả gateway và interface. `fe80::1` có thể xuất hiện trên nhiều link; chỉ ghi địa chỉ gateway thiếu phạm vi cần thiết.

Route preference, lifetime và chính sách địa chỉ nguồn cũng quan trọng. Không rút mọi tình huống IPv6 về phép so metric đơn giản của một bảng IPv4.

### 9.2. DHCPv6 không tự đồng nghĩa có default router

Một máy nhận IPv6 qua một cơ chế không có nghĩa default route được cung cấp cùng cách với DHCPv4. Router Advertisement thường có vai trò quan trọng đối với default IPv6.

Vì vậy, thay đổi `dhcp4-overrides` hoặc bỏ route IPv4 không giải quyết mặc nhiên chính sách RA/IPv6. Đọc trạng thái riêng và dùng tùy chọn đúng phiên bản/renderer.

### 9.3. Địa chỉ có scope global chưa chứng minh nguồn hợp lệ ra mọi uplink

Nguồn IPv6 phải phù hợp topology và chính sách mạng. Không dùng địa chỉ thuộc prefix của đường A qua B rồi cho rằng IPv6 không cần NAT nên sẽ luôn hoạt động.

Giữ kiểm tra đường về và filtering tương tự về nguyên tắc, đồng thời dùng ngữ nghĩa riêng của IPv6 thay vì thay tên địa chỉ trong lệnh IPv4 một cách máy móc.

## 10. Định tuyến host và chuyển tiếp giữa interface là hai nhiệm vụ

Có hai interface và hai route không biến Ubuntu thành router cho các máy khác. Lưu lượng do chính host tạo khác với gói được nhận ở một interface và cần chuyển qua interface khác.

Có thể đọc trạng thái IPv4 forwarding:

```bash
sysctl net.ipv4.ip_forward
```

Giao diện này điều khiển chuyển tiếp IPv4 giữa interface theo ngữ nghĩa kernel. [Kernel: ip_forward](https://docs.kernel.org/networking/ip-sysctl.html).

Bài không bật forwarding, NAT hoặc cấu hình firewall để làm router. Nếu mục tiêu là cho máy trong mạng A đi qua Ubuntu ra B, đó là thiết kế riêng cần đủ:

- Địa chỉ và route của các máy hai phía.
- Chính sách forwarding.
- Quy tắc firewall cho chuyển tiếp.
- Route trở về hoặc NAT theo kiến trúc.
- Ngân sách, bảo mật và giám sát phù hợp.

Một lần route get local không xác nhận tất cả các điều kiện chuyển tiếp đó. Khi dùng `iif` để hỏi lookup cho gói giả định đi vào, bạn đang đặt một câu hỏi khác, nhưng vẫn chưa gửi gói thật hoặc kiểm tra firewall toàn tuyến.

## 11. Biểu diễn mục tiêu định tuyến bằng Netplan

Trước khi sửa, xác định interface đang do thành phần nào quản lý và nguồn cấu hình thuộc ai. Ubuntu có thể dùng networkd, NetworkManager, cloud-init hoặc một hệ thống quản lý khác. Không đổi renderer của máy chỉ vì ví dụ sử dụng networkd.

Các YAML dưới đây là mẫu học tập cho một VM mới với tên interface và mạng được chuẩn bị tương ứng. Chúng không phải tệp để thả nguyên vào máy đang SSH. Cần giữ các thiết lập hợp lệ khác và tránh cấu hình trùng với tệp đang có.

### 11.1. Mẫu một uplink và một mạng chuyên dụng

Tương ứng tình huống A:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
    enp2s0:
      dhcp4: false
      addresses:
        - 198.51.100.10/24
      routes:
        - to: 203.0.113.0/24
          via: 198.51.100.1
          metric: 500
```

Mục tiêu ở đây:

- Đường mặc định IPv4 duy nhất qua enp1s0.
- Route cụ thể tới mạng ứng dụng qua enp2s0.
- Các địa chỉ/prefix tạo điều kiện cho route trực tiếp phù hợp.
- Không thiết lập DNS hoặc thay chính sách IPv6 trong mẫu này.

Ví dụ dùng `routes: to: default`; các khóa `gateway4/gateway6` đã được tài liệu Netplan đánh dấu deprecated. Các lựa chọn route, bảng và policy được mô tả trong tham chiếu YAML. [Netplan: routing](https://netplan.readthedocs.io/en/stable/netplan-yaml/#routing).

Không thêm `on-link: true` chỉ để bỏ qua lỗi gateway sai. Tùy chọn này chỉ phù hợp khi topology thực sự cho phép coi next hop nằm trực tiếp trên link, chẳng hạn một thiết kế provider cụ thể. Nó không làm một gateway không có trên mạng bỗng xuất hiện.

### 11.2. Hai interface nhận DHCP với metric khác nhau

Nếu mục tiêu là ưu tiên đường A giữa hai interface nhận DHCPv4, một mẫu riêng là:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp4-overrides:
        route-metric: 100
    enp2s0:
      dhcp4: true
      dhcp4-overrides:
        route-metric: 600
```

`route-metric` điều chỉnh metric mặc định của các route tự thêm theo cơ chế tương ứng. Không nên hiểu nó chỉ là một khóa gán số cho default mà không ảnh hưởng route DHCP khác.

Cần đọc lại route thực tế sau khi nhận cấu hình: DHCP server có thể cấp thêm route; một route cụ thể hơn vẫn có vai trò riêng. Hai default được nhận không tự tạo health check như đã phân biệt ở phần 6. [Netplan: DHCP overrides](https://netplan.readthedocs.io/en/stable/netplan-yaml/#dhcp-overrides).

Nếu cả `dhcp4` và `dhcp6` được bật với networkd, yêu cầu đối với các khóa override giữa hai họ có thể có ràng buộc theo phiên bản. Ví dụ đang chỉ trình bày DHCPv4; đừng mở rộng sang DHCPv6 bằng cách chép thiếu các điều kiện của backend.

### 11.3. Interface DHCP chỉ cần địa chỉ, không nhận route từ server

Mẫu:

```yaml
enp2s0:
  dhcp4: true
  dhcp4-overrides:
    use-routes: false
```

Đây là một phần trong cấu trúc `ethernets`, không phải toàn tệp độc lập.

`use-routes: false` bỏ các route nhận từ DHCP theo ngữ nghĩa tùy chọn, không chỉ bỏ default. Nếu DHCP còn cấp route quan trọng tới mạng nội bộ, bạn phải mô tả route cần thiết theo cách phù hợp.

Không xem khóa này là công tắc “không bao giờ dùng interface”: địa chỉ và route trực tiếp vẫn có thể tồn tại theo cấu hình của interface. Nó cũng không tự tắt DNS nhận từ DHCP hoặc default IPv6 qua RA; đó là chính sách khác.

### 11.4. Mẫu nguồn A đi gateway A, nguồn B đi gateway B

Mẫu riêng cho tình huống B. Bảng main giữ default A để có đường chung cho kết nối chưa ràng buộc nguồn; hai bảng riêng phục vụ các nguồn đã được xác định.

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.10/24
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
        - to: 192.0.2.0/24
          scope: link
          table: 100
        - to: 192.0.2.0/24
          scope: link
          table: 200
        - to: default
          via: 192.0.2.1
          table: 100
      routing-policy:
        - from: 192.0.2.10/32
          table: 100
          priority: 1000
    enp2s0:
      dhcp4: false
      addresses:
        - 198.51.100.10/24
      routes:
        - to: 198.51.100.0/24
          scope: link
          table: 100
        - to: 198.51.100.0/24
          scope: link
          table: 200
        - to: default
          via: 198.51.100.1
          table: 200
      routing-policy:
        - from: 198.51.100.10/32
          table: 200
          priority: 1010
```

Mẫu này chỉ bao phủ các mạng đã mô tả. Nếu có mạng quản trị hoặc ứng dụng phía sau một router, cần thêm route đúng vào các bảng sẽ được dùng; không được giả định main tự bổ sung mọi ngoại lệ.

Netplan hỗ trợ `routing-policy` theo nguồn/bảng và priority tường minh. Cần kiểm tra tính năng của phiên bản và renderer; các priority nên duy nhất, có chủ đích. [Netplan: routing-policy](https://netplan.readthedocs.io/en/stable/netplan-yaml/#routing).

Đừng dùng mẫu này như cơ chế cân bằng tải cho mọi kết nối mới. Nó mô tả lựa chọn bảng khi nguồn khớp.

## 12. Áp dụng cấu hình trên VM hoặc máy được quản trị

Phần này mô tả một quy trình thay đổi bền vững, không phải bước bắt buộc để hoàn thành lab namespace. Chỉ thực hiện khi tên interface, địa chỉ, gateway và quyền quản lý mạng đều đã được xác định.

### 12.1. Chuẩn bị khả năng phục hồi

Trước khi thay route của máy đang truy cập từ xa:

- Có console VM hoặc đường quản trị độc lập đã được kiểm tra.
- Lưu nội dung gốc của đúng các nguồn cấu hình sẽ sửa.
- Ghi snapshot địa chỉ, rule và các bảng liên quan.
- Xác định đường đang mang phiên quản trị và đường về cần giữ.
- Chuẩn bị việc khôi phục tệp lẫn trạng thái áp dụng.
- Chọn thời gian thay đổi và các endpoint xác minh phù hợp.

Một snapshot route không thay cho sao lưu nguồn cấu hình. Một tệp Netplan đã được sao lưu cũng chưa tự đưa runtime trở lại khi có sự cố.

Không dùng reboot làm bước thử đầu tiên khi chưa biết tệp trên đĩa đang đúng hay sai.

### 12.2. Hiểu cấu hình hợp nhất

Netplan có thể đọc nhiều nguồn dưới các thư mục chuẩn; tệp cùng tên ở vị trí ưu tiên cao hơn có thể che tệp khác, còn tệp khác tên được hợp nhất theo thứ tự. Danh sách như routes có thể được nối thêm thay vì tự thay toàn bộ.

Vì thế thêm một tệp mang tên `99-routing.yaml` chưa chắc xóa các route cũ khỏi mô hình hợp nhất. Cần sửa đúng nguồn do quy trình quản trị chọn và xem cấu hình hợp nhất liên quan trước khi áp dụng.

Không in hoặc chia sẻ toàn bộ cấu hình có mật khẩu Wi-Fi/khóa VPN khi chỉ cần xem route của hai Ethernet. Giữ phạm vi đọc phù hợp với mục đích.

### 12.3. Kiểm tra cú pháp và sinh cấu hình backend

Trong một hệ thống đã khởi động đầy đủ, sau khi chỉnh đúng nguồn:

```bash
sudo netplan generate
```

Lệnh sinh cấu hình backend từ YAML và thực hiện các kiểm tra tương ứng; ở cách chạy tương tác thông thường đó, nó chưa áp cấu hình sinh ra lên mạng đang chạy. Tuy vậy nó ghi dữ liệu được sinh, nên không gọi là thao tác chỉ đọc. [Netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Generate thành công không xác nhận gateway có thật hoặc đường về hợp lệ. Nó cũng không thay một phép kiểm tra kết nối ứng dụng.

Nếu báo xung đột default, lỗi YAML hoặc backend không hỗ trợ, giải quyết nguồn cấu hình trước. Không che lỗi bằng cách bỏ policy cần thiết hoặc bật on-link tùy tiện.

### 12.4. Thử với cửa sổ xác nhận

Nếu phiên bản và cấu hình hỗ trợ:

```bash
sudo netplan try --timeout 120
```

Lệnh thực sự áp thử cấu hình và chờ xác nhận; nếu không được xác nhận trong cửa sổ, nó cố khôi phục cấu hình cũ. Trong một terminal/console khác, kiểm tra địa chỉ, rule, route và các kết nối cần giữ rồi mới xác nhận theo giao diện của lệnh.

Không coi cơ chế rollback là bảo đảm không bao giờ mất kết nối. Tài liệu Netplan yêu cầu kiểm tra việc khôi phục thực sự sau timeout/hủy, nhất là các caveat liên quan thiết bị ảo. [Netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

Trước khi reboot sau một lần thử bị hủy, phải xác nhận tệp cấu hình trên đĩa cũng đã ở trạng thái mong muốn. Runtime có thể đã trở lại nhưng YAML thử vẫn cần được xử lý theo quy trình.

### 12.5. Đọc lại trạng thái hữu hiệu

```bash
ip -br address show
ip -4 rule show
ip -4 route show table main
ip -4 route show table 100
ip -4 route show table 200
```

Chỉ dùng bảng 100/200 nếu chúng thuộc thiết kế đã áp. Sau đó chạy các route get đã viết trước với đích/nguồn đại diện.

Bộ kiểm tra cần có ít nhất:

- Đích trên từng mạng trực tiếp.
- Đích qua route cụ thể.
- Đích cần default.
- Đường quản trị và nguồn của phiên trả lời.
- IPv6 nếu dịch vụ sử dụng.
- Kết nối ứng dụng được phép xác minh.

Không xác nhận chỉ vì một website bất kỳ mở được; website có thể dùng họ IP hoặc đường khác với dịch vụ cần bảo vệ.

### 12.6. Hoàn tác đúng phạm vi

Khôi phục đúng các nguồn YAML đã thay và áp lại bằng cơ chế quản trị đã chuẩn bị, rồi đọc runtime và kiểm tra endpoint. Không xóa mọi tệp Netplan hoặc flush mọi bảng route để quay lại.

Nếu hệ thống được cloud-init hoặc công cụ quản lý tự động ghi cấu hình, cập nhật/hoàn tác tại nguồn quản lý phù hợp. Một sửa tay tạm thời có thể bị ghi đè trong chu kỳ sau.

Không nhầm “route runtime đã xóa” với “policy đã được rút bền vững”. DHCP, RA hoặc dịch vụ quản lý có thể thêm lại nó theo nguồn cấu hình còn tồn tại.

## 13. Lab lookup trong network namespace riêng

Lab này tạo hai interface dummy bên trong một namespace mới. Không đưa card vật lý hoặc veth nối host vào namespace. Các gateway là địa chỉ giả định để kiểm tra route; không có router thật phía sau dummy.

Vì vậy kết quả cần đạt là quyết định lookup, không phải ping thành công. Không bật forwarding, không tạo NAT, không chạy DHCP và không thay route của namespace host.

### 13.1. Điều kiện và tên dành riêng

Dùng VM Ubuntu do bạn quản trị với iproute2 và quyền tạo network namespace/dummy interface. Trong môi trường container bị hạn chế, có thể không có quyền; khi đó dùng bảng số liệu thay vì tìm cách bỏ hạn chế.

Tên dùng xuyên lab:

```text
namespace: routelearn7
interface: uplink0
interface: uplink1
table:     200 trong namespace mới
priority:  1000 trong namespace mới
```

Kiểm tra:

```bash
ip -Version
ip netns list
```

Nếu đã có namespace tên `routelearn7`, không sửa hoặc xóa nó khi chưa biết thuộc ai. Chọn tên mới và thay nhất quán, hoặc chỉ tiếp tục với lần thử cũ của chính bạn sau khi đã xác nhận và dọn đúng phạm vi.

Chụp route host trước để có điểm đối chiếu:

```bash
ip -4 rule show
ip -4 route show table main
```

### 13.2. Tạo namespace rồi tạo link bên trong

```bash
sudo ip netns add routelearn7
```

Chỉ tiếp tục nếu lệnh thành công. Mọi lệnh thay link/address/route sau đây đều phải giữ `-n routelearn7`; bỏ phần này sẽ đổi phạm vi sang namespace hiện tại.

```bash
sudo ip -n routelearn7 link set dev lo up
sudo ip -n routelearn7 link add uplink0 type dummy
sudo ip -n routelearn7 link add uplink1 type dummy
sudo ip -n routelearn7 link set dev uplink0 up
sudo ip -n routelearn7 link set dev uplink1 up
sudo ip -n routelearn7 address add 192.0.2.10/24 dev uplink0
sudo ip -n routelearn7 address add 198.51.100.10/24 dev uplink1
```

Nếu bất kỳ bước nào lỗi, dừng chuỗi phụ thuộc, ghi thông báo và kiểm tra. Không tạo interface cùng tên ở host để thay thế.

Network namespace có thiết bị và route riêng; `ip -n` chọn namespace đã được đặt tên cho thao tác. [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html).

Đọc lại:

```bash
sudo ip -n routelearn7 -br address show
sudo ip -n routelearn7 -4 rule show
sudo ip -n routelearn7 -4 route show table main
```

Hai route trực tiếp từ địa chỉ/prefix là nền để dùng các next hop cùng link trong lab. Dummy có thể hiển thị state UNKNOWN dù được bật; ở đây nó không mô phỏng carrier hay mạng vật lý thật.

### 13.3. Thêm hai default và một route cụ thể

```bash
sudo ip -n routelearn7 -4 route add default     via 192.0.2.1 dev uplink0 metric 100

sudo ip -n routelearn7 -4 route add default     via 198.51.100.1 dev uplink1 metric 600

sudo ip -n routelearn7 -4 route add 203.0.113.0/25     via 198.51.100.1 dev uplink1 metric 500
```

Không cần có gateway thật để kernel ghi một route có next hop được coi là trên link trong mô hình này. Điều đó chính là lý do “thêm route thành công” chưa chứng minh đường truyền hoạt động.

Xem:

```bash
sudo ip -n routelearn7 -4 route show table main
```

### 13.4. Viết dự đoán trước khi chạy get

| Đích | Dự đoán trong pha này |
| --- | --- |
| `192.0.2.99` | Direct uplink0 |
| `198.51.100.99` | Direct uplink1 |
| `203.0.113.10` | Route /25 qua gateway uplink1 |
| `203.0.113.200` | Ngoài /25, default uplink0 metric 100 |

Kiểm tra:

```bash
sudo ip -n routelearn7 -4 route get 192.0.2.99
sudo ip -n routelearn7 -4 route get 198.51.100.99
sudo ip -n routelearn7 -4 route get 203.0.113.10
sudo ip -n routelearn7 -4 route get 203.0.113.200
```

Ghi đích, via nếu có, dev và src trả về. Không cần đầu ra giống từng ký tự với phiên bản khác, nhưng phải giải thích được những trường quyết định.

Không ping các đích này trong lab. Dummy không cung cấp peer thật; thất bại truyền dữ liệu không giúp kiểm tra rule đã được hiểu đúng hay chưa.

### 13.5. Thêm prefix cụ thể hơn có metric lớn hơn

```bash
sudo ip -n routelearn7 -4 route add 203.0.113.64/26     via 192.0.2.254 dev uplink0 metric 900
```

Hai phép tra:

```bash
sudo ip -n routelearn7 -4 route get 203.0.113.10
sudo ip -n routelearn7 -4 route get 203.0.113.80
```

Địa chỉ 80 thuộc block 64–127, nên khớp cả `/26` và `/25`. Trong bảng main của lab, `/26` qua uplink0 được ưu tiên vì cụ thể hơn dù metric 900 lớn hơn 500.

Địa chỉ 10 không khớp `/26` đó; vẫn dùng `/25` qua uplink1.

Giữ phép tính CIDR trong bản ghi để không chỉ ghi nhớ đầu ra.

### 13.6. Rút route chính để xem lựa chọn dự phòng của lookup

Chỉ rút default vừa tạo trong namespace lab, bằng các thuộc tính rõ ràng:

```bash
sudo ip -n routelearn7 -4 route del default     via 192.0.2.1 dev uplink0 metric 100

sudo ip -n routelearn7 -4 route get 203.0.113.200
```

Kỳ vọng lookup chọn default còn lại qua `198.51.100.1 dev uplink1`.

Khôi phục ngay route chính của lab:

```bash
sudo ip -n routelearn7 -4 route add default     via 192.0.2.1 dev uplink0 metric 100

sudo ip -n routelearn7 -4 route get 203.0.113.200
```

Pha này xác nhận lookup thay đổi khi một route bị rút rồi khôi phục. Nó không mô phỏng lỗi upstream, không kiểm tra tự động phát hiện sự cố và không chứng minh phiên TCP sống qua failover.

Không dùng `route flush` hoặc hạ card host để tạo hiệu ứng tương tự.

## 14. Mở rộng lab: một rule nguồn chọn bảng riêng

Pha này tiếp tục trong đúng namespace mới. Bảng main vẫn có default A/B, route `/25` và `/26` của phần trước.

Mục tiêu mới:

> Gói đã có nguồn 198.51.100.10 dùng bảng 200. Bảng đó có route trực tiếp cho hai mạng local và default qua uplink1.

### 14.1. Tạo bảng có đủ đường trực tiếp

```bash
sudo ip -n routelearn7 -4 route add table 200 192.0.2.0/24     dev uplink0 scope link src 192.0.2.10

sudo ip -n routelearn7 -4 route add table 200 198.51.100.0/24     dev uplink1 scope link src 198.51.100.10

sudo ip -n routelearn7 -4 route add table 200 default     via 198.51.100.1 dev uplink1
```

Xác nhận bảng trước khi thêm rule:

```bash
sudo ip -n routelearn7 -4 route show table 200
```

Số bảng là cách nhận diện, không yêu cầu phải sửa tệp tên bảng của host để dùng số này. Lab không ghi `/etc/iproute2/rt_tables`.

### 14.2. Thêm rule với nguồn /32 và priority rõ ràng

```bash
sudo ip -n routelearn7 -4 rule add priority 1000     from 198.51.100.10/32 lookup 200

sudo ip -n routelearn7 -4 rule show
```

Rule local priority 0 vẫn được xét trước. Rule nguồn nằm trước main 32766 trong môi trường cơ bản của lab.

Nếu output không đúng cấu trúc đã dự kiến, dừng và đọc lại thay vì thêm rule thứ hai với cùng priority.

### 14.3. So cùng đích với hai nguồn

```bash
sudo ip -n routelearn7 -4 route get 203.0.113.80 from 192.0.2.10
sudo ip -n routelearn7 -4 route get 203.0.113.80 from 198.51.100.10
```

| Nguồn | Kết quả dự kiến |
| --- | --- |
| 192.0.2.10 | Không khớp rule nguồn B; main có /26 qua uplink0 |
| 198.51.100.10 | Khớp rule 1000; bảng 200 giải quyết bằng default uplink1 |

Đây là điểm phân biệt giữa chọn bảng và chọn prefix bên trong bảng. Với nguồn B, default bảng 200 không được so trực tiếp với `/26` của main như hai route trong cùng một bảng.

Thêm một phép tra tới mạng local:

```bash
sudo ip -n routelearn7 -4 route get 192.0.2.99 from 198.51.100.10
```

Bảng 200 có route trực tiếp tới `192.0.2.0/24`, nên không đưa đích này qua gateway default B. Nguồn của câu hỏi vẫn là nguồn bạn đã chỉ rõ; trường `src` ưu tiên trên route không phải lệnh đổi nguồn đã được ràng buộc.

Trong mạng thật, liệu nguồn đó được chấp nhận trên link A hay không còn là chính sách/topology. Lab chỉ xác nhận lookup, không xác minh đường về.

### 14.4. Rút rule để thấy sự thay đổi

```bash
sudo ip -n routelearn7 -4 rule del priority 1000     from 198.51.100.10/32 lookup 200

sudo ip -n routelearn7 -4 route get 203.0.113.80 from 198.51.100.10
```

Khi rule nguồn không còn, main lại có cơ hội được xét và `/26` qua uplink0 có thể giải quyết phép tra trong mô hình lab.

Các route ở bảng 200 có thể vẫn tồn tại nhưng không còn được rule vừa xóa chọn cho câu hỏi đó. “Tạo bảng” và “có rule dùng bảng” là hai điều khác nhau.

Không cần flush bảng để giải thích. Cuối lab, xóa namespace sẽ rút toàn bộ các đối tượng chỉ tồn tại trong phạm vi đó.

## 15. Dọn namespace và xác nhận phạm vi host

Trước khi xóa, đọc đúng namespace:

```bash
sudo ip -n routelearn7 -br link show
sudo ip -n routelearn7 -4 rule show
sudo ip -n routelearn7 -4 route show table all
sudo ip netns pids routelearn7
```

Lab này không khởi chạy chương trình nền lâu dài trong namespace. Nếu lệnh pids có PID bất ngờ, xác định chủ sở hữu và lý do trước khi dọn. Không kill hàng loạt PID chỉ vì cùng xuất hiện ở đó.

Sau khi xác nhận namespace chính là đối tượng mới của bài và không có công việc khác:

```bash
sudo ip netns delete routelearn7
ip netns list
```

Chỉ xóa đúng tên, không dùng `ip -all netns delete`.

Đối chiếu route host:

```bash
ip -4 rule show
ip -4 route show table main
```

Các lệnh của lab không chủ đích thay route host. Tuy vậy DHCP, VPN hoặc phần mềm khác có thể thay trạng thái host trong thời gian đó, nên một chênh lệch cần được điều tra theo nguồn và thời điểm; không tự ghi đè route host cho giống snapshot cũ.

Namespace có vòng đời riêng: nếu còn tiến trình/tham chiếu, việc bỏ tên không nhất thiết xóa ngay mọi tài nguyên theo cách người dùng đang hình dung. Đó là lý do kiểm tra pids và tránh chạy công việc không thuộc lab bên trong. Không chuyển card vật lý vào namespace rồi dùng bước xóa này như một cách hoàn tác đơn giản.

## 16. Bộ dữ liệu để luyện chẩn đoán đa interface

Mỗi tình huống dưới đây độc lập.

### Tình huống 1 — Default đúng nhưng mạng ứng dụng đi sai đường

Dữ kiện:

```text
enp1s0: 192.0.2.10/24
enp2s0: 198.51.100.10/24
main chỉ có các route trực tiếp và default via 192.0.2.1
Mạng ứng dụng 203.0.113.0/24 thực sự nằm sau 198.51.100.1
Lookup 203.0.113.80 chọn enp1s0
```

Nhận định: theo dữ liệu, thiếu route phù hợp để biểu diễn đường tới mạng ứng dụng. Default hiện hành không tự biết router ở interface phụ dẫn tới mạng đó.

Giải pháp thiết kế có thể là route cụ thể qua B, sau khi xác nhận topology và đường về. Không cần đổi default toàn máy chỉ để một prefix ứng dụng đi B.

### Tình huống 2 — Đường chính hỏng sau gateway nhưng metric không đổi

Dữ kiện:

```text
default A metric 100 vẫn còn
default B metric 600 vẫn còn
Link A vẫn UP, gateway A cùng link vẫn phản hồi
Dịch vụ phía upstream A không tới được
```

Nhận định: thứ tự route không phải health check upstream. Cần xác định cơ chế phát hiện và điều khiển failover, không chỉ thêm metric thứ ba.

Một lookup mới vẫn chọn A là kết quả phù hợp khi route còn được xem là tốt theo những điều kiện kernel có.

### Tình huống 3 — Nhận qua B, phản hồi dự kiến qua A

Dữ kiện:

```text
Dịch vụ nhận trên 198.51.100.10
Main default chỉ qua A
Lookup với from 198.51.100.10 chọn A
Chưa có policy theo nguồn
```

Nhận định: có đầu mối về lựa chọn đường ra cho nguồn B khác thiết kế mong muốn. Cần kiểm tra chính sách nhà mạng, đường về và rule/bảng phù hợp; chưa đủ để quy mọi lỗi cho rp_filter.

Thêm rule nguồn có thể là một phần giải pháp, nhưng phải có đủ route trong bảng và được xác minh bằng kết nối ứng dụng có kiểm soát.

### Tình huống 4 — VPN có rule trước main

Dữ kiện:

```text
Rule priority 1000 chọn bảng VPN theo selector liên quan
Bảng VPN có default hoặc prefix rộng giải quyết lookup
Main có một route cụ thể hơn nhưng không được đi tới trong lần tra đó
```

Nhận định: cần phân tích thứ tự chính sách, không chỉ longest prefix của main. Không xóa rule VPN để ép bảng mẫu thắng.

### Tình huống 5 — Tên miền có IPv4 và IPv6

Dữ kiện:

```text
IPv4 mặc định qua enp1s0
IPv6 mặc định qua enp2s0
Ứng dụng kết nối một địa chỉ IPv6 của tên miền
Người quản trị mới chỉ đọc ip -4 route
```

Nhận định: dữ liệu IPv4 chưa giải thích kết nối đó. Cần giữ địa chỉ đích thực tế, họ IP và tra IPv6. Không suy “metric IPv4 bị bỏ qua” khi transport đang đi bằng IPv6.

### Tình huống 6 — Thêm on-link nhưng gateway không tồn tại

Dữ kiện:

```text
Route được chấp nhận sau khi thêm on-link
Không có thiết bị thực sự cung cấp gateway đó trên link
Không có bằng chứng chuyển được lưu lượng
```

Nhận định: tùy chọn đã thay cách kernel chấp nhận next hop, chưa tạo gateway thật. Cần sửa topology hoặc cấu hình địa chỉ/gateway theo thiết kế.

Không ghi “route đã hoạt động” chỉ vì không còn báo invalid gateway khi thêm.

## 17. Quy trình điều tra một lựa chọn đường đi bất ngờ

### Bước 1 — Viết câu hỏi bằng đích và nguồn

Ghi địa chỉ số của đích, family, nguồn nếu socket đã ràng buộc, namespace/VRF và thời điểm. Nếu chỉ có tên miền, xác định địa chỉ thực tế mà ứng dụng đang dùng trước khi so route.

Không coi một lần lookup tới một IPv4 khác là lời giải cho lỗi IPv6 của cùng tên.

### Bước 2 — Xác nhận interface và địa chỉ thực

```bash
ip -br link show
ip -br address show
```

Đọc chi tiết các interface liên quan. Phân biệt admin UP, trạng thái hoạt động và loại interface. VPN, bridge hoặc cổng thành viên có vai trò khác card vật lý đơn giản.

Sai prefix có thể làm một đích bị coi là trực tiếp hoặc ở xa ngoài ý định. Tính CIDR trước khi thêm route để bù một cấu hình địa chỉ sai.

### Bước 3 — Đọc rule rồi các bảng được dùng

```bash
ip -4 rule show
ip -4 route show table all
```

Đổi sang `-6` khi câu hỏi là IPv6. Xác định bảng theo selector; không đọc table all thành một danh sách phẳng.

Giữ các route loại `local`, `unreachable`, `blackhole`, `prohibit` hoặc `throw` đúng ngữ nghĩa. Một rule/route có thể chủ đích không cho đi tiếp; không phải mọi dòng là đường unicast cho phép lưu lượng.

### Bước 4 — Đối chiếu lookup với điều kiện ứng dụng

Chạy route get cho đích và điều kiện đã xác định. Nếu có mark/VRF hoặc nguồn ràng buộc, không bỏ chúng mà vẫn gọi phép thử tương đương.

Không thêm `oif` chỉ để ép kết quả đi qua card mong muốn rồi coi đó là bằng chứng lựa chọn tự nhiên của kernel. Bạn đã thay điều kiện câu hỏi.

### Bước 5 — Tách routing khỏi các lớp khác

Một lựa chọn đúng vẫn cần next hop, firewall, upstream và đường về. Một kết nối bị timeout chưa tự chứng minh route sai. Một kết nối được xác nhận transport cũng chưa chứng minh DNS/TLS/ứng dụng đều đúng.

Chọn kiểm tra kế tiếp theo nơi bằng chứng đang thiếu; không sửa mọi lớp cùng lúc.

### Bước 6 — Xác định nguồn quản lý trước khi thay

Route có thể do DHCP, RA, VPN, NetworkManager, networkd, Netplan hoặc script quản trị sinh ra. Xóa runtime có thể chỉ làm nó quay lại khi lease/connection được cập nhật.

Sửa tại nguồn phù hợp và giữ cách hoàn tác. Không cạnh tranh với trình quản lý bằng một chuỗi lệnh ip lặp định kỳ khi chưa có thiết kế.

## 18. Những nhầm lẫn cần loại bỏ

| Phát biểu | Cách đọc chính xác hơn |
| --- | --- |
| “Máy có hai card thì chia đôi lưu lượng” | Cần chính sách/multipath cụ thể; số card không tự chia tải |
| “Mọi card phải có gateway” | Vai trò mạng quyết định cần default hay route cụ thể |
| “Metric nhỏ nhất luôn thắng” | Xét policy/bảng và prefix trước điều kiện ưu tiên phù hợp |
| “Default là đường của mọi đích” | Route cụ thể có thể được chọn trước trong bảng đang xét |
| “Có hai default thì Internet tự failover” | Metric không tự kiểm tra sức khỏe upstream |
| “Đổi route mới thì TCP cũ sẽ sống” | Nguồn, NAT, đường về và trạng thái kết nối có thể làm phiên cũ hỏng |
| “Nguồn trên card B thì luôn ra B” | Kernel cần route/policy phù hợp; bind nguồn không tự tạo rule |
| “Tạo bảng 200 là kernel sẽ dùng” | Cần rule hoặc ngữ cảnh chọn đúng bảng |
| “Bảng policy thiếu route nội bộ vẫn sẽ dùng route cụ thể của main” | Default trong bảng tra sớm có thể giải quyết lookup trước main |
| “Đường bất đối xứng luôn sai” | Phụ thuộc thiết kế và các cơ chế kiểm tra/state; cần bằng chứng |
| “Tắt rp_filter là sửa xong đa card” | Cần xác định nguyên nhân, nguồn hợp lệ và chính sách trước |
| “DHCP use-routes false chỉ bỏ default” | Nó có thể bỏ các route khác do DHCP cung cấp |
| “On-link làm gateway bất kỳ hoạt động” | Nó thay cách chấp nhận next hop, chưa tạo thiết bị/gateway thật |
| “Generate thành công nghĩa là mạng hoạt động” | Đã kiểm tra/sinh backend ở phạm vi đó, chưa xác nhận đường truyền |
| “Netplan try bảo đảm rollback hoàn hảo” | Cần console và xác minh cả runtime lẫn tệp sau timeout/hủy |
| “Xóa route bằng ip là đã sửa bền vững” | Trình quản lý có thể tạo lại từ nguồn còn tồn tại |
| “Có hai interface thì máy chuyển tiếp cho mạng khác” | Forwarding/firewall/đường về là thiết kế riêng |
| “IPv4 đã đúng nên tên miền không thể đi sai đường” | Ứng dụng có thể đang dùng IPv6 hoặc đích khác |

## 19. Bài tập thực hành

### Bài 1 — Lập bản đồ đường đi từ dữ liệu chỉ đọc

Trên máy được phép quan sát:

1. Ghi thời gian, phiên bản và phạm vi.
2. Liệt kê địa chỉ của các interface liên quan.
3. Đọc rule và main của từng họ IP được dùng.
4. Chọn một đích cùng mạng, một đích qua route cụ thể nếu có và một đích cần default.
5. Dự đoán trước khi chạy get.
6. Ghi điểm nào đã được xác nhận và điểm nào cần dữ liệu kết nối.

Nếu máy không có nhiều interface, dùng tình huống A để phân tích mà không tạo card/route trên host.

### Bài 2 — Metric không thắng prefix

Cho bảng main:

```text
default via 192.0.2.1 dev uplink0 metric 100
203.0.113.0/25 via 198.51.100.1 dev uplink1 metric 500
203.0.113.64/26 via 192.0.2.254 dev uplink0 metric 900
```

Với mỗi đích `203.0.113.10`, `203.0.113.80`, `203.0.113.200`, chỉ ra prefix khớp nhất, next hop và lý do. Không chọn chỉ từ số metric.

Sản phẩm: ba dòng có lập luận CIDR.

### Bài 3 — Chọn mục tiêu chính sách trước cấu hình

Với hai uplink, phân biệt ba mục tiêu:

- Ưu tiên A cho lookup chung, B là route dự phòng khi A được rút.
- Chỉ một mạng ứng dụng đi B, còn mọi đích khác đi A.
- Gói đã có nguồn B phải dùng default B, nguồn A dùng A.

Với mỗi mục tiêu, chọn cơ chế phù hợp giữa metric, route prefix và rule/bảng nguồn. Nêu ít nhất một điều mà cơ chế đó chưa tự xác nhận.

Sản phẩm: ba hàng ánh xạ mục tiêu sang chính sách, không gộp thành một YAML lớn không rõ yêu cầu.

### Bài 4 — Dự đoán rồi kiểm tra trong namespace

Thực hiện phần 13–15 trên VM đáp ứng điều kiện:

1. Xác nhận tên namespace chưa thuộc công việc khác.
2. Tạo dummy trong đúng namespace.
3. Thêm route theo từng pha, đọc lại sau mỗi nhóm.
4. Ghi kết quả trước/sau khi thêm /26, rút default A và thêm rule nguồn B.
5. Không gửi gói thử qua dummy.
6. Dọn đúng namespace và đối chiếu phạm vi host.

Sản phẩm: bảng lookup có điều kiện nguồn, route/bảng và interface.

### Bài 5 — Rà một mẫu Netplan bằng ý định

Chọn một mẫu ở phần 11, chưa áp vào máy:

1. Viết ý định định tuyến bằng câu.
2. Chỉ ra default nằm ở bảng nào.
3. Liệt kê route trực tiếp/ngoại lệ cần có trong từng bảng.
4. Kiểm tra selector và priority của rule.
5. Nêu những cấu hình khác của máy mà mẫu chưa bao phủ.
6. Viết kế hoạch xác minh và hoàn tác nếu sau này triển khai.

Sản phẩm: một bản rà soát có thể đọc được trước khi thay mạng thật.

## 20. Câu hỏi tự kiểm tra

1. Một route trực tiếp không có via có nhất thiết thiếu gateway không?
2. Default IPv4 tương ứng prefix nào?
3. Trong cùng bảng đơn giản, route /26 metric 900 và /25 metric 500 đều khớp đích thì route nào được ưu tiên?
4. Prefix 203.0.113.64/26 bao phủ octet cuối từ bao nhiêu tới bao nhiêu?
5. Với bảng bài tập 2, đích 203.0.113.200 đi next hop nào?
6. Vì sao một mạng chuyên dụng không nhất thiết cần default riêng?
7. Hai default metric 100/600 có tự đo được nhà mạng nào đang nhanh hơn không?
8. Vì sao link chính vẫn UP nhưng lưu lượng Internet có thể không chuyển sang default dự phòng?
9. Sau khi đổi đường ra, kết nối TCP cũ có được bảo đảm sống tiếp không?
10. Nguồn được ứng dụng bind có tự tạo quy tắc ra đúng card không?
11. Rule priority 1000 và 32766: số nào được xét trước?
12. Tạo bảng 200 không có rule có đủ để áp dụng cho mọi nguồn B không?
13. Vì sao bảng nguồn cần các route nội bộ phù hợp bên cạnh default?
14. Trong lab, nguồn B dùng default bảng 200 dù main có /26 cụ thể hơn: có mâu thuẫn longest prefix match không?
15. Ip route get gửi gói kiểm tra gateway và dịch vụ đích không?
16. Ip route get với oif đã chỉ rõ có phải phép kiểm tra lựa chọn tự nhiên không ràng buộc không?
17. Use-routes false trong DHCP có nghĩa chỉ bỏ default không?
18. On-link true có tạo gateway thật không?
19. Netplan generate khác netplan try ở điểm tác động nào?
20. Sau netplan try timeout, cần kiểm tra những trạng thái nào?
21. Một tệp Netplan tên muộn có chắc xóa toàn bộ danh sách route trong tệp cũ không?
22. Vì sao định tuyến IPv6 phải được đọc riêng?
23. Có hai card và route đúng có đủ biến Ubuntu thành router cho máy khác không?
24. Vì sao lab dùng dummy không thể xác nhận kết nối end-to-end?
25. Khi dọn lab, vì sao không dùng lệnh xóa mọi namespace?

## 21. Gợi ý tự đối chiếu

1. Không. Route scope link có thể mô tả đường trực tiếp, chưa cần via.
2. `0.0.0.0/0`.
3. `/26` cụ thể hơn trong phạm vi so sánh đã nêu.
4. 64–127.
5. Default qua `192.0.2.1`, vì không thuộc /25 hoặc /26 trong bảng đó.
6. Nó có thể chỉ phục vụ một số prefix; default thêm một đường ứng viên tới mọi đích còn lại.
7. Không. Metric là ưu tiên cấu hình, không phải số đo độ trễ/băng thông tự động.
8. Route vẫn có thể còn hợp lệ trong lookup; lỗi nằm sau gateway cần cơ chế giám sát khác phát hiện và hành động.
9. Không. Nguồn, NAT, đường về và state của các bên có thể không phù hợp.
10. Không. Cần route/policy theo điều kiện của gói.
11. 1000, vì số nhỏ hơn được xét sớm hơn.
12. Không. Phải có rule/ngữ cảnh chọn bảng cho câu hỏi liên quan.
13. Default có thể giải quyết lookup trước main, khiến ngoại lệ nội bộ chưa được xét.
14. Không. Rule đã chọn bảng trước; longest prefix được áp trong phép tra tương ứng, không trên danh sách phẳng của mọi bảng.
15. Không. Nó giải quyết lookup theo điều kiện đã cung cấp.
16. Không. Bạn đã thêm ràng buộc đầu ra, nên phải ghi điều kiện đó.
17. Không. Các route DHCP khác cũng có thể bị bỏ theo tùy chọn.
18. Không. Nó chỉ thay cách coi next hop là trên link trong cấu hình route.
19. Trong hệ thống tương tác đã khởi động, generate sinh/kiểm tra backend; try thực sự áp thử và chờ xác nhận/rollback.
20. Runtime mạng đã khôi phục chưa và tệp cấu hình trên đĩa có ở trạng thái mong muốn không; giữ cả khả năng truy cập quản trị.
21. Không. Danh sách có thể được nối khi hợp nhất; cần hiểu nguồn hiệu lực.
22. Family, rule, route, RA, nguồn và cách ứng dụng chọn đích có thể khác.
23. Không. Forwarding, firewall và đường về/NAT theo thiết kế còn phải được xử lý.
24. Không có peer/router thật hoặc kết nối ngoài; nó chỉ cung cấp mô hình lookup hữu hạn.
25. Có thể xóa tài nguyên công việc khác; chỉ dọn đúng tên mới đã xác nhận thuộc bài.

## 22. Mẫu báo cáo lựa chọn đường đi

```text
Ngữ cảnh:
- Thời gian / máy / phiên bản:
- Namespace / VRF:
- Host, VM hoặc container:

Mục tiêu:
- Một default chung, mạng chuyên dụng hay nhiều uplink:
- Đích đại diện:
- Nguồn đã ràng buộc nếu có:
- Đường quản trị cần giữ:

Dữ liệu hiện hành:
- Interface / địa chỉ / prefix:
- Rule theo thứ tự:
- Các bảng đã xem:
- Route trực tiếp:
- Route cụ thể:
- Default và metric:
- IPv6 nếu liên quan:

Phép tra:
- Lệnh cùng điều kiện:
- Bảng được chọn nếu xác định:
- Prefix/route phù hợp:
- Interface / next hop / nguồn trả về:

Nhận định:
- Lựa chọn phù hợp mục tiêu hay chưa:
- Đã kiểm tra gateway và đường về đến đâu:
- Đã kiểm tra kết nối ứng dụng đến đâu:
- Giả thuyết còn cần dữ liệu:

Thay đổi nếu có:
- Nguồn cấu hình và phần đã sửa:
- Kết quả generate/try hoặc lab:
- Cấu hình runtime đọc lại:
- Cách hoàn tác và trạng thái cuối:
```

Một ví dụ kết luận hẹp:

> Với nguồn 198.51.100.10 trong namespace lab, rule 1000 chọn bảng 200 và lookup tới 203.0.113.80 trả về gateway 198.51.100.1 qua uplink1. Khi bỏ rule đó, main chọn /26 qua uplink0. Kết quả xác nhận tác động của policy lên lookup; lab dummy chưa kiểm tra việc giao nhận gói hoặc đường về.

Một ví dụ cho sự cố upstream:

> Hai default vẫn tồn tại và lookup chung chọn A theo metric. Chưa có bằng chứng một cơ chế giám sát đã rút route A khi lỗi upstream xảy ra. Việc có route B metric lớn hơn chưa xác nhận failover đầu-cuối hoặc duy trì phiên cũ.

## 23. Tiêu chí hoàn thành và tài liệu tra cứu

Bạn hoàn thành bài khi có thể:

- Đặt câu hỏi định tuyến bằng family, đích, nguồn và phạm vi.
- Phân biệt route trực tiếp, route cụ thể và default.
- Áp đúng độ dài prefix trước metric trong cùng ngữ cảnh bảng.
- Giải thích giới hạn của nhiều default khi dùng làm đường dự phòng.
- Nhận ra ảnh hưởng của nguồn, đường về và chính sách kiểm tra.
- Đọc rule/bảng và hiểu vì sao default ở bảng tra sớm có thể che ngoại lệ của main.
- Biểu diễn ý định bằng Netplan mà không thay đổi renderer hoặc cấu hình khác tùy tiện.
- Thực hành lookup trong namespace mới và dọn đúng phạm vi.
- Phân biệt “lookup đúng”, “runtime đã áp” và “kết nối ứng dụng được xác minh”.

Tài liệu dùng để đối chiếu:

- [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html): route, metric, next hop, onlink và route get.
- [ip-rule(8)](https://man7.org/linux/man-pages/man8/ip-rule.8.html): thứ tự policy và lựa chọn bảng.
- [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html): namespace có thiết bị/route riêng và vòng đời namespace đặt tên.
- [Kernel: IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html): forwarding, reverse path filtering và multipath.
- [Netplan YAML](https://netplan.readthedocs.io/en/stable/netplan-yaml/): route, table, metric, DHCP override và routing-policy.
- [Netplan examples](https://netplan.readthedocs.io/en/stable/examples/): các mẫu đa interface và nguồn.
- [Netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/): sinh backend và hợp nhất nhiều nguồn.
- [Netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/): áp thử, xác nhận và các giới hạn rollback.

Đối chiếu man page và tính năng trên phiên bản Ubuntu đang dùng. Một khóa có trong tài liệu mới không bảo đảm mọi Netplan/renderer cũ đã hỗ trợ; khi thiếu, giữ nguyên phạm vi và chọn quy trình phù hợp thay vì bỏ các điều kiện bảo vệ đường quản trị.
