# Xử lý tác vụ được giao qua getDelegatedTask và phối hợp I/O không chặn

## 1. Bối cảnh và mục tiêu

`SSLEngine` xử lý TLS theo mô hình do ứng dụng điều khiển. Ứng dụng gọi `wrap()` để tạo TLS bytes gửi đi, gọi `unwrap()` để giải mã TLS bytes nhận vào, đồng thời tự quản lý socket, buffer và tiến trình handshake.

Trong một số bước handshake, engine cần thực hiện công việc không nên chạy trên thread I/O, ví dụ kiểm tra chuỗi chứng thư, gọi trust manager hoặc key manager, hay các xử lý mật mã và chính sách của provider. `SSLEngine.getDelegatedTask()` cung cấp các `Runnable` mà ứng dụng phải thực thi khi trạng thái handshake là `NEED_TASK`.

Nếu ứng dụng chạy delegated task trực tiếp trên thread đang điều phối `Selector`, một tác vụ chậm có thể làm ngừng xử lý mọi kết nối khác trên event loop. Mô hình non-blocking thường đưa các task sang worker executor, tạm dừng thao tác `wrap()/unwrap()` trên engine đó, rồi đánh thức selector khi task hoàn tất.

Bài học tập trung vào API `SSLEngine` có từ Java 5 và cách phối hợp với `SocketChannel`, `Selector` và `ExecutorService`. Nguyên tắc tách công việc TLS khỏi event loop vẫn hữu ích trong Java hiện đại; hệ thống production cần chạy trên JDK còn được duy trì và cấu hình TLS theo chính sách hiện hành.

Sau bài học, bạn có thể:

- Nhận biết `NEED_TASK` và lấy task bằng `getDelegatedTask()`.
- Thực thi task trên worker thread thay vì chặn selector thread.
- Chờ toàn bộ delegated task hoàn tất trước khi gọi tiếp `wrap()/unwrap()`.
- Dùng completion queue và `Selector.wakeup()` để trả quyền điều khiển về event loop.
- Phối hợp `NEED_WRAP`, `NEED_UNWRAP`, `NEED_TASK` và I/O non-blocking.
- Giữ lại network bytes chưa gửi khi task đang chạy.
- Quản lý executor có giới hạn, lỗi task, timeout và backpressure.
- Bảo đảm một kết nối không bị nhiều thread thao tác engine đồng thời.

## 2. HandshakeStatus và delegated task

Sau mỗi lần gọi `wrap()` hoặc `unwrap()`, kết quả `SSLEngineResult` cung cấp:

- `getStatus()`: trạng thái xử lý buffer, như `OK`, `BUFFER_UNDERFLOW`, `BUFFER_OVERFLOW` hoặc `CLOSED`.
- `getHandshakeStatus()`: bước handshake tiếp theo cần ứng dụng phối hợp.
- `bytesConsumed()`: số byte nguồn đã tiêu thụ.
- `bytesProduced()`: số byte đích đã tạo.

Các trạng thái handshake có trong API Java 5:

| Trạng thái | Ý nghĩa và hành động |
| --- | --- |
| `NEED_WRAP` | Gọi `wrap()` để tạo TLS handshake bytes rồi gửi qua socket. |
| `NEED_UNWRAP` | Chờ network input và gọi `unwrap()` khi có dữ liệu. |
| `NEED_TASK` | Lấy và thực thi delegated task trước khi gọi tiếp `wrap()/unwrap()`. |
| `FINISHED` | Handshake vừa hoàn tất; trạng thái này được báo trong kết quả wrap/unwrap. |
| `NOT_HANDSHAKING` | Engine hiện không ở bước handshake; có thể xử lý application data theo trạng thái kết nối. |

`FINISHED` là trạng thái chuyển tiếp được quan sát trong `SSLEngineResult` khi một thao tác vừa hoàn tất handshake; không nên chờ `engine.getHandshakeStatus()` luôn trả về FINISHED. Sau khi hoàn tất, lời gọi lấy trạng thái engine thường cho biết `NOT_HANDSHAKING`.

`NEED_TASK` có nghĩa ứng dụng phải lấy task do engine giao và chạy chúng. Không gọi thêm `wrap()` hoặc `unwrap()` trên cùng engine cho đến khi các task cần thiết đã chạy xong. Việc chỉ lấy task mà không chạy sẽ khiến handshake không thể tiến triển.

## 3. getDelegatedTask trả về điều gì?

Chữ ký:

~~~java
public abstract Runnable getDelegatedTask()
~~~

Mỗi lần gọi có thể trả về một task hoặc `null` khi không còn task nào được cung cấp tại thời điểm đó. Khi engine báo `NEED_TASK`, ứng dụng thường lấy liên tiếp cho đến khi nhận `null`:

~~~java
List<Runnable> tasks = new ArrayList<Runnable>();
Runnable task;

while ((task = engine.getDelegatedTask()) != null) {
    tasks.add(task);
}
~~~

Các task là công việc do TLS provider tạo ra; ứng dụng không cần biết chi tiết nội bộ. Chúng có thể thực hiện kiểm tra chứng thư, quyết định tin cậy hoặc thao tác liên quan đến khóa. Không tự thay thế task bằng logic riêng và không bỏ qua chúng.

Nếu trạng thái là `NEED_TASK` nhưng không lấy được task nào, không lặp vô hạn hoặc tiếp tục gọi wrap/unwrap để thử vận may. Ghi nhận trạng thái bất thường, kiểm tra provider/runtime và kết thúc kết nối theo chính sách an toàn.

## 4. Vì sao không chạy delegated task trên selector thread?

Một selector thread thường chịu trách nhiệm cho nhiều kết nối. Nếu thread đó chạy một task có thể chờ I/O, truy cập kho chứng thư chậm hoặc thực hiện phép tính tốn thời gian, tất cả key khác trên event loop bị trì hoãn.

~~~text
Không nên:

Selector thread
  ├─ xử lý connection A
  ├─ chạy delegated task A (chậm)
  │      |
  │      +-- event loop bị chặn
  ├─ không xử lý connection B
  └─ không xử lý connection C

Nên:

Selector thread                 Worker executor
  ├─ lấy delegated task A  ----> chạy task A
  ├─ tiếp tục connection B       |
  ├─ tiếp tục connection C       |
  └─ nhận completion <---------- task A hoàn tất
      và tiếp tục engine A
~~~

Thread điều phối nên làm các thao tác ngắn: lấy task, cập nhật trạng thái kết nối, quản lý interest ops và xử lý completion. Worker thread chạy delegated task; sau đó thông báo kết quả về selector thread.

Không gọi `Future.get()` hoặc `Thread.join()` trên selector thread để chờ task. Việc chờ đồng bộ sẽ biến I/O non-blocking thành luồng xử lý bị chặn.

## 5. Mô hình trạng thái cho mỗi kết nối

Một kết nối TLS non-blocking thường giữ:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `engine` | SSLEngine của riêng kết nối. |
| `netIn` | TLS bytes đọc từ socket, chờ unwrap hoặc còn dư sau underflow. |
| `netOut` | TLS bytes đã tạo, chờ socket gửi hết. |
| `appIn` / `appOut` | Plaintext nhận vào và chờ gửi đi. |
| `delegatedTaskPending` | Đang có worker thực thi task; chưa được gọi tiếp wrap/unwrap. |
| `closed` | Kết nối đã kết thúc hoặc bị loại khỏi event loop. |
| `SelectionKey` | Interest ops hiện tại của channel. |

Mỗi engine và các buffer thuộc về một kết nối. Thông thường selector thread là chủ sở hữu duy nhất của engine và buffer; worker chỉ chạy các delegated Runnable do engine cung cấp. Trong lúc worker thực thi task, selector thread không gọi thêm phương thức engine cho kết nối đó.

## 6. Lấy tất cả task và chuyển sang worker executor

Ví dụ dưới đây minh họa phần điều phối. `Connection`, `failConnection()` và các hàm quản lý selector là thành phần của ứng dụng:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.RejectedExecutionException;

public void dispatchDelegatedTasks(final Connection connection) {
    final List<Runnable> tasks = new ArrayList<Runnable>();
    Runnable task;

    while ((task = connection.engine.getDelegatedTask()) != null) {
        tasks.add(task);
    }

    if (tasks.isEmpty()) {
        failConnection(connection,
                new IllegalStateException("NEED_TASK without delegated task"));
        return;
    }

    connection.delegatedTaskPending = true;
    updateInterestOps(connection);

    try {
        taskExecutor.execute(new Runnable() {
            public void run() {
                Throwable failure = null;
                try {
                    for (int i = 0; i < tasks.size(); i++) {
                        tasks.get(i).run();
                    }
                } catch (RuntimeException e) {
                    failure = e;
                } catch (Error e) {
                    failure = e;
                } finally {
                    completions.offer(
                            new TaskCompletion(connection, failure));
                    selector.wakeup();
                }

                if (failure instanceof Error) {
                    throw (Error) failure;
                }
            }
        });
    } catch (RejectedExecutionException e) {
        connection.delegatedTaskPending = false;
        failConnection(connection, e);
    }
}
~~~

Ý nghĩa:

1. Selector thread lấy toàn bộ task hiện có bằng `getDelegatedTask()`.
2. Đánh dấu kết nối đang chờ task để event loop không gọi thêm wrap/unwrap.
3. Một worker job chạy các task tuần tự theo thứ tự lấy được; mỗi kết nối chỉ có một job task đang xử lý tại thời điểm này.
4. Trong `finally`, worker đưa completion vào queue và gọi `selector.wakeup()`.
5. Nếu executor từ chối nhận việc, kết nối được đưa vào nhánh lỗi ngay trên selector thread.

Chạy tuần tự các task của cùng một lần dispatch là lựa chọn bảo thủ, giúp thứ tự và vòng đời dễ kiểm soát. Các kết nối khác vẫn có thể dùng worker khác song song.

Đoạn code giả định các lớp và field sau được ứng dụng khai báo: `Connection.engine`, `Connection.delegatedTaskPending`, `taskExecutor`, `completions`, `selector`, `updateInterestOps()` và `failConnection()`. Worker không sửa `SelectionKey` hoặc buffer của kết nối.

## 7. Completion queue và Selector.wakeup()

Worker không nên tự điều khiển event loop hoặc gọi các thao tác TLS tiếp theo. Nó chỉ gửi kết quả về một queue thread-safe:

~~~java
import java.util.concurrent.ConcurrentLinkedQueue;

private final ConcurrentLinkedQueue<TaskCompletion> completions =
        new ConcurrentLinkedQueue<TaskCompletion>();

private static final class TaskCompletion {
    final Connection connection;
    final Throwable failure;

    TaskCompletion(Connection connection, Throwable failure) {
        this.connection = connection;
        this.failure = failure;
    }
}
~~~

Selector thread rút completion và tiếp tục xử lý:

~~~java
private void processTaskCompletions() {
    TaskCompletion completion;
    while ((completion = completions.poll()) != null) {
        Connection connection = completion.connection;

        if (connection.closed) {
            continue;
        }

        connection.delegatedTaskPending = false;

        if (completion.failure != null) {
            failConnection(connection, completion.failure);
            continue;
        }

        // Chỉ selector thread tiếp tục gọi engine và cập nhật key.
        driveConnection(connection);
    }
}
~~~

`ConcurrentLinkedQueue` và `Selector.wakeup()` có từ Java 5. Queue truyền kết quả từ worker về selector; `wakeup()` làm selector đang chờ được đánh thức để xử lý queue sớm hơn.

Worker chỉ đưa completion vào queue. Không sửa `SelectionKey.interestOps()`, không gọi `wrap()/unwrap()` và không thao tác trực tiếp với buffer kết nối. Cách này giữ quyền sở hữu trạng thái kết nối ở một thread.

Trong ứng dụng có thể đóng kết nối trong lúc task còn chạy. Completion cần kiểm tra kết nối đã đóng hoặc generation/token của phiên kết nối để bỏ qua kết quả cũ; không hồi sinh một kết nối đã bị hủy.

## 8. Phối hợp interest ops khi task đang chạy

Với `SocketChannel` non-blocking:

- `OP_READ` cho biết channel có thể đọc dữ liệu mạng.
- `OP_WRITE` cho biết channel có thể ghi dữ liệu đang chờ.

Khi delegated task đang chạy, engine chưa được gọi tiếp. Có thể tạm bỏ `OP_READ` để selector không liên tục báo dữ liệu mà ứng dụng chưa thể unwrap. Tuy nhiên, nếu `netOut` đã chứa TLS bytes được tạo từ thao tác trước, vẫn có thể tiếp tục gửi các byte đó; thao tác socket write không gọi engine.

Quy tắc interest ops:

| Điều kiện | Interest ops nên duy trì |
| --- | --- |
| Đang chờ delegated task, `netOut` còn byte | Giữ `OP_WRITE`; bỏ `OP_READ` trong lúc chờ task. |
| Đang chờ delegated task, `netOut` rỗng | Tạm bỏ cả `OP_READ` và `OP_WRITE`; worker sẽ wake selector khi xong. |
| Engine cần `NEED_UNWRAP` | Bật `OP_READ`. |
| Có TLS bytes chờ gửi trong `netOut` | Bật `OP_WRITE`. |
| Không có dữ liệu chờ gửi | Tắt `OP_WRITE` để tránh busy loop. |
| Handshake hoàn tất và kết nối nhận application data | Bật `OP_READ` theo trạng thái đọc của ứng dụng. |

Không giữ `OP_WRITE` liên tục chỉ vì channel thường writable. Nếu không có byte chờ gửi, selector có thể trả về ngay lập tức lặp đi lặp lại và tiêu thụ CPU.

### 8.1. Khung event loop

Đoạn dưới đây cho thấy nơi xử lý completion và selected key. Các hàm `readNetIn()`, `flushNetOut()`, `driveConnection()` và `processTaskCompletions()` là các bước đã mô tả ở những phần khác:

~~~java
while (running) {
    selector.select();
    processTaskCompletions();

    Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();
    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove();

        if (!key.isValid()) {
            continue;
        }

        Connection connection = (Connection) key.attachment();
        if (connection.closed) {
            continue;
        }

        if (connection.delegatedTaskPending) {
            // Chỉ flush TLS bytes đã tạo trước đó; không gọi engine.
            if (key.isWritable()) {
                flushNetOut(connection);
            }
            continue;
        }

        if (key.isReadable()) {
            readNetIn(connection);
        }

        if (!connection.closed && key.isValid()
                && key.isWritable()) {
            flushNetOut(connection);
        }

        if (!connection.closed && !connection.delegatedTaskPending) {
            driveConnection(connection);
        }
    }
}
~~~

Khi `readNetIn()` hoặc `driveConnection()` nhận được `NEED_TASK`, chúng gọi `dispatchDelegatedTasks()` và đặt cờ pending. Phần cuối vòng lặp vì vậy không tiếp tục gọi engine. Khi worker hoàn tất, `Selector.wakeup()` làm `select()` trả về; completion được xử lý trước các key tiếp theo.

Đoạn này là khung điều phối, không phải một TLS server hoàn chỉnh. Ứng dụng vẫn cần xử lý đăng ký channel, connect/accept, EOF, close_notify, buffer underflow/overflow, handshake deadline và parser của giao thức ứng dụng.

## 9. Vòng đời handshake không chặn

Ứng dụng thường gọi `engine.beginHandshake()` khi bắt đầu handshake chủ động, sau đó điều khiển theo `engine.getHandshakeStatus()` và trạng thái trả về từ mỗi thao tác.

| Handshake status | Hành động của event loop |
| --- | --- |
| `NEED_WRAP` | Nếu `netOut` đang có dữ liệu, gửi trước. Khi buffer rỗng, gọi wrap với buffer plaintext rỗng để tạo handshake bytes. |
| `NEED_UNWRAP` | Nếu `netIn` có dữ liệu, gọi unwrap; nếu thiếu dữ liệu, đăng ký `OP_READ` và chờ socket. |
| `NEED_TASK` | Lấy delegated tasks, chuyển sang executor và tạm dừng wrap/unwrap cho engine đó. |
| `NOT_HANDSHAKING` | Handshake hiện không yêu cầu bước điều khiển; xử lý application data theo giao thức. |

`FINISHED` được nhận diện qua `SSLEngineResult.getHandshakeStatus()` của thao tác vừa hoàn tất handshake. Sau đó event loop cập nhật trạng thái kết nối và có thể chuyển sang application data.

### 9.1. NEED_WRAP: tạo TLS bytes rồi gửi

Handshake có thể cần engine gửi dữ liệu ngay cả khi ứng dụng chưa có plaintext:

~~~java
ByteBuffer empty = ByteBuffer.allocate(0);
SSLEngineResult result = engine.wrap(empty, netOut);
~~~

`netOut` nhận TLS bytes. Flip buffer để socket đọc và đăng ký `OP_WRITE` nếu chưa gửi hết. Nếu kết quả báo `NEED_TASK`, có thể dispatch task ngay sau khi ghi nhận output; trong lúc worker chạy, event loop vẫn được phép flush các TLS bytes đã tạo trước đó nhưng không gọi thêm wrap/unwrap.

### 9.2. NEED_UNWRAP: chờ TLS bytes từ peer

Nếu `netIn` đang có dữ liệu, flip rồi gọi unwrap. Khi kết quả là `BUFFER_UNDERFLOW`, compact để giữ byte record chưa đầy đủ và chờ `OP_READ`. Khi socket đọc thêm, nối dữ liệu mới vào phần trống rồi unwrap lại.

Nếu unwrap tạo plaintext, đưa dữ liệu sang parser ứng dụng; nếu kết quả chuyển sang `NEED_TASK`, dừng thao tác engine và dispatch task. Không giả định mọi lần unwrap đều tạo application data; handshake messages và alert cũng đi qua network buffer.

### 9.3. NEED_TASK: dừng engine cho đến khi completion

Khi trạng thái hoặc kết quả báo `NEED_TASK`:

1. Lấy task cho tới khi `getDelegatedTask()` trả null.
2. Đánh dấu `delegatedTaskPending`.
3. Không gọi thêm `wrap()/unwrap()` trên engine này.
4. Worker chạy task và gửi completion về queue.
5. Selector wakeup, nhận completion, kiểm tra lỗi và bỏ cờ pending.
6. Đọc lại `engine.getHandshakeStatus()` rồi tiếp tục state machine.

Không giả định task hoàn tất ngay hoặc luôn thành công. Việc hoàn thành delegated task chỉ cho phép engine tiếp tục; handshake vẫn có thể yêu cầu thêm network I/O hoặc task khác.

## 10. Không làm mất netOut khi task được dispatch

Một kết quả wrap/unwrap có thể đã tạo TLS bytes trước khi event loop nhận ra trạng thái cần delegated task. Những byte đã tạo vẫn phải được gửi đúng thứ tự.

Khi task đang chạy:

- Không gọi thêm wrap để ghi vào `netOut`.
- Không clear hoặc ghi đè buffer đang chứa TLS bytes chưa gửi.
- Có thể tiếp tục flush `netOut` bằng socket write.
- Nếu socket chỉ ghi một phần, giữ phần còn lại và duy trì `OP_WRITE`.
- Sau khi task hoàn tất, chỉ tiếp tục engine khi dữ liệu output trước đó được quản lý đúng.

Ví dụ flush non-blocking:

~~~java
private void flushNetOut(Connection connection) throws IOException {
    ByteBuffer netOut = connection.netOut;

    while (netOut.hasRemaining()) {
        int written = connection.channel.write(netOut);
        if (written == 0) {
            break;
        }
    }

    if (netOut.hasRemaining()) {
        enableWriteInterest(connection);
    } else {
        netOut.clear();
        disableWriteInterest(connection);
    }
}
~~~

Đoạn ví dụ giả định `netOut` đang ở read mode sau khi đã flip. Khi gửi hết, clear đưa buffer về write mode để lần wrap tiếp theo sử dụng. Nếu còn byte, giữ nguyên read mode và chờ writable event; không clear buffer.

Nếu thiết kế dùng `compact()` sau flush thay cho `clear()`, cần bảo đảm buffer đang ở đúng mode và không còn byte chưa gửi. Chọn một quy ước nhất quán cho toàn bộ event loop.

## 11. Executor có giới hạn và backpressure

Không nên dùng một executor không giới hạn cho delegated task từ các kết nối không tin cậy. Kẻ tấn công có thể mở nhiều handshake đồng thời, làm queue phình to hoặc chiếm hết worker.

Java 5 đã có `ThreadPoolExecutor` và `ArrayBlockingQueue`:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor taskExecutor = new ThreadPoolExecutor(
        2,                  // core pool size
        8,                  // maximum pool size
        60L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(128));
~~~

Queue có giới hạn giúp ứng dụng có điểm kiểm soát tải. Cấu hình thực tế cần dựa trên số kết nối, thời gian kiểm tra chứng thư, CPU, I/O của trust/key manager và ngân sách tài nguyên.

Với chính sách mặc định `AbortPolicy`, executor ném `RejectedExecutionException` khi không nhận thêm việc. Không chạy task bị từ chối ngay trên selector thread như fallback vì hành động đó tái tạo vấn đề blocking. Có thể từ chối handshake/kết thúc kết nối hoặc áp dụng admission control trước khi nhận thêm kết nối.

Không mặc định `Executors.newFixedThreadPool()` luôn phù hợp cho tải không tin cậy; factory này dùng queue không giới hạn. Chọn executor có queue hữu hạn và theo dõi số task đang chạy, queue depth, rejection và thời gian hoàn tất.

## 12. Lỗi delegated task và timeout handshake

Các lỗi cần xử lý:

| Tình huống | Hướng xử lý |
| --- | --- |
| Task ném RuntimeException | Đưa lỗi về selector qua completion và kết thúc kết nối theo chính sách. |
| Task ném Error | Ghi nhận completion trong finally; không tiếp tục dùng engine có trạng thái không chắc chắn. |
| Executor từ chối task | Không block selector; fail connection hoặc từ chối handshake mới. |
| Task chạy quá lâu | Áp dụng handshake deadline và giới hạn worker; khi hết hạn, đóng kết nối và loại engine khỏi sử dụng. |
| Kết nối đóng trước khi task xong | Bỏ qua completion cũ; không tiếp tục I/O hoặc tái sử dụng state. |
| Task hoàn tất nhưng handshake vẫn cần dữ liệu | Quay lại state machine và chờ OP_READ/NEED_WRAP theo trạng thái mới. |

Đặt timeout cho toàn bộ handshake, không chỉ cho một lần socket read. Một peer có thể gửi dữ liệu chậm hoặc giữ kết nối ở trạng thái handshake lâu để chiếm tài nguyên.

Nếu timeout xảy ra trong lúc delegated task còn chạy, đóng channel và đánh dấu connection đã retired. Không gọi tiếp phương thức engine từ selector trong khi task vẫn đang thao tác nội bộ; worker có thể hoàn tất muộn và completion phải bị bỏ qua. Không tái sử dụng cùng engine cho kết nối khác.

## 13. Quyền sở hữu thread và trạng thái kết nối

Một quy tắc dễ kiểm soát:

- Selector thread sở hữu `SSLEngine`, `SelectionKey` và bốn buffer của kết nối.
- Worker chỉ thực thi các `Runnable` delegated task.
- Worker gửi completion qua queue rồi gọi `Selector.wakeup()`.
- Selector thread là nơi duy nhất cập nhật interest ops và tiếp tục state machine.
- Trong lúc delegated task đang chạy, selector không gọi wrap/unwrap hoặc các thao tác engine khác trên kết nối đó.

Không chia sẻ một `SSLEngine` cho nhiều kết nối. Không gọi wrap/unwrap từ cả selector thread và worker tùy thời điểm mà không có một cơ chế sở hữu rõ ràng. Việc delegated task chạy trên worker là một phần hợp đồng của API; ứng dụng phải bảo đảm không có thao tác engine cạnh tranh với task đó.

Nếu nhiều thread có thể đóng kết nối, hãy chuyển yêu cầu đóng về event loop qua queue hoặc dùng một cơ chế đồng bộ có quy tắc rõ ràng. Không để callback worker và selector cùng sửa field/buffer kết nối một cách tùy tiện.

## 14. Các trạng thái bổ sung trên JDK mới

Các ví dụ và tên trạng thái cơ bản ở trên bám theo API Java 5. JDK mới có thể bổ sung trạng thái handshake hoặc hành vi cho các phiên bản TLS mới; ví dụ `NEED_UNWRAP_AGAIN` xuất hiện ở các runtime mới hơn Java 5.

Khi chạy trên JDK hiện đại:

- Đọc tài liệu `SSLEngineResult.HandshakeStatus` của đúng runtime triển khai.
- Xử lý đầy đủ các trạng thái được runtime hỗ trợ, không mặc định enum chỉ có các giá trị Java 5.
- Không tham chiếu trực tiếp constant mới hơn nếu source/binary phải tương thích Java 5.
- Kiểm thử state machine với TLS version và provider được triển khai thực tế.

API `SSLEngine` có từ Java 5 không có nghĩa runtime Java 5 cũ là nền tảng TLS production phù hợp hiện nay. Hãy dùng JDK được duy trì và cấu hình protocol/cipher theo tiêu chuẩn bảo mật hiện hành của hệ thống; không bật giao thức hoặc cipher suite đã lỗi thời chỉ để tương thích ví dụ cũ.

## 15. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `NEED_TASK` chỉ là thông tin tham khảo. | Ứng dụng phải thực thi delegated task trước khi tiếp tục wrap/unwrap. |
| `getDelegatedTask()` trả một task duy nhất cho mọi handshake. | Có thể có nhiều task; lấy cho đến khi trả null. |
| Chạy task trên selector thread là nhanh nhất. | Task chậm có thể chặn mọi kết nối do selector quản lý. |
| Có thể gọi wrap/unwrap trong khi task đang chạy. | Phải chờ delegated task hoàn tất trước thao tác engine tiếp theo. |
| Worker nên tự sửa SelectionKey. | Completion nên quay về selector; event loop quản lý interest ops. |
| Task hoàn tất nghĩa handshake đã hoàn tất. | Engine có thể còn cần NEED_WRAP, NEED_UNWRAP hoặc NEED_TASK khác. |
| Khi task pending phải bỏ netOut. | TLS bytes đã tạo vẫn phải được gửi đúng thứ tự; giữ buffer và có thể tiếp tục flush. |
| Có thể chờ Future.get() trên selector. | Việc chờ block event loop; dùng completion queue và wakeup. |
| Queue delegated task không cần giới hạn. | Handshake từ nhiều peer có thể làm cạn worker/heap; cần bounded queue và admission control. |
| Executor từ chối thì chạy task ngay trên selector. | Fallback đó làm selector bị block; xử lý rejection bằng chính sách từ chối/đóng kết nối. |
| Timeout task xong có thể tái sử dụng engine. | Task có thể còn chạy; retire engine và bỏ completion muộn. |
| Java 5 và JDK hiện đại có đúng cùng tập HandshakeStatus. | Runtime mới có thể thêm trạng thái; kiểm thử theo JDK/provider đích. |

## 16. Bài tập tự kiểm tra

**Câu 1.** Khi `SSLEngine` báo `NEED_TASK`, ứng dụng phải làm gì?

**Đáp án:** Lấy delegated task bằng getDelegatedTask(), thực thi tất cả task và chờ chúng hoàn tất trước khi gọi tiếp wrap/unwrap.

**Câu 2.** Vì sao không chạy task trên selector thread?

**Đáp án:** Task có thể tốn thời gian hoặc chờ tài nguyên; nó sẽ chặn event loop và làm chậm các kết nối khác.

**Câu 3.** Worker nên thông báo hoàn tất cho selector bằng cách nào?

**Đáp án:** Đưa kết quả vào concurrent completion queue rồi gọi Selector.wakeup().

**Câu 4.** Trong lúc task đang chạy, có được gửi TLS bytes đã nằm trong netOut không?

**Đáp án:** Có thể tiếp tục socket write các byte đã được tạo; không được gọi thêm wrap/unwrap trên engine đó cho đến khi task hoàn tất.

**Câu 5.** Vì sao executor cần queue có giới hạn?

**Đáp án:** Để kiểm soát tài nguyên và backpressure khi nhiều handshake đồng thời yêu cầu delegated task.

**Câu 6.** Khi executor từ chối task, có nên chạy task trên selector làm fallback không?

**Đáp án:** Không. Nên từ chối hoặc đóng kết nối theo chính sách, tránh block selector.

**Câu 7.** Sau khi task hoàn tất, có thể giả định handshake đã xong không?

**Đáp án:** Không. Phải đọc lại handshake status và tiếp tục NEED_WRAP/NEED_UNWRAP/NEED_TASK nếu còn.

**Câu 8.** Vì sao cần bỏ qua completion nếu connection đã đóng?

**Đáp án:** Task có thể hoàn tất muộn; completion cũ không được làm sống lại engine hoặc state đã retired.

## Ghi nhớ

`NEED_TASK` yêu cầu ứng dụng lấy các Runnable bằng `getDelegatedTask()` và thực thi chúng trước khi tiếp tục thao tác engine. Với I/O non-blocking, chuyển task sang executor có giới hạn, đánh dấu connection pending, dùng completion queue và `Selector.wakeup()` để trả quyền điều khiển về event loop. Trong lúc task chạy, không gọi wrap/unwrap trên engine đó; vẫn giữ và có thể flush TLS bytes đã tạo trong netOut. Selector thread quản lý engine, buffer và interest ops; worker chỉ chạy task và gửi kết quả. Xử lý rejection, lỗi, timeout và completion muộn bằng cách retire kết nối an toàn. Trên JDK hiện đại, kiểm tra đầy đủ trạng thái handshake của runtime thực tế.

### Tài liệu tham khảo

- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html): delegated tasks, handshake status, wrap và unwrap.
- [Java SE API — SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html): status, handshake status, bytes consumed và produced.
- [Java SE API — Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html): select, wakeup và quản lý selection keys.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker pool, bounded queue và rejection policy.
