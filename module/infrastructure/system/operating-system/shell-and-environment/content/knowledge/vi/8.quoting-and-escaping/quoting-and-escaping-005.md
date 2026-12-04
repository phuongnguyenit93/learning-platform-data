# Dấu backtick của PowerShell và dấu mũ của CMD

Trong **PowerShell**, dấu backtick (dấu huyền ngược, ký tự `` ` ``) đóng vai trò **ký tự escape** và có thể dùng để nối dòng lệnh. Trong **Windows Command Prompt** (`cmd.exe`), dấu mũ (`^`) thường được dùng để escape các toán tử và nối dòng. Hai dấu này **không thay thế được cho nhau**, dù cả PowerShell và CMD đều chạy được trên Windows.

Bài thuộc chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là hiểu cách shell phân tích cú pháp, trích dẫn chuỗi, escape ký tự, xử lý biến môi trường và pipeline; từ đó viết script Bash, PowerShell và CMD an toàn, dễ kiểm tra.

## 1. Vì sao cần quoting và escaping?

Khi người dùng gõ một câu lệnh, shell phân tích văn bản thành **tên lệnh, đối số và toán tử điều khiển** trước khi khởi chạy chương trình. Một dấu `&`, `|`, `<` hoặc `>` có thể là dữ liệu cần in, cũng có thể là cú pháp ghép lệnh, pipeline hoặc chuyển hướng đầu vào/đầu ra.

Ba khái niệm cần phân biệt:

- **Quoting:** đặt nội dung trong dấu nháy thích hợp để quy định vùng chuỗi literal hoặc vùng cho phép nội suy biến.
- **Escaping:** báo cho shell biết một ký tự cụ thể cần được giữ nguyên hoặc diễn giải thành ký tự đặc biệt (ví dụ newline).
- **Line continuation:** nối nhiều dòng văn bản nguồn thành **một câu lệnh logic**. Nó không đồng nghĩa với việc chèn newline vào giá trị chuỗi.

| Shell | Ký tự escape phổ biến | In văn bản `A & B` |
| --- | --- | --- |
| **PowerShell** | Backtick `` ` `` | `Write-Output 'A & B'` |
| **CMD** (`cmd.exe`) | Dấu mũ `^` | `echo A ^& B` |
| **Bash/POSIX sh** | Backslash `\` ngoài nháy đơn, với những quy tắc riêng trong nháy kép. | `printf '%s\n' 'A & B'` |

Ví dụ, trong CMD, `echo A & B` có thể bị hiểu thành hai lệnh; trong PowerShell, `Write-Output 'A & B'` truyền nguyên chuỗi `A & B` cho cmdlet. **Ký tự escape phụ thuộc shell thực sự phân tích câu lệnh**, không đơn thuần phụ thuộc hệ điều hành.

## 2. Backtick trong PowerShell: escape character

Dấu backtick có mã Unicode **U+0060**, thường nằm cùng phím với dấu ngã `~`. Nó khác dấu nháy đơn `'` và dấu nháy kép `"`.

Trong PowerShell, backtick có ba vai trò chính:

1. **Trong chuỗi nháy kép:** mở đầu escape sequence hoặc cho phép hiển thị ký tự lẽ ra có tác dụng cú pháp.
2. **Ngoài chuỗi:** escape một ký tự theo ngữ cảnh phân tích của PowerShell.
3. **Cuối dòng vật lý:** tiếp tục cùng câu lệnh ở dòng sau.

Ngược lại, **trong chuỗi nháy đơn**, dấu backtick thường chỉ là dữ liệu literal. Đây là khác biệt quan trọng khi chuyển một ví dụ từ dấu nháy kép sang dấu nháy đơn.

### 2.1. Escape sequence trong chuỗi nháy kép

Chạy các lệnh sau trong **PowerShell**:

```powershell
Write-Output "Dong 1`nDong 2"
Write-Output "Cot A`tCot B"
Write-Output "Dau nhay kep: `"hello`""
Write-Output "Ten bien literal: `$HOME"
Write-Output "Mot dau backtick: ``"
```

| Cú pháp trong chuỗi nháy kép | Kết quả |
| --- | --- |
| `` `n `` | Newline (line feed), đưa phần tiếp theo xuống dòng mới. |
| `` `r `` | Carriage return, chuyển về đầu dòng; không đồng nghĩa newline trong mọi ngữ cảnh. |
| `` `t `` | Tab ngang. |
| `` `" `` | Dấu nháy kép literal, không kết thúc chuỗi. |
| `` `$ `` | Dấu đô la literal, không nội suy biến ngay sau nó. |
| `` `` `` | Một dấu backtick literal khi dùng hai backtick liên tiếp. |
| `` `0 `` | Ký tự null; một số chương trình/API có thể xử lý đặc biệt. |

PowerShell **không** sử dụng `\n` như cách escape newline tổng quát trong chuỗi nháy kép. Đối chiếu:

```powershell
Write-Output "A`nB"  # In trên hai dòng
Write-Output "A\nB"  # Giữ backslash và chữ n
```

Điều này cũng giải thích vì sao không nên sao chép nguyên quy tắc escape trong chuỗi C, JavaScript hoặc Bash sang PowerShell.

### 2.2. Nháy đơn, nháy kép và nội suy biến

```powershell
$name = 'PowerShell'

Write-Output "Hoc $name"
Write-Output 'Hoc $name'
Write-Output "Ten bien literal: `$name"
Write-Output 'Ky tu `n khong tao newline'
Write-Output 'It''s a literal string'
```

- Dòng `"Hoc $name"` nội suy biến và in tên `PowerShell`.
- Dòng `'Hoc $name'` giữ nguyên các ký tự `$name`.
- Dòng `"Ten bien literal: `$name"` dùng backtick để ngăn nội suy dấu đô la.
- Trong chuỗi nháy đơn, `` `n `` **không** tạo newline.
- Viết **hai dấu nháy đơn liên tiếp** bên trong chuỗi nháy đơn để biểu diễn một dấu nháy đơn.

Do đó, khi cần một chuỗi literal dài, **nháy đơn thường rõ ràng hơn** việc thêm backtick trước nhiều ký tự trong chuỗi nháy kép.

### 2.3. Chứa dấu nháy kép trong văn bản

Muốn in văn bản `File "notes.txt" da san sang`:

```powershell
Write-Output "File `"notes.txt`" da san sang"
Write-Output 'File "notes.txt" da san sang'
```

Cả hai tạo cùng nội dung văn bản. Dòng đầu escape các dấu nháy kép trong chuỗi nháy kép, dòng sau dùng nháy đơn để chúng là dữ liệu thông thường.

Nếu muốn sử dụng đường dẫn có khoảng trắng hoặc biến môi trường, ưu tiên truyền giá trị qua biến rõ ràng:

```powershell
$path = Join-Path $HOME 'My Projects'
Write-Output $path
```

Đoạn trên chỉ ghép và in đường dẫn; thư mục `My Projects` không bắt buộc tồn tại.

### 2.4. Backtick ngoài chuỗi có thay quoting được không?

Ở một số vị trí, PowerShell cho phép escape dấu cách hoặc ký tự điều khiển nằm **ngoài** chuỗi. Tuy nhiên, cách này rất dễ lỗi khi copy/paste và không bảo vệ toàn bộ một đường dẫn có nhiều ký tự đặc biệt.

Khi gọi executable có đường dẫn chứa khoảng trắng, cách dễ kiểm tra hơn là quote nguyên đường dẫn và dùng **call operator** `&`:

```powershell
& 'C:\Program Files\Example App\tool.exe' --version
```

Đây chỉ là đường dẫn minh họa: đừng chạy nếu không có tệp thật, tin cậy tại đó. Dấu nháy tạo ra **chuỗi đường dẫn**; toán tử `&` yêu cầu PowerShell **gọi** chuỗi đó như lệnh. Không dùng backtick để thay vai trò của `&`.

## 3. Backtick để nối dòng trong PowerShell

Backtick khi đứng **ngay cuối một dòng vật lý**, trước newline, có thể nối câu lệnh sang dòng sau:

```powershell
Get-ChildItem -Path $HOME `
    -File `
    -ErrorAction SilentlyContinue
```

Đây là **một lời gọi** `Get-ChildItem`, không phải ba lệnh. Nó liệt kê file trong home, không tạo hoặc xóa dữ liệu.

### 3.1. Bẫy khoảng trắng cuối dòng

Backtick dùng để nối dòng phải là **ký tự cuối cùng trên dòng**. Nếu có dấu cách hoặc tab theo sau, nó có thể escape khoảng trắng thay vì newline; dòng sau bị hiểu thành một lệnh mới hoặc dẫn đến lỗi cú pháp.

```text
DUNG:
Get-ChildItem -Path $HOME `
    -File

SAI (co khoang trang sau backtick, kho nhin):
Get-ChildItem -Path $HOME `␠␠␠
    -File
```

Trong dòng `SAI`, mỗi ký hiệu `␠` **đại diện cho một dấu cách vô hình**, không phải ký tự để nhập. Dòng này chỉ minh họa lỗi; không sao chép vào script. Tương tự, comment ở sau backtick cũng thường phá hỏng mục đích nối dòng.

### 3.2. Nhiều khi không cần backtick

PowerShell cho phép xuống dòng tự nhiên tại những vị trí **cú pháp chưa hoàn tất**, ví dụ sau dấu pipeline `|` hoặc bên trong hashtable:

```powershell
Get-ChildItem -Path $HOME -File |
    Select-Object -First 5 Name, Length
```

Với nhiều tham số, có thể dùng **splatting**:

```powershell
$options = @{
    Path = $HOME
    File = $true
    ErrorAction = 'SilentlyContinue'
}
Get-ChildItem @options
```

Khi đó các tham số được đọc từ hashtable `$options`. Cách này giảm nguy cơ bị khoảng trắng ẩn ở cuối dòng và dễ sửa hơn khi thêm/bớt tham số.

**Phân biệt:** backtick nối dòng của PowerShell khác `\` nối dòng Bash và `^` nối dòng CMD. Backtick **bên trong** chuỗi như `` `n `` tạo newline trong **giá trị chuỗi**, không nối hai dòng mã nguồn.

## 4. Dấu mũ của Windows CMD

Trong **Command Prompt** (`cmd.exe`), dấu mũ `^` dùng để escape nhiều ký tự có ý nghĩa cú pháp, đặc biệt khi ký tự đó nằm **ngoài dấu nháy kép**.

| Toán tử/ký tự | Khi không escape | Ví dụ dùng caret trong CMD |
| --- | --- | --- |
| `&` | Có thể phân tách hai lệnh. | `echo A ^& B` |
| `|` | Tạo pipeline. | `echo A ^| B` |
| `>` | Chuyển hướng stdout vào tệp. | `echo A ^> B` |
| `<` | Chuyển hướng stdin từ tệp. | `echo A ^< B` |
| `(` và `)` | Có thể là cú pháp nhóm lệnh. | `echo ^(OK^)` |
| `^` | Chính là ký tự escape. | `echo ^^` |

Thử **trong CMD**, không phải PowerShell:

```bat
echo Red ^& Blue
echo Name ^| Value
echo 2 ^> 1
echo A ^< B
echo ^(ready^)
echo ^^
```

Các câu lệnh chỉ **in dữ liệu**. Nếu bỏ `^` trong `echo A > B`, phần `> B` có thể tạo hoặc ghi file tên `B`; nếu bỏ caret trước dấu `|`, câu lệnh có thể bị chia thành pipeline. Escaping vì thế có thể thay đổi **hành vi**, không chỉ định dạng đầu ra.

### 4.1. Nháy đơn trong CMD không giống PowerShell

Trong CMD, `'` thường chỉ là ký tự bình thường, **không** phải ký hiệu quote có tác dụng bảo vệ như nháy đơn của PowerShell.

```bat
echo 'A & B'
```

Đây không phải cách đáng tin cậy để bảo vệ dấu `&` khỏi việc được CMD hiểu là toán tử. Dùng caret hoặc nháy kép theo ngữ cảnh:

```bat
echo A ^& B
echo "A & B"
set "LESSON_TEXT=Hello & Goodbye"
echo "%LESSON_TEXT%"
```

Mẫu `set "NAME=value"` rất thông dụng trong batch, giúp tránh nhận nhầm khoảng trắng cuối dòng vào giá trị. Tuy nhiên **nháy kép của CMD không có toàn bộ quy tắc giống PowerShell**; nếu dữ liệu chứa dấu nháy kép hoặc được xử lý qua nhiều shell, việc quote có thể phức tạp hơn.

### 4.2. Caret không escape mọi thứ

Dấu `^` không phải biện pháp escape chung cho tất cả dữ liệu:

- `%NAME%` được CMD dùng để **mở rộng biến môi trường**; thêm caret trước `%` không phải công thức tổng quát để chặn biến được mở rộng.
- `!NAME!` dùng cho **delayed expansion** nếu đã bật; dấu `!` có quy tắc đặc biệt cần xử lý riêng.
- `FOR`, `CALL`, `cmd /c` và nhóm ngoặc có thể tạo thêm giai đoạn phân tích, khiến một dấu caret bị tiêu thụ ở tầng khác với dự tính.

Bởi vậy không nên xây dựng một chuỗi CMD từ đầu vào không tin cậy chỉ bằng cách tự động chèn `^` trước vài ký tự.

## 5. Caret để nối dòng CMD

Khi caret là **ký tự cuối cùng của một dòng vật lý**, CMD có thể nối dòng tiếp theo vào cùng câu lệnh. Trong file batch `lesson-caret.cmd`:

```bat
@echo off
echo Day la mot cau lenh ^
duoc viet tren hai dong
```

Với cú pháp hợp lệ, hai dòng `echo` được xử lý thành một lệnh logic. Khác PowerShell, dấu nối dòng ở đây là **caret**, không phải backtick.

Một lỗi khó phát hiện:

```text
DUNG:
echo Dong thu nhat ^
dong thu hai

SAI (co khoang trang sau dau ^):
echo Dong thu nhat ^␠␠␠
dong thu hai
```

Trong dòng `SAI`, mỗi ký hiệu `␠` **đại diện cho một dấu cách vô hình**, không phải ký tự để nhập. Nếu có dấu cách sau caret, nó có thể escape **dấu cách** thay vì newline. Tương tự backtick của PowerShell, ký tự nối dòng của CMD cần đứng sát cuối dòng. Khi batch phức tạp vì ngoặc, `IF`, `FOR`, có thể chia thành nhiều lệnh đơn giản thay vì lạm dụng nối dòng.

## 6. `%VAR%`, `!VAR!` và lý do caret không đủ

Dấu phần trăm và dấu chấm than thuộc **cơ chế mở rộng biến**, khác cơ chế escape của caret.

| Cú pháp CMD | Ý nghĩa |
| --- | --- |
| `%NAME%` | Mở rộng biến theo cơ chế thông thường của CMD. |
| `!NAME!` | Mở rộng biến vào thời điểm thực thi với delayed expansion đã bật. |
| `%%` trong nhiều vị trí của file batch | Biểu diễn `%` literal; cũng tham gia cú pháp biến `FOR` trong batch. |
| `^` | Escape ký tự ở giai đoạn phân tích tương ứng. |

### 6.1. Vì sao `%VAR%` bên trong khối ngoặc có thể cho giá trị cũ?

Tạo file `lesson-expand.cmd`:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_VALUE=before"
(
    set "LESSON_VALUE=after"
    echo Trong block: %LESSON_VALUE%
)
echo Ngoai block: %LESSON_VALUE%
endlocal
```

Khi CMD đọc **cả khối ngoặc** trước khi thực thi các dòng trong khối, `%LESSON_VALUE%` ở dòng `echo` có thể đã được mở rộng thành `before`. Sau khi ra khỏi khối, giá trị mới `after` được đọc trong một lệnh khác.

Đây là **đặc điểm thời điểm mở rộng biến**, không phải thiếu caret trước dấu `%`.

### 6.2. Delayed expansion và ký tự chấm than

Ví dụ riêng trong file batch:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LESSON_VALUE=before"
(
    set "LESSON_VALUE=after"
    echo Trong block: !LESSON_VALUE!
)
endlocal
```

Với delayed expansion, giá trị trong khối được đọc khi thực thi và dòng này in `after`.

**Cảnh báo:** delayed expansion có thể làm mất hoặc làm thay đổi dấu `!` trong dữ liệu. Nếu cần xử lý tên tệp hoặc chuỗi do người dùng cung cấp có dấu chấm than, không bật delayed expansion vô điều kiện.

### 6.3. In dấu phần trăm literal

Trong một số ngữ cảnh **file batch**, `%%` biểu diễn một dấu `%`:

```bat
@echo off
echo 100%%
echo Viet ten bien literal: %%LESSON_VALUE%%
```

Không sao chép nguyên quy tắc này vào dấu nhắc CMD tương tác hoặc biến `FOR` mà không kiểm tra cú pháp tương ứng; cách viết dấu `%` trong batch và ở Command Prompt có khác nhau.

## 7. So sánh PowerShell, CMD và Bash

| Nhu cầu | PowerShell | CMD | Bash |
| --- | --- | --- | --- |
| Ký tự escape phổ biến | Backtick `` ` `` | `^` | `\` |
| In `A & B` | `Write-Output 'A & B'` | `echo A ^& B` | `printf '%s\n' 'A & B'` |
| Xuống dòng trong chuỗi | `` "A`nB" `` | Không có escape `^n` tổng quát; dùng lệnh in nhiều dòng hoặc công cụ khác. | `printf 'A\nB\n'` |
| Chặn nội suy `$HOME` | `'$HOME'` hoặc escape dấu `$` bằng backtick trong nháy kép. | `$` thường là ký tự dữ liệu. | `'$HOME'` |
| Dấu `%` literal | `%` thường không được dùng để mở rộng biến như CMD. | `%%` ở ngữ cảnh batch phù hợp. | `%` thường là ký tự dữ liệu. |
| Nối dòng | Backtick ở cuối dòng hoặc cú pháp chưa hoàn tất. | Caret ở cuối dòng. | Backslash cuối dòng hoặc cú pháp chưa hoàn tất. |
| Đọc biến môi trường | `$env:NAME` | `%NAME%` | `$NAME` với biến hiện diện; `export` để con nhận. |

**Điểm dễ nhầm:** trong Bash, backtick còn có vai trò **command substitution kiểu cũ**, không phải escape character như trong PowerShell. Ưu tiên dạng `$()` rõ ràng hơn khi viết Bash:

```bash
printf 'Ket qua: %s\n' "$(printf 'hello')"
```

Trong Bash, dấu mũ `^` cũng không phải escape character cho `&` như trong CMD.

## 8. Nhiều tầng phân tích: PowerShell gọi CMD, hoặc CMD gọi script khác

Một câu lệnh có thể đi qua nhiều parser:

1. PowerShell xử lý quoting và backtick của nó.
2. PowerShell chuyển đối số sang chương trình ngoài.
3. Nếu chương trình là `cmd.exe /c`, CMD lại xử lý `^`, `&`, `|`, `%NAME%` và các dấu nháy.
4. Chương trình thực sự được gọi sau đó mới nhận đối số cuối cùng.

Trong Bash, `sh -c '...'` cũng tạo một tầng shell khác. **Escape đúng ở tầng ngoài chưa bảo đảm escape vẫn còn sau khi tầng trong phân tích lại.**

### 8.1. Đừng đoán số lượng caret

Ví dụ trong một phiên CMD:

```bat
echo Alpha ^& Beta
```

Dấu `^` bảo vệ `&` trong lời gọi đơn giản này. Nhưng nếu đưa toàn bộ câu trên thành đối số cho `cmd /c`, `CALL` hoặc task runner, có thể xảy ra **hai hoặc nhiều lượt phân tích**. Một dấu caret có thể bị tiêu thụ sớm, khiến `&` trở thành toán tử ở lượt sau.

Không có một con số caret cố định đúng cho mọi cách lồng shell. Hãy thử nghiệm một trường hợp tối giản, xác định **tầng nào đọc từng ký tự** và tránh ghép dữ liệu người dùng thành câu lệnh.

### 8.2. Giữ thao tác in dữ liệu ở đúng shell

Nếu đã dùng PowerShell, có thể in nguyên văn bằng PowerShell:

```powershell
Write-Output 'Alpha & Beta'
Write-Output 'Gia tri literal: $HOME va `n'
```

Không cần gọi CMD chỉ để in chuỗi. Nếu phải gọi một file batch, ưu tiên đường dẫn cố định tới file đã được kiểm tra và cơ chế truyền tham số phù hợp; không đưa chuỗi tùy ý vào `cmd /c` để nó đánh giá lại thành cú pháp.

### 8.3. Đối số cho ứng dụng native

PowerShell phải chuyển chuỗi/đối tượng thành đối số tiến trình ngoài, và ứng dụng Windows đích có thể tự phân tích command line theo quy tắc của nó. Nếu ứng dụng yêu cầu ký tự dấu nháy literal bên trong đối số, cách truyền có thể phụ thuộc phiên bản PowerShell và runtime của ứng dụng.

Vì vậy, với đường dẫn có khoảng trắng và giá trị phức tạp, hãy kiểm tra **đối số đích thực nhận**, chứ không chỉ nhìn câu lệnh nguồn. Tránh lạm dụng nối chuỗi và `Invoke-Expression` để “sửa” quoting.

## 9. Bẫy thường gặp trong thực tế

### Bẫy 1 — Dùng caret như escape của PowerShell

Đây **không** phải cú pháp đúng để in `A & B` trong PowerShell:

```powershell
Write-Output A ^& B
```

Caret không có vai trò escape của CMD trong PowerShell. Dùng:

```powershell
Write-Output 'A & B'
```

### Bẫy 2 — Dùng `\n` thay vì backtick + `n` trong PowerShell

```powershell
Write-Output "A\nB"
Write-Output "A`nB"
```

Dòng đầu giữ backslash và chữ `n`; dòng sau tạo newline. Hai cách viết có ý nghĩa khác nhau.

### Bẫy 3 — Tin rằng escape caret được mọi dữ liệu

Một file batch dùng `%USER_INPUT%` trong chuỗi lệnh có thể bị ảnh hưởng bởi dấu nháy, biến mở rộng, `CALL`, nhóm ngoặc hoặc các ký tự điều khiển. **Không nên xem việc tự thêm caret là cơ chế chống command injection tổng quát.**

Nếu dữ liệu chưa tin cậy, hạn chế đi qua parser shell, sử dụng API chạy chương trình nhận **đối số tách biệt**, kiểm tra/giới hạn đầu vào và tránh các cơ chế đánh giá chuỗi thành mã lệnh.

### Bẫy 4 — Dùng backtick nối dòng nhưng editor thêm khoảng trắng

```powershell
Get-ChildItem -Path $HOME `
    -File
```

Đoạn trên chỉ hợp lệ khi backtick ở đúng cuối dòng. Nên dùng splatting hoặc xuống dòng ở vị trí cú pháp chưa hoàn tất khi có thể.

### Bẫy 5 — CI chạy khác shell với terminal cá nhân

Một bước CI có thể chạy qua `pwsh`, `powershell`, `cmd` hoặc `bash`. Dòng `echo A ^& B` chạy đúng theo cách CMD phân tích nhưng không có nghĩa PowerShell sẽ hiểu tương tự. Hãy xác định rõ shell dùng để thực thi script và phiên bản của nó.

## 10. Quoting không thay thế được bảo mật và kiểm tra mã thoát

Quoting và escaping chỉ giúp **điều khiển cách phân tích cú pháp**. Chúng không tự đảm bảo giá trị an toàn hay chương trình được gọi đúng.

- **Không ghép dữ liệu chưa tin cậy vào** `Invoke-Expression`, `cmd /c`, `bash -c`, `sh -c` hoặc một script tự tạo bằng cách nối chuỗi. Những cơ chế này có thể xem dữ liệu là cú pháp thực thi.
- **Quote đường dẫn có dấu cách** theo đúng shell. Trong PowerShell có thể dùng `Join-Path` và `&`; trong CMD dùng dấu nháy kép phù hợp, kiểm tra riêng ngữ cảnh batch và dấu `%`.
- **Đừng in mật khẩu hoặc token** để kiểm chứng escaping; dùng chuỗi thử nghiệm vô hại như `A & B`.
- **Xác định lệnh được thực thi:** PowerShell dùng `Get-Command name -All`; CMD có `where.exe name` để dò tệp nhưng tiện ích này không liệt kê các lệnh nội tại.
- **Giữ mã thoát:** Bash có `$?`, PowerShell với ứng dụng native có `$LASTEXITCODE` và cmd có `%ERRORLEVEL%`. Mã có thể bị thay đổi hoặc bị mở rộng sớm nếu thêm nhiều câu lệnh kiểm tra.

Việc một câu lệnh **in ra đúng chuỗi** không chứng minh nó gọi đúng executable, truyền đúng số đối số hoặc xử lý lỗi đúng. Hãy quan sát stdout/stderr và exit code của chương trình thực sự.

## 11. Quy trình tìm lỗi quoting và escaping

Nếu gặp lỗi “Unexpected token”, “The syntax of the command is incorrect”, mất dấu ngoặc/nháy, hoặc một pipeline bị phân tích thành hai lệnh:

1. **Xác định shell thực tế** và phiên bản: PowerShell 5.1, PowerShell 7, CMD hay Bash.
2. **Tìm ký tự mang ý nghĩa cú pháp:** `&`, `|`, `<`, `>`, `(`, `)`, `$`, `%`, `!` hoặc dấu nháy.
3. **Kiểm tra vùng quote:** nội dung nằm trong nháy đơn hay kép? Trong PowerShell, backtick không kích hoạt escape sequence bên trong nháy đơn; CMD không dùng nháy đơn như PowerShell.
4. **Kiểm tra ký tự nối dòng:** có dấu cách/tab sau backtick hoặc caret không?
5. **Kiểm tra số tầng parser:** có `cmd /c`, `CALL`, SSH, task runner hoặc shell con không?
6. **Kiểm tra thời điểm mở rộng biến:** `%VAR%` trong một khối CMD có thể mở rộng trước khi lệnh bên trong chạy, khác `!VAR!` nếu delayed expansion đang bật.
7. **Rút nhỏ ví dụ và thử an toàn:** thay thao tác ghi/xóa bằng `Write-Output`, `echo` hoặc `printf` với dữ liệu giả.
8. **Xác minh chương trình và mã thoát** sau khi đã xác định đối số cuối cùng.

## 12. Bài thực hành

### Bài A — PowerShell: phân biệt literal và nội suy

Chạy trong PowerShell:

```powershell
$name = 'Shell'
Write-Output "Xin chao $name"
Write-Output 'Xin chao $name'
Write-Output "Ten bien literal: `$name"
Write-Output "A`nB"
Write-Output 'A`nB'
Write-Output "Dau nhay kep: `"quoted`""
```

Hãy xác định dòng nào nội suy biến, dòng nào giữ ký tự nguyên văn, dòng nào xuống dòng và vì sao backtick trong chuỗi nháy đơn khác với nháy kép.

### Bài B — PowerShell: ba cách trình bày lệnh nhiều dòng

```powershell
Get-ChildItem -Path $HOME `
    -File `
    -ErrorAction SilentlyContinue

Get-ChildItem -Path $HOME -File |
    Select-Object -First 3 Name

$opts = @{
    Path = $HOME
    File = $true
    ErrorAction = 'SilentlyContinue'
}
Get-ChildItem @opts | Select-Object -First 3 Name
```

Hãy chỉ ra cách nào phụ thuộc **ký tự cuối dòng** và cách nào dễ bảo trì khi lệnh có nhiều tham số.

### Bài C — CMD: escape metacharacters

Chạy trong Command Prompt:

```bat
echo Red ^& Blue
echo Name ^| Value
echo Price ^> Limit
echo ^(OK^)
echo ^^
```

Giải thích vì sao `^&` không tạo hai lệnh và vì sao cách viết `'Red & Blue'` không bảo vệ `&` trong CMD như nháy đơn của PowerShell.

### Bài D — CMD: mở rộng biến trong khối ngoặc

Lưu thành file `lesson-block.cmd` và chạy bằng CMD:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_VALUE=old"
(
    set "LESSON_VALUE=new"
    echo Inside: %LESSON_VALUE%
)
echo Outside: %LESSON_VALUE%
endlocal
```

Hãy giải thích vì sao `Inside` thường in `old` và `Outside` in `new`. Trong một file batch thử nghiệm riêng, bật `EnableDelayedExpansion` và dùng `!LESSON_VALUE!` trong khối để so sánh.

### Bài E — Chẩn đoán script đa shell

Một pipeline CI chạy thành công đoạn `echo A ^& B` trong CMD nhưng thất bại khi cấu hình đổi sang PowerShell. Hãy xác định:

1. Shell nào phân tích dấu `^` và shell nào phân tích backtick?
2. Cách in literal `A & B` phù hợp trong PowerShell là gì?
3. Nếu cần chạy executable có đường dẫn chứa dấu cách từ PowerShell, toán tử nào giúp gọi chuỗi đường dẫn?
4. Nếu câu lệnh đi qua `cmd /c` từ PowerShell, vì sao phải xác định thêm một tầng phân tích cú pháp?
5. Làm thế nào để kiểm tra mã thoát của chương trình thực sự mà không lộ biến môi trường nhạy cảm?

**Kết quả cần đạt:** người học hiểu và vận dụng được **backtick của PowerShell** và **dấu mũ của CMD** trong đúng ngữ cảnh, phân biệt escape với quoting và nối dòng, nhận diện lỗi do nhiều tầng shell hoặc thời điểm mở rộng biến, và viết các script tự động hóa an toàn, dễ kiểm tra.
