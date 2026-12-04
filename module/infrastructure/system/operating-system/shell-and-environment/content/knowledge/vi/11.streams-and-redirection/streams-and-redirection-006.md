# Thiết bị rỗng và khác biệt giữa các nền tảng

Khi chạy một chương trình trong terminal, đôi lúc bạn **không cần nội dung nó in ra**, nhưng vẫn cần biết chương trình thành công hay thất bại. Trên Unix-like, một mẫu quen thuộc là:

~~~bash
command > /dev/null 2>&1
~~~

Trong Windows Command Prompt, thao tác gần tương đương được viết:

~~~bat
command >NUL 2>&1
~~~

Còn trong PowerShell, bạn có thể gặp:

~~~powershell
command *> $null
~~~

Ba cách viết phục vụ mục tiêu gần giống nhau: **bỏ qua dữ liệu xuất ra thay vì hiển thị hoặc ghi vào tệp thông thường**. Tuy nhiên, `/dev/null`, `NUL` và `$null` **không phải cùng một đối tượng**, và cách mỗi shell quản lý luồng, chuyển hướng, báo lỗi, mã thoát cũng không hoàn toàn trùng nhau.

Bài này thuộc chương **Luồng và chuyển hướng** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Hiểu thiết bị rỗng giúp bạn xử lý stdin/stdout/stderr, pipeline, shell script, thông báo chẩn đoán, mã thoát và tự động hóa trên Bash/PowerShell một cách chính xác, an toàn và dễ kiểm tra.

> **Phạm vi:** Ví dụ POSIX dùng shell như Bash trên Linux/macOS; ví dụ `cmd.exe` dành cho Windows Command Prompt; ví dụ PowerShell dùng cú pháp và các luồng PowerShell hiện đại. Một câu lệnh viết cho shell này không tự có ý nghĩa tương đương khi chép sang shell khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **thiết bị rỗng** nhận dữ liệu khi ghi, trả gì khi đọc và vì sao không phải tệp log.
- Phân biệt **stdin (0)**, **stdout (1)** và **stderr (2)** của chương trình Unix/CLI.
- Sử dụng `>/dev/null`, `2>/dev/null` và `>/dev/null 2>&1` đúng mục đích trong Bash.
- Hiểu thứ tự thực thi các redirection, đặc biệt `2>&1 >/dev/null` khác `>/dev/null 2>&1`.
- Phân biệt việc **ẩn output** với việc **xử lý lỗi và kiểm tra exit status**.
- Sử dụng `NUL` trong `cmd.exe` và `Out-Null`, `$null`, `*> $null` trong PowerShell phù hợp loại luồng.
- Dùng `os.devnull` và `subprocess.DEVNULL` khi tạo tiến trình con trong Python.
- Nhận biết khi nào nên **giữ lại stderr**, ghi log, chọn cờ quiet của chương trình hoặc dùng tệp tạm thay vì bỏ toàn bộ dữ liệu.

## 2. Nhắc lại ba luồng tiêu chuẩn

Phần lớn chương trình dòng lệnh truyền dữ liệu qua những **standard streams** quen thuộc:

| Số file descriptor trên Unix | Tên | Vai trò thông dụng |
| --- | --- | --- |
| `0` | `stdin` | Dữ liệu **đầu vào** cho chương trình |
| `1` | `stdout` | Dữ liệu kết quả **thông thường** |
| `2` | `stderr` | Dữ liệu **chẩn đoán và thông báo lỗi** |

Ví dụ:

~~~bash
printf 'Ket qua\n'
printf 'Canh bao hoac loi\n' >&2
~~~

Lệnh `printf` đầu ghi stdout. Lệnh thứ hai dùng `>&2` để ghi vào stderr. Cả hai có thể cùng hiển thị trên terminal, nhưng **được đánh dấu là hai luồng khác nhau** để shell có thể định tuyến riêng.

Sơ đồ:

~~~mermaid
flowchart LR
    A["stdin (fd 0)"] --> P["Chương trình CLI"]
    P --> O["stdout (fd 1)"]
    P --> E["stderr (fd 2)"]
    O --> T["Terminal / file / pipe / thiết bị rỗng"]
    E --> U["Terminal / file / pipe / thiết bị rỗng"]
~~~

**File descriptor là cơ chế thường dùng ở Unix.** Windows có những cơ chế handle và runtime riêng; các số `0`, `1`, `2` vẫn xuất hiện trong cú pháp chuyển hướng của Command Prompt và trong cách ánh xạ các luồng của PowerShell, nhưng không nên coi mọi chi tiết nội bộ giống Unix.

Ngoài stdout và stderr, một chương trình còn có thể tạo thông điệp qua logging framework, socket, syslog, Windows Event Log hoặc một dịch vụ khác. Chuyển hướng terminal **không tự vô hiệu hóa mọi kênh ghi log**.

## 3. Thiết bị rỗng `/dev/null` trên Unix-like

Trên Linux và nhiều hệ Unix-like, `/dev/null` là **thiết bị đặc biệt** có hành vi:

- **Ghi vào:** dữ liệu được chấp nhận rồi **bỏ đi**, không tích lũy thành tệp nội dung.
- **Đọc từ:** đọc nhận **EOF ngay lập tức**, như một nguồn không còn byte dữ liệu.
- **Mở qua pathname:** chương trình có thể mở `/dev/null` để đọc hoặc ghi như một file descriptor, nhưng đối tượng bên dưới là **thiết bị**, không phải regular file.

Thử với các công cụ phổ biến:

~~~bash
printf 'hello\n' > /dev/null
cat /dev/null
wc -c < /dev/null
~~~

Lệnh `printf` ghi rồi bỏ dữ liệu. `cat /dev/null` không in nội dung vì đọc gặp EOF. `wc -c < /dev/null` thường in `0` vì không đọc được byte dữ liệu nào.

### Vì sao gọi nó là “bồn chứa rỗng”?

Hình dung:

~~~mermaid
flowchart TD
    P["Chương trình xuất dữ liệu"] --> S["stdout hoặc stderr"]
    S --> N["/dev/null"]
    N --> D["Dữ liệu bị loại bỏ"]
    I["Chương trình chờ stdin"] <-->|"đọc ngay"| E["/dev/null: EOF"]
~~~

Hai hướng có ý nghĩa khác nhau: **sink** nhận và loại bỏ dữ liệu khi ghi, **source rỗng** trả EOF khi đọc. Vì vậy `/dev/null` không chỉ dành cho stdout; nó còn hữu ích để cung cấp một stdin **chủ động không có dữ liệu**.

### Không nhầm với một tệp rỗng

Một tệp bình thường `empty.txt` có dung lượng 0 byte cũng trả EOF nếu đọc đến hết. Tuy nhiên:

- Ghi vào `empty.txt` có thể tạo nội dung trên đĩa.
- Ghi vào `/dev/null` thì dữ liệu bị loại bỏ.
- `/dev/null` không phải nơi bạn có thể quay lại xem log vừa ghi.
- Các quyền và loại đối tượng mà chương trình kiểm tra có thể khác nhau.

Vì thế không nên thay `/dev/null` bằng một tệp trống nếu mục tiêu là **loại bỏ dữ liệu mà không tạo file kết quả**.

## 4. Chuyển hướng riêng stdout và stderr trong Bash

Các redirection cơ bản có ý nghĩa rất cụ thể.

### Chỉ bỏ stdout

~~~bash
printf 'IN STDOUT\n' > /dev/null
printf 'IN STDERR\n' >&2
~~~

Khi chỉ redirect stdout của một chương trình, lỗi ghi stderr **vẫn có thể xuất hiện trên terminal**:

~~~bash
ls /does-not-exist > /dev/null
~~~

`ls` trên Unix thường báo lỗi đường dẫn không tồn tại qua stderr. Chương trình vẫn trả mã thoát khác 0.

### Chỉ bỏ stderr

~~~bash
ls /does-not-exist 2> /dev/null
~~~

Khi này lỗi do `ls` ghi vào stderr không được hiển thị, nhưng stdout vẫn giữ kênh thông thường. Nếu `ls` có thể in nội dung thành công từ những đường dẫn khác, dữ liệu đó vẫn có thể xuất hiện.

### Bỏ cả stdout và stderr

~~~bash
ls /does-not-exist > /dev/null 2>&1
~~~

Ý nghĩa:

1. `> /dev/null`: chuyển **fd 1 (stdout)** đến thiết bị rỗng.
2. `2>&1`: chuyển **fd 2 (stderr)** đến cùng **đích hiện tại của fd 1**.

Chương trình vẫn chạy và vẫn có trạng thái hoàn thành, nhưng cả hai dòng output được dẫn tới nơi không lưu lại chúng.

| Cú pháp Bash / POSIX shell | Stdout | Stderr |
| --- | --- | --- |
| `command > /dev/null` | Bị loại bỏ | Giữ như trước |
| `command 1> /dev/null` | Bị loại bỏ | Giữ như trước |
| `command 2> /dev/null` | Giữ như trước | Bị loại bỏ |
| `command > /dev/null 2>&1` | Bị loại bỏ | Bị loại bỏ |
| `command 2>&1 > /dev/null` | Bị loại bỏ | **Giữ đích stdout cũ** |

Bảng giả định stdout/stderr ban đầu đều hướng tới terminal và không có redirection bên ngoài. Nếu lệnh nằm trong pipeline hoặc được chương trình cha redirect sẵn, các đích thực tế có thể khác.

## 5. Thứ tự redirection quyết định kết quả

Trong Bash và các shell tương tự, redirection được xử lý **từ trái sang phải**. Đây là nguồn của một lỗi khó nhận diện.

So sánh:

~~~bash
command > /dev/null 2>&1
~~~

với:

~~~bash
command 2>&1 > /dev/null
~~~

Trường hợp đầu:

1. Gán stdout đến `/dev/null`.
2. Làm stderr trỏ đến cùng đích hiện tại của stdout: **`/dev/null`**.

Trường hợp sau:

1. Gán stderr đến **đích hiện tại của stdout** (thường terminal).
2. Sau đó đổi stdout thành `/dev/null`.
3. Stderr **vẫn giữ đích stdout cũ**, không chạy theo stdout sau khi nó được đổi.

~~~mermaid
flowchart TB
    subgraph A["command > /dev/null 2>&1"]
      A1["stdout"] --> AN["/dev/null"]
      A2["stderr"] --> AN
    end
    subgraph B["command 2>&1 > /dev/null"]
      B1["stdout"] --> BN["/dev/null"]
      B2["stderr"] --> BT["Đích stdout ban đầu"]
    end
~~~

### Thử bằng lệnh tự tạo hai luồng

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null 2>&1
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
~~~

Ở terminal thông thường, lệnh đầu không hiển thị dòng nào; lệnh thứ hai vẫn in `ERR`.

**`2>&1` không có nghĩa “tắt lỗi”**. Nó có nghĩa **sao chép đích hiện tại của fd 1 sang fd 2** tại thời điểm redirection được xử lý.

## 6. File descriptor và cú pháp `&>` của Bash

Bash hỗ trợ cú pháp rút gọn:

~~~bash
command &> /dev/null
~~~

Đây là cách trong **Bash** để chuyển cả stdout và stderr vào cùng pathname; về ý nghĩa thực tế trong ví dụ, nó tương đương:

~~~bash
command > /dev/null 2>&1
~~~

Nhưng `&>` **không phải cú pháp portable cho mọi POSIX `sh`**. Khi viết script cần chạy được với Dash hoặc shell POSIX khác, ưu tiên mẫu `> /dev/null 2>&1`.

Cũng cần phân biệt `&>` với:

- `>&2`: ghi đầu ra của một lệnh vào stderr.
- `2>&1`: sao chép đích fd 1 hiện tại sang fd 2.
- `&` ở cuối một lệnh: chạy nền trong shell.
- `|&` trong Bash: nối stdout và stderr của lệnh trước vào pipeline, theo quy tắc Bash.

Dấu `&` không luôn mang cùng ý nghĩa; **vị trí và toàn bộ token** quyết định cách parser hiểu nó.

## 7. Bỏ output không đồng nghĩa lệnh thành công

Một nhầm lẫn nguy hiểm:

~~~bash
some-command > /dev/null 2>&1
echo "Da xong"
~~~

Vì không có output, người dùng có thể nghĩ `some-command` thành công. Thực tế redirection **không thay đổi quyết định thành công/thất bại của chính chương trình** trong điều kiện mở redirection bình thường.

Trong Bash, `$?` chứa **exit status của lệnh gần nhất**. Kiểm tra ngay:

~~~bash
bash -c 'printf "LOI\n" >&2; exit 7' > /dev/null 2>&1
status=$?

printf 'Exit status: %s\n' "$status"
~~~

Kết quả:

~~~text
Exit status: 7
~~~

Dòng lỗi bị bỏ đi, nhưng trạng thái `7` vẫn tồn tại. Một script có thể **bỏ output** trong khi vẫn báo thất bại cho pipeline hoặc hệ thống CI.

### Mẫu Bash rõ ràng cho tự động hóa

~~~bash
if mytool --check > /dev/null 2>&1; then
  printf 'Kiem tra thanh cong\n'
else
  status=$?
  printf 'Kiem tra that bai, exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

`mytool` là tên CLI minh họa. Mẫu này dùng `if` để **phân nhánh theo trạng thái**, thay vì suy ra trạng thái từ việc có hay không có output.

**Lưu ý:** Nếu bản thân redirection thất bại, ví dụ pathname đích không mở được do môi trường hỏng hoặc quyền truy cập, shell có thể báo lỗi và không chạy được lệnh như dự định. Không nên khẳng định redirection “không bao giờ có lỗi”; điều đúng là **nó không biến một chương trình thất bại thành chương trình thành công**.

### Những lệnh có cơ chế kiểm tra im lặng riêng

Một số CLI có tùy chọn được thiết kế cho “chỉ cần trạng thái”:

~~~bash
grep -q 'pattern' file.txt
status=$?
~~~

`grep -q` không in các dòng khớp và thường dùng mã thoát để báo có khớp hay không. Theo quy ước thường gặp, `0` nghĩa là có khớp, `1` nghĩa là không khớp, còn mã lớn hơn thể hiện lỗi; có những tình huống riêng theo phiên bản/triển khai. Khi ứng dụng hỗ trợ một chế độ **quiet/check rõ ràng**, nó thường truyền đạt ý định tốt hơn việc bỏ toàn bộ stderr.

## 8. `/dev/null` làm nguồn stdin: trả EOF ngay

Không chỉ là đích ghi, thiết bị rỗng còn dùng để bảo đảm một lệnh **không nhận dữ liệu đầu vào tương tác từ terminal**:

~~~bash
read -r value < /dev/null
status=$?
printf 'read exit=%s\n' "$status"
~~~

Vì không có dữ liệu, `read` thường gặp EOF và trả trạng thái khác 0, thay vì chờ người dùng nhập.

Ví dụ với chương trình có khả năng đọc stdin:

~~~bash
wc -l < /dev/null
~~~

Kết quả thông thường là `0` dòng.

### Khi nào cần chủ động dùng stdin rỗng?

- Trong job chạy theo lịch hoặc CI không được phép hỏi người dùng.
- Khi muốn ngăn một tiện ích vô tình đọc đầu vào từ terminal của người quản trị.
- Khi kiểm thử đường xử lý EOF.
- Khi tạo tiến trình con chỉ cần một nguồn đầu vào rỗng.

Tuy nhiên, **stdin rỗng không đảm bảo mọi ứng dụng sẽ không mở giao diện hỏi đáp**: một số chương trình đọc trực tiếp từ thiết bị terminal hoặc dùng giao thức riêng. Muốn chắc chắn chạy non-interactive, hãy kiểm tra tùy chọn của chính chương trình đó.

## 9. `/dev/null` không giống `/dev/zero`

Hai pathname rất dễ gây nhầm:

| Thiết bị Unix-like | Khi đọc | Khi ghi |
| --- | --- | --- |
| `/dev/null` | **EOF ngay** | Bỏ dữ liệu |
| `/dev/zero` | Cung cấp nhiều byte **NUL (0x00)** khi đọc | Thường bỏ dữ liệu theo đặc tính thiết bị |

Ví dụ trên hệ có `/dev/zero`:

~~~bash
# Đọc đúng 8 byte từ /dev/zero; không in ra terminal.
head -c 8 /dev/zero | od -An -tx1
~~~

Kết quả có thể là tám byte `00`. Trái lại:

~~~bash
head -c 8 /dev/null | od -An -tx1
~~~

không cung cấp byte nào vì `/dev/null` trả EOF ngay.

**Cảnh báo:** Không đọc `/dev/zero` không giới hạn rồi ghi ra tệp/terminal; nguồn này có thể tạo lượng dữ liệu rất lớn. Dùng ví dụ có giới hạn rõ ràng như `head -c 8`.

Ngoài ra, `/dev/null` **không phải** dịch vụ tạo số ngẫu nhiên và cũng không phải cơ chế hủy an toàn mọi bản sao thông tin bí mật.

## 10. Thiết bị rỗng trong pipeline: cần giữ đúng luồng

Xét một pipeline:

~~~bash
producer | consumer
~~~

Theo mô hình shell, **stdout của `producer`** được nối đến stdin của `consumer`. Khi bạn viết:

~~~bash
producer > /dev/null | consumer
~~~

stdout của `producer` được chuyển **ra khỏi pipe** để ghi vào `/dev/null`; vì vậy `consumer` có thể chỉ nhận **EOF**, không nhận dữ liệu dự kiến.

Ngược lại:

~~~bash
producer 2> /dev/null | consumer
~~~

vẫn cho stdout của `producer` đi qua pipe, chỉ bỏ stderr. Đây là khác biệt quan trọng nếu bạn cần xử lý **dữ liệu bình thường** mà muốn giảm các thông báo chẩn đoán.

### Không dùng thiết bị rỗng để “sửa” lỗi pipeline

Ví dụ:

~~~bash
find . -type f 2> /dev/null | wc -l
~~~

Câu lệnh có thể đếm các tệp mà `find` đã liệt kê, nhưng **ẩn lỗi truy cập** đồng nghĩa kết quả có thể không đầy đủ mà bạn không biết lý do.

Trong Bash:

~~~bash
set -o pipefail
find . -type f 2> /dev/null | wc -l
status=$?
~~~

`pipefail` thay đổi cách tính exit status của pipeline để một số lỗi thành phần không bị che bởi lệnh sau thành công. Nhưng stderr vẫn bị bỏ; nếu cần chẩn đoán lỗi, phải **ghi log hoặc hiển thị lỗi có kiểm soát**.

Với script chạy trên POSIX `sh` thuần, `pipefail` không được đảm bảo hỗ trợ. Không sao chép cú pháp Bash này mà không kiểm tra interpreter.

## 11. Windows Command Prompt: thiết bị `NUL`

Trên Windows, Command Prompt có tên thiết bị đặc biệt **`NUL`**. Khi được `cmd.exe` dùng làm đích chuyển hướng, nó thường đóng vai trò tương tự `/dev/null` của Unix.

~~~bat
@echo off

echo Hello >NUL
echo Loi >&2
~~~

Dòng `Hello` bị loại khỏi stdout; dòng `Loi` vẫn ghi stderr.

### Bỏ riêng từng luồng

~~~bat
rem Bỏ stdout
some-command >NUL

rem Bỏ stderr
some-command 2>NUL

rem Bỏ cả stdout và stderr
some-command >NUL 2>&1
~~~

`NUL` không phân biệt chữ hoa/thường theo quy tắc tên thiết bị quen thuộc của Windows. Nhưng **đừng hiểu nó là một đường dẫn tệp bình thường**; những tên thiết bị dành riêng của Windows có quy tắc riêng và có thể gây ra vấn đề khi cố đặt tên file tương tự.

### Thứ tự trong cmd.exe

~~~bat
some-command >NUL 2>&1
some-command 2>&1 >NUL
~~~

Tương tự nguyên tắc gán đích từ trái sang phải ở các trường hợp cơ bản, mẫu đầu chuyển cả stdout và stderr đến thiết bị rỗng; mẫu sau có thể để stderr hướng tới **đích stdout cũ**.

### Kiểm tra mã thoát của chương trình trong batch

~~~bat
@echo off
some-command >NUL 2>&1

if errorlevel 1 (
    echo Command failed
) else (
    echo Command returned exit code zero
)
~~~

Đây là mẫu thông dụng khi công cụ dùng exit code không âm và **0 là thành công**. Trong `cmd.exe`, `if errorlevel N` kiểm tra **mã lỗi lớn hơn hoặc bằng N**, không phải phép so sánh bằng tuyệt đối; một số công cụ có mã trả đặc biệt cần cách kiểm tra phù hợp.

**Chú ý trong batch:** `%ERRORLEVEL%` có các vấn đề về thời điểm mở rộng trong khối ngoặc; nếu cần lấy mã đúng tại thời điểm sau lệnh, hãy hiểu cách parse của `cmd.exe` hoặc chọn cú pháp điều kiện phù hợp.

## 12. PowerShell: `$null` là giá trị đặc biệt, không phải tệp `NUL`

PowerShell có biến tự động `$null` đại diện cho **giá trị null** trong ngôn ngữ. Khi muốn bỏ output của một pipeline PowerShell, bạn thường thấy:

~~~powershell
Get-Date | Out-Null
~~~

Hoặc:

~~~powershell
$null = Get-Date
~~~

Hai cách này giúp **không hiển thị success output** của lệnh trong ngữ cảnh thông thường. Chúng **không biến `$null` thành một file** tồn tại trong hệ thống file và cũng không có nghĩa mọi luồng/thông báo ngoài PowerShell đều được dập tắt.

### `Out-Null` xử lý gì?

~~~powershell
Write-Output 'Hello' | Out-Null
Write-Warning 'Warning message'
~~~

`Out-Null` nhận và bỏ các đối tượng trên **success stream (stream 1)** của pipeline. Các luồng khác, chẳng hạn warning/error, có thể vẫn được hiển thị. Nếu mục tiêu chỉ là **không hiển thị giá trị trả về của hàm**, `Out-Null` là lựa chọn rõ nghĩa.

Ví dụ hàm trả về đối tượng nhưng ta chỉ muốn tác dụng phụ:

~~~powershell
New-Item -ItemType Directory -Path './sample-output' -ErrorAction Stop | Out-Null
~~~

Lệnh tạo thư mục trong thư mục đang làm việc và có thể thất bại nếu trạng thái tệp không phù hợp. `Out-Null` chỉ bỏ đối tượng `New-Item` trả về; nó **không bỏ lỗi** theo mặc định.

### Chuyển hướng đến `$null`

PowerShell hỗ trợ cú pháp chuyển hướng:

~~~powershell
Write-Output 'Hello' 1> $null
Write-Error 'Example error' 2> $null
~~~

Trong ngữ cảnh redirection của PowerShell, `$null` là **đích bỏ output**; đây là một cơ chế của shell, **không phải** cách gọi trực tiếp tới thiết bị `/dev/null` hay `NUL`.

Cần phân biệt ba dạng:

| PowerShell | Ý nghĩa |
| --- | --- |
| `command \| Out-Null` | Bỏ success output đi vào `Out-Null` |
| `$null = command` | Gán kết quả success output vào biến null để bỏ kết quả |
| `command 1> $null` | Bỏ stream 1 |
| `command 2> $null` | Bỏ error stream (stream 2) |
| `command *> $null` | Bỏ **các stream có thể redirect** bằng ký hiệu `*` |

Với câu lệnh `command *> $null`, các luồng PowerShell được redirect sẽ không hiện như bình thường. Tuy nhiên, một chương trình có thể ghi trực tiếp vào host/console, tạo tiến trình con với handle riêng hoặc phát thông tin qua kênh khác. **Không coi chuyển hướng stream là một cam kết “im lặng tuyệt đối” trong mọi tình huống**.

## 13. PowerShell có nhiều stream hơn mô hình stdout/stderr

Bên cạnh stdin/stdout/stderr của native process, PowerShell cung cấp những **luồng logic** riêng cho cmdlet và script.

| Số stream PowerShell | Tên | Ví dụ |
| --- | --- | --- |
| `1` | Success | `Write-Output` |
| `2` | Error | `Write-Error` |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` |
| `5` | Debug | `Write-Debug` |
| `6` | Information | `Write-Information`; `Write-Host` trên PowerShell hiện đại có liên quan đến information stream |

Một số ví dụ:

~~~powershell
Write-Output 'Data'
Write-Warning 'Be careful'
Write-Error 'Something failed'
~~~

Lệnh trên có thể tạo các thông điệp thuộc những stream khác nhau. **Chỉ chuyển success stream** sang `Out-Null` không làm warning/error biến mất.

Khi muốn bỏ các stream có thể redirect của PowerShell:

~~~powershell
& {
    Write-Output 'Data'
    Write-Warning 'Warning'
    Write-Error 'Error'
} *> $null
~~~

**Điểm cần nhớ:** *Progress* có cơ chế trình bày riêng và không phải stream 1–6 thông thường trong bảng. Các hoạt động ghi trực tiếp tới console hoặc hệ thống log ngoài PowerShell cũng không nhất thiết bị ảnh hưởng bởi `*> $null`.

### Có thể chỉ bỏ những luồng không cần thiết

~~~powershell
Get-ChildItem -LiteralPath '.' 3> $null
~~~

Mẫu này bỏ warning stream 3 nhưng giữ success output và error stream. Với mã cần chẩn đoán, **chọn lọc luồng** thường tốt hơn bỏ tất cả.

### `$ErrorActionPreference` không phải thiết bị rỗng

PowerShell có các biến preference điều khiển cách cmdlet xử lý hoặc hiển thị thông báo. Chẳng hạn:

~~~powershell
Get-ChildItem -LiteralPath './missing-path' -ErrorAction SilentlyContinue
~~~

`-ErrorAction SilentlyContinue` thay đổi cách báo lỗi **non-terminating** của cmdlet; nó không đồng nghĩa với `2> $null` trong mọi trường hợp, và **không tự chuyển exit code native thành thành công**. Khi muốn script dừng nếu cmdlet có lỗi, `-ErrorAction Stop` và `try/catch` có thể phù hợp hơn việc im lặng bỏ lỗi.

## 14. Native command trong PowerShell: tắt output vẫn phải đọc exit code

Giả sử dùng một chương trình ngoài như Git:

~~~powershell
& git --version *> $null
$exitCode = $LASTEXITCODE
Write-Output "Exit code: $exitCode"
~~~

Dù chương trình không hiển thị version ra terminal, `$LASTEXITCODE` vẫn là nơi cần kiểm tra **mã thoát numeric của native executable gần nhất** trong ngữ cảnh thích hợp.

Trong PowerShell:

- `$?` cho biết **trạng thái thành công dạng Boolean**.
- `$LASTEXITCODE` chứa **exit code số** của chương trình native vừa chạy, khi chương trình cập nhật biến đó.
- `$LASTEXITCODE` có thể trở nên không liên quan nếu bạn đã chạy một lệnh native khác trước khi đọc nó.
- `*> $null` không đảm bảo rằng lệnh đã thành công; nó chỉ thay đổi điểm đến của output.

Ví dụ:

~~~powershell
& git -C './missing-repository' status *> $null
$status = $LASTEXITCODE

if ($status -ne 0) {
    Write-Error "Git that bai voi ma $status"
}
~~~

Giả định Git có trong PATH. Không dùng `$?` của PowerShell như thể nó là mã số giống `$?` của Bash.

### Với cmdlet, kiểm tra lỗi bằng cơ chế PowerShell

~~~powershell
try {
    Get-Item -LiteralPath './missing-file' -ErrorAction Stop | Out-Null
    Write-Output 'Thành công'
}
catch {
    Write-Error "Không tìm thấy tệp: $($_.Exception.Message)"
}
~~~

Dạng này giữ được quyền kiểm soát lỗi mà không phải hiển thị đối tượng thành công. `Out-Null` chỉ bỏ success output; `-ErrorAction Stop` đảm bảo nhiều lỗi của cmdlet đi vào `catch`.

## 15. Python: dùng `os.devnull` và `subprocess.DEVNULL`

Khi tạo tiến trình con từ Python, bạn **không cần tự viết đường dẫn rỗng theo hệ điều hành**.

~~~python
import os

print(os.devnull)
~~~

Trên Unix-like, `os.devnull` thường là `'/dev/null'`; trên Windows là `'nul'`. Giá trị này thể hiện cách Python chọn tên thiết bị rỗng phù hợp nền tảng.

### Chuyển luồng stdout và stderr của tiến trình con

~~~python
import subprocess
import sys

completed = subprocess.run(
    [sys.executable, "-c", "print('hello')"],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    check=False,
)

print("returncode:", completed.returncode)
~~~

`subprocess.DEVNULL` chỉ ra rằng Python phải **định tuyến luồng thích hợp đến thiết bị rỗng của nền tảng**. Chương trình con vẫn thực thi; đối tượng `CompletedProcess` vẫn có `returncode` để kiểm tra.

Để bảo đảm chương trình con thất bại thì code Python nhận exception:

~~~python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import sys; sys.exit(7)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
except subprocess.CalledProcessError as exc:
    print("Child failed with:", exc.returncode)
~~~

Đầu ra lỗi không được giữ lại, nhưng **mã thoát khác 0 vẫn được phát hiện**.

### Bỏ stdin để không chờ dữ liệu đầu vào

~~~python
import subprocess
import sys

subprocess.run(
    [sys.executable, "-c", "import sys; print(len(sys.stdin.read()))"],
    stdin=subprocess.DEVNULL,
    check=True,
)
~~~

Chương trình con đọc stdin và gặp EOF; output thông thường sẽ là `0` vì không có ký tự nào được đọc.

**Không nhầm `subprocess.DEVNULL` với `subprocess.PIPE`**: `PIPE` tạo pipe để chương trình cha có thể gửi/nhận dữ liệu; `DEVNULL` bỏ output hoặc cung cấp EOF khi dùng làm stdin.

## 16. So sánh nhanh trên các nền tảng

| Tác vụ | Bash trên Unix-like | Windows `cmd.exe` | PowerShell | Python |
| --- | --- | --- | --- | --- |
| Bỏ stdout | `command > /dev/null` | `command >NUL` | `command 1> $null` hoặc `command \| Out-Null` | `stdout=subprocess.DEVNULL` |
| Bỏ stderr | `command 2> /dev/null` | `command 2>NUL` | `command 2> $null` | `stderr=subprocess.DEVNULL` |
| Bỏ stdout và stderr | `command > /dev/null 2>&1` | `command >NUL 2>&1` | `command *> $null` | Đặt cả `stdout` và `stderr` thành `DEVNULL` |
| Cấp stdin EOF | `command < /dev/null` | Tùy chương trình: `command <NUL` | Dùng API stdin của tiến trình; `$null` không phải đường dẫn nguồn dữ liệu rỗng tổng quát | `stdin=subprocess.DEVNULL` |
| Xem trạng thái thất bại | Lưu `$?` ngay sau lệnh | `if errorlevel ...` hoặc đọc `ERRORLEVEL` đúng ngữ cảnh | `$LASTEXITCODE` cho native; error handling cho cmdlet | `CompletedProcess.returncode` hoặc `check=True` |
| Loại đối tượng rỗng thực tế | Thiết bị `/dev/null` | Thiết bị `NUL` | `$null` là giá trị ngôn ngữ và đích redirection riêng | `os.devnull` chọn tên phù hợp |

**Cột PowerShell khác hai cột đầu về mô hình luồng.** `Out-Null` hoạt động trên success output của PowerShell, còn `*> $null` có phạm vi các stream có thể redirect của PowerShell. Khi làm việc với ứng dụng native, phải kiểm chứng hành vi thực tế trên PowerShell và hệ điều hành đang chạy.

## 17. WSL, Git Bash, container và các lớp tương thích

Không chỉ “Windows hay Linux” quyết định cú pháp; điều quan trọng còn là **bạn đang chạy shell nào và chương trình nào**.

### Bash trong WSL

Trong một phân phối Linux của **WSL**, Bash dùng quy tắc POSIX/Unix thông thường:

~~~bash
printf '%s\n' hello > /dev/null
~~~

`/dev/null` thuộc môi trường Linux của WSL. Nhưng khi gọi một chương trình Windows native qua cơ chế liên thông, cách tiến trình mở pathname và xử lý luồng có thể phụ thuộc biên giới runtime; đừng giả định mọi thiết bị Unix là tệp Windows.

### Git Bash/MSYS2 trên Windows

Các shell và công cụ chạy trong lớp tương thích có thể hỗ trợ `/dev/null` theo cách runtime cung cấp. Tuy nhiên, khi chuyển pathname cho chương trình Windows native, **quy tắc chuyển đổi đường dẫn** có thể khác. Hãy kiểm tra chương trình thật đang được gọi, thay vì chỉ dựa vào việc shell chấp nhận `>/dev/null`.

### Container Linux

Container Linux thông thường có `/dev/null` trong `/dev`. Tuy nhiên, một image bị cấu hình sai hoặc môi trường sandbox đặc biệt có thể thiếu thiết bị hoặc có quyền không thích hợp. Khi redirection không hoạt động, kiểm tra chính môi trường tiến trình; đừng sửa thiết bị hệ thống khi không có quyền và không hiểu cấu hình triển khai.

### PowerShell trên Linux/macOS

PowerShell vẫn dùng cú pháp của PowerShell:

~~~powershell
Write-Output 'hello' *> $null
~~~

Dù `/dev/null` tồn tại trên host Unix-like, **`$null` vẫn là giá trị PowerShell**, không bị biến thành thiết bị Unix. Ngược lại, sao chép `>NUL` của `cmd.exe` sang PowerShell trên Linux có thể tạo kết quả không mong muốn. Chọn cú pháp theo **shell và mục tiêu chuyển hướng**, không chỉ theo tên hệ điều hành.

## 18. Khi nào không nên bỏ stderr hoặc stdout?

Loại bỏ output là một công cụ hữu ích, nhưng có những chi phí:

- **Mất chẩn đoán:** chương trình thất bại, nhưng bạn không còn thông báo tại sao.
- **Khó điều tra trên CI:** log không chứa lỗi, cảnh báo hoặc dữ liệu tái hiện.
- **Che lỗi một phần:** pipeline hoặc lệnh quét thư mục có thể trả dữ liệu thiếu nếu lỗi bị bỏ qua.
- **Khó quan sát tác động phụ:** chương trình vẫn sửa tệp, mạng, tiến trình hay cấu hình dù output không hiện.
- **Rủi ro an toàn:** nếu output có cảnh báo quyền truy cập, chứng chỉ, cấu hình sai hoặc thao tác nguy hiểm, việc bỏ toàn bộ có thể khiến người vận hành không phát hiện kịp.

### Chiến lược tốt hơn khi cần yên tĩnh nhưng vẫn chẩn đoán được

Nếu stdout không cần hiển thị nhưng stderr quan trọng:

~~~bash
mytool --run > /dev/null
~~~

Nếu muốn lưu lỗi vào tệp thay vì ẩn:

~~~bash
mytool --run > /dev/null 2> error.log
status=$?
~~~

Ở đây `error.log` là **tệp thực**; trong Bash, `2> error.log` thường **tạo mới hoặc ghi đè** nội dung cũ. Cần quản lý quyền truy cập, dữ liệu nhạy cảm và vòng đời log; cân nhắc `2>> error.log` nếu muốn nối thêm theo hợp đồng ứng dụng.

Nếu muốn giữ cả stdout và stderr để điều tra:

~~~bash
mytool --run > output.log 2> error.log
status=$?
~~~

Trong công việc quan trọng, **mã thoát và log có kiểm soát** thường hữu ích hơn sự im lặng tuyệt đối.

### Cờ quiet có thể đúng mục đích hơn

Một số chương trình có `--quiet`, `-q`, `--silent` hoặc chế độ chỉ kiểm tra trạng thái. Những cờ này không có quy tắc chung: có công cụ vẫn giữ stderr, có công cụ bỏ thông báo tiến trình, có công cụ đổi cả cách tính exit status.

Hãy đọc hợp đồng của CLI và chọn **cờ phù hợp với mục tiêu**, không tự suy rằng `--quiet` luôn tương đương với `> /dev/null 2>&1`.

## 19. Thực hành có thể lặp lại an toàn

Các bài Bash bên dưới chỉ dùng output mẫu, thiết bị rỗng và các tiện ích phổ biến. Chúng **không xóa dữ liệu người dùng**. Thực hiện trong một Bash trên hệ Unix-like.

### Bài A — Nhìn thấy hai luồng

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2'
~~~

**Quan sát:** Terminal thường hiển thị cả `OUT` và `ERR`, nhưng chúng đến từ **hai luồng khác nhau**.

### Bài B — Bỏ stdout, giữ stderr

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null
~~~

**Đáp án dự kiến:** Chỉ thấy `ERR`.

### Bài C — Bỏ stderr, giữ stdout

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2> /dev/null
~~~

**Đáp án dự kiến:** Chỉ thấy `OUT`.

### Bài D — Bỏ cả hai luồng và kiểm tra trạng thái

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2; exit 7' > /dev/null 2>&1

result=$?
printf 'return=%s\n' "$result"
~~~

**Đáp án dự kiến:** Không thấy `OUT/ERR`; chỉ thấy `return=7`. Redirection không đổi exit code của chương trình đã chạy.

### Bài E — Thay thứ tự redirection

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
~~~

**Đáp án dự kiến:** `ERR` vẫn có thể hiển thị trên terminal bởi fd 2 đã sao chép **đích stdout cũ** trước khi fd 1 được chuyển tới `/dev/null`.

### Bài F — Thiết bị rỗng làm stdin

~~~bash
wc -c < /dev/null
~~~

**Đáp án dự kiến:** `0` byte. Thiết bị rỗng trả EOF ngay khi đọc.

### Bài G — PowerShell chỉ bỏ success output

~~~powershell
Write-Output 'DATA' | Out-Null
Write-Warning 'CAUTION'
~~~

**Đáp án dự kiến:** `DATA` không hiện, nhưng warning vẫn có thể hiển thị. `Out-Null` không mặc định bỏ toàn bộ các stream.

### Bài H — PowerShell bỏ các stream có thể redirect

~~~powershell
& {
    Write-Output 'DATA'
    Write-Warning 'CAUTION'
} *> $null

Write-Output 'Finished'
~~~

**Đáp án dự kiến:** Chỉ có `Finished` được hiển thị trong ngữ cảnh thông thường. Không có nghĩa phần trong script block chưa từng thực thi.

### Bài I — Python bỏ output nhưng vẫn có returncode

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; print('hidden'); sys.exit(3)"],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

print(result.returncode)
~~~

**Đáp án:** In `3`; chữ `hidden` không được chuyển ra terminal. Đây là ví dụ về **hủy output nhưng giữ thông tin trạng thái**.

## 20. Những hiểu lầm và lỗi thường gặp

| Nhận định hoặc hiện tượng | Nguyên nhân thực tế | Hướng xử lý |
| --- | --- | --- |
| “Không có output nghĩa là thành công.” | Output đã bị redirect; exit status độc lập | Kiểm tra `$?`, `$LASTEXITCODE`, `returncode` |
| “`2>&1` luôn tắt stderr.” | Nó chỉ sao chép đích fd 1 hiện tại sang fd 2 | Chọn thứ tự redirection đúng |
| “`2>&1 >/dev/null` sẽ bỏ cả hai.” | Stderr đã gắn đích stdout **cũ** | Dùng `> /dev/null 2>&1` nếu muốn bỏ cả hai |
| “`/dev/null` giống tệp rỗng bình thường.” | Nó là thiết bị đặc biệt | Dùng thiết bị khi muốn sink/EOF, tệp thật khi muốn giữ dữ liệu |
| “`/dev/zero` cũng là EOF.” | Nó tạo byte zero khi đọc | Không dùng thay cho `/dev/null` |
| “`>NUL` chạy giống nhau ở Bash và PowerShell.” | `NUL` là tên thiết bị của `cmd.exe`/Windows; shell khác có quy tắc riêng | Dùng cú pháp theo shell |
| “`$null` của PowerShell là đường dẫn rỗng.” | `$null` là giá trị null của ngôn ngữ | Dùng `Out-Null` hoặc redirection PowerShell |
| “`Out-Null` cũng bỏ mọi lỗi.” | Nó nhận success output, lỗi thuộc stream khác | Kiểm tra `-ErrorAction` và redirection riêng |
| “`*> $null` làm lệnh thành công.” | Chỉ redirect các stream có thể redirect | Xử lý terminating errors và exit code riêng |
| “Ẩn stderr làm kết quả pipeline đáng tin hơn.” | Có thể đang giấu lỗi làm dữ liệu thiếu | Giữ log, kiểm tra mã thoát và `pipefail` nếu phù hợp |
| “Bỏ log là xóa được bí mật.” | Bí mật có thể tồn tại trong bộ nhớ, output hệ thống khác hoặc môi trường | Dùng chính sách secrets phù hợp; không coi /dev/null là cơ chế hủy bảo mật |

## 21. Ghi nhớ

**`/dev/null`** trên Unix-like là **thiết bị rỗng**: ghi vào thì dữ liệu bị bỏ, đọc từ thì gặp EOF ngay. Trong Bash, `> /dev/null` bỏ stdout, `2> /dev/null` bỏ stderr và `> /dev/null 2>&1` bỏ cả hai theo thứ tự redirection. **`2>&1 > /dev/null` không tương đương** vì stderr có thể vẫn hướng tới terminal.

Trên **Windows Command Prompt**, tên thiết bị tương ứng là `NUL`, thường dùng như `>NUL 2>&1`. Trong **PowerShell**, `$null` là giá trị đặc biệt của ngôn ngữ; `Out-Null` bỏ success output, còn `*> $null` bỏ các stream có thể redirect. Khi chạy chương trình **native**, vẫn phải kiểm tra `$LASTEXITCODE`. Trong **Python**, `subprocess.DEVNULL` và `os.devnull` giúp chọn cách xử lý tương thích nền tảng.

Thiết bị rỗng là công cụ **định tuyến luồng**, **không phải cơ chế xử lý lỗi hay chứng minh thành công**. Với script, CI và công việc quản trị, hãy quyết định có chủ đích luồng nào được loại bỏ, luồng nào cần lưu log và cách kiểm tra mã thoát của chương trình.
