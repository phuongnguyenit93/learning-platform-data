# for, if, call và điều khiển luồng cơ bản

Một tệp `.cmd` có thể kiểm tra sự tồn tại của đầu vào, duyệt hàng trăm file, gọi một tệp batch khác rồi trả kết quả cho CI. Nhưng nếu bạn mang thói quen từ Bash hoặc PowerShell sang **Command Prompt (CMD)**, một script tưởng chừng đơn giản rất dễ sai: `%COUNT%` không đổi trong vòng `for`, `if errorlevel 1` không có nghĩa “bằng 1”, hoặc gọi một `.bat` khác mà quên `call` khiến phần còn lại của script không chạy.

Bài thuộc chương **CMD và batch** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chúng ta tập trung vào ba cấu trúc cốt lõi **`for`**, **`if`**, **`call`**, cùng các công cụ điều khiển luồng như `goto`, `exit /b`, `setlocal`, `endlocal`, `&`, `&&`, `||`. Qua đó người học có thể viết script Windows có đầu vào rõ ràng, xử lý `ERRORLEVEL`, đường dẫn và quoting đúng cách, đồng thời nhận ra khi nào nên chuyển sang PowerShell thay vì cố ép CMD xử lý dữ liệu phức tạp.

> **Phạm vi:** ví dụ viết cho **`cmd.exe` trên Windows**, nhất là file `.cmd`/`.bat`. Chúng không phải cú pháp Bash hoặc PowerShell. Một số phần giả định **command extensions** đang bật; ta sẽ chỉ ra chỗ phụ thuộc. Các ví dụ mặc định chỉ in dữ liệu, đọc thông tin hoặc thao tác trong môi trường process hiện tại, tránh xóa/ghi đè file thật.

## 1. CMD thực thi batch như thế nào?

**CMD** là command interpreter của Windows. Nó đọc lệnh người dùng hoặc nội dung `.cmd`/`.bat`, phân tích các ký tự điều khiển và thực thi lệnh nội bộ hay chương trình bên ngoài.

Các thành phần thường gặp:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Lệnh nội bộ CMD | Do `cmd.exe` thực thi. | `for`, `if`, `call`, `set`, `goto`, `echo`, `exit`. |
| File batch | Danh sách lệnh CMD được thực hiện tuần tự hoặc theo nhánh. | `build.cmd`, `deploy.bat`. |
| Chương trình native | Executable Windows được CMD khởi chạy. | `where.exe`, `findstr.exe`, `robocopy.exe`. |
| Biến môi trường | Chuỗi tên/giá trị trong environment của CMD process. | `%PATH%`, `%TEMP%`, `%ERRORLEVEL%`. |
| Command extensions | Nhóm tính năng mở rộng của CMD, thường bật theo cấu hình mặc định. | `if defined`, `for /f`, `goto :eof`, nhiều biến thể tham số. |
| Delayed expansion | Cơ chế mở rộng biến bằng `!NAME!` tại thời điểm thực thi phù hợp. | `setlocal EnableDelayedExpansion`. |

Trong một file `.cmd`:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Starting
echo Finished

exit /b 0
```

- `@echo off` ẩn việc in chính các dòng lệnh sau đó; **không ẩn output do `echo` tạo**.
- `setlocal` giới hạn thay đổi environment và bật/tắt các chế độ CMD trong phạm vi batch.
- `exit /b 0` rời batch hoặc subroutine hiện tại với mã kết quả `0`, **không đóng toàn bộ CMD gọi** trong ngữ cảnh batch thông thường.

Đừng viết `exit 0` thay cho `exit /b 0` khi bạn chỉ muốn kết thúc một batch được gọi từ terminal: `exit` không có `/b` có thể kết thúc cả process CMD.

### 1.1. `.bat` khác `.cmd` ở đâu?

Cả hai đều là script của CMD trong Windows hiện đại. Tùy phiên bản và đường thực thi, có một số khác biệt lịch sử về hành vi xử lý lỗi và tương thích cũ; tuy nhiên, các cấu trúc chính `for`, `if`, `call`, `goto` và quy tắc phân tích CMD về cơ bản vẫn áp dụng.

Khi viết script mới cho CMD hiện đại, `.cmd` là lựa chọn thông dụng. **Không dùng phần mở rộng `.cmd` như bảo đảm mã portable, an toàn hoặc được chạy trong PowerShell**; chương trình quyết định interpreter vẫn phải là CMD.

### 1.2. Chạy script theo cách tường minh

Từ một CMD đang mở:

```bat
call ".\scripts\demo.cmd"
```

Hoặc mở process CMD con:

```bat
cmd /d /c ""C:\Work Files\scripts\demo.cmd""
```

Đường dẫn trên chỉ minh họa. `/d` vô hiệu AutoRun của CMD con theo cơ chế CMD; `/c` chạy command rồi thoát. Khi nhúng nhiều tầng dấu nháy cho `cmd /c`, phải kiểm tra quy tắc parsing của CMD, không sao chép máy móc từ Bash hoặc PowerShell.

Từ PowerShell, có thể gọi qua executable CMD rõ ràng khi cần:

```powershell
& $env:ComSpec /d /c 'echo CMD is running'
```

Nhưng **cú pháp `for`, `if`, `call` của CMD không trở thành cú pháp PowerShell** chỉ vì được nhập trong terminal PowerShell.

## 2. Bản đồ điều khiển luồng của batch

Ba công cụ chính trả lời ba câu hỏi khác nhau:

- **`for`**: thực hiện lặp lại cùng một lệnh hoặc khối lệnh cho mỗi phần tử/phép đếm.
- **`if`**: chỉ thực hiện nhánh khi điều kiện đúng.
- **`call`**: gọi batch khác hoặc một subroutine `:label` rồi **quay lại nơi đã gọi** theo ngữ nghĩa CMD.

```mermaid
flowchart TD
    A["Batch entry point"] --> B{"IF: đầu vào hợp lệ?"}
    B -->|"Không"| E["Báo lỗi, EXIT /B 2"]
    B -->|"Có"| C["FOR: duyệt các phần tử"]
    C --> D["CALL :HandleOne"]
    D --> F{"ERRORLEVEL thành công?"}
    F -->|"Không"| G["Ghi lỗi / quyết định dừng"]
    F -->|"Có"| H["Phần tử kế tiếp"]
    H --> C
    C -->|"Hoàn tất"| I["EXIT /B 0"]
```

Trong thực tế CMD **đọc và mở rộng biến** ở những thời điểm rất quan trọng. Cùng một dòng logic có thể cho kết quả sai khi nằm trong dấu ngoặc `(...)` nếu bạn chỉ dùng `%VAR%`.

### 2.1. Thứ tự tư duy khi thiết kế batch

1. Định nghĩa **input** và các giá trị hợp lệ.
2. Quyết định cần lặp **một tập tên**, **dải số**, **thư mục**, hay **dòng văn bản**.
3. Đặt điều kiện `if` ở đúng điểm kiểm tra.
4. Tách thao tác lặp lại thành `:subroutine` nếu cần, gọi bằng `call`.
5. Quy định mã thoát `0`/nonzero của từng bước.
6. Xác định biến nào cần đọc **trong cùng một khối ngoặc** để chọn `%VAR%` hay `!VAR!`.
7. Bảo vệ đường dẫn và kiểm tra dữ liệu trước khi gọi external program.

## 3. Cú pháp `for` cơ bản

Một vòng `for` có cấu trúc:

```bat
for %%I in (one two three) do echo Item=%%I
```

**Đây là cú pháp trong file `.bat`/`.cmd`**. Nếu gõ trực tiếp trong **CMD tương tác**, dùng một dấu `%`:

```bat
for %I in (one two three) do @echo Item=%I
```

| Ngữ cảnh | Biến vòng lặp | Ví dụ |
| --- | --- | --- |
| Trong file batch | `%%I` | `for %%I in (A B) do echo %%I` |
| Nhập trực tiếp ở CMD | `%I` | `for %I in (A B) do @echo %I` |
| Trong PowerShell | Không dùng mẫu `%I`/`%%I` của CMD. | `foreach ($i in 'A','B') { $i }` |
| Trong Bash | Không dùng `%%I` của CMD. | `for i in A B; do printf '%s\n' "$i"; done` |

**Lỗi rất thường gặp:** chép `for %I ...` từ CMD tương tác vào file `.cmd` và quên chuyển thành `%%I`; hoặc chép `%%I` vào CMD tương tác rồi gặp lỗi cú pháp.

### 3.1. Một vòng lặp có nhiều lệnh

Trong file batch:

```bat
@echo off
setlocal

for %%I in (alpha beta gamma) do (
    echo Beginning %%I
    echo Finished %%I
)

exit /b 0
```

Dấu ngoặc `(...)` nhóm **nhiều câu lệnh** thành một khối; `do` nhận khối này làm thân vòng lặp. Không cần dấu `{}` kiểu PowerShell/Bash.

Chú ý:

- Các dấu `(` và `)` trong input hoặc dòng `echo` có thể ảnh hưởng parser.
- CMD có các quy tắc escape bằng dấu `^`, nhưng escape/quote không giống Bash.
- `%%I` là **biến thay thế của FOR**, không phải environment variable có tên `I`.
- Output trong thân vòng lặp có thể có nhiều dòng; đó không phải mã thoát.

### 3.2. Vòng lặp qua tên tệp và wildcard

Trong thư mục làm việc phù hợp:

```bat
for %%F in (*.txt) do (
    echo Found: "%%~fF"
)
```

Dấu `*` ở đây được CMD xử lý theo quy tắc **wildcard enumeration** cho vòng `for`. Kết quả phụ thuộc filesystem và thư mục làm việc.

**Không coi mọi trường hợp wildcard không khớp là danh sách rỗng đã được xác minh**; nếu xử lý file thật, kiểm tra path tồn tại/loại file và thiết kế tình huống không có file. Không dùng `for` như một bộ parser pathname an toàn tuyệt đối khi tên file có dấu `!`, `%`, `&`, dấu ngoặc hoặc Unicode.

### 3.3. Không dùng `for` để tự động xóa hàng loạt trước khi thử

Cú pháp có thể kết hợp với lệnh có tác dụng phá hủy:

```bat
rem CHI MINH HOA NGUY CO, KHONG CHAY
rem for %%F in (*.log) do del "%%F"
```

Một wildcard hoặc working directory sai có thể xóa nhầm toàn bộ log. Khi mới học, thay hành động bằng `echo` để xem danh sách mục tiêu, sau đó kiểm tra đường dẫn tuyệt đối, quyền và chính sách retention.

## 4. `for /L`: lặp theo dải số

Trong file batch, `for /L` dùng dạng:

```bat
for /L %%I in (start,step,end) do command
```

Ví dụ:

```bat
@echo off
setlocal

for /L %%I in (1,1,5) do (
    echo Number %%I
)

exit /b 0
```

Kết quả có các số từ 1 tới 5. Bộ ba `(1,1,5)` nghĩa là **bắt đầu 1**, **mỗi bước +1**, **kết thúc ở 5 theo điều kiện giới hạn**.

### 4.1. Bước âm

```bat
for /L %%I in (5,-1,1) do echo Countdown %%I
```

Kết quả trong trường hợp thông thường: 5, 4, 3, 2, 1. Bước âm phù hợp với dải giảm dần; bước dương với dải tăng.

**Không dùng step bằng 0.** Không tạo dải có bounds/step khiến vòng không tiến tới điều kiện dừng; phải xét dữ liệu đầu vào trước khi đưa vào `for /L`.

### 4.2. `for /L` khác đếm phần tử trong array

CMD không có mảng mạnh kiểu giống PowerShell. `for /L` giúp chạy theo số đếm, nhưng không tự cung cấp một collection object. Khi cần xử lý tập đối tượng có cấu trúc, PowerShell với `foreach`/pipeline thường rõ ràng và an toàn hơn.

### 4.3. Đếm trong vòng lặp: tránh `%COUNT%` cũ

Đoạn dễ sai:

```bat
@echo off
setlocal

set "COUNT=0"

for /L %%I in (1,1,3) do (
    set /a COUNT+=1 >nul
    echo COUNT=%COUNT%
)
```

Trong một khối ngoặc, CMD có thể mở rộng `%COUNT%` **một lần khi đọc toàn khối**, nên các dòng `echo` có thể đều in `COUNT=0` dù phép gán đã thay giá trị.

Dùng delayed expansion:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "COUNT=0"

for /L %%I in (1,1,3) do (
    set /a COUNT+=1 >nul
    echo COUNT=!COUNT!
)

exit /b 0
```

`!COUNT!` được mở rộng tại thời điểm phù hợp **trong mỗi lượt thực thi**, nên phản ánh giá trị đã thay. Đổi lại, delayed expansion có thể làm hỏng **dữ liệu chứa `!`** — cần phân tích riêng ở phần 11.

## 5. `for /D`: duyệt thư mục

`for /D` dùng khi mục tiêu là **các thư mục** theo wildcard thay vì các file thường:

```bat
@echo off
setlocal DisableDelayedExpansion

for /D %%D in (*) do (
    echo Directory: "%%~fD"
)

exit /b 0
```

Không có lệnh xóa hoặc di chuyển nào trong ví dụ. `%%~fD` là dạng mở rộng biến `FOR` lấy **đường dẫn đầy đủ** theo quy tắc CMD.

### 5.1. Vì sao phân biệt `/D`?

Nếu muốn lặp qua **folder**, không nên lấy `for %%F in (*)` rồi suy đoán mọi phần tử là folder. Các quy tắc wildcard, loại tệp và khả năng nhìn thấy nội dung có thể khác. `for /D` làm ý định cụ thể hơn.

Đừng quên thư mục có thể biến mất giữa lúc được liệt kê và lúc thao tác. Trước khi ghi/xóa nội dung, xác minh lại loại mục và path.

### 5.2. Tên thư mục có dấu cách

```bat
for /D %%D in (*) do (
    echo "%%~fD"
)
```

Đặt đường dẫn đã mở rộng trong dấu nháy **khi truyền như một argument** cho lệnh khác. Tuy nhiên, quoting CMD không phải bộ bảo vệ hoàn chỉnh trước mọi input có ký tự đặc biệt, nhất là khi đi qua `call` hoặc nhiều lớp parser.

## 6. `for /R`: duyệt đệ quy cây thư mục

Khi cần xét file trong một cây thư mục, CMD có dạng `for /R`:

```bat
@echo off
setlocal DisableDelayedExpansion

for /R "." %%F in (*.txt) do (
    echo File: "%%~fF"
)

exit /b 0
```

Lệnh xét các tệp theo pattern trong cây bắt đầu tại `"."` theo quy tắc CMD. Cần nhớ:

- Không được suy rằng việc liệt kê **chỉ** đọc những gì đã có ở thời điểm vòng bắt đầu; filesystem có thể thay đổi trong lúc chạy.
- Những thư mục lớn hoặc cây sâu có thể làm job mất thời gian.
- Quyền truy cập, symlink/reparse point, network drives và cách liệt kê mục có thể ảnh hưởng kết quả.
- Không tự động dùng `for /R` để **thay thế** công cụ chuyên dụng xử lý file ở quy mô lớn.

### 6.1. Giới hạn phạm vi trước khi chạy

Thay vì duyệt cả ổ đĩa, chỉ ra **thư mục gốc được phép**. Khi debug một script, dùng output chỉ đọc hoặc giới hạn danh sách, tránh đưa ngay `del`/`move`/`ren` vào thân vòng.

Một lệnh lặp đệ quy không phải cơ chế phân quyền: chương trình vẫn chạy với quyền của tài khoản hiện hành và có thể chạm tới nhiều file ngoài ý định nếu root sai.

## 7. `for /F`: đọc dòng văn bản hoặc kết quả lệnh

`for /F` có vai trò khác `for` thường. Nó xử lý **văn bản** lấy từ file, chuỗi hoặc output của một command theo cú pháp và options đặc thù.

Dạng điển hình trong batch:

```bat
for /F "options" %%A in (source) do command
```

Các options thông dụng:

| Option | Ý nghĩa cơ bản |
| --- | --- |
| `tokens=N` | Chọn token thứ N theo delimiter. |
| `tokens=1,2` | Lấy các token tương ứng vào các biến `FOR` liên tiếp. |
| `tokens=1,*` | Lấy token đầu và phần còn lại theo quy tắc parser `for /F`. |
| `delims=,` | Dùng dấu phẩy làm delimiter. |
| `delims=` | Không chia token theo delimiter thông thường, hay dùng khi muốn giữ nội dung dòng. |
| `skip=N` | Bỏ qua N dòng đầu theo cách `for /F` xử lý. |
| `eol=C` | Bỏ qua các dòng có ký tự mở đầu được chọn; mặc định thường là `;`. |
| `usebackq` | Đổi cách diễn giải dấu nháy cho file, chuỗi và command. |

**Không dùng `for /F` như một CSV parser tổng quát.** CSV có trường được quote, dấu phẩy trong giá trị, newline trong trường và escaping riêng; phân chia `delims=,` không thực hiện những quy tắc CSV đó.

### 7.1. Đọc tên tệp có dấu cách nhờ `usebackq`

Ví dụ file `list of names.txt` **giả định tồn tại**:

```bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("list of names.txt") do (
    echo Line: %%L
)

exit /b 0
```

Với `usebackq`, nguồn được đặt trong **dấu nháy kép** được hiểu như **tên file**. `delims=` thường giúp giữ phần nội dung của dòng thay vì chỉ lấy token đầu theo mặc định.

Giới hạn quan trọng:

- `for /F` thường **bỏ qua dòng trống**.
- Một dòng bắt đầu bằng ký tự `eol` có thể bị bỏ qua (mặc định thường `;`).
- Có những giới hạn độ dài dòng/encoding của CMD.
- Dữ liệu có ký tự đặc biệt có thể bị **diễn giải bởi CMD** khi đưa vào `echo`/command.
- Dữ liệu nhị phân hoặc pathname tùy ý chứa ký tự điều khiển không phù hợp với `for /F`.

Nếu mục tiêu là **giữ nguyên từng byte của file** hoặc parse dữ liệu cấu trúc, dùng API/ngôn ngữ phù hợp hơn. `for /F` là công cụ tiện cho text đơn giản, không phải bộ parser an toàn cho mọi loại đầu vào.

### 7.2. Đọc kết quả của một lệnh

Không có `usebackq`, cú pháp nguồn trong **dấu nháy đơn** thường dùng để yêu cầu chạy command con:

```bat
for /F "delims=" %%L in ('ver') do (
    echo OS information: %%L
)
```

Lệnh `ver` chỉ đọc thông tin phiên bản Windows. CMD có thể chạy một command interpreter con để thu output vào vòng lặp; điều này có tác động tới environment và việc báo lỗi.

Với `usebackq`, cú pháp **backquote** thường dùng để phân biệt command:

```bat
for /F "usebackq delims=" %%L in (`ver`) do (
    echo OS information: %%L
)
```

Dấu backquote ở đây **không phải** toán tử command substitution của Bash, cũng không phải escape character của PowerShell. Nó là một phần ngữ pháp nguồn của `for /F` khi `usebackq` hoạt động.

### 7.3. Bảng nhớ dấu nháy của `for /F`

| Không có `usebackq` | Có `usebackq` | Ý định |
| --- | --- | --- |
| `in ('command')` | `in (\`command\`)` | Chạy command và xử lý output. |
| `in ("literal text")` | `in ('literal text')` | Xử lý literal string theo quy tắc `for /F`. |
| `in (file.txt)` | `in ("file name.txt")` | Đọc file; với `usebackq`, dấu nháy kép hỗ trợ tên file có dấu cách. |

Mỗi ví dụ chỉ thể hiện cách phân loại nguồn, không có nghĩa toàn bộ ký tự đặc biệt bên trong sẽ tự được quote đúng cho mọi command con. Khi nguồn có `&`, `|`, dấu nháy hoặc dữ liệu từ người dùng, ưu tiên các API truyền arguments riêng thay vì ghép vào chuỗi command.

### 7.4. `for /F` không báo exit status của command con theo cách đơn giản

Khi dùng `for /F` để parse stdout của một command, số dòng khớp không tự cho biết command con **thành công** hay thất bại. Một command có thể in một dòng lỗi/partial output rồi thoát nonzero; loop vẫn đã xử lý dữ liệu.

Không dùng một vòng `for /F ('command')` làm cơ chế duy nhất để kiểm tra trạng thái triển khai/backup. Với tác vụ quan trọng, cần một cách có thể **thu exit status tường minh** và kiểm tra tính hoàn chỉnh của output.

## 8. Các modifier của biến `FOR` và tham số batch

CMD có cú pháp mở rộng như `%%~fF` trong file batch. Một số dạng hay gặp:

| Dạng trong batch | Ý nghĩa cơ bản |
| --- | --- |
| `%%F` | Giá trị hiện hành của biến `FOR` tên `F`. |
| `%%~F` | Loại bỏ dấu nháy bao ngoài nếu có. |
| `%%~fF` | Đường dẫn đầy đủ theo ngữ nghĩa CMD. |
| `%%~dF` | Phần ổ đĩa. |
| `%%~pF` | Phần đường dẫn thư mục. |
| `%%~nF` | Phần tên file không extension. |
| `%%~xF` | Phần extension. |
| `%%~nxF` | Tên file và extension. |
| `%%~dpF` | Ổ đĩa và thư mục. |
| `%%~zF` | Kích thước file theo quy tắc CMD khi có thể xác định. |

Ví dụ:

```bat
@echo off
setlocal DisableDelayedExpansion

for %%F in ("C:\Example Folder\report.txt") do (
    echo Full: "%%~fF"
    echo Name: "%%~nxF"
    echo Folder: "%%~dpF"
)

exit /b 0
```

Đường dẫn ở đây là **mẫu giả định**; nếu file không tồn tại, một số modifier vẫn xử lý văn bản path, còn những thông tin phụ thuộc metadata như size có thể không có nghĩa hữu ích.

**Không coi modifier `~f` là phép kiểm tra tồn tại hoặc quyền.** Nó biến đổi cách biểu diễn đường dẫn, không tự đảm bảo file đúng/được phép truy cập.

## 9. `if`: rẽ nhánh cơ bản

CMD hỗ trợ các dạng điều kiện như:

```bat
if condition command
if not condition command
```

Một khối nhiều lệnh:

```bat
@echo off
setlocal

set "MODE=test"

if /I "%MODE%"=="test" (
    echo Running in test mode
) else (
    echo Another mode
)

exit /b 0
```

Các điểm cần nhớ:

- `/I` yêu cầu so sánh chuỗi **không phân biệt chữ hoa/thường** ở các dạng `if` tương ứng.
- Các dấu nháy quanh chuỗi là một phần cách lập biểu thức an toàn hơn với khoảng trắng, **nhưng không phải cơ chế sanitize mọi input**.
- `else` trong một cấu trúc block CMD thường phải gắn với dấu đóng/mở ngoặc theo dạng `) else (` chứ không đặt tùy tiện sang một dòng như ngôn ngữ khác.
- CMD có những quy tắc parser đặc biệt với `(`, `)`, `&`, `|`, `<`, `>` và `^`.

### 9.1. Phân biệt chuỗi với số

Với command extensions, CMD có các toán tử so sánh như:

| Toán tử | Ý nghĩa |
| --- | --- |
| `EQU` | Bằng. |
| `NEQ` | Khác. |
| `LSS` | Nhỏ hơn. |
| `LEQ` | Nhỏ hơn hoặc bằng. |
| `GTR` | Lớn hơn. |
| `GEQ` | Lớn hơn hoặc bằng. |

Ví dụ:

```bat
@echo off
setlocal EnableExtensions

set "COUNT=3"

if %COUNT% GEQ 2 (
    echo Count is at least 2
)

exit /b 0
```

Khi cả hai bên biểu thức là số theo quy tắc CMD, phép so sánh có thể được thực hiện như số; với chuỗi hoặc dữ liệu không hợp lệ, kết quả và parser có thể khác kỳ vọng. **Validate dữ liệu số** trước khi chèn input không tin cậy vào một biểu thức `if`.

### 9.2. `if /I` không thay đổi mọi câu lệnh khác

`/I` là tùy chọn của `if` cho so sánh hỗ trợ nó. Nó không làm `for /F` bỏ qua case, không biến wildcard thành regex và không áp dụng cho PowerShell `Where-Object`.

## 10. `if exist` và `if defined`

Hai dạng đặc biệt rất hữu ích trong batch có bật command extensions.

### 10.1. Kiểm tra sự tồn tại của path

```bat
@echo off
setlocal

set "INPUT=C:\Example Folder\sample.txt"

if exist "%INPUT%" (
    echo Input path exists
) else (
    echo Input path does not exist
)

exit /b 0
```

Ví dụ chỉ **kiểm tra**, không đọc hay ghi file. `if exist` có thể dùng với file hoặc thư mục, nhưng không phải một kiểm tra đầy đủ rằng path là **regular file**, đúng format, không phải symlink/reparse point, có quyền đọc, hoặc không bị thay đổi sau bước kiểm tra.

Nếu cần kiểm tra sâu, nên dùng API filesystem của PowerShell/.NET hoặc công cụ có hợp đồng rõ.

### 10.2. `if defined` kiểm tra biến môi trường có giá trị theo CMD

```bat
@echo off
setlocal

set "OPTION=enabled"

if defined OPTION (
    echo OPTION is defined
)

exit /b 0
```

`if defined NAME` dùng **tên biến không bao dấu `%`**. Nó khác:

```bat
if "%OPTION%"=="enabled" echo Correct value
```

Câu đầu hỏi về sự tồn tại/được xác định của biến, câu sau hỏi về **giá trị**.

**Giá trị rỗng** trong CMD có những quy tắc riêng: `set "NAME="` thường **gỡ** biến khỏi environment CMD, nên không nên giả định có thể phân biệt “được định nghĩa nhưng rỗng” giống mọi môi trường lập trình khác.

### 10.3. Kiểm tra tham số đầu vào

Trong file `.cmd`, `%1` là đối số thứ nhất; `%~1` là biến thể bỏ dấu nháy ngoài nếu có.

```bat
@echo off
setlocal

if "%~1"=="" (
    >&2 echo Usage: %~nx0 ^<input-path^>
    exit /b 2
)

if not exist "%~1" (
    >&2 echo Input not found
    exit /b 3
)

echo Input path was found
exit /b 0
```

Chú ý:

- Đầu vào không đáng tin có thể chứa ký tự đặc biệt, dấu nháy hoặc cú pháp có thể ảnh hưởng parser. **`%~1` không phải bộ lọc chống command injection**.
- Ký tự `<`/`>` trong dòng trợ giúp cần được escape (`^<`, `^>`) khi muốn in literal.
- Nếu cần độ an toàn cao với path tùy ý, không nhét dữ liệu chưa kiểm tra trực tiếp vào chuỗi `cmd /c` hoặc `call`.
- Không dùng `if exist` làm bước xác thực duy nhất trước khi xóa/ghi đè.

## 11. `if errorlevel N`: một ngưỡng, không phải phép bằng

Đây là một trong những bẫy quan trọng nhất của CMD.

```bat
if errorlevel 1 echo Status 1 or higher
```

Ở dạng này, `if errorlevel N` kiểm tra **mã lỗi hiện tại có lớn hơn hoặc bằng N** theo ngữ nghĩa CMD, **không phải bằng N**. Vì vậy:

```bat
if errorlevel 2 echo Status is 2 or higher
if errorlevel 1 echo Status is 1 or higher
```

Với status bằng 3, **cả hai điều kiện đều đúng**. Nếu muốn phân loại các mã khác nhau bằng `if errorlevel`, thường kiểm tra **ngưỡng cao trước ngưỡng thấp**.

### 11.1. Ví dụ phân loại mã thoát

```bat
@echo off
setlocal

cmd /d /c exit /b 2

if errorlevel 2 (
    echo Failure class 2 or higher
    exit /b 2
) else if errorlevel 1 (
    echo Failure class 1
    exit /b 1
) else (
    echo Success or status less than 1
    exit /b 0
)
```

Ví dụ dùng CMD con hữu hạn chỉ trả exit code, không sửa file. **Nhưng** đừng suy ra nhánh cuối chỉ gồm “status 0” trong mọi hoàn cảnh: một số chương trình có mã âm hoặc semantics khác. Đối với exact status, có thể lưu giá trị ngay sau command và so sánh, có kiểm soát parser:

```bat
cmd /d /c exit /b 2
set "STATUS=%ERRORLEVEL%"

if "%STATUS%"=="2" echo Exactly two
```

`%ERRORLEVEL%` được CMD hỗ trợ như giá trị động trong những điều kiện phù hợp khi command extensions bật; nếu một biến môi trường tên `ERRORLEVEL` bị tự đặt, hành vi có thể bị che hoặc gây nhầm.

### 11.2. Không so sánh `if errorlevel 0` để xác nhận thành công

Vì ngữ nghĩa là **lớn hơn hoặc bằng 0**, với các mã không âm, `if errorlevel 0` cũng đúng khi exit code là 1, 2, 3...

Muốn kiểm tra code `0`, sử dụng điều kiện **ngược** với ngưỡng 1 khi giả định mã không âm, hoặc lưu chính xác code để so sánh:

```bat
cmd /d /c exit /b 0
set "STATUS=%ERRORLEVEL%"

if "%STATUS%"=="0" (
    echo Exact success code zero
) else (
    echo Other exit status
)
```

Không để một lệnh khác chạy chen giữa **command cần kiểm tra** và việc thu code, vì nó có thể thay `ERRORLEVEL`.

### 11.3. `ERRORLEVEL` là hợp đồng của từng chương trình

Một số native CLI dùng status khác 0 nhưng không phải lỗi kỹ thuật. Ví dụ một công cụ search có thể dùng `1` cho “không có match”, hoặc một utility copy dùng bitmask status.

Vì vậy, script phải đọc tài liệu của **chính công cụ đích**, không suy “mọi `ERRORLEVEL` khác 0 đều là lỗi cần retry”. Đặc biệt không dùng `if errorlevel 1` làm quy tắc duy nhất để phân loại `robocopy` và những công cụ có status bitmask.

## 12. Bẫy mở rộng `%VAR%` trong dấu ngoặc

Xét:

```bat
@echo off
setlocal

set "RESULT=before"

if "A"=="A" (
    set "RESULT=after"
    echo RESULT=%RESULT%
)

echo Now=%RESULT%
exit /b 0
```

Ở các bản CMD thông dụng, `%RESULT%` **trong khối ngoặc** được mở rộng khi toàn khối được đọc/phân tích, trước khi dòng `set "RESULT=after"` chạy. Dòng `echo` trong khối có thể in `before`, còn dòng **ngoài** khối in `after`.

### 12.1. Mẫu sửa bằng delayed expansion

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "RESULT=before"

if "A"=="A" (
    set "RESULT=after"
    echo RESULT=!RESULT!
)

echo Now=!RESULT!
exit /b 0
```

Bây giờ `!RESULT!` phản ánh giá trị cập nhật tại thời điểm thực thi trong khối.

**Không suy rằng delayed expansion luôn nên bật.** Khi dữ liệu là **file name, password, URL hoặc văn bản tùy ý có dấu `!`**, bật delayed expansion có thể làm mất hoặc biến đổi dấu `!`. Đây là bài toán dữ liệu đầu vào, không chỉ vấn đề in giá trị biến.

### 12.2. Khi nào `%VAR%` vẫn phù hợp?

- Khi muốn đọc giá trị **trước khi khối bắt đầu**.
- Khi giá trị được gán **ngoài khối**, và không thay trong khối.
- Trong dòng lệnh đơn giản không có phức tạp parsing.
- Khi `!` của dữ liệu đầu vào cần được giữ nguyên và bạn cố ý để delayed expansion tắt.

Quyết định phải dựa vào **thời điểm mở rộng**, không đơn giản “`!` là cú pháp mới hơn”.

### 12.3. Các pha parser không thể thay bằng một quy tắc đơn giản

CMD còn có quá trình xử lý `^`, `%...%`, `!...!`, ngoặc, quote, redirection và các command đặc biệt. `call` có thể tạo **lượt expansion bổ sung**, còn `for /F` có thể thực thi command con. Vì vậy, một mẹo escape hoạt động ở một dòng `echo` chưa chắc hoạt động trong `call`, trong vòng `for`, hoặc khi chạy qua `cmd /c` lồng nhau.

**Giải pháp an toàn nhất cho input phức tạp thường là tránh ghép chuỗi command nhiều tầng**, dùng PowerShell/.NET hoặc API truyền arguments riêng.

## 13. Quoting và ký tự đặc biệt của CMD

CMD sử dụng các ký tự điều khiển riêng:

| Ký tự | Vai trò thường gặp trong CMD |
| --- | --- |
| `&` | Chạy lệnh tiếp theo bất kể status trước. |
| `&&` | Chạy lệnh sau nếu lệnh trước thành công theo quy tắc CMD. |
| `||` | Chạy lệnh sau nếu lệnh trước thất bại theo quy tắc CMD. |
| `|` | Tạo pipeline giữa các command, thường liên quan process CMD con. |
| `>` / `>>` | Ghi hoặc nối vào file qua stdout. |
| `<` | Đọc stdin từ file. |
| `2>` | Chuyển stderr vào file hoặc thiết bị. |
| `(` / `)` | Nhóm lệnh/điều khiển khối. |
| `^` | Escape ở nhiều ngữ cảnh CMD, nhưng hành vi phụ thuộc parser/quote layers. |
| `%` | Mở rộng environment/batch parameters và biến FOR. |
| `!` | Mở rộng biến theo delayed expansion nếu được bật. |

Ví dụ chỉ in:

```bat
echo One & echo Two
```

CMD chạy hai lệnh `echo` nối tiếp. Nếu bạn định in ký tự `&` literal:

```bat
echo One ^& Two
```

Trong một tầng parse CMD đơn giản, `^&` giúp dấu `&` không còn là command separator. Khi câu lệnh được xử lý qua `call` hoặc `cmd /c` bổ sung, có thể cần quy tắc khác; không nhân số dấu `^` bằng phỏng đoán.

### 13.1. Dấu nháy bảo vệ argument nhưng không phải sanitizer

Khi gọi executable với path chứa dấu cách:

```bat
type "C:\Example Folder\readme.txt"
```

Path chỉ là ví dụ. Dấu nháy giúp CMD giữ phần đường dẫn ở một argument trong nhiều ngữ cảnh. Nhưng nếu một giá trị **có thể chứa dấu nháy do người dùng kiểm soát**, việc ghép:

```bat
rem KHONG AN TOAN neu USER_INPUT khong duoc xac thuc
rem some.exe "%USER_INPUT%"
```

chưa đủ để bảo đảm không có command injection trong tất cả các lớp parse. Không đặt dữ liệu từ web/API/CI variable chưa tin cậy vào chuỗi `cmd /c` hoặc `call` trực tiếp.

### 13.2. Đường dẫn file có `!`

Ví dụ tên thật là:

```text
Report!Final.txt
```

Nếu delayed expansion đang bật, dữ liệu tên file hoặc tham số được thay vào command có thể bị CMD xử lý như expansion `!NAME!`. Với vòng lặp file names bất kỳ, thường cần **tắt delayed expansion ở lúc đưa pathname vào command**, hoặc thiết kế pha lặp/pha tính toán riêng.

Không tự động đặt `setlocal EnableDelayedExpansion` cho toàn bộ batch làm việc với tên file từ người dùng.

## 14. Kết hợp `&`, `&&`, `||`, `|` để điều khiển luồng

Các toán tử nối lệnh giúp viết flow ngắn:

```bat
echo First & echo Second
```

Lệnh sau luôn được yêu cầu thực thi bất kể status của lệnh trước.

```bat
cmd /d /c exit /b 0 && echo Child succeeded
```

`echo` sau `&&` chạy khi bước trước thành công theo status.

```bat
cmd /d /c exit /b 7 || echo Child failed
```

`echo` sau `||` chạy khi bước trước thất bại theo status.

### 14.1. `&&`/`||` là điều kiện status, không phải `if` mạnh kiểu

```bat
commandA && commandB || commandC
```

nhiều người đọc thành “nếu A đúng chạy B, ngược lại chạy C”, nhưng khi `commandB` thất bại, `commandC` cũng có thể được chạy. Do đó, khi nhánh có nhiều bước và cần mã lỗi rõ, **dùng `if (...) else (...)` hoặc cấu trúc subroutine có kiểm tra** thường dễ bảo trì hơn.

### 14.2. Pipeline không bảo toàn state như một function bình thường

CMD có thể thực thi những phần của pipeline trong **process CMD con**. Vì vậy:

```bat
echo hello | findstr hello
```

là ví dụ hợp lý cho dữ liệu văn bản, nhưng đừng đặt `set "COUNT=1"` ở một vế của pipe rồi giả định biến `COUNT` ở **CMD cha** sẽ được thay.

Hơn nữa, exit code của pipeline có thể phản ánh một thành phần cụ thể thay vì tổng hợp đầy đủ lỗi của mọi bước; không có một `pipefail` tương đương trực tiếp như Bash trong CMD thông thường. Với workflow quan trọng, kiểm tra status từng lệnh bằng cách chạy tách bước hoặc dùng chương trình điều phối phù hợp.

### 14.3. Redirect output khi debug

```bat
some-command 1> "output.log" 2> "error.log"
```

Chỉ minh họa cú pháp; **lệnh sẽ tạo hoặc ghi đè các file đích nếu thực thi**. `>` khác `>>`: `>` có thể truncate, `>>` append. Không redirect vào file quan trọng khi chưa sao lưu hoặc hiểu quyền ghi.

`2>nul` có thể ẩn thông báo lỗi nhưng **không biến lỗi thành thành công**; không dùng nó để “chữa” một script không biết lý do thất bại.

## 15. `call`: gọi batch khác rồi quay lại

Khi một batch gọi **một batch khác** bằng tên/đường dẫn theo cách CMD thông thường, điều khiển có thể **chuyển sang batch kia** và không quay lại các dòng sau của batch gọi như bạn mong đợi.

Ví dụ trong `main.cmd`:

```bat
@echo off
setlocal

echo Before child batch
call ".\child.cmd"
echo After child batch

exit /b 0
```

Giả định `child.cmd` tồn tại và là file **đáng tin**. `call` cho phép `main.cmd` tiếp tục sau khi child batch hoàn tất theo cơ chế CMD.

### 15.1. `call` không cần thiết cho mọi executable

Khi một batch gọi executable như `where.exe` hoặc `cmd.exe` trực tiếp, lệnh thông thường sẽ chờ nó kết thúc và tiếp tục thực hiện dòng sau; bạn **không cần** `call` chỉ vì đó là process bên ngoài.

`call` đặc biệt quan trọng với **batch-to-batch** và **subroutine `:label`**. Đừng dùng `call` như tiền tố cho mọi command, vì nó có thể thay cách CMD mở rộng và parse chuỗi.

### 15.2. Luôn kiểm tra mã lỗi child batch

```bat
@echo off
setlocal EnableExtensions

call ".\child.cmd"
set "CHILD_STATUS=%ERRORLEVEL%"

if not "%CHILD_STATUS%"=="0" (
    >&2 echo Child batch failed
    exit /b %CHILD_STATUS%
)

echo Child batch succeeded
exit /b 0
```

`child.cmd` chỉ là ví dụ; không thể chạy mẫu hoàn chỉnh nếu không có file này.

Mã thoát của child batch phải được **thu ngay** sau `call`. Nếu child kết thúc bằng `exit` thiếu `/b`, nó có thể kết thúc cả CMD process, làm caller không có cơ hội kiểm tra status.

### 15.3. Không dùng `call` để re-parse input tùy ý

CMD có hành vi **mở rộng/phân tích thêm một lượt** trong một số câu lệnh `call`. Đây là nguồn gốc của các mẹo như `call echo %%VAR%%`, nhưng cũng tạo nguy cơ:

- Dữ liệu ban đầu chứa `%` có thể bị mở rộng thêm.
- Ký tự điều khiển từ biến có thể được diễn giải không như mong đợi.
- Một chuỗi tham số do người dùng tạo có thể biến thành mã CMD khi re-parse.
- Debug command với nhiều tầng `^`/`%`/`!` rất khó kiểm chứng.

**Không sử dụng `call` như cơ chế thay thế `eval`** hoặc giải pháp đơn giản cho quoting. Nếu cần thực thi theo cấu trúc dữ liệu, dùng API/ngôn ngữ truyền argument an toàn hơn.

## 16. `call :label`: subroutine trong chính file batch

Trong batch có bật command extensions, `call :Name` gọi một **subroutine** được đánh dấu bằng label trong cùng file, rồi có thể quay lại câu lệnh sau `call`.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

echo Main begins
call :ShowMessage "hello"
echo Main resumes

exit /b 0

:ShowMessage
echo Subroutine received: %~1
exit /b 0
```

Giải thích:

- `:ShowMessage` là label.
- `call :ShowMessage "hello"` tạo một **batch subroutine context**.
- `%~1` là đối số thứ nhất của subroutine, bỏ dấu nháy bao ngoài theo quy tắc modifier.
- `exit /b 0` trong subroutine trả điều khiển về dòng sau `call`, với status `0`.
- `exit /b 0` ở phần main kết thúc batch để CMD không chạy “rơi xuống” phần định nghĩa label.

### 16.1. Tại sao cần thoát main trước vùng label?

CMD không coi label như một function body được tự động bỏ qua. Nếu main chạy đến cuối mà không có `goto :eof` hoặc `exit /b` phù hợp, trình thông dịch có thể tiếp tục qua các dòng label và **thực thi lệnh sau label như code tuần tự**.

Vì vậy, mẫu tổ chức tốt:

```text
MAIN
  ... xử lý ...
  EXIT /B <status>

:SUB_A
  ... xử lý ...
  EXIT /B <status>

:SUB_B
  ... xử lý ...
  EXIT /B <status>
```

### 16.2. `goto :eof` trả về đâu?

Trong CMD với command extensions, `goto :eof` là một dạng label ảo chỉ **cuối batch context hiện tại**:

- Ở main: thường kết thúc file batch, trả điều khiển cho caller.
- Trong subroutine được gọi bằng `call :label`: thường **quay lại nơi gọi**.
- Nó không bắt buộc bạn định nghĩa label `:eof` thật.

Ví dụ:

```bat
:SayHi
echo Hello
goto :eof
```

Nhưng khi cần trả **exit code có chủ đích**, `exit /b N` thường rõ ràng hơn:

```bat
:ValidateInput
if "%~1"=="" exit /b 2
exit /b 0
```

`goto :eof` không tự thay status thành `0`; hãy tránh trông chờ một mã thoát cũ bất ngờ.

### 16.3. `goto LABEL` khác `call :LABEL`

```bat
goto NextStep
```

chuyển vị trí thực thi đến label `:NextStep`; đó là **nhảy**, không phải call/return. Nó không tự lưu địa chỉ quay lại như `call :NextStep`.

Nếu bạn dùng `goto` như thể đang gọi function, sau khi vùng label kết thúc bạn có thể làm mất các bước của main hoặc chạy vào nhánh không mong muốn.

## 17. Tham số `%0`, `%1`, `%*` và các modifier

Trong batch:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `%0` | Tên/cách gọi batch hoặc subroutine theo ngữ cảnh. |
| `%1` | Đối số thứ nhất. |
| `%2` ... `%9` | Các đối số tiếp theo theo quy tắc batch. |
| `%*` | Tập các đối số được truyền theo quy tắc CMD (dùng có thận trọng khi re-parse). |
| `%~1` | Đối số thứ nhất không có dấu nháy bao ngoài. |
| `%~f1` | Đường dẫn đầy đủ từ đối số thứ nhất khi được diễn giải là path. |
| `%~nx1` | Phần tên và extension của path ở đối số thứ nhất. |
| `%~dp0` | Ổ đĩa và thư mục của batch đang chạy. |
| `%~nx0` | Tên file và extension của batch đang chạy. |

### 17.1. Dùng `%~dp0` để lấy thư mục của script

CMD có **current working directory** của process và thư mục **chứa script**. Chúng không nhất thiết giống nhau.

```bat
@echo off
setlocal

echo Script directory: "%~dp0"
echo Current directory: "%CD%"

exit /b 0
```

`%~dp0` rất hữu ích khi script đi kèm một file cấu hình hoặc tool tương đối theo thư mục script. Tuy nhiên, nó cũng không phải bằng chứng file đó tồn tại hoặc đáng tin.

### 17.2. `shift` thay vị trí các tham số

Trong batch, `shift` có thể dịch các tham số theo quy tắc CMD khi cần xử lý nhiều argument. Nhưng:

- `%*` có những quy tắc riêng và không đơn giản trở thành danh sách còn lại sau mọi `shift`.
- Quoting của từng argument có thể bị ảnh hưởng khi được ghép lại.
- Không nên parse CSV, JSON hoặc một chuỗi lệnh tùy ý chỉ bằng `%1`/`shift`.

Đối với CLI có flags/subcommands nhiều và yêu cầu validate phức tạp, PowerShell có `[CmdletBinding()]`, `param(...)` và các cơ chế binding mạnh hơn.

### 17.3. `call :label` với arguments

```bat
@echo off
setlocal EnableExtensions

call :PrintTwo "first" "second"
exit /b %ERRORLEVEL%

:PrintTwo
echo A=%~1
echo B=%~2
exit /b 0
```

Ví dụ này dùng **các argument cố định, không có ký tự shell đặc biệt**. Nếu `%~1` đến từ user input, chỉ việc in bằng `echo` **không tự đảm bảo tránh parser injection** trong mọi ngữ cảnh; cần kiểm tra nguồn và ranh giới parse.

## 18. `setlocal` và `endlocal`: quản lý môi trường batch

Mỗi CMD process có môi trường riêng. Trong batch, `setlocal` tạo một **phạm vi thay đổi environment tạm thời**; `endlocal` khôi phục trạng thái phù hợp.

```bat
@echo off

set "DEMO_STATE=before"

setlocal
set "DEMO_STATE=inside"
echo Inside=%DEMO_STATE%
endlocal

echo Outside=%DEMO_STATE%
exit /b 0
```

Kết quả trong một CMD phù hợp: trong `setlocal`, giá trị là `inside`; sau `endlocal`, nó trở về `before`. **Lưu ý:** đoạn này thay đổi biến `DEMO_STATE` ngay trong CMD gọi nếu chạy trực tiếp từ cùng process; trong file batch dùng cho công việc, nên đặt `setlocal` từ đầu để không làm rò biến ra session caller.

### 18.1. Bật/tắt command extensions và delayed expansion

```bat
setlocal EnableExtensions DisableDelayedExpansion
```

hoặc:

```bat
setlocal EnableExtensions EnableDelayedExpansion
```

Chế độ này có tác động đến việc parser xử lý các lệnh tương ứng. **Không bật delayed expansion mặc định cho toàn bộ workflow** nếu cần xử lý pathname có `!`.

### 18.2. Truyền kết quả qua `endlocal`

Đôi khi một subroutine tính giá trị trong phạm vi `setlocal` rồi cần trả một biến ra bên ngoài. Có mẹo dùng:

```bat
endlocal & set "RESULT=%RESULT%"
```

Nhưng mẹo dựa vào **thời điểm `%RESULT%` được expand**; khi lồng khối `(...)`, thêm `call` hoặc dữ liệu chứa ký tự đặc biệt, nó có thể sai hoặc tạo lỗ hổng. Không áp dụng cho input chưa tin cậy một cách máy móc.

Với script có nhiều dữ liệu cần trả, thiết kế **giao thức file/structured output**, script PowerShell hoặc chương trình riêng thường dễ kiểm chứng hơn.

### 18.3. `setlocal` có thể ảnh hưởng `ERRORLEVEL`

Một số cách gọi `setlocal` có thể tự thay `ERRORLEVEL` tùy tùy chọn và command extensions. Vì vậy:

```bat
external-command
setlocal
echo %ERRORLEVEL%
```

**không phải** mẫu đáng tin để giữ status của `external-command`. Thu status **ngay sau command cần kiểm tra**, trước `setlocal`/`echo`/`call` khác.

## 19. Cấu trúc script đầy đủ: `for`, `if`, `call` và mã thoát

Ví dụ sau có thể được lưu thành `sum-demo.cmd` trên một máy Windows để thực hành. Nó **chỉ in số**, không ghi file, không cần module hoặc executable bên ngoài.

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "TOTAL=0"

for /L %%I in (1,1,5) do (
    if %%I GEQ 3 (
        echo Including value %%I in the sum
    ) else (
        echo Processing value %%I
    )

    set /a TOTAL+=%%I >nul
)

call :ShowTotal "!TOTAL!"
set "CODE=!ERRORLEVEL!"

if not "!CODE!"=="0" (
    >&2 echo Subroutine failed with code !CODE!
    exit /b !CODE!
)

echo All steps finished
exit /b 0

:ShowTotal
if "%~1"=="" (
    >&2 echo Missing total value
    exit /b 2
)

echo Sum = %~1
exit /b 0
```

### 19.1. Giải thích từng bước

1. `setlocal ...` cô lập environment và bật delayed expansion cho giá trị tính được trong block.
2. `for /L` tạo năm lượt với biến `%%I`.
3. `if %%I GEQ 3` chia hai nhánh in thông báo.
4. `set /a TOTAL+=%%I >nul` cộng dồn và ẩn output của phép tính.
5. `call :ShowTotal "!TOTAL!"` chuyển giá trị đã tính cho subroutine.
6. `:ShowTotal` kiểm tra thiếu tham số và in kết quả.
7. `exit /b 0` trong subroutine trở lại main.
8. `CODE` lưu `ERRORLEVEL` sau `call`; `if` quyết định success/failure.
9. `exit /b 0` ở main báo thành công cho caller.

Đầu vào subroutine trong ví dụ là **số do chính script tính**, không phải chuỗi không tin cậy; vì vậy việc đưa `!TOTAL!` vào `call` ít rủi ro hơn dùng input tùy ý.

### 19.2. Vì sao không dùng `goto` thay `call`?

Nếu dòng `call :ShowTotal` bị thay bằng `goto ShowTotal`, CMD sẽ nhảy tới label nhưng **không có ngữ cảnh return** cho main. Khi `exit /b 0` chạy trong label, batch có thể kết thúc thay vì quay lại dòng kiểm tra `CODE`.

### 19.3. Vì sao không dùng `%TOTAL%` bên trong `for`?

Do mở rộng sớm theo khối, `%TOTAL%` có thể phản ánh giá trị trước vòng lặp, không phải giá trị của từng lượt. `!TOTAL!` giúp lấy giá trị cập nhật khi delayed expansion được bật.

**Nhưng** nếu mục tiêu là duyệt tên file có dấu `!`, giải pháp nên tách phần xử lý tên file khỏi vùng delayed expansion, không copy nguyên mẫu số học vào loop file-path.

## 20. “Break” và “continue” trong CMD không giống ngôn ngữ khác

CMD không có cấu trúc `break`/`continue` cho `for` với cùng cú pháp và ngữ nghĩa như Bash, PowerShell hoặc JavaScript.

Nếu muốn **bỏ qua một lượt**, thường có thể dùng `if` để chỉ thực hiện công việc khi điều kiện đúng:

```bat
@echo off
setlocal

for /L %%I in (1,1,5) do (
    if not %%I EQU 3 (
        echo Process %%I
    )
)

exit /b 0
```

Đây là **lọc có điều kiện**, không phải `continue` thực sự.

### 20.1. Dừng cả vòng lặp

Khi muốn kết thúc vòng lặp trước thời hạn, một cách là **đưa vòng vào subroutine** và sử dụng `exit /b` để kết thúc subroutine theo status, sau đó caller xử lý.

```bat
@echo off
setlocal EnableExtensions

call :RunLimitedLoop
set "LOOP_STATUS=%ERRORLEVEL%"

echo Loop status = %LOOP_STATUS%
exit /b %LOOP_STATUS%

:RunLimitedLoop
for /L %%I in (1,1,5) do (
    if %%I GEQ 4 exit /b 0
    echo Loop value %%I
)

exit /b 0
```

Ở đây `exit /b 0` trong subroutine kết thúc **subroutine batch context**, giúp không tiếp tục các lượt còn lại. Việc gọi `exit /b` bên trong body của `for` phụ thuộc ngữ cảnh batch; mẫu này hướng tới subroutine được gọi từ chính file, không phải lệnh nhập trực tiếp ở CMD.

### 20.2. Không `goto` bừa ra ngoài dấu ngoặc

Có những kỹ thuật `goto :label` từ bên trong `for (...)`, nhưng chúng phụ thuộc ranh giới parser, luồng nhảy và việc tái nhập block. Với script cần bảo trì, tách vòng thành **subroutine** và trả status rõ ràng thường dễ đọc, ít mong manh hơn.

## 21. Mẫu kiểm tra lỗi ở mỗi bước

Một batch cần dừng khi bước bắt buộc thất bại:

```bat
@echo off
setlocal EnableExtensions

call :FirstStep
if errorlevel 1 (
    >&2 echo FirstStep failed
    exit /b 1
)

call :SecondStep
if errorlevel 1 (
    >&2 echo SecondStep failed
    exit /b 1
)

echo Workflow succeeded
exit /b 0

:FirstStep
echo First step ran
exit /b 0

:SecondStep
echo Second step ran
exit /b 0
```

Các subroutine là giả lập chỉ in. Script thật nên:

- Đọc status **ngay sau** từng bước.
- Phân loại error code theo tài liệu command đích, không coi một ngưỡng là đủ cho mọi tool.
- Trả mã cụ thể hữu ích cho caller/CI.
- Không ghi `"Workflow succeeded"` nếu một bước bắt buộc đã fail.
- Nếu có side effect, dừng theo chính sách để tránh ghi tiếp dữ liệu khi đầu vào đã lỗi.

### 21.1. Giữ nguyên mã lỗi thực

Trong script thật, nếu muốn trả chính xác status child, cần lưu nó và `exit /b` bằng giá trị đó ở điểm thích hợp:

```bat
call ".\trusted-tool.cmd"
set "CODE=%ERRORLEVEL%"

if not "%CODE%"=="0" (
    >&2 echo A required step failed
    exit /b %CODE%
)

exit /b 0
```

Mẫu này giả định `trusted-tool.cmd` tồn tại, đã được kiểm tra, và không đặt lại ERRORLEVEL một cách khó dự đoán trước khi thoát. Không gọi một file batch vừa download hoặc lấy từ thư mục không tin cậy chỉ vì tên trông hợp lý.

### 21.2. Thận trọng với `if errorlevel` trong tool có mã âm hoặc bitmask

`if errorlevel 1` chỉ thử một **ngưỡng**. Trong hệ thống có native utility trả mã phức tạp, cần kiểm tra **exact value** hoặc diễn giải theo tài liệu. Mã nonzero có thể là “không tìm thấy”, “có cảnh báo”, “thành công kèm chênh lệch” thay vì lỗi phải dừng.

## 22. Mối quan hệ giữa `for /F`, pipeline và biến môi trường

Giả sử bạn muốn lấy dòng output của một command rồi cập nhật biến:

```bat
@echo off
setlocal EnableDelayedExpansion

set "COUNT=0"

for /F "delims=" %%L in ('ver') do (
    set /a COUNT+=1 >nul
)

echo Lines processed: !COUNT!
exit /b 0
```

`ver` là command chỉ đọc. Bộ xử lý của `for /F` thực thi command nguồn rồi đưa từng dòng phù hợp vào body của **batch hiện tại**, nên `COUNT` trong body có thể được cập nhật.

Điều này khác:

```bat
set "COUNT=0" | some-command
```

vì một vế pipeline có thể chạy trong CMD con và phép `set` **không quay ngược** môi trường về process cha.

Tuy nhiên, trong `for /F`, command nguồn có thể chạy riêng và status của nó **không được `for /F` truyền lại như một kết quả chuẩn đầy đủ** cho mọi trường hợp. Cần phân biệt:

- Dữ liệu dòng mà `for /F` đọc được.
- Status của command nguồn.
- Status của những command được thực hiện trong body.
- Status của toàn script khi main `exit /b`.

**Không nhầm “đã lặp qua N dòng” với “source command thành công và dữ liệu đầy đủ”.**

## 23. Điều khiển luồng an toàn với đường dẫn và input

Khi script được dùng trong job CI hoặc tự động hóa, input có thể đến từ:

- Tham số command line.
- Biến môi trường.
- Tên file.
- Output của `for /F`.
- File cấu hình hoặc API bên ngoài.

Một input hợp lệ về mặt **văn bản** vẫn có thể nguy hiểm nếu CMD diễn giải nó thành command. Các nguyên tắc:

### 23.1. Hạn chế phạm vi input

Nếu script chỉ nhận mode `dev`, `test`, `prod`, **kiểm tra theo danh sách đóng**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "MODE=%~1"

if /I "%MODE%"=="dev" goto ModeOk
if /I "%MODE%"=="test" goto ModeOk
if /I "%MODE%"=="prod" goto ModeOk

>&2 echo Invalid mode
exit /b 2

:ModeOk
echo Accepted a supported mode
exit /b 0
```

Mẫu này có ích với **input chuỗi đơn giản được kiểm soát**. `set "MODE=%~1"` vẫn có thể bị phá bởi dấu nháy do người gọi cung cấp; **không xem đây là một parser chống command injection cho input tùy ý**. Với input đến từ nguồn không tin cậy, nên dùng công cụ/API có khả năng binding và validation mạnh hơn.

### 23.2. Không ghép input vào command string

Nguy hiểm:

```bat
rem KHONG DUNG VOI USER_INPUT CHUA TIN CAY:
rem cmd /c %USER_INPUT%
rem call %USER_INPUT%
```

Bất kỳ ký tự điều khiển hoặc dấu nháy nào có thể khiến CMD chạy câu lệnh khác ngoài dự kiến. Ngay cả khi người dùng chỉ muốn cung cấp đường dẫn, một chuỗi bị re-parse qua `cmd /c` hoặc `call` có thể có semantics khác.

### 23.3. Tách xử lý đường dẫn và xử lý trạng thái

Với file names tùy ý, một biến có dấu `!` dưới delayed expansion có thể bị thay đổi, trong khi dùng `%VAR%` trong khối lại bị snapshot. Không có một mẹo quote ngắn nào giải quyết **mọi ký tự, mọi command và mọi tầng parse** của CMD.

Nếu bài toán thật cần xử lý mọi tên file, Unicode, JSON/CSV hoặc input không tin cậy, ưu tiên **PowerShell/.NET** có API file/argument rõ ràng, không cố duy trì script CMD phức tạp bằng `call` re-expansion.

## 24. CMD và PowerShell/Bash: cùng ý tưởng, khác ngữ nghĩa

| Mục tiêu | CMD batch | PowerShell | Bash |
| --- | --- | --- | --- |
| Vòng lặp tập phần tử | `for %%I in (...) do ...` | `foreach ($i in ...) { ... }` | `for i in ...; do ...; done` |
| Lặp theo số | `for /L %%I in (1,1,5) do ...` | `foreach ($i in 1..5) { ... }` | `for ((i=1;i<=5;i++)); do ...; done` |
| Lặp qua dòng output | `for /F ... in ('cmd') do ...` | Object pipeline/`ForEach-Object`; native text khi có. | `while IFS= read -r ...` hoặc các API text khác. |
| Điều kiện | `if ... (...) else (...)` | `if (...) { ... } else { ... }` | `if command; then ...; else ...; fi` |
| Kiểm tra lỗi | `if errorlevel N`, `%ERRORLEVEL%` | `try/catch`, `$LASTEXITCODE` cho native. | `$?`, `if command`, `set -o pipefail` khi cần. |
| Gọi subroutine | `call :Label` rồi `exit /b`. | Function/scriptblock; `return`, `throw`. | Function; `return` status. |
| Gọi batch khác | `call other.cmd` khi cần quay lại. | `& '.\other.cmd'` qua cơ chế native/script. | `bash ./other.sh` hoặc `./other.sh`. |
| Biến trong block | `%VAR%` mở rộng sớm; `!VAR!` delayed. | `$var` theo scope và thời điểm đánh giá. | `$var` ở runtime, theo shell expansion. |
| Giới hạn environment | `setlocal`/`endlocal`. | Scope của variables và environment của process. | Function scope, subshell/environment/export. |
| “Dấu &” | Nối lệnh không điều kiện. | Call operator `&` ở vị trí command. | Chạy job nền khi đặt cuối command. |
| Pipeline | `|` nối output text/byte, có CMD subprocess. | Object pipeline với cmdlet; native text/streams khi gọi executable. | Byte streams qua FD. |

### 24.1. Ví dụ so sánh cùng một ý định

**CMD trong file batch:**

```bat
for /L %%I in (1,1,3) do echo CMD %%I
```

**PowerShell:**

```powershell
foreach ($i in 1..3) {
    "PowerShell $i"
}
```

**Bash:**

```bash
for i in 1 2 3; do
  printf 'Bash %s\n' "$i"
done
```

Ba ví dụ đều in ba giá trị, nhưng parser, môi trường và error semantics hoàn toàn khác nhau. Không chuyển nguyên cú pháp từ môi trường này sang môi trường kia.

## 25. Khi nào nên rời batch để dùng PowerShell?

CMD batch vẫn hữu ích khi:

- Cần chạy một wrapper Windows nhỏ, có vài command.
- Sử dụng tool Windows vốn cung cấp file `.cmd`/`.bat`.
- Một thao tác cũ được tích hợp sâu với CMD và đã được kiểm chứng.
- Cần fallback trong môi trường Windows tối giản có `cmd.exe` mà chưa có công cụ khác được cấp.

PowerShell thường phù hợp hơn khi:

- Đầu vào là JSON, CSV có quotes/commas, XML hoặc object.
- Cần Unicode/path dài/tên file có ký tự phức tạp.
- Cần try/catch, validation kiểu, test tự động nhiều nhánh.
- Cần API filesystem/registry/service rõ ràng.
- Cần phân biệt lỗi chi tiết và truyền arguments cho chương trình native.
- Cần mã nguồn tái sử dụng nhiều module và version.
- Có yêu cầu chạy trên nhiều nền tảng.

**Không dùng PowerShell như cái cớ để bỏ qua kiểm soát quyền hoặc input validation.** Script PowerShell cũng có thể thực thi mã nguy hiểm nếu dùng `Invoke-Expression` hoặc truyền chuỗi không tin cậy cho `cmd /c`.

## 26. Chẩn đoán lỗi `for`, `if`, `call` và luồng điều khiển

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `%%I was unexpected` ở CMD tương tác | Dùng `%%I` thay vì `%I`. | Phân biệt file batch và CMD tương tác. |
| `%I` không chạy trong `.cmd` | Thiếu dấu `%` thứ hai cho biến FOR. | Dùng `%%I` trong file. |
| `COUNT` không tăng khi in trong loop | `%COUNT%` bị expand trước khi block chạy. | Dùng delayed expansion khi dữ liệu cho phép. |
| Tên file có `!` bị thay | Delayed expansion đang bật. | Tắt delayed expansion ở pha xử lý pathname hoặc dùng API khác. |
| `for /F` mất dòng đầu bằng `;` | Ký tự `eol` mặc định. | Cấu hình `eol` phù hợp, nhưng nhớ các giới hạn khác. |
| `for /F` bỏ dòng trống | Quy tắc parser của `for /F`. | Không dùng nó để giữ nguyên mọi dòng. |
| `for /F` đọc sai CSV có dấu phẩy trong quote | `delims` không parse CSV đầy đủ. | Dùng parser CSV thực trong PowerShell/.NET. |
| `if errorlevel 1` chạy cả khi mã là 3 | Điều kiện là >=1, không phải ==1. | Kiểm tra ngưỡng cao trước hoặc exact status. |
| `if errorlevel 0` báo thành công cả khi fail | Status dương cũng >=0. | So sánh code `0` thật. |
| `else` báo syntax error | Khối ngoặc đặt sai, thiếu `) else (`. | Kiểm tra cấu trúc và parser. |
| Dòng sau một batch khác không chạy | Quên `call` khi gọi batch từ batch. | Dùng `call "child.cmd"` khi muốn quay lại. |
| `goto :label` không quay về main | `goto` là nhảy, không phải subroutine call. | Dùng `call :label` và `exit /b`. |
| Script chạy xuyên các label | Main không `exit /b` trước vùng subroutine. | Tổ chức rõ entry/exit. |
| `exit` làm đóng cửa sổ CMD | Thiếu `/b`. | Dùng `exit /b N` trong batch. |
| `%ERRORLEVEL%` lạ hoặc cũ | Thu chậm, biến cùng tên, block expansion. | Thu ngay sau command, kiểm soát scope/parse. |
| Biến sửa trong pipe không có ở cha | Pipe có thể chạy command trong CMD con. | Dùng `for /F` khi phù hợp hoặc cấu trúc khác. |
| Quoting hoạt động với `echo` nhưng lỗi trong `call` | `call` có thể re-parse. | Tránh nhiều tầng parser; kiểm chứng input. |
| Script chạy khác khi mở từ IDE/CI | CWD/PATH/launcher/environment khác. | In thông tin có chọn lọc, dùng `%~dp0`, đường dẫn tin cậy. |
| Đường dẫn đúng nhưng file không đọc được | Permission, file đã đổi, encoding/filename. | Không chỉ dựa `if exist`; kiểm tra lỗi thao tác thật. |

### 26.1. Checklist debug nhanh

1. Script đang chạy trong **CMD** hay PowerShell/Bash?
2. Đoạn ví dụ là **CMD tương tác `%I`** hay **file batch `%%I`**?
3. `setlocal` đang bật command extensions/delayed expansion theo đúng ý định?
4. Giá trị có được cập nhật **bên trong `(...)`** không? Nếu có, `%VAR%` có bị stale?
5. Có file/đường dẫn chứa dấu `!`, `&`, dấu ngoặc, quote hoặc `%` không?
6. `if errorlevel N` đang được đọc như **ngưỡng** chứ không phải bằng?
7. Có thu `ERRORLEVEL` **ngay sau lệnh bắt buộc** không?
8. `call` có thật sự cần không? Gọi batch khác hay một executable?
9. Có `call :label` rồi `exit /b` đúng ranh giới subroutine không?
10. Có `goto` nhảy ra khỏi vùng không mong muốn?
11. `for /F` có bỏ dòng trống/`eol` hoặc parse sai delimiter không?
12. CI có trả nonzero nếu một bước fail không?
13. Có log đủ, nhưng không làm lộ biến môi trường/secret không?
14. Có đang định dùng batch để parse dữ liệu mà PowerShell sẽ phù hợp hơn không?

## 27. Bài thực hành

### Bài A — Đổi giữa CMD tương tác và file batch

Viết hai biến thể của cùng một vòng in `one`, `two`, `three`: một nhập trực tiếp trong CMD, một lưu trong file `.cmd`.

Giải thích vì sao `%I` trong phiên tương tác phải đổi thành `%%I` trong batch. Không chạy cú pháp đó trong PowerShell rồi kết luận CMD sai.

### Bài B — `for /L` tăng và giảm

Trong file `.cmd`, viết vòng:

- In các số từ `1` đến `5`.
- In các số từ `5` về `1`.
- In các số chẵn từ `2` đến `10`.

Giải thích ý nghĩa của `(start,step,end)` và lý do cần tránh step bằng 0.

### Bài C — Vòng lặp `for` với nhiều lệnh

Viết một vòng `for` in thông báo `start` và `done` cho từng giá trị `alpha`, `beta`. Tại sao cần `(...)` cho hai lệnh trong cùng một lượt? Nếu giá trị có khoảng trắng, phải xét cách quote ra sao?

### Bài D — Biến stale trong block

Dự đoán kết quả:

```bat
@echo off
setlocal
set "N=0"

for /L %%I in (1,1,3) do (
    set /a N+=1 >nul
    echo %N%
)
```

Sửa để mỗi lượt in `1`, `2`, `3`. Vì sao giải pháp `!N!` không nên bật vô điều kiện khi vòng xử lý pathname chứa `!`?

### Bài E — `for /D` và `for /R`

Đối với một thư mục thử nghiệm mà bạn có quyền đọc:

1. Viết `for /D` in danh sách folder con.
2. Viết `for /R` in các file `.txt` theo cây.
3. Dùng modifier `%%~fF` và `%%~nxF` để hiển thị full path/tên file.

Tại sao không thêm `del` vào vòng khi mới kiểm tra phạm vi?

### Bài F — `for /F` và giới hạn parser

Một file text giả định có:

```text
alpha
;comment
beta gamma

delta
```

Với `for /F "usebackq delims="`, dòng nào có thể bị bỏ qua theo mặc định? Vì sao `for /F` không phù hợp để copy nguyên mọi dòng hoặc parse một CSV có dấu phẩy được quote?

### Bài G — Phân biệt `usebackq`

Giải thích vai trò của ba nguồn trong `for /F` khi có `usebackq`: tên file có dấu cách trong dấu nháy kép, literal string trong dấu nháy đơn, command trong backquotes.

Tại sao backquotes ở CMD `for /F` không giống backticks của PowerShell?

### Bài H — `if exist` và `if defined`

Viết một batch chỉ đọc:

1. Kiểm tra path được truyền qua `%~1` có tồn tại.
2. Kiểm tra biến `APP_MODE` có được định nghĩa.
3. Nếu thiếu input, in usage và trả `exit /b 2`.

Giải thích giới hạn của `if exist`: có thể kết luận path đọc được và đúng loại regular file không?

### Bài I — Điều kiện chuỗi và số

Dùng `if /I` để so sánh `MODE` với `test` không phân biệt hoa/thường. Dùng `GEQ` để kiểm tra `COUNT` lớn hơn hoặc bằng 3.

Tại sao dữ liệu số đến từ người dùng phải được validate trước khi chèn vào biểu thức CMD?

### Bài J — `if errorlevel` là ngưỡng

Cho child trả exit code `3`. Dự đoán kết quả của:

```bat
if errorlevel 2 echo two-or-higher
if errorlevel 1 echo one-or-higher
if errorlevel 0 echo zero-or-higher
```

Viết lại cách phân loại exact `3` sau khi **lưu status ngay**. Vì sao `if errorlevel 0` không phải phép xác nhận thành công?

### Bài K — `call` và `goto`

Một file `main.cmd` cần chạy `child.cmd` rồi tiếp tục in `Main done`. Cần dùng gì để bảo đảm dòng sau được thực thi? Nếu thay `call` bằng `goto :Child`, điều gì khác với địa chỉ quay lại?

### Bài L — Subroutine và mã thoát

Viết batch gồm `main`, `:Check`, `:PrintResult`:

- `main` gọi `:Check`.
- `:Check` trả `0` cho input hợp lệ, `2` cho input thiếu.
- `main` thu `ERRORLEVEL`, chỉ gọi `:PrintResult` khi `:Check` thành công.
- Script kết thúc bằng `exit /b` với status rõ.

Vì sao phải ngăn main “rơi xuống” phần label?

### Bài M — `&&`, `||` và `&`

Phân biệt kết quả của:

```bat
echo A & echo B
cmd /d /c exit /b 0 && echo success
cmd /d /c exit /b 7 || echo failure
```

Giải thích trường hợp `A && B || C`: nếu A thành công nhưng B thất bại, C có thể chạy không? Tại sao một `if (...) else (...)` đôi khi rõ hơn?

### Bài N — `setlocal`, `endlocal`, delayed expansion

Giải thích vì sao một biến set trong `setlocal` thường không được giữ sau `endlocal`. Viết một ví dụ tăng biến trong `for` rồi in bằng `!VALUE!`. Nêu rủi ro khi dùng dữ liệu thực có dấu chấm than.

### Bài O — So sánh CMD với PowerShell và Bash

Viết một vòng in số 1–3 trong cả ba môi trường. So sánh cách gọi subroutine/hàm, kiểm tra status và dấu `&`. Tại sao không thể copy toàn bộ cú pháp từ PowerShell sang CMD chỉ vì cùng dùng Windows Terminal?

### Bài P — Kịch bản CI có `for`, `if`, `call`

Một job CI Windows có ba bước `validate`, `build`, `test`, mỗi bước là batch đáng tin, cần:

1. Kiểm tra input trước khi gọi build.
2. Gọi từng batch bằng `call` và thu status ngay.
3. Không chạy test nếu build thất bại.
4. In log phân biệt bước nào fail.
5. Trả nonzero cho CI khi có lỗi.
6. Không ghi token hoặc full environment ra log.
7. Dùng path rõ, không phụ thuộc CWD của runner.

Hãy thiết kế một `main.cmd` gồm các nhánh `if`, `call` và `exit /b`. Nếu cần duyệt nhiều case, dùng `for` với tập đã giới hạn; giải thích cách tránh delayed expansion làm hỏng path chứa `!`.

### Bài Q — Review một batch thiếu an toàn

Một script có đoạn:

```bat
setlocal EnableDelayedExpansion
set "TARGET=%~1"

for /F "delims=" %%L in ('echo %TARGET%') do (
    call echo %%L
)
```

Hãy chỉ ra ít nhất bốn rủi ro hoặc lỗi: dữ liệu không tin cậy được chèn vào command con, `call` re-expansion, ký tự `!` bị biến đổi, parsing `for /F` bỏ dòng/`eol`, và thiếu kiểm tra mã lỗi. Đề xuất cách thay thế: nhận input qua tham số đã validate, tránh `cmd /c`/`call` với chuỗi dữ liệu, hoặc chuyển sang PowerShell với API đầu vào rõ ràng.

**Kết quả cần đạt:** người học có thể viết file `.cmd` dùng **`for` để lặp**, **`if` để rẽ nhánh**, **`call` để gọi batch hoặc subroutine rồi quay lại**, biết phân biệt `for %I` với `for %%I`, hiểu giới hạn `for /F`, thời điểm mở rộng `%VAR%` và `!VAR!`, dùng `goto :eof`/`exit /b`/`ERRORLEVEL` đúng cách, xử lý quoting và ký tự đặc biệt thận trọng, đồng thời phân biệt rõ luồng điều khiển CMD với PowerShell và Bash để tự động hóa an toàn, dễ kiểm tra.
