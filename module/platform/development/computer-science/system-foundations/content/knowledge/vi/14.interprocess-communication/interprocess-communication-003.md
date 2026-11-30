# Socket cục bộ và trao đổi thông tin giữa các tiến trình cùng máy

Một máy tính có thể chạy nhiều tiến trình cần phối hợp với nhau. Ví dụ, giao diện đồ họa gửi yêu cầu đến dịch vụ nền, máy chủ web trao đổi với tiến trình cơ sở dữ liệu, hoặc một công cụ dòng lệnh điều khiển daemon đang chạy trong nền. Các tiến trình này có thể nằm trên cùng máy nhưng có không gian địa chỉ riêng, vì vậy chúng cần một cơ chế giao tiếp liên tiến trình (*inter-process communication – IPC*).

**Socket cục bộ** (*local socket*) là một điểm cuối giao tiếp cho phép các tiến trình trên cùng máy trao đổi dữ liệu theo mô hình socket. Trên hệ thống Unix, **Unix domain socket** thường dùng họ địa chỉ AF_UNIX (còn được gọi là AF_LOCAL). Một lựa chọn khác là dùng socket IP qua giao diện loopback, chẳng hạn 127.0.0.1 hoặc ::1. Cả hai đều cho phép giao tiếp trong cùng máy, nhưng khác nhau về cách định danh, ngữ nghĩa và cơ chế kiểm soát truy cập.

Bài học này giải thích cách socket cục bộ hoạt động, vòng đời client-server, các kiểu socket, cách đóng khung thông điệp, quyền truy cập và những tình huống nên dùng Unix domain socket hay loopback TCP.

## 1. Socket là gì?

**Socket** là một điểm cuối giao tiếp do hệ điều hành cung cấp. Chương trình dùng socket để gửi và nhận dữ liệu mà không cần tự quản lý toàn bộ chi tiết truyền thông ở mức thiết bị hoặc giao thức.

Một socket thường được tạo với ba lựa chọn chính:

- **Address family:** loại không gian địa chỉ, chẳng hạn AF_UNIX cho Unix domain socket hoặc AF_INET/AF_INET6 cho IPv4/IPv6.
- **Socket type:** cách tổ chức luồng dữ liệu, chẳng hạn SOCK_STREAM hoặc SOCK_DGRAM.
- **Protocol:** giao thức cụ thể nếu cần chỉ định; nhiều trường hợp hệ điều hành chọn mặc định phù hợp với họ địa chỉ và kiểu socket.

Socket có thể được dùng để giao tiếp giữa hai tiến trình trên cùng máy hoặc giữa các máy qua mạng. Khi chỉ trao đổi trong cùng máy, Unix domain socket và IP loopback là hai cách phổ biến.

### IPC bằng socket khác chia sẻ bộ nhớ như thế nào?

Socket trao đổi dữ liệu qua giao diện gửi/nhận của kernel. Tiến trình gửi dữ liệu vào socket; kernel quản lý hàng đợi và chuyển dữ liệu đến socket phía nhận. Với shared memory, các tiến trình cùng ánh xạ một vùng nhớ và đọc/ghi trực tiếp vào vùng đó, nên cần cơ chế đồng bộ riêng.

| Tiêu chí | Socket cục bộ | Bộ nhớ chia sẻ |
|---|---|---|
| Cách trao đổi | Gửi và nhận dữ liệu qua kernel | Đọc/ghi cùng vùng nhớ |
| Ranh giới tiến trình | Mỗi tiến trình dùng socket riêng | Cùng ánh xạ vùng nhớ được chia sẻ |
| Đồng bộ | Có thể dựa vào thứ tự thông điệp và giao thức | Thường cần mutex, semaphore hoặc primitive đồng bộ |
| Tổ chức dữ liệu | Phù hợp với giao thức thông điệp hoặc luồng byte | Phù hợp với cấu trúc dữ liệu chia sẻ và trao đổi dung lượng lớn |
| Phạm vi | Cùng máy hoặc qua mạng tùy họ địa chỉ | Thường dùng cho tiến trình trên cùng máy |

Socket thường giúp phân tách trách nhiệm rõ ràng giữa client và server. Shared memory có thể giảm chi phí sao chép trong một số tình huống, nhưng việc đồng bộ và quản lý vòng đời vùng nhớ phức tạp hơn.

## 2. Unix domain socket (AF_UNIX)

**Unix domain socket** là socket dùng địa chỉ thuộc không gian tên cục bộ của hệ điều hành thay vì địa chỉ IP và cổng TCP/UDP. Trên Linux và các hệ thống Unix phổ biến, ứng dụng tạo socket với AF_UNIX rồi gắn nó vào một địa chỉ, thường là một đường dẫn trong hệ thống tệp.

Ví dụ địa chỉ:

    /run/my-service/control.sock

Client biết đường dẫn socket và kết nối đến đó. Kernel tìm socket đang lắng nghe tại địa chỉ này và thiết lập kênh giao tiếp theo kiểu socket đã chọn.

### Đặc điểm của Unix domain socket

- Không cần địa chỉ IP, cổng TCP hoặc cấu hình định tuyến IP.
- Hai đầu giao tiếp nằm trên cùng hệ điều hành kernel.
- Có thể dùng quyền của hệ thống tệp để giới hạn ai được kết nối đến socket dạng pathname.
- Hỗ trợ các kiểu giao tiếp như stream, datagram và trên một số nền tảng là sequenced-packet.
- Trên các hệ thống hỗ trợ, có thể truyền thêm thông tin về tiến trình ngang hàng hoặc gửi file descriptor qua socket.

Unix domain socket thường phù hợp cho dịch vụ cục bộ như daemon, bộ quản lý container, dịch vụ hệ thống, cơ sở dữ liệu hoặc tiến trình phụ trợ. Ví dụ, một công cụ quản trị có thể kết nối đến socket của daemon để gửi lệnh và nhận kết quả.

### Socket pathname và abstract namespace trên Linux

Có hai dạng địa chỉ thường gặp trên Linux:

- **Pathname socket:** địa chỉ là một đường dẫn trong hệ thống tệp, ví dụ /run/app.sock. Khi bind, hệ thống tạo một mục socket trong thư mục tương ứng. Quyền thư mục và quyền của mục socket có thể được dùng để kiểm soát truy cập.
- **Abstract namespace:** địa chỉ bắt đầu bằng byte NUL trong cấu trúc sockaddr_un. Địa chỉ này không tương ứng với một mục tệp thông thường và được kernel quản lý trong namespace trừu tượng.

Abstract namespace là đặc điểm của Linux, không phải quy ước portable của mọi hệ thống Unix. Khi cần chạy trên nhiều nền tảng, pathname socket thường dễ hiểu và tương thích hơn, nhưng phải quản lý quyền và dọn dẹp đường dẫn đúng cách.

Mục pathname socket không phải tệp dữ liệu thông thường. Xóa mục đó trong khi server vẫn đang chạy có thể khiến client mới không còn tìm thấy địa chỉ, dù socket đang mở ở tiến trình server. Vì vậy, chỉ xóa đường dẫn socket cũ khi đã xác nhận server trước đó không còn hoạt động.

## 3. Socket IP trên loopback

Một cách khác để hai tiến trình cùng máy giao tiếp là dùng TCP hoặc UDP qua giao diện **loopback**. Loopback là giao diện mạng logic để máy gửi lưu lượng đến chính nó.

Các địa chỉ loopback phổ biến:

- IPv4: 127.0.0.1, thường được dùng với tên localhost.
- IPv6: ::1.

Ví dụ, server lắng nghe TCP tại 127.0.0.1:9000 và client kết nối đến cùng địa chỉ, cổng đó. Lưu lượng được xử lý trong ngăn xếp mạng của máy, không cần đi qua card mạng vật lý.

### Loopback khác Unix domain socket

| Tiêu chí | Unix domain socket | TCP trên loopback |
|---|---|---|
| Địa chỉ | Đường dẫn socket hoặc namespace cục bộ | Địa chỉ IP và cổng |
| Họ địa chỉ | AF_UNIX | AF_INET hoặc AF_INET6 |
| Giao thức | Ngữ nghĩa socket cục bộ | TCP với kết nối và luồng byte |
| Phạm vi | Cùng kernel/hệ điều hành | Có thể giới hạn trong máy bằng địa chỉ loopback |
| Quyền truy cập | Có thể dựa vào quyền pathname và thông tin peer tùy nền tảng | Thường dựa vào xác thực ứng dụng, firewall và cấu hình bind |
| Khả năng chuyển sang máy khác | Cần đổi cơ chế hoặc dùng giao thức khác | Có thể chuyển sang địa chỉ mạng khác với thay đổi cấu hình |

Unix domain socket thường có ít lớp giao thức hơn cho giao tiếp cục bộ và có thể cung cấp cơ chế nhận diện peer ở cấp hệ điều hành. TCP loopback có lợi thế dùng cùng giao thức và công cụ với giao tiếp mạng thật, nên thuận tiện khi dịch vụ cần hỗ trợ cả truy cập cục bộ lẫn từ xa.

Không nên giả định chỉ vì server bind vào localhost thì mọi truy cập đều an toàn. Các tiến trình khác trên cùng máy vẫn có thể kết nối đến cổng đó nếu không có cơ chế xác thực hoặc kiểm soát bổ sung.

## 4. Các kiểu socket: stream, datagram và sequenced-packet

Họ địa chỉ và kiểu socket là hai lựa chọn khác nhau. AF_UNIX có thể kết hợp với một số kiểu socket; AF_INET cũng có thể dùng stream hoặc datagram.

### SOCK_STREAM

SOCK_STREAM cung cấp luồng byte có kết nối. Với Unix domain socket, kiểu này thường được dùng cho giao tiếp client-server liên tục; với AF_INET, TCP là ví dụ quen thuộc.

Đặc điểm:

- Hai đầu thường thiết lập kết nối trước khi trao đổi dữ liệu.
- Dữ liệu được nhận theo thứ tự gửi trong phạm vi kết nối.
- Một lần send không tương ứng bắt buộc với một lần recv.
- Ứng dụng phải tự xác định ranh giới thông điệp.
- Có cơ chế phát hiện đóng kết nối và xử lý lỗi truyền thông theo ngữ nghĩa của nền tảng.

Ví dụ, client gửi hai thông điệp ngắn liên tiếp. Server có thể nhận cả hai trong một lần recv hoặc nhận mỗi thông điệp qua nhiều lần recv. Vì vậy, chương trình không được giả định mỗi lần recv trả về đúng một thông điệp.

### SOCK_DGRAM

SOCK_DGRAM cung cấp các datagram riêng biệt. Mỗi lần gửi tạo một đơn vị thông điệp; phía nhận lấy dữ liệu theo từng datagram thay vì một luồng byte liên tục.

Đặc điểm:

- Không cần thiết lập kết nối theo cùng cách như stream, dù socket datagram có thể được connect để đặt peer mặc định.
- Ranh giới datagram được giữ lại.
- Kích thước thông điệp bị giới hạn bởi hệ thống.
- Ứng dụng phải xử lý khả năng mất, trùng hoặc sai thứ tự nếu nền tảng không cung cấp bảo đảm cao hơn.

Unix domain datagram trong cùng máy có thể có đặc tính tin cậy khác UDP trên mạng; không nên suy rộng mọi đặc điểm mất gói của UDP Internet sang mọi triển khai datagram cục bộ. Dù vậy, ứng dụng vẫn cần xử lý lỗi gửi/nhận và giới hạn kích thước.

### SOCK_SEQPACKET

SOCK_SEQPACKET cung cấp kết nối có thứ tự và giữ ranh giới từng gói thông điệp. Kiểu này có trên Unix domain socket ở nhiều hệ thống và trên một số họ socket khác. Nó kết hợp một số đặc điểm của stream và datagram: có kết nối, giữ thứ tự và giữ ranh giới thông điệp.

Mức hỗ trợ và chi tiết triển khai phụ thuộc hệ điều hành. Nếu ứng dụng cần portable, cần kiểm tra kiểu socket có được nền tảng mục tiêu hỗ trợ hay không.

## 5. Vòng đời client-server với Unix domain stream socket

Một dịch vụ cục bộ thường có một tiến trình server tạo socket, gắn địa chỉ và chờ client kết nối. Client tạo socket của mình rồi gọi connect đến địa chỉ server.

Quy trình phía server:

1. Tạo socket với AF_UNIX và SOCK_STREAM.
2. Gắn socket vào địa chỉ bằng bind.
3. Gọi listen để đưa socket vào trạng thái chờ kết nối.
4. Gọi accept để nhận một kết nối client.
5. Dùng send/recv hoặc các API tương đương để trao đổi dữ liệu.
6. Đóng socket kết nối sau khi hoàn tất; socket lắng nghe có thể tiếp tục nhận client khác.

Quy trình phía client:

1. Tạo socket cùng họ địa chỉ và kiểu tương thích.
2. Gọi connect đến địa chỉ server.
3. Gửi yêu cầu theo giao thức ứng dụng.
4. Đọc phản hồi và xử lý kết quả.
5. Đóng socket khi không còn cần kết nối.

    Client                         Kernel                         Server
      |                              |                               |
      |                              |<--------- socket/bind --------|
      |                              |<--------- listen -------------|
      |---------- socket ----------->|                               |
      |---------- connect ---------->|---------- báo kết nối ------->|
      |                              |<----------- accept -----------|
      |----------- send ------------>|---------- dữ liệu ----------->|
      |<---------- recv -------------|<--------- phản hồi -----------|
      |----------- close ----------->|---------- close -------------|

Server có thể xử lý từng client tuần tự hoặc tạo luồng/tiến trình riêng cho mỗi kết nối, dùng thread pool hoặc mô hình I/O bất đồng bộ. Cách tổ chức này là quyết định của ứng dụng; socket không bắt buộc một kết nối phải có một luồng riêng.

## 6. Ví dụ Python: server và client qua Unix domain socket

Python cung cấp module socket. Trên nền tảng hỗ trợ Unix domain socket, hằng số AF_UNIX và SOCK_STREAM cho phép tạo server cục bộ.

### Server

    import os
    import socket

    SOCKET_PATH = "/tmp/demo-service.sock"

    # Nếu đường dẫn đã tồn tại, hãy xác nhận không có server đang dùng
    # nó trước khi xóa mục socket cũ.
    try:
        os.unlink(SOCKET_PATH)
    except FileNotFoundError:
        pass

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(SOCKET_PATH)
        os.chmod(SOCKET_PATH, 0o660)
        server.listen()
        print("Listening on", SOCKET_PATH)

        while True:
            connection, _ = server.accept()
            with connection:
                data = bytearray()
                while not data.endswith(b"\n"):
                    chunk = connection.recv(1024)
                    if not chunk:
                        break
                    data.extend(chunk)

                if data:
                    connection.sendall(b"received: " + bytes(data))

Server xóa mục socket cũ trước khi bind. Đây chỉ là thao tác phù hợp cho ví dụ độc lập khi người vận hành đã chắc chắn không có server đang sử dụng đường dẫn đó. Trong dịch vụ thực, cần quản lý PID, quyền thư mục và vòng đời socket để tránh xóa nhầm địa chỉ của một server đang chạy.

### Client

    import socket

    SOCKET_PATH = "/tmp/demo-service.sock"

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.connect(SOCKET_PATH)
        client.sendall(b"hello from client\n")

        response = bytearray()
        while not response.endswith(b"\n"):
            chunk = client.recv(1024)
            if not chunk:
                break
            response.extend(chunk)

        print(response.decode("utf-8"))

Trong ví dụ, ký tự xuống dòng được dùng làm dấu kết thúc thông điệp. Server và client đều đọc cho đến khi thấy dấu kết thúc, nên không phụ thuộc một lần recv trả về toàn bộ thông điệp. Đây là một giao thức dòng rất đơn giản; ứng dụng thực cần quy định cách xử lý thông điệp quá dài, dữ liệu sai định dạng và client ngắt kết nối giữa chừng.

Khi dừng server, nên đóng socket và xóa mục pathname socket nếu ứng dụng sở hữu nó. Có thể dùng try/finally hoặc xử lý tín hiệu để thực hiện dọn dẹp có kiểm soát.

## 7. Đóng khung thông điệp (message framing)

Với SOCK_STREAM, socket chỉ cung cấp một luồng byte. Nếu client gọi send hai lần, server không nhất thiết nhận được hai lần recv tương ứng. Dữ liệu có thể được gộp hoặc chia nhỏ tùy bộ đệm và thời điểm lập lịch.

Vì vậy, giao thức ứng dụng phải xác định ranh giới thông điệp. Một số cách phổ biến:

### Dấu phân cách

Mỗi thông điệp kết thúc bằng một dấu phân cách, chẳng hạn ký tự newline:

    HELLO\n
    STATUS\n
    QUIT\n

Ưu điểm là dễ đọc và triển khai. Hạn chế là dữ liệu không được chứa dấu phân cách theo cách không thể phân biệt; nếu có, cần cơ chế escape hoặc mã hóa.

### Tiền tố độ dài

Mỗi thông điệp bắt đầu bằng trường độ dài cố định, theo sau là đúng số byte payload:

    [4 byte độ dài][payload có độ dài tương ứng]

Ví dụ, bốn byte đầu có thể biểu diễn độ dài payload theo network byte order. Phía nhận đọc đủ trường độ dài, kiểm tra giới hạn, rồi đọc đủ số byte đã công bố. Cách này phù hợp với payload nhị phân và cho phép nội dung chứa bất kỳ byte nào.

### Kích thước cố định

Mọi thông điệp có cùng số byte. Cách này đơn giản khi dữ liệu có cấu trúc cố định, nhưng có thể lãng phí băng thông và không linh hoạt khi kích thước dữ liệu thay đổi.

Với SOCK_DGRAM hoặc SOCK_SEQPACKET, ranh giới thông điệp được giữ theo datagram hoặc packet. Tuy vậy, ứng dụng vẫn cần xác định định dạng payload, kiểm tra kích thước và xử lý trường hợp thông điệp lớn hơn bộ đệm nhận.

## 8. Quyền truy cập và nhận diện tiến trình ngang hàng

Socket cục bộ thường được dùng cho giao tiếp giữa các tiến trình có mức tin cậy khác nhau. Vì vậy, việc xác định ai được kết nối là một phần quan trọng của thiết kế.

### Quyền của pathname socket

Với Unix domain socket dạng pathname, mục socket nằm trong hệ thống tệp. Quyền của thư mục chứa socket và quyền của mục socket có thể giới hạn người dùng hoặc nhóm được phép truy cập. Ví dụ, server có thể đặt socket trong /run/my-service và cho phép chỉ nhóm service-client kết nối.

Quyền thư mục cũng quan trọng: để truy cập một đường dẫn, tiến trình thường cần quyền tìm kiếm/đi qua các thư mục cha. Chỉ đặt mode của socket mà bỏ qua quyền thư mục có thể không tạo ra kết quả mong muốn.

Chi tiết kiểm tra quyền và ý nghĩa của mode có thể khác giữa hệ điều hành. Không nên coi quyền pathname là cơ chế xác thực đầy đủ cho mọi tình huống; dịch vụ nhạy cảm có thể cần kiểm tra danh tính peer và quyền nghiệp vụ ở tầng ứng dụng.

### Thông tin peer

Một số hệ thống cho phép server lấy thông tin định danh của tiến trình kết nối:

- Trên Linux, SO_PEERCRED có thể cung cấp PID, UID và GID của peer trên Unix domain socket.
- Một số hệ thống BSD/macOS cung cấp API như getpeereid để lấy UID/GID của peer.
- Các cơ chế này không giống nhau trên mọi nền tảng; ứng dụng portable cần kiểm tra khả năng hỗ trợ.

Thông tin peer giúp server quyết định có chấp nhận yêu cầu từ người dùng hoặc tiến trình đó hay không. Dù vậy, UID/GID chỉ là một phần của mô hình bảo mật; server vẫn cần kiểm tra quyền đối với từng thao tác.

### Truyền file descriptor

Trên Unix domain socket, một số hệ thống hỗ trợ truyền file descriptor qua thông điệp điều khiển phụ trợ, chẳng hạn SCM_RIGHTS trên Linux/Unix. Nhờ đó, tiến trình A có thể mở một tệp hoặc socket rồi chuyển quyền sở hữu một tham chiếu đang mở cho tiến trình B mà không cần gửi tên đường dẫn để B tự mở lại.

Kỹ thuật này hữu ích cho thiết kế broker, tiến trình đặc quyền và worker ít quyền. Ví dụ, tiến trình quản lý có thể mở tệp sau khi kiểm tra quyền, rồi chuyển descriptor đã mở cho worker. Worker thao tác qua descriptor mà không cần tự tìm đường dẫn hoặc có quyền mở toàn bộ thư mục.

File descriptor được truyền là một tham chiếu đến đối tượng kernel đang mở; nó không phải bản sao nội dung tệp. Người nhận vẫn cần áp dụng chính sách sử dụng phù hợp và đóng descriptor khi hoàn tất.

## 9. Vòng đời, lỗi và dọn dẹp socket

Socket cục bộ có vòng đời gắn với tiến trình và tài nguyên kernel, nhưng pathname socket có thể tồn tại trên hệ thống tệp sau khi server kết thúc bất thường. Vì vậy cần phân biệt:

- **Socket đang mở:** đối tượng socket được tiến trình giữ qua file descriptor.
- **Địa chỉ pathname:** mục trong hệ thống tệp mà client dùng để tìm server.
- **Kết nối đã thiết lập:** hai đầu socket có trạng thái giao tiếp riêng.

Các lỗi thường gặp:

| Lỗi | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Address already in use | Một server khác đang bind hoặc còn mục socket cũ | Xác định tiến trình sở hữu socket; chỉ dọn mục cũ khi chắc chắn an toàn |
| No such file or directory | Server chưa tạo socket, sai đường dẫn hoặc thư mục cha chưa tồn tại | Kiểm tra thứ tự khởi động và đường dẫn |
| Permission denied | Người dùng không có quyền truy cập thư mục hoặc socket | Kiểm tra owner, group và mode |
| Connection refused | Không có server đang listen tại địa chỉ hoặc server đã dừng | Kiểm tra trạng thái tiến trình và socket |
| Broken pipe / reset | Peer đóng kết nối hoặc kết nối bị lỗi trong khi gửi/nhận | Xử lý lỗi và vòng đời kết nối |
| Message truncated | Bộ đệm nhận nhỏ hơn datagram hoặc packet | Thiết kế giới hạn kích thước và phát hiện cắt cụt |

Đường dẫn socket nên nằm trong thư mục dành riêng cho dịch vụ, có quyền phù hợp và được tạo sau khi thư mục đó tồn tại. Tránh đặt socket nhạy cảm trong thư mục dùng chung có quyền ghi rộng, vì người dùng khác có thể thay thế hoặc thao túng mục đường dẫn.

Server cần xử lý client ngắt kết nối, dữ liệu không hợp lệ, timeout và giới hạn số kết nối. Nếu server xử lý từng client tuần tự, một client chậm có thể làm các client khác phải đợi. Với nhiều client, có thể dùng thread pool, tiến trình worker hoặc I/O bất đồng bộ, nhưng cần giới hạn tài nguyên và bảo vệ dữ liệu dùng chung.

## 10. Chọn Unix domain socket hay loopback TCP?

Có thể dùng các tiêu chí sau:

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Chỉ giao tiếp giữa tiến trình cùng máy trên Unix-like OS | Unix domain socket |
| Cần dùng địa chỉ pathname và quyền hệ thống tệp để giới hạn kết nối | Unix domain socket dạng pathname |
| Cần truyền file descriptor hoặc lấy credential peer theo cơ chế hệ điều hành | Unix domain socket trên nền tảng hỗ trợ |
| Muốn dùng cùng giao thức TCP cho truy cập cục bộ và từ xa | TCP trên loopback, sau đó cấu hình địa chỉ mạng khi cần |
| Cần tương thích với công cụ và thư viện mạng sẵn có | TCP loopback thường thuận tiện |
| Chạy trên nền tảng không hỗ trợ Unix domain socket theo yêu cầu | TCP loopback hoặc IPC native như named pipe |

Unix domain socket thường là lựa chọn tự nhiên cho daemon cục bộ trên Linux và Unix. TCP loopback hữu ích khi dịch vụ cần cùng một giao thức cho client cục bộ và client từ xa hoặc cần công cụ mạng quen thuộc.

Trên Windows, ngoài socket loopback, **Named Pipes** là một cơ chế IPC cục bộ phổ biến. Windows hiện đại cũng hỗ trợ Unix domain socket trong một số môi trường, nhưng khả năng và chi tiết cấu hình phụ thuộc phiên bản. Khi phát triển đa nền tảng, nên chọn abstraction của thư viện hoặc cung cấp backend IPC riêng cho từng hệ điều hành.

## 11. Ví dụ TCP loopback để so sánh

Với TCP loopback, server bind vào địa chỉ loopback và một cổng:

    import socket

    HOST = "127.0.0.1"
    PORT = 9000

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORT))
        server.listen()
        connection, address = server.accept()
        with connection:
            data = connection.recv(1024)
            connection.sendall(b"received: " + data)

Client kết nối đến cùng địa chỉ:

    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.connect(("127.0.0.1", 9000))
        client.sendall(b"hello")
        print(client.recv(1024))

Ví dụ này cố ý ngắn để thể hiện khác biệt ở phần tạo địa chỉ: AF_INET và cặp địa chỉ/cổng thay cho AF_UNIX và pathname. Nó không phải giao thức sản xuất hoàn chỉnh; một ứng dụng thực vẫn cần framing, kiểm tra dữ liệu, timeout và xử lý việc recv có thể trả về ít byte hơn dự kiến.

## 12. Những nhầm lẫn thường gặp

- **Unix domain socket không phải TCP trên localhost.** Cả hai dùng API socket nhưng có họ địa chỉ, cách định danh và một số khả năng khác nhau.
- **Một lần send không tương ứng một lần recv với SOCK_STREAM.** Ứng dụng phải định nghĩa framing.
- **Pathname socket không phải tệp dữ liệu thông thường.** Nó là mục định danh socket trong hệ thống tệp.
- **Xóa pathname không nhất thiết đóng socket server.** Tiến trình có thể vẫn giữ descriptor đang mở, nhưng client mới không thể tìm địa chỉ qua đường dẫn đã xóa.
- **Loopback không đồng nghĩa chỉ một tiến trình được truy cập.** Các tiến trình khác trên máy có thể kết nối đến cổng đang lắng nghe.
- **Heartbeat hoặc kết nối thành công không thay thế xác thực nghiệp vụ.** Server vẫn cần kiểm tra danh tính và quyền thực hiện từng thao tác.
- **Socket cục bộ không tự động mã hóa dữ liệu.** Nếu mô hình đe dọa yêu cầu bảo mật nội dung, cần cơ chế phù hợp ở tầng ứng dụng hoặc hệ điều hành.

## 13. Tự kiểm tra

1. Socket cung cấp điểm cuối giao tiếp cho tiến trình như thế nào?
2. Unix domain socket khác TCP trên loopback ở họ địa chỉ và cách định danh ra sao?
3. Vì sao SOCK_STREAM cần cơ chế đóng khung thông điệp?
4. SOCK_DGRAM và SOCK_SEQPACKET giữ ranh giới thông điệp khác SOCK_STREAM như thế nào?
5. Trong vòng đời server, bind, listen và accept có vai trò gì?
6. Quyền thư mục và quyền pathname socket ảnh hưởng khả năng kết nối như thế nào?
7. SO_PEERCRED hoặc getpeereid có thể giúp server kiểm soát truy cập ra sao?
8. Vì sao xóa nhầm pathname socket khi server còn chạy có thể gây lỗi?
9. Khi nào nên chọn Unix domain socket, TCP loopback hoặc named pipe?

Khi trả lời được các câu hỏi này, người học có thể giải thích cách các tiến trình cùng máy trao đổi dữ liệu qua socket, chọn đúng họ địa chỉ và kiểu socket, thiết kế framing cho luồng byte, kiểm soát quyền truy cập và xử lý vòng đời kết nối an toàn.
