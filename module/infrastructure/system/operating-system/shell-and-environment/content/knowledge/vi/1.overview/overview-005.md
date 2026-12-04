# Luồng từ lệnh nhập vào đến chương trình được chạy

## 1. Mục tiêu bài học

Một dòng lệnh trông có vẻ đơn giản, chẳng hạn `cat report.txt` hoặc `Get-Content .\report.txt`, thực chất đi qua nhiều lớp của hệ thống trước khi tạo ra kết quả. Hiểu hành trình này giúp bạn biết **thành phần nào đang xử lý lệnh**, vì sao có thông báo “command not found”, vì sao dấu nháy làm thay đổi kết quả, và cách tìm lỗi khi chương trình không chạy như dự kiến.

Sau bài học, bạn có thể:

- Phân biệt **terminal**, **shell**, **hệ điều hành**, **tiến trình** và **chương trình**.
- Mô tả đường đi từ lúc người dùng nhấn Enter đến khi shell hiển thị lời nhắc tiếp theo.
- Giải thích việc shell phân tích cú pháp, mở rộng biến, tìm lệnh, thiết lập luồng vào/ra và gọi chương trình.
- Nhận biết sự khác nhau giữa lệnh nội bộ và chương trình bên ngoài, giữa Bash và PowerShell.
- Dựa vào vị trí phát sinh lỗi để lựa chọn cách kiểm tra phù hợp.

Đây là phần tổng quan của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, nơi bạn học cách làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát và script để tự động hóa công việc có thể kiểm tra được. Bài này tạo bản đồ chung cho những kỹ năng đó: các bài chuyên sâu sau sẽ đi vào từng khâu.

## 2. Những thành phần tham gia

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Terminal** | Nhận phím gõ, hiển thị ký tự và kết quả; cung cấp giao diện tương tác. | Windows Terminal, GNOME Terminal, terminal tích hợp trong IDE. |
| **Shell** | Đọc dòng lệnh, hiểu cú pháp riêng của nó và quyết định cách thực thi. | Bash, PowerShell, Zsh. |
| **Lệnh nội bộ** | Chức năng do chính shell cung cấp; nhiều lệnh được thực hiện mà không khởi tạo chương trình ngoài. | `cd` của Bash; `Set-Location` của PowerShell. |
| **Chương trình ngoài** | File thực thi hoặc script được shell gọi thông qua cơ chế của hệ điều hành. | `git`, `python`, `grep`, `ping`. |
| **Hệ điều hành** | Cung cấp cơ chế tiến trình, bộ nhớ, file, quyền và các luồng dữ liệu. | Linux, Windows, macOS. |
| **Tiến trình (process)** | Một phiên thực thi cụ thể của chương trình với định danh, trạng thái và tài nguyên. | Một lần chạy `python app.py`; hai lần chạy tạo hai tiến trình khác nhau. |

**Terminal không phải shell.** Bạn có thể mở PowerShell và Bash trong cùng một ứng dụng terminal, nhưng mỗi shell có cú pháp và quy tắc thực thi khác nhau. Tương tự, một shell có thể chạy trong terminal, trong script, hoặc được chương trình khác gọi mà không có cửa sổ terminal riêng.

Hãy hình dung vòng đời lệnh tương tác như sau:

```mermaid
flowchart TD
    A["Người dùng gõ lệnh và nhấn Enter"] --> B["Terminal chuyển dữ liệu nhập cho shell"]
    B --> C["Shell đọc và phân tích cú pháp"]
    C --> D["Mở rộng biểu thức và chuẩn bị đối số"]
    D --> E["Xác định lệnh và bố trí redirect / pipeline"]
    E --> F{"Lệnh do shell thực hiện?"}
    F -->|"Có"| G["Shell thực thi lệnh nội bộ"]
    F -->|"Không"| H["Shell yêu cầu hệ điều hành chạy chương trình"]
    H --> I["Tiến trình chạy và kết thúc"]
    G --> J["Shell thu thập kết quả và trạng thái"]
    I --> J
    J --> K["Terminal hiển thị kết quả, shell sẵn sàng nhận lệnh tiếp"]
```

Đây là mô hình khái quát. Một lệnh có thể gồm nhiều tiến trình trong pipeline; việc mở rộng biểu thức cũng có thể chạy lệnh phụ; shell có thể chạy lệnh nền và hiển thị lời nhắc khi công việc vẫn đang tiếp diễn.

## 3. Giai đoạn 1: shell nhận và phân tích dòng lệnh

Xét lệnh Bash:

```bash
printf 'Xin chào, %s\n' "$USER" > greeting.txt
```

Shell không gửi nguyên chuỗi này cho hệ điều hành để hệ điều hành “tự hiểu”. Trước hết, Bash đọc cấu trúc của lệnh:

- `printf` là tên lệnh.
- `'Xin chào, %s\n'` là đối số định dạng; dấu nháy đơn giữ nguyên nội dung bên trong.
- `"$USER"` là biểu thức lấy giá trị biến `USER` trong dấu nháy kép.
- `>` là toán tử chuyển hướng đầu ra; `greeting.txt` là đích nhận dữ liệu.

Ở ví dụ này, dấu `>` mang ý nghĩa với **shell**, không phải một đối số đưa vào `printf`. Shell sẽ mở file đích và nối luồng đầu ra đến file trước khi thực thi `printf`.

Tương đương về mục đích trong PowerShell có thể viết:

```powershell
$name = $env:USERNAME
"Xin chào, $name" | Set-Content -LiteralPath .\greeting.txt -Encoding utf8
```

PowerShell phân tích chuỗi, biến và pipeline theo ngữ pháp riêng. Lệnh `Set-Content` là cmdlet PowerShell; dữ liệu đi qua pipeline ở đây là đối tượng .NET và được ghi thành văn bản ở đích.

### Vì sao quoting quan trọng?

Trong Bash:

```bash
file='báo cáo tháng 12.txt'
printf '<%s>\n' "$file"
printf '<%s>\n' $file
```

Dòng đầu truyền **một đối số** chứa cả dấu cách. Dòng sau có thể bị Bash chia giá trị thành nhiều từ và mở rộng ký tự đại diện (`*`, `?`) nếu xuất hiện. Vì thế, khi truyền đường dẫn hoặc giá trị biến trong Bash, `"$file"` thường là cách an toàn.

Trong PowerShell:

```powershell
$file = 'báo cáo tháng 12.txt'
Get-Content -LiteralPath $file
```

Biến `$file` được truyền như một đối số cho cmdlet; PowerShell không áp dụng cơ chế tách từ của Bash cho biến như ví dụ trên. `-LiteralPath` yêu cầu cmdlet coi đường dẫn đúng theo ký tự đã cung cấp, không diễn giải ký tự đại diện. **Quoting và mở rộng giá trị phụ thuộc vào shell và cả loại lệnh được gọi**; không thể sao chép máy móc quy tắc từ Bash sang PowerShell.

## 4. Giai đoạn 2: mở rộng biểu thức và chuẩn bị đối số

Sau khi nhận diện cấu trúc, shell tính những phần cần mở rộng trước khi thực thi lệnh chính. Với Bash, những cơ chế phổ biến gồm:

| Cơ chế | Ví dụ | Tác dụng |
|---|---|---|
| Mở rộng biến | `"$HOME"` | Lấy giá trị của biến. |
| Thay thế lệnh | `"$(date +%Y)"` | Chạy lệnh phụ và dùng đầu ra của nó làm giá trị. |
| Mở rộng pathname | `*.txt` | Tìm các tên file khớp mẫu, nếu có. |
| Mở rộng dấu ngã | `~/notes` | Trong trường hợp phù hợp, thay `~` bằng thư mục home. |
| Tách từ | `$value` không có nháy | Có thể chia kết quả mở rộng thành nhiều đối số. |

Thứ tự mở rộng trong Bash có những quy tắc cụ thể và ngoại lệ theo ngữ cảnh; bảng trên chỉ chỉ ra *các việc có thể xảy ra*, không phải thứ tự đầy đủ của mọi loại mở rộng. Ví dụ, lệnh sau hiển thị hai lần thông tin khác nhau:

```bash
printf 'Năm hiện tại: %s\n' "$(date +%Y)"
```

Bash thực hiện `date +%Y` trong phần thay thế lệnh, lấy đầu ra, rồi dùng giá trị ấy khi gọi `printf`. Vì vậy, không phải lúc nào cũng chỉ có một lần thực thi trong một dòng lệnh.

PowerShell có các biểu thức như `$env:TEMP`, `$name`, `$(...)` và nội suy bên trong chuỗi nháy kép. Tuy nhiên, PowerShell xử lý đối số theo ngữ cảnh biểu thức/đối số và phân biệt cmdlet với chương trình native. Ví dụ:

```powershell
$year = (Get-Date).Year
Write-Output "Năm hiện tại: $year"
```

Ở cả hai shell, phải phân biệt **chuỗi người dùng gõ**, **biểu thức shell đã đánh giá** và **danh sách đối số thực tế** nhận bởi lệnh cuối cùng. Nhiều lỗi tưởng như “chương trình chạy sai” thực chất là đối số bị biến đổi trước khi chương trình bắt đầu.

## 5. Giai đoạn 3: shell xác định lệnh nào sẽ được chạy

Sau khi phân tích và mở rộng, shell cần tìm đối tượng ứng với tên lệnh. Tên `cd`, `git` hoặc `python` không tự nó cho biết chắc đây là lệnh nội bộ, hàm, alias hay chương trình ngoài.

Trong Bash, các cấu trúc ngôn ngữ và alias được xử lý trong giai đoạn phân tích phù hợp; khi thực thi một tên lệnh đơn giản không có dấu `/`, Bash thường tìm hàm shell, builtin rồi đến lệnh ngoài theo `PATH` (cùng với các quy tắc tra cứu riêng như bảng băm đường dẫn). Có thể kiểm tra bằng:

```bash
type -a cd
type -a printf
type -a git
command -v git
```

Trong PowerShell, thứ tự ưu tiên thường là **alias → function → cmdlet → lệnh ngoài**. `Get-Command` giúp biết đối tượng thực tế sẽ được gọi:

```powershell
Get-Command cd -All
Get-Command Get-Content
Get-Command git -All
```

### Vai trò của `PATH`

`PATH` là danh sách thư mục shell dùng để tìm **chương trình ngoài** khi người dùng chỉ nhập tên lệnh. Nó không chứa toàn bộ lệnh nội bộ của shell và không bảo đảm chương trình tìm thấy sẽ có quyền chạy.

```bash
# Bash: xem chuỗi PATH và nơi tìm thấy chương trình
printf '%s\n' "$PATH"
command -v python3

# Chạy file ở thư mục hiện tại bằng đường dẫn tương đối
./tool.sh
```

```powershell
# PowerShell: xem PATH theo từng mục
$env:Path -split [IO.Path]::PathSeparator
Get-Command python -All

# Chạy file trong thư mục hiện tại bằng đường dẫn tường minh
.\tool.exe
```

Trên Windows, việc tìm chương trình native còn liên quan đến phần mở rộng file và cơ chế của hệ điều hành (chẳng hạn `PATHEXT`). Trên hệ Unix, shell thường không tự tìm trong thư mục hiện tại nếu `.` không thuộc `PATH`; sử dụng `./tool` để chỉ rõ đường dẫn. PowerShell cũng yêu cầu chỉ rõ đường dẫn, ví dụ `.\tool.exe`, khi file không được tìm qua `PATH`.

Nếu hai thư mục trong `PATH` có chương trình trùng tên, vị trí và quy tắc tra cứu có thể khiến bạn gọi phiên bản khác với dự kiến. Vì thế, bước kiểm tra tên lệnh phải diễn ra **trước** bước kiểm tra logic bên trong chương trình.

## 6. Giai đoạn 4: shell thiết lập đầu vào, đầu ra và pipeline

Một tiến trình thường tương tác với ba luồng tiêu chuẩn:

| Luồng | Số mô tả file thường dùng ở Unix | Ý nghĩa |
|---|---:|---|
| `stdin` | `0` | Dữ liệu đầu vào. |
| `stdout` | `1` | Kết quả thông thường. |
| `stderr` | `2` | Thông báo lỗi/chẩn đoán. |

Theo mặc định, nhiều lệnh tương tác nhận dữ liệu từ terminal và in kết quả ra terminal. Shell có thể kết nối lại các luồng ấy với file hoặc lệnh khác:

```bash
printf 'alpha\nbeta\n' | grep beta > selected.txt
```

Bash thiết lập một đường ống nối `stdout` của `printf` với `stdin` của `grep`. `stdout` của `grep` được nối tới `selected.txt`, nên kết quả không hiển thị trực tiếp lên terminal. Trong pipeline thông thường, các thành phần có thể chạy đồng thời; shell tổ chức luồng dữ liệu giữa chúng.

Phân tách kết quả và lỗi trong Bash:

```bash
bash -c 'printf "OK\n"; printf "Loi minh hoa\n" >&2' > output.txt 2> error.txt
```

`>` chuyển `stdout`, còn `2>` chuyển `stderr`. Toán tử `2>&1` nghĩa là đưa luồng lỗi tới đích mà `stdout` **đang trỏ tới tại thời điểm xử lý**. Vì vậy, thứ tự các phép chuyển hướng có thể thay đổi kết quả:

```bash
some-command > combined.txt 2>&1   # cả stdout và stderr vào file
some-command 2>&1 > output.txt     # stderr giữ đích stdout cũ
```

Hai dòng trên chỉ minh họa cách nối luồng; thay `some-command` bằng lệnh thực tế khi thử nghiệm.

PowerShell có điểm khác căn bản: pipeline giữa các **cmdlet** truyền đối tượng .NET, không chỉ chuỗi byte. Ví dụ:

```powershell
Get-Process | Where-Object CPU -GT 1 | Select-Object -First 3 Name, CPU
```

Mỗi phần nhận đối tượng có thuộc tính như `Name` và `CPU`. Khi PowerShell gọi chương trình native như `git`, đầu ra chuẩn của chương trình là văn bản/byte được chuyển đổi theo cơ chế giao tiếp native; nó không tự trở thành các đối tượng tiến trình có cấu trúc. PowerShell còn có những *stream* riêng cho output, error, warning, verbose và debug; không nên áp quy tắc file descriptor Unix cho tất cả các stream PowerShell.

## 7. Giai đoạn 5: lệnh nội bộ chạy hoặc hệ điều hành tạo tiến trình

**Lệnh nội bộ:** Với Bash, `cd` thay đổi thư mục làm việc của chính phiên shell hiện tại. Nếu `cd` chỉ chạy trong một tiến trình con độc lập rồi tiến trình đó kết thúc, thư mục của phiên shell cha sẽ không đổi. Đây là ví dụ điển hình về lý do lệnh nội bộ tồn tại.

```bash
pwd
cd /tmp
pwd
```

Trong PowerShell, `Set-Location` cũng thay đổi vị trí làm việc của phiên PowerShell. Một cmdlet thực thi trong môi trường PowerShell, không đồng nghĩa mỗi lần gọi cmdlet phải tạo một tiến trình hệ điều hành mới.

**Chương trình ngoài:** Shell phải nhờ hệ điều hành khởi động chương trình, chuẩn bị tài nguyên và truyền đối số/môi trường cần thiết. Trên các hệ Unix, shell thường dùng mô hình tạo tiến trình con rồi gọi một hàm thuộc họ `exec` để nạp chương trình (cũng có thể dùng cơ chế tối ưu khác như `posix_spawn`). Trên Windows, cơ chế tạo tiến trình native thường thông qua `CreateProcess` và các API liên quan. Đây là hai mô hình triển khai khác nhau; không nên mô tả PowerShell trên Windows bằng cách giả định luôn có `fork()`.

Tiến trình mới thường nhận:

- Một chương trình cần thực thi và danh sách đối số đã được shell chuẩn bị.
- Thư mục làm việc hiện tại, các biến môi trường được truyền cho tiến trình con, thông tin quyền và các tài nguyên cần thiết.
- Kết nối `stdin`, `stdout`, `stderr` hoặc các handle/stream tương ứng.

Hệ điều hành kiểm tra quyền và định dạng file, bố trí không gian địa chỉ/bộ nhớ, nạp mã thực thi và thư viện cần thiết, rồi lập lịch để chương trình chạy. Một file script có thể cần trình thông dịch phù hợp: với Bash, dòng `#!/usr/bin/env bash` trong script có thể chỉ định trình thông dịch khi file được thực thi trực tiếp trên Unix; dùng `bash ./script.sh` thì người dùng đã gọi Bash rõ ràng.

Phân biệt **chương trình** và **tiến trình**: `/usr/bin/python3` là file chương trình; mỗi lần chạy `python3 app.py` có thể tạo một tiến trình mới. Một tiến trình có thể tạo tiến trình con; ngược lại, một shell builtin có thể chạy mà không tạo tiến trình ngoài độc lập.

## 8. Giai đoạn 6: chương trình hoàn thành, shell nhận trạng thái

Khi chương trình kết thúc, hệ điều hành ghi nhận trạng thái kết thúc để tiến trình cha (thường là shell) có thể thu thập. Shell đang chạy lệnh foreground thông thường đợi chương trình hoàn thành rồi mới trả về lời nhắc; với lệnh nền, shell có thể tiếp tục nhận lệnh trước khi công việc kết thúc.

Trong Bash, kiểm tra trạng thái của lệnh **ngay sau khi chạy**:

```bash
grep 'missing-pattern' /dev/null
printf 'Exit status: %s\n' "$?"
```

`$?` lưu trạng thái của lệnh vừa hoàn thành: theo quy ước, `0` thường có nghĩa thành công; số khác `0` biểu thị điều kiện không thành công và phải được diễn giải theo lệnh. Với `grep`, `1` nghĩa là không có dòng khớp, khác với lỗi thao tác thường có trạng thái `2`. Trong Bash, mã `127` thường là không tìm thấy lệnh, còn `126` thường là tìm thấy nhưng không thể thực thi. Đây là cách Bash báo lỗi, không phải bộ mã chung bắt buộc cho mọi chương trình.

Đối với pipeline Bash, mặc định trạng thái pipeline là trạng thái của lệnh cuối; tùy chọn `pipefail` thay đổi quy tắc đó:

```bash
set -o pipefail
producer | consumer
printf 'Pipeline status: %s\n' "$?"
```

`producer` và `consumer` là tên giữ chỗ; khi thực hành, thay bằng các lệnh thực. Để xem trạng thái của từng phần trong pipeline Bash, có thể dùng mảng `PIPESTATUS` ngay sau pipeline, trước khi chạy một lệnh khác.

Trong PowerShell, cần phân biệt:

```powershell
git --version
$commandSucceeded = $?        # lưu ngay trạng thái thành công của lệnh vừa chạy
$nativeExitCode = $LASTEXITCODE # lưu mã thoát của chương trình native
Write-Output "PowerShell success: $commandSucceeded; native exit code: $nativeExitCode"
```

Đoạn trên lưu `$?` ngay sau `git --version` vì mọi lệnh PowerShell tiếp theo có thể thay đổi nó. `$LASTEXITCODE` đặc biệt có ích với chương trình native, trong khi `$?` là biến trạng thái lệnh của PowerShell và không phải bản sao tổng quát của mã thoát hệ điều hành. Những lỗi không kết thúc của cmdlet còn chịu ảnh hưởng từ quy tắc xử lý lỗi PowerShell.

Một nhầm lẫn thường gặp: **in ra thông báo “error” không bảo đảm mã thoát khác 0**; chương trình tự quyết định báo gì ra stderr và mã trạng thái nào khi kết thúc. Tự động hóa đáng tin cậy phải quan sát cả đầu ra, đầu ra lỗi và trạng thái kết thúc phù hợp với loại lệnh.

## 9. Theo dõi một lệnh từ đầu đến cuối

Thực hành trong một thư mục thử nghiệm, với Bash:

```bash
name='Lan'
printf 'Xin chào, %s\n' "$name" > hello.txt
cat hello.txt
printf 'Exit status: %s\n' "$?"
```

Điều gì xảy ra?

1. Shell nhận lệnh gán `name='Lan'` và lưu biến trong phiên Bash.
2. Shell phân tích `printf`, nhận đối số định dạng và mở rộng `"$name"` thành `Lan`.
3. Bash xử lý `> hello.txt` bằng cách mở/tạo file và nối `stdout` tới file; file cũ cùng tên sẽ bị ghi đè.
4. `printf` thường là builtin của Bash nên có thể thực thi ngay trong shell (với chuyển hướng được áp dụng tạm thời).
5. `cat` là chương trình ngoài phổ biến: Bash tìm theo `PATH`, gọi chương trình và để chương trình đọc `hello.txt` rồi ghi nội dung ra terminal.
6. Bash nhận trạng thái từ `cat`; dòng `printf` cuối cùng in lại trạng thái đó trước khi giá trị `$?` bị thay đổi bởi lệnh mới.

Thực hành cùng mục tiêu trong PowerShell:

```powershell
$name = 'Lan'
"Xin chào, $name" | Set-Content -LiteralPath .\hello.txt -Encoding utf8
Get-Content -LiteralPath .\hello.txt
$succeeded = $?
Write-Output "Lệnh đọc file thành công: $succeeded"
```

Tại đây, `Set-Content` và `Get-Content` là cmdlet của PowerShell; việc đọc và ghi file diễn ra trong môi trường PowerShell. `$?` được lưu ngay sau `Get-Content` để phản ánh lệnh cần kiểm tra. Cả hai ví dụ cùng tạo và đọc `hello.txt` nhưng đi qua cơ chế parsing và pipeline khác nhau.

## 10. Định vị lỗi theo giai đoạn

| Triệu chứng | Nơi cần kiểm tra trước | Công cụ gợi ý |
|---|---|---|
| Shell báo cú pháp sai hoặc thiếu dấu nháy | Giai đoạn phân tích lệnh; dấu nháy, dấu ngoặc, ký tự escape. | Đọc lại đúng cú pháp của Bash hoặc PowerShell. |
| Tên lệnh không được nhận diện | Tên lệnh, alias/function, `PATH`, thư mục hiện tại. | Bash: `type -a ten-lenh`; PowerShell: `Get-Command ten-lenh -All`. |
| Chạy nhầm phiên bản chương trình | Thứ tự tìm lệnh và `PATH`. | Kiểm tra tất cả kết quả `type -a` hoặc `Get-Command -All`. |
| Có file nhưng không chạy được | Quyền thực thi, định dạng file, shebang/trình thông dịch, chính sách chạy script phù hợp. | Unix: `ls -l ./script.sh`; PowerShell: `Get-ExecutionPolicy`. |
| Đường dẫn chứa dấu cách bị chia thành nhiều đối số | Quoting và bước chuẩn bị đối số. | Bash: đặt biến trong `"..."`; PowerShell: dùng `-LiteralPath` khi phù hợp. |
| Lệnh chạy nhưng file kết quả rỗng hoặc không thấy trên terminal | Redirect, đầu ra của pipeline, thư mục làm việc. | Kiểm tra `pwd`/`Get-Location`, dấu `>`, `2>`, pipeline. |
| Chương trình báo lỗi mặc dù lệnh đã được tìm thấy | Logic chương trình, tham số, quyền truy cập tài nguyên, `stderr`, mã thoát. | Bash: `$?`; PowerShell native: `$LASTEXITCODE`. |
| Script dừng/tiếp tục ngoài dự kiến | Quy tắc xử lý lỗi, trạng thái pipeline, foreground/background. | Bash: `set -o pipefail`; PowerShell: `$ErrorActionPreference` và xử lý lỗi thích hợp. |

Khi chẩn đoán, hãy làm theo một chuỗi câu hỏi ngắn: **Shell đã hiểu dòng lệnh chưa? Đối số cuối cùng là gì? Tên lệnh được ánh xạ tới đâu? Hệ điều hành có cho phép chạy không? Dữ liệu đã đi vào luồng nào? Trạng thái kết thúc là gì?** Cách kiểm tra theo thứ tự này tránh sửa sai nhầm tầng.

## 11. Một số giới hạn và thực hành an toàn

- **Đường dẫn và quoting:** Dữ liệu có khoảng trắng, dấu nháy hoặc ký tự đặc biệt phải được xử lý theo quy tắc của shell đang dùng. Khi xây dựng script, truyền dữ liệu qua đối số/biến thay vì ghép chuỗi rồi đưa cho `eval` (Bash) hoặc `Invoke-Expression` (PowerShell).
- **Môi trường tiến trình:** Biến môi trường mà tiến trình con nhận được thường được kế thừa từ tiến trình cha tại thời điểm khởi chạy. Thay đổi biến trong tiến trình con không tự sửa môi trường của shell cha.
- **Quyền và vị trí chương trình:** Một chương trình được tìm thấy qua `PATH` chưa chắc đáng tin cậy hoặc có quyền chạy. Với tác vụ quan trọng, kiểm tra đường dẫn thực tế trước khi thực thi.
- **Chuyển hướng có tác dụng lên file:** Toán tử `>` có thể tạo hoặc ghi đè file trước khi lệnh thực thi xong. Chỉ sử dụng tên file thử nghiệm khi đang học cách redirect.
- **Lệnh nội bộ không phải lúc nào cũng chạy trong shell cha:** Subshell, nhóm lệnh và pipeline có thể làm thay đổi môi trường thực thi. Đừng mặc định biến hoặc thư mục được sửa bên trong pipeline sẽ còn nguyên ngoài pipeline.
- **Cú pháp phụ thuộc nền tảng:** `./tool.sh` của Bash và `.\tool.ps1` của PowerShell thể hiện cùng ý tưởng “đường dẫn tương đối” nhưng có cách chạy, kiểm tra quyền và môi trường khác nhau.

## 12. Câu hỏi tự kiểm tra

1. Khi gõ `cd ..` trong Bash, vì sao shell không cần chạy một chương trình ngoài để thay đổi thư mục hiện tại?
2. Trong `printf '%s\n' "$HOME" > path.txt`, phần nào do shell xử lý và phần nào là đối số của `printf`?
3. Tại sao lệnh `tool` có thể báo không tìm thấy, trong khi file `tool` tồn tại ngay ở thư mục hiện tại?
4. Hai lệnh `cmd > a.txt 2>&1` và `cmd 2>&1 > a.txt` có tương đương không? Hãy giải thích bằng cách nối `stdout` và `stderr`.
5. Vì sao `Get-Process | Where-Object ...` của PowerShell khác với `ps | grep ...` của Bash dù đều dùng dấu `|`?
6. Một chương trình in ra lỗi rồi trả mã thoát `0`. Vì sao script chỉ kiểm tra mã thoát có thể xem thao tác ấy là thành công?

**Gợi ý đáp án:** (1) `cd` cần đổi trạng thái shell hiện tại; (2) shell mở rộng biến và redirect, còn `printf` nhận chuỗi định dạng và giá trị; (3) thư mục hiện tại có thể không nằm trong `PATH`, nên phải chỉ rõ `./tool`; (4) không, vì việc nhân bản đích luồng phụ thuộc thứ tự; (5) PowerShell truyền đối tượng qua cmdlet còn Bash thường truyền luồng byte; (6) vì mã thoát do chương trình quyết định và `0` thường được coi là thành công.

Khi nắm được hành trình **nhập lệnh → phân tích → mở rộng → tìm lệnh → thiết lập luồng → thực thi → thu thập trạng thái**, bạn có thể suy luận hành vi của shell trước khi viết script phức tạp, và biết nên kiểm tra điểm nào khi tự động hóa gặp lỗi.
