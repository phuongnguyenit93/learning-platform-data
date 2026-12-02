# Command execution test: kiểm thử phòng chống OS command và argument injection

## 1. Command execution test là gì?

**Command execution test** là hoạt động kiểm tra xem ứng dụng có **thực thi tiến trình hệ điều hành đúng theo thiết kế** khi nhận dữ liệu từ nguồn không tin cậy hay không. Bài test không chỉ hỏi “lệnh có chạy thành công không?” mà quan trọng hơn: **dữ liệu người dùng có thể bị biến thành chương trình, cú pháp shell, option hoặc hành vi không được phép hay không?**

Trong chương **Testing** của mô-đun **Injection Prevention**, nội dung này tập trung vào **OS command injection** và **argument/option injection**. Nó bổ sung cho việc phòng tránh SQL/NoSQL, LDAP, XPath, template, XSS và prompt injection dựa trên cùng một nguyên tắc: **dữ liệu không tin cậy không được nâng thành chỉ dẫn có quyền lực**. Tuy nhiên, từng loại sink có parser và biện pháp kiểm soát riêng.

Ví dụ một API cho phép tính checksum của tệp đã upload. Chức năng hợp lệ là:

```text
POST /api/uploads/up_9f0a8b7c6d5e4f32/checksum

API xác thực caller
  -> xác minh upload ID và quyền đọc
  -> tra đường dẫn tệp do server quản lý
  -> chạy công cụ checksum cố định với argv được kiểm soát
  -> lấy kết quả có giới hạn
  -> trả response đã được serialize
```

Nguy cơ xuất hiện nếu service ghép tên tệp hoặc ID từ request thành **một câu shell string** rồi chạy qua interpreter. Một chuỗi chứa ký tự có ý nghĩa đối với shell có thể thay đổi thứ ứng dụng yêu cầu thực thi. Ngay cả khi không dùng shell, input bắt đầu bằng dấu `-` có thể được **chương trình đích** hiểu thành option.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **shell command injection**, **argument/option injection**, **path/executable selection**, **environment manipulation** và **lỗi phân quyền**.
2. Thiết kế test chứng minh executable và danh sách arguments **không bị input thay đổi ngoài hợp đồng**.
3. Viết unit tests cho command builder, mocks/spies cho process API, integration tests với executable giả và E2E ở lab cô lập.
4. Dùng dữ liệu thử vô hại chứa shell metacharacters, quotes, Unicode, whitespace và dấu `-`.
5. Kiểm tra cả POSIX/Linux, Windows `cmd.exe` và PowerShell theo nền tảng thực triển khai.
6. Đánh giá timeout, cancellation, output limits, working directory, environment và quyền của tài khoản chạy process.
7. Xác minh không có side effects, không có child process ngoài danh sách dự kiến và không rò secrets qua error/logs.
8. Phân biệt test PASS với bằng chứng bảo mật, tránh false assurance từ mock hoặc một payload duy nhất.

**Giới hạn an toàn:** các thí nghiệm chủ động chỉ thực hiện trong **môi trường do bạn sở hữu hoặc được phép kiểm thử**, dùng executable/canary không phá hoại, tài khoản ít quyền và dữ liệu giả. Không thử thực thi, thay đổi hoặc xóa tài nguyên thật để chứng minh lỗ hổng.

## 2. Thế nào là một kết quả kiểm thử đúng?

Một test thành công phải chứng minh một hoặc nhiều **bất biến** của ứng dụng:

| Bất biến | Nội dung cần chứng minh |
| --- | --- |
| Executable cố định | User không thể chọn `sh`, `bash`, `cmd.exe`, PowerShell hoặc binary tùy ý |
| Không dùng shell khi không cần | Process API chạy executable với `argv` tách biệt, không ghép command string |
| Argument giữ vai trò dữ liệu | Metacharacters được truyền nguyên như một argument, không làm xuất hiện lệnh thứ hai |
| Option được giới hạn | User không thể thêm `--output`, `--config`, `--help` hoặc option nguy hiểm |
| Path được xác thực | File/resource được tra qua ID đã phân quyền, không dùng raw path |
| Environment đáng tin | `PATH`, `HOME`, thư mục làm việc, locale và biến cấu hình không do caller chi phối |
| Quyền tối thiểu | Service process không có quyền ghi/đọc ngoài nhiệm vụ |
| Thời gian và tài nguyên có hạn | Process timeout, I/O limit, concurrency và cleanup hoạt động |
| Output đúng context | stdout/stderr không thành HTML, command mới hoặc log chứa secret |
| Khi bị reject không có side effect | Invalid request không tạo child process hoặc thay đổi dữ liệu |
| Audit đủ chứng cứ | Ghi loại operation, exit code, duration; không ghi raw secret/command line nhạy cảm |

**Không nên chỉ assert HTTP status 400/200.** Một endpoint có thể trả lỗi đúng nhưng process không mong muốn đã chạy trước khi lỗi được phát hiện. Ngược lại, một chương trình được phép có thể thoát với mã khác 0 mà không hề có injection.

## 3. Mô hình dữ liệu đi tới process sink

```mermaid
flowchart TD
    A["HTTP / queue / file metadata"] --> B["Strict type/schema validation"]
    B --> C["Authentication + resource authorization"]
    C --> D["Registry / ID -> trusted file path"]
    D --> E["Build fixed executable + argv"]
    E --> F["Process API, shell disabled"]
    F --> G["OS process under restricted identity"]
    G --> H["Bounded stdout/stderr + exit status"]
    H --> I["Typed response / safe logging"]
    A -.-> J["Raw data never forms shell source"]
    E -.-> K["Option grammar and -- semantics tested"]
    F -.-> L["Timeout, env, cwd, resource quotas"]
```

Các điểm cần kiểm tra gồm:

- **Source:** query/body/header, file name từ upload, message queue, database record hay third-party API.
- **Transformation:** decode URL, Unicode normalization, path mapping, template interpolation hoặc string concatenation.
- **Sink:** `system`, `popen`, `subprocess`, `child_process`, `Runtime.exec`, `ProcessBuilder`, `exec.Command` hoặc wrapper tùy hệ.
- **Interpreter:** shell parser, command-line parser của executable, runtime module loader hoặc command wrappers.
- **Privilege:** OS user, container capabilities, filesystem/network access và working directory.
- **Output:** exit code, stdout, stderr, generated files, network calls hoặc business result.

**Test ở đúng sink cuối**, không chỉ kiểm tra một hàm `sanitizeInput` nằm ở đầu luồng. Dữ liệu có thể bị decode, nối chuỗi hoặc chuyển đổi sau validation.

## 4. Ba kiểu lỗi thường bị gọi chung là “command injection”

### 4.1. Shell command injection

Một ứng dụng dựng một chuỗi rồi đưa cho shell:

```python
# KHÔNG AN TOÀN: ví dụ cần phát hiện trong review/test.
command = "some-tool --input " + raw_name
subprocess.run(command, shell=True)
```

Shell có ngôn ngữ riêng: separator, pipeline, command substitution, quotes, redirection và expansions. Nếu input ảnh hưởng đến **shell source**, đường xử lý không còn chỉ là “tên file”.

### 4.2. Argument hoặc option injection

Không có shell vẫn có thể có lỗi:

```python
# Không dùng shell, nhưng raw_name có thể bị tool
# diễn giải như một option nếu chương trình hỗ trợ nó.
subprocess.run(
    ["/usr/bin/some-tool", raw_name],
    shell=False,
)
```

Nếu `raw_name` là `--config=...` và tool coi đó là một option, dữ liệu đã bị nâng thành điều khiển **trong parser của executable**.

Biện pháp phù hợp tùy tool: **allowlist giá trị**, không cho caller chọn flags, dùng **option terminator `--` khi chương trình hỗ trợ** hoặc thiết kế input dưới dạng path/file descriptor an toàn. Không khẳng định mọi tool đều hiểu `--`.

### 4.3. Executable/path/environment injection

Một service có thể dùng API argv đúng nhưng vẫn cho caller chọn executable, working directory hoặc environment:

```js
// KHÔNG NÊN:
spawn(req.body.program, req.body.args, {
  env: req.body.env,
  cwd: req.body.cwd,
});
```

Vấn đề ở đây là **quyền điều khiển process**, không chỉ ký tự đặc biệt. Test phải khẳng định executable, option set, `cwd` và những biến môi trường quan trọng do code/config trusted quyết định.

## 5. Lập inventory command sinks trước khi viết test

Không thể kiểm thử đầy đủ nếu không biết ứng dụng gọi process ở đâu.

| Khu vực | Ví dụ công việc | Điểm cần review |
| --- | --- | --- |
| File upload | Image/PDF/AV conversion | Tên file, format, tool flags, output path |
| Backup/report | Compression, archival, exporters | Output target, archive entry path |
| Networking | DNS lookup, diagnostics | Hostname, command options, quyền network |
| Media | ffmpeg, thumbnail generation | Input URLs, protocol/codec options |
| Build automation | Compiler, formatter | Config files, response files, include paths |
| Source control | git clone/fetch/status | Remote URL, flags, hooks, local config |
| Printing | PDF/print job | Printer name, document path, custom options |
| Scheduler | Background tasks | Job payload/tenant, environment |
| Admin tooling | Shell wrappers, scripts | Caller privileges, executable identity |
| Legacy code | `system` / `exec` helper | Hidden shell interpretation |

**Không coi hàm wrapper có tên `safeRun` là đủ.** Hãy đọc implementation thực và test **thứ được truyền vào process API**.

Nếu use case chỉ cần đọc file, tính hash, nén dữ liệu hoặc tạo thumbnail, hãy cân nhắc **thư viện có API typed** thay vì khởi chạy external process. Giảm số process sinks thường đơn giản hơn cố bảo vệ mọi tổ hợp shell syntax.

## 6. Kế hoạch kiểm thử theo tầng

Một chiến lược hiệu quả cần nhiều lớp:

1. **Static review:** phát hiện shell string concatenation, dynamic executable, unsafe options và temp files.
2. **Unit tests:** truyền input vào command builder rồi so exact executable/`argv`/options.
3. **Process adapter tests:** spy/mock vào API gọi process để chắc `shell:false`, `cwd` và `env` đúng.
4. **Integration tests:** dùng **benign argv-echo executable** trong sandbox, kiểm tra đúng argument boundaries.
5. **E2E tests:** gửi request qua API và quan sát process behavior/resource effects.
6. **Adversarial regression:** thử các dạng text có special characters nhưng không có side effects phá hoại.
7. **Operational checks:** audit process tree, exit status, timeout, logs, cleanup và quyền OS.
8. **Cross-platform tests:** đúng OS, interpreter, quoting và tool version tại nơi chạy production.

| Lớp | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| Unit test builder | Executable/args/flags đúng quy tắc | OS/runtime có thực sự tách argv không |
| Mock process API | App gọi đúng wrapper/options | Shell hoặc binary thật có behavior khác |
| Integration với executable giả | Boundary argument và process invocation | Mọi option grammar của tool production |
| Integration với tool thật trong lab | Option parsing, output, timeout | Full production network/OS policy |
| E2E với API và audit | Luồng auth→process→output có tác động gì | Không bao phủ mọi input vô hạn |
| Static/SAST | Những pattern nguy hiểm đã biết | Không tự chứng minh data flow runtime an toàn |

**Không tuyên bố “không thể bị command injection” chỉ vì một payload vô hại không kích hoạt hành vi lạ.** Kết luận nên giới hạn theo đường đi, sink và biến thể input đã được xác minh.

## 7. Định nghĩa test oracle: phải nhìn gì để biết input vẫn là dữ liệu?

**Test oracle** là tiêu chí quan sát cho PASS/FAIL. Một oracle tốt **không dựa vào việc lệnh vô hại có in chuỗi canary hay không** nếu stdout có thể chứa chính input đó một cách hợp lệ.

Ví dụ request chứa string:

```text
hello; echo __SAFE_CANARY_42__
```

Nếu một tool được thiết kế để **in lại arguments**, stdout hiển thị `__SAFE_CANARY_42__` là hoàn toàn bình thường. Do đó oracle “stdout có canary = injection” là **sai**.

### Oracle tốt hơn

- Kiểm tra **số process được spawn**: đúng một executable được duyệt, không có child process lạ.
- Quan sát **executable path và argv boundaries**: toàn bộ string input nằm trong **một argument**.
- Kiểm tra output ở format có cấu trúc như JSON array của argv: parse lại, so equality.
- Kiểm tra không có **file canary/side effect** nào được tạo bởi hành vi ngoài ý định, trong một sandbox riêng.
- Kiểm tra không phát sinh network request bất thường.
- Kiểm tra exit code, transaction/business state và audit trail.
- Với input bị validation reject, xác nhận **process API không được gọi**.

### Phân biệt hai loại dữ liệu canary

**Inert marker:** một chuỗi tùy ý như `__SAFE_CANARY_42__` được dùng để kiểm tra equality của dữ liệu.

**Benign command-looking fixture:** chuỗi trông giống shell syntax, ví dụ `hello; echo __SAFE_CANARY_42__`. Chỉ dùng để kiểm tra rằng nó vẫn là **literal argv**, không dùng làm lệnh tấn công trên hệ thống thật.

Cần xác định kết quả mong đợi **trước khi chạy test**, không giải thích PASS/FAIL theo cảm tính sau khi thấy một dòng output.

## 8. Thiết kế API test: invalid input không được khởi chạy process

Ví dụ một endpoint chỉ nhận upload ID do server cấp:

```json
{
  "uploadId": "up_9f0a8b7c6d5e4f32"
}
```

Contract giả định:

- `uploadId` là string, từ 19 ký tự gồm prefix `up_` và 16 ký tự hexadecimal thường.
- Không cho raw path, binary name, command flags hoặc environment variables trong request.
- Principal phải được phép đọc file thuộc upload ID.
- Server tra `uploadId` qua registry/database và nhận trusted file path.
- Tool thực thi do deployment config định nghĩa, không do user nhập.

### Validation không làm nhiệm vụ escape shell

```js
export function validateUploadId(value) {
  if (typeof value !== "string" || value.length !== 19) {
    throw new Error("INVALID_UPLOAD_ID");
  }

  const match = /^up_[0-9a-f]{16}$/.exec(value);
  if (match === null || match[0] !== value) {
    throw new Error("INVALID_UPLOAD_ID");
  }

  return value;
}
```

`match[0] === value` ngăn kết quả partial match, kể cả trường hợp dấu `$` có thể khớp trước ký tự newline cuối trong một số JavaScript regex semantics.

**Allowlist ID** hữu ích vì business contract là ID opaque đơn giản. Nếu ứng dụng là công cụ tìm kiếm cho phép text chứa `;`, quote hoặc dấu `<`, không được loại text hợp lệ chỉ để “chặn injection”: vẫn phải giữ value khỏi command source bằng safe process API.

## 9. Node.js: build command với executable và argv cố định

Ví dụ tính SHA-256 trên Linux dùng GNU `sha256sum`. Đây là **minh họa theo nền tảng**; đường dẫn binary, `--` và cú pháp option cần được kiểm chứng trên tool/version của môi trường triển khai.

```js
import { promisify } from "node:util";
import { execFile } from "node:child_process";

const execFileAsync = promisify(execFile);
const SHA256_BIN = "/usr/bin/sha256sum";

// Đặt validateUploadId của mục 8 trong cùng module này
// hoặc import nó từ một module validation trusted.

export function buildChecksumInvocation(
  uploadId,
  lookupAuthorizedPath
) {
  const checkedId = validateUploadId(uploadId);

  // Hàm này phải xác minh quyền của principal/tenant ở
  // service layer và trả path trusted từ registry.
  const filePath = lookupAuthorizedPath(checkedId);
  if (typeof filePath !== "string" ||
      filePath.length === 0) {
    throw new Error("UPLOAD_NOT_ACCESSIBLE");
  }

  return Object.freeze({
    executable: SHA256_BIN,
    args: Object.freeze(["--", filePath]),
  });
}

async function runChecksum(invocation) {
  // Chỉ truyền invocation được build bởi trusted code,
  // không dùng object raw từ request.
  const result = await execFileAsync(
    invocation.executable,
    invocation.args,
    {
      shell: false,
      cwd: "/srv/app",
      env: {
        LANG: "C",
        PATH: "/usr/bin:/bin",
      },
      timeout: 1500,
      maxBuffer: 8192,
      windowsHide: true,
    }
  );
  // Chỉ lấy digest theo format GNU sha256sum phổ biến;
  // không đưa raw filename/stdout trở lại API.
  const match = /^([0-9a-f]{64}) [ *]/.exec(result.stdout);
  if (match === null) {
    throw new Error("INVALID_CHECKSUM_OUTPUT");
  }
  return match[1];
}

export async function checksumUpload(uploadId, lookupAuthorizedPath) {
  // API công khai chỉ nhận ID + resolver trusted.
  // Không expose một generic runner nhận executable tùy ý.
  return runChecksum(buildChecksumInvocation(
    uploadId, lookupAuthorizedPath
  ));
}
```

### Điều ví dụ minh họa

1. Executable là đường dẫn absolute được code quản lý.
2. `execFile` chạy binary trực tiếp theo semantics của Node.js, không nối shell string.
3. `args` là một array; tên file không tự tạo thêm argument.
4. `--` nhằm kết thúc options của **GNU `sha256sum`**. Nó chỉ phù hợp nếu tool hỗ trợ.
5. `filePath` đến từ **authorized lookup**, không phải `req.body.path`.
6. `timeout` và `maxBuffer` tạo giới hạn thời gian/output theo API, nhưng không phải sandbox hoàn chỉnh.
7. `cwd` và `env` được ấn định, tránh thừa hưởng vô điều kiện môi trường từ caller.
8. `runChecksum` là hàm nội bộ, còn entrypoint `checksumUpload` luôn đi qua builder; không expose một API chung thực thi arbitrary command lấy từ request.

### Giới hạn phải bổ sung trong production

- `lookupAuthorizedPath` phải thực sự kiểm tra **ownership/tenant**, canonical path, symlink/race và quyền filesystem; ví dụ chỉ phác họa hợp đồng.
- Một path được tra từ database chưa chắc trusted nếu người dùng có thể thao túng bản ghi mapping hoặc filesystem.
- `execFile` timeout có thể yêu cầu hủy process, nhưng không bảo đảm dọn toàn bộ process tree trong mọi tình huống.
- Nếu output mang dữ liệu nhạy cảm, không log nguyên `stdout`/`stderr`; validate format, giới hạn và redaction.
- `sha256sum` có thể in cả tên file bên cạnh digest; ví dụ chỉ trích 64 ký tự hex khi prefix đúng format GNU thông thường, không trả raw stdout ra HTTP. Với filename đặc biệt, GNU có thể dùng dạng output escape khác và ví dụ sẽ **fail closed**; production cần parser đầy đủ theo contract của tool, không đoán format. Nếu chỉ cần checksum, cân nhắc Node `crypto.createHash` để bỏ hẳn external command sink.
- Cần concurrency limit, service account ít quyền, filesystem isolation và resource quotas.
- `execFile` có behavior theo OS; trên Windows, script `.bat/.cmd` có cơ chế đặc thù và không nên được cho user chọn tùy ý.

**Không truyền đối tượng invocation do client tự gửi vào `runChecksum`.** Đường đi được phép là trusted builder → process runner, không phải request → runner.

## 10. Unit test Node.js: khẳng định executable, argv và reject trước spawn

```js
import { describe, expect, it, vi } from "vitest";
import {
  buildChecksumInvocation,
  validateUploadId,
} from "./checksum.js";

const ID = "up_9f0a8b7c6d5e4f32";

describe("checksum invocation builder", () => {
  it("giữ executable và argv dưới quyền server", () => {
    const lookup = vi.fn(() => "/srv/uploads/file-01.bin");
    const command = buildChecksumInvocation(ID, lookup);

    expect(lookup).toHaveBeenCalledTimes(1);
    expect(lookup).toHaveBeenCalledWith(ID);
    expect(command.executable).toBe("/usr/bin/sha256sum");
    expect(command.args).toEqual([
      "--",
      "/srv/uploads/file-01.bin",
    ]);
  });

  it("không gọi lookup khi ID có cú pháp điều khiển", () => {
    const lookup = vi.fn();
    const samples = [
      "up_9f0a8b7c6d5e4f32;echo",
      "up_9f0a8b7c6d5e4f32\n",
      "--help",
      "../upload",
      "up_9f0a8b7c6d5e4f32 && more",
    ];

    for (const sample of samples) {
      expect(() => buildChecksumInvocation(sample, lookup))
        .toThrow("INVALID_UPLOAD_ID");
    }
    expect(lookup).not.toHaveBeenCalled();
  });

  it("không dùng raw file path từ request", () => {
    expect(() => validateUploadId("/tmp/other-file"))
      .toThrow("INVALID_UPLOAD_ID");
  });
});
```

Test này chứng minh **hợp đồng builder**, không xác minh thực thi process OS. Ngoài ra, `lookupAuthorizedPath` không nhận principal trong API ví dụ, nên application thật phải **bind principal/tenant** qua context trusted hoặc thay chữ ký thành `lookupAuthorizedPath(principal, uploadId)` và kiểm tra quyền trong service.

**Đừng chỉ test input có dấu `;`.** Command injection không nhất thiết đi qua shell metacharacters; lỗi nghiêm trọng có thể là **option injection**, arbitrary executable hoặc input file path đã bị đổi.

## 11. Integration test argv boundary với executable vô hại

Mục tiêu: chứng minh input được giữ **nguyên như một giá trị**, không trở thành shell source. Dùng một chương trình nhỏ do test sở hữu chỉ in `argv` dưới dạng JSON, hoặc trong Node.js dùng **chính Node executable** như test harness.

```js
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { describe, expect, it } from "vitest";

const execFileAsync = promisify(execFile);

async function echoArgv(input) {
  const source = [
    "const args = process.argv.slice(1);",
    "process.stdout.write(JSON.stringify(args));",
  ].join("");

  const { stdout } = await execFileAsync(
    process.execPath,
    ["-e", source, "--", input],
    {
      shell: false,
      timeout: 1000,
      maxBuffer: 4096,
    }
  );

  return JSON.parse(stdout);
}

describe("argv boundary with a harmless executable", () => {
  it.each([
    "plain text",
    "has space and quote ' \"",
    "hello; echo __SAFE_CANARY_42__",
    "value && another-value",
    "$(marker)",
    "line1\nline2",
    "--help",
    "unicode-đơn-hàng",
  ])("truyền một string nguyên vẹn: %s", async (raw) => {
    const argv = await echoArgv(raw);
    expect(argv).toEqual([raw]);
  });
});
```

### Tại sao test này hữu ích?

- `process.execPath` là executable được **test runner xác định**, không lấy từ HTTP input.
- `["-e", source, "--", input]` giữ `input` thành argument riêng cho Node.
- Source chỉ in dữ liệu; không dùng `eval` trên input.
- Test parse JSON array của `argv` và so sánh nguyên value, không nhầm việc xuất hiện canary trong stdout là thực thi thêm một command.
- String `$(marker)` được dùng như **dữ liệu thử**; chương trình không chạy shell nên không có command substitution.
- Input bắt đầu bằng `--help` phải nằm sau option separator của **Node**, không biến thành Node option.

### Giới hạn

Đây là test **Node argument boundary**. Nó không xác minh option parsing của `sha256sum`, `ffmpeg`, `git` hoặc tool production khác. Các tool có thể hiểu `--`, @response files, variable expansion trong config hoặc special input prefixes theo cách riêng. Cần thêm **integration test với tool thật** trong sandbox.

## 12. Python: subprocess với argv, shell=False và timeout

Với Python, ưu tiên **list arguments** và `shell=False` khi không có nhu cầu thực sự dùng shell.

```python
import os
import subprocess

SHA256_BIN = "/usr/bin/sha256sum"

def checksum_file(authorized_path: str) -> str:
    # authorized_path đã được tra cứu theo upload ID và quyền,
    # không phải raw path do client cung cấp.
    completed = subprocess.run(
        [SHA256_BIN, "--", authorized_path],
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=1.5,
        check=True,
        cwd="/srv/app",
        env={
            "LANG": "C",
            "PATH": "/usr/bin:/bin",
        },
    )
    return completed.stdout
```

**Giới hạn và rủi ro:**

- `shell=False` loại bỏ một parser shell trong đường đi nhưng **không tự ngăn option injection hoặc file path traversal**.
- `subprocess.run(..., timeout=...)` có cơ chế dừng child process của lời gọi này theo Python, nhưng không tự chứng minh mọi tiến trình con do executable sinh ra đã bị dọn.
- `stdout=PIPE`/`stderr=PIPE` trong `run` thu thập output trong memory. Nếu tool có thể in không giới hạn, cần output quotas/stream handling và isolation bổ sung.
- `cwd`, `env` và đường dẫn tool cố định giúp làm rõ environment nhưng phải cấu hình hợp lệ với runtime.
- `check=True` ném `CalledProcessError` khi exit code khác 0. Không echo nguyên exception, stdout hoặc stderr vào HTTP response.
- `authorized_path` vẫn cần kiểm tra ownership, file type, symlink, TOCTOU và filesystem policy.

### Test đơn vị ranh giới process call

```python
import subprocess
from unittest.mock import patch, Mock
from checksum import checksum_file

def test_checksum_uses_safe_argv():
    with patch("subprocess.run") as run:
        run.return_value = Mock(stdout="ok")

        result = checksum_file("/srv/uploads/sample.bin")

        assert result == "ok"
        argv = run.call_args.args[0]
        options = run.call_args.kwargs

        assert argv == [
            "/usr/bin/sha256sum",
            "--",
            "/srv/uploads/sample.bin",
        ]
        assert options["shell"] is False
        assert options["timeout"] == 1.5
        assert options["stdin"] == subprocess.DEVNULL
```

Mock trên chỉ xác minh lời gọi process API của hàm, không thay integration test với process thật.

## 13. Java ProcessBuilder: test command list, không dựng shell source

`ProcessBuilder` nhận chương trình và arguments dưới dạng danh sách. Đây là một cơ chế phù hợp khi phải khởi chạy tool ngoài; vẫn cần validate input và hiểu parser của tool.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class ChecksumCommand {
    public static ProcessBuilder builder(Path authorizedFile) {
        return new ProcessBuilder(
            "/usr/bin/sha256sum",
            "--",
            authorizedFile.toString()
        )
        .directory(new java.io.File("/srv/app"));
    }

    public static void run(Path authorizedFile)
            throws IOException, InterruptedException {
        ProcessBuilder builder = builder(authorizedFile);
        builder.environment().clear();
        builder.environment().put("LANG", "C");
        builder.environment().put("PATH", "/usr/bin:/bin");

        Process process = builder.start();
        try {
            // Demo timeout. Production còn phải drain bounded
            // stdout/stderr, đóng streams và dọn process tree.
            if (!process.waitFor(2, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
                throw new IOException("PROCESS_TIMEOUT");
            }
            if (process.exitValue() != 0) {
                throw new IOException("PROCESS_FAILED");
            }
        } finally {
            process.getInputStream().close();
            process.getErrorStream().close();
            process.getOutputStream().close();
        }
    }
}
```

### Test builder

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

class ChecksumCommandTest {
    @Test
    void doesNotConstructShellSource() {
        ProcessBuilder builder = ChecksumCommand.builder(
            Path.of("/srv/uploads/file a; b.bin")
        );

        assertEquals(
            List.of(
                "/usr/bin/sha256sum",
                "--",
                "/srv/uploads/file a; b.bin"
            ),
            builder.command()
        );
    }
}
```

Đoạn test xác nhận một argument chứa khoảng trắng và dấu chấm phẩy **không tạo thành command thứ hai trong `ProcessBuilder.command()`**. Nó chưa chứng minh file đó hợp lệ, cũng không khẳng định executable đã chạy đúng.

**Cần lưu ý về I/O deadlock:** một process có thể bị chặn khi stdout/stderr pipes đầy. Mẫu `waitFor` rồi đọc streams trong ví dụ chỉ phù hợp với **tool được biết output nhỏ**; production nên đọc streams đồng thời có giới hạn hoặc redirect output có kiểm soát. Test timeout cũng phải xác minh cleanup khi executable không phản hồi.

## 14. Go exec.CommandContext: cancellation và argument list

`os/exec` của Go truyền arguments cho executable trực tiếp thay vì tự khởi chạy shell. `exec.CommandContext` thêm context cancellation.

```go
package checksum

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func CheckFile(
    parent context.Context,
    authorizedPath string,
) (string, error) {
    ctx, cancel := context.WithTimeout(
        parent, 1500*time.Millisecond,
    )
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        authorizedPath,
    )
    cmd.Dir = "/srv/app"
    cmd.Env = []string{
        "LANG=C",
        "PATH=/usr/bin:/bin",
    }

    output, err := cmd.Output()
    if err != nil {
        if errors.Is(ctx.Err(), context.DeadlineExceeded) {
            return "", ctx.Err()
        }
        return "", err
    }

    return string(output), nil
}
```

### Điều cần test

- Tham số `authorizedPath` là một argument duy nhất.
- Context từ caller được truyền qua, timeout không bị reset vô hạn.
- Khi deadline kết thúc, child process bị xử lý theo semantics Go/OS; không tự giả định toàn bộ process tree đã chết.
- Không truyền command string gồm executable + user value vào `exec.Command`.
- `cmd.Output()` giữ toàn bộ stdout trong bộ nhớ; tool in nhiều dữ liệu cần bounded streaming/quotas.
- Nếu process tạo file hoặc giao tiếp network, cần kiểm tra side effects và sandbox permissions.

**Không dùng `sh -c` hoặc `cmd /c` chỉ để tận dụng pipe, redirect hay wildcard**. Nếu cần các thao tác đó, cân nhắc API của ngôn ngữ hoặc một pipeline có các bước cố định, tách biệt.

## 15. Windows: cmd.exe, PowerShell và quoting không đồng nhất POSIX

Windows có những lớp parsing khác nhau:

- API tạo process nhận executable và command line theo hệ điều hành/CRT semantics.
- `cmd.exe` có syntax cho các ký tự `&`, `|`, `^`, `%`, redirect và variable expansion.
- PowerShell có grammar riêng cho quoting, expressions, pipelines và interpolation.
- `.bat`/`.cmd` scripts thường được thực thi thông qua command interpreter.
- Một chương trình native có thể có cơ chế parse arguments khác, đặc biệt đối với quotes và backslashes.

### Test cases cần bổ sung trên Windows

```text
literal text with space
quote " and apostrophe '
ampersand & and pipe |
caret ^ and percent % and exclamation !
backslash \ and trailing backslash
leading hyphen - and double dash --
newline and tab (contract permitting)
unicode path and filename
.cmd / .bat filename as data, not executable
```

**Không copy nguyên cách quote POSIX sang PowerShell/Windows.** Một chuỗi đã `shlex.quote` cho POSIX shell không tự an toàn khi dùng trong `cmd.exe` hoặc PowerShell.

### C# ProcessStartInfo.ArgumentList

```csharp
using System;
using System.Diagnostics;

static ProcessStartInfo BuildInfo(string authorizedPath)
{
    var info = new ProcessStartInfo
    {
        FileName = @"C:\Program Files\AppTools\checksum.exe",
        UseShellExecute = false,
        CreateNoWindow = true,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        WorkingDirectory = @"C:\ProgramData\AppWorker",
    };

    // Chỉ khi executable thực sự hỗ trợ "--".
    info.ArgumentList.Add("--");
    info.ArgumentList.Add(authorizedPath);
    return info;
}
```

`ArgumentList` phù hợp hơn việc tự ghép chuỗi `Arguments` từ input. Vẫn phải kiểm chứng syntax và cách executable đích phân tích `argv`. Đường dẫn tool là ví dụ, không phải tài nguyên có sẵn trên mọi máy.

## 16. Option injection: kiểm thử dấu gạch ngang và response files

Một lỗi có thể không cần shell. Nếu tool hiểu argument bắt đầu bằng `-` là option, một filename do user điều khiển có thể thay đổi hành vi của tool.

### Các trường hợp kiểm thử

| Input/điều kiện | Rủi ro cần kiểm tra | Oracle |
| --- | --- | --- |
| `--help` như tên file | Tool nhận thành flag | Không có help/flag mode ngoài dự kiến |
| `-o` | Output path option | Không thay output target |
| `--config=...` | Chọn config khác | Config không bị user đổi |
| `@file` | Một số tool đọc response file | Không chấp nhận file điều khiển ngoài scope |
| `-` | Một số CLI hiểu stdin/stdout | Không đọc stream ngoài ý định |
| `file with spaces` | Split sai argument | Đúng một argv |
| `name;other` | Shell separator nếu bị ghép source | Không tạo process thứ hai |
| `*.txt` | Wildcard expansion | Không mở rộng tùy ý |
| File chứa newline | Log/arg parsing side effect | Bounded output và đúng argv |
| Path có symlink | Resolve file ngoài vùng | File ownership/containment còn đúng |

### Thực hành an toàn

- Không nhận CLI option text từ caller.
- Dùng enum do server map thành flags cố định.
- Dùng `--` **chỉ khi tài liệu và test xác nhận tool hỗ trợ**.
- Nếu tool có response-file syntax, URL schemes, filename prefixes hoặc nested config, hạn chế hoặc cô lập chúng.
- Đối với file do user upload, server đặt tên lưu trữ riêng và map qua opaque ID.
- Nếu có thể, dùng API nhận file descriptor/stream hoặc thư viện thay vì path string.

**Một test `shell:false` PASS không chứng minh option injection đã được loại bỏ.**

## 17. Environment, PATH, working directory và executable hijacking

Một call có `argv` đúng vẫn có thể chạy sai chương trình hoặc nạp sai thư viện/config nếu environment không được kiểm soát.

Các nguồn rủi ro:

- Chạy executable qua **tên tương đối** và tìm qua `PATH` không đáng tin.
- `cwd` trỏ đến thư mục upload mà user có quyền ghi.
- `HOME`/user profile khiến tool đọc config mà user sửa được.
- Environment variables ảnh hưởng plugin loader, dynamic libraries, executable behavior.
- Tool cho phép đọc config/hook files hoặc scripts từ thư mục hiện tại.
- Temporary directory có tên/path đoán được hoặc quyền quá rộng.
- Container/process chạy với root/admin hoặc quyền network không cần.

### Phần nên assert trong test

```text
executablePath = absolute trusted binary
cwd = trusted readonly or controlled working directory
env = explicit allowlisted variables
runtimeIdentity = least-privilege service account
filesystem = permitted input/output mounts only
network = denied unless business requires
tempFiles = private directory, unique names, cleanup
```

Không nên ép mọi tool dùng environment rỗng nếu nó cần biến hệ thống hợp lệ. Hãy **xây allowlist environment theo executable thực**, kiểm thử dependency và xóa quyền không cần.

## 18. Path traversal, symlink và TOCTOU là rủi ro riêng

Khi process làm việc với tệp, ID/filename có thể bị dùng để truy cập ngoài vùng cho phép. Điều này khác shell injection nhưng có thể có tác động tương tự nếu tool đọc/ghi file nhạy cảm.

### Những lỗi phổ biến

- Client gửi trực tiếp `../../config` làm path.
- Check `path.startsWith(base)` dạng string nhưng không kiểm tra path separator/canonicalization.
- Check path một lần rồi file bị thay bằng symlink trước khi process mở (**TOCTOU**).
- Chương trình ngoài tự theo symlink hoặc archive entries dẫn tới path traversal.
- File upload có tên bắt đầu bằng `-` khiến CLI hiểu nhầm là option.
- Output path do user chọn làm tool ghi đè file khác.

### Cách thiết kế

1. App nhận **opaque file ID** và xác minh principal/tenant.
2. Database/registry map ID sang đối tượng storage do server kiểm soát.
3. Có path containment/symlink policy trên **biểu diễn và filesystem thực**.
4. Dùng filesystem permissions, private directories, safe file opening khi nền tảng hỗ trợ.
5. Process identity không có quyền đọc/ghi ngoài nhiệm vụ.
6. Tách input/output directories, cấm file đặc biệt không cần.
7. Với paths chứa dấu `-`, dùng argument grammar/option terminator được xác nhận.
8. Test canary files vô hại **nằm ngoài thư mục cho phép** trong sandbox, bảo đảm không bị đọc/ghi.

**Không coi việc chặn chuỗi `../` là giải pháp đầy đủ**: symlink, normalization và các bộ parser khác có thể tạo tình huống vượt boundary.

## 19. Tạo test canary không phá hoại

Để quan sát side effects, có thể chuẩn bị môi trường lab:

```text
sandbox/
  inputs/
    allowed.txt
  forbidden/
    sentinel.txt       # nội dung giả, không nhạy cảm
  output/
  process-audit/
```

Test có thể assert:

- File `allowed.txt` được đọc khi caller có quyền.
- File `forbidden/sentinel.txt` không bị process đọc hoặc sửa.
- Không có file canary ngoài ý định được tạo.
- Không có kết nối network tới endpoint ngoài lab.
- Không có child process lạ.
- Sau timeout, không còn process chạy hay temp file chưa cleanup.

**Lưu ý về oracle:** việc không xuất hiện file canary **không chứng minh tuyệt đối** không có command injection. Một lệnh có thể không tạo file, bị OS chặn hoặc chạy thất bại. Kết hợp process audit, argv equality và quyền sandbox để có bằng chứng đáng tin hơn.

### Đừng dùng payload phá hoại

Không cần thực hiện lệnh xóa dữ liệu, tải mã từ Internet, thay đổi ACL hoặc đọc secrets thực tế. Mục tiêu là xác minh **ranh giới thực thi**, không phải gây tác động. Một test fail phải được thiết kế để không làm hỏng máy hoặc dữ liệu được chia sẻ.

## 20. Test timeout, cancellation và resource limits

Một process injection vulnerability thường đi kèm nguy cơ **DoS**: input làm tool chạy lâu, in quá nhiều dữ liệu, giữ file handles hoặc tạo nhiều tiến trình.

| Tài nguyên | Test | Điều cần kiểm tra |
| --- | --- | --- |
| Runtime | Tool lab cố ý chờ ngắn hơn/vượt budget | Timeout đúng, caller nhận lỗi có kiểm soát |
| Process tree | Tool lab spawn một child được phép | Cleanup theo policy khi parent bị hủy |
| Stdout/stderr | Tool lab in output giới hạn và quá ngưỡng | Không cạn RAM; max bytes có hiệu lực |
| Concurrency | Nhiều request nhỏ trong test lab | Queue/rate limit không cho spawn vô hạn |
| File descriptors | Tool mở file/stream | Đóng handles sau failure |
| Temporary files | Tool tạo output tạm | Cleanup/quarantine khi lỗi |
| Network | Tool thử outbound tới lab endpoint | Egress policy đúng |
| CPU/memory | Tool kiểm thử workload nhỏ | OS/container resource quotas có hiệu lực |
| Request cancellation | Client ngắt HTTP | Không để worker/process mồ côi |
| Retries | Tool fail deterministic | Không retry vòng lặp vô hạn |

### Timeout không thay cleanup

Một driver `timeout=1000` có thể hủy **direct child** nhưng không bảo đảm mọi descendants bị hủy trên mọi OS. Nếu executable được phép spawn children, phải dùng process-group/job-object/container control thích hợp và test trong môi trường thực.

Nếu process đã thực hiện side effect trước khi timeout, response lỗi không đồng nghĩa hành động đã được rollback. Cần thiết kế file staging/atomic rename, idempotency hoặc compensation theo nghiệp vụ.

## 21. Least privilege là một phần của kết quả test

Một lời gọi process an toàn hơn khi account chạy nó chỉ có quyền tối thiểu:

- Không chạy root/Administrator khi không cần.
- Chỉ đọc input files đã được duyệt.
- Chỉ ghi output directory riêng.
- Không thể sửa executable, script hoặc config tin cậy.
- Không được đọc secrets/config của service khác.
- Không có network access nếu tác vụ không cần.
- Giới hạn process count, CPU, memory, disk và thời gian.
- Không có khả năng tự nâng quyền qua container privileges hoặc host mounts.

### Negative permission tests

Trong sandbox với fixture giả:

1. Process cố đọc file trong allowed directory → thành công.
2. Process cố truy cập sentinel ở vùng cấm → bị từ chối.
3. Process cố ghi output ra ngoài vùng cho phép → bị từ chối.
4. Process cố dùng network khi policy cấm → không kết nối.
5. Process không thể sửa binary/config của chính nó.
6. Upload ID của tenant khác bị service từ chối **trước khi spawn**.

Một test chính sách filesystem có thể chạy một executable kiểm tra quyền rất đơn giản, thay vì cố khai thác shell. **Không thực hiện phép thử trên secrets hoặc filesystem production.**

## 22. Code review: những dấu hiệu cần điều tra ngay

### Python

```python
# Pattern cần review kỹ:
os.system("tool " + raw)
subprocess.run("tool " + raw, shell=True)

# Tốt hơn nếu tool cố định và argv được kiểm soát:
subprocess.run(
    ["/usr/bin/tool", "--", authorized_path],
    shell=False,
)
```

### Node.js

```js
// Pattern cần review:
exec("tool " + rawInput);

// Cấu trúc ưu tiên khi phù hợp:
execFile("/usr/bin/tool", ["--", authorizedPath], {
  shell: false,
});
```

### Java

```java
// Cần review: chạy shell và nối raw input.
new ProcessBuilder(
    "/bin/sh", "-c", "tool " + rawInput
);

// Tốt hơn: argv riêng, executable cố định.
new ProcessBuilder(
    "/usr/bin/tool", "--", authorizedPath
);
```

### Go

```go
// Cần review:
exec.Command("sh", "-c", "tool "+raw)

// Tốt hơn:
exec.Command("/usr/bin/tool", "--", authorizedPath)
```

**Những mẫu “tốt hơn” vẫn cần test option grammar, path ownership, tool behavior, environment và privilege.** `--` được dùng trong ví dụ chỉ phù hợp với CLI hỗ trợ nó.

### Cẩn trọng với helper wrappers

Các hàm `runCommand`, `runScript` hoặc `execute` có thể giấu hành vi `shell:true` hoặc tự thêm flags. Khi static review tìm thấy command sink, hãy theo call graph tới process API thực. Không chỉ xem tên helper hay comment `safe`.

## 23. Các chuỗi test nên đưa vào regression suite

Không cần những payload phá hoại. Dùng fixture như **giá trị literal**, quan sát exact arguments và không có process lạ.

| Nhóm | Chuỗi đại diện | Mục tiêu |
| --- | --- | --- |
| Normal | `report.txt` | Baseline thành công |
| Whitespace | `file with spaces.txt` | Không split arguments |
| Quote | `item"quote'.txt` | Không phá quoting |
| POSIX separator | `x; echo __SAFE_CANARY__` | Không biến thành shell source |
| Boolean connector | `a && b` | Không mở command thứ hai |
| Pipeline marker | `a | b` | Không tạo pipeline |
| Substitution marker | `$(marker)` | Không được shell diễn giải |
| Backtick text | Text chứa backtick literal | Không có source execution |
| Newline/tab | `line1\nline2` | Contract/argv/log behavior rõ |
| Leading hyphen | `--help` | Không thành CLI option |
| Single hyphen | `-` | Không thành stdin trừ khi policy cho phép |
| At prefix | `@config` | Không thành response file nếu tool có hỗ trợ |
| Glob marker | `*.txt` | Không mở rộng shell wildcard ngoài ý định |
| Unicode | `đơn-hàng-測試` | Encoding/normalization đúng |
| Windows chars | `a & b ^ c % d ! e` | Không qua cmd parser |
| File traversal | `../outside` | Không vượt resource boundary |
| Percent encoding | `%2F`, `%252F` | Không decode hai lần ngoài policy |
| Empty/null | `""`, `null` | Reject hoặc xử lý theo contract |
| Oversize | String vượt max | Reject trước spawn |
| NUL | Embedded NUL | API/validator reject có kiểm soát |
| Multiple inputs | Array quá nhiều items | Bounded processes và concurrency |

**Không áp bảng này như blacklist cho mọi free-text.** Nếu sản phẩm cho phép người dùng nhập cú pháp shell làm **nội dung bài học**, ứng dụng vẫn phải lưu/hiển thị được nó dưới dạng data. Test kiểm tra không biến nó thành command, không cấm người dùng viết text hợp lệ.

## 24. E2E test: xác minh không có side effect bất thường

Một E2E test có thể gồm:

1. Provision môi trường test cô lập, fixtures và service account ít quyền.
2. Bật process audit/eBPF/OS event monitoring theo năng lực hệ thống, có privacy controls.
3. Gửi request hợp lệ, xác minh đúng một operation được duyệt.
4. Gửi ID sai contract, xác minh response hợp lý và **không spawn process**.
5. Gửi input tương tự shell syntax trong field free-text, xác minh nó vẫn là data.
6. Thử path/option-like strings theo contract; nếu bị reject, xác minh reject trước spawn.
7. Đối chiếu executable path, argv và process tree với allowlist.
8. Xác minh files/network ngoài scope không bị tác động.
9. Gây timeout bằng **tool lab vô hại**; xác minh cleanup, response và logs.
10. Kiểm tra stdout/stderr không bị echo vào HTML/JSON lỗi theo cách nguy hiểm.
11. So sánh behavior trên môi trường OS/tool version tương ứng production.
12. Ghi lại evidence và reset sandbox sau test.

### Thiết kế assertion dựa trên audit

```text
Expected:
  executable = "/usr/bin/sha256sum"
  arguments  = ["--", "/srv/uploads/fixture.bin"]
  processCount = 1
  shellSpawned = false
  unexpectedChildren = 0
  forbiddenFileAccess = 0
  externalNetworkConnections = 0
  exitStatus = 0
  timeout = false

Actual:
  thu từ adapter logs + OS audit trong test env
```

**Đừng dựa vào việc “không thấy dòng nào trong stderr” để chứng minh không có injection.** Một lệnh ngoài ý định có thể chạy mà không in output.

## 25. Ma trận test coverage theo nguồn, sink và nền tảng

| Trường hợp | Unit | Integration | E2E/OS audit |
| --- | --- | --- | --- |
| Executable cố định | Assert builder | Spawn stub | Process image/path |
| `argv` được tách riêng | Assert array | Echo argv | Process event args |
| Shell disabled | Inspect options | Test benign syntax | Không có shell child |
| Leading dash | Field validation | Tool option test | No behavior drift |
| Response file `@` | Input policy | CLI-specific test | File access audit |
| Raw file path | Reject before lookup | Authorized registry | Filesystem containment |
| Symlink race | N/A | Controlled filesystem | OS-level checks |
| User-controlled environment | Assert env | Inject fake env in lab | Env/config isolation |
| stdout limit | Assert config | Verbose stub | Memory/latency |
| Timeout | Assert budget | Slow stub | No orphan child |
| Cancellation | Control context | Cancel process | Process tree cleanup |
| Negative authorization | Service test | API + fake file | No unauthorized access |
| Windows quoting | OS-specific builder | Native executable | Windows process events |
| POSIX quotes/metacharacters | Builder test | Echo argv | No extra process |
| Log redaction | Serializer test | Error pipeline | SIEM/viewer |
| High concurrency | Limits test | Load sandbox | Resource quotas |

**Unit test PASS là cần nhưng không đủ.** Một thay đổi về driver/tool version có thể khiến argument parser, flags hoặc child process behavior thay đổi dù command builder vẫn xuất cùng một array.

## 26. CI/CD: chạy kiểm thử an toàn và phát hiện regression

### Pipeline đề xuất

```mermaid
flowchart TD
    A["PR / commit"] --> B["Static review + SAST checks"]
    B --> C["Unit tests: command builders"]
    C --> D["Integration: argv echo fixture"]
    D --> E["Integration: real tool in isolated sandbox"]
    E --> F["Negative auth + timeout tests"]
    F --> G["Deployment canary + telemetry"]
    G --> H["Periodic OS-specific security regression"]
```

### Các guard cần thiết

- Test jobs dùng **non-production credentials**, ephemeral workspace và dummy data.
- Binary fixtures và tool versions được pin/ghi nhận để tránh drift.
- Không cấp root/admin cho CI job nếu không cần.
- Test fail-fast khi executable/OS không đúng expectation, không tự fallback sang shell.
- Timeout và maximum process count áp dụng cho test runner.
- Không tự chạy scanner với destructive payload hoặc network unrestricted.
- Artifact logs được scrub secrets và có retention phù hợp.
- Test trên đúng những OS/architectures được sản phẩm hỗ trợ.
- Nếu CI không có đúng môi trường production, ghi rõ **coverage gap**, không tuyên bố đã kiểm tra mọi platform.
- Test permission policies ở môi trường có cùng cách mount/ACL với production khi khả thi.

### Regression khi thay dependency

Mỗi lần đổi version của `ffmpeg`, `git`, `tar`, converter, Node/Python/Java/Go runtime hoặc container base image, hãy kiểm tra lại **option parsing, environment semantics, default config, process tree và timeout**. Một API gọi process an toàn về mặt cú pháp vẫn có thể bị ảnh hưởng bởi **hành vi mới của executable đích**.

## 27. False positives và false negatives trong command execution test

### False positive

Test có thể cho là injection khi:

- Tool hợp lệ in lại raw string có chữ `echo` hoặc một canary.
- Một child process hợp lệ được tool tạo theo thiết kế.
- Error code khác 0 xuất hiện do file không tồn tại, không phải injection.
- Một argument có dấu `;` được giữ nguyên nhưng test chỉ tìm ký tự đặc biệt.
- Antivirus/endpoint protection chặn process trong lab.

### False negative

Test có thể bỏ sót khi:

- Chỉ thử một chuỗi metacharacter.
- Mock `spawn` luôn trả thành công, không đi qua API process thật.
- Không kiểm tra option injection (leading `-`, `@file`).
- Đặt fixture không tương thích với OS shell thực.
- Không test cwd/PATH/env, symlink, output path hoặc quyền tenant.
- Không quan sát process tree hay filesystem side effects.
- Test bỏ qua timeout và cleanup.
- Test chỉ check HTTP response, không check origin side effects.
- Một bước decode/normalize xuất hiện **sau** validator trong thực tế.

**Tăng số payload không tự bảo đảm tăng chất lượng.** Hãy mở coverage theo **parser, transformation, sink, environment và side effects**, không chạy hàng nghìn chuỗi mà không có oracle rõ.

## 28. Xử lý một test thất bại và ưu tiên sửa lỗi

Giả sử test xác nhận user value bị ghép vào shell source. Quy trình khắc phục:

1. **Cô lập bằng evidence:** command builder và process API được gọi ở đâu?
2. **Định nghĩa business contract:** user cần chọn dữ liệu hay thực sự phải cung cấp một ngôn ngữ lệnh?
3. **Loại shell:** thay bằng executable cố định + argument list nếu không cần shell.
4. **Giới hạn options:** allowlist flags, không nhận arbitrary CLI arguments.
5. **Kiểm soát resource:** registry ID, owner/tenant auth, path-safe storage.
6. **Giảm quyền:** service identity/container/network/filesystem quotas.
7. **Thêm tests:** cả nguyên nhân cụ thể lẫn các biến thể context tương tự.
8. **Kiểm tra output:** không phản chiếu stderr/command line chứa user input hoặc secret.
9. **Đánh giá phạm vi ảnh hưởng:** có logs/process events cho thấy exploitation trong thời gian trước không?
10. **Release với regression/observability:** theo dõi error rate, performance và chức năng hợp lệ.

**Không cố sửa bằng cách xóa vài ký tự như `;` hoặc `&` rồi tiếp tục dùng shell string.** Shell grammar phức tạp và khác OS; cách bền vững là không biến input thành source ngay từ đầu.

## 29. Những hiểu lầm thường gặp

- **“Không gọi shell là tuyệt đối an toàn.”** Executable vẫn parse arguments/options, config và paths.
- **“`shell:false` nghĩa mọi argv chỉ là text.”** Một argument có thể trở thành flag của chương trình đích.
- **“Escape quote đúng là hết command injection.”** Shell grammar/OS/tool khác nhau; loại bỏ shell source tốt hơn.
- **“Chỉ cần test dấu `;`.”** Option injection, PATH, symlink và environment cũng quan trọng.
- **“Canary xuất hiện trong stdout chứng minh lệnh đã chạy.”** Tool có thể chỉ in chính input.
- **“Không có output chứng minh không có lệnh ngoài ý định.”** Process có thể chạy im lặng.
- **“Test pass với mock process đủ cho production.”** Cần integration và OS audit theo phạm vi.
- **“Filename bắt đầu `-` luôn là dữ liệu.”** Nhiều CLI hiểu nó như option.
- **“Mọi executable hỗ trợ `--`.”** Phải test grammar của tool cụ thể.
- **“Chỉ cần regex chặn ký tự nguy hiểm.”** Không giải quyết dynamic executable hay parser khác.
- **“Đường dẫn là trusted vì lấy từ database.”** Mapping, ownership, symlink và race vẫn cần kiểm soát.
- **“`PATH` không quan trọng khi argv đúng.”** Executable resolution, loader và config có thể bị ảnh hưởng.
- **“Windows và Linux quote giống nhau.”** `cmd.exe`/PowerShell/CRT khác POSIX shell.
- **“Timeout chắc chắn dọn toàn bộ process tree.”** Có thể chỉ hủy direct child.
- **“Read-only tool không thể gây hại.”** Có thể đọc secrets, tiêu CPU, giữ file handles hoặc network.
- **“HTTP 400 chứng minh không có side effect.”** Process có thể đã chạy trước validation.
- **“Càng nhiều payload càng chắc chắn phát hiện.”** Oracle và coverage boundaries quan trọng hơn số lượng.
- **“Unit test process builder chứng minh OS không spawn shell.”** Cần test process thực và audit.
- **“Một command execution test bao phủ SQL/NoSQL injection.”** Mỗi sink có parser và cơ chế bảo vệ riêng.
- **“Khi tool fail, echo stderr sẽ giúp debug vô hại.”** Có thể lộ path, token hoặc tạo log/HTML injection.
- **“Dùng executable absolute đã đủ.”** Còn flags, env, cwd, permissions và I/O.
- **“Không cần test lại khi nâng tool.”** Option grammar và default config có thể đổi.

## 30. Checklist triển khai: Command execution test

1. Đã inventory mọi nơi ứng dụng khởi chạy executable/script/process chưa?
2. Có xác định nguồn untrusted cho từng argument, file name, option và environment không?
3. Có tránh `system`/`exec` với shell string được ghép từ user input không?
4. Khi có thể, đã thay external tool bằng thư viện typed API chưa?
5. Executable có fixed absolute path hoặc trusted registry, không do client lựa chọn không?
6. `argv` có được xây thành array/ArgumentList, không nối source string không?
7. Đã hiểu và test option terminator `--` của **executable cụ thể** chưa?
8. Có chặn arbitrary flags, response files và các tool-specific prefix semantics không?
9. Input free-text có được giữ làm literal data, không bị blacklist sai không?
10. Với opaque IDs, có full-match grammar và bound length không?
11. Resource ID có được xác minh principal/tenant ownership trước process spawn không?
12. Path mapping có kiểm soát traversal, canonicalization, symlink và TOCTOU theo threat model không?
13. Output path/temporary directories có được app quyết định và giới hạn quyền không?
14. `cwd`, `PATH`, `HOME`, locale và environment có trusted policy không?
15. Runtime identity có ít quyền, container/file/network isolation và quotas không?
16. Unit tests có assert exact executable/argv, rejection before spawn và non-mutation of input không?
17. Tests có dùng argv-echo executable vô hại để kiểm tra argument boundaries không?
18. Có test metacharacters POSIX và Windows **như dữ liệu**, không chạy payload phá hoại không?
19. Leading hyphen, single hyphen và `@response` semantics có được test với tool thật không?
20. Có kiểm thử empty/null/oversize, Unicode, newline, NUL và percent decoding theo contract không?
21. Integration tests có chạy trong sandbox với dummy files và kiểm tra side effects không?
22. Có theo dõi process tree, files, network và exit status ngoài HTTP response không?
23. Timeout/cancellation có bảo đảm cleanup theo tool/OS thực không?
24. stdout/stderr có max bytes, safe parsing và không bị echo raw vào HTML/log không?
25. Có giới hạn concurrency/process count và chống resource exhaustion không?
26. Negative permission tests có xác nhận file ngoài scope và network không được truy cập không?
27. Có tests trên đúng OS/tool version, không suy từ mock hoặc môi trường khác không?
28. CI có non-production credentials, tool pinning, deterministic fixtures và redacted logs không?
29. Khi tool/runtime/library thay đổi, regression matrix có chạy lại không?
30. Khi một test fail, quy trình có ưu tiên **loại shell/giới hạn argv và quyền** thay vì blacklist ký tự không?

**Nguyên tắc cốt lõi:** **Command execution test không chỉ kiểm tra một input có chứa ký tự shell gây lỗi hay không; nó phải chứng minh executable, arguments, quyền, environment và side effects đều nằm trong hợp đồng được kiểm soát.** Hãy giữ dữ liệu không tin cậy khỏi shell source, dùng executable cố định và argument arrays, xác minh option grammar/path/authorization, áp giới hạn tài nguyên và kiểm thử đa tầng bằng **canary vô hại, process audit và sandbox cô lập**. Kết quả PASS có ý nghĩa khi có **oracle rõ ràng và coverage được ghi nhận**, không phải khi chỉ một payload không tạo ra dấu hiệu dễ thấy.
