# Quan sát tên chương trình và đối số thực tế nhận được

Trong chương **Thực thi lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, một kỹ năng nền tảng là phân biệt **dòng lệnh bạn nhập** với **chương trình và các đối số mà tiến trình thực sự nhận được**. Khi hiểu sự khác biệt này, bạn sẽ tìm được nguyên nhân của những lỗi như đường dẫn có dấu cách bị tách đôi, ký tự `*` biến thành nhiều tên tệp, tham số bắt đầu bằng dấu `-` bị hiểu nhầm thành tùy chọn hoặc script hoạt động khác nhau giữa Bash và PowerShell.

Một dòng lệnh đi qua nhiều bước: shell đọc văn bản, phân tích cú pháp và thực hiện các phép mở rộng phù hợp; sau đó nó xác định lệnh cần gọi, chuẩn bị các đối số, môi trường và luồng dữ liệu, rồi thực thi lệnh. Những bước này là nền tảng để viết script, cấu hình `PATH`, sử dụng pipeline và kiểm tra mã thoát một cách tin cậy.

Sau bài học, bạn có thể:

- Phân biệt **tên lệnh được gõ**, **tệp thực thi được chạy** và **tên/đối số mà chương trình quan sát được**.
- In ra từng đối số thực tế để kiểm tra khoảng trắng, dấu nháy, đối số rỗng và ký tự đặc biệt.
- Giải thích các khác biệt cơ bản về truyền đối số giữa Bash và PowerShell.
- Phân biệt đối số chương trình với chuyển hướng luồng, pipeline, biến môi trường và các cấu trúc do shell xử lý.
- Chẩn đoán lỗi gọi chương trình bằng một quy trình có thể lặp lại và kiểm chứng.

## 1. Từ dòng lệnh được nhập đến tiến trình thực thi

Hãy xem dòng lệnh trong Bash:

```bash
python3 inspect_argv.py --output "bao cao.txt"
```

Bạn nhìn thấy một chuỗi văn bản; shell lại hiểu nó thành các thành phần. `python3` là tên lệnh cần tìm, `inspect_argv.py` là một đối số truyền cho trình thông dịch Python, `--output` là đối số tiếp theo và `bao cao.txt` là một đối số chứa khoảng trắng. Hai dấu nháy kép giúp shell giữ cụm `bao cao.txt` thành một đối số; chúng thường **không nằm trong giá trị đối số cuối cùng**.

Sơ đồ khái quát:

```mermaid
flowchart TD
    A[Người dùng nhập dòng lệnh] --> B[Shell phân tích cú pháp]
    B --> C[Mở rộng biến, xử lý dấu nháy và các quy tắc của shell]
    C --> D[Phân giải tên lệnh hoặc đường dẫn chương trình]
    D --> E[Chuẩn bị đối số, môi trường, CWD và các luồng]
    E --> F[Khởi chạy chương trình hoặc thực hiện lệnh nội bộ]
    F --> G[Chương trình xử lý dữ liệu và trả kết quả]
```

Sơ đồ được giản lược để dễ học. Trong thực tế, các bước phân tích, mở rộng và phân giải tùy thuộc loại lệnh, loại shell và hệ điều hành. Chẳng hạn, lệnh nội bộ của shell không nhất thiết tạo ra tiến trình mới; một pipeline có thể tạo ra nhiều tiến trình.

Điểm cốt lõi: **những gì bạn gõ không nhất thiết giống nguyên văn những gì chương trình nhận được**.

## 2. Tên lệnh, tệp thực thi và `argv` không phải một

Khi gõ `python3 script.py`, bạn cần phân biệt ba lớp thông tin:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tên lệnh trong shell | Từ mà người dùng nhập để yêu cầu thực hiện | `python3` |
| Chương trình thực thi | Tệp nhị phân hoặc chương trình thực sự được hệ thống khởi chạy | `/usr/bin/python3` hoặc đường dẫn Python trong môi trường ảo |
| Đối số của chương trình | Những giá trị đi kèm lời gọi mà chương trình sử dụng | `script.py`, `--output`, `bao cao.txt` |

Trên các hệ thống kiểu Unix, lời gọi thực thi thông thường truyền một mảng chuỗi đối số, thường gọi là **`argv`**. Theo quy ước, `argv[0]` mô tả tên dùng để gọi chương trình và `argv[1]`, `argv[2]`... là các đối số tiếp theo. Tuy nhiên, `argv[0]` không bắt buộc phải là đường dẫn tuyệt đối của tệp thực thi; bên gọi có thể đặt giá trị khác.

Trên Windows, API `CreateProcess` thường nhận một **chuỗi dòng lệnh** thay vì mảng `argv` kiểu Unix. Các runtime và chương trình sau đó phân tách chuỗi này thành đối số theo quy tắc của chúng. Vì vậy, không có một cách diễn giải dấu nháy và backslash chung cho mọi chương trình Windows.

Đối với chương trình viết bằng Python, `sys.argv` là danh sách tham số mà **trình thông dịch Python cung cấp cho script**; nó không phải bản chụp nguyên dạng mọi đối số cấp hệ điều hành đã dùng để khởi động Python. Ví dụ, khi chạy `python3 -O script.py`, tùy chọn `-O` thuộc về trình thông dịch và thường không xuất hiện trong `sys.argv` của script.

Để xem chính xác vấn đề đang ở lớp nào, hãy đặt câu hỏi cụ thể: *Shell đã tìm ra chương trình nào? Chương trình đó nhận chuỗi đối số gì? Script hoặc thư viện xử lý đối số ra sao?*

## 3. Tạo chương trình quan sát đối số đơn giản

Để học cách kiểm chứng, hãy tạo tệp thử nghiệm có tên `inspect_argv.py` với nội dung:

```python
import os
import sys

print("Python executable:", sys.executable)
print("Working directory:", os.getcwd())
print("sys.argv[0]:", repr(sys.argv[0]))
print("Argument count:", len(sys.argv) - 1)

for index, value in enumerate(sys.argv[1:], start=1):
    print(f"sys.argv[{index}] = {value!r}")
```

Script này in ra đường dẫn trình thông dịch Python thực sự được sử dụng, thư mục làm việc, tên script theo `sys.argv[0]`, số đối số người dùng và biểu diễn từng đối số. Hàm `repr()` giúp nhìn rõ chuỗi rỗng (`''`), khoảng trắng và các ký tự như `\n`.

Trong Bash, chuyển đến thư mục chứa script rồi chạy:

```bash
python3 inspect_argv.py alpha "hai tu" '--mode=fast'
```

Trong PowerShell, nếu lệnh Python khả dụng với tên `python`, chạy:

```powershell
python .\inspect_argv.py alpha 'hai tu' '--mode=fast'
```

Phần quan trọng của kết quả dự kiến:

```text
sys.argv[0]: 'inspect_argv.py'           # hoặc đường dẫn tương ứng
Argument count: 3
sys.argv[1] = 'alpha'
sys.argv[2] = 'hai tu'
sys.argv[3] = '--mode=fast'
```

Đường dẫn hiển thị cho Python và `sys.argv[0]` phụ thuộc cách bạn khởi chạy script. Nếu máy không có Python, có thể sử dụng một ngôn ngữ hoặc runtime khác có khả năng in từng đối số; mục tiêu là quan sát kết quả truyền tham số, không phụ thuộc riêng Python.

**Điều cần chú ý:** Ký tự nháy bao quanh `hai tu` ở dòng lệnh dùng để xác định ranh giới đối số. Python nhận nội dung `hai tu`, không nhận hai dấu nháy như một phần của chuỗi. Dấu nháy xuất hiện trong kết quả `repr()` là cách Python trình bày giá trị khi in.

## 4. Kiểm tra đối số nhanh mà không cần tạo tệp

Nếu đã cài Python, bạn có thể dùng lệnh `-c` để in danh sách đối số ngay trong terminal. Ví dụ trong Bash:

```bash
python3 -c 'import sys; print(repr(sys.argv))' alpha "hai tu" '*.txt'
```

Trong PowerShell:

```powershell
python -c 'import sys; print(repr(sys.argv))' alpha 'hai tu' '*.txt'
```

Với các cách gọi này, kết quả điển hình là:

```text
['-c', 'alpha', 'hai tu', '*.txt']
```

Trong chế độ `python -c`, Python đặt `sys.argv[0]` là `'-c'`; những chuỗi phía sau là đối số được chuyển cho đoạn mã Python. Lệnh này xác minh **những gì Python nhìn thấy**, giúp phân tích nhanh tác động của quoting và truyền tham số. Nó không hiển thị toàn bộ đối số mà chính trình thông dịch Python nhận ở cấp hệ điều hành.

Khi muốn kiểm tra một câu lệnh hiện hữu, hãy giữ nguyên các đối số đáng nghi và thay chương trình đích bằng một công cụ in đối số tương thích. Không nên suy đoán rằng kết quả trong một runtime đại diện hoàn toàn cho mọi chương trình, nhất là khi có quy tắc phân tích dòng lệnh riêng trên Windows.

## 5. Dấu cách, quoting và đối số rỗng

Ranh giới giữa các đối số thường được xác định trong quá trình shell phân tích cú pháp. Dấu cách có thể phân tách các từ; dấu nháy có thể giữ nhiều ký tự trong cùng một đối số.

Ví dụ trong Bash:

```bash
python3 inspect_argv.py mot hai
python3 inspect_argv.py "mot hai"
python3 inspect_argv.py ""
```

Kết quả tương ứng về **đối số người dùng**:

| Lệnh | Đối số truyền cho script |
| --- | --- |
| `... mot hai` | Hai đối số: `'mot'`, `'hai'` |
| `... "mot hai"` | Một đối số: `'mot hai'` |
| `... ""` | Một đối số rỗng: `''` |

Một đối số rỗng khác hoàn toàn với việc không có đối số. Đây là điểm quan trọng khi chương trình cho phép cấu hình giá trị trống hoặc cần phân biệt “người dùng truyền chuỗi trống” với “người dùng không truyền tham số”.

Trong PowerShell, quy tắc truyền đối số cho **chương trình native** khác nhau giữa phiên bản cũ và mới. PowerShell 7.3 trở lên có cơ chế truyền đối số native mới, với hành vi phụ thuộc `$PSNativeCommandArgumentPassing`; Windows PowerShell 5.1 và chế độ `Legacy` có thể xử lý dấu nháy nhúng và đối số rỗng khác với kỳ vọng. Nếu ví dụ với `''` cho kết quả khác giữa hai phiên, hãy kiểm tra phiên bản PowerShell và cơ chế truyền tham số, thay vì cho rằng script Python lỗi.

Đối với Bash, có thể tự kiểm tra ngay bằng lệnh nội bộ mà không cần Python:

```bash
bash -c 'printf "So doi so: %s\n" "$#"; i=1; for value in "$@"; do printf "argv[%s]=<%s>\n" "$i" "$value"; i=$((i+1)); done' _ alpha "hai tu" ""
```

Trong cú pháp `bash -c 'đoạn lệnh' tên_cho_0 đối_số_1 ...`, ký hiệu `_` trở thành `$0` của shell con; ba giá trị tiếp theo lần lượt trở thành `$1`, `$2`, `$3`. Cặp dấu `<>` trong output giúp người học nhận ra đối số rỗng.

## 6. Mở rộng biến: khác biệt quan trọng giữa Bash và PowerShell

Xem ví dụ Bash sau:

```bash
name='bao cao.txt'
python3 inspect_argv.py $name
python3 inspect_argv.py "$name"
```

Trong Bash mặc định, việc mở rộng biến `$name` **không đặt trong dấu nháy** có thể dẫn đến tách từ theo `IFS`, khiến `bao` và `cao.txt` thành hai đối số. Nếu kết quả chứa ký tự đại diện, việc mở rộng tên tệp cũng có thể xảy ra. Khi dùng `"$name"`, toàn bộ giá trị được giữ thành một đối số (kể cả trường hợp giá trị rỗng).

Trong PowerShell:

```powershell
$name = 'bao cao.txt'
python .\inspect_argv.py $name
python .\inspect_argv.py "$name"
```

Một biến chuỗi như `$name` thường được truyền thành **một đối số** trong cả hai lệnh. Đây là khác biệt dễ gây lỗi khi mang nguyên cách viết script Bash sang PowerShell. Ngược lại, một mảng trong PowerShell có thể được trải thành nhiều đối số khi truyền đến chương trình ngoài; hãy quan sát thực tế thay vì suy ra từ biểu diễn văn bản.

Đối với Bash, bạn nên dùng `"$variable"` khi muốn truyền giá trị biến thành đúng một đối số. Với đường dẫn, hãy coi việc giữ nguyên chuỗi là hành vi mặc định cần hướng đến. Nếu cố ý tách một giá trị thành nhiều đối số, hãy sử dụng cấu trúc dữ liệu phù hợp thay vì dựa vào việc tách từ không kiểm soát.

## 7. Ký tự `*`, `?` và mở rộng tên tệp

Trong Bash, ký tự đại diện không được bảo vệ bởi dấu nháy thường có thể được mở rộng thành danh sách tên tệp phù hợp:

```bash
python3 inspect_argv.py *.txt
python3 inspect_argv.py '*.txt'
```

Nếu thư mục hiện tại có `a.txt` và `b.txt`, lệnh đầu thường truyền hai đối số `a.txt`, `b.txt`, còn lệnh thứ hai truyền một đối số có nội dung nguyên văn `*.txt`. Nếu không có tệp khớp, Bash mặc định thường giữ nguyên `*.txt`; các thiết lập như `nullglob` hoặc `failglob` có thể làm thay đổi hành vi này.

PowerShell có hệ thống wildcard riêng, đặc biệt khi truyền tham số cho các cmdlet như `Get-ChildItem`. Khi truyền đối số cho chương trình ngoài, không nên mặc định rằng PowerShell sẽ mở rộng glob giống Bash; nhiều chương trình native nhận nguyên văn mẫu và tự quyết định xử lý. Vì vậy, cùng một lệnh chứa `*.txt` có thể có số lượng đối số khác nhau tùy shell và chương trình đích.

Để kiểm tra chính xác, hãy dùng chương trình in đối số. Nếu mục tiêu của lệnh là để ứng dụng nhận chính ký tự `*`, hãy dùng quoting phù hợp với shell đang sử dụng.

## 8. Tùy chọn, đối số dữ liệu và dấu `--`

Đối với nhiều chương trình CLI, các chuỗi bắt đầu bằng `-` hoặc `--` được trình phân tích tham số của **chính chương trình đó** xem là tùy chọn:

```bash
grep -n 'ERROR' app.log
```

Ở đây, `-n` là tùy chọn của `grep`, `'ERROR'` là mẫu tìm kiếm và `app.log` là đường dẫn tệp. Shell không tự hiểu ý nghĩa nghiệp vụ của `-n`; nó chủ yếu truyền chuỗi đã xử lý đến chương trình.

Nếu tên tệp bắt đầu bằng dấu gạch ngang, nhiều công cụ hỗ trợ dấu `--` để kết thúc danh sách tùy chọn:

```bash
grep -n 'ERROR' -- -input.log
```

Với những công cụ tuân theo quy ước này, `-input.log` được coi là đối số tên tệp thay vì một nhóm tùy chọn. Tuy nhiên, **không phải chương trình nào cũng hỗ trợ `--`**, và cách xử lý phụ thuộc tài liệu của công cụ.

Một chi tiết dễ nhầm: `--` thường là quy ước của **chương trình nhận đối số**, không phải lệnh toàn cục yêu cầu shell ngừng xử lý ký tự đặc biệt. Ví dụ trong Bash, `tool -- *.txt` vẫn có thể mở rộng `*.txt` trước khi `tool` được gọi.

## 9. Chuyển hướng, pipeline và biến môi trường không đơn thuần là đối số

Hãy xem một câu lệnh Bash:

```bash
APP_MODE=dev grep -n 'ERROR' app.log > result.txt 2> errors.txt
```

Các phần có ý nghĩa khác nhau:

| Thành phần | Ai xử lý chính? | Kết quả |
| --- | --- | --- |
| `APP_MODE=dev` ở đầu lệnh | Bash | Đưa biến môi trường vào phạm vi thực thi của lệnh |
| `grep` | Bash phân giải, sau đó gọi chương trình | Chọn chương trình thực hiện tìm kiếm |
| `-n`, `ERROR`, `app.log` | `grep` | Những đối số chức năng mà `grep` sử dụng |
| `> result.txt` | Bash | Chuyển stdout của lệnh vào tệp |
| `2> errors.txt` | Bash | Chuyển stderr của lệnh vào tệp |

Hai chuỗi `>` và `2>` là toán tử điều khiển luồng của shell; thông thường chúng **không xuất hiện dưới dạng đối số** mà `grep` nhận. Tương tự, với pipeline:

```bash
grep 'ERROR' app.log | sort | uniq -c
```

Bash chia dòng này thành nhiều lệnh, thiết lập kết nối luồng và khởi chạy các bước thích hợp. Ký hiệu `|` không trở thành đối số thông thường của `grep`, `sort` hay `uniq`. PowerShell cũng có pipeline và chuyển hướng nhưng thường truyền **đối tượng** giữa các cmdlet PowerShell, còn cách kết nối với chương trình native và luồng lỗi phụ thuộc phiên bản và ngữ cảnh.

Sự phân biệt này quan trọng khi debug: nếu tệp đầu ra không xuất hiện, vấn đề có thể là đường dẫn, quyền ghi hoặc toán tử chuyển hướng của shell; nếu chương trình báo sai tham số, cần kiểm tra **đối số mà chương trình nhận**.

## 10. Lệnh nội bộ, alias và tên chương trình thực sự

Không phải mọi từ đứng đầu dòng lệnh đều trỏ thẳng đến một tệp thực thi. Shell có thể nhận diện **alias**, hàm, lệnh nội bộ, cmdlet hoặc chương trình bên ngoài.

Ví dụ trong Bash:

```bash
type -a echo
type -a python3
command -v git
```

`type -a` cho biết các cách Bash có thể nhận diện tên lệnh, chẳng hạn builtin, function hoặc đường dẫn chương trình. `command -v` có thể hỗ trợ tìm lệnh nhưng kết quả không phải lúc nào cũng là đường dẫn đến file thực thi, bởi tên có thể là builtin hay hàm.

Trong PowerShell:

```powershell
Get-Command echo -All
Get-Command python -All
Get-Command git -All | Select-Object Name, CommandType, Source, Definition
```

PowerShell có quy tắc phân giải lệnh riêng. Ví dụ `echo` thường là alias của `Write-Output`, một cmdlet PowerShell; nó không tương đương với việc gọi một chương trình `echo.exe` độc lập. Lệnh `where` trong PowerShell cũng có thể là alias của `Where-Object`; nếu muốn gọi công cụ Windows, hãy chỉ rõ `where.exe`.

Khi biết đường dẫn chương trình ngoài, bạn có thể gọi trực tiếp để giảm phụ thuộc vào `PATH`:

```bash
/usr/bin/python3 --version
```

```powershell
& 'C:\Path To Python\python.exe' --version
```

Đường dẫn PowerShell ở trên là ví dụ, phải thay bằng vị trí cài đặt thực tế. Toán tử `&` của PowerShell gọi chương trình từ một chuỗi biểu diễn đường dẫn. Lệnh gọi bằng đường dẫn tuyệt đối giúp xác nhận bạn đang sử dụng bản chương trình nào, nhất là khi cùng một công cụ được cài nhiều phiên bản hoặc có wrapper.

## 11. Quan sát một tiến trình đang chạy từ hệ điều hành

Chương trình tự in đối số là cách rõ ràng nhất để biết **logic ứng dụng** nhìn thấy gì. Nếu chương trình không hỗ trợ chế độ debug như vậy, đôi khi có thể kiểm tra dòng lệnh của tiến trình bằng công cụ hệ điều hành.

### Linux: `ps` và `/proc`

Nếu biết PID của tiến trình, thử:

```bash
ps -p 12345 -o pid=,comm=,args=
```

Thay `12345` bằng PID thực tế. Cột `comm` thường là tên lệnh ở mức tiến trình; cột `args` thường hiển thị biểu diễn dòng lệnh được dùng để chạy tiến trình. Tùy công cụ, độ rộng màn hình và quyền truy cập, dữ liệu có thể bị cắt ngắn, không đầy đủ hoặc đã thay đổi sau khi tiến trình bắt đầu.

Trên Linux, `/proc/<PID>/cmdline` có thể chứa các đối số được ngăn cách bằng byte NUL (`\0`). Ví dụ với PID thử nghiệm:

```bash
tr '\0' '\n' < /proc/12345/cmdline
```

Phép chuyển NUL thành xuống dòng giúp quan sát nhanh, nhưng không phân biệt tốt một đối số rỗng với phần định dạng dòng; nó cũng không giải quyết trường hợp nội dung đối số có xuống dòng. Để phân tích chính xác cần đọc dữ liệu dạng byte và giữ ranh giới NUL, đồng thời lưu ý rằng tiến trình có thể thay đổi vùng thông tin dùng để hiển thị đối số.

### Windows: thông tin dòng lệnh của tiến trình

Trên Windows, có thể dùng PowerShell để xem thông tin tiến trình qua CIM/WMI:

```powershell
Get-CimInstance Win32_Process -Filter 'ProcessId = 12345' |
    Select-Object ProcessId, Name, ExecutablePath, CommandLine
```

Thay PID bằng giá trị phù hợp. `ExecutablePath` cho biết đường dẫn file thực thi nếu có thể truy xuất; `CommandLine` thể hiện chuỗi dòng lệnh của tiến trình. Quyền truy cập và trạng thái tiến trình có thể khiến một vài trường trống.

**Giới hạn quan trọng:** Dữ liệu `CommandLine` trên Windows là chuỗi được hệ điều hành hoặc công cụ trả về; nó **không tự chứng minh** một thư viện bên trong chương trình đã phân tách chuỗi đó thành những đối số gì. Muốn biết chính xác giá trị sau khi chương trình xử lý, hãy quan sát từ ứng dụng hoặc runtime thực tế.

Không ghi toàn bộ dòng lệnh của tiến trình lên kênh công khai nếu có nguy cơ chứa mật khẩu, token, khóa truy cập hoặc thông tin nội bộ. Trên nhiều hệ thống, đối số tiến trình có thể nhìn thấy được bởi người dùng hoặc công cụ giám sát có đủ quyền. Hãy ưu tiên cơ chế quản lý bí mật phù hợp thay vì truyền bí mật trên dòng lệnh.

## 12. Quy trình chẩn đoán khi lệnh nhận sai tham số

Giả sử chương trình thông báo không tìm được `bao` và `cao.txt`, trong khi bạn muốn xử lý một tệp `bao cao.txt`. Thay vì sửa mò cú pháp, hãy lần theo các lớp:

1. **Xác định shell và chế độ chạy.** Lệnh đang chạy trong Bash, PowerShell, một task của IDE hay một script? Cùng một chuỗi có thể được xử lý khác nhau.
2. **Xác định tên lệnh thực sự.** Dùng `type -a` trong Bash hoặc `Get-Command -All` trong PowerShell để kiểm tra alias, hàm, cmdlet và chương trình ngoài.
3. **Kiểm tra thư mục làm việc.** Dùng `pwd` hoặc `Get-Location`; đường dẫn tương đối được phân giải từ ngữ cảnh làm việc phù hợp với chương trình.
4. **In từng đối số.** Dùng `inspect_argv.py`, lệnh Python `-c` hoặc chế độ chẩn đoán của ứng dụng. Tập trung vào số đối số, giá trị rỗng, dấu cách, ký tự đại diện và thứ tự tham số.
5. **Kiểm tra quy tắc của chương trình.** Một chuỗi được chuyển thành công vẫn có thể bị chương trình coi là tùy chọn, đường dẫn hoặc biểu thức có ý nghĩa riêng. Kiểm tra tài liệu về `--`, escape và cú pháp đối số của công cụ.
6. **Kiểm tra kết quả và mã thoát.** Đọc stdout, stderr và mã thoát ngay sau chương trình để phân biệt lỗi phân giải lệnh với lỗi xử lý dữ liệu.

Ví dụ cách sửa lỗi khoảng trắng trong đường dẫn Bash:

```bash
# Có thể thành hai đối số nếu biến chứa dấu cách
file='bao cao.txt'
python3 inspect_argv.py $file

# Giữ nguyên đường dẫn thành một đối số
python3 inspect_argv.py "$file"
```

Nếu lỗi nằm ở tên chương trình chứ không phải tham số, hãy kiểm tra `PATH` và đường dẫn file thực thi trước. Nếu lệnh chạy được trong terminal ngoài nhưng lỗi trong IDE, hãy đối chiếu môi trường được kế thừa, shell được chọn và CWD của đúng phiên đang chạy.

## 13. Bài tập thực hành

**Bài 1 — Đếm đối số.** Dùng `inspect_argv.py` để truyền lần lượt `a b`, `"a b"` và một đối số rỗng. Ghi lại số đối số và giá trị từng phần tử. Nếu dùng Windows PowerShell cũ, hãy ghi nhận sự khác biệt khi truyền chuỗi rỗng.

**Bài 2 — Mở rộng biến.** Tạo biến chứa tên đường dẫn có dấu cách trong Bash và PowerShell. So sánh kết quả khi gọi chương trình in đối số bằng cách dùng biến có và không có dấu nháy. Giải thích vì sao kết quả có thể khác giữa hai shell.

**Bài 3 — Wildcard.** Trong một thư mục thử nghiệm có hai tệp `.txt`, thử truyền `*.txt` và `'*.txt'` cho chương trình quan sát đối số. Dự đoán kết quả trước khi chạy và giải thích ai đã xử lý ký tự `*`.

**Bài 4 — Tên chương trình.** Kiểm tra `echo`, `git` hoặc `python` bằng `type -a` (Bash) hay `Get-Command -All` (PowerShell). Phân loại tên nào là builtin/alias/cmdlet và tên nào trỏ đến chương trình ngoài.

**Bài 5 — Quan sát tiến trình.** Khởi chạy một chương trình thử nghiệm đang chạy đủ lâu để quan sát, lấy PID và xem dòng lệnh của tiến trình qua công cụ hệ điều hành phù hợp. So sánh thông tin cấp hệ điều hành với đối số do chính ứng dụng in ra; trình bày giới hạn của từng nguồn.

**Bài 6 — Truy vết lỗi.** Một script được gọi bằng lệnh `tool --input bao cao.txt > out.log` nhưng ứng dụng báo “unexpected argument”. Hãy chỉ ra phần nào được shell xử lý, phần nào có thể là đối số của `tool`, cách quoting để giữ tên tệp có khoảng trắng và cách kiểm chứng kết quả sửa.

Khi phân tích lệnh CLI, hãy giữ rõ bốn tầng: **văn bản ban đầu → shell xử lý → chương trình/đối số thực tế → logic phân tích tham số của ứng dụng**. Việc quan sát từng tầng giúp bạn viết lệnh đáng tin cậy, phát hiện lỗi quoting và tự động hóa an toàn trong Bash, PowerShell cũng như các môi trường terminal tích hợp.
