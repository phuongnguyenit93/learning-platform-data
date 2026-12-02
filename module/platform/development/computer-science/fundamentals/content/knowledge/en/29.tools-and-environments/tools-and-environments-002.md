# Terminal, shell, đối số, mã thoát và biến môi trường

Khi lập trình, chúng ta thường mở một cửa sổ dòng lệnh để chạy chương trình, cài thư viện, kiểm thử, quản lý tệp hoặc triển khai ứng dụng. Phía sau thao tác tưởng như đơn giản đó có nhiều khái niệm: **terminal** hiển thị tương tác, **shell** phân tích lệnh, hệ điều hành tạo **tiến trình**, chương trình nhận **đối số** và **biến môi trường**, rồi thông báo kết quả qua **mã thoát** cùng các luồng dữ liệu. Hiểu rõ những ranh giới này giúp chạy đúng lệnh, chẩn đoán lỗi và thiết kế chương trình dễ tự động hóa.

Bài học thuộc chương **Công cụ và môi trường** trong **COMPUTER_SCIENCE_FUNDAMENTALS**. Kiến thức này kết nối tư duy tính toán, biểu diễn chuỗi và số, logic điều kiện, thuật toán với cách chương trình thực sự vận hành trên hệ điều hành, mạng và cơ sở dữ liệu.

Sau bài học, người học có thể:

- Phân biệt terminal, shell, chương trình và tiến trình.
- Giải thích vì sao một dòng lệnh biến thành danh sách đối số và shell có thể làm thay đổi ý nghĩa các ký tự đặc biệt.
- Sử dụng thư mục hiện tại, đường dẫn tuyệt đối/tương đối, tìm lệnh qua `PATH`.
- Phân biệt đầu vào chuẩn, đầu ra chuẩn và đầu ra lỗi chuẩn; sử dụng pipe và chuyển hướng phù hợp.
- Đọc và kiểm tra mã thoát của lệnh, dùng nó để điều khiển các bước tiếp theo.
- Hiểu biến môi trường được cấp cho tiến trình con và cách cấu hình chúng mà không làm lộ bí mật.
- Nhận diện khác biệt cơ bản giữa shell kiểu POSIX/Bash và PowerShell.
- Viết script nhỏ có kiểm tra đầu vào, kết quả và thông báo lỗi rõ ràng.

## 1. Terminal, shell và chương trình khác nhau thế nào?

Ba thành phần thường xuất hiện cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Terminal / terminal emulator** | Cung cấp giao diện nhập lệnh, hiển thị ký tự, hỗ trợ cuộn, chọn văn bản, tương tác bàn phím | Windows Terminal, terminal trong VS Code, GNOME Terminal |
| **Shell** | Đọc dòng lệnh, phân tích cú pháp, thực hiện mở rộng ký tự, quản lý chuyển hướng và gọi chương trình | `sh`, Bash, Zsh, PowerShell |
| **Chương trình** | Thực thi công việc cụ thể từ đối số và dữ liệu nhận được | `git`, `python`, `node`, `curl`, ứng dụng tự viết |

Trong một phiên tương tác thông thường:

~~~mermaid
flowchart LR
    U["Người dùng"] --> T["Terminal"]
    T --> S["Shell"]
    S --> P["Chương trình / tiến trình"]
    P --> O["stdout / stderr / mã thoát"]
    O --> S
    S --> T
    T --> U
~~~

Đây là sơ đồ khái niệm. Trên hệ điều hành Unix, terminal emulator và shell dùng những cơ chế như pseudo-terminal; việc nhập/xuất thực tế còn phụ thuộc foreground process group và cách hệ điều hành điều khiển terminal. Khi kết nối SSH, terminal hiển thị trên máy bạn nhưng shell có thể đang chạy **trên máy chủ từ xa**.

**Terminal không phải là shell.** Đổi từ Bash sang PowerShell trong cùng một cửa sổ terminal sẽ làm thay đổi ngữ pháp lệnh, cách đọc biến và cách xử lý một số ký tự, dù cửa sổ trông gần như không đổi.

**Shell cũng là chương trình.** Shell nhận đầu vào, có thể gọi các chương trình khác, tạo tiến trình con, chờ chúng kết thúc và kiểm tra kết quả.

### 1.1. Lệnh nội bộ và chương trình bên ngoài

Một số lệnh là **builtin** của shell, chẳng hạn `cd` trong Bash hoặc PowerShell. Một số là chương trình độc lập trên đĩa, chẳng hạn `git`.

Ví dụ trong Bash:

~~~bash
type cd
type git
~~~

Trong PowerShell:

~~~powershell
Get-Command Set-Location
Get-Command git
~~~

Tại sao `cd` thường do shell thực hiện? Vì **thư mục hiện tại là trạng thái của chính tiến trình shell**. Một chương trình con không thể tự đổi thư mục hiện tại của shell cha bằng cách gọi thao tác đổi thư mục trong tiến trình của nó.

## 2. Một lệnh được xử lý như thế nào?

Xét dòng lệnh trên shell kiểu POSIX:

~~~bash
python3 report.py --format csv --output "ket qua.csv"
~~~

Hình thức tổng quát:

~~~text
tên_lệnh  đối_số_1  đối_số_2  đối_số_3 ...
~~~

Shell đọc dòng ký tự rồi áp dụng quy tắc ngôn ngữ shell, bao gồm xác định vị trí ngắt từ, nhận biết ký tự đặc biệt, thực hiện mở rộng, chuyển hướng và tìm chương trình cần chạy. Sau đó chương trình được gọi với **một dãy đối số**. Nó không nhất thiết nhìn thấy nguyên văn dòng lệnh người dùng đã gõ.

Với ví dụ trên, chương trình Python thường nhận những chuỗi tương ứng:

~~~text
argv[0] = "report.py"
argv[1] = "--format"
argv[2] = "csv"
argv[3] = "--output"
argv[4] = "ket qua.csv"
~~~

Trong Python, `sys.argv` bắt đầu bằng đường dẫn/tên script (cách hệ thống ghi tên có thể khác). Ở giao diện hệ điều hành, `argv[0]` của **tiến trình** thường là tên/đường dẫn chương trình được gọi. Do đó phải phân biệt `sys.argv` của script Python và dãy đối số cấp cho trình thông dịch Python.

Dấu ngoặc kép quanh `"ket qua.csv"` **không trở thành một phần của tên file**; chúng báo cho shell rằng khoảng trắng nằm bên trong một đối số.

### 2.1. Dấu cách và cú pháp shell

Ví dụ trong Bash:

~~~bash
mytool --file "ho so.txt"
~~~

Hai thành phần `--file` và `ho so.txt` là hai đối số riêng. Nếu bỏ dấu nháy:

~~~bash
mytool --file ho so.txt
~~~

thì shell có thể truyền ba đối số sau tên chương trình: `--file`, `ho`, `so.txt`.

Tên tham số không nhất thiết được hiểu giống nhau ở mọi chương trình. Việc chấp nhận `--file=abc`, `--file abc`, `-f abc` hay các dạng khác là do **giao diện dòng lệnh (CLI)** của chương trình quyết định. Shell chỉ giúp chuyển chúng thành đối số.

## 3. Đối số dòng lệnh: vị trí, tùy chọn và dữ liệu

Có hai kiểu thường gặp:

- **Đối số vị trí:** vị trí mang ý nghĩa, ví dụ `git log` hoặc một tên file cuối lệnh.
- **Tùy chọn (option/flag):** thường bắt đầu bằng `-` hoặc `--`, ví dụ `--verbose`, `--output result.txt`.

Ví dụ:

~~~bash
python3 convert.py input.json --output result.csv --verbose
~~~

Ứng dụng có thể quy định:

| Thành phần | Ý nghĩa theo hợp đồng CLI |
| --- | --- |
| `input.json` | File đầu vào, bắt buộc |
| `--output result.csv` | Đường dẫn đầu ra |
| `--verbose` | Bật log chi tiết |
| `--help` | In hướng dẫn |
| `--` | Thường dùng để kết thúc phần tùy chọn nếu chương trình hỗ trợ |

**Quy tắc `--` là quy ước của nhiều chương trình và thư viện phân tích đối số**, không phải lời bảo đảm rằng mọi lệnh đều hỗ trợ.

Nếu muốn truyền tên file bắt đầu bằng dấu trừ, `--` có thể phân biệt dữ liệu với cờ:

~~~bash
# Với chương trình hỗ trợ dấu --.
mytool -- --strange-filename
~~~

Nếu không hỗ trợ, có thể dùng đường dẫn tường minh như `./-data.txt` trong môi trường Unix và xem tài liệu chương trình. Tránh để dữ liệu không tin cậy bị hiểu thành tùy chọn điều khiển.

### 3.1. Minh họa nhận đối số trong Python

~~~python
# args_demo.py
import sys

print("Số phần tử sys.argv:", len(sys.argv))
for index, value in enumerate(sys.argv):
    print(index, repr(value))
~~~

Khi dùng Bash chạy:

~~~bash
python3 args_demo.py --name "Nguyen Van A"
~~~

thường in:

~~~text
Số phần tử sys.argv: 3
0 'args_demo.py'
1 '--name'
2 'Nguyen Van A'
~~~

Đây là ví dụ đơn giản nhằm thấy ranh giới đối số. Với CLI có nhiều tham số, nên dùng bộ phân tích đối số như `argparse` (Python), đồng thời quy định lỗi khi thiếu, sai kiểu hoặc sử dụng cờ không hỗ trợ.

### 3.2. Đối số khác đầu vào chuẩn

Một chương trình có thể nhận:

1. Đối số để xác định **phải làm gì**.
2. Dữ liệu từ **stdin** để xử lý, đặc biệt khi đọc dữ liệu dài hoặc truyền qua pipeline.
3. **Biến môi trường** để nhận cấu hình tiến trình.

Ví dụ `mytool --mode strict` dùng đối số để chọn cách hoạt động; dữ liệu JSON có thể đến từ stdin, còn endpoint của dịch vụ có thể đến từ biến môi trường. Mỗi kênh có mục đích và giới hạn bảo mật khác nhau.

## 4. Shell mở rộng ký tự trước khi chạy chương trình

Một số ký tự không được gửi nguyên vẹn đến chương trình vì shell dùng chúng làm cú pháp.

Trong Bash hoặc shell POSIX, ví dụ:

~~~bash
echo "$HOME"
echo '*.txt'
echo *.txt
~~~

Ý nghĩa:

- `"$HOME"`: shell thay `$HOME` bằng giá trị biến, nhưng dấu nháy kép bảo toàn giá trị thành **một đối số**.
- `'*.txt'`: dấu nháy đơn giữ nguyên dấu sao, nên chương trình thường nhận chuỗi `*.txt`.
- `*.txt`: shell có thể mở rộng thành tên các tệp khớp mẫu trong thư mục hiện tại.

Kết quả của mẫu glob khi không có tệp khớp **khác nhau giữa các shell/cấu hình**; ví dụ Bash mặc định có thể giữ nguyên mẫu. Không viết script quan trọng dựa trên hành vi không được xác định.

### 4.1. Dấu nháy đơn và nháy kép

Trong Bash:

| Biểu thức | Vai trò |
| --- | --- |
| `'text $HOME'` | Giữ nguyên các ký tự bên trong, không mở rộng biến |
| `"text $HOME"` | Mở rộng biến nhưng bảo toàn khoảng trắng trong một từ |
| `"$filename"` | Dùng giá trị tên tệp làm một đối số |
| `$(command)` | Chạy lệnh thay thế và dùng đầu ra làm một phần của lệnh |
| `\` trước ký tự đặc biệt | Thường dùng để escape một ký tự tùy ngữ cảnh |

Ví dụ:

~~~bash
name="An Binh"

printf '%s\n' '$name'
# In nguyên văn: $name

printf '%s\n' "$name"
# In: An Binh
~~~

**Nguyên tắc quan trọng:** trong script Bash/POSIX, thường nên viết `"$variable"` khi cần chuyển **một chuỗi** thành **một đối số**.

Ví dụ:

~~~bash
file="bao cao 2026.csv"

cat "$file"   # Một đường dẫn có dấu cách.
cat $file     # Có thể bị chia thành nhiều đối số.
~~~

Lời khuyên này không có nghĩa mọi biến đều phải nháy trong mọi cú pháp. Bối cảnh của toán tử, mảng, biểu thức số học và các cấu trúc đặc biệt có quy tắc riêng; quan trọng là hiểu shell đang **mở rộng thành bao nhiêu từ**.

### 4.2. Command substitution và nguy cơ vô tình thực thi

Trong Bash:

~~~bash
today=$(date +%Y-%m-%d)
printf 'Ngay: %s\n' "$today"
~~~

Shell **thực sự chạy** `date` rồi lấy stdout để thay vào biểu thức. Dấu nháy kép không khiến biểu thức `$(...)` trở thành văn bản nguyên gốc; nó vẫn được thực thi.

Khi nhập lệnh lấy từ tài liệu hoặc nội dung không rõ nguồn, phải đọc cả các ký tự đặc biệt như `$(...)`, dấu backtick, `;`, `|`, `&&`, `>` vì chúng có thể thực thi thêm chương trình hoặc thay đổi tệp ngoài dự kiến.

## 5. Thư mục hiện tại và đường dẫn

**Current working directory (CWD)** là thư mục hiện tại của tiến trình. CWD quyết định cách giải quyết nhiều đường dẫn tương đối.

Ví dụ POSIX:

~~~bash
pwd
cd project
ls
~~~

Ví dụ PowerShell:

~~~powershell
Get-Location
Set-Location .\project
Get-ChildItem
~~~

Giả sử CWD là `/home/student/project`:

| Đường dẫn | Cách hiểu |
| --- | --- |
| `src/main.py` | `/home/student/project/src/main.py` |
| `./src/main.py` | Cũng trong thư mục hiện tại, có tiền tố `./` |
| `../notes.txt` | Tệp trong thư mục cha `/home/student/notes.txt` |
| `/etc/hosts` | Đường dẫn tuyệt đối trên hệ thống Unix |
| `~` (ở ngữ cảnh shell phù hợp) | Thư mục home của người dùng |

Trên Windows, đường dẫn có thể có ổ đĩa như `C:\Projects\demo`; PowerShell dùng các lệnh như `Get-Location` và có thể làm việc với đường dẫn Windows. Không nên tự ghép `/` và `\` trong mã đa nền tảng nếu thư viện đường dẫn của ngôn ngữ có thể xử lý chính xác hơn.

### 5.1. Vì sao chạy file bằng tên lại thất bại?

Trong Bash hoặc PowerShell, tên lệnh được tìm trong các vị trí theo quy tắc phân giải lệnh. Thư mục hiện tại **không nhất thiết nằm trong đường tìm kiếm**. Trên các môi trường thông thường, muốn gọi script local có thể cần:

~~~bash
./my-script.sh
~~~

hoặc:

~~~powershell
.\my-script.ps1
~~~

Cách gọi không chỉ phụ thuộc đường dẫn: file có quyền thực thi hay không, interpreter có tồn tại hay không, và chính sách thực thi của môi trường cũng ảnh hưởng.

## 6. Ba luồng chuẩn: stdin, stdout và stderr

Chương trình dòng lệnh thường làm việc với ba kênh logic:

| Kênh | Số descriptor thường dùng trên Unix | Vai trò |
| --- | ---: | --- |
| **stdin** | 0 | Dữ liệu đầu vào |
| **stdout** | 1 | Kết quả thông thường |
| **stderr** | 2 | Thông báo lỗi hoặc chẩn đoán |

Ví dụ trong Python:

~~~python
import sys

text = sys.stdin.readline().rstrip("\n")
print("Nhan duoc:", text)
print("Thong bao chan doan", file=sys.stderr)
~~~

Chương trình có thể đọc từ bàn phím khi stdin nối với terminal, hoặc đọc dữ liệu từ một file/pipeline khi stdin được chuyển hướng. Tương tự, stdout có thể hiển thị trên màn hình hoặc được chuyển vào tệp.

**Mã thoát không nằm trong stdout/stderr.** Chương trình có thể in “thành công” nhưng vẫn thoát với mã khác 0; hoặc không in gì nhưng kết thúc thành công. Shell và chương trình tự động hóa cần kiểm tra cả dữ liệu và trạng thái.

### 6.1. Chuyển hướng trên Bash/POSIX

~~~bash
# Đọc dữ liệu từ file vào stdin:
mytool < input.txt

# Ghi stdout vào file, ghi đè nội dung cũ:
mytool > output.txt

# Ghi nối stdout:
mytool >> output.txt

# Ghi stderr vào file:
mytool 2> error.log

# Ghi cả stdout và stderr vào cùng file:
mytool > combined.log 2>&1
~~~

Ở lệnh cuối, thứ tự chuyển hướng **có ý nghĩa**: chuyển stdout vào file trước, rồi cho stderr dùng cùng đích. Dạng `mytool 2>&1 > combined.log` có thể để stderr tiếp tục hướng về đích stdout trước khi stdout được chuyển sang file; hai lệnh không tương đương.

Không nên chuyển hướng file quan trọng bằng `>` khi chưa xác định nội dung cũ có thể bị ghi đè. Nếu đầu ra cần được lưu an toàn, hãy thiết kế bước tạo tệp tạm và thay thế theo quy trình phù hợp.

### 6.2. Pipe: chuyển đầu ra làm đầu vào

Trong Bash:

~~~bash
printf 'apple\nbanana\napricot\n' | grep '^a'
~~~

Lệnh `printf` sinh ba dòng; `grep` chỉ chọn dòng bắt đầu bằng chữ a, nên kết quả là:

~~~text
apple
apricot
~~~

Ký tự `|` tạo **pipeline**: stdout của lệnh trước trở thành stdin của lệnh sau. Theo mặc định, stderr không tự đi vào pipe như stdout, trừ khi được chuyển hướng phù hợp.

Điều này minh họa nguyên lý **composability**: nhiều chương trình nhỏ, mỗi chương trình làm rõ một việc, có thể kết hợp thành quy trình lớn hơn mà không cần tích hợp trực tiếp vào mã nguồn.

### 6.3. PowerShell có pipeline đối tượng

PowerShell có cú pháp pipe tương tự nhưng trong nhiều tình huống truyền **đối tượng .NET** giữa các cmdlet:

~~~powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, CPU
~~~

Không nên suy luận rằng PowerShell pipeline luôn là các dòng byte như pipeline giữa chương trình native trong Unix. Khi giao tiếp giữa cmdlet và chương trình native, PowerShell có quy tắc chuyển đổi qua văn bản; kết quả cụ thể còn phụ thuộc phiên bản PowerShell và cách gọi.

## 7. Quá trình chạy và chờ lệnh

Khi shell khởi chạy một chương trình ngoài, hệ điều hành cung cấp cho tiến trình đó:

- Chương trình cần thực thi.
- Danh sách đối số.
- Môi trường (những biến môi trường liên quan).
- Thư mục hiện tại, các luồng vào/ra và tài nguyên được cấp.
- Danh tính và quyền của tiến trình theo nền tảng.

Shell thông thường chờ chương trình foreground kết thúc rồi nhận lại trạng thái. Có thể chạy một công việc ở background nếu shell hỗ trợ; ví dụ trong Bash:

~~~bash
long_task &
pid=$!
wait "$pid"
printf 'Trang thai: %s\n' "$?"
~~~

`$!` trong Bash lưu PID công việc nền vừa tạo; `wait` chờ và trả trạng thái hoàn thành của công việc được chờ. Một tiến trình chạy nền vẫn có thể chia sẻ stdout/stderr và in ra terminal; chạy ở background **không đồng nghĩa** tự cô lập hoàn toàn.

Trong ứng dụng máy chủ, việc quản lý vòng đời tiến trình thường do service manager, container orchestrator hoặc quy trình triển khai đảm nhận. Không nên dựa vào một cửa sổ terminal mở mãi để chạy dịch vụ production.

## 8. Mã thoát (exit code/status) là gì?

Khi một chương trình kết thúc, nó thường trả một **mã trạng thái kết thúc** cho tiến trình cha. Đây là một kênh quan trọng để công cụ tự động hóa biết bước vừa chạy có thành công hay không.

Theo quy ước phổ biến trên Unix và nhiều công cụ CLI:

- **0:** thành công theo hợp đồng của chương trình.
- **Khác 0:** một kết quả không được coi là thành công thông thường; mã cụ thể cần đọc theo tài liệu.

Ví dụ:

~~~bash
python3 build.py
printf 'Ma thoat: %s\n' "$?"
~~~

Trong Bash/POSIX, biến đặc biệt **`$?`** chứa trạng thái của pipeline/lệnh vừa hoàn thành gần nhất. Vì một lệnh mới sẽ cập nhật trạng thái, cần đọc hoặc lưu nó **ngay sau lệnh cần theo dõi**:

~~~bash
python3 build.py
status=$?
printf 'Build exit code: %s\n' "$status"
~~~

Nếu chèn một lệnh khác trước khi lấy `$?`, kết quả có thể là trạng thái của lệnh mới chứ không phải build.

### 8.1. Mã thoát không phải thông báo lỗi

Chương trình có thể in lỗi trên stderr nhưng trả mã 0 do lỗi triển khai; hoặc in thông tin lên stdout và trả mã 1 vì yêu cầu nghiệp vụ không thỏa. **Đừng dựa vào câu chữ log để xác định thành công** nếu CLI có hợp đồng mã thoát.

Một số ví dụ quen thuộc:

| Tình huống | Trạng thái thường gặp | Cách hiểu |
| --- | --- | --- |
| `true` trong POSIX shell | 0 | Lệnh cố ý thành công |
| `false` trong POSIX shell | 1 | Lệnh cố ý không thành công |
| `grep` tìm thấy dòng khớp | 0 | Có kết quả phù hợp |
| `grep` không có dòng khớp | 1 | Không tìm thấy, không nhất thiết là lỗi hệ thống |
| `grep` gặp lỗi đọc/tùy chọn | Thường 2 | Lỗi khi thực hiện thao tác |
| Trình biên dịch gặp lỗi cú pháp | Khác 0 | Build thất bại |
| Chương trình bị ngắt bằng Ctrl+C | Thường 130 với Bash | Mã theo quy ước shell, tùy môi trường |

Các mã **126** (không thực thi được) và **127** (không tìm thấy lệnh) thường có ý nghĩa đặc biệt trong shell kiểu POSIX. Mã **128 + số hiệu signal** là cách biểu diễn phổ biến khi chương trình bị kết thúc do tín hiệu trên Unix, nhưng chi tiết phụ thuộc shell/hệ điều hành. Trên Windows, mã kết thúc tiến trình có quy ước khác; không nên áp đặt bảng Unix cho mọi công cụ.

**Mã khác 0 không có nghĩa luôn có lỗi phần mềm.** Với `grep`, mã 1 có thể là câu trả lời hợp lệ cho câu hỏi “có dòng khớp hay không?”. Quy trình kiểm thử cần hiểu mã thoát theo **ngữ nghĩa của từng lệnh**.

### 8.2. Tự đặt mã thoát trong script

Ví dụ script Python:

~~~python
# check_file.py
import argparse
import pathlib
import sys

parser = argparse.ArgumentParser()
parser.add_argument("path")
args = parser.parse_args()

path = pathlib.Path(args.path)
if not path.is_file():
    print(f"ERROR: file does not exist: {path}", file=sys.stderr)
    sys.exit(2)

print(f"OK: {path}")
sys.exit(0)
~~~

Nếu file không tồn tại, script xuất thông báo chẩn đoán trên **stderr** và trả mã 2. Trường hợp thành công ghi thông báo trên **stdout** và trả mã 0. Đây là **quy ước minh họa do script định nghĩa**; không bắt buộc mọi ứng dụng phải dùng mã 2 cho file thiếu.

Một hợp đồng CLI tốt nên tài liệu hóa mã thoát ổn định. Không cần tạo hàng trăm mã khó nhớ; có thể dùng một số mã phân loại rõ và cung cấp thông báo chi tiết có cấu trúc khi cần.

## 9. Điều khiển luồng theo mã thoát

Trong shell POSIX/Bash, mã trạng thái có thể quyết định các bước tiếp theo.

### 9.1. `if`, `&&`, `||`

~~~bash
if python3 check_file.py report.csv; then
    printf 'Dau vao hop le\n'
else
    printf 'Can kiem tra lai duong dan\n' >&2
fi
~~~

Trong `if`, shell đánh giá **trạng thái lệnh**: mã 0 là điều kiện đúng, mã khác 0 là điều kiện sai theo quy ước shell. Không cần so sánh chuỗi kết quả in ra.

~~~bash
npm test && npm run build
~~~

Lệnh build chạy **chỉ khi** `npm test` trả thành công.

~~~bash
mkdir -p reports || exit 1
~~~

Với cú pháp POSIX, phần sau `||` chạy khi lệnh trước không thành công. Ví dụ này giả định `mkdir` và `exit` có thể dùng tại ngữ cảnh tương ứng.

### 9.2. Khác biệt giữa `;`, `&&` và `||`

| Cú pháp Bash/POSIX | Ý nghĩa |
| --- | --- |
| `A; B` | Chạy A, rồi chạy B dù A trả mã gì |
| `A && B` | Chỉ chạy B nếu A thành công |
| `A || B` | Chỉ chạy B nếu A không thành công |
| `if A; then B; else C; fi` | Rẽ nhánh theo mã trạng thái của A |

Một pipeline triển khai nguy hiểm có thể là:

~~~bash
run_tests
deploy
~~~

Nếu không kiểm tra trạng thái, lệnh `deploy` vẫn chạy khi test thất bại. Có thể viết rõ hơn:

~~~bash
if run_tests; then
    deploy
else
    printf 'Test that bai; dung trien khai\n' >&2
    exit 1
fi
~~~

Tùy framework CI/CD, một bước có thể dừng job theo mã thoát riêng; không nên suy đoán mọi hệ thống sẽ tự dừng đúng cách nếu script cố tình che trạng thái.

### 9.3. Cẩn thận với `set -e`

Trong nhiều script Bash, người ta dùng:

~~~bash
set -e
~~~

để yêu cầu shell thoát trong một số trường hợp lệnh thất bại. Tuy nhiên **`set -e` có những ngoại lệ và ngữ nghĩa phức tạp** trong `if`, `while`, pipeline, tổ hợp `&&`/`||`, command substitution và khác biệt giữa shell. Không nên coi nó là cơ chế xử lý lỗi đầy đủ.

Đối với thao tác quan trọng, viết **điều kiện thất bại rõ ràng** sẽ dễ kiểm tra:

~~~bash
if ! python3 verify.py; then
    printf 'Verification failed\n' >&2
    exit 1
fi
~~~

Lưu ý `!` đảo trạng thái được đánh giá, nên khi cần giữ **mã lỗi gốc**, hãy viết nhánh `if ... else` và lấy `$?` bên trong phần `else` phù hợp, hoặc ghi trạng thái trước khi sử dụng toán tử đảo.

## 10. Mã thoát của pipeline và `pipefail`

Trong Bash/POSIX, trạng thái của một **pipeline** theo mặc định thường lấy từ **lệnh cuối cùng**, trừ khi shell có tùy chọn thay đổi cách tính. Vì vậy:

~~~bash
false | cat
printf 'Pipeline status: %s\n' "$?"
~~~

Ở chế độ mặc định, `cat` có thể thành công và pipeline trả **0**, dù lệnh đầu `false` trả **1**. Điều đó nguy hiểm khi một bước quan trọng trong pipeline thất bại nhưng lệnh cuối vẫn có đầu ra thành công.

Bash hỗ trợ:

~~~bash
set -o pipefail
~~~

Khi bật, trạng thái pipeline là mã khác 0 từ **lệnh thất bại ở bên phải nhất**, hoặc 0 nếu tất cả thành công. Ví dụ:

~~~bash
set -o pipefail
false | cat
status=$?
printf 'Pipeline status: %s\n' "$status"
~~~

Trong ví dụ này, trạng thái pipeline là 1.

**`pipefail` không thuộc POSIX `sh`**, nên đừng giả định nó chạy được với mọi shell. Nếu bắt buộc dùng Bash, hãy khai báo Bash là shell thực thi script; nếu cần tương thích POSIX `sh`, hãy thiết kế luồng kiểm tra lỗi phù hợp với POSIX thay vì copy trực tiếp cú pháp Bash.

### 10.1. Trạng thái của từng phần tử pipeline

Bash có mảng đặc biệt `PIPESTATUS` chứa trạng thái từng lệnh trong pipeline **gần nhất**:

~~~bash
false | true | false
statuses=("${PIPESTATUS[@]}")
printf 'First=%s Second=%s Third=%s\n' \
    "${statuses[0]}" "${statuses[1]}" "${statuses[2]}"
~~~

Cần **sao chép mảng ngay**: thực hiện một lệnh mới có thể thay thế thông tin trạng thái trước đó. Đây là cú pháp **Bash**, không phải mảng của POSIX `sh`.

## 11. Biến môi trường (environment variable) là gì?

**Biến môi trường** là những cặp tên–giá trị được cấp cho môi trường thực thi của tiến trình, phổ biến dưới dạng chuỗi. Chúng thường mang cấu hình vận hành, đường dẫn công cụ, lựa chọn ngôn ngữ, endpoint dịch vụ hoặc tham chiếu tới bí mật.

Ví dụ:

| Tên | Vai trò thường gặp |
| --- | --- |
| `PATH` | Danh sách thư mục tìm chương trình |
| `HOME` | Thư mục home trên nhiều hệ Unix |
| `USER` / `USERNAME` | Thông tin tên người dùng tùy nền tảng |
| `LANG`, `LC_ALL` | Cấu hình locale ảnh hưởng đến xử lý/hiển thị |
| `TZ` | Quy ước múi giờ khi ứng dụng hỗ trợ |
| `APP_ENV` | Môi trường ứng dụng: development, test, production |
| `DATABASE_URL` | Địa chỉ kết nối database (có thể chứa thông tin nhạy cảm) |
| `LOG_LEVEL` | Mức chi tiết ghi log |

Không phải mọi biến trong bảng đều tồn tại trên mọi nền tảng. Tên và định dạng phụ thuộc hệ điều hành, shell và ứng dụng. **Biến môi trường không được tự động kiểm tra hợp lệ**; chương trình phải định nghĩa cách đọc, kiểu, giá trị mặc định và tình huống thiếu.

### 11.1. Biến shell và biến đã export khác nhau

Trong Bash/POSIX:

~~~bash
message="hello"
printf '%s\n' "$message"
~~~

Ở đây `message` tồn tại trong shell, nhưng một chương trình con thường **chưa được nhận** nó qua environment nếu chưa export.

~~~bash
export message
python3 -c 'import os; print(os.environ.get("message"))'
~~~

Khi đã export, các chương trình con được khởi chạy sau đó có thể nhận giá trị `message`.

Có thể tạo và export trong một thao tác:

~~~bash
export APP_ENV=development
~~~

Hoặc chỉ cấp biến cho **một lệnh** theo cú pháp shell POSIX:

~~~bash
APP_ENV=test python3 app.py
~~~

Cách gán trước tên lệnh này không có cú pháp tương đương trực tiếp ở PowerShell 5.1; cách viết cho PowerShell được trình bày ở phần sau.

### 11.2. Môi trường truyền từ cha sang con

~~~mermaid
flowchart TD
    P["Shell cha: APP_ENV=test"] --> C["Chạy chương trình con"]
    C --> E["Tiến trình con nhận bản môi trường"]
    E --> M["Con có thể thay đổi môi trường của chính nó"]
    M -. "Không tự sửa môi trường của cha" .-> P
~~~

Trên các hệ thống thông thường, khi một tiến trình tạo tiến trình con, nó cấp một tập biến môi trường ban đầu dựa trên môi trường của cha, có thể có điều chỉnh. Sau đó mỗi tiến trình quản lý môi trường của mình. **Con không thể tự thay đổi biến môi trường của tiến trình cha bằng cách gán biến trong con.**

Vì vậy, lệnh chạy một script như chương trình con không khiến mọi biến mà script tự export trở thành biến của shell đang mở. Nếu muốn script thay đổi trạng thái shell hiện tại, cú pháp như `source` (Bash) hoặc `.` trong shell POSIX có mục đích riêng, nhưng **chỉ nên source nội dung tin cậy** vì code được chạy trong bối cảnh shell hiện tại.

### 11.3. Đọc biến bằng Python

~~~python
import os

app_env = os.environ.get("APP_ENV", "development")
print("Environment:", app_env)
~~~

`os.environ.get()` trả về giá trị chuỗi nếu tồn tại; dùng mặc định nếu không tồn tại. Giá trị `""` (chuỗi rỗng) khác với **không có biến**; cần kiểm tra riêng nếu yêu cầu phân biệt.

### 11.4. Biến môi trường có kiểu dữ liệu không?

Trên nhiều nền tảng, biến môi trường được biểu diễn dưới dạng **chuỗi**. Nếu `PORT=8080`, ứng dụng không tự nhận số nguyên 8080; nó nhận một chuỗi và phải parse.

Ví dụ Python:

~~~python
import os

raw = os.environ.get("PORT", "8080")
if not raw.isdecimal():
    raise ValueError("PORT must be an unsigned integer")

port = int(raw)
if not 1 <= port <= 65535:
    raise ValueError("PORT is outside 1..65535")
~~~

Ngay cả khi giá trị parse được thành số, vẫn phải kiểm tra **miền hợp lệ**, đơn vị và ý nghĩa. Không nên để lỗi cấu hình xuất hiện muộn dưới dạng “không thể mở cổng” khi có thể phát hiện ngay lúc khởi động.

## 12. Phạm vi, vòng đời và nơi lưu biến môi trường

Không phải mọi cách đặt biến đều có cùng phạm vi:

| Cách cấp | Phạm vi thường gặp | Khi nào mất hiệu lực |
| --- | --- | --- |
| Gán biến shell chưa export | Shell hiện tại | Khi shell kết thúc/biến bị bỏ |
| `export NAME=value` | Shell và các tiến trình con được khởi chạy sau đó | Khi shell kết thúc hoặc thay đổi |
| `NAME=value command` (POSIX) | Lệnh được gọi và môi trường con liên quan | Khi lệnh kết thúc |
| Thiết lập trong job CI | Job/bước theo cấu hình CI | Khi hết phạm vi được cấp |
| Thiết lập trong container | Tiến trình container theo cấu hình chạy | Khi container được thay thế/tạo lại |
| Kho secret của hệ triển khai | Các tiến trình được cấp quyền | Theo vòng đời cấp phát/luân chuyển |

Câu hỏi nên luôn là: **ai cấp biến, ai có thể đọc, biến được cấp lúc nào, có tồn tại ở tiến trình con không, có được ghi lại vào artifact/log không?**

### 12.1. Xóa biến và tránh giá trị cũ

Trong Bash/POSIX:

~~~bash
unset APP_ENV
~~~

Lệnh này xóa biến trong **shell hiện tại**. Nó không tự thu hồi giá trị đã được sao chép sang tiến trình con đang chạy. Đối với bí mật đã bị lộ, thao tác `unset` không thay thế quy trình **thu hồi và đổi bí mật**.

Trong PowerShell:

~~~powershell
Remove-Item Env:APP_ENV
~~~

Nếu muốn dùng cấu hình mặc định, chương trình phải quy định rõ: biến không tồn tại có được dùng mặc định hay phải báo lỗi? Không nên tự gán mật khẩu production mặc định.

## 13. `PATH`: cách shell tìm chương trình

Khi nhập lệnh như `python3`, shell cần xác định chương trình nào sẽ chạy. Một nguồn thường dùng là biến **`PATH`**, chứa các thư mục mà hệ thống tìm kiếm chương trình. Shell có thể ưu tiên builtin, alias, function hoặc lệnh đã được xác định sẵn trước khi tìm file thực thi; chi tiết tùy shell.

Trên nhiều hệ Unix, các đường dẫn trong `PATH` được ngăn bằng dấu **`:`**:

~~~bash
printf '%s\n' "$PATH"
command -v python3
type python3
~~~

Trên Windows, các thư mục `PATH` thường ngăn bằng dấu **`;`**. Trong PowerShell:

~~~powershell
$env:PATH
Get-Command python
~~~

Không thể lấy cú pháp `PATH` của Unix thay nguyên vẹn cho Windows.

### 13.1. Chỉnh `PATH` khi cần

Ví dụ Bash/POSIX:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
~~~

Cách này thêm một thư mục vào **đầu** danh sách. Thứ tự có ý nghĩa: nếu nhiều thư mục có lệnh cùng tên, lệnh nào được tìm trước có thể được chọn. Cần bảo đảm thư mục mới **đáng tin cậy** và không cho người không được phép ghi tệp vào đó.

Trong PowerShell, ví dụ thêm thư mục vào `PATH` của **tiến trình PowerShell hiện tại**:

~~~powershell
$env:PATH = "C:\Tools;" + $env:PATH
~~~

Cách viết này không tự thay đổi `PATH` vĩnh viễn của người dùng hoặc toàn hệ thống.

### 13.2. Không tin tên lệnh một cách mù quáng

Trên những máy có nhiều phiên bản Python/Node/Java, cùng tên `python` có thể trỏ tới chương trình khác nhau. Khi kết quả có vẻ lạ, hãy kiểm tra:

- Đang dùng shell nào?
- Shell sẽ chọn lệnh nào?
- Chương trình được chọn có phiên bản nào?
- `PATH` và các alias/function có bị thay đổi?
- Thư mục hiện tại có ảnh hưởng đến tệp cấu hình hoặc đầu vào không?

Đường dẫn tuyệt đối đến công cụ hoặc cơ chế quản lý phiên bản của dự án có thể giúp giảm sự mơ hồ trong môi trường build.

## 14. Cấu hình ứng dụng bằng biến môi trường

Biến môi trường thường phù hợp để cấp **cấu hình thay đổi theo nơi chạy**, trong khi mã nguồn giữ nguyên.

Ví dụ một dịch vụ web cần:

| Biến | Kiểu mong đợi | Quy tắc |
| --- | --- | --- |
| `APP_ENV` | Chuỗi thuộc enum | `development`, `test`, `production` |
| `PORT` | Số nguyên | 1–65535 |
| `DATABASE_URL` | URL | Bắt buộc, đúng loại database và chính sách bảo mật |
| `LOG_LEVEL` | Enum | `debug`, `info`, `warn`, `error` |
| `REQUEST_TIMEOUT_MS` | Số nguyên | 100–60000 mili giây |

Thiết kế một **hợp đồng cấu hình** rõ:

1. Tên biến và ý nghĩa.
2. Kiểu dữ liệu sau khi parse, đơn vị đo và miền giá trị.
3. Biến bắt buộc hay có mặc định.
4. Cách hệ thống phản ứng khi thiếu hoặc sai.
5. Biến nào nhạy cảm và nguồn cấp được cho phép.
6. Mức độ áp dụng: trước khởi động, khởi động lại mới nhận, hay tải lại được.

Chỉ định `PORT` là chuỗi chữ số chưa đủ: `99999` vẫn sai miền cổng TCP/UDP thông thường. Tương tự `REQUEST_TIMEOUT_MS=5` có thể bị hiểu nhầm thành 5 giây nếu người viết quên đơn vị mili giây.

### 14.1. `.env` không phải tính năng mặc định của mọi shell

Nhiều dự án có `.env` hoặc `.env.example` để liệt kê cấu hình. Tuy nhiên, **không phải shell hay runtime nào cũng tự đọc tệp `.env`**. Việc nạp nó phụ thuộc công cụ khởi chạy, thư viện hoặc phiên bản runtime đã được chọn.

Ví dụ file mẫu chỉ ghi giá trị phát triển không nhạy cảm:

~~~dotenv
APP_ENV=development
PORT=3000
LOG_LEVEL=debug
REQUEST_TIMEOUT_MS=5000
~~~

Có thể lưu `.env.example` trong Git để hướng dẫn, còn `.env` chứa bí mật thật phải được xử lý riêng theo quy trình bảo mật. **Đừng mặc định `source .env` sẽ đọc đúng mọi định dạng dotenv**: một file dotenv không nhất thiết tuân thủ cú pháp shell, và `source` còn thực thi nội dung như code trong shell hiện tại.

### 14.2. Bí mật không trở nên an toàn chỉ vì nằm trong biến môi trường

Biến môi trường có thể chứa token hoặc mật khẩu nhưng vẫn có các rủi ro:

- Bị in ra trong log/debug.
- Bị đưa vào báo cáo lỗi, crash dump, màn hình hoặc ảnh chụp.
- Được thừa kế bởi tiến trình con không cần quyền sử dụng.
- Bị ghi vào cấu hình CI, script hoặc lịch sử shell nếu gõ trực tiếp.
- Bị lộ cho các công cụ có quyền quan sát tiến trình trong một số môi trường.

Nên cấp bí mật qua secret manager hoặc cơ chế do nền tảng triển khai hỗ trợ, giới hạn quyền truy cập và che giá trị khi ghi log. Biến môi trường là **một kênh truyền cấu hình**, không phải hệ thống bảo mật bí mật toàn diện.

Cũng cần phân biệt: **tham số dòng lệnh** có thể xuất hiện trong danh sách tiến trình hoặc log, còn bí mật trong biến môi trường có thể bị đọc bằng cơ chế kiểm tra tiến trình theo quyền tương ứng. Không nên khẳng định một cách truyền luôn an toàn tuyệt đối.

## 15. Bash/POSIX và PowerShell: giống tên, khác ngữ pháp

Lệnh trông giống nhau trong nhiều terminal nhưng cách shell xử lý có thể khác. Ví dụ **Windows PowerShell 5.1** có ngôn ngữ và pipeline khác với Bash; PowerShell 7 cũng có những thay đổi so với PowerShell 5.1 khi gọi chương trình native.

| Nhu cầu | POSIX shell / Bash | PowerShell |
| --- | --- | --- |
| Xem thư mục hiện tại | `pwd` | `Get-Location` |
| Đổi thư mục | `cd project` | `Set-Location .\project` |
| Liệt kê | `ls` | `Get-ChildItem` |
| Đọc biến môi trường | `printf '%s\n' "$APP_ENV"` | `$env:APP_ENV` |
| Đặt biến cho shell | `APP_ENV=test` | `$env:APP_ENV = 'test'` |
| Cấp cho tiến trình con | `export APP_ENV=test` | `$env:APP_ENV = 'test'` rồi gọi chương trình |
| Xóa biến môi trường | `unset APP_ENV` | `Remove-Item Env:APP_ENV` |
| Kiểm tra lệnh có tồn tại | `command -v python3` | `Get-Command python` |
| Ký hiệu lệnh vừa thành công? | `$?` là mã trạng thái số | `$?` là giá trị Boolean của lệnh PowerShell gần nhất |
| Mã thoát chương trình native | `$?` ngay sau lệnh | `$LASTEXITCODE` |
| Chạy file local | `./script.sh` | `.\script.ps1` (theo chính sách thực thi) |

Bảng mô tả **hành vi thường gặp**, không phải danh sách thay thế cú pháp hoàn toàn: `ls` trong PowerShell 5.1 có thể là alias của `Get-ChildItem`, nhưng tham số, đối tượng đầu ra và cách lọc không giống Unix `ls`.

### 15.1. Đọc mã thoát trên PowerShell

Ví dụ:

~~~powershell
& python .\check_file.py .\report.csv

$code = $LASTEXITCODE
Write-Output "Exit code: $code"

if ($code -ne 0) {
    Write-Error "The check failed."
    exit $code
}
~~~

Trong PowerShell:

- `$LASTEXITCODE` thường chứa mã thoát của chương trình **native** được chạy gần nhất. Nên chụp lại ngay sau lệnh cần đánh giá.
- `$?` là **Boolean** cho biết thao tác gần nhất thành công theo cách PowerShell đánh giá. Nó không phải mã số của mọi chương trình.
- Cmdlet có thể báo lỗi bằng *error record* hoặc exception; cách bắt và dừng lỗi chịu ảnh hưởng bởi cơ chế error handling của PowerShell, chẳng hạn `-ErrorAction Stop` khi phù hợp.
- Không nên dùng `$LASTEXITCODE` để suy ra trạng thái của một **cmdlet** vừa chạy vì giá trị này có thể còn từ chương trình native trước đó.

Nếu cần một bước PowerShell đáng tin cậy, hãy phân biệt **chương trình native** với **cmdlet** và kiểm tra loại lỗi phù hợp.

### 15.2. Dấu nháy và cách gọi đường dẫn trên PowerShell

Bash và PowerShell đều có dấu nháy đơn/kép nhưng **không có toàn bộ quy tắc giống nhau**.

Ví dụ PowerShell:

~~~powershell
$name = 'Lan Anh'

Write-Output '$name'
# In nguyên văn: $name

Write-Output "$name"
# In: Lan Anh
~~~

Khi đường dẫn đến chương trình có dấu cách, PowerShell dùng **toán tử gọi `&`**:

~~~powershell
& "C:\Program Files\Example\tool.exe" --help
~~~

Đây là ví dụ minh họa; không khẳng định đường dẫn trên tồn tại. Với lệnh native có cú pháp tham số đặc biệt, nên kiểm tra tài liệu cho **phiên bản PowerShell** đang dùng thay vì sao chép mẫu escape của Bash.

### 15.3. Shell `cmd.exe` cũng khác

Windows Command Prompt (`cmd.exe`) dùng cú pháp như `%PATH%`, `set NAME=value` và `%ERRORLEVEL%` trong nhiều ngữ cảnh; những cú pháp này **không phải cú pháp PowerShell**. Khi tài liệu yêu cầu “mở terminal trên Windows”, vẫn phải biết shell thực tế là `cmd`, Windows PowerShell hay PowerShell 7.

## 16. Viết script dòng lệnh có thể dự đoán được

Đối với những thao tác lặp lại, script là một cách biến quy trình thủ công thành chương trình kiểm thử được.

### 16.1. Script POSIX đọc đối số và trả mã rõ

Ví dụ script `count-lines.sh`, giả định có `/bin/sh` và tiện ích `wc`:

~~~sh
#!/bin/sh

# Yêu cầu tham số được thiết lập.
set -u

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE\n' "$0" >&2
    exit 64
fi

input=$1

if [ ! -f "$input" ]; then
    printf 'Input is not a regular file: %s\n' "$input" >&2
    exit 2
fi

if ! wc -l < "$input"; then
    printf 'Failed to read input: %s\n' "$input" >&2
    exit 1
fi
~~~

Giải thích:

- `#!/bin/sh` là **shebang** chỉ trình thông dịch trên hệ hỗ trợ.
- `$0` thường là tên/đường dẫn dùng để gọi script; `$#` là số đối số vị trí.
- `$1` là đối số vị trí thứ nhất.
- `"$input"` bảo toàn đường dẫn chứa khoảng trắng.
- `>&2` gửi thông báo tới stderr.
- `exit 64`, `exit 2`, `exit 1` thể hiện các lỗi do **chính script quy định**.
- `wc -l < "$input"` đọc dữ liệu qua stdin và in số ký tự xuống dòng; một file có dòng cuối không kết thúc bởi newline có thể cho kết quả thấp hơn số dòng nhìn thấy trong editor.

Các mã 64, 2 và 1 chỉ là lựa chọn minh họa của hợp đồng CLI; chương trình khác có thể dùng bảng mã khác.

Ở hệ Unix, nếu chạy trực tiếp bằng `./count-lines.sh`, file thường cần có quyền thực thi; nếu chạy qua `sh count-lines.sh`, shell đọc file như dữ liệu đầu vào của trình thông dịch. Cách gọi và quyền cần phù hợp với môi trường.

### 16.2. Giữ nguyên danh sách đối số với `"$@"`

Trong POSIX shell, `"$@"` biểu diễn **từng đối số vị trí**, giữ ranh giới của chúng:

~~~sh
#!/bin/sh

printf 'Number of args: %s\n' "$#"

for arg in "$@"; do
    printf 'Argument: <%s>\n' "$arg"
done
~~~

Khác với `$*` chưa nháy hoặc `$@` chưa nháy, `"$@"` giúp tránh việc đối số chứa khoảng trắng bị chia lại ngoài ý muốn. Đây là cách an toàn khi một script cần chuyển tiếp các đối số có sẵn cho chương trình khác:

~~~sh
some_command "$@"
~~~

Tên file bắt đầu bằng `-` còn cần được công cụ đích xử lý đúng với `--` hoặc quy tắc đường dẫn, như đã trình bày ở phần 3.

### 16.3. Dùng `bash` khi thật sự cần Bash

Các tính năng như **mảng Bash** và `pipefail` không được POSIX `sh` yêu cầu. Nếu script dùng những khả năng đó, hãy khai báo interpreter phù hợp:

~~~bash
#!/usr/bin/env bash

set -o pipefail
printf 'Shell: Bash\n'
~~~

Dòng `#!/usr/bin/env bash` phụ thuộc khả năng tìm thấy Bash qua môi trường PATH; nó không tự bảo đảm một phiên bản Bash cụ thể. Với môi trường build quan trọng, còn phải xác định phiên bản shell và các công cụ được dùng.

## 17. Thiết kế một CLI có hợp đồng rõ ràng

Một công cụ dòng lệnh nên công bố tối thiểu:

- **Cú pháp và tham số bắt buộc:** tên, thứ tự, kiểu và cách dùng.
- **Tùy chọn:** giá trị mặc định, tác dụng, xung đột giữa các cờ.
- **Dữ liệu vào/ra:** dùng stdin/stdout hay file; định dạng và encoding.
- **Mã thoát:** 0 có nghĩa gì, mã lỗi quan trọng phản ánh điều gì.
- **Biến môi trường:** tên, kiểu, quy tắc hợp lệ và mức ưu tiên so với đối số.
- **Tác dụng phụ:** tạo/xóa/ghi đè file, gửi request, cập nhật cơ sở dữ liệu.
- **Chính sách xử lý lỗi:** thông báo ổn định, không làm lộ token hoặc dữ liệu nhạy cảm.
- **Tương thích nền tảng:** cần Bash, sh, PowerShell hay phiên bản công cụ nào.

Ví dụ hợp đồng cho lệnh giả định `grade-report`:

~~~text
grade-report --input PATH [--output PATH] [--format csv|json]

Input:
  --input: đường dẫn tệp UTF-8 bắt buộc.
  --output: tệp đầu ra; nếu thiếu thì ghi stdout.
  --format: csv hoặc json; mặc định csv.
Environment:
  LOG_LEVEL: debug|info|warn|error; mặc định info.
Exit:
  0: thành công.
  2: tham số hoặc dữ liệu đầu vào không hợp lệ.
  3: không đọc/ghi được file.
stdout:
  dữ liệu báo cáo hoặc không có dữ liệu nếu dùng --output.
stderr:
  chẩn đoán và thông báo lỗi, không chứa bí mật.
~~~

Đây là đặc tả **minh họa**, chưa phải chương trình được cài đặt. Việc tách stdout dùng cho dữ liệu và stderr dùng cho log cho phép người dùng đưa stdout qua pipeline mà không bị xen thông báo chẩn đoán.

Nếu một tham số CLI và biến môi trường cùng điều khiển `LOG_LEVEL`, phải công bố quy tắc ưu tiên, chẳng hạn “tham số CLI ghi đè biến môi trường, sau đó mới dùng mặc định”. Không để người dùng phải đoán.

## 18. Gọi chương trình an toàn: tránh shell injection

**Shell injection** xảy ra khi dữ liệu không tin cậy được ghép vào một chuỗi lệnh rồi bị shell phân tích như cú pháp điều khiển.

Ví dụ Python **không an toàn**:

~~~python
import subprocess

user_pattern = input("Search: ")
subprocess.run(
    f"grep {user_pattern} records.txt",
    shell=True,
)
~~~

Dữ liệu người dùng có thể chứa dấu cách, tùy chọn hoặc các ký tự shell đặc biệt như `;`, `|`, `$()` và khiến chương trình làm điều ngoài ý muốn. Rủi ro đến từ việc **trộn dữ liệu với cú pháp shell**.

Cách an toàn hơn là truyền **danh sách đối số trực tiếp**:

~~~python
import subprocess

user_pattern = input("Search: ")
result = subprocess.run(
    ["grep", "-F", "--", user_pattern, "records.txt"],
    capture_output=True,
    text=True,
    check=False,
)

if result.returncode == 0:
    print(result.stdout, end="")
elif result.returncode == 1:
    print("No matching lines.")
else:
    print("Search failed.", file=__import__("sys").stderr)
    raise SystemExit(result.returncode)
~~~

Trong ví dụ này:

- Mặc định `subprocess.run` không dùng shell, nên các phần tử trong danh sách là **đối số**, không được phân tích như một dòng lệnh shell.
- `-F` khiến `grep` tìm chuỗi cố định thay vì biểu thức chính quy.
- `--` báo kết thúc phần tùy chọn cho chương trình hỗ trợ quy ước này; dữ liệu bắt đầu bằng `-` không bị hiểu thành cờ.
- Mã 1 của `grep` được xem là **không có kết quả**, còn các mã khác 0/1 cần được kiểm tra là lỗi theo hợp đồng.

Ví dụ sử dụng chương trình `grep` có các tùy chọn trên, phù hợp với môi trường Unix; trên Windows thuần PowerShell chưa chắc có `grep` native. Đừng nhầm “dùng danh sách đối số” với bảo đảm an toàn tuyệt đối: vẫn cần xác thực file đầu vào, phân quyền và các ranh giới tin cậy khác.

### 18.1. Tránh `eval` cho dữ liệu ngoài

Câu lệnh `eval` ở nhiều shell diễn giải chuỗi như **mã lệnh mới**. Nó làm việc phân biệt giữa dữ liệu và cú pháp khó khăn và nguy hiểm, nhất là khi chuỗi đến từ người dùng, biến môi trường hoặc API ngoài.

Khi cần cấu hình hành vi, hãy chọn cấu trúc dữ liệu và nhánh xử lý đã định nghĩa; khi cần chạy chương trình, truyền đối số qua giao diện tạo tiến trình phù hợp thay vì lắp ghép chuỗi shell.

### 18.2. Biến môi trường cũng là dữ liệu không tin cậy

Một tiến trình có thể được chạy trong bối cảnh có `PATH`, `HOME`, `PYTHONPATH`, `NODE_OPTIONS` hoặc biến khác không đúng dự kiến. Biến môi trường có thể ảnh hưởng đến cách chương trình tải thư viện hoặc chọn executable. Không nên giả định rằng nội dung biến chỉ vì “được cấp từ môi trường” là đáng tin cậy.

Đối với tác vụ có quyền cao, nên kiểm soát **tập biến được truyền**, dùng đường dẫn/công cụ đã xác định và tránh đưa những biến không cần thiết từ bối cảnh không tin cậy vào tiến trình con.

## 19. Tình huống thực tế: một job kiểm thử thất bại

Giả sử một dự án Node.js có hai bước: **chạy test** và **build**. Ban đầu nhóm viết:

~~~sh
npm test
npm run build
printf 'Job done\n'
~~~

Vấn đề: nếu `npm test` thất bại, hai bước sau vẫn có thể chạy. Chuỗi “Job done” **không nói** rằng cả job thành công. Nếu script kết thúc ngay sau lệnh `printf` chạy thành công, mã thoát cuối cùng có thể là **0**, che đi lỗi test trước đó.

Một bản rõ ràng hơn:

~~~sh
#!/bin/sh

if npm test; then
    printf 'Tests passed\n'
else
    code=$?
    printf 'Tests failed (exit %s)\n' "$code" >&2
    exit "$code"
fi

if npm run build; then
    printf 'Build passed\n'
else
    code=$?
    printf 'Build failed (exit %s)\n' "$code" >&2
    exit "$code"
fi
~~~

**Vì sao tốt hơn?**

1. Job chỉ build sau khi test thành công.
2. Trạng thái thất bại được trả cho hệ thống CI, thay vì chỉ in lỗi.
3. Thông báo chẩn đoán được gửi qua stderr.
4. Mã lỗi từ chương trình con được giữ lại để điều tra.

Không phải lúc nào cũng cần in cả mã và message ở mỗi bước; một CI có cơ chế báo lỗi riêng có thể tự quản lý trạng thái. Tuy vậy, phải hiểu script đang **trả trạng thái nào**, không chỉ nhìn log.

### 19.1. Chuyển môi trường chạy cùng một mã

Giả sử chương trình có logic:

~~~python
# app.py
import os
import sys

app_env = os.environ.get("APP_ENV")
if app_env not in {"development", "test", "production"}:
    print("APP_ENV must be development, test or production", file=sys.stderr)
    raise SystemExit(2)

print("Running in", app_env)
~~~

Trên Bash:

~~~bash
APP_ENV=test python3 app.py
~~~

Ở PowerShell:

~~~powershell
$env:APP_ENV = 'test'
& python .\app.py
$code = $LASTEXITCODE
if ($code -ne 0) {
    exit $code
}
~~~

Nếu `APP_ENV` chưa được cấp, ví dụ được thiết kế để **báo lỗi ngay**, tránh âm thầm chạy như production hoặc development ngoài dự kiến. Ứng dụng thực tế có thể có giá trị mặc định an toàn nếu hợp đồng quy định, nhưng phải là quyết định có chủ đích.

### 19.2. Script chạy đúng local nhưng sai trong CI

Các giả thuyết cần kiểm tra theo thứ tự hợp lý:

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `command not found` | Chưa cài công cụ hoặc PATH khác | Kiểm tra `command -v`, `Get-Command`, phiên bản toolchain |
| Không tìm thấy file | CWD khác hoặc đường dẫn tương đối sai | Ghi CWD và đường dẫn theo quy ước, kiểm tra file |
| Đối số bị tách | Quên nháy đường dẫn có dấu cách | In rõ số lượng và từng đối số khi debug an toàn |
| Cấu hình thiếu | Biến chỉ được đặt ở terminal local | Kiểm tra **tên** biến và phạm vi cấp trong CI |
| Test lỗi nhưng job xanh | Script che mã thoát, lệnh sau thành công | Kiểm tra `if`/`&&`, mã thoát cuối cùng |
| Pipeline bỏ qua lỗi bước đầu | Chỉ lấy trạng thái lệnh cuối | Dùng `pipefail` nếu là Bash hoặc kiểm tra từng bước |
| Kết quả khác giữa máy | Khác runtime, shell, locale, timezone, encoding | Kiểm tra phiên bản và môi trường có ảnh hưởng |
| `permission denied` | Chưa có quyền thực thi/truy cập | Kiểm tra quyền tệp và quyền tiến trình phù hợp |
| Log trống dù lệnh lỗi | stderr bị chuyển đi hoặc bị bỏ | Xem lại `2>` và cấu hình thu thập log |

Khi chẩn đoán, hãy thu thập **bằng chứng tối thiểu cần thiết**: tên shell, phiên bản công cụ, CWD, tên biến thiếu, mã thoát, lỗi chẩn đoán không nhạy cảm. Không in toàn bộ biến môi trường hoặc access token vào log chỉ để “xem cho chắc”.

## 20. Terminal từ xa, container và môi trường tiến trình

Một dòng lệnh có thể được chạy trong nhiều lớp bối cảnh:

~~~text
Terminal trên máy cá nhân
    → Shell cục bộ
        → SSH vào máy chủ từ xa
            → Shell từ xa
                → Chương trình trên máy chủ

Terminal trên máy cá nhân
    → Lệnh Docker/Kubernetes
        → Tiến trình trong container
            → Chương trình cùng môi trường container
~~~

Cùng dòng `pwd`, `python --version` hoặc `printenv APP_ENV` có thể cho kết quả khác nhau tùy **nó đang chạy ở đâu**.

### 20.1. SSH và môi trường từ xa

Ví dụ khái niệm:

~~~bash
ssh example-host 'pwd'
~~~

Lệnh bên trong nháy đơn được gửi để thực thi ở phía từ xa theo cơ chế SSH và shell/thiết lập bên đó; kết quả được đưa lại qua kết nối. Nó không nhất thiết đọc cùng thư mục, PATH hoặc biến môi trường với máy cục bộ.

Có **hai tầng phân tích cú pháp** cần suy nghĩ khi ghép lệnh SSH phức tạp: shell ở máy cục bộ và shell/thiết bị thực thi ở máy từ xa. Nếu dữ liệu không tin cậy phải đi qua nhiều tầng quoting, khả năng shell injection có thể tăng. Ưu tiên các giao thức truyền dữ liệu và giao diện điều khiển phù hợp thay vì lắp ghép chuỗi lệnh phức tạp.

### 20.2. Container không tự nhận mọi biến của shell host

Container thường nhận môi trường theo cách khởi chạy, image và nền tảng điều phối. Không được giả định biến trong shell host tự đi vào container. Tương tự, CWD trong container là thư mục được cấu hình cho tiến trình/container, có thể không trùng CWD trên máy host.

Một công cụ khởi chạy container cần quy định rõ **biến nào truyền qua**, volume nào được gắn, port nào được công bố, và chương trình trong container có quyền gì. Cần tránh đưa toàn bộ bí mật từ host vào container nếu không có nhu cầu.

### 20.3. Môi trường không thay thế quy tắc tin cậy

Biến môi trường, đối số, file cấu hình và HTTP request đều là những **đầu vào**. Chương trình vẫn cần kiểm tra kiểu, quyền, miền giá trị và các quy tắc nghiệp vụ. Ví dụ `PORT=70000` là một chuỗi hợp lệ về mặt lưu trữ biến môi trường nhưng không hợp lệ để dùng làm cổng mạng thông thường.

## 21. Cách chẩn đoán một lệnh thất bại

Một quy trình thực hành hiệu quả gồm:

1. **Xác định bối cảnh:** đang ở máy nào, trong container hay SSH, dùng shell gì, CWD ở đâu?
2. **Kiểm tra lệnh có được tìm thấy không:** builtin, alias, function hay chương trình ngoài; đường dẫn nào được chọn?
3. **Xác định đối số thực tế:** có khoảng trắng, ký tự đại diện, đường dẫn bắt đầu bằng `-`, lỗi quoting hoặc chuyển đổi giá trị?
4. **Phân biệt stdout và stderr:** đầu ra nào là dữ liệu, đầu ra nào là chẩn đoán; pipeline hoặc redirect có làm mất thông tin?
5. **Lấy mã thoát ngay:** đừng để một lệnh in/log khác ghi đè trạng thái cần đọc.
6. **Kiểm tra tên và hợp đồng biến môi trường:** thiếu, rỗng, sai kiểu, sai đơn vị, bị cấp trong phạm vi khác?
7. **Kiểm tra phụ thuộc ngoài:** file, quyền, mạng, database, dịch vụ, phiên bản công cụ.
8. **Tái hiện tối thiểu:** chạy với đầu vào nhỏ, không nhạy cảm, ghi lại điều kiện và kết quả.
9. **Sửa nguyên nhân và bổ sung kiểm thử:** nếu bug thuộc shell script, kiểm tra thất bại và thành công; nếu thuộc cấu hình, thêm bước xác thực lúc khởi động.

Một sơ đồ nhỏ:

~~~mermaid
flowchart TD
    A["Lệnh không cho kết quả mong muốn"] --> B{"Tìm được chương trình?"}
    B -- "Không" --> C["Kiểm tra PATH, tên, quyền, shell"]
    B -- "Có" --> D{"Đối số và CWD đúng?"}
    D -- "Không" --> E["Kiểm tra quoting, file, option"]
    D -- "Có" --> F{"Exit code bằng 0?"}
    F -- "Không" --> G["Đọc stderr, hợp đồng mã lỗi, biến môi trường"]
    F -- "Có" --> H["Kiểm tra dữ liệu stdout, side effect và expected"]
    G --> I["Tái hiện nhỏ và sửa nguyên nhân"]
    H --> I
~~~

Mã thoát 0 chỉ thể hiện rằng chương trình **báo thành công theo hợp đồng của nó**. Vẫn cần xác nhận nội dung file, bản ghi database, phản hồi HTTP hoặc hành vi người dùng phù hợp với yêu cầu.

## 22. Bài tập thực hành

### Bài 1 — Phân biệt các thành phần

Một người mở terminal trong VS Code, chọn PowerShell, gõ `python app.py --port 8080`. Hãy chỉ ra đâu là terminal, shell, chương trình và đối số.

**Gợi ý:** VS Code cung cấp giao diện terminal; PowerShell đọc và phân tích lệnh; Python là trình thông dịch thực thi script; `app.py`, `--port` và `8080` là các tham số theo từng tầng gọi.

### Bài 2 — Quoting và ranh giới đối số

Trong Bash, chương trình cần đọc file tên `du lieu.csv`. So sánh:

~~~bash
mytool --file du lieu.csv
mytool --file "du lieu.csv"
~~~

**Câu hỏi:** chương trình có thể nhận bao nhiêu đối số sau tên lệnh trong từng trường hợp? Vì sao?

**Gợi ý:** câu thứ nhất thường là ba đối số (`--file`, `du`, `lieu.csv`); câu thứ hai là hai đối số (`--file`, `du lieu.csv`).

### Bài 3 — Kết quả và trạng thái

~~~sh
false
printf 'Complete\n'
~~~

**Câu hỏi:** trạng thái cuối của đoạn script có thể là gì? Làm sao để thất bại của `false` không bị che?

**Gợi ý:** lệnh `printf` có thể trả 0; script kết thúc sau `printf` nên cũng có thể báo thành công. Cần `if false; then ... else exit ... fi` hoặc `false || exit 1` tùy hợp đồng.

### Bài 4 — Pipeline

~~~bash
false | cat
printf '%s\n' "$?"
~~~

**Câu hỏi:** tại sao kết quả có thể là 0 mặc dù `false` trả 1? Nếu dùng Bash, có tùy chọn gì để pipeline phản ánh lỗi từ bước trước?

**Gợi ý:** mặc định lấy trạng thái lệnh cuối; dùng `set -o pipefail` khi phù hợp.

### Bài 5 — Biến môi trường và tiến trình con

~~~sh
APP_MODE=test
python3 app.py
~~~

**Câu hỏi:** Python có chắc đọc được `APP_MODE` qua environment không? Sửa cách đặt biến trong shell POSIX để cung cấp cho Python.

**Gợi ý:** không chắc vì biến shell chưa export. Dùng `export APP_MODE=test` hoặc `APP_MODE=test python3 app.py`.

### Bài 6 — Mã thoát trong PowerShell

Một chương trình native trả mã 2 khi file đầu vào sai. Bạn chạy:

~~~powershell
& python .\check_file.py missing.csv
Write-Output "Finished"
~~~

**Câu hỏi:** tại sao không nên chỉ kiểm tra `$?` sau `Write-Output`? Dùng biến nào để lưu mã thoát Python?

**Gợi ý:** `$?` sau lệnh mới phản ánh lệnh gần nhất. Chụp `$LASTEXITCODE` ngay sau khi Python kết thúc, trước khi chạy thêm lệnh native khác.

### Bài 7 — `PATH` và phiên bản công cụ

Máy có hai bản Python ở hai thư mục khác nhau. Gõ `python` trong hai cửa sổ shell cho phiên bản khác nhau. Hãy đề xuất ba bước tìm nguyên nhân.

**Gợi ý:** kiểm tra loại shell và đường dẫn lệnh được phân giải; kiểm tra PATH/alias/virtual environment; so sánh phiên bản và CWD, sau đó ghi rõ toolchain dự án.

### Bài 8 — Thiết kế CLI

Đề xuất công cụ `csv-summary` với đối số input file, tùy chọn `--output`, biến `LOG_LEVEL` và ba mã thoát có ý nghĩa.

**Gợi ý:** quy định hợp đồng CLI, cách nhận tên file có dấu cách, stdout cho dữ liệu, stderr cho lỗi; 0 cho thành công, mã riêng cho tham số không hợp lệ, mã khác cho lỗi file. Tránh đặt bí mật trong tên file/log nếu không cần.

### Bài 9 — Phát hiện lỗi bảo mật

Một web server nhận `filename` từ HTTP request và chạy:

~~~python
import subprocess

subprocess.run("cat " + filename, shell=True)
~~~

**Câu hỏi:** có những vấn đề gì? Hãy đề xuất cách thiết kế an toàn hơn.

**Gợi ý:** dữ liệu người dùng được phân tích như cú pháp shell. Tránh shell, dùng API đọc file của ngôn ngữ, kiểm tra đường dẫn trong vùng cho phép, quyền truy cập, loại file và giới hạn kích thước. Kể cả dùng danh sách đối số cũng cần kiểm soát những giới hạn này.

### Bài 10 — Phân tích đường đi của lỗi

Trong CI, một file có tên chứa dấu cách làm lệnh thất bại, nhưng script cuối vẫn in `SUCCESS` và job trả 0. Hãy xác định ít nhất **ba lớp lỗi**.

**Gợi ý:** thiếu quoting khiến tách đối số; mã thoát không được kiểm tra; một lệnh in sau cùng trả 0 làm che lỗi. Giải pháp phải sửa cả việc truyền tham số lẫn việc kiểm soát trạng thái.

## 23. Bảng kiểm trước khi dùng một lệnh hoặc viết script

- [ ] Biết terminal và shell đang dùng, gồm phiên bản khi cần.
- [ ] Biết lệnh là builtin hay chương trình ngoài, và đường dẫn executable được chọn.
- [ ] Biết thư mục hiện tại; dùng đường dẫn đúng và có quoting cho tên chứa dấu cách.
- [ ] Phân biệt đối số, stdin và biến môi trường; chọn kênh phù hợp.
- [ ] Không ghép dữ liệu không tin cậy vào chuỗi shell để thực thi.
- [ ] Có hợp đồng CLI: tùy chọn, định dạng, hành vi lỗi và mã thoát.
- [ ] Phân biệt stdout phục vụ dữ liệu với stderr phục vụ chẩn đoán.
- [ ] Đã xem xét redirection, thứ tự `2>&1` và trạng thái pipeline.
- [ ] Kiểm tra mã thoát ngay sau lệnh quan trọng; không để bước sau che lỗi.
- [ ] Xác định phạm vi và thời điểm cấp biến môi trường cho tiến trình con.
- [ ] Cấu hình có kiểu, miền giá trị, quy tắc mặc định và báo lỗi rõ.
- [ ] Không in bí mật vào log, lịch sử shell hoặc artifact; cấp quyền tối thiểu.
- [ ] Không áp cú pháp Bash/POSIX cho PowerShell hoặc ngược lại khi chưa xác minh.
- [ ] Test cả đường thành công lẫn đường thất bại của script.
- [ ] Với quy trình tự động, ghi rõ phiên bản công cụ và các điều kiện môi trường cần thiết.

## 24. Ghi nhớ

**Terminal** là giao diện tương tác; **shell** phân tích câu lệnh và điều phối việc chạy; **chương trình** nhận một danh sách đối số, các luồng vào/ra và một tập biến môi trường; khi kết thúc, chương trình trả một **mã thoát** để bên gọi quyết định bước tiếp theo.

Các lỗi thực tế thường xuất hiện tại ranh giới giữa những khái niệm này: tên file chứa dấu cách bị tách thành nhiều đối số, shell mở rộng ký tự không như dự tính, script bỏ qua lỗi lệnh trước, biến môi trường không được export, chương trình khác phiên bản được tìm qua PATH hoặc một đoạn lệnh Bash bị chạy trong PowerShell.

Cách làm hiệu quả là **xác định rõ bối cảnh → truyền dữ liệu đúng kênh → kiểm tra đầu vào → quan sát stdout/stderr và mã thoát → kiểm chứng kết quả thực tế**. Đó cũng là cách tư duy hệ thống trong khoa học máy tính: nhìn thấy đầu vào, trạng thái, ranh giới tiến trình và quy tắc điều khiển, rồi biến những thao tác thủ công thành quy trình có thể giải thích và lặp lại.
