# Kiểm tra vòng đời tiến trình và xử lý ngắt

## 1. Vì sao review script phải xét cả lúc bắt đầu, đang chạy và bị dừng?

Một shell script không chỉ là danh sách lệnh thực thi tuần tự. Nó có thể tạo tiến trình con, chạy tác vụ nền, mở pipe, giữ file descriptor, tạo file tạm, nhận tín hiệu và bị hủy giữa chừng bởi người dùng, hệ điều hành, CI runner hoặc bộ điều phối dịch vụ. Script “chạy thành công” trong lần thử bình thường vẫn có thể để lại tiến trình mồ côi, tạo kết quả dở dang, không trả mã thoát đúng hoặc treo khi nhận lệnh dừng.

Ví dụ, job sao lưu giả lập có thể in `DONE` trong khi tiến trình nén vẫn chạy ở nền; tác vụ bị dừng giữa chừng có thể để lại file `result.partial`; hoặc wrapper dùng `cmd | tee log` nhưng CI chỉ thấy exit code của `tee`. Những lỗi này ít xuất hiện trong “happy path” nhưng gây hậu quả khi triển khai thật.

Bài **“Kiểm tra vòng đời tiến trình và xử lý ngắt”** thuộc chương **Đánh giá script** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Theo mục tiêu của module, người học vận dụng shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, exit codes, PATH và sự khác biệt giữa Bash với PowerShell để tự động hóa **an toàn, dễ kiểm tra**.

**Sau bài học, bạn có thể:**

1. Mô tả chính xác tiến trình cha/con, PID, process group, session, foreground job và background job.
2. Review đường chạy khởi tạo, thành công, thất bại, bị ngắt, timeout, bị đóng stdin/stdout và được shutdown bởi supervisor.
3. Phân biệt `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGPIPE` và các tín hiệu không thể bắt như `SIGKILL` trên Unix.
4. Kiểm tra việc cài `trap`, giữ nguyên exit status, chờ tiến trình con bằng `wait`, quản lý file tạm và cleanup có giới hạn.
5. Phát hiện lỗi wrapper không forward tín hiệu, background job không được reaping, timeout chỉ giết parent hoặc pipeline che lỗi.
6. So sánh cơ chế dừng của POSIX sh/Bash với PowerShell, CMD và Windows process/job model.
7. Viết test mô phỏng cancellation và failure một cách an toàn trong workspace riêng, đánh giá cả trạng thái cuối và các tác dụng phụ.

> **Phạm vi:** Các ví dụ dùng tiến trình demo, file giả lập và workspace thuộc quyền người học; không gửi tín hiệu cho PID hệ thống, không dừng dịch vụ thật, không xóa dữ liệu ngoài phạm vi. Tín hiệu và process API phụ thuộc OS/runtime: kiểm thử đúng nền tảng thay vì suy từ tên lệnh.

## 2. Vòng đời tiến trình: không phải một đường thẳng chỉ có “run → done”

Một chương trình có thể đã được tạo nhưng chưa sẵn sàng, đang chờ stdin, bị tạm dừng, bị yêu cầu kết thúc hoặc đã kết thúc nhưng vẫn cần parent thu exit status. Vòng đời cần được mô tả bằng **trạng thái và quyền sở hữu**.

```mermaid
flowchart TD
    A["Chuẩn bị config / quyền / input"] --> B["Spawn hoặc exec"]
    B --> C["Khởi tạo process"]
    C --> D["Running / waiting I/O"]
    D --> E{"Sự kiện"}
    E -->|"Hoàn thành"| F["Exit + status"]
    E -->|"Lỗi"| G["Fail + diagnostics"]
    E -->|"Interrupt / timeout"| H["Cancellation / shutdown"]
    H --> I["Ngừng nhận việc mới"]
    I --> J["Thông báo child / ngừng tác vụ"]
    J --> K["Đợi có giới hạn / cleanup"]
    F --> L["Parent wait / collect status"]
    G --> L
    K --> L
    L --> M["Postconditions + report"]
```

Sơ đồ mang tính **logic**: không phải mọi OS có các kernel states với đúng tên như trên. Ví dụ Linux còn có runnable, interruptible sleep, stopped, zombie; Windows có thread/process states và API lifecycle khác.

### 2.1. Các mốc quan trọng để review

| Mốc | Câu hỏi kiểm tra | Bằng chứng có ích |
|---|---|---|
| Trước spawn | CLI, env, cwd, PATH và quyền có đúng? | Preflight log đã lọc |
| Sau spawn | Có PID/handle? Child đã sẵn sàng hay chỉ vừa được tạo? | Readiness check, process handle |
| Đang chạy | Stdin/out/err có được drain? Có giới hạn thời gian? | Health/status, bounded logs |
| Ngừng bình thường | Exit status có được truyền đúng? | `wait`/process ExitCode |
| Nhận ngắt | Child có biết phải dừng? | Signal/cancellation test |
| Sau ngắt | File tạm, lock, process con còn tồn tại? | Postcondition + child tracking |
| Shutdown cưỡng bức | Có kế hoạch phục hồi khi cleanup không chạy? | Restart/recovery test |

### 2.2. “Process exists” không đồng nghĩa “service ready”

`kill -0 PID` trên Unix hoặc kiểm tra process object chưa exited chỉ cho biết một số thông tin liveness/quyền, **không chứng minh** ứng dụng đã sẵn sàng nhận việc. Readiness nên là một điều kiện xác minh: socket đã bind, API trả health response, output artifact hợp lệ hoặc thông điệp ready được protocol định nghĩa.

### 2.3. “Parent exit” không đồng nghĩa “mọi child exit”

Một shell có thể kết thúc trong khi child còn chạy hoặc đã được reparent. Nếu wrapper tạo một tác vụ nền nhưng không đợi, CI có thể đánh dấu job thành công trước khi output hoàn chỉnh. Review phải hỏi **ai sở hữu child và ai chịu trách nhiệm chờ, dừng, thu trạng thái**.

### 2.4. Thiết kế tình huống không hoàn hảo ngay từ đầu

Ít nhất phải có các đường đi: hoàn thành, command fail, child fail, input EOF, stdout consumer đóng sớm, Ctrl+C, TERM từ CI/supervisor, timeout, thiếu quyền, và forced shutdown. Không phải mọi chương trình cần hỗ trợ mọi tín hiệu, nhưng cần có **contract và giới hạn đã công bố**.

## 3. Process, job, process group và session khác nhau thế nào?

Trên Unix, **process** là một đơn vị thực thi có PID; **parent process** tạo child; **process group** gom các process để terminal và signal API có thể tác động theo nhóm; **session** liên quan job control và controlling terminal. Shell **job** là khái niệm do shell quản lý, có thể là một pipeline gồm nhiều process, không đồng nhất với một PID.

### 3.1. Các định danh không được nhầm

| Định danh | Ý nghĩa điển hình | Cảnh báo |
|---|---|---|
| PID | Một process | Có thể tái sử dụng sau khi process kết thúc |
| PPID | Parent process ID | Có thể đổi khi parent exit/reparent |
| PGID | Process group ID (Unix) | Một group có thể chứa nhiều process |
| SID | Session ID (Unix) | Không phải user session ứng dụng |
| Job ID, như `%1` | Shell job-control identifier | Không phải OS-global PID |
| Process handle (Windows) | Tham chiếu tới process object | Có vòng đời/đóng handle riêng |
| Windows Job Object | Nhóm process do kernel quản lý | Không tương đương shell job Unix |

### 3.2. Foreground và background jobs

```sh
# Ví dụ với một script demo an toàn trong workspace riêng.
sh ./demo-worker.sh            # foreground
sh ./demo-worker.sh &          # background trong shell hiện tại
child_pid=$!
wait "$child_pid"              # đợi child cụ thể
```

`$!` thường cho PID của asynchronous job vừa khởi tạo. Với **pipeline chạy nền**, ý nghĩa PID/job có khác và không tự đại diện mọi child trong pipeline. `wait PID` chỉ hoạt động theo quy tắc child/job mà shell quản lý, không phải API đợi mọi PID hệ thống.

### 3.3. PID reuse và rủi ro gửi tín hiệu nhầm

Một PID chỉ là một số, không phải quyền sở hữu vĩnh viễn. Sau khi process kết thúc, hệ thống có thể cấp lại PID đó cho process khác. Script không nên lưu PID trong file rồi vô điều kiện chạy `kill -9 "$(cat pidfile)"` ở lần khởi động khác. Nếu cần quản lý process kéo dài, dùng process handle, PID cùng start time/identity, supervisor hoặc cơ chế lock/ownership đã thiết kế.

### 3.4. Quan sát cây process mà không thay đổi hệ thống

```sh
# Lệnh quan sát; fields/options thay đổi giữa Linux/BSD:
ps -o pid,ppid,pgid,sid,stat,command -p "$child_pid"
```

Trong Linux có thể dùng `ps` hoặc `/proc` để quan sát; trên macOS/BSD flags có thể khác. Không suy một dấu `Z` (zombie) hay `T` (stopped) là ứng dụng vẫn đang xử lý công việc; trạng thái phải được giải thích theo hệ điều hành.

## 4. Contract để review vòng đời tiến trình

Trước khi xem source, yêu cầu chủ sở hữu script trả lời:

- **Ai khởi động?** User terminal, cron, CI, systemd, Kubernetes, Task Scheduler, SSH, container entrypoint?
- **Ai được phép dừng?** Ctrl+C, parent, supervisor, timeout watchdog, admin, OS shutdown?
- **Script có tạo child?** Số lượng tối đa? Chờ từng child thế nào? Có grandchildren?
- **Điều kiện thành công?** Chỉ exit 0 hay còn kiểm tra output, file, network state, tính toàn vẹn?
- **Graceful shutdown:** Khi nhận yêu cầu dừng, có ngừng nhận việc mới, flush/checkpoint, release resources?
- **Thời hạn dừng:** Nếu child không phản hồi, ai quyết định escalate? Có giới hạn thời gian?
- **Dữ liệu dở dang:** Có đánh dấu `.partial`, atomic publish, idempotency hoặc phục hồi không?
- **Thông báo lỗi:** stdout/stderr/exit code và logs có rõ mà không làm lộ secrets?

### 4.1. Ví dụ contract cho một batch job

```text
Job: synthetic-report-generator
Input: fixture CSV trong workspace test mới
Run mode: noninteractive, one job at a time
Children: một worker process do script khởi tạo
Normal completion: worker exit 0 + output schema hợp lệ
Worker failure: wrapper exit nonzero + không publish report
Cancellation: ngừng công việc, yêu cầu child kết thúc,
              bounded wait, giữ artifact dở ở trạng thái riêng
Forced kill: recovery ở lần chạy sau, không dựa vào trap
Scope: không tác động process/file ngoài workspace
```

Các điều khoản trên là **thiết kế minh họa**, không phải cơ chế kernel tự thực thi. Review cần yêu cầu test chứng minh từng điều kiện.

### 4.2. Định nghĩa độ ưu tiên kết quả

Nếu child vừa trả exit 2, đúng lúc wrapper nhận TERM, báo cáo thành công/thất bại/canceled nào? Contract phải quy định **precedence**. Một cách phổ biến: cancellation được ghi như một trạng thái riêng, lỗi worker thực tế được giữ ở diagnostic channel, không tự chuyển mọi tình huống thành exit 0.

### 4.3. Tránh nhầm giữa yêu cầu dừng và hoàn tất dừng

Gửi signal hoặc gọi cancellation API chỉ là **request**. Process có thể chưa dừng, có thể ignore/handle chậm, hoặc đang block. Bằng chứng hoàn tất là process đã exited, status đã được thu, resources hậu kiểm và không còn child cần sở hữu.

## 5. Review cách tạo và thay thế process: exec, source, background và pipeline

Một dòng shell có thể chạy trong process hiện tại, tạo process con hoặc thay thế hẳn shell. Review không thể chỉ đếm số lệnh trong source.

### 5.1. Exec thay shell hiện tại bằng executable

```sh
#!/bin/sh
set -eu
config=$1
exec /usr/local/bin/report-worker --config "$config"
```

Nếu `exec` thành công, process image của shell được thay bằng worker. PID thường giữ nguyên và supervisor nhìn thấy worker trực tiếp. **Lưu ý:** sau `exec` thành công, các shell commands và EXIT trap của wrapper **không còn cơ hội chạy**. Không dùng mẫu này nếu shell còn trách nhiệm hậu xử lý bắt buộc.

Exec là lựa chọn tốt cho một container entrypoint đơn giản khi worker tự quản lý graceful shutdown và không có cleanup phụ thuộc shell.

### 5.2. Foreground worker và truyền exit code

```sh
./report-worker --input "$input"
status=$?
printf 'worker exit=%s\n' "$status" >&2
exit "$status"
```

Shell gọi executable và đợi nó; wrapper vẫn tồn tại để ghi status/hậu kiểm. Nếu signal tới **chỉ shell PID** mà không tới worker, cần forward/cancellation. Ctrl+C từ controlling terminal có thể tác động cả foreground process group, còn supervisor thường gửi signal tới một PID đơn lẻ.

### 5.3. Dot/source không tạo child độc lập

```sh
. ./library.sh
```

POSIX dot command chạy nội dung trong **shell hiện tại**: thay biến, trap, cwd và có thể `exit` cả caller. Trong Bash, `source` tương đương dot. Review thư viện shell cần chú ý việc ghi đè trap của caller hoặc tạo background job không có owner.

### 5.4. Background không tự bảo đảm job thành công

```sh
./generate-demo.sh &
child=$!

if wait "$child"; then
    printf 'worker succeeded\n'
else
    rc=$?
    printf 'worker failed, status=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Nếu thiếu `wait`, wrapper có thể kết thúc sớm. Đọc `$?` ngay sau `&` thường chỉ là status **khởi chạy asynchronous list**, không phải kết quả xử lý cuối của child.

### 5.5. Pipeline có thể chứa nhiều process

```sh
producer "$input" | transformer | consumer
```

Trên POSIX sh, pipeline exit status thường là của command cuối; stage trước lỗi có thể bị che. Bash có `set -o pipefail` (không portable cho mọi POSIX sh) và `PIPESTATUS` để xem các stage **ngay sau pipeline**. Review phải quyết định stage nào làm job thất bại và liệu output có thể bị publish khi upstream error.

### 5.6. Subshell không phải service supervisor

```sh
( cd "$workspace" && ./demo-worker )
```

Nhóm trong `(...)` chạy trong subshell environment; thay đổi biến/cwd trong nhóm không truyền về parent theo cách thông thường. Nếu nhóm tạo grandchildren, vẫn cần review ownership và shutdown.

## 6. Review khởi tạo process: môi trường kế thừa, I/O và readiness

Một child có thể kế thừa environment (theo quy tắc export), cwd, file descriptors/handles, signal dispositions và quyền. Script dễ thất bại trong CI dù chạy được trong terminal tác giả.

### 6.1. Checklist trước spawn

| Thuộc tính | Lỗi thường thấy | Hành động review |
|---|---|---|
| Executable | PATH chọn binary khác | Xác minh version/path hoặc absolute executable |
| CWD | Relative path sai | Xác định cwd hoặc truyền workdir |
| Environment | Phụ thuộc profile/alias | Khởi tạo config tường minh |
| Identity | Local admin khác CI service user | Test bằng identity đích |
| Stdin | Child chờ prompt vô hạn | Chọn EOF/redirect hoặc chế độ noninteractive |
| Stdout/stderr | Parent không đọc pipe | Drain cả hai, giới hạn logs |
| File descriptors | Child giữ pipe/lock của parent | Đóng handles không cần |
| Limits | Spawn quá nhiều processes | Có concurrency/resource/timeout policy |

### 6.2. Spawn thành công chưa có nghĩa service ready

```sh
./demo-server --port 8081 &
server_pid=$!
```

`$!` cho PID của asynchronous job theo shell, **không chứng minh** server đã bind port, load config xong hoặc sẵn sàng nhận request. Readiness cần protocol: health endpoint, readiness file có semantics rõ hoặc thông điệp có cấu trúc từ worker, cùng deadline. Tránh `sleep 2` rồi mặc định ready.

### 6.3. Tránh deadlock khi stdout/stderr pipe đầy

Parent tạo child và redirect stdout, stderr vào pipes nhưng chỉ đọc stdout có thể khiến child bị block khi stderr buffer đầy. Trong .NET, Python hoặc PowerShell host API, dùng `communicate`, `ReadToEndAsync` đồng thời hoặc redirect log có bounded storage. Review phải biết ai đọc và đóng từng stream.

### 6.4. Child không nên kế thừa secret/handle không cần

Nếu parent có token trong environment, child có thể kế thừa theo runtime. Worker không cần token nên nhận environment allowlist và file descriptors tối thiểu. Không dump `env` hoặc đưa credentials vào argv/log.

### 6.5. PowerShell khởi tạo process

```powershell
$process = Start-Process -FilePath $workerExe `
    -ArgumentList @('--mode', 'demo') `
    -PassThru
$process.Id
```

`Start-Process` tạo process; `-PassThru` trả process object. Worker có thể chưa ready. Với arguments phức tạp, `Start-Process -ArgumentList` có quoting/serialization semantics riêng; không suy rằng mọi array đều được child nhận đúng. Test bằng argv probe hoặc .NET `ProcessStartInfo.ArgumentList` khi runtime hỗ trợ.

### 6.6. Cách review những chương trình tự daemonize

Một chương trình có thể fork rồi parent thoát trong khi daemon tiếp tục chạy. PID `$!` của wrapper có thể trỏ tới tiến trình trung gian đã kết thúc, không phải daemon cuối. Cần prefer **foreground mode** dưới supervisor hoặc dùng service manager quản lý PID/readiness đúng cách, thay vì đoán PID bằng tìm kiếm tên process.

## 7. Unix signals: tín hiệu tới đâu và process phản ứng thế nào?

Signal là cơ chế OS thông báo sự kiện bất đồng bộ. Process có thể bắt, ignore hoặc nhận default action tùy signal, mask, disposition, shell/job control và runtime.

### 7.1. Những tín hiệu cần review

| Signal | Sự kiện thường gặp | Điểm kiểm tra |
|---|---|---|
| `SIGINT` | Ctrl+C từ terminal tới foreground process group | Parent và child có nhận? Có clean exit? |
| `SIGTERM` | Supervisor/CI/container yêu cầu dừng | Graceful shutdown và bounded wait? |
| `SIGHUP` | Terminal/session thay đổi hoặc yêu cầu reload theo ứng dụng | Hợp đồng đúng launch context? |
| `SIGPIPE` | Ghi pipe khi reader đóng | Không báo success giả khi output bị cắt? |
| `SIGCHLD` | Child đổi trạng thái | Có reaping/wait để thu exit status? |
| `SIGKILL` | Forced termination | Không thể catch, ignore hoặc cleanup trong process |
| `SIGSTOP` | Forced stop | Không thể catch, ignore hoặc tự resume |

Các signal không ánh xạ một-một sang Windows console events hoặc Windows Job Objects. Không dùng số signal hard-coded nếu portability là mục tiêu.

### 7.2. Ctrl+C gửi signal tới group trong terminal Unix

Khi người dùng nhấn Ctrl+C với job control, terminal thường gửi `SIGINT` tới **foreground process group**. Nhiều process trong pipeline có thể nhận signal trực tiếp. Trong khi đó:

```sh
# Chỉ sử dụng với child demo mà test vừa tạo:
kill -TERM "$child_pid"
```

gửi TERM tới **một PID**, không tự lan tới toàn bộ descendants. Bởi vậy test Ctrl+C thủ công không thay thế test supervisor gửi SIGTERM tới PID của wrapper.

### 7.3. Signal đã gửi không có nghĩa process đã thoát

```sh
kill -TERM "$child_pid"
wait "$child_pid"
```

`kill` gửi yêu cầu theo API; child có thể cleanup, trì hoãn hoặc ignore. `wait` đồng bộ với child do shell quản lý và thu status. Nếu child không hợp tác, `wait` vô hạn sẽ làm shutdown treo; phải có timeout/escalation ở tầng phù hợp.

### 7.4. Quy ước exit status khi bị signal

Nhiều shell Unix biểu diễn status của command bị signal kết thúc bằng số lớn hơn 128 (thường theo `128 + signal_number`), nên thường thấy 130 cho INT và 143 cho TERM. Đây **không phải một mapping bất biến cho mọi OS/launcher**. Script dùng `exit 130` theo contract riêng cũng không chứng minh nó thật sự bị kernel giết bởi SIGINT.

### 7.5. SIGKILL không phải graceful shutdown

`SIGKILL` không thể bị catch, ignore hoặc block. Process không có dịp chạy EXIT trap, finally hoặc flush dữ liệu khi nhận forced kill. Dùng nó chỉ như bước escalation do supervisor quyết định sau grace period, với recovery bên ngoài process. Không khuyên script gửi `kill -9` tới PID tùy ý hoặc lấy từ pidfile không xác minh.

### 7.6. SIGPIPE và consumer đóng sớm

Nếu `producer | head -n 1` làm `head` thoát sau một dòng, producer có thể gặp SIGPIPE hoặc lỗi ghi EPIPE. Đây có thể là kết thúc hợp lệ của một pipeline giới hạn output, hoặc là dữ liệu bị mất nếu contract phải xuất toàn bộ. Review cần phân biệt các tình huống thay vì vô điều kiện biến mọi nonzero thành success.

## 8. Trap trong POSIX sh và Bash: đường đi dừng và giữ status

`trap` giúp chạy handler khi nhận signal hoặc khi shell exit theo điều kiện cụ thể; nó không phải bảo đảm finally tuyệt đối.

### 8.1. Trap EXIT cơ bản để ghi trạng thái

```sh
#!/bin/sh
on_exit() {
    rc=$?
    printf 'script exiting with status=%s\n' "$rc" >&2
}
trap 'on_exit' 0

./demo-job
```

Trong POSIX shell, `trap ... 0` chỉ định action khi shell exit; Bash còn hỗ trợ `EXIT`. `$?` ở đầu handler chứa status ngay trước lúc handler chạy, nhưng các commands khác trong handler có thể thay nó. Capture ngay vào `rc`.

### 8.2. Giữ exit status của lệnh chính

```sh
#!/bin/sh
set -u

clean_exit() {
    rc=$?
    trap - 0
    printf 'cleanup called; original status=%s\n' "$rc" >&2
    exit "$rc"
}
trap 'clean_exit' 0

./demo-job
```

Mẫu không tự làm biến một job thất bại thành success. Khi cleanup thật cần xóa file, chỉ thao tác trên **những file tạm có ownership rõ**; nếu cleanup lỗi thì contract phải quy định trạng thái cuối nào được ưu tiên.

### 8.3. Signal handler nên có đường đi riêng

```sh
#!/bin/sh
on_int() {
    trap - INT TERM
    printf 'cancelled by interrupt\n' >&2
    exit 130
}
on_term() {
    trap - INT TERM
    printf 'termination requested\n' >&2
    exit 143
}
trap 'on_int' INT
trap 'on_term' TERM
```

Các giá trị 130/143 là **convention minh họa**, không phải bằng chứng kernel exit do signal. Ví dụ chỉ phản ứng trong shell, **chưa forward** cho child đang chạy; nếu wrapper sở hữu child, phải review thêm cancellation và `wait`.

### 8.4. Trap handler không chạy tức thời trong mọi tình huống

Khi shell đang chờ một foreground command, handler có thể được trì hoãn tới lúc wait/command hoàn tất; hành vi phụ thuộc shell và cách signal được nhận. Với `wait` builtin bị signal interrupt, shell có thể trả nonzero và chạy trap, trong khi child vẫn chạy. Test thực tế trên shell/version đích là cần thiết.

### 8.5. Trap không chạy trong những trường hợp nào?

- Process nhận SIGKILL hoặc kernel/hệ thống mất nguồn.
- Runtime bị crash hoặc bị dừng theo cơ chế không cho chạy handler.
- Shell bị thay thành executable khác bằng `exec` thành công.
- Signal đã bị ignore khi shell khởi động và không thể được trap lại theo một số quy tắc shell.
- Một số shell/subshell/command substitution contexts reset hoặc điều chỉnh trap dispositions.

Do đó output dở dang phải có recovery strategy, không chỉ hy vọng trap luôn thực thi.

### 8.6. Tránh handler tái nhập hoặc tự bẫy lại

Handler có thể nhận thêm TERM khi đang dọn. Dùng state/disable trap phù hợp, tránh lặp cleanup và không thực hiện operations nặng/khó dự đoán bên trong signal handler nếu runtime không bảo đảm. Với Bash, callback shell trap không phải POSIX async-signal handler trực tiếp, nhưng vẫn có vấn đề reentrancy/lifecycle đáng review.

## 9. Mẫu Bash wrapper: sở hữu một child và truyền yêu cầu dừng

Ví dụ dưới đây là **mẫu giảng dạy** cho một script sở hữu **một direct child**. Worker giả định hỗ trợ SIGTERM để kết thúc. Script không đụng process khác, không dùng PID file hay `kill` theo tên tiến trình.

### 9.1. Nội dung `run-owned-worker.sh`

```bash
#!/usr/bin/env bash
set -u

worker_pid=''

request_stop() {
    local code=$1
    trap - INT TERM
    if [[ -n $worker_pid ]]; then
        # Chỉ gửi tới PID của direct child do wrapper vừa tạo.
        kill -TERM "$worker_pid" 2>/dev/null || :
    fi
    exit "$code"
}

on_exit() {
    local rc=$?
    trap - EXIT INT TERM
    if [[ -n $worker_pid ]]; then
        kill -TERM "$worker_pid" 2>/dev/null || :
        wait "$worker_pid" 2>/dev/null || :
    fi
    exit "$rc"
}

trap 'request_stop 130' INT
trap 'request_stop 143' TERM
trap 'on_exit' EXIT

if [[ $# -ne 1 ]]; then
    printf 'Usage: %s WORKER_EXECUTABLE\n' "$0" >&2
    exit 64
fi

worker=$1
if [[ ! -f $worker || ! -x $worker ]]; then
    printf 'ERROR: worker path is not executable\n' >&2
    exit 69
fi

"$worker" &
worker_pid=$!

if wait "$worker_pid"; then
    worker_pid=''
    printf 'worker finished successfully\n'
    exit 0
else
    rc=$?
    worker_pid=''
    printf 'worker failed, status=%s\n' "$rc" >&2
    exit "$rc"
fi
```

**Điều mẫu thực hiện:** không chạy worker trước khi validate path; lưu trực tiếp PID child; `wait` thu status trong happy/failure path; TERM/INT dẫn tới request stop; EXIT handler giữ status ban đầu và cố join child. Không gửi `kill` tới arbitrary PID.

**Giới hạn quan trọng:** đây không phải full production supervisor. Signal có thể đến giữa spawn và gán `worker_pid`, hoặc ngay sau wait trước khi clear biến; worker có thể tạo grandchildren không chịu TERM theo parent PID; child có thể ignore TERM khiến `wait` không có deadline; một PID có thể được tái sử dụng trong những điều kiện race phức tạp. Nếu cần bảo đảm mạnh hơn, hãy dùng supervisor/OS process handles, process groups hoặc cgroups/Job Objects được quản lý đúng.

### 9.2. Vì sao không `kill -TERM -$$`?

Một negative PID trên Unix có ý nghĩa gửi signal theo **process group**, không phải “giết tất cả children của PID”. `$$` là PID shell, **không bắt buộc bằng PGID**; một group có thể chứa những process không thuộc phạm vi job. Đừng dùng `kill -TERM -- -$$` hay `kill 0` trong ví dụ copy-paste chung: có thể ảnh hưởng terminal/session hoặc sibling jobs.

### 9.3. Đợi child sau request dừng không phải lựa chọn duy nhất

Một wrapper có thể:

- Forward TERM và `wait` nếu child có bounded graceful shutdown theo contract.
- Giao timeout/escalation cho supervisor bên ngoài, tránh tự viết timer phức tạp dễ race.
- Dùng process group/cgroup/Windows Job Object được cô lập khi job có nhiều descendants.

Chọn một cách và test end-to-end; không ghép nhiều tầng cùng gửi SIGKILL mà không biết ai sở hữu lifecycle.

### 9.4. Nếu child tự kết thúc bằng SIGINT

Khi user Ctrl+C ở foreground process group, shell và child có thể cùng nhận INT. Wrapper không nên giả định mọi signal từ terminal đều chỉ tới shell và phải forward thêm INT. Truyền lại TERM trong handler là ví dụ cancellation policy; việc này có thể làm child nhận hai signals khác nhau. Production design cần tránh duplicate/contradictory shutdown requests.

## 10. Một mẫu POSIX sh nhỏ: xử lý exit status và dọn file demo

POSIX sh không có Bash arrays, `[[...]]`, `local` hay `wait -n` portable. Khi script chỉ chạy một external worker foreground, một wrapper đơn giản có thể đáng tin hơn hệ thống bẫy tín hiệu phức tạp.

```sh
#!/bin/sh
set -u

: "${DEMO_OUTPUT:?set DEMO_OUTPUT to a dedicated test file path}"

on_exit() {
    rc=$?
    trap - 0
    # Chỉ xóa tệp partial đã được chính test tạo.
    if [ -f "$DEMO_OUTPUT.partial" ]; then
        rm -f "$DEMO_OUTPUT.partial" || :
    fi
    exit "$rc"
}
trap 'on_exit' 0

if ./demo-generator > "$DEMO_OUTPUT.partial"; then
    :
else
    rc=$?
    printf 'ERROR: generator failed: %s\n' "$rc" >&2
    exit "$rc"
fi

# Đây là ví dụ local single-writer, KHÔNG phải no-overwrite bảo vệ race.
mv "$DEMO_OUTPUT.partial" "$DEMO_OUTPUT" || exit 73
trap - 0
exit 0
```

**Giả định bắt buộc:** `DEMO_OUTPUT` do người học/trình chạy test cấp, nằm trong workspace mới của mình, không có actor khác thay path, không phải symlink và đã được phép ghi. Không chạy với tên file do nguồn không đáng tin tùy ý. `mv` có thể overwrite destination, nên một ứng dụng đòi hỏi no-overwrite/atomic publish thực sự phải dùng filesystem API thích hợp, exclusive create hoặc rename no-replace theo OS.

Mẫu nhấn mạnh **chỉ dọn tệp partial thuộc job**; không dùng `rm -rf` theo `$HOME`, cwd hay argument chưa xác minh. Tuy nhiên khi bị SIGKILL, `trap 0` sẽ không chạy; hệ thống thực cần strategy phát hiện/dọn partial file trong lần chạy sau.

### 10.1. Vì sao `set -e` không thay thế error handling?

POSIX/Bash `set -e` (errexit) có ngoại lệ phụ thuộc cú pháp: command trong điều kiện `if`, `while`, pipeline và các compound contexts có thể không làm shell exit như người mới kỳ vọng. Để review command quan trọng, dùng `if command; then ... else rc=$? ... fi` hoặc explicit status check.

### 10.2. Vì sao không dùng `trap 'exit 0' TERM`?

Một script nhận TERM rồi exit 0 thường khiến CI/supervisor tin job đã thành công dù output chưa hoàn tất. Cancellation nên có status và diagnostics riêng theo contract. Nếu policy cố ý coi stop bình thường là success (ví dụ service được yêu cầu shutdown sau khi phục vụ), phải gắn với **service lifecycle**, không áp chung cho batch report.

## 11. Chờ child và thu kết quả: wait, reaping, zombie và trạng thái không đồng bộ

Review vòng đời phải xác định ai đợi mỗi child. Trên Unix, khi child exit, kernel giữ một ít trạng thái cho parent thu bằng họ API `wait`; child đã kết thúc nhưng chưa được reaped có thể hiện là **zombie**. Zombie không đang chạy công việc và không tiêu thụ CPU bình thường như process sống, nhưng vẫn chiếm PID/process-table entry cho đến khi được thu.

### 11.1. `wait` không phải “đợi PID bất kỳ”

```sh
demo-worker &
pid=$!
wait "$pid"
rc=$?
```

POSIX `wait` áp dụng cho asynchronous jobs/children do shell hiện tại biết; nó không đợi một PID hoàn toàn không liên quan. Sau khi status đã được thu, gọi wait lại không tự tái hiện exit code. Với scripts cần chờ child có thời hạn, dùng thiết kế deadline/supervisor thích hợp.

### 11.2. Đợi nhiều child và giữ lỗi đầu tiên

```sh
worker-a &
pid_a=$!
worker-b &
pid_b=$!

rc=0
if wait "$pid_a"; then
    :
else
    rc=$?
fi
if wait "$pid_b"; then
    :
else
    second_rc=$?
    if [ "$rc" -eq 0 ]; then rc=$second_rc; fi
fi
exit "$rc"
```

Mẫu không dùng `wait` không đối số rồi mặc định biết status từng child: `wait` không đối số thường đợi mọi asynchronous jobs đã biết nhưng status trả về không là bảng kết quả. Muốn báo lỗi theo worker, lưu PID/handle và join từng child.

### 11.3. Bash `wait -n` và `wait -p` là tính năng theo phiên bản

Bash hiện đại có `wait -n` để đợi một job bất kỳ hoàn thành và `wait -p VARNAME` để biết identifier liên quan trong các phiên bản hỗ trợ. Nhưng POSIX sh và Bash phiên bản cũ có semantics/options khác. Nếu script cam kết POSIX portability, không dùng extension như thể portable.

### 11.4. Signal tới parent trong lúc `wait`

`wait` có thể bị signal interrupt và trả nonzero, trong khi child **chưa exit**. Vì vậy khi bắt TERM/INT, script phải quyết định forward/đợi cleanup; không coi mọi nonzero từ `wait` là status thực tế cuối của child. Chính tình huống này cần test.

### 11.5. Zombie không sửa bằng cách gửi kill

Zombie là process **đã kết thúc**. Gửi SIGKILL cho zombie không giải quyết việc parent chưa thu exit status. Cần sửa logic parent wait/reap, hoặc dùng init/supervisor phù hợp để quản lý orphaned children.

### 11.6. Khi parent chết trước child

Trên Unix, child còn sống có thể được reparent tới init hoặc một subreaper phù hợp. Không suy child tự dừng theo parent. Trong container, thiếu init/reaper và forwarding có thể làm tích tụ zombie hoặc khiến service không shutdown đúng; dùng `exec`, init wrapper hoặc supervisor được cấu hình đúng với workload.

## 12. Process group, descendant tree và giới hạn của “kill parent”

Khi job tạo grandchildren, terminate trực tiếp một child không nhất thiết terminate cả cây. Script có thể gọi shell wrapper, wrapper tạo worker riêng rồi thoát; job vẫn giữ file hoặc port.

### 12.1. Một PID không đại diện một cây process

```text
CI runner
└─ shell wrapper (PID A)
   ├─ worker (PID B)
   │  └─ helper (PID C)
   └─ logger (PID D)
```

Gửi TERM tới A chỉ chọn process A. Không có cam kết kernel rằng B, C, D sẽ nhận cùng signal. Một số supervisor gửi tới process group/cgroup/container và có thể dọn toàn bộ descendants; đó là **hành vi của supervisor**, không của lệnh `kill PID` đơn lẻ.

### 12.2. Process group cần được tạo và sở hữu trước khi signal

Nếu hệ thống quyết định dừng cả process group, phải tạo **group riêng cho job**, lưu PGID một cách đáng tin, xác minh không chứa unrelated processes và dùng signal API đúng. Không dùng `kill 0` hoặc `kill -TERM -- -$$` làm snippet chung: có thể ảnh hưởng foreground shell, terminal hoặc process không thuộc tác vụ.

### 12.3. Subreaper và init trong container

Container có một process PID 1 trong PID namespace; nếu shell wrapper làm PID 1 nhưng không forward signals/reap orphaned children, shutdown có thể lỗi. Linux PID 1 còn có một số quy tắc mặc định về signal handling khác process bình thường. Giải pháp phổ biến là:

- Chạy executable thực bằng `exec` khi không cần wrapper cleanup.
- Dùng một init process nhỏ hoặc supervisor có signal forwarding/reaping phù hợp.
- Tránh để service tự daemonize bên trong container nếu supervisor cần theo dõi lifecycle.

Với Kubernetes, supervisor có thể gửi TERM tới process chính của container rồi forced kill sau termination grace period. Hooks và signal handling phải được test cùng entrypoint/image thực, không dựa vào giả định rằng Bash trap trên laptop tương đương.

### 12.4. Dùng tree cleanup theo nền tảng, không tự quét tên

Không dùng `pkill -f report-worker` như chiến lược cleanup mặc định: pattern có thể match unrelated processes. Windows có Job Objects, process handles và một số API terminate tree; Linux có cgroups/process groups và supervisor APIs. Chọn cơ chế sở hữu đúng scope thay vì khớp tên command line.

### 12.5. Process còn sống chưa chắc đang làm việc

Child có thể stopped, blocked I/O, chờ lock hoặc deadlocked. Một test chỉ kiểm tra PID tồn tại không đủ. Thiết kế heartbeat/progress metric hoặc output readiness/hậu điều kiện cho workload cần bảo đảm tiến triển.

## 13. Timeout và escalation: ai sở hữu đồng hồ và giới hạn dừng?

Timeout là một **chính sách** chứ không đơn thuần là chạy lệnh có chữ timeout. Cần định nghĩa:

1. **Startup timeout:** chờ child trở nên ready bao lâu?
2. **Execution timeout:** toàn bộ job có deadline bao lâu?
3. **Graceful shutdown period:** sau TERM/cancel còn cho bao nhiêu thời gian?
4. **Forced termination:** ai được phép escalate, có cơ chế kill tree/Job Object/cgroup không?
5. **Post-timeout recovery:** output dở dang/lock/process descendants xử lý sao?

### 13.1. Ví dụ policy theo giai đoạn

```text
Start -> wait readiness (bounded)
Run   -> operation deadline
TERM  -> stop accepting new work
Grace -> flush/checkpoint + release resources
Join  -> process exited? collect status
Force -> supervisor policy if grace exceeded
Audit -> mark canceled/timeout, no false success
```

Đây là lifecycle **khái niệm**. Các timeout thực tế phải được chọn theo workload/SLO và runtime; không tự lấy một con số “phổ thông” cho mọi tác vụ.

### 13.2. GNU `timeout` không phải POSIX portable

```sh
# Chỉ dùng với job demo và GNU coreutils timeout đã được xác minh:
timeout --signal=TERM --kill-after=2s 10s ./demo-worker
```

GNU `timeout` có các codes và options đặc thù, ví dụ 124 cho timeout theo mặc định trong nhiều tình huống; `--preserve-status` đổi cách trả status. Nó không có sẵn mặc định trên mọi macOS/BSD/BusyBox. Nếu dùng, review tool version, signal policy, process-group semantics và exit status, đặc biệt khi child tạo descendants.

### 13.3. Vì sao shell `sleep 5; kill PID` không phải timer đáng tin?

Một timer process riêng có race: worker có thể đã exit và PID đã được dùng lại, timer có thể tiếp tục sau khi job hoàn thành, hoặc chỉ kill một PID trong khi grandchildren còn sống. Nếu tự viết watchdog, phải quản lý chính xác PID/handle, cancellation của timer và đồng bộ completion. Ưu tiên API timeout của runner/supervisor/process library.

### 13.4. Deadline và cancel có thể tới gần nhau

Khi job vừa finish ngay lúc timeout firing, cần quy tắc phân xử. Không cho hai handlers cùng xóa/công bố output. Dùng state transition có owner rõ: `running -> finishing -> completed` hoặc `running -> canceling -> canceled`, với kiểm tra đã commit output hay chưa.

### 13.5. Không thể bảo đảm cleanup sau forced kill

Timeout mạnh có thể kết thúc process khi đang ghi file. Vì vậy report nên được viết vào file tạm, validate, rồi công bố theo atomic/consistent operation phù hợp OS. Khi chạy lại, job có thể nhận biết `.partial` và dọn theo ownership/TTL. Không dựa tuyệt đối vào signal handler để tránh corrupt output.

## 14. Exit status, pipeline và báo cáo trạng thái sau ngắt

Một script dễ in “done” nhưng trả status sai. Review phải truy dấu **status từ process gốc tới caller**, bao gồm wrapper, pipeline, background job, traps và logger.

### 14.1. Trường hợp trả kết quả cần phân biệt

| Kịch bản | Trạng thái ứng dụng | Caller cần biết |
|---|---|---|
| Worker hoàn thành, output hợp lệ | Success | `exit 0` |
| Worker trả nonzero | Failure | Giữ code hoặc map có chủ đích |
| Input/permission lỗi | Validation failure | Nonzero + diagnostic |
| Ctrl+C | Interrupted | Nonzero theo contract |
| TERM từ supervisor | Canceled/shutdown | Code hoặc trạng thái riêng |
| Timeout | Timed out | Không tự đánh dấu success |
| Producer fail, consumer pass | Upstream failure | Chặn output nếu cần |
| File output ghi xong nhưng schema sai | Invalid | Không publish artifact |

### 14.2. Capture status ngay khi có thể

```sh
./worker "$input"
rc=$?
printf 'worker-status=%s\n' "$rc" >&2
exit "$rc"
```

`$?` phản ánh command/pipeline vừa hoàn tất; `printf` sau nó sẽ thay status. Nếu dùng `set -e`, command nonzero có thể làm shell exit trước `rc=$?`; khi đó dùng `if ./worker; then ... else rc=$? ... fi`.

### 14.3. Bash pipeline status và `PIPESTATUS`

```bash
set +e
producer | transformer | consumer
statuses=("${PIPESTATUS[@]}")
printf 'stages: %s\n' "${statuses[*]}"
```

`PIPESTATUS` lưu status các commands trong pipeline trước đó. **Phải chụp ngay**, vì cả một command đơn cũng có thể cập nhật mảng này. `pipefail` làm pipeline nonzero nếu stage lỗi theo quy tắc Bash, nhưng vẫn cần biết stage nào lỗi.

### 14.4. `tee` thành công không chứng minh producer thành công

```sh
# Anti-pattern nếu cần status producer:
./worker "$input" | tee report.log
echo "pipeline done"
```

POSIX sh thường lấy status stage cuối. Nếu `tee` trả 0 nhưng worker crash, CI có thể xanh. Có thể redirect output ra file tạm và thu code worker riêng, hoặc Bash `pipefail` khi runtime hỗ trợ, rồi kiểm tra report schema.

### 14.5. Không để EXIT trap thay exit code vô tình

```sh
cleanup() {
    rc=$?
    printf 'cleanup after status=%s\n' "$rc" >&2
    exit "$rc"
}
trap 'cleanup' 0
```

Nếu cleanup hỏng (ví dụ không giải phóng lock), contract phải nêu status nào ưu tiên: lỗi job gốc hay lỗi cleanup. Đừng im lặng đổi status thành 0, cũng không che root cause vì `rm` trả nonzero.

### 14.6. Xuất success chỉ sau hậu kiểm

```text
worker exit 0
      |
validate artifact schema/checksum
      |
check owned child processes exited
      |
publish output
      |
report success
```

Exit 0 chưa đủ nếu report bị cắt hoặc output thiếu dữ liệu. Với side effects từ xa, còn cần xác minh trạng thái phía đích.

## 15. File tạm, locks, output và cleanup sau ngắt

Review vòng đời không kết thúc ở PID. Tiến trình còn sở hữu file descriptors, locks, sockets, temporary outputs, network requests và công việc chưa xác nhận.

### 15.1. Dọn đúng tài nguyên thuộc job

| Tài nguyên | Phải kiểm tra khi ngắt | Cần tránh |
|---|---|---|
| Tệp partial | Nhận diện và khôi phục được? | Ghi đè output đã hoàn thành |
| Tệp tạm | Có nằm trong root riêng? | Xóa recursive arbitrary path |
| Lock | Kernel lock hay lock file logic? | Xóa lock của process khác |
| Network request | Có cancellation/idempotency key? | Retry side effect không kiểm tra |
| Child PID | Có handle/PID đúng owner? | `pkill -f` theo tên rộng |
| Open pipe | Có đóng reader/writer? | Để downstream chờ EOF |
| Log | Flush/bounded size? | Dump secrets hoặc argv tùy ý |
| Artifact | Atomic/consistent publish? | Công bố file đang ghi dở |

### 15.2. Không tự xóa lock file để “giải phóng”

Một file `.lock` có thể chỉ chứa path/PID, khác với kernel lock. Xóa file trong khi process khác còn giữ lock inode có thể tạo double-writer: process mới lập file lock khác cùng tên. Dùng locking API/utility phù hợp OS, ownership và recovery policy rõ. Nếu dùng `flock` Linux/BSD, kiểm tra phiên bản/options và descriptor lifecycle.

### 15.3. Tạo temp path mới, không đoán

```sh
umask 077
temp=$(mktemp "${TMPDIR:-/tmp}/job-output.XXXXXX") || exit 73
```

`mktemp` thuận tiện cho lab Unix nhưng option/template support khác nhau. Không dùng tên cố định `/tmp/report.tmp`, không dùng timestamp/PID thay cho atomic creation. Parent directory không đáng tin cần filesystem API bảo vệ mạnh hơn.

### 15.4. Không cleanup toàn bộ cwd

Trap `rm -rf "$PWD"` hoặc `rm -rf "$tmpdir"` với biến lấy từ nguồn không tin cậy có blast radius lớn. Ưu tiên manifest các file job tạo, xác minh root/owner và không tác động artifact của job khác; không theo directory symlinks ngoài chính sách.

### 15.5. Không publish output dở dang khi cancellation

Một báo cáo chưa flush có thể trông hợp lệ ở phần đầu nhưng thiếu records cuối. Output cần state rõ: `.partial` → validate → committed. Nếu bị ngắt trước commit, lần chạy sau nhận diện `.partial` theo TTL/ownership, không giả định đó là output cuối.

### 15.6. Cleanup phải có tính idempotent và recovery

Cleanup có thể chạy hai lần (handler và finalizer) hoặc không chạy (SIGKILL). Vì vậy:

1. Gọi lại không làm hại dữ liệu khác.
2. Mỗi thao tác có preconditions rõ.
3. Không phụ thuộc PID đã có thể tái sử dụng.
4. Có cơ chế recovery sau crash/forced shutdown.
5. Không chặn shutdown vô hạn chỉ vì cleanup lỗi.

### 15.7. Thứ tự cleanup quan trọng

Nếu child còn ghi file tạm, xóa file trước khi child dừng có thể tạo trạng thái khó kiểm soát. Thường là: request stop → confirm child exited → close/drain streams → release locks → handle partial artifact → report. Thứ tự cụ thể tùy nghiệp vụ, nhưng phải thể hiện trong contract và test.

## 16. PowerShell: process invocation, exit code, cancellation và finally

PowerShell là shell đồng thời là runtime làm việc với .NET objects. Quản lý process qua direct native invocation, `Start-Process`, .NET `Process` và PowerShell jobs không có semantics giống hệt POSIX `&`/`wait`.

### 16.1. Direct native executable và `$LASTEXITCODE`

```powershell
& $workerExe --input $inputPath
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Worker failed with exit code $code"
}
```

`$LASTEXITCODE` chứa exit code native executable gần nhất khi được cập nhật phù hợp, không phải giá trị tổng quát cho mọi cmdlet. `$?` biểu thị thành công của pipeline/command trong PowerShell và có semantics khác. Không dùng `$LASTEXITCODE` sau một cmdlet `Get-Content` để suy cmdlet đó thành công.

### 16.2. `Start-Process`, `-PassThru` và `-Wait`

```powershell
$proc = Start-Process -FilePath $workerExe `
    -ArgumentList '--mode demo' `
    -PassThru -Wait

if ($proc.ExitCode -ne 0) {
    throw "Native worker failed: $($proc.ExitCode)"
}
```

`-Wait` chờ lệnh Start-Process hoàn thành theo quy tắc cmdlet/platform; `-PassThru` trả `System.Diagnostics.Process` để truy vấn exit code. **Không** tự coi đây là cơ chế cancel toàn bộ process tree trong mọi phiên bản/OS. Nếu worker spawn children, kiểm tra cách cmdlet/runtime đợi descendants và ai sở hữu shutdown.

Với native arguments có embedded quotes/empty values, `Start-Process -ArgumentList` không phải một serialization format hoàn hảo trên mọi target. Dùng argv probe và cân nhắc .NET `ProcessStartInfo.ArgumentList` ở runtime hiện đại.

### 16.3. `try/finally` dọn tài nguyên khi luồng điều khiển còn chạy

```powershell
$stream = [System.IO.File]::OpenRead($demoInput)
try {
    # Đọc và xử lý file demo theo contract.
    $count = $stream.Length
    Write-Output "bytes=$count"
}
finally {
    $stream.Dispose()
}
```

`finally` chạy khi phạm vi được thoát qua luồng exception/cancellation thông thường **và runtime còn thực thi được handler**. Nó không là bảo đảm cho forced process kill, power loss hoặc host termination không cho unwind. Đối với file output thật, cần cả recovery sau crash.

### 16.4. PowerShell jobs không đồng nhất native child processes

```powershell
$job = Start-Job -ScriptBlock { 'demo complete' }
try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job
    Write-Output $result
}
finally {
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

Đây là **PowerShell job model**, không phải generic process tree manager. `Wait-Job` xác nhận trạng thái job theo PowerShell, `Receive-Job` lấy output/errors theo job APIs. `Remove-Job` dọn job record nhưng không phải cách an toàn để hủy **mọi native grandchildren** tùy ý. Nếu job failed, kiểm tra `$job.State` và `$job.ChildJobs`/error streams, không chỉ xem `Receive-Job` có text.

### 16.5. `Stop-Process` không phải yêu cầu graceful phổ quát

`Stop-Process` yêu cầu kết thúc process theo cơ chế .NET/OS tương ứng; nó không tương đương gửi SIGTERM cho một POSIX process trên mọi nền tảng, và **không bảo đảm** `finally` của child chạy. Không dùng `Stop-Process -Name ...` trong cleanup vì có thể match process của user/job khác.

### 16.6. Đóng cửa sổ khác với kill

Trên Windows, `Process.CloseMainWindow()` gửi một yêu cầu đóng tới ứng dụng GUI có main window và message loop; console app/headless service có thể không có main window. `Process.Kill()` là forced termination, không cho ứng dụng tự đảm bảo graceful cleanup. Chọn API theo loại process và hợp đồng, không gọi thử cả hai rồi đánh dấu mọi lỗi là success.

### 16.7. Ctrl+C trong PowerShell

Ctrl+C khi chạy trong terminal/console là tương tác giữa terminal host, PowerShell pipeline và native child. Nó không ánh xạ đơn giản sang POSIX `SIGINT` trên Windows. PowerShell script có thể bị pipeline stop/exception hoặc host cancellation; `finally` thường là nơi cleanup thông thường, nhưng cần **test dưới host cụ thể** (Windows Terminal, CI noninteractive, Scheduled Task, SSH) vì forced process termination không chạy cleanup.

## 17. .NET ProcessStartInfo: review riêng spawn, pipes, timeout và dispose

Một launcher viết trong PowerShell/.NET có thể quản lý child bằng process object trực tiếp, tránh một số tầng shell quoting nhưng vẫn phải kiểm soát native argv, output streams và process tree.

### 17.1. Mẫu launcher cho một probe nhỏ

```powershell
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $probeExe
$psi.UseShellExecute = $false
$psi.RedirectStandardInput = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.ArgumentList.Add('--mode')
$psi.ArgumentList.Add('demo')

$p = [System.Diagnostics.Process]::new()
$p.StartInfo = $psi
try {
    if (-not $p.Start()) { throw 'Could not start probe' }
    $p.StandardInput.Close()   # gửi EOF cho probe noninteractive
    $stdoutTask = $p.StandardOutput.ReadToEndAsync()
    $stderrTask = $p.StandardError.ReadToEndAsync()

    if (-not $p.WaitForExit(5000)) {
        # Chỉ áp dụng với probe demo mà test vừa tạo/sở hữu.
        if (-not $p.HasExited) {
            try { $p.Kill() }
            catch [System.InvalidOperationException] { }
        }
        if (-not $p.WaitForExit(2000)) {
            throw 'Probe timeout; child did not exit'
        }
        throw 'Demo probe timed out'
    }
    $out = $stdoutTask.GetAwaiter().GetResult()
    $err = $stderrTask.GetAwaiter().GetResult()
    if ($p.ExitCode -ne 0) { throw "Probe failed: $($p.ExitCode)" }
}
finally {
    $p.Dispose()
}
```

**Giới hạn cố ý:** đoạn này chỉ là skeleton cho **probe demo thuộc quyền test**. Khi hết thời gian, nó cố forced terminate **direct child** rồi chờ thêm một khoảng giới hạn; đây không phải graceful shutdown và không bảo đảm dừng grandchildren. Production phải có cancellation/force escalation, process-tree ownership và xử lý các race/exception đầy đủ. Đồng thời `ReadToEndAsync` có thể giữ output lớn trong memory hoặc chờ descendants còn giữ pipe mở; production cần bounded streaming/logging và deadline cho drain.

`ArgumentList` là API .NET hiện đại; Windows PowerShell 5.1/.NET Framework cũ có thể không có property. Nếu phải hỗ trợ cả Windows PowerShell 5.1, dùng launch strategy tương thích và test native quoting riêng; không copy một mẫu .NET mới rồi giả định chạy được.

### 17.2. Process dispose không có nghĩa process đã thoát

`Process.Dispose()` giải phóng resources của **object/handle phía parent**, không phải lời hứa worker đã được kill hay reaped theo cách muốn. Review phải có logic xác nhận `HasExited`/`ExitCode`, xử lý error của `WaitForExit` và cleanup/timeout riêng.

### 17.3. Kết quả đọc pipe phải được giới hạn

Đọc cả stdout/stderr đồng thời giúp tránh deadlock nhưng vẫn có nguy cơ chiếm nhiều RAM nếu child in vô hạn. Kết hợp bounded buffers, file log có rotation/quota hoặc streaming parser. Với dữ liệu nhạy cảm, log chỉ ghi status, không dump raw input/argv.

### 17.4. Race khi timeout và child vừa exit

`WaitForExit(5000)` có thể trả false gần thời điểm child exit; nếu parent gọi `Kill()` ngay sau, process có thể đã thoát và API ném lỗi. Cần kiểm tra `HasExited`, bắt race và ưu tiên handle/object đã sở hữu, không lấy lại PID rồi kill tùy ý.

### 17.5. Forced tree termination vẫn có giới hạn

Trên .NET hiện đại có API `Process.Kill(entireProcessTree: true)` ở nền tảng hỗ trợ, nhưng không áp dụng được cho mọi phiên bản/runtime và không thay bảo đảm authorization/cleanup. Descendant có thể detach hoặc thoát trước khi API truy vết. Nếu cần ràng buộc mạnh trên Windows, dùng **Job Object**; trên Linux dùng cgroups/process groups/supervisor với scope riêng.

## 18. Windows CMD, console control events và Job Objects

Windows không dùng POSIX signal delivery cho native Windows processes theo cách Unix thực hiện. CMD batch, PowerShell, Win32 console applications và Windows services có các giao thức dừng riêng.

### 18.1. CMD batch: `CALL`, `START` và `EXIT /B`

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

call worker-demo.cmd
set "WORKER_RC=%ERRORLEVEL%"

if not "%WORKER_RC%"=="0" (
    1>&2 echo Worker failed
    endlocal & exit /b 1
)

echo Worker completed
endlocal & exit /b 0
```

`call` giúp chạy batch khác rồi quay lại caller. Nếu gọi batch trực tiếp từ một batch khác mà không có `call`, luồng điều khiển có thể không quay lại theo cách mong đợi. `exit /b` kết thúc batch/subroutine với status; `exit` không có `/b` có thể kết thúc cả CMD process.

### 18.2. CMD `start` thường tách lifecycle

```bat
@echo off
rem Lệnh minh họa, command thật phải được review.
start "" /wait worker-demo.exe
echo Returned from /wait
```

`start` có quoting rules đặc biệt: argument quoted đầu tiên có thể được hiểu là **window title**, do đó `""` là title rỗng. `/wait` đợi process theo semantics của CMD và loại executable; không tự là cơ chế quản lý mọi descendants. Nếu bỏ `/wait`, batch có thể kết thúc trước worker.

### 18.3. `%ERRORLEVEL%` trong block có bẫy parse-time

Trong CMD, `%VAR%` trong parenthesized block thường được expansion khi parse block, không phải sau từng statement. Kiểm tra `%ERRORLEVEL%` sau `call` cần đặt ở ngoài block hoặc dùng cơ chế `if errorlevel N` đúng cách. Delayed expansion `!VAR!` có thể làm thay đổi dữ liệu chứa dấu chấm than, nên không bật bừa cho parser dữ liệu.

### 18.4. Ctrl+C và Ctrl+Break trên Windows

Windows console có `CTRL_C_EVENT` và `CTRL_BREAK_EVENT` với quy tắc attached console/process groups và handlers của console apps. Không gửi chúng như thể là `SIGINT`/`SIGTERM` tới một Windows service bất kỳ. Một batch khi Ctrl+C có thể xuất hiện prompt xác nhận chấm dứt tùy console/host; automation không nên phụ thuộc prompt đó.

### 18.5. Stop-Process, taskkill và phạm vi PID

`taskkill /PID ...` hoặc `Stop-Process -Id ...` có thể dừng process, nhưng không bảo đảm graceful termination của ứng dụng. `taskkill /T` yêu cầu xử lý child tree theo quy tắc công cụ; không phải substitute cho Job Object ownership và cũng không giải quyết mọi detached descendants. Tránh `taskkill /F /IM name.exe` trên máy dùng chung vì match nhiều process unrelated.

### 18.6. Windows Job Objects làm gì?

Job Objects là cơ chế kernel để quản lý nhóm processes, có thể áp policy về termination, limits và accounting. Một hệ thống cần hủy cả tree process có thể tạo Job Object rồi gán processes theo API Win32 phù hợp. Không có một đoạn CMD batch thuần portable nào bảo đảm chức năng tương đương trên mọi Windows versions.

### 18.7. Windows Service và Scheduled Task

Một Windows Service nhận service control requests theo Service Control Manager; `Stop-Service` gửi lệnh quản lý service và cần service hỗ trợ/được cấu hình, không phải generic kill. Scheduled Task chạy trong logon/session và quyền khác terminal người viết script; `schtasks /end` yêu cầu task dừng theo scheduler policy, có thể ảnh hưởng process tree theo cách khác. Với mỗi môi trường, review **cơ chế dừng chính thức**, bounded wait và recovery.

## 19. CI, SSH, systemd và container: ai thật sự gửi tín hiệu?

Script không tự quyết định toàn bộ lifecycle khi chạy dưới orchestrator. Parent/supervisor sở hữu deadline, signals, restart policy, log streams và cleanup scope.

### 19.1. CI job cancellation

Khi người dùng hủy một CI run, runner có thể yêu cầu process dừng, gửi signal/control event, chờ grace rồi terminate cưỡng bức. Chính xác trình tự phụ thuộc CI provider, OS và runner version. Vì thế test phải xác minh:

1. Script có nhận request cancel không?
2. Process con có thoát theo contract không?
3. Kết quả cuối bị đánh dấu canceled/failure thay vì passed không?
4. Artifact partial/log có được xử lý?
5. Runner có còn process ngoài job sở hữu không?

Không mặc định tất cả CI tools đều gửi TERM đến cùng PID hoặc có cùng grace period.

### 19.2. systemd: chính sách có thể ở unit, không ở shell

Trên Linux, systemd có service lifecycle và cấu hình như `Type=`, `ExecStart=`, `ExecStop=`, `KillMode=`, `TimeoutStopSec=`, restart policy. Nếu một shell wrapper chạy dưới service manager, review cả **unit policy** và **entrypoint**: worker chạy foreground hay daemonize, pid tracking, readiness type và ai sở hữu child cleanup.

Không gọi `systemctl stop` một dịch vụ thật để làm bài test nếu không có quyền/phạm vi; dùng unit demo cô lập hoặc cấu hình kiểm thử.

### 19.3. Container PID 1 và stop signal

Một container runtime thường gửi stop signal tới process chính, đợi grace rồi kill. Docker image có thể khai báo `STOPSIGNAL`; Kubernetes có termination grace và lifecycle hooks. Khi entrypoint là script dạng shell:

```dockerfile
# Dạng exec form giữ argument boundaries và không tạo shell layer không cần:
ENTRYPOINT ["/app/worker", "--mode", "serve"]
```

Dockerfile snippet là **minh họa**, giả định image có `/app/worker`. Dạng shell `ENTRYPOINT /app/worker ...` có thể tạo shell trung gian; signal forwarding/exit status cần review. Đừng suy `docker stop` giống Ctrl+C từ terminal.

### 19.4. Readiness, liveness và shutdown không thay thế nhau

- **Readiness:** worker có thể tiếp nhận việc mới?
- **Liveness:** worker còn đang sống hay có dấu hiệu bị treo cần restart?
- **Shutdown:** worker đã ngừng nhận việc, đang drain hay đã exit?

Một process có PID nhưng chưa ready không được nhận traffic. Một worker không ready để nhận request mới nhưng vẫn đang drain những request cũ có thể là hành vi shutdown đúng.

### 19.5. SSH và terminal hangup

Khi remote command được chạy qua SSH, đóng terminal/kết nối có thể dẫn đến HUP, đóng stdin hoặc pipe lỗi, tùy SSH server, PTY và launch method. `nohup` hay `disown` không phải cơ chế production supervision phổ quát. Nếu job cần sống sau SSH disconnect, giao cho job queue/systemd/Scheduled Task hoặc orchestrator có ownership rõ.

### 19.6. PowerShell remoting có session lifecycle riêng

Một `Invoke-Command` chạy trong remote session khác với `Start-Process` trên desktop. Khi PSSession đóng, job/process lifetime tùy remoting host và phương thức khởi tạo. Test disconnect/cancel qua đúng phương thức remoting thực tế; không dựa vào vòng đời PowerShell local.

### 19.7. Resource pressure và OOM termination

Hệ thống có thể dừng job do memory limit/OOM, CPU quota hoặc disk exhaustion; tín hiệu/status và khả năng cleanup phụ thuộc kernel/container/orchestrator. Trong điều kiện forced OOM kill, script có thể không kịp trap. Output nên có khả năng phát hiện incomplete/partial khi restart.

## 20. Quy trình review source code theo vòng đời

Thay vì chỉ đọc từ dòng đầu tới dòng cuối, review theo **đường đi của state và tài nguyên**. Một cách tiếp cận hiệu quả:

1. Đọc entrypoint và nơi khởi tạo environment.
2. Tìm mọi thao tác spawn/job/background/pipeline.
3. Vẽ quan hệ parent-child, các pipes và điều kiện readiness.
4. Tìm trap/cancellation/timeout handlers.
5. Tìm mọi nơi gọi wait/join/Stop-Process/kill.
6. Xem đường đi cleanup trong success, failure, interrupt, timeout.
7. Xem exit status và output artifact được truyền ra caller thế nào.
8. Yêu cầu test đúng môi trường triển khai.

### 20.1. Dấu hiệu đáng chú ý trong POSIX/Bash script

| Dấu hiệu trong code | Câu hỏi cần đặt |
|---|---|
| `command &` | Có lưu PID và `wait` không? |
| `wait` không đối số | Có cần status riêng từng child không? |
| `kill "$pid"` | PID do ai cấp, còn sở hữu không? |
| `pkill -f` | Có nguy cơ match unrelated process không? |
| `trap ... EXIT` | Cleanup giữ status? Có xử lý tín hiệu khác? |
| `exec ...` | Shell còn cần cleanup sau lệnh không? |
| Pipeline chuyển output tới `tee` | Producer failure có bị che không? |
| `sleep N` chờ readiness | Có protocol và deadline thật không? |
| `set -e` | Error handling có ngoại lệ cú pháp không? |
| `kill -9` | Có graceful phase, ownership và recovery không? |
| `rm -rf "$var"` | Path được provision/validate? Có thể rỗng? |
| `nohup` hoặc `disown` | Ai theo dõi process sau khi shell exit? |

### 20.2. Dấu hiệu trong PowerShell

| Dấu hiệu | Câu hỏi review |
|---|---|
| `Start-Process` | Có `-PassThru`/`-Wait` và exit code? |
| `& $exe ...` | Có thu `$LASTEXITCODE` ngay? |
| `Start-Job` | Có Wait/Receive/Remove đúng lifecycle? |
| `Stop-Process -Name` | Có nguy cơ dừng unrelated processes? |
| `try/finally` | Có recovery khi forced process kill? |
| `Process.Kill()` | Có grace/timeout và tree ownership không? |
| `WaitForExit()` | Có timeout và drain cả output streams? |
| `ArgumentList` | Runtime có hỗ trợ? Có test native quoting? |
| `Get-Process` | Liveness có bị nhầm với readiness? |

### 20.3. Câu hỏi review cho CMD batch

Đọc `call`, `start`, `/wait`, `exit /b`, `%ERRORLEVEL%`, parenthesized blocks và delayed expansion. Đặc biệt nếu batch là wrapper của native process, yêu cầu chứng cứ rằng exit status không bị che và cancellation đi qua các tầng `CMD -> child` đúng contract.

### 20.4. Phân loại finding theo severity

| Loại | Ví dụ | Mức ưu tiên gợi ý |
|---|---|---|
| Critical scope | Kill process ngoài phạm vi do PID/name không xác minh | Chặn release |
| Lifecycle correctness | Parent exit 0 khi child còn chạy | Chặn release nếu job phải hoàn tất |
| Data integrity | Publish output partial sau cancel | Chặn release |
| Reliability | Timeout không có deadline, CI treo | Cao |
| Observability | Không phân biệt timed out/canceled/failed | Trung bình tới cao |
| Documentation | Không ghi grace period/limits | Trung bình |

Mức severity thực tế phụ thuộc impact và policy của sản phẩm. Đừng giảm severity chỉ vì lỗi không xảy ra trong happy path.

## 21. Thiết kế test ngắt an toàn trong workspace riêng

Kiểm thử lifecycle phải **thực sự phát tín hiệu/cancel** tới một demo process thuộc chính test, nhưng không phải dùng process hệ thống hay dữ liệu thật. Mỗi test được cấp một workspace tạm mới, ID riêng và timeout do runner quản lý.

### 21.1. Trạng thái có thể quan sát

Thay vì đoán process behavior từ console, demo worker có thể ghi các sự kiện được phép vào một file trace chỉ nằm trong workspace test:

```text
STARTED
READY
TERM_REQUESTED
CLEANUP_STARTED
CLEANUP_DONE
EXIT 143
```

Trace này chứa text synthetic, không có PID/secret thật cần công khai. Trong test thực có thể thêm timestamps/protocol sequence, nhưng **đừng coi log một mình là bằng chứng process đã exited**; parent còn phải `wait`/nhận process ExitCode.

### 21.2. Positive và negative cases phải độc lập

Một bộ test nên chạy mỗi ca trên worker mới:

- **SUCCESS:** worker kết thúc tự nhiên, exit 0, output đầy đủ.
- **ERROR:** worker trả nonzero, wrapper không đổi thành 0.
- **INTERRUPT:** gửi INT theo đúng launch mode, cleanup theo contract.
- **TERM:** supervisor gửi TERM tới process chính; child dừng và được wait.
- **TIMEOUT:** worker cố tình chờ, watchdog giới hạn và đánh dấu timeout.
- **FORCED:** escalation kill trong sandbox test riêng; recovery phát hiện partial.

Không reuse PID/file/job giữa các tests; không gửi signal tới process “có tên gần giống” bằng tìm kiếm toàn hệ thống.

### 21.3. Ma trận sự kiện và postcondition

| ID | Sự kiện test | Mong đợi |
|---|---|---|
| LIFE-01 | Worker exit 0 | Wrapper trả 0 + artifact hợp lệ |
| LIFE-02 | Worker exit 7 | Wrapper trả nonzero theo policy |
| LIFE-03 | Child fail trong pipeline | Không publish output giả thành công |
| LIFE-04 | Ctrl+C foreground group | Parent/child dừng theo contract |
| LIFE-05 | TERM gửi chỉ tới wrapper PID | Forward tới owned child hoặc supervisor dừng group |
| LIFE-06 | TERM tới worker PID | Wrapper thu status và kết thúc phù hợp |
| LIFE-07 | INT trong lúc `wait` | Không bỏ child lại |
| LIFE-08 | Worker ignore TERM | Bounded timeout/escalation |
| LIFE-09 | Forced kill | No false success; recovery có thể chạy |
| LIFE-10 | stdout consumer đóng | Không deadlock, status rõ |
| LIFE-11 | stderr đầy | Parent drain hoặc process timeout đúng |
| LIFE-12 | stdin đóng/EOF | Không chờ prompt vô hạn |
| LIFE-13 | Hai workers đồng thời | Mỗi child được wait/cleanup riêng |
| LIFE-14 | Signal giữa spawn và set PID | Race được xử lý hoặc giới hạn công bố |
| LIFE-15 | Cleanup lỗi | Giữ root cause/status theo contract |
| LIFE-16 | Output partial trước cancel | Không công bố như completed |
| LIFE-17 | CI runner cancel | Không còn process owned chạy ngoài phạm vi |
| LIFE-18 | Container stop | PID1/entrypoint phản ứng đúng |
| LIFE-19 | SSH disconnect | Job session lifecycle đúng kỳ vọng |
| LIFE-20 | Windows service/task stop | Native control/exit semantics đúng |

Các ca như CI cancel, container stop hay Windows services cần **isolated runner/test service**, không thực hiện trên hệ thống production. Nếu không có điều kiện test, ghi `NOT_TESTED` kèm owner và rủi ro, không thay bằng PASS.

### 21.4. Timeout test phải có watchdog ngoài worker

Nếu test tự kiểm tra timeout bằng một timer cũng chạy bên trong process bị treo, nó có thể không phát hiện lỗi. Đặt **outer timeout** ở harness/CI; có chiến lược dừng đúng process group/job object nếu child không thoát. Một `wait` vô hạn trong test là bug của test framework.

### 21.5. Khác biệt “mất tín hiệu” và “không graceful”

Nếu TERM đã gửi nhưng child vẫn sống, có thể là wrapper không forward, child đang bị blocked, signal bị ignore, hoặc test gửi sai PID. Thu event trace và process topology trước khi kết luận. Không tăng độ mạnh bằng SIGKILL ngay khi chưa biết tín hiệu đã tới target nào.

## 22. Ví dụ harness Bash: gửi TERM tới chính worker fixture của test

Ví dụ này dành cho **môi trường Bash/Unix kiểm thử cô lập** và chỉ chạy worker do chính harness tạo, không tác động PID hệ thống. Nó đo cả signal handler, exit code và trace, chứ không chỉ xem output terminal.

### 22.1. Fixture `fixture-worker.sh`

```bash
#!/usr/bin/env bash
set -u

if [[ $# -ne 2 ]]; then
    printf 'Usage: %s TRACE READY_MARKER\n' "$0" >&2
    exit 64
fi

trace=$1
ready=$2

on_term() {
    trap - TERM
    printf 'TERM_RECEIVED\n' >> "$trace"
    exit 143
}
trap 'on_term' TERM

printf 'STARTED\n' > "$trace"
printf 'READY\n' >> "$trace"
: > "$ready"

# Worker demo không đọc dữ liệu thật, không gọi network.
while :; do
    sleep 1
done
```

Signal handler dùng status 143 theo **contract fixture**, không phải kernel bắt buộc. Khi Bash đang chờ `sleep`, handler có thể chạy sau khi lệnh chờ được giải quyết. Tác vụ demo không có grandchildren kéo dài hoặc state bên ngoài.

### 22.2. Harness `test-term.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${TEST_ROOT:?set TEST_ROOT to a private test workspace}"

if [[ ! -d "$TEST_ROOT" ]]; then
    printf 'ERROR: TEST_ROOT must already exist\n' >&2
    exit 73
fi

case_root=$(mktemp -d "$TEST_ROOT/term-case.XXXXXX")
trace="$case_root/trace.txt"
ready="$case_root/ready"

bash ./fixture-worker.sh "$trace" "$ready" &
pid=$!

for ((n=0; n<30; n++)); do
    if [[ -e "$ready" ]]; then break; fi
    sleep 0.1
done

if [[ ! -e "$ready" ]]; then
    printf 'FAIL: worker not ready\n' >&2
    # Escalation/cleanup do watchdog test được ủy quyền quản lý.
    exit 1
fi

kill -TERM "$pid"
rc=0
wait "$pid" || rc=$?

if [[ $rc -ne 143 ]]; then
    printf 'FAIL: expected 143, got %s\n' "$rc" >&2
    exit 1
fi
if ! grep -Fqx 'TERM_RECEIVED' "$trace"; then
    printf 'FAIL: missing termination trace\n' >&2
    exit 1
fi
printf 'PASS: termination observed and worker reaped\n'
```

**Điều kiện chạy:** `TEST_ROOT` là workspace test mới và riêng của runner, `fixture-worker.sh` được review, `mktemp` và fractional `sleep` được hỗ trợ. Test này có rủi ro treo ở `wait` nếu fixture bị thay hoặc ignore TERM; **bắt buộc có outer timeout** và cleanup của test runner đã provision, không chạy mù quáng trên máy chung.

Mẫu để lại case directory nhằm kiểm tra trace sau test; công đoạn dọn do runner/test manifest đảm nhiệm. Nếu thiếu readiness, harness báo fail chứ không gửi tín hiệu tới một PID chưa xác minh. Trong production harness, deadline/readiness, child process handle và timeout escalation phải được quản lý đầy đủ, kể cả đường đi error trước khi `wait`.

### 22.3. Cùng test có thể sai khi đổi launch mode

Nếu worker được gọi qua SSH, container entrypoint hoặc `setsid`, PID/group và signal delivery khác. Test trên phải được đặt đúng cell trong matrix `Bash + direct child + Unix`; không coi nó là bằng chứng cho Kubernetes TERM, Windows Ctrl+C hay detached daemon.

### 22.4. Không dùng SIGKILL để “đo cleanup”

Trong test forced kill, kỳ vọng **không có trap event**, sau đó outer runner xác minh partial artifact/recovery. Nếu test đòi `CLEANUP_DONE` sau SIGKILL, test đang yêu cầu điều OS không thể bảo đảm.

## 23. Test PowerShell cancellation không dựa vào Ctrl+C của terminal

Để kiểm tra logic cleanup của một script PowerShell theo hợp đồng ứng dụng, có thể mô phỏng **cancellation token** thay vì nhấn Ctrl+C thủ công. Đây là hai đường đi khác nhau: token có thể được code cooperatively kiểm tra, còn forced process kill không cho handler chạy.

### 23.1. CancellationTokenSource với cleanup kiểm chứng được

```powershell
param([string]$TestRoot)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($TestRoot) -or
    -not (Test-Path -LiteralPath $TestRoot -PathType Container)) {
    throw 'Provide a private test directory'
}

$trace = Join-Path -Path $TestRoot -ChildPath 'cancel-trace.txt'
$cts = [System.Threading.CancellationTokenSource]::new()
$cts.CancelAfter(300)

try {
    [System.IO.File]::WriteAllText($trace, 'STARTED')
    while (-not $cts.IsCancellationRequested) {
        Start-Sleep -Milliseconds 50
    }
    Write-Output 'CANCELLED_BY_TOKEN'
}
finally {
    # Chỉ cập nhật trace của fixture do chính test quản lý.
    [System.IO.File]::AppendAllText(
        $trace, [Environment]::NewLine + 'FINALLY_RAN'
    )
    $cts.Dispose()
}
```

Đây là **cooperative cancellation** chạy trong PowerShell/.NET còn sống. Nó không kiểm tra CMD/Windows console control event, không chứng minh native child đã dừng, không chứng minh cleanup chạy sau `Stop-Process` hoặc `taskkill /F`. Một test Windows khác phải gọi process đúng cách và kiểm tra process exit, handles và output.

### 23.2. Kiểm thử native child trong PowerShell

Khi PowerShell tạo native worker, test cần:

1. Lưu `Process` object/handle do lệnh launch trả về.
2. Xác định worker ready bằng protocol, không chỉ có PID.
3. Gửi cancellation theo API mà worker hỗ trợ (không tự giả có SIGTERM Windows).
4. Chờ bounded time; nếu timeout, thực hiện escalation trong test sandbox do runner sở hữu.
5. Thu `ExitCode`, stdout/stderr và kiểm tra owned descendants/artifacts.

Không dùng `Get-Process -Name worker` rồi `Stop-Process` tất cả process trùng tên vì có thể ảnh hưởng user khác.

### 23.3. Test giữa Windows PowerShell 5.1 và PowerShell 7

Ghi rõ `powershell.exe` vs `pwsh.exe`, .NET Framework/Core version, native argv mode, host interactive/noninteractive và process API. Một code dùng `ProcessStartInfo.ArgumentList` trên PowerShell 7 không trực tiếp là bằng chứng chạy được trên Windows PowerShell 5.1. Test cả hai nếu support matrix có cả hai.

## 24. Runbook khi job không chịu dừng hoặc báo success sai

Khi một script bị treo, có tiến trình con còn sống hoặc báo thành công dù bị ngắt, đừng lập tức dùng `kill -9` / `taskkill /F` trên máy thật. Trước tiên xác định **process nào được phép thao tác**, cơ chế launch và bằng chứng hiện có.

### 24.1. Phân loại triệu chứng

| Triệu chứng | Khả năng | Cần xác minh |
|---|---|---|
| Ctrl+C không dừng job | Signal tới sai group; child ignore; shell chờ child | PGID/foreground, trap, wait |
| TERM dừng wrapper nhưng worker còn | Wrapper không forward; child detach | Parent/child topology |
| TERM đã forward nhưng CI vẫn treo | Child ignore/block; wait vô hạn | Grace deadline, child state |
| Script exit 0 nhưng file sai | Upstream pipeline fail, output partial | Stage status + hậu kiểm |
| Có zombie processes | Parent chưa reap | `wait`/init/subreaper |
| File lock vẫn còn | Lock state/cleanup policy lỗi | Owner, kernel lock vs lock-file |
| Report dở xuất hiện sau cancel | Worker còn chạy hoặc publish quá sớm | Commit protocol và process ownership |
| Không thấy trap log sau kill | SIGKILL/forced stop hoặc chưa tới handler | Signal path, runtime behavior |
| Chạy đúng local, fail trong CI | CWD/PATH/TTY/identity khác | Runner config, shell/OS/version |
| Windows CTRL+C khác Linux | Khác process/control model | Console host và native application |
| Job “đã dừng” nhưng port còn mở | Descendant đang giữ socket | Handle/process tree |
| Lặp job tạo hai outputs | Restart không idempotent | Lock/transaction/commit state |

### 24.2. Thu bằng chứng theo thứ tự an toàn

1. Ghi **job/test ID**, command entrypoint và launch context; không dump secrets.
2. Xác định OS, shell executable/version, PID và ownership của direct child.
3. Xem topology (PPID, PGID, SID, container cgroup hoặc Windows Job Object nếu có).
4. Xác định tín hiệu/console event/cancellation API nào đã được gửi tới target nào.
5. Kiểm tra worker status, stdout/stderr, readiness và log sự kiện đã redact.
6. Kiểm tra file tạm/lock/output thuộc đúng workspace.
7. Tái hiện trong **isolated demo environment** với timeout ngoài.
8. Sửa đúng tầng: launch, signal forwarding, app handler, reaping, output commit hay supervisor policy.

### 24.3. Không thay `wait` bằng polling `kill -0` mù quáng

`kill -0 "$pid"` kiểm tra khả năng gửi signal hoặc sự tồn tại tại thời điểm gọi. Nó không trả exit status, có thể bị permission constraints và không tự phân biệt đầy đủ zombie/stopped/healthy. Dùng `wait` cho child do shell quản lý hoặc process object/handle trên Windows; chỉ polling khi protocol cần và có deadline.

### 24.4. Khi log ghi “graceful” nhưng process vẫn sống

Một handler có thể in `TERM received` rồi block trong `wait` hoặc cleanup. Log chứng minh handler *đã tới dòng đó*, không chứng minh đã hoàn thành. Cần một event cuối riêng và xác nhận process exited từ parent/supervisor.

### 24.5. Phân biệt bug script và bug harness

Test gửi signal tới PID cũ, thiếu readiness barrier, đợi không có timeout hoặc chạy sai entrypoint có thể cho false negative. Khi nghi ngờ, dựng lại một worker fixture tối thiểu với trace, thu PID ngay khi tạo và chờ readiness trước khi trigger. Không hạ tiêu chí chỉ vì CI xanh sau retry.

## 25. Mẫu biên bản review và câu hỏi trên pull request

Một review tốt mô tả **hành vi có thể sai**, ảnh hưởng của nó và test cần bổ sung, thay vì chỉ nói “thêm trap”.

### 25.1. Mẫu review note ngắn

```text
Finding: background worker is not waited
Scenario: worker takes longer than wrapper main body
Impact: wrapper may exit 0 while work is still running
Evidence: command launched with '&', no wait for child PID
Expected contract: wrapper completes only after worker exits
Requested fix: record child handle/PID, wait, propagate status
Required tests: success, worker exit nonzero, TERM to wrapper,
                timeout and no remaining owned processes
Severity: release-blocking for batch data integrity
```

Mẫu chỉ là **cách ghi nhận xét**, không có yêu cầu mọi tổ chức phải dùng cùng severity. Đối với service daemon intentionally long-running, contract có thể khác: wrapper có thể `exec` và không cần `wait` riêng.

### 25.2. Các câu hỏi reviewer nên hỏi

- Khi caller hủy job, ai tiếp nhận yêu cầu đầu tiên?
- Khi child fail, wrapper có trả nonzero không?
- Nếu signal tới giữa `spawn` và `pid=$!`, tình huống được xử lý ra sao?
- Nếu child ignore TERM, ai thiết lập grace timeout và force?
- Nếu child tạo grandchild, ai có quyền dừng nó?
- Nếu stdout consumer đóng trước, pipeline có publish output sai?
- Nếu cleanup fail, root cause và exit status nào được giữ?
- Nếu process bị SIGKILL/OOM, lần chạy sau phát hiện partial state bằng gì?
- Nếu PID reused, cơ chế nào tránh giết process không liên quan?
- Nếu chạy dưới Windows service/container/CI, semantics dừng có còn đúng?

### 25.3. Không ép mọi script phải có trap

Một wrapper chỉ `exec` vào worker tự quản lý shutdown có thể không cần trap. Trái lại, một Bash script có 20 traps nhưng không forward tín hiệu và không wait child vẫn sai. Review dựa trên **ownership, state transitions và tests**, không chấm điểm theo số dòng cleanup code.

### 25.4. Không đổi production policy từ một kết quả test duy nhất

Nếu test không thể chạy do thiếu runner Windows/container hoặc service permissions, ghi **NOT_TESTED/INCONCLUSIVE** cùng owner và kế hoạch. Không tuyên bố “supported” chỉ dựa vào một lần thử interactive trên laptop. Những thay đổi timeout, escalation và service stop policy cần review rủi ro/ảnh hưởng tới dữ liệu.

## 26. Bài tập tình huống có đáp án

### Bài A — Wrapper dùng `exec` nhưng vẫn cần cleanup

**Tình huống:** Script tạo file tạm, cài EXIT trap để xóa file, rồi chạy `exec worker`.

**Đáp án:** Nếu `exec` thành công, shell wrapper được thay thế; EXIT trap của shell không chạy sau khi worker kết thúc. Reviewer phải chuyển ownership cleanup cho worker, hoặc không dùng `exec` và giữ wrapper để đợi worker/cleanup. Nếu bị forced kill, vẫn cần recovery.

### Bài B — Background task in `DONE` quá sớm

**Tình huống:**

```sh
./generate-report &
echo DONE
```

**Đáp án:** `echo` chạy ngay sau khi job được khởi tạo bất đồng bộ. Parent có thể exit trước child. Lưu PID từ `$!`, `wait` child đó, truyền status và chỉ thông báo DONE sau khi output/schema hợp lệ.

### Bài C — Vì sao `worker | tee` có thể báo thành công giả?

**Đáp án:** POSIX shell pipeline thường báo status stage cuối; `tee` thành công dù worker lỗi. Giải pháp là thu status worker riêng hoặc Bash `pipefail` với môi trường được hỗ trợ, cộng postcondition check trước publish artifact.

### Bài D — Ctrl+C trên terminal và SIGTERM tới PID khác gì?

**Đáp án:** Terminal Unix thường gửi SIGINT tới foreground process group khi Ctrl+C, có thể gồm shell và child. `kill -TERM "$pid"` chỉ chọn một PID. Cần test cả **interactive interrupt** và **supervisor TERM tới wrapper**; không dùng kết quả một ca để kết luận ca kia đúng.

### Bài E — Có thể trap SIGKILL để ghi “cleanup done” không?

**Đáp án:** Không. SIGKILL không thể bị catch, ignore hoặc block trên Unix. Handler/trap không có cơ hội chạy. Thiết kế output partial/recovery và supervisor cleanup bên ngoài, không yêu cầu test có `CLEANUP_DONE` sau forced kill.

### Bài F — `wait` trả nonzero có nghĩa child đã chết?

**Đáp án:** Không luôn. Khi shell nhận signal trong lúc `wait`, wait có thể bị interrupt và trả nonzero trong khi child vẫn sống. Reviewer phải kiểm tra đã forward cancellation cho owned child và có bước join/cleanup với deadline phù hợp.

### Bài G — Zombie process phải bị kill ngay?

**Đáp án:** Zombie đã exit, không còn thực thi workload; vấn đề là parent chưa thu exit status. Gửi SIGKILL không giải quyết zombie. Sửa wait/reaping hoặc dùng init/subreaper thích hợp khi parent ownership thay đổi.

### Bài H — Trap `rm -rf "$ROOT"` an toàn khi nào?

**Đáp án:** Không được coi là an toàn chỉ nhờ quote. Nếu ROOT rỗng, sai, thuộc shared workspace hoặc bị symlink/mount thay đổi, blast radius lớn. Với bài tập, chỉ cleanup file cụ thể do chính job tạo trong root mới và xác minh; với sản phẩm cần sandbox/manifest và file API phù hợp.

### Bài I — Vì sao không dùng `sleep 5; kill "$pid"` làm watchdog chung?

**Đáp án:** Timer rời có race, PID reuse, không biết worker đã exit hay chưa, có thể chỉ kill parent hoặc để timer sống sau completion. Dùng timeout API/supervisor với process handle/group ownership, bounded grace, cancellation của timer và recovery rõ.

### Bài J — PID file lưu từ hôm qua có đủ để dừng process?

**Đáp án:** Không. PID có thể tái sử dụng, file có thể stale hoặc do người khác sửa. Dùng process handle/supervisor, xác minh identity/start time và quyền; không chạy `kill -9 "$(cat pidfile)"` một cách vô điều kiện.

### Bài K — EXIT trap làm mất exit code?

**Tình huống:** Worker trả 7, trap gọi thêm `rm` rồi script báo 0.

**Đáp án:** Capture `rc=$?` **ngay khi handler bắt đầu**, xử lý cleanup và trả/giữ đúng status theo contract. Không để `rm`, `echo` hoặc lệnh logger vô tình ghi đè root cause; cleanup failure cũng phải có reporting policy.

### Bài L — PowerShell `$LASTEXITCODE` có phản ánh mọi cmdlet?

**Đáp án:** Không. Nó là biến liên quan native command/script exit theo PowerShell semantics, không phải status của mọi cmdlet. Kiểm tra `$?`, PowerShell errors/exceptions và `$LASTEXITCODE` đúng thời điểm, đặc biệt khi launcher gọi native executable.

### Bài M — `Stop-Process` có gọi `finally` trong child?

**Đáp án:** Không được bảo đảm. Stop-Process có thể terminate process theo cách không cho script của child unwind. `finally` hữu ích cho normal exception/control flow trong runtime còn sống; forced termination cần recovery bên ngoài và output commit protocol.

### Bài N — `Start-Process -PassThru` là worker đã ready?

**Đáp án:** Không. Process object/ID chỉ chứng minh khởi tạo process ở mức nào đó, không có nghĩa ứng dụng đã bind socket hoặc đọc config xong. Cần readiness check có deadline; `-Wait`/process exit code và startup readiness là các khái niệm khác nhau.

### Bài O — CMD `start worker.exe` có đợi worker không?

**Đáp án:** Không mặc định. `start` có thể mở process riêng và batch tiếp tục. `start "" /wait worker.exe` thay đổi lifecycle, nhưng vẫn phải kiểm tra exit status, quoting và descendants. Tránh hiểu quoted executable đầu tiên như window title.

### Bài P — Vì sao `%ERRORLEVEL%` trong block CMD có thể cũ?

**Đáp án:** Percent expansion trong parenthesized block có thể được thực hiện khi parse block, trước khi các commands bên trong chạy. Status đọc có thể không phản ánh child vừa kết thúc. Test đúng batch script, đặt check ngoài block hoặc dùng `if errorlevel` theo quy tắc CMD.

### Bài Q — Container chạy shell PID 1 rồi worker còn sống sau stop

**Đáp án:** Cần review Docker ENTRYPOINT dạng shell/exec, signal forwarding, reap, init/supervisor và termination grace. Shell PID 1 không tự quản toàn bộ descendants đúng cách. Nếu wrapper không cần cleanup, cân nhắc `exec` worker hoặc exec-form ENTRYPOINT; nếu cần nhiều child, dùng init/supervisor phù hợp.

### Bài R — CI bị cancel nhưng upload artifact partial

**Đáp án:** Job không được công bố partial như completed. Chia output thành staging và committed artifact; kiểm tra worker exit, schema/checksum và cancellation state. CI report phải phân biệt canceled/timeout/failed, đồng thời runner cleanup owned children.

### Bài S — Đóng SSH terminal có giống Stop-Service?

**Đáp án:** Không. SSH disconnect có thể liên quan HUP/PTY/stdin EOF, tùy session và command mode. Stop-Service là giao thức Service Control Manager trên Windows. Muốn job survive disconnect, dùng orchestrator/service manager có ownership thay vì trông đợi `nohup` một mình.

### Bài T — Hãy review một workflow batch có một child và một file output

**Yêu cầu:** Thiết kế tối thiểu các check cho worker nhận CSV synthetic và tạo report; launcher chạy noninteractive và có thể bị cancel.

**Đáp án tham khảo:** (1) xác định input/output workspace và quyền; (2) tạo staging file; (3) spawn child theo interpreter/native argv đã kiểm tra; (4) lưu PID/handle; (5) có readiness khi cần; (6) drain stdin/stdout/stderr phù hợp; (7) wait và thu status; (8) TERM/cancel forward theo OS và process ownership; (9) bounded grace và supervisor escalation; (10) validate schema rồi publish; (11) hậu kiểm không còn child; (12) recovery partial sau forced kill; (13) test success, nonzero, TERM, timeout, Ctrl+C/Windows control events theo support matrix; (14) không kill process ngoài phạm vi.

## 27. Checklist review trước khi chấp nhận script

### 27.1. Khởi tạo và ownership

- [ ] Đã xác định **caller/supervisor** và shell/interpreter thực tế.
- [ ] Đã xác minh PATH/executable, cwd, identity, environment và quyền.
- [ ] Số lượng children/grandchildren tối đa và process ownership được mô tả.
- [ ] Không dùng PID/name mơ hồ để dừng process ngoài job.
- [ ] Có cơ chế readiness nếu job là service.
- [ ] Có cơ chế stdin EOF/noninteractive khi dùng trong CI/cron/service.
- [ ] Từng stdout/stderr pipe được đọc/redirect có kiểm soát.

### 27.2. Hoàn thành và lỗi

- [ ] Child foreground hoặc background đều được join/wait đúng contract.
- [ ] Mã thoát child được giữ hoặc map thành trạng thái có chủ đích.
- [ ] Pipeline upstream failure không bị `tee`/last stage che.
- [ ] Không báo success khi output thiếu/sai schema hoặc còn child thuộc job.
- [ ] Không dựa vào prompt/echo `DONE` thay exit code và hậu kiểm.
- [ ] `set -e`, traps và catch/finally không che lỗi gốc.
- [ ] Có state cho canceled, failed, timed out và completed.

### 27.3. Tín hiệu và cancellation

- [ ] Đã định nghĩa xử lý INT, TERM và HUP khi áp dụng cho Unix.
- [ ] Đã xác định khác biệt Ctrl+C foreground group với TERM tới parent PID.
- [ ] Signal handler/cleanup không giả định chạy sau SIGKILL/OOM.
- [ ] Parent forward dừng tới **owned children** khi cần.
- [ ] Có bounded grace period, timeout và owner của escalation.
- [ ] Không dùng `kill -9`, `pkill -f`, `taskkill /IM` với scope rộng.
- [ ] Có cách xử lý `wait` bị interrupt và race giữa spawn/exit/cancel.
- [ ] Container PID1, service/CI/SSH/Windows console events đã được test đúng môi trường.

### 27.4. Cleanup, data integrity và recovery

- [ ] Tệp tạm, sockets, locks và artifacts có owner rõ.
- [ ] Cleanup không xóa directory/lock của job khác, không theo path tùy ý.
- [ ] Output partial không được publish như completed.
- [ ] Cleanup có thể gọi lại và không treo vô hạn.
- [ ] Recovery sau forced kill/crash/power loss được định nghĩa.
- [ ] Có hậu kiểm owned processes không còn chạy hoặc đã được giao supervisor quản lý.
- [ ] Không dump secrets/env/native argv nhạy cảm vào log.

### 27.5. Kiểm thử và bằng chứng

- [ ] Có tests success, child failure, interrupt, TERM, timeout, stdout close và forced kill recovery.
- [ ] Test dùng fixtures và workspace riêng, không tác động service/process production.
- [ ] Harness có **outer timeout** và không dựa vào sleep cố định cho readiness.
- [ ] Kết quả test ghi đúng runtime OS/shell/version/caller/fixture revision.
- [ ] Exit code, event trace, stdout/stderr và postconditions đều được kiểm chứng.
- [ ] Tests chạy trên OS/launch context được sản phẩm cam kết hỗ trợ.
- [ ] SKIP/INCONCLUSIVE không bị đổi thành PASS.

### 27.6. Sáu nguyên tắc rút gọn

1. **Process có chủ:** biết ai spawn, ai chờ và ai có quyền dừng.
2. **Dừng là một giao thức:** yêu cầu dừng, grace, wait, escalation, recovery.
3. **Exit status là dữ liệu:** không để wrapper, trap hoặc pipeline che mất.
4. **Đừng tin một PID mãi mãi:** xem xét PID reuse, process group và descendants.
5. **Cleanup cần an toàn kể cả khi không chạy:** staging/commit/recovery.
6. **Review bằng thử nghiệm:** test cancel, timeout, failure và postconditions trên runtime thực.

**Kết luận:** Kiểm tra vòng đời tiến trình và xử lý ngắt không đơn thuần là tìm `trap` hay `kill` trong source. Reviewer phải thấy được **chuỗi trách nhiệm từ parent tới child, từ yêu cầu dừng tới xác nhận đã thoát, từ exit code tới tính toàn vẹn output**. Một script đáng tin cậy không nhất thiết dài; nó phải có contract, phạm vi tác động và bằng chứng cho cả đường chạy bình thường lẫn khi bị ngắt.

### Tài liệu tham khảo kỹ thuật

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — shell execution, jobs, traps, pipelines và wait.
- [POSIX wait utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/wait.html) — semantics của wait và asynchronous lists.
- [POSIX kill utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/kill.html) — signal requests và PID/process group operands.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — traps, job control, wait, shell startup và pipelines.
- [GNU Bash — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html) — foreground/background job và process groups.
- [GNU Bash — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html) — trap, exec, wait.
- [Linux signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html) — signals và default actions.
- [Linux waitpid(2)](https://man7.org/linux/man-pages/man2/waitpid.2.html) — thu trạng thái child.
- [Linux kill(2)](https://man7.org/linux/man-pages/man2/kill.2.html) — signal delivery theo PID/process group.
- [GNU Coreutils timeout](https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html) — deadline, signals và exit statuses của tiện ích GNU.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process) — tạo process, PassThru, Wait và native arguments.
- [Microsoft Learn — Wait-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/wait-process) — chờ process.
- [Microsoft Learn — Stop-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/stop-process) — dừng process và cảnh báo phạm vi.
- [Microsoft Learn — about_Trap](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_trap) — PowerShell script error handling khác POSIX trap.
- [Microsoft Learn — Start-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/start-job) — PowerShell background jobs.
- [Microsoft Learn — ProcessStartInfo](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo) — native process launch, I/O redirection và arguments.
- [Microsoft Learn — Process.WaitForExit](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.waitforexit) — synchronization và timeout.
- [Microsoft Learn — Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) — Windows process grouping và resource limits.
- [Microsoft Learn — Console Control Handlers](https://learn.microsoft.com/en-us/windows/console/console-control-handlers) — Windows console control events.
- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — CMD command processor, exit status và batch mode.
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) — service lifecycle.
- [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html) — service process kill policy.
- [Docker — Stop container](https://docs.docker.com/reference/cli/docker/container/stop/) — stop signal và grace.
- [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — graceful termination và termination grace.
- [Python subprocess](https://docs.python.org/3/library/subprocess.html) — process invocation, communicate, timeout và exit codes.
