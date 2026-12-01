# Find shell invocation: tìm mọi điểm gọi shell và tiến trình hệ điều hành khi code review

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao **tìm điểm gọi shell/process** là bước bắt buộc khi review rủi ro **OS command injection**, argument injection, path traversal và lạm dụng quyền thực thi.
2. Phân biệt **shell invocation** với **direct process execution**, cũng như phân biệt lệnh do ứng dụng kiểm soát với executable, arguments và environment bị client tác động.
3. Lập danh sách **sinks** trực tiếp và gián tiếp trong Node.js, Python, Java, Go, PHP, Ruby, .NET, scripts, build tooling, containers và CI/CD.
4. Sử dụng phương pháp **search thô → phân loại kết quả → theo ngược dataflow → xác nhận behavior** mà không kết luận vội từ một từ khóa.
5. Phát hiện shell invocation bị che khuất qua **wrapper/helper, framework plugin, build command, worker/queue, dependency, fallback path hoặc platform-specific behavior**.
6. Phân tích các nguồn không đáng tin: HTTP input, message queues, database fields, filenames, webhook, environment, configuration và dữ liệu do tenant admin cung cấp.
7. Hiểu vì sao **`shell: false` hoặc `shell=False` không đủ** khi executable, option, path hoặc capability của công cụ chưa được kiểm soát.
8. Đánh giá **argv arrays, executable allowlists, `--` option terminator, path ownership, least privilege, cwd/env, timeout, output handling** và authorization.
9. Ghi lại bằng chứng review gồm **call site, input provenance, target program, shell behavior, command/argument control, privileges và mitigation**.
10. Thiết kế unit/integration tests để regression suite bắt được việc một sửa đổi vô tình đưa dữ liệu chưa tin cậy trở lại shell.

## 1. Vì sao phải “Find shell invocation”?

Trong một ứng dụng, OS command invocation là điểm mà chương trình **gọi một tiến trình khác** hoặc yêu cầu **một shell diễn giải lệnh**. Đây là **execution boundary** có đặc quyền riêng: chương trình con có thể đọc/ghi file, truy cập mạng, thực thi công cụ hệ thống, tạo thêm tiến trình hoặc in dữ liệu nhạy cảm.

Một hệ thống chống injection cần nhận diện **chính xác** những nơi có boundary này, vì code liên quan có thể nằm ngoài HTTP controller:

```text
HTTP request
  -> service
      -> helper: convertDocument(...)
          -> process runner
              -> /bin/sh -c "converter ..."

Queue consumer
  -> notification job
      -> shared CommandRunner.run(...)
          -> spawned process

Scheduled task
  -> build/export adapter
      -> third-party library
          -> image or archive utility
```

Nếu chỉ tìm chuỗi `exec(` trong controller, bạn có thể bỏ sót một helper chạy shell bằng `spawn(..., {shell:true})`, một fallback ở Windows hoặc một `Makefile` được gọi từ CI.

**Mục tiêu của bài:** thiết kế quy trình tìm kiếm **đủ độ phủ, có xác minh**, thay vì chỉ thuộc lòng danh sách các API nguy hiểm.

## 2. Định nghĩa: shell invocation, process invocation và command sink

**Shell invocation:** một shell như `sh`, `bash`, `zsh`, `cmd.exe` hoặc `powershell.exe` nhận và diễn giải một command string/script. Shell có grammar riêng cho quoting, pipeline, redirection, substitution, variables và separators.

**Direct process invocation:** ứng dụng gọi executable với argv trực tiếp thông qua một API tạo process, không yêu cầu shell parse toàn bộ command line. Ví dụ Python `subprocess.run(["/usr/bin/tool", "--input", path], shell=False)`.

**Command sink:** điểm thực thi mà dữ liệu trở thành executable path, command text, option, argument, stdin protocol, environment hoặc file/config script được chương trình con đọc.

| Đường gọi | Có shell diễn giải chuỗi? | Rủi ro chính cần review |
| --- | --- | --- |
| `exec("tool " + value)` ở Node.js | Thông thường có shell | Shell syntax injection |
| `spawn("tool", [value], {shell:false})` | Không dùng shell thông thường | Argument/option injection, program semantics |
| `spawn("sh", ["-c", command])` | Có, do tự gọi shell | Shell syntax injection |
| `subprocess.run(argv, shell=False)` ở Python | Thông thường không | Executable/argv/path/environment control |
| `subprocess.run(command, shell=True)` | Có | Shell syntax injection |
| `ProcessBuilder("sh","-c", command)` | Có, thông qua `sh` | Shell syntax injection |
| `exec.Command("tool", value)` ở Go | Không tự mở shell | Argument semantics và executable control |
| `docker run ... sh -c ...` | Có shell trong container | Container command, quoting, privilege boundaries |

**Không gán mọi direct process call là command injection.** Một call site có executable cố định, argv cố định, quyền tối thiểu và không nhận input ngoài có thể là legitimate operation. Nhưng mọi đường tạo process là **sink đáng inventory** để chứng minh phạm vi kiểm soát.

## 3. Hai câu hỏi mà reviewer phải tách riêng

**Câu hỏi A — Có shell interpretation không?**

- Caller có truyền một chuỗi lệnh tới shell API?
- Có `sh -c`, `bash -lc`, `cmd /c`, `powershell -Command` hoặc tương đương?
- API có tự khởi tạo shell vì option `shell=true` hoặc default?
- Có shell script/Makefile/CI script làm tầng trung gian không?

**Câu hỏi B — Dù không có shell, input còn điều khiển capability nào?**

- Executable path hoặc subcommand?
- Options bắt đầu bằng `-`, `--` hoặc dấu slash theo tool/OS?
- File input/output path, directory, scheme URL hoặc network destination?
- Environment variable, config file, working directory?
- Arguments làm công cụ chạy script, truy cập tệp, upload hoặc xóa dữ liệu?

Một reviewer chỉ check `shell:false` có thể bỏ qua việc client gửi `"--output=/etc/..."` tới một utility có quyền ghi file.

**Kết luận:** không có shell parser là giảm đáng kể bề mặt **shell metacharacter injection**, nhưng không phải bằng chứng rằng **mọi command invocation đều an toàn**.

## 4. Mô hình trust boundary khi review command execution

```mermaid
flowchart TD
    A["Untrusted source: HTTP, DB, queue, file, env"] --> B["Application validation + authorization"]
    B --> C{"Command-building path"}
    C --> D["Shell command string"]
    C --> E["Executable + typed argv"]
    D --> F["Shell parser: substitutions, pipelines, redirection"]
    F --> G["Target executable"]
    E --> G
    G --> H["Option parser / file paths / network / side effects"]
    H --> I["stdout, stderr, files, logs, artifacts"]
    J["Code review"] -.-> C
    J -.-> F
    J -.-> H
    J -.-> I
```

Phải xác định **nguồn** của từng thành phần và **điểm diễn giải** tiếp theo. Ví dụ cùng một chuỗi filename có thể:

1. Là dữ liệu HTTP ở controller.
2. Được giải mã/chuẩn hóa thành path.
3. Được nối vào một command string.
4. Bị shell diễn giải như cú pháp.
5. Hoặc nếu dùng argv, bị chương trình con diễn giải như **option**.

**Taint analysis** nên đánh dấu dữ liệu từ nguồn chưa tin cậy tới sink, đồng thời ghi rõ **biến đổi trung gian** như validation, mapping, escaping và authorization.

## 5. Bản đồ source: dữ liệu chưa tin cậy xuất hiện ở đâu?

Đừng chỉ tìm `req.body`. Những nguồn phổ biến:

| Nguồn | Ví dụ | Lý do cần theo dấu |
| --- | --- | --- |
| **HTTP** | body/query/path/header/cookie | User tự chọn giá trị |
| **GraphQL** | arguments/variables/nested input | Resolver có thể gọi helper thực thi |
| **WebSocket/SSE** | messages, job commands | Không qua controller REST truyền thống |
| **Queue** | import/export/render tasks | Payload có thể bị tạo từ request trước đó |
| **Database** | saved filename/template/URL | Second-order command injection |
| **File upload** | filename, archive entry, document metadata | Parser/tool có thể xử lý tùy nội dung |
| **Environment** | `PATH`, `HOME`, locale, search paths | Có thể bị thay bởi deployment/job |
| **Config/feature flags** | executable name, flags, script path | Có thể được chỉnh bởi admin hoặc external provider |
| **Webhook** | URLs, repository refs, file names | Third-party content qua trust boundary |
| **CI variables** | branch/tag/commit message | Nguồn từ VCS hoặc contributor |
| **LLM/agent output** | tool request arguments | Text không đáng tin bị đưa vào action |
| **Support/admin UI** | custom report/filter | Có phân quyền nhưng chưa chắc được chọn arbitrary command |

**“Đã lưu trong DB” không làm dữ liệu thành trusted.** Nếu user từng nhập filename và vài giờ sau worker nối filename đó vào shell script, rủi ro là **second-order injection**.

Ngược lại, hằng số được viết trong source code do tổ chức kiểm soát không tự trở thành attacker-controlled chỉ vì là string. Reviewer cần chứng cứ về provenance, không gắn nhãn tùy tiện.

## 6. Bước 1: lập phạm vi code review trước khi tìm

Bắt đầu từ một change request hoặc audit:

1. Xác định **service/repository, commit range, ngôn ngữ và runtime**.
2. Liệt kê **entrypoints**: HTTP/API, queue workers, cron jobs, CLI commands, build/deploy pipeline.
3. Xem những **shared libraries** và wrappers mà các entrypoints sử dụng.
4. Phân biệt **production code** với test fixtures, mocks, generated docs và vendor dependencies.
5. Kiểm tra **OS/container runtime** và các nền tảng được support (Linux/Windows/macOS).
6. Xác định **execution identities**: user/container UID, service account, permissions, mounts, egress.
7. Ghi lại giới hạn truy cập: code hoặc dependency chưa có source để review.
8. Có phương pháp xác minh thay thế cho các thành phần chỉ có binary hoặc third-party API.

Trong một PR nhỏ, tập trung files thay đổi nhưng vẫn phải trace tới **command runner** có thể nằm ở thư viện chung không đổi. Trong audit toàn module, nên liệt kê tất cả sinks và owners.

**Không kết luận “không có shell invocation” từ một lệnh search chạy trên vài file thay đổi.** Kết luận chính xác phải giới hạn theo phạm vi đã inspect.

## 7. Bước 2: tìm API tạo process bằng tìm kiếm tĩnh

Một chiến lược ban đầu là tìm theo **API family**, không chỉ một từ `exec`. Ví dụ lệnh `rg` dưới đây để **minh họa cách review ở repository có quyền**, không phải hướng dẫn chạy trực tiếp trên hệ thống chưa được phép:

```bash
# Search broad candidates; review results manually.
rg -n --glob '!node_modules/**' --glob '!vendor/**' \
  'child_process|subprocess|ProcessBuilder|Runtime\.getRuntime|os/exec|ProcessStartInfo' .

rg -n --glob '!node_modules/**' --glob '!vendor/**' \
  '\b(exec|execFile|spawn|spawnSync|popen|system|shell_exec|passthru)\b' .

rg -n --glob '!node_modules/**' --glob '!vendor/**' \
  'sh -c|bash -c|bash -lc|cmd /c|powershell.*-Command|shell\s*[:=]\s*true' .
```

Kết quả `rg` chỉ là **candidate locations**. Có thể có text ở comment/documentation, hoặc một method `exec` là database API chứ không phải OS command.

**Caveat:** Các regex search trên không thể bao hết aliases, reflection, dynamic imports, generated code, function wrappers hay syntax đặc thù. Globs loại `vendor` hoặc dependencies chỉ để tăng signal lúc đầu, **không có nghĩa dependencies được loại khỏi threat model**. Một vòng dependency review riêng vẫn cần thiết.

## 8. Các vòng search bổ sung giúp giảm false negatives

Sau broad search, reviewer nên làm thêm:

- Search **imports** và **aliases**, ví dụ `const { exec: run } = require("node:child_process")`.
- Search tên wrappers nội bộ: `CommandRunner`, `ProcessExecutor`, `runTool`, `executeProgram`.
- Search **command strings**: `"sh"`, `"/bin/bash"`, `"cmd.exe"`, `"powershell.exe"`.
- Search `-c`, `-Command`, `/c` **cùng ngữ cảnh** process APIs.
- Search `package.json scripts`, `Makefile`, `Taskfile`, pipeline files, Dockerfile.
- Search `shell:true`, `shell=True`, `UseShellExecute` và process-start options.
- Search library methods có thể chạy external tools: image converters, archive helpers, Git wrappers, PDF renderers.
- Search custom configuration cho binary/tool path, per-tenant scripts, command templates.
- Search **error paths/retry paths**, vì fallback có thể gọi shell khi primary safe API không hoạt động.
- Search test mocks có tên đúng target wrapper, từ đó lần tới implementation.

**Chiến lược ưu tiên:** từ những import/call sites chắc chắn là process API → trace các helper gọi tới chúng → kiểm tra dataflow từ nguồn untrusted. Tránh chỉ đọc 10.000 matches của từ `run` mà không phân loại.

## 9. Node.js: nhận diện các API của child_process

Trong Node.js, nhóm APIs thường cần inspect:

```javascript
import {
  exec,
  execSync,
  execFile,
  execFileSync,
  spawn,
  spawnSync,
  fork,
} from "node:child_process";
```

| API | Điểm review |
| --- | --- |
| `exec(command)` / `execSync(command)` | Command string được shell chạy |
| `execFile(file,args)` | Thường không dùng shell mặc định; xem `file`, `args`, options |
| `execFileSync(file,args)` | Như `execFile`, còn block event loop |
| `spawn(file,args)` | Mặc định không shell; kiểm `shell` option và argv |
| `spawnSync(file,args)` | Tương tự `spawn`, đồng bộ |
| `fork(modulePath,args)` | Tạo Node child process; không mặc định là shell nhưng module path, IPC và permission có ý nghĩa |
| `promisify(exec)` | Wrapper async của API gốc; xem import/alias |
| Helper bên ngoài như `execa` | Đọc phiên bản và options cụ thể, không giả định mọi method dùng cùng semantics |

**Ví dụ shell injection risk:**

```javascript
import { exec } from "node:child_process";

// Không an toàn nếu filename từ user có thể ảnh hưởng shell grammar.
exec("convert-tool --input " + req.body.filename, callback);
```

**Ví dụ direct process có cấu trúc argv rõ hơn:**

```javascript
import { execFile } from "node:child_process";

// approvedPath phải được authorize, resolved và kiểm path policy.
execFile(
  "/opt/app/bin/convert-tool",
  ["--input", approvedPath],
  { shell: false, timeout: 5000, maxBuffer: 8192 },
  callback
);
```

`execFile` không tự làm `approvedPath` an toàn. Tool vẫn có thể nhận URL/path/options có side effects, và output/stderr có thể nhạy cảm.

## 10. Node.js: shell flag, alias và wrapper

Các đoạn đều phải được đánh dấu:

```javascript
// Shell rõ ràng:
spawn("convert-tool", [userValue], { shell: true });

// Shell rõ qua executable:
spawn("/bin/sh", ["-c", "convert-tool " + userValue]);

// Alias che đi điểm gọi:
import { exec as runCommand } from "node:child_process";
runCommand(buildCommand(input));

// Promisify không đổi semantics:
import { promisify } from "node:util";
const execAsync = promisify(exec);
await execAsync("convert-tool " + input);
```

Cần xác minh:

1. `buildCommand` có dùng raw input từ đâu?
2. `shell` option có bị truyền qua từ client/config không?
3. `cwd` và `env` có bị điều khiển không?
4. Executable path có cố định và trustable không?
5. Với Windows, tool có là batch script `.bat`/`.cmd` yêu cầu shell path theo API/platform contract không?
6. Có retry/fallback từ `execFile` sang `exec` sau lỗi không?
7. `maxBuffer`, timeout và output redaction có phù hợp không?
8. Caller được authorize chạy tool đó không?

**Không mặc định đồng nhất behavior Linux và Windows.** Trên Windows, việc chạy batch files và command-line quoting có các quy tắc khác. Reviewer cần test trên **target OS thực sự được hỗ trợ**.

## 11. Python: `subprocess`, `os.system` và họ `popen`

Python code có thể gọi process qua:

```python
import subprocess
import os

# Shell source; cần review chặt khi command từ input.
subprocess.run("tool --name " + name, shell=True)

# Shell source do os.system xử lý.
os.system("tool --name " + name)

# Direct argv: tốt hơn về shell grammar, vẫn cần kiểm arguments.
subprocess.run(
    ["/usr/bin/tool", "--name", name],
    shell=False,
    check=True,
)

# Một helper khác tạo process:
subprocess.Popen(
    ["/usr/bin/tool", "--name", name],
    shell=False,
)
```

Ngoài `run` và `Popen`, tìm:

- `subprocess.call`, `subprocess.check_call`, `subprocess.check_output`.
- `os.popen`, `os.system`.
- `asyncio.create_subprocess_shell` và `asyncio.create_subprocess_exec`.
- Legacy helpers hoặc wrappers tự định nghĩa.
- Công cụ như `pexpect` và process managers nếu ứng dụng sử dụng.
- Test/packaging scripts gọi shell khi app deploy.

**`shell=False` + argument list là hướng tốt**, nhưng nếu `argv[0]` do user chọn hoặc `argv` chứa một option nguy hiểm, rủi ro vẫn tồn tại. Cũng không nên tự suy từ một string `subprocess.run("tool", shell=False)` rằng Python sẽ gọi shell — semantics phụ thuộc platform, API và argument form.

## 12. Java: `Runtime.exec` và `ProcessBuilder`

Trong Java, `Runtime.getRuntime().exec(...)` và `ProcessBuilder` tạo child process.

```java
// Direct process call; không mặc định là shell parse command string.
Runtime.getRuntime().exec(
    new String[] {"/usr/bin/tool", "--name", name}
);

// ProcessBuilder với argv:
new ProcessBuilder("/usr/bin/tool", "--name", name)
    .start();

// Shell invocation rõ ràng:
new ProcessBuilder(
    "/bin/sh", "-c", "tool --name " + name
).start();
```

**Điểm rất dễ hiểu sai:** `Runtime.exec(String)` không tương đương tổng quát với `sh -c` trên Unix; nó tách command theo API Java, không áp tất cả shell expansion/redirection. Nhưng vẫn có rủi ro **argument splitting**, executable control và tool-specific option semantics.

Cần inspect:

- `ProcessBuilder.command(...)` được lấy từ đâu?
- Có wrapper dùng `"sh","-c"` không?
- Có `pb.environment()` bị thay bởi untrusted input không?
- Có `pb.directory(...)` chứa path chưa authorize không?
- Có `inheritIO()` làm rò stdout/stderr vào logs không?
- Có `redirectOutput/redirectError` tới file do client chọn không?
- Có `waitFor`/timeout/cancellation và descendant processes được quản lý không?

**Không chỉ tìm `Runtime.exec`**. Nhiều codebase hiện đại dùng `ProcessBuilder` trong một dependency hoặc class helper có tên không liên quan shell.

## 13. Go: `os/exec` và khi nào nó vẫn mở shell

Trong Go, `os/exec` có `exec.Command`/`exec.CommandContext`:

```go
package tools

import (
    "context"
    "os/exec"
)

// Direct executable + argv.
func Verify(ctx context.Context, approvedPath string) error {
    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/file",
        "--",
        approvedPath,
    )
    return cmd.Run()
}
```

Dấu `--` ở đây **phụ thuộc công cụ cụ thể**; reviewer phải xác nhận executable hỗ trợ option terminator và có behavior như kỳ vọng.

Một shell invocation **do code tự yêu cầu**:

```go
cmd := exec.Command(
    "/bin/sh",
    "-c",
    "file " + rawInput,
)
err := cmd.Run()
```

Điểm review:

- `exec.Command` tự nó **không chạy shell để parse metacharacters**.
- `CommandContext` giúp liên kết cancellation nhưng cần test process cleanup, đặc biệt descendants.
- Executable path không nên được client chọn.
- `cmd.Env`, `cmd.Dir`, `cmd.Stdin`, `cmd.Stdout`, `cmd.Stderr` cần hợp đồng rõ.
- Không gọi shell thông qua `"bash"` với args cố định rồi giả định an toàn nếu command string còn chứa raw values.
- Output từ `CombinedOutput` hoặc errors cần được phân loại, không đưa thẳng vào HTTP/logs.

## 14. Ruby, PHP và .NET: mở rộng sink inventory

**Ruby:**

```ruby
# Cần review nếu input điều khiển command string.
system("tool --name " + user_name)
output = `tool --name dynamic`
IO.popen(["/usr/bin/tool", "--name", user_name]) { |io| io.read }
```

Dòng `output = ...` minh họa **Ruby backtick command execution**, được trình bày trong Markdown bằng ký hiệu inline thực thi như syntax Ruby. Khi review Ruby, còn tìm `Kernel.system`, `exec`, `spawn`, `Open3.capture3`, `IO.popen`, `%x`, và các wrappers.

**PHP:**

```php
<?php
// Các API liên quan command execution:
$output = shell_exec("tool --name " . $input);
system("tool --name " . $input);
exec("tool --name " . $input, $lines, $status);
passthru("tool --name " . $input);
$proc = proc_open($command, $descriptors, $pipes);
?>
```

Một số PHP APIs xử lý command qua shell; với `proc_open`, behavior có thể thay theo **string vs array command** và runtime/platform. Review phiên bản thực tế, `escapeshellarg`/`escapeshellcmd` limitations, executable control và argument semantics.

**.NET:**

```csharp
using System.Diagnostics;

var start = new ProcessStartInfo {
    FileName = "/usr/bin/tool",
    UseShellExecute = false
};
start.ArgumentList.Add("--name");
start.ArgumentList.Add(name);
Process.Start(start);
```

Trong .NET, `UseShellExecute` điều khiển cách khởi động/OS shell integration, nhưng **không nên suy từ một boolean rằng có một command string được shell parse như `sh -c` trên mọi platform**. Tìm cả `cmd.exe /c`, `powershell -Command`, `Process.Start`, `ProcessStartInfo.Arguments` so với `ArgumentList` và wrappers.

**Lưu ý:** Mỗi ngôn ngữ có quoting/splitting khác nhau. Một whitelist scanner không thay được việc đọc **đúng docs của API/version đang triển khai**.

## 15. JavaScript/Python/Ruby aliases: search theo dataflow, không theo tên hàm

Một sink có thể được che bởi tên tùy ý:

```javascript
import { execFile as launch } from "node:child_process";

export function makeThumbnail(path) {
  return new Promise((resolve, reject) => {
    launch("/usr/local/bin/thumb", ["--input", path], (err) => {
      if (err) reject(err);
      else resolve();
    });
  });
}
```

Một search chỉ tìm `execFile(` **không phát hiện `launch(`**. Quy trình:

1. Tìm `child_process` import.
2. Ghi lại alias `execFile → launch`.
3. Tìm call sites của `launch`.
4. Tìm exports và những service gọi `makeThumbnail`.
5. Truy input `path` tới route/queue/DB.
6. Kiểm path ownership, option semantics, working directory, output location.
7. Kiểm runtime privileges và resource limits.
8. Ghi sink trong inventory để regression tests.

**Code review ở call graph level** quan trọng hơn số lượng kết quả từ `rg`. Với reflection/dynamic dispatch, có thể cần additional instrumentation hoặc test trên code path thực tế.

## 16. Shell scripts, Makefile và các hệ thống build

Một invocation có thể nằm trong **tệp script**, không phải controller:

```text
HTTP/queue handler
  -> npm script hoặc Make target
  -> .sh/.bat/.ps1 script
  -> /bin/sh, cmd.exe, PowerShell
  -> utility thực thi
```

Những vị trí cần tìm:

- `package.json` scripts và lifecycle hooks; npm/yarn/pnpm task runners.
- `Makefile`/`GNUmakefile`/`Taskfile`/`justfile`.
- Shell scripts `.sh`, `.bash`, `.zsh`; Windows `.bat`/`.cmd`; PowerShell `.ps1`.
- Gradle/Maven/Ant tasks có API chạy process.
- Git hooks, deployment/provisioning scripts.
- Container entrypoints, scheduled jobs, CI/CD workflows.

**Một file ở `tools/` hoặc `scripts/` vẫn thuộc threat model** nếu production worker gọi nó với dữ liệu bên ngoài. Ngược lại, một script tĩnh chạy ở build time không nhận input không tin cậy có thể có risk khác. Reviewer phải xác định **ai cấp dữ liệu và tiến trình có quyền gì**.

## 17. Dockerfile: shell form khác exec form

```dockerfile
# Shell form:
RUN echo "building..."
CMD some-tool --input /data/file

# Exec form:
ENTRYPOINT ["/usr/local/bin/some-tool"]
CMD ["--mode", "safe"]
```

- `RUN` thường thực hiện ở build time, `CMD`/`ENTRYPOINT` thường định nghĩa lệnh chạy container.
- Shell form có thể được truyền tới default shell, tùy platform/instruction.
- Exec form không mặc nhiên cần shell, nhưng binary hoặc entrypoint script vẫn có thể gọi `sh -c` ở tầng sau.
- `SHELL` có thể thay default shell.
- CI build args và copied files có thể đến từ PR hoặc source không tin cậy.
- Quyền của container phụ thuộc mounts, secrets, user/capabilities, network và runtime security config.

**`ENTRYPOINT ["sh","-c","..."]` là lời gọi shell**, kể cả khi viết bằng dạng JSON array. Container không tự bảo đảm an toàn nếu process còn có host mounts, secrets hoặc quyền quá rộng.

## 18. Kubernetes `command` và `args`

Trong Pod spec, `command`/`args` thường ánh xạ executable và argv:

```yaml
containers:
  - name: worker
    image: example/worker:fixed
    command: ["/app/worker"]
    args: ["--mode", "process"]
```

Có thể chủ động gọi shell:

```yaml
containers:
  - name: worker
    image: example/worker:fixed
    command: ["/bin/sh", "-c"]
    args:
      - 'echo "starting"; /app/worker'
```

Reviewer phải xem source của manifest: Helm values, config, CI variables, custom resource, tenant-specified job payload. Một controller nhận raw `command` từ client rồi tạo Pod có thể đã cấp **general-purpose execution capability**, không chỉ đơn giản là shell injection.

Cũng phải đánh giá Pod service account, mounts, secret access, namespace, security context, egress và log/artifact scope. Không chỉ đọc `command` rồi kết luận an toàn.

## 19. CI/CD: template interpolation xảy ra trước khi shell parse

Một `run:` step của CI có thể được chuyển thành shell source. Ví dụ minh họa với GitHub Actions:

```yaml
# KHÔNG AN TOÀN nếu branch name từ contributor được
# chèn trực tiếp vào shell source trước khi thực thi.
steps:
  - name: Print branch
    run: echo "${{ github.head_ref }}"
```

Giá trị của `${{ github.head_ref }}` có thể đến từ nhánh PR không đáng tin. Với nhu cầu **in một chuỗi làm data**, có thể chuyển qua environment thay vì chèn thẳng vào shell script:

```yaml
steps:
  - name: Print branch as data
    env:
      BRANCH_NAME: ${{ github.head_ref }}
    run: |
      printf '%s\n' "$BRANCH_NAME"
```

Nhưng điều đó **không** an toàn nếu script sau đó dùng `eval "$BRANCH_NAME"` hoặc biến này làm executable path, subcommand hay output path. Runner trên Windows và POSIX có shell/quoting khác nhau. Code review còn phải xác định workflows của PR không tin cậy có được phép truy cập **production secrets** không.

**Tìm cả hai nơi:** expression chèn vào shell source và những nơi giá trị được dùng lại trong scripts/commands.

## 20. Makefile: nhiều lớp expansion

```makefile
# KHÔNG AN TOÀN nếu NAME bị user/CI điều khiển.
generate:
	echo Generating $(NAME)
```

`$(NAME)` là Make variable expansion; giá trị có thể xuất hiện trong recipe **trước khi shell parse**. GNU Make còn có `$(shell ...)` và nhiều functions khác.

Câu hỏi review:

1. `NAME` từ command line, environment hay file?
2. Giá trị có trở thành shell source hoặc option?
3. Một tầng template/Make đã expand **trước** khi shell quoting có hiệu lực?
4. Target nào được caller phép chạy?
5. Recipe có gọi script khác với credentials/permissions cao hơn?
6. Có file include được sửa bởi untrusted contributor không?

**Đừng chỉ xem cặp dấu nháy trong source recipe.** Xác định thứ tự xử lý của từng parser để biết dữ liệu có giữ đúng ranh giới hay không.

## 21. Nhiều lớp parser trên một đường dataflow

```text
JSON/YAML/JS string
  -> template interpolation / Make expansion
  -> process API
  -> shell parser
  -> executable option parser
  -> path/URL/config parser
  -> output
```

Ví dụ:

```javascript
// KHÔNG AN TOÀN: filename chưa tin cậy thành shell source.
const cmd = "image-tool --input " + uploadedFilename;
exec(cmd);
```

**HTML escaping, URL encoding và JSON serialization không phải shell quoting**. Ngay cả khi loại shell khỏi đường thực thi, program vẫn có thể hiểu argv thành options hoặc network/file capabilities.

Câu hỏi then chốt: **“Parser tiếp theo là ai, và dữ liệu có quyền quyết định cú pháp của nó không?”**

## 22. Các construct shell cần chú ý

| Nhóm | Ví dụ trừu tượng | Tác động |
| --- | --- | --- |
| Separator | `;`, newline | Có thể tách commands |
| Pipeline | `\|` | Nối streams/processes |
| Redirection | `>`, `<`, `2>` | Đọc/ghi files |
| Substitution | `$(...)`, backticks | Thực thi/truy xuất command output |
| Variables | `$VAR`, `${VAR}` | Expansion thay arguments |
| Globbing | `*`, `?` | Mở rộng paths |
| Quoting | Single/double quotes, backslash | Thay cách shell tách words |
| Control flow | `&&`, `\|\|` | Thực thi có điều kiện |
| Windows syntax | `&`, `%VAR%` và operators | Phụ thuộc `cmd`/PowerShell |

Đây là **danh mục kiểm tra**, không phải danh sách blacklisting đầy đủ. Một input có dấu `;` không tự chứng minh exploitation; nhưng **nối raw input vào shell string** là một code pattern cần sửa.

## 23. Không có shell vẫn có thể argument injection

```javascript
import { execFile } from "node:child_process";

// Vẫn nguy hiểm nếu userArg được tool hiểu là option.
execFile("/usr/bin/tool", [userArg], { shell: false });
```

Nếu input có dạng bắt đầu bằng `-`, `--` hoặc prefix options mà tool hiểu, nó có thể đổi hành vi.

Cần:

- Fixed executable và flag names.
- Typed values và allowlisted subcommands.
- `--` để ngắt option parsing **chỉ khi tool thực sự hỗ trợ**.
- Path/input ownership trước khi truyền argv.
- Không cho client chọn arbitrary flags/output paths.
- Test argv được tạo, gồm filenames bắt đầu bằng dấu trừ.
- Không fallback qua shell vì một argument không hợp lệ.

**`shell:false` chỉ giải quyết một parser boundary**, không phải toàn bộ capability của chương trình con.

## 24. Executable path injection và hijacking

```javascript
// KHÔNG AN TOÀN: caller chọn executable bất kỳ.
execFile(req.body.tool, ["--help"], { shell: false });
```

Một tên executable có thể bị điều khiển trực tiếp hoặc qua `PATH`, working directory, symlink, Windows search order, writable binary directory hoặc plugin install path.

Phòng vệ:

1. Dùng approved executable registry và absolute paths.
2. Đảm bảo binary/script không writable bởi untrusted principals.
3. Pin dependency/version/integrity theo threat model.
4. Minimal `PATH`/environment.
5. Kiểm quyền chạy tool dựa trên action và tenant.
6. Xác định binary target sau symlink resolution và giảm path races.
7. Không xem `shell:false` là an toàn nếu `argv[0]` vẫn do client chọn.

**Absolute path không giúp gì nếu executable tại đó có thể bị người tấn công sửa**.

## 25. Working directory và environment là input của process

```javascript
spawn("/opt/app/bin/tool", fixedArgs, {
  cwd: workingDirectory,
  env: customEnv,
  shell: false,
});
```

Những trường cần xem:

- `cwd` quyết định relative paths/config discovery.
- `PATH` quyết định tìm executable.
- `HOME`, temporary directories, proxy vars, locale.
- Runtime module/library loading paths và startup hooks.
- Credentials inherited từ parent process.
- Tool-specific env vars thay output path và features.
- Env từ tenant/admin có bị merge vào toàn bộ `process.env` không?

Nên dùng **minimal explicit environment**, workspace cô lập theo job/tenant và giới hạn filesystem/network. **Code review không được dừng ở `args`**.

## 26. Đường dẫn file: canonicalization không phải authorization

Một tool có thể nhận đường dẫn do caller chọn:

```python
subprocess.run(
    ["/opt/app/bin/converter", "--input", file_path],
    shell=False,
    check=True,
)
```

Dù không có shell, tool vẫn có thể đọc file ngoài quyền hoặc ghi kết quả sang chỗ không mong muốn. Checklist:

- File ID do server resolve từ object/tenant đã authorize hay nhận raw path?
- Path có chứa `..`, absolute path, symlink, hardlink, archive entry?
- Canonicalization có áp vào **cùng resource** sẽ được mở không?
- Có **TOCTOU** khi symlink/path target đổi giữa check và use?
- Tool có hiểu thêm secondary files, includes hoặc URL references trong nội dung file?
- Output file có bị đặt bằng input từ client hoặc overwrite files khác?
- Workspace, temp files, storage artifacts có phân vùng theo tenant/job không?
- Runtime permissions có giảm blast radius nếu path validation lỗi không?

**`path.resolve` hay `os.path.normpath` không chứng minh quyền truy cập.** Chúng xử lý representation; phải có authorization trên object và filesystem access control.

## 27. URL và network destination trong command arguments

Một utility có thể nhận URL:

```text
Fixed downloader executable
  + "--source"
  + clientControlledUrl
  -> outbound network request
```

Nếu program hỗ trợ fetch `file://`, truy cập metadata endpoints, internal IPs hoặc theo redirects, đó có thể là **SSRF/capability abuse** dù `shell:false` và argv array hoàn hảo.

Review:

1. Caller có quyền dùng feature không?
2. URL scheme, host, port, IP/resolved destination được policy phê duyệt không?
3. DNS rebinding và redirects có được xử lý không?
4. Tool có gửi credentials/headers ra destination không?
5. Network egress/egress proxy có giới hạn không?
6. Request timeout, response bytes và download size bị chặn ở đâu?
7. Có runtime sandbox và path/file output controls không?

**Không gộp mọi rủi ro của process vào nhãn command injection.** Phân loại chính xác giúp sửa đúng boundary: shell parsing, argument semantics hay network authorization.

## 28. stdout, stderr và output artifacts cũng cần xem

Sau khi tìm process sink, tiếp tục tìm **đầu ra**:

- stdout/stderr có được gửi trực tiếp vào HTTP/GraphQL response không?
- Exception có chứa `cmd`, `args`, `stdout`, `stderr`, stack trace?
- `stdio: "inherit"` hoặc `inheritIO` có đẩy secrets vào logs/CI?
- Output có được đưa vào HTML/CSV/SQL/template/LLM một lần nữa?
- Có `maxBuffer`/stream length cap, timeout, retries, cancellation?
- Temp/result files có ACL, retention và cleanup không?
- API job status/download có kiểm object-level authorization không?
- Khi child fails, có fallback chạy shell hoặc log raw error không?

**Giấu stderr không sửa command injection**: process có thể ghi/xóa file hoặc gọi mạng mà không in gì. Ngược lại, argv chuẩn vẫn có thể in bí mật ra log nếu output policy sai.

## 29. Mỗi command invocation có nhiều đầu vào độc lập

Một process runner có thể nhận:

```typescript
type CommandSpec = {
  program: string;
  args: string[];
  env: Record<string, string>;
  cwd: string;
};
```

| Thành phần | Source nên cho phép | Anti-pattern |
| --- | --- | --- |
| `program` | Executable registry của server | `req.body.program` |
| `args` | Fixed flags và validated values | Raw `req.body.args` không giới hạn |
| `env` | Minimal env/approved keys | Merge raw client env |
| `cwd` | Server-owned workspace | Raw path từ client |
| `stdin` | Bounded protocol data | Arbitrary script forwarded tới interpreter |
| `stdout/stderr` | Suppress hoặc bounded parser/logging | Forward diagnostics thẳng HTTP |
| `result path` | Authorized object storage namespace | Client chọn arbitrary output file |

**Một schema có kiểu `program: string` không phải executable allowlist.** Nếu product cố ý cấp quyền chạy chương trình tùy ý, phải có threat model và sandboxing riêng, không coi đó là API upload thông thường.

## 30. Trace source tới sink qua queue và helper

Ví dụ controller:

```typescript
router.post("/api/export", async (req, res) => {
  const job = await exportService.enqueue({
    reportId: req.body.reportId,
    format: req.body.format,
    destination: req.body.destination,
  });
  res.status(202).json({ jobId: job.id });
});
```

Worker:

```typescript
async function handleExportJob(job) {
  await renderService.makeReport(
    job.reportId,
    job.format,
    job.destination
  );
}
```

Wrapper:

```javascript
// KHÔNG AN TOÀN: raw values bị nối vào command string.
function makeReport(reportId, format, destination) {
  const cmd =
    "/opt/app/bin/render " + reportId +
    " --format " + format +
    " --output " + destination;
  return execAsync(cmd);
}
```

Dataflow:

```text
req.body.reportId    -> queue.reportId    -> shell string
req.body.format      -> queue.format      -> command option
req.body.destination -> queue.destination -> file destination
execAsync(cmd)       -> Node exec         -> shell
```

**Đây là second-order command injection candidate**: dữ liệu lưu ở queue rồi mới bị shell parse. Ngoài injection, phải kiểm export authorization và output file permissions.

Cách sửa: authenticated principal, report ID thuộc tenant, format enum, output path do server tạo, fixed executable/argv array, least-privilege worker và result artifact theo scope.

## 31. Review helper/wrapper bằng contract rõ

Một wrapper tốt cần có **API hẹp**:

```typescript
type ConversionFormat = "pdf" | "png";

type ConvertRequest = {
  inputArtifactId: string;
  format: ConversionFormat;
};

interface DocumentConverter {
  convertAuthorized(
    principal: Principal,
    request: ConvertRequest
  ): Promise<ConversionResult>;
}
```

Thay vì:

```typescript
// API quá mạnh, mọi caller có thể bypass controls:
interface GeneralCommandRunner {
  run(commandText: string): Promise<string>;
}
```

Checklist của wrapper:

1. Executable cố định hoặc chọn từ approved enum.
2. Arguments dùng typed builder, không nhận raw shell fragments.
3. Object/file/tenant authorization trước execution.
4. Option terminator và path policy cho executable cụ thể.
5. Explicit env/cwd/privilege settings.
6. Timeout, output cap, CPU/RAM/disk/network budget.
7. Generic public error; không leak `stderr`/`cmd`.
8. Test thực sự verify **argv và không có shell**.
9. Không có fallback sang `exec(command)`.
10. Callers không thể bypass wrapper để chạy process trực tiếp.

**Khi tìm thấy wrapper an toàn, vẫn phải kiểm các call sites.** Một wrapper nhận `approvedPath` nhưng thực chất caller truyền raw `req.body.path` thì contract chưa được thực thi.

## 32. Static search chưa đủ: semantic scan, AST và call graph

Một grep/rg pattern thường có:

- **False positives:** `db.exec`, comments, test strings, security documentation.
- **False negatives:** import aliases, wrapper indirection, reflection, dynamic import, generated code, dependency tool invocation, command templates.

Các phương pháp bổ sung:

- **Language-aware AST queries** cho import/call expressions.
- **Static taint analysis** từ request/queue/config sources tới process sinks.
- **Interprocedural call graph** để trace wrappers.
- **CodeQL/Semgrep/linters** với rules cho ngôn ngữ/framework phiên bản phù hợp.
- **Dependency/SBOM review** khi thư viện gọi external tools.
- **Targeted instrumentation** ở process runner để xem code path thực tế trong test.
- **Manual review** đối với dynamic dispatch, scripts, CI YAML và plugin integration.

**Không báo “đã chứng minh không có shell invocation” chỉ vì static tool không tìm thấy issue**. Báo rõ coverage, exclusions và các vùng không thể phân tích.

## 33. Triage một kết quả search trước khi kết luận

Với mỗi candidate:

1. **Có thật là process execution API không?** `exec` có thể là SQL engine method.
2. **Có được gọi ở runtime đang review không?** Test-only, migration-only hay production?
3. **Đường execution reachable từ caller nào?** Public, authenticated, admin, background?
4. **Shell có được sử dụng không?** Xem API/options/executable.
5. **Input có thể ảnh hưởng gì?** Program, command source, flags, path, env, stdin?
6. **Có validation/authorization ở trước đó?** Có thể bị bypass không?
7. **Runtime privilege và side effects là gì?** File/network/secrets.
8. **Có tests nào xác nhận contract?** Không chỉ comment “safe”.
9. **Đầu ra và lỗi có lộ dữ liệu?**
10. **Khả năng sửa và mức ưu tiên?** Loại shell hay tạo typed wrapper?

Ghi trạng thái **confirmed risk / bounded risk / false positive with evidence / needs investigation**, tránh binary “safe/unsafe” khi thiếu dữ liệu.

## 34. Đọc một dòng code: ví dụ phân loại chính xác

| Ví dụ | Nhận định sơ bộ | Cần kiểm tiếp |
| --- | --- | --- |
| `exec("date")` | Shell invocation, không có input bên ngoài ở call site | Env, runtime, need for shell |
| `exec("date " + input)` | Shell injection candidate | Source, reachability, side effects |
| `execFile("/bin/date", [])` | Direct process invocation | Binary integrity, options/env |
| `spawn("sh", ["-c", command])` | Explicit shell invocation | Source `command` |
| `subprocess.run(argv,shell=False)` | Direct argv call | `argv[0]`, flags, paths |
| `ProcessBuilder("sh","-c",str)` | Shell invocation | Provenance of `str` |
| `exec.Command("git", args...)` | Direct process invocation | Untrusted subcommands/options and repo |
| `db.exec(sql)` | Không là OS process sink chỉ vì tên `exec` | SQLi review riêng |
| `eval(template)` | Code/template execution, không nhất thiết shell | Injection context riêng |
| `docker exec container tool` | Process inside container | Authorization, container privileges |
| `npm run build` | Chạy package script; có thể mở shell | package script, lifecycle hooks, CI |
| `Process.Start(startInfo)` | OS process creation | `FileName`, arguments, shell behavior |
| `fork(modulePath)` | Node child process | Module path/IPC/capabilities |
| `subprocess.run(["sh","-c",cmd])` | Shell dù `shell=False` | Source `cmd` |

**Không suy diễn mức nghiêm trọng từ tên API đơn lẻ.** Một hardcoded process call có thể được chấp nhận, nhưng nó vẫn cần inventory và owner.

## 35. Risk assessment theo source, sink và quyền

Một cách xếp ưu tiên có căn cứ:

| Điều kiện | Ưu tiên điều tra |
| --- | --- |
| Public untrusted input → shell command string → privileged worker | Rất cao |
| Tenant data stored → scheduled task → `sh -c` | Cao, second-order risk |
| Authenticated user → arbitrary executable/args API | Cao, tùy isolation/authorization |
| Fixed argv direct process, client-provided output path | Cao nếu path có thể ghi ngoài scope |
| Fixed executable + typed enum + scoped workspace + least privilege | Thấp hơn, nhưng cần test |
| Test-only process command trong isolated CI không có secrets | Đánh giá theo CI permissions |
| Generated documentation chỉ chứa từ `exec` | False positive nếu không runtime reachable |

Đánh giá cần bao gồm:

- Trust boundary và khả năng attacker chạm tới sink.
- Attack surface availability, privileges và exposure.
- Command side effects: đọc/ghi file, network, service management.
- Tenant separation và shared worker resources.
- Existing controls: typed argv, OS ACL, file sandbox, network egress, quotas.
- Detection/monitoring có thể phát hiện nhưng **không thay prevention**.

**Chỉ vì một function cần admin role để gọi không có nghĩa arbitrary shell command là chấp nhận được**. Role phải được authorize trên đúng action/resource, và runtime phải theo principle of least privilege.

## 36. Safe refactor: chuyển shell string sang typed argv

Mã cũ:

```javascript
import { exec } from "node:child_process";

function inspectUpload(rawPath) {
  return new Promise((resolve, reject) => {
    exec("file --mime-type " + rawPath, (error, stdout) => {
      if (error) reject(error);
      else resolve(stdout);
    });
  });
}
```

Hướng thay đổi (để review kiến trúc, không phải copy-run mọi môi trường):

```javascript
import { execFile } from "node:child_process";

const FILE_TOOL = "/usr/bin/file";

function inspectAuthorizedUpload(approvedAbsolutePath) {
  return new Promise((resolve, reject) => {
    execFile(
      FILE_TOOL,
      ["--mime-type", "--", approvedAbsolutePath],
      {
        shell: false,
        timeout: 5000,
        maxBuffer: 4096,
        cwd: "/opt/app",
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
      },
      (error, stdout) => {
        if (error) {
          // Đừng trả exception chứa cmd/stderr cho client.
          reject(new Error("INSPECTION_FAILED"));
          return;
        }
        // Parse theo output protocol; không forward raw stdout.
        resolve(stdout);
      }
    );
  });
}
```

**Chưa đủ nếu `approvedAbsolutePath` chỉ là tên đẹp:** caller vẫn phải authorize file ID/tenant, tránh symlink/path races và đảm bảo executable hỗ trợ `--`. `stdout` chưa được parse/validate trong ví dụ: caller phải chuyển thành typed result (ví dụ MIME enum) trước khi công bố. Nên tách một parser và test nó.

**Điểm review lớn:** loại bỏ việc dữ liệu user trở thành shell grammar, sau đó tiếp tục giới hạn option semantics, file scope, output và quyền.

## 37. Những anti-pattern khi “vá nhanh” shell injection

- Dùng `value.replace(";", "")` rồi tiếp tục `exec("tool " + value)`.
- HTML-escape hoặc URL-encode một argument rồi tin là shell-safe.
- Gọi `sh -c` với một chuỗi mà mọi ký tự đặc biệt đã bị regex blacklist.
- Đổi `exec` thành `spawn(...,{shell:true})` và tuyên bố đã dùng argv.
- Dùng `escapeShellArg` mà không hiểu dialect/argument semantics, rồi vẫn cho user chọn option/subcommand.
- Chấp nhận `../`/absolute path sau normalization chỉ vì không có dấu `;`.
- Đưa secrets vào command line rồi log raw exception.
- Coi container/sandbox là đủ dù worker chạy privileged.
- Bỏ timeout/stream caps vì công cụ chạy nhanh trên sample nhỏ.
- Kết luận “không có shell injection” nên bỏ kiểm tenant/object authorization.

**Ưu tiên xóa shell interpreter khỏi đường dữ liệu nếu không cần**, không chỉ cố cải thiện quoting trên một chuỗi command phức tạp.

## 38. Không phải lúc nào cũng bỏ được shell

Có các trường hợp nghiệp vụ thực sự cần chạy shell scripts: build runner, automation agent hoặc deployment system. Khi đó cần **capability model rõ ràng**:

1. Chỉ principal được cấp quyền mới có thể chạy action.
2. Không nhận command string từ public input nếu feature không phải remote execution.
3. Nếu thực sự cho arbitrary commands, dùng **isolated execution environment** có UID, namespaces/sandbox, filesystem mounts, network policy và time/resource caps.
4. Không truyền production secrets không cần thiết.
5. Có allowlist commands/jobs hoặc DSL thay vì full shell khi feasible.
6. Không ghép untrusted values vào script source.
7. Tách code/script được phê duyệt khỏi data inputs.
8. Ghi audit ai chạy, action nào, kết quả và correlation ID với retention/access controls.
9. Cấm cross-tenant runtime reuse nguy hiểm.
10. Thiết kế cancellation, kill process tree và artifact cleanup.

Một developer tool nội bộ có thể được phép chạy scripts như feature có chủ đích, nhưng nó không nên vô tình được public API thừa hưởng quyền đó.

## 39. Thực thi script đã được phê duyệt vẫn cần input contract

Ví dụ API chỉ cho chạy job cụ thể:

```typescript
type ApprovedJob =
  | { kind: "generatePdf"; documentId: string }
  | { kind: "resizeImage"; imageId: string; width: number };

function toWorkerCommand(job: ApprovedJob) {
  switch (job.kind) {
    case "generatePdf":
      return {
        program: "/opt/app/bin/render-pdf",
        args: ["--document-id", job.documentId],
      };
    case "resizeImage":
      return {
        program: "/opt/app/bin/resize-image",
        args: ["--image-id", job.imageId, "--width", String(job.width)],
      };
  }
}
```

**Chỉ là ví dụ typed mapping.** Trước khi chạy cần:

- Authorize `documentId/imageId` trên tenant và action.
- Validate `width` là integer trong range phù hợp.
- Không để `documentId` trở thành option/path qua các parser khác.
- Worker phải resolve ID tới server-owned scoped artifact.
- Tool path được pin và không writable bởi untrusted users.
- Job timeout, cancellation, resource limits và output policy.

Đây là cách **thu hẹp quyền năng**: thay một general shell runner bằng hai actions nghiệp vụ rõ ràng.

## 40. Code review finding: mẫu ghi bằng chứng cụ thể

Một finding chất lượng nên ghi:

```text
Finding ID: CR-OS-001
Category: Potential OS command injection

Source:
  HTTP request.body.filename, chưa xác minh tenant ownership

Propagation:
  controller -> conversionService -> queue payload
  -> renderWorker -> buildCommand

Sink:
  Node child_process.exec(commandText)

Evidence:
  raw filename được nối vào command string trước shell parse

Execution context:
  worker dùng shared service identity, có access tới file workspace

Possible impact:
  command syntax change; file/network side effects;
  potential cross-tenant resource exposure

Existing controls:
  API length validation; no typed argv; no scoped path resolution

Recommendation:
  authorize artifact ID, fixed executable,
  typed arguments, controlled workspace,
  least privilege + output/time limits

Validation plan:
  unit test argv/shell usage;
  integration test with fake tool;
  tenant A/B negative test;
  ensure no unsafe fallback
```

**Không cần đưa payload có khả năng gây hại hoặc secrets thật vào PR comment** để chứng minh risk. Đường dataflow và call site là bằng chứng kỹ thuật có ích hơn.

Nếu call site chưa xác minh được source/reachability, ghi **“needs investigation”** cùng lý do, không đánh dấu “confirmed exploitable” chỉ dựa vào tên hàm.

## 41. Unit test: assert execution contract, không chỉ output

Một hàm build command thuần giúp kiểm **program + argv + options** mà không thực sự tạo process:

```javascript
function createFileInspectSpec(approvedPath) {
  if (typeof approvedPath !== "string" ||
      !approvedPath.startsWith("/srv/jobs/")) {
    throw new TypeError("Path outside approved namespace");
  }

  return {
    program: "/usr/bin/file",
    args: ["--mime-type", "--", approvedPath],
    options: {
      shell: false,
      timeout: 5000,
      maxBuffer: 4096,
      cwd: "/srv/jobs",
      env: { PATH: "/usr/bin:/bin", LANG: "C" },
    },
  };
}
```

**Giới hạn ví dụ:** `startsWith("/srv/jobs/")` chỉ là **format guard**, **không đủ** chống symlink traversal, race hoặc xác minh quyền trên filesystem. Production phải dùng server-owned artifact IDs, OS permissions và path/ownership policy.

Unit test:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("file inspector uses a direct process", () => {
  const approvedPath = "/srv/jobs/job-a/upload file.txt";
  const spec = createFileInspectSpec(approvedPath);

  assert.equal(spec.program, "/usr/bin/file");
  assert.deepEqual(spec.args,
    ["--mime-type", "--", approvedPath]);
  assert.equal(spec.options.shell, false);
  assert.equal(spec.options.timeout, 5000);
  assert.equal(spec.options.cwd, "/srv/jobs");
});

test("unexpected path does not build a command", () => {
  assert.throws(
    () => createFileInspectSpec("/etc/secret.txt"),
    TypeError
  );
});
```

Unit test chứng minh **shape của command spec**, không chứng minh authorization, OS behavior hay một alternate code path không gọi `exec`. Cần thêm integration/authorization tests.

## 42. Python mock test: bắt hồi quy từ argv sang shell

Helper dùng dependency injection:

```python
import subprocess


def inspect_file(approved_path: str, run=subprocess.run):
    result = run(
        ["/usr/bin/file", "--mime-type", "--", approved_path],
        shell=False,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=5,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
    )
    if result.returncode != 0:
        raise RuntimeError("INSPECTION_FAILED")
    return result.stdout
```

Mock test, **không tạo OS process**:

```python
import subprocess
from unittest.mock import Mock


def test_argv_is_not_shell_command():
    run = Mock(return_value=subprocess.CompletedProcess(
        args=[], returncode=0, stdout=b"text/plain\n"
    ))

    result = inspect_file(
        "/srv/jobs/authorized-file.txt",
        run=run,
    )

    assert result == b"text/plain\n"
    args, kwargs = run.call_args

    assert args[0] == [
        "/usr/bin/file", "--mime-type", "--",
        "/srv/jobs/authorized-file.txt"
    ]
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 5
    assert kwargs["stderr"] is subprocess.DEVNULL
```

Chỉ kiểm **executable cố định, argv array, shell disabled và runtime options**. Helper chưa làm file authorization, stdout size cap hoặc DTO parsing; các bước đó thuộc domain/adapter production. Một PR đổi `shell=False` sang `shell=True` phải làm test thất bại.

## 43. Integration test với fake executable

Unit test có thể PASS dù wrapper production đi qua nhánh khác. Một integration test nên dùng **fake CLI do test sở hữu**, có output và exit code xác định:

```text
Authorized API request
  -> domain service
  -> command adapter
  -> fake executable
       records argv/env/cwd
       emits bounded known data
       exits with known status
  -> assert public DTO, audit, cleanup
```

Điều cần assert:

1. Chương trình được tạo đúng số lần quy định.
2. Không xuất hiện shell layer ngoài ý muốn.
3. Các values có spaces/quotes vẫn là **một argv item** khi contract cần.
4. Không có extra options từ input.
5. Không có executable path do client chọn.
6. Runtime env không chứa production secrets.
7. Working directory đúng workspace và file ownership.
8. Deadline, output caps, cancellation và cleanup hoạt động.
9. Unauthorized request không spawn process.
10. Tenant A không đọc/ghi artifact thuộc B.

**Không dùng shell để dựng fake tool nếu mục tiêu test là bảo đảm no-shell execution**. Dùng một test executable nhỏ phù hợp target OS, hoặc mock process creation ở adapter cộng với integration tests nền tảng.

## 44. Ma trận kiểm thử shell/process boundaries

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| S01 | Hành động hợp lệ | Approved program và argv |
| S02 | Invalid input type | Reject trước process creation |
| S03 | Empty argument | Theo business contract |
| S04 | Spaces/newline trong data | Không thành shell grammar |
| S05 | Quote characters | Không đổi argv splitting |
| S06 | Semicolon/pipe-looking text | Không thành shell operators |
| S07 | Command-substitution-looking data | Không thành command source |
| S08 | Argument bắt đầu dấu trừ | Không biến thành option trái phép |
| S09 | User tự chọn program path | Reject ngoài allowlist |
| S10 | User chọn subcommand | Map enum hoặc reject |
| S11 | Arbitrary env keys | Không merge raw env |
| S12 | CWD ngoài workspace | Reject |
| S13 | Path traversal | Không mở path ngoài scope |
| S14 | Symlink tới file ngoài | Filesystem ownership/race controls |
| S15 | Output path overwrite | Không ghi file ngoài quyền |
| S16 | User A yêu cầu file B | Không tạo process |
| S17 | Stored queue payload | Worker vẫn validate/authorize |
| S18 | CI branch từ PR | Không inject shell source |
| S19 | Make variable từ CI | Không arbitrary command |
| S20 | Container shell wrapper | Inventory và review |
| S21 | npm lifecycle hook | Quyền/inputs đúng policy |
| S22 | Windows batch/PowerShell | Platform semantics được test |
| S23 | `shell:true` sau refactor | Security test fail |
| S24 | Retry fallback qua `exec` | Không xảy ra |
| S25 | Unknown executable | Safe error, no raw details |
| S26 | Large stdout/stderr | Buffer cap và no leak |
| S27 | Timeout | Termination/cleanup |
| S28 | Client cancellation | Worker cancel theo policy |
| S29 | Tool ghi temporary file | Scoped storage/cleanup |
| S30 | Tool nhận URL | Destination/SSRF policy |
| S31 | Writable binary path | Integrity/OS permission |
| S32 | Unsafe `PATH` | Không binary hijack |
| S33 | Output giống HTML | Render như text |
| S34 | Output giống prompt instruction | Không nâng thành instruction |
| S35 | Errors có `cmd`/`stderr` | Không public |
| S36 | Log collector | Không thu secrets ngoài policy |
| S37 | Untrusted CI job | Không có prod secrets |
| S38 | Admin dùng normal feature | Action/resource authorization |
| S39 | Child spawns descendants | Process-tree limits |
| S40 | Process output → parser thứ hai | Contextual defense |
| S41 | Dynamic import/helper alias | Sink có trong inventory |
| S42 | Dependency upgrade | Regression test |
| S43 | Queue retry sau revoke | Không chạy ngoài scope |
| S44 | Unicode/path normalization | Đúng OS/locale semantics |
| S45 | Concurrent tenants | Không vượt shared resource budget |
| S46 | Script runtime bị sửa | Script integrity policy |
| S47 | Tool nhận stdin protocol | Data không thành script |
| S48 | Role thiếu quyền | Không retry elevated |
| S49 | Endpoint có nhiều sinks | Test mọi branches |
| S50 | Feature flag bật shell path | Covered by review/tests |

Không dùng bảng này để chạy commands phá hoại lên hệ thống thật. **Fake executable và synthetic fixtures** đủ để đánh giá data/argv separation cùng giới hạn process trong test có quyền.

## 45. Case study: ứng dụng chuyển tài liệu SaaS đa tenant

Một SaaS cho người dùng upload tài liệu và chuyển thành PDF. API tạo queue job, worker chạy công cụ chuyển đổi.

### 45.1. Phiên bản có rủi ro

```javascript
// KHÔNG AN TOÀN:
const cmd =
  "/opt/bin/convert-doc " + job.sourcePath +
  " --format " + job.format +
  " --out " + job.destination;

await execAsync(cmd);
```

Những vấn đề độc lập:

1. `execAsync` thực thi **shell command string**.
2. File path có thể không thuộc tenant của caller.
3. `format` có thể thành option/command syntax.
4. `destination` có thể làm overwrite tệp ngoài scope.
5. Worker có thể chạy với credentials quá rộng.
6. Không có giới hạn timeout/output/CPU/disk.
7. Raw stderr/errors có thể vào job status hoặc logs.
8. Queue payload có thể đến từ nhiều entrypoints không cùng validation contract.

**Lỗi dễ bị bỏ sót** nếu reviewer chỉ search trong controller: `child_process` import nằm ở shared conversion library.

### 45.2. Cách review

```text
1. Inventory API + scripts + wrappers.
2. Trace controller -> queue -> worker -> process sink.
3. Map reportId/format/destination provenance.
4. Verify shell behavior, argv, cwd, env, privileges.
5. Check tenant authorization and file ownership.
6. Check errors, stdout/stderr, output artifacts.
7. Inspect fallback/retry and platform-specific paths.
8. Build negative tests and agree remediation.
```

### 45.3. Thiết kế đích

```text
Authenticate and authorize tenant/document/action
  -> validate input schema + size
  -> server resolves scoped artifact IDs
  -> queue typed job with requester, expiry, budget
  -> worker rechecks permissions
  -> fixed executable + typed argv
  -> low-privilege isolated process
  -> timeout/CPU/RAM/output/network limits
  -> private result artifact + retention
  -> safe public status/error code
```

Một skeleton:

```javascript
import { execFile } from "node:child_process";

const FORMATS = new Set(["pdf", "png"]);

function runConversion(approvedInput, approvedOutput, format) {
  if (!FORMATS.has(format)) {
    throw new TypeError("Unsupported format");
  }

  return new Promise((resolve, reject) => {
    execFile(
      "/opt/bin/convert-doc",
      [
        "--input", approvedInput,
        "--format", format,
        "--output", approvedOutput,
      ],
      {
        shell: false,
        timeout: 10000,
        maxBuffer: 4096,
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
        cwd: "/srv/conversion-work",
      },
      (error) => {
        if (error) reject(new Error("CONVERSION_FAILED"));
        else resolve({ status: "completed" });
      }
    );
  });
}
```

Đây là **skeleton**: các biến `approvedInput/approvedOutput` phải đến từ trusted artifact service và filesystem authorization; flags/argument boundaries tùy executable. Timeout không nhất thiết dừng toàn bộ descendants; production cần OS-specific resource supervision.

### 45.4. Acceptance criteria

- User A không chuyển dữ liệu tenant B.
- No-shell contract được xác minh ở process adapter.
- Không có raw options/executable/paths từ client.
- Worker không chạy root/admin khi không cần.
- Paths và artifacts scoped, không overwrite ngoài quyền.
- stdout/stderr/exception không lộ qua API.
- Process có quota/timeout/cancellation.
- Fake CLI test xác minh argv/env/cwd.
- Retry/fallback không dùng shell thiếu kiểm soát.
- Dependency/runtime upgrades chạy lại regression suite.

## 46. Second-order injection: dữ liệu đã lưu vẫn có thể đến shell

Một chuỗi được lưu trong database, queue hoặc file cấu hình không trở thành trusted chỉ vì đã được serialize:

```text
User nhập filename/report title
  -> database stores data
  -> scheduled export đọc field
  -> script generator ghép field vào command
  -> shell chạy trong worker quyền cao
```

Điểm reviewer cần theo dấu:

- Ai được phép tạo/sửa dữ liệu gốc?
- Những jobs nào tiêu thụ dữ liệu đó?
- Input validation ban đầu có đúng với **command context về sau** không?
- Worker có revalidate/re-authorize theo policy hiện tại không?
- Data có bị decode/normalize trước khi nối vào shell không?
- Có đường fallback biến typed data thành raw command text không?
- Job logs/artifacts có chứa command output nhạy cảm không?

**Database storage/JSON serialization không phải sanitization**. Một script template, cron job hay ETL worker đọc dữ liệu cũ vẫn cần giữ đúng ranh giới data-versus-syntax.

## 47. Dependencies và SDKs có thể gọi process ở tầng ẩn

Một số thư viện xử lý ảnh, video, PDF, archive, Git/VCS, antivirus, OCR, test tooling hoặc code generation có thể dùng CLI tool bên ngoài.

Các câu hỏi cần trả lời trước khi tin dependency:

1. Package/version cụ thể có gọi executable nào không?
2. Có shell wrapper hay dùng argv trực tiếp?
3. User data có trở thành command string, URL, input/output path hay flags không?
4. Có giới hạn stdout/stderr, timeout, memory, process count không?
5. Có hỗ trợ worker sandbox/isolated temp directory không?
6. Error/callback có chứa raw tool output hoặc command line không?
7. Có OS-specific fallback sang shell hoặc batch scripts không?
8. Package hooks/install scripts có chạy trong CI với secrets không?
9. Có security advisories và fixes liên quan không?
10. Có thể thay bằng library/API không cần external process không?

**Không gán lỗ hổng cho dependency chỉ từ tên thư viện.** Nếu source/behavior chưa được xác minh, ghi rõ **verification gap**, owner và kế hoạch kiểm tra ở adapter/test môi trường có quyền.

## 48. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Tìm `exec(` là đủ” | Còn spawn, wrappers, aliases, scripts, CI, dependencies |
| “`shell:false` là an toàn tuyệt đối” | Vẫn có option/path/executable/env/capability risks |
| “Java `Runtime.exec(String)` chính là `sh -c`” | Semantics của Java API khác explicit shell |
| “Go `exec.Command` luôn gọi shell” | Không tự gọi shell trừ khi executable là shell |
| “Có dấu `;` là chắc chắn khai thác thành công” | Cần xác minh source, shell parsing và reachability |
| “Không có ký tự lạ thì hết command injection” | Argument/path/privilege abuse còn tồn tại |
| “HTML escape là đủ cho shell” | Encoding theo ngữ cảnh khác nhau |
| “Chỉ có shell quoting mới sửa được lỗi” | Direct argv/typed API thường giảm rủi ro hơn |
| “Dùng `--` là an toàn với mọi tool” | Phụ thuộc CLI parser và vị trí của option terminator |
| “Absolute executable path là đủ” | Cần binary integrity, permissions và runtime restrictions |
| “Path normalized nghĩa có quyền truy cập” | Canonicalization không thay authorization |
| “CI là nội bộ nên không có untrusted data” | Branch, PR, commit, imported files có thể không tin cậy |
| “Docker/Kubernetes đều chạy string qua shell” | Tùy shell/exec form và explicit interpreter |
| “Trong container thì không có side effects nguy hiểm” | Mounts, secrets, egress và privileges quyết định |
| “Parameterized SQL làm cả shell invocation an toàn” | Mỗi interpreter/sink có grammar riêng |
| “Không log output thì command không có tác động” | Process có file/network/mutation side effects |
| “Admin dùng app nên có quyền chạy arbitrary commands” | Action/resource authorization vẫn cần |
| “Chỉ test controller là đủ” | Shared worker/retry/scheduled task còn sinks |
| “Static scanner không báo nên code không gọi shell” | Scanner có coverage/alias/dynamic limitations |
| “Dependency không import trong controller thì vô hại” | Internal SDK/tool có thể tạo process |
| “Đổi `exec` sang `spawn` là đã sửa” | `spawn(...,{shell:true})` vẫn dùng shell |
| “DB records luôn là trusted values” | Second-order command injection vẫn tồn tại |

## 49. Checklist tổng hợp “Find shell invocation”

1. Đã xác định repo/scope/commit range/runtime platforms và entrypoints chưa?
2. Đã tìm imports/calls tới process APIs theo mọi ngôn ngữ trong scope chưa?
3. Đã tìm `sh -c`, `bash -lc`, `cmd /c` và PowerShell execution flags chưa?
4. Đã inspect Node `exec/execFile/spawn/fork`, Python `subprocess/os.system`, Java `ProcessBuilder/Runtime.exec`, Go `os/exec` chưa?
5. Đã xem PHP/Ruby/.NET nếu hiện diện trong codebase chưa?
6. Đã trace helpers, aliases, wrappers và call graph tới sink chưa?
7. Đã rà scripts, Makefile, package scripts, Dockerfiles, entrypoints và CI jobs chưa?
8. Đã đánh giá dependencies có thể tạo process nội bộ chưa?
9. Đã phân biệt production, migration, CI-only, test fixture bằng evidence chưa?
10. Đã trace source HTTP/queue/DB/file/config/env tới executable và argv chưa?
11. Shell parser có được gọi trực tiếp/qua `shell:true` không?
12. Có dữ liệu không tin cậy được nối vào command source không?
13. Executable path có server-owned registry, integrity và OS permissions không?
14. CLI arguments có fixed flags, typed values và option policy không?
15. `--` có được dùng khi được tool hỗ trợ, đúng vị trí không?
16. Caller có quyền lựa chọn subcommand/program ngoài contract không?
17. `cwd`, `PATH`, env và runtime load paths được hạn chế không?
18. Input/output files có object authorization, path safety và race controls không?
19. Network destinations có SSRF protections và egress restrictions không?
20. Process identity có least privilege, filesystem mounts và secrets tối thiểu không?
21. Có stdout/stderr/exception bị gửi HTTP/log/APM không?
22. Output artifacts/download APIs có tenant/field permissions không?
23. Có timeout, CPU/RAM/disk/output/concurrency budgets không?
24. Có cancellation và descendants cleanup đúng target OS không?
25. Retry/fallback có thể đổi từ argv sang shell không?
26. Có reflection/dynamic plugin/executable config chưa kiểm chứng không?
27. CI có đưa PR/branch/commit text trực tiếp vào shell source không?
28. Untrusted CI jobs có bị tách khỏi production secrets không?
29. Có unit tests assert program, argv và shell option không?
30. Có integration tests với fake CLI và target OS không?
31. Có negative tests cho option-looking data, path và cross-tenant files không?
32. Authorization denial có chứng minh **không tạo process** không?
33. Timeout/output/error paths có test no-leak và cleanup không?
34. Dependency/OS/runtime upgrades có chạy regression tests không?
35. Findings có evidence source → propagation → sink → privilege → impact không?
36. False positives/gaps chưa đủ dữ liệu có được ghi riêng không?
37. Nếu output chuyển tiếp vào HTML/SQL/CSV/LLM, có review sink thứ hai không?
38. Có logging/privacy policy và retention phù hợp không?
39. Có owner được chỉ định cho mọi command runner và accepted risk không?
40. Báo cáo có nói đúng **phạm vi đã xác minh**, không tuyệt đối hóa “đã quét mọi thứ” không?

## 50. Bài thực hành tự đánh giá

Một nhóm phát triển có hàm:

```javascript
import { spawn } from "node:child_process";

function exportReport(input) {
  return spawn(
    "sh",
    ["-c", "report-tool --id " + input.reportId],
    {
      env: { PATH: process.env.PATH },
      cwd: input.directory,
    }
  );
}
```

### Câu hỏi

1. Tại sao `spawn` không khiến code này tự động an toàn?
2. Input nào trở thành shell source?
3. Input nào điều khiển working directory?
4. `PATH` có thể ảnh hưởng executable được tìm thấy thế nào?
5. Process permissions làm tăng/giảm blast radius ra sao?
6. Nếu `reportId` đến từ queue, đó có phải trusted source không?
7. Vì sao chỉ loại dấu `;` và dấu nháy không đủ?
8. Đề xuất refactor về fixed executable/typed argv.
9. Nêu ba test assertions bắt việc quay lại shell.
10. Nếu report-tool truy cập mạng/ghi file, cần policy bổ sung nào?

### Gợi ý

`spawn("sh", ["-c", ...])` **chủ động gọi shell**. `reportId` được nối vào command source; `directory` điều khiển `cwd`; `PATH` ảnh hưởng executable lookup. Queue data không tự trusted. Hướng sửa là authorize report ID/action/tenant, server-owned workspace, fixed executable + typed argv, minimal env, timeout/output limits, least privilege. Unit tests phải thấy **program không phải shell**, argv chính xác, unauthorized request không spawn process; integration test có fake tool và kiểm output artifacts.

## 51. Ghi nhớ

**Find shell invocation** là quy trình kiểm kê và xác minh **mọi điểm mở shell hoặc tạo tiến trình**, không phải một lần tìm chuỗi `exec(`.

```text
1. Inventory sources, languages, runtime entrypoints
2. Search APIs, imports, aliases, shell binaries, scripts
3. Trace wrappers, call graph, queues, DB and dependencies
4. Confirm shell behavior under actual OS/runtime
5. Map untrusted values to program/argv/cwd/env/stdin/files
6. Assess authorization, privileges, side effects, outputs
7. Refactor to approved executable + typed argv/DSL
8. Add isolation, time/resource limits and safe error handling
9. Test with mocks/fake CLI and cross-tenant negative cases
10. Record evidence, residual risk and regression owner
```

**Shell injection** xuất hiện khi dữ liệu không tin cậy bị diễn giải như **shell syntax**. **Argument injection** vẫn có thể xảy ra khi không có shell. **Executable hijacking, path traversal, SSRF, thiếu authorization và output leakage** là những rủi ro khác cần kiểm soát độc lập.

Ưu tiên **safe process API, executable cố định, typed arguments, quyền theo action/object/tenant, least privilege và giới hạn tài nguyên**. Một grep không trả kết quả chưa chứng minh tất cả process sinks đã biến mất.

Một code review thành công phải trả lời được: **Ai điều khiển dữ liệu? Dữ liệu đi qua parser nào? Tiến trình nào thực sự chạy? Bằng quyền gì? Tạo ra tác động nào? Và test nào sẽ báo lỗi nếu ranh giới đó bị phá trong tương lai?**







