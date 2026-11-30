# Cổng, socket và bộ thông tin nhận diện một luồng truyền

## 1. Vì sao mạng cần cổng và socket?

Một máy tính có thể chạy đồng thời trình duyệt, máy chủ web, ứng dụng trò chuyện và nhiều dịch vụ mạng khác. Tất cả có thể dùng chung một giao diện mạng và một địa chỉ IP, nhưng dữ liệu đến phải được chuyển đến đúng ứng dụng. Địa chỉ IP giúp định vị giao diện hoặc máy chủ trên mạng IP; **cổng** (port) giúp tầng vận chuyển phân biệt các điểm nhận dữ liệu trên máy đó. **Socket** cung cấp giao diện để chương trình tạo, gắn địa chỉ, lắng nghe, kết nối và trao đổi dữ liệu qua mạng.

Khi một gói tin đến, hệ điều hành cần biết gói tin thuộc giao thức nào, địa chỉ và cổng nguồn là gì, địa chỉ và cổng đích là gì. Từ những thông tin này, ngăn xếp mạng có thể phân phối dữ liệu đến socket phù hợp. Với TCP, bộ thông tin này còn giúp hệ điều hành phân biệt nhiều kết nối đang hoạt động đồng thời đến cùng một máy chủ và cùng một cổng dịch vụ.

Chủ đề này kết nối kiến thức TCP và UDP với cách hệ điều hành quản lý tiến trình, tài nguyên và giao tiếp giữa các máy. Nó cũng là nền tảng để đọc cấu hình máy chủ, phân tích kết nối, thiết kế dịch vụ mạng và xử lý các lỗi như cổng đã được sử dụng, kết nối nhầm địa chỉ hoặc firewall chặn lưu lượng.

## 2. Cổng mạng là gì?

**Cổng mạng** là một số nguyên 16 bit nằm trong phần đầu (header) của TCP hoặc UDP. Vì có 16 bit, giá trị cổng nằm trong khoảng từ `0` đến `65535`. Cổng thuộc không gian tên của giao thức vận chuyển: TCP port 443 và UDP port 443 là hai điểm nhận riêng biệt, dù chúng có cùng giá trị số.

Địa chỉ IP và cổng có vai trò khác nhau:

- Địa chỉ IP xác định giao diện hoặc địa chỉ đích ở tầng Internet.
- Cổng xác định điểm nhận dữ liệu ở tầng vận chuyển trên máy đích.
- Giao thức vận chuyển cho biết cách diễn giải phần đầu và hành vi truyền dữ liệu, chẳng hạn TCP hay UDP.

Ví dụ, khi trình duyệt kết nối tới `203.0.113.10` trên TCP port `443`, địa chỉ IP xác định máy đích, TCP xác định giao thức vận chuyển, còn `443` xác định dịch vụ đang nhận kết nối trên máy đó. Địa chỉ `203.0.113.10` trong ví dụ thuộc dải tài liệu dành cho minh họa, không phải địa chỉ máy chủ công cộng để truy cập.

### 2.1. Các dải cổng

IANA chia không gian cổng thành ba dải quản lý:

| Dải cổng | Tên thường dùng | Mục đích |
|---|---|---|
| `0–1023` | System / Well-Known Ports | Các dịch vụ nền tảng và giao thức phổ biến |
| `1024–49151` | User / Registered Ports | Các dịch vụ được đăng ký với IANA |
| `49152–65535` | Dynamic / Private Ports | Cổng động, riêng tư; thường được dùng làm cổng tạm phía máy khách |

Một số cổng quen thuộc:

| Cổng | Giao thức thường gặp | Dịch vụ |
|---:|---|---|
| 22 | TCP | SSH |
| 53 | UDP và TCP | DNS |
| 67, 68 | UDP | DHCP cho máy chủ và máy khách IPv4 |
| 80 | TCP | HTTP |
| 123 | UDP | NTP |
| 443 | TCP; UDP trong các giao thức như QUIC | HTTPS và HTTP/3 qua QUIC |
| 25 | TCP | SMTP |

Bảng trên là các quy ước phổ biến, không phải quy tắc bắt buộc rằng một số cổng chỉ có thể phục vụ một ứng dụng. Quản trị viên có thể cấu hình dịch vụ nghe trên cổng khác. Một chương trình cũng có thể dùng cùng số cổng với giao thức khác, vì TCP và UDP có không gian cổng độc lập.

Các hệ điều hành thường chọn một **cổng tạm thời** (ephemeral port) cho kết nối đi từ máy khách. Dải cổng tạm thực tế phụ thuộc hệ điều hành và cấu hình, nên không phải lúc nào cũng trùng hoàn toàn với dải Dynamic / Private do IANA quy định. Ứng dụng có thể yêu cầu hệ điều hành tự chọn cổng bằng cách bind vào cổng `0`.

### 2.2. Cổng không phải là tiến trình

Cổng là thông tin địa chỉ ở tầng vận chuyển; nó không phải một tiến trình hay một hàng đợi vật lý riêng. Hệ điều hành quản lý socket và ánh xạ dữ liệu đến socket đang sở hữu địa chỉ cục bộ tương ứng. Một tiến trình có thể mở nhiều socket; nhiều tiến trình hoặc luồng có thể chia sẻ socket theo cơ chế của hệ điều hành; một dịch vụ có thể có nhiều socket cho nhiều kết nối.

Vì vậy, câu nói “cổng 8080 đang chạy” thường là cách nói tắt. Chính xác hơn là có một socket đang bind vào địa chỉ cục bộ và cổng 8080, hoặc có một dịch vụ đang lắng nghe trên socket đó.

## 3. Socket và endpoint

**Socket** là một điểm cuối giao tiếp được hệ điều hành cung cấp cho chương trình. Trong lập trình mạng, chương trình thường tạo socket bằng API, cấu hình loại socket và giao thức, rồi thực hiện các thao tác như bind, listen, accept, connect, send hoặc receive.

Một socket mạng thường gắn với:

- Họ địa chỉ, ví dụ IPv4 (`AF_INET`) hoặc IPv6 (`AF_INET6`).
- Kiểu socket, thường là luồng byte (`SOCK_STREAM`) hoặc datagram (`SOCK_DGRAM`).
- Giao thức vận chuyển, thường là TCP hoặc UDP.
- Địa chỉ IP và cổng cục bộ; socket đã kết nối còn có địa chỉ IP và cổng ở đầu bên kia.

**Endpoint** (điểm cuối) là thông tin địa chỉ dùng để xác định một đầu giao tiếp. Với TCP hoặc UDP trên IP, endpoint thường được biểu diễn bằng địa chỉ IP và cổng, kèm giao thức khi cần phân biệt. Một cặp endpoint gồm đầu cục bộ và đầu từ xa mô tả hai phía của một luồng trao đổi.

Trong hệ điều hành kiểu Unix, socket thường được chương trình thao tác thông qua một file descriptor. Trên Windows, chương trình sử dụng socket handle do Winsock cung cấp. Cách biểu diễn trong API khác nhau, nhưng ý tưởng chung là chương trình làm việc với một đối tượng socket do hệ điều hành quản lý.

### 3.1. Phân biệt socket, cổng và kết nối

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Địa chỉ IP | Dữ liệu đi đến giao diện hoặc máy nào? | `192.0.2.20` |
| Cổng | Dữ liệu được chuyển đến điểm nhận vận chuyển nào? | TCP port `8080` |
| Socket | Chương trình dùng đối tượng nào để giao tiếp? | Socket TCP đang bind và listen |
| Endpoint | Một đầu giao tiếp được định vị ra sao? | `192.0.2.20:8080` qua TCP |
| Kết nối TCP | Hai endpoint nào đang trao đổi bằng TCP? | `client:ephemeral → server:8080` |
| Luồng (flow) | Nhóm gói tin nào được xem là cùng một luồng? | Các gói có cùng bộ trường nhận diện |

Trong thực tế, từ “socket” đôi khi được dùng để chỉ đối tượng API, đôi khi chỉ endpoint, và đôi khi chỉ một kết nối. Khi phân tích mạng, cần xem ngữ cảnh để biết người nói đang đề cập đến đối tượng nào.

## 4. Socket TCP: lắng nghe và chấp nhận kết nối

TCP cung cấp luồng byte tin cậy, có thứ tự giữa hai endpoint. Trước khi truyền dữ liệu ứng dụng, hai phía thiết lập kết nối bằng quá trình bắt tay TCP. Phía máy chủ thường tạo một socket lắng nghe; mỗi kết nối được chấp nhận tạo ra một socket đã kết nối riêng.

Trình tự phổ biến của máy chủ TCP:

1. `socket()` tạo socket kiểu luồng.
2. `bind()` gắn socket với địa chỉ IP cục bộ và cổng dịch vụ.
3. `listen()` chuyển socket sang trạng thái chờ kết nối đến.
4. `accept()` chấp nhận một kết nối đến và trả về socket đã kết nối.
5. `send()` và `recv()` hoặc các API tương đương trao đổi dữ liệu.
6. `close()` đóng socket khi hoàn tất.

Phía máy khách thường gọi `socket()`, sau đó `connect()` tới địa chỉ IP và cổng máy chủ. Hệ điều hành chọn địa chỉ nguồn và thường chọn một cổng tạm thời nếu ứng dụng chưa bind cổng cụ thể.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant K as Ngăn xếp TCP
    participant S as Máy chủ
    C->>K: socket() và connect(server, port)
    K->>S: SYN
    S->>K: SYN-ACK
    K->>S: ACK
    K->>C: Kết nối được thiết lập
    C->>S: Dữ liệu ứng dụng
    S-->>C: Dữ liệu phản hồi
    Note over S: Máy chủ bind() và listen() trước đó
    Note over S: accept() trả về socket cho kết nối này
```

Socket lắng nghe và socket đã chấp nhận kết nối có vai trò khác nhau. Socket lắng nghe tiếp tục nhận yêu cầu kết nối mới; socket được trả về từ `accept()` đại diện cho một kết nối cụ thể và được dùng để trao đổi byte với máy khách đó.

### 4.1. Nhiều kết nối cùng dùng một cổng máy chủ

Một máy chủ web có thể phục vụ hàng nghìn máy khách qua TCP port `443`. Điều này không có nghĩa tất cả máy khách dùng chung một kết nối. Mỗi kết nối TCP được phân biệt bằng hai endpoint.

Ví dụ, giả sử máy chủ có địa chỉ `198.51.100.20` và lắng nghe TCP port `443`. Hai kết nối có thể là:

| Kết nối | Đầu máy khách | Đầu máy chủ |
|---|---|---|
| A | `192.0.2.11:53001` | `198.51.100.20:443` |
| B | `192.0.2.12:53002` | `198.51.100.20:443` |

Hai kết nối dùng cùng địa chỉ và cổng máy chủ nhưng khác endpoint phía máy khách, nên hệ điều hành có thể phân biệt chúng. Đây là lý do socket lắng nghe có thể gắn với port `443`, trong khi nhiều socket trạng thái `ESTABLISHED` cũng có cùng cổng cục bộ `443`.

## 5. Socket UDP: trao đổi datagram

UDP cung cấp dịch vụ datagram không thiết lập kết nối theo nghĩa của TCP. Một ứng dụng có thể tạo socket datagram, bind vào cổng cục bộ rồi dùng `recvfrom()` để nhận từng datagram và biết địa chỉ nguồn của datagram đó. Để gửi, chương trình có thể dùng `sendto()` và chỉ định endpoint đích.

Máy chủ UDP thường thực hiện:

1. `socket()` tạo socket datagram.
2. `bind()` gắn socket với địa chỉ và cổng cục bộ.
3. `recvfrom()` nhận một datagram cùng thông tin nguồn.
4. `sendto()` gửi datagram phản hồi đến endpoint được chọn.

UDP không có thao tác `listen()` và `accept()` như TCP. Không có bắt tay TCP và không có socket kết nối riêng được tạo ra cho từng máy khách theo mô hình máy chủ TCP. Một socket UDP có thể nhận datagram từ nhiều nguồn, tùy cách bind và cấu hình socket.

Một số API cho phép gọi `connect()` trên socket UDP. Thao tác này thường thiết lập endpoint mặc định cho việc gửi và có thể giới hạn datagram nhận vào từ peer đó. Nó hữu ích cho ứng dụng, nhưng không tạo ra bắt tay hay bảo đảm tin cậy như kết nối TCP.

### 5.1. So sánh cách dùng socket TCP và UDP

| Đặc điểm | TCP | UDP |
|---|---|---|
| Kiểu socket phổ biến | `SOCK_STREAM` | `SOCK_DGRAM` |
| Thiết lập kết nối | Có bắt tay TCP | Không có bắt tay ở tầng UDP |
| Ranh giới dữ liệu | Luồng byte; ứng dụng tự xác định ranh giới thông điệp | Mỗi lần gửi tạo một datagram |
| Phía máy chủ | `bind()`, `listen()`, `accept()` | `bind()`, `recvfrom()` |
| Phía máy khách | Thường dùng `connect()` | Có thể dùng `sendto()` hoặc `connect()` |
| Phân phối dữ liệu | Socket kết nối được phân biệt theo hai đầu | Thường dựa vào socket cục bộ và các tiêu chí lọc peer nếu có |
| Độ tin cậy | Có truyền lại, sắp xếp thứ tự và kiểm soát luồng | Không tự bảo đảm giao nhận, thứ tự hay truyền lại |

Ứng dụng dùng UDP vẫn có thể tự xây dựng cơ chế xác nhận, truyền lại hoặc sắp xếp thông điệp. Ngược lại, việc gọi `connect()` trên UDP không biến UDP thành TCP.

## 6. Bộ thông tin nhận diện một luồng truyền

Để xác định một luồng truyền qua TCP hoặc UDP, thiết bị mạng và hệ điều hành thường xét tổ hợp các trường:

1. Địa chỉ IP nguồn.
2. Cổng nguồn.
3. Địa chỉ IP đích.
4. Cổng đích.
5. Giao thức tầng vận chuyển (TCP hoặc UDP).

Tổ hợp năm trường này thường được gọi là **5-tuple**. Nếu đã biết giao thức là TCP, bốn trường địa chỉ và cổng còn lại thường được gọi là **4-tuple** của kết nối TCP.

Ví dụ:

```text
Protocol:       TCP
Source IP:      192.0.2.11
Source port:    53001
Destination IP: 198.51.100.20
Destination port: 443
```

5-tuple này mô tả một hướng của luồng từ máy khách tới máy chủ. Gói tin phản hồi từ máy chủ có địa chỉ và cổng nguồn/đích đảo ngược. Một số công cụ hoặc hệ thống theo dõi xem hai hướng là một phiên hai chiều; một số hệ thống biểu diễn từng hướng thành một luồng riêng. Vì vậy, khi đọc kết quả phân tích, cần biết quy ước của công cụ.

### 6.1. Vì sao chỉ nhìn cổng đích là chưa đủ?

Một máy chủ có thể cung cấp nhiều dịch vụ, và nhiều máy khách có thể kết nối cùng một dịch vụ. Nếu chỉ nhìn thấy TCP port `443`, ta mới biết gói tin hướng đến một điểm nhận thường dùng cho HTTPS; chưa đủ để xác định máy khách nào gửi, máy chủ nào nhận hoặc gói tin thuộc kết nối nào.

Ví dụ:

| Giao thức | IP nguồn | Cổng nguồn | IP đích | Cổng đích |
|---|---|---:|---|---:|
| TCP | `192.0.2.11` | 53001 | `198.51.100.20` | 443 |
| TCP | `192.0.2.12` | 53002 | `198.51.100.20` | 443 |
| UDP | `192.0.2.11` | 53001 | `198.51.100.20` | 443 |

Hai dòng đầu là hai kết nối TCP khác nhau vì endpoint nguồn khác nhau. Dòng thứ ba dùng UDP, nên cũng khác luồng dù các giá trị địa chỉ và cổng trùng với dòng đầu. Giao thức là một phần của bộ nhận diện.

### 6.2. Bộ nhận diện luồng và việc phân phối socket

Khi nhận gói tin, hệ điều hành kiểm tra giao thức và các trường địa chỉ/cổng để tìm socket phù hợp. Quy tắc chi tiết phụ thuộc giao thức, họ địa chỉ, trạng thái socket và cách ứng dụng bind.

Với TCP, một socket lắng nghe thường được xác định bằng địa chỉ cục bộ và cổng cục bộ cùng giao thức. Sau khi bắt tay, socket kết nối còn gắn với endpoint từ xa. Nhờ vậy, máy chủ có thể duy trì nhiều kết nối cùng port dịch vụ.

Với UDP, socket thường được bind vào địa chỉ và cổng cục bộ. Nếu socket chưa kết nối, nó có thể nhận datagram từ nhiều endpoint nguồn. Nếu socket UDP đã `connect()`, hệ điều hành thường chỉ chuyển đến socket các datagram phù hợp với peer đã chọn. Hành vi cụ thể còn chịu ảnh hưởng của wildcard address, IPv4/IPv6 và cơ chế dùng chung cổng.

## 7. Địa chỉ wildcard, cổng tạm và xung đột bind

Khi một máy chủ bind socket, nó có thể chọn một địa chỉ IP cụ thể hoặc địa chỉ wildcard:

- `127.0.0.1` là địa chỉ loopback IPv4; dịch vụ chỉ nhận kết nối qua giao diện loopback tương ứng.
- `0.0.0.0` thường có nghĩa là bind trên mọi địa chỉ IPv4 cục bộ.
- `::1` là địa chỉ loopback IPv6.
- `::` thường biểu thị wildcard IPv6. Tùy cấu hình hệ điều hành, socket IPv6 wildcard có thể nhận cả lưu lượng IPv4-mapped hoặc chỉ IPv6.

Bind vào `127.0.0.1` phù hợp với dịch vụ chỉ dành cho chương trình trên cùng máy. Bind vào `0.0.0.0` có thể làm dịch vụ tiếp cận được qua các giao diện mạng khác, nếu định tuyến và firewall cho phép. Vì vậy, địa chỉ bind là một lựa chọn ảnh hưởng trực tiếp đến phạm vi truy cập.

Một lỗi phổ biến là `Address already in use` hoặc thông báo tương đương. Lỗi này có thể xuất hiện khi một socket khác đã bind vào tổ hợp địa chỉ/cổng tương thích, hoặc khi quy tắc tái sử dụng địa chỉ/cổng không cho phép bind mới. Không nên mặc định rằng chỉ cần bật `SO_REUSEADDR` hay `SO_REUSEPORT` là giải quyết được mọi trường hợp: ý nghĩa và điều kiện áp dụng khác nhau giữa hệ điều hành.

Máy khách thường không cần chọn cổng nguồn cố định. Khi `connect()` được gọi mà chưa có cổng nguồn, hệ điều hành có thể tự cấp một cổng tạm còn khả dụng. Việc này cho phép cùng một máy mở nhiều kết nối đi mà không phải cấu hình cổng riêng cho từng ứng dụng.

## 8. NAT và thay đổi bộ thông tin luồng

Trong mạng gia đình hoặc doanh nghiệp, nhiều thiết bị có thể dùng địa chỉ IP riêng và chia sẻ một địa chỉ IP công cộng thông qua NAT (Network Address Translation). Đối với NAT có chuyển đổi cổng (NAPT/PAT), thiết bị biên thường thay đổi địa chỉ IP và/hoặc cổng nguồn để phân biệt các luồng đi ra.

Ví dụ, hai máy trong mạng riêng cùng kết nối tới máy chủ TCP port `443`:

```text
Trước NAT:
192.168.1.10:51000 -> 198.51.100.20:443 (TCP)
192.168.1.11:51000 -> 198.51.100.20:443 (TCP)

Sau NAT, ví dụ:
203.0.113.5:62001 -> 198.51.100.20:443 (TCP)
203.0.113.5:62002 -> 198.51.100.20:443 (TCP)
```

Thiết bị NAT lưu trạng thái ánh xạ để khi gói phản hồi quay về, nó biết phải chuyển đến máy nội bộ nào. Hai máy có thể dùng cùng cổng nguồn `51000` ở bên trong vì NAT cấp các cổng bên ngoài khác nhau trong ví dụ này.

NAT làm thay đổi bộ trường nhìn thấy ở mỗi phía của thiết bị biên. Khi điều tra kết nối, cần biết điểm quan sát nằm trước hay sau NAT; nếu không, ta có thể nhầm địa chỉ nguồn hoặc cổng nguồn của máy khách. Firewall trạng thái cũng thường theo dõi các bộ trường và trạng thái luồng để quyết định cho phép gói tin đi qua.

## 9. Quan sát cổng và socket trên hệ điều hành

Khi một ứng dụng không kết nối được, cần xác định dịch vụ có đang lắng nghe không, socket bind vào địa chỉ nào, cổng nào đang được dùng và kết nối đang ở trạng thái gì.

Trên Linux, có thể dùng:

```bash
ss -lntup
ss -nt state established
```

`ss -lntup` liệt kê socket TCP/UDP đang lắng nghe cùng thông tin tiến trình nếu có đủ quyền; `ss -nt state established` hiển thị các kết nối TCP đã thiết lập. Tùy chọn và quyền người dùng ảnh hưởng đến mức chi tiết có thể xem.

Trên Windows, có thể dùng:

```powershell
netstat -ano
Get-NetTCPConnection
Get-NetUDPEndpoint
```

`netstat -ano` hiển thị địa chỉ/cổng cục bộ, địa chỉ/cổng từ xa, trạng thái và PID. `Get-NetTCPConnection` và `Get-NetUDPEndpoint` cung cấp thông tin socket TCP và endpoint UDP qua PowerShell.

Khi đọc kết quả, cần phân biệt:

- `LISTEN` (TCP): socket đang chờ yêu cầu kết nối đến.
- `ESTABLISHED` (TCP): kết nối TCP đã được thiết lập.
- `TIME_WAIT` (TCP): trạng thái chờ sau khi một phía đóng kết nối chủ động, nhằm xử lý các segment còn trễ và bảo vệ việc tái sử dụng bộ nhận diện kết nối.
- UDP endpoint: socket UDP đã bind; UDP không có các trạng thái kết nối TCP như `LISTEN` hoặc `ESTABLISHED`.

Một dịch vụ có thể chỉ bind loopback nên không truy cập được từ máy khác, dù lệnh kiểm tra vẫn cho thấy cổng đang lắng nghe. Ngược lại, thấy socket đang lắng nghe cũng chưa chứng minh firewall, định tuyến, DNS hay ứng dụng phía máy khách đều hoạt động đúng.

## 10. Ví dụ tổng hợp: một trình duyệt mở trang web

Giả sử trình duyệt trên máy có IP `192.0.2.11` mở một trang HTTPS tại máy chủ `198.51.100.20`. Trình duyệt cần kết nối tới dịch vụ trên TCP port `443`.

Hệ điều hành có thể cấp cổng tạm `53001` cho socket phía máy khách. Kết nối được mô tả như sau:

```text
TCP 192.0.2.11:53001 -> 198.51.100.20:443
```

Trình duyệt gọi `connect()`; TCP thực hiện bắt tay; máy chủ nhận kết nối qua socket lắng nghe port `443`; lời gọi `accept()` trả về socket kết nối để máy chủ trao đổi dữ liệu với trình duyệt. Nếu trình duyệt mở thêm một kết nối khác, hệ điều hành có thể cấp một cổng nguồn khác, còn máy chủ vẫn tiếp tục dùng port `443`.

Nếu trình duyệt truy cập một dịch vụ HTTP/3, dữ liệu ứng dụng có thể đi qua QUIC trên UDP, thường dùng UDP port `443`. Dù số cổng đích giống nhau, giao thức vận chuyển và ngữ nghĩa socket khác với kết nối TCP ở trên.

Nếu máy khách nằm sau NAT, máy chủ có thể nhìn thấy địa chỉ IP công cộng và cổng đã được NAT ánh xạ, thay vì địa chỉ riêng và cổng tạm ban đầu của máy khách. Bộ theo dõi trạng thái trên NAT giữ thông tin để chuyển gói phản hồi về đúng thiết bị nội bộ.

Ví dụ này cho thấy muốn hiểu một phiên truyền, cần xét đồng thời địa chỉ IP, cổng, giao thức, socket mà ứng dụng sử dụng và vị trí quan sát trong mạng.

## 11. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
|---|---|
| Một cổng tương ứng với một tiến trình | Cổng là thông tin tầng vận chuyển; hệ điều hành ánh xạ gói tin đến socket và tiến trình sở hữu hoặc chia sẻ socket đó |
| TCP port 443 và UDP port 443 là một | Chúng thuộc hai không gian cổng theo giao thức khác nhau |
| Một máy chủ chỉ có thể phục vụ một máy khách trên một cổng | Nhiều kết nối TCP có thể cùng dùng cổng cục bộ của máy chủ vì endpoint từ xa khác nhau |
| UDP `connect()` thực hiện bắt tay | UDP không có bắt tay; `connect()` chỉ cấu hình peer mặc định và hành vi lọc/gửi của socket |
| Cổng đích đủ để nhận diện kết nối | Cần thêm giao thức, địa chỉ nguồn, cổng nguồn và địa chỉ đích |
| Cổng đang LISTEN nghĩa là dịch vụ truy cập được từ Internet | Còn phụ thuộc địa chỉ bind, firewall, định tuyến, NAT và chính sách mạng |
| Mọi máy đều dùng cùng dải cổng tạm | Dải thực tế phụ thuộc hệ điều hành và cấu hình |

## 12. Tự kiểm tra

1. Địa chỉ IP và cổng giải quyết hai vấn đề khác nhau nào khi phân phối dữ liệu?
2. Vì sao TCP port `443` và UDP port `443` không được xem là cùng một socket?
3. Một máy chủ TCP có thể phục vụ nhiều kết nối trên cùng cổng `443` bằng cách nào?
4. 5-tuple gồm những trường nào? Vì sao chỉ biết cổng đích chưa đủ để nhận diện một luồng?
5. `connect()` trên socket UDP khác gì so với thiết lập kết nối TCP?
6. Bind một dịch vụ vào `127.0.0.1` khác gì bind vào `0.0.0.0`?
7. NAT có thể thay đổi những trường nào trong bộ thông tin nhận diện luồng?

**Gợi ý trả lời:** IP định vị giao diện/máy ở tầng Internet, còn cổng chọn điểm nhận ở tầng vận chuyển; TCP và UDP có không gian cổng độc lập; máy chủ phân biệt kết nối TCP bằng endpoint cục bộ và từ xa; 5-tuple gồm giao thức, IP nguồn, cổng nguồn, IP đích và cổng đích; UDP `connect()` không tạo bắt tay; `127.0.0.1` giới hạn vào loopback còn `0.0.0.0` bind mọi địa chỉ IPv4 cục bộ; NAT có thể dịch địa chỉ và cổng ở một hoặc cả hai phía tùy loại NAT.

## 13. Kết luận

Cổng cho phép tầng vận chuyển phân biệt các điểm nhận dữ liệu trên một máy; socket là đối tượng giao tiếp mà ứng dụng sử dụng; endpoint mô tả một đầu giao tiếp; còn bộ 4-tuple hoặc 5-tuple giúp hệ điều hành và thiết bị mạng nhận diện kết nối, luồng truyền. TCP dùng socket lắng nghe và socket kết nối để phục vụ nhiều máy khách đồng thời, trong khi UDP trao đổi datagram qua socket mà không cần bắt tay. Khi kết hợp các khái niệm này với NAT, địa chỉ bind và công cụ quan sát của hệ điều hành, ta có thể giải thích dữ liệu được chuyển đến ứng dụng nào và chẩn đoán nhiều lỗi kết nối thường gặp.
