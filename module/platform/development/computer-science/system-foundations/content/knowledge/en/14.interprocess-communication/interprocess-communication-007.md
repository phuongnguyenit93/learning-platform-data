# Giao tiếp chặn, không chặn và các điều kiện đánh thức

Khi hai tiến trình trao đổi dữ liệu, thao tác gửi hoặc nhận có thể phải chờ. Một tiến trình đọc pipe khi chưa có dữ liệu, nhận message từ hàng đợi đang rỗng hoặc gọi accept khi chưa có kết nối đến đều có thể phải đợi một điều kiện xảy ra. Cách hệ điều hành xử lý thời gian chờ ảnh hưởng trực tiếp tới khả năng phản hồi, mức sử dụng CPU và số lượng kết nối mà chương trình phục vụ được.

Hai chế độ thường gặp là **blocking (chặn)** và **nonblocking (không chặn)**. Với blocking, lời gọi có thể đưa luồng vào trạng thái ngủ cho tới khi thao tác tiến triển hoặc có một sự kiện khác làm lời gọi kết thúc. Với nonblocking, lời gọi trả về sớm nếu hiện tại chưa thể hoàn tất, thường bằng lỗi EAGAIN hoặc EWOULDBLOCK. Chương trình phải chủ động thử lại hoặc chờ readiness notification.

Bài này thuộc chương **Giao tiếp tiến trình** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ hiểu điều kiện khiến một thao tác IPC chặn, cách kernel đánh thức luồng đang chờ, cách dùng O_NONBLOCK, poll, select và epoll, phân biệt readiness với completion, rồi áp dụng các mẫu xử lý EINTR, EAGAIN, timeout và backpressure.

## 1. Blocking và nonblocking giải quyết vấn đề gì?

Giả sử tiến trình A gửi dữ liệu qua pipe cho tiến trình B. Nếu B chưa đọc và pipe chưa có dữ liệu, lời gọi read ở B phải quyết định:

- Chờ cho tới khi có dữ liệu hoặc pipe kết thúc.
- Trả về ngay để B làm việc khác, rồi thử đọc lại sau.

Đó là khác biệt cơ bản giữa blocking và nonblocking.

~~~mermaid
flowchart TD
    CALL["Tiến trình gọi read()"] --> MODE{"Chế độ I/O"}
    MODE -->|"Blocking"| WAIT["Chờ khi chưa có dữ liệu"]
    WAIT --> READY["Dữ liệu tới / EOF / signal"]
    READY --> RETURN1["Lời gọi tiếp tục và trả kết quả"]
    MODE -->|"Nonblocking"| NOW{"Có dữ liệu ngay?"}
    NOW -->|"Có"| RETURN2["Trả số byte đã đọc"]
    NOW -->|"Chưa"| EAGAIN["Trả -1, errno = EAGAIN"]
    EAGAIN --> WORK["Tiến trình làm việc khác hoặc chờ sự kiện"]
~~~

Blocking không có nghĩa cả máy tính dừng lại. Luồng đang chờ có thể ngủ để scheduler chạy luồng khác. Nonblocking cũng không tự làm thao tác hoàn tất nhanh hơn; nó chỉ thay đổi cách lời gọi phản ứng khi điều kiện chưa sẵn sàng.

## 2. Luồng bị chặn trong kernel

Khi một system call cần chờ, kernel có thể đặt luồng vào một hàng đợi chờ (wait queue) gắn với tài nguyên hoặc sự kiện. Luồng chuyển sang trạng thái ngủ có thể đánh thức; scheduler chọn luồng khác để chạy trên CPU.

Một trình tự khái quát:

1. Luồng gọi read, recv, accept hoặc một thao tác có thể chặn.
2. Kernel kiểm tra điều kiện. Nếu đã sẵn sàng, thao tác tiếp tục.
3. Nếu chưa sẵn sàng và lời gọi ở chế độ blocking, kernel đăng ký luồng vào hàng đợi chờ.
4. Scheduler cho luồng khác sử dụng CPU.
5. Khi sự kiện liên quan xảy ra, kernel đánh thức một hoặc nhiều luồng đang chờ.
6. Luồng được đánh thức trở lại trạng thái runnable, được scheduler cấp CPU và tiếp tục kiểm tra điều kiện.

~~~mermaid
sequenceDiagram
    participant T as Luồng đang đọc
    participant K as Kernel
    participant S as Scheduler
    participant P as Tiến trình ghi
    T->>K: read(pipe_fd)
    K->>K: Pipe chưa có dữ liệu
    K->>S: Đưa T vào wait queue
    S-->>T: Chọn luồng khác chạy
    P->>K: write(pipe_fd, data)
    K->>K: Cập nhật pipe buffer
    K->>S: Đánh thức T
    S-->>T: T trở thành runnable
    T->>K: Tiếp tục read và nhận dữ liệu
~~~

Luồng được đánh thức không nhất thiết chạy ngay. Nó chỉ trở thành runnable và phải chờ scheduler cấp CPU. Một luồng khác có thể nhận dữ liệu trước hoặc điều kiện có thể thay đổi trước khi luồng này chạy; vì vậy, sau khi thức dậy vẫn phải kiểm tra kết quả thật của thao tác.

## 3. Điều kiện đánh thức là gì?

**Wake-up condition** là điều kiện hoặc sự kiện khiến kernel có thể đánh thức luồng đang chờ. Điều kiện cụ thể phụ thuộc loại IPC và thao tác:

| Thao tác đang chờ | Điều kiện có thể làm thao tác tiến triển |
|---|---|
| read pipe/FIFO rỗng | Có byte được ghi, mọi writer đóng khiến EOF xuất hiện, hoặc có signal |
| write pipe đầy | Reader lấy bớt dữ liệu, giải phóng chỗ trong buffer |
| recv socket | Có dữ liệu, peer đóng/half-close, lỗi hoặc signal |
| send socket | Send buffer có thêm chỗ, peer/network state thay đổi hoặc lỗi |
| accept socket | Có kết nối mới trong listen queue hoặc socket lỗi |
| mq_receive | Có message trong hàng đợi hoặc queue bị đóng/lỗi theo API |
| semaphore wait | Giá trị semaphore được post và có thể cấp token |
| condition variable wait | Thread khác báo hiệu; predicate cần được kiểm tra lại |
| waitpid | Child đổi trạng thái, kết thúc hoặc bị signal theo tùy chọn |

Wake-up chỉ báo rằng luồng nên tiếp tục kiểm tra. Nó không nhất thiết bảo đảm dữ liệu còn nguyên hoặc thao tác chắc chắn thành công. Với nhiều consumer cùng chờ, một consumer có thể lấy hết dữ liệu trước khi consumer khác được chạy.

## 4. Blocking I/O trên pipe

Pipe là kênh byte một chiều thường dùng giữa các tiến trình có quan hệ hoặc các tiến trình chia sẻ file descriptor. Pipe có buffer hữu hạn.

Đối với pipe:

- read khi buffer rỗng và vẫn còn ít nhất một đầu ghi mở thường chặn cho tới khi có dữ liệu.
- read khi buffer rỗng và mọi đầu ghi đã đóng trả về 0, biểu thị EOF.
- write khi buffer đầy có thể chặn cho tới khi reader lấy bớt dữ liệu.
- write khi không còn đầu đọc thường phát SIGPIPE; nếu signal bị bỏ qua hoặc xử lý, write thất bại với EPIPE.

~~~mermaid
flowchart LR
    WRITER["Process A: write()"] --> BUF["Pipe buffer hữu hạn"]
    BUF --> READER["Process B: read()"]
    FULL["Buffer đầy"] -.->|"writer phải chờ"| WRITER
    EMPTY["Buffer rỗng"] -.->|"reader phải chờ"| READER
~~~

EOF không phải một byte đặc biệt nằm trong pipe. Nó là trạng thái được trả về khi buffer đã rỗng và không còn file descriptor ghi nào đang mở. Vì vậy, nếu tiến trình cha quên đóng bản sao write end sau fork, reader có thể chờ mãi vì kernel vẫn thấy còn một writer.

## 5. Ví dụ pipe blocking

Ví dụ sau tạo pipe, fork một tiến trình con ghi dữ liệu sau một khoảng chờ; tiến trình cha đọc. Lời gọi read ở cha sẽ chặn nếu chạy trước khi con ghi.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int fd[2];
    if (pipe(fd) == -1) {
        perror("pipe");
        return 1;
    }

    pid_t pid = fork();
    if (pid == -1) {
        perror("fork");
        close(fd[0]);
        close(fd[1]);
        return 1;
    }

    if (pid == 0) {
        close(fd[0]);
        sleep(1);
        const char message[] = "hello from child\n";
        if (write(fd[1], message, sizeof(message) - 1) == -1)
            perror("child write");
        close(fd[1]);
        _exit(0);
    }

    close(fd[1]);
    char buffer[128];
    ssize_t n = read(fd[0], buffer, sizeof(buffer));
    if (n == -1) {
        perror("parent read");
    } else if (n > 0) {
        if (write(STDOUT_FILENO, buffer, (size_t)n) == -1)
            perror("stdout write");
    }
    close(fd[0]);
    (void)waitpid(pid, NULL, 0);
    return 0;
}
~~~

Điểm cần quan sát:

- Cha đóng write end của pipe vì cha không ghi.
- Con đóng read end vì con không đọc.
- Cha có thể chờ trong read cho tới khi con ghi dữ liệu.
- Con đóng write end sau khi ghi; khi buffer rỗng và không còn writer, read tiếp theo sẽ trả 0.

Ví dụ đọc một lần chỉ để minh họa blocking. Chương trình thực tế cần vòng lặp để xử lý partial read, nhiều message và EOF.

## 6. Chế độ nonblocking và O_NONBLOCK

Với các file descriptor hỗ trợ nonblocking, có thể bật cờ O_NONBLOCK bằng fcntl:

~~~c
#include <fcntl.h>
#include <stdio.h>

int set_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL);
    if (flags == -1)
        return -1;
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}
~~~

Khi thao tác chưa thể tiến triển ngay, lời gọi thường trả -1 và đặt errno thành EAGAIN hoặc EWOULDBLOCK. Trên nhiều hệ thống hai macro có cùng giá trị, nhưng code portable nên kiểm tra cả hai.

O_NONBLOCK là file status flag gắn với open file description trên hệ Unix. Các descriptor được tạo bằng dup hoặc kế thừa qua fork có thể chia sẻ trạng thái này nếu cùng tham chiếu open file description. Vì vậy, thay đổi cờ qua một descriptor có thể ảnh hưởng descriptor khác đang chia sẻ trạng thái mở.

Không phải mọi loại file đều có hành vi nonblocking giống nhau. Cờ này đặc biệt hữu ích với pipe, FIFO, socket và một số thiết bị; với regular file, thao tác đọc/ghi thường vẫn có thể chờ I/O lưu trữ dù O_NONBLOCK được đặt.

## 7. EAGAIN và EWOULDBLOCK không phải lỗi nghiêm trọng

Với descriptor nonblocking:

- read/recv có thể trả -1, errno = EAGAIN hoặc EWOULDBLOCK khi hiện chưa có dữ liệu.
- write/send có thể trả -1 với EAGAIN/EWOULDBLOCK khi send buffer hoặc pipe buffer chưa có chỗ.
- accept có thể trả EAGAIN/EWOULDBLOCK khi không có kết nối đang chờ.
- connect trên socket nonblocking thường trả EINPROGRESS để báo kết nối đang được thiết lập.

EAGAIN có nghĩa ứng dụng cần chờ điều kiện thích hợp rồi thử lại. Không nên ghi log như một lỗi hệ thống nghiêm trọng mỗi lần nhận EAGAIN trong event loop bình thường.

Một lỗi thường gặp là vòng lặp:

~~~c
for (;;) {
    ssize_t n = read(fd, buffer, sizeof(buffer));
    if (n == -1 && (errno == EAGAIN || errno == EWOULDBLOCK))
        continue; /* Busy loop: không có chờ sự kiện */
}
~~~

Đoạn này có thể tiêu thụ CPU liên tục trong khi không có dữ liệu. Nonblocking cần kết hợp với poll/select/epoll, timer hoặc một nguồn sự kiện khác để tránh busy waiting.

## 8. Đọc pipe nonblocking

Có thể bật O_NONBLOCK ở read end. Khi pipe chưa có dữ liệu nhưng vẫn có writer, read trả EAGAIN thay vì ngủ:

~~~c
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd[2];
    if (pipe(fd) == -1) {
        perror("pipe");
        return 1;
    }

    int flags = fcntl(fd[0], F_GETFL);
    if (flags == -1 ||
        fcntl(fd[0], F_SETFL, flags | O_NONBLOCK) == -1) {
        perror("fcntl");
        close(fd[0]);
        close(fd[1]);
        return 1;
    }

    char buffer[64];
    ssize_t n = read(fd[0], buffer, sizeof(buffer));
    if (n == -1 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
        puts("chua co du lieu; quay lai sau");
    } else if (n == 0) {
        puts("EOF: khong con writer");
    } else if (n > 0) {
        printf("da doc %zd byte\n", n);
    } else {
        perror("read");
    }

    close(fd[0]);
    close(fd[1]);
    return 0;
}
~~~

Trong ví dụ, write end vẫn mở nhưng chưa có dữ liệu, nên read thường trả EAGAIN. Nếu đóng mọi write end trước khi read, kết quả là 0 chứ không phải EAGAIN. Hai trạng thái này khác nhau: “chưa có dữ liệu nhưng có thể có sau” và “không còn nguồn ghi”.

## 9. Partial read và partial write

Một lời gọi read hoặc write không nhất thiết xử lý hết số byte được yêu cầu:

- read trả số byte hiện có, có thể nhỏ hơn kích thước buffer.
- write có thể ghi một phần vì buffer, tín hiệu hoặc giới hạn tài nguyên.
- Nonblocking thường làm partial I/O xuất hiện rõ hơn khi buffer chỉ còn một phần chỗ trống.

Ứng dụng phải cập nhật offset và tiếp tục phần còn lại khi phù hợp. Không được giả định một lần send tương ứng một message nguyên vẹn ở đầu nhận trên TCP stream.

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all_blocking(int fd, const void *data, size_t length) {
    const char *p = data;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = write(fd, p + sent, length - sent);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        sent += (size_t)n;
    }
    return 0;
}
~~~

Hàm trên dành cho descriptor blocking và tiếp tục khi write bị ngắt trước khi ghi byte nào. Với nonblocking, nếu nhận EAGAIN, hàm cần giữ lại vị trí sent và chờ descriptor writable trước khi tiếp tục; không thể chỉ lặp ngay lập tức.

## 10. PIPE_BUF và tính nguyên tử của write trên pipe

Pipe là byte stream, nhưng POSIX quy định tính nguyên tử cho một số lần write nhỏ:

- Một lần write có kích thước không vượt PIPE_BUF được bảo vệ khỏi việc byte của lần write đó bị xen kẽ với byte từ writer khác.
- Với blocking pipe, write không vượt PIPE_BUF có thể chờ tới khi đủ chỗ để ghi nguyên tử.
- Với nonblocking pipe, write không vượt PIPE_BUF thường ghi toàn bộ hoặc trả EAGAIN nếu chưa đủ chỗ.
- Write lớn hơn PIPE_BUF có thể bị chia nhỏ và xen kẽ với dữ liệu từ writer khác; có thể trả partial write trong chế độ nonblocking.

PIPE_BUF là giới hạn về atomicity, không phải tổng dung lượng pipe buffer. Kích thước pipe buffer có thể lớn hơn và phụ thuộc hệ thống.

## 11. Socket blocking và nonblocking

Với TCP socket:

- accept trên listening socket blocking chờ kết nối mới.
- recv/read trên socket blocking chờ dữ liệu khi receive buffer rỗng và kết nối chưa kết thúc.
- send/write có thể chờ khi send buffer không còn chỗ; lời gọi cũng có thể trả partial write.
- Khi peer đóng chiều gửi, recv có thể trả 0 sau khi dữ liệu đã nhận được đọc hết.

Với socket nonblocking:

- accept trả EAGAIN/EWOULDBLOCK nếu chưa có kết nối chờ.
- recv trả EAGAIN/EWOULDBLOCK nếu chưa có dữ liệu.
- send có thể trả EAGAIN hoặc ghi một phần nếu buffer chưa đủ chỗ.
- connect thường trả EINPROGRESS; ứng dụng theo dõi writable/error rồi kiểm tra SO_ERROR để biết kết quả kết nối.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server socket
    C->>S: SYN / kết nối tới
    Note over S: Kết nối vào listen queue
    S->>S: accept() được đánh thức
    S-->>C: Kết nối được chấp nhận
    C->>S: Gửi dữ liệu
    Note over S: recv() có dữ liệu để đọc
~~~

Writable không luôn có nghĩa connect thành công. Với nonblocking connect, sau khi poll báo writable hoặc error, phải gọi getsockopt(SOL_SOCKET, SO_ERROR) để lấy lỗi kết nối thực tế.

## 12. Message queue và semaphore

POSIX message queue cung cấp message có ranh giới riêng, khác byte stream của pipe/socket:

- mq_receive trên queue rỗng có thể chặn.
- mq_send trên queue đầy có thể chặn.
- Khi queue được mở với O_NONBLOCK, thao tác chưa thể tiến triển trả EAGAIN.
- mq_notify có thể thông báo khi message xuất hiện theo quy tắc đăng ký của API; cần quản lý đăng ký và race đúng cách.

Semaphore dùng bộ đếm để điều phối quyền truy cập hoặc số lượng tài nguyên:

- sem_wait giảm giá trị nếu giá trị dương.
- Nếu giá trị bằng 0, sem_wait blocking chờ.
- sem_post tăng giá trị và có thể đánh thức một waiter.
- sem_trywait trả ngay EAGAIN nếu không lấy được token.
- sem_wait có thể bị ngắt bởi signal và trả EINTR; ứng dụng cần xử lý theo chính sách retry hoặc hủy.

Semaphore không tự mang payload; nó đồng bộ quyền truy cập. Dữ liệu thường nằm trong shared memory hoặc một vùng lưu trữ khác.

## 13. Shared memory không tự cung cấp điều kiện chờ

Shared memory cho phép nhiều tiến trình truy cập cùng vùng dữ liệu, nhưng thao tác load/store thông thường không tự tạo một cơ chế chờ hoặc đánh thức tiến trình khác.

Nếu producer ghi dữ liệu vào shared memory, consumer cần một cơ chế đồng bộ để biết khi nào dữ liệu sẵn sàng:

- POSIX semaphore.
- Process-shared mutex và condition variable.
- Futex (primitive đồng bộ đặc thù Linux).
- eventfd (Linux) hoặc một descriptor dùng để báo hiệu cho event loop.

~~~mermaid
flowchart LR
    P["Producer process"] --> SHM["Shared memory: payload"]
    P --> SIG["Semaphore / eventfd / condition"]
    SHM --> C["Consumer process"]
    SIG --> C
    C --> CHECK["Kiểm tra predicate và đọc payload"]
~~~

Payload và tín hiệu là hai phần khác nhau. Tín hiệu báo consumer nên kiểm tra trạng thái; dữ liệu vẫn phải được bảo vệ bằng quy tắc đồng bộ và memory ordering phù hợp.

## 14. Condition variable và predicate

Condition variable cho phép một thread ngủ cho tới khi một điều kiện chia sẻ có thể đã thay đổi. Điều kiện thực tế thường được biểu diễn bằng một **predicate** trên dữ liệu bảo vệ bởi mutex.

Ví dụ consumer chờ queue không rỗng:

~~~c
pthread_mutex_lock(&mutex);
while (queue_is_empty()) {
    pthread_cond_wait(&not_empty, &mutex);
}
item = queue_pop();
pthread_mutex_unlock(&mutex);
~~~

Producer:

~~~c
pthread_mutex_lock(&mutex);
queue_push(item);
pthread_cond_signal(&not_empty);
pthread_mutex_unlock(&mutex);
~~~

pthread_cond_wait atomically nhả mutex và đưa thread vào trạng thái chờ theo hợp đồng của API; khi được đánh thức, nó lấy lại mutex trước khi trả về. Thread phải kiểm tra predicate trong vòng while vì:

- Có thể có spurious wakeup.
- Một thread khác có thể lấy item trước.
- Signal không lưu lại như một token nếu chưa có waiter.
- Predicate có thể thay đổi trước khi waiter giành lại mutex.

Không dùng if thay cho while nếu logic cần predicate vẫn đúng sau khi thức dậy.

## 15. Lost wakeup và cách tránh

Lost wakeup xảy ra khi consumer kiểm tra điều kiện, producer thay đổi điều kiện và phát signal, rồi consumer mới bắt đầu chờ. Nếu thao tác kiểm tra và đăng ký chờ không được phối hợp đúng, tín hiệu có thể bị bỏ lỡ và consumer ngủ dù điều kiện đã đúng.

Mẫu an toàn với condition variable:

1. Consumer khóa mutex.
2. Consumer kiểm tra predicate dưới mutex.
3. Nếu predicate sai, consumer gọi pthread_cond_wait; thao tác nhả mutex và đăng ký chờ là nguyên tử theo hợp đồng.
4. Producer khóa cùng mutex, thay đổi predicate, rồi signal/broadcast.
5. Consumer thức dậy, lấy lại mutex và kiểm tra predicate lần nữa.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant M as Mutex + predicate
    participant P as Producer
    C->>M: lock và kiểm tra queue rỗng
    C->>M: cond_wait: atomically unlock + wait
    P->>M: lock
    P->>M: thêm item vào queue
    P->>M: signal và unlock
    M-->>C: đánh thức consumer
    C->>M: lock lại và kiểm tra predicate
    C->>M: lấy item, unlock
~~~

Signal không thay thế dữ liệu trạng thái. Predicate mới là nguồn sự thật; condition variable chỉ giúp chờ hiệu quả khi predicate chưa đúng.

## 16. Process-shared synchronization

Mutex và condition variable mặc định thường dùng giữa các thread trong cùng process. Nếu muốn đồng bộ giữa các process, đối tượng đồng bộ phải nằm trong vùng nhớ chia sẻ và được cấu hình process-shared theo API.

Với pthread:

- Dùng pthread_mutexattr_setpshared(..., PTHREAD_PROCESS_SHARED) cho mutex dùng chung giữa process.
- Dùng pthread_condattr_setpshared(..., PTHREAD_PROCESS_SHARED) cho condition variable dùng chung giữa process.
- Đặt các đối tượng đồng bộ trong shared memory mà các process cùng ánh xạ.

Không đặt một mutex process-shared trong vùng heap riêng tư của một process rồi mong process khác truy cập cùng đối tượng. Các process phải nhìn thấy cùng vùng lưu trữ và tuân theo cùng vòng đời đối tượng.

Robust mutex là một tùy chọn khác trên các hệ hỗ trợ: nếu owner chết khi giữ mutex, waiter có thể nhận EOWNERDEAD. Sau khi sửa trạng thái được bảo vệ, waiter phải gọi pthread_mutex_consistent() trước khi mở khóa để đánh dấu mutex đã nhất quán. Nếu mở khóa mà không khôi phục trạng thái nhất quán, các lần khóa sau có thể nhận ENOTRECOVERABLE. Đây không phải mặc định của mọi mutex và không thay thế thiết kế phục hồi dữ liệu.

## 17. select(), poll() và readiness notification

Một event loop có thể quản lý nhiều descriptor mà không cần một thread blocking riêng cho từng kết nối. Nó đăng ký các descriptor muốn theo dõi, chờ kernel thông báo descriptor nào có khả năng thực hiện I/O mà không block.

Các API phổ biến:

| API | Đặc điểm |
|---|---|
| select | Theo dõi read/write/exception set; có giới hạn FD_SETSIZE trên nhiều hệ thống và cần chuẩn bị lại fd_set mỗi lần |
| poll | Dùng mảng pollfd; không có giới hạn fd_set cố định kiểu select nhưng thường quét danh sách descriptor mỗi lần |
| epoll (Linux) | Kernel duy trì interest list và ready list; phù hợp event loop với nhiều descriptor |

Readiness là tín hiệu rằng thao tác tương ứng có thể tiến triển mà không phải chờ theo trạng thái quan sát được. Nó không phải lời hứa rằng một lần read/write sẽ xử lý toàn bộ dữ liệu hoặc không bao giờ trả EAGAIN.

~~~mermaid
flowchart TD
    LOOP["Event loop"] --> WAIT["select / poll / epoll_wait"]
    WAIT --> READY["Danh sách FD có sự kiện"]
    READY --> HANDLE["Gọi accept / recv / send"]
    HANDLE --> UPDATE["Cập nhật trạng thái kết nối"]
    UPDATE --> LOOP
~~~

Với socket hoặc pipe trong event loop, thường đặt descriptor ở nonblocking để xử lý race giữa lúc nhận readiness và lúc thực hiện syscall.

## 18. Level-triggered và edge-triggered

epoll trên Linux hỗ trợ hai kiểu thông báo chính:

- **Level-triggered (LT):** nếu descriptor vẫn còn điều kiện sẵn sàng, kernel tiếp tục báo ở các lần chờ sau.
- **Edge-triggered (ET):** kernel báo khi trạng thái sẵn sàng chuyển đổi theo quy tắc edge. Nếu ứng dụng chỉ đọc một phần dữ liệu rồi quay lại chờ, có thể không nhận edge mới vì descriptor vẫn sẵn sàng.

Với edge-triggered, mẫu thông dụng là đặt FD nonblocking và đọc/ghi lặp cho tới khi nhận EAGAIN/EWOULDBLOCK. Khi đó ứng dụng đã xử lý hết lượng dữ liệu hiện có tại thời điểm đó và có thể chờ edge tiếp theo.

~~~mermaid
flowchart LR
    DATA["Dữ liệu đến"] --> EDGE["EPOLLET phát edge"]
    EDGE --> READ["read() lặp"]
    READ --> MORE{"read còn dữ liệu?"}
    MORE -->|"Có"| READ
    MORE -->|"EAGAIN"| WAIT["Quay lại epoll_wait"]
~~~

Level-triggered dễ bắt đầu hơn vì descriptor còn sẵn sàng sẽ tiếp tục được báo. Edge-triggered có thể giảm số lần thông báo nhưng yêu cầu quản lý trạng thái cẩn thận. Cả hai đều cần xử lý lỗi, EOF và partial I/O.

## 19. Readiness khác completion

Readiness notification và asynchronous I/O completion là hai mô hình khác nhau:

- **Readiness:** kernel báo thao tác có thể tiến triển; ứng dụng vẫn gọi read/recv/write/send để thực hiện I/O.
- **Completion:** ứng dụng gửi một yêu cầu I/O; sau đó nhận thông báo khi yêu cầu đã hoàn tất hoặc thất bại.

select, poll và epoll chủ yếu là API readiness. Một completion API như io_uring có mô hình submission/completion riêng trên Linux. Không nên coi epoll báo readable là dữ liệu đã được copy vào buffer của ứng dụng; ứng dụng vẫn phải gọi recv/read.

## 20. accept và connect ở chế độ nonblocking

Listening socket nonblocking:

~~~c
int client_fd = accept(listen_fd, NULL, NULL);
if (client_fd == -1) {
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        /* Chưa có kết nối đang chờ; quay lại event loop */
    } else if (errno == EINTR) {
        /* Thử lại hoặc quay lại vòng lặp theo chính sách */
    } else {
        perror("accept");
    }
}
~~~

Nonblocking connect:

~~~c
int rc = connect(fd, (struct sockaddr *)&addr, addrlen);
if (rc == -1 && errno == EINPROGRESS) {
    /* Theo dõi writable/error bằng poll hoặc epoll */
    /* Khi có sự kiện, gọi getsockopt(SOL_SOCKET, SO_ERROR) */
}
~~~

Khi poll báo writable, kết nối có thể đã thành công hoặc đã thất bại. Kiểm tra SO_ERROR:

~~~c
int error = 0;
socklen_t len = sizeof(error);
if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &len) == -1) {
    perror("getsockopt");
} else if (error != 0) {
    /* error là mã lỗi kết nối */
}
~~~

Không xem EINPROGRESS là kết nối thất bại; nó báo thao tác kết nối chưa hoàn tất và sẽ được kiểm tra sau.

## 21. EINTR và tín hiệu

Một system call blocking có thể bị ngắt bởi signal. Nếu syscall trả -1 và errno = EINTR, ứng dụng cần quyết định:

- Thử lại nếu thao tác vẫn cần thực hiện.
- Xử lý tín hiệu rồi tiếp tục.
- Kết thúc thao tác nếu signal yêu cầu hủy hoặc deadline đã hết.

Một số system call có thể được tự động restart tùy signal handler và cờ SA_RESTART; không nên giả định mọi lời gọi đều tự restart.

Nếu syscall đã truyền một phần dữ liệu trước khi bị ngắt, nó có thể trả số byte đã xử lý thay vì -1/EINTR. Vì vậy, kiểm tra giá trị trả về trước, chỉ xem errno khi hàm báo lỗi.

Với timeout, nên tính deadline bằng clock monotonic và tính lại thời gian còn lại sau EINTR. Nếu mỗi lần retry lại chờ nguyên timeout ban đầu, tổng thời gian chờ có thể vượt deadline mong muốn.

## 22. Timeout và điều kiện chờ có thời hạn

Blocking vô thời hạn có thể khiến một thread hoặc request giữ tài nguyên quá lâu nếu peer không bao giờ gửi dữ liệu. Timeout giúp giới hạn thời gian chờ:

- poll nhận timeout tính bằng millisecond.
- select nhận timeout qua timeval và có thể sửa giá trị timeout theo hệ thống.
- epoll_wait nhận timeout tính bằng millisecond.
- pthread_cond_timedwait nhận absolute timeout theo clock được cấu hình.
- Socket có SO_RCVTIMEO/SO_SNDTIMEO trên các hệ hỗ trợ; semantics cần xem tài liệu nền tảng.

Timeout không chứng minh peer đã chết. Nó chỉ nói điều kiện chưa xảy ra trong thời gian chờ. Ứng dụng cần quyết định retry, hủy request, báo lỗi hoặc giữ trạng thái để tiếp tục sau.

## 23. Backpressure và điều kiện ghi

Buffer pipe và socket có kích thước hữu hạn. Nếu producer tạo dữ liệu nhanh hơn consumer xử lý, buffer đầy và writer có thể bị chặn hoặc nhận EAGAIN trong chế độ nonblocking. Đây là **backpressure**: tốc độ của bên gửi bị giới hạn bởi khả năng tiếp nhận của bên nhận.

~~~mermaid
flowchart LR
    PRODUCER["Producer nhanh"] --> BUFFER["Buffer hữu hạn"]
    BUFFER --> CONSUMER["Consumer chậm"]
    BUFFER --> FULL{"Buffer đầy?"}
    FULL -->|"Blocking"| PAUSE["Producer ngủ/chờ"]
    FULL -->|"Nonblocking"| EAGAIN["Producer nhận EAGAIN"]
    PAUSE --> CONSUMER
    EAGAIN --> RETRY["Chờ writable rồi thử lại"]
    RETRY --> CONSUMER
~~~

Không nên bỏ qua dữ liệu khi gặp EAGAIN nếu giao thức yêu cầu tin cậy. Event loop thường giữ phần dữ liệu chưa gửi trong output queue của ứng dụng và chỉ đăng ký writable interest khi queue không rỗng. Khi gửi hết, có thể bỏ writable interest để tránh event loop liên tục nhận thông báo rằng socket luôn writable.

Backpressure cần có giới hạn bộ nhớ: nếu output queue trong ứng dụng tăng vô hạn, hệ thống có thể hết RAM dù socket nonblocking.

## 24. Thundering herd và đánh thức nhiều waiter

Nếu nhiều thread cùng chờ một socket hoặc một tài nguyên, một sự kiện có thể đánh thức nhiều thread dù chỉ một thread lấy được dữ liệu. Các thread còn lại thức dậy, tranh khóa hoặc gọi read rồi nhận EAGAIN. Hiện tượng đánh thức thừa này thường được gọi là **thundering herd**.

Các cách giảm:

- Chỉ một event loop/thread sở hữu một nhóm descriptor.
- Dùng cơ chế phân phối accept phù hợp, chẳng hạn EPOLLEXCLUSIVE trên Linux khi áp dụng được.
- Chọn signal một waiter thay vì broadcast nếu chỉ một consumer cần tiến triển.
- Chia workload hoặc listener để giảm tranh chấp.
- Dùng queue và semaphore với quy tắc ownership rõ.

Không phải lúc nào broadcast cũng sai. Khi một thay đổi làm predicate của nhiều waiter cùng đúng, broadcast có thể cần thiết. Hãy chọn số waiter được đánh thức theo semantics của tài nguyên.

## 25. Tránh deadlock khi chờ IPC

Blocking có thể tạo deadlock nếu các tiến trình chờ lẫn nhau. Ví dụ A ghi vào pipe đầy và chờ B đọc; B lại chờ A gửi message trên một pipe khác trước khi đọc pipe đầu tiên.

Nguyên tắc:

- Xác định thứ tự gửi/nhận giữa các tiến trình.
- Đóng đúng các đầu pipe không dùng.
- Tránh giữ mutex trong khi chờ một tiến trình khác cần chính mutex đó.
- Dùng timeout hoặc giao thức hủy để phá chờ vô hạn khi phù hợp.
- Với socket hai chiều, thiết kế framing và giới hạn buffer rõ ràng.
- Theo dõi queue depth và thời gian chờ để phát hiện tắc nghẽn.

Nonblocking không tự loại bỏ deadlock logic. Một ứng dụng có thể không block trong syscall nhưng vẫn chờ vô hạn trong state machine vì không còn sự kiện nào có thể làm tiến trình tiến triển.

## 26. Chọn blocking hay nonblocking

| Tình huống | Blocking thường phù hợp | Nonblocking/event-driven thường phù hợp |
|---|---|---|
| Chương trình đơn giản, ít kết nối | Code tuần tự dễ hiểu | Có thể tăng độ phức tạp không cần thiết |
| Một thread phục vụ nhiều socket | Một socket chậm có thể chặn các socket khác | Event loop theo dõi nhiều FD |
| Pipe giữa hai tiến trình có giao thức đơn giản | read/write blocking dễ dùng | Hữu ích khi cần multiplex nhiều nguồn |
| Server nhiều kết nối đồng thời | Thread-per-connection hoặc thread pool có giới hạn | Event loop giảm số thread chờ |
| Shared memory producer/consumer | Semaphore/condition wait | Try-wait + event loop nếu cần |
| Xử lý có deadline | Blocking có timeout | Nonblocking kết hợp timer/event loop |

Blocking có thể là lựa chọn tốt nếu số lượng kết nối nhỏ, logic đơn giản và thread pool được giới hạn. Nonblocking phù hợp khi một thread cần quản lý nhiều descriptor hoặc cần phản hồi các sự kiện khác trong lúc chờ. Cả hai đều cần thiết kế timeout, cancellation và backpressure.

## 27. Mẫu event loop poll đơn giản

Ví dụ sau minh họa chờ một pipe read end bằng poll. Khi pipe chưa có dữ liệu, poll ngủ thay vì lặp read liên tục:

~~~c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int fd[2];
    if (pipe(fd) == -1) {
        perror("pipe");
        return 1;
    }

    pid_t pid = fork();
    if (pid == -1) {
        perror("fork");
        close(fd[0]);
        close(fd[1]);
        return 1;
    }
    if (pid == 0) {
        close(fd[0]);
        sleep(1);
        const char message[] = "poll woke up\n";
        if (write(fd[1], message, sizeof(message) - 1) == -1)
            perror("child write");
        close(fd[1]);
        _exit(0);
    }

    close(fd[1]);
    int flags = fcntl(fd[0], F_GETFL);
    if (flags == -1 ||
        fcntl(fd[0], F_SETFL, flags | O_NONBLOCK) == -1) {
        perror("fcntl");
        close(fd[0]);
        (void)waitpid(pid, NULL, 0);
        return 1;
    }

    struct pollfd pfd = {
        .fd = fd[0],
        .events = POLLIN
    };

    int rc;
    do {
        rc = poll(&pfd, 1, 5000);
    } while (rc == -1 && errno == EINTR);

    if (rc == -1) {
        perror("poll");
    } else if (rc == 0) {
        puts("timeout: chua co su kien");
    } else if (pfd.revents & (POLLIN | POLLHUP)) {
        char buffer[128];
        for (;;) {
            ssize_t n = read(fd[0], buffer, sizeof(buffer));
            if (n > 0) {
                if (write(STDOUT_FILENO, buffer, (size_t)n) == -1)
                    perror("stdout write");
                continue;
            }
            if (n == 0)
                break;
            if (errno == EINTR)
                continue;
            if (errno == EAGAIN || errno == EWOULDBLOCK)
                break;
            perror("read");
            break;
        }
    } else if (pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) {
        puts("pipe co loi, hangup hoac FD khong hop le");
    }

    close(fd[0]);
    (void)waitpid(pid, NULL, 0);
    return 0;
}
~~~

Tiến trình con ghi một message sau một giây rồi đóng write end. Tiến trình cha chờ poll trên read end nonblocking, sau đó đọc cho tới EAGAIN hoặc EOF. POLLHUP có thể xuất hiện cùng POLLIN khi vẫn còn dữ liệu cần đọc trước EOF. Trong server thật, poll thường theo dõi nhiều FD và vòng lặp xử lý tất cả revents.

## 28. Những nhầm lẫn thường gặp

1. **Cho rằng blocking làm cả hệ thống dừng:** chỉ luồng đang chờ bị ngủ; scheduler có thể chạy luồng khác.
2. **Cho rằng nonblocking tự làm I/O bất đồng bộ:** nó chỉ trả về sớm khi chưa sẵn sàng; ứng dụng vẫn phải thử lại hoặc chờ event.
3. **Cho rằng EAGAIN là lỗi nghiêm trọng:** với nonblocking, đây thường là trạng thái bình thường.
4. **Busy loop khi nhận EAGAIN:** lặp ngay không chờ sự kiện có thể làm CPU bận 100%.
5. **Cho rằng readiness là completion:** readable/writable chỉ báo thao tác có thể tiến triển; vẫn phải gọi read/write.
6. **Cho rằng một lần read nhận đủ message:** pipe và TCP là byte stream; read có thể trả partial data.
7. **Cho rằng EOF là byte đặc biệt:** EOF là kết quả read khi buffer rỗng và không còn writer.
8. **Quên đóng write end sau fork:** reader có thể không bao giờ nhận EOF.
9. **Cho rằng condition signal lưu lại như semaphore token:** signal có thể không có tác dụng nếu không có waiter; predicate mới là trạng thái cần kiểm tra.
10. **Dùng if thay cho while với condition variable:** spurious wakeup hoặc waiter khác có thể làm predicate sai trở lại.
11. **Cho rằng mọi syscall tự restart sau signal:** hành vi phụ thuộc syscall, signal handler và SA_RESTART.
12. **Cho rằng poll writable nghĩa connect thành công:** cần kiểm tra SO_ERROR sau nonblocking connect.
13. **Cho rằng O_NONBLOCK tác động riêng từng integer FD:** cờ trạng thái mở có thể được chia sẻ qua dup/fork.
14. **Cho rằng nonblocking loại bỏ deadlock:** deadlock có thể nằm trong giao thức và state machine, không chỉ trong syscall.

## 29. Bài tập thực hành

Thực hiện trong môi trường Linux:

Lưu ví dụ C ở mục 5 thành file blocking_pipe.c và ví dụ ở mục 27 thành file poll_pipe.c trong thư mục lab trước khi chạy các lệnh sau.

~~~bash
gcc -std=c11 -Wall -Wextra -O2 blocking_pipe.c -o blocking_pipe
./blocking_pipe

gcc -std=c11 -Wall -Wextra -O2 poll_pipe.c -o poll_pipe
./poll_pipe

mkfifo /tmp/ipc-demo.fifo
# Terminal 1: chay lenh doc va de no cho
cat /tmp/ipc-demo.fifo
# Terminal 2: chay dong ghi trong mot shell khac
printf 'hello from fifo\n' > /tmp/ipc-demo.fifo
# Sau khi ca hai lenh ket thuc
rm /tmp/ipc-demo.fifo
~~~

Để thử FIFO, chạy lệnh cat ở terminal thứ nhất và lệnh printf ở terminal thứ hai; cat sẽ chờ tới khi writer mở FIFO và gửi dữ liệu. Thực hiện các lệnh theo thứ tự phù hợp: tạo FIFO trước, mở cat ở terminal thứ nhất, ghi từ terminal thứ hai, rồi xóa FIFO sau khi cả hai lệnh kết thúc. Không dùng đường dẫn FIFO đang được ứng dụng khác sử dụng.

1. Chạy ví dụ pipe blocking và quan sát thời gian cha chờ trước khi con ghi.
2. Thay read end bằng O_NONBLOCK; đọc trước khi writer ghi và quan sát EAGAIN.
3. Đóng write end ở mọi tiến trình rồi đọc pipe rỗng; xác nhận read trả 0.
4. Tạo FIFO bằng mkfifo; chạy một tiến trình đọc và một tiến trình ghi ở hai terminal.
5. Dùng poll để chờ FIFO readable; so sánh với vòng lặp read nonblocking không có poll.
6. Viết TCP server dùng nonblocking accept; khi accept trả EAGAIN, quay lại event loop.
7. Với nonblocking connect, chờ writable rồi kiểm tra SO_ERROR.
8. Tạo producer/consumer dùng shared memory và process-shared semaphore hoặc condition variable.
9. Thêm timeout cho thao tác chờ và ghi nhận thời gian thực tế khi bị EINTR.
10. Tạo tình huống output queue tăng khi consumer chậm; giới hạn queue và áp dụng backpressure.

### Câu hỏi phân tích

1. Vì sao read trên pipe rỗng có thể chặn nhưng read trên pipe đã mất mọi writer trả 0?
2. Tại sao nonblocking không đồng nghĩa với asynchronous I/O?
3. Khi nào cần dùng poll/epoll thay vì lặp read?
4. Vì sao edge-triggered event loop phải đọc tới EAGAIN?
5. Tại sao condition variable phải dùng chung mutex với predicate?
6. Một luồng vừa được đánh thức có chắc chắn lấy được dữ liệu không? Vì sao?
7. Khi nào nên dùng signal một waiter và khi nào nên broadcast?
8. Vì sao connect trả EINPROGRESS nhưng socket sau đó writable vẫn có thể thất bại?

## 30. Ghi nhớ

Blocking cho phép một lời gọi chờ điều kiện tiến triển; kernel có thể đưa luồng vào wait queue để scheduler chạy công việc khác. Nonblocking trả về sớm khi thao tác chưa sẵn sàng, thường bằng EAGAIN/EWOULDBLOCK. Những điều kiện đánh thức phụ thuộc tài nguyên: dữ liệu tới, buffer có chỗ, kết nối mới xuất hiện, peer đóng, semaphore được post hoặc predicate của condition variable thay đổi.

Nonblocking cần kết hợp readiness notification như select, poll hoặc epoll để tránh busy waiting. Readiness khác completion; ứng dụng vẫn phải thực hiện read/write và xử lý partial I/O, EOF, EINTR, EAGAIN, timeout và lỗi. Với condition variable, luôn kiểm tra predicate trong vòng while và phối hợp predicate với mutex để tránh lost wakeup. Shared memory cần primitive đồng bộ riêng; bản thân vùng nhớ dùng chung không tự đánh thức tiến trình.

**Hãy chọn blocking hay nonblocking theo số lượng kết nối, mô hình luồng và yêu cầu phản hồi; sau đó xác định rõ điều kiện chờ, cách đánh thức, timeout và backpressure để mọi tiến trình đều có đường tiến triển khi hệ thống hoạt động bình thường hoặc gặp lỗi.**
