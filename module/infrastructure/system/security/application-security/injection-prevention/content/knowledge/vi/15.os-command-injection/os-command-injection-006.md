# Allowlist argument: chỉ cho phép đối số hợp lệ khi gọi lệnh hệ điều hành

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **OS command injection qua shell** với **argument/option injection** khi chương trình con được gọi bằng danh sách đối số.
2. Giải thích vì sao `shell: false`, `execFile`, `subprocess.run([...])` hoặc `ProcessBuilder` là lớp bảo vệ quan trọng nhưng **chưa tự chứng minh mọi đối số đều an toàn**.
3. Xây **allowlist** cho tên chương trình, subcommand, cờ tùy chọn, giá trị enum, đường dẫn dữ liệu và phạm vi thao tác; không nhận raw command hoặc raw flags từ client.
4. Xử lý đối số bắt đầu bằng `-`, dấu phân cách `--`, response file, wildcard, đường dẫn và biến môi trường theo cách **phụ thuộc cú pháp của chương trình đích**.
5. Viết mẫu triển khai trong Node.js, Python và Java, xác thực schema đầu vào, cố định executable, giới hạn quyền và tài nguyên thực thi.
6. Thiết kế kiểm thử chứng minh client không thể điều khiển số lượng, thứ tự, vai trò của các đối số hoặc truy cập tài nguyên ngoài phạm vi được cấp quyền.

Bài thuộc chương **OS command injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm ở đây là **Allowlist argument**: chuyển yêu cầu nghiệp vụ của người dùng thành **những đối số được máy chủ kiểm soát**, thay vì trao cho dữ liệu đầu vào quyền quyết định cú pháp lệnh.

## 1. Tại sao đối số cũng là ranh giới bảo mật?

Một ứng dụng có thể cần gọi chương trình ngoài để xử lý ảnh, xuất báo cáo, kiểm tra file, chuyển đổi tài liệu hoặc tra cứu bản ghi. Hệ điều hành thường cung cấp cơ chế chạy tiến trình con với một **executable** và danh sách **arguments**:

~~~text
executable:  /usr/bin/grep
argv[0]:    -F
argv[1]:    -n
argv[2]:    --
argv[3]:    O'Neil
argv[4]:    /srv/app/public-data/example.txt
~~~

Ở đây `grep` chỉ là công cụ minh họa. Khi hệ thống không qua shell, một giá trị chứa dấu nháy, dấu chấm phẩy hoặc ký tự đặc biệt **không được shell tự phân tích thành toán tử**. Tuy nhiên, **chính chương trình đích vẫn phân tích argv theo cú pháp riêng**: các chuỗi bắt đầu bằng `-` có thể được hiểu là cờ, một số đối số có thể chọn file, thư mục, URL, biểu thức, chế độ hoạt động hoặc hành động nguy hiểm.

Một quyết định bảo mật đúng vì thế cần trả lời **hai câu hỏi khác nhau**:

1. *Liệu dữ liệu có được shell phân tích như câu lệnh không?* Nếu không cần shell, hãy truyền executable và argv riêng với `shell: false`.
2. *Liệu chương trình được gọi có diễn giải dữ liệu như tùy chọn hoặc cấu trúc điều khiển riêng không?* Nếu có, phải dùng allowlist và validation theo **hợp đồng của chương trình đó**.

Một lệnh được tách argv vẫn có thể gây lỗi nghiệp vụ, đọc file trái quyền hoặc kích hoạt chức năng ngoài dự kiến nếu đối số không bị hạn chế.

## 2. Ba tầng diễn giải cần phân biệt

~~~mermaid
flowchart TD
    A["Client: format, mode, fileId, searchTerm"] --> B["Parser và schema validation"]
    B --> C["Mapping allowlist của ứng dụng"]
    C --> D["Executable cố định + argv có cấu trúc"]
    D --> E["OS process creation, không qua shell"]
    E --> F["Option parser và ngữ nghĩa của chương trình"]
    F --> G["File, mạng, dữ liệu và tác động thực tế"]
    H["Quyền hệ điều hành + sandbox + quota"] --> G
~~~

| Tầng | Nội dung được phân tích | Rủi ro khi cho client kiểm soát |
|---|---|---|
| Shell như `sh`, `bash`, `cmd.exe`, PowerShell | Chuỗi lệnh, redirect, pipe, biến, substitution | Chuỗi dữ liệu có thể thành lệnh khác |
| Process launcher / argv | Chương trình được chạy và danh sách đối số | Chọn sai executable, sai thứ tự hoặc số đối số |
| Parser của chương trình đích | Flags, subcommand, file, URL, biểu thức, response file | Đối số có thể kích hoạt tính năng trái phép dù không dùng shell |

**Allowlist argument** tập trung vào tầng thứ ba và cả cách ứng dụng xây argv. Nó không thay thế việc loại bỏ shell khi có thể, cũng không thay thế quyền hệ điều hành hoặc kiểm soát truy cập file.

## 3. Ví dụ sai: nối chuỗi để chạy qua shell

Giả sử endpoint cho người dùng tìm một chuỗi trong file dữ liệu được phép.

~~~javascript
import { exec } from "node:child_process";

const term = req.query.term;
const command =
  "grep -n " + term + " /srv/app/public-data/example.txt";

// SAI: exec() thường đưa chuỗi cho shell phân tích.
exec(command, (err, stdout) => {
  // ...
});
~~~

Ở đây `term` không chỉ là chuỗi tìm kiếm. Nếu nó chứa các ký tự có ý nghĩa với shell, chương trình có thể chạy câu lệnh khác với ý định hoặc thao tác trên dữ liệu ngoài phạm vi. Tự thêm dấu nháy hoặc lọc vài ký tự không phải phương pháp đáng tin, bởi quy tắc quote/escape khác nhau giữa POSIX shell, `cmd.exe`, PowerShell và các lớp wrapper.

### Sửa một nửa vẫn có thể sai

~~~javascript
import { execFile } from "node:child_process";

const term = req.query.term;

// Không qua shell theo mặc định, nhưng term chưa được kiểm tra vai trò.
execFile(
  "/usr/bin/grep",
  ["-n", term, "/srv/app/public-data/example.txt"],
  { shell: false },
  callback
);
~~~

Nếu một đối số là chuỗi bắt đầu bằng dấu `-`, chương trình có thể hiểu nó là **option** thay vì mẫu tìm kiếm, tùy cú pháp. `execFile` là nền tảng tốt vì tránh shell parsing, nhưng vẫn phải **kiểm tra và cố định ý nghĩa từng argument**.

## 4. Allowlist argument là gì?

Allowlist là tập **lựa chọn hợp lệ** do server định nghĩa và duy trì. Đối với process execution, cần phân biệt các vai trò:

| Vai trò | Ví dụ | Cách kiểm soát |
|---|---|---|
| Executable | `/usr/bin/grep` | Đường dẫn executable cố định, file tin cậy |
| Subcommand | `inspect`, `export` | Enum ánh xạ sang hằng số của chương trình |
| Flag có giá trị cố định | `-F`, `-n` | Do code chọn, không nhận cờ raw |
| Flag với giá trị enum | Chế độ `brief/full` | Map từ khóa nghiệp vụ sang chuỗi argv cố định |
| Giá trị dữ liệu scalar | Từ khóa tìm kiếm | Validate kiểu/độ dài; đặt vào vị trí operand |
| Resource identifier | `datasetId`, `fileId` | Kiểm quyền, map sang đường dẫn server sở hữu |
| Đường dẫn output | File báo cáo được tạo | Sinh tại thư mục được kiểm soát, không lấy đường dẫn tùy ý |
| Environment/cwd | `PATH`, working directory | Context tối thiểu và cố định theo ứng dụng |

Ví dụ API public nên yêu cầu:

~~~json
{
  "dataset": "sample",
  "searchTerm": "O'Neil",
  "mode": "line-number"
}
~~~

thay vì:

~~~json
{
  "binary": "grep",
  "flags": ["-n", "-r", "..."],
  "path": "/any/path",
  "extraArgs": ["..."]
}
~~~

Trong thiết kế đầu, client chỉ chọn **ý định nghiệp vụ đã được cho phép**. Backend quyết định chương trình, flags, operand, file nguồn và các tham số phụ.

**Không nên nhầm allowlist với một regex duy nhất.** Một chuỗi chỉ chứa chữ và số vẫn có thể là tên file trái quyền, subcommand nguy hiểm hoặc giá trị cấu hình làm thay đổi hành vi. Phải kiểm tra **quyền và ngữ nghĩa**, ngoài kiểu/định dạng.

## 5. Công thức xây argv an toàn

Một mẫu thiết kế có thể diễn đạt:

~~~text
client input
    -> parse theo giao thức
    -> validate schema (type, length, range, enum)
    -> kiểm tra quyền đối với resource ID
    -> map lựa chọn nghiệp vụ sang token cố định
    -> tạo argv theo thứ tự cố định do code quyết định
    -> chạy executable cố định, shell=false
    -> giới hạn timeout, tài nguyên, output và quyền tiến trình
~~~

Tổng quát:

~~~javascript
const executable = TRUSTED_BINARY;
const argv = [
  FIXED_FLAG_1,
  FIXED_FLAG_2,
  MODE_FROM_SERVER_ALLOWLIST,
  VALIDATED_DATA_OPERAND,
  SERVER_RESOLVED_RESOURCE_PATH
];
~~~

**Vị trí đối số là một phần của hợp đồng.** Không nên cho client tự thay thứ tự, thêm hoặc bớt token, tạo chuỗi flags hoặc chèn token phân cách. Với các chương trình có parser đặc biệt, cần kiểm thử theo phiên bản và nền tảng thực tế.

## 6. Node.js: execFile với argv được kiểm soát

Ví dụ sau minh họa endpoint tìm một chuỗi trong **tập dữ liệu đã công bố**. Dùng GNU `grep` trên môi trường Linux giả định, không chạy shell.

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const DATASETS = Object.freeze({
  sample: "/srv/app/public-data/sample.txt",
  tutorial: "/srv/app/public-data/tutorial.txt"
});

function requireOwnKey(mapping, key) {
  if (
    typeof key !== "string" ||
    !Object.prototype.hasOwnProperty.call(mapping, key)
  ) {
    throw new Error("Unsupported dataset");
  }
  return mapping[key];
}

function buildSearchPlan(input, auth) {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("Invalid request body");
  }
  if (
    Object.keys(input).some(
      (k) => !["dataset", "searchTerm"].includes(k)
    )
  ) {
    throw new Error("Unknown request field");
  }

  const { dataset, searchTerm } = input;
  if (
    typeof searchTerm !== "string" ||
    searchTerm.length < 1 ||
    searchTerm.length > 80 ||
    /[\r\n\x00]/.test(searchTerm)
  ) {
    throw new Error("Invalid searchTerm");
  }

  const resource = requireOwnKey(DATASETS, dataset);

  // Ví dụ: authorizer phải kiểm tra quyền đọc dataset được chọn.
  if (!auth.canReadDataset(dataset)) {
    throw new Error("Forbidden dataset");
  }

  return {
    file: "/usr/bin/grep",
    args: ["-F", "-n", "--", searchTerm, resource]
  };
}

async function searchDataset(input, auth) {
  const plan = buildSearchPlan(input, auth);

  try {
    const { stdout } = await execFileAsync(plan.file, plan.args, {
      shell: false,
      timeout: 3000,
      maxBuffer: 256 * 1024,
      windowsHide: true
    });
    return stdout;
  } catch (error) {
    // GNU grep: 1 là không có dòng khớp; >=2 thường chỉ lỗi.
    if (error.code === 1) {
      return "";
    }
    throw error;
  }
}
~~~

Điểm bảo mật:

1. `file` là executable cố định, không lấy từ `input.binary`.
2. `args` là **array**. Node không tạo command string để shell phân tích khi `shell: false`.
3. `-F` yêu cầu GNU grep tìm **fixed string**, không diễn giải `searchTerm` như regular expression.
4. `--` (khi phiên bản chương trình hỗ trợ) đánh dấu kết thúc phần options, nên một `searchTerm` bắt đầu bằng `-` được xử lý như operand.
5. `resource` chỉ lấy từ mapping tĩnh; sau đó còn kiểm quyền qua `auth.canReadDataset`. Đường dẫn trong mapping phải là file được ứng dụng quản lý đáng tin.
6. `timeout` và `maxBuffer` hạn chế thời gian và stdout/stderr được buffer trong `execFile`; chúng không thay thế tất cả resource limits ở cấp OS.
7. `error.code === 1` trong ví dụ là quy ước kết quả của **grep**, không phải quy ước chung cho mọi chương trình.

Mã minh họa giả định `auth.canReadDataset` đã được backend triển khai dựa trên quyền có hiệu lực. Nếu dùng `DATASETS` để dẫn đến file mà người dùng có thể tự thay bằng symlink hoặc sửa nội dung ngoài ý muốn, cần bảo vệ thêm quyền file và lifecycle của nguồn dữ liệu.

### Vì sao không chuyển tên file tùy ý vào args?

Dù `execFile` không qua shell, nếu client được tự chọn `/etc/...` hoặc file thuộc tenant khác, chương trình vẫn có thể đọc nó **bằng chính quyền hệ điều hành của service**. Đây là vấn đề **file authorization/path traversal/privilege misuse**, không phải cùng một dạng shell injection.

Hãy để client chọn resource ID, rồi backend kiểm tra quyền và ánh xạ ID đó đến file được quản lý trong một vùng đã giới hạn.

## 7. Python: subprocess.run với allowlist

Python `subprocess.run` cho phép truyền executable và đối số dạng list, không cần shell. Ví dụ tương tự:

~~~python
from pathlib import Path
import subprocess

DATASETS = {
    "sample": Path("/srv/app/public-data/sample.txt"),
    "tutorial": Path("/srv/app/public-data/tutorial.txt"),
}


def search_dataset(dataset_id: str, term: str, auth) -> list[str]:
    if type(dataset_id) is not str or dataset_id not in DATASETS:
        raise ValueError("Unsupported dataset")
    if type(term) is not str or not 1 <= len(term) <= 80:
        raise ValueError("Invalid search term")
    if any(ch in term for ch in ("\x00", "\n", "\r")):
        raise ValueError("Invalid search term")
    if not auth.can_read_dataset(dataset_id):
        raise PermissionError("Forbidden dataset")

    resource = DATASETS[dataset_id]
    completed = subprocess.run(
        [
            "/usr/bin/grep",
            "-F",
            "-n",
            "--",
            term,
            str(resource),
        ],
        shell=False,
        text=True,
        capture_output=True,
        timeout=3,
        check=False,
    )

    if completed.returncode == 1:
        return []  # Không có dòng nào khớp.
    if completed.returncode != 0:
        raise RuntimeError("Search program failed")

    return completed.stdout.splitlines()
~~~

Ở đây, `term` có thể là `O'Neil`, `x;echo` hoặc chuỗi bắt đầu bằng dấu `-`; vì nó là **một argv operand** sau `--` và được `grep -F` xử lý như fixed string, nó không trở thành shell syntax hay regex pattern. Đây là ví dụ cho GNU grep, không phải bảo đảm mọi executable đều có cùng cú pháp.

**Caveat về bộ nhớ:** `capture_output=True` có thể tích lũy đầu ra trong RAM trước khi `run` trả về. Trong sản phẩm thực, chỉ dùng cách này với **tập dữ liệu/đầu ra có giới hạn đã xác minh**; nếu đầu ra có thể rất lớn, cần streaming với hạn mức byte, huỷ tiến trình khi vượt giới hạn và tránh deadlock trên stdout/stderr. `timeout` không tự kiểm soát dung lượng RAM hoặc giới hạn CPU cho toàn bộ cây tiến trình.

### Vì sao không dùng shlex.quote thay cho argv?

`shlex.quote` có thể giúp quote một token cho một số POSIX shells khi thực sự phải tạo chuỗi shell, nhưng không chứng minh đối số đó **được phép theo nghiệp vụ**, không tương đương cú pháp Windows, và không ngăn chương trình đích hiểu nó là option. Ưu tiên **list argv + shell=False + allowlist**. Khi tác vụ không cần tiến trình ngoài, ưu tiên dùng thư viện Python làm trực tiếp.

## 8. Java: ProcessBuilder với executable và các đối số riêng biệt

Java `ProcessBuilder` nhận danh sách command tokens. Tên chương trình và flags phải được chọn từ code, không ghép thành một command string để `cmd.exe` hoặc shell chạy lại.

~~~java
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

public final class SearchProcessPlan {
    private static final Map<String, Path> DATASETS = Map.of(
        "sample", Path.of("/srv/app/public-data/sample.txt"),
        "tutorial", Path.of("/srv/app/public-data/tutorial.txt")
    );

    public static ProcessBuilder build(
            String datasetId,
            String searchTerm,
            DatasetPermission permission) {
        if (datasetId == null || !DATASETS.containsKey(datasetId)) {
            throw new IllegalArgumentException("Unsupported dataset");
        }
        if (searchTerm == null || searchTerm.isEmpty()
                || searchTerm.length() > 80
                || searchTerm.indexOf('\u0000') >= 0
                || searchTerm.indexOf('\n') >= 0
                || searchTerm.indexOf('\r') >= 0) {
            throw new IllegalArgumentException("Invalid search term");
        }
        if (!permission.canRead(datasetId)) {
            throw new SecurityException("Forbidden dataset");
        }

        Path file = DATASETS.get(datasetId);
        List<String> argv = List.of(
            "/usr/bin/grep",
            "-F", "-n", "--",
            searchTerm,
            file.toString()
        );
        ProcessBuilder builder = new ProcessBuilder(argv);
        builder.directory(Path.of("/srv/app").toFile());
        return builder;
    }
}
~~~

`DatasetPermission` là interface nghiệp vụ giả định, được triển khai ở backend. Ví dụ **chỉ tạo process plan**, chưa gọi `start()`: khi triển khai cần đọc stdout/stderr có giới hạn, xử lý exit code, timeout và hủy tiến trình phù hợp. Tránh phương pháp đọc toàn bộ output không giới hạn hoặc `waitFor` mà không tiêu thụ pipe, vì có thể bị treo khi buffer đầy.

`ProcessBuilder` giúp tránh phải tự phân tách chuỗi shell nhưng **không loại bỏ option parsing của chương trình**. Với Windows, cú pháp tạo tiến trình và cách chương trình nhận argv phụ thuộc native command-line parsing; không suy diễn ví dụ `/usr/bin/grep` sang `cmd.exe` hay `.bat` một cách máy móc.

## 9. Dấu -- giúp gì và không giúp gì?

Nhiều công cụ Unix theo quy ước POSIX/GNU hỗ trợ token `--` để đánh dấu **kết thúc danh sách options**. Ví dụ:

~~~text
grep -F -n -- -help /srv/app/public-data/sample.txt
~~~

Khi chương trình hỗ trợ quy ước này, `-help` ở vị trí sau `--` được hiểu là **mẫu tìm kiếm**, không phải một option. Điều này đặc biệt quan trọng khi giá trị dữ liệu hợp lệ bắt đầu bằng dấu gạch ngang.

Nhưng cần hiểu giới hạn:

1. Không phải mọi chương trình đều hỗ trợ `--`, hoặc hỗ trợ ở mọi subcommand.
2. Một số chương trình có cú pháp riêng cho **operand**, và operand vẫn có thể điều khiển hành vi (ví dụ URI, biểu thức, config path, response file).
3. `--` không kiểm soát **quyền** với file hoặc URL được chỉ định.
4. `--` không thay validation kiểu, phạm vi, enum và giới hạn tài nguyên.
5. `--` không ngăn shell injection nếu ứng dụng **vẫn gửi cả chuỗi qua shell**.

Một nguyên tắc an toàn là đọc tài liệu của executable, kiểm thử với những giá trị bắt đầu bằng `-`, và chỉ đặt `--` ở vị trí được chương trình quy định.

## 10. Option injection: chuỗi không qua shell vẫn có thể mang nghĩa điều khiển

Một program thường có cấu trúc:

~~~text
tool [global options] <subcommand> [subcommand options] <operands...>
~~~

Nếu backend nhận:

~~~json
{
  "extraArgs": ["--some-option", "--another-option"]
}
~~~

rồi đưa các phần tử vào argv, client đã được **trực tiếp chọn cú pháp điều khiển của chương trình**. Việc mỗi phần tử là một argument riêng chỉ ngăn một số lớp shell parsing; nó không ngăn program xử lý các token như flags.

Ví dụ pattern nguy hiểm:

~~~javascript
// SAI: đẩy cả danh sách flags do client quyết định vào argv.
const args = ["convert", ...req.body.extraArgs, inputPath, outputPath];
execFile("/usr/bin/some-tool", args, { shell: false }, callback);
~~~

Một phương pháp đúng là map lựa chọn có tên ý nghĩa:

~~~javascript
const MODES = Object.freeze({
  fast: ["--quality", "low"],
  balanced: ["--quality", "medium"],
  high: ["--quality", "high"]
});

function chooseMode(mode) {
  if (
    typeof mode !== "string" ||
    !Object.prototype.hasOwnProperty.call(MODES, mode)
  ) {
    throw new Error("Unsupported mode");
  }
  return [...MODES[mode]];
}
~~~

`--quality` chỉ là **ví dụ giao diện giả định của một công cụ riêng**, không phải flag được bảo đảm tồn tại trong một executable cụ thể. Ý tưởng là option/value được code định nghĩa thành token cố định; nếu CLI đích có các flags khác, phải sử dụng đúng tài liệu và phiên bản của nó.

### Tránh các bẫy theo chương trình

| Mẫu diễn giải | Rủi ro | Kiểm soát |
|---|---|---|
| Token bắt đầu bằng `-` | Được coi là option | Vị trí operand, `--` nếu hỗ trợ, schema |
| `@response-file` | Công cụ có thể nạp thêm arguments từ file | Không cho phép response-file syntax trừ khi thiết kế có kiểm soát |
| `--config path` | Nạp cấu hình do user chọn | Cấu hình cố định/allowlist và quyền file |
| `--output path` | Ghi vào nơi ngoài dự kiến | Output path do server cấp trong vùng an toàn |
| `--plugin`, `--script`, hook | Nạp thành phần có thể thực thi | Không phơi các tùy chọn này trong API không có quyền tương ứng |
| URL/protocol operand | Có thể tạo truy cập mạng, local file hoặc giao thức đặc biệt | Allowlist scheme, host, resource và giới hạn network |
| Subcommand | Có thể thay hành động từ read sang write/delete | Enum theo nghiệp vụ, không nhận raw subcommand |
| Chuỗi bắt đầu bằng `-` ở sau operand | Một số parser vẫn nhận option ở vị trí muộn | Kiểm chứng behavior với executable thật |

Không có một hàm `sanitizeArgument` chung giải quyết mọi CLI. **Ý nghĩa của đối số phụ thuộc chương trình và vị trí trong argv.**

## 11. Allowlist cho subcommand và các kết hợp hợp lệ

Giả sử API báo cáo hỗ trợ `preview` và `export`, nhưng người dùng không được gọi các subcommands khác của công cụ nội bộ.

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
  if (!/^[a-z0-9-]{1,40}$/.test(reportId)) {
    throw new Error("Invalid report ID");
  }
  return [...ACTIONS[action], "--id", reportId];
}
~~~

Đây là một **CLI nội bộ giả định**, nên `--id` và `--format` chỉ được dùng nếu công cụ thật có hợp đồng tương ứng. Điều quan trọng là API nhận action **nghiệp vụ**, ánh xạ action sang **một chuỗi token đã được duyệt**, rồi bind ID ở vị trí giá trị mà công cụ quy định.

Nếu một mode chỉ hợp lệ với một loại file hoặc một quyền nhất định, cần kiểm tra **tổ hợp** đầu vào, không chỉ từng trường riêng lẻ. Chẳng hạn lựa chọn `exportCsv` có thể yêu cầu quyền export, rate limit riêng và đường dẫn output do server quản lý.

## 12. Path và file ID: không nhầm validation với authorization

Đối số file path đáng chú ý vì nó có thể chứa nhiều loại ngữ nghĩa:

- Đường dẫn tuyệt đối hoặc tương đối.
- Các thành phần `..` để đi lên thư mục cha.
- Symlink, hardlink hoặc mount point.
- Tên file bắt đầu bằng dấu `-`.
- Đường dẫn qua network share hoặc thiết bị đặc biệt tùy hệ điều hành.
- URI/protocol hoặc cú pháp pseudo-file của chương trình đích.

Một đoạn code nguy hiểm:

~~~python
# SAI: app cho client chọn bất kỳ đường dẫn.
path = request_json["path"]
subprocess.run(["/usr/bin/cat", path], shell=False)
~~~

Không qua shell, nhưng chương trình vẫn có thể đọc file mà process có quyền truy cập; đây là **path traversal/authorization failure**.

### Thiết kế nên ưu tiên

~~~text
Client:  fileId = "public-guide"
Server:  kiểm tra token có trong danh mục file hợp lệ
Server:  kiểm tra người dùng có quyền đọc fileId
Server:  ánh xạ tới đường dẫn được server sở hữu
Server:  truyền đường dẫn dưới dạng một argv operand
~~~

Nếu bắt buộc nhận đường dẫn tương đối từ người dùng, cần kiểm tra:

1. Loại/độ dài/encoding của input; từ chối những biểu diễn không thuộc hợp đồng.
2. Quy tắc resolve về thư mục gốc cho phép, không chỉ kiểm tra prefix chuỗi.
3. Symlink/TOCTOU: giữa lúc kiểm tra và lúc chương trình mở file, filesystem có thể bị thay đổi nếu đối tượng nằm trong vùng user có quyền ghi.
4. Chính sách với file đặc biệt, directory, executable và nguồn dữ liệu khác.
5. Quyền OS của process; tránh để service có khả năng đọc hoặc sửa bất kỳ file nào.

`realpath` hoặc chuẩn hóa path có ích nhưng **không tự loại bỏ race với symlink**. Với yêu cầu bảo mật cao, ưu tiên thao tác qua file descriptor/handle và API nền tảng cho phép mở file theo thư mục gốc an toàn, hoặc chạy tool trong filesystem sandbox chỉ thấy những file được phép.

## 13. Environment, PATH, working directory cũng có thể điều khiển hành vi

Một process không chỉ nhận argv. Nó còn thừa hưởng:

- Environment variables như `PATH`, `HOME`, locale và biến cấu hình của chương trình.
- Working directory.
- Standard input/output/error.
- Credentials, user ID, group ID, quyền filesystem/network và resource limits.
- Những file cấu hình mà executable tự tìm trong thư mục hiện hành hoặc HOME.

Nếu client được cung cấp tùy ý `env`, `cwd` hoặc executable name, việc “đã allowlist arguments” vẫn chưa bảo vệ đầy đủ.

Ví dụ:

~~~javascript
// KHÔNG nên nhận env hoặc cwd từ client.
execFile("/usr/bin/safe-tool", approvedArgs, {
  shell: false,
  env: req.body.env,
  cwd: req.body.cwd
}, callback);
~~~

Hướng an toàn: định nghĩa environment tối thiểu và cwd cố định, không nạp biến cấu hình hoặc đường dẫn thư viện từ nguồn chưa xác minh. Trên hệ thống Unix, các biến liên quan dynamic loader hoặc tool-specific configuration có thể ảnh hưởng nghiêm trọng đến chương trình; trên Windows có đường dẫn tìm executable và quy tắc command-line riêng.

**Đường dẫn tuyệt đối của executable** giúp tránh việc PATH bị dùng để chọn một binary khác. Nhưng cần bảo đảm chính file executable và các dependency của nó không bị user có quyền thấp thay đổi. Quy tắc quyền tối thiểu và kiểm soát supply chain vẫn áp dụng.

## 14. Tránh shell gián tiếp và chương trình có tính năng thực thi lệnh

Ngay cả khi parent process dùng `shell: false`, vẫn có thể gọi một executable là **shell**:

~~~javascript
// SAI về nguyên tắc: dữ liệu lại thành source code của shell con.
execFile(
  "/bin/sh",
  ["-c", req.body.command],
  { shell: false },
  callback
);
~~~

Điều này không phòng command injection; chỉ thay vị trí shell parsing. Tương tự, `cmd.exe /c`, PowerShell `-Command`, SSH với remote command string, một số build/script runtimes hoặc chương trình hỗ trợ `--execute`, `--eval` có thể tiếp tục diễn giải một đối số thành **ngôn ngữ lệnh**.

Do đó code review phải truy đến **bộ thông dịch cuối cùng**:

~~~text
HTTP value
  -> argv token
  -> program option parser
  -> embedded interpreter / script / remote shell / config DSL?
~~~

Nếu đối số được chương trình đích dùng như expression, SQL, script, URL hoặc template, cần cơ chế kiểm soát **theo ngữ pháp của tầng đó**. Ví dụ một token argv được đưa vào shell bên trong vẫn phải được xử lý như command source, không thể chỉ trông cậy vào việc Node/Python tách argv.

## 15. Windows: đừng sao chép máy móc quy tắc POSIX

Windows không có cùng mô hình shell/argv cho mọi chương trình như môi trường Unix. Việc tạo tiến trình và chuyển danh sách arguments thành command-line có thể phụ thuộc vào runtime và cách chương trình đích parse chuỗi lệnh.

Các điểm cần nhớ:

- `cmd.exe` và PowerShell có cú pháp riêng; `shlex.quote` không phải giải pháp tổng quát cho chúng.
- Một số file `.bat`/`.cmd` có thể được hệ điều hành hoặc thư viện xử lý qua command interpreter. Không giả định `shell: false` làm mọi loại file được chạy đều có cùng cơ chế escaping.
- Ưu tiên executable `.exe` đáng tin với API argument list rõ ràng khi có thể; tránh nhận script path hoặc raw `-Command` từ client.
- Các chương trình Windows có thể sử dụng quy tắc `/option` hoặc cú pháp riêng thay vì `--`.
- Đường dẫn Windows, UNC, environment expansion và policy của process cần được kiểm tra theo platform thực tế.

Một ứng dụng đa nền tảng cần **bộ test trên từng OS được hỗ trợ** với phiên bản executable thật, đặc biệt đối số chứa khoảng trắng, dấu nháy, ký tự Unicode và dấu gạch ngang đầu chuỗi.

## 16. Khi nào nên bỏ hẳn lệnh hệ điều hành?

Một phương án giảm rủi ro mạnh là **không tạo process** nếu thư viện chuẩn hoặc thư viện chuyên dụng đã đáp ứng nghiệp vụ:

| Nhu cầu | Ưu tiên cân nhắc |
|---|---|
| Đọc/search một file văn bản đã được cấp quyền | API đọc file và tìm substring trong ứng dụng |
| Nén/giải nén | Thư viện archive có kiểm tra path, kích thước và symlink |
| Chuyển đổi ảnh | Thư viện xử lý ảnh với policy định dạng/giới hạn tài nguyên |
| HTTP request | HTTP client với allowlist host/protocol, SSRF controls |
| Query dữ liệu | Driver/ORM với parameter binding và authorization |
| Quản lý file | API filesystem với kiểm tra path và quyền |

Việc thay process bằng thư viện không tự loại bỏ mọi lỗi (ví dụ zip slip, decompression bomb, SSRF, memory exhaustion), nhưng tránh thêm một **ngôn ngữ option/command** vào ranh giới tin cậy.

Nếu bắt buộc chạy tool, cần cố định executable, giảm bề mặt flags, kiểm soát input/output và chạy dưới quyền tối thiểu.

## 17. Quyền tối thiểu và sandbox làm giảm tác động

Allowlist argument là biện pháp **phòng ngừa logic** ở application layer. Cần kết hợp:

1. **Service account ít quyền:** không chạy bằng root/administrator nếu chức năng không cần.
2. **Filesystem sandbox:** chỉ mount hoặc cấp quyền đọc/ghi cho những file liên quan.
3. **Network restrictions:** cấm kết nối ngoài nếu tool không cần; hạn chế egress/ingress theo chính sách.
4. **Resource limits:** timeout, CPU, RAM, số process, file descriptors, dung lượng output và quota.
5. **Thư mục tạm riêng:** tránh ghi đè file người khác, kiểm soát dọn dẹp và race.
6. **Executable/dependency cố định:** dùng đường dẫn đáng tin, permission và quy trình cập nhật có kiểm soát.
7. **Audit phù hợp:** ghi action, option key, resource ID, kết quả, thời gian và correlation ID; không log bí mật.

Sandbox không biến raw command hoặc raw argv từ user thành an toàn. Nó giúp **thu hẹp thiệt hại** nếu code validation có lỗi hoặc tool có lỗ hổng riêng.

## 18. Input validation, canonicalization và các trường hợp đặc biệt

### Kiểm tra kiểu trước khi kiểm tra ký tự

Một field được định nghĩa là string không được nhận object hoặc array chỉ vì framework có thể ép chúng thành string.

~~~javascript
function validateSearchTerm(value) {
  if (
    typeof value !== "string" ||
    value.length < 1 ||
    value.length > 80
  ) {
    throw new Error("Invalid search term");
  }
  if (value.includes("\u0000") || /[\r\n]/.test(value)) {
    throw new Error("Control characters are not allowed");
  }
  return value;
}
~~~

NUL không được sử dụng như ký tự bình thường trong đối số process trên nhiều API; cần từ chối theo hợp đồng. Newline có thể hợp lệ trong một số dữ liệu, nhưng nếu endpoint chỉ tìm một dòng hoặc có logging theo dòng, nên xác định rõ chính sách và từ chối khi không phù hợp.

### Không decode rồi thêm cú pháp

Một query parameter như `%2Dhelp` có thể được URL parser chuyển thành `-help`. Nếu validation diễn ra trên chuỗi raw nhưng chương trình nhận chuỗi đã decode, hai tầng có thể hiểu khác nhau. Hãy parse theo giao thức **một lần đúng trách nhiệm**, rồi validate chính giá trị sẽ đưa vào argv.

### Unicode và tên file

Unicode normalization, ký tự nhìn giống nhau, separator hoặc encoding khác nhau có thể làm ID/path trông tương đương ở UI nhưng khác trong filesystem. Không dựa vào so sánh string mơ hồ để quyết định quyền; tốt hơn là map ID được server cấp sang resource đã xác minh.

### Một dấu '-' có phải nguy hiểm?

Không có đáp án chung. Trong `grep` sau `--`, dấu `-` ở pattern có thể là một chuỗi hợp lệ. Trong tool khác, dấu `-` ở một operand có thể có nghĩa là đọc **stdin**, hoặc kích hoạt hành vi đặc biệt. Cần biết **ngữ pháp thật của chương trình đích**, không áp dụng blacklist ký tự chung.

## 19. Input qua stdin: giảm áp lực lên argv nhưng vẫn cần kiểm soát

Với dữ liệu dài hoặc có cấu trúc như JSON, XML, văn bản, có thể phù hợp hơn nếu truyền dữ liệu qua **stdin** thay vì một command-line argument. Điều này giúp tránh một số giới hạn kích thước command-line và giảm nguy cơ lộ dữ liệu qua process listing, nhưng không tự giải quyết mọi vấn đề.

Ví dụ nguyên tắc:

~~~text
Server chọn binary cố định
Server chọn mode cố định
Server xác thực input và giới hạn byte
Server chạy tool không qua shell
Server ghi dữ liệu vào stdin rồi đóng stream
Server thu kết quả với byte limit + timeout
~~~

Nếu chương trình đích đọc stdin như **script, SQL, template hoặc ngôn ngữ lệnh**, dữ liệu stdin vẫn có thể là code. Chỉ dùng cách này khi tool có chế độ nhận stdin là **dữ liệu** theo hợp đồng đã xác minh.

## 20. Ma trận kiểm thử allowlist argument

Kiểm thử cần đánh giá cả **hình dạng argv** lẫn **tác động thật**. Chạy trên môi trường thử nghiệm có quyền tối thiểu, executable và dữ liệu giả.

| Trường hợp | Đầu vào/cấu hình | Kết quả mong đợi |
|---|---|---|
| Giá trị bình thường | `searchTerm = "alice"` | Một operand, đúng file được cấp quyền |
| Dấu nháy và khoảng trắng | `O'Neil Smith` | Không tách thành nhiều arguments |
| Ký tự có nghĩa với shell | Chuỗi có `;`, `|`, `&` | Không thành cú pháp shell; chỉ là dữ liệu theo CLI contract |
| Giá trị bắt đầu bằng `-` | `-help` | Không bị hiểu thành option khi dùng `--` được hỗ trợ |
| Tên chương trình từ client | `binary` ngoài schema | Từ chối, executable không đổi |
| Raw extraArgs | `extraArgs` hoặc `flags` trong body | Schema từ chối |
| Mode không hợp lệ | `mode = "arbitrary"` | Từ chối; không chọn token lạ |
| Sai kiểu | Search term là object/array/null | Từ chối trước process creation |
| NUL/newline | Có ký tự điều khiển ngoài hợp đồng | Từ chối |
| URL decoding | `%2Dhelp` thành `-help` | Validate giá trị cuối rồi xử lý như operand |
| File ngoài danh mục | `dataset = "internal-secret"` | Từ chối |
| File đúng tên nhưng sai quyền | Dataset tồn tại, auth không được phép | Từ chối trước khi chạy lệnh |
| Path traversal | Field `path` ngoài schema hoặc chứa `..` | Không thể chọn file bất kỳ |
| Symlink thay đổi | Resource dưới vùng user có quyền ghi | Sandbox/policy không cho đọc ngoài phạm vi |
| Response-file syntax | Đối số bắt đầu `@` với tool hỗ trợ | Không được hiểu thành extra args |
| Subcommand nguy hiểm | Action không nằm trong enum | Từ chối |
| Quá nhiều kết quả | Tool tạo stdout lớn | Giới hạn output/timeout/quota hoạt động |
| Process treo | Tool vượt thời gian | Bị dừng/được giám sát theo hợp đồng |
| Environment từ client | Body tự gửi `PATH`, `HOME` | Không điều khiển env/cwd |
| Windows quoting | Chuỗi chứa dấu nháy, dấu gạch chéo ngược | Hành vi đúng trên nền tảng hỗ trợ |
| Job đọc cấu hình đã lưu | Mode/args được lưu trước đây | Revalidate và ánh xạ allowlist hiện hành |

### Tập bất biến cần assert

1. **Executable** luôn là binary được server chọn.
2. **Số và thứ tự token** trong argv luôn theo một trong các mẫu được duyệt.
3. Giá trị client chỉ xuất hiện tại **operand slots** được cho phép.
4. **Mọi token option/subcommand** đều đến từ mapping tĩnh, không từ raw request.
5. Tài nguyên đầu vào/output nằm trong phạm vi quyền, kể cả khi ID hợp lệ nhưng thuộc user khác.
6. Shell không được dùng, và không có **shell gián tiếp** qua đối số của một executable khác.
7. Lỗi, timeout và output lớn không khiến hệ thống rò rỉ bí mật hoặc mất kiểm soát tài nguyên.

## 21. Unit test cho chức năng dựng argv

Ví dụ `node:test` kiểm tra **buildSearchPlan** ở mục 6. Bộ test này chỉ kiểm tra kế hoạch tạo tiến trình, không chạy lệnh ngoài:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const allowedAuth = {
  canReadDataset: (id) => id === "sample"
};

test("builds fixed executable and approved argv", () => {
  const plan = buildSearchPlan(
    { dataset: "sample", searchTerm: "O'Neil" },
    allowedAuth
  );

  assert.deepEqual(plan, {
    file: "/usr/bin/grep",
    args: [
      "-F",
      "-n",
      "--",
      "O'Neil",
      "/srv/app/public-data/sample.txt"
    ]
  });
});

test("leading hyphen remains an operand after --", () => {
  const plan = buildSearchPlan(
    { dataset: "sample", searchTerm: "-help" },
    allowedAuth
  );
  assert.equal(plan.args[3], "-help");
  assert.equal(plan.args[2], "--");
});

test("rejects unapproved dataset", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "tutorial", searchTerm: "alice" },
      allowedAuth
    ),
    /Forbidden dataset/
  );
});

test("rejects raw extra arguments", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "sample", searchTerm: "alice", extraArgs: [] },
      allowedAuth
    ),
    /Unknown request field/
  );
});

test("rejects object instead of scalar search term", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "sample", searchTerm: { flag: "x" } },
      allowedAuth
    ),
    /Invalid searchTerm/
  );
});

test("rejects unknown dataset name", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "constructor", searchTerm: "alice" },
      allowedAuth
    ),
    /Unsupported dataset/
  );
});
~~~

Để test chạy độc lập, đưa `buildSearchPlan` vào cùng module hoặc import từ file nguồn tương ứng. Một integration test khác nên chạy qua process runner có thể kiểm tra **mock call** nhận `shell: false`, `timeout`, `maxBuffer` và không bị client sửa các options đó.

### Integration test với executable thật

Khi có môi trường được phép:

1. Chuẩn bị file test **chỉ chứa dữ liệu giả**, bao gồm các dòng có dấu nháy, ký tự `-`, khoảng trắng và ký tự giống cú pháp shell.
2. Chạy trên chính nền tảng và phiên bản binary được production hỗ trợ.
3. Kiểm tra giá trị tìm kiếm được xử lý theo quy tắc fixed-string và không làm thay đổi số lượng arguments.
4. Kiểm tra file ngoài allowlist, file tenant khác và input sai kiểu đều bị chặn trước khi process được tạo.
5. Dùng giới hạn tài nguyên và test output/timeout có giám sát; không dùng lệnh có thể thay đổi dữ liệu thật.
6. Kiểm tra stdout/stderr và thông báo lỗi có thể được trả về an toàn mà không hiển thị thông tin nhạy cảm.

Unit tests xác nhận **cấu trúc code dự định tạo**; integration tests xác nhận **ngữ nghĩa của chương trình thật**. Cần cả hai lớp.

## 22. Second-order injection và chuỗi tác vụ dài

Giả sử ứng dụng lưu một template xuất báo cáo với các trường:

~~~json
{
  "format": "csv",
  "mode": "balanced",
  "dataset": "sample"
}
~~~

Lần lưu có thể đi qua SQL prepared statement hoặc document schema validation an toàn. Nhưng tuần sau, một job đọc cấu hình và thêm `mode` vào argv. Nếu `mode` hoặc `extraArgs` có thể bị sửa bởi UI, đối tác hoặc dữ liệu cũ, **việc cấu hình nằm trong database không khiến nó đáng tin để trở thành flags**.

Job phải:

1. Parse lại cấu hình theo schema hiện hành và từ chối unknown fields.
2. Ánh xạ `mode`/format qua allowlist do code quyết định.
3. Kiểm tra quyền đối với dataset ở **thời điểm thực thi**, kể cả khi quyền đã bị thu hồi sau lần lưu.
4. Chạy đúng executable và argv đã được duyệt, không dùng chuỗi lệnh đã lưu.
5. Kiểm soát output path, deadline và resource budget của job.

Đây là một dạng **second-order command/argument injection** hoặc lạm dụng chức năng khi dữ liệu được lưu trước chỉ bị diễn giải thành option hoặc command ở bước sau.

## 23. Quan hệ với các lớp phòng vệ khác

| Lớp bảo vệ | Nó giải quyết gì? | Nó không thay thế gì? |
|---|---|---|
| `shell: false` + argv array | Tránh shell diễn giải một command string | Option parser của chương trình và quyền file |
| Argument allowlist | Giới hạn các flag, subcommand, operand hợp lệ | Quyền filesystem/network hoặc lỗi của binary |
| Schema validation | Kiểu, độ dài, enum, range | Semantic authorization và process sandbox |
| Path/resource authorization | Không truy cập file/tenant ngoài quyền | SQL/XPath/HTML injection ở các sink khác |
| Quyền tối thiểu/sandbox | Thu hẹp thiệt hại nếu có lỗi | Không chứng minh query/command logic đúng |
| Output encoding | Khi đưa stdout vào HTML/log | Không ngăn command injection ở phía trước |
| Parameterized SQL | Không cho dữ liệu đổi cú pháp SQL | Không làm đối số CLI an toàn |
| Prompt/tool authorization | Không cho nội dung LLM tự quyết định gọi tool trái quyền | Không thay kiểm soát argv khi tool hợp lệ được gọi |

**Nguyên tắc xuyên suốt module:** mỗi nơi dữ liệu chạm tới một bộ diễn giải mới cần cơ chế riêng phù hợp với ngữ pháp và quyền hạn của bộ diễn giải đó.

## 24. Checklist khi review code gọi tiến trình

1. Có thể thay process bằng API/thư viện không cần shell không?
2. Executable có cố định, là đường dẫn tuyệt đối tới file đáng tin không?
3. Có bất kỳ `exec`, `system`, `shell=True`, `sh -c`, `cmd /c` hoặc PowerShell command string từ dữ liệu không tin cậy không?
4. Process launcher có truyền **argv array** tách từng token và `shell: false` khi phù hợp không?
5. Subcommand và mọi flag có được chọn từ enum/mapping tĩnh do code quản lý không?
6. Mỗi argument có vai trò rõ (option, option value, positional operand, file, URL, expression) và được validate đúng vai trò không?
7. Đối số bắt đầu bằng `-` có thể bị option parser hiểu lại không? Chương trình có hỗ trợ `--` ở vị trí đó không?
8. Công cụ có hỗ trợ `@response-file`, config include, plugin, script, command evaluation hoặc remote execution không?
9. Client có thể tự thêm/bớt, đổi thứ tự, đặt tên executable, chỉnh env/cwd hoặc output path không?
10. Resource ID đã được backend kiểm quyền và ánh xạ đến đường dẫn trong phạm vi được phép chưa?
11. Có symlink/TOCTOU hoặc vùng file mà user có quyền ghi gây ra thay đổi tài nguyên sau kiểm tra không?
12. Quyền user/process và filesystem/network sandbox đã được giới hạn chưa?
13. Timeout, dung lượng stdout/stderr, kích thước input, số process và disk quota có được kiểm soát không?
14. Error handling có phân biệt exit code nghiệp vụ với lỗi thực sự và tránh làm lộ bí mật không?
15. Có test trên OS/phiên bản binary được hỗ trợ và với các giá trị trông giống option/shell syntax không?
16. Background job có revalidate cấu hình đã lưu và kiểm lại quyền trước khi dùng làm argv không?

## 25. Bài tập tình huống: dịch vụ xuất tệp báo cáo

Một API xuất báo cáo sử dụng một CLI nội bộ tên giả định `report-tool`. Ứng dụng nhận:

~~~json
{
  "reportId": "sales-2026-q4",
  "format": "csv",
  "quality": "balanced"
}
~~~

Yêu cầu:

- `reportId` chỉ được là ID hợp lệ của báo cáo **người gọi có quyền xuất**.
- `format` chỉ nhận `csv` hoặc `pdf`.
- `quality` chỉ nhận `fast` hoặc `balanced`; lựa chọn quality có thể không áp dụng cho CSV nếu hợp đồng CLI quy định như vậy.
- Executable là file cố định do hệ thống cài đặt và kiểm soát.
- Output path sinh trong thư mục riêng của job, không lấy trực tiếp từ client.
- API không cho người dùng gửi `extraArgs`, `command`, `env`, `cwd` hoặc raw file path.

Hãy thiết kế:

1. Schema validation đủ chặt, xử lý object/array, unknown fields, độ dài ID, enum và tổ hợp không hợp lệ.
2. Mapping `format` và `quality` sang **các token do server định nghĩa**, không để client quyết định tên flags.
3. Logic xác thực quyền report và tạo đường dẫn input/output tách biệt khỏi payload.
4. Process plan gồm `executable`, `argv`, `cwd`, `env`, timeout và chính sách output.
5. Sandbox cấp quyền chỉ đọc nguồn báo cáo cần thiết và chỉ ghi vào vùng output của job.
6. Unit tests kiểm tra input bắt đầu bằng `-`, field `extraArgs`, đường dẫn ngoài quyền, cấu hình cũ và trường hợp quyền export bị thu hồi.
7. Integration tests khẳng định executable thật hiểu đúng argv, xử lý ký tự đặc biệt đúng vai trò và không tạo file ở ngoài output directory.

Một thiết kế đạt yêu cầu phải cho biết **token nào là hằng số**, **token nào là giá trị đã validate**, **nguồn nào quyết định quyền**, và **bằng chứng nào cho thấy chương trình đích không có cách diễn giải đối số vượt chức năng**.

## 26. Câu hỏi tự kiểm tra

1. Shell injection và argument/option injection khác nhau thế nào?
2. Vì sao `execFile` hoặc `subprocess.run([...], shell=False)` chưa đủ để cho phép mọi argument do client gửi?
3. Vai trò của allowlist đối với executable, subcommand và option là gì?
4. Đối số bắt đầu bằng `-` có thể gây vấn đề gì? `--` giúp gì và có giới hạn nào?
5. Vì sao một tool hỗ trợ response-file syntax hoặc `--config` cần được kiểm tra dù shell đã tắt?
6. Tại sao `shlex.quote` không thay thế schema/authorization?
7. Nếu client chỉ được chọn `fileId`, backend cần kiểm tra gì trước khi ánh xạ đến đường dẫn?
8. `realpath` có xử lý đầy đủ mọi race với symlink không?
9. Vì sao `/bin/sh -c` vẫn nguy hiểm khi được gọi qua `execFile` với `shell: false`?
10. Môi trường, working directory và PATH ảnh hưởng cách chương trình hoạt động ra sao?
11. Khi nào truyền dữ liệu qua stdin là phù hợp? Nó có tự biến script thành dữ liệu vô hại không?
12. Vì sao phải kiểm tra tính khác biệt giữa Linux/macOS và Windows đối với quoting/argv?
13. Khi chương trình trả stdout dài, chỉ đặt timeout có đủ để giới hạn RAM không?
14. Đối số lấy từ cấu hình đã lưu trong database có mặc nhiên đáng tin hơn request mới không?
15. Làm sao chứng minh một yêu cầu có nhiều dấu nháy, khoảng trắng và ký tự giống shell syntax vẫn chỉ là một operand?
16. Những test nào chứng minh chương trình không được truy cập file ngoài tenant ngay cả khi đường dẫn đã được truyền bằng argv an toàn?

## Kết luận

**Allowlist argument** là biện pháp giữ quyền quyết định **cú pháp và phạm vi thao tác của chương trình con** ở phía ứng dụng. Tránh shell khi không cần, truyền executable và argv riêng, cố định những token option/subcommand, chỉ cho phép các giá trị có schema và ngữ nghĩa đã được kiểm tra, đồng thời kiểm quyền resource ID trước khi chọn file/URL/output. Hãy nhớ rằng một argument có thể là **dữ liệu đối với hệ điều hành nhưng lại là lệnh hoặc option đối với chương trình đích**. Vì vậy bảo mật phải theo suốt luồng từ HTTP parser, query builder, process launcher tới option parser, quyền file/network và mọi bộ thông dịch tiếp theo. Kết hợp allowlist với sandbox, giới hạn tài nguyên, test thực tế theo nền tảng và kiểm soát cấu hình đã lưu để phòng chống OS command injection bền vững.
