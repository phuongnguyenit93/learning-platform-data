# Vòng lặp theo danh sách phần tử

## 1. Khi nào cần lặp từng phần tử thay vì phân tích một chuỗi?

Một tác vụ quản trị có thể phải xử lý từng đường dẫn, từng tên tiến trình, từng dòng dữ liệu hoặc từng đối tượng kết quả của một cmdlet. Bài toán không chỉ là lặp bao nhiêu lần, mà còn là **giữ chính xác đơn vị dữ liệu được lặp**.

Ví dụ danh sách có bốn giá trị:

```text
1. "báo cáo tháng 12.csv"
2. ""
3. "-draft.txt"
4. "a*b"
```

Giá trị đầu tiên chứa dấu cách, giá trị thứ hai rỗng, giá trị thứ ba bắt đầu bằng dấu gạch ngang và giá trị thứ tư chứa ký tự wildcard. Nếu ghép chúng thành một chuỗi rồi tách lại tại dấu cách, có thể không còn đúng **bốn phần tử**.

Trong Bash, indexed array và việc mở rộng `"${items[@]}"` bảo toàn ranh giới. Trong PowerShell, `foreach` có thể duyệt một mảng giá trị hoặc một tập đối tượng .NET; `ForEach-Object` còn có thể xử lý từng đối tượng của pipeline. Hai hệ sinh thái có cách biểu diễn, mở rộng, điều kiện và luồng dữ liệu **không hoàn toàn giống nhau**.

Bài thuộc chương **Điều kiện và vòng lặp** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, các luồng vào/ra, pipeline và mã thoát; viết script, quản lý tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Kết thúc bài, bạn có thể:**

- Dùng vòng `for` của Bash với mảng, tham số vị trí và glob mà không làm vỡ tên file.
- Phân biệt danh sách **rỗng**, danh sách có **một phần tử rỗng** và danh sách chứa chuỗi nhiều dấu cách.
- Duyệt dữ liệu theo dòng hoặc theo NUL khi nguồn đầu vào không phải mảng.
- Dùng `foreach` và `ForEach-Object` đúng ngữ cảnh trong PowerShell.
- Xử lý đối tượng có thuộc tính, hashtable và kết quả truy vấn hệ thống mà không parse bảng hiển thị.
- Áp dụng `continue`/`break`, xử lý lỗi, kiểm tra kết quả và giới hạn tác dụng phụ.
- Lựa chọn cách lặp dễ kiểm thử trên Bash, POSIX `sh`, Windows PowerShell 5.1 và PowerShell 7+.

## 2. Phân biệt bốn nguồn đầu vào thường gặp

| Nguồn | Hình thức | Ranh giới phần tử do ai xác định? |
|---|---|---|
| **Mảng trong Bash** | `items=('a b' '' 'c')` | Các phần tử khi khởi tạo/thêm mảng |
| **Tham số vị trí POSIX shell** | `"$@"` | Từng đối số đã được caller truyền |
| **Text stream** | Dữ liệu trên stdin hoặc file | Parser đọc dòng, NUL, CSV, JSON… |
| **Tập đối tượng PowerShell** | `@(...)` hoặc cmdlet output | PowerShell pipeline, enumerable và hợp đồng đối tượng |

Đừng nhầm **văn bản được hiển thị thành nhiều từ** với **danh sách có nhiều phần tử**.

```mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B{"Kiểu dữ liệu nguồn?"}
    B -->|"Bash array / argv"| C["for item in quoted array hoặc quoted $@"]
    B -->|"Tên file glob"| D["Glob tạo phần tử; quote khi sử dụng"]
    B -->|"Dòng text"| E["while IFS= read -r"]
    B -->|"NUL-delimited filenames"| F["read -r -d '' trong Bash"]
    B -->|"PowerShell objects"| G["foreach hoặc ForEach-Object"]
    C --> H["Xử lý đúng một phần tử mỗi lần"]
    D --> H
    E --> H
    F --> H
    G --> H
```

Điều kiện và vòng lặp cần được thiết kế trên **định dạng đầu vào thực tế**, không trên hình thức văn bản mà terminal tự trình bày. Danh sách file POSIX có thể chứa LF trong tên; PowerShell object có thể chứa thuộc tính là số hoặc ngày, không phải chuỗi đã tách.

## 3. Bash: khởi tạo mảng và lặp bằng `for ... in`

```bash
items=('báo cáo tháng 12.csv' '' '-draft.txt' 'a*b')

for item in "${items[@]}"; do
  printf 'Phần tử: <%q>\n' "$item"
done
```

Bash sẽ chạy **bốn lần**. `%q` tạo biểu diễn được escape để nhìn rõ dữ liệu có khoảng trắng hoặc ký tự đặc biệt; nó phục vụ debug Bash, không phải định dạng trao đổi chung giữa các shell.

- Dấu `(...)` khi gán tạo indexed array của Bash.
- `"${items[@]}"` mở rộng **mỗi phần tử thành đúng một đối số**.
- `for ... do ... done` lần lượt gán mỗi giá trị cho biến `item`.
- `"$item"` khi gọi `printf` giữ trọn giá trị một phần tử.

Có thể thêm phần tử:

```bash
items=('A' 'B')
items+=('C D')
items+=('')
printf 'Có %s phần tử\n' "${#items[@]}"
```

Kết quả có **4** phần tử. Việc gán `items+=('')` thêm một phần tử rỗng thật sự.

Cú pháp mảng `(...)` là tính năng của Bash, **không phải** cú pháp portable của POSIX `sh`.

## 4. Bốn kiểu mở rộng Bash không thể thay thế cho nhau

| Cú pháp | Ý nghĩa trong vòng lặp |
|---|---|
| `"${items[@]}"` | Một lượt lặp cho mỗi phần tử mảng |
| `"${items[*]}"` | Thường ghép mảng thành **một chuỗi** và một lượt lặp |
| `${items[@]}` không quote | Có nguy cơ word splitting và pathname expansion |
| `"$items"` | Thường chỉ dùng phần tử chỉ số `0` của indexed array |

Ví dụ:

```bash
items=('A B' '' '*.txt')

for x in "${items[@]}"; do
  printf '[%q]\n' "$x"
done
```

Kết quả có ba lượt: `A B`, chuỗi rỗng và `*.txt` literal. Nếu bỏ quote quanh `${items[@]}`, Bash có thể tách `A B` thành hai từ, loại mất phần tử rỗng và mở rộng `*.txt` thành các tên file hiện có.

**Kết luận vận dụng:** với danh sách đã được lưu thành mảng, giữ `"${items[@]}"` từ lúc truyền vào vòng lặp đến lúc gọi chương trình đích. Không ghép mảng thành chuỗi chỉ để tiện in hoặc parse lại.

## 5. Danh sách rỗng khác một phần tử là chuỗi rỗng

```bash
empty=()
one_empty=('')

printf 'Mảng empty có %s phần tử\n' "${#empty[@]}"
printf 'Mảng one_empty có %s phần tử\n' "${#one_empty[@]}"

count=0
for value in "${empty[@]}"; do
  ((count+=1))
done
printf 'Số lượt empty=%s\n' "$count"

count=0
for value in "${one_empty[@]}"; do
  ((count+=1))
done
printf 'Số lượt one_empty=%s\n' "$count"
```

Kết quả: mảng `empty` lặp **0 lượt**; mảng `one_empty` lặp **1 lượt** dù giá trị là chuỗi rỗng.

Không dùng riêng `printf '%s\n' "${empty[@]}"` để kết luận mảng có phần tử hay không. Bash `printf` có thể phát dòng rỗng từ format ngay cả khi không còn đối số dữ liệu; hãy kiểm tra `${#array[@]}` hoặc đếm số lượt lặp.

Trong ứng dụng, input rỗng có thể nghĩa là “không có tác vụ”, còn một phần tử rỗng có thể là dữ liệu không hợp lệ cần báo lỗi. Vòng lặp phải **bảo toàn sự khác biệt** trước khi kiểm tra hợp lệ.

## 6. Bash và POSIX `sh`: vòng lặp qua tham số vị trí `"$@"`

Cả Bash và POSIX `sh` đều hỗ trợ các tham số vị trí. Trong script:

```sh
#!/bin/sh

printf 'Số tham số nhận: %s\n' "$#"

index=1
for argument in "$@"; do
  printf 'Argument %s = <%s>\n' "$index" "$argument"
  index=$((index + 1))
done
```

Nếu gọi `script.sh 'file có khoảng trắng' '' '-draft'`, vòng lặp có **3 lượt**, gồm một đối số rỗng. `$#` cho biết số tham số; `$1`, `$2`, … là từng tham số vị trí.

Trong POSIX shell, `for argument` (không viết `in ...`) cũng có thể duyệt các tham số vị trí, nhưng viết `for argument in "$@"` rõ ràng và ít gây nhầm hơn.

**Không thay `"$@"` bằng `"$*"`:** `"$*"` gộp tất cả tham số thành một từ theo quy tắc `IFS`. Nếu nhiệm vụ là gọi một tool cho từng file đã được caller truyền, `"$@"` là hình thức tự nhiên nhất.

### Dùng `set --` để thử mà không thay tham số shell hiện hành

```sh
(
  set -- 'a b' '' '-x'
  printf 'argc=%s\n' "$#"
  for x in "$@"; do
    printf 'item=<%s>\n' "$x"
  done
)
```

Subshell `(...)` giữ thay đổi tham số vị trí trong phạm vi thử nghiệm. Cách này portable hơn indexed array của Bash khi cần script tương thích `/bin/sh`.

## 7. Vòng lặp không thay thế việc kiểm tra dữ liệu hợp lệ

Bảo toàn một phần tử không có nghĩa phần tử đó hợp lệ. Ví dụ:

```bash
paths=('báo cáo.txt' '' '-n')

for path in "${paths[@]}"; do
  if [[ -z $path ]]; then
    printf 'Bỏ qua tên file rỗng\n' >&2
    continue
  fi

  printf 'Đã nhận tên: <%q>\n' "$path"
done
```

Ở đây `-z` kiểm tra chuỗi rỗng; `continue` bỏ qua phần còn lại của lượt hiện tại. Nếu một tên bắt đầu bằng `-` và cần truyền cho chương trình ngoài, còn phải xét **parser option** của tool đó.

```bash
# Ví dụ công cụ có hỗ trợ dấu kết thúc option:
# some_tool -- "$path"

# Cũng có thể biểu diễn đường dẫn tương đối với tiền tố ./:
# some_tool "./-n"
```

Không giả định mọi công cụ đều hỗ trợ `--`. **Quoting** giữ ranh giới đối số; **option validation** và **path validation** là các lớp kiểm tra riêng.

## 8. Dùng mảng làm danh sách tác vụ có điều kiện

Một script có thể xây danh sách rồi xử lý lần lượt:

```bash
tasks=('prepare')
run_report=true
run_cleanup=false

if [[ $run_report == true ]]; then
  tasks+=('report')
fi

if [[ $run_cleanup == true ]]; then
  tasks+=('cleanup')
fi

for task in "${tasks[@]}"; do
  case $task in
    prepare)
      printf 'Chuẩn bị dữ liệu\n'
      ;;
    report)
      printf 'Tạo báo cáo\n'
      ;;
    cleanup)
      printf 'Dọn tài nguyên đã được kiểm soát\n'
      ;;
    *)
      printf 'Tác vụ không hợp lệ: <%s>\n' "$task" >&2
      ;;
  esac
done
```

Đoạn này chỉ in mô phỏng, **không xóa file** hay thực thi chuỗi lệnh từ nguồn ngoài. `case` giúp ánh xạ tên tác vụ đã biết tới hành động rõ ràng; tránh `eval "$task"` để biến dữ liệu thành mã shell.

Danh sách có thể xây trước vòng lặp, giúp code dễ kiểm thử theo từng cấu hình. Nhưng nếu giá trị trong danh sách do người dùng cung cấp, vẫn cần whitelist và xác thực.

## 9. Bash: vòng lặp theo glob tên file

Khi xử lý một nhóm tên file trong thư mục làm việc, Bash có thể tạo danh sách bằng glob:

```bash
for path in ./*.txt; do
  [[ -e $path || -L $path ]] || continue
  printf 'Tên file: <%q>\n' "$path"
done
```

Bash thực hiện **pathname expansion** cho `./*.txt` trước khi vòng lặp bắt đầu; mỗi tên file khớp thành một phần tử độc lập, kể cả tên có space hoặc newline. `"$path"` giữ nguyên giá trị khi sử dụng.

Trong Bash mặc định, glob không khớp có thể được giữ lại như một chuỗi literal `./*.txt`. Kiểm tra `-e` hoặc `-L` giúp bỏ qua trường hợp không có file (và vẫn có thể nhận symbolic link tới đích không tồn tại). Nếu bật `nullglob` hoặc `failglob`, hành vi không khớp khác đi; cần biết option shell đang dùng.

**Đừng viết:**

```bash
# Sai với tên file bất kỳ:
# for path in $(ls *.txt); do
#   ...
# done
```

`ls` xuất văn bản cho người đọc; command substitution và word splitting có thể phá vỡ tên file. Bản thân glob tạo danh sách phần tử tốt hơn với tên trong cùng một thư mục.

### Globbing và file ẩn

`./*.txt` thường không khớp tên bắt đầu dấu chấm trong Bash mặc định. Nếu muốn xử lý file ẩn, phải quyết định chính sách cho `dotglob` hoặc dùng mẫu/chế độ duyệt phù hợp; không tự coi file ẩn đã được quét.

## 10. Danh sách đường dẫn có LF: dùng NUL delimiter khi cần

Trên POSIX, tên file có thể chứa space, tab và LF, nhưng **không được chứa byte NUL**. Vì thế, một danh sách tên file được nối theo newline không thể phân biệt chắc chắn “dấu xuống dòng của một tên” với “dấu phân cách hai tên”.

Khi cần duyệt từ `find` trên những hệ hỗ trợ `-print0`:

```bash
while IFS= read -r -d '' path; do
  printf 'Path: <%q>\n' "$path"
done < <(find . -type f -name '*.txt' -print0)
```

- `-print0` in tên file kết thúc bằng NUL.
- `read -r -d ''` trong Bash đọc tới NUL, không xử lý dấu backslash như escape.
- `IFS=` giữ nguyên whitespace đầu/cuối.
- `< <(...)` là process substitution của Bash, không thuộc POSIX `sh`.

**Giới hạn quan trọng:** exit status của `find` bên trong process substitution không tự trở thành status của vòng `while`. Với workflow bắt buộc không bỏ qua lỗi duyệt thư mục, cần kiểm tra producer bằng cách tổ chức pipeline/tiến trình và bắt status rõ ràng.

Đừng truyền tên file tùy ý qua text rồi dùng `eval` để “tái tạo” quoting. `printf '%q'` phục vụ debug Bash; không phải định dạng lưu trữ tin cậy dùng qua nhiều hệ điều hành.

## 11. Đọc từng dòng text: `while IFS= read -r` không phải `for ... in $(...)`

Khi dữ liệu gốc thực sự là các dòng văn bản, nên dùng một vòng đọc dòng:

```bash
# Chỉ là ví dụ với đường dẫn input có sẵn và được tin cậy.
input_file='./list.txt'

if [[ -r $input_file ]]; then
  while IFS= read -r line || [[ -n $line ]]; do
    printf 'Dòng: <%s>\n' "$line"
  done < "$input_file"
else
  printf 'Không đọc được file: %s\n' "$input_file" >&2
fi
```

Trong mẫu Bash này:

- `IFS=` tránh tự loại bỏ khoảng trắng đầu/cuối dòng.
- `read -r` giữ backslash như dữ liệu.
- `|| [[ -n $line ]]` xử lý dòng cuối không kết thúc bằng LF.
- `< "$input_file"` đưa file vào stdin của vòng lặp; không cần tách tên file theo whitespace.

**Đừng dùng `for line in $(cat file)` hoặc `for line in "$(cat file)"`.** Dạng không quote bị word splitting/globbing; dạng quote gộp toàn bộ kết quả thành một chuỗi và command substitution còn loại LF ở cuối. Cả hai không phải parser đúng cho “một phần tử trên mỗi dòng”.

### Giới hạn của parser dòng

Nếu một bản ghi text chứa LF trong trường, vòng `read` chỉ thấy các dòng vật lý, không biết format record nhiều dòng. Khi đầu vào là CSV/JSON, hãy dùng parser đúng chuẩn. Với file có CRLF, ký tự CR có thể còn ở cuối dòng; không tự strip byte khi chưa biết định dạng nguồn.

## 12. Biến Bash trong vòng `while` sau pipe có thể không giữ giá trị ngoài vòng

Xem:

```bash
count=0

printf 'a\nb\n' |
while IFS= read -r line; do
  ((count+=1))
done

printf 'count=%s\n' "$count"
```

Trong nhiều cấu hình Bash, vòng `while` của pipeline chạy trong **subshell**, nên biến `count` sau pipeline vẫn là `0` trong shell cha. Bash có tùy chọn `lastpipe` với điều kiện liên quan job control, vì vậy không khẳng định đây là kết quả bất biến ở mọi cấu hình.

Cách Bash-specific khi cần giữ biến trong shell hiện hành:

```bash
count=0

while IFS= read -r line; do
  ((count+=1))
done < <(printf 'a\nb\n')

printf 'count=%s\n' "$count"
```

Khi dùng process substitution, trạng thái lỗi của producer cần được kiểm tra riêng nếu tác vụ quan trọng. Với dữ liệu lưu sẵn trong mảng, `for value in "${array[@]}"` tránh được cả bài toán parse text và subshell pipeline.

## 13. Duyệt mảng theo chỉ số khi cần vị trí, không phải để tách lại

Nếu mảng Bash đặc (indices liên tiếp bắt đầu từ 0), có thể dùng:

```bash
items=('alpha' 'beta gamma' '')

for ((i=0; i<${#items[@]}; i++)); do
  printf 'items[%d]=<%q>\n' "$i" "${items[i]}"
done
```

Kết quả có ba vị trí `0`, `1`, `2`. `for ((...))` là cú pháp arithmetic loop của Bash, không phải POSIX `sh`.

**Cảnh báo:** indexed array Bash có thể **thưa** (*sparse*), tức có phần tử ở indices `0` và `10` nhưng không ở `1`–`9`. Khi đó `${#items[@]}` là số phần tử, **không nhất thiết bằng chỉ số lớn nhất + 1**.

Với sparse array, duyệt các chỉ số thật:

```bash
unset -v items
items=()
items[0]='first'
items[10]='tenth'

for i in "${!items[@]}"; do
  printf 'Index=%s Value=<%q>\n' "$i" "${items[i]}"
done
```

Nếu ứng dụng cần thứ tự tăng dần chỉ số được bảo đảm, cần xác định thứ tự một cách tường minh; không lấy phép liệt kê chỉ số hoặc filesystem bất kỳ làm thứ tự nghiệp vụ nếu điều đó chưa thuộc hợp đồng. Với danh sách thông thường, lặp **trực tiếp giá trị** đơn giản hơn.

## 14. `break`, `continue` và điều kiện dừng bên trong vòng lặp

```bash
items=('alpha' '' 'beta' 'STOP' 'gamma')

for item in "${items[@]}"; do
  if [[ -z $item ]]; then
    printf 'Bỏ qua phần tử rỗng\n'
    continue
  fi

  if [[ $item == STOP ]]; then
    printf 'Dừng khi gặp STOP\n'
    break
  fi

  printf 'Xử lý: %s\n' "$item"
done
```

- `continue` bỏ phần còn lại của **lượt hiện tại** và sang phần tử tiếp theo.
- `break` kết thúc vòng lặp.
- `if [[ ... ]]` đánh giá điều kiện; trong Bash `[[ ... ]]` trả status dùng cho `if`.

Khi có nhiều vòng lặp lồng nhau, Bash cho phép `break N` và `continue N` trong một số trường hợp; nhưng để code dễ hiểu, hãy ưu tiên logic rõ ràng hoặc tách hàm thay vì dựa sâu vào cấp vòng lặp.

Trong Bash, `return` rời **hàm**; `exit` rời shell/script theo ngữ cảnh. Không dùng `exit` chỉ để bỏ qua một phần tử, nhất là trong phiên tương tác.

## 15. Vòng lặp từng phần tử và xử lý lỗi theo từng lượt

Nếu một phần tử lỗi, workflow cần quyết định **bỏ qua**, **ghi nhận và xử lý tiếp** hay **dừng toàn bộ**.

```bash
process_item() {
  case $1 in
    fail) return 7 ;;
    *) printf 'OK: %s\n' "$1"; return 0 ;;
  esac
}

items=('a' 'fail' 'b')
failed=0

for item in "${items[@]}"; do
  if process_item "$item"; then
    :
  else
    code=$?
    printf 'Lỗi item <%s>, mã %s\n' "$item" "$code" >&2
    ((failed+=1))
  fi
done

printf 'Số phần tử lỗi: %s\n' "$failed"
unset -f process_item
```

`$?` phải được lấy **ngay trong nhánh `else`** nếu cần mã của `process_item`. Nếu gọi `printf` trước, `$?` đã thay đổi. Mỗi giá trị được quote khi đưa vào hàm để không tách lại.

Trong script sản xuất, nếu `failed>0` thì entrypoint phải quyết định mã thoát và chính sách publish output; chỉ in dòng lỗi không bảo đảm CI thất bại. `set -e` không thay thế được việc thiết kế hành vi lỗi của vòng lặp trong mọi ngữ cảnh.

## 16. Đếm, lọc và xây mảng kết quả mà không mất phần tử

```bash
inputs=('apple' '' 'banana' 'apricot' 'a b')
selected=()

for item in "${inputs[@]}"; do
  [[ -n $item ]] || continue

  if [[ $item == a* ]]; then
    selected+=("$item")
  fi
done

printf 'Đã chọn %s giá trị\n' "${#selected[@]}"
for item in "${selected[@]}"; do
  printf '<%q>\n' "$item"
done
```

`[[ $item == a* ]]` là pattern matching của Bash bên trong `[[ ]]`, không phải glob trên filesystem. Kết quả dự kiến: `apple`, `apricot` và `a b`; khoảng trắng trong `a b` không làm tạo thêm phần tử.

Đừng nhầm `[[ $item == a* ]]` với regex của `grep` hoặc `-match` trong PowerShell. Mỗi shell có parser riêng cho điều kiện, pattern và quoting.

Mảng `selected` giữ nguyên dữ liệu để có thể truyền trực tiếp `"${selected[@]}"` cho lệnh kế tiếp. Nếu xuất thành các dòng text rồi đọc lại, bạn phải chọn định dạng có ranh giới đủ an toàn cho miền dữ liệu.

## 17. PowerShell: `foreach` statement duyệt một tập giá trị

`foreach` là một **câu lệnh điều khiển luồng** của PowerShell:

```powershell
$items = @('báo cáo tháng 12.csv', '', '-draft.txt', 'a*b')

foreach ($item in $items) {
    Write-Output "Phần tử: <$item>"
}
```

Câu lệnh trên duyệt bốn phần tử, giữ giá trị có khoảng trắng, chuỗi rỗng và wildcard literal. PowerShell không tự mở rộng `a*b` thành tên file chỉ vì chuỗi nằm trong mảng.

`@(...)` tạo một array expression. Với một dãy kết quả từ cmdlet, có thể bọc bằng `@(...)` để giữ cấu trúc mảng và kiểm tra `.Count`:

```powershell
$numbers = @(10, 20, 30)

Write-Output "Số phần tử: $($numbers.Count)"

foreach ($number in $numbers) {
    Write-Output ($number * 2)
}
```

Dự kiến lần lượt `20`, `40`, `60`. Ở đây các phần tử là số, không phải dòng text. Vòng lặp có thể đọc thuộc tính hoặc gọi phương thức của object, thay vì parse biểu diễn chuỗi.

### Phân biệt rỗng với phần tử rỗng

```powershell
$none = @()
$oneEmptyString = @('')

Write-Output "none.Count=$($none.Count)"
Write-Output "oneEmptyString.Count=$($oneEmptyString.Count)"

foreach ($item in $none) {
    Write-Output 'Không được in.'
}

foreach ($item in $oneEmptyString) {
    Write-Output "Một lượt, độ dài=$($item.Length)"
}
```

`$none` có zero phần tử; `$oneEmptyString` chứa một chuỗi rỗng. Với nguồn có thể trả `$null`, hãy xác định rõ nghiệp vụ có coi đó là **không có phần tử**, **một giá trị null**, hay **dữ liệu lỗi**. Việc chuẩn hóa null phải được thiết kế thay vì xóa âm thầm.

## 18. PowerShell: `foreach` statement khác `ForEach-Object` cmdlet

Cả hai có thể duyệt các phần tử, nhưng là **hai cơ chế cú pháp khác nhau**:

```powershell
# foreach là keyword/câu lệnh:
$numbers = @(1, 2, 3)
foreach ($n in $numbers) {
    Write-Output ($n * 10)
}

# ForEach-Object là cmdlet trong pipeline:
$numbers | ForEach-Object {
    $_ * 10
}
```

| Đặc điểm | `foreach ($x in $items) { ... }` | `$items \| ForEach-Object { ... }` |
|---|---|---|
| Cú pháp | Câu lệnh vòng lặp của ngôn ngữ | Cmdlet nhận input qua pipeline |
| Phần tử hiện tại | `$x` tự đặt tên | `$_` hoặc `$PSItem` |
| Nguồn | Enumerable đã được xác định | Các object tới qua pipeline |
| Kết quả | Các lệnh bên trong có thể phát output | Script block có thể phát output downstream |
| Streaming | Thường dùng trên collection được cung cấp | Có thể xử lý từng object khi nó tới |
| `break` / `continue` | Có nghĩa rõ ràng đối với vòng lặp statement | Cần thận trọng với control flow trong script block pipeline |
| PowerShell 7+ song song | Không tự chạy song song | Có thể dùng `ForEach-Object -Parallel` khi phù hợp |

**Không đọc `foreach` ở đầu statement như một alias toàn cục cho mọi trường hợp `ForEach-Object`.** PowerShell có alias `foreach` cho cmdlet trong ngữ cảnh command, nhưng parser phân biệt keyword của câu lệnh với tên lệnh trong pipeline.

Trong code dễ vận hành, viết rõ `ForEach-Object` thay cho alias `%` để người mới đọc hiểu ý định.

## 19. PowerShell: `$_` và `$PSItem` đại diện phần tử trong pipeline

```powershell
$items = @('alpha', 'beta gamma', '')

$items | ForEach-Object {
    Write-Output ("value=<{0}>; length={1}" -f $_, $_.Length)
}
```

`$_` (tương đương `$PSItem` trong script block phù hợp) tham chiếu object hiện đang được xử lý. Nó không phải biến vòng lặp ổn định ở ngoài script block, và có thể bị thay nghĩa trong các block nested như `Where-Object` hoặc `catch`.

Khi script block phức tạp, nên đặt biến có tên rõ ràng:

```powershell
$items | ForEach-Object {
    $currentItem = $_
    Write-Output "Processing: <$currentItem>"
}
```

Điều này giảm nguy cơ đọc sai `$_` khi có nhiều callback hoặc khối lệnh lồng nhau. Với code có kiểm thử, việc đặt tên cho từng phần tử cũng giúp logging chính xác hơn.

## 20. Lọc đối tượng trước hoặc trong khi lặp

PowerShell có thể lọc theo **thuộc tính object** thay vì tách text thành cột:

```powershell
$records = @(
    [pscustomobject]@{ Name='Lan'; Score=8; Active=$true }
    [pscustomobject]@{ Name='Minh'; Score=5; Active=$false }
    [pscustomobject]@{ Name='An'; Score=9; Active=$true }
)

$records |
    Where-Object { $_.Active -eq $true } |
    ForEach-Object {
        Write-Output ("{0}: {1}" -f $_.Name, $_.Score)
    }
```

Dự kiến hai dòng cho `Lan` và `An`. `Where-Object` xem Boolean `Active` của từng object; `ForEach-Object` xử lý thuộc tính `Name`/`Score` của record.

Tương đương theo ý định với một `foreach` có `if`:

```powershell
foreach ($record in $records) {
    if (-not $record.Active) {
        continue
    }

    Write-Output ("{0}: {1}" -f $record.Name, $record.Score)
}
```

Không có một lựa chọn luôn tốt hơn: `foreach` rõ ràng khi logic một lượt phức tạp, còn pipeline `Where-Object | ForEach-Object` phù hợp để kết nối các phép biến đổi object có phạm vi nhỏ.

**Tránh đặt `Format-Table` trước bước lặp cần thuộc tính gốc.** `Format-Table` tạo thông tin phục vụ hiển thị; downstream không còn là các record nghiệp vụ ban đầu.

## 21. Danh sách đối tượng không nhất thiết là danh sách chuỗi

Ví dụ PowerShell với object tự tạo:

```powershell
$servers = @(
    [pscustomobject]@{ Host='app-a'; Port=443; Enabled=$true }
    [pscustomobject]@{ Host='app-b'; Port=8443; Enabled=$false }
)

foreach ($server in $servers) {
    if ($server.Enabled) {
        Write-Output ("Target={0}:{1}" -f $server.Host, $server.Port)
    }
}
```

Đối tượng có thuộc tính `Port` dạng số và `Enabled` dạng Boolean. Trong PowerShell, một bước sau có thể truy vấn `$server.Host` mà không cần parse chuỗi kiểu `Target=app-a:443`.

Khi xuất qua stdout của một chương trình native hoặc lưu CSV/JSON, bạn đang đi qua bước **serialization**. Khi đó cần xác định encoding, kiểu dữ liệu, delimiter và hợp đồng parser, chứ không thể gửi object .NET trực tiếp qua một pipe native rồi mong ứng dụng đích hiểu các thuộc tính ấy.

Nếu cần output cho người đọc, có thể dùng `Format-Table` **ở cuối**; nếu cần output máy đọc, chọn `Export-Csv`, `ConvertTo-Json` hoặc format có schema cụ thể.

## 22. Hashtable và ordered dictionary: duyệt khóa–giá trị đúng cách

Một hashtable có thể chứa những phần tử dạng cặp khóa/giá trị:

```powershell
$settings = @{
    Host = 'app-a'
    Port = 443
    Enabled = $true
}

foreach ($entry in $settings.GetEnumerator()) {
    Write-Output ("key={0}, value={1}" -f $entry.Key, $entry.Value)
}
```

`GetEnumerator()` làm rõ rằng bạn muốn duyệt **các entry**, không phải truyền nguyên một hashtable như một object đơn hay parse dạng hiển thị. **Hashtable thông thường không bảo đảm thứ tự keys giống một danh sách có thứ tự.**

Nếu thứ tự thật sự quan trọng:

```powershell
$ordered = [ordered]@{
    First = 'prepare'
    Second = 'validate'
    Third = 'publish'
}

foreach ($entry in $ordered.GetEnumerator()) {
    Write-Output ("{0}: {1}" -f $entry.Key, $entry.Value)
}
```

`[ordered]` tạo ordered dictionary bảo toàn thứ tự chèn. Với cấu hình nghiệp vụ cần so sánh qua nhiều nền tảng, định nghĩa thứ tự tường minh còn rõ hơn dựa vào thứ tự ngẫu nhiên của nguồn.

Khi chỉ cần danh sách tên cấu hình, có thể duyệt `$settings.Keys`; khi cần cả khóa và giá trị, `GetEnumerator()` giúp tránh phải tra cứu lại.

## 23. Đọc danh sách file trong PowerShell: giữ `FileInfo` object

PowerShell có thể trả những object đại diện file:

```powershell
$root = [IO.Path]::GetTempPath()

$files = @(
    Get-ChildItem -LiteralPath $root -File -ErrorAction Stop
)

foreach ($file in $files) {
    Write-Output ("Name=<{0}>; FullName=<{1}>" -f $file.Name, $file.FullName)
}
```

Đây là ví dụ **đọc metadata**, không mở hay xóa file. `Get-ChildItem` trả các object như `FileInfo` có thuộc tính `Name`, `Length` và `FullName`; không cần phân tích text bảng giống `dir` của terminal.

`-LiteralPath` tránh việc tên thư mục gốc chứa `[`, `]` hoặc ký tự wildcard bị hiểu thành pattern. Khi xử lý file thật, phải kiểm tra quyền truy cập và cân nhắc symbolic link, file thay đổi giữa lúc liệt kê và lúc thao tác.

### Thứ tự file không phải hợp đồng của filesystem

Không dựa vào thứ tự trả về của `Get-ChildItem` nếu output phải ổn định. Có thể chọn sort rõ:

```powershell
Get-ChildItem -LiteralPath $root -File |
    Sort-Object -Property FullName |
    ForEach-Object {
        Write-Output $_.FullName
    }
```

Nếu cần byte-for-byte giống nhau giữa các culture/runtime, hãy xác định **thuật toán so sánh** riêng; `Sort-Object` mặc định có thể phụ thuộc culture và các tùy chọn. Đừng gắn nhãn “đã sort” là đủ cho reproducibility xuyên nền tảng.

## 24. `foreach` trên pipeline output: khi nào nên thu mảng, khi nào streaming?

Khi cần kết quả hoàn chỉnh để đếm, sắp xếp hoặc dùng lặp lại:

```powershell
$numbers = @(1..10)

foreach ($n in $numbers) {
    if (($n % 2) -eq 0) {
        Write-Output $n
    }
}
```

`@(...)` thu các giá trị từ biểu thức thành mảng. Với nguồn rất lớn, thu toàn bộ vào mảng có thể tốn bộ nhớ.

Khi chỉ xử lý từng object và chuyển ngay xuống bước kế tiếp:

```powershell
1..10 |
    Where-Object { ($_ % 2) -eq 0 } |
    ForEach-Object { $_ * 100 }
```

Pipeline cmdlet thường có thể xử lý lần lượt từng giá trị. Nhưng một số lệnh như `Sort-Object`/`Group-Object` cần tích lũy dữ liệu và có thể phá tính streaming của toàn chuỗi.

**Một cạm bẫy:** `1..0` trong PowerShell **không** có nghĩa “mảng rỗng”; range operator có thể tạo `1,0`. Nếu không có phần tử, dùng `@()` chứ không dùng một range ngược.

## 25. Mảng PowerShell và cách enumerate có thể làm thay đổi hình dạng dữ liệu

Một PowerShell array có thể được **trải thành nhiều đối tượng** khi phát vào pipeline:

```powershell
$values = @('a b', '', '-n')

$values | ForEach-Object {
    Write-Output "Value=<$($_)>"
}
```

Tùy yêu cầu, đôi khi bạn muốn một **mảng nguyên khối như một giá trị**, chẳng hạn đưa cho tham số `[string[]]` của hàm:

```powershell
function Show-Values {
    param([string[]]$Values)

    Write-Output "Count=$($Values.Count)"
}

Show-Values -Values $values
Remove-Item Function:Show-Values
```

Đây là **một tham số chứa cả mảng**, không giống array splatting `@values` để truyền nhiều tham số vị trí cho một hàm có chữ ký khác.

Trong những trường hợp cần xuất một mảng như một phần tử đơn lẻ của pipeline, PowerShell có cơ chế như `Write-Output -NoEnumerate` hoặc unary comma, nhưng cần kiểm thử cách consumer nhận kiểu mảng. Không mặc định một array luôn giữ nguyên hình dạng qua mọi pipeline.

## 26. Duyệt từng dòng text trong PowerShell: không nhầm với đối tượng file

Nếu đầu vào **thật sự là các dòng văn bản**, có thể duyệt:

```powershell
$lines = @('alpha', '', 'beta gamma')

foreach ($line in $lines) {
    Write-Output "Line=<$line>"
}
```

Nếu đọc file text:

```powershell
$path = './list.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Content -LiteralPath $path |
        ForEach-Object {
            Write-Output "Line=<$($_)>"
        }
}
```

`Get-Content` mặc định thường phát một chuỗi cho mỗi dòng của file text. Nhưng file có encoding khác mặc định hoặc record có LF bên trong trường sẽ cần parser hoặc API phù hợp.

- `Get-Content -Raw` đọc nội dung thành **một chuỗi**, không còn một object mỗi dòng; với file lớn có thể tốn nhiều bộ nhớ.
- Text file CRLF/LF, BOM và encoding khác nhau giữa Windows PowerShell 5.1 và PowerShell 7+ có thể ảnh hưởng cách text được diễn giải.
- Khi input là CSV/JSON, dùng `Import-Csv`/`ConvertFrom-Json` thay vì lấy substring hoặc split theo dấu cách.

**Bài toán NUL-delimited filename** của POSIX không nên được xử lý bằng pipeline text line mặc định. Nếu cần giữ byte nguyên vẹn, chọn API byte/định dạng có schema thích hợp và xác định hỗ trợ trên nền tảng.

## 27. PowerShell: `break` và `continue` trong `foreach` statement

```powershell
$items = @('alpha', '', 'beta', 'STOP', 'gamma')

foreach ($item in $items) {
    if ($item -eq '') {
        Write-Output 'Bỏ qua chuỗi rỗng.'
        continue
    }

    if ($item -eq 'STOP') {
        Write-Output 'Dừng vòng lặp.'
        break
    }

    Write-Output "Processing: <$item>"
}
```

Trong `foreach` statement, `continue` chuyển sang lượt kế tiếp và `break` thoát vòng lặp đang chạy. `return` rời hàm hoặc script block theo ngữ cảnh; `exit` có thể kết thúc script/process, không phải cách bỏ qua một item.

**Đặc biệt thận trọng khi chuyển ví dụ trên sang `ForEach-Object`:** `break` hoặc `continue` trong script block pipeline có thể tác động bất ngờ lên control flow của caller hoặc pipeline, tùy ngữ cảnh. Nếu cần dừng sớm và quản lý trạng thái phức tạp, ưu tiên `foreach` statement rõ ràng.

Với pipeline đơn giản, `Where-Object` và `Select-Object -First N` có thể phù hợp hơn thay vì dùng `break` trong `ForEach-Object`.

## 28. PowerShell: lỗi từng phần tử, `try/catch` và native exit code

Để xử lý từng file, cần định nghĩa điều gì xảy ra nếu một item lỗi:

```powershell
$paths = @('./input-a.txt', './input-b.txt')
$failed = 0

foreach ($path in $paths) {
    try {
        $item = Get-Item -LiteralPath $path -ErrorAction Stop
        Write-Output "OK: $($item.FullName)"
    }
    catch {
        $failed += 1
        Write-Warning "Không xử lý được <$path>: $($_.Exception.Message)"
    }
}

Write-Output "Failed items: $failed"
```

`-ErrorAction Stop` nâng nhiều non-terminating errors của cmdlet thành terminating errors để `catch` xử lý. Việc `Write-Warning` ghi cảnh báo **không tự khiến entrypoint CI trả mã thất bại**. Script production cần quyết định chính sách trả lỗi sau vòng lặp.

Nếu vòng lặp gọi **native executable**, phải chụp mã thoát **ngay sau mỗi lần gọi**:

```powershell
# Mẫu cho executable đã được xác minh và argv có cấu trúc:
# foreach ($path in $paths) {
#     & $trustedTool '--input' $path
#     $code = $LASTEXITCODE
#     if ($code -ne 0) {
#         Write-Warning "Native thất bại cho <$path>, code=$code"
#     }
# }
```

`$?` của PowerShell là Boolean status gần nhất; `$LASTEXITCODE` là mã số native. Một cmdlet gọi sau native có thể thay đổi `$?`; một native call khác sẽ ghi đè `$LASTEXITCODE`. Đừng suy lỗi chỉ từ việc có thông báo trên stderr.

## 29. Hiệu năng và đồng thời: lặp không có nghĩa tự chạy song song

| Cách xử lý | Phù hợp khi | Cần chú ý |
|---|---|---|
| Bash `for` trên mảng nhỏ | Danh sách đã có sẵn | Quote mở rộng mảng; mảng lớn chiếm bộ nhớ |
| Bash `while read` | Text stream tuần tự | Bản ghi, encoding, subshell và lỗi producer |
| PowerShell `foreach` statement | Logic một lượt phức tạp | Duyệt tuần tự, kiểm soát lỗi/biến |
| PowerShell `ForEach-Object` | Ghép các bước object pipeline | Script block, dữ liệu từng phần tử |
| PowerShell `ForEach-Object -Parallel` | Tác vụ độc lập có lợi từ song song, PowerShell 7+ | Thứ tự hoàn thành, đồng bộ, biến và resource |

Ví dụ tính toán đơn giản **không** cần song song:

```powershell
1..5 | ForEach-Object { $_ * $_ }
```

`ForEach-Object -Parallel` trong PowerShell 7+ có runspace/cơ chế thực thi riêng, giới hạn đồng thời và quy tắc đưa biến vào script block như `$using:`. Nó không bảo đảm output theo cùng thứ tự hoàn thành như nguồn, và không làm cho việc ghi cùng file trở nên an toàn.

Với mảng PowerShell rất lớn, liên tục dùng `$array += $item` có thể tốn chi phí copy vì mảng .NET có kích thước cố định. Có thể cân nhắc `System.Collections.Generic.List[object]`, nhưng không tối ưu quá sớm khi danh sách chỉ có vài phần tử.

## 30. Chọn vòng lặp theo nguồn dữ liệu, không theo thói quen

| Nhu cầu | Bash/POSIX shell | PowerShell |
|---|---|---|
| Lặp các tham số của script | `for x in "$@"` | `foreach ($x in $args)` trong ngữ cảnh phù hợp, hoặc dùng `param(...)` |
| Lặp mảng đã tạo | Bash `for x in "${arr[@]}"` | `foreach ($x in $arr)` |
| Lặp từng kết quả từ command | Text stream cần parser; tránh `for x in $(cmd)` | `... \| ForEach-Object { ... }` |
| Lặp tên file trong một thư mục | `for f in ./*.txt`, xử lý no-match | `Get-ChildItem -LiteralPath ... -File` |
| Lặp qua input text từng dòng | `while IFS= read -r` | `Get-Content ... \| ForEach-Object` |
| Lặp theo cặp key/value | Bash associative array khi thực sự dùng Bash | Hashtable `GetEnumerator()` |
| Dừng sớm có điều kiện | `break` trong `for`/`while` | `break` trong `foreach` statement |
| Thu trạng thái native từng lượt | `$?` ngay sau command | `$LASTEXITCODE` ngay sau native call |

Cột “tham số PowerShell” cần lưu ý: `$args` là biến tự động chứa các đối số không được binding vào các tham số khai báo trong một số ngữ cảnh; nó **không phải luôn là toàn bộ đối số**. Với script/hàm có interface rõ ràng, ưu tiên `param(...)` và tham số kiểu mảng khi đó là dữ liệu cần lặp.

Không có lựa chọn đơn nhất phù hợp mọi trường hợp. Điều quan trọng là chọn **đúng cấu trúc nguồn và hợp đồng của consumer**.

## 31. Thực hành A: kiểm chứng số lượt và ranh giới Bash

Bài tập này **không tạo file, không thay đổi cấu hình**:

```bash
inspect_items() {
  printf 'argc=%s\n' "$#"
  local i=1
  local item

  for item in "$@"; do
    printf 'index=%d value=<%q>\n' "$i" "$item"
    ((i+=1))
  done
}

values=('a b' '' '-n' '*.txt' $'dòng 1\ndòng 2')

inspect_items "${values[@]}"
inspect_items

unset -f inspect_items
```

**Kỳ vọng:** lời gọi thứ nhất có `argc=5`; lời gọi thứ hai có `argc=0`. Tên chứa khoảng trắng, wildcard literal và ký tự LF không tự biến thành các đối số riêng.

Thử thay `"${values[@]}"` bằng `"${values[*]}"`. Khi đó một lời gọi nhận **một đối số chuỗi được ghép**, không còn năm phần tử riêng. Cần trả lời được: vì sao không thể khôi phục chắc chắn những ranh giới ban đầu từ chuỗi ấy?

Thử thêm `'a b'`, `''` và `$'a\tb'` rồi so sánh số lượt; mục tiêu là **giữ dữ liệu**, không phải chỉ làm lệnh chạy được.

## 32. Thực hành B: Bash lặp qua tên file có khoảng trắng và LF

Bài thực hành sau chỉ tạo ba file trong **một thư mục tạm mới**; sử dụng subshell để giới hạn các biến, và chỉ xóa những file đã tạo khi kết thúc:

```bash
(
  lab_dir="$(mktemp -d)" || exit 1

  f1="$lab_dir/báo cáo tháng 12.txt"
  f2="$lab_dir/-draft.txt"
  f3="$lab_dir/"$'dòng 1\ndòng 2.txt'

  # Dọn đúng các đường dẫn đã khai báo ngay cả khi tác vụ thất bại.
  trap 'rm -f -- "$f1" "$f2" "$f3"; rmdir -- "$lab_dir"' EXIT

  # Bắt đầu bằng danh sách đường dẫn được kiểm soát.
  touch -- "$f1" "$f2" "$f3" || exit 1

  printf '%s\n' '--- Glob giữ nguyên tên file ---'
  for path in "$lab_dir"/*.txt; do
    [[ -e $path || -L $path ]] || continue
    printf 'Found: <%q>\n' "$path"
  done

  printf '%s\n' '--- find -print0 và read -d NUL ---'
  while IFS= read -r -d '' path; do
    printf 'NUL item: <%q>\n' "$path"
  done < <(find "$lab_dir" -type f -print0)

  # EXIT trap dọn đúng ba file và thư mục mới tạo, không xóa đệ quy.
)
```

**Kỳ vọng:** cả vòng glob lẫn vòng NUL đều đếm được ba file, kể cả file có newline trong tên. Biểu diễn `%q` có thể in escape thay vì xuống dòng nguyên bản.

**Cảnh báo:** đây là ví dụ cho Bash trên hệ tệp kiểu POSIX, nơi tên file chứa LF là hợp lệ; trên Windows có ràng buộc tên file khác. `trap` trong subshell giúp dọn dẹp khi bước chạy thất bại; nếu thao tác dọn cũng thất bại, một script sản xuất cần ghi nhận lỗi và điều tra, không dùng `rm -rf` trên đường dẫn dựng từ input chưa kiểm chứng.

`find -print0` là mở rộng phổ biến trên GNU/BSD, không được bảo đảm ở mọi tiện ích POSIX tối giản. Đừng xem code trên là `sh` portable vì còn sử dụng Bash array-like quoting features, `[[ ]]`, `$'...'` và process substitution.

## 33. Thực hành C: PowerShell duyệt đối tượng và lọc bằng thuộc tính

Không cần file, không gọi executable ngoài:

```powershell
$records = @(
    [pscustomobject]@{ Name='Lan'; Score=8; Passed=$true }
    [pscustomobject]@{ Name='Minh'; Score=5; Passed=$false }
    [pscustomobject]@{ Name='An'; Score=9; Passed=$true }
)

$selected = @()

foreach ($record in $records) {
    if (-not $record.Passed) {
        continue
    }

    $selected += $record.Name
    Write-Output ("{0}: {1}" -f $record.Name, $record.Score)
}

Write-Output "Selected count: $($selected.Count)"

$records |
    Where-Object { $_.Passed } |
    ForEach-Object { $_.Name }
```

**Kỳ vọng:** `Lan` và `An` được chọn, còn `Minh` bị bỏ qua. `foreach` và `Where-Object | ForEach-Object` có thể diễn đạt ý định tương tự; nhưng chúng khác nhau về mô hình xử lý, nguồn input, scope và khả năng streaming.

`$selected += ...` chấp nhận được với ba phần tử minh họa; với danh sách rất lớn, cần xét độ phức tạp do mảng cố định và cân nhắc `List[object]` hoặc cách tạo pipeline output phù hợp.

### Quan sát type thay vì parse bảng

```powershell
$records | ForEach-Object {
    Write-Output ("Name={0}; Type={1}" -f $_.Name, $_.GetType().FullName)
}
```

Các phần tử vẫn là PSCustomObject; cách chúng được format trên terminal không xác định kiểu dữ liệu bên trong.

## 34. Thực hành D: PowerShell duyệt file trong thư mục tạm và dọn có kiểm soát

Ví dụ này dùng **tên thư mục ngẫu nhiên** ở thư mục tạm, chỉ tạo hai file rồi xóa đúng các file đó. Thực hành được trong Windows PowerShell 5.1 và PowerShell 7+ với filesystem phù hợp:

```powershell
$folder = Join-Path ([IO.Path]::GetTempPath()) (
    'foreach-lab-' + [guid]::NewGuid().ToString('N')
)

$createdPaths = @()
$encoding = [System.Text.UTF8Encoding]::new($false)

try {
    [void][IO.Directory]::CreateDirectory($folder)

    $names = @('báo cáo cuối.txt', '-draft.txt')
    foreach ($name in $names) {
        $fullPath = Join-Path $folder $name
        $createdPaths += $fullPath

        [IO.File]::WriteAllText($fullPath, "demo`n", $encoding)
    }

    Get-ChildItem -LiteralPath $folder -File |
        ForEach-Object {
            Write-Output ("Name=<{0}>, bytes={1}" -f $_.Name, $_.Length)
        }
}
finally {
    foreach ($file in $createdPaths) {
        if (Test-Path -LiteralPath $file -PathType Leaf) {
            Remove-Item -LiteralPath $file -Force
        }
    }

    if (Test-Path -LiteralPath $folder -PathType Container) {
        Remove-Item -LiteralPath $folder
    }
}
```

```text
Điều cần quan sát:
- Cả tên chứa dấu cách và tên bắt đầu dấu "-" đều được giữ nguyên.
- Việc duyệt Get-ChildItem trả đối tượng FileInfo.
- Không cần split tên file theo dấu cách.
- Lệnh xóa chỉ hướng đến danh sách file tạm vừa tạo.
```

Nếu một bước tạo file gặp lỗi, `finally` vẫn chạy để thử dọn các đường dẫn đã ghi nhận. Với hệ thống thực tế, cần kiểm tra thêm lỗi dọn dẹp, trường hợp file được thay thế hoặc thay đổi giữa các bước, và tránh chạy song song nhiều tác vụ đụng cùng vị trí.

## 35. Bảng chẩn đoán: vòng lặp không chạy đúng số lượt

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| Tên file `a b.txt` bị lặp thành hai phần | Bash mở rộng biến thiếu quote | `for x in "${array[@]}"` hoặc `"$@"` |
| Mảng một phần tử rỗng biến mất | Dùng mở rộng không quote hoặc ghép/tách chuỗi | Giữ mảng và quote tại điểm sử dụng |
| Wildcard biến thành hàng loạt tên file | Word splitting + globbing trong Bash | Quote biến, chỉ glob khi chủ động |
| Loop với glob chạy trên literal `*.txt` | Không có match, Bash giữ pattern mặc định | Kiểm tra `-e`/`-L` hoặc chọn `nullglob` có kiểm soát |
| `ls` làm mất tên có LF | Parse output hiển thị theo dòng/từ | Glob, argv hoặc NUL-delimited stream |
| Đọc file bị mất khoảng trắng đầu/cuối | `read` thiếu `IFS=` | `while IFS= read -r` |
| Backslash trong dòng bị thay đổi | `read` không có `-r` | Dùng `read -r` |
| Bỏ mất dòng cuối không có LF | Chỉ dùng `while read` | Thêm kiểm tra `\|\| [[ -n $line ]]` |
| Biến `count` không đổi ngoài `while` | Bash subshell trong pipeline | Đọc bằng redirect/process substitution nếu phù hợp |
| Sparse array bị bỏ sót phần tử | Giả định chỉ số là `0..Count-1` | Duyệt `"${!arr[@]}"` hoặc trực tiếp giá trị |
| PowerShell không thấy thuộc tính `Name` | Input là chuỗi/bản ghi format, không phải object mong đợi | `Get-Member`; giữ object trước `Format-Table` |
| `ForEach-Object` dùng `break` làm dừng quá rộng | Control flow script block pipeline khác `foreach` statement | Dùng `foreach` rõ ràng khi cần dừng sớm |
| Danh sách PowerShell chứa `$null` lạ | Không xác định quy tắc null/empty | Validate giá trị và hợp đồng count |
| Loop `1..0` chạy hai lượt | Range ngược không phải array rỗng | Dùng `@()` |
| Duyệt key/value khác thứ tự giữa các lần | Hashtable không có bảo đảm insertion order | `[ordered]` hoặc sort theo khóa |
| PowerShell đọc file báo sai dấu tiếng Việt | Encoding/PowerShell version khác | Chọn encoding và parser đúng |
| Lỗi một file làm toàn task thiếu status | Bắt lỗi rồi chỉ log, không tổng hợp kết quả | Đếm lỗi; entrypoint quyết định exit code |
| Native error bị bỏ qua qua mỗi lượt | Không chụp `$LASTEXITCODE` kịp thời | Chụp sau mỗi native call |
| Thứ tự kết quả khác trên CI | Filesystem order/culture/parallel execution | Định nghĩa sort/tie-breaker và hạn chế song song |

Một quy trình kiểm tra tốt bắt đầu từ **dạng dữ liệu đầu vào**: mảng, argv, text stream hay object; sau đó kiểm tra **số phần tử**, **giá trị từng phần tử**, **cơ chế lặp**, **điều kiện bỏ qua**, **status từng lượt**, và **thứ tự đầu ra**.

## 36. Checklist trước khi triển khai vòng lặp sản xuất

1. **Xác định chính xác đơn vị cần lặp.** Một record có thể chứa space, LF, ký tự wildcard hoặc nhiều thuộc tính.
2. **Bash dùng `"${array[@]}"`, `"$@"`** để giữ mỗi giá trị thành một phần tử; không dùng `"${array[*]}"` cho mục tiêu ấy.
3. **Không tạo danh sách bằng `$(ls)`** hoặc parse bảng text khi đã có glob, argv, object hay API trả danh sách.
4. **Với filename POSIX tùy ý**, ưu tiên glob/argv hoặc NUL delimiter; không tách theo newline nếu tên có thể chứa LF.
5. **Với file text**, dùng parser thích hợp: `read -r` cho dòng vật lý, CSV/JSON parser cho bản ghi có schema.
6. **Phân biệt zero items với một empty item**, và quyết định chính sách dữ liệu rỗng/null.
7. **Chọn rõ control flow:** bỏ qua `continue`, dừng `break`, hay báo lỗi toàn task sau khi tổng hợp.
8. **Không dựa vào `exit` để bỏ qua một item**; tránh kết thúc phiên hoặc script ngoài ý muốn.
9. **PowerShell giữ object qua pipeline**, xem thuộc tính trực tiếp; chỉ format cho hiển thị ở cuối.
10. **Dùng `foreach` khi cần logic nhiều nhánh/dừng sớm**, dùng `ForEach-Object` cho việc xử lý từng pipeline object phù hợp.
11. **Định nghĩa thứ tự** nếu kết quả cần tái hiện: filesystem, hashtable hoặc tác vụ song song không nên là nguồn thứ tự mặc định.
12. **Chụp exit code sau mỗi external/native call** và kiểm tra ErrorAction của cmdlet khi cần.
13. **Không ghép input thành lệnh để eval** hoặc đưa tên file bắt đầu `-` cho một option parser mà không kiểm tra.
14. **Chỉ thao tác file trong phạm vi đã xác minh**, quote đường dẫn và dùng `-LiteralPath` với cmdlet PowerShell.
15. **Thử trên đúng shell và phiên bản**: indexed array/`[[ ]]` là Bash; POSIX `sh` có `"$@"`; `ForEach-Object -Parallel` cần PowerShell 7+.

## 37. Câu hỏi tự kiểm tra

1. Vì sao vòng lặp theo danh sách phải bảo toàn ranh giới phần tử chứ không chỉ bảo toàn văn bản?
2. Bash `"${array[@]}"` và `"${array[*]}"` khác nhau thế nào?
3. Mảng rỗng và mảng một phần tử `''` có số lượt `for` khác nhau ra sao?
4. Khi cần lặp các tham số của script POSIX `sh`, cú pháp nào phù hợp?
5. Vì sao không dùng `for f in $(ls)` để xử lý mọi tên file?
6. Bash làm gì khi glob `./*.txt` không khớp và chưa bật `nullglob`?
7. Tại sao nên kiểm tra cả `-e` và `-L` trong một ví dụ duyệt glob?
8. Vì sao dùng `find -print0` và `read -d ''` cho filenames trên POSIX?
9. `read -r` và `IFS=` bảo vệ hai kiểu dữ liệu nào?
10. Điều gì xảy ra với dòng cuối text file không có LF?
11. Vì sao biến được tăng trong `while read` phía sau pipe có thể không đổi ở shell cha?
12. Với indexed array thưa, tại sao không thể suy mọi chỉ số từ `${#array[@]}`?
13. Trong Bash, `continue` và `break` khác nhau thế nào?
14. `$?` cần được chụp ở đâu để biết lỗi của hàm xử lý từng phần tử?
15. PowerShell `foreach` và `ForEach-Object` có phải cùng một cú pháp không?
16. `$_` có vai trò gì trong `ForEach-Object`?
17. Vì sao nên dùng thuộc tính object thay vì parse bảng text của `Get-Process`?
18. `Format-Table` nên nằm ở đâu trong pipeline còn cần dữ liệu nghiệp vụ?
19. Duyệt hashtable bằng `GetEnumerator()` có lợi gì?
20. Nếu muốn thứ tự cặp key/value xác định, nên làm gì?
21. Khi nào `Get-Content -Raw` không phù hợp?
22. Vì sao `1..0` của PowerShell không phải danh sách không phần tử?
23. Vì sao `break` trong `ForEach-Object` cần được xử lý thận trọng?
24. `ForEach-Object -Parallel` có tự bảo đảm thứ tự output và an toàn khi ghi file chung không?
25. Khi một phần tử lỗi nhưng các phần tử khác vẫn được xử lý, CI cần biết điều gì?
26. Hãy mô tả một phép thử tối thiểu với empty item, whitespace, wildcard và tên `-draft.txt`.

**Gợi ý đáp án:** (1) phần tử có thể chứa dấu phân cách trong văn bản; (2) `@` giữ từng phần tử, `*` gộp thành một chuỗi khi quote; (3) 0 so với 1; (4) `for x in "$@"`; (5) output `ls` không phải danh sách filenames an toàn; (6) có thể giữ pattern literal; (7) bỏ no-match nhưng vẫn nhận symlink hỏng; (8) POSIX filename không chứa NUL nhưng có thể chứa LF; (9) backslash literal và whitespace đầu/cuối; (10) cần điều kiện đọc dòng cuối; (11) subshell scope của pipeline; (12) count khác chỉ số lớn nhất; (13) sang lượt kế tiếp so với thoát vòng; (14) ngay sau lời gọi lỗi; (15) không, statement vs cmdlet; (16) object hiện tại; (17) object giữ thuộc tính và kiểu; (18) cuối khi cần hiển thị; (19) duyệt key/value tường minh; (20) `[ordered]` hoặc sort; (21) khi cần streaming dữ liệu lớn; (22) range tạo các giá trị; (23) pipeline script block có semantics khác; (24) không; (25) trạng thái tổng hợp và exit code entrypoint; (26) kiểm tra số lượt và dữ liệu được giữ nguyên.

**Ghi nhớ:** vòng lặp theo danh sách là thao tác trên **phần tử có ranh giới rõ ràng**, không phải “tách một chuỗi theo dấu cách”. Trong Bash, dùng mảng, `"${array[@]}"` và `"$@"`; với text cần parser đúng và với tên file POSIX tùy ý cần tránh phân cách theo LF. Trong PowerShell, dùng `foreach` hoặc `ForEach-Object` theo nguồn object và nhu cầu control flow; giữ dữ liệu có kiểu đến khi thực sự cần serialize. Mỗi lượt lặp phải có chính sách kiểm tra lỗi, thứ tự và tác dụng phụ rõ ràng để script an toàn, dễ kiểm tra.
