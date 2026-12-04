# Khác biệt phân biệt hoa thường giữa các nền tảng

Một script chạy tốt trên Windows nhưng lại báo thiếu biến môi trường khi chuyển sang Linux. Bạn kiểm tra và thấy ứng dụng đọc `APP_MODE`, trong khi cấu hình đã đặt `app_mode`. Trên Windows, sự khác biệt về chữ hoa và chữ thường trong **tên biến môi trường** thường không làm thay đổi kết quả tra cứu. Trên Linux và macOS, đây thường là **hai tên biến khác nhau**. Sự khác biệt nhỏ về cách viết có thể khiến chương trình nhận sai cấu hình, không tìm được công cụ hoặc chạy với giá trị mặc định ngoài dự kiến.

Trong chương **Biến môi trường** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, việc hiểu quy tắc phân biệt chữ hoa và chữ thường giúp bạn sử dụng shell, đường dẫn, quoting, `PATH`, luồng vào ra, pipeline, mã thoát và script nhất quán giữa các nền tảng. Bài học tập trung vào cách hệ điều hành, Bash, PowerShell và chương trình con nhìn nhận tên biến; đồng thời hướng dẫn cách kiểm tra thực tế thay vì đoán dựa trên môi trường quen thuộc.

Sau bài học, bạn có thể:

- Phân biệt **tên biến** với **giá trị biến**, và giải thích chính xác quy tắc phân biệt hoa thường trên Windows, Linux và macOS.
- Hiểu vì sao `PATH`, `Path` và `path` có thể cho kết quả khác nhau theo hệ điều hành và shell.
- Thực nghiệm bằng Bash, PowerShell và Python để quan sát tên biến được truyền đến tiến trình con.
- Chẩn đoán lỗi cấu hình khi chuyển script giữa Windows, WSL, container Linux, máy chủ Unix và CI/CD.
- Áp dụng quy ước đặt tên nhất quán, kiểm tra biến bắt buộc và tránh xung đột tên chỉ khác chữ hoa/chữ thường.

## 1. Phân biệt hoa thường áp dụng cho điều gì?

Khi nói một hệ thống **phân biệt hoa thường** (*case-sensitive*), ta cần nêu rõ đang so sánh loại dữ liệu nào. Trong bài này, đối tượng chính là **tên biến môi trường** (*environment variable name*).

Giả sử một tiến trình đọc biến `APP_MODE`:

```text
APP_MODE=development
app_mode=production
App_Mode=testing
```

Ba dòng thể hiện các cặp tên và giá trị. Câu hỏi là hệ thống sẽ xem `APP_MODE`, `app_mode` và `App_Mode` là **cùng một tên** hay **ba tên riêng**.

Đừng nhầm ba phạm vi sau:

| Phạm vi | Ví dụ | Điều quyết định cách phân biệt |
| --- | --- | --- |
| **Tên biến môi trường** | `APP_MODE` và `app_mode` | Quy tắc môi trường của nền tảng và API được dùng |
| **Giá trị biến** | `APP_MODE=Prod` và `APP_MODE=prod` | Ứng dụng diễn giải chuỗi như thế nào |
| **Đường dẫn tệp** | `Report.txt` và `report.txt` | Hệ điều hành, hệ thống tệp và cấu hình nơi lưu dữ liệu |

Ngay cả khi môi trường Windows xem hai **tên biến** là tương đương, điều đó **không** có nghĩa ứng dụng bắt buộc phải coi hai **giá trị** `Prod` và `prod` là tương đương. Tương tự, quy tắc đặt tên tệp không quyết định quy tắc của tên biến môi trường.

## 2. Quy tắc tổng quát trên các nền tảng

| Môi trường | Tên biến `APP_MODE` và `app_mode` | Ghi chú thực tế |
| --- | --- | --- |
| Windows với API môi trường thông thường | Thường được xem là cùng một tên, không phân biệt hoa thường | `Path` và `PATH` thường truy xuất cùng biến |
| Linux và nhiều hệ Unix | Là hai tên khác nhau, phân biệt hoa thường | Có thể cùng tồn tại với hai giá trị độc lập |
| macOS trong môi trường tiến trình kiểu Unix | Là hai tên khác nhau, phân biệt hoa thường | Không phụ thuộc việc ổ đĩa có phân biệt hoa thường hay không |
| Bash chạy trên Unix/Linux/macOS | Tên biến Bash phân biệt hoa thường | `$APP_MODE` khác `$app_mode` |
| PowerShell chạy trên Windows | Truy cập biến môi trường thường không phân biệt hoa thường | `$env:APP_MODE` và `$env:app_mode` tham chiếu cùng tên |
| PowerShell chạy trên Linux/macOS | Truy cập biến môi trường phân biệt hoa thường | Hai cách viết có thể cho hai giá trị khác nhau |

Bảng mô tả hành vi thông thường của môi trường tiến trình. Các chương trình hoặc thư viện có thể áp dụng quy tắc bổ sung khi nhận cấu hình. Ví dụ, một ứng dụng có thể cố ý chuẩn hóa tên biến do nó đọc; điều này là logic của ứng dụng, không biến quy tắc Unix thành không phân biệt hoa thường.

## 3. Vì sao trên Linux và macOS tên biến phân biệt hoa thường?

Trên Linux và các môi trường Unix thông dụng, môi trường tiến trình gồm những cặp tên–giá trị được truyền cho chương trình. Khi tìm biến theo tên, chương trình thường so khớp tên **theo đúng chuỗi ký tự**. Vì vậy `SERVICE_PORT` và `service_port` là hai tên khác nhau.

Trong một terminal Bash trên Linux, thử:

```bash
export LESSON_CASE_009='UPPER'
export lesson_case_009='lower'

printf 'Tên viết hoa: %s\n' "$LESSON_CASE_009"
printf 'Tên viết thường: %s\n' "$lesson_case_009"
```

Đầu ra dự kiến:

```text
Tên viết hoa: UPPER
Tên viết thường: lower
```

Hai biến tồn tại song song và có thể mang hai giá trị khác nhau. Khi không cần dùng nữa, có thể xóa chúng khỏi phiên Bash thử nghiệm:

```bash
unset LESSON_CASE_009 lesson_case_009
```

Quy tắc này cũng áp dụng cho tên biến mà chương trình con đọc bằng các API môi trường thông thường. Nếu chương trình chỉ tìm `LESSON_CASE_009` thì việc đặt riêng `lesson_case_009` không đủ.

> Thực hành trên một phiên terminal thử nghiệm và dùng các biến có tiền tố riêng như `LESSON_CASE_009`. Tránh đổi trực tiếp những biến quan trọng như `PATH` chỉ để thử nghiệm phân biệt hoa thường.

## 4. Quan sát chính xác bằng `env` và `printenv` trên Unix

Trong môi trường Unix có `env` và `printenv`, bạn có thể quan sát hai tên biến bằng cách truyền chúng tạm thời cho một chương trình:

```bash
env LESSON_CASE_009=UPPER lesson_case_009=lower \
    printenv LESSON_CASE_009

env LESSON_CASE_009=UPPER lesson_case_009=lower \
    printenv lesson_case_009
```

Kết quả lần lượt là `UPPER` và `lower`. Cách dùng `env` này chỉ định giá trị cho lời gọi chương trình con, nên không phải thay đổi biến vĩnh viễn trong cấu hình tài khoản.

Nếu chỉ tạo biến Bash mà **không export**, chương trình ngoài thường không nhận được:

```bash
LESSON_CASE_009=UPPER
printf '%s\n' "$LESSON_CASE_009"
printenv LESSON_CASE_009
```

Trong phiên chưa export biến này trước đó, lệnh `printf` hiển thị `UPPER`, nhưng `printenv` có thể không in gì. Đó là khác biệt giữa **biến shell** và **biến môi trường được chuyển cho tiến trình con**. Phân biệt này độc lập với câu chuyện hoa thường: một chương trình có thể không thấy biến vì nó chưa được export, ngay cả khi tên viết chính xác.

## 5. Trên Windows, tên biến môi trường thường không phân biệt hoa thường

Với các API môi trường Windows thông thường, `APP_MODE`, `app_mode` và `App_Mode` thường là cách viết khác nhau của **cùng một tên biến**. Gán lại biến bằng cách viết khác có thể thay thế giá trị trước đó.

Thử trong một phiên PowerShell **trên Windows**:

```powershell
$env:LESSON_CASE_009 = 'UPPER'
$env:lesson_case_009 = 'lower'

Write-Output "Tên viết hoa: $env:LESSON_CASE_009"
Write-Output "Tên viết thường: $env:lesson_case_009"

Remove-Item Env:LESSON_CASE_009 -ErrorAction SilentlyContinue
```

Kết quả thông thường trên Windows:

```text
Tên viết hoa: lower
Tên viết thường: lower
```

Giá trị được gán sau đã ghi đè giá trị trước, do hai cách viết tên cùng tham chiếu một biến trong môi trường Windows. Đây chỉ là thay đổi của **tiến trình PowerShell hiện tại** và các tiến trình được khởi chạy sau đó nếu chúng kế thừa môi trường ấy; nó không tự cập nhật mọi ứng dụng đang chạy.

Trong Command Prompt (`cmd.exe`), cách tra cứu biến môi trường bằng cú pháp phần trăm cũng thường không phân biệt hoa thường:

```bat
set LESSON_CASE_009=UPPER
set lesson_case_009=lower
echo %LESSON_CASE_009%
echo %lesson_case_009%
set LESSON_CASE_009=
```

Trong một phiên `cmd.exe` riêng, hai lệnh `echo` thường cùng in `lower`. Lệnh `set NAME=` cuối xóa biến khỏi môi trường của phiên Command Prompt đó.

Điều này không có nghĩa mọi API hay thư viện đều mô phỏng một hệ biến không phân biệt hoa thường trong bộ nhớ. Nếu một ứng dụng tự đọc cấu hình JSON, YAML hay một tập key–value riêng, quy tắc so sánh khóa tùy vào chính ứng dụng.

## 6. Chính PowerShell có thể hoạt động khác nhau giữa Windows và Unix

PowerShell là shell đa nền tảng, nhưng cách truy cập **biến môi trường** đi theo quy tắc nền tảng nơi nó đang chạy.

Đoạn lệnh sau có thể chạy trên PowerShell ở cả Windows, Linux và macOS:

```powershell
$env:LESSON_CASE_009 = 'UPPER'
$env:lesson_case_009 = 'lower'

Write-Output "Upper = $env:LESSON_CASE_009"
Write-Output "Lower = $env:lesson_case_009"

Remove-Item Env:LESSON_CASE_009 -ErrorAction SilentlyContinue
Remove-Item Env:lesson_case_009 -ErrorAction SilentlyContinue
```

Kết quả dự kiến:

| Nền tảng chạy PowerShell | Upper | Lower |
| --- | --- | --- |
| Windows | `lower` | `lower` |
| Linux/macOS | `UPPER` | `lower` |

Vì vậy, **cùng một script PowerShell** có thể mang ý nghĩa khác nhau khi chuyển nền tảng. Khi lập trình đa nền tảng, không nên suy luận rằng “dùng PowerShell thì tên biến luôn không phân biệt hoa thường”.

Cũng cần phân biệt biến PowerShell thông thường `$name` với biến môi trường `$env:NAME`. Cơ chế phạm vi và biến nội bộ của PowerShell không được dùng để thay thế quy tắc truy cập môi trường tiến trình theo từng hệ điều hành.

## 7. Bash phân biệt hoa thường ngay trong tên biến của shell

Không chỉ biến môi trường đã export, **biến của Bash** cũng có tên phân biệt hoa thường:

```bash
UserLabel='Alice'
userlabel='Bob'

printf '%s\n' "$UserLabel"
printf '%s\n' "$userlabel"
```

Kết quả:

```text
Alice
Bob
```

Trong Bash, `$UserLabel` và `$userlabel` là hai tham chiếu khác nhau. Điều này đúng ngay cả trước khi bạn dùng `export`. Nếu muốn truyền biến vào môi trường của chương trình con, cần export **đúng tên**:

```bash
export UserLabel
export userlabel
```

Chú ý: **Bash trên Windows qua lớp tương thích** có thể nằm ở giao điểm của quy tắc biến Bash và môi trường tiến trình Windows. Đừng giả định môi trường con sẽ giống hệt Bash chạy trên Linux; hãy kiểm tra môi trường thực tế được chương trình nhận và cách lớp tương thích chuyển đổi biến.

## 8. Phân biệt tên biến với giá trị biến

Giả sử ứng dụng nhận biến `APP_MODE`:

```text
APP_MODE=Production
```

Ngay cả trên Windows, nơi `app_mode` có thể tham chiếu cùng tên biến, **giá trị** `Production` vẫn là một chuỗi mà ứng dụng quyết định cách xử lý. Nếu ứng dụng chỉ chấp nhận chính xác `production`, giá trị viết hoa chữ `P` có thể không hợp lệ.

Ví dụ Python:

```python
import os

mode = os.environ.get("APP_MODE", "development")
if mode == "production":
    print("Chế độ production")
else:
    print("Chế độ khác")
```

Trong ví dụ này, phép so sánh `mode == "production"` của Python phân biệt hoa thường. Nếu giá trị là `Production`, nhánh kiểm tra không khớp, bất kể hệ điều hành.

Nếu ứng dụng có chủ đích cho phép giá trị không phân biệt hoa thường, nó có thể chuẩn hóa **giá trị** trước khi so sánh, chẳng hạn `mode.lower()`. Cần thực hiện điều đó theo hợp đồng cấu hình của ứng dụng; không nên tự ý chuẩn hóa những giá trị như mật khẩu, token, đường dẫn hoặc định danh mà chữ hoa/thường mang ý nghĩa.

## 9. Biến `PATH` và `Path`: ví dụ quan trọng nhất

`PATH` là biến môi trường được shell và nhiều cơ chế tìm chương trình sử dụng để tra cứu thư mục chứa tệp thực thi. Trên Linux và macOS, hệ thống thường quan tâm chính xác đến biến tên `PATH`.

Trong Bash trên Unix:

```bash
printf 'PATH=%s\n' "$PATH"
printf 'path=%s\n' "$path"
```

Hai dòng tham chiếu **hai tên khác nhau**. `path` có thể chưa được đặt nên dòng thứ hai rỗng; nó không tự trở thành tên thay thế cho `PATH`. Một số shell khác có biến đặc biệt riêng hoặc cơ chế liên kết tên, nhưng không nên áp đặt quy tắc đó cho Bash.

Trong PowerShell trên Windows:

```powershell
$env:PATH
$env:Path
$env:path
```

Các cách viết này thường truy xuất cùng biến môi trường. Windows thường hiển thị tên biến dưới dạng `Path` trong một số giao diện, nhưng bạn vẫn có thể truy cập bằng `PATH`.

Vì sao điều này quan trọng? Trên Linux, lệnh:

```bash
path='/opt/my-tools'
export path
```

**không** thay đổi biến `PATH` mà Bash dùng để tìm chương trình. Một script cấu hình nhầm `path` thay vì `PATH` có thể khiến công cụ vẫn không được tìm thấy, dù lệnh gán và export không báo lỗi.

Để kiểm tra chương trình nào đang được tìm:

```bash
# Bash
type -a git
```

```powershell
# PowerShell
Get-Command git -All
```

Kết quả còn phụ thuộc alias, hàm, lệnh nội bộ và các cơ chế phân giải riêng của shell; không nên coi mọi kết quả đều là đường dẫn một tệp thực thi.

## 10. Xem tên biến đang tồn tại mà không dựa vào suy đoán

Trên Bash/Unix, có thể kiểm tra đúng từng tên:

```bash
printenv APP_MODE
printenv app_mode
```

Nếu một lệnh không có đầu ra, có thể tên tương ứng chưa được export hoặc không tồn tại. Tránh chỉ dựa vào việc chương trình in chuỗi trống: biến vắng mặt và biến có giá trị rỗng có thể khác nhau đối với ứng dụng.

Trong PowerShell, liệt kê tên biến:

```powershell
Get-ChildItem Env: |
    Where-Object { $_.Name -like '*MODE*' } |
    Select-Object Name
```

Đoạn lệnh này chỉ in **tên biến**, giảm nguy cơ vô tình lộ giá trị nhạy cảm. Toán tử `-like` của PowerShell mặc định so khớp mẫu không phân biệt hoa thường; nếu cần kiểm tra sự khác biệt tên hoa/thường trên Linux/macOS, có thể dùng `-clike` (case-sensitive), chẳng hạn `$_.Name -clike '*MODE*'`.

Khi cần xem một giá trị cụ thể, giới hạn đầu ra ở biến không chứa bí mật:

```powershell
$env:APP_MODE
```

Đọc biến qua `$env:...` giúp biết giá trị trong môi trường của PowerShell hiện tại. Nó không chứng minh một tiến trình khởi chạy từ nhánh Run/Debug khác của IDE đã nhận cùng biến đó.

## 11. Kiểm tra bên trong chương trình bằng Python

Để biết một tiến trình con nhận những biến nào, có thể kiểm tra ngay trong chương trình. Python là ví dụ thuận tiện vì có thể đọc môi trường qua `os.environ`.

Tạo tệp `case_env_probe.py`:

```python
import os
import platform

names = ("LESSON_CASE_009", "lesson_case_009")
print("Platform:", platform.system())
for name in names:
    value = os.environ.get(name)
    print(f"{name} -> {value!r}")
```

Trong Bash trên Linux/macOS, thử truyền **hai biến khác tên** cho đúng một tiến trình:

```bash
env LESSON_CASE_009=UPPER lesson_case_009=lower \
    python3 case_env_probe.py
```

Kết quả điển hình:

```text
Platform: Linux
LESSON_CASE_009 -> 'UPPER'
lesson_case_009 -> 'lower'
```

Nếu chạy trên macOS, dòng nền tảng thường là `Darwin`, nhưng hai giá trị vẫn khác nhau.

Trong PowerShell trên Windows:

```powershell
$env:LESSON_CASE_009 = 'UPPER'
$env:lesson_case_009 = 'lower'
python .\case_env_probe.py
Remove-Item Env:LESSON_CASE_009 -ErrorAction SilentlyContinue
```

Kết quả điển hình:

```text
Platform: Windows
LESSON_CASE_009 -> 'lower'
lesson_case_009 -> 'lower'
```

Trong Python trên Windows, việc truy cập `os.environ` thường tuân theo quy tắc tên biến không phân biệt hoa thường của môi trường Windows. Trên Unix, hai tên có thể cùng tồn tại. Nếu không có Python, bạn có thể dùng một chương trình khác có khả năng in giá trị biến môi trường từ chính tiến trình con.

**Giới hạn của thí nghiệm:** Giá trị cuối cùng còn tùy cách môi trường được truyền, phiên bản runtime và cách chương trình được khởi chạy. Mục tiêu là kiểm chứng **môi trường quan sát từ tiến trình con**, không xem đầu ra của một shell là đại diện cho mọi tác vụ chạy trong IDE.

## 12. Windows host, WSL và container Linux không có cùng quy tắc

Nhiều người sử dụng Windows nhưng chạy lệnh qua WSL, Docker hoặc kết nối SSH vào máy Linux. Trong các trường hợp đó, môi trường thực tế của tiến trình có thể **không phải môi trường Windows**:

| Nơi chương trình thực thi | Quy tắc cần kỳ vọng | Điều nên kiểm tra |
| --- | --- | --- |
| PowerShell/cmd chạy trực tiếp trên Windows | Tên biến môi trường thường không phân biệt hoa thường | `$env:APP_MODE` hoặc `%APP_MODE%` |
| Bash trong một bản phân phối WSL Linux | Môi trường tiến trình Linux phân biệt hoa thường | `printenv APP_MODE` và `printenv app_mode` |
| Ứng dụng trong container Linux | Môi trường bên trong container Linux phân biệt hoa thường | Biến thực tế được truyền khi tạo container |
| Shell trên máy Linux qua SSH | Môi trường Unix của phiên từ xa phân biệt hoa thường | Biến đã được cấp/cho phép chuyển sang phiên đó |
| PowerShell trên macOS | Môi trường tiến trình kiểu Unix phân biệt hoa thường | `$env:APP_MODE` và `$env:app_mode` |

Ví dụ: một script chạy bằng PowerShell trên Windows có thể truy cập `$env:APP_MODE` dù ứng dụng khởi tạo đã đặt `app_mode`. Nhưng nếu chuyển script đó sang PowerShell chạy **bên trong container Linux**, tham chiếu `$env:APP_MODE` có thể rỗng khi container chỉ được cấp biến `app_mode`.

Đừng suy ra quy tắc dựa trên tên cửa sổ terminal hoặc hệ điều hành của máy đang hiển thị IDE. Hãy xác định **nơi tiến trình thực sự đang chạy**.

## 13. Cấu hình CI/CD có thể che giấu lỗi hoa thường

Trong một pipeline CI/CD, biến môi trường có thể được cấp bởi nền tảng CI, bộ thực thi (runner), job, container hoặc script khởi tạo. Cùng một cấu hình có thể hoạt động khác nhau khi runner đổi từ Windows sang Linux.

Tình huống minh họa:

1. Cấu hình tác vụ khai báo biến `build_mode=release`.
2. Script Bash trên Linux kiểm tra `BUILD_MODE`.
3. Vì tên không trùng chính xác, script không tìm thấy giá trị và dùng mặc định hoặc thoát lỗi.
4. Trên Windows, một chương trình khác dùng API môi trường không phân biệt hoa thường có thể vẫn đọc được biến.

Để tránh lỗi khó phát hiện, hãy thống nhất một tên từ nguồn cấu hình đến ứng dụng:

```text
BUILD_MODE=release
```

Khi chẩn đoán, kiểm tra **đúng tiến trình chạy tác vụ**, không chỉ biến hiển thị trong giao diện cài đặt CI. Một số nền tảng chuyển biến qua lớp cấu hình trung gian có quy tắc riêng, và chúng không nhất thiết giữ mọi tên/giá trị nguyên dạng như shell.

## 14. Thiết kế script đa nền tảng: quy ước đặt tên thống nhất

Quy ước thực tế phổ biến là viết tên biến môi trường cấu hình ứng dụng bằng **CHỮ HOA và dấu gạch dưới**, ví dụ:

```text
APP_MODE
DATABASE_URL
LOG_LEVEL
SERVICE_PORT
```

Quy ước này không phải yêu cầu bắt buộc của mọi hệ điều hành, nhưng giúp giảm lỗi khi cấu hình được chia sẻ giữa Bash, PowerShell, Python, container và CI.

Một số nguyên tắc nên áp dụng:

1. **Định nghĩa tên chính thức duy nhất** trong tài liệu ứng dụng, ví dụ luôn dùng `APP_MODE`.
2. **Dùng đúng chính tả ở tất cả nơi khai báo và nơi đọc**, kể cả trên Windows nơi lỗi có thể chưa xuất hiện.
3. **Không chủ động tạo hai tên chỉ khác chữ hoa/thường** như `APP_MODE` và `app_mode` để mang hai ý nghĩa khác nhau trong sản phẩm đa nền tảng.
4. **Kiểm tra biến bắt buộc ngay lúc ứng dụng khởi động**, báo rõ tên cần có khi thiếu cấu hình.
5. **Quy định cách so sánh giá trị độc lập với tên biến**; không mặc định chuyển mọi giá trị thành chữ thường.
6. **Giới hạn phạm vi thay đổi môi trường** theo tiến trình hoặc job khi có thể, tránh sửa cấu hình hệ thống vì một yêu cầu tạm.

Trong Bash, ví dụ kiểm tra sự hiện diện của biến bắt buộc:

```bash
if [[ ! -v APP_MODE ]]; then
    printf 'Thiếu biến môi trường APP_MODE\n' >&2
    exit 1
fi
```

Lưu ý: `[[ -v APP_MODE ]]` kiểm tra **biến Bash đang được thiết lập trong shell**, không bảo đảm nó đã được `export` cho tiến trình con. Nếu script cần cấp biến cho một chương trình khác, hãy kiểm tra điều đó riêng.

Trong PowerShell, bạn có thể kiểm tra biến môi trường bằng API của tiến trình:

```powershell
$mode = [System.Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
if ($null -eq $mode) {
    throw 'Thiếu biến môi trường APP_MODE'
}
```

Lưu ý rằng các phiên bản PowerShell và runtime khác nhau có thể xử lý biến rỗng và biến vắng mặt theo cách khác; nếu ứng dụng cũng không chấp nhận chuỗi rỗng, hãy kiểm tra điều kiện này tách biệt.

## 15. Đừng tự động chuyển mọi tên biến thành chữ hoa hoặc chữ thường

Với một ứng dụng chỉ chạy trên Linux, bạn có thể cố ý định nghĩa cả `APP_MODE` và `app_mode` là hai biến độc lập. Nếu một thư viện tự chuyển mọi tên thành chữ hoa trước khi đưa vào môi trường, hai tên sẽ **va chạm**.

Ngược lại, nếu cấu hình từ một bản đồ JSON chứa cả `APP_MODE` và `app_mode` rồi được chuyển vào môi trường Windows, hành vi của tên trùng không phân biệt hoa thường có thể khiến một giá trị ghi đè giá trị kia.

Vì vậy, ở ranh giới đa nền tảng:

- **Phát hiện tên trùng theo kiểu so khớp không phân biệt hoa thường** trước khi cấp biến cho tiến trình Windows.
- Khi gặp hai key chỉ khác chữ hoa/thường, ưu tiên báo lỗi cấu hình rõ ràng thay vì âm thầm chọn một key.
- Chỉ chuẩn hóa tên nếu **hợp đồng cấu hình** của ứng dụng định nghĩa rõ việc đó.
- Không bao giờ áp dụng thao tác chuyển chữ hoa/thường cho **giá trị bí mật** hoặc đường dẫn nếu chưa xác định rõ ý nghĩa.

Đối với `PATH`, thay đổi sai tên hoặc tạo biến gần giống có thể làm ứng dụng không tìm được chương trình trên Unix. Đối với token và mật khẩu, thay đổi chữ hoa/chữ thường của giá trị có thể khiến xác thực thất bại.

## 16. Khi biến “có trên máy” nhưng ứng dụng không thấy

Một biến có thể không xuất hiện trong chương trình dù bạn nhìn thấy nó ở terminal. Ngoài vấn đề hoa thường, cần phân biệt các nguyên nhân khác:

| Hiện tượng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Bash in được `$app_mode`, ứng dụng đọc `APP_MODE` không thấy | Sai chữ hoa/thường | So sánh tên chính xác bằng `printenv` |
| Bash in được biến nhưng tiến trình con không thấy | Biến shell chưa được `export` | Dùng `printenv NAME`, kiểm tra `export` |
| Terminal thấy biến, Run/Debug không thấy | Hai nhánh tiến trình nhận môi trường khác nhau | Kiểm tra env trong cấu hình Run/Debug |
| Windows chạy được, container Linux báo thiếu | Phụ thuộc vào so khớp tên không phân biệt hoa thường | Kiểm tra tên biến thực tế trong container |
| Hai tên gần giống cùng tồn tại trên Linux | Cấu hình đặt hai biến riêng biệt | Liệt kê chính xác cả hai tên |
| Biến tên đúng nhưng ứng dụng vẫn sai | Giá trị sai, rỗng, không hợp lệ hoặc bị ghi đè | Kiểm tra giá trị không nhạy cảm trong chính ứng dụng |
| Lệnh `git`/`node` không được tìm thấy | `PATH` sai, thiếu hoặc tên viết nhầm thành `path` | Kiểm tra `PATH` và đường dẫn chương trình |

Không nên đổi biến tùy tiện trong hệ thống để “thử cho chạy”. Hãy cô lập lỗi bằng một biến thí nghiệm riêng, kiểm tra đúng môi trường đích, rồi sửa cấu hình tại nơi khởi chạy chương trình.

## 17. Quy trình chẩn đoán từng bước

Khi nghi một chương trình không nhận được biến vì khác chữ hoa/thường:

1. **Xác định nền tảng của tiến trình đang lỗi.** Windows trực tiếp, Linux, macOS, WSL, container hay máy từ xa?
2. **Xác định tên biến chính thức.** Kiểm tra tài liệu hoặc mã nguồn ứng dụng: `APP_MODE` hay `app_mode`?
3. **Quan sát đúng tên trong shell.** Trên Unix, thử `printenv APP_MODE` và `printenv app_mode` riêng; trên PowerShell, quan sát các tên đang hiện diện qua `Get-ChildItem Env:`.
4. **Kiểm tra phạm vi biến.** Trong Bash, biến đã `export` chưa? Trong PowerShell, bạn đang đọc `$env:NAME` hay chỉ `$NAME`?
5. **Quan sát từ tiến trình con.** Dùng script kiểm tra như `case_env_probe.py` hoặc chế độ debug của ứng dụng để xác định giá trị thực sự được nhận.
6. **Đối chiếu nơi khởi chạy.** Một tác vụ IDE, runner CI hay container có thể nhận môi trường khác terminal tương tác.
7. **Sửa tên tại nguồn cấu hình và xác nhận lại.** Dùng một tên chính thức nhất quán; không dựa vào việc Windows chấp nhận biến viết sai chữ hoa/thường.
8. **Đọc stdout, stderr và mã thoát.** Nếu biến đã đúng mà chương trình vẫn thất bại, tiếp tục kiểm tra giá trị, quyền truy cập và các yêu cầu cấu hình khác.

Ví dụ, trong Bash trên Linux:

```bash
export app_mode=release

# Trả về rỗng hoặc trạng thái không tìm thấy nếu APP_MODE chưa tồn tại
printenv APP_MODE

# Có thể in 'release'
printenv app_mode
```

Nếu ứng dụng yêu cầu `APP_MODE`, hãy sửa ngay tại nơi khai báo:

```bash
export APP_MODE=release
```

Khi dùng PowerShell trên Windows, hai cách viết có thể cho cùng giá trị, nhưng vẫn nên sửa nguồn cấu hình để script chuyển sang Unix hoạt động đúng.

## 18. Bài tập tự kiểm tra

**Bài 1 — Dự đoán trước khi chạy.** Trên Bash/Linux, đặt `LESSON_CASE_009=UPPER` và `lesson_case_009=lower`. Dự đoán giá trị của từng biến rồi kiểm chứng. Hai tên cùng tồn tại được không?

**Bài 2 — So sánh PowerShell đa nền tảng.** Sử dụng ví dụ ở mục 6 trên Windows và Linux/macOS (nếu có môi trường phù hợp). Giải thích vì sao cùng đoạn PowerShell lại in khác nhau.

**Bài 3 — Lỗi cấu hình `PATH`.** Một script Bash chạy `export path=/opt/tools` nhưng không tìm thấy công cụ. Hãy giải thích nguyên nhân và nêu cách kiểm tra biến `PATH` mà không cần sửa cấu hình hệ thống.

**Bài 4 — Giá trị khác tên biến.** Ứng dụng đọc `APP_MODE` rồi so sánh giá trị chính xác với chuỗi `production`. Nếu cấu hình là `app_mode=Production`, những vấn đề nào có thể xuất hiện trên Windows và Linux? Phân biệt lỗi **tên** và lỗi **giá trị**.

**Bài 5 — Quan sát tiến trình con.** Dùng `case_env_probe.py` với hai tên biến chỉ khác hoa/thường. Giải thích điều gì được chứng minh khi Python in giá trị, và điều gì không thể suy ra về các tác vụ Run/Debug khác.

**Bài 6 — Container Linux trên máy Windows.** Một dự án chạy trên Windows nhận `app_token`, nhưng trong container Linux ứng dụng chỉ đọc `APP_TOKEN`. Hãy đề xuất một quy ước tên chung và trình tự kiểm tra biến trong container mà không làm lộ giá trị token.

**Bài 7 — Hai khóa cấu hình xung đột.** Một công cụ chuyển cấu hình JSON chứa cả `APP_MODE` và `app_mode` thành biến môi trường. Trên Windows và Linux, rủi ro gì khác nhau? Vì sao nên phát hiện xung đột từ trước?

## 19. Ghi nhớ

- **Windows thường không phân biệt chữ hoa/thường trong tên biến môi trường; Linux và macOS có phân biệt.**
- **PowerShell đi theo quy tắc nền tảng:** `$env:APP_MODE` và `$env:app_mode` thường tương đương trên Windows nhưng có thể khác nhau trên Unix.
- **Bash phân biệt tên biến:** `$APP_MODE` và `$app_mode` là hai biến khác nhau; chỉ biến được export mới thường được chuyển sang tiến trình con.
- **`PATH` và `path` khác nhau trên Unix:** viết sai tên có thể khiến chương trình không tìm được công cụ.
- **Tên và giá trị là hai vấn đề riêng:** ứng dụng có thể so sánh giá trị theo đúng chữ hoa/thường trên mọi hệ điều hành.
- **Nơi chương trình thực sự chạy mới là điều quan trọng:** WSL, container Linux hoặc SSH không tự kế thừa quy tắc tên biến của Windows host.
- **Để tự động hóa ổn định, hãy thống nhất tên biến chính thức, kiểm tra tại tiến trình con và tránh hai tên chỉ khác chữ hoa/thường.**

Hiểu rõ sự khác biệt này giúp bạn giải thích lỗi “biến đã đặt nhưng chương trình không đọc được”, kiểm soát `PATH` và viết script chạy nhất quán giữa Bash, PowerShell, IDE, container và các môi trường CI/CD.
