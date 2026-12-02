# Allowlist argument type — giới hạn kiểu đối số được phép truyền cho chương trình con

> **Chương:** Argument injection  
> **Bài học:** Allowlist argument type  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **shell command injection** với **argument/option injection**: tránh shell chưa đủ nếu chính chương trình đích hiểu dữ liệu như cờ, subcommand hoặc script.
2. Xác định hợp đồng **kiểu đối số**: enum, boolean, integer, literal string, resource ID, đường dẫn được phê duyệt, URL và các cấu trúc phức tạp.
3. Dùng **allowlist và mapping phía server** thay cho nhận raw command, raw argv, option hoặc biểu thức lệnh từ client.
4. Hiểu ý nghĩa và giới hạn của `--`, `-e`, các argument bắt đầu bằng dấu `-`, response files và ngôn ngữ nhúng trong một argument.
5. Viết builder CLI an toàn trong Python, Node.js, Java và Go, kết hợp executable tuyệt đối, argv tách biệt, working directory và quyền tối thiểu.
6. Xây dựng unit test, integration test và checklist bảo vệ khỏi sai kiểu, vượt quyền, tác động ngoài ý định và lạm dụng tài nguyên.

## 1. Argument injection là gì?

Khi ứng dụng cần gọi một chương trình khác, nó cung cấp **đường dẫn executable** và một danh sách các **đối số dòng lệnh** (arguments, thường biểu diễn là `argv`). Ở những chương trình kiểu UNIX, ví dụ:

```text
Executable: /usr/bin/grep
argv:
  -F
  -m
  20
  -e
  timeout
  --
  /srv/reports/daily.log
```

Các phần tử khác nhau mang ý nghĩa khác nhau:

- `-F`: chọn so khớp chuỗi cố định theo ngữ nghĩa GNU grep.
- `-m` và `20`: đặt giới hạn số dòng khớp.
- `-e` và `timeout`: xác định một pattern tìm kiếm.
- `--`: kết thúc phần option theo quy tắc được công cụ hỗ trợ.
- `/srv/reports/daily.log`: file được đọc.

**Argument injection** xảy ra khi dữ liệu không tin cậy được đưa vào argv theo cách khiến parser của chương trình con diễn giải nó thành **chỉ thị ngoài ý định**: option, mode, tên file, config, output path, subcommand, script hoặc một loại biểu thức điều khiển khác.

Điểm quan trọng: vấn đề vẫn có thể tồn tại khi ứng dụng **không dùng shell**. Chẳng hạn:

```python
# shell=False nhưng option do client quyết định.
subprocess.run(
    ["/usr/bin/some-tool", request_json["option"]],
    shell=False,
)
```

`shell=False` tránh cách shell phân tích một chuỗi lệnh theo một lớp cú pháp; nó không vô hiệu hóa **parser argument của `some-tool`**.

### So sánh ba loại interpreter

| Interpreter | Input có thể trở thành | Biện pháp chính |
| --- | --- | --- |
| Shell | Chương trình, pipeline, redirect, substitution | Tránh shell khi không cần; dùng argv có cấu trúc |
| CLI parser | Option, flag, subcommand, đường dẫn cấu hình, argument mode | Map giá trị theo **kiểu đối số được phép** |
| Parser bên trong option | Regex, script, template, expression, URL, config | API chuyên dụng hoặc validation/binding đúng ngữ nghĩa của tool |

Để bảo vệ toàn bộ luồng, phải biết **chương trình con thực sự diễn giải từng argument như thế nào**.

## 2. Quy tắc trung tâm: người dùng chọn nghiệp vụ, server chọn cú pháp

Thay vì cho request chứa raw argv:

```json
{
  "command": "/usr/bin/tool",
  "args": ["--input", "x", "--output", "y"],
  "cwd": "/tmp/custom"
}
```

API cho người dùng thường nên nhận ý định có kiểu:

```json
{
  "report": "daily",
  "needle": "timeout",
  "caseSensitive": false,
  "maxLines": 20
}
```

Server tự quyết định executable, subcommand, option, đường dẫn input và output.

```mermaid
flowchart TD
    A[Request: enum / bool / integer / text] --> B[Schema validation]
    B --> C[Authorization]
    C --> D[Map từng kiểu sang dữ liệu hoặc hằng số]
    D --> E[argv: executable cố định + fixed flags + values]
    E --> F[Child process có quyền và giới hạn]
    G[Request: raw command / flags / cwd] --> H[Từ chối ngoài hợp đồng]
```

Một khóa `report=daily` chỉ được phép chọn báo cáo daily, không được biến thành tên file hoặc cờ CLI tùy ý. Một giá trị `needle=--help` **có thể vẫn là văn bản hợp lệ**, nếu được đưa đúng vị trí dữ liệu và chương trình đích cho phép phân biệt dữ liệu với option.

**Allowlist argument type** có nghĩa là giới hạn cả **loại dữ liệu** và **vai trò của nó tại đúng vị trí argv**, không chỉ giới hạn ký tự trong một chuỗi.

## 3. Thiết kế argument contract trước khi viết code

| Kiểu | Input được phép | Cách dựng argv | Nguy cơ cần tránh |
| --- | --- | --- | --- |
| Enum | `mode=literal` | Map sang cờ cố định `-F` | Input thành raw `--eval` hoặc `--config` |
| Boolean | `caseSensitive=false` | Quyết định thêm cờ `-i` | Chuỗi `"false"` bị ép thành true |
| Integer | `maxLines=20` | Kiểm tra 1–20, serialize `"20"` | Giá trị âm/quá lớn, string chứa option |
| Resource ID | `report=daily` | Map sang file được cấp quyền | Path traversal, file khác tenant |
| Literal text | `needle=error` | Truyền như một value, đúng parser CLI | Regex/script/option nếu sai vị trí |
| URL/target | `destination=partnerA` | Map sang endpoint đã phê duyệt | SSRF, redirect, rò credential |
| Sort/field | `sort=created` | Map sang hằng số do server quản lý | Nhận raw expression/field |
| Output format | `format=pdf` | Map sang option cố định | Client tự chọn raw output path |
| Config/script | `profile=standard` | Chọn config hoặc script được triển khai | `@file`, `--plugin`, `--script` tùy ý |

Nếu một đối số có thể là **script hoặc DSL**, không được coi nó là "string vô hại" chỉ vì nó có kiểu string trong JSON. Phải xem tiếp **ngữ pháp mà tool đích áp dụng cho nội dung string**.

## 4. Anti-pattern: giao thẳng mảng argument cho client

```python
# KHÔNG AN TOÀN cho một endpoint chỉ phục vụ xuất báo cáo.
def execute_request(payload):
    args = payload["args"]
    return subprocess.run(
        ["/usr/local/bin/report-tool", *args],
        shell=False,
    )
```

Trong thiết kế này, client được quyết định những option mà `report-tool` nhận. Kể cả khi không có dấu `;` hoặc `&&`, một cờ hợp lệ của chương trình vẫn có thể:

- Đổi loại thao tác từ đọc sang sửa/xóa.
- Chọn config, template, plugin hoặc script khác.
- Đọc file từ một vị trí ngoài quyền.
- Ghi output đè lên một đường dẫn bất ngờ.
- Gửi dữ liệu tới một host khác.
- Thay mức tiêu thụ CPU, bộ nhớ hoặc số process.
- Chọn subcommand mà API không được phép cung cấp.

Không giải quyết bằng việc xóa vài ký tự khỏi `args`; phải **giảm quyền lựa chọn của API** về đúng những tính năng nghiệp vụ cần có.

## 5. Enum và flag: chỉ sinh hằng số đã được phê duyệt

Enum là cách thể hiện lựa chọn rõ ràng:

```python
MODE_FLAGS = {
    "literal": ["-F"],
    "lineNumber": ["-F", "-n"],
}

mode = payload.get("mode", "literal")
if not isinstance(mode, str) or mode not in MODE_FLAGS:
    raise ValueError("mode không được hỗ trợ")

flags = MODE_FLAGS[mode]
argv = ["/usr/bin/grep", *flags]
```

Client gửi `lineNumber`; backend tự thêm `-n`. Một chuỗi như `--color=always` không thể trở thành option mới vì nó không phải khóa được map.

### Không nhận map do client định nghĩa

```python
# Vẫn không an toàn nếu chính client cung cấp value trong map.
mapping = payload["allowedFlags"]
flags = mapping[payload["mode"]]
```

Một allowlist chỉ có ý nghĩa khi **những giá trị có thể trở thành cú pháp** được quản lý bởi code/config có review và quyền ghi đáng tin. Một map lấy nguyên từ request không tạo ra ranh giới bảo mật.

### Mỗi hành động khác quyền nên có builder riêng

Nếu một công cụ có subcommand `export` và `delete`, đừng thêm tham số `operation` tự do vào cùng endpoint của người dùng. Tạo hành động riêng với authorization, builder và test riêng khi nghiệp vụ thật sự cần.

## 6. Boolean: buộc đúng kiểu trước khi bật cờ

Một API nhận boolean thật:

```json
{"caseSensitive": false}
```

Không nên cho chuỗi `"false"`, `"0"` hoặc object tự chuyển thành boolean bằng truthiness.

```python
case_sensitive = payload.get("caseSensitive", True)
if type(case_sensitive) is not bool:
    raise ValueError("caseSensitive phải là boolean")

argv = ["/usr/bin/grep", "-F"]
if not case_sensitive:
    argv.append("-i")  # Cờ cố định.
```

Trong Python, `bool` là lớp con của `int`, vì vậy nếu một field thực sự cần số nguyên, kiểm tra `type(value) is int` sẽ tránh vô tình coi `True` là số 1.

Chỉ thêm hoặc bỏ **cờ đã được định nghĩa trước**. Đừng lấy một "giá trị boolean" rồi dùng nó như tên option hoặc một đoạn command string.

## 7. Integer: parse, giới hạn, serialize lại

Các tool thường nhận số dòng, kích thước batch, số luồng, timeout, quality hay độ ưu tiên. Khi nhận một số từ JSON:

```python
def parse_max_lines(value: object) -> int:
    if type(value) is not int or not (1 <= value <= 20):
        raise ValueError("maxLines phải là số nguyên từ 1 đến 20")
    return value

max_lines = parse_max_lines(payload.get("maxLines", 20))
argv.extend(["-m", str(max_lines)])
```

Điều này bảo đảm giá trị số được tạo từ **integer đã kiểm tra**, không phải raw string kiểu `"20 --config=other"`.

### Số âm và dấu gạch đầu

Một giá trị âm có thể hợp lệ trong vài chương trình, nhưng argument bắt đầu bằng `-` có nguy cơ bị parser hiểu là option. Nếu nghiệp vụ cần số âm:

1. Parse thành số với kiểu chuẩn.
2. Kiểm tra khoảng và đơn vị.
3. Dùng cách biểu diễn option/value **được tài liệu công cụ cho phép**.
4. Kiểm thử trên phiên bản tool thật.

Không chặn dấu gạch đầu một cách máy móc cho mọi loại dữ liệu; một tên người dùng hoặc chuỗi tìm kiếm literal có thể hợp lệ dù bắt đầu bằng `-`. Vai trò **option hay value** phải được quyết định bởi builder.

### Đặt rõ đơn vị

`timeoutSeconds`, `maxRows` và `qualityPercent` có nghĩa rõ hơn một trường `value` chung. Đừng để người gọi tự gửi chuỗi đơn vị như `"2G"`, `"15ms"`, `"20%"` nếu parser tool có cú pháp suffix chưa được thiết kế trong hợp đồng.

## 8. Literal text: một argument vẫn có thể là ngôn ngữ

Một argument `needle` trong grep có thể là regex hoặc literal tùy cờ. Một argument `expression` trong tool khác có thể là script hay template.

Để cung cấp tính năng "tìm chuỗi nguyên văn", dùng chế độ cố định:

```python
needle = payload["needle"]
if not isinstance(needle, str) or not (1 <= len(needle) <= 80):
    raise ValueError("needle không hợp lệ")

if any(c in needle for c in ("\r", "\n", "\x00")):
    raise ValueError("needle phải là chuỗi một dòng")

argv += ["-F", "-e", needle]
```

Trong GNU grep, `-F` chọn so khớp fixed strings; `-e` cho biết argument tiếp theo là pattern, giúp một chuỗi như `--help` hoặc `-n` được xử lý ở vị trí dữ liệu.

**Tại sao từ chối newline?** Với grep, dấu xuống dòng trong pattern có thể ngăn cách nhiều pattern. Nếu hợp đồng chỉ cho một chuỗi một dòng, phải kiểm tra trường hợp này. Đây là **validation theo ngữ nghĩa của grep**, không phải quy tắc chung cấm newline ở mọi CLI.

Nếu ứng dụng thật sự cần regex do người dùng viết, cần một tính năng riêng: giới hạn ngữ pháp, kích thước pattern, dữ liệu được phép xem, chi phí CPU và timeout. `shell=False` không tự làm một regex độc hại thành vô hại.

## 9. Resource ID và file path: map thay vì nhận raw filename

Người dùng thường chỉ cần chọn một báo cáo theo **khóa nghiệp vụ**:

```python
from pathlib import Path

REPORT_PATHS = {
    "daily": Path("/srv/app/reports/daily.log"),
    "weekly": Path("/srv/app/reports/weekly.log"),
}

def select_report(report_key: object, principal) -> Path:
    if not isinstance(report_key, str):
        raise ValueError("report phải là chuỗi")
    path = REPORT_PATHS.get(report_key)
    if path is None:
        raise ValueError("Loại báo cáo không hợp lệ")
    if not principal.can_read_report(report_key):
        raise PermissionError("Không được xem báo cáo")
    return path
```

So với việc nhận raw path, mapping này:

- Chặn các giá trị `../../private` và đường dẫn tuyệt đối không thuộc chức năng.
- Tránh vô tình đưa tên file bắt đầu `-` vào vị trí option.
- Duy trì khả năng đổi cấu trúc filesystem mà không thay API.
- Tạo vị trí rõ ràng để thực hiện **authorization theo resource**.

**Giới hạn:** path đã được map vẫn có thể là symlink do một bên có quyền ghi thay đổi. Directory ownership, permissions, mount policy, symlink và race **time-of-check/time-of-use** cần được bảo vệ riêng. CWD cố định không phải sandbox filesystem.

## 10. Dấu `--` và cách phân biệt option với dữ liệu

Nhiều công cụ POSIX/GNU nhận `--` để kết thúc danh sách option:

```text
grep -F -e "--status" -- /srv/app/reports/daily.log
```

Trong lệnh minh họa:

- `--status` sau `-e` là **pattern**.
- `--` ngăn các argument tiếp theo bị grep hiểu thành option.
- File path do server chọn, không được lấy trực tiếp từ request.

Nhưng **`--` không phải cơ chế chống injection phổ quát**:

1. Không phải CLI nào cũng hỗ trợ `--`.
2. Subcommand có thể có parser option riêng.
3. Nhiều tool vẫn diễn giải positional arguments thành path, URL, script, expression hoặc cấu hình.
4. Một argument như `@params.txt` có thể là **response file** ở một số công cụ.
5. Thứ tự option và operand có thể thay đổi hành vi giữa các công cụ.

Nếu không biết chính xác CLI đích hỗ trợ `--` ở đâu, không nên giả định một dấu `--` đặt tùy ý sẽ bảo vệ được mọi argument.

## 11. Response file, config, plugin và biểu thức nhúng

Một số chương trình hiểu một argument dạng `@file` là yêu cầu đọc thêm **response file** chứa những option khác. Những chương trình khác có các cờ như `--config`, `--plugin`, `--script`, `--template` hoặc `--output`.

Khi input không tin cậy kiểm soát những đối số này, chương trình có thể:

- Đọc cấu hình do người dùng có thể thay thế.
- Tải plugin/script từ vị trí không được phê duyệt.
- Thay output path hoặc ghi đè file.
- Bật một chế độ tiêu thụ tài nguyên lớn.
- Sử dụng proxy, credential file hoặc network endpoint khác.
- Chuyển dữ liệu sang một interpreter thứ hai.

Đừng cho client gửi raw path tới config hoặc script nếu tính năng chỉ cần chọn `profile=standard`. Hãy map profile sang **config cố định do deployment quản lý**.

**Không phải mọi chương trình đều hỗ trợ `@file`**, và những option cùng tên có thể có ý nghĩa khác nhau. Phòng vệ phải dựa trên **tài liệu và kiểm thử của đúng executable**, không dựa vào blacklist khái quát.

## 12. Executable, CWD và environment cũng phải thuộc quyền server

Ngay cả khi các argument được kiểm soát, lệnh vẫn có thể chạy sai chương trình hoặc đọc file khác nếu execution context không đáng tin.

| Thành phần | Biện pháp |
| --- | --- |
| Executable | Đường dẫn tuyệt đối tới binary được triển khai và bảo vệ quyền ghi |
| CWD | Thư mục server chọn, tuyệt đối hoặc job directory cấp phát có kiểm soát |
| PATH | Không tìm binary từ path do client quyết định |
| HOME/config | Kiểm soát nơi tool tìm cấu hình và plugin |
| Temp dir | Directory riêng, quyền và cleanup phù hợp |
| OS user/token | Quyền đọc/ghi tối thiểu |
| Output | Giới hạn byte, xử lý stderr/exit code, không tiết lộ thông tin nhạy cảm |
| Time/resource | Timeout, quota CPU/RAM, giới hạn số process/concurrency |

Không dùng `os.chdir` trong web server đa request để "đặt CWD tạm thời": thay CWD của **toàn tiến trình** có thể gây race với request khác. Truyền `cwd` **cho riêng child process** qua API tạo tiến trình.

Cần lưu ý rằng một công cụ có thể tự mở file cấu hình theo CWD, HOME hoặc plugin path; cố định executable không đồng nghĩa cố định **mọi nguồn điều khiển hành vi**.

## 13. Python: builder hoàn chỉnh với allowlist type

Ví dụ minh họa tính năng tìm chuỗi literal trong báo cáo. Giả định deployment là môi trường tương thích GNU grep.

```python
from pathlib import Path
import subprocess

GREP = "/usr/bin/grep"
REPORTS = {
    "daily": Path("/srv/app/reports/daily.log"),
    "weekly": Path("/srv/app/reports/weekly.log"),
}

def build_search_argv(payload: object, principal) -> list[str]:
    expected = {"report", "needle", "caseSensitive", "maxLines"}
    if not isinstance(payload, dict) or set(payload) != expected:
        raise ValueError("Body không đúng schema")

    report = payload["report"]
    needle = payload["needle"]
    case_sensitive = payload["caseSensitive"]
    max_lines = payload["maxLines"]

    if not isinstance(report, str) or report not in REPORTS:
        raise ValueError("Report không hợp lệ")
    if not isinstance(needle, str) or not (1 <= len(needle) <= 80):
        raise ValueError("Chuỗi tìm kiếm không hợp lệ")
    if any(c in needle for c in ("\r", "\n", "\x00")):
        raise ValueError("Chuỗi tìm kiếm phải nằm trên một dòng")
    if type(case_sensitive) is not bool:
        raise ValueError("caseSensitive phải là boolean")
    if type(max_lines) is not int or not (1 <= max_lines <= 20):
        raise ValueError("maxLines phải từ 1 đến 20")

    if not principal.can_read_report(report):
        raise PermissionError("Không có quyền xem báo cáo")

    args = [GREP, "-F", "-m", str(max_lines)]
    if not case_sensitive:
        args.append("-i")
    args.extend(["-e", needle, "--", str(REPORTS[report])])
    return args

def search_report(payload: object, principal) -> list[str]:
    argv = build_search_argv(payload, principal)

    result = subprocess.run(
        argv,
        shell=False,
        cwd="/srv/app/reports",
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=3,
        check=False,
    )

    if result.returncode == 1:
        return []  # GNU grep không có dòng khớp.
    if result.returncode != 0:
        raise RuntimeError("Không thể xử lý báo cáo")

    return result.stdout.splitlines()
```

**Các bất biến có thể kiểm tra:**

- Không có `command`, `flags`, `cwd`, `env`, raw argv trong hợp đồng API.
- `report` là enum và được kiểm tra quyền trước khi spawn.
- `needle` là string literal một dòng; `-F` và `-e` do server chọn.
- `caseSensitive` chỉ quyết định thêm `-i`; `maxLines` là số nguyên 1–20.
- Đường dẫn file, executable, CWD và environment không do request quyết định.
- `shell=False` ngăn shell trực tiếp diễn giải toàn bộ argv.

**Giới hạn quan trọng:** `-m 20` giới hạn **số dòng khớp**, không giới hạn **số byte output**; một dòng có thể rất lớn. `capture_output=True` gom output vào RAM. Production cần áp hạn mức kích thước file/dòng hoặc stream/pipe reader có **byte cap** và cleanup khi timeout. Cũng phải bảo vệ quyền filesystem và không để symlink thay file sau khi xác định đường dẫn.

Nếu chức năng chỉ là đọc file và tìm kiếm literal, cân nhắc dùng API file/string của ngôn ngữ thay cho tiến trình ngoài: **loại bỏ CLI interpreter thường an toàn hơn cố bảo vệ một bề mặt không cần thiết**.

## 14. Node.js: spawn với Map, boolean và chuỗi literal

```javascript
import { spawn } from "node:child_process";

const REPORTS = new Map([
  ["daily", "/srv/app/reports/daily.log"],
  ["weekly", "/srv/app/reports/weekly.log"]
]);

function buildArgs(input, principal) {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("Body sai kiểu");
  }

  const keys = Object.keys(input).sort().join(",");
  if (keys !== "caseSensitive,maxLines,needle,report") {
    throw new Error("Body sai schema");
  }

  if (
    typeof input.report !== "string" ||
    !REPORTS.has(input.report) ||
    typeof input.needle !== "string" ||
    input.needle.length < 1 ||
    input.needle.length > 80 ||
    /[\r\n\u0000]/.test(input.needle) ||
    typeof input.caseSensitive !== "boolean" ||
    !Number.isInteger(input.maxLines) ||
    input.maxLines < 1 ||
    input.maxLines > 20
  ) {
    throw new Error("Input không hợp lệ");
  }

  if (!principal.canReadReport(input.report)) {
    throw new Error("Không có quyền");
  }

  const args = ["-F", "-m", String(input.maxLines)];
  if (!input.caseSensitive) args.push("-i");
  args.push("-e", input.needle, "--", REPORTS.get(input.report));
  return args;
}

function spawnSearch(input, principal) {
  return spawn("/usr/bin/grep", buildArgs(input, principal), {
    cwd: "/srv/app/reports",
    shell: false,
    env: { PATH: "/usr/bin:/bin", LANG: "C" },
    stdio: ["ignore", "pipe", "pipe"],
    timeout: 3000
  });
}
```

`Map` giới hạn lựa chọn report vào những key cụ thể, tránh nhiều trường hợp bất ngờ khi dùng plain-object lookup cho key không tin cậy.

Đoạn này tập trung vào **dựng argv**, chưa bao gồm handler `error`/`close`, phân loại grep exit code, giới hạn tổng byte stdout/stderr hoặc hủy child/process tree khi timeout. Phải bổ sung trước khi dùng trong hệ thống production.

## 15. Java: DTO có kiểu và ProcessBuilder

Thay vì để client gửi `List<String> args`, parse request thành DTO:

```java
public record SearchRequest(
    String report,
    String needle,
    Boolean caseSensitive,
    Integer maxLines
) {}
```

Builder:

```java
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class SearchCommand {
    private static final Map<String, String> REPORTS = Map.of(
        "daily", "/srv/app/reports/daily.log",
        "weekly", "/srv/app/reports/weekly.log"
    );

    public static ProcessBuilder build(
            SearchRequest req, ReportPermissions permissions) {
        if (req == null || req.report() == null ||
                req.needle() == null || req.caseSensitive() == null ||
                req.maxLines() == null) {
            throw new IllegalArgumentException("Thiếu input");
        }

        String path = REPORTS.get(req.report());
        String needle = req.needle();

        if (path == null ||
                needle.isEmpty() || needle.length() > 80 ||
                needle.indexOf('\r') >= 0 ||
                needle.indexOf('\n') >= 0 ||
                needle.indexOf('\0') >= 0 ||
                req.maxLines() < 1 || req.maxLines() > 20) {
            throw new IllegalArgumentException("Input không hợp lệ");
        }

        if (!permissions.canRead(req.report())) {
            throw new SecurityException("Không có quyền");
        }

        List<String> args = new ArrayList<>();
        args.add("/usr/bin/grep");
        args.add("-F");
        args.add("-m");
        args.add(Integer.toString(req.maxLines()));
        if (!req.caseSensitive()) args.add("-i");
        args.add("-e");
        args.add(needle);
        args.add("--");
        args.add(path);

        ProcessBuilder pb = new ProcessBuilder(args);
        pb.directory(new File("/srv/app/reports"));
        return pb;
    }
}
```

`ReportPermissions` là interface minh họa phải được ứng dụng triển khai. Code chỉ dựng `ProcessBuilder`; tầng thực thi cần quản lý timeout, environment, output streams, exit status và cleanup.

**Không dùng** `new ProcessBuilder("sh", "-c", rawCommandWithInput)` trong một tính năng chỉ cần tìm chuỗi hoặc xuất báo cáo. Nhưng cũng không ngộ nhận rằng `ProcessBuilder` tự chặn option injection: an toàn dựa trên **hợp đồng builder và parser của tool đích**.

## 16. Go: struct có kiểu và exec.CommandContext

```go
package reportsearch

import (
    "context"
    "errors"
    "os/exec"
    "strconv"
    "strings"
    "time"
)

type Request struct {
    Report        string
    Needle        string
    CaseSensitive bool
    MaxLines      int
}

func BuildArgs(req Request) ([]string, error) {
    files := map[string]string{
        "daily":  "/srv/app/reports/daily.log",
        "weekly": "/srv/app/reports/weekly.log",
    }

    filename, ok := files[req.Report]
    if !ok || len(req.Needle) < 1 || len(req.Needle) > 80 ||
        strings.ContainsAny(req.Needle, "\r\n\x00") ||
        req.MaxLines < 1 || req.MaxLines > 20 {
        return nil, errors.New("input khong hop le")
    }

    // Authorization phải được kiểm tra ở tầng gọi trước khi chạy.
    args := []string{"-F", "-m", strconv.Itoa(req.MaxLines)}
    if !req.CaseSensitive {
        args = append(args, "-i")
    }
    args = append(args, "-e", req.Needle, "--", filename)
    return args, nil
}

func RunSearch(ctx context.Context, req Request) ([]byte, error) {
    args, err := BuildArgs(req)
    if err != nil {
        return nil, err
    }

    ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
    defer cancel()

    cmd := exec.CommandContext(ctx, "/usr/bin/grep", args...)
    cmd.Dir = "/srv/app/reports"
    cmd.Env = []string{"PATH=/usr/bin:/bin", "LANG=C"}
    return cmd.Output()
}
```

Đây là mã minh họa tập trung vào build argv; ứng dụng thật phải xử lý grep exit code 1 như "không có kết quả", áp byte cap thay vì gom output không giới hạn, và kiểm soát quyền của principal. `exec.CommandContext` không gọi shell để diễn giải request, nhưng tool vẫn áp dụng quy tắc option của nó.

## 17. URL và network target: một argument vẫn có thể gây SSRF

Một công cụ tải dữ liệu có thể nhận URL trong argv. Nếu client điều khiển URL tự do, tool có thể truy cập host, protocol, redirect hoặc tài nguyên không được phép, dù URL nằm trong **một** argument.

Ưu tiên:

```text
destinationKey=partnerA
        ↓
server map sang URL HTTPS/host được phê duyệt
        ↓
tool được gọi với đích đó
```

Nếu nghiệp vụ cho nhập URL, cần kiểm tra qua URL parser và chính sách egress: scheme, host, port, DNS/address resolution, redirects, mạng nội bộ, timeout, dung lượng response và credential handling. Regex như `startsWith("https://")` không đủ làm chính sách SSRF.

Đây là hai lớp khác nhau: **allowlist argument type** giới hạn cú pháp CLI; **SSRF defense** giới hạn **nơi một argument URL được phép tác động**.

## 18. Đối số kiểu script, regex, query hoặc template

Một chương trình có thể cung cấp:

```text
tool --expression EXPR
tool --script SCRIPT
tool --template TEMPLATE
```

Các giá trị `EXPR`, `SCRIPT` hoặc `TEMPLATE` có thể được diễn giải bởi **interpreter thứ hai**. Một argv element không thể tách thành token shell mới nhưng vẫn có thể là **một chương trình hoàn chỉnh** theo ngữ pháp công cụ.

Biện pháp:

1. Không mở tính năng raw expression/script nếu nghiệp vụ chỉ cần một hành động cố định.
2. Chọn query, template, script từ **allowlist do server quản lý**.
3. Nếu cần các tham số bên trong expression, dùng API variable binding hoặc typed builder của engine.
4. Giới hạn quyền file/network, dữ liệu được truy cập, CPU/memory/time và side effects.
5. Với tính năng thực sự cho phép chạy mã, thiết kế sandbox và authorization riêng.

Không lấy `-e` của grep rồi giả định option `-e` trên một chương trình khác cũng có nghĩa "literal pattern". **Tên cờ giống nhau không bảo đảm ngữ nghĩa giống nhau**.

## 19. File path, symlink và giới hạn của working directory

File path đã map cũng cần bảo vệ:

- Directory chứa file có cho người dùng khác thay thế hay không?
- Symlink có trỏ ra ngoài vùng dữ liệu được phép?
- Có race giữa kiểm tra `resolve()` và lúc tool mở file?
- Công cụ có tự nạp config/plugin ở CWD hoặc HOME?
- Tài khoản hệ điều hành có quyền đọc dữ liệu nhạy cảm hơn yêu cầu?
- File output có thể bị ghi đè bởi job khác hoặc tenant khác?

Một `cwd` cố định chỉ xác định **gốc cho đường dẫn tương đối**. Nó không ngăn đường dẫn tuyệt đối hoặc `..` nếu công cụ có quyền và cho phép. Cũng không phải sandbox filesystem.

Với file nhạy cảm, nên cấp **resource ID**, xác định quyền trước, bảo vệ directory và process identity; cân nhắc filesystem isolation hoặc API mở file descriptor-relative nếu threat model cần chống symlink mạnh. Một lần `Path.resolve()` không bảo đảm file không bị thay giữa lúc check và use.

## 20. Unit test: xác nhận argv do server tạo

Giả sử đã định nghĩa `build_search_argv` ở mục 13:

```python
import pytest

class AllowedPrincipal:
    def can_read_report(self, report):
        return report in {"daily", "weekly"}

class DeniedPrincipal:
    def can_read_report(self, report):
        return False

def valid_input(**changes):
    payload = {
        "report": "daily",
        "needle": "hello",
        "caseSensitive": True,
        "maxLines": 20,
    }
    payload.update(changes)
    return payload

def test_argv_has_fixed_structure():
    argv = build_search_argv(
        valid_input(needle="--help", caseSensitive=False, maxLines=3),
        AllowedPrincipal(),
    )
    assert argv[:4] == ["/usr/bin/grep", "-F", "-m", "3"]
    assert "-i" in argv
    assert argv[-4:] == [
        "-e", "--help", "--", "/srv/app/reports/daily.log"
    ]

@pytest.mark.parametrize("bad", [
    "a\nb",
    "a\rb",
    "a\x00b",
    "",
    "x" * 81,
    {"$ne": None},
])
def test_invalid_needle_rejected(bad):
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(needle=bad),
            AllowedPrincipal(),
        )

def test_report_must_be_allowlisted():
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(report="../../private"),
            AllowedPrincipal(),
        )

def test_boolean_type_is_strict():
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(caseSensitive="false"),
            AllowedPrincipal(),
        )

def test_integer_range_is_strict():
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(maxLines=999999),
            AllowedPrincipal(),
        )

def test_no_command_for_unauthorized_resource():
    with pytest.raises(PermissionError):
        build_search_argv(valid_input(), DeniedPrincipal())
```

Các test này kiểm tra **hợp đồng builder**; chúng không tự chứng minh GNU grep thực sự hiểu các option đúng như dự kiến hoặc file không bị thay thế. Cần integration test với tool và filesystem được phép.

## 21. Integration test: quan sát hành vi chương trình đích

Một test chạy trên môi trường production-compatible nên xác minh:

1. Executable đúng bản và đúng đường dẫn được triển khai.
2. `--`, `-e`, `-m`, `-F` và `-i` được tool hỗ trợ đúng ý nghĩa.
3. Pattern bắt đầu `-` hoặc chứa dấu cách vẫn là dữ liệu literal.
4. Newline/NUL bị từ chối trước spawn; input có Unicode được xử lý theo encoding đã thiết kế.
5. Chỉ file đã phê duyệt được đọc; không chọn được file ngoài tenant.
6. Symlink hoặc thư mục có quyền ghi không làm tool mở tài nguyên ngoài chính sách.
7. Không có config, response file hoặc plugin do client chọn.
8. Exit code 1 ("không khớp" ở GNU grep) khác lỗi tool thật.
9. Process timeout, output quá lớn và lỗi spawn không treo hệ thống.
10. Response/log không lộ raw argv chứa dữ liệu nhạy cảm hoặc stderr nội bộ.

**Đừng coi một mock của `subprocess.run` là bằng chứng cuối cùng.** Mock kiểm tra contract ở tầng ứng dụng, trong khi integration test xác nhận **parser thật của CLI** và ranh giới quyền filesystem.

### Ma trận input khuyến nghị

| Input | Kết quả mong đợi |
| --- | --- |
| `report=daily` | Chọn đúng file và kiểm tra quyền |
| `report=../secret` | Từ chối trước spawn |
| `needle=--help` | Không kích hoạt help; dùng làm pattern |
| `needle=-n` | Không tạo thêm option |
| `needle=a;b` | Không tạo shell command mới |
| `needle=a|b` | Không tạo pipeline |
| `needle=a b` | Không tự tách thành nhiều argv element |
| `needle` có newline | Từ chối theo hợp đồng một dòng |
| `needle` có NUL | Từ chối |
| `caseSensitive="false"` | Từ chối sai kiểu |
| `maxLines=-1` | Từ chối |
| `maxLines="20 --flag"` | Từ chối sai kiểu |
| Raw `args` trong request | Từ chối vì schema không cho phép |
| File có symlink ra ngoài | Không đọc file ngoài phạm vi quyền |
| CWD/ENV do client gửi | Không dùng; reject qua schema strict |
| Job chạy song song | Không lẫn path, output hay dữ liệu khác tenant |
| Tool tạo stderr lớn | Có byte cap và error boundary |
| Tool không có executable | Lỗi hệ thống được phân loại an toàn |

## 22. Second-order injection: argv từ dữ liệu đã lưu

Dữ liệu có thể được chấp nhận rồi lưu trong database/queue trước khi một worker dùng lại:

```text
HTTP nhận saved report settings
           ↓
Database lưu JSON
           ↓
Background worker tải settings
           ↓
Nối trường settings vào raw arguments
           ↓
CLI nhận option ngoài hợp đồng
```

Lỗi xảy ra ở **lần sử dụng lại** (second-order injection), không nhất thiết khi dữ liệu được lưu.

Cần:

- Lưu enum, boolean, integer và resource ID, **không lưu raw command line** cho tác vụ thông thường.
- Worker validate lại schema, quyền tenant và các giới hạn trước khi dựng argv.
- Các phiên bản job schema cần có migration hoặc xử lý version rõ ràng.
- Không tin nội dung từ file, webhook, AI tool hoặc database chỉ vì đã được hệ thống khác tạo.
- Viết regression test cho luồng **tạo job → lưu → worker thực thi → tải output → cleanup**.

Một tài liệu hướng dẫn hoặc email chứa chuỗi `--config=...` vẫn chỉ là **nội dung**, không phải yêu cầu được phép thay đổi cấu trúc CLI khi AI tool hoặc worker tiêu thụ dữ liệu đó.

## 23. Error handling, logging và kiểm soát tài nguyên

Công cụ con có thể xuất **stderr chứa absolute paths, config, token, command, query, stack trace hoặc dữ liệu người dùng**. Không trả nguyên stderr ra client.

```json
{
  "error": {
    "code": "REPORT_PROCESSING_FAILED",
    "message": "Không thể xử lý báo cáo.",
    "requestId": "req-32c4"
  }
}
```

Trong log, ưu tiên mã sự kiện, action, request/job ID, exit category và metric. Không mặc định log toàn bộ argv: nhiều đối số có thể chứa thông tin riêng, access token hoặc đường dẫn nội bộ. Hệ thống quan sát cần redaction, phân quyền và retention.

Kiểm soát tài nguyên bao gồm:

- Timeout và hủy tiến trình/process tree phù hợp OS.
- Giới hạn byte stdout/stderr; không chỉ giới hạn số dòng.
- Quota CPU/RAM/disk, số child process và số request đồng thời.
- CWD/job directory có quyền riêng, output file được kiểm tra và cleanup.
- Network egress tối thiểu nếu công cụ không cần gọi mạng.
- Giảm quyền OS và tách file cấu hình/script khỏi vùng user có quyền ghi.

**Thời gian chạy ngắn không chứng minh an toàn về logic**: một option ngoài ý định có thể thành công rất nhanh và sửa/ghi dữ liệu không đúng.

## 24. Tình huống tổng hợp: hệ thống chuyển đổi báo cáo đa tenant

Một service cho phép người dùng xuất báo cáo theo định dạng PDF hoặc CSV.

### Hợp đồng public

```json
{
  "reportId": "report-481",
  "format": "pdf",
  "includeSummary": true
}
```

### Quy trình an toàn

1. Xác thực principal, kiểm tra `reportId` và quyền đọc thuộc tenant.
2. `format` là enum `pdf` hoặc `csv`; `includeSummary` là boolean.
3. Backend tra metadata và tải nguồn từ storage **theo quyền**, không nhận path trực tiếp.
4. Server tạo per-job work directory do mình kiểm soát.
5. Executable chuyển đổi lấy từ danh sách đã triển khai, đường dẫn tuyệt đối.
6. Map `format` và `includeSummary` sang những option cố định được công cụ hỗ trợ.
7. Cấp đường dẫn input và output do server tạo, truyền argv tách biệt, không shell.
8. Giới hạn OS identity, file permissions, timeout, network, memory và output size.
9. Kiểm tra file kết quả, không trả raw stderr và dọn dữ liệu job sau khi xong.
10. Regression test input ngoài enum, raw flags, file thuộc tenant khác, symlink và nhiều job đồng thời.

```mermaid
flowchart LR
    A[Client: reportId / format / bool] --> B[Schema + Authorization]
    B --> C[Map argument types]
    C --> D[Fixed executable + argv]
    D --> E[Job directory + limited identity]
    E --> F[Validate output + cleanup]
    F --> G[Trả kết quả đúng quyền]
```

Nếu có AI assistant gọi công cụ xuất báo cáo, tool schema nên nhận **`reportId`, `format` và `includeSummary`**, không nhận `command`, `cwd`, `env` hay raw `args`. Code tool phải kiểm tra quyền trước khi thực thi; văn bản người dùng hoặc tài liệu bên ngoài không được tự ý chọn option đặc quyền.

## 25. Những ngộ nhận cần tránh

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| "`shell=False` chặn mọi injection." | Chương trình đích vẫn phân tích argv và ngôn ngữ riêng. |
| "Một argv element thì không thể nguy hiểm." | Nó có thể là option, script, URL, config path hoặc response file. |
| "Chặn `;`, `|` và `&&` là đủ." | Chủ yếu xử lý cú pháp shell, không thay CLI policy. |
| "Cấm mọi chuỗi bắt đầu `-` là an toàn." | Có thể phá dữ liệu hợp lệ và bỏ qua những cú pháp khác như `@file`. |
| "`--` ở đâu cũng kết thúc option." | Tùy tool, vị trí và subcommand. |
| "`-e` có nghĩa giống nhau trong mọi tool." | Mỗi chương trình định nghĩa option riêng. |
| "Map option là đủ dù file path vẫn do client chọn." | Còn path traversal, symlink và authorization. |
| "CWD là sandbox filesystem." | CWD chỉ là base của relative path, không chặn `..` hoặc absolute path. |
| "Parse integer là đủ, không cần giới hạn." | Số hợp lệ nhưng quá lớn vẫn có thể gây tải hoặc đổi hành vi. |
| "Lưu command trong database rồi dùng lại là đáng tin." | Vẫn có second-order injection khi worker thực thi. |
| "Tool không báo lỗi nghĩa là không có vấn đề." | Option sai quyền có thể chạy thành công. |
| "Escaping shell bảo vệ regex/script ở argument." | Mỗi parser có ngữ pháp và quyền riêng. |
| "Timeout là giới hạn tài nguyên duy nhất cần." | Còn byte output, memory, disk, process tree và concurrency. |

## 26. Checklist review trước khi triển khai

- [ ] Có thể dùng API thư viện để không cần process ngoài không?
- [ ] API chỉ nhận **ý định nghiệp vụ có kiểu**, không nhận raw command/argv/flags?
- [ ] Từng tham số đã có loại rõ: enum, boolean, integer, ID, literal text, URL?
- [ ] Các lựa chọn có được map sang **option và subcommand cố định** do server kiểm soát?
- [ ] Integer có được parse, giới hạn và serialize từ giá trị typed?
- [ ] Literal text có được kiểm tra theo ngôn ngữ công cụ, không chỉ theo ký tự shell?
- [ ] Có kiểm tra chính xác ý nghĩa của `-e`, `--`, `@file` và positional args với tool thật?
- [ ] Executable được gọi bằng absolute path và không bị user thay thế?
- [ ] Có tránh shell khi không cần và đưa argument thành phần tử argv riêng?
- [ ] Resource ID/file/URL có allowlist, authorization và giới hạn đường dẫn/đích mạng?
- [ ] CWD, environment, config/plugin directory có thuộc quyền server?
- [ ] Có xử lý symlink, TOCTOU, quyền OS và vùng file mỗi tenant?
- [ ] Có timeout, byte cap, quota, cleanup và error handling an toàn?
- [ ] Test builder có khẳng định input sai bị từ chối **trước spawn**?
- [ ] Integration test có dùng phiên bản executable và OS production-compatible?
- [ ] Saved config, queue job và AI tool có validate lại trước khi thực thi?
- [ ] Log/telemetry có tránh tiết lộ argv, stderr và secret?

## 27. Ghi nhớ

**Allowlist argument type** là cách chỉ cho dữ liệu không tin cậy trở thành **giá trị thuộc một loại đã cho phép**, chứ không tự tạo thêm **option, subcommand, file path, script hay hành vi thực thi**. Thay raw argv bằng hợp đồng API gồm **enum, boolean, integer, ID tài nguyên và văn bản có giới hạn**; server ánh xạ các lựa chọn này sang argv do mình sở hữu.

Kết hợp **executable tuyệt đối**, **argv không qua shell**, **quyền truy cập**, **working directory và environment đáng tin**, **giới hạn tài nguyên** và **kiểm thử parser thật của tool đích**. Dấu `--`, `-e` và các kỹ thuật escaping chỉ có ý nghĩa theo **ngữ pháp cụ thể của chương trình**.

**Bất biến quan trọng nhất:** Client có thể yêu cầu **một chức năng nghiệp vụ được phép**, nhưng không được quyết định **cú pháp điều khiển chương trình con hoặc phạm vi quyền của nó**.
