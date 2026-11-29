# Process.waitFor(Duration), timeout và interruption

> **Chương:** Bổ sung thư viện chuẩn — module **JAVA_VERSION_JAVA24**. Bài học giới thiệu overload **`Process.waitFor(Duration)`** có từ Java 24, cách chờ tiến trình con trong một khoảng thời gian giới hạn, phân biệt **timeout** với **interruption**, và thiết kế xử lý khi tiến trình con không kết thúc đúng hạn. Kiến thức hữu ích khi xây dựng tool chạy lệnh ngoài, worker, trình biên dịch, tác vụ batch hoặc hệ thống điều phối tiến trình trên JDK mới, bên cạnh Stream Gatherers, Class-File API, virtual threads, AOT và các tính năng bảo mật.

**Trạng thái hiện hành (tháng 11/2026):** `Process.waitFor(java.time.Duration)` là **API chuẩn**, được bổ sung trong **JDK 24** (JDK-8336479), không phải preview/incubator và tiếp tục có trong **JDK 25–27**. Phương thức cũ `waitFor(long, TimeUnit)` **vẫn được hỗ trợ**; overload mới bổ sung cách biểu diễn khoảng thời gian dễ đọc, không tự thay đổi vòng đời hay chính sách hủy tiến trình. **JDK 26** bổ sung `Process.close()`/`Closeable`; tránh dùng `try (Process p = ...)` nếu mã phải biên dịch cho **JDK 24**.

## 1. Mục tiêu bài học

Sau khi học, bạn sẽ có thể:

1. Phân biệt **JVM cha**, **native process con**, **thread đang chờ** và **giá trị thoát của tiến trình**.
2. Dùng đúng `Process.waitFor(Duration)`, xác định ý nghĩa boolean `true/false` và `InterruptedException`.
3. Biết `Duration.ZERO`, duration âm, `null` và tình huống child đã kết thúc trước khi gọi.
4. Chọn một khoảng thời gian có giới hạn bằng `Duration.ofMillis`, `ofSeconds` hoặc cấu hình của ứng dụng.
5. Xử lý timeout bằng `destroy()` → đợi có giới hạn → `destroyForcibly()` nếu thật sự cần; không nhầm timeout với hủy tự động.
6. Phân biệt `InterruptedException` của thread cha với việc **tiến trình con vẫn có thể chạy**.
7. Khôi phục interrupt status khi quyết định không ném lại exception, và dọn dẹp process hợp lý khi hủy request/task.
8. Tránh bế tắc do không tiêu thụ **stdout/stderr** của child.
9. So sánh `waitFor()`, `waitFor(long, TimeUnit)`, `waitFor(Duration)` và `onExit()`.
10. Viết ca kiểm thử timeout, exit code, interruption, cleanup và hoạt động trên Windows/Linux/macOS.

**Điều kiện:** JDK **24+** và kiến thức Java cơ bản về `ProcessBuilder`, `Thread`, `Duration`. Các ví dụ dùng Java thuần, không thêm thư viện ngoài, không cần `--enable-preview` hoặc `--add-modules`.

## 2. Process, Thread và timeout là ba khái niệm khác nhau

Một chương trình Java thường tạo tiến trình con với `ProcessBuilder.start()`. Sau đó, nó có thể gửi input, đọc output, theo dõi tình trạng sống/chết, đợi exit hoặc yêu cầu tiến trình kết thúc.

~~~mermaid
flowchart TD
    A["Ứng dụng Java / JVM cha"] --> B["ProcessBuilder.start()"]
    B --> C["Native process con"]
    A --> D["Thread gọi waitFor(Duration)"]
    D --> E{"Child đã thoát trước khi hết hạn?"}
    C --> E
    E -->|"Có"| F["true → được phép đọc exitValue()"]
    E -->|"Chưa"| G["false → timeout, child có thể vẫn sống"]
    D -. "Thread bị interrupt" .-> H["InterruptedException<br/>không đồng nghĩa kill child"]
    G --> I["Quyết định nghiệp vụ:<br/>tiếp tục chờ / cancel / destroy"]
~~~

Cần tách bốn hành động:

| Thao tác | Điều xảy ra | Điều không được tự suy ra |
|---|---|---|
| `new ProcessBuilder(...).start()` | OS/JVM tạo một process theo lệnh được hỗ trợ | Không đảm bảo process sẽ hoàn thành nhanh |
| `p.waitFor(Duration.ofSeconds(2))` | Thread gọi **chờ tối đa** một khoảng thời gian cho process thoát | **Không tự kết thúc child** nếu hết hạn |
| `Thread.interrupt()` lên thread đang chờ | Có thể khiến `waitFor` ném `InterruptedException` | Không phải lệnh gửi tín hiệu kill cho child |
| `p.destroy()` hoặc `destroyForcibly()` | Yêu cầu OS chấm dứt process | Không đảm bảo process **đã thoát ngay lập tức** |

**Timeout là hạn chờ của thread cha; nó không phải CPU-time limit, không phải “deadline” cưỡng chế của OS, và không làm thay đổi thuật toán bên trong child.**

## 3. Hợp đồng chính xác của Process.waitFor(Duration)

Chữ ký phương thức, được Java SE 24 công bố:

~~~java
public boolean waitFor(java.time.Duration duration)
        throws InterruptedException
~~~

Phương thức thuộc `java.lang.Process` nên **không cần import Process**, nhưng bạn cần import `java.time.Duration`.

### Các giá trị trả về

| Trạng thái | `Duration` | Kết quả |
|---|---|---|
| Process **đã kết thúc** trước khi gọi | Dương, bằng 0 hoặc âm | **`true`** ngay |
| Process **còn chạy** | `Duration.ZERO` | **`false`** ngay |
| Process **còn chạy** | `Duration.ofSeconds(-1)` | **`false`** ngay |
| Process **còn chạy** | Dương và kết thúc trong khoảng chờ | **`true`** |
| Process **còn chạy** | Dương và chưa kết thúc khi hết khoảng chờ | **`false`** |
| Thread bị ngắt trong khi đang chờ | Tùy duration, có thể bị interrupt trong lúc chờ | **`InterruptedException`** |
| Duration là `null` | Không hợp lệ | **`NullPointerException`** |

**Thứ tự quan trọng:** Nếu child đã thoát, `waitFor(Duration.ZERO)` có thể trả `true`; không thể viết test khẳng định “mọi timeout bằng 0 luôn trả false”.

**Không nhầm `true` với thành công:** `true` chỉ nói **child đã thoát**. Trạng thái thành công/thất bại phải đọc qua **`p.exitValue()`**, sau khi đã biết child thực sự kết thúc.

**Chi tiết implementation:** Javadoc quy định **default implementation** của `waitFor(Duration)` kiểm tra việc process kết thúc bằng cách thăm dò (`poll`) `exitValue()`. Các lớp triển khai `Process` cụ thể được khuyến khích override để đợi hiệu quả hơn. Vì vậy, không lấy việc phương thức có tham số `Duration` để kết luận nó là timer chính xác tới nanosecond hoặc mọi implementation đều sử dụng cùng cơ chế đợi của OS.

Ví dụ:

~~~java
boolean exited = p.waitFor(Duration.ofSeconds(5));

if (exited) {
    int code = p.exitValue();
    System.out.println("Process exited, code=" + code);
} else {
    System.out.println("Chưa kết thúc trong 5 giây");
}
~~~

Đoạn trên là **mảnh code đặt trong một phương thức Java đã có `Process p`**, không phải tệp độc lập. Khi nhận `false`, **không được gọi `exitValue()` một cách mù quáng**: nếu process còn chạy, `exitValue()` có thể ném `IllegalThreadStateException`.

### Có phải luôn chờ đúng từng nanosecond?

Không. `Duration` có độ phân giải tới nanosecond, nhưng **thời gian thực tế** phụ thuộc JVM, OS scheduler, cách implementation chờ process và overhead quan sát. Java API chỉ mô tả khoảng chờ; không đảm bảo độ chính xác microsecond/nanosecond theo đồng hồ thực.

## 4. So sánh các overload chờ process

| API | Kết quả | Có timeout? | Từ phiên bản | Phù hợp |
|---|---|---|---|---|
| `int waitFor()` | **Exit code** | Không | Rất lâu đời | Khi được phép chờ đến khi child thoát |
| `boolean waitFor(long n, TimeUnit unit)` | **Đã thoát?** | Có | Java 8 | Dự án phải tương thích JDK cũ |
| **`boolean waitFor(Duration duration)`** | **Đã thoát?** | Có | **Java 24** | Code mới target Java 24+ |
| `CompletableFuture<Process> onExit()` | Future hoàn thành khi process thoát | Không đồng bộ theo future; timeout do orchestration | Java 9 | Theo dõi bất đồng bộ, kết hợp futures |

Ví dụ tương đương theo ý định:

~~~java
// API đã có từ Java 8, vẫn được hỗ trợ:
boolean a = process.waitFor(1500, java.util.concurrent.TimeUnit.MILLISECONDS);

// API chuẩn được bổ sung từ Java 24:
boolean b = process.waitFor(java.time.Duration.ofMillis(1500));
~~~

Đây là **hai lần chờ trên cùng process** nếu bạn chạy tuần tự; không nên dùng chúng làm benchmark đối đầu trong code trên. Chúng chỉ minh họa hai dạng biểu diễn khoảng thời gian tương đương.

**Vì sao Java 24 có overload mới?** Trước đó, người gọi phải truyền **số primitive và đơn vị thời gian** trong hai đối số, dễ nhầm milliseconds/seconds. `Duration` là đối tượng thời gian đã được dùng ở nhiều Java APIs như `Thread.sleep(Duration)` và `Thread.join(Duration)`. Overload mới làm ý định rõ hơn.

**Không xóa `waitFor(long, TimeUnit)` khỏi tài liệu migration** như một API legacy đã bị loại; nó vẫn có trên JDK 27 và là lựa chọn tương thích chính xác cho ứng dụng phải chạy trên **JDK 21**.

## 5. Ví dụ hoàn chỉnh: tạo child bằng chính Java đang chạy

Một ví dụ gọi `"sleep"` trên Linux sẽ không chạy trực tiếp trên Windows; `"cmd /c timeout"` lại phụ thuộc Windows. Để tránh phụ thuộc hệ điều hành, ta có thể dùng **cùng JVM đã cài** làm tiến trình con.

Tạo tệp **`ProcessDurationDemo.java`**:

~~~java
import java.nio.file.Path;
import java.time.Duration;

public class ProcessDurationDemo {

    public static void main(String[] args) throws Exception {
        // Chế độ child: mô phỏng tác vụ mất nhiều thời gian.
        if (args.length == 1 && args[0].equals("child")) {
            Thread.sleep(Duration.ofSeconds(6));
            System.exit(7); // Exit code khác 0 để minh họa.
        }

        String javaExecutable = Path.of(
                System.getProperty("java.home"),
                "bin",
                System.getProperty("os.name").startsWith("Windows")
                        ? "java.exe" : "java"
        ).toString();

        ProcessBuilder pb = new ProcessBuilder(
                javaExecutable,
                "-cp",
                System.getProperty("java.class.path"),
                ProcessDurationDemo.class.getName(),
                "child"
        );

        // Demo child không cần trả output: tránh nghẽn pipe stdout/stderr.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process child = pb.start();
        try {
            // Hạn chờ ngắn hơn nhiều thời gian child ngủ.
            boolean exited = child.waitFor(Duration.ofMillis(300));

            System.out.println("Finished before timeout: " + exited);

            if (!exited) {
                // Timeout KHÔNG tự kill child.
                child.destroy(); // Yêu cầu kết thúc bình thường trước.
                if (!child.waitFor(Duration.ofSeconds(2))) {
                    child.destroyForcibly();
                    if (!child.waitFor(Duration.ofSeconds(3))) {
                        throw new IllegalStateException(
                                "Child did not terminate after escalation");
                    }
                }
            }

            // Đến đây ta đã biết child kết thúc.
            System.out.println("Child exited; exit code=" + child.exitValue());
        } catch (InterruptedException ex) {
            // Caller bị hủy trong lúc đợi: không để child chạy vô chủ.
            child.destroyForcibly();
            Thread.currentThread().interrupt();
            throw ex;
        } finally {
            // Best effort cleanup nếu một nhánh lỗi khác xảy ra.
            if (child.isAlive()) {
                child.destroyForcibly();
            }
        }
    }
}
~~~

Biên dịch và chạy với JDK 24+:

~~~shell
java --version
javac ProcessDurationDemo.java
java ProcessDurationDemo
~~~

Ví dụ đầu ra **trên OS/JVM cho phép kết thúc child đúng hạn**:

~~~text
Finished before timeout: false
Child exited; exit code=<mã do OS cấp sau khi bị dừng>
~~~

Dòng `<mã do OS cấp sau khi bị dừng>` là **ký hiệu mô tả**, không phải số đã xác định. Trên Windows/Linux/macOS, exit code của child bị kill có thể khác nhau. **Đừng hard-code mã `7`** ở nhánh timeout: child đã bị dừng trước khi có cơ hội gọi `System.exit(7)`.

### Bài học từ chương trình

1. `Path.of(java.home, "bin", ...)` tìm Java executable trong **JDK runtime đang chạy**, không phụ thuộc biến `PATH` khi tiến trình con được mở.
2. `ProcessBuilder` nhận command thành **các đối số tách biệt**, không phải một chuỗi shell ghép tay.
3. `redirectOutput/redirectError(DISCARD)` giúp ví dụ không bị pipe đầy; **không nên vứt diagnostic logs** trong production.
4. `waitFor(Duration.ofMillis(300))` chỉ đặt hạn chờ. Nếu nhận `false`, code cha **chủ động** ra quyết định dừng child.
5. `destroy()` yêu cầu kết thúc, sau đó **phải đợi lại**; nếu không thoát, `destroyForcibly()` là mức can thiệp mạnh hơn.
6. `exitValue()` chỉ gọi sau khi một lần chờ báo child đã kết thúc.
7. Nếu caller bị interrupt, chương trình **chủ động yêu cầu kết thúc child**, khôi phục interrupt status và chuyển ngoại lệ cho lớp gọi.

**Không có API Java nào đảm bảo mọi native process trên mọi OS đều dừng trong một số milliseconds cố định.** Hệ thống production phải ghi nhận lỗi kill/timeout và có quyền/quy trình vận hành để xử lý child ngoan cố. Sau `destroyForcibly()`, việc kết thúc có thể **không tức thì**.

## 6. Timeout không phải tự động hủy tiến trình

Một lỗi hay gặp:

~~~java
Process p = new ProcessBuilder("external-tool", "--work").start();
boolean done = p.waitFor(Duration.ofSeconds(10));

if (!done) {
    System.err.println("Timeout");
    // Sai lầm: return ngay, quên xử lý process vẫn còn sống!
}
~~~

Đoạn trên còn **không xử lý các luồng I/O** và không phải chương trình độc lập. Nó minh họa việc **nhận biết hết thời gian nhưng không cleanup**.

### Chính sách khuyến nghị

~~~text
waitFor(timeout)
    │
    ├── true  ──► đọc exitValue() ──► xử lý code 0 / khác 0
    │
    └── false ──► ghi nhận timeout
                      │
                      ├── Ứng dụng cho phép job tiếp tục?
                      │       └── giữ ProcessHandle/owner để quản lý
                      │
                      └── Phải dừng job?
                              │
                         destroy()
                              │
                       waitFor(grace)
                              │
                         ┌────┴─────┐
                         │          │
                      đã thoát     chưa thoát
                         │          │
                      cleanup   destroyForcibly()
                                    │
                               waitFor(limited)
                                    │
                             report nếu vẫn sống
~~~

Các điểm cần thiết trong production:

- Chỉ **kill child** nếu timeout là một **điều kiện hủy nghiệp vụ**, không phải vì mọi phép đo hết hạn đều cần tiêu diệt process.
- Dùng **grace period** cho ứng dụng cần shutdown hook, flush dữ liệu hoặc đóng file.
- Nếu `destroy()` không đủ, `destroyForcibly()` nên được dùng với điều kiện và giới hạn chờ; sau đó ghi lỗi nếu child chưa thoát.
- **Không** coi `destroyForcibly()` tương đương “process đã chết”: Javadoc nói có thể cần chờ sau lệnh này.
- Quản lý **process descendants** riêng: một shell/script có thể sinh các process cháu, và dừng process cha không đảm bảo mọi con/cháu đã chấm dứt. `ProcessHandle.descendants()` hỗ trợ quan sát, nhưng có thể có race khi duyệt và phải theo chính sách OS.
- Đóng các stream cha/child phù hợp để tránh giữ file descriptors hoặc tiến trình chờ EOF.

### Exit code có ý nghĩa riêng

Ngay cả khi `waitFor` trả `true`, process vẫn có thể thất bại:

~~~java
if (p.waitFor(Duration.ofSeconds(10))) {
    if (p.exitValue() != 0) {
        throw new IllegalStateException(
                "Child failed with code " + p.exitValue());
    }
} else {
    // Timeout branch.
}
~~~

Đoạn này giả định có `Process p` đã tạo. **Boolean** là trạng thái **đã thoát hay chưa**, còn **int exit code** là trạng thái hoàn thành do child/OS cung cấp.

## 7. Interruption: hủy việc chờ, không mặc định hủy child

`InterruptedException` xảy ra khi **thread gọi waitFor** bị interrupt trong lúc chờ. Đây là tín hiệu điều khiển **thread cha**, không phải signal tự động gửi vào process con.

~~~mermaid
sequenceDiagram
    participant M as Thread điều phối
    participant W as Thread đang waitFor
    participant P as Process con
    W->>P: waitFor(Duration.ofSeconds(30))
    M->>W: interrupt()
    W-->>M: InterruptedException
    Note over P: Process con có thể vẫn hoạt động
    W->>P: destroy / destroyForcibly nếu policy hủy job
~~~

**Quy tắc xử lý:**

- Nếu method đã khai báo `throws InterruptedException`, có thể cleanup và **ném tiếp** cho tầng gọi.
- Nếu method **bắt ngoại lệ nhưng không ném lại**, nên gọi `Thread.currentThread().interrupt()` để **khôi phục trạng thái interrupt** cho caller, trừ khi một contract rõ ràng quy định cách khác.
- `InterruptedException` thường **xóa interrupt status** khi được ném từ thao tác blocking; khôi phục là cần thiết nếu bạn muốn truyền tín hiệu hủy bằng flag.
- Nếu policy yêu cầu dừng cả child khi caller bị hủy, hãy gọi `destroy/ destroyForcibly` và theo dõi cleanup. Đừng mặc định một thread interrupt có quyền dừng bất kỳ process nào trong hệ thống.
- Không bắt và bỏ qua ngoại lệ để tiếp tục vòng `waitFor` mãi mãi: hệ thống có thể không bao giờ hủy được task.

### Ví dụ mô phỏng interruption trong một JVM test

Đây là **đoạn code thêm vào test** sau khi đã tạo một `Process child` sống đủ lâu:

~~~java
Thread watcher = Thread.ofPlatform().start(() -> {
    try {
        boolean done = child.waitFor(Duration.ofSeconds(30));
        System.out.println("watcher result=" + done);
    } catch (InterruptedException ex) {
        // Policy: bỏ đợi, nhưng bảo toàn tín hiệu cho tầng gọi.
        Thread.currentThread().interrupt();
        System.out.println("watcher interrupted");
    }
});

Thread.sleep(Duration.ofMillis(200));
watcher.interrupt();
watcher.join(Duration.ofSeconds(2));

// Người sở hữu child vẫn có trách nhiệm dừng/thu dọn child.
child.destroyForcibly();
~~~

**Không biên dịch độc lập:** `child` phải đến từ `ProcessBuilder.start()` trong một chương trình test. Lịch thread scheduling khác nhau giữa các OS nên chỉ dùng output làm **quan sát**, không hard-code rằng một thread sẽ vào `waitFor` tại chính xác một nanosecond. Trường hợp child đã thoát trước lúc interrupt, watcher có thể trả kết quả bình thường.

### Tại sao không để lại interrupt status rồi gọi blocking API tiếp?

Nếu khôi phục flag và tiếp tục một thao tác blocking có thể interrupt, thao tác đó có thể **ngay lập tức ném InterruptedException**. Điều này là hệ quả có chủ đích của việc giữ tín hiệu hủy; vì thế sau khi bắt interrupt, hướng dễ hiểu nhất thường là **cleanup và return/propagate**, không tiếp tục chạy workflow như chưa có gì xảy ra.

## 8. Quản lý stdout/stderr để tránh bế tắc

`Process.waitFor(Duration)` chỉ có ích nếu child có khả năng **hoàn thành**. Theo Javadoc, pipe của OS có dung lượng giới hạn: nếu child ghi nhiều ra stdout/stderr mà parent **không đọc**, child có thể bị block vì pipe đầy và không bao giờ kết thúc; khi đó `waitFor` sẽ timeout dù phần tính toán đã xong.

~~~text
Process con:
  ghi stdout/stderr liên tục
          ↓
OS pipe đầy
          ↓
child bị block khi write
          ↓
parent chỉ waitFor(), không đọc
          ↓
timeout / deadlock
~~~

### Ba chiến lược an toàn

| Chiến lược | Khi nào dùng | Cần lưu ý |
|---|---|---|
| `redirectOutput(Redirect.DISCARD)` + `redirectError(DISCARD)` | Test không cần output, output không có giá trị nghiệp vụ | Mất logs; không dùng để che lỗi production |
| `redirectErrorStream(true)` + `inheritIO()` hoặc log-file redirect | Chạy command có logs liên tục | Có thể làm lộ dữ liệu nếu đẩy stdout/stderr vào console/log công khai |
| Đọc stdout/stderr **đồng thời** bằng worker threads/async drains | Cần capture output và vẫn có timeout độc lập | Giới hạn kích thước buffers, encoding, output-order và cleanup của readers |

### Ví dụ redirect sang file log đã được quản lý

~~~java
import java.io.File;
import java.time.Duration;

ProcessBuilder pb = new ProcessBuilder("my-tool", "--version");
pb.redirectErrorStream(true); // Gộp stderr vào stdout.
pb.redirectOutput(ProcessBuilder.Redirect.appendTo(
        new File("child.log")));

Process p = pb.start();
boolean ended = p.waitFor(Duration.ofSeconds(5));
~~~

Đây là ví dụ cấu trúc cần đặt trong một method xử lý checked exceptions; `my-tool` chỉ là **lệnh placeholder**, không phải file binary đã tồn tại. Trong sản phẩm, chọn đường dẫn log có quyền hợp lệ, rotation và quota; nếu child quá nhiều output, file có thể lớn nhanh. Đừng đặt **untrusted input** trực tiếp thành tên executable/argument hoặc ghép shell command không kiểm soát.

### Nếu cần capture output vào bộ nhớ?

**Không** nên dùng `p.inputReader().readAllLines()` **trước** `waitFor(Duration)` nếu child có thể không bao giờ đóng stdout: phương thức đọc toàn bộ có thể chặn vô hạn và vô hiệu hóa ý nghĩa timeout. Thiết kế reader độc lập, giới hạn bytes/lines, hoặc redirect tới file trước rồi dùng công cụ/tác vụ có deadline riêng.

**Không bỏ qua stdin:** Nếu child chờ input hoặc EOF từ `getOutputStream()`, nó có thể chưa thoát. Khi không có input, đóng output stream hoặc redirectInput phù hợp, thay vì để child đợi mãi.

## 9. Tình huống biên: Duration.ZERO, âm, null, thời gian rất nhỏ

### Zero hoặc negative

~~~java
// Giả định p là một Process hợp lệ:
boolean poll1 = p.waitFor(Duration.ZERO);
boolean poll2 = p.waitFor(Duration.ofMillis(-5));
~~~

Hai lời gọi trên có tác dụng **kiểm tra xem process đã thoát chưa mà không chờ thêm**. Kết quả có thể là `true` nếu process đã kết thúc; nếu process vẫn sống thì `false`.

**Không nhầm với `Thread.sleep(Duration.ZERO)`**, vì `sleep` không chờ child và có hợp đồng riêng.

### Null

~~~java
// Không hợp lệ:
p.waitFor((Duration) null); // NullPointerException
~~~

Không dùng `null` để biểu diễn “không timeout”. Muốn đợi tới khi child thoát, dùng `p.waitFor()` (trả exit code); muốn một giới hạn rõ ràng, truyền `Duration` dương.

### Duration nhỏ và thời gian thực

~~~java
boolean exited = p.waitFor(Duration.ofNanos(1));
~~~

Không thể dùng code này để tuyên bố JVM hỗ trợ **precision một nanosecond** cho process termination. Đây là timeout có độ dài danh nghĩa rất nhỏ, nhưng việc kiểm tra process, thread scheduler và chi phí IPC có độ trễ khác nhau theo OS.

### Duration quá lớn

`Duration` có thể biểu diễn các giá trị lớn hơn khoảng mà một biến `long` biểu diễn số nanosecond. API `waitFor(Duration)` có nhiệm vụ xử lý duration hợp lệ theo hợp đồng JDK; tuy nhiên trong nghiệp vụ nên đặt **giới hạn hợp lý** bằng cấu hình đã validate để tránh child bị giữ vô thời hạn. Không tự chuyển `duration.toNanos()` nếu điều đó có thể **tràn số**; dùng API trực tiếp khi có thể.

### Đã thoát nhưng exit code khác 0

~~~java
boolean exited = p.waitFor(Duration.ZERO);
if (exited) {
    System.out.println("Code=" + p.exitValue()); // Có thể khác 0.
}
~~~

Và nhớ rằng process có thể kết thúc **ngay sau khi `waitFor` trả false**, nên `false` không phải một phép đo trạng thái vĩnh viễn. Sau timeout, có thể kiểm tra lại hoặc áp dụng chính sách dừng theo đúng nghiệp vụ.

## 10. onExit(): theo dõi bất đồng bộ thay vì block thread

`Process.onExit()` có từ Java 9 và trả `CompletableFuture<Process>`. Nó cho phép đăng ký bước tiếp theo sau khi child thoát mà không yêu cầu thread điều phối phải gọi `waitFor` ngay.

~~~java
// Giả định đã có Process p:
java.util.concurrent.CompletableFuture<Process> finished = p.onExit();

finished.thenAccept(exited ->
        System.out.println("Child exit code=" + exited.exitValue()));
~~~

**Khác biệt thực tế:**

| `waitFor(Duration)` | `onExit()` |
|---|---|
| Thread gọi đợi có giới hạn trong một lời gọi đồng bộ | Trả future ngay để gắn các bước xử lý sau |
| Trả boolean, có thể ném `InterruptedException` | Trả `CompletableFuture<Process>` |
| Timeout là tham số trực tiếp của API | Timeout phải được quản lý bởi future/orchestrator |
| Dễ dùng cho CLI/batch tuần tự | Phù hợp phối hợp nhiều child không chặn thread điều phối |
| Vẫn phải xử lý child khi timeout | Vẫn phải xử lý child khi future bị timeout |

### Bẫy CompletableFuture.orTimeout

~~~java
// Giả định có Process p từ ProcessBuilder.start():
var future = p.onExit()
        .orTimeout(2, java.util.concurrent.TimeUnit.SECONDS);
~~~

`orTimeout` làm future hoàn thành **exceptionally** khi hết hạn, **không tự kill process**. Tương tự, việc hủy future thường **không thay thế** trách nhiệm quản lý vòng đời native child.

Nếu dùng future cho nhiều tiến trình, cần một owner giữ `Process`/`ProcessHandle` để **destroy/cleanup** khi orchestration quyết định hủy.

### Nên chọn cách nào?

- CLI hoặc một tác vụ đơn giản cần kết quả trước khi tiếp tục: `waitFor(Duration)` gọn, dễ hiểu.
- Cần xử lý nhiều tiến trình song song, pipeline, event-driven orchestration: `onExit()` và callbacks phù hợp hơn.
- Cần hủy theo deadline, đồng thời thu stdout/stderr: kết hợp **bounded wait/future** với **I/O drains** và **cancellation policy** rõ ràng.

## 11. Virtual threads và interruption

Trên JDK 24, virtual threads là tính năng chuẩn đã có từ Java 21. Bạn **có thể** gọi `waitFor(Duration)` từ một virtual thread giống các Java threads khác:

~~~java
// Đoạn minh họa trong phương thức đã có Process p:
Thread waiter = Thread.ofVirtual().start(() -> {
    try {
        boolean ended = p.waitFor(Duration.ofSeconds(5));
        System.out.println("ended=" + ended);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});
~~~

**Điều không thay đổi:**

- `Duration` vẫn là timeout của lời gọi, không phải hạn thực thi cưỡng chế của child.
- Nếu virtual thread bị interrupt, `waitFor` vẫn có thể ném `InterruptedException`; child không tự bị kill.
- Logic cleanup và quản lý stdout/stderr vẫn phải có.
- Virtual thread không tự làm native process ngắn hơn hoặc tự dọn descendants.

**Không đánh đồng** JEP 491 (virtual threads và synchronization cải tiến trong JDK 24) với `Process.waitFor(Duration)`. Đây là các thay đổi khác nhau; nếu bạn tối ưu throughput của ứng dụng tạo nhiều subprocess, cần benchmark đồng thời số JVM/OS processes, file descriptors, CPU và giới hạn hệ thống, không chỉ số virtual threads.

### Structured cancellation khác subprocess cancellation

Một task bị cancel có thể interrupt virtual thread chờ child. Tuy nhiên native child nằm **ngoài cấu trúc Java task tree**; nó vẫn cần một process owner đảm bảo lifecycle. Trước khi đưa subprocess vào structured concurrency, xác định rõ: ai giữ `Process`, ai được phép kill, khi task timeout thì gửi tín hiệu gì, ai tiêu thụ logs và ai đảm bảo exit status đã được ghi nhận.

## 12. Mã tương thích JDK 24 so với JDK 21 và JDK 26+

### JDK 24 và JDK 25

~~~shell
javac --release 24 ProcessDurationDemo.java
java ProcessDurationDemo
~~~

Các ví dụ chính dùng `Process.waitFor(Duration)` và **không** dùng API `Process.close()`, nên tương thích mã nguồn Java 24 trong các điều kiện bình thường. Nếu máy đang dùng JDK 25 nhưng cần kiểm tra source/API target 24, cờ `--release 24` là một cách phù hợp. Tính năng không cần preview flags.

### JDK 21 — vẫn có API chờ có timeout cũ

Nếu dự án buộc phải hỗ trợ Java 21 LTS, **không có** `Process.waitFor(Duration)` ở mức API JDK 21. Chuyển lời gọi sang:

~~~java
boolean completed = process.waitFor(
        5, java.util.concurrent.TimeUnit.SECONDS);
~~~

Đây là API được hỗ trợ, không phải legacy bị loại. Khi dự án target Java 21, mã `process.waitFor(Duration.ofSeconds(5))` sẽ không biên dịch với `javac --release 21`.

Không cố “sửa” bằng reflection hoặc `--enable-preview` trên Java 21: phương thức thật sự **chưa có** trong Java 21.

### JDK 26 và 27 — Process implements Closeable

**Từ JDK 26**, `Process` triển khai `Closeable` và có `close()`. Do đó, trên JDK 26+ có thể thấy mẫu:

~~~java
// CHỈ dùng khi target JDK 26+:
try (Process p = new ProcessBuilder("my-tool", "--version").start()) {
    // Quản lý streams và đọc kết quả theo yêu cầu.
    p.waitFor(Duration.ofSeconds(5));
}
~~~

**Không sao chép mẫu này sang JDK 24**, vì `Process` chưa triển khai `AutoCloseable` ở đó. Cũng không hiểu `close()` là một “timeout-safe kill” tự động: Javadoc JDK 26/27 nói `close()` đóng các I/O streams rồi **đợi process kết thúc**, nên nó có thể chờ lâu nếu child vẫn chạy. Khi xử lý timeout, **vẫn phải có chiến lược lifecycle riêng** trước khi đóng `Process`.

| Thành phần | JDK 21 | JDK 24 | JDK 25 | JDK 26–27 |
|---|---|---|---|---|
| `waitFor()` | Có | Có | Có | Có |
| `waitFor(long, TimeUnit)` | Có | Có | Có | Có |
| **`waitFor(Duration)`** | **Chưa có** | **Có, chuẩn** | Có | Có |
| `onExit()` | Có | Có | Có | Có |
| `Process.close()/Closeable` | Chưa có | Chưa có | Chưa có | **Có từ 26** |

**Nguyên tắc nâng cấp:** Đánh giá cả **API tối thiểu của binary** và **runtime thật** trong production. Một chương trình compile chống lại API JDK 24 không được phép kỳ vọng chạy trên Java 21 chỉ vì `Duration` đã tồn tại ở Java 21.

## 13. Timeout policy cho ứng dụng thực tế

Trong hệ thống chạy chương trình ngoài, nên tách các thời hạn:

| Khoảng thời gian | Ý nghĩa | Công cụ |
|---|---|---|
| **Start timeout** | Thời gian chờ child đạt trạng thái ready | Readiness protocol hoặc health check, không phải chỉ `waitFor` |
| **Execution timeout** | Thời gian job được phép chạy | `waitFor(Duration)` hoặc deadline ở orchestrator |
| **Graceful shutdown timeout** | Khoảng chờ sau `destroy()` | `waitFor(Duration.ofSeconds(...))` lần thứ hai |
| **Forced shutdown timeout** | Khoảng chờ sau `destroyForcibly()` | `waitFor(Duration...)` + cảnh báo nếu chưa thoát |
| **Output-drain timeout** | Khoảng cho reader hoàn tất sau khi child exit | Future/thread/stream policy riêng |

Một lỗi thường gặp là **đếm timeout hai lần** và chờ lâu hơn deadline tổng:

~~~text
Thời gian tối đa quan sát:
  execution timeout  = 10 s
  graceful timeout   =  2 s
  forced timeout     =  3 s
  -------------------------
  tổng có thể xấp xỉ 15 s + overhead
~~~

Nếu SLO quy định **tổng thời gian 10 giây**, phải tính deadline chung bằng `System.nanoTime()` (dùng đo thời lượng, không dùng `System.currentTimeMillis()` để suy ra interval ổn định) rồi tính **remaining duration** trước mỗi lần chờ. Đừng cứ cộng các grace periods mới mà bỏ qua ngân sách tổng.

### Mẫu hàm tạo thời hạn từ cấu hình

~~~java
import java.time.Duration;

// Đoạn code đặt trong lớp cấu hình:
static Duration validateTimeout(Duration timeout) {
    if (timeout == null || timeout.isNegative() || timeout.isZero()) {
        throw new IllegalArgumentException("timeout must be positive");
    }
    if (timeout.compareTo(Duration.ofMinutes(5)) > 0) {
        throw new IllegalArgumentException("timeout too large");
    }
    return timeout;
}
~~~

Trong API thuần Java, duration âm/zero vẫn có ý nghĩa (`poll`); nhưng khi dùng làm **hạn chạy job**, nên **validate là dương** để tránh lỗi cấu hình khiến job bị coi là timeout ngay. Đây là quyết định nghiệp vụ, **không phải** yêu cầu mọi lời gọi `Process.waitFor(Duration)` đều phải dương.

### Command safety và secret management

- Sử dụng `ProcessBuilder` với **danh sách arguments** thay vì ghép chuỗi shell từ input của người dùng.
- Chỉ cho phép executables có đường dẫn rõ ràng hoặc allowlist.
- Đặt working directory và env vars theo nguyên tắc ít quyền nhất; không in secrets ở logs/process args.
- Đừng chạy untrusted code trực tiếp trong cùng container/OS account có nhiều quyền; dùng process/container sandbox phù hợp.
- Nếu child có thể sinh descendants, áp dụng chính sách process tree và cleanup ở cấp OS/orchestrator.

## 14. Kiểm thử tự động theo các trường hợp biên

Một bài kiểm thử tốt phải xác định rõ **đang kiểm tra gì** thay vì dùng số millis cực nhỏ và hy vọng scheduler luôn giống nhau.

| Case | Thiết lập | Kết quả cần xác minh |
|---|---|---|
| Child hoàn thành trước thời hạn | Child thoát nhanh, timeout dài đủ | `waitFor(Duration) == true` |
| Child lỗi với exit code khác 0 | Child trả `System.exit(7)` | `waitFor` trả true, `exitValue() == 7` |
| Child còn chạy, duration bằng 0 | Child cố ý chờ input/sleep | `waitFor(Duration.ZERO) == false` tại thời điểm còn sống |
| Child đã kết thúc, duration bằng 0 | Đợi child bằng `waitFor()` trước | `waitFor(Duration.ZERO) == true` |
| Duration âm | Child còn sống | `waitFor(Duration.ofMillis(-1)) == false` |
| Duration null | Truyền null có cast để chọn overload | `NullPointerException` |
| Timeout dương | Child ngủ nhiều giây, timeout ngắn hơn | `false`, child có thể vẫn sống và được cleanup |
| Interrupt thread đang chờ | Child còn chạy, interrupt watcher | `InterruptedException`, cleanup theo policy |
| stderr/stdout lớn | Child xuất output liên tục | Không deadlock vì redirect hoặc drains |
| Child không chịu graceful kill | Child giả lập bỏ qua tín hiệu khi OS cho phép | Escalate `destroyForcibly` và đợi lại |
| Parent có nhiều child | Nhiều subprocess đồng thời | Không leak process, streams, threads/handles |
| Build target Java 21 | `javac --release 21` | Mã `waitFor(Duration)` phải báo không có overload |
| Build target Java 24 | `javac --release 24` | Mã ví dụ chính biên dịch mà không cần preview |

**Tránh test thời gian quá sát:** Không dùng `Duration.ofMillis(1)` để chứng minh scheduler chính xác; dùng timeout đủ phân tách rõ giữa thời gian child làm việc và thời gian cha đợi, đồng thời kiểm tra kết quả theo điều kiện, không hard-code một số milliseconds.

### Một negative test đơn giản

~~~java
// Giả định p đã chạy và đã được xác nhận kết thúc:
p.waitFor();
if (!p.waitFor(Duration.ZERO)) {
    throw new AssertionError("Process đã thoát mà waitFor(ZERO) trả false");
}
~~~

Đây là **mảnh code**, không phải tệp độc lập. `p.waitFor()` vốn có thể chờ vô thời hạn; chỉ dùng trong test khi child chắc chắn sẽ thoát nhanh, hoặc thay bằng bounded wait rồi xác nhận.

### Dùng một lệnh chẩn đoán cho API target

~~~shell
java --version
javac --version
javac --release 24 ProcessDurationDemo.java
java ProcessDurationDemo
~~~

Nếu đang dùng compiler JDK 24, có thể dùng `javac ProcessDurationDemo.java` mà không cần `--release 24`. Không đưa `--release 24` vào compiler **JDK 21**, vì compiler cũ không biết release đích tương lai.

## 15. Các lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân | Khắc phục |
|---|---|---|
| `no suitable method found for waitFor(Duration)` | Compile target trước JDK 24, hoặc runtime/compiler không đúng | Dùng JDK 24+ hoặc overload `waitFor(long, TimeUnit)` nếu vẫn hỗ trợ Java 21 |
| `waitFor(Duration)` trả false | Child chưa thoát trong hạn chờ, hoặc duration không dương | Xem thời hạn và workload; kiểm tra/cleanup child theo policy |
| `waitFor(Duration.ZERO)` trả true | Child đã thoát trước lời gọi | Đúng hợp đồng API, không phải lỗi |
| `waitFor` trả true nhưng task vẫn thất bại | Child thoát với exit code khác 0 | Đọc `exitValue()` và stderr |
| `IllegalThreadStateException` khi gọi `exitValue()` | Process vẫn chưa kết thúc | Chỉ gọi sau `waitFor == true` hoặc sau `waitFor()` |
| `InterruptedException` | Thread chờ bị interrupt | Cleanup child phù hợp; propagate hoặc re-interrupt |
| Child vẫn chạy sau timeout | Timeout không tự kill | `destroy()`, bounded grace, `destroyForcibly()` khi cần |
| Child không thoát sau `destroyForcibly()` | OS scheduling/trạng thái process, quyền, đặc tính OS | Đợi lại có giới hạn, cảnh báo/supervisor xử lý |
| Process chờ vô hạn dù logic child xong | stdout/stderr pipe đầy, stdin chờ EOF | Drain/redirect I/O đúng cách |
| `readAllLines()` block, timeout không phát huy | Parent đọc toàn bộ output **trước** bounded wait | Reader độc lập hoặc redirect; phối hợp deadline |
| `try (Process p = ...)` không compile JDK 24 | `Process` chưa implements `Closeable` trước JDK 26 | Quản lý streams + lifecycle thủ công khi target 24 |
| Future `onExit().orTimeout` báo timeout nhưng child còn | Future timeout không tự kill process | Hủy native process riêng |
| Kết quả khác giữa Windows/Linux | OS process status, signals, shell, commands khác nhau | Dùng Java child portable, không hard-code exit code khi kill |
| Có process cháu bị bỏ lại | Chỉ destroy parent, không quản lý tree | Xem `ProcessHandle.descendants()`, dùng OS process-group policy |
| Dùng `Runtime.exec(String)` với input untrusted | Lệnh/argument quoting và shell semantics phức tạp | Dùng `ProcessBuilder(List<String>)`, validate executable/args |

## 16. Bài tập thực hành

1. **Đọc hợp đồng:** Giải thích tại sao `waitFor(Duration.ofSeconds(2)) == true` không có nghĩa command thành công.
2. **Không chờ:** Dùng `Duration.ZERO` và `Duration.ofMillis(-1)` khi child còn chạy; sau khi child kết thúc, gọi lại và so sánh.
3. **Lệnh cũ/mới:** Viết một lời gọi `waitFor(1500, MILLISECONDS)` và lời gọi tương đương bằng `Duration`, không thay đổi cách xử lý return value.
4. **Timeout:** Chạy `ProcessDurationDemo`, giải thích vì sao chương trình chủ động gọi `destroy()` sau khi `waitFor` trả false.
5. **Exit code:** Thay chế độ child thành thoát ngay với `System.exit(7)`, dùng timeout dài để xác nhận `true` và `exitValue() == 7`.
6. **Interruption:** Đợi child bằng một platform thread, gửi `interrupt()` từ thread khác; phân biệt trạng thái interrupt và tình trạng sống của child.
7. **Đọc output:** Thay `DISCARD` bằng `redirectErrorStream(true)` và logging có giới hạn. Giải thích cách tránh stdout pipe đầy.
8. **Không dùng readAllLines trước bounded wait:** Viết một ví dụ sai rồi thay bằng reader thread/future có chính sách cleanup.
9. **Graceful rồi forced:** Thiết kế hai khoảng chờ `grace`/`force`, ghi nhận trường hợp child vẫn sống sau cả hai.
10. **Virtual threads:** Gọi `waitFor(Duration)` từ một virtual thread; chứng minh timeout của parent không làm child tự dừng.
11. **Tương thích JDK:** Giải thích vì sao `Process.waitFor(Duration)` compile trên JDK 24 nhưng không compile với `--release 21`; tại sao `try (Process p = ...)` chỉ áp dụng từ JDK 26.
12. **Deadline tổng:** Một workflow có execution=10 giây, grace=2 giây, force=3 giây. Hãy đề xuất cách giới hạn **tổng ngân sách** thay vì mặc định chờ tới 15 giây.
13. **Process tree:** Một command shell sinh hai worker con rồi shell thoát. Vì sao `Process.waitFor(...)` của shell không chứng minh hai worker đều đã thoát?
14. **An toàn:** Phân tích vì sao nên truyền command arguments bằng `ProcessBuilder` thay vì ghép shell command từ input do người dùng cung cấp.

**Tiêu chí hoàn thành:** Bạn sử dụng đúng `waitFor(Duration)` trong Java 24+, hiểu **true = process kết thúc** và **false = timeout/không có thời gian chờ**, dọn child theo chính sách khi timeout hoặc interruption, quản lý I/O tránh deadlock và phân biệt rõ API có từ JDK 24 với cải tiến `Process.close` ở JDK 26.

## 17. Tài liệu tham khảo chính thức

1. Oracle, [JDK 24 Release Notes — New Method Process.waitFor(Duration), JDK-8336479](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — xác nhận overload được thêm trong JDK 24.
2. Oracle, [`Process` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Process.html) — `waitFor(Duration)`, timeout, interruption, `exitValue`, `destroy` và I/O deadlock.
3. Oracle, [Java SE 24 New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html) — `Process.waitFor(Duration)` có `Since 24`.
4. Oracle, [`Process` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Process.html) — overload vẫn có và hướng quản lý process hiện hành.
5. Oracle, [`ProcessBuilder` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessBuilder.html) — chạy subprocess, command arguments, redirect input/output/error và môi trường.
6. Oracle, [`ProcessBuilder.Redirect` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html) — `DISCARD`, `INHERIT` và file redirect.
7. Oracle, [`Duration` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/Duration.html) — tạo và kiểm tra khoảng thời gian.
8. Oracle, [`Thread` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — `sleep(Duration)`, `join(Duration)`, interrupt semantics.
9. Oracle, [`ProcessHandle` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessHandle.html) — children/descendants/isAlive và quản lý process tree.
10. Oracle, [`CompletableFuture` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — `orTimeout` và asynchronous orchestration.
11. Oracle, [`Process` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html) — `Process.close()` được giới thiệu từ JDK 26, không dùng khi target Java 24.

> **Ghi nhớ:** `Process.waitFor(Duration)` **chỉ chờ**, không tự kill native child. `true` nói **đã thoát**, không nói **exit code bằng 0**; `false` nói chưa thoát trong thời gian chờ hoặc duration không dương. `InterruptedException` là tín hiệu với **thread chờ**, không phải child. Bảo đảm cleanup, xử lý stdout/stderr và giới hạn thời gian tổng ở tầng điều phối. **API chuẩn từ Java 24; Process.close() chỉ từ Java 26.**
