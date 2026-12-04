# Kiểm thử ngắt, hết thời hạn và dọn dẹp

## 1. Tại sao script chạy tốt vẫn có thể thất bại khi bị ngắt?

Một automation có thể hoạt động đúng từ đầu đến cuối trong lần chạy bình thường nhưng để lại tệp tạm, khóa, tiến trình con hoặc trạng thái chưa hoàn tất nếu bị người dùng nhấn `Ctrl+C`, hệ thống gửi tín hiệu dừng hoặc công việc vượt quá thời hạn. Chỉ kiểm tra đường chạy thành công sẽ bỏ sót một nhóm lỗi quan trọng: **lỗi vòng đời**.

Ví dụ một job chuyển đổi dữ liệu:

```text
Tạo thư mục tạm
  → tải đầu vào
  → xử lý
  → ghi file tạm
  → publish kết quả
  → xóa tài nguyên tạm
```

Nếu job bị dừng ngay trước khi publish, điều đúng đắn thường là **không xuất bản kết quả dở dang** và **giải phóng các tài nguyên thuộc quyền sở hữu của job** trong khả năng của hệ điều hành. Nếu tiến trình đã bị kết thúc cưỡng bức, các handler cleanup có thể không được chạy: hệ thống cần cơ chế phục hồi cho tài nguyên còn sót.

Bài **“Kiểm thử ngắt, hết thời hạn và dọn dẹp”** thuộc chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung gắn các kiến thức Bash, PowerShell, paths, quoting, stdin/stdout/stderr, pipeline, mã thoát, tín hiệu, process control và automation với cách thử nghiệm thất bại một cách an toàn, có thể tái lập.

## 2. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **công việc hoàn tất**, **lỗi**, **hủy theo yêu cầu**, **timeout** và **bị dừng cưỡng bức**.
2. Giải thích vì sao `SIGINT`, `SIGTERM` và `SIGKILL` không có cùng tác động tới trap/cleanup.
3. Viết một hợp đồng rõ về deadline, grace period, resource ownership và exit status.
4. Kiểm tra cleanup khi lệnh thành công, trả nonzero, nhận yêu cầu dừng và bị hết thời hạn.
5. Dùng Bash `trap`, `wait`, `mktemp -d` và cơ chế timeout có điều kiện phiên bản.
6. Hiểu PowerShell `try/finally`, `Wait-Job -Timeout`, `Stop-Job` và .NET `Process.WaitForExit`.
7. Tránh bỏ quên tiến trình con, handle, file lock và thư mục tạm khi hủy job.
8. Phân biệt timeout chỉ ngừng **chờ** với timeout thực sự **hủy việc đang chạy**.
9. Thiết kế test injection an toàn bằng tiến trình thử nghiệm do chính bài tạo, không gửi tín hiệu tới PID ngẫu nhiên.
10. Kiểm tra dấu vết, mã thoát, output và trạng thái hậu kiểm mà không tiết lộ dữ liệu nhạy cảm.

## 3. Năm trạng thái cần thử độc lập

| Kịch bản | Tác nhân kích hoạt | Kết quả mong đợi |
|---|---|---|
| Thành công | Công việc tự kết thúc | Kết quả hợp lệ, tài nguyên được dọn |
| Lỗi ứng dụng | Một bước trả nonzero/exception | Không giả success, không publish dở dang, cleanup |
| Hủy mềm | Người dùng/job runner yêu cầu dừng | Ngừng nhận việc mới, dọn tài nguyên theo khả năng |
| Hết hạn | Deadline/bộ đếm timeout hết | Hủy/stop theo policy, mã trạng thái phân biệt, cleanup |
| Dừng cưỡng bức | `SIGKILL`, task kill, crash, mất điện | Không trông chờ handler; phục hồi orphan qua cơ chế ngoài process |

**Một bộ test chỉ kiểm tra exit code là chưa đủ.** Cần kiểm tra cả kết quả lưu trữ, tài nguyên tồn đọng, các child processes còn chạy và hành vi khi chạy lại.

## 4. Vòng đời của một job có tài nguyên tạm

```mermaid
flowchart TD
  A["Chuẩn bị: chọn owner và temp root"] --> B["Tạo workspace riêng"]
  B --> C["Đăng ký cleanup"]
  C --> D["Thực thi và theo dõi deadline"]
  D --> E{"Kết quả"}
  E -->|"Thành công"| F["Validate & publish"]
  E -->|"Lỗi/ngắt/timeout"| G["Không publish dở dang"]
  F --> H["Stop/wait children nếu có"]
  G --> H
  H --> I["Đóng handles, xóa đúng tài nguyên"]
  I --> J["Kiểm tra và báo trạng thái"]
  E -->|"Bị kill/crash"| K["Orphan reaper ngoài process"]
```

Với mã thật, các bước cleanup có thể diễn ra trong thứ tự khác tùy dependency: ngừng producer trước khi đóng input stream, chờ child trước khi xóa file mà nó đang dùng, release lock sau khi ghi hoàn tất. **Sơ đồ mô tả contract**, không thay quy tắc cụ thể của hệ điều hành.

## 5. Một tín hiệu không đồng nghĩa một trạng thái kết thúc

Trên hệ Unix/POSIX, các tín hiệu thường gặp:

| Tín hiệu | Ý nghĩa thường gặp | Có thể xử lý bằng trap? |
|---|---|---|
| `SIGINT` | Ngắt từ terminal, thường liên quan `Ctrl+C` | Có, với giới hạn ngữ cảnh |
| `SIGTERM` | Yêu cầu dừng có thể xử lý | Có |
| `SIGHUP` | Ngắt phiên/terminal, ý nghĩa tùy môi trường | Thường có |
| `SIGKILL` | Kết thúc cưỡng bức ngay | **Không** |
| `SIGSTOP` | Tạm dừng cưỡng bức | **Không** |

Một tín hiệu có thể được gửi cho **process** hoặc **process group**. Trong terminal interactive, `Ctrl+C` thường được terminal driver gửi tới foreground process group, không chỉ một PID duy nhất. Trong CI/container, signal delivery còn phụ thuộc runner, PID 1, shell wrapper, session và init process.

Đừng suy một `trap INT` luôn thực thi ngay khi người dùng nhấn `Ctrl+C`: khi Bash đang chờ một foreground external command, việc xử lý trap có thể bị trì hoãn, và child cũng có thể nhận tín hiệu.

## 6. “Graceful shutdown” khác “force kill”

Quy trình dừng hợp tác thường có:

1. Gửi yêu cầu hủy hoặc tín hiệu mềm (`TERM`, cancellation token hoặc API tương ứng).
2. Ngừng nhận công việc mới.
3. Để các thao tác đang chạy dừng ở điểm an toàn.
4. Chờ tiến trình con/handle giải phóng trong **grace period có giới hạn**.
5. Sau khi hết grace period, nếu chính sách cho phép, dùng cơ chế force-stop **đúng phạm vi tài nguyên**.
6. Ghi lại trạng thái, cleanup leftovers và có cơ chế phục hồi ngoài process.

Không mặc định `kill -9` là bước đầu: nó bỏ qua cleanup của tiến trình đích. Nhưng cũng không chờ vô thời hạn một child không đáp ứng TERM. **Graceful trước, force-stop có điều kiện sau** là mô hình hữu ích khi đã rõ quyền sở hữu và thời hạn.

## 7. Timeout có nhiều nghĩa khác nhau

Một lời gọi “timeout 10 giây” có thể chỉ một trong các giới hạn:

- **Connect timeout:** giới hạn thời gian thiết lập kết nối.
- **Read/inactivity timeout:** giới hạn thời gian chờ dữ liệu giữa các lần đọc.
- **Operation timeout:** giới hạn tổng thời gian của một bước.
- **Job deadline:** thời điểm toàn bộ workflow phải kết thúc, bao gồm cleanup hay không tùy contract.
- **Grace timeout:** thời gian đợi child dừng sau yêu cầu hủy.
- **Queue timeout:** thời gian chờ trước khi được bắt đầu chạy.

Ví dụ request kết nối nhanh nhưng body truyền quá chậm có thể không vi phạm connect timeout. Một wrapper `Wait-Process` hết hạn còn chưa chắc child đã được dừng.

**Phải ghi rõ đo từ khi nào, ai chịu trách nhiệm stop và hành vi sau khi hết thời hạn.**

## 8. Deadline, duration và monotonic clock

Một phép thử duration không nên phụ thuộc vào việc đồng hồ hệ thống thay đổi do NTP, daylight saving time hoặc người vận hành sửa giờ.

- **Duration:** khoảng thời gian tương đối, ví dụ tối đa 5 giây chờ một child.
- **Deadline:** thời điểm đến hạn; nếu truyền qua các thành phần, cần định nghĩa clock và timezone cho đồng bộ.
- **Monotonic clock:** thích hợp để đo khoảng thời gian bên trong một process/runtime.
- **Wall clock:** phù hợp ghi timestamp UTC phục vụ log, không nên dùng đơn giản như đồng hồ duration nếu có thể nhảy.

Đối với chương trình đa nền tảng, dùng timeout API của runtime vốn thực hiện đo khoảng thời gian theo semantics của API, thay vì tự trừ chuỗi giờ. Trong test, đặt một khoảng trễ an toàn cho sai số scheduler; không assert “đúng 1000 ms tuyệt đối”.

## 9. Thời gian được tính vào timeout đến đâu?

Một hợp đồng timeout phải xác định:

```text
start = time when child is launched?
or time when task is enqueued?

end = when stop request is sent?
or when child has exited?
or when cleanup finished?
or when output is validated/published?
```

Nếu job deadline là 30 giây nhưng cleanup có thể mất 10 giây, cần ngân sách thời gian rõ: giới hạn **thực thi chính**, **thời gian chờ dừng** và **cleanup**. Nếu không, một “timeout 30 giây” có thể thực tế giữ resources hơn 30 giây.

Trường hợp cần deadline cứng từ orchestrator không thể đảm bảo cleanup trong process hoàn tất. Thiết kế phải chấp nhận bị kill và có orphan recovery.

## 10. Cleanup là một quá trình có thể thất bại

Các thao tác cleanup có thể lỗi vì:

- File còn mở bởi process con.
- Quyền filesystem/ACL đã thay.
- Process chết trước khi handler chạy.
- Directory chứa file không do job tạo.
- Network mount mất kết nối.
- Storage đã đầy hoặc metadata bị hỏng.
- Một bước dọn trước làm mất thông tin cần cho bước sau.
- Timeout phụ làm handler bị dừng giữa chừng.

Vì vậy test phải nêu **trạng thái cleanup** ngoài **trạng thái công việc chính**. Một job thất bại rồi cleanup cũng thất bại không nên được báo thành công. Ngược lại, không nên làm mất thông tin lỗi gốc khi cleanup bị lỗi thứ cấp.

## 11. Mỗi tài nguyên phải có owner

Trước khi viết trap/`finally`, lập bảng:

| Tài nguyên | Ai tạo? | Ai có quyền dừng/dọn? | Điều kiện hoàn tất |
|---|---|---|---|
| Workspace tạm | Job hiện tại | Chính job, hoặc reaper được ủy quyền | File đã đóng, directory được xóa |
| Child process | Parent có handle/PID | Parent theo policy | Exit được xác nhận và reap |
| TCP connection | Runtime/network client | Owner của connection | Closed/disposed |
| File lock | Job giữ handle | Owner của lock | Handle đóng, lock được release |
| Output staging | Job tạo version tạm | Job + publisher đã cấp quyền | Publish hoặc discard |
| CI artifact | Runner/upload service | Hệ thống theo retention | Có checksum/trạng thái rõ |
| Persistent output | Service/product owner | Không xóa tùy tiện trong cleanup | Có commit/rollback contract |

**Không xóa một path chỉ vì tên trông giống `tmp-*`.** Khi không chắc ai tạo, cleanup phải dừng hoặc báo lỗi thay vì mở rộng phạm vi xóa.

## 12. Cần kiểm chứng tài nguyên gì sau test?

Mỗi case nên kiểm tra ít nhất:

1. Exit code/exception hoặc reason hủy.
2. Thời lượng nằm trong khoảng chấp nhận được, không treo vô hạn.
3. Output đã commit hay chưa; không chứa nội dung nửa chừng.
4. File tạm và directories do test sở hữu còn hay mất.
5. Child process không còn chạy ngoài dự định.
6. Các handles/locks đã được release.
7. Không có secret/input nhạy cảm lọt ra stdout/stderr/log.
8. Có thể chạy lại không bị stale lock/overwrite dữ liệu cũ.

Một kiểm tra hậu điều kiện phải được thực hiện **từ một process quan sát riêng** khi cần kiểm tra child đã thực sự chết, bởi chính process bị kill không thể tự xác nhận cleanup của nó.

## 13. Kiểm thử gián đoạn là fault injection có giới hạn

Fault injection chủ động đưa lỗi vào một thời điểm đã chọn để kiểm tra xử lý:

```text
after temp creation
before child start
during child execution
after child exit, before output validation
during publish
during cleanup
```

Mỗi vị trí phát sinh những trạng thái orphan khác nhau. Test tốt phải có **giới hạn tài nguyên**, **directory riêng**, **process do test tạo** và không gửi tín hiệu tới service/PID không thuộc bài thử.

Không dùng `killall`, `pkill -f` theo pattern rộng hoặc xóa workspace dùng chung để “test cleanup”. Các bài thực hành bên dưới chủ yếu mô phỏng/ngắt một child do chính bài tạo.

## 14. Lập ma trận trạng thái trước khi viết test

| Kịch bản | Lỗi chính | Signal/trigger | Publish? | Cleanup dự kiến |
|---|---|---|---|---|
| Bình thường | Không | Không | Có, sau validate | Có |
| Input không hợp lệ | Validation error | Không | Không | Có |
| Child nonzero | Tool failure | Không | Không | Có |
| Yêu cầu hủy | Cancellation | TERM/INT theo môi trường | Không nếu chưa commit | Best effort |
| Operation timeout | Timeout | Bộ giám sát gửi cancel/stop | Không nếu chưa commit | Best effort + orphan check |
| Grace period hết | Child không hợp tác | Force-stop đúng scope | Không | External recovery có thể cần |
| Parent crash | Không nhận diện trong process | Crash/KILL | Không được giả | External reaper |
| Publish xong rồi bị hủy | Cần phân biệt commit point | Cancel đến muộn | Đã commit, không xóa bừa | Chỉ dọn staging |
| Cleanup thất bại | Secondary failure | Permissions/handle còn mở | Theo commit point | Report failure, reaper theo policy |

**Test ma trận, không chỉ test một lần nhấn Ctrl+C.** Cùng một tín hiệu ở các mốc khác nhau có thể tạo kết quả khác nhau.

## 15. Bash `trap EXIT` là điểm bắt đầu, không là bảo đảm tuyệt đối

Một script Bash có thể đăng ký:

```bash
trap 'printf "cleanup requested\n" >&2' EXIT
```

`EXIT` trap thường chạy khi shell thoát qua những đường điều khiển bình thường, kể cả nhiều trường hợp do lệnh trả nonzero làm script kết thúc. Nhưng handler không chạy sau `SIGKILL`, mất điện hoặc kernel crash.

Cần phân biệt:

- `EXIT`: hành vi khi shell process kết thúc trong các trường hợp có thể xử lý.
- `INT`/`TERM`: tín hiệu mà shell có thể bắt và quyết định thoát.
- Child process: có thể nhận tín hiệu khác hoặc còn chạy sau parent.
- External supervisor: có thể gửi TERM rồi KILL sau một khoảng grace.

Một `trap EXIT` chỉ in “dọn dẹp” chưa chứng minh file/lock đã được dọn. Test phải kiểm tra **hậu điều kiện ở filesystem và tiến trình**.

## 16. Bash: đăng ký cleanup ngay sau khi tạo workspace

Ví dụ chỉ dùng file và directory do script tạo:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

root="${TMPDIR:-/tmp}"
[[ "$root" = /* && -d "$root" ]] || exit 2
workdir="$(mktemp -d "${root%/}/cancel-lab.XXXXXXXX")" || exit 2

cleanup() {
    local rc=$?
    trap - EXIT
    if ! rm -f -- "$workdir"/input.txt "$workdir"/result.part; then
        printf 'cleanup: failed to unlink known files\n' >&2
        if (( rc == 0 )); then rc=1; fi
    fi
    if ! rmdir -- "$workdir"; then
        printf 'cleanup: workspace still exists or cannot be removed\n' >&2
        if (( rc == 0 )); then rc=1; fi
    fi
    exit "$rc"
}
trap cleanup EXIT

printf 'example\n' > "$workdir/input.txt"
printf 'result\n' > "$workdir/result.part"
```

Ví dụ tránh `rm -rf` trên đường dẫn mơ hồ; nó chỉ unlink **hai tên file xác định bên trong directory được tạo mới** rồi `rmdir` directory nếu rỗng. Nếu một file lạ xuất hiện trong workspace, `rmdir` thất bại thay vì xóa thứ script chưa xác định ownership.

`mktemp` có khác biệt giữa GNU/BSD/BusyBox; chỉ chạy khi tool/template hỗ trợ. Trong môi trường đa nền tảng, dùng filesystem API tạo temp directory có semantics đã kiểm tra.

## 17. Vì sao cleanup phải giữ mã thoát ban đầu?

Giả sử bước chính trả code 42 nhưng lệnh cuối trong cleanup trả 0. Nếu script không chụp status, một số đường code có thể vô tình báo thành công.

Quy tắc trong Bash:

```bash
cleanup() {
    local original_status=$?
    # Dọn theo chính sách ownership.
    exit "$original_status"
}
trap cleanup EXIT
```

Trong code thật, nếu cleanup lỗi và công việc chính thành công, có thể chuyển return code thành một code lỗi cleanup. Nếu công việc chính đã thất bại, ưu tiên **không làm mất mã lỗi chính**, đồng thời ghi cleanup issue riêng.

`trap - EXIT` bên trong handler trước `exit` ngăn logic tự gọi lại trên một số tình huống khó kiểm soát. Cũng cần tránh lệnh logging trong handler làm hỏng `$?` trước khi chụp.

## 18. Bash: `if ! command` làm đảo status quan sát

Một mẫu phổ biến nhưng dễ sai:

```bash
# Ví dụ về lỗi logic:
# if ! some_command; then
#     rc=$?
# fi
```

`!` đảo trạng thái: trong nhánh `then`, `$?` có thể là 0 do toán tử `!` vừa được đánh giá thành công, không còn là status gốc.

Mẫu đúng khi cần giữ status:

```bash
if false; then
    printf 'step=example state=ok\n'
else
    rc=$?
    printf 'step=example state=failed code=%s\n' "$rc" >&2
fi
```

Đây là demo an toàn chỉ dùng builtin `false`, không thay dữ liệu hoặc gửi tín hiệu. Khi test một CLI thật, phải biết **mã lỗi đặc thù** của nó trước khi suy failure category.

## 19. Bash: cài đặt handler cho TERM/INT

Trong một **script Bash chạy riêng**, có thể tổ chức:

```bash
trap 'exit 130' INT
trap 'exit 143' TERM
trap cleanup EXIT
```

Handler `INT`/`TERM` thoát để `EXIT` trap được thực thi. Mã `130`/`143` phù hợp quy ước phổ biến `128 + signal number` trên Unix, nhưng **không là hợp đồng universal** của mọi tool/scheduler, và số hiệu signals có khác giữa platforms.

Các trap có thể chạy sau một blocking foreground command chứ không ngay lập tức. Khi shell nhận tín hiệu, child cũng có thể nhận hoặc không; vì vậy một trap ở parent **chưa tự giải quyết tiến trình con**.

Để kiểm chứng, chạy script thử dưới supervisor có quyền sở hữu PID, gửi tín hiệu tới **đúng PID child đã tạo**, sau đó kiểm tra status và tài nguyên bằng process quan sát riêng.

## 20. Bash `set -e` không thay test lỗi tường minh

`set -e` (errexit) chịu nhiều ngoại lệ theo ngữ cảnh: lệnh nằm trong `if`, một số thành phần `&&`/`||`, pipeline và function được gọi trong điều kiện có thể không khiến script exit như trực giác.

Một test không nên chỉ assert “`set -e` đã bật”. Nó phải đưa lệnh fail ở các vị trí thật:

```bash
do_step() {
    false
    printf 'this line may or may not be reached by context\n'
}

# Khác nhau về ngữ nghĩa ngữ cảnh:
# do_step
# if do_step; then ...; fi
```

Block trên chỉ **minh họa, không tự gọi function**. Khi cần hợp đồng lỗi ổn định, kiểm tra status từng bước quan trọng bằng `if command; then ... else ... fi` và thiết kế function trả code tường minh.

## 21. Bash `pipefail` và test timeout của pipeline

Trong Bash, pipeline mặc định thường có status của stage cuối. Với `set -o pipefail`, status có thể phản ánh stage thất bại ở phía trước.

```bash
set -o pipefail
false | cat
rc=$?
printf 'pipeline status=%s\n' "$rc"
```

Đoạn chỉ dùng builtins/`cat`, không có input nhạy cảm và không tạo file. Trên Bash, `rc` được dự kiến khác 0. Với `#!/bin/sh` không phải Bash, `pipefail` có thể không được hỗ trợ.

Nếu muốn biết **mỗi stage** bị gì, chụp `PIPESTATUS` của Bash **ngay sau pipeline**, trước khi chạy `printf`/assignments có thể thay giá trị. Khi pipeline chứa child bị timeout, kiểm tra stage nào bị dừng và stage nào nhận broken pipe.

## 22. Timeout bằng GNU `timeout`: một dependency của CLI

Trên GNU coreutils, công cụ `timeout` thường được dùng:

```bash
# Chỉ minh họa với child thử nghiệm:
timeout --signal=TERM --kill-after=2s 3s sleep 30
rc=$?
printf 'timeout-wrapper status=%s\n' "$rc"
```

Nếu child vẫn chạy sau 3 giây, wrapper thường gửi TERM; nếu cần, sau thêm khoảng grace có thể dùng KILL theo option `--kill-after`. GNU `timeout` dùng **124** để báo timeout trong chế độ thông thường, nhưng có các mã riêng (ví dụ lỗi wrapper, không gọi được command, bị kill) và option `--preserve-status` thay đổi behavior.

**Không giả `timeout` là tiện ích có sẵn trên mọi macOS/BSD/BusyBox/PowerShell**, cũng không suy status 124 ở tất cả implementations. Phiên bản, command-line options và child behavior phải có trong test contract.

## 23. Hết timeout có thể chỉ dừng wrapper, không kiểm soát mọi descendant

Một command có thể spawn cây:

```text
timeout wrapper
  → shell script
      → worker A
      → worker B
          → helper C
```

Việc một process nhận TERM **không đảm bảo cả cây** dừng, đặc biệt với detached sessions, daemonized grandchildren, process groups khác hoặc tool cố tình ignore signals.

Một test production-grade phải xác định:

- Ai tạo ra và sở hữu từng child.
- Child có join process group/session nào.
- Supervisor có khả năng quản lý cả cây/container/job object hay không.
- Child có thể tạo file/socket/network traffic sau khi parent kết thúc không.
- Khi cleanup output, có child nào vẫn dùng file không.

**Không tự gọi `kill -TERM -- -PGID` nếu chưa xác minh process group và phạm vi ownership**: sai group có thể ảnh hưởng terminal hoặc processes ngoài bài test.

## 24. Dùng PID từ `$!` để theo dõi child do mình tạo

Trong Bash, sau một background command `command &`, `$!` thường cung cấp PID của job/process gần nhất theo shell semantics. Ví dụ thử trên **một sleep do chính script tạo**:

```bash
sleep 2 &
child_pid=$!

if kill -TERM "$child_pid" 2>/dev/null; then
    printf 'sent TERM to owned child\n'
else
    printf 'child had already exited or is inaccessible\n'
fi

if wait "$child_pid"; then
    printf 'child exited successfully\n'
else
    rc=$?
    printf 'child exited nonzero, code=%s\n' "$rc"
fi
```

Mục đích là **kiểm tra luồng chấm dứt và reap**, không đưa một PID ngẫu nhiên từ user vào `kill`. Ngay cả với PID do parent nhận, có race nếu child thoát và PID được tái sử dụng; bài học an toàn là giới hạn vùng thử, theo dõi process lifetime và dùng process handles/supervisor APIs khi có.

Không assert mọi máy luôn trả đúng 143 từ `wait`: cách status phản ánh tín hiệu phụ thuộc shell/platform và thứ tự sự kiện.

## 25. `kill -0` không phải phép chứng minh tiến trình là “con của mình”

`kill -0 PID` thường được dùng để thử tiến trình tồn tại và có quyền gửi signal, nhưng:

- Có thể báo thành công với tiến trình không còn làm việc hữu ích.
- Có thể không phân biệt zombie hoặc PID đã được reuse.
- Có thể thất bại vì quyền dù process tồn tại.
- Không xác nhận process là cùng identity/command mà job tạo ban đầu.

Với child do shell khởi chạy, ưu tiên `wait` và process ownership record từ lúc tạo. Với ứng dụng runtime, dùng object/handle được trả bởi process creation API. Không dùng `pgrep` theo chuỗi tên rồi `kill` mọi match để làm test hủy.

## 26. `wait` không đồng nghĩa tự động kill child

Trong Bash, `wait PID` chờ child kết thúc theo semantics shell; nó **không** tự gửi TERM/KILL nếu đã chờ quá lâu.

```bash
# Chỉ minh họa:
# worker &
# pid=$!
# wait "$pid"
```

Nếu cần timeout, phải dùng cơ chế bên ngoài như GNU `timeout` với command trực tiếp hoặc supervisor/job runtime có thể yêu cầu dừng. Khi child spawn descendants, chờ PID parent chưa đủ chứng minh descendants đã kết thúc.

Tránh dùng `wait` không tham số nếu shell session có nhiều background jobs **không thuộc riêng test**. Chỉ chờ các PIDs do bài thử tạo và đã ghi nhận.

## 27. Ngắt khi Bash đang chờ foreground command

Khi Bash đang đợi một foreground executable hoàn tất, Bash có thể trì hoãn việc xử lý trap cho tới lúc command kết thúc hoặc bị tác động theo quy tắc signal/wait của shell. `Ctrl+C` từ terminal còn có thể gửi INT tới cả foreground process group.

Vì vậy test phải xác định rõ:

```text
A: send SIGTERM directly to script parent PID
B: send SIGTERM directly to child PID
C: press Ctrl+C in interactive terminal
D: cancel job via CI/orchestrator
```

Bốn hành động ấy **không nhất thiết tương đương**. Không dùng kết quả của A làm bằng chứng mọi trường hợp C/D đều cleanup.

## 28. Dọn tiến trình con theo thứ tự sở hữu

Một chiến lược thường hợp lý:

1. Ngừng tạo task/child mới.
2. Gửi yêu cầu hủy tới các child đang sở hữu, nếu chúng còn chạy.
3. Đóng/flush những input streams cần thiết để child có thể thoát.
4. Chờ child có giới hạn thời gian theo hợp đồng.
5. Force-stop theo phạm vi chính xác nếu chính sách cho phép.
6. Xác minh child đã kết thúc.
7. Sau cùng dọn temp files và locks mà child đã dùng.

Không xóa input file trước khi child được yêu cầu kết thúc nếu child có thể tiếp tục đọc. Ngược lại, trong pipeline streaming, đóng input có thể chính là cách thông báo EOF cần thiết để child tự dừng. **Thứ tự phải theo giao thức** giữa parent và child.

## 29. Bash: khi nào có thể xóa temp directory?

Giả sử child đang ghi `$workdir/output.part`:

```text
Parent creates private workdir
Parent starts child writing output.part
Parent receives TERM
Parent requests child stop
Parent waits for child exit
Parent removes output.part
Parent removes empty workdir
```

Trên POSIX, `unlink` có thể xóa tên file ngay cả khi handle còn mở; điều đó không có nghĩa child đã dừng ghi vào inode đang mở. Trên Windows, delete có thể thất bại do file-sharing rules. Trong cả hai trường hợp, **chờ child hoàn tất** và kiểm tra output ownership giúp tránh cleanup sai thời điểm.

## 30. PowerShell có ba mô hình “chờ” khác nhau

Trong PowerShell, cần phân biệt:

- **Cmdlet PowerShell** chạy trong runspace/pipeline và có error handling theo semantics PowerShell.
- **Background job** tạo bởi `Start-Job` và quản lý bằng `Get-Job`, `Wait-Job`, `Stop-Job`, `Receive-Job`, `Remove-Job`.
- **Native process** như `python.exe`, `git` hoặc tool riêng, quản lý bằng process APIs như `Start-Process -PassThru`/`System.Diagnostics.Process`.

`Wait-Job` không chờ một PID bất kỳ và `Wait-Process` không tự quản lý PowerShell job objects. Một native executable được gọi đồng bộ qua `&` còn có cách trả status khác một `Start-Job` chạy trong session background.

Trước khi viết test timeout, xác định **đối tượng thực sự cần hủy** và cơ chế nào có thể kiểm soát vòng đời của nó.

## 31. PowerShell `try/finally` dọn tài nguyên trong những đường có kiểm soát

```powershell
$owned = [System.Collections.Generic.List[string]]::new()
try {
    Write-Output 'stage=prepare'
    # Chỉ thêm các tài nguyên vừa thực sự tạo vào $owned.
    Write-Output 'stage=execute'
}
finally {
    Write-Output 'stage=cleanup'
    # Dispose/Remove-Item -LiteralPath theo ownership policy.
}
```

`finally` thường được thực thi khi control thoát khỏi `try` theo đường xử lý bình thường, kể cả nhiều exception và `return`. Nhưng nó **không có bảo đảm** khi process bị force-stop, runtime crash, tắt máy hoặc một số kiểu host termination.

Trên PowerShell, **non-terminating errors** từ một cmdlet có thể không chuyển control sang `catch`. Nếu cần fail-fast, dùng `-ErrorAction Stop` theo API hoặc kiểm tra error records/return value rõ ràng; chỉ bọc `try/catch` không tự biến mọi lỗi thành exception.

## 32. Khác biệt giữa `Stop-Job` và hết thời gian chờ của `Wait-Job`

`Wait-Job -Timeout N` giới hạn **thời gian chờ trong cmdlet**, không mang nghĩa “job sẽ bị kill sau N giây”. Nếu timeout, job có thể vẫn chạy và tiếp tục ghi output.

```powershell
# Minh họa về ý nghĩa, không chạy job thật trong snippet:
# $job = Start-Job -ScriptBlock { Start-Sleep -Seconds 30 }
# $done = Wait-Job -Job $job -Timeout 1
# if ($null -eq $done) {
#     # Đây là timeout chờ, chưa phải job stopped.
#     Stop-Job -Job $job
# }
```

Sau yêu cầu `Stop-Job`, vẫn cần xác minh state và thu hồi/loại bỏ job object theo phiên bản. Với một job chạy native child processes hoặc đã thoát ra ngoài scope runspace, dừng job **không chứng minh mọi descendant đã kết thúc**.

## 33. PowerShell: bài mẫu `Start-Job` có cleanup không để job lưu trong session

Ví dụ dùng một **job mới do chính snippet tạo**:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 5
    'finished'
}

try {
    $completed = Wait-Job -Job $job -Timeout 1
    if ($null -eq $completed) {
        Write-Output 'wait_timeout=true; requesting stop'
        Stop-Job -Job $job -ErrorAction Stop
    }
    else {
        Write-Output "state=$($job.State)"
    }
}
finally {
    if ($job.State -in @('Running', 'NotStarted', 'Stopping')) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
    }
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

Snippet này chỉ tác động tới **job object được tạo và giữ trong biến `$job`**. Không gọi `Get-Job | Stop-Job` trong một phiên dùng chung, vì hành động đó có thể dừng các công việc của người khác.

`Start-Job` phụ thuộc host/runtime có hỗ trợ jobs; duration và state transitions có thể khác theo scheduler. Đây là bài kiểm tra **chờ, yêu cầu dừng và dọn job object**, không là phép chứng minh mọi native child của job đã bị tiêu diệt.

## 34. PowerShell `Wait-Process -Timeout` không kill process

Trên những phiên bản/cấu hình có cmdlet `Wait-Process` và parameter `-Timeout`, ý nghĩa thường là **giới hạn thời gian cmdlet đợi một tiến trình kết thúc**.

```powershell
# Chỉ là khung ý tưởng với PID đã lấy từ process của bài thử:
# Wait-Process -Id $ownedPid -Timeout 2 -ErrorAction Stop
```

Nếu hết hạn, có thể có lỗi timeout nhưng process vẫn chạy. `Wait-Process` không thay thế `Stop-Process` và không tự thiết kế grace period.

Đừng viết test nhận một PID do người dùng nhập rồi `Stop-Process -Id` để “dọn” một case timeout. Dùng process object/handle của **process chính bài tạo**, kiểm tra identity và quản lý ownership. PID có thể bị reuse sau khi process cũ chết.

## 35. `Start-Process -PassThru` trả process object nhưng không có timeout tự động

`Start-Process -PassThru` có thể trả `System.Diagnostics.Process` object để caller theo dõi. `-Wait` đợi kết thúc, nhưng không tự có một deadline riêng do người dùng chỉ định ở mọi host/version.

```powershell
# CẤU TRÚC MINH HỌA — $trustedExecutable đã được xác minh:
# $p = Start-Process -FilePath $trustedExecutable -ArgumentList @('--safe-mode') -PassThru
# $finished = $p.WaitForExit(1500)
# if (-not $finished) { ... handle controlled cancellation ... }
```

`WaitForExit(milliseconds)` là method của process object, thường trả Boolean hoàn tất trong khoảng chờ. Nếu false, **nó không tự hủy child**.

Khi gọi native program trên Windows, PowerShell 5.1 vs 7+ và process argument serialization còn ảnh hưởng passing của arguments. Một test cleanup không nên trộn cả sự cố quoting/argument passing nếu không có mục tiêu đo riêng.

## 36. .NET `Process.WaitForExit` và `Kill` có hai trách nhiệm

Giả lập thiết kế:

```text
p = StartOwnedChild()
if p.WaitForExit(operationTimeoutMs) is false:
    RequestGracefulStopIfSupported(p)
    if p.WaitForExit(graceMs) is false:
        ForceStopOwnedProcessIfAuthorized(p)
        p.WaitForExit(reapTimeoutMs)
DisposeProcessHandle(p)
```

Trong .NET, `Process.Kill()` nhắm process được quản lý; các overload hỗ trợ kết thúc **entire process tree** có điều kiện .NET version/OS, không có mặt như nhau ở Windows PowerShell 5.1/.NET Framework. Kiểm thử trên runtime đích thay vì giả mọi bản PowerShell dùng cùng overload.

Ngay cả API force-kill cả cây cũng có race khi descendants đã detach hoặc process mới được spawn. Test phải xem supervisor có cần Windows Job Object, Unix process group/session, container cgroup hay một service manager chuyên trách.

## 37. Không dùng `CloseMainWindow` như TERM phổ quát

Trên Windows, một số GUI process có message loop và main window có thể nhận yêu cầu đóng cửa sổ từ `CloseMainWindow()`. Nhiều console/services/headless programs **không có main window** hoặc không xử lý lời gọi ấy như một shutdown request.

Vì vậy một test hủy native process cần tài liệu **giao thức stop của chính executable**:

- CTRL event trong console với ràng buộc Windows process group.
- IPC, HTTP/admin endpoint, cancellation protocol.
- Service control manager/Windows service stop.
- Process termination nếu không có graceful channel và được phép.

**Không coi `CloseMainWindow()` là tương đương `SIGTERM` trên Unix** cho mọi command-line program.

## 38. PowerShell `Stop-Process` có tác dụng rộng hơn `Stop-Job`

`Stop-Process -Id` hoặc `-InputObject` yêu cầu chấm dứt process theo khả năng OS/permissions. Nó có thể làm chương trình **không kịp cleanup**, và không đồng nghĩa với dừng PowerShell job object.

Trong lab:

- Chỉ dùng process object được tạo trong cùng bài thử.
- Không dùng `Stop-Process -Name` với tên phổ biến như `powershell`, `python`, `node`.
- Không xóa hoặc dừng service production để mô phỏng timeout.
- Ghi lại child ID/handle, và xác nhận nó thực sự được dọn sau test.
- Kiểm tra permissions thay vì chạy toàn bộ terminal dưới quyền admin.

Khi cần hủy “mềm”, ưu tiên protocol của ứng dụng và một grace period. Force-stop là phương án cuối theo policy.

## 39. Windows Task Scheduler/service timeout khác PowerShell nội bộ

Một job PowerShell chạy theo Task Scheduler có thể bị scheduler dừng theo cấu hình task, hoặc chạy dưới account khác user tương tác. Windows Service cũng có vòng đời stop riêng.

Một `try/finally` trong script không bảo đảm chạy khi scheduler **cưỡng bức kết thúc process**. Vì vậy cần test ở hai tầng:

1. **Application level:** lỗi/timeout được phát hiện và cleanup trong script.
2. **Host level:** scheduler/service thực hiện cancellation, kill hoặc reboot; sau đó kiểm tra tài nguyên còn lại bằng supervisor/recovery job.

Không suy từ thành công của `Stop-Job` trong terminal rằng Task Scheduler sẽ chờ cleanup giống hệt. Identity, working directory, filesystem ACL và environment có thể khác.

## 40. PowerShell pipeline error không giống native exit code

Trong PowerShell:

- `$?` là Boolean success status của hoạt động gần nhất theo semantics PowerShell.
- `$LASTEXITCODE` là numeric exit status của native command gần nhất (hoặc một số dạng script invocation).
- Cmdlets có thể báo **non-terminating errors** mà không ném exception.
- `$ErrorActionPreference` và các biến/cấu hình cho native errors khác nhau theo phiên bản PowerShell.

Test nên chụp mã lỗi **ngay sau lệnh** và xác minh ý nghĩa. Không dùng `$?` như bản sao một mã Unix `$?`; cũng không gọi thêm cmdlet rồi mới suy `$LASTEXITCODE` chắc chắn vừa được cập nhật.

## 41. PowerShell: ưu tiên tài nguyên có `Dispose` tường minh

Một process có thể dùng FileStream, network connections, mutexes và handles. Trong `finally`, dọn theo thứ tự dependency:

```powershell
$stream = $null
try {
    # $stream = [System.IO.FileStream]::new(...)
    Write-Output 'task phase'
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
```

`Dispose` có thể ném exception; nếu đang xử lý lỗi gốc, cần policy ghi nhận secondary cleanup error mà không che mất nguyên nhân ban đầu. Ngay cả khi `Dispose` hoàn thành, child giữ cùng file cũng có thể chưa kết thúc.

Với PowerShell `-LiteralPath`, script có thể xóa đúng file có wildcard chars trong tên mà không vô ý match nhiều files. Không coi `Remove-Item -Force` là giải pháp quyền truy cập với ACL bị từ chối.

## 42. `try/finally` không phải orchestrator cho process tree

Một job có thể có native children, background jobs và external workers do API khác tạo. Nếu chỉ viết:

```powershell
try {
    # Start some child jobs.
}
finally {
    # Remove some temp files.
}
```

thì không rõ child nào đã dừng, còn kết nối nào hoặc ai giữ lock. Test cần **registry các handles/child processes theo ownership**, và cleanup phải stop/wait trước khi xóa tài nguyên shared với child.

Trong production, cân nhắc một supervisor biết quản lý process tree thay vì một loạt PID strings, đặc biệt khi external tools daemonize hoặc chạy qua `cmd.exe /c`.

## 43. Windows và Unix không có cùng stop signal contract

Trên Unix, `SIGTERM` có ý nghĩa phổ biến; trên Windows, các API terminate/console control events có model khác. PowerShell chạy trên Linux có thể điều khiển native Unix processes bằng APIs phù hợp, còn PowerShell chạy Windows không thể áp nguyên một lệnh gửi POSIX signal cho mọi process.

Kiểm thử cross-platform phải mô tả **logical intent** thay vì giả mọi hệ dùng một tín hiệu:

```text
cancel_requested
grace_period_elapsed
force_stop_attempted
child_exited
cleanup_complete
```

Từ logical events này, adapter theo OS/runtime sẽ quyết định API cụ thể. Không hardcode “exit 143” làm success criteria duy nhất cho test Windows.

## 44. Unit test cleanup không cần thực sự gửi signal OS

Một cách an toàn để unit-test logic cleanup là gọi trực tiếp hàm xử lý với **fake resource owner**, giả lập các outcomes:

```text
FakeProcess:
    request_stop() increments counter
    wait() returns timed-out then completed
FakeFile:
    close() records invocation
    remove() throws permission error on first attempt
FakePublisher:
    never_called_before_validation
```

Kiểm tra rằng:

- Stop được gọi trước khi remove input file.
- Không publish khi operation timeout.
- Cleanup chạy đúng một lần theo contract.
- Main failure không bị che bởi cleanup failure.
- Error events không chứa raw credentials.

Đó là phép thử **thứ tự điều khiển**, không thay integration test với OS thật. Kết hợp cả hai nhưng giới hạn fault injection trên tài nguyên lab.

## 45. Python `subprocess.run(timeout=...)` kiểm tra một child trực tiếp

Trong Python, `subprocess.run` hỗ trợ tham số `timeout` cho giao tiếp/chờ child. Ví dụ dùng **chính Python interpreter** làm child thử nghiệm:

```python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(5)"],
        timeout=0.25,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
except subprocess.TimeoutExpired:
    print("PASS: direct test child exceeded deadline")
```

Khi `subprocess.run` gặp timeout, Python thường **kill và wait cho direct child** trước khi phát sinh lại `TimeoutExpired`. Đây là lý do ví dụ không tự để một Python child chạy tới hết 5 giây trong tình huống thông thường.

**Giới hạn:** child có thể spawn grandchildren; `subprocess.run` không cam kết quản lý mọi descendant/daemon đã tách nhóm. Process startup có thể không bị gián đoạn ngay trong mọi OS, nên timeout wall-clock không phải một deadline tuyệt đối tới từng mili-giây.

## 46. Python `Popen.communicate(timeout=...)` khác `subprocess.run`

Với `Popen`, khi `communicate(timeout=...)` ném `TimeoutExpired`, **child không được tự động kill chỉ bởi lời gọi `communicate`**. Caller phải quyết định stop rồi reap.

```python
import subprocess
import sys

proc = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(5)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    stdout, stderr = proc.communicate(timeout=0.25)
except subprocess.TimeoutExpired:
    proc.kill()                    # Chỉ direct child do ví dụ tạo
    stdout, stderr = proc.communicate()  # Reap child, drain pipes

print("direct child exit =", proc.returncode)
```

`kill()` trong ví dụ là **force-stop** cho child thử nghiệm; nó không kiểm thử khả năng graceful TERM của ứng dụng thật. Với tool sản xuất, phải định nghĩa kênh cancel mềm và grace trước force-stop.

Nếu gọi `proc.wait()` thay `communicate()` trong một program đang gửi rất nhiều stdout/stderr tới `PIPE`, có nguy cơ deadlock do pipe buffers đầy. Test nên thu/dẫn hai luồng theo API không làm child bị chặn.

## 47. Python timeout không thay kiểm tra output và exit code

Một child có thể kết thúc trước hạn nhưng trả code khác 0 hoặc ghi output lỗi:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(7)"],
    timeout=2,
    check=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
)
assert result.returncode == 7
print("FAILURE CASE captured code:", result.returncode)
```

Ví dụ có `check=False` để có thể **tự assert code 7**; với `check=True`, Python ném `CalledProcessError` khi child nonzero. Phân biệt failure của tool, `TimeoutExpired` và lỗi `OSError` khi không thể tạo process.

Không ép mọi exception thành status “timeout” để làm đơn giản log: mỗi lỗi cần remediation khác nhau.

## 48. Python `asyncio.wait_for` timeout một awaitable, không nhất thiết hủy tác vụ nền

`asyncio.wait_for(awaitable, timeout)` có thể hủy một task/coroutine khi hết hạn, nhưng một tác vụ đã giao cho thread/process ngoài event loop **không bắt buộc tự dừng** chỉ vì awaitable đã bị cancel.

```python
import asyncio

async def lab():
    try:
        await asyncio.wait_for(asyncio.sleep(5), timeout=0.25)
    except TimeoutError:
        print("async wait timeout observed")

asyncio.run(lab())
```

Đây là bài không mở process hay file; nó cho thấy timeout/cancellation trong event loop. Trong ứng dụng thật, mọi `finally` của coroutine có thể cần thời gian để chạy và một tác vụ không hợp tác có thể làm việc dừng chậm hơn deadline.

**Không đồng nhất cancellation của Future/Task với force-kill native child.** Nếu coroutine tạo `subprocess`, phải quản lý process object và reap riêng.

## 49. Python `asyncio` subprocess: hủy việc chờ chưa chắc dừng child

Một chương trình có thể gọi `asyncio.create_subprocess_exec` rồi đợi child qua `await proc.wait()`. Nếu chỉ wrap `proc.wait()` bằng `asyncio.wait_for`, khi hết hạn, **việc chờ** bị cancel chứ child có thể tiếp tục chạy.

Phải viết giao thức:

```text
proc = async_spawn_owned_child()
try:
    await bounded_wait(proc)
except timeout:
    request_stop_or_terminate(proc)
    await bounded_grace_wait(proc)
    if still_running:
        force_stop_owned_process(proc)
    await reap_process(proc)
finally:
    close_streams_and_owned_workspace()
```

Đó là **pseudocode**, không phải Python runnable. Quan trọng nhất là tách timeout của `await` khỏi trách nhiệm stop/wait của process.

Trên Windows, `Process.terminate()` của Python có hành vi termination khác gửi Unix SIGTERM; test cross-platform phải biết OS contract.

## 50. POSIX process group giúp quản lý descendants nhưng cũng có rủi ro

Một Python program trên POSIX có thể dùng `start_new_session=True` khi tạo process để nó có session/process-group mới, nhờ đó supervisor có khả năng quản lý một nhóm process **đã được cô lập rõ**.

Tuy nhiên:

- Một grandchild có thể chủ động tạo session/group khác.
- PID/PGID có thể bị tái sử dụng.
- Sai PGID có thể gửi tín hiệu cho processes không thuộc job.
- Không có tương đương portable trực tiếp trên Windows.
- Process group không thay cleanup files, sockets hoặc published output.

Bài này **không cung cấp lệnh kill âm PGID có thể copy chạy mù quáng**. Hãy dùng process supervisor/cgroup/job-object API khi cần stop tree, với kiểm chứng ownership và test trên môi trường cô lập.

## 51. Node.js `child_process.spawn`: timeout và AbortSignal có version semantics

Node.js hỗ trợ gọi child với `spawn`, `execFile` và `exec`. Tùy phiên bản, các APIs hỗ trợ `timeout`/`signal` hoặc `AbortController` trong các options tương ứng.

```javascript
const { spawn } = require("node:child_process");

const child = spawn(process.execPath, [
  "-e",
  "setTimeout(() => {}, 5000)"
], {
  stdio: ["ignore", "ignore", "pipe"]
});

const timer = setTimeout(() => {
  child.kill();   // Chỉ child do snippet tạo; không đảm bảo descendants
}, 250);

child.on("error", err => {
  clearTimeout(timer);
  console.error("spawn error:", err.message);
});

child.on("close", (code, signal) => {
  clearTimeout(timer);
  console.log("closed:", code, signal);
});
```

Đây là ví dụ quản lý một child Node riêng. `child.kill()`/`killSignal` có semantics khác giữa POSIX và Windows; `close` thường giúp quan sát streams đã đóng sau khi process kết thúc.

Trên production, dùng stop protocol mềm, grace time và final force-stop theo policy; không giả một `kill()` mặc định đảm bảo mọi child và grandchildren đã thoát. Test theo Node version thực được cài.

## 52. Node.js `exec` và `maxBuffer` là hai loại giới hạn khác timeout

Với `child_process.exec`, command string thường chạy qua shell và callback có thể buffer stdout/stderr. Ngoài timeout, `maxBuffer` giới hạn kích thước output được giữ trong memory; vượt ngưỡng có thể làm child bị chấm dứt theo API behavior.

**Không gọi trường hợp output vượt buffer là timeout**. Hai điều kiện phải có test riêng:

| Giới hạn | Nguồn lỗi | Điều cần xác minh |
|---|---|---|
| `timeout` | Thời gian quá hạn | Child bị hủy/reap theo contract |
| `maxBuffer` | Output quá lớn | Có mất/truncate output và error không |
| Process exit nonzero | Lỗi ứng dụng | Mã và stdout/stderr đúng |
| Spawn error | Không tạo được process | Không có child, cleanup vẫn chạy |
| AbortSignal | Hủy theo yêu cầu caller | Signal xử lý, child/streams được dọn |

Tránh dùng `exec("... " + userInput)` chỉ để dễ debug timeout: shell interpolation tạo thêm nguy cơ command injection.

## 53. Java và Go: dùng APIs timeout/cancellation rõ ràng

Trong Java, `Process.waitFor(timeout, unit)` giới hạn chờ, **không tự kill process** nếu trả false. Sau đó phải hủy direct process đúng policy, chờ kết thúc và dọn streams.

Trong Go, `exec.CommandContext` ràng buộc child với một `context.Context`: khi context bị cancel, hành vi mặc định có thể dùng `Process.Kill` để dừng **direct process**. Đây không phải graceful shutdown cho mọi application hay toàn process tree.

```go
package main

import (
    "context"
    "fmt"
    "os/exec"
    "time"
)

func main() {
    ctx, cancel := context.WithTimeout(context.Background(), 250*time.Millisecond)
    defer cancel()

    // Chỉ mô tả cấu trúc; chọn executable giả định đã được xác minh.
    cmd := exec.CommandContext(ctx, "example-worker", "--safe")
    fmt.Printf("command=%q deadline_set=%t\n", cmd.Args, true)
    // Không gọi cmd.Run() trong ví dụ.
}
```

Không hardcode một timeout phù hợp cho mọi workload. Nếu ứng dụng yêu cầu dừng mềm, Go có những cách tùy chỉnh như `cmd.Cancel`/`WaitDelay` ở các phiên bản hỗ trợ; phải pin Go runtime/API và thử chính tool đích.

## 54. Timeout API không thay chuyện “stop child” trong mọi runtime

Tổng hợp:

| API | Timeout ngừng chờ? | Có tự dừng direct child? |
|---|---|---|
| GNU `timeout` | Có | Thường gửi signal theo cấu hình |
| Bash `wait` | Không có timeout option portable đơn giản | Không |
| PowerShell `Wait-Job -Timeout` | Có | **Không** tự stop job |
| PowerShell `Wait-Process -Timeout` | Có | **Không** |
| .NET `Process.WaitForExit(ms)` | Có | **Không** |
| Python `subprocess.run(timeout=)` | Có | **Có**, với direct child theo API |
| Python `Popen.communicate(timeout=)` | Có | **Không** tự kill |
| Python `asyncio.wait_for` | Có | Hủy awaitable; không cam kết native child |
| Java `Process.waitFor(timeout, unit)` | Có | **Không** |
| Go `exec.CommandContext` | Context cancel | Mặc định dừng direct child khi context canceled |
| Node `spawn` với timer/abort | Theo cách caller cấu hình | Phụ thuộc API/options, không luôn descendants |

Đọc table với **phiên bản runtime cụ thể**, không dùng nó thay documentation của API. “Đã gửi stop” khác “child đã exit”, và “child đã exit” khác “tài nguyên của nó đã được cleanup”.

## 55. Kiểm thử khi stdin/stdout/stderr có backpressure

Một child có thể:

- Đọc stdin cho đến EOF.
- Ghi rất nhiều stdout/stderr.
- Chờ parent đọc response.
- Giữ một file descriptor đang mở.
- Đợi lock mà parent đang giữ.

Một test timeout có thể tự gây deadlock nếu parent chỉ `wait` trong lúc child chờ pipe output được tiêu thụ. Test phải nêu protocol:

```text
Parent writes request to stdin
Parent closes stdin when request finished
Parent consumes stdout/stderr concurrently or via communicate API
Parent waits with deadline
On timeout: request stop, drain/close, reap child
```

Dữ liệu nhạy cảm không nên được in trọn stdout/stderr chỉ để debug deadlock. Với test, dùng **fake payload và bytes count**, áp giới hạn output size để tránh đầy disk/CI log.

## 56. Temp file và lock cleanup khác “xóa mọi file match pattern”

Giả sử job dùng:

```text
/tmp/worker.abcdef/job.in
/tmp/worker.abcdef/job.out.part
/tmp/worker.abcdef/lock
```

Đây là các tên **minh họa** bên trong một directory giả định được tạo bằng API an toàn. Khi ngắt:

1. Ngừng child đang ghi `job.out.part`.
2. Đóng file streams và release lock handle.
3. Bỏ partial output theo commit policy.
4. Xóa entries **được biết thuộc job này**.
5. Chỉ xóa directory khi rỗng.
6. Ghi orphan/recovery event nếu cleanup không hoàn tất.

Không dùng `rm -rf /tmp/worker.*`, bởi nó có thể xóa workspace của job khác hoặc process đang chạy. Tương tự, PowerShell `Remove-Item -Path "$root\*" -Recurse` có thể match ngoài phạm vi dự định; dùng `-LiteralPath` và ownership record.

## 57. Lock sau crash không thể suy chỉ từ PID

Một lock marker có thể ghi:

```text
pid=12345
start_time=...
host=worker-a
```

Nếu process chết, PID có thể được tái sử dụng. Trên container, cùng PID có thể chỉ processes khác nhau theo namespace; trên network filesystem, host khác có thể dùng PID trùng.

Một reaper chỉ nhìn `kill -0`/PID file rồi xóa lock có thể nhầm file của một job đang chạy. Cần **owner identity, generation ID/lease, timeout và backend lock semantics**. Trong local process, handle-based locks như `flock`/Windows file sharing được ưu tiên khi phù hợp.

Test crash phải kiểm tra khả năng lần chạy sau lấy lại lock **qua protocol hợp lệ**, không đơn giản xóa file lock theo tên.

## 58. Không dùng timeout để giả lập mọi kiểu lỗi

Một số lỗi không thể tái hiện chỉ bằng `sleep`:

- Permission denied khi cleanup.
- Tràn dung lượng/disk full.
- Network partition và retry.
- File đã bị xóa bởi actor khác.
- Interrupted system call/partial write.
- Deadlock giữa hai locks.
- Child tự thoát 0 nhưng output thiếu.
- Parent bị KILL trước khi tạo resource registry.

Mỗi lỗi cần **fault injection riêng**; `sleep` chỉ hữu ích để tạo một operation chờ đủ lâu so với deadline. Thiết kế suite theo failure modes và kiểm tra hậu điều kiện.

## 59. Dữ liệu fixture và secret trong test timeout

Khi kiểm thử job có credentials, không cần đưa token thật vào xtrace hoặc process arguments. Sử dụng:

- Dummy token có định dạng phù hợp nhưng không dùng được.
- Endpoint/fixture giả hoặc stub.
- Fake files trong private temp directory.
- Error types/status codes thay vì nguyên văn HTTP headers.
- Log event `cancel_reason=timeout`, `cleanup_status=ok/failed`.
- Giới hạn mức ghi log và retention của artifacts.

Không bật `bash -x` hoặc PowerShell transcript của một job có production secrets chỉ để thấy điểm dừng. Nếu xảy ra leak trong test, cũng cần áp dụng chính sách xử lý dữ liệu và access.

## 60. CI cancellation không nhất thiết giống người dùng nhấn `Ctrl+C`

Trong CI, runner có thể:

- Gửi TERM tới shell wrapper.
- Hủy trực tiếp container hoặc runner process.
- Chờ một grace period rồi dùng force termination.
- Hủy job do timeout của platform.
- Ngừng máy ảo ephemeral sau khi task được đánh dấu canceled.

Một test chạy `Ctrl+C` trong terminal developer **chưa đủ chứng minh** cùng trap chạy trên runner. Cần xem job implementation/shell selection/OS của CI và kiểm tra thực tế trong **test pipeline riêng** có quyền.

Kết quả cần đo: job cuối cùng có trạng thái canceled/timed-out chính xác không, child có bị bỏ lại không, artifact staging có được publish không và temp workspace có được dọn qua runner teardown hay reaper.

## 61. CI step timeout và workflow timeout là hai ranh giới khác nhau

Một automation có thể chứa:

```text
Step A: download input, deadline 20 s
Step B: run converter, deadline 2 min
Step C: validate and publish, deadline 30 s

Job overall deadline: 4 min
Runner shutdown grace: provider-defined
```

Nếu Step B timeout nhưng Step C vẫn chạy vì status bị nuốt, pipeline có thể publish partial output. Nếu job overall deadline đến trong lúc cleanup, CI runner có thể stop trước khi script xóa hết file.

Cần nêu trong policy:

1. Mọi bước quan trọng có deadline và error propagation rõ.
2. Publish chỉ xảy ra sau validate thành công.
3. Cleanup bước nào còn có thể chạy khi job bị canceled? Điều này phụ thuộc platform.
4. Dữ liệu còn lại trong external storage cần reaper/retention chính thức.
5. Job retry có idempotency contract để không ghi đè output hợp lệ.

## 62. Docker PID 1 và signal forwarding làm thay đổi test

Trong Docker container, process PID 1 nhận những signal từ runtime theo cơ chế container stop. Nếu entrypoint là một shell wrapper, signal tới **shell**, không nhất thiết được chuyển đúng cho worker process.

```dockerfile
# Exec form thường giúp giữ ranh giới arguments và PID rõ hơn:
ENTRYPOINT ["/app/worker"]
CMD ["--mode", "batch"]

# Một lựa chọn khác dùng shell form:
# ENTRYPOINT /app/worker --mode batch
```

Đây là trích đoạn minh họa, không phải Dockerfile đầy đủ. Exec-form không tự làm worker xử lý TERM tốt; worker phải có signal handler/cancellation support. Nếu wrapper phải thực thi shell logic, cần một thiết kế signal-forwarding và child-reaping đúng, có thể dùng `exec` thay shell ở bước cuối hoặc init process phù hợp.

**Test:** yêu cầu stop container thử với graceful timeout, xem worker có nhận yêu cầu, thoát trong hạn, không để descendant hoặc output dở dang, và không dựa vào việc PID 1 sẽ xử lý default signals như process thông thường.

## 63. Kubernetes termination là hợp đồng của Pod, không chỉ script

Kubernetes thường cho workload một khoảng **termination grace period** theo cấu hình trước khi force-kill process nếu chưa dừng. Container có thể được gọi preStop hook và gửi termination signal theo runtime/protocol tương ứng.

Trong test cần chú ý:

- `terminationGracePeriodSeconds` và thời gian thực sự còn cho worker.
- preStop hook có thể tiêu thụ một phần grace period.
- Readiness/draining: ngừng nhận request mới trước khi đóng connections.
- Sidecars và nhiều containers có lifecycle riêng tùy orchestration/version.
- Persistent volume/output store và Pod ephemeral filesystem.
- Child processes do worker spawn có thể cần supervisor/reap.
- Force-kill/eviction/node crash không cho handler hoàn tất.

Không coi xóa Pod thử là tương đương với “SIGTERM trực tiếp vào Bash script”. Kiểm tra bằng test deployment được cấp phép, **không tác động production workloads**.

## 64. Cron, systemd và Windows Task Scheduler có timeout riêng

- **Cron**: bản thân một cron expression chủ yếu quyết định thời điểm chạy, không tự cung cấp một deadline chung cho script. Job có thể overlap nếu lần trước chưa xong.
- **systemd**: service manager có cấu hình stop/timeout/kill mode; behavior phụ thuộc unit và PID tracking.
- **Windows Task Scheduler**: có giới hạn thời lượng và phương án dừng task theo settings, account/session riêng.
- **PowerShell scheduled job**: có thể khác `Start-Job` trong một console tương tác.

Test phải lấy **cấu hình của service manager đích** làm dữ kiện, không giả default giống nhau. Nếu job chạy lặp mỗi phút nhưng đôi khi mất 2 phút, cần thiết kế chống overlap và stale resources.

Trong ví dụ học tập, chỉ mô tả tình huống; không chỉnh service units, crontab hoặc Task Scheduler thật.

## 65. Race: operation hoàn tất cùng lúc deadline đến

Một test dễ không ổn định:

```text
operation completes at t=1.000 s
timeout fires at t=1.000 s
result becomes success or timeout depending on scheduling
```

Khi kết thúc sát ranh giới, thứ tự nhận event có thể khác giữa các lần chạy. Đây không luôn là bug; contract cần quyết định **ai có quyền chọn trạng thái cuối cùng**.

Cách thiết kế:

1. Dùng một state machine cho `RUNNING`, `CANCEL_REQUESTED`, `SUCCEEDED`, `FAILED`, `TIMED_OUT`.
2. Chỉ một chuyển đổi cuối cùng được chấp nhận bằng cơ chế synchronization phù hợp.
3. Chỉ publish output sau khi trạng thái/validation cho phép.
4. Nếu cancel đến **sau commit point**, xử lý như “đã hoàn thành” hoặc “canceled after commit” theo contract, không xóa output mù.
5. Test nhiều lần gần boundary để tìm race, không assert một thứ tự timing không được bảo đảm.

## 66. Trạng thái `CANCEL_REQUESTED` chưa bằng `CANCELED`

Một chương trình có thể đã nhận request hủy nhưng vẫn cần:

- Gửi stop tới child.
- Chờ child acknowledge.
- Hoàn tất một transaction rollback.
- Đóng sockets/files.
- Release lock.
- Báo kết quả cuối về scheduler.

Phân biệt logs:

```text
event=cancel_requested reason=deadline
event=child_stop_requested
event=child_exited status=terminated
event=cleanup_completed
event=job_final_status timed_out
```

Trong ví dụ, các dòng là event schema **giả**, không log thật. Không tự coi một `Stop-Job`/`kill -TERM` thành công là bằng chứng đã dừng/cleanup đầy đủ; thao tác có thể chỉ gửi yêu cầu.

## 67. Điểm commit quyết định xử lý hủy sau publish

Giả sử job ghi report mới:

```text
Create staging file
  → write
  → validate
  → commit/publish
  → delete staging directory
```

Nếu bị hủy **trước commit**, thường bỏ staging và không công bố output. Nếu bị hủy **sau commit**, report có thể đã hợp lệ; cleanup không nên xóa final output chỉ vì job vẫn nhận một signal muộn.

Một retry có thể chạy lại cùng run ID. Cần test **idempotency**: không publish hai lần, không ghi đè ngoài chính sách, không nhầm file từ attempt trước với attempt hiện tại.

Không dùng `mv`/`Move-Item` lên persistent production data trong bài tập. Dùng fixtures trong sandbox khi test atomic publish và kiểm tra semantics của cùng filesystem.

## 68. Cleanup có thể cần timeout riêng và retry hạn chế

Ví dụ một network mount tạm thời không phản hồi khi script `unlink`. Nếu cleanup chờ vô hạn, job giữ resources và không trả status cho scheduler.

Thiết kế tốt:

- Timeout của **cleanup** độc lập main operation.
- Số lần retry hữu hạn với backoff phù hợp.
- Log loại lỗi và ownership scope, không ghi dữ liệu nhạy cảm.
- Không lặp xóa một đường dẫn chưa kiểm tra.
- Sau khi cleanup timeout, chuyển residual resource record cho reaper được ủy quyền.
- Không giả `finally` của runtime bất kỳ có thể chạy tiếp sau khi chính process đã bị kill.

Test các nhánh cleanup success, permission denied, transient failure và cleanup deadline reached. Không dùng một shared temp directory làm nơi để test chmod/ACL phá hoại.

## 69. Deterministic timeout test cần có khoảng cách thời gian đủ lớn

Một test dùng:

```text
child duration = 100 ms
timeout = 99 ms
assert timeout happened
```

dễ flaky vì scheduler, cold start, VM performance và CI load. Tốt hơn nên có **khoảng cách đáng kể** giữa thời gian operation giả và timeout, ví dụ stub chờ nhiều lần lâu hơn giới hạn theo môi trường.

Dù vậy không có thời lượng nào bảo đảm tuyệt đối trên mọi runner. Kết hợp:

- Fake clock ở unit test, không dựa vào `sleep`.
- Chặn bằng barrier/latch để inject cancellation đúng điểm.
- Integration test một số cases với real process.
- Kiểm tra **trạng thái cuối và cleanup** thay vì thời gian đo chính xác tới mili-giây.
- Đặt overall timeout cho chính test suite để tránh treo CI.

## 70. Thử cleanup theo mốc thay vì dựa vào sleep ngẫu nhiên

Để kiểm tra “bị ngắt sau khi tạo file”, một test harness có thể dùng **handshake/barrier**:

```text
Child:
  create private workspace
  notify parent "READY: workspace created"
  wait at test-controlled barrier
  proceed only if released

Parent:
  wait for READY with bounded timeout
  request cancel of owned child
  wait/reap with grace and fallback
  check workspace remains/absent per contract
```

Cách này giúp inject lỗi đúng mốc hơn so với “đợi 0,3 giây rồi gửi signal” mà không biết child đang làm gì. **Truyền READY qua IPC/stdout có framing**, không parse raw log có thể bị giả bởi input không tin cậy.

Nếu test cần mô phỏng force-kill, dùng **process riêng** do harness tạo, không force-kill cả test runner process.

## 71. Fake clock và test clock không được chạm đồng hồ hệ thống

Unit test scheduler/deadline nên nhận clock từ dependency injection:

```text
clock.now() = 0 ms
worker.start()
clock.advance(500 ms)
assert worker still running
clock.advance(500 ms)
assert cancel_requested == true
```

Đây là pseudocode, không làm thay đổi NTP/system clock. Đổi đồng hồ hệ thống để ép timeout là nguy hiểm: ảnh hưởng certificates, logs, schedulers và các job khác.

Với code thực, có thể tách `Clock`/`TimeProvider` theo runtime, kiểm tra semantics của monotonic time và tránh trộn wall timestamps với elapsed durations.

## 72. Test cleanup dưới lỗi thứ cấp

Giả lập:

```text
main_task -> timeout
child_stop -> succeeds
close_stream -> succeeds
remove_temp_file -> throws PermissionDenied
release_lock -> succeeds
job_status -> timed_out + cleanup_warning
```

Test không nên cho exception của `remove_temp_file` khiến `release_lock` bị bỏ qua nếu các tài nguyên độc lập. Một cleanup manager có thể **thu thập nhiều lỗi dọn dẹp**, tiếp tục những bước còn an toàn và báo tổng hợp.

Nhưng không vì “best effort” mà xóa ngoài scope hoặc chạy privilege escalation. Khi quyền truy cập bị từ chối, ghi residual resource có ID/path đã lọc theo policy cho operator xử lý.

## 73. Mức độ test: unit, integration, system và recovery

| Lớp | Điều chứng minh tốt | Giới hạn |
|---|---|---|
| Unit với fake clock/process | Thứ tự stop/wait/cleanup, state transitions | Không chứng minh OS signals |
| Component với temp files | Quyền, handles, API cleanup | Chưa chứng minh CI host |
| Integration với child thử | Timeout, status, streams, direct PID | Có thể không bao trùm grandchildren |
| Container/system test | PID 1, signal forwarding, cgroup behavior | Phụ thuộc runtime/orchestrator |
| CI cancellation drill | Runner timeout/cancel behavior | Cần workflow test riêng, quyền phù hợp |
| Recovery/orphan test | Reaper/lease sau crash | Cần hạ tầng thử cách ly |

Không bắt đầu bằng cách kill production Pod hoặc ngắt service thật khi một unit test fake resource có thể chỉ ra lỗi logic. Khi cần kiểm chứng OS behavior, dùng môi trường **có quyền, cô lập và khôi phục được**.

## 74. Cấu trúc một test case có thể kiểm chứng

Một mẫu testcase:

```yaml
case: timeout_after_temp_created
environment: isolated_test_runner
resource_scope: unique_private_workspace
trigger: controlled_deadline
observable:
  - cancel_requested
  - owned_child_exited
  - no_partial_output_published
  - temp_workspace_removed_or_flagged_for_reaper
  - exit_reason_is_timeout
  - no_secret_in_logs
cleanup_policy:
  grace_period: bounded
  force_stop: only_owned_test_process
  orphan_recovery: allowed_test_namespace_only
```

Đây là **mẫu minh họa**, không phải cấu hình thực thi của một framework cụ thể. Cần định nghĩa cách đo mỗi điều kiện bằng APIs của runtime mà suite sử dụng.

## 75. Thực hành A — Python `try/finally` chạy khi có exception

Ví dụ không tạo file/tiến trình:

```python
events = []

try:
    events.append("task_started")
    raise ValueError("simulated failure")
except ValueError:
    events.append("main_failed")
finally:
    events.append("cleanup_requested")

assert events == [
    "task_started", "main_failed", "cleanup_requested"
]
print("PASS:", ",".join(events))
```

Câu hỏi: nếu process bị force-kill trong khối `try`, có bảo đảm `finally` chạy không? **Không**. Test này chỉ chứng minh control-flow handling của exception, không thay crash/recovery test.

## 76. Thực hành B — Python temp directory được dọn khi xảy ra lỗi

```python
from pathlib import Path
from tempfile import TemporaryDirectory

observed_root = None
try:
    with TemporaryDirectory(prefix="timeout-lab-") as root:
        observed_root = Path(root)
        (observed_root / "data.txt").write_text(
            "fake data\n", encoding="utf-8"
        )
        raise RuntimeError("injected error")
except RuntimeError:
    print("Expected failure caught")

assert observed_root is not None
assert not observed_root.exists()
print("PASS: temporary workspace no longer exists")
```

Bài tạo một directory riêng qua Python standard library; context manager dọn nó khi exception xảy ra trong điều kiện bình thường. Không có network, secret hay file trong project bị thay.

Nếu trên một môi trường file vẫn bị child giữ mở, cleanup có thể fail; test sản phẩm phải có policy xử lý lỗi đó thay vì chỉ assert một đường chạy đơn giản.

## 77. Thực hành C — Python timeout của direct child

```python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(3)"],
        timeout=0.2,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
    )
    raise AssertionError("Expected TimeoutExpired")
except subprocess.TimeoutExpired:
    print("PASS: timeout observed for owned test child")
```

`subprocess.run` xử lý việc kill và wait cho **direct child** theo API timeout; bài không làm điều gì với process khác. **Không** sử dụng kết quả này làm bằng chứng một tool sinh daemon grandchildren cũng được dọn.

Bài có thể kéo dài hơn ngưỡng 0,2 giây do scheduling/process startup; không assert elapsed chính xác.

## 78. Thực hành D — Python `Popen.communicate` cần cleanup tường minh

```python
import subprocess
import sys

p = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(3)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    p.communicate(timeout=0.2)
except subprocess.TimeoutExpired:
    p.kill()
    p.communicate()

assert p.poll() is not None
print("PASS: owned direct child reaped")
```

Bài chỉ kill **direct child** do chính `Popen` khởi tạo. Với `communicate`, nếu không `kill()/terminate()` và `communicate()` sau timeout, child có thể còn chạy.

Trong production cần graceful cancellation protocol nếu tool hỗ trợ. Trong bài lab, force-stop một Python `sleep` là phạm vi nhỏ, có thể kiểm soát.

## 79. Thực hành E — Bash ghi lại exit status sau lỗi chủ động

Trên Bash:

```bash
if false; then
  printf 'unexpected success\n'
else
  rc=$?
  printf 'expected failure: status=%s\n' "$rc"
fi
```

Kỳ vọng in status nonzero, thường là `1`. Không bật xtrace và không thay file. Bài quan sát mã lỗi của một builtin chứ không cố dừng script đang xử lý dữ liệu thật.

Câu hỏi: tại sao không nên viết `if ! false; then rc=$?` khi cần giữ status gốc? Vì toán tử `!` đã đảo trạng thái trước lúc chụp.

## 80. Thực hành F — Bash cleanup trong subshell khi chủ động `exit 7`

Chỉ chạy trên Bash có `mktemp`/`rmdir` tương thích:

```bash
(
  umask 077
  workdir="$(mktemp -d "${TMPDIR:-/tmp}/exit-lab.XXXXXXXX")" || exit 2
  trap 'rmdir -- "$workdir"' EXIT
  printf 'subshell will exit nonzero on purpose\n'
  exit 7
)
rc=$?
printf 'observed subshell exit=%s\n' "$rc"
```

Bài tạo một directory rỗng riêng rồi xóa **chính directory ấy** trong `EXIT` trap. Vì handler không tự `exit 0`, thông thường status của subshell vẫn thể hiện mã 7 nếu cleanup thành công.

Đừng bọc toàn ví dụ trong một parent script đang dùng `set -e` mà không xử lý nonzero có chủ đích; trường hợp đó cần đánh giá cách `errexit` tương tác với test. Không dùng `rm -rf` để “đảm bảo bài pass”.

## 81. Thực hành G — Bash gửi TERM chỉ cho child vừa tạo

```bash
sleep 3 &
pid=$!

if kill -TERM "$pid" 2>/dev/null; then
  printf 'TERM requested for owned test child\n'
fi

if wait "$pid"; then
  printf 'child completed normally\n'
else
  rc=$?
  printf 'child stopped/nonzero status=%s\n' "$rc"
fi
```

Chỉ dùng PID nhận trực tiếp từ `$!` ngay sau khi khởi chạy `sleep` của bài lab; không sử dụng PID nhập từ bên ngoài hoặc process name pattern.

Kết quả status có thể khác khi child đã kết thúc trước tín hiệu hoặc do semantics OS/shell. Điều cần kiểm tra là **đã yêu cầu TERM, đã chờ đúng child**, không phải luôn thấy con số 143.

## 82. Thực hành H — PowerShell `try/finally` sau lỗi

```powershell
$events = [System.Collections.Generic.List[string]]::new()
try {
    $events.Add('started')
    throw 'simulated failure'
}
catch {
    $events.Add('failed')
}
finally {
    $events.Add('cleanup')
}

if (($events -join ',') -ne 'started,failed,cleanup') {
    throw 'Unexpected control flow'
}
Write-Output 'PASS: finally executed'
```

Ví dụ không tạo file hoặc process. Nó mô phỏng **terminating error**; không chứng minh mọi non-terminating error của PowerShell cmdlet sẽ tự vào `catch`.

Nếu test xử lý `Remove-Item` có khả năng báo non-terminating error, phải kiểm tra `-ErrorAction Stop` và policy xử lý status phù hợp.

## 83. Thực hành I — PowerShell `Wait-Job -Timeout` và dọn job của lab

```powershell
$ownedJob = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 4
    'complete'
}

try {
    $done = Wait-Job -Job $ownedJob -Timeout 1
    if ($null -eq $done) {
        Write-Output 'wait expired; job might still be running'
        Stop-Job -Job $ownedJob -ErrorAction Stop
    }
}
finally {
    if ($ownedJob.State -in @('Running','NotStarted','Stopping')) {
        Stop-Job -Job $ownedJob -ErrorAction SilentlyContinue
    }
    Remove-Job -Job $ownedJob -Force -ErrorAction SilentlyContinue
}
```

Chỉ dùng `$ownedJob` do chính snippet tạo. Không dừng mọi PowerShell jobs trong session. Sau `Wait-Job -Timeout`, phải **yêu cầu stop** chứ không giả job đã kết thúc.

Trên một host không hỗ trợ background jobs, test cần được đánh dấu skipped với reason, không sửa hệ thống để ép hoạt động.

## 84. Thực hành J — Python giả lập state machine cancellation

```python
state = "RUNNING"
events = []

def request_cancel():
    global state
    if state == "RUNNING":
        state = "CANCEL_REQUESTED"
        events.append("cancel_requested")

def finish_cleanup():
    global state
    if state == "CANCEL_REQUESTED":
        events.append("cleanup_complete")
        state = "CANCELED"

request_cancel()
assert state == "CANCEL_REQUESTED"
finish_cleanup()
assert state == "CANCELED"
assert events == ["cancel_requested", "cleanup_complete"]
print("PASS: cancellation state transitions")
```

Bài không dùng OS signals. Nó tách **đã nhận yêu cầu dừng** khỏi **đã dọn xong**; trong code đồng thời thật, cần synchronization/atomic state transitions, không chỉ biến global đơn giản.

Nếu publish đã commit trước khi nhận cancel, logic state machine phải phản ánh commit point và tránh xóa output hợp lệ.

## 85. Thực hành K — xác định tài nguyên còn lại khi parent bị kill

Một bài tình huống trên giấy:

```text
T1 create private directory D
T2 open output.part inside D
T3 spawn child C writing output.part
T4 parent receives SIGKILL
T5 external observer checks D, C and output store
```

Trả lời:

1. Parent `EXIT` trap có chạy không? **Không**.
2. Child C có chắc tự dừng không? **Không**; phụ thuộc supervisor/process-group/runtime.
3. `D` có chắc tự biến mất không? **Không** nếu đó là persistent filesystem path.
4. Hậu kiểm thuộc trách nhiệm ai? **Supervisor/reaper được ủy quyền**.
5. Có nên xóa mọi `/tmp/D*` không? **Không**; phải kiểm chứng ownership/lease.
6. Có thể báo job “cleanup complete” chỉ vì parent biến mất không? **Không**.

Không thực thi `SIGKILL` với terminal, shell, container hoặc PID bất kỳ trong bài này.

## 86. Thực hành L — kiểm tra timeout và cleanup theo một contract

Cho bảng:

| Tình huống | Exit reason | Child state | Temp directory | Publish |
|---|---|---|---|---|
| Success | completed | exited | removed | validated result |
| Main error | application_error | exited | removed | no |
| Soft cancel | canceled | exited after grace | removed | no |
| Timeout | timed_out | force-stopped only if needed | removed or reaper-needed | no |
| Crash/KILL | unknown until observed | verify externally | verify externally | check commit point |
| Cleanup error | previous reason + cleanup_warning | verify externally | residual flagged | according to commit |

Nhiệm vụ: bổ sung cho mỗi hàng **ai quan sát** hậu điều kiện và **khoảng thời gian chờ** hợp lệ. Với hàng crash, chỉ một process/CI orchestrator bên ngoài mới có thể xác nhận những resources còn sót.

Không dùng log message “cleanup started” làm chứng cứ “cleanup completed”. Muốn PASS, phải kiểm tra trạng thái thật ở cấp filesystem/process hoặc thông qua API có guarantee tương ứng.

## 87. Tình huống 1 — lệnh đã timeout nhưng child vẫn ghi file

Một pipeline Python dùng `Popen.communicate(timeout=1)`. Khi ném `TimeoutExpired`, handler chỉ in “timeout” và trả về cho scheduler, nhưng không gọi `kill/terminate` hoặc `communicate/wait` để reap child.

**Hậu quả:** child vẫn có thể ghi `output.part`, giữ file handle và tạo output sau khi parent tuyên bố thất bại. Một lần retry tiếp theo có thể dùng lại tên file tạm và lẫn dữ liệu hai attempts.

**Hướng sửa:**

1. Chọn API có contract rõ, hoặc tự viết cancel/stop/wait trong `except TimeoutExpired`.
2. Chỉ dùng process object/handle của child vừa tạo.
3. Đợi child dừng trong giới hạn được phép và drain stdout/stderr đúng cách.
4. Dọn staging **sau** khi child không còn viết.
5. Dùng private workspace cho mỗi attempt và kiểm tra orphan bên ngoài khi stop thất bại.

Test PASS chỉ khi **child không còn hoạt động và không có kết quả dở dang được publish**, chứ không phải chỉ vì `TimeoutExpired` đã được bắt.

## 88. Tình huống 2 — PowerShell `Wait-Job -Timeout` trả về nhưng job chưa dừng

Một workflow PowerShell tạo background job, sau đó:

```powershell
# Mẫu phân tích:
# $done = Wait-Job -Job $job -Timeout 5
# Write-Output 'finished or timed out'
```

Nếu `$done` là `$null`, caller chỉ biết **không có completion trong thời gian chờ**. Nếu tiếp tục xóa temp file, job có thể vẫn đang đọc/ghi file ấy.

**Hướng sửa:** sau timeout, đặt trạng thái `cancel_requested`, gọi `Stop-Job` cho đúng job object, kiểm tra trạng thái/recovery, `Remove-Job` đúng scope và dọn files sau khi không còn job/child sử dụng. Nếu job spawn native descendants, phải kiểm soát chúng theo công cụ riêng.

Không dùng `Get-Job | Remove-Job -Force` để “dọn sạch” phiên làm việc, vì đó có thể là jobs của người khác.

## 89. Tình huống 3 — SIGTERM tới container nhưng worker không nhận

Docker image chạy một shell wrapper làm PID 1; worker là child. Khi orchestrator yêu cầu stop, signal đến wrapper, nhưng wrapper không forward cho worker. Hết grace period, runtime force-kill container; job không hoàn tất flush/cleanup theo kỳ vọng.

**Dấu hiệu:** container log chỉ cho thấy “stop requested”; không có event “worker exited”, staging vẫn tồn tại trên persistent mount, một attempt mới gặp stale lock.

**Hướng sửa:**

- Xác định chính xác PID 1 và cây processes trong test container.
- Ưu tiên exec-form entrypoint khi không cần shell.
- Khi cần wrapper, chuyển tiếp signal và reap child có kiểm soát, hoặc dùng init/supervisor phù hợp.
- Worker phải hỗ trợ graceful shutdown nếu cần.
- Test stop ở các mốc khác nhau và có orphan recovery cho force-kill.

Không sửa bằng cách tăng grace timeout vô hạn: có thể chỉ che lỗi signal forwarding.

## 90. Tình huống 4 — bị ngắt ngay sau atomic publish

Job đã validate và atomically publish một report rồi nhận `SIGTERM` trước khi xóa staging directory. Handler cleanup đang dùng một danh sách files quá rộng, vô tình xóa luôn report mới đã publish.

**Đây là lỗi phân định ownership và commit point**, không phải lỗi cách nhận tín hiệu.

Thiết kế đúng:

1. Tách tài nguyên tạm với **final output được quản lý riêng**.
2. Sau commit, loại final output khỏi registry tài nguyên tạm.
3. Cleanup chỉ xóa staging/temp do attempt sở hữu.
4. Hỗ trợ retry theo generation/attempt ID mà không publish trùng hoặc xóa output hợp lệ.
5. Test SIGTERM **trước và sau commit** để bảo đảm kết quả khác nhau đúng contract.

Không viết cleanup kiểu “xóa mọi file mà task chạm tới”; một phần tài nguyên đã chuyển sang owner khác sau commit.

## 91. Tình huống 5 — timeout test khi chạy CI thì ngẫu nhiên FAIL

Trên laptop, test chờ 500 ms trong child và đặt timeout 480 ms nên thường kết thúc kiểu timeout. Trên runner nhanh/chậm hoặc chịu tải, result lúc success, lúc timeout.

**Nguyên nhân:** test cố xác định một thứ tự sự kiện gần sát ngưỡng thời gian, không có synchronization. Đây là **flaky test**, không nhất thiết là bug của timeout runtime.

**Hướng sửa:**

- Với unit test, dùng fake clock và fake scheduler.
- Với integration test, đặt timeout cách xa thời lượng child giả, không quá sát ranh giới.
- Khi cần inject đúng mốc, dùng barrier/handshake thay vì sleep đoán thời điểm.
- Đo kết quả cuối cùng và child cleanup, không yêu cầu millisecond count chính xác.
- Đặt timeout ngoài cho toàn suite để không treo CI khi cơ chế stop hỏng.
- Chạy lặp lại để phát hiện race và ghi runtime/OS/tool versions.

Một test đáng tin cậy phải chứng minh **hợp đồng vận hành** thay vì chỉ may mắn tái hiện được deadline.

## 92. Ma trận chẩn đoán lỗi ngắt, timeout và cleanup

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Nhấn `Ctrl+C` nhưng cleanup không in | Trap không được đăng ký hoặc signal đến process group khác | Kiểm tra trap và foreground group |
| TERM trực tiếp parent không dừng child | Parent không forward/cancel child | Quản lý owned child handles/PIDs |
| `trap EXIT` không chạy sau KILL | `SIGKILL` không bắt được | External orphan recovery |
| SIGINT trap chạy muộn | Shell đang chờ foreground child | Test đúng signal path, child behavior |
| Trap báo cleanup nhưng file còn | Handler thất bại hoặc child còn mở file | Kiểm tra files/handles từ observer |
| Shell trả 0 sau command fail | Logging/cleanup ghi đè status | Chụp mã lỗi chính ngay |
| `if ! command` cho mã 0 trong nhánh lỗi | `!` đảo status | Dùng `if command; then ... else rc=$?` |
| `PIPESTATUS` chỉ còn trạng thái lệnh debug | Giá trị bị lệnh mới thay | Chụp ngay sau pipeline |
| `set -e` không exit | Errexit có ngoại lệ ngữ cảnh | Test từng call/branch |
| `pipefail` không được chấp nhận | Shell không hỗ trợ option | Chọn đúng Bash/runtime |
| GNU `timeout` báo 124 | Child đã hết hạn theo chế độ mặc định | Kiểm tra timeout reason/options |
| `timeout` command không có | BSD/macOS/BusyBox khác GNU | Dependency/feature gate |
| `timeout --preserve-status` trả code lạ | Mode thay status | Kiểm tra tool version/contract |
| Chờ `wait PID` mãi | Wait không có built-in deadline | Dùng supervisor/time limiter |
| `kill -TERM PID` báo thành công, child vẫn chạy | Signal request không là xác nhận exit | Chờ/reap với deadline |
| `kill -0` PASS nhưng identity không đúng | Zombie/PID reuse hoặc cùng PID khác namespace | Process handle/ownership |
| `sleep` bị ngắt nhưng grandchild còn | Child tạo descendants khác group | Supervisor/process-tree strategy |
| `kill -- -PGID` ảnh hưởng terminal | Chọn sai process group | Không kill group khi chưa xác minh |
| Bash xóa temp file khi child vẫn dùng | Cleanup trước stop/wait | Đổi dependency order |
| File bị unlink nhưng ổ vẫn đầy | POSIX handle còn mở | Đóng child/handle |
| Windows `Remove-Item` fail | Handle còn mở/ACL/file sharing | Dispose, stop child đúng |
| Workspace không rỗng khi `rmdir` | Files khác, child còn ghi | Kiểm tra ownership, không xóa mù |
| `rm -rf` xóa cả dữ liệu ngoài job | Dùng temp root hoặc path tính sai | Chỉ xóa owned workspace |
| Lock từ job trước ngăn retry | Crash orphan không có reaper | Lease/owner/stale recovery |
| PID trong lock khớp process khác | PID reuse/namespace | Không suy owner từ PID đơn |
| Job tạo nhiều child nhưng chỉ wait một | Thiếu registry child processes | Theo dõi từng handle/PID |
| PowerShell `Wait-Job -Timeout` trả null | Timeout chỉ dừng đợi | Stop-Job cho owned job |
| `Stop-Job` xong vẫn có executable | Native descendant không thuộc quản lý job | Track direct native processes |
| `Remove-Job` dọn nhầm job khác | Dùng Get-Job toàn session | Chỉ object do test tạo |
| `Wait-Process -Timeout` hết hạn, PID vẫn chạy | Cmdlet không tự terminate | Stop protocol riêng |
| `WaitForExit(ms)` false nhưng process vẫn chạy | Method chỉ giới hạn chờ | Request stop/kill đúng owner |
| `CloseMainWindow()` không làm gì | Process headless/không có window | Chọn stop protocol của tool |
| PowerShell `finally` không chạy khi force-stop | Process bị terminate | External recovery |
| Non-terminating error không vào `catch` | PowerShell error model | `-ErrorAction Stop` khi phù hợp |
| `$LASTEXITCODE` trông như cũ | Không có native call mới | Chụp ngay sau native invocation |
| Python `Popen.communicate(timeout)` còn child | Caller chưa kill/wait | Explicit kill/communicate |
| Python `subprocess.run(timeout)` vẫn có grandchild | API chỉ quản lý direct child | Tree supervisor nếu cần |
| Python `asyncio.wait_for` timeout nhưng tool vẫn chạy | Canceled await không đồng nghĩa canceled process | Stop/reap process riêng |
| Node timer fired nhưng process không đóng | `kill` semantics/child not exited | Quan sát `close`/error |
| Node `exec` fail vì buffer chứ không phải timeout | `maxBuffer` exceeded | Tách lỗi output-size/time |
| Java `Process.waitFor(timeout)` false | Timeout chỉ dừng chờ | Stop/await direct process |
| Go `CommandContext` kill nhưng child tree còn | Default direct process control | Kiểm soát descendants rõ |
| CI canceled nhưng staging ở volume còn | Force-stop/cleanup không chạy | Orphan reaper/retention |
| CI ghi “success” sau timeout | Exit reason bị nuốt hoặc step bị bỏ qua | Propagate timeout status |
| Container nhận stop nhưng worker không | Shell PID1 không forward signals | Exec form/wrapper supervisor |
| K8s Pod bị KILL trước cleanup | Grace period hết/preStop chiếm thời gian | Điều chỉnh shutdown budget |
| Service còn child sau restart | Unit/kill-mode/PID tracking không phù hợp | Test service supervisor |
| Cron jobs chồng lên nhau | Interval ngắn hơn job duration | Lease/overlap control |
| Report được publish dù job timeout | Không kiểm tra state/commit | Validate trước publish |
| Report hợp lệ bị cleanup xóa | Final output bị xem là temp | Tách ownership qua commit |
| Test timeout lúc PASS lúc FAIL | Timing sát ngưỡng, load scheduler | Fake clock/barrier |
| Assert cleanup PASS chỉ từ log | Log không chứng minh filesystem state | Observer kiểm tra thực |
| Test suite treo mãi sau timeout | Không có suite-level deadline/teardown | Outer timeout + owned cleanup |
| Child block do pipe đầy | Parent wait mà không drain | Communicate/concurrent read |
| Child không nhận EOF | Parent chưa đóng stdin | Đóng input đúng protocol |
| Cleanup bị permission denied | ACL/identity khác | Report residual, không nâng quyền bừa |
| Cleanup lỗi che mất lỗi chính | Finally/trap ném error sau main | Preserve primary cause |
| Retry ghi đè artifact cũ | Thiếu attempt/version/idempotency | Commit policy và generation ID |
| Output log lộ secret trong test | Trace/debug thật được bật | Dummy inputs, allowlist logs |
| Cleanup sau reboot không chạy | Process-level finally không có cơ hội | Recovery task ngoài process |

**Cách chẩn đoán nhanh:** nhận biết lỗi thuộc **ngắt signal**, **timeout chờ**, **stop process**, **reap child**, **cleanup filesystem** hay **publish/retry**; ghi chính xác OS/runtime và nguồn phát tín hiệu. Chỉ khi xác định tầng lỗi mới thêm trace phù hợp với quyền và dữ liệu của bài test.

## 93. Checklist 50 điểm cho test ngắt, timeout và cleanup

1. **Viết hợp đồng về trạng thái cuối**: success, failure, canceled, timed_out, killed, cleanup_failed.
2. **Phân biệt yêu cầu dừng với child đã thoát**.
3. **Xác định interpreter thực**: POSIX sh, Bash, PowerShell, CMD hay runtime khác.
4. **Xác định phiên bản tool timeout/signal** trước khi dựa vào một option.
5. **Ghi rõ operation deadline và thời điểm bắt đầu đo**.
6. **Ghi rõ grace period** dành cho dừng mềm.
7. **Xác định outer deadline** cho cả job/test suite.
8. **Không dựa vào wall clock có thể nhảy** để đo elapsed time.
9. **Không assert duration chính xác từng mili-giây** trên CI runner.
10. **Dùng fake clock/unit test** cho logic deadline và state machine.
11. **Dùng barrier/handshake** nếu cần inject lỗi ở đúng mốc.
12. **Chạy integration test trong vùng cách ly** với dữ liệu giả.
13. **Không gửi tín hiệu tới PID do người ngoài nhập** trong lab.
14. **Không dùng `killall`/`pkill -f` pattern rộng để dọn child**.
15. **Theo dõi process handle/PID ngay từ khi tạo**, không chỉ tìm theo tên.
16. **Kiểm tra SIGINT/TERM/KILL là những nhánh khác nhau**.
17. **Đừng kỳ vọng trap/finally chạy sau SIGKILL/crash**.
18. **Đăng ký cleanup ngay khi tạo xong workspace**.
19. **Tạo workspace tạm độc quyền cho mỗi run/attempt**.
20. **Không xóa `TMPDIR` hoặc shared temp root**.
21. **Bash giữ exit status gốc** trước khi cleanup/logging.
22. **Không dùng `if ! command; then rc=$?` để giữ mã gốc**.
23. **Kiểm tra `set -e` và `pipefail` theo ngữ cảnh đúng**.
24. **Chụp Bash `PIPESTATUS` ngay nếu cần từng stage**.
25. **Hiểu GNU `timeout` là dependency có version/exit codes**.
26. **Không giả `timeout` quản lý mọi descendants trong mọi topology**.
27. **Sau `kill`, phải wait/reap child khi phù hợp**.
28. **Không coi `kill -0` là proof of process ownership**.
29. **Dọn child/streams/locks trước khi xóa input/output files** nếu protocol cần.
30. **Với PowerShell, phân biệt `Stop-Job` và `Stop-Process`**.
31. **Không coi `Wait-Job -Timeout` là kill job**.
32. **Không coi `Wait-Process -Timeout` là stop process**.
33. **Không coi `Process.WaitForExit(ms)` là có force-stop**.
34. **Trong PowerShell `finally`, đóng/Dispose handles rõ ràng**.
35. **Kiểm tra native `$LASTEXITCODE` và cmdlet error model riêng**.
36. **Với Python, phân biệt `run(timeout)` và `Popen.communicate(timeout)`**.
37. **Bảo đảm Popen child được terminate/kill và reap khi timeout**.
38. **Không nghĩ `asyncio.wait_for` tự dừng native subprocess**.
39. **Với Node/Go/Java, kiểm tra stop semantics của phiên bản API**.
40. **Đọc/drain stdout/stderr và đóng stdin theo protocol**, tránh deadlock.
41. **Kiểm thử CI runner cancellation và container PID1 behavior** ở môi trường riêng.
42. **Kiểm thử Kubernetes/systemd/Task Scheduler theo host policy thực**.
43. **Không publish partial output sau timeout hoặc validation failure**.
44. **Sau commit, không coi final output là temp cần dọn**.
45. **Thiết kế retry idempotent và attempt/generation IDs**.
46. **Xác minh file/lock/process hậu kiểm từ observer độc lập** khi cần.
47. **Nếu cleanup lỗi, báo residual resource cho reaper** được ủy quyền.
48. **Không xóa orphan bằng glob/PID mù**.
49. **Không bật full trace với credentials thật khi thử timeout**; dùng dummy data.
50. **Chỉ đánh dấu test PASS khi cả lý do kết thúc và hậu điều kiện phù hợp** hợp đồng.

### Mẫu báo cáo một case đã đo

```text
case_id=term_during_child_run
shell_or_runtime=<known-version>
trigger=<owned-process-cancel>
main_state=<canceled-or-timed_out>
main_exit=<integer-or-platform-reason>
owned_child_state=<exited-confirmed>
workspace_state=<removed-or-reaper-needed>
published_artifact=<none-or-validated>
cleanup_state=<ok-or-failed>
elapsed_ms=<measured>
sensitive_values_logged=false
```

Mẫu chỉ là **schema gợi ý**, không phải bằng chứng một test đã chạy. Không log raw command line/secret để điền các trường; dùng ID, mã trạng thái và số đo đã được phân loại.

## 94. Câu hỏi tự kiểm tra và gợi ý đáp án

1. Vì sao test đường chạy thành công không đủ cho một script automation?
2. Sự khác nhau giữa job `failed`, `canceled` và `timed_out` là gì?
3. Hủy “mềm” khác force-kill về cleanup thế nào?
4. `SIGINT` thường xuất hiện trong terminal tương tác bằng cách nào?
5. `Ctrl+C` thường tác động một PID hay foreground process group?
6. `SIGTERM` có thể được script xử lý không?
7. Vì sao `SIGKILL` không chạy `trap EXIT`?
8. `SIGSTOP` có thể được bắt hoặc bỏ qua không?
9. Vì sao container PID 1 cần được kiểm thử riêng?
10. Khi nào outer CI deadline có thể làm cleanup chưa kịp xong?
11. Connect timeout và overall operation timeout khác nhau thế nào?
12. Một `Wait-Process` timeout có tự dừng process không?
13. Duration nên đo theo wall clock hay monotonic clock khi có lựa chọn?
14. Vì sao test chờ 99 ms với timeout 100 ms dễ flaky?
15. Grace period là khoảng thời gian dành cho giai đoạn nào?
16. Vì sao “đã gửi tín hiệu TERM” chưa bằng “child đã thoát”?
17. Những tài nguyên nào cần gắn owner trước khi cleanup?
18. Có nên xóa mọi file trong `TMPDIR` khi bị hủy không?
19. Vì sao tạo private workspace mới cho mỗi attempt?
20. Tại sao cần phân biệt tệp staging và output đã commit?
21. Bash `trap EXIT` thường dùng để làm gì?
22. Nên đăng ký cleanup trước hay ngay sau khi tạo workspace thành công?
23. Vì sao handler cleanup phải lưu `$?` ngay khi vào?
24. Điều gì sai ở `if ! command; then rc=$?` khi muốn mã gốc?
25. `set -e` có bảo đảm mọi nonzero command dừng script không?
26. `pipefail` và `PIPESTATUS` phục vụ hai việc gì?
27. GNU `timeout` thường dùng mã nào cho trường hợp hết thời hạn bình thường?
28. Có thể mặc định mọi Unix đều cài GNU `timeout` không?
29. `timeout --kill-after` phục vụ giai đoạn nào?
30. Một wrapper timeout có luôn dừng daemon grandchild đã tách session không?
31. Bash `$!` thường giúp lấy thông tin gì sau `command &`?
32. Vì sao `kill -0 PID` chưa chứng minh process là child của job hiện tại?
33. `wait PID` có tự gửi TERM nếu child chưa kết thúc không?
34. Nếu child vẫn ghi file, vì sao không nên xóa staging trước khi stop/wait?
35. PowerShell `Wait-Job -Timeout` khác `Stop-Job` thế nào?
36. `Stop-Job` và `Stop-Process` có cùng loại đối tượng đích không?
37. `Process.WaitForExit(1000)` trả false có nghĩa process đã bị kill chưa?
38. PowerShell `try/finally` có chạy khi Task Scheduler force-stop không?
39. `$LASTEXITCODE` khác `$?` trong PowerShell thế nào?
40. Python `subprocess.run(timeout)` làm gì với direct child khi timeout?
41. Python `Popen.communicate(timeout)` có tự kill child không?
42. Vì sao cần `communicate()`/reap sau `Popen.kill()`?
43. `asyncio.wait_for` có tự stop một native process không?
44. Node `exec` có thể thất bại vì giới hạn output nào ngoài timeout?
45. Go `exec.CommandContext` mặc định quản lý direct child ra sao?
46. Vì sao unit test timeout nên dùng fake clock/barrier khi có thể?
47. Khi SIGTERM đến sau commit point, cleanup có được xóa final output không?
48. Làm sao kiểm thử cleanup khi chính cleanup bị permission denied?
49. Vì sao log “cleanup requested” chưa đủ chứng minh hậu điều kiện?
50. Mô tả quy trình đầy đủ để test một job timeout mà không tác động tiến trình khác.

**Gợi ý đáp án theo nhóm:**

- **1–5:** Job có thể để orphan khi ngắt; fail do ứng dụng, cancel do yêu cầu, timeout do deadline; graceful cho phép dọn, force kill thường không; Ctrl+C thường gây SIGINT tới foreground process group theo terminal behavior.
- **6–10:** TERM có thể bắt; KILL/STOP không thể trap; PID 1/wrapper ảnh hưởng signal forwarding; outer deadline có thể dừng cả cleanup.
- **11–15:** Connect timeout chỉ giới hạn kết nối; wait timeout không kill process; monotonic thích hợp đo duration; threshold sát nhau gây race; grace period dành cho dừng mềm trước force-stop.
- **16–20:** Signal request chưa xác nhận exit; owner phải gắn file/dir/process/lock/stream; temp root thường dùng chung; attempt riêng tránh collision; commit point chuyển ownership từ staging sang output.
- **21–25:** EXIT trap dọn khi shell thoát trong trường hợp có thể xử lý; đăng ký ngay sau create; chụp `$?` trước log/cleanup; `!` làm đảo status; `errexit` có ngoại lệ ngữ cảnh.
- **26–30:** `pipefail` đổi pipeline status, `PIPESTATUS` cho từng stage Bash; GNU timeout thông thường báo 124; không có GNU timeout ở mọi OS; kill-after cho escalation; detached descendants có thể còn sống.
- **31–35:** `$!` thường là PID/job vừa chạy nền; kill -0 không xác thực ownership; wait chỉ chờ; stop/wait child trước dọn shared files; Wait-Job -Timeout chỉ giới hạn chờ còn Stop-Job yêu cầu dừng.
- **36–40:** Stop-Job nhắm job, Stop-Process nhắm process; WaitForExit false nghĩa chưa exit trong hạn; force-stop có thể bỏ qua finally; `$LASTEXITCODE` numeric native, `$?` Boolean PS; Python run(timeout) kill/wait direct child.
- **41–45:** Popen.communicate timeout không tự kill; cần reap và drain; asyncio cancellation không tự đảm bảo dừng process; Node exec có `maxBuffer`; Go CommandContext mặc định có cơ chế dừng direct child khi context cancel.
- **46–50:** Fake clock/barrier giảm test flake; không xóa final đã commit; cleanup permission failure cần ghi residual và tiếp tục việc an toàn; logs không thay filesystem/process observer; test chỉ với owned child/temp, controlled trigger, deadline/grace, kiểm tra exit/output/process/cleanup/retention.

## 95. Kết luận

**Kiểm thử ngắt, hết thời hạn và dọn dẹp phải kiểm tra nhiều hơn việc một lệnh đã trả về.** Một timeout từ API chờ có thể không dừng process; một signal đã gửi không chứng minh child thoát; một `finally` hoặc `trap EXIT` đã đăng ký không chứng minh handler sẽ chạy sau force-kill. Và một log “cleanup complete” không đủ nếu file, lock hoặc child vẫn còn.

Với **Bash**, hãy kiểm tra `SIGINT`, `SIGTERM`, `SIGKILL` khác nhau; dùng `trap` với ownership rõ, chụp status đúng thời điểm, chờ children và dọn đúng workspace. Với **PowerShell**, phân biệt `Wait-Job`, `Stop-Job`, `Wait-Process`, `Stop-Process`, `try/finally` và handle `Dispose`; không coi timeout chờ là cancel. Với **Python, Node.js, Go, Java và .NET**, đọc semantics timeout/stop của đúng runtime và kiểm tra direct child lẫn descendants khi ứng dụng có spawn tree.

Một bộ test đáng tin cậy dùng **dummy data**, fake clock hoặc barriers khi có thể, và process integration tests trong sandbox chỉ tác động lên tài nguyên do test tạo. Kết quả được xác nhận qua **exit reason, tài nguyên còn lại, trạng thái output tại commit point và khả năng retry an toàn**, thay vì chỉ đo thời lượng hay xem một dòng log.

Nhờ kết hợp kiến thức của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** về shell, đường dẫn, quoting, biến môi trường, streams, pipeline, mã thoát và tiến trình, người học có thể xây automation **dừng đúng phạm vi, không bỏ lại công việc ngầm, không xóa nhầm tài nguyên và có phương án phục hồi sau sự cố** trên nhiều nền tảng.
