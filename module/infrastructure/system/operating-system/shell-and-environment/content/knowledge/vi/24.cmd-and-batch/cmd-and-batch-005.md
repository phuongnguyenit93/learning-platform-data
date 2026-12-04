# setlocal, endlocal và phạm vi thay đổi môi trường

Giả sử bạn chạy một tệp `build.cmd`, thêm thư mục công cụ vào `PATH` rồi gọi compiler. Build chạy tốt, nhưng sau đó mọi lệnh trong cửa sổ CMD lại sử dụng thứ tự `PATH` đã bị thay đổi. Một batch khác bật **delayed expansion** để xử lý vòng lặp, nhưng khi kết thúc thì môi trường shell gọi cũng bị ảnh hưởng. Cách giải quyết căn bản là **giới hạn phạm vi thay đổi** bằng cặp lệnh `setlocal` và `endlocal`.

Trong chương **CMD và batch** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích cách `cmd.exe` quản lý các lớp môi trường cục bộ, sự khác biệt giữa biến môi trường của process và thiết lập User/Machine, cách mở rộng `%NAME%` và `!NAME!`, và cách thiết kế batch không làm ô nhiễm phiên gọi. Nội dung gắn với các kiến thức về shell, quoting, `PATH`, đường dẫn, mã thoát, tiến trình và tự động hóa Bash–PowerShell; mọi ví dụ chỉ sử dụng biến `LESSON_DEMO`, thư mục thử hoặc lệnh chỉ đọc trừ khi có ghi chú rõ.

Sau bài, bạn có thể:

- Hiểu **`setlocal` lưu trạng thái môi trường để khôi phục** và `endlocal` trả về lớp trước đó như thế nào.
- Phân biệt **phạm vi trong một batch** với **process environment** và biến được lưu ở User/Machine trên Windows.
- Dùng `setlocal`/`endlocal` lồng nhau, kết hợp `call`, `exit /b` và các nhánh lỗi.
- Biết khi nào cần `EnableDelayedExpansion`, cách parse `%VAR%` theo khối lệnh và những bẫy ký tự `!`.
- Giữ `PATH` và các biến tạm không rò rỉ ra shell gọi; nhận diện những thứ **`setlocal` không tự hoàn tác** như file, CWD hoặc tiến trình con.
- Trả **một kết quả được lựa chọn** từ phạm vi cục bộ ra batch gọi mà không mang theo mọi thay đổi khác.
- Truyền mã thoát, khôi phục directory, quản lý quoting và kiểm tra lỗi trong batch dùng cho CI.
- Đối chiếu cơ chế CMD với PowerShell/Bash, tránh sao chép cú pháp từ shell khác.

## 1. Tư duy về “phạm vi” trước khi viết batch

Trong CMD, biến môi trường là các cặp tên–giá trị gắn với **tiến trình CMD**. Khi CMD mở một chương trình con, child thường nhận một bản sao môi trường tại lúc khởi chạy. Batch file chạy bằng CMD có thể sửa trực tiếp môi trường của CMD đang thực thi nó.

Hãy phân biệt:

| Phạm vi | Ví dụ | Có được `setlocal` kiểm soát? |
| --- | --- | --- |
| Biến environment của CMD hiện tại | `set "APP_MODE=dev"` | **Có**, nếu thay đổi nằm trong phạm vi `setlocal` |
| Cấu hình CMD như delayed expansion và command extensions | `setlocal EnableDelayedExpansion` | **Có**, phục hồi cờ tương ứng khi thoát lớp |
| Giá trị environment được truyền cho child | `cmd /c ...` | Child nhận môi trường tại thời điểm tạo; **không hồi tố** |
| User/Machine environment bền vững | `setx` hoặc API .NET | **Không**; ghi bền vững là thao tác khác |
| Thư mục làm việc hiện tại (CWD) | `cd /d ...` | **Không nên coi là được khôi phục** bởi `endlocal` |
| Tệp, registry, mạng, service, process khác | Xóa/ghi file, gọi tool ngoài | **Không**; cần cleanup/rollback riêng |

**`setlocal` không phải transaction toàn hệ thống.** Nó chủ yếu giúp giới hạn **environment state và một số chế độ của CMD**, không tự hoàn tác mọi tác dụng phụ mà script đã thực hiện.

## 2. Lệnh `set` đơn lẻ không tạo phạm vi cục bộ

Trong một cửa sổ CMD, thử:

```bat
set "LESSON_DEMO=outer"
echo Before: %LESSON_DEMO%
set "LESSON_DEMO=inner"
echo After: %LESSON_DEMO%
```

Giá trị biến thay đổi từ `outer` thành `inner` trong cùng process. Nếu một batch được gọi bằng `call build.cmd` từ phiên CMD này và bên trong có `set "LESSON_DEMO=inner"` mà không `setlocal`, môi trường của phiên CMD gọi có thể còn là `inner` sau khi batch trả điều khiển.

Điều này khác việc dùng `setx`: `set` **không ghi** vào cấu hình User/Machine của Windows. Thay đổi có thể tồn tại trong **CMD hiện tại** cho đến khi bạn gán lại, xóa biến hoặc đóng process, nhưng không đồng bộ sang tất cả cửa sổ CMD khác đã mở.

## 3. `setlocal` mở một lớp environment riêng

Ví dụ tệp `local-demo.cmd`:

```bat
@echo off
set "LESSON_DEMO=outside"
echo Before: %LESSON_DEMO%

setlocal
set "LESSON_DEMO=inside"
echo Inside: %LESSON_DEMO%
endlocal

echo After: %LESSON_DEMO%
```

Kết quả dự kiến:

```text
Before: outside
Inside: inside
After: outside
```

Khi `setlocal` chạy, CMD lưu trạng thái môi trường liên quan để có thể **quay trở lại**. Các thay đổi sau đó chỉ có hiệu lực ở lớp hiện hành. `endlocal` kết thúc lớp này, khôi phục giá trị đã có trước `setlocal`.

Không nhất thiết phải đặt `setlocal` ngay sau `@echo off` trong mọi script, nhưng **đặt ở đầu batch cần cô lập biến** là một quy tắc đơn giản giúp tránh vô tình làm rò `PATH`, biến tạm hoặc chế độ parse.

## 4. `endlocal` khôi phục cả biến bị sửa, tạo mới và xóa

`endlocal` không chỉ khôi phục một biến tên `LESSON_DEMO`. Trong phạm vi cục bộ, CMD có thể sửa, thêm hoặc xóa nhiều biến; khi kết thúc lớp, chúng trở lại trạng thái trước lúc `setlocal`.

```bat
@echo off
set "LESSON_DEMO=original"
set "LESSON_NEW="

setlocal
set "LESSON_DEMO=changed"
set "LESSON_NEW=temporary"
set "LESSON_DEMO="
echo During: [%LESSON_DEMO%] / [%LESSON_NEW%]
endlocal

echo After: [%LESSON_DEMO%] / [%LESSON_NEW%]
```

Ở thời điểm `echo During`, `LESSON_DEMO` không còn trong lớp cục bộ, `LESSON_NEW` có giá trị `temporary`. Sau `endlocal`, `LESSON_DEMO` trở về `original` và `LESSON_NEW` lại không tồn tại (giả định nó chưa có trước khi chạy).

**Lưu ý CMD mở rộng biến rỗng:** một số cách dùng `echo %VAR%` có thể khiến CMD xử lý như lệnh `echo` không có đối số và in trạng thái echo thay vì “chuỗi rỗng”. Khi cần quan sát, dùng dấu bao `echo [%VAR%]`.

## 5. Có thể lồng nhiều `setlocal` theo kiểu ngăn xếp

Mỗi `setlocal` tạo thêm một lớp; mỗi `endlocal` trả lại **lớp gần nhất còn mở**:

```bat
@echo off
set "LESSON_DEMO=level-0"

setlocal
set "LESSON_DEMO=level-1"
echo First: %LESSON_DEMO%

setlocal
set "LESSON_DEMO=level-2"
echo Second: %LESSON_DEMO%

endlocal
echo Back to first: %LESSON_DEMO%

endlocal
echo Back to outer: %LESSON_DEMO%
```

Sơ đồ:

```text
CMD ban đầu                LESSON_DEMO=level-0
  setlocal (lớp 1)         LESSON_DEMO=level-1
    setlocal (lớp 2)       LESSON_DEMO=level-2
    endlocal               -> level-1
  endlocal                 -> level-0
```

Đây là cấu trúc **LIFO** (*last in, first out*). Nếu bạn đóng sai số lớp, sẽ khôi phục environment ở thời điểm không mong muốn. Với batch dài, hãy xác định rõ mỗi `setlocal` do phần code nào sở hữu, và hạn chế tạo những lớp chỉ dùng để sửa một biến mà không có chiến lược `endlocal`.

## 6. Kết thúc batch mà chưa `endlocal`: có khôi phục tự động

CMD có quy tắc **`endlocal` ngầm** cho các `setlocal` còn mở khi batch kết thúc. Vì vậy:

```bat
@echo off
setlocal
set "LESSON_DEMO=temporary"
echo During: %LESSON_DEMO%
rem Batch kết thúc mà không gọi endlocal tường minh.
```

Thông thường môi trường của CMD gọi được khôi phục khi batch kết thúc.

Nhưng đây **không phải lý do bỏ mọi `endlocal`**: nếu bạn còn cần dùng biến ngoài lớp trước khi hết batch, muốn truyền một output có chủ đích hoặc cần xử lý mã lỗi tường minh, `endlocal` giúp code rõ ràng hơn.

Đặc biệt, việc batch kết thúc không làm hệ điều hành tự xóa file, rollback registry, phục hồi mọi CWD, dừng worker nền hoặc xóa tác dụng phụ của chương trình khác. Đừng đánh đồng **environment cleanup** với **workflow cleanup**.

## 7. `setlocal` còn kiểm soát command extensions và delayed expansion

Ngoài bảo vệ biến, `setlocal` chấp nhận các tùy chọn:

```bat
setlocal EnableExtensions
setlocal DisableExtensions
setlocal EnableDelayedExpansion
setlocal DisableDelayedExpansion
```

Có thể kết hợp:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem Các lệnh tiếp theo chạy trong lớp environment có cấu hình trên.

endlocal
```

Hai cơ chế cần phân biệt:

- **Command extensions:** mở rộng một số tính năng và cú pháp của `cmd.exe` như những biến thể của `if`, `for`, `set` và một số lệnh built-in.
- **Delayed expansion:** cho phép dùng `!NAME!` để lấy giá trị biến trong giai đoạn thực thi thích hợp, thường giải quyết vấn đề `%NAME%` trong khối ngoặc và vòng lặp.

Tùy chọn `Enable...`/`Disable...` áp dụng cho **lớp hiện hành**. `endlocal` phục hồi trạng thái chế độ trước lớp ấy. Đây là lý do một batch có thể bật delayed expansion trong nội bộ mà không bắt phiên CMD gọi phải giữ nguyên cài đặt đó.

**Không mặc định mọi môi trường CMD đã bật command extensions/delayed expansion như nhau.** Code phụ thuộc tính năng nào nên khai báo rõ và kiểm thử trên đúng runtime.

## 8. `%NAME%` được mở rộng khi CMD phân tích lệnh

Ví dụ:

```bat
@echo off
setlocal
set "LESSON_DEMO=before"

(
    set "LESSON_DEMO=after"
    echo Value: %LESSON_DEMO%
)

endlocal
```

Bạn có thể ngạc nhiên khi thấy `Value: before`, dù lệnh `set` ngay phía trên đã gán `after`. Trong batch, CMD có thể **đọc và mở rộng toàn bộ khối ngoặc** như một đơn vị trước khi thực thi từng lệnh bên trong.

Khi gặp khối lệnh `(...)`, `%LESSON_DEMO%` có thể được thay bằng giá trị đang tồn tại **trước khi khối chạy**. Đây là sự khác biệt giữa **thời điểm parse** và **thời điểm thực thi**, không phải một lỗi của `setlocal`.

Phạm vi và thời điểm mở rộng là hai chủ đề khác nhau:

1. `setlocal` quyết định **giá trị biến nào sẽ được phục hồi khi kết thúc lớp**.
2. Cơ chế mở rộng `%VAR%` quyết định **giá trị nào được chèn vào lệnh tại lúc CMD parse**.

Do đó, thêm `setlocal` **không tự sửa** mọi lỗi “biến không thay đổi trong vòng lặp”.

## 9. `!NAME!` và delayed expansion cho các khối vòng lặp

Với delayed expansion được bật:

```bat
@echo off
setlocal EnableDelayedExpansion

set "COUNT=0"
for %%N in (1 2 3) do (
    set /a COUNT+=1 >nul
    echo Iteration %%N: !COUNT!
)

echo Final inside local scope: !COUNT!
endlocal
```

Ví dụ được lưu dưới dạng **file `.cmd`**, vì trong batch, biến vòng lặp dùng `%%N`; nếu gõ `for` trực tiếp ở prompt CMD, cú pháp biến vòng lặp thường là `%N`.

Trong mỗi vòng, `!COUNT!` được mở rộng ở thời điểm phù hợp để nhìn thấy giá trị `COUNT` vừa tăng, thay vì cố định giá trị ban đầu của khối theo quy tắc `%COUNT%`.

Nhưng delayed expansion có một bẫy lớn: nếu input chứa ký tự `!`, CMD có thể xử lý hoặc làm mất một phần dữ liệu tùy cách lệnh được parse. Không bật `EnableDelayedExpansion` bừa bãi khi xử lý **tên file, password, token hoặc nội dung người dùng** có dấu chấm than.

## 10. Giới hạn phạm vi delayed expansion ở đúng đoạn cần thiết

Một thiết kế đơn giản là:

```bat
@echo off
setlocal DisableDelayedExpansion

rem Xử lý dữ liệu bên ngoài khi delayed expansion đang tắt.
set "LESSON_DEMO=hello!"

setlocal EnableDelayedExpansion
set "COUNT=0"
for %%N in (1 2 3) do (
    set /a COUNT+=1 >nul
    echo !COUNT!
)
endlocal

rem Lớp bên ngoài trở lại DisableDelayedExpansion.
echo Safe variable in outer scope: %LESSON_DEMO%

endlocal
```

Mẫu minh họa này dùng nội dung cố định `hello!` để làm rõ ý tưởng; nó **không phải parser an toàn cho dữ liệu tùy ý**. Với input có `&`, `|`, `<`, `>`, `^`, dấu nháy và `%`, vẫn phải xét parsing/quoting riêng.

Điểm quan trọng: có thể **dùng `setlocal` lồng nhau để bật delayed expansion chỉ tại khối xử lý số liệu**, rồi `endlocal` để khôi phục chế độ an toàn hơn cho dữ liệu có `!`.

Với dữ liệu không tin cậy hoặc cấu trúc phức tạp, ưu tiên API hoặc ngôn ngữ có parser rõ ràng thay vì cố “escape mọi thứ” trong batch.

## 11. `setlocal` có thể ảnh hưởng `ERRORLEVEL`

Trong CMD, `ERRORLEVEL` là trạng thái lệnh được lưu trong cơ chế của shell, thường được kiểm tra bằng `if errorlevel N` hoặc biểu thức `%ERRORLEVEL%` khi command extensions phù hợp.

**Một bẫy:** chính lệnh `setlocal` có thể điều chỉnh error level. Theo hành vi CMD được tài liệu hóa, gọi `setlocal` với tùy chọn có thể đặt error level khác với gọi không có tùy chọn. Vì vậy **không nên đọc trạng thái của lệnh quan trọng sau khi đã chạy một `setlocal` khác**.

Ví dụ cần lưu trạng thái ngay sau công cụ thật:

```bat
@echo off
setlocal

rem mytool.exe là tên minh họa, chỉ chạy tool do bạn kiểm soát.
mytool.exe
set "TOOL_RC=%ERRORLEVEL%"

echo Tool exit code: %TOOL_RC%
endlocal
```

Đoạn trên ghi lại error level khi `mytool.exe` vừa kết thúc. Tuy nhiên sau `endlocal`, `TOOL_RC` cũng biến mất vì là biến cục bộ — bài còn phải giải quyết **trả mã lỗi cho caller** ở phần sau.

Ngoài `setlocal`, nhiều built-in/command có thể thay đổi trạng thái lỗi. Hãy lấy `%ERRORLEVEL%` **trước khi chạy các lệnh không liên quan**, và tránh tạo biến môi trường thông thường tên `ERRORLEVEL` vì có thể che cơ chế dynamic pseudo-variable trong một số tình huống.

## 12. Biến môi trường, `ERRORLEVEL` và exit status là ba lớp liên quan

Giả sử compiler thất bại với mã `2`. Cần phân biệt:

- Mã `2` của **tiến trình compiler**.
- Trạng thái lỗi mà **CMD ghi nhận** sau lệnh gọi đó.
- Giá trị `TOOL_RC` mà batch có thể lưu để dùng về sau.
- Exit status cuối cùng mà **batch trả lại cho scheduler/CI**.

Nếu batch chạy nhiều lệnh và cuối cùng `exit /b 0`, CI có thể thấy thành công dù compiler trước đó đã thất bại. Nếu `TOOL_RC` được tạo bên trong `setlocal` rồi bị khôi phục tại `endlocal`, batch cũng có thể quên mã lỗi cần trả.

Vì thế một wrapper đáng tin cậy phải thực hiện:

1. Gọi tool.
2. **Ngay lập tức ghi nhận mã thoát của tool**.
3. Cleanup environment và các tài nguyên khác.
4. **Trả đúng mã thoát** cho batch gọi hoặc CI theo hợp đồng.

`setlocal` giúp bước 3 về environment, nhưng không tự làm bước 2 và bước 4.

## 13. Trả mã thoát sau `endlocal` bằng một dòng ghép lệnh

Mẫu batch wrapper:

```bat
@echo off
setlocal DisableDelayedExpansion

rem Demo trả mã 7, không gây thay đổi hệ thống.
cmd /d /c exit /b 7
set "TOOL_RC=%ERRORLEVEL%"

endlocal & exit /b %TOOL_RC%
```

Hai phần trên **cùng một dòng vật lý**:

```bat
endlocal & exit /b %TOOL_RC%
```

được CMD parse khi `TOOL_RC` vẫn tồn tại trong lớp cục bộ. Sau khi `%TOOL_RC%` được thay thành `7`, `endlocal` khôi phục môi trường cũ và `exit /b 7` trả mã cho caller. Mẫu phù hợp khi `TOOL_RC` là **mã số nguyên được kiểm soát** lấy từ exit status.

Đừng tách thành:

```bat
rem KHÔNG ĐÚNG để trả biến local sau khi mất:
rem endlocal
rem exit /b %TOOL_RC%
```

Sau `endlocal`, biến `TOOL_RC` có thể đã mất. Cũng **không** áp dụng nguyên cách ghép này cho một chuỗi đầu vào tùy ý, vì ký tự CMD đặc biệt có thể bị phân tích thành mã lệnh.

## 14. Phân biệt `exit /b`, `exit` và cuối batch

```bat
exit /b 3
```

`exit /b N` thường rời **bối cảnh batch hoặc subroutine hiện tại** với mã `N`, không cố ý đóng cả cửa sổ CMD.

Phân biệt:

- `exit /b N`: rời batch/routine hiện tại với mã N theo quy tắc CMD.
- `exit N` không có `/b`: có thể kết thúc **chính process CMD** đang chạy, nguy hiểm nếu chỉ muốn thoát script.
- Kết thúc đến cuối tệp: trả quyền điều khiển nếu kiểu gọi cho phép; các lớp `setlocal` còn mở được khôi phục ngầm.

Trong subroutine gọi bằng `call :label`, `exit /b` thường trả về **vị trí gọi subroutine**, chứ không tự rời toàn bộ batch ngay. Cần biết nó nằm ở cấp nào để tránh tiếp tục một nhánh đã lỗi.

Với CI, phải kiểm tra **mã thoát cuối cùng** bằng chính cách runner gọi script, không chỉ nhìn dòng `done`.

## 15. Trả đúng một biến kết quả ra lớp bên ngoài

Đôi khi batch phải xuất một biến có chủ đích nhưng không để rò các biến tạm:

```bat
@echo off
setlocal DisableDelayedExpansion

set "TEMP_CALC=12"
set "LESSON_RESULT=OK"

endlocal & set "LESSON_RESULT=%LESSON_RESULT%"
exit /b 0
```

CMD mở rộng `%LESSON_RESULT%` **trước khi** `endlocal` khôi phục lớp cũ, sau đó đặt `LESSON_RESULT` ở lớp bên ngoài. `TEMP_CALC` không được xuất nên mất.

Sau `call` từ một batch khác, biến `LESSON_RESULT` có thể tồn tại trong process CMD gọi. Đây là **output qua environment**, khác với output qua stdout, file hoặc mã thoát.

**Cảnh báo:** nếu kết quả đến từ người dùng/file không tin cậy, có ký tự `"`, `&`, `|`, `%`, `!` hoặc xuống dòng, mẫu này có thể bị parse sai hoặc nguy hiểm. Không coi `endlocal & set "X=%X%"` là cách xuất chuỗi tùy ý an toàn. Với dữ liệu bất kỳ, dùng output có schema hoặc API phù hợp.

## 16. Vì sao `endlocal & set ...` khác hai dòng tách rời?

Ví dụ:

```bat
@echo off
set "LESSON_RESULT=outer"
setlocal
set "LESSON_RESULT=inner"
endlocal & set "LESSON_RESULT=%LESSON_RESULT%"
echo Result: %LESSON_RESULT%
```

Trước dòng `endlocal & set ...`, biến có giá trị `inner`. CMD parse cả dòng và thay `%LESSON_RESULT%` bằng `inner`. Sau đó:

1. `endlocal` quay lại lớp ngoài, nơi `LESSON_RESULT=outer`.
2. `set "LESSON_RESULT=inner"` được thực thi ở lớp ngoài.
3. `echo` ở dòng tiếp theo thấy `inner`.

Nếu dùng hai dòng riêng:

```bat
endlocal
set "LESSON_RESULT=%LESSON_RESULT%"
```

thì giá trị trong `%LESSON_RESULT%` đã thuộc **lớp ngoài**, không còn là `inner`. **Thời điểm parse** vừa cho phép xuất một kết quả đã kiểm soát, vừa giải thích tại sao lồng nội dung chưa kiểm tra vào câu lệnh CMD là nguy hiểm.

## 17. `call child.cmd` thường dùng chung CMD process

Tệp gọi:

```bat
rem parent.cmd
@echo off
set "LESSON_DEMO=parent"
call child.cmd
echo After child: %LESSON_DEMO%
```

Tệp được gọi:

```bat
rem child.cmd
@echo off
set "LESSON_DEMO=child"
exit /b 0
```

Với `call child.cmd`, hai batch thường thực thi trong **cùng phiên CMD**. Vì child không dùng `setlocal`, biến thay trong child có thể còn sau khi quyền điều khiển quay lại parent.

Nếu child dùng:

```bat
@echo off
setlocal
set "LESSON_DEMO=child"
exit /b 0
```

thì lớp `setlocal` được khôi phục khi child kết thúc; parent có thể tiếp tục thấy `parent`.

Lưu ý: khi một batch gọi trực tiếp batch khác **không có `call`**, điều khiển có thể **chuyển** sang batch mới thay vì trở lại vị trí gọi. Nếu cần quay lại caller, dùng `call` theo đúng hợp đồng.

## 18. `cmd /c` tạo một process khác với `call`

So sánh:

```bat
@echo off
set "LESSON_DEMO=parent"
cmd /d /c child.cmd
echo After CMD child: %LESSON_DEMO%

set "LESSON_DEMO=parent"
call child.cmd
echo After CALL: %LESSON_DEMO%
```

Nếu `child.cmd` dùng `set "LESSON_DEMO=child"` nhưng **không `setlocal`**:

- `cmd /d /c child.cmd` tạo CMD child process. Nó nhận bản sao environment; thay đổi của child **không quay về** CMD cha.
- `call child.cmd` dùng cùng CMD process theo cơ chế batch call; thay đổi có thể **còn lại** trong parent.

Tùy chọn `/d` của `cmd.exe` tắt các **AutoRun commands** theo cơ chế liên quan, giảm một nguồn cấu hình ẩn khi chẩn đoán. Nó không tạo sandbox và không làm sạch toàn bộ environment được kế thừa.

## 19. `call :label` không tự tạo local scope

CMD cho phép một batch gọi subroutine:

```bat
@echo off
set "LESSON_DEMO=top"
call :ChangeValue
echo After subroutine: %LESSON_DEMO%
exit /b 0

:ChangeValue
set "LESSON_DEMO=from-subroutine"
exit /b 0
```

`call :ChangeValue` **không tự sinh một scope environment**. Vì vậy biến thay đổi trong subroutine có thể được nhìn thấy sau khi quay lại.

Nếu subroutine chỉ cần biến tạm, dùng `setlocal`/`endlocal` cẩn thận. Nếu cần trả kết quả, khai báo cách trả rõ (exit status, biến output có kiểm soát, hoặc dữ liệu trên stdout được parse) thay vì cho mọi biến tạm rò vào caller.

Đừng chuyển nguyên cú pháp `local` của Bash hay scope rules của PowerShell sang CMD: **mỗi shell có mô hình khác nhau**.

## 20. `PATH`: use case điển hình của `setlocal`

Một batch muốn thêm thư mục compiler vào đầu `PATH` chỉ trong quá trình build:

```bat
@echo off
setlocal DisableDelayedExpansion

set "PATH=C:\Tools\Compiler\bin;%PATH%"
where compiler.exe >nul 2>&1
if errorlevel 1 (
    echo ERROR: compiler not available. 1>&2
    endlocal
    exit /b 127
)

echo Tool is available.
endlocal
exit /b 0
```

Đoạn này **chỉ kiểm tra** tên executable minh họa, không tự gọi compiler. Chương trình con được tạo trong phạm vi cục bộ có thể nhận `PATH` tạm. Sau `endlocal`, `PATH` của CMD gọi được khôi phục.

Các lưu ý: `where compiler.exe` không chứng nhận nguồn hoặc phiên bản binary; thư mục thêm vào `PATH` phải đáng tin cậy; `setlocal` không sửa User/Machine Path, không cập nhật process đã chạy và không tự dừng child.

## 21. Child tạo trong local scope có bản sao environment

```text
CMD parent: PATH=original
  |
  +-- setlocal
  |     PATH=temporary
  |     +-- child.exe nhận PATH=temporary khi được tạo
  |
  +-- endlocal
        CMD parent: PATH=original
```

Sau `endlocal`, child **đã được tạo** vẫn có thể thấy `PATH=temporary`. Environment child được hình thành khi process bắt đầu; `endlocal` không sửa environment của mọi child.

Nếu child tiếp tục chạy nền hoặc sinh process cháu, nó có thể sử dụng những biến đã kế thừa. **Khôi phục biến ở parent không đồng nghĩa dừng child**. Một workflow muốn đợi worker phải dùng cơ chế giám sát/chờ và cleanup riêng.

## 22. `setlocal` không tự khôi phục current working directory

Một batch có thể đổi CWD bằng:

```bat
@echo off
setlocal
cd /d "%TEMP%"
echo Current directory: %CD%
endlocal
```

`endlocal` **không phải thao tác khôi phục CWD**. Nếu batch đổi thư mục trong cùng CMD process, cần chủ động dùng `pushd`/`popd`:

```bat
@echo off
setlocal

pushd "%TEMP%"
if errorlevel 1 (
    echo ERROR: Cannot change directory. 1>&2
    endlocal
    exit /b 1
)

echo Work in: %CD%
popd
endlocal
exit /b 0
```

`pushd` lưu CWD rồi chuyển tới thư mục mới, còn `popd` quay lại vị trí đã lưu. Khi `pushd` thất bại, **không gọi `popd` như thể đã push thành công**. Với UNC/network path, hành vi `pushd` còn phụ thuộc command extensions, mạng và quyền.

## 23. `%CD%`, `%~dp0` và biến môi trường không cùng nghĩa

Trong batch, những giá trị sau phục vụ các mục đích khác nhau:

| Biểu thức | Ý nghĩa thường gặp |
| --- | --- |
| `%CD%` | Current directory của CMD tại lúc được mở rộng |
| `%~dp0` | Drive và thư mục chứa đường dẫn được cung cấp để gọi chính tệp batch |
| `%TEMP%` | Thư mục tạm từ environment của process |
| `%PATH%` | Danh sách thư mục để tìm executable theo cách tương ứng |

Ví dụ:

```bat
@echo off
setlocal DisableDelayedExpansion
echo Current directory: "%CD%"
echo Batch directory: "%~dp0"
echo Temporary directory: "%TEMP%"
endlocal
```

`%~dp0` là **phép biến đổi tham số batch**, không phải một biến environment có thể dùng tùy ý ở mọi shell. CWD có thể khác thư mục chứa batch, chẳng hạn khi job gọi một file bằng đường dẫn tuyệt đối từ thư mục workspace khác.

Với đường dẫn tương đối như `.\config.ini`, phải xác định nó tương đối với **CWD hiện tại** hay cần được dựng từ vị trí batch. Việc có `setlocal` không giải quyết sự mơ hồ ấy.

## 24. `setx` và thay đổi registry không nằm trong scope cục bộ

Đừng chạy đoạn minh họa sau trên máy đang làm việc chỉ để thử `setlocal`:

```bat
@echo off
setlocal
rem KHONG CHAY:
rem setx LESSON_DEMO persistent-value
endlocal
```

`setx` có tác dụng **ghi biến User/Machine bền vững** theo tùy chọn của nó, không phải thay Process value đơn thuần như `set`. `endlocal` **không hoàn tác** việc ghi User/Machine.

Tương tự, khi một script trong local scope ghi tệp, đổi registry hoặc gọi PowerShell:

```powershell
# Chỉ mô tả API, không chạy trên cấu hình thật.
# [Environment]::SetEnvironmentVariable(
#     'LESSON_DEMO', 'persistent', 'User'
# )
```

việc thay đổi **nguồn cấu hình ngoài process** vẫn tồn tại sau `endlocal`. Muốn rollback phải xác định đúng phạm vi lưu và xây dựng bước phục hồi riêng.

**Nguyên tắc:** dùng `setlocal` + `set` cho cấu hình một lần chạy; User/Machine chỉ thay khi thật sự cần bền vững và được phép quản trị.

## 25. `setlocal` không làm biến trở thành bí mật

Một biến chỉ tồn tại trong local scope của CMD vẫn có thể được **truyền cho child** tạo ra trong scope đó.

```bat
rem parent.cmd
@echo off
setlocal
set "LESSON_DEMO=visible-to-child"
call child-check.cmd
endlocal
```

```bat
rem child-check.cmd
@echo off
echo Child received: [%LESSON_DEMO%]
```

Hai tệp ở đây là **ví dụ mô tả** để người học tự tạo trong thư mục thử nếu cần; không phải tệp đã có sẵn trong module.

`LESSON_DEMO` có thể được child đọc do kế thừa environment; `endlocal` chỉ giới hạn scope của CMD gọi. **Nó không mã hóa giá trị** và không xóa các bản sao trong child, log, process dump hoặc tool ngoài.

Không in secret ra stdout, stderr, trace, ticket hỗ trợ hoặc lịch sử lệnh. Nếu cần cung cấp token cho chương trình, hãy dùng cơ chế secret manager/credential store và chính sách truyền dữ liệu thích hợp.

## 26. `setlocal` là cú pháp dành cho batch, không phải “export local” chung cho shell

`setlocal` và `endlocal` là những lệnh nội bộ của **`cmd.exe`**, chủ yếu được dùng trong **tệp batch** `.bat` hoặc `.cmd`. Đừng dùng chúng như API có thể chạy độc lập trong mọi shell:

```powershell
# Trong PowerShell, đây KHÔNG phải cú pháp tương đương:
# setlocal
# $env:LESSON_DEMO = 'temporary'
# endlocal
```

Trong PowerShell, `$env:LESSON_DEMO` là biến môi trường của **PowerShell process hiện tại**. Nếu muốn giới hạn thay đổi tạm, bạn có thể lưu giá trị cũ và phục hồi bằng `try/finally`, hoặc tạo một process con với environment riêng:

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'LESSON_DEMO', [EnvironmentVariableTarget]::Process
)

try {
    $env:LESSON_DEMO = 'temporary'
    Write-Output "Value in current process: $env:LESSON_DEMO"
}
finally {
    [Environment]::SetEnvironmentVariable(
        'LESSON_DEMO', $original,
        [EnvironmentVariableTarget]::Process
    )
}
```

Trong Bash, `VAR=value command` hoặc `( ... )` tạo một kiểu phạm vi khác; không có cặp `setlocal`/`endlocal` trong cú pháp Bash thông thường. **Cùng tên khái niệm “scope” không làm các shell có cùng implementation**.

## 27. Cách `for` và `if` kết hợp với delayed expansion

Trong batch, ví dụ bộ đếm:

```bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=0"

for %%I in (one two three) do (
    set /a COUNT+=1 >nul
    echo Step %%I / count !COUNT!
)

echo Total: !COUNT!
endlocal
```

Đây là ví dụ **dữ liệu cố định**, dùng tên không chứa ký tự đặc biệt. Với `%COUNT%` trong khối, giá trị có thể được mở rộng trước khi vòng lặp chạy; `!COUNT!` đọc theo cơ chế delayed expansion phù hợp.

Trong CMD prompt trực tiếp, cú pháp vòng lặp thường là `%I`, còn bên trong file `.cmd` là `%%I`. Đây là bẫy thường gặp khi sao chép một đoạn test từ terminal vào batch.

Với vòng lặp đọc danh sách file hoặc dòng văn bản có `!`, phải thận trọng: delayed expansion có thể làm thay đổi nội dung không tin cậy trong quá trình parse. Một giải pháp có thể là **tắt delayed expansion khi nhận dữ liệu**, chỉ bật trong phạm vi tính toán được kiểm soát, hoặc chọn ngôn ngữ có API dữ liệu phù hợp.

## 28. `if defined` so với việc kiểm tra `%NAME%`

Trong CMD có command extensions, `if defined NAME` kiểm tra việc một biến environment có đang được định nghĩa:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_DEMO=ready"
if defined LESSON_DEMO (
    echo The variable is defined.
) else (
    echo The variable is not defined.
)

endlocal
```

Phép thử này tránh phải nội suy trực tiếp nội dung của biến vào một biểu thức điều kiện, ví dụ kiểu `if "%NAME%"=="..."` dễ bị hỏng khi giá trị có dấu nháy hoặc ký tự điều khiển cú pháp.

Nhưng `if defined` chỉ chứng minh **có biến**, không bảo đảm giá trị có ý nghĩa nghiệp vụ, không rỗng theo cách ứng dụng mong muốn, thuộc đúng định dạng hoặc đến từ nguồn đáng tin. Với dữ liệu cần validation phức tạp, đừng chỉ kiểm tra sự tồn tại rồi chuyển nguyên vào câu lệnh shell.

Windows thường xử lý **tên biến environment không phân biệt chữ hoa/chữ thường**, nên `LESSON_DEMO` và `lesson_demo` không nên được coi là hai biến độc lập trong CMD.

## 29. `if errorlevel N` là phép thử theo ngưỡng

Trong CMD:

```bat
@echo off
setlocal
cmd /d /c exit /b 3

set "RC=%ERRORLEVEL%"
if %RC% GEQ 3 echo Saved error level is at least 3.
if %RC% GEQ 1 echo Saved error level is at least 1.
endlocal & exit /b %RC%
```

Trong ví dụ, `RC` được lưu **ngay sau lệnh thử**. `GEQ` là toán tử so sánh số của `if` khi command extensions phù hợp, giúp kiểm tra bản sao mã lỗi đã lưu mà không phụ thuộc những lệnh ở giữa.

Về ngữ nghĩa, cú pháp `if errorlevel N` kiểm tra trực tiếp error level hiện hành **lớn hơn hoặc bằng N**, không phải phép so sánh đúng bằng N. Đây là nguyên nhân khiến `if errorlevel 1` thường được dùng để phát hiện một nhóm mã lỗi khác 0, nhưng **không phải phép kiểm tra mọi giá trị có thể có theo logic nghiệp vụ**, đặc biệt nếu tool dùng các mã âm hoặc định nghĩa riêng.

Nếu một tool trả mã `1` để chỉ “không tìm thấy record” nhưng `2` là lỗi nghiêm trọng, hãy kiểm tra **mã cụ thể theo hợp đồng**. Sau lệnh chạy, lưu `%ERRORLEVEL%` trước khi các lệnh chẩn đoán/khởi tạo khác có thể thay trạng thái.

Khi dùng `%ERRORLEVEL%` trong khối `(...)`, áp dụng lại quy tắc **parse sớm** đã học. Không đặt một phép đọc mã lỗi trong khối sau nhiều lệnh rồi mặc định nó phản ánh đúng lệnh gần nhất.

## 30. Case study: wrapper build giữ `PATH` sạch và mã lỗi nguyên vẹn

Một wrapper gọi **tool thật được truyền bằng đường dẫn**, thiết lập PATH riêng và trả mã thoát:

```bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" (
    echo Usage: build-wrapper.cmd "C:\Path\To\tool.exe" 1>&2
    endlocal
    exit /b 2
)

set "TOOL_EXE=%~1"
if not exist "%TOOL_EXE%" (
    echo ERROR: tool path does not exist. 1>&2
    endlocal
    exit /b 2
)

set "PATH=C:\Tools\Compiler\bin;%PATH%"

"%TOOL_EXE%" --version
set "TOOL_RC=%ERRORLEVEL%"

endlocal & exit /b %TOOL_RC%
```

Ý định của mẫu:

1. `setlocal DisableDelayedExpansion` ngăn thay đổi process environment bị rò sang caller.
2. `%~1` lấy đối số đầu tiên sau khi bỏ dấu nháy ngoài theo cú pháp batch; `"%TOOL_EXE%"` gọi executable qua đường dẫn có thể chứa khoảng trắng.
3. Tool chỉ được gọi với tham số `--version` cho ví dụ **không thay đổi hệ thống**.
4. Mã thoát của tool được lưu **ngay sau lời gọi**.
5. `endlocal & exit /b %TOOL_RC%` phục hồi environment và trả trạng thái cho runner.

Đây là **wrapper tối giản để học scope**, không phải cơ chế thực thi file tùy ý an toàn từ đầu vào không tin cậy. `if not exist` chỉ kiểm tra đường dẫn hiện diện, **không xác thực executable**, không bảo đảm tập tin vẫn giữ nguyên giữa kiểm tra và chạy. Batch còn có parser phức tạp với `%`, `^`, `&`, `!`; khi đầu vào chưa được tin cậy, nên sử dụng cơ chế process creation với argv tách biệt thay vì nối vào một dòng CMD.

Nếu một build thật cần nhiều bước, cần xác định **lỗi nào là lỗi chính**, khi nào cần cleanup và khi nào phải hủy các tác vụ con. Không gộp lỗi của tool thành `exit /b 0` chỉ vì script đã in thông báo xong.

## 31. Case study: subroutine trả trạng thái mà không rò biến tạm

Mẫu đơn giản:

```bat
@echo off
setlocal

call :CheckValue
set "RC=%ERRORLEVEL%"
echo Subroutine exit code: %RC%

endlocal & exit /b %RC%

:CheckValue
setlocal
set "INTERNAL_ONLY=123"

rem Mô phỏng điều kiện thất bại, không gọi tool ngoài:
cmd /d /c exit /b 4
set "CHECK_RC=%ERRORLEVEL%"

endlocal & exit /b %CHECK_RC%
```

Đường điều khiển:

1. Batch bắt đầu một scope ngoài.
2. `call :CheckValue` gọi routine trong cùng CMD process.
3. Routine tạo **scope riêng** bằng `setlocal`.
4. Routine lưu mã lỗi `4` và phục hồi scope rồi trả `exit /b 4`.
5. Caller lấy mã lỗi tức thì; biến `INTERNAL_ONLY` không tràn vào scope ngoài.
6. Batch kết thúc scope ngoài và trả lại `4` cho nơi gọi.

Với routine có nhiều điểm `exit /b`, hãy chủ động quyết định scope nào phải được đóng và tài nguyên nào cần cleanup trước khi trở về. Quy tắc `endlocal` ngầm khi một batch kết thúc không thay thế kế hoạch cleanup rõ trong các routine phức tạp.

## 32. Case study: xuất một trạng thái đã xác thực, không xuất cả môi trường

Giả sử routine chỉ cần thông báo kết quả `OK` hoặc `FAIL`:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_RESULT=UNKNOWN"

call :Calculate
set "CALC_RC=%ERRORLEVEL%"

echo Routine status: %LESSON_RESULT%
endlocal & exit /b %CALC_RC%

:Calculate
setlocal DisableDelayedExpansion
set "WORK_TEMP=testing"
set "OUT_STATUS=OK"

rem Chỉ xuất một giá trị thuộc tập hằng số đã được kiểm soát.
endlocal & set "LESSON_RESULT=%OUT_STATUS%"
exit /b 0
```

`WORK_TEMP` chỉ tồn tại bên trong routine; `LESSON_RESULT` được cố ý xuất sang scope của batch gọi routine; caller của **toàn bộ batch** vẫn được bảo vệ bởi `setlocal` ngoài.

Đây là một điểm mạnh của việc **phân tầng scope**: subroutine có thể gửi đúng một kết quả đến batch cha, trong khi toàn bộ batch vẫn giữ môi trường của terminal/CI caller nguyên vẹn.

Giới hạn: mẫu dùng `OUT_STATUS=OK` là **giá trị hằng đã kiểm soát**. Nếu dữ liệu đến từ tên file/JSON/CLI argument không tin cậy, không tự chuyển nguyên nó qua `endlocal & set ...`.

## 33. Những bẫy làm rò trạng thái dù đã dùng `setlocal`

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `PATH` của CMD gọi bị thay đổi | `set "PATH=..."` thực hiện trước `setlocal` hoặc sau `endlocal` | Đặt `setlocal` trước mọi thay đổi tạm |
| Biến trong caller vẫn bị sửa | Một subroutine không có `setlocal`, hoặc cố ý `endlocal & set ...` | Xác định rõ biến output nào được phép xuất |
| `!COUNT!` in nguyên dấu chấm than | Delayed expansion chưa bật | `setlocal EnableDelayedExpansion` trong đúng đoạn cần |
| `%COUNT%` không đổi trong vòng `for` | Toàn khối đã được parse trước vòng lặp | Dùng `!COUNT!` có kiểm soát hoặc đổi cấu trúc |
| Tên file chứa `!` bị mất ký tự | Delayed expansion áp lên dữ liệu có dấu `!` | Tắt delayed khi xử lý dữ liệu, tránh nối lệnh |
| Mã lỗi bị thay đổi thành 0/1 ngoài ý muốn | Có lệnh khác hoặc `setlocal` giữa tool và lúc đọc errorlevel | Lưu trạng thái ngay sau tool |
| Mất biến sau `endlocal` | Biến chỉ được tạo ở lớp vừa đóng | Xuất đúng biến được phép, hoặc trả stdout/exit code |
| `endlocal` xong mà vẫn sai CWD | Nhầm environment scope với process CWD | `pushd`/`popd` hoặc phục hồi CWD rõ |
| Child còn dùng `PATH` cũ/tạm | Child đã được tạo trước thời điểm parent đổi môi trường | Hiểu snapshot environment khi tạo process |
| `setx` vẫn có tác dụng lâu dài | `setx` ghi User/Machine, không thuộc phạm vi `setlocal` | Tránh thay đổi bền vững nếu không cần |
| CMD window bất ngờ đóng | Dùng `exit` thay vì `exit /b` | Trả control trong batch bằng `exit /b` |
| Batch caller không chạy tiếp | Gọi batch khác trực tiếp mà không `call` | Dùng `call` khi cần quay lại |

**Một lỗi có thể có nhiều nguyên nhân.** Khi thấy `PATH` sai, trước hết hãy kiểm tra giá trị **trước `setlocal`**, bên trong scope và sau `endlocal`; đừng lập tức sửa User/Machine Path.

## 34. Checklist chẩn đoán phạm vi biến CMD

Khi một batch hoạt động khác giữa terminal và CI, hãy lần lượt kiểm tra:

1. **Interpreter:** file được chạy bằng `cmd.exe`, PowerShell, Windows Terminal profile khác hay thông qua `cmd /c`?
2. **Cách gọi:** caller dùng `call child.cmd`, chạy batch trực tiếp, `cmd /c` hay một CI runner tạo process mới?
3. **Scope:** `setlocal` đầu tiên nằm trước hay sau các lệnh thay environment?
4. **Số lớp:** có `setlocal` lồng nhau; `endlocal` đóng đúng lớp gần nhất không?
5. **Startup flags:** có `EnableExtensions`/`DisableExtensions`, `EnableDelayedExpansion`/`DisableDelayedExpansion` không?
6. **Parse order:** biến đọc trong cùng khối ngoặc với lệnh gán có dùng `%...%` bị mở rộng sớm không?
7. **Ký tự đặc biệt:** dữ liệu có `!`, `%`, `^`, `&`, `|` hoặc dấu nháy gây thay đổi cú pháp không?
8. **Tên biến:** có cùng biến nhưng khác cách viết hoa/thường (thường không tạo hai tên riêng trên Windows) không?
9. **Exit code:** đã lưu errorlevel **ngay sau tool** chưa? Có lệnh khác chạy trước khi lưu không?
10. **Đường trả kết quả:** batch cần truyền giá trị qua biến environment, stdout hay exit status?
11. **`PATH`:** thay đổi là Process Path tạm hay User/Machine Path bền vững?
12. **CWD:** có `cd`, `pushd` hoặc đường dẫn tương đối cần phục hồi không?
13. **Child process:** process còn chạy sau `endlocal` có phải đã kế thừa giá trị tạm không?
14. **CI runner:** nhiều bước có dùng cùng process CMD hay khởi động môi trường mới mỗi step?
15. **Bảo mật:** có vô tình đưa giá trị nhạy cảm vào `echo on`, `set` không đối số, log hoặc argv không?

Mẹo kiểm tra **một biến không nhạy cảm**:

```bat
@echo off
echo Before: [%LESSON_DEMO%]

setlocal
set "LESSON_DEMO=temporary"
echo Inside: [%LESSON_DEMO%]
endlocal

echo After: [%LESSON_DEMO%]
```

Đừng xuất toàn bộ environment bằng `set` trần rồi gửi lên log công khai; token, thông tin cấu hình nội bộ hoặc dữ liệu cá nhân có thể xuất hiện trong đó.

## 35. CI/CD: đừng dùng môi trường phiên làm “cơ sở dữ liệu”

Trong CI, hai step có thể là **hai process CMD riêng** hoặc thậm chí hai máy/container khác nhau. Một biến đặt bằng `set` hoặc `setlocal` trong step A **không tự đến step B**.

Mô hình:

```text
CI step A: cmd /c build.cmd
    setlocal
    set BUILD_MODE=debug
    run tool
    endlocal
    exit /b code

CI step B: cmd /c package.cmd
    environment do runner cung cấp
    không tự biết biến local của step A
```

Muốn truyền output giữa steps, dùng **cơ chế biến/outputs/artifacts chính thức của CI provider**, không dùng `setx /M` như kho lưu trạng thái chung. Việc ghi biến bền vững ở máy runner dùng chung có thể ảnh hưởng job khác và khiến quá trình build không tái hiện được.

Nếu runner cần nhận lỗi build, script phải trả mã khác `0` theo hợp đồng. **`setlocal` phục hồi environment không bảo đảm mã lỗi cuối cùng phản ánh compiler**: cần lưu/đưa mã đúng qua `exit /b`.

## 36. Windows Terminal, PowerShell và CMD không đồng bộ biến Process

Hai tab trong Windows Terminal có thể khởi chạy hai process `cmd.exe` độc lập. Khi tab A chạy:

```bat
set "LESSON_DEMO=tab-A"
```

tab B không tự nhận giá trị ấy, ngay cả khi dùng **cùng tài khoản Windows**. `setlocal` chỉ kiểm soát scope **bên trong một process/batch**, không là cơ chế đồng bộ nhiều cửa sổ.

PowerShell cũng có cách đặt Process environment riêng:

```powershell
$env:LESSON_DEMO = 'powershell-process'
```

Nó không tương đương với một lệnh CMD `set "LESSON_DEMO=..."` đã chạy trong process khác. Một `pwsh` được khởi chạy làm **child của CMD** có thể kế thừa environment tại thời điểm khởi chạy; nếu được mở độc lập, nó nhận environment từ launcher riêng.

**Không gỡ lỗi bằng cách chỉ xem giá trị trong một tab khác.** Hãy đo biến ngay trong process tạo ra lỗi, xác định process parent và cách khởi động.

## 37. Bài tập thực hành

Các bài tập dưới đây nên thực hiện trong **thư mục thử riêng** và dùng các biến bắt đầu bằng `LESSON_`. Không sửa `PATH` User/Machine, không gọi `setx` trên cấu hình thật và không chạy lệnh xóa hoặc dừng process không thuộc quyền quản lý.

**Bài 1 — Trước, trong, sau scope.** Viết batch gán `LESSON_DEMO=outer`, mở `setlocal` và đổi thành `inner`, rồi `endlocal`. In ba giá trị có dấu ngoặc `[...]` và giải thích kết quả.

**Bài 2 — Không có `setlocal`.** Viết `child.cmd` gán `LESSON_DEMO=changed`, rồi dùng `call child.cmd` từ `parent.cmd`. Điều gì xảy ra với biến của parent? Sửa child bằng `setlocal`.

**Bài 3 — Thêm, sửa, xóa.** Trong một lớp `setlocal`, tạo `LESSON_NEW`, sửa `LESSON_DEMO` và xóa `LESSON_OLD`. Sau `endlocal`, dự đoán trạng thái cả ba biến.

**Bài 4 — LIFO.** Mở hai `setlocal` lồng nhau và gán `LESSON_DEMO=first`/`second`. In giá trị sau mỗi `endlocal`. Vì sao lớp gần nhất được khôi phục trước?

**Bài 5 — Kết thúc batch ngầm.** Viết batch có `setlocal` nhưng không có `endlocal` tường minh. Chạy bằng `call` từ CMD caller và kiểm tra trạng thái sau khi batch kết thúc. Nêu vì sao cleanup này không hoàn tác thao tác file.

**Bài 6 — Command extensions.** Tìm hiểu vai trò `EnableExtensions` và `DisableExtensions` trong `setlocal`. Chúng khác `EnableDelayedExpansion` ở chỗ nào?

**Bài 7 — Parse theo khối.** Dự đoán kết quả của `set "LESSON_DEMO=before"` rồi trong `(...)` vừa gán `after` vừa `echo %LESSON_DEMO%`. Giải thích theo thời điểm parse.

**Bài 8 — Delayed expansion.** Dùng `setlocal EnableDelayedExpansion` để đếm ba vòng `for %%I in (...)`. So sánh `%COUNT%` và `!COUNT!` trong khối.

**Bài 9 — Tên file chứa `!`.** Mô tả vì sao bật delayed expansion trên dữ liệu file không tin cậy có thể làm mất/thay đổi ký tự. Thiết kế một quy trình xử lý tắt delayed khi đọc input.

**Bài 10 — Phạm vi chế độ parse.** Dùng hai lớp `setlocal`: lớp ngoài `DisableDelayedExpansion` và lớp trong `EnableDelayedExpansion`. Sau khi đóng lớp trong, chế độ mở rộng nào trở lại?

**Bài 11 — `ERRORLEVEL`.** Chạy `cmd /d /c exit /b 7` trong batch thử. Lưu trạng thái ngay sau command. Vì sao không nên gọi `setlocal` khác trước khi đọc error level?

**Bài 12 — Trả mã lỗi.** Dùng `endlocal & exit /b %TOOL_RC%` để trả `7`. Vì sao tách `endlocal` và `exit /b %TOOL_RC%` thành hai dòng có thể làm mất giá trị?

**Bài 13 — `exit` khác `exit /b`.** Viết giải thích về tác động đến process CMD và caller. Không cố ý thử `exit` không có `/b` trong cửa sổ đang làm việc với dữ liệu quan trọng.

**Bài 14 — Xuất một kết quả.** Tạo `LESSON_RESULT=OK` ở scope cục bộ và dùng `endlocal & set "LESSON_RESULT=%LESSON_RESULT%"`. Xác minh biến tạm khác không rò ra ngoài.

**Bài 15 — Dữ liệu không tin cậy.** Liệt kê ít nhất năm ký tự khiến việc chèn nội dung tùy ý vào `endlocal & set ...` có thể nguy hiểm. Đề xuất kênh truyền kết quả khác cho dữ liệu văn bản tùy ý.

**Bài 16 — `call`.** Tạo `parent.cmd` và `child.cmd`, cho child đổi environment không có `setlocal`. So sánh với child có `setlocal` và giải thích điều khiển quay lại ở đâu.

**Bài 17 — `cmd /c`.** Chạy cùng `child.cmd` qua `cmd /d /c child.cmd` và qua `call child.cmd`. Vì sao chỉ một kiểu có thể thay đổi environment của CMD caller?

**Bài 18 — Subroutine.** Tạo `call :Compute`, bên trong gán `LESSON_TEMP=internal`. Nếu không dùng `setlocal`, biến còn sau khi routine quay lại không? Thiết kế phiên bản không rò.

**Bài 19 — CWD.** Chuyển thư mục bằng `cd /d` bên trong `setlocal`. Giải thích vì sao phải quản lý `pushd`/`popd` riêng. Thử trong thư mục tạm do bạn tạo.

**Bài 20 — `%~dp0`.** Chạy một batch từ thư mục khác với nơi lưu file. In `%CD%` và `%~dp0`; dùng chúng để giải thích vì sao `.\config.ini` có thể tìm sai.

**Bài 21 — `PATH` cục bộ.** Viết batch thêm một thư mục giả định vào `PATH` sau `setlocal`; in những giá trị cần thiết để so sánh trước và sau, nhưng **không dùng `setx`**.

**Bài 22 — Child inheritance.** Giải thích vì sao process con được tạo trong scope có thể tiếp tục dùng biến cũ/tạm sau `endlocal` ở parent. Có thể dùng `endlocal` để dừng child không?

**Bài 23 — `setx`.** Vì sao gọi `setx` trong `setlocal` không biến việc ghi User/Machine thành giao dịch có thể rollback bằng `endlocal`?

**Bài 24 — Secret.** Một script đặt token bằng `set "API_TOKEN=..."` trong local scope. Liệt kê cách token vẫn có thể bị lộ và cơ chế tốt hơn khi chạy CI.

**Bài 25 — Parse `if errorlevel`.** Giải thích sự khác biệt giữa `if errorlevel 3` và phép so sánh mã lỗi đúng bằng `3`. Tại sao phải ghi error level trước những lệnh khác?

**Bài 26 — Wrapper build.** Phân tích case study mục 30: những biến nào được khôi phục, output/mã lỗi truyền ra bằng cách nào, và phần nào **không được `setlocal` hoàn tác**?

**Bài 27 — Subroutine trả lỗi.** Chạy bản thử `:CheckValue` ở mục 31; vì sao caller nhận được mã `4` dù biến `INTERNAL_ONLY` biến mất?

**Bài 28 — Một output được phép.** Trong case study mục 32, `WORK_TEMP` có còn ở batch sau khi `call :Calculate` không? Vì sao `LESSON_RESULT` được phép đi qua một lớp nhưng không nhất thiết rò ra CI caller?

**Bài 29 — CMD và PowerShell.** So sánh `setlocal/endlocal` với `$env:LESSON_DEMO` trong PowerShell và cặp `try/finally` khôi phục environment. Vì sao không thể chép cú pháp từ shell này sang shell kia?

**Bài 30 — Thiết kế tổng hợp.** Thiết kế một batch `run-tests.cmd` có `setlocal`, `DisableDelayedExpansion`, kiểm tra tool, đặt PATH tạm, quản lý CWD bằng `pushd/popd`, thu exit status, chỉ xuất kết quả đã xác thực và trả mã chính xác cho CI. Xây ma trận kiểm thử cho success, tool missing, lỗi giữa chừng, input có khoảng trắng, child vẫn chạy và chạy lặp lại.

## 38. Ghi nhớ

- **`setlocal` lưu một lớp environment cục bộ**, `endlocal` khôi phục lớp gần nhất. Có thể lồng nhiều lớp theo thứ tự **LIFO**.
- **`set` trong CMD tự nó không tạo scope**. Nếu batch sửa `PATH` hoặc biến khác mà không có `setlocal` phù hợp, thay đổi có thể rò vào CMD gọi.
- **Khi batch kết thúc, các lớp `setlocal` còn mở được đóng ngầm**, nhưng không có nghĩa file, registry, CWD, child processes hay tác dụng phụ bên ngoài được rollback.
- **`setlocal EnableDelayedExpansion` và `DisableDelayedExpansion` điều chỉnh chế độ mở rộng**, không chỉ biến môi trường. `endlocal` phục hồi trạng thái chế độ của lớp trước.
- **`%NAME%` có thể được mở rộng khi parse cả khối**, còn `!NAME!` với delayed expansion phù hợp giúp đọc giá trị thay đổi trong vòng lặp.
- **Dữ liệu có dấu `!` và những ký tự đặc biệt CMD** có thể bị xử lý sai. Không bật delayed expansion hay ghép nội dung chưa tin cậy vào lệnh mà thiếu kiểm tra.
- **`call child.cmd` thường dùng chung CMD process với batch caller**, còn `cmd /c` tạo process mới với bản sao environment; `call :label` không tự tạo local scope.
- **`exit /b` dùng để trả quyền điều khiển/mã thoát**, khác `exit` không có `/b` có thể đóng CMD process.
- **Lưu `%ERRORLEVEL%` ngay sau công cụ chính**; không để các lệnh khác che mã lỗi. `if errorlevel N` là kiểm tra **lớn hơn hoặc bằng N**.
- **`endlocal & exit /b %RC%`** là mẫu đưa mã số nguyên đã kiểm soát qua ranh giới scope; **`endlocal & set "OUT=%OUT%"`** có thể xuất một giá trị được lựa chọn, nhưng không an toàn mặc định cho dữ liệu tùy ý.
- **`setlocal` phù hợp nhất cho `PATH` và các biến tạm của một lần chạy**. Việc ghi User/Machine bằng `setx` hoặc API .NET nằm ngoài cơ chế hoàn tác ấy.
- **Khôi phục môi trường khác khôi phục CWD hoặc đóng process con**. Sử dụng `pushd/popd`, chờ/cleanup worker và rollback riêng khi workflow yêu cầu.
- **Trong CI và ứng dụng đa shell, xác định đúng process, interpreter, PATH và contract output**. Không dùng biến local của một step như kho lưu trạng thái giữa các steps.

Hiểu **`setlocal`, `endlocal` và phạm vi thay đổi môi trường** giúp bạn viết batch tự chứa, không phá hỏng cấu hình của CMD caller, không làm thay đổi `PATH` lâu dài và trả kết quả có thể kiểm chứng cho script/CI. Một batch tốt luôn biết **thay đổi nào là tạm thời, thay đổi nào là tác dụng phụ bên ngoài và chính xác điều gì được phép đi qua ranh giới scope**.
