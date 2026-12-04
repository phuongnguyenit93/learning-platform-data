# Tham số batch và mở rộng thông tin đường dẫn

Trong Windows **Command Prompt (CMD)**, một tệp `.bat` hoặc `.cmd` có thể nhận các tham số khi được gọi từ terminal, shortcut, ứng dụng khác hoặc một tác vụ tự động. Ví dụ:

~~~bat
inspect-file.cmd "C:\Work\My Project\report final.csv"
~~~

Làm thế nào script lấy đúng tên tệp, thư mục chứa tệp, phần mở rộng, đường dẫn tuyệt đối hay kích thước tệp, mà không phải tự cắt chuỗi ở dấu `\` hoặc dấu chấm? CMD cung cấp **tham số theo vị trí** như `%1` và các **modifier** như `%~f1`, `%~dp1`, `%~nx1` để giải quyết bài toán này.

Tuy nhiên, CMD có những đặc điểm khiến việc xử lý path và arguments dễ sai: tham số có thể kèm dấu nháy, `%0` không giống `%1`, `%*` không thay đổi theo `SHIFT`, mở rộng `%VAR%` trong khối ngoặc có thể xảy ra **trước khi từng lệnh được thực thi**, còn tên file chứa ký tự đặc biệt không phải lúc nào cũng an toàn nếu được nhúng trực tiếp vào một command string.

Bài **“Tham số batch và mở rộng thông tin đường dẫn”** thuộc chương **CMD và batch** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung nối kiến thức shell, quoting, đường dẫn, biến môi trường, I/O và mã thoát với thực hành viết batch script an toàn; đồng thời đối chiếu PowerShell và Bash để bạn biết khi nào nên dùng công cụ phù hợp hơn.

> **Phạm vi:** Những ví dụ được ghi trong khối `bat` là **nội dung file `.cmd` hoặc `.bat`** trừ khi có chú thích khác. Các đường dẫn `C:\...` là minh họa, không ngụ ý tồn tại trên máy. Bài sử dụng các tính năng của `cmd.exe` và thường giả định **command extensions đang bật**; môi trường Windows được quản trị có thể thay đổi cấu hình đó. Không dùng các ví dụ xử lý đường dẫn dưới đây làm parser bảo mật cho input không đáng tin hoặc tên file chứa mọi tổ hợp ký tự đặc biệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích tham số `%0`, `%1` đến `%9` và `%*` khi chạy batch file.
- Phân biệt **tham số thô**, **bỏ cặp nháy ngoài** (`%~1`) và **mở rộng thuộc tính đường dẫn** (`%~f1`, `%~dp1`, `%~nx1`).
- Lấy ổ đĩa, phần thư mục, tên cơ sở, phần mở rộng, đường dẫn đầy đủ, thuộc tính file, thời gian sửa và kích thước tệp.
- Sử dụng `%~dp0` để tham chiếu file đi kèm script mà không phụ thuộc vào working directory của caller.
- Phân biệt path tuyệt đối, tương đối, UNC và dạng `C:relative` trên Windows.
- Biết giới hạn của dạng đường dẫn ngắn `%~s1` và tìm file theo `PATH` với `%~$PATH:1`.
- Dùng `SHIFT`/`SHIFT /1` để xử lý nhiều arguments, hiểu vì sao `%*` không phản ánh thay đổi đó.
- Phân biệt modifier của **batch arguments** (`%~f1`) với modifier của **FOR variables** (`%%~fF`).
- Tránh lỗi quoting, echo, dấu cách, `%`, `!`, `&`, `|`, `^` và ngoặc.
- Hiểu mở rộng biến **parse time** của CMD và lựa chọn delayed expansion theo bối cảnh.
- Kiểm tra path có tồn tại và là file/directory phù hợp trước khi đọc metadata hoặc thực hiện tác vụ.
- Trả mã lỗi có ý nghĩa bằng `EXIT /B` và xác minh `ERRORLEVEL` ở đúng thời điểm.
- So sánh cách truy cập tham số/script directory trên PowerShell và Bash.
- Viết một batch script chẩn đoán path đọc-only với tên có khoảng trắng thông thường.
- Biết khi nào yêu cầu input phức tạp, Unicode, JSON hoặc security cần chuyển sang PowerShell/.NET/API.

## 2. Batch file được gọi và tham số được chuyển vào ra sao?

Khi một shell hoặc chương trình khởi chạy batch script, `cmd.exe` thực hiện phân tích command line của nó rồi cung cấp các tham số vị trí cho script.

~~~text
cmd.exe
  └── call inspect-file.cmd "C:\Lab Files\report.csv" verbose
                            │                       │
                            ▼                       ▼
                           %1                      %2

%0 là cách tham chiếu tới batch command đang chạy
%* biểu diễn toàn bộ phần arguments theo quy tắc CMD
~~~

Ví dụ lưu thành `show-args.cmd`:

~~~bat
@echo off
echo Script: %0
echo First: %1
echo Second: %2
echo All: %*
~~~

Gọi từ Command Prompt:

~~~bat
show-args.cmd "C:\Lab Files\report.csv" verbose
~~~

Đầu ra minh họa:

~~~text
Script: show-args.cmd
First: "C:\Lab Files\report.csv"
Second: verbose
All: "C:\Lab Files\report.csv" verbose
~~~

**Lưu ý:** `%0` có thể là tên được gọi, đường dẫn tương đối hoặc dạng có nháy, tùy cách script được invoke. Không mặc định `%0` chính là absolute path. `%~f0` mới yêu cầu mở rộng thành dạng đường dẫn đầy đủ theo quy tắc của CMD.

## 3. Bảng tham số vị trí: `%0` đến `%9`

| Token trong batch | Ý nghĩa thông dụng |
| --- | --- |
| `%0` | Thông tin về chính batch command/lệnh gọi hiện tại |
| `%1` | Đối số thứ nhất |
| `%2` | Đối số thứ hai |
| `%3` đến `%9` | Các đối số kế tiếp trong nhóm vị trí hiện tại |
| `%*` | Toàn bộ danh sách đối số theo quy tắc batch; không tính `%0` |
| `SHIFT` | Dịch các tham số vị trí để truy cập những argument phía sau |
| `%~1` | Đối số 1 sau khi bỏ cặp dấu nháy ngoài phù hợp |
| `%~f1` | Diễn giải đối số 1 ở dạng full path |
| `%~dp0` | Drive + directory phần path của batch file |

### Vì sao có `%9` nhưng không dùng `%10` theo nghĩa “argument thứ mười”?

Trong cú pháp batch thông thường, `%10` không phải cú pháp tin cậy để lấy vị trí số 10; nó có thể được phân tích thành tham số `%1` rồi ký tự `0`. Để duyệt hơn chín tham số, dùng **`SHIFT`** hoặc chọn một interface khác.

### Đối số có thể không được truyền

Nếu caller chỉ nhập:

~~~bat
show-args.cmd alpha
~~~

thì `%2` rỗng theo cách mở rộng thường gặp. Một batch script phải **kiểm tra đối số bắt buộc** thay vì mặc định mọi biến vị trí có nội dung hợp lệ.

## 4. `%*` không tương đương với một mảng arguments có kiểu

Trong batch script:

~~~bat
@echo off
echo First=%1
echo All=%*
~~~

`%*` là biểu diễn phần arguments mà CMD cung cấp. Nó **không phải** một collection API đảm bảo giữ nguyên kiểu dữ liệu hay tái tạo chính xác mọi `argv` trong mọi tổ hợp dấu nháy và ký tự đặc biệt.

Điều này khác Bash `"$@"` hoặc một mảng tham số đã được parser khác phân tách rõ thành từng phần tử.

### Một số tình huống

~~~bat
demo.cmd alpha beta
demo.cmd "alpha beta" gamma
demo.cmd "" gamma
~~~

Các lệnh trên có ý nghĩa khác nhau về khoảng trắng và quoted arguments. Khi cần đánh giá:

- Giữ nguyên đối số ở vị trí nào?
- Quote có tồn tại trong `%1` không?
- Đối số rỗng `""` có được phân biệt với đối số không có không?
- Caller thực sự là `cmd.exe`, PowerShell hay API `CreateProcess`?

Trả lời các câu hỏi này **trước khi** thiết kế logic parsing hoặc ghép lại một command line từ `%*`.

## 5. `%1` và `%~1`: dấu nháy đầu vào

Nếu gọi:

~~~bat
demo.cmd "C:\Work Area\report.csv"
~~~

thì trong batch thông thường:

~~~text
%1     → "C:\Work Area\report.csv"
%~1    → C:\Work Area\report.csv
~~~

Modifier `~` bỏ cặp nháy ngoài theo cú pháp mở rộng tham số. Nó **không** biến mọi chuỗi bất kỳ thành đường dẫn an toàn, không xóa mọi ký tự quote ở giữa chuỗi và không validate tên file.

### Đừng viết command bằng giá trị đã bị bỏ quote mà không quote lại

Không phù hợp khi path chứa dấu cách:

~~~bat
type %~1
~~~

Nên dùng với **tên path thông thường được caller quote đúng**:

~~~bat
type "%~1"
~~~

**Lý do:** `%~1` giúp lấy giá trị path không kèm cặp nháy wrapper; dấu nháy mới bao quanh **toàn bộ giá trị mở rộng** khi đưa làm một command argument.

### Đây không phải một cơ chế chống injection

Nếu dữ liệu đến từ nguồn không tin cậy và có embedded quotes/metacharacters, câu lệnh `type "%~1"` không bảo đảm thoát mọi trường hợp. Không ghép dữ liệu vô điều kiện vào `cmd /c` hoặc `CALL` rồi coi đã an toàn chỉ vì có dấu nháy.

## 6. Bộ modifier đường dẫn của batch

Giả sử đối số thứ nhất là:

~~~text
"C:\Projects\Sample Folder\logs\report.final.txt"
~~~

Các biểu thức:

| Biểu thức | Thành phần được yêu cầu | Ví dụ minh họa |
| --- | --- | --- |
| `%~1` | Bỏ dấu nháy wrapper | `C:\Projects\Sample Folder\logs\report.final.txt` |
| `%~f1` | Đường dẫn đầy đủ | `C:\Projects\Sample Folder\logs\report.final.txt` |
| `%~d1` | Drive | `C:` |
| `%~p1` | Directory portion | `\Projects\Sample Folder\logs\` |
| `%~n1` | File name, không gồm extension cuối | `report.final` |
| `%~x1` | Extension cuối | `.txt` |
| `%~s1` | Đường dẫn sử dụng short name khi khả dụng | Phụ thuộc hệ thống |
| `%~a1` | Thuộc tính file | Chuỗi ký hiệu thuộc tính khi file tồn tại |
| `%~t1` | Thời gian sửa file | Chuỗi ngày/giờ phụ thuộc locale |
| `%~z1` | Kích thước file | Số byte, nếu có file phù hợp |
| `%~$PATH:1` | Tìm tên file trong các thư mục của `PATH` | Full path tìm được, hoặc rỗng nếu không thấy |

Modifier có thể kết hợp. Trong đó `%~dp1`, `%~nx1`, `%~dpnx1`, `%~ftza1` là các tổ hợp hữu ích.

### Drive không nhất thiết tồn tại

Một đường dẫn mạng UNC dạng `\\server\share\folder\file.txt` không có ký tự drive letter như `C:`. Vì vậy đừng xây path từ `%~d1` và `%~p1` rồi mặc định mọi input đều thuộc một ổ đĩa ký tự.

## 7. Kết hợp modifier: `%~dp1`, `%~nx1`, `%~dpnx1`

Với đầu vào:

~~~text
D:\Backup Jobs\weekly.report.csv
~~~

ta có cách nhìn:

~~~text
%~d1       D:
%~p1       \Backup Jobs\
%~n1       weekly.report
%~x1       .csv

%~dp1      D:\Backup Jobs\
%~nx1      weekly.report.csv
%~dpnx1    D:\Backup Jobs\weekly.report.csv
~~~

### Khi nào dùng các tổ hợp?

- `%~nx1`: chỉ tên cuối của path kèm extension, để hiển thị/log.
- `%~dp1`: nơi chứa file, theo cách CMD tách drive/directory.
- `%~n1`: tên nền để tạo nhãn hoặc đặt output có liên quan.
- `%~x1`: kiểm tra phần mở rộng theo **tên**, không kiểm tra nội dung thật.
- `%~dpnx1`: tái tạo thành phần drive + directory + filename + extension.

**Cảnh báo:** Nối các thành phần không biến path thành chuẩn canonical duy nhất; path có `..`, UNC, symlink/reparse point, namespace đặc biệt hoặc tên có dấu cách cần được xử lý theo đúng hợp đồng filesystem/API.

## 8. `%~f1` và đường dẫn tương đối

Caller chạy batch từ:

~~~text
C:\Work\Case
~~~

với:

~~~bat
inspect.cmd .\input\records.csv
~~~

thì `%~f1` thường mở rộng thành full path dựa trên working directory hiệu lực:

~~~text
C:\Work\Case\input\records.csv
~~~

### Full path không đồng nghĩa file tồn tại

`%~f1` biểu diễn/resolves thành một full path theo quy tắc CMD. Nó **không phải phép kiểm tra tệp có thật**, không xác nhận file đọc được hay là đúng loại tài nguyên.

Kiểm tra theo nhu cầu:

~~~bat
@echo off
if "%~1"=="" (
    echo Usage: inspect.cmd FILE 1>&2
    exit /b 2
)
if not exist "%~f1" (
    echo File not found: "%~f1" 1>&2
    exit /b 3
)
echo Found: "%~f1"
~~~

Ví dụ này phù hợp với path thông thường được caller quote đúng; với input nguy hiểm có ký tự quote/metacharacter, CMD không phải phương tiện parsing mạnh nhất.

### Đường dẫn thực sự trên đĩa có thể khác

Filesystem có thể chứa symlink, junction, reparse points hoặc nhiều tên chỉ cùng tài nguyên. `%~f1` không phải giải pháp tổng quát thay `GetFinalPathNameByHandle` hoặc API kiểm tra canonical file identity.

## 9. `%~n1` và `%~x1` chỉ dựa trên tên

Với:

~~~text
archive.backup.2026.tar.gz
~~~

theo quy tắc tách phần mở rộng cuối:

~~~text
%~n1 → archive.backup.2026.tar
%~x1 → .gz
~~~

Không tự suy rằng `%~x1` cho biết **định dạng nội dung**. Một file tên `data.csv` có thể chứa dữ liệu không phải CSV hoặc payload độc hại.

### File không có extension

Với một tên như:

~~~text
README
~~~

`%~x1` có thể rỗng. Nếu script yêu cầu extension, cần nêu rõ:

- Chấp nhận file không extension hay không?
- Kiểm tra case-insensitive hay không?
- Kiểm tra tên hay thực sự parse nội dung?
- Có trường hợp `.gitignore` hoặc tên bắt đầu bằng dấu chấm không?

Tránh dùng extension làm ranh giới bảo mật duy nhất; nó chỉ là một convention của tên file.

## 10. `%~dp0`: thư mục chứa batch script

`%0` đặc biệt vì nó chỉ chính script đang chạy. Dạng rất hay dùng:

~~~bat
@echo off
echo Script directory: "%~dp0"
echo Script full path: "%~f0"
echo Script name: "%~nx0"
~~~

Trong những cách gọi phổ biến, `%~dp0` cho **drive và path của batch file**, thường kết thúc bằng dấu `\`. Nhờ đó có thể tham chiếu file nằm cạnh script:

~~~bat
@echo off
type "%~dp0README.txt"
~~~

**Điều kiện:** `README.txt` phải thực sự nằm cạnh script, đúng tên và có quyền đọc.

### Tại sao không dùng `.\README.txt`?

`.\` dựa trên **current working directory** của CMD process; caller có thể chạy script từ bất kỳ thư mục nào. Ví dụ:

~~~text
Script: C:\Tools\Inspect\inspect.cmd
Caller cwd: D:\Projects\Alpha
~~~

`.\README.txt` trỏ vào `D:\Projects\Alpha\README.txt`; còn `%~dp0README.txt` dựa vào thư mục chứa script.

### Có cần thêm `\` không?

Dạng phổ biến `%~dp0` thường đã kết thúc bằng backslash. Viết `"%~dp0README.txt"` thay vì `"%~dp0\README.txt"` để tránh thừa dấu ngăn cách. Với root/UNC, kiểm tra kết quả thực tế khi script có yêu cầu portability cao.

## 11. Không thay working directory khi không cần

Một batch script hay dùng:

~~~bat
cd /d "%~dp0"
~~~

`/d` cho phép `cd` đổi cả drive và thư mục trên đường dẫn drive-letter theo cơ chế CMD. Cách này có thể hữu ích cho một workflow được thiết kế hoạt động trong script directory, **nhưng nó thay working directory của shell thực thi** và tác động những đường dẫn tương đối phía sau.

Nếu script được gọi từ một batch khác hoặc cần không phá bối cảnh caller, hãy cân nhắc:

~~~bat
@echo off
setlocal
pushd "%~dp0" || exit /b 1
rem Work inside script directory when genuinely required.
popd
endlocal
~~~

`PUSHD`/`POPD` có thể lưu/khôi phục working directory và, khi command extensions phù hợp, hỗ trợ một số UNC paths bằng cách gán drive tạm. Tuy nhiên network/share permissions và chính sách môi trường vẫn ảnh hưởng hành vi.

### Giải pháp thường tốt hơn: đường dẫn tuyệt đối từ thư mục script

~~~bat
type "%~dp0config\defaults.txt"
~~~

Không cần đổi cwd nếu command/API chấp nhận absolute path. Cách này giảm side effects và làm script dễ nhúng trong workflow khác.

## 12. `%~dp0` không giống `%CD%`, `%0` hay `%~f1`

Bốn biểu thức thường bị nhầm:

| Biểu thức | Nội dung | Bị chi phối bởi |
| --- | --- | --- |
| `%0` | Cách script hiện tại được tham chiếu trong command line | Cách batch được gọi |
| `%~dp0` | Drive + directory của script | Vị trí script |
| `%CD%` | Current working directory của `cmd.exe` | Caller, `CD`, `PUSHD` |
| `%~f1` | Full path suy ra từ đối số thứ nhất | Giá trị `%1` và đường dẫn hiện tại nếu tương đối |

Ví dụ batch ở `C:\Tools\inspect.cmd` được chạy từ `D:\Reports` với `input.csv`:

~~~text
%~dp0   C:\Tools\
%CD%    D:\Reports
%~f1    D:\Reports\input.csv
~~~

### Đường dẫn script có thể bị ảnh hưởng bởi cách gọi

Nếu script được tìm qua `PATH`, chạy từ UNC share hoặc qua shortcut, cần thử cách `%~f0`/`%~dp0` được giải ra trong bối cảnh đó. Dù rất hữu ích, modifier không thay toàn bộ API kiểm tra file identity và không miễn trừ quyền truy cập.

### Không tùy tiện đặt cwd của caller

Nếu batch dùng `CALL other.cmd`, các thao tác đổi thư mục trong script được gọi có thể ảnh hưởng workflow đang gọi khi không được giới hạn bằng `SETLOCAL`/`PUSHD`/`POPD` đúng cách. Thiết kế script như một thành phần có **hợp đồng working directory** rõ ràng.

## 13. `%~a1`: thuộc tính file

Khi đối số chỉ tới một file tồn tại, CMD có thể hiển thị attributes bằng:

~~~bat
@echo off
echo Attributes: %~a1
~~~

Tùy filesystem, chuỗi thuộc tính có thể phản ánh trạng thái như read-only, hidden, system, archive hoặc directory.

### Điều phải nhớ

- Nếu file không tồn tại, kết quả metadata không đáng tin như dữ liệu kiểm chứng; phải kiểm tra path trước.
- Biểu diễn attribute là output theo quy tắc `cmd.exe`, **không phải JSON schema** cho automation.
- Read-only attribute không tương đương toàn bộ ACL/quyền NTFS.
- Junction/symlink/reparse point và filesystem khác nhau có những ngữ nghĩa cần xét thêm.
- Không lấy `%~a1` làm căn cứ duy nhất cho một quyết định an ninh quan trọng.

Nếu cần xử lý permission và nhiều loại attribute với API có cấu trúc, PowerShell `Get-Item` hoặc .NET filesystem APIs thường dễ kiểm tra hơn.

## 14. `%~t1`: thời gian sửa file

~~~bat
@echo off
echo Modified: %~t1
~~~

Modifier `t` trả thời gian sửa file theo biểu diễn của hệ thống, thường liên quan định dạng ngày/giờ theo môi trường Windows.

### Vì sao không dùng trực tiếp làm timestamp portable?

Ví dụ kết quả có thể thay đổi theo:

- Locale và thiết lập ngày/giờ của user.
- Thời gian hiển thị và múi giờ.
- Độ chính xác timestamp của filesystem.
- Trạng thái file tồn tại/chưa tồn tại.
- Đồng bộ và semantics của network share.

Không cắt chuỗi `%~t1` theo vị trí cố định để tạo ISO 8601 timestamp. Với dữ liệu cần máy đọc, hãy dùng API datetime có kiểu và serialize theo chuẩn rõ ràng.

### File được sửa sau lúc kiểm tra

Ngay cả khi metadata đã đọc đúng tại một thời điểm, file có thể thay đổi trước khi bước tiếp theo mở file. Đây là một dạng **time-of-check/time-of-use (TOCTOU)**; command script không được mặc định dữ liệu bất biến.

## 15. `%~z1`: kích thước tệp theo byte

~~~bat
@echo off
echo Size: %~z1 bytes
~~~

Với file thông thường tồn tại, `%~z1` cung cấp kích thước theo byte. Không tự suy rằng đó là **số ký tự Unicode** hoặc số dòng trong tệp.

Một file UTF-8 có tiếng Việt có thể chứa nhiều byte hơn số ký tự mà người dùng nhìn thấy.

### Ví dụ đọc-only

~~~bat
@echo off
if "%~1"=="" (
    echo Usage: file-size.cmd FILE 1>&2
    exit /b 2
)

if not exist "%~f1" (
    echo Input not found: "%~f1" 1>&2
    exit /b 3
)

echo Path: "%~f1"
echo Bytes: %~z1
exit /b 0
~~~

Ví dụ không sửa file. Nhưng `IF EXIST` cũng có thể khớp một thư mục; nếu yêu cầu **file thường**, cần bước phân biệt file/directory cụ thể thay vì mặc định mọi đường dẫn tồn tại đều là regular file.

### Giới hạn số học của batch

`SET /A` dùng phạm vi số nguyên theo đặc điểm CMD, không phải kiểu số nguyên lớn tùy ý. Với file rất lớn, đừng dùng `SET /A` để cộng trực tiếp các kích thước byte nếu tổng có thể vượt phạm vi biểu diễn. PowerShell/.NET hỗ trợ cách tính số lớn thích hợp hơn.

## 16. `%~s1`: short path không phải chuẩn ổn định

~~~bat
@echo off
echo Short path when available: "%~s1"
~~~

`%~s1` yêu cầu dạng short name (thường liên quan tên 8.3) khi hệ thống hỗ trợ.

### Không được mặc định mọi file có tên 8.3

Trên nhiều volume Windows, khả năng tạo tên ngắn có thể bị tắt hoặc phụ thuộc cách volume/file được tạo. File trên network share, filesystem khác hoặc đường dẫn đặc biệt có thể không cung cấp short name như kỳ vọng.

Vì vậy:

- `%~s1` không phải công cụ portable để “xóa dấu cách” trong tên file.
- Không dùng short path để bỏ nhu cầu quoting.
- Không coi short path là identity bền vững giữa các máy.
- Không dùng short name để né một chương trình không hỗ trợ Unicode/path chứa khoảng trắng nếu bạn có thể sửa cách truyền arguments.

**Cách đúng:** Truyền path dưới dạng một argument được quote hoặc qua API nhận string path phù hợp; không ép dữ liệu qua tên ngắn khi không cần.

## 17. `%~$PATH:1`: tìm file trong các thư mục của biến PATH

Modifier đặc biệt:

~~~bat
@echo off
echo Search result: %~$PATH:1
~~~

Nó tìm một tên file liên quan đến tham số `%1` trong **các thư mục được liệt kê trong environment variable PATH** theo quy tắc mở rộng batch. Nếu không tìm được, giá trị có thể rỗng.

Ví dụ gọi:

~~~bat
find-in-path.cmd notepad.exe
~~~

trên một máy có `notepad.exe` ở thư mục được xét, có thể trả về full path.

### Chú ý dấu `$` và dấu `:`

Cú pháp tổng quát:

~~~text
%~$ENVVAR:1
~~~

Dấu `$` và tên biến môi trường phải nằm đúng chỗ. Ví dụ `%~$PATH:1` không giống `%PATH%`:

- `%PATH%`: giá trị **danh sách thư mục** hiện tại của biến PATH.
- `%~$PATH:1`: yêu cầu tìm **đối số 1** trong những thư mục ấy.

### Không đồng nghĩa với `WHERE` hoặc mọi cơ chế command lookup Windows

- `where.exe` có cách xử lý tên/extensions/wildcards của riêng nó.
- `cmd.exe` còn có rules về current directory và PATHEXT.
- PowerShell có alias/function/cmdlet/command lookup riêng.
- ShellExecute có thể tra App Paths và file associations.
- App Execution Alias trên Windows có thể tác động tên CLI.

Với automation đòi đúng binary, nên xác minh **absolute executable path** và version, không dựa một mình vào “có tên trong PATH”.

## 18. Kết hợp tìm kiếm PATH với modifier khác

CMD hỗ trợ kết hợp modifier đường dẫn trong những trường hợp phù hợp, ví dụ:

~~~bat
@echo off
echo Found path: %~$PATH:1
echo Drive and directory of found path: %~dp$PATH:1
~~~

Trong bối cảnh file được tìm thấy, `%~dp$PATH:1` có thể biểu diễn drive + path của file tìm được.

### Khi nào hữu ích?

- Báo cáo vị trí executable do PATH dẫn tới.
- So sánh môi trường CMD trước và sau khi launcher thay PATH.
- Tìm file helper theo danh sách thư mục được chỉ định bằng một environment variable.

### Không tự định nghĩa biến tên PATH một cách tùy tiện

`PATH` ảnh hưởng lookup của mọi native command trong process CMD và child của nó. Nếu cần tìm trong một danh sách thư mục riêng, có thể dùng **một biến môi trường khác** theo cú pháp `%~$MYSEARCH:1`, nhưng phải kiểm tra cách CMD thực hiện search và bảo vệ giá trị chứa thông tin không tin cậy.

Một search result không tự xác thực executable, ACL hoặc nguồn cung cấp file; việc chọn command để chạy vẫn cần kiểm soát provenance.

## 19. `SHIFT`: xử lý nhiều hơn chín đối số

CMD expose trực tiếp `%1`..`%9`. `SHIFT` dịch các tham số vị trí để bạn tiếp tục lấy những đối số phía sau.

Ví dụ minh họa:

~~~bat
@echo off
echo Before: first=%1 second=%2
shift
echo After:  first=%1 second=%2
~~~

Nếu gọi:

~~~bat
shift-demo.cmd alpha beta gamma
~~~

thì sau `SHIFT` thông thường:

~~~text
Before: first=alpha second=beta
After:  first=beta second=gamma
~~~

### Một vòng duyệt tuần tự

~~~bat
@echo off
:next
if "%~1"=="" goto done
echo Argument: "%~1"
shift
goto next

:done
echo Completed
exit /b 0
~~~

Mẫu này **dừng ở argument rỗng** và có thể không diễn đạt chính xác một interface cho phép `""` như một đối số hợp lệ ở giữa. Nếu cần bảo toàn tất cả các argument, kể cả đối số rỗng và mọi ký tự đặc biệt, CMD batch parameter parser là công cụ hạn chế; chọn PowerShell parameter binding hoặc một chương trình có argv parser rõ ràng.

### SHIFT không thay đổi `%*`

Bên trong batch, `SHIFT` dịch các tham số vị trí nhưng **`%*` không phản ánh thay đổi đó**. Vì vậy không dùng `%*` như danh sách “các argument còn lại” sau `SHIFT`.

## 20. `SHIFT /1`: giữ vị trí `%0` theo command extensions

Khi command extensions được bật, CMD hỗ trợ:

~~~bat
shift /1
~~~

Yêu cầu này bắt đầu dịch từ vị trí 1, thường giúp **giữ nguyên `%0`** trong khi `%1` nhận giá trị tiếp theo.

Ví dụ:

~~~bat
@echo off
echo Script before: "%~f0"
echo First before: "%~1"

shift /1

echo Script after: "%~f0"
echo First after: "%~1"
~~~

### Vì sao phải quan tâm?

`SHIFT` không có tham số có thể dịch bắt đầu từ vị trí 0, khiến `%0` thay đổi theo cơ chế CMD. Nếu script vẫn muốn dùng `%~dp0` sau khi dịch nhiều lần, nên:

- Lưu script directory vào biến ở đầu file, trước khi dịch, hoặc
- Dùng `SHIFT /1` nếu command extensions được bật và bạn biết môi trường hỗ trợ.

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "SCRIPT_DIR=%~dp0"

rem Sau đây có thể SHIFT mà không mất giá trị SCRIPT_DIR đã chụp.
shift
echo Script directory: "%SCRIPT_DIR%"
~~~

Không coi `%0` là metadata không bao giờ đổi trong một batch đã dùng `SHIFT`. Việc lưu giá trị sớm giúp tránh lỗi khó chẩn đoán.

## 21. SHIFT không thể thay thế parser tùy ý

Một batch script có thể muốn nhận:

~~~text
tool.cmd --input "C:\Work A\file.csv" --format csv --verbose
~~~

Khi đó:

- Cần nhận diện option tên.
- Một option có thể cần argument theo sau.
- Option boolean không có value.
- Tên file có thể chứa dấu `-`, khoảng trắng, dấu `!` hoặc ký tự shell.
- Có thể có option lặp hoặc input rỗng.
- Mã lỗi phải xác định được option không hợp lệ.

Một vòng `SHIFT` đơn giản giúp duyệt danh sách nhưng **không tự bảo đảm parse các case này an toàn và đầy đủ**.

### Mẫu kiểm tra theo giao kèo giới hạn

~~~bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" goto usage

if /I "%~1"=="--help" goto usage

echo Input: "%~1"
exit /b 0

:usage
echo Usage: tool.cmd FILE 1>&2
exit /b 2
~~~

Mẫu này chỉ dành cho **một file path bình thường** và option help đơn giản. Đối với tham số không tin cậy hoặc cú pháp phức tạp, dùng PowerShell `param(...)` hay bộ parser chuyên dụng thay vì gắn thêm nhiều `CALL`, `ECHO`, `FOR /F` và dấu thoát khó kiểm toán.

## 22. Modifier với biến `FOR`: `%%~fF` khác `%~f1`

Một yếu tố rất quan trọng trong batch:

- `%~f1`: modifier của **batch argument thứ nhất**.
- `%%~fF`: modifier của **biến vòng lặp FOR tên F trong batch file**.

Ví dụ batch:

~~~bat
@echo off
for %%F in ("C:\Example Folder\report.csv") do (
    echo Full: "%%~fF"
    echo Name: "%%~nxF"
    echo Folder: "%%~dpF"
)
~~~

Đường dẫn trong ví dụ không nhất thiết tồn tại; `%%~fF` tạo dạng full path theo quy tắc CMD, còn metadata như kích thước cần file thực.

### Trong Command Prompt tương tác

Nếu gõ `FOR` trực tiếp vào `cmd.exe` prompt (không qua batch file), biến FOR thường dùng **một** dấu `%`:

~~~bat
for %F in ("C:\Example Folder\report.csv") do @echo %~nxF
~~~

Trong file `.cmd` phải gõ **hai** dấu `%` ở vị trí biến FOR:

~~~bat
for %%F in ("C:\Example Folder\report.csv") do @echo %%~nxF
~~~

**Không đổi `%~f1` thành `%%~f1`** khi xử lý argument; dấu `%%` ở ví dụ là cách tham chiếu biến FOR, không phải cách làm “thêm escaping” cho batch parameter.

## 23. Metadata path bằng `FOR`

Khi biến FOR đại diện một file path, có thể dùng các modifier tương tự:

~~~bat
@echo off
for %%F in ("C:\Example Folder\report.csv") do (
    echo Full path: "%%~fF"
    echo Drive: "%%~dF"
    echo Directory: "%%~pF"
    echo Name: "%%~nF"
    echo Extension: "%%~xF"
    echo File name and ext: "%%~nxF"
    echo Size when available: %%~zF
)
~~~

### Vì sao dùng FOR khi đã có `%~...1`?

- Batch arguments chỉ có các vị trí, còn FOR giúp xử lý **danh sách file/đường dẫn** mà script sinh ra.
- `FOR` có thể duyệt nhiều mục ở một lệnh.
- Modifier của FOR dùng được khi path đến từ một biến FOR, không nhất thiết từ vị trí `%1`.

### Không mặc định FOR là cơ chế list mọi file

`FOR` có nhiều biến thể `/D`, `/R`, `/F` với quy tắc khác nhau; nó còn liên quan expansion, wildcard, parsing và lỗi kiểu dữ liệu. Đừng mặc định `FOR %%F in ("input")` luôn thực hiện cùng một thao tác filesystem với `Get-ChildItem` của PowerShell.

## 24. `FOR /F` là bộ phân tích text, không phải parser path tổng quát

`FOR /F` thường dùng để đọc từng dòng/file hoặc output một command, ví dụ:

~~~bat
@echo off
for /f "usebackq delims=" %%L in ("C:\Example Folder\list.txt") do (
    echo Line: "%%L"
)
~~~

**Ý nghĩa:**

- `usebackq` cho phép dẫn đường dẫn file có dấu cách bằng dấu nháy kép theo quy tắc `FOR /F`.
- `delims=` điều chỉnh cách tách tokens để giữ một dòng không bị tách ở các delimiter mặc định.
- `FOR /F` vẫn có những giới hạn về dòng rỗng, encoding, kích thước dòng, ký tự đặc biệt và cú pháp lexer của CMD.

### Phân biệt hai việc

- `%~f1`, `%%~fF`: mở rộng thông tin của **một path value**.
- `FOR /F`: đọc/phân tích **nội dung text** để tạo các tokens/dòng.

Nếu cần duyệt tập đường dẫn có Unicode, tên chứa ký tự đặc biệt hoặc dữ liệu không đáng tin, PowerShell/.NET filesystem APIs thường có interface dữ liệu rõ ràng và an toàn hơn.

## 25. Khối ngoặc của CMD được parse trước khi thực thi từng dòng

Trong CMD, một khối lệnh `(...)` có thể được **đọc và mở rộng biến phần trăm** trước khi các command bên trong thực thi.

Ví dụ batch:

~~~bat
@echo off
set "COUNT=0"

(
    set "COUNT=1"
    echo Percent expanded COUNT=%COUNT%
)
~~~

Một kết quả thường gặp là:

~~~text
Percent expanded COUNT=0
~~~

Vì `%COUNT%` trong **cùng khối** đã được mở rộng theo giá trị tại thời điểm CMD phân tích khối, trước khi dòng `SET` đổi giá trị.

### Tại sao ảnh hưởng xử lý tham số/path?

Một script có thể:

1. Lấy path từ `%~1`.
2. Gán một biến cho path.
3. Trong cùng khối `(...)`, đọc `%NEWPATH%`.
4. Ngạc nhiên vì biến vẫn mang giá trị cũ hoặc rỗng.

Đây là đặc điểm của **giai đoạn parse/expansion**, không phải việc ổ đĩa hay filesystem chưa cập nhật.

### Không phải mọi thứ đều được mở rộng giống nhau

Phần trăm `%VAR%`, FOR variable `%%F`, delayed variable `!VAR!` và những modifier tham số có các giai đoạn xử lý khác nhau. CMD không có một mô hình “chạy từng dòng rồi mới expand tất cả” đơn giản. Khi khối phức tạp, cần giảm số mức parsing và dùng subroutine để phân chia các bối cảnh.

## 26. `EnableDelayedExpansion`: thấy giá trị mới trong khối

Khi cần đọc một biến thay đổi trong loop hoặc block, CMD có cơ chế **delayed expansion**:

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "COUNT=0"

for %%N in (1 2 3) do (
    set /a COUNT+=1 >nul
    echo Iteration %%N count=!COUNT!
)

endlocal
~~~

Kỳ vọng các giá trị `1`, `2`, `3` được hiển thị tương ứng.

### Hai cú pháp khác nhau

| Cú pháp | Thời điểm điển hình |
| --- | --- |
| `%COUNT%` | Mở rộng theo giai đoạn parse của CMD, dễ “cũ” trong block |
| `!COUNT!` | Mở rộng muộn khi delayed expansion được bật |
| `%%N` | Biến FOR trong batch, thay đổi theo iteration |
| `%~1` | Batch argument sau modifier |
| `%%~fN` | FOR-variable path modifier |

**Không dùng delayed expansion để “sửa tất cả vấn đề path”.** Nó giải quyết một lớp vấn đề đọc biến trong block nhưng có rủi ro khác với dấu chấm than `!` trong dữ liệu.

## 27. Đường dẫn chứa `!` và delayed expansion

Windows cho phép nhiều ký tự đặc biệt trong tên file, trong đó có dấu `!`. Một path như:

~~~text
C:\Reports\important!draft.txt
~~~

có thể bị thay đổi hoặc diễn giải sai khi CMD xử lý command dưới `EnableDelayedExpansion`, nhất là khi dữ liệu được đưa qua biến FOR hoặc biến môi trường không đúng thời điểm mở rộng.

### Cách giảm rủi ro

- Khi chỉ cần xử lý path theo một tham số, bắt đầu bằng `setlocal DisableDelayedExpansion`.
- Không giữ delayed expansion bật trong những dòng đọc **tên file tùy ý** qua FOR khi không cần.
- Chỉ bật delayed expansion trong **scope giới hạn** cho biến đếm/trạng thái mà bạn kiểm soát.
- Với input có nhiều ký tự đặc biệt hoặc phải chống injection, ưu tiên PowerShell/.NET API thay vì xây parser CMD phức tạp.
- Nếu phải xử lý mọi tên file hợp lệ trên Windows, thiết kế test cases trên đúng phiên `cmd.exe` và encoding/filesystem, không khẳng định một mẹo quoting chung đã bao phủ hết.

### Một số đường dẫn khó cần thử riêng

~~~text
C:\Data\has spaces\item.txt
C:\Data\save!now.txt
C:\Data\percent%name.txt
C:\Data\(draft)\a.txt
C:\Data\A&B\input.txt
C:\Data\caret^name.txt
~~~

Tên này là **minh họa chuỗi đường dẫn**, không phải các file đã được tạo. Các ký tự `%`, `!`, `^`, `&` và ngoặc có ý nghĩa ở nhiều giai đoạn parse của CMD; giữ string nguyên vẹn không đơn giản chỉ bằng một lần bao quote.

## 28. Quoting và metacharacters trong command line Windows

CMD dùng nhiều ký tự để điều khiển shell:

| Ký tự | Ý nghĩa thường gặp trong CMD |
| --- | --- |
| Space/tab | Phân tách thành phần ở ngữ cảnh tương ứng |
| `"` | Quoting/nhóm text theo cú pháp CMD |
| `&` | Ghép command |
| `&&` / `||` | Ghép command theo kết quả |
| `|` | Pipeline |
| `>` / `<` | Redirection |
| `^` | Escape ở các tình huống CMD |
| `%` | Mở rộng biến/tham số |
| `!` | Delayed expansion khi bật |
| `(` / `)` | Command grouping |
| `,` / `;` / `=` | Có thể tham gia phân tách tokens trong các lệnh/cú pháp nhất định |

Một tên file có `&` có thể bị hiểu thành **dấu nối command** nếu bạn không quote đúng phần argument.

### Path thông thường chứa khoảng trắng

~~~bat
type "%~f1"
~~~

Trong một batch được gọi với một argument path chuẩn và đúng quoting, dạng này giữ path thành một argument thay vì tách ở dấu cách.

### Tên chứa dấu quote hoặc dữ liệu không tin cậy

Windows không cho phép `"` là ký tự của tên file thông thường; nhưng **input string** được truyền vào batch vẫn có thể chứa ký tự quote không đúng vị trí. Người dùng không thể coi mọi input string là file path hợp lệ. CMD không có API argument binding và validation mạnh như PowerShell/.NET; đừng tin một dấu quote tự động xử lý mọi injection.

## 29. `CALL` và batch argument: thêm một lớp mở rộng

Khi một batch file gọi **batch file khác** và muốn tiếp tục chạy sau đó, thường dùng `CALL`:

~~~bat
@echo off
call "%~dp0helper.cmd" "C:\Lab Files\input.txt"
if errorlevel 1 (
    echo Helper failed 1>&2
    exit /b 1
)
echo Helper returned successfully.
~~~

Ví dụ yêu cầu `helper.cmd` thực sự tồn tại cạnh script và trả status có nghĩa.

### Vì sao `CALL` nhạy cảm?

`CALL` có cơ chế parsing/expansion riêng, và trong nhiều bối cảnh nó có thể dẫn tới **mở rộng thêm một lần**. Người viết batch đôi khi dùng:

~~~bat
rem Ví dụ cú pháp dễ gây hại khi nhận dữ liệu không tin cậy:
rem call echo %%SOME_VARIABLE%%
~~~

Đừng dùng **double-expansion** để xử lý file path hoặc dữ liệu người dùng một cách tùy tiện. Một input chứa ký tự shell có thể bị diễn giải thành command ở giai đoạn sau, ngay cả khi trông như đã được quote ở giai đoạn đầu.

### Không nhất thiết cần CALL để chạy executable

Với file `.exe`, thông thường gọi trực tiếp:

~~~bat
"C:\Tools\Example\checker.exe" "--version"
~~~

Còn `CALL` thường cần khi muốn chuyển sang một batch khác rồi quay lại. Nếu chỉ cần chạy một lệnh native, thêm `CALL` không mang lợi ích và làm parsing phức tạp.

## 30. Subroutine `CALL :label` và tham số của subroutine

Batch có thể định nghĩa subroutine:

~~~bat
@echo off
call :show_name "C:\Lab Files\report.csv"
echo Back in main.
exit /b 0

:show_name
echo Received: "%~1"
echo Base name: "%~nx1"
exit /b 0
~~~

`CALL :show_name ...` đặt các arguments cho subroutine; bên trong subroutine, `%~1`/`%~nx1` được dùng cho argument của **lần gọi subroutine đó** theo cơ chế CMD.

### Vì sao giúp tổ chức code?

- Gom một thao tác path vào một điểm.
- Tạo phạm vi gọi thuận tiện khi cần kiểm tra giá trị ở một nhịp parse khác.
- Giúp trả status qua `EXIT /B`.
- Giảm duplicate logic trong các nhánh.

### Những điều không nên làm

- Không dùng `CALL :label` như parser chống injection.
- Không ghép nhãn động hoặc command động từ input không tin cậy.
- Không tạo recursive subroutine không giới hạn.
- Không dùng `GOTO` rơi vào giữa subroutine nếu chưa hiểu control flow; hãy có `EXIT /B` hoặc `GOTO :EOF` để kết thúc đúng.

## 31. `ERRORLEVEL` và mở rộng biến trong khối

Sau khi chạy command, nhiều chương trình trả process exit code. Trong CMD có hai cách thường gặp để kiểm tra:

~~~bat
if errorlevel 1 (
    echo Previous command returned a code >= 1
)
~~~

Điểm quan trọng: `IF ERRORLEVEL n` **kiểm tra giá trị lớn hơn hoặc bằng n**, không phải **bằng n**.

Ví dụ:

~~~bat
@echo off
dir "C:\A-Path-That-Does-Not-Exist" >nul 2>&1
if errorlevel 1 (
    echo Directory query failed.
    exit /b 3
)
echo Directory query succeeded.
exit /b 0
~~~

### Vì sao thứ tự kiểm tra khi có nhiều nhánh rất quan trọng?

Nếu dùng:

~~~bat
if errorlevel 5 echo Code at least 5
if errorlevel 2 echo Code at least 2
if errorlevel 1 echo Code at least 1
~~~

một mã `5` có thể làm **cả ba điều kiện** đúng. Nếu muốn phân loại duy nhất, cần thứ tự và flow control đúng, hoặc so sánh chính xác giá trị sau khi đã lưu an toàn.

### Bẫy `%ERRORLEVEL%` trong khối

~~~bat
@echo off
(
    cmd /c exit /b 7
    echo Expanded result=%ERRORLEVEL%
)
~~~

`%ERRORLEVEL%` có thể bị mở rộng khi toàn bộ block được phân tích, trước khi process con trả mã `7`. Đừng dùng mẫu này để lấy chính xác status trong cùng khối.

Nếu chỉ cần kiểm tra command có thất bại:

~~~bat
cmd /c exit /b 7
if errorlevel 1 echo Failure was detected.
~~~

Đặt kiểm tra ngay sau command và tránh các lệnh trung gian có thể thay status.

## 32. `EXIT /B`: kết thúc batch hoặc subroutine và trả mã

Trong batch:

~~~bat
@echo off
if "%~1"=="" (
    echo Missing required FILE argument 1>&2
    exit /b 2
)

if not exist "%~f1" (
    echo File not found 1>&2
    exit /b 3
)

echo OK: "%~f1"
exit /b 0
~~~

Ví dụ quy ước:

| Mã | Ý nghĩa do script định nghĩa |
| --- | --- |
| `0` | Hoàn tất kiểm tra |
| `2` | Sai cú pháp/thiếu tham số |
| `3` | Không tìm thấy path |
| `1` | Lỗi khác nếu script chọn dùng |

Windows không buộc mọi script sử dụng cùng mã nghiệp vụ; **cần document contract** để caller xử lý.

### `EXIT` và `EXIT /B` khác nhau

- `EXIT` có thể đóng hẳn CMD process/terminal tùy cách gọi.
- `EXIT /B` rời batch hoặc subroutine, thường được dùng để trả về caller và gán exit code phù hợp.

Khi script có thể được `CALL` từ batch khác hoặc chạy trong một CMD đang mở, `EXIT /B` thường phù hợp hơn `EXIT` nếu chỉ muốn hoàn tất **chính script**.

## 33. Lưu trạng thái lỗi ngay khi cần

Trong Command Prompt/batch, một lệnh khác chạy sau command cần kiểm tra có thể thay `ERRORLEVEL`.

Ví dụ trên các dòng riêng:

~~~bat
@echo off
"C:\Tools\Example\checker.exe" "--version"
set "RESULT=%ERRORLEVEL%"

echo Checker exit status: %RESULT%
exit /b %RESULT%
~~~

Đoạn minh họa này chỉ chạy khi executable tồn tại. Việc gán `RESULT` ở **dòng riêng sau command** giúp chụp trạng thái ở điểm dễ hiểu.

### Không nhét vào cùng block rồi kỳ vọng giống nhau

~~~bat
rem Dễ lấy giá trị sai vì mở rộng %ERRORLEVEL% khi parse block:
rem (
rem    some-command
rem    set "RESULT=%ERRORLEVEL%"
rem )
~~~

Nếu cần logic trong block, có thể sử dụng `IF ERRORLEVEL` ngay sau command, dùng delayed expansion **chỉ cho giá trị số kiểm soát**, hoặc chuyển việc kiểm tra vào subroutine riêng để giảm parse-time effects.

### File path và mã lỗi nên được quản lý tách biệt

Bạn có thể tắt delayed expansion khi nhận path có dấu `!` nhưng vẫn kiểm tra `IF ERRORLEVEL 1`. Không phải bật delayed expansion để làm được mọi thao tác kiểm tra lỗi.

## 34. `SETLOCAL`, `ENDLOCAL` và biến môi trường tạm thời

Một batch script có thể cần biến nội bộ:

~~~bat
@echo off
setlocal DisableDelayedExpansion

set "SCRIPT_DIR=%~dp0"
set "REPORT_NAME=%~nx1"

echo Script directory: "%SCRIPT_DIR%"
echo Report name: "%REPORT_NAME%"

endlocal
exit /b 0
~~~

`SETLOCAL` giúp giới hạn những thay đổi của environment và một số trạng thái CMD theo scope script; khi `ENDLOCAL`, trạng thái đã được lưu có thể được khôi phục theo cơ chế CMD.

### Đây không phải sandbox

`SETLOCAL` không cô lập filesystem, network, quyền user hoặc toàn bộ process state. Một lệnh xóa file vẫn có thể xóa file thật dù đặt trong `SETLOCAL`. Nó giúp giảm **side effects về environment**, không phải undo system operations.

### Biến tên nội bộ có thể trùng với biến caller

Ngay cả với `SETLOCAL`, tránh tên biến quá chung như `PATH`, `TEMP`, `NAME` khi không cần. Dùng `SCRIPT_DIR`, `INPUT_FILE`, `RESULT_CODE` để dễ review và giảm rủi ro vô tình thao tác sai biến quan trọng.

## 35. Đường dẫn drive-relative và absolute khác nhau

Windows có các dạng:

~~~text
C:\Reports\file.csv      Absolute path anchored at C: root
C:Reports\file.csv       Drive-relative path
\Reports\file.csv        Root-relative to current drive
.\Reports\file.csv       Relative to current directory
..\Reports\file.csv      Relative to parent directory
\\server\share\file.csv  UNC path
~~~

**Đặc biệt:** `C:Reports\file.csv` không cùng nghĩa với `C:\Reports\file.csv`. Dạng thứ nhất có thể được giải tương đối với **current directory được ghi nhớ cho ổ C:** trong CMD.

### Vì sao quan trọng cho `%~f1`?

Khi một script nhận `C:Reports\file.csv`, kết quả “full path” phụ thuộc trạng thái current directory liên quan drive C của shell/process. Không được tự chèn một `\` sau `C:` mà chưa hiểu ý định người gọi.

### Chuẩn thiết kế đầu vào

Với một automation phức tạp, tốt hơn yêu cầu input **absolute path rõ ràng** hoặc chuẩn hóa đường dẫn bằng API rồi kiểm tra tồn tại, quyền và loại tài nguyên. CMD modifiers hữu ích cho thao tác thông thường nhưng không đủ làm một validator chung cho mọi Windows path syntax.

## 36. UNC path và quyền truy cập mạng

Một đường dẫn UNC:

~~~text
\\fileserver\share\team\report.csv
~~~

không có drive letter kiểu `D:`. Nếu batch cố:

~~~bat
cd /d "\\fileserver\share\team"
~~~

CMD có thể không dùng UNC làm current directory theo cách bạn kỳ vọng.

### Khi cần tạm vào thư mục mạng

Với command extensions và quyền được cấp, `PUSHD` có thể hỗ trợ một số UNC directories bằng cách ánh xạ một drive tạm trong bối cảnh CMD:

~~~bat
@echo off
setlocal

pushd "\\fileserver\share\team"
if errorlevel 1 (
    echo Cannot access network folder 1>&2
    exit /b 4
)

rem Commands here operate in the pushed directory.
echo Current directory: "%CD%"

popd
endlocal
exit /b 0
~~~

Điều này phụ thuộc network/credential và không nên tự áp dụng cho những share chưa được phép truy cập.

### Tránh hard-coded network shares trong ví dụ thực tế

Nếu workflow phải chạy trên nhiều máy, truyền UNC path qua parameter/config. Không nhúng credential trong URL, command line hoặc một tên path để cố vượt qua quyền truy cập.

## 37. Đường dẫn có dấu cách và quote toàn bộ path

Hai mẫu:

~~~bat
type "%~dp0config\defaults.txt"
type "%~f1"
~~~

đều đặt dấu quote quanh **toàn bộ path sau khi mở rộng**. Đó là một thói quen quan trọng để tránh dấu cách tách path thành nhiều đối số.

Không đúng:

~~~bat
rem Chỉ quote một phần path có thể tạo argument sai:
rem type "%~dp0"config\defaults.txt
~~~

Trong một số command/parser, nối các đoạn quoted/unquoted có thể vẫn cho ra một chuỗi, nhưng dựa vào hành vi đó không rõ ràng và có thể lỗi khi nhiều cấp interpreter tham gia. Hãy quote toàn bộ giá trị path một cách nhất quán.

### Quote không tự giải quyết mọi ký tự

Nên phân biệt:

- **Khoảng trắng** trong path: quote giúp giữ path thành một argument.
- **Dấu quote chèn trong input**: có thể phá cấu trúc argument, cần validation.
- **Dấu phần trăm**: liên quan environment expansion trong CMD.
- **Dấu chấm than**: liên quan delayed expansion.
- **Dấu mũ `^`**: liên quan escape và số cấp parse.
- **Dấu `&`/`|`/ngoặc**: có thể trở thành control operators nếu rơi ngoài quote ở một parse pass.

Với input ngoài tổ chức hoặc do người dùng không tin cậy cung cấp, không coi `TYPE "%~1"` là một giải pháp bảo mật hoàn chỉnh.

## 38. Tên file đích không nên tạo bằng cách nối không kiểm soát

Một script muốn tạo output cùng tên gốc:

~~~text
Input:  C:\Work\report.csv
Output: C:\Work\report-checked.txt
~~~

Có thể hình thành ý tưởng:

~~~bat
set "OUTPUT=%~dp1%~n1-checked.txt"
~~~

Tuy nhiên điều này đưa ra **những giả định**:

- File đầu vào có tên hợp lệ.
- Có quyền ghi ở thư mục chứa input.
- Tên output không trùng file quan trọng.
- Trường hợp file không extension được chấp nhận.
- Không có concurrent run cùng output.
- Folder path không bị thay thế giữa kiểm tra và ghi.
- Ký tự đặc biệt không phá parsing trong batch.
- Output luôn đi cùng input, chứ không cần một thư mục riêng được quản lý.

### Thiết kế tốt hơn

Tạo file output trong một **thư mục đích được caller chỉ định** hoặc một workspace do script quản lý, kiểm tra overwrite và không ghi vào file thật khi chưa backup.

~~~bat
@echo off
rem Chỉ hiển thị tên output dự kiến; không tạo file.
if "%~1"=="" exit /b 2
echo Suggested name: "%~n1-checked.txt"
exit /b 0
~~~

Đối với file cần ghi an toàn, dùng cơ chế file tạm + validate + commit phù hợp. Việc mở rộng tên bằng `%~n1` không tự cung cấp tính nguyên tử hay bảo vệ race conditions.

## 39. Tham số batch từ `cmd.exe` và từ PowerShell

Một batch file có thể được gọi từ **Command Prompt**:

~~~bat
inspect-input.cmd "C:\Work Area\report.csv"
~~~

hoặc từ **PowerShell**:

~~~powershell
& '.\inspect-input.cmd' 'C:\Work Area\report.csv'
$exitCode = $LASTEXITCODE
Write-Output "exit code=$exitCode"
~~~

Hai cách gọi sử dụng **hai parser khác nhau ở lớp caller**. Dù batch cuối cùng được `cmd.exe` diễn giải, cách PowerShell chuyển arguments tới native command có thể phụ thuộc phiên PowerShell và Windows.

### Cần kiểm tra điều gì?

| Điểm | CMD caller | PowerShell caller |
| --- | --- | --- |
| Gọi batch command | `inspect.cmd ...` hoặc `CALL ...` trong batch | `& '.\inspect.cmd' ...` |
| Tham số batch bên trong | `%1`, `%~f1` | Vẫn là `%1`, `%~f1` nếu nội dung file là CMD batch |
| Biến process environment | `%NAME%` | `$env:NAME` |
| Current directory | `CD`/`%CD%` | `Get-Location` |
| Exit code sau native program | `IF ERRORLEVEL` hoặc `%ERRORLEVEL%` | `$LASTEXITCODE` |
| Quote | Quy tắc CMD | Quy tắc PowerShell, rồi bridge native |

**Bài học:** Đừng copy cú pháp `"%~1"` vào script `.ps1`. Đây là cú pháp của `cmd.exe`, không phải của PowerShell.

### Khi tên file chứa nhiều ký tự đặc biệt

PowerShell có mô hình arguments và API filesystem mạnh hơn, nhưng lúc truyền sang batch vẫn có ranh giới **PowerShell → native command-line → cmd.exe → batch expansion**. Nếu input không tin cậy, viết logic xử lý file **trực tiếp trong PowerShell** thường an toàn và ít bất ngờ hơn gọi qua batch.

## 40. Script directory trong PowerShell tương đương chức năng `%~dp0`

Trong một PowerShell script `.ps1`, có các biến tự động:

~~~powershell
$PSScriptRoot
$PSCommandPath
~~~

- `$PSScriptRoot` thường là thư mục chứa script đang được thực thi.
- `$PSCommandPath` thường là full path của script đang được thực thi.

Ví dụ:

~~~powershell
$configFile = Join-Path -Path $PSScriptRoot -ChildPath 'config\defaults.json'
Get-Content -LiteralPath $configFile -Raw
~~~

Đây là ý tưởng gần với:

~~~bat
type "%~dp0config\defaults.json"
~~~

Nhưng **không phải cú pháp có thể đổi cho nhau**: PowerShell `Join-Path` làm việc với string/path qua cmdlet; CMD dùng **parameter expansion** rồi truyền string cho native command.

### Câu hỏi về context

`$PSScriptRoot` và `$PSCommandPath` có ý nghĩa trong **script context**. Khi nhập biểu thức trực tiếp vào prompt hoặc chạy một command string không có script file, giá trị có thể khác hoặc rỗng. Không coi `$PSScriptRoot` luôn chỉ working directory.

## 41. Tham số và metadata file trong PowerShell

PowerShell có named parameters, validation và filesystem objects:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$item = Get-Item -LiteralPath $Path -ErrorAction Stop

[pscustomobject]@{
    FullName = $item.FullName
    Name = $item.Name
    Length = if ($item -is [System.IO.FileInfo]) { $item.Length } else { $null }
    LastWriteTimeUtc = $item.LastWriteTimeUtc
    Attributes = $item.Attributes
}
~~~

Đoạn này là nội dung file script `.ps1`. `Get-Item -LiteralPath` tránh wildcard interpretation, và file/directory có kiểu object thích hợp.

So sánh:

| Nhu cầu | CMD batch | PowerShell |
| --- | --- | --- |
| Tham số 1 | `%1` / `%~1` | `param([string]$Path)` / `$args[0]` |
| Thư mục script | `%~dp0` | `$PSScriptRoot` |
| Full path file | `%~f1` | `Get-Item -LiteralPath ...` rồi `.FullName` |
| Tên file | `%~nx1` | `$item.Name` |
| Extension | `%~x1` | `$item.Extension` |
| Size | `%~z1` | `$item.Length` đối với FileInfo |
| Last write | `%~t1` | `$item.LastWriteTimeUtc` |
| File attributes | `%~a1` | `$item.Attributes` |
| Path exists | `IF EXIST` | `Test-Path -LiteralPath` |
| Script exit status | `EXIT /B n` | `exit n` hoặc error handling theo context |

### Lợi ích của object data

`$item.Length` là một giá trị số, `$item.LastWriteTimeUtc` là DateTime; bạn có thể chuyển chúng thành JSON hoặc kiểm tra bằng predicate mà không phải parse output text locale-specific như `%~t1`.

Không mặc định PowerShell cũng tự xử lý mọi tình huống an toàn: input vẫn cần validate, permission vẫn cần kiểm tra và filesystem có thể thay đổi sau khi đọc.

## 42. Tham số trên Bash và giới hạn so sánh

Bash cũng có tham số vị trí nhưng cú pháp và ngữ nghĩa khác:

~~~bash
#!/usr/bin/env bash

printf 'script invocation: %s\n' "$0"
printf 'first argument: %s\n' "${1-}"
printf 'argument count: %s\n' "$#"

printf 'all arguments individually:\n'
printf '[%s]\n' "$@"
~~~

Trong Bash:

- `$0` là cách script/shell được gọi, không phải full path bất biến.
- `$1` là argument thứ nhất.
- `"$@"` mở rộng mỗi argument như một phần tử riêng trong những context phù hợp.
- `$#` là số lượng arguments.
- `shift` dịch tham số vị trí của shell, không phải CMD `SHIFT /1`.
- Thư mục chứa Bash script cần được xác định theo mục đích và khả năng filesystem, không dùng `%~dp0`.

### Ví dụ thư mục script trên Bash

~~~bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
printf '%s\n' "$script_dir"
~~~

Đây là cách thường gặp cho **Bash script file**. Nó có những giới hạn với symlink, tên path/relative invocation và môi trường đặc biệt; không thay thế việc xác định file identity khi security quan trọng.

### Bảng đối chiếu

| Đặc điểm | CMD batch | Bash |
| --- | --- | --- |
| Đối số đầu | `%1` | `$1` |
| Tập đối số | `%*` | `"$@"` |
| Số lượng đối số | Không có một biến batch array/count mặc định tương đương hoàn toàn | `$#` |
| Dịch vị trí | `SHIFT` / `SHIFT /1` | `shift` |
| Bỏ quote wrapper | `%~1` | Shell đã phân tích quotes ở lớp gọi; `"$1"` khi dùng |
| Full path/filename | `%~f1`/`%~nx1` | Dùng pathname utilities/API |
| Trạng thái kết thúc | `ERRORLEVEL`/`EXIT /B` | `$?`/`exit` |
| Quote path | `"%~1"` thường gặp | `"$1"` |
| Delayed expansion | `!VAR!` | Không cùng cơ chế; shell expansion có rules riêng |

**Không dịch theo ký tự** từ một ngôn ngữ sang ngôn ngữ khác. Cần dịch theo hợp đồng process, arguments và filesystem.

## 43. Windows file names, Unicode và code page của CMD

Tên file Windows có thể chứa các ký tự Unicode ngoài ASCII. CMD batch xử lý command text/output qua nhiều yếu tố:

- Code page và encoding của `cmd.exe`/console.
- Encoding của chính file `.cmd`.
- Cách launcher tạo command line.
- Encoding của redirection và native command.
- Font/terminal emulator render ký tự.
- Locale và phiên Windows.

### Vì sao không chỉ chạy `CHCP 65001` rồi xem như xong?

`CHCP 65001` yêu cầu chuyển active console code page sang UTF-8 khi được hỗ trợ. Nhưng nó:

- Không đảm bảo mọi `.cmd` file được đọc đúng nếu encoding/byte order không phù hợp.
- Không biến mọi native executable cũ thành UTF-8 aware.
- Không sửa logic quoting/expansion hoặc lỗi ký tự đặc biệt.
- Có thể làm một số ứng dụng phụ thuộc code page khác hoạt động khác.

Nếu workflow bắt buộc hỗ trợ đầy đủ Unicode trong input filenames, output và log, PowerShell 7/.NET hoặc một ứng dụng sử dụng Unicode filesystem APIs thường có mô hình dễ kiểm chứng hơn.

### Tránh tự in path nhạy cảm vào log

Một đường dẫn có thể chứa tên user, project nội bộ hoặc thông tin tổ chức. Chỉ log phần cần chẩn đoán và quản lý quyền file log; không in environment/đường dẫn đầy đủ lên kênh công khai theo mặc định.

## 44. Mẫu batch chỉ đọc: kiểm tra một file path

Lưu thành `inspect-input.cmd` trong một thư mục học tập:

~~~bat
@echo off
setlocal DisableDelayedExpansion

rem Usage: inspect-input.cmd "C:\Lab Files\report.csv"
rem This diagnostic example never edits the input file.

if "%~1"=="" goto usage
if not "%~2"=="" goto usage

if not exist "%~f1" goto missing

rem Common directory detection by testing a trailing separator.
if exist "%~f1\" goto is_directory

echo Input value: "%~1"
echo Full path: "%~f1"
echo Directory: "%~dp1"
echo File name: "%~nx1"
echo Base name: "%~n1"
echo Extension: "%~x1"
echo Attributes: %~a1
echo Last modified: %~t1
echo Size in bytes: %~z1
exit /b 0

:usage
echo Usage: inspect-input.cmd FILE 1>&2
exit /b 2

:missing
echo File does not exist: "%~f1" 1>&2
exit /b 3

:is_directory
echo Expected a file, received a directory: "%~f1" 1>&2
exit /b 4
~~~

### Điều script làm

1. Không sửa file input.
2. Dùng `SETLOCAL` và tắt delayed expansion để giảm tác động với tên chứa `!` ở những trường hợp thông thường.
3. Yêu cầu đúng một argument theo giao kèo đơn giản.
4. Kiểm tra existence trước khi hỏi metadata.
5. Cố phân biệt directory với file bằng mẫu kiểm tra path kết thúc separator.
6. In các trường path/metadata để học modifier.
7. Trả status 0/2/3/4 có ý nghĩa.

### Điều script không bảo đảm

- Không phải validator bảo mật cho mọi chuỗi quote/metacharacters.
- `IF EXIST` và mẹo thêm trailing separator không thay thế API file-type có cấu trúc cho mọi filesystem/reparse point.
- File có thể biến mất hoặc thay đổi giữa existence check và metadata read.
- Metadata date/time là biểu diễn phụ thuộc locale.
- Không xử lý đệ quy, symlink identity, ACL, network failures phức tạp.
- Không đảm bảo Unicode/encoding ở mọi phiên CMD.
- Không chạy được trên PowerShell bằng cách copy nội dung lệnh vào `.ps1`.

### Phép thử thủ công an toàn

Tạo một file test riêng trong thư mục bạn có quyền quản lý, ví dụ file `sample report.txt`, rồi gọi:

~~~bat
inspect-input.cmd "C:\Lab Files\sample report.txt"
echo Exit code: %ERRORLEVEL%
~~~

Đường dẫn chỉ minh họa. Nếu file không có thật, script dự kiến trả mã 3. Đừng tạo/ghi đè một file production chỉ để kiểm tra một đoạn code học tập.

## 45. Kịch bản gọi script từ thư mục khác

Giả sử file và folder:

~~~text
C:\Tools\Inspector\
  inspect-input.cmd
  config\
    settings.ini

D:\Projects\Client A\
  report.csv
~~~

Bạn đang ở:

~~~text
D:\Projects\Client A
~~~

và chạy:

~~~bat
"C:\Tools\Inspector\inspect-input.cmd" "report.csv"
~~~

Trong batch:

- `%~dp0` trỏ tới `C:\Tools\Inspector\`.
- `%~f1` trỏ tới `D:\Projects\Client A\report.csv` theo working directory.
- `%~dp1` trỏ tới nơi chứa file `report.csv`.
- `%~nx1` là `report.csv`.
- `%CD%` ban đầu là `D:\Projects\Client A` nếu caller không đổi cwd.

### Hai nguồn path khác nhau trong cùng script

~~~bat
@echo off
type "%~dp0config\settings.ini"
type "%~f1"
~~~

Dòng thứ nhất đọc **cấu hình bên cạnh script**. Dòng thứ hai đọc **input do caller chọn**. Đừng thay `%~dp0` bằng `%~dp1` hoặc ngược lại khi mục tiêu khác nhau.

### Vì sao đây là pattern tốt cho automation?

- Script có thể được gọi từ CI/Task Scheduler/shortcut ở cwd khác mà vẫn tìm config đặt cạnh script.
- Input tương đối vẫn được giải thích theo cwd của caller, là một hợp đồng có thể mô tả.
- Script không cần thay cwd global để tìm file config.
- Việc debug dễ dàng: bạn biết rõ nguồn gốc từng path.

Nếu chạy qua Task Scheduler, hãy xác định **Start in/working directory** cho input tương đối hoặc ưu tiên input path tuyệt đối. Không mặc định Task Scheduler có cùng cwd với terminal người dùng.

## 46. Bảng chẩn đoán những lỗi tham số batch và đường dẫn

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra và sửa |
| --- | --- | --- |
| `%1` có dấu nháy ở đầu/cuối | Caller đã quote argument chứa space | Dùng `%~1` khi cần giá trị không có wrapper quote; quote lại khi đưa path vào command |
| `TYPE %~1` báo sai path | Khoảng trắng bị tách thành nhiều arguments | `TYPE "%~1"` trong bối cảnh path thông thường |
| `%~f1` trỏ sai thư mục | Input là relative path, cwd khác dự kiến | Quan sát `%CD%`, dùng absolute path hoặc contract rõ |
| `%0` không phải absolute path | Script được gọi bằng tên/relative path | Dùng `%~f0` trước khi SHIFT, không giả định `%0` bất biến |
| `%~dp0` không bằng `%CD%` | Script directory khác working directory | Dùng đúng biểu thức theo mục tiêu |
| `%~dp0` biến mất sau SHIFT | `SHIFT` có thể dịch vị trí 0 | Lưu script directory ở đầu, hoặc `SHIFT /1` khi phù hợp |
| `%*` vẫn in đối số cũ sau SHIFT | `%*` không phản ánh SHIFT | Duyệt bằng tham số vị trí hiện tại, không lấy `%*` làm remainder |
| `%10` không phải tham số thứ 10 | CMD parse vị trí khác kỳ vọng | Dùng SHIFT/thiết kế parser |
| `%~x1` chỉ là `.gz` | Modifier lấy extension cuối | Không suy từ tên file ra content format |
| `%~z1` rỗng/không đúng | File thiếu, là directory hoặc truy cập metadata khó | Kiểm tra tồn tại, loại tài nguyên, quyền |
| `%~t1` không parse được | Date/time là chuỗi phụ thuộc locale | Dùng datetime object trong PowerShell/.NET |
| `%~s1` không tạo tên 8.3 | Volume/FS không hỗ trợ tên ngắn | Không dựa vào short path để tránh quoting |
| `%~$PATH:1` rỗng | File không ở thư mục PATH, tên sai hoặc environment khác | So PATH, absolute path và lookup của shell thực |
| CMD tìm tool khác PowerShell | Khác command resolution/alias/function/PATHEXT | `where.exe` vs `Get-Command` và absolute executable path |
| `C:foo` khác `C:\foo` | Drive-relative path | Yêu cầu absolute input hoặc xác định per-drive cwd |
| `CD /D` không vào UNC | CMD không dùng UNC cwd theo cách đó | Xem `PUSHD`/`POPD` khi policy, quyền phù hợp |
| `echo %VAR%` trong ngoặc in giá trị cũ | Percent expansion tại parse time | Dùng delayed expansion với biến kiểm soát hoặc tách khối |
| `!` biến mất khỏi tên file | Delayed expansion diễn giải dấu chấm than | Tắt delayed expansion ở đoạn xử lý path |
| Dấu `&`/`|` làm lệnh tách đôi | Argument không được quote hoặc bị double parse | Đừng ghép input vào command string; validate/call API |
| `FOR %%F` lỗi ngay ở CMD prompt | Trong prompt thường chỉ có một dấu `%` | Dùng `%F` trực tiếp; `%%F` trong batch |
| `FOR /F` bỏ qua dòng rỗng | Text parsing semantics của FOR /F | Dùng parser phù hợp hoặc PowerShell/.NET |
| `CALL` khiến ký tự đặc biệt đổi nghĩa | Thêm parse/expansion stage | Không double-expand input, giảm CALL với dữ liệu không tin cậy |
| `IF ERRORLEVEL 1` đúng với 2 hoặc 5 | Toán tử kiểm tra `>=` | Kiểm tra theo thứ tự hoặc lấy status rõ ràng |
| `%ERRORLEVEL%` trong block là giá trị cũ | Percent expansion trước khi command chạy | Dùng `IF ERRORLEVEL` đúng điểm hoặc block/subroutine khác |
| Script đóng cả terminal | Dùng `EXIT` thay `EXIT /B` | Chỉ kết thúc batch bằng `EXIT /B` nếu muốn trả về caller |
| Một tên file được báo tồn tại nhưng không đọc được | `IF EXIST` không bảo đảm quyền/type | Xử lý lỗi tại bước mở file thật |
| File khác bị ghi đè | Output name được dựng và ghi không kiểm tra | Dùng workspace riêng, báo overwrite và cơ chế commit |
| File bị đổi giữa check và dùng | TOCTOU, concurrent writes, reparse points | Dùng API/handle và protocol an toàn nếu quan trọng |
| Unicode bị sai trong log CMD | Encoding/code page và terminal mismatch | Kiểm tra pipeline; dùng PowerShell/.NET cho Unicode phức tạp |
| Batch chạy từ Task Scheduler không tìm config | Cwd của task khác terminal | Dùng `%~dp0` cho config đi kèm, set Start in phù hợp |
| PowerShell gọi batch sai dấu quote | Hai parser khác và native argument passing | Gọi `& 'script.cmd' 'path'`, kiểm tra version/argv |
| Argument rỗng khiến vòng SHIFT dừng sớm | Vòng dùng `if "%~1"==""` làm sentinel | Thiết kế interface không có empty args hoặc dùng parser khác |
| Tên chứa `%` khó truyền chính xác | CMD có giai đoạn percent expansion | Kiểm thử từng lớp parse hoặc chuyển xử lý path sang API |
| File có .txt nhưng không phải text | Extension không xác nhận nội dung | Validate định dạng file khi thật sự đọc |

### Một quy trình debug có thể lặp lại

1. Ghi lại **cách gọi chính xác**: CMD prompt, batch khác, PowerShell, shortcut hay scheduler.
2. Kiểm tra `%0`, `%~f0`, `%~dp0`, `%1`, `%~1` và `%CD%` — chỉ trong sandbox, không in path nhạy cảm vào log công khai.
3. So full path theo `%~f1` với ý định caller.
4. Nếu có `SHIFT`, kiểm tra thời điểm dịch vị trí và việc dùng `%*`.
5. Nếu có `FOR`, phân biệt `%%F` với `%1` và giai đoạn mở rộng.
6. Nếu có block `(...)`, kiểm tra percent expansion và delayed expansion.
7. Nếu có `CALL`/`cmd /c`, xác định **số cấp parser**.
8. Khi thao tác filesystem, kiểm tra tồn tại, loại file và mã lỗi **ở chính thao tác cần làm**.
9. Nếu input có ký tự đặc biệt phức tạp, giảm độ phức tạp bằng PowerShell/.NET.
10. Chỉ sau khi có nguyên nhân mới thay script thật, có backup/review và regression test.

## 47. Bài tập thực hành có đáp án

Các bài tập dưới đây giả định bạn đang viết **file `.cmd` hoặc `.bat`**, trừ khi được ghi rõ là thao tác tại Command Prompt hoặc PowerShell. Các tên file/đường dẫn là minh họa; không tự tạo hoặc sửa file production để thử.

### Bài 1 — Tham số đầu tiên

**Câu hỏi:** Khi chạy `demo.cmd alpha beta`, `%1` và `%2` là gì?

**Đáp án:** `%1` là `alpha`, `%2` là `beta`. `%0` tham chiếu batch command hiện tại.

### Bài 2 — Các tham số còn lại

**Câu hỏi:** `%*` có bao gồm `%0` không?

**Đáp án:** Không. `%*` biểu diễn các đối số được truyền cho batch theo quy tắc CMD, không gồm vị trí `%0`.

### Bài 3 — Quote từ caller

**Tình huống:** `demo.cmd "C:\Project A\report.csv"`. `%1` và `%~1` khác nhau ra sao?

**Đáp án:** `%1` thường chứa cả cặp dấu quote, còn `%~1` bỏ cặp wrapper quote. Khi truyền path cho command, dùng `"%~1"` trong bối cảnh path thông thường.

### Bài 4 — Đường dẫn đầy đủ

**Yêu cầu:** In full path từ đối số thứ nhất.

**Đáp án:**

~~~bat
@echo off
echo Full: "%~f1"
~~~

Giá trị không tự chứng minh file tồn tại.

### Bài 5 — Tên và phần mở rộng

**Yêu cầu:** In file name kèm extension nhưng không kèm directory.

**Đáp án:**

~~~bat
@echo off
echo File name: "%~nx1"
~~~

### Bài 6 — Tên không có phần mở rộng cuối

**Tình huống:** Input là `C:\Backup\archive.tar.gz`. `%~n1` là gì?

**Đáp án:** Thông thường `archive.tar`; `%~x1` là `.gz`. Modifier tách theo **extension cuối**, không hiểu định dạng archive đa phần mở rộng.

### Bài 7 — Thư mục chứa script

**Yêu cầu:** Tìm file `config.ini` nằm cạnh batch file mà không đổi current directory.

**Đáp án:**

~~~bat
type "%~dp0config.ini"
~~~

Chỉ chạy nếu file tồn tại và có quyền đọc. `%~dp0` là thư mục script, không phải cwd của caller.

### Bài 8 — Đường dẫn tương đối

**Tình huống:** Đang ở `D:\Reports`, gọi `C:\Tools\inspect.cmd .\input.csv`. `%~f1` thường chỉ đâu?

**Đáp án:** `D:\Reports\input.csv` theo working directory lúc giải path, không phải `C:\Tools\input.csv`.

### Bài 9 — `%CD%` và `%~dp0`

**Câu hỏi:** Hai biểu thức có luôn bằng nhau không?

**Đáp án:** Không. `%CD%` là current working directory; `%~dp0` là nơi chứa script theo mở rộng đường dẫn.

### Bài 10 — File tồn tại?

**Yêu cầu:** Kiểm tra đối số 1 có trỏ tới một path tồn tại không.

**Đáp án:**

~~~bat
if not exist "%~f1" (
    echo Not found 1>&2
    exit /b 3
)
~~~

`IF EXIST` không tự bảo đảm đây là regular file hoặc có quyền đọc. Nếu interface yêu cầu file cụ thể, kiểm tra thêm.

### Bài 11 — File size

**Yêu cầu:** In kích thước theo byte của tệp đối số 1 đã được xác minh tồn tại.

**Đáp án:**

~~~bat
echo Bytes: %~z1
~~~

Đừng dùng `SET /A` cho tính toán tổng kích thước rất lớn nếu không xét giới hạn số học.

### Bài 12 — Last modified

**Yêu cầu:** In thời gian sửa cuối của tệp.

**Đáp án:**

~~~bat
echo Modified: %~t1
~~~

Đây là chuỗi trình bày phụ thuộc locale; nếu cần timestamp ISO và tính toán, dùng API datetime phù hợp.

### Bài 13 — Attributes

**Yêu cầu:** In attributes của đối số 1.

**Đáp án:**

~~~bat
echo Attributes: %~a1
~~~

Không coi nó là toàn bộ ACL hoặc chính sách truy cập.

### Bài 14 — Short filename

**Câu hỏi:** `%~s1` có luôn bỏ dấu cách và tạo tên 8.3 hợp lệ không?

**Đáp án:** Không. Tên ngắn có thể không tồn tại theo volume/filesystem/config. Dùng quoting/path API thay vì phụ thuộc short names.

### Bài 15 — Tìm theo PATH

**Yêu cầu:** Tìm path của tên file được truyền ở `%1` trong danh sách directories của PATH.

**Đáp án:**

~~~bat
echo Path search result: %~$PATH:1
~~~

Nếu không tìm thấy có thể rỗng; không đồng nhất với ShellExecute hoặc tất cả lookup rules của Windows.

### Bài 16 — Chín tham số

**Câu hỏi:** `%10` có phải tham số 10 theo cùng cách `%9` là tham số 9 không?

**Đáp án:** Không. Dùng `SHIFT` hoặc thiết kế một parser/giao diện khác để truy cập nhiều tham số.

### Bài 17 — SHIFT

**Yêu cầu:** Sau khi xử lý `%1`, chuyển argument kế tiếp vào vị trí `%1`.

**Đáp án:**

~~~bat
shift
~~~

Hoặc `SHIFT /1` trong môi trường hỗ trợ nếu muốn giữ `%0`.

### Bài 18 — SHIFT và `%*`

**Câu hỏi:** Sau một `SHIFT`, `%*` có chỉ còn các argument chưa xử lý không?

**Đáp án:** Không. `%*` không được thay đổi bởi SHIFT. Không dùng nó như remainder.

### Bài 19 — Giữ script directory khi SHIFT

**Yêu cầu:** Giữ nơi chứa script khi cần dùng SHIFT nhiều lần.

**Đáp án:**

~~~bat
@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
shift
echo Original directory: "%SCRIPT_DIR%"
~~~

Lưu trước khi dịch; `SHIFT /1` cũng là lựa chọn khi command extensions phù hợp.

### Bài 20 — FOR variable trong batch

**Yêu cầu:** Dùng biến FOR `F` để in tên file không kèm directory.

**Đáp án:**

~~~bat
for %%F in ("C:\Lab Files\demo.txt") do @echo %%~nxF
~~~

Dùng `%%F` trong batch, không phải `%F` của CMD prompt tương tác.

### Bài 21 — FOR tại Command Prompt

**Yêu cầu:** Viết phiên bản trực tiếp ở CMD prompt của bài 20.

**Đáp án:**

~~~bat
for %F in ("C:\Lab Files\demo.txt") do @echo %~nxF
~~~

### Bài 22 — `%~f1` và `%%~fF`

**Câu hỏi:** Chúng có cùng nguồn dữ liệu không?

**Đáp án:** Không nhất thiết. `%~f1` lấy từ **batch argument vị trí 1**; `%%~fF` lấy từ **biến vòng lặp FOR tên F** trong batch.

### Bài 23 — Parse time trong khối

**Tình huống:**

~~~bat
set "N=old"
(
    set "N=new"
    echo %N%
)
~~~

**Đáp án:** Giá trị được in có thể là `old` vì `%N%` mở rộng khi CMD parse cả khối, trước khi lệnh SET bên trong thực thi.

### Bài 24 — Delayed expansion

**Yêu cầu:** In giá trị N mới trong khối khi giá trị liên tục thay đổi.

**Đáp án:**

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "N=old"
(
    set "N=new"
    echo !N!
)
~~~

Nhưng delayed expansion có nguy cơ làm hỏng dữ liệu file path chứa dấu `!`; cần dùng trong scope phù hợp.

### Bài 25 — Đường dẫn có `!`

**Câu hỏi:** Vì sao không luôn bật `EnableDelayedExpansion` khi xử lý tên file?

**Đáp án:** `!` có ý nghĩa mở rộng biến muộn; một path chứa ký tự đó có thể bị biến đổi trong một số giai đoạn parsing, nhất là khi dùng FOR. Chỉ bật khi cần, hoặc dùng PowerShell/.NET cho path phức tạp.

### Bài 26 — `CALL` và batch file khác

**Yêu cầu:** Gọi `helper.cmd` rồi tiếp tục chạy batch hiện tại.

**Đáp án:**

~~~bat
call "%~dp0helper.cmd"
if errorlevel 1 exit /b 1
echo Helper finished successfully.
~~~

Mẫu chỉ phù hợp khi helper là code tin cậy và có file thật. Tránh double-expansion với dữ liệu không tin cậy.

### Bài 27 — Kiểm tra mã lỗi

**Câu hỏi:** `IF ERRORLEVEL 3` nghĩa là “status bằng 3” phải không?

**Đáp án:** Không. Nó kiểm tra **status lớn hơn hoặc bằng 3** theo quy tắc CMD.

### Bài 28 — Trả mã lỗi mà không đóng cả CMD

**Yêu cầu:** Batch cần kết thúc với status 2 khi thiếu input.

**Đáp án:**

~~~bat
if "%~1"=="" exit /b 2
~~~

`EXIT /B` thường phù hợp để kết thúc batch/subroutine, thay vì `EXIT` có thể đóng CMD process.

### Bài 29 — UNC path

**Câu hỏi:** Tại sao `CD /D "\\server\share\dir"` có thể không đổi directory như dự kiến?

**Đáp án:** CMD thường không hỗ trợ UNC làm current directory theo cách đó. `PUSHD`/`POPD` có thể hỗ trợ share bằng drive tạm khi command extensions, quyền và kết nối phù hợp; không phải bypass quyền mạng.

### Bài 30 — Drive-relative path

**Câu hỏi:** `C:folder\file.txt` và `C:\folder\file.txt` có giống nhau không?

**Đáp án:** Không. Dạng không có dấu `\` sau colon có thể tương đối với current directory của ổ C; dạng có `C:\` anchored ở root của ổ C.

### Bài 31 — PowerShell script directory

**Yêu cầu:** Trong file `.ps1`, dùng thư mục script để xây đường dẫn tới `config\defaults.json`.

**Đáp án:**

~~~powershell
$config = Join-Path $PSScriptRoot 'config\defaults.json'
~~~

`$PSScriptRoot` là biến tự động phù hợp trong script context; không dùng `%~dp0` trong PowerShell.

### Bài 32 — PowerShell Get-Item

**Yêu cầu:** Lấy full path/size/last modified dưới dạng object data cho file thật.

**Đáp án:**

~~~powershell
$item = Get-Item -LiteralPath 'C:\Lab Files\demo.txt' -ErrorAction Stop
$item.FullName
$item.Length
$item.LastWriteTimeUtc
~~~

Chỉ dùng khi file tồn tại; `Length` có ý nghĩa file size đối với FileInfo.

### Bài 33 — Bash positional parameters

**Yêu cầu:** Trong Bash, in từng argument không tự gộp theo khoảng trắng.

**Đáp án:**

~~~bash
printf '[%s]\n' "$@"
~~~

`"$@"` không giống `%*` của CMD; hai shell có parsing/quoting khác nhau.

### Bài 34 — Extension không phải content type

**Tình huống:** `%~x1` trả `.json`. Có đủ để kết luận file là JSON hợp lệ không?

**Đáp án:** Không. Phải mở/parse/validate file bằng parser JSON phù hợp nếu cần độ tin cậy.

### Bài 35 — Thiết kế output an toàn

**Yêu cầu:** Đặt tên output dự kiến từ `report.csv` thành `report-checked.txt` nhưng chưa ghi file.

**Đáp án:**

~~~bat
echo Proposed output: "%~n1-checked.txt"
~~~

Trước khi tạo thật phải chọn thư mục đích, kiểm tra overwrite, quyền và race conditions.

### Bài 36 — Chọn công cụ

**Tình huống:** Một dịch vụ nhận tên file từ Internet, có Unicode và ký tự đặc biệt, cần validate path và trả JSON. Có nên dùng `%~f1` và `FOR /F` làm parser chính?

**Đáp án:** Không phù hợp. Dùng application framework/PowerShell/.NET filesystem APIs với input validation, path policies, quyền truy cập và JSON serializer; batch expansion không phải lớp bảo mật đủ mạnh cho input tùy ý.

## 48. Checklist viết batch xử lý tham số và path

- [ ] Tôi biết script đang được thực thi bởi **cmd.exe**, không phải Bash hoặc PowerShell.
- [ ] Tôi phân biệt `%0` (batch command) và `%1`..`%9` (arguments).
- [ ] Tôi hiểu `%*` biểu diễn arguments nhưng không phải một mảng có typed elements.
- [ ] Tôi không dùng `%10` để lấy trực tiếp đối số thứ mười.
- [ ] Tôi hiểu `%1` có thể chứa dấu quote wrapper còn `%~1` bỏ nó theo quy tắc CMD.
- [ ] Tôi **quote lại toàn bộ path** khi truyền nó làm một argument cho command.
- [ ] Tôi không coi dấu quote là cơ chế chống injection chung cho input không tin cậy.
- [ ] Tôi biết `%~f1` tạo dạng full path nhưng không chứng minh file tồn tại.
- [ ] Tôi phân biệt `%~d1`, `%~p1`, `%~n1`, `%~x1`.
- [ ] Tôi dùng `%~dp1` để lấy drive + directory của input khi phù hợp.
- [ ] Tôi dùng `%~nx1` để lấy filename kèm extension.
- [ ] Tôi không coi file extension là validator cho định dạng nội dung.
- [ ] Tôi biết `%~dp0` trỏ tới thư mục script, không phải current directory của caller.
- [ ] Tôi kiểm tra `%CD%` khi input là relative path.
- [ ] Tôi giữ script directory **trước `SHIFT`** hoặc dùng `SHIFT /1` nếu cần.
- [ ] Tôi không mong `%*` thay đổi sau `SHIFT`.
- [ ] Tôi kiểm soát cách xử lý đối số rỗng nếu vòng SHIFT dùng sentinel rỗng.
- [ ] Tôi dùng `%~a1`, `%~t1`, `%~z1` cho quan sát metadata khi file tồn tại.
- [ ] Tôi không parse thời gian `%~t1` như định dạng timestamp portable.
- [ ] Tôi không coi size byte là số ký tự Unicode hoặc số dòng.
- [ ] Tôi không dùng `SET /A` cho tổng file size vượt khả năng số nguyên CMD.
- [ ] Tôi không dựa vào `%~s1` như phương pháp chuẩn để bỏ dấu cách.
- [ ] Tôi hiểu `%~$PATH:1` chỉ là một loại tìm kiếm trong environment path.
- [ ] Tôi xác minh executable path nếu batch gọi tool quan trọng.
- [ ] Tôi phân biệt batch modifier `%~f1` với FOR modifier `%%~fF`.
- [ ] Tôi nhớ CMD prompt dùng `%F` còn batch file dùng `%%F` cho FOR variables.
- [ ] Tôi không nhầm `FOR /F` text parsing với xử lý filesystem có cấu trúc.
- [ ] Tôi kiểm tra percent expansion parse-time trong khối `(...)`.
- [ ] Tôi dùng delayed expansion chỉ khi cần giá trị biến thay đổi trong block.
- [ ] Tôi cân nhắc tắt delayed expansion khi xử lý path có `!`.
- [ ] Tôi chú ý các ký tự `&`, `|`, `^`, `%`, `!` và dấu ngoặc.
- [ ] Tôi không dùng `CALL`/`cmd /c` để double-expand dữ liệu không tin cậy.
- [ ] Tôi hiểu `IF ERRORLEVEL n` là kiểm tra **>= n**, không phải so sánh bằng.
- [ ] Tôi kiểm tra exit status ngay sau command cần kiểm tra.
- [ ] Tôi không dùng `%ERRORLEVEL%` trong cùng khối sau command và mong giá trị mới.
- [ ] Tôi dùng `EXIT /B` với status rõ để hoàn tất batch/subroutine.
- [ ] Tôi dùng `SETLOCAL` để giảm thay đổi environment của caller.
- [ ] Tôi không coi `SETLOCAL` là transaction hoặc sandbox bảo mật.
- [ ] Tôi không mặc định `C:relative` tương đương `C:\absolute`.
- [ ] Tôi hiểu UNC path không có drive letter giống path ở local drive.
- [ ] Tôi không mặc định `CD /D` sẽ dùng được UNC cwd.
- [ ] Tôi chỉ dùng `PUSHD`/`POPD` với share được phép truy cập.
- [ ] Tôi không tự ý sửa PATH/registry/mapped drives để sửa một input path.
- [ ] Tôi phân biệt `%~dp0config.ini` và `%~f1` theo nguồn gốc file.
- [ ] Tôi biết launcher PowerShell có các quy tắc quote/argv khác CMD.
- [ ] Tôi hiểu PowerShell dùng `$PSScriptRoot` và filesystem objects thay vì `%~dp0`.
- [ ] Tôi hiểu Bash dùng `"$@"`, `$1`, `shift` chứ không dùng `%1`/`SHIFT`.
- [ ] Tôi dùng PowerShell/.NET khi cần Unicode, nested data hoặc path parser mạnh.
- [ ] Tôi không in path/credential nhạy cảm vào log công khai.
- [ ] Tôi chỉ thao tác file/thư mục thuộc đúng workflow và có đường quay lại.
- [ ] Tôi kiểm tra file đã tồn tại, loại tài nguyên và quyền trước khi thao tác nguy hiểm.
- [ ] Tôi hiểu TOCTOU và không coi `IF EXIST` là khóa file.
- [ ] Tôi không ghi đè file thật chỉ để kiểm tra một ví dụ học tập.
- [ ] Tôi có bài thử cho path chứa space, non-ASCII và các ký tự đặc biệt được hỗ trợ.
- [ ] Tôi có thể giải thích chính xác giá trị từ mỗi modifier trước khi dùng nó trong automation.

## 49. Ghi nhớ

**Tham số batch là các biến vị trí do CMD cung cấp**, với `%0` dành cho batch command và `%1`..`%9` cho arguments. `%*` biểu diễn toàn bộ arguments theo cơ chế CMD, nhưng **không thay đổi khi `SHIFT` dịch vị trí**. Trong script cần xử lý nhiều hơn chín arguments, sử dụng SHIFT theo hợp đồng; nếu vẫn cần thư mục script, lưu `%~dp0` từ đầu hoặc dùng `SHIFT /1` với command extensions phù hợp.

**CMD có cú pháp mở rộng đường dẫn mạnh nhưng không phải filesystem API có kiểu.** `%~1` bỏ quote wrapper, `%~f1` tạo full path, `%~d1`/`%~p1`/`%~n1`/`%~x1` tách thành phần, còn `%~dp1` và `%~nx1` kết hợp các phần thường dùng. `%~a1`/`%~t1`/`%~z1` cung cấp metadata theo biểu diễn CMD khi path hợp lệ; `%~s1` phụ thuộc short-name support và `%~$PATH:1` chỉ tìm file theo một danh sách thư mục. **Không coi full path, extension hay metadata text là chứng cứ đầy đủ về tồn tại, quyền hoặc nội dung file.**

**Thư mục script khác current directory.** `%~dp0` giúp mở file cấu hình đặt cạnh batch, còn `%~f1` diễn giải input caller truyền vào, có thể tương đối với cwd hiện tại. Đặt dấu quote quanh **toàn bộ path** khi gọi command; nhận diện dạng drive-relative `C:foo`, absolute `C:\foo` và UNC `\\server\share\foo`. Đổi cwd bằng `CD /D`/`PUSHD` phải có chủ đích; tốt hơn truyền absolute path khi tool cho phép.

**Mối nguy của batch nằm ở nhiều giai đoạn parsing.** `%VAR%` trong khối `(...)` có thể được mở rộng trước các lệnh bên trong; `!VAR!` giúp delayed expansion nhưng có thể gây hỏng dữ liệu chứa `!`. `CALL` có thể tạo thêm một vòng expansion, `FOR` dùng cú pháp `%%F` trong file nhưng `%F` trong CMD prompt, và `IF ERRORLEVEL n` kiểm tra **mã lớn hơn hoặc bằng n**. Khi cần xử lý input không tin cậy hoặc tên file phức tạp, giải pháp bền vững thường là **PowerShell parameter binding + `Get-Item -LiteralPath` hoặc .NET filesystem API** thay vì tiếp tục nối các mẹo escaping.

Một batch script đáng tin phải trả lời được: **tham số đầu vào được parse như thế nào, path được giải dựa trên thư mục nào, script có đổi cwd/environment không, file có được kiểm tra đúng loại/quyền không, và command trả mã thoát nào cho caller?** Khi các câu hỏi này được xác định rõ, các modifier `%~...` trở thành công cụ hữu ích để viết automation Windows ngắn gọn, dễ đọc và dễ kiểm tra.
