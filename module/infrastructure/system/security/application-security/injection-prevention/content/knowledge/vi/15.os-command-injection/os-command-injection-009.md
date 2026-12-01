# Timeout process: giới hạn thời gian thực thi để giảm tác động của OS command injection

## 1. Timeout process là gì và giải quyết vấn đề nào?

**Process timeout** là giới hạn thời gian một chương trình cho phép một tiến trình con (*child process*) thực thi hoặc chờ hoàn thành. Nếu tiến trình vượt giới hạn, ứng dụng phải xử lý trạng thái quá hạn: yêu cầu dừng, thu hồi tài nguyên, trả lỗi có kiểm soát và ghi nhận sự kiện phục vụ quan sát.

Trong mô-đun **Injection Prevention**, OS command injection xảy ra khi dữ liệu không tin cậy bị diễn giải như **cú pháp lệnh hệ điều hành, shell hoặc tham số có ý nghĩa thực thi**. Ví dụ, một backend gọi chương trình chuyển đổi ảnh, quét tài liệu hay xử lý file bằng cách dựng shell command từ đầu vào HTTP có thể trao cho dữ liệu người dùng quyền điều khiển chương trình thực thi.

**Timeout không ngăn được command injection**. Nếu một lệnh không mong muốn được khởi chạy, hậu quả có thể xảy ra trước khi hết thời gian. Timeout chỉ là **lớp phòng vệ chiều sâu**, đặc biệt giúp giới hạn một phần thời gian tiến trình chiếm CPU, bộ nhớ, file descriptor, kết nối mạng và slot xử lý của dịch vụ.

Bài học thuộc chương **OS command injection**, tập trung vào câu hỏi: **làm thế nào đặt timeout cho process một cách đúng đắn, kiểm soát hủy tiến trình và giới hạn tài nguyên mà không nhầm chúng với biện pháp ngăn injection?**

Sau bài học, người đọc có thể:

- Phân biệt **thời gian chạy lệnh**, **deadline toàn request**, **thời gian chờ I/O** và **thời gian thu dọn**.
- Dùng timeout của API tiến trình trong Node.js, Python, Java và Go.
- Nhận biết việc hủy **process trực tiếp** không nhất thiết chấm dứt **toàn bộ cây tiến trình**.
- Kết hợp timeout với argument vector, allowlist, quyền tối thiểu, output limit, concurrency limit và sandbox.
- Thiết kế kiểm thử cho lệnh chạy nhanh, chạy quá hạn, sinh process con, chặn I/O và hủy từ phía client.

## 2. Ranh giới tin cậy của lời gọi tiến trình

Hãy xét API xử lý tệp trên Linux, nơi backend dùng một chương trình dòng lệnh đã được cài đặt để tính checksum:

```text
HTTP request:  GET /api/documents/terms/checksum
                  |
                  v
          Validate document ID
                  |
                  v
      Mapping sang file path cố định
                  |
                  v
     execFile("/usr/bin/sha256sum",
              ["--", fixedFilePath])
                  |
                  v
          Child process + timeout
                  |
                  v
       Kiểm tra exit code / output
```

Hợp đồng này không trao cho client quyền chọn executable hay lắp chuỗi shell. Nó chỉ nhận một **mã tài liệu đã được cho phép**; backend chọn chương trình và đường dẫn. Timeout được áp dụng **sau các biện pháp ngăn injection**, nhằm xử lý những trường hợp lệnh hợp lệ vẫn chạy quá lâu.

So sánh:

| Thành phần | Thiết kế dễ bị lạm dụng | Thiết kế an toàn hơn |
| --- | --- | --- |
| Executable | Tên chương trình lấy trực tiếp từ request | Đường dẫn tuyệt đối do server cố định/allowlist |
| Shell | Ghép chuỗi và gọi `sh -c`, `cmd /c` | API không dùng shell, truyền executable + argv riêng |
| Argument | Ghép mọi dữ liệu thành một lệnh | Các argument riêng, validate option/path/định dạng |
| Timeout | Không giới hạn, hoặc chỉ timeout HTTP | Timeout trực tiếp trên child, có kế hoạch hủy và dọn |
| Output | Đọc toàn bộ stdout/stderr không giới hạn | Giới hạn số byte, streaming hoặc chuyển vào sink có quota |
| Quyền | Dịch vụ chạy quyền cao, filesystem rộng | User riêng, filesystem/network/CPU/memory hạn chế |
| Song song | Không giới hạn số process | Hàng đợi và giới hạn concurrency/rate |
| Kết quả | Tin mọi output và exit status | Kiểm tra mã thoát, định dạng, kích thước và quyền dữ liệu |

### 2.1. Timeout không phải kỹ thuật escape

Bốn cơ chế sau giải quyết các vấn đề khác nhau:

1. **Không dùng shell** giúp dữ liệu không bị shell parser diễn giải thành toán tử điều khiển.
2. **Tách argument vector** bảo đảm mỗi tham số được chuyển đến executable dưới dạng một phần tử riêng; vẫn cần xử lý option/argument injection của chương trình đích.
3. **Timeout và cancellation** giảm thời gian một lời gọi có thể chiếm tài nguyên, nhưng không cấm lệnh độc hại bắt đầu thực hiện.
4. **Quyền tối thiểu/sandbox** hạn chế những hành động process có thể thực hiện, kể cả khi lệnh hoặc chương trình có lỗi.

Tương tự, prepared statements bảo vệ cú pháp SQL, còn timeout truy vấn SQL là lớp bảo vệ khả dụng. Không thể thay thế prepared statements bằng SQL timeout; với shell/OS command cũng vậy.

## 3. Các khái niệm thời gian cần phân biệt

| Khái niệm | Ví dụ | Điều cần hiểu đúng |
| --- | --- | --- |
| **Execution timeout** | Child chỉ được chạy tối đa 2 giây | Phải có hành động chấm dứt process, không chỉ báo lỗi cho client |
| **Wait timeout** | `waitFor(2, SECONDS)` | Có thể chỉ trả `false` khi quá hạn; **không tự kill** |
| **Deadline** | Request phải hoàn tất trước thời điểm xác định | Có thể bao gồm queue, validation, process, hậu xử lý và cleanup |
| **Idle/I/O timeout** | Không nhận output trong 5 giây thì dừng | Khác total execution timeout; process có thể phát output đều mà không kết thúc |
| **Grace period** | Cho 200 ms để thoát sau tín hiệu dừng | Không nên chờ vô hạn; có thể phải force kill |
| **Cleanup timeout** | Chờ một khoảng ngắn để reap process/xóa file tạm | Thời gian cleanup cần được tính trong ngân sách tổng |
| **Output limit** | Stdout/stderr tối đa 16 KiB | Là giới hạn dung lượng, **không phải giới hạn thời gian** |
| **Concurrency limit** | Tối đa 4 tác vụ cùng lúc | Timeout đơn lẻ không đủ chống DoS do nhiều request song song |

Một kế hoạch minh họa cho một API có deadline 3 giây có thể dành 0,3 giây cho parse/queue, 1,8 giây cho chương trình đích, 0,4 giây cho dọn dẹp và phần còn lại cho serialization/overhead. Đây chỉ là ví dụ phân chia; ngân sách thật phụ thuộc SLA, kích thước input, tầng proxy và mức tin cậy của chương trình.

**Không chỉ đặt HTTP timeout.** Nếu reverse proxy ngừng chờ ở giây thứ ba nhưng backend vẫn để child chạy thêm vài phút, client đã thấy lỗi còn server tiếp tục chịu tải. Cancellation phải được truyền đến **đúng tài nguyên đang hoạt động**.

## 4. Cơ chế timeout và vòng đời process

```mermaid
flowchart TD
    A["Nhận request + xác thực"] --> B["Validate input, allowlist program"]
    B --> C["Áp dụng quota / lấy slot concurrency"]
    C --> D["Spawn với argv tách riêng"]
    D --> E{"Hoàn thành trước deadline?"}
    E -->|"Có"| F["Chờ exit, kiểm tra output / exit code"]
    E -->|"Không"| G["Yêu cầu dừng / kill theo policy"]
    G --> H["Reap process, cleanup file/socket/slot"]
    F --> H
    H --> I["Kết quả hoặc lỗi có kiểm soát"]
```

Một trình quản lý tiến trình cần xét các trường hợp sau:

- **Process kết thúc bình thường:** kiểm tra exit code, size và nội dung output, đóng file descriptor, giải phóng slot.
- **Process trả lỗi nhanh:** không nhầm lỗi nghiệp vụ với timeout. Phản hồi không chứa nguyên command line, token, đường dẫn nhạy cảm hoặc stderr.
- **Process quá hạn:** ra tín hiệu dừng, chờ có giới hạn, nếu cần thì force kill theo hệ điều hành; xác nhận process đã được reap và tài nguyên được dọn.
- **Client hủy request:** policy phải xác định tác vụ có nên bị hủy hay chuyển thành background job được quản lý. Không mặc nhiên bỏ mặc child.
- **Ứng dụng bị restart/crash:** process có thể tiếp tục chạy hoặc để lại file tạm. Cần OS-level supervision, service manager, job object hoặc cgroup phù hợp cho tác vụ có rủi ro cao.
- **Child tự sinh descendant:** kill process cha **không nhất thiết kill con/cháu**; yêu cầu quản lý process group/tree/container có ranh giới rõ ràng.

### 4.1. SIGTERM, SIGKILL và khác biệt nền tảng

Trên hệ điều hành Unix, `SIGTERM` thường là yêu cầu kết thúc để chương trình có cơ hội dọn dẹp. Process có thể bắt/hoãn/bỏ qua tín hiệu này. `SIGKILL` chấm dứt process đích theo cơ chế kernel và không cho nó tự xử lý cleanup, nhưng vẫn không tự động bảo đảm các descendant đã bị hủy.

Trên Windows, tín hiệu và process group không có cùng ngữ nghĩa Unix. Cần dùng cơ chế phù hợp như **Windows Job Objects**, process supervision hoặc container/runtime có hỗ trợ kill tree; không sao chép nguyên `killpg` sang Windows.

Ngay cả trên Unix, descendant có thể tự tạo session mới, tách process group hoặc giữ resource sau khi cha thoát. Muốn cô lập đáng tin cậy hơn, dùng supervisor/cgroup/container quota và thiết kế chương trình đích không tự spawn tác vụ không được kiểm soát.

## 5. Node.js: đặt timeout với `execFile`

Trong Node.js, `child_process.execFile()` chạy executable trực tiếp thay vì mặc định thông qua shell. API này hỗ trợ các tùy chọn như `timeout`, `killSignal` và `maxBuffer`.

Giả sử backend cung cấp API tính checksum cho hai tệp do ứng dụng quản lý. User chỉ được chọn ID đã có trong registry. Môi trường minh họa: **Linux có `/usr/bin/sha256sum`**; đây không phải ví dụ chạy nguyên vẹn trên mọi hệ điều hành.

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { z } from "zod";

const execFileAsync = promisify(execFile);

const documentIdSchema = z.enum(["terms", "policy"]);

const FILE_BY_ID = {
  terms: "/srv/app/docs/terms.txt",
  policy: "/srv/app/docs/policy.txt",
} as const;

export async function checksumDocument(rawId: unknown): Promise<string> {
  const docId = documentIdSchema.parse(rawId);
  const fixedPath = FILE_BY_ID[docId];

  try {
    const { stdout } = await execFileAsync(
      "/usr/bin/sha256sum",
      ["--", fixedPath],
      {
        shell: false,
        cwd: "/srv/app",
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
        timeout: 2_000,             // milliseconds
        killSignal: "SIGKILL",      // Linux/Unix: kill trực tiếp child
        maxBuffer: 16 * 1024,       // giới hạn từng luồng được buffer
        windowsHide: true,
      },
    );

    const match = /^([a-f0-9]{64})\s/.exec(stdout);
    if (!match) throw new Error("UNEXPECTED_PROCESS_OUTPUT");
    return match[1];
  } catch {
    // Lớp HTTP quyết định mapping lỗi; không lộ stderr/command.
    throw new Error("PROCESS_OPERATION_FAILED");
  }
}
```

### Phân tích ví dụ

1. `documentIdSchema` chỉ chấp nhận hai mã nghiệp vụ; client không tự gửi executable, shell fragment hay đường dẫn thực.
2. `FILE_BY_ID` là registry do server quản lý; file path không đi trực tiếp từ request vào chương trình.
3. `execFileAsync` nhận mảng argument `["--", fixedPath]`. Dấu `--` theo quy ước của `sha256sum` (GNU coreutils) kết thúc việc xử lý option, tránh tên file bị hiểu là cờ nếu có tiền tố `-`.
4. `shell: false` tránh lớp phân tích cú pháp của shell. Không chuyển mẫu này sang `exec("sha256sum " + userInput)`.
5. `timeout: 2_000` đặt hạn theo **mili giây**. Nếu quá hạn, Node sẽ gửi tín hiệu được chọn đến **child trực tiếp**.
6. `killSignal: "SIGKILL"` ở ví dụ Linux nhằm chấm dứt child trực tiếp mà không phải chờ một ứng dụng có thể bỏ qua `SIGTERM`. Đổi lại, process không được tự cleanup; nếu chương trình có side effect hoặc descendant, phải có cơ chế quản lý và cleanup riêng.
7. `maxBuffer` hạn chế lượng dữ liệu do `execFile` buffer. Với lệnh tạo output lớn hoặc stream vô hạn, cần `spawn` và chiến lược kiểm soát byte/backpressure; không chỉ tăng `maxBuffer`.
8. Kiểm tra dạng output, không trả toàn bộ stdout/stderr trực tiếp cho caller.

**Giới hạn quan trọng:** timeout của `execFile` không chứng minh mọi **grandchild** đã bị kill. Nó cũng không cam kết một deadline end-to-end nếu chương trình hoặc runtime còn phải chờ I/O, process cleanup hay các phần khác của request. Với job phức tạp, cần process supervisor và cơ chế hủy mạnh hơn.

### 5.1. Xử lý lỗi và xác định nguyên nhân

Lệnh có thể lỗi vì executable không tồn tại, quyền file, mã thoát khác 0, output vượt `maxBuffer`, timeout hoặc application shutdown. Không nên biến tất cả sự cố thành cùng một metric “timed out”. Trong backend, log an toàn những thông tin như `operationName`, `requestId`, thời gian chạy, `exitCode`/`signal`, loại lỗi và lượng output đã đọc. Không ghi dữ liệu nhạy cảm, command line hoặc toàn bộ stderr.

Ở lớp HTTP, chọn mã phản hồi theo hợp đồng: lỗi kiểm tra input thường là `400`/`422`, sự cố hạ tầng tạm thời có thể là `503`, còn `504` mang ngữ nghĩa gateway/proxy và không nên áp dụng máy móc cho mọi subprocess timeout. Tác vụ cần kéo dài có thể dùng mô hình job async thay vì giữ request HTTP mở.

## 6. Python: `subprocess.run(timeout=...)`

Python `subprocess.run` hỗ trợ `timeout` và mặc định **không sử dụng shell** khi được gọi bằng danh sách tham số. Ví dụ cùng bài toán checksum:

```python
import subprocess

FILE_BY_ID = {
    "terms": "/srv/app/docs/terms.txt",
    "policy": "/srv/app/docs/policy.txt",
}

def checksum_document(doc_id: str) -> str:
    if doc_id not in FILE_BY_ID:
        raise ValueError("Invalid document ID")

    result = subprocess.run(
        ["/usr/bin/sha256sum", "--", FILE_BY_ID[doc_id]],
        shell=False,
        cwd="/srv/app",
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=2.0,         # seconds, không phải milliseconds
        check=True,
    )
    return result.stdout.split(maxsplit=1)[0]
```

### Cách hiểu `timeout` trong Python

- `timeout=2.0` được tính theo **giây**. Dễ nhầm với Node.js dùng mili giây.
- Nếu hết thời gian chờ, `subprocess.run` phát sinh `subprocess.TimeoutExpired`. Với cách triển khai `run` thông thường, Python sẽ kill **child trực tiếp** và đợi process đó kết thúc trước khi trả exception; các descendant tự tách ra không mặc nhiên bị kill.
- `check=True` gây `CalledProcessError` nếu lệnh kết thúc với exit code khác 0; đó không phải một timeout.
- `capture_output=True` giữ output trong bộ nhớ. Trong ví dụ checksum, output được kỳ vọng nhỏ và cố định. Với chương trình có output không đáng tin cậy hoặc không có chặn kích thước, **không dùng capture_output không giới hạn**; chuyển sang xử lý stream/quota phù hợp.
- Thời gian khởi tạo process ở một số nền tảng và cleanup có thể khiến tổng thời gian hàm lớn hơn đúng `timeout`. Nếu hệ thống cần deadline nghiêm ngặt, cần giám sát toàn bộ request và tài nguyên ở ngoài API con.

**Không chọn `shell=True` chỉ để dùng timeout.** `shell=True` thêm một shell parser và làm tăng nguy cơ injection nếu command chứa dữ liệu chưa tin cậy.

## 7. Hủy process tree: timeout của child chưa đủ

Giả sử một công cụ chuyển đổi tài liệu không tự xử lý mọi thứ mà còn gọi thêm các subprocess hỗ trợ. Process gốc có thể kết thúc, nhưng các tiến trình con tiếp tục chạy hoặc giữ stdout/stderr pipe. Kết quả là API báo timeout mà CPU/bộ nhớ/FD vẫn bị sử dụng.

### 7.1. Trên Unix: tạo session riêng và kill process group

Ví dụ dưới đây minh họa quản lý **một nhóm tiến trình trên Unix/Linux**, dùng `sleep` làm chương trình thử nghiệm không có side effect. Nó **không phải** giải pháp bảo đảm kill mọi descendant đã tự tách session.

```python
import os
import signal
import subprocess

def demo_unix_process_group_timeout() -> int:
    proc = subprocess.Popen(
        ["/usr/bin/sleep", "10"],
        shell=False,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        return proc.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        try:
            # Session leader mới có process-group ID bằng proc.pid.
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            # Nhóm tiến trình có thể đã thoát trong lúc xử lý timeout.
            pass

        # Reap process gốc; cần timeout cleanup riêng trong production.
        proc.wait(timeout=2.0)
        raise TimeoutError("PROCESS_DEADLINE_EXCEEDED")
```

Các điểm cần hiểu:

- `start_new_session=True` cho child thành session leader, thông thường tạo process group mới có ID bằng PID của child trên POSIX.
- `os.killpg` gửi tín hiệu đến **những process còn thuộc group**, không chỉ child gốc.
- Child/descendant có thể thoát group hoặc tạo session riêng; `killpg` không xử lý chúng. Cũng cần xét race condition khi process/group thoát trước lúc gửi tín hiệu.
- Đoạn code tắt stdout/stderr vì ví dụ không cần output; cách này tránh rủi ro bị kẹt do pipe không được tiêu thụ. Với lệnh thật cần đọc output, phải có quản lý luồng và giới hạn byte.
- Với dịch vụ nhiều tenant hoặc chạy công cụ không hoàn toàn đáng tin, **cgroup v2/container/supervisor** hoặc OS mechanism tương ứng thường thích hợp hơn việc chỉ gửi signal theo PID.

### 7.2. Trên Windows và môi trường container

Windows có cơ chế **Job Objects** để gom process và áp chính sách quản lý/giới hạn. Một lời gọi kill PID hoặc `TerminateProcess` không có cùng ngữ nghĩa với kill process group trên POSIX. Với workload cần kiểm soát chặt, dùng thư viện/supervisor có hỗ trợ terminate tree và kiểm tra bằng integration test trên Windows.

Trong container/Kubernetes, deadline của API và hạn mức pod/container là những lớp khác nhau. Cần cấu hình CPU/memory/PID limits, termination grace period và việc thu dọn job khi pod bị dừng; không giả định `SIGTERM` từ container runtime sẽ giải quyết hoàn toàn những descendant hoặc file tạm trên shared volume.

### 7.3. Hủy vì client disconnect hoặc shutdown

Một request có thể hết hạn ở reverse proxy, bị người dùng hủy hoặc bị hủy do server shutdown. Nếu child được spawn trong request handler mà không liên kết lifecycle với cancellation, nó có thể tiếp tục chạy dù không ai nhận kết quả.

Thiết kế cần quyết định:

1. Nếu tác vụ **đồng bộ và không cần chạy tiếp**, truyền cancellation xuống process manager và thu hồi slot.
2. Nếu tác vụ **có giá trị chạy dài**, đưa vào job queue có ID, deadline, giới hạn retry và cleanup, thay vì gắn với thời gian sống của HTTP request.
3. Nếu tác vụ tạo output file hoặc thay đổi trạng thái, phải quản lý **kết quả dở dang**: ghi vào file tạm, xác minh hoàn thành rồi mới publish/rename theo chính sách an toàn.
4. Tránh retry mù quáng sau timeout nếu thao tác không idempotent; một process cũ có thể đã hoàn thành một phần side effect.

## 8. Java và Go: hai ví dụ khác về giới hạn thời gian

### 8.1. Java `ProcessBuilder` và `waitFor(timeout)`

Trong Java, `Process.waitFor(timeout, unit)` chỉ **chờ có giới hạn**; khi trả `false`, chương trình cần chủ động yêu cầu dừng và sau đó xử lý force kill nếu cần.

```java
import java.util.concurrent.TimeUnit;

public final class TimedProcessExample {
    public static int runFixedCommand() throws Exception {
        Process p = new ProcessBuilder(
            "/usr/bin/sleep", "10"
        )
            .redirectOutput(ProcessBuilder.Redirect.DISCARD)
            .redirectError(ProcessBuilder.Redirect.DISCARD)
            .start();

        // Không truyền stdin cho child; đóng pipe để child nhận EOF.
        p.getOutputStream().close();

        boolean finished = p.waitFor(1, TimeUnit.SECONDS);
        if (!finished) {
            p.destroy(); // Yêu cầu dừng process trực tiếp.
            if (!p.waitFor(200, TimeUnit.MILLISECONDS)) {
                p.destroyForcibly();
                if (!p.waitFor(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Child did not terminate after forced kill"
                    );
                }
            }
            throw new IllegalStateException("PROCESS_DEADLINE_EXCEEDED");
        }
        return p.exitValue();
    }
}
```

Ví dụ minh họa Java hỗ trợ `Redirect.DISCARD` (Java 9+). Nó không mô tả cách quản lý descendant bằng `ProcessHandle.descendants()` hay OS supervisor. Muốn quản lý nhiều process thực tế, việc liệt kê descendants chỉ là ảnh chụp tức thời và có thể xảy ra race; cần một cơ chế nhóm/isolation phù hợp nền tảng.

### 8.2. Go `exec.CommandContext`

Trong Go, `exec.CommandContext` liên kết tiến trình con với `context.Context`. Khi context bị hủy, cấu hình mặc định của API sẽ hủy child trực tiếp; cần giải pháp riêng khi muốn quản lý cả cây process.

```go
package main

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func ChecksumFixedFile() ([]byte, error) {
    ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        "/srv/app/docs/terms.txt",
    )
    output, err := cmd.Output()

    if errors.Is(ctx.Err(), context.DeadlineExceeded) {
        return nil, ctx.Err()
    }
    return output, err
}
```

`Output()` lưu stdout vào bộ nhớ; ở đây nó phù hợp **chỉ vì** chương trình checksum trên một file cố định tạo output nhỏ đã được dự kiến. Nếu chương trình có thể phát output lớn, cần giới hạn reader hoặc redirect output vào một sink có quota. Việc context hết hạn cũng không nhất thiết kill descendant; cần xử lý vòng đời process và pipe tùy workload.

## 9. Timeout phải đi cùng ngân sách tài nguyên

Một process có thể gây tác động lớn **trước khi timeout xảy ra**. Ví dụ, trong một giây nó có thể ghi hàng gigabyte output, mở nhiều file, tiêu thụ nhiều bộ nhớ hoặc tạo nhiều tiến trình khác. Vì vậy process timeout phải được kết hợp với các loại giới hạn độc lập:

| Loại giới hạn | Mục đích | Cách triển khai phù hợp |
| --- | --- | --- |
| Wall-clock timeout | Giới hạn thời gian chờ/kéo dài | API timeout/deadline và cancellation |
| CPU | Ngăn process chiếm CPU vượt ngân sách | OS cgroup/container quota hoặc cơ chế tương đương |
| Memory | Giới hạn RAM và tránh ảnh hưởng toàn host | Container/cgroup/job object; xử lý OOM |
| PID/process count | Tránh quá nhiều process descendants | PID limit/Job Object/cgroup pids |
| stdout/stderr | Tránh buffer hoặc log không giới hạn | Byte cap, streaming có backpressure, output quota |
| Input size | Tránh input quá lớn khiến lệnh chạy lâu | Body/file quota, định dạng và độ sâu hợp đồng |
| File descriptors | Tránh cạn tài nguyên I/O | OS resource limit, đóng handles đúng vòng đời |
| Network/file access | Giảm hành vi không mong muốn của công cụ | Sandbox, allowlist đường dẫn, network policy |
| Concurrency | Giảm lạm dụng bằng nhiều request song song | Semaphore, rate limit, queue với max size |
| Retry | Tránh nhân đôi tác động của lỗi timeout | Backoff, retry budget, idempotency policy |
| Temp storage | Tránh file dở dang và đầy ổ đĩa | Thư mục riêng, disk quota, cleanup sau lỗi |

**Giới hạn đồng thời đặc biệt quan trọng.** Nếu timeout mỗi request là 2 giây nhưng API có thể khởi chạy hàng nghìn child cùng lúc, dịch vụ vẫn có thể cạn CPU, RAM hoặc file descriptor. Cần giới hạn số job đang chạy và số job chờ, đồng thời có cơ chế reject sớm khi quá tải.

### Nên chọn timeout bao nhiêu?

Không có một con số đúng cho mọi lệnh. Cần đo thời gian thực thi của input hợp lệ trên phần cứng và môi trường tương ứng, xét độ lệch P95/P99, độ trễ khởi tạo, file kích thước tối đa và ngân sách SLA. Giới hạn phải đủ cho tác vụ hợp lệ nhưng đủ ngắn để giảm rủi ro.

Nếu loại workload có độ biến thiên lớn (quét antivirus, xử lý video, giải nén, chuyển đổi PDF), có thể phân loại theo kích thước/loại file đã kiểm tra và chọn ngân sách khác nhau, nhưng vẫn phải có **giới hạn tối đa được server quyết định**. Không nhận raw `timeout=999999` từ caller rồi trao quyền mở rộng thời gian tùy ý.

## 10. Thiết kế API và xử lý lỗi sau timeout

Một luồng production nên tách biệt trạng thái:

- **VALIDATION_ERROR:** input sai kiểu, sai định dạng, tên tài nguyên không được phép.
- **SPAWN_ERROR:** executable không tồn tại, thiếu quyền hoặc khởi tạo process thất bại.
- **NON_ZERO_EXIT:** chương trình đã hoàn thành nhưng exit code báo lỗi.
- **PROCESS_TIMEOUT:** vượt deadline đã định; đã gửi yêu cầu hủy và cần xác nhận cleanup.
- **OUTPUT_LIMIT_EXCEEDED:** stdout/stderr vượt quota cho phép.
- **CANCELLED:** caller hoặc hệ thống hủy tác vụ theo chính sách.
- **RESOURCE_LIMIT:** bị kernel/container ngăn do memory/CPU/PID/file quota.

Không suy luận rằng mọi lỗi có signal hoặc bị kill đều chắc chắn do timeout: process có thể bị terminate vì shutdown, vượt output cap hoặc giới hạn hệ thống. Hãy quan sát nguyên nhân từ context/request state và event thực tế.

Một phản hồi API điển hình có thể chỉ trả:

```json
{
  "error": "PROCESS_OPERATION_FAILED",
  "requestId": "req_8e12"
}
```

Phía server log có cấu trúc và đã lọc thông tin nhạy cảm, chẳng hạn `operation=checksum`, `elapsedMs=2008`, `outcome=timeout`, `signal=SIGKILL`, `requestId=req_8e12`. Không log shell string, secret trong môi trường, token, đường dẫn riêng tư hoặc nội dung file nếu không cần thiết.

Với công việc có side effect, nên ghi vào nơi staging/temporary và chỉ công bố đầu ra khi process đã hoàn thành, exit code hợp lệ, output được kiểm tra và quyền ghi vẫn đúng. Timeout không tự rollback thao tác đã thực hiện; cần thiết kế transaction/compensation/idempotency tùy nghiệp vụ.

## 11. Ma trận kiểm thử process timeout

Thực hiện trong môi trường test cô lập với lệnh mẫu an toàn và tài khoản quyền hạn chế. Mục tiêu là kiểm tra **vòng đời process, giới hạn tài nguyên và phạm vi quyền**, không chỉ đo HTTP status.

| Ca kiểm thử | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| Process chạy nhanh | Lệnh checksum file nhỏ | Kết thúc trước deadline, output được validate, slot được giải phóng. |
| Process chạy quá hạn | Lệnh test như `sleep 10` với timeout 1 giây | Bị hủy đúng policy, ghi nhận timeout, không tiếp tục giữ slot. |
| Exit code khác 0 | Executable cố định trả lỗi | Phân loại `NON_ZERO_EXIT`, không nhầm timeout. |
| Không tìm thấy executable | Đường dẫn cố định bị thiếu trong môi trường test | Phân loại `SPAWN_ERROR`, không loop retry vô hạn. |
| Input chứa shell metacharacters | `;`, `|`, `&`, dấu nháy trong dữ liệu | Không có shell parsing; input bị schema từ chối hoặc đi như một argument duy nhất. |
| Tên file có tiền tố `-` | Giá trị hợp lệ nhưng giống option | Dùng separator/argument validation phù hợp chương trình đích. |
| Client yêu cầu timeout cực lớn | `timeout=999999` trong request | Không tự đổi deadline server; schema từ chối hoặc bỏ qua trường. |
| Output vượt giới hạn | Chương trình test phát nhiều stdout/stderr | Output cap dừng/báo lỗi; không giữ toàn bộ output trong RAM. |
| Process giữ pipe không đóng | Descendant giữ stdout sau khi parent thoát | Supervisor/pipe deadline xử lý, không treo request vô hạn. |
| Process bỏ qua tín hiệu mềm | Chương trình test không tự kết thúc khi SIGTERM | Sau grace period có force kill/cleanup theo policy. |
| Process tree nhiều cấp | Child spawn helper test | Quản lý được group/job/container; không còn descendant trái kỳ vọng. |
| Descendant tự tách group | Subprocess tạo session mới ở môi trường test | Nhận diện giới hạn của `killpg`; supervisor/cgroup xử lý nếu yêu cầu. |
| Client disconnect | Người dùng hủy request khi job chạy | Hủy hoặc chuyển sang queue đúng thiết kế, không có orphan job. |
| Hủy khi shutdown | Backend nhận tín hiệu dừng | Cleanup được chạy trong ngân sách và không mất dấu job. |
| Nhiều request song song | Tạo số job vượt concurrency limit | Hệ thống giới hạn slot/queue và phản hồi khi quá tải. |
| File tạm sau timeout | Job đang ghi staging file thì quá hạn | Không publish kết quả dở dang; file được dọn hoặc đánh dấu cleanup. |
| Quá memory/CPU quota | Workload test chạm giới hạn hệ thống | Không làm mất ổn định toàn host; có phân loại lỗi tương ứng. |
| Windows/Linux khác nhau | Chạy test trên nền tảng production thực tế | Chứng minh kill/cleanup đúng semantics của nền tảng. |

### Tiêu chí assert quan trọng

```text
Given:
  một process hợp lệ chạy lâu hơn giới hạn cho phép
When:
  ứng dụng áp deadline và hủy job
Then:
  - API trả trạng thái có kiểm soát
  - process trực tiếp không tiếp tục chạy
  - descendant được quản lý theo isolation policy
  - stdout/stderr handles không bị giữ lại vô hạn
  - slot concurrency, temp files và resource handles được thu hồi
  - hệ thống không trả kết quả chưa hoàn chỉnh như kết quả thành công
```

Đối với test nhiều cấp process hoặc race trên OS, không chỉ dùng unit test mock `execFile`. Integration test phải chạy trên hệ điều hành/container tương ứng, với tài khoản giới hạn quyền, để kiểm tra process tree và cleanup. Nếu chương trình đích có khả năng bị kẹt, bộ test phải có timeout **cấp test runner** để tránh treo cả pipeline.

## 12. Sai lầm thường gặp

- **“Đã đặt timeout nên không còn command injection.”** Timeout giới hạn thời gian, không ngăn shell/cú pháp thực thi; lệnh không mong muốn vẫn có thể chạy ngay.
- **“Đặt timeout HTTP là đủ.”** Reverse proxy có thể ngừng chờ, nhưng child vẫn chạy nếu không truyền cancellation.
- **“`waitFor(timeout)` tự kill process.”** Trong Java, hàm chờ có thể chỉ trả về `false`; ứng dụng phải chủ động dừng.
- **“`subprocess.run(timeout=...)` xử lý toàn bộ cây process.”** Nó thường xử lý child trực tiếp, không mặc nhiên kill descendant.
- **“`SIGTERM` luôn khiến process thoát đúng hạn.”** Một process có thể bỏ qua tín hiệu hoặc mất thời gian dọn dẹp; cần policy force kill và grace period.
- **“`SIGKILL` luôn cleanup xong mọi thứ.”** SIGKILL không cho process chạy cleanup và không tự dọn side effect, file tạm hoặc descendant tách nhóm.
- **“`capture_output` không ảnh hưởng RAM.”** Thu output vô hạn có thể làm cạn bộ nhớ trước timeout.
- **“`spawn` tách argument nên không cần kiểm soát option.”** Chương trình đích vẫn có thể diễn giải argument như cờ, path, DSL hoặc script.
- **“Một timeout nhỏ là đủ chống DoS.”** Nhiều process song song có thể tiêu thụ tài nguyên lớn trong thời gian ngắn.
- **“Windows và Unix đều kill process tree giống nhau.”** Cơ chế group, signal và Job Objects khác biệt.
- **“Retry sau timeout luôn an toàn.”** Tác vụ có side effect có thể đã thực hiện một phần; cần idempotency/compensation.
- **“Chỉ cần xem HTTP status để kết luận cleanup thành công.”** Cần kiểm tra process, descendants, handles, resource usage và dữ liệu dở dang.

## 13. Checklist triển khai và code review

1. Đã loại bỏ việc nối input thành shell command, ưu tiên thư viện nội bộ thay vì subprocess nếu có thể chưa?
2. Executable có cố định/allowlist, đường dẫn tuyệt đối và môi trường `PATH`, `cwd`, `env` được kiểm soát không?
3. Dữ liệu client được truyền qua argument vector; các option/path/DSL của chương trình đích được validate riêng chưa?
4. Timeout của child đã đặt bằng **đúng đơn vị** giây/mili giây và nằm trong ngân sách deadline toàn request chưa?
5. Khi quá hạn có thực sự gửi kill, có grace period và có xác nhận child được reap hay chỉ trả lỗi HTTP?
6. Có quản lý process tree/group/Windows Job Object/container/cgroup đúng nền tảng để không bỏ lại descendant không?
7. stdout, stderr và input có byte limit, backpressure, giới hạn file tạm/disk quota và cleanup không?
8. CPU, RAM, số process, file descriptors, network và filesystem có được hạn chế bằng quyền/OS-level resource controls không?
9. Có concurrency limit, queue budget, rate limit, cancellation khi client hủy và shutdown cleanup không?
10. Error mapping, logging/metrics, request ID, retry/idempotency và phản hồi an toàn đã được thiết kế rõ ràng chưa?
11. Có test cho timeout, non-zero exit, output quá lớn, process tree, SIGTERM không hiệu quả, client disconnect và resource limits trên môi trường production tương ứng chưa?
12. Đã xác minh timeout được coi là **phòng vệ chiều sâu**, không phải thay thế phòng ngừa OS command injection, authorization hay least privilege chưa?

**Nguyên tắc cốt lõi:** **ngăn OS command injection trước bằng thiết kế không dùng shell, tách argv và kiểm soát executable/option**. Sau đó dùng **process timeout, cancellation, quản lý process tree và hạn mức tài nguyên** để giảm tác động của chương trình bị kẹt hoặc bị lạm dụng. Một thiết kế tốt phải bảo đảm cả **không trao quyền thực thi cho input không tin cậy** lẫn **không để tác vụ con tiếp tục chiếm tài nguyên ngoài ngân sách đã cho phép**.
