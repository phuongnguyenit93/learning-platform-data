# Đóng kết nối, half-close, TIME_WAIT và reset

## 1. Vì sao TCP cần quy trình đóng kết nối?

TCP cung cấp một luồng byte tin cậy, có thứ tự giữa hai endpoint. Kết nối TCP hỗ trợ truyền dữ liệu theo cả hai hướng độc lập. Khi một ứng dụng hoàn tất trao đổi, hai phía cần thông báo rằng mình sẽ không gửi thêm dữ liệu, đồng thời xử lý dữ liệu đang nằm trong bộ đệm và các segment còn trên mạng.

TCP có quy trình đóng kết nối có trật tự. Mỗi hướng truyền có thể kết thúc riêng bằng cờ **FIN**. Bên nhận xác nhận FIN bằng **ACK**; sau đó bên kia vẫn có thể tiếp tục gửi dữ liệu theo hướng ngược lại. Khi cả hai hướng đều kết thúc, kết nối đi tới trạng thái đóng. Một endpoint còn giữ trạng thái **TIME_WAIT** trong một khoảng thời gian để xử lý segment cũ và retransmission của FIN.

TCP cũng có thể bị kết thúc đột ngột bằng **RST (reset)**. RST báo rằng kết nối bị hủy ngay, không thực hiện trao đổi FIN/ACK bình thường. Ứng dụng có thể nhận lỗi thay vì EOF bình thường.

Hiểu các cơ chế này giúp giải thích những tình huống thường gặp: client đã gửi xong request nhưng vẫn cần đọc response; server giữ nhiều socket ở CLOSE_WAIT; máy khách thấy nhiều TIME_WAIT; hoặc ứng dụng báo Connection reset by peer.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối TCP state machine, socket API, tiến trình, bộ đệm kernel, truyền dữ liệu tin cậy và vận hành dịch vụ mạng.

## 2. TCP là kênh truyền hai chiều độc lập

Một kết nối TCP được nhận diện bởi bộ bốn địa chỉ và cổng:

- Địa chỉ IP nguồn.
- Cổng nguồn.
- Địa chỉ IP đích.
- Cổng đích.

Hai endpoint có thể đồng thời gửi dữ liệu. TCP không định nghĩa một bên luôn là client gửi và bên kia luôn là server nhận sau khi kết nối đã thiết lập.

Có thể hình dung kết nối như hai luồng byte:

~~~text
Endpoint A                         Endpoint B
    |                                  |
    |---------- byte stream A -> B --->|
    |<--------- byte stream B -> A ----|
    |                                  |
    +------ hai hướng độc lập --------+
~~~

Khi A gửi FIN, A chỉ tuyên bố rằng A sẽ không gửi thêm byte nào theo hướng A → B. B vẫn có thể gửi dữ liệu theo hướng B → A cho tới khi B cũng kết thúc hướng gửi của mình.

Đây là nền tảng của **half-close**. Đóng một hướng không đồng nghĩa toàn bộ kết nối đã biến mất.

## 3. FIN có ý nghĩa gì?

FIN là cờ TCP cho biết bên gửi đã hoàn tất luồng byte theo hướng đó. FIN được đặt sau những byte dữ liệu đã gửi trước nó trong cùng luồng.

Khi TCP nhận FIN hợp lệ:

1. Các byte dữ liệu đứng trước FIN được đưa lên ứng dụng theo thứ tự.
2. TCP xác nhận FIN bằng ACK.
3. Khi ứng dụng đọc hết dữ liệu đã nhận, lời gọi recv() có thể trả về 0 để báo EOF ở hướng nhận đó.
4. Ứng dụng vẫn có thể gửi dữ liệu theo hướng ngược lại nếu chưa đóng hướng gửi của mình.

FIN cũng chiếm một số thứ tự (sequence number) trong không gian sequence của TCP, giống SYN. Vì vậy, ACK xác nhận FIN thường có acknowledgement number bằng sequence number của FIN cộng một.

FIN có thể đi cùng segment chứa dữ liệu cuối. Do đó, FIN không nhất thiết là một gói riêng biệt chỉ chứa cờ điều khiển.

## 4. ACK của FIN xác nhận điều gì?

ACK cho FIN xác nhận rằng TCP ở phía nhận đã nhận được vị trí FIN trong luồng sequence. Nó không chứng minh ứng dụng từ xa đã xử lý xong nghiệp vụ hoặc đã ghi dữ liệu xuống đĩa.

Cần phân biệt các mức xác nhận:

- send() trả về thành công: dữ liệu đã được chấp nhận vào bộ đệm gửi cục bộ theo kết quả API.
- TCP ACK: TCP peer đã nhận các byte tương ứng ở tầng giao vận.
- Ứng dụng peer đọc dữ liệu: tiến trình đã lấy dữ liệu khỏi socket receive buffer.
- Ứng dụng peer commit nghiệp vụ: thao tác đã được thực hiện theo logic ứng dụng.
- Dữ liệu được lưu bền vững: hệ thống lưu trữ đã đáp ứng hợp đồng durability tương ứng.

Một ACK TCP không thay thế acknowledgement ở tầng ứng dụng. Nếu client cần biết một đơn hàng đã được tạo, server phải trả response nghiệp vụ hoặc cung cấp API truy vấn trạng thái.

## 5. Quy trình đóng TCP thông thường: four-way close

Trong trường hợp phổ biến, A chủ động đóng trước:

1. A gửi FIN để kết thúc hướng A → B.
2. B xác nhận FIN bằng ACK.
3. Khi B hoàn tất gửi dữ liệu, B gửi FIN.
4. A xác nhận FIN của B bằng ACK.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B

    A->>B: FIN
    B-->>A: ACK
    Note over A: A đã đóng hướng gửi
    Note over B: B có thể tiếp tục gửi dữ liệu
    B->>A: FIN
    A-->>B: ACK
    Note over A: A vào TIME_WAIT
    Note over B: B có thể đóng hoàn toàn
~~~

Đây thường được gọi là four-way handshake hoặc four-way close vì có hai FIN và hai ACK. Trong một số trường hợp ACK có thể được gộp với dữ liệu hoặc FIN khác, nên số segment quan sát được không nhất thiết luôn đúng bốn gói riêng biệt.

TCP không yêu cầu hai ứng dụng gọi close() cùng lúc. Một bên có thể đóng hướng gửi trước và chờ bên kia hoàn tất.

## 6. Ví dụ sequence number khi đóng

Giả sử A đã gửi byte cuối cùng có sequence number 999. FIN tiếp theo dùng sequence number 1000. Khi B nhận FIN, ACK kế tiếp là 1001 vì FIN tiêu thụ một sequence number.

~~~text
A -> B: FIN, seq=1000
B -> A: ACK, ack=1001

B -> A: FIN, seq=5000
A -> B: ACK, ack=5001
~~~

Các số trên chỉ để minh họa. Sequence number thực tế được khởi tạo theo cơ chế TCP và tăng theo số byte dữ liệu đã truyền. FIN được sắp thứ tự trong cùng luồng byte, vì vậy B không thể thấy EOF trước những byte đứng trước FIN đã được TCP giao lên luồng.

## 7. Các trạng thái TCP liên quan đến đóng kết nối

TCP dùng state machine để quản lý vòng đời kết nối. Các trạng thái quan trọng trong quá trình đóng:

| Trạng thái | Ý nghĩa |
|---|---|
| ESTABLISHED | Hai hướng truyền dữ liệu đang hoạt động |
| FIN_WAIT_1 | Endpoint đã gửi FIN và đang chờ ACK của FIN hoặc FIN từ peer |
| FIN_WAIT_2 | FIN của endpoint đã được ACK; đang chờ peer gửi FIN |
| CLOSE_WAIT | Đã nhận FIN từ peer và ACK nó; ứng dụng cục bộ chưa đóng hướng gửi |
| CLOSING | Hai bên đóng gần như đồng thời; endpoint đã nhận FIN trước khi FIN của mình được ACK |
| LAST_ACK | Endpoint ở CLOSE_WAIT đã gửi FIN và đang chờ ACK cuối |
| TIME_WAIT | Đã hoàn thành trao đổi FIN/ACK và đang giữ trạng thái chờ hết 2MSL |
| CLOSED | Không còn kết nối TCP ở endpoint đó |

Ngoài ra, LISTEN, SYN_SENT và SYN_RECEIVED thuộc giai đoạn thiết lập kết nối. Không cần hiểu mọi trạng thái chỉ qua tên; cần theo dõi sự kiện FIN, ACK và RST gây chuyển trạng thái.

## 8. Đường đi trạng thái khi A chủ động đóng

Khi A đang ở ESTABLISHED và gọi close() hoặc shutdown(SHUT_WR) theo cách đóng hướng gửi có trật tự, TCP thường chuyển sang FIN_WAIT_1 sau khi phát FIN.

~~~mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> FIN_WAIT_1: Gửi FIN
    FIN_WAIT_1 --> FIN_WAIT_2: Nhận ACK của FIN
    FIN_WAIT_2 --> TIME_WAIT: Nhận FIN của peer, gửi ACK
    TIME_WAIT --> CLOSED: Hết 2MSL
~~~

Nếu peer gửi FIN trước khi ACK của FIN cục bộ tới, endpoint có thể đi qua CLOSING. Nếu FIN và ACK đến theo thứ tự khác nhau, state machine xử lý theo các sự kiện TCP thực tế.

TIME_WAIT xuất hiện sau khi endpoint đã gửi ACK cuối cho FIN của peer. Nó không có nghĩa ứng dụng vẫn đang đọc hoặc ghi dữ liệu.

## 9. Đường đi trạng thái khi B nhận FIN trước

B nhận FIN từ A khi đang ESTABLISHED:

1. B gửi ACK xác nhận FIN.
2. TCP của B chuyển sang CLOSE_WAIT.
3. Ứng dụng B nhận EOF sau khi đọc hết dữ liệu đã nhận.
4. Ứng dụng B có thể tiếp tục gửi response hoặc dữ liệu còn lại.
5. Khi ứng dụng B đóng hướng gửi, TCP gửi FIN và chuyển sang LAST_ACK.
6. Khi ACK cho FIN được nhận, B chuyển sang CLOSED.

~~~mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> CLOSE_WAIT: Nhận FIN, gửi ACK
    CLOSE_WAIT --> LAST_ACK: Ứng dụng đóng hướng gửi
    LAST_ACK --> CLOSED: Nhận ACK của FIN
    CLOSED --> [*]
~~~

CLOSE_WAIT có thể tồn tại hợp lệ trong khi ứng dụng đang xử lý request hoặc gửi response. Nhưng nếu nhiều socket nằm ở CLOSE_WAIT lâu bất thường, thường cần kiểm tra ứng dụng có bỏ quên close() hay không.

## 10. Half-close là gì?

**Half-close** là trạng thái một endpoint đã kết thúc hướng gửi của mình nhưng vẫn giữ hướng nhận hoạt động.

Ví dụ, client gửi một request có độ dài không được khai báo trước. Sau khi gửi hết request, client gọi shutdown(SHUT_WR). Server đọc tới EOF và biết rằng client không còn gửi thêm byte trong request. Server vẫn có thể xử lý dữ liệu đã nhận rồi gửi response về client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: Request bytes
    C->>S: FIN (shutdown write)
    Note over S: recv() đọc hết dữ liệu rồi trả 0
    S->>C: Response bytes
    S->>C: FIN
    C-->>S: ACK
    Note over C: Client nhận response và EOF
~~~

Half-close hữu ích khi giao thức ứng dụng dùng EOF để đánh dấu kết thúc đầu vào. Tuy nhiên, nếu giao thức cần giữ kết nối để gửi nhiều request/response, nên dùng framing như length prefix, delimiter hoặc message format thay vì đóng hướng gửi sau mỗi request.

## 11. shutdown() và close() khác nhau thế nào?

Socket API cung cấp hai thao tác có mục đích khác nhau.

| API | Ý nghĩa |
|---|---|
| shutdown(fd, SHUT_RD) | Tắt khả năng nhận ở phía ứng dụng cục bộ theo ngữ nghĩa của nền tảng |
| shutdown(fd, SHUT_WR) | Kết thúc hướng gửi; TCP có thể gửi FIN sau dữ liệu đã xếp hàng |
| shutdown(fd, SHUT_RDWR) | Tắt cả hai hướng giao tiếp |
| close(fd) | Đóng file descriptor; socket được giải phóng khi không còn tham chiếu descriptor liên quan |

shutdown() thay đổi trạng thái giao tiếp của socket nhưng không đóng file descriptor. Ứng dụng vẫn cần close() để giải phóng descriptor.

close() không phải lời hứa rằng peer đã nhận hoặc xử lý mọi byte. Hành vi cụ thể còn phụ thuộc dữ liệu đang chờ, tham chiếu descriptor khác, SO_LINGER và hệ điều hành. Khi cần half-close, hãy dùng shutdown(SHUT_WR) một cách rõ ràng thay vì dựa vào chi tiết ngầm của close().

Nếu socket được chia sẻ qua dup() hoặc fork(), một descriptor có thể được close trong khi descriptor khác vẫn giữ tham chiếu tới cùng socket. Khi đó, việc đóng một descriptor chưa chắc đã kết thúc kết nối TCP.

## 12. Ví dụ C: gửi xong request rồi đọc response

Ví dụ sau giả định fd là socket TCP đã kết nối. Client gửi toàn bộ request, gọi shutdown(SHUT_WR) để báo kết thúc phần gửi, rồi tiếp tục đọc response tới EOF.

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>

int send_all(int fd, const char *data, size_t length) {
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, data + sent, length - sent, 0);

        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }

        if (n == 0) {
            return -1;
        }

        sent += (size_t)n;
    }

    return 0;
}

int exchange(int fd) {
    /* fd là socket TCP đã connect; ví dụ giả định socket blocking. */
    const char request[] = "QUERY report\n";

    if (send_all(fd, request, sizeof(request) - 1) < 0) {
        perror("send");
        close(fd);
        return 1;
    }

    if (shutdown(fd, SHUT_WR) < 0) {
        perror("shutdown");
        close(fd);
        return 1;
    }

    char buffer[1024];
    for (;;) {
        ssize_t n = recv(fd, buffer, sizeof(buffer), 0);

        if (n > 0) {
            (void)fwrite(buffer, 1, (size_t)n, stdout);
            continue;
        }

        if (n == 0) {
            /* Peer đã kết thúc hướng gửi: nhận EOF. */
            break;
        }

        if (errno == EINTR) {
            continue;
        }

        perror("recv");
        close(fd);
        return 1;
    }

    close(fd);
    return 0;
}
~~~

Trong chương trình thực tế, cần xử lý việc tạo socket, connect(), timeout, hủy tác vụ và lỗi của stdout. Nếu dùng socket nonblocking, send() và recv() còn có thể trả EAGAIN/EWOULDBLOCK và cần poll/epoll hoặc cơ chế tương đương.

Trên POSIX, send() cũng có thể làm tiến trình nhận SIGPIPE nếu peer đã đóng/reset hướng nhận; nếu không xử lý tín hiệu này, tiến trình có thể kết thúc trước khi kiểm tra giá trị trả về. Ứng dụng production cần cấu hình xử lý SIGPIPE hoặc dùng cơ chế tương đương của nền tảng, chẳng hạn MSG_NOSIGNAL trên Linux.

Điểm cốt lõi: shutdown(SHUT_WR) không ngăn client đọc response. Client chỉ đóng descriptor sau khi đã đọc xong hoặc quyết định hủy kết nối.

## 13. EOF ở recv() có nghĩa gì?

Với stream socket TCP, recv() trả về 0 khi peer đã đóng hướng gửi và toàn bộ dữ liệu trước FIN đã được đọc hết.

Điều đó có nghĩa:

- Không còn byte mới nào sẽ đến từ peer theo hướng đó.
- Dữ liệu đã nhận trước FIN vẫn có thể còn trong receive buffer và phải được đọc hết trước khi recv() trả 0.
- Local endpoint vẫn có thể gửi dữ liệu nếu hướng gửi chưa bị shutdown hoặc close.
- EOF không có nghĩa toàn bộ kết nối đã đóng ở cả hai phía.
- EOF không chứng minh ứng dụng peer đã commit hoặc lưu bền vững dữ liệu.

recv() trả về 0 khác với recv() trả -1. Giá trị -1 kèm errno biểu thị lỗi; giá trị 0 trên stream biểu thị kết thúc luồng dữ liệu bình thường.

## 14. Ứng dụng nên đóng theo trình tự nào?

Một quy trình graceful shutdown ở tầng ứng dụng thường gồm:

1. Ngừng nhận công việc mới trên kết nối.
2. Hoàn tất hoặc hủy các request đang xử lý theo chính sách.
3. Gửi response hoặc dữ liệu cuối cùng.
4. Gọi shutdown(SHUT_WR) nếu cần báo không gửi thêm dữ liệu.
5. Tiếp tục đọc cho tới EOF hoặc deadline đóng đã định.
6. Gọi close() để giải phóng descriptor.
7. Ghi log kết quả đóng và lỗi nếu có.

Không phải ứng dụng nào cũng phải đợi EOF từ peer. Nếu giao thức cho phép đóng ngay sau khi gửi response, ứng dụng có thể dùng quy trình ngắn hơn. Điều quan trọng là quy tắc đóng phải phù hợp protocol và không làm mất response đang cần gửi.

Một server có thể ngừng accept kết nối mới trước, sau đó drain các kết nối đang hoạt động trong một khoảng thời gian. Khi hết deadline graceful shutdown, nó có thể hủy những kết nối còn lại theo chính sách.

## 15. TIME_WAIT là gì?

**TIME_WAIT** là trạng thái TCP được giữ sau khi endpoint đã gửi ACK cuối cho FIN của peer trong quá trình đóng thông thường. Thời gian chờ theo mô hình TCP cổ điển là **2MSL** (two Maximum Segment Lifetimes).

MSL là giới hạn thời gian một segment có thể tồn tại trong mạng theo mô hình giao thức. Giá trị timer cụ thể là quyết định triển khai của hệ điều hành và có thể khác nhau; không nên mặc định mọi hệ điều hành dùng cùng một số giây.

TIME_WAIT là trạng thái ở tầng TCP kernel. Ứng dụng thường đã đóng descriptor và không còn xử lý dữ liệu ở socket đó.

## 16. Vì sao TCP cần TIME_WAIT?

TIME_WAIT giải quyết hai vấn đề chính.

### 16.1. Có thể gửi lại ACK cuối nếu FIN bị retransmit

Giả sử A gửi ACK cuối cho FIN của B nhưng ACK bị mất. B không biết FIN đã được xác nhận nên có thể retransmit FIN. Nếu A đã xóa hoàn toàn trạng thái kết nối, A có thể không xử lý đúng segment lặp đó.

Trong TIME_WAIT, A còn giữ đủ trạng thái để trả lời lại ACK khi nhận FIN retransmission hợp lệ.

### 16.2. Tránh segment cũ ảnh hưởng kết nối mới

Các segment cũ có thể bị trễ hoặc lặp trên mạng. Giữ TIME_WAIT giúp chúng hết thời gian tồn tại trước khi cùng bộ bốn địa chỉ/cổng được dùng lại theo cách có thể gây nhầm lẫn.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A (TIME_WAIT)
    participant B as Endpoint B

    A->>B: ACK cuối cho FIN
    Note over A: ACK bị mất
    B->>A: Retransmit FIN
    A-->>B: Gửi lại ACK
    Note over A: Tiếp tục giữ TIME_WAIT
    Note over B: Nhận ACK và đóng
~~~

TIME_WAIT vì vậy là một cơ chế bảo vệ tính đúng đắn của TCP, không phải dấu hiệu mặc định của lỗi hoặc rò rỉ socket.

## 17. Bên nào đi vào TIME_WAIT?

Trong quy trình đóng thông thường, endpoint chủ động đóng và gửi FIN trước thường là bên đi vào TIME_WAIT sau khi nhận FIN cuối cùng từ peer và gửi ACK.

Tuy nhiên, không nên hiểu “client luôn ở TIME_WAIT” hoặc “server luôn ở TIME_WAIT”. Vai trò client/server ở tầng ứng dụng không quyết định bên nào đóng chủ động. Server có thể chủ động đóng kết nối trước; client cũng có thể chờ server đóng.

Trong simultaneous close, cả hai endpoint đều chủ động gửi FIN và có thể cùng đi vào TIME_WAIT theo state machine.

## 18. TIME_WAIT có tiêu tốn tài nguyên không?

Mỗi kết nối TIME_WAIT giữ một phần trạng thái trong kernel, dù ứng dụng đã close descriptor. Nếu một dịch vụ tạo và đóng số lượng kết nối rất lớn trong thời gian ngắn, số entry TIME_WAIT có thể tăng đáng kể.

Điều này có thể góp phần gây áp lực lên:

- Bộ nhớ kernel dùng cho trạng thái TCP.
- Không gian cổng nguồn tạm thời (ephemeral ports) khi tạo nhiều kết nối outbound tới cùng đích.
- Khả năng bind hoặc tái sử dụng một bộ địa chỉ/cổng theo quy tắc TCP và hệ điều hành.

TIME_WAIT không giữ một process hoặc file descriptor ứng dụng mở. Kernel giữ trạng thái giao vận trong thời gian cần thiết.

Trước khi điều chỉnh timer hoặc socket options, hãy đo số kết nối, tốc độ tạo kết nối, đích kết nối và phạm vi cổng. Connection pooling, keep-alive ở tầng ứng dụng và tái sử dụng kết nối có thể giảm churn tốt hơn việc cố xóa TIME_WAIT.

## 19. TIME_WAIT, SO_REUSEADDR và SO_REUSEPORT

Hai socket option thường bị nhầm:

- **SO_REUSEADDR:** thay đổi quy tắc bind địa chỉ/cổng theo hệ điều hành. Nó thường hữu ích khi khởi động lại server và bind lại listening address, nhưng không phải lệnh xóa mọi TIME_WAIT hoặc bảo đảm tái sử dụng tùy ý cùng một TCP 4-tuple.
- **SO_REUSEPORT:** trên các hệ điều hành hỗ trợ, cho phép nhiều socket bind cùng địa chỉ/cổng trong một số điều kiện, thường dùng để phân phối kết nối giữa nhiều listener. Nó có mục đích khác SO_REUSEADDR.

Chi tiết bind và reuse khác nhau giữa Linux, BSD, macOS và Windows. Không nên sao chép một cấu hình socket option mà không kiểm tra semantics của nền tảng.

TIME_WAIT bảo vệ TCP khỏi segment cũ. Tắt hoặc rút ngắn cơ chế này một cách tùy tiện có thể gây lỗi khó tái hiện.

## 20. CLOSE_WAIT khác TIME_WAIT thế nào?

Hai trạng thái này thường bị nhầm vì đều có chữ WAIT trong tên.

| Trạng thái | Bên nào đã làm gì? | Điều gì còn chờ? |
|---|---|---|
| CLOSE_WAIT | Peer đã gửi FIN; kernel cục bộ đã ACK | Ứng dụng cục bộ chưa đóng hướng gửi |
| TIME_WAIT | Endpoint đã gửi ACK cuối cho FIN của peer | Kernel chờ hết 2MSL để xử lý retransmission và segment cũ |

Nhiều socket CLOSE_WAIT kéo dài thường gợi ý ứng dụng không đóng socket sau khi peer kết thúc hướng gửi. Cần kiểm tra đường code đọc EOF, xử lý lỗi và giải phóng tài nguyên.

Nhiều socket TIME_WAIT có thể là hành vi bình thường khi endpoint chủ động đóng nhiều kết nối ngắn. Cần xem tốc độ churn và áp lực cổng trước khi kết luận có lỗi.

## 21. FIN_WAIT_1, FIN_WAIT_2, CLOSING và LAST_ACK

Các trạng thái này giúp định vị bước đóng chưa hoàn tất:

- **FIN_WAIT_1:** endpoint đã gửi FIN nhưng chưa nhận ACK của FIN; có thể peer chưa nhận FIN hoặc ACK bị mất.
- **FIN_WAIT_2:** FIN cục bộ đã được ACK; endpoint đang chờ peer kết thúc hướng gửi. Đây là trạng thái hợp lệ trong half-close.
- **CLOSING:** hai bên cùng chủ động đóng; endpoint đã nhận FIN của peer trong khi FIN của mình chưa được ACK.
- **LAST_ACK:** endpoint đã nhận FIN từ peer, ứng dụng đóng hướng gửi và endpoint đã gửi FIN cuối; đang chờ ACK.

Một socket FIN_WAIT_2 tồn tại lâu có thể do peer giữ kết nối ở half-close nhưng không gửi FIN còn lại. Nếu ứng dụng chủ ý đợi dữ liệu tiếp theo từ peer, điều đó có thể hợp lệ; nếu không, cần xem timeout và logic giao thức.

## 22. RST là gì?

**RST (Reset)** là cờ TCP dùng để hủy hoặc từ chối một kết nối một cách đột ngột. RST không thực hiện quy trình FIN/ACK graceful close.

Một số tình huống có thể thấy RST:

- Client kết nối tới cổng không có ứng dụng lắng nghe; hệ thống đích có thể trả RST.
- Một endpoint nhận segment không phù hợp với trạng thái kết nối và phản hồi reset theo quy tắc TCP.
- Ứng dụng đóng socket theo chế độ abortive close.
- Thiết bị hoặc middlebox chủ động reset kết nối theo chính sách hoặc trạng thái của nó.

Ứng dụng thường nhận lỗi như ECONNRESET hoặc lỗi tương đương khi đọc/ghi trên socket đã bị reset. Mã lỗi cụ thể phụ thuộc API và hệ điều hành.

## 23. FIN, RST và timeout khác nhau ra sao?

| Hiện tượng | Ý nghĩa ở tầng TCP | Biểu hiện thường thấy |
|---|---|---|
| FIN | Kết thúc có trật tự một hướng byte stream | Peer đọc hết dữ liệu rồi nhận EOF |
| RST | Hủy hoặc từ chối kết nối đột ngột | Ứng dụng nhận lỗi reset |
| Timeout | Không nhận được phản hồi cần thiết trong thời gian chờ | Retransmission rồi lỗi timeout hoặc ứng dụng tự hết deadline |

Nếu một port đóng và host trả RST, client có thể biết nhanh kết nối bị từ chối. Nếu firewall âm thầm drop SYN, client thường phải chờ retransmission timeout. Không có RST không có nghĩa server đang hoạt động; mạng có thể đang mất gói hoặc đường đi bị blackhole.

RST không phải là một dạng FIN nhanh hơn. Nó thay đổi ý nghĩa kết thúc và có thể làm mất dữ liệu đang chờ xử lý.

## 24. Abortive close và SO_LINGER

Một ứng dụng có thể yêu cầu đóng socket theo chế độ abortive bằng cách cấu hình SO_LINGER với thời gian linger bằng 0 trên những nền tảng hỗ trợ semantics đó. Trong trường hợp phổ biến, thao tác close sẽ phát RST thay vì chờ đóng TCP có trật tự.

Điều này có thể hữu ích khi ứng dụng muốn hủy kết nối và không cần bảo toàn dữ liệu chưa được gửi/nhận hoàn tất. Nhưng nó có rủi ro:

- Dữ liệu đang chờ có thể bị bỏ.
- Peer nhận reset thay vì EOF bình thường.
- Ứng dụng peer có thể không phân biệt được thao tác nào đã commit trước reset.
- Hành vi chi tiết có thể khác giữa hệ điều hành và trạng thái socket.

Không nên dùng abortive close chỉ để tránh TIME_WAIT. TIME_WAIT là trạng thái của TCP phục vụ tính đúng đắn; reset có thể làm giao thức ứng dụng khó xử lý hơn.

## 25. RST có chứng minh thao tác nghiệp vụ chưa xảy ra không?

Không. Giả sử client gửi lệnh thanh toán, server xử lý và commit giao dịch, nhưng kết nối bị reset trước khi response tới client. Client thấy ECONNRESET nhưng giao dịch có thể đã thành công.

Đây là kết quả không xác định ở góc nhìn client. Ứng dụng cần:

- Idempotency key cho thao tác có tác dụng phụ.
- API truy vấn trạng thái bằng transaction ID.
- Cơ chế retry an toàn.
- Log/audit ở server để đối soát.
- Quy trình reconciliation nếu kết quả từ nhà cung cấp bên ngoài chưa rõ.

TCP bảo vệ việc truyền byte theo thứ tự và phát hiện một số lỗi truyền tải. TCP không cung cấp transaction semantics cho ứng dụng.

## 26. Đồng thời đóng (simultaneous close)

Hai endpoint có thể gọi shutdown(SHUT_WR) hoặc close gần như cùng lúc. Khi đó, mỗi bên gửi FIN trước khi nhận được FIN của bên kia.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B

    A->>B: FIN
    B->>A: FIN
    A-->>B: ACK
    B-->>A: ACK
    Note over A,B: Mỗi bên có thể đi qua CLOSING rồi TIME_WAIT
~~~

Trong tình huống này, cả hai endpoint thường đi từ FIN_WAIT_1 sang CLOSING khi nhận FIN của peer trước khi FIN cục bộ được ACK. Sau khi ACK của FIN cục bộ được nhận, endpoint chuyển sang TIME_WAIT.

Đây là một nhánh hợp lệ của TCP state machine. Không nên giả định luôn có một active closer duy nhất.

## 27. Đóng TCP ở tầng ứng dụng và TLS close_notify

Khi TLS chạy trên TCP, có hai lớp kết thúc:

- **TLS close_notify:** alert ở tầng TLS báo rằng sender kết thúc dữ liệu TLS một cách có trật tự.
- **TCP FIN:** kết thúc hướng byte stream ở tầng TCP.

Một ứng dụng TLS thường cần gửi close_notify trước khi đóng TCP theo quy trình graceful shutdown. Nếu TCP FIN hoặc RST xuất hiện khi TLS chưa nhận close_notify, thư viện TLS có thể báo unexpected EOF hoặc lỗi truncation tùy phiên bản và API.

TCP FIN không thay thế TLS close_notify. Ngược lại, TLS close_notify cũng không tự đóng socket TCP; sau khi trao đổi TLS kết thúc, ứng dụng vẫn phải giải phóng socket theo đúng API.

## 28. UDP có FIN, TIME_WAIT hay TCP reset state không?

UDP là giao thức datagram không kết nối theo nghĩa state machine của TCP. UDP không thiết lập byte stream, không có FIN/ACK close handshake và không có TIME_WAIT như TCP.

Khi ứng dụng gọi close() trên UDP socket, nó đóng descriptor cục bộ. Không có thông điệp UDP chuẩn nào được gửi để báo peer rằng socket đã đóng.

Nếu ứng dụng UDP cần phiên làm việc có vòng đời, nó phải tự định nghĩa:

- Message mở/đóng phiên.
- Timeout và lease.
- Heartbeat hoặc keepalive.
- Sequence number và chống replay nếu cần.
- Xác nhận, retry và xử lý mất gói.
- Cơ chế phát hiện peer không còn hoạt động.

ICMP Port Unreachable có thể được gửi khi datagram tới cổng UDP không có listener, nhưng đó không phải TCP RST và không tạo ra TCP state transition.

## 29. Chẩn đoán trạng thái socket trên Linux

Các công cụ thường dùng:

~~~sh
ss -tan
ss -tan state time-wait
ss -tan state close-wait
ss -tan state fin-wait-1
ss -tan state fin-wait-2
ss -tan state last-ack
~~~

Một số trường hữu ích trong output:

- Local Address:Port và Peer Address:Port.
- State.
- Recv-Q và Send-Q.
- Process hoặc PID nếu có quyền xem.
- Timer và retransmission information trong các chế độ hiển thị chi tiết.

Có thể xem socket của một process bằng:

~~~sh
ss -tanp
~~~

Công cụ netstat cũng có thể hiển thị TCP states trên hệ thống còn cài đặt nó. Trên Windows, có thể dùng Get-NetTCPConnection hoặc netstat -ano để xem trạng thái và PID.

Khi chẩn đoán, nên chụp trạng thái theo thời gian thay vì chỉ một lần. Một lượng TIME_WAIT cao trong thời gian ngắn có thể là bình thường; CLOSE_WAIT tăng liên tục thường đáng chú ý hơn.

## 30. Quy trình điều tra socket đóng bất thường

Khi dịch vụ gặp lỗi đóng kết nối, hãy kiểm tra theo thứ tự:

1. Xác định 4-tuple và process sở hữu socket.
2. Ghi nhận state hiện tại và thời gian socket ở trạng thái đó.
3. Kiểm tra log ứng dụng xem bên nào chủ động close hoặc shutdown.
4. Dùng packet capture để xem FIN, ACK, RST và retransmission.
5. Kiểm tra FIN có được ACK không và peer có gửi FIN ngược lại không.
6. Kiểm tra application protocol có yêu cầu half-close hay chờ EOF không.
7. Kiểm tra timeout, retry và deadline ở hai phía.
8. Kiểm tra socket descriptor có bị giữ qua dup(), fork() hoặc task khác không.
9. Với RST, kiểm tra lỗi ứng dụng, port listener, middlebox và SO_LINGER.
10. Với CLOSE_WAIT kéo dài, tìm đường code không close sau EOF hoặc lỗi.
11. Với TIME_WAIT nhiều, kiểm tra connection churn, hướng active close và ephemeral port usage.
12. Chỉ thay đổi socket option hoặc kernel tuning sau khi hiểu nguyên nhân và semantics của nền tảng.

Packet capture có thể cần quyền cao và có thể chứa dữ liệu nhạy cảm. Hãy giới hạn phạm vi capture và bảo vệ file trace theo chính sách tổ chức.

## 31. Các lỗi thường gặp khi đóng TCP

- **Coi FIN là đóng cả hai chiều:** FIN chỉ kết thúc hướng gửi của bên phát FIN.
- **Coi recv() trả 0 là toàn bộ kết nối đã đóng:** peer chỉ kết thúc hướng gửi; local vẫn có thể gửi.
- **Đóng socket ngay sau send():** dữ liệu có thể đã được chấp nhận cục bộ nhưng ứng dụng chưa biết peer xử lý ra sao.
- **Nhầm ACK TCP với commit nghiệp vụ:** ACK không chứng minh ứng dụng đã xử lý hoặc lưu bền vững.
- **Coi CLOSE_WAIT là lỗi kernel:** trạng thái này thường cho thấy peer đã FIN và ứng dụng cục bộ còn phải đóng.
- **Coi TIME_WAIT là rò rỉ:** TIME_WAIT thường là hành vi đúng và có chủ đích.
- **Cho rằng server luôn chịu TIME_WAIT:** bên active close mới thường đi vào TIME_WAIT; simultaneous close có thể khiến cả hai bên đi vào.
- **Dùng SO_REUSEADDR như nút xóa TIME_WAIT:** semantics bind/reuse phụ thuộc hệ điều hành.
- **Dùng RST để tránh TIME_WAIT:** có thể làm mất dữ liệu và khiến peer nhận lỗi đột ngột.
- **Cho rằng RST chứng minh request chưa được xử lý:** server có thể đã commit trước khi reset.
- **Không xử lý simultaneous close:** cả hai phía có thể cùng gửi FIN.
- **Nhầm TCP FIN với TLS close_notify:** chúng thuộc hai tầng giao thức khác nhau.
- **Áp dụng FIN/TIME_WAIT cho UDP:** UDP không có state machine đóng kết nối như TCP.

## 32. Checklist thiết kế graceful shutdown

Trước khi phát hành một dịch vụ mạng, hãy xác định:

1. Bên nào chủ động đóng trong từng tình huống?
2. Ứng dụng dùng FIN/EOF để báo hết request hay dùng framing riêng?
3. Có cần half-close để đọc response sau khi ngừng gửi không?
4. Dữ liệu đang chờ trong send buffer được xử lý thế nào?
5. Ứng dụng chờ peer FIN tới đâu và deadline graceful shutdown là bao lâu?
6. Có xử lý recv() trả 0 và lỗi reset riêng biệt không?
7. Có bảo vệ thao tác không idempotent khi kết quả không xác định không?
8. Có đóng mọi descriptor được chia sẻ hoặc nhân bản đúng cách không?
9. Có theo dõi CLOSE_WAIT, FIN_WAIT_2, TIME_WAIT và RST rate không?
10. Có chính sách drain kết nối khi deploy hoặc shutdown service không?
11. TLS close_notify có được xử lý trước TCP close không?
12. UDP session, nếu có, có timeout và thông điệp kết thúc riêng không?

## 33. Ghi nhớ

- TCP là byte stream hai chiều; hai hướng có thể kết thúc độc lập.
- FIN báo rằng sender không gửi thêm byte theo hướng đó; FIN tiêu thụ một sequence number.
- ACK cho FIN xác nhận ở tầng TCP, không xác nhận ứng dụng đã commit nghiệp vụ.
- Quy trình graceful close thường có hai FIN và hai ACK, nhưng segment có thể được gộp.
- Half-close cho phép một bên ngừng gửi nhưng tiếp tục nhận dữ liệu.
- shutdown(SHUT_WR) kết thúc hướng gửi; close() giải phóng descriptor khi không còn tham chiếu liên quan.
- recv() trả 0 khi peer đã FIN và dữ liệu trước FIN đã được đọc hết.
- CLOSE_WAIT là trạng thái ứng dụng cục bộ cần đóng hướng gửi; TIME_WAIT là trạng thái kernel sau ACK cuối.
- TIME_WAIT giữ 2MSL để xử lý retransmission và ngăn segment cũ ảnh hưởng kết nối mới.
- Bên active close thường vào TIME_WAIT; simultaneous close có thể khiến cả hai bên vào.
- RST hủy kết nối đột ngột; timeout là không nhận được phản hồi đúng hạn.
- RST không chứng minh thao tác nghiệp vụ chưa xảy ra; cần idempotency và truy vấn trạng thái.
- SO_REUSEADDR và SO_REUSEPORT có semantics khác nhau và phụ thuộc hệ điều hành.
- TLS close_notify là kết thúc ở tầng TLS; TCP FIN là kết thúc byte stream.
- UDP close chỉ đóng socket cục bộ; UDP không có FIN, TIME_WAIT hoặc TCP close state machine.

