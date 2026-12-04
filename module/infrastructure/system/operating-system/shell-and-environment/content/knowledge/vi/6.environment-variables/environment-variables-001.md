# Môi trường thực thi của một tiến trình

Khi chạy một lệnh trong terminal, hệ điều hành không chỉ cần biết **chương trình nào** phải chạy. Chương trình còn hoạt động trong một **môi trường thực thi** gồm những thông tin như thư mục làm việc, biến môi trường, đối số, các luồng dữ liệu và quyền của tiến trình. Vì thế, cùng một chương trình có thể cho kết quả khác nhau khi chạy từ terminal, IDE, công cụ build, container hoặc dịch vụ nền.

Trong chương **Biến môi trường** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này tập trung vào **môi trường thực thi của một tiến trình**: môi trường được tạo và kế thừa ra sao, biến nào đến được tiến trình con, vì sao thay đổi trong một terminal không tự xuất hiện ở terminal khác, và cách quan sát sự khác biệt đó trong Bash và PowerShell. Đây là nền tảng để sử dụng shell, đường dẫn, quoting, `PATH`, pipeline, mã thoát và script một cách an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

- Nêu các thành phần quan trọng của ngữ cảnh thực thi và phân biệt chúng với **biến môi trường**.
- Giải thích quan hệ tiến trình cha – con và cơ chế truyền môi trường tại thời điểm khởi chạy.
- Đọc, thiết lập, xóa và truyền biến môi trường cho tiến trình con trong Bash và PowerShell.
- Chẩn đoán trường hợp cùng một công cụ hoạt động khác nhau giữa các terminal hoặc giữa terminal với Run/Debug của IDE.
- Thực hành kiểm tra môi trường bằng lệnh và một chương trình nhỏ, đồng thời tránh để lộ dữ liệu nhạy cảm.

## 1. Tiến trình và ngữ cảnh thực thi

**Tiến trình** (process) là một phiên thực thi của chương trình. Khi shell gọi một công cụ như `git`, `python` hoặc `node`, hệ điều hành thường tạo hoặc khởi chạy một tiến trình để thực hiện công việc. Hai lần chạy cùng một tệp thực thi có thể tạo hai tiến trình khác nhau, mỗi tiến trình có trạng thái và ngữ cảnh riêng.

Một số thông tin thường ảnh hưởng đến cách tiến trình hoạt động:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Chương trình thực thi | Mã hoặc trình thông dịch đang chạy | `/usr/bin/python3`, `C:\Python\python.exe` |
| Đối số dòng lệnh | Dữ liệu hoặc tùy chọn được truyền khi gọi chương trình | `--verbose`, `report.txt` |
| Thư mục làm việc (CWD) | Điểm xuất phát để giải quyết nhiều đường dẫn tương đối | `/home/user/project`, `C:\Work\project` |
| **Biến môi trường** | Tập các cặp tên – giá trị mà chương trình có thể đọc | `APP_MODE=dev`, `PATH=...` |
| Đầu vào, đầu ra và luồng lỗi | Nơi chương trình đọc/ghi dữ liệu | stdin, stdout, stderr |
| Danh tính và quyền | Tài khoản, quyền truy cập hoặc thông tin bảo mật do hệ điều hành quản lý | Tài khoản người dùng, quyền đọc tệp |
| Trạng thái thực thi | Mã thoát, trạng thái chạy hoặc dừng | Mã thoát `0` hoặc khác `0` |

**Không phải tất cả những thành phần trên đều là biến môi trường.** Chẳng hạn, thay đổi CWD bằng `cd` hay `Set-Location` không tương đương với sửa biến `PATH`. Tương tự, truyền tham số `--verbose` cho chương trình khác với đặt biến `APP_MODE=dev`. Trong một số hệ thống, biến `PWD` có thể phản ánh đường dẫn hiện tại, nhưng giá trị biến không phải cơ chế duy nhất quyết định CWD của tiến trình.

## 2. Biến môi trường là gì?

Biến môi trường (environment variable) thường là một cặp **tên → giá trị** nằm trong môi trường của tiến trình. Chương trình có thể đọc các biến đó để nhận cấu hình và thông tin về nơi đang chạy.

Ví dụ:

```text
APP_MODE=development
LOG_LEVEL=info
PORT=8080
PATH=/usr/local/bin:/usr/bin:/bin
```

Một số biến phổ biến:

| Biến | Vai trò thường gặp | Lưu ý |
| --- | --- | --- |
| `PATH` | Danh sách thư mục tìm chương trình thực thi theo tên | Dấu phân tách khác giữa Windows và Unix |
| `HOME` | Thư mục cá nhân trong nhiều môi trường Unix | Không phải biến bắt buộc của mọi chương trình |
| `USERPROFILE` | Đường dẫn hồ sơ người dùng thường gặp trên Windows | Không nhất thiết có ý nghĩa giống `HOME` trong mọi shell |
| `LANG`, `LC_*` | Gợi ý locale, ngôn ngữ và quy tắc hiển thị trên nhiều hệ Unix | Hiệu lực tùy thư viện và ứng dụng |
| `TEMP`, `TMP`, `TMPDIR` | Gợi ý vị trí lưu dữ liệu tạm | Tên sử dụng tùy hệ điều hành và ứng dụng |
| `APP_MODE`, `LOG_LEVEL` | Biến do dự án tự đặt | Chỉ có tác dụng khi chương trình được viết để đọc chúng |

Biến môi trường thường biểu diễn giá trị dưới dạng **chuỗi**. Nếu ứng dụng muốn dùng `PORT=8080` như một số nguyên, chính ứng dụng phải chuyển đổi và kiểm tra. Tên biến cũng có quy tắc riêng theo nền tảng; trên các hệ thống Unix, tên thường phân biệt chữ hoa và chữ thường, còn môi trường Windows thông thường xử lý tên biến theo cách không phân biệt hoa/thường.

**Biến môi trường không tự có tác dụng ma thuật.** Đặt `APP_MODE=production` chỉ thay đổi hành vi nếu ứng dụng hoặc thư viện có logic đọc và diễn giải biến đó.

## 3. Mỗi tiến trình có môi trường riêng

Hãy hình dung shell đang chạy là tiến trình **cha**. Khi shell khởi chạy chương trình, tiến trình **con** thường nhận một bản môi trường do tiến trình cha cung cấp tại lúc khởi chạy. Tiến trình cha hoặc công cụ tạo tiến trình có thể bổ sung, ghi đè hay bỏ bớt biến khi tạo con.

```mermaid
flowchart TD
    A[Hệ điều hành hoặc trình khởi chạy] --> B[Terminal / IDE / dịch vụ]
    B --> C[Phiên shell: APP_MODE=dev]
    C --> D[Chương trình A: nhận APP_MODE=dev]
    C --> E[Chương trình B: có thể nhận giá trị khác]
    B --> F[Run / Debug: có môi trường riêng]
```

Sơ đồ mô tả các quan hệ khởi chạy thường gặp, không bắt buộc mọi IDE đều tổ chức tiến trình giống nhau. Điều quan trọng là: **môi trường tiến trình con được xác định khi tiến trình con bắt đầu**.

Một số hệ quả trực tiếp:

1. Nếu shell đặt `APP_MODE=dev` rồi chạy chương trình, chương trình có thể nhận giá trị `dev`.
2. Nếu sau đó shell đổi `APP_MODE=test`, chương trình **đã chạy từ trước** không tự nhận giá trị mới.
3. Nếu chương trình con sửa biến môi trường của chính nó, sửa đổi đó thông thường **không truyền ngược** lên shell cha.
4. Nếu bạn mở một terminal khác, phiên mới có thể nhận môi trường khác từ tiến trình khởi chạy, cấu hình shell hoặc thiết lập IDE.

Trên hệ thống kiểu Unix, lời gọi thực thi chương trình có thể nhận mảng các chuỗi môi trường; trên Windows, cơ chế tạo tiến trình sử dụng khối môi trường thích hợp. Ở cả hai trường hợp, hãy xem môi trường như dữ liệu được **chuyển giao khi khởi chạy**, thay vì một kho biến chung tự đồng bộ cho mọi tiến trình.

## 4. Đọc môi trường trong Bash

Trong Bash trên Linux hoặc môi trường Unix tương thích, các lệnh thông dụng:

```bash
# Xem một số biến cụ thể
printf 'HOME=%s\n' "$HOME"
printf 'PATH=%s\n' "$PATH"

# Xem giá trị đã được xuất sang môi trường
printenv PATH

# Liệt kê môi trường của lệnh env
env
```

`printenv` và `env` thường là các chương trình ngoài; chúng quan sát môi trường được chuyển đến chính chúng. Câu lệnh `printf` ở ví dụ trên do Bash xử lý mở rộng biến trước khi in ra.

Không nên đăng công khai toàn bộ kết quả `env` hoặc `printenv`: môi trường có thể chứa token, khóa truy cập, thông tin kết nối và dữ liệu riêng của tổ chức. Khi gỡ lỗi, chỉ xem **tên biến cần thiết** và tránh in giá trị nhạy cảm.

## 5. Trong Bash, biến shell và biến được export không giống nhau

Một biến được đặt trong Bash không nhất thiết xuất hiện trong môi trường của chương trình con. Xem ví dụ:

```bash
DEMO_MODE=local
printf 'Shell thấy: %s\n' "$DEMO_MODE"
printenv DEMO_MODE
```

Trong một phiên không có `DEMO_MODE` được export từ trước, câu lệnh `printf` hiển thị `local`, còn `printenv DEMO_MODE` thường không in giá trị và có thể trả mã thoát khác `0`.

Để chương trình con nhận biến:

```bash
export DEMO_MODE
printenv DEMO_MODE
```

Lúc này `printenv` thường in `local`. Có thể kết hợp gán và export:

```bash
export DEMO_MODE=development
```

Khi muốn bỏ biến khỏi môi trường shell hiện tại và các tiến trình được chạy sau đó:

```bash
unset DEMO_MODE
```

Khác với `unset`, việc gán `DEMO_MODE=''` cho một biến đã export thường khiến tiến trình con nhận **biến có giá trị chuỗi rỗng**. Nhiều ứng dụng phân biệt “biến không tồn tại” với “biến tồn tại nhưng trống”.

## 6. Truyền môi trường cho chỉ một lệnh trong Bash

Bạn có thể cấp một giá trị tạm cho lời gọi chương trình mà không phải thay giá trị được duy trì trong shell:

```bash
export DEMO_MODE=development
DEMO_MODE=testing printenv DEMO_MODE
printf 'Sau lệnh: %s\n' "$DEMO_MODE"
```

Kết quả dự kiến:

```text
testing
Sau lệnh: development
```

Với **chương trình ngoài** như `printenv`, cú pháp `NAME=value command` tạo môi trường phù hợp cho lời gọi đó. Tuy nhiên, khi dùng cùng cú pháp với **lệnh nội bộ, hàm hoặc special builtin** của shell, các chi tiết về phạm vi và khả năng giữ lại phép gán có thể phức tạp hơn. Đối với kiểm chứng cơ chế tiến trình, hãy ưu tiên chương trình ngoài rõ ràng.

Một cách khác là dùng công cụ `env`:

```bash
env DEMO_MODE=testing printenv DEMO_MODE
```

`env` có thể tạo môi trường riêng cho chương trình được gọi. Khi dùng cú pháp này trong script, cần chú ý đường dẫn chương trình, quoting của giá trị và mã thoát của bước thực thi.

## 7. Đọc và thay đổi môi trường trong PowerShell

Trong PowerShell, cú pháp `Env:` dùng để làm việc với biến môi trường của tiến trình hiện tại:

```powershell
# Xem một giá trị
$env:PATH

# Xem các biến môi trường
Get-ChildItem Env:

# Tạo hoặc thay đổi biến môi trường của phiên hiện tại
$env:DEMO_MODE = 'development'
Write-Output $env:DEMO_MODE

# Xóa biến khỏi môi trường hiện tại
Remove-Item Env:DEMO_MODE
```

Trong PowerShell, `$DEMO_MODE` và `$env:DEMO_MODE` không phải một:

```powershell
$DEMO_MODE = 'shell-variable'
$env:DEMO_MODE = 'environment-variable'

Write-Output $DEMO_MODE
Write-Output $env:DEMO_MODE
```

Giá trị thứ nhất là biến PowerShell thông thường; giá trị thứ hai thuộc môi trường tiến trình và thường có thể được chương trình con kế thừa.

Bạn cũng có thể dùng API .NET để đọc biến của tiến trình hiện tại:

```powershell
[System.Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
```

Lưu ý: PowerShell 7.5 trở lên và các phiên bản cũ hơn có một số khác biệt khi gán chuỗi rỗng cho biến môi trường. Khi mục tiêu rõ ràng là **xóa biến**, dùng `Remove-Item Env:DEMO_MODE` để tránh nhầm với việc đặt chuỗi rỗng.

## 8. Quan sát môi trường từ chính chương trình

Đọc biến trong shell giúp biết shell đang nhìn thấy gì, nhưng để xác nhận chương trình nhận giá trị nào, hãy quan sát từ **bên trong tiến trình con**.

Nếu có Python, trong Bash bạn có thể chạy:

```bash
export DEMO_MODE=development
python3 -c 'import os; print(os.environ.get("DEMO_MODE"))'
```

Trong PowerShell:

```powershell
$env:DEMO_MODE = 'development'
python -c 'import os; print(os.environ.get("DEMO_MODE"))'
```

Kết quả dự kiến ở cả hai trường hợp là `development`, miễn là Python có thể được tìm thấy trong phiên hiện tại.

Trong Python, `os.environ` biểu diễn các biến môi trường của tiến trình Python. Phương thức `get` trả về `None` khi biến không tồn tại, còn với biến tồn tại nhưng rỗng, nó có thể trả chuỗi rỗng. Ứng dụng nên tự xác định quy tắc mặc định và kiểm tra giá trị trước khi sử dụng.

Đừng coi việc `echo` hoặc `Write-Output` trong shell in đúng giá trị là bằng chứng chắc chắn một tác vụ **Run/Debug** đã nhận cùng giá trị; tác vụ đó có thể được khởi chạy từ một tiến trình khác với terminal đang kiểm tra.

## 9. Thí nghiệm tiến trình cha và tiến trình con bằng Python

Ví dụ sau cho phép quan sát rõ rằng tiến trình cha có thể truyền một môi trường **được điều chỉnh riêng** cho tiến trình con.

Tạo tệp `process_environment_demo.py`:

```python
import os
import subprocess
import sys

os.environ["DEMO_MODE"] = "parent"

child_env = os.environ.copy()
child_env["DEMO_MODE"] = "child"

subprocess.run(
    [
        sys.executable,
        "-c",
        "import os; print('child:', os.environ.get('DEMO_MODE'))",
    ],
    env=child_env,
    check=True,
)

print("parent:", os.environ["DEMO_MODE"])
```

Trong terminal có Python:

```bash
python3 process_environment_demo.py
```

Hoặc trong PowerShell khi lệnh Python là `python`:

```powershell
python .\process_environment_demo.py
```

Kết quả dự kiến:

```text
child: child
parent: parent
```

Giải thích:

1. Tiến trình Python cha đặt `DEMO_MODE=parent` trong môi trường của chính nó.
2. Nó sao chép dữ liệu môi trường thành `child_env` rồi thay `DEMO_MODE` trong bản sao.
3. `subprocess.run` khởi chạy một tiến trình Python con với `env=child_env`.
4. Tiến trình con nhận `child`; tiến trình cha vẫn giữ `parent`.

Đây là minh họa trực tiếp cho việc môi trường không phải một vùng biến chung mà các tiến trình tự động đồng bộ.

## 10. Môi trường của tiến trình con không truyền ngược lên tiến trình cha

Giả sử bạn chạy một script Bash như sau:

```bash
# Nội dung tệp child.sh
export DEMO_MODE=child
printf 'Trong script: %s\n' "$DEMO_MODE"
```

Sau đó chạy script bằng một Bash riêng:

```bash
export DEMO_MODE=parent
bash ./child.sh
printf 'Trong shell cha: %s\n' "$DEMO_MODE"
```

Kết quả dự kiến:

```text
Trong script: child
Trong shell cha: parent
```

Vì `bash ./child.sh` chạy một tiến trình Bash con, thay đổi trong script không cập nhật môi trường của shell cha.

Ngược lại, khi **source** một script:

```bash
source ./child.sh
```

các lệnh trong script được thực hiện trong ngữ cảnh shell hiện tại; vì vậy phép gán có thể tác động trực tiếp đến phiên shell đó. Chỉ source những script bạn hiểu và tin cậy, bởi chúng có thể thay đổi biến, thư mục làm việc và trạng thái shell.

PowerShell cũng có các cơ chế riêng như chạy script trong phạm vi thích hợp hoặc dot-sourcing. Cần phân biệt **phạm vi biến PowerShell**, **môi trường tiến trình** và **tiến trình con**; chúng không phải một khái niệm.

## 11. Thay đổi tạm thời và cấu hình tồn tại lâu dài

Cần phân biệt ba phạm vi thường gặp:

| Phạm vi | Ý nghĩa | Hành vi thường thấy |
| --- | --- | --- |
| **Tiến trình hiện tại** | Giá trị thuộc môi trường của shell hoặc ứng dụng đang chạy | Chương trình con khởi chạy sau đó có thể kế thừa |
| **Người dùng** | Cấu hình được lưu cho những lần mở ứng dụng/phiên sau của tài khoản | Các tiến trình đang chạy chưa chắc nhận thay đổi ngay |
| **Máy/hệ thống** | Cấu hình cấp hệ thống, có thể được áp dụng cho các tài khoản hoặc dịch vụ | Có thể cần quyền phù hợp; hiệu lực phụ thuộc cách tiến trình được khởi chạy |

Trong Bash, lệnh `export DEMO_MODE=dev` chỉ đặt biến cho **phiên shell đang chạy và con của nó**. Đóng shell thì giá trị tạm đó thường không còn. Muốn thiết lập lúc mở shell mới, bạn cần cấu hình ở tệp khởi tạo phù hợp, chẳng hạn `~/.bashrc` cho nhiều phiên Bash interactive non-login hoặc cấu hình login tương ứng. Các tệp được đọc phụ thuộc kiểu phiên và hệ điều hành.

Trong PowerShell, thiết lập `$env:DEMO_MODE = 'dev'` thay đổi môi trường của tiến trình PowerShell. Nó không tự trở thành cấu hình vĩnh viễn cho mọi terminal mới. Profile PowerShell có thể thiết lập biến khi một phiên thích hợp khởi chạy; một số IDE hoặc cách gọi `-NoProfile` có thể bỏ qua profile.

Trên Windows còn có cơ chế cấu hình biến môi trường ở phạm vi người dùng và máy. Khi thay đổi các thiết lập này, **tiến trình đã mở có thể giữ môi trường cũ**. Đặc biệt, mở tab terminal mới trong một IDE vẫn đang chạy không bảo đảm IDE đã làm mới môi trường từ hệ điều hành.

Không nên tự thêm biến vào nhiều tệp cấu hình hoặc thay `PATH` trên toàn hệ thống khi chưa biết phiên nào đang đọc tệp nào. Hãy xác minh thay đổi tại đúng nơi chương trình được khởi chạy.

## 12. Vai trò của `PATH` trong môi trường thực thi

`PATH` là một biến môi trường đặc biệt phổ biến: nó cung cấp danh sách thư mục để shell hoặc cơ chế tìm chương trình tra cứu khi người dùng gõ tên lệnh như `git`, `node` hay `python`.

Trên hệ thống kiểu Unix, các mục trong `PATH` thường được phân tách bằng dấu hai chấm (`:`). Trên Windows, chúng thường được phân tách bằng dấu chấm phẩy (`;`).

Trong Bash:

```bash
printf '%s\n' "$PATH"
type -a python3
```

Trong PowerShell:

```powershell
$env:PATH
Get-Command python -All
```

`type -a` trong Bash và `Get-Command -All` trong PowerShell cũng có thể hiển thị hàm, alias, builtin hoặc cmdlet; do đó, kết quả không phải lúc nào chỉ là đường dẫn tệp thực thi.

Ví dụ thêm một thư mục vào đầu `PATH` **trong phiên Bash hiện tại**:

```bash
export PATH="$HOME/my-tools:$PATH"
```

Ví dụ tương tự trong PowerShell trên Windows:

```powershell
$env:PATH = "C:\Tools;$env:PATH"
```

Các đường dẫn trên chỉ mang tính minh họa và cần tồn tại thực tế. Thao tác này chỉ thay đổi `PATH` của phiên hiện tại và chương trình con tương ứng, không tự cập nhật mọi tiến trình đang chạy.

Đặt một thư mục không tin cậy ở đầu `PATH` có thể khiến tên lệnh trùng với chương trình hợp lệ được phân giải thành một chương trình khác. Do đó, chỉ thêm thư mục đáng tin cậy; khi cần kiểm chứng chính xác chương trình nào chạy, hãy kiểm tra đường dẫn được phân giải.

## 13. Biến môi trường khác đối số và tệp cấu hình ra sao?

Một ứng dụng có thể nhận cấu hình qua nhiều kênh:

```bash
APP_MODE=development python3 app.py --port 8080
```

Trong ví dụ này:

- `APP_MODE=development` là biến môi trường áp dụng cho lời gọi Python trong Bash.
- `app.py` là đường dẫn script được truyền cho trình thông dịch.
- `--port 8080` là các đối số mà script có thể phân tích.
- Ứng dụng có thể đọc thêm tệp cấu hình riêng, nhưng điều đó phụ thuộc chính ứng dụng.

Không có một quy tắc chung bắt buộc ứng dụng phải ưu tiên biến môi trường, đối số hay tệp cấu hình. **Thứ tự ưu tiên là hợp đồng của từng ứng dụng** và phải được kiểm tra trong tài liệu hoặc mã nguồn của ứng dụng đó.

Một tệp có tên `.env` cũng không phải là chức năng tự động của mọi shell hay hệ điều hành. Nhiều dự án dùng thư viện hoặc công cụ để nạp nội dung tệp này vào môi trường trước khi khởi chạy chương trình. Nếu ứng dụng không nạp `.env`, chỉ tạo tệp là chưa đủ để các biến xuất hiện trong `os.environ` hay `$env:...`.

## 14. Chương trình chạy từ IDE, CI, container và dịch vụ

Cùng một chương trình có thể có môi trường khác nhau tùy **tiến trình nào khởi chạy nó**:

| Cách chạy | Nguồn môi trường thường gặp | Điều nên kiểm tra |
| --- | --- | --- |
| Terminal bên ngoài IDE | Trình khởi chạy terminal và tệp khởi tạo shell | Shell, `PATH`, CWD |
| Terminal tích hợp IDE | IDE, cấu hình terminal, phiên shell | IDE đã khởi động khi nào, shell profile |
| Run/Debug trong IDE | Cấu hình Run/Debug và tiến trình khởi chạy | Env riêng, CWD, tham số thực tế |
| CI/CD | Cấu hình job, runner, bước trước và các biến được khai báo | Biến có được chuyển sang đúng bước không |
| Container | Môi trường tạo container, image, entrypoint và cấu hình runtime | Giá trị trong container thay vì máy host |
| Dịch vụ nền | Trình quản lý dịch vụ hoặc cấu hình khởi động | Tài khoản dịch vụ, `PATH`, CWD, biến cấp dịch vụ |

Ví dụ, khi chạy `export APP_MODE=dev` trong terminal của IDE, chương trình được khởi chạy **từ chính terminal đó** thường nhận `APP_MODE`. Nhưng ứng dụng được khởi chạy bằng nút Run/Debug của IDE không được bảo đảm nhận biến ấy, vì Run/Debug có thể là một nhánh tiến trình khác.

Trong container, biến môi trường của tiến trình trong container không mặc nhiên giống biến của shell ở máy host. Với máy từ xa qua SSH, công cụ chạy trên máy đích nhận môi trường theo cơ chế phiên từ xa, không phải toàn bộ môi trường của máy khách.

## 15. Môi trường và bảo mật: những điều phải phân biệt

Biến môi trường rất tiện để cấu hình, nhưng chúng **không mặc nhiên là nơi lưu bí mật an toàn**. Tùy hệ điều hành và quyền, những biến hoặc chuỗi dòng lệnh có thể bị đọc bởi công cụ chẩn đoán, tiến trình có quyền phù hợp hoặc hệ thống ghi log.

Nguyên tắc thực hành:

1. Chỉ in những biến cần thiết khi gỡ lỗi; tránh xuất toàn bộ môi trường lên báo cáo hoặc hệ thống log.
2. Không đưa mật khẩu, token hoặc khóa API vào ví dụ được commit công khai.
3. Nếu phải cấp bí mật cho ứng dụng, sử dụng cơ chế quản lý bí mật do môi trường triển khai cung cấp và giới hạn quyền truy cập.
4. Không xem việc một biến không xuất hiện trong terminal như bằng chứng biến đó không tồn tại ở tiến trình khác.
5. Khi chia sẻ kết quả `printenv`, `Get-ChildItem Env:` hoặc log của tác vụ, cần kiểm tra và che các giá trị nhạy cảm trước.

Ngoài ra, môi trường do người dùng hoặc nguồn ngoài kiểm soát có thể ảnh hưởng đến cách chương trình tìm công cụ và thư viện. Những biến như `PATH` cần được thiết lập từ nguồn tin cậy, đặc biệt với script có quyền cao.

## 16. Quy trình chẩn đoán khi chương trình không nhận được biến

Giả sử ứng dụng báo thiếu `APP_MODE` dù bạn đã đặt biến trong terminal. Thay vì sửa ngẫu nhiên nhiều nơi, hãy kiểm tra từng lớp:

1. **Xác định cách chương trình đang chạy.** Chạy trực tiếp từ terminal, qua Run/Debug, task, service hay container?
2. **Xác định shell và môi trường đích.** Bash hay PowerShell? Chạy trên máy cục bộ, WSL, container hay máy từ xa?
3. **Xác nhận biến tại tiến trình khởi chạy.** Dùng `printenv APP_MODE` trong Bash hoặc `$env:APP_MODE` trong PowerShell, chỉ với biến không nhạy cảm.
4. **Phân biệt biến shell và biến được export.** Trong Bash, một phép gán không `export` có thể không được truyền cho chương trình con.
5. **Kiểm tra ở bên trong chương trình.** Dùng chương trình chẩn đoán nhỏ hoặc chế độ debug để xem môi trường thực tế của đúng tiến trình.
6. **Kiểm tra cấu hình nhánh khởi chạy.** Nếu chỉ Run/Debug gặp lỗi, xem env và CWD trong cấu hình Run/Debug; nếu CI gặp lỗi, xem env của đúng job/step.
7. **Xác nhận phiên mới.** Nếu vừa thay thiết lập cấp người dùng/máy, hãy tạo phiên mới hoặc khởi động lại đúng tiến trình khởi chạy khi phù hợp, rồi kiểm tra lại.
8. **Xem mã thoát và luồng lỗi.** Phân biệt lỗi không tìm thấy chương trình, thiếu biến, thiếu quyền và giá trị cấu hình không hợp lệ.

Trong Bash, có thể kiểm tra nhanh một biến thử:

```bash
export DEMO_MODE=testing
python3 -c 'import os; print("DEMO_MODE:", repr(os.environ.get("DEMO_MODE")))'
```

Trong PowerShell:

```powershell
$env:DEMO_MODE = 'testing'
python -c 'import os; print("DEMO_MODE:", repr(os.environ.get("DEMO_MODE")))'
```

Đây là phép kiểm tra trực tiếp từ chương trình con. Nếu Python không có trong `PATH`, cần giải quyết việc tìm chương trình hoặc dùng một runtime có sẵn trước.

## 17. Bài tập thực hành

**Bài 1 — Phân biệt thông tin tiến trình.** Với một lệnh đang chạy, chỉ ra đâu là chương trình, đâu là đối số, đâu là CWD và đâu là biến môi trường. Giải thích vì sao `--verbose` không tự trở thành biến môi trường.

**Bài 2 — Export trong Bash.** Trong một phiên Bash không có `DEMO_MODE` được export, chạy `DEMO_MODE=local`, sau đó `printenv DEMO_MODE`. Tiếp tục dùng `export DEMO_MODE` và chạy lại `printenv`. Ghi kết quả và giải thích.

**Bài 3 — Phạm vi tiến trình trong PowerShell.** Đặt `$env:DEMO_MODE = 'development'` rồi dùng Python hoặc một chương trình đã cài để đọc biến. Sau đó xóa bằng `Remove-Item Env:DEMO_MODE` và quan sát lần nữa.

**Bài 4 — Cha và con.** Chạy `process_environment_demo.py` ở mục 9. Giải thích vì sao chương trình con in `child` nhưng chương trình cha vẫn in `parent`. Thử đổi giá trị trong `child_env` và dự đoán kết quả trước khi chạy.

**Bài 5 — Một phiên, hai môi trường.** Đặt biến thử trong terminal tích hợp IDE rồi mở một terminal ngoài IDE. Kiểm tra cả hai phiên. Nếu khác nhau, hãy giải thích bằng quan hệ tiến trình và cấu hình khởi tạo shell.

**Bài 6 — Tìm chương trình bằng PATH.** Dùng `type -a` trong Bash hoặc `Get-Command -All` trong PowerShell để xác định đường dẫn chương trình Python hoặc Git thực sự được chạy. Nêu vì sao thêm thư mục vào `PATH` có thể thay đổi kết quả.

**Bài 7 — Phân tích tình huống Run/Debug.** Một ứng dụng chạy thành công từ terminal sau khi đặt `APP_MODE=dev` nhưng báo thiếu biến khi nhấn Run. Hãy đưa ra ít nhất ba bước kiểm tra, giải thích chỗ cần đặt biến cho đúng cách khởi chạy, và cách xác nhận kết quả mà không in bí mật.

## 18. Ghi nhớ

- **Môi trường thực thi** bao gồm nhiều yếu tố; biến môi trường chỉ là một phần của ngữ cảnh tiến trình.
- **Mỗi tiến trình có môi trường riêng**; tiến trình con nhận môi trường do bên khởi chạy cung cấp tại thời điểm tạo, không tự đồng bộ với thay đổi về sau.
- Trong **Bash**, biến shell chưa chắc được truyền cho tiến trình con nếu chưa `export`; trong **PowerShell**, dùng `$env:NAME` để thao tác với biến môi trường hiện tại.
- **Môi trường của terminal không bảo đảm giống môi trường của Run/Debug, CI, container hoặc dịch vụ.** Luôn kiểm tra ở đúng tiến trình đang chạy.
- `PATH` phục vụ việc tìm chương trình; CWD dùng để phân giải nhiều đường dẫn tương đối. Hai khái niệm khác nhau.
- Khi chẩn đoán, **quan sát giá trị thực tế từ chương trình con**, kiểm tra nguồn môi trường và tránh công khai dữ liệu nhạy cảm.

Hiểu rõ môi trường thực thi của tiến trình giúp bạn giải thích những khác biệt khó thấy giữa các phiên shell, viết script có thể lặp lại và kiểm soát quá trình khởi chạy chương trình trong Bash, PowerShell cũng như các hệ thống tự động hóa.
