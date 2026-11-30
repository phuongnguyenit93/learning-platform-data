# Đóng kênh, lỗi phía đối tác và dọn dẹp tài nguyên giao tiếp

Một kênh giao tiếp giữa các tiến trình có vòng đời: được tạo, được mở ở hai đầu, truyền dữ liệu, kết thúc và giải phóng tài nguyên. Phần kết thúc thường gây lỗi khó hiểu nếu chương trình nhầm lẫn giữa việc đóng một bộ mô tả cục bộ, việc đối tác ngừng gửi dữ liệu và việc đối tượng IPC bị xóa khỏi hệ thống.

Trong nền tảng hệ thống máy tính, cần xem giao tiếp liên tiến trình (interprocess communication — IPC) như một phần của quản lý tài nguyên. Tiến trình phải nhận biết trạng thái của đối tác, xử lý dữ liệu còn đang nằm trong bộ đệm, đóng đúng đầu kênh và giải phóng các đối tượng dùng chung vào đúng thời điểm. Những quy tắc này áp dụng cho pipe, socket, hàng đợi thông điệp, bộ nhớ chia sẻ và semaphore, dù mỗi cơ chế có API và ngữ nghĩa kết thúc riêng.

## 1. Vòng đời của một kênh IPC

Một kênh IPC thường có ba thành phần cần phân biệt:

- **Đối tượng giao tiếp** do hệ điều hành quản lý, chẳng hạn pipe, socket, hàng đợi thông điệp hoặc vùng bộ nhớ chia sẻ.
- **Điểm cuối (endpoint)** mà mỗi tiến trình sử dụng để đọc, ghi hoặc gửi nhận thông điệp.
- **Tham chiếu cục bộ** tới điểm cuối, thường được biểu diễn bằng file descriptor trên Unix hoặc handle trên Windows.

Một tiến trình gọi `close()` để đóng file descriptor của chính nó. Thao tác này giải phóng tham chiếu cục bộ; nó không nhất thiết xóa đối tượng IPC và cũng không chứng minh rằng ứng dụng ở đầu kia đã xử lý dữ liệu. Nếu descriptor đã được nhân bản bằng `dup()` hoặc được kế thừa qua `fork()`, đối tượng có thể vẫn còn tham chiếu khác.

Có thể mô hình hóa vòng đời ở mức ứng dụng bằng các trạng thái sau:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `OPEN` | Kênh sẵn sàng trao đổi dữ liệu | Thực hiện đọc, ghi và kiểm tra lỗi |
| `CLOSING` | Một phía đã bắt đầu kết thúc | Ngừng tạo yêu cầu mới, xử lý dữ liệu còn lại và hoàn tất giao thức đóng |
| `CLOSED` | Điểm cuối cục bộ đã được giải phóng | Không tiếp tục dùng descriptor hoặc handle đó |
| `FAILED` | Giao tiếp không thể tiếp tục theo giao thức hiện tại | Ghi nhận nguyên nhân, hủy thao tác đang chờ và dọn dẹp |

Đây là trạng thái logic của chương trình. Trạng thái thật của pipe hay socket còn phụ thuộc vào trạng thái của đối tác và các tham chiếu khác trong hệ thống.

## 2. Đóng một đầu kênh và ý nghĩa của EOF

### Pipe và FIFO

Pipe có hai hướng rõ ràng: đầu ghi và đầu đọc. Khi **tất cả** file descriptor tham chiếu tới đầu ghi đã đóng, tiến trình đọc sẽ nhận EOF sau khi đọc hết dữ liệu còn trong pipe. Trên Unix, `read()` trả về `0` để báo điều đó. EOF không phải lỗi; nó là tín hiệu cho biết sẽ không còn byte nào được gửi qua đầu ghi đó.

Chiều ngược lại cũng quan trọng. Nếu mọi đầu đọc đã đóng mà một tiến trình tiếp tục ghi, thao tác ghi có thể phát sinh tín hiệu `SIGPIPE`. Nếu tiến trình bỏ qua hoặc xử lý tín hiệu này, `write()` trả về lỗi `EPIPE`. Vì vậy, chương trình ghi cần có chiến lược xử lý trường hợp người nhận đã rời kênh.

Sau `fork()`, cả tiến trình cha và con đều có thể giữ bản sao của các descriptor. Nếu tiến trình cha quên đóng đầu ghi mà nó không dùng, tiến trình con đọc pipe có thể chờ mãi vì hệ điều hành vẫn thấy một đầu ghi còn mở. Quy tắc thực hành là đóng ngay những đầu kênh không thuộc trách nhiệm của tiến trình sau khi tạo tiến trình con.

### Socket TCP và đóng một chiều

TCP hỗ trợ kết thúc một chiều. Khi một phía gọi `shutdown(fd, SHUT_WR)`, phía đó báo rằng nó sẽ không gửi thêm dữ liệu. Dữ liệu đã được đưa vào hàng đợi gửi vẫn có thể được truyền trước tín hiệu FIN. Phía nhận đọc hết dữ liệu đã đến rồi nhận `recv()` trả về `0`, nghĩa là đầu gửi của đối tác đã đóng một cách có trật tự.

Điều này không nhất thiết kết thúc chiều giao tiếp còn lại. Sau khi nhận EOF từ đối tác, một ứng dụng TCP vẫn có thể gửi phản hồi nếu giao thức ứng dụng cho phép. `shutdown()` điều khiển một hoặc cả hai chiều của socket; `close()` giải phóng descriptor cục bộ. Khi còn descriptor khác tham chiếu cùng socket, việc đóng một descriptor chưa chắc kết thúc socket ngay lập tức.

FIN thể hiện kết thúc có trật tự. RST thể hiện kết nối bị đặt lại bất thường, ví dụ do tiến trình hoặc hệ thống ở đầu kia gặp sự cố. RST thường khiến thao tác đọc hoặc ghi đang diễn ra báo lỗi như `ECONNRESET`. Không nên diễn giải mọi lần kết nối biến mất thành EOF bình thường.

### Những cơ chế IPC khác

Ngữ nghĩa đóng phụ thuộc loại tài nguyên. Bảng dưới đây phân biệt việc đóng một handle với việc xóa tên hoặc đối tượng IPC:

| Cơ chế | Đóng tham chiếu cục bộ | Xóa hoặc đánh dấu xóa đối tượng |
|---|---|---|
| Pipe ẩn danh | `close(fd)` | Đối tượng được thu hồi khi không còn tham chiếu cần thiết |
| Socket | `close(fd)`; có thể dùng `shutdown()` để kết thúc một chiều | Socket được hệ điều hành thu hồi khi vòng đời và các tham chiếu kết thúc |
| POSIX message queue | `mq_close()` | `mq_unlink()` gỡ tên hàng đợi; việc thu hồi hoàn tất khi các tham chiếu còn lại được đóng |
| POSIX shared memory | `munmap()` bỏ ánh xạ; `close()` đóng descriptor mở tên | `shm_unlink()` gỡ tên đối tượng |
| POSIX named semaphore | `sem_close()` | `sem_unlink()` gỡ tên semaphore |
| System V IPC | Đóng hoặc giải phóng tài nguyên cục bộ tương ứng | Các thao tác như `shmctl(..., IPC_RMID, ...)`, `msgctl(..., IPC_RMID, ...)` hoặc `semctl(..., IPC_RMID, ...)` đánh dấu/xóa đối tượng |

Với bộ nhớ chia sẻ, `munmap()` và `shm_unlink()` có vai trò khác nhau: thao tác đầu bỏ vùng ánh xạ khỏi không gian địa chỉ của tiến trình; thao tác sau gỡ tên để tiến trình mới không thể mở đối tượng qua tên đó. Các tiến trình đang giữ ánh xạ có thể tiếp tục sử dụng vùng nhớ cho đến khi chúng bỏ ánh xạ và đối tượng được thu hồi. Do đó, xóa tên không thay thế việc phối hợp thời điểm kết thúc giữa các tiến trình.

Với UDP, không có bắt tay đóng kết nối tương đương FIN của TCP. Việc đóng socket UDP ở một tiến trình chỉ giải phóng tài nguyên cục bộ; ứng dụng không thể dựa vào đó để suy ra rằng đối tác đã nhận được một thông báo kết thúc.

## 3. Nhận biết lỗi từ phía đối tác

Một chương trình IPC cần phân biệt kết thúc bình thường, lỗi kết nối, điều kiện tạm thời và lỗi giao thức. Cùng một giá trị trả về có thể mang ý nghĩa khác nhau tùy API, vì vậy cần kiểm tra cả giá trị trả về lẫn mã lỗi của hệ điều hành.

| Tình huống | Dấu hiệu thường gặp trên Unix | Cách diễn giải |
|---|---|---|
| Đối tác đóng đầu gửi có trật tự | `read()` hoặc `recv()` trả về `0` sau khi dữ liệu đã được đọc hết | EOF; kết thúc luồng dữ liệu theo chiều đó |
| Không còn người đọc pipe | `SIGPIPE` hoặc `write()` trả `EPIPE` nếu tín hiệu được xử lý/bỏ qua | Không thể gửi thêm qua pipe |
| Kết nối TCP bị đặt lại | `ECONNRESET` | Kết nối bị kết thúc bất thường |
| Socket không còn trạng thái kết nối phù hợp | Có thể gặp `ENOTCONN` hoặc `EPIPE` | Kiểm tra trạng thái socket và trình tự đóng |
| Thao tác bị ngắt bởi tín hiệu | `EINTR` | Có thể thử lại thao tác phù hợp nếu chưa có dữ liệu được chuyển |
| Descriptor ở chế độ không chặn nhưng chưa sẵn sàng | `EAGAIN` hoặc `EWOULDBLOCK` | Chờ sự kiện sẵn sàng rồi thử lại |
| Hết thời gian chờ | `ETIMEDOUT` hoặc timeout do lớp ứng dụng quản lý | Quyết định hủy, thử lại có giới hạn hoặc báo lỗi |

Với `read()` và `write()`, một lời gọi thành công có thể xử lý ít byte hơn số byte được yêu cầu. Chương trình phải theo dõi số byte đã đọc hoặc ghi và tiếp tục phần còn lại khi phù hợp. Khi gặp `EINTR`, có thể thử lại thao tác đọc/ghi; với I/O không chặn, `EAGAIN` yêu cầu chờ sự kiện thay vì lặp bận liên tục.

Không nên áp dụng cùng một vòng lặp thử lại cho mọi lỗi. `ECONNRESET` thường yêu cầu kết thúc phiên giao tiếp. `EPIPE` cho biết đầu nhận không còn khả dụng. Một timeout có thể cho phép thử lại, nhưng chỉ khi giao thức ứng dụng xác định việc gửi lại là an toàn. Nếu yêu cầu đã được xử lý ở phía đối tác nhưng phản hồi bị mất, gửi lại một lệnh không có tính lặp an toàn có thể khiến thao tác xảy ra hai lần.

Lỗi ở tầng truyền tải cũng khác lỗi ở tầng ứng dụng. Socket TCP có thể truyền byte thành công trong khi dịch vụ phía đối tác trả về thông báo “không đủ quyền” hoặc “dữ liệu không hợp lệ”. Ngược lại, việc `send()` thành công chỉ cho biết dữ liệu đã được chấp nhận vào đường truyền cục bộ; nó không chứng minh tiến trình đích đã đọc, xác thực hoặc lưu dữ liệu. Với thao tác quan trọng, giao thức cần phản hồi xác nhận ở tầng ứng dụng.

## 4. Thiết kế trình tự kết thúc an toàn

Một trình tự kết thúc thường có các bước sau:

1. **Ngừng nhận công việc mới.** Đánh dấu phiên đang đóng để luồng khác không tiếp tục đưa yêu cầu mới vào kênh.
2. **Hoàn tất hoặc hủy công việc đang chờ.** Chọn rõ yêu cầu nào được phép hoàn tất, yêu cầu nào cần hủy và cách thông báo kết quả cho bên gọi.
3. **Gửi tín hiệu kết thúc theo giao thức.** Nếu giao thức cần thông điệp `CLOSE`, `FINISH` hoặc phản hồi xác nhận, hãy trao đổi thông điệp đó trước khi đóng điểm cuối.
4. **Đóng chiều gửi hoặc điểm cuối.** Dùng `shutdown()` khi cần kết thúc một chiều TCP; dùng `close()` hoặc API tương ứng để giải phóng tham chiếu cục bộ.
5. **Giải phóng tài nguyên phụ.** Bỏ ánh xạ bộ nhớ, đóng hàng đợi, giải phóng khóa và thu hồi các đối tượng mà tiến trình sở hữu.
6. **Ghi nhận kết quả.** Lưu trạng thái kết thúc và nguyên nhân lỗi đủ để chẩn đoán, nhưng tránh ghi dữ liệu nhạy cảm của thông điệp.

Thứ tự cụ thể phụ thuộc giao thức. Ví dụ, một máy chủ có thể cần gửi phản hồi cuối cùng trước khi gọi `shutdown(SHUT_WR)`. Một tiến trình dùng shared memory có thể cần báo cho các tiến trình còn lại rằng vùng nhớ sắp bị ngừng sử dụng, đợi họ xác nhận, rồi mới gỡ tên đối tượng.

Đối với thao tác hủy, cần đánh thức các luồng đang chờ I/O hoặc semaphore. Nếu một luồng bị chặn vô thời hạn trong `read()` mà không có cơ chế hủy hoặc timeout, tiến trình có thể không bao giờ hoàn tất dọn dẹp. Có thể dùng descriptor điều khiển, tín hiệu đánh thức, timeout hoặc cơ chế hủy phù hợp với nền tảng.

## 5. Ví dụ: đóng đúng hai đầu của pipe sau `fork()`

Ví dụ sau tạo pipe một chiều. Tiến trình con chỉ ghi, tiến trình cha chỉ đọc. Mỗi tiến trình đóng đầu mà nó không sử dụng; khi con đóng đầu ghi, cha nhận EOF sau khi đọc hết thông điệp.

```c
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int p[2];
    if (pipe(p) == -1) {
        perror("pipe");
        return 1;
    }

    pid_t pid = fork();
    if (pid == -1) {
        perror("fork");
        close(p[0]);
        close(p[1]);
        return 1;
    }

    if (pid == 0) {
        close(p[0]);                 /* Con không đọc. */
        const char message[] = "Xin chao tu tien trinh con\n";
        size_t sent = 0;
        const size_t length = sizeof(message) - 1;

        while (sent < length) {
            ssize_t n = write(p[1], message + sent, length - sent);
            if (n > 0) {
                sent += (size_t)n;
            } else if (n == -1 && errno == EINTR) {
                continue;
            } else {
                close(p[1]);
                _exit(1);
            }
        }

        close(p[1]);                 /* Báo kết thúc luồng byte. */
        _exit(0);
    }

    close(p[1]);                     /* Cha không ghi. */
    char buffer[128];
    for (;;) {
        ssize_t n = read(p[0], buffer, sizeof(buffer));
        if (n > 0) {
            if (fwrite(buffer, 1, (size_t)n, stdout) != (size_t)n) {
                perror("fwrite");
                break;
            }
        } else if (n == 0) {
            break;                   /* EOF: mọi đầu ghi đã đóng. */
        } else if (errno == EINTR) {
            continue;
        } else {
            perror("read");
            break;
        }
    }

    close(p[0]);
    int status;
    while (waitpid(pid, &status, 0) == -1) {
        if (errno != EINTR) {
            perror("waitpid");
            return 1;
        }
    }

    return WIFEXITED(status) && WEXITSTATUS(status) == 0 ? 0 : 1;
}
```

Nếu tiến trình cha quên `close(p[1])`, nó vẫn giữ một tham chiếu tới đầu ghi. Khi con kết thúc, cha có thể tiếp tục chờ dữ liệu vì điều kiện EOF chưa xảy ra. Nếu tiến trình con quên đóng đầu ghi, vấn đề tương tự xuất hiện. Ví dụ cũng xử lý `EINTR` khi đọc/ghi và gọi `waitpid()` để thu nhận trạng thái kết thúc của tiến trình con.

Trong chương trình thực tế, cần quyết định cách xử lý `SIGPIPE`, kiểm tra lỗi khi đóng tài nguyên quan trọng và bảo đảm mọi nhánh lỗi đều đi qua đường dọn dẹp thích hợp. Không nên lặp lại `close()` một cách mù quáng khi gặp `EINTR`: ngữ nghĩa của trường hợp này khác nhau giữa các hệ điều hành, và trên Linux descriptor có thể đã được giải phóng trước khi lỗi được báo.

## 6. Quản lý quyền sở hữu và dọn dẹp tài nguyên

Lỗi dọn dẹp thường bắt nguồn từ việc không xác định rõ ai sở hữu tài nguyên. Với mỗi descriptor, handle hoặc đối tượng IPC, thiết kế nên trả lời được ba câu hỏi: tiến trình nào tạo nó, tiến trình nào được phép đóng hoặc xóa nó, và điều kiện nào cho biết mọi bên dùng chung đã kết thúc.

Một số nguyên tắc hữu ích:

- **Đóng đúng số lần.** Mỗi tiến trình đóng các descriptor mà nó sở hữu; tránh đóng hai lần hoặc tiếp tục dùng descriptor sau khi đã đóng.
- **Đóng đầu không dùng ngay.** Đặc biệt quan trọng với pipe và socket được kế thừa qua `fork()`.
- **Phân biệt đóng và xóa.** `mq_close()` không tương đương `mq_unlink()`; `munmap()` không tương đương `shm_unlink()`; `sem_close()` không tương đương `sem_unlink()`.
- **Chỉ chủ sở hữu điều phối việc xóa đối tượng dùng chung.** Nếu một tiến trình tùy tiện xóa hàng đợi hoặc shared memory mà tiến trình khác vẫn cần dùng, các thao tác đang chạy có thể thất bại.
- **Dọn dẹp cả đường lỗi.** Nếu bước khởi tạo thứ ba thất bại sau khi đã tạo hai tài nguyên, chương trình phải giải phóng hai tài nguyên đã tạo.
- **Thiết kế cho tiến trình bị dừng đột ngột.** Cần quy ước tên tài nguyên, quyền sở hữu và cách phát hiện tài nguyên mồ côi sau sự cố.

Trong C++, RAII có thể gắn việc đóng descriptor hoặc handle vào vòng đời của đối tượng. Trong C, có thể dùng một nhãn cleanup chung hoặc các hàm giải phóng có thể gọi an toàn khi một số tài nguyên chưa được khởi tạo. Trong mọi ngôn ngữ, cấu trúc `finally`, `defer` hoặc cơ chế quản lý tài nguyên tương đương giúp giảm nguy cơ bỏ sót đường dọn dẹp.

Đối với hàng đợi và bộ nhớ chia sẻ có tên, việc gỡ tên cần được phối hợp với vòng đời của các tiến trình tham gia. Trên POSIX, `mq_unlink()` hoặc `shm_unlink()` loại bỏ tên khỏi không gian tên; các tham chiếu đã mở có thể tiếp tục tồn tại cho tới khi được đóng hoặc bỏ ánh xạ. Với System V IPC, thao tác `IPC_RMID` có ngữ nghĩa xóa riêng của hệ thống và có thể làm các thao tác đang chờ nhận lỗi. Hãy kiểm tra quy tắc của API cụ thể trước khi chọn thời điểm xóa.

Trên Windows, ứng dụng làm việc với named pipe thường gọi `DisconnectNamedPipe()` để ngắt phiên phía máy chủ và `CloseHandle()` để giải phóng handle. Thao tác đọc ở phía khách có thể nhận `ERROR_BROKEN_PIPE` khi máy chủ đóng pipe. Nếu có I/O bất đồng bộ đang chờ, ứng dụng cần phối hợp hủy thao tác, chẳng hạn bằng `CancelIoEx()`, trước khi hoàn tất giải phóng handle.

## 7. Quan sát và chẩn đoán lỗi kết thúc

Khi một tiến trình bị treo lúc đóng IPC, hãy kiểm tra trạng thái của cả hai phía và các tham chiếu còn mở. Một số công cụ trên Linux hữu ích gồm:

- `strace -f -e trace=read,write,close,shutdown <chuong-trinh>` để xem trình tự gọi hệ thống và giá trị trả về.
- `ls -l /proc/<pid>/fd` để kiểm tra descriptor mà một tiến trình đang giữ.
- `ss -tanp` để quan sát socket TCP và trạng thái kết nối.
- `ipcs -m`, `ipcs -q`, `ipcs -s` để xem shared memory, message queue và semaphore thuộc System V.

Hãy tìm các dấu hiệu như một đầu pipe vẫn còn mở, thao tác đọc chờ vô hạn, lỗi `EPIPE` hoặc `ECONNRESET`, đối tượng IPC còn sót sau khi ứng dụng kết thúc, hay hai tiến trình cùng chờ nhau giải phóng tài nguyên. Log nên ghi loại kênh, định danh phiên, tiến trình liên quan, trạng thái kết thúc và mã lỗi; không ghi nội dung thông điệp nhạy cảm.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Giữ lại đầu ghi pipe không dùng | Bên đọc không nhận EOF | Đóng đầu không dùng ở cả cha và con |
| Xem `read() == 0` là lỗi | Báo lỗi giả hoặc lặp đọc vô hạn | Xem đây là EOF theo chiều đọc |
| Cho rằng `close()` đồng nghĩa đối tác đã xử lý dữ liệu | Mất xác nhận ở tầng ứng dụng | Dùng thông điệp phản hồi/ACK khi cần bảo đảm xử lý |
| Bỏ qua `SIGPIPE` hoặc `EPIPE` | Tiến trình bị kết thúc hoặc ghi thất bại không được xử lý | Chọn chính sách tín hiệu và xử lý lỗi ghi |
| Thử lại mọi lỗi vô hạn | Lặp bận hoặc gửi trùng yêu cầu | Phân loại lỗi, đặt giới hạn thử lại và dùng mã yêu cầu/idempotency khi cần |
| Chỉ gọi `munmap()` nhưng quên gỡ tên shared memory | Tên đối tượng còn tồn tại ngoài dự kiến | Phối hợp `munmap()`, `close()` và `shm_unlink()` theo quyền sở hữu |
| Xóa hàng đợi khi tiến trình khác còn phụ thuộc | Các bên đang giao tiếp nhận lỗi bất ngờ | Đồng bộ việc kết thúc trước khi xóa đối tượng |

Khi thiết kế IPC, hãy xác định rõ ai đóng từng đầu kênh, dấu hiệu nào báo đối tác kết thúc, lỗi nào có thể thử lại, và ai chịu trách nhiệm xóa tài nguyên dùng chung. Một giao thức đóng được định nghĩa rõ giúp tiến trình kết thúc có trật tự, tránh chờ vô hạn, tránh rò rỉ tài nguyên và giữ cho lỗi ở một phía không biến thành lỗi khó chẩn đoán ở toàn hệ thống.
