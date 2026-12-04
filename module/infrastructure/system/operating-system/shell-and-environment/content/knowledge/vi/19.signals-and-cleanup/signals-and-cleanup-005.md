# Dọn tệp tạm, khóa và tài nguyên đang sử dụng

## 1. Vì sao cleanup là một phần của tính đúng đắn?

Một script tạo tệp tạm, xử lý dữ liệu, giữ khóa chống chạy đồng thời và xuất báo cáo. Nếu tác vụ thất bại giữa chừng, tệp tạm còn sót có thể bị dùng nhầm; khóa còn sót làm chặn job kế tiếp; hoặc child process vẫn chạy dù parent đã thoát. Nguy hiểm hơn, một lệnh xóa dùng đường dẫn sai có thể làm mất dữ liệu không thuộc phạm vi công việc.

Vì vậy **dọn dẹp không chỉ là đặt `rm` ở dòng cuối**. Nó là hợp đồng về quyền sở hữu, thời điểm giải phóng tài nguyên, trạng thái lỗi và cách phục hồi khi process chết đột ngột.

Bài nằm trong chương **Tín hiệu và dọn dẹp** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu module là làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH, phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Sau bài này, bạn sẽ có thể:

1. Thiết kế chu trình **acquire → use → release** cho file, directory, lock, handle và child process.
2. Dùng `mktemp`, `umask` và Bash `trap EXIT/INT/TERM` để cleanup có giới hạn.
3. Giữ **exit code của tác vụ gốc** trong lúc log/dọn dẹp, đồng thời xử lý khi cleanup cũng thất bại.
4. Phân biệt khóa `flock` với khóa tạo directory `mkdir`, tránh race, symlink và stale lock.
5. Dùng PowerShell `try/finally`, `Dispose()` và `-LiteralPath` để dọn đúng tài nguyên đã tạo.
6. Xử lý an toàn job/process và file output dở, kể cả khi runner CI hủy tác vụ.
7. Biết trường hợp nào **không thể bảo đảm chạy handler** như `SIGKILL`, crash hoặc mất điện.

## 2. Tư duy vòng đời: một tài nguyên phải có một chủ sở hữu

```mermaid
flowchart TD
    A["Bắt đầu workflow"] --> B["Acquire tài nguyên"]
    B --> C{"Thành công?"}
    C -->|"Không"| D["Trả lỗi, không giả định sở hữu"]
    C -->|"Có"| E["Lưu định danh và quyền sở hữu"]
    E --> F["Thực hiện công việc"]
    F --> G{"Thành công, lỗi, hay tín hiệu?"}
    G --> H["Release đúng tài nguyên"]
    H --> I{"Cleanup có lỗi?"}
    I -->|"Có"| J["Báo lỗi cleanup, giữ ngữ cảnh lỗi gốc"]
    I -->|"Không"| K["Kết quả theo hợp đồng"]
    J --> L["Chọn trạng thái cuối"]
    K --> L
```

| Tài nguyên | Điều kiện xác nhận sở hữu | Hành động release |
|---|---|---|
| Tệp tạm | Được tạo thành công trong phạm vi do script kiểm soát | Đóng handle, xóa đúng tệp |
| Thư mục tạm | Tạo được directory riêng, quyền phù hợp | Dọn đúng tệp đã tạo rồi `rmdir` |
| File lock theo FD | Khóa được hệ điều hành chấp nhận | Đóng/unlock descriptor khi hết critical section |
| Directory lock | Lệnh `mkdir` thắng trong phép tạo độc quyền | Chủ khóa xóa metadata của mình rồi `rmdir` |
| Child process | Parent đã tạo và lưu ID/handle | Đợi hoặc yêu cầu dừng và thu trạng thái |
| PowerShell job | `Start-Job` đã trả object hợp lệ | `Wait-Job`, `Receive-Job`, `Remove-Job` đúng lúc |
| Output staging | Chưa được publish, vẫn là bản tạm | Dọn nếu thất bại; không xóa artifact đã publish |

**Không xóa tài nguyên chỉ vì tên giống tên do chương trình đặt.** Phải xác định ownership thực tế. Job khác cũng có thể dùng cùng tên hoặc PID cũ có thể đã được OS tái sử dụng.

## 3. Những gì OS tự giải phóng và những gì phải tự xóa

Khi process kết thúc, hệ điều hành thường đóng file descriptors/handles và giải phóng bộ nhớ, nhưng **không tự xóa file tạm nằm trên filesystem**. Các khóa gắn với handle có thể được nhả khi mọi handle liên quan đóng; ngược lại directory dùng làm khóa vẫn có thể còn sau crash.

| Tình huống | OS thường tự xử lý | Việc ứng dụng phải thiết kế |
|---|---|---|
| Process kết thúc bình thường | Đóng các handles còn lại | Kiểm tra flush, trả mã lỗi, xóa dữ liệu tạm |
| Process bị `SIGKILL` | Thu hồi tài nguyên process | Phục hồi file tạm/lock directory còn sót |
| Process giữ `flock` qua descriptor | Nhả khi các descriptor liên quan được đóng | Không unlink lockfile khi còn contenders |
| PowerShell mở `FileStream` | Có cơ chế dọn handle khi process chết | `Dispose` đúng lúc, không chờ GC |
| Child do script tạo | Không chắc bị dừng theo parent | Theo dõi ownership, stop/wait theo chính sách |
| Report đã publish | Không tự bị xóa | Bảo toàn, không đưa vào cleanup list |

Không có một lệnh cleanup chung dùng được cho mọi tài nguyên. Phải chọn **đúng tầng**: đường dẫn filesystem, handle, job object, process hoặc scheduler.

## 4. Rủi ro trọng yếu: sai phạm vi, race và che lỗi

Ba lỗi gây hậu quả lớn nhất:

- **Sai đường dẫn:** biến rỗng, chứa khoảng trắng, wildcard hoặc bị thay bằng giá trị từ input chưa tin cậy.
- **Race condition:** một process khác đổi nội dung, symlink, khóa hoặc PID giữa bước kiểm tra và bước sử dụng.
- **Che mất failure:** bước xử lý thất bại nhưng lệnh `printf`, `rm` hoặc `Write-Output` sau cùng thành công làm entrypoint trả mã `0`.

```bash
# Ví dụ nguy hiểm, tuyệt đối không chạy:
# rm -rf "$unknown_path"
# rm -rf /tmp/*
# kill -TERM "$(cat untrusted.pid)"
```

Quote `"$path"` chỉ giữ **một đối số nguyên vẹn**; nó không cấp quyền sở hữu. Trong PowerShell, `-LiteralPath` tránh parse wildcard, cũng không tự chứng minh file được phép xóa.

Một cách an toàn hơn là cấp phát **thư mục riêng có quyền hẹp**, ghi nhớ file đã tạo và chỉ xóa đúng các đường dẫn ấy. Hạn chế xóa đệ quy, đặc biệt trong thư mục chia sẻ.

## 5. Bash: tạo thư mục tạm riêng với `mktemp -d`

```bash
(
  umask 077

  workdir="$(mktemp -d "${TMPDIR:-/tmp}/cleanup-lab.XXXXXXXX")" || exit 1
  printf 'Đã tạo thư mục tạm: <%s>\n' "$workdir"

  # Chỉ xóa đúng thư mục vừa tạo khi nó vẫn rỗng.
  rmdir -- "$workdir"
)
```

- `mktemp -d` tạo một directory mới với tên khó đoán.
- `XXXXXXXX` là phần template do triển khai `mktemp` thay bằng ký tự ngẫu nhiên.
- `${TMPDIR:-/tmp}` chọn parent directory; môi trường đặc quyền phải **xác minh `TMPDIR`** trước khi tin dùng.
- `umask 077` giảm quyền được cấp cho các tệp được tạo tiếp theo trong subshell.
- `rmdir` chỉ xóa thư mục rỗng: nếu còn tệp không biết nguồn gốc, nó sẽ từ chối thay vì xóa hàng loạt.

`mktemp` là tiện ích phổ biến trên GNU/Linux và BSD/macOS nhưng không phải builtin Bash; options/template có thể khác theo triển khai và không được bảo đảm trên mọi môi trường POSIX tối giản. Khi cần portable, phải kiểm tra hệ điều hành và tiện ích thực tế.

**Không tạo đường dẫn tạm bằng PID đơn thuần** như `/tmp/myapp-1234` rồi mặc định tên đó an toàn. PID có thể đoán hoặc tái sử dụng, không bảo đảm create-exclusive.

## 6. Tệp tạm đơn lẻ và thư mục tạm có tên con

Có thể chọn hai chiến lược:

```bash
# Tệp tạm riêng:
# temp_file="$(mktemp "${TMPDIR:-/tmp}/myapp.XXXXXXXX")" || exit 1

# Thư mục tạm riêng:
# temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/myapp.XXXXXXXX")" || exit 1
# output="$temp_dir/output.json"
# diagnostic="$temp_dir/diagnostic.txt"
```

Thư mục riêng giúp quản lý tập file có tên ổn định (ví dụ `output.json`), **miễn là quyền và ownership của directory được bảo vệ**. Tuy vậy, nếu child vẫn đang ghi vào file, hoặc tên con bị kẻ khác thay bằng symlink, cleanup/publish vẫn có thể nguy hiểm.

`mktemp` tạo đối tượng filesystem thật chứ không chỉ sinh tên. Tránh mẫu “kiểm tra file chưa tồn tại rồi tạo” vì có cửa sổ race. Với dữ liệu nhạy cảm, dùng secure open APIs, hạn chế theo symlink và không tin parent directory không được kiểm soát.

## 7. Bash: `trap EXIT` dọn file khi shell thoát

`trap` đăng ký handler chạy khi shell gặp điều kiện nhất định. Trong Bash, `EXIT` là pseudo-condition dùng khi shell/script đang thoát có kiểm soát.

```bash
(
  umask 077
  workdir="$(mktemp -d "${TMPDIR:-/tmp}/exit-lab.XXXXXXXX")" || exit 1
  file="$workdir/result.txt"

  cleanup() {
    code=$?
    trap - EXIT
    rm -f -- "$file" || printf 'Không xóa được file tạm\n' >&2
    rmdir -- "$workdir" || printf 'Không xóa được thư mục tạm\n' >&2
    exit "$code"
  }

  trap cleanup EXIT

  printf 'demo\n' > "$file" || exit 2
  printf 'Bước xử lý hoàn tất.\n'
)
```

`cleanup` chụp `$?` **trước** khi dùng `rm` hoặc log, sau đó gỡ `EXIT` trap để không gọi lại và `exit` với status gốc. Ví dụ trong subshell nên không làm thay trap của terminal đang dùng.

Đây là **mẫu ưu tiên bảo toàn lỗi gốc**: nếu cleanup thất bại sau khi tác vụ thành công, nó ghi diagnostic nhưng không tự đổi status cuối thành failure. Với workflow cần bảo đảm không còn tài nguyên tạm, phải định nghĩa chính sách nghiêm ngặt hơn và chọn status khác `0` khi cleanup lỗi.

## 8. `SIGINT` và `SIGTERM`: đi qua EXIT cleanup

Trên Unix, terminal có thể gửi `SIGINT` (Ctrl-C) tới foreground process group; supervisor thường yêu cầu dừng bằng `SIGTERM`. Một script Bash có thể chuyển chúng thành đường thoát có kiểm soát:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/signal-lab.XXXXXXXX")" || exit 1
  file="$dir/work.txt"

  cleanup() {
    code=$?
    trap - EXIT
    rm -f -- "$file" || :
    rmdir -- "$dir" || :
    exit "$code"
  }

  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  printf 'work\n' > "$file" || exit 2
  sleep 1
)
```

`130` và `143` là các mã theo quy ước shell Unix thường gặp cho INT/TERM; không phải hợp đồng số cho mọi OS/runtime. Handler nhận signal có thể bị trì hoãn nếu Bash đang đợi một foreground command. Terminal có thể đồng thời gửi signal tới nhiều process thuộc foreground group. Không xem việc cài trap là bảo đảm có thể ngắt tức thì mọi tác vụ con.

## 9. Tình huống `trap`/`finally` không thể chạy

| Sự kiện | Handler có cơ hội chạy? | Phương án bổ sung |
|---|---|---|
| Kết thúc bình thường | Thường có | EXIT trap hoặc finally |
| `exit` chủ động | Thường có | Giữ mã lỗi gốc |
| `SIGINT`/`SIGTERM` được xử lý | Có thể, phụ thuộc shell/timing | Chờ/dừng child đúng ownership |
| `SIGKILL` Unix | **Không** | Recovery job, supervisor |
| `SIGSTOP` Unix | **Không** trong lúc stop | Điều phối tiến trình ngoài |
| Mất điện/reboot | **Không** | Quản lý stale files/locks |
| Crash runtime | Không bảo đảm | Cleanup ngoài process |
| Windows terminate cưỡng bức | `finally` không bảo đảm | Task recovery của OS |

**Cleanup lúc process còn sống** và **phục hồi sau crash** là hai nhiệm vụ riêng. Một directory dùng làm lock có thể tồn tại sau process chết; một staging file có thể chưa được publish. Tuyệt đối không xử lý bằng cách quét/xóa toàn bộ `/tmp` hay thư mục chung; cần namespace, tuổi, ownership và quy tắc kiểm tra cẩn thận.

## 10. Handler phải chịu được tài nguyên chưa tạo hoặc đã dọn

```bash
cleanup_owned_files() {
  local path

  for path in "$@"; do
    [[ -n $path ]] || continue

    if [[ -e $path || -L $path ]]; then
      rm -f -- "$path" || return 1
    fi
  done
}

# Trường hợp không có file: không xóa gì.
cleanup_owned_files
unset -f cleanup_owned_files
```

`-L` nhận cả symlink bị gãy. `rm` thường xóa chính symbolic link thay vì follow đích, nhưng đường dẫn cha vẫn có thể bị thay bằng symlink nếu actor khác có quyền ghi.

| Trạng thái | Cleanup đúng |
|---|---|
| File chưa tạo | Không xóa |
| File tạm thuộc script, đã đóng | Xóa file đã ghi nhận |
| File đang được child dùng | Chờ/dừng child đúng cách trước |
| Directory còn nội dung lạ | `rmdir` thất bại và báo |
| Artifact đã publish | Giữ lại |
| File cùng tên nhưng thuộc process khác | Không chạm tới |

**Idempotent** nghĩa là có thể gọi cleanup nhiều lần mà không phá trạng thái không thuộc quyền sở hữu. Không có nghĩa “file nào có tên giống vậy đều được phép xóa”.

## 11. Quote biến, dùng `--` và `-LiteralPath` nhưng vẫn xác minh ownership

Trong Bash:

```bash
path='./-draft report[1].txt'

# Cách truyền đường dẫn khi chắc chắn sở hữu:
# rm -- "$path"
# test -e "$path"
```

`"$path"` giữ space, wildcard và LF trong một argument. `--` là option terminator phổ biến nhưng **không phải mọi utility đều hỗ trợ**. `./` giúp tránh tên bắt đầu `-` bị hiểu thành option.

Trong PowerShell:

```powershell
$path = '.\-draft report[1].txt'

if (Test-Path -LiteralPath $path) {
    Write-Output 'Đã thấy tệp.'
}
```

`-LiteralPath` ngăn PowerShell hiểu `[1]` là wildcard pattern. Nhưng **đường dẫn literal vẫn có thể sai hoặc không được xóa**. Kiểm tra rồi sử dụng (TOCTOU) không thể ngăn actor khác thay file nếu parent directory không an toàn; với dữ liệu nhạy cảm phải ưu tiên exclusive-create, kiểm soát quyền và API handle thích hợp.

## 12. Khi cleanup cũng lỗi, status cuối nên là gì?

Có hai yêu cầu dễ xung đột: **không che lỗi gốc** và **không tuyên bố thành công khi cleanup quan trọng thất bại**.

Ví dụ Bash chọn chính sách: ưu tiên mã gốc nếu đã lỗi; nếu tác vụ thành công nhưng cleanup thất bại, dùng một mã ứng dụng khác `0`:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/status-lab.XXXXXXXX")" || exit 1
  file="$dir/result.txt"

  finish() {
    original=$?
    trap - EXIT
    cleanup_failed=0

    rm -f -- "$file" || cleanup_failed=1
    rmdir -- "$dir" || cleanup_failed=1

    if (( cleanup_failed != 0 )); then
      printf 'Không dọn xong tài nguyên\n' >&2
      if (( original == 0 )); then original=3; fi
    fi
    exit "$original"
  }

  trap finish EXIT
  printf 'data\n' > "$file" || exit 2
)
```

Trong ví dụ, `3` là **mã do ứng dụng chọn**, không phải một mã lỗi hệ thống chuẩn. Trong thực tế, cần log cả lỗi tác vụ lẫn lỗi cleanup mà không lộ dữ liệu nhạy cảm.

**Chụp `$?` ở câu đầu trong handler.** Nếu in log hoặc xóa file trước, bạn có thể chỉ đọc trạng thái của lệnh cleanup cuối và che lỗi cần báo cho CI.

## 13. Đóng descriptor và chờ child trước khi xóa file

Một file trên Unix vẫn có thể được process sử dụng qua FD sau khi tên đường dẫn đã bị unlink. Trên Windows, thao tác xóa có thể bị chặn bởi sharing mode của handle.

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/fd-lab.XXXXXXXX")" || exit 1
  file="$dir/data.txt"

  cleanup_fd() {
    code=$?
    trap - EXIT
    exec 3>&- || :
    rm -f -- "$file" || printf 'Không xóa được file lab\n' >&2
    rmdir -- "$dir" || printf 'Không dọn được thư mục lab\n' >&2
    exit "$code"
  }
  trap cleanup_fd EXIT

  exec 3>"$file" || exit 2
  printf 'record\n' >&3
  write_code=$?
  exec 3>&-

  printf 'Write status=%s\n' "$write_code"
)
```

`exec 3>...` gắn FD 3 với file; `exec 3>&-` đóng FD này. Trong ứng dụng có dữ liệu quan trọng, **write status không bảo đảm durable storage**; cần xử lý lỗi flush/close và đồng bộ tùy filesystem.

Nếu một child đang ghi vào cùng tệp, phải chờ hoặc dừng child mà workflow sở hữu **trước khi** dọn đường dẫn. Không tự kill theo tên process, vì có thể có nhiều process khác cùng tên.

## 14. Dọn child process theo đúng PID/handle đã tạo

```bash
(
  child=''

  cleanup_child() {
    code=$?
    trap - EXIT
    if [[ -n $child ]]; then
      kill -TERM "$child" 2>/dev/null || :
      wait "$child" 2>/dev/null || :
    fi
    exit "$code"
  }

  trap cleanup_child EXIT

  sleep 2 &
  child=$!

  wait "$child"
  result=$?
  child=''
  printf 'Child đã kết thúc, status=%s\n' "$result"
)
```

`$!` ghi PID liên quan background job vừa tạo; `wait` chỉ chờ các child/job mà shell có quyền chờ. Sau khi `wait` hoàn tất, `child=''` tránh gửi signal vào PID cũ khi EXIT handler chạy. Một process có thể tạo nhiều grandchildren; **dừng parent không bảo đảm mọi descendant đều dừng**.

Với process thật, cần chính sách timeout, graceful stop, process group và quan hệ sở hữu. PID có thể tái sử dụng; không dùng PID được đọc từ file cũ mà chưa kiểm chứng owner/start time/namespace.

## 15. Tránh trap bị ghi đè bởi library và khác biệt scope

`source ./library.sh` thực thi file thư viện **trong shell hiện tại**; vì vậy nếu thư viện tự cài `trap cleanup EXIT`, nó có thể ghi đè handler của caller. Một thư viện tốt nên cung cấp hàm `acquire`/`release` hoặc wrapper giới hạn scope thay vì tự thay trap/`set -e` của cả phiên.

```bash
# KHÔNG làm như một side effect khi source library:
# trap 'rm -f -- "$shared_path"' EXIT
# cd /somewhere
# set -e
```

Lưu ý các ranh giới khác:

- Subshell `(...)` có thể có biến và trap riêng; thay đổi bên trong không tự quay lại shell cha.
- `$(command)` tạo command-substitution environment, có quy tắc riêng với trap và trạng thái trả về.
- Pipeline có thể chạy thành phần trong subshell; biến `count` tăng ở pipeline không nhất thiết còn giá trị tại caller.
- Nếu một script đã cài handler cho cùng signal, gọi `trap` lần nữa **không tự ghép thêm handler cũ**.

Khi nhiều thư viện phải giải phóng resource, nên có **một bộ điều phối cleanup** hoặc cấu trúc scope rõ và thứ tự release xác định. Với resource có phụ thuộc nhau, thường dừng consumer trước khi xóa producer output, rồi mới nhả khóa.

## 16. Đừng để lỗi pipeline bị che bởi cleanup hoặc log

```bash
producer() {
  printf 'partial\n'
  return 7
}

producer | cat
parts=("${PIPESTATUS[@]}")
printf 'Producer=%s Consumer=%s\n' "${parts[0]}" "${parts[1]}"
unset -f producer
```

Trong Bash mặc định, status tổng pipeline thường là status của thành phần cuối; `cat` trả 0 có thể che `producer` trả 7. `PIPESTATUS` cho mã từng thành phần khi chụp **ngay sau pipeline**. `pipefail` có thể đổi status tổng:

```bash
(
  set -o pipefail
  producer() { printf 'partial\n'; return 7; }

  producer | cat
  pipeline_code=$?
  printf 'Pipeline code=%s\n' "$pipeline_code"
)
```

Nếu các byte đã được ghi vào staging trước khi producer thất bại, **đừng publish chỉ vì file tồn tại hoặc consumer thành công**. Lưu lỗi sớm, validate output và để cleanup không ghi đè status cần trả cho runner.

## 17. Khóa phải giải quyết mutual exclusion, không chỉ tạo file

Một tệp có hậu tố `.lock` **không tự trở thành khóa**.

```bash
# MẪU SAI, có race giữa check và create:
# if [[ ! -e "$lock_file" ]]; then
#   touch "$lock_file"
#   update_shared_report
# fi
```

Hai process có thể cùng kiểm tra thấy file chưa tồn tại trước khi process nào tạo file. Muốn chống chạy đồng thời, cần thao tác có tính nguyên tử hoặc primitive locking được hỗ trợ:

| Cơ chế | Ý tưởng | Giới hạn |
|---|---|---|
| `flock`/OS file lock | Giành quyền lock qua FD/file handle | Advisory/cooperative; phụ thuộc OS/filesystem |
| `mkdir` một đường dẫn chung | Chỉ một bên tạo directory chưa tồn tại | Crash để lại stale directory; recovery phải an toàn |
| File marker thường | Chỉ thông báo trạng thái | **Không** chống race |
| Database lock/lease | Giao thức lưu trữ có đồng bộ | Cần hiểu transaction, lease và fencing |
| Distributed lock service | Điều phối nhiều host | Cần xử lý clock, network partition, fencing token |

Không dùng một cơ chế local lock để tuyên bố an toàn giữa nhiều host nếu backing storage không hỗ trợ semantics cần thiết. Khi tất cả worker không tuân cùng protocol, advisory lock không ngăn writer khác chỉnh sửa dữ liệu.

## 18. Bash: cơ chế `flock` gắn với file descriptor

Trên Linux phổ biến có tiện ích `flock` (util-linux); BSD hoặc các môi trường khác có thể có triển khai khác, còn macOS không nên mặc định có CLI `flock`. Mẫu sau dùng thư mục riêng chỉ để **minh họa lifecycle của FD và khóa**, không phải lock path chia sẻ giữa các bản chạy khác nhau:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/flock-lab.XXXXXXXX")" || exit 1
  lock_file="$dir/work.lock"

  cleanup_lock_lab() {
    code=$?
    trap - EXIT
    exec 9>&- || :
    rm -f -- "$lock_file" || :
    rmdir -- "$dir" || :
    exit "$code"
  }
  trap cleanup_lock_lab EXIT

  if ! command -v flock >/dev/null 2>&1; then
    printf 'Máy không có tiện ích flock\n' >&2
    exit 0
  fi

  exec 9>>"$lock_file" || exit 2

  if flock -n 9; then
    printf 'Đã lấy exclusive lock trên FD 9\n'
    # Critical section ngắn, không chỉnh dữ liệu dùng chung.
    flock -u 9 || exit 3
  else
    printf 'Khóa đang được giữ\n' >&2
    exit 4
  fi
)
```

- `exec 9>>...` mở FD 9, với `>>` không truncate nội dung file nếu nó đã tồn tại.
- `flock -n 9` thử lấy khóa, trả failure nếu không giành được ngay.
- `flock -u 9` chủ động unlock; đóng FD cũng là bước quan trọng của lifecycle.
- `flock` cần được mọi worker tham gia tuân thủ cùng **lockfile ổn định**.

**Trong production**, lock path phải là **cùng một đường dẫn được bảo vệ** giữa các tiến trình muốn loại trừ nhau, chứ không là thư mục ngẫu nhiên cho từng phiên như bài minh họa. **Không xóa một lockfile ổn định ngay khi thả flock nếu còn đối thủ có thể chờ hoặc đang giữ FD**: unlink và recreate có thể tạo hai inode/lock độc lập (*split lock*). Mẫu trên chỉ xóa lockfile vì nó được tạo trong thư mục lab riêng, không có contender dùng chung.

Một FD bị duplicate/kế thừa có thể khiến khóa còn tồn tại sau khi process gốc tưởng đã release; semantics cụ thể tùy OS và loại file lock. Hãy kiểm soát việc truyền FD cho child, không chỉ xóa tên đường dẫn.

## 19. Bash: khóa dựa trên tạo directory bằng `mkdir`

Nếu filesystem hỗ trợ tạo directory nguyên tử theo cách thông thường, `mkdir` trên **một lock path cố định** có thể làm thao tác giành quyền:

```bash
# Pseudocode ứng dụng trong runtime directory do user quản lý:
# lock_dir="$private_runtime_directory/report.lock"
#
# if mkdir -- "$lock_dir" 2>/dev/null; then
#     # Chỉ process tạo được directory là owner.
#     # Lưu metadata rồi làm việc ngắn.
#     :
# else
#     # Khóa đã có hoặc mkdir lỗi: PHẢI phân biệt nguyên nhân.
#     exit 4
# fi
```

Khác với `test ! -e` rồi `touch`, hành động tạo directory xảy ra thành **một bước cấp phát**. Nhưng `mkdir` vẫn có thể thất bại vì permission, I/O error hoặc parent không tồn tại, không chỉ vì lock đã có.

### Bài mẫu đầy đủ trong thư mục độc lập

```bash
(
  umask 077
  root="$(mktemp -d "${TMPDIR:-/tmp}/mkdir-lock.XXXXXXXX")" || exit 1
  lock_dir="$root/report.lock"
  owned=0

  cleanup() {
    code=$?
    trap - EXIT
    if (( owned )); then
      rm -f -- "$lock_dir/owner.txt" || :
      rmdir -- "$lock_dir" || :
    fi
    rmdir -- "$root" || :
    exit "$code"
  }
  trap cleanup EXIT

  if mkdir -- "$lock_dir"; then
    owned=1
    printf 'pid=%s\n' "$BASHPID" > "$lock_dir/owner.txt" || exit 2
    printf 'Đang giữ khóa directory do lab tạo.\n'
  else
    printf 'Không giành được khóa; cần kiểm tra lý do\n' >&2
    exit 4
  fi
)
```

Trong bài này, `root` là private temp directory nên không có contention với job khác: mục tiêu là kiểm tra **ownership và cleanup**. Trong production, đặt `lock_dir` ở một runtime directory ổn định có quyền chặt, chia sẻ đúng giữa các contenders.

Directory lock có thể bị bỏ lại sau crash. Không tự động xóa khóa vì một file `owner.txt` ghi PID trông có vẻ cũ: PID có thể tái sử dụng, chủ cũ có thể ở namespace/host khác hoặc chưa thực sự dừng.

## 20. Xử lý stale lock phải chống race và “hai chủ sở hữu”

**Stale lock** là tài nguyên lock vẫn tồn tại dù chủ hợp lệ đã dừng hoặc không còn giữ quyền theo hợp đồng. Nhưng từ bên ngoài thường không thể chứng minh điều ấy chỉ bằng **một PID và tuổi file**.

Các câu hỏi bắt buộc:

1. Lock này thuộc **host, namespace và filesystem** nào?
2. Metadata có owner, start time, instance/job ID hoặc token đủ để đối chiếu không?
3. Process cùng PID hiện nay có phải process đã tạo lock không?
4. Có process đang chờ/đang giữ lock theo protocol khác không?
5. Nếu xóa lock rồi chủ cũ tiếp tục chạy, liệu hai writer có cùng publish không?

**Không dùng đoạn tự động:**

```bash
# KHÔNG CHẠY: sai về ownership và có race:
# if ! kill -0 "$(cat "$lock_dir/pid")" 2>/dev/null; then
#   rm -rf "$lock_dir"
# fi
```

`kill -0` chỉ kiểm tra khả năng nhìn thấy/quyền một PID ở thời điểm đó; failure không chứng minh process chết (có thể thiếu quyền), success không chứng minh đúng owner (có thể tái sử dụng PID). Giữa kiểm tra và xóa còn có race.

Với trường hợp recovery khó, dùng **lease với fencing token**, lock service hoặc thao tác transactional mà writer cũ không thể commit sau khi hết quyền. Nếu chỉ có directory lock nội bộ, phải có quy trình điều tra/thu hồi có ownership rõ và tránh tự dọn trong lúc tác vụ khác đang chạy.

## 21. Khi cleanup và unlock cần thứ tự cụ thể

Tùy tài nguyên, thứ tự release có thể quyết định tính đúng đắn. Ví dụ một worker đang giữ lock khi ghi report:

```text
1. Giành khóa được hỗ trợ.
2. Mở staging file riêng.
3. Ghi và flush/close dữ liệu.
4. Validate đầy đủ; publish bằng cơ chế thích hợp.
5. Xóa staging chưa publish và tệp tạm khác.
6. Nhả khóa khi không còn shared state cần bảo vệ.
7. Trả mã kết quả và diagnostics cho caller.
```

Nếu nhả lock **trước khi** hoàn tất publish/cleanup của shared state, một worker khác có thể bắt đầu trên dữ liệu chưa nhất quán. Nếu giữ lock xuyên suốt network call chậm không cần thiết, sẽ tạo contention; cần khoanh đúng **critical section**.

Một lock được nhả khi **một FD đóng** không tự đồng nghĩa dữ liệu đã được ghi bền vững xuống storage. Mutex/lock giải quyết mutual exclusion; durability/atomic replace/checksum là hợp đồng khác.

## 22. Publish artifact: staging và file chính thức không có cùng ownership

Ví dụ một quy trình sinh JSON:

```text
private-workdir/
  ├── report.partial
  └── validate.log

published/
  └── report.json
```

`report.partial` là dữ liệu nháp có thể dọn khi thất bại; `report.json` đã publish **không** được dọn chỉ vì trap cuối script chạy.

Quy trình:

- Tạo staging trong directory riêng hoặc cùng filesystem với đích khi cần atomic rename.
- Ghi đầy đủ, close/flush và xác thực schema.
- Thực hiện bước commit/replace đã được thiết kế cho OS/filesystem.
- Chỉ đánh dấu artifact thành công **sau khi** bước commit báo thành công.
- Cleanup những tài nguyên **vẫn thuộc quyền tạm**; không xóa artifact mới publish.

**Không mặc định `mv`/`Move-Item` giữa mọi đường dẫn là atomic.** Trên cùng filesystem, rename có thể atomic theo điều kiện; khác filesystem, thao tác có thể chuyển thành copy+delete. Windows/Unix cũng khác trong trường hợp destination tồn tại hoặc file đang được mở.

## 23. Khác biệt giữa “đã xóa tên” và “đã giải phóng tất cả tài nguyên”

Trên Unix, khi `rm` unlink đường dẫn, những process còn mở descriptor có thể tiếp tục đọc/ghi inode đó, và disk space chưa chắc được trả ngay. Trên Windows, sharing mode có thể ngăn xóa file vẫn đang mở.

Do đó, cleanup cần xem:

- Child/process nào vẫn sử dụng handle?
- Có bao nhiêu FD/stream được giữ?
- File có đang chờ flush hoặc bị lock?
- Có thread/job khác đang sử dụng cùng shared state?
- Handler có dọn **theo thứ tự ngược với acquire** nếu các tài nguyên phụ thuộc nhau không?

Một file biến mất khỏi thư mục **không chứng minh** mọi tiến trình đã dừng hoặc storage đã được flush. Sử dụng logging và kiểm tra status theo từng lớp.

## 24. PowerShell: `try/finally` quản lý cleanup theo phạm vi

PowerShell có cấu trúc `try/catch/finally`. `finally` thường chạy khi chương trình rời khối `try`, kể cả thành công hoặc có terminating error được xử lý:

```powershell
$resourceOpened = $false

try {
    $resourceOpened = $true
    Write-Output 'Xử lý tài nguyên mô phỏng.'
}
catch {
    Write-Warning "Operation error: $($_.Exception.Message)"
    throw
}
finally {
    if ($resourceOpened) {
        Write-Output 'Dọn tài nguyên mô phỏng.'
    }
}
```

`finally` **không phải bảo đảm sau SIGKILL, crash, mất điện hoặc terminate process cưỡng bức**. Nó gắn với luồng điều khiển PowerShell còn thực thi được.

Một cmdlet PowerShell có thể phát **non-terminating error** rồi tiếp tục; `catch` không tự bắt mọi lỗi kiểu ấy. Với bước bắt buộc thành công, dùng `-ErrorAction Stop` khi cmdlet hỗ trợ:

```powershell
try {
    Get-Item -LiteralPath './file-khong-ton-tai-005.txt' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Output "Không đọc được item: $($_.Exception.Message)"
}
finally {
    Write-Output 'finally được thực hiện khi thoát khối.'
}
```

`-ErrorAction Stop` là common parameter của nhiều cmdlet, **không phải option dành cho mọi native executable**. Khi gọi native, cần chụp `$LASTEXITCODE` đúng thời điểm.

## 25. Tạo và dọn thư mục tạm bằng PowerShell

Ví dụ này dùng thư mục tạm với tên GUID, chỉ tạo đúng một tệp rồi dọn không đệ quy:

```powershell
$root = Join-Path ([IO.Path]::GetTempPath()) (
    'cleanup-lab-' + [guid]::NewGuid().ToString('N')
)
$file = Join-Path $root 'report[demo].txt'
$created = $false

try {
    [void][IO.Directory]::CreateDirectory($root)
    $created = $true

    $encoding = [System.Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText($file, 'example', $encoding)

    Get-Item -LiteralPath $file -ErrorAction Stop |
        Select-Object Name, Length
}
finally {
    if ($created) {
        try {
            if (Test-Path -LiteralPath $file -PathType Leaf) {
                Remove-Item -LiteralPath $file -Force -ErrorAction Stop
            }
            Remove-Item -LiteralPath $root -ErrorAction Stop
        }
        catch {
            Write-Warning "Cleanup không hoàn tất: $($_.Exception.Message)"
        }
    }
}
```

- `[IO.Path]::GetTempPath()` chọn đường dẫn tạm theo .NET/OS; với script đặc quyền phải bảo vệ parent path và quyền.
- Tên GUID có xác suất trùng rất nhỏ, nhưng `CreateDirectory` không phải exclusive-create fail-if-exists; **đừng coi đây là một lock**.
- `-LiteralPath` giữ nguyên ký tự `[demo]` thay vì diễn giải wildcard.
- Không dùng `-Recurse`: nếu directory còn dữ liệu bất ngờ, cleanup nên báo để điều tra.
- `[System.Text.UTF8Encoding]::new($false)` tạo UTF-8 không BOM, tránh phụ thuộc mặc định Windows PowerShell 5.1 và PowerShell 7+.

Trong môi trường có actor khác kiểm soát temp root, chỉ GUID và quoting là chưa đủ để đảm bảo không có symlink/path race. Cần secure-open/exclusive-create và ACL phù hợp.

## 26. `Dispose()` dùng để đóng tài nguyên .NET đúng thời điểm

`FileStream`, `StreamWriter` và nhiều kết nối .NET là những đối tượng có thể `Dispose()`. Không nên đợi garbage collector tự dọn file handles:

```powershell
$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'stream-lab-' + [guid]::NewGuid().ToString('N')
)
$stream = $null
$file = Join-Path $dir 'bytes.bin'

try {
    [void][IO.Directory]::CreateDirectory($dir)
    $stream = [IO.File]::Open(
        $file,
        [IO.FileMode]::CreateNew,
        [IO.FileAccess]::Write,
        [IO.FileShare]::None
    )

    $bytes = [byte[]](65, 66, 67)
    $stream.Write($bytes, 0, $bytes.Length)
    $stream.Flush()
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
    if ([IO.File]::Exists($file)) {
        [IO.File]::Delete($file)
    }
    if ([IO.Directory]::Exists($dir)) {
        [IO.Directory]::Delete($dir, $false)
    }
}
```

`FileMode.CreateNew` yêu cầu file chưa tồn tại; `FileShare.None` hạn chế chia sẻ handle theo .NET/OS. `Dispose` đóng stream để không giữ file mở khi cleanup tên đường dẫn.

**Cảnh báo:** nếu `Dispose()` ném exception, các bước xóa sau đó có thể không chạy. Production nên bọc từng bước release bằng `try/catch` riêng, ghi nhận lỗi cleanup và quyết định lỗi nào phải trả cho caller. Nếu bước xử lý gốc đã lỗi, một exception mới trong `finally` còn có thể che lỗi đó.

Trong PowerShell, `using` là directive/khái niệm phạm vi khác; **không** tự suy nó có cùng tác dụng tự `Dispose` như `using` statement của C#. Dùng `try/finally` một cách tường minh.

## 27. Không để lỗi trong cleanup che exception ban đầu

```powershell
$handle = $null

try {
    throw 'Bước xử lý thất bại.'
}
catch {
    Write-Warning "Primary failure: $($_.Exception.Message)"
    throw
}
finally {
    if ($null -ne $handle) {
        try {
            $handle.Dispose()
        }
        catch {
            Write-Warning "Cleanup failure: $($_.Exception.Message)"
        }
    }
}
```

Ở đây `throw` gốc được truyền ra caller. Cleanup tự xử lý warning nên không thay thế exception gốc. Ví dụ chỉ mô phỏng lỗi, không mở hay xóa file thật.

Nếu cleanup là **điều kiện bắt buộc thành công**, không được luôn biến lỗi cleanup thành warning; cần một error contract ở entrypoint để phản ánh status cuối. Ngược lại, nếu tác vụ đã thất bại, nên giữ nguyên nguyên nhân chính và đính kèm tình trạng cleanup để chẩn đoán.

## 28. PowerShell: `FileShare.None` và khóa bằng handle

`FileStream` với `FileShare.None` có thể là thành phần trong một **exclusive-file-open protocol** giữa các process đồng ý sử dụng cùng lock path. Ví dụ lab an toàn:

```powershell
$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'lock-lab-' + [guid]::NewGuid().ToString('N')
)
[void][IO.Directory]::CreateDirectory($dir)
$lockFile = Join-Path $dir 'lock.bin'
$handle = $null

try {
    $handle = [IO.File]::Open(
        $lockFile,
        [IO.FileMode]::OpenOrCreate,
        [IO.FileAccess]::ReadWrite,
        [IO.FileShare]::None
    )

    Write-Output 'Đang giữ file handle độc quyền.'
}
finally {
    if ($null -ne $handle) {
        $handle.Dispose()
    }
    if ([IO.File]::Exists($lockFile)) {
        [IO.File]::Delete($lockFile)
    }
    [IO.Directory]::Delete($dir, $false)
}
```

Bài dùng directory riêng, nên **không minh họa contention thật**. Với ứng dụng cần khóa nhiều phiên, lockfile phải nằm ở **đường dẫn ổn định được bảo vệ**, được mọi process cùng sử dụng. Không tự xóa lockfile ổn định sau nhả handle nếu còn contenders: unlink/recreate có thể khiến các tiến trình khóa các đối tượng filesystem khác nhau.

`FileShare.None` không đồng nghĩa với `flock` trên mọi OS/runtime, đặc biệt với NFS, SMB, filesystem đặc thù hoặc process không tuân theo locking protocol. Kiểm thử semantic trên môi trường thực tế trước khi dùng để bảo vệ dữ liệu chung.

## 29. `FileShare.None`, `flock` và mutex không đồng nhất

| Primitive | Mô hình | Điều cần xác minh |
|---|---|---|
| Bash `flock` | File lock liên quan descriptor | Cùng inode/filesystem, các writer hợp tác |
| Bash `mkdir` | Tạo directory độc quyền | Atomicity và cách nhận diện stale lock |
| PowerShell `FileShare.None` | Chế độ chia sẻ file qua .NET/OS | Semantics Windows/Unix, filesystem |
| Named mutex | Đồng bộ giữa thread/process | Namespace, owner, quyền và abandoned state |
| Distributed lease | Điều phối qua service | Expiry, fencing, network partition |

Không giả định Bash writer dùng `flock` sẽ tự bị PowerShell writer dùng `FileShare.None` chặn trên mọi OS. Muốn phối hợp nhiều ngôn ngữ, phải chọn **một protocol chung đã kiểm thử**, hoặc dùng cơ sở dữ liệu/queue có transaction và quyền rõ.

Một process không tuân thủ advisory locking vẫn có thể sửa file. Lock không thay thế ACL hay kiểm soát writer.

## 30. Cleanup PowerShell job khác cleanup process hệ điều hành

`Start-Job` trả một **job object**, không phải PID. Một job thường được quản lý bằng `Wait-Job`, `Receive-Job` và `Remove-Job`:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 200
    [pscustomobject]@{ Result = 'OK' }
}

try {
    $null = Wait-Job -Job $job
    $output = Receive-Job -Job $job -ErrorAction Stop
    Write-Output "Result=$($output.Result)"
    Write-Output "State=$($job.State)"
}
finally {
    if ($null -ne $job) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
            $null = Wait-Job -Job $job
        }
        Remove-Job -Job $job -ErrorAction SilentlyContinue
    }
}
```

- `Wait-Job` chờ công việc, **không bảo đảm kết quả nghiệp vụ hợp lệ**.
- `Receive-Job` lấy output và lỗi do job phát; job `Completed` không tự bằng native exit 0.
- `Remove-Job` xóa job record của phiên, không phải lệnh xóa file trên đĩa.
- `Stop-Job` dừng job được quản lý, nhưng không tự bảo đảm mọi native grandchildren đã chết.

**Không dùng job Id như process PID.** Khi dừng nhầm bằng `Stop-Process -Id $job.Id`, bạn có thể nhắm một OS process không liên quan.

## 31. Child process PowerShell phải được quản lý theo Process object

`Start-Process` tạo process OS; `-PassThru` trả Process object khi phù hợp. Với `-Wait -PassThru`, có thể lấy `ExitCode` sau khi hoàn tất:

```powershell
# Mẫu dành cho executable tin cậy và arguments đã kiểm tra:
# $process = Start-Process -FilePath $trustedExe -ArgumentList $trustedArgs -Wait -PassThru
# $code = $process.ExitCode
```

`Start-Process -ArgumentList` có quy tắc quote/ghép đặc thù. Truyền mảng không tự bảo đảm argv giữ nguyên ranh giới trong mọi OS/PowerShell version.

Nếu cần dừng child, lưu Process object/PID **ngay khi tạo** và xác minh owner. `Stop-Process` có thể dừng ứng dụng thật mà không cho code graceful cleanup. **Đừng thử `Stop-Process -Id $PID`** vì đó là PowerShell đang làm việc. Dừng parent cũng không mặc nhiên dừng mọi child/grandchild trên mọi OS.

## 32. PowerShell `trap` không phải Bash `trap SIGTERM`

Trên Unix, Bash có `trap INT TERM` và foreground process groups; trên Windows, console events, cancellation, process termination và task scheduler có mô hình khác.

- `try/finally` là lựa chọn tốt cho cleanup khi **control flow còn hoạt động**.
- Từ khóa `trap` trong PowerShell dùng để xử lý **lỗi ngôn ngữ**, không phải bản sao Bash signal trap.
- `Register-EngineEvent PowerShell.Exiting` có lifecycle riêng, không bảo đảm chạy sau force-kill.
- Host có thể có cancel hooks hoặc .NET `CancelKeyPress`, nhưng semantics khác nhau giữa console/runner.
- CI có thể graceful-stop trước, rồi buộc terminate khi timeout; lúc đó `finally` có thể không chạy.

Vì vậy cần **recovery bên ngoài process** cho file staging, stale lock hoặc artifact dở sau crash. Không dùng một handler PowerShell duy nhất để tuyên bố có thể chống mọi trường hợp host bị kill.

## 33. Trong CI, cancellation và retry làm tăng yêu cầu cleanup

```text
Acquire lock
   ↓
Create private staging
   ↓
Generate → Validate
   ↓
Publish only when all mandatory steps succeeded
   ↓
Release handles → Delete staging → Release lock
   ↓
Return explicit exit status to CI
```

Đường đi lỗi phải tách biệt với đường đi thành công:

- **Cancellation:** runner có thể graceful-stop rồi buộc kill sau timeout, nên handler có thể không kịp chạy.
- **Retry:** run mới không được đọc staging do run trước để lại nếu chưa qua validation.
- **Concurrency:** hai job cập nhật cùng output cần một lock/transaction có phạm vi đúng.
- **Identity:** mỗi attempt nên có run/attempt ID; PID không là ID nghiệp vụ bền vững.
- **Ownership:** chỉ xóa file và child của attempt đang cleanup.
- **Durability:** lock không bảo đảm data đã flush; tên file đã move không tự chứng minh dữ liệu hợp lệ.
- **Secrets:** không ghi mật khẩu, token hoặc toàn bộ môi trường vào diagnostics.
- **Exit status:** không để dòng log cuối trả 0 che lỗi đã xảy ra.

Với job định kỳ, có thể cần một **recovery task riêng** xử lý staging cũ theo namespace, owner và retention policy. Không áp dụng `rm -rf` trên thư mục temp chung chỉ vì thấy file đã lâu không đổi.

## 34. Chọn cơ chế cleanup đúng theo loại tài nguyên

| Nhu cầu | Bash/Unix | PowerShell/.NET |
|---|---|---|
| Tạo thư mục tạm | `mktemp -d`, `umask` | TempPath + GUID/secure create |
| Dọn khi scope thoát | `trap ... EXIT` | `try/finally` |
| Xử lý tín hiệu/hủy | `trap INT TERM` theo shell/TTY | Host-specific cancellation, finally nếu còn chạy |
| Bảo toàn lỗi | Chụp `$?` trước cleanup | ErrorRecord, `$LASTEXITCODE` đúng thời điểm |
| Đóng handle | `exec N>&-` hoặc close API | `Dispose()` |
| Lock | `flock` hoặc directory lock | FileStream/mutex hoặc protocol thống nhất |
| Child OS process | `$!` và `wait`, signal đúng phạm vi | Process object và `WaitForExit` |
| Job | Bash `jobs`/`wait` | `Start-Job`, `Wait-Job`, `Receive-Job` |
| Xóa path có wildcard | Quoting, `--` khi tool hỗ trợ | `-LiteralPath` |
| Chạy lâu dài qua reboot | Service manager/scheduler | Task Scheduler/service/orchestrator |
| Recovery sau crash | Ngoài process, có owner/retention | Ngoài process, có owner/retention |

Đây không phải bản dịch cú pháp từng ô. Atomicity, lock ownership, error status và khả năng chạy handler khác nhau theo OS, filesystem và runtime.

## 35. Bài thực hành A: Bash tạo, sử dụng và dọn tệp tạm

Bài chỉ thao tác trong thư mục mới do `mktemp` tạo, không xóa đệ quy:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX")" || exit 1
  file="$dir/report.txt"

  cleanup() {
    code=$?
    trap - EXIT
    rm -f -- "$file" || :
    rmdir -- "$dir" || :
    exit "$code"
  }

  trap cleanup EXIT

  printf 'one\ntwo\n' > "$file" || exit 2
  printf 'Nội dung file tạm:\n'
  cat "$file" || exit 3

  printf 'Kết thúc xử lý.\n'
)
```

**Kỳ vọng:** nhìn thấy `one` và `two`, không còn directory tạm sau khi subshell hoàn tất. Phần cleanup chỉ nhắm tới đúng file và directory vừa tạo.

**Biến thể an toàn:** thêm `exit 7` **bên trong subshell**, sau dòng `cat`; sau khi subshell kết thúc, chụp `$?` ở shell cha. Kết quả phải phản ánh `7` dù handler đã xóa tài nguyên thành công. Không đặt `exit 7` trực tiếp ở terminal cha.

## 36. Bài thực hành B: Bash cleanup khi lỗi xuất hiện giữa chừng

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/failure-lab.XXXXXXXX")" || exit 1
  file="$dir/work.txt"

  finish() {
    original=$?
    trap - EXIT
    rm -f -- "$file" || :
    rmdir -- "$dir" || :
    printf 'Cleanup đã chạy, mã gốc=%s\n' "$original" >&2
    exit "$original"
  }
  trap finish EXIT

  printf 'partial\n' > "$file" || exit 2
  printf 'Mô phỏng bước bắt buộc thất bại\n' >&2
  exit 7
)
simulation_status=$?

printf 'Status cuối được giữ: %s\n' "$simulation_status"
```

Bài cố tình trả mã `7` ở **subshell**; người học kiểm tra thông báo cleanup và `simulation_status`. File output đã được tạo một phần nhưng không được dùng làm artifact thành công.

**Câu hỏi:** nếu thay `exit "$original"` trong handler bằng `exit 0`, CI sẽ hiểu gì? Nếu cleanup của file cũng lỗi, chính sách nên giữ mã 7 hay tạo mã khác và tại sao?

## 37. Bài thực hành C: vòng đời khóa directory

Dùng một thư mục lab riêng để thực hành **giành quyền, đánh dấu owner và release**:

```bash
(
  umask 077
  root="$(mktemp -d "${TMPDIR:-/tmp}/lock-lesson.XXXXXXXX")" || exit 1
  lock_dir="$root/report.lock"
  owned=0

  cleanup() {
    code=$?
    trap - EXIT

    if (( owned )); then
      rm -f -- "$lock_dir/owner.txt" || :
      rmdir -- "$lock_dir" || :
    fi
    rmdir -- "$root" || :
    exit "$code"
  }
  trap cleanup EXIT

  if mkdir -- "$lock_dir"; then
    owned=1
    printf 'pid=%s\n' "$BASHPID" > "$lock_dir/owner.txt" || exit 2
    printf 'Đã giành khóa directory.\n'
  else
    printf 'Không giành được khóa.\n' >&2
    exit 4
  fi
)
```

Bài này dùng root riêng nên không kiểm tra cạnh tranh giữa nhiều process. Để làm khóa thực tế, mọi contender phải dùng **cùng một đường dẫn lock được bảo vệ**. Nếu process crash, directory lock còn sót; không tự xóa theo tuổi hoặc PID khi chưa có quy tắc nhận diện owner và chống race.

## 38. Bài thực hành D: PowerShell `try/finally` khi có lỗi

Chạy được trên Windows PowerShell 5.1 và PowerShell 7+ trong điều kiện filesystem bình thường:

```powershell
$folder = Join-Path ([IO.Path]::GetTempPath()) (
    'finally-lesson-' + [guid]::NewGuid().ToString('N')
)
$file = Join-Path $folder 'draft.txt'
$created = $false

try {
    [void][IO.Directory]::CreateDirectory($folder)
    $created = $true

    [IO.File]::WriteAllText($file, 'temporary')
    Write-Output "Đã tạo tệp tạm."

    # Cố tình mô phỏng lỗi nằm trong phạm vi try.
    throw 'Lỗi nghiệp vụ mô phỏng.'
}
catch {
    Write-Output "Đã bắt lỗi: $($_.Exception.Message)"
}
finally {
    if ($created) {
        if ([IO.File]::Exists($file)) {
            [IO.File]::Delete($file)
        }
        if ([IO.Directory]::Exists($folder)) {
            [IO.Directory]::Delete($folder, $false)
        }
        Write-Output 'Đã dọn các tệp lab.'
    }
}
```

**Kỳ vọng:** thông báo lỗi được `catch` xử lý và `finally` xóa đúng file/thư mục. Đoạn này **chỉ minh họa việc bắt lỗi**, nên vì exception đã được catch và không rethrow, caller/CI có thể coi script thành công. Trong entrypoint thật, nếu lỗi phải làm job fail, cần **`throw` lại hoặc trả exit code nonzero có chủ đích**.

Nếu lệnh cleanup ném exception, các bước cleanup tiếp theo có thể không chạy. Một ứng dụng nghiêm ngặt nên bắt lỗi của từng bước cleanup, bảo toàn lỗi gốc và ghi diagnostic tách riêng.

## 39. Bài thực hành E: PowerShell đóng `FileStream` trước khi xóa

```powershell
$folder = Join-Path ([IO.Path]::GetTempPath()) (
    'dispose-lesson-' + [guid]::NewGuid().ToString('N')
)
$stream = $null
$file = Join-Path $folder 'owned.bin'

try {
    [void][IO.Directory]::CreateDirectory($folder)
    $stream = [IO.File]::Open(
        $file,
        [IO.FileMode]::CreateNew,
        [IO.FileAccess]::Write,
        [IO.FileShare]::None
    )
    $bytes = [byte[]](0, 1, 2, 3)
    $stream.Write($bytes, 0, $bytes.Length)
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
    if ([IO.File]::Exists($file)) {
        [IO.File]::Delete($file)
    }
    if ([IO.Directory]::Exists($folder)) {
        [IO.Directory]::Delete($folder, $false)
    }
}
```

**Quan sát:** file được tạo bằng `FileMode.CreateNew`, process giữ một handle trong khối xử lý rồi đóng bằng `Dispose` trước khi xóa. Trên Windows, việc giữ handle mở với sharing mode không phù hợp có thể khiến thao tác xóa thất bại. Trên Unix, file-unlink behavior khác, nên **không suy từ việc xóa được tên file rằng handle đã được đóng**.

Bài chỉ dùng một thư mục ngẫu nhiên, không nhắm file hệ thống và không chạy `Stop-Process`.

## 40. Ma trận thử nghiệm trước khi áp dụng trong sản xuất

Nên kiểm tra ít nhất các trường hợp sau thay vì chỉ thử đường thành công:

| Kịch bản | Câu hỏi kiểm chứng | Kết quả mong đợi |
|---|---|---|
| Thành công bình thường | Có còn staging files? | Được dọn, artifact chính thức được giữ |
| Lỗi trước khi acquire | Handler có xóa nhầm không? | Không đụng tài nguyên chưa sở hữu |
| Lỗi ngay sau khi tạo thư mục | Có cleanup được directory rỗng không? | Có hoặc diagnostic rõ |
| Lỗi sau khi ghi một phần | Partial có bị publish không? | Không |
| Ctrl-C/TERM có handler | Handler có cố cleanup? | Có, trong giới hạn runtime |
| SIGKILL/forced terminate | Có quy trình recovery không? | Có, ngoài process |
| Cleanup cũng lỗi | Lỗi gốc còn được ghi nhận? | Có; status theo contract |
| Hai process giành lock | Có đúng một owner tại một thời điểm? | Có, theo protocol được kiểm thử |
| Process chết khi giữ directory lock | Có stale-lock policy? | Có, không xóa mù |
| Đường dẫn có space/`[`/`]` | File nào được nhắm tới? | Đúng literal path |
| File còn được child giữ | Có đợi/dừng đúng child không? | Có, không kill nhầm process |
| Run trong CI/container | Namespace/quyền/TTY có khác? | Có đánh giá và test đúng environment |

Chỉ ghi nhận test **đã thực sự chạy** khi có môi trường và bằng chứng xác minh. Một ví dụ cú pháp trong tài liệu chưa có nghĩa đã được kiểm thử trên mọi phiên bản OS.

## 41. Bảng chẩn đoán lỗi cleanup

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| File tạm vẫn còn sau `exit` | Trap chưa đăng ký, đăng ký quá muộn hoặc cleanup lỗi | Đăng ký sau acquire, ghi diagnostic |
| EXIT trap bị chạy sai scope | Trộn script/source/subshell hoặc handler ghi đè | Khoanh scope và quản lý trap tập trung |
| CI báo success dù xử lý lỗi | `rm`/`printf` cuối che status | Chụp `$?` đầu handler, trả mã đúng |
| `rm` xóa nhầm file | Biến path bị thay, thiếu ownership | Chỉ xóa resource đã tạo và xác minh |
| `rmdir` báo directory not empty | Có file lạ hoặc child còn ghi | Không tự thay bằng xóa đệ quy |
| `mktemp` không chạy | Utility/option khác theo OS | Kiểm tra triển khai và parent temp dir |
| Khóa không chặn hai process | Chỉ dùng file marker hoặc lockfile không chung | Dùng atomic-create/lock protocol |
| Khóa `flock` biến mất hoặc chậm nhả | FD đã đóng hoặc bị child kế thừa | Kiểm soát FD lifetime và child |
| Hai process cùng giữ “khóa” | Lockfile bị unlink/recreate | Không xóa stable lockfile khi có contenders |
| Directory lock tồn tại mãi sau crash | Directory không tự được OS xóa | Stale-lock recovery có xác thực |
| PID trong lockfile không còn | Process chết/khác namespace/thiếu quyền | Không tự suy an toàn để xóa lock |
| PowerShell không xóa được file | FileStream chưa Dispose hoặc thiếu quyền | Đóng handle, kiểm tra lỗi |
| PowerShell catch không chạy | Cmdlet phát non-terminating error | `-ErrorAction Stop` khi phù hợp |
| `finally` không chạy sau kill | Process bị chấm dứt cưỡng bức | Recovery ngoài process |
| `Remove-Job` không giải quyết child | Job record khác native process tree | Quản lý child riêng |
| Native failure bị bỏ qua | Chưa đọc `$LASTEXITCODE` | Chụp ngay sau native call |
| JSON output hỏng | Log cleanup bị ghi vào stdout | Tách stderr/Error/Information stream |
| Artifact dở được publish | Kiểm tra chỉ dựa trên file tồn tại | Validate status/schema và controlled commit |
| Chỉ lỗi trên Windows/macOS | Lock/path/encoding semantics khác | Test OS, version, filesystem thật |

Quy trình chẩn đoán hữu ích: **tài nguyên nào → ai tạo/giữ → handler có chạy không → đã xóa/nhả đúng thứ tự chưa → có race/khác OS không → status gốc và cleanup status được báo ra sao?**

## 42. Checklist dọn tệp tạm, khóa và tài nguyên

1. **Xác định chủ sở hữu** trước khi xóa file, đóng handle hay dừng process.
2. **Tạo temporary directory riêng** bằng primitive thích hợp; không dùng tên dễ đoán trong vùng dùng chung.
3. **Giới hạn quyền/ACL** và xác minh parent directory, nhất là script chạy với đặc quyền cao.
4. **Đăng ký cleanup ngay sau acquire**, không chờ đến cuối tác vụ.
5. **Chụp trạng thái lỗi trước cleanup**, giữ nguyên nguyên nhân chính khi các bước dọn cũng lỗi.
6. **Cho cleanup chạy an toàn với tài nguyên chưa cấp phát**, đã giải phóng hoặc còn nội dung bất ngờ.
7. **Quote đường dẫn Bash và dùng `-LiteralPath` trong PowerShell** khi cần.
8. **Không dùng `rm -rf` với đường dẫn chưa kiểm chứng**, không xóa toàn bộ temp directory dùng chung.
9. **Không coi file marker là lock**, và không dùng check-then-create thay atomic lock acquisition.
10. **Không unlink stable flock file khi còn contenders**, không xóa stale lock chỉ theo PID.
11. **Kiểm soát FD/handle lifecycle**, đóng/Dispose trước khi dọn và publish.
12. **Dừng/chờ child do mình tạo**, không kill theo tên process chung.
13. **Tách staging với published artifact**, không cho cleanup xóa dữ liệu đã commit.
14. **Nhớ giới hạn của SIGKILL/crash/power loss**; cần recovery ngoài process.
15. **Với PowerShell, xử lý non-terminating errors chủ đích**, không suy `catch` luôn chạy.
16. **Với CI, phản ánh failure bằng exit contract rõ ràng**; không dùng thông báo lỗi thay status.
17. **Kiểm thử concurrency, cancellation, cleanup failure và đường dẫn lạ** trên đúng OS/filesystem.
18. **Tránh leak secret trong argv, log và metadata khóa**; có chính sách retention cho staging nhạy cảm.

## 43. Câu hỏi tự kiểm tra

1. Vì sao dọn dẹp là một phần của tính đúng đắn, không chỉ là tối ưu dung lượng?
2. Khác nhau giữa “file tạm thuộc tôi” và “file có tên giống của tôi” là gì?
3. Khi process kết thúc, OS có tự xóa file tạm không?
4. `umask 077` giúp ích gì trong ví dụ Bash?
5. Vì sao nên dùng `mktemp -d` thay cho một tên directory cố định?
6. `trap ... EXIT` có chạy sau `SIGKILL` không?
7. Với Ctrl-C/TERM, vì sao handler có thể không chạy ngay lập tức?
8. Khi cleanup chạy, phải lấy `$?` lúc nào để không che mã lỗi gốc?
9. Vì sao cleanup failure có thể cần đổi exit code cuối khi tác vụ chính đã thành công?
10. Tính idempotent của cleanup có giới hạn bởi điều kiện nào?
11. Quoting `"$path"` có tự chứng minh file được phép xóa không?
12. `-LiteralPath` ngăn lớp lỗi nào của PowerShell?
13. Vì sao kiểm tra file `.lock` chưa tồn tại rồi `touch` không bảo đảm mutual exclusion?
14. `flock` gắn với tài nguyên nào và khi nào lock thường được nhả?
15. Vì sao không nên tự xóa stable flock file khi vẫn có contenders?
16. `mkdir` lock có ưu điểm gì và để lại vấn đề gì sau crash?
17. Tại sao `kill -0 PID` không chứng minh lock đã stale?
18. `SIGTERM` và `SIGKILL` khác nhau ra sao về khả năng cleanup?
19. Vì sao cần đóng file handle trước khi xóa file, nhất là trên Windows?
20. `try/finally` khác Bash `trap EXIT` về phạm vi như thế nào?
21. Khi nào `catch` PowerShell không nhận được lỗi của một cmdlet?
22. `Dispose()` giải phóng tài nguyên gì?
23. `FileShare.None` có là bản sao của `flock` trên mọi platform không?
24. `Remove-Job` và `Stop-Process` có cùng phạm vi không?
25. Vì sao không được publish report chỉ vì staging file đã tồn tại?
26. Nếu runner CI bị terminate cưỡng bức, cơ chế nào xử lý file tạm còn sót?
27. Hãy mô tả một kịch bản kiểm tra hai writer giành cùng khóa.
28. Để audit một lần cleanup lỗi, nên lưu gì mà không lộ secret?

**Gợi ý:** (1) còn liên quan khóa, dữ liệu dở và quyền; (2) ownership không suy từ tên; (3) không; (4) hạn chế quyền; (5) giảm đụng/race tên; (6) không; (7) timing và foreground child; (8) đầu handler; (9) cleanup là điều kiện bắt buộc; (10) chỉ với resource có ownership; (11) không; (12) wildcard parsing; (13) check-then-create race; (14) FD/file lock, nhả khi hết các descriptor liên quan; (15) có thể tạo nhiều inode khóa độc lập; (16) atomic-create nhưng stale directory; (17) PID reuse/permission/namespace; (18) TERM có thể xử lý, KILL không; (19) tránh giữ resource và sharing violations; (20) shell exit so với block scope; (21) non-terminating error; (22) handle/stream; (23) không; (24) không; (25) chưa đủ status/validation; (26) recovery ngoài process; (27) cùng path, chỉ một được vào critical section; (28) run ID, loại tài nguyên, owner, status và lỗi đã được lọc.

**Ghi nhớ:** cleanup đáng tin cậy phải có **quyền sở hữu rõ ràng, acquisition an toàn, release theo thứ tự, bảo toàn trạng thái lỗi và recovery sau crash**. Trong Bash, phối hợp `mktemp`, `umask`, `trap`, `wait` và locking protocol; trong PowerShell, dùng `try/finally`, `Dispose()`, `-LiteralPath` và quản lý job/process đúng tầng. Đừng dùng một lệnh xóa rộng, một PID cũ hoặc một tệp `.lock` thông thường thay cho thiết kế vòng đời tài nguyên.
