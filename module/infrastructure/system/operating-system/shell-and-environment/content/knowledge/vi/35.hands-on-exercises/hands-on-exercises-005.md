# Xây dựng pipeline lọc dữ liệu với kiểm tra mã thoát

Một pipeline có thể đọc dữ liệu đầu vào, lọc những bản ghi cần thiết, sắp xếp kết quả và ghi ra báo cáo chỉ bằng vài lệnh. Nhưng nếu bước lọc gặp dữ liệu sai, `sort` không tồn tại hoặc file đầu ra không ghi được, làm thế nào để biết **toàn bộ quy trình đã thất bại** thay vì thấy command cuối trả mã `0`? Bài thực hành này hướng dẫn xây dựng pipeline có **hợp đồng dữ liệu, xử lý status của từng bước, kiểm thử đường lỗi và xuất bản kết quả chỉ sau khi mọi bước thành công**.

Bài thuộc chương **Thực hành** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát, đồng thời thực hành viết script, kiểm soát tiến trình, cấu hình `PATH` và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Chủ đề trực tiếp là **“Xây dựng pipeline lọc dữ liệu với kiểm tra mã thoát”**.

> **Nguyên tắc xuyên suốt:** Một dòng pipeline không phải một giao dịch thành công chỉ vì file đích tồn tại. Phải xác minh đầu vào, mã thoát của bước xử lý, dữ liệu đầu ra và quyền phát hành kết quả. Trong Bash, `pipefail` hỗ trợ phát hiện lỗi của các stage trước; trong POSIX `sh` có thể tách stage và kiểm từng lần; trong PowerShell cần phân biệt object pipeline, native process exit code và error records.

Các bài tập dùng dữ liệu giả về đơn hàng, không chứa thông tin cá nhân hoặc secret. Mọi thao tác ghi file được mô tả cho **thư mục sandbox riêng do người học quản lý**. Không chạy các ví dụ `rm`/`mv`/ghi đè vào file production.

## 1. Kết quả cần đạt

Sau bài, bạn có thể:

1. Định nghĩa đầu vào TSV, điều kiện lọc, thứ tự sắp xếp và đầu ra mong đợi.
2. Dùng `awk` để kiểm định và lọc records, dùng `sort` để sắp xếp theo hợp đồng.
3. Giải thích vì sao pipeline có thể che lỗi stage đầu nếu chỉ đọc mã thoát stage cuối.
4. Dùng Bash `set -o pipefail`, `PIPESTATUS` và cách lưu `$?` chính xác.
5. Viết Bash script có kiểm tra dependency, input, output, lỗi từng stage và cleanup.
6. Xuất kết quả qua temporary file **cùng thư mục đích** để tránh phát hành file dở.
7. Xây bộ dữ liệu kiểm thử cho success, no-match, bad-header, bad-row, missing tool, sort fail và output permission.
8. Phân biệt cách triển khai trong Bash, POSIX `sh`, PowerShell và Windows CMD.
9. Tránh làm rò secret hay phá file thật khi debug pipeline.
10. Ghi rõ lý do fail/skip thay vì lạm dụng `|| true` hoặc chỉ dò chữ “error”.

## 2. Bài toán và hợp đồng dữ liệu

Nhóm vận hành nhận file TSV gồm các đơn hàng. Cần tạo báo cáo **những đơn đã thanh toán (`PAID`) và có số lượng `units ≥ 100`**, sắp xếp tăng dần theo mã đơn hàng, chỉ giữ ba cột `order_id`, `team`, `units`.

### 2.1. Lược đồ đầu vào

| Cột | Ví dụ | Quy tắc |
| --- | --- | --- |
| `order_id` | `A101` | Một chữ `A` và ba chữ số, không trùng |
| `team` | `north` | Một trong `north`, `south`, `east` |
| `status` | `PAID` | Một trong `PAID`, `HOLD`, `CANCELLED` |
| `units` | `120` | Số nguyên không âm, chỉ chữ số ASCII, tối đa sáu chữ số |

File có header đúng bốn tên cột, phân cách bằng **ký tự tab thực (U+0009)**, encoding UTF-8 không BOM, mỗi record một dòng kết thúc bằng LF. Không cho phép embedded tabs, embedded newlines hoặc NUL trong một field. Dữ liệu cố ý đơn giản hơn CSV chuẩn; **không** dùng `awk -F,` để nhận là parser CSV đầy đủ.

### 2.2. Dữ liệu mẫu

Bảng sau chỉ để đọc cho dễ; trong file TSV thật, các cột được ngăn bằng tab, **không phải** dấu `|`.

| order_id | team | status | units | Giữ lại? |
| --- | --- | --- | ---: | --- |
| A101 | north | PAID | 120 | Có |
| A102 | south | HOLD | 300 | Không |
| A103 | north | PAID | 85 | Không |
| A104 | east | PAID | 500 | Có |
| A105 | east | CANCELLED | 900 | Không |
| A106 | south | PAID | 120 | Có |
| A107 | north | PAID | 100 | Có |
| A108 | south | PAID | 5 | Không |

### 2.3. Kết quả mong đợi

| order_id | team | units |
| --- | --- | ---: |
| A101 | north | 120 |
| A104 | east | 500 |
| A106 | south | 120 |
| A107 | north | 100 |

Output phải có header `order_id<TAB>team<TAB>units`, rồi bốn dòng được chọn. Mỗi dòng output theo đúng thứ tự cột; không chứa diagnostics hoặc ANSI color.

### 2.4. Thành công và thất bại

| Tình huống | Quy tắc của bài |
| --- | --- |
| Có bản ghi hợp lệ khớp | Ghi header và records, exit 0 |
| Dữ liệu hợp lệ nhưng không có bản ghi khớp | Ghi **chỉ header**, exit 0 |
| File trống hoàn toàn | Fail, không thay output cũ |
| Header sai hoặc records không hợp lệ | Fail, không thay output cũ |
| `awk` hoặc `sort` không chạy được | Fail, không thay output cũ |
| Không tạo/ghi được temporary file | Fail và diagnostic |
| Không phát hành được result | Fail, giữ nguyên hoặc không tạo output đích |
| Process bị hủy trước khi publish | Không coi file tạm là kết quả chính thức |

Chính sách “no-match là thành công” là **quyết định nghiệp vụ của bài**. Trong bài khác, no-match có thể phải là lỗi; bạn phải thay test/contract đồng thời với logic, không tự quyết dựa vào việc `grep` trả 1.

## 3. Sơ đồ pipeline và vị trí phát sinh lỗi

```text
                 [orders.tsv]
                      |
                      v
            [1] đọc và validate
                   awk
                      |  exit != 0: header/row/input error
                      v
            [2] lọc PAID, units>=100
                   awk
                      |  stdout: records hợp lệ
                      v
            [3] sort theo order_id
                  sort
                      |  exit != 0: sort/runtime error
                      v
             [4] temporary output
             + header + records
                      |
             kiểm status và schema
                      |
         +------------+------------+
         |                         |
       PASS                       FAIL
         |                         |
         v                         v
  publish result             discard temp,
  vào file đích              giữ output cũ,
  sau cùng                   báo diagnostic
```

Ở mẫu triển khai, kiểm tra và lọc được kết hợp trong một process `awk`; `sort` là stage thứ hai. Những bước ngoài pipeline (tạo file tạm, ghi header, phát hành output) cũng phải được kiểm tra.

### 3.1. Tại sao cần file tạm?

Nếu chạy `awk ... | sort > report.tsv`, shell có thể **mở và truncate report.tsv trước khi pipeline hoàn tất**. Nếu `awk` phát hiện dòng sai ở gần cuối input, report.tsv có thể đã chứa dữ liệu một phần. Với báo cáo dùng downstream, một file tạm riêng trong thư mục đích giúp chỉ publish sau khi đạt điều kiện.

### 3.2. File tạm không tự tạo tính nguyên tử tuyệt đối

Rename trong cùng filesystem thường là cách publish tương đối an toàn; tuy nhiên, không mặc định mọi `mv` trên mọi OS, filesystem/network mount và trường hợp overwrite đều là giao dịch atomic/durable. Cần xét symlink, existing directory, quyền, nhiều writer đồng thời, durability sau crash và checksum/schema nếu hệ thống production yêu cầu.

### 3.3. Vì sao không dùng dòng `grep ... | cut ... | sort ...` ngay?

Có thể dùng khi định dạng cực kỳ đơn giản và chỉ cần lọc chuỗi, nhưng bài yêu cầu **validate header và mỗi record**, kiểm numeric predicate và phân biệt no-match với bad-row. `awk` thích hợp cho TSV có contract đơn giản này. Với CSV quoted/multiline/JSON phức tạp, hãy dùng parser chuẩn thay vì tự tách cột bằng lệnh text.

## 4. Chuẩn bị workspace và fixture một cách an toàn

Chọn một thư mục sandbox mà bạn có quyền ghi và không chứa file quan trọng. Trong các ví dụ dưới đây, dùng biến `LAB_DIR` trỏ tới nơi đã tạo **riêng cho bài thực hành**.

### 4.1. Không hardcode `/tmp` rồi xóa đệ quy

Tránh `rm -rf "$LAB_DIR"` khi chưa kiểm tra nguồn và giá trị biến. Trong môi trường học tập, ưu tiên thư mục mới, tên duy nhất, permissions hạn chế và teardown chỉ xóa các file mà lab đã tạo.

### 4.2. Ví dụ tạo thư mục bằng Bash (GNU/BSD `mktemp`)

```bash
# Chạy trong sandbox được phép; không phải lệnh thiết lập production.
LAB_DIR=$(mktemp -d) || {
  printf 'Cannot create lab directory\n' >&2
  exit 1
}
printf 'Lab directory created: %s\n' "$LAB_DIR"
```

`mktemp -d` có mặt trên nhiều GNU/BSD systems, nhưng không phải API đồng nhất trên mọi POSIX target. Khi cần portability nghiêm ngặt, dùng temporary directory API của test runner/framework. Không publish path nội bộ nếu môi trường coi nó nhạy cảm.

### 4.3. Sinh TSV thật bằng `printf`

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/orders.tsv"
printf 'A101\tnorth\tPAID\t120\n' >> "$LAB_DIR/orders.tsv"
printf 'A102\tsouth\tHOLD\t300\n' >> "$LAB_DIR/orders.tsv"
printf 'A103\tnorth\tPAID\t85\n' >> "$LAB_DIR/orders.tsv"
printf 'A104\teast\tPAID\t500\n' >> "$LAB_DIR/orders.tsv"
printf 'A105\teast\tCANCELLED\t900\n' >> "$LAB_DIR/orders.tsv"
printf 'A106\tsouth\tPAID\t120\n' >> "$LAB_DIR/orders.tsv"
printf 'A107\tnorth\tPAID\t100\n' >> "$LAB_DIR/orders.tsv"
printf 'A108\tsouth\tPAID\t5\n' >> "$LAB_DIR/orders.tsv"
```

Dùng `printf '\t'` để ghi đúng tab, không dùng dấu cách thay thế. Đây là fixture ASCII (cũng là UTF-8 hợp lệ). Trong script thật nên kiểm status của toàn quá trình tạo fixture; mẫu trên trình bày dễ đọc để người học thấy từng record.

### 4.4. Kiểm mắt thường không đủ kiểm encoding

`cat` có thể hiển thị tabs như khoảng trắng, hoặc BOM/CRLF khó nhìn. Nếu input thật có BOM, Windows CRLF, multiline fields, duplicate keys hay ký tự Unicode normalization, cần converter/parser được kiểm thử với exact bytes. Trong bài này những biến thể được đưa vào **negative tests** thay vì âm thầm sửa.

## 5. Từ pipeline tối giản đến pipeline kiểm soát lỗi

### 5.1. Bản chỉ lọc, chưa đủ an toàn

```bash
awk 'BEGIN {FS=OFS="\t"}
     NR>1 && $3=="PAID" && ($4+0)>=100 {print $1,$2,$4}' \
  "$LAB_DIR/orders.tsv" | LC_ALL=C sort
```

Nếu input đã hoàn toàn sạch, output là bốn dòng không có header. Nhưng `($4+0)` có thể biến một string không hợp lệ thành số không mong đợi; header, cột và duplicate IDs chưa được kiểm. Vì vậy không dùng bản này cho dữ liệu chưa được xác thực.

### 5.2. Pipeline với Bash `pipefail`

```bash
set -o pipefail

awk 'BEGIN {FS=OFS="\t"}
     NR>1 && $3=="PAID" && ($4+0)>=100 {print $1,$2,$4}' \
  "$LAB_DIR/orders.tsv" | LC_ALL=C sort

status=$?
printf 'pipeline status=%s\n' "$status"
```

Với `pipefail` trong Bash, nếu `awk` hoặc `sort` trả nonzero thì pipeline trả status nonzero của stage thất bại **phải nhất**. Điều đó không kiểm schema, không cho biết tự động stage nào lỗi, và không ngăn file đầu ra bị ghi dở nếu redirect vào file đích trực tiếp.

### 5.3. Không bật `pipefail` trong POSIX `sh` rồi mặc định hoạt động

`set -o pipefail` là khả năng phổ biến của Bash và một số shell khác, không phải quy ước hỗ trợ trên mọi `/bin/sh`. Bài có một lựa chọn **POSIX-style tuần tự** để kiểm từng status mà không phụ thuộc `pipefail`.

### 5.4. Kiểm tra thiếu utility trước pipeline

```bash
for tool in awk sort mktemp mv rm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    printf 'E_DEPENDENCY_MISSING: %s\n' "$tool" >&2
    exit 20
  fi
done
```

Đây là **preflight**, không thay kiểm trạng thái invocation thực. Shell function/alias/shim có thể làm `command -v` trả thành công khác executable kỳ vọng; đường dẫn/chữ ký/nguồn package cần được quản trị ở production.

## 6. Hợp đồng mã thoát của chương trình thực hành

Để caller và CI phân biệt lỗi, ta tự định nghĩa exit status:

| Mã | Ý nghĩa trong script của bài | Hành động |
| ---: | --- | --- |
| 0 | Thành công; đầu ra có header và 0 hoặc nhiều records | Có thể dùng output |
| 2 | Sai cách gọi/sai số arguments | Sửa invocation |
| 20 | Thiếu tool bắt buộc trong `PATH` | Sửa runner/image/setup |
| 21 | Input file trống hoặc header sai | Sửa nguồn dữ liệu |
| 22 | Một hoặc nhiều data records không đạt schema | Sửa dữ liệu |
| 30 | Không đọc được input, đường dẫn không hợp lệ, hoặc input trùng output | Sửa path/quyền |
| 40 | Không tạo/ghi được temp output | Sửa quyền/dung lượng |
| 50 | Stage `sort`/pipeline thất bại theo script-level policy | Kiểm diagnostic của stage |
| 60 | Publish output thất bại | Kiểm output directory/rename |
| 70 | Lỗi cleanup ảnh hưởng kết quả theo chính sách (tùy triển khai) | Kiểm test workspace |

Đây là **mã do bài tự định nghĩa**, không phải hệ mã lỗi chuẩn POSIX. Một số mã như 21/22 trùng mã bên trong `awk` và được phép lan ra theo chủ đích, nhưng cần ưu tiên cách ghi nhận failure category rõ ràng thay vì suy mọi code 22 đều là invalid row ở ứng dụng bất kỳ.

### 6.1. Lưu mã thoát trước khi log

```bash
if some_command; then
  printf 'command succeeded\n'
else
  code=$?
  printf 'command failed with status=%s\n' "$code" >&2
fi
```

Trong nhánh `else`, `$?` là status của điều kiện vừa thất bại. Đừng chen lệnh `printf` trước khi capture; printf sẽ thay status được nhìn thấy.

### 6.2. `if ! command` đảo status

```bash
if ! sh -c 'exit 9'; then
  printf 'status after ! is %s\n' "$?"
fi
```

Trong `then`, `$?` thường là 0 do dấu `!` đã đảo failure thành success. Nếu cần code 9 thật, dùng `if command; then ... else code=$?; ... fi`.

### 6.3. Thao tác phụ sau lỗi cũng có thể làm mất status

Nếu `sort` fail rồi script in “finished”, hoặc cleanup trả 0, job có thể bị báo thành công nếu wrapper dùng status của lệnh cuối. Script hoàn chỉnh sẽ **giữ một exit status chủ đạo** và dùng temp cleanup có kiểm soát.

## 7. Lời giải Bash hoàn chỉnh: `filter-orders.sh`

Đây là **bản thực hành có thể sao chép vào file riêng trong sandbox**. Nó yêu cầu Bash, `awk`, `sort`, `mktemp`, `mv` và `rm` theo triển khai GNU/BSD phổ biến. Mẫu chọn tách rõ các tình huống dữ liệu sai, stage lỗi và publish thất bại; chưa giải quyết mọi vấn đề concurrent writers, crash durability hay untrusted symlink races của hệ sản xuất.

### 7.1. Mã nguồn

```bash
#!/usr/bin/env bash
# filter-orders.sh INPUT.tsv OUTPUT.tsv
# Requires Bash, awk, sort, mktemp, mv, rm.
# Input: UTF-8 without BOM, LF, four tab-delimited columns.
# Success: output is published only after both pipeline stages succeed.

set -u
set -o pipefail

usage() {
  printf 'Usage: %s INPUT.tsv OUTPUT.tsv\n' "$0" >&2
}

die() {
  local code=$1
  shift
  printf '%s\n' "$*" >&2
  exit "$code"
}

if (( $# != 2 )); then
  usage
  exit 2
fi

input=$1
output=$2

# Prevent leading '-' in relative filenames being read as options.
if [[ $input == -* ]]; then input="./$input"; fi
if [[ $output == -* ]]; then output="./$output"; fi

if [[ ! -f $input || ! -r $input ]]; then
  die 30 'E_INPUT: input is missing, not regular, or unreadable'
fi

if [[ -d $output || -L $output ]]; then
  die 30 'E_OUTPUT: output must not be a directory or symlink'
fi

# Refuse a source/destination that resolves to the same existing file.
if [[ $input == "$output" ]]; then
  die 30 'E_PATH: input and output must be different'
fi
if [[ -e $output && $input -ef $output ]]; then
  die 30 'E_PATH: input and output refer to the same file'
fi

for tool in awk sort mktemp mv rm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    die 20 "E_DEPENDENCY_MISSING: $tool"
  fi
done

temp_out=''
temp_err=''

cleanup() {
  local final_status=$?
  trap - EXIT

  if [[ -n $temp_out && -e $temp_out ]]; then
    if ! rm -f -- "$temp_out"; then
      printf 'E_CLEANUP: cannot remove temporary output\n' >&2
      if (( final_status == 0 )); then final_status=70; fi
    fi
  fi
  if [[ -n $temp_err && -e $temp_err ]]; then
    if ! rm -f -- "$temp_err"; then
      printf 'E_CLEANUP: cannot remove diagnostic fixture\n' >&2
      if (( final_status == 0 )); then final_status=70; fi
    fi
  fi
  exit "$final_status"
}
trap cleanup EXIT

# Both temporary files are created next to the destination.
# GNU/BSD mktemp accepts a filename template ending in XXXXXX.
temp_out=$(mktemp "${output}.tmp.XXXXXXXX") ||
  die 40 'E_TEMP: cannot create output staging file'
temp_err=$(mktemp "${output}.err.XXXXXXXX") ||
  die 40 'E_TEMP: cannot create diagnostic staging file'

# The header is written only to the private staging output.
printf 'order_id\tteam\tunits\n' > "$temp_out" ||
  die 40 'E_TEMP: cannot write output header'

# awk validates before selecting; sort orders the selected lines.
# stderr of the awk interpreter is not redirected to stdout.
LC_ALL=C awk -v errors="$temp_err" '
  BEGIN {
    FS = OFS = "\t"
    failed = 0
  }

  function reject(message, code) {
    print message > errors
    failed = code
    exit code
  }

  NR == 1 {
    if ($0 != "order_id\tteam\tstatus\tunits") {
      reject("E_HEADER: expected four-column TSV header", 21)
    }
    next
  }

  {
    if (NF != 4 ||
        $1 !~ /^A[0-9][0-9][0-9]$/ ||
        $2 !~ /^(north|south|east)$/ ||
        $3 !~ /^(PAID|HOLD|CANCELLED)$/ ||
        $4 !~ /^[0-9]+$/ ||
        length($4) > 6) {
      reject("E_ROW: invalid TSV record at line " NR, 22)
    }

    if (seen[$1]++) {
      reject("E_ROW: duplicate order id at line " NR, 22)
    }

    if ($3 == "PAID" && ($4 + 0) >= 100) {
      print $1, $2, $4
    }
  }

  END {
    if (NR == 0 && failed == 0) {
      print "E_HEADER: empty input" > errors
      failed = 21
    }
    if (failed != 0) exit failed
  }
' "$input" | LC_ALL=C sort >> "$temp_out"

# Capture BOTH stage exit codes immediately after the pipeline.
stages=( "${PIPESTATUS[@]}" )
awk_code=${stages[0]}
sort_code=${stages[1]}

if (( awk_code != 0 )); then
  # The diagnostic file contains only fixed error codes and line numbers.
  while IFS= read -r message || [[ -n $message ]]; do
    printf '%s\n' "$message" >&2
  done < "$temp_err"

  printf 'E_AWK: stage exit=%s\n' "$awk_code" >&2
  case $awk_code in
    21|22) exit "$awk_code" ;;
    *)     exit 50 ;;
  esac
fi

if (( sort_code != 0 )); then
  die 50 "E_SORT: stage exit=$sort_code"
fi

# Re-check simple output conditions; do not publish on failed staging.
if [[ ! -s $temp_out ]]; then
  die 40 'E_TEMP: staging output is empty'
fi

# Publish only after validation, filtering and sorting succeeded.
# Same-directory rename is typically atomic on local filesystems.
if mv -f -- "$temp_out" "$output"; then
  temp_out=''
else
  die 60 'E_PUBLISH: cannot replace output'
fi

printf 'OK: filtered report published\n'
exit 0
```

### 7.2. Tại sao không dùng `set -e` ở đây?

Bài cần **cố ý quan sát** status của pipeline rồi phân loại lỗi. `set -e` có ngoại lệ khi nằm trong `if`, `&&`, `||`, functions và substitutions, khiến bài dễ lệ thuộc ngữ cảnh. Chúng ta dùng `set -u` để sớm phát hiện một số expansion biến chưa set, bật `pipefail` nhưng **kiểm hai stage trực tiếp qua `PIPESTATUS`**, rồi trả mã riêng.

### 7.3. Tại sao không log nguyên dòng dữ liệu khi parse lỗi?

Dữ liệu thực có thể chứa thông tin nhạy cảm hoặc dữ liệu không đáng tin, trong đó có control characters. Mẫu chỉ ghi `E_ROW` và số dòng. Muốn debug field cụ thể, thực hiện trong môi trường được phép với cơ chế escape/redact; không tự đẩy bản ghi thô lên CI logs.

### 7.4. Bản này xử lý no-match như thế nào?

Header được ghi trước. `awk` có thể đọc tất cả records hợp lệ nhưng không chọn dòng nào và trả status 0, `sort` cũng trả 0 trên input rỗng; output cuối là **chỉ header**, hợp đồng coi là thành công. Đây không phải lỗi “không có dữ liệu” vì điều kiện no-match đã được định nghĩa trước.

### 7.5. Vì sao kiểm `-ef`, `-L` và `-d` cho output?

- `-ef` trong Bash giúp phát hiện hai tên đang trỏ tới **cùng file tồn tại** (kể cả hardlink theo filesystem semantics).
- `-L` từ chối destination symlink.
- `-d` tránh `mv` có thể chuyển temp **vào một directory** thay vì thay đúng file output.

Các phép kiểm là defense-in-depth, **không giải quyết hoàn toàn TOCTOU**: một tác nhân khác có quyền ghi directory vẫn có thể thay path sau khi check. Production cần quản lý owner/ACL của directory và cơ chế publish atomic thích hợp.

### 7.6. Vì sao temp file phải ở cùng thư mục đích?

Nếu file staging ở một filesystem khác rồi `mv` tới output, `mv` có thể trở thành copy+delete, không bảo đảm atomic replace như rename cùng filesystem. Tạo temp cạnh output giúp tăng khả năng rename cùng filesystem, nhưng không tự đảm bảo crash consistency, đồng bộ nhiều writers hoặc correctness của remote/network filesystem.

### 7.7. Vì sao tạo `temp_err` riêng?

Khi `awk` phát hiện invalid row, diagnostics được ghi vào file tạm thay vì stdout (stdout đang truyền qua `sort`). Nhờ đó code không làm ô nhiễm bản ghi đầu ra. Các lỗi do bản thân `awk`/runtime phát ra trên stderr vẫn hiển thị ở luồng chẩn đoán.

### 7.8. Mã thoát nào được ưu tiên?

Nếu `awk` trả nonzero, script kiểm `awk_code` trước và trả `21`/`22` nếu đó là lỗi schema; các lỗi `awk` khác được ánh xạ thành `50`. Nếu `awk` thành công nhưng `sort` fail, script trả `50`. Khi cả hai fail, báo lỗi `awk` làm nguyên nhân chính của job; log stage thứ hai có thể được mở rộng trong production nếu cần chẩn đoán đầy đủ.

### 7.9. Không in thư mục/file path nhạy cảm ra lỗi chung

Các thông báo ví dụ nêu error IDs, không in raw input/output path. Khi cần xác định file nào, có thể ghi một path đã được escape/redact vào log chỉ cho chủ sở hữu job xem, không gộp credentials hay internal paths vào thông báo công khai.

## 8. Chạy bài trên fixture đã tạo

Sau khi lưu script vào file riêng `"$LAB_DIR/filter-orders.sh"` và kiểm review nội dung, có thể gọi trực tiếp bằng Bash:

```bash
bash "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/orders.tsv" \
  "$LAB_DIR/report.tsv"
```

Không nhất thiết cần execute bit trên file script vì gọi trực tiếp qua `bash`, nhưng cần **quyền đọc** script và interpreter Bash. Nếu muốn chạy `./filter-orders.sh` theo shebang, cần execute permission và bytes của shebang/LF đúng.

### 8.1. Output giả định

```text
OK: filtered report published
```

File `report.tsv` chứa header và bốn dòng như bảng mục 2.3, mỗi cột phân cách tab.

### 8.2. Tạo expected-output đúng bytes

```bash
printf 'order_id\tteam\tunits\n' > "$LAB_DIR/expected.tsv"
printf 'A101\tnorth\t120\n' >> "$LAB_DIR/expected.tsv"
printf 'A104\teast\t500\n' >> "$LAB_DIR/expected.tsv"
printf 'A106\tsouth\t120\n' >> "$LAB_DIR/expected.tsv"
printf 'A107\tnorth\t100\n' >> "$LAB_DIR/expected.tsv"
```

### 8.3. So sánh file thay vì chỉ nhìn terminal

```bash
if cmp -s "$LAB_DIR/report.tsv" "$LAB_DIR/expected.tsv"; then
  printf 'PASS: output bytes match expected TSV\n'
else
  printf 'FAIL: output differs from expected\n' >&2
fi
```

`cmp -s` có trên nhiều GNU/BSD/POSIX-like systems, nhưng cần kiểm dependency/platform. Với test này ta đang so **exact bytes**, phù hợp vì đầu vào và đầu ra được chốt LF/tab/ASCII. Với dữ liệu thực có Unicode normalization hoặc timestamp variability, hãy định nghĩa cách so sánh theo nghiệp vụ, không normalize tùy tiện làm mất lỗi.

### 8.4. Kiểm mã thoát của script đúng lúc

```bash
if bash "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/orders.tsv" "$LAB_DIR/report.tsv"; then
  printf 'PASS: script exited 0\n'
else
  code=$?
  printf 'FAIL: script exited %s\n' "$code" >&2
fi
```

Đây là phép thử success path, không thay file equality test. Command có thể trả 0 nhưng output sai; vì thế hai assertion được dùng cùng nhau.

## 9. Test no-match: thành công với chỉ header

Tạo input không có bản ghi nào đạt điều kiện nhưng **mọi record vẫn đúng schema**:

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/no-match.tsv"
printf 'A201\tnorth\tHOLD\t800\n' >> "$LAB_DIR/no-match.tsv"
printf 'A202\tsouth\tPAID\t99\n' >> "$LAB_DIR/no-match.tsv"
```

Chạy:

```bash
bash "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/no-match.tsv" \
  "$LAB_DIR/no-match-report.tsv"
```

Kỳ vọng: exit `0`, file chỉ chứa `order_id<TAB>team<TAB>units` và newline. Đây là test chống nhầm “không có kết quả lọc” thành lỗi hệ thống.

### 9.1. Vì sao không dùng `grep ... || true`?

Nếu lọc bằng `grep`, code `1` có thể chỉ là no-match; nhiều script viết `grep ... || true` và vô tình che **cả** các lỗi bất ngờ. Với `awk`, ta định nghĩa việc không chọn record là success và trả nonzero riêng khi schema sai; không cần bỏ qua một cách vô điều kiện.

## 10. Test header sai và input rỗng

### 10.1. Header sai

```bash
printf 'id\tteam\tstatus\tunits\n' > "$LAB_DIR/bad-header.tsv"
printf 'A301\tnorth\tPAID\t120\n' >> "$LAB_DIR/bad-header.tsv"
```

Khi gọi script với file này, kỳ vọng:

- Thông báo có `E_HEADER`.
- Exit `21`.
- File output mới **không được publish**.
- Nếu output tồn tại từ trước, nội dung cũ **không bị thay**.

### 10.2. File trống

```bash
: > "$LAB_DIR/empty.tsv"
```

`awk` có `NR==0` lúc kết thúc; theo code bài, header thiếu là lỗi `21`. Test phải xác minh script không trả 0 chỉ vì `sort` trên input rỗng thành công.

### 10.3. Không tạo output trực tiếp trước khi test lỗi

Một test kiểm `bad-header.tsv` mà đặt output là tên report production có thể gây tác động không cần thiết. Chọn output trong `LAB_DIR` và ghi sentinel cũ để xác minh chính sách “không làm thay file khi lỗi”.

## 11. Test record không hợp lệ và lỗi xuất hiện sau dòng đã lọc

Tạo file có một record hợp lệ **trước** record lỗi:

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/bad-row.tsv"
printf 'A401\tnorth\tPAID\t150\n' >> "$LAB_DIR/bad-row.tsv"
printf 'A402\tsouth\tPAID\tnot-a-number\n' >> "$LAB_DIR/bad-row.tsv"
```

Điểm cần quan sát: `awk` đã có thể gửi dòng `A401...` qua pipe trước khi gặp dòng A402 sai. `sort` vẫn có thể tạo staging output từ một phần dữ liệu. **Nhờ không publish trước và đọc status `awk_code`**, script phải trả `22` và hủy staging output.

### 11.1. Duplicate key cũng là lỗi

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/duplicate.tsv"
printf 'A501\tnorth\tPAID\t120\n' >> "$LAB_DIR/duplicate.tsv"
printf 'A501\teast\tHOLD\t220\n' >> "$LAB_DIR/duplicate.tsv"
```

Hợp đồng không cho phép order_id trùng kể cả một record sẽ bị lọc bỏ. Vì vậy `seen[$1]++` chạy trên **mọi dòng dữ liệu hợp lệ**, không chỉ trên `PAID`.

### 11.2. Kiểm giá trị units không gây numeric coercion âm thầm

`-2`, `12x`, `NaN`, field rỗng và string chỉ có spaces đều không match `^[0-9]+$`. Một số cách viết `($4 + 0) >= 100` trên chuỗi chưa validate có thể che lỗi nguồn dữ liệu; ở đây phải validate trước khi tính numeric.

### 11.3. Quá dài/ngoài range

`units` chỉ cho tối đa sáu chữ số, giúp test xác định phạm vi giá trị và tránh trường hợp numeric lớn bị biểu diễn sai theo AWK number type. Nếu requirement thay đổi sang số rất lớn hoặc decimal currency, dùng parser/kiểu dữ liệu phù hợp thay vì cứ tăng giới hạn string.

## 12. Test giữ nguyên output cũ khi filter lỗi

Trước khi chạy bad-row test, tạo một file report sentinel **chỉ trong sandbox**:

```bash
printf 'OLD_VALID_REPORT\n' > "$LAB_DIR/preserve.tsv"
```

Gọi script với bad-row input:

```bash
if bash "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/bad-row.tsv" "$LAB_DIR/preserve.tsv"; then
  printf 'FAIL: expected validation error\n' >&2
else
  code=$?
  if [[ $code -eq 22 ]]; then
    printf 'PASS: validation failed with code 22\n'
  else
    printf 'FAIL: expected 22, observed %s\n' "$code" >&2
  fi
fi
```

Kiểm nội dung file vẫn chính xác là sentinel:

```bash
if [[ $(<"$LAB_DIR/preserve.tsv") == OLD_VALID_REPORT ]]; then
  printf 'PASS: previous output preserved\n'
else
  printf 'FAIL: previous output changed\n' >&2
fi
```

`$(<file)` là Bash-specific convenience, không là POSIX `sh`. Command substitution bỏ trailing newline, nên phép so trên chỉ xác nhận nội dung logic của sentinel; nếu cần exact bytes, dùng `cmp` với expected fixture riêng.

### 12.1. Vì sao đây là test trọng tâm?

Một script chỉ dùng `awk ... | sort > output` thường truncate output **ngay khi command bắt đầu**. Nếu `awk` fail sau nhiều dòng, người sử dụng có thể nhận một report thiếu records nhưng không nhận thông báo rõ. Staging + status check là ranh giới **giữa dữ liệu tạm và kết quả được công bố**.

## 13. Test thiếu công cụ trong một process-scoped `PATH`

Để tạo lỗi **lookup thật** mà không xóa `awk` hoặc `sort` khỏi máy, chuẩn bị một directory trống trong sandbox và chạy script bằng **Bash executable tường minh**, chỉ thay PATH của invocation đó.

### 13.1. Cách làm

```bash
# Mọi thư mục thuộc LAB_DIR, không sửa PATH toàn máy.
mkdir -p "$LAB_DIR/empty-bin"

# Bash có biến $BASH, thường trỏ đến Bash executable hiện tại.
if PATH="$LAB_DIR/empty-bin" "$BASH" \
     "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/orders.tsv" "$LAB_DIR/missing-tool-output.tsv"; then
  printf 'FAIL: expected a missing-tool failure\n' >&2
else
  code=$?
  if [[ $code -eq 20 ]]; then
    printf 'PASS: missing dependency detected (exit 20)\n'
  else
    printf 'FAIL: expected 20, got %s\n' "$code" >&2
  fi
fi
```

**Giải thích:** Trong **child Bash** chạy script, `command -v awk` không tìm được vì PATH của child chỉ chứa directory trống. Process cha vẫn giữ PATH bình thường, nên thao tác lab không làm hỏng terminal hoặc các ứng dụng khác.

### 13.2. Preconditions và giới hạn

- Kiểm tra `"$BASH"` thực sự là path tới Bash executable đáng tin cậy trong môi trường hiện tại.
- `LAB_DIR/empty-bin` phải trống và không writable bởi người khác trong thời gian test.
- Script gọi `awk` đầu tiên trong danh sách dependency, nên dự kiến lỗi `E_DEPENDENCY_MISSING: awk`.
- Nếu Bash executable không thể launch với PATH hạn chế do runtime khác hoặc loader dependency, test cần được phân loại là **harness/precondition failure**, không được đánh dấu pass sai.
- Test này không chứng minh **cài hay chưa cài** `awk` trên host; chỉ chứng minh thiếu tên tool trong lookup của process đích.

### 13.3. Xác minh không xuất bản kết quả

Trước khi test, file `missing-tool-output.tsv` không nên tồn tại; sau khi script trả 20, nó vẫn phải không tồn tại. Nếu bạn muốn kiểm output cũ được giữ, tạo sentinel riêng rồi chạy lại để so exact bytes.

### 13.4. Không dùng tên tool giả nhưng đã tồn tại

Một tên kỳ lạ như `__missing_tool_123__` có thể đã được alias/function/shim nào đó đăng ký. Khi test missing dependency, phải **kiểm soát môi trường lookup** hoặc xác minh preconditions, không dựa duy nhất vào tên “trông không tồn tại”.

## 14. Test stage `sort` thất bại bằng một stub riêng

Để kiểm branch `sort_code != 0`, tạo một fake executable `sort` **chỉ trong directory riêng của lab**. Đây là mô phỏng có kiểm soát; không đặt `sort` giả vào PATH persistent của hệ thống.

### 14.1. Tạo stub

```bash
mkdir -p "$LAB_DIR/stub-bin"

printf '#!/bin/sh\nprintf "E_TEST_SORT\\n" >&2\nexit 9\n' \
  > "$LAB_DIR/stub-bin/sort"

chmod 700 "$LAB_DIR/stub-bin/sort"
```

Chú ý: Đoạn `printf` trên sử dụng `\\n` **trong chuỗi shell escape** nhằm đưa `\n` vào mã stub; nếu sao chép/ghi qua công cụ khác cần xem bytes thực. Bạn cũng có thể lưu stub như một file script hai dòng bằng editor trong sandbox.

### 14.2. Chạy wrapper với PATH chỉ thay cho child

```bash
printf 'OLD_REPORT\n' > "$LAB_DIR/sort-failure-output.tsv"

if PATH="$LAB_DIR/stub-bin:$PATH" "$BASH" \
     "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/orders.tsv" "$LAB_DIR/sort-failure-output.tsv"; then
  printf 'FAIL: expected sort failure\n' >&2
else
  code=$?
  if [[ $code -eq 50 ]]; then
    printf 'PASS: sort failure propagated as 50\n'
  else
    printf 'FAIL: expected 50, got %s\n' "$code" >&2
  fi
fi
```

Kỳ vọng: wrapper vẫn tìm `awk` và `mktemp` thật từ phần PATH gốc, nhưng chọn stub `sort` trước. Stub trả `9`; `PIPESTATUS` có thể cho `awk_code=0`, `sort_code=9`; script ánh xạ thành `50` và không publish staging output.

### 14.3. Nếu xuất hiện broken pipe

Khi stage cuối thoát sớm, stage đầu đôi khi có thể nhận SIGPIPE nếu đang tiếp tục ghi nhiều dữ liệu. Trường hợp đó cả hai stage có thể nonzero. Script mẫu ưu tiên lỗi `awk`; nếu không phải `21`/`22` thì cũng ánh xạ thành `50`. Điều cần assert ở đây là **pipeline bị từ chối** và output cũ giữ nguyên, không đòi cứng mọi stage luôn có một code cố định trong mọi kích thước input.

### 14.4. Không dùng tên `sort` giả bên ngoài lab

Trước khi chạy thao tác thật, hãy bảo đảm PATH injection chỉ dành cho child process như trong ví dụ. Không thêm `$LAB_DIR/stub-bin` vào `~/.bashrc`, `/etc/profile`, Windows User PATH hoặc CI runner shared environment.

## 15. Thử nghiệm trực tiếp `PIPESTATUS` và `pipefail`

### 15.1. Pipeline có ba process, hai process lỗi

```bash
set -o pipefail

sh -c 'exit 3' | sh -c 'exit 5' | cat
codes=( "${PIPESTATUS[@]}" )

printf 'stage 1=%s, stage 2=%s, stage 3=%s\n' \
  "${codes[0]}" "${codes[1]}" "${codes[2]}"
```

Kết quả điển hình là `3, 5, 0`. Vì hai stage lỗi, `pipefail` làm **pipeline exit status là 5** (lỗi nonzero phải nhất). Nhưng khi đã gọi `printf`, chính `PIPESTATUS` của shell có thể thay, nên phải **copy array ngay lập tức** như code.

### 15.2. Vì sao không lưu `$?` trước rồi mới đọc `PIPESTATUS`?

```bash
# Anti-pattern:
# false | true
# overall=$?
# stages=( "${PIPESTATUS[@]}" )
```

Assignment `overall=$?` đã là một simple command và có thể reset `PIPESTATUS`. Nếu cần cả hai, hãy **copy nguyên array trước**, rồi tính overall theo quy tắc Bash `pipefail` hoặc log từ stage codes.

### 15.3. Tính overall từ array đã lưu

```bash
codes=( 3 5 0 )
overall=0
for code in "${codes[@]}"; do
  if (( code != 0 )); then
    overall=$code
  fi
done
printf 'rightmost nonzero status=%s\n' "$overall"
```

Nếu lặp trái sang phải và ghi đè `overall` mỗi lần gặp nonzero, kết quả là status của stage nonzero phải nhất. Đây là minh họa logic Bash `pipefail`; trong ứng dụng cần lưu thêm **stage name** để biết nguồn lỗi.

### 15.4. Lưu array không được thêm logging ở giữa

Ngay cả một lệnh `:` (no-op), `echo` hoặc một assignment cũng có thể làm thông tin pipeline cũ mất đi. Hãy đặt `codes=( "${PIPESTATUS[@]}" )` ở **dòng đầu tiên sau pipeline**.

## 16. Thử nghiệm khi `awk` lỗi nhưng `sort` thành công

Một file bad-header hoặc bad-row làm `awk` trả nonzero. `sort` vẫn có thể nhận zero records hoặc một phần records rồi trả 0.

```bash
set -o pipefail

LC_ALL=C awk 'BEGIN {exit 22}' | LC_ALL=C sort
codes=( "${PIPESTATUS[@]}" )

printf 'awk=%s sort=%s\n' "${codes[0]}" "${codes[1]}"
```

Ở một môi trường Bash có `awk`/`sort` hỗ trợ, kỳ vọng `awk=22, sort=0`. Không có `pipefail`, `$?` của pipeline có thể bằng 0. Đây chính là lý do script cần chặn việc publish kết quả sau khi validate thất bại.

### 16.1. Một stage trả lỗi nhưng vẫn có stdout hợp lệ một phần

Ví dụ `awk` có thể in record A101 rồi gặp dòng A402 sai. Nếu downstream chỉ đọc stdout và bỏ qua status, report có thể trông hợp lý nhưng **không đầy đủ**. Kiểm tra stage status là bắt buộc khi dữ liệu có thể bị xử lý một phần.

### 16.2. Một stage trả 0 nhưng output vẫn sai

Stage `sort` có thể trả 0 trên dữ liệu chưa đúng schema vì nó chỉ sắp xếp chuỗi. Do đó phải kiểm schema ở upstream và có test exact expected output sau cùng; `pipefail` không phải công cụ xác thực dữ liệu.

## 17. Checklist nhỏ cho mỗi lần chạy test thủ công

Trước khi chuyển sang hướng dẫn POSIX `sh`, dùng chuỗi thao tác kiểm chứng:

1. **Bắt đầu từ fixture riêng:** Không dùng file customer/production.
2. **Ghi expected status:** Success 0, missing tool 20, bad header 21, bad row 22, sort failure 50.
3. **Ghi expected stdout/stderr:** Script success log trên stdout; error identifier trên stderr; dữ liệu báo cáo trong file output.
4. **Kiểm output không bị ghi dở:** Tạo sentinel cũ và so trước/sau negative case.
5. **Quan sát cleanup:** Các file `.tmp.XXXXXXXX` và `.err.XXXXXXXX` do script tạo phải được dọn theo policy khi exit bình thường.
6. **Khôi phục môi trường test:** Không để PATH giả ảnh hưởng command khác; dùng process-scoped assignments như các ví dụ.
7. **Xác minh CI harness:** Test dự kiến script fail **phải làm harness PASS** khi nhận đúng code, không làm toàn test suite đỏ sai.
8. **Ghi nguyên nhân thật:** Nếu script báo code khác dự kiến, không chỉnh test cho qua; xác định lại precondition, shell, runtime hoặc quyền file.

Các bước này biến việc “thấy một câu lỗi” thành **kiểm thử có đầu vào, hành vi và hậu điều kiện xác định**.

## 18. Khi chỉ có POSIX `sh`: tách stage và kiểm status tuần tự

POSIX `sh` truyền thống không bắt buộc hỗ trợ `pipefail` hay Bash `PIPESTATUS`. Một giải pháp dễ hiểu là chạy **mỗi stage thành một command riêng**, ghi ra temporary file do test sở hữu, kiểm status ngay, rồi mới chạy stage tiếp theo.

### 18.1. Cấu trúc

```text
INPUT.tsv
    |
    v
awk validate+filter -> temp_raw (kiểm awk exit)
    |
    v
sort temp_raw -> temp_sorted (kiểm sort exit)
    |
    v
printf header -> temp_final (kiểm ghi header)
    |
    v
cat temp_sorted >> temp_final (kiểm append)
    |
    v
mv temp_final OUTPUT (chỉ khi tất cả PASS)
```

Cấu trúc này không còn là **pipeline trực tiếp bằng ký tự `|`** giữa `awk` và `sort`, nhưng vẫn là **pipeline xử lý dữ liệu** theo các stage độc lập. Nó minh họa một tradeoff: thêm temporary storage và I/O để lấy status rõ ràng trong shell không có `pipefail`.

### 18.2. Phiên bản POSIX-shell-style

Mẫu dùng cú pháp `sh` phổ biến, kết hợp `awk`/`sort`/`cat`/`mv` kiểu POSIX và `mktemp` như **dependency ngoài POSIX** cần kiểm tra trên platform. Chỉ dùng trong sandbox có directory quyền ghi được kiểm soát.

```sh
#!/bin/sh
# filter-orders-portable.sh INPUT.tsv OUTPUT.tsv

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s INPUT.tsv OUTPUT.tsv\n' "$0" >&2
    exit 2
fi

input=$1
output=$2

# Make relative names beginning with '-' safe for ordinary utilities.
case $input in -*) input="./$input" ;; esac
case $output in -*) output="./$output" ;; esac

if [ ! -f "$input" ] || [ ! -r "$input" ]; then
    printf 'E_INPUT: not a readable regular file\n' >&2
    exit 30
fi

if [ -d "$output" ] || [ -L "$output" ]; then
    printf 'E_OUTPUT: directory or symlink is not allowed\n' >&2
    exit 30
fi

if [ "$input" = "$output" ]; then
    printf 'E_PATH: same input and output name\n' >&2
    exit 30
fi

for dependency in awk sort mktemp mv rm cat; do
    if ! command -v "$dependency" >/dev/null 2>&1; then
        printf 'E_DEPENDENCY_MISSING: %s\n' "$dependency" >&2
        exit 20
    fi
done

raw=''
sorted=''
final=''
errors=''

cleanup() {
    saved_status=$?
    trap - 0
    [ -z "$raw" ] || rm -f "$raw"
    [ -z "$sorted" ] || rm -f "$sorted"
    [ -z "$final" ] || rm -f "$final"
    [ -z "$errors" ] || rm -f "$errors"
    exit "$saved_status"
}
trap 'cleanup' 0

raw=$(mktemp "${output}.raw.XXXXXXXX") || exit 40
sorted=$(mktemp "${output}.sorted.XXXXXXXX") || exit 40
final=$(mktemp "${output}.final.XXXXXXXX") || exit 40
errors=$(mktemp "${output}.errors.XXXXXXXX") || exit 40

LC_ALL=C awk -v errors="$errors" '
  BEGIN { FS=OFS="\t"; failed=0 }

  function reject(message, code) {
    print message > errors
    failed=code
    exit code
  }

  NR == 1 {
    if ($0 != "order_id\tteam\tstatus\tunits")
      reject("E_HEADER: invalid header", 21)
    next
  }

  {
    if (NF!=4 ||
        $1 !~ /^A[0-9][0-9][0-9]$/ ||
        $2 !~ /^(north|south|east)$/ ||
        $3 !~ /^(PAID|HOLD|CANCELLED)$/ ||
        $4 !~ /^[0-9]+$/ || length($4)>6)
      reject("E_ROW: invalid row at line " NR, 22)

    if (seen[$1]++)
      reject("E_ROW: duplicate id at line " NR, 22)

    if ($3=="PAID" && ($4+0)>=100)
      print $1,$2,$4
  }

  END {
    if (NR==0 && failed==0) {
      print "E_HEADER: empty input" > errors
      failed=21
    }
    if (failed!=0) exit failed
  }
' "$input" > "$raw"
awk_status=$?

if [ "$awk_status" -ne 0 ]; then
    while IFS= read -r message || [ -n "$message" ]; do
        printf '%s\n' "$message" >&2
    done < "$errors"

    case $awk_status in
        21|22) exit "$awk_status" ;;
        *) printf 'E_AWK: failed\n' >&2; exit 50 ;;
    esac
fi

if ! LC_ALL=C sort "$raw" > "$sorted"; then
    printf 'E_SORT: failed\n' >&2
    exit 50
fi

printf 'order_id\tteam\tunits\n' > "$final" || exit 40
cat "$sorted" >> "$final" || exit 40

if ! mv -f "$final" "$output"; then
    printf 'E_PUBLISH: failed\n' >&2
    exit 60
fi
final=''
printf 'OK: report published\n'
exit 0
```

### 18.3. Giới hạn portability phải được nói rõ

Mẫu này **không dùng Bash-only syntax**, nhưng toàn bộ workflow không phải “chạy được mọi hệ” chỉ vì dùng `#!/bin/sh`. `mktemp` template syntax, `test -L`, symlink behavior, filesystem semantics và availability của `awk`/`sort` có thể thay đổi. Nếu cần hỗ trợ một POSIX shell/image cụ thể, hãy kiểm trong CI trên chính implementation đó.

### 18.4. Cần kiểm cleanup failure khi đưa vào production

`cleanup` ở mẫu POSIX cố giữ exit code của bước chính, nhưng không phân loại chi tiết lỗi dọn file. Khi cleanup có thể ảnh hưởng an toàn/dung lượng/quyền, production cần thêm error code và log phù hợp. Không dùng `rm -rf` trên path suy diễn từ input chưa tin cậy để “đơn giản hóa”.

### 18.5. So với Bash pipeline version

| Tiêu chí | Bash + `PIPESTATUS` | POSIX-style tuần tự |
| --- | --- | --- |
| Data transport | Pipe giữa `awk` và `sort` | File tạm giữa các stage |
| Quan sát từng stage | `PIPESTATUS` phải copy ngay | Lưu `$?` sau mỗi command |
| Temp disk | Output/diagnostic | Raw/sorted/final/diagnostic |
| Hỗ trợ POSIX `sh` | Không, Bash-specific | Cú pháp chính gần POSIX |
| Dễ thấy lỗi từng stage | Cần giải thích array/status | Rõ theo thứ tự chạy |
| Khả năng xử lý streaming | Tốt hơn cho một số workloads | I/O đĩa bổ sung |
| Phát hành an toàn | Cần staging/publish | Cần staging/publish |
| Kiểm tra no-match | Cả hai chấp nhận | Cả hai chấp nhận |

### 18.6. Không nhất thiết chọn một cách cho mọi hệ

Nếu Bash là dependency được pin, pipeline + `pipefail`/`PIPESTATUS` gọn và phản ánh đúng các stages. Nếu phải chạy `sh` đa implementation, staging tuần tự giúp kiểm từng status mà không lệ thuộc extensions. Nếu schema phức tạp hơn, cân nhắc viết pipeline bằng Python/Rust/Go/.NET với parser và error handling có kiểu rõ.

## 19. Nếu muốn bắt stdout/stderr từng stage riêng

Một pipeline thường chuyển stdout của `awk` vào stdin của `sort`; stderr của từng process theo mặc định vẫn đi tới stderr chung của job. Nếu muốn biết diagnostic đến từ stage nào, có thể:

1. Chạy stages tuần tự với stderr riêng vào temporary files trong sandbox.
2. Cho wrapper của từng stage phát error identifier đã được chuẩn hóa.
3. Ghi structured log với stage name/job ID.
4. Dùng cơ chế process supervisor/test harness hỗ trợ capture streams.

### 19.1. Không nhập stderr vào pipeline data

```sh
# Anti-pattern khi downstream mong TSV:
# awk ... 2>&1 | sort
```

Nếu `awk` viết `E_ROW` lên stderr, `2>&1` làm dòng diagnostic đi vào `sort` như một bản ghi dữ liệu. Kết quả có thể trông như TSV nhưng không còn đúng contract.

### 19.2. File log không phải file báo cáo

Script nên phân luồng: stdout/record data dành cho downstream; stderr/log diagnostics dành cho người vận hành. Nếu report được ghi vào file output, stdout của wrapper chỉ in tóm tắt `OK`/status, không xen output record lẫn cảnh báo.

### 19.3. Cẩn thận khi dùng `tee`

`tee` cho phép nhìn output và ghi file cùng lúc, nhưng làm xuất hiện thêm một stage có thể fail. Nếu stage `tee` fail nhưng `sort` thành công, pipeline status mặc định có thể che lỗi; cần kiểm `pipefail`/`PIPESTATUS` và không dùng tee trực tiếp lên published output nếu mục tiêu là tránh partial data.

### 19.4. Những command chỉ in cảnh báo trên stderr

Một tool có thể exit 0 và in warning. Quyết định warning là fail/skip phải dựa trên **hợp đồng công cụ hoặc sản phẩm**, không chỉ `[ -s stderr.log ]`. Ngược lại, tool exit nonzero với stderr rỗng vẫn phải bị phát hiện.

## 20. Khi pipeline xử lý dữ liệu lớn

### 20.1. `awk` có thể stream, `sort` có thể cần disk

`awk` có thể đọc từng dòng, lọc records và gửi stdout khi có dữ liệu, nhưng `sort` thường cần giữ dữ liệu hoặc dùng external merge/temp files tùy kích thước. Khi có hàng triệu records, kiểm giới hạn disk/temp directory/quota và sort memory policy.

### 20.2. Giới hạn numeric và field size

Lược đồ thực hành giới hạn `units` tối đa 6 chữ số để phép so sánh số đơn giản. Nếu units là decimal, tiền tệ hoặc integer vượt phạm vi tin cậy của AWK/runtime, hãy dùng parser/kiểu dữ liệu phù hợp. Không lén dùng numeric coercion trên input chưa validate.

### 20.3. Không dùng `for line in $(cat file)`

Pattern này phá ranh giới record khi có spaces, tabs, newlines và command substitution. Dùng streaming parser như `awk`, `while IFS= read -r` khi format cho phép hoặc thư viện TSV/CSV/JSON đúng contract.

### 20.4. Duplicate checks tiêu tốn bộ nhớ

`seen[$1]++` giữ các IDs trong associative array. Với dữ liệu cực lớn, đây là chi phí bộ nhớ tăng theo số bản ghi. Có thể thay bằng sort+unique detection hoặc database, nhưng mỗi phương án có error/streaming contract riêng. Không đưa dữ liệu chưa được đánh giá vào production chỉ vì fixture nhỏ chạy tốt.

### 20.5. Multiple writers và output consistency

Hai jobs ghi cùng output path có thể rename qua nhau dù mỗi job có temp riêng. Production nên dùng lock, unique output per run, versioning, compare-and-swap hoặc publish manifest phù hợp; không coi rename đơn lẻ là cơ chế điều phối concurrency hoàn chỉnh.

### 20.6. Điều kiện dừng sớm

Khi `awk` phát hiện lỗi sớm, nó có thể dừng và pipeline còn xử lý dữ liệu đã buffer. Trong test, cần quan sát final statuses và cleanup, không suy tất cả stages dừng cùng lúc tức thì hoặc stderr luôn được sắp xếp đúng thứ tự tương đối với stdout.

## 21. Kiểm tra thiếu tool và lỗi stage là hai loại bài test

| Câu hỏi | Missing dependency test | Stage runtime failure test |
| --- | --- | --- |
| Có tìm được executable? | Không (ở target environment) | Có |
| Có tạo process của tool? | Thường chưa | Có |
| Giá trị exit mong đợi | Guard trả `20` | Wrapper ánh xạ `50` hoặc lỗi schema `21`/`22` |
| Dấu hiệu chính | `E_DEPENDENCY_MISSING` | `E_AWK`/`E_SORT` hoặc `E_ROW` |
| Cách tiêm lỗi | Process-scoped empty PATH | Private stub trả 9 |
| Rủi ro chính | Script tiếp tục dù thiếu validator | Stage fail nhưng downstream trả 0 |
| Hậu điều kiện | Không có publish | Không có publish |
| Khi sửa | Cấu hình image/PATH | Xử lý status/khả năng thực thi/tool contract |

### 21.1. Đừng dùng exit 127 làm bằng chứng duy nhất

Một program có thể **tự exit 127** sau khi chạy thành công tới main, và shell cũng có thể trả 127 khi lookup thất bại. Nếu muốn chứng minh “thiếu tool”, hãy tạo môi trường không resolve được tên và quan sát guard; nếu muốn chứng minh “tool chạy rồi trả lỗi”, dùng stub executable thật với exit code biết trước.

### 21.2. Đừng xóa utility thật để mô phỏng lỗi

Không uninstall `awk`/`sort`/`git` trên runner chung, không `chmod -x` hệ thống và không tự sửa Windows Machine PATH. Test tốt cần **lặp lại được** mà không gây hại cho các công việc khác.

## 22. PowerShell: pipeline object khác pipeline văn bản Bash

Trong PowerShell, các cmdlets như `Import-Csv`, `Where-Object`, `Sort-Object`, `Select-Object`, `Export-Csv` thường truyền **.NET objects** qua pipeline, không phải raw tab-delimited bytes. Đây là điểm mạnh khi xử lý properties có schema, nhưng khác với `awk | sort` trong Bash.

### 22.1. Bản minh họa ngắn bằng object pipeline

```powershell
# Minh họa ý tưởng trên file TSV đã được kiểm tra định dạng:
$rows = Import-Csv -LiteralPath './orders.tsv' -Delimiter "`t"
$selected = $rows |
    Where-Object {
        $_.status -ceq 'PAID' -and [int]$_.units -ge 100
    } |
    Sort-Object -Property order_id |
    Select-Object order_id, team, units
```

Với đoạn mẫu này, phép ép kiểu `[int]$_.units` có thể thất bại hoặc chuyển đổi khác ý định nếu input chứa dữ liệu sai. Vì vậy **không dùng như validator production**. `Export-Csv -Delimiter "`t"` có thể quote fields và khác encoding/newlines giữa PowerShell versions, nên không mặc nhiên tạo **cùng exact bytes** như báo cáo AWK. Nếu cần byte-level contract, phải có writer được cấu hình rõ.

### 22.2. `$?` không thay `$LASTEXITCODE`

- `$?` là Boolean success indicator trong PowerShell theo ngữ cảnh command/pipeline.
- `$LASTEXITCODE` là native executable exit code gần nhất theo PowerShell semantics.
- Cmdlet non-terminating errors có thể không trở thành terminating exceptions nếu không dùng `-ErrorAction Stop` hoặc cơ chế phù hợp.
- PowerShell 7.x có các thiết lập liên quan native command errors; không suy behavior PowerShell 7.x giống Windows PowerShell 5.1.

### 22.3. Ví dụ bắt mã thoát native ngay sau lệnh

```powershell
# Trên Windows với ComSpec đã được xác minh:
& $env:ComSpec /D /C 'exit /B 9'
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 9) {
    throw "Expected native exit 9; got $nativeCode"
}
Write-Output 'PASS: native stage failure captured'
```

Đây là test native-process trên Windows, không tương đương xử lý error records của cmdlet `Import-Csv`. Nếu chạy PowerShell trên macOS/Linux, dùng executable phù hợp với OS thay vì giả định `cmd.exe` tồn tại.

### 22.4. `-ErrorAction Stop` cho cmdlets cần thiết

```powershell
try {
    $item = Get-Item -LiteralPath './input.tsv' -ErrorAction Stop
    Write-Output "Input exists: $($item.Name)"
}
catch {
    [Console]::Error.WriteLine('E_INPUT: cannot read required input')
    # Harness/application cần chuyển thành nonzero status theo contract.
}
```

Một lệnh `catch` chỉ in log rồi script tiếp tục có thể khiến job cuối báo success. Cần `throw`, `exit nonzero` hoặc trả error record mà caller xử lý đúng. Không viết `catch { "PASS" }` cho mọi exception trong negative tests, vì nó che cả lỗi test harness.

## 23. Lời giải PowerShell 7+: kiểm tra TSV rồi xuất UTF-8/LF

Đây là phương án **khác về ngôn ngữ nhưng giữ cùng hợp đồng dữ liệu của bài**. Mẫu yêu cầu PowerShell 7+ và **đọc toàn file vào bộ nhớ**; phù hợp fixture nhỏ, không phải streaming solution cho file hàng GB. Nó không gọi native `awk`/`sort`, nên kiểm failure của **.NET I/O và PowerShell logic** thay vì `PIPESTATUS`.

### 23.1. Code `filter-orders.ps1`

```powershell
# Requires PowerShell 7+ for this training implementation.
param(
    [Parameter(Mandatory=$true)][string]$InputPath,
    [Parameter(Mandatory=$true)][string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$status = 0
$tempPath = $null

try {
    $inputFull = [IO.Path]::GetFullPath($InputPath)
    $outputFull = [IO.Path]::GetFullPath($OutputPath)

    if ([StringComparer]::OrdinalIgnoreCase.Equals($inputFull, $outputFull)) {
        throw 'E_PATH: input and output must differ'
    }
    if (-not [IO.File]::Exists($inputFull)) {
        throw 'E_INPUT: input file is missing'
    }
    if ([IO.Directory]::Exists($outputFull)) {
        throw 'E_OUTPUT: destination is a directory'
    }

    # Reject a symbolic-link destination in this controlled lab.
    if ([IO.File]::Exists($outputFull)) {
        $attributes = [IO.File]::GetAttributes($outputFull)
        if (($attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'E_OUTPUT: destination is a symbolic link'
        }
    }

    $bytes = [IO.File]::ReadAllBytes($inputFull)
    if ($bytes.Length -eq 0) {
        throw 'E_HEADER: input is empty'
    }
    if ($bytes.Length -ge 3 -and
        $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and
        $bytes[2] -eq 0xBF) {
        throw 'E_ENCODING: UTF-8 BOM is not allowed'
    }

    $utf8Strict = [Text.UTF8Encoding]::new($false, $true)
    $data = $utf8Strict.GetString($bytes)

    if ($data.Contains("`r") -or -not $data.EndsWith("`n")) {
        throw 'E_FORMAT: require LF lines, ending with LF'
    }

    $lines = $data.Split([char]10)
    $expectedHeader = "order_id`tteam`tstatus`tunits"
    if ($lines[0] -cne $expectedHeader) {
        throw 'E_HEADER: invalid TSV header'
    }

    $seen = [Collections.Generic.HashSet[string]]::new(
        [StringComparer]::Ordinal
    )
    $selected = [Collections.Generic.List[object]]::new()

    # Final Split element is empty because the file ends in LF.
    for ($i = 1; $i -lt ($lines.Length - 1); $i++) {
        $parts = $lines[$i].Split([char]9)
        $lineNumber = $i + 1

        if ($parts.Length -ne 4 -or
            $parts[0] -cnotmatch '^A[0-9][0-9][0-9]$' -or
            $parts[1] -cnotmatch '^(north|south|east)$' -or
            $parts[2] -cnotmatch '^(PAID|HOLD|CANCELLED)$' -or
            $parts[3] -cnotmatch '^[0-9]+$' -or
            $parts[3].Length -gt 6) {
            throw "E_ROW: invalid TSV record at line $lineNumber"
        }

        if (-not $seen.Add($parts[0])) {
            throw "E_ROW: duplicate order id at line $lineNumber"
        }

        $units = [int]::Parse(
            $parts[3],
            [Globalization.CultureInfo]::InvariantCulture
        )

        if ($parts[2] -ceq 'PAID' -and $units -ge 100) {
            $selected.Add([PSCustomObject]@{
                order_id = $parts[0]
                team     = $parts[1]
                units    = $parts[3]
            })
        }
    }

    # IDs are fixed-format ASCII and sort consistently for this lab.
    $sorted = @($selected | Sort-Object -Property order_id)

    $outLines = [Collections.Generic.List[string]]::new()
    $outLines.Add("order_id`tteam`tunits")
    foreach ($record in $sorted) {
        $outLines.Add(
            "$($record.order_id)`t$($record.team)`t$($record.units)"
        )
    }

    $outputText = ($outLines -join "`n") + "`n"
    $parent = [IO.Path]::GetDirectoryName($outputFull)
    if (-not [IO.Directory]::Exists($parent)) {
        throw 'E_OUTPUT: destination directory does not exist'
    }

    # Same-directory, create-new staging file prevents overwrite.
    $tempPath = [IO.Path]::Combine(
        $parent, ('orders-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    )
    $outputBytes = [Text.UTF8Encoding]::new($false).GetBytes($outputText)

    $stream = [IO.File]::Open(
        $tempPath,
        [IO.FileMode]::CreateNew,
        [IO.FileAccess]::Write,
        [IO.FileShare]::None
    )
    try {
        $stream.Write($outputBytes, 0, $outputBytes.Length)
    }
    finally {
        $stream.Dispose()
    }

    if ([IO.File]::Exists($outputFull)) {
        [IO.File]::Replace($tempPath, $outputFull, $null)
    }
    else {
        [IO.File]::Move($tempPath, $outputFull)
    }
    $tempPath = $null

    [Console]::Out.WriteLine('OK: report published')
}
catch {
    [Console]::Error.WriteLine('E_FILTER: ' + $_.Exception.Message)
    $status = 1
}
finally {
    if ($null -ne $tempPath -and [IO.File]::Exists($tempPath)) {
        try {
            [IO.File]::Delete($tempPath)
        }
        catch {
            [Console]::Error.WriteLine('E_CLEANUP: temp removal failed')
            if ($status -eq 0) { $status = 70 }
        }
    }
}

exit $status
```

### 23.2. Khác biệt về mã lỗi

Bản PowerShell dùng exit `1` cho lỗi lọc/IO được catch (và `70` cho cleanup failure sau thành công); nó chưa dùng đầy đủ bảng mã `20`/`21`/`22`/`50` của bản Bash. Nếu muốn CLI contract **thống nhất liên nền tảng**, hãy thiết kế custom exception/error category và map sang exit codes rõ ràng, kèm integration tests trên target OS.

### 23.3. So sánh output ở tầng bytes

Phiên bản này chọn explicit UTF-8 **không BOM** và `\n`; output fixture nhỏ có thể so exact bytes với expected TSV Bash. Nếu chuyển sang `Export-Csv`, output có thể được quote hoặc encoding/newline theo version khác; test phải đổi cách so tương ứng.

### 23.4. Bảo vệ output và tính nguyên tử có giới hạn

`File.Replace` hoặc `File.Move` có behavior phụ thuộc .NET/OS/filesystem và quyền. Trường hợp destination là hardlink, concurrent writer, network filesystem hoặc symlink bị thay do race, mẫu không phải secure publish API universal. Chỉ dùng output directory do ứng dụng quản lý; production cần policies về lock, inode identity, durability và permission.

### 23.5. Vì sao không lấy `$?` sau `Sort-Object` rồi kết luận đã xong?

PowerShell có thể có terminating/non-terminating errors ở các cmdlets trước, hoặc collection không đúng nghiệp vụ. Code dùng exceptions + validation toàn input trước publish, nên có điểm fail rõ hơn. Nếu đưa native executable vào pipeline, cần bổ sung kiểm `$LASTEXITCODE` của process đó theo đúng version.

### 23.6. Giới hạn memory

Bản PowerShell đọc toàn file và tạo collections, nên memory usage tăng theo input size. Bản Bash `awk | sort` có thể stream đầu vào và để `sort` quản lý buffering/external merge. Với file lớn, dùng streaming reader, external sort hoặc database, nhưng giữ error/publish contracts.

## 24. CMD: wrapper điều khiển PowerShell và giữ `ERRORLEVEL`

Windows CMD có `findstr` và `sort.exe` nhưng không thuận tiện cho numeric/schema validation TSV như AWK hay PowerShell objects. Một batch wrapper có thể kiểm tra interpreter, gọi script PowerShell đã review, lưu `ERRORLEVEL` ngay rồi propagate.

### 24.1. Batch wrapper minh họa

```bat
@echo off
setlocal

if "%~2"=="" (
    echo E_USAGE: input and output paths required 1>&2
    exit /B 2
)

where.exe pwsh.exe >nul 2>nul
if errorlevel 1 (
    echo E_DEPENDENCY_MISSING: pwsh.exe 1>&2
    exit /B 20
)

rem Script PowerShell path must be controlled and reviewed.
pwsh.exe -NoProfile -File ".\filter-orders.ps1" "%~1" "%~2"
set "child_code=%ERRORLEVEL%"

if not "%child_code%"=="0" (
    echo E_PIPELINE: PowerShell returned %child_code% 1>&2
    exit /B %child_code%
)

echo OK: wrapper completed
exit /B 0
```

Đoạn này dùng Windows CMD semantics, không áp dụng cho `/bin/sh`. Nó giả định `pwsh.exe` được cài và file `filter-orders.ps1` nằm ở **working directory** mong đợi; production nên dùng script path tuyệt đối/tin cậy theo deployment, không dựa vào cwd.

### 24.2. Vì sao lưu `%ERRORLEVEL%` ngay?

Lệnh `echo`, `where.exe` hoặc command khác có thể thay status. `set "child_code=%ERRORLEVEL%"` nằm **ngay sau `pwsh.exe` và bên ngoài parenthesized block**, tránh CMD percent expansion bị tính trước command.

### 24.3. `if errorlevel 1` không phải “bằng 1”

`if errorlevel N` trong CMD thông thường kiểm status ít nhất N. Nếu cần phân biệt code 20 và 50, capture status rồi so đúng với batch expansion rules. Một environment variable cùng tên `ERRORLEVEL` còn có thể shadow `%ERRORLEVEL%` trong một số trường hợp.

### 24.4. CMD pipeline cũng có thể che lỗi

Trong batch `producer | sort.exe > report.txt`, status nhìn ở cuối không mang đủ status từng stage theo kiểu Bash `PIPESTATUS`. Không chuyển nguyên giải pháp Bash sang CMD; tách stages và kiểm từng command, hoặc dùng PowerShell/.NET có error contract rõ.

### 24.5. Code 9009 không thay test discovery

CMD thường dùng status như `9009` khi command không tìm thấy trong một số ngữ cảnh, nhưng đó không là quy tắc POSIX 127 hay mã universal cho mọi Windows launcher. Test wrapper nên kiểm `where.exe`/API semantics và trả app-defined error identifier.

## 25. Thử PowerShell script trên cùng fixture

### 25.1. Cách gọi

```powershell
# PowerShell 7+; fixture nằm trong sandbox:
& pwsh -NoProfile -File './filter-orders.ps1' `
    './orders.tsv' './report-from-powershell.tsv'
$code = $LASTEXITCODE

if ($code -ne 0) {
    throw "Expected success but got exit $code"
}
```

`& pwsh ...` tạo native child process từ PowerShell parent, nên `$LASTEXITCODE` là phép kiểm quan trọng. Nếu gọi script trực tiếp trong cùng session, error propagation có thể khác; test đúng cách invocation thật của CI/Task Scheduler.

### 25.2. Negative test với header sai

```powershell
& pwsh -NoProfile -File './filter-orders.ps1' `
    './bad-header.tsv' './existing-report.tsv'
$code = $LASTEXITCODE

if ($code -eq 0) {
    throw 'FAIL: bad header unexpectedly accepted'
}
Write-Output "PASS: bad header rejected (exit $code)"
```

Bản PowerShell trả `1` cho lỗi input theo ví dụ, thay vì `21` của Bash. Khi downstream quan tâm loại lỗi, hãy assert stable error ID trong diagnostic channel được kiểm soát, hoặc nâng cấp script để map codes thống nhất.

### 25.3. Không suy PowerShell 5.1 giống 7+

`[Text.UTF8Encoding]::new`, default encodings, `Export-Csv` và native argv/error preferences có khác biệt giữa phiên bản. Nếu Windows PowerShell 5.1 là target, phải viết và test một biến thể tương thích, không gọi code 7+ là portable.

### 25.4. Test zero/one/many output records

PowerShell pipelines có thể tạo 0, 1 hoặc nhiều objects. `@(...)` dùng để giữ array shape trong ví dụ, nhưng cần test no-match, exactly-one-match và many-matches với expected outputs riêng.

### 25.5. Kiểm bytes trên Windows

Nếu fixture được tạo bằng Windows editor, có thể vô tình thành CRLF/BOM. Bản PowerShell cố ý reject input đó, không âm thầm normalize. Dùng fixture generator định nghĩa exact bytes; không suy “nhìn thấy tab đúng” là đủ.

## 26. So sánh Bash, POSIX `sh`, PowerShell và CMD

| Hạng mục | Bash | POSIX `sh` tuần tự | PowerShell 7+ | CMD |
| --- | --- | --- | --- | --- |
| Dữ liệu giữa stages | Byte/text pipe | File tạm | Objects hoặc .NET bytes | Byte/text streams |
| Lọc numeric TSV | `awk` | `awk` | .NET parsing/objects | Thường gọi tool ngoài |
| Sort | `sort` | `sort` | `Sort-Object` | `sort.exe` hoặc tool ngoài |
| Nhận status pipeline | `pipefail`/`PIPESTATUS` | Tách từng invocation | Cmdlet exceptions và native `$LASTEXITCODE` | `ERRORLEVEL` cho command gần nhất |
| Phân biệt stdout/stderr | File descriptors 1/2 | Tương tự | Success/error streams và native streams | Redirection 1/2 |
| Không publish khi lỗi | Temp + status check | Staged files + checks | Temp + exception/status | Wrapper phải propagate |
| Missing tool check | `command -v` | `command -v` | `Get-Command` | `where.exe` |
| Chuẩn hóa encoding | Input contract + locale | Input contract + locale | UTF-8 APIs rõ | Cần thận trọng code page |
| Lỗi dễ gặp | Stage đầu bị che | Quên check status | Non-terminating errors/native exit | Block expansion, sai `ERRORLEVEL` |
| Khả năng chạy mọi OS | Không tự động | Cần kiểm utility/FS | Cần PowerShell/runtime tương ứng | Windows CMD |

### 26.1. Một tên lệnh có thể trỏ công cụ khác

`sort` trên GNU/Linux, macOS, BusyBox, Windows CMD/PowerShell có implementations/options/locale khác nhau. Test chỉ chạy trên laptop không chứng minh script thành công ở container production.

### 26.2. Không bắt buộc output giống exact bytes giữa mọi phiên bản

Nếu contract là “bản ghi và thứ tự đúng”, có thể so bằng parser schema và logical values. Nếu contract là “TSV UTF-8 LF không BOM”, cần so exact bytes hoặc decode strict rồi kiểm line endings/tab như bài.

## 27. Ma trận thử nghiệm cho pipeline

| Test ID | Input / điều kiện | Exit Bash kỳ vọng | Output/hậu điều kiện |
| --- | --- | ---: | --- |
| T01 | File 8 records mẫu | 0 | 4 dòng chọn + header, đúng thứ tự |
| T02 | File không có record nào match | 0 | Chỉ header |
| T03 | File trống hoàn toàn | 21 | Không publish |
| T04 | Header sai một tên cột | 21 | Không publish |
| T05 | Sai số cột | 22 | Không publish |
| T06 | `units` không phải số nguyên | 22 | Không publish |
| T07 | `units` âm hoặc quá dài | 22 | Không publish |
| T08 | Duplicate order_id | 22 | Không publish |
| T09 | Bad record sau một record hợp lệ | 22 | Output cũ giữ nguyên |
| T10 | `awk` không tìm thấy trong child PATH | 20 | Không tạo result |
| T11 | `sort` stub trả exit 9 | 50 | Không thay result cũ |
| T12 | Input thiếu/không đọc được | 30 | Diagnostic rõ |
| T13 | Input và output cùng file/inode | 30 | Input giữ nguyên |
| T14 | Output là directory hoặc symlink | 30 | Không publish |
| T15 | Destination directory không writable | 40 hoặc 60 tùy điểm fail | Không coi success |
| T16 | Ghi temp bị từ chối/đầy disk | 40 hoặc 50 tùy stage | Không publish |
| T17 | Tool trả 0 nhưng tạo dữ liệu sai | Tùy test harness | Test equality/schema phải FAIL |
| T18 | Input CRLF/BOM | 21 hoặc 22 tùy bytes | Không publish |
| T19 | Có đúng một record khớp | 0 | Header + một record |
| T20 | Có hàng nghìn records | 0 nếu trong limits | Đúng sort, không duplicate |
| T21 | Hai jobs ghi cùng path | Cần policy riêng | Không đảm bảo bằng temp rename |
| T22 | Stage crash/timeout | Nonzero/harness timeout | Cleanup và không báo thành công |
| T23 | Chạy `sh` trên Bash-only script | Nonzero | Không được publish |
| T24 | Không có `mktemp` hoặc `mv` | 20 | Fail-fast trước khi xử lý |

### 27.1. Tách test môi trường khỏi test dữ liệu

Bad-row test chỉ có ý nghĩa nếu `awk`/`sort` chạy được trong test environment. Nếu PATH bị thiếu awk, test mong 22 nhưng nhận 20 là **harness precondition failure**, không chứng minh validation code sai.

### 27.2. Permission tests phải chạy dưới identity phù hợp

Một test “directory unwritable” dưới root có thể vẫn ghi thành công do đặc quyền; Windows ACL và `noexec` khác Unix. Dùng disposable environment và user thường với permissions được kiểm soát.

### 27.3. Thay đổi yêu cầu phải thay đổi test contract

Nếu đội sản phẩm đổi điều kiện lọc từ `units>=100` sang `units>=200`, phải sửa expected result, fixtures, error policy và documentation đồng thời. Không “sửa test cho xanh” khi logic đã lệch.

## 28. Cấu trúc test harness có thể tái hiện

```text
test-suite/
  fixtures/
    orders-good.tsv
    orders-no-match.tsv
    orders-bad-header.tsv
    orders-bad-row.tsv
    orders-duplicate.tsv
  expected/
    report-good.tsv
    report-header-only.tsv
  run/
    <private-per-test-directory>
  scripts/
    filter-orders.sh
    filter-orders.ps1
  tests/
    test-success
    test-missing-tool
    test-sort-failure
    test-no-partial-publish
```

Sơ đồ chỉ gợi ý cấu trúc; theo phạm vi nhiệm vụ worker hiện tại, **chỉ tài liệu Markdown được giao được ghi**, không tạo các file/folder minh họa này trong repository thật.

### 28.1. Workspace riêng cho mỗi test

Nếu nhiều CI jobs dùng chung `report.tsv`, tests có thể ghi đè nhau. Dùng private workspace hoặc unique output path per test/job để tránh false pass/fail do contention.

### 28.2. Golden files và exact bytes

Nếu contract cố định UTF-8 LF, tạo expected files bằng generator phù hợp và kiểm bytes. Đừng tự chuyển LF sang CRLF bởi editor mà không cập nhật expected contract.

### 28.3. Harness phải trả status riêng

Khi script được cố ý cho fail code 22, harness phải exit 0 nếu code đúng và output không bị thay; exit nonzero nếu script bất ngờ thành công. Không để một “expected failure” làm cả suite đỏ khi application xử lý đúng.

### 28.4. Dùng assertion tường minh

`set -e` có ngoại lệ trong `if`, `&&`/`||` và functions. Với negative tests, dùng `if script; then fail; else code=$?; assert; fi` để không bỏ lỡ status.

### 28.5. Không assert exact error text bản địa hóa

Utilities có thể in diagnostics khác theo GNU/BSD/locale. Với code tự viết, dùng error identifiers `E_ROW`/`E_SORT`; tránh assert toàn văn thông báo hệ thống khi không cần.

## 29. Tạo assertion harness nhỏ cho CI

Khi test một script **được kỳ vọng thất bại**, bản thân bài test cần trả `0` nếu script xử lý đúng và nonzero nếu xử lý sai. Có thể viết một helper Bash như sau:

```bash
assert_exit() {
  local expected=$1
  shift

  local observed=0
  if "$@"; then
    observed=0
  else
    observed=$?
  fi

  if (( observed != expected )); then
    printf 'FAIL: expected exit %s, got %s\n' \
      "$expected" "$observed" >&2
    return 1
  fi

  printf 'PASS: observed expected exit %s\n' "$expected"
  return 0
}
```

Ví dụ dùng stub `sh -c 'exit N'`, không gây tác động hệ thống:

```bash
assert_exit 0 sh -c 'exit 0'
assert_exit 9 sh -c 'exit 9'
```

### 29.1. Dùng helper với script lab

```bash
assert_exit 0 "$BASH" "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/orders.tsv" "$LAB_DIR/ci-good.tsv"

assert_exit 22 "$BASH" "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/bad-row.tsv" "$LAB_DIR/ci-bad.tsv"
```

Đoạn trên **chỉ assert mã thoát**. Cần bổ sung `cmp`/schema checks và kiểm “không publish” trước khi tuyên bố test hoàn chỉnh.

### 29.2. Helper cần được gọi trong CI sao cho failure không bị che

Nếu sau `assert_exit ...` bạn luôn `echo done` rồi `exit 0`, test suite vẫn có thể báo xanh khi assertion fail. CI harness phải propagate error status từ test helper. Dùng test framework hoặc kiểm explicit exit của từng testcase, không dựa vào log có chữ PASS.

### 29.3. Test data hợp lệ nhưng output sai

Một stub có thể trả `0` mà xuất bất kỳ text. `assert_exit 0` vẫn PASS, nên cần **oracle**: expected bytes, schema, row counts, sorted order và tính đúng đắn của filter. Đây là khác biệt giữa **process success** và **application correctness**.

### 29.4. Test không để lộ dữ liệu

Khi test input chứa secrets trong hệ thật, không in raw command arguments, toàn environment hoặc data rows ra CI logs. Trong bài dùng sentinel và fixture không nhạy cảm để có thể in expected statuses an toàn.

## 30. Thực hành nâng độ khó: thay đổi điều kiện và giữ error policy

Một pipeline đáng tin phải thích nghi khi business rule đổi, nhưng không đánh mất xác thực và lỗi có phân loại.

### 30.1. Thêm ngưỡng lọc qua tham số

Giả sử ngưỡng `100` không cố định mà nhận từ CLI:

```text
filter-orders.sh INPUT.tsv OUTPUT.tsv MIN_UNITS
```

Các yêu cầu mới:

- `MIN_UNITS` phải là số nguyên ASCII không âm trong khoảng được hỗ trợ.
- Nếu tham số thiếu/sai, trả code usage trước khi động tới output.
- Ngưỡng bằng 0 cho phép tất cả đơn `PAID` hợp lệ.
- Giá trị lớn hơn mọi `units` sẽ tạo header-only output hợp lệ.
- Không chèn value tham số trực tiếp vào một đoạn AWK source code.

### 30.2. Truyền tham số vào AWK không dùng `eval`

Sau khi validate CLI input, dùng `-v`:

```bash
# Minh họa thay cho giá trị 100 hardcode:
min_units=200

LC_ALL=C awk -v threshold="$min_units" '
  BEGIN {FS=OFS="\t"}
  NR>1 && $3=="PAID" && ($4+0)>=threshold {
    print $1,$2,$4
  }
' "$LAB_DIR/orders.tsv"
```

Đoạn này minh họa **parameterization** sau khi input đã được xác thực; nó chưa có validation/atomic publish như script đầy đủ ở mục 7. Không đưa untrusted values vào dynamic AWK program string hoặc shell `eval`.

### 30.3. Chuyển sang tổng hợp theo nhóm

Thay yêu cầu record-level bằng thống kê `total_units_by_team` của các đơn `PAID`. Đây là aggregate task, cần xác định:

- Có lọc ngưỡng trước khi sum hay không?
- Thứ tự team output là alphabetical hay ưu tiên business?
- Team không có đơn hợp lệ được in với 0 hay bỏ qua?
- Số có thể tràn theo kiểu của runtime?
- Nếu một record sai schema, có xuất phần tổng hợp đã tính trước không?

Test aggregator nên có expected sums từ fixture và invalid-row case xuất hiện **sau** một số records hợp lệ. Không publish partial sums.

### 30.4. Thêm cảnh báo nhưng không làm sai stdout

Một yêu cầu mới có thể cho phép cảnh báo về record status `HOLD` mà vẫn filter `PAID`. Nếu warning được gửi tới stderr và exit 0 theo contract, test phải chấp nhận, đồng thời xác minh report stdout/file không chứa text warning.

### 30.5. Không chuyển no-match thành lỗi vô cớ

Nếu đơn `PAID` có `units>=200` chỉ còn một record, output có một dòng. Nếu ngưỡng trên 500, output có thể chỉ header; theo hợp đồng hiện tại vẫn là success. Đừng để logic `grep` không match hay array rỗng vô tình kích hoạt `set -e` và biến điều này thành fail.

## 31. Mười hai tình huống đánh giá hiểu pipeline

### Tình huống 1 — Pipeline in bốn dòng nhưng mã thoát stage đầu sai

`awk` viết bốn record rồi trả `22` vì một dòng lỗi ở cuối; `sort` đã in ra bốn dòng đẹp.

**Kết luận:** Output đẹp không chứng minh input hợp lệ. Đọc `awk_code`/pipeline status và hủy staging, không publish.

### Tình huống 2 — `sort` không tồn tại trong PATH của cron

Bash terminal có `sort` nhưng cron runner không tìm thấy.

**Kết luận:** Dependency check phải chạy trong **job process**, không phải terminal developer. Fix PATH/runner/image được quản trị; test missing dependency bằng child-scoped PATH.

### Tình huống 3 — `sort` executable có mặt nhưng trả code 9

Dependency guard pass; command chạy và fail.

**Kết luận:** Không phân loại thành “missing tool”. Stage runtime failure phải trả nonzero, hủy staging và giữ report cũ.

### Tình huống 4 — Thêm `tee report.tsv` vào pipeline

`awk | sort | tee report.tsv` vừa nhìn kết quả vừa ghi published output.

**Kết luận:** `tee` thành một stage có thể fail, đồng thời báo cáo có thể bị ghi một phần trước khi kiểm các stage khác. Dùng staging/publish, capture mọi status; tee không thay transaction semantics.

### Tình huống 5 — Dùng `grep PAID` thay numeric filter

`grep PAID` có thể match một chuỗi nằm ở cột khác hoặc trả false match; không biết `units` có ≥100.

**Kết luận:** Filter theo **schema/field**, không chỉ substring. Dùng parser hiểu record format.

### Tình huống 6 — Dữ liệu CSV có dấu phẩy trong tên khách

Một đồng nghiệp muốn đổi TSV sang CSV nhưng vẫn dùng `awk -F,`.

**Kết luận:** CSV có quoting/multiline rules; delimiter-based split ngây thơ không đủ. Đổi parser và test malformed/escaped fields theo chuẩn CSV.

### Tình huống 7 — File report cũ tồn tại, test bad-row trả 22

Một script phát hiện bad row đúng nhưng đã truncate report cũ trước khi fail.

**Kết luận:** Test vẫn FAIL ở hậu điều kiện. Mã thoát đúng chưa đủ; phải giữ output cũ nguyên vẹn.

### Tình huống 8 — `false | true` trả 0

Stage trái lỗi, stage phải không lỗi.

**Kết luận:** Pipeline status mặc định trong nhiều POSIX shells là stage cuối. Bash `pipefail` hoặc staging tuần tự giúp nhận diện lỗi.

### Tình huống 9 — Test chỉ chụp stderr và không nhìn code

App không in gì lên stderr nhưng return `50`.

**Kết luận:** Đây vẫn là failure. Test cần numeric exit và hậu điều kiện, không chỉ tìm text chứa “error”.

### Tình huống 10 — PowerShell `Sort-Object` thành công nhưng dữ liệu sai

Object output có thứ tự hợp lý nhưng một field `units` đã bị chuyển đổi trước khi validate.

**Kết luận:** Sort thành công không chứng minh filter đúng. Validate schema/typing trước, sau đó compare expected output.

### Tình huống 11 — CMD batch đọc `%ERRORLEVEL%` trong block

Batch chạy lệnh con trong `(...)` rồi in code cũ.

**Kết luận:** CMD percent expansion có thể xảy ra lúc parse block; cấu trúc batch để capture ngoài block hoặc dùng delayed expansion đúng dữ liệu.

### Tình huống 12 — Hai CI jobs cùng ghi một output path

Mỗi job dùng temporary file riêng nhưng lần publish cuối ghi đè kết quả của job trước.

**Kết luận:** Staging + rename không đồng nghĩa concurrency control. Dùng unique output per run, lock hoặc versioned publication theo contract.

## 32. Bài tập thực hành có đáp án (A–T)

Các bài dưới đây dùng **fixture và mã trong bài**, không yêu cầu sửa PATH toàn máy hay xóa/sửa dữ liệu production. Với bài hỏi “chạy thử”, người học có thể mô phỏng trên sandbox và đối chiếu với đáp án. Các output và status được tính theo **hợp đồng Bash của mục 6–7**, trừ khi ghi khác.

### Bài A — Đếm số record được giữ

Từ tám records mẫu, có bao nhiêu đơn giữ lại sau `status=PAID` và `units>=100`?

**Đáp án:** 4, gồm A101, A104, A106 và A107.

### Bài B — Thứ tự các dòng output

Nếu input được đảo thứ tự A107, A104, A101, A106, output có giữ thứ tự đó không?

**Đáp án:** Không; `LC_ALL=C sort` trên dòng bắt đầu bằng `Axxx` sắp tăng dần thành A101, A104, A106, A107.

### Bài C — Ý nghĩa của header

Vì sao không đưa header `order_id\tteam\tunits` qua `sort` chung với data?

**Đáp án:** Header là metadata của output, không phải record nghiệp vụ. Nếu được sort chung, header có thể nằm ở giữa/cuối file. Ghi header vào staging trước rồi chỉ sort records.

### Bài D — Input chỉ có header

File chỉ có dòng `order_id<TAB>team<TAB>status<TAB>units`, không có records. Theo contract, có lỗi không?

**Đáp án:** Không; header hợp lệ và zero records là tập dữ liệu trống hợp lệ, xuất output chỉ header và exit 0.

### Bài E — File trống hoàn toàn

```bash
: > "$LAB_DIR/blank.tsv"
```

Kỳ vọng exit nào?

**Đáp án:** Exit 21, do không có header.

### Bài F — Không có match

Input chỉ gồm `A201 north HOLD 800` và `A202 south PAID 99`, đúng TSV. Kết quả là gì?

**Đáp án:** Exit 0, chỉ header output. Không coi no-match là lỗi.

### Bài G — Sai field count

Một record `A301<TAB>north<TAB>PAID` thiếu `units`.

**Đáp án:** `NF != 4`, lỗi `E_ROW`, exit 22; report không được publish.

### Bài H — Số lượng âm

Input `A302 north PAID -20`.

**Đáp án:** Regex `^[0-9]+$` không chấp nhận dấu trừ, exit 22.

### Bài I — Số lượng không hợp lệ

Input `A303 south PAID 120abc`.

**Đáp án:** Invalid numeric field, exit 22. Không nên ép `$4+0` trước validation vì có thể làm mất thông tin lỗi.

### Bài J — Số lượng vượt phạm vi

Input `A304 east PAID 1234567`.

**Đáp án:** Bảy chữ số vượt giới hạn sáu, exit 22.

### Bài K — Duplicate order ID ở bản ghi bị lọc

Dòng 1 `A305 north PAID 120`, dòng 2 `A305 south HOLD 200`.

**Đáp án:** Exit 22 dù dòng thứ hai không được chọn; duplicate IDs vi phạm **schema của toàn input**.

### Bài L — Units chính xác 100

Record `A306 north PAID 100` có được giữ?

**Đáp án:** Có, vì predicate là `>=100`, không phải `>100`.

### Bài M — Units 099

Record `A307 south PAID 099` có hợp lệ không? Có được giữ không?

**Đáp án:** Hợp lệ theo hợp đồng “chỉ chữ số ASCII, tối đa sáu chữ số” (không cấm leading zeros); numeric value là 99 nên **không giữ**. Nếu sản phẩm muốn cấm leading zeros, phải bổ sung schema/test.

### Bài N — Input CRLF

Tệp có header kết thúc bằng `\r\n` nhưng script mong LF.

**Đáp án:** `awk` thấy `\r` ở cuối header, nên header không trùng expected; exit 21. Quy trình muốn chấp nhận CRLF phải thiết kế normalization/validation riêng, không sửa silently.

### Bài O — Output trùng input

```bash
# Không chạy nếu input là file quan trọng:
# bash filter-orders.sh orders.tsv orders.tsv
```

**Đáp án:** Script phát hiện tên trùng, exit 30 trước khi tạo staging. Nếu hai tên khác nhau cùng inode/hardlink, Bash `-ef` kiểm thêm.

### Bài P — Output là directory

Output argument trỏ vào `LAB_DIR` thay vì file.

**Đáp án:** Script phát hiện `-d` và exit 30, không chuyển temp file vào directory.

### Bài Q — Không tìm thấy `awk`

Chạy script bằng child `PATH` chỉ có directory trống.

**Đáp án:** Dependency guard trả 20; không tạo output mới. Không cần uninstall awk trên host.

### Bài R — `sort` stub trả 9

Bằng private stub-bin trên PATH của **child**, `sort` chạy rồi exit 9.

**Đáp án:** Script trả 50; stderr có `E_SORT`; output cũ giữ nguyên và temporary file được cleanup trong trường hợp thoát bình thường.

### Bài S — Vì sao phải copy `PIPESTATUS` ngay?

Nếu chạy `awk | sort` rồi `printf 'done'` trước `stages=(...)` thì điều gì xảy ra?

**Đáp án:** `PIPESTATUS` có thể đã phản ánh `printf` thay cho pipeline. Copy array ngay sau pipeline, không chen logging/assignment.

### Bài T — `set -o pipefail` không đủ

Một pipeline toàn stage exit 0 nhưng `awk` đã bỏ qua record invalid bằng numeric coercion.

**Đáp án:** Pipefail vẫn báo success. Cần **schema validation và expected-output assertions**, không chỉ check status.

### Bài U — Pipeline stage đầu exit 22, stage cuối exit 0

Không bật `pipefail`, `awk` trả 22, `sort` trả 0.

**Đáp án:** Mã thoát pipeline mặc định ở nhiều POSIX shells là 0 (stage cuối), vì vậy script có thể publish sai. Bash bật `pipefail` hoặc copy `PIPESTATUS`; POSIX sh tuần tự kiểm từng stage.

### Bài V — Cả hai stage đều lỗi

`awk` trả 22, `sort` trả 9; script mẫu ưu tiên lỗi nào?

**Đáp án:** Nó kiểm `awk_code` trước và trả 22, vì invalid input được coi là nguyên nhân gốc theo policy của bài. Production có thể log cả hai stage IDs để phục vụ điều tra.

### Bài W — Bash `if ! pipeline` có làm lộ code gốc không?

**Đáp án:** Không. `!` đảo result của pipeline; `$?` trong nhánh then có thể là 0. Nếu cần code thật, capture bằng cách không đảo hoặc lưu `PIPESTATUS` ngay.

### Bài X — `|| true` sau validator

Script dùng `awk ... | sort ... || true` và cuối cùng trả 0.

**Đáp án:** Có nguy cơ che mọi lỗi và publish partial report. Chỉ bỏ qua **mã cụ thể** khi hợp đồng cho phép; bài này không cho phép bỏ qua schema errors.

### Bài Y — Vì sao không dùng `awk ... | sort > report.tsv` trực tiếp?

**Đáp án:** Shell có thể truncate report đích ngay trước khi biết các stages thành công. Staging output cùng directory, kiểm mọi status rồi mới publish giúp giữ output cũ khi fail.

### Bài Z — File temp và atomic rename

Tạo temp ở filesystem khác rồi `mv` tới đích có chắc atomic không?

**Đáp án:** Không. `mv` có thể chuyển thành copy+delete. Cần cùng filesystem và xem OS/filesystem semantics; còn cần lock và crash durability theo yêu cầu.

### Bài AA — Sort theo locale

Vì sao mẫu dùng `LC_ALL=C sort`?

**Đáp án:** Để có thứ tự deterministic kiểu byte/ASCII trên dữ liệu `Axxx`, không phụ thuộc collation locale người dùng. Nó không phải thứ tự từ điển tiếng Việt.

### Bài AB — Quoting output path có dấu cách

```bash
output="$LAB_DIR/weekly report.tsv"
```

**Đáp án:** Script đặt `"$output"` trong quotes khi đưa cho commands, nên path là một argument. Không quote có thể gây word splitting/pathname expansion.

### Bài AC — Output path bắt đầu bằng dấu trừ

Filename `-report.tsv` có thể bị hiểu là option.

**Đáp án:** Script thêm tiền tố `./` cho relative filenames bắt đầu `-`; đồng thời dùng `--` với các utilities Bash/GNU/BSD hỗ trợ. Không khẳng định `--` là universal cho mọi CLI.

### Bài AD — Bash pipeline và POSIX sh

Có thể chuyển `stages=( "${PIPESTATUS[@]}" )` sang `/bin/sh` không?

**Đáp án:** Không. Bash arrays và `PIPESTATUS` là Bash-specific. Với POSIX sh, dùng stages tuần tự và lưu `$?` riêng.

### Bài AE — PowerShell có cần `PIPESTATUS` để lọc object pipeline?

**Đáp án:** Không có Bash `PIPESTATUS`. PowerShell cần xử lý cmdlet errors, objects/validation và numeric exit của native commands qua `$LASTEXITCODE` nếu có native process.

### Bài AF — `Get-Command` chứng minh native tool chạy được?

**Đáp án:** Không. Nó chủ yếu hỗ trợ command discovery; còn có thể lỗi permission, architecture, runtime dependencies và option incompatibility.

### Bài AG — `$?` và `$LASTEXITCODE` khác gì?

**Đáp án:** Trong PowerShell, `$?` là success Boolean theo rules PowerShell; `$LASTEXITCODE` là native exit code numeric. Không dùng lẫn khi cần kiểm code 9 hay 22.

### Bài AH — CMD `if errorlevel 1` có nghĩa đúng code 1?

**Đáp án:** Không. Nó thường kiểm status lớn hơn hoặc bằng 1; muốn exact-code check phải capture và so với điều kiện cụ thể, chú ý block expansion.

### Bài AI — CMD chạy PowerShell script rồi `echo done`

Nếu batch không capture `%ERRORLEVEL%` trước `echo`/lệnh khác, điều gì có thể xảy ra?

**Đáp án:** Batch có thể đánh mất error status của PowerShell child, làm report CI báo thành công sai. Capture status ngay sau invocation và propagate.

### Bài AJ — Thêm `tee` ở cuối pipeline

`awk | sort | tee report.tsv` có đảm bảo report nguyên vẹn nếu `awk` fail?

**Đáp án:** Không. `tee` có thể ghi published file khi upstream fail. Stage mới cũng có thể báo lỗi; cần staging và kiểm status từng stage.

### Bài AK — Test timeout khác test exit nonzero?

**Đáp án:** Có. Timeout có thể không có completed exit status bình thường; cần deadline/cancellation, xác minh child đã dừng, cleanup và không còn side effects.

### Bài AL — CI test mong exit 22

Nếu child trả 22 đúng kỳ vọng, test harness nên trả status nào?

**Đáp án:** Harness nên trả 0 (PASS), sau khi kiểm report cũ không đổi và diagnostic đúng; child nonzero là dữ kiện test chứ không phải test thất bại.

### Bài AM — Một test chỉ so `$? == 0`

Nó có phát hiện `sort` tạo thứ tự sai nhưng exit 0 không?

**Đáp án:** Không. Phải so expected data, order và exact bytes/schema, không chỉ mã thoát.

### Bài AN — Sửa script xong nên test những gì?

**Đáp án:** Ít nhất success với 4 records, no-match, invalid header, invalid row xuất hiện muộn, duplicate IDs, missing utility, sort failure, prior output preservation và cleanup; sau đó test trên đúng shells/OS/CI runner được hỗ trợ.

## 33. Câu hỏi tự kiểm tra

1. **Pipeline ở đây giải quyết bài toán gì?** Lọc đơn PAID có units≥100, sắp theo order_id, tạo TSV.
2. **Đầu vào dùng định dạng nào?** TSV bốn cột, tab thực, UTF-8 không BOM và LF.
3. **Tại sao không dùng `grep PAID` cho mọi bài toán?** Vì cần field-level filtering và numeric validation.
4. **Tại sao không dùng `awk -F,` để parse CSV chuẩn?** CSV có quoting/escaped/multiline rules.
5. **Header đầu vào cần những cột nào?** order_id, team, status, units.
6. **Output gồm những cột nào?** order_id, team, units.
7. **Có bao nhiêu records fixture được giữ?** Bốn.
8. **Ngưỡng so sánh có bao gồm đúng 100 không?** Có, dùng ≥100.
9. **No-match có được coi là success không?** Có, report chỉ header.
10. **File trống hoàn toàn được xử lý thế nào?** Fail 21 vì không có header.
11. **Input header sai được trả mã gì?** 21 trong Bash script mẫu.
12. **Record sai schema được trả mã gì?** 22 trong Bash script mẫu.
13. **Tại sao duplicate IDs dù không match vẫn bị từ chối?** Vì schema áp trên toàn input.
14. **Một field units "120x" có hợp lệ không?** Không, phải toàn chữ số ASCII.
15. **Số âm có được chấp nhận không?** Không theo hợp đồng bài.
16. **Có giới hạn độ dài units không?** Có, tối đa sáu chữ số.
17. **Tại sao validate trước numeric comparison?** Để không âm thầm coercion dữ liệu sai.
18. **`awk` làm công việc gì?** Kiểm record, filter và chọn columns.
19. **`sort` làm công việc gì?** Sắp xếp text output theo ID.
20. **`LC_ALL=C` hỗ trợ gì?** Collation ổn định theo kiểu byte/ASCII trong dataset.
21. **Trong POSIX pipeline truyền thống, status là gì?** Thường status command cuối.
22. **Bash `pipefail` đổi điều gì?** Pipeline nonzero khi có stage lỗi, theo quy tắc rightmost nonzero.
23. **`PIPESTATUS` là gì?** Bash array trạng thái từng command trong pipeline gần nhất.
24. **Vì sao copy `PIPESTATUS` ngay?** Lệnh tiếp theo có thể thay array.
25. **`PIPESTATUS` có ở POSIX sh không?** Không được tiêu chuẩn POSIX sh bảo đảm.
26. **`if ! tool` có giữ code gốc trong `$?` không?** Không, status đã bị đảo.
27. **`set -e` có thay explicit status assertions không?** Không.
28. **`|| true` có nguy cơ gì?** Che lỗi validation/processing.
29. **Stderr khác stdout trong pipeline ra sao?** Stderr diagnostics không nên hòa vào dữ liệu TSV.
30. **Stderr không rỗng có luôn là failure không?** Không, còn contract warnings.
31. **Status nonzero với stderr rỗng có lỗi không?** Có thể có; phải kiểm status.
32. **Tại sao dùng temporary output?** Giữ output cũ cho tới khi toàn bộ stages thành công.
33. **Tạo temp cùng directory đích giúp gì?** Tăng khả năng rename cùng filesystem.
34. **Rename có luôn bảo đảm crash durability không?** Không.
35. **Rename có xử lý concurrent writers không?** Không.
36. **`mktemp` có là builtin của Bash không?** Không, thường là external utility.
37. **Nếu `mktemp` không tồn tại, mã script là gì?** 20 theo dependency guard.
38. **Nếu `sort` stub exit 9, wrapper trả gì?** 50 theo policy mẫu.
39. **Nếu `awk` gặp bad-row sau vài record, có publish không?** Không.
40. **Vì sao cần so output expected?** Exit 0 không chứng minh đúng dữ liệu.
41. **POSIX-style solution tránh `pipefail` bằng cách nào?** Stages tuần tự qua temporary files và kiểm từng status.
42. **PowerShell có truyền object pipeline không?** Có, với cmdlets như Where-Object/Sort-Object.
43. **PowerShell `$LASTEXITCODE` để làm gì?** Kiểm numeric exit native child.
44. **PowerShell `$?` có thay `$LASTEXITCODE` không?** Không.
45. **CMD `if errorlevel 1` nghĩa chính xác bằng 1 không?** Không, thường ≥1.
46. **Windows PowerShell 5.1 có giống PowerShell 7+ về encoding không?** Không luôn.
47. **Một test expected child failure nên tự trả gì nếu đúng?** Exit 0 của harness.
48. **Tại sao tránh PATH injection toàn máy?** Có thể làm command khác chọn stub và gây side effects.
49. **Bản Bash xử lý filename bắt đầu dấu trừ thế nào?** Prefix `./` cho relative names và quote.
50. **Lỗi launch khác lỗi runtime thế nào?** Tool chưa chạy được so với đã chạy rồi báo nonzero.
51. **Timeout có đồng nghĩa exit code 124 trên mọi platform không?** Không.
52. **Khi nào skip optional preview tool?** Khi contract cho phép và có diagnostic.
53. **Khi nào fail-fast?** Khi thiếu validator hoặc dependency bắt buộc.
54. **Tại sao hạn chế log data gốc?** Có thể chứa dữ liệu nhạy cảm/khó escape.
55. **Khi nào gọi pipeline hoàn thành đúng?** Khi input hợp lệ, từng stage thành công, output đúng schema/order, publish thành công và hậu điều kiện phù hợp.

## 34. Checklist nghiệm thu pipeline lọc dữ liệu

- [ ] Hợp đồng input TSV và output TSV đã rõ?
- [ ] Đã kiểm status của cả awk và sort?
- [ ] Đã kiểm report cũ không bị thay khi lỗi?
- [ ] Đã test thành công với bốn record mẫu và so exact expected output?
- [ ] Đã test no-match chỉ tạo header, exit 0?
- [ ] Đã test file trống và header sai trả 21?
- [ ] Đã test sai số cột, units, duplicate ID trả 22?
- [ ] Đã test bad-row ở cuối không làm publish dữ liệu một phần?
- [ ] Đã test thiếu awk qua PATH riêng của child, không chỉnh PATH toàn máy?
- [ ] Đã test sort stub trả 9 và script báo lỗi stage 50?
- [ ] Đã kiểm temporary file, cleanup và đường dẫn output?
- [ ] Đã tránh redirect thẳng vào published report khi stage chưa được xác thực?
- [ ] Đã kiểm stdout/stderr không lẫn data và diagnostic?
- [ ] Đã định nghĩa behavior khi destination unwritable, timeout hoặc bị hủy?
- [ ] Đã biết POSIX sh không bảo đảm có PIPESTATUS/pipefail?
- [ ] Đã phân biệt PowerShell objects, native exit code và CMD ERRORLEVEL?
- [ ] Đã chạy kiểm thử trong đúng shell/OS/toolchain được hỗ trợ?
- [ ] Test harness có exit 0 khi expected failure xảy ra đúng và nonzero khi assertion sai?
- [ ] Đã ngăn shell tracing/logs tiết lộ secrets và không sử dụng dữ liệu production?
- [ ] Đã xác minh publish, cleanup và hậu điều kiện trước khi công bố thành công?

**Ghi nhớ:** Một pipeline đúng phải **lọc dữ liệu theo schema, giữ status của từng stage, không publish output khi upstream lỗi và có phép thử chứng minh những điều đó**. Bash dùng `pipefail`/`PIPESTATUS`, POSIX `sh` có thể tách stage, PowerShell kiểm error objects và native `$LASTEXITCODE`, CMD lưu `%ERRORLEVEL%` ngay. Đừng chỉ nhìn một dòng `OK` hoặc file đã xuất hiện; hãy so output, mã thoát và hậu điều kiện trên runner thật, với fixtures riêng và không làm hại hệ thống.
