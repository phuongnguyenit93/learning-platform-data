# Khởi động bằng start và xử lý lỗi tạo tiến trình

## 1. start() là ranh giới giữa cấu hình và tiến trình thực

`ProcessBuilder` mô tả cách khởi chạy một chương trình bên ngoài: executable, danh sách tham số, thư mục làm việc và môi trường. Phương thức `start()` yêu cầu hệ điều hành tạo tiến trình và trả về một đối tượng `Process` để ứng dụng tương tác với tiến trình đó.

Cần phân biệt hai nhóm kết quả:

- **Không tạo được tiến trình:** `start()` ném exception, thường là `IOException`. Không có đối tượng `Process` hợp lệ để chờ hoặc đọc output.
- **Tiến trình đã được tạo nhưng chạy thất bại:** `start()` trả về `Process`; sau đó chương trình con kết thúc với exit code khác 0. Đây là kết quả thực thi của chương trình con, không phải lỗi tạo tiến trình.

Phân biệt đúng hai trường hợp giúp log, retry và xử lý lỗi chính xác. Ví dụ, executable không tồn tại là lỗi khởi động; executable chạy được nhưng không tìm thấy file đầu vào thường là lỗi nghiệp vụ của chương trình con.

Bài thuộc chương **ProcessBuilder** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn áp dụng trong Java hiện đại. `ProcessBuilder` được đưa vào từ Java 5 và vẫn là API chuẩn để cấu hình rồi tạo tiến trình. Nội dung tập trung vào `start()`, lỗi khởi động, kiểm tra môi trường, xử lý kết quả và các nguyên tắc an toàn khi gọi chương trình bên ngoài.

## 2. Cấu hình ProcessBuilder trước khi gọi start()

`ProcessBuilder` nhận lệnh dưới dạng danh sách chuỗi. Phần tử đầu tiên là chương trình cần chạy; các phần tử tiếp theo là từng tham số riêng biệt.

Ví dụ trên hệ thống Unix-like:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/git");
command.add("status");
command.add("--short");

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

Ví dụ trên Windows:

```java
List<String> command = new ArrayList<String>();
command.add("C:\\Tools\\report.exe");
command.add("--format");
command.add("json");

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

Đường dẫn executable trong hai ví dụ là minh họa theo nền tảng. Ứng dụng thực tế nên lấy đường dẫn đã được cấu hình và xác thực trong môi trường triển khai.

### 2.1. Mỗi phần tử là một argument

Không ghép toàn bộ lệnh thành một chuỗi rồi mong ProcessBuilder tự tách dấu cách:

```java
// Không nên: một chuỗi command không phải cách truyền argument an toàn.
String commandLine = "/usr/bin/tool --input report final.csv";
```

Thay vào đó, mỗi tham số là một phần tử:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/tool");
command.add("--input");
command.add("report final.csv");

ProcessBuilder builder = new ProcessBuilder(command);
```

Tên file có dấu cách vẫn là một argument duy nhất. Không cần tự thêm dấu nháy quanh giá trị argument; việc đặt ranh giới argument đã được thể hiện bằng các phần tử trong list.

`ProcessBuilder` không tự chạy lệnh thông qua shell. Các ký tự như dấu chấm phẩy, pipe hoặc dấu chuyển hướng được truyền như dữ liệu argument. Nếu thật sự cần cú pháp shell, ứng dụng phải gọi shell một cách tường minh; việc này làm tăng rủi ro injection và khác biệt giữa các hệ điều hành.

### 2.2. Kiểm tra command list

Trước khi gọi `start()`, kiểm tra:

- Danh sách command không null và không rỗng.
- Phần tử executable không null hoặc rỗng.
- Các argument không null.
- Executable đến từ cấu hình đáng tin cậy hoặc allowlist.
- Các giá trị đầu vào không bị ghép thành một đoạn lệnh shell.

Ví dụ kiểm tra cơ bản:

```java
static void validateCommand(List<String> command) {
    if (command == null || command.isEmpty()) {
        throw new IllegalArgumentException(
                "command must not be empty"
        );
    }

    if (command.get(0) == null || command.get(0).length() == 0) {
        throw new IllegalArgumentException(
                "executable must not be empty"
        );
    }

    for (int i = 0; i < command.size(); i++) {
        if (command.get(i) == null) {
            throw new IllegalArgumentException(
                    "command argument must not be null"
            );
        }
    }
}
```

Kiểm tra này giúp phát hiện lỗi cấu hình trước khi gọi hệ điều hành. Nó không chứng minh executable tồn tại hoặc có quyền chạy; các điều kiện đó vẫn có thể thay đổi giữa lúc kiểm tra và lúc khởi động.

## 3. start() hoạt động như thế nào?

Luồng cơ bản:

1. Tạo danh sách executable và arguments.
2. Tạo `ProcessBuilder`.
3. Thiết lập thư mục làm việc nếu cần.
4. Thiết lập environment nếu cần.
5. Thiết lập cách gộp hoặc đọc standard error.
6. Gọi `start()`.
7. Nếu thành công, nhận `Process`.
8. Gửi input nếu chương trình con cần.
9. Đọc output và error để tránh pipe bị đầy.
10. Chờ tiến trình kết thúc và kiểm tra exit code.

Ví dụ tối giản:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/tool",
        "--version"
);

try {
    Process process = builder.start();
    System.out.println("process started");
} catch (IOException e) {
    System.err.println("Cannot create process: " + e.getMessage());
}
```

Ví dụ này chỉ chứng minh tiến trình được tạo. Nó chưa kiểm tra chương trình con chạy thành công, vì chưa chờ kết thúc và chưa đọc exit code.

### 3.1. start() trả về Process

Khi `start()` thành công, `Process` cung cấp các kênh tương tác:

| Phương thức | Hướng dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `getOutputStream()` | Ứng dụng → tiến trình con | Ghi vào standard input của tiến trình con |
| `getInputStream()` | Tiến trình con → ứng dụng | Đọc standard output |
| `getErrorStream()` | Tiến trình con → ứng dụng | Đọc standard error |
| `waitFor()` | Ứng dụng chờ | Đợi tiến trình kết thúc và nhận exit code |
| `exitValue()` | Ứng dụng đọc | Lấy exit code nếu tiến trình đã kết thúc |
| `destroy()` | Ứng dụng → tiến trình con | Yêu cầu kết thúc tiến trình |

Không gọi `exitValue()` trước khi tiến trình kết thúc; phương thức có thể ném `IllegalThreadStateException` nếu tiến trình vẫn đang chạy.

### 3.2. start() không chờ chương trình hoàn tất

`start()` trả về ngay khi tiến trình đã được tạo và có thể chạy độc lập. Nó không chờ chương trình con làm xong công việc.

```java
Process process = builder.start();

System.out.println("The child process has been created.");

int exitCode = process.waitFor();

System.out.println("Child exit code: " + exitCode);
```

`waitFor()` có thể ném `InterruptedException`. Ứng dụng phải quyết định có hủy tiến trình hay để tiến trình tiếp tục, đồng thời bảo toàn trạng thái interrupt khi phù hợp.

## 4. IOException: lỗi thường gặp khi tạo tiến trình

`ProcessBuilder.start()` ném `IOException` nếu xảy ra lỗi I/O khi tạo tiến trình. Một số nguyên nhân thường gặp:

| Nguyên nhân | Ví dụ | Cách điều tra |
| --- | --- | --- |
| Không tìm thấy executable | Sai đường dẫn hoặc PATH không chứa chương trình | Kiểm tra đường dẫn và môi trường |
| Không có quyền thực thi | File tồn tại nhưng user chạy ứng dụng không được phép chạy | Kiểm tra quyền file và quyền user dịch vụ |
| Executable không hợp lệ | File sai định dạng hoặc không phải chương trình có thể chạy trên hệ điều hành | Kiểm tra định dạng và kiến trúc |
| Working directory không tồn tại | Thư mục cấu hình đã bị xóa hoặc mount chưa sẵn sàng | Kiểm tra thư mục và quyền truy cập |
| Tài nguyên hệ thống cạn | Hệ điều hành không tạo thêm được process hoặc handle | Kiểm tra giới hạn process, bộ nhớ và tài nguyên |
| Environment không phù hợp | Executable phụ thuộc biến môi trường nhưng biến bị thiếu | Kiểm tra environment mà tiến trình nhận |

Thông điệp cụ thể phụ thuộc hệ điều hành, JDK và nguyên nhân. Không parse nội dung message để quyết định logic nghiệp vụ vì định dạng thông báo không phải hợp đồng ổn định.

### 4.1. Bắt IOException tại ranh giới khởi động

Ví dụ:

```java
Process process;

try {
    process = builder.start();
} catch (IOException e) {
    System.err.println("Cannot start configured executable.");
    System.err.println("Reason: " + e.getMessage());
    throw e;
}
```

Chỉ gán biến `process` khi `start()` thành công. Nếu có exception, không có process handle để gọi `waitFor()` hoặc `destroy()`.

Trong ứng dụng thực tế, nên ghi thêm tên tác vụ, executable đã chuẩn hóa, working directory và correlation ID. Tránh log toàn bộ arguments nếu chúng có thể chứa mật khẩu, token hoặc dữ liệu cá nhân.

### 4.2. Giữ nguyên nguyên nhân gốc khi bổ sung ngữ cảnh

Nếu cần chuyển exception thành lỗi miền ứng dụng, giữ exception gốc làm cause:

```java
static Process startReport(ProcessBuilder builder)
        throws IOException {

    try {
        return builder.start();
    } catch (IOException e) {
        IOException wrapped = new IOException(
                "Unable to start report generator"
        );
        wrapped.initCause(e);
        throw wrapped;
    }
}
```

`initCause` có trong Java 5. Giữ cause giúp log và hệ thống quan sát vẫn truy được lỗi hệ điều hành ban đầu.

## 5. SecurityException và lỗi cấu hình đầu vào

`SecurityException` là unchecked exception có thể xuất hiện khi môi trường thực thi từ chối thao tác tạo tiến trình. Ứng dụng không nên coi việc bắt exception này là cơ chế bảo vệ chính; quyền chạy chương trình cần được giới hạn bằng cấu hình triển khai, quyền hệ điều hành, container hoặc sandbox của nền tảng.

Một số lỗi cấu hình có thể được phát hiện trước khi gọi `start()`:

- Command list rỗng.
- Executable null.
- Argument null.
- Đường dẫn hoặc cấu hình không đúng định dạng theo hợp đồng ứng dụng.

Ví dụ:

```java
if (executable == null || executable.length() == 0) {
    throw new IllegalArgumentException(
            "executable is required"
    );
}

if (!workingDirectory.isDirectory()) {
    throw new IllegalArgumentException(
            "working directory does not exist"
    );
}
```

Kiểm tra thư mục trước giúp thông báo rõ hơn, nhưng không loại bỏ race condition: thư mục có thể bị xóa hoặc quyền truy cập có thể thay đổi trước khi `start()` chạy. Vì vậy, vẫn phải xử lý `IOException` tại điểm gọi.

Không dựa vào Security Manager như một cơ chế sandbox cho ứng dụng mới. Các JDK hiện đại đã vô hiệu hóa cơ chế này; hãy dùng ranh giới quyền của hệ điều hành và môi trường triển khai.

## 6. Thiết lập working directory

Mặc định, tiến trình con kế thừa thư mục làm việc hiện tại của ứng dụng. Điều này có thể khiến chương trình tìm file sai nếu ứng dụng được chạy từ service manager, IDE, container hoặc một thư mục khác.

Dùng `directory(File)` để chỉ định thư mục làm việc:

```java
File workingDirectory = new File("/srv/report-job");

ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--input",
        "daily.csv"
);

builder.directory(workingDirectory);

Process process = builder.start();
```

Trong ví dụ, đường dẫn tương đối `daily.csv` được chương trình con diễn giải theo working directory đã đặt.

### 6.1. Xác thực working directory

Có thể kiểm tra cấu hình trước:

```java
if (workingDirectory == null
        || !workingDirectory.isDirectory()
        || !workingDirectory.canRead()) {
    throw new IllegalArgumentException(
            "working directory is not accessible"
    );
}
```

Nếu chương trình con cần ghi file, cần kiểm tra quyền ghi theo yêu cầu. Các phương thức kiểm tra quyền chỉ là bước xác nhận sơ bộ; thao tác thực tế vẫn có thể thất bại do ACL, mount, quota hoặc thay đổi trạng thái hệ thống.

### 6.2. Ưu tiên đường dẫn rõ ràng

Không phụ thuộc thư mục hiện tại ngầm định. Dùng working directory rõ ràng và xác định đường dẫn file theo hợp đồng của tác vụ.

Nếu input/output là file quan trọng, ứng dụng nên truyền đường dẫn tuyệt đối hoặc một đường dẫn tương đối có gốc làm việc đã được cấu hình rõ ràng.

## 7. Thiết lập environment cho tiến trình con

`environment()` trả về map biến môi trường mà tiến trình con sẽ nhận. Map này ban đầu chứa bản sao môi trường kế thừa từ tiến trình cha.

Ví dụ:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--format",
        "json"
);

Map<String, String> environment = builder.environment();
environment.put("APP_MODE", "batch");
environment.put("REPORT_REGION", "apac");

Process process = builder.start();
```

Chỉ thêm hoặc thay biến cần thiết. Gọi `clear()` sẽ xóa toàn bộ biến kế thừa; việc này có thể khiến executable không được tìm thấy hoặc không hoạt động vì thiếu PATH, HOME, thư viện hoặc cấu hình hệ thống.

### 7.1. Không đưa secret vào command line nếu có kênh an toàn hơn

Arguments và environment có thể bị quan sát bởi công cụ quản trị, log, dump hoặc tiến trình có đủ quyền trên máy. Không coi environment là kho bí mật an toàn tuyệt đối.

Nếu chương trình con hỗ trợ, ưu tiên cơ chế truyền secret phù hợp với nền tảng, ví dụ file tạm có quyền truy cập giới hạn hoặc kênh input đã được thiết kế. Xóa giá trị khỏi map sau khi gọi start không bảo đảm xóa mọi bản sao mà hệ điều hành đã tạo.

## 8. Xử lý standard output và standard error

Mặc định, tiến trình con có ba pipe:

- Standard input: `Process.getOutputStream()`.
- Standard output: `Process.getInputStream()`.
- Standard error: `Process.getErrorStream()`.

Nếu chương trình con ghi nhiều dữ liệu vào pipe mà ứng dụng không đọc, pipe có thể đầy. Khi đó tiến trình con bị chặn khi ghi, còn ứng dụng có thể đang chờ tiến trình kết thúc. Đây là một dạng deadlock phổ biến khi dùng Process.

### 8.1. Gộp standard error vào standard output

Nếu không cần phân biệt hai luồng, dùng `redirectErrorStream(true)`:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--check"
);

builder.redirectErrorStream(true);

Process process = builder.start();
```

Khi đó output và error được chuyển vào cùng luồng đọc qua `getInputStream()`. Cách này đơn giản hóa việc drain output nhưng không giữ riêng loại thông điệp.

### 8.2. Đọc output trong khi tiến trình chạy

Với output vừa phải và đã gộp stderr, có thể đọc pipe trước khi gọi waitFor:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--version"
);
builder.redirectErrorStream(true);

Process process = builder.start();
process.getOutputStream().close();

String output = readUtf8Limited(
        process.getInputStream(),
        65536
);

int exitCode = process.waitFor();

System.out.println(output);
System.out.println("exitCode=" + exitCode);
```

Đóng standard input báo cho chương trình con biết ứng dụng không gửi thêm dữ liệu. Nếu chương trình con cần input, hãy ghi đủ dữ liệu, flush và đóng stream theo giao thức của nó.

### 8.3. Giới hạn lượng output giữ trong bộ nhớ nhưng vẫn drain hết pipe

Không nên giữ output không giới hạn trong RAM. Helper sau chỉ lưu tối đa số byte cấu hình, nhưng vẫn đọc hết stream để chương trình con không bị kẹt vì pipe đầy:

```java
static String readUtf8Limited(InputStream input, int maxBytes)
        throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    ByteArrayOutputStream kept = new ByteArrayOutputStream();
    byte[] buffer = new byte[4096];
    int count;

    while ((count = input.read(buffer)) != -1) {
        int remaining = maxBytes - kept.size();

        if (remaining > 0) {
            int toKeep = Math.min(count, remaining);
            kept.write(buffer, 0, toKeep);
        }
    }

    return new String(kept.toByteArray(), "UTF-8");
}
```

Ví dụ này giả định output theo UTF-8. Nếu cắt đúng giữa một chuỗi byte UTF-8 nhiều byte, phần cuối của đoạn diagnostic có thể được giải mã thành ký tự thay thế. Nếu cần lưu output đầy đủ, hãy stream ra file hoặc nơi lưu trữ có giới hạn thay vì tăng bộ nhớ vô hạn.

### 8.4. Khi cần giữ stdout và stderr riêng

Nếu không gộp hai luồng, phải đọc cả `getInputStream()` và `getErrorStream()` đồng thời, thường bằng hai thread chuyên drain stream. Không đọc tuần tự một luồng đến EOF trong khi bỏ mặc luồng kia nếu tiến trình có thể ghi nhiều dữ liệu vào cả hai.

Sau khi đọc xong, đóng các stream. Khi reader thread gặp IOException, ghi nhận lỗi và vẫn thực hiện cleanup tiến trình theo chính sách của ứng dụng.

## 9. Phân biệt lỗi start với exit code khác zero

Một tiến trình có thể khởi động thành công rồi kết thúc với mã khác zero. Đây là kết quả của chương trình con.

```java
Process process = builder.start();

int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("child process completed successfully");
} else {
    System.err.println(
            "child process failed with exit code " + exitCode
    );
}
```

Không viết logic chỉ bắt `IOException` rồi cho rằng mọi lỗi của chương trình con đã được xử lý. `IOException` ở `start()` nói rằng không tạo được tiến trình; exit code nói rằng tiến trình đã chạy và tự kết thúc với trạng thái nào đó.

Exit code có ý nghĩa riêng theo từng executable. Đọc tài liệu chương trình con để biết mã nào là thành công, lỗi input, lỗi cấu hình hoặc lỗi tạm thời.

### 9.1. Bảng phân loại kết quả

| Tình huống | Biểu hiện | Hướng xử lý |
| --- | --- | --- |
| Executable không tồn tại | `start()` ném IOException | Kiểm tra cấu hình và cài đặt |
| Không có quyền chạy | Thường là IOException hoặc lỗi quyền từ môi trường | Kiểm tra user và ACL |
| Command không hợp lệ | Có thể lỗi xác thực trước start hoặc exception khi khởi động | Kiểm tra command list |
| Tiến trình chạy thành công | start trả Process, exit code theo hợp đồng là 0 | Ghi nhận hoàn thành |
| Tiến trình chạy nhưng thất bại | start trả Process, exit code khác 0 | Phân tích output và mã lỗi |
| Ứng dụng bị interrupt khi chờ | waitFor ném InterruptedException | Cleanup theo chính sách và khôi phục interrupt |

## 10. Xử lý interrupt và cleanup

`waitFor()` chờ không giới hạn thời gian và có thể bị interrupt. Nếu ứng dụng không thể tiếp tục chờ, cần quyết định cách kết thúc tiến trình con.

Ví dụ:

```java
Process process = builder.start();

try {
    int exitCode = process.waitFor();
    System.out.println("exitCode=" + exitCode);
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    IOException wrapped = new IOException(
            "Interrupted while waiting for child process"
    );
    wrapped.initCause(e);
    throw wrapped;
}
```

Ví dụ trên thể hiện hai nguyên tắc:

- Gửi yêu cầu dừng tiến trình khi tác vụ không còn được chờ.
- Khôi phục interrupt flag bằng `Thread.currentThread().interrupt()` trước khi truyền lỗi lên tầng gọi.

Trên Java 5, `Process.destroy()` yêu cầu tiến trình kết thúc nhưng không cung cấp bảo đảm mạnh rằng toàn bộ tiến trình con hoặc hậu duệ đã dừng. Nếu ứng dụng khởi chạy tool tạo process con, cần có cơ chế quản lý process tree ở cấp hệ điều hành hoặc công cụ điều phối.

### 10.1. Cleanup khi đọc output gặp lỗi

Nếu ứng dụng đã có Process nhưng việc đọc stream gặp IOException, không bỏ mặc tiến trình chạy không kiểm soát:

```java
Process process = builder.start();

try {
    process.getOutputStream().close();
    String output = readUtf8Limited(
            process.getInputStream(),
            65536
    );
    int exitCode = process.waitFor();

    System.out.println(output);
    System.out.println(exitCode);
} catch (IOException e) {
    process.destroy();
    throw e;
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();

    IOException wrapped = new IOException(
            "Interrupted while waiting for child process"
    );
    wrapped.initCause(e);
    throw wrapped;
} finally {
    try {
        process.getInputStream().close();
    } catch (IOException ignored) {
        // Preserve the primary result or exception.
    }

    try {
        process.getErrorStream().close();
    } catch (IOException ignored) {
        // Preserve the primary result or exception.
    }

    try {
        process.getOutputStream().close();
    } catch (IOException ignored) {
        // Preserve the primary result or exception.
    }
}
```

Đây là ví dụ cleanup cơ bản với một output stream đã gộp. Nếu không gộp stderr, cần reader cho cả hai stream. Khi cleanup, không che mất exception gốc bằng lỗi đóng stream.

## 11. Timeout và giới hạn thời gian chạy

`Process.waitFor()` của Java 5 không có tham số timeout. Nếu chương trình con có thể treo, không nên để request hoặc worker chờ vô thời hạn.

Các lựa chọn thiết kế:

- Dùng cơ chế timeout của hệ điều hành hoặc process supervisor.
- Chạy tác vụ trong worker có deadline và có đường cleanup rõ ràng.
- Trên JDK mới hơn, dùng overload `waitFor(timeout, TimeUnit)` được bổ sung từ Java 8.
- Sau timeout, gửi yêu cầu dừng và xác nhận tiến trình đã kết thúc theo chính sách triển khai.

Ví dụ dùng API timeout Java 8+:

```java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();
}
```

Đây là API bổ sung sau Java 5; không dùng đoạn này nếu source phải compile bằng Java 5. Nếu cần khả năng timeout trên runtime cũ, triển khai bằng bộ điều phối thread/deadline và cleanup phù hợp, tránh tự tạo một thread không giới hạn cho mỗi tiến trình.

## 12. An toàn khi khởi chạy chương trình bên ngoài

Khởi chạy process trao quyền thực thi cho một chương trình khác dưới quyền của ứng dụng hiện tại. Cần coi executable, arguments, environment và working directory là một phần của ranh giới bảo mật.

### 12.1. Chỉ cho phép executable đã xác định

- Dùng đường dẫn tuyệt đối hoặc cơ chế resolve đã kiểm soát.
- Allowlist executable được phép chạy.
- Không lấy executable trực tiếp từ request người dùng.
- Kiểm tra file không bị thay thế ngoài ý muốn trong môi trường triển khai.
- Chạy ứng dụng bằng user có quyền tối thiểu cần thiết.

Dùng tên executable trần và phụ thuộc PATH có thể khiến ứng dụng chạy nhầm chương trình nếu PATH bị thay đổi hoặc không giống môi trường dự kiến.

### 12.2. Không nối input người dùng vào shell command

An toàn hơn khi truyền mỗi input như một argument riêng:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/report-tool");
command.add("--file");
command.add(validatedFileName);

ProcessBuilder builder = new ProcessBuilder(command);
```

Cách này tránh việc ứng dụng tự ghép input thành cú pháp shell. Tuy vậy, executable vẫn phải xác thực nội dung argument theo hợp đồng của chính nó; một argument có thể mang ý nghĩa đặc biệt đối với chương trình đích.

### 12.3. Kiểm soát dữ liệu nhạy cảm và output

- Không log token, password hoặc dữ liệu riêng tư trong arguments.
- Giới hạn kích thước output được giữ trong bộ nhớ.
- Không trả nguyên stderr nội bộ cho người dùng cuối nếu chứa đường dẫn hoặc thông tin nhạy cảm.
- Đặt giới hạn thời gian và số process đồng thời.
- Xác định ai sở hữu và chịu trách nhiệm dừng tiến trình.
- Ghi nhận executable, mã thoát, thời gian chạy và correlation ID theo chính sách log.

## 13. Ví dụ hoàn chỉnh: start, đọc output và xử lý lỗi

Ví dụ sau chạy một executable đã được cấu hình, gộp stderr vào stdout, đóng stdin vì không cần gửi dữ liệu, drain output với giới hạn bộ nhớ và phân biệt lỗi tạo process với exit code:

```java
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;

public class ProcessStartDemo {

    private static final int MAX_OUTPUT_BYTES = 65536;

    public static void main(String[] args) {
        List<String> command = new ArrayList<String>();
        command.add("/usr/bin/report-tool");
        command.add("--version");

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(new File("/srv/report-job"));
        builder.redirectErrorStream(true);

        Process process;

        try {
            process = builder.start();
        } catch (IOException e) {
            System.err.println("Process creation failed: " + e.getMessage());
            return;
        } catch (SecurityException e) {
            System.err.println("Process launch was denied by the runtime.");
            return;
        }

        try {
            process.getOutputStream().close();

            String output = readUtf8Limited(
                    process.getInputStream(),
                    MAX_OUTPUT_BYTES
            );

            int exitCode = process.waitFor();

            System.out.println(output);

            if (exitCode == 0) {
                System.out.println("Task completed.");
            } else {
                System.err.println(
                        "Task exited with code " + exitCode
                );
            }
        } catch (IOException e) {
            process.destroy();
            System.err.println("Process I/O failed: " + e.getMessage());
        } catch (InterruptedException e) {
            process.destroy();
            Thread.currentThread().interrupt();
            System.err.println("Waiting for process was interrupted.");
        } finally {
            closeQuietly(process.getInputStream());
            closeQuietly(process.getErrorStream());
            closeQuietly(process.getOutputStream());
        }
    }

    private static String readUtf8Limited(
            InputStream input,
            int maxBytes) throws IOException {

        ByteArrayOutputStream kept = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        int count;

        while ((count = input.read(buffer)) != -1) {
            int remaining = maxBytes - kept.size();

            if (remaining > 0) {
                int toKeep = Math.min(count, remaining);
                kept.write(buffer, 0, toKeep);
            }
        }

        return new String(kept.toByteArray(), "UTF-8");
    }

    private static void closeQuietly(InputStream input) {
        try {
            input.close();
        } catch (IOException ignored) {
            // Cleanup must not hide the primary failure.
        }
    }

    private static void closeQuietly(java.io.OutputStream output) {
        try {
            output.close();
        } catch (IOException ignored) {
            // Cleanup must not hide the primary failure.
        }
    }
}
```

Trong triển khai thực tế, cần thay executable và working directory bằng cấu hình của môi trường. Nếu chương trình con cần input, hãy ghi input trước khi đọc output và đóng stdin đúng lúc. Nếu cần giữ stderr riêng, bổ sung một reader chạy đồng thời.

## 14. Checklist chẩn đoán lỗi tạo tiến trình

Khi `start()` thất bại, kiểm tra theo thứ tự:

1. Command list có rỗng hoặc chứa null không?
2. Executable có đúng đường dẫn và đúng định dạng cho hệ điều hành không?
3. User chạy ứng dụng có quyền thực thi file không?
4. Working directory có tồn tại và có thể truy cập không?
5. PATH và environment có giống môi trường triển khai dự kiến không?
6. Executable có phụ thuộc thư viện hoặc runtime chưa được cài đặt không?
7. Hệ thống có giới hạn process, file descriptor hoặc tài nguyên không?
8. Có chính sách OS/container chặn việc tạo process không?
9. Arguments có được truyền thành từng phần tử đúng ranh giới không?
10. Có nhầm lỗi start với exit code khác zero không?
11. Ứng dụng có đọc stdout/stderr để tránh pipe bị đầy không?
12. Có timeout, interrupt handling và cleanup khi lỗi không?

Ghi nhận exception đầy đủ cùng thông tin tác vụ đã được làm sạch. Không tự động retry mọi IOException: lỗi executable không tồn tại hoặc quyền bị từ chối sẽ không tự hết sau vài lần thử. Chỉ retry khi đã phân loại được lỗi tạm thời và thao tác có tính idempotent.

## 15. Bài tập tự kiểm tra

1. `ProcessBuilder.start()` trả về kiểu dữ liệu nào?
2. Khi nào start ném IOException?
3. Nếu start ném IOException, có Process handle để gọi destroy không?
4. Vì sao lỗi executable không tồn tại khác với exit code khác zero?
5. Mỗi phần tử trong command list đại diện cho điều gì?
6. Vì sao không nên ghép input người dùng thành shell command?
7. `directory(File)` ảnh hưởng thế nào đến đường dẫn tương đối của chương trình con?
8. `environment()` ban đầu chứa những giá trị nào?
9. Vì sao không nên clear environment một cách tùy tiện?
10. `redirectErrorStream(true)` thay đổi cách đọc stream thế nào?
11. Vì sao phải drain stdout và stderr?
12. Vì sao đóng stdin khi chương trình con không cần input?
13. `waitFor()` có thể ném exception nào khi thread bị interrupt?
14. Cần làm gì với interrupt flag sau khi xử lý InterruptedException?
15. Vì sao exit code khác zero không phải lỗi tạo tiến trình?
16. Java 5 có overload waitFor với timeout không?
17. Tại sao không nên log toàn bộ arguments?
18. Khi nào nên retry lỗi tạo tiến trình?

**Gợi ý đáp án:**

1. Một đối tượng Process.
2. Khi có lỗi I/O trong lúc tạo tiến trình, ví dụ executable hoặc working directory không thể truy cập.
3. Không. start chưa trả về Process hợp lệ.
4. Trường hợp đầu không tạo được tiến trình; trường hợp sau tiến trình đã chạy và tự kết thúc với mã lỗi.
5. Phần tử đầu là executable; các phần tử sau là từng argument.
6. Để tránh injection và lỗi tách argument.
7. Làm thư mục gốc cho các đường dẫn tương đối của chương trình con.
8. Bản sao environment được kế thừa từ tiến trình cha.
9. Có thể làm mất PATH và biến cần thiết để executable chạy.
10. Gộp stderr vào stdout để đọc một stream.
11. Pipe đầy có thể chặn tiến trình con và gây deadlock.
12. Để chương trình con nhận EOF khi không có dữ liệu đầu vào.
13. InterruptedException.
14. Gọi Thread.currentThread().interrupt() nếu đã xử lý interrupt và tiếp tục truyền lỗi hoặc kết thúc.
15. Vì tiến trình đã được tạo và chạy.
16. Không; overload timeout được bổ sung từ Java 8.
17. Arguments có thể chứa secret hoặc dữ liệu nhạy cảm.
18. Chỉ khi lỗi được phân loại là tạm thời và retry an toàn.

## 16. Tài liệu tham khảo

- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): command, working directory, environment, redirectErrorStream và start.
- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): stream, waitFor, exitValue và destroy.
- [Java SE API — IOException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/IOException.html): lỗi I/O trong quá trình tạo và tương tác với process.
- [Java SE API — InterruptedException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InterruptedException.html): xử lý thread bị interrupt khi chờ.
- [Java SE API — SecurityException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SecurityException.html): exception khi thao tác bị từ chối bởi chính sách truy cập.

**Ghi nhớ:** `start()` tạo tiến trình và trả về `Process`; lỗi tạo thường được báo bằng `IOException`. Sau khi tạo thành công, phải đọc output, chờ tiến trình và kiểm tra exit code riêng. Truyền executable cùng từng argument bằng danh sách, cấu hình working directory và environment rõ ràng, drain pipe, xử lý interrupt và giới hạn quyền chạy chương trình ngoài.
