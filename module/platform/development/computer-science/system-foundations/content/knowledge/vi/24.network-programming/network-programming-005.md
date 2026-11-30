# select, poll, epoll, kqueue và I/O readiness ở mức khái niệm

Một server có thể phục vụ hàng nghìn kết nối mạng cùng lúc. Nếu tạo một luồng riêng cho từng socket, chi phí bộ nhớ, lập lịch và đồng bộ có thể tăng nhanh. Một cách tổ chức khác là dùng **I/O multiplexing**: một luồng theo dõi nhiều file descriptor, chờ cho đến khi một hoặc nhiều socket có thể đọc, ghi hoặc cần xử lý sự kiện.

Trên Unix-like, các giao diện thường gặp là `select()`, `poll()`, `epoll` trên Linux và `kqueue` trên BSD/macOS. Chúng đều giúp chương trình nhận biết **readiness** của nhiều descriptor, nhưng khác nhau về cách đăng ký descriptor, cách kernel theo dõi sự kiện, chi phí khi số lượng kết nối lớn và khả năng mở rộng sang các loại sự kiện khác.

Điểm quan trọng nhất là readiness không phải completion. Khi một socket báo readable, chương trình biết rằng thao tác đọc có thể tiến triển mà không phải chờ dữ liệu mới theo cách thông thường; điều đó không có nghĩa toàn bộ thông điệp ứng dụng đã đến. Khi socket báo writable, một phần dữ liệu có thể được ghi mà không block; điều đó không bảo đảm toàn bộ buffer sẽ được gửi trong một lần.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích I/O multiplexing và vì sao server cần theo dõi nhiều socket cùng lúc.
- Phân biệt readiness notification với asynchronous I/O completion.
- Mô tả cách `select()`, `poll()`, `epoll` và `kqueue` báo sự kiện.
- So sánh cách đăng ký descriptor, tập sự kiện, timeout và khả năng mở rộng.
- Phân biệt level-triggered và edge-triggered notification.
- Giải thích vì sao socket non-blocking phù hợp với event loop.
- Xử lý partial read/write, `EAGAIN`, EOF, error và hangup.
- Thiết kế vòng lặp sự kiện đơn giản cho server nhiều kết nối.
- Nhận diện các lỗi thường gặp như bỏ sót sự kiện, busy loop và đóng descriptor sai thời điểm.

## 1. Vấn đề: chờ nhiều socket cùng lúc

Giả sử server có 10.000 client đang kết nối. Mỗi socket có thể ở một trong các trạng thái:

- Đang chờ client gửi dữ liệu.
- Có dữ liệu đã đến và có thể đọc.
- Có dữ liệu đang chờ gửi nhưng socket buffer hiện chưa đủ chỗ.
- Peer đã đóng một chiều kết nối hoặc kết nối gặp lỗi.
- Một kết nối mới đang chờ được `accept()` trên listening socket.

Nếu chương trình chỉ gọi `recv()` blocking trên socket thứ nhất, luồng có thể chờ lâu trong khi socket thứ hai, thứ ba đã có dữ liệu. Có thể tạo một luồng cho mỗi kết nối, nhưng cách đó có chi phí stack, scheduler, context switch và đồng bộ. Với số lượng kết nối lớn, chi phí này có thể đáng kể.

I/O multiplexing cho phép một luồng chờ nhiều descriptor cùng lúc. Kernel thông báo descriptor nào đang ở trạng thái phù hợp để chương trình thực hiện I/O. Chương trình sau đó xử lý từng sự kiện và quay lại chờ.

```mermaid
flowchart TD
    APP[Event loop của server] --> WAIT[select / poll / epoll_wait / kevent]
    WAIT --> K[Kernel theo dõi nhiều descriptor]
    K --> S1[Socket A: readable]
    K --> S2[Socket B: writable]
    K --> S3[Socket C: hangup/error]
    S1 --> EVENTS[Danh sách sự kiện sẵn sàng]
    S2 --> EVENTS
    S3 --> EVENTS
    EVENTS --> HANDLE[Event loop xử lý từng sự kiện]
    HANDLE --> WAIT
```

Các API này không tự đọc dữ liệu thay ứng dụng. Chúng chỉ cho biết khi nào ứng dụng nên thử thao tác I/O tương ứng.

## 2. Readiness là gì?

Một descriptor được xem là **readable** khi thao tác đọc có thể tiến triển mà không phải chờ dữ liệu mới theo cách blocking thông thường. Với socket TCP, điều này có thể xảy ra khi:

- Có ít nhất một phần dữ liệu đã nhận trong receive buffer.
- Peer đã đóng kết nối theo chiều gửi; `recv()` có thể trả về `0` sau khi dữ liệu còn lại được đọc hết.
- Có điều kiện lỗi cần được ứng dụng quan sát.
- Listening socket có kết nối mới đang chờ để `accept()`.

Một descriptor được xem là **writable** khi thao tác ghi có thể tiến triển mà không block. Với socket TCP, send buffer còn chỗ thường khiến socket writable. Tuy nhiên, chỉ một phần dữ liệu có thể được chấp nhận; không có cam kết rằng toàn bộ buffer ứng dụng sẽ được gửi trong một lần `send()`.

Readiness là trạng thái tại thời điểm kernel kiểm tra hoặc báo sự kiện. Trạng thái có thể thay đổi trước khi ứng dụng gọi `recv()` hoặc `send()`. Ví dụ, một luồng khác có thể đọc hết dữ liệu trước, hoặc send buffer có thể đầy do một thao tác khác. Vì vậy, event loop thường kết hợp readiness multiplexing với **non-blocking socket** và luôn xử lý kết quả thực tế của system call.

### Readable không đồng nghĩa có một thông điệp hoàn chỉnh

TCP cung cấp luồng byte, không giữ ranh giới giữa các lần `send()`. Nếu client gửi header ở một lần và body ở lần tiếp theo, server có thể nhận header trước, một phần body sau hoặc cả hai cùng lúc. Readiness chỉ cho biết có thể đọc một lượng byte nào đó; giao thức ứng dụng phải tự xác định thông điệp đã đủ hay chưa.

### Writable không đồng nghĩa gửi xong

Nếu ứng dụng muốn gửi 64 KiB nhưng socket chỉ còn chỗ cho 8 KiB, `send()` có thể chỉ chấp nhận 8 KiB. Phần còn lại cần được giữ trong output buffer của ứng dụng và gửi tiếp khi socket báo writable. Nếu luôn đăng ký writable trong khi không có dữ liệu chờ gửi, socket có thể liên tục được báo sẵn sàng và event loop tiêu thụ CPU vô ích.

## 3. Readiness multiplexing khác asynchronous completion

Hai mô hình này dễ bị nhầm lẫn:

| Mô hình | Kernel thông báo điều gì? | Việc tiếp theo của ứng dụng |
|---|---|---|
| Readiness notification | Descriptor có thể đọc/ghi hoặc có sự kiện cần xử lý | Gọi `read()`, `recv()`, `write()`, `send()` hoặc `accept()` |
| Completion notification | Một thao tác I/O đã được gửi trước đó đã hoàn tất hoặc thất bại | Thu nhận kết quả hoàn tất và xử lý số byte/lỗi |

`select()`, `poll()`, `epoll` và `kqueue` thường được dùng theo mô hình readiness. Một số API khác, như IOCP trên Windows hoặc các thao tác completion của `io_uring` trên Linux, có thể dùng mô hình completion. Chi tiết từng API có thể hỗ trợ nhiều kiểu hoạt động, nhưng cần phân biệt rõ ý nghĩa sự kiện mà chương trình nhận được.

Ví dụ:

- Readiness: “Socket này có dữ liệu để đọc; hãy gọi `recv()`.”
- Completion: “Yêu cầu đọc 4096 byte mà bạn đã gửi trước đó đã hoàn tất; kết quả là 2048 byte.”

Với readiness, ứng dụng quyết định thao tác I/O và xử lý partial result. Với completion, ứng dụng nhận kết quả của yêu cầu I/O đã được đăng ký trước đó.

## 4. `select()`: theo dõi các tập descriptor

`select()` là giao diện POSIX lâu đời để chờ nhiều descriptor có trạng thái đọc, ghi hoặc exceptional condition.

Chữ ký khái quát:

```c
int select(int nfds,
           fd_set *readfds,
           fd_set *writefds,
           fd_set *exceptfds,
           struct timeval *timeout);
```

- `readfds`: các descriptor cần theo dõi khả năng đọc.
- `writefds`: các descriptor cần theo dõi khả năng ghi.
- `exceptfds`: các điều kiện ngoại lệ được API định nghĩa, thường liên quan đến out-of-band data trên socket.
- `nfds`: giá trị lớn nhất trong các descriptor được theo dõi cộng một.
- `timeout`: thời gian chờ tối đa; `NULL` thường có nghĩa chờ vô hạn.

### Cách dùng

```c
fd_set readfds;
FD_ZERO(&readfds);
FD_SET(listener_fd, &readfds);

struct timeval timeout;
timeout.tv_sec = 5;
timeout.tv_usec = 0;

int ready = select(listener_fd + 1,
                   &readfds, NULL, NULL, &timeout);
```

Nếu `ready > 0`, chương trình dùng `FD_ISSET()` để xác định descriptor nào đã sẵn sàng. Nếu `ready == 0`, timeout đã hết. Nếu `ready == -1`, cần kiểm tra `errno`, thường xử lý `EINTR` nếu system call bị tín hiệu làm gián đoạn.

### Điểm cần nhớ

- `fd_set` là tập bit có kích thước giới hạn bởi `FD_SETSIZE` trong cách triển khai phổ biến; giới hạn thường gặp trên glibc là 1024 descriptor nhưng không nên coi con số đó là chuẩn POSIX cho mọi nền tảng.
- `nfds` là descriptor lớn nhất cộng một, không phải tổng số descriptor.
- Các tập `fd_set` có thể bị sửa để chỉ còn các descriptor sẵn sàng; chương trình phải tạo lại tập trước mỗi lần gọi.
- Trên Linux, giá trị `timeval` có thể bị cập nhật; để mã dễ chuyển nền tảng, nên khởi tạo lại timeout trước mỗi lần gọi.
- Mỗi lần gọi thường cần kiểm tra lại các descriptor trong tập, nên chi phí tăng theo số descriptor được theo dõi.

`select()` phù hợp với ví dụ nhỏ, chương trình cần tính tương thích rộng hoặc các descriptor có giá trị nằm dưới giới hạn của `fd_set`. Giới hạn tập bit và chi phí quét khiến nó kém thuận tiện cho server có rất nhiều kết nối.

## 5. `poll()`: mảng `pollfd` linh hoạt hơn

`poll()` có mục tiêu tương tự `select()` nhưng dùng mảng cấu trúc thay vì `fd_set`.

```c
struct pollfd {
    int   fd;
    short events;
    short revents;
};

int poll(struct pollfd *fds, nfds_t nfds, int timeout_ms);
```

- `fd`: descriptor cần theo dõi.
- `events`: các sự kiện ứng dụng quan tâm, ví dụ `POLLIN` hoặc `POLLOUT`.
- `revents`: các sự kiện kernel báo lại.
- `timeout_ms`: timeout tính bằng mili giây; giá trị âm thường biểu thị chờ vô hạn.

Ví dụ:

```c
struct pollfd fds[2];

fds[0].fd = listener_fd;
fds[0].events = POLLIN;
fds[0].revents = 0;

fds[1].fd = client_fd;
fds[1].events = POLLIN;
fds[1].revents = 0;

int ready = poll(fds, 2, 5000);
if (ready > 0) {
    if (fds[0].revents & POLLIN) {
        // Có kết nối mới chờ accept().
    }
    if (fds[1].revents & POLLIN) {
        // Có thể thử recv() trên client_fd.
    }
}
```

### Các cờ thường gặp

| Cờ | Ý nghĩa khái quát |
|---|---|
| `POLLIN` | Có thể đọc hoặc có dữ liệu cần nhận |
| `POLLOUT` | Có thể ghi một phần dữ liệu mà không block |
| `POLLERR` | Có điều kiện lỗi trên descriptor |
| `POLLHUP` | Đầu bên kia đã đóng hoặc hangup được báo |
| `POLLNVAL` | Descriptor không hợp lệ |
| `POLLPRI` | Có dữ liệu ưu tiên/out-of-band theo ngữ nghĩa API |

Một số cờ như `POLLERR`, `POLLHUP` và `POLLNVAL` có thể được trả về trong `revents` ngay cả khi ứng dụng không yêu cầu chúng trong `events`. Khi có `POLLHUP`, dữ liệu đã nhận vẫn có thể còn trong buffer; ứng dụng nên đọc dữ liệu còn lại trước khi xử lý EOF.

### Ưu điểm và giới hạn

`poll()` không có giới hạn `FD_SETSIZE` kiểu `fd_set`; mảng có thể chứa số lượng descriptor lớn hơn nếu hệ thống cho phép. Tuy nhiên, mỗi lần chờ chương trình vẫn truyền mảng và kernel thường phải xem xét các mục trong mảng. Khi có rất nhiều descriptor nhưng chỉ một số nhỏ sẵn sàng, chi phí quét toàn bộ danh sách có thể trở thành bottleneck.

## 6. `epoll`: giao diện sự kiện của Linux

`epoll` là cơ chế I/O event notification trên Linux. Thay vì gửi lại toàn bộ danh sách descriptor trong mỗi lần chờ, chương trình tạo một epoll instance, đăng ký hoặc thay đổi quan tâm bằng `epoll_ctl()`, rồi chờ sự kiện bằng `epoll_wait()`.

Các thao tác chính:

- `epoll_create1()`: tạo epoll instance.
- `epoll_ctl()`: thêm, sửa hoặc xóa descriptor khỏi interest list.
- `epoll_wait()`: chờ và lấy các sự kiện sẵn sàng.

Kernel duy trì **interest list** (các descriptor đã đăng ký) và danh sách sự kiện sẵn sàng để trả về. Điều này giúp tránh phải quét lại toàn bộ tập descriptor ở phía ứng dụng trong mỗi lần chờ. `epoll` thường phù hợp với server Linux có nhiều kết nối và tỷ lệ descriptor sẵn sàng thấp.

### Ví dụ đăng ký socket

```c
int epfd = epoll_create1(EPOLL_CLOEXEC);

struct epoll_event ev;
ev.events = EPOLLIN;
ev.data.fd = client_fd;

if (epoll_ctl(epfd, EPOLL_CTL_ADD, client_fd, &ev) == -1) {
    // Xử lý errno.
}

struct epoll_event events[128];
int n = epoll_wait(epfd, events, 128, 5000);

for (int i = 0; i < n; i++) {
    int fd = events[i].data.fd;
    uint32_t flags = events[i].events;
    // Xử lý sự kiện của fd.
}
```

Trong chương trình thực tế cần kiểm tra lỗi của `epoll_create1()`, `epoll_ctl()` và `epoll_wait()`, đồng thời quản lý vòng đời descriptor cẩn thận. Có thể lưu con trỏ hoặc token trong `data.ptr`/`data.u64` thay cho chỉ số fd, nhưng phải bảo đảm đối tượng vẫn còn hợp lệ khi event được xử lý.

### Interest list và ready list

`epoll_ctl()` thay đổi interest list: descriptor nào được theo dõi và loại sự kiện nào được quan tâm. Khi trạng thái descriptor đáp ứng điều kiện, kernel đánh dấu sự kiện sẵn sàng. `epoll_wait()` trả về một batch sự kiện thay vì buộc ứng dụng quét mọi descriptor đã đăng ký.

Đây là lý do `epoll` thường có hiệu năng tốt hơn `select()`/`poll()` khi số lượng kết nối rất lớn nhưng chỉ một phần nhỏ có sự kiện tại mỗi thời điểm. Tuy nhiên, không nên diễn giải điều này thành cam kết O(1) cho mọi workload. Chi phí còn phụ thuộc số sự kiện, cách đăng ký, tranh chấp, loại descriptor và hành vi ứng dụng.

## 7. Level-triggered và edge-triggered

`epoll` hỗ trợ hai kiểu thông báo quan trọng:

- **Level-triggered (LT):** sự kiện tiếp tục được báo khi điều kiện readiness vẫn còn đúng.
- **Edge-triggered (ET):** sự kiện được báo khi trạng thái chuyển từ chưa sẵn sàng sang sẵn sàng; ứng dụng phải chủ động xử lý hết dữ liệu hiện có.

### Level-triggered

Đây là chế độ mặc định của `epoll` và gần với cách `select()`/`poll()` được sử dụng. Nếu socket vẫn còn dữ liệu chưa đọc, lần `epoll_wait()` tiếp theo có thể tiếp tục báo readable. Điều này dễ viết và ít rủi ro bỏ sót dữ liệu hơn, nhưng event loop có thể nhận cùng sự kiện nhiều lần nếu chỉ xử lý một phần dữ liệu rồi quay lại chờ.

### Edge-triggered

ET thường được bật bằng `EPOLLET`. Nếu ứng dụng chỉ đọc một phần dữ liệu rồi quay lại `epoll_wait()`, có thể không nhận thêm thông báo mới vì socket vẫn ở trạng thái readable; không có chuyển trạng thái mới xảy ra. Vì vậy, với ET, ứng dụng cần dùng non-blocking descriptor và lặp `recv()` cho đến khi nhận `EAGAIN` hoặc `EWOULDBLOCK`.

Nếu event loop giới hạn số byte hoặc thời gian xử lý mỗi kết nối để bảo đảm fairness, nó không thể đơn giản bỏ phần dữ liệu còn lại rồi chờ một edge mới. Nó cần giữ trạng thái rằng socket vẫn còn công việc và tiếp tục xử lý ở vòng lặp kế tiếp, hoặc dùng một chiến lược scheduling tương đương.

Mẫu xử lý:

```c
for (;;) {
    ssize_t n = recv(fd, buffer, sizeof buffer, 0);

    if (n > 0) {
        // Đưa n byte vào bộ phân tích giao thức.
        continue;
    }

    if (n == 0) {
        // Peer đã đóng chiều gửi; xử lý EOF.
        break;
    }

    if (errno == EINTR) {
        continue;
    }
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        // Đã đọc hết dữ liệu hiện sẵn sàng.
        break;
    }

    // Lỗi thực sự; xử lý và đóng kết nối theo chính sách.
    break;
}
```

Đoạn mã giả định `fd` là non-blocking và `buffer` được khai báo phù hợp. Nếu xử lý EOF hoặc lỗi, chương trình còn cần cập nhật trạng thái kết nối, hủy đăng ký sự kiện và giải phóng tài nguyên đúng cách.

### So sánh LT và ET

| Đặc điểm | Level-triggered | Edge-triggered |
|---|---|---|
| Thời điểm báo | Khi điều kiện readiness đang đúng | Khi có chuyển trạng thái sang ready |
| Nếu chỉ đọc một phần dữ liệu | Có thể được báo lại ở lần chờ sau | Có thể không có edge mới; dữ liệu còn lại vẫn nằm trong buffer |
| Độ phức tạp xử lý | Dễ triển khai hơn | Cần drain đến `EAGAIN` và quản lý trạng thái chặt chẽ |
| Cách dùng phổ biến | Event loop tổng quát, dễ bảo trì | Workload cần giảm số lần notification và chấp nhận logic phức tạp hơn |

`EPOLLONESHOT` là một chế độ khác: sau khi sự kiện được giao, descriptor bị vô hiệu hóa khỏi notification cho đến khi ứng dụng rearm bằng `EPOLL_CTL_MOD`. Nó thường hữu ích khi nhiều worker chia sẻ event loop và cần tránh xử lý đồng thời cùng một descriptor.

## 8. `kqueue`: event notification trên BSD và macOS

`kqueue` là cơ chế event notification có trên các hệ BSD và macOS. Nó tạo một kernel event queue, cho phép ứng dụng đăng ký nhiều loại sự kiện thông qua **filter**.

Một số filter thường gặp:

- `EVFILT_READ`: descriptor có dữ liệu đọc hoặc trạng thái đọc cần xử lý.
- `EVFILT_WRITE`: descriptor có khả năng ghi.
- `EVFILT_VNODE`: thay đổi liên quan đến file hoặc vnode theo khả năng nền tảng.
- `EVFILT_PROC`: sự kiện liên quan đến tiến trình trên hệ thống hỗ trợ.
- `EVFILT_SIGNAL`: sự kiện tín hiệu.
- `EVFILT_TIMER`: sự kiện timer trên nền tảng hỗ trợ.

`kqueue()` tạo queue; `kevent()` có thể đồng thời gửi danh sách thay đổi (*changelist*) và nhận danh sách sự kiện (*eventlist*). Mỗi thay đổi dùng một `struct kevent` với identifier, filter, flags và dữ liệu phụ.

### Ví dụ đăng ký sự kiện đọc

```c
int kq = kqueue();

struct kevent change;
EV_SET(&change,
       client_fd,
       EVFILT_READ,
       EV_ADD | EV_ENABLE,
       0,
       0,
       NULL);

struct kevent events[64];
struct timespec timeout = {5, 0};

int n = kevent(kq,
               &change, 1,
               events, 64,
               &timeout);
```

Trong thực tế cần kiểm tra `kqueue()` và `kevent()` trả lỗi, xử lý `EINTR`, rồi xem từng event. `EV_ADD` đăng ký filter; `EV_DELETE` xóa; `EV_ENABLE` và `EV_DISABLE` bật/tắt; `EV_ONESHOT` xóa đăng ký sau khi giao sự kiện; `EV_CLEAR` yêu cầu hành vi kiểu clear/edge theo ngữ nghĩa filter.

### Các cờ và trạng thái cần chú ý

- `EV_EOF` báo điều kiện EOF hoặc đóng ở filter liên quan; dữ liệu còn có thể đọc được tùy loại descriptor và trạng thái buffer.
- `EV_ERROR` cho biết có lỗi trong quá trình xử lý sự kiện hoặc thay đổi; trường `data` có thể chứa mã lỗi theo ngữ nghĩa API.
- `EV_CLEAR` làm sự kiện được clear sau khi được giao, vì vậy ứng dụng cần xử lý đúng trạng thái còn tồn tại trước khi chờ tiếp.
- `EV_ONESHOT` xóa filter sau khi sự kiện được giao.

`kqueue` không phải bản sao tên khác của `epoll`. Cả hai cùng giải quyết event notification nhưng có API, mô hình filter và chi tiết ngữ nghĩa riêng. `kqueue` có thể theo dõi thêm sự kiện file, process, signal và timer qua cùng một cơ chế.

## 9. So sánh select, poll, epoll và kqueue

| Tiêu chí | `select()` | `poll()` | `epoll` | `kqueue` |
|---|---|---|---|---|
| Nền tảng | POSIX và nhiều hệ Unix | POSIX và nhiều hệ Unix | Linux | BSD, macOS và hệ tương thích |
| Cách mô tả descriptor | Các tập bit `fd_set` | Mảng `pollfd` | Đăng ký interest qua `epoll_ctl()` | Đăng ký filter qua `kevent()` |
| Truyền danh sách mỗi lần chờ | Có | Có | Không cần gửi lại toàn bộ interest list | Changelist chỉ gửi các thay đổi; eventlist nhận sự kiện |
| Giới hạn kiểu `FD_SETSIZE` | Có trong cách triển khai phổ biến | Không có giới hạn fd_set cố định | Theo giới hạn tài nguyên/kernel | Theo giới hạn tài nguyên/kernel |
| Chi phí khi chờ nhiều fd | Thường phải quét tập | Thường phải quét mảng | Kernel duy trì interest/ready list | Kernel duy trì event filters/queue |
| Loại sự kiện | Read/write/exception | Read/write và cờ trạng thái | Read/write/error/hangup cùng flags Linux | Nhiều filter: read/write/file/process/signal/timer... |
| Trigger mode | Readiness theo trạng thái | Readiness theo trạng thái | LT và ET | Tùy filter, có `EV_CLEAR` và các cờ tương ứng |

Không có API tốt nhất cho mọi chương trình. `select()` có tính phổ biến và đơn giản nhưng giới hạn fd_set; `poll()` linh hoạt hơn nhưng vẫn có chi phí quét; `epoll` phù hợp server Linux nhiều kết nối; `kqueue` cung cấp mô hình sự kiện rộng trên BSD/macOS. Framework đa nền tảng thường cung cấp một lớp trừu tượng để chọn backend phù hợp theo hệ điều hành.

## 10. Vì sao thường kết hợp với non-blocking socket?

Một event loop nhận được thông báo readable rồi gọi `recv()`. Giữa thời điểm thông báo và lúc gọi `recv()`, trạng thái có thể thay đổi. Nếu socket blocking, luồng event loop có thể bị kẹt chờ dữ liệu, làm các socket khác không được xử lý.

Với non-blocking socket:

- Nếu có dữ liệu, `recv()` trả về một phần hoặc toàn bộ dữ liệu hiện có.
- Nếu không có dữ liệu, `recv()` trả `-1` với `EAGAIN` hoặc `EWOULDBLOCK` thay vì chờ.
- Nếu peer đóng chiều gửi và buffer đã cạn, `recv()` trả `0`.
- Nếu có lỗi, system call trả lỗi phù hợp.

Non-blocking I/O giữ event loop phản hồi tốt khi trạng thái thay đổi. Tuy nhiên, ứng dụng phải quản lý output buffer, partial I/O và trạng thái kết nối.

### Partial read và framing

`recv()` có thể trả ít byte hơn số byte yêu cầu. Ứng dụng cần đưa các byte đó vào parser và xác định thông điệp đã hoàn chỉnh hay chưa. Các cách framing phổ biến gồm độ dài cố định, delimiter hoặc trường length-prefix. Không được giả định một lần `recv()` tương ứng một lần `send()` của peer.

### Partial write và backpressure

`send()` có thể chỉ chấp nhận một phần buffer. Event loop cần giữ phần chưa gửi trong output queue. Khi queue còn dữ liệu nhưng socket chưa writable, đăng ký theo dõi write readiness; khi queue rỗng, bỏ quan tâm writable để tránh nhận sự kiện liên tục.

Đây là một cách xử lý backpressure: nếu client nhận chậm, server không nên tích lũy dữ liệu vô hạn trong RAM. Có thể đặt giới hạn output queue, giảm tốc độ tạo dữ liệu hoặc đóng kết nối theo chính sách.

## 11. Một event loop điển hình

Một server readiness-based thường tổ chức như sau:

1. Tạo listening socket, đặt non-blocking và đăng ký read readiness.
2. Gọi API chờ sự kiện với timeout phù hợp.
3. Khi listening socket readable, lặp `accept()` cho đến `EAGAIN`; mỗi client mới được đặt non-blocking và đăng ký theo dõi.
4. Khi client readable, lặp `recv()` đến `EAGAIN`, xử lý EOF/lỗi và đưa byte vào parser.
5. Khi có dữ liệu cần gửi, thêm vào output queue và đăng ký write readiness.
6. Khi client writable, gửi phần dữ liệu còn lại; nếu queue rỗng thì bỏ đăng ký write readiness.
7. Xử lý hangup/error, hủy đăng ký và đóng socket theo đúng vòng đời.
8. Quay lại chờ sự kiện tiếp theo.

```mermaid
flowchart TD
    START[Tạo nonblocking listener] --> REG[Đăng ký read readiness]
    REG --> WAIT[Chờ sự kiện]
    WAIT --> WHICH{Descriptor nào?}
    WHICH -->|Listener readable| ACCEPT[Lặp accept đến EAGAIN]
    ACCEPT --> NEW[Đặt client nonblocking, đăng ký read]
    NEW --> WAIT
    WHICH -->|Client readable| READ[Lặp recv, parse byte]
    READ --> EOF{EOF hoặc lỗi?}
    EOF -->|Không| WAIT
    EOF -->|Có| CLOSE[Hủy đăng ký và đóng socket]
    CLOSE --> WAIT
    WHICH -->|Client writable| WRITE[Gửi output queue]
    WRITE --> EMPTY{Queue rỗng?}
    EMPTY -->|Có| UNREG[Bỏ theo dõi write]
    EMPTY -->|Không| WAIT
    UNREG --> WAIT
```

Đây là mô hình đơn giản. Server thực tế còn cần timeout theo kết nối, giới hạn queue, xử lý TLS, graceful shutdown, logging, fairness và cơ chế đánh thức event loop khi worker thread tạo dữ liệu cần gửi.

## 12. Xử lý accept, EOF, error và hangup

### Listening socket

Khi listening socket readable, có ít nhất một kết nối đang chờ để accept theo trạng thái backlog. Với non-blocking listener, event loop nên lặp `accept()` đến khi trả `EAGAIN`/`EWOULDBLOCK`; nếu chỉ accept một kết nối rồi quay lại chờ trong edge-triggered mode, các kết nối còn trong backlog có thể không tạo edge mới.

Các socket mới nên được cấu hình non-blocking ngay khi tạo nếu nền tảng hỗ trợ `accept4(..., SOCK_NONBLOCK | SOCK_CLOEXEC)`, hoặc đặt cờ ngay sau `accept()`. Cũng cần xử lý `EINTR` và lỗi tài nguyên tạm thời.

### EOF và half-close

TCP là full-duplex. Peer có thể đóng chiều gửi bằng FIN trong khi vẫn có thể nhận dữ liệu ở chiều ngược lại. Khi buffer nhận đã cạn, `recv()` trả `0`, báo EOF cho chiều nhận. Ứng dụng có thể vẫn cần gửi response cuối cùng trước khi đóng hoàn toàn socket.

`EPOLLRDHUP` trên Linux có thể báo peer đóng hoặc shutdown chiều ghi; `EPOLLHUP`/`POLLHUP` và `EV_EOF` có ngữ nghĩa riêng của từng API. Không nên đóng ngay chỉ vì thấy hangup mà chưa xử lý dữ liệu còn trong receive buffer.

### Error

Với `poll()`, cần kiểm tra `POLLERR`, `POLLHUP` và `POLLNVAL`. Với `epoll`, kiểm tra `EPOLLERR`, `EPOLLHUP` và có thể `EPOLLRDHUP`. Trên Linux, có thể đọc `SO_ERROR` bằng `getsockopt()` để lấy lỗi pending trên socket. Với `kqueue`, kiểm tra `EV_ERROR` và `EV_EOF` theo filter.

Sự kiện báo lỗi không thay thế việc kiểm tra kết quả `recv()`, `send()` hoặc `accept()`. System call thực tế vẫn là nơi ứng dụng nhận số byte hoặc mã lỗi cụ thể.

## 13. Timeout và tín hiệu

Event loop thường cần timeout để thực hiện việc định kỳ như kiểm tra deadline, đóng kết nối idle hoặc phát heartbeat. Các API dùng đơn vị và kiểu dữ liệu khác nhau:

- `select()` nhận `struct timeval` với giây và microsecond.
- `poll()` nhận số mili giây.
- `epoll_wait()` nhận số mili giây.
- `kevent()` nhận `struct timespec` với giây và nanosecond.

Timeout có thể bị ảnh hưởng bởi độ phân giải timer, scheduler và tải hệ thống; không nên coi thời gian thực tế luôn chính xác tuyệt đối bằng giá trị yêu cầu.

Tín hiệu có thể làm system call chờ trả về `EINTR`. POSIX cung cấp `pselect()` để thay đổi signal mask một cách nguyên tử trong lúc chờ; Linux có thêm `ppoll()` với mục đích tương tự. Các API này giúp tránh race giữa kiểm tra tín hiệu và bắt đầu chờ. Chương trình phải quyết định rõ tín hiệu nào được xử lý trong handler, tín hiệu nào được chuyển thành sự kiện cho event loop.

## 14. Quản lý vòng đời descriptor và concurrency

Một event loop phải bảo đảm descriptor còn hợp lệ khi sự kiện được xử lý. Nếu một socket bị đóng nhưng event cũ vẫn còn trong batch, số fd có thể được hệ điều hành tái sử dụng cho socket khác. Nếu chương trình chỉ dựa vào số fd, nó có nguy cơ xử lý nhầm sự kiện cho kết nối mới.

Một số nguyên tắc hữu ích:

- Xác định rõ thành phần nào sở hữu việc đăng ký và đóng mỗi descriptor.
- Xóa hoặc vô hiệu hóa registration trước khi giải phóng đối tượng liên quan, theo quy tắc API.
- Dùng token hoặc generation counter trong dữ liệu gắn với event để nhận diện phiên bản kết nối.
- Không giữ con trỏ đến đối tượng đã giải phóng trong `epoll_event.data.ptr` hoặc `kevent.udata`.
- Nếu nhiều thread cùng thao tác trên một socket, thiết kế ownership và đồng bộ rõ ràng.
- Với `EPOLLONESHOT`, rearm sau khi worker hoàn tất xử lý theo đúng giao thức nội bộ.

`epoll` và `kqueue` có thể được chia sẻ giữa nhiều thread, nhưng điều đó không tự làm ứng dụng thread-safe. Kernel quản lý notification; ứng dụng vẫn phải đồng bộ trạng thái protocol, buffer và vòng đời kết nối.

## 15. Các giới hạn và trường hợp đặc biệt

**Regular file thường luôn readable/writable.** Dữ liệu của tệp thông thường không có cùng hành vi chờ readiness như socket. `select()`/`poll()` có thể báo regular file luôn sẵn sàng, còn `epoll_ctl()` trên regular file thường thất bại với `EPERM` vì epoll không phù hợp để theo dõi chúng như socket. I/O tệp bất đồng bộ cần cơ chế khác nếu muốn tránh chờ.

**Readiness không bảo đảm thao tác thành công.** Một socket báo writable vẫn có thể gặp lỗi khi `send()`; một socket báo readable có thể trả EOF hoặc lỗi.

**Một event không phải một packet hay message.** TCP readiness liên quan đến byte stream trong socket buffer, không bảo toàn ranh giới packet hoặc message ứng dụng.

**Edge-triggered dễ bỏ sót nếu không drain.** Phải xử lý đến `EAGAIN`/`EWOULDBLOCK`, kể cả accept queue và receive buffer.

**Theo dõi writable liên tục có thể gây busy loop.** Chỉ đăng ký write readiness khi thực sự có dữ liệu chờ gửi.

**Không phải API nào cũng đa nền tảng.** `epoll` là Linux-specific; `kqueue` có trên BSD/macOS; `select()`/`poll()` phổ biến hơn trên Unix-like.

## 16. Chọn API nào?

Có thể chọn dựa trên môi trường và tải:

- Dùng `select()` cho ví dụ nhỏ, ít descriptor hoặc yêu cầu tương thích đơn giản; cần chú ý `FD_SETSIZE` và việc dựng lại tập.
- Dùng `poll()` khi muốn tránh `fd_set` và cần giao diện đơn giản với mảng descriptor; vẫn cần cân nhắc chi phí quét danh sách lớn.
- Dùng `epoll` cho server Linux có nhiều socket đồng thời, đặc biệt khi số descriptor sẵn sàng tại mỗi thời điểm chỉ là một phần nhỏ.
- Dùng `kqueue` trên BSD/macOS khi cần event queue và nhiều loại filter ngoài socket.
- Dùng thư viện event loop đa nền tảng nếu muốn cùng một mô hình ứng dụng chạy trên nhiều hệ điều hành; thư viện có thể chọn backend tương ứng.

Hiệu năng cuối cùng còn phụ thuộc số kết nối hoạt động, lượng sự kiện, kích thước dữ liệu, thuật toán parser, TLS, scheduler, số worker và cách quản lý buffer. Chọn API nhanh hơn không thể bù cho event loop có busy loop hoặc output queue tăng vô hạn.

## 17. Quan sát và kiểm tra chương trình

Trên Linux, có thể dùng các công cụ sau để hiểu hoạt động của event loop:

```bash
ss -tan
strace -f -e trace=select,poll,epoll_create1,epoll_ctl,epoll_wait ./server
```

- `ss -tan` hiển thị trạng thái các socket TCP.
- `strace` cho thấy ứng dụng gọi API chờ nào, timeout ra sao và system call trả về bao nhiêu sự kiện.
- `perf` có thể giúp phân tích CPU time và nơi event loop tiêu thụ chu kỳ.
- Log ứng dụng nên ghi số kết nối đang hoạt động, số byte đọc/ghi, chiều dài queue, số lần `EAGAIN`, timeout và lỗi.

Không nên bật tracing nặng trên production mà không cân nhắc overhead. Có thể tái tạo tải trong môi trường kiểm thử, tăng dần số kết nối và đo latency/throughput để so sánh backend.

## 18. Những nhầm lẫn thường gặp

**Cho rằng readiness nghĩa là dữ liệu đã đọc xong.** Readiness chỉ cho biết có thể thử I/O; system call có thể trả một phần dữ liệu.

**Cho rằng một lần `recv()` tương ứng một message.** TCP là byte stream; ứng dụng cần framing riêng.

**Cho rằng `select()` và `poll()` nhớ đăng ký qua các lần gọi.** Chương trình thường phải truyền lại tập descriptor hoặc mảng theo mỗi lần chờ.

**Cho rằng `epoll` luôn có độ phức tạp O(1).** Nó tránh quét toàn bộ interest list trong nhiều workload, nhưng chi phí vẫn phụ thuộc số sự kiện và hoạt động kernel.

**Cho rằng edge-triggered chỉ cần xử lý một lần mỗi event.** Cần drain đến `EAGAIN`; nếu không, dữ liệu còn lại có thể không tạo edge mới.

**Cho rằng socket writable nghĩa là luôn gửi được toàn bộ output buffer.** `send()` có thể partial; ứng dụng phải giữ phần còn lại.

**Cho rằng `POLLHUP` hoặc `EPOLLHUP` luôn có nghĩa không còn dữ liệu.** Dữ liệu nhận trước đó vẫn có thể nằm trong buffer và cần được đọc.

**Cho rằng `epoll`/`kqueue` tự quản lý vòng đời kết nối.** Chúng báo sự kiện; ứng dụng vẫn phải quản lý parser, buffer, timeout và đóng socket.

## 19. Quy trình xây dựng event loop an toàn

Khi triển khai server readiness-based, hãy làm theo trình tự:

1. Tạo listening socket và đặt non-blocking.
2. Tạo backend sự kiện phù hợp với nền tảng.
3. Đăng ký read readiness cho listener.
4. Khi có kết nối mới, accept đến `EAGAIN`, đặt socket non-blocking và đăng ký.
5. Khi readable, đọc đến `EAGAIN`, phân tích byte theo framing của ứng dụng và xử lý EOF/error.
6. Khi có dữ liệu gửi, đưa vào output queue và chỉ bật write readiness khi queue không rỗng.
7. Khi writable, gửi đến khi queue rỗng hoặc `EAGAIN`; bỏ theo dõi writable nếu không còn dữ liệu.
8. Quản lý timeout, tín hiệu, cancellation và backpressure.
9. Hủy registration và giải phóng đối tượng đúng thứ tự khi kết nối kết thúc.
10. Đo latency, throughput, số event, queue depth và mức sử dụng CPU dưới tải đại diện.

Một event loop đáng tin cậy cần xử lý cả đường thành công và các trạng thái ranh giới: partial I/O, peer half-close, lỗi socket, tín hiệu, timeout, descriptor bị tái sử dụng và client gửi chậm.

## Ghi nhớ

`select()`, `poll()`, `epoll` và `kqueue` là các giao diện I/O multiplexing giúp một luồng chờ readiness của nhiều descriptor. `select()` dùng các tập bit có giới hạn; `poll()` dùng mảng nhưng vẫn thường quét danh sách; `epoll` đăng ký interest list và trả ready events trên Linux; `kqueue` dùng filter/event queue trên BSD và macOS. Readiness cho biết thao tác có thể tiến triển, không phải thao tác đã hoàn tất hay message đã đầy đủ. Kết hợp non-blocking socket với event loop giúp tránh một socket chặn toàn bộ luồng. Level-triggered tiếp tục báo khi điều kiện còn đúng; edge-triggered yêu cầu drain đến `EAGAIN`. Ứng dụng phải xử lý partial read/write, EOF, error, hangup, timeout, backpressure và vòng đời descriptor. Chọn API theo nền tảng và workload, rồi đo dưới tải thực tế.
