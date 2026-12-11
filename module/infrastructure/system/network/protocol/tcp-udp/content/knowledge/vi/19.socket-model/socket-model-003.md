# Socket lắng nghe và socket kết nối sau accept

Trong một TCP server, **listening socket** và **connected socket** có nhiệm vụ khác nhau. Listening socket đại diện cho endpoint đang chờ kết nối đến một địa chỉ/cổng; nó nhận yêu cầu kết nối mới thông qua hàng đợi của TCP stack. Khi ứng dụng gọi `accept()`, hệ điều hành trả về một socket mới đại diện cho một kết nối TCP cụ thể với một peer. Listening socket tiếp tục tồn tại để nhận các kết nối tiếp theo.

Đây là điểm cốt lõi của mô hình server TCP: một listener có thể phục vụ nhiều client đồng thời, mỗi client được xử lý qua socket kết nối riêng. `accept()` không tạo một kết nối TCP mới bằng cách tự gửi handshake; TCP stack đã xử lý handshake và xếp kết nối đã hoàn tất vào hàng đợi chờ ứng dụng nhận. `accept()` lấy một kết nối khỏi hàng đợi và trả socket tương ứng cho chương trình.

## 1. Hai loại socket có vai trò khác nhau

### Listening socket

Listening socket là socket TCP được ứng dụng đưa vào trạng thái chờ kết nối bằng `listen()`. Nó gắn với địa chỉ local và port mà server muốn phục vụ, ví dụ `0.0.0.0:8080` hoặc `127.0.0.1:8080`.

Listener:

- Có trạng thái TCP `LISTEN`.
- Nhận các yêu cầu kết nối đến địa chỉ/port đã bind.
- Không đại diện cho một client cụ thể.
- Không dùng để trao đổi payload ứng dụng với từng client bằng `send()`/`recv()`.
- Tiếp tục tồn tại sau mỗi lần `accept()` để nhận thêm kết nối.

### Connected socket sau accept

Connected socket là socket gắn với một kết nối TCP cụ thể. Khi `accept()` thành công, ứng dụng nhận một socket mới cùng thông tin địa chỉ peer. Socket này có:

- Địa chỉ IP và port local của server.
- Địa chỉ IP và port remote của client.
- Trạng thái kết nối riêng, thường là `ESTABLISHED` ngay khi được trả về từ `accept()` thành công.
- Bộ đệm gửi/nhận, sequence number, ACK state, timer và trạng thái TCP riêng cho kết nối đó.

Connected socket dùng để đọc và ghi luồng byte của client tương ứng. Khi kết nối đóng, socket đó được đóng; listener vẫn có thể tiếp tục nhận các client khác.

| Đặc điểm | Listening socket | Connected socket |
|---|---|---|
| Mục đích | Chờ kết nối mới | Trao đổi dữ liệu với một peer |
| Trạng thái TCP điển hình | `LISTEN` | `ESTABLISHED`, sau đó có thể chuyển qua các trạng thái đóng |
| Được tạo bởi | `socket()` rồi `bind()` và `listen()` | TCP stack tạo trạng thái kết nối; ứng dụng nhận handle qua `accept()` |
| Địa chỉ | Local IP/port; chưa gắn với một peer cụ thể | Local IP/port và remote IP/port |
| Đọc/ghi payload | Không dùng như socket dữ liệu của từng client | Dùng `recv()`/`send()` hoặc API tương đương |
| Vòng đời | Tồn tại trong thời gian server nhận kết nối | Tồn tại trong vòng đời của một kết nối cụ thể |

## 2. Vòng đời một TCP server

Một server TCP thông thường thực hiện các bước:

1. Gọi `socket()` để tạo endpoint TCP.
2. Gọi `bind()` để gắn socket với địa chỉ local và port.
3. Gọi `listen()` để chuyển socket sang trạng thái chờ kết nối.
4. Gọi `accept()` để lấy một kết nối đã hoàn tất handshake.
5. Dùng socket được trả về để đọc/ghi dữ liệu với client.
6. Đóng connected socket khi phiên làm việc kết thúc; quay lại `accept()` để nhận client tiếp theo.

```mermaid
flowchart TD
    A[socket] --> B[bind địa chỉ local và port]
    B --> C[listen: listener ở trạng thái LISTEN]
    C --> D[accept chờ kết nối đã hoàn tất]
    D --> E[Trả về connected socket mới]
    E --> F[Đọc/ghi dữ liệu với client]
    F --> G[Đóng connected socket]
    G --> D
    C --> H[Đóng listening socket khi server dừng]
```

Listening socket không biến thành connected socket khi `accept()` chạy. Thay vào đó, kernel cung cấp một socket kết nối riêng và giữ listener ở trạng thái `LISTEN`. Đây là lý do server có thể chấp nhận nhiều kết nối liên tiếp hoặc đồng thời.

## 3. TCP handshake xảy ra trước khi accept trả về

Client gọi `connect()` để yêu cầu thiết lập TCP connection. TCP stack ở hai đầu trao đổi SYN, SYN-ACK và ACK. Khi handshake hoàn tất, kết nối có thể được đưa vào hàng đợi các kết nối đã hoàn tất của listener. Ứng dụng server gọi `accept()` để lấy một kết nối đang chờ.

```mermaid
sequenceDiagram
    participant C as Client process
    participant K as TCP stack / Server kernel
    participant A as Server application
    C->>K: connect() và gửi SYN
    K-->>C: SYN-ACK
    C->>K: ACK hoàn tất handshake
    Note over K: Kết nối được đưa vào accept queue
    A->>K: accept(listener)
    K-->>A: connected socket + địa chỉ peer
    Note over A: Dùng socket mới để đọc/ghi client
```

Trong luồng thông thường, `accept()` không phải bước thứ tư của handshake. Handshake TCP là trao đổi giữa hai TCP stack; `accept()` là lời gọi API để ứng dụng lấy kết nối mà kernel đã chuẩn bị. Vì vậy, client có thể hoàn tất `connect()` trước khi server process gọi `accept()`, miễn là kernel còn chỗ trong hàng đợi kết nối.

Nếu ứng dụng không gọi `accept()` đủ nhanh, các kết nối hoàn tất có thể chờ trong hàng đợi. Khi hàng đợi đầy, kết nối mới có thể bị trì hoãn, bị từ chối hoặc bị ảnh hưởng theo cách phụ thuộc hệ điều hành và cấu hình TCP.

## 4. Một local port, nhiều connected socket

Một listener có thể nhận nhiều kết nối trên cùng local IP/port. Các kết nối TCP được phân biệt bởi bộ bốn:

`(local IP, local port, remote IP, remote port)`

Ví dụ:

| Socket | Local endpoint | Remote endpoint | Vai trò |
|---|---|---|---|
| Listener | `192.0.2.10:8080` | Chưa có peer cụ thể | Chờ client |
| Kết nối A | `192.0.2.10:8080` | `198.51.100.20:51001` | Trao đổi với client A |
| Kết nối B | `192.0.2.10:8080` | `198.51.100.21:51002` | Trao đổi với client B |
| Kết nối C | `192.0.2.10:8080` | `198.51.100.20:51003` | Kết nối khác từ cùng máy client A |

Các connected socket dùng chung local port của listener nhưng có remote endpoint khác nhau. Vì vậy, kernel có thể phân phối packet đến đúng kết nối dựa trên tuple TCP. Hai kết nối từ cùng một client IP vẫn có thể khác nhau nhờ remote port hoặc địa chỉ local/remote khác.

Một listener thường bind vào một địa chỉ cụ thể hoặc địa chỉ wildcard. `0.0.0.0` trên IPv4 nghĩa là lắng nghe trên các địa chỉ IPv4 local phù hợp; `127.0.0.1` chỉ nhận kết nối loopback. Với IPv6, `::` là wildcard IPv6; khả năng nhận cả IPv4-mapped connection phụ thuộc cấu hình socket và hệ điều hành.

## 5. Ví dụ server TCP bằng C trên POSIX

Ví dụ sau minh họa sự khác nhau giữa `listen_fd` và `client_fd`. Mã tập trung vào vòng đời socket; trong ứng dụng thật cần bổ sung xử lý tín hiệu dừng, timeout, giới hạn tài nguyên, giao thức framing và xử lý lỗi đầy đủ hơn.

```c
#include <arpa/inet.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int main(void) {
    int listen_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (listen_fd < 0) {
        perror("socket");
        return 1;
    }

    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(8080);
    addr.sin_addr.s_addr = htonl(INADDR_ANY);

    if (bind(listen_fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        perror("bind");
        close(listen_fd);
        return 1;
    }

    if (listen(listen_fd, 128) < 0) {
        perror("listen");
        close(listen_fd);
        return 1;
    }

    for (;;) {
        struct sockaddr_in peer = {0};
        socklen_t peer_len = sizeof(peer);
        int client_fd = accept(
            listen_fd, (struct sockaddr *)&peer, &peer_len
        );

        if (client_fd < 0) {
            if (errno == EINTR) {
                continue;
            }
            perror("accept");
            break;
        }

        char ip[INET_ADDRSTRLEN];
        inet_ntop(AF_INET, &peer.sin_addr, ip, sizeof(ip));
        printf("Accepted client %s:%u\n", ip, ntohs(peer.sin_port));

        char buffer[1024];
        ssize_t n = recv(client_fd, buffer, sizeof(buffer), 0);
        if (n > 0) {
            ssize_t sent = send(client_fd, buffer, (size_t)n, 0);
            if (sent < 0) {
                perror("send");
            }
        } else if (n == 0) {
            printf("Client closed its sending side\n");
        } else {
            perror("recv");
        }

        close(client_fd);
        /* listen_fd vẫn mở để accept client tiếp theo. */
    }

    close(listen_fd);
    return 0;
}
```

Trong ví dụ:

- `listen_fd` được tạo, bind và đưa vào trạng thái `LISTEN`.
- `accept(listen_fd, ...)` trả về `client_fd` mới cho một peer.
- `recv()` và `send()` dùng `client_fd`, không dùng `listen_fd`.
- `close(client_fd)` kết thúc socket của client hiện tại.
- `listen_fd` vẫn mở để vòng lặp nhận kết nối tiếp theo.

Ví dụ chỉ đọc một lần `recv()` nên không phải server echo hoàn chỉnh cho thông điệp có độ dài tùy ý. TCP là byte stream; một lần `recv()` có thể trả ít byte hơn số byte ứng dụng mong muốn. Ứng dụng thực tế cần vòng lặp đọc/ghi và framing.

## 6. Ví dụ bằng Python

Python thể hiện rõ hai đối tượng socket:

```python
import socket

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("0.0.0.0", 8080))
listener.listen(128)

while True:
    client, peer = listener.accept()
    print("accepted:", peer)
    try:
        data = client.recv(4096)
        if data:
            client.sendall(data)
    finally:
        client.close()
```

`listener` tiếp tục lắng nghe sau khi `client.close()` chạy. Mỗi lần `accept()` thành công, biến `client` tham chiếu đến socket kết nối riêng và `peer` chứa địa chỉ client. `SO_REUSEADDR` được dùng trong ví dụ server để hỗ trợ bind lại trong một số tình huống khởi động lại; ngữ nghĩa cụ thể phụ thuộc hệ điều hành và không thay thế việc quản lý socket đang hoạt động.

## 7. accept queue và backlog

Tham số `backlog` của `listen()` cho biết khả năng xếp hàng các kết nối đang chờ ứng dụng `accept()`. Nó không phải số client tối đa mà server có thể phục vụ trong toàn bộ vòng đời.

Trên Linux, cần phân biệt:

- **SYN queue:** theo dõi các kết nối đang ở trạng thái bắt tay chưa hoàn tất.
- **Accept queue:** chứa các kết nối đã hoàn tất handshake nhưng ứng dụng chưa lấy bằng `accept()`.

Giá trị `backlog` tác động đến hàng đợi kết nối đã hoàn tất; kernel có thể giới hạn giá trị theo cấu hình như `somaxconn`. Hàng đợi SYN có các giới hạn và cơ chế riêng. Chi tiết khác nhau giữa Linux, BSD, Windows và các hệ điều hành khác; không nên xem một con số backlog là giới hạn kết nối chung cho mọi nền tảng.

Nếu server không gọi `accept()` đủ nhanh, accept queue có thể đầy. Nguyên nhân có thể là:

- Thread xử lý kết nối bị block trong công việc lâu.
- Ứng dụng xử lý tuần tự một client và không quay lại `accept()`.
- Server thiếu CPU, bộ nhớ hoặc file descriptor.
- Lưu lượng kết nối tăng đột biến.
- Kết nối đến bị giữ lâu trước khi ứng dụng nhận.

Tăng backlog có thể hấp thụ burst ngắn, nhưng không giải quyết việc ứng dụng không xử lý kết nối đủ nhanh. Cần đo tốc độ accept, thời gian xử lý, số kết nối đồng thời và tài nguyên hệ thống.

## 8. Phục vụ nhiều client đồng thời

Một server thường giữ một listening socket và tạo connected socket cho từng client. Cách xử lý connected socket có thể khác nhau:

### Một thread cho mỗi kết nối

Sau `accept()`, server tạo thread xử lý `client_fd`. Cách này dễ hiểu và phù hợp số kết nối vừa phải, nhưng tạo nhiều thread sẽ tiêu tốn stack, bộ nhớ và chi phí scheduling.

### Process hoặc worker pool

Server có thể chuyển connected socket cho process/worker khác. Một pool hữu hạn giúp kiểm soát số tác vụ đồng thời và tránh tạo process vô hạn khi tải tăng.

### I/O multiplexing

Server có thể dùng `select()`, `poll()`, `epoll` trên Linux hoặc `kqueue` trên BSD/macOS để theo dõi nhiều connected socket trong một hoặc vài thread. Listener cũng có thể được đưa vào bộ theo dõi; khi listener readable, có kết nối chờ để `accept()`.

### Non-blocking accept

Listener non-blocking cho phép `accept()` trả ngay nếu chưa có kết nối chờ, thường với lỗi `EAGAIN` hoặc `EWOULDBLOCK` trên POSIX. Event loop chỉ gọi `accept()` khi listener báo readable và thường lặp accept cho đến khi hết hàng đợi. Trên Windows, tên lỗi và API khác nhau.

Dù dùng mô hình concurrency nào, connected socket vẫn đại diện cho một TCP connection riêng. Không được dùng chung một connected socket để thay thế các kết nối của nhiều client độc lập.

## 9. Vòng đời và đóng socket

Listener và connected socket có vòng đời tách biệt:

- Đóng connected socket kết thúc hoặc bắt đầu quá trình đóng của kết nối đó; các connected socket khác và listener không tự bị đóng theo.
- Đóng listener ngừng nhận kết nối mới. Các connected socket đã được `accept()` vẫn tồn tại nếu ứng dụng còn giữ handle của chúng.
- Khi server dừng hoàn toàn, ứng dụng thường đóng các connected socket đang mở rồi đóng listener.

TCP đóng kết nối theo hướng độc lập. `shutdown(fd, SHUT_WR)` có thể báo rằng ứng dụng không gửi thêm dữ liệu ở chiều gửi nhưng vẫn tiếp tục đọc chiều còn lại. `close()` giải phóng descriptor; hành vi TCP đóng hoàn toàn còn phụ thuộc trạng thái, dữ liệu đang chờ, cấu hình linger và API hệ điều hành.

Đóng listener không đồng nghĩa gửi FIN cho tất cả client đã accept. Nếu cần dừng server có trật tự, ứng dụng nên ngừng nhận mới, thông báo hoặc hoàn tất các kết nối đang hoạt động theo chính sách, sau đó đóng từng connected socket và cuối cùng đóng listener.

## 10. Các lỗi thường gặp khi dùng accept

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `bind()` báo address in use | Port đã được socket khác dùng, hoặc trạng thái socket trước đó ảnh hưởng bind | Kiểm tra listener/connection đang dùng port và chính sách reuse |
| `listen()` thất bại | Socket chưa bind phù hợp, loại socket không hỗ trợ hoặc lỗi tài nguyên | Kiểm tra thứ tự gọi API, socket type và lỗi hệ thống |
| `accept()` block mãi | Không có kết nối hoàn tất đang chờ | Kiểm tra client SYN, firewall, server SYN-ACK và event loop |
| `accept()` trả `EAGAIN` | Listener non-blocking nhưng hàng đợi hiện không có kết nối | Chờ readiness event rồi thử lại |
| `accept()` lỗi `EMFILE` | Process hết file descriptor | Kiểm tra giới hạn descriptor và đóng handle bị rò rỉ |
| Client connect timeout/refused | Listener không tồn tại, firewall drop/reject, queue hoặc server lỗi | Đối chiếu socket state và packet capture hai đầu |
| Server có SYN nhưng ứng dụng không thấy client | Handshake chưa hoàn tất, accept queue đầy hoặc ứng dụng không gọi accept | Kiểm tra SYN/SYN-ACK/ACK, backlog và tốc độ accept |

Không nên suy ra mọi lỗi `connect()` là do `accept()`. Handshake có thể thất bại trước khi kết nối vào accept queue; ngược lại, `connect()` có thể thành công dù ứng dụng server chưa gọi `accept()` ngay lúc đó.

## 11. Quan sát listener và connected socket trên hệ điều hành

### Linux

`ss` giúp phân biệt socket đang lắng nghe với các kết nối đã thiết lập:

```bash
ss -ltnp
ss -tnp
```

- `ss -ltnp` hiển thị TCP listener, local address/port và tiến trình nếu quyền cho phép.
- `ss -tnp` hiển thị các TCP socket không phải listener, bao gồm nhiều kết nối đã thiết lập và trạng thái đóng.

Có thể lọc theo port:

```bash
ss -ltnp 'sport = :8080'
ss -tnp 'sport = :8080'
```

### Windows

Trên Windows, có thể dùng:

```powershell
Get-NetTCPConnection -State Listen
Get-NetTCPConnection -State Established
netstat -ano -p tcp
```

`Get-NetTCPConnection` cho biết local/remote endpoint và state; `netstat -ano` bổ sung PID để liên hệ socket với tiến trình. Quyền quản trị có thể cần thiết để xem đầy đủ thông tin tiến trình.

### Wireshark

Packet capture giúp kiểm tra handshake và dữ liệu của từng kết nối:

| Display filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | SYN đầu tiên từ client |
| `tcp.flags.syn == 1 && tcp.flags.ack == 1` | SYN-ACK từ server |
| `tcp.flags.ack == 1 && tcp.len > 0` | Segment có ACK và payload TCP |
| `tcp.port == 8080` | Lưu lượng có một đầu dùng TCP port 8080 |
| `tcp.stream eq 0` | Giới hạn vào một TCP stream |

Wireshark không thể trực tiếp hiển thị một listening socket chỉ từ packet capture. Listener là trạng thái cục bộ của kernel; capture chỉ cho thấy các packet đi qua điểm quan sát. Hãy kết hợp `ss`/`netstat` với packet capture để xác định listener có tồn tại và handshake có hoàn tất hay không.

## 12. Ví dụ điều tra server không nhận được client

Giả sử client gọi `connect()` đến `192.0.2.10:8080` nhưng ứng dụng server không ghi log khi có client.

1. Trên server, dùng `ss -ltnp` để xác nhận listener đang bind đúng địa chỉ và port.
2. Trên client hoặc điểm mạng gần client, kiểm tra SYN có được gửi đi không.
3. Trên server, kiểm tra SYN có đến interface không.
4. Nếu SYN đến nhưng không có SYN-ACK, kiểm tra firewall, listener bind address, backlog/SYN handling và tài nguyên kernel.
5. Nếu có SYN-ACK nhưng không thấy ACK cuối, kiểm tra đường về, NAT, firewall hoặc client.
6. Nếu handshake hoàn tất, kiểm tra accept queue và xem tiến trình có gọi `accept()` không.
7. Nếu `accept()` trả về connected socket nhưng ứng dụng không đọc dữ liệu, kiểm tra worker, event loop, buffer và lỗi `recv()`.

Các trường hợp có biểu hiện giống nhau nhưng nguyên nhân khác nhau. Ví dụ, listener chỉ bind `127.0.0.1` sẽ không nhận kết nối từ máy khác qua địa chỉ mạng; listener bind `0.0.0.0` có thể nhận trên nhiều interface IPv4. Vì vậy, cần xác minh địa chỉ bind chứ không chỉ kiểm tra port có xuất hiện trong cấu hình.

## 13. Những hiểu lầm cần tránh

**“`accept()` biến listening socket thành connected socket.”** Không đúng. `accept()` trả về một socket mới cho kết nối cụ thể; listener vẫn tiếp tục ở trạng thái chờ.

**“Server chỉ có thể nhận một client trên một port.”** Không đúng. Một listener có thể có nhiều connected socket cùng local port, được phân biệt bằng tuple local/remote.

**“Handshake chỉ hoàn tất khi ứng dụng gọi `accept()`.”** Không đúng. TCP stack xử lý handshake; `accept()` lấy kết nối đã hoàn tất từ hàng đợi để ứng dụng sử dụng.

**“Đóng listener sẽ đóng tất cả client đã accept.”** Không đúng. Connected socket có vòng đời riêng; ứng dụng phải quản lý và đóng từng socket đó.

**“Backlog là giới hạn tổng số client đồng thời.”** Không đúng. Backlog liên quan hàng đợi kết nối chờ accept; số kết nối đang phục vụ còn phụ thuộc tài nguyên và thiết kế ứng dụng.

**“Một connected socket có thể dùng cho mọi client.”** Không đúng. Mỗi TCP connection có trạng thái và tuple riêng; server cần giữ handle riêng cho từng kết nối.

## 14. Quy trình thiết kế và kiểm tra

Khi xây dựng hoặc chẩn đoán TCP server:

1. Chọn địa chỉ bind rõ ràng: loopback, một interface cụ thể hay wildcard.
2. Tạo listening socket, bind và listen đúng thứ tự.
3. Chọn backlog phù hợp với burst kết nối và tốc độ accept; kiểm tra giới hạn kernel.
4. Gọi accept trong vòng lặp hoặc event loop, xử lý lỗi và non-blocking đúng cách.
5. Quản lý mỗi connected socket như một kết nối độc lập; không nhầm với listener.
6. Dùng worker pool hoặc I/O multiplexing để xử lý số lượng client phù hợp.
7. Định nghĩa framing, timeout, giới hạn buffer và chính sách đóng kết nối.
8. Khi có lỗi, kết hợp socket state, log ứng dụng và packet capture để xác định lỗi nằm ở handshake, accept queue hay xử lý dữ liệu.

Listening socket là điểm tiếp nhận kết nối mới; connected socket là kênh TCP riêng để trao đổi byte với một peer. `bind()` và `listen()` chuẩn bị listener, TCP handshake tạo kết nối trong kernel, còn `accept()` trao handle của kết nối đó cho ứng dụng. Giữ rõ sự tách biệt này giúp server phục vụ nhiều client trên cùng port, quản lý vòng đời socket chính xác và chẩn đoán được sự cố ở đúng giai đoạn.
