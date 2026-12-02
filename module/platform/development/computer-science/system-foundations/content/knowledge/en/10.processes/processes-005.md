# Tiến trình cha, tiến trình con, mã thoát và thu hồi trạng thái

Trong module **Computer Science System Foundations**, tiến trình là một đơn vị thực thi được hệ điều hành quản lý. Khi một tiến trình tạo tiến trình khác, hệ điều hành hình thành quan hệ **cha – con** (*parent – child*). Quan hệ này giúp chương trình tổ chức công việc, khởi chạy lệnh bên ngoài và thu nhận kết quả từ các tiến trình con.

Khi tiến trình con kết thúc, kernel giữ lại một phần thông tin kết thúc để tiến trình cha có thể thu nhận mã thoát và trạng thái. Nếu cha chưa thu nhận trạng thái này, tiến trình con đã kết thúc có thể tồn tại dưới dạng **zombie**. Nếu cha kết thúc trước con, tiến trình con đang chạy trở thành **orphan** và được gán cho một tiến trình nhận nuôi. Hiểu vòng đời này giúp tránh rò rỉ tiến trình, xử lý lỗi đúng cách và thiết kế chương trình tạo tiến trình đáng tin cậy.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích quan hệ cha – con và cách hệ điều hành biểu diễn cây tiến trình.
- Mô tả hành vi của `fork()` và giá trị trả về ở cha, con.
- Phân biệt `fork()` với `exec()` và giải thích cách chúng thường được kết hợp.
- Giải thích cách tiến trình kết thúc qua `exit()`, `_exit()` hoặc tín hiệu.
- Phân biệt mã thoát của chương trình với trạng thái chờ mà `wait()` trả về.
- Dùng `wait()`, `waitpid()` và các macro `WIF*` để thu nhận kết quả tiến trình con.
- Phân biệt zombie với orphan và mô tả cách kernel thu hồi trạng thái.
- Giải thích vai trò của PID 1 và tiến trình subreaper trong việc nhận nuôi tiến trình mồ côi.
- Nhận diện race condition và lỗi thường gặp khi quản lý nhiều tiến trình con.

## 1. Quan hệ cha – con trong hệ điều hành

Một tiến trình có thể tạo tiến trình mới để chia công việc, chạy chương trình khác hoặc thực hiện tác vụ độc lập. Tiến trình tạo ra tiến trình mới được gọi là **tiến trình cha** (*parent process*); tiến trình mới là **tiến trình con** (*child process*).

Trên hệ thống Unix-like, mỗi tiến trình thường có:

- **PID (Process ID):** định danh tiến trình trong phạm vi hệ thống hoặc PID namespace.
- **PPID (Parent Process ID):** PID của tiến trình cha hiện tại.
- Trạng thái thực thi, không gian địa chỉ, thông tin lập lịch và các tài nguyên được cấp.
- Quan hệ với tiến trình cha và các tiến trình con.

Các tiến trình có thể tạo thành một cây:

```mermaid
flowchart TD
    INIT[PID 1 / init] --> A[Tiến trình A]
    INIT --> B[Tiến trình B]
    A --> A1[Tiến trình A1]
    A --> A2[Tiến trình A2]
    A1 --> A11[Tiến trình A1.1]
```

Sơ đồ minh họa quan hệ tạo tiến trình. Cây có thể thay đổi khi tiến trình tạo thêm con, kết thúc hoặc được nhận nuôi bởi tiến trình khác.

### Cha và con có vòng đời độc lập

Sau khi tạo con, cha và con là hai tiến trình riêng biệt được scheduler lập lịch độc lập. Chúng có thể chạy xen kẽ hoặc trên các lõi CPU khác nhau. Hệ điều hành không bảo đảm cha luôn chạy trước con hoặc ngược lại.

Cha có thể:

- Tiếp tục công việc của mình trong khi con chạy.
- Chờ con kết thúc bằng `wait()` hoặc `waitpid()`.
- Theo dõi sự kiện kết thúc qua tín hiệu `SIGCHLD` rồi thu nhận trạng thái.
- Kết thúc trước con; khi đó con có thể được nhận nuôi.

Con có thể kết thúc trước hoặc sau cha. Trình tự thời gian này quyết định khi nào cần chờ và khi nào xuất hiện zombie hoặc orphan.

## 2. Tạo tiến trình con bằng `fork()`

Trên Unix-like, `fork()` tạo một tiến trình mới bằng cách nhân bản ngữ cảnh tiến trình gọi. Sau khi `fork()` thành công, cả cha và con tiếp tục thực thi từ vị trí ngay sau lời gọi `fork()`, nhưng nhận giá trị trả về khác nhau.

```c
pid_t pid = fork();

if (pid < 0) {
    // fork thất bại
} else if (pid == 0) {
    // đang chạy trong tiến trình con
} else {
    // đang chạy trong tiến trình cha; pid là PID của con
}
```

Giá trị trả về:

| Giá trị | Ý nghĩa |
|---|---|
| `-1` | Tạo tiến trình thất bại; không có tiến trình con mới được tạo bởi lời gọi đó |
| `0` | Nhánh đang chạy trong tiến trình con |
| Số dương | Nhánh đang chạy trong tiến trình cha; giá trị là PID của tiến trình con |

### Cha và con nhận bản sao trạng thái nào?

Ngay sau `fork()`, tiến trình con có không gian địa chỉ ban đầu giống tiến trình cha tại thời điểm tạo. Tuy nhiên, hai tiến trình có không gian địa chỉ logic riêng: thay đổi biến riêng trong con không tự động thay đổi biến tương ứng trong cha.

Hệ điều hành thường dùng **copy-on-write (COW)** để tránh sao chép ngay toàn bộ các trang bộ nhớ. Cha và con ban đầu có thể cùng tham chiếu các trang vật lý được đánh dấu chỉ đọc; khi một bên ghi vào trang, kernel tạo bản sao riêng cho bên đó. COW làm `fork()` hiệu quả hơn với tiến trình có không gian địa chỉ lớn, nhưng việc tạo tiến trình vẫn cần tài nguyên kernel và có thể thất bại nếu hệ thống thiếu tài nguyên hoặc chạm giới hạn.

Các file descriptor đang mở thường được kế thừa sang con. Ở mức POSIX, các descriptor tương ứng thường tham chiếu cùng **open file description**, vì vậy có thể chia sẻ offset tệp và một số trạng thái cờ của đối tượng mở. Đóng descriptor ở một tiến trình không tự động đóng descriptor tương ứng ở tiến trình kia.

### Thứ tự thực thi không được bảo đảm

Sau `fork()`, scheduler quyết định tiến trình nào được chạy trước. Ví dụ:

```c
#include <stdio.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();
    if (pid == 0) {
        printf("child\n");
    } else if (pid > 0) {
        printf("parent\n");
    }
    return 0;
}
```

Không thể dựa vào thứ tự `parent` rồi `child` hay ngược lại. Nếu chương trình cần thứ tự, nó phải dùng cơ chế đồng bộ như `waitpid()`, pipe, socket, semaphore hoặc một giao thức IPC khác.

Khi dùng stdio có buffer, cần chú ý rằng buffer tồn tại trong bộ nhớ tiến trình và được nhân bản cùng trạng thái user space khi `fork()`. Nếu trước `fork()` đã có dữ liệu trong buffer chưa flush, cả cha và con có thể flush bản sao đó, dẫn đến output bị lặp. Một chương trình dùng stdio có thể gọi `fflush(NULL)` trước `fork()` khi cần tránh tình huống này.

## 3. `exec()` thay chương trình đang chạy

`fork()` tạo tiến trình mới; họ hàm `exec()` nạp một chương trình khác vào tiến trình hiện tại. Các hàm như `execl()`, `execv()`, `execlp()` và `execvp()` là các biến thể của giao diện exec.

Khi `exec()` thành công:

- Mã chương trình, dữ liệu, heap và stack của tiến trình hiện tại được thay bằng ảnh chương trình mới.
- Tiến trình giữ nguyên PID; `exec()` không tạo một tiến trình mới.
- Quan hệ cha – con của tiến trình không đổi.
- Các file descriptor thường vẫn mở, trừ những descriptor được đánh dấu close-on-exec (`FD_CLOEXEC`).
- Hàm `exec()` không quay về điểm gọi nếu thành công; nó chỉ trả về khi có lỗi.

Mẫu thường gặp là cha gọi `fork()`, con gọi `exec()` để chạy chương trình mới, còn cha gọi `waitpid()` để thu nhận kết quả:

```mermaid
sequenceDiagram
    participant P as Tiến trình cha
    participant K as Kernel
    participant C as Tiến trình con
    P->>K: fork()
    K-->>P: trả PID con
    K-->>C: tạo con, trả 0
    C->>K: exec(program)
    K-->>C: thay ảnh chương trình, giữ PID
    C->>K: exit(status)
    K-->>P: SIGCHLD / trạng thái chờ
    P->>K: waitpid(child_pid, ...)
    K-->>P: PID con và trạng thái kết thúc
```

`fork()` và `exec()` giải quyết hai việc khác nhau: tạo tiến trình mới và thay ảnh chương trình. Kết hợp chúng cho phép shell tạo tiến trình con để chạy lệnh mà vẫn giữ tiến trình shell.

## 4. Ví dụ: tạo con để chạy một chương trình khác

Ví dụ sau tạo tiến trình con để chạy `ls -l`; tiến trình cha chờ và phân tích kết quả:

```c
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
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
        char *const args[] = {"ls", "-l", NULL};
        execvp(args[0], args);
        _exit(127); // chỉ chạy nếu execvp thất bại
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
        printf("child exit code = %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("child terminated by signal = %d\n", WTERMSIG(status));
    }

    return 0;
}
```

Nếu `execvp()` thành công, tiến trình con trở thành chương trình `ls` và không chạy đến `_exit(127)`. Nếu `execvp()` thất bại, `_exit(127)` kết thúc tiến trình con với mã quy ước thường dùng để báo lỗi khởi chạy chương trình. Tiến trình cha thu nhận trạng thái bằng `waitpid()`.

Trong chương trình đa luồng, sau `fork()` chỉ luồng gọi tồn tại trong tiến trình con. Trước khi `exec()` thành công, con nên chỉ gọi các hàm async-signal-safe theo quy tắc POSIX; các khóa thư viện có thể đang ở trạng thái không nhất quán do luồng khác biến mất. Ví dụ trên minh họa mô hình đơn giản và dùng `_exit()` để kết thúc nhanh nếu exec lỗi.

## 5. Tiến trình kết thúc và mã thoát

Một tiến trình có thể kết thúc theo nhiều cách:

- Hàm `main()` trả về.
- Chương trình gọi `exit(status)`.
- Chương trình gọi `_exit(status)` hoặc `_Exit(status)`.
- Tiến trình bị kết thúc bởi tín hiệu như `SIGTERM` hoặc `SIGKILL`.
- Kernel kết thúc tiến trình do một điều kiện hệ thống như OOM killer.

Khi tiến trình kết thúc, kernel giải phóng phần lớn tài nguyên thuộc tiến trình như không gian địa chỉ, nhiều cấu trúc runtime và file descriptor của nó. Tuy nhiên, kernel giữ lại một bản ghi kết thúc tối thiểu gồm PID, mã/trạng thái kết thúc và thông tin accounting cần thiết để cha có thể thu nhận.

### `exit()` và `_exit()` khác nhau

| Hàm | Hành vi chính |
|---|---|
| `exit(status)` | Chạy các hàm đã đăng ký bằng `atexit()`, flush và đóng các luồng stdio theo quy tắc thư viện, sau đó yêu cầu hệ thống kết thúc tiến trình |
| `_exit(status)` | Kết thúc tiến trình ngay ở mức hệ thống; không chạy handler `atexit()` và không flush buffer stdio của tiến trình |

Sau `fork()`, tiến trình con thường dùng `_exit()` nếu không thể `exec()`. Dùng `exit()` trong nhánh con có thể flush lại buffer stdio được kế thừa từ cha hoặc chạy handler thư viện không mong muốn.

### Mã thoát

Mã thoát (*exit status/code*) là kết quả số mà tiến trình cung cấp khi kết thúc bình thường. Quy ước phổ biến:

- `0`: thành công.
- Khác `0`: có lỗi hoặc một kết quả đặc biệt do chương trình định nghĩa.

Trên Unix/POSIX, phần mã thoát bình thường mà `wait()`/`waitpid()` cung cấp qua `WEXITSTATUS` là 8 bit thấp. Vì vậy, không nên dựa vào khả năng truyền nguyên vẹn một số nguyên tùy ý qua mã thoát. Mã thoát cũng không phải toàn bộ trạng thái chờ: tiến trình có thể kết thúc do tín hiệu thay vì gọi `exit()`.

Trong shell, biến `$?` thường chứa mã thoát của lệnh gần nhất. Nhiều shell dùng quy ước `128 + signal_number` để biểu diễn lệnh bị kết thúc bởi tín hiệu, nhưng đây là quy ước shell chứ không phải mã thoát bình thường do chương trình trả về.

## 6. `wait()` và `waitpid()`: thu nhận trạng thái con

Sau khi tiến trình con kết thúc, tiến trình cha cần **reap** (thu hồi trạng thái) để kernel có thể xóa bản ghi kết thúc và giải phóng PID cho việc sử dụng về sau. Các API phổ biến là `wait()` và `waitpid()`.

### `wait()`

`wait(&status)` chờ một tiến trình con bất kỳ kết thúc rồi trả về PID của tiến trình con được thu nhận. Nếu cha có nhiều con, `wait()` thu nhận một trong các con đã có trạng thái kết thúc sẵn sàng; cha không chọn PID cụ thể. Muốn nhận cả trạng thái dừng hoặc tiếp tục, dùng `waitpid()` với các tùy chọn tương ứng.

### `waitpid()`

`waitpid(pid, &status, options)` cho phép chọn tiến trình con cần chờ và cách chờ:

- `pid > 0`: chờ tiến trình con có PID cụ thể.
- `pid == -1`: chờ bất kỳ tiến trình con nào.
- `pid == 0`: chờ tiến trình con thuộc process group của tiến trình gọi.
- `pid < -1`: chờ tiến trình con thuộc process group có ID bằng giá trị tuyệt đối của `pid`.
- `options = 0`: thường chờ blocking cho đến khi có trạng thái phù hợp.
- `WNOHANG`: trả về ngay nếu chưa có tiến trình con nào cần thu nhận; giá trị trả về `0` cho biết chưa có trạng thái mới.
- `WUNTRACED`: cho phép nhận thông báo khi tiến trình con bị dừng bởi tín hiệu và trạng thái dừng chưa được báo.
- `WCONTINUED`: cho phép nhận thông báo khi tiến trình con tiếp tục chạy sau trạng thái dừng, nếu hệ thống hỗ trợ.

`waitpid()` có thể bị gián đoạn bởi tín hiệu và trả về `-1` với `errno == EINTR`; chương trình có thể cần thử lại. Nếu không còn tiến trình con phù hợp, nó có thể trả `-1` với `errno == ECHILD`.

### Giải mã trạng thái trả về

Tham số `status` là một trạng thái được mã hóa, không phải trực tiếp mã thoát. Dùng các macro trong `<sys/wait.h>` để kiểm tra:

| Macro | Ý nghĩa |
|---|---|
| `WIFEXITED(status)` | Con kết thúc bình thường qua `exit()` hoặc trả về từ `main()` |
| `WEXITSTATUS(status)` | Mã thoát; chỉ dùng khi `WIFEXITED(status)` đúng |
| `WIFSIGNALED(status)` | Con bị kết thúc bởi tín hiệu |
| `WTERMSIG(status)` | Số tín hiệu kết thúc; chỉ dùng khi `WIFSIGNALED(status)` đúng |
| `WIFSTOPPED(status)` | Con đang bị dừng bởi tín hiệu và trạng thái dừng được báo |
| `WSTOPSIG(status)` | Tín hiệu làm con dừng; chỉ dùng khi `WIFSTOPPED(status)` đúng |
| `WIFCONTINUED(status)` | Con đã tiếp tục chạy sau khi bị dừng, nếu tùy chọn chờ hỗ trợ trạng thái này |

Không nên gọi `WEXITSTATUS()` trước khi kiểm tra `WIFEXITED()`. Nếu con bị `SIGKILL`, không có mã thoát bình thường để diễn giải; cần kiểm tra `WIFSIGNALED()` và `WTERMSIG()`.

## 7. Ví dụ: lấy mã thoát từ tiến trình con

Chương trình sau tạo con, con kết thúc với mã `42`, còn cha dùng `waitpid()` để đọc mã đó:

```c
#include <stdio.h>
#include <stdlib.h>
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
        _exit(42);
    }

    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("child exited with %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("child killed by signal %d\n", WTERMSIG(status));
    }

    return 0;
}
```

Kết quả dự kiến:

```text
child exited with 42
```

Mã `42` không được cha tự đọc từ bộ nhớ của con. Kernel giữ trạng thái kết thúc và cung cấp qua API chờ.

## 8. Zombie: con đã kết thúc nhưng chưa được thu hồi

Một **zombie process** là tiến trình đã kết thúc nhưng trạng thái kết thúc chưa được tiến trình cha thu nhận bằng `wait()`/`waitpid()` hoặc cơ chế tương đương.

Khi tiến trình con kết thúc:

1. Kernel giải phóng phần lớn tài nguyên thực thi của con.
2. Kernel giữ lại PID, trạng thái kết thúc và một số thông tin accounting.
3. Tiến trình được đánh dấu zombie và có thể xuất hiện với trạng thái `Z` trong công cụ như `ps`.
4. Khi cha gọi `wait()`/`waitpid()` và thu nhận trạng thái, kernel xóa bản ghi zombie.

Zombie không còn chạy, không tiêu thụ CPU như tiến trình hoạt động và không giữ toàn bộ không gian địa chỉ như trước. Tuy nhiên, mỗi zombie vẫn giữ một mục trong bảng tiến trình và PID chưa thể được tái sử dụng. Nếu chương trình tạo rất nhiều con rồi không thu nhận chúng, các zombie có thể tích lũy và làm cạn tài nguyên quản lý tiến trình.

### Vì sao kernel không tự xóa ngay zombie?

Cha cần biết con kết thúc thành công hay thất bại, và có thể cần mã thoát để quyết định bước tiếp theo. Nếu kernel xóa toàn bộ thông tin ngay khi con kết thúc, cha sẽ mất cơ hội thu nhận kết quả. Vì vậy, trạng thái tối thiểu được giữ cho đến khi cha thực hiện wait.

### Cách quan sát zombie

```bash
ps -eo pid,ppid,stat,cmd | awk '$3 ~ /^Z/ {print}'
```

Trường `STAT` bắt đầu bằng `Z` thường cho biết tiến trình ở trạng thái zombie. Có thể xem PID cha (`PPID`) để tìm tiến trình cần sửa. Gửi tín hiệu đến zombie không làm nó sống lại hoặc tự biến mất; zombie đã kết thúc rồi. Cần làm cho tiến trình cha thu nhận trạng thái hoặc để quan hệ cha được xử lý lại.

## 9. Orphan: con còn chạy nhưng cha đã kết thúc

Một **orphan process** là tiến trình vẫn đang chạy nhưng tiến trình cha của nó đã kết thúc. Khác zombie, orphan vẫn thực thi và có thể tiếp tục xử lý công việc.

Trên Unix-like, khi cha kết thúc, kernel chuyển các tiến trình con còn sống sang một tiến trình nhận nuôi. Thường đó là tiến trình init của hệ thống hoặc tiến trình phù hợp trong PID namespace. Tiến trình nhận nuôi chịu trách nhiệm thu nhận trạng thái của các con được nhận nuôi khi chúng kết thúc.

```mermaid
flowchart TD
    P[Parent A] --> C[Child B đang chạy]
    P --> D[Child C đã kết thúc]
    P -.->|Parent A kết thúc| X[Quan hệ cha cũ bị loại bỏ]
    X --> R[PID 1 hoặc subreaper nhận nuôi B]
    X --> R2[Tiến trình nhận nuôi thu nhận trạng thái C nếu còn zombie]
```

Tiến trình con đang chạy không bị kết thúc chỉ vì cha kết thúc. Nó được gán cha mới để hệ thống vẫn có nơi quản lý việc thu hồi trạng thái khi con kết thúc.

### Zombie và orphan khác nhau

| Đặc điểm | Zombie | Orphan |
|---|---|---|
| Tiến trình còn thực thi? | Không | Có |
| Cha ban đầu còn tồn tại? | Thường còn, nhưng chưa wait; có thể đã kết thúc và zombie được nhận nuôi | Đã kết thúc |
| Tài nguyên thực thi | Phần lớn đã được giải phóng | Vẫn giữ tài nguyên cần cho thực thi |
| Cần xử lý gì? | Cha hoặc tiến trình nhận nuôi phải thu nhận trạng thái | Tiếp tục chạy; tiến trình nhận nuôi sẽ thu nhận khi nó kết thúc |

Một tiến trình có thể trở thành orphan khi cha kết thúc, rồi sau đó trở thành zombie dưới tiến trình nhận nuôi nếu nó kết thúc mà chưa được thu nhận. Hai thuật ngữ mô tả hai khía cạnh khác nhau của vòng đời.

## 10. Vai trò của PID 1 và subreaper

Trên hệ thống Unix truyền thống, tiến trình `init` là tiến trình người dùng đầu tiên và có PID 1. Nó là gốc của cây tiến trình và có vai trò nhận nuôi tiến trình mồ côi cũng như thu nhận trạng thái của các tiến trình con mà nó quản lý.

Trên Linux, các PID namespace có PID 1 riêng. Trong một container, tiến trình nhìn thấy PID 1 bên trong namespace có thể không phải PID 1 của host. Tiến trình PID 1 trong namespace cần xử lý tín hiệu và thu nhận tiến trình con mồ côi trong phạm vi namespace đó.

Một số chương trình giám sát hoặc runtime container dùng cơ chế **child subreaper** trên Linux. Tiến trình được đánh dấu subreaper có thể nhận nuôi hậu duệ mồ côi thay vì để chúng đi thẳng đến PID 1 của namespace. Cơ chế này hữu ích khi một tiến trình quản lý muốn thu nhận toàn bộ cây tiến trình con.

Ví dụ thực tế: một container chạy ứng dụng khởi tạo shell, shell tạo worker, rồi shell thoát trước worker. Nếu container không có init/subreaper phù hợp, worker có thể được nhận nuôi bởi PID 1 trong namespace. PID 1 cần thu nhận worker sau khi nó kết thúc; nếu không, zombie có thể tích lũy trong container.

## 11. Tránh zombie bằng cách thu nhận tiến trình con đúng cách

Cách đơn giản nhất là cha gọi `wait()` hoặc `waitpid()` cho mỗi con. Nếu cha có một con duy nhất và muốn chờ con hoàn tất, có thể dùng:

```c
int status;
if (waitpid(child_pid, &status, 0) < 0) {
    // xử lý lỗi
}
```

Nếu cha quản lý nhiều con, nó có thể lặp với `waitpid(-1, &status, WNOHANG)` để thu nhận tất cả con đã kết thúc mà không chặn:

```c
#include <errno.h>
#include <sys/types.h>
#include <sys/wait.h>

void reap_finished_children(void) {
    int status;
    pid_t pid;

    for (;;) {
        pid = waitpid(-1, &status, WNOHANG);
        if (pid > 0) {
            // Đã thu nhận một tiến trình con; xử lý status tại đây.
            continue;
        }
        if (pid == 0) {
            // Có con nhưng chưa có con nào kết thúc.
            break;
        }
        if (pid < 0 && errno == EINTR) {
            continue;
        }
        if (pid < 0 && errno == ECHILD) {
            // Không còn tiến trình con có thể thu nhận.
            break;
        }
        // Lỗi khác cần được ghi nhận và xử lý.
        break;
    }
}
```

Vòng lặp tiếp tục khi `waitpid()` trả về PID dương vì có thể nhiều con đã kết thúc. Không nên giả định mỗi lần nhận `SIGCHLD` tương ứng chính xác một con: tín hiệu có thể được gộp/coalesce, vì vậy handler hoặc event loop nên thu nhận trong vòng lặp cho đến khi không còn trạng thái nào sẵn sàng.

Một số chương trình có thể cấu hình `SIGCHLD` với `SIG_IGN` tường minh hoặc `SA_NOCLDWAIT` để hệ thống tự động thu hồi trạng thái kết thúc theo quy tắc nền tảng. Cách này có thể khiến cha không còn đọc được mã thoát bằng `wait()` như bình thường. Chỉ sử dụng khi chương trình không cần kết quả của con và đã hiểu hành vi của hệ điều hành.

## 12. Xử lý tín hiệu `SIGCHLD`

Khi một tiến trình con kết thúc hoặc thay đổi trạng thái, kernel có thể gửi `SIGCHLD` cho cha. Tín hiệu này thông báo có sự kiện liên quan đến con; nó không chứa đầy đủ mã thoát để thay thế `wait()`.

Một cách thiết kế phổ biến:

1. Đăng ký handler hoặc tích hợp sự kiện `SIGCHLD` vào event loop.
2. Khi nhận tín hiệu, đánh dấu rằng có trạng thái con cần kiểm tra.
3. Gọi `waitpid(-1, &status, WNOHANG)` lặp lại để thu nhận tất cả con đã kết thúc.
4. Phân tích trạng thái và cập nhật dữ liệu ứng dụng.

Handler tín hiệu phải tuân thủ quy tắc async-signal-safe. Không nên gọi hàm thư viện tùy ý, cấp phát bộ nhớ hoặc ghi log phức tạp trong handler. Một cách an toàn hơn là handler chỉ đặt cờ `sig_atomic_t` hoặc ghi một byte vào self-pipe/event mechanism thích hợp; vòng lặp chính thực hiện `waitpid()` và xử lý kết quả.

## 13. Race condition khi cha và con kết thúc

Vì cha và con chạy bất đồng bộ, một số tình huống cần được xử lý rõ ràng:

### Con kết thúc trước khi cha gọi `waitpid()`

Con kết thúc và trở thành zombie. Khi cha gọi `waitpid()`, kernel trả về trạng thái đã lưu và thu hồi zombie. Không có vấn đề nếu cha vẫn tồn tại và cuối cùng thực hiện wait.

### Cha gọi `waitpid()` khi con còn chạy

Với options bằng `0`, cha bị block cho đến khi con có trạng thái phù hợp. Khi con kết thúc, kernel đánh thức cha và trả trạng thái.

### Cha kết thúc trước con

Con còn chạy trở thành orphan và được nhận nuôi. Cha cũ không còn có thể gọi wait cho con sau khi đã kết thúc; tiến trình nhận nuôi chịu trách nhiệm thu hồi trạng thái khi con kết thúc.

### Cha nhận `SIGCHLD` trong lúc đang chờ

System call chờ có thể bị gián đoạn và trả `EINTR`, tùy cờ tín hiệu và API. Chương trình cần kiểm tra lỗi và thử lại khi phù hợp, thay vì coi mọi `-1` là lỗi không thể phục hồi.

### Nhiều tiến trình con kết thúc gần nhau

Một tín hiệu `SIGCHLD` có thể đại diện cho nhiều sự kiện đã xảy ra. Cha cần lặp `waitpid(-1, ..., WNOHANG)` cho đến khi không còn con nào sẵn sàng thu nhận.

## 14. Các lỗi thường gặp khi quản lý tiến trình

**Không kiểm tra giá trị trả về của `fork()`.** Nếu `fork()` thất bại, PID trả về là `-1` và không có con mới. Tiếp tục giả định có con có thể khiến logic sai.

**Cho rằng cha luôn chạy trước con.** Scheduler quyết định thứ tự. Nếu cần thứ tự, phải dùng wait hoặc IPC.

**Dùng `exit()` trong nhánh con sau `fork()` khi chưa `exec()`.** Buffer stdio và handler thư viện có thể được thực hiện lặp. Trong nhánh lỗi sau fork, `_exit()` thường phù hợp hơn.

**Gọi `WEXITSTATUS()` mà không kiểm tra `WIFEXITED()`.** Con có thể bị tín hiệu kết thúc; khi đó cần dùng `WIFSIGNALED()` và `WTERMSIG()`.

**Chờ nhầm tiến trình con.** `wait()` thu nhận bất kỳ con nào; nếu cần kết quả của một con cụ thể, dùng `waitpid(child_pid, ...)`.

**Không xử lý `EINTR`.** Một lần chờ có thể bị gián đoạn bởi tín hiệu. Cần thử lại hoặc xử lý theo chính sách ứng dụng.

**Chỉ gọi wait một lần khi có nhiều con.** Một lần wait chỉ thu nhận một trạng thái. Cần lặp để xử lý các con đã kết thúc khác.

**Nhầm zombie với orphan.** Zombie đã kết thúc và chờ được thu hồi; orphan vẫn chạy nhưng không còn cha ban đầu.

**Cho rằng gửi tín hiệu đến zombie sẽ xóa nó.** Zombie không còn thực thi; cần tiến trình cha hoặc tiến trình nhận nuôi gọi wait.

**Để PID 1 trong container không thu nhận con.** Tiến trình init đơn giản trong container vẫn cần xử lý tín hiệu và reap tiến trình con mồ côi.

## 15. Quy trình thiết kế chương trình tạo tiến trình con

Khi một chương trình cần tạo tiến trình con để chạy tác vụ, hãy xác định rõ:

1. **Ai sở hữu vòng đời con?** Tiến trình nào chịu trách nhiệm chờ và thu nhận kết quả?
2. **Con thực hiện gì sau fork?** Tiếp tục mã hiện tại hay gọi `exec()` để thay chương trình?
3. **Tài nguyên nào được kế thừa?** File descriptor nào cần giữ, đóng hoặc đặt close-on-exec?
4. **Mã thoát có ý nghĩa gì?** Quy ước mã thành công/lỗi và cách cha diễn giải đã rõ chưa?
5. **Chờ theo cách nào?** Blocking `waitpid()` hay non-blocking/event-driven với `WNOHANG`?
6. **Có nhiều con không?** Nếu có, cần quản lý PID và thu nhận tất cả trạng thái.
7. **Cha có thể kết thúc trước con không?** Nếu có, cần tiến trình nhận nuôi/subreaper phù hợp.
8. **Có tín hiệu hoặc timeout không?** Xác định cách xử lý `SIGCHLD`, `EINTR`, timeout và hủy con.
9. **Đã xử lý mọi nhánh lỗi chưa?** Kiểm tra `fork()`, `exec()` và `waitpid()`.

Một chương trình tạo tiến trình tốt cần bảo đảm mọi con đều có chính sách vòng đời rõ ràng: được chờ, được quản lý bất đồng bộ hoặc được nhận nuôi bởi một tiến trình có trách nhiệm thu hồi.

## Ghi nhớ

Tiến trình cha tạo tiến trình con, thường bằng `fork()` trên Unix-like. Cha và con chạy độc lập; thứ tự thực thi không được bảo đảm. `exec()` thay ảnh chương trình của tiến trình hiện tại nhưng giữ PID, nên `fork()` kết hợp `exec()` là mẫu phổ biến để chạy lệnh con. Khi con kết thúc, kernel giữ lại PID và trạng thái tối thiểu cho đến khi cha thu nhận bằng `wait()` hoặc `waitpid()`. Mã thoát bình thường được đọc qua `WEXITSTATUS()` sau khi kiểm tra `WIFEXITED()`; nếu con bị tín hiệu kết thúc, dùng `WIFSIGNALED()` và `WTERMSIG()`. Con đã kết thúc nhưng chưa được thu nhận là zombie; con còn chạy sau khi cha kết thúc là orphan và được tiến trình nhận nuôi quản lý. Xử lý đúng `SIGCHLD`, `EINTR`, nhiều con và PID 1 trong container giúp tránh zombie và rò rỉ tài nguyên quản lý tiến trình.
