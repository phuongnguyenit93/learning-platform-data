# Chuỗi rỗng và đối số không tồn tại

Hai lời gọi `tool ""` và `tool` trông gần giống nhau, nhưng **không truyền cùng một danh sách đối số**. Lời gọi thứ nhất thường gửi **một đối số là chuỗi dài 0 ký tự**; lời gọi thứ hai gửi **không đối số nào**. Với chương trình cần phân biệt “người dùng cố ý cung cấp giá trị rỗng” và “người dùng chưa cung cấp giá trị”, khác biệt này ảnh hưởng trực tiếp đến xử lý cấu hình, kiểm tra tham số và tự động hóa.

Trong chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn phân biệt chuỗi rỗng, giá trị chưa được đặt, đối số không tồn tại và chuỗi chứa khoảng trắng. Các ví dụ thực hành sử dụng Bash, POSIX `sh`, PowerShell và CMD; đặc biệt nhấn mạnh cách **quoting và escaping** quyết định một đối số có được truyền hay không.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **không có đối số**, **một đối số rỗng**, **một đối số chỉ chứa khoảng trắng**, và **một biến chưa được đặt**.
- Dùng `"$var"`, `"$@"`, mảng và toán tử mở rộng tham số trong Bash mà không làm mất đối số rỗng.
- Phân biệt **unset** và **empty** trong Bash, kể cả khi dùng `set -u`.
- Kiểm tra sự hiện diện của tham số trong PowerShell bằng `$PSBoundParameters` và phân biệt `''`, `$null`, không truyền tham số.
- Hiểu giới hạn khi chuyển chuỗi rỗng sang **chương trình native** từ các phiên bản PowerShell hoặc từ CMD.
- Thiết kế script không nhầm giá trị rỗng hợp lệ với lỗi thiếu tham số, không làm lộ hoặc biến dạng dữ liệu do quoting sai.

## 2. Bốn trạng thái thường bị nhầm lẫn

Giả sử chương trình `tool` nhận tham số thứ nhất là tên cấu hình. Hãy phân biệt:

| Lệnh hoặc giá trị | Điều muốn biểu đạt | Số đối số thường thấy |
| --- | --- | --- |
| `tool` | Không cung cấp đối số | `0` |
| `tool ""` | Cung cấp một chuỗi rỗng | `1`, độ dài `0` |
| `tool " "` | Cung cấp một dấu cách | `1`, độ dài `1` |
| `tool "a b"` | Cung cấp một đối số chứa dấu cách | `1`, độ dài `3` |

Hai ký hiệu `""` trong câu lệnh là **cú pháp quoting**: chúng cho shell biết có một từ/đối số hợp lệ dù nội dung từ đó không có ký tự nào. Chính hai dấu nháy **không phải dữ liệu** mà chương trình cuối cùng nhận được trong cơ chế truyền đối số thông thường của Bash.

```text
Lời gọi ở shell                       Danh sách đối số chương trình nhận

tool                        ────────► []
tool ""                     ────────► [""]
tool " "                    ────────► [" "]
tool "x" "" "y"              ────────► ["x", "", "y"]
```

**Phân biệt ba khái niệm:**

1. **Đối số không tồn tại:** không có phần tử nào tại vị trí đó trong danh sách đối số.
2. **Chuỗi rỗng:** có một phần tử, nhưng độ dài bằng `0`.
3. **Biến chưa được đặt:** tên biến không có giá trị trong phạm vi hiện tại; cách mở rộng biến này thành đối số phụ thuộc shell và quoting.

Một ứng dụng có thể xem cả ba là tương đương theo quy tắc nghiệp vụ của nó, nhưng đó là **quyết định của ứng dụng**, không phải điều shell bắt buộc.

## 3. Bash: kiểm tra số lượng và nội dung đối số

Để quan sát danh sách đối số mà **không cần cài chương trình ngoài**, tạo một hàm Bash:

```bash
show_args() {
  printf 'Số đối số: %d\n' "$#"

  local index=0
  local arg
  for arg in "$@"; do
    index=$((index + 1))
    printf '  [%d] độ dài=%d, giá trị=<%s>\n' \
      "$index" "${#arg}" "$arg"
  done
}

show_args
show_args ""
show_args " "
show_args "đầu" "" "cuối"
```

Kết quả chính:

```text
Số đối số: 0

Số đối số: 1
  [1] độ dài=0, giá trị=<>

Số đối số: 1
  [1] độ dài=1, giá trị=< >

Số đối số: 3
  [1] độ dài=3, giá trị=<đầu>
  [2] độ dài=0, giá trị=<>
  [3] độ dài=4, giá trị=<cuối>
```

`$#` là số đối số truyền vào hàm; `"$@"` mở rộng thành **một đối số riêng cho mỗi tham số có mặt**, kể cả tham số rỗng. Nếu không có tham số nào, `"$@"` mở rộng thành **0 đối số**, không phải một chuỗi rỗng.

**Lưu ý về số ký tự:** độ dài `đầu = 3`, `cuối = 4` ở ví dụ giả định Bash chạy với locale Unicode/UTF-8 phù hợp. Khi đặt `LC_ALL=C` hoặc dùng locale khác, `${#arg}` có thể đếm theo cách khác với ký tự Unicode đa byte. Điều quan trọng của bài là **số đối số** và việc phần tử rỗng có độ dài `0`.

### 3.1. `""` và `''` trong Bash đều tạo một đối số rỗng

```bash
show_args ""
show_args ''

# Dấu cách trong dấu nháy KHÔNG phải chuỗi rỗng
show_args " "
```

Trong hai lời gọi đầu, shell loại bỏ cú pháp quote nhưng **giữ sự hiện diện của một từ rỗng**. Dấu nháy đơn và kép khác nhau khi bên trong có ký tự mở rộng như `$`, nhưng cả `''` lẫn `""` đều biểu diễn chuỗi rỗng.

Ví dụ với ký tự escape:

```bash
value='abc'
show_args '$value'   # Nội dung 6 ký tự: $value
show_args "$value"   # Nội dung abc
show_args "\$value"  # Nội dung $value
```

Backslash trước `$` trong double quote ngăn Bash mở rộng biến. Đừng hiểu ký tự `\` có cùng quy tắc trong PowerShell hoặc CMD.

## 4. Bash: vì sao biến rỗng có thể tạo 0 hoặc 1 đối số?

```bash
empty=''

show_args "$empty"  # 1 đối số, chuỗi rỗng
show_args $empty    # 0 đối số
show_args ""        # 1 đối số, chuỗi rỗng
```

Khi `$empty` **không được quote**, trong một lời gọi lệnh thông thường, phần mở rộng rỗng có thể bị loại bỏ ở bước tạo từ/đối số (*word splitting/field removal*). Khi dùng `"$empty"`, Bash giữ lại **một đối số**, kể cả giá trị rỗng.

Một biến chưa được đặt có hành vi tương tự trong điều kiện Bash không bật chế độ báo lỗi biến chưa đặt:

```bash
unset missing

show_args "$missing"  # Thường: 1 đối số rỗng
show_args $missing    # Thường: 0 đối số
```

**Nhưng đừng đồng nhất hai trạng thái:** `empty=''` nghĩa là biến **đã được đặt** với giá trị rỗng; `unset missing` nghĩa là biến **không được đặt**. Chúng có thể tạo cùng kết quả sau một phép mở rộng, nhưng không có cùng ý nghĩa về cấu hình.

### 4.1. Một từ có phần không rỗng thì vẫn tồn tại

```bash
empty=''
show_args "prefix${empty}suffix"  # Một đối số: prefixsuffix
show_args prefix${empty}suffix    # Cũng có thể là một đối số: prefixsuffix
```

Phép mở rộng biến rỗng **không xóa toàn bộ từ** nếu từ đó còn các ký tự khác. Tuy nhiên, với dữ liệu bất kỳ có khoảng trắng hoặc wildcard, cách viết không quote vẫn có thể gây tách từ hoặc glob. Hãy quote khi muốn giữ ranh giới đối số.

### 4.2. Chỉ có khoảng trắng không phải giá trị rỗng

```bash
space=' '
show_args "$space"    # 1 đối số chứa một dấu cách
show_args $space      # Có thể thành 0 đối số vì word splitting
show_args "  "        # 1 đối số chứa hai dấu cách
```

Với tham số đường dẫn, tùy chọn CLI, dòng CSV hoặc trường cấu hình, **độ dài 0** và **một hoặc nhiều dấu cách** có thể mang nghĩa khác nhau. Không tự ý `trim` dữ liệu nếu hợp đồng chương trình yêu cầu giữ nguyên.

## 5. Bash: `"$@"`, `"$*"` và mảng rỗng

Khi viết script nhận nhiều tham số, khác biệt lớn nhất nằm ở `"$@"` và `"$*"`:

```bash
(
  set -- "đầu" "" "cuối"

  show_args "$@"  # 3 đối số, giữ phần tử rỗng ở giữa
  show_args "$*"  # 1 đối số, ghép tất cả phần tử
)
```

Trong Bash, `"$*"` nối các positional parameters thành **một chuỗi**, thường dùng ký tự đầu của `IFS` làm dấu phân cách. Nó làm mất cấu trúc ban đầu của danh sách, vì vậy **không dùng `"$*"` để chuyển tiếp nguyên vẹn đối số**.

Ví dụ hai trường hợp biên:

```bash
(
  set --
  show_args "$@"  # 0 đối số

  set -- ""
  show_args "$@"  # 1 đối số rỗng
)
```

Đây là một phép kiểm tra mạnh để phân biệt **không có phần tử** với **một phần tử có giá trị rỗng**.

### 5.1. Mảng Bash cũng phải giữ phần tử rỗng

```bash
values=('alpha' '' 'omega')
show_args "${values[@]}"  # 3 đối số

values=()
show_args "${values[@]}"  # 0 đối số
```

`"${values[@]}"` giữ số phần tử và nội dung từng phần tử. Đây là cách phù hợp để truyền danh sách tham số, kể cả tên tệp chứa khoảng trắng và những trường rỗng có chủ ý.

```bash
file='báo cáo cuối.txt'
args=('--output' "$file" '--label' '')
show_args "${args[@]}"
```

Kết quả có **4 đối số**, với đối số cuối là chuỗi rỗng. Nếu chuyển mảng thành một chuỗi dài rồi cho shell tự tách, bạn sẽ không thể khôi phục đáng tin cậy các ranh giới và phần tử rỗng.

**Lưu ý:** Các ví dụ `values=(...)` là cú pháp **Bash**, không phải POSIX `sh`. Phần mềm cần tương thích POSIX nên dùng positional parameters và `"$@"`.

## 6. Bash: một tham số “không có” hay “có nhưng rỗng”?

Giả sử hàm nhận đối số thứ nhất tùy chọn. Đừng dùng duy nhất `-z "$1"` để kiểm tra nó **có được truyền hay không**: kiểm tra đó thường chỉ hỏi chuỗi sau mở rộng có độ dài 0.

**Cách 1: kiểm tra số đối số**

```bash
inspect_first() {
  if (( $# == 0 )); then
    printf 'Không truyền đối số thứ nhất\n'
  elif [[ -z $1 ]]; then
    printf 'Đã truyền đối số thứ nhất, nhưng là chuỗi rỗng\n'
  else
    printf 'Đối số thứ nhất: <%s>\n' "$1"
  fi
}

inspect_first
inspect_first ""
inspect_first " "
inspect_first "hello"
```

`$#` cho biết đối số có xuất hiện hay không. Điều kiện `[[ -z $1 ]]` chỉ được đánh giá **sau** khi xác nhận tồn tại ít nhất một đối số. Trong Bash, `-z` chỉ kiểm tra **độ dài chuỗi bằng 0**; chuỗi `" "` không rỗng.

**Cách 2: dùng parameter expansion để kiểm tra sự hiện diện**

```bash
inspect_presence() {
  if [[ -n ${1+x} ]]; then
    printf 'Có đối số thứ nhất (có thể rỗng)\n'
  else
    printf 'Không có đối số thứ nhất\n'
  fi
}

inspect_presence
inspect_presence ""
```

`${1+x}` trả về `x` nếu positional parameter số 1 **được đặt**, kể cả khi nó chứa chuỗi rỗng; nếu tham số không có thì kết quả rỗng. Đây là kỹ thuật hữu ích khi muốn phân biệt **presence** với **value**.

### 6.1. Biến chưa được đặt và biến đã đặt nhưng rỗng

```bash
unset config
printf 'config có được đặt? <%s>\n' "${config+x}"    # <>

config=''
printf 'config có được đặt? <%s>\n' "${config+x}"    # <x>
printf 'Độ dài config: %d\n' "${#config}"             # 0
```

Trong Bash hiện đại, `[[ -v config ]]` cũng kiểm tra xem biến có được đặt hay không. Không dùng `[[ -z $config ]]` để kết luận chắc rằng biến chưa tồn tại, vì biến rỗng cũng cho kết quả đúng.

## 7. Bash: giá trị mặc định `-` khác `:-`

Các phép mở rộng tham số giúp xử lý có chủ đích trạng thái **unset** và **empty**:

| Cú pháp | Khi biến **unset** | Khi biến đã đặt bằng `''` | Khi biến có giá trị |
| --- | --- | --- | --- |
| `${v-default}` | Dùng `default` | Giữ `''` | Giữ giá trị |
| `${v:-default}` | Dùng `default` | Dùng `default` | Giữ giá trị |
| `${v+x}` | `''` | `x` | `x` |
| `${v:+x}` | `''` | `''` | `x` |
| `${v:=default}` | Gán và dùng `default` | Gán và dùng `default` | Giữ giá trị |
| `${v:?message}` | Báo lỗi | Báo lỗi | Giữ giá trị |

Thực hành:

```bash
unset label
printf 'Unset / - : <%s>\n' "${label-mặc_định}"
printf 'Unset / :-: <%s>\n' "${label:-mặc_định}"

label=''
printf 'Empty / - : <%s>\n' "${label-mặc_định}"
printf 'Empty / :-: <%s>\n' "${label:-mặc_định}"
```

Kết quả sau khi `label=''`: `${label-mặc_định}` tạo **chuỗi rỗng**, còn `${label:-mặc_định}` tạo `mặc_định`.

Đây là khác biệt quan trọng khi thiết kế cấu hình:

- Một biến **không tồn tại** có thể nghĩa là “dùng thiết lập mặc định”.
- Một biến **đã có nhưng rỗng** có thể nghĩa là “cố ý vô hiệu hóa tùy chọn”.
- Nếu dùng `:-` trong trường hợp thứ hai, bạn sẽ vô tình **ghi đè ý định của người dùng** bằng giá trị mặc định.

### 7.1. Cẩn thận với `set -u`

```bash
(
  set -u
  unset missing

  # Dùng giá trị thay thế có kiểm soát:
  printf '<%s>\n' "${missing-}"

  # Kiểm tra positional parameter mà không đọc trực tiếp $1:
  set --
  printf 'Có arg1? <%s>\n' "${1+x}"
)
```

Với `set -u` (`nounset`), việc đọc trực tiếp một biến chưa đặt như `"$missing"` hoặc `"$1"` khi không có đối số **có thể khiến Bash báo lỗi và dừng script**. Các dạng `${missing-}` và `${1+x}` giúp kiểm tra mà không truy cập sai.

Ví dụ dùng `(...)` để bật `set -u` **chỉ trong subshell thử nghiệm**, tránh thay đổi hành vi của terminal đang làm việc sau khi chạy ví dụ.

`"$@"` vẫn là cách an toàn để chuyển tiếp positional parameters khi **không có đối số**; nó tạo 0 đối số. Khi bật `set -u` trong script thật, hãy kiểm tra những biến bắt buộc ngay từ đầu và cung cấp thông báo lỗi rõ ràng.

## 8. POSIX `sh`: giữ nguyên đối số rỗng khi chuyển tiếp

POSIX `sh` không có indexed array giống Bash, nhưng hỗ trợ positional parameters và `"$@"`:

```sh
show_posix_args() {
  printf 'Số đối số: %s\n' "$#"
  index=0
  for value in "$@"; do
    index=$((index + 1))
    printf '[%s] <%s>\n' "$index" "$value"
  done
}

show_posix_args
show_posix_args ''
show_posix_args 'a' '' 'b'
```

Nếu hàm hoặc script nhận số lượng đối số không cố định, chuyển tiếp bằng:

```sh
# Truyền mỗi đối số thành một thành phần riêng biệt
some_command "$@"
```

`some_command` chỉ là tên minh họa, phải thay bằng lệnh thật. Không dùng `$*` hoặc `$@` **không quote** khi cần giữ nguyên mọi phần tử rỗng và dấu cách. Trong POSIX `sh`, cách kiểm tra sự hiện diện `${1+x}` cũng hữu ích khi xử lý tham số đầu tiên tùy chọn.

## 9. Command substitution: lệnh có thể in rỗng nhưng đối số vẫn tồn tại

Trong Bash, `$(...)` thực thi lệnh phía trong và thay bằng **stdout** của lệnh đó:

```bash
show_args "$(printf '')"   # 1 đối số rỗng
show_args $(printf '')     # Thường 0 đối số
```

Đây là cùng nguyên tắc với biến rỗng: **quoting** quyết định kết quả rỗng có còn là một đối số hay không.

```bash
value="$(printf 'abc\n\n')"
show_args "$value"
```

Bash loại bỏ các ký tự xuống dòng **ở cuối** đầu ra của command substitution, nên ví dụ trên nhận `abc`, không phải `abc` kèm hai newline. Nếu dữ liệu cần bảo toàn từng byte, **đừng dùng command substitution để làm kênh lưu dữ liệu nhị phân**: biến shell không lưu được byte NUL.

Đối với tên tệp có dấu cách, newline hoặc ký tự lạ, không dựng danh sách bằng `files=$(find ...)` rồi tách chuỗi. Hãy dùng giao thức phân tách an toàn theo công cụ (ví dụ dữ liệu NUL-delimited với các tiện ích hỗ trợ) và cách đọc phù hợp, hoặc xử lý trực tiếp từng tệp.

## 10. PowerShell: `''`, `$null` và tham số không được cung cấp

Trong PowerShell, `''` là **một đối tượng chuỗi rỗng**, còn `$null` biểu thị không có giá trị. **Không truyền tham số** lại là một trạng thái khác: một parameter có thể chưa được binding hoặc đang dùng giá trị mặc định.

```powershell
$empty = ''
$nothing = $null
$space = ' '

$empty.Length                  # 0
$null -eq $nothing             # True
$empty -eq ''                   # True
$space.Length                  # 1
[string]::IsNullOrEmpty($empty)   # True
[string]::IsNullOrEmpty($nothing) # True
```

`[string]::IsNullOrEmpty(...)` cố ý **gộp** `$null` và `''` thành cùng một kết quả. Đó là thao tác phù hợp khi yêu cầu chỉ là “không có nội dung”, nhưng **không đủ** để xác định một tham số có được người dùng truyền hay không.

### 10.1. Quan sát đối số chưa khai báo trong hàm

```powershell
function Show-Args {
    "Số đối số: $($args.Count)"

    for ($i = 0; $i -lt $args.Count; $i++) {
        $value = $args[$i]
        if ($null -eq $value) {
            "  [$($i + 1)] <NULL>"
        }
        else {
            "  [$($i + 1)] độ dài=$($value.ToString().Length), giá trị=<$value>"
        }
    }
}

Show-Args
Show-Args ''
Show-Args ' '
Show-Args 'đầu' '' 'cuối'
```

Trong ví dụ này, `$args` là **biến tự động** chứa những đối số positional **chưa được ràng buộc vào parameter đã khai báo**. Vì hàm không khai báo `param(...)`, nó có thể dùng `$args` để minh họa số đối số và giá trị rỗng.

Nếu một hàm đã có **named parameter**, đừng dùng `$args.Count` để suy ra số parameter đã được truyền; các giá trị đã bind vào parameter khai báo không nhất thiết xuất hiện trong `$args`.

### 10.2. Kiểm tra parameter đã được truyền bằng `$PSBoundParameters`

```powershell
function Inspect-Value {
    param([AllowNull()][object]$Value)

    if (-not $PSBoundParameters.ContainsKey('Value')) {
        'Không truyền parameter Value'
    }
    elseif ($null -eq $Value) {
        'Đã truyền Value, giá trị là $null'
    }
    elseif ($Value -is [string] -and $Value.Length -eq 0) {
        'Đã truyền Value, giá trị là chuỗi rỗng'
    }
    else {
        "Đã truyền Value: <$Value>"
    }
}

Inspect-Value
Inspect-Value -Value ''
Inspect-Value -Value $null
Inspect-Value -Value ' '
```

`$PSBoundParameters.ContainsKey('Value')` trả lời câu hỏi **người gọi có bind parameter này hay không**. Sau đó mới kiểm tra `$null` hoặc độ dài chuỗi. Kỹ thuật này cũng hữu ích khi function có giá trị mặc định: **giá trị hiện tại của biến không tự chứng minh người dùng đã truyền parameter**.

Với parameter có khai báo kiểu `[string]`, PowerShell có thể thực hiện **chuyển đổi kiểu khi binding** (ví dụ đối tượng `$null` không giống giá trị nguyên thủy ở mọi ngữ cảnh). Dùng `[object]` trong ví dụ trên để phân biệt các trạng thái một cách rõ ràng. Với mandatory parameter hoặc validation attribute, shell còn có thể từ chối chuỗi rỗng trước khi code trong hàm chạy; hãy thiết kế quy tắc xác thực theo yêu cầu API.

### 10.3. Khoảng trắng không phải rỗng

```powershell
$blank = '   '
[string]::IsNullOrEmpty($blank)      # False
[string]::IsNullOrWhiteSpace($blank) # True
```

`IsNullOrWhiteSpace` phù hợp khi muốn xem chuỗi chỉ có whitespace là không có nội dung. Nếu khoảng trắng là dữ liệu hợp lệ, sử dụng kiểm tra này sẽ làm mất phân biệt giữa trường rỗng và trường chứa dấu cách.

## 11. PowerShell: array rỗng và việc chuyển đối số bằng splatting

```powershell
$noArguments = @()
$threeArguments = @('đầu', '', 'cuối')

Show-Args @noArguments     # Không truyền phần tử nào
Show-Args @threeArguments  # Ba phần tử, bao gồm chuỗi rỗng
```

`@name` trong vị trí lời gọi trên là **splatting**: PowerShell trải các phần tử array thành các đối số riêng cho lệnh. Nó phù hợp khi muốn giữ cấu trúc danh sách hơn là ghép toàn bộ lệnh thành một chuỗi văn bản.

Trong pipeline, có thêm một sự khác biệt: **array rỗng** thường không xuất phần tử nào, còn `''` là **một giá trị chuỗi rỗng**. Nếu hàm/command cần **một collection như một đối tượng** thay vì liệt kê từng phần tử, phải xem cách PowerShell xử lý output và dùng cách truyền/return thích hợp (ví dụ `Write-Output -NoEnumerate` khi phù hợp).

**Không đồng nhất PowerShell function với chương trình native.** Cơ chế binding và chuyển tham số tới `.exe` hoặc các chương trình ngoài có khác biệt theo phiên bản.

### 11.1. Truyền chuỗi rỗng đến chương trình native trên Windows

Trong PowerShell 7.3 trở lên, chế độ truyền đối số native được cải thiện để giữ **đối số chuỗi rỗng** theo các chế độ hỗ trợ. Các chế độ được điều khiển qua `$PSNativeCommandArgumentPassing` (như `Standard`, `Windows`, `Legacy`).

Windows PowerShell 5.1 và chế độ `Legacy` có các quy tắc xử lý quoting/native arguments cũ, trong đó **một đối số rỗng có thể không tới được chương trình đích đúng như bạn nghĩ**. Ở chế độ `Windows` của PowerShell mới, một số loại tệp gọi qua cơ chế tương thích, như `.cmd` và `.bat`, vẫn có thể dùng cách truyền cũ.

Để kiểm tra thực tế khi máy đã cài Python:

```powershell
# Python chỉ là công cụ kiểm tra tùy chọn; nếu không cài thì bỏ qua.
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'x'
```

Kết quả lý tưởng là `['', 'x']`: hai đối số và phần tử đầu rỗng. Nếu kết quả khác, hãy kiểm tra phiên bản PowerShell, `Get-Command python`, chế độ native argument passing và cách Python được gọi trên máy. **Đừng suy từ kết quả khi gọi hàm PowerShell sang việc gọi mọi executable native.**

Trong PowerShell 7.3+, có thể kiểm tra biến cấu hình:

```powershell
$PSVersionTable.PSVersion
Get-Variable -Name PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

Trên Windows PowerShell 5.1, biến cấu hình thứ hai có thể không tồn tại. Khi cần tính chính xác của đối số rỗng trong tự động hóa liên nền tảng, hãy **kiểm thử argv ngay trong chương trình đích**.

## 12. CMD: `%1` khác `%~1`, nhưng cơ chế quoting có giới hạn

Trong một batch file `.cmd` hoặc `.bat`, `%1` là biểu diễn văn bản của đối số thứ nhất; `%~1` loại bỏ một lớp dấu nháy bao quanh nếu có.

Ví dụ tạo một tệp thử nghiệm tên `show-arg.cmd`:

```bat
@echo off
setlocal
echo Raw argument 1 = [%1]
echo Unquoted arg 1 = [%~1]
if "%~1"=="" echo Argument 1 is missing or empty
endlocal
```

Gọi từ CMD tương tác:

```bat
show-arg.cmd
show-arg.cmd ""
show-arg.cmd " "
```

Quan sát:

| Lời gọi | `%1` trong batch | `%~1` trong batch |
| --- | --- | --- |
| Không truyền đối số | Chuỗi rỗng | Chuỗi rỗng |
| Truyền `""` | Thường còn dấu nháy `""` | Chuỗi rỗng |
| Truyền `" "` | Thường là `" "` | Một dấu cách |

Vì thế, phép kiểm tra `if "%~1"==""` **gộp trường hợp không có đối số và đối số rỗng**. Nếu chương trình cần phân biệt hai trường hợp, phải xem raw argument, cú pháp gọi và quy tắc parser của chính chương trình; không cố biến `%~1` thành phép kiểm tra sự hiện diện.

**Lưu ý quan trọng với CMD:** `%1` và `%~1` là cú pháp của **batch**, không phải cách mà mọi chương trình `.exe` đọc đối số. Windows truyền một **command-line string** tới chương trình native; runtime của chương trình sẽ phân tích nó thành danh sách đối số theo quy tắc riêng. Cách escape/quote có thể khác giữa CMD, PowerShell và thư viện đích.

Trong CMD, `set "NAME="` thường có tác dụng **xóa biến môi trường** `NAME`, không biểu diễn một biến môi trường đã đặt với chuỗi rỗng theo cách Bash `export NAME=''` làm được. Đừng dùng cú pháp biến môi trường của CMD để suy ra số đối số một chương trình nhận.

## 13. Lỗi thường gặp khi xử lý tham số tùy chọn

| Triệu chứng | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| Bash thấy `argc=0` dù muốn gửi chuỗi rỗng | Mở rộng `$empty` không quote | Dùng `"$empty"` nếu cần một đối số rỗng |
| Bash làm mất phần tử rỗng giữa danh sách | Ghép array thành chuỗi hoặc dùng `"$*"` | Dùng `"${array[@]}"` hoặc `"$@"` |
| Bash báo lỗi unbound variable | `set -u` và đọc biến/`$1` chưa tồn tại | Kiểm tra `$#`, `${1+x}`, `${name-}` trước khi đọc |
| Giá trị cấu hình rỗng bị thay thành mặc định | Dùng `${v:-default}` nhưng rỗng có ý nghĩa riêng | Dùng `${v-default}` nếu chỉ muốn mặc định khi unset |
| Script coi chuỗi `" "` như rỗng | Tự trim/normalize trước khi xác thực | Xác định rõ whitespace có hợp lệ không |
| PowerShell không phân biệt `$null` và `''` | Dùng `IsNullOrEmpty` cho mọi trường hợp | Kiểm tra `$null` và độ dài riêng khi cần |
| PowerShell function không biết parameter đã được gửi | Suy từ giá trị biến hoặc `$args.Count` | Dùng `$PSBoundParameters.ContainsKey(...)` |
| Array PowerShell rỗng không tạo output pipeline | Collection được liệt kê thành 0 phần tử | Phân biệt collection object với từng phần tử |
| PowerShell gọi `.exe` làm mất đối số rỗng | Quy tắc native arguments cũ hoặc chế độ Legacy | Kiểm tra phiên bản, mode và argv phía chương trình đích |
| CMD gộp `""` với không truyền đối số | `%~1` loại bỏ dấu nháy | Xem raw `%1`, và hợp đồng parsing của ứng dụng |

### 13.1. Không thay chuỗi rỗng bằng đối số giả nếu chưa có hợp đồng

Một số script “sửa” lỗi bằng cách tự thay `''` thành dấu gạch ngang `-`, dấu cách `" "` hoặc chuỗi `NONE`. Điều này chỉ an toàn khi chương trình đích **công bố rõ** quy ước đó. Nếu không, nó làm thay đổi dữ liệu: ví dụ một đường dẫn rỗng có thể có nghĩa “không chọn file”, nhưng `" "` lại là tên file có khoảng trắng.

Tốt nhất, ứng dụng phải có hợp đồng rõ ràng: **thiếu tùy chọn** nghĩa gì, **tùy chọn có giá trị rỗng** nghĩa gì, và **giá trị whitespace** có được chấp nhận không.

## 14. Thiết kế hàm nhận tham số an toàn

Trong Bash, một hàm có thể xử lý ba trạng thái theo ý định:

```bash
process_label() {
  if (( $# == 0 )); then
    printf 'Dùng nhãn mặc định\n'
    return 0
  fi

  if [[ -z $1 ]]; then
    printf 'Đã truyền nhãn rỗng: cố ý không có nhãn\n'
    return 0
  fi

  printf 'Nhãn được chọn: <%s>\n' "$1"
}

process_label
process_label ''
process_label 'alpha'
```

Thứ tự kiểm tra có chủ đích: trước tiên là **sự hiện diện**, sau đó mới là **giá trị**. Hàm không phải đoán có bao nhiêu đối số từ việc đọc một chuỗi rỗng.

Trong PowerShell, sử dụng named parameter để thể hiện cùng hợp đồng:

```powershell
function Set-DemoLabel {
    param([AllowNull()][object]$Label)

    if (-not $PSBoundParameters.ContainsKey('Label')) {
        'Dùng nhãn mặc định'
    }
    elseif ($null -eq $Label) {
        'Đã truyền null: xử lý theo hợp đồng'
    }
    elseif ($Label -is [string] -and $Label.Length -eq 0) {
        'Đã truyền nhãn rỗng: cố ý không có nhãn'
    }
    else {
        "Nhãn được chọn: <$Label>"
    }
}

Set-DemoLabel
Set-DemoLabel -Label ''
Set-DemoLabel -Label 'alpha'
```

Đây là minh họa thiết kế API, không áp đặt “nhãn rỗng = tắt nhãn” cho mọi ứng dụng. Với tham số có kiểm tra kiểu nghiêm ngặt hơn, thêm validation theo yêu cầu và viết test cho các trường hợp biên.

## 15. Bài tập có lời giải

### Bài 1 — Dự đoán `argc` trong Bash

```bash
value=''
show_args
show_args "$value"
show_args $value
```

**Câu hỏi:** Ba lần gọi nhận bao nhiêu đối số?

**Đáp án:** Lần lượt **0, 1, 0**. Dấu nháy kép giữ một đối số rỗng; phép mở rộng không quote có thể bị loại khỏi danh sách.

### Bài 2 — Giữ rỗng ở giữa danh sách

```bash
set -- 'A' '' 'C'
show_args "$@"
show_args "$*"
```

**Câu hỏi:** Hai lần gọi khác nhau thế nào?

**Đáp án:** `"$@"` truyền **3 đối số**, gồm một đối số rỗng ở giữa. `"$*"` truyền **1 đối số** chứa các phần tử đã ghép theo `IFS`; ranh giới của danh sách cũ không còn được bảo toàn.

### Bài 3 — Cấu hình unset khác empty

```bash
unset mode
printf '<%s>\n' "${mode-default}"
mode=''
printf '<%s>\n' "${mode-default}"
printf '<%s>\n' "${mode:-default}"
```

**Đáp án:** In `<default>`, sau đó `<>`, cuối cùng `<default>`. `${mode-default}` chỉ chọn mặc định nếu `mode` chưa được đặt; `${mode:-default}` còn chọn mặc định khi `mode` rỗng.

### Bài 4 — Tham số PowerShell đã được bind chưa?

```powershell
function Check-Demo {
    param([AllowNull()][object]$Value)
    $PSBoundParameters.ContainsKey('Value')
}

Check-Demo
Check-Demo -Value ''
Check-Demo -Value $null
```

**Đáp án:** Kết quả lần lượt là `False`, `True`, `True`. `ContainsKey` kiểm tra việc tham số có được **cung cấp** hay không, không kiểm tra nội dung rỗng hay `$null`.

### Bài 5 — Chỉ một dấu cách có được coi là rỗng?

**Bash:**

```bash
show_args ' '
```

**PowerShell:**

```powershell
' '.Length
[string]::IsNullOrWhiteSpace(' ')
```

**Đáp án:** Bash truyền một đối số độ dài **1**. PowerShell cũng thấy độ dài **1**, dù `IsNullOrWhiteSpace` trả `True`. “Không có nội dung hữu ích” theo quy tắc whitespace khác với “chuỗi độ dài 0”.

### Bài 6 — Kiểm tra đối số rỗng của chương trình native

Một chương trình Python được gọi qua PowerShell:

```powershell
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'test'
```

**Câu hỏi:** Vì sao trên một số môi trường bạn có thể nhận `['test']` thay vì `['', 'test']`?

**Đáp án:** Một số phiên bản/chế độ PowerShell cũ có quy tắc truyền đối số native làm mất chuỗi rỗng. Cần kiểm tra phiên bản PowerShell, chế độ native argument passing, cách chương trình được tìm qua `PATH` và danh sách argv thực tế phía đích. Nếu Python không có sẵn, không cần cài chỉ để làm bài; có thể kiểm tra bằng một chương trình sẵn có có khả năng in số đối số.

### Bài 7 — Batch và `%~1`

Tệp `.cmd` dùng:

```bat
if "%~1"=="" echo Khong co noi dung
```

**Câu hỏi:** Câu điều kiện này có đủ để phân biệt không truyền đối số với truyền `""` không?

**Đáp án:** Không. `%~1` bỏ dấu nháy bao quanh nên có thể rỗng trong cả hai trường hợp. Muốn phân biệt phải kiểm tra thêm cách `%1` được biểu diễn và hợp đồng parsing của batch/chương trình, không dựa riêng vào `%~1`.

## 16. Ghi nhớ

- **Không có đối số** và **một đối số rỗng** là hai trạng thái khác nhau. Dấu nháy `""` hoặc `''` trong Bash giữ sự hiện diện của đối số có độ dài 0.
- **Bash:** `"$var"` giữ một đối số dù biến rỗng, còn `$var` không quote có thể biến mất; `"$@"` và `"${array[@]}"` giữ nguyên số phần tử và đối số rỗng.
- **Unset khác empty.** Dùng `$#`, `${1+x}`, `${v-default}` và `${v:-default}` phù hợp; với `set -u`, đừng đọc trực tiếp biến hoặc positional parameter chưa được đặt.
- **PowerShell:** Phân biệt `''`, `$null` và parameter không được bind bằng `$PSBoundParameters`. Chương trình native có thể nhận đối số rỗng khác nhau tùy phiên bản và chế độ truyền đối số.
- **CMD:** `%~1` có thể làm mất phân biệt giữa thiếu đối số và đối số `""`; cách parse command line của Windows còn phụ thuộc chương trình đích.
- **Khi tự động hóa**, hãy kiểm tra số đối số và giá trị tại chính chương trình đích; đừng tự ý thay `''` bằng dấu cách hay chuỗi giả, và đừng đánh giá lại dữ liệu đầu vào thành câu lệnh shell.
