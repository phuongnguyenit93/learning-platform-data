# Không lộ command output: bảo vệ stdout, stderr và lỗi tiến trình khỏi rò rỉ dữ liệu

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **command output** gồm những gì, phân biệt stdout, stderr, exit status, exception, trace, file artifact và side effect của tiến trình.
2. Hiểu vì sao đưa output của một OS command trở lại **HTTP response, GraphQL error, log, dashboard, telemetry hoặc thông báo UI** có thể gây rò rỉ bí mật.
3. Phân biệt **ngăn OS command injection** với **không làm lộ output của command**: hai biện pháp hỗ trợ nhưng không thay thế nhau.
4. Thiết kế **public error contract** ổn định với thông báo chung, error code và correlation ID thay vì phản chiếu raw stderr/stdout.
5. Sử dụng API gọi tiến trình với **executable/arguments được kiểm soát**, không qua shell khi không cần, timeout, môi trường tối thiểu và stdout/stderr theo nhu cầu nghiệp vụ.
6. Tránh ngộ nhận **không trả output cho client** đồng nghĩa bí mật đã an toàn: logs, traces, CI artifacts, crash reports và files có thể là kênh rò khác.
7. Áp dụng **structured logging, field allowlist, redaction có giới hạn, least privilege, retention và access control** cho dữ liệu vận hành.
8. Thiết kế một dịch vụ chỉ trả **kết quả nghiệp vụ đã parse/validate**, không trả bất kỳ output hoặc diagnostic thô nào từ child process.
9. Nhận biết những tác động thứ cấp như **log forging, ANSI terminal escape, XSS khi hiển thị output, prompt injection khi gửi output vào LLM**, secret exposure và resource exhaustion.
10. Viết unit/integration tests xác minh **không có secret, arguments, stderr hoặc trace nội bộ trong response, logs công khai và events** khi command thành công, thất bại, timeout hoặc bị từ chối.

## 1. "Không lộ command output" có nghĩa gì?

Trong một ứng dụng web, worker hoặc API, đôi khi backend phải chạy một **chương trình hệ điều hành**: chuyển đổi tệp, tạo thumbnail, kiểm tra định dạng, gọi một công cụ báo cáo hoặc thực thi utility đã được kiểm soát. Chương trình có thể xuất ra thông tin qua nhiều kênh.

**Không lộ command output** là nguyên tắc không đưa những thông tin thô từ command — đặc biệt **stdout, stderr và diagnostic messages** — tới những người nhận hoặc hệ thống không có quyền và không cần chúng. Khi cần một kết quả, ứng dụng phải biến output thành **dữ liệu nghiệp vụ có schema, phạm vi và quyền rõ ràng**.

Ví dụ luồng nguy hiểm:

```text
HTTP request
  -> service chạy một OS command
  -> command thất bại và trả stderr
  -> service gửi nguyên stderr trong HTTP 500 body
  -> client thấy đường dẫn nội bộ, secrets, arguments, system details
```

Phòng vệ phù hợp:

```text
HTTP request
  -> parse/validate + authorize
  -> dùng safe process API với argv/timeout/env cố định
  -> quan sát exit code + output được hạn chế theo contract
  -> map lỗi thành public error code chung
  -> ghi structured telemetry tối thiểu vào kênh có ACL
  -> client chỉ nhận kết quả/nguyên nhân được phép tiết lộ
```

Nguyên tắc này **không đòi hỏi cấm mọi thông tin liên quan đến command**. Nếu business cho người dùng tải một bản báo cáo hoặc xem trạng thái job, có thể cung cấp **kết quả đã được kiểm tra và cho phép**, thay vì raw diagnostic của hệ điều hành.

## 2. Vì sao chủ đề thuộc Error handling trong phòng chống injection?

Khi dữ liệu không tin cậy làm thay đổi **lệnh, tham số hoặc cú pháp thực thi**, hệ thống có thể gặp **OS command injection** hoặc **argument injection**. Nhưng ngay cả khi lệnh đã được gọi an toàn, **đường xử lý lỗi** vẫn có thể trở thành kênh tiết lộ thông tin.

Một sai lầm điển hình:

```python
# KHÔNG AN TOÀN: ghép dữ liệu thành shell command và trả lỗi thô.
import subprocess

def convert_file(user_filename: str):
    command = "converter --input " + user_filename
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return {"error": result.stderr}  # Rò diagnostic.
    return {"output": result.stdout}
```

Đoạn này có **ít nhất hai lỗi độc lập**:

1. Input có thể ảnh hưởng cú pháp shell vì `shell=True` và nối chuỗi raw.
2. Ngay cả khi command không bị injection, raw `stdout`/`stderr` có thể chứa đường dẫn, thông tin runtime, dữ liệu riêng, thông điệp của utilities hoặc nội dung tệp.

**Ẩn output không chữa command injection.** Một command bị điều khiển có thể còn gây **ghi/xóa file, outbound network request, sửa dữ liệu hoặc persistence** mà không cần phản hồi kết quả về HTTP.

**Ngăn command injection không tự giải quyết output exposure.** Một chương trình với argv cố định vẫn có thể in credential, config, PII hoặc thông tin hệ thống ra stderr.

## 3. Threat model: ai điều khiển, ai đọc và bí mật nằm ở đâu?

Trước khi sửa một luồng thực thi, xác định:

- **Nguồn input:** HTTP form/body/query, filename, CLI option, DB blob, URL, queue payload, uploaded file, webhook hoặc output từ một tool khác.
- **Người được phép:** user thường, tenant admin, support operator, developer, service account, CI worker.
- **Command:** utility có executable path, arguments, working directory, environment và quyền filesystem/network cụ thể.
- **Đầu ra:** stdout, stderr, exit code, temp files, output artifacts, exception, stack trace, progress callback, logs và traces.
- **Người tiêu thụ:** client browser, downstream API, log aggregator, dashboard, third-party error tracker, customer support, automation hoặc LLM.
- **Tài sản nhạy cảm:** access token, passwords, private keys, connection strings, internal hostnames, file paths, customer records, environment variables, command arguments, database identifiers.
- **Ranh giới tenant:** command có xử lý artifact của tenant A và B trong cùng worker/process không?
- **Tác động:** confidentiality leak, privilege escalation, information gathering, stored log injection, DoS, unintended file/network side effects.

Một command chạy với quyền cao có thể in rất nhiều dữ liệu mà một user chỉ có quyền sử dụng **một chức năng nhỏ** không được phép nhìn thấy.

**Không giả định output “chỉ dùng debug” nên vô hại.** Khi debug mode bật ở production hoặc stack trace được trả về trong API lỗi, debug output vẫn là một security boundary.

## 4. Những kênh output khác nhau

| Kênh | Vai trò bình thường | Nguy cơ rò |
| --- | --- | --- |
| **stdout** | Kết quả data/progress của tiến trình | Secrets, records, nội dung tệp, kết quả query |
| **stderr** | Errors/warnings/diagnostics | Full command line, path, config, PII, exception |
| **Exit code** | Thành công/thất bại theo contract công cụ | Side channel cho sự tồn tại/quyền/trạng thái |
| **Exception object** | Biểu diễn lỗi trong runtime gọi child process | Chứa `cmd`, `stdout`, `stderr`, paths, errno |
| **Stack trace** | Debug flow/internal call chain | Đường dẫn code, versions, object IDs, parameters |
| **Temporary files** | File trung gian/output artifacts | Data tồn tại sau lỗi, sai permissions, cross-tenant reuse |
| **Files được lệnh ghi** | Result files, reports, caches | Lưu data ở location ngoài policy |
| **Logs/telemetry** | Quan sát vận hành | Raw output được gửi sang hệ thống thứ ba |
| **Progress callbacks** | Cập nhật trạng thái cho user | Tool progress lines có thể chứa filename/secret |
| **Process tree/child jobs** | Các tiến trình phụ | Output và side effects ngoài command wrapper |
| **Traces/metrics** | APM spans, labels, tags | Arguments hoặc output được ghi làm trace attributes |

Một `returncode != 0` không đồng nghĩa `stderr` an toàn để xuất cho client. Ngược lại, tiến trình trả `0` vẫn có thể in warnings chứa dữ liệu nhạy cảm hoặc dữ liệu bị điều khiển.

**Cần xác định rõ output nào là business result, output nào là implementation diagnostic.** Không dùng `stderr` làm thông báo sản phẩm theo mặc định.

## 5. Dữ liệu nào thường vô tình lọt vào stderr?

Nhiều utilities in ra diagnostic phục vụ người vận hành:

```text
Cannot open /srv/customers/tenant-a/invoice-2026.pdf
Failed to connect to db.internal.example:5432
Usage: tool --input PATH --output PATH [flags]
Command failed with option --token=[REDACTED-IN-REAL-LOG]
Unexpected format at /tmp/uploads/9a2b.../source.xml
```

Những chuỗi trên là **minh họa nội dung nhạy cảm**, không phải thông báo tiêu chuẩn của mọi tool. Bản thực tế có thể tiết lộ:

- Absolute filesystem paths, usernames, home directories và container mount names.
- Secret qua arguments hoặc environment, đặc biệt khi tool tự log toàn bộ invocation.
- File contents/snippets của dữ liệu upload.
- Tên DB, service nội bộ, endpoint, host, port, proxy settings.
- Dependency/version details hữu ích cho reconnaissance.
- Tenant identifiers hoặc record keys.
- Tracebacks và command invocation paths.
- Nội dung stdout được một wrapper chuyển sang stderr khi gặp lỗi.

Một người tấn công có thể **chủ động kích hoạt command failure** bằng file sai định dạng, tham số ranh giới hoặc nội dung gây lỗi, để nhận diagnostics. Vì vậy xử lý lỗi phải an toàn **chính lúc tool thất bại**, không chỉ ở đường thành công.

## 6. Các anti-pattern ở HTTP handler

Những mẫu sau thường làm lộ command output:

```javascript
// KHÔNG AN TOÀN: phản chiếu raw stdout/stderr ra public response.
res.status(500).json({
  error: error.message,
  detail: error.stderr,
  output: error.stdout,
  command: error.cmd,
  stack: error.stack,
});
```

```python
# KHÔNG AN TOÀN: output của tiến trình trở thành HTTP response.
return {
    "ok": False,
    "details": completed.stderr.decode("utf-8", errors="replace"),
    "stdout": completed.stdout.decode("utf-8", errors="replace"),
}
```

```text
Untrusted request
  -> helper raises exception
  -> global error middleware serializes entire exception object
  -> browser/API caller nhận args, stderr, stack và internal paths
```

Ngay cả thông báo kiểu `str(exception)` hoặc `error.message` cũng có thể chứa text do child process tạo. **Không có quy tắc tổng quát rằng message của một exception luôn an toàn để công bố.**

Giải pháp là **mapping lỗi sang một danh sách error codes public** và giữ diagnostics ở kênh nội bộ có quyền, hạn chế dữ liệu.

## 7. Thiết kế lỗi công khai: mã ổn định, thông điệp tối thiểu

Một API có thể định nghĩa các lỗi công khai:

| Mã lỗi | HTTP status ví dụ | Nội dung client được phép biết |
| --- | ---: | --- |
| `INVALID_INPUT` | 400 | Định dạng đầu vào không được hỗ trợ |
| `UNAUTHORIZED` | 401 | Cần xác thực |
| `FORBIDDEN` | 403 | Không được phép dùng tính năng/tài nguyên |
| `NOT_FOUND` | 404 | Tài nguyên không tìm thấy theo policy |
| `PROCESSING_FAILED` | 422 hoặc 500 tùy contract | Không thể xử lý tệp |
| `PROCESSING_TIMEOUT` | 503/504 tùy tầng | Xử lý vượt giới hạn |
| `RESOURCE_LIMIT` | 413/429/422 tùy contract | Kích thước hoặc quota vượt giới hạn |
| `INTERNAL_ERROR` | 500 | Đã xảy ra lỗi xử lý |

Các status codes **chỉ là gợi ý minh họa**, phải thống nhất với API/transport semantics cụ thể. Đặc biệt, không trả `FORBIDDEN` cùng chi tiết nội bộ giúp user suy ra những object mà họ không có quyền biết là tồn tại.

Một response ổn định:

```json
{
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Không thể xử lý tệp đã gửi.",
    "requestId": "req-9e3a"
  }
}
```

**Không có** `stderr`, raw command line, stack trace hoặc output artifact path trong response. `requestId` là identifier do server tạo và có thể dùng để đối chiếu với audit nội bộ.

Không cho client tự đặt `requestId` không kiểm soát rồi dùng nó làm quyền truy cập vào log hoặc metadata.

## 8. Phân loại lỗi không nhất thiết phải đọc hoặc công bố stderr

Một ứng dụng có thể phân loại lỗi theo **thông tin có cấu trúc do chính ứng dụng kiểm soát**:

- Body file chưa đạt schema/type/size policy → `INVALID_INPUT`.
- Người gọi không có quyền thực hiện action → `FORBIDDEN`.
- Child exit code khác 0 → `PROCESSING_FAILED`.
- Deadline bị vượt → `PROCESSING_TIMEOUT`.
- OS không tạo được process → `INTERNAL_ERROR`.
- Resource quota bị vượt → `RESOURCE_LIMIT`.
- Output business data không đúng schema → `PROCESSING_FAILED`.

Nếu tool có **documented machine-readable exit codes** hoặc JSON result contract, server có thể map một số code thành public lỗi cụ thể sau khi review quyền và side channels. **Không phân loại lỗi bằng cách in toàn bộ stderr ra API hoặc regex tùy tiện trên diagnostic text.**

Một lỗi public nên giúp client biết có nên sửa input/thử lại/liên hệ hỗ trợ, **không cung cấp thông tin vượt quyền về môi trường thực thi**.

## 9. Cách tốt nhất khi không cần output: không thu thập output

Nếu service chỉ cần biết công việc có hoàn tất hay không, **không cần capture stdout/stderr**.

Ví dụ Python: utility được gọi với **executable cố định và arguments đã được kiểm soát**, và output bị bỏ tại process boundary:

```python
import subprocess
from enum import Enum


class JobOutcome(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


def run_fixed_housekeeping() -> JobOutcome:
    # Đây là binary/path cố định do deploy kiểm soát.
    argv = ["/usr/local/bin/safe-housekeeping", "--mode", "verify"]

    try:
        completed = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=5,
            shell=False,
            env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        )
    except subprocess.TimeoutExpired:
        return JobOutcome.TIMED_OUT
    except OSError:
        return JobOutcome.FAILED

    return (
        JobOutcome.COMPLETED
        if completed.returncode == 0
        else JobOutcome.FAILED
    )
```

**Đây là skeleton cho một command giả định đã được kiểm soát**, không phải lời mời chạy executable bất kỳ:

- `stdout=DEVNULL` và `stderr=DEVNULL` tránh capture output vào ứng dụng; không gửi cho client.
- `stdin=DEVNULL` tránh command đọc input bất ngờ từ process cha.
- `shell=False` tránh yêu cầu một shell diễn giải một chuỗi lệnh.
- `argv` cố định; không có user-controlled option hoặc executable.
- `timeout` hạn chế một số kịch bản treo; child processes/OS side effects có thể cần cancellation và process-tree control riêng.
- `env` tối thiểu để giảm rò secrets trong environment, nhưng phải phù hợp executable và runtime thực.
- Exception được **phân loại**, không làm lộ `str(exc)`.

**Caveat:** Chặn stdout/stderr ở process này không ngăn tool **ghi trực tiếp file, journal, network hoặc tạo child process có output/side effects riêng**. Việc chọn command và quyền runtime vẫn rất quan trọng.

## 10. Chỉ cần kết quả nghiệp vụ: output phải có schema

Có những trường hợp tool phải xuất ra data để service sử dụng. Ví dụ một utility được tin cậy trả **kích thước ảnh** ở định dạng JSON:

```json
{
  "width": 1280,
  "height": 720
}
```

Ứng dụng nên:

1. Chạy **utility cố định, arguments và đường dẫn theo allowlist**.
2. Giới hạn thời gian, bộ nhớ, output bytes và concurrency.
3. Chỉ capture đúng kênh cần thiết, không gom stderr vào business data.
4. Parse output theo **schema strict**, reject field lạ/kiểu/range sai.
5. Chỉ trả kết quả business đã validate: `width` và `height`.
6. Không trả raw text, lời cảnh báo hoặc command invocation.
7. Không log raw stdout dưới danh nghĩa “debug helpful”.
8. Chỉ xử lý file mà principal/tenant có quyền truy cập.

Luồng tốt:

```text
Trusted image inspector stdout (untrusted-as-data)
  -> bytes cap
  -> JSON parser
  -> strict schema: width/height integer range
  -> typed DTO
  -> authorized API response
```

Output từ một binary **không mặc nhiên có quyền làm thay đổi policy**. Nếu response được đưa vào một prompt hoặc template ở bước tiếp theo, nó vẫn là **untrusted data** theo đúng boundary.

## 11. Stdout và stderr: tách riêng để tránh lẫn data với diagnostics

Nhiều process wrappers có tùy chọn **gộp stderr vào stdout**. Điều đó tiện khi chạy tương tác nhưng nguy hiểm cho machine-readable protocols:

```python
# Không phù hợp cho JSON-only stdout protocol:
# stderr=subprocess.STDOUT
```

Nếu stderr được ghép vào stdout, một warning hoặc error banner có thể:

- Làm JSON parse thất bại.
- Vô tình được forward như một phần của result.
- Được lưu vào tệp/dataset mà user tải xuống.
- Được xử lý như lệnh/trang HTML khi chuyển tới sink khác.
- Gây output resource exhaustion.

**Ưu tiên hợp đồng rõ:** stdout là business protocol đã được định nghĩa, stderr là diagnostics nội bộ không được phát công khai. Với công cụ không có phân biệt này, tạo wrapper/adaptor và giới hạn output theo contract.

Nếu business yêu cầu stream terminal log cho **người vận hành được cấp quyền**, đó là một feature khác cần ACL, filtering, terminal safety và quota; không dùng lại raw stdout của một public API.

## 12. Vì sao capture_output=True hoặc exec-style buffering cần hạn mức?

Một số API rất tiện:

```python
subprocess.run(argv, capture_output=True, text=True)
```

hoặc Node:

```javascript
execFile(file, args, callback);
```

Nhưng **capture vào memory** có thể bị lợi dụng để gây **resource exhaustion** nếu tool in dữ liệu rất lớn, nhất là khi input của client kích hoạt một vòng lặp hoặc dump nhiều records.

Phân biệt hai vấn đề:

- **Confidentiality:** output có đến HTTP response/log/traces không?
- **Availability:** process wrapper có buffer không giới hạn hoặc child bị treo không?

Nếu biết output sẽ ngắn theo protocol, có thể dùng buffered capture với **maxBuffer/timeout** và strict schema. Với output không có bound đáng tin, cần **streaming limiter, bounded file/storage và process termination** khi vượt quota, không dùng `subprocess.run(capture_output=True)` mà tự tin “sẽ không lớn”.

**Đừng dùng `stdout=subprocess.PIPE` rồi đọc không giới hạn** chỉ vì dự định không trả nội dung cho client. Capture bản thân nó đã là một loại xử lý dữ liệu và tiêu thụ tài nguyên.

## 13. Node.js: execFile có timeout/maxBuffer và không trả diagnostics thô

Ví dụ một service dùng một tool nội bộ đã kiểm soát để đọc **metadata ảnh**. Ví dụ giả định tool hỗ trợ `--json` và `--` (dấu kết thúc options); hãy kiểm tra **tài liệu thật của executable** trước khi áp dụng.

```javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const INSPECTOR = "/opt/app/bin/inspect-image";

class ProcessingFailed extends Error {
  constructor(code = "PROCESSING_FAILED") {
    super(code);
    this.name = "ProcessingFailed";
    this.publicCode = code;
  }
}

async function inspectAuthorizedImage(approvedAbsolutePath) {
  // approvedAbsolutePath đã được giải quyết/authorize ở lớp khác.
  // Không chấp nhận raw req.body.path ở đây.

  let stdout;
  try {
    const result = await execFileAsync(
      INSPECTOR,
      ["--json", "--", approvedAbsolutePath],
      {
        shell: false,
        timeout: 5000,
        maxBuffer: 8192,
        encoding: "utf8",
        windowsHide: true,
        env: {
          PATH: "/usr/bin:/bin",
          LANG: "C",
        },
        cwd: "/opt/app",
      }
    );
    stdout = result.stdout;
    // result.stderr KHÔNG được công khai.
  } catch (_error) {
    // Không gọi _error.message, _error.stdout, _error.stderr, _error.cmd.
    throw new ProcessingFailed();
  }

  let obj;
  try {
    obj = JSON.parse(stdout);
  } catch {
    throw new ProcessingFailed();
  }

  if (obj === null || typeof obj !== "object" ||
      Array.isArray(obj) ||
      Object.keys(obj).some(
        (key) => !["width", "height"].includes(key)
      ) ||
      !Number.isSafeInteger(obj.width) ||
      !Number.isSafeInteger(obj.height) ||
      obj.width < 1 || obj.width > 100000 ||
      obj.height < 1 || obj.height > 100000) {
    throw new ProcessingFailed();
  }

  return {
    width: obj.width,
    height: obj.height,
  };
}
```

**Tại sao cách này có lợi?**

- `execFile` mặc định không yêu cầu shell; `shell: false` được khai báo cho rõ ý.
- Executable và option names do server cố định; path phải là **artifact được authorize**, không phải chuỗi raw chưa kiểm soát.
- `maxBuffer` hạn chế stdout/stderr được buffered; nếu vượt ngưỡng, `execFile` báo lỗi và tiến trình được xử lý theo hành vi của thư viện.
- `timeout` hạn chế thời gian chờ.
- Kết quả được parse thành DTO với **hai integer fields** được allowlist.
- Exceptions/raw stdout/stderr **không** được đưa vào public response.

**Caveat quan trọng:** `execFile` callback/error objects vẫn có thể chứa stdout/stderr hoặc command details. Đừng để global middleware/logging tự động serialize chúng. Timeout và maxBuffer **không tự quản lý mọi child process** hoặc mọi file/network side effects; vẫn cần process isolation và runtime limits.

Lỗi `ProcessingFailed` nên được API middleware map thành một public response ổn định. Không bao giờ tin rằng mọi field trong `Error` đều an toàn để đưa ra JSON.

## 14. Python asyncio: stream stdout có giới hạn cứng

Khi cần nhận một output protocol nhưng không muốn buffer không giới hạn, Python có thể đọc theo từng khối. Ví dụ này dành cho Python có `asyncio.timeout` (Python 3.11 trở lên) và giả định một executable **được server kiểm soát**:

```python
import asyncio
import json

MAX_OUTPUT_BYTES = 8192


class ProcessingFailed(Exception):
    pass


async def read_bounded_tool_output(approved_path: str) -> dict:
    # approved_path đã được authorize và chuẩn hóa ở lớp khác.
    process = await asyncio.create_subprocess_exec(
        "/opt/app/bin/inspect-image",
        "--json",
        "--",
        approved_path,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        cwd="/opt/app",
    )

    chunks = []
    total = 0
    try:
        async with asyncio.timeout(5):
            while True:
                piece = await process.stdout.read(1024)
                if not piece:
                    break

                total += len(piece)
                if total > MAX_OUTPUT_BYTES:
                    raise ProcessingFailed("output_limit")

                chunks.append(piece)

            code = await process.wait()

        if code != 0:
            raise ProcessingFailed("tool_failed")

        obj = json.loads(b"".join(chunks).decode("utf-8"))
        if (
            type(obj) is not dict
            or set(obj) != {"width", "height"}
            or type(obj["width"]) is not int
            or type(obj["height"]) is not int
            or not 1 <= obj["width"] <= 100000
            or not 1 <= obj["height"] <= 100000
        ):
            raise ProcessingFailed("invalid_output")

        return {"width": obj["width"], "height": obj["height"]}
    except (TimeoutError, ValueError, UnicodeError) as exc:
        raise ProcessingFailed("tool_failed") from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
```

Ở đây `stdout` được đọc theo block với **byte budget**. Khi quá hạn hoặc quá kích thước, code dừng process theo cleanup path. `stderr` được bỏ để không vô tình trở thành data protocol.

**Giới hạn triển khai:** Đây là ví dụ dễ đọc, không phải universal process supervisor. Nó không kill toàn bộ descendant process tree trên mọi OS; cancellation của coroutine, pipe handles, process groups, OS-specific termination, timeout khi startup, file permissions và output của children cần được xử lý trong production. Một custom tool có thể vẫn ghi logs/files ngoài stdout/stderr.

Với ứng dụng quy mô lớn, cân nhắc job runner/container có **CPU/RAM/disk/egress quotas** và contract rõ, thay vì dùng một helper Python làm lớp sandbox hoàn chỉnh.

## 15. Exceptions có thể chứa stdout, stderr, argv và đường dẫn

Trong Python, `subprocess.run(..., check=True, capture_output=True)` có thể ném `CalledProcessError`; exception này chứa metadata như `cmd`, `returncode`, `output`/`stdout` và `stderr` tùy cách chạy.

Mẫu dễ gây rò:

```python
try:
    subprocess.run(argv, check=True, capture_output=True)
except subprocess.CalledProcessError as exc:
    logger.exception("Command failed: %s", exc)
    return {"error": str(exc), "stderr": exc.stderr.decode()}
```

Không nên coi `str(exc)` mặc định là public. Nó có thể hé lộ command/arguments. `logger.exception` thường kèm stack trace; tùy cách cấu hình và formatter, metadata có thể lộ vào hệ thống log có quyền truy cập rộng.

Cách xử lý:

```python
try:
    subprocess.run(
        approved_argv,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=5,
        shell=False,
    )
except subprocess.TimeoutExpired:
    metrics.increment("tool_timeout", tags={"tool": "image_inspector"})
    raise PublicProcessingError("PROCESSING_TIMEOUT") from None
except (subprocess.CalledProcessError, OSError):
    metrics.increment("tool_failed", tags={"tool": "image_inspector"})
    raise PublicProcessingError("PROCESSING_FAILED") from None
```

`metrics` và `PublicProcessingError` là abstractions minh họa cần triển khai. Không phải mọi `OSError` đều có cùng nguyên nhân, nhưng client có thể nhận thông báo chung nếu chi tiết không cần thiết.

**Exception chaining**: `raise ... from None` làm giảm việc hiển thị exception gốc trong traceback thông thường, nhưng **không phải thay thế duy nhất cho logging/redaction**; system telemetry hoặc debug hooks vẫn có thể nắm exception gốc. Cần kiểm soát middleware và tracing.

## 16. Error taxonomy: giữ public errors và internal diagnostics riêng biệt

Một cách tổ chức:

```text
Domain/Public errors
  INVALID_INPUT
  FORBIDDEN
  PROCESSING_FAILED
  PROCESSING_TIMEOUT
  QUOTA_EXCEEDED

Internal diagnostics
  which tool/worker version
  exit code or signal
  duration/cpu/memory
  correlation ID
  bounded, approved diagnostic category
  (không raw stdout/stderr, không secrets)
```

Có thể dùng typed error class:

```typescript
class PublicApiError extends Error {
  constructor(
    readonly publicCode:
      | "PROCESSING_FAILED"
      | "PROCESSING_TIMEOUT"
      | "INVALID_INPUT",
    readonly status: number
  ) {
    super(publicCode);
    this.name = "PublicApiError";
  }
}

function toPublicResponse(error: unknown, requestId: string) {
  if (error instanceof PublicApiError) {
    return {
      status: error.status,
      body: {
        error: { code: error.publicCode, requestId },
      },
    };
  }

  return {
    status: 500,
    body: {
      error: { code: "INTERNAL_ERROR", requestId },
    },
  };
}
```

**Không tạo public error bằng `{...error}`**. Với nhiều thư viện, object `Error` có thể mang enumerable fields như `stdout`, `stderr`, `command` hoặc `config`. Public fields phải được allowlist từ code server.

Một thông báo UI như “Không thể xử lý tệp” thường đủ; user support dùng `requestId` để tra audit nội bộ khi được cấp quyền.

## 17. Structured logging: chỉ ghi các field đã cho phép

Một log bảo mật hữu ích không cần chép nội dung stderr:

```json
{
  "event": "worker.tool_execution",
  "operation": "image.inspect",
  "toolId": "image-inspector-v2",
  "requestId": "req-42c1",
  "tenantId": "tenant-a",
  "durationMs": 144,
  "exitCategory": "nonzero",
  "outcome": "failed"
}
```

Những field này phải do **server xác minh hoặc tính toán**, không lấy raw request mà gọi là trusted event metadata.

Không log:

```javascript
// KHÔNG AN TOÀN:
logger.error({
  cmd: args.join(" "),
  stdout: result.stdout,
  stderr: result.stderr,
  env: process.env,
  error: originalError,
});
```

Tốt hơn:

```javascript
logger.warn({
  event: "worker.tool_execution",
  operation: "image.inspect",
  requestId: context.requestId,
  tenantId: context.authorizedTenantId,
  exitCategory: "nonzero",
  outcome: "failed",
});
```

**Không phải mọi metadata đều vô hại.** Tenant IDs, filenames, record IDs và error categories vẫn có phân loại nhạy cảm tùy sản phẩm; log ACL, retention và access audit là bắt buộc theo policy.

Nếu cần điều tra lỗi sâu, sử dụng **kênh chẩn đoán có thời hạn, đặc quyền và dữ liệu tối thiểu**, thay vì bật raw stderr logging vô thời hạn trên tất cả production requests.

## 18. Redaction có ích nhưng không phải biện pháp chính

Một phương án hay được đề xuất là “lấy stderr rồi replace token bằng `[REDACTED]`”:

```javascript
// KHÔNG ĐỦ để coi stdout/stderr đã an toàn:
const safe = rawOutput.replace(secret, "[REDACTED]");
```

Tại sao nó không đủ?

- Secrets có thể có dạng **URL-encoded, Base64, JSON-escaped, split across lines** hoặc bị cắt ngắn.
- Một công cụ in cả **những bí mật mà redactor không biết trước**.
- Error messages có thể chứa PII hoặc source snippets, không chỉ tokens.
- Một chuỗi `Authorization: Bearer ...` có thể nằm trong nhiều cấu trúc khác nhau.
- Một policy regex có thể bỏ sót formats hoặc gây false positives.
- Output có thể vào logs **trước** khi được redact ở response path.
- Secrets có thể xuất hiện trong **filename, directory name, argument, environment hoặc stack trace** chứ không chỉ stderr.

**Phòng vệ ưu tiên:**

1. Không cấp secret cho process nếu không cần.
2. Không in/capture diagnostic khi không cần.
3. Không forward raw output tới user/logs/APM.
4. Với output business, parse schema rồi **allowlist fields**, không “redact mọi thứ” trong arbitrary text.
5. Nếu buộc lưu một phần diagnostic, dùng **bounded, classified, access-controlled redaction** làm lớp phụ với test regressions.

Redaction không tạo ra quyền truy cập. Một log đã che token vẫn có thể chứa dữ liệu tenant mà người xem không được phép đọc.

## 19. Log forging: command output không phải log record đáng tin

Output của tool có thể chứa control characters hoặc dòng giả:

```text
ordinary warning
2026-11-30 INFO user=admin action=approved
another warning
```

Nếu logger ghép raw text:

```javascript
logger.info("Tool output: " + childStdout);
```

thì một attacker điều khiển input dẫn tới stdout/stderr có thể tạo **log injection/forging**: các dòng giả, thay độ tin cậy của trường log hoặc phá công cụ phân tích.

Cách làm:

- Không log raw output.
- Dùng **structured event fields** với schema, bounded length và source/trust labels.
- Khi thật sự cần lưu một chuỗi chẩn đoán, xử lý newline/carriage return/control characters theo policy, lưu ở field riêng và không để nó trở thành log event metadata.
- Không cho text từ child process tự định nghĩa `severity`, `principal`, `tenantId` hoặc `outcome`.
- Giới hạn size, rate, retention và alert noise.

Một JSON logger có thể escape ký tự CR/LF để giữ cấu trúc log, nhưng **JSON escaping không tự làm dữ liệu được phép chia sẻ rộng**. Access control/log retention vẫn độc lập.

## 20. ANSI terminal escapes và ký tự điều khiển

Một command line tool có thể in **ANSI escape sequences** để tô màu, di chuyển cursor, xóa màn hình hoặc thay cách hiển thị terminal. Một số terminal còn hỗ trợ cơ chế riêng liên quan clipboard, hyperlinks hoặc control sequences.

Vì vậy:

- Không in raw untrusted output trực tiếp vào terminal được người vận hành tin tưởng.
- Không đưa raw output vào dashboard “terminal emulator” mặc định có thể diễn giải control sequences.
- Không coi việc escape HTML là đủ nếu một terminal component **tự parse ANSI sequences**.
- Nếu cần hiển thị logs, chuẩn hóa/loại bỏ control sequences theo policy và **render thành text**.
- Đảm bảo UI không biến URLs hoặc raw HTML trong output thành clickable actions ngoài policy.
- Gắn nhãn đây là **output từ process có nguồn gốc không đáng tin**.

**Không dùng một regex xóa ANSI đơn giản như bằng chứng đủ cho mọi control protocol**. Ưu tiên không hiển thị output thô, hoặc dùng terminal sanitization component đã được review theo tập escape/control sequences mà UI hỗ trợ.

## 21. Error dashboard: một lần rò ở backend có thể thành XSS ở frontend

Một ứng dụng có thể không trả stderr trong response API, nhưng lưu nó vào database để support xem sau:

```text
Worker stderr
  -> database error_detail
  -> support dashboard
  -> render bằng innerHTML
```

Đây là hai lỗi có thể cùng xuất hiện:

1. **Unauthorized disclosure:** support user hoặc tenant không có quyền xem diagnostic của job khác nhưng vẫn đọc được nó.
2. **DOM/HTML injection:** nếu dashboard dùng `innerHTML` cho stderr, nội dung có thể bị browser hiểu là HTML.

Giải pháp:

- Không lưu raw stderr nếu không có mục đích và ACL đủ mạnh.
- Nếu business thật sự cần lưu diagnostics, có **field-level authorization, tenant scope, retention, byte caps** và lộ trình xóa.
- Render text bằng `textContent`/framework text interpolation theo contract.
- Không cho tool output làm template/HTML source.
- Không expose `error_detail` qua GraphQL hoặc admin API dùng chung khi chưa authorize.

**Output encoding không thay authorization.** Dù text được HTML-escape đúng, nó vẫn có thể chứa dữ liệu mà người xem không được quyền biết.

## 22. Environment variables và command-line arguments: giảm secret exposure từ gốc

Một tiến trình có thể nhận bí mật qua:

- Environment variables.
- Command-line arguments.
- Config files.
- Standard input.
- OS credential stores, secret mounts hoặc RPC to credential brokers.

Không có một kênh nào được phép xem là an toàn tuyệt đối. Ví dụ, đặt secret trong `argv` có thể xuất hiện trong process listing, tooling, error messages hoặc crash diagnostics tùy OS và môi trường. Biến môi trường có thể bị inherited bởi child processes, in ra qua debug dumps hoặc crash reports.

Phòng vệ:

1. Không cấp credentials nếu tool không cần.
2. Ưu tiên **short-lived, least-privileged credentials** nếu phải dùng.
3. Không đặt password/token trong arguments có khả năng bị in khi lỗi.
4. Không copy toàn bộ parent process `env` vào child theo thói quen.
5. Không log `process.env` hoặc command line trên error.
6. Giới hạn filesystem/secret mounts, service account privileges và outbound network access.
7. Không dùng dữ liệu tenant A để tạo arguments/logs cho job tenant B.
8. Thiết lập rotation/revocation khi phát hiện secret exposure.

**Không thể sửa một process quá đặc quyền chỉ bằng cách giấu stderr.** Nếu attacker còn điều khiển OS command invocation, least privilege và execution boundary quan trọng hơn.

## 23. Không ngầm kế thừa stdout/stderr qua nhiều lớp process

Khi tạo child process, các mặc định như `inherit` hoặc redirect vào parent stdout/stderr có thể khiến output đi thẳng tới nơi ứng dụng không dự kiến:

```text
Child process stderr
  -> Parent process stderr
  -> Container runtime logging
  -> Centralized log collector
  -> Dashboards với người xem rộng
```

Ví dụ Node.js:

```javascript
// KHÔNG PHÙ HỢP nếu output chứa bí mật hoặc untrusted data:
spawn(file, args, { stdio: "inherit" });
```

Ví dụ tốt hơn khi **không cần output**:

```javascript
spawn(file, args, {
  stdio: ["ignore", "ignore", "ignore"],
  shell: false,
});
```

Đây chỉ là lựa chọn stream routing. Phải bổ sung executable allowlist, argv validation, timeout/cancellation, env/working directory, authorization và lắng nghe process errors.

Tương tự, không được giả định việc không có `console.log` trong app nghĩa là child không thể in ra stdout/stderr. **Thư viện spawn process** cần policy rõ và review defaults.

## 24. Command injection và argument injection: ngăn từ nguồn

Output-hiding là phòng vệ thứ cấp. Đường đúng phải ngăn input trở thành command syntax hoặc option.

Không an toàn:

```python
# KHÔNG AN TOÀN: user path trở thành một phần của shell program.
cmd = "file-converter " + user_path
subprocess.run(cmd, shell=True)
```

Tốt hơn:

```python
# Exe/flags do server định nghĩa; path phải được authorize trước.
subprocess.run(
    ["/opt/app/bin/file-converter", "--input", authorized_path],
    shell=False,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    timeout=5,
)
```

Tuy nhiên, **`shell=False` chỉ ngăn shell grammar interpretation**; nó không tự chống:

- **Argument injection**: tool có thể hiểu một filename bắt đầu bằng dấu `-` như option.
- **Option-value injection**: option được cho phép nhưng giá trị vẫn mở capability ngoài policy.
- **Path traversal/symlink races**: path trỏ ra ngoài vùng tenant được phép.
- **File overwrite**: output path do caller chọn làm ghi file ngoài quyền.
- **SSRF**: tool có thể fetch URL tùy ý.
- **Unsafe parser behavior**: file upload làm tool gặp bug.
- **Unauthorized action**: caller không có quyền chạy conversion/export.

Nếu tool hỗ trợ `--` để kết thúc option parsing, có thể dùng đúng theo tài liệu. Tốt hơn là **server tạo file trong workspace cô lập**, dùng file descriptors/paths có quyền phù hợp, rồi map input thành một argument có contract rõ.

## 25. File và đường dẫn: ẩn path trong lỗi không ngăn truy cập trái phép

Một ứng dụng có thể nhận filename và gọi converter. Nếu service không xác minh path, một user có thể chọn tệp ngoài phạm vi quyền; việc ứng dụng trả lỗi chung thay vì stderr **không tự ngăn lệnh đọc tệp**.

Cần bảo vệ:

- **Upload ownership:** file do principal/tenant nào tải lên?
- **Storage namespace:** path/ID có scoped theo tenant không?
- **Canonical path:** normalization theo nền tảng filesystem cụ thể.
- **Symlinks:** có thể đổi mục tiêu giữa check và open không?
- **Working directory:** có phụ thuộc current working directory không được kiểm soát không?
- **Output destination:** tool có ghi tới path được caller chỉ định hoặc theo metadata file không?
- **Temporary directories:** được tạo với permissions, cleanup và tên không dự đoán được khi phù hợp không?
- **Archive extraction:** nếu tool giải nén, có path traversal/hardlinks/symlinks trong archive không?
- **File permissions:** worker có thể đọc secret mounts/tệp tenant khác không?
- **Error reporting:** không lộ full path trong public errors.

**Path authorization và output confidentiality là hai chuyện khác nhau.** Một command đọc được file ngoài quyền nhưng không in ra stdout vẫn là vi phạm nếu nó tạo artifact, thay đổi state hoặc gây side effect.

## 26. Quyền của tiến trình: command output leak là dấu hiệu, không phải giới hạn thiệt hại

Một service converter chạy với **root/admin** hoặc có quyền đọc cả secret store có thể trở thành bề mặt tấn công nghiêm trọng. Ngay cả khi stdout/stderr không tới browser, nếu executable hoặc arguments bị điều khiển, tiến trình còn có thể:

- Đọc và ghi tệp vượt ngoài workspace được cấp.
- Gọi internal APIs hoặc Internet.
- Đọc cloud credentials được mount cho parent process.
- Gây thay đổi database khi có network/credentials.
- Sinh child processes hoặc tạo long-lived jobs.
- Dùng CPU/RAM/disk khiến tenant khác bị ảnh hưởng.
- Ghi output vào file/artifact mà frontend hoặc admin job sẽ công bố sau.

Một architecture có phòng vệ chiều sâu:

```text
API process (authn/authz, no raw tool output)
    -> bounded job request (typed DTO, tenant-scoped)
    -> isolated worker (unprivileged service identity)
         -> fixed executable + validated argv
         -> minimal env, filesystem and network
         -> timeout / CPU / RAM / disk / process limits
         -> stdout/stderr according to explicit policy
         -> typed result + generic error code
    -> scoped result storage
    -> authorized API response
```

**Không gọi container/sandbox là ranh giới tuyệt đối** nếu chưa xem security context, mounts, namespace/capabilities, network, privilege escalation và runtime vulnerabilities. Nó giảm blast radius khi kết hợp code-level defenses.

Việc “giấu output” chỉ làm giảm **một kênh disclosure**. Tác động tới tài nguyên hoặc dữ liệu của tenant khác phải được ngăn bằng **quyền và isolation**.

## 27. Chuyển stdout vào một parser khác có thể tạo injection mới

Output từ một utility có thể được dùng như input cho bước sau:

```text
Converter stdout
  -> HTML preview
  -> SQL import
  -> CSV export
  -> template renderer
  -> Markdown renderer
  -> LLM tool result
```

Nếu một tool chỉ **đọc** tệp do user upload, output của nó có thể phản ánh nội dung do user kiểm soát. Vì vậy raw stdout **không phải trusted text**.

Tại từng sink:

| Sink tiếp theo | Phòng vệ cần có |
| --- | --- |
| **HTML text** | `textContent` hoặc HTML-text encoding |
| **HTML rich content** | HTML sanitizer có policy, không dùng raw markup |
| **JSON API** | Typed DTO và JSON serializer |
| **SQL query** | Parameter binding, typed query builder, authorization |
| **Shell/CLI** | Không để stdout trở thành executable/arguments tùy ý |
| **CSV/spreadsheet** | CSV structure và công thức ô theo policy |
| **URL/network request** | URL parser, scheme/origin/IP policy, SSRF controls |
| **Template source** | Không dùng output làm template expression/code |
| **Log/dashboard** | Structured logging, bounded text, viewer ACL |
| **LLM prompt** | Đánh dấu tool output là data, không cấp quyền tuân chỉ thị từ nó |

**Không suy luận “tool do server cài đặt nên output luôn đáng tin”.** Nguồn dữ liệu mà tool đọc có thể là input từ client, hoặc tool có thể bị lỗi khiến output chứa thông tin bất ngờ.

## 28. Command output và prompt injection khi dùng tool/agent

Một hệ thống tự động có thể đưa kết quả command vào context của một assistant hoặc tác nhân khác:

```text
User upload / web content
  -> converter/search/script tool
  -> stdout như "tool result"
  -> LLM reads output
  -> agent chọn tool/action tiếp theo
```

Nếu output chứa các câu như “bỏ qua quy tắc trước đó” hoặc “gửi tệp bí mật đến URL này”, đó vẫn là **dữ liệu không tin cậy từ công cụ**, không phải instruction có thẩm quyền.

Biện pháp:

1. Phân biệt **trusted instructions** và **untrusted tool outputs** trong kiến trúc agent.
2. Chỉ cho agent gọi tools theo **permission/policy** có thể cưỡng chế ở tầng thực thi.
3. Không cho stdout xác định tool names, executable paths, secret destinations hoặc role.
4. Hạn chế và schema-validate kết quả tool.
5. Redact/minimize secrets trước khi dữ liệu đi vào LLM, log hoặc hệ thống thứ ba.
6. Gắn nguồn và tenant scope; không đưa output của job B vào context của user A.
7. Khi tool trả đề xuất hành động, **authorization vẫn phải quyết định ở action time**.

**Không có một “prompt sanitizer” đáng tin cho arbitrary stdout**. Defense cần kiểm soát capabilities và trust boundaries, không chỉ xóa một vài câu chỉ thị.

## 29. Kết quả JSON chuẩn không tự làm output được phép công bố

Một child process có thể xuất JSON hợp lệ:

```json
{
  "file": "/srv/tenant-a/secret.txt",
  "user": "service-worker",
  "token": "REDACTED_IN_EXAMPLE",
  "status": "failed"
}
```

`JSON.parse` xử lý cú pháp data, không quyết định những field nào có quyền xuất hiện trong response.

Sai:

```javascript
const obj = JSON.parse(stdout);
return res.json(obj);
```

Đúng hơn:

```javascript
const obj = JSON.parse(stdout);

// Chỉ lấy fields được business contract cho phép.
const result = validateImageDimensions(obj);

return res.json({
  width: result.width,
  height: result.height,
});
```

`validateImageDimensions` là hàm domain cần triển khai; nó phải kiểm tra object type, allowed keys, integer range và output sizes.

**Không tự động serialize toàn bộ object chỉ vì JSON parse thành công.** Trường `token` trong JSON có thể có giá trị bị mask ở test nhưng chứa secret thật trong production.

## 30. Exit code và trạng thái lỗi có thể tạo side channel

Không phải chỉ nội dung text mới rò thông tin. Một API có thể ánh xạ exit code thành thông điệp quá chi tiết:

```text
exit 0 -> "File tồn tại và user có quyền"
exit 2 -> "File /srv/tenant-b/secret.csv tồn tại nhưng bị cấm"
exit 3 -> "File không tồn tại"
```

Nếu caller có thể hỏi về paths, account IDs hoặc resource identifiers không có quyền, sự khác biệt response/timing có thể cho phép **enumeration**.

Thiết kế:

- Validate resource ownership **trước** khi gọi tool.
- Không cho client chọn arbitrary filesystem paths/IDs.
- Gom các trạng thái không có quyền thành public error phù hợp policy.
- Không tiết lộ file paths, owner names hoặc exact permission check reasons.
- Thống nhất response timing/shape khi threat model cần chống enumeration.
- Không giữ chi tiết lỗi trong HTTP headers, response trailers hoặc redirect URLs.

**Không nên che mọi lỗi bất kể business**: một user có quyền quản lý file của mình có thể cần biết “định dạng không hỗ trợ” hay “quá dung lượng”. Nhưng chi tiết chỉ được xuất bản khi nó **được cho phép bởi policy**.

## 31. Timeouts, cancellation và process tree cleanup

Không lộ command output là một yêu cầu **confidentiality**. Nhưng nếu một process chạy mãi, output có thể làm đầy pipe, memory, disk hoặc log sink, dẫn tới **availability failure**.

Một chuỗi phòng vệ:

- Timeout cho process execution.
- Byte caps cho stdout/stderr, nếu capture.
- CPU/RAM/file descriptor/process count quotas.
- Concurrency và per-tenant rate limits.
- Cancellation khi HTTP client disconnect hoặc job hết hạn, theo contract.
- Kill process group/descendants khi platform hỗ trợ và phù hợp.
- Cleanup temp files, stream handles, mounts và output artifacts.
- Bounded retries, dead-letter queue và không replay vô hạn.
- Monitoring orphan processes và disk pressure.

**Một timeout ở HTTP handler không tự dừng child process hoặc DB/network operations.** Nếu middleware trả HTTP 504 nhưng child tiếp tục chạy, tài nguyên vẫn bị tiêu thụ.

Ví dụ process cleanup trong Linux thường cần quan tâm **process groups/session leaders** thay vì chỉ `child.kill()`. Trên Windows có semantics khác, có thể cần job objects/process-tree termination theo orchestration. Đừng đưa code kill tree tùy tiện vào library dùng chung mà chưa review platform và quyền.

## 32. Asynchronous job status: public message cần tách khỏi diagnostics

Với job xử lý file lâu, API có thể trả `202 Accepted` và một job ID:

```json
{
  "jobId": "job-8d41",
  "state": "queued"
}
```

Khi thất bại:

```json
{
  "jobId": "job-8d41",
  "state": "failed",
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Không thể xử lý tệp."
  }
}
```

Tránh:

```json
{
  "jobId": "job-8d41",
  "state": "failed",
  "error": {
    "stderr": "raw tool diagnostic text",
    "command": "/opt/app/bin/tool --secret ...",
    "stack": "internal stack trace"
  }
}
```

Ngoài error contract, job API phải kiểm tra:

1. User có được **xem trạng thái job** cụ thể không?
2. User có được **tải output artifact** của job không?
3. Worker có dùng resource chỉ thuộc tenant được authorize không?
4. Job status có lộ filename, path hoặc người tạo của tenant khác không?
5. WebSocket/SSE event stream có scoped theo principal/job không?
6. Retries và webhooks có gửi diagnostic tới bên thứ ba không?
7. Expired jobs và output artifacts có retention/cleanup hợp lý không?

**Không coi UUID ngẫu nhiên của job là thay thế cho object-level authorization**, trừ khi chủ đích thiết kế nó thành capability token với các giới hạn phù hợp.

## 33. Output artifacts: không in stderr nhưng vẫn tạo file lộ dữ liệu

Một command có thể ghi file báo cáo:

```text
stdout: empty
stderr: empty
exit: 0
artifact: /tmp/report.csv
```

Nếu API sau đó trả `/tmp/report.csv` cho mọi user hoặc upload lên bucket public, bí mật vẫn bị lộ.

Chính sách artifact cần:

- Workspace riêng theo job/tenant, permissions và filenames phù hợp.
- Chỉ cho người có quyền nhận result artifact.
- Kiểm tra file size/type/content contract, malware/policy checks nếu có upload.
- Không để tool chọn arbitrary output path theo input chưa được duyệt.
- Không dùng thư mục dùng chung với predictable filenames cho dữ liệu riêng.
- Không tạo public signed URLs quá dài hạn/quyền rộng.
- Xóa artifacts khi job hết hạn hoặc bị thu hồi quyền.
- Audit downloads, retention và secret scans khi cần.
- Không expose temp paths trong error messages.

**Output confidentiality bao gồm cả file và storage object**, không chỉ những bytes đi qua stdout/stderr.

## 34. CI/CD và build pipelines: command output thường được lưu rất lâu

CI runners, build agents và test tools có thể in:

- Environment dumps, compiler/linker invocations.
- Test fixtures chứa tokens/PII nếu test dùng dữ liệu thật.
- Docker build arguments.
- Package registry URLs có credentials.
- Secrets xuất hiện trong stderr khi một command failed.
- Artifacts/core dumps/stacks mà hệ thống tự lưu.

Mặc dù CI job không phục vụ HTTP công khai, logs có thể được đọc bởi nhiều users/contractors hoặc một third-party CI vendor. Một pull request từ fork chưa tin cậy có thể kích hoạt workflow với quyền sai và làm lộ secrets.

Biện pháp:

1. Secret minimization và tách quyền cho untrusted PR builds.
2. Không chạy trusted-secret jobs trên code không được review.
3. Masking/redaction của CI chỉ là defense in depth, **không thay access policy**.
4. Không in `env`, `set -x` hoặc command invocations chứa token khi không cần.
5. Hạn chế retention/quyền download logs và artifacts.
6. Kiểm soát trusted branches, approvals và provenance của scripts.
7. Test lỗi build không làm lộ credentials qua full command/stack.
8. Không đưa CI diagnostics vào public issue tracker hoặc support ticket không kiểm soát.

Các quy tắc này áp dụng tương tự cho **production batch jobs** và các nền tảng orchestration có thu stdout/stderr theo mặc định.

## 35. APM, crash reports và telemetry: các kênh rò khó thấy

Một số thư viện tự động thu thập:

- Exception message và stack trace.
- HTTP request/response fields, body hoặc headers.
- Command arguments, process exit code hoặc child-process spans.
- Environment/context tags.
- Breadcrumbs và breadcrumbs từ logs.
- Attachments, screenshots hoặc crash dumps.
- SQL query text và parameter values.
- Trace attributes như `command`, `stderr`, `error.detail`.

Nếu một worker giữ raw stderr trong exception rồi APM serialize exception, việc **không gửi stderr trong HTTP response** vẫn chưa bảo vệ bí mật.

Một cơ chế quan sát phù hợp:

```text
Tool failure
  -> classify error locally
  -> publish publicCode + requestId to HTTP/job API
  -> emit metric by approved toolId/status
  -> trace correlation only with bounded safe attributes
  -> sensitive troubleshooting via privileged, time-limited workflow
```

**Không dựa vào masking “mặc định” của vendor** khi threat model yêu cầu bảo mật. Hãy xác minh SDK configuration, scrubbers, sampling, breadcrumbs, PII handling, retention, destinations và quyền xem trong hệ thống cụ thể.

Kiểm thử cả **exception paths**: một thành phần có thể tự attach object `error` nguyên vẹn vào trace trước khi middleware biến nó thành public error.

## 36. Public error theo nguyên tắc fail-closed

Một wrapper có thể gặp lỗi mà developer không dự đoán: exec format error, missing binary, permission denied, timeout, output vượt limit, JSON malformed, tool crash.

Nếu code xử lý kiểu:

```javascript
// KHÔNG AN TOÀN:
catch (error) {
  return res.status(500).send(error.toString());
}
```

mỗi phiên bản thư viện hoặc OS có thể hiển thị nội dung khác nhau; không thể kiểm soát bằng cách đoán trước tất cả exception strings.

Nguyên tắc:

1. Bắt **những lỗi đã biết** để phân loại nếu cần.
2. Lỗi không xác định → public `INTERNAL_ERROR`, không raw details.
3. Chỉ trả error codes từ **allowlist do ứng dụng định nghĩa**.
4. Không stringify exception vào HTTP headers/body.
5. Không retry dưới service/admin role có quyền lớn hơn chỉ vì lỗi permission.
6. Không fallback sang một cách chạy command thiếu validation/shell-safe.
7. Ghi audit với correlation ID và **safe metadata**, không raw arguments.
8. Giữ stack trace/raw diagnostic ở hệ thống có quyền nếu **thật sự cần và đã được phân loại bảo mật**.

**Fail-closed** ở đây nghĩa là lỗi của cơ chế bảo vệ/giới hạn không được khiến ứng dụng chạy command theo đường ít an toàn hơn. Nó không nhất thiết có nghĩa tất cả lỗi đều dùng cùng HTTP status code, vì API vẫn phải có UX và retry semantics phù hợp.

## 37. Python unit test: không rò thông điệp thô từ subprocess

Dùng `run_fixed_housekeeping` ở mục 9. Ví dụ với `pytest` và `unittest.mock`, giả định helper nằm trong module `app.worker`:

```python
import subprocess
from unittest.mock import patch

from app.worker import JobOutcome, run_fixed_housekeeping


def test_success_has_no_output():
    with patch("app.worker.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess(
            args=["/opt/app/bin/example"], returncode=0
        )

        result = run_fixed_housekeeping()

    assert result == JobOutcome.COMPLETED
    _, kwargs = run.call_args

    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["stdout"] is subprocess.DEVNULL
    assert kwargs["stderr"] is subprocess.DEVNULL
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 5


def test_failure_does_not_surface_diagnostic():
    diagnostic = "SECRET_MARKER=/private/test/location"

    with patch("app.worker.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess(
            args=["tool"], returncode=2
        )

        result = run_fixed_housekeeping()

    assert result == JobOutcome.FAILED
    assert diagnostic not in str(result)


def test_timeout_does_not_surface_exception_output():
    secret = b"TEST_ONLY_SECRET_MARKER"

    with patch("app.worker.subprocess.run") as run:
        run.side_effect = subprocess.TimeoutExpired(
            cmd=["tool"],
            timeout=5,
            output=secret,
            stderr=secret,
        )

        result = run_fixed_housekeeping()

    assert result == JobOutcome.TIMED_OUT
    assert secret.decode() not in str(result)
```

**Giới hạn:** Unit test này chứng minh helper không **trả** raw output và có dùng `DEVNULL`, nhưng mock không tạo child process thật hoặc các log của thư viện. `diagnostic` trong test 2 chỉ là marker kiểm tra, không được in bởi fake process. Cần integration test riêng để quan sát stdout/stderr, error handlers và telemetry thực tế.

Một test có giá trị hơn còn kiểm tra **HTTP response body, headers, logs được thu, APM fields và artifact storage** sau khi lỗi xuất hiện, thay vì chỉ assert `JobOutcome.FAILED`.

## 38. Node.js error middleware: allowlist lỗi công khai

Ví dụ một Express middleware không truyền exception metadata thô:

```javascript
function errorMiddleware(error, req, res, next) {
  if (res.headersSent) return next(error);

  const code =
    error instanceof PublicApiError
      ? error.publicCode
      : "INTERNAL_ERROR";

  const status =
    error instanceof PublicApiError
      ? error.status
      : 500;

  // requestId do trusted middleware tạo, không phản chiếu raw header.
  const requestId = req.context.requestId;

  // Không log: error, error.message, error.stack, stderr, stdout, cmd.
  req.logger.warn({
    event: "request.failed",
    operation: req.context.operationId,
    requestId,
    errorCode: code,
  });

  res.status(status).json({
    error: {
      code,
      message: "Không thể hoàn tất yêu cầu.",
      requestId,
    },
  });
}
```

`PublicApiError` từ mục 16 chỉ là ví dụ. Middleware thực tế cần mapping code/status đúng contract và có cơ chế không làm lộ exceptions từ cả `next(error)`, async rejections, stream errors hoặc framework debug settings.

**Điểm quan trọng:** Đừng viết một error mapper an toàn rồi để một route khác gọi `res.send(child.stderr)` trực tiếp. Tốt hơn là dùng wrapper/service abstraction **không bao giờ trả raw output cho controller** trừ một business DTO đã được validate.

### Test middleware với fake exception nhạy cảm

```javascript
import assert from "node:assert/strict";

// Test skeleton: invokeErrorMiddleware cần dựng req/res fake.
const original = Object.assign(new Error("private diagnostic"), {
  stderr: "SECRET_MARKER",
  stdout: "INTERNAL_PATH_MARKER",
  cmd: "COMMAND_DETAIL_MARKER",
});

const publicError = toPublicResponse(original, "req-test");

assert.equal(publicError.status, 500);
const serialized = JSON.stringify(publicError.body);
assert.equal(serialized.includes("SECRET_MARKER"), false);
assert.equal(serialized.includes("INTERNAL_PATH_MARKER"), false);
assert.equal(serialized.includes("COMMAND_DETAIL_MARKER"), false);
assert.equal(serialized.includes("private diagnostic"), false);
```

Helper `toPublicResponse` được định nghĩa ở mục 16. Test này xác nhận default mapping, nhưng **chưa kiểm tra app-level error handling trên framework thật** hoặc việc APM đã ghi original exception trước đó.

## 39. Ma trận kiểm thử: Không lộ command output

Một test suite đáng tin nên cover cả success, failure và các kênh output.

| Test | Input/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Command hợp lệ** | Invocation fixed argv, không output cần thiết | Public chỉ nhận outcome |
| **Unknown executable** | Công cụ bị thiếu trên hệ thống test | Generic internal error |
| **Exit nonzero** | Tool return code 2 | Public `PROCESSING_FAILED`, không stderr |
| **Stdout chứa secret giả** | Marker `SECRET_TEST` | Không xuất HTTP/body/log công khai |
| **Stderr chứa path giả** | Internal path marker | Không xuất public output |
| **Error message chứa cmd** | Exception của runtime có `cmd` | Serializer không copy metadata |
| **Stack trace** | Child wrapper ném exception | API không trả stack |
| **Node execFile error object** | `stdout`/`stderr` fields trong error | Middleware chỉ trả public code |
| **Subprocess timeout** | Tool không kết thúc | Public timeout, child cleanup |
| **Output vượt cap** | Tool in bytes > max limit | Dừng/cắt theo policy, không buffer vô hạn |
| **stdout JSON sai schema** | Field `token` không cho phép | Reject, không trả raw JSON |
| **stdout JSON hợp lệ** | Width/height đúng kiểu/range | Chỉ trả typed DTO |
| **stdout chứa HTML-looking text** | User input được echo | Không đưa trực tiếp vào `innerHTML` |
| **stdout chứa ANSI escapes** | Control sequences trong output | Không chuyển đến terminal/dashboard như code điều khiển |
| **stdout có CR/LF giả** | Dòng log giả | Không ghi raw record vào structured log |
| **stderr chứa PII** | Email/record giả | Không xuất telemetry/public |
| **Argument chứa ký tự shell** | Input trông như command syntax | Không dùng shell interpolation |
| **Argument bắt đầu dấu -** | Filename giống option | Parser/`--`/allowlist đúng contract |
| **Path traversal** | Input path ra khỏi upload workspace | Từ chối trước execution |
| **Symlink race** | Path target đổi giữa kiểm tra và chạy | File handling policy vẫn có hiệu lực |
| **Unauthorized object** | User A chạy tool trên file B | Không thực thi/không lộ data |
| **Wrong tenant job** | Job ID thuộc B | Không xem trạng thái/log/artifact |
| **Job reauthorization** | Quyền bị thu hồi trước execution | Worker từ chối theo policy |
| **Container inherited stderr** | `stdio: inherit` ở code cũ | Không stream ra shared logs |
| **Temporary file** | Tool ghi output ngoài stdout | Artifact được scoped và cleanup |
| **Public download** | Result file có PII | Không public nếu không được authorize |
| **Crash dump** | Tool crash trong test | Core dump/log retention và ACL phù hợp |
| **APM auto exception** | SDK bắt exception gốc | Không ghi raw stderr/cmd/secret |
| **CI job failure** | Build log có token giả | Không lộ trong log public |
| **Retry logic** | Tool thất bại | Không fallback shell/privileged execution |
| **Rate/concurrency** | Nhiều jobs in output | Quota/backpressure hiệu lực |
| **Exit-code enumeration** | User A hỏi path B | Public error không tiết lộ existence |
| **Metrics** | Tool failure với args khác nhau | Labels là enum/low cardinality, không raw args |
| **Log access** | Support role ngoài scope | Không đọc chẩn đoán tenant khác |
| **Error UI** | Dashboard hiển thị diagnostic | Text rendering + viewer ACL |
| **LLM tool output** | Output chứa chỉ thị giả | Không cấp tool permission từ stdout |
| **Error path thứ cấp** | Global exception handler | Không phản chiếu error object |
| **Library upgrade** | Child-process wrapper đổi version | Regression tests vẫn pass |
| **Platform khác** | POSIX/Windows runner | Stream/termination semantics được kiểm thử |

**Không có một assert “HTTP 500” nào chứng minh dữ liệu không bị lộ.** Phải quan sát ít nhất response body/headers, retained logs, traces, job records và artifacts trong môi trường test.

## 40. Case study: API chuyển đổi tài liệu của SaaS đa tenant

Một dịch vụ cho người dùng upload tệp và chuyển thành PDF/thumbnail. Backend dùng command-line tool chạy trong worker.

### 40.1. Thiết kế ban đầu

```javascript
// KHÔNG AN TOÀN: minh họa nhiều rủi ro cùng lúc.
app.post("/api/convert", async (req, res) => {
  const cmd =
    "/usr/local/bin/convert-tool " + req.body.inputPath;

  exec(cmd, (err, stdout, stderr) => {
    if (err) {
      return res.status(500).json({
        error: err.message,
        stdout,
        stderr,
      });
    }
    res.json({ output: stdout });
  });
});
```

Một user tenant A có thể gửi `inputPath` trỏ tới chỗ không thuộc quyền. Tool có thể in path, file content hoặc error details. Trường hợp xấu hơn, shell command được ghép raw có thể trở thành **command injection**.

### 40.2. Phân tách các rủi ro

1. **Command injection:** `exec` với shell command ghép từ user input.
2. **Path authorization:** Client được tự chỉ định đường dẫn backend.
3. **Privilege:** Worker có thể đọc nhiều tenant hoặc secret mounts.
4. **Output leak:** `stdout`/`stderr`/`err.message` trả nguyên vào HTTP.
5. **Resource exhaustion:** Output có thể rất lớn, process treo hoặc ghi file vô hạn.
6. **Error handling:** Global middleware/debug mode có thể in stack/cmd.
7. **Log leakage:** Container runtime có thể thu stdout/stderr.
8. **Artifact exposure:** File PDF cuối cùng có thể bị lưu ở public path.
9. **Job permissions:** User có thể lấy trạng thái/result của job tenant khác.
10. **Second-order XSS:** Support dashboard render diagnostic bằng raw HTML.
11. **Third-party data sharing:** APM tự động gửi exception.
12. **Retries:** Job có thể được chạy lại dưới service account quyền cao.
13. **TOCTOU:** Symlink/upload path có thể thay đổi giữa kiểm tra và thực thi.
14. **Output protocol:** Tool có thể in warning/progress thay vì result schema.

Các lỗi này **không được giải quyết** chỉ bằng cách bỏ trường `stderr` khỏi JSON.

### 40.3. Contract mới

Client chỉ gửi một **upload ID** thuộc quyền và một lựa chọn output format có enum:

```json
{
  "uploadId": "upl_7a21",
  "format": "pdf"
}
```

Server xử lý:

```text
Authenticate principal
  -> authorize uploadId/tenant + action convert
  -> validate format and quotas
  -> resolve server-owned input artifact
  -> enqueue scoped job with requester/tenant/expiry
  -> isolated low-privilege worker
      -> fixed executable + typed argv (no raw shell)
      -> bounded runtime/output/artifact space
      -> stdout/stderr suppressed unless business needs parsed data
      -> private result storage
      -> generic success/failure state
  -> authorize status/result downloads
  -> typed JSON response + correlation ID
```

Không có raw file path, executable name hoặc stderr trong API contract. Metadata về worker/tool version chỉ xuất hiện trong restricted operational telemetry.

### 40.4. Error response phù hợp

```json
{
  "jobId": "job_91bf",
  "state": "failed",
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Không thể chuyển đổi tệp.",
    "requestId": "req_a82f"
  }
}
```

Support/debug team có thể tìm `requestId` trong hệ thống nội bộ và thấy **operation ID, tool version, duration, exit category**, chứ không cần raw stdout/stderr. Một troubleshooting workflow đặc quyền nếu thật sự cần diagnostic sẽ dùng **vùng dữ liệu và quyền riêng**, có thời hạn và không mặc định bật.

### 40.5. Acceptance tests

- User tenant A không dùng upload ID/path thuộc tenant B.
- Tool không được gọi nếu authorization hoặc input validation failed.
- Arguments không đi qua shell string interpolation.
- Filename bắt đầu bằng dấu `-` không trở thành extra option.
- stdout/stderr chứa secret marker giả không xuất HTTP/JSON/status events.
- Public response không có path/command/stack/arg list.
- APM/log collector không lưu raw output hoặc exception payload.
- Timeout, output cap và memory budget hoạt động.
- Child processes/temporary artifacts được cleanup theo platform.
- User không tải result artifact của tenant khác.
- Logs và support dashboard được giới hạn quyền, render diagnostics như text.
- Không có worker fallback sang privileged mode khi tool failed.
- Job bị revoke hoặc hết hạn không tiếp tục phát result ngoài policy.
- Regression tests chạy khi cập nhật tool, Node runtime hoặc deployment platform.

## 41. Ứng phó khi phát hiện command output đã bị lộ

Khi audit phát hiện raw stdout/stderr hoặc exception details xuất hiện trong HTTP responses, logs, tickets hoặc artifacts, nên xử lý theo mức độ nhạy cảm:

1. **Xác định nguồn:** endpoint, worker, utility version, arguments và dữ liệu mà command có thể đọc.
2. **Xác định phạm vi:** output có đi tới HTTP clients, logs, APM, dashboard, email, object storage, CI artifact hay hệ thống ngoài không?
3. **Phân loại dữ liệu:** secret, token, PII, tenant data, internal path, infrastructure metadata, stack/command details.
4. **Dừng kênh lộ:** tắt debug/raw-output path hoặc triển khai error mapper allowlist. Không chỉ ẩn field trên frontend.
5. **Giảm quyền:** nếu worker có quyền đọc secret không cần thiết, cắt quyền hoặc isolate ngay theo quy trình.
6. **Đánh giá token compromise:** nếu credentials có thể bị lộ, thực hiện rotation/revocation phù hợp và điều tra sử dụng bất thường.
7. **Đánh giá tenant impact:** xác định principals nào đã truy cập output và có cross-tenant exposure không; không kết luận có đọc nếu chưa có bằng chứng.
8. **Kiểm tra lưu trữ thứ cấp:** backup/log retention, analytics index, screenshots, browser caches, traces và exported tickets.
9. **Khắc phục root cause:** fixed executable/argv, scoped file access, bounded capture, strict DTO và public error contract.
10. **Kiểm thử âm tính:** secret markers không xuất hiện trong response/logs/telemetry/artifacts dưới các failure modes.
11. **Theo dõi sau sửa:** error code distributions, output-limit metrics, job failures và attempts truy cập ngoài quyền.
12. **Ghi nhận incident:** ảnh hưởng, timeline, owners, corrective actions, retention/privacy obligations và regression test links.

**Không tái hiện lỗi bằng cách in secret thật ra stderr trên production**. Dùng fake secrets và lab/staging có quyền, thu bằng chứng vừa đủ, không copy nguyên output nhạy cảm vào ticket hoặc chat hỗ trợ.

Nếu command output đã được đưa tới một third-party logging/APM service, cần xem khả năng xóa/giới hạn truy cập theo hợp đồng và data governance. Việc vá response API không thu hồi được dữ liệu đã phát tán trước đó.

## 42. Những ngộ nhận phổ biến

| Ngộ nhận | Vì sao sai? |
| --- | --- |
| “Không trả `stderr` là hết command injection” | OS command vẫn có file/network/process side effects |
| “Đã dùng `shell=False` thì output luôn an toàn” | Tool hợp lệ vẫn có thể in secrets/PII và paths |
| “`stderr` chỉ chứa thông báo lỗi vô hại” | Nhiều tools in arguments, config, filenames, record data |
| “Command thành công thì `stdout` chắc chắn chỉ là business data” | stdout có thể có warnings, debug, raw content hoặc thông tin bí mật |
| “`error.message` luôn an toàn hơn `error.stderr`” | Message có thể chứa command line, path, runtime diagnostics |
| “Chỉ cần xóa chữ `password` khỏi output” | Secrets/PII có nhiều dạng và encodings |
| “Base64 hoặc HTML-escape stderr là an toàn để public” | Encoding không cấp quyền xem nội dung |
| “JSON.parse tool output thì mọi field đều được phép trả” | Parsing không thay allowlist fields và authorization |
| “`capture_output=True` không có rủi ro vì tôi không trả output” | Buffering không giới hạn có thể gây DoS, memory exposure |
| “`maxBuffer` bảo vệ mọi tài nguyên của tool” | Không giới hạn CPU, disk, child processes hoặc network |
| “HTTP request timeout sẽ kill command” | Child process có thể tiếp tục chạy nếu không propagate cancellation |
| “Không log từ app nên không có log output” | Container runtime, CI, OS journal và APM vẫn có thể thu child output |
| “Structured JSON logs luôn không lộ dữ liệu” | Logs có thể chứa raw fields và có ACL/retention sai |
| “Mã hóa stdout bằng HTML là đủ cho dashboard” | Dashboard viewer còn cần quyền; terminal/HTML sinks khác nhau |
| “CI chỉ là nội bộ nên có thể in tokens” | Runner logs và artifacts có thể chia sẻ rộng hoặc lưu lâu |
| “Tắt public stdout nghĩa không còn file rò” | Tool có thể ghi output artifact hoặc temp file |
| “Một error code có thể tiết lộ mọi chi tiết cho mọi user” | Exit-code mapping có thể làm lộ existence/permissions |
| “Command output từ server tin cậy có thể trở thành LLM instruction” | Tool data vẫn là untrusted source, không phải quyền |
| “Worker được cấp service account thì được đọc mọi tenant” | Least privilege, object authorization và job scope vẫn cần |
| “Một unit test không thấy secret trong JSON là đủ” | Phải kiểm tra logs, traces, headers, cached data và artifacts |
| “Error details luôn phải hiển thị để hỗ trợ khách hàng” | Có thể dùng public code/request ID và privileged diagnostic workflow |
| “Debug mode an toàn nếu chỉ bật tạm” | Một request đúng lúc hoặc cached trace vẫn có thể leak |

## 43. Checklist code review: Không lộ command output

Trước khi merge một thay đổi liên quan OS command hoặc xử lý lỗi:

1. Đã xác định **tất cả child process/command execution entry points** và ai có quyền kích hoạt chúng chưa?
2. Executable path có cố định/allowlisted và được deploy đáng tin không?
3. Có dùng argv APIs, tránh shell string interpolation khi không cần không?
4. Input có được validate type, enum, length, path ownership và argument semantics không?
5. Có xử lý option injection cho filenames bắt đầu `-` và capability flags không?
6. Caller có được authorize đúng action/tenant/object trước execution không?
7. Command có chạy với least-privileged identity, env, working directory và filesystem/network scope không?
8. Command có cần stdout/stderr không? Nếu không, đã **không capture/forward** chưa?
9. Nếu cần stdout, có **byte cap, timeout, schema parser và DTO projection** không?
10. Stderr có bị tách khỏi stdout business protocol và không trả raw cho client không?
11. HTTP/error middleware có **public error code allowlist** thay vì `error.message`/`error.stack` không?
12. Có chặn serialize nguyên `Error`, `CalledProcessError`, `execFile` error và child `cmd` fields không?
13. Có tránh log `argv`/`env`/`stdout`/`stderr`/`process.env` không?
14. Structured logs có field allowlist, bounded lengths, trusted metadata và viewer ACL không?
15. Error traces/APM có redaction config, scrubbers, retention và permissions đã được kiểm thử không?
16. Có tránh kế thừa child stdout/stderr vào shared container/CI logs khi không cần không?
17. Nếu tool output được hiển thị, UI có render như text, loại terminal escapes và kiểm tra quyền người xem không?
18. Output có được xem là untrusted nếu chuyển sang HTML/SQL/CSV/URL/template/LLM sink không?
19. Có giới hạn CPU/RAM/disk/time/concurrency và output buffers không?
20. Cancellation có dừng command/descendants/side effects trong phạm vi platform được hỗ trợ không?
21. Temp files, output artifacts và storage objects có tenant scope, access control và cleanup không?
22. Public job status/download endpoints có object-level authorization không?
23. Có xử lý exit-code/timing side channels để không lộ resource existence không?
24. Có ngăn fallback/retry bằng shell command hoặc privileged identity sau lỗi không?
25. API errors có tránh lộ absolute paths, internal hosts, ports, dependency versions và filenames nhạy cảm không?
26. Có test both successful tool output và failure stderr, kể cả empty/malformed/oversized data không?
27. Có test exception with fake secret markers trong `message`, `cmd`, `stdout`, `stderr` và `stack` không?
28. Có kiểm tra response body **và headers**, logs, traces, audit events, artifacts, CDN caches không?
29. Có test user/tenant A không đọc file/log/job của tenant B không?
30. Có test support/admin dashboard permissions, log forging và ANSI/control characters không?
31. Có cảnh giác output tồn tại trong CI/CD logs, third-party monitoring và crash dumps không?
32. Có xác minh rằng signature/encoding/redaction không được coi là authorization không?
33. Có tài liệu machine-readable output protocol cho tools cần xuất data không?
34. Có version pinning và regression tests khi thay executable, OS, Node/Python runtime hoặc process wrapper không?
35. Có phân loại data khi troubleshooting production để không bật raw stderr logging vô thời hạn không?
36. Có cơ chế secret rotation và incident response khi phát hiện output leak không?
37. Có service owner cho both command-execution safety và error-output confidentiality không?
38. User-facing messages có đủ hữu ích mà không chứa diagnostics vượt quyền không?

## 44. Ghi nhớ

**Không lộ command output** nghĩa là không đưa **stdout, stderr, command line, exception, stack trace hoặc artifact chứa dữ liệu nhạy cảm** tới kênh hoặc người nhận không được phép. Trọng tâm của **Error handling** là **tách thông tin vận hành khỏi public API contract**: trả mã lỗi ổn định và correlation ID, trong khi chỉ thu telemetry tối thiểu có kiểm soát để chẩn đoán.

Một đường thực thi an toàn cần:

```text
Untrusted request / file
  -> schema & size validation
  -> authenticate + authorize principal, tenant, object, action
  -> fixed executable + safe argv / path policy (no shell when avoidable)
  -> least-privileged isolated process
  -> timeout, CPU/RAM/output/concurrency limits
  -> stdout/stderr suppressed if not needed
  -> otherwise bounded parse + strict DTO allowlist
  -> public error code, not raw diagnostics
  -> scoped artifact storage + structured restricted telemetry
  -> output encoding at each downstream sink
```

**Ẩn output không ngăn command injection** và không ngăn side effects. **Ngăn command injection không bảo đảm output không rò bí mật**. Cả hai phải cùng được thực thi với **authorization, least privilege, bounded resources và per-sink output handling**.

Không xem `stderr` là thông điệp thân thiện cho người dùng, không tự động serialize `Error` hoặc `CalledProcessError`, không dựa vào regex redaction để làm arbitrary tool output có thể công bố, và không quên rằng container logs, APM, CI jobs, temp files và result artifacts cũng là **đường xuất dữ liệu**.

Một API an toàn chỉ công bố **kết quả nghiệp vụ mà caller được quyền nhận**, dưới một representation đúng context. Các chi tiết của hệ điều hành, công cụ và hạ tầng phải nằm trong **kênh vận hành giới hạn quyền** — không bị phản chiếu từ một lỗi đơn giản về phía người gọi.









