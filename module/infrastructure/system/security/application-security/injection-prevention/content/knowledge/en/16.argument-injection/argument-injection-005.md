# Argument boundary: bảo vệ ranh giới đối số khi gọi chương trình ngoài

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **argument boundary**: một giá trị đầu vào phải giữ nguyên vai trò là **một đối số** thay vì trở thành nhiều token, nhiều lệnh hay cú pháp điều khiển.
2. Phân biệt **shell injection**, **argument splitting** và **option/argument injection** trong trình phân tích tham số của chương trình đích.
3. Sử dụng Python `subprocess.run([...], shell=False)`, Node.js `execFile`/`spawn` và Java `ProcessBuilder` với danh sách đối số có cấu trúc.
4. Hiểu giới hạn của việc bảo toàn một phần tử argv: executable vẫn có thể diễn giải đối số như cờ, subcommand, file, URL, response file hoặc ngôn ngữ lệnh.
5. Thiết kế schema, allowlist, option terminator, file authorization, môi trường thực thi và giới hạn tài nguyên phù hợp với từng CLI.
6. Viết kiểm thử xác minh **executable, số phần tử, thứ tự, giá trị và ngữ nghĩa argv** cùng quyền truy cập tài nguyên.

Bài thuộc chương **Argument injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module bao quát injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, và các biện pháp tham số hóa, output encoding, kiểm thử, phòng vệ theo ngữ cảnh. Chủ đề trực tiếp là **Argument boundary**: giữ dữ liệu đúng vị trí trong quy trình tạo tiến trình, không cho đầu vào tự quyết định cú pháp hay chức năng của chương trình.

## 1. Argument boundary là gì?

Nhiều hệ điều hành và runtime cung cấp cách chạy một executable với một danh sách **arguments**. Trong mô hình POSIX thông dụng, chương trình có thể truy cập các phần tử qua `argv`:

~~~c
int main(int argc, char *argv[]) {
    // argc là số phần tử argv.
    // argv[0] thông thường là tên/cách gọi chương trình.
    // argv[1] trở đi là các đối số của lời gọi.
}
~~~

Ví dụ:

~~~text
executable: /usr/bin/grep
arguments:
  [0] "-F"
  [1] "-n"
  [2] "--"
  [3] "O'Neil Smith"
  [4] "/srv/data/public/people.txt"
~~~

Ở đây `"O'Neil Smith"` là **một phần tử**: khoảng trắng, nháy đơn hay ký tự đặc biệt trong giá trị không khiến process launcher tự tách nó thành nhiều phần tử khi API tạo process thực sự nhận argument list và không gọi shell.

Nếu ứng dụng ghép các phần lại thành một chuỗi:

~~~text
grep -F -n O'Neil Smith /srv/data/public/people.txt
~~~

rồi đưa cho shell, shell sẽ phải **phân tích cú pháp lại**: dấu nháy, khoảng trắng, substitution, redirection, pipe và các toán tử có thể thay đổi ranh giới mà lập trình viên mong muốn.

**Có hai loại ranh giới cần bảo vệ:**

- **Ranh giới vật lý:** một giá trị là một phần tử argv, không bị tách/ghép thành các đối số hoặc lệnh khác.
- **Ranh giới ngữ nghĩa:** chương trình đích phải hiểu phần tử đó là **dữ liệu thuộc một vị trí được cho phép**, không phải option/subcommand/cấu hình làm thay đổi hành vi.

Ranh giới vật lý thường được bảo vệ bằng API argv. Ranh giới ngữ nghĩa cần hiểu tài liệu CLI và các quyền nghiệp vụ.

## 2. Dataflow qua nhiều bộ diễn giải

~~~mermaid
flowchart TD
    A["HTTP / JSON / job / database"] --> B["Parser và schema validation"]
    B --> C["Server xây executable + argv cố định"]
    C --> D{"Có đưa command string qua shell?"}
    D -->|Có| E["Shell parse quotes, operators, expansion"]
    D -->|Không| F["OS process creation"]
    E --> F
    F --> G["CLI parse option, subcommand, operand"]
    G --> H{"Operand là code/DSL/URL/config?"}
    H -->|Có| I["Parser hoặc interpreter tiếp theo"]
    H -->|Không| J["Xử lý dữ liệu"]
    I --> J
    J --> K["Filesystem / network / output"]
~~~

| Ranh giới | Ý nghĩa | Phòng vệ phù hợp |
|---|---|---|
| Request → ứng dụng | JSON/query thành giá trị có kiểu | Schema, enum, giới hạn, quyền |
| Ứng dụng → shell | Chuỗi command trở thành cú pháp shell | Tránh shell; không nội suy đầu vào |
| Ứng dụng → argv | Danh sách phần tử được truyền tới process | API argument list, không join/split lại |
| argv → option parser | Một token thành option/operand | Allowlist và option terminator nếu hỗ trợ |
| Operand → parser phụ | Giá trị có thể là regex, script hoặc query | Literal mode hoặc cơ chế phòng vệ theo ngữ cảnh |
| Program → tài nguyên | Đọc/ghi file, kết nối mạng, chạy lệnh khác | Authorization, sandbox, hạn mức |

**An toàn ở một ranh giới không có nghĩa những ranh giới phía sau tự động an toàn.**

## 3. Ba kiểu lỗi có biểu hiện gần giống nhau

### 3.1 Shell command injection

~~~python
import subprocess

def search_unsafe(term):
    # SAI: shell đọc cả chuỗi, bao gồm nội dung người dùng.
    command = "grep -n " + term + " /srv/data/public/people.txt"
    return subprocess.run(command, shell=True, capture_output=True)
~~~

Ở đây `term` được đặt vào ngôn ngữ của shell. Ký tự đặc biệt có thể bị hiểu thành cú pháp thay vì dữ liệu. Không nên xem việc loại một vài dấu câu hoặc tự thêm nháy là giải pháp chung: POSIX shell, `cmd.exe` và PowerShell có ngữ pháp khác nhau.

### 3.2 Argument splitting không mong muốn

~~~python
def make_args_unsafe(term):
    # SAI: tên có khoảng trắng bị tách thành nhiều arguments.
    return ("grep -F -- " + term + " /srv/data/public/people.txt").split()
~~~

`str.split()` không hiểu đầy đủ cú pháp shell và làm mất ranh giới dữ liệu. `shlex.split` cũng không biến một command string tùy ý thành đáng tin hoặc giải quyết quyền chọn flags.

### 3.3 Option injection khi argv vẫn đúng

~~~python
def search_incomplete(term):
    # Không dùng shell, nhưng term chưa chắc được hiểu như operand.
    return subprocess.run(
        ["/usr/bin/grep", "-F", term, "/srv/data/public/people.txt"],
        shell=False,
        capture_output=True,
    )
~~~

Nếu `term` có dạng bắt đầu bằng `-`, parser của GNU grep có thể coi nó là option. Mặc dù chuỗi vẫn là **một argv duy nhất**, hành vi chương trình có thể đổi. Đây là vấn đề thuộc **cú pháp chương trình đích**, không phải shell tự tách phần tử.

| Lỗi | argv array không qua shell giải quyết? | Còn cần gì? |
|---|---|---|
| Shell hiểu `;`, `|`, substitution | Có, nếu không gọi shell ở tầng khác | Xem wrapper và interpreter lồng |
| Khoảng trắng tách một giá trị | Có, nếu không join/split lại | Unit test hình dạng argv |
| Đối số `-x` thành option | Không | `--` hoặc cơ chế CLI phù hợp |
| Dữ liệu thành biểu thức regex/script | Không | Literal mode, parser/allowlist khác |
| File ngoài quyền người dùng | Không | Resource authorization và sandbox |

## 4. Thiết kế API: nhận ý định nghiệp vụ thay vì raw arguments

Không nên phơi ra API dạng:

~~~json
{
  "binary": "grep",
  "command": "grep ...",
  "flags": ["-n"],
  "extraArgs": ["..."],
  "path": "/any/path"
}
~~~

Hãy nhận thông tin có ý nghĩa nghiệp vụ:

~~~json
{
  "fileId": "public-people",
  "term": "O'Neil Smith",
  "showLineNumber": true
}
~~~

Sau đó backend tự quyết định executable, flags và file. Ví dụ:

~~~text
program = /usr/bin/grep
args = ["-F", "-n", "--", "O'Neil Smith", SERVER_APPROVED_PATH]
~~~

Những nguyên tắc:

1. Executable là hằng số hoặc được chọn từ danh mục đáng tin; không lấy raw command từ client.
2. Mọi option/subcommand do mã nguồn tạo, theo mapping allowlist.
3. Giá trị của client chỉ xuất hiện trong slot **dữ liệu** đã xác định và có schema rõ.
4. Đường dẫn/URL/tài nguyên được backend kiểm quyền trước khi chạy.
5. Shell không được dùng trừ trường hợp thật sự cần và có giải pháp riêng được review.
6. Tool được chạy với quyền tối thiểu, giới hạn thời gian và output.

## 5. Node.js: execFile giữ mỗi đối số một phần tử

Ví dụ minh họa GNU grep trên Linux; tập file và quyền là do server quyết định:

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const FILES = Object.freeze({
  "public-people": "/srv/data/public/people.txt",
  "public-towns": "/srv/data/public/towns.txt"
});

function resolveFile(fileId, auth) {
  if (
    typeof fileId !== "string" ||
    !Object.prototype.hasOwnProperty.call(FILES, fileId)
  ) {
    throw new Error("Unknown file");
  }
  if (!auth.canReadFile(fileId)) {
    throw new Error("Forbidden file");
  }
  return FILES[fileId];
}

function buildGrepPlan(input, auth) {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) {
    throw new Error("Invalid input");
  }
  const allowedKeys = ["fileId", "term", "showLineNumber"];
  if (Object.keys(input).some((key) => !allowedKeys.includes(key))) {
    throw new Error("Unknown input field");
  }

  if (
    typeof input.term !== "string" ||
    input.term.length < 1 ||
    input.term.length > 100 ||
    input.term.includes("\u0000") ||
    /[\r\n]/.test(input.term)
  ) {
    throw new Error("Invalid term");
  }
  if (typeof input.showLineNumber !== "boolean") {
    throw new Error("Invalid showLineNumber");
  }

  const resource = resolveFile(input.fileId, auth);
  const args = ["-F"];
  if (input.showLineNumber) args.push("-n");
  args.push("--", input.term, resource);

  return { executable: "/usr/bin/grep", args };
}

async function searchFile(input, auth) {
  const plan = buildGrepPlan(input, auth);
  try {
    const { stdout } = await execFileAsync(
      plan.executable,
      plan.args,
      {
        shell: false,
        timeout: 3000,
        maxBuffer: 128 * 1024,
        windowsHide: true
      }
    );
    return stdout;
  } catch (error) {
    if (error.code === 1) return ""; // GNU grep: không có kết quả.
    throw error;
  }
}
~~~

**Tại sao ví dụ giữ đúng boundary?**

- `execFile` nhận **đường dẫn chương trình** và **array arguments** riêng. Node không nối `term` thành shell command vì `shell: false`.
- `-F` là chế độ tìm chuỗi nguyên văn do code chọn; `term` không trở thành regex.
- `--` là option terminator mà GNU grep hỗ trợ: một `term` bắt đầu bằng dấu `-` vẫn là operand.
- `showLineNumber` là boolean, không phải một flag tùy ý từ client.
- Đường dẫn file được chọn bằng resource ID sau khi kiểm quyền. `auth.canReadFile` là authorizer giả định của dự án.
- Timeout và `maxBuffer` giới hạn thời gian và bộ đệm của API, nhưng chưa bao phủ mọi hạn mức tài nguyên cấp OS.

File trong mapping phải do backend quản lý đáng tin; nếu caller khác có thể thay symlink hoặc ghi đè file trong lúc chạy, cần ràng buộc quyền filesystem/sandbox riêng.

## 6. Python: tạo argv trực tiếp bằng subprocess

~~~python
from pathlib import Path
import subprocess

FILES = {
    "public-people": Path("/srv/data/public/people.txt"),
    "public-towns": Path("/srv/data/public/towns.txt"),
}


def build_argv(file_id, term, show_line_number, auth):
    if type(file_id) is not str or file_id not in FILES:
        raise ValueError("Unknown file")
    if type(term) is not str or not 1 <= len(term) <= 100:
        raise ValueError("Invalid term")
    if any(c in term for c in ("\x00", "\r", "\n")):
        raise ValueError("Invalid term")
    if type(show_line_number) is not bool:
        raise ValueError("Invalid showLineNumber")
    if not auth.can_read_file(file_id):
        raise PermissionError("Forbidden file")

    argv = ["/usr/bin/grep", "-F"]
    if show_line_number:
        argv.append("-n")
    argv.extend(["--", term, str(FILES[file_id])])
    return argv


def search_file(file_id, term, show_line_number, auth):
    argv = build_argv(file_id, term, show_line_number, auth)
    process = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    if process.returncode == 1:  # Không có match theo GNU grep.
        return []
    if process.returncode != 0:
        raise RuntimeError("Search program failed")
    return process.stdout.splitlines()
~~~

Không gọi `" ".join(argv)` rồi đưa chuỗi sang `shell=True`, và không lấy raw `command` rồi gọi `.split()` để tạo args. Những thao tác ấy làm mất cấu trúc mà ứng dụng vừa thiết lập.

**Giới hạn:** `capture_output=True` giữ stdout/stderr trong bộ nhớ; với output không có giới hạn, cần streaming có byte budget, cơ chế hủy tiến trình và quota. Timeout không tự ngăn việc tiêu thụ bộ nhớ quá mức trong lúc chờ process.

## 7. Java: ProcessBuilder và các token tách biệt

~~~java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class SearchPlan {
    private static final Map<String, Path> FILES = Map.of(
        "public-people", Path.of("/srv/data/public/people.txt"),
        "public-towns", Path.of("/srv/data/public/towns.txt")
    );

    public static ProcessBuilder build(
            String fileId,
            String term,
            boolean showLineNumber,
            FileAuthorizer auth) {
        if (fileId == null || !FILES.containsKey(fileId)) {
            throw new IllegalArgumentException("Unknown file");
        }
        if (term == null || term.isEmpty() || term.length() > 100
                || term.indexOf('\u0000') >= 0
                || term.indexOf('\r') >= 0
                || term.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }
        if (!auth.canRead(fileId)) {
            throw new SecurityException("Forbidden file");
        }
        List<String> tokens = new ArrayList<>();
        tokens.add("/usr/bin/grep");
        tokens.add("-F");
        if (showLineNumber) tokens.add("-n");
        tokens.add("--");
        tokens.add(term);
        tokens.add(FILES.get(fileId).toString());

        ProcessBuilder builder = new ProcessBuilder(tokens);
        builder.directory(Path.of("/srv/data").toFile());
        return builder;
    }
}
~~~

`FileAuthorizer` là interface giả định cần triển khai trong ứng dụng. Mẫu chỉ tạo plan, chưa gọi `start()`: khi thực thi phải đọc stdout/stderr an toàn, kiểm soát timeout, exit code và giải phóng tài nguyên. Chỉ gọi `waitFor()` mà không đọc pipe có thể khiến tiến trình treo nếu buffer đầy.

Tránh:

~~~java
// SAI: Java lại yêu cầu một shell con phân tích chuỗi.
String command = "grep -F -- " + term + " " + filePath;
new ProcessBuilder("/bin/sh", "-c", command).start();
~~~

Ví dụ đang dành cho GNU grep trên hệ Unix; không lấy nguyên đường dẫn, flags hay quy tắc quoting này dùng cho chương trình Windows mà không kiểm tra.

## 8. Một argv nguyên vẹn chưa chắc là dữ liệu vô hại

Xem chuỗi:

~~~text
argv[3] = "--config=/tmp/tool.conf"
~~~

Ở mức process launcher, nó là **một argument**. Ở mức CLI parser, nó có thể là một **option yêu cầu nạp cấu hình**. Tương tự, `@some-file` có thể là response-file syntax, `-e` hoặc `-c` có thể kích hoạt chế độ đánh giá mã ở một số chương trình.

Do đó phải phân biệt:

| Vai trò của slot | Điều cần kiểm soát |
|---|---|
| Executable | Đường dẫn chương trình tin cậy, cố định |
| Option | Chỉ những token server cho phép |
| Option value | Giá trị có kiểu/range/enum phù hợp option |
| Subcommand | Chọn từ danh sách action được cấp quyền |
| Operand string | Một argv; chế độ literal khi cần |
| Operand file | Resource ID đã kiểm quyền và map path |
| Operand URL | Scheme/host/redirect/SSRF policy |
| Operand expression | Parser/AST hoặc binding của ngôn ngữ tiếp theo |

Không có một hàm `sanitizeArgument` chung cho mọi CLI. **Ý nghĩa từng chuỗi phụ thuộc vào executable và vị trí đối số**.

## 9. Dấu -- đóng danh sách options ở chương trình hỗ trợ

Nhiều tiện ích Unix hỗ trợ `--` để kết thúc option parsing:

~~~text
grep -F -n -- -help /srv/data/public/people.txt
~~~

Với GNU grep, `-help` nằm sau `--` được hiểu là **mẫu tìm kiếm**. Nếu thiếu terminator, một chuỗi bắt đầu bằng `-` có thể được hiểu là option.

Nhưng:

1. Không phải mọi chương trình/subcommand đều hỗ trợ `--`.
2. Một số chương trình có cú pháp đặc biệt cho operand ngay cả sau `--`.
3. Dấu `-` đơn có thể có nghĩa là stdin/stdout trong nhiều CLI, cần xem xét riêng.
4. `--` không kiểm soát quyền file, URL hoặc môi trường.
5. `--` không ngăn injection nếu ứng dụng vẫn gửi **command string qua shell**.

Phải kiểm tra tài liệu và test trên executable/version cụ thể. Không thêm `--` tùy tiện vào mọi chương trình rồi coi đó là phòng vệ hoàn chỉnh.

## 10. Ngữ nghĩa của argument phụ thuộc vị trí

Một CLI có thể có dạng:

~~~text
tool [global-options] <subcommand> [subcommand-options] <operands>
~~~

Nếu một đoạn code cho client chọn `extraArgs`:

~~~javascript
// SAI: argv array an toàn trước shell nhưng flags vẫn do client chọn.
const args = ["export", ...req.body.extraArgs, inputFile];
execFile("/opt/app/bin/report-tool", args, { shell: false }, callback);
~~~

thì client có thể tác động trực tiếp lên grammar của executable. Nên nhận action nghiệp vụ và ánh xạ:

~~~javascript
const ACTIONS = Object.freeze({
  preview: ["preview", "--format", "json"],
  exportCsv: ["export", "--format", "csv"]
});

function buildReportArgs(action, reportId) {
  if (
    typeof action !== "string" ||
    !Object.prototype.hasOwnProperty.call(ACTIONS, action)
  ) {
    throw new Error("Unsupported action");
  }
  if (
    typeof reportId !== "string" ||
    !/^[a-z][a-z0-9-]{0,39}$/.test(reportId)
  ) {
    throw new Error("Invalid report ID");
  }
  return [...ACTIONS[action], "--report-id", reportId];
}
~~~

`report-tool` và các flags chỉ là CLI **giả định** phục vụ minh họa; một triển khai thật phải tuân theo tài liệu của executable. Ngoài validation, `reportId` vẫn cần authorization; quyền `preview` và `exportCsv` có thể khác nhau.

## 11. Shell gián tiếp: chương trình được gọi lại là interpreter

Một lỗi phổ biến là gọi đúng API argv nhưng **executable chính là shell**:

~~~javascript
// SAI: Node không tự thêm shell, nhưng ứng dụng chủ động chạy shell.
execFile(
  "/bin/sh",
  ["-c", req.body.command],
  { shell: false },
  callback
);
~~~

Ở đây `req.body.command` vẫn là một argv duy nhất. Tuy nhiên, `sh -c` có hợp đồng rõ ràng: đánh giá chuỗi ấy **như mã lệnh shell**. Ranh giới đã bị vượt ở parser bên trong.

Các trường hợp tương tự cần review:

- Gọi `cmd.exe /c` hoặc PowerShell `-Command` bằng argument list.
- Truyền một chuỗi vào option `--eval`, `--execute`, `-e`, `-c` của interpreter hoặc công cụ có tính năng thực thi.
- Dùng compiler/build tool có khả năng nạp script, plugin hoặc macro.
- Dùng wrapper chạy lệnh ở host từ xa; SSH có thể chuyển phần remote command cho shell phía bên kia.
- Gửi operand đến công cụ mà operand đó được hiểu như biểu thức truy vấn, regex, template hay câu lệnh.

Luồng cần lần theo đến parser cuối:

~~~text
HTTP input
  -> một argv token
  -> option parser của chương trình
  -> interpreter bên trong
  -> file/network/database
~~~

Nếu một operand sẽ là **ngôn ngữ lệnh**, cần loại bỏ tính năng nếu không có nhu cầu. Nếu thật sự cần, phải sử dụng template/AST/parameter binding phù hợp với **ngôn ngữ ấy**, không chỉ dựa vào argv array.

## 12. Response file và config file tạo ranh giới mới

Một số tool hỗ trợ `@path` để nạp thêm arguments từ một file. Những tool khác đọc config includes, plugin definitions hoặc script paths.

~~~text
argv = ["compiler", "@options.txt"]
                         |
                         v
              compiler đọc options.txt
                         |
                         v
              parse ra thêm flags/mode
~~~

Nếu file được tạo hoặc chỉnh sửa từ nguồn không tin cậy, user có thể điều khiển **các option bổ sung** dù trong argv ban đầu chỉ có một token. Đây là một ranh giới parser thứ hai, không phải do shell tách token.

Giải pháp:

1. Không phơi response-file/config operand khi chức năng không cần.
2. Nếu cần, server xây file từ template và những lựa chọn đã allowlist.
3. File cấu hình phải do tài khoản đáng tin sở hữu; không để user khác sửa/swap symlink.
4. Không cho client chọn config path tùy ý, đặc biệt với process quyền cao.
5. Test cú pháp `@`, include, plugin và config lookup trên chính executable/version.

Với công cụ có option chạy mã, một file config chưa kiểm soát có thể dẫn tới tác động lớn hơn việc thay đổi một kết quả tìm kiếm. Cần hạn chế quyền process và môi trường mà tool có thể truy cập.

## 13. File path: giữ một argv vẫn có thể đọc sai tài nguyên

Ví dụ:

~~~python
# Không qua shell nhưng có thể đọc file ngoài quyền.
path = request_json["path"]
subprocess.run(["/usr/bin/cat", path], shell=False)
~~~

Đường dẫn ở đây là **một operand**, nhưng chương trình sẽ dùng **quyền filesystem của process**, không tự biết quyền của người gọi API. Nếu service được quyền đọc file bí mật mà client không được phép xem, tách argv không giải quyết vấn đề này.

Thiết kế ưu tiên:

~~~text
Client chỉ gửi: fileId = "public-guide"
Backend: validate ID và kiểm tenant/owner/ACL
Backend: ánh xạ ID tới file do server sở hữu
Backend: chạy tool với đúng path và quyền hạn chế
~~~

Nếu nghiệp vụ buộc phải nhận relative path, cần:

- Từ chối absolute path và dạng traversal ngoài hợp đồng.
- Resolve đường dẫn theo thư mục gốc đáng tin, kiểm tra ranh giới **path components**, không chỉ dùng string prefix.
- Xử lý symlink/hardlink, file đặc biệt, mount/UNC path tùy hệ điều hành.
- Giảm nguy cơ TOCTOU: file có thể bị thay giữa lúc kiểm tra và lúc chương trình mở.
- Ưu tiên file descriptors/handles hoặc sandbox filesystem khi cần bảo đảm chặt chẽ.

`realpath` hữu ích nhưng không tự xóa mọi race condition nếu attacker còn có thể thay thư mục hay symlink sau kiểm tra. Quyền OS và lifecycle file vẫn quan trọng.

### Dấu gạch ngang đơn là một trường hợp riêng

Trong nhiều công cụ, `-` có nghĩa là stdin hoặc stdout. Ngay cả khi đã đặt `--`, một operand có giá trị `-` vẫn có thể mang ý nghĩa đặc biệt. Nếu slot chỉ chấp nhận file từ danh mục của server, không cho client trực tiếp cung cấp `-` hoặc tùy ý thay đường dẫn.

## 14. URL là dữ liệu argv nhưng có thể gây truy cập mạng trái quyền

Một CLI tải tài nguyên có thể nhận URL làm operand. Giá trị URL vẫn là một argv duy nhất, nhưng có thể khiến backend gửi HTTP request, truy cập mạng nội bộ, dịch vụ metadata hoặc tài nguyên ngoài phạm vi.

Đây là vấn đề liên quan đến **SSRF và authorization**, không đơn thuần là argument splitting. Khi tính năng cần URL, phải kiểm soát:

1. Scheme và protocol được phép.
2. Host, port và IP đích sau DNS resolution, kể cả trường hợp redirect.
3. Dải mạng nội bộ/loopback/link-local và metadata endpoints nếu không thuộc chức năng.
4. Proxy, credentials, certificate và file-based protocols.
5. Kích thước tải về, timeout, tốc độ, số redirect và content type.
6. Quyền truy cập mạng của process trong sandbox.

Nếu chức năng chỉ cần gửi HTTP, một **HTTP client có chính sách SSRF rõ ràng** thường dễ kiểm soát hơn một CLI đa mục đích có nhiều options.

## 15. Windows: ranh giới đối số khác POSIX

Trên nhiều hệ POSIX, API cấp thấp như `execve` nhận danh sách đối số. Trên Windows, `CreateProcess` nhận command line dạng chuỗi, rồi runtime hoặc chương trình đích có thể tách nó theo quy tắc của mình. Thư viện cấp cao cố gắng biểu diễn argument list thành chuỗi phù hợp, nhưng không thể mặc định mọi native executable tuân cùng một cách quote/parse.

Vì thế:

- `cmd.exe` và PowerShell là hai ngôn ngữ khác nhau; escaping của POSIX shell không tự áp dụng.
- `.bat`/`.cmd` có thể được xử lý qua interpreter tùy thư viện và môi trường.
- Dấu nháy kép, backslash, khoảng trắng và Unicode cần test đúng runtime/CLI.
- Một số tiện ích dùng `/option` thay `--option`; có tool không hỗ trợ `--`.
- Đường dẫn UNC, drive letter, executable search path và environment đều ảnh hưởng hành vi.
- Các quy tắc shell quoting như `shlex.quote` **không phải giải pháp tổng quát cho Windows**.

Trên ứng dụng đa nền tảng, cần một bộ test riêng cho Windows và nền Unix, dùng **đúng executable thực tế** thay vì suy luận từ tên API.

## 16. Environment, PATH và current working directory

Một process không chỉ nhận argv. Nó còn nhận working directory, environment variables, standard streams, identity/quyền và file cấu hình có thể được tự tìm theo quy tắc của tool.

Không nên làm:

~~~javascript
// SAI: env/cwd do client chọn.
execFile("/opt/app/bin/report-tool", approvedArgs, {
  shell: false,
  env: req.body.env,
  cwd: req.body.cwd
}, callback);
~~~

Một chuỗi argv cố định có thể hoạt động khác nếu `PATH`, `HOME`, biến cấu hình, thư mục hiện tại hoặc plugin paths thay đổi. Trên hệ Unix, một số biến loader hay runtime ảnh hưởng cách thư viện được nạp; trên Windows có quy tắc executable/library search riêng.

Thiết kế cần:

- Chọn **absolute executable path** ở vùng có quyền file đáng tin.
- Cố định cwd trong thư mục server quản lý.
- Chỉ truyền những environment variables cần thiết; tránh thừa kế bí mật nếu child không cần.
- Không lấy `env` hay `cwd` trực tiếp từ request hoặc cấu hình do user tùy ý sửa.
- Bảo vệ config, plugin, temp và output directories khỏi người dùng có quyền thấp.
- Chạy tiến trình dưới account tối thiểu quyền.

Đường dẫn tuyệt đối không thay thế việc bảo vệ chính file binary hoặc các dependency của nó.

## 17. Dữ liệu qua stdin: ranh giới khác chứ không tự hết injection

Với văn bản lớn, JSON hoặc XML, thay vì đưa dữ liệu lên command line, có thể dùng **stdin** để giảm giới hạn độ dài argv và khả năng lộ giá trị qua process listing.

~~~text
Server:
  - chọn binary cố định
  - chọn mode/flags cố định
  - khởi tạo process không qua shell
  - gửi dữ liệu đã validate qua stdin
  - giới hạn số byte, thời gian và kết quả
~~~

Nhưng chương trình đích có thể coi stdin là **script/code**. Ví dụ một interpreter được chỉ định thực thi source code từ stdin sẽ diễn giải dữ liệu thành lệnh dù không có bất kỳ shell command string nào. Phải kiểm tra chính xác hợp đồng input của chương trình.

Khi có sẵn thư viện xử lý ảnh, file, nén, JSON hoặc HTTP với API typed, cân nhắc dùng thư viện thay process. Thay bằng thư viện không loại mọi lỗi, nhưng giảm một tầng option parser và quyền process.

## 18. Validation theo slot: không dùng một regex chung

Một yêu cầu có thể chứa:

~~~json
{
  "action": "preview",
  "reportId": "sales-q4",
  "format": "csv",
  "limit": 25
}
~~~

Mỗi trường có nhiệm vụ khác nhau:

| Trường | Kiểu/ràng buộc | Ai quyết định cú pháp CLI? |
|---|---|---|
| `action` | Enum nghiệp vụ | Server ánh xạ sang subcommand |
| `reportId` | String ID, format và quyền tài nguyên | Server đặt trong slot data |
| `format` | Enum, tương thích với action | Server chọn option và value cố định |
| `limit` | Integer trong miền cho phép | Server chọn option; đưa số đã validate |

Phải kiểm tra **tổ hợp** các trường: chẳng hạn một format có thể không được phép cho một action, hoặc một resource có quyền xem nhưng không có quyền export.

### Canonicalization và các giá trị dễ bị hiểu lại

Một query parameter `%2Dhelp` thường được URL parser giải mã thành `-help`. Kiểm tra raw URL trước parse không đảm bảo chính giá trị đưa vào argv đã được kiểm tra.

Quy trình:

1. Parse theo giao thức HTTP/JSON/form ở đúng lớp.
2. Validate kiểu cuối cùng: scalar string, boolean, integer, enum hoặc resource ID.
3. Kiểm tra length/range và những ký tự không thuộc hợp đồng, đặc biệt NUL với process arguments.
4. Không tự decode nhiều lần hoặc tự join/split dữ liệu sau validation.
5. Không ép object/array/null thành string nếu schema không cho phép.
6. Map resource ID sang đối tượng đã kiểm quyền thay vì tin raw filesystem path.

Các dấu câu có thể là dữ liệu hợp lệ. Không cần cấm dấu nháy hoặc dấu `;` trong một text operand nếu nó thực sự được giữ nguyên như dữ liệu và chương trình không diễn giải chúng như cú pháp khác.

## 19. Quyền tối thiểu và giới hạn tài nguyên

Một tool được gọi đúng argv vẫn có thể gây tác động lớn nếu process có quá nhiều quyền hoặc được phép sử dụng tài nguyên không giới hạn.

Các lớp phòng vệ nên kết hợp:

1. **Least privilege:** không chạy root/administrator nếu không có yêu cầu cụ thể.
2. **Filesystem sandbox:** chỉ mount hoặc cấp quyền đọc/ghi những file cần thiết.
3. **Network isolation:** chặn egress và các giao thức không liên quan nếu tool không cần truy cập mạng.
4. **Process resource quotas:** CPU, memory, thời gian, số tiến trình con, file descriptors và dung lượng output.
5. **Temp directory riêng:** tránh symlink swap, ghi đè output hoặc collision giữa jobs.
6. **Executable integrity:** binary và dependency ở vùng không cho người dùng không tin cậy ghi.
7. **Error handling:** phân biệt exit code nghiệp vụ với lỗi, không lộ stack trace hay path/secret trong phản hồi.
8. **Audit:** ghi action, resource ID, plan type, duration, exit code và correlation ID; không log raw secrets.

**Sandbox giảm tác động khi có lỗi, không phải lý do bỏ schema/allowlist.**

## 20. Lỗi second-order: cấu hình đã lưu trở thành arguments sau đó

Giả sử một job lấy cấu hình từ database:

~~~json
{
  "action": "exportCsv",
  "reportId": "sales-q4",
  "mode": "normal"
}
~~~

Lần lưu cấu hình có thể đã được parameterize an toàn trong SQL. Nhưng tuần sau, job đọc `action` và `mode`, rồi biến chúng thành subcommand hoặc flags của CLI. Nếu cấu hình cũ, bị sửa ngoài UI hoặc từng đến từ user, việc nó nằm trong database **không làm nó thành mã đáng tin**.

Job phải:

- Parse/validate lại theo schema hiện hành.
- Ánh xạ action/mode qua **allowlist do code định nghĩa**.
- Kiểm tra quyền report tại **thời điểm thực thi**, kể cả quyền đã bị thu hồi.
- Sinh đường dẫn output và environment từ server.
- Không dùng command string hoặc extraArgs được lưu dưới dạng raw text.
- Hạn chế deadline, output và quyền của tiến trình.

Đây là dạng *second-order argument injection* hoặc lạm dụng chức năng: dữ liệu chỉ trở thành một option/command nguy hiểm ở **lần sử dụng sau**, không nhất thiết tại lúc nhập.

## 21. So sánh với các lớp injection khác

| Tình huống | Bộ phân tích cú pháp | Bảo vệ chính |
|---|---|---|
| Shell command injection | POSIX shell, cmd, PowerShell | Không ghép command string từ input; argv có cấu trúc |
| Argument/option injection | Parser flags/subcommands của tool | Allowlist, slot validation, `--` khi hỗ trợ |
| Script qua CLI option | Interpreter bên trong executable | Không cho raw code; template/AST hoặc sandbox phù hợp |
| SQL injection | SQL parser | Prepared statement, bind values |
| XPath injection | XPath evaluator | XPath variable binding |
| NoSQL operator injection | Query object parser | Schema và operator allowlist |
| XSS ở stdout hiển thị HTML | Browser HTML/JS parser | Output encoding theo ngữ cảnh |
| Prompt injection điều khiển tool | Agent/LLM quyết định hành động | Phân quyền và policy thực thi tool ở backend |

Một argument chứa nội dung log hoặc dữ liệu từ AI có thể tiếp tục đi vào HTML, SQL hoặc một interpreter khác. Mỗi ranh giới cần cơ chế bảo vệ riêng theo ngữ pháp thực tế.

## 22. Kiểm thử argument boundary theo nhiều lớp

Đừng chỉ xác nhận endpoint trả HTTP 200 hoặc việc gọi `execFile` không ném lỗi. Cần kiểm tra **hình dạng argv** trước process creation và **ngữ nghĩa của executable** khi chạy thử.

### Ma trận kiểm thử

| Kịch bản | Đầu vào/điều kiện | Kỳ vọng |
|---|---|---|
| Tên có khoảng trắng | `"O'Neil Smith"` | Nằm trong **một** data argument |
| Chuỗi giống shell syntax | `"a;b"`, `"x|y"` | Không tách lệnh hoặc tạo pipe |
| Chuỗi có dấu nháy kép | Tên có dấu `"` | Nội dung giữ nguyên theo API/runtime hỗ trợ |
| Bắt đầu bằng dấu trừ | `"-help"` | Không trở thành option trong grep sau `--` |
| Regex metacharacters | `".*"` ở search term | `-F` tìm literal thay vì pattern |
| Command do client gửi | Trường `command` hoặc `binary` | Bị schema từ chối |
| Raw extra flags | `extraArgs`, `flags` | Không thêm token mới |
| File không có trong danh mục | ID không tồn tại | Từ chối trước khi spawn |
| File ID có thật nhưng sai quyền | Tenant/owner khác | Không chạy process |
| Object/array thay string | `term` là object/array | Validation từ chối |
| Boolean dưới dạng string | `showLineNumber = "false"` | Không tự coi là false; từ chối theo schema |
| NUL | Chuỗi chứa NUL | Từ chối trước process |
| Dấu xuống dòng | Input chứa CR/LF ngoài hợp đồng | Từ chối hoặc xử lý theo chính sách đã định |
| URL encoding | `%2Dhelp` được decode | Kiểm tra giá trị sau parse |
| Key prototype | `fileId = "constructor"` | Không lấy giá trị từ prototype mapping |
| Config/response file | Token dạng `@file` với tool có hỗ trợ | Không mở đường nạp flags tùy ý |
| Tool có parser thứ hai | Operand là biểu thức/script | Không đánh giá raw source ngoài quyền |
| Path traversal/symlink | Resource bị thay sau kiểm tra | Sandbox/policy ngăn truy cập ngoài phạm vi |
| stdout lớn | File nhiều dòng khớp | Output budget và timeout có hiệu lực |
| Chương trình treo | Process kéo dài quá deadline | Có cơ chế hủy và thu dọn |
| Windows quoting | Dấu nháy, backslash, Unicode | Đúng argument khi chạy trên OS đích |
| Job dùng cấu hình cũ | Action ngoài allowlist hiện hành | Revalidate, không phát sinh command trái phép |

### Những bất biến nên kiểm tra trực tiếp

1. **Executable** luôn là hằng số hoặc kết quả của một mapping được kiểm soát.
2. **Độ dài mảng args và thứ tự tokens** là một trong các biến thể được cho phép.
3. Giá trị của người dùng chỉ xuất hiện ở vị trí operand đã khai báo.
4. Flags và subcommands đều được chọn từ mã nguồn, không copy từ request.
5. Không có `shell: true`, `sh -c`, `cmd /c` hoặc interpreter gián tiếp nhận nguồn không tin cậy.
6. Resource path chỉ xuất phát từ ID đã kiểm quyền.
7. Mọi parser và tài nguyên phía sau đều bị kiểm soát theo ngữ cảnh.

## 23. Unit tests với Node.js: kiểm shape của argv

Ví dụ dùng `node:test` và `assert`; giả định `buildGrepPlan` ở mục 5 được import hoặc khai báo trong cùng test module. Đây là **unit tests của kế hoạch chạy process**, không thực thi lệnh:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const auth = {
  canReadFile: (id) => id === "public-people"
};

test("one value with spaces stays one argv item", () => {
  const plan = buildGrepPlan(
    {
      fileId: "public-people",
      term: "O'Neil Smith",
      showLineNumber: true
    },
    auth
  );

  assert.equal(plan.executable, "/usr/bin/grep");
  assert.deepEqual(plan.args, [
    "-F",
    "-n",
    "--",
    "O'Neil Smith",
    "/srv/data/public/people.txt"
  ]);
  assert.equal(plan.args.length, 5);
});

test("leading dash is one data operand after --", () => {
  const plan = buildGrepPlan(
    {
      fileId: "public-people",
      term: "-help",
      showLineNumber: false
    },
    auth
  );
  assert.deepEqual(plan.args, [
    "-F",
    "--",
    "-help",
    "/srv/data/public/people.txt"
  ]);
});

test("rejects extra args from caller", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-people",
        term: "alice",
        showLineNumber: false,
        extraArgs: ["--unexpected"]
      },
      auth
    ),
    /Unknown input field/
  );
});

test("rejects a file without caller permission", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-towns",
        term: "alice",
        showLineNumber: false
      },
      auth
    ),
    /Forbidden file/
  );
});

test("rejects a non-scalar search term", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-people",
        term: { value: "alice" },
        showLineNumber: false
      },
      auth
    ),
    /Invalid term/
  );
});

test("does not accept inherited mapping properties", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "constructor",
        term: "alice",
        showLineNumber: false
      },
      auth
    ),
    /Unknown file/
  );
});

test("string false does not become a boolean", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-people",
        term: "alice",
        showLineNumber: "false"
      },
      auth
    ),
    /Invalid showLineNumber/
  );
});
~~~

Chú ý: các test này mới xác nhận **bản thiết kế argv do code tạo**. Một integration test cần chạy chương trình thực tế trong môi trường cô lập để xác nhận chương trình hiểu `--`, `-F` và các giá trị tương ứng như tài liệu quy định.

### Test process launcher qua mock

Ở lớp gọi `execFile`, có thể inject một runner giả trong test để ghi nhận các arguments mà ứng dụng truyền. Cần assert rằng:

- Phương thức chạy process nhận **array** chứ không phải command string do client tạo.
- Tùy chọn `shell` là false và executable không bị thay đổi.
- Timeout và giới hạn output có giá trị theo cấu hình server, không do client quyết định.
- Không spawn process khi validation hoặc authorization thất bại.
- Không vô tình ghi stdout/stderr chứa thông tin bí mật vào API response hoặc logs.

Đừng chỉ mock để chứng minh lời gọi có `shell: false`; vẫn cần test thực tế để tìm những ranh giới option parser hoặc response-file mà mock không mô phỏng.

## 24. Integration tests với executable thật

Trong một môi trường kiểm thử được cấp phép và có quyền tối thiểu:

1. Chuẩn bị file fixture **chỉ chứa dữ liệu giả** với những dòng có dấu nháy, khoảng trắng, Unicode, chuỗi bắt đầu bằng `-` và dấu câu giống cú pháp shell.
2. Chạy chính executable/version và runtime mà sản phẩm hỗ trợ.
3. Xác minh kết quả tìm kiếm fixed string, không phát sinh thêm arguments và không làm đổi phạm vi file.
4. Gửi một file ID tồn tại nhưng không được quyền đọc: service phải từ chối **trước** khi spawn process.
5. Dùng một file có kích thước phù hợp để kiểm tra timeout và output cap; bảo đảm việc hủy tiến trình không để child job tồn dư.
6. Xem lỗi/exit code: GNU grep thường trả `0` khi có match, `1` khi không có match và giá trị lớn hơn cho lỗi; không áp dụng quy ước này cho mọi tool.
7. Thử trên từng hệ điều hành thực sự được hỗ trợ. Windows cần test quoting và kiểu executable riêng.

Không dùng đường dẫn nhạy cảm hoặc quyền administrator để mô phỏng injection. Bài kiểm thử ở đây nhằm **chứng minh giới hạn quyền và diễn giải**, không phải thực thi hành vi gây hại.

## 25. Checklist code review

1. Tác vụ có thực sự cần gọi process ngoài không, hay thư viện typed đã đáp ứng?
2. Executable có được chọn cố định từ code và có quyền file đáng tin không?
3. Có chỗ nào dùng `exec`, `system`, `shell=True`, `sh -c`, PowerShell command string hoặc `cmd /c` với input không tin cậy không?
4. Mỗi giá trị có được giữ trong **một argv** riêng thay vì join/split hay interpolated command string không?
5. Option/subcommand được sinh từ allowlist hay từ client?
6. Mỗi argument có vai trò rõ (flag, flag value, operand, file, URL, expression) không?
7. Đầu vào bắt đầu bằng dấu `-` có thể thành option không? CLI có hỗ trợ `--` tại vị trí ấy không?
8. Có response-file, config include, plugin, script, remote shell hoặc parser lồng nhau không?
9. File/path/URL có được kiểm quyền, giới hạn theo tenant/owner và bảo vệ khỏi traversal/symlink không?
10. Client có thể chỉnh executable, cwd, env, output path hoặc raw flags không?
11. Input có được validate **sau parse** với kiểu, độ dài, enum, null byte và array/object không?
12. Có thêm decoder, template hoặc parser khác sau khi validate không?
13. Process có quyền tối thiểu, giới hạn network/filesystem, timeout, CPU/RAM và output không?
14. Exit codes và lỗi có được xử lý đúng theo chương trình đích, tránh làm lộ dữ liệu trong logs không?
15. Unit test có assert chính xác executable và các phần tử argv không?
16. Integration test có sử dụng executable trên môi trường thực sự được hỗ trợ không?
17. Job đọc cấu hình đã lưu có revalidate schema và quyền resource trước khi chạy không?

## 26. Bài tập tình huống: dịch vụ xem trước và xuất báo cáo

Một hệ thống có CLI nội bộ giả định `report-tool` với hai chức năng được phép: xem trước dưới dạng JSON và xuất CSV. API nhận:

~~~json
{
  "action": "exportCsv",
  "reportId": "sales-q4",
  "limit": 50
}
~~~

Yêu cầu:

- `action` là enum `preview` hoặc `exportCsv`.
- `reportId` là resource ID; backend phải xác minh người gọi có **quyền tương ứng với action**.
- `limit` là số nguyên trong giới hạn 1–100.
- Executable là đường dẫn tuyệt đối được server cài đặt.
- Input/output paths do backend xác định; output nằm trong thư mục job riêng.
- Không cho người dùng nhập raw `command`, `flags`, `extraArgs`, `env`, `cwd` hoặc path tùy ý.

### Yêu cầu thực hành

1. Viết schema validation kiểm tra kiểu, enum, độ dài, range và unknown fields.
2. Ánh xạ mỗi action sang một **argv template cố định** và giải thích vị trí của mọi option/value.
3. Nếu `limit` được chuyển thành đối số, nêu cách số nguyên đã validate được biểu diễn thành token ở **slot dữ liệu**.
4. Xây process plan (`executable`, `args`, `cwd`, `env`, timeout và output cap) mà client không thể thay cấu trúc.
5. Thiết kế cơ chế cấp quyền trên report và sandbox của job; ngăn ghi output ra ngoài vùng cho phép.
6. Tạo test với ID có khoảng trắng/giá trị không hợp lệ, action ngoài allowlist, số quá lớn, extraArgs và report thuộc tenant khác.
7. Thử tích hợp với CLI thật để chứng minh argv được hiểu đúng và không phát sinh tác động ngoài hợp đồng.
8. Mô tả việc kiểm tra lại quyền nếu job được xếp hàng vài giờ sau request và người dùng đã bị thu hồi quyền xuất.

### Câu hỏi mở rộng

Giả sử `report-tool` được thay bằng một executable có option `--expression` dùng ngôn ngữ truy vấn tự định nghĩa. Việc đưa biểu thức của client thành **một** argv có đủ bảo vệ không? Hãy chỉ ra **parser mới** và phương án tạo biểu thức từ AST/allowlist hoặc dùng binding theo API công cụ.

Một đáp án tốt phải chỉ rõ **ranh giới vật lý**, **ranh giới ngữ nghĩa**, **nguồn quyết định quyền**, và **bằng chứng kiểm thử** của từng lớp.

## 27. Câu hỏi tự kiểm tra

1. Một `argv` là gì? Vì sao `"O'Neil Smith"` phải giữ thành một phần tử?
2. Điểm khác giữa command string và danh sách args là gì?
3. Vì sao `command.split()` có thể làm thay đổi ranh giới giá trị?
4. `shell=False` có ngăn chương trình coi `-help` là option không?
5. Dấu `--` làm gì với GNU grep, và vì sao không bảo đảm tương tự ở mọi CLI?
6. Một response-file token `@file` có thể làm xuất hiện những đối số mới như thế nào?
7. Vì sao `execFile("/bin/sh", ["-c", userInput])` vẫn nguy hiểm?
8. Truyền URL trong một argv duy nhất có tự phòng SSRF không?
9. Resource ID hợp lệ về format có chứng minh quyền đọc tài nguyên đó không?
10. Khi request có `action=exportCsv`, ai được quyết định subcommand và flags?
11. Tại sao environment và working directory có thể làm cùng argv tạo tác động khác?
12. Vì sao không dùng nguyên POSIX shell quoting cho mọi chương trình Windows?
13. Chuyển một script từ argv sang stdin có khiến nó trở thành dữ liệu bình thường không?
14. Tại sao cấu hình lấy từ database vẫn cần được allowlist trước khi tạo argv?
15. Unit test và integration test cần xác nhận những khía cạnh khác nhau nào?
16. Thế nào là bằng chứng rằng user không thể thêm option, chọn file sai quyền hoặc mở một interpreter mới?

## Kết luận

**Argument boundary** là ranh giới giữa **giá trị dữ liệu**, **các phần tử argv** và **cú pháp điều khiển** của những chương trình/phần mềm tiếp theo. Khi có thể, hãy tránh shell, truyền executable và danh sách args rõ ràng và giữ mỗi giá trị ở đúng slot; không join/split lại thành command string. Nhưng cần nhớ rằng **một argv nguyên vẹn chưa chắc là dữ liệu vô hại**: CLI có thể hiểu nó như option, response file, URL, config hoặc source code cho parser khác. Phòng vệ đầy đủ cần schema validation, allowlist theo ngữ nghĩa, option terminator đúng chương trình, phân quyền file/URL, quyền tối thiểu, sandbox và kiểm thử trên executable thật. An toàn không chỉ là giữ đúng ranh giới khi tạo process mà còn là giữ **quyền quyết định cú pháp và hành động ở phía backend trong toàn bộ luồng xử lý**.
