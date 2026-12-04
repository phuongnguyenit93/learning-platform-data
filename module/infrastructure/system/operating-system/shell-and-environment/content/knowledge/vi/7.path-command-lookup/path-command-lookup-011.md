# Kiểm tra phiên bản công cụ khi có nhiều bản cài đặt

> **Chương:** PATH và tìm lệnh  
> **Phạm vi:** Làm rõ shell đang chạy **bản cài đặt nào** khi máy có nhiều Python, Node.js, Java, Git hoặc công cụ cùng tên. Trọng tâm là cách phân giải tên lệnh, thứ tự PATH, alias/function, symbolic link, shim của trình quản lý phiên bản, và cách kiểm tra **đúng executable + đúng phiên bản + đúng môi trường** trong Bash/POSIX shell và PowerShell. Mục tiêu là chẩn đoán chính xác, không tự ý sửa cấu hình hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **công cụ đã cài đặt**, **tên lệnh được gõ**, **lệnh shell phân giải được**, **tệp thực thi cuối cùng** và **phiên bản được báo**.
2. Giải thích vì sao cùng lệnh `python`, `node` hoặc `java` có thể chạy bản khác nhau khi thay PATH, đổi terminal, dùng IDE, môi trường ảo hoặc CI.
3. Dùng đúng `command -v`, `command -V`, `type -a` và `hash` trong môi trường Bash/POSIX phù hợp; biết giới hạn của `which`.
4. Dùng `Get-Command`, `Get-Command -All`, `$env:PATH`, `where.exe` trên Windows và call operator `&` của PowerShell.
5. Đối chiếu **đường dẫn executable** với thông tin phiên bản do chính công cụ cung cấp, thay vì chỉ dựa vào một đầu ra `--version`.
6. Kiểm tra các trường hợp đặc biệt: symbolic link, wrapper, shim, executable nhiều kiến trúc, Python/pip không khớp, PATH khác nhau giữa terminal và job.
7. Viết checklist và bài kiểm tra có thể lặp lại trước khi chạy script, build hoặc công việc tự động hóa.

**Điều kiện đầu vào:** Biết khái niệm CWD, đường dẫn tuyệt đối/tương đối, biến môi trường và cú pháp quoting. Bài lab sử dụng **công cụ giả** được tạo trong thư mục riêng; không cài hay gỡ phần mềm thật.

## 2. Vấn đề cốt lõi: “Có phiên bản X” chưa có nghĩa “đang chạy phiên bản X”

Giả sử máy có:

~~~text
/opt/tools/python-3.12/bin/python3
/usr/local/bin/python3
/usr/bin/python3
~~~

Mỗi đường dẫn có thể dẫn tới một bản Python khác. Khi bạn gõ:

~~~sh
python3 --version
~~~

Shell phải quyết định **`python3` nghĩa là lệnh nào** rồi mới chạy. Vì thế câu hỏi điều tra không dừng ở “lệnh báo phiên bản gì” mà gồm:

1. Đây là shell nào, đang chạy trong phiên/tiến trình nào?
2. Tên `python3` được phân giải thành alias, function, builtin, script, shim hay chương trình ngoài?
3. Nếu là chương trình ngoài, đường dẫn nào được lựa chọn?
4. Đường dẫn đó có phải symbolic link hoặc wrapper chuyển tiếp tới bản khác không?
5. Khi chạy đúng mục tiêu đó, công cụ **thực sự** báo phiên bản nào?
6. Job/IDE/script có sử dụng cùng PATH và cùng executable với terminal hay không?

~~~text
Người dùng gõ:  tool --version
                     |
                     v
         Shell tra cứu tên "tool"
                     |
     +---------------+-------------------+
     |               |                   |
  Alias / hàm     Builtin / cmdlet    Tìm trong PATH
     |               |                   |
     +---------------+-------------------+
                     |
                     v
          Lệnh được chọn / wrapper
                     |
                  (có thể)
                     v
        Symlink / shim / launcher
                     |
                     v
           Chương trình thực tế
                     |
                     v
             Thông tin phiên bản
~~~

**Không có một lệnh tra cứu duy nhất** cho phép khẳng định mọi tầng trên trong tất cả hệ điều hành và shell. Quy trình đáng tin cậy là **kiểm tra cách phân giải tên lệnh**, **xác nhận đường dẫn**, rồi **hỏi đúng chương trình đang chạy**.

### 2.1. Năm nhãn phải phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Tên lệnh** | Người dùng gõ từ gì? | `python`. |
| **Kết quả phân giải** | Shell hiểu tên đó là gì? | Alias, function, script, executable. |
| **Đường dẫn được chọn** | Nếu dùng filesystem, shell trỏ tới tệp nào? | `/usr/local/bin/python3`. |
| **Đích thực thi cuối cùng** | Có chuyển tiếp qua symlink, shim hoặc launcher không? | Wrapper chọn Python của virtualenv. |
| **Phiên bản và môi trường runtime** | Chương trình thực sự chạy và tải thư viện nào? | Python 3.x trong môi trường dự án. |

Một phần mềm có thể được cài rất đúng nhưng **không phải bản được chọn**. Vì vậy “đã cài xong” không phải bằng chứng môi trường dự án đã dùng bản mong muốn.

## 3. PATH quyết định gì, và không quyết định gì?

`PATH` là biến môi trường chứa danh sách thư mục dùng để tìm **chương trình theo tên**. Trong hệ thống Unix/POSIX, các phần tử thường phân tách bằng dấu `:`; trên Windows, thường dùng `;`. Thứ tự các thư mục ảnh hưởng đường dẫn được chọn khi có nhiều executable cùng tên.

Ví dụ minh họa trên Unix:

~~~text
PATH=/opt/team/bin:/usr/local/bin:/usr/bin
~~~

Nếu `/opt/team/bin/tool` và `/usr/bin/tool` đều tồn tại, có thể chạy, và không có alias/function/builtin ghi đè, shell thường tìm thấy bản nằm **trước** trong PATH.

~~~text
PATH:
  1. /opt/team/bin     --> tool (được chọn)
  2. /usr/local/bin    --> không có tool
  3. /usr/bin          --> tool (cũng cài, nhưng không được chọn)
~~~

### 3.1. Thứ tự PATH không phải quy tắc duy nhất

Một số cấu trúc shell có thể được ưu tiên hơn executable trong PATH:

- **Alias** có thể thay thế từ lệnh theo quy tắc của shell.
- **Function** có thể có cùng tên một chương trình ngoài.
- **Builtin** hoặc **cmdlet** có thể được tra cứu trước hoặc theo quy tắc riêng.
- Shell có thể duy trì **bảng hash/command cache**; trình quản lý phiên bản có thể dùng **shim**.
- Khi bạn gọi bằng **đường dẫn tường minh**, phần tra cứu tên theo PATH có thể bị bỏ qua.

Ví dụ:

~~~sh
./tool --version
/usr/local/bin/tool --version
~~~

Ở các lệnh trên, tên `tool` là một phần của đường dẫn có dấu `/`; Bash/POSIX shell không cần tìm `tool` qua các thư mục PATH như trường hợp chỉ gõ `tool`.

### 3.2. Đổi thư mục hiện tại không đồng nghĩa đổi PATH

Nếu PATH không chứa CWD, việc `cd` vào thư mục có executable không bảo đảm chỉ gõ tên công cụ sẽ chạy được. Trên Unix, thường viết `./tool` để chỉ rõ tệp trong thư mục hiện tại.

**Không thêm `.` vào đầu PATH như cách sửa lỗi mặc định.** Điều này có thể khiến một executable cùng tên nằm trong thư mục không đáng tin được chạy thay cho công cụ hệ thống.

### 3.3. PATH là trạng thái tại thời điểm khởi chạy

Terminal A, terminal B, IDE, task scheduler, CI job và service có thể bắt đầu với environment khác nhau. Một thay đổi `PATH` trong phiên shell hiện tại thường chỉ ảnh hưởng phiên đó và các tiến trình con được tạo về sau. Nó không tự đồng bộ sang mọi terminal hoặc job đã tồn tại.

## 4. Bash và POSIX shell: kiểm tra shell đang chọn lệnh nào

### 4.1. Bắt đầu bằng `command -v` và `command -V`

~~~sh
command -v python3
command -V python3
~~~

`command -v` và `command -V` là các dạng được POSIX quy định, hữu ích khi cần viết script portable:

| Lệnh | Cung cấp điều gì? |
|---|---|
| `command -v NAME` | Mô tả ngắn cách shell tìm được NAME. |
| `command -V NAME` | Mô tả dài hơn cách shell diễn giải NAME. |

Đầu ra **không luôn là đường dẫn executable**. Nếu NAME là function, alias hoặc builtin, kết quả có thể là tên/mô tả/định nghĩa tương ứng. Vì thế không lấy đầu ra `command -v` rồi mặc định coi đó là đường dẫn tuyệt đối của file nhị phân.

Ví dụ kiểm tra công cụ tùy chọn mà không làm script dừng:

~~~sh
if command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'python3 command is available'
else
    printf '%s\n' 'python3 command is not available in this environment'
fi
~~~

Cách này chỉ kiểm tra **lệnh có thể được phân giải**, chưa chứng minh phiên bản phù hợp hay executable là bản mong muốn. Khi cần kiểm tra thực tế, hãy gọi phiên bản bằng cú pháp công cụ hỗ trợ.

### 4.2. Bash: `type -a` để thấy nhiều cách phân giải

Trong Bash:

~~~bash
type -a python3
type -a node
type -a git
~~~

`type -a` có thể liệt kê các kết quả mà Bash biết theo tên: alias, function, builtin và nhiều đường dẫn executable tìm thấy qua PATH. Nếu một tên không tồn tại, lệnh báo lỗi.

Ví dụ minh họa (không phải kết quả cố định trên máy thật):

~~~text
python3 is /home/lan/.local/shims/python3
python3 is /usr/local/bin/python3
python3 is /usr/bin/python3
~~~

Bản ở `shims` đứng đầu có thể chỉ là một wrapper. Sau khi thấy danh sách, cần kiểm tra mục được chọn và hành vi của nó.

**Lưu ý khả năng tương thích:** `type -a` là tính năng của Bash; POSIX yêu cầu `command -v`/`command -V`, không yêu cầu tùy chọn `-a` của `type` trên mọi `/bin/sh`.

### 4.3. Chỉ dùng `which` như tín hiệu phụ

Bạn có thể gặp:

~~~bash
which python3
~~~

Nhưng `which` thường là chương trình ngoài hoặc tiện ích có hành vi khác theo hệ thống. Nó có thể không biết alias, function, bảng hash và quy tắc phân giải nội bộ của shell đang dùng. Vì thế:

**Ưu tiên `type` / `command` để xem shell hiểu tên lệnh; dùng `which` chỉ khi hiểu giới hạn của bản `which` được cài.**

### 4.4. Shell nhớ đường dẫn bằng bảng hash

Bash có thể ghi nhớ vị trí chương trình đã tìm để tăng tốc những lần gọi sau.

~~~bash
hash
hash -t python3
hash -r
~~~

| Lệnh Bash | Ý nghĩa |
|---|---|
| `hash` | Xem các lệnh đã được nhớ trong bảng hash của shell. |
| `hash -t NAME` | Hiển thị đường dẫn đã ghi nhớ của NAME, nếu có. |
| `hash -r` | Xóa các vị trí đã ghi nhớ để shell tra cứu lại. |

Nếu PATH, symlink hoặc file thực thi vừa thay đổi mà kết quả có vẻ không khớp, hãy kiểm tra bảng hash và thử tra cứu lại. **Không mặc định cache là nguyên nhân mọi lỗi:** Bash thường xóa các vị trí đã hash khi gán PATH; quy tắc chi tiết còn phụ thuộc shell và thao tác đã thực hiện.

Trong script portable POSIX, `hash -r` là một cách làm mới các vị trí lệnh đã ghi nhớ khi shell hỗ trợ theo chuẩn, nhưng không giải quyết được alias, function, wrapper hoặc việc IDE chạy trong process khác.

### 4.5. Kiểm tra phiên bản sau khi biết tên nào được chọn

~~~sh
python3 --version
git --version
node --version
java -version
~~~

Không phải mọi công cụ chấp nhận `--version`. Chẳng hạn Java thường dùng `-version` và có thể in trên stderr; không kết luận “không có công cụ” chỉ vì một cờ kiểm tra không được hỗ trợ.

Một quy trình hợp lý:

~~~bash
type -a git
git --version
~~~

Nếu bạn có một đường dẫn executable cụ thể, gọi trực tiếp để xác minh riêng:

~~~bash
/usr/bin/git --version
~~~

Ví dụ `/usr/bin/git` chỉ hợp lệ nếu file thực sự tồn tại ở đó. Không tự giả định mọi hệ điều hành lưu công cụ trong cùng thư mục.

## 5. PowerShell: từ tên lệnh đến executable

### 5.1. `Get-Command` cho thấy kiểu lệnh

Trong PowerShell:

~~~powershell
Get-Command python -ErrorAction SilentlyContinue
Get-Command git -ErrorAction SilentlyContinue
Get-Command node -ErrorAction SilentlyContinue
~~~

Kết quả `Get-Command` có thể thuộc các loại như `Alias`, `Function`, `Cmdlet`, `ExternalScript` hoặc `Application`. Phân giải tên lệnh không chỉ là tìm file trong PATH.

Khi có nhiều lệnh cùng tên, dùng:

~~~powershell
Get-Command -Name python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Path
~~~

`-All` hiển thị các ứng viên mà PowerShell nhận biết thay vì chỉ một kết quả đầu tiên. Một số thuộc tính, đặc biệt `Path`, có thể rỗng hoặc không áp dụng cho alias, function và cmdlet; đừng diễn giải ô trống là executable bị mất.

### 5.2. `where.exe` không phải `where` của PowerShell

Trên Windows, có thể dùng tiện ích hệ điều hành:

~~~powershell
where.exe python
where.exe git
~~~

`where.exe` thường liệt kê file theo cách tìm kiếm của công cụ Windows, không phản ánh toàn bộ alias/function/cmdlet của PowerShell. Lệnh `where` **không kèm `.exe`** trong PowerShell thường là alias của `Where-Object` và có mục đích hoàn toàn khác.

Vì vậy, khi cần biết **PowerShell sẽ chạy gì**, hãy hỏi `Get-Command` trước. Khi muốn kiểm tra các file executable có thể được Windows tìm thấy, `where.exe` là một tín hiệu bổ sung hữu ích.

Trên PowerShell chạy Linux/macOS, `where.exe` thường không tồn tại; dùng `Get-Command -All` và công cụ hệ điều hành phù hợp.

### 5.3. Kiểm tra PATH trong PowerShell

~~~powershell
$env:PATH

$env:PATH -split [regex]::Escape(
    [string][IO.Path]::PathSeparator
)
~~~

`[IO.Path]::PathSeparator` cho biết ký tự phân cách đường dẫn của nền tảng (Windows thường `;`; Unix thường `:`). Việc tách PATH thành từng dòng giúp bạn quan sát các thư mục nằm trước/sau nhau, nhưng **không tự kiểm tra executable có tồn tại** trong từng thư mục.

### 5.4. Dùng call operator với đường dẫn cụ thể

PowerShell cho phép chạy executable theo đường dẫn được quote:

~~~powershell
& 'C:\Program Files\Example Tool\bin\tool.exe' --version
~~~

Đường dẫn trên chỉ để minh họa; thay bằng executable thật đã xác minh. Dấu `&` là **call operator**, cần thiết khi biểu thức trước nó là chuỗi/biến chứa tên lệnh hoặc đường dẫn.

~~~powershell
$toolPath = 'C:\Program Files\Example Tool\bin\tool.exe'
& $toolPath --version
~~~

Nếu chỉ viết `$toolPath`, PowerShell trả giá trị chuỗi, không tự thực thi nó. Không dùng `Invoke-Expression` để biến một chuỗi đường dẫn/tham số thành mã PowerShell khi có thể gọi tường minh bằng `&`.

### 5.5. Xác minh phiên bản PowerShell đang dùng

Nếu chính PowerShell có nhiều bản (Windows PowerShell 5.1 và PowerShell 7+), kiểm tra:

~~~powershell
$PSVersionTable.PSVersion
$PSHOME
Get-Command pwsh, powershell -All -ErrorAction SilentlyContinue
~~~

`$PSVersionTable.PSVersion` là phiên bản PowerShell của **process hiện tại**, không phải tất cả bản đã cài trên máy. `$PSHOME` giúp biết thư mục cài đặt/runtime của phiên này. `pwsh` thường là PowerShell 7+, còn `powershell.exe` trên Windows thường là Windows PowerShell, nhưng chỉ xác định chắc chắn bằng kiểm tra executable và runtime thực tế.

## 6. Windows, Unix và những lớp phân giải bổ sung

### 6.1. Windows: tên không có phần mở rộng

Trên Windows, các tên như `python`, `python.exe`, `tool.cmd`, `tool.bat` hoặc `tool.ps1` có thể liên quan các quy tắc tìm lệnh/đuôi tệp khác nhau. `PATHEXT` và ngữ nghĩa của shell có thể ảnh hưởng file nào được coi là có thể chạy.

~~~powershell
$env:PATHEXT
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Không suy ra `python` nhất định chạy `python.exe` ở một thư mục cố định chỉ từ tên. Hãy kiểm tra `CommandType`, `Path` và hành vi chạy.

### 6.2. App execution aliases và launcher

Trên Windows, một tên như `python.exe` có thể trỏ đến **app execution alias** thay vì một bản Python đầy đủ, tùy cài đặt hệ điều hành. Kết quả `where.exe python` hoặc `Get-Command python` cần được kết hợp với việc chạy lệnh để xem thực tế: có báo phiên bản, mở trình cài đặt hay báo chưa cài?

Khi Python Launcher cho Windows được cài, tiện ích `py` có thể giúp xem các interpreter được đăng ký:

~~~powershell
py -0p
~~~

**Lưu ý:** `py` và tùy chọn `-0p` chỉ có khi launcher hỗ trợ; không phải mọi máy có sẵn. Đây là một nguồn thông tin bổ sung, không thay thế việc kiểm tra chính lệnh mà project/CI sử dụng.

### 6.3. Unix: symbolic link và đường dẫn vật lý

Một executable trong PATH có thể là symbolic link:

~~~text
/usr/local/bin/tool  -->  /opt/team/tool-2/bin/tool
~~~

Khi đó PATH chọn `/usr/local/bin/tool`, nhưng tệp thực thi vật lý có thể nằm ở `/opt/team/tool-2/bin/tool`. Để kiểm tra liên kết, có thể dùng công cụ như `ls -l` hoặc `readlink` tùy nền tảng:

~~~sh
ls -l /usr/local/bin/tool
~~~

Không mặc định `readlink -f` có ở mọi hệ Unix: đây là tùy chọn phổ biến trên GNU/coreutils nhưng không portable POSIX trên mọi hệ thống. Việc tìm đích liên kết cuối cũng không nói chắc chương trình có tải đúng thư viện/phiên bản mà bạn kỳ vọng.

### 6.4. Kiến trúc và môi trường chạy cũng quan trọng

Trên máy có nhiều kiến trúc, runtime ARM/x86, container hoặc môi trường ảo, một đường dẫn có thể trỏ tới bản không phù hợp. Hai binary cùng báo một số phiên bản nhưng thuộc kiến trúc, tập thư viện hoặc cấu hình khác nhau.

Khi gặp lỗi “đúng version nhưng vẫn không chạy”, kiểm tra thêm **hệ điều hành, kiến trúc, môi trường ảo, thư viện liên kết và nơi project thật sự chạy**. Đó là các chiều khác với câu hỏi PATH chọn executable nào.

## 7. Shim, wrapper và trình quản lý phiên bản

Các công cụ quản lý phiên bản thường thêm một thư mục vào đầu PATH, chứa **shim** hoặc **wrapper** thay vì bản runtime cuối cùng.

~~~text
PATH:
  ~/.tool-manager/shims
  /usr/local/bin
  /usr/bin
        |
        v
Gõ: tool --version
        |
        v
Shim: ~/.tool-manager/shims/tool
        |
        +--> đọc cấu hình phiên/dự án
        +--> chọn tool 1.8 hoặc tool 2.1
        |
        v
Executable cuối cùng báo phiên bản thực tế
~~~

Ví dụ về hệ sinh thái có cơ chế tương tự (không giống hệt nhau): `pyenv`, `asdf`, `nvm`, một số trình quản lý Node/Python, `Corepack` và môi trường ảo.

### 7.1. Vì sao đường dẫn shim chưa đủ?

Giả sử `type -a python` cho:

~~~text
python is /home/lan/.local/share/tool-manager/shims/python
python is /usr/bin/python
~~~

Lệnh ở đầu có thể chọn Python dựa trên thư mục dự án, file cấu hình, biến môi trường hoặc cấu hình global của trình quản lý. Khi đó “tôi tìm thấy shim này” **không đồng nghĩa** “phiên bản Python cố định nằm trong shim”.

Bạn cần thêm:

1. Kiểm tra công cụ quản lý phiên bản nào sở hữu shim.
2. Xem cấu hình phiên bản áp dụng trong thư mục đang làm việc, bằng lệnh do trình quản lý cung cấp.
3. Chạy đúng tên lệnh trong đúng CWD và đúng environment, rồi hỏi phiên bản.
4. Kiểm tra trực tiếp interpreter/executable thực tế nếu trình quản lý có lệnh công bố đường dẫn.

Không tự sửa/xóa shim bằng tay chỉ vì kết quả khác mong đợi; điều này có thể phá vỡ cấu hình của nhiều project.

### 7.2. Project-local override khác global

Một project có thể khai báo phiên bản riêng qua file cấu hình, ví dụ `.python-version`, `.nvmrc` hoặc `.tool-versions` (tùy công cụ). Trình quản lý phiên bản có thể căn cứ vào CWD để chọn runtime.

Vì vậy:

~~~text
Terminal tại project-A  --> tool 1.x
Terminal tại project-B  --> tool 2.x
Terminal tại home       --> tool mặc định
~~~

Nếu chỉ kiểm tra ở home rồi kết luận phiên bản dự án, bạn có thể bỏ lỡ quy tắc lựa chọn phiên bản theo thư mục. Trước khi chạy build hoặc script, hãy **đi vào đúng workspace**, kiểm tra lệnh được chọn và ghi nhận phiên bản trong môi trường thực thi.

### 7.3. Môi trường ảo Python

Khi kích hoạt virtualenv, script kích hoạt thường điều chỉnh PATH để thư mục `bin` trên Unix hoặc `Scripts` trên Windows của môi trường ảo đứng trước các bản Python khác.

~~~bash
command -v python
python --version
python -m pip --version
~~~

Sau khi kích hoạt môi trường ảo đúng cách, các lệnh này thường tham chiếu tới interpreter và pip của môi trường đó. Tuy nhiên vẫn phải xác minh vì alias, function hoặc wrapper có thể ảnh hưởng kết quả.

### 7.4. Lưu ý PATH không phải nơi duy nhất chọn công cụ

IDE có thể cấu hình interpreter cụ thể, build tool có thể dùng đường dẫn tuyệt đối, Java có thể dùng `JAVA_HOME`, project có thể cấu hình toolchain, và launcher có thể chọn runtime riêng. Vì vậy **chỉnh PATH đúng** chưa chắc khiến IDE hoặc CI đổi interpreter.

## 8. Kiểm tra bộ công cụ liên quan có khớp nhau không

### 8.1. Python và pip: tránh cài thư viện vào nhầm interpreter

Một lỗi phổ biến:

~~~text
python --version   --> Python A
pip --version      --> pip của Python B
~~~

Do `python` và `pip` là **hai tên lệnh được phân giải độc lập**, chúng có thể nằm ở hai thư mục khác nhau.

Trong môi trường có Python:

~~~sh
python --version
python -m pip --version
~~~

`python -m pip` yêu cầu interpreter được chọn bởi `python` chạy module `pip` của chính môi trường interpreter đó. Đây thường là cách an toàn hơn để kiểm tra và cài package cho đúng interpreter, ví dụ:

~~~sh
python -m pip list
~~~

Không cần chạy `pip install` chỉ để xác minh phiên bản: bước đó có thể thay đổi môi trường. Nếu project dùng `python3`, hãy dùng nhất quán `python3 -m pip`.

Trong PowerShell, nguyên tắc tương tự:

~~~powershell
Get-Command python, pip -All -ErrorAction SilentlyContinue
python --version
python -m pip --version
~~~

Chỉ chạy hai lệnh cuối khi `python` thực sự có sẵn và trỏ tới interpreter phù hợp; đặc biệt chú ý Windows app execution alias.

### 8.2. Node.js và npm

~~~sh
node --version
npm --version
~~~

Đây là phiên bản **hai chương trình khác nhau**, không phải hai cách hỏi cùng một phiên bản. `npm` có thể được quản lý hoặc cài riêng. Khi có `nvm` hoặc shim khác, hãy xác nhận cả `node` và `npm` đang được tìm thấy từ môi trường đúng.

### 8.3. Java: runtime, compiler và cấu hình toolchain

~~~sh
java -version
javac -version
~~~

`java` là runtime launcher; `javac` là compiler. Hai lệnh có thể thuộc các bản JDK khác nhau nếu PATH không đồng nhất. Cần kiểm tra cả `JAVA_HOME` và cấu hình toolchain của ứng dụng/build nếu project dùng.

### 8.4. Git và các công cụ không cùng quy ước phiên bản

~~~sh
git --version
~~~

Git thường hỗ trợ `--version`. Nhưng một số chương trình khác dùng `-V`, `version`, `-version` hoặc lệnh con như `tool version`. Đọc trợ giúp của công cụ thực tế thay vì suy từ mẫu chung.

## 9. Đường dẫn, alias và executable tường minh trong script

### 9.1. Chọn một chiến lược rõ ràng

| Chiến lược | Ví dụ | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Dựa vào PATH** | `python3 script.py` | Linh hoạt theo environment/project. | Có thể chọn sai phiên bản nếu PATH khác dự kiến. |
| **Đường dẫn tuyệt đối** | `/opt/app/bin/python3 script.py` | Chọn một executable cụ thể. | Kém portable, đường dẫn có thể thay đổi khi deploy. |
| **Version manager/toolchain** | Lệnh chạy trong project đã kích hoạt môi trường. | Dễ pin version theo dự án. | Phụ thuộc trình quản lý và cách khởi tạo shell. |
| **Environment do runner cấp** | CI/container chỉ chứa đúng runtime. | Reproducible hơn khi cấu hình image/runner chặt chẽ. | Cần quản lý phiên bản image và môi trường của job. |

Hãy chọn cách phù hợp với môi trường vận hành; điều kiện quan trọng là **có kiểm tra**, không chỉ “chạy được trên máy tôi”.

### 9.2. Shebang và PATH

Trên Unix, dòng đầu script có thể là:

~~~sh
#!/usr/bin/env python3
~~~

Khi môi trường hỗ trợ `/usr/bin/env` và được gọi phù hợp, nó tìm `python3` theo PATH của process. Điều này giúp interpreter linh hoạt nhưng cũng khiến PATH ảnh hưởng bản được chọn.

Đối chiếu:

~~~sh
#!/usr/bin/python3
~~~

Dạng này chỉ tới một đường dẫn cụ thể, nếu file tồn tại ở đó. Không có công thức shebang nào portable trên mọi máy; chọn interpreter dựa trên yêu cầu project và môi trường triển khai.

### 9.3. Script chạy từ IDE/CI có thể dùng PATH khác

~~~text
Terminal cá nhân       CI job
PATH=A:B:C             PATH=C:B
tool --> /A/tool       tool --> /C/tool
version=2.0            version=1.7
~~~

Mỗi process có PATH và CWD riêng. Khi cùng câu lệnh báo phiên bản khác nhau, hãy ghi nhận trong **chính môi trường lỗi**:

- Tên shell/runtime đang chạy.
- CWD và PATH (chỉ phần không nhạy cảm, tránh dump environment).
- Lệnh sẽ được phân giải ra sao.
- Phiên bản do chương trình được chọn báo.
- Phiên bản/trình quản lý/toolchain mà dự án yêu cầu.

## 10. Chẩn đoán khi đúng PATH nhưng vẫn sai phiên bản

### 10.1. Alias hoặc function che lệnh ngoài

Trong Bash:

~~~bash
type -a python3
~~~

Nếu thấy `python3 is a function` hoặc một alias, bạn đang có một lớp xử lý ở trước executable trong PATH.

Trong PowerShell:

~~~powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Definition, Path
~~~

Nếu `CommandType` không phải `Application`, cần xem cơ chế tương ứng trước khi kết luận đường dẫn nào chạy.

### 10.2. Symlink hoặc launcher trỏ tới đích khác

Một đường dẫn wrapper có thể chạy chương trình khác theo cấu hình. Kiểm tra đích symlink/wrapper và nội dung (nếu an toàn, đáng tin), rồi hỏi phiên bản của executable thực tế. Không chạy script không rõ nguồn gốc chỉ để biết phiên bản.

### 10.3. Phiên bản được báo và package cài đặt khác nhau

Nếu runtime báo đúng phiên bản nhưng thư viện không có, có thể package được cài trong interpreter hoặc môi trường ảo khác. Với Python, ưu tiên `python -m pip`; với Java/Node, kiểm tra toolchain/package manager và workspace thực tế.

### 10.4. PATH mới chưa có hiệu lực ở process cũ

Thay đổi cấu hình PATH ở mức người dùng/hệ điều hành không tự sửa environment của một terminal, IDE hoặc service **đã chạy**. Cần khởi tạo process mới hoặc dùng cơ chế cập nhật cấu hình của ứng dụng. Trong cùng shell, kiểm tra giá trị PATH hiện tại và, nếu phù hợp, làm mới command cache.

### 10.5. Quyền chạy, kiến trúc hoặc interpreter bị thiếu

Một đường dẫn tồn tại chưa chắc executable chạy được: file có thể thiếu quyền execute trên Unix, thuộc kiến trúc không tương thích, thiếu interpreter được khai báo trong shebang, hoặc phụ thuộc thư viện không có. Khi đó việc tra cứu tên lệnh **thành công** nhưng khởi chạy **thất bại**. Cần phân biệt lỗi lookup, lỗi permission và lỗi runtime.

### 10.6. Bản mới được cài nhưng bản cũ vẫn thắng

Khi phần mềm được cài vào một thư mục **sau** trong PATH, shell có thể tiếp tục chọn bản cũ ở thư mục trước. Đừng gỡ bản cũ hoặc sửa PATH hệ thống ngay; trước tiên liệt kê ứng viên và xác định dự án nào cần từng bản.

## 11. Checklist điều tra theo thứ tự

| Bước | Bash / POSIX shell | PowerShell |
|---|---|---|
| 1. Xác nhận phiên | `printf '%s\n' "$0"`; cần kiểm tra thêm shell thật trong ngữ cảnh cụ thể. | `$PSVersionTable.PSVersion`, `$PSHOME`. |
| 2. CWD | `pwd`. | `Get-Location`. |
| 3. PATH | `printf '%s\n' "$PATH"` (cẩn trọng nếu log chứa đường dẫn nội bộ). | `$env:PATH` (cũng cần đánh giá độ nhạy cảm). |
| 4. Lệnh đầu tiên được chọn | `command -v NAME`; `command -V NAME`. | `Get-Command NAME`. |
| 5. Các ứng viên cùng tên | Bash: `type -a NAME`. | `Get-Command NAME -All`; Windows thêm `where.exe NAME`. |
| 6. Cache / wrapper | Bash: `hash`, `hash -r` khi cần; kiểm tra shim/symlink. | Kiểm tra `CommandType`, `Path`, launcher và version manager. |
| 7. Phiên bản chương trình | Dùng cờ phù hợp của công cụ, ví dụ `tool --version`. | Dùng cờ phù hợp; có thể gọi `& 'C:\path\tool.exe' --version`. |
| 8. Phiên bản project yêu cầu | So với tài liệu/toolchain/project config đã được chọn. | Tương tự; chú ý runtime do IDE/CI cấu hình riêng. |
| 9. Tái hiện trong job | Chạy kiểm tra **ngay tại process/runner** đang gặp lỗi. | Tương tự; không suy môi trường CI từ phiên desktop. |

**Cách ghi báo cáo chẩn đoán ngắn:** “Ở shell X, CWD Y, tên `tool` phân giải tới Z (loại command T). Khi gọi đúng Z, chương trình báo version V. Project yêu cầu R. Sự khác biệt nằm ở PATH/shim/toolchain ...”. Không cần chụp toàn bộ environment, nơi có thể chứa thông tin bí mật.

## 12. Lab Bash: tự tạo hai bản cùng tên và quan sát PATH

**Mục tiêu:** hiểu thứ tự PATH mà không cần cài phần mềm thật. **Điều kiện:** dùng Bash có `sh` và `chmod` theo môi trường Unix/Git Bash phù hợp. Chọn thư mục được phép ghi và xác nhận chưa tồn tại `version-lookup-lab`. Khối lab dùng một **subshell bao ngoài** để không thay đổi PATH/CWD của terminal gọi; không tự xóa file lab.

~~~bash
(
    if [ -e './version-lookup-lab' ]; then
        printf '%s\n' 'Lab directory already exists; choose another workspace' >&2
        exit 1
    fi

    mkdir -p './version-lookup-lab/v1/bin' './version-lookup-lab/v2/bin' || exit 1
    cd './version-lookup-lab' || exit 1

    cat > './v1/bin/version-demo' <<'SH'
#!/bin/sh
printf '%s\n' 'version-demo 1.0 (training)'
SH

    cat > './v2/bin/version-demo' <<'SH'
#!/bin/sh
printf '%s\n' 'version-demo 2.0 (training)'
SH

    chmod +x './v1/bin/version-demo' './v2/bin/version-demo' || exit 1

    old_path=$PATH
    PATH="$PWD/v1/bin:$PWD/v2/bin:$old_path"
    export PATH

    printf '%s\n' '--- PATH with v1 first ---'
    type -a version-demo
    version-demo

    PATH="$PWD/v2/bin:$PWD/v1/bin:$old_path"
    export PATH
    hash -r

    printf '%s\n' '--- PATH with v2 first ---'
    type -a version-demo
    version-demo

    printf '%s\n' '--- Explicit path ignores PATH preference ---'
    './v1/bin/version-demo'
    './v2/bin/version-demo'
)
~~~

### 12.1. Kết quả dự kiến

Tùy hệ thống, `type -a` in đường dẫn khác nhau vì thư mục lab được tạo tại vị trí bạn chọn. Phần cốt lõi:

~~~text
--- PATH with v1 first ---
.../v1/bin/version-demo
.../v2/bin/version-demo
version-demo 1.0 (training)
--- PATH with v2 first ---
.../v2/bin/version-demo
.../v1/bin/version-demo
version-demo 2.0 (training)
--- Explicit path ignores PATH preference ---
version-demo 1.0 (training)
version-demo 2.0 (training)
~~~

`type -a` có thể in thêm chữ `version-demo is` và các đường dẫn khác nếu môi trường đã có executable cùng tên. Chính thứ tự hai thư mục lab và hai dòng phiên bản là điều cần quan sát.

**Giải thích:** khi `v1/bin` đứng trước, tên `version-demo` chọn bản 1.0. Khi đổi thứ tự, cùng tên đó chọn bản 2.0. Gọi `./v1/bin/version-demo` và `./v2/bin/version-demo` theo đường dẫn tường minh không phụ thuộc việc thư mục nào đứng trước PATH. Subshell bao ngoài không để lại thay đổi PATH trong shell tương tác.

### 12.2. Câu hỏi mở rộng

1. Nếu tạo một Bash function tên `version-demo` trong subshell trước khi chạy, liệu `type -a` và `version-demo` có còn chọn executable từ PATH đầu tiên không?
2. Nếu `v1/bin/version-demo` là symbolic link tới bản 2.0 thì output kiểm tra có phản ánh con số `v1` trong tên thư mục không?
3. Nếu môi trường IDE có PATH với `v2/bin` đứng trước trong khi terminal có `v1/bin` đứng trước, hai môi trường có báo cùng phiên bản không?

Đáp án: (1) function có thể che executable cùng tên; cần xác nhận bằng `type`; (2) không nhất thiết, vì tên thư mục không quyết định phiên bản executable thực tế; (3) không nhất thiết, vì cách phân giải theo PATH của mỗi process khác nhau.

## 13. Lab PowerShell: mô phỏng hai phiên bản mà không cài công cụ

**Mục tiêu:** dùng `Get-Command -All` và PATH để tìm hai script mẫu cùng tên. **Điều kiện:** mở PowerShell tại thư mục có quyền tạo file và chưa có `version-lookup-lab`. Các script dùng đầu ra giả, không thao tác với hệ thống khác. **Không đổi execution policy** chỉ để chạy lab; nếu policy ngăn chạy `.ps1` thì vẫn có thể đọc nội dung và phân tích kết quả tra cứu.

~~~powershell
& {
    if (Test-Path -LiteralPath './version-lookup-lab') {
        throw 'Lab directory already exists; choose another workspace'
    }

    $oldPath = $env:PATH
    $locationBefore = Get-Location
    $pushed = $false

    try {
        New-Item -ItemType Directory -Path './version-lookup-lab' -ErrorAction Stop | Out-Null
        Push-Location -LiteralPath './version-lookup-lab' -ErrorAction Stop
        $pushed = $true

        New-Item -ItemType Directory -Path './v1' -ErrorAction Stop | Out-Null
        New-Item -ItemType Directory -Path './v2' -ErrorAction Stop | Out-Null
        New-Item -ItemType Directory -Path './v1/bin' -ErrorAction Stop | Out-Null
        New-Item -ItemType Directory -Path './v2/bin' -ErrorAction Stop | Out-Null

        Set-Content -LiteralPath './v1/bin/Version-Demo.ps1' -Value "Write-Output 'version-demo 1.0 (training)'"
        Set-Content -LiteralPath './v2/bin/Version-Demo.ps1' -Value "Write-Output 'version-demo 2.0 (training)'"

        $v1 = (Resolve-Path -LiteralPath './v1/bin').Path
        $v2 = (Resolve-Path -LiteralPath './v2/bin').Path
        $sep = [IO.Path]::PathSeparator

        $env:PATH = "$v1$sep$v2$sep$oldPath"
        Write-Output '--- PATH with v1 first ---'
        Get-Command -Name 'Version-Demo.ps1' -All -ErrorAction Stop |
            Select-Object Name, CommandType, Path

        $selected = Get-Command -Name 'Version-Demo.ps1' -ErrorAction Stop
        & $selected.Path

        $env:PATH = "$v2$sep$v1$sep$oldPath"
        Write-Output '--- PATH with v2 first ---'
        Get-Command -Name 'Version-Demo.ps1' -All -ErrorAction Stop |
            Select-Object Name, CommandType, Path

        $selected = Get-Command -Name 'Version-Demo.ps1' -ErrorAction Stop
        & $selected.Path
    }
    finally {
        $env:PATH = $oldPath
        if ($pushed) {
            Pop-Location
        }
    }
}
~~~

### 13.1. Cách đọc kết quả

Khi PowerShell nhận biết cả hai script trong PATH, `Get-Command -All` có thể hiển thị hai đường dẫn `Version-Demo.ps1`. Sau khi ưu tiên `v1/bin`, biến `$selected.Path` trỏ tới file 1.0; khi ưu tiên `v2/bin`, nó trỏ tới file 2.0. Gọi `& $selected.Path` chạy **đúng script đã được chọn**.

Trong môi trường cho phép chạy script, hai lần chạy lần lượt in:

~~~text
version-demo 1.0 (training)
version-demo 2.0 (training)
~~~

Nếu PowerShell không tìm script qua PATH hoặc execution policy không cho chạy, ghi lại **lỗi thật** và kiểm tra hệ điều hành, phiên bản PowerShell, PATH và policy hiện hành; không tắt kiểm soát bảo mật để ép kết quả. Các tệp mẫu vẫn có thể được kiểm tra theo đường dẫn tường minh mà không cần sửa PATH. Khối `finally` khôi phục PATH của process và vị trí PowerShell ngay cả khi có lỗi. Thư mục lab vẫn còn để xem nội dung; chỉ xóa sau khi bạn xác nhận rõ đích.

## 14. Đưa kiểm tra phiên bản vào script hoặc quy trình build

Một script phụ thuộc công cụ nên **kiểm tra trước khi làm việc có tác động**, ví dụ cài package, ghi artifact hoặc chạy migration. Có hai mức:

1. **Kiểm tra hiện diện:** công cụ có thể phân giải?
2. **Kiểm tra phiên bản/khả năng:** công cụ đang được chọn có đáp ứng yêu cầu project?

### 14.1. Mẫu POSIX sh an toàn để báo cáo công cụ

~~~sh
#!/bin/sh
# check-tool.sh: ví dụ kiểm tra, không cài hay cập nhật phần mềm.

if ! command -v git >/dev/null 2>&1; then
    printf '%s\n' 'ERROR: git is not available' >&2
    exit 2
fi

printf '%s\n' 'git command found'

if ! git --version; then
    printf '%s\n' 'ERROR: git could not report its version' >&2
    exit 2
fi

exit 0
~~~

Đây chỉ là mẫu kiểm tra **khả năng gọi** và **đọc version**, không tự xác minh yêu cầu version của một project cụ thể. Khi project quy định phiên bản, cần so sánh với yêu cầu có nguồn gốc rõ và xử lý các định dạng version khác nhau thay vì grep sơ sài một chữ số.

### 14.2. Mẫu PowerShell xác minh đường dẫn và thông tin phiên bản

~~~powershell
# Check-Git.ps1: không cài, gỡ hay chỉnh PATH.
$git = Get-Command -Name 'git' -ErrorAction SilentlyContinue

if (-not $git) {
    [Console]::Error.WriteLine('ERROR: git is not available')
    exit 2
}

Write-Output "Command type: $($git.CommandType)"

if ($git.CommandType -ne 'Application') {
    [Console]::Error.WriteLine('NOTICE: git resolves to a non-application command')
    exit 2
}

Write-Output "Selected path: $($git.Path)"
& $git.Path --version
exit $LASTEXITCODE
~~~

Ví dụ này cố ý chỉ chấp nhận `Application` để minh họa xác minh executable ngoài; trong môi trường thực tế nếu `git` là wrapper script đáng tin, bạn có thể cần kiểm tra wrapper theo một quy trình được chấp thuận thay vì tự động coi là sai. Mã thoát từ lệnh native được đọc qua `$LASTEXITCODE`, không phải qua giá trị trả về `Get-Command`.

### 14.3. Yêu cầu version cần rõ ràng

Một yêu cầu tốt ghi:

- Công cụ nào: `Python`, `Node.js`, `JDK`...
- Phạm vi phiên bản được hỗ trợ (ví dụ tối thiểu, nhánh major/minor, hoặc đúng bản cố định).
- Nguồn môi trường: container image, toolchain, version manager, virtualenv, runner.
- Cách kiểm tra executable được chọn và lệnh hỏi phiên bản.
- Hành vi khi không khớp: dừng sớm, báo hướng sửa; **không tự nâng cấp** trên máy người dùng.

Với tự động hóa cần tính tái lập, cố định môi trường ở cấp project/runner thường hiệu quả hơn chỉnh PATH tùy tiện trong terminal tương tác.

## 15. Lỗi thường gặp và cách sửa

### 15.1. “Tôi cài bản mới nhưng `tool --version` vẫn báo bản cũ”

Liệt kê các ứng viên cùng tên, kiểm tra thứ tự PATH, loại lệnh, wrapper/shim và bảng hash. Có thể bản mới nằm sau bản cũ trong PATH, hoặc một phiên shell/IDE cũ chưa nhận cấu hình mới.

### 15.2. “`where.exe` ra một file nhưng PowerShell chạy lệnh khác”

`where.exe` không thể hiện toàn bộ alias/function/cmdlet trong PowerShell. Dùng `Get-Command NAME -All` để xác định cách **PowerShell** phân giải tên, rồi kiểm tra mục đầu tiên và các ứng viên còn lại.

### 15.3. “`which` báo đường dẫn đúng nhưng chạy vẫn sai”

`which` có thể không biết alias/function/hash hoặc shim chuyển tiếp. Dùng `type -a` và `command -V` trong Bash; kiểm tra wrapper/symlink và version bằng chính lệnh được chọn.

### 15.4. “Python đúng nhưng pip cài vào chỗ khác”

`python` và `pip` có thể đến từ hai environment khác nhau. Dùng `python -m pip --version`, rồi nếu cần làm việc với package, tiếp tục dùng `python -m pip` để gắn thao tác với interpreter đang chọn.

### 15.5. “Đúng version trên terminal nhưng CI lỗi”

Terminal và CI có PATH/CWD/toolchain khác. Chạy kiểm tra ở đầu **chính job CI** và xem runtime được chọn. Không dựa vào đầu ra từ terminal cá nhân làm bằng chứng cho environment của job.

### 15.6. “Thấy đường dẫn bản mới là đủ”

Đường dẫn có thể là symlink, shim, wrapper hoặc binary thuộc kiến trúc khác; bản thực tế cần được hỏi phiên bản. Kiểm tra **cả tra cứu lẫn chạy**.

### 15.7. “Đổi PATH không có hiệu lực trong IDE đã mở”

Environment thường được nhận khi process khởi tạo. IDE đang chạy có thể tiếp tục dùng PATH cũ hoặc interpreter được cấu hình trực tiếp. Kiểm tra cấu hình IDE, môi trường của terminal tích hợp và cách khởi chạy process mới.

### 15.8. “Cứ đưa thư mục hiện tại lên đầu PATH là giải quyết mọi vấn đề”

Không. Cách này tăng nguy cơ chạy nhầm executable trong CWD và khiến project khác hành xử không ổn định. Ưu tiên đường dẫn tường minh, môi trường ảo, cấu hình toolchain hoặc trình quản lý phiên bản.

### 15.9. “Mọi chương trình đều hỗ trợ `--version`”

Không. Chọn cú pháp phiên bản theo công cụ. Nếu `tool --version` lỗi, đừng vội kết luận công cụ chưa cài; hãy kiểm tra tài liệu/trợ giúp của đúng chương trình.

### 15.10. “Sửa PATH hoặc gỡ bản cũ trước rồi mới điều tra”

Điều đó có thể làm hỏng môi trường của project khác. Bắt đầu bằng chẩn đoán chỉ đọc: shell, PATH, ứng viên, version, version manager. Sau khi tìm được nguyên nhân mới lựa chọn thay đổi tối thiểu, có khả năng hoàn nguyên.

## 16. Câu hỏi tự kiểm tra

1. Vì sao máy có Python 3.12 không bảo đảm `python3` luôn chạy Python 3.12?
2. `command -v` có luôn trả một đường dẫn file tuyệt đối không?
3. Trong Bash, lệnh nào giúp liệt kê nhiều ứng viên cùng tên và phát hiện alias/function?
4. Khi nào `hash -r` hữu ích, và vì sao nó không thể sửa mọi vấn đề chọn phiên bản?
5. PowerShell `Get-Command -All` khác gì `where.exe` trên Windows?
6. Vì sao phải viết `where.exe` thay vì `where` khi gọi công cụ của Windows từ PowerShell?
7. Trong PowerShell, `& $path` dùng để làm gì?
8. Một shim ở đầu PATH có chứng minh được phiên bản runtime cuối cùng không?
9. Đổi thư mục project có thể làm thay đổi version do version manager chọn không? Vì sao?
10. Vì sao `python -m pip` thường đáng tin hơn gọi `pip` trần khi có nhiều Python?
11. Shebang `#!/usr/bin/env python3` phụ thuộc yếu tố gì?
12. Vì sao hai job cùng gọi `node --version` có thể báo khác nhau dù chạy trên cùng một máy?
13. Nếu executable có trong PATH mà vẫn không chạy được, còn cần kiểm tra gì ngoài tra cứu tên?
14. Tại sao cần ghi cả **đường dẫn được chọn** và **phiên bản được báo** trong báo cáo sự cố?
15. Khi cần thay đổi công cụ cho một project, vì sao nên ưu tiên môi trường có thể tái lập hơn PATH toàn hệ thống?

### 16.1. Đáp án gợi ý

1. Vì shell chọn một lệnh theo quy tắc tra cứu/alias/function/PATH, không theo danh sách mọi bản đã cài.
2. Không; kết quả có thể biểu diễn alias, function hoặc builtin.
3. `type -a NAME` trong Bash.
4. Khi nghi bảng hash giữ vị trí cũ; nó không thay alias/function, shim hoặc PATH của process khác.
5. `Get-Command -All` phản ánh cách PowerShell nhận biết lệnh; `where.exe` tìm file theo cơ chế của tiện ích Windows.
6. `where` trong PowerShell thường là alias của `Where-Object`.
7. Gọi chương trình/script từ đường dẫn hoặc biểu thức được lưu trong biến.
8. Không; shim có thể quyết định bản runtime dựa trên CWD và cấu hình.
9. Có; một số version manager áp dụng cấu hình theo thư mục dự án.
10. Nó chạy module pip gắn với interpreter được chọn bởi lệnh python.
11. PATH của process và sự tồn tại/cách hoạt động của `/usr/bin/env`.
12. Environment, PATH hoặc cách cấu hình runtime/runner của từng job có thể khác.
13. Quyền chạy, kiến trúc, interpreter/shebang, runtime và thư viện phụ thuộc.
14. Đường dẫn cho biết **ai được chọn**; version cho biết **bản thực sự chạy**. Một thông tin riêng lẻ có thể gây hiểu nhầm.
15. Để tránh phá môi trường project khác và bảo đảm build/script có kết quả có thể dự đoán.

## 17. Bảng ghi nhớ một trang

| Mục tiêu | Bash/POSIX | PowerShell |
|---|---|---|
| Kiểm tra lệnh có tồn tại | `command -v tool`. | `Get-Command tool`. |
| Kiểm tra lệnh được phân giải ra sao | `command -V tool`. | `Get-Command tool | Select-Object CommandType, Source, Path`. |
| Xem nhiều ứng viên | Bash: `type -a tool`. | `Get-Command tool -All`. |
| Xem trình tự PATH | `printf '%s\n' "$PATH"`, rồi tách theo `:` khi cần. | `$env:PATH`, tách theo `[IO.Path]::PathSeparator`. |
| Làm mới cache tra cứu | Bash: `hash -r` nếu phù hợp. | Kiểm tra lại PATH/process, alias và launcher; không suy từ hash Bash. |
| Hỏi phiên bản | `tool --version` hoặc cú pháp được công cụ hỗ trợ. | Tương tự, có thể `& $toolPath --version`. |
| Kiểm tra executable theo đường dẫn cụ thể | `/path/to/tool --version`. | `& 'C:\path\tool.exe' --version`. |
| Kiểm tra pip của interpreter | `python -m pip --version`. | `python -m pip --version`. |
| Nhiều bản do version manager quản lý | Xem shim, project CWD, cấu hình manager và version thực chạy. | Tương tự, cộng thêm `Get-Command -All` và PowerShell scope. |
| Bảo đảm đúng môi trường CI | Kiểm tra ngay trong job, trước bước build/install. | Tương tự; không suy từ desktop terminal. |

**Ghi nhớ cuối bài:** Một máy có thể chứa nhiều phiên bản cùng công cụ, nhưng **mỗi lời gọi lệnh chỉ thực thi theo kết quả phân giải của môi trường đang chạy**. Hãy đi theo thứ tự: xác định shell/process → kiểm tra PATH, alias/function và các ứng viên → xác định wrapper/shim/đường dẫn được chọn → hỏi phiên bản của chính chương trình đó → so với yêu cầu project. Cách làm này giúp tự động hóa an toàn, dễ tái hiện, và tránh sửa PATH hay gỡ phần mềm chỉ dựa trên phỏng đoán.
