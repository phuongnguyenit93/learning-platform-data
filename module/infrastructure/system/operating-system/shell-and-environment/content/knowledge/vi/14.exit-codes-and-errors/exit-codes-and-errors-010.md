# ERRORLEVEL trong CMD và batch

> **Chương:** Mã thoát và lỗi
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một tác vụ tự động trên Windows chạy chương trình sao lưu, kiểm tra file log rồi chuyển sang bước tiếp theo. Trên màn hình có thể xuất hiện nhiều dòng báo cáo, nhưng câu hỏi quan trọng đối với script `.bat` hoặc `.cmd` là: **Chương trình vừa chạy trả mã gì, và mã đó có nghĩa gì?**

Trong **Command Prompt (CMD)**, trạng thái này thường được gọi là **`ERRORLEVEL`**. Nó liên quan tới mã kết thúc của chương trình trước đó, nhưng cách sử dụng có hai hình thức rất dễ nhầm:

- `if errorlevel N` là **phép kiểm tra ngưỡng**: đúng khi mã trạng thái hiện tại **lớn hơn hoặc bằng `N`**.
- `%ERRORLEVEL%` là **cách mở rộng một giá trị** trong CMD khi command extensions hoạt động, thường phản ánh mã hiện tại nếu không có biến môi trường cùng tên che khuất nó.

Hai cách trên không đồng nhất. Ngoài ra, CMD có quy tắc **mở rộng biến trước khi chạy cả khối lệnh trong dấu ngoặc**, khiến `echo %ERRORLEVEL%` bên trong `(...)` có thể in ra **giá trị cũ**. Bài này giải thích các quy tắc đó, cách dùng `exit /b`, `call`, `setlocal`, `&&`, `||`, pipeline và những công cụ như `findstr` và `robocopy` để thiết kế batch script có mã thoát chính xác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `ERRORLEVEL` trong CMD, phân biệt **mã thoát thực** với nội dung stdout/stderr.
2. Dự đoán đúng điều kiện `if errorlevel N` và sử dụng các ngưỡng **theo thứ tự giảm dần** khi phân loại lỗi.
3. Đọc và lưu `%ERRORLEVEL%` đúng chỗ, tránh làm mất mã cần kiểm tra.
4. Hiểu khác biệt giữa **dynamic value** `%ERRORLEVEL%` và biến môi trường được đặt tên `ERRORLEVEL`.
5. Giải thích lỗi **mở rộng `%...%` quá sớm** trong khối `(...)` và dùng `!ERRORLEVEL!` với delayed expansion khi phù hợp.
6. Sử dụng `exit /b N`, `call :label`, `call child.cmd`, `cmd /c` để truyền mã thoát giữa các script.
7. Nhận biết tác động của `setlocal`/`endlocal` tới môi trường và mã trạng thái.
8. Dùng `&`, `&&`, `||`, `if`, chuyển hướng stdout/stderr và pipeline mà không che lỗi ngoài ý muốn.
9. Diễn giải mã thoát theo hợp đồng **từng công cụ**, đặc biệt `findstr`, `fc` và `robocopy`.
10. Phân biệt `ERRORLEVEL` của CMD với `$?` trong Bash/POSIX và `$LASTEXITCODE` trong PowerShell.
11. Xây dựng, kiểm thử và bàn giao một batch script có điều kiện thành công/thất bại rõ ràng.

## 2. Mã thoát là gì và khác gì với thông báo lỗi?

Một tiến trình Windows có thể viết dữ liệu lên các luồng chuẩn rồi kết thúc với **mã trạng thái** do chương trình quyết định. CMD lưu trạng thái điều khiển cho lệnh được thực thi để những lệnh sau xét điều kiện.

```mermaid
flowchart LR
    A["CMD gọi chương trình"] --> B["Tiến trình"]
    B --> C["stdout: dữ liệu"]
    B --> D["stderr: chẩn đoán"]
    B --> E["Mã kết thúc"]
    E --> F["ERRORLEVEL trong CMD"]
    F --> G["if / && / || / script cha"]
```

| Thông tin | Chức năng | Có tự quyết định thành công không? |
| --- | --- | --- |
| **stdout** | In kết quả, danh sách tệp, văn bản hoặc dữ liệu máy đọc. | **Không.** Có dữ liệu không có nghĩa lệnh thành công. |
| **stderr** | In lỗi, cảnh báo hoặc thông tin chẩn đoán. | **Không.** Có cảnh báo vẫn có thể thành công. |
| **Mã kết thúc** | Báo trạng thái cho CMD/tiến trình gọi. | **Có**, theo quy ước riêng của chương trình. |

Quy ước phổ biến của chương trình dòng lệnh là:

- **`0`**: thành công.
- **Khác `0`**: thất bại hoặc kết quả đặc biệt cần được giải thích theo tài liệu chương trình.

Không suy ra rằng mọi chương trình trả `1` khi thất bại và `0` trong mọi trường hợp còn lại. Ví dụ `findstr` có mã “không khớp”, còn `robocopy` có thể trả `1` khi **đã sao chép tệp thành công**. Chính vì thế, `ERRORLEVEL` là một **giao thức trạng thái**, không chỉ một cờ lỗi Boolean.

## 3. Một phép thử tối thiểu: tạo mã kết thúc 0, 7 và 12

Để thử mà **không đóng phiên CMD tương tác**, hãy cho một tiến trình CMD **con** kết thúc bằng mã do bạn chọn:

```bat
@echo off

cmd /d /c exit /b 0
echo Status after success: %ERRORLEVEL%

cmd /d /c exit /b 7
echo Status after failure: %ERRORLEVEL%

cmd /d /c exit /b 12
echo Status after another failure: %ERRORLEVEL%
```

Lưu thành `basic-errorlevel.cmd` rồi chạy:

```cmd
cmd /d /c basic-errorlevel.cmd
```

Đầu ra dự kiến trên CMD thông thường, khi không có biến môi trường `ERRORLEVEL` tự đặt làm che giá trị động:

```text
Status after success: 0
Status after failure: 7
Status after another failure: 12
```

Giải thích:

- `cmd /c` chạy chuỗi lệnh và kết thúc **CMD con** sau đó.
- `/d` bỏ việc chạy các thiết lập AutoRun của CMD cho phiên con; giúp thí nghiệm dễ tái lập hơn.
- `exit /b N` trong CMD con đặt mã trạng thái mong muốn.
- CMD cha quan sát mã của tiến trình con vừa hoàn tất.

**Không gõ trực tiếp `exit N` trong terminal chính để thử:** không có `/b`, `exit` có thể đóng phiên command interpreter mà bạn đang dùng. Trong một batch file, `exit /b N` là công cụ thích hợp để trả mã về cho bên gọi mà không cố tình đóng cả phiên CMD tương tác.

## 4. `if errorlevel N` nghĩa là **lớn hơn hoặc bằng N**

Đây là quy tắc quan trọng nhất khi đọc batch script:

```cmd
if errorlevel 5 echo Status at least five
```

Điều kiện đúng nếu **mã hiện tại ≥ 5**, không phải chỉ khi mã đúng bằng `5`.

Ví dụ:

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 1 echo At least 1
if errorlevel 5 echo At least 5
if errorlevel 7 echo At least 7
if errorlevel 8 echo At least 8
```

Ba dòng đầu điều kiện sẽ in thông báo; dòng `if errorlevel 8` không in vì mã là `7`.

| Mã hiện tại | `if errorlevel 1` | `if errorlevel 5` | `if errorlevel 8` |
| ---: | :---: | :---: | :---: |
| `0` | Sai | Sai | Sai |
| `1` | Đúng | Sai | Sai |
| `5` | Đúng | Đúng | Sai |
| `7` | Đúng | Đúng | Sai |
| `8` | Đúng | Đúng | Đúng |
| `12` | Đúng | Đúng | Đúng |

### `if not errorlevel N` nghĩa là gì?

Nó phủ định phép kiểm tra ngưỡng:

```cmd
if not errorlevel 1 echo Status below 1
```

Điều này có nghĩa mã **nhỏ hơn `1`**, không phải một phép so sánh số học “bằng `0`” trong mọi trường hợp. Với chương trình chỉ trả mã không âm, nó thường được dùng để nhận diện `0`; nhưng nếu một tiến trình trả mã âm theo cách CMD quan sát được, quy tắc `not errorlevel 1` cần được hiểu là **so sánh ngưỡng**, không phải toán tử bằng.

**Tài liệu Microsoft Learn:** [IF — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if) xác nhận `if errorlevel number` đúng khi mã được trả về **lớn hơn hoặc bằng** số đó.

## 5. Phân loại nhiều mã bằng cách kiểm tra ngưỡng giảm dần

Giả sử một ứng dụng tự quy định:

- `0`: thành công.
- `1`–`3`: cảnh báo hoặc kết quả phụ.
- `4`–`7`: lỗi xử lý cần điều tra.
- `8` trở lên: lỗi nghiêm trọng.

**Nếu dùng `if errorlevel`, phải kiểm tra ngưỡng cao trước:**

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 8 (
    echo Severe failure
) else if errorlevel 4 (
    echo Processing failure
) else if errorlevel 1 (
    echo Warning or special condition
) else (
    echo Success
)
```

Với mã `7`, kết quả là `Processing failure`. Nếu kiểm tra `if errorlevel 1` **trước**, nó đã đúng đối với mọi mã `1`, `4`, `7`, `8`..., khiến các nhánh phân loại cao hơn không bao giờ tới lượt.

Cú pháp `) else (` cần nằm đúng chỗ theo cách parser CMD xử lý nhóm lệnh. Không tách `else` thành một câu lệnh độc lập nếu muốn giữ quan hệ với `if`.

### Phân loại chính xác một mã cụ thể

Khi cần kiểm tra **đúng bằng** `7` thay vì `≥7`, hãy chụp giá trị thành biến riêng rồi so sánh:

```bat
@echo off

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if "%rc%"=="7" (
    echo Exactly seven
) else (
    echo Another result
)
```

Mẫu `set "rc=..."` giảm rủi ro có dấu cách ngoài ý muốn trong giá trị gán. Tốt nhất **chụp status ngay sau chương trình cần kiểm tra** rồi mới thực hiện logging hoặc những lệnh khác.

## 6. `%ERRORLEVEL%` là phép mở rộng, không phải cú pháp `if errorlevel`

Trong CMD với **command extensions** đang bật, khi không tồn tại biến môi trường thực có tên `ERRORLEVEL`, phép mở rộng:

```cmd
echo %ERRORLEVEL%
```

có thể lấy **giá trị trạng thái động** mà CMD đang theo dõi. Đây là cách thường dùng để **in, lưu hoặc so sánh** mã.

Trong khi đó:

```cmd
if errorlevel 7 echo At least seven
```

là **cú pháp điều kiện chuyên biệt** kiểm tra mã trạng thái, không đòi hỏi phải mở rộng `%ERRORLEVEL%`.

Hai cách này **không thể thay thế máy móc**:

| Cú pháp | Chức năng | Lưu ý |
| --- | --- | --- |
| `if errorlevel 7 ...` | Kiểm tra mã hiện tại **≥ 7**. | Không phải so sánh bằng. |
| `echo %ERRORLEVEL%` | Mở rộng giá trị cho việc hiển thị. | Phụ thuộc quy tắc expansion và biến môi trường cùng tên. |
| `set "rc=%ERRORLEVEL%"` | Chụp mã dưới dạng chuỗi vào biến `rc`. | Làm ngay sau lệnh cần kiểm tra và ngoài khối ngoặc khi thích hợp. |
| `if "%rc%"=="7" ...` | So sánh **giá trị đã lưu** với chuỗi `7`. | Hữu ích khi nhiều lệnh khác đã chạy sau đó. |
| `if %rc% GEQ 8 ...` | So sánh số học bằng toán tử `GEQ` khi extensions bật và `rc` hợp lệ. | Phải bảo đảm giá trị là số và không rỗng. |

### Đừng tự tạo biến tên `ERRORLEVEL`

Một điểm ít được chú ý: `%ERRORLEVEL%` có thể bị **biến môi trường thực cùng tên** che khuất.

Ví dụ chỉ để minh họa trong một batch script có phạm vi `setlocal`:

```bat
@echo off
setlocal EnableExtensions

set "ERRORLEVEL=custom-text"
cmd /d /c exit /b 7

echo Expanded value: %ERRORLEVEL%
if errorlevel 7 echo Numeric condition still checks the process status

endlocal
```

Khi một biến môi trường thực tên `ERRORLEVEL` được định nghĩa, `%ERRORLEVEL%` có thể in `custom-text` thay vì mã trạng thái. Trong khi đó, cú pháp điều kiện `if errorlevel 7` vẫn kiểm tra trạng thái theo ngữ nghĩa của CMD.

**Quy tắc:** Đừng dùng `set ERRORLEVEL=...` để “giả lập” mã thoát. Muốn lệnh/batch báo mã rõ ràng, dùng `exit /b N`, hoặc gọi tiến trình trả mã đó rồi chụp `%ERRORLEVEL%`. Đặt tên riêng như `rc`, `result_code`, `copy_status` cho biến lưu kết quả.

## 7. Lưu mã ngay sau lệnh có thể thất bại

Đối với script dài, mã thoát không phải “lịch sử lỗi” được giữ mãi. Nhiều lệnh tiếp theo có thể thay đổi trạng thái, hoặc không thay đổi theo cách bạn đoán.

Mẫu nên dùng:

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

echo Child returned %rc%

if "%rc%"=="0" (
    echo Success
) else (
    echo Failed with code %rc%
)

endlocal & exit /b %rc%
```

Ở dòng cuối, `%rc%` được mở rộng trước khi `endlocal` bỏ phạm vi biến cục bộ, nhờ đó mã đã lưu vẫn có thể được trả về qua `exit /b`. Trong script thực tế, `endlocal & exit /b %rc%` nên đặt **ngoài** một khối ngoặc nhiều dòng nếu bạn đang dựa vào kiểu expansion `%...%`.

### Tại sao không dùng `echo` rồi mới xem status?

```bat
some-program.exe
echo Logging something
echo Status is %ERRORLEVEL%
```

Đoạn trên không chứng minh mã cuối là của `some-program.exe`: một lệnh khác đã được thực thi xen vào. Một số builtin như `echo` có thể không tự reset mọi trạng thái lỗi, nhưng **dựa vào điều đó là thiết kế dễ hỏng**. Hãy chụp trước, ghi log sau.

### `set "rc=%ERRORLEVEL%"` có thay đổi chính `ERRORLEVEL` không?

Mục tiêu của dòng này là **lưu giá trị vào biến `rc`**, không phải dùng lệnh `set` như một cách đặt mã thoát. Đừng diễn giải status của lệnh `set` sau đó như status của chương trình trước. Khi đã chụp `rc`, mọi kiểm tra nên dựa trên **biến `rc`** hoặc trả lại qua `exit /b %rc%`.

## 8. Khối `(...)`: vì sao `%ERRORLEVEL%` có thể là giá trị **cũ**

CMD thường đọc và mở rộng các biến dạng `%NAME%` khi **phân tích cả khối lệnh có ngoặc**, trước khi thực thi từng lệnh bên trong. Đây là nguồn gốc của một lỗi batch rất phổ biến.

Ví dụ:

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 0

(
    cmd /d /c exit /b 7
    echo Inside block: %ERRORLEVEL%
)

echo After block: %ERRORLEVEL%
endlocal
```

Trong một CMD thông thường:

```text
Inside block: 0
After block: 7
```

Tại sao?

1. Trước khối `(...)`, trạng thái là `0`.
2. CMD phân tích toàn khối và thay `%ERRORLEVEL%` bằng giá trị **lúc bắt đầu phân tích khối**.
3. CMD con bên trong khối trả mã `7`.
4. Dòng `echo Inside block: %ERRORLEVEL%` đã bị thay văn bản trước đó thành `echo Inside block: 0`.
5. Sau khi khối hoàn tất, câu lệnh `echo After block: %ERRORLEVEL%` được phân tích ở một thời điểm mới và có thể thấy mã `7`.

**Quy tắc áp dụng cho cả `%rc%`** nếu nó được gán và sử dụng bên trong cùng khối:

```bat
(
    cmd /d /c exit /b 7
    set "rc=%ERRORLEVEL%"
    echo Saved: %rc%
)
```

Với percent expansion thông thường, cả `%ERRORLEVEL%` và `%rc%` có thể được mở rộng **trước khi những lệnh trong khối chạy**, khiến `rc` nhận giá trị cũ và dòng `echo` in thông tin sai.

### Đây không phải race condition

Đó là **quy tắc parse/expand của CMD**, không phải vì chương trình con chạy quá nhanh hay quá chậm. Thêm `timeout` hoặc `ping` để “đợi cho biến cập nhật” sẽ không giải quyết căn nguyên. Cần sửa **cách mở rộng biến** hoặc tổ chức lại khối lệnh.

## 9. Delayed expansion với `!ERRORLEVEL!`

CMD có cơ chế **delayed environment variable expansion**: khi bật, cú pháp `!NAME!` được mở rộng gần thời điểm từng lệnh thực thi thay vì mở rộng `%NAME%` cho cả khối.

Ví dụ:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

cmd /d /c exit /b 0

(
    cmd /d /c exit /b 7
    set "rc=!ERRORLEVEL!"
    echo Captured inside block: !rc!
)

endlocal & exit /b %rc%
```

Kết quả dự kiến:

```text
Captured inside block: 7
```

`!ERRORLEVEL!` đọc trạng thái sau khi tiến trình con đã kết thúc; `!rc!` đọc biến vừa được gán trong khối. Dòng cuối nằm **ngoài khối**, nên `%rc%` được mở rộng trước `endlocal` đúng lúc.

### `setlocal` cũng tác động tới `ERRORLEVEL`

Theo tài liệu Microsoft, `setlocal EnableDelayedExpansion` hoặc các tùy chọn `EnableExtensions`, `DisableExtensions`... đặt trạng thái thành **`0`** khi thiết lập thành công; `setlocal` **không có tham số** đặt trạng thái thành **`1`**. Vì vậy, **đừng chạy `setlocal` giữa lệnh cần kiểm tra và bước chụp mã** nếu bạn muốn giữ nguyên trạng thái lệnh đó.

```bat
@echo off

cmd /d /c exit /b 7
setlocal EnableDelayedExpansion
echo Code now: !ERRORLEVEL!
endlocal
```

Giá trị quan sát ở dòng `echo` không còn được bảo đảm là `7`, vì `setlocal` vừa tự thay đổi trạng thái. Nên bật `setlocal` ở **đầu batch** rồi thực hiện tác vụ sau.

### Rủi ro của dấu `!` trong dữ liệu

Delayed expansion có thể diễn giải hoặc làm biến đổi những chuỗi dữ liệu chứa **dấu chấm than `!`**, đặc biệt khi đọc biến, đường dẫn hay dòng văn bản trong các khối lặp. Vì vậy **không bật delayed expansion một cách mù quáng** cho script xử lý dữ liệu người dùng bất kỳ.

Khi chỉ cần kiểm tra status, có thể dùng `if errorlevel N` ngay sau lệnh trong khối, hoặc đặt phần chụp mã **bên ngoài** khối, thay vì đưa mọi dữ liệu qua `!NAME!`. Nếu thực sự phải dùng delayed expansion với dữ liệu chứa `!`, cần thiết kế rõ thời điểm bật/tắt và kiểm thử các trường hợp biên.

## 10. Các toán tử so sánh của `if`

Khi CMD bật command extensions, `if` hỗ trợ các toán tử so sánh:

| Toán tử | Ý nghĩa |
| --- | --- |
| `EQU` | Bằng (`==` ở mức ý nghĩa so sánh). |
| `NEQ` | Khác. |
| `LSS` | Nhỏ hơn. |
| `LEQ` | Nhỏ hơn hoặc bằng. |
| `GTR` | Lớn hơn. |
| `GEQ` | Lớn hơn hoặc bằng. |

Ví dụ phân loại bằng mã **đã lưu**:

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if %rc% GEQ 8 (
    echo Severe failure
) else if %rc% GEQ 4 (
    echo Processing failure
) else if %rc% GEQ 1 (
    echo Warning or special condition
) else (
    echo Success
)

endlocal & exit /b %rc%
```

Ở đây `rc` được tạo từ một tiến trình con đã biết và chứa số hợp lệ. **Không** đem một chuỗi tùy ý do người dùng nhập đặt trực tiếp vào chỗ `%rc%` trong biểu thức `if %rc% GEQ 8`: dữ liệu chưa xác thực có thể làm hỏng cú pháp CMD hoặc thay đổi cách câu lệnh được phân tích.

### So sánh `if errorlevel 8` với `if %rc% GEQ 8`

- `if errorlevel 8`: kiểm tra trạng thái hiện tại, không phải biến văn bản riêng.
- `if %rc% GEQ 8`: kiểm tra giá trị lưu trong `rc` khi được mở rộng thành biểu thức số hợp lệ.
- Nếu nhiều lệnh đã chạy sau khi chụp mã, `rc` có thể vẫn là `7` trong khi `if errorlevel` phản ánh trạng thái khác.
- Nếu đặt lệnh trong một khối `(...)`, `%rc%` có thể bị mở rộng sớm; xem mục 8–9.

## 11. `exit /b N`, `exit N` và `goto :eof`

Trong batch script, `exit /b N` là cách thông dụng để **kết thúc batch context hiện tại** và trả mã cho nơi gọi.

```bat
@echo off

if "%~1"=="" (
    echo Missing required argument 1>&2
    exit /b 2
)

echo Received: %~1
exit /b 0
```

- `exit /b 2`: kết thúc batch hiện tại với mã `2`, thường là lỗi tham số theo hợp đồng riêng.
- `exit /b 0`: kết thúc thành công.
- `exit N` không có `/b` có thể đóng **cả tiến trình CMD** đang chạy. Đây là hành vi khác và không nên dùng để trả mã ở mọi script con nếu cần giữ phiên gọi.

### `goto :eof` có thay cho `exit /b N` được không?

`goto :eof` là một cách rời khỏi batch hoặc subroutine khi command extensions hoạt động, nhưng nó **không biểu đạt một mã thoát tường minh** giống `exit /b N`.

```bat
goto :eof
```

Nếu cần bảo đảm “lỗi tham số trả `2`” hay “công cụ con trả `7` thì wrapper phải trả `7`”, dùng `exit /b 2` hoặc `exit /b %rc%` để ý định có thể kiểm tra rõ ràng.

### Quy tắc tránh mất mã

Đừng kết thúc một batch bằng một câu lệnh `echo` hoặc `setlocal` rồi chỉ tin rằng trạng thái lúc kết thúc sẽ tự là của tác vụ quan trọng nhất. Hãy **lưu `rc`, xử lý lỗi, cuối cùng dùng `exit /b %rc%`**.

## 12. `call` và subroutine: truyền mã thoát giữa các lớp batch

Trong CMD, việc gọi một `.bat` hoặc `.cmd` **từ bên trong batch khác** cần lưu ý cơ chế điều khiển:

```bat
call child.cmd
```

`call` chạy batch con và **quay lại dòng sau** trong batch cha. Nếu batch cha chạy trực tiếp một batch khác **không qua `call`**, việc điều khiển có thể được chuyển hẳn sang batch mới thay vì quay về đoạn còn lại của script cha.

Ví dụ `parent.cmd`:

```bat
@echo off
setlocal EnableExtensions

call child.cmd
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Child succeeded
) else (
    echo Child failed with code %rc% 1>&2
)

endlocal & exit /b %rc%
```

Ví dụ `child.cmd`:

```bat
@echo off
rem Chi minh hoa, khong thay doi he thong.
echo Doing work
exit /b 7
```

Khi chạy `parent.cmd` từ một CMD khác, batch cha nhận mã `7`, in thông báo và trả lại `7` cho bên gọi. Mỗi file là **một đoạn ví dụ**; bài học này không tự tạo thêm file trên máy.

### Subroutine trong cùng một file với `call :label`

Bạn không nhất thiết phải tạo batch con khác. `call :label` gọi một nhãn trong cùng script:

```bat
@echo off
setlocal EnableExtensions

call :check
set "rc=%ERRORLEVEL%"

echo Subroutine status=%rc%
endlocal & exit /b %rc%

:check
cmd /d /c exit /b 5
exit /b %ERRORLEVEL%
```

Mẫu này dùng `exit /b` để **trở về từ subroutine** với mã `5` rồi cho script chính trả mã đó ra ngoài.

**Lưu ý:** Sau khi dùng `call :label`, đừng để luồng thực thi ở phần chính **rơi xuống nhãn subroutine** không có điểm kết thúc rõ ràng. Đặt `exit /b` hoặc `goto :eof` ở lối ra phù hợp.

## 13. `cmd /c` và `cmd /k`: phạm vi tiến trình quan trọng

Có hai tùy chọn phổ biến:

| Cách gọi | Ý nghĩa |
| --- | --- |
| `cmd /c command` | Mở CMD thực thi lệnh rồi **kết thúc**; bên gọi có thể quan sát mã thoát. |
| `cmd /k command` | Mở CMD thực thi lệnh rồi **giữ CMD mở**; không phù hợp khi tác vụ tự động cần tiến trình con kết thúc đúng lúc. |
| `cmd /d /c command` | Giống `/c` nhưng tắt AutoRun của CMD cho phiên con. |
| `cmd /v:on /c command` | Bật delayed expansion cho phiên CMD con; cần hiểu dữ liệu chứa `!`. |

Ví dụ:

```cmd
cmd /d /c exit /b 7
```

Sau khi CMD con kết thúc, bên gọi có thể kiểm tra trạng thái. Nếu từ PowerShell muốn nhận mã số native, dùng `$LASTEXITCODE` sau khi gọi `cmd.exe`:

```powershell
& cmd.exe /d /c "exit /b 7"
$code = $LASTEXITCODE
Write-Output "CMD exit code: $code"
```

Lưu ý: Cú pháp truyền chuỗi qua `/c` có quy tắc quote của CMD riêng, đặc biệt khi có dấu `&`, `|`, `(`, `)`, dấu nháy hoặc đường dẫn chứa khoảng trắng. Với thao tác quan trọng, **tránh ghép dữ liệu tùy ý thành chuỗi lệnh** cho `cmd /c`; ưu tiên gọi chương trình với đối số được kiểm soát hoặc dùng script được thiết kế sẵn.

## 14. `setlocal`/`endlocal`: phạm vi biến và ảnh hưởng tới mã thoát

`setlocal` tạo một phạm vi môi trường cục bộ trong batch; `endlocal` khôi phục phạm vi môi trường trước đó. Nó hữu ích khi script tạm đổi `PATH`, thêm biến phụ hoặc bật/tắt delayed expansion.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LOCAL_NOTE=demo"
echo Working inside local environment

endlocal
```

Nhưng `setlocal` **cũng có exit status riêng**:

- `setlocal` **không có tùy chọn** đặt `ERRORLEVEL` thành `1`.
- `setlocal` có tham số như `EnableExtensions`, `DisableExtensions`, `EnableDelayedExpansion` hoặc `DisableDelayedExpansion` đặt `ERRORLEVEL` thành `0`.

Đây là hành vi được nêu trong [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal).

### Bẫy phổ biến: `setlocal` trước khi chụp lỗi

```bat
cmd /d /c exit /b 7

setlocal EnableExtensions
echo Status now: %ERRORLEVEL%
endlocal
```

Khi các tùy chọn được áp dụng, mã cũ có thể đã bị `setlocal` thay đổi. Đoạn trên **không phải cách giữ mã `7`**.

### Mẫu bảo toàn trạng thái qua `endlocal`

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

rem Co the log hoac don dep trong pham vi local.
echo Operation status: %rc%

endlocal & exit /b %rc%
```

`%rc%` được mở rộng **trước** khi `endlocal` loại bỏ biến local, còn `exit /b` trả mã đã chụp ra caller.

Trong môi trường phức tạp, đặc biệt khi nằm trong dấu ngoặc nhiều dòng hoặc có delayed expansion, phải xem **thời điểm mở rộng biến** chứ không chỉ sao chép mẫu trên mà không thử nghiệm.

## 15. `&`, `&&` và `||`: ba cách nối lệnh khác nhau

CMD hỗ trợ các toán tử kết nối lệnh quen thuộc:

| Toán tử | Điều kiện chạy lệnh bên phải |
| --- | --- |
| `A & B` | Chạy `B` **bất kể trạng thái** của `A`. |
| `A && B` | Chỉ chạy `B` nếu `A` **thành công**. |
| `A || B` | Chỉ chạy `B` nếu `A` **thất bại**. |

Ví dụ an toàn:

```cmd
cmd /d /c exit /b 0 && echo First succeeded
cmd /d /c exit /b 7 || echo First failed
cmd /d /c exit /b 7 & echo Always runs
```

Dòng cuối vẫn in `Always runs`, dù lệnh đầu trả `7`.

### `A && B || C` không phải `if–else` tuyệt đối

Giống nhiều shell khác, cấu trúc:

```cmd
A && B || C
```

không hoàn toàn tương đương “nếu A thành công thì B, ngược lại C”. Nếu **A thành công nhưng B thất bại**, `C` vẫn có thể chạy. Khi cần xử lý mã lỗi cụ thể, hãy chụp mã rồi viết các nhánh `if` dễ đọc và kiểm thử được.

### Nối lệnh không thay thế biến lưu mã

Sau một chuỗi `A & B`, trạng thái quan sát được có thể phản ánh các bước cuối cùng chứ không giữ nguyên mã của A. Nếu A quan trọng, hãy lưu status của A trước khi thực thi B:

```bat
A
set "rc=%ERRORLEVEL%"
B
if not "%rc%"=="0" echo A failed earlier
```

`A` và `B` là ký hiệu minh họa. Trong script thực tế, chúng là lệnh cụ thể và có thể làm thay đổi `ERRORLEVEL`.

## 16. Pipeline `|` trong CMD và nguy cơ che lỗi

CMD có toán tử `|` nối đầu ra của một lệnh tới đầu vào của lệnh khác. Tuy nhiên, **không giả định rằng `ERRORLEVEL` sau pipeline cho biết mã thoát của từng lệnh bên trái**.

Ví dụ:

```cmd
cmd /d /c exit /b 7 | more
echo Pipeline status: %ERRORLEVEL%
```

Nếu `more` hoàn thành thành công khi đọc dữ liệu rỗng, status có thể phản ánh thành công ở phía cuối, mặc dù CMD bên trái đã trả `7`. Một số chi tiết của pipeline CMD phụ thuộc cách lệnh con/builtin được khởi chạy, nên cách đáng tin cậy là **không dùng status chung của pipeline để suy ra lỗi mọi bước**.

### Nguyên tắc viết script

- Nếu bước đầu quan trọng, chạy nó **tách riêng**, chụp `%ERRORLEVEL%`, kiểm tra rồi mới chuyển dữ liệu cho bước kế tiếp.
- Nếu cần kết quả trung gian, dùng **tệp tạm ở thư mục được kiểm soát**, kiểm tra status, rồi chuyển tiếp; quản lý cleanup và mã lỗi cẩn thận.
- Với công việc phức tạp cần quan sát status của nhiều tiến trình trong pipeline, cân nhắc công cụ điều phối hoặc ngôn ngữ scripting có cơ chế trả kết quả rõ ràng hơn.
- Đừng mang nguyên `set -o pipefail` hay `${PIPESTATUS[@]}` của Bash sang CMD; CMD **không** cung cấp cùng cú pháp đó.

Đây là một trong những điểm phân biệt quan trọng giữa “một pipeline **cho ra dữ liệu đúng trông có vẻ hợp lý**” và “một pipeline có thể **chứng minh mọi bước đã chạy thành công**”.

## 17. `for /f` thu thập output, không phải cơ chế thu mã lỗi đầy đủ

Trong batch, `for /f` có thể đọc dòng văn bản từ tệp hoặc stdout của một lệnh:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for /f "delims=" %%L in ('ver') do (
    echo Line from command: %%L
)

endlocal
```

`%%L` là biến vòng lặp khi đặt trong **batch file**; nếu gõ trực tiếp tại prompt CMD, cú pháp thường dùng `%L`. Lệnh `ver` chỉ minh họa nguồn text đơn giản.

**Cẩn trọng:** `for /f` là công cụ parse **văn bản theo dòng**, có thể bỏ dòng trống, xử lý delimiter/encoding theo các quy tắc riêng và không tự đem mã thoát chính xác của lệnh bên trong đến caller để bạn xử lý dễ dàng. Không dùng `for /f` như một giải pháp “vừa lấy stdout vừa biết chắc exit code của tiến trình con”.

Khi trạng thái lỗi là yêu cầu quan trọng, nên để lệnh gốc chạy **trực tiếp**, chụp `%ERRORLEVEL%`, rồi mới phân tích tệp stdout kết quả nếu có.

## 18. Chương trình trả mã 126/127 của Unix không phải bảng mã CMD

Một số tài liệu Bash/POSIX nhắc:

- `126`: tìm thấy lệnh nhưng không thể thực thi.
- `127`: không tìm thấy lệnh.

Đây là quy ước **của shell kiểu Unix**, không phải bảng mã bắt buộc cho CMD. Trên Windows, khi CMD không nhận ra một lệnh, người dùng thường gặp thông báo kiểu “not recognized” và có thể thấy mã như `9009` trong một số tình huống, nhưng **không lấy `9009` làm mã chuẩn cho mọi trường hợp không tìm thấy chương trình**.

Nếu script cần xác minh một chương trình nằm trên `PATH`, có thể kiểm tra trước:

```bat
@echo off
setlocal EnableExtensions

where.exe git.exe >nul 2>nul
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    echo Git executable was not found on PATH 1>&2
    endlocal & exit /b 3
)

echo A matching executable path was found.
endlocal & exit /b 0
```

`where.exe` giúp tìm theo `PATH`, nhưng tìm thấy đường dẫn **không bảo đảm** chương trình chạy thành công hoặc đúng phiên bản. Cần gọi chương trình thật, xử lý mã thoát và xác minh đầu ra của nó khi tác vụ yêu cầu.

### Không nhầm `where.exe` với `Where-Object`

Trong PowerShell, `where` có thể là alias của `Where-Object`, khác `where.exe` của Windows. Khi muốn kiểm tra đường dẫn lệnh native trên Windows, gọi rõ `where.exe` hoặc dùng `Get-Command` theo cú pháp PowerShell.

## 19. `findstr`: khớp, không khớp và lỗi

`findstr` là công cụ tìm chuỗi trong CMD. Nó dùng mã trả về để thể hiện những trạng thái khác nhau:

| Mã `findstr` thường gặp | Ý nghĩa |
| --- | --- |
| `0` | Có dòng khớp. |
| `1` | Không có dòng khớp. |
| `2` | Có lỗi trong quá trình gọi/đọc hoặc cú pháp. |

Ví dụ dùng chuỗi literal:

```bat
@echo off
setlocal EnableExtensions

findstr /L /C:"ERROR" "C:\Logs\example.log"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Found ERROR in the log.
) else if "%rc%"=="1" (
    echo No matching line.
) else (
    echo Could not complete search; code=%rc% 1>&2
)

endlocal & exit /b %rc%
```

Đường dẫn `C:\Logs\example.log` là **ví dụ**; không giả định tệp có sẵn trên máy. Các tùy chọn:

- `/L`: hiểu mẫu là **literal**, không phải regex.
- `/C:"ERROR"`: chỉ định một chuỗi tìm hoàn chỉnh, kể cả khi có dấu cách.
- Tên tệp được quote để tránh bị tách ở dấu cách.

### Tùy nghiệp vụ, “không khớp” có thể là thành công

Nếu bạn đang xây bước CI “log **không được** chứa ERROR”, thì:

- `findstr` trả `0` (đã thấy ERROR) → **bước kiểm tra phải thất bại**.
- `findstr` trả `1` (không thấy ERROR) → **bước kiểm tra thành công**.
- `findstr` trả `2` (không kiểm tra được) → **bước kiểm tra thất bại**, không được báo pass.

Như vậy, **mã của công cụ** và **mã của script điều phối** có thể được ánh xạ khác nhau theo yêu cầu. Không dùng `if errorlevel 1` để coi cả `1` và `2` là “không khớp”.

## 20. `fc`: dữ liệu khác nhau không phải lỗi khởi chạy

`fc` (*File Compare*) được dùng để so sánh hai tệp. Các trạng thái thường gặp:

| Mã `fc` | Ý nghĩa phổ biến |
| --- | --- |
| `0` | Hai tệp giống nhau theo chế độ so sánh đã chọn. |
| `1` | Hai tệp khác nhau. |
| `2` | Có lỗi so sánh, ví dụ không thể mở một tệp. |

Ví dụ:

```bat
@echo off

fc /b "C:\Data\left.bin" "C:\Data\right.bin"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Files are identical.
) else if "%rc%"=="1" (
    echo Files differ.
) else (
    echo Comparison could not be completed. 1>&2
)
```

Các đường dẫn ở đây là ví dụ, không phải tệp đã được tạo. `fc /b` so sánh byte; với những lựa chọn khác của `fc`, quy tắc so sánh text có thể khác.

“Khác nhau” có phải **lỗi nghiệp vụ** hay không phụ thuộc yêu cầu. Nếu dùng `fc` trong bài kiểm tra “file đầu ra phải giống chuẩn vàng”, mã `1` nên khiến job failed. Nếu chỉ dùng để thông báo có thay đổi, mã `1` có thể là kết quả bình thường.

## 21. `robocopy`: trường hợp điển hình mà `ERRORLEVEL = 1` **không phải thất bại**

`robocopy` là công cụ sao chép thư mục/tệp trên Windows với **hợp đồng return code riêng**. Theo tài liệu Microsoft, các mã từ **`0` đến `7`** mô tả các tình huống không có thất bại sao chép, còn **`8` trở lên** cho biết ít nhất một lỗi sao chép.

| Mã `robocopy` | Ý nghĩa tóm tắt |
| ---: | --- |
| `0` | Không cần sao chép; không phát hiện lỗi sao chép hay mismatch theo điều kiện được báo. |
| `1` | Các tệp cần sao chép đã được sao chép thành công. |
| `2` | Có tệp/thư mục bổ sung ở đích; không cần sao chép theo tình huống này. |
| `3` | Có tệp được sao chép và có tệp bổ sung ở đích; không báo lỗi sao chép. |
| `4` | Có mismatch được phát hiện; cần xem lại tùy yêu cầu nghiệp vụ. |
| `5`–`7` | Kết hợp các trạng thái đã sao chép, tệp dư và mismatch; không báo lỗi sao chép theo ngưỡng chuẩn. |
| `8` trở lên | Có ít nhất một thất bại khi sao chép. |

**Điểm cốt lõi:** Một script viết `robocopy ...` rồi `if errorlevel 1 exit /b 1` sẽ coi **cả mã `1` (đã sao chép thành công)** là thất bại. Đây là lỗi thực tế trong batch dùng cho backup/CI.

### Mẫu kiểm tra đúng ngưỡng

```bat
@echo off
setlocal EnableExtensions

rem Minh hoa: chi chay sau khi da xac minh duong dan nguon/dich.
robocopy "C:\Example\Source" "C:\Example\Destination" /E
set "rc=%ERRORLEVEL%"

if %rc% GEQ 8 (
    echo Robocopy reported a copy failure, code=%rc% 1>&2
    endlocal & exit /b 1
)

echo Robocopy completed without a copy failure, code=%rc%
endlocal & exit /b 0
```

**Không chạy lệnh `robocopy` minh họa trên dữ liệu quan trọng khi chưa xác minh tùy chọn và đường dẫn.** Công cụ này thực hiện sao chép thật; những tùy chọn như `/MIR` có thể **xóa dữ liệu ở đích** để phản ánh nguồn và cần thận trọng đặc biệt.

Đoạn mẫu chuyển `robocopy` về hợp đồng đơn giản của script CI: **`0` nếu không có thất bại sao chép, `1` nếu có thất bại sao chép**. Tuy vậy, mã `4`–`7` có thể chứa dấu hiệu mismatch, tệp dư đáng xem lại. Nếu nghiệp vụ yêu cầu “hai thư mục hoàn toàn giống nhau”, không thể máy móc coi mọi mã dưới `8` là đạt; phải thiết kế điều kiện chặt hơn.

**Tài liệu Microsoft Learn:** [robocopy — Return codes](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy) nêu ngưỡng lỗi sao chép **≥8**.

## 22. Chuyển hướng stdout/stderr không thay đổi bản chất mã thoát

CMD hỗ trợ chuyển hướng:

```cmd
some-program.exe > "C:\Logs\output.txt" 2> "C:\Logs\errors.txt"
```

- `>` chuyển stdout sang tệp.
- `2>` chuyển stderr sang tệp.
- `2>&1` có thể ghép stderr theo stdout **ở thời điểm thao tác chuyển hướng**.

Ví dụ với CMD con:

```cmd
cmd /d /c exit /b 7 >nul 2>nul
echo Status: %ERRORLEVEL%
```

`>nul 2>nul` chỉ bỏ dữ liệu, không sửa mã `7`.

### Thứ tự redirection quan trọng

```cmd
some-program.exe > "combined.log" 2>&1
```

khác:

```cmd
some-program.exe 2>&1 > "stdout-only.log"
```

Ở dạng đầu, stdout được chuyển vào tệp trước rồi stderr sao chép theo stdout hiện tại. Ở dạng sau, stderr sao chép theo stdout **trước khi** stdout đổi sang tệp; vì vậy stderr có thể vẫn đi ra terminal hoặc kênh stdout cũ.

### Nếu mở tệp redirection thất bại thì sao?

Một tệp đích không ghi được, thư mục không tồn tại hoặc quyền truy cập bị từ chối có thể khiến CMD thất bại **ngay ở bước thiết lập redirection**, trước khi chương trình được chạy bình thường. Do đó, luôn kiểm tra status cả khi bạn tưởng “chỉ đổi nơi ghi log”.

### `>` có thể ghi đè

`>` thường tạo hoặc cắt ngắn tệp đang có, còn `>>` append. Không chuyển hướng vào đường dẫn quan trọng hoặc do người dùng nhập chưa kiểm tra. Khi cần log dài hạn, có chính sách thư mục, quyền, vòng đời và chống rò dữ liệu.

## 23. Kiểm tra lỗi của một lệnh trong `if` và khối ngoặc

Một mẫu an toàn khi **chỉ cần phân loại theo ngưỡng** là kiểm tra status ngay sau lệnh trong cùng khối:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

(
    cmd /d /c exit /b 7

    if errorlevel 8 (
        echo At least 8
    ) else if errorlevel 1 (
        echo Failed with a nonzero nonnegative code below 8
    ) else (
        echo No positive errorlevel
    )
)

endlocal
```

Ví dụ này tránh đọc `%ERRORLEVEL%` bên trong khối ngay sau lệnh con. `if errorlevel N` là phép **kiểm tra trạng thái khi lệnh được thực thi**, không phải chuỗi `%ERRORLEVEL%` đã mở rộng từ đầu khối.

**Tuy nhiên:** Những lệnh có status riêng giữa tác vụ và `if` vẫn có thể thay đổi trạng thái. Đặt phép kiểm tra **ngay sau** lệnh cần phân loại.

### Khi cần đúng giá trị trong khối

Bật delayed expansion ở đầu batch, rồi chụp và kiểm tra:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

(
    cmd /d /c exit /b 7
    set "rc=!ERRORLEVEL!"

    if "!rc!"=="7" (
        echo Exactly seven
    )
)

endlocal & exit /b %rc%
```

Vì delayed expansion được bật, `!rc!` có thể phản ánh giá trị mới trong khối. Đối với dữ liệu đường dẫn có ký tự `!`, phải kiểm thử kỹ hoặc tránh delayed expansion cho phần xử lý tên tệp.

## 24. Một cảnh báo khác: cú pháp percent trong file batch và prompt CMD

Trong một batch file, các tham số được viết `%1`, `%2`, `%*`; biến vòng `for` dùng **hai dấu phần trăm**, ví dụ `%%F`. Còn khi gõ trực tiếp vào prompt CMD, biến vòng `for` dùng **một dấu phần trăm**, ví dụ `%F`.

Ví dụ **trong batch**:

```bat
@echo off

for %%F in ("C:\Example\*.txt") do (
    echo Found: %%~fF
)
```

Không dán nguyên dòng `for %%F ...` này vào prompt CMD rồi kỳ vọng parser hiểu như trong file `.cmd`.

Trong các ví dụ về mã thoát, phân biệt rõ:

- `%ERRORLEVEL%`: một phép mở rộng biến theo cú pháp CMD.
- `if errorlevel N`: toán tử điều kiện của `if`.
- `%1`: tham số thứ nhất của batch.
- `%%F`: biến vòng lặp trong file batch.
- `!ERRORLEVEL!`: delayed expansion khi được bật.

Những cú pháp này có dấu giống nhau nhưng mang mục đích riêng; việc nhớ “CMD dùng `%...%`” chưa đủ để tránh mọi lỗi parse.

## 25. Đừng dùng `set /a` để giả lập exit code

CMD có `set /a` cho số học:

```bat
@echo off
setlocal EnableExtensions

set /a "total=2+3" >nul
echo Total=%total%

endlocal
```

Nhưng **giá trị biến số học** và **mã thoát của lệnh** là hai khái niệm khác nhau. Việc đặt `total=5` không đồng nghĩa việc script đã trả mã `5`.

Nếu muốn trả mã đã được thiết kế:

```bat
exit /b 5
```

Đặc biệt, `set /a` có những cú pháp số học và quy tắc biểu diễn cơ số riêng: số có tiền tố `0` có thể được hiểu như bát phân, và các biểu thức sai định dạng có thể gây lỗi. Đừng đưa chuỗi số chưa được kiểm tra vào một biểu thức phức tạp rồi dùng kết quả như mã trạng thái đáng tin cậy.

## 26. Kiểm tra chương trình, PATH và quyền thực thi

Một mã thất bại có thể xuất hiện **trước cả khi logic chương trình bắt đầu** vì CMD không tìm thấy lệnh, đường dẫn có dấu cách không được quote hoặc người dùng thiếu quyền.

Các bước chẩn đoán:

1. Kiểm tra **tên chương trình** và phần mở rộng `.exe`, `.cmd`, `.bat` khi phù hợp.
2. Kiểm tra đường dẫn có dấu cách đã được đặt trong dấu nháy kép.
3. Xác định **thư mục làm việc hiện tại** và `PATH` mà CMD/CI thực sự dùng.
4. Dùng `where.exe program.exe` khi cần kiểm tra đường dẫn có thể tìm thấy.
5. Chạy chương trình, **lưu mã ngay**, giữ stderr thay vì luôn gửi `2>nul`.
6. Đọc tài liệu chương trình để phân loại từng mã thay vì giả định mọi mã khác `0` là cùng một lỗi.

### Dữ liệu đầu vào không nên được ghép thành mã lệnh

Một batch script nhận tên file hoặc mẫu tìm do người dùng cung cấp có thể gặp ký tự như `&`, `|`, `>`, `<`, `^`, `%`, `!`, ngoặc hoặc dấu nháy. Việc đặt tên tệp trong `"..."` là cần thiết nhưng **không phải bảo đảm an toàn tuyệt đối** nếu bạn chèn dữ liệu không tin cậy vào một chuỗi rồi thực thi thông qua `cmd /c`, `call` hoặc cách đánh giá lại cú pháp.

Hãy giới hạn định dạng dữ liệu đầu vào, tách logic điều khiển khỏi dữ liệu, dùng tùy chọn chương trình cho phép truyền literal, và tránh đánh giá lại chuỗi lệnh do người dùng nhập.

## 27. `ERRORLEVEL` trong PowerShell và Bash khác nhau ra sao?

Cùng một máy Windows có thể chạy CMD, Windows PowerShell, PowerShell 7, Git Bash hoặc WSL. Chúng **không dùng cùng cú pháp đọc status**.

| Mục tiêu | CMD / batch | POSIX `sh` / Bash | PowerShell |
| --- | --- | --- | --- |
| Đọc mã kết thúc lệnh gần nhất | `%ERRORLEVEL%` trong CMD với điều kiện expansion phù hợp. | `$?` (số nguyên status). | `$LASTEXITCODE` cho native command; `$?` là Boolean. |
| Kiểm tra mã đạt ngưỡng | `if errorlevel 8 ...` (**≥8**). | `[ "$code" -ge 8 ]`. | `if ($code -ge 8) { ... }`. |
| Báo mã từ script | `exit /b N`. | `exit N`. | `exit N`. |
| Gọi batch con rồi quay về | `call child.cmd`. | Gọi script con theo cách shell tương ứng. | `& .\child.cmd` hoặc cách gọi native phù hợp. |
| Lưu trạng thái | `set "rc=%ERRORLEVEL%"`. | `rc=$?`. | `$rc = $LASTEXITCODE` cho chương trình native. |
| Tham số vị trí | `%1`, `%2`, `%*`. | `$1`, `$2`, `"$@"`. | `param(...)`, `$args`, array/splatting. |

### Bash/POSIX: `$?` không có dấu phần trăm

```sh
sh -c 'exit 7'
code=$?
printf 'Code=%s\n' "$code"
```

Bash dùng `$?`, không dùng `%ERRORLEVEL%`. Phép `if [ "$code" -ge 8 ]` là so sánh **số học**, không phải điều kiện “if errorlevel” riêng của CMD.

### PowerShell: `$LASTEXITCODE` là số, `$?` là Boolean

```powershell
& cmd.exe /d /c "exit /b 7"

$success = $?
$code = $LASTEXITCODE

Write-Output "Success=$success, native code=$code"
```

Chụp `$?` **trước khi** làm một phép gán hay gọi lệnh PowerShell khác, nếu muốn nó mô tả chính lời gọi native. `$LASTEXITCODE` có thể giữ mã từ native command gần nhất dù sau đó các cmdlet PowerShell khác chạy thành công; đừng dùng nó như mã của **mọi** cmdlet.

### Windows PowerShell 5.1 và PowerShell 7

Các phiên bản PowerShell có khác biệt về xử lý stderr, lỗi native, encoding và cách gọi script. Với wrapper đa nền tảng, dùng hợp đồng **mã thoát của tiến trình** để giao tiếp giữa các shell; còn bên trong từng shell phải áp dụng **cú pháp và quy tắc trạng thái của chính shell đó**.

## 28. Mã thoát trong CI/CD và Windows Task Scheduler

Một job được chạy bởi CMD có thể được hệ thống CI hoặc bộ lập lịch xem là thành công/thất bại dựa trên **mã kết thúc của tiến trình CMD hoặc script**. Vì vậy, các vấn đề sau có thể làm pipeline báo sai:

- Batch chạy chương trình trả lỗi, nhưng sau đó chạy `echo` và kết thúc mà không truyền mã lỗi.
- Một lệnh `findstr` trả `1` do không có kết quả, nhưng job lại coi đó là lỗi hạ tầng thay vì kết quả hợp lệ.
- `robocopy` sao chép thành công với mã `1`, nhưng CI coi **mọi nonzero** là thất bại.
- Batch phụ được chạy sai cách, khiến batch cha không quay về xử lý status như kỳ vọng.
- Kết quả CMD được dùng trong PowerShell, nhưng script kiểm tra `$?` kiểu Boolean thay vì `$LASTEXITCODE`.
- Việc chuyển hướng log sang tệp thất bại, nhưng script không kiểm tra mã sau khi chạy chương trình.
- Một pipeline hoặc chuỗi lệnh che mất mã gốc.

### Mẫu kết thúc rõ ràng

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Chay cong cu chinh.
cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    echo Job failed: code=%rc% 1>&2
)

endlocal & exit /b %rc%
```

Nếu chạy:

```cmd
cmd /d /c job-wrapper.cmd
```

thì tiến trình CMD gọi `job-wrapper.cmd` nhận lại `7`, không phải `0` do một lệnh log thành công vô tình che mất lỗi.

Trong Windows Task Scheduler, giá trị “Last Run Result” có thể phản ánh trạng thái kết thúc của tác vụ hoặc lớp thực thi bên ngoài, không tự giải thích toàn bộ nguyên nhân. Hãy giữ log thích hợp và hiểu CMD/PowerShell đang được gọi qua lệnh nào.

## 29. Bài thực hành: một batch kiểm tra log với hợp đồng mã thoát rõ ràng

Giả sử bạn cần kiểm tra log đã được tạo sẵn. Chương trình `verify-log.cmd` nhận **một tên tệp**. Yêu cầu nghiệp vụ:

- File tồn tại và đọc được; **không có dòng chứa `ERROR`** → mã `0`.
- File có dòng `ERROR` → mã `1` (validation failed).
- Thiếu tham số hoặc sai cách gọi → mã `2`.
- Không thể đọc hoặc kiểm tra log → mã `3`.

Đây là cách **ánh xạ** kết quả từ `findstr` sang mã kết thúc của script, không dùng nguyên `findstr` status làm quy tắc CI.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Chi nhan dung mot argument.
if "%~1"=="" (
    echo Usage: verify-log.cmd LOG_FILE 1>&2
    endlocal & exit /b 2
)
if not "%~2"=="" (
    echo Too many arguments. 1>&2
    endlocal & exit /b 2
)

rem Kiem tra duong dan co ton tai; findstr se kiem tra doc thuc te.
if not exist "%~1" (
    echo Log file does not exist. 1>&2
    endlocal & exit /b 3
)

findstr /L /C:"ERROR" "%~1" >nul
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Validation failed: ERROR was found. 1>&2
    endlocal & exit /b 1
)

if "%rc%"=="1" (
    echo Validation passed: no ERROR found.
    endlocal & exit /b 0
)

echo Could not complete log search, code=%rc% 1>&2
endlocal & exit /b 3
```

### Phân tích theo từng bước

1. `setlocal EnableExtensions DisableDelayedExpansion` giới hạn phạm vi biến và tránh delayed expansion vô tình sửa dữ liệu có dấu `!`.
2. `"%~1"` kiểm tra tham số đầu tiên sau khi CMD bỏ cặp nháy bao quanh đối số. `"%~2"` đảm bảo không có tham số thứ hai; đây là bài mẫu nhận **một đường dẫn**.
3. `if not exist` kiểm tra sớm một điều kiện, nhưng vẫn cần xử lý lỗi từ `findstr` vì quyền và file có thể thay đổi sau kiểm tra.
4. `findstr /L /C:"ERROR" "%~1" >nul` tìm literal, không đưa các dòng log ra stdout.
5. `set "rc=%ERRORLEVEL%"` chụp trạng thái **ngay sau `findstr`** và **ở ngoài khối ngoặc**.
6. `rc=0` nghĩa là **đã tìm thấy ERROR**, nhưng nghiệp vụ yêu cầu **trả `1`**.
7. `rc=1` nghĩa là không tìm thấy ERROR, nên script **trả `0`**.
8. Các mã khác báo không thể kiểm tra, nên script trả `3`; không báo thành công giả.
9. Mọi lối ra kết thúc bằng `endlocal & exit /b N` để CMD cha hoặc CI nhìn thấy đúng mã.

### Giới hạn của ví dụ

Đây là bài mẫu dùng **log text đơn giản**, không phải parser JSON/CSV hoặc công cụ dò thông tin bảo mật. `findstr` có những giới hạn xử lý encoding, dòng dài và quy tắc so sánh; nếu dữ liệu có Unicode phức tạp hoặc cần kiểm tra trường cấu trúc, hãy dùng parser/chương trình phù hợp.

Đối với đường dẫn hoặc mẫu tìm do nguồn không tin cậy cung cấp, CMD có những rủi ro expansion/escaping khó xử lý tổng quát. Cần ràng buộc đầu vào theo hợp đồng, không chỉ dựa vào đặt nháy kép.

## 30. Thử nghiệm batch mà không đụng dữ liệu thật

Bạn có thể tạo **thư mục thử nghiệm mới** dưới `%TEMP%` để kiểm tra hành vi. Trước khi chạy, xác nhận không có đường dẫn trùng tên.

Ví dụ file `test-verify-log.cmd`:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "lab=%TEMP%\errorlevel-lab-%RANDOM%-%RANDOM%"

if exist "%lab%" (
    echo Lab folder already exists; aborting. 1>&2
    endlocal & exit /b 2
)

md "%lab%"
if errorlevel 1 (
    echo Could not create lab folder. 1>&2
    endlocal & exit /b 3
)

> "%lab%\clean.log" echo INFO all good
> "%lab%\warn.log" echo INFO starting
>> "%lab%\warn.log" echo ERROR example

call verify-log.cmd "%lab%\clean.log"
set "clean_rc=%ERRORLEVEL%"

call verify-log.cmd "%lab%\warn.log"
set "warn_rc=%ERRORLEVEL%"

echo Clean file result: %clean_rc%
echo File with ERROR result: %warn_rc%
echo Lab directory: %lab%

if not "%clean_rc%"=="0" (
    endlocal & exit /b 1
)
if not "%warn_rc%"=="1" (
    endlocal & exit /b 1
)

echo PASS: expected return codes were observed.
endlocal & exit /b 0
```

Kỳ vọng:

```text
Validation passed: no ERROR found.
Validation failed: ERROR was found.
Clean file result: 0
File with ERROR result: 1
PASS: expected return codes were observed.
```

Tập tin script thử nghiệm giả định `verify-log.cmd` nằm trên đường dẫn mà CMD có thể tìm được, ví dụ cùng thư mục làm việc hiện tại. Bài thử **không tự xóa** thư mục để bạn xem lại nội dung. Khi dọn dẹp, xác minh chính xác đường dẫn và không dùng `rmdir /s` với biến chưa kiểm tra.

Đây là **kiểm thử hợp đồng exit code**, không phải chứng minh rằng mọi kết quả `findstr` trên tất cả phiên bản Windows đều hoạt động giống nhau với mọi loại log/encoding.

## 31. Các lỗi thường gặp khi xử lý ERRORLEVEL

| Hiện tượng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| `if errorlevel 1` cũng chạy khi code là `7`. | Đây là phép so sánh **≥1**, không phải `==1`. | Kiểm tra ngưỡng giảm dần hoặc chụp `rc` rồi so sánh chính xác. |
| `echo %ERRORLEVEL%` trong khối in mã cũ. | `%...%` được mở rộng khi CMD parse **cả khối**. | Dùng `!ERRORLEVEL!` với delayed expansion hoặc tách việc chụp mã ra ngoài khối. |
| Sau `setlocal` mã không còn là của tác vụ trước. | `setlocal` đặt status riêng, tùy có tham số hay không. | Bật `setlocal` trước tác vụ; chụp mã ngay sau tác vụ. |
| `%ERRORLEVEL%` hiện chuỗi tùy ý. | Có biến môi trường thực tên `ERRORLEVEL` che giá trị động. | Không đặt biến tên đó; dùng biến riêng như `rc`. |
| Batch cha không chạy tiếp sau batch con. | Gọi batch khác trực tiếp không dùng `call` trong ngữ cảnh cần quay lại. | Dùng `call child.cmd` và kiểm tra mã sau khi quay về. |
| Batch trả `0` dù một bước trước thất bại. | Status bị lệnh khác che hoặc không `exit /b N` tường minh. | Lưu và truyền lại mã bằng `exit /b %rc%`. |
| `robocopy` trả `1`, CI báo lỗi. | `robocopy` có hợp đồng code riêng: `1` có thể là copy thành công. | Xét ngưỡng **≥8** cho lỗi sao chép, thêm điều kiện nghiệp vụ khi cần. |
| `findstr` trả `1`, script báo “không đọc được file”. | Code `1` thường là **không tìm thấy mẫu**. | Phân loại `0`, `1`, `2` tách biệt. |
| Lệnh không nhận diện được nhưng code không phải `127`. | `127` là quy ước Bash/POSIX, không bắt buộc của CMD. | Đọc stderr, kiểm tra `PATH`, gọi đúng executable. |
| Pipeline có đầu vào rỗng và status `0`. | Lỗi của bước đầu có thể không được phản ánh trong status lệnh cuối. | Kiểm tra từng bước ngoài pipeline khi cần. |
| Log mất thông điệp lỗi nhưng job vẫn failed. | Stderr bị chuyển hướng vào `nul` hoặc file khác. | Giữ chẩn đoán ở nơi phù hợp, kiểm tra status riêng. |
| Batch lỗi khi tên file có `!`. | Delayed expansion có thể thay đổi dữ liệu chứa `!`. | Tắt delayed expansion cho khâu xử lý dữ liệu tùy ý hoặc thiết kế escape rõ ràng. |
| PowerShell đọc `$LASTEXITCODE` của lần chạy cũ. | Cmdlet tiếp theo không nhất thiết cập nhật mã native. | Lưu `$LASTEXITCODE` ngay sau native command. |
| Batch dùng `exit` làm đóng cửa sổ đang làm việc. | `exit` không có `/b` kết thúc CMD. | Dùng `exit /b` trong batch khi mục tiêu là trả mã. |

## 32. Bài tập tự kiểm tra

### Bài 1 — Điều kiện ngưỡng

```bat
cmd /d /c exit /b 5
if errorlevel 1 echo A
if errorlevel 5 echo B
if errorlevel 6 echo C
```

**Hỏi:** Những chữ nào được in?

**Đáp án gợi ý:** `A` và `B`. Mã `5` thỏa `≥1` và `≥5`, không thỏa `≥6`.

### Bài 2 — So sánh chính xác

**Hỏi:** Vì sao `if errorlevel 1` không kiểm tra được “mã đúng bằng 1”? Hãy viết cách kiểm tra khi đã lưu giá trị vào `rc`.

**Đáp án gợi ý:**

```bat
if "%rc%"=="1" echo Exactly one
```

`if errorlevel 1` đúng với mọi mã ≥1; phép so sánh giá trị đã lưu chỉ đúng khi `rc` bằng `1`.

### Bài 3 — Thứ tự phân loại

Một script cần tách mã `>=8` (lỗi), `1..7` (cảnh báo/tình trạng khác) và `0` (thành công).

**Đáp án gợi ý:**

```bat
if errorlevel 8 (
    echo Failure
) else if errorlevel 1 (
    echo Nonfatal status
) else (
    echo No positive errorlevel
)
```

Nếu công cụ có thể trả mã âm, cần mở rộng điều kiện để không nhầm trường hợp âm với `0`.

### Bài 4 — Mở rộng biến trong khối

```bat
cmd /d /c exit /b 0
(
    cmd /d /c exit /b 7
    echo %ERRORLEVEL%
)
```

**Hỏi:** Vì sao có thể in `0` thay vì `7`?

**Đáp án gợi ý:** CMD đã mở rộng `%ERRORLEVEL%` khi parse toàn khối, trước khi CMD con trả mã mới. Dùng `!ERRORLEVEL!` với delayed expansion hoặc đưa bước chụp mã ra ngoài khối.

### Bài 5 — Tác động của setlocal

**Hỏi:** Một batch thực thi tác vụ trả `7`, sau đó gọi `setlocal EnableDelayedExpansion` rồi mới kiểm tra `ERRORLEVEL`. Vấn đề gì xảy ra?

**Đáp án gợi ý:** `setlocal` có thể đặt `ERRORLEVEL` thành `0`, khiến mã `7` của tác vụ bị mất. Bật `setlocal` trước tác vụ hoặc chụp mã trước khi gọi lệnh khác.

### Bài 6 — Thoát khỏi batch

**Hỏi:** Phân biệt `exit /b 2` với `exit 2` trong CMD.

**Đáp án gợi ý:** `exit /b 2` rời batch/subroutine với mã `2` mà không cố đóng toàn bộ command interpreter; `exit 2` có thể kết thúc tiến trình CMD. Dùng `/b` cho nhiều tình huống cần trả mã cho caller của batch.

### Bài 7 — Gọi batch con

**Hỏi:** Khi batch cha cần chạy tiếp sau `child.cmd`, dùng cú pháp nào và lấy mã thoát ra sao?

**Đáp án gợi ý:**

```bat
call child.cmd
set "rc=%ERRORLEVEL%"
echo Child status: %rc%
```

`call` quay lại batch cha; `rc` chụp status ngay khi batch con kết thúc.

### Bài 8 — Robocopy

**Hỏi:** Tại sao `if errorlevel 1 exit /b 1` sau `robocopy` có thể báo lỗi sai? Ngưỡng nào theo Microsoft biểu thị ít nhất một thất bại sao chép?

**Đáp án gợi ý:** `robocopy` mã `1` có thể nghĩa là **đã sao chép thành công**. Ngưỡng cho thất bại sao chép là **`8` trở lên**; dùng `if errorlevel 8 ...` và xét các cảnh báo khác nếu nghiệp vụ yêu cầu.

### Bài 9 — Findstr

**Hỏi:** Với bài toán “log không được có ERROR”, chuyển ba mã phổ biến của `findstr` thành mã ứng dụng như thế nào?

**Đáp án gợi ý:** `findstr=0` (có ERROR) → script trả `1`; `findstr=1` (không có ERROR) → script trả `0`; `findstr=2` (lỗi) → script trả một mã lỗi như `3`.

### Bài 10 — Pipeline

**Hỏi:** Vì sao một pipeline có lệnh đầu trả `7` nhưng phần cuối thành công có thể để lại mã `0`? Có nên coi đó là chứng minh mọi bước thành công?

**Đáp án gợi ý:** Status tổng thường không cung cấp đủ trạng thái của từng lệnh trong pipeline; CMD không có bản tương đương đơn giản của Bash `PIPESTATUS`. Không, cần kiểm tra riêng những bước quan trọng.

### Bài 11 — PowerShell và CMD

**Hỏi:** Trong PowerShell gọi `cmd.exe /c "exit /b 7"`, nên dùng biến nào để lấy mã **số** của CMD? Có thể dùng `$?` như `%ERRORLEVEL%` không?

**Đáp án gợi ý:** Dùng `$LASTEXITCODE` cho mã số `7`. `$?` của PowerShell là Boolean theo quy tắc thành công/thất bại, không phải giá trị số tương đương `%ERRORLEVEL%`.

### Bài 12 — Không làm mất status khi log

**Hỏi:** Vì sao nên `set "rc=%ERRORLEVEL%"` trước `echo`, `setlocal` hoặc thao tác dọn dẹp khác?

**Đáp án gợi ý:** Vì các lệnh xen giữa có thể thay đổi trạng thái hiện tại. Việc lưu `rc` giúp xử lý, log và cuối cùng `exit /b %rc%` mà không bị ghi đè mã gốc.

### Bài 13 — `&&` và `||`

**Hỏi:** Với `A && B || C`, nếu A thành công nhưng B thất bại, C có chạy không?

**Đáp án gợi ý:** Có thể **có** vì B trả trạng thái thất bại. Đừng coi cấu trúc đó là `if A then B else C` tuyệt đối; dùng khối `if` nếu cần nhánh theo riêng status của A.

### Bài 14 — Biến môi trường ERRORLEVEL

**Hỏi:** Tại sao có tình huống `%ERRORLEVEL%` không in mã tiến trình mới nhất dù `if errorlevel N` vẫn đúng?

**Đáp án gợi ý:** Một biến môi trường **thực** tên `ERRORLEVEL` có thể che giá trị động trong phép mở rộng `%ERRORLEVEL%`. Không tạo biến cùng tên; dùng biến riêng như `rc`.

## 33. Checklist khi bàn giao batch cho CI hoặc người khác

Trước khi chạy trên máy sản xuất, kiểm tra:

- [ ] Đã xác định shell đích là `cmd.exe`, không phải PowerShell/Bash?
- [ ] Đã ghi rõ chương trình nào trả mã gì và “thành công” theo hợp đồng của nó?
- [ ] Có dùng `if errorlevel N` đúng nghĩa **`>=N`**, không nhầm với bằng?
- [ ] Khi cần mã chính xác, đã chụp `%ERRORLEVEL%` ngay sau lệnh liên quan?
- [ ] Có biến môi trường đặt tên `ERRORLEVEL` có thể che giá trị động không?
- [ ] Có dùng `%ERRORLEVEL%` trong một khối `(...)` mà giá trị được thay đổi trong khối không?
- [ ] Nếu dùng delayed expansion, dữ liệu có chứa dấu `!` và đã kiểm thử chưa?
- [ ] Có lệnh `setlocal` làm thay đổi status trước khi chụp mã không?
- [ ] Nếu gọi `.bat`/`.cmd` khác, đã dùng `call` khi cần quay lại caller?
- [ ] Mọi nhánh kết thúc có `exit /b N` hoặc truyền status phù hợp?
- [ ] Có pipeline, `&`, `&&`, `||` hoặc `for /f` che status của bước cần kiểm tra?
- [ ] Có công cụ trả mã **khác 0 nhưng không phải thất bại**, như `robocopy`, `findstr`, `fc`?
- [ ] Stderr đã được giữ để chẩn đoán, không chứa mật khẩu/token hoặc dữ liệu riêng?
- [ ] Tên file/đường dẫn có khoảng trắng, dấu đặc biệt hoặc ký tự `!` đã được kiểm thử?
- [ ] Khi chạy từ PowerShell/CI, mã thoát có được chuyển qua tiến trình cha đúng cách?
- [ ] Đã thử các trường hợp mã `0`, `1`, mã lớn hơn `1`, thiếu file và trạng thái lỗi I/O?

## 34. Tài liệu tham khảo chính thức

Các tài liệu Microsoft Learn dưới đây giúp kiểm tra cú pháp và quy tắc thay đổi theo môi trường Windows:

1. [IF — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if): quy tắc `if errorlevel N` là **lớn hơn hoặc bằng N**, cùng các toán tử `EQU`, `GEQ`, `LSS`...
2. [EXIT — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/exit_2): `exit /b` và mã thoát của CMD/batch.
3. [SETLOCAL — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): local environment, delayed expansion và tác động của `setlocal` tới `ERRORLEVEL`.
4. [CMD — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `cmd /c`, `/k`, `/d`, quy tắc ký tự đặc biệt và cú pháp gọi CMD.
5. [Robocopy — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy): bảng return code và ngưỡng lỗi sao chép **≥8**.
6. [SET — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1): biến môi trường, `set /a` và cách thao tác giá trị trong batch.

Khi làm việc với chương trình cụ thể khác `findstr`, `fc`, `robocopy`, hãy đọc **tài liệu exit code của chính công cụ đó**, thay vì áp dụng một bảng mã lỗi dùng chung.

## 35. Tổng kết

**`ERRORLEVEL` là cơ chế CMD và batch dùng để phản ánh trạng thái của lệnh hoặc tiến trình vừa chạy**, nhưng không phải mọi giá trị khác `0` đều có cùng nghĩa nghiệp vụ. Cần nhớ ba điểm quan trọng:

- **`if errorlevel N` kiểm tra `>=N`**, vì thế khi phân loại theo ngưỡng, kiểm tra giá trị lớn trước.
- **`%ERRORLEVEL%` là phép mở rộng để lấy giá trị**, chịu quy tắc parse của CMD: trong khối `(...)` có thể đọc trạng thái cũ; khi bật delayed expansion, `!ERRORLEVEL!` đọc theo thời điểm thực thi nhưng có rủi ro với dữ liệu chứa `!`.
- **Chụp status ngay, truyền lỗi có chủ đích bằng `exit /b`**, đặc biệt khi có `setlocal`, `call`, pipeline, log hoặc công cụ trả mã đặc biệt như `robocopy`.

So với Bash/POSIX sử dụng `$?` và PowerShell sử dụng `$LASTEXITCODE` cho native command, CMD có cú pháp và quy tắc so sánh riêng. Một batch script đáng tin cậy không chỉ in được câu “thành công”, mà còn **trả đúng mã cho chương trình cha**, giữ thông báo chẩn đoán và cho phép CI/CD phân biệt **thành công, cảnh báo, kết quả không khớp và lỗi thực sự**.
