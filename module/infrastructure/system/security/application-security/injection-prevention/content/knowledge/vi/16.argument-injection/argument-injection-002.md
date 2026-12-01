# Command option injection: khi dữ liệu trở thành tùy chọn của lệnh hệ điều hành

## 1. Command option injection là gì?

**Command option injection** là một dạng **argument injection** xảy ra khi dữ liệu không tin cậy, vốn phải được dùng như một đối số thông thường (tên file, mẫu tìm kiếm, tên nhánh, URL, v.v.), lại được **bộ phân tích tham số dòng lệnh của chương trình đích** hiểu thành *option*, *flag* hoặc một thành phần điều khiển hành vi. Trong trường hợp này, dữ liệu vẫn có thể được truyền nguyên vẹn thành **một phần tử argv**: lỗi không nhất thiết nằm ở shell, mà nằm ở **ý nghĩa của đối số đối với chương trình được gọi**.

Ví dụ, một ứng dụng dùng chương trình tìm kiếm văn bản để tra cứu trong file. Người dùng được phép nhập *mẫu tìm kiếm*, chứ không được chọn chế độ tìm kiếm, đường dẫn output hoặc các tùy chọn khác. Nếu chương trình đích nhận chuỗi bắt đầu bằng dấu gạch ngang như `-n` hoặc `--help` tại vị trí mà nó phân tích thành option, hành vi thực thi có thể khác ý định.

Nguyên tắc xuyên suốt module *Injection Prevention* là: **đừng để dữ liệu không tin cậy trở thành cú pháp hoặc quyền điều khiển**. Với SQL, ta dùng parameterized query; với LDAP, ta tách filter value khỏi filter syntax; với shell, ta tránh dựng command string; còn với **command option injection**, cần xử lý ranh giới giữa **các đối số dữ liệu** và **ngôn ngữ options của từng công cụ**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **shell command injection** với **option injection** trong chương trình đích.
2. Giải thích vì sao sử dụng `argv` riêng hoặc `shell=false` là cần thiết nhưng có thể **chưa đủ**.
3. Nhận diện dấu `-`, `--option`, option có giá trị, pseudo-argument và parser nhiều tầng trong CLI.
4. Dùng `--` đúng khi công cụ hỗ trợ; ưu tiên API thư viện, allowlist flag và giá trị dữ liệu đã kiểm tra.
5. Kiểm soát file path, executable, working directory, environment, quyền và giới hạn tài nguyên.
6. Thiết kế test chứng minh dữ liệu không đổi được ý nghĩa command hoặc làm phát sinh side effect trái phép.

## 2. Ba tầng diễn giải rất dễ bị nhầm lẫn

Một chương trình backend tạo process thường đi qua những tầng sau:

```mermaid
flowchart TD
    A["Input HTTP / queue / file / database"] --> B["Application chọn executable, args, env"]
    B --> C{"Có gọi shell?"}
    C -->|"Có: sh -c, cmd /c..."| D["Shell phân tích toán tử, quote, expansion"]
    C -->|"Không: argv riêng"| E["OS tạo process với argv"]
    D --> E
    E --> F["CLI phân tích -x, --long-option, positional args"]
    F --> G["CLI xử lý file / network / dữ liệu / subcommand"]
    G --> H["Tác dụng thực tế dưới quyền của process"]
```

**Tầng 1 — Ứng dụng:** quyết định executable và tạo các argument từ đâu. Nếu client được tùy ý chọn executable, ứng dụng đã trao quyền ngoài ý định ngay cả khi không có shell.

**Tầng 2 — Shell (nếu có):** diễn giải ký tự như `;`, `&&`, `|`, `$(...)`, redirection hay newline theo shell cụ thể. Ngăn shell injection bằng cách không đưa đầu vào chưa tin cậy vào chuỗi lệnh cho shell.

**Tầng 3 — CLI option parser:** sau khi process đã được tạo, công cụ như `grep`, `git`, `tar` hay `curl` tự quyết định các argv element nào là option, operand, tên file, pattern hoặc script. **Dấu `;` có thể chỉ còn là dữ liệu khi truyền argv riêng, nhưng chuỗi `-n` vẫn có thể là một option hợp lệ của công cụ.**

Vì thế:

> **Không dùng shell ≠ mọi đối số đều là dữ liệu thuần.**

Một API có thể ngăn hoàn toàn shell tokenization mà vẫn cho input tác động trực tiếp đến trình phân tích options hoặc một *ngôn ngữ con* khác của chương trình đích.

## 3. Ví dụ dễ hiểu: tìm trong file bằng grep

Giả sử endpoint chỉ cho người dùng tìm một chuỗi văn bản **theo nghĩa đen** trong một file đã được backend phê duyệt.

Code Python sử dụng mảng argv, không có shell, nhưng vẫn còn thiếu kiểm soát:

```python
import subprocess

def search_unsafe(pattern: str, approved_file: str):
    # Không gọi shell, nhưng pattern có thể bắt đầu bằng '-'.
    return subprocess.run(
        ["/usr/bin/grep", "-F", pattern, approved_file],
        shell=False,
        check=False,
        capture_output=True,
        text=True,
    )
```

Ở đây `-F` là flag do ứng dụng chọn, yêu cầu tìm chuỗi literal thay vì diễn giải mẫu như regular expression. Nếu `pattern` bằng `hello`, công cụ tìm chuỗi `hello`. Nhưng khi `pattern` bằng `-n`, một số cách phân tích options có thể coi nó là flag **in số dòng**, chứ không phải chuỗi `-n` cần tìm. Tùy tool, phiên bản và trình phân tích options, những đối số bắt đầu bằng dấu gạch ngang có thể bị xử lý như options ngay cả khi xuất hiện sau một operand.

Đó là một ví dụ thay đổi ngữ nghĩa không cần chạy thêm shell command. Với các công cụ có option điều khiển file output, cấu hình, thực thi hook hoặc truy cập network, ảnh hưởng có thể lớn hơn việc chỉ thêm số dòng.

### Sửa bằng ranh giới kết thúc options (khi CLI hỗ trợ)

```python
import subprocess

def search_literal(pattern: str, approved_file: str) -> bool:
    # Preconditions: pattern có giới hạn độ dài và file đã được authorize.
    result = subprocess.run(
        ["/usr/bin/grep", "-F", "--", pattern, approved_file],
        shell=False,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=3,
    )
    if result.returncode == 0:
        return True         # Có ít nhất một match.
    if result.returncode == 1:
        return False        # grep: không có match.
    raise RuntimeError("SEARCH_TOOL_FAILED")
```

Trong `grep` hỗ trợ quy ước này, `--` cho biết **kết thúc phần options**. Đối số sau đó được hiểu là operand, nên chuỗi `-n` không bị biến thành option. `-F` bảo đảm nội dung `pattern` không thành regex; hai lớp này giải quyết **hai ngữ cảnh riêng**. `approved_file` phải là file hợp lệ, được phân quyền và do backend quyết định; một giá trị bằng `-` trong một số CLI vẫn có nghĩa “stdin” dù đứng sau `--`.

**Đừng sao chép `--` một cách máy móc.** Mỗi công cụ cần được kiểm tra tài liệu/phiên bản: không phải CLI nào cũng hỗ trợ dấu kết thúc options, và vị trí đặt `--` có thể bị ảnh hưởng bởi subcommand hoặc cú pháp riêng. Một số công cụ dùng ký hiệu `-` cho stdin/stdout hoặc dùng chuỗi bắt đầu bằng `@` cho response/config file; `--` không nhất thiết vô hiệu hóa những ngữ nghĩa đó.

## 4. Shell injection và command option injection khác nhau thế nào?

| Thuộc tính | Shell command injection | Command option injection |
| --- | --- | --- |
| Điểm dữ liệu thành cú pháp | Shell interpreter | Bộ parser options/arguments của executable |
| Ví dụ đầu vào | `example.org; echo TEST` | `-n`, `--help` tại vị trí đáng lẽ là dữ liệu |
| Có cần shell trung gian không? | Thường có | **Không** |
| `shell=false` + argv riêng có giải quyết? | Thường ngăn lớp shell injection | **Chưa đủ** nếu argv vẫn mang nghĩa option |
| Cơ chế phòng vệ chính | Không ghép input thành shell source | Chọn flags cố định, kết thúc options nếu hỗ trợ, kiểm tra nghĩa operand |
| Rủi ro còn lại | CLI parser, path, network, quyền | Path, file pseudo-operand, script/DSL bên trong tool, quyền |

Ví dụ Node.js:

```js
import { exec, execFile } from "node:child_process";

// LỖI 1: shell command injection vì nối input thành source shell.
exec("grep " + untrustedPattern + " /srv/data/report.txt", callback);

// LỖI 2: không có shell, nhưng pattern bắt đầu bằng '-' vẫn có thể
// bị CLI diễn giải như option khi không phân cách đúng.
execFile(
  "/usr/bin/grep",
  ["-F", untrustedPattern, "/srv/data/report.txt"],
  callback
);

// THIẾT KẾ PHÙ HỢP: lệnh/flags cố định, có '--', file được authorize.
execFile(
  "/usr/bin/grep",
  ["-F", "--", validatedLiteralPattern, authorizedFile],
  { shell: false, timeout: 3000, maxBuffer: 64 * 1024 },
  callback
);
```

`callback`, `validatedLiteralPattern` và `authorizedFile` được giả định do code gọi cung cấp; ví dụ tập trung vào khác biệt cơ chế chứ chưa phải một endpoint đầy đủ. Khi bắt kết quả của `grep`, cần phân biệt exit code 1 (không match) với exit code báo lỗi; tránh trả nguyên command, path nội bộ hoặc stderr cho client.

## 5. Cách CLI phân tích options

Các công cụ dòng lệnh thường phân biệt:

| Loại argv | Ví dụ khái niệm | Điểm cần kiểm tra |
| --- | --- | --- |
| Short option | `-n` | Có được hiểu là flag do user vô tình tạo không? |
| Nhóm short options | `-abc` | Mỗi ký tự có thể là một flag tùy tool |
| Long option | `--output` | Có thể thay đích output hoặc hành vi |
| Long option kèm value | `--output=report.txt` | Cả option lẫn giá trị nằm trong một argv element |
| Option có value là argument tiếp theo | `--output` rồi `report.txt` | Một đối số không được kiểm soát có thể trở thành option value |
| End-of-options | `--` | Chỉ có nghĩa này nếu công cụ/subcommand hỗ trợ |
| Pseudo-operand | `-` | Nhiều công cụ coi là stdin/stdout, không phải filename |
| Response/config file | `@file` hay cú pháp tương tự | Một argument có thể yêu cầu công cụ đọc cấu hình |
| Subcommand | `tool export` / `tool delete` | Subcommand thường là một phần của cấu trúc chương trình |
| Biểu thức/DSL | Regex, template, truy vấn, option expression | Đối số vẫn có thể được phân tích bằng ngôn ngữ khác |

**Không tồn tại một chuẩn thống nhất cho mọi CLI.** Nhiều công cụ theo quy ước POSIX hoặc GNU `getopt`, nhưng công cụ khác có parser tự viết, đảo thứ tự options, chấp nhận option sau operand hoặc có nhiều cấp parser. Khi dùng `git` chẳng hạn, `git` và subcommand được chọn có thể có những tập options khác nhau; ranh giới end-of-options cần đặt đúng parser và đối tượng được dùng.

### Ví dụ option parsing và lập luận phòng vệ

Giả sử chương trình có cú pháp `tool [FLAGS] INPUT`. Ứng dụng muốn người dùng chỉ chọn `INPUT`, nhưng gọi:

```text
tool --mode=read <untrusted-input>
```

Nếu `<untrusted-input>` bằng `--mode=write` và chương trình vẫn chấp nhận options ở vị trí đó, tác vụ có thể đổi từ đọc sang ghi. Dù `--mode=write` được gửi nguyên vẹn như một argv element, **nó không còn mang vai trò dữ liệu**.

Cách phòng ngừa không phải kiểm tra xem chuỗi có dấu chấm phẩy hay không. Cần điều khiển **cấu trúc invocation**, chỉ cho những flags được ứng dụng định nghĩa, rồi đặt operand ở vùng mà parser không diễn giải thành option. Nếu tool không có cách phân biệt an toàn, cân nhắc dùng thư viện/API khác hoặc giới hạn nghiêm ngặt miền giá trị hợp lệ.

## 6. Thứ tự ưu tiên phòng vệ: đừng biến nghiệp vụ thành “CLI tùy ý”

Giả sử một ứng dụng cho người dùng lựa chọn thao tác nén file, đọc metadata, tìm kiếm hoặc xuất báo cáo. API tốt nên nhận **ý định nghiệp vụ** và tham số có kiểu, không nhận `commandLine` hoặc một mảng argv tùy ý rồi chuyển thẳng cho hệ điều hành:

```json
{
  "task": "find_text",
  "fileId": "af0c5e59-9244-40ea-9b9a-e7fb420a631d",
  "pattern": "-n",
  "caseSensitive": false
}
```

Backend kiểm tra `task`, quyền trên `fileId`, độ dài `pattern` và loại tìm kiếm. Nó **tự chọn** công cụ, option và file path; `caseSensitive=false` chỉ ánh xạ sang một flag đã được duyệt. Người dùng không có khả năng đặt `--output` hay một flag khác nếu không được đưa vào contract.

Ưu tiên theo thứ tự:

1. **API thư viện được thiết kế cho tác vụ**: thao tác file, tìm chuỗi literal, tính hash, gọi HTTP, xử lý ảnh, nén file bằng API có cấu trúc thường tránh hẳn bộ parser dòng lệnh.
2. **Executable và subcommand cố định**: ứng dụng chọn đúng chương trình/hành động và không cho client gửi executable hoặc command fragment.
3. **Option allowlist theo enum**: mỗi lựa chọn nghiệp vụ ánh xạ đến một số flag do lập trình viên sở hữu.
4. **Ranh giới options/operands**: dùng `--` hoặc cú pháp tách tương đương **đã được kiểm tra** cho chương trình và subcommand cụ thể.
5. **Đối số dữ liệu được validate**: kiểu, kích thước, nội dung, đường dẫn, ownership và ngữ nghĩa riêng của chương trình.
6. **Least privilege và giới hạn tài nguyên**: không cấp quyền rộng cho worker; giới hạn filesystem, network, secret, thời gian, output và số process.

Hãy hiểu cho rõ: **allowlist input không thay thế ranh giới argv/options**; ngược lại, `--` cũng không thay thế authorization hoặc validate dữ liệu. Phòng vệ tốt kết hợp các lớp mà chức năng thực sự cần.

## 7. Allowlist: chuyển yêu cầu nghiệp vụ thành flags do code kiểm soát

Ví dụ một tác vụ tìm kiếm văn bản cho người dùng chọn **có phân biệt hoa/thường** và **số dòng trả về tối đa**. Không nhận raw flag `-i`, `--regexp` hoặc `--file` từ người dùng. Backend dùng boolean và số nguyên có miền giá trị:

```ts
import { z } from "zod";

const SearchRequest = z.object({
  fileId: z.string().uuid(),
  pattern: z.string().min(1).max(200),
  ignoreCase: z.boolean(),
}).strict();

function buildGrepArgs(
  req: z.infer<typeof SearchRequest>,
  authorizedAbsolutePath: string
): string[] {
  const flags = ["-F"]; // Literal search: không parse pattern như regex.
  if (req.ignoreCase) {
    flags.push("-i"); // Chỉ có thể chọn một option do code quy định.
  }
  return [...flags, "--", req.pattern, authorizedAbsolutePath];
}
```

**Phân tích từng nguồn dữ liệu:**

- `ignoreCase` là một boolean; nó không trở thành chuỗi tùy ý trong argv mà chỉ bật/tắt `-i`.
- `pattern` là dữ liệu có thể chứa `-n`, dấu cách, ký tự shell, ký tự regex. Kết hợp `-F` và `--` giữ mục đích **tìm chuỗi literal** trong một operand.
- `authorizedAbsolutePath` phải được backend tra cứu từ `fileId` sau kiểm tra quyền, không lấy từ trường `path` trong request.
- `SearchRequest.strict()` từ chối trường lạ để contract không âm thầm mở ra `flags` hay `outputPath` do client tự khai báo.
- `-F`/`-i`/`--` và thứ tự các phần tử là **cấu trúc cố định từ source code**. Nếu đổi sang công cụ khác, cần review lại toàn bộ các giả định.

Lưu ý dữ liệu tìm kiếm dù được truyền literal vẫn có thể gây **chi phí xử lý cao** nếu file quá lớn; phải có giới hạn kích thước file, thời gian, số request và output. `grep` thường duyệt input tuyến tính cho literal matching, nhưng workload, encoding và filesystem vẫn ảnh hưởng hiệu năng.

### Khi enum hành động khác nhau có quyền khác nhau

Giả sử sản phẩm cho người dùng lựa chọn `preview`, `export` hoặc `delete`. Đừng gom tất cả vào hàm generic gọi CLI và kiểm tra mỗi action là “enum hợp lệ” rồi kết luận an toàn. `delete` có tác dụng khác `preview`; cần kiểm tra authorization **từng action và từng tài nguyên**. Tách executor và credential theo chức năng nếu mức đặc quyền khác nhau.

```ts
type JobAction = "preview" | "export";

function optionsForAction(action: JobAction): string[] {
  switch (action) {
    case "preview":
      return ["--mode", "preview"];
    case "export":
      return ["--mode", "export"];
  }
}
```

Đoạn này chỉ minh họa mapping từ enum sang flag literal, không có ý nói mọi tool đều hỗ trợ `--mode`. Với công cụ thật, cú pháp phải được đối chiếu tài liệu/phiên bản và test theo nhánh được bật.

## 8. Truyền arguments riêng trong Node.js, Python và Java

### 8.1. Node.js: không nhận raw command hoặc raw args từ request

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

async function containsLiteral(
  validatedPattern: string,
  authorizedAbsolutePath: string
): Promise<boolean> {
  try {
    await execFileAsync(
      "/usr/bin/grep",
      ["-F", "-q", "--", validatedPattern, authorizedAbsolutePath],
      {
        shell: false,
        timeout: 3000,
        maxBuffer: 64 * 1024,
        encoding: "utf8",
      }
    );
    return true;
  } catch (error) {
    // grep: 0 = có match, 1 = không match, giá trị khác = lỗi.
    // Không ghi toàn bộ error.command/stdout/stderr ra response/log công khai.
    const code = (error as { code?: number }).code;
    if (code === 1) return false;
    throw new Error("SEARCH_TOOL_FAILED");
  }
}
```

Ở đây `-q` do code chọn để chỉ quan tâm có match và không in dòng kết quả; mục đích giúp giảm rủi ro buffer output. Khi abort/timeout, cần xác định process và các subprocess của nó có thực sự bị dừng hay không; API này phù hợp minh họa một executable đơn giản, không phải cơ chế quản lý job phức tạp. `maxBuffer` không phải sandbox và không kiểm soát bộ nhớ của process con.

`execFile` thường không dùng shell trên Unix-like khi `shell: false`, nhưng các nền tảng/loại executable như script Windows có khác biệt; không mở `shell: true` để “sửa lỗi chạy script”. Nếu công cụ không hỗ trợ `--`, cần thiết kế riêng chứ không giả định mẫu trên áp dụng được.

### 8.2. Python: dùng list argv và kiểm tra exit code

```python
import subprocess
from pathlib import Path

def contains_literal(pattern: str, authorized_file: Path) -> bool:
    # Trước lời gọi: pattern đã giới hạn kích thước; file đã được authorize.
    # Ví dụ áp dụng cho GNU/BSD grep hỗ trợ '--'.
    completed = subprocess.run(
        ["/usr/bin/grep", "-F", "-q", "--", pattern, str(authorized_file)],
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=3,
    )
    if completed.returncode == 0:
        return True
    if completed.returncode == 1:
        return False
    raise RuntimeError("SEARCH_TOOL_FAILED")
```

Đầu vào bắt đầu bằng dấu gạch ngang không còn là option của `grep` khi `--` được hỗ trợ và đứng đúng chỗ. Nhưng chuỗi `-` ở vị trí file vẫn có thể là “đọc stdin”, nên **không dùng raw filename từ người dùng** và nên lấy path tuyệt đối do backend quản lý, đồng thời vô hiệu stdin khi không cần.

### 8.3. Java: ProcessBuilder không tự xác nhận tính an toàn của option

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;

boolean containsLiteral(
    String validatedPattern,
    String authorizedAbsolutePath
) throws IOException, InterruptedException {
    ProcessBuilder builder = new ProcessBuilder(List.of(
        "/usr/bin/grep", "-F", "-q", "--",
        validatedPattern, authorizedAbsolutePath
    ));
    builder.redirectInput(ProcessBuilder.Redirect.PIPE);
    builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
    builder.redirectError(ProcessBuilder.Redirect.DISCARD);

    Process process = builder.start();
    try {
        process.getOutputStream().close(); // Đóng stdin, tránh chờ input.
        if (!process.waitFor(3, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IOException("PROCESS_TIMEOUT");
        }
        int exit = process.exitValue();
        if (exit == 0) return true;
        if (exit == 1) return false;
        throw new IOException("SEARCH_TOOL_FAILED");
    } finally {
        if (process.isAlive()) process.destroyForcibly();
    }
}
```

Ví dụ Java dùng một danh sách argv rõ ràng và bỏ stdout/stderr để không chặn trên pipe. Khi cần đọc output, phải **consume stream đồng thời với process**, giới hạn bytes và xử lý timeout. Với những process phức tạp, cần xem xét cả process tree, việc giải phóng resource, các nhánh exception và platform-specific semantics.

### So sánh nhanh ba ngôn ngữ

| Câu hỏi review | Node.js | Python | Java |
| --- | --- | --- | --- |
| API gọi process trực tiếp | `execFile` / `spawn` | `subprocess.run` với list argv | `ProcessBuilder` |
| Tránh gọi shell | `shell: false` | `shell=False` | Không bọc bằng `sh -c` / `cmd /c` |
| Chọn executable | Literal path do backend sở hữu | Literal path do backend sở hữu | Literal path do backend sở hữu |
| Chặn option injection | `--` khi tool hỗ trợ, allowlist flags | Tương tự | Tương tự |
| Giới hạn thời gian/output | Timeout, maxBuffer hoặc xử lý stream | Timeout, output streaming có hạn mức | `waitFor(timeout)`, giới hạn stream |
| Kiểm tra quyền/file | Service/backend + OS | Service/backend + OS | Service/backend + OS |

**Cảnh báo:** Dùng đúng API process không tự chứng minh endpoint an toàn nếu công cụ con còn hiểu argv như code/query, có quyền quá rộng, hoặc request được phép chỉ định key, file hoặc URL ngoài phạm vi nghiệp vụ.

## 9. Dấu `--` giúp gì, và khi nào không đủ?

Một quy ước phổ biến trong nhiều CLI Unix là dùng `--` để nói với **option parser** rằng những argv element theo sau là **operand**. Nhưng đây không phải ký hiệu có hiệu lực toàn cục do hệ điều hành áp dụng; chính từng chương trình hoặc subcommand phải hỗ trợ.

### Trường hợp `--` phù hợp

Nếu `grep` nhận `grep -F -- PATTERN FILE`, `--` ngăn `PATTERN` bắt đầu bằng `-` bị hiểu như một flag. Phần `PATTERN` vẫn có ý nghĩa riêng theo `grep`, nhưng `-F` khiến nó là mẫu literal thay vì biểu thức chính quy.

Nếu `git` có một lệnh hỗ trợ cú pháp `... -- PATHS`, `--` có thể phân biệt phần tham chiếu revision/option với **phần đường dẫn**. Tuy nhiên quyền truy cập repository và các tên revision do người dùng chọn vẫn cần kiểm tra riêng. Không tự cho một client nhập `gitArgs` để gọi mọi subcommand.

### Những giới hạn quan trọng

1. **Không phải CLI nào cũng hỗ trợ `--`.** Một công cụ có parser tùy biến có thể hiểu ký hiệu đó như filename hoặc option sai.
2. **Một CLI có nhiều parser.** Tùy chọn của chương trình chính, subcommand và các chuỗi biểu thức bên trong có thể có quy tắc khác nhau; đặt `--` tại parser sai sẽ không có tác dụng.
3. **Không vô hiệu hóa mọi pseudo-operand.** Một đối số đơn `-` vẫn có thể nghĩa là stdin/stdout; tên file `@something` có thể kích hoạt cơ chế đọc response file ở một số công cụ.
4. **Không bảo vệ dữ liệu bên trong DSL.** Một đối số đã là operand vẫn có thể được phân tích như regex, cú pháp tìm kiếm, script Lua, template, JSONPath hoặc URL.
5. **Không kiểm tra quyền.** Một đường dẫn hoặc URL được truyền đúng cách có thể nằm ngoài thư mục, tenant hay host được phép.
6. **Không giải quyết tác dụng của option cố định nhưng nguy hiểm.** Nếu developer tự bật một flag quá rộng như chạy hook, thực thi cấu hình hoặc ghi đè file, `--` không thu hồi năng lực đó.

Khi một công cụ không có cú pháp tách option/operand đáng tin cậy, các phương án có thể gồm **API thư viện thay thế**, truyền dữ liệu qua **stdin hoặc file nội bộ được kiểm soát** (nếu tool hỗ trợ), áp dụng **miền giá trị hẹp** cho dữ liệu, hoặc đổi công cụ thực thi. Không tự tạo cơ chế “quote flag” không được parser hỗ trợ.

### Tiền tố `./` và tên file bắt đầu bằng dấu gạch ngang

Với một số CLI Unix, khi **file nằm trong thư mục làm việc đã được kiểm soát**, chuỗi `./-report.txt` có thể được diễn giải như đường dẫn tương đối và không bắt đầu bằng `-`, khác với `-report.txt`. Nhưng đây chỉ là kỹ thuật thay đổi **hình thức đường dẫn**, không phải phép kiểm tra quyền hay phương án tổng quát cho mọi tên file. Path `../...`, symlink, pseudo-file, option parser đặc biệt hoặc file ngoài workspace vẫn phải được xử lý theo chính sách filesystem.

Nên ưu tiên **path tuyệt đối do backend xác định** hoặc file handle/API thư viện thay vì nhận nguyên chuỗi tên file từ request. Sau đó kiểm tra executable có hỗ trợ `--` và vị trí đặt nó thực sự có hiệu lực.

## 10. Mẫu rủi ro theo từng nhóm công cụ

### 10.1. Công cụ tìm kiếm: grep, ripgrep và regular expressions

Với `grep`, một pattern `-n` có thể bị hiểu thành option nếu không phân cách. Kể cả khi chặn option injection, nếu ứng dụng dùng regex mode, dấu `*`, `[]` hoặc những toán tử regex có thể thay đổi ý nghĩa tìm kiếm. Đây là **regex/DSL interpretation**, khác với option injection.

Nếu sản phẩm chỉ hỗ trợ tìm chuỗi literal, hãy chọn cơ chế literal như `grep -F` và tách options bằng `--`. Nếu sản phẩm cung cấp regex như một tính năng, cần đánh giá độ phức tạp biểu thức, input/file size, deadline và các kỹ thuật hạn chế ReDoS phù hợp engine.

### 10.2. Công cụ quản lý mã nguồn: Git

Một backend có thể dùng Git để xem lịch sử file, lấy metadata hoặc xử lý nhánh. Nếu người dùng chỉ được chọn **tên file** nhưng code đưa chuỗi đó vào tập arguments mà Git có thể hiểu là **option, revision, subcommand hoặc cấu hình**, truy vấn có thể hoạt động khác dự định.

Thiết kế cần:

- Chọn **subcommand và các flags cố định**, không để client truyền `git subcommand` hoặc `git -c ...` tùy ý.
- Với pathname, dùng vị trí tách option/revision/path đúng cú pháp của subcommand, chẳng hạn `--` nơi được hỗ trợ.
- Nếu cần revision, xác định rõ loại revision/commit được phép và quyền truy cập repository; `--` dùng cho pathname không tự validate revision.
- Dùng repository path do service sở hữu, hạn chế quyền đối với hooks, credential helper, network và filesystem.
- Không chạy nội dung code hoặc script của pull request không tin cậy bằng credential production chỉ vì Git API xử lý thành công.

### 10.3. Công cụ tạo/giải nén archive: tar và các tiện ích tương tự

Một ứng dụng đưa các tên file vào argv của công cụ archive có thể vô tình chuyển **tên file bắt đầu bằng `-`** thành flag. Dữ liệu có thể được lấy từ upload, từ danh sách file, hoặc do shell mở rộng wildcard; ở trường hợp sau, lập trình viên không trực tiếp nối chuỗi user vào lệnh nhưng **kết quả glob có thể chứa tên file do người khác tạo**.

Phòng vệ gồm: không để shell glob tùy ý, tạo file list có kiểm soát, tách options/operands theo cú pháp của tool, giới hạn directory, loại file được xử lý và dung lượng. Khi **giải nén**, còn phải ngăn path traversal, symlink và archive bomb trong **nội dung archive**: `--` ở dòng lệnh không giải quyết các lỗ hổng này.

### 10.4. HTTP client dạng CLI: curl

Một sản phẩm chỉ cho người dùng chọn URL không có nghĩa họ được phép chọn flags `curl`, file cấu hình, proxy hoặc output. Nếu URL được đưa vào vị trí CLI có thể diễn giải như option, một chuỗi đầu vào có thể thay đổi cách request được tạo.

Ngay cả khi `curl` nhận URL như **một operand hợp lệ**, còn nguy cơ **SSRF**: URL trỏ tới host nội bộ, IP metadata, redirect không được kiểm soát hoặc protocol không phục vụ nghiệp vụ. Vì vậy nên dùng HTTP client thư viện có policy về scheme, host, port, DNS/IP, redirect, timeout, response size và egress. Không cho client chuyển một mảng raw options của `curl` cho backend.

### 10.5. Media converter và build tools

Các công cụ xử lý ảnh, video, tài liệu hoặc build thường có những **option chứa biểu thức** (ví dụ filter graph, output template, input format, script path). Dù argv an toàn với shell, việc truyền biểu thức do người dùng gửi có thể làm tool thực hiện thao tác ngoài phạm vi, dùng file/network hoặc xử lý rất tốn tài nguyên.

Cần chọn **mẫu xử lý và flags từ allowlist**, kiểm tra format, resolution, duration, nơi đọc/ghi, số output và giới hạn tài nguyên; không biến các tham số như `filter` hay `postProcessCommand` thành “text tự do” được chạy trong tool nếu chức năng không đòi hỏi thực thi code.

## 11. Parser nhiều tầng: option hợp lệ vẫn có thể mở một ngôn ngữ khác

Giả sử ứng dụng gọi một tool với flag **`--expression`** do code cố định và cho phép người dùng nhập giá trị của flag. Parser CLI không bị đổi cấu trúc, nhưng chương trình đích có thể xem giá trị đó là **một ngôn ngữ biểu thức** rồi thực thi theo ý nghĩa khác mong đợi.

```text
Backend chọn fixed option: --expression
  + input bên ngoài đi vào VALUE của option
    → CLI parser giữ đúng ranh giới option/value
    → expression parser đọc giá trị như cú pháp của DSL
    → Có thể phát sinh injection ở tầng expression parser
```

Đây là lý do không thể nói “truyền đúng argv rồi thì an toàn”. Mỗi **interpreter kế tiếp** cần chính sách riêng:

| Đối số được truyền vào tool | Có thể bị diễn giải như | Phòng vệ theo ngữ cảnh |
| --- | --- | --- |
| Text search | Regex | Literal mode hoặc regex policy/timeout |
| Filter expression | Query DSL | Parameter API / query builder / allowlist cấu trúc |
| Template | Template source | Template cố định, escape dữ liệu, sandbox nếu bắt buộc |
| Source/script | Shell/Lua/Python code | Không cho input trở thành code; API có cấu trúc |
| URL | Scheme/host/path/redirect | URL parser, SSRF policy, egress |
| Filename | Path, glob, pseudo-file | Resolve và authorize filesystem, kiểm tra option parser |
| Output format | Template/phần mở rộng do tool hiểu | Format enum, output path server-controlled |

Ngay cả một file từng được ghi an toàn xuống database vẫn có thể trở thành **second-order option injection** khi worker đọc lại tên file/nhánh rồi đặt nó vào argv mà không kiểm tra. Tính “đã lưu trong DB” không thay đổi độ tin cậy của dữ liệu khi đến một parser mới.

## 12. CWD, PATH, environment và file system cũng là một phần của quyết định

**Command option injection thường giao nhau với path traversal, executable hijack và privilege abuse**, dù các lỗi này không đồng nghĩa. Khi ứng dụng khởi chạy CLI, cần xét toàn bộ ngữ cảnh process:

| Bề mặt | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| Executable path | Process tìm nhầm chương trình theo `PATH` | Chỉ định executable tuyệt đối và bảo vệ binary |
| Working directory | Đường dẫn tương đối trỏ ra nơi khác | `cwd` cố định, workspace riêng và authorize path |
| Environment | Tool tự đọc proxy, plugin, config, credential hoặc biến điều khiển hành vi | Environment tối thiểu từ cấu hình đáng tin |
| File path | `../`, symlink, hardlink hoặc file ngoài tenant | Chỉ dùng file ID nội bộ, kiểm tra root/ownership; cân nhắc cách mở file tránh race |
| Filename đặc biệt | `-`, `@file`, stdin, response file | Kiểm tra parser cụ thể, không chỉ tiền tố `-` |
| Output path | Ghi đè file hoặc xuất dữ liệu ra đích tùy ý | Output directory riêng, tên do server chọn, quyền ít nhất |
| Network | URL/proxy/remote destination ngoài chính sách | Egress, allowlist, SSRF validation |
| Process privilege | Credential/mount/capability quá rộng | Tài khoản ít quyền, sandbox và giới hạn tài nguyên |

Đừng chỉ gọi `Path.resolve()` rồi cho rằng mọi đường dẫn đã an toàn tuyệt đối. Nếu một kẻ tấn công có thể thay symlink giữa thời điểm kiểm tra và thời điểm tool mở file, có thể xảy ra **TOCTOU race**. Với tác vụ nhạy cảm, thiết kế cần hạn chế quyền ghi vào cây thư mục, dùng file descriptor/API mở file an toàn khi được hỗ trợ và/hoặc chạy tool trong sandbox chỉ nhìn thấy các file được phép.

Đối với file được tạo từ upload, nên gán **ID do server cấp**, lưu tên gốc chỉ như metadata, đặt file trong vùng staging và hạn chế CLI chỉ có quyền trên vùng đó. Người dùng không nên cung cấp đường dẫn tùy ý trên máy chủ hay flags lựa chọn nơi ghi.

## 13. Least privilege: giới hạn thiệt hại nếu option injection vẫn xảy ra

Một process dù không dùng shell vẫn có quyền truy cập file, kết nối mạng, đọc environment và tạo tiến trình con trong phạm vi được cấp. Nếu một option không mong muốn thay đổi hành vi công cụ, **giới hạn quyền thực tế** có thể ngăn hoặc giảm tác động.

### Phân quyền theo tác vụ

| Thành phần | Quyền hợp lý | Quyền tránh cấp rộng |
| --- | --- | --- |
| Worker tìm kiếm nội dung file | Chỉ đọc những file đã chọn trong vùng staging | Đọc toàn filesystem, secret, thư mục tenant khác |
| Worker xuất báo cáo | Đọc dữ liệu báo cáo được duyệt, ghi một vùng output | Ghi đè config, secret, file hệ thống |
| Worker xử lý ảnh | Chỉ đọc file đầu vào và ghi output sandbox | Root, quyền mount host, mọi bucket cloud |
| Service chạy công cụ Git | Chỉ đọc repository được ủy quyền và các refs cần thiết | Credential cho phép push/xóa repo tùy ý |
| HTTP downloader | Network tới những host/protocol được phép | Kết nối toàn mạng nội bộ, metadata endpoint |
| Pipeline xử lý nội dung bên ngoài | Chạy trên runtime/credential bị giới hạn | Token production, quyền phát hành, truy cập secret không cần |

**Lớp bảo vệ nên phối hợp:**

- Chạy CLI bằng tài khoản riêng, không root/administrator; không tự retry bằng `sudo` hoặc credential quản trị khi permission denied.
- Mount filesystem theo nguyên tắc chỉ đọc nơi có thể; chỉ ghi vào workspace/output riêng; không mount secret hoặc Docker socket nếu tác vụ không cần.
- Giới hạn network egress, thời gian thực thi, CPU, memory, disk, số process, kích thước input/output.
- Giới hạn quyền cloud/DB/storage của worker. Nếu chương trình có thể đọc token được inject vào process, phải coi token đó là tài nguyên có nguy cơ bị lộ khi process bị khai thác.
- Tách runtime cho xử lý file bên ngoài với tác vụ quản trị/deploy có đặc quyền cao.

Least privilege không chứng minh *không có option injection*. Một tài khoản chỉ có quyền đọc file báo cáo vẫn có thể bị lạm dụng để đọc dữ liệu thuộc tenant khác nếu backend không thực thi authorization theo từng tài nguyên. **Quyền của process và quyền nghiệp vụ của người gọi là hai lớp riêng.**

## 14. Kiểm thử: phải quan sát hành vi, không chỉ kiểm tra chuỗi input

Một phép thử `; echo TEST` không chạy được khi `shell=false` chỉ chứng minh **một đường shell parser** đã được tránh. Nó chưa kiểm tra dữ liệu bắt đầu bằng `-`, option nhận value, pathname đặc biệt hoặc DSL nằm trong argument. Bộ test nên có ba tầng:

1. **Unit test xây argv**: executable và những flags được tạo từ source code; input chỉ đi vào vị trí dữ liệu; không tự tách/ghép thêm argument.
2. **Integration test với CLI thật trong môi trường cô lập**: xác minh `--`, version của tool, exit code và các hành vi đặc biệt như `-` hoặc response file.
3. **Authorization và sandbox test**: xác minh không thể đọc/ghi file ngoài phạm vi, truy cập network bị chặn hoặc bật hành động trái quyền dù dữ liệu có hình thức hợp lệ.

### Ma trận test tối thiểu

| Input / tình huống | Điều cần xác minh | Kết quả mong đợi |
| --- | --- | --- |
| Pattern `hello` | Đường bình thường | Tìm literal thành công, không có option lạ |
| Pattern `-n` | Short option injection | Được dùng như pattern, không bật in số dòng |
| Pattern `--help` | Long option injection | Không chuyển sang chế độ help |
| Pattern `--output=result.txt` | Option kèm value | Không tạo file output ngoài ý định |
| Pattern chứa dấu cách/nháy | Phân tách argv | Vẫn là **một** đối số dữ liệu |
| Pattern chứa `;`, `|` hoặc `$(...)` | Shell injection | Không chạy thêm command |
| Pattern có `*`, `[]` | DSL/regex semantics | Tìm literal nếu contract yêu cầu literal |
| Pattern rỗng | Validation | Bị reject nếu contract không hỗ trợ chuỗi rỗng |
| Pattern vượt độ dài | Quota | Reject trước khi khởi chạy process |
| Filename `-file.txt` | Filename thành flag | Không bị hiểu thành option |
| Filename `-` | Pseudo-operand stdin | Không được nhận như file người dùng tùy ý |
| Filename chứa `../` | Path traversal | Không thoát vùng được cấp quyền |
| Filename được đổi thành symlink | Race/authorization | Không đọc file ngoài sandbox |
| Action/flag ngoài enum | Business contract | Reject, không thêm argv tự do |
| User A yêu cầu file của B | Object authorization | Từ chối trước khi tạo process |
| Tool timeout, output quá lớn | Resource exhaustion | Kết thúc an toàn, không giữ job vô hạn |
| Tool báo lỗi/exit khác 0 | Error handling | Không coi là thành công, không trả raw stderr |
| Dữ liệu được lưu từ queue/DB | Second-order option injection | Vẫn kiểm tra tại nơi tạo argv |
| Tool không hỗ trợ `--` | Giả định sai về tool | Test phát hiện, đổi thiết kế thay vì bỏ delimiter |
| Tool có DSL khác | Parser tầng sau | Biểu thức chỉ được xử lý theo contract |

### Unit test cho cấu trúc argv

Đoạn sau minh họa việc test **cấu trúc invocation**, không thực thi công cụ nào:

```ts
import assert from "node:assert/strict";

type Invocation = {
  executable: string;
  args: string[];
};

function buildLiteralSearchInvocation(
  untrustedPattern: string,
  authorizedFile: string
): Invocation {
  if (untrustedPattern.length < 1 || untrustedPattern.length > 200) {
    throw new Error("INVALID_PATTERN");
  }
  return {
    executable: "/usr/bin/grep",
    args: ["-F", "-q", "--", untrustedPattern, authorizedFile],
  };
}

const pattern = "--help";
const invocation = buildLiteralSearchInvocation(
  pattern,
  "/srv/app/tenant-a/sample.txt"
);

assert.equal(invocation.executable, "/usr/bin/grep");
assert.deepEqual(invocation.args, [
  "-F",
  "-q",
  "--",
  "--help",
  "/srv/app/tenant-a/sample.txt",
]);
assert.equal(invocation.args.length, 5);
```

Test trên chứng minh code **không chèn raw option khác** vào argv và **không làm vỡ đối số `--help` thành nhiều phần**. Nó chưa chứng minh `authorizedFile` thực sự thuộc người gọi, process runner dùng đúng invocation, tool hiểu `--` theo kỳ vọng hoặc có sandbox. Cần test tương ứng tại service và OS.

### Tập kiểm thử tiêu cực phải bắt trước side effect

Khi request có flag ngoài contract hoặc file không được phép, chỉ kiểm tra HTTP trả `400`/`403` **chưa đủ** nếu handler đã gọi CLI trước khi báo lỗi. Test nên xác nhận process runner **không được gọi**, không sinh output, không tạo/xóa file và không gửi request ngoài phạm vi. Với workflow async, kiểm tra cả queue job và worker phía sau.

Những tên file hoặc nhãn được ghi từ request ở lần chạy trước phải được thử lại ở **đường sử dụng về sau**. Việc đã lưu chuỗi bằng prepared SQL không bảo đảm worker xử lý nó an toàn khi tạo argv: đó là một dạng *second-order argument injection*.

## 15. Error handling, logging và giám sát không tạo điểm rò rỉ mới

Các công cụ dòng lệnh dùng exit code/stderr theo ý nghĩa riêng; cần biết contract của executable trước khi phân loại lỗi. Với `grep`, exit code 0 biểu thị có match, 1 thường biểu thị không match và các giá trị khác biểu thị lỗi. Một tool khác có thể quy định exit code hoàn toàn khác; không ánh xạ toàn bộ khác 0 thành “không có dữ liệu”.

| Tình huống | Hành vi phù hợp |
| --- | --- |
| Dữ liệu sai kiểu, vượt giới hạn hoặc option ngoài allowlist | Từ chối trước khi spawn |
| Không có quyền đối tượng hoặc file | Từ chối theo policy; không lộ path nhạy cảm |
| CLI không tồn tại / sai phiên bản | Lỗi cấu hình/dependency, không fallback sang chạy shell tùy ý |
| CLI từ chối `--` hoặc không nhận option đã định | Lỗi integration/config; sửa invocation theo tài liệu tool |
| CLI timeout hoặc bị kill | Lỗi có kiểm soát, dọn tiến trình/tài nguyên |
| Output/stderr vượt giới hạn | Dừng/giới hạn theo chính sách, tránh cạn bộ nhớ |
| Permission denied | Không retry bằng quyền cao hơn |
| Network egress bị chặn | Không lách qua proxy hay URL không được duyệt |

**Không đưa raw command, args có token, environment, file path, stdout hoặc stderr nhạy cảm vào response công khai.** Một số CLI tự echo input vào error message; nếu giá trị chứa newline, nó còn có thể gây **log injection** khi ghi nguyên văn. Tùy hệ thống, log nên có operation ID, tên tác vụ chuẩn hóa, correlation ID, exit status, runtime, lý do validation bị reject và cấu hình tool version **không chứa secret**.

Monitoring hữu ích gồm: tỷ lệ input bị từ chối, công cụ timeout, permission denied, output quá lớn, số lần option không được hỗ trợ, hành động trái quyền, và resource consumption bất thường. Đây là tín hiệu điều tra; không mặc định mọi lỗi CLI đều là nỗ lực tấn công.

## 16. Checklist code review cho command option injection

1. Có chỗ nào nhận giá trị từ HTTP, webhook, queue, database, file, tên branch hoặc AI rồi truyền cho executable không?
2. Đã ưu tiên thư viện/API có cấu trúc thay cho CLI nếu phù hợp chưa?
3. Executable, subcommand và flags có được **ứng dụng** chọn từ tập cố định/allowlist không?
4. Có chuỗi `command`, `argv`, `flags` hoặc `options` nào được client gửi nguyên và chuyển thẳng cho process không?
5. CLI có được gọi qua argv riêng, tránh `shell=true`/`sh -c`/`cmd /c` và các nguồn shell injection không?
6. Đối số dữ liệu có thể bắt đầu bằng `-` hoặc `--` không? Parser của **đúng tool và subcommand** có hiểu đó là option không?
7. `--` có thực sự được công cụ hỗ trợ, đặt đúng vị trí và được xác nhận bằng integration test không?
8. Có pseudo-operand như `-`, response file `@file` hoặc option nhận giá trị ở argument kế tiếp cần xử lý riêng không?
9. Regex, template, expression, URL hoặc sublanguage được đưa vào tool có ranh giới và kiểm soát theo ngữ cảnh không?
10. Filename/path có được xác định từ tài nguyên được backend cấp phép, tránh `../`, symlink và kiểm tra ownership đúng thời điểm không?
11. `cwd`, `PATH`, executable path, env, plugin/config và secret có được kiểm soát để tránh hijack không?
12. Quyền của process có giới hạn filesystem/network/cloud, không dùng root hoặc credential quản trị khi không cần không?
13. Có deadline, quota CPU/memory/process, số bytes output, giới hạn input và phương án cleanup không?
14. Lỗi thực thi có tránh fallback sang shell/quyền cao, tránh log/stderr nhạy cảm không?
15. Test có chứng minh input `-n`, `--help`, `--output=...` **không đổi cấu trúc thao tác**, và request trái quyền không tạo side effect không?

## 17. Tình huống tự đánh giá

### Tình huống A — `shell=false` là đủ?

Ứng dụng gọi `subprocess.run(["grep", userPattern, filePath], shell=False)`. Người dùng được chọn chuỗi tìm kiếm tùy ý.

**Phân tích:** Đây là cách truyền đối số riêng, thường tránh shell command injection. Nhưng `userPattern` bắt đầu bằng `-` có thể bị `grep` diễn giải là option. Cần mode literal nếu nghiệp vụ yêu cầu, ranh giới `--` theo phiên bản tool và file path đã kiểm tra quyền.

### Tình huống B — Đã có `--` thì có thể nhận mọi file path?

Worker gọi `grep -F -- PATTERN FILE`, trong đó `FILE` là một đường dẫn do request cung cấp.

**Phân tích:** `--` không làm đường dẫn trở nên được cấp quyền. Người dùng có thể chọn file nhạy cảm ngoài workspace, hoặc chương trình có quy tắc đặc biệt với tên file `-`. File phải được tra từ ID đã được kiểm tra quyền, và process phải chạy với filesystem permissions thấp nhất.

### Tình huống C — Giá trị của option có thể là script

Backend cố định executable và flag `--expression` nhưng truyền một biểu thức được người dùng nhập tự do cho chương trình có expression language.

**Phân tích:** Không có option injection ở cấp parser nếu option và vị trí value được cố định, nhưng có thể có **expression injection** ở parser tiếp theo. Cần API expression có cấu trúc, allowlist syntax/parameters hoặc sandbox và quota, tùy nhu cầu nghiệp vụ.

### Tình huống D — Tên file upload được lưu bằng SQL parameter

Tên file ban đầu do người dùng gửi được lưu an toàn trong database. Worker về sau dùng chuỗi này như một argv element cho công cụ archive.

**Phân tích:** Việc lưu SQL an toàn không bảo vệ ngữ nghĩa của argv về sau. Nếu tên file bắt đầu bằng `-` và tool xử lý như flag, có **second-order option injection**. Nên dùng filename/path nội bộ do server tạo, không để metadata nhập vào control syntax.

### Tình huống E — Một AI agent đề nghị chạy lệnh

Agent đọc email rồi xuất JSON `{"command":"...", "args":[...]}`; backend định chạy nguyên command và args đó.

**Phân tích:** Email có thể chứa **prompt injection** làm agent đề xuất command ngoài mục tiêu. Backend không nên trao công cụ thực thi lệnh tùy ý cho agent; hãy expose những thao tác nghiệp vụ có schema, enum, authorization và các fixed-argv template. Hành động nhạy cảm cần xác nhận/phê duyệt độc lập khi thích hợp.

## 18. Tổng kết

Command option injection xuất hiện khi **đối số lẽ ra là dữ liệu lại được CLI hiểu như một tùy chọn điều khiển hành vi**. Nó có thể tồn tại **ngay cả khi ứng dụng không gọi shell** và truyền argv riêng cho hệ điều hành.

Một thiết kế phòng vệ bền vững có các đặc điểm:

- Chức năng nhận **business input có schema**, không nhận raw command/flags.
- Executable, subcommand và options được chọn từ **cấu trúc đáng tin do ứng dụng sở hữu**.
- Dữ liệu được đặt ở **vị trí operand an toàn**; dùng `--` khi công cụ hỗ trợ và xử lý riêng pseudo-operand/DSL.
- File path, URL, tài nguyên và tenant được **authorize** theo principal, không dựa vào chuỗi có hình thức hợp lệ.
- Runtime được giới hạn bằng least privilege, sandbox, network policy, quota và timeout.
- Test xác nhận **hành vi thực tế** của CLI và không có side effect trái phép, kể cả với dữ liệu được lưu từ trước.

**Ghi nhớ:** `shell=false` giúp tránh một lớp shell injection, nhưng **không biến mọi argv element thành dữ liệu vô hại**. Hãy phân biệt ranh giới của shell, option parser và các ngôn ngữ con của công cụ; phòng vệ phải đặt đúng tại nơi dữ liệu có thể được diễn giải như quyền điều khiển.
