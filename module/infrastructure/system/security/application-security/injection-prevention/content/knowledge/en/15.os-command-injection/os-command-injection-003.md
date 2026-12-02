# Process API tách executable: ngăn OS command injection bằng cách tách chương trình và đối số

> **Chương:** OS command injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Process API tách executable – chạy công cụ ngoài bằng đường dẫn chương trình và mảng argument riêng, không nối dữ liệu không tin cậy thành lệnh shell.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích command injection phát sinh khi input được thông dịch như **cú pháp shell** và vì sao tách executable/argument giúp bảo vệ ranh giới dữ liệu–lệnh.
2. Phân biệt API chạy **chuỗi command qua shell** với API chạy **executable + argv**, gồm Node.js `execFile`/`spawn`, Python `subprocess` và Java `ProcessBuilder`.
3. Nhận diện các giới hạn: **option injection**, shell lồng trong script, đường dẫn tệp bị lợi dụng, chọn executable tùy ý, PATH/environment hijacking.
4. Xây dựng contract đầu vào theo **mục đích nghiệp vụ**, chọn executable/option cố định và chỉ đưa giá trị đã validate vào vị trí argument được phép.
5. Bổ sung xác thực/phân quyền, giới hạn output, timeout, tài nguyên, quyền hệ điều hành và kiểm thử trên chương trình thật.
6. Phân biệt lớp bảo vệ trước command injection với các lỗ hổng khác như path traversal, SSRF, sai quyền, tải file và prompt injection.

## 1. Vì sao backend cần gọi tiến trình bên ngoài?

Có những tác vụ backend phải tương tác với một executable khác: chuyển định dạng ảnh/video, kiểm tra metadata, tạo thumbnail, xử lý tài liệu, gọi phần mềm tích hợp hoặc chạy utility được cài đặt theo cấu hình hệ thống.

Người dùng thường chỉ cần gửi **file ID** hoặc một lựa chọn như `small`/`large`. Nhưng một số ứng dụng lại nhận trực tiếp tên file, tên công cụ hoặc cả chuỗi lệnh. Khi các giá trị đó bị đưa vào **shell command string**, ký tự đặc biệt có thể thay đổi cú pháp thực thi.

Ví dụ:

```js
import { exec } from "node:child_process";

// KHÔNG AN TOÀN: tên tệp đến từ HTTP request.
exec(
  "metadata-reader --input " + req.body.filename,
  (error, stdout, stderr) => {
    // ...
  }
);
```

`metadata-reader` là **chương trình giả định**, dùng để minh họa cách tích hợp. API `exec` của Node.js chạy command string thông qua shell. Từ góc nhìn của shell, chuỗi do ứng dụng ghép không còn phân biệt chắc chắn đâu là phần cú pháp và đâu là dữ liệu.

Thay vì tiếp tục tìm cách quote chuỗi command, hướng thiết kế tốt hơn là **không để shell xử lý input** nếu công việc không thực sự cần shell.

## 2. Hai mô hình tạo tiến trình khác nhau

### Mô hình nguy hiểm: nối chuỗi rồi gửi cho shell

```mermaid
flowchart LR
    A["Request: tên file / tham số"] --> B["Nối thành shell command string"]
    B --> C["Shell parse quote, pipe, redirect, substitution"]
    C --> D["Thực thi một hay nhiều lệnh"]
    D --> E["Side effect trên hệ thống"]
```

Ví dụ Python:

```python
import subprocess

# KHÔNG AN TOÀN nếu upload_name do client gửi.
subprocess.run(
    "metadata-reader --input " + upload_name,
    shell=True,
    check=True,
)
```

Ở đây `upload_name` trở thành một phần **văn bản của ngôn ngữ shell**. Tùy shell, dấu phân cách, pipe, redirect, expansion hay command substitution có thể mang ý nghĩa điều khiển thay vì ký tự trong tên file.

### Mô hình ưu tiên: executable và argument vector riêng

```mermaid
flowchart LR
    A["Request"] --> V["Runtime validation + quyền"]
    V --> M["Đường dẫn file/option server quản lý"]
    T["Executable cố định"] --> P["Process API không qua shell"]
    M --> P
    P --> B["Chương trình nhận từng argv element"]
    B --> C["Kết quả giới hạn, kiểm tra side effect"]
```

```js
import { execFile } from "node:child_process";

execFile(
  "/opt/app/bin/metadata-reader",
  ["--input", storedFilePath],
  { shell: false },
  (error, stdout, stderr) => {
    // ...
  }
);
```

Những phần cần phân biệt:

- `/opt/app/bin/metadata-reader`: **executable**, do ứng dụng chọn.
- `["--input", storedFilePath]`: **mảng argument**; phần tử đầu là option cố định, phần tử sau là giá trị đường dẫn.
- `shell:false`: yêu cầu không dùng shell trung gian.
- `storedFilePath`: đường dẫn do storage service cấp **sau khi kiểm tra quyền**, không lấy raw `req.body.filename`.

Khi một giá trị nằm trong **một argv element** và không được bộ thông dịch shell xử lý lại, ký tự như `;`, `|`, `&`, `$`, dấu nháy hoặc khoảng trắng không tự tách thành lệnh shell mới.

**Nhưng:** chương trình đích có thể **tự parse các option** hoặc gọi shell bên trong. Vì vậy **không có shell trung gian ≠ an toàn trước mọi dạng injection**.

## 3. Tách executable nghĩa là gì ở cấp hệ điều hành?

Một tiến trình được tạo với nhiều yếu tố:

| Thành phần | Ý nghĩa | Điều ứng dụng phải kiểm soát |
|---|---|---|
| **Executable** | Chương trình thực sự sẽ chạy | Cố định hoặc chọn từ allowlist có đường dẫn tin cậy. |
| **argv** | Danh sách đối số chuyển cho chương trình | Cấu trúc option, vị trí và giá trị có hợp đồng rõ. |
| **Environment** | Biến môi trường mà process được nhận | Không cho client tự cấp `PATH`, loader variables hay secret. |
| **Working directory** | Thư mục làm việc `cwd` | Đặt theo chính sách; không để request chọn path tùy ý. |
| **stdin** | Luồng dữ liệu đầu vào | Giới hạn kích thước/định dạng; tránh đưa dữ liệu vào script interpreter. |
| **stdout/stderr** | Đầu ra/diagnostics | Có quota và xử lý lỗi, không trả thông tin nhạy cảm. |
| **Process identity** | Quyền filesystem/network/OS | Chạy với quyền tối thiểu, sandbox nếu cần. |
| **Time/resources** | CPU, RAM, thời gian, file descriptor | Timeout, concurrency cap, process group/resource limits. |

Trên POSIX/Unix, lời gọi hệ thống như `execve` truyền **executable và argv** mà không tự diễn giải ngôn ngữ shell. Trên Windows, `CreateProcess` và quy ước command-line parsing của chương trình đích khác mô hình POSIX; runtime cung cấp abstraction cho danh sách arguments nhưng **không nên mặc định mọi executable xử lý quotes/backslashes giống nhau**. Cần thử với đúng hệ điều hành và công cụ được triển khai.

### Bất biến cần đạt

> Khi client thay giá trị dữ liệu, **đường dẫn executable, số lượng/ý nghĩa option và phạm vi quyền cho phép phải giữ nguyên**, trừ những lựa chọn nghiệp vụ đã được server công bố và kiểm tra.

Một API tốt không yêu cầu người gửi biết cách viết command line. Client chỉ nói **“tạo thumbnail kích thước small cho asset X”**, còn server xác định cụ thể chương trình, argv, file input/output và quyền thực thi.

## 4. Node.js: `exec`, `execFile` và `spawn`

| API | Cách hoạt động thông thường | Đánh giá |
|---|---|---|
| `exec(command)` | Chạy một **chuỗi thông qua shell** | Tránh khi command chứa input không tin cậy. |
| `execFile(file, args)` | Chạy executable với mảng args; không qua shell theo mặc định | Thích hợp công việc ngắn, output có giới hạn. |
| `spawn(command, args)` | Chạy executable với mảng args; `shell:false` mặc định | Phù hợp xử lý stream/lifecycle. |
| `spawn(..., {shell:true})` | Dùng shell | Không phải phương án “sửa lỗi quote” cho input client. |
| `fork(modulePath, args)` | Chạy module Node con, có IPC | Không thay thế mô hình quyền/validation cho công việc tùy ý. |

### 4.1. Ví dụ TypeScript dùng `execFile`

Giả sử endpoint nhận một `assetId` dạng UUID và `mode` là enum. Storage service trả về đường dẫn file **chỉ sau khi xác thực user/tenant và quyền với asset**.

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { z } from "zod";

const execFileAsync = promisify(execFile);

const requestSchema = z.object({
  assetId: z.string().uuid(),
  mode: z.enum(["summary", "technical"]).default("summary"),
}).strict();

type Auth = { tenantId: string; userId: string };

// Service này bắt buộc tự kiểm tra quyền đối với asset.
declare function resolveAuthorizedAsset(
  assetId: string,
  auth: Auth
): Promise<{ storedPath: string; bytes: number }>;

async function getMetadata(rawBody: unknown, auth: Auth) {
  const input = requestSchema.parse(rawBody);
  const asset = await resolveAuthorizedAsset(input.assetId, auth);

  if (asset.bytes > 20 * 1024 * 1024) {
    throw new Error("File too large");
  }

  // metadata-reader và các flag là giao diện CLI minh họa.
  const { stdout } = await execFileAsync(
    "/opt/app/bin/metadata-reader",
    ["--mode", input.mode, "--input", asset.storedPath],
    {
      shell: false,
      cwd: "/srv/app/work",
      env: { PATH: "/usr/bin:/bin", LANG: "C.UTF-8" },
      timeout: 5000,
      maxBuffer: 256 * 1024,
      windowsHide: true,
    }
  );

  // Output của chương trình khác vẫn là dữ liệu chưa tin cậy.
  return stdout;
}
```

**Tại sao mẫu này tốt hơn việc nối chuỗi?**

1. Schema không có field `command`, `args`, `binary` hoặc `filename`. Client không được trực tiếp quyết định cú pháp của process.
2. `assetId` chỉ dùng để tra một asset thuộc quyền người gọi. Nếu `resolveAuthorizedAsset` trả raw path từ body thì ví dụ mất đi lớp bảo vệ path/ownership.
3. Executable được chọn sẵn; mảng argument được dựng trong code.
4. `mode` bị giới hạn thành hai lựa chọn hợp lệ; nếu CLI có option nhạy cảm phải tiếp tục chọn qua allowlist.
5. `timeout` và `maxBuffer` kiểm soát một phần tài nguyên. Còn cần kiểm soát process tree, concurrency và quyền OS.
6. `env` được chọn chủ động, hạn chế việc tiến trình con nhận secret không cần thiết.

**Lưu ý:** đây là code minh họa với một executable giả định, không phải tài liệu câu lệnh của công cụ thật. Trước khi dùng sản xuất, phải xác minh công cụ có hỗ trợ `--mode`, `--input`, không gọi shell từ bên trong và xử lý file theo chính sách.

### 4.2. `spawn` cho output dạng stream

```js
import { spawn } from "node:child_process";

const child = spawn(
  "/opt/app/bin/metadata-reader",
  ["--input", serverManagedPath],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

let seenBytes = 0;
const OUTPUT_LIMIT = 256 * 1024;

child.stdout.on("data", (chunk) => {
  seenBytes += chunk.length;
  if (seenBytes > OUTPUT_LIMIT) {
    child.kill();
    return;
  }
  // Gửi chunk vào stream có kiểm soát backpressure.
});

child.stderr.on("data", (chunk) => {
  // Cần giới hạn stderr tương tự.
});

child.on("error", (error) => {
  // Lỗi tạo process hoặc tương tác OS.
});

child.on("close", (code, signal) => {
  // Kiểm tra exit code/signal và cleanup.
});
```

Đây là ví dụ cơ chế stream/giới hạn output, **chưa phải hàm production hoàn chỉnh**. Cần timeout, quản lý backpressure, race khi kill, output không giới hạn trên stderr, kết quả double-callback và tiến trình con. Nếu output ngắn, `execFile` với `maxBuffer` sẽ dễ kiểm soát hơn.

## 5. Python: dùng `subprocess.run` với mảng arguments

### Mẫu không an toàn

```python
import subprocess

# KHÔNG AN TOÀN: nội dung tên file trở thành shell source.
subprocess.run(
    "metadata-reader --input " + request_filename,
    shell=True,
    check=True,
)
```

### Mẫu ưu tiên

```python
import os
import subprocess
from pathlib import Path

BIN = "/opt/app/bin/metadata-reader"
WORKDIR = Path("/srv/app/work")

def inspect_file(stored_path: Path, mode: str) -> str:
    if mode not in {"summary", "technical"}:
        raise ValueError("Unsupported mode")

    # stored_path phải do storage service kiểm tra quyền cung cấp.
    if not isinstance(stored_path, Path):
        raise TypeError("Expected server-managed Path")

    result = subprocess.run(
        [BIN, "--mode", mode, "--input", os.fspath(stored_path)],
        shell=False,
        cwd=WORKDIR,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
        timeout=5,
    )
    return result.stdout
```

Với `shell=False` và list args, shell không diễn giải lại ký tự đặc biệt trong từng argument. `check=True` làm raise khi chương trình trả exit code khác 0; `timeout` ngắt công việc quá thời gian.

**Giới hạn:** dùng `stdout=PIPE`/`stderr=PIPE` khiến output có thể được thu về bộ nhớ. Một process sinh đầu ra cực lớn vẫn có thể gây áp lực RAM trước timeout; công việc không tin cậy cần giới hạn luồng output, quota RAM hoặc một cơ chế ghi file có quota riêng.

### Không cần `shlex.quote` khi không chạy shell

```python
from shlex import quote

# KHÔNG CẦN: shell=False không yêu cầu thêm shell quotes.
subprocess.run(
    [BIN, "--input", quote(stored_filename)],
    shell=False,
)
```

`quote` tạo chuỗi dùng cho shell Unix. Khi không có shell, dấu nháy mà hàm thêm có thể trở thành **một phần dữ liệu argument** và làm sai filename. Không dùng `shlex.quote` như giải pháp chung cho Windows/PowerShell hoặc một interpreter khác.

## 6. Java: `ProcessBuilder` với từng argument riêng

```java
import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class MetadataJob {
    public static int run(String storedFilePath, String mode)
        throws IOException, InterruptedException {

        if (!List.of("summary", "technical").contains(mode)) {
            throw new IllegalArgumentException("Invalid mode");
        }

        // storedFilePath phải đến từ storage service đã kiểm tra quyền.
        ProcessBuilder pb = new ProcessBuilder(List.of(
            "/opt/app/bin/metadata-reader",
            "--mode", mode,
            "--input", storedFilePath
        ));

        pb.directory(new File("/srv/app/work"));

        Map<String, String> env = pb.environment();
        env.clear();
        env.put("PATH", "/usr/bin:/bin");
        env.put("LANG", "C.UTF-8");

        // Demo bỏ kết quả nếu không cần dùng tới.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = pb.start();
        if (!process.waitFor(5, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Process timed out");
        }
        return process.exitValue();
    }
}
```

`ProcessBuilder` nhận danh sách chứa executable và argument tách biệt. **Nhưng** đoạn sau vẫn nguy hiểm:

```java
// KHÔNG AN TOÀN: chạy chính trình thông dịch shell.
new ProcessBuilder(
    "sh", "-c", "metadata-reader --input " + userInput
).start();
```

Dù dùng `ProcessBuilder`, executable được chọn là `sh` và option `-c` yêu cầu shell phân tích một chuỗi có input. Trên Windows, gọi `cmd.exe` hay PowerShell với source command từ client cũng có vấn đề tương tự.

Ở code production, phải cân nhắc `ProcessBuilder`, version Java, process lifecycle, output buffering, thread safety của các cấu trúc liên quan và chính sách hủy tiến trình con.

## 7. Những gì Process API không tự ngăn được

Tách arguments **giảm trực tiếp nguy cơ shell injection**, nhưng nó không chuyển mọi giá trị chưa tin cậy thành vô hại. Một executable vẫn có ngôn ngữ **CLI option/argument** riêng.

### 7.1. Option injection

```python
# shell=False đúng, nhưng user_file có thể được công cụ
# hiểu thành option nếu nó bắt đầu bằng dấu '-'.
subprocess.run(
    ["/opt/app/bin/file-inspector", user_file],
    shell=False,
)
```

Nếu `user_file` bắt đầu bằng `-` hoặc `--`, chương trình đích **có thể** coi nó là flag, tùy quy tắc parse option. Đây là **option/argument injection**, khác với việc shell chạy thêm lệnh.

Phòng vệ:

- Không nhận raw filename/path; dùng asset ID rồi giải ra **server-generated path** sau khi kiểm tra quyền.
- Dùng cú pháp option có argument được công cụ xác nhận, ví dụ `--input <path>`.
- Nếu công cụ hỗ trợ **end-of-options marker** `--`, đặt marker này trước positional argument có thể bắt đầu bằng dấu gạch ngang.
- Không áp dụng `--` mù quáng; **không phải mọi CLI đều hỗ trợ**.
- Không cho client tự gửi `extraArgs` hoặc một mảng option tùy ý.

### 7.2. Shell được gọi bên trong wrapper

```sh
#!/bin/sh
# KHÔNG AN TOÀN: wrapper tự diễn giải argument thành source.
eval "metadata-reader --input $1"
```

Backend có thể gọi script này bằng `execFile` đúng cách, nhưng wrapper dùng `eval` khiến argument quay lại thành shell source. Cần audit toàn bộ chuỗi gọi: shell script, helper, thư viện tải plugin, option chạy code hoặc cấu hình.

### 7.3. Chương trình đích có option thực thi code

Một số công cụ có option nhận command, script, expression, plugin path hoặc hook. Dù truyền riêng dưới dạng argument, **ngữ nghĩa của option** vẫn có thể biến nội dung thành lệnh. Chỉ dùng các option cố định đã review; không xây CLI proxy cho phép người dùng gọi bất kỳ flag nào.

### 7.4. Không cho client chọn executable

```js
// KHÔNG AN TOÀN: client kiểm soát chương trình sẽ chạy.
spawn(req.body.executable, req.body.args, {
  shell: false
});
```

Không có shell trung gian vẫn không giúp ích nếu người gọi được chọn **bất kỳ executable**. Đó là quyền thực thi ngoài chính sách.

## 8. Mẫu chọn executable bằng allowlist

```ts
const EXECUTABLES = {
  metadata: "/opt/app/bin/metadata-reader",
  thumbnail: "/opt/app/bin/thumbnail-builder",
} as const;

type JobType = keyof typeof EXECUTABLES;

function selectExecutable(job: unknown): string {
  if (job !== "metadata" && job !== "thumbnail") {
    throw new Error("Unsupported job");
  }
  return EXECUTABLES[job];
}
```

Điều này chỉ cho phép hai executable do ứng dụng định nghĩa. Tuy nhiên, **path tuyệt đối không đủ nếu file binary hoặc thư mục cài đặt bị đối phương ghi đè**. Quy trình triển khai phải kiểm soát quyền file, nguồn artifact, dependency và PATH.

**Nguyên tắc:** cấu trúc thực thi thuộc phía server, client chỉ có thể yêu cầu những thao tác nghiệp vụ mà tài khoản đó được phép làm.


## 9. Đường dẫn file, biến môi trường và PATH vẫn là bề mặt tấn công

Nếu client gửi `inputPath = "../../private/finance.csv"` hoặc `outputPath = "/srv/app/config/settings.json"`, một công cụ chạy không qua shell **vẫn có thể đọc/ghi file ngoài quyền**. Đây là path traversal hoặc sai quyền filesystem, không được `shell:false` tự giải quyết.

Thiết kế an toàn hơn:

1. Client gửi **asset ID** thay vì raw path.
2. Backend xác minh quyền đối với asset.
3. Storage service trả về **server-managed path** trong thư mục có quyền phù hợp.
4. Backend cấp output path có tên do server sinh.
5. Process chạy dưới identity chỉ được đọc/ghi đúng vùng lưu trữ cần thiết.
6. Kết quả được xác minh trước khi công khai.

### Path normalization, symlink và TOCTOU

Chỉ tìm chuỗi `../` để chặn không đủ. Path có thể đi qua symlink, mount hoặc bị thay giữa lúc kiểm tra và lúc chương trình mở (**time-of-check/time-of-use**, TOCTOU). Nếu tool chỉ nhận đường dẫn chứ không nhận file descriptor, một lần gọi `realpath` trước khi chạy vẫn không tự chứng minh an toàn tuyệt đối.

Nên tránh để người dùng trực tiếp ghi/đổi file trong thư mục mà process đặc quyền đọc sau đó; dùng storage do server quản lý, thư mục riêng, quyền OS, sandbox và cơ chế mở file an toàn khi có thể.

### PATH hijacking

```python
# Có thể phụ thuộc vào PATH đang được dùng.
subprocess.run(["metadata-reader", "--input", stored_path])
```

Nếu thư mục người dùng có quyền ghi nằm trước trong `PATH`, tiến trình có thể tìm nhầm executable. Ưu tiên **đường dẫn tuyệt đối** tới binary đáng tin, không đặt upload directory vào `PATH` và bảo đảm file binary không bị người dùng khác ghi đè.

### Không cho client chọn environment

```js
// KHÔNG AN TOÀN: client tự cấp environment cho process.
spawn(TRUSTED_BINARY, safeArgs, {
  shell: false,
  env: req.body.env
});
```

Biến môi trường có thể ảnh hưởng nạp thư viện/plugin, tìm executable, đọc config hoặc đưa secret vào chương trình con. Tạo env tối thiểu và kiểm tra binary có cần những biến như `HOME`, `TMPDIR`, `LANG`, `PATH` hay không.

```js
spawn(TRUSTED_BINARY, safeArgs, {
  shell: false,
  env: { LANG: "C.UTF-8", PATH: "/usr/bin:/bin" },
  cwd: "/srv/app/work"
});
```

`cwd` nên là thư mục do server kiểm soát. Một số binary tự tìm config/module theo đường dẫn tương đối, nên việc chạy trong thư mục upload attacker-writable có thể dẫn tới hành vi ngoài ý muốn.

## 10. Windows, POSIX và interpreter lồng nhau

Trên Windows, những file `.bat`/`.cmd` thường cần một command processor. `execFile` của Node.js không thể xem batch file tương đương một native executable chạy trực tiếp. Không nên tự khắc phục bằng:

```js
// KHÔNG AN TOÀN: quay lại shell command string.
exec("cmd /c " + req.body.command);
```

PowerShell với `-Command`, `cmd /c` hay POSIX `sh -c` đều có thể **diễn giải source command**. Dù API gọi process nhận mảng argv, nếu executable thực tế là trình thông dịch shell và đối số chứa raw input thì nguy cơ còn nguyên:

```python
# shell=False ở Python, nhưng executable là sh.
subprocess.run(
    ["/bin/sh", "-c", "metadata-reader --input " + raw_name],
    shell=False,
)
```

Cần gọi trực tiếp native executable hoặc dùng một API/thư viện không cần shell. Nếu bắt buộc dùng script, source phải cố định, có contract riêng cho data input, không dùng `eval` hay ghép input thành command source.

Trên Windows, việc dựng argv từ command-line representation có thể phụ thuộc cách từng chương trình parse quote, backslash, percent sign và Unicode. Vì vậy **phải kiểm thử trên hệ điều hành và đúng phiên bản executable được triển khai**; không suy luận từ kết quả chạy trên Linux.

## 11. Defense in depth khi chạy tiến trình ngoài

Process API là ranh giới kỹ thuật quan trọng nhưng không phải hàng rào cuối cùng. Các lớp bảo vệ cần kết hợp:

| Kiểm soát | Mục đích |
|---|---|
| Executable cố định/allowlist | Không cho client chọn chương trình thực thi. |
| Structured arguments | Không cho raw input trở thành cú pháp shell hoặc option ngoài chính sách. |
| Runtime validation | Hạn chế kiểu, độ dài, enum, file ID, kích thước. |
| Authorization | Chỉ xử lý file/tài nguyên mà người gọi có quyền. |
| Quyền OS tối thiểu | Giảm tác động nếu công cụ ngoài bị khai thác. |
| Network/filesystem sandbox | Giới hạn truy cập file hoặc network không cần thiết. |
| Timeout | Không để job treo vô hạn. |
| stdout/stderr cap | Tránh output cực lớn làm cạn bộ nhớ. |
| Concurrency/CPU/RAM quota | Chống việc hàng loạt request tạo quá nhiều process. |
| Process tree cleanup | Tránh để tiến trình con tiếp tục chạy sau khi tác vụ bị hủy. |
| Output validation | Không tin exit code 0 đồng nghĩa file/result hợp lệ. |

### Nguy cơ stdout/stderr

Đối với `subprocess.run(..., stdout=PIPE, stderr=PIPE)`, output có thể được giữ trong RAM. Đối với Node.js `execFile`, `maxBuffer` giới hạn lượng output được buffer. Khi dùng `spawn` để stream, phải tự quản lý **backpressure** và giới hạn cả hai stream.

Timeout chưa đủ để chống DoS: process có thể tiêu tốn nhiều CPU/RAM trước khi bị hủy hoặc sinh tiến trình cháu không tự dừng. Dùng queue, quota và giới hạn tài nguyên OS/container khi công việc có rủi ro.

### Quyền tối thiểu và bí mật

Không chạy tool với root/Administrator nếu không cần. Chỉ cấp quyền đọc/ghi directory và truy cập mạng cần thiết. Không truyền token, database password hoặc khóa ký từ process cha vào env của tool khi không có nhu cầu.

Một container không phải sandbox tuyệt đối khi có mount host, secret, network hoặc quyền hệ thống rộng. Cần xem xét cấu hình runtime thật.

### Output cũng là dữ liệu ngoài

Nếu stdout được đưa vào HTML, xử lý như text và encode đúng context. Nếu metadata được đưa vào SQL, dùng parameterized query. Nếu kết quả của công cụ được đưa vào prompt cho AI, giữ ranh giới dữ liệu/chỉ thị; nội dung output không tự cấp quyền cho công cụ tiếp theo.

**Một chương trình kết thúc thành công không có nghĩa toàn bộ side effect hoặc output đã được kiểm chứng.**


## 12. Tình huống: dịch vụ tạo thumbnail

Code ban đầu ghép dữ liệu thành chuỗi shell:

```js
exec(
  "thumb-tool --input " + req.body.input +
  " --output " + req.body.output +
  " --size " + req.body.size
);
```

`thumb-tool` là công cụ giả định. Dữ liệu client điều khiển cả path, option và nội dung command. Hợp đồng an toàn hơn chỉ nhận:

```json
{
  "assetId": "e1b6172c-6cab-4d38-9a76-0dd16f45aa10",
  "preset": "small"
}
```

Backend phải xác thực quyền trên asset, tạo đường dẫn đầu ra do server quản lý và ánh xạ `preset` sang lựa chọn cố định:

```ts
const SIZE = { small: "128", medium: "512" } as const;

if (req.body.preset !== "small" && req.body.preset !== "medium") {
  throw new Error("Unsupported preset");
}

// Hai hàm storage sau phải kiểm tra quyền và file path.
const input = await storage.resolveAuthorizedAsset(
  req.body.assetId, auth
);
const output = await storage.allocateOutputPath(auth.tenantId);

const args = [
  "--input", input.path,
  "--output", output.path,
  "--size", SIZE[req.body.preset],
];

const result = await execFileAsync(
  "/opt/app/bin/thumb-tool",
  args,
  { shell: false, timeout: 10000, maxBuffer: 128 * 1024 }
);
```

Các option của công cụ giả định chỉ để minh họa; phải xác nhận CLI thật có hỗ trợ chúng và không tự gọi shell. Sau khi tiến trình hoàn tất, xác minh output đúng loại, đúng path, không bị ghi đè/symlink, gắn với tenant và dọn file tạm khi lỗi.

**Điểm đánh giá:** `shell:false` và argv tách biệt giảm rủi ro shell injection; còn storage, permission, option semantics, output và resource limits vẫn cần cơ chế riêng.


## 13. Ma trận kiểm thử Process API và OS command injection

| Ca kiểm thử | Input hoặc điều kiện | Kỳ vọng |
|---|---|---|
| Tác vụ hợp lệ | File và preset đúng quyền | Chạy đúng executable, argv và có output hợp lệ. |
| Shell metacharacters | Tên file chứa `;`, `|`, `&`, dấu nháy | Nếu tên được phép, vẫn chỉ là **một argument**, không tạo lệnh phụ. |
| Unicode/khoảng trắng | Tên file có space, dấu tiếng Việt | Không chia argument sai; encoding phù hợp OS/binary. |
| Option-like input | Tên file bắt đầu `-`/`--` | Không trở thành option trái phép. |
| Client chọn executable | `program` hoặc `command` ngoài schema | Bị từ chối, binary không đổi. |
| Client tự gửi args | Trường `extraArgs` ngoài hợp đồng | Không được chuyển vào argv. |
| Path traversal | Path có `../` hoặc absolute path ngoài storage | Không đọc/ghi file ngoài phạm vi. |
| Symlink/TOCTOU | File đổi mục tiêu sau validation | Quyền OS/storage ngăn vượt phạm vi. |
| PATH hijacking | PATH chứa thư mục writable | Chỉ chạy executable được kiểm soát. |
| Environment pollution | Loader variable hoặc `cwd` do client đặt | Không ảnh hưởng môi trường process. |
| Wrapper gọi shell | Script có `eval`, `sh -c` | Không diễn giải dữ liệu thành shell source. |
| Output lớn | Binary sinh nhiều stdout/stderr | Output cap và cleanup được kích hoạt. |
| Process treo | Tool không thoát | Timeout và dọn process tree theo chính sách. |
| Concurrency | Nhiều request đồng thời | Queue/quota giữ số process trong giới hạn. |
| Cross-tenant | User A biết file của B | Không chạy job trên file B. |
| Exit code lỗi | Tool trả mã khác 0 | Không báo thành công hoặc lộ raw stderr. |
| Windows/POSIX | Quote, backslash, percent, Unicode | Test đúng binary trên OS triển khai. |
| Output downstream | stdout có markup hoặc token | Encode/bind và tránh rò secret theo sink mới. |

### Kiểm thử cấu trúc argv

Một cách hữu ích là tách hàm tạo command specification ra khỏi hàm thực thi. Unit test kiểm tra executable path, option list và số lượng đối số không thay đổi theo input. Ví dụ:

```ts
type Job = { inputPath: string; outputPath: string };

function buildCommand(job: Job) {
  return {
    executable: "/opt/app/bin/thumb-tool",
    args: ["--input", job.inputPath, "--output", job.outputPath],
  };
}

const spec = buildCommand({
  inputPath: "/srv/uploads/generated-id.bin",
  outputPath: "/srv/results/generated-id.png",
});

if (spec.executable !== "/opt/app/bin/thumb-tool") {
  throw new Error("Unexpected executable");
}
if (spec.args.length !== 4 || spec.args[0] !== "--input") {
  throw new Error("Unexpected argument structure");
}
```

Unit test này chưa chứng minh binary thật xử lý option an toàn. Integration test cần một executable kiểm soát được để ghi lại từng argv, sau đó chạy với binary thật trong môi trường cô lập.

Kiểm tra **filesystem side effects, quyền, network, thời gian, output và process còn sống**, không chỉ HTTP status. Các ca thử nên sử dụng dữ liệu và credential giả; không chạy thử command injection trên hệ thống production.


## 14. Các hiểu lầm phổ biến

### “Dùng `shell:false` nghĩa là client được gửi mọi argv”

```js
// Vẫn quá rộng: client tự quyết định option của binary.
spawn("/opt/app/bin/tool", req.body.args, { shell: false });
```

Không có shell trung gian nhưng chương trình đích vẫn diễn giải các option. Một flag có thể dùng để đọc config, ghi file, nạp plugin hoặc chạy script. Cần nhận **ý định nghiệp vụ** rồi dựng argv do server kiểm soát.

### “Chỉ cần escape/quote input”

Quoting cho một shell nhất định có thể khó và dễ sai khi có nhiều lớp thông dịch. `shlex.quote` phục vụ shell kiểu Unix, không phải cách escape chung cho PowerShell, cmd.exe hoặc mọi công cụ. Khi có thể, **đừng ghép command string**.

### “Dùng ProcessBuilder là tự động hết injection”

Nếu executable được chọn là `sh` với `-c`, hoặc wrapper gọi `eval` bên trong, dữ liệu vẫn có thể được diễn giải như mã lệnh. Phải đánh giá đường đi thực sự tới interpreter.

### “Đường dẫn tuyệt đối luôn đáng tin”

Một path cố định không giúp ích nếu binary hoặc thư mục cài đặt writable bởi đối phương. Cần quyền file, quản lý artifact và dependency đáng tin.

### “Dùng container hoặc timeout là hoàn toàn an toàn”

Container có thể vẫn truy cập network, mount host hoặc secret; timeout không giới hạn mọi tài nguyên và tiến trình con. Sandbox, quota, concurrency và process cleanup phải được cấu hình thực.

### “Kết quả từ database là command đáng tin”

Một cấu hình job lưu từ trước vẫn có thể do người dùng điều khiển. Nếu worker đọc `storedJob.command` rồi thực thi, có nguy cơ **second-order command injection**. Phải validate lại và ánh xạ sang job type/argv cố định khi chạy.

### “Exit code 0 nghĩa là output an toàn”

Tool vẫn có thể tạo file sai đường dẫn, trả metadata không hợp lệ hoặc lộ secret trong stdout/stderr. Cần validate side effects và bảo vệ output theo sink mới.

## 15. Bài tập phân tích

**Tình huống A – Java dùng ProcessBuilder nhưng gọi shell:**

```java
new ProcessBuilder(
    "sh", "-c",
    "metadata-reader --input " + rawName
).start();
```

Câu hỏi: Ranh giới nào vẫn sai? **Đáp án:** `sh -c` diễn giải chuỗi có `rawName` như ngôn ngữ shell. Phải gọi executable thật với mảng args tách biệt, giới hạn option và path.

**Tình huống B – Node.js dùng `spawn` nhưng nhận args tùy ý:**

```js
spawn("/opt/app/bin/tool", req.body.args, { shell: false });
```

Câu hỏi: Vì sao không nên mở API này cho client? **Đáp án:** người gửi điều khiển ngôn ngữ CLI của binary, có thể chọn option nguy hiểm. Hãy chuyển request thành schema nghiệp vụ với enum và file ID, server chọn argv cố định.

**Tình huống C – Python đã tách argv nhưng nhận raw path:**

```python
subprocess.run(
    ["/opt/app/bin/tool", "--input", req.body.path],
    shell=False,
)
```

Câu hỏi: Còn rủi ro nào? **Đáp án:** sai quyền đọc file, path traversal, symlink/TOCTOU; cần asset ID, storage đã phân quyền và quyền OS tối thiểu.

**Tình huống D – Wrapper shell dùng `eval`:** dù `execFile` đã tách argument, script đích dùng `eval` sẽ đưa dữ liệu quay lại cú pháp thực thi. **Đáp án:** bỏ eval/reparse và audit toàn bộ chuỗi thực thi, không chỉ dòng tạo process ở backend.


## 16. Checklist code review

- [ ] Đã biết tất cả vị trí gọi process và executable thực sự được chạy.
- [ ] Ưu tiên thư viện/API trong ứng dụng khi không cần binary ngoài.
- [ ] Không nối raw input vào `exec(command)`, `shell=True`, `sh -c`, `cmd /c` hoặc source lệnh PowerShell.
- [ ] Dùng Process API nhận **executable và argv tách biệt**, giữ `shell:false` khi phù hợp.
- [ ] Executable là absolute path hoặc lựa chọn từ allowlist, được bảo vệ bằng quyền file.
- [ ] Client không được chọn `program`, `args`, `cwd`, `env` hoặc source script tùy ý.
- [ ] Option/flag do code quản lý; input dạng `-`/`--` không trở thành option trái phép.
- [ ] Đã review executable và wrapper có `eval`, nested shell, plugin/script/config loading hay không.
- [ ] Input file đến từ storage có quyền rõ ràng, không dùng raw path từ request.
- [ ] Output path do server sinh, giới hạn thư mục, quyền ghi, symlink và ghi đè.
- [ ] PATH, biến môi trường và cwd được kiểm soát; không đưa secret thừa vào process.
- [ ] Chạy dưới identity quyền tối thiểu; hạn chế network/filesystem khi cần.
- [ ] Có timeout, input/output cap, concurrency/quota và cách xử lý process tree.
- [ ] Có xử lý exit code, stderr, cleanup và validation của output file/side effect.
- [ ] Đã test quote, backslash, space, Unicode và option parsing với binary/OS thật.
- [ ] Đã test dữ liệu thuộc tenant khác, path ngoài quyền và tiến trình treo/ghi output lớn.
- [ ] Output đưa vào HTML, SQL, LDAP, template hoặc AI được bảo vệ **theo ngữ cảnh đích**.

## Ghi nhớ

**Process API tách executable là biện pháp nền tảng để giảm OS command injection khi dữ liệu có nguy cơ bị shell diễn giải.** Hãy gọi executable do server kiểm soát bằng **mảng arguments riêng**, không ghép một command string từ input. Nhưng `shell:false` **không loại bỏ** option injection, path traversal, PATH/environment hijacking, wrapper gọi shell, sai quyền và DoS. Thiết kế API để client chỉ gửi **ý định nghiệp vụ đã được validate**, còn server quyết định chương trình, flag, file, identity và giới hạn tài nguyên. Kiểm chứng cả kết quả lẫn side effect trước khi dùng chúng ở ngữ cảnh khác.
