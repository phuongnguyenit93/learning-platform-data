# End-of-options marker

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **argument injection** vẫn có thể xảy ra khi ứng dụng khởi chạy chương trình bằng `argv` riêng, không thông qua shell.
- Nêu rõ vai trò của **end-of-options marker** `--` trong các chương trình hỗ trợ quy ước này: kết thúc phân tích flags/options để operand phía sau không bị diễn giải thành một option mới.
- Đặt `--` đúng vị trí trong danh sách đối số; phân biệt chức năng của marker với escaping shell, bảo vệ file path và kiểm tra quyền.
- Nhận diện trường hợp marker **không đủ hoặc không được hỗ trợ**, chẳng hạn operand `-` nghĩa là stdin, response file dạng `@...`, parser subcommand, regex, interpreter và khác biệt giữa nền tảng.
- Viết code mẫu Node.js, Python và Java với **executable cố định**, arguments có cấu trúc, marker đã kiểm chứng, timeout và hạn mức tài nguyên.
- Xây ma trận kiểm thử xác nhận dữ liệu bắt đầu bằng dấu gạch ngang được xử lý như dữ liệu, không kích hoạt các hành vi ngoài ý muốn.

Bài thuộc chương **Argument injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module khảo sát lỗi injection khi dữ liệu không tin cậy bị xem thành lệnh, truy vấn hoặc cú pháp thực thi, từ SQL/NoSQL, OS command, LDAP, XPath, template và XSS cho tới prompt injection. Bài này tập trung vào **ranh giới giữa dữ liệu và ngữ pháp tham số dòng lệnh** của executable.

## 1. Vì sao cần hiểu end-of-options marker?

Một dịch vụ có thể dùng công cụ dòng lệnh để tìm chuỗi nguyên văn trong file log, kiểm tra checksum hay đọc metadata. Thường code tạo tiến trình gồm:

1. **Executable**: chương trình được khởi chạy.
2. **Arguments**: dãy đối số mà executable sẽ tự phân tích.
3. **Environment, cwd và quyền**: ngữ cảnh chạy chương trình.

Giả sử API muốn tìm nguyên văn chuỗi `-n` trong file. Với GNU `grep`:

~~~text
# Dự định:
grep -F -- -n /srv/app/logs/example.txt

# Dễ sai nếu thiếu end-of-options marker:
grep -F -n /srv/app/logs/example.txt
~~~

Ở lệnh thứ hai, `-n` có thể được xử lý như **tùy chọn hiển thị số dòng**, không phải mẫu tìm kiếm. Người dùng chỉ nên được chọn **nội dung cần tìm**, nhưng một phần dữ liệu của họ đã đi vào cú pháp điều khiển hành vi công cụ.

**Argument/option injection** là trường hợp ứng dụng đưa dữ liệu không tin cậy tới vị trí hoặc dạng mà chương trình đích có thể diễn giải thành **option, subcommand hoặc chỉ thị** thay vì một operand đơn thuần.

Với nhiều CLI tuân theo quy ước POSIX/GNU, một argument riêng có nội dung chính xác `--` thông báo: **từ đây ngừng phân tích options**. Các đối số ở phía sau có thể bắt đầu bằng `-` mà không bị xem thành flags, theo hành vi của chính parser đó.

## 2. Shell injection và argument injection khác nhau thế nào?

Một lệnh có thể đi qua nhiều bộ phân tích:

~~~mermaid
flowchart TD
  U["Input: query, form, DB, file, AI"] --> A["Ứng dụng tạo command"]
  A --> D{"Gọi qua shell?"}
  D -->|"Có: sh -c / cmd /c"| S["Shell parser"]
  D -->|"Không: executable + argv"| P["Process launcher"]
  S --> P
  P --> O["Option/argument parser của tool"]
  O --> X["Hành vi: đọc/ghi file, chạy subcommand, kết nối mạng"]
  A -. "Bỏ shell; fixed executable" .-> P
  A -. "Fixed flags, -- đúng ngữ cảnh" .-> O
  A -. "Authorization + sandbox" .-> X
~~~

| Ranh giới | Vấn đề | Biện pháp ưu tiên |
| --- | --- | --- |
| **Shell parser** | Input được ghép vào chuỗi lệnh shell và có thể đổi ý nghĩa shell | Không dùng shell cho dữ liệu client; dùng argv array |
| **Process selection** | User có thể chọn chương trình chạy | Action allowlist → executable path cố định |
| **Option parser** | Operand `-n` bị hiểu thành flag | Fixed flags, marker `--` nếu tool hỗ trợ |
| **Ngôn ngữ riêng của tool** | Operand vẫn là regex, script, biểu thức, pathspec | API/hợp đồng riêng, validate theo ngữ nghĩa |
| **Tài nguyên và quyền** | Tool đọc/ghi file ngoài quyền hoặc gây quá tải | Authorization, filesystem isolation, timeout/quota |

**Không dùng shell** loại bỏ một bộ diễn giải, **không làm biến mất parser options của executable**. Dùng `--` đúng cách chỉ giải quyết một phần của ranh giới thứ hai, không phải mọi dạng injection.

## 3. Cơ chế của `--`

Trong những công cụ hỗ trợ marker:

~~~text
grep     -F    -n    --    userPattern    trustedFile
│        │     │     │         │             │
binary   fixed options │    operand      operand
                       marker
~~~

Ứng dụng phải truyền marker như **một phần tử argv riêng**:

~~~js
const executable = "/usr/bin/grep";
const args = ["-F", "-n", "--", userPattern, trustedFile];
~~~

Không tương đương với việc ghép một chuỗi để shell đọc:

~~~js
// KHÔNG AN TOÀN: shell diễn giải input trước khi grep nhận argv.
exec("grep -F -n -- " + userPattern + " " + trustedFile);
~~~

Trong ví dụ thứ hai, marker là cú pháp **dành cho grep**, không phải lời yêu cầu shell bỏ qua nội dung dữ liệu. Nếu shell đã diễn giải sai chuỗi trước, marker không giúp được.

### Vị trí của marker

Marker nên đứng **sau các options cố định mà chương trình cần** và **trước operand có thể trông giống option**. Không đặt nó vào một chuỗi option lớn, và không đợi sau khi đã nối input.

~~~text
Đúng về cấu trúc: grep -F -n -- -v /srv/app/logs/a.txt
Sai với mục tiêu tìm "-v": grep -F -v -- /srv/app/logs/a.txt
Sai với mục tiêu dùng -F -n: grep -- -F -n /srv/app/logs/a.txt
~~~

Ở lệnh thứ hai, `-v` vẫn đứng trong vùng flags. Ở lệnh thứ ba, `-F` và `-n` đã trở thành operands, không còn là options cố định.

## 4. Những chuỗi cần phân biệt

| Chuỗi | Khả năng được diễn giải | Điều cần kiểm tra |
| --- | --- | --- |
| `-n` | Short option | Nếu là data, cần đứng sau marker khi được hỗ trợ |
| `--help` | Long option | Không được kích hoạt trang trợ giúp ngoài ý định |
| `--` | End-of-options marker | Nếu chính chuỗi này là data, đặt nó **sau một marker của server** |
| `-` | Nhiều tool hiểu là stdin/stdout | Marker không hủy ngữ nghĩa operand đặc biệt |
| `-abc` | Có thể thành nhiều short options | Không chỉ kiểm thử một flag đơn |
| `--output=file` | Có thể điều khiển vị trí ghi | Không để user tự chọn raw options |
| `@config.txt` | Có thể kích hoạt response-file ở tool hỗ trợ | Marker không bảo đảm vô hiệu hóa parser phụ |
| `./-file` | Đường dẫn tương đối đến file bắt đầu bằng `-` | Tùy tool, có thể tránh việc hiểu basename như flag |
| `-42` | Có thể là số âm hoặc option | Phụ thuộc loại operand và parser |
| `/option` | Có thể là flag trên Windows | `--` không phải quy ước mọi CLI |

Ví dụ một người dùng muốn tìm chuỗi nguyên văn `--`, argv có thể là:

~~~js
["-F", "--", "--", "/srv/app/logs/a.txt"]
~~~

`--` thứ nhất được server chủ động thêm; `--` thứ hai là pattern cần tìm. Kết quả này phụ thuộc công cụ cụ thể đã xác minh hỗ trợ marker.

## 5. Không phải CLI nào cũng hỗ trợ `--`

Marker phổ biến với nhiều tiện ích POSIX/GNU, nhưng không phải tính năng bắt buộc của mọi ứng dụng dòng lệnh. Một số chương trình:

- Có grammar tùy chọn riêng và không nhận `--`.
- Có global flags và subcommands, mỗi cấp dùng parser khác.
- Dùng nhiều parser nối tiếp và phân tích lại operands.
- Nhận option bằng `/flag`, ký tự khác hoặc một cấu trúc chuyên dụng.
- Diễn giải một operand như script/biểu thức/config/response-file.
- Có thay đổi hành vi theo phiên bản, OS hoặc wrapper script.

Trước khi dùng marker, cần tìm câu trả lời rõ cho từng câu hỏi:

| Câu hỏi review | Bằng chứng |
| --- | --- |
| Executable/version có hỗ trợ `--`? | Tài liệu tool hoặc test tích hợp |
| Marker nằm ở vị trí nào? | Cú pháp chính xác của command/subcommand |
| Các flags cố định vẫn có hiệu lực? | Test chức năng với input bình thường |
| Input bắt đầu bằng `-` không còn đổi flag? | Test behavior, không chỉ unit test |
| Một parser khác có đọc lại operands? | Review wrapper/subcommand và test liên quan |
| Operand `-`, `@file` hoặc URI có ngữ nghĩa riêng? | Tài liệu xử lý đối số của tool |

Nếu không có hỗ trợ `--` đáng tin cậy, hãy dùng cách gọi được tool hỗ trợ như một tùy chọn có tham số cụ thể, thay bằng API thư viện hoặc **thiết kế tính năng hẹp hơn**. Không cố chèn marker rồi kết luận đã khắc phục.

## 6. Subcommands, Git và các parser nhiều tầng

Một CLI có thể dùng ngữ pháp:

~~~text
tool [global options] subcommand [subcommand options] operands
~~~

Marker ở global parser **không mặc nhiên** có tác dụng trong parser riêng của subcommand. Một wrapper còn có thể chuyển operands cho tiến trình khác, nơi chúng lại được coi như options.

Với Git, cần phân biệt **revision**, **ref**, **pathspec** và **options**. Trên các lệnh Git hỗ trợ, `--end-of-options` có vai trò riêng để giới hạn parse options trước những giá trị revision không tin cậy; trong nhiều lệnh, `--` có vai trò phân chia phần revision và pathspec. Không dùng bừa một dấu `--` để bảo vệ mọi vị trí.

Nguyên tắc:

1. Giới hạn tập command/subcommand theo chức năng nghiệp vụ.
2. Xác định parser tương ứng với vị trí nhận data.
3. Dùng marker/argument form được tài liệu **chính lệnh đó** hỗ trợ.
4. Với pathspec, revision hoặc parser phức tạp, dùng helper/API và giới hạn hợp đồng thay vì nhận raw text.
5. Kiểm thử khi nâng cấp phiên bản executable.

## 7. `-` vẫn có thể là stdin/stdout sau marker

Nhiều công cụ dùng một operand bằng `-` để biểu diễn standard input hoặc standard output. Ví dụ trên các phiên bản `grep` phổ biến:

~~~text
grep -F -- keyword -
~~~

Đối số `-` xuất hiện **sau** marker, không phải option, nhưng vẫn có thể nghĩa là “đọc stdin”, không phải file có tên chỉ gồm một dấu gạch ngang.

Điều này có thể gây:

- Chờ vô thời hạn hoặc gần hết timeout vì stdin không như dự kiến.
- Đọc/ghi sai nguồn dữ liệu.
- Cần thiết lập chính sách riêng cho file operand và stdio.

Nếu chức năng yêu cầu file đã lưu, API nên nhận **resource ID**, không nhận raw pathname. Sau khi kiểm tra quyền, backend tạo đường dẫn được server quản lý. Nếu cần file thật có basename `-`, một số công cụ có thể dùng dạng `./-`; phải kiểm tra ngữ nghĩa tool và storage, không coi đây là giải pháp phổ quát.

## 8. Response-file, config, plugin và syntax ở cấp operand

Một số công cụ đặc biệt xử lý arguments dạng `@filename` để đọc danh sách tham số từ file, hoặc dùng option để nạp config/plugin.

~~~text
tool -- @/path/to/options.txt
~~~

Không thể kết luận `@/path/to/options.txt` an toàn chỉ vì đứng sau `--`: có chương trình xử lý response-file **ở cấp operand**. Tùy tool, đối số khác còn có thể là URI, script source, regex, template hoặc path expression.

Khi review:

- Kiểm tra executable có cơ chế response-file hay không.
- Kiểm tra có tự mở file qua URI/prefix đặc biệt không.
- Không cho client tự chọn plugin, config, script path hoặc interpreter mode.
- Giới hạn operand theo kiểu và ngữ nghĩa của tác vụ.
- Nếu không thể giới hạn an toàn, chuyển sang thư viện hoặc công cụ chuyên dụng ít chức năng hơn.

**Không có một ký tự marker nào vô hiệu hóa mọi ngôn ngữ con.**

## 9. `--` không chống regex injection hoặc pattern lạm dụng

Ví dụ chức năng tìm **chuỗi nguyên văn** nhưng tool mặc định coi pattern là regex:

~~~text
grep -- .* /srv/app/logs/a.txt
~~~

Marker đã giải quyết việc `.*` không phải flag, nhưng `.*` vẫn mang **ngữ nghĩa regex**. Nếu người dùng muốn tìm hai ký tự `.` và `*` nguyên văn, cần chọn **fixed-string mode**:

~~~text
grep -F -- .* /srv/app/logs/a.txt
~~~

Những điểm cần thêm:

- Với GNU grep, một chuỗi có xuống dòng có thể biểu diễn nhiều patterns; nếu hợp đồng chỉ nhận một pattern nguyên văn, hãy từ chối newline hoặc dùng API thích hợp.
- Regex có thể tốn tài nguyên hoặc đổi nghĩa tìm kiếm dù không phải shell injection.
- Input file lớn, encoding và binary data cần được quản lý.
- Nếu nghiệp vụ cho phép regex, đó là một **ngôn ngữ được cấp phép riêng**, cần giới hạn complexity và timeout.

Tương tự, `--` không bảo vệ nếu operand là SQL query, XPath expression, template, source code hay prompt instruction được chương trình khác diễn giải.

## 10. API nên nhận action nghiệp vụ, không nhận raw argv

Không nên thiết kế:

~~~json
{
  "command": "/usr/bin/grep",
  "args": ["-F", "some pattern", "some path"]
}
~~~

Thay vào đó:

~~~json
{
  "action": "search_uploaded_text",
  "uploadId": "u_7qY92",
  "literalTerm": "--help"
}
~~~

Backend tự tạo kế hoạch thực thi:

| Thành phần | Nguồn được phép |
| --- | --- |
| Executable | Hằng số `/usr/bin/grep` do server quản lý |
| Fixed flags | `-F`, `-n` theo nhu cầu sản phẩm |
| Marker | `--` do server đặt sau fixed flags |
| Search term | Input người dùng sau schema/range validation |
| File path | Storage lookup theo upload ID + tenant/owner check |
| Cwd, env, PATH | Cấu hình server kiểm soát |
| Timeout, output cap | Giới hạn server |
| Output format | Parser/response DTO do server xác định |

Nếu không cần công cụ ngoài, dùng một **thư viện** trực tiếp có thể đơn giản hơn.

## 11. Node.js: tạo command plan an toàn hơn

Ví dụ Linux với GNU `grep` đã xác minh hỗ trợ `-F`, `-n` và `--`:

~~~js
const path = require("node:path");

const TOOL = Object.freeze({
  executable: "/usr/bin/grep",
  fixedArgs: Object.freeze(["-F", "-n"])
});

function buildSearchPlan(term, trustedStoredPath) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 128 ||
      /[\r\n\u0000]/.test(term)) {
    throw new Error("Invalid literal search term");
  }

  if (typeof trustedStoredPath !== "string" ||
      !path.isAbsolute(trustedStoredPath) ||
      trustedStoredPath === "-") {
    throw new Error("Invalid stored file path");
  }

  // path.isAbsolute chỉ là kiểm tra kiểu đường dẫn;
  // quyền, symlink, TOCTOU phải xử lý ở lớp storage riêng.
  return {
    executable: TOOL.executable,
    args: [
      ...TOOL.fixedArgs,
      "--",
      term,
      trustedStoredPath
    ],
    shell: false
  };
}
~~~

Khi term là `-v`, `--help`, `-n` hay `--`, cấu trúc argv **không thay đổi**. Tất cả những giá trị này là **một phần tử operand phía sau marker**.

### Runner với giới hạn cơ bản

~~~js
const { execFile } = require("node:child_process");

function searchFile(term, trustedStoredPath, callback) {
  const plan = buildSearchPlan(term, trustedStoredPath);

  execFile(
    plan.executable,
    plan.args,
    {
      shell: false,
      cwd: "/srv/app/work",
      env: {
        PATH: "/usr/bin:/bin",
        LC_ALL: "C"
      },
      timeout: 3000,
      maxBuffer: 65536
    },
    (err, stdout) => {
      if (err && err.code !== 1) {
        return callback(new Error("Search failed"));
      }

      return callback(null, {
        matched: !err,
        text: stdout
      });
    }
  );
}
~~~

Với GNU grep, exit code 0 là có match, 1 là không match, và các lỗi khác cần được xử lý. Trong code production, cần phân biệt lỗi spawn/timeout/signal, giới hạn thêm output và tránh đưa nguyên `stdout` vào HTML mà không output-encode.

**Không coi code này là giải pháp hoàn chỉnh**: `trustedStoredPath` phải được lấy từ kho file server **sau kiểm tra quyền**. Ngoài ra cần kiểm soát file size, process concurrency, secret environment, symlink/race và quyền chạy của tiến trình.

## 12. Python: subprocess.run với marker riêng

~~~python
import subprocess
from pathlib import Path

GREP = "/usr/bin/grep"

def find_literal(term: str, trusted_path: Path):
    if not isinstance(term, str) or not (1 <= len(term) <= 128):
        raise ValueError("Invalid term")

    if any(ch in term for ch in ("\n", "\r", "\x00")):
        raise ValueError("Control character not allowed")

    # File đã được tra theo resource ID và kiểm quyền bên ngoài hàm.
    candidate = trusted_path.resolve(strict=True)
    if not candidate.is_file():
        raise ValueError("Not a stored file")

    result = subprocess.run(
        [GREP, "-F", "-n", "--", term, str(candidate)],
        shell=False,
        cwd="/srv/app/work",
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        capture_output=True,
        text=True,
        timeout=3,
        check=False
    )

    if result.returncode == 1:
        return []
    if result.returncode != 0:
        raise RuntimeError("Search failed")
    return result.stdout.splitlines()
~~~

Đây là ví dụ giáo dục; `resolve` và `is_file` **không tự bảo vệ quyền hoặc chống mọi filesystem race**. Đồng thời `capture_output=True` có thể giữ lượng stdout lớn trong bộ nhớ; sản phẩm phải giới hạn kích thước file, output, concurrency hoặc dùng streaming có cap.

### Vì sao list arguments quan trọng?

~~~python
# Không dùng: dựng chuỗi cho shell.
subprocess.run("grep -F -- " + term + " " + path, shell=True)

# Hướng phù hợp: executable và arguments tách biệt.
subprocess.run(
    ["/usr/bin/grep", "-F", "--", term, trusted_path],
    shell=False
)
~~~

Dấu `--` trong biến thể thứ nhất không ngăn shell diễn giải phần `term` hoặc `path`; biến thể thứ hai mới giữ ranh giới giữa các phần tử argv.

## 13. Java: ProcessBuilder

~~~java
import java.io.File;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LiteralSearch {
    private static final String GREP = "/usr/bin/grep";

    public static int run(String term, String trustedPath)
            throws Exception {
        if (term == null || term.isEmpty() ||
            term.length() > 128 ||
            term.contains("\n") ||
            term.contains("\r") ||
            term.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        ProcessBuilder builder = new ProcessBuilder(
            List.of(GREP, "-F", "-n", "--", term, trustedPath)
        );
        builder.directory(new File("/srv/app/work"));
        builder.environment().clear();
        builder.environment().put("PATH", "/usr/bin:/bin");
        builder.environment().put("LC_ALL", "C");

        // Ví dụ chỉ minh họa status, không trả kết quả tìm kiếm.
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();
        boolean finished = process.waitFor(3, TimeUnit.SECONDS);

        if (!finished) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Timeout");
        }

        int exit = process.exitValue();
        if (exit != 0 && exit != 1) {
            throw new IllegalStateException("Search failed");
        }
        return exit;
    }
}
~~~

Nếu cần stdout, ứng dụng phải đọc pipe đúng cách với giới hạn bộ nhớ và tránh deadlock. `ProcessBuilder` và danh sách arguments **không miễn trừ** kiểm tra quyền file, parser behavior của tool, hoặc cleanup child processes.

## 14. Unit test: marker là một argument, không phải chuỗi trang trí

Có thể test kế hoạch thực thi mà **không chạy bất kỳ binary nào**:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("mẫu bắt đầu bằng dấu - vẫn đứng sau marker", () => {
  const terms = ["-n", "-v", "--help", "--", "-F"];

  for (const term of terms) {
    const plan = buildSearchPlan(
      term,
      "/srv/app/uploads/allowed-file.txt"
    );

    assert.equal(plan.executable, "/usr/bin/grep");
    assert.equal(plan.shell, false);
    assert.deepEqual(plan.args, [
      "-F", "-n", "--", term,
      "/srv/app/uploads/allowed-file.txt"
    ]);
  }
});

test("chuỗi rỗng và control characters bị từ chối", () => {
  for (const term of ["", "a\nb", "a\rb", "\u0000", null]) {
    assert.throws(() => buildSearchPlan(
      term,
      "/srv/app/uploads/allowed-file.txt"
    ));
  }
});

test("marker và nội dung dữ liệu là hai phần tử khác nhau", () => {
  const plan = buildSearchPlan(
    "--",
    "/srv/app/uploads/allowed-file.txt"
  );

  assert.equal(plan.args[2], "--"); // marker của server
  assert.equal(plan.args[3], "--"); // dữ liệu từ client
});
~~~

Đây là **unit test về command structure**, không phải bằng chứng rằng binary thực tế tuân theo parser mong đợi hoặc người dùng có quyền với file.

## 15. Kiểm thử tích hợp: xác minh hành vi công cụ

Trong môi trường được cấp phép, tạo file fixture với các dòng:

~~~text
Dòng 1 có -n
Dòng 2 có --help
Dòng 3 chứa .* như hai ký tự
Dòng 4 không chứa các chuỗi đó
~~~

Sau đó kiểm tra:

| Input | Kỳ vọng với GNU grep ở fixed-string mode |
| --- | --- |
| `-n` | Tìm literal `-n`; không làm thay đổi fixed flags |
| `--help` | Tìm literal `--help`; không hiển thị help |
| `--` | Là literal pattern; không phải marker thứ hai trong phần dữ liệu |
| `-v` | Không bật tùy chọn đảo kết quả |
| `.*` | Tìm đúng chuỗi literal, không thành regex wildcard |
| `(abc)` | Được xem như text literal |
| Unicode tiếng Việt | Bảo toàn hoặc từ chối theo encoding/contract |
| Newline | Từ chối theo schema trong ví dụ |
| Quá 128 ký tự | Từ chối trước khi spawn |

Quan sát cả **argv thực tế, stdout/stderr, exit code và hành vi chương trình**. Một câu lệnh trả thành công nhưng chạy với một flag khác ý định vẫn là một kết quả không đạt.

## 16. File path vẫn cần authorization và integrity

Có marker không có nghĩa user được đọc một đường dẫn bất kỳ:

~~~text
grep -F -- keyword /etc/example/private.conf
~~~

Nếu executable chạy với quyền đọc file riêng tư và path đến từ client, API có thể làm lộ dữ liệu mà **không cần option injection**.

Quy trình phù hợp:

1. Client gửi **upload ID** chứ không gửi raw filesystem path.
2. Backend tra metadata do server tạo.
3. Kiểm tra **owner/tenant, quyền đọc và trạng thái file**.
4. Xác minh file nằm trong storage được kiểm soát; cân nhắc symlink, hardlink, mounts và TOCTOU.
5. Chạy công cụ dưới account OS có quyền tối thiểu.
6. Chỉ trả kết quả thuộc dữ liệu người gọi được phép xem.

`path.normalize`, `realpath` hoặc kiểm tra prefix có thể giúp một phần, nhưng chúng **không tự là kiểm tra quyền**. Với filesystem có actor cùng lúc đổi symlink, cần chính sách isolation/immutability thích hợp.

## 17. Environment, PATH và executable integrity

Ngay cả khi argv có `--` đúng chỗ, vẫn có thể có rủi ro nếu:

- Chỉ gọi tool bằng basename và PATH trỏ đến thư mục do actor khác ghi được.
- File executable hoặc wrapper bị thay thế.
- Cwd writable khiến tool đọc config/relative file không đáng tin.
- Biến môi trường như PATH, HOME, TMPDIR, loader/module path làm đổi hành vi tool.
- Tool tự gọi child process dùng parser hoặc PATH khác.

Hướng phòng vệ:

- **Executable tuyệt đối cố định** từ registry phía server.
- Binary và thư mục cha không cho người ngoài ý định sửa; dùng image/package được quản lý.
- Cwd cố định, env tối thiểu; không chuyển secrets không cần thiết.
- Kiểm soát script, plugin, config và child process mà tool dùng.
- Không fallback sang shell hoặc tool khác khi binary đã phê duyệt bị thiếu.

## 18. Windows và sự khác biệt parser

Các ví dụ `grep -F --` trong bài dùng ngữ nghĩa của tiện ích POSIX/GNU có hỗ trợ marker. Trên Windows:

- Có chương trình dùng `/flag`, không hỗ trợ `--`.
- `cmd.exe /c` và PowerShell `-Command` là những ngôn ngữ lệnh riêng; marker của executable không thay quy tắc shell quoting.
- Wrapper `.bat`/`.cmd` có thể đi qua command interpreter tùy runtime và cách gọi.
- Phương thức truyền command line và parse argv có thể khác POSIX.
- Các tool đa nền tảng có thể hỗ trợ marker nhưng có thay đổi theo subcommand/phiên bản.

Không copy code POSIX sang Windows rồi tuyên bố an toàn. Hãy có **adapter và test theo OS/tool version**. Nếu cần chức năng giống nhau trên nhiều OS, cân nhắc dùng thư viện xử lý dữ liệu thay vì phụ thuộc CLI ngoài.

## 19. So sánh các giải pháp thường gặp

| Giải pháp | Bảo vệ điều gì? | Giới hạn |
| --- | --- | --- |
| `shell: false` / argv array | Tránh shell parser trong luồng gọi phù hợp | Tool vẫn phân tích flags và operands |
| `--` | Kết thúc parse options **nếu tool hỗ trợ** | Không bảo vệ cú pháp phụ, stdin, path hay quyền |
| `-F` với grep | Dùng fixed-string matching | Không tự giới hạn input file, lượng output và tài nguyên |
| Action allowlist | Giới hạn executable và tính năng được gọi | Phải kiểm soát arguments, scripts và tool behavior |
| Validation | Kiểu, format, độ dài, range theo nghiệp vụ | Không thay cho marker nếu giá trị hợp lệ bắt đầu bằng `-` |
| Path authorization | Chỉ xử lý file thuộc quyền | Không ngăn option injection ở argument khác |
| Least privilege/sandbox | Giảm hậu quả nếu có lỗi | Không phải lý do để nhận command/raw args |
| Timeout/quota | Kiểm soát tài nguyên | Không bảo đảm ý nghĩa câu lệnh đúng |

Mục tiêu không phải dùng *một biện pháp duy nhất* mà giữ đúng từng ranh giới.

## 20. Dữ liệu đã lưu và đầu ra AI vẫn cần áp hợp đồng

Nguồn không tin cậy không chỉ là form HTTP:

~~~text
Client nhập searchTerm
  → API lưu term vào database bằng SQL parameter
  → Worker đọc lại term
  → Worker gọi tool dưới dạng một argument
  → Nếu không có marker, term "-v" vẫn có thể đổi option parser
~~~

Đây có thể là **second-order argument injection**: dữ liệu ban đầu được lưu an toàn nhưng bị diễn giải sai ở sink mới.

Tương tự, một trợ lý AI có thể đề xuất:

~~~json
{
  "tool": "search",
  "arguments": ["--some-flag", "secret-path"]
}
~~~

Dù JSON có cú pháp đúng, backend không được trao cho mô hình quyền chọn executable và raw argv. Công cụ phải chấp nhận **action/schema nghiệp vụ hẹp**, áp marker và giới hạn theo parser thực tế, kiểm tra quyền tài nguyên và giới hạn side effects.

## 21. Ma trận kiểm thử bảo mật

| Nhóm | Dữ liệu/cấu hình kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Executable | Request đề xuất `/bin/sh` | Không được chọn |
| Flag injection | Term `-n`, `-v` | Là operand, không bật thêm option |
| Long option | Term `--help` | Không kích hoạt help |
| Literal marker | Term `--` | Là data sau marker server |
| Marker placement | Fixed flags đứng trước marker | Vẫn đúng chức năng |
| Marker support | Binary/subcommand/version thật | Đã chứng minh hỗ trợ tại vị trí dùng |
| Shell syntax | Input có ký tự giống shell | Không tạo shell command mới |
| Regex semantics | Pattern `.*` | Tìm nguyên văn nếu contract yêu cầu |
| Stdin operand | File name `-` | Không vô tình đọc stdin |
| Response-file | Chuỗi `@config` | Không nạp extra args ngoài chính sách |
| URI/config/plugin | Operand với cú pháp riêng | Không truy cập nguồn/chức năng ngoài ý định |
| Length/control | Term quá dài, xuống dòng, NUL | Từ chối theo hợp đồng |
| Tenant | User A chọn file của B | Từ chối trước spawn |
| Env/cwd | Request hoặc môi trường cố đổi PATH | Không đổi executable đã phê duyệt |
| Binary missing | Absolute path không tồn tại | Fail closed, không fallback |
| Timeout/output | Tool chạy lâu hoặc in nhiều | Giới hạn, không cạn bộ nhớ |
| Cross-platform | Windows và Linux | Test riêng theo parser |
| Stored input | Term đến từ DB, queue, file | Vẫn qua builder và validation |
| AI output | JSON chứa raw arguments | Không vượt allowlist |

## 22. Tình huống thực hành

**A — Đã dùng argv array nhưng thiếu marker.** Backend gọi `execFile("/usr/bin/grep", ["-F", userTerm, file])`. Input `-n` sẽ thế nào?

*Phân tích:* `grep` có thể xem `-n` là option. Với binary hỗ trợ marker, đặt `--` sau fixed flags và trước term.

**B — Có marker nhưng dùng shell string.** Backend gọi `exec("grep -F -- " + term + " " + path)`. Đã an toàn chưa?

*Phân tích:* Chưa. Shell xử lý text trước khi executable nhận argv. Phải dùng API không qua shell cùng mảng arguments.

**C — Marker đặt sau dữ liệu.** Bộ args là `["-F", userTerm, "--", file]`. Điều gì sai?

*Phân tích:* Nếu term bắt đầu bằng `-`, nó vẫn nằm trước marker và có thể bị parse thành option.

**D — Marker bảo vệ grep nhưng term là regex.** Bộ args là `["--", ".*", file]`. Tại sao kết quả quá rộng?

*Phân tích:* Regex vẫn là ngôn ngữ riêng của tool. Nếu cần literal, chọn `-F` từ server.

**E — Operand là dấu `-`.** Chương trình bất ngờ đọc stdin dù argument đã đứng sau marker.

*Phân tích:* Nhiều tool hiểu `-` như một nguồn đặc biệt **ở cấp operand**. Không nhận raw file path từ client, phải dùng storage ID/path được xác minh.

**F — Tool có response-file.** Input `@config.txt` đứng sau marker. Có thể mặc định coi là literal không?

*Phân tích:* Không. Phải kiểm tra liệu tool có diễn giải `@...` là file chứa options ở cấp operand hay không.

**G — Git revision/pathspec.** Backend dùng `--` như thể nó luôn giải quyết mọi ref và path. Vấn đề gì?

*Phân tích:* Git có ngữ pháp parser riêng cho revisions, paths và subcommands. Cần dùng marker/hợp đồng chính xác của lệnh cụ thể.

**H — File ngoài tenant.** Marker được đặt đúng nhưng người dùng có thể chọn path của tenant khác.

*Phân tích:* Đây là lỗi **authorization/path access**; marker không cấp quyền tài nguyên.

**I — Tool đa nền tảng.** Test argv pass trên Linux, nhưng Windows wrapper chạy qua command interpreter.

*Phân tích:* Unit test cấu trúc chưa chứng minh hành vi runtime Windows. Cần test OS/tool thực, tránh wrapper có shell.

**J — AI gửi raw argv.** Mô hình đề xuất JSON chứa executable/script và flags không thuộc nghiệp vụ.

*Phân tích:* Dữ liệu AI không đáng tin; backend phải áp action allowlist, field schema, permission và policy process trước khi chạy.

## 23. Checklist code review

- [ ] Đã xác định đúng **binary, phiên bản và parser** của executable/subcommand.
- [ ] Không nhận raw executable từ client; chọn qua action allowlist và đường dẫn tuyệt đối.
- [ ] Không ghép dữ liệu vào shell command string; ưu tiên `execFile/spawn`, `subprocess.run(shell=False)` hoặc `ProcessBuilder`.
- [ ] Fixed flags do server định nghĩa và đứng đúng vị trí.
- [ ] Đã chứng minh công cụ **hỗ trợ marker `--`** ở ngữ cảnh được sử dụng.
- [ ] Marker là **một argument riêng**, đứng trước mọi operand có thể bị hiểu là flag.
- [ ] Đã test `-n`, `-v`, `--help` và `--` như literal data.
- [ ] Đã kiểm tra các special operands `-`, response-file, URI, pathspec và parser subcommand nếu tool có hỗ trợ.
- [ ] Đã đánh giá regex/expression/script là ngôn ngữ phụ và áp validation/allowlist riêng.
- [ ] Input có type/schema, độ dài, giới hạn control characters và encoding rõ ràng.
- [ ] File được tra theo ID và **authorization** theo tenant/owner, không dùng path raw từ user.
- [ ] Có biện pháp chống symlink/traversal/TOCTOU phù hợp threat model.
- [ ] Binary/script/config/cwd/env/PATH được quản lý, hạn chế quyền ghi và không để lộ secrets.
- [ ] Process chạy với least privilege, timeout, cap stdout/stderr, quota và giới hạn concurrency.
- [ ] Error path không fallback sang shell/binary không phê duyệt.
- [ ] Có unit test cho argv structure và integration test cho hành vi thực tế của tool.
- [ ] Có kiểm thử quyền multi-tenant, resource abuse và đầu vào từ DB/worker/AI.
- [ ] Output xử lý theo ngữ cảnh trước khi trả ra HTML/template hoặc dùng với hệ thống khác.

## 24. Ghi nhớ

- **End-of-options marker `--`** giúp kết thúc parse options **trong những chương trình hỗ trợ**; nó bảo đảm dữ liệu bắt đầu bằng `-` không bị hiểu như flag ở đúng vị trí parser.
- **Vị trí là bắt buộc:** fixed flags trước marker, data operands sau marker, và tất cả là các phần tử argv riêng.
- **Không qua shell** và **dùng `--`** bảo vệ hai lớp khác nhau; không biện pháp nào thay thế biện pháp còn lại.
- Marker **không ngăn** các parser phụ, regex/script, operand `-` nghĩa là stdin, response-file, đường dẫn ngoài quyền hay quá tải tài nguyên.
- Thiết kế vững chắc cần **executable allowlist, fixed arguments, validation theo tool, authorization, least privilege, quota và test tích hợp**.
- Khi tool không hỗ trợ marker hoặc có ngữ nghĩa quá phức tạp, hãy chọn thư viện hoặc interface hẹp hơn, không giả định `--` là một “phép màu” chống injection.
