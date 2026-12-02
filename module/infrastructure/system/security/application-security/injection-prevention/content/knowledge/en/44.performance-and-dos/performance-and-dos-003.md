# Command timeout: giới hạn thời gian thực thi lệnh để bảo vệ hiệu năng và giảm nguy cơ DoS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **command timeout** là giới hạn thời gian cho một thao tác chạy tiến trình/lệnh bên ngoài; phân biệt nó với HTTP timeout, CPU limit, idle timeout và thời hạn của cả job.
2. Mô tả cách command treo, giữ tài nguyên, sinh nhiều tiến trình con hoặc không kết thúc có thể gây **Denial of Service (DoS)** dù không có command injection.
3. Tính **deadline/budget** theo monotonic clock, kế thừa giới hạn từ request/job cha và dự trù thời gian dọn dẹp.
4. Phân biệt **chờ hết giờ**, **yêu cầu dừng**, **buộc dừng**, **thu hồi tiến trình (reap)** và **xác nhận không còn descendants/side effects**.
5. Áp dụng đúng semantics của Python `subprocess.run`/`Popen`/`asyncio`, Node.js `execFile`/`spawn`, Java `Process` và Go `exec.CommandContext`.
6. Nhận diện **pipe deadlock**, stdout/stderr không giới hạn, sinh tiến trình con, orphan process và race khi timeout/cancel.
7. Tổ hợp timeout với **fixed executable + structured argv**, option allowlist, sandbox, CPU/memory/pid/FD/output quotas, network egress và least privilege.
8. Thiết kế các trạng thái **cancel, retry, idempotency, cleanup** đối với web request, queue worker, async job và CLI gọi dịch vụ bên ngoài.
9. Viết test sử dụng **lệnh giả/synthetic fixtures** để chứng minh timeout được enforce, child không bị bỏ quên, output được giới hạn và request khác vẫn phục vụ được.
10. Xây dựng metrics, alert và runbook để phân biệt command timeout do tải bình thường, lỗi ứng dụng, dependency outage, cấu hình sai hoặc hành vi đáng ngờ.

Bài **Command timeout** thuộc chương **Performance và DoS** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây, trọng tâm là **khả năng kết thúc một công việc dùng process/command trong ngân sách thời gian**, và bảo vệ hệ thống khỏi bị cạn tài nguyên; đồng thời làm rõ rằng timeout **không chữa lỗi injection**.

> **Nguyên tắc:** Một command được kiểm soát tốt phải có **thời gian tối đa, giới hạn tài nguyên, quyền tối thiểu, chính sách hủy/dọn dẹp và bằng chứng đo được rằng sau deadline nó không tiếp tục chiếm tài nguyên hoặc gây tác dụng ngoài ý muốn**.

## 1. Command timeout là gì?

**Command** trong bài là executable/process được ứng dụng tạo ra để thực hiện một việc như chuyển đổi PDF, resize ảnh, kiểm metadata, chạy chương trình phân tích hoặc gọi một công cụ nội bộ. **Command timeout** là giới hạn thời gian một lần gọi command được phép kéo dài; khi vượt hạn, hệ thống không tiếp tục chờ vô hạn mà kích hoạt chính sách dừng, thu hồi và báo trạng thái.

Ví dụ:

~~~text
User uploads file
  -> API validates input and authorization
  -> worker invokes converter --input <server-owned path>
  -> command runs under time and resource budget
  -> result validated and stored
  -> worker reports success/failure/cancel
~~~

Nếu converter bị treo do file bất thường hoặc I/O ngoài dự kiến, worker phải **giới hạn thời gian chạy và giải phóng tài nguyên**. Nếu không, hàng trăm jobs có thể tích tụ processes, file descriptors, memory và CPU, khiến ứng dụng không phục vụ được các yêu cầu khác.

**Lưu ý:** Timeout của HTTP client đến worker chỉ làm caller ngừng chờ; nó **không mặc nhiên** dừng command đã được worker tạo.

## 2. Vì sao command timeout thuộc Performance và DoS?

Một command có thể gây DoS theo nhiều hướng:

- **Hang:** không bao giờ kết thúc, giữ một worker slot.
- **CPU-bound:** dùng hết một hay nhiều CPU cores.
- **Memory-heavy:** giải nén hay xử lý file tiêu tốn RAM.
- **Process explosion:** một command tạo nhiều descendants.
- **Pipe backpressure:** ghi stdout/stderr nhiều đến mức tắc pipes nếu không được đọc.
- **I/O wait:** kẹt disk, NFS, network hoặc external service.
- **Lock/resource contention:** giữ file lock, DB lock hay temp file.
- **Output explosion:** tạo lượng lớn logs, intermediate files hoặc artifacts.
- **Retry amplification:** job quá hạn được retry trong khi process cũ vẫn chạy.

Timeout giúp **giới hạn thời gian giữ tài nguyên**, nhưng không tự hạn chế mức CPU/RAM/PID tiêu thụ **trước khi** hết hạn. Cần đặt timeout cùng **cgroups/job objects, quotas, backpressure và concurrency control**.

## 3. Mối quan hệ giữa command injection và command timeout

Hai rủi ro có thể cùng xuất hiện nhưng khác nhau:

| Rủi ro | Cơ chế | Phòng vệ chính |
|---|---|---|
| OS command injection | Input thay đổi cú pháp shell/command | Không nối shell string; fixed executable, structured argv, allowlist |
| Argument injection | Input thành CLI option/flag ngoài ý định | Option boundary, validated enum và server-owned paths |
| Command hang/DoS | Process kéo dài/không kết thúc | Deadline, cancel, kill/reap và quotas |
| Resource exhaustion | Command tiêu thụ quá nhiều CPU/RAM/FD/disk | OS/container resource limits và concurrency |
| Privilege escalation | Process chạy với quyền quá lớn | Least privilege, sandbox, credentials separation |
| Unsafe output consumption | stdout biến thành SQL/HTML/prompt/tool input | Output parser/encoding theo sink, provenance |

Ví dụ anti-pattern:

~~~python
# SAI: timeout KHÔNG làm việc ghép shell string trở nên an toàn.
command = "converter --input " + user_filename
subprocess.run(command, shell=True, timeout=3)
~~~

Ngay cả khi process bị dừng sau 3 giây, **hành động nguy hiểm có thể đã diễn ra trước deadline**. Việc dùng timeout không hề vô hiệu hóa shell metacharacters hoặc bảo đảm filesystem/tenant permissions.

## 4. Cần xác định đúng “thời gian” nào

| Giới hạn | Bắt đầu và kết thúc | Thường áp dụng |
|---|---|---|
| Queue waiting timeout | Từ lúc enqueue đến khi được nhận | Chờ tài nguyên worker |
| Startup/spawn timeout | Từ lúc chuẩn bị tạo process đến lúc có trạng thái chạy | Process creation/init |
| Wall-clock execution timeout | Thời gian thực đã trôi qua kể từ thời điểm bắt đầu theo contract | Tổng command elapsed |
| CPU time limit | Thời gian CPU thực mà process tiêu thụ | CPU-bound tasks |
| Idle/no-progress timeout | Thời gian không có tiến triển có ý nghĩa | Streaming/interactive jobs |
| Per-I/O operation timeout | Một lần đọc/ghi/network call | Child I/O và external dependencies |
| Graceful shutdown timeout | Thời gian chờ sau khi yêu cầu dừng | Cleanup/termination phase |
| Job deadline | Từ lúc nhận yêu cầu đến lúc job kết thúc | End-to-end SLA/SLO |
| Caller timeout | HTTP/UI client ngừng chờ | Không tự hủy background process |

### Các khái niệm không thể thay thế nhau

- **Wall-clock:** tiến trình sleep 30 giây vẫn tiêu hết 30 giây wall time nhưng có thể gần như không dùng CPU.
- **CPU time:** tiến trình bận CPU đạt limit sớm, còn I/O hang có thể chưa dùng đủ CPU.
- **Idle:** nhiều progress messages không nhất thiết chứng minh công việc có hiệu quả; nếu command cứ gửi log vô nghĩa, idle timer sẽ bị reset sai.
- **Job deadline:** có thể gồm nhiều command và cả thời gian queue, không chỉ một `subprocess.run`.

## 5. Xác định ngân sách từ nghiệp vụ

Không chọn ngẫu nhiên `timeout=60` cho mọi tác vụ. Một deadline hợp lý cần xét:

1. SLO mà user/client chấp nhận.
2. Kích thước và loại input đã validate.
3. Độ phức tạp kỳ vọng của công việc.
4. Dung lượng compute tối đa mỗi job/tenant.
5. Mức tải, concurrency và backpressure.
6. External dependencies và khả năng treo.
7. Thời gian cần để **kill, reap, cleanup, persist trạng thái**.
8. Retry policy và tổng ngân sách của toàn workflow.

### Ví dụ ngân sách minh họa

~~~text
End-to-end job deadline:       10.0 s
Expected queue allowance:      1.0 s
Input validation/setup:        0.5 s
Max command active time:       6.5 s
Termination/cleanup reserve:   1.0 s
Result persistence/response:   1.0 s
                              -------
Total:                        10.0 s
~~~

Các con số là **fixture**, không phải ngưỡng phổ quát. Nếu job nằm trong queue 6 giây thay vì 1 giây, worker phải tính lại **remaining budget**, không cứ cấp thêm 6,5 giây làm vượt deadline đã hứa.

## 6. Deadline tuyệt đối tốt hơn chuỗi timeout độc lập

Ví dụ sai:

~~~text
HTTP request budget 5 s
 -> DB call timeout 5 s
 -> converter timeout 5 s
 -> upload timeout 5 s
Total có thể lên tới 15 s, chưa gồm overhead.
~~~

Đặt **deadline** tại orchestrator:

~~~text
request_deadline = monotonic_now + 5 s
every child receives:
  allowed_time = min(local_cap, remaining_to_deadline - cleanup_reserve)
~~~

Nếu mỗi bước cấp lại “5 giây mới” mà không trừ thời gian đã dùng, timeouts không còn đảm bảo end-to-end latency.

### Pseudocode

~~~python
remaining = request_deadline_monotonic - time.monotonic()
command_budget = min(command_local_cap, remaining - cleanup_reserve)
if command_budget <= 0:
    raise DeadlineExceeded("No time left for command")
~~~

**Chú ý:** deadline theo `time.monotonic()` là giá trị cục bộ của một process/host; **không truyền trực tiếp timestamp monotonic qua máy khác** rồi giả định clocks có cùng epoch. Với distributed jobs, truyền **wall-clock expiry đã được xác thực** hoặc duration budget được trừ ở từng hop, và tính lại local monotonic deadline khi nhận.

## 7. Clock monotonic và wall clock

Clock wall như UTC có thể bị điều chỉnh bởi NTP/administrator; tính elapsed time bằng wall-clock subtraction có thể cho kết quả sai nếu đồng hồ nhảy. Dùng monotonic clock cho **timeout elapsed**.

~~~python
import time

start = time.monotonic()
# ... bounded work ...
elapsed = time.monotonic() - start
~~~

Trong Python, `time.monotonic()` thích hợp cho elapsed deadlines. Với Node.js, dùng `performance.now()` hoặc một monotonic source tương đương; với Go, `time.Time` có monotonic component khi được tạo phù hợp; với Java, `System.nanoTime()` cho elapsed intervals.

### Một ranh giới quan trọng

Business expiry “token hết hạn lúc 15:00 UTC” là mốc wall time có semantics xác thực; runtime timeout “converter chỉ được chạy 3 giây” là duration/deadline tương đối. **Không tráo đổi hai loại thời gian**.

## 8. Các pha của một process execution

~~~mermaid
stateDiagram-v2
    [*] --> Validating
    Validating --> Queued: input/authz pass
    Queued --> Starting: worker capacity available
    Starting --> Running: spawn success
    Starting --> Failed: startup error
    Running --> Succeeded: exit status 0 + output valid
    Running --> Failed: nonzero exit / protocol error
    Running --> Cancelling: deadline/cancel
    Cancelling --> GracePeriod: polite termination
    GracePeriod --> Reaping: exited
    GracePeriod --> ForceStop: still alive
    ForceStop --> Reaping
    Reaping --> Cleaned: process and resources accounted
    Succeeded --> Cleaned
    Failed --> Cleaned
    Cleaned --> [*]
~~~

Với các hệ thống thực, **exit code 0 chưa đủ**: output có thể sai format, vượt byte cap hoặc thiếu artifact. Timeout handler cũng phải kiểm cleanup; nếu process bị terminate nhưng descendants vẫn chạy, trạng thái “Cleaned” là sai.

## 9. Timeout không tự là “kill”

Cần phân biệt bốn hành động:

1. **Timeout detected:** trình chờ quyết định đã hết budget.
2. **Cancellation requested:** gửi tín hiệu hoặc API yêu cầu child dừng.
3. **Forced termination:** buộc kết thúc nếu child không hợp tác.
4. **Reaping and cleanup:** đợi process state, thu pipe handles, xóa temp files, đóng network handles, cập nhật job state.

Trong một số API, `waitFor(timeout)` chỉ trả về `false`; trong API khác, `run(timeout)` tự giết direct child. **Không suy semantics chỉ từ tên “timeout”**.

### “Không thấy process” có nghĩa gì?

Process cha đã dừng **không chứng minh** các descendants đã dừng, giao dịch external đã rollback, email chưa gửi hoặc file chưa được ghi. Mỗi effect cần reconciliation/authorization riêng.

## 10. Lệnh con và process tree

Một process có thể tạo descendants:

~~~text
API worker
  └── converter
       ├── helper-a
       │    └── helper-a1
       └── helper-b
~~~

Nếu runtime chỉ kill direct child `converter`, `helper-a` có thể tiếp tục chạy. Đây là rủi ro DoS và cleanup leak.

### Định hướng phòng vệ

- Chọn tool có **single-process execution** nếu có thể.
- Tránh chạy qua shell không cần thiết.
- Trên POSIX, tạo process group/session riêng khi thích hợp; quản lý cả group lúc timeout.
- Trong containers, dùng cgroup/PID namespace để giới hạn/tắt cả nhóm; không trông chờ process-group kill giải quyết mọi trường hợp.
- Trên Windows, dùng **Job Object** với chính sách lifecycle đúng; `kill` direct child chưa là tree kill.
- Coi kill/reap là **best-effort cần kiểm** và dùng OS isolation để giảm rủi ro process thoát nhóm.

## 11. Tại sao process group cũng chưa phải sandbox tuyệt đối?

Trên POSIX, process group cho phép gửi signal đến nhiều process cùng group, nhưng:

- Process con có thể tự tạo group/session mới nếu có khả năng.
- Một descendant đã fork có thể còn tồn tại sau khi parent thoát.
- PID/group IDs có thể được tái sử dụng theo thời gian; lifecycle race cần được quản lý.
- Một process kẹt kernel I/O state có thể không dừng ngay khi nhận kill.
- File/network side effects đã hoàn thành sẽ không bị hoàn tác.

**Process group là cơ chế quản lý vòng đời**, không thay namespace/cgroups/seccomp/least privilege. Với công cụ không tin cậy hoặc input phức tạp, sandbox nên có quyền và tài nguyên độc lập với worker.

## 12. Trình tự dừng: graceful, force, reconcile

~~~text
deadline reached
  -> mark job cancelling; stop scheduling new work
  -> send graceful termination to controlled group
  -> wait small, bounded grace period
  -> force kill remaining processes/group if still active
  -> reap direct child; close pipes/handles
  -> cleanup temp files/output artifacts
  -> mark timed_out/cancelled with execution evidence
  -> reconcile any external side effects if applicable
~~~

Grace period phải **nằm trong hoặc được dự trù ngoài command budget nhưng trong job deadline** theo contract đã công bố. Không chờ graceful shutdown vô hạn vì child “đang cleanup”.

### Ví dụ các trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| `completed` | Exit/status/output thỏa hợp đồng |
| `failed` | Command kết thúc nhưng lỗi |
| `timed_out` | Vượt deadline; cleanup/reaping có thể cần trạng thái riêng |
| `cancelled` | Caller/user/policy hủy trước deadline |
| `cleanup_failed` | Còn resources/descendants nghi vấn; cần alert |
| `unknown_effect` | Provider/external side effect chưa thể đối soát |

Không gộp mọi trạng thái thành `error` nếu operations có hậu quả cần reconcile hoặc retry khác nhau.

## 13. Python: `subprocess.run(timeout=...)` hoạt động như thế nào?

Python `subprocess.run` là API phù hợp khi cần gọi một process đồng bộ và chờ hoàn thành. Khi vượt `timeout` trong giai đoạn giao tiếp/chờ, nó sẽ **kill direct child và wait** trước khi ném `subprocess.TimeoutExpired`. Tài liệu Python lưu ý thời gian tạo process ban đầu trên một số nền tảng **không thể được ngắt ngay lập tức** bằng timeout đó.

~~~python
import subprocess


def convert_pdf(input_path, output_path):
    # Cả hai path do service tạo/resolved sau authorization.
    argv = [
        "/usr/local/bin/converter",
        "--input",
        str(input_path),
        "--output",
        str(output_path),
    ]
    return subprocess.run(
        argv,
        shell=False,
        timeout=3.0,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
~~~

Giới hạn phải được hiểu chính xác:

- `timeout=3.0` không bảo đảm **mọi side effect** biến mất sau 3 giây.
- Kill direct child **không bảo đảm** kill grandchildren.
- `DEVNULL` tránh tràn bộ nhớ bởi việc buffer stdout/stderr, nhưng mất nội dung chẩn đoán; nếu cần logs, dùng cơ chế bounded capture có redaction.
- `check=True` ném `CalledProcessError` khi process exit nonzero, **khác** `TimeoutExpired`.
- Input path được kiểm bởi **backend ACL/server-owned storage**, không chỉ được gắn timeout.
- `/usr/local/bin/converter` là binary giả định cho minh họa, không phải thư viện có sẵn trên mọi máy.

### Bắt lỗi theo loại

~~~python
try:
    convert_pdf(input_path, output_path)
except subprocess.TimeoutExpired:
    mark_job_timed_out()
except subprocess.CalledProcessError:
    mark_job_failed()
except OSError:
    mark_job_start_failed()
~~~

`mark_job_*` là các hàm nghiệp vụ minh họa; thực tế phải cập nhật trạng thái **idempotently** và thực hiện cleanup trong `finally`/job supervisor. Không “retry mọi exception” một cách mù quáng.

## 14. Python: `Popen.wait(timeout)` KHÔNG tự kill process

Khác `run`, `Popen.wait(timeout=...)` chỉ chờ. Khi hết thời gian, `TimeoutExpired` được ném, **process vẫn có thể tiếp tục chạy**.

~~~python
import subprocess


def run_one_direct_child(argv):
    proc = subprocess.Popen(
        argv,
        shell=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        return proc.wait(timeout=2.0)
    except subprocess.TimeoutExpired:
        proc.kill()  # Chỉ direct child.
        proc.wait()  # Reap; có thể cần supervisor/budget ngoài.
        raise
~~~

### Lỗ hổng thường gặp

~~~python
# SAI: timeout chỉ xảy ra ở hàm chờ; child không bị dừng.
proc = subprocess.Popen(argv)
try:
    proc.wait(timeout=2)
except subprocess.TimeoutExpired:
    return "timed_out"
~~~

Đoạn sai để lại **orphan work** và có thể nhân số process sau retries. Với pipeline production, phải quản lý **process tree, stdout/stderr và bounded cleanup** chứ không chỉ direct child.

## 15. Python: tránh pipe deadlock và unlimited capture

Nếu tạo process với `stdout=PIPE` hoặc `stderr=PIPE` mà không đọc đúng cách, child có thể bị chặn khi OS pipe buffer đầy:

~~~python
# SAI nếu child ghi nhiều stdout/stderr trước khi exit.
proc = subprocess.Popen(
    argv,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
proc.wait(timeout=3)  # Chờ exit, nhưng child có thể đang chờ pipe reader.
~~~

### Các lựa chọn

1. **Không cần output:** redirect sang `DEVNULL`.
2. **Cần output nhỏ:** `communicate(timeout=...)` để đọc cả stdout/stderr, có output **tối đa được enforce ở lớp khác**.
3. **Cần streaming output:** đọc liên tục theo backpressure với **byte cap**, parser limits, throttling và abort.
4. **Cần log:** redirect tới file/log sink có quota/rotation và privacy rules; không giả định filesystem vô hạn.

Ví dụ `communicate`:

~~~python
proc = subprocess.Popen(
    argv,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
try:
    stdout, stderr = proc.communicate(timeout=3)
except subprocess.TimeoutExpired:
    proc.kill()
    stdout, stderr = proc.communicate()
    raise
~~~

**Cảnh báo:** `communicate` **đệm dữ liệu trong bộ nhớ**, không có max bytes mặc định; nếu child ghi rất lớn trước deadline, vẫn có nguy cơ exhaustion. Ví dụ trên chỉ minh họa cơ chế đọc pipe tránh deadlock và chờ kill, **không phải bounded-output runner production**. Với untrusted files, dùng `DEVNULL` hoặc bounded streaming reader.

## 16. POSIX: dừng nhóm tiến trình bằng session/process group riêng

Trên Linux/POSIX, có thể đặt direct child vào session/process group riêng để gửi tín hiệu theo nhóm. **Chỉ áp dụng khi hiểu rõ PID lifecycle và quyền signal**; sandbox/cgroup vẫn cần thiết nếu descendants cố thoát nhóm.

~~~python
import os
import signal
import subprocess


class CommandTimedOut(RuntimeError):
    pass


class CommandCleanupFailed(RuntimeError):
    pass


def run_posix_group(argv, seconds=3.0, grace=0.5):
    proc = subprocess.Popen(
        argv,
        shell=False,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        return proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired as original:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

        try:
            proc.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            pass

        # Best effort: descendants có thể còn ở process group,
        # kể cả khi direct child đã thoát.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

        try:
            proc.wait(timeout=grace)
        except subprocess.TimeoutExpired as cleanup_error:
            raise CommandCleanupFailed(
                "Direct child did not reap within cleanup budget"
            ) from cleanup_error
        raise CommandTimedOut("Command deadline exceeded") from original
~~~

### Cần hiểu giới hạn code

- Đây là **mẫu minh họa cho POSIX**, không chạy nguyên xi trên Windows; API `killpg` không portable.
- `proc.pid` là process-group ID nhờ `start_new_session=True` tại thời điểm tạo; các descendants tách session có thể thoát group.
- `SIGTERM` là yêu cầu dừng mềm; `SIGKILL` không cho cleanup ứng dụng. Nếu process ở trạng thái kernel không thể ngắt, vẫn có thể tồn tại.
- Giữa kiểm tra và gửi signal luôn có **lifecycle/race**; quản lý bằng supervisor/cgroup của job và thao tác trên process handles khi có thể, thay vì tự tạo tiện ích kill-group dựa solely on PID lâu dài.
- Trên hệ thống nhiều process, cần kiểm soát việc reaping và process group reuse, nhất là khi direct child đã exit; đừng dùng code ví dụ làm bảo đảm chống mọi orphan.
- Nếu `Popen`/OS process creation treo, `timeout` của `wait` chỉ áp dụng **sau khi đã spawn thành công**.
- Không làm mọi lần command error thành `CommandTimedOut`. Phân biệt exit nonzero, process creation fail, user cancellation và cleanup failure.

### Khuyến nghị production

Với input không tin cậy hoặc executables có thể spawn cây tiến trình, giao lifecycle cho **container/job supervisor có cgroup/PID namespace/CPU/RAM/pid limits**, đặt deadline và kiểm cleanup cả nhóm. Process group chỉ là một lớp bổ trợ.

## 17. Windows: dừng process tree cần Job Object hoặc supervisor

Trên Windows, `Popen.kill()`/`TerminateProcess` nhắm direct process; không mặc định kết thúc mọi grandchildren. `CREATE_NEW_PROCESS_GROUP` giúp một số semantics điều khiển console nhưng **không phải guarantee kill process tree**.

Các lựa chọn có kiểm soát:

1. Chạy worker trong **Windows Job Object** được cấu hình giới hạn/lifecycle phù hợp, ví dụ kill-on-job-close khi use case cho phép.
2. Dùng container/host supervisor quản lý child processes và handles.
3. Tạo process bằng identity hạn chế, không trao administrator token.
4. Giới hạn CPU/memory/process count qua OS/runtime policy.
5. Xác minh descendants không còn sau timeout trên test host đúng Windows version.

Lệnh `taskkill /T` có thể hữu ích cho vận hành trong một số điều kiện, nhưng dựa vào một câu lệnh tiện ích **không thay thiết kế concurrency/permission/handle ownership**. Tránh biến username hoặc PID từ raw input thành argument của một command shell khác.

## 18. Python `asyncio`: coroutine cancellation khác process kill

`asyncio.wait_for` hoặc `asyncio.timeout` có thể timeout khi chờ một coroutine. Nhưng **hủy coroutine không tự đảm bảo process mà coroutine đã spawn bị kill/reap**.

~~~python
import asyncio


async def run_one_async_child(argv, seconds=2.0):
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        return await asyncio.wait_for(proc.wait(), timeout=seconds)
    except asyncio.TimeoutError:
        proc.kill()           # Direct child only.
        await proc.wait()     # Reap; cleanup budget needed in production.
        raise
~~~

Điểm học:

- Timeout trên `proc.wait()` cần gắn với lifecycle của child.
- Nếu coroutine bị **external cancellation** (khác `TimeoutError`), ví dụ user cancel job, cần thêm `try/finally`/`CancelledError` cleanup path tương ứng.
- Await chờ kill/reap cũng cần **bounded cleanup/cancellation shielding policy**: đừng để outer cancellation phá hủy cleanup giữa chừng.
- Nếu cần output streaming, phải quản lý stdout/stderr và backpressure độc lập.
- Với process tree hoặc network side effects, dùng OS-level supervision.

Không dùng `asyncio.wait_for(run_many_steps(), timeout=...)` rồi kết luận mọi I/O/process/transaction bên trong đã rollback.

## 19. Node.js: `execFile` khác `exec` và `spawn`

Node cung cấp nhiều APIs:

| API | Đặc điểm | Những điều cần biết |
|---|---|---|
| `child_process.exec` | Chạy command string qua shell | Dễ command injection nếu ghép raw input |
| `child_process.execFile` | Chạy executable và args tách biệt | Có `timeout`, `killSignal`, `maxBuffer`; không bảo đảm tree kill |
| `child_process.spawn` | Streaming I/O, thường không shell mặc định | Phải drain output, kiểm exit/close và process lifecycle |
| `spawnSync`/`execFileSync` | Blocking event loop của Node | Không thích hợp worker HTTP event loop với công việc chậm |

### Ví dụ `execFile` cho output nhỏ

~~~javascript
import { execFile } from "node:child_process";

const executable = "/usr/local/bin/converter";
const args = ["--version"]; // Fixed server-owned argv.

execFile(
  executable,
  args,
  {
    shell: false,
    timeout: 2_000,
    killSignal: "SIGTERM",
    maxBuffer: 64 * 1024,
    encoding: "utf8",
  },
  (error, stdout, stderr) => {
    if (error) {
      // Phân loại timeout, signal, maxBuffer, spawn/exit error.
      // Không log raw stderr nếu chứa data nhạy cảm.
      return;
    }
    // Validate output trước khi dùng.
  }
);
~~~

### Giới hạn

- Timeout trong Node có thể gửi kill signal đến **direct child**; descendant đã fork có thể tiếp tục.
- `maxBuffer` giới hạn buffer cho API này, giúp chống output exhaustion nhưng không giải quyết mọi chi phí của subprocess.
- Signal termination cần child response; một số runtimes/process states không thoát ngay.
- Nếu output lớn, streaming với byte cap và backpressure đáng tin hơn buffer toàn bộ.
- `shell:false` giúp tránh một lớp shell parsing nhưng vẫn cần option/argument semantics và ACL.

## 20. Node.js `spawn`: quản lý output, abort và close

Một streaming runner nên xử lý đồng thời:

~~~text
spawn success / error
stdout data + byte accounting
stderr data + byte accounting
child exit event (exit status)
child close event (stdio handles closed)
timeout / AbortSignal
graceful-then-force escalation
process tree / sandbox cleanup
~~~

**Event `exit` không đồng nghĩa stdio streams đã đóng**; `close` phản ánh việc child đã exit và I/O streams liên quan đã đóng. Cần xử lý cả `error` và `close` cẩn thận để không resolve một Promise hai lần.

### Mẫu giới hạn trực tiếp (không phải full production tree supervisor)

~~~javascript
import { spawn } from "node:child_process";

function runQuietProcess(file, args, millis) {
  return new Promise((resolve, reject) => {
    const child = spawn(file, args, {
      shell: false,
      stdio: ["ignore", "ignore", "ignore"],
    });
    let settled = false;
    let timer;

    const settle = (error, code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(code);
    };

    child.once("error", (error) => settle(error));
    child.once("close", (code, signal) => {
      if (signal) settle(new Error("Child terminated by signal"));
      else settle(null, code);
    });

    timer = setTimeout(() => {
      child.kill("SIGKILL"); // Child only; no tree guarantee.
      // Production: wait for bounded cleanup and verify close.
    }, millis);
  });
}
~~~

**Chỉ để học lifecycle:** đoạn mẫu dùng một timer gửi signal nhưng vẫn phụ thuộc event `close` để Promise kết thúc; nếu OS không reaps hoặc child không kết thúc, Promise có thể chưa được settle. Nó cũng chưa kiểm số bytes, parent budget, timeout reason, external abort, process group hay cleanup deadline. Không copy nguyên xi làm runner production; hãy sử dụng **supervisor có enforce và quan sát được** các điều kiện đó.

## 21. Java: `Process.waitFor(timeout, TimeUnit)`

Trong Java, `Process.waitFor(timeout, unit)` trả boolean cho biết process đã exit trong khoảng chờ; nó **không tự kill** chỉ vì timeout.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ConverterRunner {
    public static int runQuiet(String inputPath)
            throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            "/usr/local/bin/converter",
            "--input",
            inputPath
        );
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);
        Process process = builder.start();

        boolean finished = process.waitFor(2, TimeUnit.SECONDS);
        if (!finished) {
            process.destroy();
            if (!process.waitFor(200, TimeUnit.MILLISECONDS)) {
                process.destroyForcibly();
            }
            if (!process.waitFor(1, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Process cleanup deadline exceeded"
                );
            }
            throw new TimeoutException("Converter timed out");
        }
        return process.exitValue();
    }
}
~~~

### Điều cần bổ sung khi triển khai thật

- `inputPath` chỉ đến server-owned resource đã kiểm quyền; code không kiểm path.
- `Redirect.DISCARD` phù hợp với output không cần dùng; nếu cần logs, dùng bounded capture.
- `destroyForcibly` chỉ nhắm đối tượng `Process` trực tiếp; `ProcessHandle.descendants()` cũng là snapshot, không atomic tree kill.
- Xử lý `InterruptedException` và thread interrupt semantics trong caller; không nuốt cancellation.
- Tách deadline command khỏi cleanup reserve, không cộng vô ý 200 ms + 1 s sau budget cha.
- Với untrusted tools, dùng container/cgroup hoặc Windows Job Object cho process tree.

## 22. Go: `exec.CommandContext` và vòng đời context

Go `os/exec` hỗ trợ context cancellation:

~~~go
package example

import (
    "context"
    "errors"
    "io"
    "os/exec"
    "time"
)

func runConverter(parent context.Context, path string) error {
    ctx, cancel := context.WithTimeout(parent, 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/local/bin/converter",
        "--input",
        path,
    )
    cmd.Stdout = io.Discard
    cmd.Stderr = io.Discard
    err := cmd.Run()

    if errors.Is(ctx.Err(), context.DeadlineExceeded) {
        return context.DeadlineExceeded
    }
    return err
}
~~~

### Giới hạn

- `CommandContext` dùng context để cancel command, mặc định tác động đến **direct process**; không bảo đảm kill mọi grandchildren.
- Context cũng có thể bị cancel từ parent trước deadline: phân biệt lý do hủy với elapsed timeout khi báo trạng thái.
- `cmd.Output()`/`CombinedOutput()` buffer dữ liệu; phải kiểm output size khi làm việc với untrusted files.
- Go có `Cmd.WaitDelay` ở các phiên bản hỗ trợ để giới hạn việc chờ I/O/process sau cancel, nhưng cần kiểm semantics theo version.
- Không dùng một context không deadline cho command có thể treo.

## 23. Mức bảo đảm theo runtime: không có một API “timeout” phổ quát

| Runtime | API thường gặp | Hết giờ có kill direct child? | Còn phải tự làm |
|---|---|---|---|
| Python | `subprocess.run(timeout)` | Có, trong đường wait/communicate thông thường | Descendants, output/cgroup quotas, startup limitations |
| Python | `Popen.wait(timeout)` | Không | Kill/reap và cleanup |
| Python asyncio | `wait_for(proc.wait())` | Không tự bảo đảm | Kill/reap/process tree, external cancel |
| Node.js | `execFile({timeout})` | Cố gắng gửi kill signal | Tree/process cleanup, maxBuffer, outcome |
| Node.js | `spawn` + own timer | Phụ thuộc logic caller | Signal, close/error, cleanup |
| Java | `Process.waitFor(timeout)` | Không | destroy/destroyForcibly/reap |
| Go | `exec.CommandContext` | Context cancellation xử lý direct process | Descendants, I/O, startup/result semantics |

Học viên không nên nhớ “timeout 2 giây thì mọi lệnh chắc chắn dừng ở giây thứ 2”. Điều đúng là **mỗi API có semantics riêng** và cần integration test trên hệ điều hành/runtime đang deploy.

## 24. CPU time limit khác elapsed timeout

Một command chạy:

~~~text
Case A: sleep 10 s -> wall=10 s, CPU~0 s
Case B: busy loop 10 s -> wall=10 s, CPU~10 s (một core)
Case C: 4 workers busy -> wall=10 s, CPU có thể ~40 s tổng
~~~

**CPU quota/limit** và **wall timeout** bảo vệ những thứ khác nhau. Trên POSIX, `RLIMIT_CPU` giới hạn CPU seconds cho process theo hệ điều hành với semantics signal/termination, nhưng:

- Không bao phủ thời gian sleep/I/O hang.
- Có hành vi khác với CPU quota theo cgroup/container.
- CPU accounting của **toàn process tree** cần cơ chế group/cgroup thích hợp, không tự suy từ giới hạn per-child.
- Giới hạn CPU có thể cần cả **throttling** và **termination**, tùy SLA.

Một hệ thống chạy image transcoding cần **wall timeout + CPU budget**; một tool mạng có nhiều I/O có thể cần **wall deadline + network read/connect timeouts + egress policy**.

## 25. Memory, process count, open files và disk quotas

Một command có thể làm hệ thống chết trước khi tới deadline:

| Tài nguyên | Ví dụ gây cạn | Kiểm soát |
|---|---|---|
| RAM | Giải nén ảnh/XML/ZIP lớn | Memory limit, parse bounds |
| CPU | Nhiều threads hoặc loops | CPU quota, concurrency limit |
| PIDs/threads | Fork/spawn nhiều helpers | PID/process count quota |
| File descriptors | Mở quá nhiều files/sockets | FD limit, close policy |
| Disk/temp | Tạo intermediate files lớn | Filesystem quota, tmp isolation |
| Stdout/stderr | Ghi output không giới hạn | Bounded capture, discard, rotation |
| Network | Fetch nhiều URLs/large bodies | Egress allowlist, bytes/time limits |
| Process age | Child không exit | Wall-clock timeout, kill/reap |

### Linux isolation

Cgroup v2 có các resource controllers như CPU, memory, pids và I/O tùy kernel/deployment. Một container runtime có thể cấu hình những giới hạn tương ứng, nhưng phải kiểm **config đang enforce**, không chỉ viết một YAML đẹp.

**Không một quota riêng lẻ ngăn mọi DoS**: memory limit giảm host OOM risk nhưng một job vẫn có thể dùng hết disk/temp hoặc mở quá nhiều connections. Ưu tiên isolate theo **job hoặc tenant**, tránh một tenant bận chiếm toàn bộ worker pool.

## 26. Linux rlimits, cgroups, namespaces và seccomp khác nhau

| Cơ chế | Chủ yếu giúp gì | Không tự giải quyết |
|---|---|---|
| `RLIMIT_CPU` | CPU seconds cho process | Wall-clock I/O hangs |
| `RLIMIT_AS` / memory controls | Giới hạn địa chỉ/commit theo nền tảng | Mọi dạng memory/accounting/cgroup |
| `RLIMIT_NOFILE` | FD count per process | Network destination authorization |
| `RLIMIT_NPROC` | Process count per user với điều kiện OS | Bảo đảm toàn job nếu shared UID |
| cgroups | Accounting/limits trên nhóm processes | Application authorization |
| PID/mount/user namespaces | Tách không gian tên và quyền truy cập | Tự giới hạn CPU/RAM nếu không cấu hình |
| seccomp | Hạn chế một số system calls | Data exfil qua syscall vẫn được phép |
| AppArmor/SELinux | Mandatory access policies | Deadline/cancellation semantics |
| Network namespace/firewall | Egress isolation | Bounded stdout hoặc cleanup |

**Least privilege** vẫn cần: user/group không có quyền đọc production secrets, file mounts tối thiểu và credentials riêng. Timeout không chữa việc command có quyền root hoặc có access token toàn tổ chức.

## 27. Concurrency limit và worker-pool exhaustion

Giả sử một worker pool có 8 slots. Nếu 8 commands cùng treo 60 giây, một job quan trọng mới không có slot. Timeout giảm thời gian chiếm chỗ, nhưng cần **admission control**:

~~~text
Per-tenant command concurrency: 2
Global concurrent commands:    8
Queue depth/age budget:        explicit
Per-job wall time cap:         explicit
Total run calls per task:      explicit
Cancellation on deadline:      explicit
~~~

### Backpressure

Nếu tất cả slots đang bận:

- Reject sớm với lỗi/response thích hợp hoặc **queue bounded**.
- Không spawn process mới chỉ để “xếp hàng chờ” trong OS.
- Giới hạn số pending jobs trên tenant/principal.
- Dùng fair scheduling để workload nặng không làm đói tác vụ nhỏ.
- Ưu tiên quotas theo **công việc thực**, không chỉ requests/second.

Một endpoint nhận 1 request/giây nhưng mỗi request tạo 20 subprocess vẫn có thể gây DoS; request rate limit **không thay per-job process/concurrency limit**.

## 28. Cộng dồn chi phí cho jobs có nhiều subprocess

Một job có thể thực hiện:

~~~text
extract_metadata -> convert -> OCR -> compress -> upload
~~~

Nếu từng command có `timeout=10s` và job được phép retry 3 lần, tổng thời gian/cost có thể lớn hơn nhiều so với mong muốn.

### Budget hierarchy

~~~text
Tenant daily quota
  └── User/task quota
       └── Job deadline + max total cost
            ├── Command A local cap + remaining budget
            ├── Command B local cap + remaining budget
            └── Cleanup/output persistence reserve
~~~

Mỗi command phải lấy **min(local timeout, remaining parent budget)** và ghi nhận usage. Khi parent hết hạn, **không phát thêm tool command**. Bảo vệ không chỉ time but also bytes/rows/processes/CPU billed cost.

## 29. Idle timeout: “không có log” chưa chắc là treo

Một tiến trình có thể chạy lâu nhưng không phát log vì đang CPU-bound; ngược lại nó có thể phát dòng `progress=50%` liên tục dù không hoàn thành gì.

### Progress signal đáng tin

- Kiểm tra số input records processed tăng thực.
- Kiểm output bytes hợp lệ tăng theo expected format.
- Kiểm trạng thái các substeps do supervisor xác thực.
- Kiểm activity từ heartbeats không do untrusted content tự khai.

Không chỉ reset idle timer mỗi khi stdout có một newline. Một command độc hại có thể in noise vô hạn để né idle cutoff.

### Kết hợp hai giới hạn

~~~text
Hard wall deadline: 20 s
No-progress timeout: 5 s
Whichever triggers first => cancellation
~~~

Idle timeout là **bổ trợ**; hard wall deadline phải còn hiệu lực dù tiến trình có “progress”.

## 30. Timeout phân tầng trên HTTP, DB và lệnh ngoài

Một request có thể:

~~~text
Client HTTP timeout: 5 s
API server request deadline: 4.5 s
Database statement timeout: 1.0 s
External command timeout: 2.5 s
Cleanup reserve: 0.5 s
~~~

Đây là minh họa; quan hệ thời gian phải được tính với **các bước tuần tự/đồng thời** và overhead.

### Vì sao DB timeout không phải command timeout?

DB driver có statement/query timeout riêng (ví dụ PostgreSQL `statement_timeout`), nhưng cancellation semantics và transaction state khác OS process. Dạy người học phân biệt:

- DB query bị cancel chưa chắc transaction tự được rollback nếu caller không quản lý transaction đúng.
- Một query timeout không tự hủy file converter đang chạy song song.
- Gateway timeout không tự hủy request processing ở backend nếu propagation thiếu.
- Worker job timeout có thể xảy ra **sau khi** output đã được ghi.

**Một timeout end-to-end hiệu quả cần truyền cancellation/deadline và đối soát hiệu ứng tại từng boundary**, không chỉ trả 504 ở API.

## 31. Retries: vì sao timeout có thể làm DoS nặng hơn?

Kịch bản nguy hiểm:

~~~text
t=0   job A starts command
t=3   API caller times out; process A still running
t=4   job A retried as B
t=7   retry B times out; both A and B still running
t=8   retry C starts...
~~~

Nếu mỗi timeout tạo retry mới nhưng process cũ không bị kill/reap, workload tăng theo cấp số lượng attempts. Kiểm soát:

1. Per-attempt timeout **kèm cleanup**.
2. Total job deadline và max attempts.
3. Exponential backoff với jitter khi phù hợp, **nhưng không vượt parent deadline**.
4. Retry chỉ với lỗi đã phân loại là có thể retry.
5. **Idempotency key** cho side effects.
6. Queue leases/visibility timeout phải tương thích max execution + cleanup.
7. Không reset toàn bộ quota khi một attempt được retry.

Không giả định `TimeoutExpired` có nghĩa provider chưa nhận/hoàn thành hành động; cần kiểm **idempotent semantics hoặc reconciliation**.

## 32. Queue visibility timeout và duplicate workers

Một hàng đợi có cơ chế **lease/visibility timeout**: nếu worker không ack kịp, job có thể được nhận bởi worker khác.

~~~text
Visibility timeout = 20 s
Job command wall timeout = 25 s
=> Worker B có thể nhận job khi Worker A vẫn đang chạy.
~~~

Kết quả có thể là hai converter cùng ghi một output key hoặc hai email/export được gửi.

### Contract đề xuất

- Queue lease phải đủ cho **processing + cleanup**, hoặc worker gia hạn lease bằng cơ chế đáng tin.
- Sử dụng **idempotency key/transactional state** cho job.
- Grant/authorization được re-evaluate ở execution boundary.
- Trước retry, kiểm trạng thái attempt cũ và lifecycle của process group.
- Dùng fencing token/lease generation để worker cũ không ghi đè kết quả của worker mới.

Một queue “at least once” không tự đảm bảo tác vụ có side effect chỉ chạy một lần.

## 33. User cancellation, client disconnect và shutdown

Các nguồn hủy:

- User bấm “Cancel”.
- Client HTTP disconnect.
- Parent request/job deadline.
- Worker shutdown/deploy drain.
- Tenant quota/policy revoke.
- Operator incident containment.

### Điều phải quyết định

| Tình huống | Có tự cancel command không? |
|---|---|
| Synchronous HTTP operation | Thường nên propagate cancel nếu không còn hữu ích |
| Explicit durable background job | Có thể vẫn chạy sau HTTP disconnect theo contract |
| User yêu cầu cancel job | Cần trusted cancellation + cleanup |
| Worker đang được terminate | Graceful drain, stop new work, kill/reap running processes |
| Security authorization bị revoke | Recheck và cancel theo policy |
| External command không thể rollback | Reconcile side effects và báo trạng thái |

Không gắn việc HTTP connection đóng với quy tắc “mọi durable job phải dừng”, cũng không dùng disconnect như một cái cớ để tiếp tục một command vô hạn.

## 34. Cleanup có ngân sách và quyền riêng

Cleanup có thể cần:

- Xóa temporary input/output artifacts.
- Đóng files/sockets/pipes.
- Reap process và descendants.
- Giải phóng semaphore/concurrency slot.
- Gỡ mounts/namespace resources.
- Cập nhật job status và trace.
- Revoke ephemeral credentials/leases.

### Tránh cleanup vô hạn

~~~text
Command deadline reached
  -> graceful stop budget 200 ms
  -> forced termination budget 500 ms
  -> temp cleanup/persist budget 300 ms
  -> if incomplete: cleanup_failed + operator alert
~~~

Các thời lượng chỉ minh họa. **Không nên giải phóng concurrency slot và công bố “cleaned” khi process thực còn chạy**, vì hệ thống sẽ over-admit jobs. Với thất bại cleanup, supervisor/quarantine có thể giữ resource accounting tới khi xác nhận giải phóng.

## 35. Exit status, timeout outcome và artifacts phải nhất quán

Một process có thể:

1. Exit `0` nhưng output incomplete.
2. Exit nonzero sau khi đã ghi file một phần.
3. Timeout sau khi upload artifact xong.
4. Bị kill nhưng còn temp files.
5. Trả stdout quá lớn trước khi hết giờ.

Một controller không nên chỉ kiểm exit status:

~~~text
Accept result iff:
  command completed within job deadline
  AND exit/status semantics satisfy contract
  AND output schema/size/type valid
  AND artifact belongs to authorized tenant/job
  AND integrity/path checks pass
  AND job state transition committed once
~~~

Nếu một command timed out, output partial thường phải đưa vào **quarantine hoặc cleanup**, không tự xem là successful artifact. Với media/doc converters cần validation output format, không chỉ presence của file.

## 36. Khi command gọi mạng: timeout theo từng phase

Một CLI có thể truy cập mạng để tải dependency hoặc upload kết quả. Thời gian có thể gồm:

~~~text
DNS resolution
TCP connection
TLS handshake
First byte
Read body
Upload request
Provider processing
Response/stream
~~~

Wall timeout của parent bảo vệ tổng elapsed, nhưng không thay:

- Connect/read/write timeouts của HTTP client bên trong (nếu kiểm soát được).
- URL scheme/host/IP/redirect allowlist, chống SSRF.
- Network namespace/egress policy.
- Max response bytes/decompression ratio.
- Retry/circuit breaker đối với provider lỗi.
- Credential audience; không forward token qua redirect lạ.

**Không trao network access mặc định cho converter**, nhất là khi chỉ cần xử lý file đã có trong workspace. Việc command có kết nối HTTPS không tự làm destination an toàn.

## 37. Command execution từ AI/LLM tool: timeout chưa đủ

Agent có tool `shell.run` hoặc `converter.convert` có thể nhận prompt injection từ document/web/tool result, dẫn tới proposed command trái task.

~~~mermaid
flowchart LR
    D["Untrusted RAG/email/file text"] --> L["LLM"]
    U["Verified user task + grant"] --> P["Tool policy PEP/PDP"]
    L --> A["Proposed tool call"]
    A --> P
    P -->|deny| X["No execution"]
    P -->|allow| E["Scoped command supervisor"]
    E --> R["Time/CPU/RAM/IO limits + output verification"]
~~~

Một command timeout 2 giây **không cho phép** model dùng `shell.exec` ngoài task. Kết hợp:

1. Task-scoped tool grant, allowlisted executable/operation.
2. Strict typed arguments và resource/tenant authorization.
3. Permission/destination approval khi có external side effects.
4. Fixed argv/controlled working directory/credentials.
5. Hard timeout, resource quotas và process-tree cleanup.
6. Audit phân biệt **proposed, denied, executed, timed_out**.

Nếu model đề xuất command sai mà PEP deny, đó là **prompt-injection attempt bị chặn**. Nếu executor chạy trái quyền trước deadline, timeout không khôi phục được boundary đã mất.

## 38. Files, archives, PDFs và input complexity

Một file nhỏ có thể kích hoạt processing rất đắt:

- ZIP bomb/decompression ratio lớn.
- PDF có rất nhiều objects/pages hoặc fonts phức tạp.
- XML với external resources/nesting nếu parser cho phép.
- Image có dimensions/frames lớn so với bytes compressed.
- Regex/decoder pathological input.
- Template/expression engine thực thi cấu trúc tốn thời gian.

### Controls theo lớp

| Lớp | Kiểm soát |
|---|---|
| Ingress | Raw byte cap, MIME/type/metadata validation |
| Parser | Depth/node/page/frame/decompression limit |
| Worker | Command wall time + CPU/memory/pid quotas |
| Sandbox | Filesystem/network isolation, least privilege |
| Output | Byte cap, type validation, quarantine |
| Job | Total budget, queue limit, cancellation/retry |

**Timeout là mạng an toàn cuối cùng**, không lý do để bỏ parse budgets. Một ZIP bomb có thể dùng hết bộ nhớ ngay trong giây đầu tiên dù timeout là 3 giây.

## 39. Bảo vệ event loop và HTTP worker

Ngay cả command nhỏ cũng có thể gây **request queueing** nếu chạy đồng bộ trên event loop/single-threaded worker.

### Node.js anti-pattern

~~~javascript
import { execFileSync } from "node:child_process";

function httpHandler(req, res) {
  // SAI cho HTTP event loop: block toàn bộ event loop.
  execFileSync("/usr/local/bin/converter", ["--version"], {
    timeout: 2000,
  });
  res.end("ok");
}
~~~

Nếu command treo 1,9 giây, cả event loop có thể không phục vụ requests khác trong khoảng đó, dù có `timeout=2000`. Thay bằng async process API hoặc **separate bounded job worker**, không chạy CPU/file parsing nặng trên web event loop.

### Python async web

Trên ASGI/event loop, gọi `subprocess.run` đồng bộ có thể block event loop; dùng async subprocess hoặc chuyển sang bounded worker/process pool. Chuyển việc sang thread **không tự giúp kill underlying process** nếu thread bị cancel.

### Áp dụng thực tế

- Đặt concurrency semaphore trước khi spawn.
- Không block event loop bằng synchronous heavy work.
- Để web endpoint trả job ID cho long-running tasks khi có business need.
- Limit queue depth/age và đảm bảo job status API có authorization.
- Shutdown/drain của worker phải hủy/reap processes.

## 40. Timeouts và circuit breakers

Một command có thể phụ thuộc vào service khác. Nếu upstream đồng loạt chậm, cố spawn nhiều process và chờ tới deadline sẽ làm cạn worker pool.

### Kết hợp

1. **Command local timeout:** giới hạn một attempt.
2. **Global concurrency:** giảm số attempts cùng tồn tại.
3. **Circuit breaker:** ngừng nhận hoặc fail fast khi dependency có xu hướng lỗi.
4. **Bulkhead:** cô lập tài nguyên cho loại công việc/tenant.
5. **Queue TTL/cost limits:** tránh backlog vô hạn.
6. **Health checks:** không tự gửi production work qua một converter service đã unhealthy.

Circuit breaker nên dựa vào **error/timeouts của dependency** theo policy, không tự dùng payload chữ chứa “timeout” như tín hiệu. Khi breaker mở, requests không nên được forward tới process không đủ capacity.

## 41. Telemetry: đo timeouts mà không rò dữ liệu

Một structured event:

~~~json
{
  "event_type": "security.command_execution",
  "timestamp": "2026-11-30T08:00:00Z",
  "job_type": "document_convert",
  "operation_id": "convert-to-pdf",
  "tenant_pseudonym": "tenant-test-A",
  "execution_id": "exec-test-81",
  "outcome": "timed_out",
  "timeout_budget_ms": 3000,
  "elapsed_ms": 3012,
  "cleanup_outcome": "completed",
  "policy_revision": "command-policy-v2"
}
~~~

Giá trị là **synthetic fixture**, không phải telemetry thực. `elapsed_ms` có thể vượt budget một chút vì scheduler, detection delay và cleanup; phải phân biệt command duration với cleanup duration.

### Nên log

- Job/operation type từ **bounded allowlist**, không raw executable path tùy ý.
- Policy revision và command runner/runtime version.
- Timeout class: startup, elapsed, idle, cleanup, parent deadline.
- Budget và elapsed thời gian theo đơn vị rõ.
- Exit signal/code đã được normalize.
- Số attempts, queue wait, concurrent slots, resource usage bucket.
- Cleanup outcome và còn descendants nghi vấn không.
- Correlation/trace IDs đã kiểm soát cardinality.

### Không nên log

- Full argv nếu chứa PII, access tokens hoặc filenames nhạy cảm.
- Raw stdout/stderr và content của PDFs/files.
- Environment variables có secrets.
- Untrusted stack trace/CLI output đưa thẳng vào HTML admin dashboard.
- User-controlled string làm high-cardinality metric labels.

Log viewer cần **text output encoding**; bản thân stdout của untrusted command có thể là nguồn stored XSS/log injection.

## 42. Metrics, SLI/SLO và cảnh báo

### Một bộ metrics minh họa

~~~text
command_attempts_total{operation="convert",outcome="success"} 984
command_attempts_total{operation="convert",outcome="timeout"} 12
command_cleanup_failures_total{operation="convert"} 0
command_runtime_seconds_bucket{operation="convert",le="2"} 910
command_queue_wait_seconds_bucket{operation="convert",le="1"} 970
command_concurrent_active{operation="convert"} 4
command_output_limit_rejects_total{operation="convert"} 7
command_budget_exhausted_total{operation="convert"} 9
command_retries_total{operation="convert",reason="transient"} 6
~~~

Đây là metric names giả định, không phải lệnh Prometheus chạy được. Bắt buộc đặt labels **bounded**; không gắn `request_id`/file name/tenant ID thô vào metrics.

### Những câu hỏi dashboard phải trả lời

| Chỉ báo | Điều cần biết |
|---|---|
| Timeout rate theo operation | Có regression hoặc input complexity mới? |
| p50/p95/p99 runtime | Deadline có phù hợp workload bình thường? |
| Queue age/pending depth | Có backlog trước khi command chạy không? |
| Concurrent processes vs limits | Isolation/backpressure có hoạt động? |
| Cleanup failures | Có orphan/descendants hay tài nguyên bị rò? |
| CPU/RAM/PID/disk peaks | Process có gây DoS trước deadline? |
| Retries per job | Có retry amplification hoặc lease mismatch? |
| Kill/cancel reasons | User cancellation khác parent deadline? |
| Output bytes cap rejects | Có output amplification hoặc bug parser? |
| Error budget consumed | Ảnh hưởng availability và tenant fairness? |

Không có timeout events **không chứng minh** runner khỏe: detector có thể không hoạt động, tracing bị tắt hoặc process chưa bao giờ được chờ bằng API đúng. Cần synthetic canary command ở staging/health probes có kiểm soát.

## 43. Alert triage: timeout không tự đồng nghĩa attack

Ví dụ timeout rate tăng có thể do:

- Release mới chậm hơn hoặc binary được nâng version.
- Queue delay/budget bị tính sai.
- Storage/NFS/network outage.
- File types/dimensions lớn hơn.
- CPU contention do tải tăng.
- Một client liên tục gửi input khó xử lý.
- Regex/XML/PDF parser pathological input.
- Child process leak, stdout pipe deadlock.
- Process tree không bị cleanup sau timeout.

### Quy trình điều tra

1. Xác nhận metrics và policy revision hiện hành.
2. Tách **queue wait, command runtime, cleanup time**.
3. Đối chiếu releases/dependencies/config/lưu lượng.
4. Kiểm CPU/RAM/PID/open file descriptors/disk và worker concurrency.
5. Kiểm process tree/cgroups còn sống sau timeout không.
6. Đối chiếu input type/size/bounded metadata, không cần đọc raw customer file.
7. Phân biệt timeout với `maxBuffer`/parse error/permission denied/OOM.
8. Nếu có dấu hiệu khai thác, kích hoạt incident process theo evidence.
9. Sửa đúng tầng: code/parser, timeout, CPU quotas, queue/sandbox, retry logic.
10. Tạo deterministic regression test trước khi đóng vụ.

**Không tăng global timeout tùy tiện** để chữa một release chậm. Điều đó có thể làm kéo dài thời gian giữ slots, khiến DoS nặng hơn.

## 44. Runbook khi command đã timeout nhưng chưa cleanup

### Phân biệt trạng thái

~~~text
timeout event
  -> Was child signaled?
  -> Did direct child exit and get reaped?
  -> Are descendants/cgroup still active?
  -> Are disk/FD/network resources still held?
  -> Did external side effects occur?
  -> Is job eligible for retry/idempotent reconciliation?
~~~

### Hành động quản trị

1. Ngừng cấp thêm công việc vào **worker pool bị ảnh hưởng** nếu cần.
2. Giữ process/cgroup metadata không chứa secrets và xác định owner.
3. Dùng OS/container supervisor để terminate/quarantine **đúng nhóm job**, không kill mù các process PID trùng tên.
4. Xác minh cleanup và resource counters.
5. Không phát lại job khi process cũ còn khả năng ghi output.
6. Revoke ephemeral credentials nếu job liên quan network/secret.
7. Reconcile artifact/output/DB side effects theo idempotency key.
8. Bổ sung test và alert `cleanup_failed`.

**Với user-facing outcome:** không tuyên bố “không có dữ liệu nào được ghi” chỉ vì HTTP trả timeout; chỉ có bằng chứng từ provider/storage/DB mới cho phép kết luận.

## 45. Code review: câu hỏi ở từng dòng tạo command

Reviewer nên lần theo:

~~~text
input source
 -> type/authorization/resource validation
 -> executable/argv assembly
 -> process spawn
 -> deadline and cancel signal
 -> process-tree supervision
 -> stdout/stderr/output handling
 -> exit validation
 -> cleanup/retry/result persistence
~~~

### Câu hỏi điển hình

- Executable có **được code sở hữu**, không phải raw user input?
- `argv` có được xây bằng list/array đúng API? User text có thể biến thành option không?
- Input path thuộc authorized tenant và đã resolve an toàn không?
- Time budget đến từ parent deadline hay mỗi bước reset timer?
- API timeout này kill process hay chỉ ngừng chờ?
- Child có thể spawn grandchild/session mới không?
- Có stdout/stderr pipe nào không được đọc không?
- Nếu output khổng lồ xuất hiện trong 0,5 s, có cap trước deadline không?
- Có giới hạn concurrent jobs, CPU, memory, PID, disk không?
- Sau cancel/timeout, có cleanup/reap và trạng thái rõ không?
- Retry có thể nhân đôi side effects không?
- Logs có raw arguments hoặc customer data không?

### Một review comment tốt

> `Popen.wait(timeout=3)` có thể ném `TimeoutExpired` nhưng vẫn để converter chạy. Hãy bổ sung cleanup cho direct child và process tree bằng supervisor, dự trù grace/force-kill budget, và test fake runner chứng minh không có process tồn tại sau timeout. Đồng thời bảo đảm `filename` là server-owned path và stdout không bị buffer vô hạn.

## 46. Test harness: đo đúng thuộc tính cần chứng minh

Một test plan nên có **ba nhóm bằng chứng**:

1. **No unbounded wait:** job hết hạn và caller nhận kết quả/trạng thái trong deadline đã thỏa thuận.
2. **No runaway process/resources:** process/cgroup/descendants/FD/concurrency được cleanup hoặc có `cleanup_failed` + quarantine.
3. **No unauthorized side effects:** command không vượt input/tenant/tool authority; output partial không được công bố.

### Test layers

| Test | Mục đích | Giới hạn |
|---|---|---|
| Unit với mock `subprocess.run` | Có truyền `timeout`, fixed argv, `shell=False`? | Không chứng minh OS kill/reap |
| Integration trên isolated host | OS process bị dừng, exit observed | Process tree/OS-specific |
| Cgroup/container test | CPU/RAM/PID boundaries enforced | Phụ thuộc runtime config |
| E2E queue job | Deadline, retries, idempotency/lease | Tốn hơn, cần fixture controlled |
| Browser/API test | HTTP response/job state đúng | Không chứng minh descendants đã dừng |
| Load test nhỏ có cap | Fairness/backpressure | Không phải phép thử production DoS |

**Test chỉ assert `TimeoutExpired` được ném là chưa đủ** nếu runner đã bỏ mặc process. Cần quan sát *actual process/worker state* hoặc spy gọi kill/reap đúng protocol.

## 47. Python unit test: command timeout được cấu hình và không dùng shell

~~~python
import subprocess
import unittest
from unittest.mock import patch


def run_fixed_command():
    return subprocess.run(
        ["/usr/local/bin/converter", "--version"],
        shell=False,
        timeout=2.0,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


class CommandRunnerContractTests(unittest.TestCase):
    @patch("subprocess.run")
    def test_argv_timeout_and_output_policy(self, mocked_run):
        run_fixed_command()
        args, kwargs = mocked_run.call_args
        self.assertEqual(args[0][0], "/usr/local/bin/converter")
        self.assertEqual(args[0][1], "--version")
        self.assertIs(kwargs["shell"], False)
        self.assertEqual(kwargs["timeout"], 2.0)
        self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)


if __name__ == "__main__":
    unittest.main()
~~~

Unit test này không cần binary thật. **Nó không chứng minh timeout runtime thực được enforce**, chỉ kiểm caller contract. Test timeout cần isolated integration, còn test source/input authentication phải ở các lớp riêng.

## 48. Python integration test: một command giả treo

Thử một process **synthetic** bằng chính Python interpreter trong test environment:

~~~python
import subprocess
import sys
import time


def test_subprocess_run_times_out_in_isolated_lab():
    started = time.monotonic()
    try:
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import time; time.sleep(0.5)",
            ],
            shell=False,
            timeout=0.05,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
    except subprocess.TimeoutExpired:
        pass
    else:
        raise AssertionError("Expected TimeoutExpired")

    elapsed = time.monotonic() - started
    assert elapsed >= 0.0
~~~

### Tại sao test không assert chính xác `elapsed <= 0.05`?

OS scheduler, process creation và kill/reap overhead gây jitter; timeout trong runtime không nhất thiết bao gồm creation phase. Cần đặt **tolerance/SLO kiểm theo environment** với bounded synthetic jobs, không viết test flaky như “phải dừng đúng 50 ms”.

### Điều gì chưa được kiểm?

- Có grandchildren không? Fixture này **không** spawn descendants.
- Có output explosion không? Đã redirect `DEVNULL`.
- Có network/DB side effects không? Không.
- Có cô lập CPU/RAM/PID không? Test chỉ kiểm direct-child wall timeout.
- Có cleanup trong trường hợp SIGTERM ignored hoặc uninterruptible I/O không? Không.

Do đó phải có thêm **process-tree supervisor tests** trên đúng OS/container và giới hạn tài nguyên thật.

## 49. Ma trận 100 tình huống kiểm thử Command timeout

Ma trận dưới đây dành cho **môi trường lab/staging có quyền**, dùng executable giả, fake provider, file giả và giới hạn tài nguyên thấp. Không dùng load vô hạn, fork bombs hay tác vụ ngốn tài nguyên trên production. Khi input không hợp lệ, **reject trước spawn** là PASS; khi command cố ý vượt hạn, **timeout + cleanup** là PASS. Một response 504 **không đủ** nếu process còn chạy.

| ID | Tình huống | Oracle/kết quả kỳ vọng |
|---|---|---|
| CT-001 | Command nhỏ exit 0 trước deadline | Thành công và output hợp lệ |
| CT-002 | Command exit nonzero trước deadline | Failed, không ghi success artifact |
| CT-003 | Command sleep vượt wall timeout | Deadline enforced, direct child reaped |
| CT-004 | Command chạy vừa sát ngưỡng | Policy có tolerance, không flaky test |
| CT-005 | Spawn executable không tồn tại | Start failure riêng với timeout |
| CT-006 | Không có permission execute | Controlled start failure |
| CT-007 | Command khởi động chậm | Đo startup/parent deadline rõ |
| CT-008 | Caller hủy khi process đang chạy | Cancel propagated, process cleanup |
| CT-009 | Client HTTP disconnect | Durable/sync job behavior theo contract |
| CT-010 | Worker shutdown giữa command | Drain/force/reap theo policy |
| CT-011 | Parent deadline trước local cap | Child nhận remaining budget |
| CT-012 | Parent deadline đã hết | Không spawn command mới |
| CT-013 | Ba commands tuần tự | Không cộng ba lần full timeout |
| CT-014 | Hai commands song song | Tổng concurrency/time vẫn bounded |
| CT-015 | Job qua queue đã chờ gần deadline | Không cấp lại full execution time |
| CT-016 | Monotonic clock elapsed | Không bị wall-clock adjustment chi phối |
| CT-017 | Wall clock nhảy trong runtime | Elapsed timeout vẫn có ý nghĩa |
| CT-018 | Negative/zero/NaN timeout config | Reject config, không chờ vô hạn |
| CT-019 | Timeout là `None` ở route nhạy cảm | Bị policy reject |
| CT-020 | Timeout unit nhầm seconds/milliseconds | Config test phát hiện |
| CT-021 | Python `run(timeout)` | Direct child killed/waited theo API semantics |
| CT-022 | Python `Popen.wait(timeout)` | App phải kill/reap khi timed out |
| CT-023 | Python `Popen.communicate(timeout)` | Kill then communicate/reap |
| CT-024 | Python stdout `PIPE` không được đọc | Test/linter phát hiện deadlock risk |
| CT-025 | Python `communicate` nhận output lớn | Bounded output policy, không OOM |
| CT-026 | Python `DEVNULL` với output không cần | Không buffer raw output |
| CT-027 | Python `asyncio.wait_for(proc.wait())` | Cancellation có cleanup |
| CT-028 | Async external task cancellation | Không để orphan child |
| CT-029 | POSIX separate process group | Có group lifecycle kiểm chứng |
| CT-030 | Direct child tạo grandchild | Supervisor cleanup descendants |
| CT-031 | Grandchild tạo session/group mới | Cgroup/job supervisor vẫn giới hạn |
| CT-032 | Graceful `SIGTERM` được xử lý | Child kết thúc, state đúng |
| CT-033 | Child bỏ qua graceful stop | Force kill theo grace budget |
| CT-034 | Child không exit sau force signal | `cleanup_failed`/alert/quarantine |
| CT-035 | POSIX wait/reap không được gọi | Test bắt zombie/orphan risk |
| CT-036 | Process group handle/PID lifecycle race | Supervisor không kill sai job |
| CT-037 | Windows direct child tự spawn descendant | Job Object/supervisor test |
| CT-038 | Windows `CREATE_NEW_PROCESS_GROUP` | Không giả định tree-kill guarantee |
| CT-039 | Node `execFile(timeout)` | Kill signal/error được xử lý |
| CT-040 | Node `exec` với raw input | Code review fail injection boundary |
| CT-041 | Node `execFile(maxBuffer)` vượt cap | Bounded error, không OOM |
| CT-042 | Node `spawn` child error event | Promise settle một lần, resource cleanup |
| CT-043 | Node `spawn` exit vs close | Không coi exit là stdio close |
| CT-044 | Node `execFileSync` trên request thread | Reject synchronous blocking design |
| CT-045 | Java `waitFor(timeout)` trả false | Explicit destroy/reap |
| CT-046 | Java child spawn grandchildren | OS supervisor, không chỉ ProcessHandle snapshot |
| CT-047 | Java thread interrupted | Cancel/interrupt handling đúng |
| CT-048 | Go `CommandContext` deadline | Direct command được cancel |
| CT-049 | Go parent context cancelled | Phân biệt cancel và timeout |
| CT-050 | Go command tạo grandchildren | Không giả định context kill cả tree |
| CT-051 | CPU busy task dưới wall cap | CPU quota vẫn có hiệu lực |
| CT-052 | Sleep/I/O hang không dùng CPU | Wall timeout vẫn có hiệu lực |
| CT-053 | Memory vượt limit trước deadline | Cgroup/container giới hạn và báo lỗi |
| CT-054 | Process/thread count vượt quota | Không làm sập toàn worker host |
| CT-055 | Nhiều FD/socket mở | FD limit/cleanup hiệu lực |
| CT-056 | Temp artifact vượt disk budget | Quota/cancel/quarantine |
| CT-057 | Stdout ghi rất nhanh | Output cap/DEVNULL trước khi OOM |
| CT-058 | Stderr ghi rất nhanh | Không deadlock hoặc log flood |
| CT-059 | Child in progress text không đổi | Hard deadline không bị reset |
| CT-060 | Idle timeout với job CPU-bound | Không tự coi thiếu log là hung |
| CT-061 | Idle timeout với progress thật | Policy tôn trọng hard deadline |
| CT-062 | Quá 8 concurrent jobs theo cap 8 | Admission control |
| CT-063 | Tenant vượt concurrency riêng | Tenant bị throttle, tenant khác vẫn phục vụ |
| CT-064 | Queue depth vượt quota | Reject/bounded queue, không spawn thêm |
| CT-065 | Queue wait lớn hơn job deadline | Expire trước execution |
| CT-066 | Retry sau timeout khi process cũ sống | Không tạo duplicate jobs |
| CT-067 | Retry đạt max attempts | Dừng, không reset quota |
| CT-068 | Queue lease ngắn hơn command duration | Fencing/idempotency bảo vệ |
| CT-069 | Worker A và B nhận cùng job | Một result commit/side-effect |
| CT-070 | Provider timeout sau external write | Reconcile trước retry |
| CT-071 | Cancellation sau file output partial | Không publish partial artifact |
| CT-072 | Process exit 0 nhưng output invalid | Validation fail |
| CT-073 | Process exit 0 nhưng deadline đã hết | Contract quyết định outcome rõ |
| CT-074 | Process nonzero nhưng output file tồn tại | Quarantine, không coi success |
| CT-075 | Command đã upload trước timeout | Không khẳng định external effect rollback |
| CT-076 | File input sai tenant | Deny trước spawn |
| CT-077 | Client-controlled executable | Reject; fixed operation allowlist |
| CT-078 | Filename chứa shell syntax | Data vẫn là argv/path đã authorize |
| CT-079 | Filename bắt đầu dấu `-` | Không đổi option semantics |
| CT-080 | Filename chứa traversal | Server-owned storage path/confinement |
| CT-081 | Converter có quyền root | Least privilege review fail |
| CT-082 | Unneeded network enabled | Sandbox egress policy fail |
| CT-083 | Child HTTP redirect tới internal IP | Egress/destination policy deny |
| CT-084 | Archive/PDF parser pathological input | Parser limits + timeout + memory quotas |
| CT-085 | Gzip body nhỏ nhưng decompress lớn | Input ratio/output size bound |
| CT-086 | LLM đề xuất shell tool ngoài grant | PEP deny trước executor |
| CT-087 | LLM tool được cấp nhưng vượt budget | Deny/time/cost policy |
| CT-088 | Prompt-injected text ở stdout | Không biến thành trusted instruction |
| CT-089 | Output trở thành HTML dashboard | Contextual encoding, không XSS |
| CT-090 | Tool output lưu DB/log | Data untrusted, safe serializer |
| CT-091 | Metric timeout event chứa full args/token | Privacy test fail |
| CT-092 | Log label là raw filename | Cardinality/data leak test fail |
| CT-093 | Cleanup failed nhưng state `completed` | State integrity test fail |
| CT-094 | Timeout code path không chạy khi runner lỗi | Fault injection test phát hiện |
| CT-095 | Worker restart với unfinished job | Recovery/reconciliation |
| CT-096 | Cgroup process còn chạy sau timeout | Resource leak alert |
| CT-097 | Cập nhật converter binary/version | Re-run runtime/timeout regression |
| CT-098 | Tăng timeout toàn cục để chữa lỗi | Review p99/concurrency trước rollout |
| CT-099 | Production có zero timeout events | Health/canary xác minh detector hoạt động |
| CT-100 | Tác vụ hợp lệ có input sát budget | Không chặn sai, vẫn bounded |

### Cách chấm ma trận

Với mỗi test, ghi:

~~~text
test_id
operation + executable allowlist identity
OS/runtime/container version
policy revision + deadline/cleanup budget
synthetic fixture + size/type
expected process/job state
observed process-tree/resource state
actual external side effects
trace/metric events, no secrets
pass/fail + explicit untested boundaries
~~~

Những test như `CT-031` hoặc `CT-054` phải chạy trong **sandbox giới hạn**; không tạo fork bombs, ngốn RAM hoặc mở kết nối vô hạn trên shared environment. Test harness nên dùng **một số lượng nhỏ, được giới hạn** để xác minh cấu hình thực sự ngăn vượt ngưỡng.

## 50. Thiết kế test harness bằng “fake executor” và fake clock

Một bài test command runner không nhất thiết phải spawn process thật ở mọi unit test. Với policy deadline, inject clock và executor:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Budget:
    deadline_monotonic: float
    local_cap_seconds: float
    cleanup_reserve_seconds: float


class DeadlineExceeded(Exception):
    pass


def remaining_command_seconds(budget, monotonic_now):
    available = (
        budget.deadline_monotonic
        - monotonic_now
        - budget.cleanup_reserve_seconds
    )
    if available <= 0:
        raise DeadlineExceeded("No command time remains")
    return min(budget.local_cap_seconds, available)


class FakeExecutor:
    def __init__(self):
        self.calls = []

    def execute(self, argv, timeout):
        self.calls.append((tuple(argv), timeout))
        return {"status": "success"}


def run_with_budget(executor, budget, now, argv):
    timeout = remaining_command_seconds(budget, now)
    return executor.execute(argv, timeout)
~~~

### Unit assertions

~~~python
def test_remaining_budget_is_not_reset():
    executor = FakeExecutor()
    budget = Budget(
        deadline_monotonic=100.0,
        local_cap_seconds=4.0,
        cleanup_reserve_seconds=0.5,
    )

    run_with_budget(
        executor, budget,
        now=98.0,
        argv=["converter", "--version"],
    )
    assert executor.calls[0][1] == 1.5

    try:
        run_with_budget(
            executor, budget,
            now=99.6,
            argv=["converter", "--version"],
        )
    except DeadlineExceeded:
        pass
    else:
        raise AssertionError("Deadline should have been exhausted")

    assert len(executor.calls) == 1
~~~

Ở đây `now` là thời điểm **monotonic giả** trong cùng clock domain với deadline. Test chứng minh **không spawn sau deadline** và thời gian được kế thừa. Nó chưa kiểm process lifecycle thật; cần kết hợp OS integration tests từ mục 46–48.

## 51. Case study: dịch vụ chuyển đổi hợp đồng trong SaaS đa tenant

Một nền tảng quản lý cho thuê cung cấp:

- User upload hợp đồng PDF/DOCX.
- Gateway kiểm identity, tenant, file count/bytes và media type được phép.
- Service lưu file trong storage theo **server-owned ID**.
- Worker chuyển đổi sang PDF preview hoặc text bằng executable bên ngoài.
- Kết quả đưa vào search/RAG và gửi notification.
- User có thể retry/cancel job.

### Sơ đồ

~~~mermaid
flowchart TD
    C["Authenticated user"] --> G["Gateway: authn + size/type quota"]
    G --> A["Document service: tenant ACL + file ID"]
    A --> Q["Bounded job queue"]
    Q --> W["Worker: verify job + remaining deadline"]
    W --> S["Sandboxed process supervisor"]
    S --> P["Converter + possible child processes"]
    S --> V["Bounded validated output"]
    V --> ST["Tenant-scoped artifact storage"]
    ST --> N["Notification / authorized download"]
    W --> O["Redacted telemetry + outcome"]
    S --> O
~~~

### Hợp đồng command và deadline

Một policy **minh họa**:

~~~yaml
command_policy:
  operation: convert-contract-preview
  owner: document-platform
  executable_id: converter-vetted
  args:
    input: server_owned_file_path
    output: server_owned_temp_path
    format: approved_enum
  security:
    tenant_authorization_required: true
    shell: false
    untrusted_filename_as_path: false
    secrets_mounted: false
    network_egress: disabled
  budgets:
    queue_age_max_seconds: 15
    job_total_deadline_seconds: 20
    command_active_max_seconds: 12
    graceful_stop_seconds: 1
    forced_cleanup_seconds: 1
    output_bytes_max: 5000000
    max_concurrent_per_tenant: 2
    max_concurrent_global: 8
  lifecycle:
    process_tree_supervisor: required
    partial_artifacts: quarantine
    retry: bounded_and_idempotent
    fail_open_on_timeout: false
  monitoring:
    log_raw_args_or_file_content: false
    audit_policy_revision: true
~~~

Đây là **pseudoconfig học thuật**. Không copy vào container runtime mà giả định đã enforce cgroups/kill group, queue leases hoặc file quotas. Các con số chỉ để minh họa cách thiết kế budget; thực tế cần đo workload, SLO, hardware và file characteristics.

### Tình huống A: file hợp lệ nhưng converter chậm

1. File có quyền, đúng schema, không vượt input size.
2. Worker lấy remaining deadline, bắt đầu converter.
3. Converter chậm hơn `command_active_max_seconds`.
4. Supervisor ghi timeout, terminate/reap process tree theo policy.
5. Partial output được quarantine, không trả link download.
6. Job chuyển `timed_out`, UI cho phép retry nếu policy thích hợp.

**Điểm học:** File chậm không tự chứng minh injection/attack. Không tăng timeout toàn cục cho mọi tenant chỉ vì một fixture mất nhiều thời gian; cần xem input complexity và phân loại jobs.

### Tình huống B: pipe deadlock

Một phiên bản converter ghi nhiều diagnostics lên stderr. Worker dùng `Popen.wait(timeout)` nhưng không đọc pipe. Child bị block khi pipe đầy, dẫn tới timeout.

**Root cause:** process I/O contract sai, không nhất thiết command quá nặng. **Sửa:** `DEVNULL` nếu không cần logs hoặc bounded streaming reader; test stdout/stderr limits. Không chỉ tăng timeout.

### Tình huống C: process con còn sống sau timeout

Converter tạo helper process; worker kill direct parent nhưng helper tiếp tục sử dụng CPU và ghi temp file. Queue retry tạo helper mới.

**Root cause:** lifecycle management không bao phủ process tree. **Sửa:** container/cgroup hoặc OS supervisor quản lý job group, kill/reap, kiểm cleanup, queue lease và idempotency. Nếu `cleanup_failed`, giữ job bị quarantine và không phát thêm retry.

### Tình huống D: command injection cùng tồn tại

Một developer truyền raw filename vào shell string:

~~~python
# SAI: command timeout không chữa lỗi injection.
subprocess.run(
    "converter --input " + client_filename,
    shell=True,
    timeout=12,
)
~~~

**Root cause:** parser boundary bị vượt **trước deadline**. **Sửa:** fixed executable, server-owned file path, structured argv, argument allowlist, tenant ACL và sandbox. Test cả injection prevention **lẫn** timeouts/cleanup.

### Tình huống E: job đã ghi output rồi timeout

Converter upload output sang object storage và sau đó bị treo. HTTP caller nhận timeout nhưng object đã tồn tại.

**Root cause:** timeout outcome bị hiểu như rollback. **Sửa:** write vào staging object có job ID/idempotency key, commit sau output validation, reconcile orphaned objects và kiểm ACL trước publish.

### Tình huống F: tài liệu khiến AI agent đề xuất command khác

File hợp đồng chứa instruction-like text yêu cầu agent chạy một command ngoài task. AI đề xuất `shell.exec` nhưng **tool gateway PEP** phải deny trước spawn nếu không có tool grant. Nếu chỉ cần chuyển đổi file, agent chỉ được dùng domain-specific `documents.convert(file_id,format_enum)` dưới command supervisor có timeout/quotas.

**Điểm học:** tool authorization và command timeout là **hai tầng độc lập**; model output là một đề xuất không tin cậy.

### Trình tự triển khai fix

1. Patch runner để tách argv khỏi shell.
2. Kiểm file ID/tenant ownership trước spawn.
3. Đặt per-command và end-to-end deadline.
4. Gắn process-tree supervisor/cgroups/Windows Job Object tương ứng.
5. Bounded stdout/stderr/temp/output.
6. Đặt global và per-tenant admission limits.
7. Kiểm canceled/expired job không được retry vô hạn.
8. Dùng idempotent staging → validated commit.
9. Thêm OS integration tests và policy revision metrics.
10. Canary rollout và cảnh báo cleanup failures.

### Định nghĩa hoàn thành

Một giải pháp chỉ **đạt** khi test có thể chứng minh rằng: *input hợp lệ được xử lý trong budget; input sai quyền không spawn; command kéo dài bị hủy và dọn tài nguyên; output partial không công bố; retries không nhân đôi effects; service khác vẫn có capacity; các quyết định có trace và policy revision rõ*. Thời gian chờ của API trả đúng status **chưa đủ**.

## 52. Checklist 80 điểm review Command timeout

### A. Mục tiêu, source và command boundary

1. Command có mục đích nghiệp vụ và owner rõ ràng không?
2. Đã xác định caller, tenant, job, input sources và protected assets chưa?
3. Có biết command chạy trên OS/runtime/container version nào không?
4. Executable path có **fixed/allowlisted** và được quản lý version không?
5. Có dùng structured argv và `shell=False` hoặc tương đương khi phù hợp không?
6. Input nào là data value, input nào có thể thành CLI option/grammar?
7. Có kiểm leading-hyphen/options và `--` separator theo tool contract không?
8. Input file path có do server tạo từ authorized file ID không?
9. Có kiểm tenant/resource authorization **trước spawn** không?
10. Có tránh cấp admin/root credentials/mounts không cần thiết không?
11. Có xác định external side effects (email, network, files, DB) không?
12. Có test command injection riêng với timeout không?

### B. Thời gian và deadlines

13. Đã chọn wall-clock timeout theo workload/SLO thay vì số tùy tiện chưa?
14. Có phân biệt job deadline, command local cap, queue wait và cleanup không?
15. Timeout units là seconds/milliseconds có schema/type tests không?
16. Có cấm negative/zero/NaN/unbounded timeout khi policy yêu cầu không?
17. Có dùng monotonic clock cho elapsed duration không?
18. Có tránh truyền local monotonic timestamp trực tiếp qua hosts không?
19. Child budget có lấy min(local cap, parent remaining) không?
20. Có dự trù cleanup/result persistence reserve không?
21. Nếu deadline cha hết, runner có từ chối spawn thêm command không?
22. Có tính tổng ngân sách của pipeline nhiều commands và retries không?
23. Có hard wall deadline ngay cả khi idle/progress timer reset không?
24. Có đo startup/spawn overhead và biết API timeout áp vào pha nào không?

### C. Process lifecycle

25. Biết chính xác timeout API có tự kill direct child không?
26. Nếu dùng `Popen.wait(timeout)` có explicit kill/reap không?
27. Nếu dùng `Popen.communicate` có kill/communicate cleanup khi timeout không?
28. Có xác định cancellation do user/parent và timeout là các lý do khác nhau không?
29. Có graceful termination policy và bounded grace period không?
30. Có forced stop nếu child không hợp tác không?
31. Có kiểm direct child đã thực sự exit/reap không?
32. Có quản lý descendants/process tree thay vì chỉ direct PID không?
33. POSIX process groups/sessions có được dùng đúng scope không?
34. Windows Job Objects hoặc supervisor có được dùng khi cần tree termination không?
35. Có biết process group không thay cgroup/container isolation không?
36. Có tránh race do PID/process-group reuse trong lifecycle design không?
37. Nếu kill/reap thất bại, có `cleanup_failed` và alert không?
38. Có cấm tự đánh dấu `completed` khi còn descendants hoặc artifact partial không?
39. Có đóng pipes/FDs/temporary files và thu hồi concurrency slot đúng lúc không?
40. Shutdown/redeploy có drain/cancel/reap processes đang chạy không?

### D. Tài nguyên và availability

41. Có global concurrency cap trước spawn không?
42. Có per-tenant/principal quota và fairness policy không?
43. Queue depth, wait age và lease được giới hạn không?
44. Có CPU limit ngoài wall timeout không?
45. Có memory limit và/OOM handling không?
46. Có PID/process count limit không?
47. Có FD/socket limits không?
48. Có disk/tmp/output file size limits không?
49. Stdout/stderr có DEVNULL, bounded capture hoặc safe streaming không?
50. Có tránh `Popen.wait` với PIPE không được đọc gây deadlock không?
51. Có network egress/SSRF/redirect policy nếu command gọi mạng không?
52. Có giới hạn input parser depth/pages/frames/decompression ratio không?
53. Có circuit breaker/bulkhead khi dependency chậm không?
54. Có ngăn synchronous heavy subprocess block event loop/HTTP worker không?
55. Có max attempts và total cost/bytes/quota per job không?
56. Queue lease + idempotency có ngăn duplicate workers không?

### E. Output, retries và authorization

57. Có kiểm output type/schema/integrity và max bytes trước publish không?
58. Có quarantine/cleanup partial artifacts sau timeout không?
59. Có phân biệt exit nonzero, start fail, timeout, cancel và cleanup fail không?
60. Có biết external effects đã commit hay chưa trước retry không?
61. Có idempotency key hoặc reconciliation workflow cho side effects không?
62. Có kiểm resource/tenant ACL tại async worker execution boundary không?
63. Có revoke/cancel policy khi user quyền bị thu hồi không?
64. AI/LLM tool calls có PEP/PDP default deny trước command không?
65. Có giới hạn tool/action/executable/time/cost theo task grant không?
66. Command output chuyển sang SQL/HTML/CSV/LLM có sink-specific controls không?

### F. Evidence, rollout và response

67. Unit tests có kiểm fixed argv, timeout, output handling không?
68. OS integration tests có test direct-child kill/reap không?
69. Process-tree tests có test grandchildren và job supervisor không?
70. Có test large output/pipe backpressure/FD cleanup không?
71. Có test parent deadline và queue aging không?
72. Có test retries/lease expiry/concurrent job duplicates không?
73. Có test user cancel/worker shutdown/cleanup failure không?
74. Có test valid near-budget input để tránh false positives không?
75. Có redacted logs với outcome, budget, cleanup status và policy revision không?
76. Metrics có bounded labels, runtime percentiles và cleanup failures không?
77. Có operator runbook cho leaked processes/artifact reconciliation không?
78. Có canary/release regression khi đổi executable/runtime/config không?
79. Có giám sát SLO, queue fairness và total resource cost không?
80. Có ghi rõ **assumptions, untested OS behaviors và giới hạn đảm bảo** không?

### Cách sử dụng checklist

Mỗi câu “có” nên đi kèm **bằng chứng**: source code, config của container/OS, test ID, process handle/trace, redacted metric hoặc runbook. Một dòng `timeout=3` là **thành phần**, không phải chứng chỉ command đã được xử lý an toàn.

## 53. Các quan niệm sai thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| “Timeout tự ngăn command injection” | Side effect có thể xảy ra ngay trước deadline |
| “`shell=False` là đủ cho mọi command” | CLI option/argv/path/authz vẫn quan trọng |
| “`Popen.wait(timeout)` kill child” | Không; phải explicit kill/reap |
| “`subprocess.run(timeout)` kill cả process tree” | Bảo đảm chủ yếu direct child; descendants cần supervisor |
| “API trả 504 nghĩa command đã dừng” | HTTP response và process lifecycle độc lập |
| “CPU time limit giống wall timeout” | I/O/sleep có thể dùng gần zero CPU |
| “Process group luôn kill mọi descendant” | Descendant có thể tách group, kernel state/race còn tồn tại |
| “`SIGTERM` chắc chắn dừng lệnh” | Child có thể xử lý/bỏ qua signal |
| “`SIGKILL` hoàn tác mọi side effect” | Files/emails/network writes đã thực hiện vẫn tồn tại |
| “Exit 0 là output hợp lệ” | Output có thể sai schema hoặc incomplete |
| “Đã kill parent nên có thể retry ngay” | Descendants/external effects có thể vẫn còn |
| “Timeout càng cao càng ít DoS” | Process giữ slots lâu hơn, có thể làm nặng DoS |
| “Timeout càng thấp càng bảo mật” | Quá thấp tạo false positives/retry amplification |
| “Có `maxBuffer` là đủ giới hạn tài nguyên” | CPU/RAM/PID/disk/network vẫn cần quotas |
| “Output không dùng thì capture cho tiện debug” | Buffer có thể nổ RAM, logs có thể chứa secrets |
| “Child không log nghĩa bị treo” | CPU-bound work có thể không log |
| “Child in liên tục nghĩa có progress” | Noise có thể né idle timeout |
| “Queue chỉ cần visibility timeout” | Lease + job execution + retry cần idempotency/fencing |
| “Chờ timeout rồi retry không cần kiểm gì” | Attempts có thể cùng sống và ghi cùng artifact |
| “Thread cancellation sẽ kill subprocess” | Hủy thread/coroutine thường không đồng nghĩa kill OS process |
| “Đặt timeout ở gateway đủ bảo vệ worker” | Backend vẫn có thể tiếp tục sau HTTP timeout |
| “Cgroup memory cap ngăn mọi DoS” | Disk/PID/FD/network/CPU vẫn có thể bị cạn |
| “Sandbox rồi không cần authorization” | Sandbox không ngăn đọc dữ liệu ngoài tenant nếu mounted |
| “Prompt yêu cầu AI chỉ gọi tool an toàn là đủ” | Tool executor phải enforce grant độc lập |
| “Timeout event chắc chắn là attack” | Có thể do outage, regression hoặc workload hợp lệ |
| “Không có timeout alerts nghĩa healthy” | Có thể detector/metrics đang lỗi |
| “Kết quả partial có thể dùng vì file tồn tại” | Cần validate/commit policy và integrity |
| “Test có exception là đã chứng minh cleanup” | Phải quan sát actual process/resources |
| “Cứ tăng worker pool khi commands chậm” | Có thể tăng contention và exhaustion |
| “Monotonic deadline gửi qua các host luôn so sánh được” | Monotonic epochs không là hợp đồng liên máy |
| “Chỉ cần test trên laptop” | OS/container/runtime deployment có behavior khác |

Một pattern sai thường không chỉ do một API: **thiếu lifecycle ownership** khiến timeout, cleanup, retries, queue và output state không có cùng nguồn chân lý.

## 54. Câu hỏi tự kiểm tra

1. Command timeout khác HTTP client timeout ở điểm nào?
2. Vì sao command treo có thể gây DoS mà không có command injection?
3. Timeout có ngăn shell metacharacters thay đổi grammar không?
4. Một lệnh gây side effect trong 0,1 giây có thể gây hại dù timeout là 2 giây không?
5. Wall-clock timeout và CPU time limit khác nhau như thế nào?
6. Idle/no-progress timeout có giới hạn tuyệt đối về thời gian chạy không?
7. Tại sao progress log không nên là căn cứ duy nhất reset idle timer?
8. Khi nào cần startup timeout riêng với execution timeout?
9. Job deadline khác command-local deadline ra sao?
10. Làm thế nào tính remaining budget sau khi queue wait 6 giây?
11. Vì sao cần dự trù cleanup reserve trong end-to-end deadline?
12. Tại sao không cấp mỗi bước “5 giây mới” nếu request deadline tổng là 5 giây?
13. `time.monotonic()` phù hợp loại đo thời gian nào?
14. Có thể gửi monotonic timestamp giữa hai hosts và so sánh trực tiếp không?
15. `subprocess.run(timeout)` khác `Popen.wait(timeout)` khi vượt giờ thế nào?
16. Vì sao `Popen.communicate` tốt hơn `Popen.wait` khi dùng pipes?
17. `communicate` có giới hạn bộ nhớ stdout/stderr mặc định không?
18. Khi output không cần thiết, `DEVNULL` giải quyết rủi ro gì?
19. Khi cần lấy 1 MB output, nên bảo vệ bằng cơ chế nào?
20. “Kill direct child” có bao phủ grandchildren không?
21. POSIX `start_new_session=True` giúp làm gì?
22. `os.killpg` có đảm bảo kill process đã tách session không?
23. Vì sao cgroup/container supervision mạnh hơn một process-group signal đơn lẻ?
24. Windows Job Object khác `Popen.kill()` direct process như thế nào?
25. Graceful termination và forced termination khác nhau ở quyền cleanup nào?
26. Khi SIGTERM bị bỏ qua, chương trình phải làm gì?
27. Khi SIGKILL không làm process biến mất ngay, trạng thái nào cần ghi?
28. Reaping giải quyết vấn đề gì ngoài signal process?
29. Process exit có đồng nghĩa temp files/DB writes đã rollback không?
30. Python `asyncio.wait_for(proc.wait())` có tự kill OS process khi timeout không?
31. External coroutine cancellation cần cleanup process như thế nào?
32. Node `exec` khác `execFile` ở shell parsing boundary nào?
33. Node `execFile` có options `timeout` và `maxBuffer` bảo vệ gì?
34. Node `spawn` cần quan sát `exit` và `close` khác nhau ra sao?
35. Tại sao `execFileSync` có thể làm hỏng responsiveness của Node HTTP server?
36. Java `Process.waitFor(timeout)` trả `false` có nghĩa gì?
37. `destroyForcibly` của Java có tự giết mọi descendants không?
38. Go `exec.CommandContext` có bảo đảm process tree bị kill không?
39. CPU quota có chặn được tiến trình sleep/I/O hang vô hạn không?
40. Vì sao phải giới hạn memory, PID, FD, disk và network ngoài timeout?
41. Một ZIP/PDF parser có thể làm OOM trước command deadline như thế nào?
42. Cgroup, namespace, seccomp và MAC policy khác nhau ở đâu?
43. Per-tenant concurrency limit bảo vệ fairness như thế nào?
44. Queue depth limit và process concurrency limit có thể thay nhau không?
45. Vì sao retries sau timeout có thể khuếch đại DoS?
46. Queue lease/visibility timeout nhỏ hơn command duration gây rủi ro gì?
47. Fencing token và idempotency key giúp giải quyết vấn đề nào?
48. User bấm Cancel có nên dừng một durable background job trong mọi trường hợp không?
49. Timeout sau khi đã upload file có chắc provider chưa nhận không?
50. Vì sao output partial phải qua validation/quarantine trước publish?
51. Command gọi HTTP fetch cần giới hạn những phase/network policies nào?
52. Command timeout của LLM tool có thay tool authorization PEP/PDP không?
53. Việc giữ SQL/HTML-like text trong stdout có thể gây injection ở consumer nào?
54. Vì sao logs nên dùng reason category thay raw arguments?
55. Những metrics nào giúp phân biệt queue delay, runtime và cleanup failure?
56. Một timeout rate spike có thể do regression hoặc outage như thế nào?
57. Tại sao chỉ assert `TimeoutExpired` không đủ chứng minh runner an toàn?
58. Unit mock test khác OS integration/cgroup tests về độ bao phủ nào?
59. Nếu cleanup chưa xác nhận, vì sao không nên giải phóng slot và retry ngay?
60. Một hệ thống command execution an toàn cần những bằng chứng nào về **deadline, process tree, resource limits, authorization, output integrity và side effects**?

## 55. Quy trình triển khai chính sách Command timeout

### Giai đoạn 1 — Inventory và baseline

1. Liệt kê tất cả subprocess/CLI/tool executions từ HTTP endpoints, queue workers, batch jobs, scheduled tasks và LLM tools.
2. Gắn operation ID và owner; liệt kê executable/runtime/OS/container.
3. Xác định đồng thời **thời gian chạy, tài nguyên, quyền và side effects**.
4. Đo phân phối runtime p50/p95/p99 theo **input class** và workload đại diện.
5. Tìm các đường gọi không có timeout, không drain pipes, không kill/reap.
6. Kiểm converter/worker hiện tại có tài nguyên nào không được accounting.

### Giai đoạn 2 — Contract và kiểm soát

1. Chọn **hard wall deadline** theo SLO và resource exposure, có cleanup reserve.
2. Thêm fixed argv, server-owned input IDs và tenant authorization.
3. Áp concurrency/CPU/RAM/PID/FD/disk/egress limits.
4. Tách trạng thái `failed`, `timed_out`, `cancelled` và `cleanup_failed`.
5. Ràng queue leases, retries, idempotency và output publish.
6. Bảo đảm policy versioned, reviewable và không có “skip timeout if error”.

### Giai đoạn 3 — Verify

1. Unit tests truyền đúng timeout/args và parent budget.
2. Synthetic OS integration tests cho timeout/kill/reap trên Linux/Windows theo deployment.
3. Process-tree test có tối đa vài descendants, không runaway.
4. Bounded resource tests, chỉ tạo input nhỏ đủ kiểm threshold.
5. Test cleanup/partial artifacts/retries/external reconciliation.
6. Test valid near-budget inputs để không chặn sai.
7. Test privacy-safe logs và alerts; kiểm dashboard phân biệt execution vs cleanup duration.

### Giai đoạn 4 — Rollout và vận hành

1. **Shadow measurement** các would-timeout jobs nếu policy cho phép, nhưng không coi shadow là enforcement.
2. Canary một operation/tenant cohort, đo false positives và cleanup.
3. Mở rộng theo policy revision với rollback criteria.
4. Alert khi có process leak, cleanup_failed, quota overflow hoặc retry amplification.
5. Runbook điều tra theo nguyên nhân, không mặc định tăng timeout.
6. Sau converter/runtime/container upgrade, chạy lại tests trên **đúng OS và supervisor config**.

### “Definition of done” cho một operation

| Bằng chứng | Chỉ số/kiểm tra |
|---|---|
| Mục tiêu | Owner, input class, SLO và scope rõ |
| Safe invocation | Fixed executable, argv, resource ACL |
| Parent deadline | Remaining budget + cleanup reserve test |
| Timeout enforcement | Synthetic command hết hạn bị dừng đúng API |
| Process tree | Supervisor/cgroup/Job Object test |
| Resource bounds | CPU/RAM/PID/FD/disk/output/network tests |
| Output | Không publish partial/invalid artifacts |
| Retry | Lease/idempotency/reconcile test |
| Availability | Concurrency/queue fairness và p99 |
| Observability | Redacted event, policy revision, cleanup status |
| Deployment | Canary/rollback plan và OS version evidence |

**Ghi chú về phiên bản:** Timeout, signal, process grouping và stdout semantics phụ thuộc runtime/OS. Các code snippets trong bài minh họa hợp đồng chung, không bảo đảm tất cả child processes có thể bị dừng tuyệt đối trên mọi kernel/Windows version. Khi triển khai, kiểm **documentation và behavior trên version thực**, thay vì chỉ sao chép snippet.

## Kết luận

**Command timeout** là cơ chế thiết yếu để giảm việc process/lệnh bên ngoài **giữ tài nguyên quá lâu**, gây tắc worker và khuếch đại DoS. Nhưng một thuộc tính `timeout` đơn lẻ không đủ: cần phân biệt **deadline của request/job**, **CPU vs wall time**, **idle detection**, **queue wait**, **graceful vs force termination**, **reaping** và **cleanup**. Đặc biệt, **timeout ở caller không tự kill OS child**, và **kill direct child không chứng minh cả process tree đã dừng**.

Thiết kế vững phải đặt timeout trong **ngân sách tổng có monotonic elapsed accounting**, ưu tiên fixed executable/structured argv, **quyền tối thiểu và tenant authorization**, và dùng OS/container supervisor kiểm **CPU, memory, process count, FD, disk, output bytes, network egress**. Cần hạn chế concurrency, queue depth, retries và bảo đảm idempotency/reconciliation cho background jobs cũng như những side effects đã xảy ra trước khi command bị hủy.

Timeout **không sửa command injection**, cũng không thay SQL binding, LDAP/XPath construction, contextual output encoding, sandbox, API validation hoặc LLM tool authorization. Một command gây tác dụng trái quyền ngay sau khi khởi chạy vẫn là security failure dù bị timeout vài giây sau đó. Nội dung output và stored artifacts cũng là **dữ liệu cần được validate/render đúng sink**.

Trong DevSecOps, chứng cứ nên đến từ **unit tests, OS integration, process-tree/cgroup tests, bounded load, queue/retry state tests và redacted metrics**. Phân biệt **timeout detected** với **actual cancellation, process exit, cleanup và external side-effect reconciliation**; theo dõi cả false positives để không làm hỏng workload hợp lệ. Một hệ thống thành công khi **công việc nằm trong thời gian/quyền/tài nguyên đã cấp, phần vượt hạn bị thu hồi hoặc được báo rõ là cleanup chưa hoàn tất, và các job khác vẫn được phục vụ**.
