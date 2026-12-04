# Phân biệt shell, kernel, terminal và trình giả lập terminal

Khi mở một cửa sổ dòng lệnh, gõ `ls`, `dir`, `git status` hoặc chạy một script, ta thường nói chung là “đang dùng terminal”. Trên thực tế, thao tác này có thể liên quan đến bốn thành phần khác nhau: **kernel**, **shell**, **terminal** và **trình giả lập terminal** (*terminal emulator*). Hiểu đúng ranh giới giữa chúng giúp chọn lệnh phù hợp với Bash hoặc PowerShell, xác định chương trình nào đang xử lý đầu vào, giải thích luồng dữ liệu vào/ra và khắc phục lỗi khi chạy lệnh trên máy cục bộ, máy chủ hoặc môi trường tự động hóa.

## 1. Bức tranh tổng thể

| Thành phần | Vai trò chính | Ví dụ | Không nên nhầm với |
| --- | --- | --- | --- |
| **Kernel (nhân hệ điều hành)** | Quản lý tiến trình, bộ nhớ, quyền truy cập, thiết bị, hệ thống tệp và cung cấp các giao diện hệ thống cho chương trình | Linux kernel, XNU của macOS, Windows NT kernel | Shell hay cửa sổ nhập lệnh |
| **Shell (trình thông dịch lệnh)** | Nhận cú pháp lệnh, phân tích toán tử, biến, quoting, redirection, pipeline; thực thi lệnh nội bộ hoặc khởi chạy chương trình | Bash, Zsh, Fish, PowerShell, `cmd.exe` | Kernel hay ứng dụng hiển thị terminal |
| **Terminal (đầu cuối/phiên giao tiếp)** | Giao diện nhập và xuất ký tự giữa người dùng với chương trình tương tác; trong hệ Unix thường gắn với TTY hoặc PTY | Terminal vật lý trước đây, Linux virtual console `/dev/tty1`, phiên `/dev/pts/3` | Một ngôn ngữ shell cụ thể |
| **Terminal emulator (trình giả lập terminal)** | Ứng dụng mô phỏng hành vi terminal trên giao diện hiện đại, nhận phím, hiển thị ký tự, màu sắc và kết quả | GNOME Terminal, Konsole, iTerm2, Terminal.app, Windows Terminal, xterm | Shell đang chạy bên trong ứng dụng |

Một mô hình điển hình khi mở cửa sổ terminal đồ họa trên Linux/macOS là:

```text
Người dùng
  │ bàn phím / màn hình
  ▼
Terminal emulator (cửa sổ, tab, phông chữ, hiển thị)
  │ dữ liệu nhập/xuất qua PTY
  ▼
Shell (Bash, Zsh, Fish, ...)
  ├── Tự xử lý lệnh nội bộ, ví dụ: cd
  └── Khởi chạy chương trình, ví dụ: ls, git, python
           │
           ▼
Kernel (tiến trình, tệp, bộ nhớ, I/O, quyền, thiết bị)
  │
  ▼
Tài nguyên hệ thống
```

**Lưu ý quan trọng:** sơ đồ biểu diễn các thành phần tham gia phiên làm việc, không có nghĩa mọi lời gọi hệ thống phải đi qua shell. Sau khi được khởi chạy, `git`, `python` hoặc một chương trình khác làm việc với kernel thông qua các API và lời gọi hệ thống của chính nó. Shell và terminal emulator cũng là các chương trình sử dụng dịch vụ của kernel.

Trong ngữ cảnh Windows hiện đại, Windows Terminal giao tiếp với ứng dụng console thông qua hạ tầng console/ConPTY; thành phần bên trong có thể là PowerShell, Command Prompt hoặc một shell Linux chạy trong WSL. Cơ chế kết nối khác Unix, nhưng **ranh giới trách nhiệm** giữa ứng dụng terminal, shell và kernel vẫn hữu ích.

## 2. Kernel: lớp quản lý tài nguyên và thực thi đặc quyền

**Kernel** là phần lõi của hệ điều hành, hoạt động với mức đặc quyền cao để quản lý tài nguyên. Các chương trình thông thường, gồm shell, chủ yếu chạy trong *user space* (không gian người dùng) và yêu cầu kernel thực hiện các thao tác cần thiết qua *system call* (lời gọi hệ thống) hoặc các API hệ điều hành.

Một số trách nhiệm của kernel:

- **Tiến trình và luồng:** tạo, lên lịch chạy, tạm dừng và kết thúc tiến trình; cung cấp cơ chế chờ, tín hiệu hoặc sự kiện.
- **Bộ nhớ:** cấp phát và ánh xạ bộ nhớ ảo, bảo vệ không gian địa chỉ giữa các tiến trình.
- **Tệp và I/O:** thực hiện đọc/ghi, truy cập thiết bị, hệ thống tệp, pipe và các giao diện mạng.
- **Quyền và cách ly:** kiểm soát thao tác theo danh tính tiến trình, quyền, chính sách và cơ chế bảo vệ của hệ điều hành.

Ví dụ, khi dùng Bash chạy `cat report.txt`, Bash phân tích dòng lệnh và khởi chạy chương trình `cat`; sau đó `cat` yêu cầu hệ điều hành mở và đọc tệp. Kernel kiểm tra quyền truy cập và thực hiện I/O. **Kernel không đọc cú pháp Bash để hiểu `cat report.txt`; shell thực hiện phần thông dịch cú pháp đó.**

Linux, macOS và Windows sử dụng các kiến trúc kernel khác nhau. Vì vậy, cùng một ứng dụng terminal hoặc cùng ý tưởng “mở shell” không có nghĩa mọi hệ thống có chung kernel hay cùng tập lời gọi hệ thống.

## 3. Shell: nơi hiểu cú pháp và điều phối lệnh

**Shell** là chương trình cung cấp giao diện điều khiển, đặc biệt là giao diện dòng lệnh. Shell tương tác thường hiển thị *prompt*, nhận một dòng lệnh, phân tích và thực thi nó. Shell cũng có thể chạy không tương tác để xử lý script hoặc một lệnh được truyền từ chương trình khác.

Shell thường chịu trách nhiệm:

1. Đọc đầu vào và nhận diện cú pháp của ngôn ngữ shell.
2. Xử lý trích dẫn (*quoting*), biến, biểu thức mở rộng, toán tử điều kiện và cấu trúc điều khiển.
3. Chạy **lệnh nội bộ** (*built-in*) như `cd` trong Bash, hoặc gọi các lệnh/chương trình khác.
4. Thiết lập chuyển hướng luồng vào/ra, pipeline và chờ hoặc theo dõi tiến trình con.
5. Cung cấp môi trường cho các script, hàm, alias và một số cơ chế quản lý công việc.

Ví dụ trong Bash:

```bash
name='Lan'
printf 'Xin chào, %s\n' "$name"
cd /tmp
printf '%s\n' *.txt > danh-sach.txt
```

Ở đây Bash hiểu cú pháp `name=...`, cách tham chiếu `"$name"`, mẫu `*.txt` và toán tử `>`; kernel không tự diễn giải những biểu thức này. `cd` phải thay đổi thư mục làm việc của chính shell nên thường là lệnh nội bộ. Trong khi đó, một chương trình như `git` thông thường được shell khởi chạy thành tiến trình riêng.

Các họ shell khác nhau có cú pháp và khả năng khác nhau:

| Shell | Môi trường phổ biến | Điểm cần nhớ |
| --- | --- | --- |
| **Bash** | Linux, máy chủ Unix, script hệ thống | Cú pháp shell kiểu POSIX mở rộng; pipeline chủ yếu truyền luồng byte |
| **Zsh** | macOS và môi trường Unix | Giao diện tương tác mạnh; có những khác biệt cú pháp so với Bash |
| **Fish** | Unix/Linux/macOS | Tập trung vào trải nghiệm tương tác; cú pháp script khác Bash/POSIX |
| **PowerShell** (`pwsh`, `powershell.exe`) | Windows, Linux, macOS tùy bản cài | Có ngôn ngữ riêng; pipeline giữa cmdlet chủ yếu truyền **đối tượng** |
| **Command Prompt** (`cmd.exe`) | Windows | Dùng cú pháp batch/cmd như `%PATH%`, `dir`, `if`; khác PowerShell |

Ví dụ, hai đoạn dưới đây cùng muốn hiển thị biến môi trường `PATH` nhưng thuộc **hai ngôn ngữ shell khác nhau**:

```bash
# Bash / Zsh
printf '%s\n' "$PATH"
```

```powershell
# PowerShell
$env:Path
```

Đổi từ GNOME Terminal sang một terminal emulator khác **không tự động đổi cú pháp** nếu vẫn chạy Bash. Ngược lại, mở PowerShell và Bash trong hai tab của cùng Windows Terminal sẽ cho cú pháp và cách hoạt động pipeline khác nhau. Đó là khác biệt của shell, không phải khác biệt về giao diện cửa sổ.

> Từ *shell* đôi khi cũng chỉ “desktop shell” trong giao diện đồ họa. Trong bài này, *shell* luôn được hiểu là trình thông dịch lệnh phục vụ làm việc qua dòng lệnh.

## 4. Terminal: khái niệm đầu cuối, TTY và phiên tương tác

Ban đầu, **terminal** là một thiết bị vật lý có bàn phím và màn hình hoặc máy in, giao tiếp với máy tính trung tâm. Ngày nay, từ này có thể chỉ cửa sổ terminal, một thiết bị đầu cuối logic hoặc cả phiên làm việc dòng lệnh. Những nghĩa này gần nhau nhưng không đồng nhất.

Trên các hệ Unix, **TTY** là mô hình thiết bị đầu cuối mà hệ điều hành cung cấp cho chương trình. Hai dạng hay gặp:

- **Virtual console:** màn hình console ảo do hệ điều hành quản lý, chẳng hạn `/dev/tty1` trên Linux. Có thể sử dụng mà không mở ứng dụng terminal đồ họa.
- **Pseudo-terminal (PTY):** cặp đầu cuối logic cho chương trình giao tiếp như với terminal thật. Khi mở một cửa sổ terminal đồ họa, shell thường kết nối với phía *slave* của PTY, còn terminal emulator giao tiếp qua phía *master*. Đường dẫn được trả về cho phiên có thể là `/dev/pts/3`.

Trên Linux/macOS, có thể kiểm tra phiên terminal bằng lệnh:

```bash
tty
```

Một kết quả ví dụ là `/dev/pts/3`. Nếu chương trình không có terminal điều khiển, chẳng hạn chạy trong một số tác vụ nền, kết quả có thể là `not a tty`. **Đường dẫn TTY xác định giao diện đầu cuối**, không xác định tên Bash/Zsh hay tên ứng dụng đang vẽ cửa sổ.

Thiết bị terminal còn liên quan đến hành vi tương tác như nhập từng ký tự, xử lý một số phím điều khiển, kích thước hàng/cột và nhóm tiến trình ở tiền cảnh. Trên Unix, với cấu hình TTY thông thường, `Ctrl+C` được xử lý qua cơ chế terminal và tạo tín hiệu `SIGINT` gửi đến nhóm tiến trình ở tiền cảnh; đây không đơn giản là nút “kill” do Bash hay cửa sổ terminal tự thực hiện. Trong chế độ raw hoặc chương trình toàn màn hình, ứng dụng có thể xử lý phím theo cách khác.

## 5. Terminal emulator: ứng dụng giao diện mà ta mở lên

**Terminal emulator** là chương trình hiện đại tái tạo chức năng của một terminal. Nó thường thực hiện các công việc như:

- Nhận phím gõ, dán văn bản và chuyển dữ liệu đầu vào đến chương trình đang kết nối.
- Nhận dữ liệu đầu ra và hiển thị chữ, màu, vị trí con trỏ, cuộn màn hình theo các quy ước terminal như ANSI/VT.
- Quản lý cửa sổ, tab, khung chia, font chữ, bảng màu, phím tắt và lịch sử cuộn.
- Khởi chạy shell hoặc chương trình đã cấu hình khi một phiên mới bắt đầu.

Ví dụ: **Windows Terminal** là terminal emulator; **PowerShell** là shell chạy trong một tab của Windows Terminal. **Terminal.app** trên macOS là terminal emulator; shell mặc định của một tài khoản macOS có thể là Zsh. **GNOME Terminal** trên Linux có thể mở Bash, Zsh hoặc một chương trình tương tác khác tùy cấu hình.

Ứng dụng terminal không cần tự hiểu cú pháp `for`, `|`, `>` hoặc `$env:Path`: shell hoặc chương trình đang chạy mới quyết định ý nghĩa của nội dung được nhập. Terminal emulator cũng không phải kernel. Khi gặp lỗi như `command not found`, `The term ... is not recognized`, hoặc cú pháp `|` không đúng kỳ vọng, trước tiên hãy kiểm tra **shell hiện tại** và lệnh đang dùng.

Một terminal emulator có thể trực tiếp khởi chạy một chương trình tương tác không phải shell, chẳng hạn trình thông dịch Python. Ngược lại, shell vẫn có thể chạy từ tác vụ định kỳ, script CI/CD hay một tiến trình khác mà **không có cửa sổ terminal**.

## 6. Luồng thực tế khi chạy một lệnh

Giả sử người dùng đang mở terminal đồ họa trên Linux, shell là Bash, rồi gõ:

```bash
ls -l > files.txt
```

Diễn tiến có thể được mô tả như sau:

1. **Terminal emulator** nhận phím gõ và truyền dữ liệu cho phiên đầu cuối (PTY).
2. **Bash** nhận dòng lệnh, phân tích `ls`, tùy chọn `-l` và toán tử chuyển hướng `>`.
3. **Bash** chuẩn bị đầu ra chuẩn của lệnh trỏ đến `files.txt` và khởi chạy chương trình `ls`. Trên Unix, việc tạo tiến trình và chuyển hướng dựa trên các cơ chế do kernel cung cấp.
4. **`ls`** yêu cầu hệ điều hành đọc thông tin thư mục và ghi kết quả ra đầu ra chuẩn. **Kernel** thực hiện các thao tác với tệp, thiết bị và tiến trình theo quyền hiện có.
5. Do đã chuyển hướng đầu ra, nội dung danh sách nằm trong **`files.txt`**, không nhất thiết xuất hiện trong cửa sổ terminal. Bash tiếp tục hiển thị prompt khi lệnh kết thúc.

Ví dụ này cho thấy **nơi nhận lệnh** (terminal/PTY), **nơi hiểu cú pháp** (Bash), **chương trình thực hiện yêu cầu** (`ls`) và **nơi quản lý tài nguyên** (kernel) là những vai trò riêng.

Nếu thay lệnh bằng `ls -l | grep '\.txt$'`, Bash tổ chức pipeline, kernel cung cấp cơ chế pipe để dữ liệu từ một tiến trình đi sang tiến trình khác; terminal emulator chủ yếu hiển thị kết quả cuối. Trên PowerShell, toán tử `|` cũng do shell xử lý nhưng pipeline giữa các cmdlet có thể truyền đối tượng thay vì dòng văn bản, vì vậy không thể suy rằng mọi shell sẽ ứng xử giống Bash.

### Đường đi của luồng vào và luồng ra

Trong các chương trình dòng lệnh, ba luồng chuẩn thường được gọi là **stdin** (đầu vào chuẩn), **stdout** (đầu ra chuẩn) và **stderr** (đầu ra lỗi chuẩn). Khi chạy tương tác, những luồng này thường gắn với một terminal; khi chạy script, chúng có thể nối với tệp, pipe hoặc môi trường chạy tự động.

```text
Bàn phím ──> Terminal emulator ──> PTY ──> stdin của shell/chương trình
Màn hình <── Terminal emulator <── PTY <── stdout/stderr của chương trình

Sau chuyển hướng stdout:
                       stdout ──> files.txt (qua kernel)
                       stderr ──> PTY (nếu chưa chuyển hướng stderr)
```

Việc một chương trình không hiện kết quả trên màn hình không nhất thiết có nghĩa terminal bị lỗi; có thể chương trình đã chuyển đầu ra sang tệp hoặc tiến trình khác.

## 7. Các tình huống dễ nhầm

| Tình huống | Thành phần chính cần nhận diện | Cách hiểu đúng |
| --- | --- | --- |
| Mở **Windows Terminal**, chọn profile **PowerShell** | Terminal emulator + shell | Windows Terminal cung cấp giao diện; PowerShell hiểu lệnh |
| Mở tab **Command Prompt** trong Windows Terminal | Vẫn một terminal emulator, shell khác | Cú pháp `%VAR%` và nhiều lệnh batch thuộc `cmd.exe` |
| Mở **Terminal.app** và chạy Zsh | Terminal emulator + shell | Terminal.app hiển thị; Zsh xử lý cú pháp |
| Mở **terminal tích hợp trong VS Code** | Giao diện terminal tích hợp + shell được chọn | Không phải một ngôn ngữ shell mới |
| Dùng **SSH** vào máy Linux từ laptop | Terminal cục bộ, kết nối SSH, shell trên máy xa | Lệnh thường chạy trên máy xa; kernel xử lý lệnh là kernel của máy xa |
| Chạy `bash script.sh` từ CI | Shell chạy không tương tác | Không cần cửa sổ terminal để script hoạt động |
| Dùng Bash trong **WSL 2** trên Windows | Terminal Windows + shell Linux + môi trường WSL 2 | Lệnh Linux chạy qua kernel Linux của WSL 2, khác kernel Windows NT của máy chủ |
| Chạy Bash trong một container Linux | Shell trong container và kernel Linux của host | Container thông thường chia sẻ kernel với host; shell có thể khác shell của host |

Với SSH, chương trình `ssh` trên máy cục bộ truyền dữ liệu qua mạng. Nếu phía máy chủ cấp phát một PTY, shell tương tác chạy ở phía **máy chủ**. Đây là lý do `uname`, `pwd`, hệ thống tệp, quyền và đường dẫn nhìn thấy sau khi đăng nhập có thể khác hoàn toàn laptop đang hiển thị cửa sổ terminal.

## 8. Cách kiểm tra mình thực sự đang dùng thành phần nào

### Trên Linux/macOS với Bash hoặc shell tương tự

```bash
# Tên shell được dùng để thực thi phiên này (mang tính chỉ dẫn)
printf 'Shell invocation: %s\n' "$0"

# Shell mặc định được khai báo cho tài khoản; có thể khác shell đang chạy
printf 'Configured shell: %s\n' "$SHELL"

# Thông tin tiến trình shell hiện tại trong Bash
ps -p "$$" -o pid=,comm=

# Thiết bị terminal điều khiển, nếu có
tty

# Tên họ kernel/hệ điều hành: thường là Linux hoặc Darwin
uname -s
```

Đây là các tín hiệu khác nhau: `$SHELL` thường lưu đường dẫn shell mặc định của tài khoản, **không bảo đảm** chính là shell đang thực thi; `$0` cho biết cách shell được gọi, đôi khi là tên script; `tty` cho biết thiết bị đầu cuối; `uname -s` cho biết tên hệ thống/kernel, không phải shell. Đoạn dùng `$$` dành cho Bash và một số shell Unix, không nên sao chép nguyên xi sang Fish hoặc PowerShell.

### Trên Windows với PowerShell

```powershell
# Phiên bản PowerShell hiện tại
$PSVersionTable.PSVersion

# Tiến trình đang chạy PowerShell
Get-Process -Id $PID | Select-Object Id, ProcessName

# Thông tin hệ điều hành Windows
(Get-CimInstance Win32_OperatingSystem).Caption

# Gợi ý phiên có liên quan đến Windows Terminal (nếu có)
$env:WT_SESSION
```

`$PID` là ID của tiến trình PowerShell đang thực thi. Biến môi trường `WT_SESSION` thường có mặt trong phiên Windows Terminal, nhưng **không phải phép thử xác thực tuyệt đối**: biến có thể bị kế thừa, bị xóa hoặc không tồn tại khi dùng emulator khác. Tương tự, `$Host.Name` là thông tin *PowerShell host* và không luôn cho biết chính xác tên ứng dụng terminal emulator. Lệnh `Get-CimInstance` ở trên dành cho Windows; PowerShell trên Linux/macOS cần cách truy vấn hệ điều hành phù hợp khác.

Nếu chuyển sang `cmd.exe`, cú pháp lại thay đổi:

```bat
ver
echo %PATH%
```

`ver` hiển thị thông tin phiên bản Windows; `%PATH%` là cách Command Prompt tham chiếu biến môi trường. Đường dẫn trong `%COMSPEC%` thường chỉ command processor mặc định, **không phải bằng chứng chắc chắn** về shell đang chạy lúc kiểm tra.

## 9. Chọn đúng thành phần khi xử lý sự cố

Khi một thao tác dòng lệnh không như mong đợi, hãy xác định vấn đề nằm ở lớp nào:

| Triệu chứng | Ưu tiên kiểm tra | Ví dụ hướng xử lý |
| --- | --- | --- |
| `command not found` hoặc `... is not recognized` | Shell, `PATH`, tên lệnh, môi trường cài đặt | Xác nhận đúng shell, chương trình đã cài và có trong `PATH` |
| Câu lệnh Bash báo lỗi khi dán vào PowerShell | Cú pháp shell | Viết lại theo cú pháp PowerShell hoặc mở Bash phù hợp |
| Phím mũi tên, màu sắc, con trỏ hoặc ký tự Unicode hiển thị sai | Terminal emulator, thiết lập terminal, encoding/locale | Kiểm tra emulator, font hỗ trợ, `$TERM` (Unix) và cấu hình mã hóa |
| Không thấy kết quả dù lệnh chạy thành công | Redirection, pipe, stdout/stderr | Kiểm tra `>`, `2>`, cách ghép pipeline và nơi ghi đầu ra |
| `Permission denied` hoặc `Access is denied` | Quyền tiến trình, quyền tệp, chính sách hệ điều hành | Kiểm tra người dùng, quyền tài nguyên và chính sách liên quan |
| Lệnh bị chặn, treo, bị dừng khi nhận tín hiệu | Tiến trình, điều khiển job, cơ chế TTY và kernel | Kiểm tra tiến trình tiền cảnh, tín hiệu, tài nguyên và chương trình đang chạy |
| Lệnh SSH thao tác nhầm tệp | Máy cục bộ/máy xa, phiên SSH, shell đích | Xác nhận hostname, người dùng và thư mục hiện tại trước khi sửa tệp |

Đừng vội thay terminal emulator chỉ vì một lệnh báo lỗi cú pháp: lỗi đó thường nằm ở shell hoặc chương trình được gọi. Ngược lại, thay Bash bằng Zsh cũng thường không sửa được lỗi font, phím tắt và cách hiển thị của cửa sổ terminal.

## 10. Thực hành ngắn để ghi nhớ

### Bài tập A — Một ứng dụng terminal, hai shell

Trên máy có cả PowerShell và Command Prompt, mở Windows Terminal với một tab PowerShell và một tab Command Prompt. Chạy trong từng tab:

```powershell
# Tab PowerShell
$env:Path
```

```bat
:: Tab Command Prompt
echo %PATH%
```

**Quan sát:** cả hai tab có thể nằm trong cùng cửa sổ Windows Terminal nhưng sử dụng **cú pháp khác nhau**. Cửa sổ không quyết định cách phân tích biến môi trường; shell quyết định.

### Bài tập B — Có shell nhưng không cần cửa sổ terminal

Nếu máy có Bash, một chương trình khác có thể gọi:

```bash
bash -c 'printf "Shell chạy một lệnh rồi kết thúc\n"'
```

Tương tự, tác vụ CI hoặc bộ lập lịch có thể chạy script theo chế độ không tương tác. Chúng vẫn cần hệ điều hành và shell thích hợp, nhưng không cần người dùng mở một cửa sổ terminal.

### Bài tập C — Đầu ra có nhất thiết đi về terminal?

Trong Bash, hãy chạy ở một thư mục được phép ghi:

```bash
printf 'Dong thu nhat\n' > ket-qua.txt
cat ket-qua.txt
```

**Quan sát:** lệnh `printf` gửi đầu ra vào tệp nên màn hình không hiển thị dòng nội dung ngay lúc đó. `cat` đọc tệp và ghi ra đầu ra chuẩn để terminal hiển thị. Cùng một shell và kernel nhưng đường đi của stdout đã thay đổi.

## 11. Tự kiểm tra kiến thức

1. Khi mở Windows Terminal và gõ `$env:Path`, chương trình nào hiểu cú pháp `$env:Path`? **PowerShell** nếu tab đó đang chạy PowerShell.
2. Chương trình nào quyết định một tiến trình có quyền đọc tệp và thực hiện I/O tệp? **Kernel**, dựa trên quyền và chính sách của hệ điều hành.
3. Lệnh `tty` trả về `/dev/pts/5`: có thể kết luận shell là Bash không? **Không.** Đó là định danh PTY, không phải định danh shell.
4. Một script Bash chạy trong CI có bắt buộc mở cửa sổ terminal không? **Không.** Shell có thể hoạt động không tương tác.
5. Tại sao `ls -l > files.txt` không in danh sách lên màn hình? Vì **shell chuyển hướng stdout của lệnh vào tệp**.

**Ghi nhớ theo chức năng:** **terminal emulator** hiển thị và nhận tương tác; **terminal/TTY** cung cấp kênh giao tiếp đầu cuối; **shell** hiểu ngôn ngữ lệnh và tổ chức thực thi; **kernel** quản lý tiến trình, tệp, bộ nhớ và các tài nguyên hệ thống. Khi đặt câu hỏi “ai đang làm việc này?”, việc phân biệt bốn lớp đó là bước đầu để hiểu và tự động hóa môi trường dòng lệnh một cách an toàn, dễ kiểm tra.
