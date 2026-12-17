# Kiểm tra kết nối theo từng lớp bằng ping, tracepath và traceroute

“Không vào được máy chủ” có thể là lỗi phân giải tên, thiếu route, không tới được gateway, lưu lượng bị lọc, đường đi có vấn đề về kích thước gói hoặc dịch vụ ứng dụng không hoạt động. Chạy nhiều lệnh ping vào cùng một đích rồi đổi cấu hình mạng theo phỏng đoán thường không giúp phân biệt các trường hợp ấy.

Một quy trình tốt bắt đầu từ máy nguồn, xác định địa chỉ và đường đi đang được chọn, sau đó dùng probe phù hợp để thu hẹp phạm vi. Mỗi công cụ trả lời một câu hỏi có giới hạn: ping kiểm tra phản hồi ICMP, tracepath quan sát đường đi và PMTU, traceroute cho phép chọn cách thăm dò các hop. Cuối cùng vẫn cần kiểm tra chính giao thức ứng dụng gặp sự cố.

Bài học thuộc chương **Mạng Linux**, dùng Ubuntu làm môi trường thực hành cho quản trị máy trạm và máy chủ. Mục tiêu là chọn phép kiểm tra, đọc bằng chứng và viết kết luận đúng phạm vi trước khi sửa Netplan, route hoặc firewall.

## Mục tiêu và phạm vi thực hành

Sau bài này, bạn có thể:

- Kiểm tra theo trình tự interface, địa chỉ, route, next hop, đích IP, phân giải tên và dịch vụ.
- Dùng ping với số lượng probe và thời gian chờ có giới hạn.
- Đọc RTT, mất phản hồi và địa chỉ phát thông báo lỗi.
- Giải thích cơ chế TTL/Hop Limit của tracepath và traceroute.
- Phân biệt UDP, ICMP và TCP traceroute khi đối chiếu chính sách mạng.
- Đọc các dấu `*`, `no reply`, `reached` và thông tin PMTU mà không kết luận quá mức.
- Nhận biết giới hạn của phép đo một chiều quan sát, cân bằng tải và phản hồi ICMP.
- Thu thập một bộ bằng chứng nhỏ, đủ để chuyển giao cho người quản trị liên quan.

Các lệnh đọc cấu hình không thay đổi địa chỉ/route. Các lệnh ping, tracepath, traceroute và kiểm tra dịch vụ **có gửi lưu lượng thăm dò**. Dùng đích thuộc môi trường thực hành hoặc endpoint mà bạn được phép kiểm tra, với số lượng nhỏ như ví dụ; bài không yêu cầu flood, quét dải mạng hoặc quét cổng.

### Quy ước địa chỉ trong bài

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` dùng để minh họa tài liệu, không phải endpoint công cộng để chờ có phản hồi. [Các dải IPv4 dành cho tài liệu](https://www.rfc-editor.org/rfc/rfc5737.html).

Ví dụ IPv6 dùng `2001:db8::/32` theo cùng mục đích tài liệu. [Dải IPv6 dành cho tài liệu](https://www.rfc-editor.org/rfc/rfc3849.html).

Sơ đồ minh họa:

```text
Ubuntu nguồn
  192.0.2.10/24
        |
        | interface minh họa: enp1s0
        v
Gateway 192.0.2.1
        |
        v
Các router trung gian
        |
        v
Endpoint 198.51.100.20
Tên ứng dụng minh họa: app.lab.example
Dịch vụ cần kiểm tra: HTTPS/TCP 443
```

Khi thực hành, thay các giá trị này bằng địa chỉ, interface và tên endpoint **đã được cấp trong lab**. Không thêm địa chỉ minh họa vào máy thật để làm các lệnh có vẻ hợp lệ.

## 1. “Theo từng lớp” là một cách thu hẹp câu hỏi

Bài dùng lớp theo nghĩa chẩn đoán thực dụng, không coi mỗi lệnh chỉ đi qua đúng một tầng độc lập.

| Bước kiểm tra | Câu hỏi cần trả lời | Công cụ chính |
|---|---|---|
| Ngữ cảnh | Đang đo từ host, namespace, VPN và họ địa chỉ nào? | Thông tin môi trường, thời điểm |
| Interface/địa chỉ | Máy nguồn có đường kết nối và địa chỉ phù hợp không? | `ip link`, `ip addr` |
| Quyết định route | Kernel chọn source, interface và next hop nào? | `ip route get` |
| Đoạn gần | Có dấu hiệu tới được next hop trên link không? | `ip neigh`, ping có đích |
| Đích IP | Có phản hồi ICMP Echo từ địa chỉ đã chọn không? | `ping` |
| Các hop/PMTU | Những probe nào nhận được phản hồi dọc đường? | `tracepath`, `traceroute` |
| Tên và ứng dụng | Name resolution và giao thức cần dùng có hoạt động không? | `getent`, client dịch vụ |

DNS không phải một “dây nối” nằm sau mọi kiểm tra IP. Tách tên khỏi IP giúp biết lỗi xảy ra trước khi gửi probe hay trong đường đi của probe.

Tương tự, một kết nối HTTPS thành công có thể là bằng chứng hữu ích ngay cả khi gateway không trả lời ping. Không biến checklist thành quy tắc “một bước không phản hồi thì cấm xem bước sau”; dùng kết quả để chọn câu hỏi tiếp theo.

### Ba mức kết luận cần giữ riêng

- **Quan sát**: gửi ba ICMP Echo Request và không nhận Echo Reply trong khoảng đo.
- **Giả thuyết**: ICMP bị lọc, đích không hoạt động hoặc phản hồi không quay về.
- **Kết luận đã có bằng chứng**: ví dụ route lookup tại nguồn báo không có route phù hợp, hoặc client HTTPS nhận được mã HTTP từ endpoint đã xác định.

Việc phân biệt này giúp báo cáo không biến một phép đo thiếu phản hồi thành một chẩn đoán chắc chắn về thiết bị ở xa.

## 2. Ghi ngữ cảnh trước khi gửi probe

Ghi nhận tối thiểu:

| Dữ kiện | Vì sao quan trọng |
|---|---|
| Máy nguồn và thời điểm có múi giờ | Để đối chiếu log và tránh trộn lần đo |
| Đích IP thực tế | Một tên có thể trỏ tới nhiều địa chỉ |
| IPv4 hay IPv6 | Hai họ có thể có route/chính sách khác nhau |
| Interface/source dự kiến | Máy có nhiều đường ra có thể chọn khác bạn nghĩ |
| VPN, container hoặc namespace | Mỗi ngữ cảnh có thể có cây route riêng |
| Giao thức/cổng ứng dụng | ICMP và TCP 443 không có cùng cách lọc |
| Giới hạn probe | Kết quả trong 3 gói không đại diện mọi thời điểm |

Một số lệnh chuẩn bị:

```bash
date --iso-8601=seconds
hostname
ip -br link
ip -br addr
```

Không cần xuất toàn bộ cấu hình, thông tin bí mật hoặc mọi biến môi trường để bắt đầu. Ghi đúng dữ kiện phục vụ vấn đề.

Nếu đang chẩn đoán ứng dụng trong container, ping từ host không tự đại diện đường đi của ứng dụng. Nếu ứng dụng dùng proxy, kết nối thực tế có thể tới proxy trước khi tới endpoint. Nêu rõ khác biệt ấy trong báo cáo.

### Kiểm tra công cụ có sẵn

```bash
command -v ping
command -v tracepath
command -v traceroute
```

Tên package phổ biến trên Ubuntu là `iputils-ping`, `iputils-tracepath` và `traceroute`. Nếu cần chuẩn bị lab, kiểm tra nguồn gói và phiên bản theo quy trình APT của môi trường. Đừng lấy việc không tải được package trong lúc đang mất mạng làm bằng chứng trực tiếp rằng máy đích của ứng dụng hỏng.

Đọc `--help` hoặc trang man cục bộ khi tùy chọn khác với ví dụ. Các bản triển khai khác mang cùng tên traceroute có thể có tập tùy chọn khác nhau.

## 3. Kiểm tra máy nguồn trước

### Loopback chỉ kiểm tra đường đi nội bộ

Một phép kiểm tra nhỏ:

```bash
ping -4 -n -c 3 -W 2 -w 8 127.0.0.1
ping -6 -n -c 3 -W 2 -w 8 ::1
```

Loopback phản hồi là bằng chứng đường đi nội bộ tương ứng hoạt động trong môi trường đó. Nó không chứng minh cáp, Wi-Fi, switch hoặc gateway.

Ping vào địa chỉ IP của chính máy cũng có thể được xử lý cục bộ. Không lấy kết quả ấy làm bằng chứng gói đã đi ra NIC rồi quay lại.

### Interface có trạng thái gì?

Đọc interface đã chọn từ thực tế:

```bash
ip -br link
ip -br addr
```

Cần tách:

- Interface được quản trị đặt lên.
- Trạng thái carrier/link phù hợp với loại interface.
- Địa chỉ và prefix đã được gán.
- Kết nối tầng trên như route và chính sách.

Interface ảo hoặc loopback có thể hiển thị khác NIC vật lý. Một từ `UP` không tự chứng minh đường đi đến endpoint hoạt động.

Nếu cần xem counter của interface thực tế, ví dụ minh họa:

```bash
ip -s link show dev enp1s0
```

Counter lỗi/drop tích lũy phải được so theo thời gian và ngữ cảnh. Một số dương tồn tại từ trước không tự xác định sự cố của vài phút vừa qua.

Bài không đặt lại link, đổi MTU hoặc restart trình quản lý mạng ở bước này.

## 4. Đọc route và next hop

Với **IP endpoint thực tế đã xác định**, hỏi kernel đường đi sẽ chọn. Các địa chỉ dưới đây vẫn là minh họa để thay theo lab:

```bash
ip -4 route get 198.51.100.20
```

Một kết quả giả định:

```text
198.51.100.20 via 192.0.2.1 dev enp1s0 src 192.0.2.10
```

Đọc là: với tham số lookup này, kernel chọn next hop 192.0.2.1, interface enp1s0 và source 192.0.2.10.

`ip route get` mô tả quyết định route tại máy nguồn; nó không chứng minh packet đã đi qua mọi router đến đích. [Tài liệu ip route](https://man7.org/linux/man-pages/man8/ip-route.8.html).

### Không chỉ nhìn default route

Máy có thể có route cụ thể, VPN, nhiều bảng hoặc policy routing. Một dòng default nhìn đúng chưa đủ nếu lookup cho chính đích đang chọn đường khác.

Có thể đọc thêm khi có lý do:

```bash
ip -4 route show
ip -4 rule show
```

Đối với IPv6:

```bash
ip -6 route get 2001:db8:200::20
ip -6 route show
ip -6 rule show
```

Nếu ứng dụng chọn source, VRF hoặc mark khác với probe, một lookup tối giản chưa mô phỏng đầy đủ ứng dụng. Ghi rõ phạm vi kiểm tra; không tự thêm hoặc xóa rule để làm đầu ra theo mong muốn.

### Khi route lookup báo lỗi

Nếu lookup cho đúng IP và họ địa chỉ báo không có route phù hợp, ưu tiên kiểm tra cấu hình nguồn, bảng route, VPN và chính sách liên quan. Chưa cần bắt đầu bằng một traceroute dài.

Đó vẫn là kết luận theo ngữ cảnh đang đo. Một container khác hoặc một namespace khác có thể có route riêng.

### Next hop trên cùng link

Khi lookup chỉ ra next hop nằm trên link Ethernet/Wi-Fi tương ứng, đọc neighbor table của interface đó:

```bash
ip neigh show dev enp1s0
```

Neighbor table ánh xạ địa chỉ IP của các nút cùng link tới thông tin tầng liên kết. Với IPv4, bảng này gắn với ARP; các trạng thái giúp biết quá trình xác minh đã đi đến đâu. [Tài liệu ip neighbour](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html).

Cách dùng thông tin:

| Trạng thái/quan sát | Hướng đọc |
|---|---|
| Có entry reachable | Có xác nhận reachability gần đó theo cơ chế neighbor |
| Entry stale | Không tự đồng nghĩa link hỏng; entry cần được xác minh khi sử dụng |
| Incomplete/failed sau lưu lượng thử | Cần xem phân giải neighbor, link, VLAN và next hop |
| Chưa có entry trước thử | Chưa đủ để kết luận lỗi; có thể chưa cần phân giải |

Không cần có MAC của mọi endpoint Internet trong bảng neighbor. Với đích đi qua router, máy nguồn thường cần neighbor của next hop, không phân giải MAC của đích ở mạng xa.

Nếu đường ra là tunnel hoặc kiểu link khác, không ép nó phải có cùng mô hình neighbor Ethernet.

## 5. Dùng ping để kiểm tra phản hồi ICMP

`ping` gửi ICMP Echo Request và chờ phản hồi tương ứng. Công cụ hỗ trợ cả IPv4 và IPv6, có thể chọn rõ bằng `-4` hoặc `-6`. [Tài liệu ping](https://man7.org/linux/man-pages/man8/ping.8.html).

Một lệnh có phạm vi nhỏ, dùng IP thực tế thay địa chỉ minh họa:

```bash
ping -4 -n -c 3 -W 2 -w 8 198.51.100.20
```

Ý nghĩa trong phiên bản iputils của Ubuntu:

| Tùy chọn | Vai trò |
|---|---|
| `-4` | Chọn IPv4 |
| `-n` | Hiển thị số, tránh lookup tên ngược trong đầu ra |
| `-c 3` | Giới hạn số probe/điều kiện kết thúc theo count |
| `-W 2` | Tham số chờ phản hồi theo cơ chế timeout của ping |
| `-w 8` | Deadline của phép chạy probe, tính bằng giây |

`-W` và `-w` không phải cùng một tùy chọn. Không diễn giải `-W 2` thành bảo đảm mọi phần của lệnh, kể cả phân giải tên và mọi hoàn cảnh, đều kết thúc chính xác sau 2 giây. Dùng địa chỉ số giúp tách vấn đề tên khỏi phép đo.

Bài giữ tốc độ gửi thông thường; không dùng flood hoặc adaptive mode để “chẩn đoán nhanh hơn”.

### Chọn các đích có ý nghĩa

Sau khi đã xác định route:

1. Có thể kiểm tra next hop nếu nó được biết là chấp nhận ICMP trong lab.
2. Kiểm tra endpoint IP cần dùng.
3. Nếu cần đối chiếu, dùng một endpoint kiểm soát khác thuộc phạm vi cho phép.

Không chọn một IP công cộng ngẫu nhiên rồi dùng kết quả của nó để kết luận toàn bộ Internet hoạt động. Mỗi đích có chính sách phản hồi riêng.

Ví dụ ping gateway của sơ đồ minh họa:

```bash
ping -4 -n -c 3 -W 2 -w 8 192.0.2.1
```

Gateway không trả lời Echo vẫn có thể chuyển tiếp lưu lượng bình thường. Nếu ứng dụng đích hoạt động, không tuyên bố gateway hỏng chỉ từ phép ping ấy.

### Đọc một phản hồi thành công

Đầu ra giả định:

```text
64 bytes from 198.51.100.20: icmp_seq=1 ttl=61 time=1.20 ms
64 bytes from 198.51.100.20: icmp_seq=2 ttl=61 time=1.70 ms
64 bytes from 198.51.100.20: icmp_seq=3 ttl=61 time=2.50 ms

3 packets transmitted, 3 received, 0% packet loss
rtt min/avg/max/mdev = 1.200/1.800/2.500/0.535 ms
```

Diễn giải:

- Có ba phản hồi tương ứng trong phép đo.
- RTT là thời gian khứ hồi đo được, không phải chỉ thời gian đi tới đích.
- Min/avg/max mô tả mẫu đã thu; mdev phản ánh mức biến động của RTT theo cách công cụ tính.
- TTL trong phản hồi là giá trị còn lại của gói trả về, không phải bộ đếm hop trực tiếp của toàn hành trình.

Không biết TTL ban đầu của phản hồi thì không suy ra chắc chắn số router. Ngay cả khi đoán được, đường về vẫn có thể khác đường đi.

### Ping thành công chứng minh đến đâu?

Nó hỗ trợ kết luận rằng ICMP Echo có phản hồi từ địa chỉ tương ứng trong khoảng đo, qua đường đi đủ để yêu cầu/phản hồi hoàn tất.

Nó chưa chứng minh:

- TCP 443 hoặc một cổng khác được phép.
- TLS có chứng chỉ phù hợp.
- Web/app/database đang khỏe.
- Tốc độ tải dữ liệu lớn đạt yêu cầu.
- Mọi gói kích thước lớn đều đi qua.
- Đường mạng sẽ giữ nguyên trong các giờ tiếp theo.

Do đó ping là một mảnh của chẩn đoán, không phải phép kiểm tra ứng dụng tổng quát.

### Không có Echo Reply chứng minh đến đâu?

Ví dụ:

```text
3 packets transmitted, 0 received, 100% packet loss
```

Kết luận đúng phạm vi: trong mẫu này không có Echo Reply được công cụ nhận và tính vào kết quả.

Có nhiều khả năng: đích không trả lời, ICMP bị lọc/rate-limit, thiếu đường đi hoặc đường về, nguồn chọn sai interface, lỗi mạng hoặc mất probe/phản hồi. Cần bằng chứng khác để chọn nguyên nhân.

Không đổi 100% mất phản hồi Echo thành “100% mọi traffic đều bị mất”. Một kết nối TCP có thể vẫn hoạt động.

### Một mẫu nhỏ không phải thống kê dài hạn

Nếu gửi ba probe và nhận hai, công cụ có thể báo khoảng 33,3% packet loss. Điều này mô tả ba probe của phép thử, không đủ để ước lượng chính xác tỷ lệ mất lưu lượng ứng dụng dài hạn.

Khi nghi chập chờn, lặp một đợt đo có giới hạn vào các thời điểm liên quan, giữ đích/source/family/tham số. Tăng quan sát có mục tiêu thay vì chạy liên tục không giới hạn.

## 6. Đọc lỗi ping từ nơi phát thông báo

### Lỗi trước khi gửi tới đích

Nếu tên chưa được phân giải, ping có thể báo lỗi tên. Khi đó chưa có bằng chứng về việc ICMP đã tới endpoint.

Nếu socket/route tại nguồn báo mạng không thể tới, kiểm tra route và family trước. Đừng gọi một lỗi cục bộ như vậy là “máy chủ không trả lời”.

### Destination Host Unreachable có địa chỉ người báo

Ví dụ giả định:

```text
From 192.0.2.10 icmp_seq=1 Destination Host Unreachable
```

Địa chỉ sau `From` là dữ kiện quan trọng. Nếu đó là máy nguồn, ưu tiên kiểm tra route/neighbor/link trong ngữ cảnh nguồn. Nếu thông báo từ một router, xem phạm vi mà router ấy đang báo.

Không mặc định mọi thông báo unreachable đều do endpoint tạo ra. ICMP là cơ chế phản hồi lỗi của IP; thông báo có thể đến từ router trung gian. [Định nghĩa ICMP](https://www.rfc-editor.org/rfc/rfc792.html).

### Timeout khác reject có thông báo

Không có phản hồi và có thông báo “administratively prohibited” là hai kết quả khác nhau. Kết quả có thông báo cung cấp thêm loại lỗi và nút phát thông báo; nó không tự nêu tên mọi rule firewall hoặc chủ sở hữu chính sách.

Ghi nguyên thông tin thiết yếu trước khi chuyển giao. Không tắt firewall toàn máy chỉ để xem ping có thay đổi.

### Khi cần chọn source/interface

Trên máy nhiều đường ra, có thể thử có đích với interface thực tế đã được cấp:

```bash
ping -4 -n -I enp1s0 -c 3 -W 2 -w 8 198.51.100.20
```

Chỉ làm khi việc buộc đường ra phù hợp câu hỏi chẩn đoán. Phép thử có `-I` khác phép thử để kernel tự chọn; giữ sự khác biệt ấy trong báo cáo.

Việc một interface ping được còn interface khác không được có thể là bằng chứng về đường đi/chính sách khác nhau, không phải lý do tự đổi default route của máy.

## 7. Cơ chế tìm hop bằng TTL và Hop Limit

Một gói IPv4 có TTL; IPv6 dùng Hop Limit. Khi gói được chuyển tiếp qua router, giới hạn này giảm. Probe có giới hạn nhỏ có thể bị dừng trước khi đến endpoint, từ đó router có thể gửi phản hồi ICMP về nguồn.

Mô hình minh họa:

```text
Probe TTL/Hop Limit 1:
  nguồn → router thứ nhất → hết giới hạn → phản hồi về nguồn

Probe TTL/Hop Limit 2:
  nguồn → router thứ nhất → router tiếp theo → hết giới hạn

Probe đủ lớn:
  nguồn → các router → endpoint → phản hồi theo loại probe
```

Công cụ tăng dần giới hạn và ghi các phản hồi nhận được. Một dòng hop là quan sát từ probe cụ thể; nó không phải một camera theo dõi liên tục cùng một packet suốt hành trình.

### Cần có cả đường phản hồi

Để bạn thấy một hop, probe phải đi đủ xa và thông báo phản hồi phải quay về trong điều kiện công cụ có thể nhận diện. Nếu phản hồi bị lọc hoặc mất ở đường về, hop có thể im lặng dù nó vẫn chuyển tiếp traffic.

Đó là lý do việc thiếu một dòng trả lời không xác định được ngay điểm làm mất lưu lượng ứng dụng.

### RTT của hop không phải độ trễ riêng một đoạn dây

RTT ở hop 5 gồm hành trình probe tới nơi phát phản hồi, xử lý phản hồi và đường quay về. Không lấy RTT hop 5 trừ RTT hop 4 rồi gọi chắc chắn đó là độ trễ link giữa hai router.

Hai probe có thể đi khác đường, được xử lý khác thời điểm hoặc có đường phản hồi khác nhau. Việc router xử lý thông báo chẩn đoán chậm cũng không đồng nhất với việc nó chuyển tiếp dữ liệu chậm.

## 8. Dùng tracepath để quan sát đường đi và PMTU

Tracepath sử dụng UDP và cơ chế lỗi của Linux để quan sát đường đi, kèm thông tin Path MTU khi nhận được. Nó thường không cần quyền root cho hoạt động này. [Tài liệu tracepath](https://man7.org/linux/man-pages/man8/tracepath.8.html).

Ví dụ có giới hạn hop:

```bash
tracepath -4 -n -m 12 198.51.100.20
```

Đối với endpoint IPv6 tương ứng đã được cấp:

```bash
tracepath -6 -n -m 12 2001:db8:200::20
```

`-n` giữ đầu ra số; `-m 12` giới hạn phạm vi tìm. Nếu đường đi hợp lệ dài hơn 12 hop, chạm giới hạn này chưa chứng minh mạng bị đứt. Đây là giới hạn do phép đo đặt ra.

### Đọc đầu ra giả định

```text
 1?: [LOCALHOST]                      pmtu 1500
 1:  192.0.2.1                       0.510ms
 2:  no reply
 3:  198.51.100.20                   12.300ms reached
     Resume: pmtu 1500 hops 3 back 3
```

Các dữ kiện đáng giữ:

| Phần đầu ra | Cách đọc |
|---|---|
| `[LOCALHOST]` | Thông tin từ phía máy cục bộ, không coi như một router Internet |
| Số hop và địa chỉ | Probe ở mức giới hạn đó nhận phản hồi từ địa chỉ tương ứng |
| `no reply` | Chưa có phản hồi phù hợp được công cụ ghi tại vị trí ấy |
| `pmtu 1500` | Giá trị PMTU công cụ quan sát/phát hiện trong phép đo |
| `reached` | Công cụ đã nhận dấu hiệu kết thúc tới đích theo cơ chế probe |
| `back` hoặc `asymm` nếu có | Thông tin suy đoán về chiều về, không phải bản đồ reverse path chắc chắn |

Trong ví dụ, hop 2 im lặng nhưng vẫn có kết quả reached ở sau. Vì vậy không có cơ sở nói “router thứ hai làm đứt toàn bộ đường đi”.

### Reached chưa có nghĩa ứng dụng khỏe

Với probe UDP, một phản hồi lỗi từ đích như port unreachable có thể là dấu hiệu để công cụ nhận biết đã tới đích. Đây không phải một phiên HTTPS hoặc một phản hồi thành công của ứng dụng.

Do đó câu “tracepath reached nhưng web vẫn lỗi” không mâu thuẫn. Hai phép đo đang kiểm tra các điều kiện khác nhau.

### PMTU là gì?

PMTU là kích thước IP packet phù hợp với các giới hạn MTU của đường đi đang xét. Một tunnel hoặc link trung gian có thể làm giới hạn đường đi nhỏ hơn MTU nhìn thấy ở NIC nguồn.

Thông tin PMTU giúp điều tra kiểu sự cố “gói nhỏ đi được, trao đổi lớn bị treo”. Tuy nhiên, một giá trị tracepath không bảo đảm mọi giao thức, flow, family và chiều đi đều có cùng PMTU.

Nếu công cụ không nhận đủ phản hồi cần thiết, khả năng phát hiện PMTU cũng bị giới hạn. Không lấy một lần không có thay đổi PMTU làm bằng chứng loại trừ mọi vấn đề kích thước gói.

### Các thông báo lỗi cần đọc theo công cụ

Tracepath có thể in mã như `!H`, `!N`, `!A` hoặc thông tin kích thước. Hãy tra trang man của đúng công cụ/phiên bản; không giả định mọi ký hiệu có ý nghĩa giống hệt ở một chương trình khác.

Giữ địa chỉ phát phản hồi, loại lỗi, family và thời điểm. Những thông tin này hữu ích hơn việc chỉ gửi một ảnh “không reached”.

## 9. Dùng traceroute và chọn loại probe

Traceroute trên Linux có nhiều phương thức. Các tùy chọn trong bài theo triển khai Traceroute for Linux phổ biến trên Ubuntu; kiểm tra trang man tại máy nếu khác.

Bắt đầu với UDP truyền thống, ít probe và số hop có giới hạn:

```bash
traceroute -4 -n -q 1 -N 1 -m 12 -w 2 198.51.100.20
```

Ý nghĩa:

| Tùy chọn | Vai trò |
|---|---|
| `-4` | Chọn IPv4 |
| `-n` | Không tra tên ngược cho các hop |
| `-q 1` | Một probe cho mỗi mức TTL |
| `-N 1` | Giảm số probe đồng thời xuống một |
| `-m 12` | TTL tối đa của phép thử |
| `-w 2` | Thời gian chờ tối đa của probe theo tùy chọn này |

Đầu ra có ít mẫu hơn mặc định khi dùng `-q 1`. Một probe mất không đủ để xác định một hop luôn im lặng. Cấu hình nhỏ này phục vụ lần nhìn đầu tiên; nếu cần lặp, lặp có mục tiêu và ghi tham số.

### Ba phương thức cần phân biệt

| Phương thức | Ví dụ tùy chọn | Probe tới đích | Câu hỏi hỗ trợ |
|---|---|---|---|
| UDP truyền thống | Mặc định của lệnh trên | UDP tới các cổng theo cơ chế traceroute | Đường phản hồi cho loại UDP probe này có gì? |
| ICMP | `-I` | ICMP Echo | Kết quả có khác khi dùng ICMP không? |
| TCP | `-T -p 443` | Probe TCP đến cổng 443 | Đường/chính sách đối với probe TCP cổng cần dùng có gì? |

UDP mặc định không phải một phép hỏi web cổng 443. Khi thay giao thức/cổng, bạn đang thay điều kiện phép thử, không “sửa” kết quả cũ. [Các phương thức traceroute](https://man7.org/linux/man-pages/man8/traceroute.8.html).

Một số chế độ cần đặc quyền/capability theo môi trường. Trong lab được cấp quyền, có thể dùng `sudo` cho ICMP/TCP nếu công cụ yêu cầu. Lỗi quyền là lỗi thực thi phép thử, không phải một kết quả về đường mạng.

### Thử ICMP khi có câu hỏi phù hợp

```bash
sudo traceroute -4 -n -I -q 1 -N 1 -m 12 -w 2 198.51.100.20
```

Kết quả của ICMP traceroute vẫn phụ thuộc thông báo từ router và phản hồi cuối. Một máy có thể chặn Echo nhưng cho ứng dụng hoạt động.

### Thử TCP đến cổng của ứng dụng

Với HTTPS/TCP 443 đã được phép kiểm tra:

```bash
sudo traceroute -4 -n -T -p 443 -q 1 -N 1 -m 12 -w 2 198.51.100.20
```

Điểm cần hiểu: TCP traceroute là probe ở đường đi với cơ chế phản hồi TCP tương ứng. Việc nó kết thúc tại địa chỉ đích chưa chứng minh TLS hoặc HTTP đã thành công.

Một TCP reset cũng có thể là dấu hiệu đã tới nơi phản hồi nhưng cổng không lắng nghe hoặc bị từ chối theo cách tương ứng. Không ghi “HTTPS khỏe” chỉ từ dòng cuối traceroute.

Bài chỉ kiểm tra một cổng đã xác định, không đổi sang thử hàng loạt cổng khi chưa có câu hỏi chẩn đoán rõ.

## 10. Đọc traceroute mà không kết luận quá mức

### Ví dụ có một hop im lặng

Với lệnh `-q 1`, đầu ra giả định:

```text
 1  192.0.2.1       0.450 ms
 2  *
 3  203.0.113.9     8.200 ms
 4  198.51.100.20  11.600 ms
```

Dấu `*` nghĩa probe ở vị trí ấy không có phản hồi phù hợp trong thời gian chờ. Vì các hop sau vẫn trả lời, không thể từ dấu ấy kết luận đường chuyển tiếp đã dừng ở hop 2.

Nếu dùng cấu hình có ba probe mỗi hop, có thể thấy `* * *`. Đó là ba probe không có phản hồi trong phép thử, không phải ba router hỏng.

### Vì sao router có thể ít trả lời?

Thiết bị có thể lọc hoặc giới hạn tốc độ phát ICMP, và việc xử lý thông báo ở control plane có thể khác với đường chuyển tiếp dữ liệu. Quy định router IPv4 có thảo luận việc giới hạn tốc độ thông báo ICMP. [RFC 1812 về router IPv4](https://www.rfc-editor.org/rfc/rfc1812.html).

Một hop phản hồi 200 ms nhưng các hop sau và đích phản hồi 15 ms không chứng minh link từ hop đó buộc mọi dữ liệu chậm thêm 185 ms. Hãy xem xu hướng tới đích và các phép đo ứng dụng.

### Nếu mọi hop sau một vị trí đều im lặng

Đây là dữ kiện cần điều tra, nhưng còn nhiều khả năng: chính sách phản hồi, lọc probe, mất đường về, endpoint không trả lời, đường đi lỗi hoặc giới hạn hop/thời gian của phép thử.

Ghi rằng phép trace không hoàn tất theo phương thức đã chọn. Đối chiếu ping và client ứng dụng, thử một phương thức phù hợp khác nếu được phép, rồi dùng log/quan sát tại các nút quản trị được.

Không mặc định “hop cuối trả lời là thiết bị hỏng”. Nó chỉ là nơi cuối cùng bạn nhận được phản hồi trong phép đo.

### Địa chỉ hop không phải bản đồ vật lý hoàn chỉnh

Địa chỉ trả lời có thể là một địa chỉ của router được chọn để phát phản hồi. Một số thành phần ảo hóa, tunnel hoặc mạng trung gian không hiện theo cách bạn tưởng.

Tên reverse DNS, nếu bật, là nhãn phục vụ nhận diện chứ không phải bằng chứng chắc chắn về địa lý, chủ sở hữu hiện tại hoặc interface vật lý của packet.

Giữ đầu ra số làm cơ sở đối chiếu và tránh lấy thời gian lookup tên ngược làm độ trễ chuyển tiếp.

### Cân bằng tải và đường bất đối xứng

Cân bằng tải theo flow có thể làm các probe đi qua nhánh khác nhau khi các trường packet thay đổi. Traceroute truyền thống không bảo đảm dựng lại một đường duy nhất đại diện cho mọi flow. [Phân tích của dự án Paris Traceroute](https://paris-traceroute.net/about/).

Đường phản hồi cũng có thể khác đường probe đi tới. Vì vậy trace từ A tới B không thay thế một phép quan sát từ B về A. Ngay cả khi có phép đo hai phía, cũng cần ghi đúng thời điểm, source, family và phương thức.

## 11. Tách tên khỏi địa chỉ IP

Một tên ứng dụng có thể phân giải ra nhiều địa chỉ, gồm cả IPv4 và IPv6. Hai lần chạy không ghi IP thực tế có thể đang đo hai endpoint khác nhau.

Trên Ubuntu, có thể xem kết quả qua cơ chế Name Service Switch:

```bash
getent ahosts app.lab.example
```

`getent` sử dụng các cơ sở dữ liệu được NSS cấu hình; đây không đồng nghĩa chỉ hỏi một DNS server hoặc liệt kê mọi bản ghi DNS tồn tại. [Tài liệu getent](https://man7.org/linux/man-pages/man1/getent.1.html).

Ghi địa chỉ mà ứng dụng/phép thử thực sự chọn. Nếu đầu ra lặp một địa chỉ cho các loại socket khác nhau, không coi mỗi dòng là một máy chủ khác nhau.

### So sánh có kiểm soát

Có thể đối chiếu:

1. Phép kiểm tra tên thất bại trước khi có IP.
2. Phép kiểm tra IP đã biết có phản hồi hoặc kết nối được.
3. Ứng dụng vẫn cần tên đúng để chọn endpoint/TLS/virtual host.

Nếu IP đi được nhưng tên không phân giải được, ưu tiên điều tra cơ chế phân giải trong đúng môi trường. Chưa kết luận được nguyên nhân cụ thể là DNS server, cấu hình NSS, search domain, VPN hay một nguồn tên khác.

### -n không biến tên thành phép đo không cần phân giải

Trong ping/traceroute, `-n` chủ yếu tránh tra tên ngược cho đầu ra. Nếu đích được nhập là hostname, chương trình vẫn cần xác định địa chỉ đích.

Muốn tách name resolution khỏi phép đo IP, dùng địa chỉ số đã được xác minh. Không nói “đã loại trừ DNS vì có -n” trong khi vẫn nhập tên và chưa ghi địa chỉ được chọn.

### Lỗi ở một họ địa chỉ có thể bị che bởi họ còn lại

Một trình duyệt có thể thử nhiều địa chỉ hoặc chọn đường khác với một lệnh ping. Kiểm tra rõ family khi có sự khác biệt:

```bash
ping -4 -n -c 3 -W 2 -w 8 app.lab.example
ping -6 -n -c 3 -W 2 -w 8 app.lab.example
```

Nếu một lệnh không tìm được địa chỉ của family đó, đó là kết quả cần ghi riêng. Không báo “IPv6 route hỏng” khi chưa có IPv6 endpoint để thử.

Nếu cả hai có endpoint nhưng kết quả khác nhau, tiếp tục route get và trace tương ứng cho từng địa chỉ. Không lấy kết quả IPv4 để xác nhận IPv6.

## 12. Một số điểm riêng khi kiểm tra IPv6

Trình tự chung vẫn là địa chỉ, route, next hop và endpoint. Cần chú ý phạm vi của địa chỉ và Hop Limit.

Với endpoint IPv6 số đã được cấp:

```bash
ip -6 route get 2001:db8:200::20
ping -6 -n -c 3 -W 2 -w 8 2001:db8:200::20
tracepath -6 -n -m 12 2001:db8:200::20
```

Các lệnh này minh họa IPv6; không chờ prefix tài liệu có phản hồi trên Internet.

### Link-local cần chỉ rõ link phù hợp

Một next hop IPv6 có thể dùng địa chỉ link-local. Khi kiểm tra, dùng địa chỉ next hop thực tế từ route và scope của interface tương ứng.

Ví dụ cú pháp minh họa, chỉ khi `fe80::1` thực sự là next hop trên interface đó:

```bash
ping -6 -n -c 3 -W 2 -w 8 'fe80::1%enp1s0'
```

Không suy ra rằng mọi gateway IPv6 đều là `fe80::1`. Cùng chuỗi link-local có thể xuất hiện ở nhiều link khác nhau; scope là phần quan trọng của câu hỏi.

### ICMPv6 không chỉ phục vụ ping

ICMPv6 có vai trò quan trọng trong hoạt động IPv6, bao gồm các thông báo liên quan PMTU. Việc một endpoint không trả Echo không đồng nghĩa nên chặn hoặc bỏ qua mọi ICMPv6.

Trong PMTU IPv6, phản hồi Packet Too Big giúp nguồn điều chỉnh kích thước; router IPv6 không giải quyết gói quá lớn bằng cách phân mảnh như một cách vận hành tương đương IPv4. [Path MTU Discovery cho IPv6](https://www.rfc-editor.org/rfc/rfc8201.html).

Bài chỉ thu thập bằng chứng; không thêm rule firewall “chặn toàn bộ ICMPv6” như một bước thử.

## 13. Khi ping nhỏ được nhưng truyền dữ liệu lớn có vấn đề

Triệu chứng này là lý do xem MTU/PMTU, nhưng không chỉ có một nguyên nhân. Ứng dụng, TLS, proxy, timeout và chính sách cũng có thể tạo biểu hiện tương tự.

### Một phép thử kích thước IPv4 có giới hạn

Với endpoint được phép và phiên bản ping hỗ trợ, có thể đối chiếu hai kích thước:

```bash
ping -4 -n -c 2 -W 2 -w 6 -M do -s 1000 198.51.100.20
ping -4 -n -c 2 -W 2 -w 6 -M do -s 1472 198.51.100.20
```

Trong cách tính IPv4 không có IP option của ví dụ:

```text
IP header 20 byte + ICMP header 8 byte + dữ liệu ping

-s 1000 → khoảng 1028 byte IP packet
-s 1472 → khoảng 1500 byte IP packet
```

Đây không phải kích thước Ethernet frame trên dây; chưa cộng header tầng liên kết và các lớp đóng gói khác theo đường đi.

`-M do` đặt chính sách PMTU/không phân mảnh tương ứng và vẫn chịu kiểm tra PMTU của kernel. Nếu lệnh bị từ chối cục bộ với thông tin “message too long” hoặc MTU, giữ thông báo đó; chưa thể nói probe lớn đã tới một router ở xa.

Không thay tùy chọn bằng chế độ bypass PMTU hoặc tăng kích thước nhiều lần khi chưa có câu hỏi rõ.

### Đọc chênh lệch có điều kiện

Nếu gói nhỏ phản hồi, gói lớn không phản hồi và tracepath phát hiện PMTU nhỏ hơn 1500, có cơ sở điều tra vấn đề kích thước/đóng gói. Chưa có đủ bằng chứng chỉ từ hai lần ping để xác định chính xác router nào có lỗi.

Nếu gói lớn timeout nhưng không có thông báo kích thước, còn khả năng lọc theo kích thước, mất probe, mất phản hồi hoặc biến động khác. Một timeout không tự trả về giá trị PMTU.

Ngược lại, một gói 1500 byte được trả lời không chứng minh mọi flow và mọi thời điểm dùng cùng giới hạn. VPN, cân bằng tải và đường về có thể làm bối cảnh khác nhau.

### Không sửa MTU trước khi xác định nơi đặt

Đổi MTU toàn interface có thể ảnh hưởng mọi dịch vụ dùng interface đó. Nếu vấn đề nằm trong tunnel hoặc một đoạn mạng khác, thay đổi tùy tiện ở nguồn có thể chỉ che triệu chứng.

Giữ route, loại tunnel, kích thước probe, thông báo ICMP và đầu ra tracepath. Sau đó xác định thành phần chịu trách nhiệm cùng người quản trị liên quan.

## 14. Kiểm tra chính dịch vụ sau khi đã hiểu probe mạng

Nếu vấn đề ban đầu là HTTPS, dùng một client HTTPS có giới hạn thời gian. Với tên ứng dụng thật của lab:

```bash
curl -4 --head --connect-timeout 3 --max-time 8 https://app.lab.example/
```

Nếu đang đối chiếu IPv6 và có endpoint IPv6 phù hợp:

```bash
curl -6 --head --connect-timeout 3 --max-time 8 https://app.lab.example/
```

`--head` gửi yêu cầu HEAD; `--connect-timeout` và `--max-time` giới hạn các phần tương ứng của phép thử. Kết quả vẫn cần đọc theo từng giai đoạn: tên, kết nối, TLS rồi HTTP. [Tài liệu curl](https://curl.se/docs/manpage.html).

Đọc HTTP 403, 404 hoặc 405 khác với việc không kết nối TCP được. Một phản hồi HTTP chứng minh đã trao đổi tới một HTTP endpoint theo đường đi của client, nhưng không tự chứng minh thao tác nghiệp vụ cần dùng đã thành công. Một server cũng có thể không hỗ trợ HEAD dù GET thích hợp.

### Giữ hostname khi cần tách riêng bước phân giải

Trong một lab đã xác minh IP của đúng dịch vụ, có thể dùng `--resolve` để chỉ định địa chỉ cho tên/cổng của phép thử, vẫn giữ hostname trong HTTPS:

```bash
curl --head --connect-timeout 3 --max-time 8 \
  --resolve app.lab.example:443:198.51.100.20 \
  https://app.lab.example/
```

Địa chỉ là minh họa cần thay. Đây là một phép so sánh có điều kiện, không phải sửa cấu hình DNS. Không dùng IP khác chỉ vì nó trả lời ping.

Nếu có proxy, đường kết nối có thể khác phép probe trực tiếp. Ghi nhận cấu hình client/proxy theo môi trường; không xuất bừa các biến có chứa thông tin xác thực vào báo cáo.

Không bỏ xác minh TLS chỉ để biến lỗi chứng chỉ thành “mạng đã tốt”. Lỗi TLS là dữ kiện về một giai đoạn khác với ICMP và cần được báo đúng.

## 15. Một quy trình chẩn đoán ngắn, có điểm dừng

### Bước 1: Chốt câu hỏi

Ví dụ: “Từ máy Ubuntu A, ứng dụng không mở được HTTPS tới tên B lúc 09:10, qua VPN đang bật.”

Ghi family, IP được chọn và đường đi của client. Nếu chưa phân giải được tên, xử lý câu hỏi đó trước khi tuyên bố đã kiểm tra IP đích.

### Bước 2: Đọc trạng thái nguồn

Xem link, địa chỉ và route get cho IP cần dùng. Nếu route chọn sai interface so với thiết kế, giữ đầu ra và đối chiếu cấu hình quản lý mạng.

Không áp Netplan hoặc restart kết nối đang dùng cho phiên SSH như một bước đọc trạng thái.

### Bước 3: Thăm dò nhỏ

Dùng ping có giới hạn tới next hop/endpoint khi phù hợp chính sách. Ghi cả thành công lẫn nguồn thông báo lỗi.

Nếu ping không phản hồi, vẫn xem phép kiểm tra dịch vụ được phép thay vì kết luận toàn bộ traffic chết.

### Bước 4: Quan sát đường đi khi cần

Dùng tracepath hoặc traceroute phù hợp. Ghi phương thức, số probe, max hop và timeout. Nếu UDP và TCP khác nhau, giữ cả hai kết quả cùng ngữ cảnh.

Không lặp mọi chế độ khi câu hỏi đã được giải đáp. Chọn phép thử tiếp theo theo phần còn chưa biết.

### Bước 5: Đối chiếu dịch vụ và dữ liệu lớn

Dùng client đúng giao thức. Nếu nghi kích thước, thêm phép thử PMTU có giới hạn. Phân biệt lỗi tên, TCP, TLS và HTTP.

### Bước 6: Báo cáo phạm vi

Nêu điều đã đo, điều được bằng chứng hỗ trợ và điều chưa biết. Nếu cần kiểm tra đường về hoặc log tại gateway/server, ghi rõ nguồn dữ liệu cần bổ sung.

Một kết luận có ích có thể là:

> Tại thời điểm đo, route IPv4 chọn đúng VPN và TCP traceroute tới cổng 443 nhận phản hồi cuối. Ping Echo không phản hồi, còn client HTTPS lỗi chứng chỉ. Chưa có cơ sở coi thiếu Echo Reply là nguyên nhân lỗi ứng dụng; cần xử lý nhánh TLS với đúng hostname/chứng chỉ.

Đây là kết luận theo lớp có thể hành động, dù không phải mọi phép ping đều thành công.

## 16. Thực hành quan sát trong lab

### Phần A: Chuẩn bị tham số

Người quản trị lab cung cấp cho bạn:

- Máy Ubuntu nguồn và ngữ cảnh mạng cần kiểm tra.
- Interface đường ra hoặc thiết kế để đối chiếu.
- Gateway/next hop phù hợp.
- Một endpoint IP và tên ứng dụng.
- Giao thức/cổng cần dùng.
- Họ địa chỉ có hỗ trợ.
- Chính sách ICMP/probe đã biết, nếu có.

Nếu thiếu endpoint hoặc chỉ có các địa chỉ minh họa của bài, thực hiện phần phân tích dữ liệu giả định bên dưới. Không tự chọn một máy Internet bất kỳ để thay mục tiêu lab.

### Phần B: Thu thập bằng chứng

Với tài nguyên thật được cấp, làm theo trình tự:

1. Ghi thời điểm và ngữ cảnh host/VPN/namespace.
2. Xem link, địa chỉ và route get cho IP endpoint.
3. Ghi source, interface và next hop được chọn.
4. Xem neighbor theo loại link khi phù hợp.
5. Thực hiện một đợt ping nhỏ tới các đích đã chọn.
6. Chạy một tracepath hoặc UDP traceroute có giới hạn.
7. Chỉ thêm ICMP/TCP traceroute nếu nó giải quyết phần chưa biết.
8. Dùng client của dịch vụ cần kiểm tra.
9. Ghi kết luận cùng giới hạn của phép đo.

Không cần đổi route, firewall hoặc MTU để hoàn thành phần quan sát. Nếu thấy sai cấu hình, giữ bằng chứng để lập thay đổi riêng.

### Bảng kết quả

| Hạng mục | Dữ liệu cần ghi |
|---|---|
| Nguồn và thời điểm | Host/ngữ cảnh, timestamp |
| Đích | Tên và IP thực tế |
| Family | IPv4 hay IPv6 |
| Route | Source, interface, next hop |
| Loại probe | ICMP/UDP/TCP và cổng nếu có |
| Tham số | Count, max hop, timeout, kích thước |
| Ping | Số gửi/nhận, RTT, nguồn lỗi |
| Trace | Hop phản hồi, vị trí thiếu phản hồi, kết quả cuối |
| PMTU | Giá trị/thông báo nếu có |
| Dịch vụ | Giai đoạn thành công hoặc lỗi |
| Kết luận | Điều được xác nhận, giả thuyết và dữ liệu còn thiếu |

Một phép thử bị lỗi quyền hoặc thiếu công cụ phải được ghi là chưa thực hiện được phép đo, không chuyển thành một kết quả “đích không tới được”.

## 17. Các tình huống để tự phân tích

Các ca sau là dữ liệu giả định, độc lập với nhau. Không cộng số packet hay hợp nhất các đường đi của nhiều ca thành một sự cố.

### Ca A: Ping không được nhưng HTTPS hoạt động

Từ một máy Ubuntu trong lab, cùng endpoint IPv4 và trong cùng khoảng thời gian:

- Route get chọn interface/next hop đúng thiết kế.
- Ping gửi ba Echo Request, không nhận Echo Reply.
- UDP traceroute không có kết quả cuối trong giới hạn phép thử.
- TCP traceroute cổng 443 nhận phản hồi cuối từ địa chỉ endpoint.
- Client HTTPS với hostname đúng nhận HTTP 200 và không có lỗi TLS.

Yêu cầu:

1. Có đủ bằng chứng nói endpoint “không có mạng” không?
2. Ping không phản hồi đang nói chính xác điều gì?
3. Có biết chắc rule hoặc thiết bị nào lọc ICMP không?
4. Vì sao UDP và TCP trace có thể khác nhau?
5. Viết kết luận phù hợp với lỗi/phép đo được cung cấp.

### Ca B: Một hop RTT rất cao

Trích đầu ra giả định của một lần trace:

```text
 1  192.0.2.1       0.6 ms
 2  203.0.113.2     4.2 ms
 3  203.0.113.3   210.0 ms
 4  203.0.113.4    14.0 ms
 5  198.51.100.20  17.0 ms
```

Đợt ping nhỏ tới endpoint có RTT trong khoảng 16–20 ms. Chưa có số liệu tải hoặc log của router hop 3.

Yêu cầu:

1. Có thể kết luận link qua hop 3 làm mọi lưu lượng chậm ít nhất 210 ms không?
2. Có được tính `210 − 4,2` thành độ trễ riêng link 2→3 không?
3. Nêu hai khả năng cần xem xét.
4. Cần thêm bằng chứng gì để kết luận về tác động tới ứng dụng?
5. Viết một câu báo cáo không gọi hop 3 là “router hỏng”.

### Ca C: IPv4 được, IPv6 chưa có route

Trong ca này, hồ sơ tên của lab có cả địa chỉ IPv4 và IPv6 cho cùng hostname. Endpoint ở cả hai family được thiết kế có dịch vụ, nhưng máy nguồn có kết quả:

- Ping IPv4 nhận phản hồi.
- Route get IPv4 chọn đúng đường.
- Route get IPv6 báo không có route phù hợp.
- Ping IPv6 báo lỗi mạng không thể tới trước khi có Echo Reply.
- Client HTTPS buộc IPv4 hoạt động.
- Client HTTPS buộc IPv6 thất bại khi kết nối trong ngữ cảnh nguồn này.

Yêu cầu:

1. Có được dùng ping IPv4 để xác nhận đường IPv6 không?
2. Dữ liệu hỗ trợ ưu tiên điều tra phía nào?
3. Có đủ bằng chứng nói DNS không phân giải được không?
4. Vì sao cần buộc family khi so sánh?
5. Có nên tắt IPv6 toàn máy như bước chẩn đoán đầu tiên không?

### Ca D: Trace chạm giới hạn tự đặt

Bạn chạy traceroute một probe mỗi hop, TTL tối đa 8, timeout 1 giây. Bốn hop đầu có phản hồi; hop 5–8 là `*`. Chưa kiểm tra ứng dụng và chưa biết chiều dài đường đi dự kiến.

Yêu cầu:

1. Có được nói hop 4 là nơi làm đứt mạng không?
2. Có thể đường đi cần hơn 8 hop không?
3. Cần giữ những tham số nào khi báo cáo?
4. Nêu hai phép đối chiếu tiếp theo có mục tiêu.
5. Vì sao không tăng probe/tốc độ vô hạn để ép hop trả lời?

### Ca E: Vấn đề kích thước và thông báo cục bộ

Một route/tunnel của lab có thông tin PMTU 1450 trong phép quan sát. Ping IPv4 với `-M do` cho kết quả:

| Dữ liệu ping | Tổng IP packet theo giả định header chuẩn | Kết quả |
|---|---:|---|
| `-s 1372` | Cần tự tính | Có Echo Reply |
| `-s 1472` | Cần tự tính | Nguồn báo message too long, mtu=1450 |

Tracepath trong cùng bối cảnh hiển thị pmtu 1450. Không dùng IP option trong phép tính và chưa có kết quả ứng dụng.

Yêu cầu:

1. Tính tổng kích thước hai IP packet.
2. Với PMTU 1450 và giả định header của bài, mức dữ liệu ping tương ứng tối đa là bao nhiêu?
3. Thông báo cục bộ có chứng minh packet 1500 byte đã tới router xa rồi bị bỏ không?
4. Có đủ bằng chứng kết luận HTTPS đang lỗi do PMTU không?
5. Vì sao chưa nên đổi MTU mọi interface của máy?

### Ca F: Tên không phân giải, IP đã biết đi được

Trong lab, người quản trị đã xác nhận IP endpoint và chứng chỉ của ứng dụng. Kết quả:

- Công cụ phân giải trong ngữ cảnh của client không trả địa chỉ cho hostname.
- Ping trực tiếp IP nhận phản hồi.
- HTTPS dùng hostname bình thường lỗi ở giai đoạn phân giải.
- Phép HTTPS có chỉ định `--resolve` tới IP đã được xác nhận nhận HTTP 200 với xác minh TLS thành công.

Yêu cầu:

1. Nhánh nào được bằng chứng ưu tiên?
2. Có được nói mọi chức năng DNS trên toàn mạng đều hỏng không?
3. Vì sao giữ hostname khi dùng HTTPS quan trọng?
4. Phép `--resolve` có sửa DNS của máy không?
5. Có nên thay hostname trong ứng dụng bằng IP như một kết luận mặc định không?

## 18. Gợi ý tự đối chiếu

### Ca A

Chưa có cơ sở gọi endpoint mất mạng: HTTPS đã hoạt động trong điều kiện được mô tả. Ping chỉ không nhận Echo Reply trong mẫu đó.

Chưa xác định được rule hoặc thiết bị gây khác biệt. Có thể có chính sách theo giao thức, phản hồi/rate-limit hoặc điều kiện đường đi; cần log/chính sách để nêu nguyên nhân cụ thể.

Kết luận phù hợp:

> Endpoint HTTPS hoạt động trong phép thử với hostname đúng. ICMP Echo và UDP trace không hoàn tất theo tham số đã dùng, còn TCP probe cổng 443 nhận phản hồi cuối. Chưa xác định nguyên nhân thiếu phản hồi của các probe khác và không có bằng chứng từ dữ liệu này rằng HTTPS bị gián đoạn.

Không cần làm cho ping thành công mới công nhận kết quả HTTPS.

### Ca B

Không được coi RTT 210 ms là độ trễ bắt buộc cho mọi packet đi qua hop 3. RTT gồm xử lý và đường phản hồi; probe khác nhau không cho phép phép trừ đơn giản thành độ trễ link.

Có thể xem xét xử lý/rate-limit phản hồi ở router, đường về khác hoặc biến động theo flow/thời điểm. Chưa có số liệu để chọn chắc một khả năng.

Cần độ trễ/lỗi ứng dụng, các phép đo tới đích theo thời gian và quan sát của nút liên quan nếu được cấp quyền.

Một câu báo cáo phù hợp:

> Phản hồi chẩn đoán ở hop 3 có RTT cao trong lần đo, nhưng các hop sau và endpoint có RTT thấp hơn rõ. Chưa có bằng chứng rằng hop này làm tăng tương ứng độ trễ của lưu lượng ứng dụng.

### Ca C

IPv4 không xác nhận IPv6. Dữ kiện route get và lỗi kết nối buộc IPv6 hỗ trợ điều tra route/chính sách ở ngữ cảnh nguồn cho family đó.

Tên đã có địa chỉ theo dữ liệu ca, nên không gọi đây là lỗi “không phân giải được DNS”. Việc client chọn địa chỉ nào và có fallback thế nào có thể khác giữa chương trình; buộc family giúp giữ điều kiện phép thử.

Không cần tắt IPv6 toàn máy để quan sát. Ghi route, nguồn địa chỉ và cấu hình quản lý liên quan rồi xử lý theo thiết kế.

### Ca D

Hop 4 là nơi cuối nhận được phản hồi trong phép thử, chưa phải nơi đã xác định làm đứt traffic. Giới hạn 8 hop có thể ngắn hơn đường đi thực tế.

Báo cáo cần giữ đích/family, phương thức probe, số probe mỗi hop, max TTL, timeout, source và thời điểm.

Có thể kiểm tra dịch vụ thực tế hoặc dùng phương thức phù hợp với giao thức/cổng ứng dụng. Nếu cần và đã có phạm vi cho phép, tăng giới hạn hop/thời gian một cách có mục tiêu. Không tăng tốc độ vô hạn vì phản hồi có thể bị rate-limit và phép đo thêm tải vẫn không giải quyết được câu hỏi về chính sách.

### Ca E

Tính theo header IPv4 20 byte và ICMP 8 byte:

```text
1372 + 20 + 8 = 1400 byte IP packet
1472 + 20 + 8 = 1500 byte IP packet

1450 - 20 - 8 = 1422 byte dữ liệu ping
```

1422 là kết quả theo PMTU và giả định header của ca, không phải giá trị MTU nên áp cho mọi máy hay mọi giao thức.

Thông báo cục bộ không chứng minh packet lớn đã đi tới router xa. Kernel có thể từ chối gửi theo thông tin PMTU đang có.

Chưa có kết quả HTTPS nên chưa xác định nguyên nhân lỗi ứng dụng. Cần đối chiếu đúng flow/tunnel, phản hồi kích thước và hành vi client. Đổi MTU mọi interface làm mở rộng phạm vi thay đổi khi chưa biết thành phần cần xử lý.

### Ca F

Bằng chứng ưu tiên nhánh phân giải tên trong đúng ngữ cảnh client. Nó không nói mọi DNS trên toàn mạng đều hỏng.

Giữ hostname cho HTTPS giúp phép thử tiếp tục dùng tên ứng dụng cho các cơ chế liên quan như lựa chọn virtual host/TLS và xác minh danh tính. Gõ IP thay tên có thể tạo một phép thử khác và lỗi khác.

`--resolve` là ghi đè cho lần chạy client đó, không sửa hệ thống DNS. Thay hostname của ứng dụng bằng IP không phải phương án mặc định vì còn thay đổi quản trị endpoint, TLS và khả năng thay địa chỉ theo thiết kế.

## 19. Câu hỏi củng cố

1. Ping loopback thành công có chứng minh NIC vật lý hoạt động không?
2. Route get có tự chứng minh đường đi end-to-end không?
3. Gateway không trả Echo có chắc không chuyển tiếp packet không?
4. RTT của ping là một chiều hay khứ hồi?
5. Ba probe mất một có đủ để khẳng định mọi traffic mất 33,3% dài hạn không?
6. Dấu `*` ở hop trung gian nói chính xác điều gì?
7. Vì sao không lấy RTT hai hop trừ nhau thành độ trễ link chắc chắn?
8. Tracepath reached có chứng minh TCP 443 mở không?
9. TCP traceroute kết thúc có chứng minh TLS/HTTP thành công không?
10. `-n` có loại bỏ mọi nhu cầu phân giải nếu vẫn nhập hostname không?
11. IPv4 và IPv6 có cần đối chiếu riêng không?
12. Payload `-s 1472` có bằng Ethernet frame 1472 byte không?
13. Vì sao thông tin PMTU cần được đặt trong bối cảnh flow/route?
14. Khi chỉ thấy timeout, có biết ngay bên nào làm mất phản hồi không?
15. Phép kiểm tra dịch vụ có vai trò gì sau ping và trace?

### Đáp án ngắn

1. Không; loopback là đường đi nội bộ.
2. Không; nó cho biết quyết định route tại nguồn theo tham số lookup.
3. Không; chính sách Echo và forwarding có thể khác.
4. Khứ hồi.
5. Không; đó là mẫu rất nhỏ của probe đã gửi.
6. Không có phản hồi phù hợp trong thời gian chờ cho probe ấy.
7. Vì probe, xử lý và đường về có thể khác.
8. Không; reached theo cơ chế của tracepath, không phải phiên TCP.
9. Không; cần client giao thức để kiểm tra các giai đoạn đó.
10. Không; hostname đầu vào vẫn cần được chuyển thành địa chỉ.
11. Có; route và chính sách có thể khác.
12. Không; còn header IP/ICMP và các lớp đóng gói.
13. Vì nhiều đường, tunnel, family và chiều có thể có điều kiện khác.
14. Không; cần thêm bằng chứng về đường đi, đường về và chính sách.
15. Xác minh chính điều kiện mà người dùng cần, theo từng giai đoạn ứng dụng.

## 20. Ghi một báo cáo chẩn đoán có thể chuyển giao

Một báo cáo ngắn nên cho người khác tái hiện phép đo và biết phần nào chưa rõ:

```text
Triệu chứng và thời điểm:
Nguồn/ngữ cảnh/VPN/namespace:
Tên và IP endpoint:
Family, giao thức và cổng ứng dụng:

Đường đi tại nguồn:
  Interface/source/next hop theo route get:

Các probe đã chạy:
  Lệnh và giới hạn:
  Ping: số gửi/nhận, RTT, lỗi và nơi phát lỗi:
  Trace: phương thức, hop cuối có phản hồi, kết quả cuối:
  PMTU/kích thước nếu có:

Kiểm tra dịch vụ:
  Giai đoạn thành công hoặc lỗi:

Kết luận:
  Điều đã xác nhận:
  Giả thuyết chưa xác nhận:
  Dữ liệu cần bổ sung:
```

Tránh báo “router hop N hỏng” khi chỉ có một dấu sao, hoặc “mạng tốt” khi mới có ping. Có thể báo chính xác hơn: route nguồn chọn đường nào, loại probe nào nhận phản hồi, client ứng dụng dừng ở giai đoạn nào và cần quan sát thêm từ đâu.

Trên Ubuntu, đối chiếu các trang man đúng phiên bản:

```bash
man ping
man tracepath
man traceroute
man ip-route
man ip-neighbour
```

Quy trình có ích khi mỗi phép thử giải quyết một câu hỏi cụ thể. Khi đã có đủ bằng chứng cho bước xử lý tiếp theo, dừng việc gửi thêm probe và chuyển sang thay đổi có phạm vi rõ theo quy trình quản trị.
