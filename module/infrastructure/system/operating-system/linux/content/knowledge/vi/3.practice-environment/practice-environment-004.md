# Thiết lập mạng NAT, bridge và host-only cho máy ảo

Một máy Ubuntu trong VM có thể tải gói từ Internet nhưng host không kết nối trực tiếp được tới dịch vụ trong VM. Trường hợp khác, host truy cập VM bình thường nhưng VM không ra Internet. Hai hiện tượng này có thể hoàn toàn đúng với chế độ mạng đã chọn, không phải lỗi cấu hình Ubuntu.

Bài học thuộc chương Môi trường thực hành của module OPERATING_SYSTEM_LINUX. Nội dung hướng dẫn chọn và kiểm chứng NAT, bridged và host-only bằng VirtualBox với Ubuntu guest, tạo nền cho các bài APT, Snap, SSH và Netplan. Với hypervisor khác, giữ cách suy luận theo phạm vi kết nối nhưng đối chiếu tên chức năng và hành vi trong tài liệu tương ứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt card mạng ảo, chế độ gắn card và cấu hình IP bên trong guest.
- Chọn NAT, bridged hoặc host-only theo chiều kết nối cần có.
- Thiết lập từng chế độ và xác minh địa chỉ, route, DNS.
- Hiểu khi nào cần port forwarding để host truy cập dịch vụ qua NAT.
- Chẩn đoán kết nối theo từng lớp trước khi thay đổi cấu hình mạng hoặc tường lửa.

## 1. Hai lớp cấu hình phải cùng phù hợp

**Lớp hypervisor** quyết định card mạng ảo nối vào đâu: một mạng NAT, mạng vật lý qua bridge hay mạng riêng host-only. **Lớp guest** quyết định card đó dùng địa chỉ, route và DNS nào.

```text
Ứng dụng trong Ubuntu
        ↓
IP, route, DNS và tường lửa của guest
        ↓
Card mạng ảo
        ↓
Chế độ gắn card trong hypervisor
        ↓
Host, mạng lab hoặc mạng vật lý tùy chế độ
```

Bật DHCP trong Ubuntu chưa đủ nếu card bị ngắt cáp ảo hoặc không có DHCP server trên mạng đã gắn. Ngược lại, chọn đúng NAT vẫn chưa giúp ứng dụng kết nối nếu guest giữ một IP tĩnh thuộc mạng khác.

Một VM có thể có nhiều card. Phạm vi kết nối thực tế là kết quả của tất cả card, route và quy tắc đang hoạt động, không chỉ card bạn đang nhìn trong một tab.

## 2. So sánh theo chiều kết nối

Các đặc điểm sau mô tả cấu hình VirtualBox thông thường, chưa thêm định tuyến hoặc chia sẻ Internet riêng:

| Nhu cầu | NAT | Bridged | Host-only |
| --- | --- | --- | --- |
| Guest tạo kết nối ra Internet/LAN | Thường có qua host | Có nếu mạng vật lý cho phép | Không có sẵn |
| Host kết nối dịch vụ guest | Qua port forwarding hoặc một card khác | Theo địa chỉ guest nếu mạng cho phép | Theo địa chỉ trên mạng host-only |
| VM trên cùng host giao tiếp trực tiếp | NAT riêng từng VM không mặc nhiên cho phép | Theo mạng vật lý và chính sách mạng | Có khi cùng mạng host-only |
| Máy khác trong LAN kết nối guest | Không trực tiếp theo mặc định | Có thể nếu route và tường lửa cho phép | Không có sẵn |
| Guest trở thành một nút trên LAN vật lý | Không theo cách bridged | Có | Không |

Đối chiếu hành vi chi tiết với [các chế độ mạng VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/networkingdetails.html).

Cần phân biệt **NAT** của từng VM với **NAT Network** của VirtualBox. NAT Network có thể nối nhiều VM trong cùng mạng và cho chúng đi ra ngoài. Chọn mục này thay cho NAT sẽ thay đổi giả định về liên lạc giữa các VM.

### Bridge của VM khác bridge cấu hình trong Ubuntu

Trong bài này, “bridged” là cách hypervisor đưa card guest nối với mạng của host. Guest thường vẫn nhìn thấy một card Ethernet thông thường. Bạn không cần tạo một giao diện bridge trong Netplan chỉ để sử dụng chế độ Bridged Adapter của VirtualBox.

Netplan cũng có khả năng tạo bridge bên trong Ubuntu cho các kiến trúc mạng khác. Đó là một lớp cấu hình riêng. [Ví dụ cấu hình mạng Netplan](https://netplan.readthedocs.io/en/stable/examples/).

## 3. Chuẩn bị bài thực hành

Cần có:

- Một VM Ubuntu hoạt động, truy cập được bằng console của hypervisor.
- Quyền chỉnh card mạng VM và đủ quyền sử dụng mạng nơi thực hành.
- Snapshot trước thay đổi và bản ghi cấu hình hiện tại.
- Ubuntu guest đã được cấu hình DHCP cho card sẽ dùng trong bài.
- Nếu thử SSH: OpenSSH server trong guest và SSH client trên host đã sẵn sàng.

Các bước đầu chỉ dùng **một card**, tắt các card bổ sung để dễ xác định đường đi. Thay chế độ khi VM đã shutdown sạch giúp quy trình rõ ràng. Việc đổi card có thể ngắt SSH; luôn sử dụng console cho thao tác khôi phục.

Ghi cấu hình ban đầu:

```bash
hostname
ip -brief link
ip -brief address
ip route
ip -6 route
resolvectl status
```

`resolvectl` dùng trên Ubuntu có systemd-resolved; nếu môi trường không có dịch vụ này, xem thông tin DNS qua công cụ quản lý mạng của bản cài. Không ghi đè `/etc/resolv.conf` chỉ vì lệnh truy vấn không có kết quả mong đợi. [Tài liệu cấu hình mạng Ubuntu](https://ubuntu.com/server/docs/explanation/networking/configuring-networks/).

Tên card như `enp0s3` hoặc `ens18` phụ thuộc VM. Dùng tên thực tế, không sao chép tên trong ví dụ của một máy khác.

## 4. Thiết lập NAT cho truy cập ra ngoài

### Cấu hình ở hypervisor

Khi VM đã tắt:

1. Mở Settings của đúng VM, vào Network.
2. Bật Adapter 1 và chọn Attached to: NAT.
3. Kiểm tra Cable Connected được bật.
4. Chưa tạo port forwarding; tắt các card khác trong lần thử này.
5. Khởi động guest và mở console.

Tên hoặc vị trí một số mục có thể khác theo phiên bản, nhưng cần xác nhận đúng **NAT của card VM**.

### Kiểm tra trong guest

```bash
ip -brief address
ip route
getent ahosts archive.ubuntu.com
```

Đọc địa chỉ card ngoài loopback và default route. Với cấu hình NAT mặc định thường gặp, guest có thể nằm trong mạng `10.0.2.0/24`; đây là ví dụ, không phải địa chỉ bắt buộc của mọi VM.

Lệnh `getent` thử việc phân giải tên theo cơ chế của hệ thống. Có kết quả DNS chưa chứng minh mọi kết nối Internet đều hoạt động; không có kết quả cũng chưa xác định ngay lỗi ở DNS server, vì guest có thể chưa có route ra ngoài.

Để kiểm tra một ứng dụng, dùng đúng giao thức của ứng dụng đó. Nếu guest đã có `curl`, ví dụ:

```bash
curl -I --connect-timeout 5 https://ubuntu.com
```

Một phản hồi HTTP xác nhận được đường kết nối tới đích cụ thể tại thời điểm thử; nó không kiểm tra toàn bộ Internet. Nếu công cụ chưa cài, ghi bước đó chưa thực hiện được thay vì cài thêm ngoài kế hoạch.

### Vì sao host không SSH thẳng tới IP NAT?

NAT riêng của VirtualBox không đưa subnet nội bộ của guest thành mạng mà host có thể trực tiếp định tuyến tới theo cách host-only. Việc guest truy cập ra ngoài được không đồng nghĩa host dùng IP nội bộ đó để kết nối vào guest được.

Nếu chỉ cần host truy cập SSH, có thể tạo một luật chuyển tiếp cụ thể thay vì chuyển cả VM sang bridge.

## 5. Tùy chọn: host vào SSH của guest qua NAT

### Kiểm tra dịch vụ guest trước

Trong console Ubuntu:

```bash
ss -lnt
```

Tìm cổng SSH đã cấu hình, thường là 22. Chú ý địa chỉ lắng nghe: nếu dịch vụ chỉ lắng nghe `127.0.0.1` trong guest, nó không tự nhận kết nối tới địa chỉ card guest. `ss -lnt` hiển thị socket TCP đang nghe bằng địa chỉ và cổng số. [Hướng dẫn ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html).

Nếu OpenSSH server chưa được chuẩn bị, làm theo [hướng dẫn OpenSSH server trên Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/) trong phạm vi bài thực hành cho phép. Chưa có dịch vụ lắng nghe thì port forwarding không thể tự tạo ra dịch vụ đó.

### Tạo luật trong VirtualBox

Tại phần Port Forwarding của card NAT, tạo luật minh họa:

| Trường | Giá trị |
| --- | --- |
| Name | `lab-ssh` |
| Protocol | TCP |
| Host IP | `127.0.0.1` |
| Host Port | `2222` |
| Guest IP | Để trống khi dùng DHCP NAT mặc định được hỗ trợ; nếu guest dùng IP tĩnh, khai báo đúng IP đó |
| Guest Port | `22`, hoặc cổng SSH thực tế |

Host port phải chưa bị chương trình khác sử dụng. Gắn Host IP vào `127.0.0.1` giới hạn điểm nghe phía host vào loopback IPv4, phù hợp cho bài chỉ cần truy cập từ host. Không để trống Host IP rồi mặc nhiên coi điểm nghe chỉ có trên loopback. [Port forwarding NAT của VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/networkingdetails.html#network_nat).

### Kết nối từ terminal của host

Giả sử tài khoản guest có tên `labuser`:

```bash
ssh -p 2222 labuser@127.0.0.1
```

Thay `labuser` bằng tài khoản thật trên Ubuntu guest. Lệnh này chạy ở host; `127.0.0.1` ở đây là host, nơi hypervisor tiếp nhận rồi chuyển kết nối vào guest.

Trong lần kết nối đầu, xác minh danh tính máy chủ theo fingerprint trước khi chấp nhận. Nếu SSH báo thay đổi host key sau khi dựng lại VM, đối chiếu máy đích và thông tin khóa; không tắt kiểm tra host key để làm mất cảnh báo.

Khi không cần luật nữa, xóa riêng luật `lab-ssh` bằng chức năng của hypervisor. Không xóa hay thay toàn bộ cấu hình mạng host để dọn bài.

## 6. Thiết lập host-only cho mạng riêng host–guest

Host-only phù hợp khi muốn host quản trị guest và các VM lab giao tiếp với nhau mà không tự nối mạng đó ra LAN vật lý.

### Tạo mạng host-only

Trong công cụ Network/Network Manager của VirtualBox:

1. Tạo hoặc chọn một mạng host-only dành riêng cho lab.
2. Ghi địa chỉ/prefix của adapter host và cấu hình DHCP server của mạng đó.
3. Kiểm tra subnet không trùng mạng LAN, VPN hoặc mạng lab khác đang dùng.
4. Nếu dùng DHCP cho bài này, bật DHCP và bảo đảm dải cấp không chứa địa chỉ host hoặc các địa chỉ tĩnh đã dành trước.

Ví dụ minh họa, chỉ dùng khi không xung đột và hypervisor cho phép:

```text
Mạng lab:       192.168.56.0/24
Host adapter:   192.168.56.1
DHCP range:    192.168.56.100–192.168.56.150
```

Các giá trị trên là thiết kế mẫu, không phải địa chỉ sẵn có để nhập mà chưa kiểm tra. Một số host hoặc bản VirtualBox giới hạn dải host-only được phép; chọn dải hợp lệ theo tài liệu nền tảng thay vì nới quyền toàn bộ dải mạng.

### Gắn guest vào mạng đó

Tắt guest, chọn Adapter 1: Host-only Adapter hoặc Host-only Network tùy nền tảng. Chọn **đúng tên mạng vừa tạo**, giữ cáp ảo kết nối và chưa bật card NAT thứ hai. Khởi động lại guest.

Trong guest:

```bash
ip -brief address
ip route
ip -6 route
```

Địa chỉ guest phải phù hợp mạng host-only. Có địa chỉ link-local IPv6 hoặc một địa chỉ tự gán chưa chắc chứng minh DHCP IPv4 thành công.

Trong ví dụ này, host-only không được dùng làm đường ra ngoài, nên việc không có default route Internet là kết quả có thể đúng. Không đặt địa chỉ host làm gateway chỉ vì nó là địa chỉ đầu tiên: host chưa chắc đang định tuyến hoặc chia sẻ kết nối.

### Kiểm tra host–guest

Từ host, dùng địa chỉ guest vừa quan sát. Ví dụ **chỉ khi guest thực sự được cấp `192.168.56.101`** và tài khoản là `labuser`:

```bash
ssh labuser@192.168.56.101
```

Không cần NAT port forwarding cho kết nối trực tiếp trên mạng host-only đó. DHCP có thể cấp lại địa chỉ sau này; ghi kết quả thực tế thay vì dùng một IP cũ vô thời hạn.

Host-only vẫn cho phép guest tiếp cận những dịch vụ host lắng nghe trên mạng đó nếu tường lửa cho phép. Nó không đồng nghĩa host bị tách hoàn toàn khỏi guest. Nếu cần chỉ các VM nói chuyện với nhau và không cần host tham gia, xem chế độ Internal Network theo thiết kế lab.

## 7. Thiết lập bridged khi guest cần hiện diện trên LAN

Chỉ thực hành phần này trên một mạng bạn được phép đưa VM vào, chẳng hạn mạng lab riêng. Một số mạng doanh nghiệp, Wi-Fi công cộng hoặc mạng có kiểm soát truy cập có thể không chấp nhận thêm guest theo cách bridge.

Khi guest đã tắt:

1. Chọn Bridged Adapter cho card đang thử.
2. Chọn đúng card vật lý host đang sử dụng: Ethernet hoặc Wi-Fi phù hợp.
3. Giữ Cable Connected, tắt các card phụ cho lần quan sát này.
4. Khởi động guest với DHCP đã chuẩn bị.
5. Kiểm tra IP, route và DNS bằng các lệnh ở phần đầu.

Trong cấu hình DHCP thông thường, guest nhận cấu hình từ mạng LAN thay vì DHCP NAT nội bộ của VirtualBox. Nó là một điểm mạng mà các thiết bị khác có thể tiếp cận tùy tường lửa, định tuyến và chính sách mạng.

Không giả định bridge qua Wi-Fi luôn hoạt động giống Ethernet. Driver và cách hypervisor xử lý card không dây có thể tạo giới hạn; khi không nhận địa chỉ, kiểm tra lựa chọn card và chính sách mạng trước khi sửa Ubuntu. [Phần Bridged Networking của VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/networkingdetails.html#network_bridged).

### Kiểm chứng mà không mở rộng phạm vi bài

- Guest có địa chỉ thuộc mạng dự kiến không?
- Default route có đúng gateway LAN không?
- DNS có phù hợp mạng không?
- Host có thể kết nối tới đúng dịch vụ guest đã chuẩn bị không?
- Dịch vụ guest hiện có thể bị các máy khác trong LAN nhìn thấy theo thiết kế không?

Không chạy dò tìm toàn mạng để chứng minh bridged hoạt động. Một kết nối tới dịch vụ lab đã biết là đủ cho mục tiêu bài.

Kết thúc phần thử, đưa VM trở lại cấu hình lab dự kiến và kiểm tra lại. Không để bridge bật ngoài ý muốn chỉ vì bài đã làm xong.

## 8. Kết hợp NAT và host-only khi đã hiểu từng mạng

Một thiết kế thuận tiện cho bài quản trị:

```text
Guest Ubuntu
├── Card 1: NAT ── đường ra kho phần mềm
└── Card 2: host-only ── host quản trị guest
```

Chỉ thêm card thứ hai sau khi hai chế độ độc lập đã hoạt động. Card mới trong guest có thể chưa có cấu hình DHCP hoặc chưa được NetworkManager/Netplan quản lý theo ý muốn; việc thêm phần cứng không luôn tự hoàn tất cấu hình IP.

Khi dùng hai card, mục tiêu thông thường của thiết kế trên là default route đi qua NAT, còn mạng host-only có route trực tiếp tới subnet lab. Tránh để một DHCP hoặc cấu hình gateway không cần thiết tạo đường mặc định cạnh tranh.

Có thể kiểm tra đường đi tới một địa chỉ guest/host cụ thể bằng `ip route get`, thay giá trị ví dụ bằng địa chỉ thực tế:

```bash
ip route get 192.168.56.1
```

Lệnh truy vấn route không gửi một phép kiểm tra kết nối tới đích; nó cho biết kết quả lựa chọn route của kernel. [Hướng dẫn ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html).

Thiết kế có NAT vẫn cho guest đường ra ngoài. Nếu bài yêu cầu cô lập mạng, phải xem lại cả IPv4, IPv6 và mọi card đang hoạt động; không chỉ nhìn card host-only.

## 9. Chẩn đoán kết nối theo thứ tự

| Bước | Kiểm tra | Nếu sai, xem ở đâu? |
| --- | --- | --- |
| 1 | Đúng VM, card được bật và cáp ảo kết nối | Cấu hình hypervisor |
| 2 | Guest thấy đúng giao diện | Phần cứng ảo, tên card và driver |
| 3 | IP/prefix thuộc mạng dự kiến | DHCP server, profile mạng, Netplan/NetworkManager |
| 4 | Route tới đích đi đúng card | Bảng route, gateway, cấu hình nhiều card |
| 5 | Phân giải được tên cần dùng | DNS sau khi đường đi IP đã phù hợp |
| 6 | Dịch vụ có lắng nghe đúng địa chỉ/cổng | `ss -lnt`, cấu hình ứng dụng |
| 7 | Luồng được tường lửa và port forwarding cho phép | Guest, host, hypervisor và mạng ngoài |
| 8 | Xác thực ứng dụng thành công | Tài khoản, khóa và quyền ứng dụng |

### Đọc đúng triệu chứng

- `Connection refused`: có thể đã tới một điểm trả lời nhưng không có dịch vụ nghe hoặc có quy tắc từ chối; không phải bằng chứng chắc chắn sai mật khẩu.
- Kết nối chờ rồi timeout: cần kiểm tra đường đi, lọc gói và đích; không kết luận ngay dịch vụ chưa cài.
- SSH hỏi mật khẩu rồi báo từ chối: đường TCP đã hoạt động tới một SSH server, cần kiểm tra tài khoản và cơ chế xác thực.
- `ping` thất bại: chưa đủ để nói mọi giao thức đều hỏng, vì ICMP có thể bị chặn hoặc bị giới hạn.

Không tắt toàn bộ tường lửa host hoặc guest để chữa mọi lỗi. Trước hết xác định luồng nguồn–đích–giao thức–cổng cần có, rồi kiểm tra quy tắc phù hợp. Trường hợp chưa có dịch vụ nghe không thể sửa bằng việc mở thêm cổng.

## 10. Bài tự luyện và tiêu chí đạt

### Đề bài

Chọn chế độ và cách truy cập cho ba nhu cầu độc lập:

1. Một VM cần tải gói từ Internet; chỉ host cần SSH vào VM.
2. Hai VM cần giao tiếp với nhau và host cần quản trị chúng; không muốn tự nối mạng lab ra ngoài.
3. Một VM cung cấp dịch vụ thử nghiệm mà một máy khác trong LAN lab được phép truy cập trực tiếp.

Với từng nhu cầu, ghi card, subnet thực tế, default route, địa chỉ/cổng dùng để kết nối và một kết quả kiểm chứng.

### Gợi ý tự đối chiếu

1. NAT phù hợp; SSH có thể dùng chuyển tiếp `127.0.0.1:2222` tới cổng guest đã chuẩn bị. Phải kiểm tra dịch vụ và tài khoản.
2. Host-only cùng một mạng phù hợp. Chưa thêm NAT hay định tuyến/chia sẻ Internet nếu mục tiêu là không tạo đường ra ngoài.
3. Bridged có thể phù hợp khi mạng và chủ quản cho phép. Dùng IP guest thực tế, kiểm tra tường lửa và phạm vi dịch vụ, rồi đưa về cấu hình lab sau thử nghiệm.

Bài đạt yêu cầu khi bạn giải thích được **chiều kết nối**, tìm được địa chỉ và route thật, và kiểm chứng một dịch vụ có chủ đích. Chỉ chụp ảnh menu chọn NAT, bridged hoặc host-only chưa chứng minh mạng đã hoạt động theo yêu cầu.