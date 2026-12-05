# Vòng đời tệp tạm và thư mục làm việc theo tác vụ

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Tệp tạm và thư mục làm việc là tài nguyên runtime có chi phí thật: chúng chiếm dung lượng đĩa hoặc bộ nhớ của filesystem, inode, file descriptor và có thể chứa dữ liệu nhạy cảm. Nếu task tạo tệp nhưng không xóa, ứng dụng có thể cạn disk; nếu nhiều task dùng chung một thư mục/tên tệp, chúng có thể ghi đè hoặc đọc nhầm dữ liệu của nhau.

Một thiết kế an toàn gắn mỗi workspace với một owner và một vòng đời rõ ràng. Task tạo thư mục riêng, chỉ ghi trong phạm vi đó, đóng stream/channel sau khi dùng và xóa workspace khi hoàn tất hoặc thất bại. Với công việc nền có thể kéo dài qua request hoặc process restart, cần chính sách retention và cơ chế dọn tệp mồ côi có nhận diện owner, thay vì xóa mọi thư mục cũ theo một ngưỡng thời gian tùy tiện.

## 1. Tệp tạm và workspace theo task

**Tệp tạm (temporary file)** là tệp được tạo để hỗ trợ một bước xử lý trung gian, ví dụ upload, giải nén, chuyển đổi định dạng, tạo báo cáo, sort dữ liệu lớn hoặc ghi nội dung trước khi publish.

**Thư mục làm việc theo task (task workspace)** là thư mục riêng chứa toàn bộ tệp trung gian của một tác vụ. Một workspace có thể có:

- Tệp upload hoặc bản sao đầu vào.
- Tệp đã giải nén, chunk hoặc dữ liệu đã chuẩn hóa.
- Tệp kết quả chưa publish.
- Metadata, manifest, checkpoint hoặc trạng thái xử lý.
- Tệp phụ trợ do thư viện tạo trong quá trình xử lý.

Workspace riêng giúp cô lập tên tệp, đơn giản hóa cleanup và giới hạn phạm vi mà task được phép đọc/ghi. Khi task kết thúc, owner có thể xóa toàn bộ cây thư mục thay vì phải nhớ từng tệp trung gian.

### Vì sao không dùng một thư mục chung cho mọi task?

Nếu nhiều task cùng ghi `tmp/output.csv`, chúng có thể ghi đè dữ liệu của nhau. Nếu cleanup của task A xóa thư mục chung trong khi task B còn dùng, task B có thể nhận `NoSuchFileException` hoặc lỗi I/O. Một thư mục riêng theo task tạo ranh giới ownership:

```text
work-root/
  task-<unique-id-A>/
    input.bin
    normalized.dat
    result.tmp
  task-<unique-id-B>/
    input.bin
    result.tmp
```

Không dùng ID do client tự cung cấp trực tiếp làm tên đường dẫn. Sinh tên ngẫu nhiên/duy nhất bằng API tạo temp directory và lưu mapping giữa job ID nghiệp vụ với workspace path ở metadata được kiểm soát.

## 2. Thư mục tạm mặc định của JVM

Java thường lấy thư mục tạm mặc định từ system property `java.io.tmpdir`:

```java
String tempRoot = System.getProperty("java.io.tmpdir");
System.out.println("Temporary directory: " + tempRoot);
```

Giá trị này được thiết lập khi JVM khởi động và phụ thuộc hệ điều hành/cách triển khai. Trên Linux, thư mục thường là `/tmp` hoặc một đường dẫn do môi trường/container cấu hình; trên Windows, thường là thư mục temp của user hoặc hệ thống. Không hard-code `/tmp` nếu ứng dụng cần chạy đa nền tảng.

### Chọn temp root tường minh

Trong service, có thể cấu hình một root riêng như `/var/lib/my-service/work` hoặc một volume tạm được mount cho container. Ưu điểm:

- Có thể đặt quota, quyền truy cập và monitoring riêng.
- Tách dữ liệu tạm khỏi thư mục cài đặt ứng dụng.
- Có thể chọn filesystem phù hợp với kích thước, tốc độ và yêu cầu durability.
- Dễ tìm workspace của từng task khi điều tra lỗi.

Root phải tồn tại hoặc được tạo bởi component quản lý, có quyền phù hợp và nằm trên filesystem mà service được phép ghi. Không nên để task tùy ý chọn bất kỳ đường dẫn nào từ request.

## 3. Tạo tệp tạm bằng Files.createTempFile

`Files.createTempFile()` tạo tệp mới với tên duy nhất trong thư mục chỉ định hoặc thư mục tạm mặc định. API tạo file thay vì thực hiện kiểu “kiểm tra tồn tại rồi mới mở”, nhờ vậy tránh được race giữa bước kiểm tra và bước tạo.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path tempFile = Files.createTempFile("report-", ".part");
try {
    processInto(tempFile);
} finally {
    Files.deleteIfExists(tempFile);
}
```

Prefix và suffix giúp nhận diện loại tệp trong lúc debug; chúng không nên chứa secret, email, token hoặc dữ liệu cá nhân. Tên cuối cùng do provider tạo và không nên được suy đoán trước.

### Tạo trong root cụ thể

```java
Path tempRoot = Path.of("/var/lib/my-service/work");
Path tempFile = Files.createTempFile(tempRoot, "upload-", ".bin");
```

Overload nhận `Path dir` tạo tệp trong root đã chọn. Cần bảo đảm root tồn tại và chỉ user/service phù hợp có quyền truy cập. Nếu cần đảm bảo cùng filesystem với file đích để có thể atomic move, tạo temp file ngay trong thư mục cha của đích.

### Không tự tạo tên tạm dễ đoán

Tránh cách làm:

```java
Path temp = Path.of("/tmp/upload-" + userId + ".tmp");
if (!Files.exists(temp)) {
    Files.createFile(temp);
}
```

Đây là thao tác check-then-create có race condition. Một process khác có thể tạo hoặc thay thế path giữa hai bước; tên dễ đoán cũng tạo cơ hội cho symlink/path substitution attack trên thư mục dùng chung. Dùng `Files.createTempFile()` hoặc `createTempDirectory()` để tạo atomically với tên duy nhất.

## 4. Tạo thư mục làm việc riêng bằng Files.createTempDirectory

Với task có nhiều tệp trung gian, tạo một thư mục riêng là cách quản lý đơn giản:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path workRoot = Path.of("/var/lib/my-service/work");
Path workspace = Files.createTempDirectory(workRoot, "job-");

Path input = workspace.resolve("input.bin");
Path output = workspace.resolve("output.tmp");
```

`workspace.resolve()` tạo path con trong workspace. Nó không tự mở file. Tạo file con bằng `Files.newOutputStream`, `Files.createFile` hoặc API phù hợp khi cần.

### Workspace cần có một owner

Owner thường là service/job runner tạo workspace. Các helper được truyền `Path` workspace như một capability giới hạn phạm vi làm việc; chúng không tự ý xóa workspace. Khi owner kết thúc task, nó đóng resource còn mở và cleanup toàn bộ workspace.

Không để hai task cùng nhận ownership cleanup của một workspace. Nếu task cha tạo child task cùng sử dụng workspace, owner chỉ được xóa sau khi tất cả child task đã hoàn tất hoặc được cancel và xác nhận không còn truy cập.

## 5. Try-with-resources cho stream, channel và scope

Tạo tệp tạm không chỉ là tạo path. Mọi stream/channel mở trên tệp cũng phải được đóng:

```java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path temp = Files.createTempFile("export-", ".csv");
try {
    try (BufferedWriter writer = Files.newBufferedWriter(
            temp, StandardCharsets.UTF_8)) {
        writer.write("id,status");
        writer.newLine();
        writer.write("42,ready");
        writer.newLine();
    }
    validate(temp);
    publish(temp);
} finally {
    Files.deleteIfExists(temp);
}
```

Try-with-resources đóng writer trước khi validate/publish. `finally` xử lý việc xóa file dù xử lý thành công hay ném exception. Nếu `publish()` chuyển file tạm sang vị trí đích, `deleteIfExists()` an toàn khi file nguồn đã được move và không còn tồn tại.

### Gói workspace thành AutoCloseable

Để tránh lặp cleanup trong mọi job, có thể tạo một abstraction sở hữu workspace:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

final class TaskWorkspace implements AutoCloseable {
    private final Path root;

    TaskWorkspace(Path parent, String prefix) throws IOException {
        this.root = Files.createTempDirectory(parent, prefix);
    }

    Path root() {
        return root;
    }

    @Override
    public void close() throws IOException {
        if (!Files.exists(root, LinkOption.NOFOLLOW_LINKS)) {
            return;
        }

        Files.walkFileTree(root, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) throws IOException {
                Files.deleteIfExists(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                Files.deleteIfExists(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }
}
```

Sử dụng:

```java
try (TaskWorkspace workspace = new TaskWorkspace(workRoot, "job-")) {
    Path input = workspace.root().resolve("input.bin");
    process(input);
}
```

Ví dụ dùng `Files.walkFileTree()` để xóa lần lượt từng entry, không materialize toàn bộ path vào một list trong heap. Mặc định visitor không follow symbolic link: nếu workspace chứa symlink, nó xóa link thay vì đi vào cây đích. Trong code production, cần quyết định cách xử lý khi một file không xóa được: dừng và báo lỗi, hay tiếp tục xóa các entry khác rồi tổng hợp lỗi. Không được âm thầm bỏ qua cleanup failure.

### Cleanup có thể thất bại

File có thể còn mở, permission có thể thay đổi, antivirus/indexer có thể giữ handle, filesystem có thể read-only hoặc storage đã hết dung lượng. `close()` của workspace nên báo lỗi cleanup để owner ghi metric/log và có cơ chế retry/sweeper phù hợp. Không nên catch rồi bỏ qua toàn bộ `IOException`.

## 6. Xóa đệ quy an toàn

Java không có một API chuẩn duy nhất xóa toàn bộ directory tree trong một lời gọi. `Files.walkFileTree()` là lựa chọn rõ ràng để duyệt và xóa theo thứ tự:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

void deleteTree(Path root) throws IOException {
    if (!Files.exists(root, LinkOption.NOFOLLOW_LINKS)) {
        return;
    }

    Files.walkFileTree(root, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) throws IOException {
            Files.delete(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path dir, IOException error) throws IOException {
            if (error != null) {
                throw error;
            }
            Files.delete(dir);
            return FileVisitResult.CONTINUE;
        }
    });
}
```

`walkFileTree()` không follow symbolic link mặc định. Nếu một entry là symlink, visitor xử lý nó như file/link và xóa chính link đó; nó không đi vào cây đích. Điều này quan trọng khi cleanup workspace có thể chứa file do bên ngoài tạo.

### Không cleanup một path tùy ý

Trước khi xóa đệ quy, xác nhận path thuộc workspace do owner tạo. Không nhận một path từ request rồi gọi `deleteTree()` trực tiếp. Nếu root là `/var/lib/my-service/work`, workspace phải là một thư mục con được tạo bởi service và có metadata/ownership tương ứng.

Kiểm tra `normalize()`/`startsWith()` có thể giúp phát hiện path traversal về mặt lexical, nhưng không tự bảo vệ khỏi symlink được tạo đồng thời hoặc path substitution. Với dữ liệu không tin cậy, tốt nhất không cho caller chọn path; dùng workspace được tạo nội bộ. Trong môi trường threat model cao, cân nhắc filesystem permission riêng, `SecureDirectoryStream` khi provider hỗ trợ và tránh thao tác qua thư mục chia sẻ có thể bị attacker sửa.

## 7. Dùng deleteIfExists và xử lý lỗi

`Files.delete(path)` ném `NoSuchFileException` nếu path không tồn tại. `Files.deleteIfExists(path)` trả `false` nếu không có entry và `true` nếu xóa thành công.

```java
boolean deleted = Files.deleteIfExists(tempFile);
```

`deleteIfExists()` hữu ích trong cleanup vì file có thể đã được move hoặc xóa ở nhánh xử lý khác. Tuy nhiên, nó không làm cho mọi lỗi biến mất: permission denied, directory không rỗng, filesystem error hoặc file đang bị giữ có thể vẫn gây `IOException`.

### Cleanup lỗi không được che mất lỗi chính

Nếu task đã thất bại và cleanup cũng thất bại, cần giữ cả hai lỗi. Try-with-resources có cơ chế suppressed exception; với cleanup thủ công trong `finally`, nên log/attach cleanup exception làm suppressed thay vì ghi đè exception ban đầu.

Ví dụ cách xử lý tối giản:

```java
Throwable failure = null;
try {
    processWorkspace(workspace);
} catch (Throwable error) {
    failure = error;
    throw error;
} finally {
    try {
        deleteTree(workspace);
    } catch (IOException cleanupError) {
        if (failure != null) {
            failure.addSuppressed(cleanupError);
        } else {
            throw cleanupError;
        }
    }
}
```

Đây là ví dụ minh họa về giữ lỗi cleanup; code thực tế cần cân nhắc kiểu exception của method và không bắt `Throwable` nếu không có lý do. Dùng `AutoCloseable`/try-with-resources thường dễ quản lý hơn.

## 8. Tệp tạm trong pipeline upload và xử lý dữ liệu lớn

Không phải dữ liệu lớn nào cũng nên giữ toàn bộ trong heap. Có thể stream upload vào file tạm, xử lý theo chunk rồi xóa file khi hoàn tất:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path temp = Files.createTempFile(workRoot, "upload-", ".bin");
try {
    try (InputStream input = requestBody.openStream();
         OutputStream output = Files.newOutputStream(temp)) {
        input.transferTo(output);
    }
    validateAndProcess(temp);
} finally {
    Files.deleteIfExists(temp);
}
```

Ví dụ giả định `requestBody.openStream()` trả một stream mà task sở hữu. Nếu stream do framework/caller sở hữu, phải theo đúng hợp đồng ownership thay vì tự đóng. Trong production, không dùng `transferTo()` không giới hạn cho upload không tin cậy nếu chưa có giới hạn kích thước; cần đếm byte, áp quota và hủy khi vượt giới hạn.

### Giới hạn theo byte, không chỉ theo số file

Một task có thể tạo một file 20 GiB hoặc hàng nghìn file nhỏ. Giới hạn số file không đủ kiểm soát dung lượng. Nên đặt:

- Max upload bytes và max expanded bytes.
- Max số file/entry trong archive.
- Max tổng byte trong workspace.
- Max số task đồng thời tạo dữ liệu tạm.
- Max tuổi workspace và retention của job hoàn tất.
- Giới hạn số file mở đồng thời.

Với archive, cần phòng zip bomb: giới hạn kích thước giải nén, tỷ lệ nén, số entry, độ sâu thư mục và thời gian xử lý. Không tin `Content-Length` hoặc metadata archive là chính xác; đếm byte thực tế trong lúc đọc/ghi.

## 9. Workspace riêng cho tác vụ bất đồng bộ

Một request có thể submit job rồi kết thúc trước khi worker xử lý xong. Nếu workspace được tạo trong request scope và request cleanup xóa ngay khi trả response, worker có thể mất file đầu vào.

Phải xác định loại công việc:

- **Request-scoped task:** workspace sống đến khi task hoàn tất hoặc cancellation được xác nhận; request thread không xóa workspace chỉ vì caller timeout.
- **Durable background job:** workspace có owner là job service; trạng thái và path được lưu cùng job metadata; cleanup theo retention khi job terminal.
- **Child task:** nếu nhiều child task dùng cùng workspace, owner đợi tất cả child kết thúc trước khi xóa.

### Chuyển ownership rõ ràng

Khi request tạo job nền:

1. Tạo workspace trong root do service quản lý.
2. Ghi input vào workspace và xác minh hoàn tất.
3. Persist job record cùng workspace ID/path và trạng thái `QUEUED`.
4. Chuyển ownership cleanup sang job service/worker lifecycle.
5. Request trả `jobId`; không xóa workspace khi response kết thúc.
6. Worker cập nhật trạng thái, đóng mọi stream/channel và đánh dấu terminal.
7. Job retention policy quyết định khi nào xóa workspace.

Nếu process crash sau khi tạo workspace nhưng trước khi persist job record, workspace có thể mồ côi. Cần cơ chế sweeper phát hiện và dọn sau một khoảng grace period có kiểm tra ownership.

## 10. Timeout, cancellation và cleanup

Timeout của caller không tự dừng task nền. Khi task đang ghi tệp tạm, không được xóa workspace trong khi worker còn sử dụng file.

Một trình tự cancellation an toàn:

1. Ghi nhận yêu cầu cancel và phát cancellation token/interrupt.
2. Worker kiểm tra cancellation ở các điểm an toàn.
3. Dừng đọc/ghi mới và hủy thao tác I/O nếu API hỗ trợ.
4. Đóng stream, channel và resource đang mở trên worker.
5. Đảm bảo child task không còn truy cập workspace.
6. Worker xác nhận trạng thái `CANCELLED`.
7. Owner cleanup workspace và cập nhật cleanup status.

Không đánh dấu task `CANCELLED` chỉ vì `Future.cancel(true)` trả về `true`; worker có thể chưa dừng và file handle có thể còn mở. Nếu cleanup diễn ra trước khi I/O kết thúc, worker có thể gặp `NoSuchFileException`, `ClosedChannelException` hoặc ghi lại file sau khi cleanup.

### Windows và Linux có hành vi xóa file khác nhau

Trên Linux/Unix, một file có thể bị unlink khi vẫn còn file descriptor mở; tên file biến mất khỏi directory nhưng storage chỉ được giải phóng sau khi descriptor/mapping cuối cùng đóng. Trên Windows, việc xóa/rename thường bị ngăn khi một handle đang mở mà không cho phép delete sharing. Vì vậy, cleanup nên đóng channel/stream trước khi xóa và không dựa vào khác biệt OS để quản lý lifetime.

## 11. `deleteOnExit()` không phải cơ chế cleanup cho server

Java có `File.deleteOnExit()` để đăng ký một file xóa khi JVM kết thúc, nhưng không có API chuẩn tương đương để đăng ký xóa đệ quy toàn bộ directory tree. Cơ chế này có nhiều hạn chế:

- Chỉ chạy khi JVM kết thúc bình thường theo cơ chế shutdown hook; không đảm bảo khi process bị kill -9, crash hoặc host mất điện.
- Không giải quyết cleanup ngay sau mỗi task.
- Các path đã đăng ký thường được giữ trong bộ nhớ đến lúc JVM exit; service tạo hàng triệu temp file có thể làm danh sách đăng ký tăng mãi.
- Không tự xóa directory tree và các file con theo cách tổng quát.
- Không thay thế retention/sweeper cho job nền.

Chỉ cân nhắc `deleteOnExit()` cho số lượng nhỏ file tạm trong chương trình ngắn hạn. Với server chạy lâu, dùng owner scope, explicit delete và sweeper có kiểm soát.

## 12. Dọn tệp mồ côi sau crash

Explicit cleanup không thể chạy nếu process bị crash hoặc container bị kill. Vì vậy, hệ thống tạo nhiều workspace cần một cơ chế dọn orphan:

- Mỗi workspace có ID ngẫu nhiên và metadata như job ID, owner, createdAt, lastHeartbeat, state.
- Job service persist trạng thái trước hoặc ngay sau khi workspace được tạo theo một trình tự có thể phục hồi.
- Sweeper chỉ xem xét workspace do service quản lý, không quét/xóa toàn bộ temp root của host.
- Workspace đang có lease/heartbeat hợp lệ không bị xóa.
- Workspace terminal đã quá retention được xóa theo batch và giới hạn tốc độ.
- Workspace không có record tương ứng chỉ được xóa sau grace period và xác minh không thuộc process/replica đang hoạt động.

### Không chỉ dựa vào tuổi thư mục

Một job có thể chạy nhiều giờ mà không thay đổi file timestamp. Nếu sweeper xóa mọi thư mục cũ hơn một giờ, nó có thể xóa workspace đang hoạt động. Cần heartbeat/lease hoặc trạng thái job có thời hạn, và cơ chế tránh race giữa worker cập nhật heartbeat với sweeper xóa.

Trong hệ thống nhiều replica dùng chung filesystem, lease nên có owner ID và expiration được gia hạn định kỳ. Sweeper phải lấy quyền cleanup một cách nguyên tử trước khi xóa. Với local ephemeral disk riêng từng pod, chỉ process/pod owner dọn workspace của nó; dữ liệu cần tồn tại qua reschedule phải đặt ở durable storage.

## 13. Atomic publish từ file tạm

Một pattern hữu ích là ghi kết quả vào file tạm cùng filesystem với file đích, flush/close, xác minh nội dung rồi move sang tên cuối. Người đọc sẽ ít có khả năng thấy file đích ở trạng thái ghi dở.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path target = Path.of("/var/lib/my-service/reports/result.csv");
Path parent = target.getParent();
Path temp = Files.createTempFile(parent, ".result-", ".part");

try {
    writeReport(temp);
    validateReport(temp);
    try {
        Files.move(temp, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
    } catch (java.nio.file.AtomicMoveNotSupportedException unsupported) {
        Files.move(temp, target, StandardCopyOption.REPLACE_EXISTING);
    }
} finally {
    Files.deleteIfExists(temp);
}
```

`ATOMIC_MOVE` chỉ được hỗ trợ nếu provider/filesystem đáp ứng; move giữa hai filesystem thường không atomic. Khi dùng `ATOMIC_MOVE`, các option khác có thể bị bỏ qua và nếu target đã tồn tại, hành vi replace hay fail phụ thuộc implementation. Nếu cần thay thế file hiện hữu, hãy kiểm tra semantics của filesystem/provider hoặc publish sang tên duy nhất rồi cập nhật metadata/pointer theo một thao tác có tính nguyên tử phù hợp. Fallback không atomic cần được đánh giá theo yêu cầu consistency. Tạo temp file cùng parent là cách tăng khả năng cùng filesystem. Đóng mọi stream/channel trước khi move, đặc biệt trên Windows.

Nếu yêu cầu durability sau mất điện, atomic rename một mình chưa đủ cho mọi filesystem. Có thể cần `FileChannel.force(true)` cho nội dung và cơ chế đồng bộ directory metadata theo nền tảng; semantics phải được kiểm chứng trên filesystem triển khai.

## 14. Dung lượng đĩa, inode và quota

Disk space và inode là hai tài nguyên khác nhau:

- **Dung lượng byte:** số byte còn trống để lưu nội dung file.
- **Inode:** metadata entry của file/directory trên filesystem Unix-like; tạo rất nhiều file nhỏ có thể cạn inode dù còn nhiều byte.
- **File descriptor:** handle đang mở trong process; có thể cạn dù disk còn trống.
- **Quota:** giới hạn dung lượng hoặc số inode áp cho user/project/filesystem.
- **Ephemeral storage:** dung lượng tạm của node/container/pod, có thể bị giới hạn và bị thu hồi theo lifecycle môi trường.

Một job giải nén 1 triệu file nhỏ có thể cạn inode; một job tạo một file lớn có thể cạn byte; một job mở nhiều file cùng lúc có thể cạn FD. Cần đo riêng từng loại.

### Ước lượng disk budget

Một mô hình sizing:

\[
Disk_{peak} \approx N_{concurrent} \times S_{workspace,p99} + Disk_{retained} + Headroom
\]

Trong đó:

- `N_concurrent` là số task đồng thời có workspace.
- `S_workspace,p99` là dung lượng workspace ở percentile bảo thủ.
- `Disk_retained` là dữ liệu job đã hoàn tất nhưng còn trong retention.
- `Headroom` dành cho log, deploy, file hệ thống và biến động workload.

Ví dụ 30 job đồng thời, mỗi workspace p99 600 MiB, cộng 5 GiB dữ liệu giữ lại và 20% headroom có thể cần khoảng 27 GiB hoặc hơn. Đây là sizing sơ bộ; cần đo peak thực tế và tính cả inode, file copy tạm trong lúc atomic publish, archive expansion và dữ liệu do thư viện tạo.

## 15. Container và thư mục tạm trên tmpfs

Trong container, `/tmp` không nhất thiết nằm trên disk bền vững. Nó có thể nằm trên overlay filesystem, volume ephemeral hoặc `tmpfs`. Nếu là `tmpfs`, nội dung được tính vào memory accounting của kernel/cgroup theo cấu hình; ghi nhiều tệp tạm có thể làm container memory tăng và bị OOM dù Java heap ổn định.

Các điểm cần kiểm tra:

- `java.io.tmpdir` thực tế trong process.
- Mount type và dung lượng của filesystem chứa temp root.
- Container ephemeral storage request/limit hoặc quota tương đương.
- Cgroup memory nếu temp root là tmpfs.
- Node disk pressure và eviction policy của orchestrator.
- Dữ liệu temp có bị mất khi pod restart/reschedule hay không.

Không dùng `/tmp` cho dữ liệu cần tồn tại qua restart nếu chưa có bảo đảm persistence. Ngược lại, không đẩy mọi dữ liệu tạm sang persistent volume nếu workload cần tốc độ cao và dữ liệu có thể tái tạo; chọn storage theo durability và capacity cần thiết.

## 16. Kiểm tra dung lượng filesystem từ Java

`FileStore` cung cấp thông tin dung lượng của filesystem chứa một path:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

Path tempRoot = Path.of(System.getProperty("java.io.tmpdir"));
FileStore store = Files.getFileStore(tempRoot);

long total = store.getTotalSpace();
long usable = store.getUsableSpace();
long unallocated = store.getUnallocatedSpace();

System.out.printf("total=%d usable=%d unallocated=%d%n",
    total, usable, unallocated);
```

`getUsableSpace()` là dung lượng có thể dùng cho JVM/user theo thông tin filesystem provider cung cấp; `getUnallocatedSpace()` có thể khác do quota/reserved blocks. Các giá trị là snapshot và có thể thay đổi ngay sau khi đọc. Không dùng một lần kiểm tra free space để bảo đảm lần ghi tiếp theo chắc chắn thành công; vẫn phải xử lý `IOException`/`FileSystemException` khi disk đầy.

### Lệnh quan sát trên Linux

```bash
# Dung lượng byte theo filesystem
df -h /var/lib/my-service/work

# Inode còn trống
df -i /var/lib/my-service/work

# Dung lượng workspace theo thư mục
du -sh /var/lib/my-service/work/*

# File đã unlink nhưng process vẫn giữ descriptor
lsof +L1
```

`lsof +L1` hữu ích khi `df` báo disk đã dùng nhiều nhưng `du` không tìm thấy file tương ứng: file đã bị xóa khỏi directory nhưng vẫn được process giữ mở. Disk block chỉ được thu hồi khi descriptor/mapping cuối cùng được đóng.

## 17. Bảo mật và quyền truy cập tệp tạm

Tệp tạm có thể chứa nội dung upload, dữ liệu khách hàng, access token, báo cáo hoặc dữ liệu đã giải mã. Cần bảo vệ như dữ liệu thật, không coi “temporary” là “không nhạy cảm”.

### Tạo trong thư mục riêng, quyền tối thiểu

- Dùng temp root do service sở hữu, không dùng thư mục dùng chung có quyền ghi cho mọi user nếu không cần.
- Tạo file/directory bằng API duy nhất, không dự đoán tên trước.
- Hạn chế quyền đọc/ghi theo service user; trên POSIX có thể đặt permission owner-only khi tạo nếu provider hỗ trợ.
- Không đặt secret hoặc thông tin cá nhân trong prefix/suffix/tên file.
- Không log nội dung file hoặc path chứa dữ liệu nhạy cảm nếu không cần.
- Mã hóa dữ liệu tạm nếu threat model và chính sách yêu cầu.
- Xóa dữ liệu sau retention; lưu ý xóa file thông thường không đảm bảo secure erase trên SSD, copy-on-write filesystem hoặc storage có snapshot.

Ví dụ tạo directory với POSIX permission khi filesystem hỗ trợ:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

Path privateWorkspace = Files.createTempDirectory(
    workRoot,
    "job-",
    PosixFilePermissions.asFileAttribute(
        PosixFilePermissions.fromString("rwx------")));
```

API POSIX attributes không được hỗ trợ trên mọi provider/OS; cần chọn chiến lược ACL/permission tương ứng và xử lý `UnsupportedOperationException`/`IOException` theo nền tảng. Không giả định permission mặc định giống nhau ở mọi hệ thống.

### Tránh path traversal và symlink attack

Không nối trực tiếp tên file do user gửi vào workspace:

```java
// Không an toàn nếu fileName đến từ request mà không kiểm soát
Path target = workspace.resolve(fileName);
```

Tên như `../../config.yml` có thể thoát khỏi workspace. Nếu cần giữ tên gốc, lấy riêng tên file cuối (`getFileName()`), kiểm tra quy tắc ký tự/độ dài, tạo tên server-side mới và xác nhận path nằm trong workspace. Với môi trường có attacker local cùng quyền truy cập thư mục, còn phải phòng symlink race; lexical normalization đơn thuần không đủ.

Với archive entry, có thể kiểm tra path traversal theo cách cơ bản sau:

```java
Path root = workspace.toAbsolutePath().normalize();
Path target = root.resolve(entryName).normalize();
if (!target.startsWith(root)) {
    throw new IOException("Archive entry escapes workspace");
}
```

Đây là kiểm tra lexical chống Zip Slip, không phải hàng rào đầy đủ trước symlink do một actor khác tạo đồng thời. Workspace nên riêng tư, không cho process không tin cậy sửa cây thư mục trong lúc giải nén; nếu threat model cho phép local attacker, cần thêm kiểm soát filesystem phù hợp.

## 18. File tạm và memory-mapped file

Một số pipeline dùng `FileChannel.map()` để truy cập file lớn qua `MappedByteBuffer`. Mapping có lifetime khác với channel và file path:

- Đóng `FileChannel` không tự động unmap `MappedByteBuffer`.
- Xóa path trên Unix có thể làm tên file biến mất trong khi mapping vẫn giữ các page; dung lượng có thể chưa được thu hồi cho đến khi mapping được giải phóng.
- Trên Windows, xóa/rename file đang mapped có thể bị từ chối tùy sharing semantics.
- `MappedByteBuffer` truyền thống không cung cấp `close()` công khai để unmap xác định.

Nếu workspace chứa mapped temp file, owner cần đợi mọi consumer ngừng truy cập mapping trước khi xóa file. Với JDK hỗ trợ overload `FileChannel.map(..., Arena)` của Foreign Function & Memory API, có thể gắn mapping với lifetime của `Arena`; đóng arena giải phóng segment mapping theo contract API. Hãy kiểm tra JDK target và không trộn lẫn semantics này với `MappedByteBuffer` truyền thống.

## 19. Dọn workspace theo batch và kiểm soát tải

Sweeper hoặc job cleanup có thể tự trở thành nguồn tải lớn nếu xóa hàng trăm nghìn file cùng lúc. Nên:

- Xóa theo batch có giới hạn số entry hoặc thời gian mỗi vòng.
- Giới hạn số cleanup worker và tránh chạy song song nhiều sweeper trên cùng root.
- Ưu tiên workspace terminal/expired; không xóa workspace có lease hợp lệ.
- Ghi metric số file/byte đã xóa, lỗi cleanup và tuổi workspace còn lại.
- Tránh quét toàn bộ filesystem; chỉ quét root được service sở hữu.
- Dùng backoff khi filesystem lỗi hoặc đang có disk pressure.

Nếu cleanup thất bại vì file còn mở, xác định process/FD owner trước khi retry. Lặp `deleteIfExists()` liên tục không đóng handle và có thể tạo log noise.

## 20. Chẩn đoán disk leak và temp file tích tụ

Khi disk usage tăng, hãy phân biệt các nguyên nhân:

1. **Workspace chưa cleanup:** task hoàn tất nhưng directory vẫn còn.
2. **Task chạy quá lâu:** workspace vẫn thuộc job active, có thể hợp lệ nhưng cần kiểm tra progress/lease.
3. **File đã xóa nhưng còn mở:** `df` cao, `du` thấp; kiểm tra `lsof +L1`.
4. **Nhiều file nhỏ:** byte còn trống nhưng inode cạn; kiểm tra `df -i`.
5. **Tmpfs memory pressure:** `/tmp` nằm trên tmpfs và memory cgroup tăng.
6. **Archive expansion:** dữ liệu giải nén lớn hơn input nhiều lần.
7. **Retention quá dài:** job terminal vẫn giữ kết quả/tệp tạm lâu hơn yêu cầu.
8. **Nhiều replica dùng chung volume:** sweeper hoặc owner không phân biệt workspace của replica khác.

### Quy trình điều tra

1. Xác định filesystem/mount chứa temp root và quota/limit áp dụng.
2. Đo byte, inode, open FD và cgroup memory nếu tmpfs.
3. Phân nhóm workspace theo state, owner, age và job ID.
4. Tìm workspace lớn nhất và số file nhiều nhất.
5. Đối chiếu task/job đang chạy, heartbeat, executor queue và cancellation state.
6. Kiểm tra file deleted-but-open và process giữ descriptor.
7. Kiểm tra archive extraction, upload size và retry có tạo nhiều bản sao không.
8. Xóa workspace terminal/mồ côi theo chính sách có kiểm soát.
9. Sửa owner lifecycle, retention, quota hoặc admission control.
10. Theo dõi disk/inode/FD trend qua nhiều chu kỳ tải và restart.

## 21. Metrics và cảnh báo

Nên theo dõi ít nhất:

| Metric | Ý nghĩa |
|---|---|
| Temp bytes used | Tổng byte workspace đang dùng |
| Temp file count | Số file/entry tạm còn tồn tại |
| Workspace count by state | Số workspace queued/running/terminal/orphan |
| Oldest workspace age | Tuổi workspace lâu nhất theo state |
| Cleanup success/failure | Tỷ lệ xóa thành công và lỗi cleanup |
| Cleanup latency | Thời gian dọn một workspace/batch |
| Open file descriptors | Số FD process đang giữ so với limit |
| Filesystem usable bytes | Dung lượng có thể sử dụng |
| Free inode count | Số inode còn trống trên filesystem hỗ trợ inode |
| Container ephemeral storage | Dung lượng tạm theo quota/container runtime |
| Tmpfs usage/cgroup memory | Memory bị dùng bởi tmpfs nếu áp dụng |
| Task concurrency and workspace size | Quan hệ tải đồng thời với dung lượng tạm |

### Cảnh báo theo headroom

- Dung lượng usable xuống dưới ngưỡng an toàn hoặc tăng tốc độ sử dụng bất thường.
- Inode còn ít dù byte còn nhiều.
- Workspace terminal tồn tại quá retention.
- Cleanup failure liên tục hoặc orphan count tăng.
- Open FD tiến gần process limit.
- Ephemeral storage gần quota hoặc node báo disk pressure.
- Tmpfs usage làm cgroup memory tiến gần memory limit.

Ngưỡng phải tính theo tốc độ tăng và thời gian cần để xử lý sự cố. Nếu disk còn 10% nhưng đang tăng 5% mỗi phút, cảnh báo cần sớm hơn trường hợp disk ổn định ở mức 10%.

## 22. Ví dụ tổng hợp: xử lý archive theo workspace riêng

Một service nhận file ZIP, giải nén, kiểm tra từng entry rồi tạo một file kết quả. Thiết kế có thể:

1. Xác thực kích thước upload và giới hạn số entry/expanded bytes.
2. Tạo workspace riêng bằng `Files.createTempDirectory(workRoot, "import-")`.
3. Stream upload vào file trong workspace với byte counter và giới hạn thực tế.
4. Giải nén từng entry, xác thực path sau khi resolve để ngăn Zip Slip/path traversal.
5. Xử lý file theo batch, không mở tất cả file cùng lúc.
6. Ghi output vào file tạm trong workspace.
7. Đóng mọi stream/channel, validate output rồi atomic move sang vùng publish nếu cùng filesystem hỗ trợ.
8. Ghi trạng thái job và cleanup workspace trong owner lifecycle.
9. Nếu job nền, giữ workspace đến khi worker terminal; nếu process crash, sweeper phục hồi theo metadata/lease.
10. Theo dõi bytes, inode, FD, duration, cleanup failure và ephemeral storage.

Khi job bị cancel, worker dừng giữa các entry, đóng stream/channel và xác nhận đã ngừng truy cập workspace. Sau đó owner mới xóa cây thư mục. Nếu job cần resume, không xóa workspace; lưu checkpoint và tiếp tục theo lifecycle durable job.

## 23. Checklist review

Khi review code tạo file tạm hoặc workspace, hãy kiểm tra:

1. Temp root lấy từ cấu hình/`java.io.tmpdir` hay hard-code không phù hợp?
2. File/directory được tạo bằng API duy nhất hay tên dễ đoán/check-then-create?
3. Mỗi task có workspace riêng và một owner cleanup rõ ràng không?
4. Mọi stream/channel có try-with-resources và đóng trước khi xóa/move không?
5. Cleanup chạy trên success, exception, timeout, cancellation và shutdown không?
6. Child task đã kết thúc trước khi owner xóa workspace chưa?
7. Có giới hạn upload bytes, expanded bytes, file count và workspace size không?
8. Có giới hạn task concurrency, disk quota, inode và open FD không?
9. Workspace có metadata/lease để sweeper phân biệt active với orphan không?
10. Có xử lý cleanup failure và retry có kiểm soát không?
11. Có path traversal/symlink risk khi xử lý tên file hoặc archive entry không?
12. Có biết temp root nằm trên disk, ephemeral volume hay tmpfs không?
13. Nếu dùng memory mapping, lifetime mapping có được quản lý riêng với channel không?
14. Có metric bytes, file count, workspace age, cleanup, FD và filesystem headroom không?

## 24. Những điểm cần ghi nhớ

- `Path` chỉ biểu diễn đường dẫn; `Files.createTempFile()` và `createTempDirectory()` tạo resource thực tế trong filesystem.
- Dùng temp root do service quản lý và workspace riêng cho từng task để tránh collision và cleanup nhầm.
- Owner tạo workspace chịu trách nhiệm đóng stream/channel và xóa workspace đúng lúc; child task phải kết thúc trước cleanup.
- Dùng try-with-resources cho mọi stream/channel và `finally`/`AutoCloseable` cho cleanup workspace.
- `deleteIfExists()` hỗ trợ cleanup idempotent nhưng vẫn có thể ném lỗi permission, filesystem hoặc file đang được giữ.
- Không dùng tên tạm dễ đoán hoặc check-then-create; tránh path traversal và symlink attack.
- `deleteOnExit()` không phù hợp làm cơ chế cleanup chính cho server chạy lâu.
- Durable background job cần metadata/lease/retention và sweeper để dọn workspace mồ côi sau crash.
- Giới hạn byte, số file, concurrency và retention; disk bytes, inode, FD và tmpfs memory là các budget khác nhau.
- Đóng `FileChannel` không tự unmap `MappedByteBuffer`; mapping có lifetime riêng.
- Theo dõi temp bytes, file count, workspace age, cleanup failure, open FD, inode và container ephemeral storage.

Quản lý vòng đời tệp tạm và thư mục làm việc theo task giúp dữ liệu trung gian được cô lập, giải phóng đúng lúc và không tích tụ qua nhiều request hoặc lần triển khai. Hãy tạo workspace có owner, giới hạn tài nguyên ngay từ đầu, cleanup sau khi mọi consumer dừng và có sweeper an toàn cho các trường hợp process không thể tự dọn.
