# Tạo tệp tạm an toàn và tránh đụng độ tên

## 1. Vì sao “chỉ là tệp tạm” cũng là vấn đề bảo mật?

Một script cần lưu kết quả trung gian thường viết đơn giản:

```bash
# MẪU KHÔNG AN TOÀN — không dùng trong chương trình thật:
# echo 'report data' > /tmp/report.txt
# converter --input /tmp/report.txt
# rm /tmp/report.txt
```

Trên máy nhiều người dùng, nhiều job CI hoặc nhiều tiến trình cùng chạy, `/tmp/report.txt` là một tên dễ đoán. Tên ấy có thể **đã tồn tại**, thuộc người khác, là symbolic link hoặc chứa dữ liệu cũ. Hai lần chạy đồng thời còn có thể ghi đè kết quả của nhau. Nếu script chạy với quyền cao, tác hại có thể vượt xa việc tạo sai một báo cáo.

Bài **“Tạo tệp tạm an toàn và tránh đụng độ tên”** thuộc chương **Bảo mật**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong phạm vi học về shell, quoting, đường dẫn, biến môi trường, luồng vào/ra, pipeline, mã thoát và tự động hóa Bash–PowerShell, chúng ta sẽ xây quy tắc tạo, sử dụng và dọn tài nguyên tạm **có kiểm soát**, không phụ thuộc vào một tên cố định hay vào sự may mắn.

Các đoạn code có cảnh báo *không an toàn* chỉ dùng để phân tích; không thực thi chúng với dữ liệu thực. Bài thực hành về sau dùng không gian riêng, không yêu cầu quyền quản trị.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chọn tên** với **tạo đối tượng trên filesystem**.
2. Giải thích rủi ro collision, TOCTOU, symbolic link, hard link và quyền ghi trên thư mục cha.
3. Hiểu yêu cầu **độc quyền khi tạo** (exclusive/atomic creation), không chỉ tên ngẫu nhiên.
4. Sử dụng `mktemp`/`mktemp -d` trên những hệ phù hợp và kiểm tra quyền.
5. Viết Bash cleanup với `trap`, lưu mã thoát và tránh xóa quá phạm vi.
6. Dùng .NET/PowerShell `GetTempFileName`, `FileMode.CreateNew` và `try/finally` đúng ý nghĩa.
7. Dùng Python `tempfile`/`mkstemp`/`TemporaryDirectory`, quản lý handles và thời điểm cleanup.
8. Chọn nơi đặt temp theo lifecycle: filesystem, container, CI, service, shared volume.
9. Phân biệt staging tạm, kết quả đã publish và durability khi cần lưu bền.
10. Kiểm thử input có spaces, các job đồng thời, lỗi giữa chừng và cleanup failure.

## 3. Tệp tạm có thể chứa những loại dữ liệu nào?

| Nội dung | Ví dụ | Hậu quả nếu tạo hoặc dọn sai |
|---|---|---|
| Dữ liệu xử lý trung gian | CSV, JSON, ảnh đã chuyển đổi | Lẫn kết quả nhiều job, mất dữ liệu |
| Cấu hình sinh động | File options cho CLI | Bị thay trước khi tool mở, dùng config giả |
| Dữ liệu nhạy cảm | Tokens, bản sao tài liệu khách hàng | Lộ thông tin qua permissions/log/backup |
| Log hoặc diagnostics | stderr snapshot | Lộ đường dẫn, secrets hoặc bị ghi đè |
| Lock/pid marker | File để điều phối worker | Collision, stale lock hoặc chiếm khóa sai |
| Artifact staging | File sẽ rename thành output cuối | Publish file chưa đủ dữ liệu |
| Named pipe/socket | Endpoint giao tiếp cục bộ | Bị process khác chiếm tên/đọc dữ liệu |

Một “temp” không đồng nghĩa **không cần bảo vệ**. File có thể chứa nội dung nhạy cảm hơn output cuối, bởi nó có dữ liệu thô chưa được lọc.

## 4. Ba thuộc tính khác nhau: uniqueness, security và durability

- **Uniqueness (ít đụng tên):** hạn chế hai job chọn cùng một tên.
- **Security (không bị chiếm/đổi đối tượng):** caller có quyền phù hợp và việc tạo thật được thực hiện **atomically/exclusively** trên filesystem đích.
- **Durability (lưu bền):** dữ liệu còn tồn tại sau lỗi, reboot, container bị thay hoặc crash; có quy tắc commit/flush/fsync/backup phù hợp.

Một tên khó đoán có thể giảm xác suất collision nhưng không bảo đảm attacker không thể quan sát/chặn. Một file được tạo an toàn có thể bị xóa sau CI job. Một file nằm trên persistent volume có thể được tạo bằng cách mất an toàn. **Không thay thế ba mục tiêu bằng một thuộc tính.**

## 5. Threat model: ai có thể gây đụng tên?

Xác định đối tượng cạnh tranh:

1. **Hai lần chạy cùng script** trong một pipeline.
2. **Hai người dùng trên một máy** sử dụng chung temp directory.
3. **Một child hoặc service khác** được cấp quyền ghi vào nơi đó.
4. **Tiến trình không tin cậy** có thể chủ động tạo path hoặc symlink trước script.
5. **Job bị kill/crash** để lại file của lần trước.
6. **Container/process mới** nhìn thấy một shared volume hoặc mount khác.
7. **Filesystem network** có semantics và visibility khác với local filesystem.

Không phải mọi temp path đều đặt trong `/tmp`; một build tool có thể tạo temporary files ngay trong workspace hoặc cache được nhiều worker cùng truy cập. Chính **quyền ghi của thư mục cha** và cách mở file mới quyết định mức rủi ro, không phải tên thư mục trông “nội bộ”.

## 6. Vì sao `$$`, PID, timestamp và counter không đủ?

Một tên kiểu:

```text
/tmp/report.12345
/tmp/report.20261204
/tmp/report.$PID.$COUNTER
```

có thể **ít va chạm hơn** `/tmp/report.txt` nhưng vẫn có vấn đề:

- PID có thể được tái sử dụng; không bảo đảm duy nhất qua thời gian.
- Timestamp có độ phân giải hữu hạn, nhiều job tạo cùng một lúc.
- Counter sống trong process riêng hoặc reset sau restart.
- Tên dễ dự đoán nếu kẻ khác quan sát được PID hoặc lịch chạy.
- **Bước tạo file** vẫn có thể ghi đè path có sẵn nếu dùng chế độ open không an toàn.

Tên ngẫu nhiên có entropy đủ mạnh giúp giảm trùng và đoán, nhưng **không thay** exclusive creation và permission check.

## 7. Time-of-check to time-of-use (TOCTOU)

Một pattern sai:

```text
T1: if not exists("/tmp/my-job.tmp")
T2: other process creates "/tmp/my-job.tmp" or a symlink
T3: script opens "/tmp/my-job.tmp" for writing
```

Kiểm tra `exists` ở T1 không giữ chỗ tên cho T3. Từ lúc kiểm tra đến lúc mở, filesystem có thể đổi. Trong race này, một attacker có quyền ghi thư mục cha có thể khiến script ghi nhầm vào tài nguyên khác; hai job bình thường cũng có thể vô tình cùng chọn một path.

**Giải pháp:** yêu cầu OS/filesystem **tạo file nếu và chỉ nếu tên chưa tồn tại** trong một thao tác, hoặc dùng API tạo directory độc quyền tương đương. Không dùng lặp `while [ -e "$file" ]` rồi `touch "$file"` như cơ chế khóa.

## 8. Atomic/exclusive creation là gì?

Với POSIX file API, ý tưởng thường là mở file bằng các cờ `O_CREAT | O_EXCL` (cùng mode hợp lệ). Khi được hỗ trợ đúng theo contract filesystem, yêu cầu tạo **không ghi đè** một đối tượng đã có cùng tên.

Trên .NET/Windows, `FileMode.CreateNew` yêu cầu tạo mới và báo lỗi nếu path đã tồn tại. Với Python, `tempfile.mkstemp` dùng API tạo file tạm an toàn và trả lại **descriptor đã mở**.

```mermaid
flowchart TD
    A["Chọn thư mục cha đã kiểm soát"] --> B["Yêu cầu tạo file độc quyền"]
    B --> C{"OS tạo thành công?"}
    C -->|"Trùng tên"| D["API chọn tên khác/Retry đúng chính sách"]
    D --> B
    C -->|"Permission/IO lỗi"| E["Báo lỗi, không ghi đè"]
    C -->|"Có"| F["Giữ handle + quyền ownership"]
    F --> G["Ghi/đọc qua handle theo protocol"]
    G --> H["Đóng và cleanup có kiểm soát"]
```

Lưu ý: **atomicity có phạm vi theo OS và filesystem**, không tự bảo đảm tránh mọi lỗi mạng, quota, mất điện hoặc một process khác cùng quyền sửa file đã tạo.

## 9. “Tên chưa tồn tại” khác “handle đã thuộc về mình”

Một lệnh chỉ **trả về chuỗi tên** mà chưa tạo file là chưa giữ quyền sở hữu. Ngược lại, một API trả **file descriptor/FileStream của file vừa được tạo độc quyền** cho phép process ghi trực tiếp, không phải đóng rồi mở lại bằng một filename có thể bị thay.

Lý tưởng cho dữ liệu ngắn hạn:

1. Gọi API tạo temp file có bảo đảm không đụng tên.
2. Giữ file handle trong khi ghi/đọc nếu workflow cho phép.
3. Đóng handle sau khi xong và xử lý kết quả thao tác.
4. Chỉ sau đó xóa file/dir do job sở hữu, không suy ownership từ tên.

Nếu chương trình con **chỉ nhận filename**, có thể phải đóng handle trước khi child mở; cần đặt file trong **private directory** và kiểm soát ai có quyền thay tệp trong khoảng trống đó.

## 10. Symlink và hardlink có thể làm tên file đánh lừa

**Symbolic link** (symlink) là một đối tượng filesystem trỏ tới path khác. Nếu một process có quyền tạo symlink tại tên tạm dự đoán được, script mở file theo chế độ ghi đè có thể bị chuyển hướng.

**Hard link** cho một tên khác cùng đối tượng file trên filesystem hỗ trợ; khả năng tạo hardlink bị OS/permissions/policy giới hạn. Những vấn đề này không thể giải quyết chỉ bằng hàm “normalize string”.

- Tránh mở file có tên do bên khác đặt tại directory shared bằng mode overwrite.
- Khi cần chống symlink traversal, dùng API open/dir-handle và cờ phù hợp OS; `lstat` rồi `open` không tự hết race.
- Không dùng `chmod`/`chown` trên một temp path dự đoán được để “sửa permissions” trước khi xác minh đối tượng.
- Trên Windows, còn có **reparse points/junctions** và ACL; không chỉ mỗi symlink POSIX.

Trong tài liệu này, ta ưu tiên sử dụng **API thư viện tạo temp đúng cách** và **private workspace** để giảm nhu cầu tự viết logic cạnh tranh tinh vi.

## 11. Thư mục cha quan trọng như tên file

Ngay cả tên file được tạo an toàn, dữ liệu vẫn nguy hiểm nếu directory chứa nó:

- Có quyền ghi bởi user/process không tin cậy.
- Là symlink hoặc path có component bị thay ngoài ý muốn.
- Nằm trên network/share có rules khác dự kiến.
- Có chính sách backup/snapshot/logging không phù hợp với bí mật.
- Là volume sẽ bị xóa trong khi job cần output bền.

Trên Unix, một directory thường có quyền `0700` cho workspace riêng của job; file chứa bí mật có thể dùng mode `0600`, chịu ảnh hưởng `umask`. Trên Windows, cần ACL của directory/identity. Một thư mục dùng chung như `/tmp` thường có sticky bit trên Unix để hạn chế unlink của người không phải chủ, nhưng **sticky bit không thay thế việc chọn tên an toàn và exclusive create**.

## 12. Quy trình tạo tài nguyên tạm có trách nhiệm rõ

```text
Xác định identity và dữ liệu
  → chọn temp root theo OS/policy
  → validate root, permissions, dung lượng và lifecycle
  → atomic create một workspace/file tên không đoán trước
  → dùng handle và/hoặc workspace riêng
  → chạy tool/child với path đã quote và quyền phù hợp
  → xác minh kết quả/exit code
  → publish output bền nếu cần
  → cleanup chỉ các đối tượng do job sở hữu
```

Các bước kiểm tra trước chỉ làm lỗi dễ hiểu; **filesystem có thể thay đổi** trong khi chạy, nên mỗi thao tác I/O vẫn phải kiểm tra return value/exception. Cleanup phải có phương án cho lỗi giữa chừng và cho tình huống process bị kill không kịp chạy handler.

## 13. Bash/Unix: `mktemp` khác `touch` ở đâu?

Với nhiều triển khai GNU/BSD/BusyBox phổ biến, `mktemp` tạo **tệp mới** với tên được chọn để hạn chế trùng và thao tác tạo file an toàn hơn việc tự đặt tên cố định:

```bash
# Minh họa trên shell có mktemp, không chạy trong bài tự động:
tmp_file="$(mktemp)" || exit 1
printf 'created=%s\n' "$tmp_file"
rm -f -- "$tmp_file" || exit 1
```

Điểm cốt lõi là **`mktemp` tạo đối tượng thực**, không chỉ trả một chuỗi. Đối với script cần sử dụng thư mục riêng, `mktemp -d` thường tiện hơn vì những file con do job tạo được chứa trong không gian có quyền hạn chế.

Cần kiểm tra `mktemp` của **đúng hệ**: GNU, BSD và BusyBox có các options/template rules khác nhau. `mktemp` **không phải tiện ích được bảo đảm trong mọi môi trường POSIX sh tối giản**, nên script portable phải khai báo dependency hoặc dùng API runtime thay thế.

## 14. Bash: tạo một workspace tạm thay vì nhiều tên file đoán được

Trên những Unix environments hỗ trợ cú pháp template phù hợp:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

tmp_root="${TMPDIR:-/tmp}"
[[ "$tmp_root" = /* && -d "$tmp_root" ]] || {
    printf 'TMPDIR must be an existing absolute directory\n' >&2
    exit 2
}

workspace="$(mktemp -d "${tmp_root%/}/lesson.XXXXXXXX")" || exit 1
trap 'rmdir -- "$workspace"' EXIT
printf 'Created a private workspace: %s\n' "$workspace"

# Ví dụ chỉ tạo thư mục rỗng; EXIT trap sẽ cố dọn chính thư mục ấy.
```

`mktemp -d` cố tạo **một directory mới với tên không đụng** theo contract công cụ. File con sau đó có thể dùng tên cố định như `input.json` hoặc `output.txt` **trong workspace riêng**, miễn directory thật sự không bị người khác sửa tùy ý.

`umask 077` giảm quyền mặc định của file mới tạo theo POSIX mode bits; các triển khai `mktemp` thường tự đặt quyền hạn chế, nhưng không nên suy điều đó thay cho kiểm tra policy/ACL trên filesystem khác. Trên môi trường cần cross-platform hoặc shared/network FS, hãy xác minh semantics của `mktemp` thực tế.

## 15. Ý nghĩa `umask`, mode 0600 và mode 0700

Trên Unix, `umask` ảnh hưởng mode được yêu cầu lúc tạo mới. Ví dụ `umask 077` thường khiến một regular file được yêu cầu mode `0666` trở thành `0600`, và directory được yêu cầu mode `0777` thành `0700`.

| Mode thường dùng | Ý nghĩa | Lưu ý |
|---|---|---|
| `0600` | Chủ sở hữu được đọc/ghi file | Không chứng minh file không bị backup/snapshot |
| `0700` | Chủ sở hữu được đi vào/đọc/ghi directory | Còn phụ thuộc ACL, mount và OS |
| `0644` | File có thể đọc bởi người khác theo POSIX bits | Thường không phù hợp chứa secret |
| `0777` | Mở nhiều quyền theo POSIX bits | Không nên dùng để “sửa” temp permission lỗi |

`umask` không phải environment variable; nó là process attribute được child thường kế thừa. Đặt `umask 077` trong scope job hoặc subshell khi xử lý dữ liệu nhạy cảm, không tự thay toàn bộ môi trường người dùng.

Trên Windows NTFS, quyền chủ yếu dựa vào **ACL**, không thể mô phỏng hoàn chỉnh chỉ bằng cách nhìn mode bits từ WSL hoặc một shell giả lập.

## 16. Bash: mẫu hoàn chỉnh tạo, sử dụng và dọn workspace

Ví dụ dành cho Bash cùng `mktemp`, `rm`, `rmdir` thông dụng. Tất cả ghi/xóa chỉ xảy ra trong **directory ngẫu nhiên do script vừa tạo**:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

tmp_root="${TMPDIR:-/tmp}"
if [[ "$tmp_root" != /* || ! -d "$tmp_root" ||
      ! -w "$tmp_root" || ! -x "$tmp_root" ]]; then
    printf 'Invalid/inaccessible absolute temp root\n' >&2
    exit 2
fi

workdir="$(mktemp -d "${tmp_root%/}/lesson.XXXXXXXX")" || exit 1

cleanup() {
    local code=$?
    trap - EXIT

    if ! rm -f -- "$workdir/data.txt"; then
        printf 'Unable to remove temporary file\n' >&2
        if (( code == 0 )); then code=1; fi
    fi
    if ! rmdir -- "$workdir"; then
        printf 'Unable to remove temporary workspace\n' >&2
        if (( code == 0 )); then code=1; fi
    fi
    exit "$code"
}
trap cleanup EXIT

printf 'test payload\n' > "$workdir/data.txt"
printf 'Read back: '
cat -- "$workdir/data.txt"
```

**Điểm quan trọng:**

- Workspace được tạo trước khi đăng ký cleanup; script đặt trap ngay sau thành công để giảm khoảng trống.
- Mọi đường dẫn được quote và file con có tên **chỉ bên trong directory riêng**.
- `rm -f` chỉ nhận path file xác định; `rmdir` chỉ xóa directory nếu trống, **không có `rm -rf` trên temp root**.
- Handler giữ exit status gốc. Nếu tác vụ chính thành công nhưng cleanup lỗi, mã trả về được chuyển thành nonzero; nếu tác vụ chính đã lỗi, không bị cleanup ghi đè thành success.
- `trap EXIT` không bảo đảm chạy sau `SIGKILL`/mất điện và không thay một chính sách garbage collection cho job bị crash.
- Path và quyền có thể thay trong lúc chạy; không nâng quyền khi `rmdir` báo lỗi.

Ví dụ không yêu cầu ghi vào `/tmp` hệ thống ngoài directory của chính nó, không cần mạng hoặc quyền admin.

## 17. `trap EXIT` không thay thế mọi signal-handling policy

Với Bash, `trap '...' EXIT` được dùng để cleanup khi shell thoát theo những đường được hỗ trợ. Nhưng:

1. `SIGKILL` không thể bị bắt, chặn hoặc xử lý bởi trap.
2. Power loss, kernel crash hoặc hỏng filesystem cũng không chạy cleanup script.
3. `SIGTERM`/`SIGINT` có thể đòi logic thoát có chủ đích tùy job.
4. Khi một command/blocking child đang chạy, thời điểm trap signal được thực thi có thể bị trì hoãn.
5. Script được **source** thay vì chạy riêng có thể làm trap và shell state của caller bị thay đổi.

Nếu workflow cần xử lý TERM/INT tường minh, một ví dụ Bash là:

```bash
# Chỉ bổ sung vào SCRIPT RIÊNG đã có trap cleanup EXIT:
# trap 'exit 130' INT
# trap 'exit 143' TERM
```

Các status 130/143 thể hiện quy ước `128 + signal number` phổ biến trên Unix; đây **không là universal exit-code contract** của mọi scheduler. Với background workers/child processes, còn cần quản lý tiến trình con, session/process group và thời điểm stop theo API.

## 18. Preserve mã thoát: đừng làm “dọn xong” che mất lỗi gốc

Mẫu thiếu an toàn về độ tin cậy:

```bash
# KHÔNG áp dụng kiểu cleanup vô điều kiện này:
# do_work
# rm -f "$tmp"
# echo "done"
```

Khi `do_work` lỗi, một lệnh `echo` sau đó có thể làm script trả status 0 nếu không xử lý lỗi. Một cleanup command thất bại cũng có thể vô tình che mất status gốc.

Nguyên tắc:

- Chụp status **ngay** sau hành động cần theo dõi (`rc=$?`).
- Không dùng `if ! do_work; then rc=$?` nếu muốn giữ status thật: `!` đảo giá trị thành công/thất bại.
- Cleanup failure có policy riêng; nếu tác vụ chính thành công mà dọn thất bại, nên báo rõ thay vì tuyên bố job hoàn toàn sạch.
- Với pipeline, chú ý `pipefail` và status của từng command khi cần.
- Không chèn `exit 0` vào mọi đường thoát chỉ để script “đẹp” trên CI.

Thông báo lỗi cần in trên stderr, không trộn vào stdout nếu stdout là data pipeline.

## 19. Tránh `rm -rf "$TMPDIR"` và biến path không kiểm tra

Một biểu thức vô cùng rủi ro:

```bash
# MẪU NGUY HIỂM — TUYỆT ĐỐI KHÔNG THỰC THI:
# rm -rf "$TMPDIR"
```

`TMPDIR` thường là **temp root dùng chung**, không phải workspace thuộc một lần chạy. Nếu biến rỗng, sai đường dẫn hoặc được cấu hình về location nhạy cảm, xóa đệ quy có thể phá hủy tài sản của nhiều job.

Khi cleanup, hãy giữ **đúng path từ kết quả atomic create** của lần chạy, kiểm tra nó đã được tạo thành công, ghi lại ownership scope và xóa các entries do job tạo. Có thể tránh `rm -rf` bằng xóa những file đã biết rồi `rmdir`; nếu job tạo cả cây phức tạp, cần một cleanup policy đã kiểm tra ranh giới và symlink, chứ không ghép tên đường dẫn rồi xóa mù.

Không dùng `chmod -R 777` để “làm cleanup dễ hơn”: đó là mở quyền và phá ACL/policy.

## 20. `mktemp -u` không an toàn để dành trước tên

Nhiều `mktemp` có tùy chọn `-u`/`--dry-run` tương đương “chỉ in tên”. Đây **không tạo file/directory và không giữ độc quyền tên**:

```bash
# KHÔNG dùng mẫu race-prone này:
# tmp_name="$(mktemp -u)"
# printf '%s\n' "payload" > "$tmp_name"
```

Giữa hai lệnh, tiến trình khác có thể tạo file/symlink đúng tên đó. Dù tên khó đoán, **race condition vẫn tồn tại**.

Dùng `mktemp` (tạo file) hoặc `mktemp -d` (tạo directory), rồi giữ tài nguyên được cấp. Trong ngôn ngữ lập trình, dùng `mkstemp`/exclusive-create API thay cho `tempfile.mktemp` hoặc `GetRandomFileName` đứng một mình.

## 21. `mkdir` độc quyền có thể dùng cho khóa, nhưng đừng nhầm `mkdir -p`

Trên nhiều filesystem, một lần `mkdir path` tạo mới sẽ thất bại nếu directory **đã tồn tại**. Điều này có thể dùng như một operation giữ tên/lock theo contract phù hợp:

```bash
# Ví dụ mô tả với path nằm trong private workspace:
if mkdir -- "$workdir/reservation"; then
    printf 'This process created reservation\n'
else
    printf 'Name already exists or directory creation failed\n' >&2
fi
```

Nhưng `mkdir -p` thường báo thành công khi directory đã tồn tại, **không chứng minh process vừa độc quyền tạo nó**. Trên network filesystem, distributed locking có thể có semantics/caching khác; `mkdir` không tự cung cấp robust ownership lease hoặc stale-lock recovery.

Trong bài này, mục tiêu là **temp workspace riêng**, không tự biến mọi temp directory thành khóa liên tiến trình. Nếu cần lock, hãy thiết kế stale-state, crash recovery và fairness riêng.

## 22. Tên cố định bên trong private directory có thể chấp nhận được

Hai mô hình khác nhau:

```text
Không nên:
  shared /tmp/report.json
  shared /tmp/input.txt

Thường tốt hơn:
  /tmp/job.A7f3Xz9Q/input.txt
  /tmp/job.A7f3Xz9Q/report.json
```

Ở mô hình sau, `input.txt` và `report.json` vẫn là tên cố định nhưng directory của **mỗi job** được tạo mới, quyền hạn chế và không dùng lại. Điều này giúp các tools chỉ nhận filenames hoạt động mà không phải quản lý nhiều random paths.

Tuy nhiên, nếu trong cùng workspace có **nhiều tasks song song**, chúng vẫn có thể đụng tên. Với concurrency ở cấp tasks, cần subdirectory/files riêng hoặc một protocol locking/atomic create tương ứng.

## 23. Đừng sao chép temp path từ log rồi sử dụng lại như một khóa bảo mật

Path ngẫu nhiên không phải credential, token hoặc secret authentication. Một attacker cùng quyền file có thể quan sát open handles, directory entries hoặc process arguments; logs còn có thể để lộ tên.

**Phân biệt:** tên ngẫu nhiên làm giảm xác suất collision, quyền directory/ACL kiểm soát ai truy cập và handle từ exclusive creation gắn process với tài nguyên đã tạo. Không dùng filename làm bằng chứng “ai biết tên thì được phép”.

Không log dữ liệu temp chứa secrets hoặc path nhạy cảm ở mức độ không cần thiết. Việc chuyển temp path qua command-line arguments còn có thể lộ path trong process metadata; kiểm soát theo threat model.

## 24. Tính di động của `mktemp`: đừng đoán mọi implementation giống nhau

GNU `mktemp`, BSD/macOS `mktemp` và một số BusyBox utilities có cùng mục đích nhưng khác:

- Cách chọn temp root: `TMPDIR`, `-p`, `-t` và template tuyệt đối.
- Số lượng/vị trí ký tự `X` trong template và xử lý suffix.
- Cách thông báo lỗi, exit code, option availability.
- Hành vi trên filesystem/mount lạ hoặc directory không ghi được.

Mẫu `mktemp -d "/path/to/tmp/job.XXXXXXXX"` phổ biến nhưng chỉ dùng khi **implementation đích** hỗ trợ. `mktemp` không phải một tiện ích bảo đảm sẵn có ở mọi POSIX sh tối giản. Trong CI, pin image/toolchain hoặc kiểm tra khả năng trước khi tác động dữ liệu.

**Không bỏ qua status**: nếu tạo temp thất bại, biến filename có thể rỗng; các bước sử dụng/cleanup path rỗng sẽ đặc biệt nguy hiểm.

## 25. Bash `noclobber` hữu ích nhưng không thay `mktemp`

`set -C`/`set -o noclobber` trong Bash và một số shells hạn chế nhiều redirections `>` ghi đè regular file đã có:

```bash
(
    set -C
    # Chỉ trong subshell này, > có behavior noclobber phù hợp.
)
```

Nhưng `noclobber` không tự tạo tên có entropy, private directory, permission policy, resource ownership hoặc cleanup. Nó cũng chỉ kiểm soát shell redirection, **không phải mọi API của child executable**.

Khi cần tạo temp file an toàn, ưu tiên `mktemp` hoặc OS/runtime exclusive-create API. Không tự tạo vòng lặp “nếu tên chưa tồn tại thì touch” rồi gọi đó là chống race.

## 26. Redirection `>` vẫn có nguy cơ truncate

```bash
# KHÔNG dùng tên đoán được cho file nhạy cảm:
# printf 'secret\n' > /tmp/job-output.txt
```

`>` thông thường có thể tạo file hoặc **truncate file đã tồn tại** theo shell option/permissions. `> "$path"` giúp giữ một path argument chứa spaces nhưng **không đổi chế độ mở file** hay bảo đảm exclusive creation.

Sử dụng `mktemp`, private workspace, hoặc file descriptor/handle cấp bởi API tạo độc quyền. Một filename đã được quote đúng nhưng nằm trong directory không tin cậy vẫn có thể bị thay thế trước lúc mở.

## 27. Khi chương trình con chỉ chấp nhận filename

Một số tools yêu cầu `--input-file PATH` hay `--config PATH` thay vì stdin. Workflow hợp lý:

1. Tạo **private workspace** bằng API an toàn.
2. Tạo file input mới bên trong, quyền hạn chế.
3. Ghi/flush/đóng file theo protocol của chương trình.
4. Gọi tool với filename thành **một argument**, không ghép shell source.
5. Thu stdout/stderr và kiểm tra status.
6. Cleanup khi không còn process nào giữ file mở.

```bash
# Minh họa trong một script đã tạo $workdir an toàn:
# printf '%s\n' 'validated-input' > "$workdir/input.txt"
# /trusted/bin/converter --input-file "$workdir/input.txt"
```

Nếu nhiều tasks trong cùng workspace chạy song song, cần tách subdirectory/file cho mỗi task; directory riêng **theo job** không tự chia riêng ở cấp từng worker.

## 28. `TMPDIR`, `TEMP` và temp roots là đầu vào cần kiểm tra

`TMPDIR`, `TMP`, `TEMP` hoặc cấu hình temp của runtime có thể do user, launcher, CI/service cung cấp. Job có quyền cao không nên tin một path do môi trường không kiểm soát chỉ vì API gọi nó là “temporary”.

Kiểm tra:

- Path absolute, directory tồn tại, không dẫn tới vùng dữ liệu ngoài policy.
- Chủ sở hữu/ACL và quyền của thư mục cha, symlink/reparse points.
- Mount, quota, network filesystem, container namespace và backup policy.
- Identity của process hiện tại.
- Ai khác có thể quan sát, sửa hoặc xóa entries trong temp workspace.

**Không chạy `chmod 777` trên temp root** để “sửa” lỗi permission. Với service đặc quyền, chọn temp root/private directory theo chính sách triển khai và dùng exclusive-create API.

## 29. PowerShell: `[IO.Path]::GetTempPath()` chọn nơi, chưa tạo file

```powershell
$root = [System.IO.Path]::GetTempPath()
Write-Output "Temp root selected by runtime: $root"
```

Phương thức này trả đường dẫn temp root theo OS/runtime, nhưng **không tạo tệp**, không khẳng định mọi caller có quyền ghi, không tự xác minh ACL hoặc bảo vệ trước actor có quyền trong directory ấy.

Không tự nối `report.tmp` cố định vào `$root` rồi ghi đè. Với dữ liệu nhạy cảm, cần kiểm tra chính sách temp root và dùng API tạo thực/exclusive cùng quyền phù hợp.

## 30. PowerShell/.NET `GetTempFileName()` tạo file thật

`System.IO.Path.GetTempFileName()` trả đường dẫn một **tệp vừa tạo**, khác `GetRandomFileName()` chỉ trả một chuỗi:

```powershell
$tempFile = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($tempFile, 'lab data')
    Write-Output "Temporary file: $tempFile"
}
finally {
    if (Test-Path -LiteralPath $tempFile -PathType Leaf) {
        Remove-Item -LiteralPath $tempFile -Force -ErrorAction Stop
    }
}
```

Bài thử chỉ tạo một file do runtime chọn rồi xóa đúng file ấy, không cần quản trị viên. Nhưng:

- Trên một số .NET Framework/OS versions cũ, cách đặt tên/giới hạn số file temp khác; kiểm tra runtime đích.
- `WriteAllText` **mở lại bằng path** sau khi API tạo file đã đóng handle; với directory có actor không tin cậy, khoảng thời gian ấy cần được bảo vệ bằng ACL/private workspace.
- `Test-Path` không là kiểm tra ownership chống TOCTOU; chỉ là một kiểm tra thuận tiện trong demo có directory được tin cậy.
- Nếu cleanup lỗi, `finally` có thể tạo exception mới; trong ứng dụng thật cần policy giữ lỗi gốc và báo cleanup thất bại riêng.

## 31. PowerShell `New-TemporaryFile`: kiểm tra phiên bản/cmdlet trước khi gọi

Một số phiên bản PowerShell có cmdlet `New-TemporaryFile`, dùng để tạo file thực trong temporary directory:

```powershell
if (Get-Command New-TemporaryFile -ErrorAction SilentlyContinue) {
    Write-Output 'New-TemporaryFile is available'
}
else {
    Write-Output 'Use a supported .NET temp-file creation API'
}
```

Có command trong session không tự bảo đảm file permission phù hợp mọi secret. Với automation cần chạy Windows PowerShell 5.1 và PowerShell 7+, hãy kiểm tra feature availability/version/OS, không dựa vào interactive profile đã nạp sẵn cmdlet.

Nếu dùng `New-TemporaryFile`, **caller vẫn chịu trách nhiệm dọn file** khi hết sử dụng.

## 32. `GetRandomFileName()` chỉ đặt tên, không giữ chỗ

```powershell
$name = [System.IO.Path]::GetRandomFileName()
Write-Output "Candidate name (not created): $name"
```

`GetRandomFileName()` thường trả một tên khó đụng, nhưng không mở file hay tạo directory. Mẫu:

```powershell
# MẪU RACE-PRONE — KHÔNG CHẠY CHO SECRET:
# $path = Join-Path $env:TEMP ([IO.Path]::GetRandomFileName())
# if (-not (Test-Path $path)) { Set-Content $path 'secret' }
```

vẫn có TOCTOU. **Chọn tên** và **giành quyền tạo** là hai bước khác nhau; cần `FileMode.CreateNew` hoặc API temp-create phù hợp để kết hợp kiểm tra không tồn tại với tạo mới trong một operation.

## 33. PowerShell/.NET: `FileMode.CreateNew` tạo file độc quyền

Mẫu an toàn về **tránh ghi đè tên** cho một file ngắn hạn; chỉ chạy trong temp root được phép và kiểm soát ACL:

```powershell
$root = [System.IO.Path]::GetTempPath()
$name = 'lesson-' + [guid]::NewGuid().ToString('N') + '.tmp'
$path = [System.IO.Path]::Combine($root, $name)

$stream = $null
try {
    $stream = [System.IO.FileStream]::new(
        $path,
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::ReadWrite,
        [System.IO.FileShare]::None
    )

    $bytes = [System.Text.Encoding]::UTF8.GetBytes("hello`n")
    $stream.Write($bytes, 0, $bytes.Length)
}
finally {
    if ($null -ne $stream) { $stream.Dispose() }
    if ($null -ne $stream -and (Test-Path -LiteralPath $path)) {
        Remove-Item -LiteralPath $path -Force -ErrorAction Stop
    }
}
```

`FileMode.CreateNew` yêu cầu tên chưa tồn tại và **không truncate file đang có**. GUID làm collision hiếm; **bảo đảm chính nằm ở exclusive create**, không ở việc attacker không đoán nổi GUID. `FileShare.None` hạn chế những kiểu mở đồng thời trong sharing model của OS/runtime khi stream còn mở; nó **không phải ACL hoặc distributed lock**.

Đây là demo tạo/đóng/xóa file; trong môi trường có attacker được quyền thay path trong temp root, cần **private directory/secure handle-based cleanup** thay vì kiểm tra `Test-Path` rồi xóa bằng tên. Với .NET Framework cũ, constructor/API và permissions cụ thể phải được kiểm tra tương thích PowerShell host.

## 34. PowerShell: `New-Item -ItemType Directory` không phải reservation phổ quát

`New-Item -ItemType Directory` có behavior theo provider/filesystem và tùy `-Force`. Ví dụ cấu trúc khi dùng một private root đã kiểm soát:

```powershell
# $candidate = Join-Path $PrivateRoot ("job-" + [guid]::NewGuid().ToString('N'))
# New-Item -ItemType Directory -Path $candidate -ErrorAction Stop
```

Không dùng `New-Item -Force` hay `[IO.Directory]::CreateDirectory()` rồi mặc định một lần chạy đã **độc quyền đặt directory name**. `CreateDirectory()` có thể trả lại directory tồn tại sẵn.

Nếu yêu cầu thật sự là reservation chống đối thủ chủ động, cần hiểu atomicity của API filesystem và xử lý collision, ACL/symlink. Trong nhiều workflow PowerShell, tạo một temp file bằng `FileMode.CreateNew` hoặc API hỗ trợ exclusive create là rõ ràng hơn.

## 35. PowerShell `try/finally` bảo vệ cleanup, nhưng không thay ownership

Một quy trình điển hình:

1. Nhận **handle** file đã được tạo; không chỉ lưu một path chưa kiểm tra.
2. Đặt mọi xử lý dữ liệu vào `try`.
3. Dùng `finally` để `Dispose` handles và xóa những files của lần chạy này.
4. Khi dùng PowerShell cmdlets, chọn `-LiteralPath` với tên chứa wildcard characters.
5. Dùng `-ErrorAction Stop` khi một non-terminating error phải làm dừng workflow.
6. Phân biệt main-operation exception với cleanup exception; không che mất lỗi gốc.
7. Chấp nhận rằng `finally` không chạy khi process bị force-kill hoặc OS crash.

```powershell
# Khung minh họa, không phải lệnh có sẵn:
# $stream = $null
# try { $stream = Open-ExclusiveTempFile; ... }
# finally {
#   if ($null -ne $stream) { $stream.Dispose() }
#   # Xóa đúng $ownedPath theo policy sở hữu
# }
```

Khi một process child còn sử dụng file, trên Windows xóa file có thể thất bại vì file-sharing rules; trên POSIX unlink có thể xóa tên nhưng handle còn sống. Thiết kế cleanup phải biết **thời điểm child đã hoàn tất**, không xóa ngay khi parent vừa gửi đường dẫn.

## 36. Windows ACL và quyền temp khác POSIX mode bits

Trên Windows, tệp tạm nằm trong directory có NTFS ACL và có thể có inherited permissions. `FileMode.CreateNew` giải quyết **collision**, không tự đặt ACL riêng thích hợp mọi loại dữ liệu.

Khi lưu dữ liệu nhạy cảm, cần đánh giá:

- Quyền đọc/ghi của account đang chạy và những account có thể truy cập temp root.
- ACL kế thừa từ directory cha.
- Volume, user profile, roaming/temp cleanup và backup policy.
- Antivirus/indexing/telemetry hoặc diagnostic tooling trong môi trường được quản lý.
- Các child processes/service accounts cần thật sự đọc file hay không.

Không áp `Everyone:FullControl` để “sửa” lỗi temp file. Nếu cần một container service chạy bằng user khác, cấp quyền tối thiểu theo policy và kiểm tra trên đúng Windows/Linux runtime.

## 37. Python `tempfile` là lựa chọn mặc định thay vì tự ghép `/tmp`

Python có thư viện chuẩn `tempfile` để tạo tài nguyên tạm theo cách an toàn hơn tự sinh tên:

| API | Trả về | Phù hợp với |
|---|---|---|
| `TemporaryFile()` | File object tạm; tên trên filesystem không phải lúc nào cũng dùng được | Xử lý không cần chia sẻ path |
| `NamedTemporaryFile()` | File object có `name` | Tool cần file có tên, nhưng kiểm tra reopening/Windows |
| `TemporaryDirectory()` | Path private directory qua context manager | Nhiều file con/child tools |
| `mkstemp()` | `(fd, path)` từ atomic create | Quản lý descriptor và cleanup thủ công |
| `mkdtemp()` | Path directory đã được tạo mới | Quản lý vòng đời directory thủ công |
| `gettempdir()` | Path thư mục root | Chỉ chọn nơi; **không tạo file** |
| `mktemp()` | Chỉ candidate path | **Không dùng** cho dữ liệu nhạy cảm/atomic create |

Không có API nào tự thực hiện encryption, backup, quotas, dọn orphan sau power loss hay cấp quyền phù hợp cho mọi child. Phải hiểu **lifecycle/identity và temp root** theo deployment.

## 38. Python: `TemporaryDirectory` cho workflow có nhiều tệp

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="lesson-") as root:
    workspace = Path(root)
    data_file = workspace / "input.txt"
    data_file.write_text("temporary payload\n", encoding="utf-8")

    received = data_file.read_text(encoding="utf-8")
    assert received == "temporary payload\n"
    print("Input file created and read within private workspace")

# Khi rời context, Python cố cleanup directory và contents.
```

Đây là demo tự chứa, không đụng tới project files. `TemporaryDirectory` cấp một workspace riêng và cố xóa khi kết thúc context. Trên Windows, một child còn giữ handle có thể khiến cleanup thất bại tùy sharing rules; `TemporaryDirectory` không chạy cleanup nếu process bị kill không kiểm soát.

**Không đưa toàn bộ workspace do user chưa tin cậy có thể sửa vào một routine xóa đệ quy** rồi khẳng định an toàn. Nếu untrusted process có quyền tạo/reparse entries bên trong, cần threat model cho cleanup.

## 39. Python `mkstemp`: descriptor được trả ngay sau khi tạo

Nếu cần quản lý file descriptor thủ công:

```python
import os
import tempfile

fd, path = tempfile.mkstemp(prefix="lesson-", suffix=".txt")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        fd = -1  # fdopen đã nhận trách nhiệm đóng descriptor
        handle.write("hello from mkstemp\n")
        handle.flush()

    with open(path, "r", encoding="utf-8") as handle:
        print(handle.read().strip())
finally:
    if fd >= 0:
        os.close(fd)
    os.unlink(path)
```

`mkstemp` cấp **fd và path của một file vừa tạo bằng cơ chế atomic/exclusive**, giảm rủi ro ghi đè một filename đã tồn tại. Chuyển fd qua `os.fdopen` cho phép ghi mà không phải mở lại path trước tiên.

Ví dụ **mở lại path để đọc**, phù hợp demo trong một temp root có quyền kiểm soát; đối với môi trường đối kháng, dùng private directory và giữ handle, hoặc các API path-safe phù hợp. `os.unlink(path)` có thể báo lỗi nếu file đã biến mất hoặc đang bị giữ bởi child trên Windows; triển khai thật phải quyết định policy cleanup và giữ lỗi gốc.

## 40. Python `NamedTemporaryFile` và khác biệt reopening trên Windows

`NamedTemporaryFile` trả một file object cùng một `name` do hệ thống tạo:

```python
import tempfile

with tempfile.NamedTemporaryFile(
    mode="w+t",
    encoding="utf-8",
    prefix="lesson-",
) as handle:
    handle.write("temporary text\n")
    handle.flush()
    print("Temporary file has a name:", handle.name)
```

Trên Unix, một file đã mở thường có thể được mở thêm qua name nếu quyền cho phép; trên Windows, việc mở thêm hoặc xóa file khi handle còn mở có thể bị **file-sharing/delete-sharing rules** chặn. Python versions cũng có khác biệt options như `delete_on_close` ở các phiên bản mới hơn.

Nếu child chỉ nhận pathname, thiết kế trình tự mở/đóng/reopen cho đúng OS; không dùng mặc định `NamedTemporaryFile` như cam kết có thể mở lại bởi mọi Windows executable. Khi cần file tồn tại trong suốt child invocation, quản lý thời điểm xóa và ownership rõ ràng.

## 41. Python `tempfile.mktemp` chỉ trả tên và không nên dùng

`tempfile.mktemp()` là ví dụ điển hình của check/generate-name **không giữ chỗ**. Giữa lúc API trả path và lúc caller tạo file thật, một actor khác có thể đặt file hoặc symlink.

```python
# MẪU KHÔNG AN TOÀN — KHÔNG CHẠY:
# import tempfile
# path = tempfile.mktemp()
# with open(path, "w") as f:
#     f.write("secret")
```

Thay bằng `tempfile.mkstemp`, `NamedTemporaryFile`, `TemporaryDirectory` hoặc `TemporaryFile`, tùy cần path hay handle. **Không dựa vào số ký tự random của `mktemp` để gọi nó an toàn.**

## 42. Python: `TemporaryFile` và `SpooledTemporaryFile` khi không cần path

Đối với dữ liệu ngắn, không phải workflow nào cũng cần một **tên file trên filesystem**. Có thể dùng:

```python
from tempfile import SpooledTemporaryFile

with SpooledTemporaryFile(max_size=1024, mode="w+t", encoding="utf-8") as stream:
    stream.write("short intermediate result\n")
    stream.seek(0)
    print(stream.read().strip())
```

`SpooledTemporaryFile` có thể lưu dữ liệu trong memory trước khi vượt threshold hoặc khi bị buộc dùng file descriptor; lúc đó nội dung có thể được spill xuống disk. Nó không tạo cam kết “sensitive bytes không bao giờ chạm disk”, vì runtime/swap/crash dump còn phụ thuộc môi trường.

`TemporaryFile` cũng giúp làm việc qua file object mà không cần tên user-facing trong nhiều trường hợp. Khi không cần pathname, **giảm số lần mở/đóng lại theo tên** cũng giảm bề mặt race.

## 43. Java `Files.createTempFile` và `Files.createTempDirectory`

Java NIO cung cấp API tạo temp file/directory thật:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class TempExample {
    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempFile("lesson-", ".txt");
        try {
            Files.writeString(temp, "hello\n", StandardCharsets.UTF_8);
            System.out.println(Files.readString(temp, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

`Files.writeString`/`Files.readString` là APIs hiện đại (Java 11+); nếu cần Java 8, dùng `Files.write`/`Files.readAllBytes` hoặc streams tương thích. `Files.createTempFile` thường sử dụng creation API của filesystem provider và cho phép truyền directory/attributes, nhưng không thay chính sách temp root/ACL.

`finally` cố xóa file đã tạo; nếu temp root có actor được quyền thay entries, cần an toàn dựa trên ownership/handles phù hợp. `deleteOnExit()` không thay một cleanup policy có thể kiểm tra vì không chạy sau kill/crash và có thể giữ registrations đến process exit.

## 44. Go `os.CreateTemp` và `os.MkdirTemp`

Trong Go hiện đại, có thể dùng:

```go
package main

import (
    "fmt"
    "os"
)

func main() {
    f, err := os.CreateTemp("", "lesson-*.txt")
    if err != nil { panic(err) }
    path := f.Name()
    defer os.Remove(path)
    defer f.Close()

    if _, err := f.WriteString("hello\n"); err != nil {
        panic(err)
    }
    fmt.Println("Temporary file created:", path)
}
```

`os.CreateTemp` tạo file thực theo contract, có tên random và mode thích hợp theo OS; `os.MkdirTemp` tương tự cho private directory. Chuỗi `""` trong `CreateTemp("", ...)` yêu cầu temp root mặc định theo runtime.

**Lưu ý thứ tự `defer` là LIFO:** trong ví dụ, `f.Close()` được defer sau `os.Remove` nên chạy **trước** `os.Remove`; điều này quan trọng trên Windows nơi file có thể không xóa được khi còn mở. Production code nên kiểm tra cả close/remove errors thay vì chỉ gọi defer bỏ qua status như ví dụ tối giản.

Go phiên bản cũ có `ioutil.TempFile`/`ioutil.TempDir`; API cũ vẫn có thể gặp trong codebase nhưng nên theo runtime/version được hỗ trợ.

## 45. Node.js `fs.mkdtemp` tạo private directory

Trong Node.js có API `fs.mkdtemp`/`fs.promises.mkdtemp`:

```javascript
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");

async function main() {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "lesson-"));
  try {
    const file = path.join(root, "input.txt");
    await fs.writeFile(file, "temporary text\n", { encoding: "utf8" });
    console.log((await fs.readFile(file, "utf8")).trim());
  } finally {
    await fs.rm(root, { recursive: true, force: true });
  }
}

main().catch(err => {
  console.error(err.message);
  process.exitCode = 1;
});
```

Code này chỉ tạo/xóa **một private directory do `mkdtemp` vừa trả**, không xóa temp root. `fs.rm(...recursive...)` cần **kiểm soát tuyệt đối path và ai được quyền thay entries**; không thay `root` bằng một input tùy ý.

Nếu chỉ cần một file, Node `fs.open(path, 'wx')` dùng chế độ tạo độc quyền theo API flags và fail nếu đã tồn tại. Nhưng bạn vẫn cần tạo candidate có entropy và quản lý root permissions, owner, handle và cleanup.

## 46. Rust: `tempfile` crate là dependency, không thuộc `std`

Trong Rust, `std::env::temp_dir()` trả một directory path, không tạo temp file. Crate `tempfile` phổ biến cung cấp abstractions để tạo temp files/directories an toàn hơn tự sinh tên:

```rust
// Cần thêm dependency tempfile theo Cargo.toml của project.
// use tempfile::tempdir;
//
// fn main() -> std::io::Result<()> {
//     let dir = tempdir()?;
//     let file = dir.path().join("input.txt");
//     std::fs::write(&file, b"temporary bytes")?;
//     println!("bytes={}", std::fs::read(&file)?.len());
//     // TempDir cố cleanup khi bị drop.
//     Ok(())
// }
```

Không khẳng định crate xuất hiện trong standard library; cần pin và kiểm tra version/API của crate trong project. Một destructor/`Drop` cũng không chạy sau SIGKILL/power loss, và cleanup có thể thất bại do file handles, ACL hoặc actor khác.

Nếu chỉ sử dụng `std::fs::OpenOptions` trên một path do caller chọn, cờ `create_new(true)` giúp tạo file nếu chưa có theo contract filesystem, nhưng **không tự sinh tên**.

## 47. Đụng độ giữa nhiều job: tránh chia sẻ temp workspace ngoài ý muốn

Hai job dùng một temp root chung là bình thường khi **mỗi job tạo workspace mới độc quyền**. Vấn đề nảy sinh khi cả hai cùng ghi vào `/tmp/job/input.json` hoặc một biến `WORK_DIR` trỏ tới cùng directory.

| Thiết kế | Hành vi khi chạy song song |
|---|---|
| Một path cố định cho mọi job | Collision, có thể ghi đè hoặc lẫn data |
| Tên gồm PID/timestamp nhưng tạo bằng `>` | Giảm trùng xác suất, vẫn có race |
| `mktemp -d` cho mỗi job | Giảm collision, tạo workspace riêng theo OS contract |
| `TemporaryDirectory()` cho mỗi task | Vòng đời qua context manager, quản lý ownership |
| FileMode.CreateNew trên candidate khó đoán | Fail thay vì overwrite nếu tên đã có |
| Khóa độc lập bằng `flock`/API khóa | Điều phối critical section; không tự làm temp filename an toàn |

Nếu một job khởi chạy nhiều workers, **workspace theo job** vẫn có thể chứa các tên file trùng giữa workers. Cần phân cấp `job → worker → file` hoặc dùng API tạo file riêng từng worker. Không dùng một hardcoded `output.tmp` cho nhiều threads/processes trừ khi đã có synchronization contract.

## 48. Atomic creation và atomic publication là hai giai đoạn khác nhau

**Atomic create:** khi tạo temp file, OS không cho phép vô tình chiếm tên đã có.

**Atomic publish:** khi đã có kết quả đầy đủ, ứng dụng đưa file sang tên đích theo một operation mà người đọc không nhìn thấy bản ghi dở dang, khi filesystem/API có semantics phù hợp.

```text
Create private staging file securely
  → write bytes
  → close/flush
  → validate schema/checksum
  → publish or replace final destination under policy
  → report success only after required checks
```

Trên nhiều local filesystems, `rename`/`os.replace` trong **cùng filesystem** cung cấp atomic name replacement khi các điều kiện OS cho phép. Nhưng:

- Đổi tên **giữa hai filesystem/volumes** không nhất thiết atomic.
- Atomic visibility **không đồng nghĩa dữ liệu đã fsync/durable** khi mất điện.
- `replace` có thể **ghi đè** file đích; phải có chính sách “được phép thay” rõ.
- Network/cloud storage có semantics khác, cần dùng API của hệ đó.
- Symlink/permissions/directory owner của output target vẫn cần được bảo vệ.

Không dùng tên `report.final` rồi ghi trực tiếp từ đầu nếu downstream có thể đọc một file mới ghi được nửa nội dung.

## 49. Tạo staging trong cùng output filesystem khi cần atomic rename

Ví dụ khái niệm:

```text
Output directory: /srv/reports
Stage directory:  /srv/reports/.staging-unique-ID
Stage file:       /srv/reports/.staging-unique-ID/report.json
Target file:      /srv/reports/report.json
```

Stage trong cùng output volume giúp tăng khả năng rename atomic theo API đích, nhưng `/srv/reports` phải được owner/permissions quản lý. **Không tự dùng shared writable directory** rồi coi mọi staging file an toàn chỉ vì có tiền tố dấu chấm.

Quy trình:

1. Tạo staging directory/file độc quyền trong một root đã tin cậy.
2. Ghi file và validate schema/checksum/size.
3. Chọn collision policy: fail-if-exists, versioned filename, replace-with-authorization.
4. Publish qua API hỗ trợ semantics đã chọn.
5. Nếu persistence yêu cầu, fsync dữ liệu và directory metadata theo OS/protocol thích hợp.
6. Dọn staging leftovers do chính job sở hữu.

**Tránh chạy thử `mv`/`Move-Item` với target production trong một bài lab**; hành vi ghi đè và tạo bản mới cần phép và rollback.

## 50. File temporary không phải khóa liên tiến trình mặc định

Việc tạo `/tmp/myjob.lock` bằng `touch` không chứng minh bạn sở hữu lock; file ấy có thể tồn tại từ job cũ, bị sửa hoặc do actor khác tạo.

Nếu cần khóa thật:

- Trên Unix, `flock` với descriptor ổn định là một lựa chọn khi filesystem hỗ trợ.
- `mkdir` atomic với một tên lock có thể dùng theo protocol riêng, nhưng phải xử lý stale directory/crash.
- Windows có file locking/`FileShare.None`/named mutex, với phạm vi và semantics tương ứng.
- Distributed jobs có thể cần transactional database, lease/lock service hoặc orchestration primitive.

**Không xóa một lock file đang được process khác dùng** để “giải quyết stuck job”. PID trong lock metadata có thể được tái sử dụng; hostname và namespace có thể khác. Đây là bài temp-file, nên chỉ nêu ranh giới; khóa thật cần thiết kế ownership/recovery riêng.

## 51. Tệp tạm nhạy cảm: xóa file không chứng minh đã xóa sạch mọi bản sao

Khi dữ liệu là token, private key, PII hoặc nội dung chưa được lọc, cần đánh giá:

1. Directory và file ACL/POSIX permissions.
2. Process chạy dưới identity nào; child nào được đọc file.
3. Dữ liệu có bị ghi vào logging/tracing/crash dump/backup/snapshot không.
4. Page cache, filesystem journal, swap hoặc storage snapshots có thể giữ bytes không.
5. Có cần encrypt-at-rest và key management của volume/service không.
6. Có thể **không tạo file** mà stream qua stdin/pipe/memory API được không.
7. Sau khi xóa tên, data còn có thể tồn tại ở storage underlying trong một thời gian.

`rm`/`unlink`/`Remove-Item` chủ yếu xóa một **directory entry**, không bảo đảm secure erase trên SSD, copy-on-write, network storage hay filesystem có snapshots. Không hứa “đã xóa không thể khôi phục” sau một `rm`.

## 52. Container, WSL và CI: temp root theo namespace, không theo laptop

Một container Linux có thể có `/tmp` riêng trong writable layer; CI runner có temp workspace bị xóa cuối job; WSL distro có Unix filesystem và Windows-mounted drives với khác biệt permissions.

| Môi trường | Cần kiểm tra |
|---|---|
| Bash trên Linux | `TMPDIR`, POSIX permissions, sticky bit, `mktemp` implementation |
| Bash trong WSL | Filesystem Linux hay DrvFs/Windows ACL, mount root và interop |
| Git Bash/MSYS2 | Win32 path conversion, runtime temp root, NTFS ACL |
| PowerShell Windows | `GetTempPath`, TEMP/TMP, user profile, directory ACL |
| Docker/Kubernetes | Container user, `/tmp` writable, emptyDir/tmpfs/volume lifecycle |
| CI runner | Thư mục được runner cho phép, cleanup và artifact upload policy |
| Service/cron | Noninteractive account, cwd/env khác terminal developer |
| Network/SMB/NFS | Atomicity/rename/permissions/visibility theo server/protocol |

**Không coi path `/tmp/report.txt` có cùng nghĩa trên host, container, WSL và SSH remote.** Phải xác định process/namespace thực sự đọc/ghi.

## 53. Crash recovery: orphan temp files cần policy riêng

Một job bị kill giữa lúc ghi có thể để lại `stage-abc123` hoặc private directory cũ. Tránh “dọn nhanh” bằng:

```bash
# NGUY HIỂM — KHÔNG CHẠY:
# rm -rf /tmp/job.*
```

Mẫu này có thể xóa workspace của job **đang chạy**, file của người khác, hoặc đi qua paths không được kiểm tra.

Một chính sách dọn orphan nên:

- Giới hạn vào **temp root do ứng dụng quản lý** với owner/ACL đáng tin.
- Ghi metadata an toàn như job ID, creation time và trạng thái thực thi, không chứa secret.
- Có retention/grace period để không xóa job còn chạy.
- Xác minh ownership và đường dẫn trước khi xóa; tránh symlink/path traversal.
- Có logging, quota và rollback/monitoring phù hợp.
- Không coi PID đơn lẻ là bằng chứng job đã chết (PID reuse/namespace khác).
- Tách cleanup orphan ra thành tác vụ vận hành có quyền được cấp và kiểm chứng.

Trong demo/lab, ưu tiên context managers/`finally` dọn ngay; production còn cần **reaper policy** do chủ sở hữu hệ thống phê duyệt.

## 54. Đặt giới hạn dung lượng, số file và thời gian sống

Ngay cả temp files tạo an toàn vẫn có thể gây **resource exhaustion** nếu job tạo vô hạn files hoặc ghi data không giới hạn:

- Đặt quota/size limit theo job hoặc temp root.
- Giới hạn số lượng files/open file descriptors.
- Đặt timeout cho process sinh file và child tools.
- Theo dõi số bytes đã ghi và dung lượng còn lại.
- Với dữ liệu nhỏ, cân nhắc memory/temp stream hoặc piping có backpressure.
- Phân biệt error do `ENOSPC`/disk full, permission, collision và invalid format.
- Chọn temp root theo tốc độ/lifecycle chứ không chỉ theo path quen thuộc.

Một script chỉ dùng `mktemp` nhưng bỏ qua disk quota, cleanup failure và child process leaks **chưa phải workflow an toàn hoàn chỉnh**.

## 55. Thực hành A — Python tạo workspace riêng và tự dọn

Chạy bằng Python 3, không cần quyền admin:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="security-lab-") as root:
    work = Path(root)
    candidate = work / "Dữ liệu có dấu cách.txt"
    candidate.write_text("một dòng tạm\n", encoding="utf-8")

    assert candidate.is_file()
    assert candidate.read_text(encoding="utf-8") == "một dòng tạm\n"
    print("created and validated inside private workspace")

print("context exited; Python attempted cleanup")
```

**Câu hỏi:** vì sao file con có thể dùng tên cố định mà vẫn tránh collision **giữa các lần chạy**? Vì mỗi lần có một private directory mới do API tạo. Nếu nhiều workers chia sẻ **cùng** directory, tên cố định này có thể lại va chạm không? Có.

Quan sát: `TemporaryDirectory` có cleanup theo context, nhưng không chạy sau process bị kill; đừng coi dòng cuối là bảo đảm dữ liệu đã bị secure erased.

## 56. Thực hành B — Python `mkstemp` tạo nhiều tên độc quyền

```python
import os
import tempfile

with tempfile.TemporaryDirectory(prefix="collision-lab-") as root:
    created = []
    for index in range(12):
        fd, name = tempfile.mkstemp(
            dir=root, prefix="item-", suffix=".txt"
        )
        try:
            os.write(fd, f"item {index}\n".encode("utf-8"))
        finally:
            os.close(fd)
        created.append(name)

    assert len(created) == len(set(created))
    print("unique names:", len(created))
    # TemporaryDirectory cleanup sẽ xóa các tệp thuộc workspace này.
```

Kết quả kỳ vọng: `unique names: 12`. Bài không dựa vào collision ngẫu nhiên để kiểm tra atomicity; nó chỉ cho thấy API tạo files mới với **tên thực và phân biệt**.

Nếu `mkstemp` gặp hết dung lượng hoặc permission denied, đó là lỗi I/O chứ không phải tín hiệu “cứ chọn nhiều tên hơn”. Đừng bắt mọi `OSError` rồi retry vô hạn.

## 57. Thực hành C — Bash tạo private directory có tên chứa khoảng trắng

Trên Bash cùng `mktemp` hỗ trợ template:

```bash
(
  set -e
  umask 077
  workdir="$(mktemp -d "${TMPDIR:-/tmp}/My Lab.XXXXXXXX")"
  trap 'rmdir -- "$workdir"' EXIT

  printf 'Workspace safely quoted: <%s>\n' "$workdir"
  [[ -d "$workdir" ]]
)
```

Bài chỉ tạo directory rỗng rồi `rmdir` chính directory đó. `trap` nằm trong subshell nên không thay trap của terminal cha, và spaces trong `My Lab...` được giữ nguyên bởi quoting.

**Câu hỏi:** nếu thay `"$workdir"` bằng `$workdir` không quote, Bash có thể tách chuỗi tại spaces ở những vị trí nào? Vì sao `mktemp` tạo độc quyền nhưng filename khi truyền tới `rm` vẫn cần quote?

Nếu `TMPDIR` không writable, bài thất bại với status khác 0; không tự mở rộng quyền temp root.

## 58. Thực hành D — PowerShell tạo và xóa tệp qua API

Nếu chạy PowerShell trong môi trường được phép tạo temp files:

```powershell
$tempFile = [System.IO.Path]::GetTempFileName()
try {
    Write-Output "Created: $tempFile"
    Write-Output "Exists: $(Test-Path -LiteralPath $tempFile -PathType Leaf)"
}
finally {
    Remove-Item -LiteralPath $tempFile -Force -ErrorAction Stop
}
```

`GetTempFileName` đã tạo file khi trả path; `Test-Path` chỉ để **quan sát**, không làm bước giữ tên. `finally` dọn đúng path do API trả.

Nếu ở một shared temp root có người khác được phép thay names hoặc process được chạy với đặc quyền cao, demo này chưa đủ để xử lý malicious races: khi đó phải dùng private root, stream handle và ownership-safe cleanup.

## 59. Thực hành E — phân loại ba đoạn pseudo-code

Cho ba đoạn:

```text
A. name = random_string()
   if not exists(name): open(name, WRITE_TRUNCATE)

B. fd, name = create_file_exclusive(random_template)
   write_using_fd(fd)

C. private_dir = create_directory_exclusive(random_template)
   write(private_dir / "input.txt")
```

Đánh giá:

1. A có tránh TOCTOU không? **Không**: giữa `exists` và `open` có race.
2. B có bảo đảm tên chưa bị chiếm tại thời điểm tạo không? **Theo contract exclusive create của OS/filesystem, có**; vẫn cần permissions và ownership.
3. C có thể tạo collision ở file con không? **Có**, nếu nhiều tasks cùng dùng một private directory và cùng tên `input.txt`.
4. C có tự bảo đảm cleanup sau power loss không? **Không**.
5. B có tự bảo đảm dữ liệu đã được publish bền không? **Không**; tạo temp và publish là hai giai đoạn riêng.

Bài chỉ phân tích thuật toán, không tạo file.

## 60. Thực hành F — kiểm tra ảnh hưởng của `umask` trong subshell

Trên một shell Unix có `umask`:

```bash
printf 'Parent umask: '
umask

(
  umask 077
  printf 'Scoped umask: '
  umask
)

printf 'Parent umask again: '
umask
```

Đây là bài **chỉ đọc/đổi thuộc tính trong subshell**, không tạo hay thay permission của file hệ thống. Giá trị parent trước/sau không đổi do thay `umask` trong process con.

Thử giải thích vì sao `umask 077` không đủ bảo vệ file **đã tồn tại** được mở bằng `>`: `umask` ảnh hưởng mode khi tạo mới, không chặn overwrite existing file hoặc một symlink đã bị cài sẵn.

## 61. Thực hành G — Python chế độ `x` từ chối tên đã tồn tại

Trong Python, chế độ `"x"` khi mở file yêu cầu **exclusive creation** theo API filesystem:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="exclusive-lab-") as root:
    path = Path(root) / "already-exists.txt"

    with path.open("x", encoding="utf-8") as handle:
        handle.write("first version\n")

    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write("should never overwrite\n")
    except FileExistsError:
        print("PASS: refused to overwrite an existing file")

    assert path.read_text(encoding="utf-8") == "first version\n"
```

Cùng một filename được cố ý dùng lần hai **trong một private directory do bài vừa tạo**; chương trình xác minh nội dung ban đầu không bị ghi đè.

Đây là khác biệt quan trọng giữa `open(path, "x")` và `open(path, "w")`. Nếu filesystem không bảo đảm expected atomicity hoặc directory có actor không tin cậy được phép thay entries, còn cần security policy cao hơn.

## 62. Thực hành H — so sánh tệp tạm với buffer trong bộ nhớ

```python
from io import BytesIO

with BytesIO() as stream:
    stream.write(b"\x00\xff\n")
    stream.seek(0)
    assert stream.read() == b"\x00\xff\n"

print("No named temporary file was created by this example.")
```

Với dữ liệu nhỏ và không cần pathname cho child, memory buffer có thể tránh bước tạo file tạm trên disk. Nhưng process memory vẫn có threat model: swapping, core dumps, memory introspection hoặc error logging.

Câu hỏi: nếu một CLI bắt buộc nhận `--input-file PATH`, có thể thay trực tiếp `BytesIO` cho path không? **Không** nếu tool không hỗ trợ stdin/handle; phải chọn giao thức input đúng.

## 63. Thực hành I — kịch bản bị kill giữa chừng

Cho một job:

```text
T1: private temp dir created securely
T2: job writes intermediate report
T3: operating system terminates process abruptly
T4: cleanup handler never runs
T5: next job starts
```

Trả lời:

1. Job tiếp theo có nên chạy `rm -rf /tmp/job.*` không? **Không**.
2. Có nên dựa vào PID file để tuyên bố mọi temp dir có PID cũ là stale? **Không**, do PID reuse và namespace.
3. Ai chịu trách nhiệm cleanup orphan? **Một policy quản lý rõ owner/temp root/retention**, chạy với quyền phù hợp.
4. Nếu intermediate chứa secret, chỉ gọi `rm` có đủ chứng minh secure erase không? **Không**.
5. Điều kiện nào để lần tiếp theo không đọc nhầm file cũ? Mỗi run cấp **workspace riêng**, input/output xác minh freshness và không dùng fallback vào fixed filename.

Đây là bài mô phỏng, không tạo hay xóa file.

## 64. Thực hành J — staging và publish có hợp đồng riêng

Một tool tạo JSON report qua các bước:

```text
1) create private staging file
2) write JSON bytes
3) close/flush file
4) validate JSON schema and record count
5) publish to persistent output path with approved collision policy
6) clean temporary staging namespace
7) report success
```

Hãy trả lời:

- Vì sao không nên publish tại bước 2? **Downstream có thể đọc file chưa hoàn tất**.
- Bước nào cần atomically create tên tạm? **Bước 1**.
- Bước nào cần atomically rename/replace khi policy cho phép? **Bước 5**.
- Nếu output nằm trên storage khác temp stage, có thể giả định rename atomic không? **Không**.
- Nếu publish thành công nhưng cleanup staging thất bại, báo trạng thái nào? Phải có **policy**: ghi nhận publish đã thành công, cảnh báo cleanup, có thể đánh dấu job partially cleaned; không xóa output đã được commit để “rollback” theo cảm tính.
- Nếu job retry sau timeout, cần gì để tránh hai lần publish? **Idempotency/generation ID và collision policy**.

Thực hành chỉ phân tích chuỗi sự kiện. Chưa có thao tác overwrite đối với file thật.

## 65. Ma trận chẩn đoán lỗi tạo và dọn tệp tạm

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
|---|---|---|
| Hai job ghi đè `/tmp/report.txt` | Cùng filename cố định | Workspace/file riêng từng run |
| Temp filename trùng dù có PID | PID tái sử dụng, counter reset | Atomic create + entropy |
| Temp filename trùng theo timestamp | Tạo đồng thời/độ phân giải thấp | API cấp tên và exclusive create |
| `exists()` false nhưng `open()` gặp file | TOCTOU giữa check/open | `CreateNew`/`mkstemp` |
| Temp path trỏ tới file khác | Symlink/reparse point bị thay | Private root, safe open API |
| Mở temp file làm truncate dữ liệu cũ | `>` hoặc `"w"` trên tên đã có | Exclusive create |
| `mktemp -u` trả tên rồi file bị chiếm | Chỉ sinh path, không tạo file | Dùng `mktemp` không có `-u` |
| `GetRandomFileName` bị coi đã tạo file | API chỉ trả candidate string | `FileMode.CreateNew` |
| `mkdir -p` báo thành công nhưng directory đã có | Không exclusive reservation | Atomic create với contract rõ |
| `Directory.CreateDirectory` thành công với tên cũ | API có thể reuse directory | Không dùng như lock độc quyền |
| `mktemp` không có trên image | Utility không được cài/hỗ trợ | Pin dependency hoặc runtime API |
| `mktemp -t` chạy khác trên BSD/GNU | Option/template semantics khác | Test utility implementation |
| `mktemp` in lỗi, script vẫn tiếp tục | Bỏ exit status/biến rỗng | Fail-fast, không cleanup path rỗng |
| Không ghi được `TMPDIR` | Identity/ACL/mount không hợp lệ | Kiểm tra temp root theo process |
| Temp root không absolute | Env var do launcher cấp sai | Validate và dùng policy |
| File lộ cho user khác | Mode/umask/ACL không phù hợp | 0600/private 0700 hoặc ACL |
| Dùng `chmod 777` mới chạy | Chính sách quyền sai | Sửa đúng identity/root, không mở toàn bộ |
| Temp file có data nhạy cảm trong log | Log path/content/xtrace bừa | Redact và điều chỉnh logging |
| Temp directory có sẵn dữ liệu lạ | Reuse workspace cũ/sai root | Tạo directory mới, không ghi đè |
| Bash cleanup báo lỗi dù task success | `rmdir` còn file hoặc permission | Ghi cleanup error theo policy |
| Bash task lỗi nhưng script trả 0 | `echo`/`rm` lấn status | Capture main exit code |
| `if ! command` cho status 0 trong nhánh lỗi | `!` đảo status | Dùng `if command; then ... else rc=$?` |
| Trap không chạy sau kill | SIGKILL/power loss | Orphan cleanup/retention |
| Trap bị mất khi script được source | Thay shell state của caller | Chạy script riêng hoặc scope rõ |
| `rm -rf "$TMPDIR"` xóa ngoài phạm vi | Nhầm temp root với workspace | Chỉ dọn paths thuộc job |
| Job còn file tạm sau crash | Không có reaper/TTL | Cleanup task có owner kiểm chứng |
| Reaper xóa file job còn chạy | Dựa trên glob/PID cũ | Quản lý leases/age/owner |
| File được unlink vẫn chiếm dung lượng | Handle POSIX còn mở | Đóng handle/child trước |
| Windows không xóa được temp file | Process/handle chia sẻ không cho delete | Dispose, chờ child, kiểm tra ACL |
| Python NamedTemporaryFile reopen fail | Windows sharing/delete semantics | Chọn lifecycle/open mode phù hợp |
| Python tempfile.mktemp bị race | Không atomic create | Dùng mkstemp/NamedTemporaryFile |
| Python tempdir cleanup lỗi | File bị khóa hoặc permission | Quản lý handles, báo lỗi |
| Node `fs.rm` xóa quá rộng | Path biến đổi/không được kiểm soát | Chỉ path do `mkdtemp` trả |
| Go `defer os.Remove` chạy trước close | Sai thứ tự defer | LIFO: defer close sau remove |
| Java file còn tồn tại sau crash | finally/deleteOnExit không chạy | Chính sách orphan cleanup |
| Output staging chưa xong đã đọc | Ghi trực tiếp final path | Validate rồi atomic publish |
| `rename` thất bại qua volumes | Cross-filesystem rename | Stage cùng volume hoặc transfer |
| File publish nhưng dữ liệu mất sau power failure | Atomic visibility không phải durability | fsync/file+directory theo contract |
| Output cũ bị ghi đè | Replace không có authorization | Fail-if-exists/version policy |
| CI đột ngột hết dung lượng | Không quota/cleanup | Size limits, metrics, alerts |
| Container reboot mất temp file | Ephemeral writable layer | Persistent artifact store khi cần |
| WSL temp mode không như Linux native | DrvFs/NTFS ACL khác | Kiểm tra filesystem/permissions thực |
| NFS temp operation khác local | Network filesystem semantics | Xác minh atomicity/server policy |
| Tên có spaces làm cleanup fail | Không quote Bash path | Quote và dùng literal APIs |
| Tên bắt đầu dấu `-` bị CLI hiểu option | Argument parsing | `--` nếu tool hỗ trợ |
| PowerShell path có `[`/`]` bị wildcard | Dùng `-Path` thay `-LiteralPath` | Dùng literal path |
| File “đã xóa” còn ở snapshot | Delete entry không secure erase | Policy encryption/retention |
| Child báo success nhưng artifact sai | Chưa validate output | Schema/freshness/checksum |
| Secret đi qua argv/process metadata | Dùng CLI args cho secret | Secret store/stdin/handle có kiểm soát |

Khi chẩn đoán, hỏi theo thứ tự: **ai tạo tên**, **ai tạo đối tượng**, **thao tác có exclusive không**, **ai có quyền thay directory**, **handle và file thuộc ai**, **điều kiện cleanup/publish là gì**. Không sửa một lỗi quyền bằng cách thay toàn bộ temp root sang world-writable không được kiểm soát.

## 66. Checklist bảo mật trước khi dùng tệp tạm trong automation

1. **Xác định dữ liệu temp có nhạy cảm không** và retention policy.
2. **Chọn OS/runtime đích**: POSIX, Windows, WSL, container, CI hay remote.
3. **Xác định process identity thật**; không tin môi trường `USER`/`HOME` thay quyền.
4. **Chọn temp root theo policy**, không hardcode một directory production.
5. **Xác minh temp root có thật và đúng namespace**.
6. **Kiểm tra root/parent ACL, owner và quyền ghi**.
7. **Không cấp `0777`/Everyone FullControl chỉ để tránh lỗi**.
8. **Không dùng tên cố định** trong shared world-writable directory cho các lần chạy.
9. **Không dùng PID, timestamp hay counter như bảo đảm độc quyền**.
10. **Không gọi `exists` rồi mới `open("w")`** như cơ chế chống collision.
11. **Không dùng `mktemp -u`/`tempfile.mktemp` để đặt chỗ**.
12. **Không coi `GetRandomFileName` là đã tạo file**.
13. **Ưu tiên OS/library atomic exclusive create API**.
14. **Với Bash, dùng `mktemp` hoặc `mktemp -d` theo implementation đích**.
15. **Với Python, dùng `tempfile` đúng loại và handle lifecycle**.
16. **Với PowerShell, phân biệt `GetTempPath` với `GetTempFileName`**.
17. **Với .NET, dùng `FileMode.CreateNew` khi cần không overwrite**.
18. **Với Go/Node/Java/Rust, chọn API temp/exclusive được hỗ trợ**.
19. **Tạo workspace riêng cho mỗi run**, không reuse tên từ job trước.
20. **Nếu nhiều workers cùng job, chia workspace theo worker**.
21. **Giữ file descriptor/stream đã tạo** khi workflow cho phép.
22. **Nếu child chỉ nhận filename, bảo vệ khoảng giữa close và reopen** bằng private root.
23. **Xác định file/dir ownership** trước khi đăng ký cleanup.
24. **Bảo toàn quoting ở Bash** và dùng `-LiteralPath` của PowerShell khi cần.
25. **Đối với filename bắt đầu dấu gạch, dùng `--` nếu tool hỗ trợ**.
26. **Đặt `umask`/file modes hoặc ACL đúng theo dữ liệu**.
27. **Không dùng `chmod` trên path đoán được để “sửa” bảo mật**.
28. **Không coi symlink normalization string là an toàn trước TOCTOU**.
29. **Không dùng một shared temp filename làm lock** nếu chưa có locking protocol.
30. **Đăng ký cleanup ngay sau khi tạo thành công**.
31. **Bảo toàn exit code của thao tác chính** trước khi cleanup.
32. **Báo lỗi cleanup riêng khi có thể**, không che mất main failure.
33. **Không xóa toàn bộ `TMPDIR`/`TEMP`** hoặc directory do hệ thống quản lý.
34. **Tránh `rm -rf` với path do user cung cấp hoặc chưa xác minh**.
35. **Chờ child ngừng sử dụng file** trước khi xóa theo OS rules.
36. **Đóng/Dispose handles**, nhất là trên Windows.
37. **Chấp nhận cleanup không chạy sau SIGKILL/power loss**.
38. **Thiết kế orphan cleanup/TTL được cấp phép** cho job crash.
39. **Không dọn orphan dựa vào PID/glob mù**.
40. **Đặt quota số file/bytes và timeout** tránh chiếm hết storage.
41. **Phân biệt temp staging với output đã publish**.
42. **Validate file trước khi publish**: schema/checksum/freshness.
43. **Xác định overwrite/replace/idempotency policy** cho final path.
44. **Stage cùng volume khi cần atomic rename** theo OS contract.
45. **Không nhầm atomic rename với fsync/durability**.
46. **Không giữ artifact duy nhất trong temp/container writable layer**.
47. **Không log secret contents hoặc full temp paths không cần thiết**.
48. **Không hứa unlink là secure erase của bytes**.
49. **Kiểm thử đồng thời, permissions, path có spaces và cleanup failures**.
50. **Giám sát output và orphan growth sau triển khai**; thực hiện rollback nếu policy lỗi.

## 67. Câu hỏi tự kiểm tra và gợi ý trả lời

1. Vì sao cố dùng `/tmp/report.txt` ở mọi job là rủi ro?
2. Tên có PID có bảo đảm không trùng sau restart không?
3. Timestamp có giúp tránh mọi collision khi chạy song song không?
4. Vì sao một random filename không đủ để chống chiếm tên?
5. TOCTOU trong tạo tệp tạm là gì?
6. `O_EXCL`/`FileMode.CreateNew` giải quyết loại vấn đề nào?
7. Một kết quả `exists(path) == false` có “giữ chỗ” cho path không?
8. “Được tạo độc quyền” có đồng nghĩa “file không thể bị ai đọc” không?
9. Tại sao quyền của directory cha quan trọng?
10. Symlink attack có thể tác động tới việc mở temp file bằng `>` như thế nào?
11. Hardlink và symlink có hoàn toàn giống nhau không?
12. Sticky bit ở shared `/tmp` có thay bảo mật tên tệp tạm không?
13. `mktemp` khác `mktemp -u` ở điểm căn bản nào?
14. `mktemp -d` hữu ích hơn nhiều tên tạm cố định khi nào?
15. Có thể coi `mktemp` là POSIX utility luôn sẵn có không?
16. Vì sao script cần kiểm tra exit code của `mktemp` ngay?
17. `umask 077` thường có tác dụng gì với file mới tạo?
18. Vì sao `umask` không cứu được một file đã có bị mở ở chế độ truncate?
19. Một workspace private directory có thể chứa file con tên `input.txt` không?
20. Nếu 10 workers cùng dùng workspace của một job, tên `input.txt` có thể vẫn trùng không?
21. `trap EXIT` có chạy khi bị `SIGKILL` không?
22. Vì sao nên giữ mã thoát gốc trước cleanup?
23. Vì sao `rm -rf "$TMPDIR"` là hành vi nguy hiểm?
24. `rmdir` khác `rm -rf` ở giới hạn xóa nào?
25. Nếu file tạm còn bị child giữ mở, Windows có thể báo lỗi gì khi xóa?
26. Trên POSIX, unlink tên file có nhất thiết giải phóng ngay mọi dung lượng không?
27. `[IO.Path]::GetTempPath()` có tạo file mới không?
28. `GetTempFileName()` và `GetRandomFileName()` khác nhau thế nào?
29. `New-TemporaryFile` có cần quan tâm PowerShell version và temp ACL không?
30. `FileMode.CreateNew` khác `FileMode.Create` như thế nào?
31. `FileShare.None` có phải cơ chế kiểm soát ACL hay distributed lock không?
32. `[IO.Directory]::CreateDirectory()` có chứng minh vừa đặt chỗ tên độc quyền không?
33. Vì sao PowerShell cleanup nên dùng `-LiteralPath` khi filename có dấu `[`?
34. Python `TemporaryDirectory()` giải quyết vòng đời nào?
35. Python `mkstemp()` trả về những gì?
36. Python `tempfile.mktemp()` có nên dùng để tạo file bí mật không?
37. Python `NamedTemporaryFile` có thể khác giữa Unix và Windows như thế nào?
38. Python `SpooledTemporaryFile` có cam kết dữ liệu không bao giờ xuống disk không?
39. Java `Files.createTempFile` có thay thế backup/ACL policy không?
40. Go `os.CreateTemp`/`os.MkdirTemp` có tự cleanup sau crash không?
41. Thứ tự chạy các `defer` trong Go là gì và liên quan close/remove thế nào?
42. Node `fs.mkdtemp` có tạo directory thật hay chỉ trả tên?
43. Crate `tempfile` trong Rust có thuộc standard library không?
44. Một private temp dir có tự làm file final output bền qua restart container không?
45. Atomic temp creation và atomic publish khác nhau thế nào?
46. `rename` qua hai filesystems có thể coi luôn atomic không?
47. Atomic visibility có đồng nghĩa durability sau power failure không?
48. Vì sao unlink file chứa secret không bảo đảm secure erase?
49. Làm sao dọn orphan files khi job bị kill mà không xóa nhầm job khác?
50. Nêu quy trình an toàn từ lúc chọn temp root tới lúc publish và cleanup.

**Gợi ý đáp án ngắn:**

1–5. Tên chung dễ đụng/chiếm; PID và timestamp có thể trùng; random string chưa tạo giữ chỗ; TOCTOU là khoảng giữa check và open.
6–10. Exclusive create bảo vệ không overwrite tên có trước; `exists` không giữ tên; ACL/owner độc lập; directory cha quyết định ai đổi entries; symlink có thể chuyển đích ghi.
11–15. Hardlink/symlink là cơ chế khác; sticky bit không thay exclusive create; `mktemp` tạo đối tượng, `-u` chỉ trả tên; `-d` cấp workspace riêng; `mktemp` không là phụ thuộc có sẵn trên mọi POSIX setup.
16–20. Tạo thất bại cần dừng; `umask 077` thường dẫn tới 0600/0700 khi mode yêu cầu phù hợp; không ngăn truncate file cũ; fixed child filename được khi workspace riêng; nhiều workers cùng workspace vẫn có thể va chạm.
21–25. `SIGKILL` không chạy trap; cần chụp mã lỗi chính; temp root không thuộc riêng job; `rmdir` chỉ xóa directory trống; Windows sharing rules có thể chặn xóa.
26–30. Handle còn mở có thể giữ dữ liệu; `GetTempPath` chỉ chọn directory; `GetTempFileName` tạo file, `GetRandomFileName` chỉ tạo candidate; cmdlet/ACL/version phải kiểm tra; `CreateNew` fail khi tên tồn tại, `Create` có thể overwrite.
31–35. `FileShare.None` không là ACL/lock phân tán; `CreateDirectory` có thể reuse; `-LiteralPath` ngăn wildcard interpretation; `TemporaryDirectory` cố cleanup theo context; `mkstemp` trả descriptor và path đã tạo.
36–40. Không dùng `tempfile.mktemp`; NamedTemporaryFile reopening/delete phụ thuộc OS; SpooledTemporaryFile có thể spill; Java temp API không thay ACL/backup; Go temp API không chạy cleanup sau power loss.
41–45. `defer` theo LIFO nên có thể đóng trước xóa; Node `mkdtemp` tạo directory; Rust `tempfile` là dependency; temp không tự bền; create độc quyền khác commit/publish đích.
46–50. Cross-filesystem rename không bảo đảm atomic; atomic visibility khác fsync/durability; unlink không secure erase snapshots/SSD; orphan cleanup cần owner/root/TTL/lease được kiểm chứng; workflow: chọn/validate root → tạo độc quyền → dùng handle/private workspace → kiểm tra status và output → publish hợp đồng → cleanup đúng phạm vi và theo dõi orphan.

## 68. Kết luận

**Tạo tệp tạm an toàn không phải bài toán đặt một tên trông ngẫu nhiên.** Nó đòi hỏi một operation **tạo mới độc quyền/atomic theo contract filesystem**, một directory và identity có quyền phù hợp, cùng ownership/lifecycle rõ ràng. Kiểm tra “chưa tồn tại” rồi mới mở bằng chế độ ghi không đủ chống collision hay TOCTOU; sử dụng PID, timestamp hoặc `mktemp -u` không thay được API tạo thực.

Trong Bash, ưu tiên `mktemp`/`mktemp -d`, quote path, kiểm tra status, dùng `umask` và `trap EXIT` để dọn đúng workspace trong những đường thoát có thể xử lý. Trong PowerShell/.NET, phân biệt `GetTempPath`, `GetTempFileName`, `GetRandomFileName` và `FileMode.CreateNew`; dùng `try/finally` cùng `Dispose` và quyền ACL phù hợp. Trong Python, Go, Java, Node.js hoặc Rust, chọn các API temp-file/temp-directory đã có, giữ handles khi phù hợp và kiểm tra khả năng mở lại trên Windows.

**Temp file được tạo an toàn vẫn chưa tự là output bền.** Khi job có dữ liệu quan trọng, hãy tách staging khỏi publish, kiểm tra schema/checksum/exit code, có collision/idempotency policy, và tính đến crash recovery, container lifecycle, filesystem durability và giới hạn xóa dữ liệu nhạy cảm.

Đó là cách áp dụng kiến thức của **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — shell, paths, quoting, streams, process lifecycle và exit codes — để viết automation **không đụng tên, không ghi đè vô ý, không xóa nhầm tài nguyên và dễ kiểm chứng** trên nhiều nền tảng.
