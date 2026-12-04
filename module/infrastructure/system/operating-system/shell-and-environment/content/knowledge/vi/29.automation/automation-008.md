# Khóa công việc và ngăn chạy chồng

Một tác vụ tổng hợp báo cáo được đặt chạy mỗi năm phút. Lượt thứ nhất mất tám phút vì API chậm; tới phút thứ năm, scheduler mở lượt thứ hai. Cả hai cùng đọc một lô đơn hàng, ghi file CSV, gửi thông báo và cập nhật database. Tên tiến trình khác nhau, mã lệnh có vẻ đúng, nhưng kết quả có thể là báo cáo bị ghi đè, đơn hàng được xử lý hai lần hoặc một transaction thấy trạng thái chưa nhất quán.

**Lập lịch** quyết định khi nào phát sinh yêu cầu chạy; **khóa công việc** quyết định liệu các lượt có được đi vào vùng xử lý cạnh tranh cùng lúc hay không. Tăng chu kỳ chạy hoặc thêm `sleep` không tự giải quyết sự cố vì công việc có thể treo, máy bị pause, retry đến muộn hay nhiều host cùng khởi tạo job.

Bài thuộc chương **Tự động hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Kiến thức shell, đường dẫn, quoting, biến môi trường, pipeline, exit code và quản lý tiến trình sẽ được áp dụng để hiểu `flock`, Python `fcntl`, atomic `mkdir`, Windows named mutex, cron, Task Scheduler, systemd, Kubernetes CronJob và các phương án khóa phân tán. Mục tiêu là chọn đúng **phạm vi khóa, chính sách khi bận, vòng đời sở hữu và phương án phục hồi** mà không làm mất dữ liệu.

> **Giới hạn an toàn:** ví dụ chỉ tạo tài nguyên trong thư mục thử nghiệm do người học tự sở hữu hoặc giữ một mutex demo trong thời gian ngắn. Không thay cron/Task Scheduler của hệ thống thật, không dừng process chưa xác minh, không xóa lock file đang được tiến trình khác sử dụng và không kết nối Redis/database production để thực hành.

## 1. Thế nào là chạy chồng?

**Overlap** là trạng thái có từ hai lượt xử lý trở lên, thuộc **cùng phạm vi công việc cần loại trừ đồng thời**, đang hoạt động cùng lúc.

```mermaid
gantt
    title Lịch 5 phút, job kéo dài 8 phút
    dateFormat HH:mm
    axisFormat %H:%M
    section Lượt chạy
    Run A :a, 08:00, 8m
    Run B :b, 08:05, 8m
    Run C :c, 08:10, 8m
```

Tại 08:05, B bắt đầu trong khi A còn xử lý. Điều này có thể hoàn toàn hợp lệ nếu hai lượt độc lập; nó nguy hiểm khi chúng cùng thao tác một resource không hỗ trợ cạnh tranh.

### 1.1. Chọn phạm vi theo tài nguyên hoặc nghiệp vụ

| Tác vụ | Khóa nên xét | Vì sao |
| --- | --- | --- |
| Xoay log cho một file chung | Theo file/log stream | Hai writer/rotator có thể tranh cùng tên file. |
| Đồng bộ một khách hàng | Theo `tenant_id` | Tenant khác vẫn có thể đồng bộ song song nếu độc lập. |
| Gửi hóa đơn theo đơn hàng | Theo `order_id` và trạng thái nghiệp vụ | Phải tránh hai lượt gửi cùng invoice. |
| Migration schema | Theo database/schema | Tránh hai migration thay cấu trúc cùng lúc. |
| Dọn dữ liệu của một shard | Theo `shard_id` | Tránh khóa toàn hệ không cần thiết. |
| Xuất một báo cáo định kỳ | Theo loại báo cáo và kỳ báo cáo | Tránh ghi trùng artifact cho cùng kỳ. |

Một khóa quá rộng gây tắc nghẽn; một khóa quá hẹp không bảo vệ tài nguyên chung. Không đặt tên khóa theo PID hoặc một UUID mới ở mỗi lượt chạy: nếu mỗi lượt chọn **khóa khác nhau**, chúng chẳng tranh nhau.

### 1.2. Phạm vi của cơ chế phải bao phủ các launcher

Cùng một script có thể được gọi bởi cron, terminal, systemd, CI, API hoặc các container. Một cơ chế local chỉ ngăn overlap **giữa những process dùng chung chính cơ chế đó**.

```text
Một process            → thread/task synchronization
Nhiều process một host → OS file lock / named mutex / supervisor
Nhiều hosts            → database / distributed coordination
Cùng resource nghiệp vụ → thêm transaction, idempotency hoặc fencing
```

**Tên đường dẫn giống nhau trên hai máy không chứng minh chúng đang khóa chung một đối tượng.**

## 2. Khóa khác marker file, PID file và trạng thái “running”

Một số khái niệm trông giống nhau nhưng không thể thay thế:

| Thuật ngữ | Ý nghĩa | Tự bảo đảm chỉ một owner? |
| --- | --- | --- |
| **Lock primitive** | Thao tác giành/nhả quyền loại trừ theo giao thức cụ thể. | Có, trong giới hạn của primitive và backend. |
| **Lock file** | Một pathname được nhiều process mở để khóa. | Không, nếu các process chỉ kiểm tra file tồn tại. |
| **PID file** | File lưu PID để quan sát/điều phối. | Không. |
| **Marker file** | Dấu hiệu đã bắt đầu, đang chạy hoặc đã xong. | Không, trừ khi có atomic acquire/recovery thiết kế đúng. |
| **Advisory lock** | Những process hợp tác tự tuân theo khóa. | Chỉ cho code path cùng hợp tác. |
| **Lease** | Quyền sở hữu có thời hạn, có thể renew. | Có điều kiện; owner cũ có thể vẫn hoạt động sau khi hết hạn. |
| **Idempotency key** | Nhận diện cùng một hành động nghiệp vụ để tránh side effect lặp. | Không tự ngăn hai worker đang chạy. |

### 2.1. Bẫy `if not exists` rồi `touch`

```bash
# KHONG DUNG DE KHOA
if [ ! -e "$lock_file" ]; then
  touch "$lock_file"
  run_job
fi
```

Hai process có thể đều thấy `! -e` là đúng trước khi bên nào gọi `touch`. Đây là **time-of-check to time-of-use (TOCTOU)**.

```mermaid
sequenceDiagram
    participant A as Process A
    participant B as Process B
    participant FS as Filesystem
    A->>FS: lock file có chưa?
    FS-->>A: Chưa
    B->>FS: lock file có chưa?
    FS-->>B: Chưa
    A->>FS: touch
    B->>FS: touch
    Note over A,B: Cả hai đều chạy
```

Đợi 100 ms rồi kiểm tra lại chỉ làm thay xác suất race, không biến hai thao tác thành một thao tác nguyên tử.

### 2.2. Không dùng PID file để suy owner còn sống

Một PID có thể **được tái sử dụng**. `kill -0 "$pid"` trên POSIX không chứng minh PID ấy còn thuộc job cũ: nó có thể là process khác; lỗi của `kill -0` còn có thể do quyền.

**Không tự `kill` một PID lấy từ lock file cũ để “giải khóa”.** Muốn tác động process, phải xác minh ownership bằng handle/lifecycle do chính supervisor quản lý.

## 3. Bốn chính sách khi lock đang bận

| Chính sách | Khi gặp lock đang giữ | Phù hợp khi |
| --- | --- | --- |
| **Skip / try-lock** | Bỏ lượt mới, ghi trạng thái busy. | Polling hoặc cập nhật ảnh chụp mới nhất, có thể bỏ một trigger. |
| **Wait / serialize** | Chờ quyền rồi chạy. | Mọi lượt cần chạy, backlog có giới hạn. |
| **Queue / coalesce** | Lưu yêu cầu vào queue hoặc gộp các trigger giống nhau. | Cần độ bền, retry, điều tiết tải. |
| **Replace** | Yêu cầu hủy lượt trước rồi mới chạy lượt mới. | Có cơ chế hủy và rollback an toàn. |

**Lock chỉ là công cụ**, chính sách xử lý trigger đến sau vẫn phải do nghiệp vụ lựa chọn.

### 3.1. Skip có cần báo lỗi?

Có thể định nghĩa mã:

```text
0   Job completed
75  Busy; deliberately skipped (project-specific)
1   Job failed
```

`75` chỉ là **quy ước minh họa**, không phải chuẩn của mọi scheduler. Nếu CI coi mọi nonzero là fail, hãy cấu hình phân loại. Nếu bộ giám sát chỉ xem `0`, đừng trả thành công giả khi toàn bộ trigger bị bỏ suốt một ngày.

### 3.2. Wait không phù hợp mọi lịch

Một job chạy năm phút nhưng lịch kích hoạt mỗi phút có thể tạo **nhiều process đang chờ**, dù chúng không chạy chồng trong vùng khóa. Phải có giới hạn timeout, số waiters, backlog và dead-letter/retry policy.

### 3.3. Replace có thể phá dữ liệu

Dừng lượt cũ giữa lúc ghi file, gửi API hoặc trong transaction có thể để lại trạng thái dở dang. Cần cooperative cancellation, checkpoint, quyền sở hữu đúng scope và idempotency; không mặc định dùng force kill.

## 4. Những bất biến thiết kế cần viết thành hợp đồng

1. **Exclusivity:** tại thời điểm hợp lệ, tối đa một owner có quyền đi vào vùng xử lý theo resource key.
2. **Ownership:** chỉ owner thực mới được renew/release khóa.
3. **Progress:** sau crash, hệ thống có đường phục hồi để job khác tiếp tục.
4. **Scope:** mọi launcher cần loại trừ cùng dùng **cùng key và cùng authority**.
5. **Timeout:** không chờ vô hạn nếu scheduler/CI có deadline.
6. **Crash safety:** không giả định `finally`, `trap EXIT` luôn chạy.
7. **No stale effects:** owner cũ không được tiếp tục side effect khi quyền đã chuyển, nếu invariant yêu cầu.
8. **Observability:** phân biệt started, acquired, busy, waiting, failed, released.
9. **Idempotency:** retry sau khi worker crash không tạo side effects trùng nếu nghiệp vụ không cho phép.
10. **Least privilege:** đối tượng khóa không bị thay/giành trái phép.

Một loại primitive thường chỉ giải quyết **một phần** trong danh sách; ví dụ `flock` host-local không tự bảo vệ database trên ba hosts.

## 5. Bảng chọn cơ chế khóa

| Giải pháp | Phạm vi thông dụng | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- |
| `flock` file descriptor | Process dùng chung object khóa trên OS/filesystem phù hợp. | Kernel quản lý release; có try/wait. | Advisory, FD lifetime, pathname/inode, FS backend. |
| Atomic `mkdir` | Các process dùng chung path có create nguyên tử. | Tối giản, thường không cần tiện ích lock riêng. | Stale directory sau crash; phân loại lỗi/recovery khó. |
| Exclusive file creation | Backend hỗ trợ atomic create-if-absent. | Tạo marker độc quyền. | Không tự dọn crash; owner validation phức tạp. |
| Named mutex Windows | Process trên cùng Windows namespace/host theo DACL. | Kernel đồng bộ, báo abandoned. | Không dùng cho nhiều hosts; sở hữu theo thread. |
| Task Scheduler option | Một task do cùng Windows scheduler quản lý. | Chặn instance song song từ chính task đó. | Launcher khác vẫn có thể chạy script. |
| systemd unit/timer | Một unit trong một systemd manager. | Quản lý trạng thái/lifecycle và cgroup. | Không tự khóa tài nguyên dùng chung khác unit/host. |
| Kubernetes CronJob policy | Các Jobs thuộc cùng CronJob. | Tích hợp controller. | Không phải global lock cho mọi Pod/CronJob. |
| DB advisory/row lock | Nhiều workers dùng chung DB. | Coordination chung và transaction semantics. | Session/connection lifecycle; cần chống stale effects. |
| Redis lease `SET NX PX` | Worker cùng dùng lock service. | Atomic try-acquire + TTL trên backend phù hợp. | Expiry, renew, partition, fencing. |
| Durable queue | Tác vụ cần lưu trigger và backpressure. | Retry, kiểm soát số consumer. | Queue không tự đồng nghĩa exactly-once side effects. |

## 6. Linux `flock`: khóa theo đối tượng file đang mở

Trên nhiều Linux có `flock` của util-linux. Mẫu:

```bash
exec 9>>"$lock_file"
flock -n 9
```

- `exec 9>>` mở file ở mode append, đưa descriptor vào FD 9 của shell hiện tại.
- `flock -n 9` thử giành **exclusive advisory lock** không chờ.
- Những process hợp tác phải mở **cùng file object** và dùng protocol tương thích.
- Khi descriptor/những bản sao còn giữ khóa cuối cùng bị đóng, OS giải phóng lock theo semantics của nó.
- **File `.lock` thường được giữ trên đĩa sau khi unlock**; file còn không đồng nghĩa busy.

Đừng nhầm điều này với một file marker được tạo và xóa để biểu diễn trạng thái.

### 6.1. Advisory lock không chặn chương trình cố tình bỏ qua

Process khác chỉ mở file dữ liệu mà không tham gia khóa **có thể vẫn ghi**, tùy hệ. Khóa không thay ACL và không bảo vệ file `report.csv` nếu producer khác không hề xem `report.lock`.

### 6.2. Các tùy chọn cần biết

Với util-linux `flock` trên Linux:

| Option | Ý nghĩa |
| --- | --- |
| `-n` / `--nonblock` | Không chờ; fail nếu đang bị giữ. |
| `-w N` / `--timeout N` | Chờ trong khoảng thời gian xác định. |
| `-E CODE` | Chọn exit code riêng cho conflict khi dùng chế độ không chờ/timeout. |
| `-s` | Shared/read lock; **không** phù hợp cho exclusive job. |
| `-x` | Exclusive lock, thường là mặc định. |
| `-c` | Dùng command string qua shell theo semantics công cụ; cần tránh ghép dữ liệu chưa tin cậy. |

Options, implementation và filesystem support **khác nhau theo OS**. macOS không bảo đảm có sẵn cùng util-linux `flock` và bộ flags trên.

## 7. Bash demo: ngăn hai process cùng chạy

Ví dụ dành cho **Bash trên Linux có util-linux `flock`**. Nó tạo thư mục demo dưới `$HOME`, khóa một file ổn định và chỉ chạy `sleep 2` để mô phỏng vùng xử lý.

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

lock_dir="$HOME/.local/state/automation-lock-demo"
mkdir -p -- "$lock_dir"

# Thu muc phai do account nay so huu va khong phai symlink.
if [[ ! -O "$lock_dir" || -L "$lock_dir" ]]; then
  printf 'Untrusted lock directory\n' >&2
  exit 73
fi

if ! command -v flock >/dev/null 2>&1; then
  printf 'flock is unavailable\n' >&2
  exit 69
fi

lock_file="$lock_dir/report.lock"
exec 9>>"$lock_file"

# -E 75 la tuy chon util-linux de phan biet lock conflict.
if flock -n -E 75 9; then
  printf 'Lock acquired\n'
else
  rc=$?
  if (( rc == 75 )); then
    printf 'Busy; skip this run\n' >&2
    exit 75
  fi
  printf 'Lock acquisition error: %d\n' "$rc" >&2
  exit "$rc"
fi

sleep 2
printf 'Demo completed\n'

# Khong xoa report.lock: FD duoc dong khi shell thoat.
```

### 7.1. Những giới hạn của demo

- `umask 077` hạn chế quyền **file mới**, không sửa ACL/mode của một directory đã tồn tại.
- Cần xác minh các parent directories và mode/ACL của `lock_dir` trước khi chạy job có đặc quyền.
- Nếu process con kế thừa FD 9 và còn chạy lâu, lock có thể giữ lâu hơn script.
- Không xóa lock file khi unlock.
- Không biến ví dụ thành job gửi email/thanh toán nếu chưa có idempotency và recovery.

### 7.2. Cách tự quan sát

Chạy cùng script trong hai terminal thuộc cùng tài khoản và cùng filesystem. Lượt B cần tranh khi lượt A đang ngủ; khi đó B sẽ báo busy. Sau khi A thoát, lượt tiếp theo có thể giành lock. Không cần dừng bất kỳ process khác nào để thử.

## 8. Vì sao xóa lock file có thể phá mutual exclusion?

Giả sử A đã mở file `report.lock` và khóa **inode X**. Một bên khác xóa pathname rồi tạo file mới **inode Y**:

```text
A -> FD inode X, vẫn đang giữ khóa X
B -> unlink report.lock, tạo inode Y
C -> mở report.lock, lấy khóa Y
```

**A và C cùng sở hữu hai khóa khác nhau** dù tên path giống nhau. Do đó file lock ổn định có nguyên tắc:

- Không `rm`, rotate, rename hoặc replace pathname khi còn ai đang sử dụng.
- Chỉ dùng một lock path canonical, không phụ thuộc CWD bất ngờ.
- Không thay vị trí file khóa giữa hai phiên bản deployment mà chưa có coordination migration.
- Directory chứa lock không writable bởi user không tin cậy.

Một file `.lock` còn tồn tại từ hôm trước **không phải stale lock** nếu protocol dùng `flock` và hiện không ai đang giữ descriptor.

## 9. FD inheritance, job con và phạm vi thời gian khóa

Một Bash script có thể:

```text
acquire lock -> spawn background worker -> exit
```

Có hai tình huống:

1. Nếu background worker **không kế thừa** FD giữ khóa, shell thoát làm lock được release **trước khi công việc thật hoàn tất**.
2. Nếu worker **có kế thừa** FD, khóa có thể tồn tại lâu hơn lifecycle shell, khiến scheduler tưởng busy dù process shell đã biến mất.

Lựa chọn đúng: xác định **owner chịu trách nhiệm cả công việc**, quản lý lifecycle descendants và chỉ nhả khóa sau khi mọi side effects thuộc vùng bảo vệ đã xong. Các cờ `flock --close` hoặc `--no-fork` có semantics riêng; không bật mù quáng.

### 9.1. Command mode không thay thế quoting đúng

Một ví dụ chỉ minh họa với file/command tin cậy:

```bash
# flock -n -E 75 /trusted/locks/report.lock /trusted/bin/report --input "a b.csv"
```

Dạng command mode có thể truyền executable và arguments; nhưng nếu chuyển sang `-c '...'` rồi chèn tên file do người dùng gửi vào, bạn tạo **shell parsing boundary** và có nguy cơ injection. Không lấy việc có lock làm chứng nhận câu lệnh an toàn.

## 10. Python `fcntl.flock`: khóa trong chương trình

Trên POSIX có module `fcntl`, chương trình Python có thể giữ lock xuyên suốt một khối xử lý. Ví dụ yêu cầu môi trường cung cấp `DEMO_LOCK_FILE` trỏ tới một đường dẫn ổn định **trong directory private, đáng tin**.

```python
import errno
import fcntl
import os
import sys

lock_path = os.environ["DEMO_LOCK_FILE"]

with open(lock_path, "a+b") as stream:
    try:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
            print("Job already running", file=sys.stderr)
            raise SystemExit(75)
        raise

    try:
        print("Lock acquired")
        # Protected side effects would go here.
        print("Demo completed")
    finally:
        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
```

### 10.1. Điều kiện cần

- Python process độc lập khác phải mở **cùng file object**.
- Tất cả writers cần hợp tác theo protocol.
- Directory và file có quyền mở phù hợp; không tin path do user không có quyền đưa vào.
- `finally` chỉ chạy trên những đường control bình thường/exception phù hợp; SIGKILL không chạy Python cleanup.
- OS thường release kernel lock khi process/FD hết vòng đời; **không áp dụng cùng API `fcntl` cho Windows**.

### 10.2. `threading.Lock` và `multiprocessing.Lock` khác gì?

- `threading.Lock` phục vụ threads trong **một Python process**.
- `multiprocessing.Lock` có thể phục vụ các process được thiết kế chia sẻ **chính cùng đối tượng lock**.
- Hai script Python độc lập được cron gọi sẽ **không tự dùng chung** một object `multiprocessing.Lock`.

Nếu cần khóa có tên chung nhiều process độc lập trên Unix, hãy dùng file lock/supervisor hoặc service phù hợp.

## 11. Atomic `mkdir`: tạo tên nguyên tử thay vì kiểm tra trước

Trong filesystem có semantics atomic directory creation, hai process gọi:

```bash
mkdir -- "$lock_dir"
```

cho cùng pathname thì chỉ một process có thể **tạo directory mới** thành công. Điều đó khác với `test -d` trước rồi mới `mkdir`.

Ví dụ Bash cho directory thử dưới `$HOME`:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

base="$HOME/.local/state/automation-demo"
mkdir -p -- "$base"

# Yeu cau base do user so huu, mode/ACL khong cho nguoi la sua.
lock_dir="$base/job.lockdir"

if mkdir -- "$lock_dir" 2>/dev/null; then
  printf 'Lock directory created\n'
else
  printf 'Exists OR another mkdir failure\n' >&2
  exit 75
fi

cleanup() {
  # Chi rmdir directory RONG do chinh vi du tao.
  rmdir -- "$lock_dir" 2>/dev/null || :
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 2
printf 'Demo completed\n'
```

### 11.1. Điểm mạnh và điểm yếu

- `mkdir` có tính nguyên tử trên local filesystem phù hợp.
- Không cần binary `flock` ngoài shell/core tools.
- **Sau SIGKILL/mất điện**, `trap` không chạy: directory lock còn lại.
- `rmdir` an toàn hơn `rm -rf` ở chỗ chỉ xóa directory rỗng, nhưng vẫn cần bảo đảm pathname chưa bị attacker thay thế.
- Ví dụ đơn giản gom nhiều nguyên nhân `mkdir` thất bại thành một message; production phải phân biệt EEXIST với permission, read-only, storage/full, I/O error.

### 11.2. Stale lock không thể xóa chỉ vì “đã quá 5 phút”

Một job hợp lệ có thể chạy 20 phút. Nếu script khác xóa `job.lockdir` sau 5 phút rồi tạo lại, có thể có hai owners đồng thời.

Nếu chọn atomic marker/directory, phải thiết kế **ownership và recovery** có thể kiểm tra, không xóa bừa directory của process khác. Với local host, kernel file lock thường giảm khó khăn stale marker.

### 11.3. Network filesystem

NFS/SMB và client caching có thể làm giả định về atomicity/visibility/lock khác local filesystem. Đừng tuyên bố “mkdir là distributed lock” trước khi xác nhận backend và thử network failure cases thật.

## 12. Exclusive file creation và PID marker

Một số API hỗ trợ **create-if-absent** nguyên tử:

- POSIX `O_CREAT | O_EXCL` theo OS/filesystem phù hợp.
- Python `open(path, "x")`.
- Windows `CREATE_NEW` hoặc API tương ứng.

Atomic create khác với `if not exists: create`, nhưng vẫn là **marker**: có thể để lại file sau crash, bị thay pathname hoặc cần một protocol release an toàn.

### 12.1. PID file là metadata, không phải authority

Một file chứa:

```text
pid=12345
started_at=...
host=...
```

hữu ích cho vận hành, nhưng không chứng minh owner còn chạy. PID reuse, process đã bị reparent, nhiều namespace, quyền signal khác nhau và owner crash đều làm việc “kiểm tra PID” không đáng tin như một primitive khóa.

Không kill PID ghi trong marker để giành lock. Nếu cần quản lý process, giữ handle từ lúc spawn hoặc dùng supervisor/Job Object/cgroup phù hợp.

## 13. Stale lock và crash recovery

| Cơ chế | Owner crash thì sao? | Cảnh báo |
| --- | --- | --- |
| Kernel `flock` | Lock thường tự release khi không còn FD giữ. | FD ở descendant có thể còn mở; pathname để lại là bình thường. |
| Windows named mutex | Thread owner có thể để mutex abandoned. | Dữ liệu protected có thể bị bỏ dở, dù waiter được trao quyền. |
| Atomic directory/file marker | Path vẫn tồn tại. | Cần recovery protocol, tránh xoá owner hợp lệ. |
| DB session lock | Thường release khi connection/session đóng theo DB. | Failover/partition và connection pooling ảnh hưởng thời điểm. |
| DB transaction lock | Release khi transaction kết thúc. | Transaction có thể ngắn hơn job hoặc giữ quá lâu. |
| TTL lease | Hết hạn khi không renew theo backend. | Owner cũ có thể vẫn tiếp tục ghi dữ liệu. |

### 13.1. Câu hỏi trước khi cho retry

1. Owner cũ còn đang thực hiện side effect không?
2. Đã mất quyền khóa nhưng chưa bị dừng hoặc chưa bị fence?
3. File output có bị ghi dở không?
4. Công việc đã gửi email/API request trước khi crash?
5. Retry có thể tạo duplicate billing/notification?
6. Nếu có hai operators cùng xử lý recovery, thao tác nào bảo đảm chỉ một bên giành quyền?

Nếu không xác minh được tính an toàn, cần báo trạng thái cần điều tra thay vì **force unlock**.

## 14. Windows named mutex: khóa giữa các process phù hợp

Windows có **named mutex** do kernel quản lý. Các process cùng dùng tên trong cùng namespace/session và có quyền phù hợp có thể tranh quyền.

Mutex có **thread ownership**: thread lấy mutex phải release theo quy tắc API.

### 14.1. Ví dụ PowerShell/.NET trên Windows

Mẫu chạy trên Windows PowerShell 5.1 hoặc PowerShell 7 trên Windows; chỉ giữ lock khoảng hai giây:

```powershell
$name = 'Local\AutomationDemo_OneInstance'
$mutex = [System.Threading.Mutex]::new($false, $name)
$owns = $false

try {
    try {
        $owns = $mutex.WaitOne(0)
    }
    catch [System.Threading.AbandonedMutexException] {
        # Thread nay co the da duoc chuyen ownership.
        $owns = $true
        Write-Warning 'Abandoned mutex: verify protected state'
        return
    }

    if (-not $owns) {
        Write-Output 'Busy: skipping this run'
        return
    }

    Write-Output 'Mutex acquired'
    Start-Sleep -Seconds 2
    Write-Output 'Demo completed'
}
finally {
    if ($owns) {
        $mutex.ReleaseMutex()
    }
    $mutex.Dispose()
}
```

### 14.2. `createdNew` khác `acquired`

Một số constructors báo named mutex **được tạo mới hay đã tồn tại**; điều đó không đồng nghĩa thread hiện tại đã **sở hữu mutex**. `WaitOne(0)` mới là phép thử acquire trong ví dụ.

### 14.3. Abandoned mutex có thể hàm ý dữ liệu chưa nhất quán

Khi thread owner chết mà chưa release, waiter có thể nhận `AbandonedMutexException` **và đã được trao ownership**. Điều đó không chứng minh giao dịch/file protected của owner cũ hoàn tất.

Ví dụ chọn **không chạy job** và yêu cầu kiểm tra trạng thái. Production cần recovery protocol và báo lỗi theo chính sách, không chỉ nuốt exception rồi tiếp tục.

### 14.4. `Local\` và `Global\`

- `Local\` thường là namespace gắn với user session.
- `Global\` có thể truy cập rộng hơn trong cùng host, chịu Windows object namespace và security descriptor.
- Windows Service, Scheduled Task và desktop user có thể thuộc các sessions khác nhau.
- Tên và DACL cần được quản lý để tránh collision/chiếm khóa của user không tin cậy.

Named mutex **không phải distributed lock**: hai Windows servers có hai kernel namespaces riêng.

## 15. Windows Task Scheduler: cấu hình chống parallel instances

Trong Task Scheduler có nhóm lựa chọn khi một instance đang chạy và trigger mới đến, thường gồm:

- Do not start a new instance.
- Run a new instance in parallel.
- Queue a new instance.
- Stop the existing instance.

Tên và giao diện có thể thay đổi theo Windows version.

### 15.1. Chỉ tác động trong phạm vi task

Cài đặt “không mở instance mới” hữu ích khi **một task duy nhất** khởi chạy script. Nhưng không ngăn:

- Người vận hành chạy script thủ công.
- Một task khác gọi script.
- Service hoặc API khác chạy cùng executable.
- Máy khác có schedule riêng.

Khi chia sẻ resource chung, mọi launcher cần đồng bộ qua cùng lock/DB invariant.

### 15.2. Queue hay skip?

Nếu nghiệp vụ chỉ cần bản cập nhật mới nhất, skip/gộp trigger có thể đúng hơn queue 200 lần giống nhau. Nếu không được bỏ tác vụ, cần durable queue và xử lý retry, không chỉ “đợi lock trong từng process”.

## 16. CMD và batch: đừng ghép `if exist` thành khóa

CMD không có builtin `flock` POSIX chung cho mọi Windows installation. Mẫu này **không an toàn**:

```bat
rem KHONG CHAY nhu mot co che khoa
rem if not exist "C:\Locks\job.lock" (
rem     echo running > "C:\Locks\job.lock"
rem     call "C:\Trusted\job.cmd"
rem )
```

Đó là hai thao tác không nguyên tử. Trên local NTFS có thể xây cơ chế directory create atomic, nhưng còn stale marker/ACL/parser/cleanup.

Đối với scheduled `.cmd`, ưu tiên Task Scheduler policy; nếu có nhiều launchers, dùng helper **named mutex** hoặc coordinator đủ tin cậy. Không tự động `taskkill` một PID được ghi trong marker cũ.

## 17. Cron: lịch không tự chống overlap

Cron có thể tạo process mới theo lịch khi process trước còn chạy, tùy implementation và cấu hình. Ví dụ lịch năm phút:

```cron
*/5 * * * * /trusted/bin/report
```

Có thể kết hợp `flock` util-linux ở host có tool:

```cron
*/5 * * * * /usr/bin/flock -n -E 75 /trusted/locks/report.lock /trusted/bin/report
```

**Đây là cấu hình minh họa**, không khẳng định các path tồn tại. Lock directory phải được provision đúng quyền, path tuyệt đối và xử lý exit code theo policy.

### 17.1. Cron environment khác terminal

- `PATH` thường khác.
- `HOME`, `SHELL`, `TZ`, locale, working directory có thể khác.
- User chạy cron có thể không có quyền trên file/directory.
- stdout/stderr có thể được mail/log theo cấu hình.
- Dấu `%` trong cron command field có ý nghĩa riêng ở một số implementation.

Không suy rằng `flock` hỏng chỉ vì cron báo `command not found`: kiểm tra executable path và account thực sự chạy.

### 17.2. Busy cần quan sát được

Nếu 20 lần liên tục bị skip vì owner treo, một scheduler chỉ ghi “đã trigger” có thể che việc hệ thống ngừng cập nhật. Ghi **busy-skipped**, lock hold duration và alert khi liên tiếp skip quá ngưỡng.

## 18. systemd: unit lifecycle không phải khóa toàn hệ thống

Trên Linux dùng systemd, timer kích hoạt một service unit. Trong phạm vi **cùng unit**, manager quản lý trạng thái/lifecycle nên kích hoạt khi unit còn active không tương đương cron tạo một process độc lập mỗi lần.

Nhưng có thể vẫn chồng nếu:

- Hai units khác nhau cùng gọi một script.
- Template instances `job@a` và `job@b` cùng đụng dữ liệu.
- Người dùng chạy manual ngoài systemd.
- Hai hosts có unit cùng tên.
- Job tạo background processes không nằm trong lifecycle được quản lý như dự kiến.

**systemd service unit không tự tạo distributed lock cho database nằm trên nhiều host.** Khi dữ liệu được dùng chung, khóa/transaction phải nằm ở authority phù hợp.

## 19. Kubernetes CronJob và `concurrencyPolicy`

Kubernetes CronJob có chính sách đối với những Jobs được lịch của **chính CronJob đó** tạo:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: demo-report
spec:
  schedule: "*/5 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: example.invalid/report:placeholder
```

Image là placeholder, **không phải manifest triển khai hoàn chỉnh**.

Các lựa chọn:

- **Allow:** cho phép các lịch overlap.
- **Forbid:** bỏ lượt scheduled khi Job trước của cùng CronJob còn active theo controller policy.
- **Replace:** thay Job cũ bằng Job mới theo quy tắc hệ thống; phải cân nhắc side effects.

### 19.1. Không phải khóa trên mọi Pods

`Forbid` không tự ngăn một CronJob **khác**, Pod tạo thủ công hoặc service khác sửa cùng database. Controller còn có điều kiện missed schedules, retry/delay và các trạng thái bất thường. Jobs vẫn cần idempotency ở tầng nghiệp vụ.

### 19.2. `/tmp/job.lock` trên hai Pods

Hai Pods thường có hai filesystem tách biệt, dù cùng thấy path `/tmp/job.lock`. Chỉ dùng file lock nếu chúng thực sự cùng nhìn **một backend hỗ trợ đúng locking semantics**, không dựa vào pathname trùng nhau.

## 20. Distributed lease: token, TTL và renew

Với nhiều workers trên nhiều machines, một lock service có thể cấp **lease**:

```text
key        = report:daily:2026-12-04
owner      = random-run-token
expires_at = backend-defined expiry
```

Một quy trình:

1. Worker A thử acquire atomically.
2. Authority trả acquired hoặc busy.
3. A xử lý khi có quyền và renew trước deadline theo protocol.
4. A release **chỉ nếu token đang lưu vẫn bằng token A**.
5. Nếu A mất quyền, A không tiếp tục side effects cần exclusivity.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock service
    participant B as Worker B
    A->>L: acquire job:key token A + TTL
    L-->>A: acquired
    B->>L: acquire job:key
    L-->>B: busy
    A->>L: renew if owner == A
    L-->>A: renewed
    A->>L: release if owner == A
    L-->>A: released
    B->>L: acquire token B
    L-->>B: acquired
```

### 20.1. Vì sao phải release theo token?

A lấy lease với token A, rồi bị pause. Lease A hết hạn, B lấy lease mới với token B. Nếu A tỉnh lại và `DEL key` vô điều kiện, A sẽ **xóa khóa hợp lệ của B**.

Phải dùng **compare-and-delete nguyên tử**. `GET` rồi `DEL` ở hai lời gọi riêng biệt vẫn có race giữa kiểm tra và xóa.

### 20.2. TTL không ngăn owner cũ đang chạy

A có thể bị pause 60 giây trong khi lease TTL 30 giây. B lấy lease ở giây 31. Khi A tỉnh lại ở giây 60, **cả hai process vẫn có thể chạy mã ứng dụng**.

Lease chỉ nói ai **được authority công nhận là owner**, không buộc owner cũ lập tức ngừng CPU hoặc ngừng gửi network requests.

## 21. Redis `SET NX PX`: một ví dụ, không phải bảo đảm tuyệt đối

Trên một Redis authority phù hợp, cách diễn đạt thường gặp:

```text
SET report:daily random-owner-token NX PX 30000
```

- `NX`: set chỉ khi key chưa tồn tại.
- `PX`: TTL tính theo mili giây.
- Token phải phân biệt từng lượt giành khóa.
- Trả không acquired → theo busy policy.

Đây là ví dụ để hiểu, không gọi backend thật. Semantics trong Redis deployment có failover/replication, partitions và các điều kiện riêng: **không tự tuyên bố exactly-once hay strong distributed mutual exclusion cho mọi topology**.

### 21.1. Lua compare-and-delete

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Logic thực hiện ở phía backend để kiểm tra token và xóa **trong cùng thao tác nguyên tử**. Nếu cần renew TTL, cũng phải so token theo cách atomically phù hợp.

### 21.2. Retry sau lỗi mạng

Nếu request acquire thành công nhưng response bị mất, client không thể cứ gửi lệnh mới và mặc định kết quả cũ thất bại. Cần owner token, truy vấn recovery và semantics rõ.

Không để worker tự tạo hàng nghìn lệnh retry theo cùng chu kỳ; có rate limit, backoff với jitter và deadline.

## 22. Fencing token: chống ghi từ owner hết hạn

**Fencing token** là một giá trị có thứ tự **tăng đơn điệu** do coordinator đáng tin cấp khi trao quyền sở hữu mới. Ví dụ:

```text
A: fence = 101
B: fence = 102
```

Downstream storage nhận token 102 trước, nên từ chối side effect sau đó mang token 101.

```mermaid
sequenceDiagram
    participant A as Worker A fence 101
    participant B as Worker B fence 102
    participant DB as Storage
    B->>DB: write with fence 102
    DB-->>B: accepted
    A->>DB: write with fence 101
    DB-->>A: rejected: stale owner
```

### 22.1. Owner token và fencing token khác nhau

- **Random owner token**: để xác định ai được renew/release lease hiện hành.
- **Monotonic fencing token**: để tài nguyên downstream nhận diện owner cũ và từ chối stale writes.

Một UUID ngẫu nhiên không có thứ tự nên **không tự làm fencing**.

### 22.2. Resource đích phải thực sự kiểm tra

Một worker gọi `GET lock` rồi một giây sau mới ghi DB vẫn có race: lease có thể hết hạn ngay sau GET. Kiểm tra fencing cần được tích hợp vào **chính thao tác ghi nguyên tử** hoặc transaction/CAS tương ứng ở downstream.

Một API gửi email hoặc thanh toán có thể không hỗ trợ fencing. Khi đó phải bổ sung **idempotency key và reconciliation** theo contract API, không chỉ tăng TTL.

## 23. Database advisory lock: session, transaction và pool

PostgreSQL là ví dụ một database có các advisory locks. Cú pháp chỉ minh họa, **không chạy trên database sản xuất để thử**:

```sql
SELECT pg_try_advisory_lock(123456);
```

Bản **session-level** gắn với DB session/connection; giữ session trong suốt vùng được bảo vệ. Release chỉ khi đã thật sự acquire và dùng đúng session:

```sql
SELECT pg_advisory_unlock(123456);
```

### 23.1. Connection pool có thể phá vòng đời sở hữu

Nếu A acquire advisory lock trên connection 1 rồi trả connection về pool nhưng tiếp tục chạy job, lúc này connection 1 có thể được request khác dùng. Lock vẫn gắn với session cũ; logic app dễ đánh mất ownership hoặc leak lock.

**Không coi mỗi SQL query độc lập là giữ cùng một session** khi dùng pool.

### 23.2. Transaction-level khác session-level

```sql
SELECT pg_try_advisory_xact_lock(123456);
```

Khóa này gắn với **transaction**, tự release khi transaction kết thúc. Nếu transaction commit sau 100 ms nhưng job kéo dài 10 phút, khóa đã không còn bảo vệ 10 phút ấy.

Ngược lại, giữ transaction suốt 10 phút có thể tạo vấn đề vận hành về locks, snapshots, contention và bloat. Chọn scope thích hợp với contract.

### 23.3. Row lock, unique constraint và transaction

Nếu nguồn chân lý nằm trong database, một **unique constraint** hoặc **update có điều kiện** đôi khi bảo vệ invariant tốt hơn job-wide lock.

Ví dụ trạng thái đơn hàng chỉ được chuyển `pending -> processed` một lần bằng DB transaction. Tuy nhiên một DB constraint không tự ngăn **hai HTTP requests gửi ra ngoài trước transaction**. Phải đặt side effects và idempotency đúng chỗ.

## 24. Idempotency: ngăn tác động lặp ngay cả khi không overlap

Giả sử A giữ lock, gửi email thành công rồi crash trước khi ghi trạng thái. Một giờ sau B giành lock mới và gửi email lại. **Không có overlap**, nhưng có duplicate email.

Khóa giải quyết *concurrency*; idempotency giải quyết *repetition*.

### 24.1. Định danh nghiệp vụ

Ví dụ key:

```text
report-mail:<customer-id>:<report-date>
```

Khi retry cùng hành động, dùng **cùng idempotency key** thay vì random key mới. Nhưng cần phân biệt “retry cùng hành động” với “người dùng yêu cầu gửi lại có chủ ý”.

### 24.2. Công cụ bổ sung

- Unique constraint / conditional update.
- Transactional outbox để gửi side effects có thể retry.
- Message deduplication theo key.
- API provider idempotency keys khi được hỗ trợ.
- Reconciliation trạng thái sau crash.
- Fencing tokens nếu downstream hỗ trợ.

Không gọi một script có `flock` là “exactly-once processing” nếu nghiệp vụ còn có side effects ngoài vùng lock.

## 25. Granularity và đặt tên khóa chuẩn

Hai tác vụ cùng resource phải sinh **chính cùng key**. Các biến thể:

```text
report:2026-12-04
REPORT:2026-12-04
report:2026/12/04
```

là ba strings khác nhau ở nhiều backends, dù người viết có thể nghĩ là một báo cáo.

Quy định rõ:

- `tenant_id`, resource ID, date/timezone.
- Case folding/Unicode normalization khi cần.
- Môi trường test/prod và namespace.
- Nếu key trở thành file path, không dùng raw user input có `..`, slash hoặc metacharacters.
- Tên/IDs không lộ dữ liệu nhạy cảm lên metrics/logs.
- Dùng một common library hoặc hợp đồng chung để mọi workers tính key giống nhau.

### 25.1. Khóa quá rộng

`sync-all` chặn mọi khách hàng, khiến một tenant chậm làm cả hệ chờ. Nếu dữ liệu độc lập, dùng key theo tenant và giải quyết resource chung bằng một cơ chế khác.

### 25.2. Khóa quá hẹp

Hai jobs khóa `sync:customer-A` và `sync:customer-B` nhưng cùng ghi một file `global.csv`. Chúng không tranh khóa nên vẫn có thể ghi chồng. Chọn key theo **resource thật sự cần loại trừ**.

## 26. Deadlock, starvation và lock ordering

Hai workers cần hai khóa X/Y:

```mermaid
flowchart LR
    A["Worker A: giữ X, chờ Y"] --> B["Worker B: giữ Y, chờ X"]
    B --> A
```

Không bên nào tiến được nếu không có timeout, rollback hoặc protocol phá vòng chờ.

### 26.1. Phòng deadlock

- Chọn **một thứ tự khóa toàn hệ**: ví dụ sort khóa theo canonical ID.
- Giữ critical section nhỏ nhưng đủ bảo vệ side effects.
- Timeout thay vì chờ vô hạn.
- Nếu lấy khóa thứ hai thất bại, release khóa thứ nhất và retry có kiểm soát.
- Đừng lấy mutex rồi gọi một routine lại cố lấy **cùng mutex không reentrant**.

### 26.2. Starvation và fairness

Không phải mọi mutex/file lock đều có chính sách FIFO. Một waiter có thể chờ rất lâu nếu process khác liên tục giành lại lock.

Đối với workload phải bảo đảm thứ tự, durable queue có thể phù hợp hơn “mỗi trigger spawn một process chờ lock”.

### 26.3. Backoff có jitter

Nếu 50 workers retry đúng mỗi 1 giây, chúng có thể đồng loạt tranh khóa lặp lại. Backoff với jitter và giới hạn retry/deadline làm giảm tải. Nhưng khi chỉ cần snapshot mới nhất, **skip/coalesce** có thể đúng hơn retry.

## 27. Lock lifetime và process tree

Công việc có thể sinh children:

```text
parent script (giữ lock)
  ├─ converter
  └─ uploader (background)
```

Nếu parent release lock trước khi uploader hoàn tất, lần chạy sau có thể đụng file/upload. Nếu child thừa hưởng descriptor khóa nhưng bị treo, lock có thể kéo dài hơn dự kiến.

Cần quyết định:

1. Ai có quyền ownership của **toàn job**?
2. Parent có phải chờ direct children/grandchildren?
3. Khi cancel, có gửi graceful shutdown cả group/Job Object/cgroup không?
4. Khi nào artifact được coi là commit xong?
5. Khi release, còn process nào tiếp tục tạo side effect không?

**`wait` direct child không tự chờ toàn process tree.** Nếu job dùng nhiều subprocess, cần supervisor/protocol phù hợp.

## 28. Thời gian: TTL, heartbeat và đồng hồ

Các mốc khác nhau:

- `acquire_time`: thời điểm có quyền.
- `wait_duration`: thời gian tranh khóa.
- `hold_duration`: từ acquire tới release.
- `job_duration`: gồm cả phần không được khóa nếu có.
- `lease_ttl`: thời hạn lease do backend quản lý.
- `heartbeat_period`: chu kỳ renew/report liveness.
- `request_deadline`: khi caller không còn chờ kết quả.

### 28.1. Không dùng wall clock tùy tiện để giải lock

Wall clock có thể đổi vì NTP, timezone, DST hoặc admin. Đo duration trong một process dùng monotonic clock khi runtime hỗ trợ; distributed lease nên dựa vào authority backend và protocol phù hợp, không dùng thời gian của worker A so với worker B làm bằng chứng tuyệt đối.

### 28.2. TTL quá ngắn hoặc quá dài đều có hại

TTL quá ngắn: worker bị pause rồi mất quyền, trong khi vẫn có thể ghi.

TTL quá dài: owner chết khiến job kế tiếp phải đợi lâu.

TTL không có giá trị “chuẩn 30 giây” cho mọi hệ. Cần đo phân phối thời gian chạy, GC pauses, network, recovery objective và khả năng fencing/idempotency.

## 29. Bảo mật lock path và authority

Một lock key cũng có thể là vector tấn công:

- **Symlink/hardlink attack:** script privileged mở lock file trong directory ai cũng ghi được.
- **Path traversal:** user input được ghép thẳng vào pathname.
- **Denial of service:** user không đáng tin giữ lock mãi hoặc tạo marker khiến job bị skip.
- **Untrusted Redis key operations:** client bất kỳ có quyền xóa key của người khác.
- **Namespace collision:** hai ứng dụng khác nhau dùng tên khóa chung.
- **Information disclosure:** lock key/log chứa email, ID nhạy cảm, path nội bộ.

### 29.1. Quy tắc ít đặc quyền

1. Directory khóa do service account/admin quản lý và kiểm tra parent permissions.
2. Không dùng `chmod 777` để giải lỗi mở lock file.
3. Không mở khóa bằng cách xóa pathname đang được dùng.
4. Không dùng tên/PID do client cung cấp để terminate process giữ khóa.
5. Token renew/release phải gắn với owner đang có quyền.
6. Hạn chế logging secret hoặc nguyên nội dung environment.
7. Có audit cho thao tác override và recovery.
8. Nếu thao tác có đặc quyền cao, cân nhắc APIs open file an toàn (`dirfd`, nofollow, permission checks) thay cho shell string thao tác `/tmp`.

## 30. Mã thoát và quan sát contention

Lock không nên che lỗi khác:

| Trạng thái | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `acquired` | Có quyền xử lý | Tiến hành critical section. |
| `busy_skipped` | Có owner khác | Log skip theo policy; không coi là completed. |
| `wait_timeout` | Không lấy được quyền trước deadline | Retry/queue/escalate theo nghiệp vụ. |
| `lock_io_error` | FS/DB/service/permission không hoạt động | Báo lỗi hạ tầng, **không chạy không khóa**. |
| `job_failed` | Đã có quyền nhưng nghiệp vụ lỗi | Đánh dấu failed, cleanup/rollback. |
| `lease_lost` | Không còn được authority công nhận owner | Ngừng side effects và recovery. |
| `abandoned` | Owner cũ kết thúc bất thường | Kiểm tra trạng thái dữ liệu trước khi chạy lại. |

### 30.1. Một log minh họa

```json
{
  "job": "daily-report",
  "run_id": "run-a6c3",
  "lock_key": "daily-report:2026-12-04",
  "decision": "busy_skipped",
  "wait_ms": 0,
  "exit_code": 75
}
```

Không log token sở hữu/credential hoặc thông tin khách hàng nếu không cần thiết.

### 30.2. Metrics có ích

- Acquire success/failed/busy counts.
- Wait time và hold duration.
- Số lượt consecutive skipped.
- Chủ sở hữu và tiến trình quá hạn (metadata đã che).
- Renewal failure/expired lease.
- Abandoned mutex/stale marker.
- Queue depth, retry count, dead-letter.
- Duplicate side effects, fencing rejects, partial writes.

Nếu mọi lượt bị skip do một owner treo, hệ thống có thể hoàn toàn không cập nhật nhưng vẫn “có trigger”. Hãy alert theo **tuổi kết quả cuối cùng** và **tỷ lệ busy**, không chỉ số lần cron được gọi.

## 31. Kiểm thử trên đúng phạm vi

### 31.1. Hai process cùng host

1. A acquire lock demo rồi giữ khoảng hai giây.
2. B thử acquire trong lúc A còn giữ.
3. B phải bị skip hoặc đợi theo policy; **không vào protected section**.
4. Khi A release, C acquire thành công.
5. Lặp lại nhiều lần để phát hiện race.

### 31.2. Các tình huống hỏng bắt buộc

| Case | Điều phải kiểm chứng |
| --- | --- |
| Hai workers cùng thử | Chỉ một vào vùng độc quyền. |
| Worker A exit bình thường | Quyền được release đúng lifecycle. |
| Worker A crash | File lock/mutex hồi phục; marker cần recovery. |
| Busy vs permission error | Không đánh đồng hai trạng thái. |
| Lock pathname bị thay | Phát hiện split-lock, không xóa bừa. |
| Descendant giữ FD | Không giải phóng trước/sau job sai ý định. |
| Lease TTL hết khi A pause | Fencing/idempotency ngăn stale effects. |
| Mạng chập chờn | Renew/release/token và failure policy đúng. |
| Restart scheduler/container | Có thể resume/recover mà không tạo side effects trùng. |
| Hai keys cần trong thứ tự ngược | Không deadlock vô hạn. |

**Không giả lập crash bằng cách kill PID hệ thống thật.** Dùng process ngắn hạn thuộc môi trường test có ownership rõ.

### 31.3. Test multi-host phải dùng backend thực

Hai process trên cùng ext4 không chứng minh `flock` trên NFS hay lock service phân tán đạt hợp đồng. Nếu production dùng Kubernetes, NFS, Redis hoặc database cluster, integration test phải bao phủ đúng topology và cách failover/partition được cho phép.

## 32. Case study: file lock còn sau restart

Một operator thấy `job.lock` trên đĩa và muốn xóa nó.

- Nếu protocol dùng **`flock`**, file còn lại có thể là **hoàn toàn bình thường**. Kernel đã release nếu không còn FD giữ lock.
- Nếu protocol dùng **`mkdir`**, directory còn có thể là stale **hoặc owner vẫn chạy**.
- Nếu protocol dùng **exclusive-create marker**, file còn cần recovery protocol.
- Nếu protocol dùng **Windows named mutex**, một file trùng tên trên đĩa không phải mutex.

**Phải biết primitive và authority trước khi làm gì.** Với `flock`, xóa file đang dùng có thể khiến hai phiên bản job đồng thời giành khóa trên hai inode.

## 33. Case study: cron có `flock` mà vẫn chạy chồng

Điều tra theo thứ tự:

1. Có nhiều lock path do `HOME`, `cwd`, chroot, symlink hoặc biến môi trường khác không?
2. Có launcher khác **không tham gia** protocol không?
3. File lock bị xóa/recreated/rotated không?
4. Các process ở **hai hosts hoặc mounts khác nhau** không?
5. Filesystem cung cấp semantics khóa dự kiến không?
6. Script release lock trước khi background work kết thúc?
7. Descendant kế thừa FD làm lock giữ lâu bất thường?
8. Một lỗi `flock` bị script bỏ qua rồi tiếp tục chạy?
9. Có ai dùng shared lock thay vì exclusive?
10. Lock key quá hẹp so với resource thực?

Không sửa bằng `sleep`, `rm job.lock` hay `chmod -R 777`. Trước tiên phải chứng minh hai workers có tranh **cùng một object/authority**.

## 34. Case study: lease hết hạn rồi hai worker cùng ghi

Ví dụ:

```text
T0  A acquire lease, fence 101
T10 A gửi request tới API ngoài
T15 A bị pause
T30 lease hết hạn
T31 B acquire lease mới, fence 102
T35 B ghi database
T60 A tỉnh lại và hoàn tất request
```

Ở T60, một lock service vẫn có thể đúng về mặt **quyền sở hữu hiện tại**, nhưng A vẫn có thể tạo side effect cũ. Giải pháp không chỉ tăng TTL:

- Fencing token được downstream kiểm tra trong thao tác ghi.
- Idempotency key cho API ngoài nếu có.
- Worker kiểm tra/cancel khi mất lease, fail closed khi không xác minh được.
- Reconcile kết quả chưa chắc chắn trước khi retry.
- Quan sát các owner changes và stale write rejections.

## 35. Checklist triển khai

- [ ] Phân biệt overlap thực và song song hợp lệ.
- [ ] Lock scope bằng resource/business key chính xác.
- [ ] Mọi launcher cùng dùng key và authority?
- [ ] Chọn try-lock, wait, queue, coalesce hay replace?
- [ ] Busy có trạng thái/mã thoát riêng?
- [ ] Không dùng `if not exists` rồi `touch`?
- [ ] Không xem PID file như lock?
- [ ] Lock path/name ổn định, không bị thay inode?
- [ ] Lock directory thuộc owner phù hợp, không writable bởi user khác?
- [ ] Không xóa lock file `flock` khi release?
- [ ] FD/handle lifetime bao trọn side effects?
- [ ] Background children được quản lý?
- [ ] Có timeout, backlog limit và retry policy?
- [ ] Có crash/restart/stale recovery?
- [ ] Có phân biệt lỗi hạ tầng với lock busy?
- [ ] Backend multi-host đúng topology và semantics?
- [ ] Distributed owner token và atomic compare-release?
- [ ] Có fencing hoặc idempotency nếu lease hết hạn?
- [ ] Có transaction/unique constraint cho DB invariant?
- [ ] Namespace key và timezone thống nhất?
- [ ] Có lock ordering khi cần nhiều locks?
- [ ] Có least-privilege và security audit?
- [ ] Có metrics/alert cho contention và job quá hạn?
- [ ] Có regression tests concurrent, crash, partition và retry?
- [ ] Có rollback/recovery cho side effects dở dang?

## 36. Bài thực hành

### Bài A — Chạy chồng theo lịch

Một job chạy mỗi năm phút, mỗi lượt đôi khi mất tám phút. Vẽ timeline cho A/B/C. Nếu chọn **skip**, những lần nào bị bỏ? Nếu chọn **wait**, cần giới hạn backlog thế nào?

### Bài B — Chọn resource key

Một hệ đồng bộ 100 tenant, mỗi tenant độc lập nhưng đều ghi một báo cáo tổng hợp chung. Chọn khóa theo tenant, theo report hay hai tầng? Giải thích.

### Bài C — Phân tích TOCTOU

Hai process cùng chạy `if [ ! -e lock ]; then touch lock; fi`. Viết một thứ tự thao tác khiến cả hai tưởng có quyền. Vì sao kiểm tra lại sau `sleep` không bảo đảm?

### Bài D — File khóa vẫn tồn tại

Vì sao `report.lock` còn trên đĩa sau khi Bash `flock` hoàn tất mà khóa đã được release? Tại sao xóa file này lúc A còn giữ lock tạo nguy cơ split-lock?

### Bài E — Bash `flock` và mã 75

Giải thích `exec 9>>`, `flock -n -E 75 9`, lý do giữ FD tới hết job. Vì sao không được coi mọi lỗi `flock` là busy?

### Bài F — FD bị child giữ

Parent giữ `flock`, spawn background process rồi exit. So sánh trường hợp FD được/không được child kế thừa. Khi nào job thực sự hoàn tất?

### Bài G — Python `fcntl`

Trong Python POSIX, vì sao cần `LOCK_EX | LOCK_NB` và `try/finally`? `threading.Lock` và `multiprocessing.Lock` có tự đồng bộ hai cron jobs độc lập không?

### Bài H — Atomic `mkdir`

Hai process cùng tạo một pathname lock directory. Tại sao chỉ một được tạo trên local filesystem đúng semantics? Nếu chủ sở hữu bị SIGKILL, vì sao `trap` không đủ và không nên `rm -rf` ngay?

### Bài I — Phân loại lỗi tạo directory

`mkdir` thất bại vì đã tồn tại, một lần khác vì filesystem read-only. Hai lỗi có cùng business meaning không? Thiết kế mã log và exit riêng.

### Bài J — PID reuse

Một file khóa ghi PID 12345, PID này đã được cấp lại cho process khác. Vì sao `kill -0 12345` không xác nhận chủ cũ còn sống? Có được kill PID đó để giải khóa không?

### Bài K — Windows mutex

Phân biệt `createdNew` và `WaitOne(0)`. Vì sao `ReleaseMutex()` gắn với owning thread? `AbandonedMutexException` báo điều gì về dữ liệu được bảo vệ?

### Bài L — `Local` và `Global`

Một service ở session 0 và user desktop ở session khác dùng cùng chuỗi `Local\Demo`. Chúng có chắc tranh cùng mutex không? Nếu chuyển sang `Global`, cần đánh giá security descriptor và collision thế nào?

### Bài M — Task Scheduler

Chọn giữa Do not start new, Queue, Run parallel, Stop existing cho một job chỉ cần kết quả mới nhất và một job phải xử lý mọi đơn hàng. Vì sao chỉ đổi setting task chưa ngăn manual run?

### Bài N — Cron và PATH

Một cron entry dùng `flock` nhưng báo command not found. Kiểm tra những biến/identity/path nào? Nếu mọi trigger đều busy mà scheduler vẫn chạy, metrics nào giúp thấy job bị kẹt?

### Bài O — systemd units

Hai template units có tên khác nhau cùng ghi `daily.csv`. Vì sao trạng thái active của từng unit không bảo vệ file chung? Đề xuất resource lock phù hợp.

### Bài P — Kubernetes CronJob

CronJob A dùng `concurrencyPolicy: Forbid`; CronJob B và một Pod chạy tay vẫn ghi cùng database. Có được ngăn overlap không? Vì sao cần DB invariant hoặc distributed coordination khác?

### Bài Q — Container filesystem

Hai Pods đều mở `/tmp/job.lock`. Khi nào đây là cùng lock, khi nào là hai object khác nhau? Nếu dùng shared NFS, cần kiểm tra gì?

### Bài R — Advisory database lock

So sánh PostgreSQL session-level `pg_try_advisory_lock` và transaction-level `pg_try_advisory_xact_lock`. Vì sao connection pooling và commit sớm có thể làm sai vùng bảo vệ?

### Bài S — Redis compare-release

A có token A; lease hết hạn; B lấy token B. Vì sao `DEL key` từ A là sai? Vì sao `GET` rồi `DEL` tách rời vẫn có race?

### Bài T — Fencing

A được fence 101, B được 102. Storage đã nhận write từ B. Nếu A gửi write cũ, storage phải kiểm tra gì để ngăn A? Tại sao UUID owner token không thay được fencing token?

### Bài U — TTL và pause

Worker bị pause 45 giây nhưng lease TTL 30 giây. Sau khi tỉnh, worker có được tiếp tục ghi chỉ vì process vẫn chạy không? Cần làm gì nếu không renew được vì mất mạng?

### Bài V — Idempotency

Worker gửi email thành công rồi crash trước khi ghi trạng thái. Lần sau có lock mới nhưng email vẫn có thể bị gửi hai lần. Thiết kế idempotency key/reconciliation cho tình huống này.

### Bài W — Deadlock

A giữ X chờ Y, B giữ Y chờ X. Vẽ wait-for graph và đề xuất lock ordering, timeout, rollback. Vì sao mutex công bằng không tự sửa deadlock này?

### Bài X — Giám sát

Một job liên tiếp bị skip 24 giờ. Thiết kế metrics, logs và alert cho lock duration, busy count, last successful run, owner heartbeat và kết quả nghiệp vụ.

### Bài Y — Thiết kế đa nền tảng

Một hệ có cron Linux, Windows Task Scheduler và nhiều Pods cùng làm việc trên database dùng chung. Thiết kế:

1. Phạm vi resource key chung.
2. Lock local theo host khi có ích.
3. DB invariant hoặc authority phân tán cho side effects chung.
4. Chính sách skip/wait/queue.
5. Ownership token, renew, release, fencing/idempotency.
6. Recovery khi crash, mất mạng hoặc stale marker.
7. Kiểm tra ACL, secrets, logs, alert.
8. Concurrency test và rollback.

Giải thích vì sao ba cơ chế local riêng lẻ **không thể tạo bảo đảm duy nhất toàn cụm**.

**Kết quả cần đạt:** người học phân biệt được **khóa thật, lock file, PID file và marker**, hiểu sự khác nhau giữa file lock kernel `flock`, atomic `mkdir`, Windows named mutex và coordination qua scheduler/database; nắm scope, ownership, crash/lease expiry, token/fencing và idempotency; biết dùng Bash, Python, PowerShell/CMD, cron/systemd/Kubernetes một cách có kiểm soát, giữ vùng khóa bao trọn side effects, báo lỗi chính xác và tránh chạy chồng mà không cấp quyền hoặc xóa dữ liệu bừa bãi.
