# Xóa biến và phân biệt với gán chuỗi rỗng

Hai lệnh Bash sau đều có thể khiến `printf '<%s>\n' "$APP_MODE"` in ra `<>`:

~~~bash
unset APP_MODE
APP_MODE=''
~~~

Tuy nhiên, chúng tạo ra **hai trạng thái khác nhau**. `unset APP_MODE` khiến biến **không tồn tại**, còn `APP_MODE=''` khiến biến **vẫn tồn tại nhưng chứa chuỗi rỗng**. Sự khác biệt ảnh hưởng đến cách chọn giá trị mặc định, kiểm tra cấu hình, xuất biến sang tiến trình con và xử lý đối số CLI.

Trong chương **Biến môi trường** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, bài này giải thích cách xóa biến, gán giá trị rỗng, xác định trạng thái thực tế và truyền đúng môi trường cho chương trình con. Đồng thời, bạn sẽ thấy vì sao cùng một phép gán rỗng có thể mang ý nghĩa khác nhau giữa Bash, PowerShell, Windows Command Prompt và Python.

> **Phạm vi:** Quy tắc `unset`, `export` và parameter expansion trình bày theo **Bash**. Các phần PowerShell có lưu ý phiên bản; không sao chép nguyên cú pháp của một shell sang shell khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **unset** (chưa được định nghĩa), **set-empty** (đã gán chuỗi rỗng) và **set-nonempty** (đã gán giá trị khác rỗng).
- Dùng `unset`, `NAME=''`, `export` và `export -n` đúng mục đích trong Bash.
- Kiểm tra **sự tồn tại** của biến, kể cả khi giá trị rỗng hoặc shell bật `set -u`.
- Phân biệt `${NAME-default}` với `${NAME:-default}`; thiết kế chính sách cho cấu hình thiếu hoặc rỗng.
- Hiểu tiến trình con nhận **biến môi trường nào**, thay vì chỉ xem đầu ra trong shell cha.
- Xóa biến môi trường và kiểm tra giá trị rỗng trong PowerShell, `cmd.exe` và Python.
- Tránh lỗi truyền đối số rỗng, xóa nhầm `PATH` và xử lý biến nhạy cảm sai cách.

## 2. Ba trạng thái dữ liệu khác nhau

Một biến shell thông thường trong Bash có ba trạng thái:

| Trạng thái | Ví dụ Bash | Có tên biến? | Giá trị |
| --- | --- | --- | --- |
| **Unset** | `unset APP_MODE` | Không | Không có giá trị |
| **Set-empty** | `APP_MODE=''` | Có | Chuỗi dài 0 ký tự |
| **Set-nonempty** | `APP_MODE=production` | Có | Chuỗi `production` |

Đừng nhầm với những giá trị có nội dung đặc biệt:

- `' '` chứa **một ký tự khoảng trắng**, khác chuỗi rỗng.
- `'0'` chứa ký tự số `0`, không phải “chưa có giá trị”.
- `'false'` chứa năm ký tự chữ, không tự là giá trị Boolean của Bash.
- `'null'` là một chuỗi bốn ký tự. Bash không coi nó là giá trị null đặc biệt.
- Một biến đặt rỗng vẫn có thể mang ý nghĩa nghiệp vụ, chẳng hạn “tắt tiền tố” hoặc “không dùng proxy”.

~~~mermaid
flowchart TD
    A["Kiểm tra biến NAME"] --> B{"NAME đã được gán?"}
    B -->|Không| C["Unset: không có biến"]
    B -->|Có| D{"Giá trị dài 0 ký tự?"}
    D -->|Có| E["Set-empty: biến hiện diện, giá trị rỗng"]
    D -->|Không| F["Set-nonempty: có nội dung"]
    C --> G["Ứng dụng có thể chọn mặc định / báo thiếu"]
    E --> H["Ứng dụng có thể chấp nhận rỗng / báo sai"]
    F --> I["Ứng dụng kiểm tra kiểu và sử dụng"]
~~~

Có một chiều khác cần phân biệt: **thuộc tính export**. Biến tồn tại trong Bash chưa chắc đã có mặt trong **môi trường của tiến trình con**.

## 3. Bash: xóa biến và gán giá trị rỗng

Dùng tên `DEMO_SETTING` để thử nghiệm, tránh ảnh hưởng cấu hình thật:

~~~bash
unset DEMO_SETTING

DEMO_SETTING='value'
printf 'Có nội dung: <%s>\n' "$DEMO_SETTING"

DEMO_SETTING=''
printf 'Đã gán rỗng: <%s>\n' "$DEMO_SETTING"

unset DEMO_SETTING
printf 'Đã xóa: <%s>\n' "${DEMO_SETTING-}"
~~~

Cả hai lần in cuối đều hiển thị `<>`, nhưng **không thể dựa vào đầu ra để suy rằng trạng thái giống nhau**.

`unset DEMO_SETTING` dùng cho biến thông thường. Khi muốn nêu rõ loại đối tượng, Bash cho phép:

~~~bash
unset -v DEMO_SETTING  # Xóa biến
# unset -f function_name  # Xóa hàm, nếu có
~~~

Nếu biến được khai báo `readonly`, thao tác `unset` có thể thất bại. Đừng xóa các biến quan trọng như `PATH`, `HOME`, `PWD` hoặc `IFS` trong phiên shell đang làm việc: những biến này có thể ảnh hưởng đến đường dẫn, tìm kiếm lệnh và cú pháp xử lý từ.

### Vì sao `NAME=null` không phải xóa?

~~~bash
DEMO_SETTING=null
printf '<%s>\n' "$DEMO_SETTING"
# <null>
~~~

Đây chỉ là chuỗi `null`. Bash không có một giá trị null của biến chuỗi tương đương `None` trong Python hoặc `$null` trong PowerShell. Muốn **bỏ định nghĩa biến Bash**, phải dùng `unset`; muốn **giữ biến nhưng rỗng**, dùng `NAME=''` hoặc `NAME=""`.

## 4. Kiểm tra sự tồn tại của biến trong Bash

Để phân biệt unset với empty, kiểm tra **biến đã được gán chưa**.

~~~bash
unset DEMO_SETTING
printf 'Unset: <%s>\n' "${DEMO_SETTING+x}"

DEMO_SETTING=''
printf 'Empty: <%s>\n' "${DEMO_SETTING+x}"

DEMO_SETTING='yes'
printf 'Value: <%s>\n' "${DEMO_SETTING+x}"
~~~

Đầu ra:

~~~text
Unset: <>
Empty: <x>
Value: <x>
~~~

Cú pháp `${DEMO_SETTING+x}` trả `x` khi biến **đã được gán**, kể cả gán chuỗi rỗng. Nếu chưa được gán, kết quả là chuỗi rỗng. Đây là một dạng **parameter expansion**, không phải cách kiểm tra độ dài.

Với Bash 4.2 trở lên, có thể dùng:

~~~bash
if [[ -v DEMO_SETTING ]]; then
  printf 'DEMO_SETTING ton tai\n'
else
  printf 'DEMO_SETTING khong ton tai\n'
fi
~~~

`[[ -v NAME ]]` xác định sự hiện diện của biến thông thường. Khi thao tác với mảng và phần tử mảng, cần quan tâm chi tiết về chỉ số và phiên bản Bash.

So sánh với phép kiểm tra **giá trị không rỗng**:

~~~bash
if [[ -n "${DEMO_SETTING-}" ]]; then
  printf 'Có nội dung\n'
fi
~~~

`-n` chỉ đúng khi chuỗi có ít nhất một ký tự, nên **cả unset và set-empty đều cho kết quả sai**.

| Trạng thái `NAME` | `${NAME+x}` | `${NAME-}` | `[[ -n "${NAME-}" ]]` | `[[ -v NAME ]]` |
| --- | --- | --- | --- | --- |
| Unset | `""` | `""` | Sai | Sai |
| Set-empty | `x` | `""` | Sai | Đúng |
| Set với `abc` | `x` | `abc` | Đúng | Đúng |

## 5. Giá trị mặc định: có dấu `:` và không có dấu `:`

Bash có hai kiểu fallback khác nhau:

~~~bash
value="${NAME-default}"
value="${NAME:-default}"
~~~

- `${NAME-default}` chọn `default` **chỉ khi NAME unset**.
- `${NAME:-default}` chọn `default` khi NAME **unset hoặc set-empty**.

Các phép mở rộng khác tuân theo nguyên tắc tương tự:

| Cú pháp | NAME unset | NAME rỗng | NAME = `prod` |
| --- | --- | --- | --- |
| `${NAME-default}` | `default` | Chuỗi rỗng | `prod` |
| `${NAME:-default}` | `default` | `default` | `prod` |
| `${NAME+yes}` | Chuỗi rỗng | `yes` | `yes` |
| `${NAME:+yes}` | Chuỗi rỗng | Chuỗi rỗng | `yes` |
| `${NAME?missing}` | Lỗi | Chuỗi rỗng | `prod` |
| `${NAME:?missing}` | Lỗi | Lỗi | `prod` |

Có thể yêu cầu một biến **chỉ cần tồn tại**:

~~~bash
: "${OPTION?OPTION phai duoc khai bao}"
~~~

Hoặc yêu cầu giá trị **bắt buộc phải khác rỗng**:

~~~bash
: "${PROJECT_ROOT:?PROJECT_ROOT phai co gia tri khac rong}"
~~~

Dấu `:` trong `${NAME:?message}` khiến **empty cũng bị coi là lỗi**.

### Ví dụ hợp đồng cấu hình

Một ứng dụng quy định:

- `LOG_TAG` chưa được đặt: dùng `app` làm tên mặc định.
- `LOG_TAG=''`: tắt việc gắn thẻ.
- `LOG_TAG='api'`: dùng thẻ `api`.

Đoạn phù hợp là:

~~~bash
log_tag="${LOG_TAG-app}"
~~~

Nếu dùng `${LOG_TAG:-app}`, bạn sẽ **làm mất ý nghĩa “rỗng để tắt”** vì Bash tự thay `''` bằng `app`. Việc nên chấp nhận chuỗi rỗng hay báo lỗi phải do **hợp đồng cấu hình ứng dụng** quyết định.

### Gán mặc định cũng có thể thay đổi biến

~~~bash
unset APP_MODE
: "${APP_MODE=development}"
printf '%s\n' "$APP_MODE"
~~~

`${APP_MODE=development}` gán mặc định **nếu unset**. `${APP_MODE:=development}` còn gán khi biến **đã đặt nhưng rỗng**. Vì các biểu thức này sửa trạng thái shell, đừng dùng chúng chỉ để “đọc giá trị” khi bạn muốn giữ nguyên môi trường hiện hành.

## 6. Tương tác với `set -u`

Bash hỗ trợ `set -u` (`nounset`) để phát hiện nhiều trường hợp mở rộng biến chưa được gán:

~~~bash
#!/usr/bin/env bash
set -u

unset OPTIONAL_SETTING

# Lệnh sau có thể báo unbound variable:
# printf '%s\n' "$OPTIONAL_SETTING"

printf 'An toàn: <%s>\n' "${OPTIONAL_SETTING-}"
printf 'Fallback: <%s>\n' "${OPTIONAL_SETTING:-fallback}"
printf 'Tồn tại: <%s>\n' "${OPTIONAL_SETTING+x}"
~~~

`set -u` giúp bắt lỗi chính tả tên biến, nhưng không thay thế các bước kiểm tra cấu hình có tồn tại, rỗng hay hợp lệ với chương trình nhận.

Nếu muốn **chỉ dùng giá trị khi đã được gán**:

~~~bash
if [[ -v OPTIONAL_SETTING ]]; then
  printf 'Giá trị: <%s>\n' "$OPTIONAL_SETTING"
else
  printf 'Biến chưa được khai báo\n'
fi
~~~

Trong Bash hiện đại, kiểm tra bằng `[[ -v ]]` như trên tránh đọc biến unset trước khi điều kiện được xác định.

## 7. Một biến Bash tồn tại chưa chắc đã là biến môi trường

Một shell có thể có biến `DEMO_SETTING=''` nhưng không **export** nó:

~~~bash
unset DEMO_SETTING
DEMO_SETTING=''

bash -c '
  if [[ -v DEMO_SETTING ]]; then
    printf "Child: present\n"
  else
    printf "Child: absent\n"
  fi
'
# Child: absent
~~~

Bash con không thấy `DEMO_SETTING` bởi biến chỉ tồn tại **trong Bash cha** và chưa được xuất.

Nếu thay bằng:

~~~bash
export DEMO_SETTING=''

bash -c '
  if [[ -v DEMO_SETTING ]]; then
    printf "Child: present, value=<%s>\n" "$DEMO_SETTING"
  else
    printf "Child: absent\n"
  fi
'
# Child: present, value=<>
~~~

thì Bash con có một biến môi trường tên `DEMO_SETTING` với **giá trị rỗng**.

### `export -n` là thao tác thứ ba

~~~bash
export DEMO_SETTING='value'
export -n DEMO_SETTING

printf 'Bash cha vẫn có: <%s>\n' "$DEMO_SETTING"
bash -c 'printf "Bash con có tên biến? <%s>\n" "${DEMO_SETTING+x}"'
~~~

`export -n` **gỡ thuộc tính export** nhưng **không xóa biến và không làm rỗng giá trị trong shell cha**. Trong Bash con mới, biến sẽ không hiện diện qua môi trường nếu không có cơ chế cấu hình nào khác đưa nó vào.

| Thao tác Bash | Trạng thái trong shell cha | Có chuyển sang con mới qua environment? |
| --- | --- | --- |
| `unset DEMO_SETTING` | Không tồn tại | Không |
| `DEMO_SETTING=''` chưa export | Tồn tại, rỗng | Không |
| `export DEMO_SETTING=''` | Tồn tại, rỗng | Có, giá trị `''` |
| `export DEMO_SETTING='yes'` | Tồn tại, có nội dung | Có, giá trị `yes` |
| `export -n DEMO_SETTING` | Tồn tại, giữ nội dung | Không còn được export |

Một biến có thể đã mang thuộc tính export từ trước. Nếu `DEMO_SETTING` **đã được export**, việc gán lại `DEMO_SETTING=''` thông thường **giữ nguyên thuộc tính export**. Vì thế không nên suy trạng thái export chỉ từ dòng gán mới nhất; hãy xét cả lịch sử thiết lập biến trong phiên shell hiện tại.

## 8. Kiểm tra trong chính tiến trình con

Chương trình con là nơi xác thực cách môi trường được truyền. Ví dụ dùng Python 3:

~~~bash
unset DEMO_SETTING
python3 -c 'import os; print("present:", "DEMO_SETTING" in os.environ)'

export DEMO_SETTING=''
python3 -c 'import os; print("present:", "DEMO_SETTING" in os.environ); print("value:", repr(os.environ.get("DEMO_SETTING")))'
~~~

Kỳ vọng:

~~~text
present: False
present: True
value: ''
~~~

Trong Python, phép `"DEMO_SETTING" in os.environ` kiểm tra **sự hiện diện** của tên; đọc `os.environ.get("DEMO_SETTING")` trả `None` khi không có, còn trả `''` khi có biến rỗng.

Bạn cũng có thể sử dụng tiện ích `printenv` trên hệ hỗ trợ:

~~~bash
unset DEMO_SETTING
printenv DEMO_SETTING
code=$?
printf 'unset status=%s\n' "$code"

export DEMO_SETTING=''
printenv DEMO_SETTING
code=$?
printf 'empty status=%s\n' "$code"
~~~

Theo hành vi thông thường của `printenv`, trường hợp **unset** không tìm thấy biến và trả mã khác 0, còn biến **set-empty** in một dòng trống và trả mã 0. Nếu chỉ nhìn vào dòng trống sẽ rất dễ kết luận sai; cần đọc **mã thoát** ngay sau khi chạy.

### Biến thay đổi sau khi đã khởi chạy tiến trình con

Môi trường của tiến trình con được thiết lập khi nó **được tạo**. Nếu con đã chạy rồi, việc cha gán lại hoặc xóa `DEMO_SETTING` **không tự cập nhật** biến trong tiến trình con. Tương tự, con tự xóa biến của nó cũng không đẩy thay đổi ngược về cha.

~~~mermaid
flowchart TD
    A["Shell cha: DEMO_SETTING=before, đã export"] --> B["Khởi chạy tiến trình con"]
    B --> C["Con nhận DEMO_SETTING=before"]
    A --> D["Cha đổi DEMO_SETTING=after"]
    D --> E["Cha dùng giá trị mới"]
    C --> F["Con vẫn dùng môi trường riêng"]
~~~

Khi viết script điều khiển tiến trình, cần phân biệt **cấu hình môi trường trước khi spawn** với **giao tiếp động sau khi spawn**. Nếu cần cập nhật dữ liệu liên tục giữa hai tiến trình, hãy dùng API, IPC, socket hoặc giao thức phù hợp.

## 9. Đặt rỗng hay xóa chỉ cho một lần chạy

Trong Bash, cú pháp đặt biến trước tên lệnh hữu ích khi muốn tác động lên **một lệnh**:

~~~bash
DEMO_SETTING='' python3 -c 'import os; print(repr(os.environ["DEMO_SETTING"]))'
~~~

Để **loại một biến** khỏi môi trường của một chương trình con mà không sửa shell cha, trên hệ có `env` hỗ trợ `-u`:

~~~bash
env -u DEMO_SETTING python3 -c 'import os; print("DEMO_SETTING" in os.environ)'
~~~

`env -u` là tiện ích có mặt trong GNU coreutils và một số hệ khác; kiểm tra tài liệu của `env` trên máy đang dùng. `env -i` có thể tạo môi trường gần như trống, nhưng sẽ dễ làm mất `PATH`, `HOME` và những biến cần thiết để chương trình chạy.

Một cách dựa vào **subshell** của Bash:

~~~bash
export DEMO_SETTING='parent'

(
  unset DEMO_SETTING
  python3 -c 'import os; print("DEMO_SETTING" in os.environ)'
)

printf 'Trong cha: %s\n' "$DEMO_SETTING"
# parent
~~~

Dấu `( ... )` tạo một subshell environment. Lệnh `unset` bên trong không thay đổi biến ở shell cha, nên thích hợp cho thử nghiệm cô lập.

## 10. Đối số rỗng khác với không truyền đối số

Đối số CLI và biến môi trường là **hai kênh dữ liệu khác nhau**, nhưng cả hai đều có vấn đề “rỗng hay không tồn tại”.

~~~bash
EMPTY_ARG=''

python3 -c 'import sys; print(repr(sys.argv[1:]))' "$EMPTY_ARG"
python3 -c 'import sys; print(repr(sys.argv[1:]))' $EMPTY_ARG
~~~

Kỳ vọng khi dùng Bash với giá trị trên:

~~~text
['']
[]
~~~

Dòng thứ nhất truyền **một đối số rỗng**. Dòng thứ hai mở rộng biến không có dấu nháy, nên đối số đó có thể **biến mất hoàn toàn**. Đối với CLI nhận tham số sau `--prefix`, hai trường hợp có thể dẫn tới cách xử lý khác nhau.

Cách làm đúng trong Bash là bảo vệ các giá trị đường dẫn, cấu hình và dữ liệu tùy ý bằng dấu nháy:

~~~bash
tool --prefix "$PREFIX"
~~~

Nếu `PREFIX` là biến có thể chưa được gán và Bash bật `set -u`, cần kiểm tra hoặc dùng mở rộng phù hợp trước khi tham chiếu. Khi viết wrapper chuyển tiếp đối số, dùng `"$@"` để giữ nguyên từng tham số, kể cả tham số rỗng.

## 11. PowerShell: xóa biến và gán chuỗi rỗng

Trong PowerShell phải phân biệt **biến PowerShell thông thường** với **biến môi trường**.

### Biến thông thường

~~~powershell
$DemoValue = ''
Test-Path Variable:DemoValue  # True

$DemoValue = $null
Test-Path Variable:DemoValue  # Vẫn là True: tên biến còn đó

Remove-Variable -Name DemoValue
Test-Path Variable:DemoValue  # False
~~~

Gán `$null` cho **biến thông thường** không phải xóa tên biến. Để xóa biến thông thường, dùng `Remove-Variable` trong scope phù hợp.

### Biến môi trường

~~~powershell
$env:DEMO_SETTING = 'value'
Test-Path Env:DEMO_SETTING  # True

Remove-Item -LiteralPath Env:DEMO_SETTING
Test-Path Env:DEMO_SETTING  # False
~~~

Có thể xóa bằng:

~~~powershell
$env:DEMO_SETTING = $null
~~~

**Khác biệt phiên bản cần nhớ:** Từ **PowerShell 7.5**, gán chuỗi rỗng vào biến môi trường có thể **giữ tên biến với giá trị rỗng**:

~~~powershell
# Chỉ nên kỳ vọng kết quả này trên PowerShell 7.5+:
$env:DEMO_SETTING = ''
Test-Path Env:DEMO_SETTING  # True
~~~

Trong các phiên bản **trước 7.5**, việc gán `''` cho một biến môi trường thường được xử lý thành **xóa biến**. Vì vậy muốn xóa đáng tin cậy thì nên dùng `Remove-Item Env:DEMO_SETTING` hoặc gán `$null`; muốn giữ **set-empty** phải xác minh phiên bản và API thực tế.

Kiểm tra phiên bản PowerShell:

~~~powershell
$PSVersionTable.PSVersion
~~~

Đừng nhầm `$DemoValue = $null` (biến nội bộ vẫn có tên) với `$env:DEMO_SETTING = $null` (xóa biến môi trường).

### Khôi phục môi trường sau một thao tác tạm

Nếu muốn tạm đặt biến môi trường rồi trả về trạng thái trước đó, hãy lưu **cả việc tên có tồn tại hay không**:

~~~powershell
$wasPresent = Test-Path Env:DEMO_SETTING
$oldValue = if ($wasPresent) {
    (Get-Item -LiteralPath Env:DEMO_SETTING).Value
} else {
    $null
}

try {
    $env:DEMO_SETTING = 'temporary'
    & git --version
}
finally {
    if ($wasPresent) {
        $env:DEMO_SETTING = $oldValue
    } else {
        Remove-Item Env:DEMO_SETTING -ErrorAction SilentlyContinue
    }
}
~~~

Trên PowerShell cũ hơn 7.5, **nếu giá trị ban đầu rỗng**, lệnh khôi phục `$env:... = ''` có thể xóa biến. Do đó mẫu trên chỉ bảo toàn trọn vẹn ba trạng thái khi phiên bản/API hỗ trợ giữ environment variable rỗng. Lời gọi `git --version` chỉ minh họa tiến trình con; Git không cần đọc `DEMO_SETTING`.

## 12. Windows Command Prompt: `set "NAME="` là xóa

Trong `cmd.exe`:

~~~bat
set "DEMO_SETTING=production"
echo %DEMO_SETTING%

set "DEMO_SETTING="
if defined DEMO_SETTING (
    echo present
) else (
    echo absent
)
~~~

Lệnh `set "DEMO_SETTING="` **xóa** biến môi trường khỏi phiên Command Prompt hiện tại. Cú pháp này **không giữ một biến set-empty** như `NAME=''` trong Bash.

`if defined DEMO_SETTING` giúp kiểm tra biến có được định nghĩa không. Chỉ in `%DEMO_SETTING%` rồi thấy dòng trống không đủ để suy ra nguyên nhân. Ngoài ra, trong file batch, `%NAME%` bên trong một khối ngoặc có thể được mở rộng **khi cả khối được phân tích**; hãy lưu ý cơ chế *delayed expansion* `!NAME!` khi cần quan sát thay đổi theo từng lệnh.

### Giới hạn thay đổi trong batch

~~~bat
@echo off
set "DEMO_SETTING=parent"

setlocal
set "DEMO_SETTING="
if not defined DEMO_SETTING echo removed in local scope
endlocal

echo %DEMO_SETTING%
~~~

`setlocal`/`endlocal` cô lập thay đổi môi trường theo cơ chế batch, nhờ đó giá trị bên ngoài có thể được khôi phục. Nó không giống lệnh `local` của Bash và cũng không tác động trực tiếp lên môi trường của tiến trình cha là PowerShell hoặc chương trình khác.

## 13. Python: kiểm tra khóa thay vì chỉ đọc giá trị

Python sử dụng `os.environ` để làm việc với environment hiện tại:

~~~python
import os

key = "DEMO_SETTING"

os.environ.pop(key, None)
print(key in os.environ)        # False
print(os.getenv(key))           # None

os.environ[key] = ""
print(key in os.environ)        # True
print(repr(os.getenv(key)))     # ''

os.environ[key] = "production"
print(key in os.environ)        # True
print(os.getenv(key))           # production
~~~

Để xóa, dùng `del os.environ[key]` nếu chắc chắn tên có mặt hoặc `os.environ.pop(key, None)` nếu muốn bỏ qua trường hợp vắng mặt. Để lưu chuỗi rỗng, dùng `os.environ[key] = ""`.

### Hai kiểu giá trị mặc định trong Python

~~~python
import os

# Dùng default chỉ khi thiếu tên biến:
mode = os.environ.get("APP_MODE", "development")

# Dùng default khi thiếu hoặc giá trị rỗng:
mode2 = os.getenv("APP_MODE") or "development"
~~~

Cách thứ nhất tương tự `${APP_MODE-development}` trong Bash, còn cách thứ hai tương tự `${APP_MODE:-development}`. Python trả `None` khi `os.getenv` không tìm thấy biến, trong khi giá trị set-empty là `''`.

### Chọn environment cho riêng tiến trình con

~~~python
import os
import subprocess
import sys

os.environ["DEMO_SETTING"] = "parent"

child_env = os.environ.copy()
child_env.pop("DEMO_SETTING", None)

subprocess.run(
    [sys.executable, "-c",
     'import os; print("DEMO_SETTING" in os.environ)'],
    env=child_env,
    check=True,
)

print(os.environ["DEMO_SETTING"])  # parent
~~~

Ví dụ cho thấy `env=child_env` chỉ tác động lên chương trình con; Python cha không bị xóa biến. Khi làm việc với môi trường trong Python, ưu tiên sửa `os.environ` thay vì chỉ gọi `os.putenv` hay `os.unsetenv` trực tiếp, vì các API cấp thấp này không nhất thiết cập nhật mapping Python đang sử dụng theo cách bạn dự đoán.

## 14. Thiết kế chính sách cho cấu hình thiếu và rỗng

Một ứng dụng đáng tin cậy cần phân biệt những trạng thái sau:

| Trạng thái môi trường | Giá trị có thể đọc | Câu hỏi thiết kế |
| --- | --- | --- |
| Không có tên biến | Vắng mặt / `None` tùy API | Dùng default hay báo thiếu? |
| Tên biến có giá trị `""` | Chuỗi rỗng | Rỗng hợp lệ, tắt tính năng hay là lỗi? |
| `"0"` | Chuỗi số 0 | Có cần chuyển sang số và kiểm tra phạm vi? |
| `"false"` | Chuỗi chữ `false` | Có quy tắc chuyển Boolean rõ ràng không? |
| `"   "` | Chuỗi ba khoảng trắng | Có trim không, và có được phép trim không? |
| `"null"` | Chuỗi `null` | Có hợp đồng đặc biệt hay chỉ là dữ liệu thông thường? |

Ví dụ chính sách `RETRY_COUNT`:

- Chưa đặt: dùng mặc định 3.
- Đã đặt nhưng rỗng: báo lỗi cấu hình.
- Đã đặt và chứa một số nguyên không âm hợp lệ: dùng số đó.

Script Bash:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [[ ! -v RETRY_COUNT ]]; then
  retry_count=3
elif [[ -z $RETRY_COUNT ]]; then
  printf 'RETRY_COUNT da duoc khai bao nhung rong\n' >&2
  exit 2
elif [[ $RETRY_COUNT =~ ^[0-9]+$ ]]; then
  retry_count=$RETRY_COUNT
else
  printf 'RETRY_COUNT phai la chuoi chu so khong am\n' >&2
  exit 2
fi

printf 'retry_count=%s\n' "$retry_count"
~~~

Biểu thức `=~` và `[[ ... ]]` là cú pháp **Bash**. Khi sử dụng giá trị trong phép tính số học, bạn còn cần giới hạn phạm vi và xử lý các chuỗi số quá lớn nếu dữ liệu có thể đến từ nguồn không tin cậy.

### Trường hợp đặc biệt của `PATH`

`PATH` là biến môi trường giúp shell hoặc thư viện tìm chương trình theo tên. `PATH` **unset** hoặc `PATH=''` có thể làm thay đổi cách tìm lệnh; ý nghĩa và đường tìm kiếm cuối cùng còn phụ thuộc shell, hệ điều hành và API khởi chạy.

Không nên xóa hoặc làm rỗng `PATH` trong phiên shell đang làm việc để “thử” một lỗi. Nếu cần kiểm chứng, hãy dùng một môi trường tiến trình con được tạo tách biệt, với đường dẫn tuyệt đối cho các chương trình cần thiết.

## 15. Xóa biến không đồng nghĩa với xóa sạch dữ liệu bí mật

Giả sử một script từng export một giá trị nhạy cảm rồi chạy vài chương trình con. Sau đó nó thực hiện `unset SECRET`. Thao tác này có thể ngăn **những tiến trình con tạo sau đó** kế thừa SECRET, nhưng **không tự xóa** mọi bản sao giá trị đã tồn tại.

Giá trị có thể còn trong:

- Môi trường của tiến trình con đã khởi chạy trước đó.
- Bộ nhớ hoặc các bản sao chuỗi do runtime và thư viện tạo ra.
- Log, crash dump, dữ liệu giám sát hoặc lịch sử dòng lệnh nếu từng in/ghi giá trị.
- Tệp cấu hình và hệ thống lưu trữ bí mật.

Để chỉ kiểm tra **sự hiện diện** mà không in nội dung:

~~~bash
if [[ -v APP_SECRET ]]; then
  printf 'APP_SECRET: present\n'
else
  printf 'APP_SECRET: absent\n'
fi
~~~

Trong triển khai thực tế, ưu tiên cơ chế quản lý secrets phù hợp; không coi việc dùng biến môi trường hoặc `unset` là bảo đảm bảo mật tuyệt đối.

## 16. Bảng so sánh theo ngôn ngữ

| Nhiệm vụ | Bash | PowerShell | `cmd.exe` | Python |
| --- | --- | --- | --- | --- |
| Xóa biến môi trường | `unset NAME` | `Remove-Item Env:NAME` hoặc `$env:NAME = $null` | `set "NAME="` | `os.environ.pop("NAME", None)` |
| Gán rỗng | `NAME=''` và export nếu cần cho con | `$env:NAME = ''` trên PowerShell 7.5+ | `set "NAME="` sẽ xóa | `os.environ["NAME"] = ""` |
| Kiểm tra có tên biến | `[[ -v NAME ]]` hoặc `${NAME+x}` | `Test-Path Env:NAME` | `if defined NAME` | `"NAME" in os.environ` |
| Default chỉ khi thiếu | `${NAME-default}` | Kiểm tra `Test-Path` rồi chọn | Viết logic batch riêng | `os.environ.get("NAME", default)` |
| Default khi thiếu hoặc rỗng | `${NAME:-default}` | Kiểm tra cả tồn tại và nội dung | Viết logic batch riêng | `os.getenv("NAME") or default` |
| Bỏ biến cho một con | `env -u` khi công cụ hỗ trợ hoặc dùng subshell | Tạo môi trường tiến trình con theo API phù hợp | `setlocal` để cô lập thay đổi | `subprocess.run(..., env=...)` |

**Không có cú pháp chung cho mọi shell**. Đặc biệt, hành vi gán chuỗi rỗng của PowerShell phụ thuộc phiên bản, và thao tác `set "NAME="` của `cmd.exe` mang nghĩa xóa.

## 17. Thực hành có đáp án

### Bài 1 — Hai đầu ra giống nhau

~~~bash
unset LOG_TAG
printf '<%s>\n' "${LOG_TAG-}"

LOG_TAG=''
printf '<%s>\n' "$LOG_TAG"
~~~

**Câu hỏi:** Vì sao cả hai cùng in `<>`, nhưng chỉ một trường hợp có biến?

**Đáp án:** Lần thứ nhất biến unset và `${LOG_TAG-}` cho chuỗi rỗng thay thế. Lần thứ hai LOG_TAG đã được gán chuỗi rỗng. `${LOG_TAG+x}` lần lượt trả chuỗi rỗng và `x`; `[[ -v LOG_TAG ]]` lần lượt sai và đúng.

### Bài 2 — Dấu hai chấm quyết định default

Giả sử `COLOR` lần lượt unset, rỗng và bằng `blue`. So sánh `${COLOR-red}` với `${COLOR:-red}`.

| Trạng thái COLOR | `${COLOR-red}` | `${COLOR:-red}` |
| --- | --- | --- |
| Unset | `red` | `red` |
| Set-empty | Chuỗi rỗng | `red` |
| `blue` | `blue` | `blue` |

**Kết luận bài tập:** dấu `:` khiến Bash coi biến rỗng như trường hợp thiếu trong phép áp dụng default.

### Bài 3 — Biến đã gán nhưng tiến trình con không thấy

~~~bash
unset DEMO_SETTING
DEMO_SETTING=''

python3 -c 'import os; print("DEMO_SETTING" in os.environ)'

export DEMO_SETTING
python3 -c 'import os; print("DEMO_SETTING" in os.environ)'
~~~

**Đáp án:** Thông thường in `False` rồi `True`. Ở lần đầu, biến chỉ tồn tại trong Bash cha. Lần thứ hai, `export` đưa biến rỗng vào environment cho tiến trình Python con.

### Bài 4 — Phân biệt PowerShell thông thường và Env:

~~~powershell
$Demo = $null
$env:DEMO_SETTING = $null
~~~

**Câu hỏi:** Lệnh nào xóa tên biến?

**Đáp án:** Gán `$Demo = $null` chỉ làm biến PowerShell thông thường có giá trị `$null`; gán `$env:DEMO_SETTING = $null` xóa biến môi trường của tiến trình PowerShell hiện tại.

### Bài 5 — Chính sách cấu hình trong ứng dụng CLI

Một chương trình quy định: `LOG_TAG` unset thì mặc định `app`, set-empty thì tắt tính năng, set-nonempty thì dùng nội dung đã cung cấp.

**Câu hỏi:** Trong Bash chọn `${LOG_TAG-app}` hay `${LOG_TAG:-app}`?

**Đáp án:** Chọn `${LOG_TAG-app}` để **chỉ** trường hợp unset nhận mặc định, còn empty vẫn được giữ để biểu thị “tắt”.

### Bài 6 — Mã thoát quan trọng hơn đầu ra

Bạn thử `printenv DEMO_SETTING` hai lần, một lần sau `unset`, lần còn lại sau `export DEMO_SETTING=''`. Cả hai lần có thể không thấy nội dung chữ nào.

**Câu hỏi:** Nếu `printenv` hỗ trợ hành vi thông dụng, làm sao phân biệt?

**Đáp án:** Lưu mã thoát **ngay sau lệnh** bằng `code=$?`. Trường hợp biến unset thường trả mã khác 0; biến set-empty vẫn có giá trị hợp lệ nên trả 0. Không chạy thêm lệnh khác trước khi lưu `$?` vì giá trị này sẽ được cập nhật.

## 18. Ghi nhớ

**Unset** nghĩa là tên biến **không còn được định nghĩa**; **empty** nghĩa là biến **vẫn tồn tại** nhưng chứa chuỗi rỗng. Trong Bash, `unset NAME` khác `NAME=''`, và chỉ biến được export mới được chuyển vào môi trường tiến trình con theo cơ chế thông thường. Để kiểm tra sự tồn tại, dùng `${NAME+x}` hoặc `[[ -v NAME ]]`; để chọn fallback, phân biệt `${NAME-default}` với `${NAME:-default}`.

Trong PowerShell, biến thường và biến môi trường có cách xóa khác nhau; việc gán chuỗi rỗng cho môi trường cần lưu ý mốc PowerShell 7.5. Trong `cmd.exe`, `set "NAME="` xóa biến; Python phân biệt rõ `os.environ.pop` với `os.environ["NAME"] = ""`.

Khi tự động hóa, đừng kết luận trạng thái từ một dòng in trống. Hãy kiểm tra tên biến có tồn tại, giá trị có rỗng không, biến có được export không, môi trường thực tế của tiến trình con ra sao và mã thoát của lệnh ngay sau khi chạy. Những chi tiết này quyết định ứng dụng chọn default, nhận chuỗi rỗng hay báo lỗi cấu hình.
