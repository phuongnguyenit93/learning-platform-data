# Tạo tiến trình: fork, exec và mô hình tạo mới trên các hệ điều hành

Một chương trình đang chạy có thể cần khởi động chương trình khác để thực hiện công việc riêng: shell chạy lệnh người dùng nhập, máy chủ gọi công cụ chuyển đổi ảnh, trình biên dịch khởi chạy linker, hoặc dịch vụ cha tạo worker để xử lý yêu cầu. Hệ điều hành cung cấp các cơ chế để tạo tiến trình, thiết lập trạng thái ban đầu, nạp mã chương trình và quản lý vòng đời của tiến trình mới.

Trên các hệ điều hành Unix-like, mô hình kinh điển tách hai thao tác: **`fork()` tạo tiến trình con từ tiến trình hiện tại**, còn **`exec()` thay ảnh chương trình đang chạy bằng một chương trình khác**. Trên Windows, ứng dụng thường dùng **`CreateProcess()`** để tạo một tiến trình mới và nạp ảnh thực thi trong cùng quy trình API. Hai mô hình đạt mục tiêu tương tự nhưng có cách kế thừa bộ nhớ, xử lý handle, truyền tham số và quản lý tiến trình khác nhau.

Hiểu các cơ chế này giúp giải thích cách shell thực thi lệnh, cách máy chủ tạo worker, cách chương trình truyền dữ liệu cho tiến trình con, vì sao cần `wait()`/`waitpid()`, và những lỗi như zombie, rò rỉ handle, fork trong chương trình đa luồng hoặc tạo tiến trình quá mức.

## 1. Chương trình, ảnh chương trình và tiến trình

**Chương trình** (*program*) là tập hợp mã và dữ liệu được lưu trên thiết bị lưu trữ, ví dụ tệp thực thi. **Tiến trình** (*process*) là một thực thể đang chạy chương trình, có không gian địa chỉ, trạng thái CPU, tài nguyên và luồng thực thi riêng.

Một tệp thực thi có thể được chạy nhiều lần để tạo nhiều tiến trình. Các tiến trình đó có thể dùng cùng một mã chương trình trên đĩa nhưng có trạng thái bộ nhớ và luồng thực thi độc lập.

Một tiến trình thường có:

- Không gian địa chỉ ảo, gồm các vùng mã, dữ liệu, heap, stack và vùng ánh xạ.
- Trạng thái thanh ghi và bộ đếm chương trình được lưu khi tiến trình không chạy.
- Một hoặc nhiều luồng thực thi.
- Các định danh như PID và thông tin quan hệ cha–con.
- Các tài nguyên như file descriptor hoặc handle, socket, vùng nhớ ánh xạ và bộ định thời.
- Thông tin bảo mật như danh tính người dùng, quyền truy cập và token.

**Ảnh chương trình** (*process image*) là cách gọi khái quát cho mã, dữ liệu và cấu trúc bộ nhớ được nạp để tiến trình thực thi. Khi một tiến trình gọi `exec()` thành công trên Unix-like, ảnh chương trình cũ được thay bằng ảnh mới, trong khi định danh tiến trình vẫn được giữ.

### PID và quan hệ cha–con

Mỗi tiến trình đang tồn tại có một định danh tiến trình (PID) trong phạm vi hệ điều hành hoặc namespace tương ứng. Tiến trình tạo ra tiến trình khác được gọi là **tiến trình cha** (*parent process*); tiến trình được tạo là **tiến trình con** (*child process*).

Quan hệ cha–con giúp hệ điều hành và ứng dụng quản lý vòng đời, thu nhận trạng thái kết thúc và tổ chức cây tiến trình. Trên Unix-like, tiến trình có thể truy vấn PID của mình bằng `getpid()` và PID cha bằng `getppid()`.

### Tạo tiến trình không đồng nghĩa tạo luồng

Tiến trình thường có không gian địa chỉ riêng, còn các luồng trong cùng tiến trình chia sẻ phần lớn không gian địa chỉ và tài nguyên tiến trình. Tạo tiến trình mới thường có chi phí và mức cách ly lớn hơn tạo luồng, nhưng tiến trình cung cấp ranh giới bảo vệ bộ nhớ và tài nguyên rõ ràng hơn.

| Đặc điểm | Tiến trình | Luồng trong cùng tiến trình |
|---|---|---|
| Không gian địa chỉ | Thường riêng biệt. | Chia sẻ không gian địa chỉ của tiến trình. |
| Heap và dữ liệu toàn cục | Riêng theo tiến trình. | Chia sẻ giữa các luồng. |
| Stack | Mỗi luồng có stack riêng trong không gian tiến trình. | Mỗi luồng có stack riêng. |
| Cách ly lỗi bộ nhớ | Lỗi thường bị giới hạn tốt hơn trong tiến trình. | Lỗi có thể ảnh hưởng toàn bộ tiến trình. |
| Giao tiếp | IPC, pipe, socket, shared memory, message queue. | Biến dùng chung và cơ chế đồng bộ. |
| Tạo mới | Qua API tạo tiến trình của hệ điều hành. | Qua API luồng và bộ lập lịch. |

## 2. Mô hình tạo tiến trình trên Unix-like

Trong mô hình Unix truyền thống, tiến trình cha gọi `fork()` để tạo con. Sau đó, tiến trình con thường gọi một biến thể `exec()` để nạp chương trình cần chạy. Tiến trình cha có thể tiếp tục công việc khác hoặc chờ con kết thúc bằng `wait()`/`waitpid()`.

~~~mermaid
flowchart TD
    A["Tiến trình cha đang chạy"] --> B["fork()"]
    B --> C["Tiến trình cha tiếp tục"]
    B --> D["Tiến trình con được tạo"]
    D --> E["Thiết lập môi trường / file descriptor"]
    E --> F["exec(): nạp ảnh chương trình mới"]
    F --> G["Chương trình mới chạy trong tiến trình con"]
    G --> H["Tiến trình con kết thúc"]
    C --> I["wait() / waitpid()"]
    H --> I
    I --> J["Cha thu nhận trạng thái kết thúc"]
~~~

Điểm cần nhớ là `fork()` và `exec()` là hai thao tác riêng. `fork()` tạo một tiến trình mới dựa trên tiến trình gọi. `exec()` không tạo thêm tiến trình; nó thay chương trình đang chạy trong tiến trình hiện tại.

### fork() hoạt động thế nào?

Khi gọi `fork()`, hệ điều hành tạo một tiến trình con có trạng thái ban đầu gần như bản sao logic của tiến trình cha. Sau khi lời gọi thành công, cả cha và con đều tiếp tục thực thi từ vị trí ngay sau lời gọi `fork()`.

Giá trị trả về giúp hai nhánh phân biệt nhau:

- Trong tiến trình cha, `fork()` trả về PID của tiến trình con.
- Trong tiến trình con, `fork()` trả về `0`.
- Nếu tạo con thất bại, tiến trình cha nhận `-1` và biến `errno` cho biết nguyên nhân.

Ví dụ:

~~~c
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        printf("Child: pid=%ld, ppid=%ld\n",
               (long)getpid(), (long)getppid());
    } else {
        printf("Parent: pid=%ld, child=%ld\n",
               (long)getpid(), (long)pid);
    }

    return 0;
}
~~~

Thứ tự hai dòng đầu ra không được bảo đảm. Sau `fork()`, cha và con có thể được bộ lập lịch chạy theo thứ tự khác nhau. Nếu cần thứ tự cụ thể, chương trình phải dùng cơ chế đồng bộ hoặc giao tiếp giữa hai tiến trình.

### Hai luồng thực thi sau fork()

Sau khi tạo con, cha và con có luồng thực thi độc lập. Nếu cả hai cùng chạy đến cuối hàm `main`, cả hai đều có thể kết thúc tiến trình của mình. Nếu con gọi `exec()` thành công, luồng thực thi trong con chuyển sang chương trình mới; mã cũ sau lời gọi `exec()` không được chạy.

Việc cả cha và con cùng tiếp tục sau `fork()` giải thích một lỗi thường gặp: nếu chương trình không phân nhánh dựa trên giá trị trả về, một đoạn mã phía sau có thể chạy hai lần.

## 3. Copy-on-write: vì sao fork() không sao chép toàn bộ RAM ngay lập tức?

Về mặt mô hình, tiến trình con bắt đầu với nội dung bộ nhớ giống tiến trình cha. Nếu hệ điều hành sao chép toàn bộ các trang RAM ngay khi `fork()` được gọi, thao tác này có thể rất tốn kém, nhất là khi tiến trình có không gian địa chỉ lớn và con sẽ nhanh chóng gọi `exec()`.

Các hệ điều hành Unix-like hiện đại thường dùng **copy-on-write (COW)**:

1. Cha và con ban đầu cùng ánh xạ đến các trang vật lý chứa nội dung giống nhau.
2. Các ánh xạ được thiết lập để ghi sẽ kích hoạt xử lý đặc biệt khi có tiến trình muốn sửa trang dùng chung.
3. Khi cha hoặc con ghi vào một trang COW, hệ điều hành cấp một trang vật lý riêng và sao chép nội dung cần thiết.
4. Tiến trình ghi tiếp tục trên bản riêng; tiến trình còn lại vẫn thấy nội dung của nó.

~~~mermaid
flowchart TD
    A["Sau fork: cha và con cùng ánh xạ trang P"] --> B{"Có tiến trình ghi vào P?"}
    B -->|Không| C["Tiếp tục dùng chung trang P"]
    B -->|Có| D["Page fault COW"]
    D --> E["Cấp trang P' và sao chép nội dung"]
    E --> F["Tiến trình ghi dùng P'"]
    E --> G["Tiến trình còn lại tiếp tục dùng P"]
~~~

Copy-on-write giúp giảm chi phí nếu con chỉ đọc dữ liệu hoặc nhanh chóng gọi `exec()`. Tuy nhiên, `fork()` vẫn có chi phí tạo cấu trúc quản lý bộ nhớ, sao chép bảng trang hoặc metadata, thiết lập trạng thái tiến trình và xử lý các tài nguyên kế thừa. Không nên hiểu COW là tạo tiến trình hoàn toàn miễn phí.

### Ví dụ về bộ nhớ sau fork()

~~~c
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int value = 10;
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        value = 99;
        printf("Child value = %d\n", value);
        fflush(stdout);
        _exit(0);
    }

    waitpid(pid, NULL, 0);
    printf("Parent value = %d\n", value);
    return 0;
}
~~~

Kết quả của con là `99`, còn cha vẫn thấy `10`. Hai tiến trình có trạng thái bộ nhớ riêng sau khi sửa. Trong ví dụ, `waitpid()` giúp cha chờ con trước khi in kết quả; việc chờ không phải điều kiện để bộ nhớ được tách biệt.

## 4. Những gì tiến trình con kế thừa sau fork()

Con kế thừa nhiều thuộc tính của cha để có thể tiếp tục công việc hoặc chuẩn bị môi trường cho chương trình mới. Tuy nhiên, không phải mọi thuộc tính đều được sao chép nguyên trạng; một số được đặt lại hoặc có quy tắc riêng theo POSIX và hệ điều hành.

### Không gian địa chỉ

Con có không gian địa chỉ logic ban đầu giống cha, nhưng hai tiến trình có không gian địa chỉ độc lập. Thay đổi biến thông thường trong con không làm thay đổi biến tương ứng trong cha. COW là tối ưu triển khai để trì hoãn việc sao chép trang vật lý, không biến bộ nhớ riêng thành bộ nhớ dùng chung.

Nếu cần chia sẻ thay đổi sau `fork()`, chương trình phải dùng shared memory, memory mapping có chế độ chia sẻ, pipe, socket hoặc IPC phù hợp.

### File descriptor và open file description

Trên POSIX, các file descriptor đang mở của cha được kế thừa trong con. Descriptor tương ứng của cha và con thường tham chiếu đến cùng **open file description** trong kernel. Vì vậy, một số trạng thái như vị trí đọc/ghi hiện tại (*file offset*) và các file status flags được chia sẻ.

Điều này có nghĩa nếu cha đọc một phần tệp rồi con tiếp tục đọc qua descriptor kế thừa, vị trí đọc của hai bên có thể ảnh hưởng lẫn nhau. Nếu cần vị trí độc lập, có thể mở tệp riêng hoặc dùng thao tác định vị/đọc phù hợp.

Một descriptor có cờ `FD_CLOEXEC` sẽ được đóng khi một thao tác `exec()` thành công. Cờ này rất quan trọng để tránh vô tình để lộ tệp, socket hoặc pipe cho chương trình mới.

### Các thuộc tính thường được kế thừa

Tùy chuẩn và hệ điều hành, những thuộc tính thường được kế thừa hoặc giữ tương ứng gồm:

- Thư mục làm việc hiện tại.
- Môi trường biến của tiến trình.
- Umask và giới hạn tài nguyên.
- Danh tính người dùng/nhóm và nhiều thuộc tính bảo mật.
- Nhóm tiến trình và phiên.
- Các file descriptor đang mở, trừ các ngoại lệ hoặc cờ đóng khi exec.
- Một số thiết lập tín hiệu và trạng thái lập lịch theo quy tắc riêng.

POSIX quy định một số trạng thái khác biệt sau `fork()`: tập tín hiệu đang chờ của con ban đầu rỗng; bộ đếm CPU của tiến trình con bắt đầu theo quy tắc mới; các bộ định thời theo tiến trình không được kế thừa như một bản sao đang chạy. Cần tra tài liệu API của nền tảng khi chương trình phụ thuộc chi tiết.

## 5. fork() trong chương trình đa luồng

`fork()` đặc biệt nhạy cảm trong tiến trình có nhiều luồng. Theo mô hình POSIX, sau `fork()` trong tiến trình đa luồng, **chỉ luồng đã gọi `fork()` tồn tại trong tiến trình con**. Các luồng khác không được nhân bản thành luồng con.

Vấn đề là những luồng đã biến mất có thể đang giữ mutex của thư viện hoặc trạng thái nội bộ. Bản sao tiến trình con vẫn chứa trạng thái bộ nhớ ghi nhận các khóa đó đang bị giữ, nhưng luồng sở hữu khóa không còn tồn tại để mở khóa. Nếu con gọi hàm thư viện không an toàn trong trạng thái này, nó có thể deadlock.

POSIX vì thế giới hạn các thao tác an toàn trong child sau `fork()` của một tiến trình đa luồng: trước khi gọi một hàm `exec()` thành công, child chỉ nên gọi các hàm **async-signal-safe**. Nếu `exec()` thất bại, child nên kết thúc bằng `_exit()` thay vì chạy tiếp mã ứng dụng phức tạp.

### Quy tắc thực hành

- Tránh gọi `fork()` tùy tiện sau khi chương trình đã khởi tạo nhiều thư viện đa luồng.
- Nếu cần tạo tiến trình từ ứng dụng đa luồng, cân nhắc `posix_spawn()`/`posix_spawnp()` hoặc API tạo tiến trình phù hợp của nền tảng.
- Nếu dùng `fork()`, chuẩn bị trạng thái trước khi fork và giữ đoạn mã child trước `exec()` thật ngắn.
- Không gọi `exit()` trong nhánh child khi cần kết thúc ngay sau lỗi `exec()`; `_exit()` tránh chạy lại handler `atexit` và flush các buffer stdio bị sao chép.
- Tuân thủ hướng dẫn của thư viện về `pthread_atfork()` nếu thư viện cung cấp handler trước/sau fork. Handler không loại bỏ mọi rủi ro của fork trong ứng dụng phức tạp.

## 6. exec() thay ảnh chương trình như thế nào?

Nhóm hàm `exec` thay ảnh chương trình hiện tại bằng ảnh của chương trình mới. Tiến trình không đổi PID; nó tiếp tục tồn tại dưới cùng định danh nhưng chạy mã, dữ liệu và stack mới.

Khi `exec()` thành công:

- Mã, dữ liệu, heap, stack và các ánh xạ chương trình cũ được thay bằng ảnh chương trình mới.
- Bộ nạp của hệ điều hành đọc định dạng thực thi, ánh xạ các vùng cần thiết và chuẩn bị điểm bắt đầu.
- Các đối số dòng lệnh được cung cấp cho chương trình mới qua `argv`.
- Môi trường được cung cấp qua `envp` hoặc được kế thừa tùy biến thể hàm.
- Các file descriptor không có cờ close-on-exec vẫn mở theo quy tắc của nền tảng.
- Các signal handler đã cài đặt cho tín hiệu bắt được được đặt lại theo quy tắc exec; mặt nạ tín hiệu được giữ, còn tín hiệu bị bỏ qua thường tiếp tục ở trạng thái bỏ qua.
- Mã cũ sau lời gọi `exec()` không tiếp tục chạy.

Nếu `exec()` thất bại, hàm trả về `-1` và đặt `errno`; ảnh chương trình hiện tại vẫn còn. Vì vậy, mã gọi phải xử lý lỗi.

### Các biến thể exec

POSIX cung cấp các biến thể thường gặp:

| Hàm | Cách truyền đối số | Tìm chương trình qua PATH? | Môi trường |
|---|---|---|---|
| `execl()` | Danh sách đối số dạng tham số biến đổi. | Không. | Kế thừa `environ`. |
| `execv()` | Mảng `argv`. | Không. | Kế thừa `environ`. |
| `execle()` | Danh sách đối số và `envp`. | Không. | Dùng môi trường chỉ định. |
| `execve()` | Mảng `argv` và `envp`. | Không; nhận đường dẫn. | Dùng môi trường chỉ định. |
| `execlp()` | Danh sách đối số. | Có. | Kế thừa `environ`. |
| `execvp()` | Mảng `argv`. | Có. | Kế thừa `environ`. |

Chữ `l` gợi ý danh sách đối số (*list*), chữ `v` gợi ý vector/mảng (*vector*), chữ `p` gợi ý tìm theo `PATH`, và chữ `e` gợi ý truyền môi trường riêng (*environment*). Đây là cách ghi nhớ các hậu tố thường gặp.

### argv và envp

Chương trình mới nhận mảng đối số:

~~~c
int main(int argc, char *argv[])
~~~

`argc` là số đối số, còn `argv` chứa các chuỗi đối số. Theo quy ước, `argv[0]` thường là tên hoặc cách gọi chương trình, nhưng nội dung cụ thể do bên gọi cung cấp.

Môi trường là tập các chuỗi dạng `NAME=value`, ví dụ `PATH=/usr/bin:/bin`. Chương trình có thể đọc môi trường thông qua `getenv()` trong C hoặc các API tương ứng.

### Ví dụ fork() kết hợp exec()

~~~c
#include <errno.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        char *const args[] = {
            "ls",
            "-l",
            "/tmp",
            NULL
        };

        execvp(args[0], args);

        /* Chỉ chạy đến đây nếu execvp thất bại. */
        perror("execvp");
        _exit(127);
    }

    int status;
    pid_t result;
    do {
        result = waitpid(pid, &status, 0);
    } while (result < 0 && errno == EINTR);

    if (result < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("Child exited with code %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("Child terminated by signal %d\n", WTERMSIG(status));
    }

    return 0;
}
~~~

Ví dụ tập trung vào luồng điều khiển. Nếu tiến trình cha có nhiều luồng, cần tuân thủ giới hạn async-signal-safe ở child sau `fork()` và cân nhắc dùng `posix_spawn()`.

Ví dụ này giả định tiến trình cha chỉ có một luồng. `execvp()` thực hiện tìm kiếm theo PATH và `perror()` dùng thư viện stdio; không nên gọi chúng tùy tiện trong child của một tiến trình đa luồng sau `fork()`. Trong trường hợp đó, ưu tiên `posix_spawnp()`. Nếu bắt buộc dùng fork/exec, hãy chuẩn bị sẵn đối số và môi trường, dùng một lời gọi exec an toàn như `execve()` với đường dẫn xác định, và chỉ dùng các hàm async-signal-safe trước khi exec thành công; khi exec thất bại, kết thúc bằng `_exit()`.

## 7. Kết thúc tiến trình con và wait()/waitpid()

Khi tiến trình con kết thúc, hệ điều hành thu hồi phần lớn tài nguyên của nó. Tuy nhiên, trên Unix-like, một lượng thông tin tối thiểu về trạng thái kết thúc được giữ lại để tiến trình cha có thể thu nhận. Tiến trình đã kết thúc nhưng chưa được cha thu nhận trạng thái được gọi là **zombie**.

Zombie không còn chạy và không chiếm không gian địa chỉ hay CPU như một tiến trình hoạt động, nhưng vẫn giữ một mục trong bảng tiến trình để lưu PID và trạng thái kết thúc. Nếu cha gọi `wait()` hoặc `waitpid()` thành công, trạng thái được thu nhận và mục zombie được giải phóng.

### wait() và waitpid()

- `wait(&status)` chờ một tiến trình con bất kỳ kết thúc và thu nhận trạng thái.
- `waitpid(pid, &status, options)` cho phép chọn PID cụ thể hoặc nhóm tiến trình và dùng tùy chọn như `WNOHANG` để không chờ nếu chưa có con nào kết thúc.
- `WIFEXITED(status)` kiểm tra con kết thúc bình thường.
- `WEXITSTATUS(status)` lấy mã thoát nếu kết thúc bình thường.
- `WIFSIGNALED(status)` kiểm tra con kết thúc do tín hiệu.
- `WTERMSIG(status)` lấy tín hiệu đã kết thúc tiến trình.

Nếu cha không còn tồn tại, tiến trình con mồ côi (*orphan*) được hệ thống gán cho tiến trình nhận nuôi theo cơ chế của hệ điều hành. Trên nhiều Unix-like, tiến trình hệ thống như `init` hoặc một subreaper có thể nhận vai trò này.

### Zombie và orphan khác nhau

| Khái niệm | Ý nghĩa |
|---|---|
| Zombie | Con đã kết thúc nhưng trạng thái chưa được cha thu nhận. |
| Orphan | Cha kết thúc trước khi con kết thúc; con vẫn đang chạy và được gán cho tiến trình nhận nuôi. |

Để tránh tích lũy zombie, tiến trình cha phải thu nhận trạng thái các con. Nếu không cần xử lý mã thoát của từng con, vẫn cần thiết kế cơ chế reaping phù hợp, ví dụ vòng lặp `waitpid(-1, ..., WNOHANG)` trong handler/luồng quản lý thích hợp.

## 8. Pipe, chuyển hướng và vai trò của file descriptor

Mô hình `fork()` rồi `exec()` cho phép tiến trình cha thiết lập giao tiếp trước khi chạy chương trình con. Shell thường dùng pipe và chuyển hướng để kết nối đầu vào/đầu ra của lệnh.

### Chuyển hướng bằng dup2()

Giả sử cha muốn đầu ra chuẩn của con ghi vào tệp:

1. Cha mở tệp đầu ra để nhận file descriptor.
2. Cha gọi `fork()`.
3. Trong con, gọi `dup2()` để gắn descriptor của tệp vào `STDOUT_FILENO`.
4. Đóng các descriptor không còn cần.
5. Gọi `exec()` để chạy chương trình mới.
6. Chương trình mới ghi ra stdout; dữ liệu đi vào tệp.

### Kết nối hai tiến trình bằng pipe

~~~mermaid
flowchart LR
    A["Lệnh A"] -->|"stdout"| P["Pipe: buffer kernel"]
    P -->|"stdin"| B["Lệnh B"]
~~~

Shell có thể tạo pipe, fork hai tiến trình, dùng `dup2()` để nối stdout của tiến trình A vào đầu ghi và stdin của tiến trình B vào đầu đọc, rồi gọi `exec()` cho từng tiến trình. Sau đó shell đóng các đầu pipe mà nó không dùng và chờ các tiến trình theo chính sách của shell.

### Đóng descriptor không cần thiết

Nếu tiến trình cha giữ một đầu ghi của pipe mở, tiến trình đọc có thể không nhận EOF ngay cả khi tiến trình ghi đã kết thúc. Vì vậy, mọi tiến trình phải đóng các đầu pipe không sử dụng. Tương tự, descriptor không cần cho chương trình mới nên được đóng hoặc đặt close-on-exec để tránh rò rỉ tài nguyên.

Đây là ví dụ quan trọng cho thấy file descriptor kế thừa không chỉ là chi tiết nội bộ; nó tạo thành cơ chế truyền tài nguyên và kết nối giữa các tiến trình.

## 9. posix_spawn(): kết hợp tạo và chạy chương trình

`posix_spawn()` và `posix_spawnp()` cung cấp cách tạo tiến trình mới và thực thi chương trình trong một API. Chúng hữu ích khi ứng dụng cần thao tác kiểu fork/exec nhưng muốn tránh một số vấn đề của `fork()` trong tiến trình đa luồng.

API spawn hỗ trợ thuộc tính tiến trình và các file action, chẳng hạn đóng descriptor, mở tệp hoặc chuyển descriptor trước khi chương trình mới chạy. `posix_spawnp()` tìm chương trình theo `PATH` tương tự các biến thể `exec` có hậu tố `p`.

Một điểm khác trong cách xử lý lỗi: các hàm `posix_spawn()` thường trả về `0` khi thành công hoặc mã lỗi trực tiếp khi thất bại, thay vì quy tắc `-1` và `errno` như nhiều lời gọi hệ thống khác. Cần đọc đúng hợp đồng API.

Hệ điều hành và thư viện có thể triển khai spawn theo cách khác nhau. Có nền tảng tối ưu bằng primitive tạo tiến trình riêng; có nền tảng dùng cơ chế gần với fork/exec. Ứng dụng nên dựa vào hợp đồng POSIX thay vì giả định cách triển khai bên trong.

## 10. Mô hình tạo tiến trình trên Windows

Windows không cung cấp `fork()` theo mô hình POSIX thông thường. Ứng dụng Windows thường gọi **`CreateProcess()`** để tạo một tiến trình mới và nạp ảnh thực thi.

Hàm API phổ biến là `CreateProcessW()` (phiên bản Unicode). Lời gọi có thể chỉ định:

- Đường dẫn hoặc tên ứng dụng cần chạy.
- Dòng lệnh truyền cho chương trình mới.
- Thuộc tính bảo mật của tiến trình và luồng chính.
- Có cho phép kế thừa handle hay không.
- Cờ tạo tiến trình, môi trường và thư mục làm việc.
- Thông tin khởi tạo luồng và cửa sổ.

Khi thành công, `CreateProcessW()` trả về thông tin như process handle, thread handle, process ID và thread ID trong cấu trúc `PROCESS_INFORMATION`. Ứng dụng có thể chờ tiến trình bằng `WaitForSingleObject()` và lấy mã thoát bằng `GetExitCodeProcess()`. Các handle phải được đóng bằng `CloseHandle()` khi không còn dùng.

### Tiến trình và luồng chính

Windows tạo đối tượng tiến trình mới cùng một luồng chính ban đầu. Bộ nạp hệ thống ánh xạ ảnh thực thi, thiết lập không gian địa chỉ và chuẩn bị môi trường để luồng chính bắt đầu chạy. Tiến trình cha và con có không gian địa chỉ riêng; Windows không sao chép toàn bộ trạng thái bộ nhớ của cha như mô hình logic `fork()`.

### Kế thừa handle và môi trường

Handle không tự động được kế thừa trong mọi trường hợp. Ứng dụng cần bật cờ cho phép kế thừa và bảo đảm chỉ các handle được đánh dấu phù hợp được truyền sang con. Cách làm an toàn thường dùng danh sách handle được phép kế thừa tường minh, ví dụ qua `STARTUPINFOEX` và thuộc tính handle list.

Nếu tham số môi trường là `NULL`, tiến trình con thường nhận môi trường của cha. Ứng dụng cũng có thể truyền một khối môi trường riêng. Thư mục làm việc hiện tại có thể được chỉ định; nếu không, tiến trình con thường kế thừa thư mục làm việc của cha.

### Ví dụ khái niệm với CreateProcessW()

~~~c
#include <windows.h>
#include <stdio.h>

int main(void) {
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi = {0};
    si.cb = sizeof(si);

    wchar_t commandLine[] = L"notepad.exe";

    BOOL ok = CreateProcessW(
        NULL,           /* Dùng tên chương trình trong command line. */
        commandLine,    /* CreateProcessW có thể sửa chuỗi này. */
        NULL,
        NULL,
        FALSE,          /* Không kế thừa handle trong ví dụ này. */
        0,
        NULL,           /* Kế thừa môi trường. */
        NULL,           /* Kế thừa thư mục hiện tại. */
        &si,
        &pi
    );

    if (!ok) {
        fprintf(stderr, "CreateProcessW failed: %lu\n",
                (unsigned long)GetLastError());
        return 1;
    }

    DWORD waitResult = WaitForSingleObject(pi.hProcess, INFINITE);
    if (waitResult == WAIT_OBJECT_0) {
        DWORD exitCode = 0;
        if (GetExitCodeProcess(pi.hProcess, &exitCode)) {
            printf("Child exit code: %lu\n", (unsigned long)exitCode);
        }
    } else {
        fprintf(stderr, "WaitForSingleObject failed: %lu\n",
                (unsigned long)GetLastError());
    }

    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
~~~

Ví dụ minh họa cách gọi API và quản lý handle. Trong ứng dụng thật, nên chỉ định đường dẫn ứng dụng rõ ràng khi cần tránh nhầm lẫn tìm kiếm chương trình; xử lý dòng lệnh theo quy tắc quoting mà chương trình đích mong đợi; và kiểm soát việc kế thừa handle để tránh rò rỉ quyền truy cập.

## 11. So sánh POSIX fork/exec và Windows CreateProcess

| Tiêu chí | Unix-like: `fork()` + `exec()` | Windows: `CreateProcess()` |
|---|---|---|
| Tạo tiến trình | `fork()` tạo con dựa trên trạng thái cha. | `CreateProcess()` tạo tiến trình mới. |
| Nạp chương trình mới | Con gọi `exec()` để thay ảnh chương trình. | Bộ nạp nạp ảnh thực thi trong quy trình tạo tiến trình. |
| Bộ nhớ ban đầu | Con có trạng thái bộ nhớ logic giống cha; hệ thống thường dùng COW. | Không gian địa chỉ mới, không phải bản sao bộ nhớ cha theo mô hình fork. |
| Luồng ban đầu | Sau fork từ tiến trình đa luồng, chỉ luồng gọi fork tồn tại trong con theo POSIX. | Tiến trình mới có luồng chính ban đầu. |
| Đối số | Mảng `argv` theo quy tắc exec. | Dòng lệnh; cách phân tích thành đối số phụ thuộc runtime/chương trình. |
| Môi trường | Kế thừa `environ` hoặc truyền `envp`. | Kế thừa mặc định hoặc truyền khối môi trường riêng. |
| Tài nguyên mở | File descriptor được kế thừa; close-on-exec kiểm soát việc giữ qua exec. | Handle chỉ kế thừa khi được cho phép và đánh dấu phù hợp. |
| Chờ kết thúc | `wait()`/`waitpid()`. | `WaitForSingleObject()` và các API chờ. |
| Thu nhận mã thoát | Macro phân tích trạng thái từ `wait`/`waitpid`. | `GetExitCodeProcess()`. |

Không nên kết luận một mô hình luôn nhanh hơn mô hình kia. Chi phí thực tế phụ thuộc kích thước tiến trình cha, số lượng mapping và descriptor, cách hệ điều hành triển khai, loại ảnh chương trình, thư viện nạp động và công việc khởi tạo của chương trình mới.

## 12. Linux, macOS và các Unix-like khác

Linux, macOS, BSD và nhiều hệ Unix-like cung cấp mô hình POSIX `fork()`/`exec()` ở mức API, nhưng khác nhau về kernel, bộ nạp, thư viện C, chính sách bảo mật và chi tiết tối ưu.

- **Linux:** thư viện C cung cấp `fork()` theo giao diện POSIX; bên dưới kernel dùng cơ chế tạo task/process thuộc họ `clone` với các cờ phù hợp. Ứng dụng thông thường nên dùng API chuẩn thay vì tự gọi primitive nội bộ.
- **macOS:** hỗ trợ `fork()` và `exec()`, đồng thời cung cấp `posix_spawn()`. Ứng dụng đa luồng và ứng dụng có nhiều framework có thể gặp hạn chế nghiêm ngặt hơn sau fork; nên tuân thủ hướng dẫn của nền tảng và ưu tiên spawn khi phù hợp.
- **BSD và Unix-like khác:** cung cấp các API POSIX cốt lõi, nhưng có thể bổ sung primitive hoặc chính sách riêng.
- **Windows:** mô hình tạo tiến trình tập trung vào `CreateProcess()` cùng các API quản lý process/thread/handle.

Ở cấp ứng dụng đa nền tảng, thư viện runtime có thể cung cấp một giao diện chung như `spawn` hoặc `ProcessBuilder`. Lớp trừu tượng này chuyển yêu cầu sang API của hệ điều hành tương ứng và che đi một phần khác biệt.

## 13. Những lỗi và rủi ro thường gặp

### Không kiểm tra giá trị trả về của fork() hoặc exec()

Nếu `fork()` thất bại mà chương trình vẫn giả định có con, logic cha–con sẽ sai. Nếu `exec()` thất bại nhưng con tiếp tục chạy mã cũ, chương trình có thể thực hiện nhầm công việc hoặc tạo thêm tiến trình ngoài dự kiến.

Luôn kiểm tra lỗi và xác định hành động tiếp theo. Trong child sau lỗi exec, thường kết thúc bằng `_exit()` với mã lỗi thích hợp.

### Dùng exit() thay cho _exit() trong child

Sau fork, các buffer thư viện C có thể được sao chép cùng trạng thái bộ nhớ. Nếu cả cha và con cùng gọi `exit()`, buffer chưa flush có thể được ghi hai lần. `exit()` cũng chạy handler `atexit` và flush stdio.

Khi child cần kết thúc ngay sau lỗi exec, `_exit()` kết thúc tiến trình mà không chạy các handler và flush buffer của thư viện C. Nếu cần thông báo lỗi chi tiết cho cha, có thể dùng pipe riêng và giao thức báo lỗi được thiết kế an toàn.

### Rò rỉ file descriptor hoặc handle

Descriptor/handle không cần thiết được kế thừa có thể giữ tệp hoặc pipe mở lâu hơn dự kiến, ngăn EOF xuất hiện, làm rò rỉ tài nguyên hoặc để chương trình mới truy cập tài nguyên nhạy cảm. Dùng close-on-exec hoặc danh sách handle kế thừa tường minh.

### Tạo quá nhiều tiến trình

Mỗi tiến trình cần cấu trúc quản lý, không gian địa chỉ, tài nguyên và thời gian lập lịch. Tạo tiến trình quá thường xuyên có thể làm tăng overhead. Với công việc nhỏ, có thể dùng worker pool, thread pool, tác vụ bất đồng bộ hoặc một tiến trình dịch vụ lâu dài.

### Zombie do cha không thu nhận con

Tiến trình cha phải chờ hoặc thu nhận trạng thái con. Một dịch vụ tạo nhiều tiến trình con nhưng không gọi `wait()`/`waitpid()` có thể tích lũy zombie.

### Fork sau khi dùng thư viện đa luồng

Child chỉ còn một luồng nhưng có thể kế thừa mutex nội bộ do luồng đã biến mất giữ. Gọi hàm thư viện không an toàn trước exec có thể deadlock. Ưu tiên `posix_spawn()` khi phù hợp hoặc giới hạn thao tác child đúng quy tắc async-signal-safe.

### Đưa dữ liệu không đáng tin vào command line

Truyền dữ liệu người dùng vào shell command bằng cách nối chuỗi có thể tạo command injection. Khi có thể, gọi trực tiếp chương trình bằng đường dẫn và mảng đối số (`execve`/`execvp`) thay vì chạy shell với chuỗi ghép. Trên Windows, cũng cần kiểm soát command line và quy tắc phân tích đối số của chương trình đích.

### Không giới hạn tài nguyên

Ứng dụng có thể bị tấn công hoặc lỗi vận hành nếu cho phép tạo số tiến trình không giới hạn, truyền môi trường quá lớn hoặc giữ handle/tệp mở vô hạn. Cần giới hạn số worker, timeout, quyền truy cập và thời gian sống của tiến trình.

## 14. Ví dụ thực tế: shell thực thi lệnh

Khi người dùng nhập một lệnh đơn giản trong shell Unix-like, shell có thể thực hiện các bước khái quát:

1. Phân tích dòng lệnh thành tên chương trình, đối số, chuyển hướng và toán tử.
2. Nếu lệnh là built-in, shell có thể tự thực hiện trong tiến trình hiện tại.
3. Nếu cần chạy chương trình ngoài, shell thiết lập pipe hoặc file descriptor theo yêu cầu.
4. Shell gọi `fork()` hoặc cơ chế spawn thích hợp.
5. Trong child, shell áp dụng chuyển hướng, đóng descriptor không cần và gọi `exec()`.
6. Parent shell chờ child nếu lệnh chạy foreground; với lệnh background, shell có thể trả quyền điều khiển cho người dùng và thu nhận trạng thái con sau.
7. Khi child kết thúc, shell thu nhận trạng thái và cập nhật mã thoát hoặc trạng thái job.

Ví dụ lệnh:

~~~sh
grep "error" app.log | sort > errors.sorted.txt
~~~

Shell có thể tạo pipe giữa `grep` và `sort`, chuyển stdout của `grep` vào pipe, chuyển stdin của `sort` từ pipe, rồi chuyển stdout của `sort` vào tệp. Hai chương trình là hai tiến trình riêng; pipe cung cấp luồng dữ liệu giữa chúng.

## 15. Khi nào nên dùng tiến trình con, luồng hay spawn?

Việc lựa chọn phụ thuộc vào cách ly, khối lượng công việc, giao tiếp và chi phí tạo mới.

| Nhu cầu | Lựa chọn có thể phù hợp | Lý do |
|---|---|---|
| Chạy chương trình độc lập hoặc công cụ bên ngoài | Tiến trình con với exec/spawn | Có ảnh chương trình và không gian địa chỉ riêng. |
| Tạo worker ngắn hạn trong ứng dụng POSIX đơn luồng | `fork()` + `exec()` hoặc `posix_spawn()` | Mô hình rõ ràng để thiết lập descriptor và chạy chương trình khác. |
| Tạo tiến trình từ ứng dụng đa luồng | `posix_spawn()` hoặc API nền tảng | Tránh nhiều rủi ro của child sau fork trước exec. |
| Chia sẻ dữ liệu thường xuyên, công việc nhỏ | Luồng trong cùng tiến trình | Chia sẻ bộ nhớ trực tiếp, chi phí giao tiếp thấp hơn nhưng cần đồng bộ. |
| Cần cách ly lỗi hoặc quyền truy cập | Tiến trình riêng | Ranh giới địa chỉ và quyền có thể được cấu hình độc lập. |
| Tác vụ rất ngắn, tạo mới liên tục | Worker pool hoặc hàng đợi tác vụ | Tránh overhead tạo và hủy tiến trình cho từng tác vụ. |

Tạo tiến trình mới có thể tăng độ tin cậy và cách ly, nhưng giao tiếp IPC cần được thiết kế. Luồng giúp chia sẻ dữ liệu thuận tiện hơn nhưng lỗi bộ nhớ và race condition có thể ảnh hưởng toàn bộ tiến trình.

## 16. Quy trình kiểm tra khi chương trình con không chạy

Khi ứng dụng không khởi chạy được chương trình con, nên kiểm tra theo từng giai đoạn:

1. **Tạo tiến trình:** `fork()` hoặc `CreateProcess()` có thành công không? Ghi lại `errno` hoặc `GetLastError()` ngay sau lỗi.
2. **Đường dẫn chương trình:** tệp có tồn tại, đúng kiến trúc và có quyền thực thi không? PATH có được thiết lập đúng không?
3. **Đối số và môi trường:** `argv` có kết thúc bằng con trỏ NULL? Môi trường có biến cần thiết? Command line có được quoting đúng?
4. **Tài nguyên kế thừa:** descriptor/handle cần thiết có được giữ? Có descriptor nào vô tình giữ đầu pipe không?
5. **Quyền truy cập:** danh tính, token, quyền tệp và thư mục làm việc có cho phép chương trình chạy không?
6. **Nạp chương trình:** định dạng executable, kiến trúc, dynamic library và loader có hợp lệ không?
7. **Kết thúc và thu nhận:** cha có chờ đúng tiến trình và đọc đúng mã thoát không?

Phân biệt lỗi tạo tiến trình với lỗi nạp chương trình rất quan trọng. `fork()` có thể thành công nhưng `exec()` thất bại; `CreateProcess()` có thể thất bại trước khi trả về process handle; hoặc chương trình con có thể khởi chạy thành công rồi tự kết thúc với mã lỗi.

## 17. Tự kiểm tra mức độ hiểu

Hãy thử giải thích các tình huống sau:

1. Vì sao `fork()` trả về hai giá trị khác nhau trong cha và con?
2. Vì sao thay đổi biến thông thường trong child không làm thay đổi biến tương ứng trong parent?
3. Copy-on-write giúp giảm chi phí `fork()` như thế nào?
4. File descriptor của cha và con có thể chia sẻ trạng thái nào sau fork?
5. Vì sao `FD_CLOEXEC` hữu ích khi gọi `exec()`?
6. `exec()` thành công có tạo PID mới không? Vì sao?
7. Vì sao child của một tiến trình đa luồng chỉ có một luồng sau fork lại cần giới hạn hàm được gọi trước exec?
8. Zombie khác orphan ở điểm nào? Cha cần làm gì để thu nhận trạng thái con?
9. `posix_spawn()` giải quyết tình huống nào tốt hơn cách fork rồi thực hiện nhiều bước trong child?
10. So sánh cách Windows `CreateProcess()` tạo ảnh chương trình với mô hình POSIX fork/exec.
11. Vì sao shell cần đóng các đầu pipe không dùng sau khi tạo tiến trình?
12. Khi nào worker pool có thể phù hợp hơn việc tạo một tiến trình cho mỗi yêu cầu?

Nếu có thể mô tả đúng vòng đời tạo tiến trình, phân biệt tạo con với thay ảnh chương trình, giải thích trạng thái kế thừa và thu nhận mã kết thúc, bạn đã nắm được nền tảng để hiểu cách hệ điều hành khởi chạy và quản lý chương trình.

## Kết luận

Trên Unix-like, `fork()` tạo tiến trình con có trạng thái ban đầu gần như bản sao logic của cha, thường được tối ưu bằng copy-on-write. `exec()` thay ảnh chương trình trong tiến trình hiện tại; nếu thành công, PID được giữ và mã cũ không tiếp tục chạy. Cha thường dùng `wait()` hoặc `waitpid()` để thu nhận trạng thái kết thúc của con.

`fork()` cần được dùng cẩn trọng trong tiến trình đa luồng vì child chỉ giữ lại luồng gọi fork và có thể kế thừa trạng thái khóa của các luồng đã biến mất. `posix_spawn()` cung cấp cách tạo và chạy chương trình trong một API, phù hợp với nhiều trường hợp cần tạo tiến trình an toàn hơn. Trên Windows, `CreateProcess()` tạo tiến trình mới và nạp ảnh thực thi, đồng thời trả về handle để chờ và quản lý tiến trình.

Nắm được khác biệt giữa các mô hình, quy tắc kế thừa descriptor/handle, xử lý lỗi và thu nhận trạng thái giúp ứng dụng tạo tiến trình đúng đắn, tránh zombie, rò rỉ tài nguyên và lỗi đồng bộ.
