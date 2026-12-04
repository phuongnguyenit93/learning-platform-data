# Tham chiếu biến theo cú pháp phần trăm trong CMD và batch

## 1. Vì sao cùng `%COUNT%` lại in hai giá trị khác nhau?

Xét đoạn mã **dành cho file `.cmd` hoặc `.bat`**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "COUNT=1"

echo Truoc khoi: %COUNT%
(
    set "COUNT=2"
    echo Trong khoi: %COUNT%
)
echo Sau khoi: %COUNT%

endlocal
```

Trong CMD thông thường, kết quả là:

```text
Truoc khoi: 1
Trong khoi: 1
Sau khoi: 2
```

Lệnh `set` trong ngoặc **đã thay đổi** biến. Nhưng `%COUNT%` trong cùng khối ngoặc có thể được mở rộng khi `cmd.exe` **đọc/phân tích cả khối**, trước khi những lệnh bên trong chạy. Vì vậy lệnh `echo` bên trong vẫn thấy giá trị cũ.

Đây là cơ chế cốt lõi của bài **“Tham chiếu biến theo cú pháp phần trăm”**, thuộc chương **CMD và batch** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module giúp làm chủ shell, quoting, đường dẫn, environment, luồng vào/ra, pipeline, mã thoát và đối chiếu Bash với PowerShell để viết script Windows an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

1. Dùng `%NAME%` để tham chiếu biến môi trường trong CMD.
2. Phân biệt `%NAME%` với tham số batch `%0`–`%9` và `%*`.
3. Dùng đúng `%A` ở CMD prompt và `%%A` trong file batch `FOR`.
4. Giải thích mở rộng biến **lúc phân tích khối** so với `!NAME!` khi bật *delayed expansion*.
5. Áp dụng thay thế chuỗi, cắt chuỗi và biến động đặc biệt theo đúng cú pháp CMD.
6. Nhận diện rủi ro khi giá trị có dấu `%`, `!`, `&`, khoảng trắng, quote và input không tin cậy.
7. Giữ đúng phạm vi environment, mã lỗi và cách truyền giá trị giữa CMD, PowerShell và chương trình native.

## 2. Sơ đồ tư duy: ba họ ký hiệu phần trăm

```mermaid
flowchart TD
    A["Cú pháp có dấu % trong cmd.exe"] --> B["%NAME%: biến môi trường"]
    A --> C["%0..%9, %*: tham số batch"]
    A --> D["%A / %%A: biến vòng FOR"]
    B --> E["Có thể cắt hoặc thay chuỗi: %NAME:~0,3%"]
    C --> F["Có modifier cho tham số: %~dp0, %~nx1"]
    D --> G["Có modifier cho FOR: %%~fA, %%~nxA"]
    A --> H["Phân tích theo command/block"]
    H --> I["Muốn giá trị cập nhật trong block: delayed !NAME!"]
```

Các nhóm này **có quan hệ cú pháp nhưng không đồng nhất**. `%PATH%` là environment variable; `%1` là tham số batch thứ nhất; `%%F` đại diện biến lặp trong một file batch. Nếu tự áp dụng quy tắc của nhóm này vào nhóm khác, CMD có thể bỏ qua phần bạn muốn hoặc phát lỗi khó đọc.

## 3. CMD là trình thông dịch, không phải PowerShell

`cmd.exe` là command interpreter của Windows, thực thi lệnh nội bộ như `set`, `if`, `for`, `echo` và điều phối executable bên ngoài. Nó dùng các quy tắc parse của CMD và batch; không dùng trực tiếp cú pháp Bash hay PowerShell.

| Mục tiêu | CMD/batch | PowerShell | Bash |
|---|---|---|---|
| Đọc environment `PATH` | `%PATH%` | `$env:PATH` | `$PATH` |
| Gán biến environment của process hiện tại | `set "X=value"` | `$env:X = 'value'` | `export X=value` |
| Dùng biến trong chuỗi | `echo %X%` | `Write-Output "$env:X"` | `printf '%s\n' "$X"` |
| Biến lặp | `%A` ở prompt, `%%A` trong batch | `foreach ($x in ...)` | `for x in ...` |
| Biến trạng thái lệnh | `%ERRORLEVEL%` trong điều kiện tương ứng | `$LASTEXITCODE` cho native | `$?` hoặc `PIPESTATUS` |
| Escape phổ biến | Dấu mũ `^`, theo ngữ cảnh | Backtick | Backslash |

**Không chép nguyên** `echo %PATH%` vào PowerShell rồi mong nó đọc environment. PowerShell sẽ coi phần trăm là ký tự hoặc toán tử tùy ngữ cảnh, không thực hiện CMD percent-expansion.

## 4. `set "NAME=value"`: tạo giá trị trước khi tham chiếu

Trong CMD, lệnh nội bộ `set` tạo hoặc thay đổi một biến môi trường của process `cmd.exe` hiện tại.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "COLOR=blue"
echo COLOR=%COLOR%

set "COLOR=green"
echo COLOR=%COLOR%

set "COLOR="
endlocal
```

`set "COLOR=value"` là mẫu quen thuộc vì dấu nháy kép **bao phần gán**, tránh vô tình đưa khoảng trắng sau giá trị vào biến và giúp nhiều ký tự đặc biệt nằm trong phần gán được xử lý đúng hơn.

So sánh:

```bat
REM De co khoang trang cuoi gia tri neu go nhu the nay:
REM set NAME=value   

REM Mau ro rang hon:
set "NAME=value"
```

Trong CMD, `set "NAME="` **xóa biến environment khỏi process hiện tại**, không đặt một chuỗi có độ dài zero như một biến tồn tại độc lập theo mọi cách kiểm tra. Nếu cần biểu diễn giá trị rỗng trong dữ liệu, nên dùng một giao thức hoặc đối tượng dữ liệu rõ ràng thay vì chỉ dựa vào sự tồn tại của environment variable.

## 5. Tham chiếu cơ bản `%NAME%`

`%NAME%` yêu cầu CMD mở rộng thành giá trị biến environment tương ứng khi phân tích lệnh.

```bat
@echo off
setlocal DisableDelayedExpansion

set "PROJECT=report-service"
set "MODE=testing"

echo Du an: %PROJECT%
echo Che do: %MODE%
echo Hai gia tri: [%PROJECT%] [%MODE%]

endlocal
```

Cặp dấu `%` phân định tên của **environment variable**. Trong Windows, tên biến môi trường được sử dụng qua CMD nói chung **không phân biệt chữ hoa/chữ thường**, vì vậy `%PROJECT%` và `%project%` thường tham chiếu cùng một biến.

Nhưng **đừng suy rằng mọi loại biến trong CMD đều không phân biệt hoa/thường**: biến `FOR` một ký tự có quy tắc riêng và phân biệt chữ cái viết hoa/viết thường khi tham chiếu.

Một tham chiếu `%NAME%` không chạy lệnh lưu trong `NAME` như một “function”. Nó tạo văn bản trong luồng parse của CMD; việc văn bản ấy có ảnh hưởng tới cú pháp lệnh là một vấn đề khác, đặc biệt khi có `CALL`, ký tự đặc biệt hoặc nested command interpreter.

## 6. Biến chưa có và vì sao `echo %VAR%` dễ gây hiểu nhầm

Một environment variable có thể **không được định nghĩa**. Trong batch, tham chiếu phần trăm tới biến không có thường được mở rộng thành chuỗi rỗng:

```bat
@echo off
setlocal DisableDelayedExpansion

set "MY_UNSET_EXAMPLE="
echo Before:[%MY_UNSET_EXAMPLE%]:After
if not defined MY_UNSET_EXAMPLE echo Bien chua duoc dinh nghia

endlocal
```

Đoạn trên xuất `Before:[]:After` và thông báo biến không được định nghĩa. Không nên chỉ viết `echo %MY_UNSET_EXAMPLE%` để kiểm tra, vì nếu phần còn lại rỗng, lệnh `echo` có thể báo trạng thái `ECHO is on/off`, không phải “giá trị rỗng”.

Một số hành vi mở rộng biến **chưa định nghĩa tại CMD prompt tương tác** có thể khác batch; đừng xây quy trình phụ thuộc vào việc prompt giữ hay xóa nguyên `%UNKNOWN%`. Khi cần kiểm tra, dùng `if defined` theo ngữ cảnh thích hợp.

**Cảnh báo:** `if defined NAME` có tác dụng riêng của CMD command extensions; bài dùng `setlocal EnableExtensions` trong các ví dụ cần phụ thuộc tính năng này.

## 7. Môi trường process và sự kế thừa

`set` thông thường sửa environment của **CMD process hiện tại**. Một chương trình hoặc `cmd.exe` con được tạo sau đó có thể kế thừa bản sao environment, còn CMD cha hoặc những process đã chạy **không tự thay đổi**.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_SCOPE=child-can-see"
cmd /d /c set LESSON_SCOPE

endlocal
```

Lệnh `cmd /d /c` tạo một CMD con để chạy một lệnh; `/d` vô hiệu các AutoRun hooks của CMD con, giúp ví dụ dễ dự đoán hơn. Ở đây `set LESSON_SCOPE` được **CMD con** thực thi để tự đọc environment mà nó kế thừa, thay vì để CMD cha mở rộng `%LESSON_SCOPE%` trước khi gọi con. Kết quả thường có dạng `LESSON_SCOPE=child-can-see`.

Dù nhìn ở tầng nào, `set` vẫn **không đồng nghĩa** với ghi user/machine environment vào registry, thay environment của Windows service đang chạy hoặc sửa cấu hình đăng nhập của tài khoản. Đây là phân biệt quan trọng trong tự động hóa.

## 8. Phạm vi `setlocal` và `endlocal`

Batch có `setlocal` để tạo phạm vi cục bộ cho environment, có thể đồng thời kiểm soát command extensions và delayed expansion.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_LEVEL=outer"

setlocal
set "LESSON_LEVEL=inner"
echo Inside: %LESSON_LEVEL%
endlocal

echo Outside: %LESSON_LEVEL%
endlocal
```

Ví dụ dùng **hai phạm vi `setlocal` lồng nhau**: scope con có `inner`, rồi `endlocal` khôi phục `outer`, cuối cùng scope ngoài cũng được khôi phục. Như vậy nó không ghi đè vĩnh viễn `LESSON_LEVEL` của CMD đã gọi batch. Thực hành an toàn là mở `setlocal` ngay đầu batch và kiểm soát rõ phạm vi từng nhóm biến.

Trong file batch, những `setlocal` chưa `endlocal` thường được khôi phục khi batch kết thúc. Tuy nhiên, đừng trông đợi một batch file tự “export” biến cho CMD cha nếu chính nó dùng `setlocal` và không có hợp đồng truyền giá trị tường minh.

## 9. Kiểm tra biến mà không vô tình làm lộ dữ liệu nhạy cảm

`set NAME` trong CMD liệt kê các biến environment có tên bắt đầu bằng `NAME`; nó không nhất thiết là truy vấn exact-match. Cẩn trọng vì có thể in cả password/token trong environment.

```cmd
REM Vi du chi dung voi ten bien lab da biet:
set LESSON_
```

Để kiểm tra **sự tồn tại** của một biến trong batch:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_FLAG=enabled"

if defined LESSON_FLAG (
    echo LESSON_FLAG is defined
) else (
    echo LESSON_FLAG is not defined
)

endlocal
```

`if defined` phụ thuộc cơ chế command extensions; không tự đòi in giá trị. Để debug giá trị có `!`, `%`, tab, CR/LF hoặc ký tự điều khiển, nên chọn cách biểu diễn dữ liệu đã escape và giới hạn quyền truy cập log, không in nguyên toàn bộ environment.

## 10. Đâu là thời điểm `%VAR%` được mở rộng?

Trong CMD, percent-expansion nhìn chung xảy ra khi command/interpreter **phân tích đơn vị lệnh** trước khi thực thi. Với **một khối nhiều lệnh trong ngoặc** `(...)`, CMD có thể đọc và mở rộng biến cho **toàn bộ khối** trước khi chạy từng dòng bên trong.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "STATE=old"
(
    echo A: %STATE%
    set "STATE=new"
    echo B: %STATE%
)
echo C: %STATE%

endlocal
```

Kỳ vọng:

```text
A: old
B: old
C: new
```

Điểm chính:

- `set "STATE=new"` **thực sự chạy**.
- `%STATE%` ở `A` và `B` đã được thay bằng `old` khi khối được parse.
- Khi thoát khối, lệnh `echo C` thuộc đơn vị parse tiếp theo nên thấy giá trị mới.

Không kết luận “CMD không cập nhật biến trong ngoặc”: vấn đề là **lúc mở rộng tham chiếu**, không phải lúc gán.

## 11. Tại sao nhiều dấu `&` trên một dòng cũng dễ gây bất ngờ?

CMD có các ký hiệu `&`, `&&` và `||` để ghép lệnh. Percent-expansion có thể được thực hiện cho **toàn dòng lệnh ghép** trước khi các thành phần của dòng được thực thi.

```bat
@echo off
setlocal DisableDelayedExpansion

set "X=before"
set "X=after" & echo Same line: %X%
echo Next line: %X%

endlocal
```

Nếu đặt đúng các câu như trên trong file batch, dòng ghép có thể in `before` còn dòng sau in `after`. Cần phân biệt với hai lệnh ở **hai dòng vật lý khác nhau**.

Đừng sửa lỗi bằng cách thêm `CALL` một cách máy móc. `CALL` có thể dẫn đến **một vòng mở rộng biến khác**, thay đổi hành vi với các ký tự đặc biệt và làm tăng rủi ro injection. Với giá trị cần cập nhật trong khối, thường nên chọn *delayed expansion* có kiểm soát hoặc viết lại cấu trúc để mỗi bước được parse riêng.

## 12. Delayed expansion `!NAME!`: giải pháp khi giá trị đổi trong khối

CMD hỗ trợ **delayed variable expansion** khi được bật qua `setlocal EnableDelayedExpansion` (trong batch) hoặc cấu hình phù hợp của `cmd.exe`:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "STATE=old"
(
    echo Before: !STATE!
    set "STATE=new"
    echo After: !STATE!
)

endlocal
```

Kỳ vọng `Before: old`, `After: new`. Khi bật delayed expansion, `!STATE!` được xử lý gần thời điểm **thực thi từng command** hơn so với `%STATE%` mở rộng sớm trong cả khối.

Bảng so sánh:

| Cú pháp | Điều kiện | Đặc tính cần nhớ |
|---|---|---|
| `%VAR%` | Quy tắc CMD thông thường | Thường được mở rộng khi parse command/block |
| `!VAR!` | Delayed expansion bật | Mở rộng khi command thực thi trong đơn vị đã parse |
| `!VAR!` | Delayed expansion tắt | Thường được giữ như văn bản có dấu `!` |
| `%%F` | Biến vòng FOR trong batch | Được cập nhật theo iteration, không giống snapshot `%ENVVAR%` |

**Không mặc định bật delayed expansion cho mọi batch**: dữ liệu chứa dấu chấm than literal `!` có thể bị thay đổi trong các tình huống xử lý; bài sẽ phân tích rõ bên dưới.

## 13. Phân biệt `%VAR%` và `!VAR!` trong cùng khối

Đoạn này dùng **hai cách tham chiếu cùng một biến**:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "STEP=first"

(
    echo Percent at parse: %STEP%
    echo Delayed before: !STEP!
    set "STEP=second"
    echo Percent again: %STEP%
    echo Delayed after: !STEP!
)

endlocal
```

Giá trị percent ở cả hai lệnh trong ngoặc đều là `first`, còn lệnh delayed cuối thấy `second`. Điều này hữu ích trong `IF`, `FOR` và khối điều kiện nhiều dòng.

Tuy nhiên, **đừng đổi tất cả `%...%` thành `!...!` rồi nghĩ đã giải quyết mọi vấn đề**. Những tham số batch như `%1`, biến `FOR` như `%%A`, cú pháp cắt/thay chuỗi và các dấu literal có những quy tắc riêng. Delayed expansion phải được thiết kế theo **nguồn dữ liệu** và thời điểm cần giá trị.

## 14. Chế độ bật/tắt delayed expansion phải có phạm vi rõ

Trong batch, dùng:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
REM Phan xu ly text can giu literal !:
set "MESSAGE=Hello! World!"
echo %MESSAGE%

setlocal EnableDelayedExpansion
set "COUNT=0"
(
    set /a COUNT+=1 >nul
    echo COUNT=!COUNT!
)
endlocal

endlocal
```

`setlocal` có thể **lồng nhau**. `endlocal` trong khối con khôi phục environment và trạng thái delayed expansion đã có trước khi mở khối đó. Vì vậy một script có thể hạn chế delayed expansion vào đoạn thực sự cần đọc biến mới trong ngoặc.

Cần nhớ:

- `cmd /v:on` có thể bật delayed expansion cho một `cmd.exe` phù hợp; đây là **tùy chọn khởi chạy process**, không phải cú pháp PowerShell.
- `setlocal EnableDelayedExpansion` chỉ hoạt động trong bối cảnh batch phù hợp.
- Khi dữ liệu mang literal `!`, một số cách parse hay thay thế lồng nhau có thể làm mất/biến đổi dấu này.
- Đối với input có ký tự đặc biệt không kiểm soát được, **không cố “quote cho xong”**; dùng cách đọc, lưu và chuyển dữ liệu giữ nguyên bytes bằng công cụ phù hợp.

## 15. Vòng `FOR` ở CMD prompt: một dấu phần trăm

Ở CMD **tương tác**, biến một ký tự của `FOR` có dạng `%A`:

```cmd
for %A in (red blue green) do @echo %A
```

Với cấu hình phổ biến, kết quả lần lượt là `red`, `blue` và `green`. Đây **không phải** environment variable `%A%`, và cũng không phải tham số batch `%1`.

Hai đặc trưng:

1. `FOR` đặt giá trị cho biến lặp theo từng iteration.
2. Ở **CMD prompt**, dùng một dấu `%` trước chữ cái của biến lặp.

Không đưa nguyên dòng trên vào file `.bat`/`.cmd`: khi nằm trong batch, **dấu phần trăm mở đầu biến `FOR` phải được nhân đôi**.

## 16. Vòng `FOR` trong file batch: hai dấu phần trăm

Đúng cú pháp batch:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%A in (red blue green) do echo %%A

endlocal
```

| Nơi nhập code | Biến lặp | Ví dụ |
|---|---|---|
| CMD prompt trực tiếp | `%A` | `for %A in (x y) do @echo %A` |
| File `.bat` hoặc `.cmd` | `%%A` | `for %%A in (x y) do echo %%A` |
| Environment variable | `%NAME%` | `echo %NAME%` |
| Delayed environment variable | `!NAME!` | `echo !NAME!` khi bật delayed |

**Nhân đôi chỉ áp dụng đúng ngữ cảnh:** `%%A` dành cho FOR variable trong **batch**, không phải cách đổi tất cả `%PATH%` thành `%%PATH%%`.

Một biến lặp được viết hoa `%%A` và một biến lặp thường `%%a` không nên được xem là hai cách viết tương đương trong mọi script. Giữ nhất quán ký tự biến lặp đã khai báo.

## 17. `FOR /L` và biến môi trường được cập nhật trong khối

`FOR /L` lặp qua một dãy số theo cú pháp `(start,step,end)` với command extensions:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "SEEN=none"

for /L %%N in (1,1,3) do (
    set "SEEN=%%N"
    echo FOR variable: %%N
    echo Updated env: !SEEN!
)

echo Final state: !SEEN!
endlocal
```

Đoạn này in 1, 2, 3 tương ứng theo iteration. `%%N` do cơ chế `FOR` cấp giá trị mới; `!SEEN!` nhận giá trị environment vừa gán cho mỗi vòng.

Nếu thay `!SEEN!` bằng `%SEEN%` bên trong khối, có thể chỉ thấy giá trị `none` được mở rộng trước khi toàn bộ khối lệnh chạy. Đây là lý do phải **phân biệt FOR variable với environment variable** khi debug.

## 18. `FOR /F`: percent variable với dữ liệu từng token/dòng

`FOR /F` thường dùng để xử lý nội dung text, chia dòng/token theo các tùy chọn `tokens`, `delims`, `eol` và `usebackq`.

Ví dụ **không đọc file ngoài**, dùng một chuỗi literal:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for /F "tokens=1,2 delims=," %%A in ("alpha,beta") do (
    echo First=%%A
    echo Second=%%B
)

endlocal
```

Với `tokens=1,2`, CMD dùng hai biến FOR kế tiếp: `%%A` và `%%B`. Đừng nhầm chúng với `%A%`/`%B%`. Dữ liệu có dấu phẩy trong trường được quote hoặc CSV đầy đủ có escaping **không được phân tích đúng chỉ bằng FOR /F với delims=,**; đây không phải CSV parser chuẩn.

Các đặc điểm đáng nhớ:

- `FOR /F` có luật bỏ dòng trống và xử lý ký tự comment/eol theo cấu hình; không coi nó là phép đọc **nguyên vẹn mọi byte**.
- Cơ chế tách token của nó khác các parser UTF-8/CSV/JSON.
- Khi nguồn là lệnh nằm trong nháy đơn của `FOR /F`, CMD có thể chạy command subprocess; cần kiểm soát nguồn lệnh, quoting và input.
- Đừng đưa dữ liệu bí mật hoặc chuỗi có dấu `!` vào block delayed expansion mà không kiểm tra khả năng bị thay đổi.

## 19. `%%~F`: bỏ lớp nháy của FOR variable

Dấu `~` sau `%%` và trước chữ biến FOR có thể dùng để **bỏ dấu nháy ngoài** của giá trị biến FOR theo cú pháp modifiers.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in ("sample report.txt") do (
    echo Original FOR token: %%F
    echo Without enclosing quotes: %%~F
)

endlocal
```

`%%F` có thể mang quote theo cách phần tử được viết trong danh sách, trong khi `%%~F` loại bỏ quote bao ngoài. Đó **không phải** escape hoặc sanitizer bảo mật: một giá trị path vẫn có thể chứa ký tự cần được quote khi dùng cho commands khác.

Ví dụ, nếu dùng làm file path, thường nên viết `"%%~fF"` khi đưa vào tham số path yêu cầu literal string. Tuy nhiên **không tự động chạy lệnh đọc/xóa/ghi** vào path sinh từ một FOR list chưa được kiểm soát.

## 20. `%%~fF`, `%%~dpF`, `%%~nxF` trong FOR

Khi command extensions phù hợp được bật, FOR modifiers có thể tạo các phần của path:

| Cú pháp batch | Ý nghĩa thường gặp |
|---|---|
| `%%~F` | Bỏ quote bao ngoài của giá trị FOR variable |
| `%%~fF` | Mở rộng thành đường dẫn đầy đủ |
| `%%~dF` | Ký tự ổ đĩa của path |
| `%%~pF` | Phần path theo phân cách của Windows |
| `%%~nF` | Tên file không gồm phần mở rộng |
| `%%~xF` | Phần mở rộng của file |
| `%%~dpF` | Drive và path |
| `%%~nxF` | Tên và extension |
| `%%~zF` | Kích thước file, tùy file tồn tại |
| `%%~tF` | Thời gian sửa đổi, tùy file và thiết lập locale |

Minh họa với một **tên file giả định**, không đọc hoặc xóa file:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in ("example.txt") do (
    echo Full=%%~fF
    echo NameExt=%%~nxF
    echo Parent=%%~dpF
)

endlocal
```

Không dùng `%%~fF` làm bằng chứng file tồn tại hoặc đường dẫn có quyền truy cập; đây là **phép diễn giải cú pháp path**. Phải có kiểm tra riêng khi công việc cần truy cập thực tế.

## 21. Biến tham số batch `%0` đến `%9`

Khi CMD chạy một file `.bat`/`.cmd`, các ký hiệu sau có ý nghĩa:

| Cú pháp | Ý nghĩa |
|---|---|
| `%0` | Cách batch file đang được gọi, có thể chứa path/quote |
| `%1` | Đối số vị trí thứ nhất |
| `%2` | Đối số vị trí thứ hai |
| `%3` ... `%9` | Những đối số tiếp theo |
| `%*` | Danh sách đối số đã được truyền, theo cú pháp batch |
| `SHIFT` | Dịch các positional parameters để truy cập tiếp, theo giới hạn CMD |

Ví dụ file giả định `inspect-args.cmd`:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Batch name: %0
echo First argument: [%1]
echo Second argument: [%2]

endlocal
```

Với lời gọi:

```cmd
inspect-args.cmd alpha "beta gamma"
```

Giá trị `%1` thường là `alpha` và `%2` có thể chứa **cặp dấu nháy bao ngoài**. Khi dùng làm path/label, cần hiểu khi nào phải bỏ quote, khi nào giữ quote, và không dán trực tiếp raw argument vào một dòng lệnh có metacharacters.

`%0`–`%9` chỉ là tham số của **batch invocation**; chúng không có cùng nghĩa trong một command prompt thông thường không chạy batch file.

## 22. `%*`: toàn bộ arguments không phải argv array có kiểu

`%*` đại diện danh sách argument mà batch nhận được, thường được dùng khi viết wrapper.

```bat
@echo off
REM Chi minh hoa, khong tu goi chuong trinh ngoai:
REM trusted-tool.exe %*
```

Đừng coi `%*` là một **array gồm từng argument đã được bảo toàn ranh giới và escaping** giống PowerShell array hoặc một argv vector trong API. Với input có quote, space, ký tự điều khiển CMD và nested `cmd /c`, việc chuyển tiếp `%*` có thể phá ranh giới hoặc tạo rủi ro parse lại.

**Đặc biệt:** `SHIFT` không phải cách làm `%*` tự thay đổi chính xác thành “toàn bộ đối số còn lại” theo mọi ngữ cảnh. Với wrapper xử lý input không tin cậy, nên chuyển sang API hỗ trợ argument vector rõ ràng hoặc xác định nghiêm ngặt hợp đồng argument của tool đích.

## 23. `SHIFT`: truy cập các đối số vượt quá `%9`

Batch có thể dùng `SHIFT` để di chuyển ánh xạ positional arguments. Mẫu **minh họa**, chỉ xử lý argument theo độ dài hợp lý và không gọi tool ngoài:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

:next
if "%~1"=="" goto done
echo Argument: [%~1]
shift
goto next

:done
endlocal
```

Đoạn trên phù hợp cho **đối số được kiểm soát trong lab**. Nếu một đối số là chuỗi rỗng `""`, kiểm tra `"%~1"==""` có thể coi đó là kết thúc, làm mất ý nghĩa của empty argument; đây **không phải parser argv tổng quát**. Với dữ liệu chứa quote/metacharacters, câu lệnh so sánh và echo cũng cần thiết kế khác.

Khi phải đảm bảo exact argv shape hoặc xử lý số lượng đối số lớn, ưu tiên API/programming language có cấu trúc argument array thay vì lặp đơn giản với `SHIFT`.

## 24. Modifier `%~1` loại bỏ quote ngoài của argument

`%1` là đối số thứ nhất dưới dạng CMD lưu, còn `%~1` loại bỏ **dấu nháy ngoài** (khi có):

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Raw first argument: [%1]
echo Unquoted first: [%~1]

endlocal
```

Nếu gọi file batch bằng argument có khoảng trắng trong quote, `%1` có thể chứa các dấu `"` đó; `%~1` giúp lấy nội dung. Nhưng **đừng dùng `%~1` không quote** trực tiếp làm tham số file path:

```bat
REM KHONG khuyen nghi khi path co space:
REM type %~1

REM Mau de hieu hon trong truong hop path hop le/da duoc kiem soat:
REM type "%~1"
```

Ngay cả mẫu có quote vẫn **không phải cơ chế an toàn tuyệt đối** với raw argument chưa tin cậy chứa dấu quote, command separator hoặc ký tự đặc biệt. CMD có nhiều pha parse và có thể có vòng parse bổ sung nếu dùng `CALL`.

## 25. `%~dp0`: đường dẫn thư mục chứa batch file

Một modifier rất phổ biến:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Script directory: %~dp0
echo Script full path: %~f0
echo Script file name: %~nx0

endlocal
```

`%~dp0` thường tạo **drive + path** tới vị trí batch file được gọi, thường kết thúc bằng dấu `\`. Nó **khác `%CD%`** là working directory hiện tại của process. Nếu người dùng chạy batch ở một thư mục khác, `%CD%` và `%~dp0` có thể khác nhau.

Mẫu thao tác tài nguyên nằm cạnh batch file, chỉ minh họa, không thay working directory:

```bat
REM File config neu nam canh script:
REM set "CONFIG=%~dp0config.ini"
REM if exist "%CONFIG%" echo Config file exists.
```

Khi cần chuyển working directory vào thư mục script, có thể dùng `pushd "%~dp0"` và `popd` theo một quy trình **restore ngay cả khi lỗi**, nhưng đừng tự `cd` và để caller ở một thư mục khác mà không thông báo.

## 26. Các modifier trên tham số batch `%~f1`, `%~nx1`

Modifier `~` cũng áp dụng cho tham số batch:

| Tham chiếu | Ý nghĩa thông dụng |
|---|---|
| `%~1` | Bỏ dấu nháy ngoài của `%1` |
| `%~f1` | Diễn giải như full path |
| `%~d1` | Drive component |
| `%~p1` | Path component |
| `%~n1` | File name không gồm extension |
| `%~x1` | Extension |
| `%~dp1` | Drive và path |
| `%~nx1` | File name và extension |
| `%~z1` | File size nếu metadata khả dụng |
| `%~t1` | Thời gian sửa đổi, tùy file/locale |

Ví dụ batch **chỉ in chuỗi**, không mở/xóa file:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Original: [%1]
echo Unquoted: [%~1]
echo FullPath: [%~f1]
echo NameExt: [%~nx1]

endlocal
```

`%~f1` không chứng minh file tồn tại, được phép truy cập hoặc thuộc quyền xóa của script. Các modifier phụ thuộc command extensions và cách CMD diễn giải path.

## 27. `%~$PATH:1` tìm file theo `PATH`

Một modifier ít gặp cho positional argument:

```bat
REM Minh hoa, khong thuc thi mot file khong duoc kiem tra:
REM echo Resolved file through PATH: %~$PATH:1
```

`%~$PATH:1` có thể tìm file được nêu ở argument `%1` trong các thư mục của biến `PATH` rồi mở rộng thành full path của file khớp. Nếu không có file khớp, kết quả có thể rỗng.

Đây **không phải cơ chế chọn executable an toàn**: nếu `PATH` chứa thư mục không đáng tin trước thư mục chuẩn, một file cùng tên có thể được tìm thấy trước. Với chương trình quan trọng, nên dùng đường dẫn executable đã xác minh và kiểm soát quyền thư mục.

## 28. Cắt chuỗi bằng `%VAR:~start,length%`

CMD hỗ trợ mở rộng **một đoạn** của biến môi trường:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "WORD=abcdefghij"
echo First three: %WORD:~0,3%
echo From index 2 length 4: %WORD:~2,4%
echo Last three: %WORD:~-3%

endlocal
```

Kết quả: `abc`, `cdef` và `hij`. Offset tính từ 0; offset âm thường đếm từ cuối chuỗi. CMD còn có các biến thể với length âm, nhưng phải xem giới hạn và hành vi khi giá trị ngắn hơn dự kiến.

**Đây là thao tác xử lý text theo ngữ nghĩa CMD**, không đảm bảo cắt đúng Unicode grapheme clusters, emoji phức hợp hoặc display cells. Với text quốc tế phải sử dụng công cụ Unicode-aware khi cần bảo toàn đơn vị ký tự.

## 29. Thay một phần giá trị bằng `%VAR:old=new%`

CMD có dạng mở rộng thay chuỗi literal:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "TEXT=red-blue-red"
echo Original: %TEXT%
echo Replaced: %TEXT:red=green%
echo Removed dash: %TEXT:-=%

endlocal
```

Đoạn này in `red-blue-red`, `green-blue-green` và `redbluered`. Phần `old` được thay bằng `new` theo quy tắc CMD, không phải regex hay CSV/JSON parser. Để **bỏ một đoạn**, dùng `:old=`.

Trong một khối ngoặc, `%TEXT:old=new%` vẫn chịu **percent expansion sớm** như `%TEXT%`. Với delayed expansion bật, có thể dùng dạng `!TEXT:old=new!` nếu cần thấy giá trị được gán trong chính khối.

## 30. Cắt/thay chuỗi khi bật delayed expansion

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "LABEL=alpha_beta"
(
    set "LABEL=gamma_delta"
    echo Current: !LABEL!
    echo Prefix: !LABEL:~0,5!
    echo No underscore: !LABEL:_=-!
)

endlocal
```

Kỳ vọng `gamma_delta`, `gamma` và `gamma-delta`. Dấu `!` bao quanh phần tham chiếu delayed làm giá trị được mở rộng gần lúc thực thi lệnh trong block.

Không coi `!TEXT:...!` là giải pháp tự động an toàn cho mọi input. Ký tự dấu chấm than literal có thể bị tác động trong những đường xử lý khác, đặc biệt với `FOR /F` và dữ liệu chưa kiểm soát.

## 31. In dấu phần trăm literal trong file batch

Trong file `.bat`/`.cmd`, một dấu `%` xuất hiện **như ký tự dữ liệu trực tiếp trong source** thường được biểu diễn thành `%%`:

```bat
@echo off
setlocal DisableDelayedExpansion

echo Progress: 75%%
set "RATE=75%%"
echo RATE=%RATE%

endlocal
```

Kỳ vọng:

```text
Progress: 75%
RATE=75%
```

Ở CMD prompt tương tác, cú pháp literal percent có thể khác; **không sao chép nguyên cách nhân đôi `%%` từ batch sang prompt**. Đặc biệt với `FOR`, một dấu percent ở prompt và hai dấu trong file batch là quy tắc riêng.

Doubled percent là kỹ thuật cho **mã nguồn batch** lúc parser đọc, không là phương pháp escape dữ liệu tùy ý đã tồn tại trong environment variable. Với nhiều tầng `CALL` hoặc `cmd /c`, lượng escape có thể khác nữa.

## 32. Nhiều ý nghĩa của dấu phần trăm khi gọi executable

Một dòng batch có thể đồng thời chứa:

- `%NAME%` — environment expansion.
- `%1`, `%2` hoặc `%*` — batch arguments.
- `%%F` — biến `FOR` trong batch.
- `%%` — biểu diễn dấu phần trăm literal ở một số vị trí batch.
- Dấu `%` mà **executable đích** tự xử lý trong dữ liệu/URL/format string.

```bat
@echo off
setlocal DisableDelayedExpansion
echo URL-like text: https://example.invalid/percent%%20space
endlocal
```

Đây chỉ minh họa byte percent literal trong text do batch in, **không phải URL encoder**.

Nếu lệnh đi qua `cmd /c` hoặc một command processor khác, text có thể được parse **thêm một lần**. Không xây một “command text” từ dữ liệu untrusted rồi hy vọng dấu `%%` hoặc quoting ở tầng ban đầu luôn giữ đúng ranh giới.

## 33. Dấu `^` là escape character của CMD, nhưng theo ngữ cảnh

CMD thường dùng dấu mũ `^` để escape metacharacters hoặc nối dòng:

```bat
@echo off
setlocal DisableDelayedExpansion

echo One ^& Two
echo Word ^| Word
echo Literal greater-than: ^>

endlocal
```

Các dấu `&`, `|`, `>` bên ngoài quote có thể có vai trò ghép lệnh, pipeline hoặc redirection. Dấu `^` ở ví dụ trên làm chúng được in như text trong các ngữ cảnh tương ứng.

Tuy nhiên:

- Dấu mũ có hành vi khác khi nằm trong double quotes hoặc chuỗi đã được parse qua `CALL`.
- Trong batch có `(...)`, ký tự `(` và `)` có vai trò với cấu trúc block.
- Một lệnh đi qua `cmd /c` có thể gặp **vòng parse mới**.
- Không có một quy tắc thêm đúng “một caret” áp dụng với mọi mức lồng nhau.

**Không dùng tự ghép escape một cách tùy tiện để xử lý dữ liệu không tin cậy.** Tốt hơn là dùng API nhận đường dẫn/arguments có cấu trúc hoặc chuyển dữ liệu qua file/stdin thay vì chạy text bằng interpreter.

## 34. Đường dẫn có dấu cách: phải xét cả quoting và thời điểm mở rộng

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "SAMPLE_DIR=C:\Program Files\Example"
echo Configured directory: "%SAMPLE_DIR%"

endlocal
```

Đây là ví dụ **chỉ hiển thị một path giả định**; không yêu cầu directory tồn tại. Trong commands thực tế như `if exist`, `type`, `copy` hoặc lời gọi executable, quote thường cần để giữ các đoạn path có space thành một argument.

**Nhưng quote không thay thế validation:**

- Một giá trị chứa dấu `"` chưa kiểm soát vẫn có thể phá quote boundaries.
- Trong một khối, `%SAMPLE_DIR%` có thể là giá trị cũ được expand trước.
- `%~1` bỏ dấu quote ngoài **không** làm path tự an toàn.
- Nếu giá trị được ghép thành text cho shell con, các ký tự đặc biệt có thể được diễn giải ở parser tiếp theo.
- Một path hợp lệ chưa chắc nằm trong thư mục được phép hoặc đủ quyền truy cập.

Với nguồn input không tin cậy, kiểm tra allowlist/target scope và tránh thực thi command text động.

## 35. Các biến động `%CD%`, `%DATE%`, `%TIME%` và `%RANDOM%`

Với command extensions, CMD cung cấp nhiều giá trị “động” qua tên có dạng environment variables:

| Tham chiếu | Ý nghĩa điển hình | Giới hạn |
|---|---|---|
| `%CD%` | Working directory hiện tại | Không phải thư mục batch `%~dp0` |
| `%DATE%` | Ngày theo định dạng locale | Không là ISO-8601 cố định |
| `%TIME%` | Giờ theo định dạng CMD | Không dùng làm timestamp chuẩn chung |
| `%RANDOM%` | Số pseudo-random tiện ích | Không dùng làm secret, token hay nonce bảo mật |
| `%CMDEXTVERSION%` | Giá trị version của command extensions | Không đồng nghĩa Windows OS version |
| `%CMDCMDLINE%` | Command line tạo CMD process | Có thể có thông tin nhạy cảm |
| `%ERRORLEVEL%` | Status lệnh gần nhất, khi không bị shadow | Có thể stale trong block |

Các giá trị này có thể được CMD cung cấp **động** khi chưa có environment variable cùng tên. Nếu ai đó `set "ERRORLEVEL=foo"` hoặc `set "CD=..."`, biến environment đó có thể **shadow** pseudo-variable tương ứng.

Không sử dụng tên đặc biệt này làm tên biến ứng dụng. Tránh in `%CMDCMDLINE%` hoặc toàn bộ environment vào CI log vì nội dung có thể chứa đường dẫn nhạy cảm hoặc thông tin đăng nhập.

## 36. Các biến đường dẫn Windows là dữ liệu của process

Một số environment variables thông dụng:

- `%TEMP%` hoặc `%TMP%`: nơi đặt file tạm theo môi trường.
- `%USERPROFILE%`: thư mục profile user trên Windows.
- `%APPDATA%`: dữ liệu cấu hình roaming.
- `%LOCALAPPDATA%`: dữ liệu ứng dụng local.
- `%PATH%`: danh sách thư mục phục vụ command lookup.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo User profile: [%USERPROFILE%]
echo Temp location: [%TEMP%]

endlocal
```

Chúng có thể khác nhau giữa Windows service account, CI runner, user session và container. Đừng mặc định là `C:\Users\Someone` hoặc mọi process có cùng `%TEMP%`.

Chỉ dùng một giá trị path để xóa file khi đã xác minh scope, owner và target chính xác. **Không tự áp dụng xóa đệ quy** theo `%TEMP%` hoặc một path đến từ variable chưa kiểm soát.

## 37. `ERRORLEVEL`: trạng thái của lệnh và việc mở rộng sớm

CMD có trạng thái lệnh gần nhất, có thể được kiểm tra bằng `if errorlevel` hoặc tham chiếu `%ERRORLEVEL%` khi pseudo-variable chưa bị shadow.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"
echo Exit code from child CMD: %RC%

endlocal
```

Lời gọi `cmd /d /c exit /b 7` chỉ khởi chạy CMD con rồi thoát với mã 7; không sửa file. `RC` được chụp **ở lệnh ngay sau**. Nhưng trong khối ngoặc, nếu viết `%ERRORLEVEL%` nhiều lần, các tham chiếu có thể được mở rộng từ **trước khi lệnh thất bại chạy**.

Lưu ý `%ERRORLEVEL%` không là “biến environment thực” hoàn toàn độc lập; việc đặt biến thật tên `ERRORLEVEL` có thể che giá trị nội bộ. Không cố sửa mã thoát bằng `set "ERRORLEVEL=0"`.

## 38. `IF ERRORLEVEL n` kiểm tra ngưỡng, không kiểm tra bằng chính xác

CMD có cú pháp kiểm tra nội bộ:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7

if errorlevel 1 (
    echo Child command reported a nonzero status of at least 1.
)

endlocal
```

`if errorlevel 1` thường đúng khi error level **lớn hơn hoặc bằng 1**, không đồng nghĩa “bằng đúng 1”. Vì vậy nếu viết các nhánh kiểm tra nhiều mã khác nhau, phải hiểu thứ tự và ngữ nghĩa ngưỡng.

Một command trả exit code khác không có thể khác loại: “không tìm thấy”, “thử lại”, “permission denied”, tùy hợp đồng executable. Đừng coi mọi code đều là lỗi chung; đọc mã lỗi của tool trước khi quyết định xử lý.

Các ví dụ này **không chạy một executable khác ngoài CMD**, an toàn để hiểu kiểm tra status, nhưng chúng vẫn có thể tạm thời thay mã lỗi của phiên con.

## 39. `%ERRORLEVEL%` trong ngoặc vs `!ERRORLEVEL!` khi delayed expansion bật

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

(
    cmd /d /c exit /b 7
    echo Parse-time status snapshot: %ERRORLEVEL%
    echo Delayed status: !ERRORLEVEL!
)

endlocal
```

Giá trị `%ERRORLEVEL%` ở đây được mở rộng khi CMD phân tích khối, **trước khi** lệnh con chạy. `!ERRORLEVEL!` có thể nhận status sau khi lệnh con hoàn tất. Giá trị parse-time phụ thuộc lệnh được thực thi trước block và trạng thái môi trường hiện tại; **không hardcode kỳ vọng nó luôn là 0**.

Một cách khác là dùng `if errorlevel N` theo đúng thời điểm cần kiểm tra, hoặc tách việc chạy/chụp mã ra khỏi khối để command parser không đọc cả block trước.

Không chèn một lệnh log có thể sửa internal errorlevel trước khi chụp mã bạn cần. Với nhiều tools, nên dùng một biến kết quả riêng như `RC` và xác định rõ điều kiện nonzero.

## 40. `CALL` có thể làm percent expansion thêm một vòng

`CALL` dùng để gọi batch/subroutine hoặc command theo ngữ cảnh CMD. Một số mẫu cũ dùng nó để buộc **expand lại** một giá trị sau lần parse ban đầu.

```bat
REM Chi phan tich thiet ke cu, KHONG thuc thi du lieu dong:
REM call echo %%MY_VALUE%%
```

Nếu làm như vậy với dữ liệu không tin cậy, vòng parse thứ hai có thể khiến những dấu `%` hoặc metacharacters thay đổi ý nghĩa, và cú pháp có thể trở thành command injection.

**Không dùng `CALL` như giải pháp mặc định cho “percent không cập nhật”**. Thay bằng delayed expansion trong đoạn dữ liệu đã kiểm soát, hoặc tách lệnh thành những command units được parse riêng. Đặc biệt khi build batch wrapper cho tool ngoài, cần kiểm soát thêm ranh giới arguments và quoting.

## 41. Tên biến được ghép động không tự dereference lần thứ hai

Giả sử:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "PREFIX=PROJECT"
set "PROJECT_MODE=testing"
set "KEY=%PREFIX%_MODE"
echo Key text: %KEY%

endlocal
```

`KEY` chứa chuỗi `PROJECT_MODE`. `echo %KEY%` chỉ in tên ấy, không tự biến thành `testing`. CMD không mặc nhiên lặp percent-expansion vô hạn để truy cập biến có **tên được ghép**.

Cách thường thấy trong batch cũ là `CALL` để mở rộng thêm một lần, nhưng với input chưa tin cậy, đó là phương án dễ gây lỗi/khai thác. Nếu cần map động từ key sang value, hãy xác định danh sách key hợp lệ và xử lý theo nhánh hoặc chuyển sang runtime có dictionary/hashtable rõ ràng.

## 42. Dấu chấm than literal và delayed expansion

Dữ liệu có `!` có thể bị mất/đổi dấu khi đi qua pha delayed expansion nếu được đưa vào câu lệnh theo cách khiến parser diễn giải `!name!` hoặc dấu `!` đơn.

Một mẫu ngắn để **giữ literal `!` trong biến được gán khi delayed expansion tắt**, rồi chỉ đọc bằng delayed expansion:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "MESSAGE=Hello! World!"
setlocal EnableDelayedExpansion
echo(!MESSAGE!
endlocal

endlocal
```

Trong dạng này, dấu `!` nằm trong **giá trị biến đã có** và được chèn bằng một lần delayed expansion; CMD không tự parse lặp mã vừa được chèn như một lệnh mới trong cùng bước. Điều đó **không chứng minh** mọi thao tác `FOR /F` với dữ liệu có `!` đều an toàn.

Quy tắc thực dụng: **tắt delayed expansion khi đọc/bảo toàn dữ liệu không tin cậy**, và chỉ bật trong scope cần cập nhật biến trong block, với hiểu biết về lúc biến/`FOR` được mở rộng. Khi cần xử lý dữ liệu arbitrary bytes, chuyển sang công cụ có API text/byte thích hợp.

## 43. Dấu phần trăm còn là toán tử chia lấy dư của `SET /A`

CMD có lệnh `set /a` để tính số học. Toán tử modulo trong **biểu thức số học** cũng dùng dấu `%`, gây trùng với cú pháp variable expansion.

Ví dụ dành cho **file batch**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set /a "TOTAL=10+5" >nul
set /a "REM_VALUE=10 %% 3" >nul
echo TOTAL=%TOTAL%
echo REMAINDER=%REM_VALUE%

endlocal
```

Trong batch, `%%` biểu thị một dấu phần trăm literal cho biểu thức của `set /a`. Kỳ vọng `TOTAL=15` và `REMAINDER=1`.

Ở CMD prompt, người viết biểu thức arithmetic có thể dùng một dấu `%` theo ngữ cảnh tương tác; đừng máy móc nhân đôi `%%` từ file batch. **Hãy phân biệt:** toán tử modulo được `set /a` xử lý **sau khi** CMD đã xử lý cú pháp percent của command line.

## 44. `SET /P` nhận input: dữ liệu không trở thành code an toàn

`set /p` có thể đọc một dòng người dùng nhập vào từ stdin vào biến environment của CMD.

```bat
REM KHONG chay demo nay tu dong: no cho nguoi dung nhap input.
REM set /p "USER_INPUT=Nhap gia tri: "
```

Khi sau đó script viết `echo %USER_INPUT%` hoặc ghép biến vào `cmd /c`/`CALL`, một chuỗi chứa `&`, `|`, `>`, `"`, `%` và các ký tự đặc biệt có thể tạo những hậu quả không mong muốn theo từng pha parse.

**Phân biệt tin cậy:** input được lưu trong biến **không phải** là phép xác thực input và không đảm bảo an toàn khi nội suy vào command source. Khi cần đọc dữ liệu ngoài không có ràng buộc ký tự, nên dùng công cụ xử lý data qua API rõ ràng (PowerShell/.NET hoặc ứng dụng native tin cậy) thay vì CMD tự ghép string.

Đừng lạm dụng `SET /P` trong CI vì nó có thể treo job đang đợi stdin. Với automation, truyền cấu hình qua environment/flag/file cấu hình có schema và kiểm soát.

## 45. `ENDLOCAL & SET`: mẫu “đưa giá trị ra ngoài” phụ thuộc thứ tự parse

Một mẫu CMD truyền thống tận dụng parse-time expansion trên **một dòng**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

setlocal
set "RESULT=42"
endlocal & set "LESSON_RESULT=%RESULT%"

echo Visible in outer scope: %LESSON_RESULT%

endlocal
```

Khi CMD phân tích dòng `endlocal & set ...`, `%RESULT%` được thay bằng `42` **trước khi** `endlocal` khôi phục environment, rồi lệnh `set` gán cho scope ngoài. Ví dụ dùng số cố định nên dễ đọc và không đưa input đặc biệt vào lệnh.

**Đừng dùng mẫu ấy một cách mù quáng cho string tùy ý**: dấu quote, percent, newline, caret hoặc metacharacters có thể tạo lệnh khác với dự kiến. Một function/script cần trả dữ liệu tùy ý nên truyền qua stdout/file có schema hoặc một runtime quản lý object/arguments, không cố ép hết mọi giá trị qua một dòng CMD.

## 46. `PATH` trong CMD và cách tránh biến thành lỗi lookup

Biến `%PATH%` chứa danh sách thư mục tìm executable của Windows theo môi trường và các quy tắc Windows; dấu phân cách thông thường là `;`. `PATHEXT` cũng có thể góp phần quyết định phần mở rộng nào được thử khi gọi lệnh không có extension.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

REM Chi xem, khong sua PATH cua may.
echo PATH is defined: 
if defined PATH echo yes
if not defined PATH echo no

REM Command location can be inspected separately:
where.exe cmd.exe

endlocal
```

`where.exe` tìm executable/path theo quy tắc của tiện ích đó; không phản ánh mọi hình thức resolution (batch builtins, function trong PowerShell...). Không suy từ kết quả duy nhất của nó rằng tên lệnh không bị shadow bởi script hoặc thư mục đứng trước.

**Đừng đặt một thư mục writable bởi user không tin cậy ở đầu `PATH` của process chạy với quyền cao**. Nếu muốn chỉnh PATH chỉ cho một batch, dùng `setlocal` và xác minh chính thư mục đó; không sửa User/Machine PATH để chữa một lỗi chỉ xảy ra trong job.

## 47. CMD và PowerShell đọc biến environment bằng hai parser khác nhau

Đây là các ví dụ tương ứng **đúng với từng interpreter**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_VALUE=hello"
echo CMD sees: %LESSON_VALUE%
endlocal
```

```powershell
$previousValue = [Environment]::GetEnvironmentVariable('LESSON_VALUE', 'Process')
try {
    $env:LESSON_VALUE = 'hello'
    Write-Output "PowerShell sees: $env:LESSON_VALUE"
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_VALUE', $previousValue, 'Process')
}
```

Dòng `%LESSON_VALUE%` là CMD expansion; `$env:LESSON_VALUE` là PowerShell environment-provider syntax. Nếu PowerShell gọi `cmd.exe`, process con có thể kế thừa environment, nhưng **CMD con** mới là nơi có thể parse `%NAME%` trong command source mà nó nhận.

Nếu một script PowerShell chạy batch file, đừng xây một `cmd /c "..."` với raw user input. Hãy xác định rõ executable path/arguments, kiểm tra parse boundary và dùng tool nhận input có cấu trúc khi cần.

## 48. Hai tầng `cmd /c`: còn có thể có percent expansion lần nữa

Khi một batch file gọi CMD con bằng `cmd /c`, bạn có thể gặp:

1. CMD cha phân tích phần lệnh đang chạy.
2. CMD cha expand `%VAR%` hoặc các tham số batch ở phạm vi của nó.
3. CMD con nhận command text và parse lại theo cú pháp CMD.
4. Executable native (nếu có) nhận command line và tự tách arguments.

```bat
REM Minh hoa cau truc, khong tu chay command duoc ghep tu data:
REM cmd /d /c "echo some text"
```

Một biến chứa dấu `%` hoặc `^` có thể cần chính sách escaping khác nhau khi đi qua nhiều parser. **Đừng dùng lặp lại `CALL`/`cmd /c` để sửa lỗi expansion từ đầu**; cách ấy che nguyên nhân và có thể biến dữ liệu thành lệnh.

Nếu một job chỉ cần chạy executable native, gọi trực tiếp executable đó với args đã kiểm chứng thay vì dựng text cho thêm CMD con.

## 49. Cú pháp phần trăm không phải interpolation của mọi ứng dụng Windows

Có những vị trí ngoài CMD (Windows shortcut, UI quản trị environment, cấu hình service, các công cụ khác) cũng biểu diễn biến bằng dấu `%`. Nhưng:

- Parser có thể chỉ **mở rộng giá trị môi trường một lần**, không có `FOR` hoặc `SHIFT`.
- Một cấu hình XML/JSON không tự thực thi cú pháp `%VAR:~0,3%` của CMD.
- Đường dẫn được viết trong GUI của một ứng dụng có thể được giải thích bởi chính ứng dụng, không bởi `cmd.exe`.
- PowerShell không thay `%NAME%` trong source của nó theo quy tắc CMD.

**Muốn biết biến có được mở rộng hay không, hãy xác định chính xác chương trình nào đọc và parse chuỗi**. Cú pháp giống nhau trên bề mặt không tạo ra một hợp đồng semantics chung.

## 50. Mã hóa, code page và độ dài giá trị môi trường

CMD truyền thống chịu ảnh hưởng code page, môi trường console, chuyển đổi encoding giữa lệnh nội bộ và executable native, cũng như khả năng biểu diễn Unicode của các công cụ cũ. Nhưng **thay code page không làm thay quy tắc parse `%VAR%`**.

Những điểm cần lưu ý:

- `chcp` tác động tới console code page trong các điều kiện phù hợp; không là giải pháp chung để giữ mọi ký tự Unicode.
- Cắt chuỗi bằng `%VAR:~start,length%` không tương đương grapheme-aware Unicode substring.
- In một giá trị ra console có thể khác byte mà downstream tool hoặc file nhận.
- Nhiều script CMD có giới hạn độ dài command line/command expansion; không coi environment variable là nơi lưu dữ liệu binary hay văn bản không giới hạn.
- Không lưu secret trong environment rồi log `set` hoặc `cmd /c set` để debug.

Dữ liệu JSON/CSV hoặc văn bản nhiều ngôn ngữ nên được xử lý bởi công cụ có encoding/schema được xác định rõ; tránh cắt từng byte/character bằng batch khi cần tính chính xác.

## 51. Thực hành A — tạo, đọc và khôi phục biến môi trường

Lưu đoạn sau trong một file `lab-vars.cmd` trong thư mục bạn quản lý. Bài không sửa registry, PATH hay file cấu hình của hệ điều hành:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_COLOR=blue"
echo Color first: [%LESSON_COLOR%]

set "LESSON_COLOR=green"
echo Color later: [%LESSON_COLOR%]

if defined LESSON_COLOR echo Variable exists

set "LESSON_COLOR="
if not defined LESSON_COLOR echo Variable removed

endlocal
```

**Kỳ vọng:** `blue`, `green`, thông báo biến có tồn tại, sau đó đã bị xóa **trong scope bài lab**. Khi file batch kết thúc, environment của CMD gọi nó không bị giữ lại thay đổi trong `setlocal`.

Câu hỏi: nếu bỏ `setlocal`/`endlocal` và chạy file qua `CALL` trong một session, thay đổi biến sẽ ảnh hưởng thế nào tới session đó?

## 52. Thực hành B — dự đoán parse-time expansion

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "STAGE=A"
(
    echo First: %STAGE%
    set "STAGE=B"
    echo Second: %STAGE%
)
echo Outside: %STAGE%

endlocal
```

Hãy ghi dự đoán **trước khi chạy**.

| Dòng | Giá trị dự kiến |
|---|---|
| `First` | `A` |
| `Second` | `A` |
| `Outside` | `B` |

**Giải thích:** hai tham chiếu bên trong block đã expand từ cùng giá trị khi CMD parse toàn khối. `Outside` nằm ở command unit kế tiếp. Đây không phải do `set` thất bại.

## 53. Thực hành C — sửa vấn đề bằng delayed expansion có phạm vi

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "STAGE=A"

setlocal EnableDelayedExpansion
(
    echo Before: !STAGE!
    set "STAGE=B"
    echo After: !STAGE!
)
endlocal

echo Outer state: %STAGE%
endlocal
```

**Kỳ vọng:** `Before: A`, `After: B`, `Outer state: A`. `endlocal` của scope delayed đã khôi phục biến ban đầu của scope bên ngoài.

Nhiệm vụ: giải thích tại sao sau `endlocal` lại là `A` chứ không phải `B`. Dạng `!STAGE!` chỉ hoạt động khi delayed expansion được bật; không nên để thói quen bật global delayed expansion làm mất literal `!` trong input.

## 54. Thực hành D — FOR ở prompt so với file batch

Trong **CMD prompt trực tiếp**, thử dòng:

```cmd
for %F in (one two three) do @echo %F
```

Trong **file `.cmd`**, dùng:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in (one two three) do (
    echo Item=%%F
)

endlocal
```

Hai đoạn đều duyệt ba từ. Điểm khác nhau là **một `%` tại prompt** và **hai `%%` trong source batch**. Hãy thử cố tình đổi `%%F` thành `%F` **chỉ trong file lab** để nhận diện lỗi parser, rồi khôi phục cú pháp đúng.

## 55. Thực hành E — FOR modifiers với tên file giả định

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for %%F in ("annual report.txt") do (
    echo Raw=%%F
    echo Stripped=%%~F
    echo FullPath=%%~fF
    echo Name=%%~nF
    echo Extension=%%~xF
)

endlocal
```

Bài không tạo hay đọc file `annual report.txt`. Nó chỉ cho thấy CMD diễn giải **một tên file giả định** với các modifier. `%%~fF` có thể cho đường dẫn tuyệt đối dù file không thực sự tồn tại.

Câu hỏi: có thể suy file được phép xóa chỉ vì modifier trả một path đầy đủ không? **Không**; kiểm tra tồn tại, vị trí, quyền và ownership là bước riêng.

## 56. Thực hành F — substring, replacement và percent literal

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "VALUE=alpha-beta-alpha"
echo First five: %VALUE:~0,5%
echo Last five: %VALUE:~-5%
echo Upper word: %VALUE:alpha=ALPHA%
echo Without dash: %VALUE:-=%

echo Done: 100%%

endlocal
```

**Kỳ vọng:** `alpha`, `alpha`, `ALPHA-beta-ALPHA`, `alphabetaalpha`, rồi `Done: 100%`.

Bài tập: thêm `set "VALUE=other"` trước một lệnh echo bên trong `(...)`; dự đoán sự khác nhau giữa `%VALUE:~0,3%` và `!VALUE:~0,3!` khi bật delayed expansion.

## 57. Thực hành G — phân biệt `%ERRORLEVEL%` và `IF ERRORLEVEL`

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"

echo Captured code: %RC%
cmd /d /c exit /b 7
if errorlevel 1 echo Current status is at least 1.

endlocal
```

Kỳ vọng `RC` nhận 7 từ lệnh CMD con **thứ nhất**; lệnh CMD con thứ hai cũng trả 7 để kiểm tra `if errorlevel 1` **ngay sau nó**. Hai cách kiểm tra được minh họa riêng vì **lệnh trung gian có thể thay đổi internal errorlevel**. Hãy dùng `RC` đã chụp khi cần giữ nguyên mã từ lần gọi đầu.

Hãy thử chuyển lệnh gọi `cmd /d /c exit /b 7` vào trong block `(...)` và so sánh `%ERRORLEVEL%` với `!ERRORLEVEL!` sau khi bật delayed expansion. Không dùng `set "ERRORLEVEL=..."` để mô phỏng mã thoát, vì nó chỉ tạo/shadow biến.

## 58. Thực hành H — kiểm tra biến có dấu `!`

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_TEXT=Hello! World!"
echo Literal without delayed: [%LESSON_TEXT%]

setlocal EnableDelayedExpansion
echo Via delayed lookup: [!LESSON_TEXT!]
endlocal

endlocal
```

Kỳ vọng dấu `!` được giữ trong chuỗi đã gán khi delayed expansion tắt. Bài giúp phân biệt **giá trị đã có trong biến** với **token literal chứa `!` bị parser xử lý trong pha delayed expansion**.

**Giới hạn:** đừng kết luận từ một ví dụ thành công rằng mọi dòng đầu vào của `FOR /F` chứa `!` đều còn nguyên khi delayed expansion bật.

## 59. Thực hành I — quan sát child environment

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_CHILD_VAR=visible"
cmd /d /c set LESSON_CHILD_VAR

endlocal
```

Kỳ vọng CMD con in một dòng `LESSON_CHILD_VAR=visible` vì biến được kế thừa từ process cha. Điều quan trọng là lệnh `set LESSON_CHILD_VAR` được chạy **bên trong CMD con**; không phải một lệnh `echo %LESSON_CHILD_VAR%` được mở rộng ở CMD cha trước khi khởi chạy con.

Giải thích: sau `endlocal`, biến trong batch được khôi phục, còn CMD con đã kết thúc. Process cha **không được con cập nhật environment ngược trở lại**.

## 60. Ma trận chẩn đoán lỗi tham chiếu biến trong CMD

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `%NAME%` in giá trị cũ trong `(...)` | Percent expansion xảy ra trước khi chạy block | Dùng delayed `!NAME!` phù hợp hoặc tách command unit |
| `!NAME!` in nguyên dấu chấm than | Delayed expansion đang tắt | Kiểm tra `setlocal EnableDelayedExpansion` trong batch |
| `!` trong text bị mất/biến dạng | Delayed parsing gặp literal `!` theo đường dữ liệu | Tắt delayed lúc nhận dữ liệu; tránh token nguy hiểm |
| `%%A` không chạy ở prompt | Batch FOR syntax được dùng tại CMD tương tác | Dùng `%A` tại prompt |
| `%A` không chạy trong file `.cmd` | Thiếu một dấu `%` ở FOR variable | Dùng `%%A` |
| `%A%` không cập nhật theo FOR | Nhầm environment variable với biến FOR | Dùng `%%A` trong batch |
| `%1` trống | Batch thiếu positional argument | Kiểm tra invocation và contract |
| `%~1` làm mất dấu quote | Modifier bỏ quote ngoài theo thiết kế | Chỉ dùng khi cần, quote lại path có kiểm soát |
| `%*` chuyển arguments sai ranh giới | CMD không giữ một argv array typed trong script | Tránh wrapper mù, kiểm thử parser |
| `%~dp0` khác `%CD%` | Directory chứa script khác working directory | Chọn đúng mục đích |
| `%VAR:~0,3%` trả giá trị cũ | Mở rộng sớm trong block | Dùng `!VAR:~0,3!` khi phù hợp |
| `%VAR:old=new%` không như regex | Đây là text replacement, không là regex | Dùng parser dữ liệu phù hợp |
| `echo %EMPTY%` hiện trạng thái ECHO | Command không có text thực | Dùng `if defined` hoặc in tiền tố/hậu tố |
| `echo 75%` khác giữa prompt và batch | Literal percent trong source batch | Dùng `75%%` trong batch |
| `SET /A` gặp lỗi với modulo | Dấu `%` bị CMD parse theo lớp batch | Dùng `%%` để biểu diễn toán tử trong file batch |
| Dấu `&`/`\|` đổi số lượng lệnh | Metacharacter được parser xử lý | Không dựng command text từ input chưa tin cậy |
| Chuỗi có space bị chia | Path/argument không được quote đúng | Quote path hợp lệ, xác minh ranh giới |
| `CALL` thay nội dung bất ngờ | Có pha mở rộng/parse bổ sung | Tránh double expansion với untrusted values |
| CMD con không thấy biến | Biến không nằm trong environment hoặc child được khởi chạy trước gán | Gán trước khi tạo child, kiểm tra từ child |
| CMD cha không thấy biến con mới đặt | Environment là snapshot theo process | Truyền output/file thay vì cố cập nhật ngược |
| `%ERRORLEVEL%` không khớp lệnh vừa chạy | Expand sớm, lệnh xen giữa hoặc shadow tên | Chụp ngay hoặc kiểm tra `if errorlevel` đúng lúc |
| `if errorlevel 1` đúng với code 7 | Điều kiện kiểm tra `>= 1`, không là `==1` | Đọc đúng ngữ nghĩa ngưỡng |
| `%DATE%` không có dạng ISO | Biến động theo locale/OS config | Dùng API ngày giờ có format rõ |
| `%RANDOM%` trông “ngẫu nhiên” | PRNG tiện ích, không bảo mật | Không dùng làm secret |
| PATH lookup tìm sai executable | Entry `PATH` có thể shadow tool | Xác minh full path và quyền |
| Script đúng ở prompt nhưng sai trong CI | CMD invocation, environment, working directory khác | In metadata được phép, không log secrets |
| Script có dấu tiếng Việt bị lỗi | Code page, encoding, console/native conversion | Xác minh encoding, dùng Unicode-aware tool |
| `FOR /F` tách sai CSV | Tokenizer không là CSV parser | Dùng parser CSV chuẩn |
| Dấu `%` đi qua `cmd /c` bị sai | Có thêm parser CMD | Loại nested parser hoặc chuẩn hóa protocol |
| `%NAME%` không hoạt động trong PowerShell | Hai shell có cú pháp environment khác nhau | Dùng `$env:NAME` trong PowerShell |

**Quy trình ngắn:** xác định bạn đang ở **CMD prompt, batch, PowerShell hay shell con** → xác định token thuộc họ **environment, batch argument hay FOR variable** → xác định **thời điểm parse của block/line** → kiểm tra delayed expansion → kiểm tra dữ liệu đặc biệt và parser lồng nhau → mới đánh giá mã lỗi và environment thực tế.

## 61. Checklist viết batch có tham chiếu phần trăm an toàn

1. **Mở `setlocal` ngay đầu batch** nếu không muốn làm thay environment của process gọi.
2. **Quy định rõ command extensions/delayed expansion** cho đoạn script phụ thuộc các tính năng ấy.
3. **Dùng `set "NAME=value"`** để tránh khoảng trắng vô tình trong giá trị.
4. **Không dùng tên biến đặc biệt** như `CD`, `ERRORLEVEL`, `DATE` hoặc `RANDOM` cho dữ liệu ứng dụng.
5. **Phân biệt `%NAME%` với `%1` và `%%A`**, không đổi cú pháp giữa prompt và batch một cách máy móc.
6. **Hiểu lúc expansion xảy ra**: khối `(...)` có thể expand `%NAME%` trước khi lệnh `set` chạy.
7. **Dùng `!NAME!` có chủ đích** khi cần giá trị mới trong block, không bật toàn cục nếu dữ liệu chứa `!`.
8. **Đừng tạo literal `%` trong file batch bằng một dấu `%` tùy ý**; dùng quy tắc doubled percent trong ngữ cảnh đúng.
9. **Giữ từng loại argument riêng biệt**: CMD có `%*` nhưng không có typed argv array như nhiều runtime khác.
10. **Khi dùng `FOR /F`, nhớ nó là tokenizer**, không phải CSV/JSON/byte parser đầy đủ.
11. **Kiểm tra case và ký hiệu biến FOR**, nhất quán giữa `%%A` và `%%a`.
12. **Dùng `%~dp0` cho thư mục batch, `%CD%` cho working directory**, không đánh đồng.
13. **Quote path được kiểm soát**, đặc biệt path chứa space; không coi quote là sanitizer.
14. **Không coi `%~f1` chứng minh file tồn tại** hoặc đủ quyền để xóa.
15. **Không dùng `CALL` chỉ để ép expand lại dữ liệu user**.
16. **Không dựng command text bằng nối strings chứa user input**, nhất là với `cmd /c` hoặc nested shells.
17. **Không in `set` của toàn bộ environment vào log**, vì có thể chứa secret.
18. **Chụp mã lỗi ngay sau lệnh cần kiểm tra**, phân biệt `%ERRORLEVEL%`, `!ERRORLEVEL!` và `if errorlevel n`.
19. **Không gán biến tên ERRORLEVEL để “reset exit code”**; nó chỉ có thể shadow pseudo-variable.
20. **Không giả định environment cha được process con thay đổi ngược lại**.
21. **Không tự thay User/Machine PATH bằng `set`**, vì `set` chỉ tác động process hiện tại.
22. **Không dựa vào `%DATE%`/`%TIME%` cho format ngày giờ portable**.
23. **Tránh dùng `%RANDOM%` để tạo token hoặc file bảo mật**.
24. **Kiểm thử prompt và batch như hai ngữ cảnh riêng** với các mẫu `FOR`/percent.
25. **Kiểm thử input đặc biệt**: space, quote, `!`, `%`, `&`, `(`/`)`, Unicode và argument rỗng.
26. **Giữ script nhỏ và rõ ràng**; khi phải thao tác data phức tạp, dùng PowerShell/.NET hoặc công cụ phù hợp.
27. **Có phương án chẩn đoán không side effect**: echo giá trị lab, quan sát status, test trong thư mục tạm.
28. **Tách cấu hình user/OS khỏi batch logic**: cần job environment thì thiết lập tại launcher/CI config phù hợp.

## 62. Câu hỏi tự kiểm tra

1. `%COLOR%` trong CMD thuộc nhóm variable nào?
2. `%1` khác `%NAME%` như thế nào?
3. `%*` có phải mảng arguments giữ nguyên kiểu và ranh giới không?
4. Vì sao `set "A=1"` hữu ích hơn `set A=1   `?
5. Lệnh `set "A="` có làm biến A tồn tại với chuỗi rỗng theo mọi kiểm tra không?
6. `if defined` kiểm tra điều gì?
7. Vì sao `echo %VAR%` khi VAR rỗng có thể báo ECHO status?
8. Một biến `set` trong CMD có làm Windows User/Machine environment thay đổi không?
9. CMD con có thể nhìn thấy biến vừa được đặt ở cha bằng cách nào?
10. CMD con có thể sửa biến của CMD cha đã chạy không?
11. Điều gì xảy ra với `%X%` ở hai dòng trong cùng `(...)` khi X bị gán lại?
12. `!X!` hoạt động khi nào?
13. Vì sao không bật delayed expansion vô điều kiện khi xử lý text có dấu `!`?
14. `FOR` tại CMD prompt sử dụng `%A` hay `%%A`?
15. `FOR` trong file batch sử dụng ký hiệu nào?
16. Một FOR variable có giống environment variable `%A%` không?
17. `FOR /L` và `FOR /F` xử lý những loại vòng lặp nào?
18. `FOR /F` có đọc CSV đúng với mọi trường được quote không?
19. `%%~F` có tác dụng gì?
20. `%%~nxF` tạo những thành phần gì của file path?
21. `%~1` khác `%1` ở đâu?
22. `%~dp0` khác `%CD%` ở đâu?
23. `%~f1` có chứng minh file tồn tại không?
24. `SHIFT` có tác động thế nào đến positional arguments?
25. Vì sao không nên dùng `%~1` không quote trực tiếp làm path trong command?
26. `%WORD:~0,3%` làm gì?
27. `%TEXT:old=new%` có phải regex không?
28. `!TEXT:old=new!` khác percent form ở thời điểm mở rộng nào?
29. Cần viết gì trong batch để in một dấu phần trăm literal?
30. Tại sao `set /a` chia lấy dư cũng liên quan dấu `%`?
31. Dấu `^` giúp gì với `&` và `|`, có dùng được cho mọi parser không?
32. Vì sao `CALL` có thể gây rủi ro khi sử dụng để double-expand input?
33. `%ERRORLEVEL%` có thể bị shadow như thế nào?
34. `if errorlevel 1` có nghĩa “status == 1” không?
35. Vì sao `%ERRORLEVEL%` trong block có thể là giá trị stale?
36. `%RANDOM%` có thể dùng làm token bảo mật không?
37. `%DATE%` có định dạng giống nhau trên mọi Windows locale không?
38. Khi CMD gọi PowerShell, parser nào hiểu `$env:PATH`?
39. Tại sao `cmd /c` với command text nhận từ user có thêm rủi ro?
40. Làm sao kiểm tra một executable được resolve nhờ `PATH` có thực sự đáng tin?
41. Vì sao `setlocal` hữu ích trong batch thử nghiệm?
42. Bạn cần kiểm tra gì trước khi đưa giá trị path có biến environment vào lệnh xóa file?

**Gợi ý:** (1) environment variable; (2) batch positional argument; (3) không; (4) tránh trailing space; (5) không; (6) biến có được định nghĩa không; (7) lệnh echo không có text; (8) không; (9) kế thừa environment khi được tạo sau; (10) không tự động; (11) percent snapshot sớm; (12) bật delayed expansion; (13) có thể mất/biến dạng `!`; (14) `%A`; (15) `%%A`; (16) không; (17) range số vs text token; (18) không; (19) bỏ quote ngoài; (20) name và extension; (21) bỏ quote ngoài; (22) script directory vs current directory; (23) không; (24) dịch vị trí tham số; (25) space và metacharacters; (26) ba ký tự đầu theo cách CMD cắt chuỗi; (27) không; (28) delayed lúc chạy thay vì block parse; (29) doubled percent `%%` theo ngữ cảnh batch; (30) modulo cũng dùng phần trăm; (31) escape theo ngữ cảnh, không có escape universal; (32) parse lại dữ liệu; (33) tạo environment variable cùng tên; (34) không, kiểm tra >= 1; (35) expand trước khi command chạy; (36) không; (37) không; (38) PowerShell; (39) shell con parse thêm một tầng; (40) full path, permission, trusted directory/policy; (41) cô lập và khôi phục environment; (42) scope, quyền, ownership, ký tự đặc biệt, target chính xác.

## 63. Tổng kết: bản đồ giải thích mọi dấu phần trăm trong CMD

| Nhìn thấy | Hãy tự hỏi |
|---|---|
| `%NAME%` | Biến environment nào, đã được định nghĩa và được mở rộng lúc nào? |
| `%1`/`%2`/`%*` | Đối số batch được truyền ra sao, còn giữ ranh giới nào? |
| `%~dp0`/`%~nx1` | Đây là modifier path của batch argument nào? |
| `%A`/`%%A` | Đang ở prompt hay file batch? FOR variable nào? |
| `%%~fA` | Đây là FOR variable với path modifier, file có thực tồn tại không? |
| `%TEXT:~0,3%` | Substring được tính từ giá trị lúc parse nào? |
| `%TEXT:old=new%` | Đây là literal replacement, không phải regex |
| `%%` | Đang biểu diễn dấu phần trăm literal ở source batch hay ở ngữ cảnh khác? |
| `!TEXT!` | Delayed expansion đang bật không, dữ liệu literal `!` có an toàn không? |
| `%ERRORLEVEL%` | Đã bị expand sớm, bị shadow hay bị lệnh khác đổi status không? |

**Điểm cốt lõi:** CMD có nhiều họ cú pháp cùng sử dụng `%`. Tên environment được bao bởi hai dấu phần trăm; tham số batch dùng `%0`–`%9`, `%*`; FOR variables có một dấu `%` ở prompt và hai dấu `%%` trong batch. Tại các khối `(...)`, percent references thường được expand **trước** khi code trong block chạy, nên cần hiểu *delayed expansion* hoặc thay cấu trúc lệnh để không sử dụng giá trị cũ.

Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, hãy luôn tách ba điều: **ai parse câu lệnh**, **giá trị được mở rộng khi nào**, và **giá trị đi tới process/command nào**. Tách dữ liệu khỏi command text, kiểm soát environment scope và biết ranh giới giữa CMD, PowerShell và native executable sẽ giúp batch script dễ hiểu, kiểm thử được và ít gây tác dụng phụ ngoài ý muốn.
