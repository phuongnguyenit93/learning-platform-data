# Trích dẫn lồng nhau khi đi qua nhiều trình phân tích

Khi một dòng lệnh đi qua Bash, `bash -c`, SSH, PowerShell, `cmd /c` hoặc tệp cấu hình CI, nó có thể bị **phân tích cú pháp nhiều lần** trước khi chương trình cuối cùng nhận được dữ liệu. Một cặp dấu nháy bảo vệ chuỗi có khoảng trắng ở shell đầu tiên chưa chắc bảo vệ nó ở shell thứ hai, bởi shell đầu tiên thường đã loại bỏ dấu nháy đó.

Bài học thuộc chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung tập trung vào *nested quoting* trong môi trường dòng lệnh, cách kiểm soát biến, dấu nháy, dấu gạch chéo và đối số qua nhiều trình phân tích để tự động hóa bằng Bash và PowerShell **an toàn, dễ kiểm tra**. Các ví dụ làm rõ khi nào cần escaping, khi nào nên truyền dữ liệu qua tham số và vì sao việc ghép dữ liệu động vào một chuỗi mã lệnh là nguy hiểm.

> Nguyên tắc cốt lõi: **Nếu có thể truyền dữ liệu như một đối số hoặc qua stdin, đừng biến nó thành chuỗi mã rồi yêu cầu shell phân tích thêm lần nữa.**

## 1. Một câu lệnh có thể đi qua bao nhiêu parser?

Các lớp thường gặp:

1. **Định dạng chứa lệnh** như JSON hoặc YAML xử lý ký tự escape của chính nó.
2. **Shell gọi lệnh** (Bash, PowerShell, CMD) mở rộng biến, xử lý nháy và tạo đối số.
3. **Shell được gọi tiếp theo** (chẳng hạn `bash -c`, `sh -c`, `pwsh -Command`, `cmd /c` hoặc shell từ xa qua SSH) phân tích **chuỗi mã** nhận được.
4. **Chương trình cuối** có thể tiếp tục phân tích regex, JSON filter, glob hoặc một ngôn ngữ riêng.

```text
Tệp cấu hình / terminal
        │
        ▼
JSON / YAML parser (nếu có)
        │
        ▼
Bash / PowerShell / CMD của caller
        │
        ├─────────────► Gọi native executable trực tiếp
        │                         │
        ▼                         │
bash -c / cmd /c / SSH / pwsh      │
        │                         │
        ▼                         ▼
Shell con tách mã thành argv ─► Chương trình đích
                                  │
                                  ▼
                         Parser riêng của ứng dụng
```

**Không phải lệnh nào cũng đi qua mọi lớp.** Khi Bash gọi một executable trực tiếp, nó thông thường chuyển các đối số đã xử lý vào tiến trình mà không khởi chạy thêm Bash. Nhưng `bash -c` chủ động tạo một lần phân tích mã mới.

Dấu nháy là **cú pháp** của một parser. Sau khi parser dùng chúng để tạo ranh giới đối số, dấu nháy thường bị loại bỏ. Vì vậy, parser sau **không tự nhìn thấy dấu nháy đã được dùng bởi parser trước**.

## 2. Đối số `argv` khác với một chuỗi lệnh

Giả sử muốn in đúng ba giá trị:

```text
A B
x*y
literal $HOME
```

Trong Bash:

```bash
printf '<%s>\n' 'A B' 'x*y' 'literal $HOME'
```

Đầu ra:

```text
<A B>
<x*y>
<literal $HOME>
```

Ba giá trị là **ba đối số dữ liệu**. Dấu `*` không được mở rộng thành tên tệp; `$HOME` không được thay bằng thư mục nhà vì được đặt trong nháy đơn khi Bash **phân tích dòng lệnh**.

Trong ứng dụng native, ta quan tâm tới:

```text
program = printf
arg[0]  = <%s>\n
arg[1]  = A B
arg[2]  = x*y
arg[3]  = literal $HOME
```

Sự khác biệt then chốt: **một mảng đối số** đã có ranh giới rõ ràng không cần parser shell thứ hai. **Một chuỗi lệnh** phải được parser mới đọc lại, và các ký tự nháy hoặc điều khiển trong chuỗi có thể đổi nghĩa.

## 3. Nhắc lại quoting trong Bash

| Viết trong Bash | Ý nghĩa chủ yếu |
| --- | --- |
| `$value` không quote | Có thể bị tách từ và globbing sau khi mở rộng |
| `'$value'` | Giữ nguyên văn bản, không mở rộng biến |
| `"$value"` | Mở rộng biến nhưng giữ giá trị thành một đối số |
| `'text'"$value"'more'` | Ghép các mảnh liền nhau thành một đối số |
| `My\ Folder` | Backslash bảo vệ dấu cách ở ngữ cảnh không quote |
| `"$(command)"` | Command substitution vẫn hoạt động trong nháy kép |

Ví dụ:

```bash
name='An Bình'
printf '%s\n' '$name'
printf '%s\n' "$name"
printf '%s\n' 'Xin chào, '"$name"'!'
```

Kết quả:

```text
$name
An Bình
Xin chào, An Bình!
```

Dấu nháy đơn Bash **không lồng trực tiếp** vào chính chuỗi nháy đơn. Muốn tạo giá trị `O'Brien`:

```bash
printf '%s\n' "O'Brien"
printf '%s\n' 'O'\''Brien'
```

Cách thứ hai ghép ba mảnh trong cùng một từ. Đây là kỹ thuật hữu ích khi viết câu lệnh **tĩnh**, không phải lý do để ghép dữ liệu không tin cậy thành mã shell.

## 4. Quan sát ranh giới đối số để debug

Thay vì đoán, dùng một chương trình in số lượng và nội dung đối số:

```bash
bash -c '
  index=0
  for arg in "$@"; do
    printf "arg[%d]=<%s>\n" "$index" "$arg"
    index=$((index + 1))
  done
' _ 'A B' 'x*y' 'literal $HOME'
```

Kết quả:

```text
arg[0]=<A B>
arg[1]=<x*y>
arg[2]=<literal $HOME>
```

Cú pháp `bash -c 'script' name arg1 arg2` có ý nghĩa:

- `script` là **chuỗi mã** được Bash mới phân tích.
- `name` đầu tiên sau mã trở thành `$0` trong Bash mới; ta thường dùng `_` làm tên giả.
- Các tham số tiếp theo trở thành `$1`, `$2` và `"$@"`.

Dùng `"$@"` trong Bash giúp bảo toàn ranh giới đối số, kể cả đối số rỗng. Đây là một công cụ rất quan trọng khi đi qua nhiều lớp.

## 5. `bash -c` tạo một lượt phân tích cú pháp mới

Ví dụ:

```bash
bash -c 'printf "inner=<%s>\n" "$1"' _ 'A B'
```

**Lượt 1 – Bash bên ngoài:** dấu nháy đơn giữ nguyên đoạn mã `printf "inner=<%s>\n" "$1"` thành **một đối số** của `bash -c`; `'A B'` được gửi thành một đối số dữ liệu riêng.

**Lượt 2 – Bash bên trong:** phân tích đoạn mã, mở rộng `$1` thành `A B` bên trong nháy kép và gọi `printf`.

Kết quả:

```text
inner=<A B>
```

Nếu bỏ nháy đơn quanh phần mã ở shell ngoài, dấu `$1` có thể được shell ngoài mở rộng quá sớm hoặc nháy bên trong bị xử lý sai.

### 5.1. Lỗi khi chèn dữ liệu vào chuỗi mã

Giả sử dữ liệu có dấu nháy đơn:

```bash
name="O'Brien"

# Không nên ghép input vào cú pháp mã như sau:
# bash -c "printf '%s\n' '$name'"
```

Bash ngoài có thể mở rộng `$name`, rồi Bash con thấy một dấu `'` không khớp trong chuỗi mã, gây lỗi. Dữ liệu phức tạp hơn có thể tạo nguy cơ **shell injection**.

Dùng **mã cố định, dữ liệu qua đối số**:

```bash
name="O'Brien"
bash -c 'printf "name=<%s>\n" "$1"' _ "$name"
```

Kết quả:

```text
name=<O'Brien>
```

Dấu nháy đơn của tên là **dữ liệu**. Bash con không phân tích lại nội dung `$1` thành mã shell.

### 5.2. Không nhầm `$0` và `$1`

```bash
first='a b'
second='x*y'

bash -c '
  printf "first=<%s>\n" "$1"
  printf "second=<%s>\n" "$2"
' _ "$first" "$second"
```

`_` giữ chỗ `$0`, còn dữ liệu được nhận đúng bởi `$1` và `$2`. Nếu quên vị trí `$0`, tham số có thể bị lệch một bậc so với ý định.

## 6. Ba lớp Bash và độ khó tăng nhanh của nested quoting

Ví dụ sau chỉ dùng để hiểu cơ chế:

```bash
value='a "quoted" value'

bash -c 'bash -c '\''printf "<%s>\n" "$1"'\'' _ "$1"' _ "$value"
```

Kết quả dự kiến:

```text
<a "quoted" value>
```

Mỗi cấp phải giữ đủ dấu nháy cho cấp kế tiếp:

1. Bash ngoài tạo chuỗi mã cho Bash giữa và truyền `value` thành đối số.
2. Đoạn `'\''` đưa một **ký tự nháy đơn thật** vào chuỗi mã dành cho Bash giữa.
3. Bash giữa phân tích mã rồi tạo lời gọi `bash -c` cho Bash trong cùng.
4. Bash trong cùng in `$1` như dữ liệu.

Cách này **khó bảo trì**. Trong dự án thật, ưu tiên dùng tệp script có tên, truyền đối số `"$@"` hoặc stdin, thay vì lồng nhiều `bash -c`.

## 7. Chọn giao thức truyền dữ liệu thay vì ghép mã

| Cách gọi | Dữ liệu đi theo cách nào? | Nhận xét |
| --- | --- | --- |
| `bash -c "$code"` với `code` lắp từ input | Bị phân tích thành mã | Khó quote, nguy cơ injection |
| `bash -c 'code "$1"' _ "$value"` | Tham số vị trí | Mã tĩnh, dữ liệu rõ ràng |
| `bash ./job.sh "$value"` | Đối số tệp script | Dễ bảo trì và kiểm tra |
| `program -- "$value"` | Đối số chương trình trực tiếp | Không có shell thứ hai; `--` cần được chương trình hỗ trợ |
| `printf '%s\n' "$value" \| program` | Dữ liệu qua stdin | Phù hợp khi chương trình có giao thức stdin |

**Đừng mặc định `--` hoạt động với mọi executable.** Nó chỉ là quy ước kết thúc option ở các công cụ có hỗ trợ. Khi chương trình có parser riêng, phải xem tài liệu để chọn cơ chế truyền dữ liệu đúng.

## 8. SSH: shell địa phương và shell ở máy từ xa

SSH thường bổ sung một ranh giới parser. Khi chạy lệnh từ xa, shell **địa phương** trước hết phân tích lệnh `ssh`. Sau đó SSH truyền nội dung lệnh từ xa để **shell phía remote** xử lý. Đường dẫn, biến môi trường và quy tắc quoting của hai máy có thể khác nhau.

Ví dụ từ Bash địa phương:

```bash
ssh dev@example.org 'printf "remote HOME=%s\n" "$HOME"'
```

- Nháy đơn khiến **Bash địa phương** giữ nguyên `$HOME` trong chuỗi lệnh.
- Shell **từ xa** nhận mã `printf "remote HOME=%s\n" "$HOME"` và mở rộng `$HOME` tại máy từ xa.
- `dev@example.org` chỉ là hostname và tài khoản minh họa, không phải địa chỉ cần kết nối khi làm bài.

Nếu dùng nháy kép ở lớp ngoài:

```bash
ssh dev@example.org "printf 'client HOME=%s\n' '$HOME'"
```

`$HOME` được **Bash địa phương** mở rộng trước khi SSH gửi chuỗi. Hai lệnh không tương đương. Mẫu này chỉ để phân biệt parser; không nên dùng với giá trị tùy ý vì dấu nháy đơn trong dữ liệu có thể phá cú pháp của shell remote.

### 8.1. Here-document có trích dẫn: gửi script tĩnh qua stdin

```bash
ssh dev@example.org 'bash -s' <<'REMOTE_SCRIPT'
printf 'Remote HOME=%s\n' "$HOME"
printf 'Literal text=%s\n' '$HOME'
REMOTE_SCRIPT
```

Khi delimiter của here-document được quote (`<<'REMOTE_SCRIPT'`), **Bash địa phương không mở rộng** biến và command substitution bên trong phần thân. Dữ liệu được chuyển qua stdin đến Bash từ xa; **Bash từ xa** mới phân tích mã.

Điều kiện: máy từ xa phải có Bash và cho phép phiên SSH. Cách này giúp đọc script rõ hơn nhiều lớp nháy, nhưng **không có nghĩa mọi dữ liệu động đều an toàn** khi chèn trực tiếp vào phần thân script.

### 8.2. Không giả định SSH giữ nguyên mảng đối số

```bash
# Không mặc định dữ liệu được giữ nguyên ranh giới ở remote:
# ssh dev@example.org some-tool "$user_value"
```

Lệnh SSH từ xa thông thường được biểu diễn thành **chuỗi lệnh** để shell remote xử lý. Nháy kép địa phương đã bị Bash địa phương tiêu thụ; dữ liệu có dấu cách hoặc dấu nháy có thể bị shell remote xử lý theo cách khác.

Nếu cần truyền giá trị bất kỳ qua SSH, hãy xây dựng một giao thức **dữ liệu** (stdin, tệp được truyền sang, API ứng dụng hoặc cơ chế escaping được xác định rõ cho remote shell), chứ không chỉ đặt dấu nháy ở máy địa phương rồi tin rằng remote thấy cùng cú pháp.

## 9. Docker: gọi trực tiếp khác với chạy `sh -c` trong container

Docker cho thấy rõ ranh giới giữa đối số native và chuỗi mã cần một shell:

```bash
# Gọi executable trực tiếp trong container:
docker exec demo-container /usr/bin/printf '<%s>\n' 'A B'
```

Nếu `demo-container` có executable `/usr/bin/printf` và đang chạy, Bash phía host tạo đối số, Docker chuyển chúng đến executable trong container. Ví dụ **không yêu cầu một shell trong container** phân tích lại đoạn mã.

Ngược lại:

```bash
# Gọi một shell trong container:
docker exec demo-container /bin/sh -c 'printf "<%s>\n" "$1"' _ 'A B'
```

Ở đây:

1. Bash host phân tích lệnh `docker exec`.
2. Docker chuyển một đối số mã cho `/bin/sh -c` trong container.
3. `sh` trong container phân tích `printf "<%s>\n" "$1"`; `$1` là `A B`.

Cần kiểm tra image thực tế: image tối giản có thể không chứa `/usr/bin/printf` hay `/bin/sh` tại vị trí minh họa. **Giảm số lớp parser** bằng cách gọi chương trình trực tiếp thường giúp dữ liệu ít có cơ hội bị diễn giải như mã.

## 10. JSON: dấu escape của JSON không phải dấu escape của Bash

Một chuỗi lệnh được đặt trong **JSON** phải đi qua JSON parser **trước** khi ứng dụng quyết định cách thực thi.

Ví dụ cấu hình minh họa:

```json
{
  "command": "bash -c 'printf \"<%s>\\n\" \"$1\"' _ \"A B\""
}
```

Thứ tự nếu ứng dụng dùng thuộc tính `command` để gọi Bash:

1. **JSON parser** chuyển `\"` thành dấu nháy kép thật, `\\` thành dấu gạch chéo ngược thật.
2. **Bash bên ngoài** xử lý chuỗi thành đối số cho `bash -c`; nháy đơn giữ nội dung mã.
3. **Bash bên trong** phân tích chuỗi mã `printf "<%s>\n" "$1"`, rồi in `A B`.

Đừng nhầm: **JSON chỉ là định dạng dữ liệu**. Chính ứng dụng tiêu thụ JSON mới quyết định có gọi shell hay không. Nếu ứng dụng gọi `exec` trực tiếp với đối số thì không có Bash ngoài; nếu dùng `sh -c` thì lại có parser khác.

### 10.1. Thiết kế tốt hơn khi bạn kiểm soát ứng dụng đọc JSON

Thay vì lưu một chuỗi lệnh:

```json
{
  "program": "/usr/bin/printf",
  "args": ["<%s>\\n", "A B"]
}
```

Ứng dụng có thể đọc `program` và `args`, rồi dùng API tạo tiến trình **không qua shell**. Cách này giữ ranh giới dữ liệu rõ ràng. Tên các field ở trên là một **thiết kế minh họa**, không phải định dạng bắt buộc của một sản phẩm.

**Lưu ý:** Trong JSON, chuỗi `\\n` sau khi JSON parser xử lý trở thành hai ký tự `\` và `n`. Sau đó `printf` có thể diễn giải chúng theo quy tắc chuỗi định dạng của `printf`. Đó là **hai cấp xử lý escape độc lập**.

## 11. YAML CI: block scalar giảm lỗi ở lớp cấu hình

Nhiều hệ thống CI dùng YAML và cho viết mã dưới dạng **block scalar**:

```yaml
run: |
  name='A "quoted" value'
  bash -c 'printf "name=<%s>\n" "$1"' _ "$name"
```

Với giả định runner truyền nội dung `run` cho **Bash**:

- YAML parser chỉ xử lý cấu trúc block scalar; nó không cần các escape dành cho chuỗi JSON.
- Bash của runner mở rộng `$name` khi tạo đối số cho Bash con.
- Bash con nhận `$1` và in đúng giá trị, kể cả dấu nháy kép bên trong dữ liệu.

**Block scalar chỉ giải quyết lớp YAML**, không loại bỏ nhu cầu quoting của Bash và `bash -c`. Mỗi nền tảng CI có quy tắc chọn shell riêng; không được mặc định đoạn mã Bash trên cũng chạy đúng dưới PowerShell hoặc CMD.

Một khối minh họa **PowerShell**:

```yaml
run: |
  $name = 'A "quoted" value'
  Write-Output $name
```

Ở đây parser của shell sẽ là PowerShell **chỉ khi runner được cấu hình tương ứng**. YAML không tự chạy lệnh. Một số công cụ còn hỗ trợ mảng đối số trực tiếp hoặc không chạy shell nào; phải xem giao diện thực thi của hệ thống đang dùng.

## 12. PowerShell: quy tắc nháy khác Bash

Trong PowerShell:

| Ví dụ | Hành vi |
| --- | --- |
| `'$env:PATH'` | Chuỗi nguyên văn, không mở rộng biến |
| `"$env:PATH"` | Mở rộng giá trị của biến môi trường |
| `'I''m here'` | Nháy đơn nội bộ được biểu diễn bằng hai nháy đơn |
| `"Length=$($name.Length)"` | Có subexpression `$(...)` |
| `& $exe --name $name` | Gọi executable và đưa các đối số riêng |
| `& "$exe --name $name"` | Thường sai ý định: cả chuỗi thành tên lệnh/đường dẫn |

Ví dụ:

```powershell
$name = 'An Bình'

Write-Output '$name'
Write-Output "$name"
Write-Output "Length: $($name.Length)"
```

Trong PowerShell, ký tự escape chủ yếu cho chuỗi mở rộng là **backtick**, không phải dấu gạch chéo ngược theo cách các ví dụ Bash hay JSON thường dùng. `\"` không nên được xem là cách escape nháy kép của PowerShell trong mọi trường hợp.

### 12.1. Gọi executable và giữ đối số bằng mảng

```powershell
$toolExe = 'C:\Tools\reporter.exe'
$name = 'A "quoted" value'
$toolArgs = @('--name', $name, '--mode', 'test')

& $toolExe @toolArgs
```

`&` là call operator, `@toolArgs` là array splatting. Dữ liệu và các option là những phần tử riêng biệt; không ghép chúng thành một chuỗi mã rồi đánh giá lại.

**Giới hạn phiên bản:** PowerShell 5.1 và PowerShell 7 có khác biệt về cách truyền một số đối số (như nháy kép nhúng và chuỗi rỗng) tới **ứng dụng native trên Windows**. PowerShell 7.3 trở lên có cơ chế `$PSNativeCommandArgumentPassing` để điều khiển hành vi. Khi cần tính chính xác tuyệt đối với một ứng dụng native, kiểm thử trong phiên PowerShell và môi trường Windows thực tế; đừng suy từ cú pháp shell rằng mọi executable sẽ nhận các ký tự giống nhau.

## 13. `pwsh -Command`, `-File` và một PowerShell con

`pwsh -Command` yêu cầu **PowerShell mới phân tích đoạn mã**, tạo thêm một lớp parser.

Ví dụ trong PowerShell, với `pwsh.exe` đúng tại đường dẫn đã kiểm tra:

```powershell
$pwshExe = 'C:\Program Files\PowerShell\7\pwsh.exe'
$childCode = 'Write-Output $env:PATH'

& $pwshExe -NoProfile -Command $childCode
```

`$childCode` là **mã tĩnh**, không nối đầu vào của người dùng. `$env:PATH` được PowerShell con đánh giá trong môi trường của chính tiến trình đó. Ví dụ không chạy được nếu chương trình `pwsh.exe` vắng mặt.

Nếu mã đã tồn tại trong một tệp, nên ưu tiên **`-File`**:

Tệp `C:\Scripts\child.ps1` minh họa:

```powershell
param([string] $Name)
Write-Output "Received: $Name"
```

Từ PowerShell caller:

```powershell
$name = 'A B'
& $pwshExe -NoProfile -NonInteractive -File 'C:\Scripts\child.ps1' -Name $name
```

Giao diện tham số của tệp script dễ đọc hơn việc lồng nhiều dấu nháy trong một chuỗi `-Command`. Khi chạy chương trình native, vẫn cần hiểu những khác biệt xử lý argv theo phiên bản PowerShell như ở phần 12.

## 14. CMD và `cmd /c` là một ngôn ngữ quoting khác

Trong Command Prompt, các ký tự `&`, `|`, `<`, `>`, `^` và `%` có quy tắc riêng. Khi gọi `cmd /c` từ PowerShell, mã bị phân tích **hai lần bởi hai ngôn ngữ khác nhau**.

Ví dụ từ PowerShell trên Windows:

```powershell
& $env:ComSpec /d /c 'echo ready'
& $env:ComSpec /d /c 'echo %TEMP%'
```

Ở lớp PowerShell, nháy đơn giữ nguyên chuỗi `echo %TEMP%`. Ở lớp CMD, `%TEMP%` được mở rộng theo môi trường của CMD con. `$env:ComSpec` thường chứa đường dẫn `cmd.exe`; phải xác minh trong môi trường chạy thực tế.

### 14.1. Các bẫy cần nhớ khi có CMD

- `%NAME%` có thể được mở rộng trong lúc **phân tích toàn bộ khối ngoặc** của batch, trước khi từng câu lệnh thực thi.
- Khi bật delayed expansion, `!NAME!` có quy tắc mới và dấu `!` trong dữ liệu trở thành trường hợp cần chú ý.
- `^` là ký tự escape của CMD trong nhiều ngữ cảnh, nhưng số lớp cần escape có thể thay đổi qua `cmd /c`.
- Cú pháp bóc dấu nháy của `cmd /c` phức tạp hơn một ví dụ đơn giản với `echo`, nhất là khi đường dẫn executable có khoảng trắng.

Đừng cố dùng một hàm “escape chuỗi chung” cho cả CMD, Bash và PowerShell. Với script Windows có logic đáng kể, tệp `.cmd`/`.bat` hoặc `.ps1` cố định, nhận dữ liệu qua tham số rõ ràng, thường dễ bảo trì hơn việc lồng nhiều `cmd /c "..."`.

## 15. Parser riêng của `grep`, `find` và `jq`

Không phải mọi parser đều là shell. Sau khi Bash tạo xong đối số, chương trình đích có thể tiếp tục giải thích **một ngôn ngữ riêng** như regex, glob hoặc bộ lọc JSON.

### 15.1. `grep`: Bash quoting không biến regex thành literal

Giả sử cần tìm đúng chuỗi `a.*b` trong một tệp, chứ không dùng `.*` làm regex.

```bash
pattern='a.*b'
file='./sample.txt'

grep -F -- "$pattern" "$file"
```

- `"$pattern"` bảo đảm Bash chuyển pattern thành **một đối số**, không tách từ hoặc globbing.
- `-F` yêu cầu `grep` dùng **fixed string**, nên dấu `.` và `*` được hiểu là ký tự dữ liệu.
- `--` ngăn pattern bắt đầu bằng dấu trừ bị nhầm là option, trong những công cụ hỗ trợ quy ước đó.

Nếu chỉ viết `grep "$pattern" "$file"`, Bash có thể quote đúng nhưng **grep vẫn diễn giải pattern như regex**. Đây là hai lớp xử lý khác nhau.

### 15.2. `find`: ai là người mở rộng glob?

```bash
find . -name '*.log' -print
```

Nháy đơn bảo vệ `*.log` khỏi bị Bash mở rộng theo file hiện diện ở thư mục hiện tại. `find` mới là chương trình nhận và xử lý pattern theo quy tắc của nó.

Nếu viết `find . -name *.log` không quote, Bash có thể mở rộng `*.log` trước khi `find` nhìn thấy, làm số lượng đối số thay đổi hoặc sinh kết quả không mong đợi.

### 15.3. `jq`: tham số dữ liệu thay vì ghép vào mã filter

Với `jq` được cài:

```bash
message='A "quoted" value'

jq -n --arg message "$message" '{message: $message}'
```

Ở **lớp Bash**, bộ lọc `'{message: $message}'` được giữ nguyên vì nằm trong nháy đơn. `--arg message "$message"` chuyển giá trị đã mở rộng của biến Bash thành một đối số dữ liệu.

Ở **lớp jq**, `$message` là **biến của jq** do `--arg` cung cấp, không phải biến của Bash. Dấu nháy kép bên trong giá trị được jq escape theo cú pháp JSON hợp lệ.

Bài học: **truyền giá trị qua giao diện tham số của chương trình đích** nếu có. Không tự nối dữ liệu tùy ý vào biểu thức filter rồi cho parser của chương trình đọc như code.

## 16. Shell injection: khi dữ liệu được phân tích thành mã

Một lỗ hổng shell injection thường xảy ra khi **dữ liệu không tin cậy** được đặt vào **một chuỗi mã** sắp được shell đánh giá. Dù Bash ngoài đã dùng dấu nháy, shell con có thể đọc lại ký tự đặc biệt trong dữ liệu như cú pháp mới.

Ví dụ cần tránh:

```bash
# Không nên: dữ liệu xuất hiện bên trong chuỗi mã được phân tích lại.
# user_input='...'
# bash -c "some-tool --name '$user_input'"
```

Dấu nháy đơn trong `O'Brien` đủ để khiến cách ghép trên có thể sai cú pháp. Một đầu vào cố tình chứa ký tự điều khiển shell còn có thể tạo hành vi ngoài ý định.

Đổi sang **mã cố định + đối số**:

```bash
user_input="O'Brien"
bash -c 'some-tool --name "$1"' _ "$user_input"
```

`some-tool` là tên công cụ minh họa; không cần chạy ví dụ nếu nó không tồn tại. Nếu không cần Bash con, cách còn đơn giản hơn:

```bash
some-tool --name "$user_input"
```

Truyền tham số không có nghĩa là dữ liệu hoàn toàn không cần xác thực: chương trình `some-tool` vẫn có thể dùng ngôn ngữ riêng hoặc có những option nguy hiểm. Kiểm tra đầu vào theo **hợp đồng của chính chương trình đích**.

### 16.1. Các cách xử lý nên tránh

- `eval` của Bash hoặc `Invoke-Expression` của PowerShell **không phải** công cụ bắt buộc để truyền đối số chứa khoảng trắng; chúng biến chuỗi thành mã.
- Thay mọi dấu cách bằng `\ ` không xử lý đầy đủ dấu nháy, dấu xuống dòng, `$`, glob và các parser khác.
- Đặt mọi thứ trong một cặp nháy kép `"program --option value"` thường làm shell xem toàn chuỗi là **một từ**, không tự chia thành executable và nhiều đối số.
- Một hàm “escape shell” áp dụng cho Bash **không tự đúng** với PowerShell, CMD, JSON, SQL, regex hoặc SSH remote shell.
- Mã hóa dữ liệu bằng Base64 có thể hữu ích cho vận chuyển, nhưng **không ngăn injection** nếu sau giải mã dữ liệu lại bị ghép vào mã để chạy.

## 17. Debug theo từng lớp bằng kết quả thực tế

Khi câu lệnh nhiều lớp không hoạt động, hãy kiểm tra theo trình tự:

1. **Liệt kê các parser:** JSON/YAML, shell gọi, shell con, shell từ xa và parser ứng dụng.
2. **Phân biệt mã và dữ liệu:** biến nào chứa nội dung có thể có dấu nháy hoặc ký tự điều khiển?
3. **Quan sát kết quả sau từng parser:** chuỗi mã nào được truyền đi, chương trình đích nhận bao nhiêu đối số?
4. **Dùng phép thử in đối số** thay cho lệnh làm thay đổi dữ liệu.
5. **Thử dữ liệu biên:** chuỗi rỗng, khoảng trắng, dấu `'` và `"`, dấu `$`, `*`, xuống dòng và `\`.
6. **Kiểm tra stderr và mã thoát** khi lệnh lỗi; không chỉ xem stdout.
7. **Giảm số lớp** nếu có thể bằng cách dùng script tĩnh hoặc API truyền đối số trực tiếp.

Trong Bash:

```bash
bash -c '
  printf "argc=%d\n" "$#"
  printf "arg=<%s>\n" "$@"
' _ 'A B' '' 'x*y'
```

Kết quả dự kiến:

```text
argc=3
arg=<A B>
arg=<>
arg=<x*y>
```

Đặc biệt, **đối số rỗng vẫn là một đối số**. Nếu chương trình nhận hai đối số thay vì ba, có thể một cấp quoting đã làm mất ranh giới hoặc bỏ qua chuỗi rỗng.

### 17.1. PowerShell: dùng scriptblock để quan sát các giá trị

Ví dụ không chạy công cụ bên ngoài:

```powershell
$values = @('A B', '', 'x*y', 'literal $HOME')

foreach ($value in $values) {
    Write-Output ("arg=<{0}> length={1}" -f $value, $value.Length)
}
```

Lệnh chỉ kiểm tra giá trị **trong PowerShell**. Nó chưa khẳng định một ứng dụng native Windows sẽ nhận các ký tự giống hệt sau cơ chế truyền argv, đặc biệt với PowerShell 5.1. Đối với lỗi đó, cần kiểm tra bằng một executable chuyên in đối số trong phiên mục tiêu.

### 17.2. Tránh lộ secret khi debug

Chế độ `set -x` trong Bash và các chế độ log chi tiết của runner có thể in **biến sau khi đã mở rộng**, gồm token hoặc mật khẩu. Không bật trên job có secret nếu không hiểu rõ rủi ro. Nên dùng giá trị thử nghiệm và chỉ ghi số lượng/loại đối số khi cần.

## 18. Bảng đối chiếu nhiều lớp parser

| Ranh giới | Parser nào xuất hiện? | Cách ưu tiên |
| --- | --- | --- |
| Bash → executable | Bash, thường không thêm shell | `program "$value"`, mảng `"${args[@]}"` |
| Bash → `bash -c` | Bash ngoài rồi Bash con | Mã tĩnh, dữ liệu qua `$1` và `"$@"` |
| Bash → SSH command | Bash địa phương rồi shell từ xa | Script tĩnh qua stdin hoặc giao thức dữ liệu rõ ràng |
| Bash → Docker exec native | Bash host, executable trong container | Truyền executable và từng argv |
| Bash → Docker exec `sh -c` | Bash host và `sh` trong container | Mã tĩnh + tham số vị trí |
| JSON → ứng dụng → shell | JSON và những parser ứng dụng chọn | Program + args tách biệt nếu có thể |
| YAML CI → shell | YAML rồi shell runner | Block scalar và shell được cấu hình rõ |
| PowerShell → native | PowerShell tạo đối số tiến trình | `& $exe @args`, thử phiên bản thực tế |
| PowerShell → `pwsh -Command` | PowerShell caller và PowerShell con | Mã tĩnh, ưu tiên `-File` với script có tham số |
| PowerShell → `cmd /c` | PowerShell và CMD | Hạn chế chuỗi `/c`, dùng lệnh/script cố định |
| Bash → `grep` / `find` / `jq` | Bash rồi parser riêng của chương trình | `-F`, quote pattern, `--arg` thay vì nối mã |

**Lưu ý:** bảng nêu **các parser có thể tham gia**, không khẳng định mọi công cụ tương ứng luôn nhận đầu vào giống nhau giữa hệ điều hành hoặc phiên bản.

## 19. Bài thực hành và đáp án

### Bài A — Biến được mở rộng ở lớp nào?

```bash
local_home='/tmp/local-home'
bash -c 'printf "inner=<%s>\n" "$1"' _ "$local_home"
```

**Đáp án:** Bash ngoài mở rộng `$local_home` thành đối số dữ liệu; Bash con mở rộng `$1`. Đầu ra là `inner=</tmp/local-home>`. Không cần `export` vì dữ liệu không đi qua biến môi trường.

### Bài B — Giữ giá trị có dấu nháy đơn

```bash
name="O'Brien"
bash -c 'printf "name=<%s>\n" "$1"' _ "$name"
```

**Đáp án:** `name=<O'Brien>`. Bash con nhận dữ liệu thông qua `$1`; dấu `'` bên trong tên không bị diễn giải lần thứ hai như cú pháp.

### Bài C — Phân biệt Docker exec trực tiếp và qua shell

```bash
docker exec demo-container /usr/bin/printf '%s\n' 'A B'
docker exec demo-container /bin/sh -c 'printf "%s\n" "$1"' _ 'A B'
```

**Đáp án:** lệnh thứ hai có `/bin/sh -c` và một lớp parser mới trong container; lệnh thứ nhất cố gọi executable trực tiếp. Cả hai chỉ hoạt động nếu container, đường dẫn và chương trình tương ứng tồn tại.

### Bài D — Dấu `$` trong PowerShell

```powershell
$name = 'An Bình'
Write-Output '$name'
Write-Output "$name"
```

**Đáp án:** dòng thứ nhất in `$name` literal, dòng thứ hai in `An Bình`. Đây là quy tắc của **PowerShell**, không phải chứng minh mọi quy tắc escape của PowerShell giống Bash.

### Bài E — JSON có tự chạy lệnh không?

```json
{
  "command": "bash -c 'printf \"<%s>\\n\" \"$1\"' _ \"A B\""
}
```

**Đáp án:** không. JSON chỉ chứa dữ liệu. Nếu ứng dụng lấy `command` và yêu cầu Bash phân tích nó, lúc đó mới có Bash ngoài rồi Bash con. Nếu ứng dụng dùng API argv hoặc bỏ qua field, quá trình sẽ khác.

### Bài F — Regex hay chuỗi literal?

```bash
pattern='a.*b'
grep -F -- "$pattern" ./sample.txt
```

**Đáp án:** Bash giữ đúng một đối số chứa `a.*b`, còn `-F` bảo `grep` coi ký tự `.` và `*` như **văn bản literal**, không phải regex.

### Bài G — Chọn parser để mở rộng `HOME` trong SSH

```bash
ssh dev@example.org 'printf "%s\n" "$HOME"'
```

**Đáp án:** Bash địa phương giữ nguyên `$HOME` trong chuỗi lệnh; shell từ xa mở rộng nó. Không chạy ví dụ khi không có một máy xa được phép truy cập.

## 20. Câu hỏi tự kiểm tra

1. **Vì sao nháy ở shell ngoài không bảo đảm an toàn cho shell trong?** Nháy thường được shell ngoài dùng và loại bỏ trước khi shell trong nhận chuỗi mã.
2. **`_` trong `bash -c 'script' _ data` làm gì?** Giữ vị trí `$0` để `data` trở thành `$1`.
3. **`"$@"` có tác dụng gì trong Bash?** Bảo toàn ranh giới từng đối số, kể cả chuỗi rỗng.
4. **Khi dùng `ssh host 'echo "$HOME"'`, `HOME` được mở rộng ở đâu?** Thường ở shell từ xa.
5. **`docker exec` có luôn chạy qua `sh -c` không?** Không, chỉ khi chỉ định shell hoặc chương trình tự gọi shell.
6. **`\"` của JSON có giống `\"` trong Bash không?** Không; các parser xử lý ở những giai đoạn khác nhau.
7. **YAML block scalar có loại bỏ parser của shell không?** Không, nó chỉ giúp biểu diễn văn bản trong YAML.
8. **PowerShell dùng nháy nào để không mở rộng biến?** Nháy đơn trong chuỗi thông thường.
9. **`& $exe @args` giúp ích gì?** Chỉ định executable và truyền các giá trị đối số riêng biệt trong PowerShell.
10. **Vì sao `cmd /c` thêm bẫy quoting?** CMD có quy tắc percent expansion, caret, delayed expansion và ký tự điều khiển riêng.
11. **Tại sao `grep -F -- "$pattern"` có hai bước bảo vệ?** Bash giữ ranh giới đối số; `grep -F` tránh regex interpretation.
12. **Base64 có tự ngăn shell injection không?** Không, nếu sau giải mã dữ liệu lại bị đưa vào mã.
13. **Khi nào nên dùng `-File` thay vì `-Command`?** Khi mã đã biết trước và chỉ cần nhận tham số động.
14. **Cách xác minh quoting đúng là gì?** Xem đối số thực nhận, thử dữ liệu biên, kiểm tra stderr và mã thoát.
15. **Có nên bật `set -x` trên CI chứa secret không?** Không nên, vì có thể ghi giá trị nhạy cảm ra log.

## 21. Checklist trước khi tự động hóa

- [ ] Đã liệt kê các parser theo đúng thứ tự xử lý, gồm cả JSON/YAML và parser ứng dụng?
- [ ] Đã phân biệt rõ **mã tĩnh** và **dữ liệu người dùng**?
- [ ] Có thể bỏ một lớp `bash -c`, `pwsh -Command` hoặc `cmd /c` không?
- [ ] Nếu bắt buộc dùng `bash -c`, dữ liệu đã đi qua `$1`/`"$@"` thay vì nối vào mã?
- [ ] Với SSH, đã xác định biến được mở rộng ở máy địa phương hay từ xa?
- [ ] Đã kiểm tra shell thật sự của runner CI trước khi dùng cú pháp Bash/PowerShell?
- [ ] Đã thử dữ liệu có khoảng trắng, chuỗi rỗng, nháy đơn/kép, dấu `$`, `*` và `\`?
- [ ] Đã tránh dùng `eval`/`Invoke-Expression` như lối tắt để nối lệnh?
- [ ] Đã kiểm tra mảng đối số, lỗi và mã thoát ở môi trường mục tiêu?
- [ ] Đã đảm bảo log debug không làm lộ token hoặc biến nhạy cảm?

**Ghi nhớ:** khi đi qua nhiều trình phân tích, **mỗi parser tiêu thụ cú pháp quoting của chính nó**, vì thế một dấu nháy bảo vệ ở lớp ngoài không mặc nhiên còn hiệu lực ở lớp trong. Dùng **mã cố định và dữ liệu truyền qua đối số hoặc stdin**, quan sát argv thực tế, tránh ghép dữ liệu vào code và giảm số lần parser đọc lại chuỗi sẽ giúp script Bash, PowerShell, SSH và CI hoạt động an toàn, dễ dự đoán hơn.
