# Command API tách argument: phòng chống OS command injection

## 1. Vì sao phải tách executable, argument và shell?

Khi ứng dụng gọi một chương trình của hệ điều hành để tìm kiếm văn bản, xử lý ảnh, chuyển đổi tài liệu, nén tệp hoặc tương tác với công cụ quản trị, dữ liệu từ HTTP request, cookie, file tải lên hay API đối tác có thể đi vào lời gọi chương trình. Nếu ứng dụng **ghép dữ liệu không tin cậy thành một chuỗi lệnh shell**, ký tự do người dùng cung cấp có thể được shell diễn giải thành cú pháp thực thi.

**Command API tách argument** là nhóm API cho phép lập trình viên chỉ rõ chương trình cần chạy (*executable*) và danh sách đối số (*argument vector*, thường gọi là `argv`). Với API gọi trực tiếp chương trình, dữ liệu trong mỗi phần tử argument được truyền thành một đối số theo cơ chế của hệ điều hành/runtime, thay vì được shell phân tích như một chuỗi lệnh tổng hợp.

Đây là một lớp phòng vệ trọng tâm của mô-đun **Injection Prevention** khi xử lý **OS command injection**. Nó tương tự nguyên tắc tách **cấu trúc và giá trị** trong prepared statement SQL, nhưng các thư viện và quy tắc của chương trình dòng lệnh có những khác biệt cần hiểu.

Sau bài học, người đọc có thể:

- Phân biệt **shell command string** và **executable + arguments**; nhận diện các API vô tình gọi shell.
- Áp dụng `execFile`/`spawn` của Node.js, `subprocess.run([...], shell=False)` của Python và các API tương tự theo cách an toàn.
- Phát hiện **argument/option injection** ngay cả khi đã loại bỏ shell.
- Giới hạn executable, đường dẫn, quyền hệ điều hành, môi trường, thời gian chạy và lượng dữ liệu vào/ra.
- Thiết kế kiểm thử để xác nhận input đặc biệt vẫn là dữ liệu và không làm thay đổi thao tác được phép.

## 2. Phân biệt chuỗi shell và argument vector

Hai lời gọi sau có kiến trúc khác nhau:

```text
Không an toàn khi có input không tin cậy:

    application
        └─ shell -c "grep -n <input> /srv/app/catalog.txt"
                        ↑
               shell phân tích cú pháp

Thiết kế ưu tiên:

    application
        └─ execFile("/usr/bin/grep",
                    ["-F", "-n", "-e", <input>, "--", "/srv/app/catalog.txt"])
                                  ↑
                      input là một phần tử argv
```

Shell có thể hiểu các toán tử như `;`, `&&`, `||`, `|`, `>`, `<`, phép thay thế lệnh `$(...)` hoặc các quy tắc biến môi trường/quote tùy hệ điều hành và shell. Nếu một chuỗi đầu vào được ghép vào câu lệnh, các ký tự đó có thể thay đổi số lệnh được chạy, pipeline hoặc file đích.

Khi API gọi trực tiếp một executable mà **không khởi tạo shell**, các dấu như `;` hoặc `|` trong một phần tử `argv` thường chỉ là ký tự dữ liệu đối với bước phân tích của shell. Tuy nhiên, chương trình được gọi có thể tự diễn giải đối số như **option, biểu thức tìm kiếm, template, URL, đường dẫn hoặc script**. Vì vậy, việc tách argument giải quyết một ranh giới cú pháp quan trọng nhưng **không chứng minh mọi input đều an toàn đối với chương trình đích**.

| Đặc điểm | Ghép chuỗi cho shell | Chạy chương trình với argv |
| --- | --- | --- |
| Đối tượng nhận đầu tiên | Shell/command interpreter | Chương trình đã chọn trực tiếp (thông qua API runtime/OS) |
| Ký tự điều khiển shell | Có thể thay đổi cách chạy lệnh | Không được shell phân tích nếu thực sự không gọi shell |
| Phân tách dấu cách | Shell quyết định tách token theo cú pháp | Mỗi phần tử mảng được truyền như một argument |
| Option dạng `-x` hoặc `--output` | Vẫn có thể bị chương trình đích diễn giải | **Vẫn** có thể bị chương trình đích diễn giải |
| Input có cấu trúc chuyên biệt | Có thể ảnh hưởng cả shell và công cụ | Vẫn cần kiểm tra theo ngữ nghĩa công cụ |
| Lựa chọn khuyến nghị | Tránh khi có dữ liệu không tin cậy | Ưu tiên, kèm validation và giới hạn quyền/tài nguyên |

### Ví dụ rủi ro khi ghép chuỗi

```ts
import { exec } from "node:child_process";

// KHÔNG AN TOÀN: rawTerm đến từ request.
// Đoạn này chỉ nhằm minh họa mẫu lỗi.
function unsafeSearch(rawTerm: string) {
  exec("grep -n -F " + rawTerm + " /srv/app/catalog.txt", (error, stdout) => {
    // ...
  });
}
```

Với cách ghép này, một chuỗi do client cung cấp có thể chứa dấu cách, phép điều khiển shell hoặc cú pháp thay thế lệnh. Dù dùng `grep -F`, tùy chọn `-F` chỉ yêu cầu `grep` tìm chuỗi cố định; nó **không** vô hiệu hóa việc shell phân tích câu lệnh trước đó.

## 3. Các API phổ biến và điểm cần kiểm tra

| Nền tảng | API ưu tiên cho lệnh + argument | API/cách dùng cần tránh hoặc đánh giá kỹ |
| --- | --- | --- |
| Node.js | `child_process.execFile(file, args, options)` hoặc `spawn(file, args, { shell: false })` | `exec(commandString)`; `spawn(..., { shell: true })`; gọi `sh -c`/`cmd /c` với input |
| Python | `subprocess.run([program, arg1, ...], shell=False)`; `Popen([...], shell=False)` | `os.system()`, `subprocess.run(commandString, shell=True)` |
| Java | `new ProcessBuilder(program, arg1, ...).start()` | Gọi `sh -c`/`cmd /c`; phụ thuộc vào xử lý command string không rõ ràng |
| Go | `exec.Command(program, arg1, ...).Run()` | `exec.Command("sh", "-c", commandFromUser)` hoặc gọi command interpreter tương tự |
| .NET | `ProcessStartInfo` với `UseShellExecute = false` và `ArgumentList` khi môi trường hỗ trợ | Nối một chuỗi `Arguments` thủ công, nhất là khi lệnh chạy qua shell/batch interpreter |

**Lưu ý:** các API có hành vi phụ thuộc hệ điều hành, phiên bản runtime và cách chương trình đích phân tích command line. Trên Windows, tiến trình thường nhận một command-line string do runtime xây dựng từ các argument và chương trình đích tự parse; một số chương trình không dùng quy tắc parsing thông thường. Tệp `.bat`/`.cmd` thực thi qua command interpreter có nguy cơ parsing riêng. Ưu tiên binary/executable được tin cậy hoặc API thư viện chuyên dụng thay vì cho input đi qua `cmd.exe` hay PowerShell.

Đặc biệt, viết `spawn("sh", ["-c", userInput], { shell: false })` **vẫn không an toàn**: executable được gọi ở đây chính là shell. Đặt `shell: false` không biến nội dung dành cho `-c` thành dữ liệu.

## 4. Quy trình thiết kế command API an toàn

### Bước 1 — Cân nhắc bỏ lời gọi lệnh hệ điều hành

Nếu thư viện chuẩn đã hỗ trợ chức năng, ưu tiên gọi API trực tiếp như đọc/ghi file, nén dữ liệu, xử lý ảnh, gọi HTTP hoặc tính hash. Việc bỏ subprocess có thể giảm rủi ro về quyền, tính tương thích, môi trường và kiểm soát tài nguyên. Chỉ sử dụng công cụ dòng lệnh khi cần thiết.

### Bước 2 — Cố định chương trình được chạy

Không để client chọn tên chương trình, đường dẫn binary hay câu lệnh tổng quát. Dùng executable do ứng dụng chỉ định, ưu tiên đường dẫn tuyệt đối đã triển khai/kiểm soát (ví dụ `/usr/bin/grep` trên môi trường Linux xác định). Nếu sản phẩm hỗ trợ nhiều thao tác, ánh xạ mã thao tác từ allowlist tới chương trình và bộ argument được thiết kế trước.

Tương tự, `cwd`, các biến môi trường, file đầu vào/đầu ra, đường dẫn log và thư mục tạm cần chính sách rõ ràng. Nếu gọi chương trình theo tên ngắn, kiểm soát `PATH` để tránh chạy nhầm executable trong thư mục không đáng tin cậy; việc đặt đường dẫn tuyệt đối giúp giảm một số rủi ro tìm kiếm chương trình.

### Bước 3 — Truyền mỗi giá trị thành một argument riêng

Sử dụng mảng `argv`. Không tự nối argument bằng dấu cách, không thêm quote thủ công với giả định rằng chuỗi cuối cùng sẽ được shell xử lý theo ý muốn. Tách chính xác giữa argument cố định do server định nghĩa với argument chứa dữ liệu từ client.

Nếu cần pipeline, cân nhắc dùng API stream/pipe giữa các subprocess được gọi trực tiếp hoặc thư viện chuyên dụng; không vì muốn sử dụng `|`, `>`, `&&` mà quay về một chuỗi shell chứa dữ liệu không tin cậy.

### Bước 4 — Kiểm soát cú pháp của *chính chương trình đích*

Chương trình có thể diễn giải `-v`, `--recursive`, `--output=...` hoặc argument ở vị trí nhất định như option. Dùng **allowlist** cho lựa chọn dạng enum, kiểm tra kiểu/độ dài/định dạng, và khi công cụ hỗ trợ thì đặt `--` trước tên file/giá trị positional bắt đầu bằng `-`.

Với `grep`, `-e <pattern>` xác định rõ argument tiếp theo là pattern; `-F` chỉ định literal matching; `--` chấm dứt phần option theo quy tắc của công cụ phù hợp. **Không phải mọi CLI đều hỗ trợ `--`**; phải đọc hợp đồng command cụ thể. Không cho phép client cung cấp nguyên cả mảng argument hay thêm option tùy ý.

### Bước 5 — Giảm quyền và giới hạn tài nguyên

Chạy tiến trình với tài khoản có quyền tối thiểu; giới hạn quyền đọc/ghi file và quyền mạng theo nhu cầu, cấu hình `cwd` và `env` có kiểm soát, đóng hoặc quản lý `stdin`, áp dụng timeout, giới hạn output/buffer, đồng thời giới hạn tần suất và số tiến trình song song. Với tác vụ dài, cần chính sách huỷ tiến trình và xử lý tiến trình con phù hợp.

Timeout hoặc `maxBuffer` chỉ giảm rủi ro lạm dụng tài nguyên, **không** bảo vệ khỏi một chương trình có quyền quá lớn. Với công cụ chấp nhận script hay macro, kể cả một argument riêng cũng có thể dẫn tới thực thi mã bên trong chương trình.

### Bước 6 — Xử lý lỗi an toàn

Phân biệt lỗi validation, exit code nghiệp vụ, timeout và lỗi hệ thống. Không trả raw `stderr`, đường dẫn nội bộ, biến môi trường, secret hay command line nhạy cảm cho client. Ghi log có cấu trúc về loại lỗi và request ID; ẩn thông tin bí mật, dữ liệu người dùng nhạy cảm và input có ký tự điều khiển để tránh log injection.

## 5. Ví dụ Node.js: tìm dữ liệu với `execFile` và argument cố định

Giả sử API cần tìm một chuỗi literal trong file danh mục do **server** quản lý. Client chỉ được nhập từ khóa, không được chọn chương trình, tên file, option hoặc thư mục. Môi trường triển khai giả định là Linux với `/usr/bin/grep` đã có sẵn.

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { z } from "zod";

const execFileAsync = promisify(execFile);
const GREP_BINARY = "/usr/bin/grep";
const CATALOG_FILE = "/srv/app/data/catalog.txt";

const searchTermSchema = z.string()
  .trim()
  .min(1)
  .max(64)
  .refine(
    (text) => !/[\x00\r\n]/u.test(text),
    "Term must not contain NUL or line breaks",
  );

export async function searchCatalog(rawTerm: unknown): Promise<string> {
  const term = searchTermSchema.parse(rawTerm);

  try {
    const { stdout } = await execFileAsync(
      GREP_BINARY,
      [
        "-F",            // Tìm literal thay vì regex
        "-n",            // Kèm số dòng
        "-e", term,      // Term là giá trị của -e, kể cả khi bắt đầu bằng '-'
        "--", CATALOG_FILE, // File cố định; '--' kết thúc danh sách option
      ],
      {
        cwd: "/srv/app",
        env: { PATH: "/usr/bin:/bin", LC_ALL: "C" },
        timeout: 2000,
        maxBuffer: 512 * 1024,
        windowsHide: true,
      },
    );
    return stdout;
  } catch (error) {
    // Với grep: exit code 1 nghĩa là không tìm thấy dòng khớp.
    if (typeof error === "object" &&
        error !== null &&
        "code" in error &&
        error.code === 1) {
      return "";
    }
    throw error; // Handler phía ngoài ánh xạ lỗi hệ thống an toàn.
  }
}
```

Trong HTTP handler, validate request schema, gọi `searchCatalog` với một trường thuộc request đã parse, rồi chuyển lỗi validation thành `400` hoặc `422` theo hợp đồng. Những lỗi `ENOENT`, thiếu quyền, timeout hoặc vượt bộ đệm output cần được ghi log thích hợp và chuyển thành lỗi API an toàn; không nên gửi nguyên exception cho client.

**Vì sao ví dụ này giảm nguy cơ command injection?**

1. `GREP_BINARY` và `CATALOG_FILE` là cấu hình server kiểm soát. Người gọi chỉ có thể thay giá trị `term`.
2. `execFile` gọi binary trực tiếp, không khởi tạo shell mặc định. Dấu `;`, `|`, `&&` hay `$(...)` nằm trong `term` không được shell diễn giải.
3. `-e` đánh dấu chính xác phần tử tiếp theo là pattern, vì vậy `term="-r"` không trở thành option `-r`. `-F` loại bỏ ý nghĩa regex đối với pattern; regex injection và shell injection là các bài toán khác nhau.
4. `--` trước đường dẫn file bảo vệ trường hợp tên file bắt đầu bằng dấu trừ, theo quy ước công cụ. Ở ví dụ này file vốn là đường dẫn cố định, nhưng cách đặt vẫn thể hiện ranh giới option.
5. Bộ kiểm tra giới hạn chuỗi và loại `NUL`/xuống dòng theo nghiệp vụ. Nếu cần tìm cả xuống dòng, cần một hợp đồng khác và giới hạn tương ứng; kiểm tra này **không thay thế** việc dùng argv an toàn.
6. `timeout` và `maxBuffer` giúp kiểm soát phần nào rủi ro tài nguyên. Đối với tập dữ liệu lớn hoặc đầu ra không thể ước lượng, cân nhắc streaming kết hợp giới hạn byte và cơ chế hủy tiến trình rõ ràng.

**Không nên hiểu ví dụ là một công cụ tìm kiếm production hoàn chỉnh.** Quyền đọc file, kiểm soát số dòng kết quả, giới hạn số request đồng thời, định dạng phản hồi, xử lý Unicode và logic phân quyền tùy hệ thống cần được thiết kế riêng. Nếu không có nhu cầu gọi CLI, tìm kiếm bằng thư viện hoặc database là lựa chọn đáng cân nhắc.

## 6. Ví dụ Python: `subprocess` với argument list

Python cũng cung cấp cơ chế tương đương. Ví dụ dưới đây cố định executable, option và file nguồn; `check=False` cho phép phân biệt exit code `0` (có kết quả), `1` (không có kết quả) và các mã lỗi khác.

```python
import os
import subprocess

GREP_BINARY = "/usr/bin/grep"
CATALOG_FILE = "/srv/app/data/catalog.txt"

def search_catalog(raw_term: object) -> str:
    if not isinstance(raw_term, str):
        raise ValueError("Invalid term type")
    term = raw_term.strip()
    if not (1 <= len(term) <= 64) or any(c in term for c in ("\0", "\r", "\n")):
        raise ValueError("Invalid term")

    result = subprocess.run(
        [GREP_BINARY, "-F", "-n", "-e", term, "--", CATALOG_FILE],
        shell=False,
        cwd="/srv/app",
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=2,
        check=False,
    )
    if result.returncode == 1:
        return ""
    if result.returncode != 0:
        raise RuntimeError("Search tool failed")
    return result.stdout
```

Ví dụ Python này **chưa giới hạn lượng output được giữ trong bộ nhớ**: `subprocess.run(..., stdout=PIPE)` thường thu toàn bộ output trước khi trả về. Với dữ liệu hoặc số kết quả lớn, phải dùng streaming và cơ chế giới hạn/huỷ riêng, hoặc chuyển sang API tìm kiếm trực tiếp. Không đánh đồng `timeout` với giới hạn bộ nhớ hay dung lượng output.

Tương tự, `subprocess.run(["sh", "-c", userInput], shell=False)` vẫn gọi shell thông qua `sh -c`, nên cách đó vẫn có thể gây command injection.

## 7. Khi argv đã tách mà vẫn có lỗ hổng

### 7.1. Option/argument injection

Một số CLI xem argument bắt đầu bằng `-` là option. Ví dụ, câu lệnh định xử lý tên file từ người dùng nhưng lại truyền nó vào vị trí nơi công cụ phân tích option có thể khiến `--output=...` thay đổi file ghi, hoặc `--recursive` mở rộng phạm vi thao tác.

Giải pháp là **không cấp nguyên option từ client**, dùng allowlist cho mỗi lựa chọn được hỗ trợ, xác định đúng vị trí positional và dùng `--` nếu công cụ hỗ trợ. Với option nhận giá trị, sử dụng cú pháp rõ ràng theo tài liệu công cụ (như `-e` trước pattern của `grep`). Không áp dụng `--` một cách máy móc cho những chương trình không có quy ước này.

### 7.2. Nội dung argument được công cụ hiểu thành chương trình

Một argument truyền cho `python -c`, `node -e`, `bash -c`, `powershell -Command` hoặc trình thông dịch template có thể được **chính công cụ** diễn giải thành mã nguồn. Khi đó không gọi shell bên ngoài cũng không giúp biến nội dung argument thành dữ liệu an toàn. Tránh chuyển input không tin cậy vào các option thực thi script; dùng API dành cho dữ liệu, parser và policy sandbox phù hợp nếu bắt buộc.

### 7.3. Đường dẫn và tên file không tin cậy

Truyền đường dẫn thành một argument riêng ngăn shell tách token, nhưng không ngăn `../`, đường dẫn tuyệt đối, symlink, chồng lấn thư mục hoặc đọc/ghi ngoài phạm vi được phép. Hãy giới hạn thư mục cơ sở, kiểm tra canonical path/real path và quyền thực tế, chú ý nguy cơ race condition giữa kiểm tra và sử dụng khi có tác nhân khác thay đổi filesystem.

Nếu có thể, giữ quyền sở hữu file ở server; chỉ nhận ID của tài nguyên và ánh xạ sang đường dẫn đã được phân quyền. Không dựa vào filename từ client như một cơ chế xác thực.

### 7.4. Biến môi trường, thư mục làm việc và executable không tin cậy

Một số chương trình đọc config, plugin, helper executable hoặc script từ `PATH`, `HOME`, `cwd` và các biến môi trường. Thậm chí argv an toàn vẫn có thể gặp rủi ro nếu executable bị thay thế, thư mục làm việc cho phép attacker ghi, hoặc công cụ tự tải plugin/đọc file cấu hình ngoài dự kiến.

Cần quản lý binary và dependency đáng tin cậy, môi trường tối thiểu, thư mục làm việc cố định và quyền hệ điều hành đúng mức. Trong container, dùng filesystem chỉ đọc và profile hạn chế quyền khi phù hợp.

### 7.5. Windows và các wrapper tự gọi shell

Một số workflow trên Windows chạy file `.bat`, `.cmd`, gọi `cmd.exe /c` hoặc thông qua PowerShell. Khi chuỗi lệnh được đưa đến command interpreter, các quy tắc quoting và escaping của interpreter quay trở lại. Ưu tiên gọi trực tiếp executable đáng tin cậy, thư viện chuyên dụng hoặc giao diện API cho tác vụ; kiểm thử trên đúng hệ điều hành mục tiêu thay vì suy hành vi từ Linux.

## 8. Kết hợp với những phòng vệ injection khác

| Bối cảnh | Tách argument có đủ không? | Phòng vệ bổ sung |
| --- | --- | --- |
| **OS command injection** qua shell string | Loại bỏ shell khỏi đường chạy thường là bước cốt lõi. | Cố định executable, validate argument, hạn chế quyền, timeout/output/rate limit. |
| **Argument/option injection** vào CLI | Chưa đủ: chương trình đích vẫn parse argv. | Allowlist option, định vị positional, `--` hoặc cờ nhận giá trị theo tài liệu. |
| **SQL/NoSQL injection** | Không trực tiếp liên quan. | Prepared statement cho giá trị SQL, kiểm tra kiểu/filter NoSQL, allowlist cấu trúc. |
| **LDAP/XPath injection** | Không trực tiếp liên quan. | API an toàn hoặc escaping theo ngữ cảnh, validate cấu trúc. |
| **Template/XSS** | Không trực tiếp liên quan. | Không render input như template code; output encoding đúng HTML/attribute/URL/JS context. |
| **Prompt injection** | Chạy subprocess tách argument không xử lý chỉ dẫn độc hại trong văn bản LLM. | Phân tách dữ liệu và chỉ dẫn có thẩm quyền, giới hạn tool và xác minh hành động. |

Trong hệ thống thực, một request có thể đi qua nhiều sink. Chẳng hạn file name được đưa vào trình chuyển đổi, kết quả được lưu vào database rồi hiển thị trên trang quản trị. Mỗi ranh giới cần kiểm tra lại phương thức sử dụng; việc đã dùng `execFile` an toàn không bảo đảm kết quả sau đó cũng an toàn để nối vào SQL hoặc chèn vào HTML.

## 9. Ma trận kiểm thử an toàn cho command API

Kiểm thử trên môi trường kiểm soát, dùng file dữ liệu thử nghiệm và executable đáng tin cậy. Các chuỗi đáng ngờ trong bảng là **dữ liệu kiểm thử**, mục tiêu là xác nhận không tạo thêm lệnh, không mở rộng quyền hay thay đổi cấu trúc thực thi.

| Ca kiểm thử | Input/trạng thái | Kỳ vọng |
| --- | --- | --- |
| Từ khóa thông thường | `term="book"` | Công cụ chỉ tìm literal `book` trong file đã chọn. |
| Có khoảng trắng | `term="blue book"` | Giá trị là **một argument**, không bị tách thành hai token. |
| Dấu chấm phẩy | `term="a; echo X"` | Dấu `;` là dữ liệu tìm kiếm, không chạy lệnh `echo` thứ hai. |
| Toán tử shell | `term="x && y"` hoặc `term="x | y"` | Không hình thành chuỗi điều khiển shell/pipeline. |
| Command substitution | `term="$(echo X)"` | Không có lệnh lồng được thực thi. |
| Chuỗi bắt đầu bằng dấu trừ | `term="-r"` | Được truyền là pattern qua `-e`, không đổi option. |
| Ký tự regex | `term=".*"` | Với `grep -F`, được hiểu là chuỗi literal chứ không phải regex. |
| Ký tự xuống dòng/NUL | Chuỗi có `\n`, `\r` hoặc `\0` | Bị từ chối theo hợp đồng schema của ví dụ. |
| Đầu vào quá dài | Hơn 64 UTF-16 code unit trong ví dụ Zod | Bị từ chối trước khi chạy subprocess. |
| Client gửi tên chương trình | Trường tự thêm `command`/`binary` | Không ảnh hưởng lựa chọn executable; request schema nên từ chối field không khai báo. |
| Client gửi option tùy ý | `--output=...` ở trường không hỗ trợ | Bị từ chối hoặc chỉ coi là dữ liệu ở vị trí xác định; không cấp quyền ghi file. |
| File vượt quyền | ID trỏ tới file không thuộc người gọi | Bị chặn bởi phân quyền/giới hạn tài nguyên phía server. |
| Không có kết quả | `grep` trả exit code 1 | Trả kết quả rỗng theo hợp đồng, không làm lộ stderr. |
| Timeout hoặc output lớn | Tiến trình treo hoặc vượt `maxBuffer` | Tiến trình bị hủy/xử lý lỗi theo chính sách, không trả stack trace hoặc dữ liệu bí mật. |
| Khác hệ điều hành | Linux/Windows với cách spawn khác nhau | Xác minh binary và chính sách platform; không âm thầm bật shell. |

Ngoài HTTP status, nên kiểm tra thực tế **tên executable, danh sách argv, `shell` flag, quyền file, exit code, tài nguyên sử dụng và các tác dụng phụ**. Có thể thay executable bằng chương trình giả (*fake executable*) trong unit/integration test để ghi lại các argument; không cần thực hiện payload tấn công trên máy dùng chung.

## 10. Các sai lầm phổ biến

- **“Đã quote input nên an toàn.”** Quoting bằng tay phụ thuộc shell và platform, dễ sai khi có escape/encoding hoặc dữ liệu được biến đổi ở lớp khác.
- **“`spawn` luôn an toàn.”** `spawn` với `shell: true` hoặc gọi trực tiếp `sh -c` vẫn chuyển input qua shell.
- **“Tách argv là đã chống mọi injection.”** CLI vẫn có option injection, template expression, script interpreter và đường dẫn nguy hiểm.
- **“`--` hoạt động cho mọi công cụ.”** Đây là quy ước được nhiều CLI hỗ trợ, không phải bảo đảm chung; cần kiểm tra tài liệu chương trình cụ thể.
- **“Dùng đường dẫn tuyệt đối là đủ.”** Binary cố định nhưng `cwd`, env, config, helper, quyền file hoặc thư mục có thể còn không tin cậy.
- **“Đầu vào đã validate thì có thể bỏ sandbox/quyền.”** Một lỗi thư viện hoặc công cụ có thể dẫn tới tác động lớn nếu subprocess có quyền quá cao.
- **“`timeout` đã giới hạn tài nguyên.”** Timeout không thay thế giới hạn bộ nhớ, output, file descriptors, số tiến trình hay số request đồng thời.
- **“Chạy qua `bash -c` rồi truyền argument riêng cũng an toàn.”** Nếu chuỗi do user kiểm soát nằm trong nội dung lệnh cho `-c`, shell vẫn diễn giải nó.
- **“Mọi lỗi subprocess đều phải trả nguyên stderr.”** Stderr có thể chứa đường dẫn, thông tin nội bộ hoặc dữ liệu nhạy cảm; cần ánh xạ lỗi và log có chọn lọc.
- **“Một lần bảo vệ command là đủ cho cả pipeline.”** Dữ liệu trả về từ công cụ vẫn phải được xử lý an toàn ở database, HTML, template hoặc LLM.

## 11. Checklist triển khai

Trước khi đưa một tính năng gọi chương trình hệ điều hành vào production, hãy tự kiểm tra:

1. Có thư viện/API hệ thống nào thay được subprocess không? Nếu vẫn cần subprocess, executable có được chọn cố định từ phía server không?
2. API có nhận **file + argv** mà không sử dụng shell không? Có wrapper, `.bat`/`.cmd` hoặc `-c` nào vô tình đưa input trở lại command interpreter không?
3. Client có thể kiểm soát option, thư mục, file đầu ra, đường dẫn binary, env hoặc `cwd` không? Nếu có, cơ chế allowlist/phân quyền là gì?
4. Từng argument có schema rõ ràng, giới hạn chiều dài, quy tắc kiểu, enum và cơ chế xử lý option bắt đầu bằng `-` không?
5. Chương trình đích có hiểu argument như script, regex, template, URL hoặc đường dẫn không? Các kiểu dữ liệu đó đã có chính sách riêng chưa?
6. Tiến trình có chạy dưới danh tính quyền tối thiểu, với file system/network được giới hạn và binary đáng tin cậy không?
7. Có timeout, giới hạn stdout/stderr, concurrency, kích thước input và chính sách hủy tiến trình không?
8. Handler có phân biệt dữ liệu không hợp lệ, không có kết quả và lỗi hệ thống; đồng thời tránh rò rỉ stack trace/secret không?
9. Bộ kiểm thử có bao gồm dấu cách, toán tử shell, option bắt đầu `-`, đường dẫn vượt quyền và hành vi thực tế trên đúng hệ điều hành triển khai không?
10. Mọi dữ liệu trước/sau subprocess còn được bảo vệ theo ngữ cảnh khi đưa sang SQL, NoSQL, HTML, LDAP/XPath, template hoặc LLM không?

**Nguyên tắc cốt lõi:** khi phải chạy công cụ hệ điều hành, hãy **cố định executable và tách dữ liệu thành từng argument bằng API không dùng shell**. Tiếp tục kiểm soát cách chương trình đích hiểu argument, quyền của tiến trình và tài nguyên thực thi. Nhờ đó dữ liệu không tin cậy có cơ hội được xử lý như **dữ liệu**, thay vì trở thành cú pháp điều khiển lệnh.
