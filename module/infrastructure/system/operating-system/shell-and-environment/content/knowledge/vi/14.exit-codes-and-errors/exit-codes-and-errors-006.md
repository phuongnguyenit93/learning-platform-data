# `set -e` và các trường hợp cần kiểm tra tường minh

Trong một Bash script tự động hóa, câu lệnh `set -e` trông như một cách đơn giản để “dừng ngay nếu có lỗi”. Nhưng một script vẫn có thể **chạy tiếp dù lệnh bên trong thất bại**, hoặc **dừng ngoài ý muốn** khi một tiện ích trả mã khác 0 để diễn đạt một kết quả bình thường, chẳng hạn “không tìm thấy mẫu”. Nguyên nhân là `set -e` (*errexit*) **không phải cơ chế bắt ngoại lệ**: nó tuân theo những quy tắc cú pháp cụ thể, có các trường hợp được miễn trừ và phụ thuộc vào cấu trúc lệnh.

Bài thuộc chương **Mã thoát và lỗi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung giúp người học quản lý mã thoát, stdout/stderr, pipeline, quoting và tiến trình trong Bash; nhận diện giới hạn của `set -e`, quyết định khi nào cần **kiểm tra tường minh** bằng `if`, `case`, `wait`, `PIPESTATUS` hoặc biến trạng thái, đồng thời phân biệt Bash với PowerShell và Windows CMD để tự động hóa an toàn, dễ kiểm tra.

## 1. Mã thoát là tín hiệu điều khiển, không phải thông báo lỗi

Trong Unix-like shell, mỗi lệnh hoàn thành với một **exit status**:

- `0` thường biểu thị thành công.
- Giá trị **khác `0`** biểu thị một trạng thái không thành công theo **hợp đồng của lệnh**.
- Một số lệnh dùng mã khác `0` cho kết quả **có thể dự kiến**, không hẳn là sự cố hệ thống.

Ví dụ:

| Lệnh | Trường hợp | Mã thường gặp |
| --- | --- | --- |
| `true` | Thành công | `0` |
| `false` | Chủ động báo không thành công | `1` |
| `grep -q 'ERROR' file` | Có dòng khớp | `0` |
| `grep -q 'ERROR' file` | Không có dòng khớp | `1` |
| `grep -q 'ERROR' file` | Lỗi đọc hoặc lỗi xử lý | Thường lớn hơn `1`; tùy bản `grep` |
| `test -f file` | Tệp tồn tại và là regular file | `0` |
| `test -f file` | Điều kiện không đúng | `1` |
| Chương trình tự viết | Trả mã theo hợp đồng riêng | Do tác giả chương trình quy định |

Trong Bash, biến đặc biệt **`$?`** giữ trạng thái của **lệnh/pipeline vừa hoàn thành**. Phải đọc hoặc lưu nó **ngay sau lệnh cần kiểm tra**:

```bash
bash -c 'exit 7'
status=$?
printf 'Exit status: %s\n' "$status"
```

Lệnh `printf` cũng có trạng thái riêng, nên nếu không có dòng `status=$?`, việc in thông báo trước rồi mới đọc `$?` sẽ làm mất trạng thái ban đầu.

**Không nhầm ba khái niệm**:

1. **stdout**: dữ liệu đầu ra thường.
2. **stderr**: luồng chẩn đoán/lỗi, không nhất thiết chỉ được ghi khi exit status khác `0`.
3. **exit status**: kết quả số nguyên dùng để quyết định nhánh thực thi và báo trạng thái cho caller.

Một chương trình có thể in thông báo cảnh báo lên stderr nhưng trả `0`; hoặc trả mã `7` mà không in dòng nào. **`set -e` quan sát trạng thái**, không phân tích nội dung stderr.

## 2. `set -e` thực sự làm gì?

Trong Bash, bật `errexit` bằng:

```bash
set -e
```

Hoặc khi gọi script:

```bash
bash -e script.sh
```

Trong các ngữ cảnh đủ điều kiện, khi một lệnh/pipeline được shell coi là thất bại, shell có thể **thoát ngay trước khi chạy lệnh kế tiếp**. Nhưng các quy tắc ngoại lệ quan trọng làm cho nhận định “mọi lỗi đều dừng” trở thành sai.

Ví dụ chạy trong **Bash con** để không làm kết thúc phiên hiện tại:

```bash
bash -c '
  set -e
  printf "before\n"
  false
  printf "after\n"
'
printf 'Shell cha tiep tuc\n'
```

Trong Bash con, `false` có trạng thái `1` và xuất hiện như một lệnh đơn bình thường, nên `printf "after\n"` **không** chạy. Shell cha, nếu không bật `set -e`, vẫn tiếp tục sau khi Bash con thoát.

Để đọc trạng thái của Bash con **trước lệnh tiếp theo**:

```bash
bash -c 'set -e; false; printf "unreachable\n"'
status=$?
printf 'Child exited: %s\n' "$status"
```

Không đặt ví dụ đang thử `set -e` trực tiếp vào script sản xuất có nhiều bước ghi/xóa tệp. Dùng Bash con hoặc vùng thử nghiệm cô lập để quan sát kết quả.

### 2.1. Các mục đích thường nhầm lẫn

`set -e` có thể hữu ích cho một số script tuyến tính đơn giản, nhưng nó **không tự**:

- Bắt mọi lệnh trả mã khác `0` trong mọi cấu trúc cú pháp.
- Phân biệt kết quả “không có dữ liệu” với lỗi hệ thống.
- Biết nhiều thành phần trong pipeline đã thành công hay chưa.
- Xác thực tham số, đường dẫn, định dạng dữ liệu và quyền truy cập.
- Rollback thao tác ghi, đóng tài nguyên hay xóa tệp tạm khi lỗi.
- Bắt lỗi của mọi tiến trình nền hoặc process substitution.
- Đảm bảo file ghi được đầy đủ, có thể đọc lại hoặc được lưu bền vững.
- Chuyển stderr thành một dấu hiệu thất bại chính xác.
- Thay thế kiểm tra kết quả chương trình native trong PowerShell.

**Nguyên tắc thiết kế:** dùng `set -e` như một lớp hỗ trợ tùy chọn, còn những điểm quyết định nghiệp vụ, tác động dữ liệu và xử lý lỗi dự kiến phải có **nhánh kiểm tra tường minh**.

## 3. Bảng trường hợp Bash *không* áp dụng `errexit` như người mới kỳ vọng

Đây là phần quan trọng nhất của bài. Khi một lệnh thất bại, Bash thường **không thoát vì `set -e`** nếu trạng thái của lệnh đang được dùng làm **điều kiện điều khiển luồng**, hoặc lệnh nằm ở một vị trí được miễn trừ.

| Cấu trúc | Ví dụ | Vì sao không dừng tại trạng thái khác `0`? |
| --- | --- | --- |
| Điều kiện `if` hoặc `elif` | `if grep -q x file; then ...; fi` | Trạng thái đang được dùng để chọn nhánh. |
| Điều kiện `while` hoặc `until` | `while read -r line; do ...; done` | Kết quả false thường là cách vòng lặp dừng. |
| Lệnh **không phải lệnh cuối** trong danh sách `&&` / `||` | `false && echo skipped` | Lệnh trước `&&`/`||` tham gia cơ chế short-circuit. |
| Lệnh có kết quả bị phủ định bằng `!` | `if ! command; then ...; fi` | `!` đảo trạng thái; `errexit` không xử lý phần bị phủ định như lệnh đơn bình thường. |
| Thành phần pipeline **không phải cuối** | `false | cat` | Trạng thái pipeline mặc định thường theo lệnh cuối, trừ khi bật `pipefail`. |
| Hàm hoặc compound command được gọi ở vị trí miễn trừ | `if my_function; then ...; fi` | Quy tắc bỏ qua `errexit` có thể áp dụng **bên trong toàn thân** hàm/compound command. |

Quy tắc ở các dòng cuối đặc biệt dễ gây bất ngờ. **Việc một hàm có `set -e` ở bên trong không đảm bảo nó sẽ thoát ngay** nếu bản thân lời gọi hàm đang nằm trong một điều kiện mà `errexit` được miễn trừ.

### 3.1. Mục đích của việc miễn trừ

Các cú pháp `if`, `while`, `&&` và `||` được thiết kế để **kiểm tra trạng thái**. Nếu Bash luôn thoát ngay khi điều kiện trả false, ta không thể viết `if test -f file; then ... else ... fi` hay vòng `while read` đúng ý định.

Vì vậy, đây là **quy tắc ngôn ngữ**, không phải Bash “bỏ sót lỗi ngẫu nhiên”. Vấn đề phát sinh khi người viết **dùng mã khác `0` làm tín hiệu lỗi nghiêm trọng**, nhưng vô tình đặt lệnh vào vị trí mà `set -e` không còn bảo vệ.

## 4. `if`, `while`, `until`: kiểm tra tình huống dự kiến

Lệnh kiểm tra tệp nên được viết như một **điều kiện**, không phải một lệnh độc lập mà `set -e` có thể coi là lỗi.

```bash
if [[ -f $input_file ]]; then
  printf 'Regular file: %s\n' "$input_file"
else
  printf 'File khong ton tai hoac khong phai regular file\n' >&2
  exit 2
fi
```

Trong Bash, `[[ ... ]]` trả `0` khi điều kiện đúng, thường trả `1` khi sai. Dưới `set -e`, `[[ -f $input_file ]]` xuất hiện một mình trên dòng có thể khiến script dừng nếu điều kiện sai, trước khi bạn in thông báo cụ thể.

### 4.1. Kiểm tra trong vòng lặp `while`

```bash
while IFS= read -r line; do
  printf 'Line: %s\n' "$line"
done < "$input_file"
```

Khi `read` gặp EOF, nó trả trạng thái khác `0`. Đây là cách `while` **kết thúc bình thường**, không phải lý do mặc định để `set -e` dừng toàn script.

Nếu tệp **không có newline ở dòng cuối**, `read` có thể gán đoạn dữ liệu cuối vào biến nhưng vẫn trả false vì chưa nhận delimiter. Khi đó có thể dùng:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Line: %s\n' "$line"
done < "$input_file"
```

Cách này xử lý đoạn cuối không có newline trong một số trường hợp văn bản thông thường. Nó **không** phải một parser byte stream tổng quát, và bản thân lỗi đọc I/O vẫn cần được xem xét nếu tính toàn vẹn dữ liệu là yêu cầu quan trọng.

### 4.2. `grep`: không tìm thấy khác với không đọc được file

Giả sử cần kiểm tra log có chuỗi literal `ERROR` hay không:

```bash
if grep -Fq -- 'ERROR' "$log_file"; then
  printf 'Log co chuoi ERROR\n'
else
  grep_status=$?
  case $grep_status in
    1)
      printf 'Khong tim thay ERROR\n'
      ;;
    *)
      printf 'Khong kiem tra duoc log (grep=%s)\n' "$grep_status" >&2
      exit "$grep_status"
      ;;
  esac
fi
```

Trong ví dụ:

- `-F` dùng tìm kiếm literal, không coi `ERROR` là regex.
- `-q` không in dòng khớp; chương trình trả trạng thái.
- `--` ngăn đối số sau nó bị hiểu là option nếu bản `grep` hỗ trợ.
- Mã `1` được xem là **không có kết quả**, không mặc nhiên là lỗi hỏng script.
- Các mã khác được xử lý riêng; chi tiết phụ thuộc bản `grep`.

`grep -q` trên một số triển khai có thể trả `0` ngay khi tìm thấy match, kể cả có những lỗi xảy ra trên đường đọc dữ liệu. Nếu tác vụ yêu cầu **phát hiện mọi lỗi đọc và xác nhận tính đầy đủ**, cần thiết kế kiểm tra nghiêm ngặt hơn thay vì dựa vào `-q`.

### 4.3. Phép toán số học có thể trả mã `1` dù phép tính đúng

Trong Bash, `(( expression ))` trả trạng thái **`0` nếu giá trị của biểu thức khác 0** và trả **`1` nếu giá trị biểu thức là 0**. Đây là cách shell chuyển *giá trị số học* thành *đúng/sai*, không nhất thiết là lỗi tính toán.

```bash
bash -c '
  set -e
  counter=0
  ((counter++))
  printf "counter=%s\n" "$counter"
'
```

`counter++` tăng biến từ `0` lên `1` nhưng **giá trị của biểu thức là giá trị cũ `0`**, nên `((counter++))` trả status `1`. Trong ngữ cảnh lệnh đơn này, `set -e` có thể kết thúc Bash con **trước** dòng `printf`.

Nếu mục tiêu đơn thuần là tăng biến mà không dùng kết quả như điều kiện, có thể viết:

```bash
counter=$((counter + 1))
```

Đây là một **phép gán**, thường trả status `0` khi thực hiện thành công. `((++counter))` cũng trả status dựa trên **giá trị sau tăng**, nên thường thành công với bộ đếm từ `0` đi lên, nhưng vẫn không phải giải pháp cho mọi giá trị có thể trở thành `0`. Nếu **cố ý** dùng số học làm phép kiểm tra, đặt biểu thức trong `if (( ... )); then` để xử lý kết quả sai như một nhánh bình thường.

## 5. Cạm bẫy `&&` và `||`

Hai toán tử này dựa trên **trạng thái lệnh**:

- `A && B`: chỉ chạy `B` khi `A` thành công.
- `A || B`: chỉ chạy `B` khi `A` thất bại.

Chúng rất hữu ích nhưng không nên xem là một cơ chế xử lý lỗi tổng quát.

### 5.1. Lệnh trước `&&`/`||` có thể thất bại mà không thoát

```bash
bash -c '
  set -e
  false && printf "not executed\n"
  printf "still running\n"
'
```

`false` nằm ở vị trí kiểm tra để quyết định chạy phần sau của `&&`, nên Bash vẫn có thể in `still running`. Điều này **không** mâu thuẫn với `set -e`; nó là một trường hợp được miễn trừ.

Tương tự:

```bash
bash -c '
  set -e
  false || printf "fallback\n"
  printf "continue\n"
'
```

Lệnh `false` không dừng script; `printf "fallback"` chạy vì nhánh `||`.

**Lưu ý:** với những lệnh ở **cuối** danh sách `&&`/`||`, nếu chúng thất bại thì có thể vẫn kích hoạt `errexit`, tùy ngữ cảnh bao ngoài. Không áp dụng câu “có `&&` hoặc `||` thì `set -e` hoàn toàn tắt” cho mọi vị trí.

### 5.2. Vì sao `A && B || C` không hoàn toàn giống `if/else`?

Ví dụ:

```bash
test_condition && do_work || recover
```

Nếu `test_condition` thành công **nhưng `do_work` thất bại**, `recover` cũng được chạy. Vì vậy, `C` không nhất thiết có nghĩa “điều kiện A sai”; nó có thể là nhánh khi **B thất bại**.

Cách rõ ràng hơn:

```bash
if test_condition; then
  if do_work; then
    printf 'Work completed\n'
  else
    rc=$?
    printf 'Work failed: %s\n' "$rc" >&2
    exit "$rc"
  fi
else
  printf 'Condition false\n'
fi
```

`test_condition` và `do_work` ở đây là **tên giữ chỗ** cho lệnh thật. Tách nhánh làm rõ ý nghĩa của từng trạng thái và tránh khôi phục hoặc ghi đè dữ liệu khi không phải mục tiêu.

### 5.3. `!` làm mất mã thoát gốc nếu dùng sai

Trong Bash:

```bash
if ! false; then
  status=$?
  printf 'Status in negated branch: %s\n' "$status"
fi
```

Dòng trên in `0`, vì `$?` là trạng thái của biểu thức **đã bị `!` đảo**, **không phải mã `1` ban đầu của `false`**.

Khi cần biết **mã lỗi nguyên gốc**, viết:

```bash
if some_command; then
  printf 'Success\n'
else
  status=$?
  printf 'Original status: %s\n' "$status" >&2
fi
```

Dùng `!` khi chỉ cần một điều kiện đúng/sai; dùng nhánh `else` để **thu chính xác mã trạng thái thất bại**.

## 6. Pipeline: `set -e` không thấy lỗi ở đầu đường ống nếu status tổng hợp vẫn là `0`

Đây là một trong những vấn đề thường gây sai kết quả CI.

```bash
bash -c '
  set -e
  false | cat
  printf "pipeline appears successful\n"
'
```

Bash mặc định dùng trạng thái **lệnh cuối** làm trạng thái pipeline. `false` trả `1`, `cat` vẫn đọc hết stdin và có thể trả `0`, vì vậy pipeline được coi là thành công và Bash tiếp tục.

### 6.1. `pipefail` thay đổi cách tính trạng thái pipeline

Trong Bash:

```bash
bash -c '
  set -e
  set -o pipefail
  false | cat
  printf "unreachable with pipefail\n"
'
```

Khi có `pipefail`, trạng thái pipeline là **mã khác 0 của thành phần thất bại ở vị trí ngoài cùng bên phải**, hoặc `0` nếu mọi thành phần thành công. Trong ví dụ, status của pipeline là `1`, và Bash con dừng trước dòng `printf` cuối.

**`pipefail` không thuộc POSIX `sh` cơ bản.** Không đặt `set -o pipefail` vào script tuyên bố tương thích mọi `/bin/sh` nếu chưa kiểm tra shell thực tế.

### 6.2. Pipeline trong điều kiện `if` vẫn không bị `errexit` làm dừng

```bash
(
  set -e
  set -o pipefail

  if false | cat; then
    printf 'Pipeline success\n'
  else
    status=$?
    printf 'Pipeline failed: %s\n' "$status"
  fi

  printf 'Can xu ly tiep sau khi da kiem tra\n'
)
```

Dù `pipefail` làm status tổng hợp thành `1`, **pipeline đang ở vị trí kiểm tra của `if`**; `set -e` không tự dừng tại đó. Nhánh `else` là nơi người viết phải quyết định **retry, bỏ qua hoặc thoát**.

Đây thường là ưu điểm: lỗi được **xử lý có chủ đích** chứ không chỉ làm biến mất tiến trình.

### 6.3. Kiểm tra cả chương trình nguồn và `tee`

Đối với một build trong Bash:

```bash
(
  set +e

  bash -c 'printf "Building\n"; exit 7' | tee /dev/null
  statuses=( "${PIPESTATUS[@]}" )

  printf 'Producer: %s\n' "${statuses[0]}"
  printf 'tee: %s\n' "${statuses[1]}"

  if (( statuses[0] != 0 || statuses[1] != 0 )); then
    printf 'Build hoac ghi log loi\n' >&2
    exit 1
  fi
)
```

Tại sao cần **`statuses=( "${PIPESTATUS[@]}" )` ngay sau pipeline**?

- Bash có mảng đặc biệt `PIPESTATUS` chứa status từng thành phần của **foreground pipeline vừa kết thúc**.
- Một lệnh hoặc phép gán khác có thể thay đổi `PIPESTATUS`, nên phải sao chép **trước khi `printf` hay kiểm tra khác chạy**.
- Trạng thái `tee=0` **không chứng minh** producer thành công. Việc in được log và việc chạy thành công là **hai điều kiện độc lập**.

`PIPESTATUS` là tính năng Bash, không dùng được trong POSIX `sh`. Trong một số quy trình chỉ cần tổng hợp, `set -o pipefail` đủ; nếu cần báo cáo chính xác từng thành phần, giữ các trạng thái riêng.

### 6.4. `pipefail` và lỗi `SIGPIPE` ngoài ý muốn

Xét:

```bash
printf 'a\nb\nc\n' | head -n 1
```

`head` chỉ cần dòng đầu, rồi có thể đóng pipe trước khi upstream hoàn tất. Nếu upstream tiếp tục ghi, nó có thể nhận **`SIGPIPE`** hoặc lỗi **broken pipe**. Với lượng dữ liệu nhỏ như ví dụ, upstream có thể đã ghi xong trước khi `head` đóng, nên **không bảo đảm** có lỗi.

Khi bật `pipefail`, một pipeline có downstream chủ động đọc một phần (như `head -n 1`) có thể báo trạng thái khác `0`, dù việc lấy một dòng đầu là mục tiêu mong muốn. Do đó, **không diễn giải mọi mã khác 0 từ pipeline như một loại lỗi giống nhau**. Hãy chọn cấu trúc xử lý có kiểm tra phù hợp với việc tiêu thụ sớm dữ liệu.

## 7. Hàm Bash: trường hợp bỏ qua `errexit` trong toàn thân hàm

Đây là cạm bẫy ít trực quan nhưng rất quan trọng.

### 7.1. Hàm được gọi như một lệnh đơn

```bash
bash -c '
  set -e

  work() {
    printf "start\n"
    false
    printf "done\n"
  }

  work
  printf "after work\n"
'
```

Vì `work` được gọi ở vị trí lệnh đơn thông thường, lệnh `false` có thể khiến Bash con thoát **trước** `done` và `after work`.

### 7.2. Cùng hàm nhưng gọi trong điều kiện `if`

```bash
bash -c '
  set -e

  work() {
    printf "start\n"
    false
    printf "done\n"
  }

  if work; then
    printf "work reported success\n"
  else
    printf "work reported failure\n"
  fi
'
```

Kết quả bất ngờ: Bash có thể in **`start`**, **`done`** và **`work reported success`**. Lý do:

1. Lời gọi `work` là điều kiện của `if`.
2. Trong trường hợp Bash bỏ qua `errexit` cho lời gọi này, các lệnh **bên trong thân hàm** cũng không được `set -e` tự dừng như ở ví dụ trước.
3. `false` thất bại, nhưng lệnh `printf "done"` tiếp tục và thành công.
4. Status của hàm khi không có `return` tường minh thường là status của **lệnh cuối**, tức `0`.

**Hậu quả:** việc “bọc một hàm trong `if` để xử lý lỗi” có thể thay đổi cách thân hàm chạy, khiến những lệnh hỏng bên trong bị che bởi lệnh thành công sau đó.

### 7.3. Viết hàm với hợp đồng trả mã rõ ràng

Nếu một bước bên trong **bắt buộc** thành công, hãy kiểm tra ngay tại bước đó:

```bash
run_step() {
  local input_file=$1

  if ! [[ -r $input_file ]]; then
    printf 'File khong doc duoc: %s\n' "$input_file" >&2
    return 2
  fi

  if grep -Fq -- 'READY' "$input_file"; then
    printf 'Ready\n'
  else
    local grep_status=$?
    case $grep_status in
      1)
        printf 'Chua co READY\n' >&2
        return 3
        ;;
      *)
        printf 'Grep error: %s\n' "$grep_status" >&2
        return "$grep_status"
        ;;
    esac
  fi

  return 0
}

if run_step "$input_file"; then
  printf 'Input passed\n'
else
  status=$?
  printf 'Input failed with status %s\n' "$status" >&2
  exit "$status"
fi
```

Hàm này có thể được gọi **trong hoặc ngoài điều kiện `if`** mà vẫn giữ ý nghĩa cốt lõi, vì các bước quan trọng tự kiểm tra và `return` khi gặp tình huống không thể tiếp tục.

Ở đây `if ! [[ -r $input_file ]]` chỉ cần kết quả boolean nên dùng `!` không mất thông tin quan trọng; riêng với `grep`, mã `1` và lỗi khác `1` cần phân biệt nên dùng **`else` lấy `$?`**.

## 8. Command substitution: lỗi dễ bị mất trong `$(...)`

Command substitution thu stdout của một lệnh hoặc nhóm lệnh vào chuỗi:

```bash
value=$(some_command)
```

Nó rất tiện nhưng có **hai lớp trạng thái**: các lệnh thực hiện **bên trong substitution** và lệnh **gán biến ở ngoài**.

### 8.1. Bash thường bỏ `errexit` trong command substitution

Trong nhiều cấu hình Bash mặc định (không bật POSIX mode hoặc `inherit_errexit`), Bash **xóa tùy chọn `-e` ở môi trường command substitution**. Vì vậy:

```bash
bash -c '
  set -e
  value=$(false; printf "fallback\n")
  printf "Captured: [%s]\n" "$value"
'
```

Bash con có thể in **`Captured: [fallback]`**: `false` thất bại bên trong substitution, nhưng `printf` thành công và là lệnh cuối, nên phép gán bên ngoài có status `0`.

Điều này không có nghĩa **mọi** phép gán với command substitution đều trả `0`. Nếu lệnh cuối substitution trả mã khác `0`, một phép gán đơn như `value=$(false)` thường có status khác `0` và có thể khiến `set -e` thoát.

### 8.2. `inherit_errexit` và Bash POSIX mode

Bash 4.4 trở lên có tùy chọn:

```bash
shopt -s inherit_errexit
```

Nó làm command substitution kế thừa trạng thái `errexit` trong những ngữ cảnh thích hợp. Bash chạy trong POSIX mode cũng có quy tắc kế thừa liên quan. **Tùy chọn này không tồn tại trong mọi bản Bash**, và nó **không xóa bỏ** các ngoại lệ của `if`, `&&`, `||`, `!` hay các ngữ cảnh khác.

Do đó, viết script đòi tính di động không nên phụ thuộc hoàn toàn vào chi tiết này. Hãy **kiểm tra trạng thái tường minh** của bước cần thiết.

### 8.3. `local`, `export` và `readonly` có thể che trạng thái substitution

Một lỗi điển hình bên trong hàm:

```bash
get_value() {
  local value=$(false)
  printf 'Value: [%s]\n' "$value"
}
```

`local` là một **builtin có status riêng**. Lời gọi `local value=$(false)` có thể trả `0` vì khai báo biến thành công, **che lỗi của `false`**. Tương tự, ghép command substitution vào một lời gọi `export` hoặc `readonly` có thể khiến trạng thái của builtin lấn át trạng thái lệnh con.

Để có thể kiểm tra chính xác:

```bash
get_value() {
  local value

  if value=$(some_command); then
    printf 'Value: [%s]\n' "$value"
  else
    local status=$?
    printf 'some_command failed: %s\n' "$status" >&2
    return "$status"
  fi
}
```

Khai báo biến **riêng**, rồi thực hiện **phép gán cần kiểm tra**. Dùng nhánh `if` chủ động xử lý lỗi; không trông vào `set -e` để “đoán” trạng thái từ một phép gán phức hợp.

### 8.4. Command substitution không giữ nguyên mọi byte đầu ra

Ngoài exit code, command substitution **loại bỏ các newline cuối** của stdout, và biến chuỗi Bash không lưu được byte NUL. Vì vậy, không dùng `files=$(find . -print0)` để giữ danh sách pathname phân cách NUL. Đây là lỗi **tính toàn vẹn dữ liệu**, dù mọi lệnh có thể trả `0`.

Khi cần danh sách tên tệp, dùng `find -exec`, pipeline NUL-aware hoặc mảng/vòng đọc thích hợp; không để quyết định xử lý đầu vào phụ thuộc vào một phép gán đã làm mất ranh giới bản ghi.

## 9. Process substitution và tiến trình nền: không chỉ dựa vào `set -e`

Bash có process substitution:

```bash
while IFS= read -r line; do
  printf 'Line: %s\n' "$line"
done < <(some_producer)
```

Cách viết này giúp vòng `while` ở shell hiện tại trong những trường hợp phù hợp, nhưng status của **`some_producer` chạy trong process substitution** không tự trở thành status của vòng lặp. `set -e` trong shell gọi **không phải cơ chế đáng tin** để thu lỗi producer ẩn phía sau `<(...)`.

Nếu nguồn có thể thất bại và việc có đủ dữ liệu là quan trọng, cân nhắc **pipeline kết hợp `pipefail`**, một tệp/luồng tạm được quản lý rõ ràng, hoặc API tiến trình cho phép thu riêng status của producer.

### 9.1. Lệnh nền `&` không tự báo lỗi cho lệnh kế tiếp

```bash
bash -c 'exit 7' &
pid=$!

printf 'Launched PID: %s\n' "$pid"
```

Lệnh nền được tạo thành công **không có nghĩa tiến trình con sẽ thành công**. Muốn lấy trạng thái thực của nó, dùng `wait`:

```bash
if wait "$pid"; then
  printf 'Background job succeeded\n'
else
  status=$?
  printf 'Background job failed: %s\n' "$status" >&2
fi
```

`wait` có thể trả mã thất bại của tiến trình con hoặc mã khác do lỗi điều phối, tín hiệu hay PID không hợp lệ. **Chủ động kiểm tra `wait`** trước khi nói công việc hoàn tất. Nếu chỉ chạy `wait "$pid"` như một lệnh đơn dưới `set -e`, Bash có thể thoát trước khi bạn thu và diễn giải trạng thái.

### 9.2. Biến thể với nhiều công việc song song

Khi chạy nhiều job nền, mỗi job có PID và kết quả riêng. `set -e` không tự cung cấp một bảng trạng thái các job. Hãy quản lý danh sách PID, gọi `wait` có kiểm tra từng PID và xác định chính sách:

- Nếu một job thất bại, có hủy các job còn lại không?
- Có cần chờ mọi job hoàn tất để dọn tài nguyên không?
- Có cần giữ mã thoát từng job hay chỉ mã tổng hợp?
- Có phải xóa sản phẩm đầu ra chưa hoàn chỉnh sau lỗi không?

Tránh viết `wait` không kèm xử lý trong script quan trọng rồi giả định mọi job đều thành công.

## 10. `set -e`, `set -u`, `pipefail` và `ERR trap` không phải một tính năng

Dòng thường thấy trong Bash:

```bash
set -euo pipefail
```

Nó kết hợp **ba cơ chế khác nhau**:

| Thiết lập | Tác dụng chính | Giới hạn |
| --- | --- | --- |
| `set -e` | Thoát ở một số lỗi lệnh không được miễn trừ. | Có ngoại lệ cú pháp, hàm và substitution. |
| `set -u` (*nounset*) | Một số cách tham chiếu biến chưa được gán trở thành lỗi shell. | Không kiểm tra giá trị hợp lệ, không xử lý mọi giá trị rỗng. |
| `set -o pipefail` | Pipeline phản ánh lỗi ở các thành phần không phải cuối. | Không cho biết mọi mã thành phần nếu chỉ đọc `$?`. |

Các thiết lập này có thể hỗ trợ script, nhưng cũng đòi hỏi kiểm soát những giá trị **được phép không tồn tại**. Với biến môi trường tùy chọn, chẳng hạn, có thể dùng:

```bash
mode=${APP_MODE:-test}
```

`:-` sử dụng giá trị mặc định khi biến không được đặt **hoặc rỗng**. Nếu muốn phân biệt hai trường hợp, phải dùng biểu thức/phép kiểm tra thích hợp; không suy diễn từ `set -u`.

### 10.1. `trap ERR` để ghi log chứ không thay thế nhánh xử lý

Trong Bash:

```bash
bash -c '
  set -e
  trap '\''printf "ERR on line %s, status=%s\n" "$LINENO" "$?" >&2'\'' ERR
  false
'
```

`ERR` trap có thể được gọi khi một lệnh thất bại ở vị trí tương ứng. Nhưng **điều kiện miễn trừ của `ERR` trap có nhiều điểm tương tự `errexit`**: nó không phải một hook được gọi cho mọi trạng thái khác `0`.

Khi muốn truyền trap `ERR` vào hàm, command substitution và subshell ở ngữ cảnh Bash phù hợp, có tùy chọn `set -E` (*errtrace*); nhưng ngay cả vậy vẫn còn các giới hạn/ngoại lệ cú pháp. Không dùng trap như cơ chế khôi phục trạng thái tự động cho mọi lỗi nghiệp vụ.

**Đừng dựa duy nhất vào trap để dọn tài nguyên:** một số tín hiệu và tình huống như `SIGKILL` hoặc tắt máy đột ngột không cho shell chạy cleanup. Với tệp tạm và FD, hãy thiết kế cả trường hợp không chạy được trap.

### 10.2. `trap EXIT` và việc duy trì mã thoát

Một cleanup handler chạy sau lỗi không được **vô tình ghi đè** trạng thái thất bại mà caller phải thấy. Với những script có cleanup phức tạp, hãy **lưu status trước**, dọn tài nguyên, sau đó quyết định trả status nào theo chính sách. Nếu cleanup tự thất bại, còn phải xác định có cần báo thành lỗi mới hay giữ lỗi gốc.

Ví dụ khung Bash (chỉ mang tính kiến trúc):

```bash
cleanup() {
  local original_status=$?

  if [[ -n ${temp_file:-} && -f $temp_file ]]; then
    rm -f -- "$temp_file" || {
      printf 'Cleanup failed: %s\n' "$temp_file" >&2
    }
  fi

  return "$original_status"
}

trap cleanup EXIT
```

`temp_file` phải được tạo/xác nhận bằng cách tin cậy trước khi dùng; **không đưa đường dẫn tùy ý của người dùng vào `rm -f`**. Trong Bash, giá trị `return` của trap handler ở ví dụ được giữ để hỗ trợ chẩn đoán, nhưng **đừng coi đây là cách tổng quát để thay đổi hay bảo đảm exit status của mọi script**. Khi yêu cầu chính sách kết thúc rõ ràng, code gọi `exit "$status"` ở đường xử lý chính thích hợp hơn.

## 11. Khi nào phải kiểm tra tường minh thay vì phó mặc cho `set -e`?

Đặt logic kiểm tra ở **mọi điểm quyết định**:

| Tình huống | Vì sao `set -e` không đủ? | Mẫu xử lý |
| --- | --- | --- |
| `grep`/`test` không có kết quả | Nonzero có thể là nhánh bình thường. | `if ...; then ... else ... fi`, phân biệt status. |
| Lệnh trả nhiều mã lỗi có ý nghĩa | Cần retry/hủy theo từng mã. | Lưu `$?`, dùng `case`. |
| Pipeline nhiều công đoạn | Mặc định chỉ thấy status lệnh cuối. | `pipefail`, `PIPESTATUS` ngay sau pipeline. |
| Hàm được gọi trong `if`/`&&` | Lỗi trong thân hàm có thể không làm dừng. | Kiểm tra từng bước cần thiết và `return` tường minh. |
| `$(...)` thu stdout | `-e` có thể không kế thừa; `local` che lỗi. | Tách khai báo, `if value=$(command); then ...`. |
| Process substitution `<(...)` | Lỗi producer không phản ánh trực tiếp ở vòng đọc. | Thiết kế thu status riêng. |
| Công việc nền | Lệnh tạo job không phản ánh kết quả cuối. | `wait "$pid"` và kiểm tra status. |
| Đường dẫn/file trước khi ghi | Exit code không chứng minh đúng mục tiêu, quyền và nội dung. | Kiểm tra input, phạm vi, loại file, API phù hợp. |
| Ghi log bằng `tee` | Log thành công nhưng producer có thể lỗi. | Kiểm tra producer và `tee`. |
| Retry/transient failure | Không nên thoát ngay nếu hợp đồng cho phép thử lại. | Cấu trúc vòng lặp và giới hạn số lần. |
| Lệnh xóa/di chuyển/thay thế dữ liệu | Cần bảo toàn dữ liệu và cleanup. | Có staging, kiểm tra kết quả, quyết định rollback. |
| Chương trình native trong PowerShell | `set -e` là cú pháp Bash, không điều khiển PowerShell. | `$LASTEXITCODE`, lỗi cmdlet/exception. |

### 11.1. Kiểm tra lỗi bằng `if command; then ... else ...`

Đây là mẫu cơ bản, ít phụ thuộc vào `errexit`:

```bash
if some_program --input "$file"; then
  printf 'Success\n'
else
  status=$?
  printf 'Program failed: %s\n' "$status" >&2
  exit "$status"
fi
```

`some_program` chỉ là placeholder, và `--input` chỉ hợp lệ nếu CLI của chương trình thực hỗ trợ. Đường dẫn được quote để giữ thành **một đối số**. Với tên bắt đầu bằng dấu `-`, cần quy tắc **ngăn option injection** phù hợp giao diện chương trình, không chỉ quoting.

### 11.2. Retry với giới hạn rõ ràng

Giả sử một chương trình có thể thất bại tạm thời, chỉ thử tối đa ba lần:

```bash
attempt=1
max_attempts=3

while (( attempt <= max_attempts )); do
  if some_program --check; then
    printf 'Success at attempt %s\n' "$attempt"
    break
  else
    status=$?
    printf 'Attempt %s failed: %s\n' "$attempt" "$status" >&2
  fi

  if (( attempt == max_attempts )); then
    printf 'Giving up after %s attempts\n' "$attempt" >&2
    exit "$status"
  fi

  attempt=$((attempt + 1))
done
```

Đoạn trên minh họa **cách tổ chức kiểm tra**, chưa phân loại lỗi nào được retry. Trong hệ thống thật, không nên retry vô điều kiện các lỗi vĩnh viễn (ví dụ tham số sai, không đủ quyền hoặc lệnh đã có tác động không idempotent). Cần chọn mã retryable, giới hạn thời gian, backoff và chính sách idempotency theo API.

### 11.3. Không để lệnh log ghi đè trạng thái cần báo cáo

Sai:

```bash
some_program
printf 'Finished\n'
status=$?
```

`status` ở đây là status của `printf`, không phải `some_program`. Đúng:

```bash
if some_program; then
  status=0
else
  status=$?
fi

printf 'Program status: %s\n' "$status"
exit "$status"
```

Khi đang dùng `set -e`, không đặt một lệnh có thể thất bại ở vị trí độc lập rồi hy vọng chắc chắn chạy được dòng lưu `$?` sau đó; dùng `if`/`else` ngay tại lời gọi.

## 12. Kịch bản thực tế: kiểm tra và phân loại trước khi triển khai

Một script cần xem một tệp cấu hình có tồn tại và có chứa chuỗi literal `READY` hay không, rồi mới gọi bước triển khai. Quyết định nghiệp vụ:

- Thiếu hoặc không đọc được file: **dừng**, không triển khai.
- File đọc được nhưng không có `READY`: **không triển khai**, trả mã riêng.
- `grep` gặp lỗi I/O: **dừng**, báo mã phù hợp.
- Có `READY`: cho phép tiếp tục.
- Lệnh triển khai thất bại: **trả lại mã của lệnh đích**.

Ví dụ Bash minh họa cách kiểm tra; **`deploy_tool` là tên giữ chỗ**, không được chạy nếu chưa thay bằng executable thực đã biết:

```bash
#!/usr/bin/env bash
set -u
set -o pipefail

if (( $# != 1 )); then
  printf 'Usage: %s <config-file>\n' "$0" >&2
  exit 2
fi

config_file=$1

if [[ ! -f $config_file || ! -r $config_file ]]; then
  printf 'Config missing or unreadable: %s\n' "$config_file" >&2
  exit 2
fi

if grep -Fq -- 'READY' "$config_file"; then
  printf 'Config is ready\n'
else
  status=$?
  case $status in
    1)
      printf 'Config not ready\n' >&2
      exit 3
      ;;
    *)
      printf 'Cannot inspect config (grep=%s)\n' "$status" >&2
      exit "$status"
      ;;
  esac
fi

if deploy_tool --config "$config_file"; then
  printf 'Deployment succeeded\n'
else
  status=$?
  printf 'Deployment failed: %s\n' "$status" >&2
  exit "$status"
fi
```

Ví dụ **không bật `set -e`** để cho thấy kiểm tra tường minh có thể tự tạo hợp đồng lỗi rõ ràng. Cũng có thể bật `-e` ở những script phù hợp, nhưng **không được xóa các nhánh kiểm tra** rồi cho rằng hành vi còn tương đương.

Chương trình triển khai thật cần xác định rõ đường dẫn executable, quyền hạn, thao tác không lặp lại được và điều kiện an toàn. Kiểm tra file trước khi dùng không chống hoàn toàn **time-of-check to time-of-use (TOCTOU)**: nội dung file có thể bị thay sau khi kiểm tra. Với triển khai quan trọng, nên dùng cơ chế snapshot/version/hash, giao dịch hoặc API phù hợp để bảo đảm đầu vào được dùng đúng bản đã xác thực.

## 13. So sánh Bash, POSIX `sh`, PowerShell và CMD

`set -e` là tùy chọn của nhiều shell kiểu Bourne nhưng chi tiết và trường hợp góc có thể **khác giữa các shell và phiên bản**. Không chuyển một lời giải Bash có `[[ ... ]]`, mảng, `PIPESTATUS` hay `pipefail` sang POSIX `sh` một cách máy móc.

| Môi trường | Cách thể hiện lỗi | Cách kiểm tra |
| --- | --- | --- |
| Bash | Mã `$?`, `errexit`, pipeline, `PIPESTATUS`. | `if command; then ... else status=$?; fi`; `set -o pipefail` khi phù hợp. |
| POSIX `sh` | Exit status và `set -e` với các quy tắc được tiêu chuẩn hóa, vẫn có điểm khác giữa triển khai. | `if`, `case`, `wait`, kiểm tra `$?`; không giả định có `PIPESTATUS` hay `pipefail`. |
| PowerShell | Cmdlet có terminating/non-terminating error; chương trình native có mã thoát. | `try/catch` với `-ErrorAction Stop` khi phù hợp; `$LASTEXITCODE` cho native. |
| Windows CMD | `ERRORLEVEL` và mã thoát tiến trình. | `if errorlevel N`, `%ERRORLEVEL%`, `&&`, `||` với ngữ nghĩa CMD. |

### 13.1. PowerShell: lỗi cmdlet khác lỗi chương trình native

Trong PowerShell, ví dụ xử lý lỗi cmdlet:

```powershell
try {
    $item = Get-Item -LiteralPath '.\missing-file.txt' -ErrorAction Stop
    "Found: $($item.FullName)"
}
catch {
    Write-Error "Cannot read item: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` biến lỗi không kết thúc tương ứng của cmdlet thành terminating error để `catch` có thể bắt. **`$ErrorActionPreference = 'Stop'`** có thể ảnh hưởng những lỗi PowerShell, nhưng không nên mặc định nó xử lý mọi mã thoát nonzero của ứng dụng native giống hệt exception, nhất là giữa Windows PowerShell 5.1 và các phiên bản PowerShell 7.x.

Ví dụ thu mã của ứng dụng native **trên Windows**:

```powershell
& cmd.exe /d /c 'exit /b 7'
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    Write-Error "Native program failed: $nativeCode"
}
```

Với ứng dụng native:

- Lưu **`$LASTEXITCODE` ngay sau lời gọi** nếu cần đúng mã số.
- `$?` là trạng thái thành công của một lệnh/pipeline PowerShell, thường là boolean, **không phải mã thoát số nguyên**.
- Nếu yêu cầu caller nhận chính xác mã số, chủ động `exit $nativeCode` theo hợp đồng script.
- Một số phiên bản PowerShell mới có cơ chế liên quan `$PSNativeCommandUseErrorActionPreference`; cần kiểm tra phiên bản và cấu hình trước khi dựa vào nó.

### 13.2. CMD: `if errorlevel` là so sánh theo ngưỡng

Trong Command Prompt:

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 1 (
    echo Child failed 1>&2
    exit /b 1
)

echo Child succeeded
```

`if errorlevel 1` có nghĩa trạng thái hiện tại **lớn hơn hoặc bằng 1**, không phải “bằng chính xác 1”. Vì vậy trong ví dụ lệnh con trả `7`, nhánh lỗi chạy.

Khi cần giữ mã gốc trong batch:

```bat
@echo off
cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
    echo Exit status: %RC% 1>&2
    exit /b %RC%
)
```

Bởi CMD có quy tắc **mở rộng `%VAR%` sớm trong khối ngoặc**, nên cần lưu status đúng vị trí và tránh các câu lệnh chen ngang làm đổi `ERRORLEVEL`. Nếu cần giá trị biến được cập nhật bên trong khối, delayed expansion có quy tắc riêng và tác động đến dữ liệu chứa dấu `!`.

`set -e` của Bash **không thể dùng trực tiếp** trong CMD hoặc PowerShell. Cùng chữ “exit code” nhưng cú pháp quyết định khi nào kiểm tra và ngắt việc thực thi là khác nhau.

## 14. Bảo mật, tính nhất quán và quan sát lỗi

Một script “thoát nhanh” chưa chắc là một script an toàn:

1. **Xác thực đầu vào trước khi gọi chương trình ngoài.** Kiểm tra số lượng đối số, kiểu dữ liệu, ranh giới đường dẫn và quyền. `set -e` không kiểm tra những điều này.
2. **Quote biến đường dẫn/đối số đúng Bash.** Dùng `"$file"`, `"$@"` hoặc mảng Bash; tránh word splitting và glob ngoài chủ đích.
3. **Không dựng chuỗi lệnh rồi `eval`/`sh -c` từ đầu vào không tin cậy.** Một exit status đúng không ngăn được command injection đã xảy ra.
4. **Không tin vào log riêng lẻ.** `tee` có thể trả thành công dù producer lỗi; stderr có thể chứa cảnh báo không làm status đổi.
5. **Đối với dữ liệu đã bị ghi một phần, cần chiến lược hoàn tác.** `set -e` không tự rollback file, bản ghi database hay deployment.
6. **Dùng tệp tạm đáng tin và cleanup có kiểm soát.** Không xóa đường dẫn ngẫu nhiên của người dùng trong trap; xem xét symlink/race.
7. **Không in secret để chẩn đoán.** Log status và tên bước thay vì dump toàn bộ biến môi trường hoặc token.
8. **Khi chạy CI, xác định shell được runner sử dụng.** `bash -e`, `bash -eo pipefail`, `sh -e`, `pwsh` và `cmd` có hành vi khác nhau.
9. **Không coi “thiếu dữ liệu” là thành công chỉ vì mã `0`.** Ví dụ chương trình có thể ghi file rỗng và vẫn trả `0`; kiểm tra hợp đồng đầu ra riêng.
10. **Phân loại lỗi phải dựa trên giao diện công cụ.** Một mã `1` của `grep` là “không khớp” trong tình huống phổ biến, nhưng mã `1` của một ứng dụng khác có thể là lỗi nghiêm trọng.

## 15. Quy trình chẩn đoán khi `set -e` “không hoạt động”

Khi một Bash script tiếp tục chạy sau lỗi hoặc thoát bất ngờ:

1. **Xác định đúng shell và phiên bản.** Script có đang chạy bằng Bash hay thực ra qua `/bin/sh`, PowerShell hoặc một CI runner khác?
2. **Xác định `-e` có bật tại thời điểm đó không.** Kiểm tra code chạy trước đó có `set +e` hoặc gọi shell con không.
3. **Vẽ cấu trúc cú pháp của lệnh thất bại.** Nó nằm trong `if`, `while`, `until`, trước `&&`/`||`, sau `!`, hay thành phần không cuối của pipeline?
4. **Nếu trong hàm, xem cách gọi hàm.** Lời gọi có nằm trong điều kiện `if` hoặc danh sách `&&`/`||` không?
5. **Nếu trong `$(...)`, xem trạng thái lệnh cuối và cách gán.** Có `local/export` che status, hay Bash không kế thừa `errexit`?
6. **Nếu trong pipe, kiểm tra `pipefail` và từng thành phần.** Lưu `PIPESTATUS` ngay sau pipeline nếu cần chi tiết.
7. **Nếu trong background/process substitution, tìm chỗ thu trạng thái producer.** Có `wait "$pid"` không?
8. **Phân biệt lỗi dự kiến với lỗi nghiêm trọng.** `grep` không tìm thấy, `read` tới EOF hoặc `test` sai có thể là nhánh bình thường.
9. **Lưu mã trước khi in/chạy lệnh khác.** Một `echo`, `printf` hay phép gán mới có thể thay `$?`/`PIPESTATUS`.
10. **Thu nhỏ ví dụ trong Bash con.** Dùng `false`, `true`, `bash -c 'exit 7'` thay cho thao tác sửa/xóa dữ liệu.
11. **Kiểm tra cả kết quả đầu ra và tình trạng tài nguyên.** Status `0` không tự chứng minh file log đầy đủ, tệp đích đúng hoặc cleanup đã hoàn tất.

## 16. Bài thực hành

### Bài A — `set -e` trong lệnh đơn và `if`

So sánh hai Bash con:

```bash
bash -c 'set -e; false; printf "A: after\n"'
bash -c 'set -e; if false; then :; fi; printf "B: after\n"'
```

Hãy dự đoán Bash con nào in dòng `after`, vì sao, và trạng thái kết thúc của từng Bash con. Không suy ra trạng thái từ việc shell cha vẫn chạy được câu lệnh sau.

### Bài B — `&&`, `||` và `!`

```bash
bash -c 'set -e; false && printf "skip\n"; printf "continue\n"'
bash -c 'set -e; false || printf "fallback\n"; printf "continue\n"'
```

Giải thích vì sao `false` không dừng ngay ở hai ví dụ. Sau đó viết một mẫu `if/else` giúp lấy nguyên trạng thái thất bại mà **không** dùng `if ! command; then status=$?`.

### Bài C — Pipeline, `pipefail` và `PIPESTATUS`

```bash
bash -c 'set -e; false | cat; printf "without pipefail\n"'
bash -c 'set -e; set -o pipefail; false | cat; printf "with pipefail\n"'
```

Dự đoán dòng nào xuất hiện. Viết thêm một ví dụ dưới `set +e` dùng `statuses=( "${PIPESTATUS[@]}" )` ngay sau pipeline để lấy mã của cả `false` và `cat`.

### Bài D — Hàm bị thay đổi hành vi khi đặt trong `if`

```bash
bash -c '
  set -e
  run() {
    printf "first\n"
    false
    printf "last\n"
  }
  if run; then printf "success branch\n"; fi
'
```

Dự đoán đầu ra. Giải thích vì sao cùng hàm có thể dừng giữa chừng khi gọi độc lập nhưng lại chạy hết khi dùng làm điều kiện. Sửa `run` bằng **kiểm tra và `return` tường minh** tại `false`.

### Bài E — Command substitution và `local`

So sánh:

```bash
bash -c 'set -e; value=$(false; printf "ok"); printf "[%s]\n" "$value"'
```

với một hàm khai báo biến:

```bash
f() {
  local value=$(false)
  printf 'Value: [%s]\n' "$value"
}
```

Tại sao hai cấu trúc có thể che lỗi? Viết lại hàm với `local value` riêng và `if value=$(some_command); then ... else status=$?; ... fi`. Nếu Bash hỗ trợ `inherit_errexit`, cho biết tùy chọn đó xử lý vấn đề nào và vấn đề nào **vẫn cần kiểm tra thủ công**.

### Bài F — `grep` có ba trạng thái có ý nghĩa

Một script kiểm tra `grep -Fq -- 'READY' "$file"`. Hãy mô tả hành động khi:

- Status `0`: có chuỗi cần tìm.
- Status `1`: không có chuỗi cần tìm.
- Status khác `0` và `1`: lỗi/điều kiện khác theo chương trình.

Viết `if/else` + `case` phân loại trước khi gọi bước có tác động. Tại sao dùng `set -e` để mọi status `1` tự thoát sẽ làm mất ngữ nghĩa “chưa sẵn sàng”?

### Bài G — Tiến trình nền

```bash
bash -c 'exit 7' &
pid=$!
```

Bổ sung `if wait "$pid"; then ... else status=$?; ... fi`. Vì sao việc tạo tiến trình nền thành công và việc job hoàn thành thành công là hai trạng thái khác nhau? Nếu có nhiều PID, cần chính sách thu và tổng hợp lỗi ra sao?

### Bài H — PowerShell và CMD

Trong PowerShell, phân biệt `-ErrorAction Stop` của cmdlet với `$LASTEXITCODE` của native program. Trong CMD, giải thích vì sao `if errorlevel 1` có thể đúng khi mã thoát là `7` và tại sao phải chú ý mở rộng `%ERRORLEVEL%` trong nhóm ngoặc.

### Bài I — Thiết kế CI có log nhưng không mất lỗi

Một CI script Bash có lệnh:

```bash
build-tool 2>&1 | tee build.log
printf 'Build finished\n'
```

Hãy nêu ít nhất **ba lỗi tiềm ẩn**: status producer có thể bị `tee` che, `tee` có thể không ghi được log, và thông báo `Build finished` có thể tạo ấn tượng thành công. Đề xuất hai cách: dùng `set -o pipefail` để bắt status tổng hợp, hoặc lưu `PIPESTATUS` để tách trạng thái producer/`tee`. Lưu ý `build-tool` chỉ là placeholder và `build.log` sẽ bị ghi mới nếu chạy thử thật.

**Kết quả cần đạt:** người học hiểu `set -e` **không phải cơ chế xử lý mọi lỗi**, nhận diện chính xác các ngữ cảnh miễn trừ, không che mã bằng hàm/command substitution/pipeline, và chủ động thiết kế nhánh kiểm tra `if`/`case`/`wait`/`PIPESTATUS` cho các thao tác quan trọng. Nhờ đó script Bash, PowerShell và CMD có thể phản ánh lỗi đúng, không phá dữ liệu ngoài ý muốn và dễ chẩn đoán trong tự động hóa.
