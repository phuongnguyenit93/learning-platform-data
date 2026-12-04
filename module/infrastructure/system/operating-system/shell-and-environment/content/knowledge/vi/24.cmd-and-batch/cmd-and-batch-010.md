# Chuyển mã thoát khi kết thúc batch

Một chương trình chạy trong Command Prompt (CMD) có thể thực hiện rất nhiều lệnh và in ra “Finished”, nhưng hệ thống gọi nó vẫn cần biết **thành công hay thất bại**. Trên Windows, thông tin đó thường được biểu diễn bằng **mã thoát** (*exit code*). Với batch file (`.bat`/`.cmd`), những câu hỏi quan trọng nhất là: lệnh nào quyết định trạng thái cuối, khi nào cần `exit /b N`, khi nào một lệnh con trả mã về batch cha, và làm sao không vô tình thay thế một lỗi thật bằng trạng thái thành công của lệnh dọn dẹp.

Bài thuộc chương **CMD và batch**, trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — tìm hiểu shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script và quản lý tiến trình; đồng thời phân biệt Bash với PowerShell để tự động hóa an toàn và dễ kiểm tra.

**Mục tiêu học tập**

- Hiểu vì sao một batch cần **trả mã thoát có chủ đích**, thay vì chỉ in thông điệp.
- Phân biệt `exit /b N`, `exit /b`, `exit N`, `goto :eof` và việc đi tới cuối file.
- Biết `ERRORLEVEL` là trạng thái lệnh/tiến trình trong CMD, còn `%ERRORLEVEL%` là cú pháp mở rộng giá trị có những ngoại lệ cần hiểu.
- Dùng `if errorlevel N` đúng kiểu so sánh ngưỡng, không nhầm với phép so sánh bằng.
- Chuyển trạng thái qua `call other.bat`, `call :label`, `exit /b N`, `cmd /c` và công cụ bên ngoài.
- Giữ lại mã lỗi gốc trước `echo`, cleanup, `setlocal`/`endlocal` và những lệnh khác.
- Tránh bẫy mở rộng biến `%...%` trong nhóm lệnh `(...)`; biết khi nào dùng delayed expansion `!...!`.
- Thiết kế batch có hợp đồng mã trả rõ cho CI, Task Scheduler, PowerShell và chương trình gọi qua API.
- Viết thử nghiệm bằng file/đường dẫn riêng, không dùng `exit` không có `/b` trong CMD tương tác.
- Phân biệt một **status code hợp lệ** với tính đúng đắn của dữ liệu và việc hoàn tất cleanup.

## 1. Mã thoát dùng để truyền điều gì?

Khi chương trình hoặc script kết thúc, bên gọi có thể đọc một giá trị số mô tả kết quả. Quy ước phổ biến là **0 = thành công**, **khác 0 = thất bại hoặc tình trạng đặc biệt**. Nhưng quy ước này không tự động mô tả toàn bộ nghiệp vụ; ứng dụng cần công bố ý nghĩa từng mã.

Ví dụ bảng hợp đồng cho công cụ kiểm tra đầu vào:

| Mã | Ý nghĩa do công cụ quy định |
| --- | --- |
| `0` | Kiểm tra thành công |
| `2` | Thiếu tham số hoặc cách gọi không hợp lệ |
| `3` | Không tìm thấy đầu vào |
| `4` | Lỗi đọc hoặc xử lý |
| `5` | Kết quả không đạt điều kiện nghiệp vụ |

Bảng trên là **hợp đồng minh họa**, không phải quy chuẩn bắt buộc của mọi chương trình Windows. Một công cụ thực tế có thể dùng mã khác hoặc coi mã khác 0 là kết quả có ý nghĩa không hẳn là “crash”.

### 1.1. Thông báo và mã thoát là hai kênh khác nhau

~~~bat
@echo off
echo Task finished
exit /b 4
~~~

Một người đọc stdout sẽ thấy “Task finished”, nhưng bên gọi nhận trạng thái `4`. Ngược lại:

~~~bat
@echo off
echo ERROR: Something failed 1>&2
exit /b 0
~~~

Lệnh in chữ “ERROR” vào stderr **không tự biến exit code thành nonzero**. Ví dụ thứ hai trả mã `0`, có thể đánh lừa hệ thống giám sát nếu hợp đồng coi 0 là thành công.

**Quy tắc:** stdout/stderr để truyền thông điệp hoặc dữ liệu; mã thoát để truyền trạng thái máy đọc được. Hai cơ chế phải nhất quán nhưng không tự động thay thế nhau.

## 2. ERRORLEVEL là trạng thái CMD quan sát được

Trong CMD có một trạng thái nội bộ thường được gọi là **ERRORLEVEL**. Một số lệnh thay đổi trạng thái này; chương trình native cũng có thể đặt trạng thái thông qua mã kết thúc của process.

~~~bat
@echo off
rem Một lệnh tiêu biểu có thể trả thành công hoặc lỗi.
dir "C:\not-a-guaranteed-existing-path" >nul 2>nul

echo ErrorLevel is %ERRORLEVEL%
~~~

Dòng `echo` minh họa cách truy cập giá trị. Nếu path không tồn tại, `dir` thường báo nonzero; tuy nhiên **không phải mọi lệnh CMD đặt ERRORLEVEL theo cùng một quy tắc**.

### 2.1. ERRORLEVEL và %ERRORLEVEL% không hoàn toàn đồng nghĩa

- **ERRORLEVEL nội bộ:** trạng thái mà CMD dùng trong kiểm tra như `if errorlevel 1`.
- **`%ERRORLEVEL%`:** phép mở rộng một tên biến theo parser CMD. Khi không có biến môi trường cùng tên và command extensions hoạt động, CMD có thể cung cấp giá trị động phản ánh ERRORLEVEL hiện tại.
- **Biến môi trường tên `ERRORLEVEL`:** nếu một người cố ý đặt biến này, `%ERRORLEVEL%` có thể mở rộng theo biến đó **thay vì** giá trị động bạn muốn đọc.

Vì vậy `if errorlevel 1` và `if "%ERRORLEVEL%"=="1"` không phải hai phép thử tương đương trong mọi hoàn cảnh.

### 2.2. Không phải lệnh nào cũng reset lỗi cũ về 0

Một chương trình native mới có thể cập nhật ERRORLEVEL khi nó thoát, nhưng một số lệnh nội bộ có thể giữ nguyên trạng thái trước đó hoặc có quy tắc riêng. Đừng thấy vừa chạy `echo` hoặc `rem` rồi giả định status chắc chắn là 0.

Cách ít rủi ro nhất là **kiểm tra hoặc chụp status ngay sau lệnh mà bạn quan tâm**.

## 3. exit /b N: kết thúc batch và trả một mã rõ ràng

Trong một batch file, cú pháp chính thường là:

~~~bat
exit /b 0
exit /b 2
exit /b 4
~~~

Ở cấp batch chính, `exit /b N` kết thúc batch script và trả status `N` cho context gọi batch đó. Khi đang ở subroutine được vào qua `call :label`, nó kết thúc **subroutine** và đưa kết quả về chỗ `call`.

~~~bat
@echo off
echo Running work...

rem Trong batch file: trả lỗi 7 cho caller.
exit /b 7
~~~

Mã `7` do script chọn. Bên gọi có thể kiểm tra nó rồi quyết định dừng, retry, chuyển nhánh hoặc báo lỗi.

### 3.1. Vì sao nên đặt exit /b N một cách tường minh?

Nếu batch chỉ đi hết file mà không có status cuối theo chủ đích, bên gọi có thể nhận **trạng thái còn lại của những lệnh trước**. Khi một thông báo hoặc bước cleanup xuất hiện cuối script, status còn có thể không phản ánh lỗi quan trọng đã xảy ra.

~~~bat
@echo off
rem Đây là anti-pattern: không kiểm tra kết quả nghiệp vụ.
some-tool.exe
echo Done
rem Không có hợp đồng trả mã rõ ràng.
~~~

Thay vào đó:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"
if not "%rc%"=="0" exit /b %rc%

echo Done
exit /b 0
~~~

Trong đoạn này, lệnh `set "rc=..."` nằm trên **dòng riêng sau** executable để chụp mã; đoạn tiếp chỉ in “Done” khi status là 0. Ví dụ giả định `some-tool.exe` có sẵn và `%ERRORLEVEL%` không bị biến môi trường cùng tên che khuất.

### 3.2. exit /b không có N

~~~bat
exit /b
~~~

Cú pháp này rời batch/subroutine mà **không chủ động đặt một con số mới**; status hiện có tiếp tục là cơ sở truyền về. Nếu kết quả phải chắc chắn là một mã nghiệp vụ xác định, `exit /b N` rõ nghĩa hơn.

## 4. exit N khác exit /b N

Đặt `exit` không có `/b` có thể **kết thúc hẳn process CMD** đang thực thi lệnh, thay vì chỉ rời batch context.

~~~bat
rem KHÔNG dùng trong phiên CMD tương tác nếu không muốn đóng cửa sổ:
rem exit 7

rem Dành cho batch để trả status mà không chủ động đóng CMD cha:
exit /b 7
~~~

| Cú pháp | Ở trong batch | Tác động cần hiểu |
| --- | --- | --- |
| `exit /b N` | Rời batch hoặc subroutine | Trả N cho context caller thích hợp |
| `exit /b` | Rời batch/subroutine | Không gán N mới một cách tường minh |
| `exit N` | Kết thúc CMD process | Có thể đóng cửa sổ CMD chứa batch |
| `exit` | Kết thúc CMD process | Không nên dùng vô tình trong terminal đang làm việc |

### 4.1. Khi nào exit N là có chủ đích?

Nếu bạn **toàn quyền sở hữu một CMD process con chuyên dụng** (ví dụ chương trình tạo `cmd.exe /c` để chạy một việc), `exit N` có thể được dùng để kết thúc process đó với status N. Nhưng trong batch file thông thường và khi đã có shell cha, `exit /b N` thường là lựa chọn ít gây tác động ngoài ý muốn hơn.

### 4.2. Không dùng exit N để “bảo đảm trả mã”

Nhiều ví dụ trên mạng dùng `exit 1` vì nó làm công cụ caller thấy thất bại, nhưng với batch được chạy bằng `call` trong một CMD đang dùng, nó có thể giết **cả interpreter**, khiến code caller không còn cơ hội cleanup hoặc tổng hợp status. Chọn đúng cấp cần kết thúc, không chỉ chọn cú pháp có một con số.

## 5. Đi hết file không phải một hợp đồng status tốt

Một batch không có `exit /b N` có thể kết thúc tự nhiên ở cuối file. Điều đó không chứng minh logic nghiệp vụ thành công, vì status quan sát được còn phụ thuộc lệnh nào đã chạy và lệnh đó xử lý ERRORLEVEL ra sao.

~~~bat
@echo off
rem Đây là minh họa anti-pattern.
some-tool.exe
echo Processing complete.
rem Kết thúc file mà không định nghĩa status.
~~~

Một entry point tốt nên có nhánh thành công và nhánh thất bại rõ ràng:

~~~bat
@echo off
some-tool.exe

if errorlevel 1 (
    echo Processing failed 1>&2
    exit /b 4
)

echo Processing complete.
exit /b 0
~~~

Ở đây script chủ động **ánh xạ trạng thái nonzero của tool** sang mã nghiệp vụ `4`. Cách này phù hợp nếu hợp đồng nói mọi lỗi tool đều là “processing failure 4”. Nếu cần giữ nguyên mã của tool, phải chụp và chuyển mã đó thay vì gán cứng.

### 5.1. Nên chuyển nguyên mã hay ánh xạ mã mới?

Cả hai đều có thể đúng tùy hợp đồng:

- **Chuyển nguyên mã** (*pass-through*): caller cần biết status gốc của chương trình con.
- **Ánh xạ mã** (*mapping*): batch là API cấp cao hơn, gom nhiều lỗi thành mã có nghĩa ổn định.
- **Tổng hợp nhiều kết quả**: batch kiểm tra nhiều bước và quyết định mã cuối theo policy riêng.

Không đổi mọi lỗi thành `exit /b 1` nếu caller thật sự cần phân biệt thiếu tham số, không tìm thấy file và lỗi permission.
## 6. Batch gọi batch khác: CALL quyết định luồng điều khiển

Giả sử có hai file trong **thư mục thực hành riêng**:

~~~text
lab/
  main.bat
  worker.bat
~~~

`worker.bat`:

~~~bat
@echo off
echo Worker received a request.
exit /b 6
~~~

`main.bat`:

~~~bat
@echo off
echo Before worker

call worker.bat
set "worker_rc=%ERRORLEVEL%"

echo Worker status: %worker_rc%
echo Back in main

exit /b %worker_rc%
~~~

Khi chạy `main.bat`, lệnh `call worker.bat` gọi script con rồi **quay lại dòng tiếp theo trong main** khi worker kết thúc. `exit /b 6` của worker đặt trạng thái để main kiểm tra; main có thể chuyển nguyên mã bằng `exit /b %worker_rc%`.

### 6.1. Không có CALL thì khác

~~~bat
@echo off
echo Before worker

rem Không dùng làm ví dụ caller cần chạy tiếp sau worker.
worker.bat

echo This line should not be assumed to run.
exit /b 0
~~~

Trong xử lý batch của CMD, gọi một batch khác **không qua `call`** thường chuyển quyền điều khiển sang script kia thay vì trở về script ban đầu ở dòng tiếp theo. Vì vậy đoạn code sau lời gọi không phải một bước đáng tin để thu status. Hãy dùng `call` nếu bạn thực sự muốn chạy tiếp trong batch cha.

### 6.2. Có cần CALL khi gọi executable .exe?

Thông thường **không**. Một executable native chạy xong thì CMD tiếp tục lệnh sau:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"
exit /b %rc%
~~~

`call` ở đây chủ yếu cần cho **batch-to-batch** hoặc **subroutine trong batch**, không phải mọi lệnh external. Tránh đưa `call` vô điều kiện trước tất cả chương trình mà không hiểu cú pháp và thời điểm phân tích lại lệnh.

### 6.3. Sử dụng đường dẫn chứa khoảng trắng

~~~bat
@echo off
rem Ví dụ minh họa: xác minh file tồn tại trước khi dùng.
call "C:\My Scripts\worker.bat"
set "rc=%ERRORLEVEL%"
exit /b %rc%
~~~

Quoting giúp tránh tách đường dẫn có khoảng trắng. Tuy nhiên CMD có nhiều ký tự đặc biệt (`&`, `|`, `<`, `>`, `^`, `%`, `!`); một string lấy từ input không tin cậy không thể coi là an toàn chỉ vì được đặt giữa hai dấu nháy. Cần giới hạn đầu vào và không ghép string thành command tùy ý.

## 7. Subroutine: CALL :label và EXIT /B

CMD batch có thể tổ chức code thành các **nhãn** (*labels*) và gọi chúng như subroutine bằng `call :label`:

~~~bat
@echo off

echo Before check
call :check_input
set "rc=%ERRORLEVEL%"

echo Subroutine status=%rc%
exit /b %rc%

:check_input
echo Checking input
exit /b 5
~~~

`call :check_input` vào nhãn con, `exit /b 5` rời subroutine đó và trả `5` về lệnh tiếp theo trong main.

### 7.1. Vì sao cần chặn đường rơi xuống code subroutine?

Nếu bạn đặt nhãn `:check_input` ngay sau logic main nhưng **không có `exit /b` hay `goto :eof` để kết thúc main**, luồng điều khiển có thể đi thẳng vào nội dung nhãn dù bạn không gọi subroutine.

Một bố cục an toàn, dễ đọc:

~~~bat
@echo off
call :main %*
exit /b %ERRORLEVEL%

:main
echo Main work here
exit /b 0

:helper
echo Helper work
exit /b 0
~~~

`exit /b` ngay sau `call :main` bảo đảm entry point không vô tình tiếp tục đi qua những nhãn hàm phía dưới. Tùy nhu cầu, bạn có thể tránh truyền `%*` theo cách này khi tham số có thể chứa ký tự đặc biệt; ví dụ chỉ giới thiệu cách tổ chức control flow.

### 7.2. Trả mã theo hợp đồng của nhãn con

Một subroutine không cần biết caller có phải CI hay PowerShell. Nó chỉ cần hoàn thành hợp đồng:

~~~bat
:validate
if "%~1"=="" exit /b 2
if not exist "%~1" exit /b 3
exit /b 0
~~~

Caller có thể dùng `call :validate ...` rồi đọc status. Trong code sản xuất, cần tính tới pathname đặc biệt, directory thay vì file và input bị quote không đúng; `if exist` chỉ kiểm tra sự tồn tại sơ bộ.

## 8. GOTO :EOF và EXIT /B khác nhau ở chỗ nào?

CMD có pseudo-label `:EOF` phục vụ rời **batch context hoặc subroutine context**:

~~~bat
:helper
echo Helper finished
goto :eof
~~~

`goto :eof` đưa control flow tới cuối context tương ứng; **nó không thể hiện một mã trả mới trong cú pháp**. Vì vậy, khi bạn muốn trả một mã nghiệp vụ xác định, hãy ưu tiên:

~~~bat
:helper
echo Validation failed
exit /b 4
~~~

| Cơ chế | Mục tiêu chính | Chỉ định mã trong cú pháp? |
| --- | --- | --- |
| `goto :eof` | Rời context phù hợp | Không |
| `exit /b` | Rời context, dùng status hiện thời | Không |
| `exit /b N` | Rời context và đặt N | Có |
| `goto :label` | Chuyển điều khiển đến nhãn | Không tự tạo một lời gọi có return address |

### 8.1. GOTO tới label không giống CALL :label

~~~bat
goto :helper
echo This line is skipped.

:helper
echo We jumped here.
~~~

`goto` chuyển vị trí chạy, **không tự ghi nhận điểm cần quay lại** như `call :helper`. Nếu code cần trả kết quả và chạy tiếp sau helper, dùng đúng cú pháp CALL.

### 8.2. :EOF không phải nhãn người dùng bắt buộc phải tự định nghĩa

`goto :eof` là cách xử lý đặc biệt khi command extensions được bật; không cần tạo một dòng `:eof` riêng để nó hoạt động. Nếu môi trường tắt command extensions hoặc chạy interpreter khác, hành vi có thể khác; xác định CMD mode được hỗ trợ trước khi dùng.

## 9. IF ERRORLEVEL N: kiểm tra ngưỡng, không phải bằng N

Cú pháp:

~~~bat
if errorlevel 1 echo Some nonzero or higher status was observed.
~~~

Trong CMD, `if errorlevel N` kiểm tra trạng thái **lớn hơn hoặc bằng N**, không phải “bằng N”.

| ERRORLEVEL hiện tại | `if errorlevel 1` | `if errorlevel 3` | `if errorlevel 5` |
| --- | --- | --- | --- |
| 0 | Sai | Sai | Sai |
| 1 | Đúng | Sai | Sai |
| 3 | Đúng | Đúng | Sai |
| 5 | Đúng | Đúng | Đúng |
| 7 | Đúng | Đúng | Đúng |

Vì thế:

~~~bat
if errorlevel 1 echo There was a failure.
~~~

thường hữu ích với **quy ước 0 là thành công và các mã lỗi dương**. Nếu ứng dụng có thể trả mã được biểu diễn như **số âm có dấu** trong ngữ cảnh CMD, `if errorlevel 1` sẽ không phải bài kiểm tra “khác 0” tổng quát.

### 9.1. Kiểm tra nhiều mã: đi từ lớn xuống nhỏ

~~~bat
@echo off
rem Giả sử chương trình trả mã 0, 1, 2, 3...
some-tool.exe

if errorlevel 3 goto :critical
if errorlevel 2 goto :invalid
if errorlevel 1 goto :general
goto :success

:critical
echo Critical error
exit /b 3

:invalid
echo Invalid input
exit /b 2

:general
echo General error
exit /b 1

:success
echo Success
exit /b 0
~~~

Nếu kiểm tra `if errorlevel 1` trước, các status 2 và 3 cũng khớp ngay và code không thể phân loại đúng. Với những mã không liền nhau, cách diễn giải theo ngưỡng có thể không phù hợp; hãy chụp status rồi so sánh chính xác theo hợp đồng.

### 9.2. IF NOT ERRORLEVEL 1 không luôn đồng nghĩa bằng 0

`if not errorlevel 1` là phủ định phép kiểm tra `>= 1`, vì vậy nó bao gồm cả các giá trị nhỏ hơn 1. Khi phần mềm có status âm hoặc quy ước đặc biệt, nó không phải kiểm tra chính xác `= 0`.

## 10. So sánh chính xác sau khi đã chụp status

Nếu caller cần biết status có **bằng 0** hay không, một cách thường gặp là chụp mã vào biến ngay sau command rồi so sánh:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Success
    exit /b 0
)

echo Failed with status=%rc% 1>&2
exit /b %rc%
~~~

Đây là cách điển hình khi command được chạy **bên ngoài nhóm lệnh ngoặc** và không có environment variable `ERRORLEVEL` che giá trị động. Lệnh `set` có thể tự tác động tới trạng thái nhưng mã gốc đã được giữ dưới dạng text trong `rc`.

### 10.1. Không chụp status muộn

~~~bat
@echo off
some-tool.exe
echo Tool finished.

rem Sai về mặt thiết kế: lúc này status có thể không còn là của tool.
set "rc=%ERRORLEVEL%"
~~~

Dù một số lệnh như `echo` thường không reset ERRORLEVEL khi chạy thành công, không có lý do gì để đặt một bước khác giữa command quan trọng và lệnh chụp status. Một thao tác chèn sau này có thể thay status, khiến script mất lỗi thật.

### 10.2. Chụp status không đồng nghĩa khẳng định output đúng

Ngay cả khi `rc=0`, output có thể thiếu file, sai schema hoặc không đáp ứng quy tắc nghiệp vụ. Nếu chất lượng output là điều kiện thành công, batch phải **kiểm tra output riêng** và chọn mã thoát tổng hợp theo contract.
## 11. Bẫy mở rộng %ERRORLEVEL% bên trong khối ngoặc

CMD có quy tắc parse và mở rộng `%NAME%` khác với nhiều ngôn ngữ. Đặc biệt, trong nhóm lệnh `(...)`, việc mở rộng phần trăm có thể diễn ra **khi cả khối được phân tích**, trước khi các lệnh bên trong thực thi.

~~~bat
@echo off
set "result=before"

(
    set "result=after"
    echo Inside block: %result%
)

echo After block: %result%
~~~

Trong batch thông thường, dòng bên trong khối có thể in `before` dù đã có lệnh `set "result=after"` trước đó. Dòng sau khối thường thấy `after`.

### 11.1. Chụp ERRORLEVEL trong ngoặc có thể chụp giá trị cũ

~~~bat
@echo off

rem Minh họa lỗi parse-too-early:
(
    some-tool.exe
    set "rc=%ERRORLEVEL%"
)

echo Captured rc=%rc%
~~~

`%ERRORLEVEL%` có thể được mở rộng **trước khi tool chạy**, vì CMD parse khối cùng lúc. Khi cần đọc status của tool, dễ hiểu nhất là chạy tool và chụp status ở **những dòng riêng ngoài khối**:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" exit /b %rc%
exit /b 0
~~~

### 11.2. IF (...) ELSE (...) và FOR (...) cũng bị ảnh hưởng

~~~bat
@echo off
set "count=0"

for %%N in (1 2 3) do (
    set "count=%%N"
    echo Value: %count%
)
~~~

Trong batch file, `%%N` là cú pháp biến `FOR`, không giống environment-variable expansion `%count%`. Không lấy cách `%%N` cập nhật ở từng vòng làm bằng chứng các `%NAME%` cũng cập nhật cùng thời điểm.

## 12. Delayed expansion và !ERRORLEVEL!

CMD hỗ trợ **delayed expansion**: khi kích hoạt, `!NAME!` có thể được mở rộng lúc lệnh thực thi bên trong khối.

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "count=0"

for %%N in (1 2 3) do (
    set "count=%%N"
    echo Value: !count!
)

endlocal
exit /b 0
~~~

Kỳ vọng `Value: 1`, `2`, `3` thay vì lặp lại giá trị cũ. Delayed expansion áp dụng cho cách mở rộng biến; không tự làm thay đổi toàn bộ parser CMD như các shell khác.

### 12.1. Dùng !ERRORLEVEL! khi buộc phải xử lý status trong khối

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    some-tool.exe
    set "rc=!ERRORLEVEL!"
    echo Tool returned !rc!
)

endlocal & exit /b %rc%
~~~

Trong ngữ cảnh phù hợp, `!ERRORLEVEL!` lấy trạng thái sau khi tool thực thi, rồi `rc` được chuyển ra khỏi `setlocal`. **Điều kiện:** không để một biến environment có tên `ERRORLEVEL` che status động; xác minh command thực sự cập nhật trạng thái.

### 12.2. Nguy cơ với ký tự !

Khi delayed expansion bật, dấu `!` có thể bị phân tích như dấu mở rộng biến và làm thay đổi text/pathname chứa ký tự này. Đây là rủi ro cho input đến từ bên ngoài:

~~~bat
rem Dùng khi không cần delayed expansion:
setlocal DisableDelayedExpansion
~~~

Không bật delayed expansion cho toàn bộ batch chỉ để tiện một dòng nếu đường dẫn hoặc dữ liệu có thể chứa `!`. Nếu được, tổ chức code để chụp status **ngoài nhóm lệnh**, dễ kiểm soát hơn.

### 12.3. ENDLOCAL & EXIT /B và thời điểm mở rộng

~~~bat
endlocal & exit /b %rc%
~~~

Ở một **dòng độc lập ngoài khối ngoặc**, `%rc%` thường được mở rộng trước khi `endlocal` thực thi. Nhờ đó bạn đưa mã đã chụp trong environment local ra lệnh `exit /b`. Nếu dòng này nằm trong khối ngoặc lớn được parse sớm, nó vẫn có thể đọc nhầm giá trị.

## 13. Không để cleanup che lỗi chính

Một batch có thể chạy công việc chính, ghi log và dọn file tạm. Nếu chỉ truyền status của lệnh cuối, lỗi gốc có thể bị thay bằng mã của cleanup.

~~~bat
@echo off
some-tool.exe
set "work_rc=%ERRORLEVEL%"

echo Main task status: %work_rc%

call cleanup.bat
set "cleanup_rc=%ERRORLEVEL%"

if not "%work_rc%"=="0" exit /b %work_rc%
if not "%cleanup_rc%"=="0" exit /b 9

exit /b 0
~~~

Đây là **chính sách minh họa**: nếu công việc chính lỗi, ưu tiên mã gốc; nếu công việc chính thành công nhưng cleanup lỗi, ánh xạ thành 9. Mã 9 là lựa chọn của ứng dụng, không phải một mã cleanup chuẩn của Windows.

### 13.1. Những chính sách trả status hợp lý

- **Pass-through:** trả nguyên mã của tool hoặc cleanup.
- **Mapping:** ánh xạ các mã gốc sang một tập mã của batch.
- **First failure:** giữ lỗi đầu tiên của workflow có nhiều bước.
- **Severity priority:** chọn lỗi nghiêm trọng nhất nếu đã định nghĩa độ ưu tiên.
- **Aggregate:** báo riêng trạng thái từng bước qua log/manifest và trả một mã tổng hợp.

Không có một công thức duy nhất cho mọi workflow. Điều quan trọng là caller hiểu hợp đồng và script **không đánh tráo lỗi bằng thông báo “Done”**.

### 13.2. Lỗi cleanup có thể quan trọng về bảo mật

Nếu temp file chứa secret không xóa được, một warning có thể chưa đủ. Tùy chính sách, batch phải báo sự cố dọn dẹp riêng và đặt trạng thái cuối là thất bại hoặc cần can thiệp, thay vì luôn exit 0.

### 13.3. Anti-pattern: chỉ truyền trạng thái cuối còn trong CMD

~~~bat
@echo off
some-tool.exe
call cleanup.bat
exit /b %ERRORLEVEL%
~~~

Đoạn này có thể trả trạng thái cleanup chứ không phải công việc chính. Để truyền đúng mã, **chụp status ngay sau mỗi bước cần kiểm tra**, dùng tên `work_rc` và `cleanup_rc` riêng.
## 14. SETLOCAL có thể làm thay ERRORLEVEL

`setlocal` mở phạm vi environment cục bộ trong batch, khôi phục biến khi gặp `endlocal`. Nhưng bản thân `setlocal` cũng có hành vi tác động ERRORLEVEL: khi dùng không tham số so với khi có tùy chọn như `EnableExtensions`/`EnableDelayedExpansion`, status sau lệnh có thể khác.

~~~bat
@echo off
some-tool.exe

rem Chụp status trước các thao tác khác:
set "work_rc=%ERRORLEVEL%"

setlocal EnableExtensions DisableDelayedExpansion
rem Phần xử lý trong local scope.
endlocal

exit /b %work_rc%
~~~

`work_rc` được đặt trước `setlocal` nên còn tồn tại khi rời local scope. Đừng dùng `setlocal` **giữa** lệnh nghiệp vụ và phép chụp status nếu chưa nắm quy tắc ERRORLEVEL của lệnh này.

### 14.1. Khi SETLOCAL ở đầu script

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

some-tool.exe
set "work_rc=%ERRORLEVEL%"

endlocal & exit /b %work_rc%
~~~

`work_rc` chỉ nằm trong local scope, nhưng `%work_rc%` trên dòng `endlocal & exit /b %work_rc%` được mở rộng trước khi `endlocal` chạy. Nhờ đó có thể chuyển mã ra ngoài scope và kết thúc batch.

### 14.2. SETLOCAL không tạo process mới

`setlocal`/`endlocal` làm việc với trạng thái environment của CMD batch, khác với việc khởi chạy CMD child qua `cmd /c`. Nó không phải giải pháp đồng bộ, không tạo bảng job riêng và không quyết định toàn bộ quá trình kết thúc của các process con.

### 14.3. Đừng giả lập status bằng biến ERRORLEVEL

Đặt một environment variable tên `ERRORLEVEL` không đồng nghĩa cập nhật đúng **trạng thái CMD nội bộ**. Nó thậm chí có thể làm `%ERRORLEVEL%` mở rộng ra giá trị giả. Muốn batch trả mã cụ thể, dùng **`exit /b N`**.

## 15. ENDLOCAL & EXIT /B: mẫu chuyển mã gọn

~~~bat
@echo off
setlocal

some-tool.exe
set "rc=%ERRORLEVEL%"

endlocal & exit /b %rc%
~~~

### 15.1. &, && và || khác nhau

| Toán tử CMD | Ý nghĩa |
| --- | --- |
| `A & B` | Thực thi B sau A mà không đòi A thành công |
| `A && B` | Chạy B nếu A thành công theo trạng thái CMD |
| `A || B` | Chạy B nếu A thất bại theo trạng thái CMD |

Vì `endlocal & exit /b %rc%` luôn phải trả `rc`, dấu `&` là có chủ đích; không thay bừa bằng `&&`.

### 15.2. Cẩn thận ở bên trong block

~~~bat
@echo off
setlocal
(
    some-tool.exe
    set "rc=%ERRORLEVEL%"
    endlocal & exit /b %rc%
)
~~~

**Anti-pattern:** `%ERRORLEVEL%` và `%rc%` có thể được mở rộng khi cả khối được đọc, không phản ánh kết quả mới. Đặt việc chụp và trả mã **ngoài block** hoặc thiết kế delayed expansion một cách có kiểm soát.

### 15.3. Chọn một miền giá trị dễ truyền giữa công cụ

Windows process exit codes dùng biểu diễn 32-bit tại API, nhưng các công cụ có thể hiển thị signed/unsigned khác nhau. Với mã ứng dụng, một tập số nhỏ, không âm và được mô tả rõ thường dễ tích hợp với CMD, PowerShell, CI và hệ thống giám sát.

## 16. Nhiều bước: fail-fast, first-failure hay aggregate?

Một batch có thể đi qua ba giai đoạn:

~~~text
Validate input
      |
      v
Transform
      |
      v
Verify output
      |
      v
Return final status
~~~

| Chính sách | Quy tắc | Phù hợp với |
| --- | --- | --- |
| Fail-fast | Dừng ở lỗi đầu tiên | Bước sau phụ thuộc bước trước |
| First failure | Giữ mã lỗi đầu, chạy tiếp bước độc lập | Thu nhiều chẩn đoán |
| Aggregate | Ghi kết quả từng bước và trả mã tổng hợp | Nhiều tác vụ độc lập |
| Severity mapping | Lỗi nghiêm trọng nhất quyết định mã | Hệ thống có mức độ ưu tiên |
| Always cleanup | Dọn tài nguyên rồi trả theo policy | Có staging/file tạm/lock |

### 16.1. Fail-fast với mã chuẩn hóa

~~~bat
@echo off
call validate.bat
if errorlevel 1 exit /b 2

call transform.bat
if errorlevel 1 exit /b 4

call verify.bat
if errorlevel 1 exit /b 5

exit /b 0
~~~

Mẫu này giả định lỗi là **mã dương** theo hợp đồng của ba bước. Nếu một tool có status khác 0 nhưng không dương theo cách CMD so sánh, `if errorlevel 1` không bắt hết; khi đó cần phép kiểm tra khác 0 sau khi chụp giá trị.

### 16.2. Ghi nhận lỗi đầu tiên

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "first_failure=0"

call step_one.bat
set "rc=%ERRORLEVEL%"
if "%first_failure%"=="0" if not "%rc%"=="0" set "first_failure=%rc%"

call step_two.bat
set "rc=%ERRORLEVEL%"
if "%first_failure%"=="0" if not "%rc%"=="0" set "first_failure=%rc%"

endlocal & exit /b %first_failure%
~~~

`first_failure` được giữ nếu bước sau thành công. Chỉ chạy tiếp bước hai khi **hai bước đủ độc lập**; nếu bước sau cần output hợp lệ của bước trước thì fail-fast an toàn hơn.

### 16.3. Exit code chỉ chứa một phần kết quả

Một integer không mô tả đủ lỗi của từng bước, cleanup, output và thời gian. Dùng log hoặc báo cáo có schema để nêu chi tiết; mã thoát là tín hiệu ngắn gọn giúp caller chọn nhánh.
## 17. Mã thoát phải đi qua từng lớp điều phối

Một workflow có thể gồm:

~~~text
CI / Task Scheduler / parent program
               |
               v
           cmd.exe /c
               |
               v
            top.bat
               |
       call middle.bat
               |
        call leaf.bat
               |
      exit /b leaf_status
~~~

Để caller ở trên cùng thấy mã đúng, **mỗi lớp phải chuyển nguyên hoặc ánh xạ lỗi**. Chỉ một batch trung gian `exit /b 0` vô điều kiện là đủ để che một lỗi xảy ra sâu hơn.

### 17.1. Ba file ví dụ trong cùng thư mục lab

`leaf.bat`:

~~~bat
@echo off
exit /b 7
~~~

`middle.bat`:

~~~bat
@echo off
call leaf.bat
set "leaf_rc=%ERRORLEVEL%"
exit /b %leaf_rc%
~~~

`top.bat`:

~~~bat
@echo off
call middle.bat
set "middle_rc=%ERRORLEVEL%"
exit /b %middle_rc%
~~~

Kỳ vọng: `7` được truyền từ leaf qua middle tới top, giả sử các file đều tồn tại, chạy đúng interpreter và không có environment variable `ERRORLEVEL` che status động.

### 17.2. Một lớp trả 0 có thể che toàn bộ lỗi

~~~bat
@echo off
call leaf.bat
echo Leaf finished.
exit /b 0
~~~

Đoạn này cố ý **bỏ qua kết quả leaf** và báo thành công cho caller. Nếu không phải chính sách sản phẩm, đây là bug mà dòng “Leaf finished” không sửa được.

### 17.3. CALL dùng khi cần chạy tiếp ở batch caller

Nếu `middle.bat` gọi `leaf.bat` mà không dùng `call`, luồng có thể được chuyển hẳn sang leaf và không quay lại các dòng chuyển mã. Đừng chỉ thay một chữ `call` rồi kết luận đủ: **nội dung code sau call** vẫn phải chụp và truyền status đúng.

## 18. CMD /C: trả mã từ một CMD process con

`cmd /c` thực thi một command rồi kết thúc CMD process đó. Trong một CMD khác, có thể thử:

~~~bat
@echo off
cmd /d /c "call top.bat"
set "child_rc=%ERRORLEVEL%"

echo Child CMD status=%child_rc%
exit /b %child_rc%
~~~

- `/d` tắt CMD AutoRun ở những tình huống phù hợp, giúp phép thử ít bị startup code ảnh hưởng.
- `/c` thực thi rồi kết thúc interpreter con.
- `call top.bat` làm rõ luồng batch.
- Status được chụp **ngay sau khi CMD con rời process**.

### 18.1. CMD /K không phù hợp để chờ mã cuối của một tác vụ một lần

`cmd /k` thực thi command nhưng tiếp tục giữ shell. Bên gọi không nhận mã kết thúc của process đó cho đến khi CMD thực sự đóng. Với automation một lần, `cmd /c` thường giúp kiểm soát vòng đời tốt hơn.

### 18.2. Quoting qua nhiều lớp cần kiểm thử riêng

`cmd /c` có quy tắc đặc biệt đối với chuỗi có dấu nháy và đường dẫn chứa khoảng trắng. Không ghép quote bằng trực giác khi gọi từ CMD rồi PowerShell hoặc khi có ký tự `&`/`%`/`!`. Bắt đầu lab trong directory có path đơn giản, sau đó kiểm thử nguyên invocation mà ứng dụng thực tế sẽ sử dụng.

## 19. Bên gọi là PowerShell: xem $LASTEXITCODE

Khi PowerShell chạy một native executable, biến `$LASTEXITCODE` thường lưu exit code của chương trình native vừa kết thúc. Một CMD child được gọi từ PowerShell cũng là chương trình native:

~~~powershell
# Chạy trong thư mục lab có top.bat.
& $env:ComSpec /d /c 'call top.bat'

$childExit = $LASTEXITCODE
"CMD child returned $childExit"
~~~

`$env:ComSpec` thường là đường dẫn CMD executable trên Windows; nếu môi trường bị tùy chỉnh cần kiểm chứng nó trỏ tới executable đáng tin.

### 19.1. $LASTEXITCODE khác $?

- `$LASTEXITCODE`: giá trị exit code được lưu sau lệnh native phù hợp, **có thể tồn tại từ một lệnh native trước đó** nếu các lệnh sau không cập nhật nó.
- `$?`: giá trị boolean về trạng thái thành công của **lệnh/pipeline PowerShell ngay trước**; có thể thay đổi khi bạn chạy thêm một lệnh khác.

Không dùng `$?` sau nhiều `Write-Host`/`Get-Item` để suy exit code của CMD child đã chạy từ trước. Chụp `$LASTEXITCODE` **ngay sau lệnh native**.

### 19.2. PowerShell wrapper cần chủ động chuyển mã

Nếu entry point là một script PowerShell gọi CMD batch rồi kết thúc, cần nêu hợp đồng mã trả:

~~~powershell
& $env:ComSpec /d /c 'call top.bat'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "Batch failed with status $rc"
}

exit $rc
~~~

`exit $rc` truyền mã từ PowerShell wrapper ở ngữ cảnh entry point phù hợp. Cân nhắc không dùng `exit` bên trong function/library để tránh kết thúc cả script/session ngoài ý định.

### 19.3. Không suy mã từ một dòng stdout

Batch có thể in `OK` và trả status `7`, hoặc in `ERROR` nhưng trả 0. PowerShell phải kiểm tra **exit code** và **output** theo hai điều kiện độc lập nếu cả hai có ý nghĩa đối với nghiệp vụ.

## 20. CI, scheduler và công cụ gọi batch

Một CI runner có thể khởi chạy `cmd /c ...`, PowerShell, một build tool hoặc giao thức process API. Bất kỳ lớp nào cũng có thể thêm logic sau script chính, vì vậy **đừng giả sử** dòng cuối của batch quyết định toàn bộ kết quả CI nếu wrapper trung gian cố tình đổi mã.

### 20.1. Mẫu batch entry point cho CI

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

call build-step.bat
set "build_rc=%ERRORLEVEL%"

if not "%build_rc%"=="0" (
    echo Build failed with status %build_rc% 1>&2
)

endlocal & exit /b %build_rc%
~~~

Status được chụp sau bước build, được sử dụng để in diagnostic và trả ra khỏi scope local. Khi chạy trong `cmd /c` hoặc runner hỗ trợ, caller có thể thấy kết quả.

### 20.2. Task Scheduler có Last Run Result, nhưng phải hiểu nguồn

Windows Task Scheduler có thông tin như **Last Run Result** cho tác vụ. Giá trị quan sát được có thể liên quan mã của action process hoặc mã trạng thái riêng của scheduler. Nếu action khởi chạy `cmd.exe`, giá trị process cần đối chiếu là của CMD wrapper và batch đã được chuyển mã đúng.

Không suy mọi giá trị hiển thị trong scheduler là “mã lỗi của lệnh thứ ba trong file batch”. Hãy xem đúng command line, account chạy, working directory, log và trạng thái process.

### 20.3. START có thể tạo process độc lập

Một batch dùng `start ...` để tạo process mới có thể **không đợi** tác vụ con hoàn thành. Khi đó batch trả thành công từ bước tạo process **không chứng minh child đã hoàn tất công việc**.

`start /wait` có thể cho phép chờ trong những trường hợp phù hợp, nhưng phải xem chính xác loại ứng dụng, cách gọi và cách lấy status trên Windows phiên bản đích. Nếu cần status đáng tin, ưu tiên chạy trực tiếp, dùng API quản lý process hoặc supervisor có cơ chế chờ/thu exit code rõ.

## 21. Toán tử &&, || và pipeline không thay thế một chính sách mã thoát

CMD hỗ trợ nối lệnh:

~~~bat
call validate.bat && call build.bat
~~~

Điều này thường chỉ chạy build nếu validate được coi là thành công. Nhưng đừng nhầm toán tử điều kiện với một **bảng kết quả của tất cả bước**.

### 21.1. A && B || C không phải IF ELSE tổng quát

~~~bat
call validate.bat && call build.bat || echo Something failed
~~~

Nhánh cuối có thể chạy vì validate thất bại **hoặc** vì build thất bại. Nếu cần phân biệt nguồn lỗi, hãy chụp mã của từng command rồi dùng `if`/`goto`/subroutine tường minh.

### 21.2. CMD pipeline không có bảo đảm pipefail như Bash

~~~bat
some-tool.exe | findstr /c:"READY" >nul
set "pipe_rc=%ERRORLEVEL%"
~~~

Status quan sát được sau pipeline thường gắn với **thành phần cuối** (`findstr`) theo cơ chế CMD, không phải một tập đầy đủ status của mọi producer. Tool bên trái có thể thất bại trong khi bên phải vẫn thấy text khớp, hoặc ngược lại.

Nếu cần biết **cả mã của producer lẫn nội dung output**, cân nhắc chạy tool trực tiếp, chụp status ngay, lưu output vào nơi tạm do mình sở hữu rồi parse sau; không giả định pipeline CMD tự tổng hợp mọi lỗi.

### 21.3. Redirection cũng không tự biến text thành status

~~~bat
some-tool.exe >nul 2>nul
set "rc=%ERRORLEVEL%"
~~~

`>nul` và `2>nul` bỏ output đã chỉ định, **không làm chương trình lỗi thành thành công**. Tuy nhiên lỗi mở đích redirect, lỗi I/O hoặc cú pháp command vẫn có thể ảnh hưởng thực thi, nên kiểm tra command và status thật.
## 22. FOR /F đọc output nhưng không tự tạo cơ chế chuyển mã lỗi

`for /f` có thể đọc từng dòng từ file hoặc kết quả một command rồi đưa vào biến vòng lặp. Ví dụ trong batch:

~~~bat
@echo off
for /f "delims=" %%L in ('some-tool.exe') do (
    echo Output line: %%L
)
~~~

Đây là **cơ chế xử lý text output**, không phải API đáng tin để lấy đầy đủ exit status của command nằm trong dấu nháy đơn. CMD có thể tạo một command-processing context khác để thực thi phần bên trong, khiến việc đo ERRORLEVEL của tool từ luồng ngoài không đơn giản như khi chạy trực tiếp.

### 22.1. Tại sao không chỉ kiểm tra ERRORLEVEL sau vòng FOR?

~~~bat
@echo off
for /f "delims=" %%L in ('some-tool.exe') do echo(%%L
echo Status after FOR: %ERRORLEVEL%
~~~

Ngay cả khi đã có output, bạn không nên xem `%ERRORLEVEL%` sau `for /f` là một **bằng chứng được bảo đảm** về exit code của `some-tool.exe` trong command context bên trong. Kết quả còn phụ thuộc lệnh, số dòng, parser và cách CMD xử lý vòng lặp.

### 22.2. Cần cả output và mã thì tách hai bước có kiểm soát

Một hướng thiết kế dễ kiểm tra:

~~~text
Chạy producer trực tiếp
        |
        +--> Ghi stdout vào file tạm thuộc quyền sở hữu
        |
        +--> Chụp ERRORLEVEL ngay sau producer
        |
        +--> Nếu status không hợp lệ: báo lỗi, không parse output như thành công
        |
        +--> Nếu status hợp lệ: parse file và validate dữ liệu
        |
        +--> Dọn temp, trả status tổng hợp
~~~

Đây chỉ là **sơ đồ chính sách**. Khi ghi file thật, còn phải xử lý lỗi mở file, quyền truy cập, encoding, file tạm an toàn, cleanup failure và race. Tránh tự động tạo/xóa file của user trong bài học chỉ để minh họa lỗi status.

### 22.3. FOR /F không phải parser cho mọi định dạng

`for /f` có quy tắc tách token, bỏ dòng trống và xử lý ký tự nhận diện comment/escape mặc định. Nếu output cần giữ nguyên byte, có newline đặc biệt, ký tự `!` hoặc encoding khác, nên dùng API/tool parser phù hợp hơn. Một phép kiểm tra status đúng không tự làm quá trình parse text trở nên lossless.

## 23. Biến môi trường tên ERRORLEVEL có thể che trạng thái động

CMD có dynamic pseudo-variable `%ERRORLEVEL%` khi command extensions phù hợp và environment không có biến cùng tên. Nếu ai đó đặt **environment variable thật** tên `ERRORLEVEL`, phép mở rộng phần trăm có thể đọc giá trị đó thay vì trạng thái mà lệnh vừa đặt.

Ví dụ minh họa rủi ro:

~~~bat
@echo off
set "ERRORLEVEL=not-a-status"

rem Chạy CMD child để có exit code được chọn:
cmd /d /c "exit /b 5"

rem Có thể in chuỗi môi trường đã gán, không phải số 5:
echo Percent expansion: %ERRORLEVEL%

rem IF ERRORLEVEL truy vấn trạng thái nội bộ:
if errorlevel 5 echo Internal ERRORLEVEL is at least 5
~~~

Vì thế, **không** dùng tên `ERRORLEVEL` làm biến ứng dụng. Dùng `rc`, `work_rc`, `child_rc` hoặc `last_tool_code` thay cho tên gây xung đột.

### 23.1. Có nên dùng SET ERRORLEVEL=N để “trả mã”?

Không. `set "ERRORLEVEL=5"` chỉ đặt một environment variable theo ngữ nghĩa `set`, **không tương đương** với `exit /b 5`. Nó có thể khiến debug khó hiểu hơn vì `if errorlevel` và `%ERRORLEVEL%` cho thông tin khác nhau.

### 23.2. IF ERRORLEVEL vẫn cần contract về số

`if errorlevel N` kiểm tra ngưỡng của trạng thái nội bộ, nhưng **không xác nhận mọi mã lớn hơn 0 đều là lỗi nghiệp vụ**. Một công cụ có thể dùng 1 hoặc 2 để nói “đã tìm thấy dữ liệu cần xử lý” hoặc “có thay đổi” — phải đọc contract của công cụ.

### 23.3. Chụp số nguyên an toàn khi bị shadow là vấn đề khác

Nếu môi trường có biến `ERRORLEVEL` bị đặt sẵn từ nguồn không tin cậy, phép `set "rc=%ERRORLEVEL%"` không còn đáng tin. Phần lớn batch nên **từ chối/sửa môi trường bất thường** ở entry point hoặc dùng lệnh kiểm tra internal status theo cách không phụ thuộc biến giả, đồng thời giới hạn mã cần sử dụng. Không khẳng định có một thủ thuật CMD portable xử lý mọi trường hợp shadow + số âm + block expansion.

## 24. Đừng giả định mọi mã khác 0 đều là “failure”

Quy ước 0 thành công, khác 0 thất bại phổ biến, nhưng ý nghĩa chính xác do **từng executable** quyết định.

### 24.1. Ví dụ về robocopy

Một số mã `robocopy` không bằng 0 nhưng **không đại diện lỗi sao chép nghiêm trọng**. Trong nhiều hợp đồng sử dụng Robocopy, mã nhỏ hơn 8 được coi là hoàn thành với những kết quả/trạng thái khác nhau, trong khi **mã từ 8 trở lên** thể hiện có lỗi không sao chép được file.

~~~bat
@echo off
rem VÍ DỤ MINH HỌA - không chạy với dữ liệu thật nếu chưa kiểm tra.
rem robocopy "C:\Source" "C:\Destination" *.txt
rem set "rc=%ERRORLEVEL%"
rem if %rc% GEQ 8 exit /b 4
rem exit /b 0
~~~

Đoạn này là **chính sách ánh xạ**, không phải một yêu cầu sao chép trong bài. Khi áp dụng thật, phải kiểm tra chính xác tài liệu/phiên bản tool, tùy chọn copy/delete và tình trạng dữ liệu.

### 24.2. “Không tìm thấy mẫu” có thể là kết quả bình thường

Một công cụ tìm kiếm text có thể trả 1 khi **không tìm thấy chuỗi**, không nhất thiết là lỗi I/O. Nếu nghiệp vụ chỉ hỏi “có hay không”, mã 1 có thể là một câu trả lời hợp lệ cần phân nhánh riêng.

### 24.3. Cú pháp EXIT /B mang mã, không diễn giải mã

`exit /b N` chỉ chuyển số N qua ranh giới batch/subroutine. Nó **không chuyển** “mã 1 là no match” thành “mã 1 là failure” hay ngược lại. Đó là trách nhiệm của caller hoặc lớp mapping.

## 25. Trường hợp status chưa xác định: hủy, lỗi OS và ứng dụng crash

Một batch bị ngắt giữa chừng không nhất thiết đi đến dòng `exit /b N` cuối cùng. Ví dụ user đóng terminal, hệ điều hành kết thúc process, máy mất nguồn hoặc công cụ bị terminate cưỡng bức.

Khi đó:

- **Không bảo đảm** cleanup trong batch chạy hết.
- **Không bảo đảm** caller nhận đúng một mã do batch tự đặt.
- Một wrapper có thể báo mã do OS hoặc scheduler quy định.
- Trạng thái dữ liệu/output có thể chưa được xác minh.
- Không thể suy đơn thuần từ file log có dòng “Started” rằng công việc đã hoàn tất.

### 25.1. Ctrl+C không phải một mã POSIX chung trên Windows CMD

Đừng áp dụng máy móc quy ước Unix-like 128 + signal number để diễn giải mọi trường hợp Ctrl+C trong CMD/Windows. Console control events, CMD, child program và host có hành vi riêng.

### 25.2. Khi cần độ tin cậy cao phải có giám sát ngoài process

Nếu batch là một bước xử lý quan trọng, supervisor nên lưu thời điểm bắt đầu/kết thúc, deadline, exit code quan sát được, kết quả kiểm tra output và trạng thái recovery. Batch tự đặt `exit /b 0` chỉ là một tín hiệu, không chứng minh transaction hoặc file output thực sự hoàn chỉnh.
## 26. Ví dụ hoàn chỉnh: kiểm tra đầu vào và trả mã rõ ràng

Tệp `verify-input.bat` sau dùng các chính sách đơn giản:

- Không sửa hoặc xóa input.
- Thiếu tham số: `2`.
- Path không tồn tại: `3`.
- `type` không đọc được: `4`.
- Đọc thành công: `0`.
- Trả mã qua cả `call :label` và `endlocal & exit /b`.
- Không dùng `exit` không có `/b`, tránh đóng CMD đang làm việc.

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Entry point: input filename là tham số đầu tiên.
if "%~1"=="" (
    echo Usage: %~nx0 INPUT_FILE 1>&2
    endlocal & exit /b 2
)

if not exist "%~1" (
    echo Input does not exist 1>&2
    endlocal & exit /b 3
)

call :check_readable "%~1"
set "read_rc=%ERRORLEVEL%"

if not "%read_rc%"=="0" (
    echo Input could not be read 1>&2
)

endlocal & exit /b %read_rc%

:check_readable
setlocal DisableDelayedExpansion

rem Chỉ đọc input, không phát dữ liệu ra màn hình.
type "%~1" >nul 2>nul
set "type_rc=%ERRORLEVEL%"

if not "%type_rc%"=="0" (
    endlocal & exit /b 4
)

endlocal & exit /b 0
~~~

### 26.1. Diễn giải luồng thực thi

1. `@echo off` tránh in lại mọi command trong script.
2. `setlocal` bảo vệ môi trường caller khỏi biến nội bộ.
3. `%~1` lấy tham số đầu tiên theo cú pháp CMD, không phải parser pathname đáng tin cho mọi input.
4. Khi thiếu tham số hoặc file không tồn tại, batch trả `2`/`3` ngay.
5. `call :check_readable` gọi subroutine và tạo điểm quay về.
6. `type` thử đọc file, stdout và stderr được chuyển sang `NUL`.
7. Subroutine chụp trạng thái `type` ngay sau lệnh, ánh xạ lỗi thành `4` hoặc thành công thành `0`.
8. Entry point chụp trạng thái subroutine vào `read_rc` trước khi in diagnostic.
9. `endlocal & exit /b %read_rc%` thoát local scope và chuyển mã cuối.

### 26.2. Đây không phải transaction hay validator nội dung

`if exist` và `type` chỉ kiểm tra sơ bộ ở các thời điểm nhất định. File có thể bị thay đổi giữa hai lệnh; `type` không xác thực schema/checksum hoặc bảo đảm file còn khi ứng dụng tiếp tục dùng. Trong ứng dụng thật, mở và xác minh dữ liệu qua API/công cụ chuyên dụng với cơ chế I/O failure phù hợp.

### 26.3. Lưu ý ký tự đặc biệt trong đối số

CMD xử lý `%`, `!`, `^`, `&`, `|` và dấu nháy theo nhiều pha. `CALL` còn có trường hợp phân tích lại command. Vì vậy ví dụ dùng đường dẫn đơn giản trong lab, **không là parser an toàn cho arbitrary input không tin cậy**. Khi yêu cầu dữ liệu phức tạp, dùng PowerShell hoặc API xử lý argument dưới dạng cấu trúc rõ và validate ownership.

## 27. Lab: quan sát mã trả mà không chạm file quan trọng

Tạo **thư mục thực hành mới** và lưu `verify-input.bat` từ mục 26 vào đó. Chạy các lệnh bên dưới chỉ ở thư mục lab, không đặt trùng file có sẵn.

### 27.1. Trường hợp có input đọc được

~~~bat
rem Chỉ thực hiện trong directory lab riêng.
echo Sample input>input-demo.txt

call verify-input.bat input-demo.txt
set "rc=%ERRORLEVEL%"
echo Expected 0, actual=%rc%
~~~

### 27.2. Thiếu tham số

~~~bat
call verify-input.bat
set "rc=%ERRORLEVEL%"
echo Expected 2, actual=%rc%
~~~

### 27.3. Input không tồn tại

~~~bat
call verify-input.bat file-not-created-in-lab.txt
set "rc=%ERRORLEVEL%"
echo Expected 3, actual=%rc%
~~~

Nếu file ví dụ lại tình cờ có thật, status sẽ khác; cần xác minh trạng thái directory trước khi chạy.

### 27.4. Từ CMD process con

~~~bat
cmd /d /c "call verify-input.bat input-demo.txt"
set "rc=%ERRORLEVEL%"
echo Child CMD status=%rc%
~~~

Đây là phép thử mã đã truyền qua **CMD process boundary**.

### 27.5. Từ PowerShell

~~~powershell
# Chạy khi working directory là lab và có cmd.exe đáng tin.
& $env:ComSpec /d /c 'call verify-input.bat input-demo.txt'

$rc = $LASTEXITCODE
"CMD child returned $rc"
~~~

### 27.6. Kết quả mong đợi

| Invocation | Điều kiện | Status |
| --- | --- | --- |
| `verify-input.bat input-demo.txt` | File text đọc được | 0 |
| `verify-input.bat` | Thiếu tham số | 2 |
| `verify-input.bat file-khong-ton-tai.txt` | Không có file | 3 |
| `verify-input.bat file-khong-doc-duoc` | File có nhưng `type` thất bại | 4 |
| `cmd /d /c "call verify-input.bat input-demo.txt"` | CMD con thực hiện thành công | 0 |

Không cần tạo lỗi bằng lệnh destructive như `del`, `rd /s`, `format` hoặc thử đóng terminal bằng `exit`. Trường hợp `4` có thể khó tái hiện ổn định giữa các hệ vì permission/lock/đường dẫn; đủ để nhận biết nhánh qua code review hoặc sandbox riêng.
## 28. Bài tập thực hành và đáp án

### Bài tập A — Ý nghĩa của exit /b 7

~~~bat
@echo off
echo Ready
exit /b 7
~~~

**Hỏi:** Caller thấy “Ready” có nghĩa batch thành công không?

**Đáp án:** Không. Đây là stdout; batch chủ động trả status `7`. Caller phải kiểm tra mã trả theo hợp đồng thay vì suy từ text.

### Bài tập B — EXIT và EXIT /B

**Hỏi:** Vì sao trong batch chạy bên trong CMD tương tác nên ưu tiên `exit /b 3` hơn `exit 3`?

**Đáp án:** `exit /b` rời batch/subroutine, còn `exit` không có `/b` có thể đóng hẳn CMD process đang thực thi. Script nên tránh tự đóng interpreter không thuộc quyền sở hữu của nó.

### Bài tập C — Không có số thì sao?

**Hỏi:** `exit /b` và `exit /b 0` có chắc giống nhau?

**Đáp án:** Không. `exit /b` rời context mà không chủ động gán status mới; `exit /b 0` chủ động trả 0.

### Bài tập D — CALL chuyển status qua lớp con

`worker.bat`:

~~~bat
@echo off
exit /b 5
~~~

`main.bat`:

~~~bat
@echo off
call worker.bat
set "rc=%ERRORLEVEL%"
exit /b %rc%
~~~

**Hỏi:** Với file tồn tại và interpreter phù hợp, main trả mã nào?

**Đáp án:** `5`. `call` cho phép quay về caller, `set` chụp status và `exit /b` chuyển mã đã lưu.

### Bài tập E — Quên CALL

~~~bat
@echo off
worker.bat
echo Back to main
~~~

**Hỏi:** Vì sao không được mặc định dòng echo chạy?

**Đáp án:** Trong batch, gọi batch khác không qua `call` thường chuyển quyền điều khiển sang batch kia. Nếu cần quay lại sau khi worker kết thúc, phải dùng `call worker.bat`.

### Bài tập F — GOTO :EOF và EXIT /B

**Hỏi:** `goto :eof` có tự chỉ định mã trả mới không?

**Đáp án:** Không. Nó rời batch/subroutine context theo cơ chế CMD; muốn gán số cụ thể, dùng `exit /b N`.

### Bài tập G — IF ERRORLEVEL là so sánh nào?

Giả sử ERRORLEVEL nội bộ = 4:

~~~bat
if errorlevel 1 echo A
if errorlevel 4 echo B
if errorlevel 5 echo C
~~~

**Đáp án:** A và B khớp; C không. `if errorlevel N` là so sánh **>= N**, không phải bằng N.

### Bài tập H — Thứ tự các nhánh kiểm tra

**Hỏi:** Vì sao nên kiểm tra `if errorlevel 5` trước `if errorlevel 1` nếu đang phân loại lỗi theo ngưỡng?

**Đáp án:** Vì 5 cũng thỏa ngưỡng 1; kiểm tra ngưỡng thấp trước có thể bắt luôn các mức cao, làm mất độ chính xác của phân loại.

### Bài tập I — Mã âm

**Hỏi:** `if errorlevel 1` có luôn bắt mọi status khác 0 không?

**Đáp án:** Không. Nếu một mã được diễn giải là âm, so sánh `>= 1` không bắt mã đó. Phải hiểu miền giá trị và cách công cụ truyền/mapping status.

### Bài tập J — Expansion sớm

~~~bat
@echo off
set "status=old"
(
    set "status=new"
    echo %status%
)
~~~

**Hỏi:** Tại sao có thể in `old`?

**Đáp án:** `%status%` có thể được mở rộng khi CMD phân tích cả khối ngoặc trước khi lệnh `set` bên trong chạy.

### Bài tập K — Delayed expansion

**Hỏi:** Cách tham chiếu nào giúp đọc giá trị cập nhật trong một vòng `for (...) do (...)` khi delayed expansion đã bật?

**Đáp án:** `!NAME!`. Nhưng phải đánh giá rủi ro đối với input chứa dấu `!` và không bật toàn cục một cách tùy tiện.

### Bài tập L — SETLOCAL che status

Một tool vừa trả 8, script chạy `setlocal` trước khi chụp status.

**Hỏi:** Có thể tiếp tục coi ERRORLEVEL vẫn là 8 không?

**Đáp án:** Không nên. `setlocal` có thể thay ERRORLEVEL. Chụp mã **ngay sau tool**, trước các lệnh khác.

### Bài tập M — ENDLOCAL & EXIT /B

~~~bat
@echo off
setlocal
some-tool.exe
set "rc=%ERRORLEVEL%"
endlocal & exit /b %rc%
~~~

**Hỏi:** Vì sao `rc` vẫn được dùng dù `endlocal` làm mất biến local?

**Đáp án:** `%rc%` được mở rộng trên chính dòng lệnh trước khi `endlocal` thực thi, rồi `exit /b` nhận giá trị đã mở rộng. Điều kiện: không đặt dòng trong khối được parse sớm.

### Bài tập N — Mất lỗi do cleanup

Công việc chính trả 6; cleanup trả 0; batch chỉ dùng `exit /b %ERRORLEVEL%` sau cleanup.

**Hỏi:** Vấn đề là gì?

**Đáp án:** Caller có thể nhận 0 dù công việc chính lỗi. Phải lưu `work_rc` trước cleanup rồi quyết định status cuối theo policy.

### Bài tập O — PowerShell đọc CMD status

~~~powershell
& $env:ComSpec /d /c 'call worker.bat'
$rc = $LASTEXITCODE
~~~

**Hỏi:** Biến nào được dùng để lấy mã của CMD native process?

**Đáp án:** `$LASTEXITCODE` ngay sau lời gọi. `$?` chỉ là boolean cho lệnh/pipeline PowerShell gần nhất, không phải mã nguyên của CMD.

### Bài tập P — CMD pipeline

~~~bat
some-tool.exe | findstr /c:"OK" >nul
set "rc=%ERRORLEVEL%"
~~~

**Hỏi:** `rc` có chắc là mã thoát của `some-tool.exe` không?

**Đáp án:** Không. Sau pipeline CMD, status thường gắn với thành phần cuối; muốn mã producer, chạy và chụp producer trực tiếp theo cấu trúc được kiểm soát.

### Bài tập Q — ERRORLEVEL bị shadow

~~~bat
set "ERRORLEVEL=fake"
cmd /d /c "exit /b 5"
echo %ERRORLEVEL%
~~~

**Hỏi:** Vì sao không được suy dòng echo chắc chắn in 5?

**Đáp án:** Biến environment tên `ERRORLEVEL` có thể che dynamic expansion `%ERRORLEVEL%`. `if errorlevel 5` kiểm tra trạng thái CMD nội bộ theo cơ chế khác.

### Bài tập R — Mã nonzero hợp lệ

Một công cụ sao chép dùng mã `1` để biểu thị có file được sao chép thành công.

**Hỏi:** Có nhất thiết trả `exit /b 1` cho CI và đánh dấu toàn bộ workflow thất bại không?

**Định hướng:** Không tự động. Kiểm tra hợp đồng tool, xác minh output rồi **ánh xạ trạng thái** sang ý nghĩa thành công/thất bại của workflow. Robocopy là ví dụ điển hình cần hiểu mã trước khi gắn với pass/fail.

### Bài tập S — FOR /F và status

**Hỏi:** Nếu đọc stdout bằng `for /f` với command con, có được suy luôn ERRORLEVEL sau vòng là mã gốc của command con không?

**Đáp án:** Không. Vòng lặp và command-processing context có ngữ nghĩa riêng; nếu cần đồng thời output và status, dùng cách gọi trực tiếp và chụp status có kiểm chứng.

### Bài tập T — Điều kiện thành công của bài lab

Script `verify-input.bat` ở mục 26 kiểm tra file tồn tại và đọc được rồi trả 0.

**Hỏi:** Điều này có chứng minh file có schema đúng và không bao giờ thay đổi không?

**Đáp án:** Không. Đây chỉ là kiểm tra I/O sơ bộ ở thời điểm đó. Trạng thái nghiệp vụ cần validation cụ thể, nhất là khi có race hoặc yêu cầu toàn vẹn dữ liệu.
## 29. Bảng tự kiểm tra Đúng/Sai

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Có dòng `echo Success` thì batch tự trả 0” | Sai | Dữ liệu stdout không tự đặt status |
| “`exit /b 3` đặt mã trả 3 cho batch/subroutine” | Đúng | Chỉ định số khi rời context |
| “`exit 3` và `exit /b 3` luôn giống nhau” | Sai | `exit` không /b có thể đóng CMD process |
| “`exit /b` không tham số luôn ép mã về 0” | Sai | Không chủ động đặt con số mới |
| “Đi tới cuối file batch luôn nghĩa là thành công” | Sai | Trạng thái còn phụ thuộc lệnh trước |
| “`call worker.bat` giúp batch cha chạy tiếp” | Đúng | CALL tạo đường trở về |
| “Batch gọi batch khác không CALL luôn chạy tiếp dòng sau” | Sai | Có thể chuyển control sang batch kia |
| “`call :label` và `goto :label` có return address như nhau” | Sai | GOTO chỉ nhảy vị trí |
| “`goto :eof` có tham số đặt exit code” | Sai | Không quy định mã mới |
| “`if errorlevel 3` nghĩa là status đúng bằng 3” | Sai | Kiểm tra >= 3 |
| “Kiểm tra ngưỡng cao trước ngưỡng thấp giúp phân loại” | Đúng | Ngưỡng thấp khớp cả giá trị cao |
| “`if errorlevel 1` bắt mọi status âm” | Sai | Số âm không >= 1 |
| “`%ERRORLEVEL%` có thể bị environment variable cùng tên che” | Đúng | Dynamic expansion phụ thuộc điều kiện |
| “`set ERRORLEVEL=7` giống `exit /b 7`” | Sai | Một cái đặt biến, một cái đặt mã trả |
| “`%NAME%` trong block có thể expand sớm” | Đúng | CMD parse cả khối |
| “Delayed expansion không có rủi ro với dấu !” | Sai | Dữ liệu chứa ! có thể bị biến đổi |
| “`setlocal` không bao giờ ảnh hưởng ERRORLEVEL” | Sai | Có ngữ nghĩa status tùy cách gọi |
| “`endlocal & exit /b %rc%` thường chuyển mã local ra ngoài” | Đúng | Nếu dùng trên dòng phù hợp |
| “Cleanup thành công chứng minh main task thành công” | Sai | Cần giữ status chính |
| “Mọi tool có mã khác 0 đều là thất bại nghiệp vụ” | Sai | Mã tùy hợp đồng từng tool |
| “`cmd /c` có thể chạy command và kết thúc CMD process con” | Đúng | Cho phép caller quan sát status process |
| “`cmd /k` luôn tự kết thúc ngay sau command” | Sai | /k tiếp tục giữ interpreter |
| “PowerShell `$LASTEXITCODE` có thể lưu mã native command” | Đúng | Nên chụp ngay sau lời gọi |
| “PowerShell `$?` là mã nguyên của batch” | Sai | Đó là trạng thái boolean |
| “CMD pipeline tự tổng hợp status của mọi thành phần” | Sai | Không có bảo đảm pipefail như Bash |
| “`FOR /F` tự bảo đảm truyền status của lệnh được đọc” | Sai | Đây chủ yếu là cơ chế parse output |
| “Process bị terminate luôn chạy tới `exit /b` cuối” | Sai | Có thể bị ngắt giữa chừng |
| “Mã 0 chứng minh checksum của output đã đúng” | Sai | Cần validation dữ liệu riêng |
| “Mỗi lớp wrapper phải chuyển hoặc ánh xạ mã khi cần” | Đúng | Một lớp trả 0 vô điều kiện che lỗi |
## 30. Checklist trước khi bàn giao batch

- [ ] Tôi biết caller là CMD tương tác, batch khác, PowerShell, CI, scheduler hay API quản lý process?
- [ ] Tôi hiểu `0 = thành công` là quy ước phổ biến nhưng còn phụ thuộc hợp đồng tool?
- [ ] Tôi không dùng dòng `echo Done` để thay cho exit code?
- [ ] Batch có nhánh thành công chủ động `exit /b 0`?
- [ ] Mỗi nhánh lỗi có `exit /b N` theo bảng mã được mô tả?
- [ ] Tôi không dùng `exit N` để báo lỗi trong batch có thể chạy từ CMD của người dùng?
- [ ] Tôi phân biệt `exit /b` không tham số với `exit /b N`?
- [ ] Tôi biết `goto :eof` không tự chỉ định mã trả mới?
- [ ] Tôi dùng `call` khi batch cha cần chạy tiếp sau batch con?
- [ ] Tôi dùng `call :label` đúng nghĩa subroutine, không nhầm với `goto :label`?
- [ ] Tôi ngăn main rơi xuống các nhãn subroutine phía dưới?
- [ ] Tôi chụp `ERRORLEVEL` ngay sau command quan trọng, trước log/cleanup?
- [ ] Tôi nhớ `if errorlevel N` nghĩa là status **>= N**, không phải đúng bằng N?
- [ ] Khi phân loại ngưỡng, tôi kiểm tra ngưỡng cao trước?
- [ ] Tôi biết `if errorlevel 1` không luôn đồng nghĩa “bất kỳ nonzero”?
- [ ] Tôi không khai báo biến môi trường mang tên `ERRORLEVEL` để chứa status ứng dụng?
- [ ] Tôi không dựa vào `%ERRORLEVEL%` khi có khả năng bị biến cùng tên che?
- [ ] Tôi biết `%NAME%` trong khối `(...)` có thể bị mở rộng trước lúc lệnh chạy?
- [ ] Nếu dùng delayed expansion, tôi đã xét dữ liệu có dấu `!`?
- [ ] Tôi không gọi `setlocal`/lệnh phụ trước khi chụp status cần giữ?
- [ ] Tôi đặt `endlocal & exit /b %rc%` ở vị trí không bị mở rộng sai trong block?
- [ ] Tôi tách `work_rc` và `cleanup_rc` thay vì để cleanup che lỗi chính?
- [ ] Workflow có policy rõ: fail-fast, first-failure, mapping hay aggregate?
- [ ] Bước tiếp theo có an toàn để chạy khi bước trước thất bại?
- [ ] Các lớp batch wrapper trung gian đều chuyển hoặc ánh xạ status?
- [ ] Nếu dùng `cmd /c`, tôi biết caller nhận status của CMD process con?
- [ ] Nếu dùng `cmd /k`, tôi hiểu process chưa kết thúc sau command chính?
- [ ] Nếu gọi từ PowerShell, tôi chụp `$LASTEXITCODE` ngay sau native command?
- [ ] Tôi không coi PowerShell `$?` là mã số nguyên của CMD process?
- [ ] Tôi không dùng pipeline CMD như một cơ chế tổng hợp mọi lỗi producer?
- [ ] Tôi không suy `for /f` tự bảo toàn mã của command chạy bên trong?
- [ ] Tôi đã kiểm tra công cụ nào dùng nonzero như một trạng thái hợp lệ?
- [ ] Đường dẫn có khoảng trắng và ký tự đặc biệt được quote/validate đúng ngữ cảnh?
- [ ] Tôi không dùng input không tin cậy để xây command string tùy ý?
- [ ] Lab chỉ dùng file riêng, không xóa hoặc thay đổi dữ liệu production?
- [ ] Tôi đã kiểm tra thiếu tham số, file không tồn tại và trường hợp đọc lỗi?
- [ ] Tôi không xem `if exist` và status 0 như bằng chứng output toàn vẹn mãi mãi?
- [ ] Tôi đã xét trường hợp CMD/process bị hủy trước dòng `exit /b` cuối?
- [ ] CI/service/scheduler lưu exit code cùng log và kết quả kiểm tra output?
- [ ] Có kiểm thử qua ít nhất hai tầng wrapper và cách caller quan sát kết quả?
- [ ] Tài liệu của script có bảng mã trả, lý do và hướng xử lý tương ứng?

**Kết luận:** để **chuyển mã thoát khi kết thúc batch** đáng tin cậy, hãy sử dụng `exit /b N` một cách có chủ đích, chụp `ERRORLEVEL` ngay sau lệnh quyết định kết quả, và chuyển/ánh xạ mã qua từng lớp `CALL`, subroutine, `cmd /c` và wrapper PowerShell/CI. Đừng quên `if errorlevel N` kiểm tra **ngưỡng**, `%ERRORLEVEL%` có thể bị mở rộng quá sớm hoặc bị environment variable cùng tên che, và `setlocal`/`endlocal` đòi hỏi cách truyền mã phù hợp. Log, cleanup, pipeline và `FOR /F` không tự bảo đảm status của công việc chính. Mã thoát chỉ là **tín hiệu ngắn về trạng thái**; nội dung output, cleanup và các tình huống process bị hủy cần được xác minh bằng hợp đồng nghiệp vụ, thử nghiệm an toàn và cơ chế phục hồi khi cần.
