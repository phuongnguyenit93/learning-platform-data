# Giữ nguyên mã thoát sau thao tác dọn dẹp

> **Chương:** Tín hiệu và dọn dẹp
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script xử lý dữ liệu thất bại với mã thoát `7`. Trước khi kết thúc, nó xóa file tạm, đóng kết nối, ghi log rồi in `Cleanup completed`. Hệ thống CI lại báo **thành công**. Nguyên nhân không phải CI đọc sai: script đã **vô tình trả mã `0` của lệnh dọn dẹp hoặc ghi log**, thay vì mã `7` của công việc chính.

Đây là lỗi kinh điển khi viết shell script. Trên POSIX `sh` và Bash, `$?` luôn phản ánh trạng thái của lệnh/cấu trúc vừa hoàn thành theo quy tắc shell; mỗi lệnh tiếp theo đều có thể thay đổi nó. Với PowerShell, `$LASTEXITCODE` của chương trình native và `$?` Boolean lại có vai trò khác nhau. Trong CMD/batch, `%ERRORLEVEL%` cần được lưu đúng thời điểm và còn chịu ảnh hưởng của mở rộng biến trong khối `(...)`.

Mục tiêu của bài: **dọn dẹp dù thành công hay thất bại, nhưng giữ nguyên sự thật về kết quả công việc chính**. Ta sẽ xây các mẫu xử lý có chủ đích cho `trap EXIT`, tín hiệu `INT`/`TERM`, nhiều tiến trình nền, `set -e`, pipeline, PowerShell `try/finally` và CMD `exit /b`, đồng thời tách biệt chính sách khi **bản thân cleanup cũng thất bại**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một lệnh cleanup có thể che **mã thoát của tác vụ trước đó**.
2. Lưu `$?` vào biến **ngay sau công việc chính**, trước lệnh `echo`, `printf`, `rm` hoặc `wait` khác.
3. Trả đúng mã đã lưu bằng `exit "$status"` hoặc `return "$status"` theo ngữ cảnh.
4. Sử dụng `trap ... 0`/`trap ... EXIT` để dọn dẹp khi shell kết thúc và hiểu giới hạn của trap.
5. Viết exit handler lưu status **đầu tiên**, hạn chế tái nhập và dọn dẹp có kiểm tra.
6. Phân biệt **mã lỗi công việc**, **mã lỗi cleanup**, **mã tín hiệu** và chính sách status tổng.
7. Xử lý `set -e`, `if`, `!`, pipeline, `pipefail` và `PIPESTATUS` mà không làm mất mã gốc.
8. Thu mã thoát từng background job bằng `wait "$pid"` trước khi kết luận thành công.
9. Tránh cleanup xóa nhầm tài nguyên khi biến đường dẫn rỗng, sai hoặc do nguồn không tin cậy cung cấp.
10. Giải thích các giới hạn của trap trước `SIGKILL`, mất nguồn, crash và lệnh `exec`.
11. Giữ trạng thái của native command qua `finally` trong PowerShell và dùng `$LASTEXITCODE` đúng mục đích.
12. Giữ `ERRORLEVEL` qua `call`, `setlocal`, `endlocal` và `exit /b` trong CMD.
13. Kiểm thử các nhánh thành công, thất bại, lỗi cleanup và tín hiệu/hủy trong môi trường tách biệt.

## 2. Vì sao cleanup có thể biến thất bại thành thành công?

Ví dụ POSIX shell:

```sh
#!/bin/sh

sh -c 'exit 7'
printf 'Finished cleaning up\n'
```

Lệnh `sh -c 'exit 7'` trả `7`. Sau đó `printf` thông thường trả `0`. Nếu script kết thúc ngay sau `printf` mà không có `exit` rõ ràng, mã thoát cuối cùng thường là **`0`**, vì đó là status của lệnh cuối.

```mermaid
flowchart TD
    A["Công việc chính"] --> B["status = 7"]
    B --> C["printf / rm / cleanup"]
    C --> D["status mới = 0"]
    D --> E["Script kết thúc ngầm với 0"]
    E --> F["CI báo PASS sai"]
```

Sửa tối thiểu:

```sh
#!/bin/sh

sh -c 'exit 7'
work_rc=$?

printf 'Finished cleaning up\n'
exit "$work_rc"
```

Bây giờ script trả `7` dù `printf` trả `0`.

**Nguyên tắc nền tảng:** Trước khi thực thi lệnh có thể thay đổi status, hãy **chụp trạng thái mà bạn muốn giữ**. Khi hoàn tất cleanup, **trả lại chính trạng thái đã chụp**, không đọc `$?` muộn.

## 3. Phân biệt bốn loại trạng thái

| Loại | Ví dụ | Cần báo cho bên gọi thế nào? |
| --- | --- | --- |
| **Work status** | Công cụ xuất báo cáo trả `7`. | Thường là kết quả chính phải bảo toàn. |
| **Cleanup status** | Xóa tệp tạm thất bại, trả `1`. | Ghi nhận riêng; có chính sách có/không làm thay đổi status tổng. |
| **Cancellation/signal status** | Nhận SIGINT hoặc SIGTERM. | Theo hợp đồng CLI, thường là nonzero; không tùy tiện đổi về `0`. |
| **Infrastructure status** | Không tạo được temp directory hoặc không fork được. | Không được báo thành công, dù chưa bắt đầu tác vụ chính. |

Không phải mọi chương trình đều dùng `0`/nonzero theo cùng ý nghĩa nghiệp vụ. Một lệnh `grep` không tìm thấy mẫu có thể trả `1` mà không phải lỗi hạ tầng; một lệnh sao chép có bảng mã riêng. **Bộ cleanup không nên tự quyết định “đâu là lỗi nghiệp vụ”**: nó phải nhận mã đã được tác vụ điều phối phân loại.

## 4. `$?` là ảnh chụp tức thời, không phải lịch sử

Trong POSIX `sh` và Bash:

```sh
sh -c 'exit 7'
printf 'First: %s\n' "$?"

printf 'Some log line\n'
printf 'After logging: %s\n' "$?"
```

Khi shell mở rộng `"$?"` cho câu `printf` đầu, nó đọc status của `sh -c`. Sau khi `printf` hoàn thành, `$?` có thể trở thành `0`. Câu `printf` cuối sẽ thấy trạng thái của lệnh log gần nhất, không phải của tác vụ ban đầu.

### Mẫu nên dùng

```sh
run_work
work_rc=$?

log_result "$work_rc"
cleanup_resources
exit "$work_rc"
```

`run_work`, `log_result` và `cleanup_resources` là tên function minh họa, không phải builtin. Điều cốt lõi là **`work_rc=$?` phải nằm sát sau `run_work`**.

### Mẫu không nên dùng

```sh
run_work
cleanup_resources
work_rc=$?
exit "$work_rc"
```

Ở đây `work_rc` phản ánh **cleanup**, không phải công việc.

## 5. Chụp status bên trong `if` cho script dùng `set -e`

Nếu script đang bật `set -e`, một lệnh trả nonzero đứng độc lập có thể khiến shell thoát **trước khi kịp gán `rc=$?`**. Để xử lý lỗi có chủ đích, dùng cấu trúc điều kiện:

```sh
#!/bin/sh

set -e

if sh -c 'exit 7'; then
    work_rc=0
else
    work_rc=$?
fi

printf 'Cleanup is running\n'
exit "$work_rc"
```

`if` là ngữ cảnh shell cho phép lệnh điều kiện trả thất bại để chọn nhánh. Vì vậy, script có thể xử lý mã `7` thay vì thoát ngoài dự kiến.

**Đừng xem `set -e` là hệ thống xử lý lỗi đầy đủ.** Nó có nhiều ngoại lệ trong `if`, `while`, `until`, `&&`, `||`, `!`, pipeline và function; các shell cũng có khác biệt. Khi mã thoát quyết định an toàn dữ liệu, hãy quản lý status tường minh.

## 6. Không dùng `if ! command` rồi đọc `$?` như mã gốc

Xem mẫu:

```sh
if ! sh -c 'exit 7'; then
    rc=$?
    printf 'Status after ! = %s\n' "$rc"
fi
```

Toán tử `!` **đảo thành công/thất bại**. Trong nhánh `then`, `$?` phản ánh status **sau phép phủ định**, thường là `0`, không còn là mã `7` của tiến trình con.

Mẫu chính xác:

```sh
if sh -c 'exit 7'; then
    rc=0
else
    rc=$?
fi

printf 'Original status=%s\n' "$rc"
```

Với lệnh có nhiều loại nonzero, giữ nguyên số status đặc biệt quan trọng. **Không thu lỗi bằng cách phủ định rồi hy vọng `$?` vẫn là mã nguyên bản**.

## 7. Tác vụ thành công nhưng cleanup thất bại: chọn chính sách trước

Có ít nhất ba chính sách hợp lý:

| Chính sách | Công việc `0`, cleanup `9` | Công việc `7`, cleanup `9` |
| --- | --- | --- |
| **Luôn giữ work status** | Trả `0`, log cleanup warning. | Trả `7`, log cleanup warning. |
| **Cleanup thất bại làm job thất bại nếu work đã thành công** | Trả một mã lỗi cleanup được quy định, ví dụ `9`. | Vẫn trả `7` để giữ nguyên nhân chính. |
| **Trả mã tổng hợp chuẩn hóa** | Trả `1` nếu bất kỳ bước bắt buộc nào lỗi. | Trả `1`; log riêng work=`7`, cleanup=`9`. |

Không có một chính sách luôn đúng:

- Nếu cleanup chỉ xóa log tạm đã hết tác dụng, có thể **ưu tiên mã công việc** và ghi cảnh báo.
- Nếu cleanup giải phóng **lock bắt buộc** hoặc xác nhận dữ liệu đã được flush, thất bại của nó có thể khiến kết quả chung **không còn được xem là thành công**.
- Nếu hệ thống CI chỉ quan tâm pass/fail, có thể trả status chuẩn hóa nhưng vẫn cần log chi tiết để điều tra.

**Bài học này lấy “giữ nguyên mã thoát công việc” làm chính sách mặc định**, rồi trình bày cách mở rộng khi cleanup thực sự là một phần của giao dịch nghiệp vụ.

## 8. Mẫu không dùng trap: lưu work status rồi cleanup

Đơn giản và dễ kiểm soát nhất:

```sh
#!/bin/sh

if sh -c 'exit 7'; then
    work_rc=0
else
    work_rc=$?
fi

printf 'Begin cleanup\n' >&2

if sh -c 'exit 0'; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

printf 'Work=%s Cleanup=%s\n' "$work_rc" "$cleanup_rc" >&2
exit "$work_rc"
```

Đây là ví dụ **không sửa file**: tiến trình con chỉ trả mã mô phỏng. Script trả `7`, đồng thời log được cleanup=`0`.

Ưu điểm: status và đường điều khiển rõ ràng. Nhược điểm: nếu có nhiều nhánh `exit` sớm hoặc shell nhận tín hiệu trước khối cleanup, tài nguyên có thể không được dọn. Đó là lúc cần **exit trap**.

## 9. `trap`: đăng ký xử lý tại thời điểm rời shell

Trong POSIX shell, có thể dùng:

```sh
trap 'printf "Leaving script\n" >&2' 0
```

Điều kiện `0` là **exit condition** của `trap`: action được chạy khi shell kết thúc theo cách mà exit trap áp dụng. Trong Bash, người ta thường dùng tên dễ đọc:

```bash
trap 'printf "Leaving script\n" >&2' EXIT
```

`EXIT` phổ biến trong Bash và nhiều shell khác; khi cần mẫu **POSIX `sh`**, dùng điều kiện số `0` là cách rõ tính di động.

### Những thời điểm thường kích hoạt

- Script đi tới cuối và kết thúc bình thường.
- Script gọi `exit`.
- Một số kiểu kết thúc của shell do lỗi shell hoặc `set -e`, tùy ngữ cảnh.
- Sau handler tín hiệu thực hiện `exit`, nếu đã đăng ký exit trap.

### Không phải bảo đảm cleanup tuyệt đối

Exit trap **không chạy** khi tiến trình bị `SIGKILL`, gặp sự cố mất nguồn, kernel crash hoặc bị chấm dứt mà không thể thực thi shell handler. Tín hiệu `SIGTERM`/`SIGINT` cũng cần được xử lý có chủ đích nếu muốn điều chỉnh status và bảo đảm cleanup trong các ngữ cảnh mà shell có thể xử lý.

## 10. Exit trap có tự thay đổi status không?

Theo hành vi POSIX `trap`, `$?` khi bắt đầu thực thi action phản ánh status **trước khi trap chạy**, và sau action status của shell có các quy tắc bảo toàn theo chuẩn. Trong Bash, một exit trap đơn giản:

```bash
trap 'printf "Cleaning\n" >&2' EXIT
```

**không nhất thiết làm mã kết thúc của script thành `0` chỉ vì `printf` thành công**. Vì vậy không nên phát biểu rằng **mọi** exit trap đơn giản đều che lỗi.

Tuy nhiên, các tình huống sau vẫn gây mất mã dễ dàng:

1. Script **tự gọi cleanup trước khi thoát**, rồi kết thúc ngầm với status cleanup.
2. Handler có **`exit` không truyền mã gốc** hoặc `exit 0`.
3. Cleanup thực hiện lệnh lỗi dưới `set -e` và luồng handler không đạt tới câu trả status mong muốn.
4. Handler tự tính sai `$?` sau một lệnh khác.
5. Tín hiệu bị đổi sang một mã thành công do handler sai.

Do đó, với yêu cầu “mã thoát phải chính xác và có thể kiểm toán”, mẫu tốt là **chụp status ngay khi vào exit handler và `exit "$saved_rc"` rõ ràng**.

## 11. Exit handler POSIX: giữ mã đầu vào, cleanup và trả lại

Một mẫu cơ bản, không thao tác tệp thật:

```sh
#!/bin/sh

cleanup() {
    printf 'Cleanup step\n' >&2
    return 0
}

on_exit() {
    saved_rc=$?

    # Ngăn EXIT handler tự bị gọi lại trong đường cleanup.
    trap - 0

    if cleanup; then
        :
    else
        cleanup_rc=$?
        printf 'Cleanup failed: %s\n' "$cleanup_rc" >&2
    fi

    exit "$saved_rc"
}

trap 'on_exit' 0

# Công việc giả lập thất bại.
sh -c 'exit 7'
exit "$?"
```

Mã kết thúc dự kiến: **`7`**.

### Điểm then chốt

- `saved_rc=$?` là **lệnh đầu tiên** trong `on_exit`.
- `trap - 0` trả xử lý exit trap về mặc định, giúp tránh tái nhập trong các tình huống khó.
- `if cleanup; then ... else ... fi` cho phép **ghi nhận lỗi cleanup** mà không tự thay `saved_rc`.
- `exit "$saved_rc"` là kết quả cuối cùng gửi cho caller.

Mẫu này thể hiện chính sách **ưu tiên work status**. Nếu cleanup thất bại mà nghiệp vụ yêu cầu job thất bại dù work thành công, phải tính lại status theo quy tắc được công bố; không được lén thay mã.

## 12. Vì sao lưu `$?` đầu tiên trong trap là bắt buộc?

So sánh hai action:

```sh
# Sai về ý định bảo toàn work status:
trap 'printf "Cleaning\n" >&2; rc=$?; exit "$rc"' 0
```

Ở đây `rc` được gán **sau `printf`**, nên có thể là `0` dù công việc trước đó thất bại.

```sh
# Đúng hướng:
trap 'rc=$?; printf "Cleaning\n" >&2; exit "$rc"' 0
```

Ở đây `rc` được lưu trước mọi lệnh khác. Với script đủ lớn, đặt logic trong function `on_exit` sẽ dễ kiểm thử và ít lỗi quoting hơn.

### Cẩn thận với command substitution và subshell

Nếu lưu status ở ngoài trap nhưng lại dùng một chuỗi `$(...)` chứa nhiều lệnh không được kiểm soát, status bạn nhìn thấy sau đó có thể là status của **lệnh cuối trong substitution**, không phải lệnh mà bạn muốn giữ. Xác định rõ ranh giới của từng công việc.

## 13. `trap - 0` và nguy cơ handler bị tái nhập

Trong POSIX shell:

```sh
trap - 0
```

khôi phục action mặc định của exit condition. Tương đương cách viết rõ tên trong các shell hỗ trợ:

```bash
trap - EXIT
```

Mục đích của việc reset trong exit handler là tránh những tình huống `exit` trong cleanup hoặc sự kiện khác khiến handler chạy lại ngoài ý định. Trên các shell thông thường, exit trap không nhất thiết tự lặp lại mỗi khi dùng `exit` bên trong handler; thao tác reset vẫn làm **ý định một lần** rõ hơn.

Một guard khác có thể là cờ `cleanup_started`, nhưng bản thân cờ không thay thế bảo vệ khỏi các tín hiệu bất đồng bộ. Đối với script nhiều tín hiệu hoặc tiến trình con, phải thiết kế lifecycle và reentrancy riêng.

### Không vô điều kiện reset tất cả signal trap

Reset `INT`/`TERM` quá sớm trong cleanup có thể khiến tín hiệu thứ hai chấm dứt handler giữa lúc đang xóa file hoặc giải phóng tài nguyên. Ngược lại, bỏ qua tín hiệu vô hạn cũng có thể làm một job kẹt. Cần chính sách hủy và deadline thay vì một công thức chung cho mọi tình huống.

## 14. `return` trong function cleanup có nghĩa gì?

Trong POSIX `sh`, `return N` dùng trong function hoặc sourced script theo quy tắc shell, còn `exit N` kết thúc shell/script hiện tại.

```sh
cleanup() {
    printf 'Cleanup attempted\n' >&2
    return 9
}

if cleanup; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

printf 'Cleanup status=%s\n' "$cleanup_rc"
```

`cleanup` có thể trả `9` nhưng **script caller vẫn tiếp tục**.

Không viết một function cleanup tái sử dụng mà kết thúc bằng `exit` ở nhiều nhánh, nếu bạn muốn exit handler hoặc caller quyết định status cuối. Hàm cleanup nên **trả lỗi**, còn caller/trap quyết định **có thay đổi mã tổng hay không**.

### Một điểm dễ nhầm

Nếu cuối function là:

```sh
cleanup() {
    rm -f "$file"
    printf 'Done\n'
}
```

status function thường là của `printf`, không tự bảo toàn status lỗi của `rm`. Nếu việc xóa file là bắt buộc, kiểm tra nó và `return` rõ ràng:

```sh
cleanup() {
    if rm -f "$file"; then
        printf 'Cleanup succeeded\n' >&2
        return 0
    else
        rc=$?
        printf 'Cleanup failed: %s\n' "$rc" >&2
        return "$rc"
    fi
}
```

Biến `file` ở đây phải được tính và xác minh trước; **không** áp dụng câu `rm` trực tiếp cho một đường dẫn chưa được kiểm soát.

## 15. Ví dụ cleanup có file tạm nhưng không xóa tùy tiện

Trên nhiều Unix-like có tiện ích `mktemp`, ta có thể tạo file tạm riêng:

```sh
#!/bin/sh

tmp_file=

cleanup() {
    if [ -n "$tmp_file" ]; then
        if rm -f "$tmp_file"; then
            printf 'Temporary file removed\n' >&2
        else
            rc=$?
            printf 'Cannot remove temp file, code=%s\n' "$rc" >&2
            return "$rc"
        fi
    fi
    return 0
}

on_exit() {
    saved_rc=$?
    trap - 0

    if cleanup; then
        :
    else
        cleanup_rc=$?
        printf 'Cleanup warning: %s\n' "$cleanup_rc" >&2
    fi

    exit "$saved_rc"
}
trap 'on_exit' 0

tmp_file=$(mktemp "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX") || exit 3
printf '%s\n' 'Temporary demo data' > "$tmp_file" || exit 4

# Giả lập lỗi xử lý, để xem exit trap vẫn xóa file tạm.
sh -c 'exit 7'
exit "$?"
```

### Điều kiện an toàn của ví dụ

- `mktemp` là tiện ích phổ biến trên GNU/BSD, **không phải giao diện chuẩn POSIX được bảo đảm đồng nhất**. Kiểm tra khả năng hỗ trợ trước khi triển khai.
- File được tạo trong directory do chương trình chọn từ `TMPDIR` hoặc `/tmp`; giá trị `TMPDIR` phải đáng tin theo môi trường.
- `tmp_file` mặc định rỗng. Nếu tạo file thất bại, cleanup không được xóa một đường dẫn ngẫu nhiên.
- `rm -f` chỉ được gọi cho **một đường dẫn file đã được tạo**, không dùng `rm -rf`, không xóa một thư mục bất kỳ.
- Nếu file có thể bị thay thế qua symlink giữa các bước, cần đánh giá rủi ro và quyền directory; shell string check không phải khóa chống race.
- Mẫu minh họa bảo toàn work status. Nếu xóa file tạm là bắt buộc vì dữ liệu nhạy cảm, chính sách xử lý cleanup failure phải chặt hơn.

**Không dùng `trap 'rm -rf "$DIR"' EXIT` làm mẫu chung** khi `DIR` có thể rỗng, thuộc đường dẫn ngoài phạm vi, là symlink hoặc chịu ảnh hưởng dữ liệu người dùng.

## 16. Lệnh `exit` tường minh và kết thúc tự nhiên

Có hai đường kết thúc phổ biến:

```sh
do_work
work_rc=$?
cleanup
exit "$work_rc"
```

và:

```sh
trap 'on_exit' 0
do_work
exit "$?"
```

Dạng thứ hai tạo một điểm cleanup chung: `exit "$?"` truyền status công việc vào exit trap, handler bảo toàn nó.

### Nếu code chỉ “rơi xuống cuối file”?

Ở POSIX shell, status kết thúc của script thường là status của lệnh cuối được thực thi, nhưng một chuỗi điều khiển nhiều nhánh có thể làm điều này khó dự đoán. Với script có hợp đồng rõ cho CI, kết thúc bằng:

```sh
exit "$work_rc"
```

giúp người đọc không phải suy từ một lệnh log, một nhánh `if` hoặc một function cuối.

### Nếu script được source?

`exit` trong file được **source** có thể kết thúc **shell caller**, vì source chạy trong shell hiện tại. Một thư viện shell dự định được `. file.sh` không nên tự đăng ký exit trap và `exit` tùy tiện; caller cần quản lý vòng đời hoặc function sử dụng `return` khi phù hợp.

## 17. Xử lý tín hiệu INT và TERM nhưng giữ kết quả hủy

Một shell script có thể được yêu cầu dừng khi người dùng nhấn Ctrl+C hoặc hệ thống điều phối gửi tín hiệu kết thúc. Trong Unix-like:

- `SIGINT` thường liên quan hành động ngắt.
- `SIGTERM` là yêu cầu kết thúc có thể được handler xử lý.
- `SIGKILL` **không thể bị bắt hoặc bỏ qua**.

Một chính sách CLI thường dùng mã `130` khi hủy bởi INT và `143` khi TERM, dựa trên quy ước `128 + signal number` ở nhiều môi trường Unix/Bash. **Đây là quy ước phổ biến, không phải bảo đảm mã số tín hiệu giống nhau trên mọi nền tảng.** Trong script demo dưới đây, ta **chọn tường minh** các mã đó.

```sh
#!/bin/sh

cleanup() {
    printf 'Cleanup from exit handler\n' >&2
    return 0
}

on_exit() {
    saved_rc=$?
    trap - 0
    if cleanup; then
        :
    else
        printf 'Cleanup also failed\n' >&2
    fi
    exit "$saved_rc"
}

trap 'on_exit' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Demo running; complete normally\n'
exit 0
```

Nếu shell thực sự nhận và xử lý INT/TERM bằng handler, `exit 130`/`exit 143` kích hoạt đường dọn dẹp chung qua trap `0`. Những công việc thực tế đang chạy ở foreground hoặc background có thể nhận tín hiệu khác shell; **không giả định mọi lần Ctrl+C đều đi qua đúng nhánh và mã giống nhau** mà chưa thử trên hệ điều hành/shell mục tiêu.

## 18. Tín hiệu không bảo đảm cleanup hoàn tất

`trap` không phải transaction. Trong các tình huống sau, cleanup có thể không chạy hoặc không chạy xong:

- Process bị `SIGKILL`.
- Máy mất nguồn hoặc kernel crash.
- Hệ thống cưỡng bức kết thúc sau deadline.
- Process shell bị lỗi nghiêm trọng.
- Trong handler, lệnh cleanup bị treo hoặc nhận một tín hiệu khác.
- Tài nguyên ngoài máy (network share, server) không còn truy cập được.

Vì thế, nếu phải giữ an toàn tài nguyên lâu dài, cần bổ sung:

1. Thư mục tạm có tên riêng và quyền phù hợp.
2. Cơ chế lease/TTL cho tài nguyên từ xa.
3. Job khởi động sau có khả năng **phát hiện trạng thái dang dở**.
4. Cleanup có thể chạy lại (*idempotent*) nếu bị ngắt giữa chừng.
5. Quy trình vận hành để kiểm tra và dọn tài nguyên không được giải phóng.
6. Deadline và theo dõi khi cleanup bị treo.

**Giữ nguyên mã thoát là một phần của tính đúng, không thay thế cơ chế phục hồi sau sự cố.**

## 19. Tại sao cleanup nên idempotent?

Một thao tác *idempotent* có thể được gọi lại mà không tạo thêm thay đổi không mong muốn sau lần thành công đầu tiên. Ví dụ, xóa một **file tạm đúng phạm vi sở hữu** bằng `rm -f "$tmp_file"` có thể phù hợp vì file đã không còn thì thao tác tiếp thường vẫn thành công.

Nhưng những cleanup sau **không tự idempotent**:

- Hoàn tiền vào tài khoản bằng một giao dịch không có idempotency key.
- Gửi email “job failed” nhiều lần.
- Gọi API hủy đơn hàng mà backend xử lý khác nhau theo mỗi lần gọi.
- Ghi một bản ghi log nghiệp vụ mới trong bảng tính phí.

Nếu cleanup có side effect bên ngoài, phải có **hợp đồng gọi lặp**, xử lý retry và bảo toàn trạng thái riêng. Đừng đặt tất cả thao tác tùy ý vào `trap` rồi cho rằng không cần kiểm thử.

## 20. Hủy job nền: `exit` không tự bảo đảm mọi child đã xong

Ví dụ:

```sh
sleep 5 &
child_pid=$!

printf 'Started child %s\n' "$child_pid"

# Script có thể exit trước khi child hoàn tất.
```

Shell có thể để child tiếp tục tùy cách quản lý process và môi trường. **`break` khỏi vòng** hoặc `exit` khỏi script điều phối không phải lệnh hủy tất cả child.

Nếu tài nguyên tạm đang được child sử dụng, cleanup xóa tài nguyên quá sớm có thể làm job hỏng giữa chừng. Một chiến lược cần có:

- Theo dõi PID **do chính script tạo**.
- Dừng nhận job mới khi đang shutdown.
- Đợi child hoàn tất, hoặc yêu cầu hủy theo chính sách.
- Chỉ xóa tài nguyên sau khi xác định child không còn cần dùng.
- Bảo toàn **mã thất bại của công việc và status của các child** theo hợp đồng.

Không sử dụng `kill -9` với PID tự suy đoán hoặc process group không được xác định quyền sở hữu; có thể chấm dứt nhầm tiến trình.

## 21. `wait "$pid"` cũng thay đổi `$?`

Với job nền:

```sh
sh -c 'exit 7' &
first=$!

sh -c 'exit 0' &
second=$!

if wait "$first"; then
    first_rc=0
else
    first_rc=$?
fi

if wait "$second"; then
    second_rc=0
else
    second_rc=$?
fi

printf 'First=%s Second=%s\n' "$first_rc" "$second_rc"
```

Lúc này có hai status riêng. Không được đọc `$?` ở cuối rồi kết luận “mọi child đều thành công”, vì lệnh cuối có thể là `printf` hoặc `wait` của child thành công.

### Quy tắc thu lỗi

- Lưu `$!` ngay sau `&`.
- Đợi từng PID trong shell sở hữu job.
- Thu mã qua nhánh `if wait ...; then ... else rc=$?; fi`.
- Tổng hợp theo chính sách: lỗi đầu tiên, lỗi cuối, hoặc status chuẩn hóa.
- Khi bắt đầu cleanup, đảm bảo các child được quản lý đã được xử lý hoặc hủy/đợi theo chính sách.

`wait` không đối số có thể chờ các child, nhưng không cung cấp một danh sách status lỗi hữu ích cho mọi child; với yêu cầu chính xác, phải lưu PID.

## 22. Cleanup sau nhiều job: giữ lỗi đầu tiên

Một mẫu POSIX đơn giản không tạo file:

```sh
#!/bin/sh

overall=0

sh -c 'exit 7' &
pid_a=$!

sh -c 'exit 0' &
pid_b=$!

sh -c 'exit 9' &
pid_c=$!

for pid in "$pid_a" "$pid_b" "$pid_c"; do
    if wait "$pid"; then
        :
    else
        rc=$?
        if [ "$overall" -eq 0 ]; then
            overall=$rc
        fi
        printf 'Child %s failed with %s\n' "$pid" "$rc" >&2
    fi
done

printf 'Cleanup after all children\n' >&2
exit "$overall"
```

Theo thứ tự `wait` trên, script trả `7`. Đây là **lỗi đầu tiên được thu**, không nhất thiết là child đầu tiên **thật sự kết thúc lỗi**.

Nếu cần báo cáo từng job, giữ `(job_id, pid, status)` trong một cấu trúc dữ liệu phù hợp hoặc ghi một báo cáo an toàn rồi trả mã tổng hợp. Đừng để một `wait` của child thành công sau cùng che lỗi child trước đó.

## 23. `set -e` và cleanup: vấn đề không chỉ nằm ở trap

Một script có thể dùng:

```sh
set -e
do_work
cleanup
```

Nếu `do_work` trả nonzero trong ngữ cảnh `errexit` có hiệu lực, shell có thể **thoát ngay** và không chạy `cleanup` thông thường. Nếu cleanup được thực thi bởi exit trap, nó vẫn chịu các vấn đề status và lỗi handler cần quản lý.

Mẫu an toàn hơn khi cần tiếp tục xử lý:

```sh
if do_work; then
    work_rc=0
else
    work_rc=$?
fi

if cleanup; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

exit "$work_rc"
```

Khi dùng `set -e`, đặt lệnh có thể thất bại vào các **nhánh điều kiện tường minh** giúp tránh việc script bỏ qua cleanup chỉ vì một status dự kiến.

### Đừng “tắt hết kiểm tra lỗi” bằng `|| true` bừa bãi

```sh
do_work || true
```

làm danh sách lệnh thường trả thành công. Nếu không lưu status trước, thông tin lỗi có thể mất. Chỉ dùng cách này khi bạn **thật sự quyết định bỏ qua lỗi đó** và có hợp đồng rõ ràng.

## 24. `trap ERR` của Bash không thay thế exit trap

Bash hỗ trợ `ERR` trap:

```bash
trap 'printf "An error was detected\n" >&2' ERR
```

Nhưng `ERR` trap có điều kiện kích hoạt phụ thuộc ngữ cảnh của `errexit`, bao gồm các ngoại lệ trong `if`, `while`, `&&`, `||`, `!` và một số cấu trúc khác. Việc kế thừa ERR trap vào function, command substitution và subshell có quy tắc riêng, liên quan tùy chọn như `errtrace`/`set -E`.

**Không giả định một `ERR` trap sẽ chạy cho mọi nonzero trong mọi tình huống.**

Phân vai hợp lý:

- **`ERR`** (riêng Bash): quan sát/chẩn đoán những lỗi phát sinh ở ngữ cảnh phù hợp.
- **`EXIT`/`0`**: thực hiện cleanup theo đường shell kết thúc.
- **Biến `work_rc`/`saved_rc`**: giữ kết quả thực của công việc.
- **`INT`, `TERM`**: chính sách hủy, nếu script cần.

Nếu muốn thông báo lỗi với file và dòng, có thể dùng biến Bash `BASH_SOURCE`, `LINENO`, nhưng đó là tính năng Bash, không phải POSIX `sh` portable và không tự giải quyết đúng mọi stack trong function/subshell.

## 25. Pipeline: status cuối có thể che lỗi producer

Trong POSIX shell:

```sh
sh -c 'exit 7' | cat
printf 'Pipeline status=%s\n' "$?"
```

Theo quy tắc pipeline thông thường, status của pipeline có thể là status của lệnh **cuối cùng**, ở đây là `cat`, và có thể là `0`. Cleanup có thể bảo toàn **đúng status của pipeline**, nhưng status pipeline ấy đã không phản ánh thất bại của producer.

Đây là hai lớp vấn đề riêng:

1. **Xác định status công việc cần bảo toàn.**
2. **Giữ status đó khi cleanup.**

Một exit trap không thể tự phục hồi mã `7` nếu script đã không thu được nó từ pipeline.

### Bash `pipefail`

Bash cung cấp:

```bash
set -o pipefail

sh -c 'exit 7' | cat
pipeline_rc=$?

printf 'Pipeline status=%s\n' "$pipeline_rc"
```

Với `pipefail`, status pipeline phản ánh lệnh thất bại bên phải nhất, hoặc `0` nếu mọi lệnh thành công. **Không phải POSIX `sh` nào cũng hỗ trợ `pipefail`**. Một số shell có tính năng tương tự, nhưng phải kiểm tra runtime mục tiêu.

## 26. `PIPESTATUS`: chụp mảng mã ngay sau pipeline trong Bash

Bash có mảng đặc biệt `PIPESTATUS` giữ status các lệnh thành phần của pipeline vừa hoàn tất.

```bash
#!/usr/bin/env bash

sh -c 'exit 7' | cat
statuses=("${PIPESTATUS[@]}")

printf 'Producer status=%s\n' "${statuses[0]}"
printf 'Consumer status=%s\n' "${statuses[1]}"
```

Mấu chốt là:

```bash
statuses=("${PIPESTATUS[@]}")
```

phải được thực hiện **ngay sau pipeline**. Nếu chạy thêm một `echo` hoặc câu lệnh khác trước khi chụp, `PIPESTATUS` có thể đã thay đổi.

Sau đó, bạn có thể quyết định mã chính của job:

```bash
overall=0

for rc in "${statuses[@]}"; do
    if ((rc != 0)) && ((overall == 0)); then
        overall=$rc
    fi
done

printf 'Cleanup follows\n' >&2
exit "$overall"
```

**Cảnh báo:** Mảng Bash không portable với `/bin/sh`. Nếu công cụ dùng pipeline phức tạp, phải chọn rõ Bash hoặc cơ chế khác để thu status từng bước.

## 27. Command substitution cũng cần kiểm tra status

Một pattern quen thuộc:

```sh
result=$(run_work)
work_rc=$?
```

Trong nhiều trường hợp thông thường, status của phép gán có command substitution là status của substitution cuối trong phép gán. Nhưng nếu bạn thêm command khác trong substitution:

```sh
result=$(
    run_work
    printf 'Extra output\n'
)
work_rc=$?
```

`work_rc` có thể phản ánh `printf`, không phản ánh `run_work`.

Để bảo toàn lỗi, thiết kế dữ liệu và điều khiển riêng:

```sh
if result=$(run_work); then
    work_rc=0
else
    work_rc=$?
fi
```

`run_work` phải có hợp đồng đầu ra rõ ràng. Nếu output có thể chứa newline hoặc byte bất kỳ, còn cần xác định định dạng; command substitution có quy tắc loại bỏ newline cuối và không phải một kênh binary tổng quát.

## 28. Log trong cleanup: không để log che mã gốc

Một function ghi log cũng có thể thất bại khi ổ đĩa đầy hoặc stderr bị đóng. Do đó:

```sh
saved_rc=$?

printf 'Task finished with code=%s\n' "$saved_rc" >&2
exit "$saved_rc"
```

đúng về thứ tự **chụp trước, log sau, trả mã đã lưu**.

Nếu định nghĩa:

```sh
log_failure() {
    printf 'Error: %s\n' "$1" >&2
}
```

đừng viết:

```sh
run_work
log_failure "$?"
exit "$?"
```

Ở dòng `exit`, `$?` đã trở thành status của `log_failure`, không phải `run_work`.

### Tách log khỏi stdout dữ liệu

Nếu CLI xuất JSON/CSV ra stdout, các dòng cleanup nên gửi tới stderr:

```sh
printf 'Cleaning resources\n' >&2
```

Như vậy, người dùng có thể redirect stdout để lấy dữ liệu còn stderr để chẩn đoán. Nhưng **stderr có thông điệp không đồng nghĩa status phải nonzero**; quan hệ pass/fail được quyết định bởi exit code theo hợp đồng.

## 29. Policy: cleanup lỗi có được thay status không?

Khi cleanup là một bước bắt buộc, có thể áp dụng quy tắc:

> Giữ nguyên work status nếu work đã lỗi; nếu work thành công nhưng cleanup lỗi, trả mã lỗi cleanup được chuẩn hóa.

Ví dụ POSIX shell:

```sh
if sh -c 'exit 0'; then
    work_rc=0
else
    work_rc=$?
fi

if sh -c 'exit 9'; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

final_rc=$work_rc

if [ "$final_rc" -eq 0 ] && [ "$cleanup_rc" -ne 0 ]; then
    final_rc=4
fi

printf 'Work=%s Cleanup=%s Final=%s\n' \
    "$work_rc" "$cleanup_rc" "$final_rc" >&2

exit "$final_rc"
```

Kết quả: work=`0`, cleanup=`9`, final=`4`. Mã `4` được **chọn làm mã lỗi cleanup của ứng dụng**, không phải tự động do hệ điều hành đặt.

Đây là **một chính sách khác** so với giữ nguyên work status trong mọi trường hợp. Phải nêu rõ trong tài liệu CLI/CI. Nếu chỉ yêu cầu bảo toàn tuyệt đối work status, không dùng nhánh override này.

## 30. Nguồn dữ liệu bí mật và quyền của file tạm

Cleanup thường xử lý file tạm chứa dữ liệu đầu vào, token hoặc kết quả trung gian. Một lệnh xóa chỉ thực sự an toàn khi biết **đúng đối tượng và quyền sở hữu**:

- Tránh tên cố định trong `/tmp` có thể bị chiếm trước.
- Ưu tiên tiện ích tạo file/thư mục duy nhất với quyền hạn phù hợp.
- Không ghi mật khẩu/token vào log cleanup.
- Không để đường dẫn do người dùng nhập tùy ý đi thẳng tới `rm -rf`.
- Tránh script với quyền cao xóa tài nguyên ở directory writable bởi người khác.
- Nếu xử lý dữ liệu nhạy cảm, việc `rm` thông thường không đảm bảo xóa an toàn mọi bản sao trên storage/backup.
- Với tài nguyên từ xa, cần chính sách revoke/TTL riêng; xóa file local không tự thu hồi credential đã sử dụng.

**Giữ mã thoát chính xác là điều kiện quan trọng để phát hiện cleanup failure**, nhưng bản thân nó không đủ chứng minh dữ liệu nhạy cảm đã được loại bỏ triệt để.

## 31. Cleanup theo từng pha và quy tắc thứ tự

Trong một pipeline thực tế, cleanup có thể gồm:

1. Ngừng nhận công việc mới.
2. Đợi hoặc hủy worker còn chạy.
3. Flush/đóng luồng dữ liệu.
4. Giải phóng lock.
5. Xóa file tạm thuộc phạm vi sở hữu.
6. Ghi summary/log.

Không phải bước nào cũng có thể thực hiện theo thứ tự tùy ý. Ví dụ, xóa file input tạm **trước khi** worker đang dùng nó hoàn tất có thể khiến worker lỗi. Ngược lại, đợi một worker treo mãi khiến cleanup không kết thúc; phải có deadline/cancellation policy nếu hệ thống yêu cầu.

### Status từng pha

Khi cần audit:

```text
work_rc=7
workers_rc=0
flush_rc=0
unlock_rc=9
temp_rc=0
final_rc=7
```

Đó là bản ghi minh họa. `final_rc` vẫn là `7` theo chính sách ưu tiên work status, nhưng log có thể chỉ ra lỗi unlock=`9` cần xử lý vận hành riêng.

Một **status duy nhất** không thể chứa mọi thông tin về nhiều pha. Dùng exit code để truyền kết quả ngắn gọn, còn log/báo cáo để lưu bối cảnh.

## 32. PowerShell: `$?` khác `$LASTEXITCODE`

Trong PowerShell:

- `$?` là **Boolean** cho biết lệnh/câu lệnh gần nhất thành công theo quy tắc PowerShell.
- `$LASTEXITCODE` thường giữ **mã số kết thúc của chương trình native gần nhất** hoặc một số cách gọi script đặc biệt.
- Một cmdlet chạy thành công sau lời gọi native có thể làm `$?` thành `$true` mà không làm `$LASTEXITCODE` đại diện cho cmdlet đó.
- `return` từ function gửi giá trị, không đặt exit code native giống `exit N`.

Ví dụ trên Windows:

```powershell
& $env:ComSpec /d /c 'exit /b 7'

$workCode = $LASTEXITCODE

Write-Output "Cleanup log"
exit $workCode
```

Ở đây `$env:ComSpec` thường trỏ tới `cmd.exe` trong Windows. Việc lưu `$LASTEXITCODE` ngay sau native command giúp giữ mã `7` trước khi gọi các cmdlet khác.

### Không dùng `$?` như mã số

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$ok = $?
$code = $LASTEXITCODE
```

`$ok` là kết quả Boolean, còn `$code` là `7` trong ví dụ. Nếu cần bảo toàn mã native gốc, dùng `$code`, không đổi Boolean thành `0/1` trừ khi đó là hợp đồng được chủ ý thiết kế.

## 33. PowerShell `try/finally`: cleanup không cần trap EXIT

PowerShell có cấu trúc:

```powershell
try {
    # Work
}
finally {
    # Cleanup
}
```

`finally` được dùng để đảm bảo logic dọn dẹp chạy khi rời khối `try` theo những đường thực thi bình thường và ngoại lệ mà runtime quản lý, **không phải bảo đảm tuyệt đối trước mọi tình huống process bị kill hoặc crash**.

### Bảo toàn native exit code qua finally

Ví dụ Windows, không sửa file:

```powershell
$workCode = 1

try {
    & $env:ComSpec /d /c 'exit /b 7'
    $workCode = $LASTEXITCODE
}
finally {
    Write-Information 'Cleanup completed' -InformationAction Continue
}

exit $workCode
```

Nếu lệnh native trả `7`, biến `$workCode` giữ giá trị đó. Lệnh trong `finally` không được lấy làm mã native thay thế.

**Lưu ý:** Nếu native invocation ném terminating error hoặc `finally` ném exception, luồng có thể không tới `exit $workCode`. Với yêu cầu bảo toàn status nghiêm ngặt, xử lý ngoại lệ cleanup có kiểm soát và có một đường kết thúc được xác định.

## 34. PowerShell: cleanup cũng có thể thất bại

Một mẫu đơn giản phân biệt work code và cleanup exception:

```powershell
$workCode = 1
$cleanupFailed = $false

try {
    & $env:ComSpec /d /c 'exit /b 7'
    $workCode = $LASTEXITCODE
}
finally {
    try {
        Write-Verbose 'Cleanup step' -Verbose

        # Demo: ném lỗi giả lập thay vì thao tác file thật.
        throw 'Simulated cleanup failure'
    }
    catch {
        $cleanupFailed = $true
        Write-Warning "Cleanup failed: $($_.Exception.Message)"
    }
}

Write-Output "WorkCode=$workCode CleanupFailed=$cleanupFailed"
exit $workCode
```

Dù cleanup lỗi, script vẫn kết thúc với `7` theo chính sách **ưu tiên work status**.

Nếu công việc trả `0` nhưng cleanup lỗi bắt buộc, có thể tính:

```powershell
$finalCode = $workCode

if ($finalCode -eq 0 -and $cleanupFailed) {
    $finalCode = 4
}

exit $finalCode
```

Đây là thay đổi hợp đồng có chủ đích. Không nên gọi `exit 0` trong `finally` để “bảo đảm job kết thúc êm” vì có thể che lỗi công việc chính.

## 35. PowerShell: terminating error, non-terminating error và native code

Trong PowerShell, không phải lỗi nào cũng ném terminating exception. Một số cmdlet phát **non-terminating error** và có thể tiếp tục. Vì vậy `catch` không nhất thiết bắt mọi lỗi nếu lệnh không được cấu hình để chuyển thành terminating error.

Ví dụ khi dọn file thật:

```powershell
try {
    Remove-Item -LiteralPath $tempFile -ErrorAction Stop
    $cleanupCode = 0
}
catch {
    $cleanupCode = 1
    Write-Warning "Cannot remove temporary file: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` yêu cầu nhiều lỗi của cmdlet trở thành terminating error để `catch` xử lý. `tempFile` phải là đường dẫn do script tạo và được xác thực, không phải input tùy ý.

### Cẩn trọng với native error behavior theo phiên bản

PowerShell 7 có các tùy chọn/hành vi nâng cao liên quan native-command error handling và `$PSNativeCommandUseErrorActionPreference` ở những phiên bản phù hợp. Khi viết script hỗ trợ PowerShell 5.1 và 7, đừng mặc định mọi native nonzero đều phát terminating exception giống cmdlet.

**Mẫu ổn định:** Gọi native command, lưu `$LASTEXITCODE` ngay, phân loại mã theo tài liệu tool; dùng `try/catch` cho lỗi khởi chạy/cmdlet, không thay thế bằng phỏng đoán từ log.

## 36. PowerShell `exit` trong `try`/`finally`: cần thận trọng

Cấu trúc:

```powershell
try {
    # Work
    exit 7
}
finally {
    # Cleanup
}
```

được PowerShell xử lý với cơ chế `finally` phù hợp nhưng khó kiểm soát hơn nếu cleanup cũng có nhánh `exit` hoặc ném lỗi. Đối với script tự động hóa cần status rõ, **ưu tiên một điểm `exit` cuối cùng** sau khi work và cleanup được xử lý, trừ khi bạn đã kiểm thử kỹ ngữ nghĩa của runtime cụ thể.

Một mẫu dễ kiểm toán:

```powershell
$workCode = 1

try {
    # Run work and assign a numeric status.
    $workCode = 7
}
finally {
    try {
        Write-Verbose 'Cleaning up' -Verbose
    }
    catch {
        Write-Warning $_.Exception.Message
    }
}

exit $workCode
```

Nếu cần bắt lỗi từ `try` rồi vẫn tiếp tục tới `exit`, thêm `catch` riêng để chuyển exception thành `workCode` hợp đồng; không nuốt lỗi rồi trả `0`.

## 37. CMD/batch: `%ERRORLEVEL%` cần được lưu trước cleanup

Trong CMD, một chương trình có thể trả mã vào `ERRORLEVEL`. Mẫu batch:

```bat
@echo off

cmd /d /c exit /b 7
set "work_rc=%ERRORLEVEL%"

echo Cleanup completed
exit /b %work_rc%
```

`set "work_rc=%ERRORLEVEL%"` chụp trạng thái ngay sau CMD con. `exit /b %work_rc%` trả mã đã lưu về caller mà không cố ý đóng toàn bộ Command Prompt tương tác.

### Vì sao không làm ngược lại?

```bat
cmd /d /c exit /b 7
echo Cleanup completed
exit /b %ERRORLEVEL%
```

Dòng cuối dựa vào trạng thái **sau cleanup**, không phải mã đã chụp. Một số builtin có thể không làm đổi `ERRORLEVEL` trong mọi trường hợp, nhưng dựa vào chi tiết đó là thiết kế dễ hỏng. Lưu mã ngay giúp hợp đồng rõ hơn.

## 38. CMD: `setlocal`, `endlocal` và bảo toàn mã

`setlocal` giới hạn phạm vi biến trong batch, nhưng **cũng có thể làm thay đổi `ERRORLEVEL`** khi được gọi với những tùy chọn. Do đó, nên bật `setlocal` ở đầu script trước công việc chính, rồi chụp status sau công việc.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7
set "work_rc=%ERRORLEVEL%"

call :cleanup
set "cleanup_rc=%ERRORLEVEL%"

echo Work=%work_rc% Cleanup=%cleanup_rc%
endlocal & exit /b %work_rc%

:cleanup
echo Cleanup step
exit /b 0
```

Ở đây:

1. `setlocal` chạy **trước** công việc.
2. `work_rc` được lưu ngay sau CMD con.
3. `call :cleanup` thực thi subroutine rồi quay về.
4. `cleanup_rc` được lưu riêng.
5. `endlocal & exit /b %work_rc%` dùng phép mở rộng `%work_rc%` **trước khi `endlocal` xóa biến local**, rồi trả mã `7`.

**Không đặt `exit /b 0` trong nhánh cleanup nếu bạn muốn status cuối của batch luôn là kết quả công việc chính.** Mỗi subroutine có mã riêng; script chính phải lựa chọn status để trả ra ngoài.

## 39. CMD: lỗi parse trong khối `(...)`

Trong CMD, `%VAR%` thường được mở rộng khi parser đọc **cả khối ngoặc**, trước khi lệnh bên trong chạy. Ví dụ dễ sai:

```bat
@echo off

(
    cmd /d /c exit /b 7
    set "work_rc=%ERRORLEVEL%"
    echo Captured=%work_rc%
)
```

Vì mở rộng sớm, `%ERRORLEVEL%` và `%work_rc%` có thể là **giá trị cũ**.

Có hai hướng xử lý:

1. **Chụp status ngoài khối**, như các mẫu trước.
2. Bật delayed expansion ở đầu batch rồi dùng `!ERRORLEVEL!`/`!work_rc!` trong khối.

Ví dụ:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

(
    cmd /d /c exit /b 7
    set "work_rc=!ERRORLEVEL!"
    echo Work status=!work_rc!
)

endlocal & exit /b %work_rc%
```

Delayed expansion có thể gây vấn đề với dữ liệu chứa dấu `!`. Chỉ bật nó khi hiểu dữ liệu và cú pháp; không dùng delayed expansion mù quáng với tên file/chuỗi đầu vào tùy ý.

## 40. Đối chiếu nhanh POSIX sh, Bash, PowerShell và CMD

| Mục tiêu | POSIX sh | Bash | PowerShell | CMD/batch |
| --- | --- | --- | --- | --- |
| Đọc mã tác vụ vừa chạy | `$?` | `$?` | `$LASTEXITCODE` với native command; `$?` Boolean | `%ERRORLEVEL%` trong ngữ cảnh phù hợp |
| Lưu mã | `rc=$?` | `rc=$?` | `$rc = $LASTEXITCODE` | `set "rc=%ERRORLEVEL%"` |
| Cleanup lúc shell exit | `trap '...' 0` | `trap '...' EXIT` | `try/finally` cho khối thực thi | Subroutine/đường ra chung |
| Kết thúc giữ mã | `exit "$rc"` | `exit "$rc"` | `exit $rc` | `exit /b %rc%` |
| Thu status nền | `wait "$pid"` | `wait "$pid"`, tính năng mở rộng | `Wait-Job`/process `ExitCode` tùy cơ chế | Hạn chế; nên dùng công cụ quản lý khác |
| Pipeline lỗi ở bước trước | Phải thu riêng theo thiết kế | `pipefail`, `PIPESTATUS` | Pipeline object/native có quy tắc riêng | Pipeline CMD có thể che status lệnh trước |
| Tín hiệu hủy | `trap INT TERM`, có giới hạn | `trap`, `ERR`, `EXIT` | Event/process cancellation riêng | Ctrl+C, `taskkill`, cơ chế Windows riêng |

**Không sao chép nguyên ví dụ của một shell sang shell khác.** Cú pháp và mô hình lỗi khác nhau dù mục tiêu “giữ status sau cleanup” giống nhau.

## 41. CI/CD: status cuối mới là hợp đồng với runner

Phần lớn runner điều phối job dựa vào **mã thoát của process chính** mà step khởi chạy. Vì vậy:

- Công cụ chính thất bại, cleanup thành công, script trả `0` → CI có thể báo **pass sai**.
- Công cụ chính thành công, cleanup warning, script trả `9` → CI có thể báo **fail**, dù nghiệp vụ có thể xem cleanup warning là không nghiêm trọng.
- Script bị hủy, handler trả `0` → CI có thể ghi nhận “thành công” thay vì “cancelled/failed”.
- Một worker nền thất bại nhưng không được `wait` → runner không biết lỗi đó.
- Một pipeline có consumer thành công nhưng producer thất bại → status pipeline có thể che lỗi trước khi cleanup.

### Mẫu status contract cho một step

```text
0 = hoàn thành công việc và các điều kiện bắt buộc
2 = sai tham số
3 = không chuẩn bị được môi trường/tài nguyên
4 = cleanup bắt buộc thất bại khi work đã thành công
7 = lỗi xử lý chính theo contract
130 = người dùng hủy bằng INT, nếu script chọn quy ước này
143 = nhận TERM, nếu script chọn quy ước này
```

Đây là **một ví dụ hợp đồng do ứng dụng tự định nghĩa**, không phải bảng mã toàn cầu của mọi chương trình. Trước khi chuẩn hóa, cần xác định mã nào thuộc công cụ con và mã nào thuộc script wrapper.

## 42. Test hoàn chỉnh: cleanup mô phỏng không đụng file

Đây là bài thực hành an toàn nhất: cleanup chỉ ghi log và trả status giả lập.

Lưu thành `preserve-status.sh`:

```sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: sh %s WORK_RC CLEANUP_RC\n' "$0" >&2
    exit 2
fi

case $1 in
    0|7) work_choice=$1 ;;
    *) printf 'WORK_RC must be 0 or 7\n' >&2; exit 2 ;;
esac

case $2 in
    0|9) cleanup_choice=$2 ;;
    *) printf 'CLEANUP_RC must be 0 or 9\n' >&2; exit 2 ;;
esac

cleanup() {
    printf 'Cleanup simulated, desired code=%s\n' "$cleanup_choice" >&2
    return "$cleanup_choice"
}

on_exit() {
    original=$?
    trap - 0

    if cleanup; then
        cleanup_rc=0
    else
        cleanup_rc=$?
    fi

    printf 'Original=%s Cleanup=%s\n' \
        "$original" "$cleanup_rc" >&2

    exit "$original"
}

trap 'on_exit' 0

# Một tiến trình con chỉ trả mã, không thao tác filesystem.
sh -c 'exit "$1"' sh "$work_choice"
exit "$?"
```

### Chạy bốn trường hợp

```sh
sh './preserve-status.sh' 0 0
printf 'Observed=%s\n' "$?"

sh './preserve-status.sh' 7 0
printf 'Observed=%s\n' "$?"

sh './preserve-status.sh' 0 9
printf 'Observed=%s\n' "$?"

sh './preserve-status.sh' 7 9
printf 'Observed=%s\n' "$?"
```

Kỳ vọng:

| Work choice | Cleanup choice | Mã thoát của script |
| ---: | ---: | ---: |
| `0` | `0` | `0` |
| `7` | `0` | `7` |
| `0` | `9` | `0` theo chính sách **luôn giữ work status** |
| `7` | `9` | `7` |

Script này giúp kiểm chứng **chính sách bảo toàn mã** mà không cần tạo/xóa file, không cần gửi tín hiệu hay làm hỏng tài nguyên.

## 43. Thử thay đổi policy: cleanup bắt buộc

Nếu yêu cầu rằng cleanup không được thất bại khi work đã thành công, hãy thay đúng đoạn tính status trong `on_exit()` của bài thực hành:

```sh
final_rc=$original

if [ "$final_rc" -eq 0 ] && [ "$cleanup_rc" -ne 0 ]; then
    final_rc=4
fi

exit "$final_rc"
```

Khi đó bảng mong đợi:

| Work | Cleanup | Final |
| ---: | ---: | ---: |
| `0` | `0` | `0` |
| `7` | `0` | `7` |
| `0` | `9` | `4` |
| `7` | `9` | `7` |

Khi có hai lỗi, work=`7` và cleanup=`9`, status cuối vẫn là `7`, còn cleanup=`9` xuất hiện trong log. Nếu cần một kiểu báo cáo khác, phải **thiết kế contract từ đầu**, không để status do lệnh chạy cuối quyết định ngầm.

## 44. Test tín hiệu và hủy mà không gây ảnh hưởng tiến trình khác

Các thí nghiệm tín hiệu chỉ nên thực hiện trong **shell/tiến trình lab riêng**, với PID của chính tác vụ lab. Không gửi tín hiệu tới PID lấy từ process list một cách mơ hồ.

Một ví dụ Bash/POSIX đơn giản có thể được chạy ở terminal thử nghiệm:

```sh
#!/bin/sh

on_exit() {
    rc=$?
    trap - 0
    printf 'Exiting with status %s\n' "$rc" >&2
    exit "$rc"
}

trap 'on_exit' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Press Ctrl+C if the shell and terminal support it\n'
sleep 10
```

Khi nhấn Ctrl+C, shell và chương trình foreground có thể cùng nhận tín hiệu theo job-control/terminal semantics. **Không khẳng định mọi shell sẽ chạy trap và trả 130 giống nhau trong mọi ngữ cảnh**. Để kiểm thử tự động, nên có harness riêng khởi tạo đúng process group và thu status theo OS mục tiêu.

Nếu Ctrl+C hoặc TERM không kích hoạt handler như kỳ vọng, cần kiểm tra quan hệ parent/child, nhóm tiến trình và môi trường, thay vì sửa code bằng cách bắt mọi tín hiệu rồi `exit 0`.

## 45. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đọc `$?` sau `printf` cleanup. | Mất mã của work. | Lưu `work_rc=$?` ngay sau work. |
| `exit` không tham số sau cleanup. | Có thể trả status cleanup/lệnh cuối. | `exit "$work_rc"`. |
| Lưu status **sau** khi trap đã in log. | Trong handler thấy status của log. | `saved_rc=$?` là lệnh đầu tiên. |
| Mặc định mọi exit trap đều chuyển status về `0`. | Hiểu sai ngữ nghĩa trap. | Phân biệt trap tự nhiên với handler tự `exit` sai. |
| Dùng `if ! work; then rc=$?`. | Thu status đã bị đảo. | Dùng `if work; then ... else rc=$?`. |
| Bật `set -e` rồi `work; rc=$?`. | Có thể thoát trước khi chụp. | Đặt work trong `if` và xử lý rõ. |
| `trap ERR` thay cho cleanup. | Bỏ sót ngữ cảnh ERR không kích hoạt. | Dùng exit trap cho cleanup và status explicit. |
| Cleanup lỗi nhưng script luôn trả `0`. | Che lỗi bắt buộc. | Công bố policy, có thể trả mã cleanup nếu work=0. |
| Cleanup xoá tài nguyên khi child vẫn đang dùng. | Worker thất bại, mất dữ liệu. | Đợi/hủy child đúng lifecycle trước khi xóa. |
| `kill` PID không sở hữu. | Có thể chấm dứt nhầm process. | Chỉ quản lý PID do script tạo, chính sách signal rõ. |
| Dùng `rm -rf "$dir"` với biến rỗng/sai. | Có nguy cơ xóa sai phạm vi. | Temp riêng, kiểm tra path/quyền, tránh xóa đệ quy bừa. |
| `wait` các child rồi đọc `$?` một lần cuối. | Mất lỗi child trước đó. | Thu status từng PID. |
| Pipeline không `pipefail` nhưng cho rằng mọi bước đã thành công. | Lỗi producer bị che. | Thu status theo đúng shell/công cụ. |
| Đọc `PIPESTATUS` sau khi đã `echo`. | Mảng status bị thay đổi. | Sao chép ngay sau pipeline. |
| PowerShell dùng `$?` như exit code số. | Nhầm Boolean và mã native. | Lưu `$LASTEXITCODE` ngay sau native command. |
| PowerShell `finally` ném lỗi ngoài ý muốn. | Không tới đoạn `exit` đã định. | Bắt lỗi cleanup và báo riêng. |
| CMD `setlocal` sau work trước khi lưu ERRORLEVEL. | Mất status gốc. | `setlocal` ở đầu, chụp `work_rc` ngay. |
| CMD `%ERRORLEVEL%` trong một khối parse trước. | Đọc mã cũ. | Chụp ngoài khối hoặc delayed expansion có kiểm soát. |
| CI chỉ kiểm tra stdout có chữ “Done”. | Thông báo thành công giả. | Dùng exit status và hợp đồng cụ thể. |

## 46. Bài tập tự kiểm tra

### Bài 1 — Xác định lỗi che mã

```sh
sh -c 'exit 7'
printf 'Cleanup\n'
```

**Hỏi:** Vì sao script có thể kết thúc với `0`?

**Đáp án:** Status mặc định lúc kết thúc thường là của câu `printf` cuối, không phải tiến trình con trả `7`.

### Bài 2 — Sửa mẫu tối thiểu

**Hỏi:** Viết lại ví dụ trên để vẫn in thông báo cleanup nhưng trả `7`.

**Đáp án:**

```sh
sh -c 'exit 7'
rc=$?
printf 'Cleanup\n'
exit "$rc"
```

### Bài 3 — Thứ tự lệnh trong exit trap

**Hỏi:** Vì sao trong `trap '...' 0`, phải lưu `saved_rc=$?` trước các lệnh `echo`, `rm` hoặc `wait`?

**Đáp án:** Vì các lệnh đó có thể thay đổi `$?`. Nếu chụp sau, bạn có thể lấy mã cleanup thay vì mã trước trap.

### Bài 4 — `if ! work`

**Hỏi:** Khi `work` trả `7`, vì sao `$?` trong nhánh `then` của `if ! work; then ...` thường là `0`?

**Đáp án:** Toán tử `!` đảo trạng thái trước khi `if` xét điều kiện. Dùng `if work; then rc=0; else rc=$?; fi` để giữ số gốc.

### Bài 5 — `set -e`

**Hỏi:** Vì sao `set -e; work; rc=$?` không bảo đảm có cơ hội chạy phép gán?

**Đáp án:** `work` có thể trả nonzero ở ngữ cảnh `errexit` có hiệu lực và shell thoát ngay. Đặt trong `if` để xử lý status có chủ đích.

### Bài 6 — Cleanup lỗi

**Hỏi:** Với policy “luôn giữ work status”, kết quả cuối khi work=`0`, cleanup=`9` là gì?

**Đáp án:** `0`, nhưng phải log cleanup error để vận hành thấy sự cố. Nếu cleanup bắt buộc, cần một policy khác được công bố.

### Bài 7 — Cleanup bắt buộc

**Hỏi:** Với policy “work đã lỗi thì giữ mã work; work thành công nhưng cleanup lỗi thì trả `4`”, kết quả của `(7,9)` và `(0,9)`?

**Đáp án:** `(7,9)` trả `7`; `(0,9)` trả `4`.

### Bài 8 — `trap 0`

**Hỏi:** `trap 'on_exit' 0` trong POSIX shell có mục đích gì?

**Đáp án:** Chạy exit handler khi shell kết thúc theo các tình huống mà exit condition được áp dụng, thường dùng để cleanup cuối cùng.

### Bài 9 — `SIGKILL`

**Hỏi:** Có thể đảm bảo `trap EXIT` chạy khi process nhận `SIGKILL` không?

**Đáp án:** Không. `SIGKILL` không thể bắt; cũng không thể bảo đảm cleanup khi mất nguồn hoặc crash.

### Bài 10 — Child status

**Hỏi:** Hai background child lần lượt trả `7` và `0`. Vì sao `wait` không đối số không đủ để biết child nào lỗi?

**Đáp án:** Nó không cung cấp danh sách mã riêng của từng child. Cần lưu từng `$!`, gọi `wait "$pid"` và chụp status cho mỗi PID.

### Bài 11 — `PIPESTATUS`

**Hỏi:** Trong Bash, lúc nào cần sao chép `"${PIPESTATUS[@]}"`?

**Đáp án:** **Ngay sau pipeline** cần kiểm tra, trước bất kỳ lệnh nào khác có thể thay đổi mảng status.

### Bài 12 — PowerShell native command

**Hỏi:** Khi `cmd.exe` trả `7`, biến nào của PowerShell nên chụp để giữ đúng số `7`?

**Đáp án:** `$LASTEXITCODE`, ngay sau lời gọi native. `$?` là Boolean.

### Bài 13 — PowerShell finally

**Hỏi:** Nếu một cmdlet trong `finally` phát terminating error ngoài ý muốn, đoạn `exit $workCode` sau đó có luôn chạy không?

**Đáp án:** Không bảo đảm. Cần kiểm soát ngoại lệ cleanup (`try/catch` nội bộ hoặc chính sách lỗi khác) để đường trả status vẫn rõ ràng.

### Bài 14 — CMD và `endlocal`

**Hỏi:** Vì sao dùng `endlocal & exit /b %work_rc%` sau khi lưu mã trong phạm vi `setlocal`?

**Đáp án:** `%work_rc%` được mở rộng trước khi `endlocal` bỏ biến local, rồi `exit /b` trả mã đã lưu cho caller.

### Bài 15 — CMD khối `(...)`

**Hỏi:** Vì sao `%ERRORLEVEL%` trong cùng một khối với chương trình vừa chạy có thể là giá trị cũ?

**Đáp án:** CMD thường mở rộng `%VAR%` khi parse cả khối. Cần chụp ngoài khối hoặc dùng delayed expansion có kiểm soát.

### Bài 16 — Cleanup và an toàn đường dẫn

**Hỏi:** Vì sao `trap 'rm -rf "$dir"' EXIT` là mẫu nguy hiểm nếu `dir` có thể lấy từ input của người dùng?

**Đáp án:** Đường dẫn có thể rỗng, sai, trỏ ra ngoài phạm vi hoặc bị thay đổi qua symlink; lệnh xóa đệ quy có thể gây mất dữ liệu. Nên quản lý tài nguyên do chính script tạo và xác thực đúng đối tượng.

### Bài 17 — Sourced script

**Hỏi:** Một file thư viện dùng `exit "$rc"` bên trong cleanup có thể gây gì nếu người dùng `. ./library.sh`?

**Đáp án:** Nó có thể kết thúc shell caller vì source chạy trong shell hiện tại. Thư viện nên trả lỗi bằng function/`return` theo hợp đồng, không tự ý `exit`.

### Bài 18 — Log và status

**Hỏi:** Tại sao dòng `Cleanup completed` không chứng minh job thành công?

**Đáp án:** Log là dữ liệu trên stdout/stderr, không phải mã thoát. Work có thể đã thất bại trước đó; phải kiểm tra exit code hợp đồng.

## 47. Checklist trước khi đưa vào CI/CD

- [ ] Đã xác định **mã công việc chính** cần bảo toàn?
- [ ] Có lưu `$?`/`$LASTEXITCODE`/`%ERRORLEVEL%` **ngay sau** tác vụ không?
- [ ] Có lệnh ghi log, cleanup hoặc kiểm tra điều kiện nào chạy trước bước lưu status không?
- [ ] Nếu dùng `trap`, status có được chụp **đầu tiên trong handler**?
- [ ] Exit handler có một đường trả mã tường minh `exit "$saved_rc"`?
- [ ] Có rủi ro handler bị gọi lại hoặc bị tín hiệu ngắt giữa chừng?
- [ ] Đã xác định policy khi cleanup tự thất bại?
- [ ] Cleanup có thực sự bắt buộc cho điều kiện thành công nghiệp vụ?
- [ ] Có kiểm tra lỗi cleanup mà không vô tình overwrite mã work?
- [ ] Các child/background job có được `wait`/thu status trước khi xóa tài nguyên?
- [ ] Khi bị hủy, script dừng nhận việc và quản lý child theo chính sách rõ?
- [ ] Đã xét `SIGKILL`, crash, deadline và khả năng cleanup không được chạy?
- [ ] Có giữ an toàn đường dẫn file tạm, quyền truy cập và tránh `rm -rf` bừa?
- [ ] Có phân biệt lỗi pipeline/producer với status lệnh cuối?
- [ ] Nếu dùng Bash `PIPESTATUS`, đã chụp ngay sau pipeline?
- [ ] Nếu dùng `set -e`, các command được phép thất bại có nằm trong `if`?
- [ ] Nếu dùng PowerShell, đã phân biệt `$LASTEXITCODE` và `$?`?
- [ ] Nếu dùng CMD, đã tính tới `setlocal`, `endlocal`, `%ERRORLEVEL%` trong khối?
- [ ] Đã thử work=0/7 và cleanup=0/9 bằng một harness tách biệt?
- [ ] Đã kiểm tra mã mà runner CI thực sự nhận, không chỉ nội dung log?

## 48. Tổng kết

**Nguyên tắc cốt lõi là: chụp mã thoát của công việc chính trước khi dọn dẹp, xử lý cleanup có chủ đích, rồi trả lại mã đã chụp.** Trong POSIX `sh`/Bash, đó thường là `work_rc=$?` đặt ngay sau công việc, hoặc `saved_rc=$?` ở đầu exit trap; cuối cùng dùng `exit "$saved_rc"` để tránh lệnh log/xóa file thay đổi kết quả.

Exit trap (`trap ... 0` hoặc `trap ... EXIT`) giúp gom cleanup vào một chỗ, nhưng không phải transaction hay bảo đảm trước `SIGKILL`, mất nguồn, lỗi I/O và mọi trường hợp hủy. Nếu cleanup cũng thất bại, hãy **ghi nhận lỗi riêng và công bố chính sách**: giữ work status, hay chỉ chuyển thành lỗi cleanup khi work vốn đã thành công.

Khi script gọi pipeline hoặc job nền, phải **thu đúng trạng thái công việc trước**, qua `pipefail`/`PIPESTATUS` hoặc `wait "$pid"` theo ngữ cảnh. Trong PowerShell, lưu `$LASTEXITCODE` của native command trước `finally`; trong CMD, lưu `%ERRORLEVEL%` trước `call :cleanup` và trả qua `endlocal & exit /b %work_rc%`.

Một script đáng tin không chỉ dọn tài nguyên gọn gàng, mà còn **không làm sai lệch kết quả thất bại/thành công mà chương trình cha và CI/CD dựa vào để ra quyết định**.
