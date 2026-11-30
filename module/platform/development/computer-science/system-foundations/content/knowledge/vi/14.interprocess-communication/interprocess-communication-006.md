# Tín hiệu và sự kiện: thông báo không đồng nghĩa với lưu dữ liệu

## 1. Tín hiệu và sự kiện trong giao tiếp tiến trình

Các tiến trình và luồng cần biết khi nào một điều kiện đã thay đổi: tiến trình con kết thúc, socket có dữ liệu, bộ định thời hết hạn, worker hoàn tất công việc hoặc ứng dụng cần dừng. Một cách thông báo là **tín hiệu (signal)** hoặc **sự kiện (event notification)**.

Tín hiệu và sự kiện thường chỉ cho biết một điều gì đó cần được xử lý. Chúng không nhất thiết mang toàn bộ dữ liệu của sự kiện, không bảo đảm mỗi lần phát sinh đều tạo một thông báo riêng và không tự lưu lại thông tin để xử lý sau khi tiến trình khởi động lại.

Cần phân biệt bốn khái niệm:

- **Trạng thái (state):** sự thật hiện tại mà chương trình có thể truy vấn, ví dụ số công việc đang chờ hoặc trạng thái kết nối.
- **Dữ liệu (data):** nội dung cần xử lý, ví dụ payload của một packet hoặc bản ghi công việc.
- **Thông báo (notification):** lời nhắc rằng trạng thái có thể đã thay đổi hoặc có việc cần kiểm tra.
- **Hàng đợi/lưu trữ (queue/storage):** nơi giữ payload hoặc bản ghi để consumer lấy ra sau, theo một chính sách vòng đời và độ bền cụ thể.

Một signal có thể báo rằng tiến trình con đã kết thúc; thông tin về tiến trình con vẫn phải được lấy bằng **waitpid()**. Một event loop có thể được đánh thức vì socket đọc được; dữ liệu thực tế vẫn phải được lấy bằng **recv()** hoặc API tương ứng. Một condition variable có thể đánh thức consumer; consumer vẫn phải kiểm tra predicate dùng chung dưới mutex.

Vì vậy, không nên xem một lần nhận notification là bằng chứng rằng dữ liệu đã được lưu, đã được xử lý hay không thể bị mất.

## 2. Mô hình signal của POSIX

### 2.1. Signal được tạo, pending và delivery

Một signal POSIX thường đi qua các giai đoạn:

1. **Generation:** một sự kiện tạo signal, ví dụ gọi **kill()**, **raise()**, lỗi phần cứng hoặc trạng thái của tiến trình con thay đổi.
2. **Pending:** signal đang chờ được giao, thường vì signal bị block hoặc kernel chưa giao ngay.
3. **Delivery:** signal được giao tới tiến trình hoặc luồng phù hợp.
4. **Disposition:** tiến trình thực hiện hành động đã đăng ký cho signal đó: chạy handler, bỏ qua hoặc áp dụng hành vi mặc định.

Hành vi mặc định tùy signal. Một số signal làm tiến trình kết thúc, một số tạo core dump, một số dừng hoặc tiếp tục tiến trình. Ứng dụng có thể thay đổi disposition cho nhiều signal bằng **sigaction()**.

Hai signal đặc biệt không thể bị bắt, bỏ qua hoặc block:

- **SIGKILL:** yêu cầu kernel kết thúc tiến trình.
- **SIGSTOP:** yêu cầu dừng tiến trình.

### 2.2. Process-directed và thread-directed signal

Trong chương trình đa luồng, cần phân biệt:

- **Process-directed signal:** gửi tới tiến trình, ví dụ dùng **kill(pid, sig)**. Nếu có nhiều thread không block signal đó, kernel có thể chọn một thread phù hợp để nhận.
- **Thread-directed signal:** gửi tới một thread cụ thể, ví dụ **pthread_kill()** hoặc signal đồng bộ phát sinh từ thao tác của thread đó.

Disposition của signal là thuộc tính của tiến trình, còn signal mask là thuộc tính từng thread. Mỗi thread có thể block hoặc unblock các signal khác nhau. Thread mới thường kế thừa signal mask của thread tạo nó.

Điều này quan trọng khi thiết kế server nhiều luồng: nếu muốn một thread chuyên nhận signal bằng **sigwaitinfo()**, nên block các signal liên quan trước khi tạo những thread khác để chúng kế thừa mask đã thiết lập.

### 2.3. Signal mask

Signal mask xác định signal nào đang bị block đối với thread hiện tại. Signal bị block vẫn có thể được tạo và trở thành pending; nó chưa được giao cho tới khi được unblock hoặc được nhận đồng bộ bằng API phù hợp.

Các API thường dùng:

- **sigemptyset()** và **sigfillset()**: khởi tạo tập signal.
- **sigaddset()** và **sigdelset()**: thêm hoặc xóa signal khỏi tập.
- **sigprocmask()**: thay đổi signal mask trong chương trình đơn luồng; trong chương trình đa luồng nên dùng **pthread_sigmask()**.
- **sigpending()**: truy vấn signal đang pending.
- **sigaction()**: thiết lập disposition và handler.

Không nên thay signal mask tùy tiện quanh một đoạn mã nếu không hiểu khả năng signal phát sinh trong khoảng thời gian đó. Các thao tác block/unblock phải được phối hợp với cách nhận signal và trạng thái ứng dụng.

## 3. Standard signal và real-time signal

### 3.1. Standard signal có thể bị gộp

Với standard signal, nhiều lần phát sinh cùng một signal number trong lúc signal đó đang pending thường được gộp thành một trạng thái pending duy nhất. Ví dụ, nếu **SIGUSR1** bị block rồi được gửi 5 lần trước khi unblock, chương trình không được giả định sẽ nhận đủ 5 lần.

Điều này có nghĩa standard signal phù hợp với ý nghĩa “có điều gì đó cần kiểm tra”, nhưng không phù hợp để đếm chính xác số lần sự kiện xảy ra.

Ví dụ điển hình là **SIGCHLD**: nhiều tiến trình con có thể kết thúc trong lúc parent chưa xử lý signal. Parent nên gọi **waitpid()** trong vòng lặp để thu hồi tất cả trạng thái con đã kết thúc, thay vì giả định một signal tương ứng đúng một child.

### 3.2. Real-time signal có hàng đợi

POSIX real-time signals có khả năng xếp hàng nhiều instance của cùng signal, theo giới hạn tài nguyên của hệ thống. Chúng hỗ trợ gửi kèm một giá trị nhỏ qua **sigqueue()** và có quy tắc ưu tiên/thứ tự theo chuẩn.

Tuy nhiên, real-time signal vẫn không phải message queue tổng quát:

- Số signal pending bị giới hạn bởi tài nguyên hệ thống.
- **sigqueue()** có thể thất bại khi vượt giới hạn.
- Payload đi kèm là một giá trị **sigval**, không phải buffer tùy ý.
- Không có cơ chế lưu trữ bền vững qua khi tiến trình kết thúc hoặc máy khởi động lại.
- Consumer vẫn cần xác thực và xử lý trạng thái ứng dụng.

Dùng real-time signal chỉ phù hợp khi số lượng sự kiện, payload nhỏ và chính sách khi queue đầy được xác định rõ.

### 3.3. Bảng so sánh

| Đặc điểm | Standard signal | Real-time signal |
|---|---|---|
| Nhiều lần phát sinh khi pending | Có thể bị gộp | Có thể xếp hàng nhiều instance |
| Payload | Thông tin signal cơ bản | Có thể kèm **sigval** qua **sigqueue()** |
| Giới hạn | Pending theo quy tắc signal | Có giới hạn queue/tài nguyên |
| Thứ tự | Không nên giả định thứ tự giữa các standard signal khác nhau | Có quy tắc ưu tiên và thứ tự theo POSIX |
| Độ bền | Không phải lưu trữ bền vững | Không phải lưu trữ bền vững |
| Mục tiêu | Thông báo sự kiện cần kiểm tra | Thông báo nhiều instance nhỏ trong giới hạn |

## 4. Signal handler và giới hạn async-signal-safe

### 4.1. Handler có thể ngắt luồng ở thời điểm bất kỳ

Signal handler có thể chạy bất đồng bộ, xen vào khi thread đang thực hiện một hàm thư viện. Nếu handler gọi lại hàm đang giữ trạng thái nội bộ dở dang, có thể gây deadlock hoặc làm hỏng trạng thái.

Ví dụ, **printf()** có thể đang giữ lock nội bộ của thư viện I/O khi signal tới. Nếu handler lại gọi **printf()**, thread có thể tự deadlock hoặc gặp hành vi không an toàn.

Trong handler, chỉ nên thực hiện thao tác rất nhỏ và dùng các hàm được chuẩn xác định là **async-signal-safe**. Những việc như cấp phát bộ nhớ, ghi log phức tạp, lấy mutex, truy cập container hoặc gọi API ứng dụng thường không phù hợp.

### 4.2. Dùng volatile sig_atomic_t cho cờ đơn giản

Một cách phổ biến là handler chỉ đặt cờ kiểu **volatile sig_atomic_t**:

~~~c
#include <signal.h>

static volatile sig_atomic_t stop_requested = 0;

static void handle_signal(int signo) {
    (void)signo;
    stop_requested = 1;
}
~~~

Luồng chính kiểm tra cờ ở điểm an toàn rồi thực hiện shutdown. **volatile sig_atomic_t** phù hợp cho trao đổi đơn giản giữa handler và luồng bị ngắt theo mô hình signal của C; nó không phải primitive đồng bộ tổng quát cho nhiều thread và không bảo vệ cấu trúc dữ liệu phức tạp.

Trong chương trình đa luồng, không dùng cờ này như cơ chế đồng bộ tùy ý giữa handler có thể chạy trên một worker và một thread khác đang đọc cờ. Nếu cần xử lý signal tập trung, hãy block signal ở các thread và dùng **sigwaitinfo()** hoặc **signalfd**; nếu cần đánh thức event loop, có thể dùng self-pipe với quy tắc lifetime và đồng bộ descriptor rõ ràng.

Handler không nên gọi **malloc()**, **free()**, **printf()**, **pthread_mutex_lock()** hoặc các hàm không async-signal-safe. Cũng không nên thực hiện nghiệp vụ nặng trong handler.

### 4.3. Đăng ký handler bằng sigaction()

**sigaction()** cho phép chỉ định handler, mask bổ sung và cờ hành vi:

~~~c
#include <signal.h>
#include <string.h>

static volatile sig_atomic_t stop_requested = 0;

static void handle_signal(int signo) {
    (void)signo;
    stop_requested = 1;
}

int main(void) {
    struct sigaction action;
    memset(&action, 0, sizeof action);

    action.sa_handler = handle_signal;
    sigemptyset(&action.sa_mask);
    action.sa_flags = 0;

    if (sigaction(SIGINT, &action, NULL) == -1) {
        return 1;
    }

    while (!stop_requested) {
        /* Công việc chính; cần có cách thức chờ có thể được đánh thức. */
    }

    /* Thực hiện shutdown ở luồng chính. */
    return 0;
}
~~~

Ví dụ minh họa đăng ký handler, chưa phải vòng chờ production hoàn chỉnh. Vòng lặp polling liên tục sẽ tiêu thụ CPU; ứng dụng thực tế nên kết hợp cờ với cơ chế chờ có thể được đánh thức, hoặc nhận signal đồng bộ bằng **sigwaitinfo()**/**signalfd**.

**SA_RESTART** có thể yêu cầu một số lời gọi hệ thống tự khởi động lại sau signal, nhưng không phải mọi API đều được restart và chi tiết phụ thuộc lời gọi/hệ điều hành. Chương trình vẫn cần xử lý **EINTR** khi API có thể trả về do bị signal ngắt.

### 4.4. Vì sao handler không nên làm công việc chính?

Handler nên ghi nhận sự kiện và trả quyền điều khiển về luồng bình thường. Các thao tác như đóng hàng loạt kết nối, flush file, ghi log, giải phóng object hoặc khóa nhiều mutex cần được thực hiện ở ngữ cảnh ứng dụng kiểm soát được.

    Signal arrives
         |
         v
    Minimal handler
    (set flag / wake loop)
         |
         v
    Main loop observes notification
         |
         v
    Normal shutdown or event processing

Cách này giảm nguy cơ gọi hàm không an toàn trong handler và giúp quy trình dừng có trật tự.

## 5. Nhận signal đồng bộ bằng sigwaitinfo()

### 5.1. Thay handler bằng dedicated signal thread

Một cách thường dễ quản lý trong chương trình đa luồng là block các signal cần xử lý trong mọi thread, rồi tạo một thread chuyên chờ chúng bằng **sigwait()** hoặc **sigwaitinfo()**.

Thread nhận signal đồng bộ trong luồng điều khiển bình thường, nên có thể gọi các hàm ứng dụng thông thường, miễn là vẫn tuân thủ quy tắc đồng bộ và vòng đời.

Mã giả:

~~~c
sigset_t set;
sigemptyset(&set);
sigaddset(&set, SIGINT);
sigaddset(&set, SIGTERM);

/* Block trước khi tạo worker để thread mới kế thừa signal mask. */
pthread_sigmask(SIG_BLOCK, &set, NULL);

/* Tạo signal thread. */
for (;;) {
    siginfo_t info;
    int signo = sigwaitinfo(&set, &info);

    if (signo == SIGINT || signo == SIGTERM) {
        request_graceful_shutdown();
        break;
    }
}
~~~

Đây là mã giả tập trung vào trình tự; chương trình thực tế cần kiểm tra mã lỗi của **pthread_sigmask()** và **sigwaitinfo()**, quản lý vòng đời signal thread và tránh tạo nhiều thread cùng chờ một signal nếu không có chủ đích.

### 5.2. sigwait() và sigwaitinfo()

- **sigwait()** chờ một signal trong tập và trả signal number qua tham số.
- **sigwaitinfo()** trả thêm thông tin trong **siginfo_t**, tùy nguồn phát signal.
- **sigtimedwait()** cho phép chờ với timeout.

Các API này nhận signal theo cách đồng bộ, tránh việc handler bất đồng bộ chen vào giữa một hàm thư viện. Đây thường là lựa chọn rõ ràng cho server đa luồng muốn xử lý **SIGINT**/**SIGTERM** ở một nơi tập trung.

### 5.3. Linux signalfd

Linux cung cấp **signalfd()** để nhận signal qua một file descriptor có thể theo dõi bằng **poll()**, **epoll()** hoặc event loop. Ứng dụng block các signal tương ứng rồi đọc bản ghi signal từ signalfd.

**signalfd** giúp tích hợp signal vào event loop cùng socket và timer. Nó là API Linux-specific, không phải POSIX portable. Signal mask vẫn cần được thiết lập đúng trong các thread; nếu một thread khác không block signal, signal có thể được giao theo cơ chế thông thường thay vì tới signalfd như ứng dụng dự định.

## 6. Signal chỉ thông báo; trạng thái thật nằm ở nơi khác

### 6.1. Ví dụ SIGCHLD

Khi child process thay đổi trạng thái, parent có thể nhận **SIGCHLD**. Nhưng signal không chứa toàn bộ trạng thái kết thúc của tất cả child. Parent phải gọi **waitpid()** để đọc trạng thái và thu hồi tài nguyên kernel.

Mẫu xử lý:

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <signal.h>
#include <errno.h>

static volatile sig_atomic_t child_event = 0;

static void on_sigchld(int signo) {
    (void)signo;
    child_event = 1;
}

/* Trong luồng chính, khi child_event được quan sát: */
static void reap_children(void) {
    int status;

    for (;;) {
        pid_t result = waitpid(-1, &status, WNOHANG);

        if (result > 0) {
            /* Xử lý trạng thái của child vừa được thu hồi. */
            continue;
        }
        if (result == 0) {
            /* Chưa còn child nào đã kết thúc ở thời điểm kiểm tra. */
            break;
        }
        if (result == -1 && errno == EINTR) {
            continue;
        }
        break;
    }
}
~~~

Đây là minh họa phần thu hồi child; việc cài đặt đầy đủ cần phối hợp cờ và cơ chế đánh thức main loop. Vòng lặp **waitpid()** quan trọng vì một **SIGCHLD** có thể đại diện cho nhiều child đã kết thúc trong lúc signal pending.

### 6.2. Ví dụ timer

**SIGALRM** có thể báo timer hết hạn, nhưng nếu signal bị block hoặc chương trình bận xử lý, nhiều lần hết hạn không nên được giả định sẽ tạo đủ callback riêng biệt. Với timer POSIX, có thể dùng **timer_getoverrun()** để truy vấn số lần hết hạn vượt trong một số trường hợp timer signal notification.

Nếu cần đếm chính xác tick hoặc tích hợp timer với event loop, có thể cân nhắc timerfd trên Linux hoặc timer/event API phù hợp nền tảng. Dù dùng API nào, cần phân biệt thời điểm hết hạn với việc ứng dụng đã thực hiện xong công việc tương ứng.

### 6.3. Ví dụ tín hiệu không mang payload

Một tiến trình gửi **SIGUSR1** để báo “có cấu hình mới”. Tiến trình nhận không nên suy luận rằng signal chứa cấu hình. Nó nên đọc cấu hình từ file, shared memory hoặc IPC channel đã định nghĩa, rồi kiểm tra phiên bản và tính toàn vẹn.

Nếu nhiều lần cập nhật cấu hình xảy ra trước khi tiến trình nhận xử lý signal, standard signal có thể bị gộp. Điều này vẫn ổn nếu ý nghĩa là “hãy đọc phiên bản mới nhất”. Nếu cần xử lý từng bản cập nhật, phải lưu từng bản ghi trong queue hoặc log.

## 7. Event notification và predicate dùng chung

### 7.1. Notification không phải predicate

Trong lập trình đồng thời, **predicate** là điều kiện logic mà consumer cần kiểm tra, ví dụ **queue_not_empty**, **shutdown_requested** hoặc **available_slots > 0**.

Condition variable chỉ giúp thread chờ cho tới khi có khả năng predicate thay đổi. Bản thân condition variable không lưu trạng thái predicate và không đếm số lần signal.

Mẫu đúng:

~~~c
pthread_mutex_lock(&shared->mutex);

while (!shared->queue_not_empty && !shared->shutdown) {
    pthread_cond_wait(&shared->not_empty, &shared->mutex);
}

/* Predicate đã được kiểm tra khi đang giữ mutex. */
if (shared->queue_not_empty) {
    consume_one_item(shared);
}

pthread_mutex_unlock(&shared->mutex);
~~~

Producer cập nhật predicate dưới cùng mutex rồi gọi **pthread_cond_signal()** hoặc **pthread_cond_broadcast()**. Consumer kiểm tra trong vòng **while** vì có thể có spurious wakeup hoặc một consumer khác đã lấy dữ liệu trước khi thread được đánh thức chạy lại.

### 7.2. Lost wakeup

Nếu consumer kiểm tra predicate mà không giữ mutex, producer có thể cập nhật trạng thái và phát notification đúng giữa thời điểm kiểm tra và lúc consumer bắt đầu chờ. Consumer sau đó ngủ dù dữ liệu đã sẵn sàng. Đây là lost wakeup.

Mutex và condition variable được thiết kế để phối hợp thao tác kiểm tra predicate với việc chuyển sang trạng thái chờ. Điều kiện phải được kiểm tra và cập nhật dưới cùng mutex; notification chỉ là lời nhắc để waiter kiểm tra lại điều kiện.

### 7.3. signal và broadcast

- **pthread_cond_signal()** đánh thức một waiter đang chờ.
- **pthread_cond_broadcast()** đánh thức tất cả waiter đang chờ.

Chọn API theo điều kiện nghiệp vụ. Nếu một item mới chỉ cho phép một consumer tiến hành, signal thường phù hợp. Nếu shutdown hoặc thay đổi trạng thái ảnh hưởng mọi waiter, broadcast thường cần thiết. Sau khi thức dậy, từng waiter vẫn phải kiểm tra predicate dưới mutex.

## 8. Các primitive event và counter

### 8.1. POSIX semaphore

Semaphore lưu một bộ đếm đồng bộ:

- **sem_post()** tăng bộ đếm và có thể đánh thức waiter.
- **sem_wait()** giảm bộ đếm nếu lớn hơn 0; nếu bằng 0, lời gọi chờ.
- **sem_trywait()** thử lấy token mà không chờ.
- **sem_timedwait()** chờ trong khoảng thời gian giới hạn.

Semaphore khác condition variable ở chỗ token/bộ đếm được lưu lại. Nếu **sem_post()** xảy ra trước khi consumer gọi **sem_wait()**, token vẫn còn để consumer lấy sau. Tuy nhiên, semaphore chỉ lưu số lượng token, không tự lưu payload hoặc định danh từng công việc.

Nếu mỗi lần post đại diện một công việc, payload cần nằm ở queue hoặc cấu trúc dữ liệu khác; consumer dùng semaphore để biết có thể lấy một item.

### 8.2. Linux eventfd

**eventfd()** tạo file descriptor chứa một bộ đếm 64 bit trong kernel. Tiến trình hoặc thread có thể ghi một giá trị 64 bit để tăng counter và đọc để lấy giá trị đang tích lũy. File descriptor có thể theo dõi bằng **poll()** hoặc **epoll()**.

Chế độ mặc định: một lần **read()** lấy giá trị counter hiện tại rồi đặt counter về 0. Với cờ **EFD_SEMAPHORE**, mỗi lần **read()** trả 1 và giảm counter đi 1.

Ví dụ khái niệm:

~~~c
#include <sys/eventfd.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>

int notify_fd = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC);

uint64_t one = 1;
if (notify_fd != -1) {
    ssize_t n = write(notify_fd, &one, sizeof one);
    /* Xử lý EAGAIN và lỗi khác theo chính sách. */
}
~~~

**eventfd** hữu ích để đánh thức event loop hoặc đếm số lần thông báo tích lũy. Nó không chứa payload công việc và không phải log bền vững. Nếu counter đạt giới hạn, thao tác write có thể block hoặc trả **EAGAIN** trong chế độ non-blocking; ứng dụng phải xác định cách xử lý.

### 8.3. Windows Event object

Windows cung cấp Event object có thể ở hai chế độ:

- **Auto-reset event:** một waiter được đánh thức rồi trạng thái signaled tự reset.
- **Manual-reset event:** trạng thái tiếp tục signaled cho tới khi ứng dụng reset; nhiều waiter có thể được đánh thức.

Event object biểu diễn trạng thái signaled/not-signaled, không phải một hàng đợi payload. Nhiều lần **SetEvent()** khi event đã signaled không tạo ra nhiều bản ghi riêng. Nếu cần đếm token, Windows semaphore phù hợp hơn; nếu cần payload, cần queue hoặc IPC object khác.

### 8.4. Bảng so sánh notification primitive

| Primitive | Điều được lưu | Có payload nghiệp vụ? | Nếu phát trước khi consumer chờ |
|---|---|---|---|
| POSIX condition variable | Không lưu số notification | Không | Signal có thể không còn; predicate phải giữ trạng thái |
| POSIX semaphore | Counter token | Không | Token còn để consumer lấy |
| Linux eventfd | Counter 64 bit | Chỉ số đếm | Counter tích lũy |
| Windows Event | Trạng thái signaled | Không | Auto/manual reset giữ trạng thái theo chế độ |
| Standard signal | Pending state theo signal number | Không | Có thể gộp các lần phát sinh |
| Real-time signal | Queue signal instance có giới hạn | sigval nhỏ | Instance pending được xếp hàng trong giới hạn |

Không primitive nào trong bảng tự cung cấp kho dữ liệu nghiệp vụ bền vững qua restart. Counter hoặc trạng thái event chỉ tồn tại theo vòng đời đối tượng kernel tương ứng.

## 9. Readiness notification trong lập trình mạng

### 9.1. Readiness không phải dữ liệu

Các API như **select()**, **poll()**, **epoll()** hoặc **kqueue** thông báo rằng một descriptor có thể thực hiện thao tác I/O mà không phải chờ theo điều kiện readiness tại thời điểm được báo.

Ví dụ, socket báo readable có nghĩa là có thể đọc mà không block theo trạng thái hiện tại; không có nghĩa một packet hoàn chỉnh của ứng dụng đã có sẵn. **recv()** có thể trả ít byte hơn header hoặc payload mà giao thức cần. Ứng dụng vẫn phải xử lý partial read, framing, EOF và lỗi.

Tương tự, writable thường chỉ cho biết buffer gửi có một phần dung lượng; không bảo đảm toàn bộ payload lớn sẽ được ghi trong một lần.

### 9.2. Level-triggered và edge-triggered

- **Level-triggered:** nếu điều kiện readiness vẫn đúng, hệ thống tiếp tục báo sự kiện. Ví dụ socket vẫn còn dữ liệu chưa đọc thì poll có thể tiếp tục báo readable.
- **Edge-triggered:** thông báo chủ yếu gắn với chuyển trạng thái sang ready. Với **epoll** edge-triggered, ứng dụng thường phải dùng non-blocking I/O và đọc/ghi cho tới khi gặp **EAGAIN**; nếu dừng quá sớm, dữ liệu còn lại có thể không tạo edge mới để đánh thức.

Edge-triggered có thể giảm số lần thông báo nhưng đòi hỏi xử lý trạng thái cẩn thận. Readiness event không phải bản ghi cho từng packet hay từng lần send.

### 9.3. Một sự kiện có thể đại diện nhiều dữ liệu

Một lần event loop thức dậy vì socket readable có thể đọc được nhiều packet hoặc nhiều chunk. Ngược lại, một packet lớn có thể cần nhiều lần read. Vì vậy, ứng dụng cần vòng lặp parse theo số byte thực tế nhận được.

Không nên đếm số lần callback để suy ra số packet hoặc số message. Hãy đếm message sau khi parser xác định được ranh giới ở tầng giao thức.

### 9.4. Timer và completion event

Completion-based API báo thao tác I/O đã hoàn tất; readiness-based API báo thao tác có thể tiến hành. Đây là hai mô hình khác nhau.

Với completion, ứng dụng vẫn cần đọc kết quả, số byte hoàn tất và trạng thái lỗi. Một completion notification không có nghĩa nghiệp vụ phía trên đã hoàn tất, ví dụ dữ liệu đã được commit xuống cơ sở dữ liệu.

## 10. Tích hợp signal với event loop: self-pipe và signalfd

### 10.1. Self-pipe technique

Trên POSIX, một kỹ thuật cổ điển là tạo pipe non-blocking. Signal handler chỉ ghi một byte vào đầu ghi của pipe; event loop theo dõi đầu đọc cùng các socket khác. Khi pipe readable, event loop biết có signal cần xử lý trong ngữ cảnh bình thường.

Ví dụ minh họa:

~~~c
#include <signal.h>
#include <unistd.h>
#include <errno.h>

static int signal_pipe_write_fd = -1;

static void on_sigint(int signo) {
    int saved_errno = errno;
    unsigned char byte = (unsigned char)signo;

    if (signal_pipe_write_fd != -1) {
        (void)write(signal_pipe_write_fd, &byte, 1);
    }

    errno = saved_errno;
}
~~~

Đầu ghi cần được cấu hình non-blocking trước khi cài handler. **write()** là async-signal-safe. Nếu pipe đầy, **write()** có thể trả **EAGAIN**; pipe đã đầy cũng đang readable, nên event loop đã có notification chờ xử lý. Handler phải giữ tối giản và không thực hiện thao tác I/O phức tạp.

Self-pipe chỉ chuyển tín hiệu thành một dấu hiệu đánh thức. Byte trong pipe không phải payload nghiệp vụ đầy đủ; event loop vẫn cần truy vấn trạng thái hoặc queue liên quan.

### 10.2. Linux signalfd

**signalfd** cho phép event loop đọc signal record trực tiếp từ file descriptor. Cách này tránh handler bất đồng bộ cho các signal được block và tích hợp với **epoll()**.

Cần block signal trong tất cả thread có thể nhận chúng và cấu hình đúng trước khi tạo worker. Nếu signal không bị block ở một thread khác, nó có thể được giao tới thread đó theo disposition thông thường.

### 10.3. Chọn cơ chế nào?

- Dùng handler tối giản khi cần phản ứng đơn giản và nền tảng portable.
- Dùng **sigwaitinfo()** khi muốn một thread xử lý signal đồng bộ.
- Dùng self-pipe khi cần đánh thức event loop portable trên POSIX.
- Dùng **signalfd** nếu ứng dụng Linux muốn tích hợp signal với file descriptor.
- Dùng timerfd/eventfd khi cần bộ đếm hoặc timer có thể poll trên Linux.

Không nên chọn chỉ dựa trên số dòng code. Cần xem signal mask, tính portable, semantics khi gộp, khả năng queue và chính sách lỗi.

## 11. Notification, queue và durable storage

### 11.1. Ba tầng cần phân biệt

Một thiết kế có thể có ba tầng:

    Durable log / database
       (bản ghi cần giữ)
                |
                v
       Work queue / shared state
       (payload đang chờ xử lý)
                |
                v
       Notification primitive
       (đánh thức consumer)

Notification có thể chỉ nói “queue có thể không rỗng”. Payload vẫn nằm trong queue. Khi consumer thức dậy, nó đọc queue cho tới khi hết việc hoặc đạt giới hạn batch.

Nếu chỉ dùng notification mà không lưu trạng thái công việc ở đâu khác, consumer có thể không biết cần xử lý dữ liệu nào. Nếu notification bị gộp hoặc mất trong lúc không có waiter, thông tin sự kiện có thể không được phục hồi.

### 11.2. Coalescing có thể là đặc tính mong muốn

Có những sự kiện chỉ cần biết trạng thái mới nhất:

- Cấu hình đã thay đổi.
- Giao diện cần vẽ lại.
- Socket trở nên readable.
- Có child cần được reap.
- Worker cần kiểm tra cờ shutdown.

Trong trường hợp này, gộp nhiều notification thành một có thể hiệu quả. Consumer chỉ cần đọc trạng thái mới nhất.

Ngược lại, nếu mỗi sự kiện là một giao dịch riêng như thanh toán, đơn hàng hoặc bản ghi audit, việc gộp làm mất số lượng và nội dung là không chấp nhận được. Mỗi sự kiện cần một bản ghi trong queue/log/database có vòng đời rõ.

### 11.3. Acknowledgment và retry

Nếu cần bảo đảm công việc được xử lý, queue nên giữ message cho tới khi consumer xác nhận theo semantics của hệ thống. Với at-least-once, message có thể được giao lại; consumer cần idempotency hoặc deduplication.

Signal hoặc event notification không tự cung cấp ACK, retry hay redelivery. Chúng chỉ có thể đánh thức worker để worker kiểm tra queue có cơ chế giao nhận riêng.

### 11.4. Persistence qua restart

Một signal pending, eventfd counter, condition variable notification hoặc trạng thái Windows Event không phải kho dữ liệu bền vững qua reboot. Nếu máy tắt hoặc tiến trình kết thúc, thông tin notification có thể biến mất cùng đối tượng.

Nếu yêu cầu xử lý sau restart, phải ghi công việc vào durable queue, write-ahead log hoặc database trước khi dựa vào notification để đánh thức consumer. Sau restart, consumer quét lại nguồn lưu trữ và tiếp tục từ trạng thái đã commit.

## 12. Race condition giữa trạng thái và notification

### 12.1. Cập nhật state trước, notify sau

Một producer-consumer có thể tuân theo trình tự:

1. Producer khóa mutex.
2. Producer ghi payload và cập nhật predicate **queue_not_empty**.
3. Producer phát notification hoặc signal condition variable.
4. Producer nhả mutex.
5. Consumer được đánh thức, khóa mutex và kiểm tra predicate.
6. Consumer lấy payload rồi cập nhật trạng thái queue.

Nếu notification được phát trước khi payload sẵn sàng, consumer có thể thức dậy và thấy trạng thái chưa hợp lệ. Vì vậy, cần công bố state nhất quán trước khi báo.

### 12.2. Notification có thể gộp; state phải đủ thông tin

Nếu 10 công việc được thêm vào queue nhưng chỉ một notification được quan sát, consumer vẫn có thể xử lý đủ 10 công việc nếu queue lưu đủ payload và consumer drain queue theo đúng giao thức.

Mô hình tốt là notification đánh thức consumer, còn queue/state quyết định lượng công việc. Không nên giả định một notification tương ứng một item trừ khi primitive và giao thức thực sự bảo đảm điều đó.

### 12.3. Shutdown và đánh thức waiter

Khi dừng ứng dụng, chỉ đặt cờ **shutdown = true** là chưa đủ nếu worker đang ngủ trên condition variable, semaphore hoặc I/O wait. Cần phát broadcast/post hoặc cơ chế wakeup phù hợp để waiter có cơ hội quan sát trạng thái mới.

Một giao thức shutdown cần xác định:

- Ai có quyền đặt trạng thái dừng.
- Cách đánh thức mọi worker đang chờ.
- Cách worker kết thúc công việc đang chạy.
- Cách xử lý payload còn tồn.
- Khi nào đóng descriptor và giải phóng queue.
- Có cần ghi trạng thái shutdown bền vững hay không.

## 13. Bảo mật và độ tin cậy của signal/event

Signal có thể được gửi từ tiến trình khác nếu quyền và chính sách hệ điều hành cho phép. Không nên xem việc nhận **SIGUSR1** hoặc một event là bằng chứng rằng nguồn gửi đáng tin cậy.

Các nguyên tắc:

- Xác định quyền và danh tính của bên có thể gửi signal hoặc mở event object.
- Không dùng signal number làm cơ chế truyền dữ liệu nhạy cảm.
- Kiểm tra trạng thái thực tế trước khi hành động.
- Chống lặp thao tác bằng state machine hoặc idempotency nếu notification có thể lặp.
- Giới hạn tốc độ xử lý notification để tránh CPU exhaustion.
- Không để signal handler gọi hàm không async-signal-safe.
- Kiểm tra lỗi **sigqueue()**, **write()**, **sem_post()** và các API tương ứng.
- Ghi log trạng thái xử lý trong ngữ cảnh an toàn, không log phức tạp từ handler.

Notification giả hoặc lặp có thể gây từ chối dịch vụ nếu mỗi lần nhận kích hoạt công việc tốn kém. Consumer nên kiểm tra predicate, xác thực payload ở nguồn dữ liệu và áp dụng rate limit.

## 14. Quan sát và gỡ lỗi

Các chỉ số hữu ích tùy primitive:

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Signal | Số signal nhận, pending, lỗi gửi | Có bị gộp hoặc gửi vượt giới hạn không? |
| Queue | Queue depth, enqueue/dequeue rate | Payload còn tồn ở đâu? |
| Event loop | Số wakeup, event batch, thời gian xử lý | Có wakeup quá nhiều hoặc xử lý thiếu dữ liệu không? |
| Semaphore/eventfd | Counter, số lần wait/post, EAGAIN | Có mất cân bằng token hoặc counter tăng bất thường không? |
| Condition variable | Số waiter, số lần wakeup, predicate | Có spurious wakeup, lost wakeup hoặc waiter không được đánh thức không? |
| Độ bền | Commit position, ACK, retry, replay | Công việc có thể phục hồi sau restart không? |
| Latency | Thời gian từ enqueue tới xử lý | Consumer có bị đánh thức chậm hoặc queue bị nghẽn không? |

Khi điều tra “mất event”, hãy kiểm tra riêng ba lớp: sự kiện có được tạo không, notification có được giao không, và dữ liệu/trạng thái cần xử lý có còn tồn tại không. Ba câu hỏi này thường dẫn tới nguyên nhân khác nhau.

## 15. Khi nào dùng signal, event, semaphore hay message queue?

| Nhu cầu | Cơ chế thường phù hợp | Lý do |
|---|---|---|
| Yêu cầu tiến trình dừng | **SIGTERM** rồi shutdown có trật tự | Signal là thông báo điều khiển đơn giản |
| Phát hiện child thay đổi trạng thái | **SIGCHLD** + vòng lặp **waitpid()** | Signal nhắc parent truy vấn trạng thái kernel |
| Đếm token/công việc đang chờ | Semaphore hoặc counter | Bộ đếm giữ số lượng token |
| Đánh thức event loop Linux | **eventfd**, **signalfd**, **timerfd** | File descriptor tích hợp với poll/epoll |
| Chờ predicate dùng chung | Mutex + condition variable | State được kiểm tra dưới mutex |
| Truyền payload từng message | Message queue hoặc socket message-oriented | Giữ ranh giới và nội dung từng message |
| Ghi nhận mọi giao dịch cần phục hồi | Durable queue, log hoặc database | Lưu payload và trạng thái qua restart |
| Theo dõi socket sẵn sàng | **poll**, **epoll**, **kqueue**, IOCP | Báo trạng thái I/O, ứng dụng tự đọc/ghi dữ liệu |

Không có một primitive phù hợp cho mọi tình huống. Hãy chọn theo điều cần lưu: một cờ trạng thái, một bộ đếm, một predicate, một payload hay một bản ghi bền vững.

## 16. Những nhầm lẫn thường gặp

**“Mỗi signal tương ứng một sự kiện.”** Standard signal có thể bị gộp khi pending. Nếu cần đếm từng sự kiện, dùng counter hoặc queue phù hợp.

**“Nhận SIGCHLD nghĩa là biết child nào kết thúc.”** Signal chỉ báo trạng thái có thể đã thay đổi; parent cần **waitpid()** để truy vấn và thu hồi từng child.

**“Condition variable lưu notification cho waiter đến sau.”** Không. Signal khi không có waiter không được lưu thành token; predicate phải giữ trạng thái và được kiểm tra dưới mutex.

**“Semaphore chứa payload.”** Semaphore chỉ giữ counter token. Payload cần nằm trong queue hoặc vùng dữ liệu khác.

**“Socket readable nghĩa là nhận được một message đầy đủ.”** Readiness chỉ báo thao tác đọc có thể tiến hành; giao thức stream vẫn cần framing và xử lý partial read.

**“Một lần event loop callback tương ứng một packet.”** Một callback có thể đọc nhiều packet hoặc chỉ một phần packet. Phải đếm ở tầng parser.

**“eventfd là durable event log.”** eventfd chỉ giữ counter trong vòng đời đối tượng kernel; nó không lưu bản ghi nghiệp vụ qua restart.

**“Handler có thể gọi printf hoặc khóa mutex.”** Handler chạy bất đồng bộ và chỉ được gọi các hàm async-signal-safe. Hãy chuyển việc xử lý sang luồng bình thường.

**“Notification bị mất thì dữ liệu chắc chắn mất.”** Nếu payload đã được lưu trong queue hoặc durable log, consumer có thể khôi phục bằng cách kiểm tra trạng thái và drain queue. Notification và payload có vòng đời khác nhau.

## 17. Kết nối với nền tảng hệ thống máy tính

Signal và event notification kết nối nhiều chủ đề:

- **Tiến trình và luồng:** signal mask, signal delivery và thread scheduling quyết định thread nào nhận thông báo.
- **Hệ điều hành:** kernel quản lý pending signal, file descriptor, semaphore, event object và trạng thái I/O.
- **Đồng bộ:** mutex, condition variable, semaphore và atomic operation bảo vệ state/predicate.
- **Mạng:** readiness notification đánh thức event loop; socket API mới lấy payload thực tế.
- **Bộ nhớ:** notification thường tách khỏi vùng lưu dữ liệu; shared state phải có memory ordering và lifetime rõ ràng.
- **Hệ phân tán:** message queue, durable log, ACK và retry cần thiết khi thông tin phải tồn tại qua lỗi tiến trình hoặc máy.
- **Quan sát hệ thống:** correlation ID, queue depth, event counter và latency giúp phân biệt notification với công việc thực tế.

Khi thiết kế cơ chế thông báo, hãy hỏi: notification biểu thị điều kiện nào, có thể bị gộp hay lặp không, payload nằm ở đâu, consumer truy vấn trạng thái nào, điều gì xảy ra nếu consumer chưa chờ hoặc đang restart, và có cần phục hồi mọi sự kiện sau lỗi hay không. Trả lời rõ các câu hỏi này giúp chọn đúng primitive và tránh nhầm một lần được đánh thức với việc dữ liệu đã được lưu hoặc xử lý.

