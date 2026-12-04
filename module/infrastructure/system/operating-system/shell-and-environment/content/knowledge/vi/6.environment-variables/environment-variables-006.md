# Kiểm tra biến bằng env, printenv hoặc provider tương ứng

Một chương trình dòng lệnh có thể chạy đúng trong terminal nhưng thất bại khi chuyển sang CI/CD, cron, Windows Task Scheduler hoặc một phiên SSH vì **biến môi trường của tiến trình chạy nó khác nhau**. Chẳng hạn, `PATH` thiếu thư mục chứa công cụ, `LANG` không phù hợp, hoặc một cấu hình bắt buộc như `APP_MODE` chưa được truyền cho chương trình con.

Trong chương **Biến môi trường** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn **quan sát và xác minh biến môi trường** bằng `env`, `printenv` trên hệ Unix, **Environment provider** (`Env:`) trong PowerShell, và `set` trong Command Prompt. Đây là kỹ năng thiết thực khi làm chủ shell, đường dẫn, luồng vào/ra và khi tự động hóa công việc bằng Bash hoặc PowerShell. Các ví dụ ưu tiên **đọc trạng thái**, chỉ tạo biến minh họa trong phạm vi thử nghiệm để tránh làm thay đổi cấu hình máy.

## 1. Biến môi trường là gì và ai đang sở hữu nó?

**Biến môi trường** (*environment variable*) là một cặp **tên–giá trị dạng chuỗi** được hệ điều hành cung cấp cho tiến trình, thường thông qua môi trường tiến trình được thừa hưởng khi tiến trình con được tạo. Ví dụ:

| Tên | Ý nghĩa thường gặp | Lưu ý |
| --- | --- | --- |
| `PATH` | Danh sách thư mục tìm chương trình | Dấu phân cách khác nhau giữa Unix và Windows |
| `HOME` | Thư mục nhà của người dùng trên nhiều hệ Unix | Không mặc định có trên mọi chương trình Windows |
| `USERPROFILE` | Thư mục hồ sơ người dùng Windows | Giá trị phụ thuộc tài khoản đang chạy |
| `TEMP` / `TMP` | Thư mục tạm theo môi trường | Có thể thay đổi theo nền tảng và tiến trình |
| `LANG` / `LC_ALL` | Cấu hình locale trên nhiều hệ Unix | Không phải mọi hệ đều dùng cùng tập biến |
| `CI` | Biến thường được một số hệ CI cấp | Tên và giá trị do nền tảng quyết định, không có chuẩn chung |
| `APP_MODE` | Ví dụ biến ứng dụng tự định nghĩa | Chỉ tồn tại nếu môi trường hoặc script thiết lập |

Khi một shell khởi chạy chương trình, chương trình mới thường nhận một **bản môi trường ban đầu** từ tiến trình gọi. Chương trình con có thể đọc bản đó và sửa môi trường **của chính nó**, nhưng sửa như vậy không tự động làm thay đổi môi trường của tiến trình cha.

```text
Terminal / Task Scheduler / CI Runner
                    |
                    v
             Shell Bash / PowerShell
                    |
       Môi trường của tiến trình shell
                    |
           Khởi chạy chương trình con
                    |
                    v
           Bản môi trường tiến trình con
                    |
           env / printenv / ứng dụng
```

**Điểm cần nhớ:** lệnh kiểm tra môi trường cho biết **môi trường nhìn thấy từ tiến trình thực thi phép kiểm tra**. Nó không phải bảng cấu hình toàn hệ thống bất biến, cũng không chứng minh mọi cửa sổ terminal hay mọi dịch vụ có cùng giá trị.

## 2. Biến shell và biến môi trường khác nhau ở đâu?

Trong Bash, một biến được gán bằng cú pháp thông thường có thể chỉ tồn tại trong shell hiện tại. Chỉ khi được **export**, giá trị mới được truyền vào môi trường của các tiến trình con được khởi chạy sau đó.

```bash
# Thử trong subshell để không để lại biến trong phiên hiện tại.
(
  LESSON_LOCAL='only-in-shell'
  export LESSON_EXPORTED='visible-to-child'

  printf 'Shell sees LOCAL: %s\n' "$LESSON_LOCAL"
  printf 'Shell sees EXPORTED: %s\n' "$LESSON_EXPORTED"

  sh -c 'printf "Child sees LOCAL=[%s]\n" "$LESSON_LOCAL"'
  sh -c 'printf "Child sees EXPORTED=[%s]\n" "$LESSON_EXPORTED"'
)
```

Kết quả điển hình:

```text
Shell sees LOCAL: only-in-shell
Shell sees EXPORTED: visible-to-child
Child sees LOCAL=[]
Child sees EXPORTED=[visible-to-child]
```

Các tên `LESSON_LOCAL` và `LESSON_EXPORTED` chỉ phục vụ bài học. Nếu shell/tiến trình ngoài đã xuất sẵn tên trùng, kết quả cần được xem xét theo trạng thái môi trường thực tế; nên thử trong phiên sạch.

Vì `env` và `printenv` là **chương trình ngoài** trên nhiều hệ Unix, chúng nhận môi trường được shell truyền sang. Chúng thường **không nhìn thấy biến shell chưa export**. Đây là nguyên nhân phổ biến khi lệnh `echo "$VAR"` in được giá trị nhưng `printenv VAR` không thấy gì.

## 3. `env` trên Unix: xem môi trường được truyền cho một tiến trình

Lệnh `env` được cung cấp trên các hệ Unix và có trong tập công cụ POSIX. Khi gọi **không có đối số**, nó thường in các mục môi trường nhìn thấy từ tiến trình `env`:

```bash
env
```

Một ví dụ đầu ra đã lược bớt:

```text
HOME=/home/lan
LANG=vi_VN.UTF-8
PATH=/usr/local/bin:/usr/bin:/bin
APP_MODE=demo
```

Đây chỉ là dữ liệu minh họa. Trên hệ thống thật, tên, thứ tự và giá trị phụ thuộc môi trường; `HOME`, `LANG` hoặc `APP_MODE` có thể không có. `env` thường ghi từng cặp theo dạng `NAME=VALUE`, nhưng **không bảo đảm có thứ tự ổn định**.

**Cẩn trọng khi dùng `env`:** lệnh này có thể in cả token, mật khẩu và thông tin nhạy cảm của ứng dụng. Tránh chạy `env` rồi gửi toàn bộ đầu ra lên log CI hoặc kênh hỗ trợ công khai. Nếu chỉ cần kiểm tra một biến, dùng cách tra cứu **theo tên** ở phần sau.

### 3.1. Có thể dùng `env` để kiểm tra một tên không?

Cú pháp `env NAME` **không có nghĩa là in biến `NAME`**. Với `env`, các đối số sau phần khai báo `NAME=VALUE` thường được hiểu là **chương trình cần chạy**.

Ví dụ:

```bash
# In toàn bộ môi trường của chương trình env:
env

# Chạy một lệnh với biến chỉ dành cho lần gọi đó:
env LESSON_MODE=demo sh -c 'printf "Child mode=%s\n" "$LESSON_MODE"'
```

Ở lệnh thứ hai, `env` đặt `LESSON_MODE` vào môi trường dành cho `sh` rồi chạy `sh`. Giá trị này không tự ghi vĩnh viễn vào môi trường của shell gọi.

Nếu chỉ muốn in giá trị của một tên, dùng `printenv TEN` hoặc trực tiếp tham chiếu biến trong shell sau khi đã hiểu khác biệt shell-variable/environment-variable.

### 3.2. Các tiện ích bổ sung của `env`

Một số hệ hỗ trợ `env -i` để khởi chạy chương trình với môi trường ban đầu đã được làm trống. Tính năng này hữu ích để kiểm tra phụ thuộc ẩn vào môi trường, nhưng **không phải phép xem trạng thái đang có** và có thể khiến chương trình không tìm được công cụ hoặc cấu hình cần thiết.

Ví dụ sau chỉ để hiểu khái niệm, không cần chạy trên tác vụ quan trọng:

```bash
env -i LESSON_MODE=demo /usr/bin/env
```

Ví dụ giả định `/usr/bin/env` tồn tại; không phải mọi hệ Unix đều dùng cùng vị trí tệp. Đầu ra thường chỉ có biến `LESSON_MODE=demo` hoặc một vài biến được chương trình/hệ thống thiết lập thêm. Khi cần làm việc thực tế, kiểm tra đường dẫn executable và tài liệu phiên bản `env` đang sử dụng.

## 4. `printenv`: xem đúng một hoặc vài biến môi trường

`printenv` là tiện ích phổ biến trên Linux/macOS và nhiều hệ Unix, nhưng **không được đảm bảo có trong mọi môi trường POSIX tối giản**. Điểm mạnh của nó là tra cứu giá trị biến môi trường theo **tên**.

```bash
printenv PATH
printenv HOME
printenv LANG
```

Mỗi lệnh thường in giá trị của biến được yêu cầu nếu có. Nếu biến không tồn tại, `printenv` thường không in giá trị và trả mã thoát khác `0`.

Ví dụ kiểm tra phụ thuộc:

```bash
if printenv APP_MODE >/dev/null 2>&1; then
  printf 'APP_MODE exists in environment\n'
else
  printf 'APP_MODE is not available in environment\n' >&2
fi
```

Ở đây:

- `printenv APP_MODE` hỏi về mục môi trường mang tên `APP_MODE`.
- `>/dev/null` bỏ giá trị để không làm lộ nội dung.
- `2>&1` bỏ cả thông báo lỗi của tiện ích.
- `if` kiểm tra **mã thoát**, thay vì suy đoán từ việc có hay không có ký tự in ra màn hình.

Cần bảo đảm máy thực thi có tiện ích `printenv`; nếu không, chính việc thiếu lệnh cũng có thể làm phép kiểm tra không đạt. Trong script cần tính di động cao, có thể kiểm tra qua tham số mở rộng của shell sau khi xác định biến đã được đưa vào môi trường.

### 4.1. `printenv` khác `echo "$NAME"` như thế nào?

```bash
LESSON_ONLY_SHELL='alpha'
printf '%s\n' "$LESSON_ONLY_SHELL"
printenv LESSON_ONLY_SHELL
```

`printf` mở rộng biến trong **Bash hiện tại**, nên có thể in `alpha`. `printenv` nhận môi trường của **tiến trình con** và không thấy biến chưa export. Do đó, **một giá trị shell có thể tồn tại mà không là biến môi trường**.

Để xác minh môi trường chứ không phải chỉ biến nội bộ Bash, ưu tiên `printenv` (nếu có) hoặc chạy chương trình con kiểm tra giá trị đã được export.

### 4.2. Biến tồn tại nhưng giá trị rỗng

Một biến có thể được export với giá trị rỗng:

```bash
(
  export LESSON_EMPTY=''
  printenv LESSON_EMPTY
  printf 'printenv exit code: %s\n' "$?"
  printf 'Length in shell: %s\n' "${#LESSON_EMPTY}"
)
```

`printenv LESSON_EMPTY` có thể chỉ tạo **một dòng trống** nhưng vẫn trả mã thoát thành công. Vì vậy, **không nhìn thấy ký tự trong đầu ra** chưa chắc nghĩa là biến không tồn tại. Hãy đọc **mã thoát** và khi cần thì kiểm tra độ dài.

Mã thoát `$?` chỉ phản ánh **lệnh ngay trước đó**: trong ví dụ, phải lấy ngay sau `printenv`. Nếu chạy một lệnh khác ở giữa rồi mới đọc `$?`, kết quả có thể không còn là của `printenv`.

## 5. Phân biệt *unset*, chuỗi rỗng và giá trị thực

Đối với cấu hình, ba trạng thái dưới đây có thể mang ý nghĩa khác nhau:

| Trạng thái | Ví dụ Bash | Ý nghĩa |
| --- | --- | --- |
| Chưa đặt (*unset*) | `unset LESSON_OPTION` | Tên biến không có giá trị trong phạm vi hiện tại |
| Đã đặt nhưng rỗng | `export LESSON_OPTION=''` | Tên có trong môi trường với chuỗi rỗng |
| Đã đặt và có giá trị | `export LESSON_OPTION=demo` | Tên có giá trị `demo` |

Dùng phép mở rộng tham số của Bash để phân biệt trạng thái **trong shell hiện tại**:

```bash
if [ "${LESSON_OPTION+x}" = x ]; then
  printf 'LESSON_OPTION is set in this shell\n'
else
  printf 'LESSON_OPTION is unset in this shell\n'
fi

if [ -n "${LESSON_OPTION-}" ]; then
  printf 'LESSON_OPTION is non-empty\n'
else
  printf 'LESSON_OPTION is empty or unset\n'
fi
```

Cú pháp `${VAR+x}` trả về `x` khi biến **được đặt**, kể cả chuỗi rỗng. `${VAR-}` trả về giá trị biến hoặc chuỗi rỗng nếu chưa được đặt. Cách này tránh lỗi tham chiếu biến chưa được khai báo trong môi trường có `set -u`.

**Giới hạn:** phép mở rộng trên hỏi **biến của shell**, không đảm bảo biến đã được `export`. Nếu cần biết một chương trình con có nhận giá trị hay không, hãy kiểm tra môi trường của **tiến trình con** bằng `printenv` hoặc chương trình thử nghiệm thích hợp.

### 5.1. Khi nào nên kiểm tra “tồn tại” và khi nào kiểm tra “khác rỗng”?

Ví dụ: `APP_MODE=''` có thể được một ứng dụng hiểu là “dùng giá trị mặc định”; ứng dụng khác lại coi đây là lỗi. Đừng tự quyết định chỉ theo công cụ tra cứu. Hãy chọn điều kiện theo hợp đồng cấu hình:

```bash
# Bắt buộc có giá trị không rỗng trong shell hiện tại:
if [ -z "${APP_MODE-}" ]; then
  printf 'ERROR: APP_MODE must be non-empty\n' >&2
  exit 2
fi
```

Nếu chỉ cần phân biệt “được khai báo” với “chưa khai báo”, `${APP_MODE+x}` phù hợp hơn. Nếu cần giá trị xuất sang tiến trình con, còn phải bảo đảm việc export hoặc truyền môi trường đúng cách.

## 6. Công cụ hỗ trợ trong Bash: `export -p`, `declare -p` và `compgen -e`

Ngoài `env` và `printenv`, Bash có các builtin giúp xem tên biến và thuộc tính.

```bash
# Liệt kê những biến được đánh dấu export trong Bash hiện tại.
export -p

# Xem thuộc tính và giá trị của một biến shell cụ thể.
declare -p PATH

# Liệt kê tên biến export theo cơ chế completion của Bash.
compgen -e
```

| Lệnh | Đọc được điều gì? | Lưu ý |
| --- | --- | --- |
| `export -p` | Danh sách biến được đánh dấu export trong Bash | Có thể in giá trị nhạy cảm |
| `declare -p NAME` | Cách Bash khai báo tên biến và các thuộc tính của nó | Có thể mô tả biến chưa export; cú pháp Bash |
| `compgen -e` | Các tên được Bash nhận diện là biến export | Chỉ in **tên**, thích hợp hơn khi cần kiểm kê |
| `env` | Môi trường mà chương trình ngoài nhận từ shell | Có thể in toàn bộ tên và giá trị |
| `printenv NAME` | Giá trị của biến môi trường theo tên | Tiện ích ngoài, không có sẵn trên mọi hệ tối giản |

Để kiểm tra **chỉ tên**, không in giá trị:

```bash
# Bash-specific; danh sách tên có thể được sắp xếp để dễ đọc.
compgen -e | sort
```

Không nên coi cách tách dòng của `env` bằng `cut -d=` hoặc các biểu thức đơn giản là bộ phân tích môi trường chuẩn cho mọi dữ liệu: **giá trị biến có thể chứa dấu `=` và dấu xuống dòng**, làm đầu ra dạng dòng không còn một bản ghi trên mỗi dòng. Nếu script cần đọc một giá trị cụ thể, dùng cơ chế tra cứu **theo tên**.

## 7. Bài thử vòng đời môi trường: từ shell cha tới chương trình con

Mẫu dưới đây có thể chạy trong Bash mà không giữ biến sau khi kết thúc, vì toàn bộ được đặt trong **subshell**:

```bash
(
  LESSON_PARENT_ONLY='alpha'
  export LESSON_CHILD_VISIBLE='beta'

  printf '1. Parent shell value: %s\n' "$LESSON_PARENT_ONLY"

  sh -c '
    printf "2. Child local-only: [%s]\n" "$LESSON_PARENT_ONLY"
    printf "3. Child exported: [%s]\n" "$LESSON_CHILD_VISIBLE"
  '

  env LESSON_ONE_CALL='gamma' sh -c '
    printf "4. One-call: [%s]\n" "$LESSON_ONE_CALL"
  '

  printf '5. Parent one-call: [%s]\n' "${LESSON_ONE_CALL-}"
)
```

Kết quả minh họa thường là:

```text
1. Parent shell value: alpha
2. Child local-only: []
3. Child exported: [beta]
4. One-call: [gamma]
5. Parent one-call: []
```

Ba cơ chế được thể hiện: biến shell thông thường, biến export và biến được `env NAME=value command` đặt **chỉ cho lần khởi chạy**. Việc dùng subshell giúp giảm nguy cơ để lại tên thử nghiệm trong phiên tương tác. Trên môi trường đã có tên trùng, hãy đổi tiền tố minh họa để tránh va chạm.

## 8. PowerShell: Environment provider (`Env:`) là công cụ tương ứng

Trên Windows, Linux hoặc macOS có cài PowerShell, **Environment provider** trình bày các mục môi trường của tiến trình dưới một ổ PowerShell tên `Env:`. Các cmdlet chung như `Get-ChildItem`, `Get-Item` và `Test-Path` có thể thao tác với provider này.

### 8.1. Liệt kê môi trường của tiến trình

```powershell
Get-ChildItem Env:
```

Đầu ra thường có hai cột `Name` và `Value`. Ví dụ:

```text
Name        Value
----        -----
APP_MODE    demo
PATH        C:\Windows\System32;C:\Tools
TEMP        C:\Users\Lan\AppData\Local\Temp
```

Đây chỉ là dữ liệu minh họa, **không phải các giá trị bắt buộc** của mọi máy Windows.

Để sắp xếp kết quả theo tên:

```powershell
Get-ChildItem Env: | Sort-Object Name
```

**Cảnh báo:** câu lệnh này vẫn in **giá trị** nếu PowerShell hiển thị các cột mặc định. Khi dùng trên runner có chứa secret, tránh ghi toàn bộ kết quả ra log.

### 8.2. Tra cứu một biến theo tên

```powershell
# Cách 1: truy cập trực tiếp qua cú pháp biến môi trường.
$env:PATH

# Cách 2: xem item của Environment provider.
Get-Item -LiteralPath 'Env:PATH'

# Cách 3: lấy thuộc tính tên và giá trị.
Get-Item -LiteralPath 'Env:PATH' |
    Select-Object Name, Value
```

`$env:PATH` là cách đọc giá trị qua cú pháp **biến môi trường PowerShell**; `Get-Item Env:PATH` trả đối tượng do provider cung cấp, có thể xem các thuộc tính như `Name` và `Value`. Đây là chức năng tương ứng khi người dùng muốn kiểm tra một tên mà trên Unix có thể dùng `printenv PATH`.

### 8.3. Kiểm tra tồn tại mà không in giá trị

```powershell
if (Test-Path -LiteralPath 'Env:APP_MODE') {
    Write-Output 'APP_MODE exists in process environment'
}
else {
    Write-Output 'APP_MODE is missing from process environment'
}
```

`Test-Path` trả giá trị Boolean về sự hiện diện của item trong Environment provider. Khi mục đích là chẩn đoán **có/không**, cách này tránh in giá trị vốn có thể nhạy cảm.

Nếu cần lấy item nhưng **không muốn lỗi đỏ khi tên không tồn tại**:

```powershell
$entry = Get-Item -LiteralPath 'Env:APP_MODE' -ErrorAction SilentlyContinue

if ($null -eq $entry) {
    Write-Output 'APP_MODE is not found'
}
else {
    Write-Output 'APP_MODE is found'
}
```

Trong đoạn trên, biến PowerShell `$entry` chỉ giữ thông tin tra cứu; không nên nhầm nó với mục môi trường `APP_MODE`.

### 8.4. Chỉ liệt kê tên, lọc theo tiền tố

```powershell
# Chỉ in tên, không in giá trị.
Get-ChildItem Env: |
    Select-Object -ExpandProperty Name |
    Sort-Object

# Tìm các tên bắt đầu bằng APP_ (chỉ in tên).
Get-ChildItem Env: |
    Where-Object { $_.Name -like 'APP_*' } |
    Select-Object -ExpandProperty Name |
    Sort-Object
```

Lọc theo **Name** giúp giảm dữ liệu phải xem. Toán tử `-like` sử dụng wildcard của PowerShell, không phải biểu thức chính quy của `grep`; dấu `*` nghĩa là chuỗi ký tự bất kỳ.

## 9. PowerShell: khác nhau giữa `$env:NAME` và `$NAME`

PowerShell có **biến PowerShell thông thường** và **biến môi trường**; chúng là hai bảng dữ liệu khác nhau.

```powershell
$LessonMode = 'shell-variable'
$env:LESSON_MODE = 'process-environment'

Write-Output $LessonMode
Write-Output $env:LESSON_MODE
```

Kết quả:

```text
shell-variable
process-environment
```

Nếu chạy một chương trình con, thông thường chỉ **môi trường của tiến trình** được truyền theo cơ chế của hệ điều hành. Biến `$LessonMode` không tự trở thành mục môi trường `LESSON_MODE`.

Trong PowerShell, `Get-Variable` tra cứu **biến PowerShell**, còn `Get-ChildItem Env:` tra cứu **Environment provider**:

```powershell
Get-Variable -Name LessonMode
Get-Item -LiteralPath 'Env:LESSON_MODE'
```

**Quan trọng:** Cú pháp `$env:NAME` có thể trả `$null` khi mục môi trường không tồn tại. Nếu cần phân biệt chính xác một item đang tồn tại hay không, dùng `Test-Path -LiteralPath 'Env:NAME'`. Hành vi với giá trị chuỗi rỗng có thể phụ thuộc phiên bản PowerShell và cách tạo biến, vì vậy không suy ra sự hiện diện chỉ từ việc một chuỗi hiển thị là rỗng.

### 9.1. Tránh để lại biến thử nghiệm trong phiên chính

Trong PowerShell, có thể dùng một scriptblock được thực thi bằng toán tử `&` để tạo **scope con cho biến PowerShell**:

```powershell
$LessonMode = 'outside'

& {
    $LessonMode = 'local-to-scriptblock'
    Write-Output "Inner: $LessonMode"
}

Write-Output "Outer: $LessonMode"
```

Tuy nhiên, **biến môi trường `$env:...` gắn với tiến trình**: chỉ dùng scope con **không tự cô lập sửa đổi môi trường**. Nếu muốn thử thay đổi mục môi trường mà không ảnh hưởng tiến trình PowerShell đang dùng, nên khởi chạy một **PowerShell con**; hoặc lưu chính xác trạng thái cũ và khôi phục trong `finally` khi có lý do phù hợp.

Đối với bài học này, các lệnh tra cứu `Test-Path`/`Get-Item` là đủ để quan sát mà không cần đổi cấu hình.

## 10. PowerShell trên Windows: Process, User và Machine không đồng nhất

Trên Windows, người dùng có thể nhìn thấy biến môi trường ở nhiều mức cấu hình:

- **Process:** môi trường đang có trong **tiến trình hiện tại**.
- **User:** giá trị cấu hình cho tài khoản người dùng.
- **Machine:** giá trị cấu hình ở phạm vi máy.

Environment provider `Env:` và `$env:NAME` phản ánh chủ yếu **môi trường của tiến trình PowerShell hiện tại**. Để đọc các mức cấu hình Windows qua .NET, có thể dùng:

```powershell
# Môi trường của tiến trình PowerShell hiện tại:
[Environment]::GetEnvironmentVariable(
    'APP_MODE',
    [System.EnvironmentVariableTarget]::Process
)

# Trên Windows: cấu hình ở phạm vi người dùng:
[Environment]::GetEnvironmentVariable(
    'APP_MODE',
    [System.EnvironmentVariableTarget]::User
)

# Trên Windows: cấu hình ở phạm vi máy:
[Environment]::GetEnvironmentVariable(
    'APP_MODE',
    [System.EnvironmentVariableTarget]::Machine
)
```

Đây là các phép **đọc**. Chúng có thể trả `$null` khi tên chưa được đặt ở phạm vi tương ứng. Các mục `User`/`Machine` có cơ chế và hỗ trợ phụ thuộc hệ điều hành, nên **không suy ra tính di động sang PowerShell trên Linux/macOS**.

**Vì sao các giá trị có thể khác nhau?** Khi một tiến trình được tạo, nó nhận môi trường từ quá trình khởi tạo tương ứng. Sau đó, một thay đổi ở cấu hình User/Machine không nhất thiết làm môi trường của tiến trình đã chạy lập tức thay đổi. Vì vậy, kiểm tra `$env:APP_MODE` ngay trong tiến trình CI hoặc dịch vụ thường có ý nghĩa hơn việc chỉ nhìn cài đặt của tài khoản đăng nhập khác.

## 11. Command Prompt: kiểm tra bằng `set` và `if defined`

Trong **Command Prompt** (`cmd.exe`), cách viết khác cả Bash lẫn PowerShell:

```bat
REM In tất cả các mục môi trường trong phiên cmd hiện tại:
set

REM In PATH:
echo %PATH%

REM In các mục có tên bắt đầu bằng APP_:
set APP_
```

`set` không đối số liệt kê môi trường; `set APP_` tìm **theo tiền tố tên**, nên có thể in nhiều mục như `APP_MODE` và `APP_ROOT`. Điều này khác với truy vấn chính xác một biến bằng `printenv NAME`.

Kiểm tra tên có tồn tại mà **không hiển thị giá trị**:

```bat
if defined APP_MODE (
  echo APP_MODE is defined
) else (
  echo APP_MODE is not defined
)
```

Trong CMD, `set NAME=value` thiết lập biến của phiên CMD hiện tại, còn `set NAME=` thường xóa biến. Vì vậy, không nên giả định CMD có cách giữ/nhận diện biến môi trường chuỗi rỗng giống mọi phiên bản PowerShell.

**Bẫy với `echo %NAME%`:** nếu biến chưa tồn tại, phép mở rộng có thể làm câu lệnh trở thành `echo` không kèm đối số, khiến CMD in trạng thái bật/tắt echo thay vì một thông báo rõ rằng biến bị thiếu. Khi chỉ muốn kiểm tra sự hiện diện, dùng `if defined`.

### 11.1. Đừng nhầm `set` và `setx`

`set` tác động lên môi trường của **phiên CMD hiện tại**. `setx` là tiện ích Windows dùng để ghi giá trị cấu hình cho **các tiến trình được tạo về sau** trong phạm vi phù hợp; nó **không đồng bộ tức thời** giá trị vào phiên CMD đang chạy.

Bài học chỉ yêu cầu **kiểm tra biến**, nên không cần sử dụng `setx`. Việc thay đổi cấu hình User/Machine cần được thiết kế riêng, nhất là với `PATH`, vì giá trị sai có thể khiến nhiều chương trình không còn được tìm thấy.

## 12. Bảng đối chiếu nhanh theo shell

| Mục đích | Bash/Unix | PowerShell | Command Prompt |
| --- | --- | --- | --- |
| Liệt kê toàn bộ tên và giá trị | `env` | `Get-ChildItem Env:` | `set` |
| In giá trị của một mục môi trường | `printenv PATH` | `$env:PATH` hoặc `(Get-Item Env:PATH).Value` | `echo %PATH%` |
| Kiểm tra tồn tại, tránh in giá trị | `if printenv NAME >/dev/null 2>&1; then ...` | `Test-Path -LiteralPath 'Env:NAME'` | `if defined NAME (...)` |
| Chỉ liệt kê tên môi trường | `compgen -e` (Bash) | `Get-ChildItem Env: \| Select-Object -ExpandProperty Name` | Không có builtin đơn giản tương đương chỉ in tên mà không duyệt/parse |
| Xem biến shell chưa xuất | `declare -p NAME` (Bash) | `Get-Variable NAME` | `set` chủ yếu thao tác môi trường CMD |
| Tra cứu nguồn cấu hình User/Machine | Công cụ/cấu hình hệ thống tùy OS | `[Environment]::GetEnvironmentVariable(..., User/Machine)` trên Windows | Cần công cụ Windows thích hợp; `set` chỉ nhìn phiên |
| Thử truyền biến chỉ cho lệnh con | `env NAME=value command` | Thiết lập môi trường cho tiến trình con bằng cơ chế phù hợp | CMD có cơ chế `set` trong script/batch và phạm vi riêng |

**Không thể sao chép một cột sang cột khác**: `env`/`printenv` thường là tiện ích Unix; `Env:` là PowerShell provider; `%NAME%` và `if defined` thuộc CMD. Cùng một máy Windows có thể mở PowerShell, Command Prompt và Bash trong WSL với ba cách kiểm tra khác nhau.

## 13. Vì sao kết quả khác nhau giữa terminal, SSH, WSL, container và CI?

Giả sử `printenv PATH` trên laptop có đường dẫn của Git nhưng trong CI lại không có. Điều này thường là **khác môi trường tiến trình**, không phải lỗi của lệnh `printenv`.

| Môi trường | Điều có thể làm môi trường khác nhau |
| --- | --- |
| Terminal tương tác | Shell profile, cấu hình người dùng, người dùng đăng nhập |
| Script không tương tác | Không nạp cùng startup file; biến chưa được export |
| SSH đến máy xa | Tiến trình chạy ở máy khác, tài khoản khác, chính sách truyền biến khác |
| Container | Image và cấu hình runtime/container quyết định môi trường ban đầu |
| CI/CD | Runner, job, step, secret store và quy tắc truyền biến riêng |
| Windows service / Task Scheduler | Tài khoản hệ thống, thời điểm khởi chạy, cấu hình Process/User/Machine |
| WSL | Shell Linux có môi trường Unix riêng và một số cơ chế truyền/biến đổi từ Windows tùy cấu hình |

Khi chẩn đoán:

1. Xác định **đúng tiến trình đang lỗi** và shell đang thực thi.
2. Kiểm tra **tên biến cần thiết**, hạn chế in mọi giá trị.
3. So sánh khác biệt `PATH`, tên runtime, tài khoản và thư mục làm việc bằng các công cụ phù hợp.
4. Kiểm tra biến được thiết lập ở đâu: cấu hình runner, script, shell profile, User/Machine hay chương trình gọi.
5. Xác thực hành vi chương trình sau khi sửa cấu hình, vì biến tồn tại không đồng nghĩa giá trị đúng.

Một script đọc biến ngay sau khi một tiến trình khác thay đổi giá trị **không thể giả định** môi trường của nó đã được cập nhật; các tiến trình đang chạy thường giữ môi trường riêng.

## 14. An toàn: tránh làm lộ secret khi kiểm tra môi trường

Biến môi trường thường được dùng để truyền cấu hình, trong đó có thể có **token, mật khẩu, khóa API hoặc chuỗi kết nối**. Việc một biến nằm trong environment **không làm nội dung của nó được che giấu tự động**.

Tránh các thao tác như sau trong log chia sẻ:

```bash
# Không nên ghi toàn bộ ra log CI khi môi trường có secret:
# env
# printenv API_TOKEN
```

```powershell
# Không nên in toàn bộ giá trị trên runner có secret:
# Get-ChildItem Env:
# Write-Output $env:API_TOKEN
```

Thay vào đó, hỏi **biến có tồn tại không** mà không in giá trị.

Bash/Unix:

```bash
if printenv API_TOKEN >/dev/null 2>&1; then
  printf 'API_TOKEN: present\n'
else
  printf 'API_TOKEN: missing\n' >&2
fi
```

PowerShell:

```powershell
if (Test-Path -LiteralPath 'Env:API_TOKEN') {
    Write-Output 'API_TOKEN: present'
}
else {
    Write-Output 'API_TOKEN: missing'
}
```

CMD:

```bat
if defined API_TOKEN (echo API_TOKEN: present) else (echo API_TOKEN: missing)
```

Đây là kiểm tra **sự hiện diện**, chưa xác minh secret có hợp lệ, còn hạn sử dụng hay đúng quyền. Khi cần kiểm thử kết nối, hãy để ứng dụng xác thực với hệ thống đích và chỉ báo lỗi an toàn.

Tránh bật chế độ in mọi lệnh và giá trị như `set -x` của Bash trong những đoạn xử lý secret. Không gửi output `env`, bản chụp terminal hoặc nhật ký có dữ liệu riêng tư cho bên ngoài khi chưa kiểm tra và che giá trị nhạy cảm.

## 15. Các tình huống dễ nhầm khi dùng lệnh tra cứu

### 15.1. `echo "$MY_VAR"` thấy giá trị nhưng `printenv MY_VAR` không thấy

**Nguyên nhân thường gặp:** biến được gán trong Bash nhưng chưa `export`.

```bash
(
  LESSON_VAR=demo
  printf 'Shell: %s\n' "$LESSON_VAR"

  if printenv LESSON_VAR >/dev/null 2>&1; then
    printf 'Exported\n'
  else
    printf 'Not exported\n'
  fi
)
```

Nếu cần truyền giá trị sang chương trình con, dùng `export` khi thiết lập hoặc `env NAME=value command` cho lần chạy cụ thể.

### 15.2. `printenv` không in ký tự nhưng trả mã 0

**Khả năng:** biến đã được đặt với **chuỗi rỗng**. Kiểm tra mã thoát và hợp đồng cấu hình. Không suy ra là “unset” chỉ vì màn hình có một dòng trống.

### 15.3. `Get-Item Env:APP_MODE` báo không tìm thấy nhưng `$APP_MODE` có giá trị

**Nguyên nhân:** `$APP_MODE` là **biến PowerShell thông thường**; `Env:APP_MODE` là môi trường tiến trình. Đặt tên giống nhau không làm chúng tự đồng bộ.

### 15.4. Biến có ở cấu hình Windows User nhưng không có trong tiến trình đang chạy

**Khả năng:** tiến trình được tạo trước khi cập nhật, dùng tài khoản khác hoặc không nhận cấu hình đó trong môi trường thực thi. Hãy kiểm tra `$env:NAME` trong **đúng tiến trình** thay vì chỉ xem User/Machine.

### 15.5. `set APP` in ra nhiều giá trị khi chỉ muốn kiểm tra `APP`

**Nguyên nhân:** CMD `set` với đối số tên tìm **theo tiền tố**. Dùng `if defined APP` nếu chỉ hỏi sự hiện diện; khi in chính xác một giá trị phải hiểu quy tắc `%APP%` và khả năng tên chưa được đặt.

### 15.6. `env | grep '^APP_MODE='` thất bại trong CI dù ứng dụng có cấu hình

**Khả năng:** tên khác, giá trị chưa export, dùng shell hoặc runner khác, hoặc biến được truyền trực tiếp vào ứng dụng mà không vào bước kiểm tra. Ngoài ra, chuỗi environment có thể chứa xuống dòng nên **parse bản dump bằng từng dòng** không phải cách đủ chặt để xử lý dữ liệu tùy ý. Ưu tiên kiểm tra theo tên trong chính môi trường ứng dụng sẽ chạy.

## 16. Bài tập thực hành an toàn

### Bài A — So sánh `env` và `printenv`

Trên Linux/macOS hoặc môi trường Unix có `printenv`:

```bash
printenv PATH

# Nếu muốn xem sự hiện diện, tránh hiển thị giá trị:
if printenv PATH >/dev/null 2>&1; then
  printf 'PATH is present\n'
fi
```

**Kỳ vọng:** ở môi trường shell thông thường, `PATH` thường tồn tại. Dòng đầu hiển thị nội dung `PATH`; dòng sau xác nhận tên có mặt, không in giá trị.

### Bài B — Giá trị shell có được xuất sang tiến trình con không?

```bash
(
  LESSON_ONLY_HERE='A'
  export LESSON_TO_CHILD='B'

  sh -c 'printf "A=[%s] B=[%s]\n" "$LESSON_ONLY_HERE" "$LESSON_TO_CHILD"'
)
```

**Kỳ vọng:** thông thường `A=[]` và `B=[B]`. Thử nghiệm nằm trong subshell để không giữ hai biến sau khi kết thúc.

### Bài C — Kiểm tra ba trạng thái trong Bash

```bash
(
  unset LESSON_STATE
  if [ "${LESSON_STATE+x}" = x ]; then echo set; else echo unset; fi

  export LESSON_STATE=''
  if [ "${LESSON_STATE+x}" = x ]; then echo set; else echo unset; fi

  if [ -n "$LESSON_STATE" ]; then echo nonempty; else echo empty; fi
)
```

**Kỳ vọng:** ba dòng lần lượt là `unset`, `set`, `empty`. Phép thử kiểm tra tên biến đã được đặt và giá trị có rỗng hay không, là hai điều khác nhau.

### Bài D — Chỉ liệt kê tên môi trường trên PowerShell

```powershell
Get-ChildItem Env: |
    Select-Object -ExpandProperty Name |
    Sort-Object

Test-Path -LiteralPath 'Env:PATH'
```

**Kỳ vọng:** danh sách chỉ có tên, không in giá trị. Trên một phiên PowerShell thông thường, biến `Path/PATH` thường có mặt; kết quả kiểm tra tồn tại là Boolean.

### Bài E — So sánh CMD và PowerShell mà không sửa biến

Trong Command Prompt:

```bat
if defined PATH (echo PATH present) else (echo PATH missing)
```

Trong PowerShell:

```powershell
Test-Path -LiteralPath 'Env:PATH'
```

**Kỳ vọng:** hai cách đều kiểm tra môi trường của tiến trình shell riêng. Nếu hai shell được mở trong những ngữ cảnh khác nhau, giá trị hoặc sự hiện diện của biến có thể khác nhau.

### Bài F — Đọc Process và User trên Windows

Trong PowerShell **trên Windows**:

```powershell
[Environment]::GetEnvironmentVariable(
  'TEMP',
  [System.EnvironmentVariableTarget]::Process
)

[Environment]::GetEnvironmentVariable(
  'TEMP',
  [System.EnvironmentVariableTarget]::User
)
```

**Kỳ vọng:** có thể nhận được giá trị khác nhau hoặc `$null` ở một trong hai phạm vi. Đó là phép đọc, không làm thay đổi cấu hình hệ thống.

## 17. Câu hỏi tự kiểm tra

1. **`env` không có đối số dùng để làm gì?** In môi trường mà chương trình `env` nhìn thấy, thường theo dạng `NAME=VALUE`.
2. **`env APP_MODE` có tương đương `printenv APP_MODE` không?** Không. `env` coi một tên đơn như tên chương trình cần gọi, không phải yêu cầu in một biến.
3. **Vì sao một biến Bash xuất hiện khi `echo` nhưng không xuất hiện trong `printenv`?** Vì biến có thể chưa được `export`.
4. **`printenv NAME` không hiển thị ký tự có đủ để kết luận NAME chưa đặt?** Không. Biến có thể đã đặt với chuỗi rỗng; cần xem mã thoát và quy tắc của công cụ.
5. **`${NAME+x}` kiểm tra điều gì trong Bash?** Biến được đặt hay chưa trong shell hiện tại, không tự chứng minh nó đã export.
6. **PowerShell tra cứu môi trường của tiến trình bằng provider nào?** `Env:`, qua `Get-ChildItem Env:`, `Get-Item Env:NAME`, `Test-Path Env:NAME` hoặc cú pháp `$env:NAME`.
7. **`Get-Variable NAME` và `Get-Item Env:NAME` có tương đương không?** Không. Một lệnh tra biến PowerShell, lệnh kia tra environment provider.
8. **Trong CMD, vì sao `set APP` có thể in nhiều tên?** Vì `set` lọc theo tiền tố.
9. **Biến User của Windows và biến Process có luôn bằng nhau không?** Không. Tiến trình có môi trường riêng, có thể khác do tài khoản, thời điểm khởi chạy và cấu hình.
10. **Khi kiểm tra sự hiện diện của API token trong CI, có nên in `env` ra log?** Không. Chỉ kiểm tra tên/tồn tại và che giá trị; sự hiện diện cũng chưa chứng minh token hợp lệ.
11. **`printenv` có phải lệnh bắt buộc của mọi hệ POSIX không?** Không. Nó phổ biến nhưng không được đảm bảo ở mọi môi trường tối giản; `env` là tiện ích POSIX quen thuộc.
12. **Một tiến trình con sửa môi trường của nó có tự đổi môi trường tiến trình cha không?** Thông thường không; các tiến trình có môi trường riêng.

**Ghi nhớ:** `env` và `printenv` cho thấy **môi trường tiến trình con trên Unix**, còn `Env:` trong PowerShell và `set` của CMD giúp đọc môi trường tương ứng trên Windows. Luôn phân biệt **biến shell chưa export**, **biến môi trường của tiến trình**, **cấu hình User/Machine** và **giá trị rỗng hoặc chưa đặt**. Trong tự động hóa, kiểm tra đúng biến ở đúng tiến trình, dùng mã thoát hoặc phép thử tồn tại và tránh đưa bí mật vào log để chẩn đoán an toàn, có thể kiểm chứng.
