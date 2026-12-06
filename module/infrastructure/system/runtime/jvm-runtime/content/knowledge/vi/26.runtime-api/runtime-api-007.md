# ProcessBuilder và quản lý luồng vào/ra khi chạy chương trình ngoài

## Mục tiêu bài học

Ứng dụng Java đôi khi cần gọi chương trình bên ngoài để chuyển đổi tệp, nén dữ liệu, chạy công cụ hệ thống, gọi script đã được kiểm soát hoặc tích hợp một native utility. Java cung cấp ProcessBuilder để cấu hình và khởi chạy process, còn Process đại diện cho tiến trình con và ba luồng chuẩn của nó: stdin, stdout và stderr.

Việc gọi được chương trình mới chỉ là bước đầu. Parent process và child process giao tiếp qua các pipe có dung lượng hữu hạn. Nếu parent chờ child kết thúc mà không đọc output, child có thể bị chặn khi pipe đầy. Nếu parent đọc stdout đến EOF rồi mới đọc stderr, child có thể bị chặn trên stderr và không bao giờ đóng stdout. Nếu parent ghi quá nhiều stdin trong khi không drain output, hai bên cũng có thể chờ nhau. Đây là nhóm lỗi deadlock thường gặp khi dùng ProcessBuilder.

Bài học này trình bày vòng đời process, ánh xạ ba luồng chuẩn, cách đọc stdout/stderr đồng thời, gửi stdin và EOF, redirect output, giới hạn dung lượng capture, timeout, xử lý interruption, exit code và dọn dẹp process con. Bài học cũng đề cập charset, bảo mật khi xây dựng command, working directory, environment và cách quan sát lỗi trong production.

Sau bài học, bạn có thể:

- Tạo process bằng ProcessBuilder với executable và từng argument riêng biệt.
- Cấu hình working directory, environment và redirect.
- Hiểu ánh xạ stdin, stdout, stderr qua API Process.
- Giải thích pipe backpressure và các dạng deadlock khi đọc/ghi tuần tự.
- Drain stdout và stderr đồng thời mà không làm tăng heap vô hạn.
- Gửi input cho child và đóng stdin để báo EOF.
- Chờ process với timeout, đọc exit code và xử lý interruption.
- Dừng process cùng descendants theo chính sách phù hợp.
- Chọn giữa capture trong memory, ghi file, inheritIO và redirect.
- Xử lý charset, output nhị phân, lỗi khởi chạy và dữ liệu nhạy cảm.
- Thiết kế wrapper chạy chương trình ngoài có giới hạn tài nguyên và có thể quan sát.

## 1. ProcessBuilder và Process

### 1.1. Vai trò của ProcessBuilder

ProcessBuilder mô tả cách tạo một process mới. Nó giữ:

- Command: executable và danh sách argument.
- Working directory.
- Environment variables.
- Cách nối stdin, stdout và stderr.
- Cấu hình gộp stderr vào stdout.

Khi gọi `start()`, JVM yêu cầu hệ điều hành tạo process và trả về một đối tượng Process. Mỗi lần start tạo một process mới; thay đổi builder sau đó không thay đổi process đã chạy.

Nên tạo ProcessBuilder riêng cho mỗi lần thực thi nếu các lần gọi có command, environment hoặc redirect khác nhau. ProcessBuilder có trạng thái mutable; không chia sẻ một builder rồi sửa đồng thời từ nhiều thread.

### 1.2. Truyền command theo danh sách argument

Cách thông thường:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/grep",
    "-n",
    "ERROR",
    "/var/log/app.log"
);

Process process = builder.start();
~~~

Mỗi phần tử trong danh sách là một argument riêng. Khoảng trắng trong một argument được giữ nguyên mà không cần tự thêm dấu quote kiểu shell.

ProcessBuilder không tự chạy command qua shell. Ví dụ, nó không tự mở rộng wildcard, pipe, redirect hoặc biến môi trường theo cú pháp shell. Nếu cần pipeline hoặc shell expression, phải gọi shell một cách tường minh và xử lý quoting theo đúng OS.

Tránh ghép input không tin cậy thành một chuỗi command rồi chuyển cho shell. Hãy dùng executable allowlist và truyền từng argument riêng để giảm nguy cơ command injection.

### 1.3. Khác biệt với Runtime.exec

Runtime.exec có các overload nhận String hoặc String array và cuối cùng cũng tạo process. ProcessBuilder thường phù hợp hơn khi cần cấu hình rõ ràng:

- Working directory.
- Environment.
- Redirect.
- Gộp stderr/stdout.
- Tái sử dụng cấu hình builder có kiểm soát.

Không nên dựa vào việc split một command string bằng khoảng trắng để tạo argument. Đường dẫn hoặc tham số có thể chứa spaces, quotes và ký tự đặc biệt.

### 1.4. Khởi chạy có thể thất bại

`start()` có thể ném IOException nếu:

- Executable không tồn tại.
- File không có quyền execute.
- Working directory không hợp lệ.
- OS từ chối tạo process do resource limit.
- Không tìm thấy executable trong PATH.
- Cấu hình redirect hoặc file đích không hợp lệ.

SecurityException cũng có thể xảy ra trong môi trường có security restrictions. Bắt lỗi khởi chạy riêng với exit code của process: nếu start thất bại thì chưa có child process để chờ exit code.

## 2. Cấu hình working directory và environment

### 2.1. Working directory

Mặc định child thường kế thừa working directory hiện tại của parent process. Có thể đặt rõ:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "/opt/tools/converter",
    "--input",
    "input.dat"
);

builder.directory(new File("/srv/app/jobs/job-42"));
Process process = builder.start();
~~~

Working directory ảnh hưởng tới:

- Đường dẫn tương đối.
- File cấu hình được chương trình ngoài tìm kiếm.
- Log và output file.
- Script có tham chiếu tới file khác.
- Hành vi của chương trình phụ thuộc current directory.

Trong service, không dựa vào working directory tình cờ của launcher. Hãy đặt directory rõ ràng và xác minh quyền truy cập.

### 2.2. Environment variables

Builder mặc định kế thừa environment của parent process. Có thể đọc và chỉnh:

~~~java
Map<String, String> env = builder.environment();
env.put("LANG", "C.UTF-8");
env.put("APP_MODE", "batch");
~~~

Dùng `env.clear()` chỉ khi có chủ đích tạo môi trường tối thiểu. Xóa toàn bộ environment có thể làm mất PATH, HOME, system root, locale hoặc biến mà executable cần.

Không đưa secret vào command line nếu có lựa chọn an toàn hơn. Command line có thể xuất hiện trong process listing, diagnostic report hoặc audit log. Environment cũng có thể bị lộ qua công cụ quản trị; cần áp dụng quyền và chính sách phù hợp.

### 2.3. Environment không phải sandbox

Giới hạn environment không tự cô lập process. Child thường chạy với quyền OS của parent và có thể đọc/ghi tài nguyên mà user đó được phép truy cập.

Nếu chạy tool không tin cậy, cần sandbox hoặc container, user riêng, filesystem/network policy và resource limits ở cấp OS. ProcessBuilder chỉ cấu hình cách khởi chạy, không phải cơ chế bảo mật toàn diện.

## 3. Ba luồng chuẩn của Process

### 3.1. Ánh xạ API

Đối tượng Process cung cấp ba stream có tên dễ gây nhầm:

| API | Hướng dữ liệu nhìn từ Java parent | Ý nghĩa |
|---|---|---|
| `process.getOutputStream()` | Parent ghi vào | stdin của child |
| `process.getInputStream()` | Parent đọc từ | stdout của child |
| `process.getErrorStream()` | Parent đọc từ | stderr của child |

Tên được đặt theo góc nhìn của process Java:

- OutputStream của Process là nơi parent gửi dữ liệu đi.
- InputStream của Process là nơi parent nhận dữ liệu từ child.

Hãy nhớ ánh xạ này trước khi viết code. Đọc nhầm stream có thể làm chương trình chờ mãi hoặc bỏ lỡ lỗi.

### 3.2. stdin

`getOutputStream()` nối tới standard input của child nếu stdin đang được cấu hình PIPE.

Parent có thể gửi bytes:

~~~java
try (OutputStream childInput = process.getOutputStream()) {
    childInput.write("hello\n".getBytes(StandardCharsets.UTF_8));
    childInput.flush();
}
~~~

Đóng stream báo cho child biết parent đã kết thúc input và child sẽ nhận EOF khi đọc tiếp. Nhiều command chỉ xử lý xong sau khi thấy EOF.

Nếu không đóng stdin, child có thể tiếp tục chờ thêm dữ liệu và không kết thúc dù parent đã ghi xong.

### 3.3. stdout

`getInputStream()` đọc standard output của child. Dữ liệu có thể là:

- Text.
- JSON/XML.
- Binary data.
- Progress output.
- Dữ liệu streaming.

Không giả định stdout luôn là UTF-8 hoặc luôn là text. Nếu output là binary, xử lý như bytes. Nếu là text, cần biết charset của chương trình con.

### 3.4. stderr

`getErrorStream()` đọc standard error của child. Nhiều chương trình dùng stderr cho warning, diagnostic và error messages; một số chương trình cũng ghi progress hoặc thông tin trạng thái vào stderr.

Exit code và stderr là hai tín hiệu khác nhau. Một process có thể trả exit code 0 nhưng vẫn ghi warning vào stderr; hoặc exit code khác 0 nhưng stderr trống.

### 3.5. Đóng stream

Sau khi không còn cần giao tiếp:

- Đóng stdin để gửi EOF.
- Đọc stdout/stderr đến EOF hoặc đóng khi process đã kết thúc và output không còn cần.
- Đóng stream trong finally/try-with-resources.
- Không để reader task sống mãi sau khi process đã bị terminate.

Nếu stdout/stderr được redirect ra file hoặc inheritIO, các stream tương ứng từ Process có thể trở thành stream không có dữ liệu để đọc. Hãy kiểm tra cấu hình redirect trước khi gọi API stream.

## 4. Pipe có dung lượng hữu hạn và backpressure

### 4.1. Pipe không phải buffer vô hạn

Khi stdout/stderr được nối qua PIPE, OS cung cấp một buffer hữu hạn. Nếu child ghi nhanh hơn parent đọc, buffer sẽ đầy. Khi đó lệnh write của child có thể block cho đến khi parent đọc bớt dữ liệu.

Đây là backpressure bình thường của pipe. Vấn đề xuất hiện khi parent không đọc vì đang chờ một hành động khác của child.

### 4.2. Deadlock: chờ process trước khi đọc output

Mẫu lỗi:

~~~java
Process process = new ProcessBuilder("verbose-tool").start();

int exitCode = process.waitFor(); // Có thể deadlock
String output = new String(
    process.getInputStream().readAllBytes(),
    StandardCharsets.UTF_8
);
~~~

Nếu child ghi nhiều stdout hoặc stderr, pipe có thể đầy. Child block khi ghi và không thể kết thúc. Parent lại đang chờ child kết thúc nên không đọc pipe. Hai bên chờ nhau.

Cách sửa là bắt đầu drain output ngay sau khi start process, trước khi waitFor.

### 4.3. Deadlock: đọc stdout rồi mới đọc stderr

Mẫu lỗi:

~~~java
String stdout = readAll(process.getInputStream());
String stderr = readAll(process.getErrorStream());
int exitCode = process.waitFor();
~~~

Giả sử child ghi nhiều stderr trong khi parent đang chờ stdout đến EOF. Nếu stderr pipe đầy, child block và không thể đóng stdout. Parent tiếp tục chờ EOF trên stdout. Deadlock xảy ra.

Đọc hai stream đồng thời, hoặc gộp stderr vào stdout nếu không cần phân biệt nguồn.

### 4.4. Deadlock khi parent ghi stdin

Parent có thể đang ghi một lượng input lớn trong khi child đồng thời ghi stdout/stderr. Nếu parent chỉ tập trung ghi và không có reader, output pipe có thể đầy. Child block khi ghi và ngừng đọc stdin; parent block khi ghi stdin.

Vì vậy, nếu giao tiếp hai chiều có thể lớn, hãy khởi động reader cho stdout và stderr trước khi ghi input.

### 4.5. Ba cách giải quyết

1. **Drain đồng thời:** dùng hai reader tasks để đọc stdout và stderr song song.
2. **Redirect:** ghi output vào file hoặc inheritIO để parent không phải drain pipe.
3. **Gộp stderr:** dùng redirectErrorStream(true) nếu chấp nhận mất phân biệt stdout/stderr.

Không chọn cách chỉ dựa trên độ ngắn của output nếu chương trình ngoài có thể thay đổi behavior theo input hoặc version.

## 5. Đọc stdout và stderr đồng thời

### 5.1. Dùng ExecutorService

Có thể dùng hai task độc lập:

~~~java
ExecutorService readers = Executors.newFixedThreadPool(2);

CompletableFuture<Captured> stdoutFuture =
    CompletableFuture.supplyAsync(
        () -> drain(process.getInputStream(), MAX_CAPTURE_BYTES),
        readers
    );

CompletableFuture<Captured> stderrFuture =
    CompletableFuture.supplyAsync(
        () -> drain(process.getErrorStream(), MAX_CAPTURE_BYTES),
        readers
    );
~~~

Hai reader bắt đầu chạy gần như ngay sau khi process được tạo. Parent có thể gửi stdin và chờ process trong khi output tiếp tục được drain.

Dùng pool có đủ worker cho mọi pipe cần đọc. Nếu chạy nhiều process đồng thời, không tạo pool hai thread riêng cho từng process một cách vô hạn; hãy dùng executor có giới hạn và capacity planning.

### 5.2. Không giữ output vô hạn trong heap

`readAllBytes()` tiện lợi nhưng đọc toàn bộ output vào một byte array. Nếu child có thể ghi nhiều GiB hoặc output không bị giới hạn, cách này có thể làm heap tăng mạnh hoặc gây OutOfMemoryError.

Các lựa chọn:

- Giới hạn số byte giữ trong memory.
- Ghi output streaming vào file.
- Đưa dữ liệu qua parser streaming.
- Giữ một phần đầu/cuối cùng tổng byte đã đọc.
- Áp dụng quota và retention cho output file.

Nếu giới hạn capture, vẫn phải tiếp tục đọc và bỏ phần vượt giới hạn. Dừng đọc ngay khi đạt cap sẽ làm pipe đầy và có thể block child.

### 5.3. Ví dụ drain có giới hạn

~~~java
static final class Captured {
    final byte[] prefix;
    final long totalBytes;

    Captured(byte[] prefix, long totalBytes) {
        this.prefix = prefix;
        this.totalBytes = totalBytes;
    }

    boolean truncated() {
        return totalBytes > prefix.length;
    }
}

static Captured drain(InputStream input, int maxBytes)
        throws IOException {
    ByteArrayOutputStream kept =
        new ByteArrayOutputStream(Math.min(maxBytes, 8192));
    byte[] buffer = new byte[8192];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        total += count;

        int remaining = maxBytes - kept.size();
        if (remaining > 0) {
            kept.write(buffer, 0, Math.min(count, remaining));
        }
        // Phần vượt cap vẫn được đọc và bỏ để pipe không bị đầy.
    }

    return new Captured(kept.toByteArray(), total);
}
~~~

Class này giữ tối đa maxBytes đầu tiên nhưng vẫn drain tới EOF. Metadata totalBytes cho biết output đã bị cắt hay chưa.

Trong production, cần đặt cap riêng cho stdout và stderr, ghi nhận truncation và không ghi nội dung nhạy cảm vào log chung.

### 5.4. Ghi thẳng ra file

Nếu output lớn hoặc cần giữ nguyên:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/tool",
    "--export"
);

builder.redirectOutput(new File("/secure/jobs/output.bin"));
builder.redirectError(new File("/secure/jobs/tool.err"));

Process process = builder.start();
~~~

OS/JVM chuyển output tới file theo redirect. Parent không cần drain các pipe đó. Cần kiểm tra dung lượng, quyền, file rotation/retention và hành vi khi disk đầy.

### 5.5. Gộp stderr vào stdout

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--run");
builder.redirectErrorStream(true);

Process process = builder.start();
InputStream combined = process.getInputStream();
~~~

Khi gộp, stderr được gửi vào cùng stream với stdout. Parent chỉ cần một reader. Đổi lại, không còn metadata đáng tin cậy để biết mỗi dòng xuất phát từ stdout hay stderr.

Nếu log cần phân loại hoặc parser yêu cầu stdout thuần, giữ hai stream riêng và drain song song.

### 5.6. Kế thừa console

~~~java
Process process = new ProcessBuilder("tool", "--interactive")
    .inheritIO()
    .start();
~~~

inheritIO nối các standard streams của child với streams của process Java. Cách này phù hợp cho command tương tác hoặc tool mà output có thể hiển thị trực tiếp.

Khi dùng inheritIO, parent không còn capture output qua các Process streams như khi dùng PIPE.

## 6. Gửi stdin đúng cách

### 6.1. Gửi input rồi đóng

~~~java
try (OutputStream childInput = process.getOutputStream()) {
    childInput.write(requestBytes);
    childInput.flush();
} // close gửi EOF
~~~

Đóng stream là một phần của protocol. Nếu child đọc stdin cho đến EOF, không đóng sẽ làm child chờ mãi.

### 6.2. Charset của stdin

Nếu child mong đợi UTF-8:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
childInput.write(bytes);
~~~

Không dùng charset mặc định của JVM nếu giao thức yêu cầu encoding xác định. Charset mặc định có thể khác giữa OS, locale và runtime version.

### 6.3. Interactive protocol

Một số child process cần trao đổi nhiều vòng:

1. Parent ghi một message.
2. Parent flush.
3. Child phản hồi trên stdout/stderr.
4. Parent đọc response đến delimiter hoặc frame boundary.
5. Parent gửi message tiếp theo.
6. Cuối cùng parent gửi EOF hoặc lệnh shutdown.

Không dùng read-until-EOF nếu protocol yêu cầu nhiều vòng vì child chỉ đóng stdout khi kết thúc. Hãy định nghĩa framing: newline, length-prefix, delimiter hoặc protocol riêng.

### 6.4. Giới hạn stdin

Không gửi dữ liệu không giới hạn mà không có backpressure. Nếu input được stream từ network hoặc file, áp dụng giới hạn size, timeout và cancellation. Child có thể đọc chậm hoặc không đọc input.

Nếu parent gửi dữ liệu lớn, chạy output drain đồng thời để tránh deadlock hai chiều.

## 7. Redirect và lựa chọn nơi nhận output

| Cấu hình | Hành vi | Khi phù hợp |
|---|---|---|
| PIPE mặc định | Parent đọc/ghi qua Process streams | Cần xử lý output/input trong Java |
| redirectOutput(file) | stdout ghi vào file | Output lớn, cần giữ nguyên |
| redirectError(file) | stderr ghi vào file | Muốn tách diagnostics |
| redirectErrorStream(true) | stderr nhập vào stdout | Không cần phân biệt nguồn |
| inheritIO() | Child dùng console streams của parent | Command tương tác hoặc output trực tiếp |
| redirectOutput(DISCARD) | Bỏ stdout trên JDK hỗ trợ | Không cần output |
| redirectInput(file) | stdin đọc từ file | Input đã có sẵn trên disk |

### 7.1. Append hay overwrite

Có thể dùng Redirect.appendTo để nối vào file log hoặc Redirect.to để ghi file mới theo API. Kiểm tra file rotation và quyền truy cập. Không để mỗi lần chạy nối vô hạn vào cùng một file.

### 7.2. Redirect và Process streams

Nếu stdout được redirect ra file, `process.getInputStream()` không còn là pipe chứa output. Theo contract của Process, stream tương ứng có thể là null input stream. Tương tự, khi stdin được redirect từ file, getOutputStream không còn là pipe ghi dữ liệu vào child.

Không vừa redirect vừa cố drain cùng một stream như thể nó vẫn là PIPE.

### 7.3. ProcessBuilder.Redirect.DISCARD

Trên JDK có hỗ trợ DISCARD, có thể bỏ output không cần thiết. Với JDK cũ hơn, redirect tới thiết bị null hoặc dùng reader bỏ dữ liệu tùy OS/cấu hình.

Bỏ output chỉ phù hợp khi chắc chắn không cần diagnostics để điều tra lỗi.

## 8. Chờ process và đọc exit code

### 8.1. waitFor

`process.waitFor()` chờ child kết thúc và trả exit code. Nếu thread đang chờ bị interrupt, method ném InterruptedException.

`process.exitValue()` chỉ hợp lệ khi process đã kết thúc; nếu process còn chạy, nó ném IllegalThreadStateException.

### 8.2. Timeout

Không nên chờ vô hạn cho command có thể treo:

~~~java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();
    if (!process.waitFor(500, TimeUnit.MILLISECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}
~~~

Timeout chỉ giới hạn thời gian chờ process theo đoạn code. Reader tasks, file I/O và cleanup cũng cần timeout/chính sách riêng.

Sau khi process bị terminate, chờ reader tasks hoàn tất và lấy dữ liệu cuối cùng. Nếu child có descendants còn giữ pipe mở, reader có thể chưa nhận EOF dù process gốc đã kết thúc.

### 8.3. Exit code

Exit code là giá trị do child trả về theo convention của chương trình và OS. Quy ước phổ biến là 0 thành công, khác 0 lỗi, nhưng cần đọc tài liệu tool cụ thể.

Không suy diễn quá nhiều từ một mã số. Ghi command/version, exit code, stdout/stderr và timeout status để có ngữ cảnh.

### 8.4. onExit

Từ JDK 9, Process cung cấp `onExit()` trả CompletableFuture khi process kết thúc. Có thể dùng để compose lifecycle bất đồng bộ:

~~~java
process.onExit().thenAccept(
    finishedProcess ->
        System.out.println(finishedProcess.exitValue())
);
~~~

onExit không tự drain stdout/stderr. Nếu pipe không được đọc, child vẫn có thể block và future không hoàn tất.

### 8.5. ProcessHandle

Từ JDK 9, ProcessHandle cung cấp thông tin process như PID, startInstant, command, arguments và descendants nếu OS/runtime hỗ trợ. Đây là dữ liệu hữu ích để ghi nhận process identity và cleanup.

Không xem PID là identity vĩnh viễn; OS có thể tái sử dụng PID sau khi process kết thúc.

## 9. Dừng process và xử lý descendants

### 9.1. destroy và destroyForcibly

- `destroy()` yêu cầu process kết thúc theo semantics của OS/runtime.
- `destroyForcibly()` yêu cầu kết thúc cưỡng bức.
- `isAlive()` kiểm tra process còn sống.
- `waitFor(timeout, unit)` cho biết process đã kết thúc trong thời hạn hay chưa.

destroy không bảo đảm process sẽ dừng ngay. Process có thể xử lý signal, trì hoãn hoặc không thể kết thúc theo cách mềm. Dùng destroyForcibly khi timeout policy yêu cầu.

### 9.2. Child process có thể tạo descendants

Một command có thể tạo subprocess khác. Dừng process gốc không phải lúc nào cũng dừng toàn bộ process tree.

JDK 9+ cung cấp:

~~~java
process.descendants()
    .forEach(ProcessHandle::destroy);
~~~

Đây là cách yêu cầu dừng các descendants được quan sát tại thời điểm duyệt. Có race nếu child tiếp tục tạo process mới; process tree có thể thay đổi trong lúc cleanup.

### 9.3. Dừng theo thứ tự

Một quy trình best-effort:

1. Lấy snapshot descendants.
2. Yêu cầu descendants kết thúc.
3. Yêu cầu process gốc kết thúc.
4. Chờ một khoảng grace period.
5. Cưỡng bức dừng những process còn sống nếu policy cho phép.
6. Xác nhận process tree đã kết thúc hoặc ghi nhận phần còn sót.

Với yêu cầu kiểm soát process tree nghiêm ngặt, dùng OS process group/job object/container thay vì chỉ dựa vào snapshot ProcessHandle. Chi tiết khác nhau giữa Linux, Windows và các nền tảng khác.

### 9.4. Interruption

Khi thread quản lý process bị interrupt:

- Dừng hoặc cleanup child theo policy.
- Đóng stdin để không để child chờ input.
- Đảm bảo reader tasks không bị bỏ lại.
- Khôi phục interrupt flag bằng Thread.currentThread().interrupt() trước khi trả/throw nếu đã bắt InterruptedException.
- Không nuốt interruption rồi tiếp tục chờ vô hạn.

Interruption là tín hiệu cancellation của caller; cần truyền tín hiệu đó qua toàn bộ process lifecycle.

## 10. Ví dụ tổng hợp: drain đồng thời và giới hạn output

Ví dụ sau minh họa cách đọc stdout/stderr song song, gửi stdin, đặt timeout và giữ tối đa một lượng output nhất định trong heap. Mã dùng ProcessHandle nên cần JDK 9 trở lên; cú pháp Java có thể điều chỉnh theo version của project.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public final class ExternalCommand {
    private static final int MAX_CAPTURE = 1024 * 1024;

    static final class Captured {
        final byte[] bytes;
        final long totalBytes;

        Captured(byte[] bytes, long totalBytes) {
            this.bytes = bytes;
            this.totalBytes = totalBytes;
        }

        boolean truncated() {
            return totalBytes > bytes.length;
        }

        String utf8() {
            return new String(bytes, StandardCharsets.UTF_8);
        }
    }

    static Captured drain(InputStream input) throws IOException {
        ByteArrayOutputStream kept =
            new ByteArrayOutputStream(8192);
        byte[] buffer = new byte[8192];
        long total = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            total += count;
            int remaining = MAX_CAPTURE - kept.size();

            if (remaining > 0) {
                kept.write(buffer, 0, Math.min(count, remaining));
            }
            // Tiếp tục đọc cả khi đã đủ cap để child không bị block.
        }

        return new Captured(kept.toByteArray(), total);
    }

    static Captured drainUnchecked(InputStream input) {
        try {
            return drain(input);
        } catch (IOException e) {
            throw new CompletionException(e);
        }
    }

    static void terminateTree(Process process)
            throws InterruptedException {
        List<ProcessHandle> children =
            process.descendants().collect(Collectors.toList());

        Collections.reverse(children);
        children.forEach(ProcessHandle::destroy);
        process.destroy();

        if (!process.waitFor(500, TimeUnit.MILLISECONDS)) {
            children.stream()
                .filter(ProcessHandle::isAlive)
                .forEach(ProcessHandle::destroyForcibly);
            process.destroyForcibly();
            process.waitFor();
        }
    }

    public static void main(String[] args) throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/example-tool",
            "--mode",
            "transform"
        );

        builder.directory(new File("/srv/app/work"));
        builder.redirectErrorStream(false);
        builder.environment().put("LANG", "C.UTF-8");

        ExecutorService readers = Executors.newFixedThreadPool(2);
        Process process = null;

        try {
            process = builder.start();

            // Bắt đầu drain cả hai pipe ngay sau start.
            Process child = process;
            CompletableFuture<Captured> stdout =
                CompletableFuture.supplyAsync(
                    () -> drainUnchecked(child.getInputStream()),
                    readers
                );

            CompletableFuture<Captured> stderr =
                CompletableFuture.supplyAsync(
                    () -> drainUnchecked(child.getErrorStream()),
                    readers
                );

            // Đóng stdin sau khi gửi xong để child nhận EOF.
            try (OutputStream input = process.getOutputStream()) {
                input.write("input payload\n"
                    .getBytes(StandardCharsets.UTF_8));
                input.flush();
            }

            boolean finished =
                process.waitFor(30, TimeUnit.SECONDS);

            if (!finished) {
                terminateTree(process);
                throw new IllegalStateException(
                    "External command timed out"
                );
            }

            int exitCode = process.exitValue();

            Captured out = stdout.get(5, TimeUnit.SECONDS);
            Captured err = stderr.get(5, TimeUnit.SECONDS);

            System.out.println("exitCode=" + exitCode);
            System.out.println("stdoutBytes=" + out.totalBytes
                + " truncated=" + out.truncated());
            System.out.println("stderrBytes=" + err.totalBytes
                + " truncated=" + err.truncated());

            // Chỉ decode text nếu tool bảo đảm output là UTF-8.
            System.out.println(out.utf8());
            System.err.println(err.utf8());

            if (exitCode != 0) {
                throw new IllegalStateException(
                    "External command failed with exit code "
                    + exitCode
                );
            }
        } catch (InterruptedException e) {
            if (process != null && process.isAlive()) {
                terminateTree(process);
            }
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            if (process != null) {
                try {
                    process.getOutputStream().close();
                } catch (IOException ignored) {
                    // Process có thể đã đóng pipe.
                }
            }
            readers.shutdown();
            if (!readers.awaitTermination(5, TimeUnit.SECONDS)) {
                readers.shutdownNow();
            }
        }
    }
}
~~~

Ví dụ minh họa các nguyên tắc quan trọng, nhưng một wrapper production cần bổ sung chính sách cho:

- Output file hoặc stream nếu output vượt cap.
- Timeout cho reader tasks và cleanup.
- Process descendants có thể tạo sau snapshot.
- Logging có giới hạn và che dữ liệu nhạy cảm.
- Executable path, arguments và environment được allowlist.
- Kiểm tra file permissions, disk quota và resource limits.
- Lỗi khi process kết thúc giữa lúc parent đang ghi stdin.
- Trạng thái process nếu cưỡng bức dừng không thành công.

Không dùng ví dụ như một thư viện quản lý process hoàn chỉnh mà chưa điều chỉnh cho OS và contract của command cụ thể.

## 11. Chọn cách xử lý output theo use case

| Use case | Cách tiếp cận |
|---|---|
| Command trả JSON nhỏ | Drain đồng thời, cap output, decode charset xác định |
| Command xuất file lớn | Redirect stdout tới file |
| Tool cần hiện log trực tiếp | inheritIO hoặc redirect tới log file |
| Cần phân biệt warning/error | Giữ stdout và stderr riêng, drain song song |
| Không cần diagnostics | Redirect DISCARD nếu JDK hỗ trợ |
| Tool nhận input lớn | Stream stdin, đóng đúng lúc và drain output đồng thời |
| Tool giao tiếp nhiều vòng | Định nghĩa framing/protocol và timeout cho từng bước |
| Pipeline nhiều command | Dùng ProcessBuilder.startPipeline trên JDK hỗ trợ hoặc quản lý từng process |
| Command chạy lâu | Timeout, cancellation và process-tree cleanup |
| Output nhạy cảm | File permission hạn chế, không log nguyên văn |

### 11.1. Pipeline

JDK 9+ cung cấp ProcessBuilder.startPipeline cho một pipeline các ProcessBuilder. Dữ liệu stdout của process trước được nối với stdin của process sau theo cơ chế pipeline.

Cần hiểu rõ:

- Process nào tạo stderr và cách thu stderr của từng process.
- Exit code của từng process.
- Process nào thất bại trước.
- Cách đóng pipeline và dừng toàn bộ process.
- Backpressure giữa các stage.

Không giả định pipeline thành công chỉ vì process cuối trả exit code 0; kiểm tra kết quả của các stage theo contract.

## 12. Charset, newline và dữ liệu nhị phân

### 12.1. Chuyển bytes thành text

Process streams là byte streams. Khi chuyển sang String, phải biết charset:

~~~java
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

Không dùng `new String(bytes)` nếu giao thức yêu cầu encoding xác định, vì constructor đó dùng default charset của JVM.

### 12.2. Locale của child

Một số command chọn encoding theo locale/environment. Nếu tool hỗ trợ, cấu hình locale rõ ràng và đọc tài liệu của nó. Biến LANG không bảo đảm mọi executable đều tuân theo cùng behavior.

### 12.3. Newline và framing

Output có thể dùng LF, CRLF hoặc delimiter riêng. Không giả định một lần read tương ứng một dòng hoặc một message. InputStream có thể trả ít bytes hơn yêu cầu; parser phải tích lũy đến delimiter/frame boundary.

### 12.4. Binary output

Nếu child tạo ảnh, archive, compressed stream hoặc binary protocol, không decode UTF-8. Ghi bytes nguyên trạng hoặc dùng parser phù hợp.

## 13. Bảo mật khi chạy chương trình ngoài

### 13.1. Allowlist executable

Chỉ cho phép executable đã xác định. Tránh lấy tên executable tùy ý từ request người dùng.

Dùng absolute path nếu môi trường cho phép để tránh PATH resolution ngoài dự kiến. Kiểm tra owner, permissions và version của binary.

### 13.2. Không ghép shell command từ input

An toàn hơn:

~~~java
new ProcessBuilder(
    "/usr/bin/convert",
    "--input",
    validatedInputPath,
    "--output",
    validatedOutputPath
);
~~~

Rủi ro cao hơn là tạo một chuỗi shell bằng cách nối input trực tiếp. Shell metacharacters, quotes, substitution và redirection có thể thay đổi ý nghĩa command.

Nếu bắt buộc dùng shell, chỉ truyền script cố định và arguments đã validate theo OS-specific rules. Không coi việc quote bằng một hàm chung là an toàn trên mọi shell.

### 13.3. Validate arguments và path

Kiểm tra:

- Giá trị thuộc allowlist/range.
- Path nằm trong workspace được phép sau khi normalize/resolve.
- Không cho phép path traversal.
- File type và size phù hợp.
- Không cho phép option injection nếu tool diễn giải argument bắt đầu bằng dấu gạch ngang.
- Không để input người dùng kiểm soát tên executable.

### 13.4. Least privilege

Chạy child bằng user có quyền tối thiểu. Hạn chế filesystem, network, environment và resource consumption bằng OS/container controls khi cần.

ProcessBuilder không tự hạ quyền child xuống một user khác.

### 13.5. Secrets và output

Tránh truyền secret qua command line vì process listing và diagnostics có thể ghi lại. Không log stdout/stderr không lọc nếu có thể chứa token, personal data hoặc nội dung file.

Đặt quyền file output, retention và encryption theo sensitivity của dữ liệu.

## 14. Timeout, retry và resource limits

### 14.1. Timeout phải bao phủ toàn bộ operation

Một operation có thể gồm:

1. Thời gian start process.
2. Thời gian gửi stdin.
3. Thời gian child chạy.
4. Thời gian drain stdout/stderr.
5. Thời gian cleanup descendants.
6. Thời gian đọc/ghi file.

Đặt deadline cho toàn operation thay vì chỉ gọi waitFor(timeout) rồi cho rằng mọi bước đều đã bị giới hạn.

### 14.2. Retry có thể nhân đôi side effects

Nếu command đã thực hiện một phần công việc rồi timeout, retry có thể tạo duplicate output hoặc sửa file hai lần. Chỉ retry khi operation idempotent hoặc có idempotency key/transactional staging.

### 14.3. Giới hạn concurrency

Mỗi child có thể dùng CPU, memory, file descriptors, threads và I/O. Dùng semaphore/bulkhead hoặc queue có giới hạn để kiểm soát số process đồng thời.

Không khởi chạy process mới vô hạn khi command chậm; điều đó có thể làm cạn tài nguyên và tạo retry storm.

### 14.4. Giới hạn output và disk

Đặt cap cho output capture, file quota và retention. Khi output vượt cap, tiếp tục drain nhưng đánh dấu truncated hoặc chuyển sang file có quota.

Kiểm tra disk free space và behavior khi file write thất bại. Disk full có thể khiến child block hoặc exit với lỗi.

### 14.5. Process leak

Một process bị bỏ quên có thể giữ:

- CPU.
- Memory.
- File descriptors/handles.
- Pipes.
- Locks hoặc file locks.
- Child processes.
- Temporary files.

Ghi PID, start time, command identity, owner request và thời điểm start/finish. Đảm bảo cancellation và shutdown path đều cleanup process.

## 15. Quan sát và chẩn đoán ProcessBuilder trong production

### 15.1. Những metric nên ghi

- Số process đang chạy theo loại command.
- Start success/failure count.
- Exit code distribution.
- Duration histogram.
- Timeout/cancellation count.
- Output bytes và truncation count.
- Reader failure count.
- Số descendants còn sống sau cleanup.
- CPU/memory usage nếu OS expose.

Không dùng raw command line làm metric label vì cardinality cao và có thể chứa dữ liệu nhạy cảm.

### 15.2. Log lifecycle

Log các mốc:

- Request/job ID.
- Executable identity và version.
- Argument đã sanitize.
- Working directory đã kiểm soát.
- Start timestamp và PID.
- Timeout deadline.
- Exit code hoặc signal/termination result.
- Stdout/stderr byte counts.
- Artifact path và checksum nếu cần.

Không log secret hoặc toàn bộ output mặc định.

### 15.3. Điều tra process bị treo

Khi command không kết thúc:

1. Xác minh process còn sống và đúng PID/start time.
2. Xem process đang dùng CPU hay đang chờ.
3. Kiểm tra parent có drain cả stdout/stderr không.
4. Kiểm tra child có đang chờ stdin EOF không.
5. Xem file/lock/network operation mà child đang chờ.
6. Kiểm tra descendants.
7. Kiểm tra output file/disk quota.
8. Thu thread dump của JVM nếu reader/waiter threads cũng bị kẹt.
9. Dùng OS process inspection để xem child state và open handles.

Không kill process chỉ vì một log line “still running”; xác định timeout policy và side effects trước.

### 15.4. JFR và thread dump

JFR có thể cho thấy Java threads đang park, block hoặc chờ I/O trong wrapper. Thread dump có thể chỉ ra:

- Thread đang gọi waitFor.
- Reader thread đang block trong InputStream.read.
- Thread ghi stdin đang block trong OutputStream.write.
- Executor worker bị cạn hoặc không được shutdown.

JFR/ThreadMXBean mô tả JVM side; OS tools cần thiết để hiểu child process ngoài JVM.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| waitFor trước khi drain output | Child block khi pipe đầy | Bắt đầu reader trước |
| Đọc stdout rồi mới stderr | Deadlock khi stderr pipe đầy | Drain song song hoặc merge |
| Không đóng stdin | Child chờ EOF | Close output stream sau input |
| readAllBytes với output không giới hạn | Heap tăng hoặc OOME | Cap, stream hoặc redirect file |
| Ngừng đọc khi đạt cap | Pipe đầy và child block | Tiếp tục drain rồi bỏ bytes dư |
| Không đặt timeout | Process treo vô hạn | waitFor(timeout) và cleanup |
| Chỉ destroy process gốc | Descendants còn chạy | ProcessHandle/OS process group |
| Dùng charset mặc định | Text sai encoding | Charset xác định theo protocol |
| Ghép command shell từ input | Command injection | Executable allowlist và argument list |
| Bỏ qua exit code | Không phát hiện command thất bại | Kiểm tra exit status và diagnostics |
| Chỉ log stderr | Mất stdout cần thiết | Ghi nhận cả hai stream theo policy |
| Dùng một executor quá nhỏ | Reader task không được chạy | Capacity phù hợp số pipe/process |
| Retry mọi timeout | Side effects bị lặp | Idempotency và retry policy |
| Không cleanup khi interrupt | Process mồ côi | Propagate cancellation và terminate |

## 17. Checklist thiết kế wrapper ProcessBuilder

- Executable có nằm trong allowlist và đúng version không?
- Arguments có được truyền thành từng phần tử riêng không?
- Có cần shell thật sự không?
- Working directory có được đặt rõ không?
- Environment có tối thiểu nhưng vẫn đủ cho child không?
- Có secret trong command line hoặc output không?
- stdin/stdout/stderr được ánh xạ đúng chưa?
- Child có cần EOF để kết thúc input không?
- stdout và stderr có được drain đồng thời không?
- Output có giới hạn memory hoặc được redirect không?
- Nếu cap đạt, reader có tiếp tục drain không?
- Charset và binary/text protocol có được xác định không?
- Timeout có bao phủ cả write, wait, drain và cleanup không?
- Interruption có dừng process và reader tasks không?
- Descendants có thể tồn tại sau khi process gốc kết thúc không?
- Exit code và timeout status có được kiểm tra không?
- Có giới hạn concurrency và resource usage không?
- File output có quota, permissions và retention không?
- Có log PID/start time, duration và output byte counts không?
- Có test trên đúng OS/JDK và tool version không?

## Ghi nhớ

ProcessBuilder tạo process theo executable và danh sách arguments; Process cung cấp stdin qua getOutputStream, stdout qua getInputStream và stderr qua getErrorStream. Ba stream này thường dùng pipe có dung lượng hữu hạn. Nếu parent chờ child trước khi đọc output, đọc stdout rồi mới đọc stderr, hoặc ghi stdin lớn mà không drain output, hai process có thể deadlock. Hãy bắt đầu reader cho stdout/stderr ngay sau start, drain đồng thời và tiếp tục đọc ngay cả khi đã đạt giới hạn capture. Đóng stdin khi gửi xong để child nhận EOF. Chọn capture, redirect file, merge stderr hoặc inheritIO theo nhu cầu; xác định charset và không decode dữ liệu nhị phân như text. Đặt timeout cho toàn operation, kiểm tra exit code, xử lý interruption và dọn dẹp descendants theo policy. Dùng executable allowlist, argument list, path validation, least privilege, output cap và giới hạn concurrency để bảo vệ service. Một wrapper đáng tin cậy phải quản lý cả vòng đời process, ba luồng chuẩn, dung lượng output và bằng chứng vận hành, không chỉ gọi start rồi waitFor.

