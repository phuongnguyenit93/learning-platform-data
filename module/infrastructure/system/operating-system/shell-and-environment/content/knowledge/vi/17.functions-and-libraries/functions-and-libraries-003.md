# Phân biệt giá trị xuất ra stdout và mã trả về

## 1. Tại sao hàm in ra “42” vẫn có thể thất bại?

Trong shell, một hàm có thể đồng thời:

- Ghi **dữ liệu** ra luồng đầu ra chuẩn (*stdout*).
- Ghi **thông báo chẩn đoán** ra luồng lỗi chuẩn (*stderr*).
- Kết thúc với **trạng thái thành công/thất bại** (*return status* hoặc *exit status*).

Ba kết quả này **không thay thế cho nhau**. Hàm Bash có thể in `42` rồi `return 7`: dữ liệu là `42`, còn trạng thái của lời gọi là `7`. Ngược lại, hàm có thể không in bất kỳ byte nào nhưng `return 0`, tức đã hoàn tất thành công một tác vụ không tạo dữ liệu.

Đặc biệt, từ khóa `return` **khác nhau giữa Bash và PowerShell**:

- Trong **Bash**, `return N` rời hàm và đặt **trạng thái số**, không gửi giá trị `N` lên stdout.
- Trong **PowerShell**, `return expression` rời hàm/script block và có thể phát **giá trị biểu thức lên Success output stream**. Đó không phải cách gán exit code native `N`.

Bài nằm trong chương **Hàm và thư viện** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là làm chủ dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát; đồng thời viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Sau bài, bạn sẽ:

1. Thiết kế hợp đồng đầu ra–lỗi–trạng thái cho hàm và thư viện shell.
2. Biết cách trả dữ liệu Bash bằng stdout, trả status bằng `return` và bắt cả hai đúng lúc.
3. Tránh các bẫy `local x="$(func)"`, `$(...)`, pipeline và `set -e`.
4. Phân biệt `return`, `Write-Output`, `throw` và `exit` trong PowerShell.
5. Hiểu `$?` trong Bash khác `$?` của PowerShell, và khi nào dùng `$LASTEXITCODE`.
6. Viết wrapper/entrypoint cho CI có thể kiểm thử, không trộn dữ liệu với log.

## 2. Hợp đồng ba kênh của một hàm

| Kênh | Bash/Unix | PowerShell | Mục đích |
|---|---|---|---|
| **Dữ liệu thành công** | Byte ghi ra stdout, FD 1 | Đối tượng qua Success stream 1; khi ra native có bước chuyển kiểu | Giá trị để bước tiếp theo xử lý |
| **Lỗi/chẩn đoán** | Byte ghi ra stderr, FD 2 | ErrorRecord qua Error stream 2; các stream Warning/Information riêng | Giải thích sự cố và thông tin vận hành |
| **Trạng thái thực thi** | Mã số từ hàm/lệnh, đọc qua `$?` | Boolean `$?` cho lệnh gần nhất; mã native qua `$LASTEXITCODE` | Quyết định làm tiếp, thử lại hay dừng |

```mermaid
flowchart TD
    A["Caller gọi hàm / lệnh"] --> B["Hàm xử lý"]
    B --> C["Output: dữ liệu"]
    B --> D["Diagnostics: cảnh báo / lỗi"]
    B --> E["Status: thành công hay thất bại"]
    C --> F["Caller parse / lưu kết quả"]
    D --> G["Caller ghi log / chẩn đoán"]
    E --> H{"Có tiếp tục workflow?"}
    H -->|"Có"| I["Bước kế tiếp"]
    H -->|"Không"| J["Xử lý lỗi / trả mã ra CI"]
```

Một thư viện có API rõ ràng thường cam kết:

- **Success output có cấu trúc, không lẫn banner hay tiến trình.**
- **Thông báo chẩn đoán có kênh riêng** và không bị parse nhầm thành dữ liệu.
- **Status phản ánh hợp đồng nghiệp vụ của hàm.** Không tự suy thất bại chỉ vì output rỗng, hoặc suy thành công chỉ vì đã xuất được một phần dữ liệu.
- **Caller biết cách kiểm tra status và dữ liệu** trước khi tiếp tục.

## 3. stdout, stderr và status là hai luồng cộng một kết quả, không phải ba chuỗi

Trong Unix, process thường có các file descriptor:

```text
FD 0 = stdin  → dữ liệu đi vào
FD 1 = stdout → dữ liệu kết quả
FD 2 = stderr → thông báo lỗi/chẩn đoán

Exit status = kết quả thực thi do shell / hệ điều hành nhận
              (không đi trên FD 1 hay FD 2)
```

Ví dụ một hàm Bash:

```bash
example() {
  printf '42\n'
  printf 'Cảnh báo kiểm tra\n' >&2
  return 7
}

example
status=$?
printf 'Status=<%s>\n' "$status"
unset -f example
```

Quan sát:

- `42` đi qua stdout.
- `Cảnh báo kiểm tra` đi qua stderr, thường cũng được terminal hiển thị.
- `$?` sau `example` là **7**; `return 7` không tự in số 7.
- Dòng `printf` cuối trả một status mới của chính `printf`, nên cần **chụp trạng thái trước khi log**.

Terminal thường hiển thị cả stdout và stderr ở gần nhau. Vì vậy, “nhìn thấy chữ trên màn hình” chưa cho biết nội dung đến từ kênh nào.

## 4. Bash: `return N` đặt mã trạng thái, không trả dữ liệu

Hàm Bash dùng `return` để kết thúc lời gọi với status số:

```bash
check_positive() {
  local n=${1-}

  # Chỉ nhận chữ số thập phân, không đánh giá biểu thức tùy ý.
  [[ $n =~ ^[0-9]+$ ]] || return 2

  if (( 10#$n > 0 )); then
    return 0
  fi

  return 2
}

if check_positive 5; then
  printf 'Số dương hợp lệ\n'
else
  status=$?
  printf 'Không hợp lệ, mã %s\n' "$status" >&2
fi

unset -f check_positive
```

Ở đây `check_positive` không xuất dữ liệu mà chỉ báo trạng thái. `if` trong Bash kiểm tra **exit status của lệnh**: `0` thường có nghĩa “true/thành công”, khác `0` là “false/thất bại” trong một điều kiện shell.

Những điểm cần nhớ:

- `return 0` có nghĩa thành công; nó **không** tự phát chuỗi `0` ra stdout.
- `return 2` báo status 2 cho caller; ý nghĩa 2 phải được API hàm định nghĩa.
- `return 'hello'` **không** phải cú pháp trả chuỗi như ở nhiều ngôn ngữ lập trình; Bash cần đối số số trong phạm vi trạng thái.
- Hàm Bash không trả một object hay chuỗi trực tiếp qua `return` như hàm Python/PowerShell.

### Dải mã và tính portable

Trong nhiều shell POSIX, status được quan sát ở phạm vi 0–255 và có thể được chuẩn hóa theo byte thấp. Tránh định nghĩa mã `256`, `1000` rồi kỳ vọng caller trên mọi nền tảng giữ nguyên. Nên chọn một số mã nhỏ, có tài liệu giải thích, và không đụng các quy ước shell cho tín hiệu/không tìm thấy lệnh nếu có thể.

## 5. Bash: không có `return` thì status là trạng thái lệnh cuối

```bash
greet() {
  printf 'Xin chào\n'
}

greet
status=$?
printf 'Status=%s\n' "$status"

unset -f greet
```

`printf` thành công thì `greet` thường trả status `0`, dù không viết `return 0`. Nếu lệnh cuối thất bại, hàm có thể mang status của lệnh cuối ấy.

**Bẫy lớn:** một bước trước lỗi nhưng lệnh in thông báo cuối cùng thành công:

```bash
run_steps_bad() {
  false
  printf 'Đã đi đến cuối hàm\n'
}

run_steps_bad
status=$?
printf 'Status nhìn thấy: %s\n' "$status"

unset -f run_steps_bad
```

Thông thường status là `0`, do `printf` thành công. Điều đó **không chứng minh tất cả các bước trong hàm thành công**.

Hãy kiểm tra từng bước bắt buộc và trả status có chủ đích:

```bash
run_steps_good() {
  if ! false; then
    printf 'Bước bắt buộc thất bại\n' >&2
    return 7
  fi

  printf 'Tác vụ đã hoàn tất\n'
  return 0
}

run_steps_good
status=$?
printf 'Status: %s\n' "$status"
unset -f run_steps_good
```

`! false` đảo status của `false`; ví dụ này chỉ mô phỏng lỗi. Khi cần **giữ nguyên mã lỗi gốc**, đừng lấy `$?` sau `! command` vì kết quả đã bị đảo; dùng `if command; then ... else code=$?; ... fi`.

## 6. Hàm Bash trả dữ liệu bằng stdout, status bằng `return`

Một API đơn giản trả bản ghi text:

```bash
make_label() {
  local name=${1-}

  if [[ -z $name ]]; then
    printf 'Thiếu tên đầu vào\n' >&2
    return 2
  fi

  printf 'label:%s\n' "$name"
  return 0
}

make_label 'alpha beta'
status=$?
printf 'Status=%s\n' "$status"

unset -f make_label
```

`printf 'label:%s\n'` phát dữ liệu. `return 0` cho biết lời gọi thành công. Với tên rỗng, hàm chỉ ghi chẩn đoán ra stderr và trả status 2.

**Không có luật bắt buộc rằng hàm thất bại phải không xuất một byte nào.** Một hàm streaming có thể phát nhiều dòng rồi gặp lỗi ở cuối. Do đó, caller phải **kiểm tra status trước khi công bố kết quả như một artifact hoàn chỉnh**.

### Vì sao không dùng `echo` cho dữ liệu tùy ý?

`echo` có khác biệt khi đối số bắt đầu `-n` hoặc chứa escape sequence giữa các shell; với dữ liệu máy đọc, `printf '%s\n' "$value"` thường rõ ràng hơn. Khi cần giữ byte chính xác và không thêm LF, dùng `printf '%s'` và một giao thức phân định độ dài/kết thúc phù hợp.

## 7. Bash: stdout có thể rỗng khi thành công, và có dữ liệu khi thất bại

```bash
do_nothing_successfully() {
  return 0
}

produce_then_fail() {
  printf 'partial-result\n'
  return 9
}

do_nothing_successfully
first_status=$?

produce_then_fail
second_status=$?

printf 'First=%s Second=%s\n' "$first_status" "$second_status"

unset -f do_nothing_successfully produce_then_fail
```

Kết quả:

| Hàm | stdout | Status | Ý nghĩa |
|---|---|---|---|
| `do_nothing_successfully` | Không có dữ liệu | `0` | Thành công, không có dữ liệu |
| `produce_then_fail` | `partial-result` | `9` | Có dữ liệu *chưa hoàn chỉnh* nhưng thao tác thất bại |

Không dùng quy tắc **“stdout rỗng tức lỗi”**, vì một phép kiểm tra hợp lệ có thể không cần in gì. Cũng không dùng quy tắc **“stdout không rỗng tức thành công”**, vì dữ liệu có thể mới sinh một phần.

Với API có yêu cầu output **toàn vẹn**, hàm nên tạo kết quả tạm và chỉ công bố sau khi mọi bước đã hoàn tất, hoặc caller phải giữ output ở vùng staging rồi quyết định commit bằng status và validation.

## 8. Bash: stderr dành cho diagnostics, không trộn vào dữ liệu

```bash
emit_record() {
  printf 'id=42\n'
  printf 'INFO: đã đọc cấu hình dự phòng\n' >&2
  return 0
}

emit_record
status=$?
printf 'Status=%s\n' "$status"
unset -f emit_record
```

Nếu một parser downstream mong mỗi dòng stdout có dạng `key=value`, thông báo `INFO:...` trên stderr không làm bẩn dữ liệu. Nhưng nếu gọi:

```bash
emit_both() {
  printf 'id=42\n'
  printf 'WARNING: diagnostic\n' >&2
}

emit_both 2>&1
unset -f emit_both
```

`2>&1` gộp stderr vào stdout (tại thời điểm redirect), khiến parser về sau không phân biệt nguồn byte. Trong Bash, toán tử này **sao chép đích file descriptor**, không truyền exit status vào pipe.

Đừng nhầm “thông báo” với “failure”: một lệnh có thể ghi cảnh báo ra stderr nhưng vẫn `return 0`; một lệnh có thể thất bại mà không ghi gì ra stderr. **Status và dữ liệu là hai hợp đồng độc lập**.

## 9. Bash: chụp dữ liệu bằng command substitution

Nếu muốn lấy stdout của hàm vào biến:

```bash
get_name() {
  printf 'Lan Minh\n'
  return 0
}

name="$(get_name)"
status=$?

printf 'Data=<%s>\n' "$name"
printf 'Status=<%s>\n' "$status"

unset -f get_name
```

Ở đây:

1. `$(get_name)` thực thi hàm trong ngữ cảnh command substitution và thu **stdout**.
2. `name=...` lưu chuỗi được thu vào biến Bash.
3. Phép gán **chỉ chứa command substitution** có status của substitution cuối, nên `$?` ngay sau phép gán thường phản ánh status của `get_name`.
4. Dùng `"$name"` để không tách nội dung thành nhiều đối số hoặc glob.

**Nếu bạn chạy `printf` trước khi lưu `$?`, biến status sẽ nói về `printf` chứ không còn về phép gán/substitution.**

Một API đơn giản có thể dùng cách này, nhưng không phù hợp với mọi dữ liệu byte hoặc stdout rất lớn.

## 10. Bẫy: `local value="$(func)"` có thể che mã lỗi

Trong Bash, `local` tự nó là một builtin trả status; gộp khai báo biến với command substitution có thể khiến status của `local` **che status thất bại của hàm được gọi**.

```bash
fail_with_data() {
  printf 'partial\n'
  return 7
}

bad_wrapper() {
  local value="$(fail_with_data)"
  local status=$?

  printf 'bad_wrapper nhìn thấy status=%s\n' "$status"
}

bad_wrapper
unset -f bad_wrapper fail_with_data
```

Nhiều trường hợp `local` khai báo thành công nên `status` trở thành `0` thay vì `7`. Đây là lỗi nguy hiểm khi bọc hàm thư viện.

**Cách đúng: tách khai báo và phép gán thành hai lệnh**:

```bash
fail_with_data() {
  printf 'partial\n'
  return 7
}

good_wrapper() {
  local value
  local status

  value="$(fail_with_data)"
  status=$?

  printf 'Data=<%s>\n' "$value"
  printf 'Status=%s\n' "$status"

  return "$status"
}

good_wrapper
wrapper_status=$?
printf 'Wrapper returned %s\n' "$wrapper_status"

unset -f good_wrapper fail_with_data
```

Quy tắc tương tự cần nhớ khi dùng `export`, `readonly` hoặc các builtin khai báo/gán khác: **không tự giả định status của khai báo cũng là status của command substitution**.

## 11. Bash: ưu tiên cấu trúc `if result="$(func)"; then ... else ... fi`

Một cách giữ luồng xử lý rõ ràng:

```bash
lookup_key() {
  case ${1-} in
    alpha) printf 'A-001\n'; return 0 ;;
    beta)  printf 'B-002\n'; return 0 ;;
    *)    printf 'Không thấy khóa\n' >&2; return 4 ;;
  esac
}

if value="$(lookup_key alpha)"; then
  printf 'Found=<%s>\n' "$value"
else
  code=$?
  printf 'Lookup failed: code=%s\n' "$code" >&2
fi

if value="$(lookup_key missing)"; then
  printf 'Không nên chạy với khóa missing\n'
else
  code=$?
  printf 'Missing: code=%s\n' "$code" >&2
fi

unset -f lookup_key
```

`if` kiểm tra **exit status** của phép gán chứa substitution, không kiểm tra xem chuỗi output rỗng hay không. Mã lỗi ở nhánh `else` cần được chụp **ngay lập tức**.

**Tránh** mẫu `if ! value="$(lookup_key x)"; then code=$?; ...` khi cần giữ mã gốc, vì toán tử `!` đảo status; `$?` lúc ấy là status đã đảo. Dùng `if value="$(...)"; then ... else code=$?; fi`.

## 12. Bash: command substitution có thể làm mất LF cuối và byte NUL

Đây là **cạm bẫy dữ liệu**, độc lập với status:

```bash
get_lines() {
  printf 'alpha\n\n'
}

captured="$(get_lines)"
printf 'Captured bytes: '
printf '%s' "$captured" | od -An -tx1
unset -f get_lines
```

Command substitution của Bash loại các ký tự **newline LF liên tiếp ở cuối** stdout được thu. Kết quả thường chỉ còn byte biểu diễn `alpha`, không còn hai LF. Nếu nội dung cần bảo toàn từng byte, **không** chọn `$(func)` làm kênh truyền.

Bash variable cũng **không thể chứa byte NUL** như một ký tự trong chuỗi; Bash có thể cảnh báo hoặc loại byte NUL khi gặp trong command substitution. Pipe và file descriptor của Unix lại có thể truyền NUL bình thường.

Một ví dụ quan sát:

```bash
printf 'A\0B\n' | od -An -tx1
```

Hex thường là `41 00 42 0a`. Đây là byte stream; không dùng `captured="$(printf 'A\0B\n')"` rồi mong biến giữ nguyên bốn byte đó.

**Khi output là binary, nhiều megabyte hoặc bản ghi có LF phức tạp**, dùng pipe/file/API byte thay vì ép dữ liệu vào biến Bash.

## 13. Bash: xuất nhiều dòng là một stream, không tự là danh sách mảng

```bash
get_names() {
  printf 'Lan Minh\n'
  printf 'An\n'
  printf '\n'
  return 0
}

get_names
status=$?
printf 'Status=%s\n' "$status"
unset -f get_names
```

Hàm chỉ phát **byte stream text**; Bash không biết một record có thể chứa dấu cách, newline hay phải là CSV. Nếu lấy output vào biến rồi dùng `for name in $captured`, shell có thể tách dữ liệu theo whitespace và mở rộng glob, phá ranh giới.

Nếu giao thức thực sự là **một record trên mỗi dòng**, đọc bằng `IFS= read -r` và quyết định rõ cách xử lý dòng cuối không có LF. Với tên file POSIX tùy ý có thể chứa LF, nên dùng NUL delimiter hoặc API argv, không dùng newline-delimited text.

Ví dụ Bash tiêu thụ từng dòng từ **dữ liệu mô phỏng đã biết**:

```bash
printf 'alpha\nbeta gamma\n' |
while IFS= read -r line; do
  printf 'Item=<%s>\n' "$line"
done
```

Lưu ý vòng `while` trong pipeline thường chạy trong subshell của Bash, nên biến gán bên trong có thể không được giữ bên ngoài; không dùng nó để chứng minh caller giữ được state.

## 14. Bash: status pipeline khác status của từng hàm bên trong

Ví dụ:

```bash
producer() {
  printf 'data\n'
  return 7
}

producer | cat
pipeline_status=$?
printf 'Pipeline status mặc định=%s\n' "$pipeline_status"

unset -f producer
```

Trong Bash mặc định, status của pipeline thường là **status lệnh cuối** (`cat`) nên có thể là `0` mặc dù `producer` đã trả `7`. Dữ liệu `data` vẫn được chuyển qua pipe.

Bash hỗ trợ `PIPESTATUS` để xem từng thành phần, nhưng phải chụp **ngay sau pipeline**:

```bash
producer() { printf 'data\n'; return 7; }

producer | cat
parts=("${PIPESTATUS[@]}")
printf 'producer=%s; cat=%s\n' "${parts[0]}" "${parts[1]}"

unset -f producer
```

`pipefail` làm status toàn pipeline phản ánh một mã thất bại thay vì chỉ theo lệnh cuối:

```bash
(
  set -o pipefail
  producer() { printf 'data\n'; return 7; }
  producer | cat
  code=$?
  printf 'Pipeline with pipefail=%s\n' "$code"
)
```

Đặt trong subshell tránh thay option của shell cha. `pipefail` là tính năng Bash và một số shell khác; **không coi nó portable với mọi POSIX `sh`**.

## 15. Bash: không dùng `set -e` thay cho xử lý mã lỗi có chủ đích

Bash `set -e` (errexit) có nhiều ngoại lệ theo ngữ cảnh: điều kiện `if`, danh sách `&&`/`||`, pipeline, phép đảo `!` và một số trường hợp gọi hàm.

Không nên suy rằng:

```bash
# Không phải cơ chế "mọi lỗi đều được bắt" cho mọi ngữ cảnh:
# set -e
```

Hãy viết rõ nhánh:

```bash
validate() {
  [[ -n ${1-} ]] || return 2
  return 0
}

if validate 'abc'; then
  printf 'OK\n'
else
  code=$?
  printf 'Validation failed: %s\n' "$code" >&2
fi

unset -f validate
```

Nếu hàm gọi nhiều thao tác bắt buộc, kiểm tra **từng bước** và trả status cuối có tài liệu, không kỳ vọng một thông báo stdout cuối hàm tự mang ý nghĩa “đã kiểm tra hết”.

## 16. Bash: cấu trúc API để stdout chỉ chứa dữ liệu máy đọc

Một cách thiết kế có thể kiểm thử:

```bash
get_user_record() {
  local id=${1-}

  if [[ $id != user-001 ]]; then
    printf 'Không tìm thấy id hợp lệ\n' >&2
    return 4
  fi

  # Dữ liệu giao thức đơn giản đã biết trước.
  printf 'id,name\n'
  printf 'user-001,Lan\n'
  return 0
}

if csv="$(get_user_record user-001)"; then
  printf 'Dữ liệu đã nhận:\n%s\n' "$csv"
else
  code=$?
  printf 'Lỗi lấy record: %s\n' "$code" >&2
fi

unset -f get_user_record
```

Ví dụ sinh CSV tĩnh không chứa dấu phẩy, dấu nháy hay LF bên trong trường. Nếu dữ liệu đến từ người dùng hoặc nguồn khác, **dùng CSV/JSON serializer thật**; không tạo CSV tùy ý bằng cách ghép dấu phẩy. Trên nhánh lỗi, không in stack trace hoặc banner vào stdout dữ liệu.

Một hợp đồng có thể mô tả rõ:

| Trường hợp | stdout | stderr | Status |
|---|---|---|---|
| Có record | CSV hợp lệ | Có thể rỗng | `0` |
| Không có record | Rỗng | Thông báo có thể in | `4` |
| Dữ liệu đầu vào không hợp lệ | Rỗng | Giải thích lỗi | `2` |
| Lỗi hệ thống | Có thể rỗng hoặc partial, theo đặc tả | Diagnostics | Mã khác `0` |

Caller vẫn phải xác thực schema trước khi công bố artifact. Status `0` chỉ xác nhận hàm đã hoàn tất theo logic mà nó triển khai, không tự chứng minh dữ liệu đúng nghiệp vụ.

## 17. Bash: dùng tham số đích thay stdout khi cần giữ dữ liệu nguyên dạng

Đôi khi kết quả cần giữ LF cuối hoặc không muốn mở command substitution. Với Bash, builtin `printf -v` có thể gán vào một **tên biến được tin cậy** mà không in lên stdout:

```bash
set_label() {
  local destination=$1
  local name=$2

  # Tên biến đích phải do chương trình kiểm soát.
  printf -v "$destination" '%s' "label:$name"
}

result=''
set_label result 'Lan Minh'

printf 'result=<%s>\n' "$result"
unset -f set_label
```

Mẫu này đòi hiểu **dynamic scoping** của Bash: nếu biến đích nằm trong scope caller, việc gán qua tên có thể ảnh hưởng biến ấy. Vì vậy không dùng tên biến nhận từ dữ liệu chưa tin cậy, không để tên đích trùng biến `local` trong hàm, và cân nhắc rõ tiêu chuẩn đặt tên.

Bash 4.3+ còn có `local -n` (*nameref*) để làm output parameter, nhưng không phải POSIX `sh`, có giới hạn version và rủi ro tương tự nếu tên biến không được kiểm soát.

**Chọn cách phù hợp:**

- Text ngắn, bỏ LF cuối không ảnh hưởng: `value="$(func)"` và chụp status.
- Dữ liệu phải giữ LF/NUL/byte: dùng pipe, file hoặc byte API.
- Dữ liệu nhiều giá trị có kiểu: chọn format có schema hoặc PowerShell object pipeline.
- Output parameter qua tên biến: chỉ khi caller/callee được kiểm soát và đã kiểm thử scope.

## 18. Bash: `source` thư viện không tạo process con

Hàm Bash có thể được định nghĩa trong một file thư viện:

```bash
# Nội dung minh họa của lib-example.sh:
get_version() {
  printf '1.0.0\n'
  return 0
}
```

Khi Bash chạy `source ./lib-example.sh` (hoặc `. ./lib-example.sh`), file được thực thi **trong shell hiện tại**. Các hàm trở thành khả dụng; lệnh ở top-level của thư viện còn có thể thay đổi biến, shell option, working directory và stdout của caller.

Một thư viện được thiết kế tốt nên:

1. Không in banner lên stdout khi được source.
2. Không `exit` hay `cd` ngoài ý muốn.
3. Dùng `local` trong hàm Bash để giới hạn các biến cần thiết.
4. Không tự bật `set -e`/`pipefail` toàn phiên nếu không có hợp đồng.
5. Ghi rõ stdout chứa gì và status lỗi có những mã nào.
6. Thử việc source thất bại và cách caller xử lý.

```bash
# Không nên đặt các side effect này ở top-level library:
# printf 'Library loaded\n'
# cd /some/directory
# set -e
# exit 0
```

Không tự coi những dòng in khi `source` là kết quả của một hàm. `source` là thực thi code trong phiên caller, còn stdout vẫn là kênh chung.

### POSIX `sh` có tập tính năng khác Bash

POSIX `sh` hỗ trợ `name() { ...; }`, `return`, `printf` và `. file`, nhưng **không** hỗ trợ Bash indexed arrays hoặc `local` như một yêu cầu chuẩn POSIX. Nếu thư viện dùng cú pháp Bash, cần gọi Bash rõ ràng; đổi shebang thành `#!/bin/sh` không khiến code trở thành portable.

## 19. Bash: `return` trong hàm khác `exit` trong script

```bash
get_status() {
  return 3
}

get_status
code=$?
printf 'Hàm status=%s, shell vẫn chạy\n' "$code"
unset -f get_status
```

`return 3` chỉ rời **hàm**. `exit 3` yêu cầu kết thúc shell/script theo ngữ cảnh, nên không phù hợp cho thư viện được source vào phiên tương tác.

Nếu script là CLI entrypoint cho CI, nên để entrypoint gọi hàm rồi chuyển status thành mã thoát:

```bash
# Nội dung mẫu của script, không chạy trực tiếp trong terminal:
# main() {
#   if run_required_steps; then
#     return 0
#   else
#     code=$?
#     printf 'Job thất bại: %s\n' "$code" >&2
#     return "$code"
#   fi
# }
# main "$@"
# exit $?
```

Ở tầng thư viện, dùng `return` báo cho caller. Ở tầng process entrypoint, dùng `exit` theo hợp đồng CLI. **Không dùng exit chỉ để bỏ qua một lượt vòng lặp hay báo lỗi một record**.

## 20. Bash: các hàm gọi nhau phải giữ stdout sạch

Một hàm tạo dữ liệu gọi hàm khác để log:

```bash
log_progress() {
  printf 'INFO: đang chuẩn bị\n' >&2
}

calculate_total() {
  log_progress
  printf '%s\n' 42
  return 0
}

if total="$(calculate_total)"; then
  printf 'Total=<%s>\n' "$total"
else
  code=$?
  printf 'Tính toán lỗi: %s\n' "$code" >&2
fi

unset -f log_progress calculate_total
```

Vì `log_progress` ghi stderr nên biến `total` chỉ có `42`. Nếu log bị ghi ra stdout, caller có thể thu cả `INFO` và `42` vào một chuỗi và làm hỏng parser dù `calculate_total` trả status 0.

Với thư viện có nhiều tầng lồng nhau, **mọi tầng phải tôn trọng cùng một hợp đồng**: hàm nào phát data, hàm nào ghi diagnostics, hàm nào chỉ return status.

### Logging không thay thế status

```bash
validate_id() {
  if [[ ${1-} != id-001 ]]; then
    printf 'Invalid ID\n' >&2
    return 2
  fi
  return 0
}

if validate_id id-001; then
  printf 'Validation OK\n'
fi
unset -f validate_id
```

Caller phải kiểm tra status; grep log để tìm chữ `Invalid` không phải giao thức kiểm soát lỗi đáng tin cậy.

## 21. Bash: wrapper executable phải bảo toàn mã lỗi

```bash
run_check() {
  local code

  # Lệnh false mô phỏng executable thất bại.
  if false; then
    printf 'OK\n'
    return 0
  else
    code=$?
    printf 'External check failed: %s\n' "$code" >&2
    return "$code"
  fi
}

if result="$(run_check)"; then
  printf 'Data=<%s>\n' "$result"
else
  code=$?
  printf 'Wrapper failure=%s\n' "$code" >&2
fi

unset -f run_check
```

Hàm wrapper không nên vô điều kiện `return 0` sau khi log lỗi. Nếu downstream cần output nguyên bản của executable, không gộp stderr vào stdout hoặc thay đổi byte tùy ý.

Nếu executable sử dụng nhiều mã khác `0` cho các trường hợp bình thường như “không có kết quả khớp”, wrapper phải **phân loại theo tài liệu executable**, không nhất thiết quy mọi mã khác 0 thành cùng một lỗi.

## 22. PowerShell: hàm xuất đối tượng vào Success stream

Trong PowerShell, kết quả của hàm có thể là **đối tượng .NET**, không chỉ byte/text:

```powershell
function Get-SampleRecord {
    [pscustomobject]@{
        Id = 42
        Name = 'Lan'
        Active = $true
    }
}

$record = Get-SampleRecord
Write-Output "Name: $($record.Name)"
Write-Output "Id type: $($record.Id.GetType().Name)"

Remove-Item Function:Get-SampleRecord
```

Biểu thức `[pscustomobject]@{...}` đứng riêng nên được phát vào **Success output stream**. Hàm không cần `return` hay `Write-Output` mới có output. Caller có thể đọc thuộc tính `Name`/`Id` trực tiếp, thay vì parse bảng text.

Trong PowerShell, Success stream thường chuyển object giữa các cmdlet. Khi gọi executable native hoặc ghi file text, có bước chuyển object sang chuỗi/byte theo runtime. Vì vậy, **object output** không hoàn toàn đồng nhất với stdout FD 1 của một lệnh Unix.

## 23. PowerShell: `return expression` không giống `return N` của Bash

```powershell
function Get-Number {
    return 42
}

$value = Get-Number
Write-Output "Value=$value"
Write-Output "Type=$($value.GetType().Name)"

Remove-Item Function:Get-Number
```

`return 42` rời hàm và phát **giá trị 42 lên Success stream**. Nó không biến exit code của process thành 42, cũng không trực tiếp đặt `$LASTEXITCODE=42`.

| Câu lệnh | Ngôn ngữ | Ý nghĩa |
|---|---|---|
| `return 42` | Bash | Rời hàm, trả status số 42 |
| `printf '42\n'; return 0` | Bash | Phát data trên stdout, status 0 |
| `return 42` | PowerShell | Phát giá trị 42, kết thúc hàm |
| `Write-Output 42` | PowerShell | Phát 42 nhưng không tự kết thúc hàm |
| `exit 42` | PowerShell entrypoint | Kết thúc script/process theo ngữ cảnh với mã 42 |

**Không chuyển trực tiếp một Bash function dùng `return N` thành PowerShell `return N` mà không thiết kế lại hợp đồng.** Phải phân biệt N là dữ liệu hay lỗi trạng thái.

## 24. PowerShell: `return` không xóa output đã phát trước đó

PowerShell phát các giá trị biểu thức không được gán hoặc loại bỏ:

```powershell
function Get-Values {
    10
    20
    return 30
}

$result = @(Get-Values)

Write-Output "Count=$($result.Count)"
Write-Output "Values=$($result -join ',')"

Remove-Item Function:Get-Values
```

Caller nhận **ba phần tử**: 10, 20 và 30. Hai biểu thức đầu cũng tạo Success output dù không gọi `Write-Output`. `return 30` không thu hồi dữ liệu đã phát.

### Tránh output thừa từ lệnh nội bộ

```powershell
function Get-SingleValue {
    $temporary = 10 + 20
    $null = $temporary
    return 42
}

$single = Get-SingleValue
Write-Output "Single=$single"

Remove-Item Function:Get-SingleValue
```

Trong hàm phức tạp, cmdlet có output không dùng phải được loại bỏ có chủ đích bằng `$null = ...`, `[void](...)` hoặc `Out-Null`. Nhưng **đừng vô tình bỏ chính dữ liệu cần trả**. Không giả định mỗi function chỉ có duy nhất một giá trị return theo mô hình Java/C#.

## 25. PowerShell: `Write-Output`, `Write-Host` và các stream chẩn đoán

| Cơ chế | Kênh PowerShell | Mục đích |
|---|---|---|
| `Write-Output value` | Success stream 1 | Phát object cho caller |
| Biểu thức không được gán | Success stream 1 | Phát object, có thể vô tình |
| `return value` | Success stream 1 và kết thúc hàm | Trả giá trị khi rời hàm |
| `Write-Information message` | Information stream 6 | Thông tin vận hành |
| `Write-Warning message` | Warning stream 3 | Cảnh báo |
| `Write-Verbose message` | Verbose stream 4 | Chẩn đoán chi tiết theo preference |
| `Write-Error message` | Error stream 2 | Báo ErrorRecord |
| `Write-Host message` | Host/Information, khác cách tích hợp theo phiên bản | Giao tiếp hiển thị, không làm dữ liệu return |

Ví dụ:

```powershell
function Get-ReportCount {
    Write-Information 'Đang tính kết quả' -InformationAction Continue
    Write-Output 3
}

$count = Get-ReportCount
Write-Output "Count=$count"

Remove-Item Function:Get-ReportCount
```

`$count` nhận data là số 3 từ Success stream. Trên các phiên bản PowerShell hiện đại, `Write-Host` tích hợp Information stream theo cách riêng, nhưng không nên dùng nó để trả dữ liệu máy đọc.

**Cảnh báo:** khi dùng redirect/gộp streams như `2>&1` hoặc `*>&1`, caller có thể nhận cả ErrorRecord hay Information record; không mặc định output là một chuỗi JSON/CSV sạch.

## 26. PowerShell: `$?` là Boolean status, không phải Boolean dữ liệu

```powershell
function Test-DemoPredicate {
    return $false
}

$result = Test-DemoPredicate
$executionSucceeded = $?

Write-Output "Predicate result=$result"
Write-Output "Execution succeeded=$executionSucceeded"

Remove-Item Function:Test-DemoPredicate
```

Trong trường hợp bình thường:

- `$result` là False: **kết quả nghiệp vụ** do hàm kiểm tra.
- `$executionSucceeded` là True: hàm đã thực thi không lỗi và phát dữ liệu hợp lệ.

| Tình huống | Bash `$?` | PowerShell `$?` |
|---|---|---|
| Lệnh thành công | Mã số 0 | Boolean `$true` |
| Native executable trả 7 | Mã số 7 nếu chụp ngay | Thường Boolean `$false` |
| Muốn biết native code 7 | Đọc `$?` ngay | Đọc `$LASTEXITCODE` ngay |
| Hàm phát `false` như dữ liệu | Dòng byte nếu có in chuỗi | Có thể là object Boolean, không tự làm status False |

`$?` của PowerShell cho biết trạng thái của **lệnh/pipeline gần nhất**, không cung cấp mã số nguyên nhân. `Test-Path` trả `$false` cho file không tồn tại nhưng bản thân kiểm tra có thể hoàn tất thành công.

## 27. PowerShell: non-terminating và terminating error

PowerShell phân biệt:

- **Non-terminating error:** phát ErrorRecord nhưng thường cho phép thực thi tiếp, ví dụ `Write-Error -ErrorAction Continue`.
- **Terminating error:** ngắt control flow; có thể được xử lý bằng `try/catch`, ví dụ `throw` hoặc `-ErrorAction Stop` trên cmdlet phù hợp.

Ví dụ quan sát non-terminating error:

```powershell
Write-Error 'Ví dụ lỗi không kết thúc' -ErrorAction Continue
$afterWriteError = $?

Write-Output "Status sau Write-Error=$afterWriteError"
Write-Output 'Dòng này vẫn có thể chạy.'
```

Thông thường `$afterWriteError` là False, nhưng shell vẫn tiếp tục. Không suy từ sự tồn tại một ErrorRecord rằng process/CI nhất định sẽ trả nonzero.

Ví dụ dùng terminating error cho hàm cần báo thất bại:

```powershell
function Assert-Valid {
    param([bool]$Valid)

    if (-not $Valid) {
        throw 'Invalid input'
    }

    [pscustomobject]@{ Valid = $true }
}

try {
    $record = Assert-Valid -Valid $false
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}

Remove-Item Function:Assert-Valid
```

`throw` được `catch` bắt. Với cmdlet phát lỗi không kết thúc mà caller muốn bắt, dùng `-ErrorAction Stop` nếu cmdlet hỗ trợ. Với chương trình native, không giả định tham số PowerShell `-ErrorAction Stop` được executable hiểu.

## 28. PowerShell: `$LASTEXITCODE` là mã native, không thuộc mọi function

Trên máy có PowerShell 7 executable `pwsh`:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$nativeSucceeded = $?
$nativeCode = $LASTEXITCODE

Write-Output "Native success=$nativeSucceeded"
Write-Output "Native exit code=$nativeCode"
```

Trong cấu hình bình thường, `$nativeCode` là 7 và `$nativeSucceeded` là False. `$LASTEXITCODE` có thể **giữ giá trị cũ** sau khi chạy một cmdlet/hàm PowerShell thành công; nó không phải status của lệnh gần nhất bất kỳ.

```powershell
Write-Output 'Cmdlet sau native đã hoàn tất.'
$cmdletSucceeded = $?
$storedCode = $LASTEXITCODE

Write-Output "Cmdlet=$cmdletSucceeded; native code còn lưu=$storedCode"
```

Với Windows PowerShell 5.1 trên Windows, dùng executable `powershell.exe` thay cho `pwsh` nếu máy không cài PowerShell 7. Cách xử lý stderr native và các tùy chọn native error action có thể thay đổi theo phiên bản; cần kiểm thử môi trường triển khai.

**Không lấy `$LASTEXITCODE` làm trạng thái lỗi của một cmdlet**; nó có thể là mã `7` cũ mặc dù cmdlet vừa thành công.

## 29. PowerShell: `return 7` khác `exit 7`

```powershell
function Get-CodeAsData {
    return 7
}

$data = Get-CodeAsData
Write-Output "Data=$data"

Remove-Item Function:Get-CodeAsData
```

Hàm trên xuất giá trị `7`. Nó **không** khiến process PowerShell trả exit code 7.

Nếu đang viết **entrypoint** cho CI, mới xét `exit n`:

```powershell
# Nội dung mẫu của file job.ps1, không dán trực tiếp vào terminal:
# param([string]$InputPath)
# if ([string]::IsNullOrWhiteSpace($InputPath)) {
#     [Console]::Error.WriteLine('Thiếu InputPath')
#     exit 2
# }
# exit 0
```

`exit n` chấm dứt script/process theo ngữ cảnh và báo mã cho caller. Không dùng `exit` trong hàm thư viện hoặc module được dùng lại chỉ để báo một điều kiện nghiệp vụ. Thiết kế rõ ba tầng:

1. **Hàm thư viện:** phát dữ liệu hợp lệ hoặc ném lỗi.
2. **Workflow caller:** bắt lỗi, retry hoặc xử lý từng record.
3. **Entrypoint:** chuyển kết quả cuối thành mã thoát cho CI.

## 30. PowerShell: mảng có thể bị enumerate qua pipeline

```powershell
function Get-Letters {
    return @('A', 'B', 'C')
}

$result = @(Get-Letters)
Write-Output "Count=$($result.Count)"
Write-Output "Values=$($result -join ',')"

Remove-Item Function:Get-Letters
```

Thông thường caller nhận ba phần tử A, B, C. Khi xuất array vào pipeline, PowerShell có thể **trải từng phần tử** chứ không giữ cả array như một item duy nhất.

Nếu cần gửi **nguyên một mảng** như một object, tìm hiểu unary comma hoặc `Write-Output -NoEnumerate` và kiểm tra consumer thực tế. Với một record có cấu trúc, `[pscustomobject]` thường diễn đạt ý định tốt hơn dùng vị trí trong mảng.

### Không có output và một giá trị `$null`

Hàm không phát dữ liệu khác về ngữ nghĩa với hàm phát một giá trị `$null`, nhưng hành vi enumerate/assignment và consumer có thể khiến chúng khó phân biệt nếu contract không rõ. Khi API cần phân biệt “không có record” với “record rỗng”, dùng schema hoặc kiểu kết quả tường minh và kiểm thử các trường hợp `@()`, `$null` và array có một phần tử rỗng.

## 31. PowerShell: import module có thể làm bẩn output caller

Thư viện PowerShell có thể là file `.ps1` được dot-source hoặc module `.psm1` được nhập bằng `Import-Module`. Khi code chạy lúc import có biểu thức sinh output, caller có thể thấy object không mong muốn.

Một module tốt nên:

1. Export những hàm public có chủ đích, ví dụ qua `Export-ModuleMember`.
2. Giữ side effect khi import ở mức tối thiểu.
3. Không in banner “Loaded” bằng `Write-Output` như dữ liệu chính.
4. Không `exit` hoặc thay error preference toàn phiên khi import.
5. Tránh để cmdlet khởi tạo phát output thừa.
6. Nêu rõ hàm nào trả object, hàm nào có thể `throw` hoặc phát ErrorRecord.

Ví dụ code hoàn toàn trong bộ nhớ:

```powershell
function Get-ConfiguredName {
    param([string]$Name = 'demo')
    [pscustomobject]@{
        Name = $Name
        Ready = $true
    }
}

Get-ConfiguredName -Name 'alpha' |
    Select-Object Name, Ready

Remove-Item Function:Get-ConfiguredName
```

Khi chuyển Bash library sang PowerShell module, không coi `return N` của hai ngôn ngữ có cùng nghĩa.

## 32. PowerShell: wrapper native phải giữ mã số và dữ liệu riêng

Một wrapper PowerShell cho executable tin cậy có thể có khung:

```powershell
# Ví dụ định hướng; executable/arguments do ứng dụng quản lý.
# function Invoke-TrustedTool {
#     param(
#         [string]$Executable,
#         [string[]]$Arguments
#     )
#
#     & $Executable @Arguments
#     $code = $LASTEXITCODE
#
#     if ($code -ne 0) {
#         throw "Native tool failed with exit code $code"
#     }
# }
```

`& $Executable @Arguments` gọi executable qua argv, không ghép chuỗi rồi `Invoke-Expression`. Phải chụp `$LASTEXITCODE` ngay khi process kết thúc. Nếu workflow cần phân loại mã hoặc trả **nguyên mã** cho CI, phải giữ biến `$code`; `throw` có thể khiến runner nhận một mã khác mã native.

Nếu executable ghi stdout rồi trả nonzero, wrapper không nên coi dữ liệu đó là record hoàn chỉnh. Có thể dùng staging, validate hoặc trả object chứa `Success`, `Code` và `Data` theo schema.

PowerShell 7 mới có biến `$PSNativeCommandUseErrorActionPreference`: khi hỗ trợ/bật, nonzero native exit có thể được phản ánh thành lỗi theo preference. Điều ấy **không thay thế việc chụp mã số** cho API cần chạy nhiều phiên bản. Với cmdlet, dùng `-ErrorAction Stop` và `try/catch` thích hợp thay vì `$LASTEXITCODE`.

## 33. Bảng chuyển đổi tư duy Bash ↔ PowerShell

| Mục tiêu | Bash | PowerShell |
|---|---|---|
| Hàm xuất chuỗi dữ liệu | `printf '%s\n' "$value"` | `Write-Output $value` hoặc biểu thức object |
| Hàm báo thành công | `return 0` | Thực thi không lỗi, có thể `return` để rời hàm |
| Hàm báo lỗi để caller xử lý | `return N` rồi kiểm tra `$?` | `throw` hoặc ErrorRecord với chính sách phù hợp |
| Hàm phát số 7 như dữ liệu | `printf '7\n'; return 0` | `return 7` hoặc `Write-Output 7` |
| Thu dữ liệu | `value="$(func)"` (text, cắt LF cuối) | `$value = Function-Name` (object output) |
| Trạng thái ngay sau hàm | `code=$?` (số) | `$?` (Boolean) hoặc error handling |
| Mã thoát native | `code=$?` | `code=$LASTEXITCODE` |
| Log riêng dữ liệu | `printf ... >&2` | `Write-Verbose`/`Write-Warning`/`Write-Information` |
| Script trả mã cho CI | `exit N` ở entrypoint | `exit N` ở entrypoint |
| Thư viện được nạp vào phiên | `source file.sh` | Dot-source hoặc `Import-Module` |

**Cùng từ “return” nhưng hợp đồng khác.** Khi chuyển một hàm Bash sang PowerShell, phải phân định N là dữ liệu, status hay lỗi chấm dứt control flow; không so sánh các cú pháp chỉ vì trông giống nhau.

## 34. Thiết kế hợp đồng hàm trước khi viết code

Trước khi công khai một function trong thư viện, nên ghi rõ:

| Câu hỏi | Ví dụ hợp đồng |
|---|---|
| Hàm nhận input gì? | Một chuỗi ID, bắt buộc không rỗng |
| Thành công xuất gì? | Một object `UserRecord` (PowerShell) hoặc CSV/JSON hợp lệ (Bash) |
| Có thể có zero record không? | Zero record là kết quả thành công, không phải lỗi |
| Lỗi nào có thể xảy ra? | Input sai, không tìm thấy record, I/O error |
| Chẩn đoán đi đâu? | Stderr / PowerShell Error hoặc Information stream |
| Thành công được xác định ra sao? | Bash status 0; PowerShell hàm không throw và dữ liệu hợp lệ |
| Có side effect nào không? | Đọc file được cho phép; không thay PATH/cwd/config |
| Caller nhận lỗi bằng cách nào? | Bash `if func ...; then`; PowerShell `try/catch` |
| Có hỗ trợ output một phần không? | Nếu lỗi, không publish bản ghi dở |
| Môi trường hỗ trợ? | Bash 4+, hoặc PowerShell 5.1/7+; encoding có quy tắc |

Nếu API cần phân biệt “không tìm thấy” với “lỗi I/O”, hãy xác định riêng hai tình huống. Với Bash, có thể dùng mã `4` cho không tìm thấy và `5` cho I/O error, hoặc chỉ dùng status `0/1` kèm mã lỗi theo giao thức khác. Với PowerShell, có thể dùng object result có `Found`/`Value` cho một lookup bình thường, và `throw` khi I/O thực sự thất bại.

**Không có thiết kế duy nhất luôn đúng**; điều cốt lõi là caller không phải đoán ý nghĩa dựa vào có/không có dòng stdout hoặc một thông báo stderr bất kỳ.

## 35. Thực hành A: Bash trả dữ liệu và mã trạng thái cùng lúc

Chạy độc lập trong Bash; bài không tạo file:

```bash
get_item() {
  case ${1-} in
    10)
      printf 'item-10\n'
      return 0
      ;;
    20)
      printf 'partial-item-20\n'
      printf 'Không hoàn tất record\n' >&2
      return 7
      ;;
    *)
      printf 'Không tìm thấy item\n' >&2
      return 4
      ;;
  esac
}

for id in 10 20 30; do
  if value="$(get_item "$id")"; then
    printf 'id=%s success=<%s>\n' "$id" "$value"
  else
    code=$?
    printf 'id=%s failed code=%s partial=<%s>\n' \
      "$id" "$code" "$value" >&2
  fi
done

unset -f get_item
```

**Quan sát dự kiến:**

- `id=10` thành công, dữ liệu `item-10`.
- `id=20` có stdout `partial-item-20` nhưng status `7`; caller không coi dữ liệu là thành công.
- `id=30` không có stdout data và status `4` (không tìm thấy).

Hãy thử đổi thứ tự `code=$?` và `printf` trong nhánh `else` rồi giải thích vì sao mã đã bị thay đổi. Sau đó thử `if [[ -n $value ]]` và giải thích vì sao cách kiểm tra dựa trên độ dài chuỗi không thay được status.

## 36. Thực hành B: Bash kiểm tra bẫy status của `local`

Ví dụ có kết quả xác định, không dùng filesystem:

```bash
work_that_fails() {
  printf 'partial\n'
  return 9
}

bad() {
  local value="$(work_that_fails)"
  code=$?
  printf 'Bad status=%s, value=<%s>\n' "$code" "$value"
}

good() {
  local value
  local code

  value="$(work_that_fails)"
  code=$?
  printf 'Good status=%s, value=<%s>\n' "$code" "$value"
  return "$code"
}

bad
bad_wrapper_status=$?

good
good_wrapper_status=$?

printf 'Bad wrapper=%s; good wrapper=%s\n' \
  "$bad_wrapper_status" "$good_wrapper_status"

unset -f work_that_fails bad good
```

**Kỳ vọng:** `bad` thường báo status `0` vì `local` thành công; `good` thấy status `9` của `work_that_fails`. Ngoài ra, `bad` cuối cùng thực thi `printf` thành công, nên wrapper `bad` trả `0` nếu không `return` tường minh.

**Tự sửa:** đặt `local code` trước, rồi `code=$?` đúng vị trí; tránh để `printf` thay thế status nghiệp vụ. Nhắc lại: `local value="$(...)"` là vấn đề riêng với `return` cuối hàm.

## 37. Thực hành C: Bash giữ pipeline status và phân biệt log với dữ liệu

```bash
producer() {
  printf 'first\n'
  printf 'second\n'
  printf 'WARN: producer incomplete\n' >&2
  return 7
}

printf '%s\n' '--- Status từng lệnh của pipeline ---'
producer | cat
parts=("${PIPESTATUS[@]}")
printf 'producer=%s; cat=%s\n' "${parts[0]}" "${parts[1]}"

printf '%s\n' '--- Trạng thái tổng khi bật pipefail ---'
(
  set -o pipefail
  producer | cat
  code=$?
  printf 'pipeline=%s\n' "$code"
)

unset -f producer
```

Kết quả dự kiến có hai dòng data `first`, `second`, một dòng WARN theo stderr, và mã `producer=7`, `cat=0` theo mặc định. Với `pipefail`, pipeline trả mã khác 0.

**Câu hỏi:** nếu consumer chỉ kiểm tra xem stdout có hai dòng hay không, có phát hiện output chưa hoàn chỉnh không? Vì sao `cat` thành công không chứng minh producer đã xử lý thành công?

## 38. Thực hành D: PowerShell `return`, output ngầm và Boolean

Bài này chạy trên Windows PowerShell 5.1 và PowerShell 7+, không cần file:

```powershell
function Get-Three {
    'one'
    Write-Output 'two'
    return 'three'
}

$values = @(Get-Three)
Write-Output "Count=$($values.Count)"
Write-Output "Values=$($values -join ',')"

function Test-Something {
    return $false
}

$businessResult = Test-Something
$commandStatus = $?

Write-Output "Business value=$businessResult"
Write-Output "Command status=$commandStatus"

Remove-Item Function:Get-Three
Remove-Item Function:Test-Something
```

**Kỳ vọng:**

- `Get-Three` phát **ba** chuỗi, dù chỉ dùng một câu `return`.
- `Test-Something` phát False **như dữ liệu**.
- `$commandStatus` vẫn thường là True vì lời gọi hàm thành công.

**Tự sửa:** nếu `Get-Three` chỉ được phép trả một string duy nhất, hãy xóa hoặc suppress những output nội bộ không phải dữ liệu. Nếu cần trả ba phần tử có cấu trúc, hãy nêu rõ contract là tập ba string, không phải “một giá trị return”.

## 39. Thực hành E: PowerShell phân biệt ErrorRecord và lỗi kết thúc

```powershell
function Get-CheckedNumber {
    param([int]$Number)

    if ($Number -lt 0) {
        throw 'Số không được âm.'
    }

    return ($Number * 2)
}

try {
    $valid = Get-CheckedNumber -Number 5
    Write-Output "Valid=$valid"

    $invalid = Get-CheckedNumber -Number (-1)
    Write-Output 'Không được thực thi vì đã throw.'
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}

Remove-Item Function:Get-CheckedNumber
```

**Kỳ vọng:** giá trị `10` được nhận cho số 5. Lời gọi thứ hai ném terminating error và `catch` xử lý; `return` không được sử dụng như cách gửi “mã lỗi 2” trong PowerShell.

Hãy thử thay `throw` bằng `Write-Error '...' -ErrorAction Continue; return` và quan sát sự khác biệt trong control flow. Với API bắt buộc báo lỗi, không làm thay đổi hợp đồng chỉ để tránh `try/catch`.

## 40. Thực hành F: một native process, hai mô hình status

Ví dụ Bash, trên môi trường có Bash:

```bash
bash -c 'printf "data\n"; exit 7'
code=$?
printf 'Bash observes code=%s\n' "$code"
```

Ví dụ PowerShell, trên máy có executable `pwsh`:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'Write-Output "data"; exit 7'
$success = $?
$code = $LASTEXITCODE

Write-Output "PowerShell success=$success; native code=$code"
```

Ở cả hai bên, process con có thể in `data` trước rồi trả mã `7`. Bash caller dùng `$?` để lấy số `7`; PowerShell caller dùng `$LASTEXITCODE` để lấy số `7` và `$?` để xem Boolean thất bại. **Không dùng việc dòng data tồn tại để kết luận process con đã thành công.**

Đừng chạy trực tiếp `exit 7` trong shell cha khi thực hành nếu không có ý định kết thúc phiên; ở đây nó nằm trong process con được gọi bởi `-c` hoặc `-Command`.

## 41. Bảng chẩn đoán lỗi khi hàm trả dữ liệu và status

| Triệu chứng | Nguyên nhân phổ biến | Cách xử lý |
|---|---|---|
| Bash function in `42` nhưng caller báo thất bại | stdout data khác status `return N` | Chụp `$?` sau lời gọi |
| Bash function in lỗi nhưng status là 0 | Lệnh log/printf cuối cùng thành công | `return N` có chủ đích |
| `local x="$(func)"` báo 0 dù func lỗi | Builtin `local` che status substitution | Tách khai báo và phép gán |
| Biến lấy từ `$(func)` mất LF cuối | Command substitution loại LF cuối | Dùng pipe/file nếu cần giữ bytes |
| Binary qua biến Bash mất NUL | Biến Bash không chứa NUL | Dùng byte stream, không dùng `$(...)` |
| Pipeline Bash thành công dù producer lỗi | Status mặc định theo lệnh cuối | Chụp `PIPESTATUS`/dùng `pipefail` |
| Dữ liệu JSON/CSV có dòng INFO | Log nội bộ ghi stdout | Log stderr hoặc stream chuyên dụng |
| Caller parse nhầm lỗi là record | Gộp `2>&1` với output dữ liệu | Giữ diagnostics riêng |
| Bash library được source tự in banner | Side effect ở top-level | Không in stdout khi nạp thư viện |
| PowerShell function trả nhiều record bất ngờ | Output ngầm, `Write-Output` và `return` cùng phát | Suppress output phụ |
| PowerShell `return 7` không làm CI fail | `return` phát dữ liệu, không phải process exit code | Entry point dùng `exit n` |
| PowerShell `$false` bị coi là lỗi thực thi | Nhầm Boolean dữ liệu với `$?` | Kiểm tra business result riêng |
| `try/catch` không xử lý `Write-Error` | Non-terminating error | Dùng `-ErrorAction Stop` nếu phù hợp |
| `$LASTEXITCODE` vẫn bằng 7 sau cmdlet thành công | Biến mã native giữ trạng thái cũ | Chụp ngay sau native call |
| API PowerShell mất mảng nguyên khối | Array được enumerate qua pipeline | Thử `-NoEnumerate`/unary comma |
| File output có một phần nhưng job báo xanh | Chỉ kiểm tra file tồn tại, bỏ status | Chỉ publish sau status và validation |
| Chạy Bash function như POSIX `sh` bị lỗi | Dùng `[[ ]]`, array hoặc `local` không portable | Chọn Bash rõ hoặc viết POSIX-compatible |
| Function dùng `exit` khiến terminal đóng | Tầng library dùng cơ chế của entrypoint | Dùng `return`/`throw` phù hợp |

Khi debug, hãy hỏi lần lượt: **đã phát gì lên Success/stdout → đã ghi gì ra stderr/Error → status thực tế là gì → caller chụp status lúc nào → có tầng chuyển đổi hoặc pipeline nào che lỗi không?**

## 42. Checklist thiết kế hàm/thư viện cho tự động hóa

1. **Ghi contract output và status riêng.** Một giá trị Boolean output không tự là trạng thái thực thi.
2. **Bash `return N` chỉ dùng cho status.** Muốn trả dữ liệu, dùng stdout hoặc API output parameter có chủ đích.
3. **PowerShell `return expression` phát dữ liệu.** Muốn báo lỗi bắt buộc, dùng `throw`/error contract.
4. **Tách diagnostics khỏi dữ liệu máy đọc.** stdout/Success stream không được lẫn banner hoặc log không theo schema.
5. **Chụp status ngay:** Bash `$?` hoặc `PIPESTATUS`, PowerShell `$?` và `$LASTEXITCODE` phù hợp loại lệnh.
6. **Không dùng `local result="$(func)"` để lấy status của substitution.** Tách khai báo/assignment.
7. **Không chuyển dữ liệu nhị phân qua biến Bash.** Command substitution làm mất LF cuối và NUL không thể lưu trong biến.
8. **Không giả định pipeline báo lỗi của mọi producer** khi consumer cuối cùng thành công.
9. **Định nghĩa partial output.** Khi producer lỗi giữa chừng, caller có được phép sử dụng dữ liệu đã sinh không?
10. **Xử lý status nonzero theo tài liệu API.** Mã `1` có thể là “không tìm thấy” của công cụ search, không phải failure hạ tầng.
11. **Giữ side effect khi source/import library ở mức tối thiểu.** Không `exit` hoặc thay cwd/shell options ngoài mong đợi.
12. **Hàm PowerShell chỉ phát object cần thiết.** Suppress output không liên quan và tránh `Format-Table` trước bước dùng thuộc tính.
13. **Đừng lạm dụng `Write-Host` để trả dữ liệu.** Chọn Success stream, Information/Error/Warning theo ý định.
14. **Không ghép dữ liệu chưa tin cậy thành mã shell.** Truyền argv rõ ràng, quote biến Bash và tránh `eval`/`Invoke-Expression`.
15. **Entry point CI quyết định mã thoát cuối cùng.** Thư viện trả dữ liệu/lỗi, runner quan sát process exit code.
16. **Kiểm thử trên shell và phiên bản đích.** Bash khác POSIX `sh`; Windows PowerShell 5.1 khác PowerShell 7+ về một số hành vi native và output.

## 43. Câu hỏi tự kiểm tra và đáp án định hướng

1. Bash `return 7` có in số `7` lên stdout không?
2. Bash function không có `return` thì status thường đến từ đâu?
3. Vì sao hàm ghi `printf 'ERROR'` rồi trả mã `0` có thể khiến caller hiểu sai?
4. Hàm có stdout rỗng và status `0` có nhất thiết là thất bại không?
5. Hàm có stdout không rỗng và status `9` có phải đã thành công không?
6. Vì sao `printf` được ưu tiên hơn `echo` với dữ liệu cần parse chính xác?
7. Khi dùng `value="$(func)"`, status cần chụp lúc nào?
8. Vì sao `local value="$(func)"` có thể che status thật của `func`?
9. `"${array[@]}"` và văn bản nhiều dòng trên stdout khác nhau thế nào?
10. Command substitution làm gì với các LF ở cuối output?
11. Biến Bash có thể chứa byte NUL không?
12. Vì sao `producer | cat` có thể báo status 0 dù producer trả 7?
13. `PIPESTATUS` và `pipefail` khác nhau trong việc cung cấp trạng thái?
14. Có nên dùng `set -e` thay mọi kiểm tra lỗi của Bash function không?
15. Vì sao một thư viện được `source` không nên in banner vào stdout?
16. `return` và `exit` trong Bash khác nhau về phạm vi?
17. PowerShell `return 7` xuất data hay đặt native exit code?
18. Vì sao PowerShell function có thể phát ba giá trị dù chỉ có một `return`?
19. `Write-Output` và `Write-Host` có cùng vai trò dữ liệu không?
20. PowerShell `$?` khác Bash `$?` về kiểu nào?
21. PowerShell `$false` do function trả ra có tự khiến `$?` False không?
22. `$LASTEXITCODE` lưu điều gì và có tự reset khi chạy cmdlet không?
23. Vì sao `try/catch` không nhất thiết xử lý một `Write-Error` mặc định?
24. Muốn PowerShell caller bắt lỗi bắt buộc từ library function, nên dùng gì?
25. Vì sao `Format-Table` không nên nằm giữa pipeline dữ liệu?
26. Tại sao PowerShell array có thể trở thành nhiều output object?
27. Khi nào nên cân nhắc output parameter Bash thay vì command substitution?
28. Vì sao stdout là JSON nhưng kèm dòng `INFO` có thể gây lỗi parser?
29. Entrypoint CI lấy status từ function thế nào để trả process exit code?
30. Nêu một bài kiểm tra xác minh cả output, status và diagnostics của cùng một hàm.

**Gợi ý đáp án:** (1) không; (2) status lệnh cuối; (3) log không thay status; (4) không; (5) chưa, phải xem status; (6) `printf` có format rõ; (7) ngay sau lời gọi/gán; (8) status `local` che substitution; (9) mảng giữ ranh giới phần tử, text cần parser; (10) loại LF cuối; (11) không; (12) status pipeline thường theo lệnh cuối; (13) mảng từng lệnh so với chính sách status tổng; (14) không; (15) tránh làm bẩn dữ liệu caller; (16) hàm so với shell/process; (17) xuất data; (18) output ngầm và `Write-Output` đều phát object; (19) không; (20) Bash số, PowerShell Boolean; (21) không; (22) mã native, có thể giữ giá trị cũ; (23) lỗi non-terminating; (24) `throw` hoặc nâng `-ErrorAction Stop`; (25) tạo formatting records; (26) pipeline enumerate array; (27) khi cần kiểm soát scope/chính xác dữ liệu mà không thu text; (28) output không còn JSON thuần; (29) entrypoint kiểm tra rồi `exit n`; (30) đo dữ liệu, status và stderr/Error riêng cho cả trường hợp thành công/lỗi.

**Ghi nhớ:** **dữ liệu trả ra và trạng thái thực thi là hai thứ khác nhau**. Trong Bash, hàm phát dữ liệu bằng stdout và dùng `return N` để báo status; caller lấy dữ liệu qua pipe/`$(...)` khi phù hợp và đọc `$?` ngay. Trong PowerShell, `return expression` phát object trên Success stream, `$?` là Boolean status và `$LASTEXITCODE` là mã thoát native. Thư viện tốt phải nói rõ ba hợp đồng **dữ liệu, chẩn đoán, trạng thái**, đồng thời để entrypoint/CI quyết định kết quả cuối cùng.
