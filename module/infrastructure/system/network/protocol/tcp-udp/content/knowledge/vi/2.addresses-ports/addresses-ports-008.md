# Xung đột địa chỉ, chiếm cổng và nguyên tắc tái sử dụng

Một dịch vụ mạng có thể không khởi động được dù chương trình không có lỗi cú pháp hay lỗi xử lý dữ liệu. Máy có thể đã gán cùng một địa chỉ IP cho hai thiết bị, một tiến trình khác có thể đang giữ cổng mà dịch vụ cần, hoặc socket mới có thể xung đột với socket đang tồn tại trên một địa chỉ wildcard. Muốn xử lý đúng, cần xác định xung đột xảy ra ở **địa chỉ mạng**, **điểm cuối socket** hay **trạng thái kết nối**.

Bài học này tập trung vào cách hệ điều hành quản lý địa chỉ và cổng khi ứng dụng dùng TCP hoặc UDP. Nội dung cũng giải thích ý nghĩa của `bind`, cổng tạm thời, `TIME_WAIT`, `SO_REUSEADDR` và `SO_REUSEPORT`, cùng các bước chẩn đoán trên Linux và Windows.

## 1. Địa chỉ IP và cổng xác định điều gì?

Địa chỉ IP giúp định tuyến gói tin đến một giao diện mạng hoặc một điểm đến trong mạng. Cổng TCP hoặc UDP giúp hệ điều hành chuyển dữ liệu đến socket phù hợp ở máy đích. Hai lớp định danh này giải quyết hai vấn đề khác nhau:

- **Địa chỉ IP** trả lời dữ liệu cần đến máy hoặc giao diện nào.
- **Cổng** giúp phân biệt dịch vụ hoặc socket nào trên máy đó nhận dữ liệu.
- **Giao thức vận chuyển** xác định cách diễn giải cổng và dữ liệu: TCP và UDP có không gian cổng riêng.

Vì vậy, TCP port 5353 và UDP port 5353 là hai điểm cuối khác nhau. Một ứng dụng có thể mở TCP và UDP trên cùng một số cổng nếu không có xung đột khác. Ngược lại, hai tiến trình cùng muốn nhận TCP trên một địa chỉ và cổng trùng nhau thường sẽ gặp lỗi bind, trừ khi chúng sử dụng cơ chế chia sẻ socket được hệ điều hành hỗ trợ.

Một điểm cuối cục bộ thường được mô tả bằng bộ ba **giao thức, địa chỉ IP cục bộ và cổng cục bộ**. Với một kết nối TCP đã thiết lập, hệ điều hành còn phân biệt đầu bên kia bằng địa chỉ IP và cổng từ xa. Do đó, một máy chủ có thể dùng cùng cổng TCP để phục vụ nhiều máy khách đồng thời.

Ví dụ, nhiều kết nối đến máy chủ web có thể cùng dùng cổng TCP 443 ở phía máy chủ, nhưng mỗi kết nối có địa chỉ hoặc cổng phía máy khách khác nhau:

| Giao thức | IP máy khách | Cổng máy khách | IP máy chủ | Cổng máy chủ |
|---|---|---:|---|---:|
| TCP | 192.0.2.21 | 51001 | 198.51.100.10 | 443 |
| TCP | 192.0.2.22 | 51002 | 198.51.100.10 | 443 |
| TCP | 192.0.2.23 | 51003 | 198.51.100.10 | 443 |

Các kết nối được phân biệt bởi bộ bốn địa chỉ/cổng hai đầu, cùng với giao thức vận chuyển. Đây là lý do một máy chủ không cần một cổng lắng nghe riêng cho từng máy khách.

## 2. Xung đột địa chỉ IP

Xung đột địa chỉ IP xảy ra khi hai thiết bị trong cùng phạm vi mạng cần phân biệt nhau nhưng lại sử dụng cùng một địa chỉ. Trường hợp thường gặp là một máy được cấu hình IP tĩnh trùng với địa chỉ mà DHCP cấp cho thiết bị khác, hoặc hai máy cùng được cấu hình thủ công một địa chỉ.

Trên mạng IPv4 Ethernet, các thiết bị thường dùng ARP để tìm địa chỉ MAC tương ứng với một địa chỉ IPv4 trong mạng cục bộ. Khi hai thiết bị cùng nhận một IP, các phản hồi ARP có thể khiến ánh xạ IP–MAC trong bộ nhớ đệm của máy khác thay đổi qua lại. Hậu quả có thể là kết nối chập chờn, gói tin đến nhầm thiết bị hoặc một thiết bị không thể liên lạc ổn định.

IPv6 có cơ chế **Duplicate Address Detection (DAD)** trong Neighbor Discovery. Trước khi sử dụng một địa chỉ unicast, thiết bị có thể kiểm tra xem địa chỉ đó đã được một nút khác dùng trên liên kết hay chưa. Nếu phát hiện trùng lặp, địa chỉ không được đưa vào sử dụng bình thường.

Không phải mọi trường hợp hai mạng có cùng địa chỉ riêng đều là xung đột trực tiếp. Ví dụ, hai văn phòng độc lập đều dùng `192.168.1.0/24` có thể hoạt động riêng rẽ. Khi nối hai mạng qua VPN hoặc định tuyến, các dải địa chỉ chồng lấn có thể khiến máy không biết nên gửi lưu lượng qua đường nào. Đây là vấn đề chồng lấn không gian địa chỉ và định tuyến; nó khác với hai thiết bị cùng trả lời ARP cho một IP trên cùng liên kết.

**Dấu hiệu thường gặp** của xung đột địa chỉ gồm cảnh báo hệ điều hành về IP trùng lặp, kết nối lúc được lúc mất, ánh xạ ARP thay đổi bất thường, hoặc thông báo Neighbor Discovery về địa chỉ IPv6 trùng. Hãy kiểm tra cấu hình IP tĩnh, phạm vi DHCP, VLAN và các thiết bị mới được đưa vào mạng trước khi kết luận lỗi nằm ở TCP hoặc UDP.

## 3. `bind` và việc chiếm cổng

Trước khi một máy chủ có thể nhận kết nối TCP hoặc datagram UDP tại một điểm cuối cụ thể, ứng dụng thường yêu cầu hệ điều hành gắn socket với địa chỉ và cổng cục bộ bằng lời gọi `bind`.

- `bind` với một địa chỉ IP cụ thể yêu cầu địa chỉ đó thuộc về máy hoặc giao diện phù hợp.
- `bind` với địa chỉ wildcard IPv4 `0.0.0.0` yêu cầu nhận trên các địa chỉ IPv4 cục bộ phù hợp.
- Wildcard IPv6 `::` có phạm vi phụ thuộc cấu hình socket và hệ điều hành; trên một số hệ thống socket IPv6 có thể đồng thời nhận lưu lượng IPv4-mapped nếu chế độ dual-stack được bật.
- `listen` chuyển một socket TCP đã bind sang trạng thái chờ kết nối đến. UDP không có thao tác `listen` theo nghĩa TCP; ứng dụng thường bind rồi nhận datagram.

Ví dụ, một tiến trình đã bind TCP `0.0.0.0:8080`. Tiến trình khác sau đó muốn bind TCP `192.0.2.10:8080` có thể bị từ chối vì socket wildcard đầu tiên đã bao phủ địa chỉ cụ thể đó. Kết quả chính xác còn phụ thuộc hệ điều hành và các tùy chọn socket.

Một số lỗi thường gặp:

| Thông báo hoặc mã lỗi | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| `EADDRINUSE` / `WSAEADDRINUSE` — Address already in use | Điểm cuối cục bộ bị một socket khác chiếm hoặc xung đột theo chính sách bind | Kiểm tra giao thức, địa chỉ cụ thể hay wildcard, cổng và tiến trình đang giữ socket |
| `EADDRNOTAVAIL` / `WSAEADDRNOTAVAIL` — Cannot assign requested address | Địa chỉ yêu cầu bind không được gán cho máy hoặc không hợp lệ trong ngữ cảnh đó | Kiểm tra địa chỉ trên giao diện, family IPv4/IPv6 và cấu hình mạng |
| `EACCES` / `WSAEACCES` — Permission denied | Quyền hệ thống hoặc chính sách bảo mật không cho phép thao tác | Kiểm tra quyền chạy, chính sách hệ điều hành và cổng được bảo vệ |

Đừng đồng nhất lỗi `Address already in use` với xung đột địa chỉ IP. Lỗi bind thường nói về việc cấp phát điểm cuối socket cục bộ; xung đột IP nói về việc nhiều thiết bị trong mạng sử dụng cùng địa chỉ. Hai vấn đề có thể xuất hiện độc lập.

## 4. Cổng tạm thời và vòng đời kết nối TCP

Khi ứng dụng TCP làm máy khách và không chỉ định cổng nguồn, hệ điều hành thường tự chọn một **cổng tạm thời** (*ephemeral port*) trong dải được cấu hình. Kết nối có thể được mô tả bằng bộ bốn:

```text
TCP, local 192.0.2.21:51001, remote 198.51.100.10:443
```

Mỗi kết nối đang hoạt động phải có định danh đủ để hệ điều hành phân biệt nó với những kết nối khác. Vì thế, nhiều kết nối từ cùng máy khách đến cùng máy chủ có thể dùng các cổng nguồn khác nhau. Dải cổng tạm thời và cách chọn cổng phụ thuộc hệ điều hành; không nên giả định mọi máy đều dùng cùng một khoảng số.

Khi một kết nối TCP đóng, một đầu có thể đi vào trạng thái `TIME_WAIT`. Trạng thái này giúp TCP xử lý các segment cũ còn có thể xuất hiện trên mạng và bảo đảm ACK cuối cùng có cơ hội được truyền lại nếu cần. `TIME_WAIT` được duy trì trong ngăn xếp TCP của hệ điều hành; nó không có nghĩa tiến trình ứng dụng vẫn đang chạy.

`TIME_WAIT` có thể làm một số thao tác bind hoặc tái sử dụng cùng bộ bốn địa chỉ/cổng bị trì hoãn. Tuy nhiên, sự hiện diện của `TIME_WAIT` không đồng nghĩa mọi lần khởi động lại máy chủ trên cùng cổng đều thất bại. Khả năng bind lại phụ thuộc hệ điều hành, địa chỉ cục bộ, trạng thái các kết nối trước và tùy chọn socket.

Nếu máy khách tạo rất nhiều kết nối ngắn trong thời gian ngắn, số cổng tạm thời sẵn có có thể trở thành giới hạn. Đây là tình trạng cạn cổng tạm thời, khác với việc một dịch vụ máy chủ chiếm cổng lắng nghe. Các cách xử lý ở cấp thiết kế gồm tái sử dụng kết nối khi phù hợp, giới hạn tốc độ tạo kết nối, quản lý thời gian sống kết nối và mở rộng dải cổng theo chính sách hệ thống.

## 5. Tái sử dụng địa chỉ và cổng: hiểu đúng các tùy chọn socket

Hệ điều hành cung cấp các tùy chọn socket để điều khiển cách nhiều socket có thể gắn với những điểm cuối giống hoặc chồng lấn. Tên tùy chọn có vẻ gần nhau nhưng mục đích và quy tắc không hoàn toàn giống nhau.

### `SO_REUSEADDR`

`SO_REUSEADDR` điều chỉnh một số quy tắc bind lại địa chỉ/cổng. Một tình huống thường gặp là khởi động lại máy chủ TCP sau khi các kết nối trước đã đóng và một số kết nối còn ở `TIME_WAIT`. Trên hệ điều hành hỗ trợ, đặt tùy chọn này trước `bind` có thể cho phép máy chủ bind lại trong những điều kiện nhất định.

Tuy nhiên, ý nghĩa cụ thể khác nhau giữa các hệ điều hành. Trên Linux, tùy chọn này có thể hỗ trợ bind lại trong các trường hợp nhất định nhưng không cho phép hai tiến trình tùy ý cùng chiếm một TCP listener đang hoạt động. Trên Windows, `SO_REUSEADDR` có quy tắc chia sẻ khác và trong một số tình huống có thể cho phép một socket bind vào cổng đã được socket khác dùng, tạo hành vi khó dự đoán. Ứng dụng Windows cần xem xét `SO_EXCLUSIVEADDRUSE` khi muốn giữ quyền sử dụng độc quyền một điểm cuối.

Vì vậy, không nên bật `SO_REUSEADDR` một cách máy móc để chữa mọi lỗi `Address already in use`. Hãy kiểm tra tài liệu của hệ điều hành đích và xác định rõ ứng dụng cần khởi động lại nhanh hay thực sự cần nhiều socket cùng nhận dữ liệu.

### `SO_REUSEPORT`

`SO_REUSEPORT` được một số hệ điều hành cung cấp để cho phép nhiều socket bind cùng một địa chỉ và cổng trong các điều kiện nhất định. Một ứng dụng máy chủ có thể dùng cơ chế này để nhiều worker cùng nhận kết nối hoặc datagram trên một điểm cuối; hệ điều hành có thể phân phối lưu lượng giữa các socket theo chính sách của nó.

Trên Linux, các socket tham gia nhóm `SO_REUSEPORT` phải bật tùy chọn trước khi bind; hệ thống còn áp dụng điều kiện về quyền sở hữu socket. Hành vi phân phối và khả năng lọc lưu lượng phụ thuộc nền tảng. Không phải mọi hệ điều hành đều hỗ trợ tùy chọn này hoặc triển khai giống nhau.

### Phân biệt các mục tiêu

| Nhu cầu | Cơ chế cần tìm hiểu | Lưu ý |
|---|---|---|
| Khởi động lại dịch vụ TCP trong một số tình huống có kết nối cũ ở `TIME_WAIT` | `SO_REUSEADDR` | Phụ thuộc hệ điều hành và trạng thái socket cũ |
| Nhiều worker cùng bind một điểm cuối để chia tải | `SO_REUSEPORT` nếu nền tảng hỗ trợ | Các socket tham gia phải tuân thủ cùng chính sách; cách phân phối không giống nhau ở mọi OS |
| Giữ độc quyền điểm cuối trên Windows | `SO_EXCLUSIVEADDRUSE` | Tìm hiểu quy tắc tương tác với các tùy chọn reuse khác |

Với UDP, nhiều socket có thể cùng nhận datagram tại một cổng khi được cấu hình cơ chế reuse phù hợp. Cách hệ điều hành phân phối datagram có thể khác nhau; không nên giả định mọi socket đều nhận được bản sao của mọi datagram. Nếu ứng dụng cần multicast, broadcast hoặc phân phối tải, cần xem xét riêng các quy tắc tương ứng.

## 6. Những trường hợp dễ nhầm khi chẩn đoán

**TCP và UDP dùng cùng số cổng.** Đây thường không phải xung đột vì hai giao thức có không gian socket riêng. Ví dụ, một chương trình có thể phục vụ TCP 9000 và một chương trình khác nhận UDP 9000.

**Wildcard và địa chỉ cụ thể chồng lấn.** Socket bind `0.0.0.0:9000` có thể chiếm phạm vi rộng hơn socket chỉ bind `192.0.2.10:9000`. Khi điều tra, cần xem địa chỉ bind đầy đủ thay vì chỉ nhìn số cổng.

**Nhiều kết nối TCP cùng đến một cổng máy chủ.** Đây là hoạt động bình thường. Socket lắng nghe tiếp nhận kết nối mới, sau đó hệ điều hành tạo hoặc quản lý socket kết nối riêng cho từng bộ bốn địa chỉ/cổng.

**`TIME_WAIT` bị hiểu là tiến trình đang giữ cổng.** Đây là trạng thái TCP trong kernel. Công cụ liệt kê kết nối có thể hiển thị `TIME_WAIT` dù tiến trình đã thoát. Hãy phân biệt socket lắng nghe (`LISTEN`) với kết nối đã đóng đang chờ hết thời gian (`TIME_WAIT`).

**IPv4 và IPv6 cùng dùng một cổng số.** Đây có thể là hai socket khác family, nhưng socket IPv6 dual-stack bind `::` đôi khi cũng bao phủ lưu lượng IPv4. Kiểm tra chế độ `IPV6_V6ONLY` và cấu hình mặc định của hệ điều hành trước khi kết luận hai lần bind không thể xung đột.

## 7. Quy trình chẩn đoán thực tế

Hãy bắt đầu bằng việc xác định thông báo lỗi xuất hiện ở bước nào: cấu hình địa chỉ, gọi `bind`, gọi `listen`, hay khi tạo kết nối. Sau đó kiểm tra lần lượt phạm vi địa chỉ, giao thức và trạng thái socket.

### Trên Linux

```bash
# Xem các TCP socket đang lắng nghe
ss -ltnp

# Xem các UDP socket đang bind
ss -lunp

# Xem chi tiết socket dùng cổng TCP 8080
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN

# Xem địa chỉ IP và trạng thái giao diện
ip address

# Xem bảng láng giềng IPv4/IPv6
ip neigh
ip -6 neigh
```

Để kiểm tra dấu hiệu xung đột IPv4 trên một liên kết Ethernet, có thể quan sát ARP bằng `tcpdump` hoặc dùng công cụ phát hiện trùng IP như `arping` nếu đã cài đặt. Ví dụ, khi biết đúng giao diện và địa chỉ cần kiểm tra:

```bash
sudo tcpdump -ni eth0 arp
sudo arping -D -I eth0 192.0.2.50
```

Lệnh `arping -D` phụ thuộc phiên bản công cụ và cách hỗ trợ duplicate-address detection. Hãy thay `eth0` và địa chỉ ví dụ bằng thông tin của mạng đang kiểm tra; không chạy kiểm tra chủ động trên mạng không thuộc quyền quản trị của bạn.

### Trên Windows

```powershell
# Xem các kết nối TCP và cổng đang lắng nghe
Get-NetTCPConnection -LocalPort 8080

# Xem endpoint UDP dùng cổng 8080
Get-NetUDPEndpoint -LocalPort 8080

# Tra tiến trình từ PID lấy được ở các lệnh trên
Get-Process -Id 1234

# Xem địa chỉ IP và bảng láng giềng
Get-NetIPAddress
Get-NetNeighbor

# Cách xem nhanh PID và cổng bằng netstat
netstat -ano
```

Thay `8080` và PID ví dụ bằng giá trị thực tế. Nếu dùng `netstat -ano`, ghép PID ở cột cuối với `Get-Process` hoặc Task Manager để xác định tiến trình. Một PID có thể sở hữu nhiều socket; hãy đối chiếu cả địa chỉ cục bộ, giao thức và trạng thái.

### Các bước kết luận

1. **Xác định lỗi:** địa chỉ IP bị trùng, bind thất bại, hay kết nối không đến được dịch vụ?
2. **Ghi đủ điểm cuối:** TCP hay UDP, IPv4 hay IPv6, địa chỉ cụ thể hay wildcard, cổng cục bộ nào?
3. **Kiểm tra socket đang tồn tại:** tìm tiến trình, trạng thái `LISTEN`, `ESTABLISHED`, `TIME_WAIT` hoặc UDP endpoint.
4. **Kiểm tra phạm vi mạng:** với nghi vấn trùng IP, xem DHCP, cấu hình tĩnh, ARP/Neighbor Discovery, VLAN và các giao diện liên quan.
5. **Chọn cách xử lý theo mục tiêu:** dừng dịch vụ trùng, sửa địa chỉ, điều chỉnh bind cụ thể, tái sử dụng kết nối hoặc cấu hình socket reuse có chủ đích.
6. **Xác minh sau thay đổi:** khởi động lại dịch vụ, kiểm tra socket đang lắng nghe và thử kết nối từ máy khách phù hợp.

Không nên kết thúc một tiến trình chỉ vì thấy nó dùng cổng cần thiết. Trước hết hãy xác định tiến trình đó có phải dịch vụ hợp lệ hay không, nó bind trên địa chỉ nào và có đang phục vụ lưu lượng thật hay không.

## 8. Tình huống minh họa

Một máy chủ phát triển cần khởi động dịch vụ TCP trên cổng 8080 nhưng nhận lỗi `Address already in use`.

1. Người vận hành chạy `ss -ltnp` trên Linux hoặc `Get-NetTCPConnection -LocalPort 8080` trên Windows.
2. Kết quả cho thấy một tiến trình khác đang `LISTEN` trên `0.0.0.0:8080`.
3. Dịch vụ mới định bind `127.0.0.1:8080`, nhưng socket wildcard hiện tại đã bao phủ địa chỉ loopback theo quy tắc của hệ điều hành.
4. Người vận hành xác định tiến trình đang chạy là dịch vụ cũ cần được dừng hoặc cấu hình lại, rồi khởi động dịch vụ mới và kiểm tra lại listener.

Trong tình huống này, đổi sang UDP 8080 không giải quyết cùng một điểm cuối TCP vì UDP là giao thức khác; nhưng đó cũng không phải giải pháp nếu ứng dụng cần TCP. Bật `SO_REUSEPORT` chỉ hợp lý nếu kiến trúc thực sự muốn nhiều worker cùng chia sẻ listener và nền tảng hỗ trợ đúng cách.

Một tình huống khác: máy khách tạo hàng nghìn kết nối TCP ngắn đến cùng máy chủ và gặp lỗi không thể tạo thêm kết nối. Khi đó cần kiểm tra dải cổng tạm thời, số kết nối đang hoạt động và trạng thái `TIME_WAIT`, thay vì tìm một tiến trình máy chủ đang chiếm cổng lắng nghe. Thiết kế dùng connection pooling hoặc giữ kết nối lâu hơn có thể giảm áp lực cấp phát cổng.

## 9. Tự kiểm tra

1. **Hai chương trình muốn bind TCP `0.0.0.0:7000` và TCP `192.0.2.10:7000`.** Đây có thể là xung đột do socket wildcard bao phủ địa chỉ cụ thể; cần kiểm tra quy tắc của hệ điều hành và tùy chọn reuse.
2. **Một chương trình bind TCP 7000, chương trình khác bind UDP 7000.** Hai điểm cuối thuộc hai giao thức khác nhau nên thường có thể cùng tồn tại.
3. **Một máy khách thấy nhiều kết nối ở `TIME_WAIT`.** Đây là trạng thái TCP sau khi đóng kết nối, không tự chứng minh một tiến trình còn giữ listener.
4. **Hai máy trong cùng VLAN cùng dùng một địa chỉ IPv4.** Đây là nghi vấn xung đột địa chỉ; hãy kiểm tra ARP và nguồn cấp phát IP.
5. **Nhiều worker cùng nhận kết nối ở một cổng TCP.** Có thể thiết kế bằng `SO_REUSEPORT` trên nền tảng hỗ trợ, hoặc dùng một listener chung rồi phân phối kết nối trong ứng dụng.

Khi xử lý lỗi địa chỉ và cổng, hãy tách ba câu hỏi: địa chỉ IP có duy nhất trong phạm vi mạng cần thiết không, socket có được phép bind vào điểm cuối cục bộ đó không, và trạng thái TCP cũ có ảnh hưởng đến việc tái sử dụng hay không. Trả lời đúng từng câu hỏi sẽ giúp chọn được cách sửa an toàn và phù hợp với TCP hoặc UDP.
