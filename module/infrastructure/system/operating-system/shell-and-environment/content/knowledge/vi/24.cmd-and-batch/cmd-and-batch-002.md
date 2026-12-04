# Phân biệt lệnh nội bộ và chương trình ngoài

> **Chương:** CMD và batch
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Bạn mở **Command Prompt (CMD)** và gõ `dir`; danh sách file xuất hiện ngay. Gõ `where.exe dir`, đôi khi công cụ lại báo không tìm thấy `dir`. Gõ `cd`, thư mục làm việc của chính cửa sổ thay đổi, nhưng không thấy một file `cd.exe` nào. Trong khi đó, `where.exe`, `findstr.exe`, `robocopy.exe` và `ping.exe` là những chương trình có file thực thi riêng; chúng được CMD tìm rồi khởi chạy theo các quy tắc của môi trường Windows.

Khác biệt này không chỉ là tên gọi. Nó quyết định **ai phân tích cú pháp**, **có cần tạo process mới hay không**, **lệnh tìm được từ đâu**, **biến môi trường hoặc thư mục làm việc có giữ lại trong CMD hiện tại không**, và **làm thế nào để gọi từ PowerShell, Python, CI hay Windows Task Scheduler**. Những lỗi quen thuộc như “`dir` không phải chương trình thực thi”, “`where` không thấy `echo`”, “đặt tên `copy.cmd` nhưng vẫn gọi `copy`”, hoặc “đổi thư mục trong một lệnh con rồi CMD cha không đổi” đều có thể giải thích bằng cùng một mô hình.

Bài này học cơ chế **CMD của Windows**, không áp quy tắc của Bash hay PowerShell lên CMD. Ví dụ mặc định là **chỉ đọc, hiển thị hoặc chỉnh biến tạm trong process thử nghiệm**. Những lệnh có thể xóa, ghi đè, sửa quyền hoặc tác động cấu hình được minh họa như kiến thức cần nhận biết, không phải thao tác phải chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa **lệnh nội bộ** (*internal/built-in command*) trong CMD và **chương trình ngoài** (*external command/program*).
2. Phân loại các lệnh quen thuộc như `dir`, `cd`, `set`, `echo`, `copy`, `if`, `for`, `where.exe`, `findstr.exe`, `robocopy.exe`, `ping.exe`.
3. Giải thích vì sao một internal command không cần có file `dir.exe`/`cd.exe` cùng tên.
4. Hiểu vai trò của `cmd.exe` khi phân tích và thực thi lệnh nội bộ.
5. Phân biệt một chương trình native `.exe` với script `.cmd`/`.bat` và chương trình `.com`.
6. Dùng `where.exe` để tìm executable thực tế mà không suy diễn sai khi nó không thấy lệnh nội bộ.
7. Hiểu ảnh hưởng của current directory, `PATH`, `PATHEXT` và command extensions đối với command resolution.
8. Biết tại sao `start` là lệnh nội bộ dù nó thường khởi chạy chương trình khác.
9. Dùng `cmd /d /c` để chạy nội bộ CMD từ chương trình gọi khác.
10. Hiểu vì sao `cd` hoặc `set` chạy trong child CMD không thay đổi shell cha.
11. Phân biệt `echo` của CMD với `echo` của PowerShell, Bash hoặc một file `echo.exe`.
12. Truyền đường dẫn có khoảng trắng cho external executable đúng cách.
13. Hiểu `|`, `>`, `<`, `2>&1`, `&`, `&&`, `||` do CMD diễn giải trước khi thực thi command.
14. Dự đoán trường hợp một lệnh nội bộ trong pipeline có thể chạy trong một CMD con.
15. Đọc mã thoát bằng `ERRORLEVEL` và tránh kết luận mọi lệnh đều thiết lập mã giống nhau.
16. Phân biệt `call`, thực thi một batch file và khởi chạy native executable.
17. Chọn đúng công cụ khi gọi lệnh từ PowerShell, Python, Node.js hoặc job runner.
18. Tránh rủi ro command injection, tìm sai executable và override không mong muốn qua `PATH`.
19. Kiểm thử cơ chế bằng một ma trận lệnh không tạo hoặc xóa dữ liệu.
20. Thiết kế batch script tự động hóa có kiểm tra phụ thuộc và lỗi rõ ràng.

## 2. Khái niệm cốt lõi: ai thực thi lệnh?

Khi người dùng gõ:

```cmd
dir
```

CMD nhận, phân tích rồi thực hiện một **built-in command**. Tên `dir` là một phần của ngôn ngữ CMD; bạn không cần có chương trình `dir.exe` ở thư mục nào đó.

Khi người dùng gõ:

```cmd
where.exe cmd.exe
```

CMD phải tìm file thực thi `where.exe` phù hợp rồi tạo process theo cơ chế Windows để chạy chương trình đó. Chương trình `where.exe` xử lý các đối số của nó, in kết quả và trả mã thoát.

### So sánh nhanh

| Tiêu chí | Lệnh nội bộ CMD | Chương trình ngoài |
| --- | --- | --- |
| Nằm ở đâu? | Được CMD cung cấp như một phần ngôn ngữ/lệnh. | Có file được thực thi hoặc script được mở qua cơ chế tương ứng. |
| Có bắt buộc file cùng tên? | Không; `dir` không cần `dir.exe`. | Có đích để hệ thống tìm và chạy, chẳng hạn `findstr.exe`. |
| Ai hiểu cú pháp lệnh? | CMD (và một số quy tắc riêng của built-in). | CMD phân tích dòng gọi trước; ứng dụng đích phân tích options của nó. |
| Luôn có process riêng? | Không; lệnh đơn giản có thể chạy trong CMD hiện tại. | Native executable thường là một process riêng. |
| Có thể thay đổi trạng thái CMD hiện tại? | Có, ví dụ `cd`, `set`, `setlocal`. | Không trực tiếp sửa biến môi trường/thư mục làm việc của process CMD cha. |
| `where.exe` có tìm thấy? | Không chỉ vì built-in tồn tại. | Có thể tìm thấy file khi đường tìm kiếm phù hợp. |
| Tác dụng của `PATH` | Không cần tìm file cho chính built-in. | Thường ảnh hưởng tìm executable theo tên ngắn. |

Lưu ý: CMD còn có **batch scripts** và các cơ chế gọi đặc biệt. Phân biệt internal/external là điểm khởi đầu, không phải toàn bộ mô hình Windows process creation.

## 3. Mô hình xử lý một câu lệnh trong CMD

```mermaid
flowchart TD
    A["Người dùng hoặc batch gửi dòng lệnh"] --> B["CMD phân tích cú pháp\n%variables%, quote, metacharacters"]
    B --> C{"Tên là lệnh nội bộ CMD?"}
    C -->|Có| D["CMD thực hiện built-in"]
    C -->|Không| E["Phân giải command/path/PATHEXT"]
    E --> F{"Loại đích?"}
    F -->|EXE/COM| G["Khởi chạy chương trình ngoài"]
    F -->|BAT/CMD| H["Thực thi batch qua CMD"]
    F -->|Không tìm thấy| I["Báo lỗi không nhận diện command"]
    D --> J["Output/status/state"]
    G --> J
    H --> J
```

Đây là **sơ đồ khái niệm**, không phải mô tả từng lời gọi API. Ví dụ, pipeline hoặc một số biểu thức phức tạp có thể làm CMD tạo child CMD để chạy một nhánh, và các file batch có quy tắc chuyển quyền điều khiển riêng.

### Hai tầng quan trọng

- **Tầng CMD:** nhận biết `|`, `>`, `&&`, mở rộng `%VAR%`, xử lý quote và chọn command.
- **Tầng chương trình ngoài:** nhận argv/command-line string rồi tự diễn giải `-n`, `/q`, `--help` hoặc các tham số nghiệp vụ.

Một lỗi được báo “invalid option” có thể đến từ **chương trình ngoài**, trong khi “is not recognized as an internal or external command” thường xuất phát từ **CMD khi không phân giải được tên command**.

## 4. Nhóm lệnh nội bộ thường gặp

Các lệnh phổ biến do CMD cung cấp bao gồm:

| Nhóm | Ví dụ nội bộ | Công dụng |
| --- | --- | --- |
| Liệt kê/đọc nội dung | `dir`, `type`, `ver`, `vol` | Xem file, nội dung text đơn giản và thông tin hệ thống. |
| Điều hướng | `cd`/`chdir`, `pushd`, `popd` | Thay thư mục làm việc của CMD. |
| Môi trường và hiển thị | `set`, `path`, `prompt`, `echo`, `cls`, `color`, `title` | Đọc/đổi trạng thái phiên CMD. |
| Cấu trúc batch | `if`, `for`, `goto`, `call`, `shift` | Điều khiển luồng thực thi batch. |
| Phạm vi biến | `setlocal`, `endlocal` | Quản lý environment-localization trong batch. |
| Kết thúc và chờ | `exit`, `pause` | Kết thúc nhánh hoặc chờ tương tác. |
| Tệp/thư mục | `copy`, `del`/`erase`, `ren`/`rename`, `move`, `md`/`mkdir`, `rd`/`rmdir` | Thao tác filesystem qua lệnh CMD. |
| Khởi chạy | `start` | Yêu cầu CMD khởi chạy command/program trong ngữ cảnh thích hợp. |
| Chú thích | `rem` | Ghi chú trong batch. |

**Đây không phải lời khuyên chạy tất cả các lệnh.** `del`, `rd`, `move`, `ren`, `copy` có thể xóa, di chuyển hoặc ghi đè dữ liệu. Trong bài lab, chỉ quan sát những lệnh không phá dữ liệu.

### Command extensions

Một số tính năng và cú pháp CMD phụ thuộc **command extensions**, thường bật trên Windows hiện đại nhưng có thể thay đổi bằng cấu hình hoặc tùy chọn. Ví dụ `setlocal EnableExtensions` trong batch cho phép bạn xác định giả định của mình. Điều đó không biến built-in thành external executable.

## 5. Nhóm chương trình ngoài thường gặp

Trong Windows hiện đại, các ví dụ điển hình gồm:

| Tên thường gọi | File thường gặp | Vai trò |
| --- | --- | --- |
| `where` | `where.exe` | Tìm file phù hợp với tên command/pattern. |
| `findstr` | `findstr.exe` | Tìm chuỗi hoặc pattern trong text. |
| `find` | `find.exe` | Tìm text theo cú pháp của tiện ích Windows. |
| `sort` | `sort.exe` | Sắp xếp dòng text. |
| `ping` | `ping.exe` | Công cụ chẩn đoán mạng. |
| `ipconfig` | `ipconfig.exe` | Hiển thị/cấu hình thông tin IP theo options. |
| `whoami` | `whoami.exe` | Hiển thị danh tính/security context hiện hành. |
| `tasklist` | `tasklist.exe` | Liệt kê process theo quyền và môi trường. |
| `robocopy` | `robocopy.exe` | Sao chép cây thư mục với nhiều lựa chọn. |
| `xcopy` | `xcopy.exe` | Tiện ích sao chép file/cây thư mục cũ. |
| `reg` | `reg.exe` | Công cụ thao tác Registry; cần thận trọng với lệnh ghi. |
| `schtasks` | `schtasks.exe` | Quản lý scheduled tasks. |
| `choice` | `choice.exe` | Chờ người dùng chọn ký tự; khác `pause`. |
| `timeout` | `timeout.exe` | Chờ khoảng thời gian; khác CMD `pause`. |

Không có nghĩa **mọi máy, mọi Windows edition hoặc mọi PATH** đều phải có cùng một file/phiên bản. Khi xây script thật, kiểm tra dependency và dùng đường dẫn đáng tin cậy nếu việc thực thi chính xác quan trọng.

**Chú ý:** `powershell.exe`, `pwsh.exe`, `python.exe`, `git.exe` cũng là chương trình ngoài đối với CMD, nhưng không phải chúng đều được Windows cài sẵn.

## 6. `dir`: vì sao không có `dir.exe` vẫn chạy?

Thử trong một cửa sổ CMD:

```cmd
dir /b
```

`/b` yêu cầu output dạng ngắn (*bare format*) theo cú pháp của built-in `dir`.

Tiếp theo:

```cmd
where.exe dir
```

Trên một Windows bình thường, `where.exe` có thể báo không tìm thấy file phù hợp, vì **`dir` là internal command**. Điều này không có nghĩa CMD không biết `dir`.

### Đừng hiểu phép thử quá rộng

Nếu một thư mục trong current directory/PATH **có thật** một file `dir.exe` hoặc `dir.cmd`, `where.exe dir` có thể tìm ra nó. Sự tồn tại của file đó **không chứng minh lệnh nội bộ đã bị xóa hoặc thay thế**.

Kết luận đúng là: **`where.exe` tìm file, không phải truy vấn danh sách built-in của CMD**.

## 7. `where.exe` không phải “type” của Bash hoặc `Get-Command` của PowerShell

Trong Bash:

```bash
type cd
```

có thể nhận biết shell builtin.

Trong PowerShell:

```powershell
Get-Command Get-ChildItem
```

có thể nhận biết cmdlet, function, alias hoặc application.

Trong CMD:

```cmd
where.exe cd
```

chỉ tìm **file** có tên/phần mở rộng phù hợp. Nó không trả lời đầy đủ “CMD xử lý `cd` là built-in hay executable”.

### Phương pháp đáng tin cậy hơn

1. Đối chiếu lệnh với **tài liệu CMD**.
2. Sử dụng trợ giúp của lệnh, ví dụ `dir /?`, `set /?`, `cmd /?`.
3. Dùng `where.exe` **chỉ để tìm file external**.
4. Khi cần chứng minh executable thật, dùng **đường dẫn đầy đủ** và quan sát hành vi.

Không tồn tại một phép thử `where.exe NAME` đủ để phân loại mọi lệnh CMD chỉ bằng exit code.

## 8. Gọi `where.exe` chính xác

Trong CMD:

```cmd
where.exe cmd.exe
where.exe ping.exe
where.exe findstr.exe
```

Các lệnh trên chỉ tìm file; chúng không tự gọi `ping` hay `findstr`.

Để kiểm tra dependency trong batch:

```bat
@echo off
where.exe findstr.exe >nul 2>nul

if errorlevel 1 (
    echo findstr.exe is not available on the search path. 1>&2
    exit /b 3
)

echo findstr.exe was found.
exit /b 0
```

### Giới hạn

- Tìm được file không bảo đảm quyền chạy hoặc runtime dependency hợp lệ.
- Một file phù hợp có thể nằm ở **directory không tin cậy** trước file hệ thống.
- Có thể có nhiều kết quả; chỉ nhìn kết quả đầu tiên là chưa đủ trong kiểm tra bảo mật.
- Trạng thái tìm kiếm có thể thay đổi giữa lúc kiểm tra và lúc thực thi.
- Đối với built-in, kiểm tra bằng `where.exe` không có ý nghĩa như trên.

Trong script cần tin cậy tuyệt đối, cân nhắc đường dẫn **đã kiểm soát** thay vì chỉ dựa vào command lookup qua PATH.

## 9. Current directory và `PATH` tham gia tìm executable

Khi gõ tên một chương trình ngoài không kèm đường dẫn:

```cmd
findstr.exe
```

CMD/Windows phải tìm file cần chạy theo các quy tắc tìm kiếm liên quan, bao gồm directory hiện hành, các directory trong `PATH` và những yếu tố hệ thống cụ thể.

Xem môi trường CMD hiện tại:

```cmd
echo %CD%
echo %PATH%
```

Trên Windows, biến `PATH` thường là chuỗi đường dẫn phân tách bằng dấu **chấm phẩy `;`**.

Ví dụ:

```text
C:\Windows\System32;C:\Windows;C:\Tools
```

Các đường dẫn là ví dụ. Thứ tự `PATH` ảnh hưởng executable nào được ưu tiên khi nhiều file cùng tên có thể được tìm thấy.

### Tính năng và rủi ro

- Đường dẫn hiện hành có thể khiến một executable **không mong muốn** được chạy trong một số tình huống.
- Entry PATH writable bởi người không đáng tin có thể bị đặt file giả tên một công cụ hợp lệ.
- `PATH` của Task Scheduler/CI có thể khác với cửa sổ bạn đang thử.
- Một command có thể hoạt động trên máy người phát triển nhưng thất bại trong runner vì directory không có trong PATH.

Không thêm các thư mục không tin cậy lên đầu PATH chỉ để “sửa lỗi không tìm thấy lệnh”.

## 10. `PATHEXT`: vì sao có thể gõ `where` thay vì `where.exe`?

`PATHEXT` là biến môi trường Windows liệt kê những phần mở rộng mà command processor có thể xem xét khi người dùng nhập tên command không có đuôi.

Quan sát:

```cmd
echo %PATHEXT%
```

Một ví dụ thường gặp:

```text
.COM;.EXE;.BAT;.CMD;...
```

Vì vậy:

```cmd
where cmd
```

có thể tìm `cmd.exe`, còn:

```cmd
where.exe where
```

có thể tìm `where.exe`.

**Không giả định thứ tự/giá trị PATHEXT luôn giống nhau**: người dùng, chính sách hoặc công cụ cài đặt có thể thay đổi. Khi muốn gọi executable cụ thể, dùng tên có extension và/hoặc đường dẫn đầy đủ.

### Nội bộ không cần PATHEXT

`echo`, `set` và `dir` không cần `.EXE` trong PATHEXT để trở thành built-in. PATHEXT ảnh hưởng cơ chế tìm **file**, không tạo ra các lệnh nội bộ mới.

## 11. `.exe`, `.com`, `.bat`, `.cmd` không cùng một loại

| Đuôi file | Tính chất chính | Điều cần chú ý |
| --- | --- | --- |
| `.exe` | Native executable theo format và runtime phù hợp. | Thường được khởi chạy như process riêng. |
| `.com` | Kiểu executable truyền thống hoặc một số tiện ích Windows. | Không suy `.com` luôn là DOS 16-bit; xem file và OS thực. |
| `.bat` | Batch script cho CMD. | Được diễn giải bởi CMD; có expansion và control flow. |
| `.cmd` | Command script cho CMD. | Được diễn giải bởi CMD; gần `.bat` nhưng có khác biệt lịch sử/ngữ cảnh. |
| `.ps1` | PowerShell script. | Không phải một lệnh CMD nội bộ; cần host PowerShell/cơ chế gọi thích hợp. |

Một file `.cmd` là **file bên ngoài**, nhưng nội dung của nó có thể gồm toàn **lệnh nội bộ**. Ví dụ:

```bat
@echo off
echo Hello from a batch file.
```

Đừng đánh đồng “file `.cmd` chạy bằng CMD” với “mọi dòng trong file là external executable”.

## 12. Command resolution: internal trước hay external trước?

CMD nhận diện lệnh nội bộ theo ngôn ngữ của chính nó. Trong cách dùng thông thường, một tên built-in như `dir` hoặc `copy` được CMD xử lý như built-in chứ không đi tìm một file `dir.exe`/`copy.exe` chỉ vì file đó tồn tại trên PATH.

Nếu bạn **cố ý** muốn chạy một file thực thi cùng tên, dùng **đường dẫn tường minh** hoặc tên có extension:

```cmd
"C:\TrustedTools\copy.exe" /?
```

Đây là cú pháp minh họa: file `C:\TrustedTools\copy.exe` có thể không tồn tại trên máy bạn.

### Điều không nên làm

Đừng đặt một `copy.cmd` vào PATH rồi mặc định nó sẽ thay thế an toàn built-in `copy`. Cũng đừng đổi tên hoặc vô hiệu file hệ thống để thử precedence.

Tóm lại: **phân giải tên built-in và phân giải executable là hai đường khác nhau**; khi cần chắc chắn, tránh tên mơ hồ.

## 13. Thay đổi thư mục với `cd` là ví dụ rõ nhất về internal state

Trong CMD:

```cmd
cd
```

thường in thư mục hiện tại.

Ví dụ gọi:

```cmd
cd /d C:\Windows
```

làm **CMD hiện tại** chuyển thư mục sang `C:\Windows` nếu thư mục tồn tại và có quyền truy cập. `/d` còn cho phép đổi ổ đĩa theo quy tắc CMD.

**Đừng chạy lệnh chuyển thư mục trong một phiên quan trọng nếu đang dựa vào CWD của nó**; bài lab phía dưới dùng child CMD để không thay CWD terminal hiện tại.

### Tại sao `cd` cần tính chất nội bộ?

Nếu `cd` chỉ là một process bên ngoài, process đó có thể đổi **working directory của chính nó**, nhưng không thể tự ý đổi current directory của CMD cha khi nó kết thúc.

Built-in `cd` có thể tác động shell hiện tại vì CMD chính là process đang quản lý trạng thái đó.

## 14. `set` thay environment của process CMD hiện tại

Thử đọc:

```cmd
set TEMP
```

Cú pháp này có thể hiển thị những biến bắt đầu bằng prefix `TEMP` trong CMD, không phải thao tác tìm một file `set.exe`.

Đặt biến:

```cmd
set "LAB_COLOR=blue"
echo %LAB_COLOR%
```

làm biến `LAB_COLOR` tồn tại trong **CMD process hiện tại**. Nó không tự ghi cấu hình User/Machine environment lâu dài trong Windows Registry.

### Tại sao dùng `set "NAME=value"`?

Cặp quote giúp tránh vô tình thêm khoảng trắng cuối giá trị khi viết batch, và thể hiện rõ ranh giới phép gán. Đây là mẫu CMD, **không phải cú pháp gán biến của PowerShell hoặc Bash**.

Nếu `NAME` rỗng hoặc biến không tồn tại, expansion có thể khác dự kiến; khi nhận dữ liệu không tin cậy có ký tự `%`, `!`, `^`, `&`, quote đơn giản không phải biện pháp bảo mật đầy đủ.

## 15. Child process không sửa environment của CMD cha

Xem kịch bản:

```cmd
cmd.exe /d /c "set LAB_SCOPE=inside & echo child=%LAB_SCOPE%"
```

Lưu ý quan trọng: `%LAB_SCOPE%` ở dòng được gõ trong **CMD cha** có thể bị mở rộng **trước** khi child nhận câu lệnh; vì vậy ví dụ này **không phù hợp** để chứng minh trực tiếp child đã gán biến.

Thử dễ hiểu và đúng hơn:

```cmd
cmd.exe /d /c "set LAB_SCOPE=inside"
echo parent=%LAB_SCOPE%
```

Sau khi child CMD kết thúc, biến ở parent **không** tự trở thành `inside`. Nếu parent trước đó đã có một `LAB_SCOPE`, output phản ánh giá trị cũ; không kết luận chỉ dựa vào một chuỗi trống.

### Quy tắc process

- Process con thường kế thừa **bản sao environment** khi được tạo.
- Nó có thể sửa bản sao của mình.
- Những thay đổi của con **không tự lan ngược** về parent.
- Đổi directory trong child cũng không đổi CWD của parent.
- Tác dụng bên ngoài process (ghi file, network, registry) lại có thể còn tồn tại — đó là vấn đề khác.

Vì thế, muốn một batch chỉnh environment của CMD đang chạy, cách gọi batch/`call` và scope phải được thiết kế rõ, không chỉ chạy `cmd /c ...` rồi chờ biến tự xuất hiện ở parent.

## 16. `cmd.exe /c` và `/k` khác nhau

Hai tùy chọn thường gặp:

```cmd
cmd.exe /d /c ver
```

```cmd
cmd.exe /d /k ver
```

- `/c`: CMD con chạy command rồi **kết thúc**.
- `/k`: CMD chạy command rồi **tiếp tục ở phiên CMD đó**.
- `/d`: không thực thi các AutoRun commands của CMD theo cơ chế tương ứng; hữu ích khi muốn thử nghiệm ít chịu ảnh hưởng cấu hình máy.

### Phù hợp cho automation?

Để chạy một internal command từ Python/PowerShell/runner khác, thông thường dùng `cmd.exe /d /c ...`, không dùng `/k` vì `/k` có thể giữ process mở chờ input và làm job tự động treo.

**Cần cẩn thận quote:** `cmd /c` nhận command text để CMD parse; với chuỗi dữ liệu không tin cậy, không thể coi nó như một API argv an toàn tuyệt đối.

## 17. Vì sao Python hoặc API process không “chạy được `dir`” trực tiếp?

Giả sử một ứng dụng dùng Windows process API để tạo process tên `dir`:

```text
CreateProcess("dir", ...)
```

Không có một executable `dir.exe` bắt buộc để API mở, nên ứng dụng có thể báo không tìm thấy command. `dir` tồn tại **bên trong CMD**, không phải chương trình OS có file riêng.

Để dùng internal command, ứng dụng có thể **gọi CMD**:

```text
cmd.exe /d /c dir
```

Nhưng khi đó dữ liệu đi qua **parser CMD**. Nếu tác vụ chỉ cần liệt kê file, API filesystem của ngôn ngữ lập trình thường tốt hơn:

- PowerShell: `Get-ChildItem -LiteralPath ...`.
- Python: `pathlib.Path.iterdir()` hoặc `os.scandir()`.
- Node.js: `fs.readdir()`.
- .NET: `Directory.EnumerateFiles()`.

Dùng API tránh phụ thuộc định dạng output có thể khác locale, quoting CMD và parser shell trung gian.

## 18. `start` là lệnh nội bộ nhưng có thể tạo process mới

Trong CMD:

```cmd
start
```

là **built-in command**. Nó có thể khởi chạy một chương trình, mở tài liệu theo file association hoặc tạo cửa sổ command mới tùy tham số và môi trường.

Điều này minh họa sự khác biệt giữa:

- **Ai cung cấp lệnh:** `start` là internal command của CMD.
- **Tác dụng của lệnh:** Nó có thể yêu cầu Windows tạo process ngoài.

### Cạm bẫy: đối số có quote đầu tiên là tiêu đề cửa sổ

Mẫu thường dùng khi đường dẫn executable có khoảng trắng:

```cmd
start "" "C:\Program Files\Example\tool.exe"
```

Dấu `""` đầu tiên là **window title rỗng**, sau đó mới đến executable path.

Nếu bỏ title:

```cmd
start "C:\Program Files\Example\tool.exe"
```

CMD có thể diễn giải chuỗi quote đầu là **title**, không phải path như bạn định.

**Đừng chạy hai lệnh mẫu nếu chưa có executable tin cậy và lý do khởi chạy.** Trong bài này, chỉ cần hiểu cú pháp.

## 19. `start /wait` không tự biến command ngoài thành internal

Ví dụ minh họa:

```cmd
start "" /wait "C:\TrustedTools\tool.exe" --check
```

Nếu file được chỉ định tồn tại và được cấp quyền, CMD dùng built-in `start` để khởi chạy rồi **đợi** theo option `/wait`.

Nhưng:

- Executable vẫn là chương trình ngoài.
- Nó có parser option riêng.
- Mã thoát của `start` và cách chờ có các sắc thái theo loại đích.
- Không phải mọi shortcut/document/app GUI có cùng vòng đời process.
- Không tự giới hạn timeout nếu ứng dụng treo.

Với một CLI trong batch, **gọi trực tiếp executable** rồi kiểm tra `ERRORLEVEL` thường rõ hơn so với lồng nhiều tầng `start`.

## 20. `call` cũng là built-in, dùng để quản lý batch

Trong một batch file:

```bat
@echo off
call another-task.cmd
echo Returned to caller.
```

`call` cho phép **quay lại** batch đang chạy sau khi batch được gọi kết thúc, theo cơ chế CMD. Với subroutine:

```bat
@echo off
call :ShowMessage
echo Main continues.
exit /b 0

:ShowMessage
echo Hello from subroutine.
exit /b 0
```

Ở đây `call`, `echo`, `exit` đều là lệnh do CMD xử lý; nhãn `:ShowMessage` là một phần của cơ chế batch.

### Vì sao có tình huống không có `call`?

Khi một batch trực tiếp gọi **batch khác** mà không dùng `call`, quyền điều khiển có thể được chuyển sang batch kia mà **không tự quay lại câu lệnh kế tiếp** của batch đầu theo mong muốn.

Không áp quy tắc này một cách máy móc cho việc gọi `.exe`: một executable bình thường kết thúc và CMD tiếp tục câu lệnh kế tiếp theo luồng thực thi thông thường.

## 21. Không nhầm file batch với một lệnh nội bộ

Ví dụ:

```bat
@echo off
set "LAB_TITLE=demo"
echo %LAB_TITLE%
```

Ba command trong file đều là CMD built-ins, nhưng **file `.bat` là file bên ngoài** được CMD đọc và thực thi. Không có mâu thuẫn ở đây.

Một batch có thể:

- Gọi các built-in trực tiếp.
- Gọi `.exe` ngoài.
- Gọi batch khác bằng `call`.
- Dùng `for`, `if`, redirection, pipeline.
- Thay biến môi trường trong scope của CMD hiện hành.
- Trả status về caller bằng `exit /b N`.

**Đừng phân loại cả file là “internal command” chỉ vì nội dung chủ yếu dùng `echo` và `set`.**

## 22. `echo`, `type` và `findstr` là ba tầng khác nhau

Xét:

```cmd
echo Hello
```

`echo` là built-in in text.

```cmd
type "C:\SomeFolder\example.txt"
```

`type` là built-in đọc và in nội dung file theo dạng text đơn giản; đường dẫn chỉ minh họa, không đảm bảo tồn tại.

```cmd
findstr.exe /I /C:"Hello" "C:\SomeFolder\example.txt"
```

`findstr.exe` là external executable để tìm text, có bộ options riêng như `/I`, `/C:`. Cú pháp này cũng chỉ minh họa khi file chưa tồn tại.

### Có nên thay mọi built-in bằng một executable khác?

Không nhất thiết. Dùng built-in cho thao tác đơn giản, phù hợp ngữ cảnh CMD. Dùng external tool khi cần chức năng chuyên sâu, như tìm pattern trong nhiều file hoặc sao chép cây dữ liệu với quy tắc retry/log.

Tuy nhiên, **tool ngoài là dependency**, cần kiểm tra availability, version, exit code và quyền truy cập.

## 23. Pipeline kết hợp lệnh nội bộ và chương trình ngoài

Ví dụ chỉ đọc:

```cmd
dir /b | findstr.exe /I /C:".txt"
```

Ở đây:

1. `dir` là **internal** CMD.
2. `|` là **toán tử pipeline** do CMD phân tích.
3. `findstr.exe` là **external** process.
4. STDOUT của phía trái trở thành STDIN của phía phải theo cơ chế pipe.

Đây là công cụ quan sát tên file, không sửa dữ liệu.

### Cần hiểu hạn chế của ví dụ

- `findstr /C:".txt"` tìm chuỗi `.txt` chứ không nhất thiết chỉ match **đuôi `.txt`**; tên `notes.txt.bak` cũng có thể khớp.
- Text encoding và code page có thể ảnh hưởng những tên file không phải ASCII.
- Khi pipeline thất bại ở một phía, CMD không cung cấp một `pipefail` kiểu Bash mặc định để tóm tất cả status.
- Không coi việc nhận output từ phía phải là bằng chứng mọi command đều thành công.

Nếu cần kiểm tra file theo extension chính xác trong script, hãy chọn công cụ và cú pháp có contract phù hợp.

## 24. Pipeline có thể tạo CMD con cho lệnh nội bộ

Trong CMD, mỗi phía của pipeline có thể được chạy trong **context command processor riêng**, đặc biệt với built-in hoặc nhóm câu lệnh. Vì vậy, thay đổi biến `set` hoặc thư mục `cd` ở phía trái **không nên được kỳ vọng** tồn tại trong CMD cha sau pipeline.

Phản ví dụ về suy luận:

```cmd
set "LAB_PIPE=before"
echo data | set "LAB_PIPE=after"
echo %LAB_PIPE%
```

Không dùng dòng thứ hai như một cách chỉnh biến của parent. `set` ở nhánh pipeline không phải một phép gán ổn định để trao trạng thái cho shell gọi, và input `data` từ pipe cũng không phải API biến environment.

**Nguyên tắc:** Pipeline truyền **dữ liệu qua stream**, không phải thay đổi environment hai chiều giữa các process.

Nếu cần một kết quả từ chương trình ngoài, hãy dùng dữ liệu stdout đã xác thực hoặc file được quản lý rõ; đừng trông chờ external child cập nhật biến của CMD cha.

## 25. Redirection áp dụng cho cả built-in và external

CMD xử lý redirection như:

```cmd
dir /b > "listing.txt"
```

hoặc:

```cmd
where.exe cmd.exe > "where-result.txt"
```

Hai lệnh đều có thể ghi file output. **Phần `>` là cú pháp của CMD**, không chứng minh command bên trái là internal.

Các ký hiệu thường gặp:

| Ký hiệu | Tác dụng cơ bản |
| --- | --- |
| `>` | Ghi stdout vào file, có thể **cắt ngắn/ghi đè** nội dung cũ. |
| `>>` | Nối thêm stdout vào file. |
| `<` | Lấy stdin từ file. |
| `2>` | Redirect stderr. |
| `2>&1` | Cho stderr dùng nơi stdout đang trỏ tới tại thời điểm áp dụng. |
| `|` | Tạo pipeline giữa các command. |

**Cảnh báo:** Ví dụ có `>` sẽ tạo hoặc ghi đè file. Không chạy nó trên tên file quan trọng. Khi thực hành, dùng thư mục lab riêng với đường dẫn được kiểm tra.

## 26. Thứ tự redirection có thể thay đổi kết quả

So sánh trong CMD:

```cmd
external-tool.exe > result.log 2>&1
```

với:

```cmd
external-tool.exe 2>&1 > result.log
```

Trong mẫu đầu, stderr được chuyển về cùng đích của stdout (file). Trong mẫu sau, stderr có thể vẫn đi về đích stdout **trước khi** stdout được chuyển tới file.

Đây là quy tắc **redirection của CMD**, không phải chức năng nội bộ của `external-tool.exe`.

Tương tự, một built-in như `dir` có thể redirect output theo các quy tắc đó. Cần hiểu command processor **bao quanh lời gọi** trước khi phân tích options của executable.

## 27. `&`, `&&`, `||` là toán tử CMD, không phải phần tên chương trình

Ví dụ:

```cmd
echo first & echo second
```

CMD thực hiện hai command theo thứ tự dù command thứ nhất thành công hay thất bại.

```cmd
where.exe cmd.exe && echo found
```

Dòng `echo found` chỉ chạy nếu command trước trả trạng thái thành công theo quy tắc `&&`.

```cmd
where.exe nonexistent-file-name-zzzz.exe || echo not found
```

Dòng sau chỉ chạy khi command trước thất bại.

### Bảo mật

Nếu bạn ghép dữ liệu người dùng vào một chuỗi cho `cmd /c`, ký tự `&`, `|`, `<`, `>` và dấu quote có thể thay đổi **cấu trúc câu lệnh**. Không dùng:

```text
cmd.exe /c "echo <untrusted input>"
```

như một cách chuyển dữ liệu tùy ý sang process. Ưu tiên API nhận argv/file/stdin và cách gọi không phải parse lại dữ liệu bởi CMD.

## 28. `%VARIABLE%` được CMD mở rộng trước khi chạy command

Trong CMD:

```cmd
set "LAB_NAME=demo"
echo %LAB_NAME%
```

`%LAB_NAME%` được CMD thay thành giá trị tương ứng trong quá trình phân tích lệnh.

Điều này áp dụng cả khi command sau là **external executable**:

```cmd
where.exe "%ComSpec%"
```

Nếu `%ComSpec%` chứa đường dẫn tới `cmd.exe`, CMD thay giá trị trước khi `where.exe` nhận argument. `where.exe` không tự diễn giải cú pháp `%ComSpec%` theo kiểu CMD; đó là bước của shell gọi.

### Khác biệt khi chạy trong một khối ngoặc

Trong batch:

```bat
set "LAB_COUNT=before"
(
    set "LAB_COUNT=after"
    echo Inside percent expansion: %LAB_COUNT%
)
```

CMD có thể mở rộng `%LAB_COUNT%` của **cả khối** khi parse trước, làm giá trị được in là `before`, không phải `after`.

Đây là hành vi của **CMD parser**, không phụ thuộc `echo` có là built-in hay không.

## 29. Delayed expansion và cảnh báo với ký tự `!`

Trong batch có thể dùng:

```bat
@echo off
setlocal EnableDelayedExpansion

set "LAB_COUNT=before"

(
    set "LAB_COUNT=after"
    echo Inside delayed expansion: !LAB_COUNT!
)

endlocal
```

`!LAB_COUNT!` được mở rộng theo delayed expansion, hữu ích trong vòng lặp/khối lệnh.

**Giới hạn quan trọng:** Khi bật delayed expansion, dữ liệu chứa dấu `!` có thể bị biến đổi nếu đưa vào đúng ngữ cảnh parsing. Đừng bật `EnableDelayedExpansion` vô điều kiện khi đang xử lý đường dẫn hoặc text không tin cậy có dấu `!`.

Việc `setlocal`/`endlocal` quản lý biến của CMD là một ví dụ khác cho thấy **internal commands** có thể tác động shell state trực tiếp.

## 30. `setlocal`/`endlocal` không giống tạo process mới

Trong batch:

```bat
@echo off
set "LAB_MODE=outer"

setlocal
set "LAB_MODE=inner"
echo During local scope: %LAB_MODE%
endlocal

echo After endlocal: %LAB_MODE%
```

Ý nghĩa:

- `setlocal` tạo phạm vi environment cục bộ theo cơ chế CMD.
- Lệnh `set` trong phạm vi đó thay state cục bộ.
- `endlocal` kết thúc phạm vi để khôi phục environment trước đó.

Đây không phải cùng cơ chế với `cmd.exe /c` tạo **process khác**. Hai cách đều có thể cô lập thay đổi, nhưng đường truyền dữ liệu/status khác nhau.

### Khi viết script sản xuất

Ưu tiên bắt đầu batch với:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
```

nếu phù hợp với nội dung script. Sau khi có lời gọi external, chụp `ERRORLEVEL` ngay, tránh để các lệnh kiểm tra/log không liên quan che mất mã cần trả.

## 31. `ERRORLEVEL`: một mô hình status chung nhưng không đồng nhất

Các external executables thường trả **process exit code**. Built-ins cũng có thể tác động đến error state của CMD, nhưng hành vi cụ thể **khác nhau theo lệnh và option**.

Ví dụ chắc chắn với child CMD:

```cmd
cmd.exe /d /c exit /b 7
echo Status=%ERRORLEVEL%
```

Thao tác `exit /b 7` thiết lập mã kết thúc của batch/command processor theo ngữ cảnh. Trong một CMD bình thường, bạn kỳ vọng nhìn thấy `7`.

### Những điều không nên suy

- Không mặc định mọi lệnh nội bộ thành công sẽ đặt ERRORLEVEL về `0`.
- Không mặc định một built-in thất bại luôn dùng cùng mã với external tool.
- Không mặc định `ERRORLEVEL=1` luôn có nghĩa lỗi như mọi chương trình khác.
- Không dùng status của một lệnh `echo` sau đó để suy ra status trước đó.
- Không xem có output trên stderr là bằng chứng mã thoát nonzero.

Hãy đọc **contract của từng command** và lưu status ngay khi cần.

## 32. `if errorlevel N` là “lớn hơn hoặc bằng”

Trong batch:

```bat
if errorlevel 1 (
    echo Prior command returned code 1 or higher.
)
```

Cú pháp `if errorlevel N` truyền thống kiểm tra **ERRORLEVEL hiện tại lớn hơn hoặc bằng N**, không nhất thiết bằng chính xác N.

Ví dụ:

```bat
@echo off
cmd.exe /d /c exit /b 7

if errorlevel 1 echo Nonzero status observed.
if errorlevel 7 echo At least 7.
if errorlevel 8 echo This line should not run for code 7.
```

### So sánh mã chính xác

Khi cần nhánh theo chính xác một exit code, chụp `%ERRORLEVEL%` **ngoài khối ngoặc có thể gây parse-time expansion** rồi so giá trị:

```bat
cmd.exe /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if "%rc%"=="7" echo Exact code 7.
```

**Chú ý:** `ERRORLEVEL` có thể bị che bởi một environment variable cùng tên, còn `%ERRORLEVEL%` là một pseudo-variable động khi không bị shadow. Không tự `set ERRORLEVEL=...` trong batch để quản lý exit code; dùng `exit /b N` và biến riêng như `rc`.

## 33. `&&`/`||` và status của lệnh nội bộ

Trong CMD:

```cmd
where.exe cmd.exe >nul 2>nul && echo cmd.exe exists
```

phía phải `&&` chỉ chạy khi `where.exe` trả status thành công.

Với một built-in:

```cmd
cd /d "C:\Windows" && echo Changed directory
```

tác dụng phụ của `cd` (đổi CWD hiện tại) và status của nó có thể quan trọng cho lệnh kế tiếp.

**Không áp một hợp đồng exit code chung** cho tất cả lệnh nội bộ, vì một số built-ins không đặt ERRORLEVEL theo cùng cách. Khi cần logic bền vững, hãy chọn command có quy tắc status được tài liệu xác định và test trường hợp lỗi.

## 34. `where.exe` có thể có nhiều kết quả

Quan sát:

```cmd
where.exe python.exe
```

Trên máy có nhiều bản Python, bạn có thể thấy nhiều đường dẫn. Đây là điều hợp lệ; nó chỉ phản ánh những file được tìm thấy trong đường tìm kiếm.

### Vấn đề với command lookup

- File đầu tiên không chắc là phiên bản bạn định dùng.
- Đường dẫn có thể là alias/launcher, không phải runtime cuối.
- PATH thay đổi giữa terminal và service.
- Directory không đáng tin ở đầu PATH có thể ảnh hưởng bảo mật.
- File có thể biến mất sau lúc `where` chạy.

Trong build/release nghiêm ngặt, **pin executable path và version** hoặc quản lý environment của runner rõ ràng. Không dùng `where` làm cơ chế xác thực file đáng tin.

## 35. Thử built-in từ PowerShell

Trong PowerShell, câu lệnh:

```powershell
dir
```

thường là alias của `Get-ChildItem`, **không phải built-in `dir` của CMD**.

Muốn gọi **đúng CMD internal command**:

```powershell
& $env:ComSpec '/d' '/c' 'dir /b'
```

hoặc:

```powershell
cmd.exe /d /c dir /b
```

Các lệnh trên tạo một **CMD process** để phân tích và thực thi `dir`.

### Đừng nhầm output object

- `Get-ChildItem` trả PowerShell objects trong pipeline.
- `cmd.exe /c dir` in text theo định dạng CMD và locale.
- Một script PowerShell cần xử lý file có cấu trúc thường nên dùng `Get-ChildItem -LiteralPath` hoặc API .NET, không parse text của `dir`.

Khi chuyển từ CMD sang PowerShell, **tên lệnh giống nhau không đảm bảo cơ chế giống nhau**.

## 36. `where` trong PowerShell là một tình huống gây nhầm

Trong PowerShell, `where` có thể là alias của `Where-Object`. Vì vậy:

```powershell
where
```

không nhất thiết là công cụ tìm executable của Windows.

Gọi rõ:

```powershell
where.exe cmd.exe
```

để chạy chương trình ngoài của Windows.

### Xem command resolution của PowerShell

```powershell
Get-Command -All where
Get-Command -All dir
Get-Command -All cmd
```

Kết quả có thể cho thấy alias, function, cmdlet hoặc application, tùy environment.

**Không dùng output `Get-Command dir` để kết luận CMD đã mất built-in `dir`.** Đó là bảng command riêng của PowerShell.

## 37. Bash, Git Bash, WSL không có cùng danh sách built-in CMD

Trong Bash:

```bash
cd /tmp
```

`cd` cũng thường là shell builtin, nhưng cú pháp, path, biến môi trường, quoting và exit status khác CMD.

Câu:

```bash
dir
```

trên một hệ Unix-like có thể chạy một executable riêng như `dir` của GNU coreutils, hoặc công cụ khác nếu PATH được cấu hình; nó **không phải built-in CMD của Windows** chỉ vì trùng tên.

### Không suy luận theo tên

- `echo` có thể là builtin ở nhiều shell, nhưng option/escape semantics khác nhau.
- `set` trong CMD quản lý environment; `set` trong Bash có mục đích/syntax khác.
- `type` trong CMD in nội dung text file; `type` trong Bash thường dùng để phân loại command.
- `where` trong CMD/PowerShell có nghĩa khác.
- `copy` trong CMD là built-in; POSIX thường dùng `cp` external executable hoặc tiện ích phù hợp.

Bất kỳ tài liệu automation nào cũng phải ghi **đang dùng shell nào**.

## 38. Command lookup cũng phụ thuộc PowerShell, Python, Node.js caller

Một chương trình ngoài CMD có thể tạo process theo cách:

| Caller | Cách thường dùng | Khi cần built-in CMD |
| --- | --- | --- |
| CMD/batch | `dir`, `where.exe` | Gọi built-in trực tiếp trong CMD. |
| PowerShell | `& $exe @args` | `cmd.exe /d /c 'dir /b'` hoặc dùng cmdlet thay thế. |
| Python | `subprocess.run([...], shell=False)` | Dùng `cmd.exe /d /c ...` có kiểm soát; tốt hơn dùng `pathlib` nếu chỉ xử lý file. |
| Node.js | `spawn(file, args, ...)` | Dùng `cmd.exe` khi thật sự cần CMD grammar; thường ưu tiên `fs` API. |
| Task Scheduler | Chạy file `.exe` hoặc script qua host phù hợp. | Chỉ định `cmd.exe` với arguments hoặc một `.cmd` được review. |
| CI runner | Phụ thuộc shell được chọn cho step. | Khai báo shell Windows CMD nếu workflow cần built-ins của CMD. |

**Bảo mật:** Các ví dụ `cmd /c` làm dữ liệu đi qua một shell parser nữa. Khi input không tin cậy, đừng đơn giản nối một string command. Dùng API file/process hoặc validate input theo hợp đồng.

## 39. Phân biệt PATH với đường dẫn hiện tại của executable

Trong một script có yêu cầu chạy một executable cụ thể:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "tool=C:\TrustedTools\tool.exe"

if not exist "%tool%" (
    echo Required executable was not found. 1>&2
    exit /b 3
)

"%tool%" --version
set "rc=%ERRORLEVEL%"

endlocal & exit /b %rc%
```

Đây là **mẫu minh họa**, `C:\TrustedTools\tool.exe` không mặc định tồn tại. Mẫu có lợi vì:

- Không phụ thuộc PATH để chọn file khác cùng tên.
- Quote executable path chứa khoảng trắng.
- Báo lỗi rõ khi thiếu file.
- Lưu status của executable.
- Dùng `endlocal & exit /b %rc%` để truyền code ra ngoài scope trong ngữ cảnh batch thích hợp.

**Nhưng:** Kiểm tra `if exist` không chứng minh file là một executable hợp lệ hoặc đáng tin cậy. Trong vận hành quan trọng, còn phải kiểm tra nguồn phát hành, chữ ký/hash/version và quyền truy cập theo chính sách.

## 40. Truyền đường dẫn chứa dấu cách cho external executable

Trong CMD:

```cmd
"C:\Program Files\Example\tool.exe" "--input" "C:\Work Files\data.txt"
```

Ví dụ chỉ có ý nghĩa nếu file thực thi tồn tại và được cho phép chạy.

Quy tắc thực hành:

1. Quote toàn bộ executable path nếu có dấu cách.
2. Quote đường dẫn input/output như một argument nếu có dấu cách.
3. Không quote cả lệnh gồm executable + arguments thành **một** chuỗi rồi hy vọng CMD tách đúng.
4. Không ghép dữ liệu không tin cậy vào `cmd /c "..."`.
5. Đối với quote **bên trong dữ liệu**, phải hiểu parser CMD và parser của executable đích; không có một escape chung cho mọi tool.

### Ví dụ nguy cơ

Một biến `inputPath` có chứa `&` hoặc `%` có thể bị CMD phân tích thành cú pháp nếu đặt vào ngữ cảnh sai. Dấu quote giúp giữ đường dẫn có khoảng trắng nhưng **không tự biến dữ liệu tùy ý thành an toàn** qua nhiều lần parse.

## 41. `cmd /d /c` làm shell phụ; đừng lạm dụng

Có thể viết:

```cmd
cmd.exe /d /c "where.exe cmd.exe"
```

nhưng khi bạn đã **ở trong CMD**, đây là một tầng shell con không cần thiết; bạn có thể gọi:

```cmd
where.exe cmd.exe
```

trực tiếp.

Lợi ích khi **cần** `cmd /c`:

- Caller không phải CMD nhưng muốn built-in.
- Cần chính xác CMD parsing/logic command.
- Muốn cô lập thay đổi environment/CWD ở một process riêng.

Bất lợi:

- Thêm tầng quoting/expansion.
- Thêm process.
- Cần truyền status đúng.
- Có nguy cơ dữ liệu không tin cậy trở thành command text.
- Output/encoding có thể khác khi được runner capture.

Đừng tự lồng `cmd.exe /c` nhiều lớp như cách chữa lỗi quote; điều đó thường làm bài toán khó hơn.

## 42. Các tùy chọn `/d`, `/e`, `/v` thuộc về CMD, không phải external tool

Khi gọi:

```cmd
cmd.exe /d /v:on /c "echo demo"
```

các option `/d`, `/v:on`, `/c` là **tham số cho cmd.exe**. Chúng không phải options của `echo`.

Trong khi:

```cmd
findstr.exe /I /C:"demo" data.txt
```

`/I` và `/C:` là options của **findstr.exe**.

### Quy tắc xác định nơi sửa lỗi

- Sai command extensions, delayed expansion hoặc AutoRun → kiểm tra **cmd.exe**.
- Sai `/I`, `/R` hoặc regex search → kiểm tra **findstr.exe**.
- Sai `--version`, `--output` → kiểm tra **native app cụ thể**.
- Sai `%VAR%` trong batch → kiểm tra **CMD parsing**.

Không phải mọi option bắt đầu bằng `/` đều có ý nghĩa chung với Windows; từng chương trình có hợp đồng riêng.

## 43. `exit` và `exit /b` là built-in khác process termination API

Trong CMD:

```cmd
exit
```

yêu cầu CMD kết thúc theo ngữ cảnh; nếu gõ trong một phiên CMD bạn đang dùng, điều đó có thể **đóng cửa sổ/phiên hiện hành**.

Trong batch:

```bat
exit /b 4
```

kết thúc script/subroutine theo ngữ cảnh batch và đặt mã trả `4` mà không nhất thiết đóng toàn bộ command interpreter.

### Lab dùng child CMD

Thay vì gõ `exit` trực tiếp, chạy:

```cmd
cmd.exe /d /c exit /b 4
echo Child exit was %ERRORLEVEL%
```

Mã `4` thuộc **child CMD** vừa kết thúc. Parent CMD còn để thực hiện câu `echo`.

**Không dùng `exit` trực tiếp trong terminal làm việc nếu không muốn đóng phiên đó.**

## 44. `pause` và `choice.exe` khác nhau

`pause` là **CMD built-in** thường in thông báo và chờ người dùng nhấn phím:

```bat
pause
```

`choice.exe` là **external executable** dùng để chọn giá trị, có thể hỗ trợ lựa chọn mặc định và timeout:

```cmd
choice.exe /C YN /N /T 5 /D N /M "Continue?"
```

Đây là mẫu để hiểu API của `choice.exe`. Trong automation headless, không có người dùng phản hồi; tool có timeout không chứng minh mọi tình huống tương tác đã được xử lý an toàn.

### Lưu ý cho CI/Task Scheduler

- Không đặt `pause` trong đường chạy tự động.
- Nếu cần cấu hình, dùng arguments/config.
- Nếu cần quyết định phá dữ liệu, dùng approval gate phù hợp.
- Không coi `choice.exe` là built-in vì nó hay được dùng trong batch.
- Đọc exit code theo contract của `choice.exe` nếu dùng nó trong script.

## 45. `timeout.exe` khác timeout của runner

Trên Windows hiện đại, `timeout.exe` là executable có thể dùng trong CMD để đợi một khoảng thời gian:

```cmd
timeout.exe /T 3 /NOBREAK
```

Tùy phiên/điều kiện input, nó có thể có hành vi khác khi stdin được redirect. Một số môi trường không cung cấp console phù hợp.

**Không nhầm** với tiện ích GNU `timeout`, vốn chạy command với giới hạn thời gian. `timeout.exe /T 3` trên Windows **không có nghĩa** “chạy toàn bộ job tối đa ba giây rồi hủy”.

Đối với CI, yêu cầu time limit phải được áp vào **runner/process supervision** hoặc API timeout phù hợp, không chỉ thêm một lệnh ngủ.

## 46. `copy` là built-in, còn `xcopy.exe`/`robocopy.exe` là external

Một ví dụ dễ nhớ:

| Command | Nhóm | Thích hợp cho |
| --- | --- | --- |
| `copy` | Built-in CMD | Sao chép file cơ bản theo cú pháp CMD. |
| `xcopy.exe` | External utility | Sao chép file/directory theo các option của tiện ích. |
| `robocopy.exe` | External utility | Sao chép cây directory, retry, log và các tình huống nâng cao. |

Chúng **không có cùng syntax và exit-code contract**. Đặc biệt, `robocopy.exe` sử dụng **bitmask exit codes**; các mã từ `0` đến `7` thường thuộc nhóm không báo lỗi copy thất bại, còn từ `8` trở lên là nhóm có lỗi sao chép theo tài liệu.

Ví dụ ý tưởng kiểm tra sau một lần chạy `robocopy.exe` **đã được phê duyệt**:

```bat
robocopy.exe "source" "destination" /E
set "rc=%ERRORLEVEL%"

if %rc% GEQ 8 (
    echo Robocopy reported copy failures. 1>&2
    exit /b %rc%
)
```

**Không chạy ví dụ nếu source/destination chưa được xác định và kiểm tra**: nó có thể tạo, ghi đè file ở đích. Bài lab dùng lệnh chỉ đọc thay vì thử sao chép dữ liệu thật.

## 47. `for` và `forfiles.exe` không giống nhau

`for` là **cấu trúc nội bộ của CMD**:

```cmd
for %F in (*.txt) do @echo %F
```

Khi gõ **trực tiếp trong CMD**, dùng `%F`. Khi ghi trong file batch:

```bat
@echo off
for %%F in (*.txt) do echo %%F
```

dùng `%%F`. Đây là quy tắc parser batch, không phải option của external program.

Trong khi đó, `forfiles.exe` là tiện ích ngoài dùng chọn file theo điều kiện, có cú pháp riêng và có thể **khởi chạy lệnh** qua options. Không xem `forfiles.exe` là cách viết dài của CMD `for`; mỗi công cụ có contract khác nhau.

## 48. `if` là built-in, nhưng command sau đó có thể external

Trong batch:

```bat
@echo off

if exist "sample.txt" (
    echo File exists.
) else (
    echo File missing.
)
```

Đây là tổ hợp **internal commands** `if` và `echo`.

Vẫn với điều kiện đó:

```bat
@echo off
if exist "sample.txt" (
    findstr.exe /I /C:"hello" "sample.txt"
)
```

`if` là built-in điều khiển việc có chạy **external `findstr.exe`** hay không.

### Tại sao sự khác biệt hữu ích?

- Nếu điều kiện sai → thường phải kiểm tra path và CMD syntax.
- Nếu `findstr.exe` không có → kiểm tra external dependency/PATH.
- Nếu regex/search sai → kiểm tra options của `findstr.exe`.
- Nếu batch chạy sai khi có `)`/`&` trong path → kiểm tra CMD parser/quoting.

Một đoạn batch có thể kết hợp nhiều tầng lỗi; đừng quy mọi lỗi về “CMD không tìm thấy command”.

## 49. Khi một lệnh nội bộ bị gọi từ một shell khác

Có thể gặp yêu cầu từ ứng dụng “chạy `set`, rồi chạy công cụ khác và giữ biến”. Một mô hình sai:

```text
Process A
  ├── spawn cmd.exe /c set DEMO=1
  └── spawn tool.exe  (mong tool thấy DEMO=1)
```

Child CMD ở nhánh đầu không thể cập nhật environment của Process A. Nhánh sau không tự nhận biến đó.

Mô hình đúng:

```text
Process A
  └── spawn cmd.exe /c "set DEMO=1 && tool.exe"
```

Nhưng **câu lệnh CMD ghép chuỗi** chỉ phù hợp khi các thành phần lệnh là hằng số/trusted và quoting được thiết kế đúng. Cách tốt hơn khi có dữ liệu động là **đặt biến môi trường vào cấu hình spawn của chính process A** rồi tạo `tool.exe` trực tiếp, tránh parser shell trung gian.

### Đối với PowerShell

```powershell
$env:LAB_DEMO = '1'
& $exe '--check'
```

là cách đặt environment trong PowerShell hiện tại rồi gọi executable trong chính phiên đó, nếu ứng dụng cần thấy biến.

## 50. Chuỗi lệnh và dấu `|` không tạo một chương trình “mới”

Một câu:

```cmd
dir /b | sort.exe
```

không có executable tên `dir | sort`. CMD phân tích **hai command** và kết nối stdout/stdin.

Một câu:

```cmd
where.exe cmd.exe && echo found
```

không có executable tên `where.exe cmd.exe && echo found`.

Đây là lý do các API nhận **tên file thực thi** thường không thể dùng nguyên cả câu lệnh CMD như một “process name”. Muốn xử lý pipeline và `&&`, caller phải:

- Gọi **CMD** có ý thức và chấp nhận parser CMD, hoặc
- Dùng API process/stream để nối dữ liệu và logic điều kiện mà không cần CMD.

Sự phân biệt nội bộ/external giúp quyết định **cần shell làm trung gian hay không**.

## 51. Trường hợp file `.cmd` gọi một chương trình `.exe`

Một batch có thể chứa:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

where.exe cmd.exe >nul 2>nul
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    echo Dependency check failed. 1>&2
    endlocal & exit /b %rc%
)

echo Dependency found.
endlocal & exit /b 0
```

Dòng `where.exe` là external command. Các dòng `@echo`, `setlocal`, `set`, `if`, `echo`, `endlocal`, `exit` là cú pháp/lệnh do CMD diễn giải.

### Lưu ý về `@echo`

Ký tự `@` ở đầu command line trong batch là cú pháp CMD để **không echo chính dòng đó**. Nó không làm `echo` trở thành một chương trình khác.

Nếu stdout có dữ liệu theo cấu trúc (CSV/JSON), thường dùng `@echo off` để tránh in nguyên các câu lệnh batch vào stream dữ liệu.

## 52. Không nên dựa vào output text để biết command thuộc loại nào

Ví dụ:

```cmd
dir /?
```

và:

```cmd
where.exe /?
```

đều có thể in help text.

Việc hiển thị trang trợ giúp, có hỗ trợ `/?` hoặc dùng tên command một từ **không** phân biệt được internal/external. Nhiều built-in và executable cùng hỗ trợ cú pháp Windows-style switches.

Tương tự, một executable có thể chạy rất nhanh và trông như built-in; một built-in lại có thể thực hiện thao tác tốn thời gian (ví dụ quét cây thư mục).

**Không dùng tốc độ, output hoặc việc xuất hiện cửa sổ mới làm tiêu chí phân loại.** Dùng mô hình command processor và file executable.

## 53. Cách đọc thông báo “is not recognized”

Thông báo dạng:

```text
'example-tool' is not recognized as an internal or external command,
operable program or batch file.
```

thường nghĩa là CMD không phân giải được tên ở vị trí command thành:

1. Lệnh nội bộ hợp lệ.
2. External executable/script phù hợp theo đường tìm kiếm và cấu hình.

Điều cần kiểm tra:

- Có gõ nhầm tên không?
- Câu lệnh có bắt đầu bằng ký tự quote sai?
- File executable có thật và ở đúng đường dẫn?
- PATH/PATHEXT của **CMD đang chạy** có đúng?
- Current directory có khác dự kiến?
- Một environment variable trong command đã được mở rộng sai?
- Command chỉ là **PowerShell cmdlet/Bash builtin**, không có trong CMD?
- Batch có cú pháp khiến một token dữ liệu bị CMD coi thành tên command?

Đừng cố “sửa” thông báo bằng cách thêm `.exe` cho mọi lệnh: `dir.exe` thường không tồn tại vì `dir` đã là internal.

## 54. Lab A — So sánh built-in và executable chỉ đọc

Trong một **cửa sổ CMD** (không phải PowerShell), chạy:

```cmd
cmd.exe /d /c ver
cmd.exe /d /c dir /b
where.exe cmd.exe
where.exe where.exe
where.exe findstr.exe
```

Tất cả đều chỉ đọc/hiển thị trong điều kiện bình thường.

### Quan sát

1. `ver` và `dir` chạy nhờ CMD nội bộ.
2. `where.exe` là executable ngoài được gọi trực tiếp.
3. `where.exe cmd.exe` có thể trả về nhiều vị trí theo môi trường, không nhất thiết chỉ một.
4. `where.exe` không cần biết cách thực thi built-in `dir`.
5. Mỗi `cmd.exe /d /c` chạy trong child CMD và kết thúc sau command.

**Kết luận lab:** Việc lệnh chạy được không tự chứng minh có một file cùng tên; `where` xác minh file, không xác minh built-in.

## 55. Lab B — `where.exe dir` không phải bài test builtin

Thử trong CMD:

```cmd
dir /b
where.exe dir
echo where exit code=%ERRORLEVEL%
```

Trên máy không có file `dir.*` phù hợp, `where.exe dir` có thể thất bại dù `dir /b` vừa chạy thành công.

### Nếu `where.exe dir` có kết quả thì sao?

Hãy xem đường dẫn được tìm thấy. Có thể là một file ngoài cùng tên trong current directory/PATH. Điều đó **không** biến CMD `dir` thành external command.

Không chạy file `dir.exe` bất ngờ chỉ để thử; một file cùng tên command hệ thống ở vị trí không tin cậy có thể nguy hiểm.

## 56. Lab C — Quan sát environment của parent và child

Trong CMD, dùng tên biến thử nghiệm và **không chỉnh Registry**:

```cmd
set "LAB_PARENT_TOKEN=outside"
echo Parent before: %LAB_PARENT_TOKEN%

cmd.exe /d /c "set LAB_PARENT_TOKEN=inside"

echo Parent after: %LAB_PARENT_TOKEN%
```

Kỳ vọng ở parent vẫn là `outside`.

Để kiểm tra chi tiết, có thể mở child CMD chạy một script riêng có `set` và `echo`, nhưng **không cần** cho bài lab này. Tính chất quan trọng đã được thấy: một child không cập nhật environment của parent.

### Dọn biến thử nghiệm trong cùng CMD

```cmd
set "LAB_PARENT_TOKEN="
```

Trong CMD, gán rỗng kiểu này thường xóa biến khỏi environment của process hiện tại. Nếu trước lab biến đã có giá trị, **đừng dùng lệnh dọn trên để mất dữ liệu cũ**; tốt hơn mở một CMD mới chỉ dành cho lab hoặc chụp giá trị ban đầu trước khi thao tác.

## 57. Lab D — So sánh `cd` parent và child

Ở CMD:

```cmd
cd
cmd.exe /d /c "cd /d C:\Windows & cd"
cd
```

Kỳ vọng dòng `cd` trong child in đường dẫn `C:\Windows` nếu directory truy cập được, còn `cd` cuối in **directory của CMD cha**.

Điều này kiểm tra bằng cách đọc output, không cần sửa file. Chỉ dùng một đường dẫn hệ thống có thật theo môi trường; nếu máy Windows được cài ở vị trí khác hoặc chính sách cấm truy cập, hãy chọn một directory lab được cấp quyền.

**Đừng dùng `cd` trực tiếp ở parent nếu mục tiêu là kiểm tra sự cô lập của child.**

## 58. Lab E — So sánh trạng thái từ external và built-in

Trong CMD:

```cmd
where.exe cmd.exe >nul 2>nul
echo Found command rc=%ERRORLEVEL%

cmd.exe /d /c exit /b 7
echo Child CMD exit rc=%ERRORLEVEL%
```

Kỳ vọng:

- `where.exe cmd.exe` thường thành công trên Windows hợp lệ.
- `cmd /d /c exit /b 7` trả mã `7` cho parent.

### Tại sao chụp ngay?

Khi bạn chạy command khác giữa lời gọi cần đo và `echo`, ERRORLEVEL có thể thay đổi. Bài lab đặt `echo` ngay sau command. Trong batch production, thường nên:

```bat
set "rc=%ERRORLEVEL%"
```

ngay sau external command rồi dùng `%rc%` cho các nhánh tiếp theo.

## 59. Lab F — Thử phân loại bằng trợ giúp, không sửa hệ thống

Trong CMD:

```cmd
dir /?
set /?
cmd.exe /?
where.exe /?
findstr.exe /?
```

Các lệnh có thể in nhiều dòng trợ giúp. Bạn có thể chạy từng lệnh riêng.

Hỏi:

- `dir`, `set` có phải executable ngoài chỉ vì in help? **Không.**
- `cmd.exe` có phải lệnh nội bộ? **Không**; nó là executable command interpreter.
- `where.exe`, `findstr.exe` có phải built-in? **Không**; chúng là chương trình ngoài.
- Trợ giúp có giải thích rõ option và giới hạn nào không? **Có thể**, tùy phiên bản.

### Không dùng lab với lệnh ghi dữ liệu

Không cần thử `del /?`, `reg add`, `robocopy /MIR`, `format` hoặc command sửa quyền để học sự khác biệt. Nếu muốn xem docs của chúng, chỉ đọc tài liệu chính thức và không thực thi tác vụ thật.

## 60. Ma trận so sánh môi trường gọi

| Lời gọi | Shell/parser tiếp nhận | Cách hiểu |
| --- | --- | --- |
| CMD: `dir` | CMD | Built-in CMD. |
| CMD: `where.exe dir` | CMD → where.exe | Tìm file tên `dir`, không truy vấn built-ins. |
| CMD: `where.exe cmd.exe` | CMD → where.exe | Tìm executable `cmd.exe`. |
| CMD: `set "X=1"` | CMD | Thay biến của process CMD hiện tại. |
| CMD: `cmd /d /c "set X=1"` | CMD cha → CMD con | Thay biến trong CMD con, không trả state về cha. |
| CMD: `dir /b \| findstr.exe /I txt` | CMD và pipeline | Built-in nối stdout sang external executable. |
| PowerShell: `dir` | PowerShell | Thường alias `Get-ChildItem`. |
| PowerShell: `where.exe cmd.exe` | PowerShell → external | Tìm executable qua where.exe. |
| PowerShell: `cmd /d /c dir` | PowerShell → CMD con | Gọi built-in CMD qua shell trung gian. |
| Bash: `type cd` | Bash | Tìm loại command theo Bash, không hỏi CMD. |

**Kết luận:** Cùng tên `dir`, `where`, `set` có thể mang nghĩa khác nếu **shell sở hữu dòng lệnh** khác.

## 61. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| `where.exe dir` không thấy `dir`. | `dir` là built-in, không cần file. | Không dùng `where` để kiểm tra built-in. |
| `cd.exe` không tồn tại. | `cd` do CMD thực hiện. | Dùng `cd` trong CMD hoặc API của ngôn ngữ gọi. |
| PowerShell `dir` in object khác CMD. | `dir` là alias `Get-ChildItem`. | Dùng `cmd /d /c dir` khi thật sự cần CMD. |
| CMD báo `Get-ChildItem` không nhận diện. | Đây là PowerShell cmdlet. | Chạy trong PowerShell hoặc dùng CMD equivalent. |
| `where` trong PowerShell lọc object. | Alias `Where-Object`. | Gọi `where.exe`. |
| Task Scheduler không chạy `dir` như executable. | Không có `dir.exe` để launch trực tiếp. | Chạy `cmd.exe /d /c ...` hoặc dùng API file. |
| Batch gọi batch con rồi không quay lại. | Thiếu `call` theo flow batch. | Dùng `call another.cmd` nếu cần quay lại. |
| `set` ở child không đổi parent. | Environment theo process. | Thay env tại caller hoặc truyền env khi spawn. |
| `cd` trong pipeline không đổi thư mục cha. | Pipe có process context riêng. | Đặt `cd` trực tiếp ở CMD cần thay đổi. |
| `findstr.exe` không được tìm thấy. | PATH/OS/tool availability. | Kiểm tra executable, đường dẫn và version. |
| File `.cmd` chạy khác `.exe` cùng tên. | Khác parser và batch semantics. | Chọn đường dẫn/extension tường minh. |
| `copy.cmd` không override `copy`. | `copy` có built-in trùng tên. | Chọn tên rõ và gọi file bằng đường dẫn nếu cần. |
| Path có dấu cách làm gọi nhầm lệnh. | Quote không bao trùm executable path. | Quote executable và từng path argument. |
| `start "path.exe"` không mở file định dùng. | First quoted argument là title. | Dùng `start "" "path.exe"`. |
| `echo` bị chèn vào output JSON/CSV. | Batch echo commands hoặc debug text. | `@echo off`, stdout cho dữ liệu, stderr cho lỗi. |
| ERRORLEVEL không phản ánh bước trước. | Kiểm tra quá muộn hoặc built-in có semantics khác. | Chụp ngay và đọc contract command. |
| `if errorlevel 1` match cả mã 7. | Kiểm tra **>= N**, không phải bằng. | So mã chính xác bằng biến chụp nếu cần. |
| `for %F` không chạy trong file batch. | Batch cần `%%F`. | Phân biệt console và `.bat` syntax. |
| Biến trong khối `(...)` vẫn là giá trị cũ. | `%VAR%` parse-time expansion. | Xem delayed expansion hoặc tách cấu trúc. |
| Dữ liệu chứa `!` bị biến đổi. | Delayed expansion hoạt động. | Chọn chế độ expansion thích hợp và validate. |
| Runner tìm nhầm executable cùng tên. | PATH/PATHEXT/current dir và precedence. | Pin đường dẫn và xác minh trust/version. |
| `cmd /c` với input người dùng thực thi ngoài ý định. | Injection qua CMD metacharacters. | Không ghép dữ liệu vào command text; dùng API/argv. |
| `timeout.exe` không giới hạn runtime job. | Lệnh sleep, không phải supervisor timeout. | Dùng runner/process timeout chuyên dụng. |

## 62. Bài tập tự kiểm tra

### Bài 1 — Phân loại `dir`

**Hỏi:** Trong CMD, `dir` là internal hay external?

**Đáp án:** Là **lệnh nội bộ CMD**. Nó không cần một file `dir.exe`.

### Bài 2 — Phân loại `where.exe`

**Hỏi:** `where.exe` là gì?

**Đáp án:** Là **chương trình ngoài** dùng tìm file phù hợp với command name/pattern; không phải bảng tra built-in của CMD.

### Bài 3 — `where` không tìm thấy

**Hỏi:** `dir /b` chạy được nhưng `where.exe dir` báo không tìm thấy. Có mâu thuẫn không?

**Đáp án:** Không. `dir` là built-in; `where.exe` chỉ tìm file. Nếu máy có một file ngoài tên `dir.exe`, `where.exe` còn có thể tìm được file đó mà không thay bản chất built-in.

### Bài 4 — `cd`

**Hỏi:** Vì sao `cd` là ví dụ điển hình của lệnh nội bộ?

**Đáp án:** Nó cần thay **current directory của CMD process đang chạy**. Một child executable không thể tự sửa CWD của parent.

### Bài 5 — `set`

**Hỏi:** `set "X=1"` trong child CMD có làm parent thấy `X=1` không?

**Đáp án:** Không. Process con có environment riêng; thay đổi không tự lan ngược lên parent.

### Bài 6 — `.cmd`

**Hỏi:** Một file `build.cmd` chứa toàn `echo`, `if`, `set`. Bản thân file là internal command?

**Đáp án:** Không. File `.cmd` là **batch script ngoài** được CMD diễn giải; những dòng bên trong có thể là built-ins.

### Bài 7 — `copy` và `robocopy.exe`

**Hỏi:** Lệnh nào là built-in trong CMD?

**Đáp án:** `copy` là built-in; `robocopy.exe` là external executable với options/exit codes khác.

### Bài 8 — `start`

**Hỏi:** `start` là internal hay external nếu nó mở được chương trình khác?

**Đáp án:** `start` là **lệnh nội bộ CMD**; tác dụng của nó có thể là khởi chạy một executable ngoài.

### Bài 9 — Path có dấu cách cho `start`

**Hỏi:** Vì sao hay viết `start "" "C:\Program Files\...\tool.exe"`?

**Đáp án:** Argument có quote đầu tiên của `start` được hiểu là **window title**; `""` đặt title rỗng để path được hiểu đúng ở vị trí command.

### Bài 10 — `PATHEXT`

**Hỏi:** `PATHEXT` ảnh hưởng gì?

**Đáp án:** Nó liệt kê các extension CMD có thể xét khi phân giải file thực thi/script theo tên không có đuôi; không phải danh sách built-in.

### Bài 11 — `PATH`

**Hỏi:** Thêm thư mục vào PATH có cần thiết để CMD hiểu `echo` không?

**Đáp án:** Không. `echo` đã là built-in; PATH chủ yếu tham gia tìm **external executable**.

### Bài 12 — `cmd /c`

**Hỏi:** Tại sao gọi `dir` từ một ứng dụng dùng CreateProcess thường cần `cmd.exe /c dir`?

**Đáp án:** Vì `dir` là lệnh của CMD, không phải một executable bắt buộc có thể launch trực tiếp.

### Bài 13 — `/c` và `/k`

**Hỏi:** Tùy chọn nào chạy xong rồi thoát?

**Đáp án:** `/c`; `/k` giữ command interpreter tiếp tục chạy. Trong automation thường tránh `/k` khi không có lý do.

### Bài 14 — `call`

**Hỏi:** Khi batch A muốn chạy batch B rồi tiếp tục các dòng sau đó, thường dùng built-in nào?

**Đáp án:** `call B.cmd` theo cơ chế batch.

### Bài 15 — Pipeline

**Hỏi:** `dir /b | findstr.exe txt` gồm các thành phần nào?

**Đáp án:** `dir` là built-in, `|` là toán tử CMD, còn `findstr.exe` là external executable.

### Bài 16 — Redirection

**Hỏi:** `>` chỉ có tác dụng với external executable?

**Đáp án:** Không. CMD thực hiện redirection cho cả built-in và external; `>` có thể ghi đè/cắt ngắn file.

### Bài 17 — `%VAR%`

**Hỏi:** Vì sao `%X%` trong một khối `(...)` có thể vẫn hiện giá trị cũ sau `set X=...`?

**Đáp án:** CMD thường mở rộng percent variables của cả khối ở parse time. Nếu cần giá trị mới trong cùng khối, có thể sử dụng delayed expansion theo quy tắc phù hợp.

### Bài 18 — `ERRORLEVEL`

**Hỏi:** `if errorlevel 3` có đúng khi mã là `7`?

**Đáp án:** Có. Cú pháp này kiểm tra **lớn hơn hoặc bằng `3`**, không phải bằng chính xác `3`.

### Bài 19 — Console và batch `for`

**Hỏi:** Vì sao dùng `%F` khi gõ trực tiếp nhưng `%%F` trong batch?

**Đáp án:** Đó là quy tắc parser CMD cho `for` ở hai ngữ cảnh.

### Bài 20 — PowerShell `dir`

**Hỏi:** PowerShell `dir` có luôn gọi CMD built-in `dir` không?

**Đáp án:** Không. Nó thường là alias `Get-ChildItem`; muốn CMD thực hiện `dir`, dùng `cmd.exe /d /c dir` hoặc `$env:ComSpec` thích hợp.

### Bài 21 — Bảo mật

**Hỏi:** Vì sao `cmd.exe /c "echo $untrusted"` trong một wrapper khác nguy hiểm hơn gọi API trực tiếp?

**Đáp án:** Dữ liệu không tin cậy đi qua **CMD parser** và có thể chứa metacharacters làm đổi cấu trúc câu lệnh. Không dùng ghép chuỗi như một cách truyền dữ liệu tùy ý.

### Bài 22 — Kiểm tra dependency

**Hỏi:** Có thể dùng `where.exe ping.exe` để xác minh mọi thứ về `ping.exe` không?

**Đáp án:** Không. Nó chỉ giúp tìm file trên đường tìm kiếm; cần xem nguồn file, khả năng chạy, version, quyền và exit code theo yêu cầu.

### Bài 23 — `timeout`

**Hỏi:** Vì sao `timeout.exe /T 5` không tương đương giới hạn toàn bộ chương trình tối đa năm giây?

**Đáp án:** Đây là tiện ích **đợi**, không phải cơ chế supervisor/cancellation của job.

### Bài 24 — Phân loại nhiều tên

**Hỏi:** Hãy phân loại `echo`, `setlocal`, `for`, `where.exe`, `findstr.exe`, `choice.exe`, `start`.

**Đáp án:** Built-ins: `echo`, `setlocal`, `for`, `start`. External executables: `where.exe`, `findstr.exe`, `choice.exe`.

## 63. Checklist trước khi đưa batch vào tự động hóa

- [ ] Đã xác định **shell thực thi** là CMD, PowerShell, Bash hay runner khác?
- [ ] Đã phân biệt lệnh nội bộ với executable/script ngoài?
- [ ] Không dùng `where.exe` để kết luận một built-in “không tồn tại”?
- [ ] Đã kiểm tra các executable ngoài cần thiết được tìm thấy ở đường đáng tin?
- [ ] Đã hiểu `PATH` và `PATHEXT` trong **process chạy thật**?
- [ ] Không phụ thuộc current directory có thể thay đổi trong CI/Task Scheduler?
- [ ] Khi cần executable cụ thể, đã dùng đúng đường dẫn và extension?
- [ ] Đã quote executable path và từng input path có khoảng trắng?
- [ ] Nếu dùng `start`, đã dành vị trí window title đúng cách?
- [ ] Nếu dùng `call`, đã xác định cần quay về batch gọi?
- [ ] Đã phân biệt `cmd /c` với `/k` và lý do dùng `/d`?
- [ ] Không lồng `cmd /c` vô ích chỉ để khởi chạy `.exe` trực tiếp?
- [ ] Đã tránh đưa dữ liệu không tin cậy vào command text cho `cmd /c`?
- [ ] Các toán tử `&`, `&&`, `||`, `|`, `>`, `<` được hiểu ở tầng CMD?
- [ ] Không dùng pipeline để truyền thay đổi environment từ child về parent?
- [ ] Nếu dùng `setlocal`, đã xác định phạm vi và cách trả ERRORLEVEL?
- [ ] Đã xử lý `%VAR%` parse-time trong khối ngoặc?
- [ ] Nếu bật delayed expansion, đã xét dữ liệu chứa `!`?
- [ ] Đã chụp status của external command **ngay sau khi chạy**?
- [ ] Không nhầm `if errorlevel N` với phép so sánh bằng?
- [ ] Không tự coi mọi exit code nonzero của mọi tool có cùng nghĩa?
- [ ] Đã tách stdout dữ liệu khỏi stderr chẩn đoán?
- [ ] Không đặt `pause` trong đường chạy headless?
- [ ] Không dùng `timeout.exe` như một process deadline tổng thể?
- [ ] Đã tránh các lệnh ghi/xóa (`del`, `rd`, `robocopy /MIR`) trong lab quan sát?
- [ ] Đã test built-in, executable và batch riêng trong một CMD cô lập?
- [ ] Đã kiểm tra cùng script khi được gọi từ PowerShell hoặc CI nếu cần?
- [ ] Đã giới hạn quyền file/directory và xác minh tên executable không bị shadow?
- [ ] Có mã thoát rõ cho người gọi và log không chứa secret?

## 64. Tài liệu tham khảo chính thức

Đối chiếu theo phiên bản Windows/CMD được triển khai:

1. [Microsoft Learn — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/windows-commands).
2. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
3. [Microsoft Learn — `where`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/where).
4. [Microsoft Learn — `dir`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/dir).
5. [Microsoft Learn — `set`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1).
6. [Microsoft Learn — `for`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for).
7. [Microsoft Learn — `call`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call).
8. [Microsoft Learn — `start`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/start).
9. [Microsoft Learn — `if`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
10. [Microsoft Learn — `robocopy`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy).
11. [Microsoft Learn — PowerShell `about_Command_Precedence`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_command_precedence).

**Giới hạn:** Built-in list, option, extension defaults và executable availability có thể khác giữa Windows versions, shell configuration và chính sách tổ chức. Trước khi triển khai batch quan trọng, hãy kiểm tra help/command resolution và mã thoát trên **máy đích thực tế**.

## 65. Tổng kết

**Lệnh nội bộ** là những command mà **`cmd.exe` trực tiếp cung cấp**, như `dir`, `cd`, `set`, `echo`, `if`, `for`, `call`, `start`; chúng không cần có executable cùng tên. **Chương trình ngoài** như `where.exe`, `findstr.exe`, `ping.exe`, `robocopy.exe` được tìm theo file/đường dẫn rồi thực thi theo cơ chế Windows. Một file `.cmd`/`.bat` là file script ngoài được CMD diễn giải, dù nội dung có thể chỉ gồm built-ins.

Công cụ `where.exe` giúp tìm **file**, không phải liệt kê CMD built-ins. `PATH` và `PATHEXT` chủ yếu tham gia command resolution của chương trình ngoài, trong khi `cmd.exe /c` cho phép shell khác yêu cầu CMD xử lý internal commands. Những built-ins thay environment/CWD có thể tác động **CMD hiện tại**, nhưng nếu chạy trong **child process**, thay đổi đó không tự truyền ngược về shell cha.

Sau cùng, CMD phân tích `&`, `&&`, `||`, pipeline, redirection và `%VAR%` **trước** khi chương trình ngoài nhận đối số. Vì thế, khi gọi từ PowerShell, Python hoặc CI, hãy chọn đúng shell hoặc API, quote đúng đường dẫn, kiểm tra executable thật, chụp `ERRORLEVEL` ngay sau bước quan trọng và tránh biến dữ liệu không tin cậy thành code cho `cmd /c`.

Khi hiểu rõ ranh giới giữa **command processor**, **executable**, **batch script** và **process state**, bạn sẽ biết chính xác lệnh nào có thể gọi trực tiếp, lệnh nào phải qua CMD và cách xử lý sự cố một cách an toàn, có thể kiểm chứng.
