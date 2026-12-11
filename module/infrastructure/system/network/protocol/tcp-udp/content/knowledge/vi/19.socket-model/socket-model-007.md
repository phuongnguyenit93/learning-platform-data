# Select, poll, epoll và kqueue ở mức khái niệm

Một máy chủ mạng có thể phải quản lý hàng trăm hoặc hàng nghìn socket cùng lúc. Nếu tạo một luồng riêng cho từng socket, chi phí bộ nhớ, lập lịch và đồng bộ có thể tăng nhanh. Một cách tiếp cận khác là dùng một vòng lặp sự kiện (event loop): chương trình theo dõi nhiều socket và chỉ xử lý socket khi thao tác I/O tương ứng có thể tiến hành mà không phải chờ.

`select`, `poll`, `epoll` và `kqueue` là các giao diện thường dùng để nhận thông báo về **readiness** của file descriptor hoặc socket. Readiness có nghĩa thao tác đọc/ghi/accept có khả năng tiến hành mà không bị chặn tại thời điểm kiểm tra. Các giao diện này không tự đọc dữ liệu, không tạo message boundary và không bảo đảm toàn bộ yêu cầu ứng dụng đã hoàn tất.

Các API có cách tổ chức khác nhau:

- `select` nhận các tập descriptor cần theo dõi và sửa các tập đó để chỉ ra descriptor sẵn sàng.
- `poll` nhận một mảng các descriptor cùng sự kiện quan tâm.
- `epoll` trên Linux duy trì một tập theo dõi trong kernel và trả về các sự kiện đã sẵn sàng.
- `kqueue` trên BSD và macOS dùng hàng đợi sự kiện với các bộ lọc (filters) cho socket và nhiều nguồn sự kiện khác.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giúp hiểu cách một máy chủ TCP/UDP theo dõi nhiều socket mà không cần chờ tuần tự trên từng socket. Sau bài học, bạn có thể phân biệt readiness với completion, chọn API phù hợp theo nền tảng và quy mô, giải thích level-triggered/edge-triggered, và nhận diện các lỗi thường gặp khi xây event loop.

## 1. Vì sao cần multiplexing I/O?

Giả sử máy chủ có 5.000 client đang giữ kết nối TCP. Phần lớn socket không có dữ liệu mới tại cùng một thời điểm. Nếu chương trình gọi `recv()` theo thứ tự trên từng socket ở chế độ blocking, một socket chưa có dữ liệu có thể làm luồng xử lý phải chờ và chưa kiểm tra được các socket khác.

I/O multiplexing cho phép một luồng chờ trên nhiều socket:

~~~text
             +------------------+
             | Event loop       |
             +------------------+
                |    |    |
        theo dõi|    |    |theo dõi
                v    v    v
             Socket A  B  C ... N
                |    |    |
                +----+----+
                     |
             API báo socket sẵn sàng
                     |
                     v
             Xử lý I/O tương ứng
~~~

Một vòng lặp sự kiện điển hình:

1. Tạo socket và cấu hình nonblocking nếu mô hình cần.
2. Đăng ký socket cùng loại sự kiện cần quan sát.
3. Chờ API trả về một hoặc nhiều sự kiện.
4. Xác định socket nào sẵn sàng và vì sao.
5. Thực hiện `accept`, `recv`, `send` hoặc thao tác phù hợp.
6. Cập nhật trạng thái và đăng ký sự kiện tiếp theo.
7. Lặp lại.

Mô hình này thường được gọi là readiness-based I/O. Nó giúp một luồng quản lý nhiều socket, nhưng ứng dụng vẫn cần xử lý trạng thái kết nối, buffer, timeout và lỗi.

## 2. Readiness khác completion như thế nào?

Đây là khác biệt quan trọng nhất khi học `select`, `poll`, `epoll` và `kqueue`.

**Readiness notification** báo rằng một thao tác I/O có thể tiến hành mà không bị chặn tại thời điểm thông báo. Ví dụ:

- Socket đọc được: có dữ liệu, có thể đọc EOF hoặc có lỗi cần xử lý.
- Socket ghi được: kernel hiện có thể nhận thêm một lượng dữ liệu gửi; điều đó không bảo đảm toàn bộ buffer ứng dụng sẽ được gửi ngay.
- Listening socket đọc được: có kết nối mới đang chờ để `accept()`.

**Completion notification** báo rằng một thao tác I/O bất đồng bộ đã hoàn tất. Chương trình nhận kết quả của thao tác đã gửi trước đó, chẳng hạn số byte đã đọc hoặc ghi.

| Thuộc tính | Readiness API | Completion API |
|---|---|---|
| Ý nghĩa sự kiện | Có thể thử thao tác I/O | Thao tác I/O đã hoàn tất |
| Ví dụ | `select`, `poll`, `epoll`, `kqueue` | I/O completion port (IOCP), nhiều API async |
| Sau sự kiện | Ứng dụng vẫn gọi `recv()`/`send()` | Ứng dụng lấy kết quả hoàn tất |
| Dữ liệu có thể xử lý | Có thể chỉ một phần; cần kiểm tra kết quả syscall | Theo kết quả completion được báo |

Không nên coi `epoll` là API completion. Khi `epoll_wait()` trả về `EPOLLIN`, chương trình vẫn phải gọi `recv()` để lấy byte. Nếu chỉ xử lý thông báo mà không đọc socket, dữ liệu vẫn nằm trong buffer kernel và sự kiện có thể tiếp tục xuất hiện.

## 3. Những loại sự kiện thường theo dõi

Với socket TCP, một event loop thường quan tâm:

- **Readable:** có dữ liệu để đọc, peer đóng chiều gửi, hoặc có trạng thái lỗi cần xử lý.
- **Writable:** socket có thể nhận thêm dữ liệu gửi vào kernel mà không chặn.
- **Hangup/peer shutdown:** kết nối đã đóng hoặc peer đã đóng một chiều.
- **Error:** có lỗi socket cần truy vấn và xử lý.
- **Accept readiness:** listening socket có kết nối đang chờ.

Với UDP socket:

- Readable nghĩa là có ít nhất một datagram đang chờ nhận hoặc có trạng thái cần xử lý.
- Writable nghĩa là socket có thể gửi thêm datagram ở thời điểm đó.
- Một datagram vẫn là một đơn vị riêng; event loop không biến UDP thành byte stream.

Writable readiness thường xuất hiện liên tục khi socket có chỗ trống trong send buffer. Vì vậy, không nên luôn theo dõi writable trên mọi socket nếu ứng dụng không có dữ liệu cần gửi; event loop có thể bị đánh thức quá nhiều lần. Một cách phổ biến là chỉ đăng ký writable khi còn dữ liệu trong hàng đợi gửi của ứng dụng.

## 4. Select: tập descriptor và chờ readiness

`select()` là một giao diện lâu đời để chờ nhiều descriptor. Ứng dụng truyền vào các tập descriptor cần theo dõi đọc, ghi và lỗi, cùng một timeout. Khi hàm trả về, các tập được cập nhật để chỉ còn descriptor sẵn sàng.

Luồng khái niệm:

~~~text
Chuẩn bị read_set / write_set / error_set
                |
                v
          select(...)
                |
        +-------+--------+
        |                |
     timeout          có sự kiện
        |                |
        v                v
     lặp lại       kiểm tra từng fd
                         |
                         v
                   recv/send/accept
~~~

Ví dụ C rút gọn:

~~~c
fd_set read_set;
FD_ZERO(&read_set);
FD_SET(listener_fd, &read_set);

struct timeval timeout;
timeout.tv_sec = 1;
timeout.tv_usec = 0;

int ready = select(listener_fd + 1,
                   &read_set, NULL, NULL, &timeout);
if (ready > 0 && FD_ISSET(listener_fd, &read_set)) {
    int client_fd = accept(listener_fd, NULL, NULL);
    /* Đăng ký client_fd trong vòng lặp tiếp theo. */
}
~~~

Đây là ví dụ minh họa cho POSIX. Mã thực tế cần xử lý `EINTR`, lỗi trả về, descriptor hợp lệ và việc khởi tạo lại các tập trước mỗi lần gọi.

Đặc điểm cần nhớ:

- Các tập descriptor thường phải được tạo hoặc sao chép lại trước mỗi lần `select()`, vì hàm sửa chúng để phản ánh readiness.
- Trên nhiều triển khai, `fd_set` có giới hạn số descriptor (`FD_SETSIZE`) và descriptor lớn nhất có thể bị giới hạn. Chi tiết phụ thuộc nền tảng.
- `select()` thường phải kiểm tra tập descriptor để tìm các socket sẵn sàng; chi phí tăng theo số descriptor được theo dõi.
- Timeout có thể bị thay đổi bởi lời gọi trên một số hệ thống, nên hãy khởi tạo lại trước lần gọi tiếp theo.

`select()` vẫn hữu ích cho chương trình nhỏ, tập socket ít hoặc khi cần giao diện phổ biến. Với số lượng lớn socket, giới hạn và chi phí quét có thể trở thành vấn đề.

## 5. Poll: mảng descriptor và sự kiện quan tâm

`poll()` theo dõi các descriptor qua một mảng `struct pollfd`. Mỗi phần tử chứa descriptor, các sự kiện muốn theo dõi và các sự kiện thực tế được trả về.

Các trường chính:

- `fd`: descriptor cần theo dõi.
- `events`: sự kiện ứng dụng quan tâm, chẳng hạn `POLLIN` hoặc `POLLOUT`.
- `revents`: sự kiện đã xảy ra do `poll()` điền vào.

Ví dụ:

~~~c
struct pollfd fds[2];

fds[0].fd = listener_fd;
fds[0].events = POLLIN;
fds[0].revents = 0;

fds[1].fd = client_fd;
fds[1].events = POLLIN;
fds[1].revents = 0;

int ready = poll(fds, 2, 1000); /* timeout tính bằng ms */
if (ready > 0) {
    if (fds[0].revents & POLLIN) {
        /* Có kết nối đang chờ accept(). */
    }
    if (fds[1].revents & POLLIN) {
        /* Có thể thử recv() trên client_fd. */
    }
}
~~~

So với `select()`, `poll()` không dùng ba tập bit và không có cùng giới hạn `FD_SETSIZE` theo cách đó. Tuy nhiên, trong cách dùng phổ biến, mỗi lần gọi vẫn truyền mảng descriptor và kernel/ứng dụng phải xét danh sách để tìm sự kiện. Khi theo dõi rất nhiều descriptor nhưng chỉ một số ít sẵn sàng, việc quét danh sách có thể tốn chi phí.

Các cờ thường gặp:

| Cờ | Ý nghĩa khái quát |
|---|---|
| `POLLIN` | Có thể đọc dữ liệu hoặc có trạng thái đọc cần xử lý |
| `POLLOUT` | Có thể ghi thêm dữ liệu |
| `POLLERR` | Có lỗi trên descriptor |
| `POLLHUP` | Hangup/đầu kia đã đóng theo trạng thái được báo |
| `POLLNVAL` | Descriptor không hợp lệ |
| `POLLPRI` | Có dữ liệu ưu tiên/out-of-band tùy loại descriptor |

`POLLERR`, `POLLHUP` và `POLLNVAL` có thể được trả về trong `revents` ngay cả khi không yêu cầu chúng trong `events`. Ứng dụng cần kiểm tra các cờ này, không chỉ nhìn `POLLIN`.

## 6. Epoll: Linux theo dõi tập sự kiện trong kernel

`epoll` là giao diện Linux được thiết kế để quản lý nhiều descriptor. Ứng dụng tạo một epoll instance, đăng ký hoặc cập nhật descriptor bằng `epoll_ctl()`, rồi chờ sự kiện bằng `epoll_wait()`.

Ba thao tác chính:

- `epoll_create1()`: tạo epoll instance.
- `epoll_ctl()`: thêm (`EPOLL_CTL_ADD`), sửa (`EPOLL_CTL_MOD`) hoặc xóa (`EPOLL_CTL_DEL`) descriptor được theo dõi.
- `epoll_wait()`: chờ và lấy danh sách sự kiện sẵn sàng.

~~~text
             epoll instance
             +-------------+
             | interest set| <--- epoll_ctl(ADD/MOD/DEL)
             +-------------+
                    |
                 kernel
                    |
             ready event list
                    |
                    v
              epoll_wait()
                    |
                    v
             ứng dụng xử lý fd
~~~

Điểm khác biệt khái niệm là ứng dụng không phải gửi lại toàn bộ danh sách descriptor trong mỗi lần chờ. Tập quan tâm được đăng ký và duy trì trong kernel; `epoll_wait()` trả các sự kiện đã sẵn sàng. Điều này thường phù hợp với máy chủ Linux quản lý số lượng lớn kết nối, đặc biệt khi chỉ một phần nhỏ socket có hoạt động tại một thời điểm.

Ví dụ khái niệm:

~~~c
int epfd = epoll_create1(EPOLL_CLOEXEC);

struct epoll_event ev;
ev.events = EPOLLIN;
ev.data.fd = listener_fd;
epoll_ctl(epfd, EPOLL_CTL_ADD, listener_fd, &ev);

struct epoll_event ready[128];
int n = epoll_wait(epfd, ready, 128, 1000);
for (int i = 0; i < n; i++) {
    int fd = ready[i].data.fd;
    if (ready[i].events & EPOLLIN) {
        /* Xử lý thao tác đọc/accept phù hợp với fd. */
    }
}
~~~

Đây là khung minh họa, không phải máy chủ hoàn chỉnh. Ứng dụng thực tế phải xử lý lỗi từng syscall, đóng descriptor, cập nhật interest set và quản lý trạng thái kết nối.

`epoll` không tự làm ứng dụng nhanh nếu phần xử lý mỗi sự kiện quá nặng. Một callback chặn lâu có thể trì hoãn mọi socket khác trong cùng event loop. Thường cần giữ callback ngắn, dùng nonblocking I/O và chuyển công việc CPU hoặc blocking sang worker phù hợp.

## 7. Level-triggered và edge-triggered

`epoll` hỗ trợ hai cách thông báo readiness thường được gọi là level-triggered (LT) và edge-triggered (ET).

### Level-triggered (LT)

Ở chế độ LT, nếu điều kiện readiness vẫn còn đúng, API tiếp tục báo sự kiện. Ví dụ, socket còn dữ liệu chưa đọc thì `EPOLLIN` có thể tiếp tục xuất hiện trong những lần `epoll_wait()` sau.

~~~text
Socket còn dữ liệu
       |
       v
EPOLLIN được báo
       |
Ứng dụng đọc một phần
       |
       v
Socket vẫn còn dữ liệu
       |
       v
EPOLLIN tiếp tục được báo
~~~

LT dễ dùng hơn vì ứng dụng có thể đọc từng phần và tiếp tục nhận thông báo khi còn dữ liệu. Tuy nhiên, nếu ứng dụng không xử lý sự kiện, nó có thể được đánh thức lặp lại cho cùng điều kiện readiness.

### Edge-triggered (ET)

Ở chế độ ET, thông báo tập trung vào sự chuyển đổi trạng thái readiness. Nếu socket chuyển từ không sẵn sàng sang sẵn sàng, ứng dụng nhận một thông báo. Nếu chỉ đọc một phần dữ liệu rồi dừng, socket vẫn có thể còn dữ liệu nhưng không có cạnh mới để báo lại theo cách ứng dụng mong đợi.

Vì vậy, với ET, quy tắc phổ biến là:

1. Đặt socket ở chế độ nonblocking.
2. Khi nhận `EPOLLIN`, đọc lặp cho đến khi `recv()` trả `EAGAIN` hoặc `EWOULDBLOCK`.
3. Khi nhận `EPOLLOUT`, ghi dữ liệu đang chờ cho đến khi hết dữ liệu hoặc `send()` trả `EAGAIN`/`EWOULDBLOCK`.
4. Nếu thao tác bị gián đoạn bởi `EINTR`, xử lý và tiếp tục phù hợp.

~~~c
for (;;) {
    ssize_t n = recv(fd, buffer, sizeof(buffer), 0);
    if (n > 0) {
        process_bytes(buffer, (size_t)n);
        continue;
    }
    if (n == 0) {
        /* Peer đóng chiều gửi có trật tự. */
        close_connection(fd);
        break;
    }
    if (errno == EINTR) {
        continue;
    }
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        /* Đã đọc hết dữ liệu hiện có. */
        break;
    }
    /* Xử lý lỗi socket khác. */
    close_connection(fd);
    break;
}
~~~

Nếu dùng ET mà chỉ đọc một lần rồi quay lại chờ, dữ liệu còn trong socket có thể không được xử lý cho đến khi có sự kiện mới. Đây là lỗi phổ biến dẫn đến kết nối tưởng như bị treo xử lý.

LT và ET không thay đổi semantics TCP hoặc UDP. Chúng chỉ thay đổi cách event API thông báo readiness cho ứng dụng.

## 8. Kqueue: hàng đợi sự kiện trên BSD và macOS

`kqueue` là cơ chế event notification có trên các hệ thống BSD và macOS. Ứng dụng tạo một queue bằng `kqueue()`, đăng ký thay đổi bằng `kevent()` và chờ sự kiện từ queue đó.

Khác với mô hình chỉ tập trung vào socket, kqueue dùng các filter để theo dõi nhiều loại nguồn sự kiện:

- `EVFILT_READ`: readiness đọc trên socket hoặc descriptor phù hợp.
- `EVFILT_WRITE`: readiness ghi.
- `EVFILT_TIMER`: timer.
- `EVFILT_SIGNAL`: tín hiệu.
- `EVFILT_VNODE`: một số thay đổi trên file.
- `EVFILT_PROC`: sự kiện tiến trình trên hệ thống hỗ trợ.

Một sự kiện được biểu diễn bằng `struct kevent`, có thể chứa định danh, filter, flags, fflags, dữ liệu và con trỏ người dùng. Cách dùng chi tiết phụ thuộc hệ điều hành và loại filter.

~~~text
Ứng dụng
   |
   +-- kevent(change list): đăng ký EVFILT_READ/WRITE
   |
   v
kqueue trong kernel
   |
   +-- socket readiness
   +-- timer
   +-- signal
   +-- vnode/process event
   |
   v
kevent(event list): lấy sự kiện đã xảy ra
~~~

Với socket, `EVFILT_READ` báo có dữ liệu để đọc hoặc trạng thái đọc cần xử lý. `EVFILT_WRITE` báo có thể ghi. Kqueue có các cờ như `EV_ADD`, `EV_DELETE`, `EV_ENABLE`, `EV_DISABLE`, `EV_CLEAR` và `EV_EOF`.

`EV_CLEAR` tạo hành vi thông báo theo kiểu clear/edge-like: sau khi sự kiện được trả về, trạng thái được clear theo quy tắc của filter. Ứng dụng phải xử lý đủ điều kiện readiness, thường bằng cách dùng nonblocking I/O và đọc/ghi cho đến khi hết khả năng tiến hành. Không nên giả định mọi chi tiết của `EV_CLEAR` hoàn toàn giống `EPOLLET`; hãy đọc tài liệu filter của nền tảng.

Kqueue thường được dùng trong máy chủ mạng trên BSD/macOS và các thư viện event loop đa nền tảng. Nó cung cấp một mô hình thống nhất để theo dõi socket và một số nguồn sự kiện khác.

## 9. So sánh select, poll, epoll và kqueue

| API | Nền tảng tiêu biểu | Cách đăng ký | Đặc điểm khái niệm | Lưu ý |
|---|---|---|---|---|
| `select` | POSIX, Winsock có biến thể riêng | Gửi các tập descriptor mỗi lần chờ | Giao diện lâu đời, đơn giản | Giới hạn tập trên nhiều nền tảng; cần dựng lại tập |
| `poll` | POSIX | Gửi mảng `pollfd` mỗi lần chờ | Không dùng bitset `fd_set` | Quét danh sách có thể tốn chi phí khi số fd lớn |
| `epoll` | Linux | Đăng ký interest set một lần, cập nhật khi đổi | Trả danh sách readiness từ kernel | Có LT/ET; cần xử lý đúng nonblocking và drain |
| `kqueue` | BSD, macOS | Đăng ký filter/change list | Hàng đợi sự kiện cho socket và nguồn khác | Filter/flags có đặc điểm riêng theo hệ thống |

Không có quy tắc rằng `epoll` hoặc `kqueue` luôn nhanh hơn trong mọi tải. Hiệu năng còn phụ thuộc số socket, tỷ lệ socket sẵn sàng, số event trả về, cách ứng dụng xử lý, syscall, bộ nhớ và cấu trúc event loop.

Với vài socket, sự khác biệt có thể không đáng kể. Với hàng chục nghìn socket và tải thưa, API giữ interest set và trả danh sách sự kiện sẵn sàng thường tránh được việc quét toàn bộ danh sách ở mỗi vòng chờ. Tuy vậy, cần benchmark với workload thật.

## 10. TCP listening socket và accept readiness

Một listening socket được đăng ký để theo dõi khả năng đọc. Khi có kết nối mới nằm trong hàng đợi accept, event API báo socket sẵn sàng đọc. Ứng dụng gọi `accept()` để lấy socket mới đại diện cho kết nối đã được thiết lập.

~~~text
Client gửi SYN / hoàn tất handshake
               |
               v
      Listening socket có pending connection
               |
               v
         Read readiness
               |
               v
             accept()
               |
               v
        Connected socket mới
               |
               v
 Đăng ký socket mới với event loop
~~~

Readiness trên listening socket không có nghĩa dữ liệu ứng dụng đã đến. Nó có nghĩa có thể gọi `accept()` để lấy kết nối đang chờ. Với listener nonblocking, cần lặp `accept()` cho đến khi không còn kết nối chờ và syscall trả `EAGAIN`/`EWOULDBLOCK`, đặc biệt khi dùng edge-triggered notification.

Nếu ứng dụng chỉ accept một kết nối rồi chờ sự kiện mới trong ET, những kết nối khác đã nằm trong hàng đợi có thể không được lấy ra kịp. Điều này làm backlog tăng dù event loop đã nhận thông báo.

## 11. Đọc và ghi socket trong event loop

### Đọc TCP

Khi socket TCP báo readable, `recv()` có thể:

- Trả số byte dương: có dữ liệu; có thể ít hơn buffer yêu cầu.
- Trả 0: peer đã đóng chiều gửi có trật tự (EOF).
- Trả `EAGAIN`/`EWOULDBLOCK`: hiện không còn dữ liệu để đọc trên socket nonblocking.
- Trả lỗi khác: cần xử lý theo mã lỗi.

TCP là byte stream nên một lần `recv()` không tương ứng một message. Ứng dụng phải đưa byte vào parser/framing buffer và chỉ xử lý message khi đã có đủ dữ liệu theo định dạng.

### Đọc UDP

Với UDP, một lần `recvfrom()`/`recvmsg()` nhận một datagram. Event loop cần xử lý ranh giới datagram và kiểm tra truncation nếu buffer quá nhỏ. Không được nối phần cuối của datagram này với datagram kế tiếp như cách tích lũy byte stream.

### Ghi socket

Writable readiness chỉ cho biết có thể ghi thêm một lượng dữ liệu. `send()` có thể ghi ít hơn số byte yêu cầu hoặc trả `EAGAIN`. Ứng dụng cần giữ phần byte chưa gửi trong hàng đợi riêng và tiếp tục khi socket writable trở lại.

Một mẫu xử lý phổ biến:

1. Nếu send queue của ứng dụng có dữ liệu, thử `send()`.
2. Nếu ghi hết, bỏ đăng ký writable nếu không cần gửi thêm.
3. Nếu ghi một phần, giữ phần còn lại và tiếp tục khi có writable event.
4. Nếu `EAGAIN`, giữ dữ liệu và chờ event.
5. Nếu lỗi nghiêm trọng, đóng hoặc phục hồi kết nối theo chính sách.

Luôn đăng ký writable liên tục có thể làm event loop bận vì socket thường writable khi send buffer còn chỗ. Chỉ theo dõi writable khi thực sự có dữ liệu đang chờ gửi.

## 12. Nonblocking I/O và event loop

Readiness API thường được kết hợp với socket nonblocking. Điều này bảo vệ event loop khỏi bị chặn nếu điều kiện thay đổi giữa lúc nhận sự kiện và lúc syscall được gọi.

Ví dụ:

1. Event API báo socket readable.
2. Một thread khác đọc hết dữ liệu trước khi callback hiện tại gọi `recv()`.
3. Nếu socket blocking, `recv()` có thể chờ vô hạn dù event vừa được báo.
4. Nếu socket nonblocking, `recv()` trả `EAGAIN` và event loop tiếp tục xử lý socket khác.

Hiện tượng điều kiện readiness thay đổi trước khi thao tác thực hiện là một dạng race giữa notification và syscall. Nonblocking I/O giúp xử lý an toàn bằng cách coi `EAGAIN` là trạng thái bình thường.

Không nên hiểu nonblocking là “không bao giờ có độ trễ”. Một syscall nonblocking có thể vẫn thực hiện công việc trong kernel và có thể trả lỗi; nó chỉ không chờ dữ liệu hoặc chỗ trống theo cách blocking.

## 13. Những lỗi thiết kế event loop thường gặp

- **Dùng blocking socket trong callback:** một socket chậm có thể chặn toàn bộ event loop.
- **Không xử lý partial read/write:** TCP có thể chỉ trả một phần byte; `send()` cũng có thể ghi một phần.
- **Bỏ qua EOF:** `recv()` trả 0 trên TCP cần được xử lý như peer đóng chiều gửi, không phải dữ liệu rỗng.
- **Không xử lý `EAGAIN`:** đây là kết quả bình thường của nonblocking I/O khi hiện không còn tiến triển.
- **ET nhưng không drain:** đọc hoặc accept một phần rồi chờ cạnh tiếp theo có thể làm socket bị treo xử lý.
- **Luôn đăng ký writable:** event loop có thể liên tục nhận thông báo dù không có dữ liệu cần gửi.
- **Không xử lý hangup/error:** chỉ kiểm tra readable/writable có thể bỏ sót trạng thái đóng hoặc lỗi.
- **Đóng fd nhưng không cập nhật event set:** có thể dẫn đến sự kiện cũ, descriptor bị tái sử dụng hoặc lỗi quản lý trạng thái.
- **Một callback làm việc quá lâu:** socket khác bị trì hoãn dù đã sẵn sàng.
- **Không giới hạn hàng đợi ứng dụng:** một peer chậm có thể làm bộ nhớ tăng không giới hạn.

## 14. Portability: chọn API theo hệ điều hành

`select` và `poll` có mặt trên nhiều hệ thống Unix-like, nhưng chi tiết cấu trúc và giới hạn có thể khác. `epoll` là giao diện Linux. `kqueue` phổ biến trên BSD và macOS.

Windows Winsock có `select()` với kiểu `fd_set` riêng. Nó không phải bản sao hoàn toàn của POSIX `select`: tập descriptor và cách xử lý socket được định nghĩa theo Winsock. Windows cũng có I/O Completion Ports (IOCP), là mô hình completion-based có thể phù hợp cho máy chủ nhiều kết nối; IOCP không phải `epoll` với tên khác.

Nếu viết thư viện đa nền tảng, có thể:

- Dùng abstraction event loop như libevent, libuv hoặc framework mạng phù hợp.
- Tách logic ứng dụng khỏi backend hệ điều hành.
- Xác định rõ semantics của event trong abstraction: readable, writable, closed, error.
- Kiểm thử riêng LT/ET, EOF, partial write, socket close và timeout trên từng nền tảng.
- Không giả định mọi backend có cùng flags hoặc cùng chi phí.

Abstraction giúp giảm nhánh theo hệ điều hành, nhưng không loại bỏ sự khác nhau về semantics. Cần hiểu backend để tránh dùng sai, nhất là khi cần edge-triggered behavior hoặc hiệu năng cao.

## 15. Quy trình chẩn đoán socket không được xử lý

Khi một kết nối đã đến máy nhưng ứng dụng phản hồi chậm, hãy kiểm tra theo từng lớp:

1. **Socket có tồn tại không?** Xác nhận listener hoặc connected socket đang mở và bind đúng địa chỉ/port.
2. **Đã đăng ký event chưa?** Kiểm tra `select` set, `pollfd.events`, epoll interest set hoặc kqueue filter.
3. **API có báo readiness không?** Ghi log thời điểm chờ bắt đầu/kết thúc và danh sách event trả về.
4. **Callback có thực hiện syscall không?** Xem `accept`, `recv` hoặc `send` trả bao nhiêu byte và errno/WSA error.
5. **Socket có nonblocking không?** Nếu dùng event loop, kiểm tra thao tác có bị block không.
6. **Có xử lý partial I/O không?** Kiểm tra phần dữ liệu chưa đọc/ghi có được giữ lại không.
7. **Có drain đúng cách không?** Với ET, kiểm tra đọc/accept đến `EAGAIN`.
8. **Có queue hoặc callback bị nghẽn không?** Đo độ dài hàng đợi gửi/nhận, thời gian callback và CPU.
9. **Có hangup/error không?** Xử lý EOF, reset, timeout và các cờ lỗi.
10. **Đối chiếu packet capture:** phân biệt packet chưa đến host, đã đến kernel nhưng chưa được đọc, và đã được ứng dụng nhận nhưng xử lý chậm.

Packet capture cho biết hoạt động trên giao diện mạng, nhưng không chứng minh event loop đã nhận callback hay ứng dụng đã gọi `recv()`. Cần ghép dữ liệu mạng với log syscall, metrics và trạng thái socket.

## 16. Khi nào nên chọn từng API?

| Tình huống | API đáng cân nhắc | Lý do |
|---|---|---|
| Công cụ nhỏ, ít socket, cần tính phổ biến | `select` | Đơn giản, có mặt trên nhiều nền tảng |
| Ứng dụng Unix-like có danh sách socket vừa phải | `poll` | Mảng descriptor rõ ràng, không dùng fd_set |
| Máy chủ Linux có nhiều kết nối đồng thời | `epoll` | Interest set lưu trong kernel, trả danh sách event sẵn sàng |
| Máy chủ trên BSD/macOS, cần socket và nhiều loại event | `kqueue` | Filter cho socket, timer, signal và nguồn sự kiện khác |
| Ứng dụng Windows nhiều kết nối, I/O bất đồng bộ | IOCP hoặc framework phù hợp | Mô hình completion-based của Windows |

Đây là gợi ý ban đầu. Hãy đo trên hệ thống mục tiêu thay vì chọn API chỉ theo số lượng socket. Một event loop có callback chặn hoặc parser kém hiệu quả vẫn có thể chậm dù backend rất tốt.

## 17. Những nhầm lẫn thường gặp

- **Readiness không phải completion.** `EPOLLIN` báo có thể đọc; ứng dụng vẫn phải gọi `recv()`.
- **Writable không có nghĩa gửi hết buffer.** `send()` có thể ghi một phần hoặc trả `EAGAIN`.
- **TCP readable không tương đương một message hoàn chỉnh.** TCP là byte stream; ứng dụng phải xử lý framing.
- **UDP readable là datagram sẵn sàng.** Mỗi lần nhận giữ ranh giới datagram và cần xử lý truncation.
- **LT và ET là cách báo event, không phải chế độ tin cậy TCP/UDP.**
- **ET cần drain đến `EAGAIN` trong mô hình phổ biến.** Nếu dừng sớm, dữ liệu còn lại có thể không tạo cạnh mới.
- **`epoll` và `kqueue` không phải API completion.** Chúng thông báo readiness theo mô hình của mình.
- **`select` và `poll` không tự quản lý trạng thái ứng dụng.** Chương trình vẫn phải theo dõi buffer, timeout và vòng đời socket.
- **IOCP không giống `select`/`epoll`.** IOCP báo completion của I/O bất đồng bộ.
- **Không nên luôn đăng ký writable.** Chỉ theo dõi khi có dữ liệu chờ gửi để tránh event loop bận vô ích.

## Tự kiểm tra

1. `epoll_wait()` trả về `EPOLLIN` cho một TCP socket. Điều đó chứng minh điều gì, và ứng dụng vẫn phải làm gì?
2. Vì sao một lần `recv()` trên TCP có thể trả ít byte hơn số byte ứng dụng mong muốn?
3. Trong edge-triggered mode, vì sao cần đọc lặp đến `EAGAIN`?
4. Khác biệt khái niệm chính giữa readiness notification và completion notification là gì?
5. Vì sao chỉ đăng ký writable trên socket khi có dữ liệu cần gửi?
6. Một listening socket báo readable. Ứng dụng nên thực hiện thao tác nào?
7. Vì sao `SO_RCVBUF` hoặc event API tốt không tự giải quyết callback bị block lâu?

**Gợi ý trả lời:** (1) Socket có dữ liệu hoặc trạng thái đọc có thể xử lý mà không block tại thời điểm báo; ứng dụng vẫn phải gọi `recv()` và xử lý kết quả. (2) TCP là byte stream; dữ liệu có thể đến từng phần và một syscall chỉ trả số byte hiện có. (3) ET báo chuyển trạng thái; nếu còn dữ liệu mà ứng dụng dừng sớm, có thể không có cạnh mới để đánh thức. (4) Readiness báo thao tác có thể tiến hành; completion báo thao tác bất đồng bộ đã hoàn tất. (5) Socket thường writable khi send buffer còn chỗ; đăng ký liên tục có thể làm event loop nhận thông báo lặp dù không có dữ liệu cần gửi. (6) Gọi `accept()` để lấy kết nối đang chờ, rồi đăng ký socket mới với event loop. (7) Event API chỉ báo readiness; callback chạy lâu vẫn chiếm luồng event loop và trì hoãn socket khác.
