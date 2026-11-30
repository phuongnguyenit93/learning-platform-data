# Vòng đời socket: tạo, bind, listen, accept, connect và close

## Socket là gì và vì sao cần một vòng đời?

Trong lập trình mạng, chương trình cần một giao diện để gửi và nhận dữ liệu qua hệ điều hành. **Socket** là điểm cuối giao tiếp do hệ điều hành cung cấp cho chương trình. Chương trình tạo socket, cấu hình địa chỉ và kiểu giao tiếp, sau đó dùng các thao tác đọc/ghi để trao đổi dữ liệu với một điểm cuối khác.

Socket thường được nhận diện qua một bộ thông tin gồm họ địa chỉ, kiểu socket, giao thức và địa chỉ đầu cuối. Với TCP/IP, địa chỉ đầu cuối thường gồm địa chỉ IP và cổng (*port*). Ví dụ, **192.0.2.10:443** biểu diễn một dịch vụ ở IP **192.0.2.10**, cổng **443**. Địa chỉ IP giúp định vị giao diện mạng; cổng giúp hệ điều hành phân phối dữ liệu đến đúng socket hoặc dịch vụ trên máy đó.

Socket không tự định nghĩa ý nghĩa của dữ liệu ứng dụng. TCP cung cấp luồng byte tin cậy và có thứ tự; UDP cung cấp các datagram độc lập. HTTP, DNS, giao thức trò chơi hoặc giao thức riêng của ứng dụng được xây dựng ở các tầng phía trên. Vì vậy, tạo được socket mới chỉ là bước thiết lập kênh truyền, chương trình vẫn cần thống nhất định dạng thông điệp và cách xử lý dữ liệu.

Một vòng đời TCP phổ biến có hai vai trò:

- **Máy chủ (server):** tạo socket, gắn socket với địa chỉ cục bộ bằng **bind**, chuyển socket sang trạng thái chờ kết nối bằng **listen**, nhận từng kết nối bằng **accept**, trao đổi dữ liệu rồi đóng socket kết nối.
- **Máy khách (client):** tạo socket, chủ động kết nối đến địa chỉ máy chủ bằng **connect**, trao đổi dữ liệu rồi đóng socket.

Các lời gọi này thường được thể hiện bằng API Berkeley sockets trên hệ thống Unix-like và được hỗ trợ với khác biệt nhất định trên Windows Winsock. Trong Python, mô-đun **socket** cung cấp giao diện mức cao hơn cho cùng các khái niệm.

## Hai vai trò và hai loại socket trong TCP server

Một máy chủ TCP thường có ít nhất hai loại socket với nhiệm vụ khác nhau:

1. **Socket lắng nghe (listening socket):** được tạo, gắn địa chỉ và đưa vào trạng thái lắng nghe. Nó tiếp nhận yêu cầu kết nối mới.
2. **Socket kết nối (connected socket):** được trả về từ **accept** khi một kết nối được chấp nhận. Nó đại diện cho một phiên giao tiếp cụ thể với một máy khách.

Sự phân biệt này rất quan trọng. **accept** không biến socket lắng nghe thành socket dành riêng cho một máy khách. Socket lắng nghe vẫn tồn tại để nhận kết nối tiếp theo; socket mới trả về từ **accept** được dùng để gửi và nhận dữ liệu với máy khách vừa kết nối.

~~~mermaid
flowchart TD
    S["Socket lắng nghe của server"] --> A["accept()"]
    A --> C1["Socket kết nối với client A"]
    A --> C2["Socket kết nối với client B"]
    A --> C3["Socket kết nối với client C"]
    C1 --> X1["Trao đổi dữ liệu rồi close"]
    C2 --> X2["Trao đổi dữ liệu rồi close"]
    C3 --> X3["Trao đổi dữ liệu rồi close"]
    S --> A
~~~

Một máy chủ có thể xử lý các socket kết nối theo kiểu tuần tự, tạo một luồng hoặc tiến trình cho mỗi kết nối, hoặc dùng mô hình bất đồng bộ/sự kiện. Dù chọn mô hình nào, socket lắng nghe vẫn có nhiệm vụ nhận kết nối mới, còn mỗi socket kết nối quản lý dữ liệu của một phiên cụ thể.

## Vòng đời phía máy chủ: socket → bind → listen → accept

### 1. socket() — tạo socket

Chương trình gọi **socket()** để yêu cầu hệ điều hành tạo một socket và trả về một định danh để sử dụng ở các lời gọi tiếp theo. Trên POSIX, định danh thường là một số nguyên gọi là *file descriptor*. Trên Windows, Winsock dùng kiểu **SOCKET**.

Lời gọi có ba tham số khái niệm:

- **Họ địa chỉ (address family):** xác định loại địa chỉ, chẳng hạn **AF_INET** cho IPv4, **AF_INET6** cho IPv6 hoặc **AF_UNIX** cho giao tiếp cục bộ trên hệ thống hỗ trợ.
- **Kiểu socket (socket type):** **SOCK_STREAM** thường dùng với TCP; **SOCK_DGRAM** thường dùng với UDP.
- **Giao thức:** chỉ rõ giao thức cụ thể; giá trị **0** thường yêu cầu hệ điều hành chọn giao thức mặc định phù hợp với họ địa chỉ và kiểu socket.

Ví dụ trong Python:

~~~python
import socket

server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
~~~

Lệnh trên tạo socket TCP dùng IPv4. Ở thời điểm này, chương trình chưa yêu cầu socket lắng nghe trên một cổng cụ thể và cũng chưa có kết nối đến máy khách.

Việc tạo socket có thể thất bại do hết tài nguyên hệ thống, tham số không hợp lệ hoặc giao thức không được hỗ trợ. Chương trình cần kiểm tra lỗi ngay sau lời gọi tạo socket và giải phóng tài nguyên đã tạo nếu các bước sau thất bại.

### 2. bind() — gắn socket với địa chỉ cục bộ

**bind()** gắn socket với một địa chỉ cục bộ, thường gồm địa chỉ IP của giao diện mạng và số cổng. Máy chủ thường cần **bind** để công bố địa chỉ mà máy khách có thể kết nối đến.

Ví dụ:

~~~python
server_socket.bind(("127.0.0.1", 5000))
~~~

Địa chỉ **127.0.0.1** là loopback IPv4, chỉ dùng để giao tiếp trong cùng máy. Máy khác trong mạng không thể kết nối tới địa chỉ loopback này. Để dịch vụ nhận kết nối qua các giao diện IPv4 của máy, máy chủ có thể bind vào **0.0.0.0**; để chỉ nhận ở một giao diện cụ thể, hãy bind vào địa chỉ IP của giao diện đó.

Một số khái niệm cần phân biệt:

- **Địa chỉ cụ thể:** giới hạn socket ở một giao diện/IP cục bộ.
- **Địa chỉ wildcard:** **0.0.0.0** trong IPv4 biểu thị mọi giao diện IPv4 cục bộ; **::** là địa chỉ wildcard IPv6. Hành vi nhận cả IPv4 qua socket IPv6 phụ thuộc cấu hình hệ điều hành.
- **Cổng cố định:** thường được dùng cho dịch vụ máy chủ để máy khách biết nơi kết nối.
- **Cổng tạm thời (ephemeral port):** hệ điều hành có thể tự chọn cổng phù hợp khi chương trình bind cổng **0**, hoặc khi socket máy khách kết nối mà chưa bind địa chỉ cục bộ trước.

**bind()** có thể thất bại nếu cổng đã được tiến trình khác sử dụng theo quy tắc của hệ điều hành, địa chỉ không thuộc máy cục bộ, chương trình không có quyền dùng cổng đó hoặc cấu hình địa chỉ không hợp lệ. Lỗi **EADDRINUSE** thường báo địa chỉ/cổng đang được sử dụng.

Một số máy chủ thiết lập tùy chọn socket trước khi bind, ví dụ:

~~~python
server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
~~~

**SO_REUSEADDR** có thể hỗ trợ khởi động lại dịch vụ trong một số tình huống liên quan đến việc tái sử dụng địa chỉ. Quy tắc cụ thể khác nhau giữa hệ điều hành; tùy chọn này không có nghĩa nhiều tiến trình bất kỳ đều có thể cùng bind một cặp IP/cổng. **SO_REUSEPORT** là tùy chọn khác, có hành vi và mức hỗ trợ riêng theo nền tảng.

### 3. listen() — chuyển socket TCP sang trạng thái chờ kết nối

Sau khi bind, máy chủ gọi **listen()** để đánh dấu socket TCP là socket thụ động, sẵn sàng nhận yêu cầu kết nối đến.

~~~python
server_socket.listen(5)
~~~

Tham số backlog là gợi ý/giới hạn liên quan đến hàng đợi kết nối đang chờ ứng dụng chấp nhận. Cách hệ điều hành diễn giải, giới hạn tối đa và việc quản lý các hàng đợi kết nối chưa hoàn tất hoặc đã hoàn tất phụ thuộc nền tảng. Backlog không phải là số lượng máy khách tối đa mà ứng dụng có thể phục vụ trong toàn bộ thời gian chạy.

Sau **listen**, socket ở trạng thái chờ. Nó chưa đại diện cho một phiên dữ liệu với máy khách cụ thể. Máy chủ có thể tiếp tục gọi **accept()** để lấy các kết nối đang chờ.

**listen()** áp dụng cho socket kiểu hướng kết nối như TCP. UDP không có quy trình **listen** và **accept** theo mô hình này vì UDP không thiết lập kết nối truyền tải như TCP.

### 4. accept() — nhận một kết nối đến

**accept()** lấy một yêu cầu kết nối đang chờ trên socket lắng nghe. Với socket ở chế độ blocking mặc định, lời gọi thường chờ cho đến khi có kết nối hoặc xảy ra lỗi.

~~~python
client_socket, client_address = server_socket.accept()
~~~

Kết quả gồm:

- **client_socket:** socket mới dùng để trao đổi dữ liệu với máy khách vừa được chấp nhận.
- **client_address:** địa chỉ của phía máy khách, thường gồm IP và cổng nguồn.

Socket lắng nghe vẫn mở sau khi **accept** trả về. Máy chủ dùng socket mới để giao tiếp với máy khách và tiếp tục gọi **accept** trên socket lắng nghe để nhận phiên khác.

Một vòng lặp máy chủ cơ bản:

~~~python
while True:
    client_socket, client_address = server_socket.accept()
    print("Ket noi tu:", client_address)

    # Xu ly du lieu tren client_socket.
    client_socket.close()
~~~

Đây là dạng tuần tự: máy chủ chỉ xử lý kết nối tiếp theo sau khi xử lý xong kết nối hiện tại. Trong ứng dụng thật, nếu xử lý một kết nối lâu, máy chủ có thể tạo luồng/tiến trình hoặc đưa socket vào bộ điều phối sự kiện để phục vụ nhiều máy khách đồng thời.

**accept()** có thể bị gián đoạn bởi tín hiệu hoặc trả lỗi nếu socket đã đóng, hàng đợi không còn hợp lệ hay tài nguyên hệ thống cạn. Với socket không blocking, nếu chưa có kết nối sẵn sàng, lời gọi có thể trả lỗi tương đương **EAGAIN** hoặc **EWOULDBLOCK** thay vì chờ.

## Vòng đời phía máy khách: socket → connect

### 5. connect() — chủ động kết nối đến máy chủ

Máy khách tạo socket cùng họ địa chỉ và kiểu giao tiếp tương thích với dịch vụ đích, sau đó gọi **connect()** với địa chỉ máy chủ.

~~~python
client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client_socket.connect(("127.0.0.1", 5000))
~~~

Với TCP blocking, **connect()** thường chỉ trả về thành công sau khi quá trình thiết lập kết nối TCP hoàn tất. Nếu máy chủ không lắng nghe, máy khách có thể nhận lỗi từ chối kết nối (**ECONNREFUSED**). Nếu máy chủ hoặc đường mạng không phản hồi trong thời hạn, kết nối có thể hết thời gian chờ (**ETIMEDOUT**). Các lỗi cụ thể còn phụ thuộc hệ điều hành và trạng thái mạng.

Nếu chương trình chưa gọi **bind()** ở phía máy khách, hệ điều hành thường tự chọn địa chỉ cục bộ và cổng nguồn phù hợp. Cặp địa chỉ/cổng nguồn này cùng địa chỉ/cổng đích giúp phân biệt kết nối TCP. Một kết nối TCP thường được nhận diện bởi bộ bốn địa chỉ nguồn, cổng nguồn, địa chỉ đích và cổng đích, cùng giao thức vận chuyển.

### TCP thiết lập kết nối như thế nào?

TCP thường dùng bắt tay ba bước (*three-way handshake*) để đồng bộ trạng thái kết nối:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN
    S->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: Kết nối TCP được thiết lập
~~~

1. Máy khách gửi **SYN** để yêu cầu mở kết nối và thông báo số thứ tự ban đầu.
2. Máy chủ phản hồi **SYN + ACK**, xác nhận yêu cầu và thông báo số thứ tự của phía máy chủ.
3. Máy khách gửi **ACK** để xác nhận phản hồi. Hai bên có thể bắt đầu trao đổi dữ liệu.

**connect()** là lời gọi API ở phía chương trình; bắt tay TCP là hoạt động của giao thức mạng do ngăn xếp TCP/IP trong hệ điều hành thực hiện. Chương trình không cần tự tạo từng gói SYN/ACK khi dùng socket TCP thông thường.

Với socket không blocking, **connect()** có thể trả về ngay khi quá trình kết nối còn đang diễn ra, thường với trạng thái **EINPROGRESS** trên POSIX. Chương trình cần đợi socket sẵn sàng theo cơ chế **select**, **poll**, **epoll**, **kqueue** hoặc API tương ứng, rồi kiểm tra kết quả kết nối bằng tùy chọn **SO_ERROR**. Việc socket báo sẵn sàng ghi trong trường hợp này không tự nó bảo đảm kết nối thành công.

## Trao đổi dữ liệu sau khi kết nối

Sau khi **accept()** hoặc **connect()** thành công, hai đầu dùng socket kết nối để gửi và nhận dữ liệu. Với API mức thấp, các thao tác phổ biến là **send()** và **recv()**; trong Python có **send()**, **sendall()** và **recv()**.

~~~python
client_socket.sendall(b"Xin chao")
data = client_socket.recv(1024)
~~~

Có một đặc điểm quan trọng: **TCP là luồng byte, không phải giao thức giữ ranh giới từng thông điệp**. Một lần gọi **send()** ở phía gửi không tương ứng bắt buộc với đúng một lần **recv()** ở phía nhận. Dữ liệu có thể được chia thành nhiều đoạn hoặc nhiều lần gửi có thể được nhận chung trong một lần đọc. **recv(1024)** có nghĩa là đọc tối đa 1024 byte hiện có theo điều kiện của socket, không phải chờ đủ 1024 byte.

Ứng dụng phải tự định nghĩa cách phân định thông điệp (*message framing*), ví dụ:

- kết thúc thông điệp bằng ký tự xuống dòng;
- dùng trường độ dài cố định ở đầu thông điệp;
- dùng kích thước bản ghi cố định;
- dùng dấu phân cách có cơ chế escape phù hợp.

**send()** có thể chỉ gửi được một phần dữ liệu được yêu cầu, vì vậy chương trình mức thấp phải lặp đến khi gửi hết hoặc gặp lỗi. Python **sendall()** hỗ trợ gửi toàn bộ bộ đệm hoặc phát sinh ngoại lệ. Ở phía nhận, chương trình cũng cần lặp để thu thập đủ một thông điệp theo quy ước đã chọn.

Với TCP, khi **recv()** trả về **b""** trong Python (hoặc trả về **0** trong API POSIX), điều đó báo phía bên kia đã đóng hướng gửi một cách có trật tự và không còn dữ liệu nào đang chờ đọc. Đây là dấu hiệu kết thúc luồng, không phải một thông điệp rỗng do ứng dụng gửi.

## close() và kết thúc kết nối

### 6. close() — giải phóng socket

Khi không còn cần socket, chương trình đóng nó để giải phóng định danh và tài nguyên liên quan.

~~~python
client_socket.close()
~~~

Với máy chủ, thường có hai thao tác đóng riêng:

- đóng socket kết nối sau khi xử lý xong một máy khách;
- đóng socket lắng nghe khi dịch vụ dừng và không cần nhận kết nối mới nữa.

Trong ví dụ Python dùng **with**, socket sẽ được đóng khi thoát khỏi khối **with**, kể cả khi có ngoại lệ được truyền ra ngoài. Cách quản lý tài nguyên này giúp giảm nguy cơ quên đóng socket.

Đóng socket TCP thường khởi động quy trình đóng kết nối có trật tự của TCP. TCP có thể gửi các byte dữ liệu còn trong bộ đệm trước khi gửi FIN để báo không còn dữ liệu theo hướng đó. Phía nhận đọc hết dữ liệu rồi nhận EOF. Quá trình đóng TCP có thể tiếp tục ở các trạng thái giao thức sau khi chương trình đã gọi **close**; vì vậy, việc đóng định danh ở chương trình và việc kết thúc mọi trạng thái TCP trong mạng là hai khái niệm liên quan nhưng không đồng nhất.

### shutdown() khác close() như thế nào?

**shutdown()** cho phép tắt một hoặc cả hai hướng giao tiếp của socket đã kết nối:

- **SHUT_RD:** ngừng nhận dữ liệu;
- **SHUT_WR:** ngừng gửi dữ liệu; với TCP, phía bên kia sẽ được báo kết thúc hướng gửi sau khi dữ liệu đã xếp hàng được xử lý;
- **SHUT_RDWR:** ngừng cả hai hướng.

**shutdown()** không thay thế việc **close()** để giải phóng socket. Chương trình có thể dùng **shutdown(SHUT_WR)** khi đã gửi xong yêu cầu nhưng vẫn muốn tiếp tục đọc phản hồi, sau đó gọi **close()** khi hoàn tất.

Một bên đóng hướng gửi không nhất thiết làm mất ngay dữ liệu ở hướng ngược lại. TCP hỗ trợ đóng một nửa (*half-close*), nhờ đó hai phía có thể kết thúc việc gửi độc lập. Ứng dụng cần quy định rõ bên nào gửi dấu kết thúc và khi nào kết thúc phiên.

Khi đóng kết nối, một số trạng thái TCP như **TIME_WAIT** có thể tồn tại trong ngăn xếp mạng một khoảng thời gian để xử lý các gói tin đến muộn và bảo đảm kết nối cũ kết thúc an toàn. Đây là trạng thái của TCP, không phải một socket ứng dụng mới mà chương trình cần gọi **accept()** để nhận.

## Ví dụ hoàn chỉnh: TCP echo server và client bằng Python

Ví dụ dưới đây dùng giao thức dòng đơn giản: máy khách gửi một dòng kết thúc bằng **\n**; máy chủ trả lại một dòng phản hồi. **makefile()** tạo giao diện đọc/ghi theo dòng trên socket, giúp ví dụ thể hiện rõ ranh giới thông điệp ở tầng ứng dụng.

Chạy máy chủ trước:

~~~python
# server.py
import socket

HOST = "127.0.0.1"
PORT = 5000

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(5)
    print(f"Server dang lang nghe tai {HOST}:{PORT}")

    while True:
        conn, peer = listener.accept()
        print("Chap nhan ket noi tu", peer)

        with conn:
            with conn.makefile("rwb") as stream:
                line = stream.readline()
                if line:
                    stream.write(b"Server da nhan: " + line)
                    stream.flush()
~~~

Sau đó chạy máy khách trong một terminal khác:

~~~python
# client.py
import socket

HOST = "127.0.0.1"
PORT = 5000

with socket.create_connection((HOST, PORT), timeout=5) as sock:
    with sock.makefile("rwb") as stream:
        stream.write("Xin chao server\n".encode("utf-8"))
        stream.flush()

        response = stream.readline()
        print(response.decode("utf-8").rstrip())
~~~

Kết quả phía máy khách:

~~~text
Server da nhan: Xin chao server
~~~

Luồng hoạt động tương ứng:

1. Máy chủ gọi **socket()** để tạo socket TCP.
2. Máy chủ đặt tùy chọn tái sử dụng địa chỉ, gọi **bind()** với **127.0.0.1:5000**, sau đó **listen()**.
3. Máy khách tạo socket và **connect()** tới cùng địa chỉ. Hệ điều hành thực hiện bắt tay TCP.
4. **accept()** phía máy chủ trả về socket **conn** và địa chỉ máy khách.
5. Máy khách gửi một dòng; máy chủ đọc dòng, tạo phản hồi và gửi lại.
6. Khi thoát khỏi các khối **with**, socket phía máy khách và socket kết nối phía máy chủ được đóng. Socket lắng nghe vẫn mở để nhận máy khách tiếp theo.

Ví dụ này phục vụ từng máy khách một và chỉ đọc một dòng cho mỗi kết nối. Một máy chủ thực tế cần giới hạn thời gian chờ, xác thực dữ liệu, xử lý nhiều thông điệp, quản lý đồng thời, giới hạn tài nguyên và quy định cách dừng dịch vụ. **127.0.0.1** chỉ cho phép thử trên cùng máy; để máy khác truy cập, cần bind địa chỉ giao diện phù hợp và cấu hình mạng/tường lửa cho phép.

## TCP và UDP có vòng đời khác nhau

Không nên áp dụng nguyên xi chuỗi **listen()** → **accept()** → **connect()** cho mọi socket. Các thao tác phụ thuộc kiểu socket và giao thức.

| Đặc điểm | TCP (SOCK_STREAM) | UDP (SOCK_DGRAM) |
|---|---|---|
| Kiểu giao tiếp | Luồng byte có kết nối | Datagram, không thiết lập kết nối truyền tải |
| listen() / accept() | Dùng ở phía máy chủ | Không dùng |
| connect() | Thiết lập kết nối TCP tới máy chủ | Có thể đặt địa chỉ mặc định và lọc peer; không có bắt tay TCP |
| Gửi dữ liệu | send() / sendall() | sendto() hoặc send() sau khi connect |
| Nhận dữ liệu | recv() đọc luồng byte | recvfrom() nhận datagram và địa chỉ nguồn |
| Ranh giới thông điệp | Ứng dụng tự định nghĩa | Mỗi datagram giữ ranh giới gói |
| Độ tin cậy và thứ tự | TCP đảm nhiệm truyền tin cậy, có thứ tự | UDP không tự bảo đảm giao hàng, thứ tự hoặc chống trùng lặp |

Với UDP, máy chủ thường tạo socket datagram, **bind()** vào cổng rồi dùng **recvfrom()** để nhận từng datagram và **sendto()** để gửi phản hồi đến địa chỉ nguồn. Máy khách có thể gửi bằng **sendto()** mà không cần **connect()**. Nếu gọi **connect()** trên socket UDP, hệ điều hành ghi nhận peer mặc định cho các thao tác gửi/nhận; thao tác này không thực hiện bắt tay và không biến UDP thành TCP.

Một ví dụ UDP tối giản:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind(("127.0.0.1", 5001))
    data, peer = server.recvfrom(2048)
    server.sendto(b"Da nhan: " + data, peer)
~~~

Đoạn mã minh họa khác biệt về API: không có **listen()** hoặc **accept()**, và mỗi lần **recvfrom()** nhận một datagram. Kích thước datagram bị giới hạn bởi giao thức và môi trường mạng; datagram quá lớn có thể bị phân mảnh hoặc không truyền được tùy đường mạng.

## Các lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| socket() thất bại | Hết tài nguyên, họ địa chỉ hoặc kiểu socket không hỗ trợ | Kiểm tra tham số, giới hạn hệ thống và thông tin lỗi |
| bind() báo EADDRINUSE | Địa chỉ/cổng đang được dùng hoặc chưa thể tái sử dụng theo chính sách hệ điều hành | Kiểm tra tiến trình đang nghe, địa chỉ bind và tùy chọn socket |
| bind() báo lỗi địa chỉ | Địa chỉ IP không thuộc máy hoặc sai họ địa chỉ | Kiểm tra cấu hình giao diện, IPv4/IPv6 và cấu trúc địa chỉ |
| accept() chờ mãi | Chưa có máy khách kết nối; socket đang blocking | Kiểm tra máy khách, IP/cổng, tường lửa và timeout |
| connect() báo ECONNREFUSED | Không có dịch vụ nhận ở cổng đích hoặc kết nối bị từ chối | Kiểm tra máy chủ đã gọi listen(), địa chỉ và cổng |
| connect() hết thời gian | Máy chủ/đường mạng không phản hồi hoặc gói tin bị lọc | Kiểm tra định tuyến, tường lửa, trạng thái dịch vụ và timeout |
| recv() trả về dữ liệu thiếu | TCP trả về phần dữ liệu hiện có, chưa đủ một thông điệp | Lặp đọc theo quy tắc framing của ứng dụng |
| recv() trả về 0 | Peer đã kết thúc hướng gửi một cách có trật tự | Hoàn tất xử lý dữ liệu đã nhận và đóng phiên phù hợp |
| Gửi dữ liệu thất bại giữa chừng | Peer đóng kết nối, lỗi mạng hoặc socket không còn hợp lệ | Bắt lỗi, xác định trạng thái phiên và không giả định gửi lại luôn an toàn |

Trên POSIX, lỗi thường được báo qua giá trị trả về và **errno**; trong Python, nhiều lỗi socket được biểu diễn bằng ngoại lệ như **OSError**, **socket.timeout** hoặc các lớp con. Trên Windows Winsock, mã lỗi và một số chi tiết API khác với POSIX. Chương trình nên ghi lại thao tác thất bại, địa chỉ đích và mã lỗi để chẩn đoán, đồng thời giải phóng socket khi không thể tiếp tục sử dụng.

Một số nguyên tắc triển khai an toàn và bền vững:

- Luôn kiểm tra kết quả của từng lời gọi tạo, bind, listen, accept và connect.
- Đặt timeout phù hợp cho thao tác có thể chờ lâu; với server, cân nhắc timeout đọc/ghi và thời gian sống của kết nối.
- Đóng socket trong mọi đường đi của chương trình, kể cả khi xảy ra ngoại lệ.
- Không giả định một lần recv() nhận đủ thông điệp hoặc một lần send() gửi hết dữ liệu.
- Xác thực và giới hạn kích thước dữ liệu nhận được trước khi cấp phát bộ nhớ hoặc xử lý.
- Không coi địa chỉ IP và cổng là cơ chế xác thực người dùng. Dịch vụ cần xác thực, phân quyền và mã hóa khi yêu cầu bảo mật.
- Với TCP không blocking, thiết kế rõ trạng thái kết nối và xử lý các sự kiện sẵn sàng; không coi mọi lỗi tạm thời là lỗi kết nối vĩnh viễn.

## Từ socket đến dịch vụ mạng

Socket là điểm nối giữa chương trình ứng dụng và ngăn xếp giao thức của hệ điều hành. Khi một máy khách gọi **connect()**, hệ điều hành xử lý các chi tiết TCP/IP như bắt tay, truyền lại, kiểm soát luồng và kiểm soát tắc nghẽn. Khi chương trình gọi **send()** hoặc **recv()**, dữ liệu được trao đổi qua bộ đệm socket và ngăn xếp mạng; ứng dụng không trực tiếp điều khiển từng gói Ethernet hoặc từng gói IP.

Một dịch vụ thường xếp chồng nhiều lớp:

~~~mermaid
flowchart TD
    APP["Giao thức ứng dụng<br/>HTTP · giao thức riêng"]
    TLS["TLS (nếu cần bảo mật)"]
    TRANS["TCP hoặc UDP"]
    NET["IP"]
    LINK["Liên kết dữ liệu<br/>Ethernet · Wi-Fi"]
    PHY["Môi trường truyền dẫn"]
    APP --> TLS
    TLS --> TRANS
    TRANS --> NET
    NET --> LINK
    LINK --> PHY
~~~

TLS thường được xây dựng trên một luồng TCP để mã hóa và xác thực kênh giao tiếp; một số giao thức bảo mật khác có thể hoạt động trên UDP. HTTP/1.1 và HTTP/2 thường chạy trên TCP (thường qua TLS); HTTP/3 dùng QUIC trên UDP. Do đó, lựa chọn TCP hay UDP phụ thuộc yêu cầu ứng dụng về thứ tự, độ tin cậy, độ trễ và cách xử lý mất gói.

Vòng đời socket kết nối các khái niệm lập trình với cơ chế hệ thống: hệ điều hành cấp phát và quản lý socket, địa chỉ IP/cổng xác định điểm cuối, TCP hoặc UDP vận chuyển dữ liệu, còn chương trình quy định thông điệp và xử lý lỗi. Khi hiểu đúng vai trò của từng lời gọi, người học có thể đọc mã mạng, tìm nguyên nhân lỗi kết nối và xây dựng dịch vụ có quản lý tài nguyên rõ ràng.

## Ghi nhớ

Với TCP server, chuỗi thao tác cơ bản là **socket()** → **bind()** → **listen()** → **accept()** → trao đổi dữ liệu → **close()**. **accept()** trả về socket kết nối riêng cho từng máy khách; socket lắng nghe tiếp tục nhận kết nối mới. Với TCP client, chuỗi thao tác thường là **socket()** → **connect()** → trao đổi dữ liệu → **close()**.

**bind()** xác định địa chỉ cục bộ, **listen()** chuẩn bị socket TCP thụ động, **accept()** lấy kết nối đến, **connect()** yêu cầu kết nối tới máy chủ và **close()** giải phóng socket. Sau khi kết nối được thiết lập, TCP cung cấp luồng byte; ứng dụng phải tự phân định thông điệp và xử lý các lần đọc/ghi một phần. UDP dùng mô hình datagram với **sendto()**/**recvfrom()** và không có **listen()**/**accept()** như TCP. Nắm được các khác biệt này là nền tảng để xây dựng, vận hành và gỡ lỗi chương trình mạng.

