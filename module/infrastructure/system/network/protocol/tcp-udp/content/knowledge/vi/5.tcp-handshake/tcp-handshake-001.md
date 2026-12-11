# Mở chủ động, mở thụ động và vai trò hai đầu kết nối

Một kết nối TCP luôn có hai endpoint, nhưng hai endpoint không nhất thiết bắt đầu giao tiếp theo cùng một cách. Thông thường, một bên **mở chủ động** (active open) bằng cách gửi SYN để yêu cầu kết nối; bên kia **mở thụ động** (passive open) bằng cách lắng nghe và chờ SYN đến. Đây là cơ chế nền tảng phía sau mô hình client/server quen thuộc.

Hiểu rõ hai kiểu mở giúp ta phân biệt vai trò của ứng dụng với trạng thái TCP, biết vì sao máy chủ gọi `listen()` và `accept()` còn máy khách gọi `connect()`, và đọc được trạng thái `LISTEN`, `SYN-SENT`, `SYN-RECEIVED` hay `ESTABLISHED` khi chẩn đoán mạng.

## 1. Hai endpoint và hai cách bắt đầu kết nối

TCP cung cấp một luồng byte tin cậy giữa hai endpoint. Một kết nối TCP được nhận diện bởi giao thức TCP và bộ bốn thông tin:

- Địa chỉ IP nguồn.
- Cổng TCP nguồn.
- Địa chỉ IP đích.
- Cổng TCP đích.

Ví dụ, một máy khách có thể kết nối từ `192.0.2.15:53000` đến máy chủ `198.51.100.20:443`. Cổng `53000` thường là cổng tạm thời do hệ điều hành máy khách chọn; cổng `443` là cổng dịch vụ HTTPS truyền thống.

Hai endpoint có vai trò khác nhau trong lúc thiết lập:

| Kiểu mở | Bên thực hiện | Hành động TCP | Trạng thái điển hình ban đầu |
| --- | --- | --- | --- |
| Active open (mở chủ động) | Endpoint muốn khởi tạo kết nối | Gửi SYN đến endpoint từ xa | `SYN-SENT` |
| Passive open (mở thụ động) | Endpoint sẵn sàng nhận kết nối | Chờ SYN đến trên socket lắng nghe | `LISTEN` |

Trong tình huống phổ biến, ứng dụng client thực hiện active open và ứng dụng server thực hiện passive open. Tuy nhiên, **client/server là vai trò ở tầng ứng dụng**, còn active/passive open mô tả cách TCP bắt đầu kết nối. Hai cặp khái niệm thường đi cùng nhau nhưng không phải là một.

Ví dụ, một dịch vụ có thể chủ động kết nối đến hệ thống quản lý để gửi dữ liệu; khi đó tiến trình đóng vai trò server theo nghiệp vụ vẫn có thể là bên active open của một kết nối TCP cụ thể. Trong ứng dụng ngang hàng (peer-to-peer), mỗi peer cũng có thể chủ động kết nối đến peer khác.

## 2. Active open: bên gửi SYN trước

Khi ứng dụng muốn kết nối đến một endpoint TCP từ xa, nó yêu cầu hệ điều hành thực hiện active open. Trong socket API thông dụng, lời gọi `connect()` khởi tạo quá trình này.

Trình tự khái quát:

1. Ứng dụng tạo socket TCP.
2. Ứng dụng có thể bind vào địa chỉ/cổng nguồn cụ thể; nếu không, hệ điều hành thường tự chọn địa chỉ nguồn phù hợp và một cổng tạm thời.
3. Ứng dụng gọi `connect()` với địa chỉ IP và cổng đích.
4. TCP gửi segment SYN và chuyển endpoint sang trạng thái `SYN-SENT`.
5. Khi nhận SYN-ACK hợp lệ, TCP gửi ACK xác nhận và chuyển sang `ESTABLISHED`.
6. Ứng dụng có thể trao đổi dữ liệu qua socket sau khi kết nối được thiết lập.

```mermaid
sequenceDiagram
    participant App as Ứng dụng client
    participant C as TCP phía client
    participant S as TCP phía server
    App->>C: connect(server_ip, server_port)
    C->>S: SYN, Seq=x
    Note over C: SYN-SENT
    S-->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over C,S: ESTABLISHED ở cả hai phía
    C->>S: Dữ liệu ứng dụng
```

`connect()` thường chỉ trả về thành công sau khi handshake hoàn tất. Với socket non-blocking, lời gọi có thể trả về ngay với trạng thái đang tiến hành; ứng dụng cần chờ sự kiện socket và kiểm tra kết quả kết nối theo API của hệ điều hành.

Active open không có nghĩa bên gọi sẽ luôn gửi nhiều dữ liệu hơn. Nó chỉ cho biết endpoint đó khởi xướng handshake. Sau khi kết nối thành công, cả hai phía đều có thể gửi và nhận dữ liệu theo cơ chế song công toàn phần của TCP.

## 3. Passive open: bên chờ kết nối đến

Một ứng dụng muốn cung cấp dịch vụ TCP thường tạo socket, gắn socket với địa chỉ/cổng cục bộ rồi đưa socket vào trạng thái lắng nghe. Trong socket API, các lời gọi thường thấy là `socket()`, `bind()` và `listen()`.

Socket đang ở trạng thái `LISTEN` chưa đại diện cho một kết nối TCP đã thiết lập với một máy khách cụ thể. Nó là điểm tiếp nhận yêu cầu kết nối đến cổng dịch vụ. Khi SYN đến phù hợp với socket lắng nghe, TCP phía máy chủ phản hồi SYN-ACK và tiến hành handshake.

Trình tự khái quát:

1. Server tạo socket TCP.
2. Server bind socket vào địa chỉ IP và cổng cần cung cấp.
3. Server gọi `listen()`; socket chuyển sang trạng thái `LISTEN`.
4. Khi SYN đến, TCP gửi SYN-ACK và theo dõi yêu cầu đang bắt tay, thường ở trạng thái `SYN-RECEIVED`.
5. Khi ACK cuối cùng của handshake đến hợp lệ, kết nối được thiết lập.
6. Ứng dụng gọi `accept()` để lấy socket đại diện cho kết nối đã hoàn tất và trao đổi dữ liệu với client.

```mermaid
sequenceDiagram
    participant App as Ứng dụng server
    participant S as TCP phía server
    participant C as TCP phía client
    App->>S: socket(), bind(), listen()
    Note over S: LISTEN
    C->>S: SYN, Seq=x
    Note over S: SYN-RECEIVED
    S->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over S,C: Kết nối được thiết lập
    App->>S: accept()
    S-->>App: Socket kết nối mới + địa chỉ peer
```

Trong cách triển khai thông dụng, hệ điều hành xử lý handshake trong ngăn xếp TCP. `accept()` thường lấy một kết nối đã hoàn tất khỏi hàng đợi kết nối và trả về socket mới; nó không phải lời gọi trực tiếp gửi SYN-ACK. Chi tiết hàng đợi và thời điểm một kết nối được đưa vào hàng đợi phụ thuộc hệ điều hành, nhưng ứng dụng nên hiểu `listen()` là mở điểm nhận kết nối và `accept()` là nhận socket kết nối để phục vụ peer.

Socket lắng nghe tiếp tục tồn tại sau khi `accept()` trả về. Server có thể gọi `accept()` nhiều lần để nhận nhiều kết nối. Mỗi kết nối được chấp nhận có socket riêng, trong khi socket lắng nghe tiếp tục chờ các client mới.

## 4. Phân biệt socket lắng nghe và socket kết nối

Đây là điểm dễ nhầm khi đọc code server. Socket lắng nghe và socket trả về từ `accept()` có mục đích khác nhau:

| Thuộc tính | Listening socket | Connected socket |
| --- | --- | --- |
| Mục đích | Nhận yêu cầu kết nối mới | Trao đổi dữ liệu với một peer cụ thể |
| Trạng thái điển hình | `LISTEN` | `ESTABLISHED` sau handshake |
| Endpoint từ xa | Chưa gắn với một client cụ thể | Có IP và cổng peer cụ thể |
| Lời gọi thường gặp | `bind()`, `listen()`, `accept()` | `send()`, `recv()`, `shutdown()`, `close()` |
| Vòng đời | Tồn tại để tiếp nhận nhiều kết nối | Thường gắn với một kết nối TCP |

Ví dụ, một server bind `0.0.0.0:8080` có thể nhận kết nối từ nhiều client. Các socket kết nối có thể có thông tin như:

```text
Listening socket: 0.0.0.0:8080

Connected socket A:
  Local  = 192.0.2.20:8080
  Remote = 192.0.2.15:53000

Connected socket B:
  Local  = 192.0.2.20:8080
  Remote = 192.0.2.30:54122
```

Hai socket kết nối cùng dùng cổng cục bộ `8080` nhưng khác endpoint từ xa, nên chúng là hai kết nối TCP khác nhau. Socket lắng nghe không bị biến thành socket A hoặc B; nó tiếp tục nhận yêu cầu mới.

## 5. Vai trò của hai đầu sau khi kết nối được thiết lập

Khi handshake hoàn tất, cả hai endpoint đều ở trạng thái `ESTABLISHED`. TCP cung cấp dịch vụ song công toàn phần:

- Mỗi bên có thể gửi dữ liệu độc lập với bên kia.
- Mỗi bên có sequence number riêng cho chiều dữ liệu mình gửi.
- ACK của một bên xác nhận byte mà bên đó đã nhận từ chiều gửi của peer.
- Cửa sổ nhận (receive window) được quảng bá để điều khiển lượng dữ liệu peer có thể gửi mà chưa cần xác nhận.
- Cả hai phía tham gia retransmission, flow control và congestion control theo vai trò sender/receiver ở từng thời điểm.

Do đó, sau khi kết nối đã thiết lập, không nên nghĩ client chỉ gửi request còn server chỉ gửi response ở cấp TCP. Đó là quy ước của nhiều giao thức ứng dụng như HTTP, không phải giới hạn của TCP. Một giao thức ứng dụng có thể cho phép hai phía gửi thông điệp bất kỳ lúc nào.

Vai trò active opener và passive opener vẫn hữu ích để mô tả cách kết nối bắt đầu, nhưng không quyết định quyền điều khiển kết nối hoặc quyền truyền dữ liệu sau handshake.

## 6. Trạng thái TCP trong quá trình mở kết nối

Một số trạng thái quan trọng trong TCP state machine:

| Trạng thái | Ý nghĩa | Thường thấy ở đâu trong quá trình mở |
| --- | --- | --- |
| `CLOSED` | Không có kết nối TCP đang hoạt động | Trước khi mở hoặc sau khi kết thúc |
| `LISTEN` | Chờ yêu cầu kết nối đến | Passive open ở phía server |
| `SYN-SENT` | Đã gửi SYN và chờ phản hồi | Active open ở phía khởi tạo |
| `SYN-RECEIVED` | Đã nhận SYN và gửi SYN-ACK, chờ ACK cuối | Passive open thông thường |
| `ESTABLISHED` | Kết nối đã thiết lập, có thể truyền dữ liệu | Cả hai phía sau handshake |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> LISTEN: passive OPEN / listen
    CLOSED --> SYN_SENT: active OPEN / gửi SYN
    LISTEN --> SYN_RECEIVED: nhận SYN / gửi SYN-ACK
    SYN_SENT --> ESTABLISHED: nhận SYN-ACK / gửi ACK
    SYN_RECEIVED --> ESTABLISHED: nhận ACK cuối
    ESTABLISHED --> [*]: kết nối kết thúc
```

Sơ đồ chỉ tập trung vào đường mở kết nối thông thường. TCP state machine đầy đủ còn có các trạng thái và chuyển tiếp liên quan đến đóng kết nối, retransmission, simultaneous open và các trường hợp bất thường.

Nếu `SYN-SENT` kéo dài, endpoint active open có thể đang chờ SYN-ACK nhưng không nhận được phản hồi. Nguyên nhân có thể là route sai, firewall lọc SYN/SYN-ACK, máy đích không hoạt động hoặc dịch vụ không phản hồi. Nếu phía server thường xuyên có `SYN-RECEIVED` tồn đọng, cần kiểm tra ACK cuối có quay về hay không, đường về, tải hệ thống và các biện pháp bảo vệ chống SYN flood.

## 7. Ví dụ socket TCP ở phía server và client

Đoạn Python sau minh họa passive open ở server. Server bind cổng `9000`, lắng nghe rồi nhận từng kết nối. Mỗi socket được trả về từ `accept()` dùng để trao đổi dữ liệu với một client.

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", 9000))
    listener.listen(10)
    print("Listening on port 9000")

    connection, peer = listener.accept()
    with connection:
        print("Accepted connection from", peer)
        data = connection.recv(1024)
        connection.sendall(b"Received: " + data)
```

Client thực hiện active open bằng `connect()`:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(("127.0.0.1", 9000))
    client.sendall(b"hello")
    response = client.recv(1024)
    print(response.decode())
```

Chạy server trước, sau đó chạy client trên cùng máy. Client kết nối đến loopback `127.0.0.1`, nên lưu lượng không cần đi qua mạng vật lý. Nếu chạy client ở máy khác, hãy thay loopback bằng địa chỉ có thể truy cập của server và bảo đảm firewall cho phép kết nối đến cổng `9000`.

Trong ví dụ server, `listen(10)` đặt gợi ý backlog cho các yêu cầu kết nối chưa được ứng dụng nhận. Ý nghĩa và giới hạn thực tế của backlog phụ thuộc hệ điều hành. Backlog không phải số lượng client tối đa mà server có thể phục vụ trong suốt vòng đời; khả năng phục vụ đồng thời còn phụ thuộc cách ứng dụng xử lý socket đã `accept()`.

## 8. Simultaneous open: cả hai phía cùng chủ động

Mô hình phổ biến là một bên active open và bên kia passive open. TCP cũng hỗ trợ trường hợp **simultaneous open**, khi cả hai endpoint đều thực hiện active open gần như cùng lúc và mỗi bên gửi SYN trước khi nhận SYN từ peer.

Khi một endpoint ở `SYN-SENT` nhận SYN từ peer, thay vì chỉ xem đó là một kết nối mới không liên quan, TCP có thể phản hồi SYN-ACK và chuyển sang `SYN-RECEIVED`. Hai phía sau đó xác nhận SYN của nhau và đi đến `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: SYN, Seq=x
    B->>A: SYN, Seq=y
    Note over A,B: Cả hai đã nhận SYN khi đang SYN-SENT
    A->>B: SYN-ACK, Ack=y+1
    B->>A: SYN-ACK, Ack=x+1
    A->>B: ACK
    B->>A: ACK
    Note over A,B: ESTABLISHED
```

Simultaneous open ít gặp trong ứng dụng client/server thông thường, nhưng có thể hữu ích trong một số hệ thống ngang hàng. Nó cho thấy active/passive open là cách mô tả hành vi khởi tạo, không phải nhãn cố định cho một loại máy.

## 9. Lỗi thường gặp khi thiết lập kết nối

| Quan sát | Diễn giải có thể có | Nên kiểm tra |
| --- | --- | --- |
| Client ở `SYN-SENT`, không thấy phản hồi | SYN hoặc SYN-ACK bị mất/lọc, máy đích không phản hồi | Route, firewall hai chiều, địa chỉ và cổng đích, packet capture ở hai đầu |
| Server không có socket `LISTEN` ở cổng cần dùng | Ứng dụng chưa bind/listen hoặc bind sai địa chỉ | Trạng thái tiến trình, cấu hình bind, cổng và address family |
| SYN đến server rồi nhận RST | Không có listener phù hợp hoặc thiết bị trung gian từ chối | Socket lắng nghe, firewall, NAT hoặc policy mạng |
| Server có nhiều `SYN-RECEIVED` | ACK cuối có thể không đến hoặc server đang chịu nhiều yêu cầu mới | Đường về, capture hai chiều, backlog, tải và dấu hiệu SYN flood |
| Handshake thành công nhưng ứng dụng không nhận dữ liệu | Kết nối TCP đã mở; vấn đề có thể ở socket được accept hoặc tầng ứng dụng | Vòng đời `accept()`, đọc socket, framing và log ứng dụng |

Trên Linux, có thể dùng các lệnh sau để xem socket lắng nghe và trạng thái TCP:

```bash
# Xem socket TCP đang lắng nghe
ss -lnt

# Xem các kết nối TCP cùng tiến trình sở hữu nếu có quyền
ss -ntp

# Bắt SYN, SYN-ACK và ACK đến/đi qua cổng 9000
sudo tcpdump -nn -i any 'tcp port 9000'
```

Trên Windows, `netstat -ano` hiển thị endpoint, trạng thái và PID. Có thể dùng Wireshark với bộ lọc `tcp.port == 9000` để theo dõi handshake. Hãy xác định SYN đầu tiên, SYN-ACK phản hồi và ACK cuối; sau đó đối chiếu với trạng thái socket trên máy client và server.

## 10. Những điểm cần nhớ

- Active open là hành động chủ động khởi tạo kết nối TCP bằng SYN; socket API thường bắt đầu việc này qua `connect()`.
- Passive open là hành động chờ kết nối đến; server thường dùng `bind()` và `listen()`, rồi `accept()` để nhận socket kết nối.
- `LISTEN`, `SYN-SENT` và `SYN-RECEIVED` mô tả các giai đoạn khác nhau trước khi kết nối đạt `ESTABLISHED`.
- Listening socket tiếp tục nhận kết nối mới; socket trả về từ `accept()` đại diện cho một kết nối cụ thể.
- Client/server là vai trò ở tầng ứng dụng; active/passive open mô tả cách TCP khởi tạo một kết nối. Sau handshake, cả hai đầu đều có thể gửi và nhận dữ liệu.
- TCP cũng hỗ trợ simultaneous open khi cả hai endpoint chủ động gửi SYN gần như cùng lúc.
- Khi chẩn đoán, kết hợp trạng thái socket, SYN/SYN-ACK/ACK trong packet capture, route, firewall và log ứng dụng.
