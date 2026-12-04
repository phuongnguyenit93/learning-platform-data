# PATHEXT và phần mở rộng chương trình trên Windows

Trong Windows Command Prompt, nhập `git` thường đủ để chạy `git.exe`; nhập `npm` có thể chạy một tệp `npm.cmd` dù người dùng không gõ phần mở rộng. Cơ chế này liên quan đến biến môi trường **`PATHEXT`**. Tuy nhiên, việc tìm được tệp có đuôi phù hợp và việc thực thi được tệp đó là **hai bước khác nhau**. Khi dùng PowerShell, còn phải tính đến alias, function, cmdlet và script của PowerShell.

Bài thuộc chương **PATH và tìm lệnh** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là hiểu cách `PATHEXT` phối hợp với `PATH`, phân biệt các phần mở rộng chương trình phổ biến trên Windows, tự xác minh thứ tự lựa chọn khi trùng tên, sử dụng đúng quoting, và viết script Bash/PowerShell/cmd dễ kiểm tra trong terminal, IDE hoặc CI.

## 1. Hai biến môi trường giải quyết hai câu hỏi khác nhau

`PATH` và `PATHEXT` thường cùng tham gia vào quá trình tìm chương trình theo **tên chưa chỉ rõ đường dẫn hoặc phần mở rộng**.

| Biến | Chứa gì? | Câu hỏi nó hỗ trợ giải quyết |
| --- | --- | --- |
| **`PATH`** | Danh sách **thư mục** tìm chương trình, trên Windows thường phân tách bằng `;`. | “Thử tìm tên chương trình ở những thư mục nào?” |
| **`PATHEXT`** | Danh sách **phần mở rộng tệp** được coi là ứng viên lệnh khi gọi tên không có đuôi; các mục thường phân tách bằng `;`. | “Nếu nhập `tool`, có cần thử các tệp `tool.exe`, `tool.cmd`, `tool.bat`…?” |

Một giá trị `PATHEXT` thường gặp trên Windows có thể tương tự:

```text
.COM;.EXE;.BAT;.CMD;.VBS;.VBE;.JS;.JSE;.WSF;.WSH;.MSC
```

Đây chỉ là **một ví dụ**, không phải danh sách bắt buộc cho mọi phiên bản Windows hoặc mọi máy. Phần mềm cài đặt, chính sách quản trị và môi trường tiến trình có thể thêm hoặc đổi mục. Cần **đọc giá trị thực trên máy** thay vì khẳng định `PATHEXT` luôn giống bảng ví dụ.

Giả sử thư mục `C:\Tools` nằm trong `PATH` và có tệp `C:\Tools\build.cmd`. Khi người dùng nhập `build` trong `cmd.exe`, shell có thể thử phần mở rộng từ `PATHEXT` và tìm ra `build.cmd`. Việc nhập tên ngắn tiện dụng nhưng có thể che giấu **chính xác chương trình được chọn** nếu có nhiều tệp cùng tên.

### Sơ đồ nhận diện lệnh, mức khái niệm

```mermaid
flowchart TD
    A["Người dùng nhập: build"] --> B{"Shell nào?"}
    B -->|"cmd.exe"| C{"Lệnh nội tại của cmd?"}
    C -->|"Có"| D["Thực thi nội tại"]
    C -->|"Không"| E["Tìm ứng viên trong thư mục hiện tại / PATH, theo cơ chế phần mở rộng"]
    B -->|"PowerShell"| F["Xem alias, function, cmdlet và external commands"]
    F --> G["Xét ứng viên phù hợp của PowerShell và hệ điều hành"]
    E --> H["Chương trình được chọn"]
    G --> H
    H --> I["Chạy chương trình, trả đầu ra và mã thoát"]
```

Sơ đồ chỉ cho thấy **những thành phần liên quan**, không định nghĩa một thứ tự tìm kiếm duy nhất cho mọi shell hoặc mọi phiên bản. `PATHEXT` ảnh hưởng việc tìm chương trình trong ngữ cảnh Windows, nhưng không thay thế quy tắc phân giải lệnh riêng của PowerShell.

## 2. Cách `cmd.exe` xử lý tên lệnh

Trong Command Prompt (tức `cmd.exe`), hãy phân biệt ba trường hợp:

1. **Lệnh nội tại**: `cd`, `dir`, `set`, `echo`… được chính `cmd.exe` xử lý; không cần có tệp `dir.exe` hoặc `cd.cmd`.
2. **Lệnh có đường dẫn/phần mở rộng được chỉ rõ**: `C:\Tools\build.cmd` hoặc `.\build.cmd` chỉ đến ứng viên cụ thể. Việc tìm tên không đuôi qua `PATHEXT` không còn cần thiết cho chính tên đó.
3. **Lệnh ngoài bằng tên ngắn**: `build`, `git`, `npm`… có thể được dò theo tên, thư mục hiện tại, danh sách `PATH` và những phần mở rộng được phép trong `PATHEXT`.

Trong môi trường Windows thông thường, `cmd.exe` có thể tìm executable ở **thư mục hiện tại** trước những thư mục trên `PATH` khi nhập tên không có đường dẫn. Điều này khác với PowerShell và một số shell Unix-like, vốn yêu cầu rõ `.\tool.exe` hoặc `./tool` nếu muốn chạy tệp trong thư mục hiện tại mà thư mục đó không nằm trên `PATH`.

Ví dụ kiểm tra trong **Command Prompt**:

```bat
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe git
where.exe git.exe
```

`where.exe git` tìm các đường dẫn tệp có thể phù hợp với tên `git`, còn `where.exe git.exe` chỉ tìm tệp có tên/phần mở rộng rõ ràng hơn. Nếu máy không cài Git hoặc đường dẫn của Git không nằm trong vị trí tìm kiếm, các lệnh `where.exe` có thể báo không tìm thấy; đây là thông tin chẩn đoán bình thường.

**Chú ý:** `where.exe` là tiện ích tìm **tệp trên đường dẫn**. Nó không phản ánh việc tên lệnh bị shell alias, function hay builtin che khuất. Do đó “`where.exe` tìm thấy tệp” chưa đủ để kết luận đó là đối tượng sẽ chạy khi gõ tên trần trong mọi shell.

### `PATHEXT` có quy định chương trình nào *chạy được* không?

Không hoàn toàn. `PATHEXT` chủ yếu giúp shell và công cụ tìm lệnh **xác định các ứng viên phần mở rộng**, đặc biệt khi người dùng bỏ đuôi. Khả năng chạy tệp còn phụ thuộc vào loại tệp, bộ thông dịch, hệ điều hành và chính sách thực thi.

- Tệp `.exe` hoặc `.com` phù hợp với cơ chế tải chương trình của Windows có thể được khởi chạy trực tiếp.
- Tệp `.bat` hoặc `.cmd` là **batch script dành cho cmd.exe** và cần xử lý qua bộ thông dịch lệnh tương ứng.
- Tệp `.ps1` là **PowerShell script**; không tự trở thành executable native chỉ vì tên đuôi được đưa vào `PATHEXT`. Nó được thực thi theo cơ chế PowerShell và chịu các quy định/chính sách của PowerShell.
- Tệp `.py`, `.js` hay các loại tài liệu khác cần runtime, launcher hoặc liên kết kiểu tệp phù hợp. Thêm phần mở rộng vào `PATHEXT` **không tự cài runtime, tạo liên kết hay bảo đảm việc thực thi thành công**.

Nên phân biệt “shell sẽ **thử tìm** tệp nào?” với “hệ thống sẽ **thực thi** tệp theo cơ chế gì?”. Đây là hai câu hỏi liên quan nhưng không đồng nhất.

## 3. Những phần mở rộng Windows cần nhận diện

| Phần mở rộng | Loại thường gặp | Cách gọi và điểm cần lưu ý |
| --- | --- | --- |
| **`.exe`** | Chương trình thực thi Windows. | Có thể chạy `tool.exe`; tên ngắn `tool` có thể tìm thấy qua `PATHEXT`. |
| **`.com`** | Định dạng chương trình thực thi lịch sử, cũng được dùng bởi một số tiện ích trên Windows. | Có thể nằm trước `.exe` trong `PATHEXT` tùy giá trị thực. Đừng suy luận đuôi là tên miền internet. |
| **`.bat`** | Batch file cho `cmd.exe`. | Chạy qua bộ xử lý lệnh cmd; trong batch khác, dùng `call` nếu cần quay về luồng thực thi sau khi gọi batch con. |
| **`.cmd`** | Batch file cho `cmd.exe`. | Gần giống `.bat` về mục đích, nhưng có khác biệt lịch sử về một số tình huống và mã thoát; đừng coi hai loại hoàn toàn giống nhau ở mọi ngữ cảnh. |
| **`.ps1`** | Script PowerShell. | PowerShell có cơ chế nhận diện/khởi chạy script riêng; có thể bị ảnh hưởng bởi execution policy và quy tắc phân giải lệnh. |
| **`.vbs`, `.js`, `.wsf`** | Script thường gắn với Windows Script Host khi thành phần này có sẵn/được phép. | Sự hiện diện trong `PATHEXT` không bảo đảm Windows Script Host đang được bật hay có quyền chạy. |
| **`.py`** | Script Python, khi được cài đặt/liên kết phù hợp. | Cần bộ thông dịch hoặc launcher phù hợp; có thể gọi tường minh `py script.py` hoặc `python script.py` khi có chương trình tương ứng. |
| **`.sh`** | Shell script kiểu Unix. | Không phải batch/executable native do cmd hiểu trực tiếp; cần Bash, WSL hoặc môi trường shell thích hợp. |

Không dùng phần mở rộng làm bằng chứng duy nhất để đánh giá tệp đáng tin cậy. Đổi tên `bad.exe` thành `bad.com`, hoặc dùng tên giống công cụ hệ thống, không làm chương trình trở nên an toàn. Khi quyết định thực thi file, hãy kiểm tra **đường dẫn đầy đủ, nguồn phát hành, quyền trên thư mục và chữ ký/chính sách nếu có**.

### Đối với batch, `call` khác với gọi trực tiếp

Trong một file `driver.cmd`:

```bat
@echo off
echo Truoc khi goi batch khac
call helper.cmd
echo Da quay lai driver.cmd
```

Dòng cuối có thể tiếp tục vì `call` cho phép quay về batch gọi sau khi `helper.cmd` kết thúc. Nếu gọi một batch khác trực tiếp từ batch hiện tại mà không dùng `call`, luồng thực thi có thể được chuyển sang batch được gọi và không trở lại như mong đợi. Ví dụ chỉ minh họa cú pháp; file `helper.cmd` phải thực sự có trong đường dẫn tìm lệnh.

## 4. `PATHEXT` ảnh hưởng đến thứ tự chọn tên trùng ra sao?

Giả sử một thư mục chứa cả `build.cmd` và `build.bat`. Khi người dùng gọi `build`, việc **mục nào được tìm trước** có thể phụ thuộc thứ tự phần mở rộng trong `PATHEXT` cùng với các quy tắc tìm đường dẫn của chương trình gọi.

Ví dụ, nếu môi trường chỉ xét hai đuôi:

```text
PATHEXT=.CMD;.BAT
```

thì khi xét các ứng viên có cùng tên cơ sở trong cùng vị trí, `.cmd` có thể được ưu tiên. Nếu đảo danh sách thành `.BAT;.CMD`, kết quả có thể thay đổi theo. Để kết luận trên máy thực, hãy thực hiện thí nghiệm cô lập bằng tệp thử nghiệm và dùng lệnh kiểm tra. Tránh dựa vào một thứ tự mặc định được nhớ từ máy khác.

**Có hai trục tìm kiếm:** vị trí thư mục và phần mở rộng. Điều quan trọng là không thể chỉ nhìn danh sách `PATHEXT` mà quyết định tuyệt đối tệp thắng trong mọi trường hợp: còn có thư mục hiện tại, thứ tự `PATH`, phần mở rộng nhập tường minh và loại shell.

Ví dụ:

```text
C:\ToolsA\deploy.exe
C:\ToolsB\deploy.cmd
```

Nếu `ToolsA` nằm trước `ToolsB` trên `PATH`, thứ tự thư mục có thể ảnh hưởng việc tìm `deploy`. Nếu có executable hoặc function/alias khác trong PowerShell, kết quả còn có thể khác. Hãy ưu tiên công cụ chẩn đoán thực tế (`where.exe`, `Get-Command -All`) trước khi tự kết luận.

### Tên có phần mở rộng tường minh giúp giảm mơ hồ

Trong `cmd.exe`:

```bat
where.exe deploy
where.exe deploy.cmd
```

Nếu chương trình đúng là `deploy.cmd`, gọi `deploy.cmd` sẽ rõ hơn `deploy`. Nếu muốn kiểm soát cả thư mục lẫn đuôi, dùng đường dẫn có tên đầy đủ, ví dụ:

```bat
"C:\Tools\deploy.cmd"
```

Đường dẫn này chỉ là ví dụ: chỉ chạy khi có tệp thật và tin cậy. Trong PowerShell, nếu đường dẫn có khoảng trắng, cần toán tử gọi `&` như phần tiếp theo.

## 5. PowerShell: `PATHEXT` chỉ là một phần của phân giải lệnh

Trong Windows PowerShell/PowerShell 7 trên Windows, nhập một tên lệnh có thể dẫn tới **alias**, **function**, **cmdlet**, **PowerShell script** hoặc **ứng dụng native**. Quy tắc nhận diện của PowerShell không thể thu gọn thành “thử từng đuôi trong `PATHEXT` rồi chạy”.

Khi nhập tên trần, PowerShell ưu tiên về mặt khái quát:

1. **Alias** được nhận diện tại phiên PowerShell.
2. **Function**.
3. **Cmdlet**.
4. **External command** (ứng dụng thực thi và script được PowerShell nhận diện).

Một alias hoặc function tên `build` có thể che khuất executable `build.exe`, dù `.EXE` xuất hiện trong `PATHEXT`. Ngoài ra, PowerShell có cách nhận diện **`.ps1`** riêng; việc một tệp script `.ps1` được liệt kê/ưu tiên có thể khác với kết quả dò executable của `where.exe`.

### Tìm đúng đối tượng bằng `Get-Command`

Chạy trong **PowerShell trên Windows**:

```powershell
$env:PATHEXT
Get-Command git -All
Get-Command git.exe -All
Get-Command npm -All
Get-Command npm.cmd -All
Get-Command npm.ps1 -All
```

Các kết quả phụ thuộc máy đã cài những chương trình nào. Nếu không có Git/Node.js, `Get-Command` có thể báo không tìm thấy; đó là kết quả hợp lệ.

| Lệnh | Mục đích |
| --- | --- |
| `Get-Command tool` | Hỏi PowerShell hiểu tên `tool` là lệnh gì. |
| `Get-Command tool -All` | Liệt kê thêm các ứng viên cùng tên mà PowerShell biết. |
| `Get-Command tool.exe` | Hỏi theo tên có đuôi cụ thể. |
| `Get-Command tool -CommandType Application` | Hạn chế kết quả ở ứng dụng ngoài; không gồm alias/function/cmdlet. |
| `Get-Command tool \| Format-List *` | Xem loại lệnh, đường dẫn và các thuộc tính phục vụ chẩn đoán. |
| `Get-Command where -All` | Xác nhận `where` có thể là alias `Where-Object`. |
| `where.exe tool` | Dùng công cụ Windows để dò tệp trên các thư mục tìm kiếm. |

Chương trình `where.exe` thường không xem xét function/cmdlet/alias PowerShell. Nếu người dùng nói “`where git` không hoạt động trong PowerShell”, nguyên nhân có thể là `where` đã được giải thành alias `Where-Object`. Hãy dùng **`where.exe`** để gọi rõ tiện ích Windows.

### Vì sao nhập `npm` đôi khi lại chạy `npm.ps1`?

Khi một bộ công cụ cài cả wrapper `npm.cmd` và PowerShell script `npm.ps1`, PowerShell có thể phân giải tên trần `npm` tới script `npm.ps1` trong cấu hình phù hợp. Một số máy sau đó báo lỗi **execution policy**, trong khi `npm.cmd` vẫn chạy được khi gọi theo đuôi tường minh.

Cách điều tra:

```powershell
Get-Command npm -All | Select-Object Name, CommandType, Source, Definition
Get-Command npm.cmd -All
Get-Command npm.ps1 -All
```

Nếu đã xác minh `npm.cmd` là wrapper hợp lệ của công cụ đang dùng, việc gọi `npm.cmd --version` làm rõ lựa chọn. **Không nên thay đổi execution policy toàn máy chỉ vì một lỗi chưa điều tra kỹ**; policy có phạm vi riêng, và cần kiểm tra nguồn script, quyền thực thi và tiêu chuẩn của tổ chức.

Không nên kết luận rằng “`PATHEXT` chứa `.PS1` nên PowerShell mới chạy `.ps1`”. PowerShell có cơ chế thực thi script riêng, trong khi `PATHEXT` chủ yếu liên quan các ứng viên executable khi tìm lệnh trên Windows.

### PowerShell không mặc định chạy ứng dụng từ thư mục hiện tại bằng tên trần

Nếu tệp `tool.exe` nằm trong thư mục đang đứng, PowerShell thường yêu cầu ghi rõ `.\tool.exe` (trừ khi thư mục đó có trong đường tìm kiếm). Cách gọi này làm rõ rằng ta muốn tệp tại thư mục hiện tại:

```powershell
Get-Location
Get-Command .\tool.exe
& '.\tool.exe'
```

Hai dòng cuối yêu cầu file `tool.exe` thật sự tồn tại trong CWD. Nếu đường dẫn chứa khoảng trắng:

```powershell
& 'C:\Program Files\Example Tool\tool.exe' --version
```

Đường dẫn chỉ là ví dụ. Dấu nháy tạo một chuỗi; toán tử `&` yêu cầu PowerShell **thực thi chuỗi đó như đường dẫn lệnh**. Cú pháp này không thể sao chép nguyên xi sang `cmd.exe`.

## 6. Kiểm tra `PATHEXT` và `PATH` trên máy hiện tại

### Trong Command Prompt

```bat
echo %PATHEXT%
echo %PATH%
where.exe cmd
where.exe cmd.exe
```

`where.exe cmd` có thể tìm thấy `cmd.exe` qua phần mở rộng. Nếu biến đã bị tùy chỉnh hoặc tệp không nằm trong đường tìm kiếm đang xét, kết quả khác cũng có ý nghĩa. Không sử dụng `where.exe` như phương pháp phát hiện lệnh nội tại `dir`, `cd` hay `set`.

### Trong PowerShell

```powershell
$env:PATHEXT
$env:PATH -split [IO.Path]::PathSeparator
Get-Command cmd -All
Get-Command cmd.exe -All
where.exe cmd
```

`[IO.Path]::PathSeparator` phù hợp với dấu phân tách danh sách đường dẫn trên nền tảng đang chạy: thường là `;` trên Windows và `:` trên Unix-like. `PATHEXT` là khái niệm của môi trường tìm lệnh Windows; không áp dụng nguyên cơ chế này cho Bash/Linux.

### Nên đọc kết quả theo thứ tự nào?

Hãy kiểm tra **shell hiện tại**, tên lệnh trần, các ứng viên theo đuôi, sau đó mới xem thư mục `PATH`. Ví dụ PowerShell:

```powershell
Get-Command python -All | Select-Object Name, CommandType, Source, Definition
Get-Command python.exe -All
$env:PATH -split [IO.Path]::PathSeparator
$env:PATHEXT
```

Cùng một tên có thể dẫn đến Python đã cài qua nhiều nguồn, stub trong WindowsApps hoặc wrapper của công cụ phát triển. Nếu thấy nhiều ứng viên, hãy kiểm tra **đường dẫn đầy đủ** và **loại lệnh** trước khi sửa `PATH` hay `PATHEXT`.

## 7. Thực hành cô lập: hai batch trùng tên

Ví dụ dưới đây giúp quan sát ảnh hưởng của thứ tự `PATHEXT` đối với hai phần mở rộng **`.BAT`** và **`.CMD`**. Nó tạo một thư mục thử nghiệm **riêng bên trong `%TEMP%`**, thay đổi `PATH` và `PATHEXT` trong `setlocal` rồi dọn các tệp vừa tạo. Chạy dưới dạng **file batch** `pathext-lab.cmd` trong `cmd.exe` trên Windows, không dán các dòng `setlocal` vào dấu nhắc tương tác.

```bat
@echo off
setlocal EnableExtensions

set "LAB_DIR=%TEMP%\pathext-lab-%RANDOM%%RANDOM%"
mkdir "%LAB_DIR%" || exit /b 1

> "%LAB_DIR%\lesson-tool.bat" echo @echo Phien ban BAT
> "%LAB_DIR%\lesson-tool.cmd" echo @echo Phien ban CMD

set "PATH=%LAB_DIR%;%PATH%"

echo === Thu BAT truoc CMD ===
set "PATHEXT=.BAT;.CMD;.EXE;.COM"
where.exe lesson-tool
call lesson-tool

echo === Thu CMD truoc BAT ===
set "PATHEXT=.CMD;.BAT;.EXE;.COM"
where.exe lesson-tool
call lesson-tool

del "%LAB_DIR%\lesson-tool.bat" "%LAB_DIR%\lesson-tool.cmd"
rmdir "%LAB_DIR%"
endlocal
```

Khi hoạt động như dự kiến, chương trình được chạy sau `call lesson-tool` thay đổi tương ứng với thứ tự `.BAT` và `.CMD`, vì cả hai tệp cùng nằm trong một thư mục. `where.exe lesson-tool` cho biết các tệp ứng viên; hãy dựa vào **dòng in thực tế** để xác nhận wrapper nào đã được chọn.

Một số lưu ý khi tự kiểm chứng:

- `setlocal` giúp `PATH` và `PATHEXT` của **batch đang chạy** trở về giá trị cũ sau `endlocal`; tên thư mục ngẫu nhiên giúp giảm khả năng ghi đè tệp thử nghiệm khác.
- `call lesson-tool` được dùng vì ta đang chạy **một batch từ một batch** và muốn quay lại file thí nghiệm để thực hiện các dòng tiếp theo.
- Hai tệp chỉ in thông báo; không chứa lệnh thay đổi dữ liệu bên ngoài thư mục thử nghiệm.
- Nếu biến môi trường, cài đặt hệ thống hoặc việc tạo thư mục bị hạn chế, hãy xem lỗi và kiểm tra bằng các lệnh chỉ đọc ở phần 6 trước khi chạy lại.
- Không dùng thí nghiệm để thay đổi `PATHEXT` ở phạm vi hệ thống. Phần mở rộng tùy chỉnh trong môi trường thật có thể tác động đến những công cụ khác.

### Khi nào việc đổi thứ tự không cho kết quả mong đợi?

Nếu một tệp khác trùng tên nằm trong **thư mục hiện tại** hoặc có cơ chế khác can thiệp tìm lệnh, có thể cần kiểm tra vị trí thực sự được tìm. Hãy phân biệt kết quả `where.exe` với lệnh được gọi thực tế. Để kiểm soát hoàn toàn, gọi tên có đuôi và đường dẫn rõ ràng, chẳng hạn:

```bat
call "%LAB_DIR%\lesson-tool.cmd"
```

Lệnh trên chỉ có ý nghĩa **bên trong phạm vi batch thí nghiệm khi thư mục còn tồn tại**. Nhờ ghi rõ `.cmd`, ta không yêu cầu shell tự chọn giữa `.cmd` và `.bat`.

## 8. Đổi `PATHEXT` có hiệu lực tới đâu?

`PATHEXT` là **biến môi trường của tiến trình**. Nếu chỉnh trong một cửa sổ `cmd.exe`, các lệnh chạy tiếp theo trong phiên đó và những tiến trình con kế thừa môi trường có thể bị ảnh hưởng. Một cửa sổ PowerShell hay IDE đã chạy từ trước không tự nhận thay đổi đó.

Cách sửa tạm trong Command Prompt (chỉ nên làm khi hiểu hậu quả trong phiên):

```bat
set "PATHEXT=.COM;.EXE;.BAT;.CMD"
echo %PATHEXT%
```

Dòng này **thay toàn bộ** giá trị `PATHEXT` trong phiên cmd hiện tại, nên một số loại script có thể không còn được tìm bằng tên không có đuôi. Khi thử nghiệm có thể dùng `setlocal`/`endlocal` trong batch; không cần thay đổi Windows Environment Variables ở cấp người dùng hoặc hệ thống.

Trong PowerShell, `$env:PATHEXT = '...'` cũng sửa môi trường của **tiến trình PowerShell hiện tại**. Nếu cần thử một chương trình với môi trường riêng, chọn cơ chế tạo tiến trình với bộ biến môi trường được cấp riêng hoặc lưu/khôi phục giá trị bằng `try/finally` theo phiên bản PowerShell. Không dùng công cụ ghi cấu hình lâu dài như `setx` chỉ để thử thứ tự phần mở rộng.

**Rủi ro thực tế:** thêm một đuôi kịch bản như `.JS`, `.VBS` hay `.PY` để có thể gọi bằng tên ngắn có thể khiến một tệp cùng tên được chọn ngoài mong đợi nếu có runtime/association thích hợp. Việc thêm đuôi cũng không biến script chưa tin cậy thành an toàn. Mọi thay đổi giá trị toàn cục đều cần đánh giá tác động đến chương trình khác trong cùng môi trường.

## 9. `PATHEXT` có liên quan đến Linux, Bash, WSL hoặc Git Bash không?

Không nên áp dụng cơ chế Windows `PATHEXT` nguyên xi cho shell Unix-like.

- **Bash/Linux:** tên executable được tìm qua các thư mục của `PATH` (thường phân tách bằng `:`), dựa trên quyền và cơ chế thực thi phù hợp. Dấu đuôi `.sh` là quy ước đặt tên, **không phải điều kiện** để chạy script khi có shebang và quyền phù hợp. Bash không dùng `PATHEXT` làm quy tắc tìm executable của mình.
- **WSL:** bên trong phân phối Linux, Bash dùng cách tìm lệnh kiểu Linux. WSL có thể hỗ trợ chạy ứng dụng Windows qua cơ chế tương tác hệ điều hành nếu được cấu hình, nhưng không vì thế mà mọi lệnh Linux trở thành lệnh `cmd.exe` dựa trên `PATHEXT`.
- **Git Bash/MSYS2/Cygwin:** chạy trong môi trường gần Unix trên Windows; cách tìm và thực thi ứng dụng Windows có lớp tương thích và quy tắc riêng. Cần kiểm tra shell đang chạy và chương trình được chọn bằng `type -a name`, thay vì giả định các quy tắc của `cmd.exe`.
- **PowerShell trên Linux/macOS:** vẫn có alias, function, cmdlet và external command, nhưng việc tìm chương trình phụ thuộc môi trường Unix-like; không áp dụng một danh sách `PATHEXT` kiểu Windows để tìm tệp đuôi `.exe`/`.cmd`.

Ví dụ kiểm tra trong Bash:

```bash
printf 'PATH=%s\n' "$PATH"
type -a python3
command -v python3
```

Nếu một chương trình không tồn tại, `type`/`command -v` có thể trả lỗi; dùng thông tin đó để kiểm tra môi trường thực tế.

## 10. Chẩn đoán một lỗi phân giải lệnh trong công việc

### Tình huống A: `npm` chạy được trong cmd, nhưng PowerShell báo lỗi `npm.ps1`

Khả năng thường gặp là PowerShell chọn script `npm.ps1` hoặc một tên lệnh khác, trong khi cmd chọn wrapper `npm.cmd`. Hãy kiểm tra:

```powershell
Get-Command npm -All
Get-Command npm.cmd
Get-Command npm.ps1
```

Nếu xác nhận `npm.cmd` là thành phần đúng và được phép dùng, gọi `npm.cmd` một cách tường minh. Đừng sửa execution policy toàn máy trước khi xác minh loại lệnh thực sự được chọn.

### Tình huống B: nhập `python` chạy sai phiên bản

Trên Windows, có thể tồn tại nhiều tệp `python.exe` ở các thư mục khác nhau; còn có thể có app execution alias hoặc wrapper do công cụ quản lý môi trường tạo. Kiểm tra theo shell:

**Command Prompt:**

```bat
where.exe python
echo %PATH%
echo %PATHEXT%
```

**PowerShell:**

```powershell
Get-Command python -All
Get-Command python.exe -All
$env:PATH -split [IO.Path]::PathSeparator
```

Nếu ứng viên đầu không đúng, xác nhận cấu hình virtual environment, thứ tự `PATH`, chương trình launcher và quyền truy cập thư mục trước khi chỉnh sửa môi trường.

### Tình huống C: script `build.bat` không chạy bằng lệnh `build`

Cần xác định:

1. `build.bat` có ở thư mục đang xét hoặc nằm trong thư mục được `PATH` tìm không?
2. `.BAT` có nằm trong `PATHEXT` của **chính tiến trình** đang gọi không?
3. Shell đang dùng là `cmd.exe` hay PowerShell? Trong PowerShell cần kiểm tra alias/function và cách gọi file ở thư mục hiện tại.
4. Có executable `build.exe`/`build.cmd` hoặc script `build.ps1` cùng tên che khuất không?
5. Tệp có thực sự là batch hợp lệ không, và có bị hạn chế quyền hoặc chính sách không?

Hãy gọi rõ `.\build.bat` trong PowerShell hoặc `build.bat`/đường dẫn rõ trong cmd nếu đã xác nhận tệp đáng tin và tồn tại.

### Tình huống D: lệnh chạy được trên laptop, thất bại trong CI

CI có thể chạy dưới user khác, không nạp biến môi trường của terminal cá nhân, hoặc dùng PowerShell thay cho cmd. Giá trị `PATH`/`PATHEXT` của runner có thể khác. Đồng thời một shell phiên khác có thể chọn `tool.ps1` thay vì `tool.cmd`. Ghi lại trong log **tên shell, loại lệnh, đường dẫn thực thi và trạng thái kết thúc**, tránh ghi toàn bộ biến môi trường nếu có thông tin nhạy cảm.

Ví dụ thu thập chẩn đoán chỉ đọc trong PowerShell:

```powershell
$PSVersionTable.PSVersion.ToString()
Get-Command tool -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Definition
$env:PATHEXT
```

Thay `tool` bằng tên đang gặp lỗi. Chỉ khi xác nhận vấn đề do đường tìm kiếm hoặc phần mở rộng mới nên chỉnh `PATH`/`PATHEXT` ở phạm vi phù hợp.

## 11. Quy tắc thực hành an toàn

1. **Dò tên lệnh bằng đúng shell.** Trong cmd xem `where.exe` và lệnh nội tại; trong PowerShell xem `Get-Command -All` để không bỏ sót alias, function, cmdlet hoặc script.
2. **Ưu tiên tên có đuôi/đường dẫn khi cần tính xác định.** Ví dụ `npm.cmd` hoặc `& 'C:\Tools\tool.exe'` sau khi đã xác minh tệp và nguồn.
3. **Giữ `PATH` và `PATHEXT` ở phạm vi nhỏ nhất cần thiết.** Một môi trường tạm cho batch/script dễ kiểm tra hơn việc sửa cấu hình toàn Windows.
4. **Không tin tệp chỉ vì có phần mở rộng quen thuộc.** Kiểm tra nguồn, quyền và vị trí. Thư mục có thể ghi bởi nguồn không đáng tin cậy trên đường tìm kiếm có thể gây chạy nhầm chương trình.
5. **Đừng giải quyết lỗi bằng cách thêm hàng loạt đuôi vào `PATHEXT`.** Nếu cần một runtime, gọi trực tiếp runtime với tệp script có thể rõ ràng hơn.
6. **Quoting khác nhau giữa các shell.** Trong cmd, dùng dấu nháy kép cho đường dẫn có dấu cách; trong PowerShell, dùng `&` khi thực thi chuỗi chứa đường dẫn. Trong Bash dùng `./tool` hoặc đường dẫn phù hợp.
7. **Giữ mã thoát của chương trình được gọi.** `%ERRORLEVEL%` trong batch, `$LASTEXITCODE` cho chương trình native trong PowerShell, và `$?` trong Bash là các cơ chế khác nhau; đọc trạng thái đúng thời điểm để không mất dấu lỗi.

## 12. Bài tập tự kiểm chứng

### Bài 1 — Đọc `PATHEXT` thật trên máy

Mở Command Prompt và chạy:

```bat
echo %PATHEXT%
where.exe ping
where.exe ping.exe
```

Hãy trả lời: `.EXE` có trong `PATHEXT` không? `where.exe ping` và `where.exe ping.exe` tìm được những ứng viên nào? Nếu kết quả không giống ví dụ trong tài liệu, giá trị môi trường và phần mềm trên máy của bạn có gì khác?

### Bài 2 — Chọn lệnh trong PowerShell

```powershell
Get-Command where -All
Get-Command where.exe -All
Get-Command ping -All
Get-Command ping.exe -All
```

Vì sao `where` có thể không phải chương trình `where.exe`? `Get-Command` cung cấp thông tin gì mà `where.exe` không có?

### Bài 3 — Đổi thứ tự trong batch riêng

Chạy file `pathext-lab.cmd` ở phần 7. Xác định lần nào `lesson-tool.bat` được chọn và lần nào `lesson-tool.cmd` được chọn. Dùng `where.exe lesson-tool` kiểm tra danh sách ứng viên, rồi giải thích vì sao `call lesson-tool.cmd` có thể chỉ rõ mục tiêu hơn `call lesson-tool`.

### Bài 4 — Điều tra cùng một lệnh trên hai shell

Giả sử một dự án cài cả `build.cmd` và `build.ps1`:

- Trong `cmd.exe`, cần kiểm tra tên `build` và `PATHEXT` thế nào để biết có thể gọi wrapper nào?
- Trong PowerShell, lệnh nào giúp thấy cả loại script và native command? Nếu script gặp execution policy, nên điều tra những gì trước khi thay đổi cấu hình?
- Khi muốn chạy **chính xác** `build.cmd` từ PowerShell, bạn sẽ viết cú pháp nào?
- Nếu CI chạy trong Bash trên Linux, có nên kỳ vọng `build.cmd` tự chạy nhờ `PATHEXT` không?

**Kết quả cần đạt:** hiểu `PATH` quyết định **vị trí tìm**, `PATHEXT` hỗ trợ xác định **phần mở rộng ứng viên** trên Windows; biết cách tự kiểm tra lệnh được chọn trong cmd và PowerShell, phân biệt tệp executable với script và kiểm soát nguy cơ chạy nhầm chương trình do trùng tên.
