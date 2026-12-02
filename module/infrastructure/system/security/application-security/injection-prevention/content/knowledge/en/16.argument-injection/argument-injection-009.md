# ProcessBuilder đúng cách: tách argv và ngăn argument injection trong Java

## 1. Vì sao cần dùng ProcessBuilder đúng cách?

**`java.lang.ProcessBuilder`** là API Java để khởi chạy chương trình bên ngoài với một danh sách thành phần lệnh (executable và các argument), thiết lập môi trường làm việc, chuyển hướng luồng I/O và quản lý tiến trình được tạo. Đây là lựa chọn phổ biến khi một ứng dụng Java cần gọi công cụ hệ điều hành như trình xử lý tài liệu, chuyển mã, đọc metadata hay công cụ quản trị được phê duyệt.

Trong chương **Argument injection** của mô-đun **Injection Prevention**, cần phân biệt hai câu hỏi:

1. **Dữ liệu từ client có bị shell phân tích như câu lệnh không?** Khi gọi `ProcessBuilder` trực tiếp bằng executable và argv riêng, thông thường **không có shell trung gian**.
2. **Chương trình đích có thể hiểu một argv do client cung cấp như option, đường dẫn đặc biệt, file cấu hình, biểu thức hoặc hành động không?** Hoàn toàn **có thể**. Đây là trọng tâm của **argument/option injection**.

Ví dụ, một backend gọi chương trình tìm kiếm nội dung để xử lý từ khóa do người dùng nhập. Dù Java không gọi `sh -c`, nếu từ khóa bắt đầu bằng `-` và được đặt ở vị trí chương trình phân tích option, nó vẫn có thể bị hiểu là một cờ điều khiển thay vì văn bản muốn tìm.

**Thông điệp chính:** `ProcessBuilder` giúp giữ ranh giới giữa shell và argument khi sử dụng đúng, nhưng **không biến mọi argument thành dữ liệu an toàn**. Ứng dụng vẫn phải kiểm tra hợp đồng của executable, allowlist option, xác thực đường dẫn, quyền truy cập và giới hạn tài nguyên.

Bài học này nằm trong cùng phạm vi injection prevention với SQL/NoSQL, LDAP, XPath, template, XSS và prompt injection: **một chuỗi ít tin cậy có thể trở thành cú pháp có hiệu lực nếu được đưa tới sink không đúng cách**.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

- Viết lời gọi `ProcessBuilder` đúng với danh sách executable/arguments, không dùng shell string.
- Phân biệt shell injection, argument/option injection và lỗi ngữ nghĩa của chương trình đích.
- Dùng `--` khi **công cụ cụ thể hỗ trợ**, kết hợp allowlist cho cờ và đối số nghiệp vụ.
- Cấu hình đường dẫn executable, môi trường, thư mục làm việc và dữ liệu vào/ra an toàn.
- Quản lý timeout, hủy tiến trình, process tree, stdout/stderr và giới hạn tài nguyên.
- Thiết kế unit/integration test để xác nhận các giá trị ít tin cậy không thể trở thành lệnh hay option tùy ý.

## 2. ProcessBuilder thực sự khởi chạy chương trình như thế nào?

Cách dùng cơ bản:

```java
ProcessBuilder pb = new ProcessBuilder(
    "/usr/bin/grep",
    "-F",
    "--",
    "hello world",
    "/srv/app/approved/notes.txt"
);
Process process = pb.start();
```

Về mặt ý tưởng, danh sách lệnh tương ứng với các thành phần:

| Vị trí | Chuỗi Java | Vai trò đối với chương trình đích |
| --- | --- | --- |
| 0 | `/usr/bin/grep` | Đường dẫn executable do server lựa chọn. |
| 1 | `-F` | Cờ được server chọn: tìm chuỗi literal, không dùng regex. |
| 2 | `--` | Dấu kết thúc option trong GNU grep, do server chủ động thêm. |
| 3 | `hello world` | **Một argument**: chuỗi tìm kiếm gồm cả dấu cách. |
| 4 | `/srv/app/approved/notes.txt` | Đường dẫn file từ một danh sách cho phép phía server. |

**Không có shell tự động phân tách `hello world` thành hai argument, xử lý `;`, `|` hay mở rộng `*`.** Tuy vậy, chương trình `grep` vẫn phân tích các argument theo cú pháp riêng của nó. Chính vì vậy ta chủ động dùng `-F` và `--` theo hợp đồng của **GNU grep trên Linux**.

Không nên viết:

```java
// SAI: một chuỗi chứa cả command và arguments không có nghĩa
// là Java sẽ tự phân tích nó như shell.
new ProcessBuilder("/usr/bin/grep -F hello notes.txt");

// RẤT NGUY HIỂM nếu rawInput đến từ client: chủ động bật shell.
new ProcessBuilder(
    "/bin/sh", "-c", "grep -F " + rawInput + " notes.txt"
);
```

Ở ví dụ đầu, Java có thể cố khởi chạy một executable mang tên toàn bộ chuỗi, dẫn tới lỗi, thay vì tự chia chuỗi theo dấu cách. Ở ví dụ sau, `/bin/sh -c` **chính là shell**, nên shell sẽ diễn giải chuỗi chứa input.

### Các dạng constructor và command list

```java
// Dùng varargs, từng phần tử là một argument riêng.
new ProcessBuilder("/usr/bin/grep", "-F", "--", term, file);

// Hoặc dùng danh sách có cấu trúc.
List<String> argv = List.of("/usr/bin/grep", "-F", "--", term, file);
new ProcessBuilder(argv);
```

`ProcessBuilder.command()` cho phép xem/chỉnh danh sách argument. Không nên chia sẻ một `ProcessBuilder` có thể bị thay đổi giữa nhiều request hoặc nhiều thread: cấu hình builder có tính mutable và không phải cơ chế phân quyền. Hãy tạo builder mới từ các giá trị đã xác thực cho mỗi tác vụ, hoặc dùng abstraction quản lý command không cho code không tin cậy chỉnh executable hay option.

**Lưu ý nền tảng:** Trên Unix, hệ điều hành nhận argv tách biệt khi thực thi executable. Trên Windows, quá trình tạo process/đọc command line có cơ chế quoting và parser của chương trình đích khác nhau; Java cố gắng đóng gói các argument phù hợp nhưng không thể đảm bảo mọi executable/`.bat`/`cmd.exe` đều hiểu quoting theo một quy tắc. Cần kiểm thử trên đúng nền tảng sản xuất và không chủ động chuyển dữ liệu ít tin cậy vào shell/batch parser.

## 3. Shell injection khác argument injection như thế nào?

```mermaid
flowchart TD
    A["Input client"] --> B{"Ứng dụng gọi executable theo cách nào?"}
    B -->|"sh -c / cmd /c + chuỗi"| C["Shell parser"]
    C --> D["Nguy cơ shell command injection"]
    B -->|"ProcessBuilder với argv riêng"| E["Program argument parser"]
    E --> F{"Client điều khiển option / DSL / URI?"}
    F -->|"Có"| G["Nguy cơ argument/option injection"]
    F -->|"Không: allowlist + data contract"| H["Chương trình nhận dữ liệu theo dự kiến"]
    H --> I["Quyền tối thiểu + timeout + giới hạn tài nguyên"]
```

| Loại lỗi | Điểm dữ liệu bị hiểu nhầm | Ví dụ anti-pattern |
| --- | --- | --- |
| **Shell injection** | Shell phân tích input thành toán tử, command substitution, pipeline, redirect... | `sh -c "tool " + userInput` |
| **Argument/option injection** | Chương trình đích hiểu một argument như cờ hoặc hành động | `tool userSuppliedValue` khi giá trị có thể được parse như option |
| **Path/argument misuse** | Chương trình chấp nhận đường dẫn đặc biệt, URI, glob hoặc quy ước nội bộ | Truyền raw path/URL không có policy cho công cụ |
| **DSL injection** | Một argument chứa ngôn ngữ riêng của chương trình đích | Truyền raw query, script, filter, regex hoặc template |
| **Environment/PATH hijack** | Quá trình tìm executable/thư viện/thiết lập runtime bị điều khiển | Gọi executable không cố định hoặc kế thừa môi trường không đáng tin |
| **Data exposure / resource abuse** | Process có thể đọc, ghi hoặc xử lý ngoài phạm vi quyền | Chọn file/tenant tùy ý, stdout không giới hạn, thiếu timeout |

Phân tách argv chủ yếu xử lý **ranh giới shell**; nó không bảo vệ tất cả các ngôn ngữ con do executable triển khai. Một tiện ích có thể coi `@file` là response file, dấu `-` là stdin, `file:` là URI cục bộ, hoặc một argument là biểu thức cấu hình; các quy ước đó **phụ thuộc từng chương trình**.

Vì vậy, một review bảo mật tốt phải xem **tài liệu/hợp đồng của executable đích**, không dừng lại ở việc code đã dùng `ProcessBuilder`.

## 4. Những anti-pattern thường gặp

### 4.1. Chủ động gọi shell với chuỗi có input

```java
// KHÔNG AN TOÀN: rawName đến từ HTTP request.
String cmd = "grep " + rawName + " /srv/app/approved/notes.txt";
new ProcessBuilder("/bin/sh", "-c", cmd).start();
```

Đưa dữ liệu vào `sh -c` khiến shell parser có thể diễn giải ký tự đặc biệt. Thay bằng executable và argv riêng, không cố “escape shell” như giải pháp mặc định.

### 4.2. Không dùng shell nhưng vẫn nhận option từ client

```java
// KHÔNG AN TOÀN: userTerm có thể được chương trình hiểu như option.
new ProcessBuilder(
    "/usr/bin/grep",
    userTerm,
    "/srv/app/approved/notes.txt"
).start();
```

Với nhiều công cụ CLI, một giá trị bắt đầu bằng `-` có thể được parser xem là option. Ngay cả khi không có shell, chương trình đích vẫn có thể đổi hành vi. Mẫu bảo vệ trên GNU grep là dùng những cờ tĩnh như `-F` và `--` để chấm dứt vùng option, sau đó mới truyền pattern và file.

### 4.3. Cho client chọn toàn bộ command list

```java
// KHÔNG AN TOÀN: caller quyết định executable và arguments.
List<String> argv = request.getCommands();
new ProcessBuilder(argv).start();
```

Đây không chỉ là “escape chưa đủ”: API đã trao cho client quyền **chọn chương trình cần chạy**. Không nên hỗ trợ một endpoint chung nhận command array từ request, kể cả khi mỗi chuỗi được truyền thành một argv riêng.

### 4.4. Ghép một option được cho là “vô hại”

```java
// KHÔNG AN TOÀN nếu rawMode có thể là option/cấu trúc bất kỳ.
new ProcessBuilder("/opt/app/bin/converter", rawMode, fixedFile).start();
```

Nếu người dùng chỉ được chọn chế độ `fast` hoặc `quality`, backend phải ánh xạ thành các option **do server định nghĩa**, không đưa nguyên chuỗi `rawMode` cho executable. Một giá trị hợp lệ về ký tự vẫn có thể đại diện cho chế độ nguy hiểm hoặc hành động ngoài hợp đồng.

### 4.5. Dùng `--` như một giải pháp phổ quát

`--` là quy ước phổ biến để kết thúc option trong nhiều tiện ích Unix/GNU, **không phải đảm bảo chung cho tất cả executable**. Một số chương trình không hỗ trợ; một số có cú pháp riêng, subcommands, response files hoặc parser thứ cấp. Dấu `--` cũng không ngăn chương trình xử lý một argument như URL, đường dẫn đặc biệt, regex hay script.

**Muốn dùng `--` an toàn, phải xác minh chính tiện ích và vị trí chấp nhận nó**, và chỉ đặt sau những option do server quản lý.

## 5. Ví dụ Java hoàn chỉnh: tìm chuỗi literal trong file được phép

Giả sử ứng dụng chỉ có hai tài liệu nội bộ, được lưu trong thư mục server quản lý. Endpoint cho người dùng tìm một **chuỗi literal** trong một tài liệu được phép. Đây là ví dụ **Linux, GNU grep, Java 17** để minh họa `ProcessBuilder` và ranh giới của option injection. Nếu có thể thực hiện nghiệp vụ bằng Java I/O thuần (chẳng hạn đọc các file nhỏ với `Files`), **ưu tiên không tạo subprocess**.

Hợp đồng:

- `docKey` chỉ được là `terms` hoặc `policy`.
- `needle` phải là chuỗi có từ 1 đến 100 ký tự Java, không chứa NUL hoặc control character; với chức năng tìm dòng, xuống dòng không thuộc hợp đồng.
- File path được chọn từ registry server; request **không mang raw path**.
- Executable và các cờ `-F`, `--` do server cố định.
- Output không cần đọc vì endpoint chỉ trả lời **có/không có chuỗi**; exit code `0` nghĩa là tìm thấy, `1` là không thấy, các mã khác là lỗi theo hợp đồng GNU grep.
- Child có timeout, stdin bị đóng, stdout/stderr không được trả thẳng cho client.

```java
import java.io.File;
import java.io.IOException;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SafeDocumentSearch {
    private static final long MAX_WAIT_SECONDS = 2L;

    private static Path approvedDocument(String key) {
        if ("terms".equals(key)) {
            return Path.of("/srv/app/approved/terms.txt");
        }
        if ("policy".equals(key)) {
            return Path.of("/srv/app/approved/policy.txt");
        }
        throw new IllegalArgumentException("Unknown document");
    }

    private static String validatedNeedle(String raw) {
        if (raw == null || raw.isEmpty() || raw.length() > 100) {
            throw new IllegalArgumentException("Invalid search term");
        }
        for (int i = 0; i < raw.length(); i++) {
            if (Character.isISOControl(raw.charAt(i))) {
                throw new IllegalArgumentException("Control character denied");
            }
        }
        return raw;
    }

    public static boolean containsLiteral(String docKey, String rawNeedle)
            throws IOException, InterruptedException, TimeoutException {
        Path approvedPath = approvedDocument(docKey);
        String needle = validatedNeedle(rawNeedle);

        ProcessBuilder pb = new ProcessBuilder(
            "/usr/bin/grep",
            "-F",                      // fixed-string, không phải regex
            "--",                      // GNU grep: kết thúc option
            needle,                    // đúng một argument dữ liệu
            approvedPath.toString()    // file do server chọn
        );
        pb.directory(new File("/srv/app"));
        pb.environment().clear();
        pb.environment().put("PATH", "/usr/bin:/bin");
        pb.environment().put("LC_ALL", "C");

        // API trả về boolean nên không cần giữ output trong bộ nhớ.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process p = pb.start();
        try {
            // Đóng stdin pipe để chương trình không chờ input ngoài ý muốn.
            p.getOutputStream().close();

            boolean finished = p.waitFor(
                MAX_WAIT_SECONDS, TimeUnit.SECONDS
            );
            if (!finished) {
                throw new TimeoutException("PROCESS_TIMEOUT");
            }

            int status = p.exitValue();
            if (status == 0) return true;
            if (status == 1) return false;
            throw new IOException("SEARCH_TOOL_FAILED");
        } finally {
            // Đường dọn dẹp minh họa. Cần supervisor nếu tool sinh
            // descendants hoặc cần deadline nghiêm ngặt toàn tác vụ.
            if (p.isAlive()) {
                p.destroy();
                if (!p.waitFor(200, TimeUnit.MILLISECONDS)) {
                    p.destroyForcibly();
                    if (!p.waitFor(1, TimeUnit.SECONDS)) {
                        throw new IOException("PROCESS_CLEANUP_FAILED");
                    }
                }
            }
        }
    }
}
```

### Vì sao ví dụ này chống được đường injection đã mô tả?

1. `approvedDocument` là allowlist theo khóa nghiệp vụ. Người dùng không điều khiển tên executable hoặc đường dẫn file.
2. `validatedNeedle` kiểm tra input ở runtime, giới hạn kích thước và loại bỏ control character. Đây là chính sách của ứng dụng, không phải hàm “escape shell”.
3. `new ProcessBuilder(executable, arg1, ...)` đưa mỗi thành phần thành một phần tử argument. Không có `sh -c`, `bash -c` hoặc `cmd /c`.
4. `-F` chuyển pattern thành **chuỗi literal** thay vì biểu thức regex của `grep`. Đó là bảo vệ ở **ngữ cảnh của chương trình đích**.
5. `--` (theo GNU grep) ngăn những chuỗi bắt đầu bằng `-` ở các argument tiếp theo bị hiểu thành cờ. Đây là bảo vệ **option parser**, khác với việc tránh shell.
6. `pb.environment().clear()` giảm các biến môi trường không cần thiết. `PATH`, `LC_ALL` được đặt có chủ đích; executable vẫn được gọi bằng đường dẫn tuyệt đối.
7. `Redirect.DISCARD` dùng cho stdout/stderr vì hàm chỉ cần exit code, tránh pipe bị đầy khi không có reader. Không dùng `Redirect.DISCARD` cho stdin; sau `start()`, ứng dụng chủ động đóng `p.getOutputStream()`.
8. `waitFor(timeout)` chỉ chờ, **không tự kết thúc child**. Khối `finally` gửi yêu cầu dừng và force-kill nếu cần. Logic dọn dẹp có thể bị ảnh hưởng bởi `InterruptedException` hoặc lỗi hạ tầng; production cần process supervisor/cleanup policy phù hợp.

**Giới hạn của minh họa:** `grep -F` có thể khớp nhiều dòng và vận hành theo locale, encoding, kích thước file hoặc cách xử lý file nhị phân. Kiểu kiểm tra `raw.length()` đếm UTF-16 code unit, không phải byte hoặc Unicode code point. Với hợp đồng Unicode chặt chẽ, phải bổ sung kiểm tra tính hợp lệ của chuỗi và biểu diễn cuối cùng. Các file trong registry phải được quản lý quyền, tránh symlink/hardlink hoặc thay file ngoài ý muốn. Cần xác thực **người dùng có quyền đọc tài liệu cụ thể** trước khi gọi hàm.

## 6. Quy tắc argument/option injection và ý nghĩa của `--`

Một chương trình CLI thường có grammar như:

```text
executable [options] [--] [operands...]
```

Nhưng đó chỉ là mô hình chung, không phải tiêu chuẩn bắt buộc cho mọi công cụ.

### 6.1. Các loại argument cần xem xét

| Input hoặc cú pháp | Vì sao cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Argument bắt đầu bằng `-` | Có thể bị xem là option nếu parser chưa hết vùng cờ | Chọn option từ server; dùng `--` khi công cụ hỗ trợ |
| `--output`, `--config`, `--exec` | Một số option làm thay đổi file, config hoặc hành động | Không cho user cung cấp option raw; ánh xạ từ enum nghiệp vụ |
| Chuỗi sau `--` | Không còn là option theo quy ước của công cụ | Vẫn có thể là **đường dẫn/URI/DSL nguy hiểm** |
| `@response-file` | Một số công cụ đọc argument bổ sung từ file chỉ định | Kiểm tra hợp đồng của tool và cấm/kiểm soát cú pháp đó khi cần |
| `-` đứng riêng | Có thể có nghĩa stdin/stdout | Chỉ cho phép nếu đúng ý định và luồng I/O được quản lý |
| Wildcard `*` | Không được shell mở rộng nếu không dùng shell, nhưng **tool có thể tự hiểu glob** | Tùy công cụ, chọn chế độ literal hoặc allowlist |
| URL và scheme đặc biệt | Tool có thể truy cập network, file local hoặc protocol phụ | Allowlist protocol, host, path và network policy |
| Regex, filter, expression | Một argv có thể là cả một ngôn ngữ con | Dùng API literal hoặc compiler/parser an toàn của sink |
| Tên file có dấu cách | Nếu argv tách đúng thì vẫn chỉ là một argument | Không tự chèn quote shell; giữ nguyên một phần tử |
| NUL hoặc control character | Có thể không thể truyền an toàn qua OS argv hoặc gây lỗi parser/log | Từ chối theo hợp đồng input |

### 6.2. Tại sao không chỉ kiểm tra bằng blacklist?

Nếu chỉ cấm dấu chấm phẩy hoặc pipe để “chống injection”, ta mới nghĩ tới cú pháp shell mà bỏ qua ý nghĩa thực của `--config`, `--output`, `@file` hoặc các DSL. Ngược lại, một chuỗi hợp lệ có dấu cách, dấu nháy hoặc ký tự Unicode không nhất thiết nguy hiểm nếu nó được chuyển đúng như dữ liệu và chương trình đích không tự đánh giá nó như code.

**Phải định nghĩa loại dữ liệu hợp lệ cho từng vị trí argv**: filename, URL, enum operation, string literal, số nguyên, filter hay file descriptor. Sau đó kiểm tra đúng vị trí nhận dữ liệu, không dùng một hàm `sanitizeCommand(String)` chung cho mọi tool.

### 6.3. Nếu công cụ không hỗ trợ `--`?

Đừng tự thêm `--` rồi giả định đã an toàn. Có thể:

- Sử dụng một API native/library thay vì CLI.
- Chuyển dữ liệu qua stdin hoặc file được tạo an toàn, nếu chính công cụ hỗ trợ và luồng I/O được giới hạn.
- Dùng cú pháp chỉ dành cho operand do tài liệu công cụ bảo đảm; tránh để input nằm ở vị trí phân tích option.
- Giới hạn field bằng allowlist nghiêm ngặt, hoặc không triển khai tính năng cho phép input tùy ý.
- Chọn một executable khác có giao diện tách cấu trúc và dữ liệu rõ hơn.

Một argument **không trở nên an toàn chỉ vì nằm ở vị trí cuối**. Hành vi phải được kiểm tra với chính phiên bản CLI sử dụng trong triển khai.

## 7. ProcessBuilder: cấu hình môi trường, đường dẫn và working directory

### 7.1. Executable phải đáng tin cậy

Nếu gọi `new ProcessBuilder("tool", ...)`, runtime có thể tìm executable bằng cơ chế PATH/hệ điều hành tương ứng. Một môi trường hoặc thư mục thực thi bị ảnh hưởng có thể khiến ứng dụng chạy nhầm binary.

Với công cụ quan trọng, nên:

- Sử dụng đường dẫn executable **tuyệt đối** do server cấu hình/đóng gói, ví dụ `/usr/bin/grep`.
- Giữ thư mục chứa binary và các thư viện phụ thuộc chỉ có thể ghi bởi người quản trị/CI đáng tin.
- Không cho client tự chọn tên binary, script, working directory hoặc environment variables.
- Hạn chế quyền hệ điều hành của account chạy service; không chạy công cụ quyền root/administrator khi không cần thiết.
- Theo dõi cập nhật và kiểm tra version/behavior của công cụ; option hợp lệ có thể thay đổi giữa các bản.

### 7.2. `environment()` không phải một “kho bí mật”

`ProcessBuilder.environment()` trả về map mutable của môi trường sẽ áp dụng cho child. Mặc định child có thể kế thừa những biến của parent. Nếu môi trường chứa secret hoặc cấu hình tác động tới runtime, việc khởi chạy tool có thể vô tình tiết lộ hoặc bị ảnh hưởng.

Hãy truyền tập biến tối thiểu cần thiết. `PATH`, `HOME`, `TMPDIR`, `LANG`/`LC_ALL`, biến proxy, biến Java/Python loader hoặc thư viện chia sẻ có thể thay đổi hành vi chương trình. Không truyền giá trị environment do caller tự chọn mà không có hợp đồng và validation.

**Không dùng `environment().clear()` một cách máy móc** nếu executable cần môi trường hệ thống để hoạt động đúng (đặc biệt trên Windows). Hãy xác định tập biến cần thiết và kiểm thử trên môi trường thật.

### 7.3. `directory()` không phải sandbox

`pb.directory(new File(...))` đặt **working directory** cho process, không hạn chế process truy cập các thư mục khác. Một chương trình có quyền đọc file ngoài thư mục làm việc vẫn có thể đọc chúng khi được đưa đường dẫn thích hợp.

Với path do người dùng chọn:

1. Ưu tiên nhận **ID tài nguyên** rồi map sang path đã được server xác minh.
2. Kiểm tra quyền truy cập trước khi khởi chạy, bao gồm tenant/role và quyền trên file.
3. Nếu phải resolve path từ input, xác định root cho phép, canonicalization phù hợp và chính sách symlink rõ ràng.
4. Tránh TOCTOU (file được thay thế giữa lúc kiểm tra và dùng). Với file không tin cậy, có thể cần mở an toàn, copy vào thư mục staging do service sở hữu hoặc dùng interface hỗ trợ file descriptor.
5. Không coi `startsWith(root.toString())` trên chuỗi raw là kiểm tra path an toàn: phải dùng API đường dẫn và xét symlink/case/normalization theo hệ điều hành.

## 8. Stdout, stderr, stdin và khả năng bị treo

`ProcessBuilder` có thể đọc/ghi các luồng chuẩn thông qua `Process.getInputStream()` (stdout của child), `Process.getErrorStream()` (stderr của child) và `Process.getOutputStream()` (stdin của child).

Một lỗi thường gặp là:

```java
Process p = new ProcessBuilder("/opt/app/bin/tool", fixedArg).start();
int code = p.waitFor(); // Có thể treo nếu child ghi đầy pipe stdout/stderr.
```

Nếu child liên tục ghi vào stdout hoặc stderr trong khi parent không đọc, buffer pipe của OS có thể đầy khiến child **chặn ở thao tác ghi** và không bao giờ kết thúc. `waitFor()` phía parent sẽ tiếp tục chờ.

Chiến lược hợp lý tùy trường hợp:

| Nhu cầu | Cách xử lý |
| --- | --- |
| Chỉ cần exit code | `redirectOutput(Redirect.DISCARD)` và `redirectError(Redirect.DISCARD)`; đóng stdin nếu không dùng. |
| Cần một lượng output nhỏ | Đọc **đồng thời** với `waitFor`, giới hạn số byte và dùng deadline/cleanup. |
| Output có thể lớn | Streaming với backpressure và quota; không giữ toàn bộ vào RAM. |
| Muốn gộp stdout/stderr | `redirectErrorStream(true)` theo nhu cầu, nhưng vẫn giới hạn tổng output. |
| Cần cung cấp input cho tool | Ghi vào stdin riêng, đóng khi xong, giới hạn size và timeout cho cả thao tác ghi. |
| Log process | Chỉ lưu metadata/nhóm lỗi cần thiết; không ghi raw secret, file nội bộ hoặc output chưa được lọc. |

Trong Java, `Redirect.DISCARD` là cách chuyển **output** sang nơi bỏ qua (Java 9+); không dùng nó như một redirect input tổng quát. Nếu không có input, đóng `p.getOutputStream()` để child thấy EOF.

**Không dùng `inheritIO()` mặc định trong dịch vụ xử lý request** nếu output của công cụ có thể chứa thông tin khách hàng hoặc vượt giới hạn log. Cần quyết định rõ đâu là nơi nhận dữ liệu, ai có quyền đọc và mức quota.

## 9. Timeout, cancellation và process tree

`ProcessBuilder.start()` trả về `Process` để ứng dụng quản lý vòng đời. Một process có thể chạy quá lâu, treo vì I/O, mở process khác hoặc tạo file dở dang. Giới hạn thời gian và tài nguyên là **phòng vệ chiều sâu** bên cạnh phòng chống injection.

### 9.1. `waitFor(timeout)` không tự kill child

```java
Process p = new ProcessBuilder(
    "/usr/bin/sleep", "10"
).redirectOutput(ProcessBuilder.Redirect.DISCARD)
 .redirectError(ProcessBuilder.Redirect.DISCARD)
 .start();

p.getOutputStream().close();

boolean finished = p.waitFor(1, TimeUnit.SECONDS);
if (!finished) {
    p.destroy(); // Yêu cầu chấm dứt child trực tiếp.
    if (!p.waitFor(200, TimeUnit.MILLISECONDS)) {
        p.destroyForcibly();
        p.waitFor(1, TimeUnit.SECONDS);
    }
}
```

Ví dụ này chỉ minh họa deadline của **child trực tiếp**. `destroyForcibly()` không tự bảo đảm các process con/cháu (descendants) được hủy. Một descendant có thể tiếp tục giữ file, CPU, mạng hoặc pipe sau khi parent đã thoát.

### 9.2. Theo dõi và hạn chế process tree

- Trên Linux/Unix, có thể dùng process group/session, supervisor hoặc cgroup/container phù hợp. Dừng PID gốc không đồng nghĩa toàn bộ process tree đã dừng.
- Trên Windows, cần xét Job Objects hoặc supervisor hỗ trợ terminate tree. `ProcessHandle.descendants()` có thể giúp quan sát nhưng chỉ là ảnh chụp tức thời, không phải containment hoàn chỉnh.
- Khi HTTP client disconnect hoặc server shutdown, phải xác định policy hủy job hoặc chuyển sang background worker có quản lý rõ ràng.
- Tác vụ có side effect nên dùng staging và chỉ công bố output sau khi kết thúc thành công; timeout không tự rollback phần việc đã thực hiện.
- Khi dùng `InterruptedException`, code cần truyền hoặc khôi phục interrupt state phù hợp, và không để đường dọn dẹp bỏ sót child đang chạy.

### 9.3. Giới hạn tài nguyên ngoài timeout

| Giới hạn | Lý do |
| --- | --- |
| Wall-clock timeout | Ngăn một process giữ slot xử lý quá lâu. |
| CPU/memory | Ngăn tác vụ tiêu thụ quá nhiều tài nguyên **trước** timeout. |
| PID/process count | Hạn chế spawn descendants ngoài dự kiến. |
| Stdout/stderr bytes | Tránh tràn RAM, log hoặc disk. |
| Input/file size | Tránh xử lý dữ liệu quá lớn hoặc lặp tốn kém. |
| Concurrency/queue | Ngăn nhiều request đồng thời làm cạn host dù mỗi process có timeout riêng. |
| Filesystem/network scope | Giảm tác động nếu executable hoặc argument bị lạm dụng. |
| Retry budget | Tránh tạo nhiều tác vụ trùng sau timeout; xử lý idempotency. |

Timeout **không phải bằng chứng command đã an toàn**: lệnh không mong muốn có thể gây hậu quả trước khi hết hạn. Phòng vệ mạnh nhất vẫn là giảm quyền/chức năng của process và không cho input điều khiển executable hay option.

## 10. Khác biệt Windows, Unix và các tiện ích có DSL riêng

**Unix/Linux:** `ProcessBuilder` thường khởi chạy executable với argv riêng. Không cần thêm dấu nháy bao quanh argument có dấu cách nếu đã truyền dưới dạng một phần tử `String`. Nếu chủ động gọi `sh -c`, `bash -c`, hoặc script tự parse chuỗi, bạn đã đưa shell/parser trở lại luồng xử lý.

**Windows:** cơ chế tạo process và parsing command line có khác biệt. Một số executable sử dụng parser tự viết; batch file hoặc `cmd.exe /c` sẽ đưa cú pháp shell vào lại. Dùng executable rõ ràng, tránh gọi `cmd.exe`/`powershell.exe` từ request không tin cậy, và kiểm thử quoting trên đúng phiên bản Java/Windows và chương trình đích.

**Công cụ có DSL riêng:** ví dụ chương trình hỗ trợ script, công thức filter, template, biểu thức regex hoặc response file. Ngay khi argv được phân tách đúng, dữ liệu có thể tiếp tục được diễn giải bởi **parser của công cụ**. Nếu nghiệp vụ chỉ cần literal string, dùng chế độ literal; nếu cần biểu thức có cấu trúc, phải xây AST/DSL bằng API an toàn hoặc dùng registry mẫu đã duyệt.

### Dùng thư viện Java thay vì command bên ngoài khi có thể

Với một số nghiệp vụ, API native tránh hoàn toàn một lớp attack surface:

- Tính SHA-256: `java.security.MessageDigest`.
- Đọc/lọc nội dung file nhỏ: `java.nio.file.Files` và logic Java có giới hạn.
- Nén/giải nén đơn giản: Java stream APIs, nhưng vẫn cần chính sách chống path traversal/zip bomb.
- Xử lý HTTP: `java.net.http.HttpClient` với kiểm tra URL, host, scheme, DNS/network policy.

Tuy nhiên, chuyển sang thư viện không tự giải quyết mọi vấn đề: path traversal, XML/JSON/template injection, quyền truy cập tài liệu và resource exhaustion vẫn phải được xử lý theo ngữ cảnh.

## 11. Kiểm thử ProcessBuilder và argument injection

Các test nên chạy trong môi trường development/QA cô lập với dữ liệu giả, role quyền hạn chế và các executable test đã được kiểm soát. **Không kiểm thử bằng cách thực thi lệnh phá hoại hoặc tác động dữ liệu production.**

### 11.1. Ma trận kiểm thử

| Tình huống | Input hoặc trạng thái | Kết quả mong đợi |
| --- | --- | --- |
| Chuỗi tìm kiếm bình thường | `hello world` | Vẫn là **một argv**, không bị tách tại khoảng trắng. |
| Chuỗi bắt đầu bằng `-` | `--help` làm dữ liệu tìm kiếm | Với GNU grep `-F --`, không đổi thành option help. |
| Dấu shell metacharacter | `;`, `|`, `&`, `$`, dấu nháy | Không bị shell parse; nếu nằm trong hợp đồng thì được xử lý như literal. |
| Pattern giống regex | `a.*b` | `grep -F` tìm đúng ký tự literal, không coi `.*` là regex. |
| Đường dẫn do caller tự chọn | `../../private/config` | Không có API raw path; docKey sai bị từ chối. |
| Executable do caller tự chọn | `command=other-tool` | Không được ảnh hưởng đường dẫn executable cố định. |
| Option không trong hợp đồng | `mode=...` ngoài enum | Bị từ chối, không thành argv điều khiển. |
| Response-file syntax | Input giống `@config` | Chỉ là dữ liệu nếu công cụ/hợp đồng cho phép; không tự đọc response file. |
| NUL/newline/control | Chuỗi có ký tự điều khiển | Schema từ chối trước `start()`. |
| Unicode và dấu cách | Từ khóa Unicode hợp lệ | Không bị phá vỡ argv; encoding thực tế được test theo OS/tool. |
| Tên file bắt đầu bằng `-` | File đã được phép nhưng tên giống option | `--` hoạt động theo đúng contract tool; không chọn option. |
| Tệp/tenant ngoài quyền | `docKey` hợp lệ nhưng caller không có quyền | Authorization từ chối trước khi chạy child. |
| Executable không tồn tại | Test env cố tình thiếu tool | Phân loại lỗi spawn, không trả internal path cho client. |
| Exit code 0 | Chuỗi có trong file test | Trả `true`. |
| Exit code 1 | Chuỗi không có trong file test | Trả `false`, không nhầm timeout. |
| Exit code khác | File/permission lỗi | Trả lỗi có kiểm soát, không lộ stderr. |
| Chạy quá hạn | Child test hợp lệ được giữ lâu | Gửi kill, reap/cleanup theo policy. |
| Output lớn | Tool test sinh nhiều output | Stream hoặc redirect theo quota; không cạn bộ nhớ. |
| Child sinh descendant | Tool test gọi process phụ | Quan sát và xử lý group/supervisor theo yêu cầu. |
| Request bị hủy | Client disconnect/shutdown | Không bỏ lại job ngoài policy. |
| Nhiều request đồng thời | Vượt max slots | Giới hạn concurrency, tránh DoS. |
| Windows deployment | Executable và argument có dấu cách/Unicode | Xác nhận parser/quoting thực tế đúng nền tảng. |

### 11.2. Unit test ý định lệnh trước khi spawn

Một mẫu thiết kế dễ kiểm thử là tách **bước xây cấu hình argv** khỏi **bước gọi `start()`**. Ví dụ:

```java
// Pseudocode unit test cho helper xây command.
List<String> argv = makeGrepArgs(
    "terms",
    "--help"
);

assertEquals("/usr/bin/grep", argv.get(0));
assertEquals("-F", argv.get(1));
assertEquals("--", argv.get(2));
assertEquals("--help", argv.get(3));
assertEquals(
    "/srv/app/approved/terms.txt",
    argv.get(4)
);

// Không có chuỗi shell "-c" hay raw executable từ request.
```

`makeGrepArgs` ở đây là một helper giả định được tách khỏi `containsLiteral` trong kiến trúc thực tế; code mẫu phía trên chưa khai báo hàm này. Unit test giúp chứng minh cấu trúc argv. Integration test vẫn cần thực thi tiện ích đã được kiểm soát để xác nhận **argument parser của executable cụ thể** và hành vi trên OS thực.

### 11.3. Điều kiện đạt quan trọng

Đừng chỉ assert API trả `200` hay không bị exception. Với đầu vào biên, cần kiểm tra:

1. Executable path vẫn cố định.
2. Số lượng, thứ tự và ý nghĩa của argv nằm trong hợp đồng.
3. Input không trở thành option, script, URI hoặc path ngoài policy.
4. Không có shell/batch parser được gọi ngoài ý định.
5. Process kết thúc và được thu dọn trong ngân sách.
6. Dữ liệu ngoài quyền không được đọc/ghi; output không làm lộ secret.
7. Mọi lỗi được phân loại đúng: validation, spawn, nonzero exit, timeout, output limit, cancellation.

## 12. Các sai lầm thường gặp

- **“ProcessBuilder tự chống mọi loại injection.”** Nó chủ yếu giúp truyền command/argv trực tiếp; chương trình đích vẫn có thể diễn giải argument như option hoặc DSL.
- **“Mỗi thành phần truyền riêng nên không cần kiểm tra input.”** Argument tách riêng vẫn có thể là `--config`, file path, URI hay cú pháp đặc biệt.
- **“Đã dùng `--` thì chắc chắn an toàn.”** Không phải mọi tool hỗ trợ `--`; nó không chặn parser thứ cấp hoặc quyền đọc path.
- **“Chỉ cần regex cho phép chữ số/chữ cái.”** Số và chữ vẫn có thể biểu diễn option nghiệp vụ nguy hiểm; cần kiểm tra **ý nghĩa** theo trường.
- **“Đóng dấu nháy vào chuỗi là an toàn.”** Với argv riêng, quote shell không cần thiết; thêm quote có thể đổi dữ liệu hoặc phá parser của tool.
- **“Có timeout thì được phép gọi shell raw.”** Timeout không ngăn shell injection và không giới hạn tác động tức thời.
- **“`directory()` khóa process trong thư mục đó.”** Nó chỉ đặt current working directory, không phải filesystem sandbox.
- **“Process đã thoát thì toàn bộ process tree đã thoát.”** Descendant có thể sống tiếp hoặc giữ pipe/file.
- **“Không đọc stdout vẫn không có vấn đề.”** Pipe không được drain có thể làm child treo; redirect hoặc đọc có giới hạn.
- **“Mọi môi trường Java đều giống Linux.”** Windows quoting, batch/parser và signal semantics khác nhau.
- **“Log toàn bộ command line giúp debug tốt hơn.”** Có thể làm lộ secret, PII, path nhạy cảm và dữ liệu do caller kiểm soát.
- **“Dùng executable tuyệt đối là đủ.”** Vẫn cần kiểm tra file path, quyền, environment, output, option semantics và tài nguyên.

## 13. Checklist triển khai và code review

1. Có thật sự cần process bên ngoài không? Có API Java/library an toàn hơn để đáp ứng nghiệp vụ không?
2. Executable có được server lựa chọn bằng đường dẫn đáng tin, không nhận từ input không tin cậy không?
3. Có sử dụng `new ProcessBuilder(executable, arg1, ...)` hoặc list argv đúng kiểu, tránh `sh -c`, `cmd /c` và string shell không?
4. Với từng argument do client ảnh hưởng, đã xác định ngữ nghĩa của nó trong **parser của tool** chưa?
5. Những option và subcommand có được ánh xạ từ enum/allowlist do server định nghĩa không?
6. `--` có được dùng đúng vị trí và đúng công cụ hỗ trợ, cùng chế độ literal nếu chương trình có regex/DSL không?
7. File path, URL, resource ID, working directory và environment có được kiểm tra nguồn và quyền không?
8. App/child có chạy với quyền tối thiểu, filesystem/network hạn chế và dependency/binary do bên đáng tin quản lý không?
9. Stdin/stdout/stderr có giới hạn và không khiến child treo hoặc log tràn; đã đóng/thu hồi handle chưa?
10. Có timeout, cancellation, xác nhận child reap và chính sách quản lý descendant/process tree theo nền tảng không?
11. Có giới hạn memory, CPU, PID, số request đồng thời, queue, output và file tạm không?
12. Lỗi có được phân loại và phản hồi an toàn, log có request ID nhưng không lộ secret không?
13. Test đã kiểm tra metacharacters, giá trị bắt đầu bằng `-`, Unicode, option/DSL, path/tenant, exit code, timeout và khác biệt Windows/Unix chưa?

**Nguyên tắc cốt lõi:** **dùng ProcessBuilder với executable cố định và argv tách riêng là cần thiết nhưng chưa đủ**. Để chống argument injection, phải **giữ quyền chọn option, command và cấu trúc trong tay server**, validate từng giá trị theo hợp đồng của công cụ đích, kiểm soát tài nguyên/đường dẫn và xử lý đầy đủ vòng đời tiến trình. Một chuỗi của client không được phép trở thành shell command, executable hoặc option có quyền lực ngoài mục đích của API.
