# ProcessHandle, thông tin tiến trình và quan sát tiến trình con

Một ứng dụng Java có thể cần biết PID của chính nó, kiểm tra tiến trình cha, quan sát tiến trình con, đọc thông tin command line hoặc chờ một tiến trình kết thúc. Trước Java 9, API Process chủ yếu tập trung vào tiến trình được tạo qua ProcessBuilder. Java 9 bổ sung ProcessHandle để biểu diễn và quan sát tiến trình của hệ điều hành, kể cả tiến trình không do ứng dụng hiện tại khởi chạy.

ProcessHandle cho phép lấy PID, trạng thái sống, thông tin tiến trình, quan hệ cha/con, danh sách descendants, yêu cầu kết thúc và nhận thông báo bất đồng bộ khi process thoát. Process vẫn hữu ích khi ứng dụng tự khởi chạy tiến trình con vì nó cung cấp stream vào/ra, waitFor và exit value. Hai API bổ sung cho nhau: ProcessHandle tập trung vào process identity và lifecycle ở mức hệ điều hành; Process tập trung vào phiên làm việc với tiến trình do ứng dụng tạo.

Bài học thuộc chương API runtime của module RUNTIME_JVM_RUNTIME. Nội dung hướng dẫn quan sát tiến trình hiện tại và tiến trình con, đọc ProcessHandle.Info, dùng ProcessBuilder an toàn, chờ kết thúc, xử lý timeout và hiểu các giới hạn do hệ điều hành, quyền truy cập và tính cạnh tranh của process lifecycle.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt Process và ProcessHandle.
- Lấy PID và thông tin tiến trình hiện tại.
- Đọc command, arguments, command line, user, start time và CPU duration khi hệ điều hành cung cấp.
- Hiểu vì sao các trường ProcessHandle.Info được biểu diễn bằng Optional.
- Liệt kê tiến trình con trực tiếp và descendants.
- Quan sát tiến trình hệ thống bằng allProcesses với nhận thức về quyền và snapshot.
- Tạo tiến trình con bằng ProcessBuilder và lấy ProcessHandle tương ứng.
- Theo dõi process exit bằng onExit và xử lý exit code bằng Process.
- Yêu cầu kết thúc tiến trình một cách có kiểm soát.
- Tránh deadlock khi đọc stdout/stderr của tiến trình con.
- Thiết kế quy trình giám sát process tree có xét đến PID reuse và race conditions.

## 1. Process và ProcessHandle

### 1.1. Process

Process là abstraction đại diện cho một tiến trình được khởi chạy bởi Java, thường qua ProcessBuilder.start(). API cung cấp:

- getInputStream(): đọc stdout của child process.
- getErrorStream(): đọc stderr.
- getOutputStream(): ghi stdin cho child process.
- waitFor(): chờ tiến trình kết thúc.
- exitValue(): lấy exit code khi tiến trình đã kết thúc.
- destroy() và destroyForcibly(): yêu cầu kết thúc tiến trình.
- isAlive(): kiểm tra tiến trình còn sống.
- pid() và toHandle(): các API được bổ sung từ Java 9.

Process gắn với một phiên tạo tiến trình cụ thể và cho phép trao đổi dữ liệu qua các pipe.

### 1.2. ProcessHandle

ProcessHandle đại diện cho một process của hệ điều hành. Có thể lấy handle cho process hiện tại, process cha, process con, process được tìm theo PID hoặc process nhìn thấy trong hệ thống.

Các API chính:

| API | Ý nghĩa |
|---|---|
| ProcessHandle.current() | Handle của JVM process hiện tại |
| ProcessHandle.of(pid) | Tìm handle theo PID, kết quả là Optional |
| ProcessHandle.allProcesses() | Stream các process có thể quan sát |
| ProcessHandle.parent() | Process cha nếu xác định được |
| ProcessHandle.children() | Các process con trực tiếp |
| ProcessHandle.descendants() | Các process con và hậu duệ |
| ProcessHandle.info() | Metadata của process |
| ProcessHandle.onExit() | CompletableFuture hoàn tất khi process kết thúc |
| ProcessHandle.destroy() | Yêu cầu kết thúc bình thường |
| ProcessHandle.destroyForcibly() | Yêu cầu kết thúc cưỡng bức |

ProcessHandle và Process được bổ sung từ Java 9. Các ví dụ trong bài yêu cầu JDK 9 trở lên.

### 1.3. Khác biệt chính

| Nhu cầu | API phù hợp |
|---|---|
| Lấy PID JVM hiện tại | ProcessHandle.current().pid() |
| Quan sát tiến trình cha/con | ProcessHandle |
| Đọc command/user/start time | ProcessHandle.Info |
| Tạo child process | ProcessBuilder.start() |
| Ghi stdin và đọc stdout/stderr | Process |
| Chờ exit code | Process.waitFor() và exitValue() |
| Chờ process exit bất đồng bộ | ProcessHandle.onExit() hoặc Process.onExit() |
| Theo dõi process không do ứng dụng tạo | ProcessHandle, tùy quyền hệ điều hành |

## 2. Lấy PID và quan sát JVM hiện tại

Ví dụ:

~~~java
public final class CurrentProcess {
    public static void main(String[] args) {
        ProcessHandle current = ProcessHandle.current();

        System.out.println("pid = " + current.pid());
        System.out.println("alive = " + current.isAlive());
        System.out.println("supports normal termination = "
                + current.supportsNormalTermination());
    }
}
~~~

Chạy:

~~~bash
javac CurrentProcess.java
java CurrentProcess
~~~

PID là định danh process do hệ điều hành cấp. Có thể dùng PID để liên hệ với công cụ hệ điều hành như ps, top, tasklist hoặc Process Explorer.

### 2.1. PID không phải định danh bền vững

Khi process kết thúc, hệ điều hành có thể tái sử dụng PID cho process mới. Nếu lưu PID lâu rồi dùng lại để gửi lệnh điều khiển, có nguy cơ thao tác nhầm process khác.

Khi cần giám sát dài hạn, lưu thêm metadata như startInstant, command hoặc container identity; xác minh lại process trước thao tác có tác động. Không coi PID đơn lẻ là một process identity bất biến.

### 2.2. ProcessHandle.current() không cần quyền tìm kiếm PID

Ứng dụng luôn có thể lấy handle của process hiện tại theo API. Tuy nhiên, một số metadata hoặc thao tác điều khiển process khác có thể bị hạn chế bởi quyền hệ điều hành hoặc môi trường chạy.

## 3. Đọc ProcessHandle.Info

ProcessHandle.Info cung cấp thông tin process mà hệ điều hành có thể cung cấp:

- command(): đường dẫn hoặc tên executable.
- arguments(): các đối số command line.
- commandLine(): command cùng arguments ở dạng chuỗi.
- startInstant(): thời điểm process bắt đầu.
- totalCpuDuration(): tổng thời gian CPU process đã sử dụng.
- user(): tài khoản sở hữu process.

Các phương thức trả Optional vì thông tin có thể không có sẵn, bị giới hạn quyền hoặc không được nền tảng cung cấp.

### 3.1. Ví dụ lấy metadata

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.Optional;

public final class ProcessInfoDemo {
    public static void main(String[] args) {
        ProcessHandle handle = ProcessHandle.current();
        ProcessHandle.Info info = handle.info();

        System.out.println("pid = " + handle.pid());
        System.out.println("alive = " + handle.isAlive());

        info.command().ifPresent(
                value -> System.out.println("command = " + value));

        info.arguments().ifPresent(
                values -> System.out.println(
                        "arguments = " + Arrays.toString(values)));

        info.commandLine().ifPresent(
                value -> System.out.println("commandLine = " + value));

        info.startInstant().ifPresent(
                value -> System.out.println("started = " + value));

        info.totalCpuDuration().ifPresent(
                value -> System.out.println("cpu = " + value));

        info.user().ifPresent(
                value -> System.out.println("user = " + value));
    }
}
~~~

### 3.2. Vì sao dùng Optional?

Không nên giả định mọi hệ điều hành đều cung cấp đầy đủ command line, arguments, user hoặc start time. Quyền truy cập process cũng có thể khiến một số trường không xuất hiện.

Code phải xử lý trường hợp Optional.empty(). Không chuyển trường thiếu thành giá trị giả như PID 0, chuỗi rỗng hoặc thời gian epoch nếu điều đó làm mất ý nghĩa dữ liệu.

### 3.3. command và commandLine khác nhau

- command thường chỉ executable.
- arguments là danh sách đối số.
- commandLine là biểu diễn kết hợp command và arguments.

Không nên tự tách commandLine bằng dấu cách để khôi phục arguments. Quy tắc quoting và escaping phụ thuộc nền tảng; dùng arguments() khi API cung cấp.

### 3.4. Bảo vệ thông tin nhạy cảm

Command line có thể chứa token, mật khẩu, đường dẫn riêng tư hoặc dữ liệu người dùng. Không ghi toàn bộ arguments/commandLine vào log tập trung một cách mặc định. Nếu cần telemetry, hãy lọc hoặc redaction các tham số nhạy cảm và giới hạn quyền truy cập log.

## 4. Quan sát process cha và process con

### 4.1. Process cha

~~~java
ProcessHandle.current().parent().ifPresent(parent -> {
    System.out.println("parent pid = " + parent.pid());
    parent.info().command().ifPresent(
            command -> System.out.println("parent command = " + command));
});
~~~

parent() trả Optional vì process cha có thể không xác định được hoặc process hiện tại không có parent quan sát được theo mô hình nền tảng.

### 4.2. Children trực tiếp

~~~java
ProcessHandle current = ProcessHandle.current();

current.children().forEach(child -> {
    System.out.println("child pid = " + child.pid());
    child.info().command().ifPresent(
            command -> System.out.println("child command = " + command));
});
~~~

children() chỉ trả các process con trực tiếp của process hiện tại.

### 4.3. Descendants

~~~java
ProcessHandle.current().descendants().forEach(descendant ->
        System.out.println("descendant pid = " + descendant.pid()));
~~~

descendants() bao gồm các process con ở nhiều cấp bên dưới process hiện tại. Ví dụ:

~~~text
Java service (PID 100)
|
+-- Worker A (PID 120)
|   |
|   +-- Helper A1 (PID 121)
|
+-- Worker B (PID 130)
    |
    +-- Helper B1 (PID 131)
~~~

children() của Java service có thể chứa Worker A và Worker B. descendants() có thể chứa cả hai worker cùng các helper process.

### 4.4. Snapshot không phải process tree transaction

Process tree có thể thay đổi trong khi ứng dụng đang duyệt stream:

- Child có thể thoát trước khi được xử lý.
- Child mới có thể được tạo sau thời điểm snapshot.
- Một process có thể đổi parent hoặc bị hệ điều hành reparent khi parent kết thúc.
- Quyền quan sát có thể khác nhau.

Không coi children()/descendants() là snapshot nguyên tử và đầy đủ tuyệt đối. Nếu cần kiểm soát lifecycle, ứng dụng nên quản lý các ProcessHandle mà chính nó tạo ra, đồng thời vẫn xử lý race khi child thoát.

## 5. Quan sát các process trong hệ thống

ProcessHandle.allProcesses() trả về Stream các process có thể được quan sát tại thời điểm truy vấn.

~~~java
import java.util.Comparator;

public final class ProcessListDemo {
    public static void main(String[] args) {
        ProcessHandle.allProcesses()
                .sorted(Comparator.comparingLong(ProcessHandle::pid))
                .forEach(handle -> {
                    System.out.print("pid=" + handle.pid());
                    handle.info().command().ifPresent(
                            command -> System.out.print(" command=" + command));
                    System.out.println();
                });
    }
}
~~~

### 5.1. Giới hạn quan sát

Danh sách có thể phụ thuộc:

- Quyền của user chạy JVM.
- Namespace/container isolation.
- OS policy.
- Process đã thoát trong lúc truy vấn.
- Thông tin metadata mà hệ điều hành cung cấp.

allProcesses() không phải API để bảo đảm nhìn thấy mọi process của toàn máy trong mọi môi trường. Có thể phát sinh SecurityException hoặc thiếu thông tin.

### 5.2. Lọc theo executable

Có thể lọc process dựa trên command nếu trường đó có mặt. Không dùng commandLine làm tiêu chí bảo mật duy nhất vì thông tin có thể thiếu hoặc khác format theo OS.

~~~java
ProcessHandle.allProcesses()
        .filter(handle -> handle.info().command()
                .map(command -> command.toLowerCase().contains("java"))
                .orElse(false))
        .forEach(handle -> System.out.println(handle.pid()));
~~~

Ví dụ chỉ minh họa tìm kiếm. Chuỗi java có thể xuất hiện trong tên đường dẫn không mong muốn; production code cần xác thực executable và quyền sở hữu theo chính sách hệ thống.

## 6. Tạo tiến trình con bằng ProcessBuilder

ProcessBuilder là API chuẩn để tạo process. Mỗi đối số nên được truyền thành một phần tử riêng thay vì ghép thành shell command.

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "java",
        "-version");
Process process = builder.start();
ProcessHandle handle = process.toHandle();

System.out.println("child pid = " + handle.pid());
~~~

ProcessBuilder.start() trả về Process. Từ Java 9, toHandle() lấy ProcessHandle tương ứng.

### 6.1. Cấu hình thư mục và environment

~~~java
ProcessBuilder builder = new ProcessBuilder(
        executable,
        "--input",
        inputFile);

builder.directory(workingDirectory.toFile());
builder.environment().put("APP_MODE", "worker");
Process process = builder.start();
~~~

Environment mặc định được kế thừa từ process cha. Chỉ sửa các biến cần thiết; tránh truyền secrets qua command line nếu hệ điều hành hoặc công cụ giám sát có thể đọc được.

### 6.2. Không ghép input không tin cậy vào shell

Tránh tạo lệnh dạng:

~~~java
new ProcessBuilder("sh", "-c", "tool " + userInput).start();
~~~

Nếu userInput chứa ký tự điều khiển shell, có thể dẫn đến command injection. Ưu tiên gọi executable trực tiếp và truyền từng argument:

~~~java
new ProcessBuilder("tool", "--name", validatedName).start();
~~~

Vẫn cần validate executable path, argument và quyền truy cập file. Truyền argument riêng tránh shell parsing nhưng không thay thế validation.

## 7. Lab: tạo child process và quan sát lifecycle

Lab sau dùng cùng class làm parent hoặc child. Parent khởi chạy một JVM con, đọc output, xem metadata và chờ process kết thúc.

### 7.1. Mã nguồn

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Locale;

public final class ProcessHandleLab {
    public static void main(String[] args) throws Exception {
        if (args.length > 0 && args[0].equals("child")) {
            runChild();
            return;
        }

        runParent();
    }

    private static void runChild() throws InterruptedException {
        System.out.println("child started, pid="
                + ProcessHandle.current().pid());
        Thread.sleep(1500);
        System.out.println("child finished");
    }

    private static void runParent() throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT)
                .contains("win");

        Path java = Paths.get(
                System.getProperty("java.home"),
                "bin",
                windows ? "java.exe" : "java");

        ProcessBuilder builder = new ProcessBuilder(
                java.toString(),
                "-cp",
                System.getProperty("java.class.path"),
                ProcessHandleLab.class.getName(),
                "child");

        builder.redirectErrorStream(true);
        Process process = builder.start();
        ProcessHandle child = process.toHandle();

        System.out.println("parent pid = " + ProcessHandle.current().pid());
        System.out.println("child pid = " + child.pid());
        System.out.println("child alive = " + child.isAlive());

        child.info().command().ifPresent(
                value -> System.out.println("child command = " + value));
        child.info().startInstant().ifPresent(
                value -> System.out.println("child started = " + value));

        child.onExit().thenAccept(exited ->
                System.out.println("onExit observed pid=" + exited.pid()));

        process.getInputStream().transferTo(System.out);

        int exitCode = process.waitFor();
        System.out.println("exit code = " + exitCode);
        System.out.println("child alive after wait = " + child.isAlive());
    }
}
~~~

### 7.2. Biên dịch và chạy

~~~bash
javac ProcessHandleLab.java
java ProcessHandleLab
~~~

Ví dụ giả định java executable nằm trong java.home/bin và classpath hiện tại có thể được dùng lại từ working directory của child. Với ứng dụng đóng gói phức tạp, cần truyền classpath/module path hoặc executable path theo deployment thực tế.

### 7.3. Kết quả cần quan sát

- Parent và child có PID khác nhau.
- Child command có thể hiển thị đường dẫn java.
- startInstant có thể có hoặc không tùy nền tảng/quyền.
- Output của child được parent đọc qua input stream của Process.
- onExit hoàn tất khi child kết thúc.
- waitFor trả exit code.
- isAlive trả false sau khi process đã kết thúc.

Callback onExit có thể chạy trên thread khác; không dựa vào thứ tự in giữa callback và các dòng sau waitFor nếu không đồng bộ rõ ràng.

## 8. Đọc stdout, stderr và tránh pipe deadlock

Khi ProcessBuilder tạo child, stdout và stderr mặc định có thể được nối vào pipe do parent đọc. Nếu child ghi nhiều dữ liệu và parent không đọc, pipe buffer có thể đầy. Child bị block khi ghi, trong khi parent có thể đang chờ child exit: hai bên tạo thành deadlock.

### 8.1. Gộp stderr vào stdout

~~~java
ProcessBuilder builder = new ProcessBuilder(command, argument);
builder.redirectErrorStream(true);
Process process = builder.start();
process.getInputStream().transferTo(System.out);
int exitCode = process.waitFor();
~~~

Ví dụ lab dùng cách này để parent chỉ cần đọc một stream.

### 8.2. Đọc stdout và stderr riêng

Nếu cần phân biệt hai stream, hãy đọc đồng thời bằng hai task/thread hoặc redirect ra file. Không đọc hết stdout rồi mới đọc stderr nếu child có thể ghi đầy stderr trước khi đóng stdout.

### 8.3. Redirect ra file

~~~java
ProcessBuilder builder = new ProcessBuilder(command, argument);
builder.redirectOutput(outputFile);
builder.redirectError(errorFile);
Process process = builder.start();
int exitCode = process.waitFor();
~~~

Redirect giúp tránh việc parent phải tự drain pipe, nhưng cần quản lý dung lượng, quyền file và vòng đời log.

### 8.4. stdin

Nếu child chờ input, parent có thể ghi qua process.getOutputStream(). Khi không còn dữ liệu, đóng stream để child nhận EOF nếu protocol yêu cầu. Không giữ stdin mở vô thời hạn nếu child chỉ kết thúc sau EOF.

## 9. Chờ process kết thúc

### 9.1. waitFor

~~~java
int exitCode = process.waitFor();
~~~

waitFor chặn thread hiện tại cho đến khi child process kết thúc. Dùng nó trong worker thread hoặc nơi blocking được chấp nhận; tránh chặn event loop hoặc request thread quan trọng.

### 9.2. Exit value

~~~java
if (!process.isAlive()) {
    System.out.println("exit = " + process.exitValue());
}
~~~

Gọi exitValue khi process vẫn đang chạy có thể ném IllegalThreadStateException. waitFor trả exit code sau khi process kết thúc.

### 9.3. onExit bất đồng bộ

~~~java
ProcessHandle handle = process.toHandle();

handle.onExit().thenAccept(exited -> {
    System.out.println("process ended: " + exited.pid());
});
~~~

onExit trả CompletableFuture<ProcessHandle>. Nó hữu ích khi ứng dụng muốn tiếp tục làm công việc khác trong lúc child chạy.

Process cũng có onExit() trả CompletableFuture<Process>. Nếu cần exit code, có thể dùng Process object sau khi future hoàn tất và gọi exitValue().

### 9.4. onExit không cung cấp exit code

ProcessHandle.onExit() hoàn tất với ProcessHandle, không phải exit code. Nếu cần exit status của process do ứng dụng tạo, giữ Process object và dùng waitFor()/exitValue() sau khi đã kết thúc.

## 10. Timeout và kết thúc tiến trình

Không nên chờ vô hạn nếu child process có thể treo.

### 10.1. Chờ có timeout

~~~java
import java.util.concurrent.TimeUnit;

boolean finished = process.waitFor(10, TimeUnit.SECONDS);
if (!finished) {
    process.destroy();
}
~~~

waitFor(timeout, unit) trả true nếu process đã kết thúc trong thời gian cho phép, false nếu timeout hết.

### 10.2. Graceful termination rồi mới force

~~~java
boolean finished = process.waitFor(10, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();
    finished = process.waitFor(3, TimeUnit.SECONDS);
}

if (!finished) {
    process.destroyForcibly();
    process.waitFor();
}
~~~

destroy() yêu cầu kết thúc bình thường theo khả năng nền tảng. destroyForcibly() yêu cầu kết thúc cưỡng bức. Cách hệ điều hành thực hiện và khả năng process xử lý graceful termination có thể khác nhau.

destroyForcibly() cũng là yêu cầu, không nên giả định mọi thao tác kết thúc hoàn tất tức thì. Nếu cần xác nhận, tiếp tục chờ hoặc quan sát isAlive/onExit.

### 10.3. supportsNormalTermination

ProcessHandle.supportsNormalTermination() cho biết implementation hỗ trợ khái niệm kết thúc bình thường theo API hay không. Giá trị này không thay thế kiểm tra kết quả thực tế của destroy().

### 10.4. Không kill process chỉ dựa trên tên

Tên executable không phải định danh duy nhất. Nhiều service có thể chạy cùng binary. Trước khi yêu cầu kết thúc process, xác minh PID, start time, command, user, ownership và mục tiêu vận hành.

## 11. Quan sát và quản lý process tree

Ứng dụng có thể tạo child process, và child lại tạo grandchild. Khi parent kết thúc, process con có thể tiếp tục sống tùy OS và cách ứng dụng quản lý.

### 11.1. Lấy descendants

~~~java
ProcessHandle parent = ProcessHandle.current();
parent.descendants().forEach(handle ->
        System.out.println(handle.pid()));
~~~

Nếu cần lưu danh sách trước khi xử lý:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<ProcessHandle> descendants = parent.descendants()
        .collect(Collectors.toList());
~~~

Danh sách là snapshot tại thời điểm stream được duyệt; process tree có thể thay đổi ngay sau đó.

### 11.2. Dừng process tree

Nếu ứng dụng sở hữu các child process, nên quản lý từng Process/ProcessHandle ngay khi tạo. Khi shutdown:

1. Ngừng nhận công việc mới.
2. Yêu cầu child dừng bình thường.
3. Chờ trong grace period.
4. Quan sát child còn sống hay không.
5. Chỉ force terminate theo policy đã xác định.
6. Xác minh trạng thái và ghi nhận exit result.

Không coi một lần gọi descendants() rồi destroy từng handle là thao tác atomic. Child có thể tạo thêm descendant trong khi đang shutdown; cần ngăn child tạo công việc mới trước khi thu dọn.

### 11.3. Thứ tự dừng

Trong một cây process do ứng dụng quản lý, thường nên dừng worker ở tầng sâu trước, rồi đến parent/launcher. Tuy nhiên, thứ tự chính xác phụ thuộc protocol và dependency giữa các process. Không dùng quy tắc này để terminate process không thuộc quyền sở hữu của ứng dụng.

### 11.4. Process group và job objects

Một số hệ điều hành cung cấp cơ chế quản lý nhóm process như process groups/sessions trên Unix-like hoặc Job Objects trên Windows. ProcessHandle cung cấp abstraction chung, nhưng không phơi bày mọi khả năng quản lý nhóm của OS. Khi cần bảo đảm quản lý process tree mạnh hơn, có thể cần tích hợp OS-specific.

## 12. Quan sát process bằng công cụ hệ điều hành

ProcessHandle phù hợp để tích hợp vào Java code. Khi điều tra sự cố, nên đối chiếu với công cụ hệ điều hành.

### 12.1. Linux

~~~bash
ps -o pid,ppid,user,stat,etime,time,cmd -p <pid>
ps --forest -o pid,ppid,stat,cmd -g <process-group>
cat /proc/<pid>/status
cat /proc/<pid>/cmdline
~~~

Các lệnh và cột phụ thuộc distro/ps implementation. /proc có thể bị giới hạn trong container hoặc mount namespace.

### 12.2. macOS

~~~bash
ps -o pid,ppid,user,stat,etime,time,command -p <pid>
~~~

Có thể dùng Activity Monitor hoặc công cụ hệ thống khác để quan sát CPU, memory và process tree.

### 12.3. Windows

~~~powershell
Get-Process -Id <pid>
Get-CimInstance Win32_Process -Filter "ProcessId = <pid>" |
    Select-Object ProcessId, ParentProcessId, Name, CommandLine
~~~

Task Manager, Process Explorer và Windows Performance Recorder có thể bổ sung thông tin. Quyền truy cập command line và process details phụ thuộc security context.

## 13. Xử lý race conditions và process lifecycle

Process có thể kết thúc giữa hai lần gọi API. Vì vậy, mọi quan sát phải chấp nhận trạng thái thay đổi.

### 13.1. isAlive có thể lỗi thời ngay sau khi đọc

~~~java
if (handle.isAlive()) {
    handle.destroy();
}
~~~

Giữa isAlive và destroy, process có thể đã kết thúc. Đây là race bình thường; code cần xử lý kết quả destroy và không giả định trạng thái giữ nguyên.

### 13.2. PID reuse

Một PID có thể thuộc process mới sau khi process cũ thoát. Khi thực hiện thao tác trễ dựa trên PID, hãy xác minh startInstant/command và dùng handle đang giữ nếu có thể. Metadata cũng có thể không có, nên policy phải xử lý trường hợp không xác minh được.

### 13.3. ProcessHandle.of

~~~java
long pid = 12345L;
ProcessHandle.of(pid).ifPresentOrElse(
        handle -> System.out.println("alive=" + handle.isAlive()),
        () -> System.out.println("process not found or not visible"));
~~~

Optional.empty() không nhất thiết chứng minh PID chưa từng tồn tại; process có thể đã kết thúc hoặc không quan sát được.

### 13.4. Không giữ stream process lâu hơn cần thiết

Stream từ children(), descendants() và allProcesses() nên được đóng khi hoàn tất. Dùng try-with-resources nếu stream không được tiêu thụ ngay hoặc pipeline có thể bị short-circuit:

~~~java
try (var processes = ProcessHandle.allProcesses()) {
    processes.forEach(handle -> System.out.println(handle.pid()));
}
~~~

## 14. Bảo mật và quyền truy cập

### 14.1. Process metadata có thể nhạy cảm

Command line và arguments có thể chứa:

- Access token.
- Database URL hoặc password.
- File path riêng tư.
- User identifiers.
- Nội dung truy vấn hoặc tham số nghiệp vụ.

Chỉ thu thập trường cần thiết. Redact trước khi log và giới hạn quyền truy cập dữ liệu process.

### 14.2. Không thực thi dữ liệu đầu vào như command

Dùng ProcessBuilder với executable và arguments riêng. Validate input theo allowlist/format mong đợi. Tránh shell command interpolation.

### 14.3. Quyền điều khiển process

Một JVM không nhất thiết có quyền quan sát hoặc terminate mọi process. Tôn trọng user boundary, container namespace, OS permission và chính sách vận hành. SecurityException hoặc thông tin Optional.empty() cần được xử lý như một kết quả có thể xảy ra.

### 14.4. ProcessHandle không phải sandbox

ProcessHandle là API quan sát và điều khiển process. Nó không cô lập mã không tin cậy và không thay thế container, OS account, sandbox hoặc process isolation.

## 15. Thực hành: theo dõi child exit bất đồng bộ

Ví dụ sau tạo child process, đăng ký callback exit rồi tiếp tục công việc parent:

~~~java
Process process = new ProcessBuilder(command, argument).start();
ProcessHandle child = process.toHandle();

child.onExit().thenAccept(exited -> {
    System.out.println("child exited: " + exited.pid());
});

System.out.println("parent continues other work");
~~~

Trong ứng dụng thực tế, callback nên:

- Không thực hiện công việc blocking lâu trên completion thread.
- Ghi nhận kết quả và correlation ID.
- Đóng/giải phóng stream, file và tài nguyên liên quan.
- Lấy exit code từ Process nếu cần.
- Cập nhật state machine của worker.

Nếu cần kết hợp callback với exit code:

~~~java
process.onExit().thenAccept(completed -> {
    int exitCode = completed.exitValue();
    System.out.println("exit code = " + exitCode);
});
~~~

## 16. Mẫu thiết kế supervisor cho child process

Một service quản lý worker process nên có state machine rõ:

~~~text
STOPPED
   |
   v
STARTING
   |
   v
RUNNING
   |
   +---- exit unexpectedly ----> FAILED
   |
   +---- shutdown requested ---> STOPPING
                                  |
                         +--------+--------+
                         |                 |
                    exits in time      timeout
                         |                 |
                         v                 v
                      STOPPED        FORCE_STOPPING
                                           |
                                           v
                                        STOPPED
~~~

Supervisor nên quản lý:

- Command và arguments đã validate.
- Working directory và environment.
- ProcessHandle/PID và start time.
- stdout/stderr routing.
- Startup timeout và readiness protocol của worker.
- Exit code và restart policy.
- Graceful shutdown và force timeout.
- Số lần restart, backoff và circuit breaker.

Không restart vô hạn một worker crash liên tục. Giới hạn retry và ghi lại nguyên nhân.

## 17. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| ProcessHandle.Info thiếu command | OS không cung cấp hoặc quyền hạn chế | Xử lý Optional.empty() |
| ProcessHandle.of(pid) trả empty | PID không tồn tại hoặc không quan sát được | Xác minh namespace và process lifecycle |
| children() không thấy process mong đợi | Process đã thoát, không phải child trực tiếp hoặc snapshot timing | Kiểm tra descendants và OS process tree |
| Parent chờ mãi child | Child chờ stdin hoặc bị block khi ghi pipe | Đóng stdin hoặc drain stdout/stderr |
| waitFor không trả | Child chưa thoát | Dùng timeout và chẩn đoán child |
| exitValue ném IllegalThreadStateException | Process còn sống | Chờ waitFor hoặc onExit |
| destroy không kết thúc child | OS/child không xử lý normal termination hoặc thiếu quyền | Chờ grace period, xác minh, force theo policy |
| Log lộ token | Ghi nguyên commandLine/arguments | Redact và giảm metadata |
| Kill nhầm process | PID reuse hoặc chỉ match theo tên | Xác minh start time, command, owner và ownership |
| Descendant còn sống sau parent exit | Child được tách hoặc process tree thay đổi | Quản lý child lifecycle và OS-specific process group khi cần |

## 18. Checklist thực hành

- Đã lấy PID và thông tin process hiện tại.
- Đã đọc ProcessHandle.Info bằng Optional.
- Đã phân biệt command, arguments và commandLine.
- Đã ghi nhận rủi ro metadata nhạy cảm.
- Đã quan sát parent, children và descendants.
- Đã hiểu allProcesses chỉ phản ánh process có thể quan sát.
- Đã tạo child bằng ProcessBuilder.
- Đã lấy ProcessHandle qua Process.toHandle().
- Đã đọc stdout/stderr mà không gây pipe deadlock.
- Đã chờ child bằng waitFor và đọc exit code.
- Đã theo dõi exit bằng onExit.
- Đã thử timeout và graceful/force termination trong lab.
- Đã xử lý PID reuse và race giữa isAlive với thao tác tiếp theo.
- Đã kiểm tra process tree trên OS.
- Đã xác định quyền truy cập và giới hạn container.
- Đã ghi rõ process ownership và shutdown policy.

## Kết luận

ProcessHandle mở rộng Java runtime API từ việc chỉ quản lý child process do ứng dụng tạo sang khả năng quan sát và điều khiển process của hệ điều hành. Nó cung cấp PID, metadata, quan hệ cha/con, descendants, trạng thái sống và onExit. Process vẫn là lựa chọn cần thiết khi phải trao đổi stdin/stdout/stderr, chờ tiến trình con và lấy exit code.

Khi triển khai, hãy xử lý metadata dưới dạng Optional, kiểm soát quyền truy cập, bảo vệ command line nhạy cảm và không xem PID là định danh bền vững. Process tree có thể thay đổi giữa lúc snapshot và lúc thao tác; vì vậy, quản lý child process do ứng dụng tạo bằng ownership, timeout, graceful shutdown và xác minh trạng thái. Dùng ProcessBuilder với arguments riêng, luôn drain hoặc redirect output và chỉ terminate process đã xác minh đúng mục tiêu.
