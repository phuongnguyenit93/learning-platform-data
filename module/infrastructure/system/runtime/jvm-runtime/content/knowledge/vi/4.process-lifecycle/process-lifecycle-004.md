# System.exit(), Runtime.halt() và mã thoát tiến trình

Một ứng dụng Java có thể kết thúc theo nhiều cách. Phương thức `main` trả về, luồng non-daemon cuối cùng kết thúc, chương trình gọi `System.exit(status)`, hoặc JVM nhận yêu cầu shutdown từ bên ngoài. Trong các trường hợp shutdown có trật tự, JVM chạy những shutdown hook đã đăng ký rồi mới kết thúc tiến trình. Nếu gọi `Runtime.halt(status)`, JVM bị dừng cưỡng bức và bỏ qua quy trình shutdown thông thường.

Hai API `System.exit()` và `Runtime.halt()` đều có thể kết thúc tiến trình Java, nhưng hành vi dọn dẹp rất khác nhau. Chọn sai cách kết thúc có thể làm mất dữ liệu chưa ghi, bỏ dở giao dịch, không giải phóng tài nguyên ứng dụng hoặc khiến hệ thống giám sát nhận mã thoát sai. Bài học này giải thích trình tự shutdown, cách dùng mã thoát và cách thiết kế quy trình dừng ứng dụng có kiểm soát.

## 1. Khi nào JVM tự kết thúc?

Một tiến trình Java thông thường có một luồng chính để gọi phương thức `main`, nhưng thời điểm `main` trả về không nhất thiết là thời điểm JVM kết thúc.

JVM tiếp tục chạy khi còn ít nhất một luồng non-daemon đang hoạt động. Ví dụ, một máy chủ có thể tạo luồng nhận kết nối hoặc một executor để xử lý request. Khi `main` trả về, những luồng đó vẫn giữ tiến trình sống. Khi tất cả luồng non-daemon kết thúc, JVM bắt đầu quá trình shutdown bình thường.

Luồng daemon không giữ JVM sống. Chúng thường phục vụ công việc nền và có thể bị kết thúc khi JVM hoàn tất shutdown. Vì vậy, không nên đặt công việc cần bảo đảm hoàn thành — như ghi dữ liệu quan trọng hoặc hoàn tất giao dịch — vào một luồng daemon mà không có cơ chế chờ rõ ràng.

Các tình huống phổ biến có thể bắt đầu shutdown bình thường:

- Phương thức `main` đã trả về và không còn luồng non-daemon nào đang chạy.
- Một luồng ứng dụng gọi `System.exit(status)` hoặc `Runtime.getRuntime().exit(status)`.
- JVM nhận một yêu cầu kết thúc có trật tự từ môi trường, ví dụ tín hiệu `SIGTERM` trên các hệ thống Unix-like khi JVM launcher xử lý tín hiệu đó theo cơ chế shutdown của nó.
- Người vận hành yêu cầu dừng ứng dụng qua cơ chế quản lý tiến trình hoặc nền tảng triển khai, nếu yêu cầu được chuyển thành tín hiệu mà JVM có thể xử lý.

Không phải mọi cách dừng tiến trình đều cho JVM cơ hội shutdown. Ví dụ, `SIGKILL` trên Linux hoặc lệnh kết thúc cưỡng bức tương đương trên hệ điều hành không cho JVM chạy shutdown hook.

## 2. Shutdown bình thường diễn ra như thế nào?

Khi JVM bắt đầu shutdown có trật tự, nó chạy các shutdown hook đã đăng ký. Các hook là những luồng được tạo trước đó nhưng chưa được khởi chạy. JVM khởi chạy chúng trong giai đoạn shutdown; sau khi các hook kết thúc, JVM hoàn tất việc dừng.

~~~mermaid
flowchart TD
    A["Điều kiện bắt đầu shutdown"] --> B["JVM chuyển sang trạng thái shutdown"]
    B --> C["Khởi chạy các shutdown hook"]
    C --> D["Các hook chạy đồng thời"]
    D --> E{"Tất cả hook đã kết thúc?"}
    E -- "Chưa" --> D
    E -- "Rồi" --> F["JVM hoàn tất shutdown"]
    F --> G["Tiến trình kết thúc và trả mã thoát"]
    H["Runtime.halt(status)"] --> I["Dừng cưỡng bức"]
    I --> J["Không chạy hook hoặc chờ hook"]
~~~

Đây là mô hình khái niệm. Trong thực tế, shutdown hook có thể chạy song song và có thể phối hợp với các luồng ứng dụng khác đang tồn tại. JVM không bảo đảm thứ tự giữa các hook. Nếu một hook bị treo hoặc chờ vô hạn, shutdown bình thường có thể không hoàn tất.

### Shutdown hook dùng để làm gì?

Hook phù hợp cho công việc dọn dẹp cuối cùng ở cấp tiến trình, ví dụ:

- Ngừng nhận request mới.
- Báo cho worker hoặc executor dừng tiếp nhận công việc.
- Chờ các tác vụ đang chạy hoàn thành trong một khoảng thời gian hữu hạn.
- Flush log hoặc dữ liệu đệm khi thư viện cung cấp API phù hợp.
- Đóng tài nguyên dùng chung của ứng dụng.
- Ghi trạng thái kết thúc hoặc phát metric cuối cùng.

Shutdown hook là lớp bảo vệ bổ sung. Ứng dụng nên đóng tài nguyên ngay trong luồng điều khiển bình thường bằng `try-with-resources`, `close()` hoặc API lifecycle của framework. Không nên dựa hoàn toàn vào hook để đóng mọi file, socket và kết nối database.

## 3. Đăng ký và thực thi shutdown hook

Dùng `Runtime.getRuntime().addShutdownHook(Thread)` để đăng ký hook:

~~~java
public class ShutdownHookExample {
    public static void main(String[] args) throws Exception {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("Đang dọn dẹp trước khi JVM dừng");
                // Đóng hoặc flush các tài nguyên dùng chung tại đây.
            }, "application-shutdown")
        );

        System.out.println("Ứng dụng đang chạy");
    }
}
~~~

Khi `main` trả về và không còn luồng non-daemon nào, JVM bắt đầu shutdown, chạy hook rồi kết thúc. Hook không được gọi như một callback tuần tự bên trong `main`; JVM khởi chạy nó trong luồng riêng ở giai đoạn shutdown.

### Những quy tắc quan trọng của hook

- **Thứ tự không được bảo đảm:** nhiều hook có thể chạy đồng thời. Nếu bước B phụ thuộc bước A, hãy điều phối phụ thuộc đó trong một hook hoặc dùng cơ chế đồng bộ rõ ràng.
- **Phải kết thúc:** JVM chờ các hook kết thúc trong shutdown bình thường. Một hook chờ vô hạn có thể giữ tiến trình sống vô hạn.
- **Không đăng ký muộn:** khi shutdown đã bắt đầu, việc thêm hook mới sẽ thất bại bằng `IllegalStateException`.
- **Không gọi `System.exit()` từ hook:** lời gọi này có thể chờ quy trình shutdown hiện tại, trong khi JVM lại đang chờ chính hook kết thúc. Điều đó có thể gây deadlock.
- **Không dựa vào hook để hoàn thành công việc dài:** giới hạn thời gian chờ và có chính sách xử lý khi worker không dừng đúng hạn.
- **Không giả định mọi dịch vụ còn sẵn sàng:** thứ tự giữa các hook không xác định, vì vậy một hook không nên mặc định hook khác đã hoàn thành.

Có thể gỡ hook trước khi shutdown bắt đầu bằng `removeShutdownHook(thread)`. Thao tác này hữu ích khi thành phần đã được dừng tường minh trong lúc ứng dụng vẫn chạy; nếu shutdown đã bắt đầu, việc gỡ hook không còn thực hiện được.

## 4. System.exit(status): yêu cầu JVM shutdown có trật tự

`System.exit(status)` là API thường dùng để kết thúc ứng dụng và trả một mã trạng thái cho hệ điều hành. Về bản chất, phương thức này chuyển yêu cầu đến `Runtime.getRuntime().exit(status)`.

~~~java
System.exit(0);  // Kết thúc với mã trạng thái quy ước là thành công.
System.exit(1);  // Kết thúc với mã trạng thái quy ước là có lỗi.
~~~

Khi được gọi, JVM bắt đầu quy trình shutdown. Các shutdown hook đã đăng ký được khởi chạy và JVM chờ chúng hoàn tất trước khi kết thúc theo quy trình bình thường. Nếu gọi từ một luồng ứng dụng, lời gọi `System.exit` không trả quyền điều khiển về luồng đó trong luồng kết thúc thông thường.

### System.exit không tương đương với return

Khi một phương thức trả về theo luồng điều khiển Java bình thường, các khối `finally` được thực thi và tài nguyên trong `try-with-resources` được đóng theo quy tắc ngôn ngữ. Khi gọi `System.exit`, JVM bắt đầu shutdown toàn tiến trình; stack của luồng gọi không được tháo gỡ như một lần return thông thường. Vì vậy, không thể dựa vào `finally` hoặc `close()` nằm sau vị trí gọi `System.exit` để dọn dẹp.

Ví dụ sau không bảo đảm `finally` chạy:

~~~java
try {
    System.exit(2);
} finally {
    System.out.println("Không thể dựa vào finally này");
}
~~~

Nếu cần đóng một tài nguyên trước khi kết thúc, hãy đóng nó trước khi gọi `System.exit`, hoặc tổ chức vòng đời tài nguyên bằng `try-with-resources` rồi mới quyết định mã thoát.

### Khi nào nên dùng System.exit?

`System.exit` phù hợp nhất ở ranh giới của một ứng dụng độc lập, đặc biệt là chương trình dòng lệnh cần trả mã lỗi cho shell hoặc hệ thống gọi nó. Nó cũng có thể được dùng khi ứng dụng chủ động quyết định không thể tiếp tục hoạt động.

Không nên gọi `System.exit` từ thư viện dùng chung, plugin hoặc mã nghiệp vụ được nhúng trong một máy chủ. Những thành phần đó thường không sở hữu toàn bộ tiến trình. Nếu một thư viện gọi `System.exit`, nó có thể kết thúc cả máy chủ, test runner hoặc ứng dụng khác đang sử dụng thư viện. Hãy trả kết quả lỗi hoặc ném ngoại lệ để tầng khởi chạy quyết định hành động.

## 5. Runtime.halt(status): dừng cưỡng bức JVM

`Runtime.getRuntime().halt(status)` yêu cầu JVM dừng ngay lập tức. Phương thức này bỏ qua quy trình shutdown có trật tự:

- Không chạy các shutdown hook chưa được khởi chạy.
- Không chờ các shutdown hook đang chạy hoàn tất.
- Không bảo đảm flush log, buffer hoặc dữ liệu ứng dụng.
- Không bảo đảm các khối `finally` hoặc `try-with-resources` được thực thi.
- Không cho các worker đang xử lý request hoàn thành theo quy trình ứng dụng.

Hệ điều hành vẫn thu hồi tài nguyên gắn với tiến trình sau khi tiến trình kết thúc, chẳng hạn bộ nhớ và handle của tiến trình. Tuy nhiên, điều đó không tương đương với việc ứng dụng đã hoàn tất ghi dữ liệu, commit giao dịch hoặc gửi thông báo đóng giao thức. Một tệp có thể bị đóng ở cấp OS nhưng dữ liệu đệm trong ứng dụng chưa được ghi; một giao dịch có thể bị bỏ dở.

### Khi nào Runtime.halt có thể xuất hiện?

Đây là API đặc biệt, chỉ nên cân nhắc trong các tình huống vận hành rất hẹp, ví dụ một cơ chế khẩn cấp cần chấm dứt JVM khi shutdown hook bị kẹt và tiến trình phải được kết thúc để supervisor khởi động lại. Trong đa số ứng dụng, `System.exit` hoặc quy trình graceful shutdown của framework là lựa chọn phù hợp hơn.

Không dùng `halt` như cách thay thế thông thường cho việc dừng executor, đóng socket hoặc giải phóng tài nguyên. Nó làm mất cơ hội dọn dẹp và có thể khiến trạng thái dữ liệu không nhất quán.

## 6. So sánh System.exit và Runtime.halt

| Hành vi | `System.exit(status)` / `Runtime.exit(status)` | `Runtime.halt(status)` |
|---|---|---|
| Bắt đầu shutdown có trật tự | Có | Không |
| Chạy shutdown hook chưa được khởi chạy | Có | Không |
| Chờ các hook hoàn tất | Có trong shutdown bình thường | Không |
| Bảo đảm chạy `finally` của luồng đang gọi | Không | Không |
| Bảo đảm đóng tài nguyên Java | Chỉ khi hook hoặc logic dọn dẹp thực hiện | Không |
| Trả mã trạng thái cho hệ điều hành | Có | Có |
| Mức độ cưỡng bức | Kết thúc sau quy trình shutdown | Dừng cưỡng bức |

Lưu ý: shutdown hook chỉ được chạy khi JVM có cơ hội bắt đầu shutdown có trật tự. Nếu tiến trình bị kill cưỡng bức, máy mất điện hoặc JVM crash nghiêm trọng, hook có thể không chạy dù ứng dụng đã đăng ký chúng.

## 7. Mã thoát tiến trình là gì?

Mã thoát (exit status hoặc exit code) là một giá trị số mà tiến trình trả về khi kết thúc. Hệ điều hành chuyển trạng thái này cho tiến trình cha hoặc môi trường gọi tiến trình. Shell, script triển khai, CI pipeline, scheduler và process supervisor có thể dùng mã thoát để quyết định bước tiếp theo.

Quy ước phổ biến:

| Mã | Ý nghĩa thường dùng |
|---|---|
| `0` | Thành công |
| Khác `0` | Có lỗi hoặc kết quả không thành công |
| `1` | Lỗi tổng quát theo quy ước ứng dụng |
| `2` | Sai cú pháp hoặc tham số đầu vào theo quy ước ứng dụng |
| Các mã khác | Có thể biểu diễn nhóm lỗi cụ thể do ứng dụng định nghĩa |

Ngoại trừ một số quy ước của shell và công cụ cụ thể, Java không áp đặt ý nghĩa chuẩn cho mọi mã khác 0. Ứng dụng cần tài liệu hóa bảng mã của chính nó để script và hệ thống giám sát diễn giải nhất quán.

### Mã thoát trên các hệ điều hành

Java nhận tham số kiểu `int`, nhưng cách hệ điều hành biểu diễn và truyền exit status phụ thuộc nền tảng:

- Trên hệ thống Unix-like, trạng thái kết thúc thông thường mà shell quan sát thường nằm trong khoảng 0–255. Các shell cũng có thể dùng quy ước riêng để biểu diễn việc tiến trình bị kết thúc bởi signal.
- Trên Windows, mã thoát tiến trình thường được biểu diễn bằng giá trị 32 bit trong process status.
- Công cụ trung gian, shell, container runtime hoặc supervisor có thể chuẩn hóa hoặc chuyển đổi mã trạng thái trước khi báo cho thành phần gọi.

Vì vậy, nếu cần tính tương thích đa nền tảng, nên dùng mã nhỏ, không âm và có ý nghĩa được tài liệu hóa. Đừng dựa vào việc một giá trị `int` bất kỳ sẽ được giữ nguyên qua mọi shell và hệ điều hành.

## 8. Thiết kế mã thoát cho ứng dụng dòng lệnh

Ứng dụng dòng lệnh nên có một tầng quyết định mã thoát. Tầng này phân loại lỗi và kết thúc tiến trình sau khi công việc cần thiết đã được đóng.

~~~java
public class ImportTool {
    public static void main(String[] args) {
        int status;

        try {
            runImport(args);
            status = 0;
        } catch (IllegalArgumentException e) {
            System.err.println("Tham số không hợp lệ: " + e.getMessage());
            status = 2;
        } catch (Exception e) {
            System.err.println("Không thể hoàn tất import: " + e.getMessage());
            status = 1;
        }

        if (status != 0) {
            System.exit(status);
        }
    }

    private static void runImport(String[] args) throws Exception {
        // Thực hiện công việc và đóng tài nguyên trước khi trả về.
    }
}
~~~

Trong ví dụ, mã thành công để `main` trả về tự nhiên; mã lỗi được trả qua `System.exit`. Trong chương trình thực tế, `runImport` nên dùng `try-with-resources` cho file, stream, connection và các tài nguyên có thể đóng. Nếu chọn gọi `System.exit(0)` cho cả trường hợp thành công, hãy bảo đảm công việc dọn dẹp đã hoàn tất trước lời gọi.

Một bảng mã đơn giản giúp shell xử lý kết quả:

| Mã ví dụ | Ý nghĩa của ImportTool | Hành động của script gọi |
|---|---|---|
| `0` | Import hoàn tất | Đánh dấu job thành công. |
| `1` | Lỗi trong lúc đọc hoặc ghi dữ liệu | Ghi nhận thất bại và báo vận hành. |
| `2` | Thiếu hoặc sai tham số | Hiển thị hướng dẫn sử dụng; không retry tự động. |
| `3` | Dịch vụ phụ thuộc không sẵn sàng | Có thể retry theo chính sách có giới hạn. |

Các mã trên chỉ là quy ước minh họa của ứng dụng, không phải chuẩn chung của JVM.

## 9. Đọc mã thoát từ shell và tiến trình cha

### Bash trên Linux hoặc macOS

Sau khi chạy một tiến trình, shell lưu mã thoát của lệnh gần nhất trong biến đặc biệt `$?`:

~~~bash
java -jar import-tool.jar input.csv
status=$?

echo "Exit code: $status"
if [ "$status" -eq 0 ]; then
  echo "Import thành công"
else
  echo "Import thất bại"
fi
~~~

Hãy lưu `$?` ngay sau lệnh cần kiểm tra vì một lệnh khác chạy tiếp theo sẽ thay đổi giá trị này.

### PowerShell trên Windows

Với tiến trình native được chạy trực tiếp, PowerShell lưu mã thoát trong `$LASTEXITCODE`:

~~~powershell
java -jar import-tool.jar input.csv
$status = $LASTEXITCODE
Write-Output "Exit code: $status"
~~~

### Windows Command Prompt

Trong CMD, có thể đọc mã thoát gần nhất bằng biến `%ERRORLEVEL%`:

~~~bat
java -jar import-tool.jar input.csv
echo Exit code: %ERRORLEVEL%
~~~

Khi đặt lệnh trong file batch, cần chú ý thời điểm mở rộng biến và cách dùng khối `if`; trong một số cấu trúc, delayed expansion có thể cần thiết.

### Tiến trình Java cha đọc kết quả của tiến trình con

Nếu Java khởi chạy một tiến trình khác bằng `ProcessBuilder`, có thể đọc mã thoát sau khi tiến trình con kết thúc:

~~~java
Process process = new ProcessBuilder("java", "-jar", "worker.jar")
    .inheritIO()
    .start();

int status = process.waitFor();
System.out.println("Worker exit code: " + status);
~~~

`waitFor()` chờ tiến trình con kết thúc và trả về mã thoát. Nếu chỉ gọi `exitValue()` trước khi tiến trình con kết thúc, phương thức có thể ném `IllegalThreadStateException`. Trong ứng dụng server, không nên chờ tiến trình con trên luồng xử lý request nếu thời gian chạy không được kiểm soát; hãy quản lý timeout và hủy tiến trình khi chính sách yêu cầu.

## 10. Graceful shutdown cho dịch vụ Java

Với dịch vụ chạy lâu, shutdown có trật tự thường gồm các bước:

1. Ngừng nhận công việc mới.
2. Báo cho load balancer hoặc service registry rằng instance không còn nhận request.
3. Cho request và tác vụ đang chạy một khoảng thời gian để hoàn thành.
4. Đóng executor, connection pool, client và tài nguyên dùng chung.
5. Flush log hoặc trạng thái cần lưu.
6. Kết thúc tiến trình với mã trạng thái phù hợp.

Một shutdown hook có thể là điểm bắt đầu cho quy trình này:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public class ServiceLifecycle {
    private final ExecutorService workers;
    private final Server server;

    public ServiceLifecycle(ExecutorService workers, Server server) {
        this.workers = workers;
        this.server = server;
    }

    public void registerShutdownHook() {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                server.stopAcceptingRequests();
                workers.shutdown();

                try {
                    if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
                        workers.shutdownNow();
                    }
                } catch (InterruptedException e) {
                    workers.shutdownNow();
                    Thread.currentThread().interrupt();
                }

                server.close();
            }, "service-shutdown")
        );
    }
}
~~~

Đây là khung minh họa; `Server` là kiểu do ứng dụng định nghĩa. Trong triển khai thật, cần bảo đảm `server.close()` cũng được gọi nếu bước chờ worker ném lỗi, có timeout cho từng giai đoạn và có thứ tự đóng phù hợp với dependency. Nếu server framework đã cung cấp lifecycle manager, nên dùng cơ chế đó thay vì tạo một hook riêng cạnh tranh với framework.

### Graceful shutdown cần giới hạn thời gian

Nếu ứng dụng chờ request mãi mãi, shutdown hook có thể không kết thúc. Dịch vụ thường cần một deadline cho toàn bộ quá trình dừng. Deadline này phải ngắn hơn thời gian grace period mà container hoặc supervisor cấp.

Ví dụ, nếu nền tảng chờ 30 giây trước khi kill cưỡng bức, ứng dụng có thể dành 20 giây để hoàn tất request và 5 giây để đóng tài nguyên, giữ lại một khoảng đệm. Con số cụ thể phải dựa trên SLA, thời gian xử lý request và chính sách triển khai.

## 11. Shutdown hook không phải cơ chế bảo đảm dữ liệu

Shutdown hook có ích nhưng không phải giao dịch bền vững. Các trường hợp sau có thể làm hook không chạy hoặc không hoàn tất:

- JVM crash do lỗi native, lỗi runtime nghiêm trọng hoặc lỗi phần cứng.
- Tiến trình bị `SIGKILL` hoặc bị kết thúc cưỡng bức.
- Máy chủ hoặc container bị tắt đột ngột, mất điện hoặc kernel crash.
- Hook bị deadlock, chờ vô hạn hoặc ném lỗi khiến công việc dọn dẹp dở dang.
- `Runtime.halt()` được gọi.

Nếu dữ liệu phải tồn tại qua mọi kiểu sự cố, hãy dùng cơ chế lưu trữ bền vững: transaction, write-ahead log, checkpoint, idempotent operation hoặc message acknowledgment. Hook có thể giúp flush dữ liệu trong shutdown có trật tự, nhưng không thay thế thiết kế durability.

Không dựa vào finalizer hoặc `Cleaner` để bảo đảm tài nguyên được giải phóng đúng lúc shutdown. Các cơ chế dọn dẹp dựa trên GC không có thời điểm thực thi xác định; trong shutdown cưỡng bức, chúng có thể không chạy.

## 12. Chẩn đoán vì sao tiến trình đã kết thúc

Khi một JVM biến mất khỏi hệ thống, cần phân biệt:

- Ứng dụng kết thúc bình thường sau khi không còn luồng non-daemon.
- Ứng dụng chủ động gọi `System.exit(status)`.
- JVM hoặc thư viện gọi `Runtime.halt(status)`.
- JVM crash và hệ điều hành kết thúc tiến trình.
- Supervisor hoặc người vận hành gửi tín hiệu dừng.
- Kernel/container OOM killer kết thúc tiến trình vì vượt giới hạn bộ nhớ.

Các nguồn bằng chứng hữu ích:

| Nguồn | Có thể cho biết |
|---|---|
| Log ứng dụng | Lý do ứng dụng quyết định dừng, lỗi trước shutdown, log từ hook. |
| Exit code | Mã trạng thái tiến trình báo về cho tiến trình cha hoặc shell. |
| GC log / JFR | Hoạt động JVM gần thời điểm kết thúc, nếu dữ liệu được ghi kịp thời. |
| `hs_err_pid*.log` | Thông tin crash report khi JVM tạo được tệp lỗi. |
| Container / supervisor event | Tín hiệu dừng, restart, OOM kill, thời điểm và trạng thái thoát. |
| OS event log / journal | Sự kiện process termination, signal, kernel hoặc service manager. |

Không nên suy luận nguyên nhân chỉ từ mã thoát. Một ứng dụng có thể trả mã 1 theo quy ước nội bộ, còn một tiến trình bị signal có thể được shell biểu diễn bằng một giá trị khác. Cần ghép mã thoát với log, sự kiện supervisor và thời điểm thực tế.

### Một số lệnh kiểm tra

Trên Linux:

~~~bash
# Chạy ứng dụng và ghi nhận mã thoát
java -jar service.jar
status=$?
printf 'exit=%s\n' "$status"

# Xem log service bằng systemd nếu ứng dụng được quản lý như service
journalctl -u my-java-service --since "10 minutes ago"

# Xem trạng thái và số lần restart của container bằng Docker
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}} {{.State.FinishedAt}}' my-container
~~~

Trên Windows, xem mã thoát bằng `$LASTEXITCODE` trong PowerShell hoặc `%ERRORLEVEL%` trong CMD; Event Viewer và log của service manager có thể cung cấp thêm thông tin về lý do tiến trình dừng.

## 13. Các lỗi thiết kế thường gặp

| Thiết kế | Hệ quả | Cách cải thiện |
|---|---|---|
| Gọi `System.exit` từ thư viện | Có thể kết thúc cả tiến trình host | Trả kết quả lỗi hoặc ném ngoại lệ cho caller. |
| Gọi `System.exit` trong khối `finally` trước khi đóng tài nguyên | Các bước cleanup phía sau không chạy | Đóng tài nguyên trước, quyết định exit status ở tầng ngoài cùng. |
| Hook chờ worker vô hạn | JVM không hoàn tất shutdown | Đặt deadline và chiến lược timeout. |
| Nhiều hook phụ thuộc thứ tự ngầm định | Dọn dẹp chạy sai thứ tự hoặc race | Gom công việc phụ thuộc vào một lifecycle coordinator. |
| Dùng `Runtime.halt` như cách dừng thông thường | Bỏ qua hook, flush và đóng tài nguyên | Dùng graceful shutdown; chỉ dùng halt trong cơ chế khẩn cấp được thiết kế rõ. |
| Trả mã 0 khi job thất bại | CI, scheduler hoặc supervisor hiểu nhầm là thành công | Chuẩn hóa mã thoát và kiểm tra mọi nhánh lỗi. |
| Dựa vào shutdown hook để bảo đảm dữ liệu | Mất dữ liệu khi crash hoặc bị kill cưỡng bức | Dùng transaction, checkpoint và ghi dữ liệu bền vững. |

## Ghi nhớ

`System.exit(status)` bắt đầu shutdown có trật tự và chạy shutdown hook; `Runtime.halt(status)` dừng cưỡng bức và bỏ qua các hook. Việc `main` trả về chỉ kết thúc luồng chính; JVM vẫn chạy nếu còn luồng non-daemon. Mã thoát giúp tiến trình cha, shell và hệ thống vận hành hiểu kết quả thực thi, nhưng quy ước cụ thể cần được ứng dụng định nghĩa và có thể chịu chuyển đổi theo nền tảng.

Hãy đóng tài nguyên trong luồng điều khiển bình thường, dùng shutdown hook cho công việc dọn dẹp cuối cùng có giới hạn thời gian, và chỉ dùng `System.exit` tại tầng sở hữu vòng đời tiến trình. Dành `Runtime.halt` cho trường hợp cưỡng bức đặc biệt khi đã chấp nhận rủi ro bỏ qua cleanup.
