# Thiết kế dọn dẹp khi script bị ngắt

## 1. Bối cảnh bài thực hành

Một script tự động hóa có thể tạo thư mục tạm, viết dữ liệu trung gian, khởi chạy tiến trình con rồi xuất bản kết quả. Trong lần chạy bình thường, mọi bước đều hoàn tất; khi người dùng nhấn `Ctrl+C`, hệ thống gửi `SIGTERM`, tiến trình báo lỗi hoặc hết thời gian chờ, **script vẫn phải cố gắng giải phóng tài nguyên do chính nó sở hữu**.

Bài **“Thiết kế dọn dẹp khi script bị ngắt”** thuộc chương **Thực hành**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là vận dụng kiến thức về shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và điều khiển tiến trình. Ta sẽ triển khai một quy trình dọn dẹp có thể kiểm thử bằng **Bash**, đối chiếu cách làm bằng **PowerShell**, rồi thiết kế ma trận kiểm tra và quy trình phục hồi nếu process bị dừng cưỡng bức.

Điểm cần chứng minh không phải “handler đã in một dòng cleanup”, mà là **mã thoát phản ánh đúng nguyên nhân, child không còn làm việc ngoài dự định, tài nguyên tạm không bị bỏ quên hoặc xóa nhầm và output chưa hoàn thành không bị công bố**.

## 2. Kết quả học tập có thể đo

Sau bài này, người học có thể:

1. Lập bảng tài nguyên mà một lần chạy sở hữu: file, directory, process, handle, lock và output staging.
2. Mô tả ranh giới giữa **yêu cầu hủy**, **tiến trình dừng thực sự** và **cleanup hoàn thành**.
3. Tạo một workspace tạm mới bằng `mktemp -d` khi utility phù hợp có sẵn.
4. Viết Bash `trap EXIT`, `trap INT` và `trap TERM` không che mất mã thoát chính.
5. Chỉ gửi tín hiệu cho process do chính bài thử khởi chạy; chờ `wait` đúng PID.
6. Kiểm chứng cleanup ở success, lỗi ứng dụng, TERM, Ctrl+C và timeout.
7. Phân biệt những trường hợp mà `SIGKILL`/process crash khiến trap không thể chạy.
8. Sử dụng `try/finally`, `Dispose`, `Wait-Job` và `Stop-Job` trong PowerShell theo phạm vi ownership.
9. Hiểu vì sao timeout giới hạn **thời gian chờ** chưa chắc đã dừng child.
10. Thiết kế checklist, log event tối thiểu và kết quả PASS/FAIL có thể quan sát lại.

## 3. Phạm vi và quy tắc an toàn

**Chỉ chạy bài tập trong môi trường thực hành được phép.** Các đoạn thao tác thật chỉ tạo thư mục/tệp tạm riêng hoặc một process `sleep`/job thử do chúng tự tạo, không yêu cầu quyền quản trị.

- Không dùng `sudo`, `Run as administrator` hoặc thay ACL hệ thống.
- Không gửi tín hiệu tới PID không do chính bài tạo; không dùng `killall`, `pkill -f` hoặc `Stop-Process -Name` theo tên phổ biến.
- Không xóa `/tmp`, `$TMPDIR`, `$env:TEMP` hay một directory dùng chung.
- Không dùng `rm -rf` với path nhận từ người dùng hoặc path chưa được xác thực.
- Không thực hành force-kill terminal hiện tại, CI runner, service hoặc container production.
- Dùng **dữ liệu giả**, không bật shell xtrace/transcript cho script chứa secret.
- Không giả Unix Bash và Windows PowerShell xử lý signals, child process hay permissions giống nhau.

Các đoạn có chú thích “pseudocode” **không phải chương trình có thể chạy**. Những tình huống force-kill/crash sẽ được phân tích trên giấy hoặc thực hiện trong sandbox riêng có supervisor, không phá máy đang làm việc.

## 4. Chuẩn bị môi trường thực hành

Nhánh Bash cần Bash và các tiện ích `mktemp`, `rm`, `rmdir`, `sleep`, `kill` theo semantics của hệ đang dùng. Ví dụ tập trung vào Linux/Unix có `mktemp -d` hỗ trợ template dạng `NAME.XXXXXXXX`. Với macOS, BSD hoặc BusyBox, kiểm tra cú pháp `mktemp` trước khi chạy; không khẳng định mọi implementation chấp nhận mọi flag.

Nhánh PowerShell cần Windows PowerShell 5.1 hoặc PowerShell 7+ có cmdlets `Start-Job`/`Wait-Job`/`Stop-Job` khi thực hành job, cùng .NET APIs phù hợp. `Start-Job` có thể không khả dụng ở mọi restricted host; nếu thiếu, ghi “SKIPPED: host không hỗ trợ” thay vì thay đổi chính sách máy.

Không cần mạng, database, cloud credentials hay quyền sửa cấu hình shell lâu dài. Có thể làm nhánh Bash và nhánh PowerShell độc lập; mỗi nhánh dùng **tài nguyên thử nghiệm của chính mình**.

## 5. Kiến trúc bài lab

```mermaid
flowchart TD
    A["Harness/terminal thử nghiệm"] --> B["Script đang chạy"]
    B --> C["Private temp workspace"]
    B --> D["Child thử nghiệm nếu có"]
    B --> E["Handler EXIT/TERM/INT"]
    D --> E
    E --> F["Stop/reap child"]
    F --> G["Xóa file do job tạo"]
    G --> H["Đóng workspace khi rỗng"]
    H --> I["Báo exit reason + cleanup"]
    A --> J["Observer độc lập"]
    J --> K["Kiểm tra exit code, path và child"]
```

Đây là kiến trúc **theo trách nhiệm**, không phải đường đi của một SIGINT cụ thể. Terminal, shell, child process và runner có thể nhận những tín hiệu khác nhau tùy foreground process group, wrapper và host.

## 6. Chọn điều kiện PASS trước khi viết code

| Case | Kích hoạt | Kết quả chính | Hậu điều kiện |
|---|---|---|---|
| S1 | Script hoàn tất | Exit 0 | Không còn workspace của run |
| F1 | Script cố ý lỗi | Nonzero theo hợp đồng | Không còn workspace của run |
| C1 | TERM vào Bash parent của lab | Status hủy đã định nghĩa | Child do lab tạo đã kết thúc, workspace được dọn khi trap chạy |
| C2 | Ctrl+C từ terminal | Có thể khác C1 do process group | Không nhầm child hoặc tài nguyên của người khác |
| T1 | Supervisor timeout | Có trạng thái timeout riêng | Child được stop/reap theo policy |
| K1 | Parent bị kill/crash | Handler có thể không chạy | External observer phát hiện residual resources |
| P1 | Bị ngắt sau commit | Không hủy output đã commit | Chỉ xóa staging chưa chuyển owner |
| X1 | Cleanup tự lỗi | Không báo success giả | Phân biệt lỗi chính và lỗi dọn dẹp |

Một bài thử không có **hậu điều kiện quan sát được** rất dễ nhận nhầm một dòng log “cleanup requested” là thành công.

## 7. Tài nguyên nào thực sự thuộc lần chạy?

Ví dụ job tạo:

```text
temp root (dùng chung, không thuộc job)
    └── cleanup-lab.<random>   ← directory của đúng run
           ├── input.txt      ← file của run
           └── output.part    ← file chưa công bố

child process PID = giá trị trả trực tiếp khi spawn
published output = không tạo trong bài cơ bản
```

**Chỉ** hai file và directory mới tạo nằm trong phạm vi xóa của cleanup. Temp root thuộc OS/runner, không được xóa. PID của child chỉ đáng tin khi được nhận trực tiếp từ lời gọi tạo process và theo dõi trong vòng đời ấy; không lấy PID từ một chuỗi tùy ý.

Nếu project thật có published output, nó sẽ chuyển sang trách nhiệm của publisher sau điểm commit, **không còn là file tạm được phép xóa vô điều kiện**.

## 8. Ngắt mềm, timeout và ngắt cưỡng bức là các nhánh khác nhau

| Tác nhân | Cơ chế điển hình trên Unix | Có thể chạy cleanup trong process? |
|---|---|---|
| Lỗi lệnh bình thường | `exit N`/`set -e` khi áp dụng | Có, nếu handler đã đăng ký và shell thoát hợp lệ |
| Người dùng ngắt | `SIGINT`, thường tới foreground process group | Có thể, tùy tín hiệu đến đâu |
| Runner yêu cầu dừng | `SIGTERM` hoặc API stop | Có thể |
| Hết hạn nhưng supervisor chỉ ngừng chờ | Không có signal đến worker | **Không tự kích hoạt** cleanup |
| Force-kill | `SIGKILL` | Không |
| Crash/mất điện | Process không còn thực thi | Không |

Không bao giờ xây quy tắc “bắt tất cả tín hiệu”. `SIGKILL` và `SIGSTOP` không thể bị catch/trap. Ở Windows, event đóng console, `Stop-Process` và Windows Job Objects có hợp đồng riêng; không áp mã POSIX 130/143 máy móc.

## 9. Hai nguyên tắc kỹ thuật của bài

**Thứ nhất: đăng ký cleanup ngay sau khi đã tạo tài nguyên đầu tiên.** Nếu tạo directory xong mới chạy nhiều lệnh rồi đăng ký trap, một lỗi ở khoảng giữa có thể để lại directory không ai dọn.

**Thứ hai: cleanup phải có giới hạn ownership và thứ tự phụ thuộc.** Trong bài, stop/wait child trước khi xóa `output.part`; đóng handles trước khi xóa file đang mở trên Windows. Nếu xuất hiện file không biết thuộc ai trong workspace, báo lỗi thay vì xóa đệ quy cho xong.

Dùng quote quanh mọi path có spaces; dùng `--` ở command hỗ trợ để tránh filename bắt đầu bằng dấu gạch bị hiểu như option.

## 10. Mã thoát chính và trạng thái cleanup

Ta cần lưu **mã lỗi gốc** ngay đầu handler, trước khi bất kỳ lệnh logging/cleanup nào thay `$?`. Với kịch bản lỗi chính nonzero, không nên biến nó thành 0 chỉ vì xóa file thành công.

Một policy có thể là:

```text
main_status = 0; cleanup ok    → return 0
main_status = N; cleanup ok    → return N
main_status = 0; cleanup fail  → return 70 (mã nội bộ của lab)
main_status = N; cleanup fail  → return N, ghi cleanup_warning riêng
```

Mã 70 ở đây chỉ là **quy ước do bài lab đặt**, không phải mã lỗi cleanup chuẩn của mọi shell/tool. Trong sản phẩm, hãy chọn error contract thống nhất với scheduler.

## 11. Phác thảo state machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: ready
    RUNNING --> FAILED: command error
    RUNNING --> CANCEL_REQUESTED: INT/TERM
    RUNNING --> SUCCEEDED: work finished
    RUNNING --> TIMED_OUT: supervisor deadline
    FAILED --> CLEANING
    CANCEL_REQUESTED --> CLEANING
    SUCCEEDED --> CLEANING
    TIMED_OUT --> CLEANING
    CLEANING --> EXITED: resources closed
    CLEANING --> RECOVERY_NEEDED: cleanup incomplete
    RUNNING --> RECOVERY_NEEDED: force kill/crash
    EXITED --> [*]
    RECOVERY_NEEDED --> [*]
```

Các tên trạng thái `TIMED_OUT` và `RECOVERY_NEEDED` trong sơ đồ là **logic của hệ điều phối**: một process đã bị kill không tự cập nhật được state, nên observer bên ngoài phải kết luận. Không coi sơ đồ Mermaid là implementation tự động của các event ấy.

## 12. Chọn cấu trúc logging có thể kiểm tra nhưng không lộ dữ liệu

Ta chỉ log **những trường được phép**:

```text
EVENT mode=hold
EVENT ready
EVENT signal=TERM
EVENT cleanup_started
EVENT child_reaped
EVENT cleanup_status=ok
```

Trong lab, `mode` nằm trong allowlist `success/fail/hold`, không chứa token hoặc path người dùng tùy ý. Để xác minh file thực sự đã biến mất, observer có thể cần biết path do lab tạo; nếu log path, giữ log trong môi trường thực hành và không đăng public artifact.

**Không bật `set -x` trong bài dùng secrets thật.** Trace sau expansion có thể ghi token dù source chỉ có `"$TOKEN"`.

## 13. Thực hành 1 — lưu thành một script Bash độc lập

Trong **thư mục bài tập do bạn sở hữu**, tạo file `cleanup_lab.sh` với nội dung ở mục tiếp theo và chạy bằng Bash:

```bash
bash ./cleanup_lab.sh success
```

Không cần đổi shell mặc định hay dùng `chmod +x`: gọi `bash` trực tiếp làm rõ interpreter. Nếu môi trường không có Bash, hãy dùng nhánh PowerShell ở phần sau; không cố chạy Bash syntax bằng `sh`/CMD.

Các lệnh trong bài chỉ sử dụng temp directory mới do chính script tạo. **Không copy ví dụ cleanup sang project production** khi chưa thay tên tài nguyên, chính sách timeout và stop protocol theo môi trường đích.

## 14. Mẫu hoàn chỉnh: Bash cleanup theo ownership và status

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

mode="${1:-success}"
case "$mode" in
    success|fail|hold) ;;
    *) printf 'usage: %s {success|fail|hold}\n' "$0" >&2; exit 64 ;;
esac

temp_root="${TMPDIR:-/tmp}"
if [[ "$temp_root" != /* || ! -d "$temp_root" ||
      ! -w "$temp_root" || ! -x "$temp_root" ]]; then
    printf 'ERROR: unsuitable absolute temp root\n' >&2
    exit 73
fi

workdir="$(mktemp -d "${temp_root%/}/cleanup-lab.XXXXXXXX")" || exit 73
child_pid=''

cleanup() {
    local original=$?
    local cleanup_error=0
    trap - EXIT
    trap '' INT TERM
    printf 'EVENT cleanup_started\n' >&2

    if [[ -n "$child_pid" ]]; then
        kill -TERM "$child_pid" 2>/dev/null || :
        if wait "$child_pid"; then :; else :; fi
        child_pid=''
        printf 'EVENT child_reaped\n' >&2
    fi

    if ! rm -f -- "$workdir/input.txt" "$workdir/output.part"; then
        cleanup_error=1
    fi
    if ! rmdir -- "$workdir"; then
        cleanup_error=1
    fi

    if (( cleanup_error == 0 )); then
        printf 'EVENT cleanup_status=ok\n' >&2
    else
        printf 'EVENT cleanup_status=failed\n' >&2
        if (( original == 0 )); then original=70; fi
    fi
    exit "$original"
}

trap cleanup EXIT
trap 'printf "EVENT signal=INT\n" >&2; exit 130' INT
trap 'printf "EVENT signal=TERM\n" >&2; exit 143' TERM

printf 'EVENT mode=%s\n' "$mode" >&2
printf 'EVENT workspace=%s\n' "$workdir" >&2

printf 'only fake content\n' > "$workdir/input.txt"

case "$mode" in
    success)
        printf 'validated result\n' > "$workdir/output.part"
        ;;
    fail)
        printf 'EVENT injected_failure\n' >&2
        exit 23
        ;;
    hold)
        sleep 20 &
        child_pid=$!
        printf 'EVENT ready\n' >&2
        wait "$child_pid"
        child_pid=''
        printf 'validated result\n' > "$workdir/output.part"
        ;;
esac

printf 'EVENT operation_completed\n' >&2
```

**Bản mẫu cố ý giới hạn:** child duy nhất là `sleep` có thể nhận TERM; cleanup `wait` không có grace timeout riêng. Đừng xem đây là supervisor đủ mạnh cho child cố tình ignore TERM, daemonize hoặc spawn grandchildren. Nếu cần xử lý process tree và thời gian chờ hữu hạn, dùng runtime/supervisor hỗ trợ và test riêng.

## 15. Vì sao sử dụng `set -euo pipefail` nhưng vẫn kiểm tra lỗi thủ công?

Bash có thể dừng khi một command thất bại với `set -e` ở các ngữ cảnh được áp dụng, nhưng `errexit` có **ngoại lệ** trong `if`, các phần của `&&`/`||`, pipeline và function calls. `set -u` phát hiện một số biến chưa đặt; `pipefail` thay cách pipeline trả status.

Trong bài, cleanup kiểm tra các lệnh có thể lỗi bằng:

```bash
if ! rmdir -- "$workdir"; then
    cleanup_error=1
fi
```

Bài **không** dùng `rc=$?` sau toán tử `!` để lấy mã lỗi gốc của lệnh bị đảo trạng thái. Cleanup chỉ cần cờ Boolean thất bại; mã lỗi của công việc chính đã được chụp ngay khi vào handler.

Không giả `set -e` có thể thay toàn bộ chiến lược báo lỗi, rollback hoặc hủy child.

## 16. Giải thích đường tạo tài nguyên và thời điểm đăng ký trap

Đọc bốn dòng liên tiếp:

```bash
workdir="$(mktemp -d "${temp_root%/}/cleanup-lab.XXXXXXXX")" || exit 73
child_pid=''
trap cleanup EXIT
trap 'printf "EVENT signal=TERM\n" >&2; exit 143' TERM
```

`mktemp -d` cố tạo directory mới bằng một tên không trùng, thường có quyền hạn chế theo utility và umask. `workdir` nhận **đúng path đã được cấp**, không tự ghép một tên dự đoán. Nếu tạo thất bại, script exit 73 và **không** đăng ký một cleanup giả cho tài nguyên không tồn tại.

Ngay sau khi thành công, script khai báo owner state và trap. Khoảng trống giữa tạo directory và đăng ký trap được giữ ngắn nhưng **không thể loại bỏ hoàn toàn** bằng shell-level code nếu process bị kill đúng thời điểm; hệ thống thật vẫn cần external orphan recovery.

Dấu `"..."` quanh path ngăn Bash chia path có spaces thành nhiều đối số; quoting **không tự xác nhận quyền thư mục** nên bài còn kiểm tra root và dựa vào `mktemp`.

## 17. Thực hành 2 — chạy nhánh success và đọc event log

Chạy:

```bash
bash ./cleanup_lab.sh success
printf 'exit_code=%s\n' "$?"
```

Kỳ vọng logic (giá trị path ngẫu nhiên sẽ khác):

```text
EVENT mode=success
EVENT workspace=/tmp/cleanup-lab.<unique>
EVENT operation_completed
EVENT cleanup_started
EVENT cleanup_status=ok
exit_code=0
```

Vì script ghi event lên stderr, khi terminal gộp stdout/stderr, thứ tự hiển thị có thể khác nếu command/collector buffering. Đừng assert tên directory là một chuỗi cố định.

**Hậu kiểm:** path `EVENT workspace=...` của lần chạy đó không còn tồn tại sau khi script hoàn tất và directory dọn thành công; nếu path còn, không coi test PASS chỉ vì exit_code=0.

## 18. Thực hành 3 — nhánh lỗi chính nhưng cleanup vẫn chạy

Chạy:

```bash
bash ./cleanup_lab.sh fail
rc=$?
printf 'observed_main_status=%s\n' "$rc"
```

Kỳ vọng:

```text
EVENT mode=fail
EVENT injected_failure
EVENT cleanup_started
EVENT cleanup_status=ok
observed_main_status=23
```

Dòng `EVENT workspace=...` vẫn xuất hiện nhưng không cần chép lại path cố định vào test. Lệnh `exit 23` là lỗi **được cố ý tạo cho lab**, không phải lỗi hệ thống.

Nếu một bản script sửa lỗi trả `0` vì cleanup dùng `exit 0`, test sẽ phát hiện. Nếu status là 70, đó là nhánh cleanup thất bại theo policy của lab và cần điều tra resource ownership/permissions trước khi tuyên bố pass.

## 19. Thực hành 4 — kiểm tra không xóa nhầm file ngoài workspace

Script mẫu chỉ gọi:

```bash
rm -f -- "$workdir/input.txt" "$workdir/output.part"
rmdir -- "$workdir"
```

Nó **không** dùng:

```bash
# KHÔNG CHẠY: xóa temp root hoặc xóa theo glob không được kiểm soát
# rm -rf "$TMPDIR"
# rm -rf /tmp/cleanup-lab.*
```

Hãy trả lời bằng văn bản: nếu `workdir` là `/tmp/cleanup-lab.ABC12345` và ở cùng `/tmp` có `other-job.txt`, cleanup có động tới `other-job.txt` không? **Không**, vì path đích giới hạn bên trong directory được tạo.

Nếu trong `workdir` xuất hiện file ngoài danh sách mà script không biết ai tạo, `rmdir` thất bại, báo cleanup lỗi; nó không tự xóa file lạ.

## 20. Phân tích handler nhận TERM

```bash
trap 'printf "EVENT signal=TERM\n" >&2; exit 143' TERM
trap cleanup EXIT
```

Khi shell **thực sự thực thi trap TERM**, handler ghi event rồi yêu cầu `exit 143`; nhờ đó handler `EXIT` tiếp tục cleanup và giữ reason hủy. Đây là một **quy ước trong script mẫu**, không là tiêu chuẩn mọi scheduler hoặc OS đều dùng.

TERM có thể đến lúc Bash đang đợi foreground child, và xử lý trap có thể bị trì hoãn. Trong mode `hold`, script chạy `sleep` nền và `wait`, tạo điều kiện kiểm soát cancellation từ harness. **Không dùng kết quả TERM vào parent để suy chắc Ctrl+C từ terminal foreground có hành vi giống hệt**.

## 21. Cơ chế quản lý direct child trong mode hold

```bash
sleep 20 &
child_pid=$!
printf 'EVENT ready\n' >&2
wait "$child_pid"
child_pid=''
```

`$!` là PID của job/process vừa được khởi chạy ở background theo semantics Bash. `wait` chờ direct child, nhưng **không** có timeout mặc định. Khi TERM khiến shell thực thi trap rồi exit, `cleanup` dùng `child_pid` đã lưu để gửi TERM cho child và `wait` nó.

Giả thiết của lab: `sleep` hợp tác với TERM, không sinh grandchildren và không có IPC phức tạp. Nếu child có thể ignore TERM, cleanup `wait` sẽ chờ quá lâu; production cần **grace deadline và force-stop chính xác** do supervisor quản lý.

Không dùng `kill -0` làm bằng chứng một PID ngẫu nhiên thuộc job: `kill -0` chỉ kiểm tra tồn tại/quyền tương ứng và có nguy cơ PID reuse. Bài luôn lấy PID ngay từ lời gọi spawn của chính nó.

## 22. Thực hành 5 — gửi TERM từ một Bash parent chỉ cho child của lab

Trong thư mục chứa `cleanup_lab.sh`:

```bash
bash ./cleanup_lab.sh hold &
lab_pid=$!

# Cho parent thử nghiệm cơ hội khởi tạo; bài dưới sẽ có cách đồng bộ READY.
sleep 1
kill -TERM "$lab_pid"
if wait "$lab_pid"; then
    observed=0
else
    observed=$?
fi
printf 'observed_exit=%s\n' "$observed"
```

Nếu script đã đăng ký handler trước TERM và chưa kết thúc, kỳ vọng `observed_exit=143`, cùng `EVENT signal=TERM`, `EVENT child_reaped` và `cleanup_status=ok`.

Đây là cách thử **đơn giản** nhưng có race startup trên máy quá chậm; không coi một lần fail sát thời điểm khởi động là lỗi cleanup. Cách đồng bộ với event `READY`, timeout và một harness tự sở hữu log được trình bày sau.

**Chỉ gửi TERM tới `$lab_pid` vừa lưu**; không đưa PID do người khác gửi tới vào `kill`.

## 23. Tại sao không dùng `kill -9` để thử cleanup thành công?

`SIGKILL` không thể được bắt, chặn hoặc xử lý bằng Bash trap. Vì thế ép KILL parent rồi trông chờ `EVENT cleanup_status=ok` là một test **sai hợp đồng**.

```text
TERM test:  yêu cầu dừng → handler có cơ hội chạy → quan sát cleanup
KILL test:  parent dừng cưỡng bức → handler không chạy → observer/reaper kiểm tra phần còn lại
```

Nếu bài học về crash recovery yêu cầu thử KILL thật, phải dùng một **harness bên ngoài có quyền sở hữu process/test workspace**, giới hạn cẩn thận và cleanup hậu kiểm. Ở bài cơ bản, chỉ phân tích KILL trên giấy để tránh dừng nhầm tiến trình làm việc khác.

## 24. Ctrl+C khác TERM gửi từ parent

Khi script chạy trực tiếp trong terminal, `Ctrl+C` thường gây `SIGINT` tới foreground process group, không phải một lời gọi `kill -TERM PID`. Nếu child là lệnh foreground, cả parent/child có thể chịu tác động; với background child và job control tắt, một số signals bị ignore theo semantics shell.

Vì vậy test ghi rõ cách kích hoạt:

| Cách thử | Mục tiêu | Điều có thể chứng minh |
|---|---|---|
| `kill -TERM "$lab_pid"` | Parent test script vừa tạo | TERM trap và cleanup parent theo mode lab |
| Nhấn `Ctrl+C` | Foreground process group của terminal | Signal propagation/cancellation tương tác |
| CI cancel button | Runner/job wrapper | Hành vi CI runner, thường có grace/kill riêng |
| Force kill | Process đích | Không trông chờ in-process cleanup |

Chỉ nhấn Ctrl+C khi script lab đang chạy foreground trong terminal thử, không ngắt task production. Không gán một exit code cụ thể là “bắt buộc đúng” cho mọi shell/terminal khi user interrupt.

## 25. Thực hành 6 — viết harness có đồng bộ READY

Một bài test chỉ `sleep 1` rồi gửi TERM có thể gặp race nếu máy đang tải nặng và script chưa kịp đăng ký trap. Dùng sự kiện `EVENT ready` sau khi khởi tạo child để biết script đã đi tới đúng checkpoint.

Tạo file `verify_cleanup.sh` trong **thư mục bài thực hành** (không đặt vào `/tmp` có tên cố định). Nó chỉ điều khiển **một Bash process do chính harness khởi chạy**:

```bash
#!/usr/bin/env bash
set -uo pipefail
umask 077

test_root="$(mktemp -d "${TMPDIR:-/tmp}/verify-lab.XXXXXXXX")" || exit 2
owned_pid=''

finish() {
    local rc=$?
    trap - EXIT
    trap '' INT TERM
    if [[ -n "$owned_pid" ]]; then
        kill -TERM "$owned_pid" 2>/dev/null || :
        wait "$owned_pid" 2>/dev/null || :
    fi
    rm -f -- "$test_root/run.log" || :
    rmdir -- "$test_root" || :
    exit "$rc"
}
trap finish EXIT

bash ./cleanup_lab.sh hold > "$test_root/run.log" 2>&1 &
owned_pid=$!

ready=0
for ((i = 0; i < 80; i++)); do
    if grep -Fxq 'EVENT ready' "$test_root/run.log"; then
        ready=1
        break
    fi
    if ! kill -0 "$owned_pid" 2>/dev/null; then
        break
    fi
    sleep 0.1
done

if (( ready == 0 )); then
    printf 'FAIL: child did not report READY\n' >&2
    exit 1
fi

printf 'HARNESS: READY observed, requesting TERM\n'
if ! kill -TERM "$owned_pid"; then
    printf 'FAIL: unable to send TERM to owned process\n' >&2
    exit 1
fi

if wait "$owned_pid"; then
    observed=0
else
    observed=$?
fi
owned_pid=''

workspace=''
while IFS= read -r line; do
    case "$line" in
        'EVENT workspace='*) workspace="${line#EVENT workspace=}" ;;
    esac
done < "$test_root/run.log"

if (( observed != 143 )) ||
   ! grep -Fxq 'EVENT cleanup_status=ok' "$test_root/run.log" ||
   [[ -z "$workspace" || -e "$workspace" ]]; then
    printf 'FAIL: status/cleanup/postcondition mismatch\n' >&2
    cat -- "$test_root/run.log" >&2
    exit 1
fi

printf 'PASS: TERM exit=143, workspace absent\n'
```

**Điều kiện của bài:** `grep`, `cat`, `mktemp`, `rm`, `rmdir` và `sleep` có trên máy thử, với semantics phù hợp. File `run.log` được tạo trong một directory riêng do harness cấp. Đoạn không dùng `sudo`, không kill theo tên process và không động tới tệp của project ngoài hai scripts người học tự tạo.

## 26. Vì sao harness phải lưu riêng PID và path?

`owned_pid` lấy từ `$!` ngay sau khi harness khởi chạy `bash ./cleanup_lab.sh hold`. Nó không được lấy từ tên `bash` vì máy có thể chạy rất nhiều Bash processes khác.

`workspace` là path mà **script con vừa tạo** và in trong log giả do lab kiểm soát. Harness đọc log để xác minh path **không còn tồn tại**, chứ không dùng path ấy làm đích cho một lệnh xóa đệ quy.

Có hai lớp tài nguyên:

| Lớp | Tài nguyên | Cleanup owner |
|---|---|---|
| Script được test | `cleanup-lab.XXXXXXXX`, child `sleep` | `cleanup_lab.sh` |
| Harness | `verify-lab.XXXXXXXX`, file `run.log`, PID của script | `verify_cleanup.sh` |

Nếu script được test không cleanup đúng, harness **chỉ báo FAIL**, không cố xóa hộ một path tùy ý trích từ log; việc đó cần một recovery policy đã được ủy quyền. Phân biệt **quan sát** và **sở hữu quyền xóa** là bài học an toàn quan trọng.

## 27. Giải thích giới hạn của READY polling

Mặc dù `READY` giúp giảm race, harness không chứng minh mọi trường hợp concurrency đều đã được kiểm tra:

- `grep` kiểm tra nội dung log file do lab tạo; chỉ chấp nhận event marker cố định, không đưa dữ liệu user chưa tin cậy vào parser.
- `sleep 0.1` tạo nhịp polling; thời gian thực tế tùy scheduler.
- Tối đa 80 lần polling tạo **giới hạn hữu hạn**; nếu READY chưa xuất hiện thì báo FAIL.
- `kill -0` chỉ được dùng để kiểm tra PID do harness tự tạo **trong vòng đời ngắn**, không dùng làm bằng chứng identity tổng quát.
- Sau khi yêu cầu TERM, `wait` trong harness chưa có một **outer timeout**; script lab hợp tác với TERM nên không chờ vô hạn theo giả thiết của bài.

Nếu chuyển harness sang process có thể ignore TERM hoặc spawn grandchildren, phải có external supervisor/job runner deadline và recovery theo đúng OS; không sử dụng code này như một library quản lý process tree production.

## 28. Thực hành 7 — chạy harness và đọc điều kiện PASS

Chạy:

```bash
bash ./verify_cleanup.sh
printf 'harness_exit=%s\n' "$?"
```

Kết quả hợp lệ thường có:

```text
HARNESS: READY observed, requesting TERM
PASS: TERM exit=143, workspace absent
harness_exit=0
```

Một kết quả FAIL sẽ in log của **script lab dùng dữ liệu giả**, không chứa credentials. Không xem đây là quyền được dump log của job thật, vì ngoài thực hành log có thể chứa secret, path hoặc dữ liệu khách hàng.

**Ba điểm assert quan trọng:** status 143, event cleanup đã hoàn thành, và path đã biến mất. Trong hệ thống nghiêm ngặt hơn còn cần kiểm tra child `sleep` đã reaped, deadline tổng và không còn uncommitted output. Trong ví dụ này event `child_reaped` cho thấy code path, nhưng **không thay** quan sát process khi cần chứng minh ở môi trường đối kháng.

## 29. Thực hành 8 — cố ý thay một dòng và dự đoán lỗi test

Trong một **bản sao bài lab**, thử sửa handler:

```bash
# MẪU SAI, chỉ dùng để phân tích:
# cleanup() {
#   exit 0
# }
```

Nếu script nhận TERM rồi cleanup luôn exit 0, harness sẽ thấy `observed != 143` và báo FAIL. Nếu handler bỏ `rmdir` mà vẫn in cleanup_status=ok, harness phát hiện **workspace còn tồn tại**.

Mục tiêu là thấy vì sao một test phải kiểm tra **cả kết quả trả về và trạng thái thật**, không chỉ một log message do cùng script sinh ra. Đừng thử “làm bài PASS” bằng cách xóa thủ công workspace trước khi harness kiểm tra: hành động đó che bug và sai ownership.

## 30. Khi script con bị lỗi ngay trước READY

Giả sử `mktemp -d` thất bại vì temp root không writable. Script con chưa in `READY`. Harness sẽ:

1. Kiểm tra log và thấy không có marker.
2. Có thể quan sát PID không còn chạy.
3. Báo FAIL vì precondition của case TERM không đạt.
4. Cleanup **directory log riêng của harness** trong EXIT handler.

Nó không gửi TERM cho một PID khác chỉ vì command hiện tại đã kết thúc. Nếu lỗi phát sinh trong startup, hãy thêm **một case riêng** kiểm thử lỗi startup; không gọi đó là thất bại của TERM cleanup.

Đây là lý do tách các failure modes: không trộn lỗi dependency/environment với lỗi logic khi bị ngắt.

## 31. Thực hành 9 — đo tình huống timeout bằng GNU `timeout`

Nếu môi trường có **GNU coreutils `timeout`**, có thể thử:

```bash
timeout --signal=TERM --kill-after=2s 1s bash ./cleanup_lab.sh hold
rc=$?
printf 'wrapper_exit=%s\n' "$rc"
```

Trong chế độ thường của GNU `timeout`, **124** thường là mã biểu thị deadline của wrapper đã hết; có các mã khác cho lỗi wrapper, child hoặc trường hợp bị KILL, và `--preserve-status` thay đổi kết quả.

Đoạn lab đợi child `sleep` bị dừng qua cleanup; không nên giả mọi BSD/macOS/BusyBox có cùng `timeout` options. Test phải kiểm tra **tool implementation/version và hậu điều kiện**, không chỉ `rc=124`.

Quan trọng: gửi TERM cho wrapper/process group có thể khác TERM trực tiếp vào Bash parent. GNU `timeout` có process-group/foreground semantics riêng; test cả hai nếu deployment sử dụng hai cơ chế.

## 32. Hết thời gian chờ chưa hẳn là dừng child

Một API có thể trả về “timeout” chỉ vì **đã ngừng đợi**:

```text
T0: start child
T1: wait_for_child(timeout=1 second)
T2: wait returns TIMEOUT
T3: child continues writing a file
T4: caller starts new attempt
```

Nếu dọn staging ở T2 mà chưa dừng child, child có thể vẫn ghi vào file đang mở hoặc tạo thêm output sau đó. Trên POSIX, `unlink` có thể xóa tên file nhưng open descriptor còn tồn tại; trên Windows, delete có thể bị cản bởi sharing rules.

Thiết kế đúng phải nêu riêng: **request stop → bounded wait → optional force-stop owned child → confirm/reap → cleanup resources**. Trong Bash lab, child là `sleep` hợp tác với TERM; đừng suy nó đại diện cho mọi ứng dụng.

## 33. Thực hành 10 — lập bảng “đã stop” khác “đã dọn”

Điền kết quả cho các trạng thái:

| Sự kiện đã thấy | Có chắc child dừng? | Có chắc workspace đã xóa? |
|---|---|---|
| `kill -TERM "$pid"` trả 0 | Chưa | Chưa |
| `Wait-Job -Timeout` trả `$null` | Chưa | Chưa |
| `EVENT cleanup_started` | Chưa | Chưa |
| `wait "$child_pid"` hoàn tất | Direct child tương ứng đã kết thúc | Chưa |
| `rmdir "$workdir"` thành công | Không nói về process | Directory ấy đã được xóa |
| Process bị KILL | Parent đã chết | Không |
| `finally` có trong source | Không | Không |
| Observer xác nhận child gone + workspace absent | Với scope đã quan sát | Với scope đã quan sát |

Đáp án nằm trong cột hai và ba. Lưu ý “child gone” phải dựa trên identity/handle phù hợp, không chỉ một PID có thể tái sử dụng.

## 34. Thực hành 11 — thử lỗi cleanup qua fake resource, không phá permission

Đừng dùng `chmod 000` trên directory của người khác hoặc làm hỏng ACL chỉ để gây cleanup failure. Có thể giả lập trong một unit test:

```text
FakeFile:
  close()   → success
  remove()  → PermissionDenied

FakeProcess:
  request_stop() → success
  wait()         → exited

Expected:
  main_status=0
  cleanup_status=failed
  final_status=70
  residual_resource_recorded=true
```

Đây là pseudocode và expected contract. Với main status nonzero, final status giữ main reason và ghi cleanup error riêng. Mục đích là kiểm thử **error propagation** mà không thay quyền filesystem ngoài scope.

## 35. Thực hành 12 — hai lần chạy đồng thời cần hai workspace

Chạy hai script trong chế độ success từ cùng một harness/terminal:

```bash
bash ./cleanup_lab.sh success &
first=$!
bash ./cleanup_lab.sh success &
second=$!

wait "$first"
first_rc=$?
wait "$second"
second_rc=$?
printf 'first=%s second=%s\n' "$first_rc" "$second_rc"
```

Nếu không có `set -e` làm dừng đoạn kiểm tra, hai mã thường là 0. Các dòng `EVENT workspace=...` phải cho thấy **hai tên khác nhau**. Vì mỗi process tạo directory độc quyền qua `mktemp -d`, file con `input.txt` có thể có cùng tên mà không đụng giữa hai runs.

Lưu ý test concurrency còn cần quan sát **cả hai workspace đã biến mất**, không chỉ return codes. Khi cần khẳng định collision không thể xảy ra ở mọi tình huống, phải hiểu contract `mktemp` và filesystem đích; một vài lần chạy thành công không phải bằng chứng toán học.

## 36. Thực hành 13 — tên path có khoảng trắng và quoting

Nếu môi trường thử hỗ trợ `TMPDIR` nằm trong một directory **đã được cấp quyền riêng** có spaces, script vẫn dùng:

```bash
workdir="$(mktemp -d "${temp_root%/}/cleanup-lab.XXXXXXXX")"
rm -f -- "$workdir/input.txt" "$workdir/output.part"
rmdir -- "$workdir"
```

Đây là các dòng **minh họa trích từ script**, không có biến `temp_root` nếu chạy rời khỏi phần định nghĩa. Dấu quote giữ cả path thành một argument. Tránh `rm -f $workdir/input.txt` vì word splitting/globbing có thể biến một path thành nhiều đối số.

Không thay giá trị `TMPDIR` vào system-wide profile chỉ để thử; đặt trong **một phiên lab** và chỉ trỏ tới nơi bạn sở hữu.

## 37. Tóm tắt bài Bash trước khi chuyển nền tảng

Ba điều đã được kiểm tra: (1) ở đường thành công/lỗi thường, `EXIT` trap cố dọn đúng files/directory và giữ status; (2) khi TERM đến Bash parent của lab, handler yêu cầu exit 143 rồi `EXIT` cố stop/reap `sleep`; (3) sau force-kill/crash, trap không được bảo đảm và cần observer/reaper bên ngoài.

Bài mẫu **không chứng minh** một child có thể ignore TERM hay spawn grandchildren sẽ dừng đúng hạn. Đó là hợp đồng của một supervisor hoặc runtime có timeout riêng.

## 38. PowerShell: dùng `try/finally` và job object thay vì dịch nguyên Bash traps

| Bash/Unix | PowerShell/.NET | Giới hạn |
|---|---|---|
| `trap cleanup EXIT` | `try/finally` | Không bảo đảm sau force-kill |
| `mktemp` tạo file/dir | `[IO.Path]::GetTempFileName()` tạo file | Vẫn cần ACL/temp-root policy |
| `command &`/`$!` | `Start-Job` hoặc `Start-Process -PassThru` | Job khác native process |
| `wait PID` | `Wait-Job`, `Wait-Process`, `WaitForExit` | Chờ không tự kill |
| `kill -TERM PID` | `Stop-Job`/`Stop-Process`/app stop protocol | Không có signal chung |
| Numeric `$?` | Boolean `$?`, native `$LASTEXITCODE` | Status semantics khác |

Nhánh thực hành PowerShell dùng **background job do chính snippet tạo**, không dùng `Stop-Process -Name` và không dừng tiến trình của người khác.

## 39. Thực hành 14 — chuẩn bị script PowerShell riêng

Trong thư mục thực hành, lưu mã ở mục tiếp theo thành `cleanup_lab.ps1`. Chạy trong một PowerShell session đã cho phép chạy script:

```powershell
& ./cleanup_lab.ps1 -Mode success
```

Hoặc qua **một** launcher tương ứng với môi trường, nếu có:

```text
pwsh -NoProfile -File ./cleanup_lab.ps1 -Mode success
powershell.exe -NoProfile -File .\cleanup_lab.ps1 -Mode success
```

Hai dòng trên là các lựa chọn, không phải yêu cầu chạy đồng thời. Không sửa execution policy của tổ chức, không cần admin và không dùng credentials thật.

## 40. Mẫu hoàn chỉnh: PowerShell tạo/dọn file tạm và PowerShell job

```powershell
param(
    [ValidateSet('success','fail','hold')]
    [string] $Mode = 'success'
)

$ErrorActionPreference = 'Stop'
$ownedFile = $null
$ownedJob = $null
$mainCode = 0
$cleanupFailed = $false

try {
    $ownedFile = [System.IO.Path]::GetTempFileName()
    Write-Output "EVENT mode=$Mode"
    Write-Output "EVENT file=$ownedFile"

    switch ($Mode) {
        'success' {
            Set-Content -LiteralPath $ownedFile -Value 'fake test data' -ErrorAction Stop
            Write-Output 'EVENT operation_completed'
        }
        'fail' {
            throw 'injected application error'
        }
        'hold' {
            $ownedJob = Start-Job -ScriptBlock {
                Start-Sleep -Seconds 20
                'finished'
            }
            Write-Output 'EVENT ready'
            $done = Wait-Job -Job $ownedJob -Timeout 1
            if ($null -eq $done) {
                Write-Output 'EVENT wait_timed_out'
                $mainCode = 124
            }
        }
    }
}
catch {
    if ($mainCode -eq 0) { $mainCode = 23 }
    Write-Output 'EVENT main_failed'
}
finally {
    Write-Output 'EVENT cleanup_started'

    if ($null -ne $ownedJob) {
        try {
            if ($ownedJob.State -in @('Running','NotStarted','Stopping')) {
                Stop-Job -Job $ownedJob -ErrorAction Stop
            }
            Remove-Job -Job $ownedJob -Force -ErrorAction Stop
            Write-Output 'EVENT job_removed'
        }
        catch {
            $cleanupFailed = $true
            Write-Warning 'Could not stop/remove owned lab job'
        }
    }

    if ($null -ne $ownedFile) {
        try {
            Remove-Item -LiteralPath $ownedFile -Force -ErrorAction Stop
            Write-Output 'EVENT file_removed'
        }
        catch {
            $cleanupFailed = $true
            Write-Warning 'Could not delete lab temporary file'
        }
    }

    if ($cleanupFailed) {
        Write-Output 'EVENT cleanup_status=failed'
        if ($mainCode -eq 0) { $mainCode = 70 }
    }
    else {
        Write-Output 'EVENT cleanup_status=ok'
    }
}

Write-Output "EVENT final_code=$mainCode"
exit $mainCode
```

Đây là **lab về PowerShell job lifecycle**, không tự gửi TERM/KILL tới native process và không chứng minh mọi grandchild do job spawn đã dừng. `124` là **quy ước nội bộ bài học** cho wait timeout, không phải vì `Wait-Job` tự có mã GNU `timeout`.

## 41. Vì sao `try/catch/finally` được đặt như vậy?

`try` chứa các thao tác có thể lỗi (tạo file, ghi, spawn/wait). `catch` phân loại main failure thành code 23 nếu không phải wait timeout đã được xử lý. `finally` chỉ dọn đúng **`$ownedJob` và `$ownedFile`** do lần chạy tạo, cố tiếp tục dọn file ngay cả khi stop/remove job lỗi.

`Remove-Item -LiteralPath` tránh hiểu wildcard trong filename; `-ErrorAction Stop` khiến những cmdlet errors tương ứng được xử lý. Sau `finally`, script trả exit code đã tính đến cleanup status. Lưu ý `finally` không được bảo đảm sau host/process force-kill; trên Windows file delete có thể thất bại nếu handle khác còn mở.

## 42. Thực hành 15 — PowerShell thành công

```powershell
& ./cleanup_lab.ps1 -Mode success
Write-Output "observed_exit=$LASTEXITCODE"
```

Kỳ vọng (không tính dòng path ngẫu nhiên):

```text
EVENT mode=success
EVENT operation_completed
EVENT cleanup_started
EVENT file_removed
EVENT cleanup_status=ok
EVENT final_code=0
observed_exit=0
```

**Hậu kiểm:** path từ `EVENT file=...` không còn. Với môi trường cần automation chính xác, nhận path/ID qua test channel tin cậy thay vì parser lỏng lẻo đọc log không kiểm soát.

## 43. Thực hành 16 — PowerShell lỗi chính

```powershell
& ./cleanup_lab.ps1 -Mode fail
Write-Output "observed_exit=$LASTEXITCODE"
```

Kỳ vọng:

```text
EVENT main_failed
EVENT cleanup_started
EVENT file_removed
EVENT cleanup_status=ok
EVENT final_code=23
observed_exit=23
```

`throw` trong nhánh fail là **terminating error có chủ đích**, không giống mọi lỗi không kết thúc từ một cmdlet. Với native CLI, kiểm tra `$LASTEXITCODE` ngay sau invocation theo contract tool; `$?` của PowerShell là Boolean chứ không phải mã Unix.

## 44. Thực hành 17 — `Wait-Job -Timeout` không tự dừng job

```powershell
& ./cleanup_lab.ps1 -Mode hold
Write-Output "observed_exit=$LASTEXITCODE"
```

Kỳ vọng khi `Start-Sleep -Seconds 20` vẫn chưa hoàn thành sau 1 giây:

```text
EVENT ready
EVENT wait_timed_out
EVENT cleanup_started
EVENT job_removed
EVENT file_removed
EVENT cleanup_status=ok
EVENT final_code=124
observed_exit=124
```

Chính code trong `finally` gọi `Stop-Job` cho `$ownedJob` và `Remove-Job`, bởi `Wait-Job -Timeout 1` chỉ giới hạn thời gian chờ. Nếu job hoàn thành sớm vì behavior khác dự kiến, cần ghi nhận thành case riêng chứ không tuyên bố cleanup luôn tạo timeout.

## 45. Đừng cleanup quá rộng bằng PowerShell

```powershell
# KHÔNG chạy trên một session/shared host đang làm việc:
# Get-Job | Stop-Job
# Get-Process powershell | Stop-Process
# Remove-Item -Path "$env:TEMP\*" -Recurse -Force
```

Những lệnh này có thể dừng jobs/processes hoặc xóa files **không thuộc quyền sở hữu của bài**. Bản lab chỉ dùng object được tạo trong code: `$ownedJob` và `$ownedFile`.

Ngay cả temp root có ACL chung, chỉ xóa path mà job sở hữu. Với môi trường có đối thủ thay path trong directory giữa open và delete, cần private root và an toàn dựa trên handle/ACL; script minh họa không phải là giải pháp bảo mật toàn diện cho hệ đa người dùng.

## 46. `GetTempFileName()` khác `GetRandomFileName()`

```powershell
$root = [IO.Path]::GetTempPath()
$candidate = [IO.Path]::GetRandomFileName()
Write-Output "Temp root: $root"
Write-Output "Candidate only: $candidate"
```

`GetTempPath` chọn root. `GetRandomFileName` **chỉ trả một tên**, chưa mở file. Nếu dùng `Test-Path` rồi mới `Set-Content` vào tên ấy, có race TOCTOU. Ngược lại, `GetTempFileName` tạo **file mới** theo API runtime.

Khi cần chống race đối kháng, dùng exclusive-create API như `FileMode.CreateNew` cùng private ACL, không chỉ random string.

## 47. PowerShell job khác native process

`Stop-Job` quản lý job object do `Start-Job` tạo. Nếu job bên trong gọi một native program sinh descendants, không thể kết luận `Stop-Job` dừng **mọi descendant**.

Với native process, dùng process object từ `Start-Process -PassThru`/`System.Diagnostics.Process`; `WaitForExit(milliseconds)` chỉ **đợi trong giới hạn**, không tự kill; `Stop-Process` có thể dừng cưỡng bức và không phải graceful protocol. Trên Windows, Job Objects và console control events có mô hình khác Unix process groups.

Bài này cố ý kiểm thử **job lifecycle**, không giả tương đương với Bash `SIGTERM` của direct child.

## 48. Vì sao Ctrl+C trong PowerShell là case riêng?

Trong PowerShell host, Ctrl+C có thể yêu cầu dừng pipeline. Trình tự `finally`, jobs đang chạy, exit status và forwarding tới native child phụ thuộc host/runtime và cách script được khởi chạy.

Không chuyển nguyên mẫu `trap 'exit 130' INT` sang Windows PowerShell rồi coi đúng. Nếu cần đo Ctrl+C thực, tạo process PowerShell **riêng trong môi trường test cô lập**, dùng một supervisor có quyền, rồi quan sát resources từ bên ngoài. Không force-stop terminal đang làm việc hoặc dừng service thật để làm bài.

## 49. Bài mở rộng 1 — ngắt trước và sau khi tạo workspace

Trong Bash sample, tín hiệu có thể đến:

```text
A: trước khi mktemp -d
B: sau mktemp -d thành công, trước trap EXIT
C: sau trap, trước input.txt
D: khi child sleep đang chạy
E: sau khi output.part được ghi
```

A không có tài nguyên tạm. B có một **khoảng trống nhỏ nhưng thực**: nếu KILL tới đúng thời điểm, shell không chạy trap. C–E có thể cleanup nếu shell còn sống và xử lý signal. Bài tập: với mỗi mốc, lập bảng **tài nguyên còn lại, event mong đợi, ai quan sát, cần reaper không**.

Không tự inject tín hiệu vào PID của terminal; nếu cần injection chính xác, dùng handshake/barrier và supervisor trong môi trường lab cô lập.

## 50. Bài mở rộng 2 — cleanup idempotent cần điều kiện ownership

Một routine chạy hai lần không được xóa nhầm output đã publish, PID tái sử dụng hoặc một file thuộc attempt khác. Bản Bash dùng `rm -f` cho hai tên file đã biết, nhưng `rmdir` lần hai sẽ fail vì directory không còn; vì thế toàn bộ handler **chưa idempotent theo return-code contract**.

Lập registry với các trạng thái `created/opened/closed/removed/unknown`. Chỉ retry một thao tác sau khi có đủ bằng chứng đối tượng vẫn thuộc job, không dựa vào `Test-Path` hoặc `kill -0` đơn độc để xác thực owner.

## 51. Bài mở rộng 3 — cleanup lỗi không che lỗi chính

Giả lập:

```text
main_status=23
remove input.txt=success
remove output.part=permission_denied
rmdir workspace=failed

expected:
  final_code=23
  cleanup_status=failed
  residual_resource_recorded=true
```

Với main status 0, policy bài lab dùng 70 khi cleanup fail. Với lỗi chính khác 0, giữ mã nguyên nhân gốc và log cleanup riêng. Dù một bước dọn thất bại, các bước **độc lập và còn an toàn** vẫn nên được cố thực hiện; không đổi sang quyền cao hoặc xóa cả temp root.

Bài này là mô phỏng, không `chmod 000` lên thư mục của người khác.

## 52. Bài mở rộng 4 — child không hợp tác với TERM

Child `sleep` trong demo thường chấp nhận TERM. Ứng dụng thật có thể ignore TERM hoặc treo. Trong tình huống này, cleanup gọi `wait` của script mẫu có thể **chờ vô hạn**.

Một supervisor production cần:

```text
cancel requested
  → stop accepting new work
  → request graceful stop of owned child
  → wait with bounded grace
  → optionally force-stop exact owned process/tree
  → confirm/reap
  → close handles, release locks
  → remove temporary artifacts
```

**Không** thay `sleep` bằng một service không tin cậy và thử trực tiếp harness hiện tại; cần process API có timeout/cancellation và chính sách escalation riêng.

## 53. Bài mở rộng 5 — direct child đã reaped chưa đủ cho cả cây

```text
Bash parent
  └── child A
        ├── worker B
        └── detached helper C
```

`wait "$child_pid"` quản lý direct child theo shell semantics, không mặc định dừng B và C khi A đã exit. Với ứng dụng thật, xác định process group/session, cgroup, Windows Job Object hoặc supervisor quản lý children. Một descendant có thể detach hoặc trở thành con của init/service manager.

**Bài tập:** giải thích vì sao `EVENT child_reaped` trong script chỉ chứng minh đã gọi đường xử lý `wait` cho child mà script biết, không chứng minh mọi descendant đã chết.

## 54. Bài mở rộng 6 — Ctrl+C cần thử độc lập với TERM

Trong terminal thực hành, chạy `bash ./cleanup_lab.sh hold` foreground và nhấn Ctrl+C **sau `EVENT ready`**, chỉ khi bạn không chạy công việc khác trong terminal ấy. Ghi event stream, exit status và resource state.

Khác biệt vì terminal thường gửi SIGINT tới foreground process group; background `sleep` có signal disposition khác trong một Bash noninteractive; Bash có thể trì hoãn trap trong lúc `wait`; CI runners có thể không gửi INT khi cancel.

Không suy từ `kill -TERM "$lab_pid"` rằng Ctrl+C sẽ cho đúng status 143. Trên Windows console/PowerShell, còn có model stop riêng.

## 55. Bài mở rộng 7 — đừng đăng ký trap xóa path chưa được cấp

```bash
# MẪU NGUY HIỂM — KHÔNG CHẠY:
# trap 'rm -rf "$WORKDIR"' EXIT
# WORKDIR="$(tool_might_fail)"
```

Nếu setup fail, `WORKDIR` có thể rỗng, sai path hoặc trỏ tới nơi không thuộc job. Script mẫu chỉ đăng ký handler sau khi `mktemp -d` thành công. Với nhiều tài nguyên, dùng **registry ownership**: chỉ thêm object/path/handle sau khi API tạo thành công; dọn theo thứ tự phụ thuộc.

**Bài tập:** sắp xếp `create → register → use → request stop → wait/reap → close → unlink → release` và giải thích vì sao register càng sát create càng tốt.

## 56. Bài mở rộng 8 — file lock không tự là một giao thức khóa

`touch job.lock` hoặc tạo một tên file cố định không chứng minh process sở hữu lock. Nếu job bị crash, một file marker có thể ở lại; nếu job retry, PID cũ có thể được tái sử dụng.

Giải pháp tùy bài toán: `flock` với handle trên filesystem hỗ trợ, Windows file-sharing/Mutex, atomic creation với lease rõ, hoặc distributed lock backend cho nhiều hosts. **Không xóa một lock file bất kỳ bằng PID khớp tên**; kiểm tra generation/owner/lease trước.

Bài thực hành hiện chưa tạo lock, vì vậy expected cleanup không được thêm quyền xóa các locks khác trong workspace.

## 57. Bài mở rộng 9 — ngắt trước và sau atomic publish

Một workflow thật phân biệt:

```text
input.txt      → chỉ thuộc staging workspace
output.part    → partial result, discard on cancel before commit
report.json    → validated, published output thuộc publisher
```

| Mốc ngắt | Kết quả yêu cầu |
|---|---|
| Trước validate | Không công bố partial output |
| Trong validate | Không công bố output chưa đạt schema |
| Trước commit | Staging có thể bị discard |
| Sau commit thành công | Final output được giữ; cleanup chỉ dọn staging |

Bài tập thiết kế **hai case ngắt hai bên commit point** và xác định ai sở hữu final file sau publish. Không thử `mv` hay `Move-Item` trên tài liệu production; sử dụng fixture private và hiểu rename/replace semantics khi cần chạy integration test.

## 58. Bài mở rộng 10 — recovery khi parent bị KILL

Sau `SIGKILL`, mất điện, kernel crash hay container force-stop, in-process handler không chạy. Một observer/reaper được ủy quyền cần:

1. Nhận biết job ID và generation/attempt ID từ hệ điều phối.
2. Kiểm tra job đã chấm dứt thật, không dùng PID đơn lẻ vì PID reuse.
3. Xác minh workspace root và owner bằng cơ chế đáng tin.
4. Chờ grace/retention policy nếu có child còn sử dụng resources.
5. Chỉ xóa những entries thuộc namespace đã được cấp quyền.
6. Ghi lại residual status/cleanup result để operator có thể điều tra.

```bash
# NGUY HIỂM — KHÔNG dùng làm reaper:
# rm -rf /tmp/cleanup-lab.*
```

Câu lệnh này có thể xóa workspace của attempt còn sống. Bài trên giấy yêu cầu vẽ **chuỗi sự kiện và quyền sở hữu** chứ không chạy một lệnh xóa rộng.

## 59. Bài mở rộng 11 — retry sau timeout và orphan

Giả định attempt 1 tạo staging rồi bị kill khi cleanup chưa hoàn thành. Attempt 2 tạo **workspace mới**, đọc input chuẩn và xuất bản output hợp lệ. Một reaper xử lý leftovers attempt 1 sau khi xác nhận lease/owner.

Hãy viết quy tắc:

- Không reuse directory chỉ vì tên `job-name` trông giống lần trước.
- Không lấy output.partial còn sót làm kết quả final.
- Không ghi đè final report nếu policy không cho phép.
- Nếu commit đã thành công trước timeout, retry phải idempotent theo generation/request ID.
- Không để reaper xóa final output thuộc publisher.

Đây là bài mô phỏng không tạo file.

## 60. Bài mở rộng 12 — không bật trace chứa secrets khi điều tra

`set -x` của Bash có thể in command **sau mở rộng biến**. `Start-Transcript`/`Trace-Command` của PowerShell và native stderr cũng có thể ghi credentials hoặc URL. Không in `env`, toàn bộ config hay arguments chứa token chỉ để xem cleanup đã chạy hay chưa.

Log cấu trúc phù hợp có thể là:

```text
event=cancel_requested reason=deadline
event=child_stop_requested
event=child_exited exit_reason=terminated
event=cleanup_finished cleanup_status=ok
```

Những dòng này là **schema giả**. Dùng dummy data trong lab; quản lý quyền xem logs/retention và không coi masking là cho phép in raw secret.

## 61. Bài mở rộng 13 — source script không giống chạy script riêng

`bash ./cleanup_lab.sh` chạy một process Bash riêng. Nếu gọi:

```bash
# KHÔNG source script lab vào terminal đang làm việc:
# source ./cleanup_lab.sh
```

thì `set -euo pipefail`, traps và `exit` của script có thể ảnh hưởng **shell caller**. Bài này cố ý triển khai như một executable script độc lập.

Muốn viết thư viện Bash tái sử dụng, cần hàm có contract riêng, tránh `exit` tùy tiện, quản lý traps hiện có và không làm mất shell state của caller. Không copy nguyên script full-lifecycle thành file source cho production.

## 62. Bài mở rộng 14 — path chứa spaces không thay quyền sở hữu

Bash:

```bash
# Đoạn trích, không chạy riêng nếu chưa có biến:
# printf '%s\n' "$workdir"
# rm -f -- "$workdir/input.txt"
```

PowerShell:

```powershell
# Đoạn trích:
# Remove-Item -LiteralPath $ownedFile -Force -ErrorAction Stop
```

Quote đúng là điều kiện cần để giữ path thành **một giá trị**, nhưng nó không bảo đảm file thực sự thuộc job hoặc không bị thay qua symlink/reparse points. Bảo vệ ownership và root permissions là phần riêng với cú pháp shell.

## 63. Thực hành 18 — thiết kế phiên bản cần timeout thật cho child

Hãy chuyển Bash demo sang **sơ đồ interface**, không cần viết lệnh stop process group:

```text
start_child(args) -> OwnedProcessHandle
wait(handle, operation_deadline) -> EXITED | TIMEOUT | ERROR
request_graceful_stop(handle) -> REQUEST_SENT | UNSUPPORTED
wait(handle, grace_deadline) -> EXITED | TIMEOUT
force_stop(handle) -> ONLY if authorized and still owned
reap(handle) -> RELEASED
cleanup(files, locks) -> COMPLETE | RESIDUAL
```

Nêu loại API bạn sẽ chọn trên: (a) Bash/Unix có supervisor, (b) Python `subprocess.Popen`, (c) PowerShell `System.Diagnostics.Process`, (d) CI/container runtime.

**Đáp án gợi ý:** `wait` thường chỉ chờ, không tự hủy; `Popen.communicate(timeout)` cần caller stop/reap; `Process.WaitForExit(ms)` chỉ giới hạn chờ; CI/container nên dùng orchestration controls theo đúng OS. Stop cả cây là bài toán riêng với direct child.

## 64. Thực hành 19 — unit test trạng thái mà không gửi signal

Mô phỏng:

```text
FakeChild:
  running=true
  stop_requested=false
  request_stop() sets stop_requested=true
  wait() returns EXITED

FakeWorkspace:
  created=true
  remove_known_files() succeeds
  remove_empty_dir() succeeds

Expected calls:
  request_stop → wait → remove_known_files → remove_empty_dir
Expected final state:
  child_exited=true; workspace_absent=true
```

Đây là pseudocode. Kiểm tra ordering và fake timeout trong unit test không thay **integration test OS**: cần một case riêng chứng minh signal delivery trên runtime thực tế, và observer riêng cho KILL/crash.

## 65. Thực hành 20 — bảng trách nhiệm cho CI, container và service

| Môi trường | Ai gửi yêu cầu stop? | Ai có thể dọn khi process đã bị kill? |
|---|---|---|
| Shell tương tác | Terminal/user | Người dùng hoặc process/test harness |
| CI runner | Scheduler/job runner | Runner teardown + reaper/artifact policy |
| Docker container | Container runtime/PID 1 path | Runtime/volume lifecycle + app operator |
| Kubernetes Pod | Kubelet/orchestrator với grace | Controller/operator/recovery service |
| systemd service | systemd theo unit config | Service manager và cleanup job |
| Windows Task Scheduler | Task scheduler theo settings | Host supervisor/maintenance policy |

Không giả mọi orchestration layer gửi SIGTERM tới đúng Bash child. Docker PID 1, shell wrappers, Kubernetes preStop và forced kill có thể thay thời điểm cleanup; test trong **deployment thử**, không hủy production workload.

## 66. Thực hành 21 — tự chấm một ca kiểm thử

Đánh giá mỗi case theo bốn tiêu chí, tổng 10 điểm:

| Tiêu chí | Điểm | Mô tả PASS |
|---|---:|---|
| Boundary và ownership | 3 | Chỉ điều khiển đúng child/files thuộc test |
| Exit reason/status | 2 | Phân biệt success/failure/cancel/timeout |
| Postconditions | 3 | Child kết thúc, workspace không còn hoặc residual được ghi |
| Evidence và bảo mật | 2 | Event có kiểm chứng, không in dữ liệu nhạy cảm |

Một ca bị **FAIL ở ownership** không nên được coi thành công dù total score cao, vì nó có thể xóa tài nguyên của process khác. Bảng điểm dành cho review chất lượng thiết kế, không thay test assertions.

## 67. Ma trận chẩn đoán khi script bị ngắt nhưng cleanup không đạt

| Triệu chứng quan sát | Nguyên nhân có thể | Điều cần kiểm chứng |
|---|---|---|
| Không thấy `EVENT cleanup_started` | Trap chưa đăng ký, script chết trước đó, bị KILL | Timeline/launcher và ownership |
| `SIGTERM` gửi thành công nhưng handler chưa chạy | Shell đang chờ child hoặc signal tới target khác | PID/foreground group, shell behavior |
| `Ctrl+C` cho status khác TERM test | SIGINT khác TERM, process group khác | Kiểm tra riêng từng trigger |
| `EXIT` trap không chạy sau `SIGKILL` | Signal không thể catch | External observer/reaper |
| Status sau fail là 0 | Cleanup/logging che mã gốc | Chụp `$?` ngay khi vào handler |
| Status sau TERM không phải 143 | Handler chưa chạy, OS/shell context khác | Kiểm tra event và exit reason |
| Status 70 sau success | Cleanup lỗi theo lab policy | Xem `cleanup_status` và tài nguyên dư |
| `rm -f` báo lỗi | Path sai, permissions hoặc filesystem issue | Chỉ xác minh path được job sở hữu |
| `rmdir` báo not empty | File khác còn trong workspace | Không tự chuyển sang `rm -rf` |
| Directory còn dù log nói cleanup ok | Log không khớp thực tế, race hoặc chẩn đoán sai path | Observer độc lập, path đúng run |
| File bị xóa nhưng disk vẫn đầy | POSIX child còn giữ open handle | Stop/close/reap child trước |
| Windows không xóa được file temp | Handle/file sharing/ACL | Dispose handles, kiểm tra identity |
| Child `sleep` vẫn sống sau script | Parent không stop/wait hoặc signal sai | Theo dõi direct process |
| Child A đã thoát nhưng helper C còn | Descendant không thuộc direct `wait` | Supervisor tree/cgroup/job object |
| Handler treo trong `wait` | Child bỏ qua TERM hoặc deadlock | Grace deadline/escalation policy |
| Harness không thấy `READY` | Startup fail, mktemp fail, script sai path | Đọc log giả, phân loại startup |
| Harness bị timeout trước READY | Runner chậm hoặc script stuck | Poll limit, preflight và đủ thời gian |
| TERM xảy ra trước trap | Race startup của test thủ công | Đồng bộ READY |
| `grep` không match event | Log khác định dạng, quotes/newline | Kiểm tra exact marker, data giả |
| Hai run cùng tên workspace | Tạo tên cố định hoặc API sai | Exclusive temp creation |
| Hai run cùng tên `input.txt` nhưng không lẫn | Workspace của mỗi run khác nhau | Kiểm tra parent path |
| Harness dọn file của script thay vì chỉ quan sát | Ownership boundary bị phá | Tách hai registries |
| `mktemp -d` không có | Runtime thiếu utility | Pin dependency/alternate runtime |
| Template `mktemp` không được hỗ trợ | GNU/BSD/BusyBox khác | Xem tool implementation |
| Temp root không absolute | `TMPDIR` do launcher cấp sai | Validate root, không xóa mù |
| `kill -0` “thấy” PID nhưng là process khác | PID reuse hoặc namespace | Process handle/owner/generation |
| `kill -TERM -- -PGID` tác động shell của user | Process group được chọn sai | Không dùng command đó trong lab |
| PowerShell `Wait-Job -Timeout` trả null nhưng job còn | Chỉ dừng chờ, chưa stop job | Stop/Remove đúng `$ownedJob` |
| `Stop-Job` dừng job nhưng native child còn | Child tree không được quản lý | Process handles/supervisor |
| `Remove-Job` báo không tìm thấy | Job đã bị remove/host thay | Scope và state check |
| PowerShell `finally` không chạy sau force-stop | Runtime bị terminate | Recovery bên ngoài |
| PowerShell fail branch không vào catch | Cmdlet non-terminating error | `-ErrorAction Stop` theo command |
| PowerShell `$?` là True nhưng CLI nonzero | Khác status model/call timing | Chụp `$LASTEXITCODE` ngay |
| `GetRandomFileName` được coi là file đã tồn tại | API chỉ tạo candidate | Exclusive file creation |
| PowerShell `Remove-Item -Path` match nhiều files | Wildcard expansion | `-LiteralPath` và owner |
| Test timeout đánh dấu PASS khi child vẫn chạy | Chỉ assert wrapper status | Kiểm tra child state/resource |
| GNU `timeout` trả status khác 124 | `--preserve-status`/KILL/wrapper error | Version/options/exit contract |
| Ctrl+C trong CI khác terminal | Runner không gửi SIGINT như terminal | Host-level cancellation test |
| Docker PID1 không forward TERM | Shell wrapper/process topology | Exec-form/supervisor và reaping |
| Kubernetes force-kill trước cleanup | Grace period không đủ, preStop | Orphan recovery |
| Test chạy lúc PASS lúc FAIL | `sleep` sát threshold, scheduling | Fake clock/barrier/test margin |
| Retry công bố partial output | Không có validation/commit gate | Chỉ publish khi thành công |
| Final output đã commit bị cleanup xóa | Resource ownership sai sau commit | Tách publisher và staging |
| File lock stale sau restart | Thiếu lease/generation/reaper | Recovery protocol |
| Reaper xóa workspace job còn chạy | Dựa vào glob/PID cũ | Ownership/lease proof |
| Log hiển thị token khi `set -x` bật | Bash in expanded values | Test với dummy data/allowlist |
| Cleanup thành công nhưng process exit vẫn treo | Child/FD vẫn mở hoặc scheduler khác | Child registry, close pipes/streams |
| PowerShell launch thất bại vì execution policy | Host security policy | Tôn trọng policy, dùng môi trường cho phép |

Thứ tự debug hữu ích: xác minh **đúng script/interpreter** → đúng event trigger → handler có được đăng ký/chạy không → direct child đã dừng/reaped chưa → file/lock còn không → output đã commit chưa → cleanup có che exit code không. Mỗi kết luận cần một phép đo phù hợp, không chỉ một dòng log.

## 68. Checklist trước khi chạy bài lab hoặc đưa ý tưởng vào production

1. **Chọn rõ nhánh Bash hay PowerShell**, không trộn cú pháp.
2. **Đọc quy tắc an toàn** và chỉ thao tác trong thư mục người học sở hữu.
3. **Xác minh utility `mktemp` có sẵn và đúng template** trên hệ đó.
4. **Không dùng sudo/admin** để “sửa” bài test.
5. **Không hardcode một filename tạm trong directory dùng chung**.
6. **Tạo workspace bằng API cấp tên và tạo thật**, không check-then-touch.
7. **Phân biệt temp root với workdir riêng của run**.
8. **Ghi nhận owner ngay sau khi tạo resource**.
9. **Đăng ký cleanup ngay sau khi tạo thành công**.
10. **Không đăng ký trap xóa path chưa được xác thực**.
11. **Chụp mã thoát chính trước lệnh cleanup/logging**.
12. **Không dùng `exit 0` cố định trong mọi handler**.
13. **Phân biệt TERM/INT với KILL**.
14. **Không kỳ vọng trap/finally chạy sau force-kill**.
15. **Chỉ gửi signal cho process do bài tạo**.
16. **Không kill theo process name pattern rộng**.
17. **Ghi PID/process handle ngay sau spawn**, không tìm từ tên.
18. **Chỉ dùng `wait` cho owned child/job đúng loại**.
19. **Hiểu `wait`/`Wait-Job -Timeout` không tự dừng child/job**.
20. **Không suy status signal từ một trường hợp OS duy nhất**.
21. **Dùng `READY` hoặc barrier khi cần inject đúng mốc**.
22. **Giới hạn thời gian polling READY**, không đợi vô hạn.
23. **Có outer timeout cho test process có thể không hợp tác**.
24. **Thiết kế grace period có giới hạn** cho production child.
25. **Không dùng force-stop trước khi xác định phạm vi owner**.
26. **Stop/wait child trước khi xóa file child còn dùng**, theo protocol.
27. **Đóng handles/streams trước khi unlink khi OS yêu cầu**.
28. **Chỉ xóa known files do run tạo**.
29. **Không xóa toàn bộ `TMPDIR`/`TEMP`**.
30. **Không dùng `rm -rf` với path không tin cậy**.
31. **Không tự xóa file lạ chỉ vì `rmdir` thất bại**.
32. **Ghi cleanup warning nếu còn residual resources**.
33. **Không che lỗi chính bằng lỗi cleanup thứ cấp**.
34. **Không báo PASS chỉ vì `cleanup_started` được in**.
35. **Hậu kiểm directory thật sự không còn tồn tại**.
36. **Khi cần, quan sát child từ process bên ngoài**.
37. **Tách harness owner và script-under-test owner**.
38. **Không dùng path trích từ log không tin cậy làm đích xóa**.
39. **Tránh log secrets qua `set -x`, transcript hoặc native stderr**.
40. **Dùng dummy data cho mọi ca cancellation**.
41. **Kiểm thử success và failure thường trước khi thử TERM**.
42. **Kiểm thử timeout wrapper như một case khác TERM trực tiếp**.
43. **Định nghĩa cách phân biệt cancellation requested và canceled**.
44. **Có chính sách orphan cleanup cho KILL/crash**.
45. **Không suy process đã chết chỉ bằng PID file cũ**.
46. **Tách staging khỏi final published output**.
47. **Định nghĩa commit point, retry và idempotency**.
48. **Kiểm tra khác biệt Windows/Unix/CI/container host**.
49. **Đánh dấu SKIPPED khi dependency không có**, không thay policy máy.
50. **Chỉ xác nhận hoàn thành khi exit reason và postconditions đều đúng**.

## 69. Câu hỏi tự kiểm tra

1. Vì sao chỉ test nhánh script thành công không đủ?
2. Trong bài này `temp_root` khác `workdir` ở điểm nào?
3. Tại sao phải dùng một API tạo directory mới thay vì đặt tên `/tmp/job` cố định?
4. `mktemp -d` làm gì khác `mktemp -u`?
5. `umask 077` thường có tác dụng gì với resources mới?
6. Vì sao quote `"$workdir/input.txt"` vẫn chưa thay việc xác minh ownership?
7. Tại sao `trap cleanup EXIT` được đăng ký ngay sau khi tạo workspace?
8. Có thể loại bỏ hoàn toàn khoảng trống giữa `mktemp -d` và `trap` bằng Bash không?
9. `SIGINT` thường liên quan hành động nào trong terminal?
10. `SIGTERM` có thể được shell bắt và xử lý không?
11. `SIGKILL` có thể kích hoạt Bash `EXIT` trap không?
12. Tại sao Ctrl+C foreground khác TERM gửi trực tiếp Bash parent?
13. Vì sao `trap 'exit 143' TERM` không phải mã lỗi phổ quát mọi OS?
14. Trong cleanup Bash, vì sao phải lấy `local original=$?` ngay đầu?
15. Khi cleanup lỗi và main status là 0, bài dùng final code nào?
16. Khi main đã fail 23, cleanup thành công thì final code nào?
17. Nếu main fail 23 và cleanup fail, thông tin nào phải giữ lại?
18. Vì sao `rm -f` với hai known files an toàn về phạm vi hơn `rm -rf "$TMPDIR"`?
19. `rmdir` fail khi directory không rỗng là tín hiệu gì?
20. `$!` trả thông tin gì ngay sau `sleep 20 &`?
21. `wait "$child_pid"` có tự gửi TERM khi chờ quá lâu không?
22. Vì sao `kill -TERM "$child_pid"` thành công chưa chứng minh child đã thoát?
23. PID của process có thể được tái sử dụng không?
24. Vì sao `kill -0 PID` không chứng minh ownership?
25. Ý nghĩa của `EVENT ready` trong harness là gì?
26. Vì sao test đơn giản `sleep 1; kill -TERM ...` có thể flaky?
27. Harness lưu hai loại owner registry nào?
28. Harness kiểm tra ba hậu điều kiện nào khi TERM?
29. Vì sao harness không xóa workspace trích từ log khi test fail?
30. Khi nào GNU `timeout` thường trả 124?
31. Có thể coi `timeout --kill-after` có sẵn trong mọi Unix không?
32. Một child đã chết có chứng minh mọi grandchildren cũng đã chết không?
33. Vì sao child không hợp tác TERM làm cleanup mẫu có thể treo?
34. `try/finally` trong PowerShell đảm nhiệm vai trò gì?
35. PowerShell `Stop-Job` có giống `Stop-Process` không?
36. `Wait-Job -Timeout 1` có tự hủy job không?
37. Vì sao PowerShell lab chỉ dùng `$ownedJob` thay `Get-Job | Stop-Job`?
38. `GetTempFileName()` khác `GetRandomFileName()` ở điểm nào?
39. PowerShell `Remove-Item -LiteralPath` giúp tránh loại lỗi nào?
40. Trong PowerShell, `$?` có phải mã exit numeric giống Bash không?
41. PowerShell `$LASTEXITCODE` nên được kiểm tra khi nào?
42. Trong bài PowerShell, code 124 là chuẩn chung hay quy ước?
43. Với runtime bị force-kill, `finally` có bảo đảm chạy không?
44. Output đã publish và output.part chưa validate có cùng quyền cleanup không?
45. Race “cancel ngay sau commit” có thể gây hỏng dữ liệu thế nào?
46. Khi job bị KILL để lại workspace, ai nên chịu trách nhiệm recovery?
47. Vì sao không nên dọn orphan chỉ bằng một glob prefix và PID?
48. Fake clock hoặc barrier hữu ích gì trong test interruption?
49. Vì sao log `cleanup_started` chưa đủ để đánh dấu PASS?
50. Hãy trình bày một quy trình kiểm thử TERM an toàn từ lúc tạo child tới lúc xác nhận cleanup.

## 70. Đáp án gợi ý và tiêu chí tự đánh giá

- **1–5:** Cần thử lỗi/ngắt/timeout vì có thể để lại resources; root dùng chung còn workdir thuộc run; `mktemp -d` tạo directory mới còn `-u` chỉ chọn tên; `umask 077` hạn chế quyền mode khi tạo tài nguyên mới theo POSIX semantics.
- **6–10:** Quote giữ một path argument nhưng không xác nhận owner; đăng ký trap sát create để giảm orphan; khoảng trống vẫn tồn tại dưới kill/crash; Ctrl+C thường gửi SIGINT tới foreground process group; TERM có thể bắt theo ngữ cảnh.
- **11–15:** KILL không thể trap; Ctrl+C khác TERM về signal target và process group; 143 chỉ là quy ước của lab; status gốc phải chụp trước logging/cleanup; khi main 0 mà cleanup lỗi, lab chọn 70.
- **16–20:** Main fail 23 giữ 23; cleanup lỗi phải ghi thêm trạng thái residual; xóa hai known paths giới hạn phạm vi, còn xóa temp root có thể phá tài nguyên khác; `rmdir` fail có thể do file lạ/quyền; `$!` giúp lấy PID/job nền vừa khởi chạy.
- **21–25:** `wait` chỉ chờ, `kill` gửi yêu cầu chưa xác nhận exit; PID reuse có thật; `kill -0` không chứng minh cùng owner; READY là barrier cho biết script đã tới checkpoint.
- **26–30:** Delay cố định có race startup; harness sở hữu log/PID script còn script sở hữu sleep/workspace; assert status 143, cleanup_status=ok, workspace absent; không xóa path không thuộc registry; GNU `timeout` chế độ mặc định thường trả 124 khi timeout.
- **31–35:** GNU flags không portable ở mọi OS; reap direct child không bảo đảm descendants; child ignore TERM có thể làm `wait` treo; `try/finally` dọn trong những đường có control; Stop-Job nhắm job còn Stop-Process nhắm process.
- **36–40:** Wait-Job -Timeout chỉ giới hạn đợi; chỉ stop owned job; GetTempFileName tạo file thật, GetRandomFileName chỉ tạo candidate; LiteralPath tránh PowerShell wildcard; PowerShell `$?` là Boolean.
- **41–45:** Native status chụp qua `$LASTEXITCODE` ngay sau invocation; 124 trong PowerShell demo là mã do lab chọn; force-kill không bảo đảm finally; staging và final output có owners khác; cleanup sau commit có thể xóa nhầm kết quả hợp lệ.
- **46–50:** Reaper được ủy quyền phải dựa owner/lease/generation, không glob/PID mù; fake clock/barrier giúp test đúng điểm và giảm flakiness; event cleanup_started không chứng minh file/child đã dọn; thử TERM chỉ trên owned child, chờ READY, gửi TERM, wait, kiểm tra exit/code/resource, rồi cleanup harness riêng.

**Tự đánh giá:** trả lời đúng một định nghĩa không đủ khi thực hành; với câu 50 cần nêu rõ ít nhất **tạo owner → đồng bộ READY → cancel đúng PID → wait/reap → kiểm tra workspace → xác nhận exit reason → dọn harness**. Khi một case không thể chứng minh hậu điều kiện, ghi “NOT VERIFIED” chứ không tự tính PASS.

## 71. Mẫu phiếu nộp kết quả thực hành

```text
LESSON: Thiết kế dọn dẹp khi script bị ngắt
IMPLEMENTATION: Bash | PowerShell
RUNTIME_VERSION: <observed in environment>
CASE_ID: <S1/F1/C1/T1/...>
TRIGGER: <success/exit23/TERM/wait-timeout/other>
OWNED_PROCESS: <only lab-created child/job>
OWNED_WORKSPACE: <lab-generated identifier>
EXPECTED_MAIN_STATUS: <number or named reason>
OBSERVED_MAIN_STATUS: <number or named reason>
CHILD_POSTCONDITION: <exited | no-child | not-verified>
TEMP_POSTCONDITION: <removed | residual | not-verified>
CLEANUP_EVENT: <ok | failed | not-observed>
FINAL_OUTPUT_STATE: <none | validated-published>
SECURITY_CHECK: <no external kill/delete; dummy data only>
RESULT: <PASS | FAIL | SKIPPED | NOT VERIFIED>
NOTES: <short diagnosis; no secrets>
```

Chỉ dùng phiếu này với dữ liệu quan sát thật. Không điền `PASS` nếu chỉ đọc tài liệu mà chưa chạy test. Không công khai absolute paths nội bộ hoặc logs có credentials trong báo cáo gửi ra ngoài nhóm được phép.

## 72. Kết luận

**Dọn dẹp khi script bị ngắt là bài toán quyền sở hữu, trình tự và hậu điều kiện**, không chỉ là thêm `trap` hoặc `finally`. Một script phải biết mình đã tạo file nào, child nào đang chạy, khi nào được phép xóa staging, ai có trách nhiệm với output đã commit và cách giữ mã lỗi thật nếu cleanup cũng thất bại.

Trong nhánh Bash, bài thiết kế `mktemp -d`, `trap EXIT/INT/TERM`, `wait` và cleanup giới hạn vào đúng workspace, rồi dùng harness chờ `READY` để gửi TERM tới PID vừa được tạo và kiểm tra cả mã thoát lẫn directory còn hay mất. Nhánh PowerShell thực hành `try/catch/finally`, `GetTempFileName`, `Start-Job`, `Wait-Job -Timeout`, `Stop-Job` và `Remove-Job` với phạm vi tài nguyên rõ ràng.

**Không handler nào bảo đảm chạy sau force-kill hoặc mất điện.** Vì thế hệ thống thực cần deadline/grace hợp lý, process-tree supervision khi có descendants, recovery/reaper có kiểm soát, publish contract và test hậu điều kiện từ bên ngoài. Đó là cách vận dụng đầy đủ các kỹ năng của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — shell, đường dẫn, quoting, biến môi trường, luồng, mã thoát và tiến trình — để tự động hóa công việc **có thể hủy an toàn, không xóa nhầm tài nguyên và dễ kiểm chứng**.
