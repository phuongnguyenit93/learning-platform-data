# Tách trách nhiệm bằng hàm

Khi một shell script mới chỉ có vài dòng, chúng ta dễ viết tất cả thao tác thành một chuỗi lệnh: đọc đối số, kiểm tra file, xử lý dữ liệu, ghi log và báo lỗi. Khi script lớn dần, cách này khiến việc sửa một bước có thể ảnh hưởng nhiều bước khác. Lỗi khó tìm vì không rõ **đoạn nào chịu trách nhiệm kiểm tra**, **đoạn nào tạo dữ liệu**, và **đoạn nào được phép thay đổi hệ thống**.

**Hàm (function)** là công cụ để phân chia script thành những đơn vị có mục đích, đầu vào, đầu ra và cách báo lỗi rõ ràng. Thay vì tạo nhiều hàm chỉ để giảm số dòng trong `main`, ta nên tách những **trách nhiệm độc lập**: phân tích tham số, xác thực đầu vào, thực hiện phép xử lý, định dạng kết quả, điều phối quy trình và dọn tài nguyên.

Bài thuộc chương **Hàm và thư viện** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trọng tâm là tổ chức hàm Bash để tự động hóa thao tác shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát **an toàn, dễ kiểm tra**; đồng thời phân biệt với hàm trong POSIX `sh`, PowerShell và batch CMD.

## 1. Vì sao nên tách trách nhiệm?

Giả sử một job cần kiểm tra file log rồi báo có xuất hiện chuỗi `ERROR:` hay không. Một script viết liền có thể chứa:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s <log-file>\n' "$0" >&2
  exit 2
fi

file=$1
if [[ ! -f $file || ! -r $file ]]; then
  printf 'Cannot read: %s\n' "$file" >&2
  exit 2
fi

if grep -Fq -- 'ERROR:' "$file"; then
  printf 'Errors found\n'
else
  rc=$?
  if (( rc == 1 )); then
    printf 'No errors found\n'
  else
    printf 'grep failed: %s\n' "$rc" >&2
    exit "$rc"
  fi
fi
```

Ví dụ không sai chỉ vì nó viết liền, nhưng khi bổ sung nhiều tùy chọn, nhiều nguồn dữ liệu và nhiều chế độ báo cáo, một khối như vậy trở nên khó đọc và khó thử nghiệm từng phần.

Có thể chia thành các **trách nhiệm có ranh giới**:

| Trách nhiệm | Hàm gợi ý | Đầu vào | Đầu ra / kết quả |
| --- | --- | --- | --- |
| Hướng dẫn sử dụng | `print_usage` | Tên script | Thông báo ra stderr. |
| Xác thực file | `validate_log_file` | Một pathname | Status `0` hoặc lỗi `2`, chẩn đoán ra stderr. |
| Phân loại nội dung | `classify_log` | Pathname đã được kiểm tra | Một nhãn qua stdout; lỗi đọc được báo bằng status. |
| Điều phối | `main` | `"$@"` | Gọi các hàm theo thứ tự, quyết định in báo cáo và trả mã cuối. |

```mermaid
flowchart TD
    A["main: nhận argv"] --> B["validate_log_file: kiểm tra đầu vào"]
    B -->|Sai| E["stderr + mã lỗi"]
    B -->|Đúng| C["classify_log: xử lý dữ liệu"]
    C -->|Lỗi| E
    C -->|Thành công| D["main: trình bày báo cáo"]
    D --> F["Mã thoát 0"]
```

Lợi ích không chỉ là tái sử dụng. Khi lỗi ở bước xác thực, bạn biết **chưa chạy xử lý nội dung**. Khi việc phân loại thay đổi, không cần thay đổi code kiểm tra số lượng đối số. Khi đổi định dạng hiển thị, phần xử lý dữ liệu có thể giữ nguyên.

### 1.1. Một hàm nên đảm nhiệm một việc có thể diễn đạt ngắn

Một hàm có trách nhiệm rõ ràng thường trả lời được các câu hỏi:

1. **Hàm này làm gì?** Ví dụ “xác minh một tên file trỏ tới regular file đọc được”.
2. **Hàm nhận dữ liệu từ đâu?** Positional arguments, biến môi trường được chỉ định hay stdin?
3. **Hàm tạo kết quả ở đâu?** Stdout, stderr, mã thoát, giá trị biến caller hay tệp?
4. **Hàm có side effect không?** Chẳng hạn `cd`, `export`, ghi file, tạo tiến trình hoặc cập nhật PATH.
5. **Lỗi được báo bằng cách nào?** Mã khác `0`, nhãn giá trị hay exception tùy shell?
6. **Có thể thử riêng không?** Có thể đưa đầu vào nhỏ và quan sát kết quả mà không cần chạy toàn workflow?

**Không cần ép mọi hàm chỉ có một lệnh.** Một hàm kiểm tra đường dẫn có thể dùng nhiều lệnh để hoàn thành cùng một mục tiêu. Vấn đề cần tránh là gộp các việc **không có cùng lý do thay đổi**.

## 2. Định nghĩa và gọi hàm trong Bash

Cú pháp quen thuộc và tương thích với cú pháp định nghĩa hàm của POSIX shell:

```bash
greet() {
  printf 'Xin chao, %s\n' "$1"
}

greet 'Lan'
greet 'Nguyen Van A'
```

Hàm có tên `greet`. Khi gọi `greet 'Lan'`, shell thực thi phần thân và cung cấp `'Lan'` dưới dạng `$1` của **lời gọi hàm đó**. Việc gọi hàm **không cần dấu ngoặc** như lời gọi của nhiều ngôn ngữ lập trình.

Bash cũng hỗ trợ dạng:

```bash
function greet {
  printf 'Hello, %s\n' "$1"
}
```

Nhưng từ khóa `function` **không phải cú pháp portable POSIX `sh`**. Nếu mục tiêu dùng cả Bash và POSIX `sh`, ưu tiên `name() { ...; }` và tránh tính năng chỉ có trong Bash ở phần thân.

### 2.1. Định nghĩa hàm không tự gọi hàm

```bash
show_help() {
  printf 'Usage: program <input>\n'
}
```

Chỉ định nghĩa `show_help` **chưa in gì**. Hàm chỉ chạy khi code gọi:

```bash
show_help
```

Điều này giúp tách file **thư viện** (chủ yếu định nghĩa hàm) khỏi file **entry point** (chủ động điều phối công việc).

### 2.2. Hàm là một tên lệnh trong shell

Trong Bash, hàm tham gia cơ chế phân giải tên lệnh. Một hàm có tên trùng với executable như `date`, `test` hoặc `grep` có thể làm lời gọi trần trỏ tới hàm thay vì chương trình ngoài, theo quy tắc tra cứu lệnh của shell.

```bash
type -a greet
declare -f greet
```

- `type -a` giúp xem định nghĩa hoặc các cách phân giải tên lệnh.
- `declare -f` của Bash có thể hiển thị phần định nghĩa hàm.
- `unset -f greet` bỏ định nghĩa hàm trong shell hiện tại khi không cần nữa.

Khi viết thư viện, tránh tên hàm quá ngắn hoặc trùng những lệnh phổ biến. Nếu cần gọi executable đáng tin, xác định rõ đường dẫn/chương trình đích và không dựa vào một `PATH` chưa kiểm soát.

## 3. Hợp đồng hàm: đầu vào, đầu ra và side effect

Một hàm shell không có kiểu tham số bắt buộc như một function trong ngôn ngữ lập trình tĩnh. **Hợp đồng** của hàm vì vậy càng cần được viết rõ.

Ví dụ:

```bash
# normalize_mode MODE
# stdout: MODE hop le
# stderr: thong bao khi MODE khong hop le
# return: 0 thanh cong, 2 sai input
normalize_mode() {
  if (( $# != 1 )); then
    printf 'Expected exactly one MODE\n' >&2
    return 2
  fi

  case $1 in
    dev|test|prod)
      printf '%s\n' "$1"
      ;;
    *)
      printf 'Invalid MODE: %s\n' "$1" >&2
      return 2
      ;;
  esac
}
```

Hàm trên **không tự sửa biến môi trường, không đổi CWD, không ghi tệp**. Nó chỉ nhận một chuỗi, kiểm tra allowlist và in kết quả. Vì vậy nó dễ gọi lại và dễ kiểm tra.

```bash
if mode=$(normalize_mode 'test'); then
  printf 'Mode: %s\n' "$mode"
else
  rc=$?
  printf 'Normalize failed: %s\n' "$rc" >&2
fi
```

`mode=$(...)` thu **stdout** làm dữ liệu. `if` kiểm tra trạng thái thật của phép gán. Điều kiện `if` không khiến shell tự dừng vì nonzero, nên nhánh `else` phải quyết định hành động.

### 3.1. Thiết kế “đầu vào rõ, đầu ra rõ”

| Kênh hàm | Tốt khi | Dễ sai khi |
| --- | --- | --- |
| `"$@"`, `$1`, `$2` | Dữ liệu truyền ngay tại lời gọi; dễ đọc hợp đồng. | Hàm âm thầm phụ thuộc `$3` không được truyền, hoặc không kiểm tra `$#`. |
| Stdin | Xử lý luồng dài, không cần giữ toàn bộ dữ liệu trong RAM. | Hàm không nói rõ nó sẽ đọc đến EOF, khiến caller bất ngờ mất stdin. |
| Stdout | Phát **dữ liệu** để pipeline/command substitution tiêu thụ. | Trộn lời debug hoặc thông báo tiến độ vào dữ liệu. |
| Stderr | Chẩn đoán và thông báo lỗi. | Dùng stderr như dấu hiệu duy nhất của lỗi mà không trả status. |
| `return` | Báo thành công/thất bại theo exit status. | Cố trả một chuỗi hay số lớn bằng `return`. |
| File/biến môi trường | Tác động có chủ đích, đường dẫn/quyền được kiểm soát. | Viết file hoặc `export` âm thầm ngay khi thư viện được source. |

Một hàm có thể kết hợp nhiều kênh, nhưng phải **phân biệt dữ liệu với chẩn đoán**. Ví dụ `get_value` nên in đúng giá trị qua stdout, còn thông báo “đang xử lý...” nên gửi stderr hoặc logger riêng.

## 4. Nhận và chuyển tiếp đối số đúng cách

Trong một hàm Bash:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `$1`, `$2`, `${10}` | Đối số thứ nhất, thứ hai, thứ mười. |
| `$#` | Số đối số của **lời gọi hàm hiện tại**. |
| `"$@"` | Chuyển tiếp từng đối số với **ranh giới nguyên vẹn**. |
| `"$*"` | Gộp toàn bộ đối số thành **một chuỗi** theo `IFS`. |
| `shift` | Dịch positional parameters của hàm sang trái. |
| `local name=value` | Tạo biến cục bộ trong Bash, nhưng cần lưu ý khi value đến từ lệnh có thể lỗi. |

Ví dụ nhận đúng hai đối số:

```bash
describe_pair() {
  if (( $# != 2 )); then
    printf 'Expected exactly 2 arguments\n' >&2
    return 2
  fi

  printf 'First=[%s]\nSecond=[%s]\n' "$1" "$2"
}

describe_pair 'hello world' ''
```

Đối số thứ hai là **chuỗi rỗng**, nhưng vẫn được đếm trong `$#`. Kiểm tra số lượng và kiểm tra nội dung rỗng là hai việc khác nhau.

### 4.1. Dùng `"$@"` thay vì `$*` khi gọi chương trình khác

```bash
forward_args() {
  printf 'Count=%s\n' "$#" >&2
  some_program "$@"
}
```

`some_program` là chỗ giữ chỗ cho một chương trình đã biết. Nếu caller gọi:

```bash
forward_args 'file name.txt' '' '-x'
```

`"$@"` chuyển đúng **ba đối số**: một tên chứa dấu cách, một chuỗi rỗng và chuỗi `-x`. Nhưng **`-x` có thể bị chương trình đích hiểu là option**; quoting bảo toàn ranh giới, không thay thế quy tắc `--`/option parsing của chương trình ngoài.

Không dùng:

```bash
# SAI: co the tach tu va mo rong pathname them lan nua
some_program $*
```

Không ghép đối số tùy ý thành chuỗi lệnh rồi dùng `eval` hoặc `bash -c`: dữ liệu chứa dấu nháy, `;`, `$(...)` hoặc dấu chuyển hướng có thể bị **parser shell diễn giải lần nữa**.

### 4.2. `shift` thích hợp khi viết parser đơn giản

```bash
show_items() {
  if (( $# < 1 )); then
    printf 'Expected label and optional items\n' >&2
    return 2
  fi

  local label=$1
  shift

  local item
  for item in "$@"; do
    printf '%s: [%s]\n' "$label" "$item"
  done
}

show_items 'Item' 'first file' 'second file'
```

`shift` ở **bên trong hàm** thao tác positional parameters của hàm, không tự thay danh sách đối số ban đầu của script caller. Nhưng hãy kiểm tra đủ đối số trước khi `shift`, và tránh parser thủ công phức tạp khi `getopts` hoặc API tham số của môi trường phù hợp hơn.

## 5. Biến `local`, scope và trách nhiệm quản lý trạng thái

Trong Bash, các biến gán trong hàm **không tự động local**. Nếu không có `local` và tên trùng với biến của caller, hàm có thể sửa trạng thái của caller mà không chủ ý.

```bash
count=100

reset_count() {
  count=0
}

reset_count
printf 'Count=%s\n' "$count"
```

Kết quả là `0`, vì `reset_count` thay biến có tên `count` ở scope nhìn thấy của nó.

Dùng `local` cho trạng thái chỉ cần ở bên trong hàm:

```bash
count=100

calculate() {
  local count=0
  count=$((count + 1))
  printf 'Inside=%s\n' "$count"
}

calculate
printf 'Outside=%s\n' "$count"
```

Giá trị bên ngoài vẫn là `100`. Đây là lý do quy ước đặt biến làm việc thành `local` giúp hàm ít side effect hơn.

### 5.1. Khai báo local trước khi chạy lệnh có thể lỗi

Cách viết tiện nhưng **có thể che exit status**:

```bash
read_value() {
  local result=$(some_program)
  printf '%s\n' "$result"
}
```

`local` là builtin có **mã thoát riêng**. Nếu `some_program` thất bại nhưng `local` khai báo thành công, trạng thái quan trọng có thể bị che; một `printf` thành công phía sau còn che thêm lỗi.

Mẫu rõ ràng hơn:

```bash
read_value() {
  local result
  local rc

  if result=$(some_program); then
    printf '%s\n' "$result"
  else
    rc=$?
    printf 'some_program failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
```

`some_program` chỉ là tên minh họa. **Khai báo biến** và **thực thi bước có thể thất bại** nên tách riêng để kiểm tra status.

### 5.2. Bash sử dụng dynamic scoping cho biến local

Một chi tiết dễ bất ngờ: trong Bash, hàm gọi bên trong có thể nhìn thấy `local` của hàm gọi bên ngoài nếu không bị che bởi một biến cùng tên.

```bash
inner() {
  printf 'Inner sees [%s]\n' "$message"
}

outer() {
  local message='from outer'
  inner
}

outer
```

Hàm `inner` có thể in `from outer`. Đây là **dynamic scoping** của Bash, không phải các hàm được cô lập hoàn toàn giống module trong một số ngôn ngữ khác.

Vì thế, dù dùng `local`, **không nên thiết kế `inner` ngầm dựa vào biến local của caller**. Hợp đồng tốt hơn là truyền đối số:

```bash
inner() {
  local message=$1
  printf 'Inner sees [%s]\n' "$message"
}

outer() {
  local message='from outer'
  inner "$message"
}
```

Khi `inner` chỉ phụ thuộc `$1`, có thể gọi thử trực tiếp và giảm việc thay tên biến ở caller làm hỏng hành vi.

### 5.3. Không xem `local` là tính năng portable của mọi `sh`

`local` là builtin Bash và có mặt trong nhiều shell khác, nhưng **không được POSIX `sh` chuẩn hóa**. Một script chỉ chạy trên Bash có thể dùng `local` và mảng Bash. Với yêu cầu POSIX `sh`, phải xét giải pháp khác, ví dụ **truyền đối số**, **giảm biến toàn cục**, hoặc dùng subshell `( ... )` để cô lập phép gán.

## 6. Hàm trả gì? Phân biệt `return`, stdout và `exit`

Một hàm Bash có **ít nhất hai kiểu kết quả** khác nhau:

1. **Exit status**: mã số cho shell quyết định thành công hay thất bại.
2. **Dữ liệu stdout**: chuỗi/byte để caller xử lý.

```bash
add_two() {
  if (( $# != 2 )); then
    printf 'Need two integers\n' >&2
    return 2
  fi

  if [[ ! $1 =~ ^[0-9]+$ || ! $2 =~ ^[0-9]+$ ]]; then
    printf 'Inputs must be decimal digits\n' >&2
    return 2
  fi

  printf '%s\n' "$((10#$1 + 10#$2))"
  return 0
}
```

Hàm minh họa phân tách status và stdout. Với đầu vào số nguyên cực dài, phép toán Bash có thể vượt giới hạn số nguyên hoặc gây hành vi không mong muốn; vì thế **một validator thực tế cần thêm giới hạn độ dài/khoảng giá trị**. Đây chưa phải hàm cộng số tổng quát an toàn cho mọi đầu vào.

### 6.1. `return` không phải “trả về chuỗi”

Trong Bash:

```bash
get_mode() {
  printf '%s\n' 'dev'
  return 0
}
```

Đúng khi muốn stdout là `dev`, status là `0`. Còn:

```bash
return 'dev'
```

là sai ý định: `return` của shell nhận **mã trạng thái nguyên**, không phải chuỗi kết quả. Mã trạng thái thường được quan sát dưới dạng số trong khoảng **0–255** trên Unix; đừng dùng `return` để truyền số lớn hay dữ liệu tùy ý.

Nếu không viết `return`, status của hàm thường là status của **lệnh cuối được thực thi**. Vì vậy một lệnh `printf` thành công cuối hàm có thể vô tình khiến hàm **báo thành công** dù lệnh quan trọng trước đó đã thất bại.

### 6.2. Dùng `return` bên trong hàm, tránh `exit` tùy tiện

```bash
validate_mode() {
  case $1 in
    dev|test|prod) return 0 ;;
    *) return 2 ;;
  esac
}
```

`return` kết thúc **hàm** và chuyển status cho caller; `exit` kết thúc **shell/process thực thi mã đó**. Nếu một thư viện được source trong terminal mà gọi `exit`, nó có thể đóng luôn phiên shell của người dùng.

Chỉ **entry point/điểm điều phối** nên quyết định khi nào kết thúc toàn script bằng `exit "$rc"`; hàm xử lý bên dưới nên báo lỗi bằng `return` để caller có thể retry, dọn tài nguyên hoặc chọn nhánh phù hợp.

### 6.3. Không dùng stdout cho log khi stdout là dữ liệu

Sai:

```bash
get_mode() {
  printf 'Loading mode...\n'
  printf 'test\n'
}

mode=$(get_mode)
```

Khi đó `mode` chứa **cả hai dòng**, không chỉ `test`. Đúng:

```bash
get_mode() {
  printf 'Loading mode...\n' >&2
  printf '%s\n' 'test'
}
```

Trong pipeline xử lý dữ liệu như JSON, CSV hoặc NUL-delimited records, trộn log vào stdout còn có thể làm **hỏng giao thức**. Quy ước stdout = dữ liệu, stderr = chẩn đoán và return status = kết quả điều khiển rất hữu ích cho hàm có thể ghép nối.

### 6.4. Giới hạn của command substitution

```bash
value=$(get_mode)
```

Trong Bash, `$(...)` được thực hiện trong môi trường subshell phù hợp; thay đổi biến `local`, `cd`, `export` trong hàm được gọi qua substitution **không tự quay về caller**. Ngoài ra, command substitution **loại bỏ newline ở cuối stdout** và biến chuỗi Bash không thể bảo toàn byte NUL.

Vì vậy, không dùng `$(...)` để truyền một luồng binary tùy ý, danh sách pathname chứa NUL hoặc một giá trị mà newline cuối là dữ liệu bắt buộc. Khi cần dữ liệu lớn hay bản ghi tùy ý, cân nhắc pipeline, file descriptor hoặc định dạng/IPC phù hợp.

## 7. Tách trách nhiệm khỏi tác động phụ

Một hàm **thuần về ý tưởng** nhận đầu vào và sinh kết quả mà không sửa trạng thái ngoài. Shell khó đạt tính “pure” hoàn toàn vì ngay cả stdout và các external commands đều liên quan môi trường, nhưng có thể **giảm side effect không cần thiết**.

Ví dụ:

```bash
is_allowed_mode() {
  case $1 in
    dev|test|prod) return 0 ;;
    *) return 1 ;;
  esac
}
```

Hàm này không cần ghi file hoặc đổi `PATH`. Đặt phép kiểm tra **trước** một hàm có tác động:

```bash
if is_allowed_mode "$mode"; then
  run_job "$mode"
else
  printf 'Mode not allowed\n' >&2
  exit 2
fi
```

`run_job` là tên hàm minh họa; chưa được định nghĩa ở ví dụ. Nó sẽ là nơi **thực hiện công việc**, tách khỏi hàm **xác thực**.

### 7.1. Phân biệt tác động lên shell và tác động lên hệ thống

| Thao tác trong hàm Bash | Ảnh hưởng |
| --- | --- |
| `local count=...` | Thường chỉ ảnh hưởng scope hàm và các hàm lồng theo quy tắc Bash. |
| `cd /path` | Đổi **CWD của shell đang chạy hàm** nếu không nằm trong subshell. |
| `export MODE=test` | Đổi biến môi trường trong shell hiện tại và tiến trình con sau đó. |
| `set -e`, `shopt ...`, `trap ...` | Có thể đổi trạng thái shell của caller, đặc biệt khi hàm đến từ file được source. |
| `printf ... > path` | Tạo/truncate tệp đích, là side effect lên filesystem. |
| `rm`, `mv`, `curl`, `git push` | Có thể thay đổi hệ thống hoặc trạng thái bên ngoài. |
| `( cd /path; command )` | Đổi CWD của subshell nhưng không quay lại shell cha; **không cách ly quyền ghi file/mạng**. |

Một hàm được source và gọi trong phiên Bash tương tác không được mặc định “an toàn” chỉ vì nó ngắn và có tên là `get_*`. Cần phân tích **mọi side effect** và quyền tài khoản chạy.

### 7.2. Nếu chỉ cần đổi thư mục tạm, dùng subshell

```bash
inspect_project() (
  local project_dir=$1

  cd -- "$project_dir" || {
    printf 'Cannot enter directory: %s\n' "$project_dir" >&2
    return 2
  }

  printf 'Project directory: %s\n' "$PWD"
)
```

Trong Bash, thân hàm viết với `( ... )` được thực thi trong subshell: `cd` không làm đổi CWD của caller. Ở ví dụ này `local` vẫn là Bash-specific; không cần `local` cho an toàn scope của `project_dir` trong subshell, nhưng giúp trình bày ý nghĩa.

**Lưu ý:** subshell không phải sandbox. `command` trong subshell vẫn có thể tạo/xóa file và gọi mạng với quyền tài khoản hiện tại; chỉ sự thay đổi trạng thái shell không tự quay trở lại parent.

## 8. Ví dụ Bash hoàn chỉnh: phân chia một công việc thành bốn hàm

Mục tiêu: nhận đúng **một đối số file log**, kiểm tra file rồi phân loại xem có chuỗi literal `ERROR:` hay không. Script **không sửa nội dung log**, chỉ in kết quả ra stdout. Tùy tình huống, ghi chẩn đoán ra stderr và trả mã khác `0`.

Lưu thành `inspect-log.sh` trong một thư mục thử nghiệm, hoặc đọc như một mẫu kiến trúc trước khi dùng:

```bash
#!/usr/bin/env bash

# 1) Chi trinh bay cu phap su dung, khong kiem tra file.
print_usage() {
  printf 'Usage: %s <log-file>\n' "$0" >&2
}

# 2) Chi kiem tra file, khong duyet noi dung.
validate_log_file() {
  if (( $# != 1 )); then
    printf 'validate_log_file expects 1 argument\n' >&2
    return 2
  fi

  local path=$1

  if [[ ! -f $path || ! -r $path ]]; then
    printf 'Not a readable regular file: %s\n' "$path" >&2
    return 2
  fi

  return 0
}

# 3) Chi phan loai noi dung. stdout la mot nhan du lieu.
classify_log() {
  if (( $# != 1 )); then
    printf 'classify_log expects 1 argument\n' >&2
    return 2
  fi

  local path=$1
  local rc

  if grep -Fq -- 'ERROR:' "$path"; then
    printf '%s\n' 'has-errors'
    return 0
  else
    rc=$?
    case $rc in
      1)
        printf '%s\n' 'clean'
        return 0
        ;;
      *)
        printf 'grep failed with status %s\n' "$rc" >&2
        return "$rc"
        ;;
    esac
  fi
}

# 4) Dieu phoi, bao cao ket qua va quyet dinh ma cuoi.
main() {
  if (( $# != 1 )); then
    print_usage
    return 2
  fi

  local path=$1
  local classification
  local rc

  if validate_log_file "$path"; then
    :
  else
    rc=$?
    return "$rc"
  fi

  if classification=$(classify_log "$path"); then
    case $classification in
      has-errors) printf 'Log contains ERROR:\n' ;;
      clean)      printf 'Log has no ERROR:\n' ;;
      *)
        printf 'Unexpected classification: %s\n' "$classification" >&2
        return 3
        ;;
    esac
  else
    rc=$?
    return "$rc"
  fi

  return 0
}

main "$@"
```

### 8.1. Phân tích ranh giới trách nhiệm

- **`print_usage`** chỉ lo thông báo giao diện người dùng; không mở file.
- **`validate_log_file`** chỉ xác thực điều kiện ban đầu (`-f`, `-r`); không đọc nội dung file và không trả nhãn phân loại.
- **`classify_log`** sử dụng `grep -Fq` để tìm mẫu **literal**, không nhận regex tùy ý. `grep` trả `0` khi có match, thường `1` khi không có match và status khác khi gặp lỗi. Hàm chuyển hai trạng thái đầu thành nhãn `has-errors`/`clean` với status `0`.
- **`main`** kiểm tra số lượng argv, gọi các hàm theo thứ tự, chọn cách hiển thị và trả mã lỗi cho shell gọi.
- **Không dựa chỉ vào `set -e`**. Mỗi bước quan trọng dùng `if ...; then ... else rc=$?; ... fi`, vì một hàm được gọi trong điều kiện `if` có thể được miễn trừ `errexit` ở bên trong.

Các câu lệnh dùng dấu nháy kép cho pathname như `"$path"`, để file có dấu cách vẫn là **một đối số**. `--` trong `grep` đánh dấu hết option nếu bản triển khai hỗ trợ. **Quoting không tự kiểm soát quyền, symlink hay tính đáng tin của file**.

### 8.2. Chạy thử và hiểu kết quả

Nếu tạo hai file log thử nghiệm:

```bash
printf 'INFO starting\nERROR: disk\n' > ./demo-error.log
printf 'INFO starting\nINFO ready\n' > ./demo-clean.log
```

Hai lệnh trên **tạo hoặc ghi đè file** trong thư mục hiện tại, nên chỉ chạy trong thư mục thử nghiệm không có dữ liệu quan trọng.

Sau đó có thể thử:

```bash
bash ./inspect-log.sh ./demo-error.log
bash ./inspect-log.sh ./demo-clean.log
bash ./inspect-log.sh ./missing.log
bash ./inspect-log.sh
```

Kỳ vọng:

| Trường hợp | stdout | stderr | Status script |
| --- | --- | --- | --- |
| Có `ERROR:` | `Log contains ERROR:` | Không nhất thiết có. | `0` |
| Không có `ERROR:` | `Log has no ERROR:` | Không nhất thiết có. | `0` |
| File không tồn tại | Không có nhãn kết quả. | Mô tả input không đọc được. | `2` |
| Không truyền đối số | Không có nhãn kết quả. | Cú pháp sử dụng. | `2` |

Lưu ý đây là bài mẫu **phân loại**, nên cả hai trường hợp có/không có `ERROR:` đều có thể trả `0` vì quá trình kiểm tra thành công. Nếu ứng dụng thật cần CI thất bại khi phát hiện `ERROR:`, **`main`** là nơi đổi chính sách thành status khác `0` mà không cần thay `classify_log`.

### 8.3. Hạn chế cần nhận biết

Ví dụ ưu tiên dạy cách tách trách nhiệm, **không phải bộ kiểm định log có bảo đảm tuyệt đối**:

- File có thể thay đổi sau `validate_log_file` và trước khi `grep` mở nó (**TOCTOU**).
- `grep -q` ở một số triển khai có thể trả `0` ngay khi tìm thấy match, ngay cả khi có lỗi đọc xuất hiện ở bước sau. Nếu yêu cầu xác nhận đã đọc toàn bộ file không lỗi, cần giao thức/reader khác.
- `grep` hoạt động theo quy tắc xử lý file và binary của bản triển khai, và có thể không phù hợp mọi định dạng log.
- `classify_log` được thu qua `$(...)`: Bash loại newline cuối stdout. Điều này chấp nhận được vì hai nhãn là chuỗi cố định **không chứa newline nội bộ**, nhưng không phù hợp dữ liệu binary hoặc pathname tùy ý.
- Nếu bắt buộc bảo toàn byte hoặc xử lý hàng triệu bản ghi, có thể cần xử lý stream trực tiếp thay vì thu output vào một biến.

## 9. Hàm nhỏ để dễ kiểm thử, không chỉ để đẹp code

Hàm có hợp đồng rõ giúp tạo **test case nhỏ và lặp lại được**. Ví dụ kiểm tra `normalize_mode`:

```bash
if result=$(normalize_mode 'dev'); then
  printf 'PASS: valid mode = %s\n' "$result"
else
  printf 'FAIL: dev was rejected\n' >&2
fi

if normalize_mode 'unknown' > /dev/null 2>&1; then
  printf 'FAIL: invalid mode accepted\n' >&2
else
  printf 'PASS: invalid mode rejected\n'
fi
```

Các test này chạy **sau khi hàm được định nghĩa** trong cùng shell; chúng kiểm tra:

- Trường hợp hợp lệ cho dữ liệu mong đợi và status `0`.
- Trường hợp không hợp lệ trả nonzero.
- Nội dung stdout không lẫn thông báo lỗi.
- Không nhất thiết cần chạy phần `main` của cả script.

### 9.1. Bảng ca kiểm thử tối thiểu cho một hàm

| Nhóm test | Ví dụ | Điều cần quan sát |
| --- | --- | --- |
| Happy path | `normalize_mode test` | stdout = `test`, status `0`. |
| Sai số đối số | `normalize_mode` | Status lỗi, stderr mô tả yêu cầu. |
| Giá trị ngoài allowlist | `normalize_mode 'root'` | Không in nhãn thành công. |
| Chuỗi có dấu cách | `normalize_mode 'dev mode'` | Một đối số, bị từ chối đúng quy tắc. |
| Đối số rỗng | `normalize_mode ''` | Không bị nhầm với không truyền đối số. |
| Gọi lặp lại | `normalize_mode test` hai lần | Không gây side effect ngoài mong muốn. |
| Quyền/file không tồn tại | `validate_log_file path` | Báo lỗi trước bước phân loại. |
| File tên bắt đầu bằng `-` | Pathname phù hợp, quote và option parser đúng | Không hiểu nhầm dữ liệu thành option. |

Khi test function có side effect, dùng đường dẫn tạm do test sở hữu, tài khoản ít quyền và công cụ mô phỏng các lệnh ngoài. Không thử hàm xóa dữ liệu thật chỉ để xem nó có trả mã đúng hay không.

### 9.2. Truyền dependency rõ ràng

Một hàm phụ thuộc vào `API_URL`, `CONFIG_PATH` hoặc thư mục hiện tại mà **không nhận qua tham số** có thể khó kiểm tra:

```bash
# Khó kiểm tra: phụ thuộc biến toàn cục và đường dẫn ngầm
check_file() {
  [[ -r $CONFIG_PATH ]]
}
```

Tốt hơn:

```bash
check_file() {
  local path=$1
  [[ -f $path && -r $path ]]
}

if check_file "$config_path"; then
  printf 'Config readable\n'
fi
```

Để kiểm thử, có thể truyền một đường dẫn file tạm đã tạo thay vì thay global `CONFIG_PATH`. Đây là cách đơn giản của **dependency injection** trong shell: truyền dependency thành đối số rõ ràng.

Không phải mọi dependency đều phải truyền bằng `$1`: stdin, môi trường, file config cũng có thể là giao diện chính thức, miễn là **hợp đồng được ghi rõ và có thể kiểm soát trong test**.

## 10. Hàm thực hiện công việc và hàm điều phối không nên lẫn nhau

Một anti-pattern là hàm làm tất cả mọi thứ:

```bash
process_everything() {
  cd /opt/project || exit 1
  export PATH="/opt/custom/bin:$PATH"
  command_a > result.txt
  command_b result.txt
  printf 'Done\n'
}
```

Ở đây có nhiều trách nhiệm: chọn working directory, thay environment, chạy hai chương trình, quyết định file output và in log. Hơn nữa, `exit 1` có thể đóng cả shell caller nếu hàm được nạp bằng `source` và gọi trong phiên tương tác.

Một thiết kế dễ kiểm soát hơn:

```bash
validate_project_dir() {
  local dir=$1
  [[ -d $dir && -r $dir ]]
}

build_project() (
  local dir=$1
  cd -- "$dir" || return 2

  # my_build_tool la executable can duoc xac minh khi su dung thuc te
  my_build_tool
)

main() {
  local dir=$1

  if ! validate_project_dir "$dir"; then
    printf 'Invalid project directory\n' >&2
    return 2
  fi

  if build_project "$dir"; then
    printf 'Build succeeded\n'
  else
    local rc=$?
    printf 'Build failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
```

`my_build_tool` là **placeholder**, chưa có sẵn để chạy nguyên ví dụ. Mục tiêu là chỉ ra trách nhiệm rõ:

- `validate_project_dir`: kiểm tra input, không thay trạng thái.
- `build_project`: vào đúng thư mục và thực thi tác vụ; thân `(...)` chạy trong subshell để `cd` không đổi CWD của caller.
- `main`: điều phối, báo kết quả và quyết định mã cuối.

Đừng lạm dụng việc tách hàm: nếu một hàm chỉ gọi đúng một lệnh một lần và không tạo ra ranh giới hợp đồng hữu ích, việc đặt tên mới có thể làm code **khó theo dõi hơn**.

## 11. Viết thư viện Bash: định nghĩa hàm mà không tự chạy tác vụ

Một **file thư viện shell** có thể chỉ chứa khai báo hàm:

```bash
# lib/common.sh
log_info() {
  printf 'INFO: %s\n' "$*" >&2
}

require_file() {
  if (( $# != 1 )); then
    printf 'require_file expects one path\n' >&2
    return 2
  fi

  if [[ ! -f $1 || ! -r $1 ]]; then
    printf 'Unreadable file: %s\n' "$1" >&2
    return 2
  fi
}
```

File entry point nạp thư viện **đáng tin cậy**:

```bash
source ./lib/common.sh

main() {
  if (( $# != 1 )); then
    printf 'Usage: %s <file>\n' "$0" >&2
    return 2
  fi

  if require_file "$1"; then
    log_info 'Input accepted'
  else
    return $?
  fi
}

main "$@"
```

`source`/`.` chạy nội dung file trong **shell hiện tại**, nên các định nghĩa hàm trở thành khả dụng trong caller. Chạy `bash ./lib/common.sh` đơn độc sẽ **không nạp hàm ngược về shell cha**.

**Đường dẫn `./lib/common.sh` dựa trên CWD của caller**, không mặc nhiên là thư mục chứa entry point. Với dự án thực, xác định đường dẫn từ thư mục script đáng tin và quote đúng, chẳng hạn sử dụng `${BASH_SOURCE[0]}` theo ngữ cảnh Bash, hoặc áp dụng cơ chế cài đặt thư viện nhất quán.

### 11.1. Đừng để thư viện chạy side effect khi được source

Nên tránh file thư viện tự động:

- `cd` sang thư mục khác khi chưa được yêu cầu.
- `export` hoặc thay `PATH` toàn cục ngoài hợp đồng.
- Bật/tắt `set -e`, `set -u`, `nullglob`, `globstar` một cách bất ngờ.
- Thay `trap EXIT` hoặc đóng file descriptor của caller.
- Ghi đè file log, gọi mạng hoặc triển khai sản phẩm ngay khi load.
- Gọi `exit`, khiến phiên shell đang source có thể kết thúc.

Nếu thư viện cần bước khởi tạo, hãy cung cấp **hàm `init_*` rõ ràng** để caller tự quyết định khi nào gọi. Việc file chỉ định nghĩa hàm cũng không làm nó vô hại nếu nguồn không tin cậy: `source` vẫn là **thực thi code**, không phải parser dữ liệu.

### 11.2. Giảm xung đột tên khi có nhiều thư viện

Hàm và biến được source cùng chia sẻ không gian tên của shell, nên cần quy ước:

- Đặt tên có tiền tố dự án, ví dụ `app_validate_file`, `app_log_error`.
- Dùng `local` trong hàm cho biến tạm.
- Tránh tên trùng builtin hoặc executable được gọi thường xuyên.
- Nêu rõ hàm nào được xem là **public API** và hàm nào chỉ là helper nội bộ theo quy ước.
- Nếu có nguy cơ source nhiều lần, đảm bảo thao tác top-level ít side effect và cân nhắc cơ chế nạp một lần phù hợp.

Bash không có module encapsulation mạnh như nhiều ngôn ngữ khác; tên có dấu gạch dưới không tự thành “private”. Hợp đồng tên gọi và tổ chức file giúp giảm rủi ro nhưng không tạo ranh giới bảo mật.

## 12. `set -e`, pipeline và hàm: vì sao phải kiểm tra lỗi tường minh?

Một hàm Bash có thể hành xử khác nhau nếu được gọi như một lệnh đơn hoặc được dùng làm điều kiện `if`. Quy tắc `set -e` (*errexit*) có **ngoại lệ** ở các vị trí kiểm tra status.

```bash
bash -c '
  set -e

  example() {
    false
    printf "The last command succeeded\n"
  }

  if example; then
    printf "Caller sees success\n"
  fi
'
```

Trong một cấu hình Bash thông thường, đoạn này có thể in cả hai dòng thành công: vì `example` được gọi trong điều kiện `if`, `errexit` có thể bị bỏ qua **bên trong thân hàm**; `false` lỗi nhưng `printf` sau nó thành công, làm status cuối của hàm thành `0`.

Vì vậy, các hàm quan trọng phải **tự kiểm tra**:

```bash
do_required_work() {
  if some_program "$@"; then
    return 0
  else
    local rc=$?
    printf 'some_program failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
```

Tên `some_program` chỉ là ví dụ. Không dựa vào việc bật `set -e` rồi bỏ mọi `if/else` ở những bước cần xử lý lỗi có chủ đích.

### 12.1. `return` của một hàm trong pipeline

```bash
produce_data() {
  printf 'one\ntwo\n'
}

produce_data | grep '^two$'
```

Pipeline chuyển **stdout** của hàm tới stdin `grep`. Với Bash, các thành phần pipeline thường chạy trong môi trường subshell, nên thay đổi biến của hàm (nếu có) có thể không xuất hiện ở shell cha.

Mã thoát pipeline mặc định thường là status của **lệnh cuối** (`grep`). Nếu `produce_data` thất bại nhưng `grep` thành công, lỗi producer có thể bị che. Trong Bash, dùng `set -o pipefail` khi cần status tổng hợp hoặc lưu mảng `PIPESTATUS` **ngay sau pipeline** khi cần biết kết quả từng công đoạn.

### 12.2. Hàm xử lý file nên phân loại mã có ý nghĩa

Các công cụ như `grep` có thể trả:

- `0`: có match.
- `1`: không có match.
- Các mã khác: lỗi hoặc trạng thái khác theo triển khai.

Một hàm chỉ dùng `if ! grep ...; then return 1; fi` có thể **đánh đồng không tìm thấy với lỗi đọc**. Hãy xác định contract trước khi thiết kế `return` của hàm.

Khi một helper được dùng trong điều kiện `if`, việc `return 1` có thể được caller hiểu là “nhánh false bình thường”. Nếu đây là lỗi nghiêm trọng, phải có mã hoặc thông điệp đủ rõ để caller **không tiếp tục thao tác có tác động**.

## 13. Tham số, hàm và quoting khi gọi chương trình ngoài

Việc chia nhỏ code không tự ngăn command injection. Một hàm dùng dữ liệu người dùng phải giữ **ranh giới argv** và kiểm tra dữ liệu trước khi chuyển cho chương trình khác.

Ví dụ một hàm chuyển path cho `grep`:

```bash
search_literal() {
  if (( $# != 2 )); then
    printf 'Usage: search_literal PATTERN FILE\n' >&2
    return 2
  fi

  local pattern=$1
  local path=$2

  if [[ ! -f $path || ! -r $path ]]; then
    printf 'Cannot read input file\n' >&2
    return 2
  fi

  grep -Fn -- "$pattern" "$path"
}
```

- `"$pattern"` và `"$path"` vẫn là **một đối số riêng** dù chứa dấu cách.
- `-F` là tìm literal, không cho pattern trở thành regex khi không cần.
- `--` chỉ dùng khi chương trình đích có hỗ trợ, để tránh nhầm dữ liệu bắt đầu bằng `-` thành option.
- `grep` trả trạng thái `1` khi không có match trong trường hợp thông thường; caller phải biết đó có phải lỗi không.
- Path hợp lệ về cú pháp chưa chắc an toàn theo chính sách nghiệp vụ. Symlink, quyền, sự thay đổi giữa kiểm tra và sử dụng vẫn cần xử lý khi quan trọng.

Không dùng hàm theo cách:

```bash
unsafe_exec() {
  command_string="some_program $*"
  eval "$command_string"
}
```

Đây là **ví dụ lỗi, không nên chạy với đầu vào không tin cậy**. Việc `eval` phân tích lại chuỗi có thể biến dữ liệu thành cú pháp shell; tách thành nhiều hàm không làm nó an toàn hơn.

## 14. Tác động lên tài nguyên: ai mở thì ai đóng?

Một hàm đọc file, mở FD, tạo tệp tạm hoặc khởi chạy background process cần quy tắc **sở hữu tài nguyên**.

Ví dụ Bash chỉ đọc file bằng FD được cấp động:

```bash
read_one_line() {
  if (( $# != 1 )); then
    return 2
  fi

  local path=$1
  local fd
  local line
  local rc

  if exec {fd}< "$path"; then
    :
  else
    printf 'Cannot open: %s\n' "$path" >&2
    return 2
  fi

  if IFS= read -r -u "$fd" line || [[ -n $line ]]; then
    if printf '%s\n' "$line"; then
      rc=0
    else
      rc=$?
    fi
  else
    # EOF va loi doc co the can phan biet bo sung.
    rc=1
  fi

  if ! exec {fd}<&-; then
    printf 'Cannot close input descriptor\n' >&2
    return 2
  fi

  return "$rc"
}
```

Ví dụ minh họa một hàm có trách nhiệm **mở, đọc và đóng** FD. `local rc` đảm bảo biến trạng thái không tự ảnh hưởng biến cùng tên của caller. Hàm kiểm tra kết quả `printf` và thao tác đóng FD trước khi trả mã cuối; khi `read` thất bại ở EOF, nó trả `1` nếu không thu được dòng nào.

Điều kiện `|| [[ -n $line ]]` xử lý một dòng cuối không có newline trong trường hợp văn bản thông thường. Tuy nhiên, **lỗi đọc I/O và EOF** có thể không được phân biệt đầy đủ bằng mẫu `read` này; một hàm phục vụ sản xuất cần định nghĩa thêm chính sách cho tính toàn vẹn dữ liệu và lỗi nguồn.

### 14.1. Dọn tệp tạm và nhánh lỗi

Nếu hàm tạo file tạm, hãy:

1. Tạo đường dẫn tạm bằng cơ chế đáng tin (ví dụ `mktemp`) và kiểm tra kết quả.
2. Xác định ai có trách nhiệm xóa file.
3. Xử lý đường thành công **và** đường lỗi, không bỏ quên cleanup khi `return` sớm.
4. Không dùng `rm -rf` với đường dẫn đến từ người dùng hoặc biến chưa kiểm soát.
5. Nếu dùng `trap`, tránh ghi đè trap của caller khi thư viện được source.
6. Đừng coi cleanup chắc chắn chạy khi có `SIGKILL`, mất điện hay lỗi hệ thống.

Một lựa chọn đơn giản là thực hiện công việc tạm trong **subshell có trap riêng**, để giới hạn thay đổi trạng thái shell; nhưng tài nguyên file/network mà subshell tạo ra vẫn là thật, không tự được rollback.

## 15. PowerShell: tách trách nhiệm bằng `function` và object pipeline

PowerShell cũng có `function`, nhưng cơ chế trả dữ liệu và phạm vi khác Bash. Một function PowerShell có thể **phát các đối tượng** vào success pipeline; `return` không phải là “trả exit code số” theo cách của Bash.

Ví dụ chức năng kiểm tra và chuẩn hóa chế độ:

```powershell
function ConvertTo-Mode {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateSet('dev', 'test', 'prod')]
        [string]$Mode
    )

    return $Mode.ToLowerInvariant()
}

$mode = ConvertTo-Mode -Mode 'TEST'
"Normalized mode: $mode"
```

- `[CmdletBinding()]` tạo advanced function với hành vi tham số của PowerShell.
- `[ValidateSet()]` giới hạn tập giá trị; PowerShell parameter binder kiểm tra trước khi vào phần thân trong trường hợp tương ứng.
- `return $Mode.ToLowerInvariant()` **đưa một giá trị lên success output stream** và kết thúc function.
- Một function có thể phát ra các đối tượng khác trước `return`; chúng cũng tham gia output nếu không được xử lý riêng.

Khi code PowerShell quan trọng cần **báo lỗi**, có thể dùng `throw` để tạo terminating error và `try/catch` ở caller, hoặc quy tắc `$PSCmdlet.ThrowTerminatingError()` trong advanced function.

### 15.1. PowerShell: phạm vi script và dot-sourcing

Trong PowerShell:

```powershell
& .\helpers.ps1
. .\helpers.ps1
```

- `& .\helpers.ps1` chạy script trong **script scope riêng** của PowerShell, thường không để lại biến/hàm script-local trong caller.
- `. .\helpers.ps1` (*dot-sourcing*, dấu chấm có khoảng trắng sau nó) thực thi file trong **scope hiện tại**, làm hàm được định nghĩa trong đó khả dụng tiếp cho caller.
- Khác Bash `bash script.sh`, call operator `&` cho file `.ps1` không mặc định tạo một **tiến trình PowerShell mới**.
- Muốn process riêng, dùng `pwsh -File ...` hoặc lệnh tương ứng đã xác minh trên nền tảng; sau đó kiểm tra `$LASTEXITCODE` cho native process.

Một thư viện PowerShell nên chủ yếu khai báo function, tránh thay `$env:PATH`, preference hoặc toàn bộ biến global khi dot-source nếu không có hợp đồng rõ ràng.

### 15.2. Phân biệt lỗi cmdlet và lỗi native program

Khi PowerShell gọi cmdlet, có thể dùng `-ErrorAction Stop` và `try/catch`:

```powershell
function Get-RequiredFile {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    try {
        Get-Item -LiteralPath $Path -ErrorAction Stop
    }
    catch {
        throw "Cannot access file: $Path"
    }
}
```

Khi gọi **native executable**, dùng `$LASTEXITCODE` ngay sau lệnh ngoài để thu exit code; không giả định mọi mã khác `0` tạo exception như cmdlet. `$?` là trạng thái thành công của lệnh/pipeline PowerShell, thường là boolean, **không phải mã thoát native số nguyên**.

### 15.3. PowerShell có scope khác Bash

PowerShell có các scope như `local`, `script`, `global`, và các scope liên quan module; việc ghi biến trong function thường ảnh hưởng scope thích hợp, trong khi việc đọc có thể tìm lên các scope cha. Đừng dịch cơ học `local` của Bash thành `$global:variable` hay `return 2` của Bash thành `return 2` của PowerShell rồi kỳ vọng mã thoát caller là `2`.

Một function tốt vẫn theo các nguyên tắc chung: hợp đồng tham số, dữ liệu output, lỗi phân biệt, side effect có chủ đích và test được từng phần, **nhưng phải dùng cơ chế ngôn ngữ riêng**.

## 16. CMD batch: `call :label` như một “hàm” đơn giản

Windows CMD không có khai báo `function name() { ...; }` giống Bash. Trong batch, có thể chia phần xử lý thành **label** và dùng `call :label` như một **subroutine** đơn giản.

Ví dụ trong file `.cmd`:

```bat
@echo off
setlocal

call :validate_mode test
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
    echo Invalid mode 1>&2
    exit /b %RC%
)

echo Mode accepted
exit /b 0

:validate_mode
if /I "%~1"=="dev" exit /b 0
if /I "%~1"=="test" exit /b 0
if /I "%~1"=="prod" exit /b 0
exit /b 2
```

Giải thích:

- `call :validate_mode test` gọi đoạn bắt đầu tại label `:validate_mode`, truyền `test` dưới dạng `%1` của subroutine.
- `exit /b N` ở trong subroutine trả quyền điều khiển về batch gọi với mã `N`.
- `setlocal` giúp giới hạn thay đổi môi trường trong batch theo quy tắc CMD.
- `%~1` xử lý tham số theo cơ chế batch; không thay cho một API parser an toàn với mọi ký tự chưa tin cậy.
- `if /I` so sánh không phân biệt hoa/thường.
- Nếu gọi batch khác từ batch cha và muốn quay lại, thường cần `call other.cmd`.

Khác với Bash, `%VARIABLE%` trong CMD có thể bị **mở rộng sớm** khi parser xử lý một khối ngoặc. Delayed expansion `!VARIABLE!` có quy tắc riêng và có thể làm thay đổi dữ liệu chứa `!`. CMD không phải môi trường thuận tiện để xây dựng các “hàm” phức tạp trên dữ liệu chưa tin cậy; PowerShell hoặc ngôn ngữ lập trình với API rõ ràng thường dễ kiểm tra hơn.

## 17. Quy ước thiết kế hàm có thể bảo trì

Không có một kích thước hàm bắt buộc, nhưng một số quy ước giúp nhóm làm việc lâu dài:

1. **Tên mô tả hành vi:** `validate_input`, `read_manifest`, `emit_report`, `run_backup` rõ hơn `handle` hay `do_stuff`.
2. **Một cấp điều phối, nhiều helper rõ trách nhiệm:** `main` chỉ quyết định thứ tự và chính sách tổng thể; helper làm phần việc cụ thể.
3. **Đối số được truyền tường minh:** ưu tiên `"$@"` và `local` hơn đọc những biến global không được khai báo trong hợp đồng.
4. **Ranh giới dữ liệu được bảo toàn:** quote đường dẫn, dùng mảng cho nhiều argv trong Bash, không tách pathname bằng newline.
5. **Stdout cho dữ liệu, stderr cho chẩn đoán:** giúp hàm dùng được trong pipeline/command substitution.
6. **Status có ý nghĩa:** tài liệu hóa `0`, “không có kết quả” và lỗi nghiêm trọng; kiểm tra ngay sau lời gọi.
7. **Side effect có chủ sở hữu:** hàm ghi file phải nêu file nào, quyền nào và chính sách overwrite; hàm mở FD phải có điểm đóng.
8. **Hàm nhỏ nhưng không vụn:** không tách một câu lệnh thành nhiều lớp wrapper nếu không mang thêm hợp đồng hoặc khả năng test.
9. **Không phụ thuộc `set -e` để bắt mọi lỗi:** dùng nhánh `if`/`case` cho bước bắt buộc hoặc lỗi cần phân loại.
10. **Thư viện an toàn khi nạp:** code top-level tối thiểu, không tự `exit`, không thay trap/PATH toàn cục bất ngờ.
11. **Dễ test:** có thể gọi helper với input tạm và quan sát status/stdout/stderr không cần truy cập hệ thống thật.
12. **Rõ phiên bản shell:** Bash, POSIX `sh`, PowerShell và CMD khác nhau về biến cục bộ, output và return.

### 17.1. Dấu hiệu nên tách hàm

Nên cân nhắc tạo hàm mới khi:

- Một đoạn có **thể gọi lại** từ hơn một workflow.
- Một đoạn có **hợp đồng input/output riêng** và cần test độc lập.
- Có nhiều nhánh lỗi nhưng cùng một nhiệm vụ, nên đặt tại chỗ xử lý nhiệm vụ đó.
- Một đoạn có **side effect đáng kể**, cần làm ranh giới kiểm soát quyền và cleanup.
- Bạn muốn đổi cách xử lý dữ liệu mà **không đổi** phần parse argv hoặc phần hiển thị báo cáo.
- Tên hàm có thể thay thế một khối comment dài bằng một **ý định rõ ràng**.

Ngược lại, giữ logic liền nhau khi việc tách sẽ tạo chuỗi hàm phải nhảy qua nhiều file chỉ để hiểu một thao tác đơn giản.

## 18. Checklist chẩn đoán lỗi trong hàm Bash

Khi một function không có kết quả mong đợi hoặc làm thay đổi trạng thái ngoài ý muốn:

1. **Đang chạy Bash hay POSIX `sh`?** `local`, `[[ ... ]]`, mảng và `source` không hoàn toàn portable.
2. **Hàm nhận đúng số đối số chưa?** `$#` trong hàm khác `$#` ở top-level script.
3. **Có quote `"$@"`, `"$path"` không?** Một tên có dấu cách không được thành nhiều argv.
4. **Có biến thiếu `local` không?** Hàm có thể vô tình sửa biến của caller.
5. **Có phụ thuộc dynamic scoping không?** Truyền dữ liệu thành đối số thay vì đọc biến local của hàm gọi.
6. **Có `local x=$(command)` che lỗi không?** Tách `local x` khỏi phép gán chạy lệnh.
7. **Hàm trả dữ liệu hay status?** `return` không trả chuỗi; `printf` cuối có thể che lỗi trước.
8. **Có log lẫn stdout dữ liệu không?** Khi thu qua `$(...)`, log có thể thành một phần giá trị.
9. **Có sử dụng `$(...)` cho dữ liệu binary/pathname không?** Trailing newline bị cắt và NUL không được giữ trong chuỗi Bash.
10. **Có gọi hàm trong `if` với `set -e` không?** Các lệnh lỗi bên trong có thể không tự dừng; kiểm tra tường minh.
11. **Có pipeline che mã lỗi producer không?** Dùng `pipefail`/`PIPESTATUS` theo nhu cầu.
12. **Có `exit` trong thư viện được source không?** Có thể đóng phiên shell caller.
13. **Có đổi CWD, PATH, trap hoặc umask không?** Xác định side effect và phạm vi.
14. **Ai mở/đóng file descriptor và tệp tạm?** Không để cleanup ngầm hoặc rò rỉ tài nguyên.
15. **Tên hàm có trùng một lệnh ngoài không?** `type -a` giúp xem cách phân giải tên.
16. **Test có dùng dữ liệu thật không?** Ưu tiên file tạm, quyền tối thiểu, các command không phá dữ liệu.

## 19. Bài thực hành

### Bài A — Tách một khối xử lý thành các trách nhiệm

Một Bash script hiện có đoạn kiểm tra đối số, kiểm tra file tồn tại, tìm `ERROR:` bằng `grep` rồi in kết quả. Hãy đặt tên tối thiểu ba hàm có trách nhiệm khác nhau và mô tả hợp đồng của mỗi hàm: input, stdout, stderr, status và side effect.

So sánh với mẫu `print_usage` / `validate_log_file` / `classify_log` / `main` trong phần 8. Giải thích vì sao phần **định dạng kết quả** không nên tự mở và phân tích log thêm lần nữa.

### Bài B — Kiểm tra `local` và biến global

Trong Bash:

```bash
mode=prod

change_mode() {
  mode=test
}

change_mode
printf 'Mode=%s\n' "$mode"
```

Dự đoán kết quả. Sửa hàm dùng `local mode` rồi cho biết vì sao caller không còn bị sửa. Nếu một helper lồng bên trong vẫn đọc biến local của caller theo dynamic scoping, thiết kế nào giúp tránh phụ thuộc ngầm?

### Bài C — `return` hay stdout?

Viết hàm `normalize_mode` chỉ chấp nhận `dev`, `test`, `prod`. Trường hợp hợp lệ, in mode qua stdout và trả `0`; trường hợp sai, in stderr và trả `2`. Tại sao `return 'dev'` không phù hợp? Viết caller dùng `if mode=$(normalize_mode "$input"); then ... else rc=$?; ... fi`.

### Bài D — Ranh giới đối số

Một hàm nhận file `file name.txt` và một chuỗi `-pattern`. Hãy giải thích vì sao:

```bash
some_program $*
```

có thể gây sai, và vì sao:

```bash
some_program "$@"
```

giữ đúng danh sách argv. Sau đó phân tích vì sao `"$@"` vẫn **không** ngăn được việc CLI đích hiểu `-pattern` như option nếu nó đứng ở vị trí được parse làm option.

### Bài E — `set -e` bị miễn trừ khi hàm ở trong `if`

```bash
bash -c '
  set -e
  work() {
    false
    printf "Done\n"
  }
  if work; then
    printf "Reported success\n"
  fi
'
```

Dự đoán đầu ra. Sửa `work` để `false` được kiểm tra tường minh và trả lỗi ngay, kể cả khi hàm được gọi trong điều kiện `if`.

### Bài F — Test một hàm không ghi file

Chọn hàm `normalize_mode` hoặc `validate_log_file`. Viết các test kiểm tra happy path, số đối số sai, chuỗi rỗng và tên có dấu cách. Với file-based test, dùng một file tạm thử nghiệm được quản lý có kiểm tra, không ghi đè dữ liệu thật.

Hãy nêu vì sao **kiểm tra riêng hàm** thường giúp xác định lỗi nhanh hơn chỉ chạy lại toàn script.

### Bài G — Chia ranh giới quản lý tài nguyên

Một hàm mở FD 3 để đọc file, một hàm khác đọc, hàm thứ ba đóng FD. Hãy xác định **ai sở hữu trách nhiệm đóng**, điều gì xảy ra nếu hàm đọc `return` sớm, và tại sao dùng số FD cố định có nguy cơ trùng với tài nguyên khác. Đề xuất một thiết kế dùng FD được cấp động trong Bash hoặc một hàm bao trùm open/read/close để vòng đời rõ ràng.

### Bài H — Nạp thư viện hay chạy script riêng?

Bạn có `common.sh` định nghĩa các helper và `run.sh` thực hiện một tác vụ có side effect. Để có thể gọi helper trong cùng Bash, nên `source ./common.sh` hay `bash ./common.sh`? Vì sao `run.sh` nên có `main "$@"` và trả mã rõ ràng? Nêu rủi ro nếu `common.sh` tự động sửa PATH, cài trap hoặc gọi `exit` khi được source.

### Bài I — PowerShell function và CMD subroutine

Viết một PowerShell function nhận `Mode` qua `[ValidateSet('dev','test','prod')]`, phát lại giá trị qua success pipeline. Sau đó viết batch CMD sử dụng `call :validate_mode` và `exit /b` cho cùng tập lựa chọn.

Giải thích vì sao `return 2` của PowerShell không có cùng ngữ nghĩa báo mã thoát của Bash và vì sao `setlocal`/`endlocal` của CMD không tương đương `local` của Bash ở mọi tình huống.

### Bài J — Thiết kế một CI workflow có log

Một CI step cần:

1. Kiểm tra input configuration.
2. Chạy build độc lập.
3. Đồng thời lưu stdout và hiển thị trong terminal bằng `tee`.
4. Dừng khi build hoặc bước ghi log thất bại.
5. Dọn file tạm đúng trách nhiệm.

Hãy đề xuất các hàm `validate_config`, `run_build`, `record_output` và `main` với input/output/status rõ ràng. Khi Bash dùng `build | tee`, tại sao không được lấy **chỉ mã thoát của `tee`** làm kết quả build? Phân biệt `set -o pipefail` với việc thu cả mảng `PIPESTATUS`, và mô tả ai sẽ giữ chính sách retry hoặc cleanup.

**Kết quả cần đạt:** người học biết **tách trách nhiệm bằng hàm** thay vì chỉ gom dòng lệnh; định nghĩa hợp đồng rõ cho đối số, stdout/stderr, status và side effect; quản lý `local`, `return`, `source` và tài nguyên; kiểm tra tường minh lỗi trong pipeline/hàm; đồng thời chuyển tư duy thiết kế sang PowerShell và CMD mà không nhầm ngữ nghĩa.
