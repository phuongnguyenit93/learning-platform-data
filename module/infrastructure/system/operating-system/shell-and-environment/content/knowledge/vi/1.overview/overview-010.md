# Thuật ngữ nền tảng và thứ tự học Shell & Environment

> **Phạm vi:** Tổng quan về shell và môi trường dòng lệnh trong hệ điều hành. Bài học cung cấp từ vựng, mô hình tư duy và lộ trình học để tiến tới sử dụng đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, tiến trình và PATH một cách an toàn. Các ví dụ đặt **Bash** (phổ biến trên Linux/macOS) cạnh **PowerShell** (phổ biến trên Windows và cũng chạy đa nền tảng).

## 1. Học xong bài này, bạn làm được gì?

Bạn có thể:

1. Giải thích sự khác nhau giữa **terminal**, **shell**, **lệnh**, **tiến trình**, **script** và **môi trường**.
2. Đọc một lệnh thành các thành phần: tên lệnh, đối số, tùy chọn, đường dẫn, dấu nháy, toán tử chuyển hướng và pipeline.
3. Hiểu vì sao **thư mục làm việc hiện tại**, cách mở rộng biến, cách tra cứu lệnh theo **PATH** và mã thoát ảnh hưởng trực tiếp đến kết quả.
4. Nhận biết sự khác biệt căn bản giữa Bash (pipeline thường truyền dòng văn bản/byte) và PowerShell (pipeline truyền đối tượng .NET giữa các cmdlet).
5. Đi theo thứ tự học có điều kiện hoàn thành rõ ràng, tự thực hành và tự chẩn đoán các nhầm lẫn thường gặp.

Bài này xây dựng bản đồ kiến thức. Những cú pháp và cách xử lý tình huống phức tạp sẽ được đào sâu ở các bài chuyên đề sau.

## 2. Một lệnh thực sự đi qua những thành phần nào?

Mô hình đơn giản:

~~~text
Người dùng nhập lệnh
        |
        v
Terminal (cửa sổ/ứng dụng nhập và hiển thị)
        |
        v
Shell (Bash, PowerShell, ...)
  | phân tích cú pháp, quoting, biến, toán tử
  | nhận diện lệnh tích hợp, hàm, alias hoặc chương trình ngoài
        |
        v
Lệnh thực thi / tiến trình (khi gọi chương trình)
  | nhận đầu vào, thao tác tài nguyên do hệ điều hành quản lý
  | tạo đầu ra và trạng thái thành công/thất bại
        |
        v
Shell xử lý kết quả --> Terminal hiển thị cho người dùng
~~~

**Terminal không đồng nghĩa với shell.** Windows Terminal, GNOME Terminal hoặc iTerm2 là các ứng dụng cung cấp giao diện; bên trong có thể chạy Bash, PowerShell hay shell khác. Shell là bộ diễn giải lệnh và cung cấp các quy tắc cú pháp. Vì vậy cùng một cửa sổ terminal nhưng đổi shell thì cách ghi lệnh, xử lý biến và pipeline có thể đổi theo.

Ví dụ:

~~~bash
# Bash: in thư mục làm việc hiện tại
pwd
~~~

~~~powershell
# PowerShell: tác vụ tương đương, viết tường minh
Get-Location
~~~

Trong PowerShell, `pwd` thường là alias của `Get-Location`; điều đó không có nghĩa Bash và PowerShell xử lý mọi cú pháp giống nhau.

### 2.1. Anatomy: đọc một dòng lệnh

~~~bash
grep -n "ERROR" "./log app.txt" > matches.txt
~~~

| Thành phần | Ý nghĩa |
|---|---|
| `grep` | Tên chương trình cần gọi. |
| `-n` | Tùy chọn yêu cầu hiển thị số dòng khớp. |
| `"ERROR"` | Đối số chứa mẫu cần tìm, được đặt trong dấu nháy. |
| `"./log app.txt"` | Đường dẫn tương đối đến tệp có khoảng trắng; cần giữ thành một đối số. |
| `> matches.txt` | Chuyển **standard output** sang tệp; nếu tệp đã tồn tại, nội dung thường bị ghi đè. |

Ví dụ PowerShell gần với ý định trên:

~~~powershell
Select-String -LiteralPath './log app.txt' -Pattern 'ERROR' |
    ForEach-Object { "$($_.LineNumber):$($_.Line)" } |
    Set-Content -LiteralPath './matches.txt'
~~~

Hai ví dụ nhằm cho thấy cách diễn đạt ý định; kết quả và ngữ nghĩa không phải lúc nào cũng hoàn toàn tương đương, nhất là khi PowerShell xử lý các đối tượng và mã hóa tệp theo phiên bản.

## 3. Từ điển thuật ngữ nền tảng

### 3.1. Giao diện, lệnh và cú pháp

| Thuật ngữ | Định nghĩa ngắn | Câu hỏi tự kiểm tra |
|---|---|---|
| **CLI** (command-line interface) | Giao diện điều khiển bằng lệnh dạng văn bản. | Tôi đang thao tác bằng lệnh hay bằng nút bấm? |
| **Terminal / terminal emulator** | Ứng dụng chuyển thao tác nhập/xuất giữa người dùng và phiên làm việc dòng lệnh. | Cửa sổ nào đang hiển thị prompt? |
| **Shell** | Chương trình đọc, diễn giải và thực thi lệnh hoặc script. | Cú pháp hiện tại là Bash hay PowerShell? |
| **Prompt** | Dấu nhắc cho biết shell sẵn sàng nhận lệnh; có thể thể hiện vị trí, người dùng hoặc trạng thái. | Phần nào là prompt, phần nào do tôi gõ? |
| **Command** (lệnh) | Yêu cầu thực hiện một tác vụ, có thể là built-in, function, alias/cmdlet hoặc chương trình ngoài. | Tôi thực sự đang gọi thứ gì? |
| **Argument** (đối số) | Giá trị được truyền cho lệnh, ví dụ tên tệp hay chuỗi tìm kiếm. | Lệnh nhận mấy đối số? |
| **Option / parameter** | Cách điều chỉnh hành vi lệnh. Bash thường dùng `-n`, `--help`; PowerShell dùng tham số có tên như `-Path`. | Tùy chọn thuộc cú pháp của lệnh nào? |
| **Built-in / cmdlet / external program** | Lệnh do shell cung cấp, cmdlet PowerShell hoặc chương trình thực thi bên ngoài. | Lệnh có cần tra cứu file thực thi qua PATH không? |
| **Alias / function** | Tên viết tắt hay đoạn lệnh được định nghĩa để gọi chức năng khác. | Alias có che khuất một tên lệnh khác không? |
| **Parsing** (phân tích cú pháp) | Bước shell xác định ranh giới các thành phần và ý nghĩa toán tử. | Khoảng trắng và dấu nháy đã được hiểu đúng chưa? |
| **Expansion / interpolation** | Shell thay biến, ký hiệu hoặc mẫu bằng giá trị tương ứng theo quy tắc của nó. | Dấu `$` đang đại diện giá trị hay ký tự nguyên văn? |
| **Quoting / escaping** | Quy tắc giữ nguyên chuỗi hay bảo vệ ký tự đặc biệt. | Đường dẫn có khoảng trắng đã thành một đối số chưa? |

**Đừng học thuộc tên lệnh trước khi học cú pháp.** Ví dụ ký tự `|` có thể đưa kết quả sang lệnh kế tiếp, còn dấu nháy quyết định giá trị nào được truyền. Hiểu cấu trúc lệnh giúp đọc được cả những công cụ chưa từng gặp.

### 3.2. Hệ thống tệp và vị trí

| Thuật ngữ | Định nghĩa | Ví dụ |
|---|---|---|
| **Filesystem** | Cách hệ điều hành tổ chức file và thư mục. | Thư mục dự án chứa code, log và tài liệu. |
| **Working directory / CWD** | Thư mục làm việc hiện tại của shell/tiến trình, là mốc cho đường dẫn tương đối. | `pwd` hoặc `Get-Location`. |
| **Absolute path** | Đường dẫn xác định từ gốc của hệ thống phân cấp hoặc ổ đĩa. | `/home/lan/project`; `C:\Users\Lan\project`. |
| **Relative path** | Đường dẫn được hiểu dựa trên thư mục hiện tại. | `./notes.txt`; `../data`. |
| **Root** | Gốc của cây thư mục; trên Unix thường là `/`; Windows có cấu trúc ổ đĩa như `C:\`. | `/etc` hoặc `C:\Windows`. |
| **Home directory** | Thư mục riêng của người dùng; vị trí cụ thể phụ thuộc tài khoản và hệ điều hành. | `$HOME` trong Bash, `$HOME` trong PowerShell. |
| **Separator** | Ký tự phân cách các thành phần của đường dẫn. | Unix dùng `/`; Windows thường dùng `\`. |
| **Glob / wildcard** | Mẫu chọn nhiều tên file, như `*.txt`; quy tắc mở rộng khác nhau tùy shell và lệnh. | Chọn các file có đuôi `.txt`. |
| **Permission** | Quyền đọc, ghi, thực thi hoặc truy cập tài nguyên. | “Permission denied” có thể do quyền, không phải sai đường dẫn. |

Trong Bash, `.` là thư mục hiện tại, `..` là thư mục cha và `~` thường mở rộng về home khi dùng đúng ngữ cảnh. Trong PowerShell, `.` và `..` cũng có nghĩa trong đường dẫn filesystem; tuy nhiên PowerShell còn có **provider** như `Env:`, `Alias:`, vì vậy khái niệm “location” không luôn chỉ đến file trên ổ đĩa.

### 3.3. Biến, môi trường và tìm lệnh

| Thuật ngữ | Định nghĩa | Điều cần phân biệt |
|---|---|---|
| **Shell variable** | Biến thuộc trạng thái của shell hiện tại. | Không phải mọi shell variable đều tự truyền cho chương trình con. |
| **Environment variable** | Cặp tên/giá trị trong môi trường mà tiến trình có thể truyền cho tiến trình con. | Thường biểu diễn bằng văn bản, không phải nơi lưu bí mật an toàn tuyệt đối. |
| **Scope / lifetime** | Phạm vi hiệu lực và thời gian tồn tại của giá trị. | Gán trong một phiên shell thường không tự tồn tại ở phiên mới. |
| **PATH** | Biến môi trường liệt kê các thư mục để tìm chương trình theo tên. | Không phải đường dẫn tới một file cụ thể. |
| **Executable** | Chương trình hoặc script có thể được chạy theo quy tắc nền tảng. | Tệp có tồn tại chưa chắc đã chạy được. |
| **Command resolution** | Quá trình tìm lệnh qua alias, function, built-in/cmdlet hoặc chương trình ngoài, tùy shell. | Tên giống nhau có thể gọi các thực thể khác nhau. |
| **Profile / startup file** | Cấu hình shell được nạp theo loại phiên và cách khởi chạy. | `~/.bashrc` và `$PROFILE` không phải cùng một file. |
| **Subprocess / child process** | Tiến trình được khởi chạy bởi tiến trình khác. | Con thường kế thừa bản sao môi trường được truyền khi khởi tạo. |

Ví dụ kiểm tra cách một lệnh được tìm thấy:

~~~bash
# Bash
command -v python3
printf '%s\n' "$PATH"
~~~

~~~powershell
# PowerShell
Get-Command python
$env:PATH
~~~

Kết quả phụ thuộc máy: Python có thể chưa được cài, tên thực thi có thể khác, hoặc có nhiều phiên bản. `command -v` / `Get-Command` hữu ích hơn việc đoán vị trí cài đặt. Trong PowerShell trên Windows, PATH thường dùng dấu chấm phẩy `;` để ngăn các thư mục; trên Unix, dấu phân cách PATH là dấu hai chấm `:`.

### 3.4. Luồng dữ liệu, trạng thái và điều khiển

| Thuật ngữ | Ý nghĩa | Vai trò khi tự động hóa |
|---|---|---|
| **stdin** (standard input) | Đầu vào chuẩn của chương trình. | Có thể nhận dữ liệu từ bàn phím hoặc từ pipeline/chuyển hướng. |
| **stdout** (standard output) | Đầu ra chuẩn. | Có thể hiển thị, đưa qua pipe hoặc ghi ra tệp. |
| **stderr** (standard error) | Luồng báo lỗi chuẩn, tách biệt stdout theo mô hình tiến trình thông dụng. | Giúp tách kết quả hợp lệ khỏi thông tin lỗi. |
| **Redirection** | Đổi đích/nguồn của luồng vào/ra. | Ghi kết quả thành file hoặc cấp input từ file. |
| **Pipe / pipeline** | Kết nối kết quả của bước trước với bước sau. | Xây quy trình xử lý theo từng bước. |
| **Filter** | Lệnh chọn/chuyển đổi dữ liệu đi qua. | Tách dòng, tìm mẫu hoặc lọc đối tượng. |
| **Exit status / exit code** | Giá trị trạng thái kết thúc của chương trình; thông lệ là `0` thành công, khác `0` báo điều kiện khác/thất bại theo hợp đồng từng lệnh. | Script và CI dùng để quyết định bước tiếp theo. |
| **Process / PID** | Phiên thực thi của chương trình và mã nhận diện tiến trình. | Theo dõi, chờ hoặc chẩn đoán công việc đang chạy. |
| **Foreground / background** | Cách công việc gắn với phiên tương tác hoặc chạy ở chế độ khác. | Biết khi nào cần chờ, theo dõi hoặc kết thúc. |
| **Script** | Tập hợp các lệnh được lưu thành file để chạy lặp lại. | Tự động hóa có thể tái lập và kiểm tra. |
| **Shebang** | Dòng mở đầu dạng `#!` trong script Unix để chỉ trình thông dịch khi hệ điều hành hỗ trợ. | Không tự khiến file chạy được nếu thiếu quyền hoặc sai môi trường. |

**Ba luồng I/O và exit code là hai khái niệm riêng.** Một chương trình có thể in thông báo ra stdout nhưng kết thúc lỗi; hoặc không in gì mà vẫn thành công. Để tự động hóa đáng tin cậy, vừa phải xác định dữ liệu đầu ra vừa kiểm tra trạng thái thực thi.

## 4. Bốn nguyên tắc cần nhớ trước khi bắt đầu thao tác

### Nguyên tắc 1: Luôn biết mình đang ở đâu và dùng shell nào

Trong Bash, `pwd` cho biết CWD và `printf '%s\n' "$SHELL"` có thể phản ánh shell đăng nhập, nhưng **không đảm bảo** shell hiện đang thực thi. Trong PowerShell, `Get-Location` cho biết vị trí, `$PSVersionTable` cho biết phiên bản PowerShell. Khi nghi ngờ, hãy xác minh phiên thực sự đang mở thay vì suy đoán theo biểu tượng terminal.

### Nguyên tắc 2: Dùng quoting để bảo vệ ranh giới đối số

Ví dụ Bash:

~~~bash
user_name="Lan Nguyen"
printf '%s\n' "$user_name"   # In giá trị biến như một đối số
printf '%s\n' '$user_name'   # In nguyên văn: $user_name
~~~

Ví dụ PowerShell:

~~~powershell
$userName = 'Lan Nguyen'
Write-Output "$userName"     # Mở rộng biến
Write-Output '$userName'     # Giữ nguyên ký tự $userName
~~~

Trong **Bash**, dấu nháy kép cho phép một số kiểu expansion (chẳng hạn biến), dấu nháy đơn giữ nội dung nguyên văn; khi mở rộng biến thành đường dẫn hoặc đối số thông thường, hãy quen dùng ` "$variable" ` (không có khoảng trắng bên trong cú pháp thực tế). Trong **PowerShell**, dấu nháy kép cũng cho phép nội suy; biểu thức phức tạp trong chuỗi dùng `$(...)`; dấu nháy đơn giữ văn bản nguyên dạng. Quy tắc escape của hai shell khác nhau: Bash thường dùng `\`, PowerShell dùng dấu backtick cho nhiều trường hợp.

Khi xử lý đường dẫn có khoảng trắng:

~~~bash
# Bash
grep "ERROR" "./log app.txt"
~~~

~~~powershell
# PowerShell
Select-String -LiteralPath './log app.txt' -Pattern 'ERROR'
~~~

Trong PowerShell, `-LiteralPath` đặc biệt hữu ích khi tên file chứa ký tự `[`, `]` hoặc các dấu mà `-Path` có thể hiểu như wildcard.

### Nguyên tắc 3: Hiểu dữ liệu đi qua pipeline

Bash thường nối stdout của một tiến trình vào stdin của tiến trình sau, tức dữ liệu dạng byte/văn bản:

~~~bash
printf 'alpha\nbeta\n' | grep 'beta'
~~~

PowerShell truyền **đối tượng** giữa các cmdlet:

~~~powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object -Property ProcessName, Id, CPU
~~~

Ví dụ PowerShell trên lọc tiến trình theo thời gian CPU tích lũy (giây), **không phải phần trăm CPU tức thời**; danh sách phụ thuộc máy đang chạy. Dữ liệu tới `Where-Object` là các đối tượng tiến trình với thuộc tính, không phải những dòng text đã được in đẹp trên màn hình. Khi kết nối chương trình ngoài (native) vào PowerShell, dữ liệu có thể chuyển qua dạng text, phụ thuộc phiên bản và cách gọi.

### Nguyên tắc 4: Không suy thành công từ việc “có in kết quả”

Ví dụ Bash:

~~~bash
grep -q "READY" ./status.txt
result=$?  # Chụp ngay trạng thái của lệnh vừa chạy
printf 'exit code: %s\n' "$result"
~~~

Với `grep -q`, mã `0` thường nghĩa là tìm thấy mẫu, `1` nghĩa là không tìm thấy, `2` (hoặc giá trị khác) báo lỗi. Không nên gộp “không có kết quả” và “lệnh thực thi lỗi” thành cùng một trường hợp.

Trong PowerShell:

~~~powershell
Get-Item -LiteralPath './status.txt' -ErrorAction Stop
$?  # Trạng thái thành công của lệnh PowerShell vừa chạy
~~~

`$?` là trạng thái dạng Boolean của lần gọi cuối theo quy tắc PowerShell, không phải bản sao trực tiếp của mã thoát chương trình. Với **chương trình ngoài** trong PowerShell, dùng `$LASTEXITCODE` để đọc mã thoát của chương trình ngoài vừa chạy; giá trị đó không được cập nhật bởi mọi cmdlet. Trong Bash, `$?` phải được lưu/đọc ngay, vì lệnh kế tiếp sẽ thay đổi nó.

## 5. Bảng đối chiếu nhanh Bash và PowerShell

| Mục tiêu | Bash | PowerShell | Điểm cần để ý |
|---|---|---|---|
| Xem vị trí hiện tại | `pwd` | `Get-Location` | PowerShell có alias `pwd`. |
| Đổi thư mục | `cd ./demo` | `Set-Location ./demo` | Đường dẫn và provider khác nhau. |
| Liệt kê thư mục | `ls -la` | `Get-ChildItem -Force` | Không bê tham số `-la` của Unix sang cmdlet. |
| Xem nội dung text | `cat file.txt` | `Get-Content -LiteralPath ./file.txt` | Kiểu dữ liệu output khác nhau. |
| Xác định lệnh | `command -v git` | `Get-Command git` | Chỉ là tra cứu; có thể không tồn tại. |
| Xem biến môi trường | `printf '%s\n' "$HOME"` | `$env:HOME` | Trên Windows, biến `HOME` có thể không được thiết lập cho mọi chương trình; PowerShell còn có `$HOME`. |
| Gán biến thường | `name='Lan'` | `$name = 'Lan'` | Bash không dùng khoảng trắng quanh `=`. |
| Gán biến môi trường phiên hiện tại | `export APP_MODE=dev` | `$env:APP_MODE = 'dev'` | Thường không ghi bền vào cấu hình của hệ thống. |
| Nối luồng xử lý | `command1 \| command2` | `cmdlet1 \| cmdlet2` | Bash chủ yếu truyền byte; PowerShell cmdlet truyền object. |
| Ghi đè file bằng stdout | `command > out.txt` | `command > out.txt` | Cần kiểm tra mã hóa, kiểu dữ liệu và nguy cơ ghi đè. |
| Ghi nối đuôi | `command >> out.txt` | `command >> out.txt` | Không thay thế cho một cơ chế ghi log có kiểm soát. |
| Đọc trạng thái lệnh | `$?` (mã số) | `$?` (Boolean); `$LASTEXITCODE` (native) | Không đánh đồng hai dạng. |
| Script | `./script.sh` hoặc `bash script.sh` | `./script.ps1` | Phụ thuộc quyền, interpreter và chính sách chạy script. |

**Lưu ý phiên bản:** toán tử điều kiện `&&` và `||` có trong PowerShell 7+, nhưng **không có trong Windows PowerShell 5.1**. Không sao chép nguyên chuỗi lệnh Bash sang môi trường PowerShell mà chưa xem cú pháp, phiên bản và chương trình được gọi.

## 6. Thứ tự học khuyến nghị: đi từ dữ liệu đầu vào đến script đáng tin cậy

Thứ tự dưới đây là một **đồ thị phụ thuộc kiến thức**: học đủ một lớp mới tiếp tục lớp cần đến nó. Bài tập ở cột cuối đóng vai trò “cổng” tự đánh giá.

| Chặng | Kiến thức ưu tiên | Cần biết từ chặng trước | Hoàn thành khi bạn có thể… |
|---|---|---|---|
| **0. Định vị công cụ** | Terminal, shell, prompt, CLI, trợ giúp | Không có | Cho biết đang dùng Bash hay PowerShell và mở được trợ giúp của lệnh. |
| **1. Di chuyển an toàn** | CWD, home, root, đường dẫn tuyệt đối/tương đối, liệt kê file | 0 | Từ một thư mục, vào thư mục con, trở ra thư mục cha, xác nhận vị trí. |
| **2. Hiểu cú pháp** | Lệnh, option, argument, quoting, escaping, wildcard | 1 | Chạy lệnh với tên file có dấu cách; phân biệt dấu nháy đơn và kép. |
| **3. Quản lý môi trường** | Shell variable, environment variable, PATH, command resolution | 0–2 | Đọc/gán một biến môi trường trong phiên và giải thích vì sao tên chương trình có thể không tìm thấy. |
| **4. Kiểm soát đầu vào/đầu ra** | stdin, stdout, stderr, redirect, pipeline, lọc dữ liệu | 1–3 | Lưu kết quả vào file, lọc kết quả, hiểu khi nào cần giữ stderr riêng. |
| **5. Xử lý thành công/thất bại** | Exit code, nhánh điều kiện, lỗi của cmdlet/native command | 2–4 | Kiểm tra trạng thái ngay sau lệnh và phân biệt thất bại với đầu ra rỗng. |
| **6. Viết script nhỏ** | Biến, tham số, điều kiện, lặp, mã thoát, chạy script | 1–5 | Viết script nhận input và trả kết quả có thể kiểm chứng nhiều lần. |
| **7. Theo dõi tiến trình** | Process, PID, foreground/background, tín hiệu hoặc job | 5–6 | Xem một tiến trình, hiểu cơ chế dừng/chờ phù hợp mà không ảnh hưởng tiến trình không liên quan. |
| **8. Cấu hình và tự động hóa bền vững** | Profile, thay đổi PATH, xử lý lỗi, logging, portability | 0–7 | Thiết kế script rõ yêu cầu môi trường, có kiểm tra lỗi và an toàn khi chạy lại. |

### Tại sao cần thứ tự này?

- **Đường dẫn trước quoting:** nếu chưa hiểu đối số đường dẫn, bạn dễ tưởng tên file có dấu cách là hai đối số.
- **Quoting trước biến:** biến có thể chứa khoảng trắng hoặc ký tự đặc biệt; dùng sai quoting sẽ làm thay đổi cách lệnh nhận input.
- **PATH trước script phức tạp:** script có thể chạy ở terminal nhưng hỏng trong tác vụ tự động vì môi trường tra cứu chương trình khác.
- **Pipeline trước mã thoát:** pipeline tạo kết quả có vẻ đúng dù một bước lỗi. Với Bash, trạng thái pipeline mặc định thường lấy từ lệnh cuối; `set -o pipefail` có thể thay đổi cách tính trạng thái.
- **Mã thoát trước tự động hóa:** nếu không định nghĩa khi nào là thành công, script rất khó được gọi đáng tin cậy từ script khác hoặc CI.
- **Tiến trình và profile sau nền tảng:** thao tác với tiến trình và cấu hình môi trường có phạm vi ảnh hưởng lớn hơn thao tác đọc file cơ bản.

Lộ trình là khuyến nghị học tập, không phải tuyên bố rằng mọi shell đều cung cấp cùng một tính năng hoặc cùng cách cấu hình.

## 7. Phòng thực hành nhập môn có đối chiếu

**Chuẩn bị:** mở một thư mục làm việc mà bạn được phép tạo file và chắc chắn không có thư mục con tên `shell-basics-lab`. Chạy **một** trong hai nhánh theo shell thực tế. Bài tập tạo đúng một thư mục và một file mẫu; không cần quyền quản trị.

### 7.1. Nhánh Bash

~~~bash
# 1. Tạo thư mục thực hành và di chuyển vào đó.
mkdir shell-basics-lab
cd shell-basics-lab
pwd

# 2. Tạo file nhỏ có hai dòng.
printf 'alpha\nbeta\n' > samples.txt

# 3. Đọc file và tìm dòng chứa "beta".
cat samples.txt
grep -n 'beta' samples.txt

# 4. Kiểm tra trạng thái tìm kiếm ngay sau khi gọi lệnh.
grep -q 'beta' samples.txt
match_code=$?
printf 'grep exit code = %s\n' "$match_code"

# 5. Dùng pipeline và lưu kết quả ra file khác.
cat samples.txt | grep 'alpha' > selected.txt
cat selected.txt

# 6. Xem PATH, tra cứu công cụ và quay lại thư mục cha.
printf 'PATH = %s\n' "$PATH"
command -v grep
cd ..
~~~

Giải thích:

- `cd shell-basics-lab` thay đổi CWD, vì vậy `samples.txt` trỏ tới file trong thư mục này.
- `printf` sinh dữ liệu mẫu, `>` ghi stdout vào file; chỉ dùng trên file lab bạn chủ động tạo.
- `grep -q` không cần in dòng khớp, nên **mã thoát** là thông tin cần lấy.
- Pipeline minh họa dữ liệu text chảy qua hai chương trình. Với tác vụ thực tế, có thể rút ngắn bằng cách gọi trực tiếp `grep 'alpha' samples.txt`.

### 7.2. Nhánh PowerShell

~~~powershell
# 1. Tạo thư mục thực hành và di chuyển vào đó.
New-Item -ItemType Directory -Path './shell-basics-lab'
Set-Location './shell-basics-lab'
Get-Location

# 2. Tạo file nhỏ có hai dòng.
@('alpha', 'beta') | Set-Content -LiteralPath './samples.txt'

# 3. Đọc file, tìm dòng chứa "beta".
Get-Content -LiteralPath './samples.txt'
Select-String -LiteralPath './samples.txt' -Pattern 'beta'

# 4. Lưu điều kiện khớp thành kết quả Boolean tường minh.
$found = [bool](Select-String -LiteralPath './samples.txt' -Pattern 'beta' -Quiet)
Write-Output "found beta = $found"

# 5. Lọc các dòng bằng pipeline đối tượng.
Get-Content -LiteralPath './samples.txt' |
    Where-Object { $_ -eq 'alpha' } |
    Set-Content -LiteralPath './selected.txt'
Get-Content -LiteralPath './selected.txt'

# 6. Xem PATH, tìm lệnh có sẵn và quay lại thư mục cha.
$env:PATH
Get-Command Get-Content
Set-Location ..
~~~

Giải thích:

- `New-Item` tạo thư mục; `Set-Location` đổi vị trí hiện tại.
- `Set-Content` ghi dữ liệu ra file; `Where-Object` nhận từng chuỗi đầu ra từ `Get-Content` rồi lọc theo điều kiện.
- `Select-String -Quiet` trả kết quả logic về việc có dòng khớp, phù hợp hơn với nhu cầu “tìm thấy hay không” so với suy đoán qua `$?`.
- `Get-Command Get-Content` cho biết đây là lệnh PowerShell, không phải một chương trình cần tìm trong PATH.

**Kết quả dự kiến của cả hai nhánh:** file `samples.txt` có hai dòng `alpha` và `beta`; file `selected.txt` chứa `alpha`; phép tìm kiếm `beta` cho kết quả tìm thấy. Đường dẫn hiện ra và nội dung PATH khác nhau theo máy.

### 7.3. Thử nghiệm có chủ đích: dấu cách trong tên file

Trong thư mục lab, tạo một bản sao với tên có dấu cách và đọc nó bằng đường dẫn được quote.

~~~bash
# Bash (thực hiện khi đang ở bên trong shell-basics-lab)
cp samples.txt "sample with spaces.txt"
cat "sample with spaces.txt"
~~~

~~~powershell
# PowerShell (thực hiện khi đang ở bên trong shell-basics-lab)
Copy-Item -LiteralPath './samples.txt' -Destination './sample with spaces.txt'
Get-Content -LiteralPath './sample with spaces.txt'
~~~

Sau đó thử giải thích vì sao chuỗi không được quote có thể bị phân tích thành nhiều đối số trong Bash, và vì sao `-LiteralPath` giúp tránh cách diễn giải wildcard trong PowerShell.

## 8. Các chỗ rất dễ học sai

### 8.1. “Terminal là Bash”

Terminal chỉ là ứng dụng giao diện; shell bên trong có thể khác. Trong một dự án có người dùng Linux/Bash và Windows/PowerShell, tài liệu thao tác phải nói rõ shell áp dụng.

### 8.2. “Lệnh cùng tên nghĩa là giống nhau”

`ls` trong PowerShell trên Windows thường là alias của `Get-ChildItem`; tham số và kết quả của cmdlet không giống chương trình `ls` của Unix. Khi dạy hoặc viết script PowerShell, ưu tiên tên cmdlet đầy đủ để giảm mơ hồ.

### 8.3. “Đưa vào pipe là chuyển đúng phần text nhìn thấy”

Trong Bash, pipeline thông thường nối luồng byte giữa các tiến trình. Trong PowerShell, `Get-Process` đưa **đối tượng** sang `Where-Object`, dù terminal đang hiển thị nó thành bảng. Sự khác biệt ảnh hưởng cách lọc, chọn thuộc tính và format dữ liệu.

### 8.4. “Biến gán trong shell sẽ xuất hiện ở mọi nơi”

Biến thường, biến môi trường và cấu hình profile khác nhau về **phạm vi**. Ví dụ trong Bash:

~~~bash
local_note=hello
export APP_MODE=development
~~~

`local_note` là shell variable (nếu không được export), còn `APP_MODE` được đưa vào môi trường cho chương trình con khởi chạy từ phiên shell đó. Trong PowerShell:

~~~powershell
$localNote = 'hello'
$env:APP_MODE = 'development'
~~~

Các gán này thường chỉ ảnh hưởng phiên hiện tại và các tiến trình con phù hợp; chúng không tự cập nhật cấu hình hệ thống hoặc một terminal khác đã mở.

### 8.5. “Sửa PATH là cách chữa mọi lỗi command not found”

Trước tiên xác định: tên công cụ đúng chưa, công cụ có được cài chưa, lệnh được phân giải thành gì, chương trình có quyền chạy không, shell đang dùng phiên nào. Chỉ thay PATH khi biết chính xác thư mục chứa chương trình, tác động và thứ tự ưu tiên. Đưa một thư mục không đáng tin lên đầu PATH có thể khiến lệnh bị thay thế bằng chương trình khác cùng tên.

### 8.6. “Lệnh có đầu ra nghĩa là thành công”

Một chương trình có thể ghi cả dữ liệu thường lẫn lỗi; mã thoát phải được kiểm tra riêng. Trong Bash, `$?` đổi sau mỗi lệnh. Trong PowerShell, `$?` biểu diễn Boolean cho lệnh cuối; chương trình native thường dùng `$LASTEXITCODE`. Với PowerShell cmdlet, lỗi không kết thúc (non-terminating error) có thể cần `-ErrorAction Stop` nếu muốn xử lý bằng `try/catch`.

### 8.7. “Lệnh xóa hoặc chuyển hướng luôn an toàn khi chạy lại”

`>` có thể ghi đè file; thao tác xóa đệ quy có thể ảnh hưởng cả cây thư mục. Trước khi chạy lệnh thay đổi dữ liệu: xem CWD, in ra đường dẫn đích, bắt đầu trên file mẫu, và xác nhận mình đang ở đúng thư mục. Không ghép input không đáng tin vào `eval` (Bash) hoặc `Invoke-Expression` (PowerShell), vì nội dung có thể bị diễn giải như mã lệnh.

## 9. Khi nào nên chuyển sang viết script?

Khi một chuỗi thao tác có **đầu vào xác định**, **điều kiện thành công xác định**, phải lặp lại nhiều lần hoặc cần người khác kiểm tra, hãy chuyển từ gõ tay sang script. Một script cơ bản có trách nhiệm:

1. Biết mình yêu cầu shell và chương trình nào.
2. Nhận tham số hoặc biến môi trường một cách rõ ràng; không giả định CWD của người gọi.
3. Quote đúng đường dẫn và dữ liệu do người dùng nhập.
4. Tách đầu ra mong đợi và thông tin lỗi đủ để chẩn đoán.
5. Kiểm tra trường hợp file không tồn tại, lệnh thất bại hoặc dữ liệu không khớp.
6. Kết thúc với mã trạng thái phù hợp; tránh tạo kết quả thành công giả.

Một ví dụ Bash ngắn để minh họa hợp đồng đầu vào/đầu ra:

~~~bash
#!/usr/bin/env bash
# Chạy bằng: bash check-file.sh /duong/dan/toi/file

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE\n' "$0" >&2
    exit 2
fi

if [ ! -f "$1" ]; then
    printf 'Not a regular file: %s\n' "$1" >&2
    exit 1
fi

printf 'File is present: %s\n' "$1"
exit 0
~~~

Ví dụ PowerShell cùng ý định:

~~~powershell
# Chạy bằng: ./check-file.ps1 -FilePath './samples.txt'
param(
    [Parameter(Mandatory = $true)]
    [string]$FilePath
)

if (-not (Test-Path -LiteralPath $FilePath -PathType Leaf)) {
    [Console]::Error.WriteLine("Not a regular file: $FilePath")
    exit 1
}

Write-Output "File is present: $FilePath"
exit 0
~~~

Đây là ví dụ định hướng chứ chưa phải bộ công cụ hoàn chỉnh: khả năng chạy script phụ thuộc shell, quyền và chính sách môi trường; khi tự động hóa thực tế còn phải xử lý ngoại lệ, dữ liệu không tin cậy và chi tiết hệ điều hành. Dòng `#!/usr/bin/env bash` phù hợp với nhiều môi trường Unix có `env`, nhưng không phải bảo đảm mọi máy đều có Bash.

## 10. Bài tự kiểm tra và tiêu chí chuyển bài

Hãy tự trả lời, tốt nhất bằng một câu giải thích hoặc lệnh chạy thử trên thư mục lab:

1. Terminal và shell khác nhau ở điểm nào? Nêu một terminal có thể chạy hai shell khác nhau.
2. Nếu đang ở thư mục `project/src`, `../README.md` trỏ về đâu?
3. Tại sao tên file `log app.txt` phải được bảo vệ bằng quoting?
4. Biến môi trường khác shell variable ở khía cạnh truyền cho tiến trình con như thế nào?
5. PATH dùng để làm gì? Khi tên một chương trình không tìm thấy, bạn kiểm tra những gì trước khi sửa PATH?
6. stdout và stderr khác nhau ở mục đích nào? `>` có làm tất cả lỗi biến mất khỏi terminal không?
7. Lệnh trước trong pipeline bị lỗi thì có thể xảy ra chuyện gì nếu chỉ nhìn kết quả bước cuối?
8. Trong Bash, `$?` có dạng gì? Trong PowerShell, khi nào phải dùng `$LASTEXITCODE`?
9. PowerShell pipeline truyền gì giữa các cmdlet? Điều đó ảnh hưởng việc lọc tiến trình ra sao?
10. Khi nào một thao tác gõ tay nên trở thành script? Script cần tín hiệu thành công/thất bại thế nào?

**Tự chấm mức sẵn sàng:** bạn có thể chuyển sang bài thực hành sâu hơn khi tự tạo được thư mục lab, dùng đường dẫn tương đối, xử lý tên file có khoảng trắng, lọc và lưu kết quả, đồng thời giải thích được cách kiểm tra thành công/thất bại của shell mình đang dùng. Nếu một bước chưa rõ, quay lại đúng chặng trong bảng lộ trình thay vì ghi nhớ máy móc các lệnh.

## 11. Bảng ghi nhớ một trang

| Nếu bạn đang hỏi… | Hãy nghĩ đến… |
|---|---|
| “Tôi đang gõ lệnh ở đâu?” | Terminal, shell, prompt và CWD. |
| “Shell truyền gì cho lệnh?” | Parsing, argument, quoting và expansion. |
| “Vì sao lệnh không tìm thấy?” | Tên lệnh, command resolution, quyền thực thi và PATH. |
| “Vì sao script chạy trên máy này nhưng lỗi ở máy khác?” | Shell, phiên bản, đường dẫn, environment, chương trình phụ thuộc và quyền. |
| “Dữ liệu đang đi đâu?” | stdin, stdout, stderr, pipe, redirect và kiểu dữ liệu pipeline. |
| “Lệnh thật sự có thành công?” | Exit code, cơ chế báo lỗi, điều kiện khớp dữ liệu. |
| “Tôi có thể tự động hóa an toàn chưa?” | Script có input, output, kiểm tra lỗi, trạng thái kết thúc và giới hạn tác động rõ ràng. |

**Bước kế tiếp phù hợp:** học thao tác đường dẫn và hệ thống tệp, luyện quoting với dữ liệu có dấu cách/ký tự đặc biệt, rồi tiếp tục sang môi trường và PATH. Khi đã kiểm soát được luồng dữ liệu và mã thoát, mới nối các lệnh thành script tự động hóa. Đây là nền tảng để vận hành Bash và PowerShell có thể dự đoán, kiểm tra và sửa lỗi.
