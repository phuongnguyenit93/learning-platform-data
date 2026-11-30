# Zombie, tiến trình mồ côi và trách nhiệm của trình quản lý tiến trình

## 1. Vì sao cần quản lý tiến trình đã kết thúc?

Một tiến trình có thể tạo tiến trình con, chờ nó hoàn thành rồi tiếp tục công việc. Nhưng tiến trình cha và tiến trình con không nhất thiết kết thúc cùng lúc. Tiến trình con có thể kết thúc trước khi cha thu nhận kết quả; ngược lại, cha có thể kết thúc trong khi con vẫn đang chạy.

Hai tình huống thường gặp trong hệ điều hành kiểu Unix:

- **Zombie process (tiến trình zombie)**: tiến trình con đã kết thúc, nhưng tiến trình cha chưa thu nhận trạng thái kết thúc bằng thao tác wait.
- **Orphan process (tiến trình mồ côi)**: tiến trình cha kết thúc khi tiến trình con vẫn còn tồn tại. Kernel chuyển quyền quản lý quan hệ cha-con sang một tiến trình nhận nuôi phù hợp.

Hai khái niệm mô tả những trạng thái khác nhau. Zombie đã kết thúc và chỉ còn thông tin chờ thu nhận; orphan vẫn có thể đang chạy bình thường. Một tiến trình mồ côi về sau cũng có thể kết thúc và trở thành zombie dưới tiến trình nhận nuôi nếu tiến trình đó không thu nhận trạng thái kết thúc.

Chủ đề này thuộc chương Tiến trình của Computer Science System Foundations. Nó kết nối vòng đời tiến trình, bảng tiến trình, tín hiệu, system call, tiến trình PID 1, trình giám sát dịch vụ và cách vận hành container.

## 2. Vòng đời tiến trình và quan hệ cha-con

Khi một tiến trình gọi `fork()` trên Unix, kernel tạo một tiến trình con. Hai tiến trình có PID riêng và có quan hệ parent-child. Tiến trình con có thể thực thi chương trình khác bằng `exec()`, rồi kết thúc bằng `exit()` hoặc do tín hiệu.

Một vòng đời khái quát:

~~~mermaid
flowchart TD
    A["Child được tạo"] --> B{"Tiến trình nào kết thúc trước?"}
    B -->|"Child kết thúc trước"| C["Child đã exit"]
    C --> D{"Parent đã wait chưa?"}
    D -->|"Đã wait"| E["Reaped: thu hồi bản ghi"]
    D -->|"Chưa wait"| F["Zombie: giữ exit status và PID"]
    F --> G["Parent hoặc adopter gọi wait"]
    G --> E
    B -->|"Parent kết thúc trước"| H["Kernel reparent child"]
    H --> I["Child tiếp tục chạy dưới parent mới"]
    I --> C
~~~

Sơ đồ thể hiện hai trục độc lập:

- Trạng thái thực thi cho biết tiến trình đang chạy, sẵn sàng, bị chặn hay đã kết thúc.
- Quan hệ cha-con cho biết tiến trình nào có trách nhiệm thu nhận trạng thái kết thúc của tiến trình con.

Orphan không phải là một trạng thái CPU giống Ready hoặc Blocked. Nó mô tả việc tiến trình không còn cha ban đầu. Zombie là một trạng thái kết thúc đang chờ được thu nhận.

## 3. Zombie process là gì?

Khi một tiến trình con kết thúc, kernel đã giải phóng phần lớn tài nguyên thực thi của nó như không gian địa chỉ, các mapping bộ nhớ và tài nguyên đang sử dụng. Tuy nhiên, kernel giữ lại một bản ghi nhỏ chứa thông tin cần thiết để tiến trình cha thu nhận:

- PID của tiến trình con.
- Trạng thái kết thúc hoặc thông tin về tín hiệu khiến tiến trình dừng.
- Mã thoát (exit status).
- Một số thông tin thống kê và accounting cần thiết.

Trong Linux, bản ghi này thường được thể hiện bằng trạng thái `Z` hoặc `defunct` trong công cụ quan sát tiến trình. Tiến trình zombie không còn được scheduler chọn chạy và không tiếp tục thực thi mã lệnh.

Kernel giữ lại thông tin đó vì cha có thể cần biết con đã kết thúc thành công hay thất bại. Nếu xóa ngay mọi dấu vết, cha sẽ không thể thu nhận mã thoát bằng `wait()` hoặc `waitpid()`.

### 3.1. Khi nào tiến trình trở thành zombie?

Ví dụ:

~~~text
Parent                         Child
  |                              |
  |----------- fork ------------>|
  |                              |
  |                         thực thi công việc
  |                              |
  |                         exit(7)
  |                              |
  |                       đã kết thúc
  |                              |
  |<------ chưa có wait ----------|
  |
  |  Kernel giữ PID và exit status
  |  Child xuất hiện ở trạng thái zombie
  |
  |----------- wait ------------>|
  |<------- status = 7 -----------|
  |
  |  Kernel thu hồi bản ghi zombie
~~~

Zombie tồn tại trong khoảng thời gian từ lúc con kết thúc đến lúc một tiến trình có quyền thu nhận trạng thái của nó gọi thao tác wait phù hợp. Nếu cha đang chờ bằng `wait()` ngay khi con kết thúc, zombie có thể chỉ tồn tại rất ngắn hoặc không dễ quan sát.

### 3.2. Zombie không phải tiến trình đang chạy nền

Một zombie:

- Không thực thi lệnh.
- Không tiêu thụ CPU như một tiến trình runnable.
- Không giữ toàn bộ bộ nhớ và file descriptor như tiến trình đang chạy.
- Vẫn giữ một mục nhận dạng trong bảng quản lý tiến trình và một PID cho đến khi được thu nhận.

Do đó, một zombie đơn lẻ thường không gây tải CPU đáng kể. Nhưng số lượng zombie lớn có thể chiếm các PID và mục quản lý tiến trình, khiến hệ thống khó tạo thêm tiến trình mới.

## 4. Vì sao zombie cần được thu hồi?

Kernel không thể tự ý bỏ mã thoát của tiến trình con ngay khi nó kết thúc vì cha có thể cần thông tin đó. Trách nhiệm thu nhận thường thuộc về cha hoặc tiến trình được kernel giao quyền nhận nuôi sau khi cha kết thúc.

Nếu cha không gọi `wait()` và không bật cơ chế tự thu hồi trạng thái con như `SA_NOCLDWAIT`:

1. Con kết thúc và chuyển thành zombie.
2. Kernel giữ lại PID và trạng thái kết thúc.
3. Zombie tiếp tục tồn tại trong khi cha còn sống và chưa thu nhận nó.
4. Nhiều zombie tích lũy có thể làm cạn không gian PID hoặc giới hạn số tiến trình.

Đây là lỗi quản lý vòng đời, không phải bằng chứng rằng kernel không thể kết thúc tiến trình. Con đã kết thúc; ứng dụng chỉ chưa hoàn thành giao thức thu nhận trạng thái.

### 4.1. Zombie và rò rỉ tài nguyên

Zombie thường giữ ít tài nguyên hơn tiến trình đang chạy, nhưng một chương trình tạo hàng nghìn tiến trình con và không thu nhận chúng vẫn có thể gây cạn PID. Điều này có thể làm các lệnh `fork()` hoặc tạo tiến trình mới thất bại với lỗi như `EAGAIN` khi đạt giới hạn hệ thống hoặc giới hạn tài nguyên.

Không nên nhầm zombie với:

- Tiến trình bị treo ở trạng thái uninterruptible sleep (`D` trong Linux).
- Tiến trình đang chờ I/O.
- Tiến trình chạy nền bị mất terminal.
- Tiến trình orphan còn đang hoạt động.

Các trạng thái này có nguyên nhân và cách xử lý khác nhau.

## 5. Trách nhiệm của tiến trình cha: wait và waitpid

Trong Unix/POSIX, tiến trình cha thu nhận trạng thái kết thúc của con bằng các system call như:

- `wait()`: chờ một tiến trình con kết thúc và thu nhận trạng thái của một con phù hợp.
- `waitpid()`: chọn PID hoặc nhóm tiến trình con cụ thể, có thể dùng tùy chọn không chờ.
- `waitid()`: cung cấp cách chọn tiến trình và nhận thông tin trạng thái chi tiết hơn trên nền tảng hỗ trợ.

Khi một lời gọi wait thành công thu nhận tiến trình con đã kết thúc, kernel có thể xóa bản ghi zombie và giải phóng PID để tái sử dụng.

### 5.1. Thu nhận mã thoát

Ví dụ C đơn giản:

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        /* Tiến trình con */
        _exit(7);
    }

    /* Tiến trình cha */
    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("Child exit code: %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("Child terminated by signal: %d\n", WTERMSIG(status));
    }

    return 0;
}
~~~

`waitpid(pid, &status, 0)` chờ tiến trình con có PID đã chọn. Khi thành công, cha đọc trạng thái bằng các macro như `WIFEXITED`, `WEXITSTATUS`, `WIFSIGNALED` và `WTERMSIG`.

Ví dụ dùng `_exit()` trong tiến trình con để kết thúc trực tiếp mà không flush lại các buffer thư viện C đã được sao chép từ cha sau `fork()`. Trong chương trình thực tế, cần chọn `exit()` hay `_exit()` theo việc con có cần thực hiện cleanup của runtime hay không.

### 5.2. wait không đồng nghĩa với giết tiến trình con

`wait()` và `waitpid()` thu nhận trạng thái của tiến trình con đã kết thúc. Chúng không tự gửi tín hiệu để dừng một tiến trình con đang chạy.

Nếu cha muốn yêu cầu con kết thúc, có thể dùng giao thức điều khiển riêng, chẳng hạn gửi `SIGTERM`, chờ một khoảng thời gian, rồi cân nhắc `SIGKILL` nếu con không dừng. Sau khi con thực sự kết thúc, cha vẫn cần thu nhận trạng thái bằng wait.

## 6. Thu nhận không chặn và xử lý nhiều tiến trình con

Một server hoặc worker có thể tạo nhiều tiến trình con. Nếu gọi `waitpid(child_pid, ..., 0)` cho từng con theo thứ tự, cha có thể bị chặn chờ một con lâu trong khi những con khác đã kết thúc và đang trở thành zombie.

Với `WNOHANG`, `waitpid()` có thể trả về ngay nếu chưa có tiến trình con nào phù hợp đã kết thúc:

~~~c
#include <errno.h>

int status;
pid_t pid;

for (;;) {
    pid = waitpid(-1, &status, WNOHANG);

    if (pid > 0) {
        /* Đã thu nhận một tiến trình con */
        handle_child_status(pid, status);
        continue;
    }

    if (pid == 0) {
        /* Có con nhưng chưa có con nào sẵn sàng để thu nhận */
        break;
    }

    if (errno == EINTR) {
        /* Bị gián đoạn bởi signal, thử lại */
        continue;
    }

    if (errno == ECHILD) {
        /* Không còn tiến trình con phù hợp */
        break;
    }

    /* Lỗi khác */
    handle_wait_error(errno);
    break;
}
~~~

Đoạn mã là mẫu xử lý; chương trình đầy đủ cần include `errno.h`, định nghĩa các hàm xử lý và phối hợp với cơ chế event loop hoặc signal.

Với `WNOHANG`, kết quả dương là PID của child vừa được thu nhận; 0 nghĩa là có child phù hợp nhưng chưa có trạng thái cần thu nhận ngay; -1 báo lỗi, chẳng hạn `EINTR` hoặc `ECHILD`. Khi dùng tùy chọn khác như `WUNTRACED` hoặc `WCONTINUED`, wait còn có thể báo trạng thái dừng hoặc tiếp tục, không chỉ kết thúc.

`waitpid(-1, ...)` chọn bất kỳ tiến trình con nào của tiến trình gọi. Vòng lặp tiếp tục thu nhận cho đến khi không còn con đã kết thúc có thể thu nhận ngay. Cách này tránh để sót nhiều zombie khi nhiều con kết thúc gần nhau.

### 6.1. SIGCHLD

Trên Unix, kernel thường gửi tín hiệu `SIGCHLD` cho cha khi một tiến trình con thay đổi trạng thái, bao gồm kết thúc. Cha có thể dùng tín hiệu này để biết rằng nên gọi `waitpid()` và thu nhận trạng thái.

Một handler tối giản có thể đặt cờ hoặc đánh thức event loop. Việc thu nhận thường được thực hiện bằng cách gọi `waitpid(-1, ..., WNOHANG)` lặp lại cho đến khi không còn con đã kết thúc.

Không nên giả định mỗi tiến trình con kết thúc sẽ tương ứng đúng một lần handler được chạy. Signal chuẩn có thể được gộp (coalesce), nên một thông báo có thể đại diện cho nhiều thay đổi trạng thái. Vì vậy, sau khi nhận SIGCHLD, cha nên thu nhận tất cả con đang chờ, không chỉ một con.

### 6.2. An toàn trong signal handler

Signal handler chạy trong ngữ cảnh bất đồng bộ. Không nên gọi các hàm thư viện tùy ý, cấp phát bộ nhớ, ghi log phức tạp hoặc thao tác trên mutex thông thường bên trong handler vì có thể gây deadlock hoặc hành vi không an toàn.

Một mẫu thường dùng:

1. Handler chỉ đặt một cờ kiểu `volatile sig_atomic_t` hoặc ghi một byte vào self-pipe bằng thao tác async-signal-safe.
2. Event loop nhận biết có thay đổi trạng thái con.
3. Event loop gọi `waitpid()` và xử lý kết quả ở ngữ cảnh bình thường.

Trên Linux, chương trình có thể dùng `signalfd` hoặc tích hợp tín hiệu với `epoll` theo thiết kế phù hợp. Dù chọn cách nào, vẫn cần xử lý khả năng nhiều con kết thúc trước khi event loop thu nhận.

### 6.3. SA_NOCLDWAIT và SIG_IGN

Một số hệ Unix cung cấp tùy chọn để kernel tự động thu hồi trạng thái con khi con kết thúc, chẳng hạn `SA_NOCLDWAIT`. Một số nền tảng cũng định nghĩa hành vi tự thu hồi khi đặt disposition của `SIGCHLD` thành `SIG_IGN`.

Chi tiết khác nhau giữa các hệ điều hành và chuẩn. Nếu ứng dụng cần mã thoát hoặc nguyên nhân kết thúc, không nên bật chế độ tự thu hồi làm mất khả năng thu nhận thông tin đó. Hãy đọc tài liệu của nền tảng trước khi dùng.

## 7. Orphan process là gì?

Một tiến trình orphan xuất hiện khi tiến trình cha kết thúc trong khi tiến trình con vẫn còn tồn tại. Con không tự động bị kết thúc chỉ vì cha của nó đã thoát.

Kernel phải duy trì một quan hệ cha hợp lệ để:

- Gửi thông báo trạng thái con kết thúc đến một tiến trình có thể thu nhận.
- Cho phép một tiến trình quản lý nhận biết và thu hồi tiến trình con đã kết thúc.
- Duy trì thông tin tiến trình nhất quán khi tiến trình cha biến mất.

Vì vậy, kernel **reparent** tiến trình con: thay đổi quan hệ parent của nó sang một tiến trình nhận nuôi phù hợp. Trên nhiều hệ Unix, tiến trình nhận nuôi mặc định là tiến trình init ở PID 1 trong PID namespace tương ứng; trên Linux, một tiến trình đã đăng ký làm child subreaper cũng có thể được chọn trước PID 1.

### 7.1. Orphan vẫn có thể tiếp tục chạy

Ví dụ:

~~~text
Parent
  |
  | fork()
  v
Child --------------------> tiếp tục chạy
  ^
  |
Parent exit()
  |
  v
Kernel reparent Child
  |
  v
Init hoặc subreaper nhận nuôi
~~~

Tiến trình con có thể tiếp tục thực hiện công việc, đọc/ghi tệp, giao tiếp mạng hoặc chờ sự kiện. Nó chỉ mất quan hệ với cha ban đầu và được gắn với một parent mới.

Orphan không đồng nghĩa với zombie:

| Đặc điểm | Orphan | Zombie |
|---|---|---|
| Tiến trình còn thực thi không? | Có thể còn chạy hoặc chờ | Không |
| Đã gọi exit chưa? | Chưa nhất thiết | Đã kết thúc |
| Cần được thu nhận bằng wait không? | Khi nó kết thúc | Đang chờ được thu nhận |
| Quan hệ cha | Đã được chuyển sang parent nhận nuôi | Parent có trách nhiệm thu nhận trạng thái |

### 7.2. Orphan về sau cũng có thể thành zombie

Nếu tiến trình orphan tiếp tục chạy rồi kết thúc, kernel giữ lại exit status của nó cho tiến trình nhận nuôi. Nếu init hoặc subreaper không gọi wait phù hợp, tiến trình này cũng có thể trở thành zombie.

Điều đó cho thấy việc reparent không tự giải quyết mọi vấn đề. Nó chuyển trách nhiệm thu nhận sang một tiến trình quản lý khác; tiến trình đó cũng phải thực hiện đúng giao thức wait.

## 8. Reparenting: kernel chuyển giao trách nhiệm như thế nào?

Khi parent kết thúc, kernel tìm một tiến trình nhận nuôi phù hợp trong phạm vi PID namespace và quy tắc của hệ điều hành. Trên Linux, tiến trình có thuộc tính child subreaper gần nhất trong cây tiến trình có thể được chọn; nếu không có, tiến trình init của PID namespace sẽ nhận nuôi.

Khi con kết thúc sau đó:

1. Kernel ghi nhận trạng thái kết thúc của con.
2. Kernel thông báo cho parent mới theo cơ chế của hệ điều hành.
3. Parent mới có thể gọi `wait()` hoặc `waitpid()` để thu nhận.
4. Khi thu nhận thành công, bản ghi zombie và PID được giải phóng.

Reparenting do kernel thực hiện. Ứng dụng không thể tự sửa PPID của một tiến trình tùy ý bằng cách gán một biến; parent-child là quan hệ được kernel quản lý.

### 8.1. PID 1 và init

Trong hệ Unix truyền thống, tiến trình init là tiến trình đầu tiên của user space và có PID 1. Nó khởi tạo các dịch vụ hệ thống và nhận nuôi các tiến trình orphan theo cơ chế của hệ điều hành.

Trên các bản phân phối Linux phổ biến, `systemd` thường đóng vai trò init của hệ thống. Các hệ thống khác có thể dùng init implementation khác. Vai trò quan trọng ở đây là có một tiến trình tồn tại đủ lâu để tiếp nhận và thu nhận các tiến trình con mồ côi.

PID 1 có ý nghĩa đặc biệt trong kernel. Nó không chỉ là một chương trình user space có tên “init”; nó là gốc của cây tiến trình trong PID namespace và có trách nhiệm quản lý các tiến trình được chuyển giao cho nó.

### 8.2. Child subreaper trên Linux

Một tiến trình có thể đăng ký làm **child subreaper** bằng `prctl(PR_SET_CHILD_SUBREAPER, 1)`. Khi một tiến trình hậu duệ bị mồ côi do parent trực tiếp kết thúc, kernel có thể chuyển nó cho subreaper gần nhất thay vì đưa thẳng lên PID 1.

Subreaper hữu ích cho:

- Trình giám sát chạy nhiều tiến trình con hoặc cháu.
- Runtime quản lý workload nhiều tầng.
- Container init cần thu nhận tiến trình con được tạo gián tiếp.

Subreaper không tự động thu nhận mọi tiến trình đang chạy. Nó trở thành parent của các tiến trình được reparent; khi các tiến trình đó kết thúc, nó phải gọi wait để thu nhận trạng thái.

## 9. Ai chịu trách nhiệm? Phân biệt kernel, parent và service manager

Từ “process manager” có thể chỉ nhiều thành phần. Cần phân biệt vai trò để tránh nghĩ rằng scheduler tự động dọn mọi zombie.

### 9.1. Kernel: quản lý trạng thái và quan hệ tiến trình

Kernel chịu trách nhiệm:

- Cấp PID và duy trì cấu trúc quản lý tiến trình.
- Thực hiện `fork`, `exec`, `exit` và các chuyển trạng thái.
- Giải phóng phần lớn tài nguyên khi tiến trình kết thúc.
- Giữ thông tin kết thúc cho đến khi được thu nhận.
- Gửi tín hiệu trạng thái như SIGCHLD theo quy tắc nền tảng.
- Reparent tiến trình con khi parent kết thúc.
- Thực hiện wait system call và thu hồi bản ghi zombie.

Kernel cung cấp cơ chế và bảo đảm tính nhất quán của quan hệ tiến trình. Nó không biết ứng dụng muốn xử lý mã thoát của con theo nghiệp vụ nào.

### 9.2. Parent process: thu nhận tiến trình con trực tiếp

Chương trình tạo tiến trình con chịu trách nhiệm thiết kế vòng đời của chúng:

- Gọi wait khi con kết thúc.
- Xử lý mã thoát hoặc tín hiệu kết thúc.
- Thu nhận tất cả con nếu nhiều con kết thúc cùng lúc.
- Không để handler SIGCHLD bỏ sót sự kiện.
- Quyết định chính sách retry, restart hoặc báo lỗi dựa trên trạng thái con.

Nếu parent kết thúc trước, trách nhiệm thu nhận các hậu duệ mồ côi được chuyển sang subreaper hoặc init theo quy tắc của hệ điều hành.

### 9.3. Init và service supervisor: giám sát tiến trình dài hạn

Một **service manager** hoặc **process supervisor** như systemd, runit, s6 hoặc supervisord có thể khởi chạy, giám sát, khởi động lại và dừng các dịch vụ. Nó cũng có thể thu nhận tiến trình con được giao cho nó.

Các nhiệm vụ thường gồm:

- Khởi chạy dịch vụ theo cấu hình và thứ tự phụ thuộc.
- Theo dõi PID, trạng thái thoát và tín hiệu.
- Thu nhận tiến trình con đã kết thúc.
- Khởi động lại dịch vụ theo chính sách.
- Dừng nhóm tiến trình khi dịch vụ bị stop.
- Ghi log và trạng thái phục vụ vận hành.

Service manager không thay thế kernel scheduler. Scheduler quyết định tiến trình hoặc luồng nào được cấp CPU; service manager quản lý vòng đời và chính sách của các dịch vụ.

| Thành phần | Trách nhiệm chính | Có tự động thu nhận mọi zombie trong hệ thống không? |
|---|---|---|
| Kernel | Quản lý tiến trình, PID, exit, wait và reparenting | Chỉ khi có tiến trình parent/subreaper/init gọi wait hoặc cơ chế tự thu hồi được bật |
| Parent process | Thu nhận trạng thái các con trực tiếp | Có trách nhiệm với các con mà nó tạo |
| Init/subreaper | Nhận nuôi tiến trình mồ côi và thu nhận khi chúng kết thúc | Trong phạm vi tiến trình được reparent cho nó |
| Service supervisor | Giám sát dịch vụ và tiến trình thuộc workload | Theo cấu hình và phạm vi quản lý |
| CPU scheduler | Lập lịch CPU cho tiến trình/luồng runnable | Không; zombie không còn runnable |

## 10. Vì sao container cần một init process?

Container Linux thường chạy trong PID namespace riêng. Tiến trình được khởi chạy đầu tiên trong namespace đó nhìn thấy PID 1 bên trong container, dù PID của nó ở host có thể khác.

PID 1 trong container có vai trò đặc biệt:

- Nhận các tiến trình con mồ côi trong PID namespace.
- Thu nhận trạng thái của tiến trình con đã kết thúc.
- Có thể chuyển tiếp tín hiệu dừng đến workload.
- Giúp container kết thúc sạch khi các tiến trình con đã được xử lý.

Nếu ứng dụng chính trong container tạo tiến trình con nhưng không wait, zombie có thể tích lũy trong namespace. Nếu ứng dụng chính kết thúc, các tiến trình còn lại có thể được chuyển cho PID 1 của namespace; nếu PID 1 không xử lý chúng, container có thể giữ lại tiến trình zombie hoặc không dừng như mong đợi.

### 10.1. Tiny init như tini hoặc dumb-init

Các công cụ nhỏ như `tini` hoặc `dumb-init` thường được dùng làm init process trong container. Chúng chạy ứng dụng chính làm tiến trình con, chuyển tiếp tín hiệu phù hợp và thu nhận các tiến trình con đã kết thúc.

~~~text
Container PID namespace

PID 1: tini / dumb-init
  |
  +---- PID 2: ứng dụng chính
  |        |
  |        +---- worker process
  |        +---- helper process
  |
  +---- nhận nuôi tiến trình mồ côi
  +---- wait để thu nhận tiến trình đã kết thúc
~~~

Tiny init đặc biệt hữu ích khi ứng dụng không được thiết kế để làm PID 1 hoặc không tự thu nhận mọi tiến trình con gián tiếp. Việc dùng init nhỏ không sửa được mọi lỗi vòng đời bên trong ứng dụng; parent vẫn nên wait các child trực tiếp của mình.

### 10.2. PID namespace và PID trên host

PID có tính cục bộ theo namespace. Một tiến trình có thể có PID 1 trong container nhưng có PID khác khi nhìn từ host. Khi chẩn đoán, cần xác định đang xem danh sách tiến trình ở namespace nào.

Một tiến trình có thể được hiển thị là zombie bên trong container và cũng có thể được quan sát từ host với PID tương ứng trong namespace bên ngoài. Không nên giả định PID trong container luôn trùng PID trên host.

## 11. Daemon và kỹ thuật double-fork

Trong Unix truyền thống, daemon là tiến trình chạy nền, thường không gắn với terminal điều khiển. Một kỹ thuật cổ điển để daemon hóa là:

1. Fork lần thứ nhất.
2. Parent ban đầu thoát để child được reparent.
3. Child gọi `setsid()` để tạo session mới và tách khỏi terminal điều khiển.
4. Fork lần thứ hai để daemon không thể trở thành session leader và vô tình nhận controlling terminal.
5. Đóng hoặc chuyển hướng các file descriptor không cần thiết.

Double-fork dựa vào reparenting và lịch sử quản lý terminal của Unix. Nó không phải cách duy nhất hoặc luôn cần thiết trong hệ thống hiện đại.

Ngày nay, service manager như systemd thường khởi chạy và giám sát dịch vụ trực tiếp. Dịch vụ có thể chạy ở foreground trong phạm vi quản lý của supervisor thay vì tự daemonize. Cách này giúp manager theo dõi PID, thu nhận trạng thái, gửi tín hiệu và quản lý log chính xác hơn.

Nếu chương trình tự daemonize trong khi service manager cũng mong đợi theo dõi tiến trình foreground, manager có thể mất dấu tiến trình thực tế hoặc áp dụng chính sách restart sai. Cần tuân thủ kiểu khởi chạy mà service manager cấu hình.

## 12. Chẩn đoán zombie và orphan trên Linux

Các công cụ dòng lệnh giúp quan sát trạng thái tiến trình:

~~~bash
ps -eo pid,ppid,stat,etime,cmd
~~~

Một số trường thường dùng:

- `PID`: định danh tiến trình trong PID namespace đang quan sát.
- `PPID`: PID của parent hiện tại.
- `STAT`: trạng thái; `Z` biểu thị zombie.
- `ETIME`: thời gian từ khi tiến trình được tạo.
- `CMD`: tên lệnh hoặc command line.

Lọc zombie:

~~~bash
ps -eo pid,ppid,stat,cmd | awk '$3 ~ /^Z/ { print }'
~~~

Quan sát một PID:

~~~bash
ps -o pid,ppid,stat,cmd -p 1234
~~~

### 12.1. Quy trình điều tra

1. Xác định PID zombie và PPID hiện tại.
2. Kiểm tra parent còn tồn tại không.
3. Xác định chương trình nào đã tạo child và có gọi wait hay không.
4. Kiểm tra cách chương trình xử lý SIGCHLD và nhiều child kết thúc đồng thời.
5. Nếu tiến trình được reparent, xác định init hoặc subreaper đang nhận nuôi.
6. Kiểm tra log và chính sách của service manager nếu workload được quản lý như dịch vụ.
7. Sửa parent hoặc supervisor để thu nhận child đúng cách; sau đó xác minh số zombie không tiếp tục tăng.

### 12.2. Có nên kill zombie không?

Không thể kết thúc zombie bằng cách gửi SIGKILL như với tiến trình đang chạy, vì zombie đã kết thúc rồi. Gửi signal đến PID zombie không giải quyết nguyên nhân khiến bản ghi còn tồn tại.

Cách xử lý là làm cho parent thu nhận trạng thái bằng wait. Nếu parent bị lỗi hoặc không thể sửa trực tiếp, có thể cần khởi động lại parent/service theo quy trình vận hành; khi parent kết thúc, kernel sẽ reparent zombie và tiến trình nhận nuôi có thể thu nhận nó.

Không nên kill bừa tiến trình cha trên hệ thống đang chạy. Parent có thể đang quản lý nhiều workload; dừng nó có thể làm các tiến trình con trở thành orphan hoặc gây gián đoạn dịch vụ. Hãy xác định đúng service và chính sách restart trước khi can thiệp.

## 13. Windows quản lý tiến trình đã kết thúc khác Unix

Khái niệm zombie và `wait()` thường gắn với mô hình tiến trình Unix/POSIX. Windows dùng mô hình đối tượng kernel và handle, vì vậy không có trạng thái zombie tương đương theo cùng cách.

Khi một tiến trình Windows kết thúc:

- Kernel đánh dấu process object ở trạng thái signaled.
- Thread và phần lớn tài nguyên thực thi được giải phóng.
- Một tiến trình khác có handle hợp lệ có thể chờ bằng `WaitForSingleObject()` hoặc API tương ứng.
- Process object được giải phóng khi các tham chiếu/handle liên quan được đóng và không còn tham chiếu cần thiết.

Parent process có thể giữ process handle do `CreateProcess()` trả về, chờ con kết thúc rồi gọi `CloseHandle()` để giải phóng handle. Nếu không đóng handle, ứng dụng có thể làm rò rỉ handle và giữ process object tồn tại lâu hơn cần thiết.

Windows không dùng quy tắc reparent orphan sang PID 1 như Unix. Quan hệ cha-con và việc quản lý vòng đời được biểu diễn bằng process handle, process ID và các cơ chế như Job Object. Nếu muốn bảo đảm các tiến trình thuộc một workload được kết thúc cùng nhau, ứng dụng có thể dùng Job Object với chính sách phù hợp.

| Khía cạnh | Unix/POSIX | Windows |
|---|---|---|
| Thu nhận kết thúc | `wait`, `waitpid`, `waitid` | Chờ process handle, đọc exit code |
| Trạng thái zombie | Có, khi con đã kết thúc nhưng chưa được thu nhận | Không có trạng thái zombie tương đương |
| Quan hệ orphan | Kernel reparent sang subreaper/init theo nền tảng | Không áp dụng mô hình reparent PID 1 như Unix |
| Thu hồi bản ghi | Wait hoặc cơ chế tự thu hồi được hỗ trợ | Đóng các handle/tham chiếu phù hợp |
| Quản lý nhóm tiến trình | Process group, session, supervisor | Job Object và cơ chế quản lý tiến trình |

Không nên áp dụng máy móc hướng dẫn `waitpid()` của Linux cho Windows. Cần dùng đúng API và mô hình vòng đời của hệ điều hành mục tiêu.

## 14. Các lỗi lập trình thường tạo zombie

### 14.1. Tạo child nhưng không bao giờ wait

Parent gọi `fork()` nhiều lần nhưng không gọi `wait()` hoặc `waitpid()`. Khi child kết thúc, zombie tích lũy.

**Cách khắc phục:** xác định nơi sở hữu từng child và bảo đảm có đường thu nhận trạng thái, kể cả khi parent xử lý lỗi hoặc shutdown.

### 14.2. Chỉ thu nhận một child sau SIGCHLD

Nhiều child có thể kết thúc gần nhau nhưng SIGCHLD bị gộp. Nếu handler chỉ gọi wait một lần, những child còn lại vẫn có thể là zombie.

**Cách khắc phục:** sau khi nhận tín hiệu, lặp `waitpid(-1, ..., WNOHANG)` cho đến khi không còn child đã kết thúc để thu nhận.

### 14.3. Chờ sai PID và bỏ sót child khác

Parent chờ một child cụ thể trong thời gian dài, trong khi child khác đã kết thúc. Nếu ứng dụng cần quản lý nhiều child, chiến lược chờ phải phù hợp với mô hình đồng thời của nó.

**Cách khắc phục:** dùng event loop, WNOHANG hoặc một worker quản lý child để thu nhận tất cả trạng thái hoàn tất mà ứng dụng sở hữu.

### 14.4. Gọi wait trong signal handler không an toàn

Handler gọi các hàm thư viện không async-signal-safe, dùng mutex hoặc cấp phát bộ nhớ, dẫn đến deadlock hay lỗi khó tái hiện.

**Cách khắc phục:** handler chỉ đánh dấu sự kiện hoặc đánh thức event loop; thực hiện logic phức tạp trong ngữ cảnh bình thường.

### 14.5. Nghĩ rằng orphan sẽ tự kết thúc

Parent kết thúc và chương trình giả định child cũng dừng. Trên Unix, child thường tiếp tục chạy và được reparent.

**Cách khắc phục:** thiết kế tín hiệu shutdown, timeout và chính sách dừng workload rõ ràng. Nếu cần quản lý nhiều tiến trình như một nhóm, dùng process group, session, cgroup hoặc service manager phù hợp.

### 14.6. Dùng PID 1 container không có khả năng thu nhận child

Một ứng dụng được chạy trực tiếp làm PID 1 nhưng không xử lý child kết thúc. Zombie tích lũy trong PID namespace và có thể làm container gặp lỗi tạo tiến trình.

**Cách khắc phục:** ứng dụng tự xử lý wait đúng cách hoặc chạy dưới một init nhỏ có khả năng reaping và chuyển tiếp tín hiệu.

## 15. Thiết kế shutdown và giám sát tiến trình con

Một chương trình quản lý nhiều child nên có quy trình shutdown có trật tự:

1. Ngừng nhận công việc mới.
2. Gửi tín hiệu yêu cầu child dừng nhẹ nhàng, thường là SIGTERM trên Unix.
3. Chờ child trong một khoảng thời gian đã định.
4. Thu nhận những child đã kết thúc trong khi chờ.
5. Với child không dừng sau thời hạn, áp dụng chính sách cưỡng chế như SIGKILL nếu phù hợp.
6. Tiếp tục wait cho đến khi các child đã kết thúc được thu nhận.
7. Đóng các pipe, socket và tài nguyên giám sát còn lại.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A["Bắt đầu shutdown"] --> B["Ngừng nhận công việc mới"]
    B --> C["Gửi yêu cầu dừng nhẹ nhàng"]
    C --> D["Wait và thu nhận child"]
    D --> E{"Còn child đang chạy?"}
    E -->|Không| G["Đóng tài nguyên và thoát"]
    E -->|Có, chưa hết hạn| D
    E -->|Có, đã hết hạn| F["Áp dụng chính sách force-stop"]
    F --> D
~~~

Quy trình này giúp parent không bỏ lại zombie và cho child cơ hội hoàn tất cleanup. Nếu ứng dụng chỉ gọi SIGKILL rồi thoát ngay, các child có thể trở thành orphan và việc dừng chúng phụ thuộc chính sách quản lý bên ngoài.

### 15.1. Không nhầm restart với reaping

Service manager có thể khởi động lại một dịch vụ khi tiến trình chính thoát. Nhưng restart chính sách dịch vụ và thu nhận trạng thái child là hai việc liên quan nhưng khác nhau:

- Reaping giải phóng bản ghi tiến trình đã kết thúc.
- Restart tạo một tiến trình mới theo chính sách giám sát.

Một supervisor có thể làm cả hai, nhưng cấu hình restart không thay thế việc quản lý child process đúng cách bên trong ứng dụng hoặc init.

## 16. Tự kiểm tra

1. Zombie process khác orphan process như thế nào?
2. Vì sao kernel giữ lại PID và exit status sau khi child kết thúc?
3. Zombie có tiêu thụ CPU không? Nó còn giữ những thông tin gì?
4. `wait()` và `waitpid()` giải quyết vấn đề nào?
5. Vì sao `waitpid(-1, ..., WNOHANG)` thường được gọi trong vòng lặp sau SIGCHLD?
6. SIGCHLD có bảo đảm mỗi child kết thúc tạo đúng một lần handler không?
7. Vì sao không nên gọi hàm thư viện tùy ý trong signal handler?
8. Khi parent kết thúc trước child, kernel xử lý quan hệ cha-con như thế nào?
9. PID 1 và child subreaper có vai trò gì?
10. Vì sao container thường cần một init process nhỏ?
11. Service manager khác CPU scheduler ở điểm nào?
12. Có thể kill một zombie để xóa nó không? Vì sao?
13. Windows giải phóng process object theo cách nào khác Unix?
14. Vì sao shutdown cần vừa gửi tín hiệu dừng vừa thu nhận trạng thái child?

**Gợi ý trả lời:** Zombie đã kết thúc nhưng chưa được wait; orphan còn tồn tại sau khi parent kết thúc và được reparent; kernel giữ PID/status để parent thu nhận; zombie không chạy CPU nhưng giữ bản ghi tiến trình; wait thu nhận trạng thái; SIGCHLD có thể bị gộp nên phải drain mọi child đã kết thúc; signal handler cần tuân thủ async-signal-safe; kernel reparent sang subreaper hoặc init; PID 1 trong namespace nhận nuôi orphan; container init reaps child và chuyển tiếp tín hiệu; scheduler cấp CPU còn service manager quản lý vòng đời dịch vụ; zombie đã kết thúc nên phải được parent/init wait chứ không thể kill như tiến trình đang chạy; Windows dùng process handle và process object; shutdown cần dừng workload và thu nhận các tiến trình đã kết thúc.

## 17. Kết luận

Zombie và orphan mô tả hai vấn đề khác nhau trong vòng đời tiến trình. Zombie là tiến trình con đã kết thúc nhưng trạng thái của nó chưa được parent hoặc tiến trình nhận nuôi thu nhận; orphan là tiến trình còn tồn tại sau khi parent kết thúc và được kernel reparent sang subreaper hoặc init phù hợp. Kernel quản lý PID, trạng thái và reparenting, còn parent có trách nhiệm gọi wait để thu nhận child trực tiếp. Init, child subreaper và service supervisor tiếp nhận trách nhiệm đối với tiến trình được chuyển giao, đặc biệt trong PID namespace của container. Hiểu rõ các vai trò này giúp tránh zombie tích lũy, quản lý shutdown đúng cách và vận hành dịch vụ ổn định.
