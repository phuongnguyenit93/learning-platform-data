# Tránh tạo một chuỗi lệnh thay cho danh sách đối số

Bạn cần chạy một công cụ với tệp đầu vào `Báo cáo cuối kỳ.txt`. Cách viết `command="tool --input $file"` rồi cố chạy `$command` có vẻ tiện, nhưng không còn biết chính xác đâu là tên chương trình và đâu là từng đối số. Tên tệp có dấu cách có thể bị chia thành nhiều đối số; dấu nháy lưu trong biến không tự phục hồi cú pháp quoting; còn khi sử dụng `eval` hoặc `Invoke-Expression`, dữ liệu có thể bị **phân tích lại thành lệnh**.

Trong chương **Tham số và đối số** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn một nguyên tắc thực hành quan trọng: **đừng xây dựng lệnh dưới dạng một chuỗi văn bản khi bạn thực sự có chương trình và một danh sách đối số**. Hãy giữ từng đối số là một phần tử riêng, dùng đúng cơ chế gọi lệnh trong Bash, PowerShell hoặc ngôn ngữ lập trình. Nguyên tắc này giúp làm chủ quoting, đường dẫn, `PATH`, biến môi trường, luồng vào ra và mã thoát khi viết script tự động hóa an toàn, có thể kiểm tra.

Sau bài học, bạn có thể:

- Phân biệt câu lệnh được shell **phân tích như mã** với các **giá trị đối số** chương trình nhận được.
- Chỉ ra vì sao ghép chương trình và đối số thành một chuỗi gây lỗi về dấu cách, wildcard, đối số rỗng và ký tự đặc biệt.
- Dùng **mảng Bash** và `"$@"` để tạo/chuyển tiếp danh sách đối số nguyên vẹn.
- Dùng **mảng PowerShell**, toán tử gọi lệnh `&` và splatting phù hợp khi gọi chương trình ngoài.
- Dùng `subprocess.run([...], shell=False)` trong Python khi cần khởi chạy chương trình mà không xây dựng lệnh shell.
- Nhận biết nguy cơ diễn giải lại dữ liệu với `eval`, `Invoke-Expression`, `bash -c` và `shell=True`.
- Kiểm chứng chính xác đối số thực tế ở tiến trình nhận, phân biệt với biến môi trường, stdin/stdout và mã thoát.

## 1. Mô hình đúng: chương trình + nhiều đối số, không phải một câu văn

Xét thao tác chuyển đổi một tệp sang định dạng JSON:

```text
Chương trình: /usr/local/bin/data-tool
Đối số 1:   --input
Đối số 2:   Báo cáo cuối kỳ.txt
Đối số 3:   --format
Đối số 4:   json
Đối số 5:   --output
Đối số 6:   Kết quả cuối.json
```

Ở mức ý tưởng, lệnh gồm một **tệp thực thi** và một **danh sách phần tử**:

```text
executable = "/usr/local/bin/data-tool"
argv = [
  "data-tool",
  "--input",
  "Báo cáo cuối kỳ.txt",
  "--format",
  "json",
  "--output",
  "Kết quả cuối.json"
]
```

Trong các API kiểu POSIX, `argv[0]` thường được dùng làm nhãn chương trình, còn những phần tử sau là các đối số. Trong nhiều ngôn ngữ và thư viện, người gọi cung cấp tên chương trình và **chỉ những đối số theo sau**, thư viện sẽ lo chi tiết `argv[0]`. Không nên coi `argv[0]` là bằng chứng đáng tin cậy về đường dẫn thực thi thực tế.

Ngược lại, một chuỗi:

```text
/usr/local/bin/data-tool --input Báo cáo cuối kỳ.txt --format json --output Kết quả cuối.json
```

**không lưu được ranh giới** giữa tên tệp có khoảng trắng và các từ khác. Nếu đưa chuỗi này cho một shell phân tích, còn có các quy tắc cú pháp như `;`, `|`, `>`, `$(...)` và ký tự đại diện. Khi gọi chương trình từ code, hãy tránh chuyển dữ liệu qua một tầng phân tích cú pháp không cần thiết.

## 2. Ba tầng có trách nhiệm khác nhau

```mermaid
flowchart TD
    A[Mã script hoặc chương trình gọi] --> B[Chọn tệp thực thi]
    A --> C[Chuẩn bị danh sách đối số có ranh giới]
    A --> D[Chuẩn bị môi trường tiến trình]
    B --> E[API khởi chạy]
    C --> E
    D --> E
    E --> F[Tiến trình con]
    F --> G[Ứng dụng phân tích các đối số]
    F --> H[Ứng dụng đọc biến môi trường hoặc stdin]
```

Khi **shell đọc trực tiếp mã lệnh**, nó phải phân tích quoting, redirection, pipeline và những phép mở rộng. Nhưng sau khi code đã tạo một **giá trị chuỗi** (như tên tệp đọc từ biến), giá trị ấy nên tiếp tục được chuyển thành dữ liệu đối số, **không cần được phân tích lại** như mã shell.

Hai ví dụ không tương đương:

```bash
# Lệnh được viết trực tiếp trong mã Bash, quote có hiệu lực:
data-tool --input "Báo cáo cuối kỳ.txt"

# Chỉ là một biến chứa văn bản, không lưu cấu trúc argv:
command_text='data-tool --input "Báo cáo cuối kỳ.txt"'
```

Trong dòng thứ hai, ký tự nháy kép chỉ là **ký tự nằm bên trong giá trị biến**. Nếu sau đó mở rộng `$command_text`, Bash không tự xử lý các dấu nháy ấy như dấu bao chuỗi trong mã nguồn gốc.

## 3. Lỗi cơ bản của chuỗi lệnh trong Bash

Giả sử có biến:

```bash
file='Báo cáo cuối kỳ.txt'
command_text="python3 ./inspect_args.py --input $file"
```

Nếu chạy:

```bash
$command_text
```

Bash có thể chia giá trị biến thành các từ dựa trên `IFS` sau khi mở rộng không quote. Đối số `Báo cáo cuối kỳ.txt` lúc đó không còn là một phần tử; nó có thể trở thành ba phần tử `Báo cáo`, `cuối` và `kỳ.txt`.

Nếu thay bằng:

```bash
"$command_text"
```

thì Bash sẽ thử xem **toàn bộ chuỗi** gồm tên chương trình, dấu cách và tùy chọn là **một tên lệnh duy nhất**, thường dẫn đến “command not found”. Đặt dấu nháy quanh chuỗi không thể tự biến nó thành danh sách đối số.

Nếu ghép thêm dấu nháy vào nội dung:

```bash
command_text='python3 ./inspect_args.py --input "Báo cáo cuối kỳ.txt"'
$command_text
```

thì dấu nháy vốn **đến từ phép mở rộng biến** vẫn không được Bash phân tích lại như cú pháp quote. Việc mở rộng biến thông thường không thực hiện một lượt phân tích mã nguồn shell mới.

Đây là điều cần nhớ: **dấu nháy có ý nghĩa khi shell phân tích mã nguồn; dấu nháy được lấy ra từ dữ liệu biến không tự trở thành cú pháp bao đối số**.

## 4. Không phải dữ liệu `;` hay `|` tự thành toán tử sau một phép mở rộng

Cần phân biệt hai lỗi:

1. **Mở rộng một biến không quote** có thể khiến dữ liệu bị word splitting và pathname expansion.
2. **Diễn giải lại cả chuỗi như mã shell** bằng `eval` hoặc `bash -c` có thể khiến các dấu `;`, `|`, `>` hoặc cú pháp `$(...)` trong chuỗi được phân tích thành toán tử thật.

Ví dụ:

```bash
value='one;two'
printf '<%s>\n' $value
```

Trên Bash mặc định, đối số in ra vẫn chứa ký tự `;` như dữ liệu; dấu chấm phẩy trong kết quả mở rộng biến **không tự tạo một lệnh thứ hai**.

Ngược lại, nếu bạn gọi:

```bash
# Mô tả một mẫu rủi ro: đánh giá dữ liệu một lần nữa như mã.
command_text='printf "FIRST\n"; printf "SECOND\n"'
eval "$command_text"
```

`eval` yêu cầu Bash phân tích lại chuỗi, nên dấu `;` trở thành toán tử ngăn cách hai lệnh và cả hai lệnh được thực hiện. Bản thân ví dụ chỉ in hai chuỗi kiểm thử; nguy hiểm xảy ra khi `command_text` chứa nội dung do người dùng hoặc nguồn bên ngoài kiểm soát.

Không nên giải quyết lỗi chia đối số bằng `eval`. Nó đổi một lỗi đúng đắn dữ liệu thành rủi ro **thực thi mã ngoài dự định**.

## 5. Cách đúng trong Bash: mảng đối số

Trong Bash, **mảng** lưu từng đối số như một phần tử độc lập:

```bash
file='Báo cáo cuối kỳ.txt'
out='Kết quả cuối.json'

program='data-tool'
args=(--input "$file" --format json --output "$out")

"$program" "${args[@]}"
```

Ở đây:

- `program` chỉ lưu **tên hoặc đường dẫn chương trình**.
- `args` là mảng gồm **sáu phần tử**.
- `"${args[@]}"` mở rộng thành **từng phần tử đối số riêng biệt**, kể cả khi phần tử có dấu cách hoặc rỗng.
- Việc chọn chương trình còn phụ thuộc `PATH` nếu `program` là tên trần; có thể dùng đường dẫn tuyệt đối đã kiểm chứng để tránh chọn nhầm.

Tệp `data-tool` chỉ là tên minh họa và cần được thay bằng công cụ thật. Bạn có thể tự thực hành với chương trình `inspect_args.py` ở phần sau.

Thêm tùy chọn theo điều kiện:

```bash
args=(--input "$file" --output "$out")

if [[ $verbose == true ]]; then
  args+=(--verbose)
fi

"$program" "${args[@]}"
```

Khi `verbose` bằng `true`, mảng được thêm đúng **một phần tử** `--verbose`. Không cần nối nhiều đoạn văn bản rồi xử lý lại dấu nháy.

## 6. Tạo và chuyển tiếp đối số trong wrapper Bash

Một script wrapper thường nhận đối số từ người dùng rồi chuyển nguyên vẹn cho chương trình thật:

```bash
#!/usr/bin/env bash

program='data-tool'

# Thêm một cờ cố định, rồi chuyển tất cả đối số được truyền vào script.
"$program" --verbose "$@"
```

Trong Bash:

- `$1`, `$2`, ... là các đối số vị trí.
- `$#` đếm số lượng đối số vị trí.
- `"$@"` tạo từng đối số riêng, **giữ cả đối số rỗng**.
- `"$*"` thường ghép toàn bộ đối số thành **một chuỗi duy nhất** với dấu ngăn là ký tự đầu của `IFS`; nó không phù hợp để chuyển tiếp chính xác một danh sách.

Ví dụ script:

```bash
#!/usr/bin/env bash
printf 'count=%s\n' "$#"
index=0
for value in "$@"; do
  printf 'arg[%s]=<%s>\n' "$index" "$value"
  ((index += 1))
done
```

Khi chạy với `bash ./show_args.sh "one two" "" '*.csv'`, bạn kỳ vọng ba phần tử:

```text
count=3
arg[0]=<one two>
arg[1]=<>
arg[2]=<*.csv>
```

Đặc biệt, dùng `"$@"` khi wrapper cần bảo toàn đầu vào; **không** dùng `$*` không quote hoặc `$@` không quote nếu bạn không muốn thêm bước word splitting/globbing.

## 7. Mảng trong Bash: trường hợp chuỗi rỗng, dấu sao và dòng mới

Sự chính xác của danh sách đối số thể hiện rõ ở những giá trị dễ gặp lỗi:

```bash
args=(
  '--name'
  'Minh Anh'
  '--empty'
  ''
  '--pattern'
  '*.csv'
  '--multiline'
  $'dòng một\ndòng hai'
)

for arg in "${args[@]}"; do
  printf 'value=<%s>\n' "$arg"
done
```

Mảng chứa tám phần tử; một phần tử có dấu cách, một phần tử rỗng, một phần tử chứa `*` và một phần tử có LF thật ở giữa. Không phần tử nào bị tự tách chỉ vì bạn duyệt bằng `"${args[@]}"` và quote `"$arg"`.

Trong Bash, `$'...'` là dạng chuỗi ANSI-C có thể chuyển `\n` thành LF; nó không phải cú pháp PowerShell. Đừng sao chép nguyên cách viết sang PowerShell rồi mong kết quả giống nhau.

**Giới hạn:** Đối số tiến trình trên hệ POSIX không thể chứa byte NUL. Bash cũng không thể lưu byte NUL trong biến. Mảng không biến đối số thành kênh truyền dữ liệu nhị phân tùy ý; với dữ liệu lớn hoặc nhị phân, nên dùng stdin, tệp hoặc API phù hợp.

## 8. Tự kiểm chứng bằng chương trình in argv

Tạo một tệp `inspect_args.py` trong thư mục thực hành:

```python
import os
import sys

print("executable:", repr(sys.executable))
print("cwd:", repr(os.getcwd()))
print("argc-for-script:", len(sys.argv) - 1)

for index, value in enumerate(sys.argv[1:], start=1):
    print(f"arg[{index}]={value!r}")

print("LESSON_MODE:", repr(os.environ.get("LESSON_MODE")))
```

Chương trình chỉ in **một biến môi trường thử nghiệm**, không in mọi biến môi trường để tránh lộ dữ liệu riêng.

Trong Bash:

```bash
args=('--input' 'Báo cáo cuối kỳ.txt' '--empty' '' '--pattern' '*.csv')
LESSON_MODE=test python3 ./inspect_args.py "${args[@]}"
```

Kết quả các đối số:

```text
argc-for-script: 6
arg[1]='--input'
arg[2]='Báo cáo cuối kỳ.txt'
arg[3]='--empty'
arg[4]=''
arg[5]='--pattern'
arg[6]='*.csv'
LESSON_MODE: 'test'
```

Các dòng `executable` và `cwd` phụ thuộc máy của bạn. `sys.argv[0]` trong trường hợp chạy Python script thường là đường dẫn script, nên ví dụ đếm phần còn lại bằng `len(sys.argv) - 1`.

**Nguyên tắc kiểm chứng:** nếu nghi script gọi sai, hãy in **từng phần tử mà tiến trình nhận**, không chỉ in chuỗi câu lệnh “dự định chạy”.

## 9. PowerShell: toán tử gọi lệnh và mảng

PowerShell cũng nên giữ tên chương trình tách biệt với các đối số. Ví dụ:

```powershell
$program = 'C:\Tools Folder\data-tool.exe'
$inputFile = 'C:\Work Files\Báo cáo cuối kỳ.txt'
$outputFile = 'C:\Work Files\Kết quả cuối.json'

$arguments = @('--input', $inputFile, '--format', 'json', '--output', $outputFile)
& $program @arguments
```

Ở đây:

- `$program` là **một chuỗi đường dẫn thực thi**. Toán tử `&` gọi chương trình tương ứng.
- `$arguments` là **mảng giá trị**, mỗi phần tử tương ứng một đối số mong muốn.
- `@arguments` tại vị trí lời gọi là cú pháp splatting, dùng để chuyển các phần tử mảng cho lệnh.

Đường dẫn `C:\Tools Folder\data-tool.exe` chỉ có tính minh họa và phải tồn tại trên máy. Không đặt toàn bộ `'data-tool.exe --input file.txt'` vào `$program` rồi mong toán tử `&` tự tách thành tên chương trình và đối số.

Với Python trên PowerShell:

```powershell
$program = 'python'
$arguments = @('.\inspect_args.py', '--name', 'Minh Anh', '--pattern', '*.csv')
& $program @arguments
```

Cách gọi giữ logic “tên chương trình + danh sách đối số”. Với các trường hợp nhạy cảm như đối số rỗng hoặc dấu nháy nhúng, vẫn phải lưu ý phiên bản PowerShell và cơ chế chuyển đối số sang **chương trình native** ở nền tảng đích.

## 10. PowerShell: vì sao không dùng Invoke-Expression?

Một sai lầm thường gặp:

```powershell
$inputFile = 'C:\Work Files\Báo cáo cuối kỳ.txt'
$commandText = "C:\Tools Folder\data-tool.exe --input $inputFile"

# Không dùng để chạy chuỗi ghép từ dữ liệu:
# Invoke-Expression $commandText
```

`Invoke-Expression` phân tích chuỗi thành **mã PowerShell**. Nó tạo thêm rủi ro nếu đường dẫn hoặc đối số chứa ký tự có nghĩa đặc biệt như `;`, `|`, dấu nháy hay dấu `$`. Cũng giống `eval` trong Bash, nó không phải cách đúng để xử lý một danh sách đối số.

Thay vào đó:

```powershell
$program = 'C:\Tools Folder\data-tool.exe'
$arguments = @('--input', $inputFile)
& $program @arguments
```

Toán tử `&` **không phân tích lại một chuỗi có chứa cả tên lệnh và đối số thành câu lệnh PowerShell**. Nó nhận một tên lệnh/đường dẫn cụ thể và các đối số ở phần còn lại của lời gọi.

Với dữ liệu đến từ người dùng, file cấu hình, biến môi trường hoặc API, cách tách biệt này giúp giảm nguy cơ mã hóa lại dữ liệu thành cú pháp thực thi. Tuy nhiên, một chương trình nhận chuỗi vẫn có thể có quy tắc phân tích tùy chọn riêng; tránh lầm tưởng rằng “dùng mảng thì mọi đầu vào đều an toàn”.

## 11. PowerShell có khác biệt về native argument passing

Khi gọi **chương trình native** trên Windows, đường dẫn lệnh và danh sách đối số được xử lý qua các lớp của PowerShell và runtime chương trình. Windows API tạo tiến trình thường dùng một chuỗi dòng lệnh ở mức hệ thống, khác với cơ chế `execve` nhận mảng đối số trên hệ POSIX.

Một số điểm cần nhớ:

| Ngữ cảnh | Đặc điểm |
| --- | --- |
| PowerShell với cmdlet/function | Có binding tham số và truyền đối tượng theo quy tắc PowerShell |
| PowerShell gọi native application | Cần chuyển các đối số thành định dạng phù hợp chương trình ngoài |
| Windows PowerShell 5.1 | Có những hạn chế lịch sử với đối số rỗng và dấu nháy nhúng |
| PowerShell 7.3 trở lên | Có cơ chế truyền native arguments được cải thiện, liên quan biến `$PSNativeCommandArgumentPassing` |
| Linux/macOS | API thực thi bên dưới dùng cơ chế khác Windows, nhưng vẫn cần kiểm chứng cách PowerShell chuyển đối số |

Trên PowerShell hiện đại, mảng kết hợp gọi trực tiếp chương trình thường là lựa chọn đơn giản. Tuy nhiên, **đối số rỗng** hoặc dấu nháy literal có thể đi khác nhau giữa các phiên bản hay chế độ.

Khi cần kiểm tra, dùng `inspect_args.py` làm tiến trình nhận:

```powershell
$arguments = @('.\inspect_args.py', '--empty', '', '--name', 'Minh Anh')
& python @arguments
```

Nếu `--empty` không còn một phần tử chuỗi rỗng theo sau, hãy xem lại phiên bản PowerShell, không kết luận rằng “chuỗi rỗng không thể là đối số”.

## 12. Vì sao Start-Process -ArgumentList không phải luôn là mảng argv hoàn hảo?

Trong PowerShell, `Start-Process` hữu ích khi cần điều khiển tiến trình theo một quy trình riêng, chẳng hạn chờ hoặc chuyển hướng đầu ra. Nhưng tên tham số `-ArgumentList` có thể gây hiểu nhầm: ở các phiên bản phổ biến, những phần tử của mảng truyền vào có thể được **nối thành một chuỗi dòng lệnh**, làm phát sinh yêu cầu quoting phù hợp ở tầng tiếp theo.

Ví dụ dễ gây kỳ vọng sai:

```powershell
$args = @('--input', 'C:\Work Files\report.txt')

# Không mặc định đây là phép bảo toàn argv cho mọi chương trình:
# Start-Process -FilePath 'C:\Tools\tool.exe' -ArgumentList $args
```

Khi chỉ cần chạy ứng dụng và nhận mã thoát trong cùng phiên, **gọi trực tiếp** bằng `& $program @arguments` thường dễ kiểm chứng hơn. Nếu cần API khởi chạy nâng cao, hãy dùng giao diện hỗ trợ **từng đối số riêng** của runtime thích hợp.

Ví dụ với .NET hiện đại (trên PowerShell 7 dùng runtime hỗ trợ `ProcessStartInfo.ArgumentList`):

```powershell
$startInfo = [System.Diagnostics.ProcessStartInfo]::new()
$startInfo.FileName = 'C:\Tools\tool.exe'
$startInfo.UseShellExecute = $false

[void]$startInfo.ArgumentList.Add('--input')
[void]$startInfo.ArgumentList.Add('C:\Work Files\report.txt')

# Khi tệp công cụ thực sự tồn tại, có thể thực thi theo API:
# $process = [System.Diagnostics.Process]::Start($startInfo)
# $process.WaitForExit()
```

Đoạn trên là minh họa cấu hình, **không tự khởi chạy** vì những dòng thực thi được chú thích. `ArgumentList` của `ProcessStartInfo` không có trong mọi runtime .NET cũ của Windows PowerShell 5.1. Đừng cố mang nguyên API này sang phiên bản không hỗ trợ.

## 13. Python: dùng danh sách và shell=False

Trong Python, `subprocess.run` là một ví dụ rõ ràng cho nguyên tắc “chương trình + danh sách đối số”:

```python
import subprocess
import sys

arguments = [
    sys.executable,
    "inspect_args.py",
    "--name",
    "Minh Anh",
    "--file",
    "Báo cáo cuối kỳ.txt",
    "--empty",
    "",
]

subprocess.run(arguments, shell=False, check=True)
```

Ở đây, phần tử đầu là đường dẫn Python interpreter đang chạy; những phần tử sau là các đối số dành cho nó. Dùng `shell=False` (mặc định trong `subprocess.run`) yêu cầu thư viện khởi chạy chương trình **không chạy qua trình thông dịch lệnh shell** như `/bin/sh -c` hay `cmd.exe /c` do `shell=True`.

Python xây dựng cách gọi tiến trình thích hợp cho nền tảng. Trên Windows, thư viện có thể phải mã hóa danh sách thành chuỗi dòng lệnh theo quy ước phù hợp; điều đó **không có nghĩa** mọi chương trình Windows đều dùng cùng quy tắc phân tích.

Cách dễ lỗi hơn:

```python
import subprocess

file_name = "Báo cáo cuối kỳ.txt"
command_text = f"python inspect_args.py --file {file_name}"

# Không ưu tiên cách này:
# subprocess.run(command_text, shell=True, check=True)
```

Với `shell=True`, chuỗi đi qua một bộ phân tích cú pháp shell, nên dữ liệu có thể ảnh hưởng tới cấu trúc lệnh. **Không sử dụng cách này với dữ liệu không tin cậy.**

## 14. Thay đổi biến môi trường mà không ghép chúng thành lệnh

Thông tin cấu hình có thể được truyền vào **môi trường tiến trình** thay vì nhét vào chuỗi lệnh. Trong Bash:

```bash
LESSON_MODE=test python3 ./inspect_args.py --name "Minh Anh"
```

`LESSON_MODE=test` trong ví dụ là cú pháp gán môi trường trước lời gọi chương trình ngoài. Đây không phải một đối số cho Python.

Trong PowerShell:

```powershell
$env:LESSON_MODE = 'test'
& python '.\inspect_args.py' '--name' 'Minh Anh'
```

Biến PowerShell `$env:LESSON_MODE` được đặt trong môi trường tiến trình shell, và chương trình con thường kế thừa nó lúc khởi chạy. `$LESSON_MODE` bình thường không tự trở thành biến môi trường.

Trong Python, bạn còn có thể cung cấp một môi trường riêng cho lời gọi con:

```python
import os
import subprocess
import sys

child_env = os.environ.copy()
child_env["LESSON_MODE"] = "test"

subprocess.run(
    [sys.executable, "inspect_args.py", "--name", "Minh Anh"],
    env=child_env,
    check=True,
)
```

**Môi trường không phải danh sách đối số.** Nó có ưu điểm cho cấu hình theo tiến trình, nhưng không tự an toàn để chứa bí mật: giá trị có thể được tiến trình con kế thừa hoặc công cụ có quyền thích hợp quan sát. Chỉ chuyển các biến cần thiết và không in toàn bộ môi trường ra log.

## 15. Chương trình nhận dữ liệu; chính nó có thể phân tích thêm tùy chọn

Một **danh sách đối số đúng ranh giới** vẫn có thể làm chương trình hiểu sai dữ liệu khi giá trị bắt đầu bằng dấu `-`. Ví dụ, một file tên `-draft.txt`:

```bash
# Đối với chương trình hỗ trợ --:
cat -- '-draft.txt'

# Hoặc truyền đường dẫn tường minh tránh bắt đầu bằng dấu -:
cat ./-draft.txt
```

Trong ví dụ này, `--` là **đối số** mà `cat` hiểu là kết thúc các tùy chọn. Nháy đơn chỉ làm Bash giữ nguyên `-draft.txt`, không có tác dụng buộc `cat` hiểu nó là tên tệp.

Tương tự, ký tự `*` có thể được chuyển nguyên văn bằng quoting nhưng ứng dụng nhận vẫn có thể tự diễn giải nó là mẫu tìm kiếm. Đối với các cmdlet PowerShell hỗ trợ wildcard đường dẫn, `-LiteralPath` có thể cần thiết để tránh việc `[1]` trong tên tệp bị coi là ký hiệu mẫu.

**Cần phòng hai lớp lỗi:** ranh giới `argv` ở tầng shell và quy tắc hiểu các phần tử `argv` tại tầng ứng dụng.

## 16. Tránh tự ghép redirection, pipeline và toán tử điều khiển

Một chuỗi lệnh thường bị lạm dụng vì muốn gắn thêm `>`, `|` hoặc `2>&1`:

```bash
command_text="tool --input $file > report.log"
```

Thực tế, chuyển hướng là **cú pháp của shell**, không phải phần tử argv của `tool`. Cách trực tiếp trong Bash:

```bash
file='Báo cáo cuối kỳ.txt'
args=(--input "$file")

tool "${args[@]}" > report.log 2> errors.log
status=$?
printf 'Exit status: %s\n' "$status"
```

Từng đối số được giữ riêng, còn stdout/stderr chuyển hướng bằng cú pháp rõ ràng. Nếu cần pipeline:

```bash
tool "${args[@]}" | another_tool
```

Đừng đặt ký tự `|` vào mảng đối số rồi tưởng shell sẽ tự tạo pipeline. Nếu `'|'` được truyền như một đối số, ứng dụng sẽ nhận chính ký tự đó.

Trong PowerShell:

```powershell
$arguments = @('--input', 'Báo cáo cuối kỳ.txt')
& 'C:\Tools\tool.exe' @arguments 1> report.log 2> errors.log
```

Đây là minh họa cách **tách phần đối số khỏi phần điều khiển luồng**. Chú ý rằng việc chuyển hướng, cách mã hóa dữ liệu văn bản và biểu diễn stderr của chương trình native có thể khác nhau giữa phiên bản PowerShell.

## 17. Chú ý mã thoát, không chỉ stdout

Nếu một chương trình không chạy được hoặc trả lỗi, danh sách đối số có thể vẫn được tạo đúng. Sau khi gọi chương trình trong Bash:

```bash
if tool "${args[@]}"; then
  printf 'Thành công\n'
else
  status=$?
  printf 'Tool thất bại với mã %s\n' "$status" >&2
fi
```

Trong PowerShell khi gọi chương trình native:

```powershell
& python '.\inspect_args.py' '--name' 'Minh Anh'
$exitCode = $LASTEXITCODE
Write-Output "Exit code: $exitCode"
```

`$LASTEXITCODE` thường ghi mã thoát của chương trình native cuối cùng. Với cmdlet PowerShell, trạng thái lỗi còn thể hiện qua error records và `$?`; không dùng `$LASTEXITCODE` như một cơ chế chung cho mọi loại lệnh.

Trong Python:

```python
subprocess.run(
    [sys.executable, "inspect_args.py", "--name", "Minh Anh"],
    check=True,
)
```

`check=True` làm Python báo ngoại lệ `CalledProcessError` khi tiến trình trả mã thoát khác 0. Điều đó giúp phân biệt “đã gọi với đối số đúng” với “chương trình đã xử lý thành công”.

## 18. Đối số không phải kênh truyền dữ liệu nhị phân hoặc bí mật mặc định

Một danh sách đối số đúng không thay thế được mọi cơ chế truyền dữ liệu:

| Nhu cầu | Kênh thường phù hợp | Lý do |
| --- | --- | --- |
| Đường dẫn tệp, cổng, chế độ ngắn | Đối số CLI | Rõ ràng, tiện kiểm chứng |
| Cấu hình phụ thuộc tiến trình | Biến môi trường khi ứng dụng hỗ trợ | Dễ cung cấp từ runner/IDE, nhưng không tự bảo mật |
| Nội dung văn bản dài hoặc có xuống dòng | stdin hoặc tệp | Không bị giới hạn bởi cách in/trích dẫn đối số |
| Dữ liệu nhị phân | stdin, tệp hoặc API byte | `argv` và biến môi trường không chứa được byte NUL trên POSIX |
| Token/mật khẩu nhạy cảm | Cơ chế quản lý bí mật hoặc kênh được ứng dụng hỗ trợ | Tránh lộ qua lịch sử lệnh, danh sách tiến trình, log |

Đừng cho rằng chuyển mật khẩu từ đối số sang môi trường là giải pháp bảo mật hoàn chỉnh. Môi trường có thể được chuyển tiếp cho tiến trình con, bị in trong crash report hoặc bị đọc bởi công cụ có quyền truy cập phù hợp. Với dữ liệu bí mật, cần áp dụng biện pháp bảo vệ theo nền tảng triển khai và yêu cầu ứng dụng.

## 19. Kịch bản thực tế: wrapper gọi công cụ xử lý báo cáo

Yêu cầu: một wrapper nhận đường dẫn báo cáo, luôn dùng định dạng JSON, tùy chọn bật verbose, và giữ đúng tên có khoảng trắng.

Trong Bash:

```bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# < 2 )); then
  printf 'Usage: %s INPUT OUTPUT [--verbose]\n' "$0" >&2
  exit 2
fi

input=$1
output=$2
shift 2

args=(--input "$input" --format json --output "$output")

if (( $# > 0 )); then
  if [[ $1 == --verbose && $# -eq 1 ]]; then
    args+=(--verbose)
  else
    printf 'Unsupported options\n' >&2
    exit 2
  fi
fi

tool='data-tool'
"$tool" "${args[@]}"
```

`data-tool` chỉ là tên công cụ minh họa. Wrapper kiểm tra số đối số và tùy chọn trước khi chạy, nên không phải nối một chuỗi tự tạo. Đường dẫn có dấu cách trong `input` và `output` vẫn là từng phần tử độc lập. Với một công cụ thực tế, hãy kiểm tra tài liệu để biết cách nó xử lý `--input`, `--format` và `--output`.

Trước khi chạy tác vụ thật, có thể thay chương trình xử lý bằng chương trình thử:

```bash
tool=python3
args=(./inspect_args.py --input "$input" --format json --output "$output")
"$tool" "${args[@]}"
```

Cách này cho phép quan sát **chính xác** đối số được truyền và phát hiện lỗi sớm, không cần thực hiện chuyển đổi dữ liệu thật.

## 20. Quy trình chẩn đoán khi wrapper nhận sai tham số

Khi chương trình nhận sai giá trị hoặc báo “unknown option”:

1. **Xác định shell thực tế:** Bash, PowerShell, `cmd.exe`, WSL hay một runner CI?
2. **Xác định chương trình được chọn:** kiểm tra `PATH`, `type -a` hoặc `Get-Command -All`; tránh nhầm chương trình cùng tên.
3. **Xác định cấu trúc dữ liệu gọi lệnh:** đang dùng một mảng đối số hay chỉ một chuỗi lệnh có khoảng trắng?
4. **Kiểm tra từng phần tử:** dùng chương trình in `sys.argv` hoặc công cụ probe tương đương; lưu ý đối số rỗng và dấu nháy literal.
5. **Kiểm tra quoting:** trong Bash, `"${args[@]}"` và `"$@"` có giữ nguyên ranh giới không?
6. **Tìm tầng phân tích lại mã:** có `eval`, `bash -c`, `Invoke-Expression` hoặc `shell=True` không? Có thể bỏ được không?
7. **Xem quy tắc của ứng dụng:** giá trị bắt đầu bằng `-`, `--`, wildcard và các tùy chọn có ý nghĩa riêng không?
8. **Xem môi trường tiến trình:** biến cần thiết có được xuất/thiết lập tại nhánh khởi chạy đúng không?
9. **Kiểm tra luồng và mã thoát:** stdout/stderr và lỗi CLI có cho biết nguyên nhân khác quoting không?
10. **Rà soát an toàn:** tránh in token, tránh lệnh ghép từ dữ liệu không tin cậy và xác minh nguồn chương trình.

Một lỗi quan trọng là **in câu lệnh dự định chạy** rồi mặc định đó là bằng chứng chương trình đã nhận đúng. Câu lệnh được ghép thành văn bản không nói lên chính xác số phần tử argv cuối cùng.

## 21. Bài tập thực hành

**Bài 1 — Phân biệt dữ liệu và mã.** Với `file='Báo cáo cuối kỳ.txt'`, giải thích vì sao `command_text="tool --input $file"` không còn lưu rõ ranh giới đối số. Viết lại bằng mảng Bash.

**Bài 2 — Dấu nháy trong biến.** Tạo một chuỗi `'python3 script.py "a b"'` rồi thử mở rộng nó không quote trong Bash. Vì sao các dấu nháy bên trong biến không bảo toàn `a b` thành một đối số?

**Bài 3 — Bẫy của eval.** Giải thích khác nhau giữa mở rộng `$value` và gọi `eval "$value"` khi giá trị chứa dấu `;`. Không dùng dữ liệu không tin cậy trong thí nghiệm.

**Bài 4 — Mảng và đối số rỗng.** Dùng `inspect_args.py` để kiểm tra mảng Bash gồm `'a b'`, `''` và `'*.csv'`. Dự đoán số phần tử, sau đó chạy để đối chiếu.

**Bài 5 — Chuyển tiếp đối số.** Viết wrapper Bash chỉ thêm một cờ `--verbose` rồi chuyển toàn bộ đối số người gọi bằng `"$@"`. So sánh kết quả với `"$*"`.

**Bài 6 — PowerShell.** Dùng `$arguments = @('--name', 'Minh Anh')` và `& python @arguments` (bổ sung script Python đúng vị trí) để kiểm tra chương trình con nhận bao nhiêu đối số.

**Bài 7 — Start-Process.** Giải thích vì sao việc đặt các chuỗi vào `-ArgumentList` không tự bảo đảm ranh giới argv trong mọi phiên bản/nền tảng. Nêu tình huống nên ưu tiên `&` và tình huống cần API tiến trình nâng cao.

**Bài 8 — Python subprocess.** Viết lệnh `subprocess.run` với một danh sách chứa đường dẫn có dấu cách và đối số rỗng, `shell=False`, `check=True`. Giải thích lợi ích so với chuỗi dùng `shell=True`.

**Bài 9 — Đối số bắt đầu bằng dấu trừ.** Đưa tên tệp `-draft.txt` vào `cat`. Vì sao quoting chưa đủ? Khi nào có thể dùng `--` hoặc đường dẫn `./-draft.txt`?

**Bài 10 — Pipeline và chuyển hướng.** Viết lệnh Bash gọi chương trình từ mảng đối số, chuyển stdout sang một tệp và stderr sang tệp khác. Phân biệt các toán tử shell với đối số thực.

**Bài 11 — Bảo mật và log.** Một wrapper nhận cả đường dẫn báo cáo và token truy cập. Phân tích rủi ro nếu in toàn bộ lệnh hoặc mọi biến môi trường vào log. Đề xuất cách kiểm tra đối số mà không làm lộ token.

**Bài 12 — Tình huống IDE/CI.** Wrapper chạy được trong terminal nhưng thất bại trong CI. Hãy lập quy trình xác định chương trình thực thi, `PATH`, CWD, danh sách đối số, môi trường và mã thoát trước khi quyết định sửa quoting.

## 22. Ghi nhớ

- **Chương trình và đối số là dữ liệu có cấu trúc, không phải một câu văn cần shell đoán cách tách.**
- **Bash:** dùng mảng và `"${args[@]}"`; dùng `"$@"` để chuyển tiếp đối số một cách nguyên vẹn.
- **PowerShell:** dùng mảng, toán tử `&` và splatting; lưu ý khác biệt khi truyền đối số native giữa các phiên bản.
- **Python:** ưu tiên `subprocess.run([program, arg1, ...], shell=False)`; không ghép lệnh thành chuỗi rồi bật `shell=True` với dữ liệu không tin cậy.
- **Không dùng `eval` hoặc `Invoke-Expression` để “sửa lỗi quoting”.** Hai cách này yêu cầu phân tích lại dữ liệu như mã.
- **Dấu nháy xuất hiện trong giá trị biến không tự trở thành cú pháp quoting của Bash.**
- **Danh sách đối số đúng không xóa mọi rủi ro:** ứng dụng có thể hiểu `-draft.txt` là tùy chọn, hoặc áp dụng wildcard theo logic riêng.
- **Biến môi trường, stdin/stdout/stderr và mã thoát là các kênh khác nhau**, không nên nhồi tất cả vào chuỗi lệnh.
- **Chẩn đoán bằng giá trị argv thực tế ở chương trình nhận**, thay vì chỉ nhìn lệnh đã ghép thành văn bản.

Khi giữ chương trình, đối số và môi trường thành những cấu trúc riêng biệt, script sẽ dễ đọc, ít lỗi với ký tự đặc biệt và đường dẫn có khoảng trắng, đồng thời an toàn hơn khi chạy qua Bash, PowerShell, IDE, CI/CD hoặc ứng dụng điều phối tiến trình.
