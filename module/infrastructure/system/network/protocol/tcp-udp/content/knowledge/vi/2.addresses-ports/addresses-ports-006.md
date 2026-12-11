# Địa chỉ wildcard, loopback và giao diện mạng

Một máy tính có thể kết nối đồng thời với nhiều mạng: Ethernet trong văn phòng, Wi-Fi, VPN, mạng ảo của máy ảo hoặc container. Mỗi giao diện mạng có thể mang một hoặc nhiều địa chỉ IP. Khi một chương trình mở socket TCP hoặc UDP, nó cần xác định địa chỉ và cổng cục bộ mà socket sẽ sử dụng. Ba khái niệm thường gặp trong bước này là **địa chỉ wildcard**, **địa chỉ loopback** và **giao diện mạng**.

Hiểu đúng ba khái niệm giúp trả lời những câu hỏi rất thực tế: Vì sao dịch vụ chạy được trên `localhost` nhưng máy khác không truy cập được? Vì sao một máy chủ bind vào `0.0.0.0`? Vì sao `::` có thể nhận kết nối IPv4 trên hệ điều hành này nhưng không nhận trên hệ điều hành khác? Và làm thế nào xác định một dịch vụ đang lắng nghe trên giao diện nào?

Sau bài học, bạn có thể:

- Giải thích địa chỉ IP được gán cho giao diện mạng và một máy có thể có nhiều địa chỉ.
- Phân biệt `0.0.0.0`, `::`, `127.0.0.1`, `::1` và tên `localhost`.
- Mô tả cách wildcard và địa chỉ cụ thể ảnh hưởng đến thao tác `bind()` của socket.
- Chọn địa chỉ bind phù hợp cho dịch vụ chỉ dùng nội bộ hoặc cần nhận kết nối từ mạng khác.
- Dùng công cụ hệ điều hành để xem địa chỉ giao diện và xác định socket đang lắng nghe.

## 1. Giao diện mạng và địa chỉ IP

### 1.1. Giao diện mạng là gì?

**Giao diện mạng (network interface)** là điểm kết nối mà hệ điều hành dùng để gửi và nhận lưu lượng mạng. Giao diện có thể tương ứng với phần cứng vật lý hoặc được tạo bằng phần mềm.

Ví dụ về giao diện mạng:

- Card Ethernet kết nối máy tính với switch bằng cáp.
- Giao diện Wi-Fi kết nối máy tính với điểm truy cập không dây.
- Giao diện loopback dùng để giao tiếp trong cùng một máy.
- Giao diện VPN tạo đường hầm đến mạng từ xa.
- Giao diện ảo do hypervisor, container runtime, bridge hoặc phần mềm mạng tạo ra.

Hệ điều hành thường đặt tên giao diện theo quy tắc riêng. Linux có thể dùng `eth0`, `enp3s0`, `wlan0` hoặc `lo`; Windows thường hiển thị các tên như `Ethernet`, `Wi-Fi` hoặc tên adapter VPN. Tên cụ thể không phải chuẩn chung và có thể khác giữa các máy.

Một máy có thể có nhiều giao diện hoạt động cùng lúc. Ví dụ, máy tính vừa có Ethernet vào mạng công ty, vừa có VPN đến một mạng riêng. Hệ điều hành dùng bảng định tuyến và các chính sách mạng để quyết định gói tin đi qua giao diện nào.

### 1.2. Địa chỉ IP được gán cho giao diện

Địa chỉ IP xác định một điểm cuối ở lớp mạng trong một phạm vi mạng nhất định. Thông thường, địa chỉ IP được cấu hình trên giao diện mạng. Một giao diện có thể có nhiều địa chỉ IPv4 hoặc IPv6, chẳng hạn địa chỉ chính, địa chỉ phụ, địa chỉ tạm thời hoặc nhiều địa chỉ thuộc các subnet khác nhau.

Ví dụ minh họa:

| Giao diện | Địa chỉ ví dụ | Vai trò |
|---|---|---|
| `eth0` | `192.168.10.25/24` | Kết nối Ethernet vào mạng LAN. |
| `wlan0` | `192.168.20.18/24` | Kết nối Wi-Fi vào một mạng khác. |
| `tun0` | `10.8.0.6/24` | Giao diện đường hầm VPN. |
| `lo` | `127.0.0.1/8`, `::1/128` | Giao tiếp loopback trên máy. |

Các địa chỉ trong bảng chỉ là ví dụ. Một máy thực tế có thể không có đủ các giao diện này, hoặc có nhiều giao diện với tên và địa chỉ khác nhau.

Địa chỉ `192.168.10.25` là địa chỉ của máy trên một mạng cụ thể, còn `eth0` là tên giao diện mà hệ điều hành dùng để gửi/nhận qua kết nối đó. Địa chỉ IP và giao diện có liên quan nhưng không phải cùng một khái niệm. Địa chỉ MAC, nếu giao diện có MAC, thuộc lớp liên kết dữ liệu và cũng không thay thế địa chỉ IP.

Khi một chương trình bind socket vào một địa chỉ IP cụ thể, địa chỉ đó phải phù hợp với địa chỉ đang có trên máy theo quy tắc của hệ điều hành. Nếu chương trình bind vào `192.168.10.25` nhưng máy không được gán địa chỉ này, thao tác có thể thất bại với lỗi kiểu “cannot assign requested address”.

### 1.3. Địa chỉ và bảng định tuyến

Việc một địa chỉ được gán trên giao diện không tự quyết định mọi gói tin sẽ đi qua giao diện đó. Bảng định tuyến xác định tuyến đường phù hợp dựa trên địa chỉ đích, độ dài prefix, metric và chính sách định tuyến.

Ví dụ, máy có thể có cả Ethernet và Wi-Fi. Một tuyến đến mạng `192.168.10.0/24` đi qua Ethernet, trong khi tuyến mặc định đến Internet đi qua Wi-Fi. Khi ứng dụng kết nối đến máy chủ từ xa, hệ điều hành tra bảng định tuyến để chọn đường đi.

Điều này tạo ra hai quyết định khác nhau:

- **Địa chỉ bind:** socket nhận hoặc sử dụng lưu lượng cục bộ tại địa chỉ nào.
- **Định tuyến:** hệ điều hành chuyển gói tin đi qua giao diện và next hop nào để đến địa chỉ đích.

Không nên nhầm địa chỉ bind với giao diện đầu ra. Trong các trường hợp thông thường, bind vào địa chỉ cục bộ cụ thể giúp giới hạn điểm cuối mà socket sử dụng; bảng định tuyến vẫn quyết định đường đi của lưu lượng theo quy tắc hệ điều hành.

## 2. Địa chỉ loopback

### 2.1. Loopback dùng để làm gì?

**Loopback** là cơ chế cho phép một máy gửi lưu lượng đến chính nó qua ngăn xếp mạng của hệ điều hành. Gói tin loopback không cần đi ra card Ethernet hoặc Wi-Fi vật lý rồi quay trở lại.

Hai địa chỉ thường dùng là:

- IPv4: `127.0.0.1` (thuộc dải loopback `127.0.0.0/8`).
- IPv6: `::1` (địa chỉ loopback duy nhất, có prefix `/128`).

Tên `localhost` thường được phân giải thành địa chỉ loopback IPv4, IPv6 hoặc cả hai. Kết quả cụ thể phụ thuộc cấu hình phân giải tên và hệ điều hành. Vì vậy, `localhost` là tên máy chủ, còn `127.0.0.1` và `::1` là địa chỉ IP.

Loopback rất hữu ích khi phát triển và kiểm thử dịch vụ trên cùng máy. Ví dụ, một ứng dụng web chạy tại `127.0.0.1:8080` có thể được trình duyệt trên chính máy đó truy cập bằng `http://127.0.0.1:8080`. Một máy khác trong LAN không thể dùng địa chỉ loopback của máy chủ để truy cập dịch vụ trên máy chủ đó; `127.0.0.1` ở máy khách luôn trỏ về chính máy khách.

### 2.2. Loopback không đi qua mạng LAN

Giả sử máy chủ có địa chỉ LAN `192.168.10.25` và dịch vụ chỉ bind vào `127.0.0.1:8080`:

- Chương trình khác trên cùng máy có thể kết nối đến `127.0.0.1:8080`.
- Máy tính khác trong LAN kết nối đến `192.168.10.25:8080` sẽ không khớp với socket chỉ lắng nghe trên loopback.
- Việc mở firewall cho cổng 8080 không làm socket loopback tự động lắng nghe trên giao diện LAN.

Đây là hành vi hữu ích về bảo mật: dịch vụ quản trị hoặc API phát triển chỉ dành cho chương trình cục bộ có thể bind vào loopback để tránh nhận kết nối trực tiếp từ giao diện mạng khác.

### 2.3. Loopback trong máy ảo và container

Loopback có phạm vi theo ngăn xếp mạng (network namespace) đang sử dụng. Trong container có network namespace riêng, `127.0.0.1` thường chỉ trỏ đến chính container đó, không phải tự động trỏ đến máy host hoặc container khác. Tương tự, loopback bên trong máy ảo trỏ đến chính hệ điều hành khách.

Vì vậy, nếu một ứng dụng trong container bind vào `127.0.0.1:8080`, một container khác hoặc tiến trình trên host thường không thể truy cập socket đó bằng địa chỉ mạng của container. Cần cấu hình ứng dụng bind vào địa chỉ phù hợp và cấu hình mạng/port forwarding của môi trường container.

## 3. Địa chỉ wildcard

### 3.1. Wildcard có nghĩa là gì?

Địa chỉ **wildcard** (địa chỉ không xác định/unspecified khi dùng để bind) yêu cầu hệ điều hành nhận lưu lượng đến socket trên mọi địa chỉ cục bộ phù hợp của họ địa chỉ đó.

Hai dạng thường gặp:

- IPv4: `0.0.0.0`.
- IPv6: `::`.

Khi một máy chủ IPv4 bind TCP vào `0.0.0.0:8080`, socket có thể nhận kết nối đến cổng 8080 thông qua các địa chỉ IPv4 cục bộ đang hoạt động của máy, tùy theo cấu hình và chính sách hệ điều hành. Điều này có thể bao gồm địa chỉ Ethernet, Wi-Fi hoặc địa chỉ IPv4 của giao diện ảo.

Ví dụ, nếu máy có `127.0.0.1`, `192.168.10.25` và `10.8.0.6`, một socket bind vào `0.0.0.0:8080` có thể nhận kết nối đến cổng 8080 qua các địa chỉ IPv4 đó. Một socket bind riêng vào `192.168.10.25:8080` chỉ nhận lưu lượng khớp với địa chỉ cục bộ cụ thể này.

`0.0.0.0` và `::` thường được dùng trong lời gọi `bind()` ở phía máy chủ. Chúng không phải địa chỉ đích thông thường để một máy khách kết nối đến máy chủ khác. Máy khách phải dùng địa chỉ cụ thể có thể định tuyến hoặc tên DNS phù hợp.

### 3.2. Wildcard IPv4 và IPv6

| Họ địa chỉ | Wildcard | Loopback | Ví dụ bind |
|---|---|---|---|
| IPv4 | `0.0.0.0` | `127.0.0.1` | `0.0.0.0:8080` |
| IPv6 | `::` | `::1` | `[::]:8080` |

Trong IPv6, dấu ngoặc vuông thường được dùng khi viết địa chỉ kèm cổng để phân biệt dấu `:` trong địa chỉ với dấu phân tách cổng. Ví dụ `[::1]:8080` là địa chỉ loopback IPv6 ở cổng 8080.

Wildcard IPv4 chỉ bao phủ các địa chỉ IPv4 cục bộ. Wildcard IPv6 dùng socket IPv6. Một socket IPv6 bind vào `::` có thể được cấu hình để nhận cả kết nối IPv4 thông qua địa chỉ IPv4-mapped IPv6 trên một số hệ điều hành, nhưng hành vi mặc định phụ thuộc nền tảng và tùy chọn socket `IPV6_V6ONLY`.

Nếu ứng dụng cần hành vi nhất quán, hãy đặt `IPV6_V6ONLY` rõ ràng hoặc tạo socket IPv4 và IPv6 riêng. Không nên giả định rằng một socket bind vào `::` luôn nhận cả hai họ địa chỉ ở mọi hệ điều hành.

### 3.3. Đừng nhầm wildcard với địa chỉ mạng mặc định

`0.0.0.0` có thể xuất hiện trong nhiều ngữ cảnh, nhưng ý nghĩa phụ thuộc nơi sử dụng:

- Trong `bind()`, `0.0.0.0` có nghĩa là lắng nghe trên mọi địa chỉ IPv4 cục bộ phù hợp.
- Trong bảng định tuyến, `0.0.0.0/0` là prefix mặc định, khớp với mọi địa chỉ IPv4 đích khi không có tuyến cụ thể phù hợp hơn.
- Trong một số cấu hình, `0.0.0.0` có thể biểu thị địa chỉ chưa được gán hoặc chưa xác định.

Địa chỉ wildcard không phải địa chỉ broadcast và cũng không có nghĩa là “mọi máy trên Internet”. Nó mô tả cách một socket cục bộ được gắn với các địa chỉ của máy.

## 4. Chọn địa chỉ bind cho socket TCP/UDP

### 4.1. `bind()` gắn socket với điểm cuối cục bộ

Socket là điểm cuối giao tiếp do hệ điều hành quản lý. Với TCP hoặc UDP, ứng dụng thường tạo socket, thiết lập tùy chọn, bind vào địa chỉ/cổng cục bộ rồi thực hiện thao tác phù hợp.

Với máy chủ TCP, trình tự phổ biến là:

1. Tạo socket TCP.
2. Bind socket vào địa chỉ IP cục bộ và cổng.
3. Gọi `listen()` để chuyển socket sang trạng thái chờ kết nối.
4. Gọi `accept()` để nhận kết nối đến.

Với UDP, ứng dụng thường tạo socket UDP rồi bind vào địa chỉ/cổng để nhận datagram. UDP không có `listen()` và `accept()` theo mô hình kết nối TCP; ứng dụng thường dùng `recvfrom()` để nhận datagram kèm địa chỉ nguồn.

Địa chỉ bind quyết định socket gắn với địa chỉ cục bộ nào. Cổng xác định dịch vụ hoặc điểm cuối ở lớp vận chuyển. Một socket TCP và một socket UDP có thể thường cùng dùng một số cổng vì chúng thuộc hai giao thức vận chuyển khác nhau; xung đột bind còn phụ thuộc địa chỉ, tùy chọn socket và quy tắc của hệ điều hành.

### 4.2. So sánh các lựa chọn bind

| Địa chỉ bind | Phạm vi dự kiến | Trường hợp sử dụng |
|---|---|---|
| `127.0.0.1` | IPv4 loopback trên máy | API phát triển, dịch vụ nội bộ chỉ dành cho tiến trình trên cùng host. |
| `::1` | IPv6 loopback trên máy | Dịch vụ nội bộ chỉ nhận kết nối IPv6 từ cùng host. |
| `192.168.10.25` | Một địa chỉ IPv4 cụ thể trên máy | Dịch vụ chỉ dành cho một mạng/giao diện LAN cụ thể. |
| `0.0.0.0` | Mọi địa chỉ IPv4 cục bộ phù hợp | Dịch vụ IPv4 cần nhận kết nối qua nhiều giao diện. |
| `::` | Mọi địa chỉ IPv6 cục bộ phù hợp | Dịch vụ IPv6 cần nhận kết nối qua nhiều giao diện IPv6. |

Ví dụ, một dịch vụ quản trị chỉ nên truy cập cục bộ có thể bind vào `127.0.0.1:9000`. Một máy chủ web cần nhận kết nối qua Ethernet và Wi-Fi có thể bind IPv4 vào `0.0.0.0:8080`, hoặc bind riêng từng địa chỉ giao diện nếu cần kiểm soát phạm vi.

### 4.3. Ví dụ Python với socket TCP

Ví dụ dưới đây tạo máy chủ TCP chỉ nhận kết nối IPv4 loopback:

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(("127.0.0.1", 8080))
server.listen()

connection, peer = server.accept()
print("Client:", peer)
connection.close()
server.close()
```

Nếu thay địa chỉ bind thành `0.0.0.0`, socket sẽ yêu cầu nhận kết nối IPv4 qua mọi địa chỉ cục bộ phù hợp:

```python
server.bind(("0.0.0.0", 8080))
```

Máy khách vẫn cần kết nối đến địa chỉ thực của máy chủ, ví dụ `192.168.10.25:8080` trong LAN. Máy khách không kết nối đến `0.0.0.0:8080` để tìm máy chủ.

Ví dụ UDP cũng thể hiện nguyên tắc tương tự:

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("0.0.0.0", 5353))

payload, peer = server.recvfrom(2048)
print("Datagram from:", peer)
server.close()
```

Socket UDP bind vào wildcard IPv4 có thể nhận datagram gửi đến cổng 5353 trên các địa chỉ IPv4 cục bộ phù hợp. Việc nhận được gói vẫn phụ thuộc tuyến mạng, firewall, chính sách hệ điều hành và cấu hình mạng ở các thiết bị trung gian.

### 4.4. Một cổng, nhiều địa chỉ và xung đột bind

Hệ điều hành quản lý các socket dựa trên giao thức vận chuyển và thông tin điểm cuối. Vì vậy, không nên suy luận rằng một số cổng chỉ có thể được dùng một lần trên toàn máy.

Ví dụ, tùy quy tắc hệ điều hành và tùy chọn socket:

- Một tiến trình có thể bind `127.0.0.1:8080`, trong khi một socket khác bind `192.168.10.25:8080`, vì đây là các địa chỉ cục bộ cụ thể khác nhau.
- Một socket bind `0.0.0.0:8080` có phạm vi bao trùm các địa chỉ IPv4 cục bộ, nên thường xung đột với socket khác đã bind cùng cổng trên một địa chỉ IPv4 cụ thể.
- TCP và UDP có thể cùng dùng cổng 8080 vì chúng là hai giao thức vận chuyển khác nhau.

Các tùy chọn như `SO_REUSEADDR` và `SO_REUSEPORT` thay đổi quy tắc chia sẻ hoặc tái sử dụng địa chỉ/cổng. Ý nghĩa và hành vi của chúng khác nhau giữa hệ điều hành, trạng thái socket và kiểu ứng dụng. Chỉ bật các tùy chọn này khi hiểu rõ mục đích, không dùng chúng như cách sửa lỗi bind một cách máy móc.

## 5. Wildcard và phạm vi truy cập của dịch vụ

### 5.1. Bind wildcard có thể mở rộng bề mặt truy cập

Khi dịch vụ bind vào `127.0.0.1`, nó chỉ nhận kết nối qua loopback IPv4. Khi bind vào `0.0.0.0`, nó có thể nhận kết nối qua Ethernet, Wi-Fi, VPN và các giao diện IPv4 khác đang hoạt động.

Điều này không đồng nghĩa dịch vụ tự động được công khai trên Internet. Khả năng truy cập từ bên ngoài còn phụ thuộc:

- Firewall trên máy chủ có cho phép cổng đó hay không.
- Router có định tuyến hoặc NAT/port forwarding lưu lượng đến máy chủ hay không.
- Firewall mạng, security group hoặc chính sách cloud có cho phép hay không.
- Máy chủ có địa chỉ và tuyến đường phù hợp để nhận lưu lượng hay không.
- Dịch vụ có thực sự lắng nghe trên đúng họ địa chỉ và cổng hay không.

Tuy vậy, bind wildcard làm dịch vụ sẵn sàng nhận kết nối qua nhiều giao diện hơn. Nếu ứng dụng chỉ cần phục vụ nội bộ, nên chọn địa chỉ bind hẹp phù hợp với yêu cầu để giảm phạm vi tiếp xúc.

### 5.2. Ví dụ về cấu hình và khả năng truy cập

Giả sử máy chủ có địa chỉ LAN `192.168.10.25` và chạy dịch vụ ở cổng 8080:

| Cấu hình bind | Truy cập từ chính máy chủ | Truy cập từ máy khác trong LAN |
|---|---|---|
| `127.0.0.1:8080` | Qua `127.0.0.1:8080` | Không qua địa chỉ LAN của máy chủ. |
| `192.168.10.25:8080` | Qua `192.168.10.25:8080` | Có thể, nếu firewall và mạng cho phép. |
| `0.0.0.0:8080` | Qua loopback hoặc địa chỉ IPv4 cục bộ phù hợp | Có thể, nếu firewall và mạng cho phép. |

Đây là hành vi khái quát của socket IPv4; cấu hình firewall, định tuyến, namespace và chính sách hệ điều hành có thể làm thay đổi kết quả thực tế.

## 6. Kiểm tra địa chỉ và socket đang lắng nghe

Khi dịch vụ không truy cập được, cần xác minh địa chỉ giao diện trước, sau đó kiểm tra socket và đường mạng. Các lệnh sau là công cụ quan sát; tên giao diện và cú pháp có thể khác theo hệ điều hành.

### 6.1. Linux

Liệt kê giao diện và địa chỉ:

```bash
ip address show
```

Xem bảng định tuyến:

```bash
ip route
ip -6 route
```

Xem socket TCP/UDP đang lắng nghe:

```bash
ss -lntup
```

Trong kết quả `ss`, địa chỉ local có thể xuất hiện dưới dạng `127.0.0.1:8080`, `192.168.10.25:8080`, `0.0.0.0:8080` hoặc `[::]:8080`. Đây là dấu hiệu quan trọng để xác định dịch vụ bind vào loopback, địa chỉ cụ thể hay wildcard.

Có thể lọc theo cổng:

```bash
ss -lntup '( sport = :8080 )'
```

### 6.2. Windows

Xem cấu hình giao diện và địa chỉ IP:

```powershell
Get-NetIPConfiguration
Get-NetIPAddress
```

Xem các kết nối TCP đang ở trạng thái Listen:

```powershell
Get-NetTCPConnection -State Listen
```

Hoặc dùng lệnh quen thuộc:

```powershell
ipconfig /all
netstat -ano
```

`netstat -ano` hiển thị địa chỉ cục bộ, cổng, trạng thái và PID. Có thể đối chiếu PID với tiến trình trong Task Manager hoặc dùng `Get-Process -Id <PID>` trong PowerShell để tìm chương trình sở hữu socket.

### 6.3. Đọc kết quả theo câu hỏi

Giả sử người dùng khác trong LAN không truy cập được ứng dụng ở cổng 8080. Hãy kiểm tra theo thứ tự:

1. Địa chỉ LAN của máy chủ có đúng và giao diện có đang hoạt động không?
2. Ứng dụng có thực sự lắng nghe ở cổng 8080 không?
3. Địa chỉ local trong kết quả `ss` hoặc `netstat` là loopback, địa chỉ LAN hay wildcard?
4. Nếu bind đúng địa chỉ LAN hoặc wildcard, firewall trên máy có cho phép kết nối đến cổng đó không?
5. Hai máy có kết nối mạng và tuyến đường phù hợp không?
6. Nếu có VPN, container hoặc máy ảo, lưu lượng có đi vào đúng network namespace/giao diện không?

Không nên bắt đầu bằng việc mở toàn bộ firewall. Trước tiên cần xác định socket đang bind ở đâu và đường truy cập dự kiến đi qua giao diện nào.

## 7. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Truy cập được bằng `localhost`, máy khác không truy cập được | Dịch vụ chỉ bind loopback | Xem địa chỉ local bằng `ss -lntup` hoặc `netstat -ano`. |
| Bind vào địa chỉ LAN báo lỗi | Địa chỉ chưa được gán, giao diện chưa sẵn sàng hoặc địa chỉ không tồn tại trong namespace | Kiểm tra `ip address` hoặc `Get-NetIPAddress`. |
| Bind `0.0.0.0` nhưng Internet không truy cập được | Firewall, NAT, router hoặc security group chưa cho phép | Kiểm tra listener, firewall và tuyến/NAT theo từng lớp. |
| Dịch vụ nghe trên IPv4 nhưng client chỉ thử IPv6 | Không có listener IPv6 hoặc DNS trả về địa chỉ IPv6 trước | Kiểm tra `ss`, cấu hình socket và bản ghi DNS. |
| Socket bind `::` không nhận IPv4 | Socket IPv6 bị giới hạn bởi `IPV6_V6ONLY` hoặc hành vi mặc định của nền tảng | Kiểm tra tùy chọn socket; cân nhắc tạo listener IPv4 riêng. |
| Container không truy cập được dịch vụ bind `127.0.0.1` bên trong container khác | Loopback thuộc network namespace riêng | Kiểm tra địa chỉ bind, network mode và port mapping. |
| Cổng báo đã được sử dụng | Socket khác đang chiếm tổ hợp địa chỉ/cổng/giao thức tương thích | Dùng `ss`, `netstat` hoặc công cụ hệ điều hành để tìm PID. |

Những triệu chứng trên là hướng khoanh vùng. Một kết nối còn phụ thuộc giao thức, trạng thái socket, firewall, định tuyến, NAT và cấu hình của ứng dụng.

## 8. Nguyên tắc chọn địa chỉ bind

Hãy bắt đầu từ phạm vi người dùng cần truy cập dịch vụ:

- **Chỉ tiến trình trên cùng máy:** bind vào `127.0.0.1` cho IPv4 hoặc `::1` cho IPv6.
- **Chỉ một giao diện/mạng cụ thể:** bind vào địa chỉ IP được gán cho giao diện đó.
- **Nhiều giao diện IPv4:** bind vào `0.0.0.0` nếu dịch vụ cần nhận qua tất cả địa chỉ IPv4 cục bộ phù hợp.
- **Nhiều giao diện IPv6:** bind vào `::`, đồng thời xác định rõ ứng dụng cần IPv6-only hay dual-stack.
- **Cần hỗ trợ cả IPv4 và IPv6 ổn định:** cân nhắc tạo listener riêng cho từng họ địa chỉ và kiểm thử hành vi trên hệ điều hành mục tiêu.

Sau khi chọn địa chỉ bind, hãy xác minh bằng công cụ socket và thử kết nối từ đúng vị trí mạng của người dùng. Kiểm tra từ `localhost` chỉ chứng minh đường loopback hoạt động; nó không chứng minh dịch vụ có thể truy cập qua LAN, VPN hay Internet.

## 9. Tự kiểm tra

**Tình huống 1:** Một ứng dụng web hoạt động tại `http://127.0.0.1:8000` trên máy phát triển. Đồng nghiệp cùng mạng không truy cập được qua địa chỉ LAN của máy đó. Bạn cần kiểm tra điều gì đầu tiên?

**Gợi ý:** Xem socket đang bind vào địa chỉ nào. Nếu listener chỉ là `127.0.0.1:8000`, hãy cân nhắc bind vào địa chỉ LAN cụ thể hoặc `0.0.0.0`, sau đó kiểm tra firewall và kết nối mạng.

**Tình huống 2:** Một máy chủ có cả Ethernet và Wi-Fi. Dịch vụ cần nhận kết nối IPv4 qua cả hai giao diện. Địa chỉ bind nào phù hợp?

**Gợi ý:** `0.0.0.0` yêu cầu lắng nghe trên mọi địa chỉ IPv4 cục bộ phù hợp. Nếu chỉ muốn phục vụ một mạng, bind vào địa chỉ cụ thể của giao diện đó sẽ giới hạn phạm vi rõ hơn.

**Tình huống 3:** Máy chủ mở socket IPv6 trên `::`, nhưng máy khách IPv4 không kết nối được. Có thể giải thích hiện tượng này như thế nào?

**Gợi ý:** Khả năng socket IPv6 nhận kết nối IPv4 phụ thuộc `IPV6_V6ONLY` và mặc định của hệ điều hành. Hãy kiểm tra tùy chọn socket hoặc tạo listener IPv4 riêng.

**Tình huống 4:** Một dịch vụ trong container bind vào `127.0.0.1:5000`. Tiến trình trên host không thể truy cập cổng đó qua địa chỉ IP của container. Vì sao?

**Gợi ý:** Loopback trong container thuộc network namespace của container. Cần cấu hình dịch vụ bind vào địa chỉ phù hợp trong namespace và thiết lập kết nối/port mapping giữa host với container.

## Kết luận

Giao diện mạng là điểm gửi/nhận lưu lượng; địa chỉ IP được gán cho giao diện và được dùng để xác định điểm cuối ở lớp mạng. Loopback (`127.0.0.1`, `::1`) dành cho giao tiếp trong cùng ngăn xếp mạng. Wildcard (`0.0.0.0`, `::`) cho phép socket bind trên các địa chỉ cục bộ phù hợp của một họ địa chỉ. Khi cấu hình TCP/UDP, lựa chọn địa chỉ bind quyết định phạm vi giao diện mà dịch vụ có thể nhận kết nối hoặc datagram. Kết hợp hiểu biết này với bảng định tuyến, firewall và công cụ `ss`, `ip`, `netstat` sẽ giúp chẩn đoán chính xác vì sao một dịch vụ chỉ truy cập được cục bộ hoặc chưa thể nhận lưu lượng từ mạng khác.
