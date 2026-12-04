# Chèn lệnh qua chuỗi ghép và nhiều lớp phân tích

## 1. Vấn đề cốt lõi: khi dữ liệu bị biến thành cú pháp lệnh

Một ứng dụng cần gọi công cụ bên ngoài để xử lý tên file. Lập trình viên viết câu lệnh bằng cách nối chuỗi:

```python
# VÍ DỤ KHÔNG AN TOÀN — không dùng với dữ liệu thực tế.
# command = "file-tool --input " + filename
# subprocess.run(command, shell=True)
```

Nếu `filename` đến từ người dùng, file cấu hình không đáng tin, nội dung API, tên nhánh Git hoặc biến của CI, những ký tự có ý nghĩa với shell có thể biến một **tham số dữ liệu** thành **một phần chương trình**. Đây là bản chất của **chèn lệnh (*command injection*)**.

Vấn đề khó hơn khi cùng một chuỗi đi qua **nhiều lớp phân tích**: ứng dụng ghép text, shell cục bộ phân tích, Docker/SSH nhận tham số, shell trong máy/container từ xa phân tích lần nữa, rồi chương trình đích tự phân tích options và paths. Quote đúng ở một lớp có thể không còn đúng ở lớp khác.

Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, ta đã cần phân biệt shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Ở chương **Bảo mật**, bài này dùng những khái niệm đó để giải thích **vì sao ghép chuỗi lệnh rủi ro, cách nhận diện ranh giới mã/dữ liệu và cách thiết kế lời gọi an toàn, có thể kiểm tra** trong Bash, PowerShell, CMD, ngôn ngữ ứng dụng, Docker, SSH và CI.

### 1.1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích chèn lệnh là gì và khác gì với **option injection**, **path traversal** hay một lệnh đơn giản báo lỗi cú pháp.
- Xác định **nguồn không tin cậy**, nơi chuỗi được ghép và lớp parser có quyền chuyển text thành lệnh.
- Phân biệt **shell command string**, **executable + danh sách arguments**, **environment** và **stdin**.
- Phát hiện sai lầm khi dùng `eval`, `sh -c`, `bash -c`, `cmd /c`, `powershell -Command` hoặc các API mặc định khởi chạy shell.
- Phân tích chèn lệnh khi dữ liệu đi qua **hai hoặc ba shell** và các định dạng trung gian như YAML, JSON, Makefile, CI configuration.
- Sử dụng cách gọi chương trình trực tiếp trong Python, Node.js, .NET và các script shell/PowerShell khi có thể.
- Biết giới hạn của `shlex.quote`, `--`, quote trong Bash, PowerShell và Windows native argument parsing.
- Thiết kế validation, quyền tối thiểu, logging, timeout và kiểm thử có bằng chứng mà không gây tác dụng phụ phá hoại.

### 1.2. Ba câu hỏi quyết định

Trước khi gọi một lệnh được xây từ dữ liệu bên ngoài, hãy hỏi:

1. **Ai tạo dữ liệu?** Người dùng, repository, biến môi trường, file do dịch vụ khác ghi, hay một hằng số do ứng dụng kiểm soát?
2. **Ai phân tích nó?** Shell, ngôn ngữ lập trình, client SSH/Docker, YAML/JSON processor, CMD/PowerShell, hoặc chính CLI đích?
3. **Dữ liệu có được đưa vào vị trí tạo cú pháp hay chỉ là một argument?** Một đường dẫn có thể chứa khoảng trắng, dấu nháy hoặc dấu chấm phẩy nhưng vẫn phải được xử lý như **một giá trị**, không phải câu lệnh mới.

**Quy tắc quan trọng nhất:** khi chỉ cần gọi một executable với tham số, hãy **truyền executable và arguments riêng biệt**, tránh tạo một shell program bằng phép nối chuỗi. Khi thật sự cần shell, giữ **phần mã shell cố định và có kiểm soát**, truyền dữ liệu qua các tham số/luồng riêng.

## 2. Mô hình các lớp phân tích cú pháp

Một chuỗi có thể đi qua nhiều “người đọc”. Mỗi tầng sử dụng quy tắc riêng cho quote, escape, expansion và special characters.

```mermaid
flowchart TD
    A["Dữ liệu đầu vào: path / branch / query"] --> B["Ứng dụng tạo cấu trúc lời gọi"]
    B --> C{"Lời gọi tạo shell command string?"}
    C -->|"Không"| D["OS/runtime: executable + arguments"]
    C -->|"Có"| E["Shell 1: parse quote, expansion, operators"]
    E --> F{"Có SSH/CI/Docker hoặc shell khác?"}
    F -->|"Có"| G["Lớp trung gian và shell 2, 3..."]
    F -->|"Không"| D
    G --> D
    D --> H["Executable parse flags, paths, input"]
    H --> I["Tác vụ + stdout/stderr/exit status"]
```

### 2.1. Một tầng parse có thể thêm quyền diễn giải

Một hệ điều hành không tự biến ký tự `|` trong một argument thành pipeline. **Shell** hoặc chương trình thực thi nó mới có thể làm vậy. Ví dụ gọi trực tiếp:

```text
executable: /usr/bin/printf
argv[1]:    %s\n
argv[2]:    hello; another-command
```

Chuỗi `hello; another-command` chỉ là dữ liệu nếu `printf` nhận nó làm argument thông thường. Nhưng nếu lập trình viên ghép nó vào một chuỗi `sh -c "..."`, dấu `;` có thể trở thành **dấu ngăn cách lệnh**.

### 2.2. Ranh giới tin cậy cần rõ ràng

| Vị trí | Ví dụ | Câu hỏi bảo mật |
| --- | --- | --- |
| Input bên ngoài | Tên file tải lên, branch name, query | Có thể chứa ký tự tạo cú pháp không? |
| Shell command string | `"tool " + value` | Có đang biến dữ liệu thành mã shell? |
| Argument list | `["tool", value]` | Có giữ được một argument nguyên vẹn? |
| Environment | `APP_INPUT=value` | Tool có đọc env như dữ liệu hay lại đưa qua `eval`? |
| File cấu hình | YAML/JSON/Makefile | Có thêm lớp interpolation hoặc command evaluation? |
| Remote execution | SSH, Docker, CI runner | Có một shell phía xa phân tích lần nữa? |
| CLI parser | `--input`, `--`, response files | Chuỗi bắt đầu bằng `-` có thể đổi options không? |
| Filesystem | path, symlink, mount | Đường dẫn có trỏ ra ngoài vùng được phép không? |

Một lớp truyền arguments đúng cách **giảm rủi ro shell injection**, nhưng không loại bỏ mọi nguy cơ khác: executable có thể đọc file ngoài phạm vi, thực thi plugin, giải nén ghi đè path hoặc tự mở script theo option được truyền.

### 2.3. Phân tích một chuỗi không phải hành động vô hại

Tùy shell, các toán tử như `;`, `&&`, `||`, `|`, `>`, `$()`, backticks, quote và line break có thể thay đổi **cấu trúc chương trình**. Trong CMD, `&`, `|`, `<`, `>`, `%VAR%` và các quy tắc escape khác có thể tạo hiệu ứng tương đương ở mức command processor.

Đối với PowerShell, pipeline có thể truyền **object**, còn cách trích dẫn và variable expansion khác Bash. Không thể lấy một “danh sách ký tự nguy hiểm chung” rồi cho phép mọi ký tự còn lại mà không quan tâm shell nào đang xử lý.

### 2.4. Từ “quote” có thể đề cập nhiều cơ chế khác nhau

- **Quote trong mã nguồn Python/JavaScript/C#:** chỉ quy định cách tạo *string object* của ngôn ngữ.
- **Quote trong JSON/YAML:** giúp parse định dạng dữ liệu, không bảo đảm mọi byte sẽ thành một argument ở lớp sau.
- **Quote shell host:** bảo vệ một command line khi người dùng gõ từ terminal.
- **Quote shell từ xa:** bảo vệ script mà SSH hoặc runtime chuyển sang interpreter phía xa.
- **Quote option/file parser của chương trình đích:** có thể là cú pháp hoàn toàn riêng.

Vì vậy, việc có hai dấu `"` quanh một biến trong source code **không chứng minh** ứng dụng đã tránh chèn lệnh.

## 3. Cơ chế lỗi cơ bản: ghép chuỗi rồi yêu cầu shell chạy

### 3.1. Một ví dụ an toàn để quan sát lỗi thiết kế

Đoạn dưới chỉ xây câu lệnh để **in ra**, không thực thi chuỗi bị ghép:

```python
user_text = "report one.txt; printf DEMO_MARKER"
command = "printf 'Input: %s\\n' " + user_text

print("Constructed shell program:", repr(command))
```

Nhìn thấy `;` xuất hiện **sau một giá trị file có khoảng trắng**, bạn có thể phân tích rằng nếu chuỗi này bị đưa vào `sh -c`, shell có thể coi phần sau là câu lệnh khác. Mục đích bài tập là **nhận diện ranh giới bị phá**, không thực hiện hành động nguy hiểm.

Ở đây dữ liệu có ý nghĩa nghiệp vụ là **một giá trị văn bản**. Đáng ra program phải truyền nó thành một argument hoặc gửi qua stdin.

### 3.2. Tại sao `shell=True` là một quyết định bảo mật?

Trong Python:

```python
# CÁCH NGUY HIỂM nếu filename chưa tin cậy:
# subprocess.run("file-tool --input " + filename, shell=True)
```

`shell=True` yêu cầu **một shell** phân tích command string. Với dữ liệu được nối trực tiếp, lập trình viên không thể bảo đảm `filename` chỉ đóng vai trò path.

Mẫu gọi trực tiếp:

```python
import subprocess

# "file-tool" là ví dụ. Chỉ gọi nếu đã xác minh executable thực sự.
argv = ["/opt/trusted/bin/file-tool", "--input", filename]
# subprocess.run(argv, shell=False, check=True, timeout=10)
```

Trong dạng này, giá trị `filename` được truyền như một phần tử argument riêng, không tự hình thành shell operator. Cú pháp này không tự cho phép gọi mọi chương trình từ dữ liệu tùy ý: executable path phải được kiểm soát.

### 3.3. Shell injection và một lệnh hợp lệ nhưng có option nguy hiểm

Giả sử không có shell, nhưng argument do người dùng nhập lại là `--overwrite-all`. Nếu CLI đích dùng nó như một **option**, hành vi có thể thay đổi dù không có `;` hay `$()`.

Đó là **option/argument injection**, khác với shell injection. Cách xử lý phụ thuộc hợp đồng CLI: giới hạn những option được phép, dùng `--` để kết thúc option parsing **nếu công cụ hỗ trợ**, hoặc truyền path qua một trường input được công cụ bảo đảm là dữ liệu.

### 3.4. Phân biệt nội dung không đáng tin và nguồn đáng tin

Không phải chỉ text do “khách hàng bên ngoài” mới nguy hiểm:

- Tên nhánh/tag Git trong repository công khai.
- Filename do người dùng tải lên hoặc file được giải nén.
- Environment variable trong CI được set từ workflow.
- Commit message/PR title từ người đóng góp.
- Nội dung một webhook, CSV hay JSON từ hệ thống thứ ba.
- Giá trị đọc từ config file bị thay bởi user khác.

Một chương trình có thể vô tình **nâng quyền** cho dữ liệu đó khi ghép nó vào lệnh chạy bởi service account, CI runner hoặc Docker daemon có quyền mạnh.

## 4. Bash/POSIX shell: hiểu đúng thứ tự parse, expansion và quoting

Quoting trong shell không chỉ là “bao text giữa hai dấu nháy”. Shell có các giai đoạn đọc cú pháp, mở rộng tham số, chia từ, globbing và thực thi. Phân biệt **một biến được mở rộng trong script đã parse** với **một chuỗi mới được đưa vào shell để parse từ đầu** là nền tảng để tránh kết luận sai.

### 4.1. Quote đúng giúp giữ nguyên một argument

```bash
#!/usr/bin/env bash

filename='My report; extra text.txt'
printf 'Input: <%s>\n' "$filename"
```

Đây là ví dụ an toàn: `"$filename"` trở thành **một argument**, kể cả có dấu cách hay `;`. Trong Bash, dấu `;` phát sinh từ **parameter expansion** không tự biến thành toán tử phân tách lệnh trong chính câu lệnh đã được shell parse trước đó.

**Điểm rất dễ nhầm:** nội dung của một biến chứa `;` **không tự gây command injection chỉ vì xuất hiện trong `"$variable"`**. Nguy cơ lớn xuất hiện khi code **tạo một lệnh shell mới để parse lại**, ví dụ qua `eval` hoặc `sh -c` có chuỗi ghép.

### 4.2. Bỏ quote có thể gây word splitting và pathname expansion

```bash
filename='My report.txt'

# KHÔNG NÊN: $filename có thể bị tách thành nhiều từ.
# file-tool --input $filename

# TỐT HƠN: một argument dữ liệu.
# file-tool --input "$filename"
```

Trong shell, một biến không quote có thể bị chia từ theo `IFS` và globbing theo pattern. Điều đó có thể làm chương trình nhận **sai số lượng arguments**, hoặc làm giá trị bắt đầu bằng `-` bị CLI parser hiểu như option.

Không tự kết luận cứ **word splitting** là **chạy thêm lệnh shell**; các token sinh ra từ expansion không tự được diễn giải lại thành operators shell. Nhưng các arguments sai vẫn có thể gây lỗi hoặc hành vi không mong đợi ở chương trình đích.

### 4.3. `eval` tạo một vòng parse mới

```bash
#!/usr/bin/env bash

message='one; printf SECOND_MARKER'

# KHÔNG THỰC THI:
# eval "printf 'Message: %s\n' $message"

# Thay bằng:
printf 'Message: %s\n' "$message"
```

`eval` lấy kết quả ghép/expansion rồi **phân tích lại như source code của shell**. Khi đó dấu `;`, command substitution, redirect hay toán tử khác có thể được xử lý ở **vòng parse thứ hai**, dù ban đầu chúng nằm trong dữ liệu.

Không dùng `eval` để “sửa” các path có dấu cách. Nếu cần nhiều arguments, dùng mảng Bash hoặc positional parameters.

### 4.4. `bash -c` / `sh -c` tạo một parser mới

Vấn đề tương tự khi ta tạo command string:

```bash
#!/usr/bin/env bash

user_text='demo; printf SECOND_MARKER'

# KHÔNG CHẠY: biến bị ghép vào script mới để bash parse.
# bash -c "printf 'Input: %s\n' $user_text"

# AN TOÀN: mã lệnh cố định, dữ liệu truyền qua argv.
bash -c 'printf "Input: <%s>\n" "$1"' _ "$user_text"
```

Ở bản an toàn:

- `'printf ... "$1"'` là **mã shell cố định** do lập trình viên viết.
- `_` là giá trị `$0` cho script `bash -c`.
- `"$user_text"` được shell ngoài truyền thành **một argument**.
- `"$1"` trong shell bên trong vẫn là dữ liệu, không tự thực thi dấu chấm phẩy.

Trong `sh -c 'SCRIPT' NAME ARG1 ARG2` cũng có nguyên tắc tương tự: argument đầu sau script là `$0`, sau đó tới `$1`, `$2`. Điều này tránh làm mất argument đầu do hiểu sai vị trí.

### 4.5. Một command không có shell vẫn có thể nhận ký tự đặc biệt

Với:

```bash
printf '%s\n' 'x; y | z && $(command)'
```

single quotes là cú pháp **shell của phiên đang chạy** để tạo **một argument literal**. Program `printf` không biến ký tự đó thành pipeline hay command substitution. Khi chuyển cùng argument cho một API process dạng mảng, không cần “bê nguyên hai dấu quote” vào giá trị string.

Ví dụ trong Python:

```python
value = "x; y | z && $(command)"
argv = ["/usr/bin/printf", "%s\\n", value]
# Không thêm hai dấu quote kiểu shell vào value.
```

Nếu thêm `"'"+value+"'"` như dữ liệu rồi gọi trực tiếp, dấu nháy có thể trở thành một phần nội dung thật mà executable nhận được.

### 4.6. Mảng Bash giữ ranh giới tham số

```bash
#!/usr/bin/env bash
input='data with spaces.csv'
output='report;v2.json'

args=(--input "$input" --output "$output")

# Chỉ dùng sau khi xác minh executable.
# /opt/trusted/bin/converter "${args[@]}"

printf 'arg: <%s>\n' "${args[@]}"
```

Mỗi phần tử của `"${args[@]}"` được giữ như **một argument riêng** khi quote đúng. Không dùng `${args[*]}` hoặc `$args` tùy tiện để tạo “một chuỗi command”.

Nếu cần chuyển nguyên các arguments đã nhận sang chương trình khác:

```sh
#!/bin/sh
# Khi chương trình thực tế đã được xác minh:
# exec /opt/trusted/bin/my-tool "$@"
```

POSIX `"$@"` giữ đúng số lượng và ranh giới arguments mà caller đã đưa vào.

### 4.7. Redirect/pipeline là mã của shell, không phải dữ liệu argument

Lệnh:

```bash
printf '%s\n' "$input" > "$output_file"
```

có `>` **trong source code cố định** của shell, còn `"$output_file"` là một path. Điều này có thể là cách dùng hợp lệ khi đường dẫn đã được kiểm soát, nhưng vẫn phải kiểm tra:

- Path có nằm trong thư mục được phép không?
- File có phải symlink/đang thuộc người khác không?
- Lệnh redirection có thể ghi đè file hiện có không?
- Process đang chạy dưới user/quyền nào?

Quote đúng ngăn **shell splitting**, không bảo đảm redirection không xóa/ghi đè dữ liệu sai mục tiêu.

## 5. PowerShell: expression, arguments và việc diễn giải chuỗi lần nữa

PowerShell có **command mode**, **expression mode**, call operator `&`, string interpolation và pipeline object. Các quy tắc này khác Bash và CMD.

### 5.1. Biến string không tự trở thành câu lệnh

```powershell
$value = 'hello; Write-Output SECOND_MARKER'
Write-Output $value
```

Đoạn này chỉ ghi **nội dung string** vào Success stream. Dấu `;` nằm trong string không tự tạo thêm một câu lệnh PowerShell.

Một chương trình sai lại làm:

```powershell
$userInput = 'hello; Write-Output SECOND_MARKER'

# KHÔNG CHẠY trên dữ liệu không tin cậy:
# Invoke-Expression ("Write-Output " + $userInput)
```

`Invoke-Expression` diễn giải string như **PowerShell code**. Đó chính là vòng parse mới làm dữ liệu có cơ hội thành cú pháp.

### 5.2. Call operator `&` không phải `Invoke-Expression`

```powershell
$exe = 'whoami.exe'
& $exe
```

Trên Windows có `whoami.exe`, lệnh này chạy executable được chỉ định. `&` không có nghĩa “đọc mọi ký tự trong một string rồi thực thi như nguyên dòng PowerShell command”.

Nếu:

```powershell
$wholeCommand = 'whoami.exe /user'
# & $wholeCommand
```

PowerShell có thể tìm một command có **tên bằng cả string chứa khoảng trắng**, thay vì tự parse `/user` như argument. Đừng đổi sang `Invoke-Expression $wholeCommand` chỉ để sửa lỗi ấy; hãy giữ **executable và arguments tách riêng**.

### 5.3. Truyền arguments bằng splatting

```powershell
$exe = 'whoami.exe'
$argv = @('/user')

& $exe @argv
$code = $LASTEXITCODE
Write-Output "Exit code: $code"
```

`@argv` splat các phần tử array thành arguments theo cơ chế của PowerShell. Cần nhớ **PowerShell gọi native executable trên Windows** có quy tắc chuyển arguments xuống command line của OS phụ thuộc phiên bản/setting; một chương trình native với parser không chuẩn có thể diễn giải quote khác runtime.

Vì vậy, **splatting là cách tổ chức tham số rõ ràng**, không phải chứng nhận mọi executable Windows sẽ tự parse bất kỳ dữ liệu nào đúng như mô hình POSIX `argv`.

### 5.4. Expansion trong string PowerShell và dấu nháy

```powershell
$name = 'team; Write-Output MARKER'

Write-Output "Value: $name"
Write-Output 'Value: $name'
```

Double-quoted string thường mở rộng `$name` thành nội dung text; single-quoted string giữ `$name` literal. Nhưng **nội dung của biến được mở rộng trong string không tự trở thành PowerShell source mới** nếu không có một hành động parse/evaluation khác.

Rủi ro xuất hiện khi string đã ghép được đưa vào:

- `Invoke-Expression`.
- `powershell -Command <string>` / `pwsh -Command <string>` được xây từ dữ liệu.
- `cmd /c <string>`.
- Một chương trình khác được thiết kế để diễn giải script.

### 5.5. Native process APIs và `Start-Process -ArgumentList`

`Start-Process` cho phép gọi executable, nhưng `-ArgumentList` có thể cần quan tâm tới cách arguments được ghép/thực thi trên Windows. Không nên xem mọi cách truyền mảng cho `Start-Process -ArgumentList` là bảo đảm tách argument hoàn hảo cho mọi chương trình nhận đường dẫn có dấu quote/khoảng trắng.

Khi cần kiểm soát ranh giới arguments theo API .NET hiện đại, có thể dùng `System.Diagnostics.ProcessStartInfo.ArgumentList` với `UseShellExecute=false` (và thử trên chương trình đích). Mô hình C#/.NET sẽ được trình bày ở phần sau.

### 5.6. `$LASTEXITCODE` và lỗi không chạy được

Khi gọi native executable bằng `&`, hãy lưu `$LASTEXITCODE` **ngay sau lệnh** nếu cần status của nó. Không dùng biến status cũ để báo rằng một lời gọi thất bại **trước khi process được tạo**.

Việc stdout/stderr chứa text nào **không tự quyết định** có command injection hay không. Phải kiểm tra **command thực sự đã chạy**, arguments thực tế và status/error của các tầng.

### 5.7. Khi quyền thực thi cao hơn nguồn dữ liệu

Một PowerShell script chạy bởi Administrator hoặc service account không nên lấy dữ liệu user rồi `Invoke-Expression`. Lỗi chèn lệnh khi ấy không chỉ là “in thêm text” mà có thể dẫn đến thực thi với **quyền của script**. Quyền tối thiểu và cấu trúc gọi trực tiếp là hai lớp bảo vệ bổ sung cho nhau.

## 6. CMD/batch: dấu phân cách, mở rộng biến và parse thêm lần

Trên Windows, CMD sử dụng quy tắc khác Bash/PowerShell. Batch file `.bat`/`.cmd` được diễn giải bởi command processor; một số process API có thể tự đi qua CMD khi khởi chạy batch trên Windows.

### 6.1. Metacharacters không thể được xử lý như ký tự thường

Trong một CMD command string, các dấu như `&`, `|`, `<`, `>`, parentheses và cách thoát bằng `^` có thể có ý nghĩa cú pháp. Biến `%VAR%` được mở rộng theo giai đoạn phân tích CMD; với **delayed expansion**, cú pháp `!VAR!` có thêm quy tắc ở thời điểm thực thi.

Ví dụ lỗi thiết kế:

```bat
@echo off
rem KHÔNG DÙNG với input chưa tin cậy:
rem cmd /c "echo %UNTRUSTED_VALUE%"
```

Vấn đề không được giải quyết bằng cách “bao double quotes một lần” mà không hiểu lớp shell đang parse, số lần expansion và nơi giá trị được gắn vào.

### 6.2. `CALL` có thể làm một dòng được mở rộng lại

Trong CMD batch, `CALL` không chỉ là gọi chương trình con; nó có thể liên quan thêm một lượt xử lý/mở rộng của command line. Khi dữ liệu không tin cậy có thể đi vào cấu trúc ấy, ranh giới ký tự dữ liệu và cú pháp cần được xem xét cẩn thận.

**Không dùng `CALL` hoặc `cmd /c` như mẹo tổng quát để “chạy được chuỗi lệnh có dấu cách”**. Khi cần gọi executable `.exe`, ưu tiên API tạo process trực tiếp; khi buộc chạy batch, xem riêng quy tắc quote và một API/wrapper đáng tin đã được kiểm chứng.

### 6.3. `%ERRORLEVEL%` không thay thế đánh giá việc thực thi

CMD có cơ chế quan sát status như `ERRORLEVEL`, nhưng exit code của một batch wrapper hoặc CMD process có thể khác status của **lệnh đầu tiên** trong chuỗi phức tạp. Nếu đưa untrusted input vào một chuỗi `cmd /c`, một status “thành công” cũng không chứng minh chỉ có command được phép đã chạy.

### 6.4. Nguyên tắc phòng vệ trên Windows

1. Không biến một command string ghép từ user input thành `cmd /c`.
2. Ưu tiên executable path đáng tin và API arguments rõ; không chọn executable từ giá trị không tin cậy.
3. Xem batch/CMD là **một ngôn ngữ scripting riêng**, không áp `shlex.quote` hoặc escaping Bash.
4. Kiểm tra đường dẫn, lựa chọn user/workdir, quyền file và launcher.
5. Với dữ liệu khó truyền qua command line, ưu tiên file/input protocol được tool thiết kế thay vì các chuỗi CMD lồng nhau.

## 7. API gọi process: ưu tiên executable và arguments riêng

Một ứng dụng thường không cần một shell để gọi công cụ khác. Nó cần **khởi chạy executable đã chọn**, truyền các arguments như dữ liệu, đặt working directory/environment và lấy stdout, stderr, exit status. Nhiều runtime hỗ trợ thao tác đó mà **không yêu cầu tạo shell program**.

### 7.1. So sánh tư duy

| Cách biểu diễn | Mục đích | Nguy cơ cần xem |
| --- | --- | --- |
| `"tool --input " + userValue` | Tạo một string giống lệnh shell | Nếu qua shell, data có thể thành cú pháp |
| `["tool", "--input", userValue]` | Gọi chương trình với argument riêng | Không có shell ngầm; vẫn phải kiểm tra CLI parser/path |
| `["sh", "-c", fixedCode, "sh", userValue]` | Cần shell cho mã **cố định** | Data phải đi qua positional parameter, không ghép vào fixedCode |
| Gửi data vào stdin | Dùng protocol input của tool | Cần framing/EOF, bảo mật và giới hạn byte |
| Gửi data qua environment | Cấu hình runtime cho tool | Không bảo mật tuyệt đối; tool có thể lại eval env |
| Dùng script file được kiểm soát | Một workflow nhiều bước | Script cần tin cậy, validate args, tránh sửa đổi ngoài ý muốn |

**Không có cơ chế truyền input nào an toàn vô điều kiện.** Phải chọn đúng theo hợp đồng của công cụ và quyền của process.

### 7.2. Python: dùng `subprocess.run` với argument list

Ví dụ **chạy được bằng Python 3** mà không cần một executable thứ ba: parent gọi một Python child để in lại arguments đúng như chúng được nhận.

```python
import subprocess
import sys

untrusted_text = "report A; printf SECOND_MARKER"
child = (
    "import json, sys; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

completed = subprocess.run(
    [sys.executable, "-c", child, untrusted_text],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="strict",
    check=True,
    timeout=5,
)

print(completed.stdout.strip())
```

Kết quả về ý tưởng:

```json
["report A; printf SECOND_MARKER"]
```

Mảng `sys.argv[1:]` của child chỉ có **một phần tử**, không có một process `printf` thứ hai được parent tự tạo. Trong ví dụ, chuỗi Python ở `-c` là **mã cố định do lập trình viên viết**, không được xây từ dữ liệu người dùng.

Đường dẫn `sys.executable` chọn đúng interpreter đang chạy parent; ví dụ không phụ thuộc một tên `python` trên PATH.

### 7.3. Python: `shell=False` là mặc định nhưng vẫn cần rõ đích

```python
import subprocess

def run_checked_tool(executable: str, source_path: str) -> None:
    subprocess.run(
        [executable, "--input", source_path],
        shell=False,
        check=True,
        timeout=30,
    )
```

Đây là **hàm minh họa**, không tự gọi tool. Hàm chỉ an toàn trong phạm vi:

- `executable` đã được cấp từ **allowlist hoặc đường dẫn đáng tin**; không cho user tùy ý chọn executable.
- Tool thật có option `--input` với ngữ nghĩa đã được xác minh.
- `source_path` được validate theo phạm vi filesystem và nghiệp vụ.
- Caller xử lý `OSError` khi không spawn được, `CalledProcessError` khi child exit nonzero và `TimeoutExpired` khi timeout.

Không tự đổi `shell=False` thành `shell=True` để “sửa” một lỗi đường dẫn có khoảng trắng.

### 7.4. Khi cần shell, Python vẫn có thể gửi dữ liệu như argument

```python
import subprocess
import sys

user_value = "hello; this stays data"
script = 'printf "Input: <%s>\\n" "$1"'

result = subprocess.run(
    ["/bin/sh", "-c", script, "sh", user_value],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    check=True,
    timeout=5,
)
print(result.stdout.strip())
```

Ví dụ này dành cho hệ POSIX **có `/bin/sh` và `printf` shell builtin thông dụng**. `script` không chứa dữ liệu chưa tin cậy; `user_value` được truyền thành `$1`.

Đây là **gọi shell một cách tường minh**, không phải lý do phải dùng shell cho một lệnh chỉ in giá trị. Dùng subprocess dạng list gọi executable trực tiếp vẫn là cách ưu tiên nếu không cần shell syntax.

### 7.5. Cẩn thận với `shell=False` khi gọi batch trên Windows

Windows `.bat`/`.cmd` là **script của CMD**, không phải executable native hoạt động giống một binary `.exe`. Tùy Windows/runtime/cách tạo process, batch có thể được thực thi thông qua shell/command processor, kể cả khi API nhìn như không tự bật shell.

Vì vậy, **không suy rằng mọi path `.bat` đều tránh hoàn toàn lớp CMD chỉ nhờ `shell=False`**. Với dữ liệu chưa tin cậy:

1. Ưu tiên gọi một executable `.exe`/program thực sự có API arguments rõ.
2. Nếu bắt buộc gọi batch, dùng cơ chế được tài liệu runtime/Windows hỗ trợ để quote và validate theo **CMD**, thử với các ký tự đặc biệt đúng môi trường.
3. Không ghép payload tùy ý thành `cmd /c`.

Các thư viện có thể phải xử lý quy tắc Windows command-line string dù bạn truyền mảng arguments. Không có một quote function duy nhất phù hợp mọi parser native.

## 8. Node.js, .NET, Go, Java: nhận diện API nào tạo shell

Khác nhau giữa các ngôn ngữ chủ yếu ở API, nhưng nguyên tắc thiết kế giống nhau: **đừng tạo một chuỗi script từ input người dùng chỉ để gọi một binary**.

### 8.1. Node.js: `exec` khác `spawn` và `execFile`

```javascript
const { spawn } = require('node:child_process');

const input = 'hello; printf SECOND_MARKER';
const childCode =
  "process.stdout.write(JSON.stringify(process.argv.slice(1)) + '\\n')";

const child = spawn(process.execPath, ['-e', childCode, input], {
  shell: false,
  stdio: ['ignore', 'pipe', 'pipe']
});

child.stdout.on('data', chunk => process.stdout.write(chunk));
child.stderr.on('data', chunk => process.stderr.write(chunk));
child.on('error', err => console.error('Spawn error:', err.message));
child.on('close', code => console.log('Exit:', code));
```

Với Node hiện đại, `process.execPath` là interpreter của parent; `input` được truyền như **một argument**, còn `childCode` là mã cố định. Giữ cả stdout/stderr được tiêu thụ để không deadlock khi output lớn.

**Tránh:**

```javascript
// Đừng ghép input chưa tin cậy vào lệnh cho shell.
// exec('my-tool --input ' + input, callback);
```

`child_process.exec()` chạy một **shell command string**; `spawn()` và `execFile()` thường phù hợp hơn khi cần executable + arguments, nhưng phải chú ý `shell` option, output buffer, errors và Windows batch caveats.

### 8.2. Node.js: `shell: true` thay đổi ranh giới

Trong `spawn(command, args, {shell:true})`, runtime yêu cầu shell xử lý lời gọi. Cách arguments được quote/ghép qua shell có thể phụ thuộc OS và phiên bản; không dùng tùy chọn này với untrusted inputs nếu không có một lý do thật sự và contract được kiểm chứng.

Không nhầm việc **Node process nhận được argument chứa `;`** với việc shell đã chạy thêm lệnh; hãy kiểm thử cả hai tình huống rõ ràng.

### 8.3. .NET/C#: `ProcessStartInfo.ArgumentList`

```csharp
using System;
using System.Diagnostics;

public static class Example
{
    public static int Run(string trustedExecutable, string userPath)
    {
        var info = new ProcessStartInfo
        {
            FileName = trustedExecutable,
            UseShellExecute = false,
            RedirectStandardInput = false
        };
        info.ArgumentList.Add("--input");
        info.ArgumentList.Add(userPath);

        using var child = Process.Start(info)
            ?? throw new InvalidOperationException("Process did not start.");
        child.WaitForExit();
        return child.ExitCode;
    }
}
```

Đây là **hàm minh họa cho .NET hiện đại** có `ArgumentList`, không gọi một executable cụ thể. Nó giữ danh sách argument ở phía API .NET thay vì tự nối thành một command string.

**Ranh giới Windows:** Windows Process Creation API truyền command line theo cơ chế của OS; runtime phải serialize arguments và executable native có thể tự parse theo các quy tắc khác nhau. Do đó cần **kiểm thử với chính binary đích**, đặc biệt arguments chứa dấu quote/backslash.

**Không dùng `ProcessStartInfo.Arguments = "--input " + userPath`** nếu bạn đang tự xây một string dễ sai ranh giới. `ArgumentList` rõ ý đồ hơn.

### 8.4. Go: `exec.Command` không tự gọi shell

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    userValue := "report A; printf SECOND_MARKER"
    cmd := exec.Command("printf", "%s\n", userValue)
    cmd.Stdin = nil
    cmd.Stdout = os.Stdout
    cmd.Stderr = os.Stderr
    if err := cmd.Run(); err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }
}
```

Ví dụ định hướng cho môi trường có executable `printf` và Go toolchain. `exec.Command(name, args...)` không tự thực hiện shell operators như `|`, `;` trong `userValue`.

**Lưu ý:** executable name `printf` được tìm theo cơ chế PATH/runtime; ở môi trường cần độ tin cậy cao, chọn executable tuyệt đối/allowlist. Với Windows, các chương trình đích vẫn có cách parse command-line riêng; những nhận xét về CMD/batch vẫn phải được xét.

### 8.5. Java: `ProcessBuilder` nhận list

```java
import java.util.List;

class Example {
    static ProcessBuilder buildCommand(String userPath) {
        return new ProcessBuilder(
            List.of("/opt/trusted/bin/tool", "--input", userPath)
        );
    }
}
```

`ProcessBuilder` thể hiện executable và arguments qua danh sách; không tự biến `;` trong `userPath` thành lệnh shell. Đây chỉ là ví dụ xây cấu hình, không start process. Hệ thống thật cần xử lý stdout/stderr đồng thời, exit status, timeout và resource cleanup.

### 8.6. Một phương pháp chọn API

Hỏi: “Tôi có thật sự cần shell operator nào không?” Nếu **không**, hãy chọn API process trực tiếp. Nếu **có**, cân nhắc:

- Có thể thực hiện cùng tác vụ bằng API filesystem, stream, network của ngôn ngữ không?
- Có thể viết **script cố định** rồi truyền arguments/input riêng không?
- Nếu gọi shell `-c`, dữ liệu có bị ghép vào mã shell không?
- Có process nào tiếp tục parse dữ liệu lần nữa không?

Không chọn `shell=True` hoặc `Invoke-Expression` chỉ vì việc quote arguments bằng string đang khó.

## 9. Nhiều lớp phân tích: một giá trị đi qua bao nhiêu parser?

Một câu lệnh được viết trong terminal khác một câu lệnh được lưu trong JSON, được chèn vào YAML, được SSH gửi đến máy khác rồi chạy trong container. Khi **mỗi tầng có thể diễn giải lại ký tự**, rủi ro không chỉ là quên một dấu quote ở một chỗ.

### 9.1. Sơ đồ một chuỗi ba lớp

```mermaid
flowchart TD
    A["Dữ liệu từ request / CI / repository"] --> B["App xây giá trị"]
    B --> C["Shell máy gọi: quote/expansion"]
    C --> D["CLI client: SSH/Docker/CI"]
    D --> E["Chuỗi lệnh chuyển sang môi trường từ xa"]
    E --> F["Shell từ xa: phân tích lần nữa"]
    F --> G["Executable: parse option/path"]
    G --> H["Filesystem/network/quyền thực thi"]
```

**Lỗi thường xảy ra ở ranh giới:** chuỗi đã được quote đúng cho shell cục bộ, nhưng được truyền qua một API tạo **remote shell command string**, khiến tầng từ xa phân tích lại nó.

### 9.2. Đếm tầng parse trước khi thiết kế quoting

| Hành trình | Lớp có thể parse như mã |
| --- | --- |
| Python `subprocess.run([exe,arg])` | Thường không có shell ngầm, nhưng CLI đích parse arguments |
| Bash `tool "$arg"` | Bash host phân tích source cố định; arg đã quote không bị parse lại |
| Bash `sh -c "...$arg..."` | Bash host + shell child phân tích chuỗi script mới |
| Python `shell=True` | Shell do runtime gọi và có thể CLI/parser khác |
| SSH từ terminal | Shell local + giao diện SSH + remote command shell |
| `docker exec ... sh -c ...` | Shell host (nếu có) + Docker client + shell container |
| YAML CI `run: ...` | Interpolation/template + shell runner + CLI được gọi |
| Compose `command` | Compose interpolation + runtime argv + shell chỉ khi yêu cầu |
| PowerShell gọi `cmd /c` | PowerShell parser + CMD parser |
| Batch dùng `CALL` | CMD parser và có thể thêm vòng expansion |

Một parser dữ liệu như YAML **không đồng nghĩa một shell**, nhưng nếu nó có **template interpolation** trước khi script được viết ra, input có thể thay đổi **source code** ở tầng shell phía sau.

### 9.3. Quoting ở tầng trước có thể bị loại bỏ trước tầng sau

Ví dụ host Bash đọc:

```bash
printf '%s\n' "one two"
```

Các dấu `"` thuộc cú pháp Bash host và thường **không nằm trong argument bytes** mà executable nhận. Nếu executable đó lại là một client tạo **chuỗi script** rồi đưa đến shell từ xa, bạn không thể giả định dấu quote ban đầu tự xuất hiện ở remote shell.

Vì thế, **“tôi đã dùng dấu nháy ở terminal” không phải một bằng chứng đủ** cho an toàn ở tầng sau.

### 9.4. Không “escape hết” bằng một hàm chung

Hàm quote đúng cho POSIX shell chưa chắc phù hợp PowerShell/CMD. Escape đúng trong JSON không tự giải quyết shell injection. URL encoding dành cho URL không làm an toàn lệnh shell; HTML escaping dành cho HTML cũng không.

Thay vì tạo một chuỗi bị quote ba lần, hãy **giảm số lần parse**:

- Đưa arguments thành list ở các API hỗ trợ.
- Gửi dữ liệu qua stdin/pipe có protocol rõ.
- Dùng script cố định ở đích, chỉ truyền input qua kênh dữ liệu.
- Tránh build script từ YAML expression chứa nội dung bên ngoài.

### 9.5. Dữ liệu từ parser này có thể làm sai ý nghĩa của parser khác

Ví dụ một file JSON chứa string:

```json
{"filename":"Report A; B.csv"}
```

Parser JSON chỉ biến JSON thành giá trị string `Report A; B.csv`. Nếu ứng dụng lại nối string vào `sh -c`, **độ hợp lệ của JSON không bảo vệ** tầng shell. Validation cấu trúc và boundary mã/dữ liệu là hai yêu cầu khác nhau.

## 10. SSH: shell của máy gọi và shell của máy từ xa

SSH thường là một ví dụ rõ về việc người dùng nghĩ đã quote đúng trên máy mình nhưng **phía từ xa vẫn có thể phân tích chuỗi lệnh**.

### 10.1. Remote command có thể được đưa qua shell từ xa

Một số lời gọi OpenSSH dạng:

```bash
ssh known-host 'printf "Remote command\n"'
```

được client chuyển thành **remote command** và phía server có thể yêu cầu login shell/command interpreter của user thực thi. Hành vi thực tế phụ thuộc SSH client/server, cấu hình account, forced command và OS.

**Không coi `ssh host command arg1 arg2` là một API argv-to-remote-process an toàn mặc định.** Các SSH CLI phổ biến có thể xây một command string từ các arguments cho shell từ xa, nghĩa là boundaries ban đầu có thể không được giữ nguyên.

### 10.2. Ghép path người dùng vào remote command là nguy hiểm

```bash
remote_path='report A; printf SECOND_MARKER'

# KHÔNG CHẠY: remote_path có thể thành cú pháp khi remote shell parse.
# ssh known-host "cat $remote_path"
```

Ngay cả khi bạn đặt quote để vượt qua shell **cục bộ**, shell **từ xa** có thể không nhận đúng ranh giới. Lỗi ở đây nằm ở chỗ dữ liệu được ghép vào **mã remote shell**.

### 10.3. Gửi data bằng stdin qua một command từ xa cố định

Khi tool từ xa chấp nhận dữ liệu từ stdin, có thể dùng:

```bash
value='report A; printf SECOND_MARKER'

# Chỉ chạy khi được phép kết nối đúng host.
# printf '%s\n' "$value" | ssh known-host 'cat'
```

Trong ví dụ này:

- `printf` trên máy gọi tạo **data stream** từ `value`.
- Remote command `cat` là **hằng số**, không chứa giá trị không tin cậy.
- Shell từ xa (nếu được sử dụng) chỉ phải phân tích **mã lệnh cố định**.
- Dữ liệu không tự trở thành script chỉ vì nó có dấu chấm phẩy.

Đây là ví dụ tư duy, không khuyến khích gửi dữ liệu nhạy cảm tới máy không xác minh. Cần xác nhận **SSH host identity, account quyền tối thiểu, timeout, stdin framing và lỗi transport**.

### 10.4. Script từ stdin và data từ stdin có thể xung đột

Một mẫu như:

```bash
ssh known-host 'sh -s' < trusted-script.sh
```

cho shell từ xa **đọc script từ stdin**. Nếu đồng thời muốn gửi data qua stdin, bạn cần một giao thức tách riêng, argument channel đã được thiết kế hoặc file/stream thứ hai. Không tự giả định stdin có thể vừa chứa mã shell vừa chứa arbitrary binary data mà không cần framing.

Khi có dữ liệu người dùng, nên đặt script **đã kiểm soát tại máy đích**, rồi gửi dữ liệu qua stdin tới một command cố định hoặc API từ xa có contract rõ. Dữ liệu quan trọng có thể cần length prefix/checksum.

### 10.5. SSH từ Windows/PowerShell không giống SSH từ Bash

Nếu gõ `ssh` từ PowerShell, **PowerShell** là parser đầu tiên, không phải Bash. Dấu single quote, double quote và native argument passing có quy tắc riêng. Ở phía Linux remote, có thể lại là `sh`/Bash. Ở phía Windows remote có thể là shell khác.

Đừng copy nguyên một “mẫu escape cho SSH” từ Bash sang PowerShell rồi khẳng định vẫn đúng. Giảm vòng parse và test riêng theo cặp **local shell / remote shell**.

### 10.6. Lỗi SSH không phải exit code của tool từ xa trong mọi trường hợp

SSH client có thể báo lỗi không xác thực được, host key sai, mất mạng hoặc remote command không thể khởi chạy. Một exit code của `ssh` vì **lỗi transport** không chứng minh executable phía xa đã chạy và trả đúng mã ấy.

Nếu tác vụ có side effects, không tự retry mù quáng sau mất kết nối. Phải xác minh trạng thái phía xa qua job ID/checkpoint hoặc cơ chế idempotent.

## 11. Docker/container: shell có thể nằm ở host, trong container hoặc cả hai

Docker CLI thường nhận command/arguments, nhưng **shell của terminal host** vẫn có thể xử lý một phần syntax trước khi client chạy. Nếu bạn dùng `sh -c` trong container, có thêm một shell parse lần nữa.

### 11.1. Gọi executable trực tiếp trong container

```bash
# Ví dụ trên host Bash, dùng container tin cậy đang chạy.
docker exec demo-container printf '%s\n' 'A; printf SECOND_MARKER'
```

Host Bash tạo những arguments theo quote; Docker yêu cầu chạy `printf` với argument chứa dấu `;`. Nếu `printf` có sẵn trong container, nó in text; **không có shell container tự thực thi phần sau**.

Không dùng lệnh này trên container production chưa được phép; `demo-container` chỉ là tên minh họa.

### 11.2. Thêm `sh -c` tạo thêm parser

```bash
# Không an toàn nếu nối giá trị user trực tiếp:
# docker exec demo-container sh -c "printf '%s\n' $user_text"

# An toàn hơn: script cố định, input vào $1.
docker exec demo-container sh -c \
  'printf "Input: <%s>\n" "$1"' sh "$user_text"
```

Hình thức an toàn hơn giữ `user_text` thành **argument** của shell được gọi trong container. Đây vẫn là shell thực thi một **script cố định**, không nên tự dựng mã shell từ input.

### 11.3. Một pipe ở host không phải pipe trong container

```bash
docker exec demo-container cat /app/log.txt | grep WARNING
```

Trên Bash host, `grep` được chạy **ở host** và đọc stdout của `docker exec`. Nếu chạy:

```bash
docker exec demo-container sh -c 'cat /app/log.txt | grep WARNING'
```

thì cả `cat` và `grep` được shell **trong container** gọi (nếu chúng có sẵn). Sự khác nhau ảnh hưởng nơi thực thi, quyền truy cập, biến môi trường, locale, exit code và bề mặt injection.

### 11.4. Dockerfile shell form và exec form

```dockerfile
# Shell form, có shell parse:
RUN echo "build" && mkdir -p /opt/demo

# Exec form, không có shell được thêm mặc định:
CMD ["/usr/local/bin/server", "--port", "8080"]
```

`RUN` là bước build, còn `CMD` là runtime default. Không suy shell form và exec form chỉ khác nhau cách viết JSON: chúng có hậu quả về expansion, arguments, PID 1 và xử lý signal.

### 11.5. Compose interpolation và Kubernetes substitution là các lớp riêng

Compose có thể nội suy `$VAR` / `${VAR}` trong cấu hình trước khi tạo container; khi cần giữ dấu `$` để shell container mở rộng, Compose thường hỗ trợ cách escape `$$`. Kubernetes lại có cơ chế `$(VAR_NAME)` trong command/args phù hợp với Pod spec.

Những cú pháp ấy **không giống nhau**, và không đồng nghĩa mọi string command tự có shell. Nếu một giá trị chưa tin cậy được nội suy vào một **script string** thay vì một **argument/env value**, ranh giới injection lại xuất hiện ở lớp tiếp theo.

### 11.6. Image không có shell

Một số image distroless/scratch không chứa `/bin/sh`. Khi đó `sh -c` sẽ thất bại, chứ runtime không tự “tạo shell” cho bạn. Nếu tác vụ chỉ cần executable chính, exec form vừa giảm số lớp parse vừa phù hợp với image tối giản.

**Không cài thêm shell vào image production chỉ để làm cho một câu lệnh ghép chuỗi chạy được.** Chọn cơ chế gọi trực tiếp, logs và diagnostics phù hợp.

## 12. CI/CD và YAML: nội suy template trước khi shell chạy

Workflow CI thường có một lớp **template/interpolation engine**, sau đó runner ghi ra một **shell script** rồi mới chạy. Khi dữ liệu chưa tin cậy được nội suy **trực tiếp vào script source**, nó có thể tạo một lỗi chèn lệnh ngay cả khi lập trình viên chưa từng gọi `eval` trong script.

### 12.1. Một pipeline có nhiều nguồn không tin cậy

Ví dụ nguồn thường xuất hiện trong CI:

- Tên nhánh, tên tag, commit message.
- Tiêu đề hoặc nội dung pull request.
- Đầu vào của workflow do người gọi truyền.
- Giá trị trong file do contributor sửa.
- Biến từ webhook hoặc build metadata.

Runner có thể có **credential, quyền ghi artifact, quyền deploy hoặc quyền tới registry**. Nếu workflow lấy text từ các nguồn trên rồi đưa vào code có quyền cao, rủi ro không còn giới hạn ở việc in thêm một dòng log.

### 12.2. Nội suy trực tiếp vào `run:` có thể đổi source code

Xét một dạng cấu hình GitHub Actions để **phân tích rủi ro**, không phải workflow được khuyên dùng:

```yaml
# KHÔNG DÙNG: một giá trị từ PR được chèn thẳng vào shell source.
steps:
  - name: Unsafe illustration
    run: |
      printf '%s\n' "${{ github.event.pull_request.title }}"
```

Ở những hệ thống có cú pháp expression như vậy, giá trị `title` có thể được nội suy **trước khi shell runner parse script**. Nếu giá trị chứa quote/newline/cú pháp có nghĩa, nội dung shell source có thể thay đổi. Việc nhìn thấy dấu double quotes trong YAML không phải bằng chứng input đã được quote đúng ở **shell runtime**.

Không dùng đầu vào không tin cậy ở vị trí trực tiếp tạo **shell source**, command name, option flag, interpreter selector hoặc file path đặc quyền nếu chưa có thiết kế kiểm soát rõ.

### 12.3. Đưa dữ liệu vào environment thay vì script source

Một hướng an toàn hơn về **ranh giới shell code**:

```yaml
steps:
  - name: Safer handling of PR title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    shell: bash
    run: |
      printf 'PR title: <%s>\n' "$PR_TITLE"
```

Ý tưởng:

1. Expression engine điền giá trị vào **một biến environment** của process theo cơ chế runner.
2. Shell script là **source cố định** đã được review.
3. `"$PR_TITLE"` được dùng như **một argument**, không bị parse lại thành shell operator.

**Giới hạn:** môi trường không tự bảo vệ secrets; data vẫn có thể chứa control characters gây log injection, hoặc khi bị đưa vào `eval`/`bash -c` sẽ lại nguy hiểm. Cần tiếp tục validate và xử lý hiển thị an toàn.

### 12.4. Đây không phải cú pháp của mọi hệ CI

Các biểu thức `${{ ... }}` là ví dụ cho một hệ workflow cụ thể. GitLab CI, Azure Pipelines, Jenkins, CircleCI, GitHub Actions và các hệ khác có **thời điểm nội suy/escaping khác nhau**. Cần đọc hợp đồng của chính runner và phân biệt:

- Biến được engine thay **trước khi tạo script**.
- Biến environment chỉ được shell mở rộng **khi script chạy**.
- Biến được tool đích đọc **sau khi nhận argv/env**.

Đừng suy “cấu hình dùng YAML” nghĩa là các hệ đó có cùng cơ chế bảo vệ.

### 12.5. Makefile và các lệnh gián tiếp

Makefile có **make variables**, recipe lines thường được shell thực thi và các cách expansion khác nhau theo cú pháp Make/implementation.

Ví dụ rủi ro:

```makefile
# Không sử dụng với INPUT chưa tin cậy.
# report:
# 	tool --input $(INPUT)
```

Khi `$(INPUT)` bị đưa vào **recipe text trước khi shell phân tích**, một giá trị chứa cú pháp shell có thể thay đổi recipe. Dùng argument list trong một script an toàn hoặc truyền data qua environment/stdin tới code cố định; nếu phải quote, cần hiểu cả lớp Make và shell, không dùng quote kiểu JSON.

### 12.6. Template engine không phải cơ chế xác thực

Một giá trị đã được render thành script rồi thì rất khó phân biệt **đâu là phần mã do developer viết** và **đâu là dữ liệu do người dùng đưa vào** chỉ bằng việc xem command line text.

Thực tế phòng vệ:

- Chỉ cho template thay **các vị trí dữ liệu**, không thay mã shell.
- Giữ script riêng được code review và các arguments/env được truyền vào.
- Giới hạn quyền của workflow chạy trên PR từ nguồn không tin cậy.
- Không đưa secrets vào những job có thể bị contributor tùy ý sửa mã.
- Tách bước build/test không đáng tin khỏi deploy/release có quyền cao.

### 12.7. Exit code của pipeline không chứng minh script chỉ làm đúng một việc

Một shell script có thể chạy nhiều command rồi trả 0 ở cuối. Vì vậy, một workflow exit 0 không chứng minh user input đã được xử lý thuần túy như dữ liệu. Trong review cần kiểm tra **nguồn dữ liệu, command construction và lớp parser**, không chỉ kiểm tra log “success”.

## 13. Không có shell injection vẫn có option injection

Việc chuyển sang exec/argv là cải thiện quan trọng, nhưng **executable đích vẫn có parser của riêng nó**.

### 13.1. Khi data bắt đầu bằng dấu gạch ngang

Giả sử ứng dụng gọi một lệnh với một filename:

```text
executable: /usr/bin/my-tool
arguments:
  - --input
  - -dangerous-flag
```

Tùy CLI parser, giá trị `-dangerous-flag` có thể bị xem là option, hoặc là value của `--input`. Không có quy tắc chung; phải đọc tài liệu của từng tool.

**Biện pháp:**

- Cho phép người dùng chọn **giá trị của một field**, không tự chọn toàn bộ options.
- Validate cú pháp và phạm vi của input.
- Dùng option syntax gắn giá trị với tên option nếu tool hỗ trợ.
- Dùng marker `--` kết thúc option parsing nếu tool hỗ trợ.
- Khi cần thao tác trên file, cân nhắc cung cấp **đường dẫn đầy đủ được giải quyết trong một directory cho phép**.

### 13.2. `--` không phải một lá chắn vạn năng

Nhiều công cụ POSIX tôn trọng `--` để kết thúc options, nhưng một số chương trình:

- Không hỗ trợ `--`.
- Có subcommand cần marker ở vị trí riêng.
- Phân tích options bằng custom parser.
- Đọc arguments như **pattern hoặc ngôn ngữ** (regex, sed program, script).

Vì vậy, `--` có thể giúp giảm option injection **đúng công cụ và đúng vị trí**, nhưng không tự làm an toàn mọi value.

### 13.3. Pattern injection và ngôn ngữ con của CLI

Một argument có thể là **regular expression**, SQL fragment, template, `find -exec` expression, một shell expression hoặc code của trình xử lý dữ liệu. Khi user input được truyền như argument tới một tool, có thể tồn tại **ngôn ngữ thứ hai bên trong tool**.

Ví dụ:

```python
# Chỉ là mô hình — cần kiểm tra tài liệu parser của tool.
argv = ["/opt/trusted/bin/search-tool", "--pattern", user_pattern]
```

Đây tránh shell injection do shell ngầm, nhưng nếu tool hỗ trợ regex, `user_pattern` có thể thay đổi ý nghĩa pattern hoặc tiêu tốn tài nguyên qua regex phức tạp. Phải giới hạn độ dài/độ phức tạp và dùng literal-search mode khi nghiệp vụ chỉ cần tìm chuỗi.

### 13.4. Path traversal là một ranh giới khác

Nếu người dùng có thể cung cấp `../../secret.txt` và ứng dụng gọi `cat` trực tiếp, shell injection có thể **không xảy ra** mà **data vẫn bị đọc ngoài vùng cho phép**.

Để xử lý path:

1. Xác định root directory được phép.
2. Giải quyết/canonicalize path bằng API filesystem thích hợp.
3. Xác minh path sau resolve vẫn nằm trong root theo **quy tắc đường dẫn của OS**.
4. Xem xét symlink/junction, quyền, race và các thao tác file tiếp theo.
5. Dùng file-descriptor based APIs hoặc primitive an toàn khi threat model có đối thủ cạnh tranh thay path.

Không dùng `startswith("/safe/root")` đơn giản để quyết định boundary nếu `/safe/root-other` cũng có cùng prefix. Cần so sánh **các thành phần path** hoặc API containment phù hợp.

### 13.5. Tên file có dấu newline hoặc ký tự điều khiển

Một filename trên Unix có thể chứa newline, tab hoặc các ký tự không in được (trừ NUL và slash trong từng thành phần path). Nếu script dùng:

```bash
for x in $(ls); do
    printf 'file: %s\n' "$x"
done
```

đây là mẫu **không vững chắc** với whitespace/newline. Tránh parse output `ls` để có danh sách file; sử dụng glob có quote, `find -print0` kèm reader hỗ trợ NUL, hoặc API directory traversal của ngôn ngữ ứng dụng.

Vấn đề này không nhất thiết là chèn thêm shell command, nhưng có thể phá **ranh giới dữ liệu** và dẫn đến thao tác trên file sai.

### 13.6. Command injection khác lộ bí mật trong log

Ngay cả khi input được truyền hoàn toàn như argument, logging `argv` nguyên văn có thể lộ token, tên file nhạy cảm hoặc dữ liệu người dùng. Một chương trình cũng có thể tự in input chứa newline/ANSI escapes để tạo **log injection**.

Hãy giới hạn/trình bày log theo cấu trúc và redaction, không tin data chỉ vì nó đến từ một process đã được gọi bằng exec form.

## 14. Khi buộc phải dùng shell: quy trình giảm rủi ro

Có những tác vụ thực sự cần shell: pipeline giữa nhiều process, redirection phức tạp, lệnh built-in, vòng lặp, điều kiện hoặc một script mà tooling hiện tại đã hỗ trợ. Mục tiêu lúc này là **giữ mã shell cố định, cô lập dữ liệu và giảm quyền thực thi**.

### 14.1. Viết một script cố định, không tạo source code bằng string

Ví dụ POSIX shell:

```sh
#!/bin/sh
set -eu

input_path=$1
output_path=$2

# Mã shell là cố định. Các path được truyền như arguments.
printf 'Input: <%s>\n' "$input_path"
printf 'Output: <%s>\n' "$output_path"
```

Điều đúng ở đây:

- Script source không chứa dữ liệu user được **nối vào trước khi parse**.
- `$1` và `$2` là positional parameters.
- Biến được quote khi truyền thành argument.

Điều **chưa** tự được bảo đảm:

- `input_path` nằm trong thư mục được phép.
- Không có symlink dẫn ra ngoài.
- Người dùng không chọn option nguy hiểm của một tool được gọi.
- Thư mục đích có đủ quyền và không bị ghi đè sai.

### 14.2. Gọi script bằng argument list

Trong Python, nếu file script đã được triển khai và xác minh:

```python
import subprocess

subprocess.run(
    ["/bin/sh", "/opt/trusted/scripts/run-job.sh", user_input, output_path],
    stdin=subprocess.DEVNULL,
    check=True,
    timeout=30,
)
```

Ví dụ chỉ nên chạy nếu script/path/arguments thực sự tồn tại và được phép. Lời gọi này yêu cầu `/bin/sh` thực thi **script file cố định**, còn hai giá trị data được truyền thành `$1`, `$2`.

Nếu script file bị người dùng không tin cậy sửa được, việc không ghép command string **chưa đủ**: mã script tự thân đã không đáng tin. Cần xác thực quyền sở hữu, permissions và quy trình phát hành.

### 14.3. Dùng `sh -c` với positional parameters

Khi không có file script:

```python
import subprocess

fixed_script = 'printf "Value: <%s>\\n" "$1"'
subprocess.run(
    ["/bin/sh", "-c", fixed_script, "sh", untrusted_value],
    check=True,
    timeout=5,
)
```

Ở đây **không** viết:

```python
# KHÔNG AN TOÀN nếu untrusted_value là dữ liệu từ ngoài:
# fixed_script = "printf 'Value: %s\\n' " + untrusted_value
```

Khoảng cách giữa **data trong argv** và **source code trong script string** là biện pháp chính, không phải “escape mọi ký tự đáng ngờ”.

### 14.4. Đặt timeout và giới hạn output

Ngay cả lệnh cố định cũng có thể:

- Treo vì chờ stdin/TTY.
- Ghi output không giới hạn.
- Ghi file lớn hoặc tạo tiến trình con.
- Bị block khi parent không đọc stderr.

Caller phải **drain stdout/stderr đồng thời** khi redirect qua pipe, giới hạn memory/disk, đặt timeout/cancellation và cleanup process group/tree theo platform. Một phương pháp tránh command injection không tự giải quyết **denial-of-service do resource consumption**.

### 14.5. Đừng tin `set -e` và `pipefail` giải quyết injection

`set -e`, `set -u`, `pipefail` trong Bash có thể giúp kiểm soát một số lỗi shell, nhưng **không thay đổi ranh giới mã/dữ liệu** khi bạn dùng `eval` hoặc ghép `sh -c`.

Ngược lại, shell trả exit 0 không chứng minh không có lệnh ngoài ý muốn đã chạy. Trong kiểm tra bảo mật, ưu tiên kiểm tra **cách command được xây** thay vì chỉ status.

### 14.6. Đặt quyền tối thiểu là lớp bảo vệ bổ sung

Một script có nguy cơ injection chạy dưới root/Administrator hoặc service account có quyền deploy có hậu quả lớn hơn cùng script chạy trong sandbox giới hạn.

Nên:

- Chạy process dưới tài khoản với quyền **đúng mức cần thiết**.
- Chỉ mount/cho phép truy cập dữ liệu thực sự cần.
- Tắt khả năng thực thi lệnh tùy ý nếu API nghiệp vụ không yêu cầu.
- Có network egress policy phù hợp.
- Không cấp Docker socket/cluster credentials cho code xử lý input chưa tin cậy.

Quyền tối thiểu giúp **giảm thiệt hại**, nhưng không phải lý do chấp nhận lỗ hổng command injection.

## 15. Quoting library: dùng đúng phạm vi, đừng tự sáng tạo escaping chung

Một vài thư viện cung cấp helper quote shell. Chúng hữu ích cho một số tình huống, nhưng cần phân biệt **quote một argument cho một shell đã biết** và **đảm bảo an toàn cho một pipeline nhiều lớp**.

### 15.1. Python `shlex.quote` dành cho POSIX shell

```python
import shlex

value = "report A; B.csv"
print(shlex.quote(value))
```

Kết quả có thể là một string được quote để dùng như **một token trong cú pháp POSIX shell**. Nhưng:

- Không dùng `shlex.quote` cho CMD/PowerShell vì cú pháp khác.
- Không dùng nó như escaping JSON/YAML/SQL/HTML.
- Không suy một lần quote đủ an toàn khi output sẽ qua **hai shell**.
- Nếu executable có thể nhận `argv` trực tiếp, **không cần quote để tạo shell source**.

### 15.2. Một lần quote POSIX không bảo đảm an toàn qua SSH

Ví dụ không nên xây theo tư duy:

```python
# Chỉ minh họa anti-pattern, không thực thi.
# command = "ssh " + hostname + " 'cat " + shlex.quote(remote_path) + "'"
```

Đoạn này có ít nhất các câu hỏi:

1. `hostname` có phải host đáng tin và có được dùng như option/argument đúng không?
2. String có được đưa qua **shell local** nữa không?
3. Quote POSIX được đặt trong một cặp quote local như thế nào?
4. SSH client/server biến remote command thành script gì?
5. Remote account có shell POSIX hay shell khác?

**Chỉ một `shlex.quote(remote_path)` không trả lời đủ năm câu hỏi.** Giảm tầng bằng protocol stdin, fixed script ở remote hoặc API từ xa có contract explicit.

### 15.3. Double quotes không bảo vệ command substitution viết trong source

Ví dụ shell source:

```sh
printf '%s\n' "$(printf 'inner value')"
```

Command substitution `$(...)` có trong **source code của shell**, dù nằm trong double quotes. Shell vẫn chạy substitution trước khi thực thi `printf` ngoài.

Ngược lại:

```sh
value='$(printf inner)'
printf '%s\n' "$value"
```

Ở đây nội dung `$(printf inner)` **phát sinh từ biến**, không phải shell syntax của source line thứ hai, nên nó được in literal.

Đây là minh họa rõ vì sao **thứ tự parse/expansion** quan trọng hơn việc đếm số dấu quote.

### 15.4. Tạo script từ template là một quyết định rủi ro

Một chương trình tạo:

```text
script = "echo 'User: " + userValue + "'"
```

trông như đã quote dữ liệu, nhưng userValue có thể chứa ký tự quote hoặc newline ảnh hưởng cấu trúc script. Thay vì cố viết escape cho mọi trường hợp, dùng:

```sh
printf 'User: <%s>\n' "$1"
```

và truyền value thành một argument riêng. Nếu yêu cầu data rất lớn hoặc binary, stdin/file có quyền phù hợp thường còn rõ hơn.

### 15.5. Đừng double-quote dữ liệu trước khi đưa vào API argv

Một lỗi khác:

```python
filename = "My file.txt"
bad_argument = '"' + filename + '"'
argv = ["/opt/trusted/bin/tool", "--input", bad_argument]
```

Với process API dạng mảng, nếu bạn tự thêm hai dấu `"` vào string, executable có thể nhận chính **ký tự quote** như nội dung argument. Đừng trộn **biểu diễn trong shell script** với **giá trị string của API**.

### 15.6. Escape đúng không đồng nghĩa quyền truy cập đúng

Một filename đã quote hoàn hảo vẫn có thể là `../../private/key` hoặc symlink ngoài root. Một URL không chứa shell operator vẫn có thể trỏ đến hệ thống nội bộ mà ứng dụng không nên truy cập. Đừng biến một lỗi security thành “chỉ cần thêm quote”.

## 16. Từ validation đến thực thi có quyền tối thiểu

Validation tốt bắt đầu từ **yêu cầu nghiệp vụ**, không từ blacklist metacharacters. Nếu người dùng chỉ được chọn `format = json | csv`, không nên chấp nhận một **chuỗi command arbitrary** rồi cố tìm cách quote nó.

### 16.1. Allowlist giá trị có ý nghĩa

Ví dụ một ứng dụng chỉ cho phép hai loại báo cáo:

```python
from enum import Enum

class ExportFormat(str, Enum):
    JSON = "json"
    CSV = "csv"

def format_flag(value: str) -> str:
    allowed = {item.value for item in ExportFormat}
    if value not in allowed:
        raise ValueError("Unsupported export format")
    return value

# Sau validation:
# argv = [TRUSTED_EXE, "--format", format_flag(user_format)]
```

Từ một field nghiệp vụ có hai trạng thái, không cần cho người dùng gửi một string “lệnh tùy ý” để mô tả format.

### 16.2. Filename có thể là giá trị hợp lệ dù chứa dấu đặc biệt

Không phải mọi tên file chứa dấu cách, dấu `&` hay `;` đều phải bị cấm. Trong một ứng dụng quản lý file, tên `Team A & B.csv` có thể hoàn toàn hợp lệ.

Giải pháp ưu tiên là **giữ dữ liệu làm argument**, giới hạn path root/quyền, và xử lý cách executable diễn giải options. Việc cấm tất cả ký tự đặc biệt dễ gây lỗi UX, không giải quyết được vấn đề kiến trúc **đưa data vào shell code**.

### 16.3. Canonicalization phải đúng hệ điều hành

Hệ POSIX dùng `/` làm separator path; Windows có drive letters, UNC paths, `\`, junction/reparse points và quy tắc case-sensitivity khác nhau. Nếu mã xử lý path cho Linux nhưng chạy trong Windows container hoặc qua remote mount, một normalization sai có thể làm vùng cho phép bị bypass.

Không tự thực hiện containment bằng phép nối string đơn giản. Dùng thư viện path/filesystem của đúng platform và xem xét race giữa lúc check và lúc mở file.

### 16.4. Tham số dạng ID tốt hơn tham số dạng đường dẫn bất kỳ

Nếu API chỉ cần “xuất report cho project 42”, có thể dùng:

```text
request: { "project_id": 42, "format": "csv" }
```

Server tự ánh xạ `project_id` thành thư mục/file theo policy, thay vì cho user tự gửi:

```text
request: { "command": "report-tool --dir ... " }
```

Thiết kế API theo **ý định nghiệp vụ** giúp hạn chế cùng lúc shell injection, path traversal và việc thực thi ngoài phạm vi.

### 16.5. Chọn executable là một quyết định có quyền lực

Lời gọi:

```python
subprocess.run([user_executable, "--input", user_value])
```

không có shell injection nếu `user_value` là một argument, nhưng nếu `user_executable` do người dùng tự chọn, họ có thể yêu cầu chạy **bất kỳ executable** mà quyền service account cho phép.

Vì thế **không mở một API “run any command”** cho input chưa tin cậy; executable và những flags nguy hiểm phải thuộc một tập đã được cho phép.

### 16.6. PATH lookup có thể bị điều khiển

Nếu một script chạy `tool` theo tên ngắn và PATH chứa directory cho phép bên không tin cậy ghi, hệ thống có thể khởi chạy một file khác cùng tên. Đây là **executable hijacking / path search risk**, không cần ký tự shell injection.

Giảm rủi ro bằng:

- Đường dẫn tuyệt đối tới executable được tin cậy.
- PATH tối thiểu, không ưu tiên thư mục mà user khác ghi được.
- Quyền file/directory và thông tin phiên bản/signature/checksum theo policy.
- Không chạy từ working directory không tin cậy khi launcher có quy tắc tìm executable liên quan cwd.

### 16.7. Environment kế thừa có thể thay đổi hành vi tool

Một executable nhận environment do parent cung cấp. Một số tools dùng biến ảnh hưởng search paths, plugin loading, config file, interpreter startup hay network proxy. Vì vậy, một lời gọi `argv` đúng vẫn có thể chạy theo cấu hình không mong muốn nếu environment bị điều khiển.

Ở job có quyền cao, nên xác định environment cần thiết, loại bỏ biến không mong muốn và không kế thừa secrets không liên quan. Đồng thời, **không nhầm việc xóa environment với việc đảm bảo mọi cách load config đều bị vô hiệu**: tool có thể còn đọc config hệ thống/file user.

### 16.8. Validation không thay quyền truy cập OS

Ngay cả khi input hợp lệ, file có thể đã thay đổi giữa khi kiểm tra và khi xử lý (*TOCTOU*). Khi security boundary phụ thuộc file/path, cần dùng file handles/descriptor, flags không theo symlink hoặc APIs thích hợp và quyền filesystem. Một kiểm tra string “nằm trong thư mục A” không tự khóa đối tượng ở đó.

## 17. Cách rà soát một luồng có nguy cơ command injection

Kiểm tra bảo mật nên dựa trên **dòng chảy dữ liệu (data flow)**, không chỉ tìm chuỗi `;` trong source code. Một số lỗi nguy hiểm chỉ xuất hiện trong file YAML/Makefile hoặc trong function helper được gọi từ nhiều nơi.

### 17.1. Truy tìm source → transformation → sink

Ba thành phần:

- **Source:** nơi dữ liệu ngoài được đưa vào (HTTP request, file upload, branch name, env var, CI expression, DB field).
- **Transformation:** thao tác trim, encode, decode, concatenate, template, URL/JSON parse, shell-quote, replace hoặc chuẩn hóa path.
- **Sink:** nơi có khả năng thực thi cú pháp hoặc thay hành vi tool, như `eval`, `sh -c`, `cmd /c`, `Invoke-Expression`, `subprocess(..., shell=True)` hay option quan trọng của executable.

Ví dụ đồ thị:

```mermaid
flowchart TD
    A["Nguồn chưa tin cậy: tên tệp"] --> B["Sanitize/concat"]
    B --> C{"Data đi đâu?"}
    C -->|"argv / stdin / env"| D["Giá trị dữ liệu"]
    C -->|"script string"| E["Parser shell"]
    E --> F["Nguy cơ biến data thành code"]
    D --> G["Parser của executable và quyền filesystem"]
    G --> H["Kiểm tra option/path/quota"]
    F --> I["Đổi thiết kế sang mã cố định + data riêng"]
```

Chú ý: **chuyển sang argv** giải quyết vấn đề data bị diễn giải bởi **shell ngầm**, nhưng đường đi qua parser của executable vẫn cần xem xét.

### 17.2. Những sink đáng chú ý

| Ngữ cảnh | API/cú pháp cần xem | Câu hỏi review |
| --- | --- | --- |
| POSIX/Bash | `eval`, `sh -c`, `bash -c` | Shell script có được ghép từ input không? |
| Python | `shell=True`, `os.system` | Có đang truyền command string qua shell? |
| Node.js | `exec`, `spawn(...,{shell:true})` | Dữ liệu có thể trở thành shell source không? |
| PowerShell | `Invoke-Expression`, `-Command` | String dữ liệu có được parse thành PowerShell code không? |
| CMD/batch | `cmd /c`, `CALL`, batch variables | Có thêm vòng parse/expansion không? |
| Java/.NET | Shell wrapper được thêm vào `ProcessBuilder`/`ProcessStartInfo` | API cuối cùng chạy shell hay executable? |
| SSH | Remote command string | Shell máy từ xa có parse lại input không? |
| Docker | `sh -c` trong `docker exec` hoặc Dockerfile shell form | Command và dữ liệu ở cùng một string? |
| CI/YAML | Expressions nội suy vào `run` script | Template có chèn data vào source code? |
| Makefile | Biến Make nội suy vào recipe | Shell có nhận dữ liệu từ Make như syntax? |

Không phải **mọi** cách dùng các API trên đều có injection. Ví dụ `sh -c 'printf "%s\n" "$1"' sh "$value"` chứa shell code **cố định** và một value riêng; review cần xem **nguồn dữ liệu có đi vào code string không**, thay vì cấm toàn bộ `sh -c`.

### 17.3. Các dấu hiệu code smell

- Một function tên `escapeShell(value)` được dùng chung cho Bash, CMD, PowerShell, SSH và Docker.
- Một string `"tool " + fileName` được đưa vào `shell=True`.
- `eval`/`Invoke-Expression` được dùng sau khi gặp lỗi quote arguments.
- Tên file/PR title được chèn trực tiếp vào `run:` của CI.
- `ssh host "command " + value` hoặc `docker exec container sh -c "command " + value`.
- Mảng arguments bị chuyển thành một string bằng `join(" ")`.
- Đường dẫn user được thêm dấu quote thủ công trước khi đưa vào API nhận arguments list.
- Chọn executable name dựa trên dữ liệu từ request.
- Script gọi `chmod 777` hoặc chạy root để “khỏi lỗi permission” thay vì phân tích nguồn lỗi.
- Test chỉ chạy với `hello.txt`, không bao giờ thử tên có khoảng trắng, quote, newline và dấu gạch ngang.

### 17.4. Cách đưa đề xuất sửa lỗi

Thay vì viết “chặn dấu chấm phẩy”, hãy mô tả:

1. **Đầu vào không đáng tin** là field nào?
2. **Sink** dùng parser nào và ở tầng nào?
3. **Biên dữ liệu đã bị phá** bằng phép ghép/template hay API nào?
4. Có thể **thay command string bằng executable + argv** không?
5. Nếu cần shell, có thể **giữ source cố định và truyền data qua positional arguments/stdin** không?
6. Còn rủi ro **option injection, path traversal, permissions, secrets và retry** nào?
7. Test nào chứng minh input còn là **một argument dữ liệu**?

Review có giá trị khi giải quyết **nguyên nhân kiến trúc** chứ không chỉ viết một blacklist ngắn.

### 17.5. Kiểm thử cần kiểm soát tác dụng phụ

Để kiểm tra command injection, **không cần chạy lệnh xóa file, tải mã hoặc truy cập mạng**. Có thể dùng:

- Marker text vô hại như `SECOND_MARKER`.
- Executable demo chỉ **in JSON danh sách arguments nhận được**.
- Một script cố định chỉ in `$0`, `$1`, `$2`.
- So sánh stdout/stderr/exit status của parser demo.
- Test trong tài khoản/quyền tối thiểu, temp directory riêng.

Khi test “không có command thứ hai nào được thực thi”, nên dựa trên **cách gọi API và quan sát arguments** chứ không chỉ absence của marker text: một câu lệnh phụ có thể không in output.

## 18. Phòng thực hành an toàn: quan sát argument, không chạy payload có hại

Các bài sau dùng ví dụ **marker vô hại**, không chạy container/SSH production và không tạo file. Lệnh Python yêu cầu Python 3; các ví dụ Bash/PowerShell yêu cầu shell tương ứng. Nếu máy không có các công cụ đó, có thể phân tích kết quả trên giấy thay vì cài đặt.

### 18.1. Thực hành A — Python giữ một argument đúng nghĩa

```python
import json
import subprocess
import sys

cases = [
    "simple",
    "one two three",
    "a; b",
    "quote ' \" pair",
    "$HOME $(printf TEST)",
    "one\ntwo",
    "-starts-with-dash",
]

child_code = (
    "import json,sys; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

for value in cases:
    result = subprocess.run(
        [sys.executable, "-c", child_code, value],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=5,
    )
    observed = json.loads(result.stdout)
    assert observed == [value], (value, observed)
    print("PASS:", repr(value))
```

Mục tiêu:

- Mỗi value, kể cả chứa `;`, quote, `$()` hoặc newline, được child nhận nguyên vẹn như **một argument**.
- Không có shell được runtime thêm mặc định.
- Một value bắt đầu `-` có thể an toàn về **shell parsing**, nhưng nếu truyền vào CLI thực tế ở vị trí option thì vẫn cần kiểm tra option injection.

### 18.2. Thực hành B — Bash không reparse nội dung biến đã quote

```bash
#!/usr/bin/env bash
value='start; printf SECOND_MARKER'

printf 'Value: <%s>\n' "$value"
```

**Kết quả mong đợi:** một dòng chứa nguyên text `start; printf SECOND_MARKER`, không có lần thực thi `printf SECOND_MARKER` riêng. Đây là bằng chứng về sự khác nhau giữa **parameter expansion** và **parse shell source mới**.

### 18.3. Thực hành C — `sh -c` nhận dữ liệu tại `$1`

```sh
#!/bin/sh
value='a; printf SECOND_MARKER'

sh -c 'printf "arg=<%s>\n" "$1"' demo "$value"
```

**Kết quả mong đợi:** shell con in một argument nguyên vẹn. Từ `demo` là `$0`, còn `value` trở thành `$1`. Không cần nối value vào `script string`.

### 18.4. Thực hành D — Bash array không phá paths có khoảng trắng

```bash
#!/usr/bin/env bash
source_name='Quarter 1; final.csv'
target_name='result with space.json'

args=(--input "$source_name" --output "$target_name")

i=0
for item in "${args[@]}"; do
    printf 'argv[%d]=<%s>\n' "$i" "$item"
    i=$((i + 1))
done
```

Quan sát bốn arguments:

```text
argv[0]=<--input>
argv[1]=<Quarter 1; final.csv>
argv[2]=<--output>
argv[3]=<result with space.json>
```

Điểm chính: **độ dài chuỗi không quyết định số arguments**. Argument boundaries quyết định bởi cách gọi và quoting.

### 18.5. Thực hành E — PowerShell in dữ liệu, không eval

```powershell
$text = 'hello; Write-Output SECOND_MARKER'

Write-Output $text
Write-Output "Quoted string: $text"

# Không dùng Invoke-Expression để chạy $text.
```

Kết quả là text chứa `SECOND_MARKER` nhưng không có command PowerShell `Write-Output SECOND_MARKER` thứ hai được thực thi. Không coi việc marker xuất hiện trong một dòng log là bằng chứng injection xảy ra.

### 18.6. Thực hành F — phân biệt CLI command và dữ liệu đầu vào

Cho lời gọi trực tiếp:

```text
program: search-tool
argv: ["--pattern", "a|b", "--input", "notes.txt"]
```

Hãy trả lời:

1. Có shell pipeline do ký tự `|` trong `a|b` không? **Không**, nếu không có shell ngầm và tool chỉ nhận argv.
2. `a|b` có thể có ý nghĩa khác không? **Có**, nếu `search-tool` xem `--pattern` là regex.
3. Có cần validate không? **Có**, theo hợp đồng regex/parser, hiệu năng và dữ liệu mà tool được phép đọc.

### 18.7. Thực hành G — mô phỏng hai lớp parse trên giấy

Giả sử:

```text
Host Bash variable: name='A; B'
Developer builds:   remote_script='echo ' + name
SSH remote shell:    parses remote_script
```

Chỉ ra nơi ranh giới bị phá: **bước tạo remote_script** đã gắn dữ liệu vào source mà shell từ xa sẽ parse. Việc `name` ban đầu đến từ một Bash variable không làm nó tự nguy hiểm, mà **lớp parse mới** mới tạo rủi ro.

Giải pháp: tránh ghép, dùng fixed remote script và data channel riêng, hoặc API remote command có semantics argv đáng tin.

### 18.8. Thực hành H — mối đe dọa không phải shell injection

Một người dùng gửi filename `../../private/config`. Ứng dụng gọi:

```python
# Chỉ phân tích, không thực thi:
# subprocess.run([TRUSTED_TOOL, "--read", user_path], shell=False)
```

**Kết luận:** shell injection được giảm vì input là một argument, nhưng **path traversal/authorization** vẫn có thể xảy ra nếu tool có quyền đọc file ngoài vùng được phép. Không đánh dấu endpoint là “hoàn toàn an toàn”.

### 18.9. Thực hành I — CI template và environment

Cho hai ý tưởng:

```text
A. Nội suy trực tiếp PR title vào script line trước khi Bash parse.
B. Đưa PR title vào biến environment, script dùng "$PR_TITLE".
```

**Đáp án:** B giữ ranh giới code/data tốt hơn về **shell parse** nếu giá trị không bị đưa qua `eval`/`sh -c` thêm lần nữa. Vẫn cần escaping khi ghi log, giới hạn dữ liệu, tách quyền CI và bảo vệ secrets.

### 18.10. Thực hành J — phát hiện việc quote sai lớp

Một lập trình viên viết:

```python
path = "My file.txt"
argv = ["/usr/bin/printf", "%s\\n", '"' + path + '"']
```

**Đáp án:** dấu `"` ở đầu/cuối có thể trở thành **ký tự thực trong argument** vì lời gọi dạng mảng không cần quote theo cú pháp shell. Nếu muốn in đúng path, truyền `path` trực tiếp làm phần tử mảng.

### 18.11. Thực hành K — thử input rỗng

Một tên file rỗng hoặc một argument chứa đúng chuỗi rỗng vẫn là **một phần tử argv** nếu API hỗ trợ. Khi tự tạo shell command bằng phép nối, input rỗng có thể bị mất, đổi vị trí các option hoặc thành lỗi cú pháp.

Hãy dùng child demo ở phần 18.1 để kiểm tra:

```python
value = ""
# Truyền value như một phần tử cuối trong argument list.
```

**Kỳ vọng:** child `sys.argv[1:]` chứa một phần tử `""`, không phải mảng rỗng. Số lượng arguments và nội dung của chúng phải được giữ nguyên.

### 18.12. Thực hành L — khi nào cần từ chối input?

Giả sử API chỉ cho phép `format` là `json` hoặc `csv`. Input `"yaml"` nên được:

1. Quote thành shell string rồi thử chạy?
2. Từ chối theo rule nghiệp vụ?

**Đáp án:** chọn 2, không phải vì `yaml` có ký tự shell nguy hiểm, mà vì **giá trị không thuộc miền hợp lệ**. Security tốt kết hợp ranh giới mã/dữ liệu với validation đúng yêu cầu.

## 19. Triệu chứng, hiểu lầm và cách khắc phục

| Hiện tượng hoặc nhận định | Điều cần hiểu | Hướng xử lý |
| --- | --- | --- |
| “Tôi đã bao input trong dấu `"`” | Quote của JSON/source không nhất thiết là quote của shell được gọi sau | Xác định parser nào thực sự nhận string |
| Filename có `;` nhưng chỉ được in ra | Trong argument đã quote, dấu chấm phẩy không tự chạy lệnh | Giữ data dưới dạng argv, không cấm ký tự vô cớ |
| Sau `eval` xuất hiện thêm hành động | Data có thể bị parse như source ở vòng thứ hai | Loại `eval`, giữ code cố định |
| Shell command string có dấu cách bị tách sai | Một string không biểu diễn argument boundaries đầy đủ | Dùng argument list hoặc `"$@"` |
| `& $wholeCommand` trong PowerShell không chạy | Call operator không tự parse cả một dòng command | Tách executable/argv, tránh `Invoke-Expression` |
| `Start-Process -ArgumentList` làm mất quote | Windows/native parsing không giống POSIX argv | Dùng API phù hợp, kiểm thử với binary đích |
| `cmd /c` làm text có `&` đổi hành vi | CMD có metacharacters/expansion riêng | Không ghép untrusted text vào CMD string |
| `shell=False` nhưng batch vẫn diễn giải nội dung | `.bat`/`.cmd` có command processor riêng | Tránh batch khi data chưa tin cậy hoặc tuân thủ quoting CMD được kiểm chứng |
| `shlex.quote` không bảo vệ PowerShell | Helper quote thiết kế cho POSIX shell | Chọn đúng parser hoặc bỏ shell |
| SSH command đổi hành vi dù local quote đúng | Remote shell có lượt parse khác | Fixed remote command và data channel riêng |
| `docker exec container "echo hi"` không tìm executable | Cả câu bị truyền như một tên executable | Truyền executable và args riêng |
| `docker exec ... sh -c` chạy lệnh khác | String của `-c` chứa data ghép từ input | Đưa data qua `$1`/stdin |
| Lệnh trong CI có quote mà vẫn bị chèn | Template thay data vào shell source trước runtime | Chuyển data sang env/arg và script cố định |
| Tên file `-help` làm tool in help | CLI parser coi nó là option | Dùng `--` đúng nơi hoặc validate/options theo tool |
| `../../secret` đọc được file ngoài root | Đây là path traversal/authorization, không cần shell injection | Enforce root containment và filesystem policy |
| Vẫn chạy binary sai dù dùng argv | PATH/executable selection bị điều khiển | Trusted absolute path, permissions, allowlist |
| Tool exit 0 nhưng output bị thay đổi | Status chỉ báo kết quả của process/tool theo contract | Validate stdout/schema và side effects |
| In input ra log làm vỡ nhiều dòng | Log injection/control characters | Structured logging, escaping, truncation và redaction |
| Mất SSH/Docker connection nên auto retry | Tác vụ từ xa có thể đã thực hiện một phần | Xác minh trạng thái, dùng idempotency |
| Chạy container với quyền root để “sửa” | Quyền cao làm hậu quả injection lớn hơn | Fix root cause, least privilege |

### 19.1. Một quy trình điều tra theo các lớp

1. **Ghi lại input thật** bằng hình thức an toàn, không xuất secrets nguyên văn.
2. **Xác định source**: input có thể được bên không tin cậy kiểm soát tới mức nào?
3. **Liệt kê các parser** theo thứ tự: source language, template, host shell, transport, remote shell, CLI parser.
4. **Xác định byte/string ở mỗi ranh giới**: là script source, argv, environment hay stdin?
5. **Tìm chỗ ghép thành mã**: `+`, interpolation vào `-c`, `eval`, `-Command` hoặc CI `run`.
6. **Chuyển sang data channel**: argv/positional parameters/stdin/env theo contract.
7. **Kiểm tra rủi ro còn lại**: option injection, paths, binary identity, privilege, output/timeout.
8. **Kiểm thử bằng marker vô hại và assert argument boundaries**.
9. **Kiểm tra trên đúng OS/shell/runtime**, không áp kết quả Bash lên CMD hoặc phiên bản PowerShell khác.
10. **Ghi kết quả và regression tests** để ngăn ai đó đưa cách ghép shell string quay lại.

### 19.2. Khi không thể bỏ shell form

Đôi khi workflow đã định nghĩa cố định bằng shell và thay bằng API khác sẽ quá tốn công. Khi ấy:

- Giữ **toàn bộ cú pháp shell** trong file/script được code review.
- Không chèn data chưa tin cậy vào source của script.
- Truyền arguments đúng quote và xem `$0`/`$1` nếu dùng `-c`.
- Giới hạn process user, directory, mount, environment và secrets.
- Không mở API cho user tự chọn command/executable.
- Có timeout, output quota và cleanup.
- Kiểm thử cả đường không thành công, output lớn và ngắt tiến trình.

Đây là **chiến lược giảm rủi ro có điều kiện**, không phải lý do phớt lờ command injection.

### 19.3. Audit log không được biến thành nơi lộ dữ liệu

Một log hợp lý có thể ghi:

```json
{
  "operation": "convert-report",
  "executable_id": "trusted-converter-v2",
  "invocation_mode": "direct-argv",
  "argument_count": 4,
  "input_path_policy": "workspace-only",
  "exit_kind": "exited",
  "exit_code": 0,
  "data_redacted": true
}
```

Đây là **schema minh họa**, không phải output của OS. Không cần ghi toàn bộ contents của user input hay tokens vào log để chứng minh có gọi một executable. Với sự cố thực, có thể log fingerprint/length/record ID theo policy thay vì raw secret.

### 19.4. Đừng dùng escaping của output thay escaping của command

Nếu web UI cần hiển thị `filename`, nó cần xử lý theo **HTML/UI rendering context**. Nếu filename được đưa vào shell, phải giữ **shell data boundary**. Nếu filename được lưu trong SQL, cần parameterized SQL. Một hàm `sanitize(value)` không xác định context không thể thay thế tất cả.

Một nguyên tắc tổng quát: **dữ liệu luôn được mã hóa/truyền theo đúng giao thức của nơi nhận**, và tốt nhất dùng API mang **kiểu dữ liệu có cấu trúc**, thay vì tự nối chuỗi source code.

### 19.5. Sai lầm khi phân tích chỉ dựa trên exit status

Một đoạn shell có thể thực hiện nhiều command rồi trả status của lệnh cuối; `false; true` thường trả 0 trong POSIX shell thông dụng. Vì vậy một lần gọi trả 0 không chứng minh input đã không gây chạy command ngoài ý định.

Để kiểm thử, phải kết hợp **hợp đồng lời gọi**, quan sát process/argv và side effects trong môi trường an toàn, không chỉ kiểm tra code 0.

## 20. Bài tập tự kiểm tra có đáp án

### Bài tập A — Thế nào là command injection?

**Câu hỏi:** Một ứng dụng lấy `filename` từ HTTP request, ghép vào `"tool --input " + filename` rồi chạy qua shell. Điểm không an toàn nằm ở đâu?

**Đáp án:** ứng dụng đã đưa dữ liệu chưa tin cậy vào **source code của một shell command**. Shell có thể diễn giải cú pháp trong dữ liệu thành các lệnh hoặc operators khác. Cách khắc phục chính là executable đáng tin + argument list, hoặc script cố định và data qua positional parameters/stdin.

### Bài tập B — Một biến Bash chứa dấu chấm phẩy

```bash
value='one; printf SECOND'
printf 'value=<%s>\n' "$value"
```

**Câu hỏi:** dòng `printf SECOND` có được shell thực thi riêng không?

**Đáp án:** không. `"$value"` được mở rộng như **một argument** của một câu lệnh shell đã parse. Dấu `;` trong value không tự được parse lại như dấu phân tách lệnh.

### Bài tập C — Vì sao `eval` làm rủi ro tăng?

**Đáp án:** `eval` yêu cầu shell phân tích nội dung string đã ghép như **source code mới**. Nếu input chưa tin cậy nằm trong string đó, các ký tự vốn là dữ liệu có thể trở thành cú pháp. Không dùng `eval` để xử lý đường dẫn có khoảng trắng; thay bằng argument list/arrays hoặc positional parameters.

### Bài tập D — `sh -c` an toàn hơn khi có `$1`?

```sh
sh -c 'printf "arg: <%s>\n" "$1"' label "$user_value"
```

**Đáp án:** phần script là hằng số, còn `user_value` được truyền vào `$1` như **data**. `label` là `$0`. Shell con không tự parse dấu `;` trong `"$1"` thành command khác. Vẫn cần kiểm soát chương trình được gọi và các tác dụng phụ khác nếu thay `printf` bằng công cụ thật.

### Bài tập E — Bỏ quote trong Bash có tự chạy dấu `;` từ biến?

```bash
value='a; b'
printf 'arg=<%s>\n' $value
```

**Đáp án:** không tự biến `;` sinh ra từ parameter expansion thành toán tử shell trong source đã parse. Nhưng **word splitting** có thể tách thành hai arguments `a;` và `b`, làm sai dữ liệu. Giải pháp là quote `"$value"`, không chỉ cấm dấu chấm phẩy.

### Bài tập F — PowerShell string không tự là chương trình

```powershell
$text = 'hello; Write-Output SECOND'
Write-Output $text
```

**Đáp án:** chỉ in một string. Nếu dùng `Invoke-Expression $text` hoặc ghép thành `-Command` thì một shell/parser mới có thể diễn giải text như code. Dùng `&` với executable và arguments riêng khi cần chạy công cụ.

### Bài tập G — `& $wholeCommand` có tương đương parse cả chuỗi?

```powershell
$wholeCommand = 'whoami.exe /user'
& $wholeCommand
```

**Đáp án:** không. Call operator không tự parse string thành executable `whoami.exe` và argument `/user`; nó có thể cố gọi tên command chứa cả khoảng trắng. Không dùng `Invoke-Expression` để sửa; tách:

```powershell
& 'whoami.exe' '/user'
```

Chỉ chạy trên Windows có executable phù hợp.

### Bài tập H — Vì sao `shlex.quote` không đủ cho CMD?

**Đáp án:** `shlex.quote` có phạm vi quote argument cho **POSIX shell**. CMD dùng metacharacters, expansion, escaping và processing khác. Một giá trị được quote theo POSIX không chứng minh an toàn khi đưa qua `cmd /c`, batch, hoặc shell Windows khác.

### Bài tập I — `shell=False` có bảo vệ được mọi batch file?

**Đáp án:** không nên khẳng định như vậy. `.bat`/`.cmd` là script của CMD và có thể đi qua command processor tùy OS/runtime. Với dữ liệu không tin cậy, ưu tiên executable native có API rõ, hoặc thiết kế wrapper batch/quoting theo đúng Windows được kiểm thử.

### Bài tập J — Một file JSON hợp lệ có loại bỏ injection?

```json
{"filename":"a; b.csv"}
```

**Đáp án:** không. Parser JSON chỉ xác nhận định dạng và trả string; nếu ứng dụng nối string ấy vào `sh -c`, shell có thể diễn giải nó như mã. Phải giữ **data boundary** ở tầng gọi process.

### Bài tập K — SSH có thể có hai shell?

**Câu hỏi:** `ssh host "tool $value"` được gõ trong Bash host. Vì sao quote local không bảo đảm an toàn?

**Đáp án:** Bash host có thể mở rộng biến trước khi SSH nhận chuỗi; SSH client/server có thể tạo một **remote command string** để shell từ xa parse tiếp. Cần fixed remote command/script, data channel riêng hoặc API có contract rõ, không chỉ quote một lần.

### Bài tập L — Docker `exec` trực tiếp có shell parser không?

```bash
docker exec demo echo 'a; b'
```

**Đáp án:** host shell phân tích single quotes để tạo argument; Docker yêu cầu chạy `echo` trực tiếp trong container. **Không có shell container được thêm mặc định** để parse dấu `;` như command separator. Nếu thêm `sh -c` và ghép data vào script string, sẽ tạo rủi ro ở lớp tiếp theo.

### Bài tập M — CI expression được thay vào `run:`

**Câu hỏi:** tại sao nội suy PR title trực tiếp vào một dòng shell script trong CI có thể nguy hiểm dù YAML có double quotes?

**Đáp án:** template engine có thể thay input **trước khi shell parser đọc script**, khiến giá trị trở thành **một phần source code**. Đưa giá trị vào environment/argument và giữ script cố định giúp bảo vệ ranh giới này; vẫn cần validation, least privilege và không log secrets.

### Bài tập N — Exec form có hết mọi injection?

Một CLI được gọi trực tiếp với argument `-unsafe-flag`. Có thể phát sinh rủi ro?

**Đáp án:** có. Không có shell injection ngầm, nhưng CLI có thể hiểu input như **option**. Cần đọc hợp đồng CLI, dùng `--` khi được hỗ trợ đúng vị trí, và giới hạn những values/options được phép.

### Bài tập O — `--` có áp dụng cho mọi công cụ?

**Đáp án:** không. Nhiều Unix CLI hỗ trợ `--` để kết thúc options, nhưng parser tùy chỉnh, subcommands hoặc ứng dụng Windows có thể dùng cú pháp khác. Không coi `--` là thay thế cho validation và kiểm thử trên executable đích.

### Bài tập P — Không có shell injection nhưng vẫn đọc nhầm file

Một ứng dụng gọi `cat` bằng argv trực tiếp, filename là `../../private/key`.

**Đáp án:** lỗi có thể là **path traversal/authorization**, không cần command injection. Cần root containment, kiểm tra symlink/TOCTOU, quyền filesystem và hạn chế file mà ứng dụng được phép đọc.

### Bài tập Q — `$()` trong biến Bash

```bash
value='$(printf SECOND_MARKER)'
printf '%s\n' "$value"
```

**Đáp án:** string `$(printf SECOND_MARKER)` trong value được in **literal**. Không có thêm vòng parse nên command substitution trong nội dung biến không chạy. Nếu source code trực tiếp chứa `"$(printf SECOND_MARKER)"` thì shell **có** xử lý substitution; nếu dùng `eval`, còn có thể tạo vòng parse mới.

### Bài tập R — PATH bị thay thì argument list có đủ không?

**Đáp án:** không. Nếu caller chọn executable chỉ bằng một tên ngắn và PATH bị điều khiển, có thể chạy **sai binary** dù arguments hoàn toàn an toàn về quoting. Dùng trusted executable path, permissions và kiểm tra version/identity theo policy.

### Bài tập S — Vì sao exit code 0 không chứng minh không bị injection?

**Đáp án:** một shell command string có thể thực hiện nhiều bước rồi trả mã của bước cuối. Một lệnh ngoài ý muốn cũng có thể kết thúc thành công. Cần kiểm tra command construction, process/arguments và tác dụng phụ; không dựa duy nhất vào exit code hoặc việc stderr rỗng.

### Bài tập T — Đề xuất thiết kế an toàn cho một API xuất báo cáo

**Yêu cầu:** người dùng chọn project ID và format, hệ thống gọi công cụ tạo report. Hãy nêu ít nhất sáu kiểm soát.

**Đáp án mẫu:**

1. API chỉ nhận `project_id` và `format`, không nhận nguyên `command`.
2. `format` được kiểm tra bằng allowlist; project ID được authorization.
3. Server tự ánh xạ ID thành path nằm trong workspace được phép.
4. Executable được pin từ một đường dẫn/allowlist đáng tin.
5. Lời gọi dùng **argv list**, không ghép `shell=True`/`sh -c` từ user input.
6. Nếu cần shell để phối hợp, script là **mã cố định** và dữ liệu đi qua positional parameters/stdin.
7. User/service account có quyền tối thiểu và không nhận secrets không cần.
8. Có timeout, output quota, đọc stdout/stderr độc lập và xử lý mã thoát.
9. Artifact được validate trước publish; retry chỉ khi idempotent.
10. Log có redaction, lưu trạng thái lỗi spawn/exit/timeout riêng.

Đây không phải checklist phải có đúng 10 field trong mọi chương trình, mà là những **ranh giới cần được xử lý theo hợp đồng thực tế**.

### 20.1. Tự kiểm tra ba nhận định

Sau bộ bài tập, tự xác nhận:

- **Một string chứa dấu đặc biệt không tự độc hại; nguy cơ xuất hiện khi nó được trao quyền thay cú pháp hoặc options.**
- **Quote đúng cho parser A không chứng minh an toàn khi parser B sẽ xử lý lại.**
- **Chuyển từ shell string sang argv là bước rất quan trọng nhưng vẫn cần path, option, quyền và input validation.**

Nếu hiểu cả ba nhận định, bạn có thể phân tích phần lớn lỗi “lệnh chạy đúng trên máy tôi nhưng nguy hiểm trong CI/container/SSH” một cách có hệ thống.

## 21. Checklist để thiết kế và review lời gọi shell an toàn

### 21.1. Xác định nguồn dữ liệu

- **Nguồn:** text đến từ user, HTTP, webhook, file, Git, CI, environment hay source cố định?
- **Độ tin cậy:** ai có thể sửa giá trị trước thời điểm job chạy?
- **Giới hạn:** có giới hạn kích thước, encoding và format hợp lệ không?
- **Nghiệp vụ:** input có thể được biểu diễn bằng project ID, enum, filename ID hoặc options allowlist thay vì command string không?
- **Bí mật:** giá trị có chứa token/password/PII không và có cơ chế redaction không?
- **Quyền:** process sử dụng dữ liệu có quyền lớn hơn người đã tạo dữ liệu không?

### 21.2. Xác định mọi parser

- **Parser đầu tiên:** Python/JavaScript/C# string syntax, Bash host, PowerShell host hay CMD?
- **Template:** YAML/JSON/CI/Makefile có interpolate trước khi tạo command không?
- **Shell:** có `eval`, `Invoke-Expression`, `sh -c`, `bash -c`, `cmd /c`, `powershell -Command` không?
- **Lớp từ xa:** SSH, Docker, Kubernetes hoặc agent có thể chuyển chuỗi thành script để parse lại không?
- **Parser của tool:** giá trị có là option, regex, script, pattern, response file hay path không?
- **Lớp hệ điều hành:** executable có đúng format, platform, interpreter và quyền không?
- **Số vòng parse:** có dấu quote bị loại bỏ trước khi giá trị đến shell tiếp theo không?

### 21.3. Ưu tiên cấu trúc gọi trực tiếp

- **Executable:** đường dẫn được xác minh/allowlist thay vì tên từ user?
- **Arguments:** truyền bằng list/array, không tự nối tất cả với dấu cách?
- **Không shell mặc định:** `shell=False`/`UseShellExecute=false` hoặc API tương đương đã dùng đúng?
- **Windows caveat:** có tránh hiểu sai `.bat/.cmd` và native argument parser?
- **Quote:** không tự thêm quote kiểu shell vào một argument string của API?
- **Dữ liệu rỗng:** một argument rỗng vẫn được truyền đúng thay vì mất vị trí?
- **Khoảng trắng:** path có dấu cách, Unicode, quote, newline được giữ nguyên như dữ liệu?
- **Không chuyển ngược sang source:** một helper có gọi `eval` hay `-c` sau khi bạn đã dùng argv không?

### 21.4. Nếu cần shell

- **Code cố định:** source shell nằm trong script/template được code review và không có input chưa tin cậy được chèn vào?
- **Dữ liệu riêng:** dùng `"$1"`/`"$@"`, environment hoặc stdin theo contract?
- **Shell đúng:** POSIX sh, Bash, PowerShell, CMD được xác định rõ trên OS đích?
- **Positional parameters:** với `sh -c`, argument đầu sau script có đang được dùng làm `$0` không?
- **Array:** trong Bash có dùng `"${args[@]}"`/`"$@"` đúng khi forward?
- **Không eval:** có tránh `eval`, `Invoke-Expression` hoặc tái tạo shell source từ untrusted text?
- **Remote:** với SSH/Docker có phân biệt host shell và remote/container shell?
- **CI:** expression chưa tin cậy có được đưa vào variable/data thay vì trực tiếp thành script line?
- **Fallback:** nếu shell không có trong container, có API/process thay thế không?

### 21.5. Kiểm soát ngoài shell injection

- **Option injection:** CLI có hỗ trợ `--`/literal mode và dùng đúng vị trí không?
- **Path boundary:** path được canonicalize/kiểm soát root, symlink và race không?
- **Working directory:** cwd có thể làm tool đọc nhầm config/plugin/file không?
- **Environment:** có loại bỏ biến không cần và không kế thừa secrets vô tội vạ không?
- **PATH lookup:** có nguy cơ chạy binary không đáng tin theo tên không?
- **Quyền:** user/container quyền tối thiểu, volumes và network hợp lệ không?
- **Output:** stdout/stderr không bị gộp làm hỏng schema; logs được escape/redact không?
- **Resource:** có timeout, kích thước output, stdin EOF và dọn child process không?
- **Side effects:** exit nonzero/timeout có thể đã tạo file/gửi request; retry có idempotency không?
- **Artifacts:** output được validate trước khi publish và không ghi đè nhầm file ngoài quyền không?

### 21.6. Kiểm thử và quan sát

- **Test boundaries:** input có khoảng trắng, quote, dấu `;`, `$()`, unicode, newline, ký tự `-` đầu string, string rỗng?
- **Test trên đúng platform:** Bash vs sh, PowerShell 5.1 vs 7, Linux vs Windows CMD/batch?
- **Test nhiều lớp:** local shell, SSH remote, Docker/Compose/Kubernetes, CI interpolation?
- **Test argument recorder:** có assert từng argv item nhận được đúng như dự kiến không?
- **Test lỗi:** spawn error, nonzero, timeout, output lớn, permission denied?
- **Không gây hại:** thí nghiệm dùng marker vô hại, process test và file tạm do test sở hữu?
- **Audit:** log đủ để phân loại lỗi nhưng không lộ secrets hay raw command không tin cậy?
- **Regression:** sau khi sửa, có test để không ai đưa shell string concatenation trở lại?

### 21.7. Bảng tổng hợp theo nền tảng

| Nền tảng/công cụ | Hình thức nên ưu tiên | Lỗi hay gặp |
| --- | --- | --- |
| POSIX/Bash | Quoted `"$@"`, `"${array[@]}"`, script cố định | `eval`, `sh -c` với string ghép |
| PowerShell | `&` với executable và arguments riêng, splatting | `Invoke-Expression`, string `-Command` |
| CMD/batch | Tránh command string từ input; wrapper có contract rõ | `cmd /c`, `CALL`, expansion `%VAR%` |
| Python | `subprocess.run([exe, arg], shell=False)` | `shell=True` và string concatenation |
| Node.js | `spawn`/`execFile`, `shell:false` khi thích hợp | `exec` hoặc `shell:true` |
| .NET | `ProcessStartInfo.ArgumentList`, executable tin cậy | Tự ghép `Arguments`, parser native Windows |
| Go | `exec.Command(exe, args...)` | Tự bọc `sh -c` hoặc nhận executable tùy ý |
| Java | `ProcessBuilder` với list arguments | Tự tạo shell command string qua wrapper |
| SSH | Command/script cố định + data channel rõ | Local quote bị mất, remote shell parse lại |
| Docker | `docker exec container exe arg...` | `sh -c` nhận data ghép, context nhầm |
| Compose | Command/entrypoint list, phân biệt interpolation | `$VAR` bị thay ở Compose thay vì trong container |
| Kubernetes | `command`/`args` list, explicit shell khi cần | Coi mỗi string như shell script tự động |
| CI/CD | Input vào environment/args; fixed run script | Nội suy PR title/branch trực tiếp vào `run:` |

Một checklist dài không có nghĩa mọi hệ thống phải dùng tất cả kỹ thuật. Ý nghĩa là **đặt đúng câu hỏi ở đúng boundary** và ghi lại quyết định phù hợp với threat model.

## 22. Kết luận: bảo vệ ranh giới mã và dữ liệu qua mọi lớp

**Command injection xảy ra khi nội dung vốn phải là dữ liệu được đưa vào vị trí có thể trở thành cú pháp lệnh.** Phép ghép chuỗi không luôn xấu: ghép text để hiển thị có thể hợp lệ. Nó trở nên rủi ro khi kết quả được trao cho `eval`, `sh -c`, `cmd /c`, `Invoke-Expression`, một CI script generator hoặc remote shell để **phân tích thành mã**.

Điểm quan trọng không phải “cấm mọi dấu đặc biệt”. Trong Bash, một biến đã quote có thể chứa dấu chấm phẩy nhưng không tự chạy command thứ hai; command substitution viết **trong source** lại khác với chuỗi `$()` được truyền dưới dạng dữ liệu. Trong PowerShell, string thường không tự trở thành script nếu không gọi một API evaluation khác. Trên Windows, CMD/batch và native argument parsing cần được kiểm tra riêng, không áp quy tắc quote POSIX một cách máy móc.

Khi có nhiều lớp như SSH, Docker, Compose, Kubernetes và CI, **một giá trị có thể được nội suy rồi parse lại ở tầng khác**. Cách giảm rủi ro tốt nhất là **giảm số tầng parse**, dùng **executable và argument list có cấu trúc**, giữ shell code cố định khi thật sự cần và truyền dữ liệu qua arguments, stdin hoặc environment theo hợp đồng rõ. Sau đó phải tiếp tục bảo vệ **option/path parsing, executable identity, quyền thực thi, secrets, timeout, output và retry**.

**Quy tắc thực hành:** *Không biến input chưa tin cậy thành source code của shell; không giả định quote cho lớp này bảo vệ lớp sau; kiểm tra đúng executable, argv và quyền của process đích*. Áp dụng nhất quán những nguyên tắc đó giúp workflow Bash, PowerShell, CMD và ứng dụng gọi CLI **an toàn hơn, minh bạch hơn và dễ kiểm thử hơn**.
