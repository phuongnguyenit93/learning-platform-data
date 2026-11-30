# Socket, kết nối và giao tiếp giữa hai tiến trình

> **Chương:** Mạng và Internet  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một chương trình đọc dữ liệu từ bàn phím và một chương trình khác lưu dữ liệu vào cơ sở dữ liệu có thể cần trao đổi với nhau. Nếu chúng chạy trong **hai tiến trình riêng biệt**, không thể mặc nhiên dùng biến cục bộ của chương trình này để truy cập trực tiếp vùng nhớ riêng của chương trình kia. Hệ điều hành cung cấp các cơ chế **giao tiếp liên tiến trình (inter-process communication, IPC)** và mạng để hai tiến trình trao đổi dữ liệu có kiểm soát.

Một trong các giao diện quan trọng nhất là **socket**. Socket cho phép chương trình tạo một **điểm cuối giao tiếp** và sử dụng các thao tác như gửi/nhận dữ liệu. Tùy **address family**, **kiểu socket**, giao thức và nền tảng, hai tiến trình có thể nói chuyện trên cùng một máy, giữa hai máy trong mạng nội bộ hoặc qua Internet.

~~~mermaid
flowchart LR
    subgraph A["Máy A"]
        PA["Tiến trình client"]
        SA["Socket client"]
        PA <--> SA
    end
    subgraph K["Hạ tầng OS + mạng"]
        X["TCP/IP stack, routing, buffers"]
    end
    subgraph B["Máy B"]
        SB["Socket server"]
        PB["Tiến trình server"]
        SB <--> PB
    end
    SA <--> X
    X <--> SB
~~~

Ví dụ quen thuộc: trình duyệt kết nối tới web server; ứng dụng kết nối PostgreSQL; chương trình A gửi sự kiện cho chương trình B qua localhost; một dịch vụ lắng nghe kết nối từ nhiều client. Bên dưới các ứng dụng này là những câu hỏi cơ bản: **địa chỉ đích là gì, dữ liệu được chia nhỏ ra sao, bên nhận biết khi nào đủ thông điệp, kết nối có thể bị cắt lúc nào và làm sao xử lý nhiều đối tác mà không mất dữ liệu?**

Bài này ưu tiên mô hình **socket TCP/UDP trên hệ điều hành phổ biến**, có chú thích về **Unix domain sockets (AF_UNIX)**, sự khác nhau giữa **POSIX** và **Windows**, cùng các liên hệ đến lập trình hệ thống, thuật toán, cấu trúc dữ liệu, tính đúng và hệ phân tán. Những lệnh và đoạn mã là **ví dụ minh họa**; không có server, client hay gói tin nào được thực thi trong quá trình biên soạn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **hai tiến trình** cần cơ chế IPC/mạng thay vì tùy ý truy cập bộ nhớ riêng của nhau.
2. Phân biệt **socket**, **file descriptor/handle**, **endpoint**, **IP address**, **port**, **process** và **connection**.
3. Phân biệt các address family phổ biến như **AF_INET, AF_INET6 và AF_UNIX**, cùng **SOCK_STREAM/TCP** và **SOCK_DGRAM/UDP**.
4. Mô tả vòng đời TCP server: **socket → bind → listen → accept**, và client: **socket → connect → send/recv → close**.
5. Phân biệt **listening socket** với socket được trả về từ **accept**, và giải thích cách server phục vụ nhiều client.
6. Hiểu rằng TCP truyền một **luồng byte có thứ tự**, không cung cấp ranh giới thông điệp của ứng dụng; cài được chiến lược **framing**.
7. Viết và đọc ví dụ Python gửi/nhận trên loopback, xử lý **partial send, partial recv, EOF, timeout và lỗi kết nối**.
8. Phân biệt UDP với TCP về **datagram, địa chỉ đích, độ tin cậy, thứ tự và giới hạn kích thước**.
9. Nêu những cơ chế IPC nội máy như **Unix domain socket, pipe và shared memory**, cùng chi phí/giới hạn của chúng.
10. Phân tích **blocking/nonblocking I/O, multiplexing, thread, async, flow control và backpressure**.
11. Giải thích **shutdown, half-close, TIME_WAIT**, việc đóng socket và sự khác biệt giữa **đã gửi byte** với **nghiệp vụ đã hoàn tất**.
12. Hiểu ranh giới **DNS, NAT, firewall, TLS và authentication**, không coi TCP socket tự cung cấp mã hóa hoặc định danh đối tác.
13. Thiết kế bài toán giao tiếp hai tiến trình với **protocol rõ ràng, giới hạn độ dài, đồng bộ, timeout, xử lý lỗi và kiểm thử**.

## 2. Hai tiến trình muốn giao tiếp: từ bộ nhớ riêng tới IPC

### 2.1. Process không chỉ là một hàm đang chạy

Một **process (tiến trình)** là một thực thể thực thi được hệ điều hành quản lý. Trên các hệ điều hành có bộ nhớ ảo hiện đại, tiến trình thông thường có **không gian địa chỉ ảo riêng**. Hai tiến trình có thể có những biến cùng tên `counter` nhưng đó không mặc nhiên là cùng một vùng dữ liệu.

~~~text
Process A                         Process B
┌────────────────────────┐       ┌────────────────────────┐
│ counter = 10           │       │ counter = 10           │
│ heap / stack / threads │       │ heap / stack / threads │
└────────────────────────┘       └────────────────────────┘
          │                                │
          └────── IPC / socket / OS ──────┘
~~~

Đây là mô hình logic: cách các trang vật lý được chia sẻ, copy-on-write và mapping đặc biệt phụ thuộc OS. Nhưng ở tầng ứng dụng, **hai process không được tự ý dereference con trỏ tới bộ nhớ riêng của nhau**. Phải sử dụng giao diện có quyền và hợp đồng cụ thể.

### 2.2. Giao tiếp liên tiến trình có nhiều cách

| Cơ chế | Cách nhìn đơn giản | Phù hợp khi |
| --- | --- | --- |
| Pipe/anonymous pipe | Luồng byte qua kernel giữa các endpoint | Pipeline, parent–child, luồng dữ liệu có hướng |
| Named pipe/FIFO | Kênh byte có tên theo nền tảng | Hai process trong cùng hệ thống muốn trao đổi đơn giản |
| Unix domain socket | Endpoint dạng socket trong cùng hệ điều hành | Client–server nội máy, stream/datagram, có thể có quyền truy cập riêng |
| TCP socket | Luồng byte giữa hai endpoint qua TCP/IP | Giao tiếp client–server, cùng máy hoặc qua mạng |
| UDP socket | Gửi/nhận các datagram độc lập | Gói tin nhỏ, truyền thời gian thực, khám phá dịch vụ, tự thiết kế cơ chế bổ sung nếu cần |
| Shared memory | Nhiều process cùng truy cập vùng nhớ có quản lý | Dữ liệu lớn, cần ít copy; **phải tự đồng bộ** |
| Message queue | Trao đổi các bản ghi thông điệp qua hệ thống trung gian | Tách producer/consumer, lưu hàng đợi, retry/ack theo contract |
| RPC/HTTP | Protocol tầng ứng dụng trên transport | Gọi dịch vụ bằng yêu cầu/đáp ứng có schema |

Không có một IPC duy nhất tốt nhất cho mọi bài toán. Socket đặc biệt hữu ích khi muốn **một giao diện gần giống client–server**, có thể hỗ trợ cả giao tiếp nội máy và qua mạng.

### 2.3. Socket không phải một biến toàn cục dùng chung

Khi process A gọi `send`, nó không tự gán một biến ở process B. Thay vào đó, dữ liệu được chuyển qua các tầng của giao thức và bộ đệm; process B gọi `recv`/cơ chế I/O để lấy byte và **tự giải mã, kiểm tra, cập nhật trạng thái của mình**.

~~~mermaid
flowchart LR
    A["A: đối tượng dữ liệu"] --> B["Serialize / encode"]
    B --> C["Gửi bytes qua socket"]
    C --> D["Kernel / transport"]
    D --> E["Nhận bytes"]
    E --> F["Parse / validate"]
    F --> G["B: cập nhật trạng thái"]
~~~

Sơ đồ này tách **dữ liệu theo giá trị** khỏi **tham chiếu trong RAM**. Với một số cơ chế nội máy, kernel có thể tối ưu copy hoặc chuyển descriptor, nhưng hai process **không tự có một con trỏ Python chung** chỉ vì dùng socket.

### 2.4. Giao tiếp là một hợp đồng giữa hai bên

Hai chương trình muốn hiểu nhau phải thống nhất:

- **Địa chỉ/điểm cuối:** nói chuyện với process nào, qua interface nào?
- **Transport:** TCP, UDP, Unix domain socket hay giao diện khác?
- **Encoding:** UTF-8, JSON, binary, protobuf hoặc định dạng khác?
- **Framing:** phân chia một luồng byte thành thông điệp thế nào?
- **Ý nghĩa:** mỗi thông điệp là lệnh, kết quả, lỗi hay sự kiện?
- **Deadline/retry:** khi nào từ bỏ, khi nào gửi lại, làm sao tránh trùng?
- **Bảo mật:** ai được phép kết nối, ai là người gửi, có cần TLS?

Địa chỉ TCP đúng chưa đủ để tạo protocol đúng. Nếu một bên gửi JSON nhưng bên kia đọc binary cố định, kết nối có thể thiết lập thành công mà **ứng dụng vẫn không giao tiếp được**.

## 3. Socket, endpoint, địa chỉ và cổng

### 3.1. Socket là một đối tượng do hệ điều hành quản lý

Trong nhiều API socket, chương trình tạo một socket bằng cách chọn:

1. **Address family/domain:** cách biểu diễn địa chỉ, ví dụ IPv4 hoặc Unix domain.
2. **Socket type:** kiểu giao tiếp, ví dụ stream hoặc datagram.
3. **Protocol:** giao thức phù hợp, thường được OS chọn mặc định cho kiểu/address family thông dụng.

Trong Python:

~~~python
import socket

# IPv4 TCP stream socket (chưa kết nối).
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.close()
~~~

Trên POSIX, một socket thường được tham chiếu qua **file descriptor** — một số nguyên nhỏ trong bảng descriptor của process. Trên Windows, socket dùng kiểu handle/API Winsock với chi tiết khác POSIX; không nên giả định số descriptor của process A có ý nghĩa trong process B.

### 3.2. Endpoint của TCP thường gồm địa chỉ IP và port

Một endpoint có thể được mô tả bằng cặp **(địa chỉ IP, port)**. Ví dụ:

~~~text
Server endpoint: 127.0.0.1:8080
Client endpoint: 127.0.0.1:53124   (cổng nguồn ví dụ)
~~~

**127.0.0.1** là địa chỉ IPv4 loopback. Lưu lượng tới loopback được xử lý bên trong host theo mô hình mạng IP, không cần đi ra mạng LAN để tới máy khác. **8080** là một port thường dùng cho dịch vụ thử nghiệm; nó không được dành riêng mặc định cho một chương trình cụ thể.

Trong một kết nối TCP thông thường, cặp endpoint đầu xa và đầu gần tạo ra một **4-tuple**:

\[
(\text{source IP},\ \text{source port},\ 
 \text{destination IP},\ \text{destination port}).
\]

Trong ngữ cảnh phân biệt protocol ở tầng transport, có thể nói **5-tuple** khi thêm giao thức (TCP/UDP). **Một port đơn lẻ không định danh duy nhất mọi kết nối**; server lắng nghe một port nhưng có thể có nhiều kết nối TCP cùng lúc từ các client khác nhau.

### 3.3. IP address không phải PID

Một process có thể mở **nhiều socket** và nhiều kết nối. Nhiều process có thể cùng dùng một máy có IP giống nhau; một process có thể dùng cả IPv4 và IPv6, hoặc giao tiếp qua các interfaces khác nhau.

~~~text
Máy 192.0.2.10
  ├─ Web server: 192.0.2.10:443
  ├─ API thử nghiệm: 127.0.0.1:8080
  └─ Client: 192.0.2.10:53210 → remote server:443
~~~

`192.0.2.10` thuộc dải địa chỉ IPv4 dành cho **ví dụ tài liệu**, không phải một server được chỉ định ngoài đời. OS liên kết socket với trạng thái transport, process và quyền theo các API tương ứng; ánh xạ **PID ↔ port** không phải quan hệ một-một bất biến.

### 3.4. Loopback, wildcard và interface thực

Những cách bind server thường gặp:

| Địa chỉ bind | Ý nghĩa khái quát |
| --- | --- |
| `127.0.0.1` | Chỉ loopback IPv4 của máy đó |
| `0.0.0.0` | IPv4 wildcard: lắng nghe trên các địa chỉ IPv4 local phù hợp |
| `::1` | Loopback IPv6 |
| `::` | IPv6 wildcard; hành vi liên quan IPv4 còn phụ thuộc `IPV6_V6ONLY` và nền tảng |
| Một IP interface cụ thể | Chỉ địa chỉ local phù hợp được chọn |

**Bind `0.0.0.0` không có nghĩa client phải kết nối tới địa chỉ `0.0.0.0`.** Client phải dùng một địa chỉ **có thể định tuyến tới máy server**, ví dụ `127.0.0.1` nếu cùng máy hoặc IP LAN/public phù hợp nếu qua mạng.

Bind wildcard **mở rộng bề mặt tiếp xúc** tới nhiều interfaces; với dịch vụ thử nghiệm không có xác thực, **ưu tiên loopback**. Firewall, routing và NAT vẫn có thể giới hạn hoặc thay đổi khả năng truy cập; bind wildcard không tự bảo đảm Internet thấy được cổng đó.

### 3.5. Port nằm trong khoảng nào?

Trong TCP/UDP, port là trường 16 bit không dấu, có thể biểu diễn các giá trị từ **0 đến 65535**. Trong API `bind`, yêu cầu port **0** thường có nghĩa **để OS chọn một port khả dụng** cho socket, rất hữu ích trong kiểm thử tránh hard-code cổng:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.bind(("127.0.0.1", 0))
    chosen_port = listener.getsockname()[1]
    print("Port do OS cấp:", chosen_port)
~~~

Đoạn này chỉ **bind** rồi đóng socket; chưa gọi `listen`, nên **chưa mở TCP listening server**. Nó cũng không đặt trước một port để sử dụng chắc chắn sau khi đã đóng socket. Nếu cần tránh race trong test, **giữ listener đang mở và truyền port đã cấp** cho client.

### 3.6. DNS hostname không phải socket địa chỉ cuối cùng

Một chương trình có thể dùng tên như `example.com`, nhưng khi tạo kết nối IP cần lựa chọn **địa chỉ IPv4/IPv6 đã phân giải** theo DNS và chính sách hệ điều hành. Một hostname có thể trả về **nhiều địa chỉ**; địa chỉ được chọn có thể khác giữa các lần gọi.

~~~text
"service.example"
       |
       v
DNS / name resolution
       |
       +---- IPv4 address
       +---- IPv6 address
       |
       v
Chọn endpoint / kết nối
~~~

Name resolution có thể thất bại hoặc chậm, độc lập với việc TCP connect tới địa chỉ đã chọn có thành công hay không. DNS **không tự xác thực server**; trên giao thức bảo mật, cần xác minh định danh qua cơ chế thích hợp, thường là TLS với hostname verification đúng.

### 3.7. Unix domain socket không cần IP/port

Với **AF_UNIX**, địa chỉ có thể là một **pathname** hoặc dạng đặc thù của OS (ví dụ Linux abstract namespace). Client và server giao tiếp **trong cùng hệ điều hành/host kernel**, không định tuyến qua Internet.

~~~python
import socket

if hasattr(socket, "AF_UNIX"):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.close()
~~~

`AF_UNIX` không khả dụng theo cùng cách trên mọi nền tảng/phiên bản, nên kiểm tra khả năng hỗ trợ. Với pathname socket, quyền filesystem/thư mục và việc dọn pathname sau khi kết thúc là một phần thiết kế. **Unix domain socket không phải TCP socket ở một port ẩn**; đó là address family khác.

## 4. Vòng đời kết nối TCP: server và client phối hợp ra sao?

### 4.1. TCP cung cấp những cam kết gì?

TCP là giao thức **hướng kết nối**, cung cấp luồng byte theo thứ tự cho hai endpoint trong điều kiện kết nối hoạt động và không xảy ra lỗi không thể phục hồi. TCP có các cơ chế như **đánh số thứ tự, xác nhận, truyền lại, kiểm soát luồng và kiểm soát tắc nghẽn** để phát hiện tổn thất và tổ chức chuyển dữ liệu.

Điều TCP **không** bảo đảm:

- Kết nối luôn tồn tại mãi; máy, mạng hoặc process có thể hỏng.
- Một lần `send` của A tương ứng đúng một lần `recv` của B.
- Dữ liệu đến đối tác trong một thời gian tuyệt đối cố định.
- Đối tác đã **xử lý nghiệp vụ** chỉ vì kernel phía gửi đã nhận bytes.
- Dữ liệu tự được mã hóa hoặc định danh server/client.

Truyền tin đáng tin ở tầng transport **khác** việc bảo đảm giao dịch nghiệp vụ **exactly once**.

### 4.2. Server: socket → bind → listen → accept

Quy trình một TCP server cơ bản:

~~~mermaid
flowchart TD
    A["socket(AF_INET, SOCK_STREAM)"] --> B["bind(local_ip, port)"]
    B --> C["listen(backlog)"]
    C --> D["accept() chờ kết nối hoàn tất"]
    D --> E["Trả về connected_socket + peer_address"]
    E --> F["send/recv trên connected_socket"]
    F --> G["close connected_socket"]
    G --> D
~~~

Các bước có ý nghĩa:

1. **`socket`:** tạo đối tượng socket chưa gắn địa chỉ/luồng kết nối cụ thể.
2. **`bind`:** gắn địa chỉ local và port mà OS cho phép. Có thể thất bại do địa chỉ không thuộc host, quyền hoặc port đang bị dùng.
3. **`listen`:** đưa stream socket sang chế độ lắng nghe kết nối. Tham số **backlog** liên quan tới giới hạn hàng đợi kết nối, với cách diễn giải/giới hạn phụ thuộc OS; **không phải số client tối đa suốt đời server**.
4. **`accept`:** lấy một kết nối đã được OS xử lý tới trạng thái phù hợp, trả về **một socket mới đang kết nối** và thông tin peer.
5. **`send/recv`:** trao đổi byte trên socket kết nối ấy.
6. **`close`:** giải phóng socket/handle theo hợp đồng; các bước đóng transport có thể tiếp diễn trong kernel.

### 4.3. Listening socket không phải connected socket

Sau khi server gọi `accept`:

~~~text
Server process
   ├─ listening socket: 127.0.0.1:8080
   │     └─ accept() chờ các kết nối tiếp theo
   │
   ├─ connected socket A:
   │     local 127.0.0.1:8080 ↔ peer 127.0.0.1:53124
   │
   └─ connected socket B:
         local 127.0.0.1:8080 ↔ peer 127.0.0.1:53125
~~~

**Một listening socket có thể sinh nhiều connected sockets**, một cái cho mỗi kết nối TCP được accept. Đây là lý do một server cùng port vẫn phục vụ nhiều client đồng thời.

Không dùng chính listening socket để `recv` nội dung ứng dụng của một client đã kết nối. Cần dùng **socket được trả về từ accept**. Trong các API khác nhau có thể có cơ chế tích hợp, nhưng sự phân biệt **listener** và **connection** là nền tảng.

### 4.4. Client: socket → connect → send/recv

Client tạo socket TCP và gọi `connect` tới địa chỉ server:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.settimeout(5.0)
    client.connect(("127.0.0.1", 8080))
    # Trao đổi bytes tại đây nếu server đang lắng nghe.
~~~

Đây là **đoạn minh họa**, sẽ báo lỗi nếu không có server tại địa chỉ và cổng đã chọn. Trên socket blocking, `connect` có thể chờ handshake hoặc báo lỗi/timeout. Với nonblocking socket, `connect` có thể báo quá trình **đang diễn ra**, cần theo dõi readiness và kiểm tra kết quả qua API phù hợp.

### 4.5. TCP three-way handshake

Để thiết lập kết nối TCP thông thường, một chuỗi khái niệm:

~~~mermaid
sequenceDiagram
    participant C as Client TCP stack
    participant S as Server TCP stack
    C->>S: SYN
    S-->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: Kết nối TCP được thiết lập theo state machine
    Note over C,S: API accept() phía server có thể lấy kết nối đã hoàn tất
~~~

TCP handshake là quá trình **ở transport/kernel**, không phải ứng dụng phải tự gửi ba chuỗi ký tự `"SYN"`, `"ACK"` bằng `sendall`. Trong các trường hợp đặc biệt như TCP Fast Open, cơ chế tối ưu hoặc xử lý SYN cookies có thể khác chi tiết triển khai; bản chất bài nhập môn vẫn là **hai bên đồng bộ trạng thái transport trước khi trao đổi stream thông thường**.

### 4.6. connect thành công không bảo đảm server đã xử lý request

Một `connect` thành công cho biết transport đã thiết lập kết nối thích hợp theo API, **không bảo đảm ứng dụng server đã gọi `accept`**, đọc request hoặc xử lý thành công. Kernel có thể hoàn tất handshake và đưa kết nối vào hàng đợi chờ ứng dụng accept.

Tương tự, việc server đã `accept` không chứng minh client sẽ gửi dữ liệu hữu ích. Nó có thể kết nối rồi im lặng, gửi sai định dạng hoặc đóng ngay. Vì vậy cần **timeout, protocol validation và giới hạn tài nguyên** cho mỗi connection.

### 4.7. Backlog và accept queue

`listen(backlog)` liên quan tới khả năng giữ các kết nối đang chờ ứng dụng `accept`. Trên Linux, cách tổ chức hàng đợi SYN chưa hoàn tất và hàng đợi kết nối hoàn tất có nhiều chi tiết, giới hạn cấu hình và điều kiện đặc biệt.

**Không suy `listen(5)` nghĩa là server chỉ được phục vụ tổng cộng năm client**. Nó không tự giới hạn số connected sockets đang được xử lý. Giới hạn thực còn gồm file descriptors, RAM, chính sách OS, tải ứng dụng, worker pool và khả năng đẩy lưu lượng.

### 4.8. Server có thể chỉ nghe IPv4 hoặc IPv6

`socket.AF_INET` dành cho IPv4; `socket.AF_INET6` dành cho IPv6. Việc dùng IPv6 wildcard `::` và có nhận cả IPv4 hay không phụ thuộc cấu hình **IPv6-only/dual-stack**. Server đa nền tảng không nên mặc định bind IPv6 thì IPv4 chắc chắn cũng kết nối được.

Một cách chọn endpoint thực tế là dùng `getaddrinfo`/API cấp cao xử lý hostname và tập địa chỉ, thử các endpoint theo chính sách được thiết kế. Điều này cũng quan trọng với client khi DNS trả về **cả A và AAAA records**.

### 4.9. Kết nối không phải một đối tượng chia sẻ tự động giữa hai process

Client và server mỗi bên có **socket handle riêng**, được kernel liên kết thông qua trạng thái TCP, buffers và mạng. Khi một bên đóng handle của mình, bên còn lại không “mất ngay biến socket” theo kiểu bị giải phóng vùng nhớ trong cùng process; nó nhận biết sự kiện qua **đọc EOF, lỗi gửi/nhận, timeout hoặc trạng thái protocol**.

Một socket có thể được **kế thừa hoặc chuyển handle** trong những tình huống OS cho phép (ví dụ fork/descriptor passing). Khi ấy nhiều process có thể giữ handle tới cùng một đối tượng kernel; vòng đời trở nên phụ thuộc **tất cả owner**. Đây là chi tiết khác việc hai endpoint độc lập giao tiếp qua TCP.

## 5. TCP là luồng byte: gửi “một thông điệp” không đồng nghĩa nhận “một thông điệp”

### 5.1. Bẫy đầu tiên: tin rằng `recv` trả đúng lượng `send`

Client:

~~~python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
~~~

Server **không được giả định**:

~~~python
first = conn.recv(5)   # Chắc chắn b"HELLO"?
second = conn.recv(5)  # Chắc chắn b"WORLD"?
~~~

Đối với TCP, các bytes được nhìn thấy **theo đúng thứ tự trong luồng**, nhưng hai lời gọi send có thể được phía nhận đọc thành nhiều mảnh hoặc được đọc chung nếu buffer cho phép. `recv(5)` có thể trả **ít hơn năm bytes** ngay cả khi kết nối chưa đóng, và số bytes trả về thay đổi theo thời điểm dữ liệu đã sẵn có.

### 5.2. Một ví dụ nhiều cách phân mảnh

Giả sử A gửi tổng byte stream:

~~~text
HELLOWORLD
~~~

Một số chuỗi kết quả **đều có thể xảy ra** khi B gọi `recv`:

~~~text
recv 1: "HELLO"      recv 2: "WORLD"
recv 1: "H"          recv 2: "ELL"   recv 3: "OWORLD"
recv 1: "HELLOWOR"   recv 2: "LD"
recv 1: "HELLOWORLD"
~~~

Ví dụ cuối yêu cầu kích thước `recv` đủ lớn. Không có ranh giới thông điệp giữa HELLO và WORLD ở tầng TCP. Kích thước TCP segment, MTU hay cách kernel gom gói **không phải framing protocol mà ứng dụng được quyền dựa vào**.

### 5.3. send và sendall khác nhau

Với API Python:

- `socket.send(data)` có thể chỉ nhận/gửi đi **một phần dữ liệu** và trả về **số byte đã được chấp nhận** theo lời gọi, ngay cả khi `data` dài hơn.
- `socket.sendall(data)` cố gắng gửi toàn bộ dữ liệu bằng cách lặp các thao tác cần thiết cho tới khi hoàn tất hoặc gặp lỗi/timeout.

Quan trọng: `sendall` **thành công không chứng minh remote application đã nhận, parse, commit hoặc trả ACK nghiệp vụ**. Nó chỉ bảo đảm theo hợp đồng API rằng thao tác gửi toàn bộ dữ liệu cho transport đã hoàn tất ở phía gọi.

Khi `sendall` phát sinh exception sau khi đã gửi một phần, người gọi có thể **không biết chính xác bao nhiêu byte phía đối tác đã quan sát**. Nếu giao thức có side effect, cần **message ID/idempotency và cơ chế xác nhận**; đừng tự retry toàn bộ yêu cầu mà không xét nguy cơ trùng.

### 5.4. recv có thể trả ít hơn số byte yêu cầu

`conn.recv(4096)` nghĩa là **đọc tối đa 4096 bytes** trong điều kiện blocking/flags tương ứng, không phải “chờ cho đủ 4096 bytes”.

Một lời gọi blocking thường chờ tới khi có dữ liệu hoặc điều kiện kết thúc/lỗi; khi đã có một phần byte, nó có thể trả ít hơn buffer size. Một số tùy chọn như `MSG_WAITALL` có thể thay đổi hành vi theo platform, nhưng vẫn có ngoại lệ cho EOF, signal và lỗi; **tự thiết kế vòng đọc đủ** rõ ràng hơn cho framing cơ bản.

### 5.5. recv trả `b""`: EOF chứ không phải “chưa có dữ liệu”

Với **TCP socket blocking**, khi `recv` trả byte string có độ dài **0** do phía đối tác đã thực hiện **orderly shutdown phía gửi** và toàn bộ byte đang có đã được đọc, đó là dấu hiệu **end-of-stream (EOF)**.

~~~python
chunk = conn.recv(4096)
if chunk == b"":
    # Đầu gửi của peer đã kết thúc theo EOF, không còn bytes ở luồng này.
    pass
~~~

Nếu **chưa có byte** trong một socket nonblocking, API thường báo tình trạng **would block** (ví dụ `BlockingIOError` trong Python), chứ không trả `b""` để thay cho “đợi chút”. Nhầm hai trường hợp có thể tạo vòng lặp busy-spin hoặc làm mất dữ liệu.

### 5.6. Phải tự định nghĩa ranh giới thông điệp

Một số cách **framing** phổ biến:

| Chiến lược | Cách xác định một thông điệp | Cần chú ý |
| --- | --- | --- |
| Fixed size | Mỗi bản ghi chính xác k bytes | Phí cho dữ liệu ngắn; versioning và alignment |
| Delimiter | Dấu `\n` hoặc ký tự kết thúc | Escape/encoding nếu payload có delimiter |
| Length-prefix | Header chứa độ dài payload theo quy định | Giới hạn length để tránh cấp phát quá lớn |
| Self-describing format | Parser biết khi nào một giá trị hoàn chỉnh | Phải xử lý stream/prefix và input không hợp lệ |
| Connection-close | Đọc tới EOF làm dấu hết payload | Không phù hợp nhiều message độc lập trên cùng một kết nối nếu chưa có protocol thêm |

Ví dụ HTTP/1.1 có quy tắc framing riêng cho request/response; HTTP/2 và HTTP/3 sử dụng cơ chế frame/stream phức tạp hơn. Một **TCP stream thuần** không tự tạo message boundary của HTTP, JSON hay protobuf.

### 5.7. Ví dụ giao thức length-prefix

Chọn một protocol đơn giản:

~~~text
+-----------------------+-------------------------------+
| 4 bytes: unsigned N   | N bytes payload (UTF-8 JSON)  |
| Big-endian            | N <= MAX_MESSAGE              |
+-----------------------+-------------------------------+
~~~

Các quy tắc:

1. Đọc **đúng 4 bytes header**.
2. Giải mã số nguyên 32-bit **network byte order (big-endian)**.
3. Kiểm tra `N` không vượt giới hạn cho phép.
4. Đọc **đúng N bytes**; nếu EOF sớm, báo **thông điệp bị cắt**.
5. Parse UTF-8/JSON và **validate schema**.
6. Xử lý nghiệp vụ rồi gửi response theo format đã định.

Khi nào một message hoàn chỉnh được xác định là **trách nhiệm của protocol ứng dụng**, không phải một giả định về kích thước kết quả `recv`.

### 5.8. Unicode: số ký tự không bằng số bytes

Một chuỗi UTF-8 có thể chứa ký tự được biểu diễn bằng nhiều bytes:

~~~python
message = "Xin chào"
encoded = message.encode("utf-8")

print(len(message))  # Số code points trong chuỗi Python.
print(len(encoded))  # Số bytes UTF-8, có thể lớn hơn.
~~~

Nếu header ghi **byte length**, phải dùng `len(encoded)`, không dùng số ký tự trong string. Phía nhận phải **đọc đủ bytes trước khi decode**; một lần `recv` có thể cắt giữa chuỗi bytes biểu diễn một ký tự UTF-8, nên decode riêng từng chunk tùy tiện có thể lỗi.

### 5.9. Network byte order

Trong các protocol nhị phân, các bên phải thống nhất cách sắp xếp byte của số nhiều byte. Thực hành phổ biến là **network byte order = big-endian** cho những trường đã được đặc tả theo cách đó.

~~~python
import struct

length = 1024
header = struct.pack("!I", length)
assert header == b"\x00\x00\x04\x00"
assert struct.unpack("!I", header)[0] == 1024
~~~

Dấu `!` ở `struct` quy định network byte order, còn `I` là unsigned 32-bit integer theo format này. Không dựa vào endianness của CPU để gửi các trường protocol tùy ý; luôn dùng **định dạng được hai bên thống nhất**.

### 5.10. Stream framing không thay bảo mật và xác thực

Một header length hợp lệ chỉ cho biết **bao nhiêu byte phải đọc**, không có nghĩa payload tin cậy. Client độc hại có thể khai N cực lớn, gửi chậm hoặc đưa JSON sâu bất thường. Vì vậy cần:

- **Giới hạn kích thước thông điệp** và số kết nối.
- **Timeout/deadline** cho cả quá trình đọc, không chỉ từng lần `recv`.
- **Validation** kiểu, range và schema sau parse.
- **Giới hạn bộ nhớ** và số tác vụ xử lý đồng thời.
- **Authentication/authorization** nếu endpoint vượt ranh giới tin cậy.

Framing là điều kiện cần để đọc đúng TCP stream, **không phải hàng rào an toàn đầy đủ**.

## 6. Thực hành Python: TCP echo giữa hai tiến trình

### 6.1. Mục tiêu và phạm vi an toàn

Một **echo server** nhận bytes từ client rồi gửi trả chính những bytes ấy. Đây là ví dụ tốt để thấy khác biệt giữa **giao thức vận chuyển** và **giao thức ứng dụng**, nhưng không nên hiểu echo server là một dịch vụ production.

Để tránh vô tình công bố một dịch vụ chưa bảo vệ ra mạng công cộng, các ví dụ bên dưới **chỉ bind tới `127.0.0.1`**. Client và server phải chạy trên **cùng một máy hoặc cùng ngữ cảnh loopback**, không phải hai máy vật lý khác nhau. Nếu chạy trong container riêng, `127.0.0.1` thông thường chỉ loopback của **network namespace container đó**, không tự kết nối tới host hoặc container khác.

Mục tiêu thực hành: lưu đoạn server vào `echo_server.py`, đoạn client vào `echo_client.py` **trong môi trường học tập nếu muốn chạy**, rồi khởi động từng chương trình trong một terminal khác nhau. Đây là **hướng dẫn đọc mã**, không phải yêu cầu tạo tệp khác trong repository/module.

### 6.2. Server một client: echo raw byte stream

~~~python
# echo_server.py — minh họa TCP loopback, phục vụ một client rồi thoát.
import socket

HOST = "127.0.0.1"
PORT = 9010  # Cổng ví dụ; cần tự chọn cổng rảnh khi chạy.


def serve_one_client() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((HOST, PORT))
        listener.listen(1)
        listener.settimeout(30.0)  # Giới hạn chờ client trong ví dụ.
        print(f"Listening on {HOST}:{PORT}")

        conn, address = listener.accept()
        with conn:
            conn.settimeout(10.0)
            print("Accepted peer:", address)

            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    # Peer đã đóng chiều gửi theo kiểu orderly shutdown.
                    break
                conn.sendall(chunk)

        print("Client connection closed")


if __name__ == "__main__":
    serve_one_client()
~~~

Trình tự quan trọng:

- `listener` được tạo, `bind`, rồi `listen`.
- `listener.accept()` nhận **một kết nối riêng**, trả về `conn` và peer address.
- `conn.recv(4096)` có thể nhận bất kỳ chunk có độ dài hợp lệ **tối đa 4096 bytes**.
- `conn.sendall(chunk)` gửi lại toàn bộ chunk **theo hợp đồng API phía gửi**.
- Khi `recv` trả `b""`, vòng lặp dừng và context manager đóng connected socket.

Ví dụ dừng sau **một client**, không phải server đa người dùng. Nó cũng không nhận diện ranh giới message; nó **echo từng chunk byte** theo cách được kernel cung cấp.

### 6.3. Client: gửi dữ liệu rồi half-close

~~~python
# echo_client.py — minh họa client kết nối tới echo_server.py.
import socket

HOST = "127.0.0.1"
PORT = 9010


def run_client() -> bytes:
    payload = "Xin chào từ client 👋".encode("utf-8")
    echoed = bytearray()

    with socket.create_connection((HOST, PORT), timeout=5.0) as sock:
        sock.settimeout(10.0)
        sock.sendall(payload)

        # Thông báo: client sẽ không gửi thêm bytes trên chiều này.
        sock.shutdown(socket.SHUT_WR)

        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            echoed.extend(chunk)

    result = bytes(echoed)
    assert result == payload, "Echo không đúng dữ liệu ban đầu"
    return result


if __name__ == "__main__":
    print(run_client().decode("utf-8"))
~~~

`shutdown(socket.SHUT_WR)` tạo một **half-close phía gửi** theo mô hình TCP: client tuyên bố **sẽ không gửi thêm bytes**, nhưng vẫn có thể tiếp tục **nhận dữ liệu** trên chiều còn lại. Server thấy EOF trên chiều nhận sau khi đã đọc hết bytes; nó đóng kết nối và client cuối cùng cũng thấy EOF.

Nếu bỏ `shutdown(SHUT_WR)` mà vẫn chờ đọc cho đến EOF, có thể xuất hiện **deadlock giao thức**:

- Client chờ server đóng.
- Server chờ client gửi thêm hoặc báo EOF.

Đây là ví dụ tại sao ứng dụng phải xác định **điều kiện kết thúc thông điệp/kết nối**, không chỉ gọi `sendall`.

### 6.4. Hai terminal và thứ tự khởi động

~~~sh
# Terminal A:
python echo_server.py

# Terminal B, khi server đã listening:
python echo_client.py
~~~

Nếu terminal B chạy trước, `connect` có thể báo **connection refused** hoặc lỗi liên quan do chưa có server lắng nghe. Nếu port 9010 đã được process khác dùng, `bind` có thể thất bại. Trên Windows, tên executable có thể là `py` hoặc `python` tùy cách cài đặt.

**Không dựa vào may mắn về thời điểm khởi động** trong kiểm thử tự động. Cách tốt hơn là server bind port 0, **giữ listener còn mở**, thông báo port thực tới client qua một kênh điều phối riêng, và dùng readiness synchronization có kiểm soát.

### 6.5. Vì sao ví dụ dùng bytearray?

Trong Python, `bytes` là immutable. Nếu nhận nhiều chunk rồi lặp:

~~~python
result = b""
while True:
    chunk = sock.recv(4096)
    if not chunk:
        break
    result += chunk
~~~

thì phép nối có thể tạo đối tượng `bytes` mới và **sao chép dữ liệu đã tích lũy nhiều lần**. Với n chunk có tổng N bytes và các chunk nhỏ đều nhau, cách nối lặp có thể dẫn tới tổng số byte được copy gần bậc \(O(N^2)\) trong mô hình chunk kích thước hằng.

`bytearray.extend(chunk)` thường có **chi phí khấu hao tốt hơn** cho buffer động. Nhưng trong một server production, **không nên tích lũy dữ liệu vô hạn** từ client; cần giới hạn message/frame, streaming xử lý hoặc backpressure.

### 6.6. Timeout không biến mọi lỗi thành dữ liệu rỗng

Nếu `recv` quá thời gian chờ do `settimeout`, Python ném exception timeout thích hợp; nếu peer reset kết nối, có thể nhận `ConnectionResetError`; nếu `connect` thất bại, có thể là `ConnectionRefusedError` hoặc `OSError` khác.

Không nên viết:

~~~python
# MẪU SAI — không phân biệt lỗi/timeout với EOF.
try:
    data = sock.recv(4096)
except OSError:
    data = b""
~~~

Vì biến tất cả lỗi thành `b""` sẽ khiến ứng dụng **nhầm lỗi kết nối thành kết thúc sạch**. Thay vào đó cần quy định trạng thái **thành công, EOF, timeout, reset và malformed message** riêng biệt trong hợp đồng.

### 6.7. Dữ liệu raw echo khác một request–response protocol

Một echo server raw có thể trả lại bytes ngay khi nhận được chunk; nó **không biết** có bao nhiêu request hay một request có ý nghĩa gì. Nếu client gửi hai dòng, server không tự hiểu đó là hai yêu cầu; nếu client gửi một ảnh 10 MB, server không tự xác minh đó là ảnh hợp lệ.

Để lập trình giữa hai process cho bài toán thật, cần một **protocol framing** và **schema**. Phần tiếp theo cung cấp một ví dụ cụ thể có length-prefix và message validation.

## 7. Thực hành Python: request–response có framing rõ ràng

### 7.1. Định nghĩa giao thức nhỏ

Chọn **giao thức minh họa nội máy**:

~~~text
Transport: TCP trên 127.0.0.1:9011
Request:  4-byte big-endian length N + N-byte UTF-8 JSON
Response: 4-byte big-endian length M + M-byte UTF-8 JSON
Limit:    mỗi payload <= 1 MiB
Schema:   {"op":"multiply","a":int,"b":int}
Result:   {"ok":true,"value":int}
Error:    {"ok":false,"error":"..."}
Session:  đúng một request và một response trên mỗi TCP connection
~~~

Việc giới hạn **một request/connection** làm vòng đời demo đơn giản. Một protocol hỗ trợ nhiều request trên cùng kết nối cần thêm vòng lặp, xử lý EOF giữa các message, quy tắc thứ tự response và có thể **request ID** nếu muốn multiplexing.

### 7.2. Hàm đọc đủ số bytes

~~~python
import socket


def recv_exact(sock: socket.socket, size: int) -> bytes:
    if size < 0:
        raise ValueError("size phải không âm")

    parts: list[bytes] = []
    remaining = size

    while remaining > 0:
        part = sock.recv(remaining)
        if not part:
            raise ConnectionError("Peer đã EOF trước khi đủ bytes")
        parts.append(part)
        remaining -= len(part)

    return b"".join(parts)
~~~

Hàm này không dựa vào ranh giới của `send`. Nó lặp `recv` cho tới khi nhận đúng số bytes đã được xác định. Nếu chưa nhận đủ mà peer đóng chiều gửi, nó báo **truncated frame**, thay vì trả một payload thiếu và cố parse.

Một hệ thống production còn cần **tổng deadline cho toàn message**, bởi timeout reset theo từng lần đọc có thể bị người gửi cố tình gửi một byte rất chậm để giữ kết nối sống lâu (*slow sender*).

### 7.3. Encode/decode length-prefix

~~~python
import struct

MAX_FRAME = 1_048_576  # 1 MiB payload.


def send_frame(sock, payload: bytes) -> None:
    if len(payload) > MAX_FRAME:
        raise ValueError("Payload vượt giới hạn")
    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def recv_frame(sock) -> bytes:
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_FRAME:
        raise ValueError("Frame quá lớn")
    return recv_exact(sock, length)
~~~

**Kiểm tra length trước khi đọc payload** để không bị một header độc hại yêu cầu cấp phát vô hạn. Giới hạn 1 MiB là **lựa chọn minh họa**, không có một độ dài chung đúng cho mọi ứng dụng. Với mạng công cộng, còn cần kiểm soát số connection, băng thông, thời gian chờ và memory budget.

### 7.4. Server minh họa đầy đủ trong một tệp

Mã sau **tự chứa**, có cả framing helpers và logic server/client; đọc như nội dung của một file `framed_demo.py` nếu muốn thực hành ngoài repository. Có thể mở hai terminal, chạy `server` trước rồi `client` sau.

~~~python
# framed_demo.py — TCP request/response; chỉ dùng localhost.
import json
import socket
import struct
import sys

HOST = "127.0.0.1"
PORT = 9011
MAX_FRAME = 1_048_576


def recv_exact(sock: socket.socket, n: int) -> bytes:
    if n < 0:
        raise ValueError("Kích thước âm")
    chunks = []
    while n > 0:
        chunk = sock.recv(n)
        if not chunk:
            raise ConnectionError("EOF giữa frame")
        chunks.append(chunk)
        n -= len(chunk)
    return b"".join(chunks)


def send_frame(sock: socket.socket, payload: bytes) -> None:
    if len(payload) > MAX_FRAME:
        raise ValueError("Frame vượt 1 MiB")
    sock.sendall(struct.pack("!I", len(payload)) + payload)


def recv_frame(sock: socket.socket) -> bytes:
    size = struct.unpack("!I", recv_exact(sock, 4))[0]
    if size > MAX_FRAME:
        raise ValueError("Frame vượt 1 MiB")
    return recv_exact(sock, size)


def encode_json(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def process_request(payload: bytes) -> dict:
    try:
        obj = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeError):
        return {"ok": False, "error": "JSON/UTF-8 không hợp lệ"}

    if not isinstance(obj, dict) or obj.get("op") != "multiply":
        return {"ok": False, "error": "Lệnh không được hỗ trợ"}

    a, b = obj.get("a"), obj.get("b")
    # bool là subclass của int trong Python; loại trừ rõ.
    if type(a) is not int or type(b) is not int:
        return {"ok": False, "error": "a và b phải là số nguyên"}

    if not (-1_000_000 <= a <= 1_000_000 and
            -1_000_000 <= b <= 1_000_000):
        return {"ok": False, "error": "Giá trị vượt giới hạn"}

    return {"ok": True, "value": a * b}


def run_server() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((HOST, PORT))
        listener.listen(1)
        listener.settimeout(30.0)
        print(f"Ready on {HOST}:{PORT}")

        conn, peer = listener.accept()
        with conn:
            conn.settimeout(5.0)
            request = recv_frame(conn)
            response = process_request(request)
            send_frame(conn, encode_json(response))
        print("Served one request from", peer)


def run_client() -> None:
    request = {"op": "multiply", "a": 6, "b": 7}
    with socket.create_connection((HOST, PORT), timeout=5.0) as conn:
        conn.settimeout(5.0)
        send_frame(conn, encode_json(request))
        response = json.loads(recv_frame(conn).decode("utf-8"))

    assert response == {"ok": True, "value": 42}
    print("Response:", response)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("server", "client"):
        raise SystemExit("Usage: python framed_demo.py server|client")

    if sys.argv[1] == "server":
        run_server()
    else:
        run_client()
~~~

Thử nghiệm **trong hai terminal của cùng môi trường localhost**:

~~~sh
# Terminal A:
python framed_demo.py server

# Terminal B:
python framed_demo.py client
~~~

Kết quả kỳ vọng ở terminal B:

~~~text
Response: {'ok': True, 'value': 42}
~~~

Đây chỉ là **kết quả kỳ vọng khi chạy thành công**, không phải log đã được thu thập trong lúc viết bài. Nếu port đang được sử dụng, server không chạy hoặc firewall/runtime đặc thù can thiệp, phải xử lý lỗi tương ứng.

### 7.5. Tại sao code này tốt hơn `recv(1024)` một lần?

Hai khác biệt quan trọng:

1. **Framing:** server biết phải đọc đúng **bốn bytes header** rồi đúng **N bytes payload**, bất kể số chunk mà TCP cung cấp.
2. **Validation:** server kiểm tra định dạng JSON, thao tác và kiểu/range của số; không tin rằng kết nối TCP thành công nghĩa là dữ liệu hợp lệ.

Nhưng bản demo vẫn chưa là một server production: nó **chỉ accept một client**, chưa có TLS/authentication, chưa giới hạn tổng thời gian một slow client, chưa có logging/tracing, request IDs, cancellation, chống abuse toàn diện hoặc concurrency nhiều client.

### 7.6. Vì sao không dùng `json.loads(sock.recv(4096))`?

Một `recv(4096)` có thể trả **một phần JSON**, **nhiều JSON nối nhau**, hoặc một chunk kết thúc giữa UTF-8 code point. Nếu `json.loads` gặp dữ liệu bị cắt, nó báo lỗi parse, nhưng lỗi không nhất thiết do client gửi JSON sai: có thể đơn giản là **stream chưa đọc đủ**.

Do đó thứ tự đúng là **thu đủ một frame theo protocol → decode UTF-8 → parse JSON → validate → xử lý**. Không thể dùng `recv` như một API “nhận một đối tượng JSON” nếu chưa có framing.

### 7.7. Một response thành công phải được định nghĩa ở tầng nào?

Ngay cả khi server gửi `{"ok":true}`, cần xác định **ok nghĩa là gì**:

- Chỉ đã nhận bytes?
- Đã parse và validate?
- Đã xếp hàng công việc để xử lý sau?
- Đã hoàn tất tính toán trong RAM?
- Đã commit kết quả bền vào DB?

Đối với phép nhân đơn giản ở ví dụ, `ok` là tính xong một kết quả deterministic. Với thanh toán/đơn hàng, nếu server gửi `ok` trước khi dữ liệu bền rồi crash, client có thể tin một công việc hoàn tất dù thực tế chưa được lưu. **Transport ACK của TCP không thay thế application ACK/commit protocol.**

### 7.8. Một frame có thể có checksum không?

TCP có checksum và cơ chế phát hiện lỗi trong transport, nhưng một ứng dụng đôi khi vẫn cần **checksum/hash** để kiểm tra dữ liệu trên hành trình lưu trữ/truyền qua nhiều tầng. Nếu dữ liệu có yếu tố bảo mật, **checksum không có khóa** không chứng minh danh tính đối tác và không chống sửa đổi có chủ đích.

Để bảo vệ dữ liệu khỏi nghe lén/sửa đổi trên đường truyền, cần **TLS hoặc protocol bảo mật được thiết kế đúng**, cùng xác minh identity và quản lý khóa. Không tự chế “mã hóa” bằng cách thêm một hash thường vào JSON.

## 8. UDP: gửi datagram không cần một kết nối TCP

### 8.1. UDP không phải “TCP nhanh hơn mà bỏ phần kết nối”

**UDP (User Datagram Protocol)** là giao thức transport dạng **datagram**. Một socket UDP thường gửi **mỗi datagram** tới một địa chỉ đích và nhận **một datagram** kèm địa chỉ người gửi; nó không cung cấp sẵn:

- TCP-style connection establishment/handshake.
- Bảo đảm delivery hoặc retransmission theo cách TCP cung cấp.
- Bảo đảm datagram tới **theo đúng thứ tự** đã gửi.
- Bảo đảm không có datagram trùng.
- Flow control/congestion control tổng quát giống TCP ở tầng UDP.

UDP có thể phù hợp với những protocol mà **mỗi thông điệp độc lập**, có yêu cầu latency/chính sách truyền lại riêng, hoặc đã xây dựng cơ chế bảo đảm ở tầng trên. **QUIC** là ví dụ protocol chạy trên UDP nhưng tự bổ sung handshake bảo mật, reliability, flow/congestion control và multiplexed streams; không nên suy rằng ứng dụng trên UDP tất yếu kém tin cậy.

### 8.2. Datagram có ranh giới do transport cung cấp

Với UDP, một `sendto` thường tạo **một datagram**, và một `recvfrom` nhận dữ liệu thuộc **một datagram**. Khác TCP, ứng dụng nhận biết ranh giới datagram.

~~~text
Sender:
    sendto("ONE")
    sendto("TWO")

Receiver:
    recvfrom(...) -> Một datagram, có thể "ONE" hoặc "TWO".
    recvfrom(...) -> Datagram còn lại nếu nó tới và không bị bỏ.
~~~

**Không có cam kết** cả hai datagram đều đến, hay thứ tự luôn ONE rồi TWO. Nếu buffer nhận **nhỏ hơn datagram**, hệ điều hành/API có thể **cắt bớt phần còn lại** hoặc báo cờ truncation tùy nền tảng. Ứng dụng không thể tự ghép lại bytes bị cắt như TCP stream.

### 8.3. UDP server tối giản trên localhost

~~~python
# udp_server.py — một datagram, một phản hồi.
import socket

HOST = "127.0.0.1"
PORT = 9012


def run_server() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        sock.settimeout(30.0)
        payload, peer = sock.recvfrom(2048)
        print("Received from", peer, "payload:", payload)
        sock.sendto(b"ack:" + payload, peer)


if __name__ == "__main__":
    run_server()
~~~

`bind` xác định địa chỉ local UDP nhận datagram. **Không gọi `listen` hay `accept`** vì UDP không có TCP accept queue. `recvfrom` trả **payload của một datagram** và địa chỉ peer để server có thể dùng `sendto` phản hồi.

### 8.4. UDP client tối giản

~~~python
# udp_client.py — chạy khi udp_server.py đang chờ.
import socket

HOST = "127.0.0.1"
PORT = 9012


def run_client() -> bytes:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(5.0)
        sock.sendto(b"ping", (HOST, PORT))
        response, peer = sock.recvfrom(2048)
        assert peer[0] == HOST
        return response


if __name__ == "__main__":
    print(run_client())  # Kỳ vọng b"ack:ping" nếu server đã xử lý.
~~~

Đây vẫn chỉ là ví dụ, **không có xác thực**. Kết quả có thể timeout nếu datagram không tới hoặc server chưa lắng nghe. Trên UDP, `sendto` thành công **không xác nhận peer đã nhận**; ngay cả `ack:ping` cũng chỉ là ACK do ứng dụng server tự định nghĩa cho một thông điệp.

### 8.5. UDP recv có thể trả payload rỗng hợp lệ

Một datagram UDP **có thể có độ dài payload 0**. Vì vậy `recvfrom` trả `b""` không có ý nghĩa **TCP EOF**. Không viết cùng một điều kiện `if not data: break` để dừng cả TCP stream và UDP datagram mà không xét protocol.

| Tình huống | TCP `recv` | UDP `recvfrom` |
| --- | --- | --- |
| Nhận bytes | Một phần bất kỳ của stream | Một datagram (có thể bị truncate nếu buffer nhỏ) |
| Nhận `b""` | Thường là EOF trên chiều đọc khi orderly shutdown | Có thể là datagram rỗng hợp lệ |
| Không có dữ liệu sẵn có, nonblocking | Would-block | Would-block |
| Nhiều lần `send` | Có thể được gom/chia tại `recv` | Datagrams có ranh giới riêng |
| Mất gói | TCP có cơ chế retransmission và báo lỗi nếu thất bại | UDP không tự retransmit theo giao thức |
| Thứ tự | Stream bytes theo thứ tự | Không bảo đảm thứ tự datagram |

### 8.6. Gọi `connect` trên UDP có nghĩa gì?

Một UDP socket **có thể** gọi `connect` với địa chỉ peer. Trong API phổ biến, thao tác này đặt **địa chỉ mặc định cho send/recv** và thường giới hạn/kiểm tra nguồn nhận theo contract nền tảng; nó **không thực hiện TCP three-way handshake**, không tạo TCP stream và không bảo đảm peer đang hoạt động.

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.connect(("127.0.0.1", 9012))
    sock.send(b"hello")  # Gửi datagram tới peer mặc định.
~~~

Đây là ví dụ nhấn mạnh **tên API giống nhau nhưng ngữ nghĩa transport khác nhau**. Không dùng `udp.connect()` thành công như bằng chứng server đã accept kết nối.

### 8.7. Kích thước datagram và fragmentation

IP có **MTU (Maximum Transmission Unit)** và các quy tắc phân mảnh/Path MTU Discovery. Một UDP payload rất lớn có thể:

- Không thể gửi theo giới hạn API/protocol.
- Bị phân mảnh ở tầng IP trong điều kiện cho phép.
- Bị rơi nếu fragment mất hoặc path không cho phép kiểu phân mảnh đó.
- Gây chi phí/độ trễ cao hơn nếu ứng dụng phải tự tách rồi ghép.

Đối với IPv4, độ dài UDP payload tối đa theo mô hình header chuẩn thường được nêu khoảng **65.507 bytes** (65.535 − 20-byte IPv4 header − 8-byte UDP header), nhưng **kích thước tối đa có thể gửi/nhận thực tế thấp hơn** do IP options, IPv6 và các ràng buộc hệ thống.

Ứng dụng qua Internet thường chọn **datagram nhỏ hơn PMTU phù hợp** hoặc có cơ chế packetization/reassembly riêng; không suy “UDP hỗ trợ 65 KB” nghĩa một datagram 65 KB sẽ tới nguyên vẹn trên mọi mạng.

### 8.8. UDP phù hợp ứng dụng nào?

Những ứng dụng có thể dùng UDP hoặc protocol chạy trên UDP:

- Truy vấn DNS cổ điển, với quy tắc response, retry, TCP fallback/EDNS tùy trường hợp.
- Game/voice/video thời gian thực, nơi một số cập nhật cũ **không còn hữu ích** nếu được giao quá muộn.
- Telemetry hoặc discovery trong mạng nội bộ với điều kiện/phép đo phù hợp.
- QUIC/HTTP/3, nơi cơ chế bảo đảm và bảo mật nằm **trong QUIC**, không phải UDP tự cung cấp.

Chọn UDP chỉ vì “nhanh hơn TCP” là cách lập luận thiếu cơ sở. Cần hiểu **ứng dụng có cần reliability, ordering, congestion control và security** hay không, và chúng sẽ được thực hiện ở tầng nào.

## 9. Giao tiếp trên cùng một máy: Unix domain socket, socketpair và pipe

### 9.1. AF_UNIX là giao tiếp socket nội hệ thống

**Unix domain sockets** cho phép tiến trình trong cùng hệ thống giao tiếp qua các endpoint không dùng định tuyến IP thông thường. Trên một số hệ thống, chúng có thể dùng pathname trong filesystem và các quyền truy cập liên quan.

~~~text
Process A ── AF_UNIX socket ── kernel ── AF_UNIX socket ── Process B
                    (không cần IP/port TCP)
~~~

Lợi ích thường gặp: endpoint thuận tiện trong nội máy, có khả năng giảm overhead của network stack trong một số trường hợp, và trên những nền tảng hỗ trợ có thể lấy **peer credentials** hoặc **truyền file descriptor**.

Không khẳng định Unix domain socket **luôn nhanh hơn TCP loopback** trong mọi workload; hiệu năng phụ thuộc size, số message, cơ chế copy, kernel và cách benchmark.

### 9.2. Pathname socket cần dọn đúng cách

Với Unix domain socket có địa chỉ pathname, `bind` thường tạo một **socket file entry** trong filesystem. Khi process đóng listening socket, **pathname có thể vẫn tồn tại**, tùy hệ thống/hoạt động, khiến lần bind tiếp theo gặp lỗi nếu không dọn.

Không nên gọi `unlink` **bất kỳ đường dẫn có sẵn** chỉ vì tên giống socket cần dùng: có thể xóa nhầm tài nguyên của tiến trình khác hoặc mở một race bảo mật. Nên:

- Dùng thư mục được kiểm soát quyền truy cập.
- Chọn tên socket có owner và vòng đời rõ.
- Trước khi dọn, kiểm tra **đúng loại đối tượng và quyền sở hữu** theo cơ chế an toàn phù hợp.
- Dùng supervisor hoặc lifecycle cleanup rõ ràng.

Trên Linux còn có **abstract namespace Unix sockets** không tạo filesystem pathname; đây là mở rộng riêng Linux, không phải đặc điểm chung của AF_UNIX trên mọi OS.

### 9.3. socketpair: hai socket kết nối sẵn

Trên các nền tảng hỗ trợ, `socket.socketpair()` tạo **một cặp socket đã kết nối**, thích hợp trao đổi giữa các thành phần của cùng chương trình hoặc các process sau `fork`/chuyển handle. Người học không cần DNS, IP hay port để hình dung hai đầu kênh.

~~~python
import socket

left, right = socket.socketpair()
try:
    left.sendall(b"A")
    assert right.recv(1) == b"A"

    right.sendall(b"B")
    assert left.recv(1) == b"B"
finally:
    left.close()
    right.close()
~~~

Ví dụ này chạy **hai endpoint trong cùng một tiến trình** để giải thích giao diện. Khi đưa mỗi endpoint sang **process khác**, cần cơ chế kế thừa/chuyển handle thích hợp theo OS. Trên POSIX, `socketpair(AF_UNIX, SOCK_STREAM)` thường dùng với `fork`; trên Windows, các chi tiết hỗ trợ `socketpair` và address family có thể khác theo Python/OS.

### 9.4. Hai tiến trình thực sự với fork và socketpair (POSIX)

Ví dụ chỉ dành cho môi trường POSIX có `os.fork`. Nó tạo **một tiến trình con** và dùng mỗi đầu socket ở một bên. Đây là mã học tập, không chạy trong môi trường nhiều threads đang có sẵn nếu chưa hiểu quy tắc an toàn của `fork`.

~~~python
import os
import socket


def demo_parent_child() -> None:
    parent_sock, child_sock = socket.socketpair(
        socket.AF_UNIX, socket.SOCK_STREAM
    )
    pid = os.fork()

    if pid == 0:
        # Child chỉ giữ đầu child.
        parent_sock.close()
        exit_status = 1
        try:
            data = child_sock.recv(1)
            if data == b"A":
                child_sock.sendall(b"B")
                exit_status = 0
        finally:
            child_sock.close()
        os._exit(exit_status)

    # Parent chỉ giữ đầu parent.
    child_sock.close()
    try:
        parent_sock.sendall(b"A")
        assert parent_sock.recv(1) == b"B"
    finally:
        parent_sock.close()

    _, status = os.waitpid(pid, 0)
    assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0


if __name__ == "__main__":
    demo_parent_child()
~~~

Trong ví dụ, mỗi bên chỉ gửi/nhận **một byte**, nên `recv(1)` trả một byte khi thành công, hoặc EOF/lỗi. Với payload dài, phải dùng **vòng đọc đủ và framing** giống TCP stream.

`os.waitpid` giúp parent **thu trạng thái child**, tránh để child đã kết thúc ở trạng thái zombie trên POSIX. `os._exit` ở child được dùng có chủ đích trong ví dụ fork cấp thấp, bỏ qua cleanup runtime thông thường của Python; không coi nó là phương pháp kết thúc ứng dụng Python thông thường.

**Giới hạn:** nếu child crash hoặc parent gặp exception trước `waitpid`, đoạn ví dụ không cung cấp một supervisor phục hồi đầy đủ. Nó minh họa **giao tiếp qua socketpair** và **quan hệ cha/con**, không phải mẫu quản lý worker production.

### 9.5. Pipe và socket khác nhau ở đâu?

Một pipe thông thường trong POSIX cung cấp một **byte stream một chiều**: một đầu đọc, một đầu ghi. Socket stream thường hỗ trợ **giao tiếp hai chiều**, với API transport phong phú hơn. Có thể dùng **hai pipe** nếu muốn mô phỏng hai chiều.

~~~text
Một pipe:
Process A [write end] ─── bytes ───> [read end] Process B

Socketpair stream:
Process A [socket A] <── bytes ──> [socket B] Process B
~~~

Ở Linux/POSIX còn có các quy tắc như **atomic write ở kích thước nhỏ tới pipe** (`PIPE_BUF` trong điều kiện áp dụng), nhưng không được suy tính chất đó sang **mọi socket stream** hoặc mọi kích thước ghi. Pipe cũng không giải quyết tự động framing các bản ghi dài hơn hoặc có nhiều writer tranh ghi.

### 9.6. Shared memory đối lập với socket

**Shared memory** cho phép các process cùng nhìn một vùng nhớ theo quy tắc mapping, có thể giảm chi phí **serialize/copy** khi truyền dữ liệu lớn. Nhưng:

- Phải thiết kế layout dữ liệu và lifetime.
- Phải **đồng bộ truy cập** bằng mutex/semaphore/atomic phù hợp.
- Phải xử lý trường hợp một process chết giữa cập nhật.
- Không có framing và retry như một message protocol chỉ từ việc chia sẻ địa chỉ.

Socket gửi byte theo một **giao thức rõ**, giúp tách không gian địa chỉ; shared memory cho phép truy cập trực tiếp nhưng **mở thêm nhiều giả định đồng thời và quyền sở hữu**. Lựa chọn dựa vào độ lớn dữ liệu, số tác vụ, độ trễ, mức tin cậy và an toàn.

### 9.7. Descriptor passing trên Unix domain sockets

Trên những hệ POSIX phù hợp, Unix domain sockets hỗ trợ gửi **ancillary data** để chuyển file descriptors giữa process, ví dụ dùng `SCM_RIGHTS`. Kernel tạo một descriptor hợp lệ trong process nhận trỏ tới đối tượng kernel thích hợp.

Đây là **truyền quyền truy cập tới tài nguyên kernel**, không phải serialize một số FD rồi gửi như bytes thường: số FD `5` ở process A không tự có nghĩa FD `5` ở process B là cùng file/socket.

Descriptor passing hữu ích khi supervisor mở listening socket rồi chuyển cho worker hoặc khi cần giao quyền truy cập file theo cơ chế kiểm soát. Nhưng phải kiểm tra **quyền, số lượng descriptors, lifetime và cleanup**; nó không phải tính năng có sẵn của TCP Internet socket.

### 9.8. Chọn IPC nào cho hai chương trình trên cùng máy?

| Tình huống | Lựa chọn đáng cân nhắc | Tại sao |
| --- | --- | --- |
| Parent–child truyền byte đơn giản một chiều | Pipe | Dễ tạo và kết hợp với stdout/stdin |
| Hai process cần hỏi–đáp trong cùng máy | AF_UNIX stream hoặc TCP loopback | Tạo interface client–server, protocol rõ |
| Muốn giữ kiến trúc dùng được cả cùng máy và khác máy | TCP/IP với địa chỉ cấu hình | Có cơ chế định tuyến qua mạng |
| Data path lớn và yêu cầu ít copy | Shared memory cùng đồng bộ | Giảm copy nhưng tăng độ phức tạp |
| Nhiều producer/consumer cần retry lưu bền | Message queue/broker | Tách thời gian sống, có cơ chế lưu/ack theo hệ thống |
| Truyền handle tài nguyên đang mở trên Unix-like | Unix domain socket + descriptor passing | Chuyển handle hợp lệ thay vì mở lại |

Không cần dùng TCP cho mọi giao tiếp giữa hai process. Nếu có queue bền để đảm bảo job được xử lý lại sau crash, gửi một message qua raw socket **chưa thay thế được** các bảo đảm delivery/retention của queue.

## 10. Blocking, nonblocking và phục vụ nhiều kết nối

### 10.1. Blocking socket: đơn giản nhưng có thể làm cả luồng chờ

Mặc định trong nhiều API, socket được dùng ở chế độ **blocking**. Các lời gọi có thể chờ tới khi thao tác hoàn thành, có dữ liệu hoặc xuất hiện lỗi/timeout:

~~~text
Server thread:
  accept() ───── đợi client kết nối ───> kết nối mới
  recv() ─────── đợi bytes ────────────> có dữ liệu/EOF/lỗi
  sendall() ──── có thể đợi chỗ trống ─> đã gửi hết theo API/lỗi
~~~

Điều này giúp code một client dễ đọc. Nhưng nếu server phục vụ client A trên **một thread** và A gửi rất chậm, server có thể không quay lại `accept` để xử lý client B, dù B đã kết nối trong accept queue.

**Blocking không có nghĩa hệ điều hành đứng yên**: OS có thể lên lịch thread/process khác trên CPU. Vấn đề là **luồng ứng dụng gọi socket đang chờ**, nên ứng dụng phải chọn cách quản lý nhiều kết nối.

### 10.2. Mô hình một thread hoặc process mỗi connection

Một cách đơn giản:

~~~text
Listening thread
   |
   +--> accept client A --> worker A
   |
   +--> accept client B --> worker B
   |
   +--> accept client C --> worker C
~~~

Ưu điểm: logic mỗi connection có thể viết theo blocking I/O tuần tự. Nhược điểm: nhiều threads/processes tạo chi phí **stack, scheduling, context switching, locks và giới hạn tài nguyên**.

Không nên tạo một thread mới cho mỗi client **không giới hạn**: client độc hại hoặc đột biến tải có thể khiến server hết RAM/FD. Dùng **bounded worker pool**, connection quotas, timeouts và cơ chế hạn chế nhận việc khi quá tải.

### 10.3. Nonblocking socket

Ở chế độ nonblocking, `recv`/`send` không chờ vô hạn tới khi có dữ liệu/chỗ trống. Nếu chưa thể thực hiện thao tác, API có thể báo **would-block**. Trên nền tảng hỗ trợ `socketpair`, có thể quan sát điều đó bằng một cặp socket chưa được gửi byte nào:

~~~python
import socket

left, right = socket.socketpair()
try:
    left.setblocking(False)
    try:
        left.recv(1024)  # Peer chưa gửi, socket vẫn đang mở.
    except BlockingIOError:
        print("Chưa có dữ liệu, sẽ chờ readiness")
    else:
        raise AssertionError("Ví dụ kỳ vọng would-block")
finally:
    left.close()
    right.close()
~~~

Đoạn mã trên mô tả would-block khi **kết nối đã tồn tại nhưng chưa có byte nào sẵn để đọc**. Trong chương trình thật phải phân biệt **`EAGAIN`/`EWOULDBLOCK`** với lỗi khác như not connected, connection reset hoặc bad descriptor; không nên bắt mọi `OSError` rồi coi đó là “chưa có dữ liệu”.

Điều quan trọng: nonblocking **không tự biến một thao tác thành async task**. Chương trình phải biết **khi nào socket sẵn sàng** để thử lại và quản lý trạng thái gửi/nhận chưa hoàn tất.

### 10.4. Tránh busy polling

Mẫu sai:

~~~python
# Pseudocode không nên dùng cho event loop:
while True:
    try:
        chunk = sock.recv(4096)
    except BlockingIOError:
        continue  # Quay vòng liên tục, tiêu tốn CPU.
~~~

Nếu không có dữ liệu, vòng lặp có thể gọi `recv` hàng triệu lần trong một giây. Nên dùng **I/O multiplexing** hoặc một event loop để chờ sự kiện **readiness** thay vì spin.

### 10.5. select, poll, epoll, kqueue

Hệ điều hành có nhiều cơ chế theo dõi khả năng đọc/ghi của nhiều descriptors:

- **`select`**: giao diện cổ điển, có giới hạn quy mô/FD và chi phí theo mô hình triển khai.
- **`poll`**: API khác để theo dõi các FD theo một tập sự kiện.
- **`epoll`**: giao diện Linux phục vụ I/O readiness trên nhiều FD.
- **`kqueue`**: giao diện sự kiện trên một số hệ BSD/macOS.
- **I/O completion mechanisms** như IOCP trên Windows: mô hình hoàn thành I/O có chi tiết khác readiness API.

Python `selectors.DefaultSelector` chọn một backend thích hợp cho nền tảng. Không nên áp đặt `epoll` là API chung của mọi OS; cũng không được so `epoll` và IOCP chỉ qua một tên mà bỏ qua mô hình readiness/completion.

### 10.6. Readiness nghĩa là gì?

Khi một socket được báo **readable**, có thể đang có byte để đọc, hoặc có **EOF/lỗi** cần xử lý. Khi báo **writable**, thường có khả năng gửi một lượng dữ liệu nào đó theo điều kiện hiện tại, **không có nghĩa cả payload 100 MB sẽ được gửi ngay**.

Ngay cả sau sự kiện writable, `send` có thể gửi **một phần** hoặc báo would-block vì trạng thái thay đổi/giới hạn, đặc biệt với nhiều threads. Event loop phải giữ **outgoing buffer + offset**, gửi phần còn lại ở những lượt tiếp theo.

### 10.7. State machine cho mỗi connection

Một server nonblocking có thể quản lý trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTED
    CONNECTED --> READ_HEADER: Có readability
    READ_HEADER --> READ_BODY: Đã đủ 4 bytes
    READ_BODY --> PROCESS: Đã đủ payload N bytes
    PROCESS --> WRITE_RESPONSE: Response được tạo
    WRITE_RESPONSE --> CONNECTED: Gửi hết và còn chấp nhận request
    CONNECTED --> CLOSED: EOF / timeout / lỗi
    READ_HEADER --> CLOSED: EOF sớm / frame sai
    READ_BODY --> CLOSED: EOF sớm / quá giới hạn
    WRITE_RESPONSE --> CLOSED: Lỗi / đóng theo protocol
    CLOSED --> [*]
~~~

Đây là sơ đồ khái niệm, không phải tất cả chương trình đều có cùng trạng thái. Với protocol một request/connection, sau `WRITE_RESPONSE` có thể chuyển thẳng **CLOSED**. Với HTTP/2 hoặc multiplexed stream protocol, state machine sẽ phức tạp hơn nhiều.

### 10.8. Async/await không tự thay protocol

Python `asyncio` cho phép viết lời gọi chờ I/O theo cú pháp tuần tự:

~~~python
import asyncio
import struct

MAX_FRAME = 1_048_576


async def handle_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
) -> None:
    try:
        header = await reader.readexactly(4)
        (length,) = struct.unpack("!I", header)
        if length > MAX_FRAME:
            raise ValueError("Frame quá lớn")

        payload = await reader.readexactly(length)
        # Echo đúng payload theo cùng length-prefix.
        writer.write(struct.pack("!I", len(payload)) + payload)
        await writer.drain()
    except (asyncio.IncompleteReadError, ValueError, ConnectionError):
        # Ghi log/hợp đồng trả lỗi ở server thật.
        pass
    finally:
        writer.close()
        await writer.wait_closed()


async def serve() -> None:
    server = await asyncio.start_server(
        handle_client, "127.0.0.1", 9014
    )
    async with server:
        await server.serve_forever()


# Trong môi trường thử nghiệm phù hợp:
# asyncio.run(serve())
~~~

`readexactly` thể hiện rõ **framing**, còn `writer.drain` hỗ trợ cơ chế **backpressure theo ngữ nghĩa asyncio stream**. Nhưng code trên **không có TLS/auth, không có timeout tổng thể, không giới hạn số client đồng thời** và không tự có chiến lược graceful shutdown. Nó chỉ minh họa cách **event loop điều phối I/O**.

### 10.9. Một task await không nhất thiết đang chạy trên một lõi riêng

Một event loop có thể quản lý hàng nghìn kết nối đang chờ I/O trên một số ít threads. Điều này là **concurrency**, không đồng nghĩa hàng nghìn đoạn code Python chạy CPU **song song trên hàng nghìn lõi**.

Nếu handler thực hiện một vòng CPU-bound dài mà không nhường điều khiển, event loop có thể bị chặn và ảnh hưởng tất cả connections. Có thể cần worker processes, thread pool hoặc API native phù hợp, nhưng phải đánh giá overhead và giới hạn CPU/runtime.

### 10.10. Nhiều luồng cùng ghi một socket

Nếu hai threads cùng gửi các phần của một frame trên **cùng một TCP stream** mà không có điều phối, byte stream có thể bị **xen kẽ theo những lệnh gửi** tùy cách gọi/API. Ví dụ:

~~~text
Thread A: send(header_A), send(payload_A)
Thread B: send(header_B), send(payload_B)

Receiver có thể thấy:
header_A | header_B | payload_A | payload_B
~~~

Đây là một thứ tự xen kẽ giả định có thể phá giao thức length-prefix nếu ứng dụng không **serialize việc gửi toàn bộ frame theo đúng thứ tự**. Chọn **một writer task/queue cho mỗi connection** hoặc khóa phù hợp quanh thao tác gửi frame là cách quản lý rõ hơn. TCP bảo toàn thứ tự **những bytes đã được đưa vào stream**, nhưng không tự hiểu ranh giới message và không bảo đảm hai lời gọi từ hai threads trở thành một transaction ứng dụng.

## 11. Buffers, backpressure, flow control và hiệu năng

### 11.1. Dữ liệu có thể chờ trong nhiều buffer

~~~text
Client application
   |
   v
User-space encoding / outgoing queue
   |
   v
Kernel send buffer ── TCP/IP / network ──> Kernel receive buffer
                                             |
                                             v
                                      Server recv()
                                             |
                                             v
                                      Parser / worker queue
~~~

`sendall` không có nghĩa dữ liệu đã “nhảy thẳng” vào hàm xử lý của server. Dữ liệu có thể nằm trong buffers, đang truyền qua mạng hoặc chờ chương trình phía nhận được scheduler cho chạy.

### 11.2. TCP flow control

TCP có cơ chế **flow control** dựa trên khả năng tiếp nhận dữ liệu của đầu nhận. Nếu receiver đọc chậm, vùng nhận có thể đầy và receiver có thể quảng bá **receive window nhỏ hoặc bằng 0**. Sender khi ấy bị hạn chế gửi thêm bytes.

~~~text
Sender nhanh   →   Receiver chậm
       |                |
       v                v
Send buffer đầy      Recv buffer đầy
       |
       v
send() có thể gửi ít / would-block
sendall() có thể phải đợi
~~~

Trong app dùng blocking I/O, `sendall` có thể bị chặn lâu vì backpressure. Trong app nonblocking, cần lưu phần bytes chưa gửi và tiếp tục khi writable. Trong async stream, `drain` cho cơ hội đợi buffer được tiêu thụ tới ngưỡng thích hợp.

### 11.3. Congestion control khác flow control

**Flow control** bảo vệ đầu nhận khỏi việc sender gửi nhanh hơn khả năng nhận của nó. **Congestion control** điều chỉnh lượng dữ liệu được đưa vào mạng để tránh làm tắc nghẽn đường truyền và phản ứng với các tín hiệu mạng.

Hai cơ chế có thể cùng hạn chế throughput, nhưng không phải một. Một server đọc rất nhanh vẫn có thể truyền chậm qua Internet do mất gói, RTT, congestion window hoặc giới hạn đường truyền; ngược lại, mạng tốt không giúp nếu ứng dụng server **không đọc socket**.

### 11.4. Backpressure phải đi tới tận producer

Một lỗi thiết kế:

~~~text
Producer tạo 50.000 messages/s
   ↓
Unbounded outgoing queue
   ↓
Socket chỉ gửi được 5.000 messages/s
   ↓
RAM tăng liên tục → OOM
~~~

Nếu chỉ tăng send buffer hoặc thêm thread mà **không khống chế tốc độ nguồn**, hàng đợi vẫn tăng trung bình **45.000 messages/s** theo mô hình. Cần một hoặc nhiều cơ chế:

- **Bounded queue:** giới hạn số message/byte chờ.
- **Chặn producer hoặc await:** không tạo thêm công việc khi downstream quá tải.
- **Từ chối/tải shedding:** trả lỗi hoặc bỏ dữ liệu theo quy tắc của loại dịch vụ.
- **Batching/compression:** giảm overhead trong điều kiện phù hợp.
- **Spill to durable storage:** nếu phải giữ dữ liệu và có ngân sách I/O.

Không dùng một queue vô hạn như cách “giải quyết” client chậm; nó chỉ chuyển nút thắt thành tiêu thụ RAM.

### 11.5. Bài toán thông lượng và thời gian chờ

Nếu đường truyền hữu hiệu chỉ có \(B\) bytes/giây và phải gửi \(N\) bytes, cận thời gian **chuyển bytes**:

\[
T_{\mathrm{serialization}}\ge\frac{N}{B}.
\]

Ví dụ payload 1 MiB \(=1{,}048{,}576\) bytes, đường truyền hữu hiệu 10 Mbit/s theo đơn vị thập phân:

\[
B=\frac{10{,}000{,}000}{8}
=1{,}250{,}000\ \mathrm{bytes/s},
\]

\[
T\ge
\frac{1{,}048{,}576}{1{,}250{,}000}
\approx0{,}839\ \mathrm{s}.
\]

Đây là **cận lý tưởng từ dung lượng payload**, chưa tính TCP/IP headers, TLS, RTT, congestion control, mất gói và overhead của application.

### 11.6. Latency và bandwidth là hai đại lượng khác

**Latency** cho biết thời gian từ một sự kiện gửi/đặt yêu cầu tới phản hồi hay sự kiện nhận theo định nghĩa đo. **Bandwidth/throughput** cho biết số bytes hoặc số requests mỗi giây.

Một kết nối có bandwidth 1 Gbit/s nhưng RTT 100 ms có thể có **độ trễ bắt đầu request** không nhỏ; một kết nối trong localhost với RTT rất thấp vẫn có thể có throughput bị giới hạn bởi CPU copies, buffer, serialization hoặc giới hạn của server.

Không thể lấy \(1/B\) để suy **latency của một request** nếu còn handshake, request processing và queueing. Đối với thông điệp nhỏ, số **round trips** thường quan trọng; đối với dữ liệu lớn, bandwidth và khả năng pipeline truyền dữ liệu trở nên quan trọng.

### 11.7. Bandwidth–delay product (BDP)

**BDP** xấp xỉ lượng dữ liệu cần “ở trên đường truyền” để khai thác bandwidth B trong một RTT:

\[
\mathrm{BDP}=B\times RTT.
\]

Ví dụ liên kết 100 Mbit/s, RTT 100 ms:

\[
\mathrm{BDP}
=\frac{100{,}000{,}000}{8}\times0{,}1
=1{,}250{,}000\ \mathrm{bytes}
\approx1{,}25\ \mathrm{MB}.
\]

Một transport bị giới hạn outstanding data quá thấp so với BDP có thể **không dùng hết bandwidth**. Với TCP hiện đại, receive window scaling, congestion window và auto-tuning buffers đều có vai trò; không nên tự đặt một `SO_SNDBUF` thật lớn rồi kết luận throughput sẽ luôn tăng.

### 11.8. Queueing và Little's law

Trong một hệ thống ổn định có tốc độ đến/hoàn tất trung bình \(\lambda\) công việc mỗi giây và thời gian trung bình một công việc ở trong hệ thống \(W\) giây, **Little's law**:

\[
L=\lambda W,
\]

với L là số công việc trung bình trong hệ thống theo **cùng ranh giới đo**.

Nếu dịch vụ xử lý 100 requests/s và thời gian trung bình một request ở trong hệ thống là 0,5 s thì trung bình có khoảng \(100\times0{,}5=50\) requests đang nằm trong hệ thống. Kết quả này không cho biết tất cả 50 đang chạy CPU; nhiều request có thể **chờ network, DB hoặc hàng đợi**.

Đây là lý do khi tăng lượng kết nối mà không cải thiện khả năng phục vụ, latency có thể tăng do queueing, dù CPU chưa đạt một con số utilization được coi là “100%”.

### 11.9. Buffer tuning và ranh giới giữa tối ưu/đúng

Một ứng dụng có thể điều chỉnh socket send/receive buffer, `TCP_NODELAY` hoặc các tùy chọn transport theo API nền tảng. Nhưng:

- `TCP_NODELAY` ảnh hưởng tới việc gom những gói nhỏ dưới cơ chế Nagle trong điều kiện áp dụng, **không bảo đảm mọi `send` thành một packet**.
- `SO_REUSEADDR` có ngữ nghĩa khác giữa OS, **không phải giấy phép hai server tùy ý cùng bind một port**.
- `SO_REUSEPORT` chỉ hoạt động trong môi trường có hỗ trợ và với các quy tắc ràng buộc rõ.
- Tăng buffer có thể tăng RAM và giữ nhiều dữ liệu chưa xử lý.

Trước khi “tuning”, hãy **sửa framing, backpressure và đo workload**, sau đó đánh giá cải thiện latency/throughput với cùng đầu vào và điều kiện.

## 12. Đóng kết nối, EOF, half-close, reset và TIME_WAIT

### 12.1. Hai chiều của một kết nối TCP

TCP cung cấp một **luồng byte hai chiều**. Về mặt logic:

~~~text
Client  ------ bytes từ client ------> Server
Client  <----- bytes từ server ------- Server
~~~

Hai chiều có thể được đóng gửi **độc lập** trong những điều kiện thích hợp. Điều này giúp xây các giao thức mà client gửi toàn bộ request, tuyên bố **đã gửi xong**, rồi vẫn chờ server xử lý và gửi response.

### 12.2. shutdown khác close

Trong Python:

~~~python
sock.shutdown(socket.SHUT_WR)
~~~

được dùng để thông báo không gửi thêm dữ liệu ở phía socket này, trong khi socket object vẫn có thể đọc chiều ngược lại. Tương tự có `SHUT_RD` và `SHUT_RDWR`, nhưng **hành vi cụ thể liên quan nhận/loại bỏ dữ liệu và OS** cần đọc API khi dùng ngoài ví dụ đơn giản.

`sock.close()` giải phóng **handle socket của process** theo hợp đồng runtime. Nó không tương đương “server đã xử lý tất cả dữ liệu” và không nhất thiết khiến peer thấy EOF ngay tại thời điểm câu lệnh close được gọi.

### 12.3. FIN và orderly close

Trong trường hợp đóng **theo trật tự TCP**, phía gửi có thể truyền FIN để báo không còn bytes mới ở chiều đó. Phía nhận đọc hết dữ liệu còn có trước FIN, sau đó `recv` trả `b""`:

~~~mermaid
sequenceDiagram
    participant A as Client
    participant B as Server
    A->>B: Request bytes
    A->>B: FIN (shutdown chiều gửi)
    B-->>A: Response bytes
    B-->>A: FIN (đóng chiều gửi)
    Note over A,B: Hai chiều có thể đóng ở thời điểm khác nhau
~~~

Đây là sơ đồ **giao thức khái niệm**, không ràng buộc mọi TCP close phải có đúng chuỗi thao tác ứng dụng trên. TCP có state machine và các trường hợp đồng thời/abort khác nhau.

### 12.4. RST và đóng đột ngột

Một kết nối TCP có thể kết thúc bằng **reset (RST)** do các điều kiện mạng/OS/ứng dụng. Phía đọc hoặc ghi có thể nhận lỗi như `ConnectionResetError` hoặc `BrokenPipeError`, tùy nền tảng và thời điểm.

Không nên:

- Đồng nhất mọi lỗi reset với peer cố ý “từ chối nghiệp vụ”.
- Coi reset là bằng chứng peer chưa xử lý dữ liệu.
- Tự động retry một lệnh **tạo đơn hàng/thanh toán** chỉ vì socket bị reset sau khi đã gửi request.

Reset liên quan **trạng thái transport**; nghiệp vụ cần **ID, trạng thái bền và idempotency** để xác định hành động đã xảy ra hay chưa.

### 12.5. `sendall` thành công nhưng response mất: trường hợp không biết kết quả

~~~text
Client sendall(request) thành công
           |
           v
Server nhận request, ghi DB COMMIT
           |
           X   Kết nối đứt trước khi response tới client
           |
Client timeout hoặc reset
~~~

Client không nhận được response, nhưng DB **đã commit**. Nếu gửi lại nguyên yêu cầu mà không có **idempotency key**, server có thể xử lý hai lần.

Vì vậy có ba tầng cần phân biệt:

1. **Byte đã được transport chấp nhận** ở phía gửi.
2. **Byte đã được đối tác đọc và parse**.
3. **Nghiệp vụ đã commit hoặc kết quả có thể truy vấn lại**.

Một application ACK chỉ có ý nghĩa khi giao thức quy định **tầng cam kết** tương ứng. Các hệ thống quan trọng cần trạng thái durable và quy tắc retry khi ranh giới kết quả không chắc chắn.

### 12.6. TIME_WAIT không phải socket còn đang phục vụ request

Trong TCP, một phía đóng theo những nhánh state machine nhất định thường có thể trải qua **TIME_WAIT** để xử lý các segment đến muộn và các điều kiện liên quan tới đóng/mở kết nối cùng tuple.

Nếu một server vừa đóng kết nối và quan sát các entry TIME_WAIT, **không tự kết luận process đang rò rỉ file descriptors**. TIME_WAIT là trạng thái **transport kernel** với lifetime/quy tắc riêng; không nhất thiết có một socket ứng dụng còn đang được process giữ.

Ngược lại, nếu một process giữ connected sockets `ESTABLISHED` không đóng và không xử lý, đó có thể là **connection leak** ở tầng ứng dụng. Cần phân biệt:

- **Descriptor còn mở trong process?**
- **TCP state nào trong kernel?**
- **Process nào còn sở hữu?**
- **Ứng dụng có protocol timeout/close không?**

### 12.7. Cổng vừa đóng chưa chắc bind lại theo cùng cách

Khi restart TCP server, `bind` có thể gặp **address already in use** do listener khác còn tồn tại, socket được child giữ, hoặc ràng buộc TCP/OS liên quan tới địa chỉ/port và trạng thái trước đó.

`SO_REUSEADDR` đôi khi được dùng cho server restart, nhưng ngữ nghĩa khác giữa Linux, BSD/macOS và Windows; không tự bảo đảm **mọi cổng** bind lại được, không thay thế việc tìm process đang giữ listener. Trong kiểm thử, **bind port 0** hoặc quản lý listener rõ ràng thường đơn giản và an toàn hơn chọn một cổng cố định đã được dùng.

### 12.8. Process chết làm socket ra sao?

Nếu một process chết, OS thường đóng **socket handles/descriptors thuộc process đó** theo cơ chế quản lý tài nguyên. Nhưng:

- Một child process có thể đang giữ **descriptor kế thừa** tới cùng socket.
- Peer qua mạng có thể **không biết ngay** socket đã đóng nếu có mất kết nối/thiết bị mạng ở giữa.
- Những requests đã thực hiện tác dụng phụ **không tự rollback**.
- Kết nối ở phía khác có thể vẫn tồn tại trong trạng thái chờ timeout theo protocol.

Kernel dọn tài nguyên **của process chết**, không dọn mọi tài nguyên **của toàn hệ phân tán**.

### 12.9. TCP keepalive khác application heartbeat

**TCP keepalive** (nếu được bật và hỗ trợ) có thể giúp phát hiện một số kết nối idle mà peer/path đã không còn đáp ứng, dựa trên các timer và chính sách kernel. Nó không phải một đảm bảo **phát hiện trong vài milliseconds** hoặc kiểm tra ứng dụng phía bên kia còn khỏe.

**Application heartbeat/ping** là thông điệp tầng ứng dụng nhằm kiểm tra khả năng phản hồi/tiến triển của thành phần khác, với contract riêng. Nó có thể hữu ích hơn cho deadline nghiệp vụ, nhưng vẫn có thể gặp mất gói/chậm mạng và không nên lập tức đánh đồng một heartbeat timeout với “peer chắc đã chết”.

### 12.10. Nhiều FD trỏ cùng socket và hiện tượng EOF đến muộn

Trên POSIX, các thao tác như `dup` hoặc `fork` có thể tạo thêm descriptor/owner tới cùng socket kernel. Nếu process A đóng **một FD** nhưng process B còn giữ một FD khác, endpoint có thể **chưa hoàn toàn bị đóng** theo kiểu mà peer mong đợi.

Ví dụ cha tạo listening socket, fork child, cả hai đều giữ bản sao descriptor. Nếu child không đóng FD không cần thiết, sau khi cha chết cổng vẫn có thể được giữ vì **child còn mở listener**. Khi debug hãy xem **tất cả owners**, không chỉ PID cha.

### 12.11. EOF của TCP không phải EOF của một message framed

Trong giao thức length-prefix, nếu header nói `N=100` nhưng phía gửi đóng khi mới có 60 bytes payload, `recv_exact(100)` cần báo **truncated message**, không trả `b""` hay tự chấp nhận một JSON 60 bytes là hợp lệ.

Trên một kết nối có nhiều frame, việc đọc EOF **giữa hai frame sau khi một frame đã hoàn tất** có thể là kết thúc phiên hợp lệ nếu protocol cho phép. EOF **giữa header/body** là một kết thúc lỗi. Sự khác biệt chỉ được xác định khi ứng dụng **nắm trạng thái parser**.

## 13. Hệ điều hành, IP routing, DNS, NAT và firewall

### 13.1. Socket là một lớp API trên hạ tầng nhiều tầng

Một mô hình Internet stack phổ biến:

~~~mermaid
flowchart TD
    A["Ứng dụng: HTTP, RPC, DB protocol"]
    B["Tầng bảo mật tùy chọn: TLS"]
    C["Transport: TCP hoặc UDP/QUIC"]
    D["Network: IP và routing"]
    E["Liên kết: Ethernet / Wi-Fi / ..."]
    F["Thiết bị / môi trường truyền"]
    A <--> B
    B <--> C
    C <--> D
    D <--> E
    E <--> F
~~~

Sơ đồ đơn giản hóa: với HTTP/3, QUIC bao gồm nhiều thành phần transport và bảo mật chạy trên UDP; không phải lúc nào cũng là “TLS stream nằm trên TCP” theo hình xếp lớp. Quan trọng là **socket API nằm ở ranh giới ứng dụng–kernel/transport**, còn việc truyền giữa hai host phụ thuộc nhiều lớp khác.

### 13.2. Cùng host và khác host

Kết nối từ `127.0.0.1:53124` đến `127.0.0.1:9011` thường được kernel xử lý trong **loopback interface**. Nhưng nếu client ở máy khác:

~~~text
Client 192.0.2.10:53211
       |
       v
IP routing / LAN / Internet / firewall
       |
       v
Server 198.51.100.20:443
~~~

Hai địa chỉ ví dụ thuộc các dải IPv4 **dành riêng cho tài liệu**, không phải endpoint hoạt động được đảm bảo. Trên mạng thật, client cần địa chỉ có thể định tuyến, route hợp lệ, firewall cho phép, server bind đúng interface, dịch vụ đang lắng nghe và protocol nhất quán.

### 13.3. Một chuỗi lỗi có thể xảy ra ở nhiều tầng

| Hiện tượng | Nguyên nhân khả dĩ (không kết luận chắc) |
| --- | --- |
| DNS lookup thất bại | Tên sai, resolver lỗi, cấu hình hoặc kết nối DNS không hoạt động |
| `connect` connection refused | Không có listener thích hợp hoặc có cơ chế từ chối chủ động |
| `connect` timeout | Đường đi bị drop, firewall, route, peer không phản hồi hoặc nhiều nguyên nhân khác |
| TLS certificate error | Chứng chỉ không hợp lệ cho hostname, chain trust hoặc thời gian/policy lỗi |
| TCP connect thành công nhưng request timeout | Server không đọc, queue chậm, protocol không khớp, backend chậm |
| `recv` EOF | Peer đã orderly shutdown chiều gửi sau khi hết dữ liệu có thể đọc |
| Connection reset | Transport bị reset; không tự biết tác dụng nghiệp vụ đã xảy ra hay chưa |
| HTTP 500 | Ứng dụng/proxy báo lỗi tầng HTTP; TCP có thể vẫn hoạt động |
| HTTP 404 | Tài nguyên/route HTTP không tìm thấy theo server; không phải lỗi socket |

**Tìm đúng tầng bị lỗi** tốt hơn việc tăng timeout ở mọi nơi. Ví dụ `connect` thành công nhưng HTTP 404 không thể được sửa bằng tăng TCP backlog.

### 13.4. NAT là phép dịch địa chỉ/port, không phải mã hóa

**NAT (Network Address Translation)** có thể chuyển đổi thông tin địa chỉ/port khi gói đi qua thiết bị/mạng, ví dụ một client trong mạng private ra Internet. Một kết nối logic phía client có thể được peer bên ngoài nhìn thấy với **source IP/source port đã được dịch**.

NAT **không tự cung cấp xác thực hoặc mã hóa nội dung**; nó là một cơ chế xử lý địa chỉ. Việc server biết “địa chỉ source được peer thấy” **không nhất thiết cho biết địa chỉ nội bộ** của client hoặc danh tính người dùng.

Đối với dịch vụ public, có thể cần **port forwarding, firewall rules, reverse proxy hoặc mạng overlay**. Bind `0.0.0.0` trong container phía trong **không tự mở được** cổng của host và router bên ngoài.

### 13.5. Firewall và listener

Có listener đang hoạt động nhưng client không kết nối được không nhất thiết là lỗi chương trình. Một firewall có thể:

- Cho phép loopback nhưng chặn từ mạng ngoài.
- Cho phép theo source IP, destination port hoặc state.
- Drop packet làm client **timeout**.
- Reject gây lỗi có thể quan sát nhanh hơn.

Chính sách cụ thể phụ thuộc OS, thiết bị và rule. **Không tắt firewall hàng loạt** chỉ để làm một ví dụ socket chạy; trước tiên hãy dùng loopback, kiểm tra binding, quyền và những rule tối thiểu cần thiết.

### 13.6. DNS không nhất thiết trả một địa chỉ duy nhất

`getaddrinfo` có thể trả IPv4 và IPv6, nhiều địa chỉ và thứ tự theo chính sách hệ thống. Khi một địa chỉ không kết nối được, client robust có thể thử địa chỉ khác theo chiến lược như **Happy Eyeballs** với deadline phù hợp.

Một `getaddrinfo` thành công không bảo đảm kết nối thành công; một `connect` thành công không bảo đảm TLS certificate hợp lệ; một TLS handshake thành công không bảo đảm endpoint ứng dụng có quyền xử lý request của người dùng.

### 13.7. Network namespaces trong container

Trên Linux, mỗi **network namespace** có thể có interfaces, routing table, sockets và loopback riêng. Vì vậy:

~~~text
Container A: 127.0.0.1 → loopback của namespace A
Container B: 127.0.0.1 → loopback của namespace B
Host:        127.0.0.1 → loopback của namespace host
~~~

Nếu process ở A muốn kết nối process ở B, nó thường cần **địa chỉ mạng/container service thích hợp**, không dùng `127.0.0.1` của chính A (trừ khi hai process được cấu hình chia sẻ cùng network namespace).

Điểm này cực kỳ quan trọng khi mang ví dụ localhost lên Docker, Kubernetes hoặc một môi trường sandbox: **cùng máy vật lý không đồng nghĩa cùng loopback namespace**.

### 13.8. Địa chỉ và kết nối có thể đổi theo thời gian

IP từ DNS có thể đổi khi deploy, NAT mapping có timeout, load balancer có thể chọn backend mới và container có thể restart với địa chỉ khác. Một chương trình không nên dùng **IP/port đã ghi tĩnh từ lâu** như danh tính nghiệp vụ bền vững.

Nên xác định cơ chế **service discovery, DNS cache policy, connection pooling, retry có deadline và TLS hostname verification** theo môi trường. Đặc biệt, không giữ một connection lỗi mãi chỉ vì hostname vẫn như cũ; cần cơ chế tái thiết lập khi transport không còn hữu hiệu.

## 14. Bảo mật socket: điểm cuối, xác thực, TLS và dữ liệu không tin cậy

### 14.1. Một TCP socket kết nối được chưa phải kết nối an toàn

Raw TCP cung cấp **truyền một luồng byte**, không tự mã hóa payload và không xác minh **định danh của process ở đầu kia** theo nghĩa bảo mật ứng dụng. Một kẻ có khả năng quan sát hoặc can thiệp vào đường truyền có thể đe dọa tính bí mật/toàn vẹn nếu không có lớp bảo vệ phù hợp.

Các yêu cầu cần phân biệt:

- **Confidentiality:** người không được phép không đọc được dữ liệu.
- **Integrity:** phát hiện dữ liệu bị sửa đổi trái phép trong phạm vi bảo vệ.
- **Authentication:** xác minh bên giao tiếp là thực thể nào theo một cơ chế tin cậy.
- **Authorization:** thực thể đã được xác thực **được phép làm những gì**.
- **Availability:** chống quá tải, lỗi, nghẽn và các cách khiến dịch vụ không phản hồi.

Một TCP handshake thành công **không đáp ứng đầy đủ năm mục này**.

### 14.2. TLS nằm giữa ứng dụng và transport

**TLS (Transport Layer Security)** được dùng phổ biến để bảo vệ trao đổi trên TCP, ví dụ HTTPS:

~~~mermaid
flowchart TD
    A["Ứng dụng: HTTP / DB protocol / RPC"]
    B["TLS: xác thực, khóa, mã hóa, integrity"]
    C["TCP: luồng byte đáng tin và theo thứ tự"]
    D["IP / routing / network"]
    A <--> B
    B <--> C
    C <--> D
~~~

TLS handshake thương lượng các tham số bảo mật và giúp client xác minh **danh tính server** theo chứng chỉ/chuỗi tin cậy và hostname khi dùng đúng API/cấu hình. Bảo vệ TLS liên quan **nội dung phiên bảo mật**, nhưng không tự loại bỏ mọi metadata có thể quan sát trên mạng, mọi phân tích lưu lượng hoặc những rủi ro ở endpoint.

**TLS không biến TCP stream thành một hàng đợi message nghiệp vụ có exactly-once delivery**. TLS record boundaries và các lời gọi đọc/ghi ở tầng ứng dụng vẫn không được tùy tiện coi là message boundaries của protocol cấp cao.

### 14.3. Python TLS client đúng nền tảng cơ bản

~~~python
# Mẫu minh họa một TLS handshake tới hostname công khai.
# Không có thao tác mạng nào được chạy khi soạn bài.
import socket
import ssl

hostname = "example.com"
context = ssl.create_default_context()

with socket.create_connection((hostname, 443), timeout=5.0) as raw:
    with context.wrap_socket(raw, server_hostname=hostname) as secured:
        print("TLS version:", secured.version())
        # Nếu muốn trao đổi HTTP, phải viết/đọc đúng giao thức HTTP.
~~~

`ssl.create_default_context()` cho client tạo cấu hình mặc định nhằm **xác minh chứng chỉ và hostname** theo runtime/OS trust store và phiên bản Python. `server_hostname=hostname` giúp xác minh đúng tên server và hỗ trợ cơ chế tương ứng ở TLS.

Ví dụ chỉ bắt tay rồi đóng kết nối, **không gửi HTTP request**. Nó có thể báo lỗi DNS/network/certificate tùy môi trường. Không nên tắt `check_hostname` hoặc đặt `CERT_NONE` chỉ để che lỗi chứng chỉ khi viết ứng dụng kết nối dữ liệu thật.

### 14.4. TLS handshake thành công vẫn chưa đủ authorization

Giả sử client kết nối đúng server API qua TLS và chứng chỉ server hợp lệ. Client có được phép xem thông tin người dùng khác không? **Không thể kết luận từ TLS server authentication**.

Server vẫn cần kiểm tra **identity của client** và quyền truy cập theo nghiệp vụ, ví dụ token phiên, OAuth/OIDC theo thiết kế thích hợp, session hoặc mTLS khi có yêu cầu. **mTLS** có thể xác thực certificate phía client, nhưng server vẫn phải ánh xạ identity được xác thực sang **quyền cụ thể**.

Một endpoint bind loopback cũng không tự được coi là hoàn toàn bí mật: trên host đa người dùng, process khác có thể kết nối tới TCP loopback nếu OS/firewall/ứng dụng không hạn chế. Với AF_UNIX pathname, quyền filesystem và peer credentials có thể hỗ trợ giới hạn truy cập **theo nền tảng**.

### 14.5. Input validation là bắt buộc

Dù dữ liệu đi qua TLS, đối tác đã được xác thực vẫn có thể gửi payload **sai hoặc độc hại** do bug hoặc bị xâm nhập. Các bước cần:

1. Giới hạn **số bytes header/payload** trước khi cấp phát và parse.
2. Kiểm tra encoding và schema.
3. Kiểm tra **kiểu/range**, kể cả số âm, giá trị quá lớn và `null`.
4. Giới hạn chiều sâu/nội dung dữ liệu nếu parser hỗ trợ cấu trúc lồng nhau.
5. Không cho input được nối trực tiếp vào **lệnh shell hoặc câu SQL**.
6. Kiểm tra quyền truy cập theo identity/role/đối tượng dữ liệu.

Một length-prefix **không phải** biện pháp chống injection; nó chỉ định ranh giới message.

### 14.6. Không deserialize đối tượng tùy ý từ mạng

Ở Python, `pickle.loads` có thể thực thi những hành vi nguy hiểm khi giải mã dữ liệu được người khác kiểm soát. **Không dùng pickle để nhận dữ liệu từ TCP client không tin cậy.**

Thay vào đó dùng **protocol có schema** như JSON được validate, protobuf với kiểm soát size/depth, hoặc định dạng binary được đặc tả rõ. Dù dùng JSON, không vì “JSON chỉ là dữ liệu” mà bỏ qua validation và resource limits.

### 14.7. Slow clients và từ chối dịch vụ

Một client có thể:

- Kết nối nhưng **không gửi byte nào**.
- Gửi header khai báo N hợp lệ, rồi gửi **mỗi giây một byte**.
- Mở hàng nghìn connections và giữ chúng ở trạng thái idle.
- Gửi JSON kích thước gần giới hạn liên tục gây áp lực CPU/GC.
- Đọc response quá chậm khiến **send buffers/queues** tăng.

Server cần **connection quotas, per-stage deadlines, global request limits, memory budget, backpressure, CPU budget và rate limiting**. Chỉ đặt `settimeout(5)` cho mỗi lần `recv` không bảo đảm toàn bộ message sẽ hoàn thành trong năm giây nếu peer liên tục gửi nhỏ giọt trước mỗi timeout.

### 14.8. Timeouts cần có tổng deadline

Một request có thể gồm nhiều giai đoạn:

~~~text
DNS resolution
  → TCP connect
  → TLS handshake
  → send request
  → wait response headers
  → read response body
  → parse / verify
~~~

Mỗi giai đoạn có thể có timeout riêng, nhưng **deadline toàn request** cũng phải được xét. Nếu mỗi giai đoạn chờ tối đa 10 giây, tổng có thể vượt **một mục tiêu latency 10 giây**. Một thiết kế tốt truyền **thời gian còn lại** cho các thao tác tiếp theo, dùng clock monotonic để đo deadline theo khoảng thời gian.

### 14.9. Retry có thể làm tăng tải và gây trùng

Nếu một server đang quá tải, mọi client lập tức retry cùng lúc có thể tạo **retry storm**, làm server tệ hơn. Chính sách retry cần:

- Chỉ retry lỗi phù hợp (connect failure, timeout, HTTP 5xx theo contract, v.v.).
- **Exponential backoff + jitter** khi phù hợp.
- **Giới hạn số lần và tổng deadline**.
- Chỉ retry thao tác có **idempotency**, hoặc có ID/khả năng xác minh kết quả.
- Không ngầm retry yêu cầu có side effect khi **không biết lần đầu đã commit chưa**.

TCP tự truyền lại các segment bị mất theo thuật toán transport; đó **không phải** cùng hành vi với ứng dụng **gửi lại một HTTP POST** như một giao dịch nghiệp vụ mới.

### 14.10. Cơ chế kiểm soát truy cập nội máy

Khi dùng socket chỉ dành cho hai process trên cùng host:

- TCP loopback: cần xét **user/process có thể truy cập port**, firewall và xác thực cấp ứng dụng.
- Unix domain pathname socket: có thể dựa vào **quyền thư mục, quyền socket và peer credentials**, với chi tiết khác giữa OS.
- Named pipes Windows: có cơ chế **security descriptors/ACLs** riêng.
- Descriptor passing: cần giới hạn **ai được nhận handle** và lifetime của nó.

**Không coi localhost là một cơ chế authentication đầy đủ**. Một service có quyền nhạy cảm dù chỉ nghe loopback vẫn cần threat model, đặc biệt trong môi trường có nhiều người dùng hoặc container/process không cùng độ tin cậy.

## 15. Từ raw socket đến HTTP, database, RPC và message queue

### 15.1. HTTP chạy trên transport, không đồng nghĩa socket

Một TCP server nhận bytes trên port 8080 **không tự trở thành HTTP server**. Để là HTTP server, nó phải thực hiện đúng protocol HTTP của phiên bản hỗ trợ: request line/headers, message framing, phương thức, mã trạng thái, connection management và các quy tắc khác.

Tương tự, TCP server trả về `b"OK"` không tự trở thành HTTPS server ở port 443. **HTTPS** có một lớp TLS bảo vệ việc trao đổi HTTP trong những cấu hình tương ứng.

### 15.2. HTTP/1.1, HTTP/2 và HTTP/3

| Giao thức | Transport phổ biến | Đặc điểm liên quan tới kết nối |
| --- | --- | --- |
| HTTP/1.1 | TCP, thường TLS cho HTTPS | Có thể dùng persistent connections; có message framing HTTP |
| HTTP/2 | Thường TCP + TLS | Multiplex nhiều HTTP streams trên một kết nối TCP |
| HTTP/3 | QUIC trên UDP | QUIC cung cấp các streams và cơ chế bảo mật/transport phù hợp |

Ngay cả khi dùng HTTP/2, việc nhiều HTTP streams dùng chung một kết nối TCP **không xóa tác động của mất gói đối với TCP connection đó** ở tầng transport. HTTP/3 dùng QUIC nhằm giải quyết nhiều vấn đề theo thiết kế riêng; không phải chỉ “UDP không đáng tin nên HTTP/3 không đáng tin”.

### 15.3. Một HTTP request không bằng một TCP packet

Một request HTTP có thể:

- Có headers và body trải qua **nhiều TCP segments**.
- Được server đọc qua **nhiều lời gọi recv**.
- Dùng cùng TCP connection với nhiều requests khác.
- Có response được gửi thành nhiều chunks/frames theo HTTP.

Do đó công cụ packet capture nhìn thấy hàng chục packets **không chứng minh** ứng dụng gửi hàng chục HTTP requests. Ngược lại, một connection có thể phục vụ nhiều messages/requests theo protocol.

### 15.4. WebSocket và giao tiếp hai chiều

**WebSocket** cho phép trao đổi thông điệp hai chiều có framing ứng dụng riêng sau khi thiết lập giao thức phù hợp, thường qua HTTP Upgrade trong HTTP/1.1 hoặc cơ chế được hỗ trợ ở phiên bản HTTP khác.

Nó khác **raw TCP stream**: WebSocket có quy định frame, ping/pong, control frames, đóng kết nối và một số cơ chế khác. Nhưng ứng dụng vẫn cần authentication, giới hạn message, backpressure và xử lý reconnect.

Một chương trình chỉ gọi `socket.sendall(b"hello")` tới một WebSocket server **không phải WebSocket client hợp lệ**, vì thiếu handshake/framing protocol.

### 15.5. RPC: đối tượng kết quả qua một protocol

Một RPC framework cho phép code viết ở phong cách:

~~~text
result = remote_service.calculate(a=2, b=3)
~~~

nhưng phía dưới có thể diễn ra:

~~~mermaid
sequenceDiagram
    participant A as Client process
    participant T as Transport / IPC
    participant B as Server process
    A->>A: Encode request + request ID
    A->>T: Gửi framed request
    T->>B: Deliver bytes/frames
    B->>B: Parse, validate, authorize, execute
    B->>T: Gửi response/error
    T->>A: Deliver response
    A->>A: Decode, khớp request ID, trả kết quả
~~~

Điều nguy hiểm của RPC là lời gọi nhìn **giống hàm nội bộ**, nhưng có các failure modes của **mạng, timeout, retry, server crash và version mismatch**. Không được giả định `remote_call()` có thời gian hay tính nguyên tử giống gọi một hàm trong cùng process.

### 15.6. Kết nối tới database

Một database client/driver có thể dùng TCP hoặc Unix domain socket tùy DB và cấu hình. Nhưng **DB connection** còn có giao thức authentication, query, transaction, prepared statements, result framing và error handling ở tầng ứng dụng.

~~~text
Application process
    |
    +---- DB driver / connection pool
               |
               +---- TCP hoặc Unix domain socket
                           |
                           v
                     Database server
~~~

Khi gọi `cursor.execute(...)`, chương trình không trực tiếp “ghi một chuỗi SQL vào một biến của DB process”. Driver đóng gói lệnh theo **protocol tương ứng**, DB server parse/execute và gửi response.

Một kết nối TCP đóng **không tự xóa bản ghi đã commit**. Nếu disconnect đúng thời điểm commit, client có thể không biết kết quả. Vì vậy cần thiết kế transaction/idempotency và dùng **parameterized queries** để tránh SQL injection, không nối dữ liệu untrusted thành SQL text.

### 15.7. Connection pooling

Thiết lập TCP và TLS, authentication DB hoặc khởi tạo session có chi phí. **Connection pool** giữ lại một số kết nối để tái sử dụng qua nhiều thao tác, giảm chi phí khởi tạo lặp lại.

Đổi lại:

- Cần giới hạn **pool size** và số request chờ.
- Connection idle có thể bị peer/proxy/network đóng.
- Một kết nối có trạng thái transaction/session cần **reset đúng** trước khi trao cho người dùng tiếp.
- Tăng pool vô hạn có thể làm DB quá tải và tăng lock contention.

Một pool có 100 connections không có nghĩa DB có thể thực thi **100 queries CPU-bound song song ở peak throughput**. Bottleneck có thể ở CPU, disk, lock, buffer pool hoặc giới hạn connection server.

### 15.8. Message broker khác raw socket

Raw TCP cho phép truyền bytes giữa hai endpoint đang kết nối. Một **message broker** có thể thêm:

- Lưu message bền theo cấu hình.
- Phân phối tới nhiều consumers.
- Acknowledgment, redelivery và retry policy.
- Phân vùng/topic, ordering trong phạm vi xác định.
- Dead-letter queue, retention và quyền truy cập.

Chúng **không tự có sẵn** trong TCP. Ví dụ message được gửi vào socket server rồi server crash trước khi ghi bền: TCP ở tầng transport không bảo đảm message ấy sẽ xuất hiện sau khi server restart.

Nếu dùng broker, vẫn phải hiểu **delivery semantics** và idempotency; không mặc định mọi broker tạo “exactly-once business side effects” chỉ vì có ACK.

### 15.9. Một giao thức ứng dụng nên có hợp đồng phiên bản

Giao thức minh họa length-prefix có thể được mở rộng:

~~~json
{
  "version": 1,
  "request_id": "req-001",
  "type": "calculate",
  "payload": {"a": 2, "b": 3}
}
~~~

Các trường gợi ý:

- `version`: server biết cách decode/validate đúng schema.
- `request_id`: khớp response với request, hỗ trợ tracing/deduplication theo thiết kế.
- `type`: phân biệt loại lệnh.
- `payload`: dữ liệu riêng của lệnh.

Mẫu này **chưa có authentication, schema đầy đủ, routing hay idempotency bảo đảm**; `request_id` đơn lẻ không tạo idempotency nếu server không lưu/kiểm tra kết quả dưới ID đó một cách bền và nhất quán.

### 15.10. Nhận diện ranh giới commit và ACK

Một lỗi phân tán phổ biến:

~~~text
Client gửi request.
Server cập nhật DB và COMMIT.
Server crash trước khi gửi response.
Client timeout, không biết kết quả.
~~~

Không có hàm socket thuần nào “hỏi TCP xem DB đã commit chưa”. Phải thiết kế **truy vấn trạng thái, transaction ID, deduplication/idempotency key** hoặc quy trình bù trừ.

Điều này kết nối socket với **tính đúng thuật toán và lập luận về trạng thái**: một chương trình phân tán không chỉ kiểm tra dữ liệu trên dây, mà còn phải định nghĩa những bất biến được giữ trong tình huống **thông tin không chắc chắn**.

### 15.11. Tách transport, framing và business logic thành module

Một cách tổ chức code dễ kiểm thử:

~~~text
network/
  transport.py      # kết nối, gửi/nhận bytes, timeouts
  framing.py        # encode/decode length-prefix
  protocol.py       # parse/validate request và response
  handler.py        # business logic, lỗi nghiệp vụ
  server.py         # accept, worker limits, lifecycle
  client.py         # deadlines, retry/idempotency, request IDs
~~~

Đây là **sơ đồ kiến trúc minh họa**, không phải yêu cầu tạo những file trong module đang biên soạn. Phân tách giúp test `framing` bằng bytes giả lập mà **không cần mở port**, test `handler` bằng object đã validate, và test tích hợp bằng hai tiến trình socket thật.

### 15.12. Khi nào nên tự viết protocol?

Tự thiết kế một protocol nhỏ rất hữu ích để **học** cách socket hoạt động. Nhưng trong ứng dụng production, thường nên cân nhắc **HTTP/gRPC, một framework protocol đã được duy trì, thư viện TLS chuẩn và message brokers** trước khi tự phát minh framing, retry, authentication và compatibility.

Tự viết là hợp lý khi có yêu cầu cụ thể (thiết bị hạn chế, protocol chuyên biệt, nghiên cứu, tích hợp hệ cũ), song phải có **đặc tả dữ liệu, versioning, test tương thích, fuzz testing, resource limits và threat model**.

## 16. Chẩn đoán kết nối, kiểm thử protocol và những ngộ nhận

### 16.1. Chẩn đoán theo lớp thay vì đoán nguyên nhân

Khi hai process không giao tiếp được, có thể kiểm tra theo một chuỗi câu hỏi:

1. **Process có còn sống?** Server có khởi động thành công không?
2. **Socket đang lắng nghe ở đâu?** IPv4/IPv6, loopback/wildcard, port, network namespace?
3. **Client dùng địa chỉ nào?** `localhost`, IP LAN, hostname DNS hay Unix pathname?
4. **TCP connect thành công không?** Nếu không, là DNS failure, refused, timeout hay permission?
5. **Nếu connect thành công, server đã accept và đang đọc chưa?**
6. **Hai bên có cùng transport/protocol không?** TCP vs UDP; raw socket vs TLS/HTTP.
7. **Framing có đúng không?** Header, length, endianness, EOF, UTF-8.
8. **Validation/authentication có từ chối request không?**
9. **Có chờ vòng giữa client và server không?** Mỗi bên đang chờ ai?
10. **Có quá tải/backpressure, queue và deadline không?**
11. **Nếu là lỗi nghiệp vụ, DB/queue đã commit/ACK gì rồi?**
12. **Có log/tracing cho đúng request ID và thời điểm không?**

**Một lỗi ở tầng trên không nhất thiết xuất hiện dưới dạng lỗi TCP**. Ví dụ server có thể trả HTTP 403 qua một TCP connection hoạt động hoàn toàn bình thường.

### 16.2. Các lỗi thường gặp và hướng điều tra

| Quan sát | Không nên kết luận vội | Nên kiểm tra |
| --- | --- | --- |
| `ConnectionRefusedError` | “Mạng Internet đã sập” | Có listener đúng IP/port/namespace không? Server đã chạy chưa? |
| `socket.timeout` lúc connect | “Server chắc chắn chết” | Firewall drop, routing, reachability, peer load, DNS, deadline |
| `recv` trả `b""` ở TCP | “Mạng chưa gửi byte nào” | EOF: peer đã đóng chiều gửi; frame đã đủ chưa? |
| `recv` trả ít bytes | “TCP làm mất dữ liệu” | TCP stream trả chunk bất kỳ, phải đọc tiếp theo framing |
| Gọi `sendall` thành công | “Server đã commit” | Response/ACK tầng ứng dụng, transaction outcome |
| `BrokenPipeError` / reset | “Request chắc chưa chạy” | Có khả năng peer đã xử lý rồi đóng/reset; kiểm tra ID/commit |
| Bind bị address-in-use | “TIME_WAIT chắc là nguyên nhân” | Listener còn sống, socket khác giữ FD, OS binding rules |
| Client TCP kết nối, server không phản hồi | “TCP hỏng” | Server đọc chưa, protocol có deadlock, parser/worker queue |
| Một `recv` chứa hai messages | “TCP gửi dữ liệu thừa” | Framing hoặc parser không tách nhiều frames |
| JSON parse lỗi ngẫu nhiên | “JSON do client tạo sai” | Có decode/parse trước khi đọc đủ frame? |
| UDP không phản hồi | “UDP sendto bị lỗi chắc chắn” | Server bind/chờ, datagram drop, timeout, firewall, protocol |
| API chậm dù CPU thấp | “Cần CPU mạnh hơn” | Network RTT, DB, queue, backpressure, disk I/O |
| Server quá nhiều connections | “Cần tăng backlog vô hạn” | Connection limits, idle timeouts, worker capacity, DoS |
| `localhost` không kết nối trong container | “Port sai” | Network namespaces, service discovery, host vs container loopback |
| TLS certificate error | “Tắt verify cho chạy” | Hostname, trust chain, thời gian, đúng endpoint/cert |

### 16.3. Công cụ quan sát ở mức khái niệm

Trong môi trường có quyền và tool phù hợp, người vận hành có thể dùng:

- **Socket/connection listing**: tìm listening ports và established connections, ví dụ `ss` trên Linux hoặc công cụ hệ điều hành khác.
- **Process/network association**: xác định process/handle nào đang giữ listener, với công cụ như `lsof` hoặc trình quản lý process theo OS.
- **DNS tools**: tra name resolution theo resolver và địa chỉ mà client dùng.
- **Packet capture**: quan sát handshake, SYN/RST, retransmissions và các hiện tượng mạng, với quyền cần thiết.
- **Application logs/tracing**: quan sát request ID, thời gian parse, DB, queue và kết quả nghiệp vụ.
- **Metrics**: số open connections, accept rate, bytes sent/received, queue depth, timeouts, error rates và P95/P99 latency.

**Không phải mọi nội dung TLS đều đọc được từ packet capture**, vì payload có thể đã mã hóa. Tránh thu thập/log bí mật, token hoặc dữ liệu cá nhân không cần thiết. Quan sát TCP packets chỉ là một phần: nó không trực tiếp cho biết **transaction DB đã commit hay không**.

### 16.4. Một lỗi deadlock giao thức điển hình

~~~text
Client: sendall("REQUEST") → recv() chờ response tới EOF.
Server: recv() lặp cho tới EOF → mới tạo response.
~~~

Nếu client **không đóng chiều gửi** và server chỉ xác định kết thúc request bằng **EOF**, cả hai có thể chờ nhau mãi. Cách sửa:

- Dùng framing riêng cho request để server biết đã đủ bytes.
- Hoặc dùng **half-close** phù hợp nếu giao thức quy định EOF là dấu kết thúc request.
- Đặt timeout/deadline để không bị treo vô hạn khi peer không tuân protocol.

Một socket đang ở trạng thái `ESTABLISHED` không có nghĩa protocol ứng dụng đang **có tiến triển**.

### 16.5. Một lỗi partial-send điển hình

Mã sai:

~~~python
# Pseudocode sai về mặt contract nếu không kiểm tra số byte gửi.
sock.send(payload)
# Người viết giả định toàn bộ payload đã được gửi.
~~~

Ở blocking/nonblocking stream sockets, `send` có thể gửi một phần. Cần:

~~~python
sock.sendall(payload)
~~~

khi dùng **blocking socket** và muốn API lặp gửi theo contract của Python; hoặc tự quản lý **offset/outgoing buffer** khi dùng nonblocking I/O. Nếu gửi từ nhiều threads, phải đảm bảo **không xen kẽ header/payload** trái protocol.

### 16.6. Một lỗi partial-recv điển hình

Mã sai:

~~~python
# Giả định sai: lấy đúng 4 bytes header trong một lần gọi.
header = sock.recv(4)
length = int.from_bytes(header, "big")
~~~

Nếu `header` chỉ có 1–3 bytes, chương trình có thể hiểu nhầm độ dài. Cần dùng **`recv_exact(sock, 4)`**, xử lý EOF sớm và chỉ `unpack` khi header đủ 4 bytes.

### 16.7. Tại sao không dùng sleep để “đợi mạng”?

Một mẫu test không ổn định:

~~~python
start_server_in_background()
time.sleep(0.5)
run_client()
~~~

Hàm `start_server_in_background` và `run_client` ở đây là **pseudocode**, không phải thư viện có sẵn. **Chờ một khoảng thời gian cố định** không bảo đảm server đã bind/listen; máy chậm hoặc pipeline CI có thể khiến test lỗi ngẫu nhiên.

Cách đúng hơn là dùng **readiness signal**, listener bind port 0 rồi công bố port qua kênh điều phối, hoặc một cơ chế đồng bộ/health-check có deadline rõ ràng. Không nên chỉ tăng `sleep` từ 0,5 giây lên 5 giây để che race.

### 16.8. Kiểm thử framing không cần mạng thật

Hàm `recv_exact` nhận một object có `recv(n)`, nên có thể thử bằng fake object trả từng chunk:

~~~python
class FakeSocket:
    def __init__(self, chunks: list[bytes]):
        self.chunks = list(chunks)

    def recv(self, max_bytes: int) -> bytes:
        if not self.chunks:
            return b""  # Giả lập EOF.
        chunk = self.chunks.pop(0)
        if len(chunk) <= max_bytes:
            return chunk
        self.chunks.insert(0, chunk[max_bytes:])
        return chunk[:max_bytes]


# Sử dụng recv_exact đã định nghĩa ở mục 7.
assert recv_exact(FakeSocket([b"A", b"B", b"C"]), 3) == b"ABC"
assert recv_exact(FakeSocket([b"ABC"]), 3) == b"ABC"

try:
    recv_exact(FakeSocket([b"A"]), 3)
except ConnectionError:
    pass
else:
    raise AssertionError("Phải phát hiện frame bị cắt")
~~~

Đây là **unit test về framing**, không phải phép đo TCP thực; nó không kiểm thử timing, kernel buffers, firewall hay lỗi network. Tách **parser/transport helpers** giúp xác minh logic trước khi chạy integration test hai tiến trình.

### 16.9. Bảng kiểm thử một protocol length-prefix

| Ca kiểm thử | Dữ liệu / hành vi | Kết quả mong muốn |
| --- | --- | --- |
| Header bị phân mảnh | 4 bytes được đưa tới qua 4 lần `recv` | Parser đọc đủ rồi mới giải mã |
| Payload bị phân mảnh | N bytes được đưa qua nhiều chunks | Parser ghép đủ đúng thứ tự |
| Hai frame liền nhau | Byte stream nối frame A và B | Nhận đúng hai message, không trộn |
| EOF trước header | Đóng kết nối trước 4 bytes | Phân biệt close bình thường với truncated header theo trạng thái |
| EOF giữa payload | Header N nhưng chỉ nhận M < N | Báo truncated message |
| Độ dài quá lớn | N > MAX_FRAME | Từ chối **trước khi cấp phát/đọc N bytes** |
| Payload rỗng | N = 0 | Theo schema: chấp nhận loại thông điệp rỗng hoặc báo lỗi rõ |
| Invalid UTF-8 | Chuỗi bytes không decode được | Lỗi validation, không crash toàn server |
| JSON sai schema | Thiếu `op`, sai kiểu, giá trị quá lớn | Lỗi protocol/validation có mã rõ |
| Peer không gửi tiếp | Header hợp lệ, payload nhỏ giọt | Deadline/cancellation hoạt động |
| Client không đọc response | Server gửi nhiều bytes | Backpressure, limit queue, không OOM |
| Connection reset giữa send | Một phần request đã tới peer | Không retry side effect mù quáng |
| Nhiều clients | Kết nối đồng thời, có client chậm | Không khóa toàn server vô hạn |
| Restart server | Socket cũ, port/state cũ | Cấu hình binding và cleanup đúng |
| Auth fail | Client không có quyền | Từ chối đúng, không lộ nội dung nhạy cảm |

Một parser đúng trên **dữ liệu đã chia nhỏ** thường quan trọng hơn việc “test chạy thành công 100 lần trên localhost”, vì loopback có thể thường gom dữ liệu thuận lợi trong những lần thử, **che giấu lỗi đọc thiếu**.

### 16.10. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Hai process cùng máy có thể dùng một biến local chung.” | Không mặc nhiên; cần IPC/shared memory được cấu hình và đồng bộ. |
| “Socket đồng nghĩa với TCP.” | Socket API hỗ trợ nhiều family/type/protocol, gồm UDP và Unix domain. |
| “Socket luôn dùng IP và port.” | AF_UNIX có thể dùng pathname/namespace khác, không cần IP. |
| “Cổng 8080 định danh một process mãi mãi.” | Một process có nhiều socket, cổng có thể được dùng lại theo thời gian. |
| “`0.0.0.0` là địa chỉ client phải connect.” | Đó thường là địa chỉ wildcard để server bind IPv4. |
| “`127.0.0.1` kết nối máy bất kỳ trong LAN.” | Đây là loopback của network namespace đang dùng. |
| “TCP connect thành công nghĩa server đã xử lý yêu cầu.” | Chỉ biết kết nối transport được thiết lập phù hợp. |
| “`listen(5)` chỉ cho server tổng cộng năm khách hàng.” | Backlog không phải tổng số khách hàng suốt vòng đời. |
| “Mỗi `send` ở TCP tương ứng một `recv`.” | TCP là byte stream không bảo toàn message boundaries. |
| “`recv(n)` sẽ chờ tới đúng n bytes.” | Nó có thể trả ít hơn n; cần vòng đọc đúng theo framing. |
| “`recv` bỗng trả ít bytes tức là TCP làm mất gói.” | Đây là hành vi bình thường của stream, không chứng minh mất dữ liệu. |
| “`sendall` báo xong nghĩa DB đã commit.” | Không. Cần ACK/commit ở tầng ứng dụng. |
| “`b''` luôn là EOF trên mọi socket.” | Với UDP nó có thể là datagram rỗng hợp lệ. |
| “UDP connect tạo TCP handshake.” | Không. Đặt peer mặc định/ràng buộc theo API, không thành TCP connection. |
| “UDP datagram luôn đến đúng thứ tự.” | UDP không bảo đảm ordering hoặc delivery. |
| “UDP nhanh hơn TCP trong mọi tình huống.” | Phụ thuộc protocol bổ sung, payload, mạng, workload và yêu cầu. |
| “Socketpair minh họa một kết nối Internet.” | Thường là IPC nội máy; không cần IP/route tới Internet. |
| “Unix domain socket luôn nhanh hơn TCP loopback.” | Cần benchmark theo payload và OS, không suy tuyệt đối. |
| “Một thread/client là cách scale vô hạn.” | Threads, FD, RAM và scheduling có giới hạn. |
| “Nonblocking socket tự có event loop.” | Phải dùng I/O readiness/completion mechanism và state machine. |
| “Readable event nghĩa chắc có payload khác rỗng.” | Có thể là EOF/lỗi cần xử lý. |
| “`asyncio` nghĩa mã CPU chạy song song nhiều lõi.” | Async I/O là concurrency; CPU parallelism cần cơ chế phù hợp. |
| “Thêm queue vô hạn giải quyết sender nhanh/receiver chậm.” | Tạo nguy cơ OOM; cần backpressure/bounded queue. |
| “`close()` chứng minh peer đã đọc mọi bytes.” | Không; socket/transport/app ACK là các tầng khác nhau. |
| “TIME_WAIT nghĩa process vẫn giữ FD.” | Có thể là state kernel sau close, không đồng nhất FD leak. |
| “TCP keepalive xác nhận nghiệp vụ server đang khỏe.” | Chỉ là cơ chế phát hiện một số kết nối lỗi/idle, không health-check ứng dụng đầy đủ. |
| “Raw TCP tự mã hóa và xác minh peer.” | Cần TLS/authentication đúng khi vượt trust boundary. |
| “TLS làm payload tự có framing JSON.” | TLS bảo vệ bytes; ứng dụng vẫn cần protocol framing/schema. |
| “TLS server certificate hợp lệ đồng nghĩa client có quyền.” | Server auth khác authorization của người gọi. |
| “Gửi JSON qua socket tự bảo đảm exactly once.” | Cần idempotency, durable state, ACK/retry protocol. |
| “HTTP error đồng nghĩa TCP error.” | HTTP status là tầng ứng dụng; TCP vẫn có thể bình thường. |
| “Container A dùng localhost sẽ tới container B.” | Loopback thường riêng theo network namespace. |
| “NAT tự bảo vệ nội dung như TLS.” | NAT dịch địa chỉ/port, không cung cấp mã hóa nội dung. |
| “Packet capture cho biết DB đã commit chưa.” | Thường cần application/database tracing và trạng thái durable. |

### 16.11. Một quy trình review một chương trình socket

Khi review code gửi dữ liệu giữa hai tiến trình, hãy đi qua:

1. **Endpoint rõ:** đúng family, địa chỉ, port/path và namespace?
2. **Protocol rõ:** TCP/UDP/AF_UNIX? Có framing và encoding?
3. **Đúng partial I/O:** đọc đủ, gửi hết, xử lý would-block và EOF?
4. **Giới hạn tài nguyên:** payload, connections, pending bytes, workers?
5. **Timeout/deadline:** connect, read, write, cả request?
6. **Bảo mật:** bind tối thiểu, TLS, xác thực, phân quyền, validate?
7. **Tác dụng phụ:** response mang ý nghĩa commit hay chỉ accepted?
8. **Retry/idempotency:** khi mất response, gửi lại có tạo side effects kép?
9. **Vòng đời:** đóng socket đúng, shutdown/half-close, cleanup child?
10. **Quan sát và test:** phân mảnh, packet loss/reset, slow client, nhiều clients, restart?

Một protocol đơn giản có thể rất tốt nếu **hợp đồng rõ và có kiểm thử biên**. Một protocol có nhiều optimization nhưng không phân biệt **frame bị cắt, EOF và timeout** sẽ khó duy trì và khó tin cậy.

## 17. Bài tập thực hành có hướng dẫn và lời giải

### Bài 1 — Hai tiến trình có cùng biến không?

**Đề:** Process A chạy `counter = 10`; process B cũng chạy `counter = 10`. Process A thực hiện `counter += 1`. Có thể khẳng định biến `counter` trong B tự trở thành 11 không?

**Đáp án:** **không**. Với mô hình process có không gian địa chỉ riêng, hai biến không tự là một đối tượng chung. A cần **gửi thông điệp** cho B, dùng shared memory đã được thiết lập và đồng bộ, hoặc một kênh IPC khác. Nếu muốn B tăng counter đúng một lần cho mỗi yêu cầu, còn cần **protocol và tính đúng khi nhận lại/nhận trùng**.

### Bài 2 — Chọn kiểu socket

**Đề:** Điền lựa chọn phù hợp:

1. Trao đổi luồng byte có thứ tự qua IPv4 giữa hai máy.
2. Trao đổi datagram độc lập qua IPv4.
3. Một service chỉ phục vụ client trên cùng host Unix-like, không cần IP.

**Gợi ý đáp án:**

1. `socket(AF_INET, SOCK_STREAM)` thường chọn TCP.
2. `socket(AF_INET, SOCK_DGRAM)` thường chọn UDP.
3. `socket(AF_UNIX, SOCK_STREAM)` là một lựa chọn, với quyền pathname và môi trường OS phù hợp.

Kiểu socket chỉ là một phần: cần **địa chỉ cụ thể, protocol framing và quyền truy cập** nếu giao tiếp có dữ liệu thật.

### Bài 3 — `0.0.0.0` khác `127.0.0.1`

**Đề:** Server bind `("0.0.0.0", 9000)`. Client cùng máy nên kết nối tới `0.0.0.0:9000` hay `127.0.0.1:9000`? Nếu muốn không cho máy khác truy cập, nên bind thế nào?

**Đáp án:** client cùng máy nên kết nối tới một **địa chỉ local có thể dùng làm đích**, thường là `127.0.0.1:9000` với IPv4. `0.0.0.0` là **wildcard bind**, không phải địa chỉ đích thông thường cho client. Nếu chỉ muốn loopback IPv4, server nên **bind `127.0.0.1`**, và vẫn cân nhắc các quyền/trust boundary của host.

### Bài 4 — Port 0 trong bind

**Đề:** Tại sao các test tích hợp thường dùng `listener.bind(("127.0.0.1", 0))`?

**Đáp án:** để OS chọn một port khả dụng lúc bind, giảm xung đột với port cố định. Sau khi bind, dùng `listener.getsockname()[1]` lấy port thực. Cần **giữ listener còn mở** trong lúc điều phối client; đóng rồi yêu cầu một socket khác bind lại port ấy tạo một **race**.

### Bài 5 — Nhận diện listening socket

**Đề:** Server đã gọi `bind` và `listen`, rồi nhận được:

~~~python
conn, peer = listener.accept()
~~~

Sau đó muốn nhận payload của client này, nên gọi `listener.recv(100)` hay `conn.recv(100)`?

**Đáp án:** **`conn.recv(100)`**. `listener` giữ vai trò chờ **kết nối mới**, còn `conn` là connected socket được accept để trao đổi bytes với peer. Một listener có thể tồn tại song song với **nhiều conn** đã được accept.

### Bài 6 — Một lần send không tương ứng một lần recv

**Đề:** A gửi `b"ABC"` rồi `b"DEF"` trên cùng TCP connection. B gọi `recv(6)`. Có chắc B nhận đúng `b"ABCDEF"` trong một lần không?

**Đáp án:** không. `recv(6)` có thể trả ít hơn 6 bytes, ví dụ `b"AB"`. Nếu B gọi nhiều lần, những bytes được cung cấp theo **thứ tự trong stream** trong điều kiện kết nối hoạt động, nhưng ranh giới của hai lời gọi gửi **không được giữ**.

**Mở rộng:** nếu A cần gửi hai message độc lập, hãy dùng **length-prefix hoặc delimiter có escape**, không chỉ dựa vào hai lời gọi send.

### Bài 7 — Viết một vòng đọc đủ

**Đề:** Hoàn thiện một hàm đọc đúng n bytes từ TCP stream, báo lỗi nếu EOF trước khi đủ.

**Đáp án:**

~~~python
def read_n(sock, n: int) -> bytes:
    if n < 0:
        raise ValueError("n < 0")
    chunks = []
    remaining = n

    while remaining > 0:
        part = sock.recv(remaining)
        if part == b"":
            raise ConnectionError("EOF trước khi đủ n bytes")
        chunks.append(part)
        remaining -= len(part)

    return b"".join(chunks)
~~~

Đây là helper cho **blocking socket** có deadline do caller quản lý; không tự xử lý would-block trên nonblocking socket. Nếu `n=0`, trả `b""` hợp lệ mà không cần đọc.

### Bài 8 — Đọc header length-prefix

**Đề:** Frame bắt đầu bằng bốn bytes big-endian `00 00 04 00` (hex). Payload dài bao nhiêu bytes?

**Giải:** \(\texttt{0x00000400}=4\times256=1024\) bytes. Phía nhận **phải đọc đủ 4-byte header**, rồi đọc **đủ 1024 bytes** theo protocol. Không được lấy một lần `recv(1028)` rồi mặc định có đủ.

### Bài 9 — Độ dài UTF-8

**Đề:** Trong Python:

~~~python
text = "á"
wire = text.encode("utf-8")
~~~

Header length-prefix phải ghi `len(text)` hay `len(wire)` nếu độ dài là **byte length**?

**Đáp án:** phải dùng `len(wire)`. Với ví dụ `"á"` chuẩn, `len(text)==1` nhưng `len(wire)==2`. Một lời gọi recv có thể cắt giữa hai bytes UTF-8; nên **đọc đủ frame rồi decode**.

### Bài 10 — EOF giữa một frame

**Đề:** Header nói payload dài 200 bytes. Server nhận 70 bytes rồi `recv` trả `b""`. Có nên parse 70 bytes thành một message hoàn chỉnh không?

**Đáp án:** **không**. Protocol đã công bố cần 200 bytes, nên đây là **truncated frame**. Server phải báo lỗi/hủy request theo hợp đồng, không lặng lẽ chấp nhận payload thiếu.

Nếu EOF tới **sau khi hoàn tất một frame** và protocol cho phép đóng phiên ở ranh giới đó, đó có thể là kết thúc kết nối hợp lệ; phải xét **trạng thái parser**.

### Bài 11 — Half-close giải quyết deadlock như thế nào?

**Đề:** Client gửi dữ liệu rồi chờ server đọc tới EOF mới xử lý và trả response; server chỉ trả response sau khi đọc EOF. Client cần làm gì nếu vẫn muốn nhận response trên cùng connection?

**Đáp án:** client có thể gọi **`shutdown(socket.SHUT_WR)`** sau khi gửi xong request, để báo EOF trên chiều gửi trong mô hình TCP. Client vẫn có thể đọc chiều nhận. Server đọc hết request, thấy EOF, xử lý rồi gửi response và đóng thích hợp.

Một cách thiết kế khác tốt hơn cho nhiều request/connection là **dùng framing**, không dựa EOF như dấu hết request.

### Bài 12 — TCP EOF khác UDP payload rỗng

**Đề:** Với TCP `conn.recv(4096)` trả `b""`, ứng dụng thường hiểu gì? Với UDP `sock.recvfrom(4096)` trả `(b"", peer)`, có được hiểu tương tự không?

**Đáp án:** ở TCP, `b""` thường báo **end-of-stream phía nhận** sau orderly shutdown của peer (khi không còn bytes chờ đọc). Ở UDP, payload **độ dài 0** là một datagram hợp lệ, **không phải EOF**. Hai transport khác nhau nên điều kiện xử lý khác nhau.

### Bài 13 — UDP có tự retransmit và giữ thứ tự không?

**Đề:** Client gửi ba datagram đánh số 1, 2, 3. Server thấy 1, 3, 2. Có phải OS phá contract UDP?

**Đáp án:** không. UDP không bảo đảm ordering/delivery. Nếu ứng dụng yêu cầu đúng thứ tự và không mất bản ghi, cần xây **sequence numbers, acknowledgment, retry, reorder buffer và congestion control phù hợp**, hoặc chọn transport/protocol đã cung cấp những bảo đảm cần thiết.

### Bài 14 — UDP `connect` có bảo đảm server đang hoạt động?

**Đề:** Một UDP socket gọi `connect(("127.0.0.1", 9012))` và không báo lỗi. Có thể kết luận một UDP server ở cổng đó đã trả lời không?

**Đáp án:** không. UDP `connect` đặt **địa chỉ peer mặc định/ràng buộc theo API**, không thực hiện handshake kiểu TCP với một server đang `accept`. Việc gửi/nhận có thể báo lỗi về sau hoặc timeout; một datagram ACK cấp ứng dụng mới có ý nghĩa trả lời theo protocol.

### Bài 15 — Chọn AF_UNIX hay TCP loopback

**Đề:** Một chương trình desktop và một service helper chỉ cần nói chuyện trong cùng một máy Unix-like. Chúng có nên dùng Internet public IP không? Nêu hai lựa chọn và đánh đổi.

**Gợi ý đáp án:** có thể dùng **AF_UNIX stream socket** với pathname/permissions, hoặc **TCP loopback** để tận dụng API tương tự khi sau này chuyển sang nhiều máy. AF_UNIX có thể cho phép peer credentials/FD passing trên nền tảng thích hợp; TCP loopback dùng IP/port và có thể dễ triển khai xuyên máy hơn. Cả hai phải có **protocol framing, giới hạn, lifecycle và quyền truy cập** phù hợp.

### Bài 16 — socketpair và vòng đời process

**Đề:** Parent dùng `socketpair`, rồi `fork`; cả parent và child đều giữ cả hai FD mà không đóng những đầu không cần thiết. Có thể có vấn đề gì?

**Đáp án:** giữ FD dư có thể khiến **EOF/close đến muộn**, làm kênh không đóng như bên kia mong đợi; còn tiêu tốn descriptors và làm ownership khó hiểu. Mỗi process nên **đóng đầu không sử dụng**, quy định rõ ai sở hữu endpoint và parent cần `waitpid` thu trạng thái child khi phù hợp.

### Bài 17 — Một slow client làm server tuần tự bị tắc

**Đề:** Server chỉ có một thread: `accept` một client rồi `recv` chờ đến khi client gửi request; client đó không gửi byte nào. Client B có thể phải chờ vì sao?

**Đáp án:** thread server đang **block trên conn của A**, nên không quay lại accept/xử lý B, dù OS có thể đã nhận handshake và để B trong accept queue. Có thể dùng **bounded worker pool, nonblocking I/O/selectors/async** và timeout, đồng thời giới hạn số kết nối idle.

### Bài 18 — Backpressure và hàng đợi tăng

**Đề:** Producer tạo 30.000 messages/s, network consumer chỉ gửi được 8.000 messages/s, và queue chưa giới hạn. Sau 10 giây, số message tồn đọng tăng khoảng bao nhiêu nếu tốc độ không đổi? Nếu mỗi message trung bình 200 bytes, riêng payload chiếm bao nhiêu bộ nhớ?

**Giải:**

\[
\Delta q=(30{,}000-8{,}000)\times10
=220{,}000\text{ messages}.
\]

\[
\text{Payload bytes}
=220{,}000\times200
=44{,}000{,}000\text{ bytes}\approx44\ \mathrm{MB}.
\]

Đây là **chỉ payload**, chưa tính object/queue overhead. Nếu duy trì tốc độ ấy, RAM tăng liên tục. Cần **bounded queue, backpressure hoặc chính sách từ chối/lưu bền**.

### Bài 19 — Tính bandwidth–delay product

**Đề:** Đường truyền có bandwidth hữu hiệu 100 Mbit/s và RTT 100 ms. Tính BDP theo bytes. Một giới hạn outstanding data chỉ 10.000 bytes có khả năng dùng hết bandwidth trong mô hình đơn giản này không?

**Giải:**

\[
\mathrm{BDP}
=\frac{100{,}000{,}000}{8}\times0{,}1
=1{,}250{,}000\text{ bytes}.
\]

Giới hạn 10.000 bytes nhỏ hơn BDP **125 lần**, nên nếu transport không có cơ chế khác cho phép thêm dữ liệu outstanding, nó **khó sử dụng hết bandwidth tiềm năng** theo mô hình đơn giản. Trong thực tế còn phụ thuộc congestion window, receive window, TCP stack và path.

### Bài 20 — TLS khác TCP và HTTP

**Đề:** Client gọi `socket.create_connection(("example.com", 443))` rồi gửi thẳng bytes `b"GET / HTTP/1.1..."` mà không thực hiện TLS handshake. Có thể kỳ vọng một HTTPS server bình thường sẽ xử lý đúng không?

**Đáp án:** **không**. Kết nối TCP tới cổng 443 chưa có nghĩa đã thiết lập **TLS session**. Một HTTPS server thông thường mong TLS handshake trước khi đọc HTTP request trong phiên bảo mật. Client cần **TLS library** với certificate/hostname verification đúng; sau đó mới gửi request HTTP đúng giao thức.

### Bài 21 — Localhost và network namespace

**Đề:** Service B bind `127.0.0.1:8000` bên trong container B. Client trong container A gọi `connect(("127.0.0.1", 8000))`. Vì sao có thể bị connection refused dù hai container trên cùng host?

**Đáp án:** `127.0.0.1` trong container A thường là **loopback của network namespace A**, không trỏ tới B. Cần một **địa chỉ/service name và route trong mạng container** phù hợp, đồng thời server B phải bind interface có thể được truy cập từ mạng ấy nếu đây là chủ đích thiết kế. Không tự thay mọi bind bằng `0.0.0.0` trên production mà chưa xét bảo mật.

### Bài 22 — Retry sau khi mất response

**Đề:** Client gửi `create_order`, server tạo đơn và commit DB, nhưng kết nối TCP reset trước khi client nhận response. Client retry nguyên yêu cầu. Điều gì có thể xảy ra và giải quyết thế nào?

**Đáp án:** server có thể tạo **đơn thứ hai**, vì lần đầu đã commit dù client không nhận response. Thiết kế API với **idempotency key duy nhất cho yêu cầu logic**, durable mapping từ key tới kết quả/trạng thái, transaction hoặc cơ chế deduplication phù hợp. Khi timeout, client có thể truy vấn trạng thái của key trước khi gửi lại. TCP retransmission không giải quyết **giao dịch nghiệp vụ**.

### Bài 23 — Phân loại lỗi theo tầng

**Đề:** Ba tình huống:

1. Không có server nào listen ở `127.0.0.1:9011`, client connect bị refused.
2. Server TCP đã accept, nhưng client gửi JSON sai schema, server trả error.
3. Server HTTP trả status 404, nhưng client nhận response bình thường.

Tình huống nào chứng minh TCP socket đang hoạt động ở thời điểm lỗi?

**Đáp án:** ở **(2)**, TCP connection đã được accept và server trả error protocol; ở **(3)**, client đã nhận HTTP response qua transport thích hợp nên transport hoạt động cho trao đổi đó. Tình huống **(1)** là lỗi thiết lập TCP. Không được gọi (2) hay (3) là lỗi **TCP connection refused** chỉ vì kết quả nghiệp vụ không thành công.

### Bài 24 — Thiết kế protocol giữa hai tiến trình có lỗi mạng

**Đề:** Một process A gửi việc xử lý số liệu cho process B qua TCP. Mỗi việc có thể mất 30 giây, kết quả phải không bị xử lý trùng khi client retry. B có thể restart giữa chừng. Hãy đề xuất ít nhất tám điều khoản hợp đồng.

**Gợi ý lời giải:**

1. **Endpoint và quyền truy cập:** địa chỉ cấu hình, TLS/authentication nếu vượt trust boundary.
2. **Framing và encoding:** length-prefix có giới hạn, UTF-8/JSON hoặc schema binary thích hợp.
3. **Protocol version:** xử lý thay đổi schema giữa client và server.
4. **Request ID/idempotency key:** mỗi việc logic có một ID bền.
5. **Validation:** kiểm tra kiểu/range/kích thước trước khi chạy.
6. **Response trạng thái:** phân biệt accepted, running, completed và failed.
7. **Durable state:** B lưu trạng thái và kết quả theo ID trước khi cam kết đã hoàn tất.
8. **Timeout/deadline:** client không cần giữ một TCP connection mở vô hạn để biết kết quả.
9. **Retry/backoff:** retry có giới hạn và tra trạng thái theo ID, không gửi tác vụ mới không kiểm soát.
10. **Concurrency/backpressure:** worker pool/queue có giới hạn, có cơ chế từ chối khi quá tải.
11. **Crash recovery:** sau restart, B khôi phục job dở dang và tránh tác dụng phụ trùng.
12. **Observability:** request ID trong log/tracing, metrics và kiểm thử lỗi giữa các bước.

Một thiết kế điển hình dùng **`submit(job_id, payload)` trả accepted**, rồi client **`get_status(job_id)`** hoặc nhận một event/callback theo contract. TCP duy trì bytes trong một phiên khi kết nối hoạt động, nhưng **không lưu vĩnh viễn trạng thái job** sau restart; đó là việc của application/storage.

### 17.1. Một bài kiểm tra tư duy ngắn

Không cần thuộc lòng từng API để giải thích những trường hợp sau:

**“Client `sendall` xong rồi server không phản hồi.”**  
Có thể server chưa đọc, đang parse thiếu frame, block vì chờ EOF, bận xử lý DB, bị queue overload hoặc kết nối/lỗi ở một tầng khác. Phải xác định **trạng thái protocol và deadline**.

**“Hai chương trình cùng máy nhưng không kết nối được localhost.”**  
Kiểm tra server bind đúng IP/port, IPv4/IPv6, network namespace, quyền, việc server đã listen, và URL/protocol có đúng không.

**“UDP nhận `b''`.”**  
Có thể là **datagram rỗng hợp lệ**, không phải dấu EOF TCP.

**“TCP client mất response nhưng DB có dữ liệu mới.”**  
Một giao dịch đã commit không bị đảo vì response mất; cần **idempotency và xác minh trạng thái**.

**“Server chỉ dùng một thread và phục vụ chậm khi một client im lặng.”**  
Một thao tác blocking có thể giữ thread; cần **timeout, worker limits, multiplexing và backpressure**.

**“Một listening port có hai mươi clients.”**  
Không có gì mâu thuẫn: server có **một listener** và nhiều **accepted sockets**, phân biệt theo endpoint tuples.

## 18. Tổng kết và quy tắc thiết kế

### 18.1. Mười ý tưởng cốt lõi

**Một — Socket là một giao diện giao tiếp, không đồng nghĩa TCP.** Một socket kết nối một tiến trình với cơ chế I/O của hệ điều hành; kiểu địa chỉ và transport quyết định nó là TCP stream, UDP datagram, AF_UNIX hay dạng khác.

**Hai — Endpoint và process không phải cùng một khái niệm.** Một process có thể có nhiều sockets; server một port có thể có nhiều TCP connections; PID và port không phải ID nghiệp vụ bền.

**Ba — Server TCP cần listener và accepted sockets.** Chuỗi `socket → bind → listen → accept` tạo cơ chế đón kết nối, còn `send/recv` ứng dụng thường dùng **connected socket** cho từng peer.

**Bốn — TCP truyền luồng byte, không tự chia message.** `recv(n)` có thể trả ít hơn n; nhiều `send` có thể được đọc thành một hoặc nhiều chunks. Protocol phải có **framing**.

**Năm — UDP giữ ranh giới datagram nhưng không bảo đảm delivery/order.** UDP có thể được dùng bởi protocol phức tạp như QUIC, nhưng **các cơ chế bổ sung không xuất hiện tự động trong UDP socket thô**.

**Sáu — IPC nội máy có nhiều lựa chọn.** Pipe, Unix domain socket, socketpair và shared memory có chi phí, quyền, framing và đồng bộ khác nhau. Không phải cứ “cùng máy” là hai biến của hai process trở thành một.

**Bảy — Blocking/nonblocking là lựa chọn kiến trúc I/O.** Nonblocking cần event loop/state machine và xử lý partial writes; nhiều threads/processes cũng phải có giới hạn tài nguyên.

**Tám — Flow control và backpressure không được bỏ qua.** Client đọc chậm hoặc network nghẽn có thể làm outgoing queues phình to; cần bounded buffers, deadline và cách giảm tốc producer.

**Chín — Transport success khác business success.** Kết nối thành công, `sendall` xong hoặc TCP ACK không khẳng định server đã parse/commit. Retry an toàn cần **idempotency và durable state**.

**Mười — Bảo mật và vận hành là trách nhiệm nhiều lớp.** Socket raw không mã hóa/xác thực; TLS, authorization, input validation, resource quotas và logging/tracing phải phù hợp threat model và hệ điều hành.

### 18.2. Bảng quyết định nhanh

| Nhu cầu | Lựa chọn khởi đầu có thể hợp lý | Kiểm tra thêm |
| --- | --- | --- |
| Hai tiến trình cùng host trao đổi request/response | AF_UNIX stream hoặc TCP loopback | Quyền truy cập, framing, lifecycle |
| Hai máy trao đổi dữ liệu theo thứ tự và có kiểm soát mất gói | TCP | Timeout, message boundary, TLS nếu cần |
| Truyền datagram nhỏ với protocol retry riêng | UDP | Loss, ordering, MTU, security |
| Nhiều clients và phần lớn thời gian chờ I/O | Async I/O / selectors / bounded workers | Deadline, backpressure, CPU-bound tasks |
| Truyền dữ liệu rất lớn trong cùng host | Shared memory hoặc cơ chế ít copy thích hợp | Đồng bộ, ownership, crash recovery |
| Công việc phải tồn tại sau khi process B restart | Durable queue hoặc storage-backed job protocol | ACK, idempotency, retry, retention |
| Giao diện public HTTP | HTTP framework + TLS đúng | Auth, rate limiting, proxy/load balancer |
| Kết nối tới database | Driver/connection pool đúng protocol | Transactions, pool limits, disconnect/retry |
| Yêu cầu đóng phiên sau khi gửi xong dữ liệu một chiều | Framing hoặc TCP half-close theo protocol | EOF, lỗi giữa frame, response |

Không có dòng nào trong bảng là “mặc định an toàn hoàn toàn”. Mỗi lựa chọn vẫn cần kiểm chứng theo OS, cấu hình, dữ liệu và yêu cầu thực tế.

### 18.3. Checklist hoàn thành một giao thức giữa hai tiến trình

1. **Chọn transport và address family** đúng môi trường: TCP/UDP/AF_UNIX.
2. **Ghi rõ endpoint** và cách cấu hình IP, port, hostname/path; phân biệt localhost với network namespace.
3. **Định nghĩa bytes trên dây:** schema, encoding, version, byte order.
4. **Định nghĩa framing:** fixed length, delimiter, length-prefix hoặc quy tắc khác.
5. **Giới hạn kích thước/độ sâu** trước khi cấp phát và parse.
6. **Xử lý partial send/recv** và EOF/truncated frame theo đúng transport.
7. **Phân biệt lỗi:** DNS, connect, TLS, timeout, parse, auth, ứng dụng và DB.
8. **Bảo đảm security:** bind tối thiểu, TLS/peer validation, authentication và authorization.
9. **Quản lý concurrency:** worker pool/async, một writer per connection hoặc khóa gửi frame.
10. **Có deadline và backpressure:** không queue vô hạn, không chờ vô hạn client chậm.
11. **Định nghĩa ACK/commit:** accepted khác completed; retry có idempotency nếu có tác dụng phụ.
12. **Quản lý lifecycle:** close/half-close, cleanup handles, dừng listener, xử lý restart.
13. **Kiểm thử lỗi có chủ đích:** chia nhỏ bytes, EOF giữa frame, reset, tải cao, DNS/namespace, auth fail.
14. **Quan sát được:** request ID, logs, latency, queue depth, errors; tránh ghi dữ liệu nhạy cảm.

### 18.4. Kết luận

Một **socket** tạo ra điểm cuối để hai tiến trình trao đổi dữ liệu qua hệ điều hành, trong cùng máy hoặc qua mạng. **TCP** cung cấp một luồng byte theo thứ tự với cơ chế truyền lại/kiểm soát luồng, nhưng **không bảo toàn ranh giới thông điệp**; **UDP** cung cấp datagram với những cam kết khác; **Unix domain socket** giúp giao tiếp nội máy không cần địa chỉ IP. Muốn hai chương trình hiểu nhau, chúng phải thống nhất **địa chỉ, giao thức, framing, encoding, loại yêu cầu và cách xử lý lỗi**.

Lập trình socket đúng không dừng ở việc gọi `connect` và `send`. Một ứng dụng thực phải **đọc đủ bytes, kiểm tra giới hạn, xử lý EOF/partial I/O, quản lý thời gian chờ và backpressure**, đồng thời hiểu việc chấp nhận kết nối là khác với thực hiện công việc. Khi kết quả có tác dụng phụ, dữ liệu **đã gửi** không đồng nghĩa dữ liệu **đã được commit**; cần trạng thái bền và idempotency để xử lý retry/crash.

Từ tầng socket, ta thấy mối liên hệ trực tiếp giữa **mạng và Internet** với các nền tảng khoa học máy tính: **biểu diễn thông tin thành bytes, thuật toán parser, cấu trúc dữ liệu và bộ đệm, mô hình thực thi tiến trình/hệ điều hành, đồng thời, tính đúng chương trình, giao dịch cơ sở dữ liệu và thiết kế hệ thống phân tán**. Khi biết phân biệt **điểm cuối, kết nối, luồng byte, thông điệp và kết quả nghiệp vụ**, người học có thể xây dựng những chương trình trao đổi dữ liệu **đúng, bảo mật và có khả năng phục hồi trước lỗi mạng**.
