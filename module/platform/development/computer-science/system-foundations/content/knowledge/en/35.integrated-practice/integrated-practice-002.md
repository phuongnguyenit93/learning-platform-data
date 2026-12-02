# Quan sát cây tiến trình, luồng, chuyển ngữ cảnh và tín hiệu kết thúc

Khi một ứng dụng đang chạy, hệ điều hành phải theo dõi tiến trình nào được tạo ra, tiến trình nào đang chờ, luồng nào đang sử dụng CPU và khi nào một công việc kết thúc. Các khái niệm này liên hệ trực tiếp với nhau: tiến trình có thể tạo tiến trình con và nhiều luồng; bộ lập lịch luân phiên CPU giữa các luồng; còn tín hiệu cho phép yêu cầu một tiến trình phản ứng hoặc kết thúc.

Bài thực hành này kết nối bốn góc nhìn: **cây tiến trình**, **luồng (thread)**, **chuyển ngữ cảnh (context switch)** và **tín hiệu kết thúc (termination signal)**. Người học sẽ dùng công cụ dòng lệnh Linux để quan sát tiến trình thật, chạy một chương trình nhiều luồng, đọc bộ đếm chuyển ngữ cảnh và gửi tín hiệu có kiểm soát.

Bài thuộc chương **Thực hành tích hợp** trong lộ trình nền tảng hệ thống máy tính. Mục tiêu là biết đặt câu hỏi, chọn đúng công cụ quan sát, giải thích kết quả và dọn dẹp tiến trình thử nghiệm an toàn.

## 1. Mục tiêu và môi trường thực hành

Sau khi hoàn thành, người học có thể:

- Đọc quan hệ PID, PPID và dựng cây tiến trình.
- Phân biệt tiến trình với luồng và quan sát các TID trong một tiến trình.
- Giải thích vì sao bộ lập lịch thực hiện context switch và phân biệt chuyển ngữ cảnh tự nguyện với không tự nguyện.
- Đọc trạng thái tiến trình, bộ đếm chuyển ngữ cảnh và các dấu hiệu chờ.
- Gửi SIGTERM, quan sát quá trình kết thúc và giải thích vai trò của wait/waitpid, zombie và SIGCHLD.

Các ví dụ dùng Linux hoặc môi trường tương thích POSIX, Bash và procps. Một số lệnh như pstree, pidstat và perf cần được cài riêng. Trên Windows, có thể dùng WSL hoặc một máy Linux thử nghiệm để thực hiện các bước này; tên công cụ và cách hiển thị có thể khác.

**Nguyên tắc an toàn:** chỉ gửi tín hiệu tới PID do chính bạn tạo trong bài thực hành. Luôn kiểm tra PID trước khi dùng kill. Không gửi tín hiệu tới PID hệ thống, tiến trình người dùng khác hoặc PID lấy từ một ví dụ cũ.

## 2. Phân biệt chương trình, tiến trình và luồng

**Chương trình** là tệp chứa mã và dữ liệu có thể được nạp để thực thi. **Tiến trình (process)** là một thực thể đang chạy của chương trình, có không gian địa chỉ và các tài nguyên được hệ điều hành quản lý. Một tiến trình có thể chứa một hoặc nhiều **luồng (thread)** thực thi.

| Khái niệm | Ý nghĩa | Ví dụ thông tin cần quan sát |
|---|---|---|
| Chương trình | Mã và dữ liệu lưu trong tệp | Đường dẫn executable |
| Tiến trình | Thực thể chạy với tài nguyên và trạng thái riêng | PID, PPID, trạng thái, không gian địa chỉ |
| Luồng | Đơn vị thực thi nằm trong tiến trình | TID/LWP, trạng thái, stack, thanh ghi |
| Tiến trình cha | Tiến trình tạo ra tiến trình khác | PPID của tiến trình con |
| Tiến trình con | Tiến trình được tạo từ một tiến trình khác | PID riêng và PPID trỏ về cha |

Trên Linux, các luồng của cùng một tiến trình thường chia sẻ không gian địa chỉ, mã, dữ liệu, file descriptor và nhiều tài nguyên tiến trình. Mỗi luồng vẫn có ngăn xếp, thanh ghi, bộ đếm chương trình và trạng thái lập lịch riêng. Mỗi luồng Linux được kernel biểu diễn bằng một task có TID riêng; các luồng trong cùng nhóm có chung TGID, thường tương ứng PID mà ứng dụng nhìn thấy.

Điều này giải thích vì sao một tiến trình có thể có một PID nhưng nhiều TID. Khi quan sát bằng ps hoặc /proc, cần biết cột đang hiển thị PID/TGID hay LWP/TID.

## 3. Quan sát cây tiến trình

Linux gán cho mỗi tiến trình một PID (Process ID) và ghi nhận PID của tiến trình cha trong PPID (Parent Process ID). Quan hệ cha-con hình thành một cây tiến trình trong phạm vi PID namespace đang quan sát.

### Bước 1: xem danh sách tiến trình

~~~bash
ps -eo pid,ppid,pgid,sid,stat,comm --sort=ppid
~~~

Ý nghĩa các cột:

- PID: mã tiến trình.
- PPID: mã tiến trình cha.
- PGID: mã nhóm tiến trình.
- SID: mã phiên (session).
- STAT: trạng thái và một số cờ bổ sung.
- COMMAND: tên lệnh.

### Bước 2: hiển thị dạng cây

~~~bash
ps -eo pid,ppid,stat,comm --forest
pstree -ap
~~~

ps với tùy chọn forest thụt lề theo quan hệ tiến trình; pstree biểu diễn quan hệ cha-con thành cây dễ đọc. Nếu pstree chưa được cài, dùng ps --forest.

### Bước 3: xem một tiến trình cụ thể

Lệnh sau lấy PID của shell hiện tại:

~~~bash
echo "Shell PID: $$"
ps -p "$$" -o pid,ppid,pgid,sid,stat,etime,cmd
cat "/proc/$$/status"
~~~

Trong /proc/PID/status, chú ý các trường Name, State, Tgid, Pid, PPid và Threads. Trường Threads cho biết số luồng hiện có của tiến trình. /proc là giao diện thông tin kernel; nội dung và trường có thể thay đổi theo phiên bản Linux.

### Bài quan sát

1. Chạy ps --forest và tìm shell đang dùng.
2. Ghi lại PID và PPID của shell.
3. Dùng pstree -ap để xem các tiến trình tổ tiên và tiến trình con.
4. So sánh PPID của một tiến trình con với PID của tiến trình cha.
5. Chạy lại lệnh sau vài giây và quan sát tiến trình ngắn hạn xuất hiện rồi biến mất.

Không phải mọi tiến trình nhìn thấy đều là con trực tiếp của shell. Nhiều tiến trình hệ thống được tạo từ dịch vụ quản lý hoặc tiến trình cha khác. Khi tiến trình cha kết thúc, tiến trình con mồ côi có thể được nhận nuôi bởi init hoặc một subreaper tùy hệ thống.

## 4. Tạo một cây tiến trình thử nghiệm có kiểm soát

Có thể tạo một tiến trình shell làm cha và một tiến trình sleep làm con. Chạy đoạn sau trong terminal Bash:

~~~bash
bash -c 'sleep 120 & wait' &
PARENT=$!
echo "Parent PID: $PARENT"
ps -o pid,ppid,pgid,stat,cmd -p "$PARENT" --ppid "$PARENT"
pstree -ap "$PARENT"
~~~

Trong đó:

- Dấu & chạy lệnh Bash ở nền.
- Biến đặc biệt $! chứa PID của công việc nền vừa khởi chạy.
- Bash tạo tiến trình sleep làm con rồi chờ nó bằng wait.
- pstree hiển thị tiến trình cha và nhánh con trong lúc chúng còn chạy.

**Dọn dẹp ngay sau khi quan sát:**

~~~bash
pkill -TERM -P "$PARENT" 2>/dev/null
kill -TERM "$PARENT" 2>/dev/null
wait "$PARENT" 2>/dev/null
~~~

pkill -P chỉ nhắm tới tiến trình con trực tiếp của PID đã lưu; kill gửi SIGTERM tới tiến trình cha; wait thu nhận trạng thái kết thúc của công việc nền trong shell hiện tại. Kiểm tra lại bằng ps -p "$PARENT" và bảo đảm tiến trình thử nghiệm đã kết thúc. Nếu lệnh tạo tiến trình không thành công, không dùng lại một giá trị PID cũ.

Ví dụ này chỉ tạo một nhánh đơn giản. Một ứng dụng thực tế có thể tạo nhiều thế hệ tiến trình con, và các tiến trình có thể kết thúc theo thứ tự khác nhau.

## 5. Quan sát luồng trong một tiến trình

Một tiến trình nhiều luồng có một PID/TGID chung nhưng mỗi luồng có TID/LWP riêng. Để quan sát, có thể viết chương trình C tạo nhiều pthread.

Tạo tệp threads.c:

~~~c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <unistd.h>

static void *worker(void *arg) {
    long id = (long)(intptr_t)arg;
    long tid = syscall(SYS_gettid);
    printf("worker %ld: pid=%ld tid=%ld\n",
           id, (long)getpid(), tid);
    fflush(stdout);
    sleep(30);
    return NULL;
}

int main(void) {
    pthread_t threads[3];

    printf("main: pid=%ld tid=%ld\n",
           (long)getpid(), syscall(SYS_gettid));
    fflush(stdout);

    for (long i = 0; i < 3; ++i) {
        int rc = pthread_create(&threads[i], NULL, worker, (void *)(intptr_t)i);
        if (rc != 0) {
            fprintf(stderr, "pthread_create failed: %d\n", rc);
            return 1;
        }
    }

    for (int i = 0; i < 3; ++i)
        pthread_join(threads[i], NULL);

    return 0;
}
~~~

Biên dịch và chạy:

~~~bash
gcc -Wall -Wextra -pthread threads.c -o threads
./threads &
PID=$!
sleep 1
~~~

Chương trình tạo ba luồng worker ngoài luồng main. Các luồng ngủ trong 30 giây để có đủ thời gian quan sát; sau đó main chờ từng luồng bằng pthread_join và tiến trình kết thúc.

### Xem các TID

~~~bash
ps -L -p "$PID" -o pid,lwp,psr,stat,comm
ls "/proc/$PID/task"
~~~

Cột LWP trong ví dụ là TID của từng luồng trên Linux. Thư mục /proc/PID/task chứa một thư mục cho mỗi TID của tiến trình. Các TID này chia sẻ cùng TGID nhưng có trạng thái thực thi riêng.

Có thể quan sát trực tiếp bằng:

~~~bash
top -H -p "$PID"
~~~

Tùy chọn -H hiển thị luồng riêng lẻ thay vì chỉ tổng hợp theo tiến trình. Nhấn q để thoát top.

Khi quan sát xong, kết thúc chương trình thử nghiệm:

~~~bash
kill -TERM "$PID"
wait "$PID"
~~~

Trong ví dụ này, SIGTERM có hành động mặc định là kết thúc tiến trình; các luồng thuộc tiến trình sẽ kết thúc cùng. Với một tiến trình bị kết thúc bởi SIGTERM theo hành động mặc định, Bash thường báo trạng thái wait là 143 (128 + số tín hiệu 15); đây là quy ước của shell. Nếu chương trình đang chạy ở terminal tương tác, có thể dùng Ctrl+C để gửi SIGINT tới nhóm tiến trình foreground của terminal.

## 6. Quan sát trạng thái tiến trình và luồng

Linux hiển thị các trạng thái thường gặp qua ps:

| Ký hiệu | Trạng thái | Ý nghĩa khái quát |
|---|---|---|
| R | Running/Runnable | Đang chạy hoặc sẵn sàng được cấp CPU |
| S | Interruptible sleep | Đang ngủ có thể bị đánh thức bởi sự kiện hoặc tín hiệu |
| D | Uninterruptible sleep | Đang chờ không ngắt được theo trạng thái kernel, thường liên quan I/O |
| T | Stopped | Đang bị dừng bởi tín hiệu hoặc cơ chế điều khiển |
| Z | Zombie | Đã kết thúc nhưng chưa được cha thu nhận trạng thái |
| I | Idle kernel thread | Trạng thái idle của một số kernel thread |

Một tiến trình sleep 30 giây thường xuất hiện ở trạng thái S. Trạng thái R không có nghĩa CPU luôn thực thi đúng tại thời điểm lấy mẫu; nó có thể đang runnable và chờ bộ lập lịch. Trạng thái D thường gặp khi luồng đợi I/O hoặc một sự kiện kernel không thể ngắt theo cách thông thường.

Quan sát tiến trình:

~~~bash
ps -p "$PID" -o pid,ppid,stat,etime,cmd
~~~

Quan sát một luồng:

~~~bash
ps -L -p "$PID" -o pid,lwp,stat,psr,comm
~~~

Trạng thái là ảnh chụp tại thời điểm lệnh chạy. Một luồng có thể chuyển qua R, S hoặc trạng thái khác rất nhanh, nên một lần chạy ps không thể mô tả toàn bộ lịch sử hoạt động.

## 7. Chuyển ngữ cảnh là gì?

**Context switch** (chuyển ngữ cảnh) là quá trình kernel ngừng thực thi một luồng và chuyển CPU sang luồng khác. Để luồng cũ có thể tiếp tục sau này, kernel lưu trạng thái cần thiết như thanh ghi, bộ đếm chương trình, stack và thông tin lập lịch. Khi chuyển sang luồng mới, kernel khôi phục trạng thái của luồng đó.

Context switch có thể xảy ra khi:

- Luồng hiện tại bị chặn để chờ I/O, mutex, semaphore hoặc sự kiện.
- Luồng gọi sleep, yield hoặc chờ một tiến trình/luồng khác.
- Hết quantum hoặc có luồng ưu tiên cao hơn cần chạy.
- CPU xử lý ngắt và sau đó bộ lập lịch chọn luồng khác để tiếp tục.

~~~mermaid
sequenceDiagram
    participant CPU as CPU
    participant A as Luồng A
    participant K as Kernel / Scheduler
    participant B as Luồng B
    CPU->>A: Thực thi A
    A->>K: A bị chặn hoặc bị preempt
    K->>K: Lưu context A
    K->>K: Chọn B và khôi phục context B
    K->>B: Chuyển quyền thực thi
    CPU->>B: Thực thi B
~~~

Chuyển ngữ cảnh không phải lúc nào cũng đồng nghĩa chuyển sang tiến trình khác. Chuyển từ một luồng sang luồng khác trong cùng tiến trình cũng là context switch. Tuy nhiên, chuyển giữa hai tiến trình có thể cần thay đổi không gian địa chỉ và trạng thái quản lý bộ nhớ, nên chi phí có thể khác.

Context switch có chi phí: lưu/khôi phục trạng thái, chạy mã kernel, ảnh hưởng cache và TLB, cùng các tác động khác tới pipeline CPU. Chi phí thực tế phụ thuộc CPU, kernel, loại chuyển đổi và mức độ dữ liệu được giữ nóng trong cache.

## 8. Chuyển ngữ cảnh tự nguyện và không tự nguyện

Linux cung cấp bộ đếm:

- **voluntary context switches:** luồng tự nhường CPU hoặc bị chặn vì chờ tài nguyên/sự kiện.
- **nonvoluntary context switches:** luồng bị bộ lập lịch lấy CPU khỏi nó, ví dụ do hết thời gian hoặc bị luồng khác ưu tiên hơn.

Có thể xem bộ đếm của tiến trình:

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
~~~

Hoặc xem theo từng luồng:

~~~bash
for f in /proc/"$PID"/task/*/status; do
    echo "$f"
    grep -E 'Name|Pid|Tgid|voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "$f"
done
~~~

Một luồng chờ sleep hoặc I/O thường tạo voluntary switch khi nó nhường CPU. Một luồng tính toán liên tục có thể bị preempt và tăng nonvoluntary switch. Tuy nhiên, bộ đếm là thống kê của kernel; không nên suy ra nguyên nhân chính xác chỉ từ một con số. Cần kết hợp trạng thái, trace, tải CPU và thông tin I/O.

### Đo sự thay đổi bộ đếm

Đọc bộ đếm trước và sau một khoảng chạy để xem mức tăng:

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
sleep 2
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
~~~

Nếu tiến trình đã kết thúc, đường dẫn /proc/PID sẽ không còn tồn tại. Vì vậy cần lấy mẫu khi PID vẫn còn sống.

Nếu đã cài sysstat, có thể quan sát theo chu kỳ:

~~~bash
pidstat -w -p "$PID" 1 5
~~~

pidstat -w báo số lần chuyển ngữ cảnh tự nguyện và không tự nguyện trong mỗi khoảng lấy mẫu. Ví dụ trên lấy năm mẫu, mỗi mẫu cách nhau một giây. Tùy phiên bản, tên cột có thể là cswch/s và nvcswch/s.

## 9. Tín hiệu trong Linux và cách kết thúc tiến trình

**Signal** là cơ chế thông báo bất đồng bộ để yêu cầu một tiến trình hoặc luồng phản ứng với một sự kiện. Tín hiệu có thể do terminal, kernel, tiến trình khác hoặc chính tiến trình tạo ra.

Một số tín hiệu thường gặp:

| Tín hiệu | Số phổ biến trên Linux | Hành động mặc định / ý nghĩa |
|---|---:|---|
| SIGINT | 2 | Kết thúc tiến trình |
| SIGTERM | 15 | Kết thúc tiến trình |
| SIGKILL | 9 | Buộc kết thúc, không thể bắt hoặc bỏ qua |
| SIGSTOP | 19 trên nhiều kiến trúc Linux | Dừng tiến trình, không thể bắt hoặc bỏ qua |
| SIGCONT | 18 trên nhiều kiến trúc Linux | Tiếp tục tiến trình đang dừng |
| SIGCHLD | 17 trên nhiều kiến trúc Linux | Mặc định bỏ qua; kernel dùng tín hiệu để thông báo cha khi trạng thái con thay đổi |

Số tín hiệu có thể khác giữa các kiến trúc Unix-like; nên dùng tên tín hiệu thay vì hard-code số khi viết script. Hành động mặc định của một số tín hiệu là kết thúc, một số khác là dừng, tiếp tục hoặc bỏ qua.

### SIGTERM: yêu cầu kết thúc có cơ hội dọn dẹp

SIGTERM là yêu cầu kết thúc thông thường. Tiến trình có thể cài handler để đóng tệp, ghi dữ liệu, giải phóng tài nguyên hoặc hoàn tất một thao tác đang diễn ra trước khi thoát. Nếu không có handler, hành động mặc định là kết thúc.

~~~bash
kill -TERM "$PID"
~~~

### SIGKILL: kết thúc không thể xử lý

SIGKILL kết thúc tiến trình mà không cho chương trình cơ hội chạy handler hoặc dọn dẹp. Không thể bắt, chặn hoặc bỏ qua SIGKILL. Chỉ nên dùng khi tiến trình không phản hồi với yêu cầu kết thúc thông thường và đã xác minh đúng PID.

~~~bash
kill -KILL "$PID"
~~~

Không nên dùng SIGKILL làm lựa chọn đầu tiên. Việc kết thúc đột ngột có thể làm mất dữ liệu chưa ghi, bỏ qua cleanup và để lại trạng thái cần phục hồi ở dịch vụ phụ thuộc.

### SIGINT và Ctrl+C

Khi nhấn Ctrl+C trong terminal, terminal thường gửi SIGINT tới nhóm tiến trình foreground. Đây là cơ chế tương tác thường dùng để yêu cầu chương trình dừng. Ứng dụng có thể bắt SIGINT để xử lý việc dừng có trật tự.

## 10. Thực hành gửi SIGTERM và quan sát kết thúc

Tạo một tiến trình Bash có trap để ghi nhận SIGTERM:

~~~bash
bash -c 'trap "echo received SIGTERM; exit 0" TERM; echo "ready pid=$$"; while :; do sleep 1; done' &
PID=$!
echo "PID=$PID"
~~~

Gửi yêu cầu kết thúc:

~~~bash
kill -TERM "$PID"
wait "$PID"
echo "exit status=$?"
~~~

Trap trong Bash chạy khi shell nhận SIGTERM và gọi exit. Trong thực tế, handler cần ngắn gọn, tránh gọi các thao tác không an toàn trong ngữ cảnh tín hiệu của ngôn ngữ hoặc runtime tương ứng. Với chương trình C/POSIX, cần tuân thủ danh sách async-signal-safe khi viết signal handler.

Nếu tiến trình chưa kết thúc ngay, kiểm tra PID và trạng thái trước khi quyết định bước tiếp theo:

~~~bash
ps -p "$PID" -o pid,ppid,stat,cmd
~~~

Không tiếp tục gửi tín hiệu nếu PID đã biến mất; hệ điều hành có thể tái sử dụng PID cho một tiến trình khác sau này.

## 11. Kết thúc tiến trình, wait và zombie

Khi một tiến trình kết thúc, kernel lưu lại một phần thông tin như trạng thái thoát để tiến trình cha có thể thu nhận. Trên Unix-like, cha dùng wait hoặc waitpid để lấy trạng thái con. Khi trạng thái đã được thu nhận, kernel có thể giải phóng mục tiến trình còn lại.

Nếu tiến trình con đã kết thúc nhưng cha chưa gọi wait, nó có thể ở trạng thái **zombie** (STAT Z). Zombie không còn thực thi và không chiếm CPU như một tiến trình đang chạy, nhưng vẫn giữ một mục trong bảng tiến trình để cha đọc trạng thái thoát.

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Exited: exit hoặc signal
    Exited --> Zombie: cha chưa wait
    Zombie --> Reaped: cha gọi wait/waitpid
    Reaped --> [*]
~~~

Nếu cha kết thúc trước, tiến trình con trở thành orphan và được nhận nuôi bởi init hoặc một tiến trình subreaper. Tiến trình được nhận nuôi sẽ có một tiến trình cha mới chịu trách nhiệm thu nhận trạng thái khi nó kết thúc.

### Mã C minh họa fork và waitpid

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t child = fork();

    if (child < 0) {
        perror("fork");
        return 1;
    }

    if (child == 0) {
        printf("child: pid=%ld ppid=%ld\n",
               (long)getpid(), (long)getppid());
        fflush(stdout);
        _exit(7);
    }

    int status = 0;
    if (waitpid(child, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status))
        printf("child exit code=%d\n", WEXITSTATUS(status));
    else if (WIFSIGNALED(status))
        printf("child killed by signal=%d\n", WTERMSIG(status));

    return 0;
}
~~~

fork tạo tiến trình con. Giá trị trả về bằng 0 trong tiến trình con và bằng PID con trong tiến trình cha. waitpid chờ đúng tiến trình con và thu nhận trạng thái. _exit kết thúc tiến trình con mà không chạy lại các handler hoặc flush buffer thư viện C như exit.

## 12. SIGCHLD và xử lý nhiều tiến trình con

Khi tiến trình con kết thúc hoặc thay đổi trạng thái, kernel có thể gửi SIGCHLD tới tiến trình cha. Cha có thể xử lý tín hiệu này và gọi waitpid để thu nhận một hoặc nhiều trạng thái con đã kết thúc.

Một lưu ý quan trọng: tín hiệu chuẩn như SIGCHLD có thể bị gộp; không nên giả định mỗi tiến trình con kết thúc luôn tương ứng đúng một lần handler được gọi. Trong handler hoặc vòng lặp xử lý sự kiện, chương trình thường gọi waitpid với WNOHANG lặp lại cho tới khi không còn con nào có trạng thái cần thu nhận.

Nếu cha không thu nhận trạng thái con, zombie có thể tồn tại. Một chương trình máy chủ tạo nhiều tiến trình con mà quên wait có thể tích lũy nhiều zombie và làm cạn tài nguyên bảng tiến trình.

Trên Linux/POSIX, nếu cha chủ động đặt disposition của SIGCHLD thành SIG_IGN hoặc dùng tùy chọn SA_NOCLDWAIT, hệ thống có thể tự thu nhận trạng thái con và không giữ zombie theo cách thông thường. Điều này khác với disposition mặc định của SIGCHLD là bỏ qua tín hiệu: cần phân biệt bỏ qua thông báo với yêu cầu tự động thu nhận tiến trình con.

## 13. Signal process-directed và thread-directed

Trong tiến trình nhiều luồng, tín hiệu có thể được gửi tới toàn tiến trình hoặc tới một luồng cụ thể:

- **Process-directed signal:** gửi tới tiến trình, ví dụ kill với PID của tiến trình. Kernel chọn một luồng phù hợp để nhận tín hiệu theo quy tắc mask và trạng thái luồng.
- **Thread-directed signal:** nhắm tới một luồng cụ thể, ví dụ qua pthread_kill hoặc cơ chế tgkill trên Linux.
- **Synchronous signal:** thường phát sinh do chính luồng thực hiện thao tác gây lỗi, như truy cập bộ nhớ không hợp lệ; tín hiệu gắn với luồng gây ra lỗi.

Signal mask được quản lý theo từng luồng. Vì thế, trong ứng dụng nhiều luồng, cần thiết kế rõ luồng nào nhận và xử lý tín hiệu. Một mẫu thường dùng là chặn tín hiệu ở các worker thread và để một luồng điều phối nhận tín hiệu rồi phát lệnh dừng có kiểm soát.

Khi gửi SIGTERM tới PID của một tiến trình đa luồng, hành động mặc định là kết thúc toàn bộ tiến trình và các luồng thuộc nó. Không nên nhầm việc gửi tín hiệu process-directed với việc chỉ kết thúc một worker thread.

## 14. Thực hành tích hợp: tạo, quan sát và dọn dẹp

Thực hiện bài lab theo thứ tự dưới đây. Mỗi bước ghi lại PID/TID và trạng thái để so sánh.

### Phần A — Cây tiến trình

~~~bash
echo "shell=$$"
ps -eo pid,ppid,stat,comm --forest
pstree -ap "$$"
~~~

Ghi lại một tiến trình con của shell và xác nhận PPID của nó.

### Phần B — Luồng

Biên dịch chương trình pthread ở mục 5, chạy nền và lấy PID:

~~~bash
./threads &
PID=$!
sleep 1
ps -L -p "$PID" -o pid,lwp,stat,psr,comm
cat "/proc/$PID/status"
~~~

Đếm số thư mục trong /proc/PID/task và đối chiếu với số luồng trong trường Threads. Chương trình mẫu có một luồng main và ba worker, nên trong lúc tất cả còn tồn tại thường quan sát được bốn TID.

### Phần C — Chuyển ngữ cảnh

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "/proc/$PID/status"
pidstat -w -p "$PID" 1 5
~~~

Quan sát năm chu kỳ lấy mẫu. Chương trình mẫu có các luồng sleep nên có thể thấy voluntary context switch khi chúng chờ. Nếu công cụ không có sẵn, đọc bộ đếm trong /proc là đủ cho phần quan sát cơ bản.

### Phần D — Tín hiệu kết thúc

~~~bash
kill -TERM "$PID"
wait "$PID"
echo "exit status=$?"
~~~

Xác nhận tiến trình đã biến mất:

~~~bash
ps -p "$PID" -o pid,ppid,stat,cmd
~~~

Nếu đã kết thúc, ps không hiển thị tiến trình. Nếu chương trình đã tự kết thúc sau 30 giây, kết quả đó cũng hợp lệ. Không dùng PID đã cũ để gửi thêm tín hiệu.

## 15. Bảng quan sát và câu hỏi phân tích

Ghi kết quả thực tế vào bảng sau:

| Nội dung | Kết quả cần ghi |
|---|---|
| PID của shell thực hành | Giá trị từ $$ |
| PID và PPID của tiến trình thử nghiệm | Quan sát bằng ps |
| Số TID trong chương trình pthread | Đếm /proc/PID/task |
| Trạng thái của các luồng khi sleep | Quan sát cột STAT |
| Voluntary context switches | Bộ đếm trước và sau |
| Nonvoluntary context switches | Bộ đếm trước và sau |
| Tín hiệu gửi để kết thúc | SIGTERM |
| Trạng thái sau wait | Exit status hoặc trạng thái kết thúc |

Trả lời các câu hỏi:

1. Vì sao một tiến trình có một PID nhưng lại có nhiều TID?
2. PPID cho biết quan hệ nào? Điều gì xảy ra với tiến trình con khi cha kết thúc?
3. Vì sao luồng đang sleep có thể tăng voluntary context switches?
4. Một luồng tính toán liên tục bị bộ lập lịch lấy CPU có thể làm tăng bộ đếm nào?
5. Vì sao TLB và cache có thể bị ảnh hưởng khi chuyển giữa hai tiến trình khác nhau?
6. SIGTERM khác SIGKILL ở khả năng xử lý và dọn dẹp như thế nào?
7. Vì sao tiến trình zombie không còn chạy nhưng vẫn xuất hiện trong ps?
8. Tại sao phải gọi wait hoặc waitpid sau khi tiến trình con kết thúc?

## 16. Cách diễn giải kết quả và giới hạn đo

Một lần chạy ps chỉ là ảnh chụp trạng thái. Để hiểu tiến trình hoạt động theo thời gian, cần lấy mẫu lặp lại hoặc dùng tracing. Bộ đếm context switch tích lũy từ lúc tiến trình/luồng được tạo hoặc từ mốc kernel quản lý; muốn so sánh cần lấy hai mẫu và tính phần tăng.

Không nên kết luận rằng nhiều context switch luôn là xấu. Một máy chủ I/O-bound có thể chuyển ngữ cảnh thường xuyên vì các luồng chủ động chờ thiết bị, trong khi CPU vẫn được sử dụng hiệu quả để chạy công việc khác. Một workload compute-bound có ít context switch nhưng có thể chiếm CPU liên tục. Cần xét latency, throughput, CPU utilization, queueing và loại workload.

Chuyển giữa hai luồng cùng tiến trình có thể giữ lại một phần không gian địa chỉ và dữ liệu cache. Chuyển giữa hai tiến trình có thể thay đổi không gian địa chỉ, ảnh hưởng TLB và cache, nhưng chi phí chính xác phụ thuộc kiến trúc và cơ chế như PCID/ASID. Không có một hệ số cố định cho mọi context switch.

Tín hiệu cũng không phải cơ chế truyền dữ liệu tùy ý. Signal phù hợp cho thông báo sự kiện nhỏ và điều khiển vòng đời; giao tiếp dữ liệu giữa tiến trình thường dùng pipe, socket, shared memory hoặc message queue.

## 17. Lỗi thường gặp khi thực hành

1. **Nhầm PID với TID:** dùng PID để nhận diện tiến trình, còn TID/LWP để phân biệt luồng trên Linux.
2. **Cho rằng PPID luôn giữ nguyên:** tiến trình mồ côi có thể được nhận nuôi khi cha kết thúc.
3. **Coi R là chắc chắn đang chạy trên CPU:** R có thể là runnable nhưng đang chờ được lập lịch.
4. **Cho rằng context switch chỉ xảy ra giữa tiến trình:** chuyển giữa các luồng cũng có thể cần context switch.
5. **Đồng nhất voluntary switch với I/O wait:** luồng có thể tự nhường CPU vì nhiều loại sự kiện khác.
6. **Cho rằng SIGTERM chắc chắn kết thúc ngay:** chương trình có thể bắt tín hiệu và trì hoãn hoặc từ chối kết thúc.
7. **Dùng SIGKILL quá sớm:** làm mất cơ hội dọn dẹp tài nguyên.
8. **Quên wait:** để lại zombie khi tiến trình con đã kết thúc mà cha chưa thu nhận trạng thái.
9. **Dùng lại PID cũ:** PID có thể được hệ điều hành tái sử dụng sau khi tiến trình kết thúc.
10. **Chỉ nhìn một lần lấy mẫu:** trạng thái và bộ đếm thay đổi theo thời gian; cần quan sát lặp lại.

## 18. Ghi nhớ

Cây tiến trình mô tả quan hệ cha-con thông qua PID và PPID. Một tiến trình có thể chứa nhiều luồng; trên Linux, các luồng chia sẻ TGID nhưng có TID riêng. Bộ lập lịch thực hiện context switch để CPU chuyển giữa các luồng, lưu và khôi phục trạng thái. Voluntary switch thường gắn với việc luồng tự chờ hoặc nhường CPU; nonvoluntary switch thường gắn với việc bị preempt.

SIGTERM là yêu cầu kết thúc có thể được xử lý để dọn dẹp; SIGKILL buộc kết thúc và không thể bắt. Khi tiến trình con kết thúc, cha cần wait/waitpid để thu nhận trạng thái; nếu chưa thu nhận, con có thể ở trạng thái zombie. Kết hợp ps, pstree, /proc, pidstat và quan sát tín hiệu giúp liên hệ cấu trúc tiến trình, lập lịch CPU và vòng đời tiến trình trong một hệ điều hành thực tế.
