# Đọc mã thoát trước khi lệnh khác ghi đè trạng thái

Một script chạy lệnh quan trọng, sau đó in thông báo debug và kiểm tra `$?`. Kết quả thường là `0` dù lệnh quan trọng vừa thất bại. Nguyên nhân không phải shell “quên lỗi”: **`$?` luôn phản ánh trạng thái của lệnh hoặc pipeline gần nhất vừa hoàn thành**. Lệnh ghi log, `echo`, `printf`, phép kiểm tra `[ ... ]` hay một hàm vừa chạy cũng có thể trở thành lệnh gần nhất đó.

```bash
false                        # Trả mã 1
printf 'Đang kiểm tra...\n'   # Trả mã 0 nếu in thành công
printf 'Mã thoát: %s\n' "$?"  # Thường in 0, KHÔNG phải mã của false
```

Chỉ một dòng debug đặt nhầm chỗ đã đủ biến một phép kiểm tra có ý nghĩa thành kết quả sai. Trong script triển khai, CI hoặc lệnh xử lý dữ liệu, lỗi này có thể khiến bạn báo thành công giả, bỏ qua bước phục hồi hoặc tiếp tục chạy khi dữ liệu đầu ra chưa hợp lệ.

Trong chương **Mã thoát và lỗi** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này tập trung vào nguyên tắc **chụp và giữ mã thoát đúng thời điểm**. Chúng ta thực hành trên Bash/POSIX `sh`, tìm hiểu tác động của pipeline, `&&`, `||`, `set -e`, tiến trình nền và đối chiếu với **PowerShell** cùng **CMD**. Kiến thức này kết nối trực tiếp với mục tiêu làm chủ shell, tham số, PATH, chuyển hướng stdout/stderr, quy trình tự động hóa và kiểm soát tiến trình an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nêu được mã thoát biểu thị điều gì và **vì sao phải đọc ngay sau lệnh cần kiểm tra**.
- Dùng `status=$?` trong Bash/POSIX `sh` để giữ trạng thái trước khi gọi `printf`, `test`, `cd` hoặc lệnh khác.
- Biết tại sao `if command; then ... else ... fi` thường an toàn hơn kiểm tra `$?` muộn, và vì sao `if ! command; then status=$?` dễ lấy nhầm mã.
- Nhận diện trường hợp hàm, `local`, command substitution hoặc lệnh ghi log **che mất mã lỗi**.
- Hiểu mã thoát của pipeline trong Bash, `PIPESTATUS`, `pipefail` và thời điểm phải sao chép mảng trạng thái.
- Kiểm tra kết quả của lệnh nền bằng `wait` và lưu mã ngay sau `wait`.
- Phân biệt `$?` và `$LASTEXITCODE` trong PowerShell; `%ERRORLEVEL%` và `if errorlevel` trong CMD.
- Thiết kế log, cleanup và xử lý lỗi mà **không đánh đồng mã thoát, stderr và kết quả nghiệp vụ**.

## 2. Mã thoát khác dữ liệu trên stdout/stderr

Một chương trình có thể tạo ra **ba kết quả tương đối độc lập**:

```text
                   Chương trình
                  /     |      \
                 /      |       \
                v       v        v
             stdout   stderr   Exit status
            dữ liệu   thông    số/trạng thái
            thường    báo lỗi  sau khi kết thúc
```

Trên hệ Unix, exit status thường được quy ước:

| Trạng thái | Ý nghĩa thường gặp | Điều cần nhớ |
| --- | --- | --- |
| `0` | Lệnh thành công | Theo **hợp đồng của chính lệnh** |
| Khác `0` | Một trạng thái khác thành công | Có thể là lỗi, không tìm thấy dữ liệu, hủy có chủ ý hoặc trạng thái nghiệp vụ |
| `1` | Lỗi chung hoặc “không có kết quả” tùy công cụ | Không có một ý nghĩa chung cho mọi CLI |
| `126` | Shell tìm được lệnh nhưng không thể thực thi, theo quy ước nhiều shell Unix | Không phải “luôn là lỗi quyền” |
| `127` | Shell không tìm thấy lệnh, theo quy ước nhiều shell Unix | Còn phụ thuộc ngữ cảnh gọi |
| `128 + N` | Bash thường biểu diễn tiến trình bị kết thúc do tín hiệu `N` | Không giả định đúng cho mọi shell/nền tảng |

Mã thoát được cung cấp **khi tác vụ hoàn thành**; nó không thay cho stdout là dữ liệu, và stderr cũng **không bắt buộc chỉ chứa lỗi**. Một chương trình có thể ghi cảnh báo lên stderr nhưng trả `0`; một chương trình khác có thể không in gì nhưng trả mã khác `0`.

Ví dụ:

```bash
printf 'Dòng kết quả\n'                   # Thường 0
printf 'Cảnh báo mô phỏng\n' >&2           # Thường 0 nếu ghi thành công
false                                     # 1
true                                      # 0
```

Mục tiêu của người viết script là quyết định **mã nào có ý nghĩa** và kiểm tra đúng **lệnh nào phát sinh mã đó**, không chỉ dò chuỗi `ERROR` trong log.

### 2.1. Mã thoát không có một bảng ý nghĩa toàn cục

Chẳng hạn `grep` thường trả:

- `0`: có ít nhất một dòng khớp;
- `1`: không có dòng khớp;
- `2` hoặc trạng thái khác tùy triển khai: lỗi trong quá trình xử lý.

Trong workflow kiểm tra có dữ liệu, mã `1` có thể là một nhánh **bình thường**; trong workflow yêu cầu phải có ít nhất một kết quả, nó có thể là **thất bại nghiệp vụ**. Không nên thay mọi mã khác `0` bằng cùng một thông báo “hệ thống hỏng”.

## 3. `$?` trong Bash/POSIX `sh` chỉ giữ trạng thái gần nhất

Trong shell kiểu Unix, `$?` là **special parameter** được mở rộng thành trạng thái thoát của lệnh/pipeline gần nhất vừa hoàn thành theo quy tắc shell.

```bash
false
printf 'Mã vừa đọc: %s\n' "$?"
```

Khi `printf` đọc `"$?"` trong lời gọi này, Bash **mở rộng giá trị trước khi chạy `printf`**, nên bạn thường thấy `1`. Nhưng **ngay sau đó**, trạng thái hiện hành là trạng thái của **chính `printf`**, thường là `0`.

```bash
false
printf 'Lần đầu: %s\n' "$?"  # 1
printf 'Lần hai: %s\n' "$?"  # 0, do printf trước thành công
```

Đây là lý do *in `$?` một lần* có thể dùng để kiểm tra thủ công, nhưng **không phải cách giữ mã thoát để dùng lại**.

### 3.1. Cách chuẩn: chụp ngay thành một biến

```bash
false
status=$?

printf 'Đang phân tích kết quả...\n'
printf 'Mã của false: %d\n' "$status"
```

Kết quả:

```text
Đang phân tích kết quả...
Mã của false: 1
```

Phép gán `status=$?` lấy giá trị `1` **trước khi chính phép gán hoàn thành**. Sau phép gán, `$?` thường đã trở thành `0` vì phép gán thành công, nhưng **`$status` vẫn là `1`**. Từ đây hãy sử dụng biến đã lưu; không hỏi lại `$?` để suy ra lệnh ban đầu.

Quy tắc thực hành:

```text
LỆNH CẦN KIỂM TRA
status=$?                 # Ngay lập tức, không chen lệnh khác
THAO TÁC KHÁC            # log, printf, test, cleanup...
đánh giá "$status"        # Mã đã lưu, không bị đổi bởi lệnh khác
```

### 3.2. Một lệnh tưởng vô hại vẫn có thể thay `$?`

```bash
false
pwd                   # Có thể thành công, trả 0
status=$?             # Mã của pwd, không còn là mã của false
```

Tương tự, các thao tác này đều có thể trở thành **lệnh gần nhất**:

```bash
printf 'debug\n'
echo 'debug'
test -f some-file
[ -d some-dir ]
cd /some/where
my_function
```

Điều quan trọng không phải lệnh ấy “to” hay “nhỏ”, mà là **nó có tạo trạng thái thực thi mới hay không**.

## 4. Đọc trạng thái trước khi ghi log hoặc chạy cleanup

Một lỗi điển hình:

```bash
run_step
printf 'Đã chạy run_step\n'
if [ "$?" -ne 0 ]; then
  printf 'run_step thất bại\n' >&2
fi
```

Đây là **ví dụ lỗi**: `if` đang kiểm tra mã của `printf`, không phải `run_step`.

Sửa bằng cách chụp mã ngay:

```bash
run_step
status=$?
printf 'run_step đã kết thúc với mã %s\n' "$status"

if [ "$status" -ne 0 ]; then
  printf 'Cần xử lý lỗi của run_step\n' >&2
fi
```

`run_step` là tên lệnh minh họa. Nếu lệnh thật bị lỗi, **đừng lập tức gọi** thêm thao tác có thể thay trạng thái trước khi gán `status=$?`.

### 4.1. Cleanup cũng là một lệnh, có mã riêng

Giả sử sau một bước thất bại, script cần xóa tài nguyên tạm hoặc đóng kết nối. Cleanup **có thể thất bại**, nên có hai mã cần quan tâm:

1. **Mã của thao tác chính** — quyết định trạng thái công việc.
2. **Mã của cleanup** — quyết định việc dọn dẹp có hoàn tất không.

```bash
false                         # Mô phỏng tác vụ chính thất bại
task_status=$?

printf 'Đang dọn dẹp...\n'
true                          # Mô phỏng cleanup thành công
cleanup_status=$?

printf 'Tác vụ=%s, dọn dẹp=%s\n' "$task_status" "$cleanup_status"
```

Nếu chỉ kiểm tra `$?` sau cleanup, bạn sẽ bỏ qua lỗi ban đầu. Ngược lại, nếu cleanup có lỗi thật, không nên che mất lỗi dọn dẹp một cách im lặng. Hãy **lưu và báo từng trạng thái**, rồi dùng chính sách xác định mã cuối phù hợp với nghiệp vụ.

## 5. Cấu trúc `if command`: kiểm tra mà không cần đọc `$?` muộn

Trong POSIX `sh` và Bash, lệnh kiểm tra được đặt **ngay trong điều kiện `if`**:

```sh
if some_command; then
  printf 'Thao tác chính thành công\n'
else
  status=$?
  printf 'Thao tác chính thất bại: mã %s\n' "$status" >&2
fi
```

Ưu điểm:

- Không chen một lệnh debug giữa `some_command` và phép kiểm tra.
- Nhánh `then` chỉ chạy khi trạng thái là **thành công** theo quy ước shell (mã `0`).
- Trong nhánh `else`, `$?` **vẫn là trạng thái của điều kiện vừa thất bại**, miễn câu đầu tiên là phép gán `status=$?`.
- Dễ tương tác với `set -e` hơn so với việc gọi một lệnh có thể thất bại hoàn toàn độc lập rồi mới xử lý.

Ví dụ tự chạy được:

```bash
if false; then
  printf 'Không chạy nhánh này\n'
else
  status=$?
  printf 'Nhận được mã: %s\n' "$status"
fi
```

Kết quả `Nhận được mã: 1`.

### 5.1. Sai lầm với dấu phủ định `!`

**Không dùng mẫu này nếu muốn giữ mã gốc:**

```bash
if ! false; then
  status=$?
  printf 'Mã đã lưu: %s\n' "$status"
fi
```

Kết quả thường là **`0`**, vì `!` đã **đảo trạng thái**: `false` thất bại, `! false` thành công. Trong nhánh `then`, `$?` đang phản ánh kết quả **sau phủ định**, không phải mã `1` của `false`.

Cách đúng nếu cần **mã gốc**:

```bash
if false; then
  :
else
  status=$?
  printf 'Mã ban đầu: %s\n' "$status"
fi
```

`:` là builtin “không làm gì” có trạng thái thành công. Nếu chỉ cần hỏi “lệnh có thất bại hay không?” mà **không cần biết mã số**, thì `if ! command; then ... fi` vẫn là một cách diễn đạt hợp lệ và gọn.

### 5.2. Sử dụng `case` để phân nhánh theo mã

```bash
if grep -F -q 'ERROR' /dev/null; then
  status=0
else
  status=$?
fi

case "$status" in
  0) printf 'Có kết quả\n' ;;
  1) printf 'Không có dòng khớp\n' ;;
  *) printf 'Có lỗi grep (mã %s)\n' "$status" >&2 ;;
esac
```

Ví dụ dùng `/dev/null` trên Unix, nên `grep` thường trả `1` do **không có dữ liệu**. `case` giúp tách trạng thái dữ liệu khỏi trạng thái lỗi thực. Trong môi trường không có `/dev/null` hoặc không có `grep`, cần thay nguồn và công cụ tương ứng.

## 6. `&&`, `||` và `;` cũng làm thay đổi trạng thái hiện hành

Trong Bash/POSIX `sh`:

| Cú pháp | Quy tắc thực thi | Trạng thái sau khi hoàn thành |
| --- | --- | --- |
| `A ; B` | Chạy A rồi B bất kể kết quả A | Thường là trạng thái của B |
| `A && B` | Chỉ chạy B nếu A thành công | Trạng thái của danh sách AND theo lệnh thực tế đã chạy |
| `A || B` | Chỉ chạy B nếu A thất bại | Trạng thái của danh sách OR theo lệnh thực tế đã chạy |
| `A | B` | Chạy pipeline | Theo quy tắc trạng thái pipeline của shell |

Ví dụ:

```bash
false; true
printf 'Mã của danh sách: %s\n' "$?"       # 0

false || printf 'fallback\n'
printf 'Mã sau fallback: %s\n' "$?"       # Thường 0
```

Kết quả `0` của danh sách `false || printf 'fallback\n'` **không chứng minh** `false` thành công; nó cho biết fallback đã chạy thành công.

### 6.1. `|| true` có thể che lỗi thật

```bash
some_command || true
status=$?
```

Nếu `some_command` lỗi, `true` vẫn trả `0`, vì vậy `status` thường là `0`. Cách này đôi khi được dùng có chủ đích để **bỏ qua một trạng thái không quan trọng**, nhưng không phù hợp khi bạn cần giữ nguyên mã lỗi để chẩn đoán.

Nếu cần thực hiện fallback **và** còn biết lỗi gốc:

```bash
some_command || {
  status=$?
  printf 'Lệnh gốc thất bại: %s\n' "$status" >&2
  # Các bước phục hồi ở đây...
}
```

Phép gán `status=$?` là **câu đầu tiên** trong nhánh phục hồi. Với shell POSIX, dấu `{ ...; }` là nhóm lệnh trong cùng ngữ cảnh shell nếu không có yếu tố khác tạo subshell.

## 7. Hàm shell trả trạng thái của lệnh cuối nếu không `return`

Trong Bash/POSIX `sh`, một hàm shell không tự động nhớ “đã từng có lệnh lỗi” trong thân hàm. Nếu không `return` rõ ràng, trạng thái của hàm thường là trạng thái của **lệnh cuối được thực thi**.

```bash
broken_step() {
  false
  printf 'Đang in debug sau lỗi\n'
}

broken_step
status=$?
printf 'Mã hàm: %s\n' "$status"            # Thường 0
```

`false` thất bại, nhưng dòng `printf` cuối trả `0`, vì thế **người gọi nhìn thấy hàm thành công**.

### 7.1. Giữ mã lỗi bên trong hàm

```bash
safe_step() {
  false
  status=$?

  if [ "$status" -ne 0 ]; then
    printf 'safe_step gặp lỗi: %s\n' "$status" >&2
  fi

  return "$status"
}

if safe_step; then
  printf 'Hàm thành công\n'
else
  status=$?
  printf 'Người gọi nhận lỗi: %s\n' "$status"
fi
```

`return "$status"` bảo đảm lời gọi hàm phản ánh kết quả đã chọn, **không phải kết quả của `printf` debug**. Trong ví dụ đơn giản dùng `false`, mã trả về là `1`.

**Phạm vi biến:** ví dụ trên sử dụng `status` để minh họa POSIX; trong một hàm Bash thật nên khai báo biến cục bộ **trước** lệnh cần kiểm tra:

```bash
safe_bash_step() {
  local status

  false
  status=$?
  printf 'Mã trong hàm: %s\n' "$status" >&2
  return "$status"
}
```

`local` là tính năng của Bash (và một số shell khác), **không được POSIX `sh` bắt buộc**.

### 7.2. Tránh dùng `local result=$(command)` để giữ trạng thái

Trong Bash, `local` là **builtin**. Ví dụ không nên dùng:

```bash
example_bad_local() {
  local output=$(false)
  printf 'Mã lúc này: %s\n' "$?"   # Thường 0 của local
}
```

Ở đây, `false` trong command substitution thất bại, nhưng **`local` có thể trả `0`**, che mất mã lỗi của phần command substitution. Việc mở rộng `$(...)` diễn ra trong khi chuẩn bị đối số, nhưng kết quả trạng thái cuối cùng phản ánh builtin `local`.

Tách khai báo và phép gán:

```bash
example_good_local() {
  local output
  local status

  output=$(false)
  status=$?
  printf 'Mã command substitution: %s\n' "$status"
  return "$status"
}
```

Lưu ý rằng `$(...)` chạy trong một môi trường thực thi command substitution; trạng thái phụ thuộc lệnh cuối bên trong. **Không giả định mọi lệnh con bên trong một command substitution đều được phản ánh**, nhất là khi có nhiều lệnh hoặc các chế độ `set -e` khác nhau.

## 8. Command substitution: gán kết quả và bắt mã cùng thời điểm

Một mẫu xử lý dữ liệu phổ biến là:

```bash
output=$(some_command)
status=$?
```

Nếu đây là một **lệnh gán không kèm tên lệnh** và command substitution là nội dung thực thi cuối liên quan, Bash/POSIX `sh` thường dùng trạng thái của command substitution để làm trạng thái phép gán. Vì thế `status=$?` ngay sau phép gán có thể giữ mã thoát của `some_command`.

Ví dụ tự chạy được:

```bash
output=$(false)
status=$?
printf 'output=<%s>; status=%s\n' "$output" "$status"
```

Kết quả:

```text
output=<>; status=1
```

**Nhưng không viết như sau:**

```bash
output=$(false)
printf 'Đã thu output\n'
status=$?                         # Trạng thái của printf
```

### 8.1. Một command substitution có nhiều lệnh

```bash
output=$(
  false
  printf 'fallback\n'
)
status=$?
```

Mã `status` thường là `0` vì `printf` cuối đã thành công, **không phải mã của `false` trước đó**. Muốn lỗi bên trong ảnh hưởng tới bên ngoài, hãy kiểm tra và `exit`/`return` rõ ràng theo chính sách:

```bash
output=$(
  if false; then
    printf 'không đến đây\n'
  else
    code=$?
    printf 'Lỗi bên trong: %s\n' "$code" >&2
    exit "$code"
  fi
)
status=$?
```

Trong ví dụ này, command substitution trả `1` vì nhánh lỗi gọi `exit 1`. Stdout rỗng; stderr của nhánh lỗi vẫn có thể hiển thị ở terminal.

## 9. Pipeline: `$?` không tự cho biết mọi lệnh thành phần

Trên Bash, khi **không bật `pipefail`**, mã thoát pipeline thông thường là mã của **lệnh cuối cùng**:

```bash
false | true
status=$?
printf 'Mã pipeline: %s\n' "$status"     # Thường 0
```

Mã `0` ở đây **không có nghĩa `false` đã thành công**; nó chỉ là trạng thái tổng của pipeline theo quy tắc mặc định.

Nếu bạn muốn nắm mã của **từng stage**, Bash cung cấp **mảng đặc biệt** `PIPESTATUS`:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )           # Phải chụp ngay
printf 'Lệnh trái=%s, lệnh phải=%s\n' "${codes[0]}" "${codes[1]}"
```

Kết quả:

```text
Lệnh trái=1, lệnh phải=0
```

**Bẫy quan trọng:** chính một phép gán hoặc `printf` sau pipeline cũng là **lệnh mới**, có thể ghi đè `PIPESTATUS`. Đừng viết:

```bash
false | true
printf 'Đã chạy pipeline\n'
codes=( "${PIPESTATUS[@]}" )           # Đã quá muộn
```

Mẫu đúng là **sao chép cả mảng ngay khi pipeline kết thúc**, rồi mới in log hoặc phân tích các mã.

### 9.1. `pipefail` thay đổi mã chung của pipeline

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Mã với pipefail: %s\n' "$status"
)
```

Thông thường in `1`. Khi bật `pipefail`, Bash chọn mã khác `0` của **lệnh thất bại ngoài cùng bên phải**, hoặc `0` nếu mọi stage thành công. `pipefail` là tính năng của Bash và một số shell khác, **không được POSIX `sh` yêu cầu**.

Nếu muốn **cả trạng thái từng stage và chính sách lỗi riêng**, hãy chụp `PIPESTATUS` rồi tính toán theo hợp đồng thay vì chỉ xem `$?`:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )

if (( codes[0] != 0 )); then
  printf 'Stage đầu lỗi: %s\n' "${codes[0]}" >&2
fi
if (( codes[1] != 0 )); then
  printf 'Stage cuối lỗi: %s\n' "${codes[1]}" >&2
fi
```

### 9.2. Đừng bỏ qua trường hợp consumer kết thúc sớm

Trong `producer | head -n 1`, `head` chỉ cần một dòng rồi có thể **đóng đầu đọc**. Trên Unix, producer ghi tiếp có thể nhận `SIGPIPE`/`EPIPE`; Bash/Linux thường thể hiện tín hiệu `SIGPIPE` dưới mã `141` khi tiến trình bị kết thúc bởi tín hiệu 13.

Một pipeline kiểu này có thể **đã đạt mục tiêu nghiệp vụ** dù `pipefail` trả khác `0`. Nhưng không được kết luận mọi lỗi broken pipe đều lành tính: consumer cũng có thể đóng sớm **vì lỗi thật**. Hãy kiểm tra **từng trạng thái và mục tiêu dữ liệu**.

## 10. `set -e` không thay thế bước lưu mã thoát

Trong Bash, `set -e` (*errexit*) có mục đích giúp shell thoát ở một số tình huống lệnh thất bại. Nhưng hành vi có **nhiều ngoại lệ theo ngữ cảnh**: điều kiện `if`, `while`, danh sách `&&`/`||`, phần tử pipeline, hàm và subshell.

```bash
# Chạy trong subshell để không làm thay đổi terminal chính
(
  set -e
  false
  printf 'Dòng này thường không được chạy\n'
)
```

Nếu `false` làm subshell kết thúc, bạn **không có cơ hội** chạy `status=$?` ngay sau `false` **bên trong** subshell. Đó là lý do script cần quyết định ngay từ đầu **lệnh nào được phép thất bại và cần được xử lý**, thay vì hy vọng `set -e` bao quát mọi trường hợp.

Mẫu phù hợp trong script có `set -e`:

```bash
(
  set -e

  if false; then
    printf 'Thành công\n'
  else
    status=$?
    printf 'Lỗi đã được xử lý: %s\n' "$status" >&2
  fi

  printf 'Script vẫn tiếp tục theo chính sách đã chọn\n'
)
```

Việc đặt lệnh trong điều kiện `if` cho phép xử lý trạng thái **có chủ đích**. Tránh `set -e` như một phép đảm bảo “mã nào khác 0 chắc chắn luôn khiến script thoát”; cú pháp shell và phiên bản có thể tạo ngoại lệ.

### 10.1. `set -e` kết hợp `pipefail`

Nếu bật cả hai:

```bash
set -e
set -o pipefail
```

một lỗi trong stage giữa pipeline **có thể làm pipeline trả khác `0`**, từ đó khiến script thoát ở ngữ cảnh chịu tác động của `errexit`. Nhưng một số lệnh như `grep -q` trả mã `1` khi không tìm thấy dữ liệu — không nhất thiết là lỗi hệ thống.

Khi muốn xử lý riêng “không có kết quả”, sử dụng `if`, `case` hoặc một nhánh kiểm tra cụ thể thay vì đơn giản tắt mọi kiểm tra lỗi bằng `|| true`.

## 11. Traps: chụp trạng thái trước khi in và dọn dẹp

Trong Bash, có thể đăng ký `trap` cho tình huống script sắp thoát hoặc gặp một số lỗi. Khi vào handler, cần **lưu trạng thái ban đầu càng sớm càng tốt**.

Ví dụ trap `EXIT`, chỉ chạy trong subshell:

```bash
(
  on_exit() {
    local original_status=$1
    if (( original_status != 0 )); then
      printf 'Kết thúc với mã %s\n' "$original_status" >&2
    fi
  }

  trap 'on_exit "$?"' EXIT

  exit 7
)
```

Trap nhận mã `7` bằng cách mở rộng `$?` **ngay khi trap được thực thi**, trước khi gọi các lệnh ghi log bên trong hàm. Nếu bạn đặt một `printf` **trước** phép lấy `$?` trong trap, mã có thể trở thành trạng thái của `printf`.

**Lưu ý:** `ERR` trap của Bash có quy tắc kích hoạt và ngoại lệ phức tạp, gắn với ngữ cảnh `errexit`, hàm và pipeline; không phải cơ chế bắt mọi lỗi giống `try/catch`, cũng không phải tính năng POSIX `sh` bắt buộc. Khi cần bắt mã một lệnh cụ thể, cấu trúc `if command; then ... else status=$?; ... fi` thường rõ ràng hơn.

### 11.1. Log lỗi và mã thoát của toàn script

Nếu một script cần **trả lại đúng mã lỗi ban đầu** sau khi in log:

```bash
#!/usr/bin/env bash

if false; then
  exit 0
else
  status=$?
  printf 'Thao tác thất bại với mã %s\n' "$status" >&2
  exit "$status"
fi
```

Lời gọi `exit "$status"` dùng **biến đã lưu**, không phụ thuộc trạng thái của `printf`. Đừng vô tình `exit $?` ngay sau một câu log vì có thể trả `0`.

## 12. Lệnh nền: `wait` rồi chụp mã ngay

Một chương trình chạy nền có thể **chưa kết thúc** khi shell tiếp tục:

```bash
( sleep 0.1; exit 7 ) &
pid=$!
```

`$!` thường giữ PID của job nền gần nhất theo quy tắc shell. **Mã của lệnh khởi chạy nền** không phải là mã hoàn thành cuối cùng của công việc nền. Muốn biết công việc đó kết thúc thế nào, cần `wait`:

```bash
(
  ( sleep 0.1; exit 7 ) &
  pid=$!

  if wait "$pid"; then
    printf 'Tiến trình nền thành công\n'
  else
    status=$?
    printf 'Tiến trình nền trả %s\n' "$status"
  fi
)
```

`wait "$pid"` đợi job cụ thể rồi trả trạng thái theo quy tắc shell. Trong nhánh `else`, câu **đầu tiên** là `status=$?`, vì log cũng có thể thay trạng thái.

Nếu tiến trình kết thúc bởi tín hiệu, mã có thể được mã hóa theo quy tắc riêng của shell; không suy rằng một số luôn mang cùng ý nghĩa trên tất cả các nền tảng.

### 12.1. Nhiều công việc nền: giữ mỗi kết quả riêng

Khi có nhiều PID, cần `wait` **đúng PID** và lưu trạng thái cho từng công việc. Đừng chạy một `wait` chung rồi đoán mã của job cụ thể nếu giao thức script đòi báo riêng lỗi của từng tác vụ.

Việc gọi `wait` nhiều lần, chờ một PID không còn thuộc job được theo dõi hoặc thao tác job control có thể thay đổi chi tiết trạng thái; hãy thiết kế một nơi chịu trách nhiệm đợi và báo kết quả.

## 13. PowerShell: `$?` khác `$LASTEXITCODE`

Trong PowerShell, hai biến tự động trả lời **hai câu hỏi khác nhau**:

| Biến | Ý nghĩa chính | Khi nào thay đổi? |
| --- | --- | --- |
| **`$?`** | Trạng thái **thành công/thất bại của lệnh hoặc pipeline PowerShell gần nhất** dưới dạng Boolean | Khi một lệnh/biểu thức thực thi làm cập nhật trạng thái |
| **`$LASTEXITCODE`** | Mã thoát dạng số của **chương trình native gần nhất** (và một số cách gọi script phù hợp) | Khi có chương trình native kết thúc hoặc một trường hợp script đặt mã |

Không đổi hai biến này cho nhau. Một cmdlet thành công có thể đặt `$? = $true`, nhưng **không bắt buộc cập nhật `$LASTEXITCODE`**; `$LASTEXITCODE` có thể vẫn giữ mã của một chương trình native được gọi **trước đó**.

### 13.1. Chụp mã native ngay sau khi chương trình kết thúc

Ví dụ trên **Windows PowerShell** có `cmd.exe`:

```powershell
& cmd.exe /d /c "exit /b 7"
$nativeStatus = $LASTEXITCODE

Write-Output "Mã native đã lưu: $nativeStatus"
```

Kết quả mong đợi là `7`. Không phụ thuộc vào việc `Write-Output` trả thành công hay không; biến `$nativeStatus` đã giữ được mã của chương trình native vừa chạy.

Nếu cần kiểm tra cả thành công Boolean ngay sau lệnh native:

```powershell
& cmd.exe /d /c "exit /b 7"
$commandSucceeded = $?
$nativeStatus = $LASTEXITCODE

Write-Output "Thành công? $commandSucceeded; mã native=$nativeStatus"
```

Lệnh gán `$commandSucceeded = $?` chạy **trước** lệnh gán tiếp theo, nên nắm được Boolean tại thời điểm vừa hoàn tất native command. Sau đó mã native vẫn có thể đọc từ `$LASTEXITCODE`; khác với `$?`, các cmdlet thông thường không tự ghi đè biến này.

**Đừng hiểu nhầm `$LASTEXITCODE` đang có giá trị là bằng chứng cho lệnh vừa chạy.** Nếu lệnh vừa chạy là `Get-Item`, `Write-Output` hoặc một function PowerShell không gọi chương trình native, mã đó có thể là kết quả **cũ**.

### 13.2. Với cmdlet, dùng `try/catch` và `-ErrorAction Stop` khi cần

```powershell
try {
    Get-Item -LiteralPath './file-khong-ton-tai.txt' -ErrorAction Stop |
        Out-Null

    'Đã đọc được file'
}
catch {
    "Không đọc được file: $($_.Exception.Message)"
}
```

`try/catch` xử lý **terminating errors**; nhiều lỗi cmdlet có thể là **non-terminating** nếu không dùng `-ErrorAction Stop` hoặc cơ chế tương đương. Với các tình huống này, chỉ kiểm tra `$LASTEXITCODE` là sai vì cmdlet PowerShell không nhất thiết có mã thoát native.

### 13.3. Một lệnh mới cũng có thể làm `$?` đổi

```powershell
Get-Item -LiteralPath './file-khong-ton-tai.txt' -ErrorAction SilentlyContinue
$wasSuccessful = $?

Write-Output "Lệnh Get-Item thành công? $wasSuccessful"
```

Biến `$wasSuccessful` giữ Boolean ngay sau `Get-Item`. Nếu bạn chèn thêm `Write-Output`, `Test-Path` hoặc lệnh khác **trước dòng gán**, `$?` có thể phản ánh lệnh mới.

**Khác biệt cần kiểm chứng theo phiên bản:** Windows PowerShell 5.1 và PowerShell 7+ có một số khác biệt trong cách các biểu thức trong `(...)`, `$()` hoặc `@()` tác động tới `$?`, cũng như cách truyền và xử lý lỗi native. Khi cần mã số chính xác của `.exe`, ưu tiên **`$LASTEXITCODE` chụp ngay sau lời gọi native** và kiểm thử trên phiên bản thực tế.

### 13.4. Kết quả Boolean từ một lệnh không phải mã thành công

```powershell
$exists = Test-Path -LiteralPath './file-khong-ton-tai.txt'
$succeeded = $?
```

Nếu file không tồn tại, `$exists` có thể là **`False`** nhưng `$succeeded` vẫn là **`True`**: phép kiểm tra `Test-Path` đã chạy thành công và trả lời câu hỏi “có tồn tại không?”. Không được coi một giá trị Boolean `False` của dữ liệu trả về là lỗi thực thi của cmdlet.

## 14. CMD trên Windows: `%ERRORLEVEL%` và thời điểm mở rộng biến

Trong Command Prompt (`cmd.exe`), mã thoát/trạng thái lệnh thường được quan sát qua **`ERRORLEVEL`**. Một mẫu phổ biến trong file `.bat` hoặc `.cmd`:

```bat
@echo off
cmd /d /c exit /b 7
set "saved=%ERRORLEVEL%"
echo Ma thoat da luu: %saved%
```

`cmd /d /c exit /b 7` mô phỏng chương trình kết thúc với mã `7`. Dòng `set "saved=%ERRORLEVEL%"` được đặt **ngay sau lệnh cần kiểm tra**, trước khi các lệnh khác có thể thay trạng thái. Khi đã lưu, `echo` có thể in kết quả mà không làm mất giá trị trong `saved`.

### 14.1. `if errorlevel N` là so sánh ngưỡng, không phải bằng

```bat
if errorlevel 1 echo Trang thai it nhat la 1
```

Trong CMD, `if errorlevel 1` thường có nghĩa là **trạng thái lớn hơn hoặc bằng 1**, không phải đúng bằng 1. Nếu trạng thái là `7`, điều kiện vẫn đúng.

Vì vậy, không dùng `if errorlevel 1` để tuyên bố **“mã chính xác bằng 1”**. Khi cần phân biệt các mã, dùng phép so sánh thích hợp với giá trị đã lưu, đồng thời kiểm tra quy tắc trả mã của chương trình Windows thực tế.

### 14.2. Cạm bẫy `%ERRORLEVEL%` trong khối `(...)`

CMD thường mở rộng `%VAR%` **khi phân tích cả một khối lệnh trong ngoặc**, trước khi chạy lần lượt các câu lệnh bên trong.

```bat
@echo off
(
    cmd /d /c exit /b 7
    echo Co the la gia tri cu: %ERRORLEVEL%
)
```

Dòng `echo` có thể hiển thị **trạng thái đã có trước khi khối chạy**, không phải trạng thái `7` của lệnh bên trên. Đây không phải lỗi riêng của `ERRORLEVEL`; nó là cơ chế mở rộng biến của CMD.

Trong batch khi cần giá trị cập nhật bên trong khối, có thể dùng **delayed expansion**:

```bat
@echo off
setlocal EnableDelayedExpansion
(
    cmd /d /c exit /b 7
    set "saved=!ERRORLEVEL!"
    echo Ma vua luu: !saved!
)
endlocal
```

`!ERRORLEVEL!` được mở rộng tại thời điểm thực thi câu lệnh, cho phép bắt trạng thái mới hơn trong khối. **Lưu ý:** delayed expansion có thể làm biến dạng dữ liệu chứa dấu `!` nếu bạn xử lý chuỗi người dùng tùy ý; không bật nó vô điều kiện khi tác vụ yêu cầu giữ dữ liệu nguyên văn.

### 14.3. Môi trường có biến tên `ERRORLEVEL`

Trong CMD, phép mở rộng `%ERRORLEVEL%` có hành vi đặc biệt khi không có biến môi trường cùng tên, nhưng **một biến môi trường thực sự tên `ERRORLEVEL` có thể che khuất** giá trị động dự kiến. Khi gỡ lỗi, cần xét cả biến môi trường và trạng thái lệnh, không tự giả định mọi ký hiệu `%ERRORLEVEL%` đều phản ánh chính xác kết quả mới nhất.

`ERRORLEVEL` ở CMD và `$LASTEXITCODE` ở PowerShell không phải cùng một biến; mỗi shell quản lý trạng thái theo cơ chế của nó.

## 15. Bảng so sánh Bash, PowerShell và CMD

| Nhiệm vụ | Bash / POSIX `sh` | PowerShell | CMD |
| --- | --- | --- | --- |
| Trạng thái gần nhất | `$?` dạng số | `$?` dạng Boolean | `ERRORLEVEL` dạng số/trạng thái |
| Mã native cần giữ | `status=$?` ngay sau lệnh | `$nativeStatus = $LASTEXITCODE` ngay sau native command | `set "saved=%ERRORLEVEL%"` ngay sau lệnh, ngoài khối |
| Kiểm tra thành công | `if command; then ...` | `try/catch` cho terminating errors; `$?` nếu cần | `if errorlevel ...` theo quy tắc ngưỡng |
| Pipeline nhiều stage | `PIPESTATUS` chỉ trong Bash; `pipefail` tùy shell | Pipeline đối tượng/native có cơ chế riêng; không có `PIPESTATUS` Bash | Không có mảng `PIPESTATUS` Bash |
| Lệnh/log tiếp theo | Có thể đổi `$?` | Có thể đổi `$?`; không nhất thiết đổi `$LASTEXITCODE` | Có thể đổi trạng thái; `%VAR%` có thể được mở rộng sớm trong khối |
| Truyền mã khi thoát script | `exit "$status"` | `exit $nativeStatus` khi chính sách yêu cầu | `exit /b %saved%` trong batch khi phù hợp |

**Quy tắc chung:** tìm hiểu **trạng thái của đúng lệnh**, **đúng shell**, rồi **lưu ngay vào biến riêng**. Sau khi lưu, mới in log, đo thời gian, thao tác file tạm hoặc đưa ra quyết định.

## 16. Mẫu script Bash: giữ lỗi gốc và báo lỗi rõ

Ví dụ sau tạo ra một lỗi có chủ đích nhưng **không sửa file**. Nó dùng hàm để minh họa cách bảo toàn mã thoát và mã cleanup.

```bash
#!/usr/bin/env bash

run_task() {
  # Minh họa tác vụ thất bại.
  return 7
}

cleanup_task() {
  # Minh họa cleanup thành công.
  return 0
}

main() {
  local task_status=0
  local cleanup_status=0

  if run_task; then
    printf 'Tác vụ thành công\n'
  else
    task_status=$?
    printf 'Tác vụ thất bại, mã %d\n' "$task_status" >&2
  fi

  if cleanup_task; then
    printf 'Cleanup thành công\n'
  else
    cleanup_status=$?
    printf 'Cleanup lỗi, mã %d\n' "$cleanup_status" >&2
  fi

  # Chính sách của ví dụ: ưu tiên trả lỗi của tác vụ chính.
  if (( task_status != 0 )); then
    return "$task_status"
  fi
  return "$cleanup_status"
}

if main; then
  printf 'Kết thúc thành công\n'
  exit 0
else
  final_status=$?
  printf 'Script trả mã %d\n' "$final_status" >&2
  exit "$final_status"
fi
```

Kết quả mong đợi:

```text
Tác vụ thất bại, mã 7
Cleanup thành công
Script trả mã 7
```

Các dòng lỗi được gửi sang **stderr**, nên thứ tự hiển thị khi kết hợp stdout/stderr có thể phụ thuộc terminal hoặc nơi thu log. Trạng thái cuối của script vẫn là `7` vì `main` và nhánh `else` **trả lại mã đã lưu**.

**Chính sách “ưu tiên lỗi của tác vụ chính” chỉ là một ví dụ.** Nếu cleanup cũng thất bại và tác động tới an toàn hệ thống, hãy báo đồng thời hai lỗi, có thể chọn mã tổng hợp hoặc phân loại riêng theo hợp đồng CI/service. Mục tiêu là **không để một `printf` thành công vô tình xóa ý nghĩa của lỗi chính**.

## 17. Các lỗi thường gặp khi chẩn đoán mã thoát

| Hiện tượng | Nguyên nhân phổ biến | Cách sửa |
| --- | --- | --- |
| `false` thất bại nhưng `$?` in `0` | Có `printf`, `echo` hoặc lệnh thành công chen vào | Gán `status=$?` ngay sau `false` |
| Lần in `$?` đầu là `1`, lần sau là `0` | Lệnh in đầu tiên đã cập nhật trạng thái | Lưu mã vào biến rồi in nhiều lần |
| `if ! command; then status=$?` lưu `0` | `!` đảo trạng thái | Dùng `if command; then ... else status=$?; fi` |
| Hàm có lệnh lỗi nhưng trả `0` | Lệnh cuối trong hàm là log thành công | Lưu mã và `return "$status"` |
| `local output=$(cmd)` làm mất lỗi | Mã của builtin `local` che mã substitution | Khai báo `local output` trước, gán và chụp `$?` riêng |
| `$(...)` bên trong có lỗi nhưng ngoài thấy `0` | Lệnh cuối trong substitution thành công | Kiểm tra lỗi và `exit` rõ ở bên trong |
| Pipeline có stage đầu lỗi nhưng `$? = 0` | Bash lấy trạng thái stage cuối | Chụp `PIPESTATUS` hoặc bật `pipefail` thích hợp |
| Mảng `PIPESTATUS` chỉ còn một giá trị `0` | Có lệnh khác chạy trước khi chụp | Sao chép ngay `codes=( "${PIPESTATUS[@]}" )` |
| `set -e` khiến script dừng trước khi ghi log | Lệnh lỗi nằm trong ngữ cảnh chịu tác động `errexit` | Đưa lệnh vào điều kiện `if` có xử lý trạng thái |
| `|| true` làm CI báo xanh | Lỗi bị cố ý thay bằng mã thành công | Chỉ bỏ qua lỗi đã xác định; báo các lỗi khác |
| Job nền có mã thoát không rõ | Chỉ kiểm tra trạng thái lúc launch | `wait "$pid"` rồi chụp trạng thái |
| PowerShell `$LASTEXITCODE` vẫn là mã cũ | Lệnh vừa chạy là cmdlet, không phải native executable | Dùng `$?`/`try-catch` theo loại lệnh |
| PowerShell `$?` đổi sau log | Lệnh ghi log là lệnh gần nhất | Chụp `$wasSuccessful = $?` ngay |
| CMD `%ERRORLEVEL%` trong `(...)` là số cũ | Mở rộng `%...%` từ lúc parse khối | Dùng delayed expansion đúng ngữ cảnh |
| `if errorlevel 1` nhầm là mã đúng bằng 1 | CMD so sánh **lớn hơn hoặc bằng** | Kiểm tra đúng mã đã lưu nếu cần |
| Có thông báo trên stderr nhưng mã `0` | Công cụ coi đó là cảnh báo | Đọc hợp đồng CLI, không suy chỉ từ stderr |
| Không có stdout nhưng mã khác `0` | Lệnh có thể thất bại mà không in dữ liệu | Kiểm tra mã và stderr độc lập |

### 17.1. Quy trình debug sáu bước

1. **Xác định đúng lệnh** cần kiểm tra: builtin, function, pipeline, lệnh native hay cmdlet.
2. **Chụp trạng thái ngay**: `$?` trong Bash, `PIPESTATUS` sau pipeline Bash, `$LASTEXITCODE` sau native PowerShell, `ERRORLEVEL` trong CMD.
3. **Ghi lại tên lệnh và thời điểm** cùng mã đã lưu, không ghi thông tin bí mật trong đối số hoặc môi trường.
4. **Phân biệt trạng thái nghiệp vụ với lỗi thực thi**: “không tìm thấy” đôi khi là kết quả hợp lệ.
5. **Kiểm tra stdout, stderr, dữ liệu đầu ra** và điều kiện chạy; không dùng mã thoát như tín hiệu duy nhất.
6. **Trả lại mã theo hợp đồng** sau cleanup/log, rồi thử ít nhất một trường hợp thành công, một lỗi dự kiến và một lỗi không dự kiến.

## 18. Bài tập thực hành và lời giải

### Bài 1 — Lệnh nào là nguồn gốc của mã được in?

```bash
false
echo 'debug'
printf 'rc=%s\n' "$?"
```

**Câu hỏi:** Dòng cuối thường in `rc=0` hay `rc=1`?

**Đáp án:** Thường là `rc=0`, vì `echo` vừa thành công. Muốn in mã của `false`, phải làm ngay `status=$?` trước khi `echo`.

### Bài 2 — Lưu đúng và dùng nhiều lần

```bash
false
status=$?
printf 'Lần 1: %s\n' "$status"
printf 'Lần 2: %s\n' "$status"
```

**Đáp án:** Cả hai lần đều in `1` vì biến `status` đã giữ giá trị. Trong khi đó, `$?` được cập nhật sau mỗi lệnh `printf`.

### Bài 3 — Phủ định làm mất mã gốc

```bash
if ! false; then
  status=$?
  printf '%s\n' "$status"
fi
```

**Đáp án:** Thường in `0` vì `! false` đã thành công. Sử dụng nhánh `else` của `if false; then ... else status=$?; fi` để lấy mã `1`.

### Bài 4 — Một hàm báo thành công giả

```bash
task() {
  false
  printf 'Đã chạy\n'
}

task
printf '%s\n' "$?"
```

**Đáp án:** Thường in `0` vì hàm trả trạng thái của lệnh `printf` cuối. Cần lưu mã của `false` và `return "$status"` nếu chính sách muốn báo lỗi gốc.

### Bài 5 — Command substitution che lỗi

```bash
result=$(false; printf 'fallback\n')
status=$?
```

**Câu hỏi:** Vì sao `status` thường bằng `0`?

**Đáp án:** Command substitution kết thúc bằng `printf` thành công. Muốn thất bại bên trong được truyền ra ngoài, phải xử lý lỗi và trả mã rõ ràng ngay trong substitution.

### Bài 6 — `local` và command substitution

```bash
check() {
  local value=$(false)
  printf 'status=%s\n' "$?"
}
```

**Đáp án:** Thường in `status=0` do builtin `local` thành công. Tách thành `local value; value=$(false); status=$?` và kiểm tra biến `status`.

### Bài 7 — Pipeline và `PIPESTATUS`

```bash
false | true | true
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[*]}"
```

**Đáp án:** Thường là `1 0 0`. Nếu chèn `echo debug` trước phép gán `codes`, kết quả không còn là ba trạng thái của pipeline ban đầu.

### Bài 8 — Thêm `pipefail` làm gì?

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf '%s\n' "$status"
)
```

**Đáp án:** Thường in `1`. Không bật `pipefail`, pipeline thường trả `0` từ `true` cuối.

### Bài 9 — Lệnh nền và `wait`

```bash
(
  ( sleep 0.1; exit 7 ) &
  pid=$!
  wait "$pid"
  status=$?
  printf 'Mã=%s\n' "$status"
)
```

**Đáp án:** Thường in `Mã=7`. Trạng thái cần được chụp **sau `wait`**, không phải chỉ sau khi đặt lệnh chạy nền.

### Bài 10 — PowerShell: lấy mã native

```powershell
& cmd.exe /d /c "exit /b 5"
$saved = $LASTEXITCODE
Write-Output "Mã=$saved"
```

**Đáp án:** Trên Windows có `cmd.exe`, thông thường in `Mã=5`. `$saved` giữ mã ngay cả khi lệnh in sau đó có trạng thái PowerShell riêng.

### Bài 11 — Dữ liệu Boolean khác lỗi cmdlet

```powershell
$exists = Test-Path -LiteralPath './chua-co-file.txt'
$ok = $?
```

**Đáp án:** File không tồn tại có thể làm `$exists = False` nhưng `$ok = True`, vì cmdlet kiểm tra thành công. Boolean trả về là **dữ liệu**, không phải exit code.

### Bài 12 — CMD: mã trong khối

```bat
@echo off
(
    cmd /d /c exit /b 7
    echo %ERRORLEVEL%
)
```

**Câu hỏi:** Vì sao có thể không in `7`?

**Đáp án:** `%ERRORLEVEL%` trong block thường được mở rộng **khi parse cả khối**, trước lúc lệnh `cmd /d /c exit /b 7` chạy. Trong batch, dùng `setlocal EnableDelayedExpansion`, đọc `!ERRORLEVEL!` khi thực thi và chú ý dữ liệu chứa `!`.

### Bài 13 — `grep` không khớp có phải hệ thống lỗi không?

```bash
printf '%s\n' 'INFO api ready' | grep -F 'ERROR'
status=$?
```

**Đáp án:** Thông thường `status=1` là “không có dòng khớp”, **không phải lỗi I/O**. Script phải quyết định điều đó có chấp nhận được không, thay vì luôn chuyển thành cảnh báo hệ thống.

### Bài 14 — Cleanup có che lỗi chính?

```bash
false
printf 'dọn dẹp xong\n'
exit $?
```

**Đáp án:** Script thường thoát với `0` vì `printf` thành công; lỗi `false` bị che. Sửa bằng `false; original=$?; printf 'dọn dẹp xong\n'; exit "$original"` trong tình huống minh họa, và quản lý riêng lỗi cleanup khi nó là thao tác thật.

## 19. Ghi nhớ

- **`$?` trong Bash/POSIX `sh` là trạng thái gần nhất**, không phải lịch sử lỗi. `printf`, `echo`, `test`, phép gán hoặc gọi hàm mới có thể thay trạng thái; hãy **lưu ngay `status=$?`**.
- **`if command; then ... else status=$?; fi`** giúp xử lý lỗi đúng thời điểm; dùng `!` sẽ đảo trạng thái nên không thể đọc lại mã gốc qua `$?` trong nhánh `then`.
- **Hàm và command substitution** thường phản ánh trạng thái của lệnh cuối; tránh `local result=$(command)` nếu cần giữ mã của command substitution. Chủ động `return`/`exit` mã đã lưu.
- **Pipeline Bash:** `$?` mặc định phản ánh lệnh cuối; sao chép **`PIPESTATUS` ngay sau pipeline**, hoặc dùng `pipefail` khi chính sách lỗi yêu cầu. Đừng chen lệnh debug trước khi đọc.
- **`set -e`, traps, cleanup và `wait`** không thay thế việc quản lý trạng thái rõ ràng; phải phân biệt lỗi tác vụ, lỗi dọn dẹp và trạng thái tiến trình nền.
- **PowerShell:** chụp `$LASTEXITCODE` sau lệnh native; `$?` là Boolean của lệnh PowerShell gần nhất. **CMD:** chụp `ERRORLEVEL` kịp thời và lưu ý `%...%` có thể được mở rộng sớm trong khối `(...)`.
- Mã thoát, stdout/stderr và kết quả nghiệp vụ là **những tín hiệu khác nhau**. Kiểm thử các nhánh thành công, không có dữ liệu và lỗi thật để tránh báo thành công giả trong script/CI.
