# Khác biệt giữa chạy chương trình trực tiếp và qua một shell

## 1. Tại sao hai cách chạy “cùng một lệnh” có thể cho kết quả khác nhau?

Giả sử bạn muốn chạy công cụ để xử lý một file có tên `báo cáo tháng 12.txt`. Khi gõ lệnh trong Bash, shell đọc dấu nháy, nhận diện toán tử và truyền đối số đã xử lý cho chương trình. Khi một ứng dụng gọi chương trình **trực tiếp** qua API tạo tiến trình, ứng dụng có thể truyền tên chương trình và từng đối số riêng, không cần thêm một shell phân tích chuỗi lệnh. Ngược lại, nếu ứng dụng giao cả **chuỗi lệnh** cho một shell, shell sẽ diễn giải cú pháp của chuỗi trước khi gọi chương trình.

Điểm khác biệt này ảnh hưởng đến quoting, đường dẫn, biến môi trường, wildcard, pipeline, chuyển hướng, mã thoát và đặc biệt là cách xử lý dữ liệu đầu vào chưa tin cậy.

Bài học nằm trong chương **Thực thi lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, tập trung vào việc làm chủ shell, đường dẫn, biến môi trường, luồng vào/ra, pipeline và tự động hóa bằng Bash hoặc PowerShell. Sau bài này, bạn có thể:

- Phân biệt lời gọi chương trình trực tiếp, việc thực thi một dòng trong shell đang mở và việc **khởi chạy thêm shell** để xử lý chuỗi lệnh.
- Mô tả dữ liệu nào được truyền nguyên vẹn thành đối số và dữ liệu nào được shell diễn giải.
- Chọn phương thức chạy thích hợp cho một chương trình, script, pipeline hoặc lệnh nội bộ.
- Kiểm soát quoting, đường dẫn, môi trường, thư mục làm việc, stdout/stderr và mã thoát.
- Nhận biết nguyên nhân của lỗi “chạy được trong terminal nhưng thất bại khi gọi từ code” và ngăn **shell injection**.

## 2. Thuật ngữ và mô hình thực thi

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Chương trình thực thi** | File chứa mã thực thi hoặc chương trình được nạp bằng trình thông dịch phù hợp | `git`, `python`, `node`, `tool.exe` |
| **Tiến trình** | Một lần chạy của chương trình, có PID, môi trường và các luồng dữ liệu riêng | Một lần chạy `python app.py` |
| **Đối số (arguments)** | Dữ liệu chương trình nhận khi khởi động | `["--output", "my file.txt"]` |
| **Shell** | Bộ phân tích và thực thi ngôn ngữ lệnh | Bash, `/bin/sh`, PowerShell, `cmd.exe` |
| **Lệnh nội bộ** | Thao tác do shell hoặc môi trường shell cung cấp | `cd` của Bash; `Set-Location` của PowerShell |
| **Lời gọi trực tiếp** | Chương trình gọi cơ chế tạo tiến trình mà không nhờ một shell trung gian đọc *chuỗi lệnh* | Python `subprocess.run([...], shell=False)` |
| **Lời gọi qua shell** | Một shell nhận đoạn lệnh, phân tích cú pháp, rồi thực hiện các hành động cần thiết | `bash -c '...'`, `cmd.exe /c ...`, `pwsh -Command '...'` |

**Phân biệt quan trọng:** nếu bạn **gõ** `git status` tại dấu nhắc Bash, Bash vẫn phân tích dòng này và tìm chương trình `git`. Sau bước phân tích, Bash có thể chạy `git` như một chương trình bên ngoài mà không khởi chạy thêm `bash -c`. Trong bài này, “gọi trực tiếp” chủ yếu chỉ việc một **ứng dụng gọi chương trình qua API** bằng tên/chỉ dẫn thực thi và đối số; “qua shell” là chủ động yêu cầu một **trình thông dịch lệnh** xử lý đoạn lệnh.

Một API dùng `shell=False` vẫn có thể cố ý chạy chương trình `bash` hoặc `pwsh`; khi đó **chính chương trình được gọi là shell**, và chuỗi truyền qua `-c`/`-Command` vẫn sẽ được shell đó phân tích. Tên tùy chọn `shell=False` chỉ nói rằng thư viện không tự chèn một shell trung gian cho lời gọi ban đầu.

```mermaid
flowchart TD
    A["Ứng dụng muốn thực thi thao tác"] --> B{"Cách gọi?"}
    B -->|"Trực tiếp"| C["Chọn chương trình và truyền đối số"]
    C --> D["API tạo tiến trình của hệ điều hành"]
    D --> E["Chương trình nhận đối số và chạy"]
    B -->|"Qua shell"| F["Giao đoạn lệnh cho shell"]
    F --> G["Shell phân tích toán tử, biến, quoting..."]
    G --> H["Lệnh nội bộ / pipeline / chương trình ngoài"]
    H --> D
    E --> I["Kết quả, luồng ra và trạng thái kết thúc"]
    H --> I
```

Sơ đồ là mô hình tổng quát. Một lệnh nội bộ được shell thực hiện có thể không tạo thêm tiến trình ngoài; một pipeline có thể tạo nhiều tiến trình, và mỗi hệ điều hành có API khác nhau.

## 3. So sánh hành vi theo từng tiêu chí

| Tiêu chí | Gọi trực tiếp chương trình | Giao chuỗi lệnh cho shell |
|---|---|---|
| Dữ liệu gọi | Chọn file chương trình, truyền từng đối số (hoặc biểu diễn tương đương theo API) | Truyền đoạn lệnh theo cú pháp của shell |
| Dấu cách và quoting | Không cần tự đặt nháy theo **cú pháp shell** cho các phần tử đối số; trên Windows thư viện còn phải mã hóa đối số thành dòng lệnh native | Shell phải phân tích dấu nháy và ký tự escape |
| `*`, `?`, `~`, biến shell | Không tự mang ý nghĩa mở rộng của Bash/PowerShell | Có thể được diễn giải, tùy shell và vị trí cú pháp |
| `|`, `>`, `&&` | Thường là dữ liệu đối số nếu truyền nguyên văn | Có thể là toán tử pipeline, redirect, điều kiện |
| Lệnh nội bộ | Không chạy trực tiếp như một executable nếu không có chương trình tương ứng | Shell có thể chạy builtin, function, alias/cmdlet của nó |
| Môi trường/working directory | Ứng dụng cấu hình trực tiếp khi tạo tiến trình hoặc dùng giá trị kế thừa | Shell cũng nhận môi trường/working directory, có thể thay đổi chúng trong quá trình diễn giải |
| Luồng ra, mã thoát | Thu thập từ tiến trình được gọi | Thu thập từ shell; mã trả về có thể phản ánh quy tắc shell hoặc pipeline |
| Dữ liệu không tin cậy | Dễ giữ dữ liệu thành một đối số nguyên vẹn | Có nguy cơ dữ liệu bị diễn giải thành cú pháp lệnh nếu ghép chuỗi không an toàn |
| Tính di động | Ít phụ thuộc ngữ pháp shell; vẫn phụ thuộc chương trình và hệ điều hành | Phụ thuộc shell, phiên bản, cách quoting và tiện ích có sẵn |

Không phải mọi chương trình đều tự hiểu glob, biến hay đường dẫn kiểu `~`. Khi gọi trực tiếp, nếu muốn mở rộng chúng, ứng dụng **phải tự thực hiện** bằng thư viện hoặc truyền cho chương trình có chức năng tương ứng.

## 4. Điều gì xảy ra ở tầng hệ điều hành?

### 4.1. Hệ Unix và mô hình chương trình + argv

Trên Linux và các hệ Unix, việc thực thi chương trình trực tiếp thường liên quan đến họ API `execve`, truyền đường dẫn executable, mảng đối số `argv` và môi trường `envp`. Ứng dụng khởi chạy tiến trình con thường kết hợp các cơ chế tạo tiến trình và nạp chương trình như `fork`/`exec` hoặc `posix_spawn`.

Ở mức khái niệm:

```text
program = "/usr/bin/example"
argv    = ["/usr/bin/example", "--name", "Báo cáo tháng 12"]
env     = {...}

Hệ điều hành nạp chương trình.
Chương trình nhận một đối số --name và một giá trị có dấu cách.
```

Không có bước tự động hiểu `|` hoặc `>` như toán tử shell. Những ký tự ấy chỉ có ý nghĩa đặc biệt nếu chương trình tự phân tích chúng.

Khi giao một đoạn lệnh cho `/bin/sh -c`, shell nhận chuỗi, nhận biết toán tử, mở rộng giá trị theo ngữ pháp của nó và khởi chạy các chương trình cần thiết. `/bin/sh` không được đảm bảo có mọi tính năng riêng của **Bash**, chẳng hạn `[[ ... ]]`, mảng Bash hoặc `set -o pipefail`.

### 4.2. Trên Windows: không có bản sao y hệt execve

Windows cung cấp các API như `CreateProcessW`. Đối với chương trình native Windows, API này nhận thông tin executable và **một chuỗi dòng lệnh**; cách chuyển chuỗi đó thành các phần tử tương đương `argv` phụ thuộc quy ước và runtime của chương trình đích. Nhiều thư viện cấp cao, chẳng hạn Python `subprocess`, giúp chuyển một **danh sách đối số** thành dạng dòng lệnh native đúng quy tắc phổ biến cho chương trình đích.

Vì vậy, “trực tiếp” trên Windows **không có nghĩa kernel nhận nguyên một mảng argv giống POSIX**. Nó có nghĩa ứng dụng yêu cầu tạo tiến trình native mà không yêu cầu `cmd.exe` hoặc PowerShell diễn giải cú pháp shell. Những file batch `.bat`/`.cmd` là trường hợp cần chú ý: tùy API và cách khởi chạy, chúng có thể được xử lý qua `cmd.exe`, ngay cả khi mã gọi không yêu cầu một shell theo cách thông thường.

Khi dùng một chuỗi như `dir & echo done` với `cmd.exe /c`, `cmd.exe` sẽ giải thích `&` theo cú pháp của nó. Còn nếu đưa chính chuỗi đó làm đối số cho chương trình khác, chương trình ấy chỉ nhận dữ liệu.

## 5. Phân tích ví dụ: chuỗi lệnh khác danh sách đối số

Giả sử một chương trình phải nhận đúng hai đối số:

1. `--name`
2. `Báo cáo tháng 12`

Với Python, cách truyền rõ ràng là:

```python
import subprocess
import sys

subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(repr(sys.argv[1:]))",
        "--name",
        "Báo cáo tháng 12",
    ],
    check=True,
    shell=False,  # mặc định; viết rõ để minh họa
)
```

Kết quả dự kiến là:

```text
['--name', 'Báo cáo tháng 12']
```

Mỗi phần tử trong danh sách chỉ định **một đối số logic**. Dấu cách trong `Báo cáo tháng 12` không khiến giá trị bị phân tách thành ba đối số bởi Bash hoặc PowerShell, vì Python không giao đoạn lệnh này cho một shell phân tích.

Nếu dùng shell, bạn phải biểu diễn một đoạn lệnh hợp lệ **theo ngữ pháp shell cụ thể**. Ví dụ dành cho Unix với `/bin/sh`:

```python
import subprocess

subprocess.run(
    "printf '<%s>\\n' 'Báo cáo tháng 12'",
    shell=True,
    check=True,
)
```

Ở đây dấu nháy đơn là cú pháp của `sh` để giữ khoảng trắng trong một đối số; shell phân tích rồi mới thực hiện lệnh `printf`. Đầu ra dự kiến: `<Báo cáo tháng 12>`.

**Không coi hai ví dụ là một phép thay thế một-một:** ví dụ đầu gọi Python trực tiếp, ví dụ sau chạy một đoạn lệnh shell. Mục đích là đối chiếu **cơ chế truyền đối số**.

## 6. Quoting, biến và wildcard: ai chịu trách nhiệm diễn giải?

Trong Bash tương tác, khi gõ:

```bash
filename='báo cáo tháng 12.txt'
printf 'Đối số: <%s>\n' "$filename"
```

Bash mở rộng `"$filename"` thành **một đối số**. Nếu đưa giá trị này cho một chương trình qua API trực tiếp, ứng dụng có thể cung cấp nguyên chuỗi `báo cáo tháng 12.txt` làm một đối số, không cần bọc nó bằng dấu nháy Bash.

So sánh các chuỗi được truyền **trực tiếp** dưới dạng đối số:

| Đối số nguyên văn | Gọi trực tiếp thường truyền | Giao cho Bash xử lý như đoạn lệnh |
|---|---|---|
| `*.txt` | Chuỗi `*.txt` | Có thể mở rộng thành danh sách file khớp glob |
| `$HOME` | Chuỗi `$HOME` | Có thể mở rộng thành giá trị biến `HOME` |
| `a b` | Một đối số nếu nó là một phần tử của danh sách đối số | Nếu viết không có quoting, thường là hai từ |
| `~/notes` | Chuỗi `~/notes` | Bash có thể mở rộng `~` khi ở vị trí thích hợp |
| `a; echo b` | Một đối số chứa dấu chấm phẩy | Nếu được chèn trực tiếp vào mã lệnh shell, `;` có thể ngăn cách hai lệnh |

Với PowerShell, cú pháp và quy tắc mở rộng khác Bash:

```powershell
$name = 'Báo cáo tháng 12'
Write-Output "Tên: $name"     # nội suy biến trong chuỗi nháy kép
Write-Output 'Tên: $name'     # giữ nguyên ký tự $name
```

PowerShell có các quy tắc truyền đối số riêng cho cmdlet và chương trình native; hành vi phụ thuộc phiên bản và chế độ truyền đối số native. Đừng lấy quy tắc quoting của `cmd.exe`, Bash hoặc PowerShell rồi áp dụng sang shell khác.

**Nguyên tắc:** quoting giải quyết vấn đề ở một tầng phân tích cụ thể. Dấu nháy **có thể trở thành ký tự dữ liệu** nếu được truyền nguyên văn cho chương trình trực tiếp, thay vì được một shell loại bỏ khi phân tích.

## 7. Gọi lệnh trong Bash: ba ngữ cảnh dễ nhầm

### 7.1. Gõ trực tiếp tại dấu nhắc

```bash
git --version
```

Bash đang mở phân tích lệnh, tìm `git` (có thể qua `PATH`), chuẩn bị đối số `--version` rồi yêu cầu hệ điều hành chạy executable. Không cần tạo thêm một Bash chỉ để phân tích lại chuỗi lệnh.

### 7.2. Chủ động gọi một Bash mới

```bash
bash -c 'printf "Shell con: %s\\n" "$BASH_VERSION"'
```

Bash **hiện tại** phân tích câu lệnh bên ngoài, khởi chạy chương trình `bash`. Bash **con** nhận đoạn lệnh sau `-c` và phân tích nó lần nữa. Dấu nháy đơn bên ngoài giúp ngăn Bash cha mở rộng `$BASH_VERSION` trước; dấu nháy kép bên trong được Bash con xử lý.

Đây là hai lớp phân tích, dễ gây lỗi khi phải nhúng nhiều tầng dấu nháy hoặc biến.

### 7.3. Chạy một script so với source script

```bash
bash ./task.sh     # chạy script bằng tiến trình Bash riêng
./task.sh          # thực thi file trực tiếp nếu có quyền và trình thông dịch phù hợp
source ./task.sh   # nạp và thực thi trong phiên Bash hiện tại
```

Ba câu lệnh không tương đương về vòng đời trạng thái. `bash ./task.sh` gọi trình thông dịch cụ thể; `./task.sh` yêu cầu cơ chế thực thi file (thường dùng shebang nếu đó là script trên Unix); `source` thực thi nội dung ngay trong phiên Bash hiện tại, nên có thể thay đổi biến, alias, hàm, tùy chọn hoặc thư mục làm việc của phiên.

Trong shell script, nếu bạn gọi trực tiếp một chương trình như `git`, script vẫn do Bash đọc, nhưng `git` không nhận toàn bộ dòng lệnh thô của Bash. Bash sẽ phân tích cú pháp và truyền các đối số đã xử lý.

## 8. PowerShell và cmd.exe: hai shell khác ngôn ngữ

### 8.1. Chạy chương trình native từ PowerShell

Trong một phiên PowerShell:

```powershell
$git = (Get-Command git -CommandType Application).Source
& $git --version
$exitCode = $LASTEXITCODE
Write-Output "Native exit code: $exitCode"
```

`&` là toán tử gọi của PowerShell; nó cho phép gọi executable từ đường dẫn lưu trong biến. PowerShell phân tích phần lệnh bạn gõ, nhưng thao tác gọi chương trình native **không mặc nhiên mở thêm `cmd.exe`** để diễn giải lệnh như một chuỗi.

Để xem tên lệnh đang chỉ đến thứ gì:

```powershell
Get-Command git -All
Get-Command dir -All
```

`dir` trong PowerShell thường là alias của `Get-ChildItem`, trong khi `dir` của `cmd.exe` là lệnh nội bộ của `cmd`. Khi hai shell dùng tên giống nhau, hành vi có thể khác đáng kể.

### 8.2. Chủ động yêu cầu cmd.exe phân tích đoạn lệnh

```powershell
cmd.exe /c "echo Hello from cmd & echo Second command"
```

PowerShell phân tích lời gọi bên ngoài, sau đó `cmd.exe` đọc đoạn lệnh và diễn giải ký tự `&` như toán tử phân cách các lệnh. Chạy `cmd.exe /c` có thể hữu ích cho file batch hoặc cú pháp riêng của `cmd`, nhưng đừng dùng nó làm lựa chọn mặc định để chạy executable bất kỳ.

### 8.3. Chủ động yêu cầu PowerShell con chạy đoạn lệnh

```powershell
pwsh -NoProfile -Command 'Write-Output "Hello from child PowerShell"'
```

`pwsh` là executable của PowerShell hiện đại (PowerShell 7+). Trên hệ chỉ có Windows PowerShell, executable có thể là `powershell.exe`. `-Command` yêu cầu PowerShell con phân tích đoạn lệnh; `-NoProfile` tránh tải nhiều cấu hình cá nhân lúc khởi động.

Nếu tự động hóa từ một chương trình khác và cần chạy cmdlet, hãy **gọi PowerShell rõ ràng**; đừng giả định một tùy chọn `shell=True` của thư viện ứng dụng sẽ chọn PowerShell.

### 8.4. Start-Process không đồng nghĩa với “chạy chuỗi shell”

```powershell
$proc = Start-Process -FilePath 'notepad.exe' -PassThru -Wait
Write-Output "Đã kết thúc với mã: $($proc.ExitCode)"
```

`Start-Process` chủ yếu khởi chạy một tiến trình. Nó có các tùy chọn riêng về cửa sổ, chờ tiến trình, thư mục làm việc hoặc chuyển hướng luồng. Tham số `-ArgumentList` có những quy tắc ghép/quoting cần kiểm tra kỹ khi đối số chứa khoảng trắng. Với lời gọi native đơn giản trong PowerShell, toán tử `&` và cách truyền đối số rõ ràng thường dễ theo dõi hơn.

## 9. Pipeline, chuyển hướng và toán tử điều kiện

Shell được chọn khi bạn cần những cấu trúc là **ngôn ngữ của shell**.

Ví dụ trong Bash:

```bash
printf 'one\ntwo\n' | grep two > selected.txt
```

Bash nhận diện:

- `|`: nối đầu ra của phần trước với đầu vào phần sau;
- `>`: mở file đích và chuyển hướng stdout;
- chuỗi nháy đơn: giữ nguyên nội dung trong đối số của `printf`.

Chương trình `grep` **không nhận `|` làm đối số** trong lệnh này. Shell đã kết nối các luồng trước khi các chương trình xử lý dữ liệu.

Nếu gọi trực tiếp như sau:

```python
subprocess.run(
    ["grep", "two", "|", "cat", ">", "selected.txt"],
    shell=False,
)
```

`grep` sẽ xem `|`, `cat`, `>` và `selected.txt` là các đối số/tên file, khiến lệnh có khả năng thất bại vì không có các file tương ứng. **Không có pipeline hay redirect** nào được tạo tự động.

### Không cần shell để xây pipeline

Ứng dụng vẫn có thể tự nối các luồng giữa các tiến trình:

```python
import subprocess

producer = subprocess.Popen(
    ["printf", "one\\ntwo\\n"],
    stdout=subprocess.PIPE,
)
consumer = subprocess.run(
    ["grep", "two"],
    stdin=producer.stdout,
    capture_output=True,
    text=True,
)
producer.stdout.close()
producer.wait()

print(consumer.stdout, end="")
```

Ví dụ này dành cho Unix với các tiện ích `printf` và `grep` có sẵn. Nó chủ động tạo pipeline bằng API của ứng dụng và không cần shell phân tích ký tự `|`. Trong code thực tế, cần thiết kế xử lý lỗi của **cả hai** tiến trình và thu thập trạng thái/luồng đúng cách, nhất là khi có nhiều dữ liệu đầu ra.

Ví dụ PowerShell với cmdlet:

```powershell
Get-Process | Where-Object CPU -GT 1 | Select-Object -First 3 Name, CPU
```

Pipeline giữa các cmdlet truyền **đối tượng PowerShell**, không chỉ byte. Không thể giả định một thư viện gọi tiến trình trực tiếp sẽ tự tạo pipeline đối tượng giống PowerShell. Muốn dùng cú pháp đó từ ứng dụng khác, có thể gọi `pwsh -Command ...` hoặc sử dụng API PowerShell phù hợp.

## 10. Lệnh nội bộ, alias và hàm không phải mọi thứ đều là executable

Một chương trình gọi trực tiếp `["cd", "/tmp"]` không nhất thiết tìm được file thực thi tên `cd`. Trong Bash, `cd` là builtin vì nó cần thay đổi thư mục làm việc của chính shell; trên PowerShell, `Set-Location` là cmdlet. Đây là chức năng của môi trường shell, không phải chương trình native độc lập có thể gọi bằng mọi API tạo tiến trình.

So sánh:

```bash
cd /tmp             # thay đổi thư mục của phiên Bash đang chạy
bash -c 'cd /tmp'   # thay đổi thư mục trong Bash con, rồi Bash con kết thúc
pwd                 # shell cha vẫn giữ thư mục cũ
```

Lệnh cuối chỉ minh họa việc thay đổi của Bash con không truyền ngược thành thay đổi thư mục của Bash cha. Nếu một ứng dụng muốn chạy chương trình ở thư mục cụ thể, cách đúng thường là cấu hình **working directory của tiến trình con**.

Trong Python:

```python
from pathlib import Path
import subprocess
import sys

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getcwd())"],
    cwd=Path.cwd(),  # thay bằng thư mục đích đã xác định khi cần
    check=True,
)
```

Alias và hàm thường chỉ có trong phiên shell đã định nghĩa chúng. Một shell mới có thể không có alias/hàm của shell tương tác hiện tại, nhất là khi mở với chế độ không tải profile hoặc không tương tác. Điều đó giải thích lỗi khi một câu lệnh chạy tốt lúc gõ tay nhưng không chạy trong tác vụ nền.

## 11. Môi trường và PATH: vì sao hai cách chạy có thể tìm lệnh khác nhau?

Mỗi tiến trình có môi trường, thư mục làm việc và quyền riêng. Lời gọi trực tiếp thường có thể cấu hình chúng tường minh; lời gọi qua shell có thêm các quy tắc tìm lệnh, profile và thiết lập môi trường của shell được khởi chạy.

Ví dụ truyền một biến môi trường chỉ cho chương trình con bằng Python:

```python
import os
import subprocess
import sys

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

subprocess.run(
    [
        sys.executable,
        "-c",
        "import os; print(os.environ['APP_MODE'])",
    ],
    env=child_env,
    check=True,
    shell=False,
)
```

Kết quả dự kiến: `test`. Cách làm này tạo một bản môi trường để truyền cho tiến trình con; không cần sửa `APP_MODE` của ứng dụng cha.

Với Bash, `PATH` ảnh hưởng việc tìm lệnh ngoài bằng tên; với PowerShell và Windows, việc phân giải tên lệnh còn phụ thuộc alias, function, cmdlet, các thư mục tìm kiếm và các quy tắc executable native. Khi cần tính chắc chắn, có thể chọn **đường dẫn executable cụ thể**.

Một số nguyên nhân thực tế của khác biệt:

| Chạy được khi gõ tay nhưng không chạy trong code | Nơi cần kiểm tra |
|---|---|
| `git`, `python` hoặc công cụ khác không tìm thấy | `PATH`, đường dẫn executable, môi trường dịch vụ/IDE |
| Lệnh alias có ở terminal nhưng không có trong tác vụ | Alias/hàm thuộc phiên tương tác hoặc profile |
| Lệnh phụ thuộc `~`, `$HOME`, `$env:TEMP` | Có shell nào thực hiện mở rộng không; cú pháp của shell nào |
| Đường dẫn tương đối trỏ tới file khác | Working directory của tiến trình con |
| File có dấu cách bị tách sai | Dùng danh sách đối số trực tiếp hoặc quoting đúng ngữ pháp shell |
| Script Unix không chạy trực tiếp | Quyền thực thi, shebang, interpreter, định dạng file |
| `.ps1` không chạy bằng API gọi executable | Cần gọi `pwsh`/`powershell.exe` hoặc cơ chế thực thi PowerShell phù hợp |
| Tên trùng với builtin/alias/function | Bash: `type -a`; PowerShell: `Get-Command -All` |

**Lưu ý:** các file khởi tạo khác nhau có thể được tải với shell tương tác và shell không tương tác; `bash -c` không mặc nhiên đọc toàn bộ file cấu hình mà Bash tương tác đọc. Hãy xác định đúng môi trường khởi chạy thay vì dựa vào thói quen trong terminal của một máy.

## 12. Mã thoát, stdout/stderr và xử lý lỗi

Chạy trực tiếp cho phép ứng dụng quan sát trạng thái của tiến trình đích:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(7)"],
    capture_output=True,
    text=True,
    check=False,
)
print(result.returncode)  # 7
```

Khi đặt `check=True`, Python sẽ báo `CalledProcessError` nếu tiến trình kết thúc với trạng thái khác 0. Nếu executable không tồn tại, lời gọi trực tiếp có thể gây `FileNotFoundError` **ngay trong quá trình tạo tiến trình**, trước khi có mã thoát của chương trình đích.

Khi chạy **qua shell**, ứng dụng quan sát trạng thái của **shell** được chạy. Shell có thể truyền lại trạng thái của lệnh cuối hoặc áp dụng quy tắc khác cho pipeline, điều kiện và lỗi cú pháp. Ví dụ với `/bin/sh`:

```python
import subprocess

result = subprocess.run(
    "false; true",
    shell=True,
    check=False,
)
print(result.returncode)  # thông thường là 0 theo trạng thái lệnh cuối
```

Ví dụ này dành cho POSIX; trên Windows, `shell=True` thường dùng `cmd.exe` và các lệnh/từ khóa ở trên không có cùng ý nghĩa. Với Bash, mặc định trạng thái pipeline thường lấy từ lệnh cuối; bật `pipefail` có thể thay đổi cách tổng hợp. Không giả định `/bin/sh` có `pipefail`.

Khi viết ứng dụng, cần tách ba loại thất bại:

1. **Không thể tạo tiến trình:** executable không tồn tại, quyền không đủ hoặc đường dẫn không hợp lệ.
2. **Shell không hiểu đoạn lệnh:** lỗi quoting, cú pháp hoặc shell không hỗ trợ toán tử.
3. **Chương trình chạy nhưng báo thất bại:** ứng dụng có mã thoát khác 0, thông điệp lỗi ở `stderr` hoặc lỗi nghiệp vụ.

`stdout` và `stderr` là hai luồng riêng; shell có thể chuyển hướng chúng trước khi chạy chương trình. Python có `capture_output=True` để thu cả hai luồng. Với các chương trình xuất lượng dữ liệu lớn, nên cân nhắc xử lý luồng tuần tự thay vì giữ toàn bộ kết quả trong bộ nhớ. Không kết luận một chương trình thành công chỉ vì `stdout` có nội dung, hay thất bại chỉ vì `stderr` có dữ liệu; chương trình quyết định mã thoát.

## 13. Shell injection và ranh giới giữa dữ liệu với cú pháp

**Shell injection** xảy ra khi dữ liệu được ghép vào một chuỗi lệnh và shell diễn giải dữ liệu ấy thành cú pháp điều khiển lệnh.

Xem ví dụ minh họa (không cần chạy):

```python
import subprocess

filename_from_user = "report.txt; echo EXTRA_COMMAND"

# Cách dễ bị chèn lệnh: dữ liệu bị ghép thành mã shell.
subprocess.run("cat " + filename_from_user, shell=True)

# Cách giữ giá trị là một đối số filename.
subprocess.run(["cat", filename_from_user], shell=False)
```

Ở cách đầu, trên shell POSIX, dấu `;` có thể kết thúc lệnh `cat` và bắt đầu một lệnh `echo` mới. Ở cách sau, `cat` chỉ nhận **một đối số tên file** có chứa ký tự `;` và dấu cách; nó có thể báo không tồn tại file, nhưng sẽ không biến dữ liệu thành một lệnh thứ hai qua parser của shell. Ví dụ dùng `cat` nên chỉ áp dụng ở hệ có công cụ đó.

Cách phòng tránh ưu tiên:

- **Dùng API với danh sách đối số** và `shell=False` cho việc chạy một executable.
- Truyền giá trị người dùng bằng **đối số hoặc luồng stdin**, không ghép chúng thành mã lệnh.
- Nếu cần pipeline, mở file hoặc redirect, cân nhắc dùng API để nối luồng và quản lý file trực tiếp.
- Khi thật sự phải dùng shell, tách rõ những đoạn **cú pháp cố định do lập trình viên kiểm soát** khỏi dữ liệu; dùng escaping/quoting theo **đúng shell và đúng ngữ cảnh**, đồng thời giảm tối đa nội dung có thể nhận từ người dùng.
- Không dùng `eval` của Bash hay `Invoke-Expression` của PowerShell để xử lý dữ liệu lạ. `shlex.quote` chỉ phục vụ các quy tắc quoting POSIX phù hợp, **không phải** giải pháp dùng chung cho `cmd.exe` và PowerShell.

**Không phải shell=False làm mọi lời gọi an toàn tuyệt đối.** Chương trình đích vẫn có thể hiểu đối số đặc biệt như tùy chọn điều khiển, đường dẫn nguy hiểm hoặc câu truy vấn. Hãy kiểm tra dữ liệu theo giao diện của chương trình: ví dụ dùng `--` để kết thúc parsing tùy chọn khi chương trình hỗ trợ, giới hạn đường dẫn hợp lệ và không tự động mở file nhạy cảm.

## 14. Khi nào nên chọn từng phương thức?

| Tình huống | Khuyến nghị | Lý do |
|---|---|---|
| Chạy một executable với tham số | Gọi trực tiếp bằng danh sách đối số | Dễ kiểm soát từng đối số, không cần thêm parser shell |
| Chạy một chương trình có đường dẫn chứa dấu cách | Gọi trực tiếp, truyền đường dẫn/đối số riêng | Giảm lỗi quoting theo shell |
| Đọc hoặc ghi file từ ứng dụng | Dùng API file/stream của ngôn ngữ | Dễ quản lý encoding, lỗi và file handle |
| Nối hai chương trình thành pipeline | Dùng API nối luồng nếu phù hợp | Thu được trạng thái từng tiến trình; không cần chuỗi shell |
| Chạy cú pháp `if`, vòng lặp, builtin, function của Bash | Gọi Bash hoặc viết Bash script | Đây là cú pháp/ngữ nghĩa của Bash |
| Chạy cmdlet/pipeline đối tượng của PowerShell | Gọi PowerShell cụ thể hoặc API PowerShell | Không thể thực thi cmdlet như mọi executable native |
| Chạy batch script Windows | Dùng cách khởi chạy phù hợp với `cmd.exe` và quy tắc quoting của nó | File `.bat`/`.cmd` thuộc môi trường batch |
| Chạy đoạn shell do người dùng cung cấp | Chỉ khi đó thực sự là tính năng yêu cầu, với sandbox và quyền phù hợp | Shell có thể thực thi nhiều thao tác tùy ý |
| Tác vụ lặp lại, có nhiều lệnh | Viết script rõ ràng, xác định interpreter và điều kiện đầu vào | Dễ review, kiểm thử, logging và bảo trì |

Việc gọi qua shell đôi khi là **đúng yêu cầu** khi bạn cần ngôn ngữ shell. Nó không tự nhiên “sai” hoặc “chậm” trong mọi trường hợp. Vấn đề là chọn đúng công cụ và hiểu tầng nào xử lý cú pháp.

## 15. Thực hành: quan sát khác biệt bằng ví dụ có thể tự kiểm tra

### Bài A. Truyền nguyên vẹn một chuỗi có dấu cách và wildcard

Trên máy đã cài Python:

```python
import subprocess
import sys

args = ["Báo cáo tháng 12", "*.txt", "a;b"]

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(sys.argv[1:])",
        *args,
    ],
    capture_output=True,
    text=True,
    check=True,
)
print(result.stdout.strip())
```

**Kết quả dự kiến:** ba phần tử riêng biệt được in ra; `*.txt` và `a;b` vẫn là dữ liệu nguyên văn. Giải thích: Python truyền danh sách đối số trực tiếp, không nhờ shell mở rộng glob hoặc diễn giải dấu chấm phẩy.

### Bài B. Quan sát shell diễn giải pipeline trong Bash

Trên Linux/macOS có Bash và `grep`:

```bash
printf 'red\nblue\n' | grep blue
```

Kết quả dự kiến: chỉ có `blue`. Bash tổ chức pipeline, nối luồng dữ liệu giữa các lệnh.

Đối chiếu với gọi một chương trình qua Python mà **không** tạo pipeline:

```python
import subprocess

# Ví dụ POSIX: hai ký tự | và > trở thành đối số của printf.
subprocess.run(["printf", "<%s>\\n", "|", ">"], check=True)
```

Kết quả dự kiến gồm `<|>` và `<>>` trên hai dòng. Chúng chỉ là dữ liệu, không phải toán tử pipeline/redirect.

### Bài C. So sánh lệnh native và cmdlet trong PowerShell

```powershell
Get-Command Write-Output
Get-Command pwsh -ErrorAction SilentlyContinue
Get-Command git -ErrorAction SilentlyContinue
```

Quan sát `CommandType`: `Write-Output` là cmdlet, `git` (nếu cài) là ứng dụng native; `pwsh` là executable PowerShell hiện đại. Nếu không có `pwsh`, có thể kiểm tra `powershell.exe` trên Windows.

Tiếp tục:

```powershell
& {
    $value = 'hello'
    Write-Output $value
}
```

Đây là **script block chạy bằng PowerShell trong child scope**, không phải một chương trình native mới. Muốn tạo một phiên PowerShell con, phải gọi executable PowerShell (`pwsh` hoặc `powershell.exe`) riêng.

### Bài D. Giải thích lỗi gọi sai tên lệnh

Một ứng dụng Python có đoạn sau:

```python
import subprocess

subprocess.run(["cd", ".."], check=True)
```

Vì sao có thể báo không tìm thấy executable? `cd` là builtin của những shell phổ biến. Nếu mục tiêu là chạy một chương trình ở thư mục cha, hãy truyền `cwd=".."` cho `subprocess.run` hoặc chuyển `cwd` thành đường dẫn xác định trước, thay vì gọi `cd` như một executable.

## 16. Những hiểu lầm thường gặp

**“shell=False nghĩa là chắc chắn không có shell nào.”** Chưa chính xác. Ứng dụng có thể trực tiếp chạy executable `bash`, `sh`, `pwsh` hoặc `cmd.exe`; khi đó chính chương trình ấy là shell. Ngoài ra, các file batch Windows cần được xem xét đặc biệt.

**“Truyền danh sách đối số sẽ tự mở rộng `*.txt`.”** Thông thường không. Việc mở rộng wildcard là trách nhiệm của shell hoặc ứng dụng; có thể dùng thư viện glob để lấy danh sách file trước khi truyền.

**“shell=True luôn chạy bằng Bash.”** Không đúng. Với Python trên POSIX, thông thường shell mặc định là `/bin/sh`; trên Windows, `shell=True` thường dựa vào `cmd.exe`. Cách chọn shell cụ thể do thư viện và nền tảng quyết định.

**“Lệnh chạy được trong terminal thì chuỗi y hệt sẽ chạy được từ mọi API.”** Không chắc: khác shell, khác `PATH`, thư mục hiện tại, alias/hàm, profile, quyền và nhiều tầng quoting.

**“Nếu dùng shell=False thì không cần kiểm tra đầu vào.”** Vẫn cần: chương trình đích có thể đọc đối số như tùy chọn, file path hoặc truy vấn. Chỉ có nguy cơ **shell diễn giải dữ liệu thành cú pháp shell** được loại bỏ khi không có shell parser ở tầng đó.

**“Mã thoát khác 0 luôn có một ý nghĩa chung.”** Không. Từng chương trình và từng shell có quy ước riêng; hãy kiểm tra tài liệu và tách lỗi tạo tiến trình khỏi lỗi của chương trình.

## 17. Câu hỏi tự kiểm tra

1. Khi gõ `git status` tại dấu nhắc Bash, shell có tham gia không? Điều đó khác gì với gọi `subprocess.run(["git", "status"], shell=False)`?
2. Vì sao `["tool", "a b"]` khác với một chuỗi lệnh shell viết `tool a b`?
3. Trong lời gọi trực tiếp, `|` và `>` có tự tạo pipeline hoặc chuyển hướng đầu ra không?
4. Một ứng dụng dùng `shell=False` nhưng gọi `["bash", "-c", "echo hello"]`. Đã có shell tham gia ở đâu?
5. Vì sao chạy `cd` trực tiếp bằng API tạo tiến trình có thể thất bại?
6. Trên Windows, tại sao không nên suy rằng Python `shell=True` sẽ chạy cú pháp PowerShell?
7. Shell injection xảy ra khi ranh giới nào bị phá vỡ? Cách truyền đối số nào nên ưu tiên?
8. Khi chương trình được gọi qua shell trả mã 0 dù một bước trong pipeline thất bại, bạn cần kiểm tra quy tắc nào?
9. Vì sao một lời gọi thành công khi chạy tương tác lại có thể không tìm thấy chương trình trong một dịch vụ nền?

**Gợi ý trả lời:** (1) Có, Bash phân tích dòng gõ; API trực tiếp không yêu cầu shell phân tích chuỗi; (2) danh sách giữ một đối số có dấu cách, chuỗi shell có thể bị tách thành hai; (3) không; (4) executable `bash` được chạy trực tiếp rồi tự phân tích chuỗi sau `-c`; (5) `cd` là builtin của shell; (6) cơ chế shell trên Windows thường liên quan `cmd.exe`; (7) dữ liệu bị ghép thành cú pháp lệnh, nên ưu tiên danh sách đối số và truyền stdin; (8) quy tắc mã thoát của pipeline, ví dụ `pipefail` nếu đang dùng Bash; (9) môi trường, `PATH`, working directory, quyền và profile/alias có thể khác nhau.

Một quyết định tốt về cách chạy lệnh bắt đầu từ câu hỏi: **“Tôi cần thực thi một chương trình với các đối số cụ thể, hay cần một ngôn ngữ shell diễn giải nhiều thao tác?”** Khi câu trả lời rõ, bạn sẽ dễ lựa chọn API, kiểm soát dữ liệu và dự đoán kết quả giữa Bash, PowerShell và các môi trường tự động hóa.
