# Truyền đối số native và chế độ tương thích theo phiên bản

> **Chương:** PowerShell
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script PowerShell gọi chương trình `.exe` với đường dẫn có dấu cách, đối số rỗng hoặc chuỗi chứa dấu nháy kép. Trên máy dùng Windows PowerShell 5.1, chương trình nhận một danh sách đối số; khi chạy lại dưới PowerShell 7.3 trở lên, danh sách có thể khác. Trên Windows, việc gọi một file `.cmd` có thể lại dùng cách truyền đối số khác cách gọi trực tiếp một `.exe`, ngay **trong cùng một phiên PowerShell**.

Đây không nhất thiết là lỗi của chương trình đích. PowerShell có **hai lớp xử lý**: parser của PowerShell phân tích câu lệnh bạn gõ, sau đó engine chuyển các đối số đã phân tích sang cơ chế khởi chạy ứng dụng native. Ở Windows, ứng dụng native thường nhận một **command-line string** qua API khởi tạo process rồi tự diễn giải nó thành các đối số theo runtime của mình; trên hệ Unix-like, process thường nhận mảng `argv` từ hệ điều hành. Vì vậy, một cách ghép chuỗi “chạy được trên laptop” có thể không bảo toàn đúng dấu nháy, giá trị rỗng hoặc ranh giới đối số ở môi trường khác.

Từ PowerShell **7.3**, biến tùy chọn `$PSNativeCommandArgumentPassing` cho phép chọn các chế độ `Legacy`, `Standard` và `Windows`. Bài này hướng dẫn cách chọn chế độ có kiểm soát, truyền **mỗi đối số như một giá trị riêng** thay vì tự ghép chuỗi, kiểm tra chính xác `argv` chương trình nhận được, phân biệt `&`, `--%`, `--`, `Start-Process`, `cmd.exe /c` và xử lý mã thoát sau khi chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt PowerShell **cmdlet/function/scriptblock** với **native executable**.
2. Giải thích hai tầng parse: PowerShell tokenization và cách ứng dụng đích diễn giải command line/`argv`.
3. Dùng toán tử gọi `&` để thực thi đường dẫn executable nằm trong biến.
4. Đặt đường dẫn có dấu cách, dấu nháy kép và dấu gạch chéo ngược đúng cách.
5. Dùng **mảng đối số và splatting** thay cho ghép command thành một chuỗi.
6. Hiểu vì sao `''` là **một đối số rỗng**, khác với không truyền đối số.
7. Phân biệt dấu nháy dùng làm cú pháp PowerShell và dấu `"` thật cần truyền vào chương trình.
8. Biết thay đổi cơ chế truyền đối số native từ PowerShell 7.3.
9. Nhận biết ba chế độ `Legacy`, `Standard`, `Windows` và giá trị mặc định theo hệ điều hành.
10. Giải thích đường tương thích `Legacy` tự động với một số chương trình Windows/batch.
11. Kiểm tra `$PSVersionTable`, chế độ hiện tại và khả năng hỗ trợ trước khi dùng tính năng mới.
12. Thay đổi chế độ **trong phạm vi có chủ đích**, không sửa profile toàn cục bừa bãi.
13. Hiểu cách `--%` khác `--`, dấu quote thông thường và end-of-options do ứng dụng tự định nghĩa.
14. Biết giới hạn của `Start-Process -ArgumentList` đối với chuỗi có khoảng trắng và quote.
15. Thu status bằng `$LASTEXITCODE`, phân biệt nó với `$?` và error stream.
16. Kiểm tra dữ liệu Unicode/encoding và khác biệt giữa **arguments** và **stdin/stdout**.
17. Tránh injection do `Invoke-Expression`, `cmd /c` hoặc file `.bat` phải parse lại dữ liệu không tin cậy.
18. Thiết kế script chạy được trên Windows PowerShell 5.1 và PowerShell 7 khi có yêu cầu.
19. Tạo bài kiểm thử quan sát `argv` thực tế cho khoảng trắng, empty string, quote và dấu `-`.
20. Xây quy trình chẩn đoán lỗi native invocation trong CI/CD mà không in lộ secret.

## 2. Native command là gì?

Trong PowerShell, bạn có thể gọi nhiều loại command:

| Loại | Ví dụ | Cơ chế chính |
| --- | --- | --- |
| Cmdlet | `Get-ChildItem -LiteralPath ...` | PowerShell parameter binding; đầu vào/đầu ra thường là object. |
| Function | `function Test-Config { ... }` | PowerShell argument binding và scope. |
| Script PowerShell | `.\build.ps1 -Target Debug` | Script được PowerShell chạy và bind tham số. |
| Native executable | `git.exe`, `python.exe`, `dotnet.exe`, `git`, `/usr/bin/grep` | PowerShell tạo process; chương trình tự parse các đối số của nó. |
| Batch/command script | `.bat`, `.cmd` trên Windows | Thường liên quan `cmd.exe`; có thêm tầng parse, expansion và quoting. |

Sự khác biệt quan trọng: Native program **không tự hiểu** PowerShell parameters như `-LiteralPath`, `-ErrorAction` hoặc pipeline object. Nó nhận các giá trị mà PowerShell truyền sang process, rồi dùng **CLI contract của chính chương trình đích**.

Ví dụ:

```powershell
Get-ChildItem -LiteralPath 'C:\My Project'
```

và:

```powershell
git -C 'C:\My Project' status
```

đều có đường dẫn chứa dấu cách, nhưng dòng thứ nhất được **cmdlet binder** xử lý, còn dòng thứ hai có **native invocation** và parser của Git.

## 3. Bản đồ luồng truyền đối số

```mermaid
flowchart TD
    A["Mã PowerShell"] --> B["Parser PowerShell\nquotes, variables, operators"]
    B --> C["Các giá trị argument đã phân tích"]
    C --> D{"Phiên bản và chế độ passing"}
    D -->|"Legacy"| E["Cơ chế lịch sử\ncó thể mất empty/quote"]
    D -->|"Standard"| F["Cơ chế mới\nbảo toàn ranh giới tốt hơn"]
    D -->|"Windows"| G{"Đích thuộc nhóm fallback?"}
    G -->|Có| E
    G -->|Không| F
    E --> H["API tạo process / runtime của đích"]
    F --> H
    H --> I["Các đối số mà chương trình thực sự nhận"]
```

Cùng một giá trị `"a b"` có thể đi qua ít nhất hai ranh giới:

1. **PowerShell parser** hiểu literal/variable và quyết định giá trị bạn muốn truyền.
2. **Native argument passing** biểu diễn các giá trị đó cho OS và ứng dụng đích.

Ở Windows còn có thể có bước `cmd.exe` parse **lần hai** nếu bạn gọi `.bat`/`.cmd` hoặc dùng `/c`. Vì vậy, debug phải xác định lỗi xảy ra ở **tầng nào**, không chỉ thêm backtick/quote theo cảm tính.

## 4. Hai kiểu chuỗi cơ bản trong PowerShell

Chuỗi nháy đơn:

```powershell
$who = 'Mai'
'Hello $who'
```

thường giữ `$who` dưới dạng ký tự literal.

Chuỗi nháy kép:

```powershell
$who = 'Mai'
"Hello $who"
```

mở rộng biến thành `Hello Mai`.

Đối với đường dẫn không cần interpolation:

```powershell
'C:\Program Files\Example\tool.exe'
```

là chuỗi literal. Một dấu backslash đơn **không** tự đóng vai trò escape như trong nhiều ngôn ngữ lập trình khác.

### Đối số có dấu nháy thật

```powershell
$literalQuote = 'a"b'
```

Giá trị chứa đúng ba ký tự `a`, `"`, `b`. Dấu nháy đơn chỉ là **cú pháp delimiting của PowerShell**; chúng không đi vào giá trị. Nếu một native application cần nhận chính ký tự `"`, engine truyền đối số phải bảo toàn được nó theo chế độ tương ứng.

## 5. Backtick là escape của PowerShell, không phải backslash

Trong PowerShell, **backtick** (`` ` ``) là ký tự escape trong các trường hợp cú pháp liên quan; ví dụ:

```powershell
"She said `"hello`""
```

tạo một chuỗi chứa dấu nháy kép.

Một số điểm dễ nhầm:

- `\` không phải escape tổng quát của PowerShell.
- Trong một chuỗi nháy đơn, không cần escape `$` để giữ literal.
- Muốn có dấu nháy đơn bên trong chuỗi nháy đơn, có thể dùng hai dấu nháy đơn liên tiếp.
- Quoting **mã PowerShell** khác quoting của **Windows command-line string** mà một chương trình native sẽ parse.
- Một chương trình native có parser riêng có thể không tuân theo cùng quy tắc với runtime C/C++ chuẩn.

**Đừng biến toàn bộ đối số thành một chuỗi escaped nhiều lớp** khi có thể truyền mỗi giá trị riêng.

## 6. Đường dẫn executable có dấu cách: dùng `&`

Nếu đường dẫn executable nằm trong một biến:

```powershell
$exe = 'C:\Program Files\Example Tool\tool.exe'
```

thì:

```powershell
& $exe --version
```

là cách gọi phù hợp **nếu file đích tồn tại**.

Không viết:

```powershell
# Không gọi chương trình; chỉ tạo/in một chuỗi:
$exe --version
```

như một “chuỗi lệnh” rồi mong PowerShell tự parse nội dung biến thành command. **`&`** gọi một command **đã được xác định**, với các argument theo sau.

### Đường dẫn chứa dấu cách cần hai loại quote khác nhau

```powershell
$exe = 'C:\Program Files\Example Tool\tool.exe'
$inputFile = 'C:\Work Files\input data.csv'

& $exe '--input' $inputFile
```

- Quote của `$exe` giúp giữ đường dẫn executable là một giá trị.
- `$inputFile` là **một argument value**, dù nó chứa dấu cách.
- Bạn không cần tự chèn các ký tự `"` thật vào `$inputFile` chỉ để bảo vệ dấu cách trong cú pháp PowerShell thông thường.

## 7. `&` không thực thi văn bản như một script shell

Toán tử gọi không phải `eval`.

```powershell
$program = 'git'
& $program --version
```

là lời gọi đến command đã phân giải từ `$program`.

Ngược lại:

```powershell
$commandLine = 'git --version'
& $commandLine
```

không được hiểu thành “chạy `git` với `--version`” như khi gõ command line tương tác; PowerShell tìm một command có tên là **toàn bộ chuỗi** đó.

Đó là lý do nên lưu:

```powershell
$program = 'git'
$nativeArgs = @('--version')
& $program @nativeArgs
```

thay vì nhồi cả tên command lẫn đối số vào một chuỗi. Cách này cũng tránh nhu cầu dùng `Invoke-Expression`, vốn có nguy cơ thực thi nội dung đầu vào không tin cậy.

## 8. Một đối số hay hai đối số?

So sánh:

```powershell
& $exe '--output' 'C:\Reports\annual report.csv'
```

với:

```powershell
& $exe '--output=C:\Reports\annual report.csv'
```

Chúng đại diện hai **CLI contract khác nhau**:

- Cách đầu truyền hai đối số: `--output`, `C:\Reports\annual report.csv`.
- Cách sau truyền một đối số: `--output=C:\Reports\annual report.csv`.

Cả hai có thể hợp lệ nếu ứng dụng hỗ trợ. PowerShell không có nhiệm vụ đoán parser của ứng dụng đích.

### Đừng tự nối thêm dấu nháy nếu không cần

```powershell
# Với PowerShell 7.3+ Standard, nên truyền giá trị thực:
$path = 'C:\Reports\annual report.csv'
& $exe '--output' $path
```

Đừng tự chuyển `$path` thành chuỗi có thêm dấu `"` ở đầu/cuối rồi mặc định chúng chỉ dùng để giữ dấu cách. Trong chế độ mới, chương trình có thể nhận **dấu nháy thật** không mong muốn.

## 9. Mảng là đơn vị truyền đối số tự nhiên

Một mảng giúp tách ranh giới các argument:

```powershell
$nativeArgs = @(
    '--input'
    'C:\Work Files\data.csv'
    '--format'
    'json'
    '--quiet'
)

& $exe @nativeArgs
```

Với splatting `@nativeArgs`, PowerShell lấy các phần tử trong mảng làm **các argument theo thứ tự** cho lời gọi.

Lợi ích:

- Khoảng trắng nằm trong một phần tử, không vô tình tách thành nhiều đối số.
- Có thể thêm/bỏ option theo điều kiện.
- Không cần viết một parser tự chế để ghép chuỗi.
- Dễ test số phần tử và nội dung từng argument.
- Giúp code review thấy rõ flag nào đi với value nào.

**Điều kiện:** Mảng argument vẫn chịu quy tắc **native argument passing** của phiên PowerShell. Trên legacy, những trường hợp như empty string hoặc quote bên trong phần tử vẫn có thể thay đổi khi tới đích.

## 10. Splatting không phải một câu lệnh được ghép sẵn

Ví dụ:

```powershell
$nativeArgs = @('--name', 'Mai Nguyen', '--dry-run')
& $exe @nativeArgs
```

mang ý nghĩa **ba đối số**.

Không nhầm với:

```powershell
$joined = $nativeArgs -join ' '
& $exe $joined
```

Cách thứ hai truyền **một giá trị** chứa chuỗi `--name Mai Nguyen --dry-run`, không phải ba argument.

Một số application có thể nhận raw command line theo cú pháp riêng, nhưng đó là trường hợp cụ thể, không phải mặc định cho mọi chương trình native.

## 11. Empty string là một argument hợp lệ

Giả sử một công cụ phân biệt:

```text
tool --label ""
```

với:

```text
tool --label
```

Ở cấp `argv`, hai trường hợp này khác nhau:

| Trường hợp | Danh sách dự kiến |
| --- | --- |
| Truyền một empty value | `["--label", ""]` |
| Không truyền value | `["--label"]` |

Trong PowerShell:

```powershell
$nativeArgs = @('--label', '')
& $exe @nativeArgs
```

về mặt ý định tạo **hai argument**, phần tử thứ hai có độ dài bằng `0`.

**Vấn đề tương thích:** Windows PowerShell 5.1 và nhiều phiên PowerShell trước 7.3 dùng cơ chế truyền đối số lịch sử có thể **bỏ mất empty string** trong các tình huống native invocation. PowerShell 7.3+ ở chế độ `Standard` và đường `Windows` không fallback giữ empty argument tốt hơn.

Do đó, nếu tool yêu cầu phân biệt empty với missing, **phải kiểm thử thực tế với engine, OS và executable đích**.

## 12. Dấu `"` nằm bên trong một đối số

Ví dụ một API nhận giá trị:

```text
title=He said "hello"
```

Một giá trị PowerShell:

```powershell
$value = 'title=He said "hello"'
& $exe $value
```

về ý định là **một argument** chứa dấu `"` thật.

PowerShell 7.3+ ở chế độ `Standard` được thiết kế bảo toàn hơn **embedded quotes** và empty arguments. Ở `Legacy`, các mẹo escape lịch sử phụ thuộc hệ đích và có thể cần khác.

### Đừng đưa ra “một chuỗi escaped đúng cho tất cả”

Các công cụ có thể parse:

- theo quy ước của runtime C trên Windows;
- bằng parser riêng;
- theo `cmd.exe` nếu là batch;
- qua bộ wrapper hoặc launcher trung gian;
- theo kiểu Unix argv trên Linux/macOS.

Vì thế, mục tiêu là **xác minh argument mà chương trình nhận được**, không chỉ nhìn câu lệnh PowerShell có vẻ được quote đúng.

## 13. Dấu backslash cuối đường dẫn

Một case đáng thử là:

```powershell
$path = 'C:\Work Folder\'
& $exe '--directory' $path
```

Giá trị có dấu cách và kết thúc bằng `\`. Ở một số lớp biểu diễn command line của Windows, dấu backslash ngay trước dấu `"` có quy tắc escape/đếm số lượng đặc biệt. Nếu bạn tự ghép:

```powershell
# Phản ví dụ: tự ghép quote thủ công dễ sai ở ranh giới.
$rawLine = '--directory "' + $path + '"'
```

thì string đã ghép có thể không được chương trình đích parse như bạn kỳ vọng.

**Ưu tiên:** Giữ `$path` là một value; truyền trực tiếp trong `Standard` khi có thể. Với `Start-Process -ArgumentList` hoặc Windows PowerShell legacy, phải áp quy tắc quoting của **API và parser đích**, không dùng một phép thêm dấu `"` giản đơn.

## 14. Option bắt đầu bằng `-` không nhất thiết là tham số PowerShell

Ví dụ native CLI:

```powershell
& $exe '--output' 'out.json' '--verbose'
```

PowerShell thường chuyển các token option này cho **ứng dụng native**; nó không tự bind `--output` như parameter của một cmdlet.

Nhưng ứng dụng có thể diễn giải `-` hoặc `--` theo quy tắc riêng. Chẳng hạn nhiều Unix-style CLI dùng `--` để đánh dấu “hết options”.

```powershell
& $exe '--' '-report.txt'
```

Ở đây `--` là một **argument** gửi tới native executable; nếu chương trình đích hiểu nó như end-of-options thì `-report.txt` có thể được xem là tên file. Nếu chương trình không hỗ trợ `--`, tác dụng có thể khác.

### Có dấu `-` trong dữ liệu không đồng nghĩa phải escape PowerShell

Nếu dữ liệu nằm trong một phần tử mảng:

```powershell
$nativeArgs = @('--name', '-draft')
& $exe @nativeArgs
```

thì vấn đề là **parser của ứng dụng đích** có xem `-draft` là option hay value không. Xem tài liệu ứng dụng và dùng cú pháp kiểu `--name=-draft` nếu contract hỗ trợ.

## 15. PowerShell 5.1: hành vi lịch sử

**Windows PowerShell 5.1** (`powershell.exe`) sử dụng cách truyền đối số native cũ. Đối với những trường hợp khó:

- Empty arguments có thể bị loại.
- Embedded quotes có thể bị mất hoặc cần escape đặc biệt.
- Ranh giới argument trong command line Windows có thể bị ảnh hưởng khi PowerShell ghép string.
- Những ví dụ internet dùng chuỗi backslash/quote kép có thể chỉ phù hợp một trường hợp runtime đích.
- Đường tương thích này không tự được nâng cấp chỉ vì cài PowerShell 7 song song.

Trong những script cũ, có thể thấy:

```powershell
& $exe '\"some quoted value\"'
```

hoặc các biến thể escape khác. **Không coi chúng là pattern bắt buộc trên PowerShell 7.3+**: các ký tự vốn dùng như workaround có thể được truyền literal trong chế độ mới và làm ứng dụng nhận dữ liệu sai.

Muốn hỗ trợ 5.1, hãy ghi rõ những argument shapes được phép và kiểm thử trên đúng runtime này.

## 16. PowerShell 7.0–7.2: chưa có chế độ mới của 7.3

PowerShell 7 chạy đa nền tảng, nhưng **đổi mới lớn về native argument passing** được đưa vào ở PowerShell **7.3**.

Vì vậy, không nên viết:

```powershell
$PSNativeCommandArgumentPassing = 'Standard'
```

rồi kết luận PowerShell 7.0/7.1/7.2 đã hỗ trợ semantics như 7.3. Trên bản cũ, tên biến đó không tự kích hoạt feature mới tương ứng.

**Quy tắc kiểm tra:** Bắt đầu bằng phiên bản host **thực sự chạy script**, không suy từ tên lệnh `pwsh` hoặc việc máy đã cài một phiên bản PowerShell mới ở đường dẫn khác.

## 17. PowerShell 7.3+: ba chế độ `Legacy`, `Standard`, `Windows`

PowerShell 7.3 bổ sung biến preference:

```powershell
$PSNativeCommandArgumentPassing
```

Các giá trị được hỗ trợ:

| Giá trị | Mục đích | Hệ quả chính |
| --- | --- | --- |
| `Legacy` | Tương thích cách truyền đối số lịch sử. | Có những giới hạn cũ với empty strings và quotes. |
| `Standard` | Truyền đối số với semantics mới, bảo toàn ranh giới tốt hơn. | Thích hợp cho native executable thông thường khi chương trình đích parse theo quy tắc dự kiến. |
| `Windows` | Dùng cơ chế mới, trừ một số chương trình/script Windows tự fallback legacy. | Giúp tương thích với file batch/command và một số host Windows cụ thể. |

Giá trị mặc định được tài liệu PowerShell hiện đại mô tả:

- Trên **Windows**: `Windows`.
- Trên **Linux/macOS**: `Standard`.

Đây là **preference của phiên PowerShell**, không phải biến môi trường tên `PSNativeCommandArgumentPassing` của Windows Registry. Không dùng `[Environment]::SetEnvironmentVariable` để đổi mode này.

## 18. `Windows` mode không có nghĩa mọi executable dùng Legacy

Mặc định `Windows` có **hai đường**:

1. Với native executable thông thường không nằm trong danh sách fallback, dùng hành vi gần `Standard`.
2. Với một số chương trình/batch được nhận diện, dùng **Legacy** để tương thích.

Ví dụ khái niệm trên Windows:

```powershell
$PSNativeCommandArgumentPassing = 'Windows'

& 'C:\Tools\custom.exe' @nativeArgs
& $env:ComSpec '/d' '/c' 'echo demo'
```

Lời gọi thứ nhất thường đi qua đường chuẩn mới nếu executable không thuộc nhóm fallback; lời gọi thứ hai dùng `cmd.exe`, thuộc nhóm fallback. Hai lời gọi có thể chịu cách truyền khác nhau ngay trong cùng session.

**Vì vậy:** Khi đánh giá một lỗi, cần ghi lại **tên/loại executable đích**, không chỉ `PowerShellVersion=7.5` và mode `Windows`.

## 19. Những đích fallback trong `Windows` mode

Theo tài liệu Microsoft Learn cho PowerShell 7.6, chế độ `Windows` sử dụng đường `Legacy` với những lệnh/đuôi file được nhận diện gồm:

| Tên chương trình cụ thể | Đuôi file |
| --- | --- |
| `cmd.exe` | `.bat` |
| `cscript.exe` | `.cmd` |
| `find.exe` | `.js` |
| `sqlcmd.exe` | `.vbs` |
| `wscript.exe` | `.wsf` |

Bảng này **chia theo hai cột độc lập**: các executable ở cột trái và các **đuôi file** ở cột phải đều thuộc danh sách fallback; không phải cặp ánh xạ từng hàng. Danh sách có thể thay đổi theo bản PowerShell, nên phải kiểm tra tài liệu **phiên bản đang chạy**.

### Một điều tinh tế

Trên các bản tài liệu khác nhau có thể có danh sách tên executable được nêu khác nhau. Vì thế, khi yêu cầu tương thích nghiêm ngặt, **đừng hard-code một suy đoán về tất cả tên fallback**. Dùng `Trace-Command` hoặc bài test `argv` để xác minh target thực tế.

## 20. `Standard` khác `Windows` tại điểm nào?

Khi so sánh:

```powershell
$PSNativeCommandArgumentPassing = 'Standard'
```

với:

```powershell
$PSNativeCommandArgumentPassing = 'Windows'
```

phần khác biệt theo tài liệu là **cơ chế tự fallback Legacy** với những đích Windows được nhận diện. Với executable ngoài danh sách fallback, hai mode có cùng cơ chế mới.

Từ đó:

- Không cần đổi sang `Standard` chỉ vì muốn truyền đối số bình thường cho `.exe` không thuộc danh sách.
- Nếu `.cmd`/`.bat` yêu cầu cách parse lịch sử, `Windows` là default tương thích.
- Nếu một wrapper batch nhận dữ liệu có quote/empty, **đổi sang `Standard` không tự biến CMD thành parser argv an toàn**.
- Nếu phải hỗ trợ Unix/Linux, default `Standard` không tạo thêm cách parse của `cmd.exe`.

**Đừng kết luận Standard luôn “an toàn” và Windows luôn “cũ”**: đây là lựa chọn tương thích của engine đối với từng loại đích.

## 21. Chọn chế độ theo target, không theo cảm tính

Một bảng quyết định:

| Tình huống | Hướng xử lý đề xuất |
| --- | --- |
| PowerShell 7.3+ gọi `.exe` hoặc binary Unix thông thường | Dùng mảng argument và default mode; test case đặc biệt. |
| Trên Windows gọi `.cmd`/`.bat` | Hiểu fallback `Windows`, tránh dữ liệu không tin cậy qua parser CMD. |
| Legacy automation dựa vào quote escaping cũ | Giữ behavior được test hoặc refactor từng chỗ; không đổi toàn cục đột ngột. |
| CLI cần empty argument/embedded quote và chạy 7.3+ | Ưu tiên Standard semantics với executable hỗ trợ; xác minh argv. |
| Cần hỗ trợ Windows PowerShell 5.1 | Thiết kế/kiểm thử riêng cho Legacy; không yêu cầu biến mode mới. |
| Chạy đa nền tảng | Dùng `pwsh` version pinning, splatting và target native thực sự có trên OS. |
| Dữ liệu đầu vào không tin cậy cho `.bat` | Tránh truyền qua CMD nếu có API/direct executable khác. |

Điểm quyết định chính là **hợp đồng chương trình đích** và **phiên bản thực tế**, không phải “trên PowerShell thì cứ thêm hai dấu nháy”.

## 22. Xác định phiên bản và nền tảng trước khi gọi

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.Platform
$PSVersionTable.OS
```

Một số thuộc tính có thể khác hoặc vắng trên Windows PowerShell 5.1. Để kiểm tra portable hơn:

```powershell
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSVersion -ge [version]'7.3'
```

Nếu cần nhận diện Windows trong code chạy được trên **Windows PowerShell 5.1** lẫn PowerShell 7:

```powershell
$isWindowsPlatform =
    [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
```

Cách này xác định OS ở mức đủ dùng cho ví dụ; trong PowerShell Core trên các nền tảng hiện đại còn có các biến platform chuyên dụng như `$IsWindows`.

**Không suy luận phiên bản từ `$PSHOME` hoặc chỉ từ đường dẫn `pwsh.exe`** khi máy có thể cài nhiều bản side-by-side.

## 23. Đọc mode mà không tạo biến “giả” trên phiên bản cũ

Bởi mode mới xuất hiện từ 7.3, hãy kiểm tra phiên bản:

```powershell
$isModernPassing = $PSVersionTable.PSVersion -ge [version]'7.3'

if ($isModernPassing) {
    Write-Output "Mode: $PSNativeCommandArgumentPassing"
}
else {
    Write-Output 'Legacy native argument behavior; mode preference not supported'
}
```

Bạn cũng có thể dùng:

```powershell
Get-Variable -Name PSNativeCommandArgumentPassing `
    -ErrorAction SilentlyContinue
```

Nhưng **chỉ thấy một biến cùng tên không đủ chứng minh engine hiểu feature**: user có thể tự tạo biến đó trong phiên cũ. Kiểm tra **version** là điều kiện quan trọng.

## 24. Thử thay mode trong phạm vi hẹp

Trên PowerShell 7.3+:

```powershell
if ($PSVersionTable.PSVersion -lt [version]'7.3') {
    throw 'This experiment requires PowerShell 7.3 or newer'
}

$previousMode = $PSNativeCommandArgumentPassing

try {
    $PSNativeCommandArgumentPassing = 'Standard'

    # Chỉ gọi native executable đã được kiểm tra tại đây.
    Write-Output "Testing mode: $PSNativeCommandArgumentPassing"
}
finally {
    $PSNativeCommandArgumentPassing = $previousMode
}
```

### Vì sao không ghi thẳng vào `$PROFILE`?

Đặt preference toàn session có thể thay cách tất cả tool được gọi, bao gồm công cụ vốn dựa vào đường tương thích của Windows. Một thay đổi trong profile có thể làm vỡ installer, build script hoặc tool nội bộ ở những nơi không liên quan.

Hãy **test trong scriptblock/phiên riêng** hoặc lưu rồi phục hồi mode như ví dụ. Đừng để trạng thái thử nghiệm ảnh hưởng phần còn lại của terminal.

## 25. Bài lab đọc `argv` thật thay vì đoán

Muốn xem một native process nhận chính xác các đối số nào, bạn cần một **chương trình quan sát argv**. Nếu máy có Python 3 được cài đặt và đáng tin cậy:

```powershell
$python = (Get-Command python -ErrorAction Stop).Source

$probeArgs = @(
    'two words'
    ''
    'quote"inside'
    'C:\Folder With Spaces\'
    '-leading-dash'
)

& $python -c 'import sys; print(repr(sys.argv[1:]))' @probeArgs

$probeRc = $LASTEXITCODE
Write-Output "Probe exit: $probeRc"
```

Đây là lab **chỉ in `argv`**, không ghi file. Nếu máy dùng launcher/Store alias hoặc Python không tồn tại, cần chọn executable quan sát phù hợp khác; **không cài một runtime mới chỉ để thử bài lab**.

### Những gì cần xác minh

Trong `Standard` của PowerShell 7.3+ khi gọi Python executable thông thường, ta mong đợi năm phần tử:

```text
1. "two words"
2. ""
3. "quote\"inside"
4. "C:\Folder With Spaces\"
5. "-leading-dash"
```

Đây là **các giá trị mô tả**, không phải output nguyên văn `repr` của Python. Output thực tế của Python dùng dấu nháy và escape theo cú pháp biểu diễn list. Điểm cần xem là **số phần tử và nội dung từng phần tử**.

Kết quả khác ở Legacy hoặc launcher không phải Python executable trực tiếp là tín hiệu cần phân tích, không phải lý do sửa string dữ liệu bằng các quote chồng chéo ngay lập tức.

## 26. Lab so sánh các mode trên một executable

Khi có PowerShell 7.3+ và Python executable đáng tin:

```powershell
if ($PSVersionTable.PSVersion -lt [version]'7.3') {
    throw 'PowerShell 7.3+ required for this lab'
}

$python = (Get-Command python -ErrorAction Stop).Source
$probeArgs = @('a b', '', 'x"y', 'C:\A B\')
$oldMode = $PSNativeCommandArgumentPassing

try {
    foreach ($mode in 'Legacy', 'Standard', 'Windows') {
        $PSNativeCommandArgumentPassing = $mode
        Write-Output "Mode=$mode"

        & $python -c 'import sys; print(repr(sys.argv[1:]))' @probeArgs

        $rc = $LASTEXITCODE
        Write-Output "ExitCode=$rc"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $oldMode
}
```

Trong mode `Windows`, nếu `python` được resolve thành executable thông thường ngoài danh sách fallback, kết quả thường tương tự `Standard`; `Legacy` có thể khác.

**Không khẳng định output hoàn toàn giống trên mọi Python launcher**. Nếu `python` đi qua file `.cmd`, alias/launcher hoặc công cụ quản lý version, đường thực thi có thể có **tầng parse bổ sung**. Dùng `Get-Command -All python` và kiểm tra `.Source`/`.CommandType` để hiểu executable thực.

## 27. Bảng case phải test

Khi viết test gọi native tools, không chỉ thử một tham số không có dấu cách:

| Dữ liệu đầu vào | Giá trị mong đợi | Loại lỗi dễ bị bỏ sót |
| --- | --- | --- |
| `'hello'` | Một đối số `hello`. | Lỗi thông thường về tên executable. |
| `'a b'` | Một đối số chứa dấu cách. | Tách thành hai argument. |
| `''` | Một đối số **rỗng**. | Bị bỏ khỏi danh sách. |
| `'a"b'` | Một đối số có ký tự quote. | Quote bị mất hoặc thêm quote dư. |
| `'C:\A B\'` | Một path có dấu cách và backslash cuối. | Escape quote/backslash sai ở Windows. |
| `'--flag=value'` | Một argument option-value. | Bị tách không đúng. |
| `'-starts-with-dash'` | Dữ liệu bắt đầu bằng dấu `-`. | App parser coi là option. |
| `'x;y'` | Một đối số có dấu `;`. | Nếu đi qua CMD/shell trung gian, có thể bị parse khác. |
| `'a&b'` | Một đối số có ký tự `&`. | Injection/parse lại trong `.cmd` hoặc `/c`. |
| `'Tệp có dấu'` | Unicode text. | Encoding/normalization của đích. |

**Phân biệt an toàn:** `a&b` là dữ liệu **khi được truyền trực tiếp** dưới dạng một argument tới native executable phù hợp; nhưng nếu chuyển thành văn bản cho `cmd.exe /c`, dấu `&` có thể trở thành cú pháp shell. Vì vậy không được lấy một lab direct-executable để kết luận một wrapper CMD cũng an toàn.

## 28. `Trace-Command`: chẩn đoán trước khi đoán cách escape

PowerShell 7.3 bổ sung khả năng trace liên quan **native command parameter binding**. Trên phiên bản hỗ trợ, có thể quan sát:

```powershell
Trace-Command `
    -Name NativeCommandParameterBinder `
    -PSHost `
    -Expression {
        & $python -c 'import sys; print(repr(sys.argv[1:]))' @('a b', '')
    }
```

Kết quả trace giúp hiểu engine chuẩn bị argument ở tầng PowerShell. Hãy xác nhận trace source thực sự tồn tại trong phiên đang dùng:

```powershell
Get-TraceSource | Where-Object Name -Like '*Native*'
```

### Giới hạn của trace

- Trace nội bộ có thể khác theo phiên bản.
- Không thay thế việc **chương trình đích in/ghi nhận argv**.
- Có thể chứa **đối số bí mật**. Không bật trace toàn cục cho lệnh dùng token/password, không đưa output vào CI log công khai.
- Không xác nhận parser riêng của ứng dụng hiểu đúng syntax nghiệp vụ.

Một quy trình debug tốt kết hợp **trace + argv observer + exit code + kiểm tra phiên bản/target**.

## 29. `.cmd` và `.bat`: có tầng parse CMD

Trên Windows, file `.cmd`/`.bat` thực chất chạy theo cơ chế của **CMD**, không phải một executable nhận argv theo semantics Unix đơn giản. PowerShell phải tương tác với cách CMD xử lý raw command line, `%VAR%`, dấu `&`, `|`, `^`, quote và ký tự đặc biệt.

Ví dụ vô hại:

```powershell
& $env:ComSpec '/d' '/c' 'echo demo'
```

Lệnh dùng `cmd.exe` (được trỏ bởi `$env:ComSpec` trong môi trường Windows thông thường), và command nằm sau `/c` được CMD diễn giải tiếp.

### Vì sao không đưa untrusted text vào `/c`?

```powershell
# Phản ví dụ nguy hiểm khi $untrusted đến từ user:
# & $env:ComSpec '/c' "echo $untrusted"
```

Nếu `$untrusted` chứa metacharacters của CMD, việc dựng một câu lệnh `/c` có thể dẫn tới **command injection hoặc hành vi ngoài dự định**. Không “sửa” bằng cách thay mọi dấu `&` bằng một string escape theo suy đoán.

**Ưu tiên:** Gọi executable trực tiếp và truyền value riêng. Nếu bắt buộc dùng batch, **giới hạn/validate input** theo contract của batch, dùng nguồn tham số đáng tin và kiểm thử cách CMD parse chính xác.

## 30. PowerShell 7.3 `Standard` không xóa được CMD injection

Một hiểu nhầm:

> “Nếu đặt `$PSNativeCommandArgumentPassing = 'Standard'`, dữ liệu vào `.cmd` sẽ an toàn như argv thuần.”

Điều này **không đúng**. `Standard` điều chỉnh cách PowerShell truyền arguments tới đích. Khi đích hoặc wrapper chuyển tiếp dữ liệu qua **CMD parser**, ký tự meta và expansion của CMD vẫn phải được xử lý.

Tương tự, khi gọi:

```powershell
& $env:ComSpec '/c' $commandText
```

thì `$commandText` **được CMD diễn giải như lệnh**, không phải data-only argument.

Các lựa chọn tốt hơn:

- Gọi chính chương trình `.exe` nằm sau batch wrapper, nếu có.
- Dùng API hoặc PowerShell cmdlet thay thế việc ghép command text.
- Đưa dữ liệu qua file/stdin có contract thay vì nhét vào câu lệnh CMD.
- Nếu cần CMD, phân loại rõ **code cố định** và **data**, kiểm thử trên đúng phiên bản Windows/CMD.

## 31. `--%`: stop-parsing token riêng của Windows

PowerShell hỗ trợ stop-parsing token:

```powershell
--%
```

khi gọi **native command trên Windows**. Ví dụ theo ngữ cảnh tiện ích Windows:

```powershell
icacls X:\Example --% /grant Example\User:(CI)(OI)F
```

Đây chỉ là ví dụ **cú pháp**; `icacls /grant` **thay quyền ACL** và không được chạy trên thư mục thật nếu chưa có phạm vi/ủy quyền thích hợp.

Sau `--%`, PowerShell dừng nhiều bước diễn giải token như PowerShell expression. Điều này hữu ích với các ký tự như `(` và `)` vốn có ý nghĩa ở tầng PowerShell.

### `--%` không phải giải pháp chung

- Được tài liệu dành cho **native command trên Windows**.
- Chỉ có hiệu lực đến cuối dòng hoặc giới hạn pipeline theo semantics tài liệu.
- Không cho phép dùng biến PowerShell/command substitution như bình thường sau token.
- Vẫn có kiểu mở rộng environment theo cú pháp `%NAME%` của Windows.
- Không làm một chương trình native tự parse các argument theo chuẩn chung.
- Không tránh được **parser của CMD** ở phía sau nếu đích là `cmd.exe`.

## 32. `%NAME%` sau `--%` và những ngoại lệ

Khi dùng:

```powershell
& $exe --% %USERPROFILE%\Documents
```

PowerShell có thể thay `%USERPROFILE%` bằng environment value theo cơ chế Windows. Đây là ngoại lệ quan trọng so với ý niệm “toàn bộ phần sau luôn literal”.

Theo tài liệu:

- `%NAME%` được nhận diện và mở rộng nếu biến tồn tại.
- Token `%NAME%` không có định nghĩa có thể được giữ nguyên.
- Không dùng `%%` theo thói quen CMD batch để mong escape `%` theo cách đó.
- Không thể dùng phần sau `--%` để nội suy `$PowerShellVariable` theo cách thường.
- Không sử dụng `>` với kỳ vọng PowerShell redirection nếu nó nằm trong phần đã dừng parse.

**Kết luận:** `--%` không thích hợp làm API truyền dữ liệu tùy ý từ người dùng, đặc biệt khi dữ liệu có `%`, quote hoặc command syntax riêng của đích.

## 33. `--` khác `--%`

Hai token dễ bị nhầm:

| Token | Cơ chế | Hệ quả với native command |
| --- | --- | --- |
| `--` | End-of-parameters của PowerShell command, đồng thời là quy ước CLI phổ biến của nhiều native tool. | Khi gọi native executable, chuỗi `--` được **truyền như một argument**; ứng dụng đích quyết định ý nghĩa. |
| `--%` | PowerShell stop-parsing token trên Windows. | Thay đổi cách PowerShell diễn giải phần phía sau, với các giới hạn riêng. |

Ví dụ:

```powershell
& $exe '--' '-filename'
```

truyền `--` rồi `-filename` cho chương trình đích. Nếu executable hỗ trợ end-of-options, có thể dùng `-filename` như dữ liệu.

Không viết:

```powershell
& $exe '--%' '-filename'
```

rồi coi `--%` luôn là literal argument trên Windows: **khi dùng như token của PowerShell**, nó thay chế độ parser; cách quote cũng ảnh hưởng token nhận diện.

## 34. PowerShell không phải Bash: đừng sao chép escaping

Một số thói quen từ Bash:

```bash
cmd --name="Mai Nguyen"
cmd --path="$HOME/a b"
```

và PowerShell:

```powershell
& $exe '--name=Mai Nguyen'
& $exe '--path' (Join-Path $HOME 'a b')
```

có thể cho kết quả ý định tương tự, nhưng shell parsing không giống nhau.

Đặc biệt:

- Bash thường dùng `\` làm escape ngoài quote; PowerShell dùng backtick cho escape cú pháp.
- Bash single quote/double quote có quy tắc expansion riêng.
- Bash unquoted expansion có thể word split và pathname expansion; PowerShell dùng mô hình token/argument khác.
- PowerShell có native argument modes của phiên bản, Bash không có biến preference tương đương.
- Trên Windows còn có CMD làm tầng parse khác nữa.

**Quy tắc học tập:** Đọc mục native argument passing theo **PowerShell version**, đừng dịch máy móc một lệnh Bash rồi thêm backtick tùy ý.

## 35. `Start-Process` là API khởi động khác lời gọi trực tiếp

PowerShell có cmdlet:

```powershell
Start-Process -FilePath $exe
```

hữu ích khi cần:

- Khởi chạy process độc lập hơn với câu lệnh hiện tại.
- Thiết lập working directory.
- Chờ process bằng `-Wait`.
- Lấy process object qua `-PassThru`.
- Redirect standard streams bằng các tham số phù hợp.
- Cấu hình environment/process startup theo capability của phiên bản.

Tuy nhiên, **truyền đối số qua `Start-Process -ArgumentList` không đồng nhất với splatting trực tiếp bằng `&`**.

Nếu mục tiêu chỉ là gọi CLI, nhận stdout rồi lấy exit status, thường **ưu tiên direct invocation** vì rõ ranh giới và ít tầng xử lý hơn.

## 36. Cạm bẫy: `Start-Process -ArgumentList` là `string[]` nhưng được nối

Theo Microsoft Learn, `Start-Process -ArgumentList` chấp nhận `string[]`, nhưng cmdlet **nối các phần tử thành một string**, phân cách bằng dấu cách.

Ví dụ:

```powershell
Start-Process -FilePath $exe -ArgumentList @(
    '--input'
    'C:\My Files\data.csv'
)
```

Người đọc có thể tưởng đây luôn là hai argument bảo toàn nguyên vẹn. **Không nên giả định như vậy**: nếu chuỗi được nối mà chưa có quote phù hợp, path chứa dấu cách có thể bị chương trình đích nhận sai.

Microsoft Learn khuyến nghị cân nhắc **một ArgumentList string chứa toàn bộ cú pháp quote cần thiết** trong những trường hợp dùng cmdlet này.

### Hệ quả

- Mảng của `Start-Process -ArgumentList` **không bảo đảm** mỗi phần tử trở thành một argv riêng theo cách `ProcessStartInfo.ArgumentList`.
- Đối số empty/embedded quote cần test riêng.
- Không sử dụng `Start-Process` như giải pháp tự động sửa lỗi quote của mọi native program.
- `Start-Process` vẫn cần khi phải điều khiển lifecycle/process object; chỉ đừng nhầm semantics của nó.

## 37. Khi thực sự cần `Start-Process`, lấy exit code thế nào?

Trên nền tảng và executable có hỗ trợ:

```powershell
$process = Start-Process `
    -FilePath $exe `
    -ArgumentList '--version' `
    -Wait `
    -PassThru

$rc = $process.ExitCode
Write-Output "ExitCode=$rc"
```

Đây là ví dụ cho một argument đơn giản. **`$LASTEXITCODE` không phải cách mặc định để lấy mã của process do `Start-Process` tạo**; dùng `ExitCode` từ process object sau khi đã đợi hoàn tất.

### Về `-Wait`

`-Wait` đợi process được khởi chạy theo semantics cmdlet/OS và có thể có khác biệt khi process sinh con. Nếu workload cần quản lý cả process tree, timeout và cancellation, phải xác định lifecycle riêng.

Đừng dùng `Start-Process -Wait` thay cho thiết kế timeout hoặc giám sát tài nguyên.

## 38. `ProcessStartInfo.ArgumentList` và phiên bản .NET

Trong .NET hiện đại có API:

```text
System.Diagnostics.ProcessStartInfo.ArgumentList
```

cho phép tạo danh sách argument dưới dạng **từng value**, giảm nhu cầu tự ghép một raw command-line string. Nó khác property `Arguments` là chuỗi.

Đây là một hướng phù hợp khi bạn **đang xây một chương trình .NET** hoặc wrapper có yêu cầu khởi tạo process nghiêm ngặt.

### Cẩn trọng khi chạy trên Windows PowerShell 5.1

Windows PowerShell 5.1 dùng .NET Framework; không thể mặc định mọi API của .NET hiện đại đều tồn tại. Khi code PowerShell cần tương thích 5.1, phải kiểm tra API runtime trước khi sử dụng `ProcessStartInfo.ArgumentList`.

Tương tự, `Start-Process -ArgumentList` **không tự chuyển** thành một API argv-list tách biệt chỉ vì bạn đang chạy PowerShell 7.

## 39. Nên dùng direct invocation khi nào?

Ưu tiên:

```powershell
$program = 'git'
$nativeArgs = @('--version')

& $program @nativeArgs
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "git exited with $rc"
}
```

khi bạn cần:

- Gọi native command đồng bộ.
- Nhận output trong PowerShell pipeline.
- Kiểm tra status ngay.
- Truyền các argument có ranh giới rõ.
- Chạy trong terminal/CI với dependency đã biết.

Chọn `Start-Process` hoặc API process chuyên dụng khi cần tách lifecycle, redirect streams theo file, cửa sổ/credential/process settings hoặc điều khiển bất đồng bộ. Không có một công cụ tối ưu cho mọi tình huống.

## 40. Không dùng `Invoke-Expression` để “giữ quote”

Phản ví dụ:

```powershell
# Không chạy với dữ liệu không tin cậy:
# $line = "git -C `"$userPath`" status"
# Invoke-Expression $line
```

`Invoke-Expression` yêu cầu PowerShell **parse và thực thi code từ một chuỗi**. Nếu `$userPath` chứa ký tự cú pháp hoặc dữ liệu được ghép sai, nội dung có thể bị diễn giải thành command ngoài dự định.

Thay bằng:

```powershell
$git = (Get-Command git -ErrorAction Stop).Source
& $git '-C' $userPath 'status'
```

Trong PowerShell 7.3+ với executable direct thích hợp, đây là cách rõ hơn để truyền `$userPath` như dữ liệu.

**Quy tắc bảo mật:** Không biến dữ liệu thành source code. `& $exe @args` có intent “gọi command đã chọn với các giá trị”, khác hẳn `Invoke-Expression "$exe $args"`.

## 41. Tên executable và command precedence

Một tên ngắn như:

```powershell
git
```

được PowerShell phân giải theo quy tắc command lookup, có thể liên quan function, alias, script và executable. Vì vậy, với automation cần chắc chắn đang gọi binary nào, nên kiểm tra:

```powershell
Get-Command -All git
```

và, khi phù hợp:

```powershell
$gitExe = (Get-Command git -CommandType Application -ErrorAction Stop).Source
& $gitExe --version
```

### Đừng giả định file `.cmd` và `.exe` luôn tương đương

Một tool có thể cài đồng thời `tool.cmd` và `tool.exe`. Lời gọi theo tên có thể resolve tới wrapper khác tùy PATH, PATHEXT và phiên PowerShell. Trên Windows, mode `Windows` có thể fallback Legacy cho `.cmd`, nhưng không fallback tương tự cho `.exe` cùng tên nếu không nằm danh sách.

Đó là lý do **đường dẫn và loại executable được chọn** là một phần của ma trận test tương thích.

## 42. File arguments có dấu `*`, `?` hoặc `[` được xử lý ở đâu?

Khi dùng cmdlet:

```powershell
Get-ChildItem -Path '*.log'
```

PowerShell provider có thể diễn giải wildcard.

Khi gọi native command:

```powershell
& $exe '*.log'
```

dấu `*` là dữ liệu truyền đi theo quy tắc PowerShell native invocation; **chương trình đích** có thể tự xử lý glob, hoặc không. Cách này không nên bị đánh đồng với pathname expansion mặc định của Bash.

Nếu một CLI yêu cầu tên file literal:

```powershell
$path = 'C:\Data\[draft].txt'
& $exe '--input' $path
```

cần kiểm tra parser của CLI đó. Không tự áp dụng `-LiteralPath` của PowerShell cmdlet như một option cho native command trừ khi executable **có** option cùng tên.

## 43. Chương trình native có thể có quy tắc option rất khác

Một công cụ có thể dùng:

```text
tool --output=FILE
```

công cụ khác lại dùng:

```text
tool /Out:FILE
```

hoặc:

```text
tool -o FILE
```

PowerShell không chuẩn hóa những contract đó. Ví dụ:

```powershell
$nativeArgs = @('--output', 'C:\Reports\result.csv')
```

chỉ đúng nếu native application chấp nhận **hai arguments**.

Với option ghép chung giá trị:

```powershell
$nativeArgs = @("--output=$outputFile")
```

PowerShell tạo **một value**. Có thể dùng string interpolation có kiểm soát, nhưng không cho phép giá trị tùy ý làm thay đổi option semantics của target.

### Đối số bắt đầu bằng dấu `-`

Nếu chương trình đích hỗ trợ end-of-options, truyền `--` tới nó có thể giúp bảo vệ file name dạng `-draft.txt`. Nếu không hỗ trợ, phải đọc help của chính tool.

## 44. Exit code: `$LASTEXITCODE` khác `$?`

Sau native executable:

```powershell
& $exe '--check'
$rc = $LASTEXITCODE
```

`$LASTEXITCODE` là **mã thoát số** của native command theo ngữ cảnh PowerShell; `$?` phản ánh **thành công/thất bại dưới dạng Boolean** của lệnh/câu lệnh gần nhất.

Ví dụ an toàn trên Windows:

```powershell
& $env:ComSpec '/d' '/c' 'exit 7'
$rc = $LASTEXITCODE

Write-Output "Native status: $rc"
exit $rc
```

Kỳ vọng script kết thúc với `7` khi `cmd.exe` và PowerShell hoạt động bình thường.

### Chụp mã ngay sau command

Nếu sau native command bạn chạy một native executable khác, `$LASTEXITCODE` có thể bị thay. Đừng đợi tới cuối script rồi truy xuất nó. Dùng:

```powershell
$rc = $LASTEXITCODE
```

**ngay sau** lời gọi cần kiểm tra, trước cleanup, log hoặc lệnh khác có thể gây nhầm status.

## 45. `$ErrorActionPreference` không thay mọi native exit code theo cách cũ

Trong nhiều script PowerShell, người dùng viết:

```powershell
$ErrorActionPreference = 'Stop'
```

rồi giả định mọi executable trả nonzero đều **ném terminating exception** giống cmdlet. Điều đó **không phải hợp đồng đúng chung cho mọi PowerShell/version**.

PowerShell hiện đại còn có preference:

```powershell
$PSNativeCommandUseErrorActionPreference
```

Khi tính năng này được hỗ trợ và bật, native command trả nonzero có thể phát error theo `$ErrorActionPreference`. Nhưng:

- Không phải mọi phiên bản cũ đều có tính năng/hành vi này.
- Một số native executable dùng nonzero cho **trạng thái thông tin** chứ không phải lỗi tuyệt đối.
- Cần đọc tài liệu của tool để phân loại exit code.
- `try/catch` không phải giải pháp thay thế việc kiểm tra `$LASTEXITCODE` ở mọi dự án.

Với wrapper cần portable, kiểm tra `$LASTEXITCODE` **tường minh**, rồi chủ động quyết định có throw hay trả code nào.

## 46. Nonzero có thể không có nghĩa “failure”

Một số công cụ dùng bảng mã thoát riêng. Ví dụ với `robocopy` trên Windows, có nhiều mã khác `0` mang thông tin về công việc đã hoàn tất hoặc chênh lệch; chúng không nên bị coi cùng một nhóm lỗi.

Do đó:

```powershell
& $exe @nativeArgs
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Nonzero exit: $rc"
}
```

là một **policy đơn giản**, không phải quy tắc phổ quát.

Một script production cần:

1. Đọc hợp đồng exit code của executable đích.
2. Phân loại success/warning/retryable/permanent failure.
3. Ghi status numeric gốc vào log phù hợp.
4. Trả status phù hợp cho CI hoặc chuyển thành mã chuẩn hóa.
5. Không để một lệnh cleanup/`Write-Output` làm che status công việc.

## 47. Native stderr không đồng nghĩa exit code nonzero

Một công cụ có thể in warning vào stderr nhưng kết thúc `0`. Công cụ khác trả nonzero mà không in gì.

PowerShell có **nhiều output streams**, còn native process có stdout/stderr. Cơ chế redirect và cách PowerShell biểu diễn native stderr trong error stream thay đổi theo phiên bản và ngữ cảnh.

Vì vậy:

- Kiểm tra exit code cho kết quả process.
- Dùng stderr/stdout để chẩn đoán, không lấy việc “có dòng error màu đỏ” làm định nghĩa duy nhất của failure.
- Khi capture output, đừng chuyển giá trị lỗi thành thành công bằng cách pipe sang `Out-Null` rồi không kiểm tra mã.
- Không log secret chỉ vì bật verbose hay trace.
- Test đúng điều kiện chạy CI, không chỉ nhìn terminal.

## 48. Truyền arguments khác với truyền dữ liệu qua stdin

Hai kênh độc lập:

```powershell
& $exe '--query' $query
```

truyền `$query` như một **argument**.

Trong khi:

```powershell
$query | & $exe '--read-stdin'
```

gửi text qua PowerShell pipeline tới **stdin của native process** (nếu ứng dụng hỗ trợ option tương ứng).

### Khi dữ liệu lớn hoặc tùy ý

Dữ liệu JSON dài, nhiều dòng hoặc chứa ký tự shell đặc biệt thường thích hợp hơn dưới dạng:

- File đầu vào được quản lý an toàn.
- Stdin với giao thức và encoding rõ.
- Pipe/process API có contract xác định.

Không cố nhét toàn bộ dữ liệu thành một command-line argument nếu chương trình có phương thức đọc file/stdin chính thức. Ngoài vấn đề quote, còn có **giới hạn độ dài command line** theo OS/API.

## 49. Encoding không được sửa bằng quote escaping

Một chuỗi Unicode có thể là một **đối số** hoặc là **dữ liệu stdin**. Hai đường này có cơ chế encoding khác nhau.

Ví dụ:

```powershell
$value = 'Tiếng Việt'
& $exe '--name' $value
```

và:

```powershell
'Tiếng Việt' | & $exe '--read-stdin'
```

có thể khác nhau ở bước biến text thành bytes, đặc biệt nếu chương trình native dùng codepage/encoding cũ trên Windows.

PowerShell có biến:

```powershell
$OutputEncoding
```

điều khiển encoding của text khi PowerShell **gửi dữ liệu vào stdin của native applications** theo quy tắc tương ứng. Nó **không phải** công tắc sửa mọi lỗi argument quoting.

**Không tự đổi encoding toàn session** để chữa một đối số bị tách ở khoảng trắng. Trước hết xác định lỗi ở parser/argv hay stdin/stdout encoding.

## 50. PowerShell 7.4: bảo toàn byte stream trong một số pipeline

PowerShell 7.4 cải thiện việc giữ **byte stream** khi redirect stdout của native command ra file hoặc pipe từ native command sang native command theo các trường hợp tài liệu mô tả.

Ví dụ ý tưởng:

```powershell
& $nativeProducer | & $nativeConsumer
```

khác với pipeline:

```powershell
& $nativeProducer | ForEach-Object { $_ }
```

đã có PowerShell cmdlet xử lý output thành object/text ở giữa.

### Không đánh đồng với argument passing

- `$PSNativeCommandArgumentPassing` là về **argv và cách tạo process**.
- `$OutputEncoding` là về **text chuyển vào stdin native**.
- Cơ chế byte-preserving pipeline là về **dữ liệu stdout/pipe**.
- `$LASTEXITCODE` là về **mã thoát**.

Một thay đổi trong một cơ chế không chứng minh các cơ chế kia cùng thay đổi. Khi truyền dữ liệu binary, phải xem phiên bản PowerShell và luồng có cmdlet text-processing ở giữa hay không.

## 51. Một wrapper PowerShell đơn giản có kiểm tra status

Khi native executable được xác định rõ và không dùng wrapper CMD:

```powershell
function Invoke-NativeChecked {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $FilePath,

        [string[]] $ArgumentValues = @()
    )

    $command = Get-Command -Name $FilePath -ErrorAction Stop

    if ($command.CommandType -ne 'Application') {
        throw "Not a native application: $FilePath"
    }

    & $command.Source @ArgumentValues
    $rc = $LASTEXITCODE

    if ($rc -ne 0) {
        throw "Native command exited with code $rc"
    }
}
```

Ví dụ:

```powershell
Invoke-NativeChecked `
    -FilePath 'git' `
    -ArgumentValues @('--version')
```

### Hợp đồng và giới hạn

- Đây là helper **đơn giản**: coi mọi nonzero là lỗi, không phù hợp các tool có mã warning thành công.
- Lời gọi `Get-Command` có thể tìm command theo PATH; production cần kiểm tra **đúng executable** và nguồn tin cậy.
- Không mặc định áp dụng khi `FilePath` là `.cmd`/`.bat` vì chúng có cơ chế CMD parsing riêng dù PowerShell có thể nhận dạng là application.
- Một số lỗi **không khởi tạo được process** có thể ném exception trước khi có exit code mới; cần `try/catch` ở caller nếu muốn chuyển thành mã riêng.
- Wrapper vẫn kế thừa native argument passing của phiên bản PowerShell.
- Với output lớn, PowerShell pipeline capture có thể tiêu tốn tài nguyên; cần stream/file theo contract.

## 52. Wrapper có nhánh xử lý phiên bản

Một mẫu có thể **cảnh báo** về yêu cầu bảo toàn quote/empty trước khi chạy:

```powershell
function Assert-NativeArgumentSupport {
    param(
        [switch] $RequireModernPassing
    )

    if (
        $RequireModernPassing -and
        $PSVersionTable.PSVersion -lt [version]'7.3'
    ) {
        throw 'This invocation requires PowerShell 7.3+'
    }
}

Assert-NativeArgumentSupport -RequireModernPassing
```

Nhưng đừng chỉ dùng version check rồi mặc định `.cmd` đã nhận argv an toàn: nếu host chạy Windows mode và target thuộc fallback, **semantics Legacy vẫn có thể áp dụng**.

Đối với một tool có contract chặt:

1. Xác định PowerShell version.
2. Xác định platform.
3. Xác định executable thực được resolve.
4. Xác định mode.
5. Kiểm thử argv của target.
6. Sau đó mới chạy công việc thực.

## 53. CI/CD: ghi rõ phiên bản và target

Trong workflow tự động, những thông tin nên ghi ở **log không chứa secret**:

```powershell
Write-Output "PowerShell=$($PSVersionTable.PSVersion)"
Write-Output "Edition=$($PSVersionTable.PSEdition)"

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "NativePassing=$PSNativeCommandArgumentPassing"
}
```

Có thể ghi **đường dẫn executable đã chọn** khi thông tin đó không nhạy cảm, ví dụ dùng `Get-Command -CommandType Application`. Đồng thời:

- Pin/ghi version của chương trình native.
- Ghi OS/architecture theo policy.
- Tách argument values khỏi secret.
- Dùng test không có side effect khi xác minh quote.
- Kiểm tra `$LASTEXITCODE` tại đúng chỗ.
- Không cho một lời gọi `Write-Host` ở cuối biến lỗi thành “pipeline xanh”.

### Không phụ thuộc profile cá nhân

Một người dùng có thể đặt mode `Standard` trong `$PROFILE`, còn runner dùng `pwsh -NoProfile`. Hãy thiết kế script tự quyết định những preconditions quan trọng và test theo engine thực tế.

## 54. Ma trận tương thích nên chạy trước khi nâng cấp

| Môi trường | Case cần thử | Kỳ vọng |
| --- | --- | --- |
| Windows PowerShell 5.1 | Dấu cách, quote, empty argument. | Biết rõ giới hạn Legacy; test workaround nếu bắt buộc. |
| PowerShell 7.2 | Gọi `.exe` và script cũ. | Không giả định đã có mode 7.3. |
| PowerShell 7.3+ Windows mode | `.exe` thông thường. | Thường theo Standard semantics. |
| PowerShell 7.3+ Windows mode | `.cmd`, `.bat`, `cmd.exe`. | Kiểm tra đường fallback Legacy và parser CMD. |
| PowerShell 7.3+ Standard mode | Embedded quote, empty argument. | Kiểm tra giá trị chương trình đích nhận. |
| PowerShell 7.3+ Legacy mode | Workaround cũ. | Đảm bảo không thay đổi so với hệ mục tiêu đã test. |
| PowerShell trên Linux/macOS | Native Unix binary. | Test argv và đường dẫn có dấu cách/Unicode. |
| `Start-Process` | `-ArgumentList` chứa path có dấu cách. | Đảm bảo raw string/quote đúng; không giả định array là argv. |
| CI không profile | Mode mặc định, PATH, executable. | Script không phụ thuộc terminal cá nhân. |
| Chương trình dùng stdin | UTF-8/binary/pipeline. | Đúng contract dữ liệu, không nhầm với argv. |

Mỗi hàng có thể dùng **argv observer** để đo giá trị thật, rồi mới mở rộng sang chương trình production. Không cần thử bằng lệnh xóa/sửa dữ liệu nguy hiểm.

## 55. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Path có dấu cách bị tách. | Tự ghép string rồi qua parser phụ. | Dùng `& $exe @args` và test argv. |
| `''` bị biến mất. | Cơ chế Legacy. | Xác định version/mode; test Standard khi hỗ trợ. |
| Dấu nháy kép thật bị mất. | Parser PowerShell/Legacy hoặc parser đích. | Phân biệt quote cú pháp và quote dữ liệu; dùng observer. |
| Dấu `\` cuối path làm quote sai. | Tự ghép raw Windows command line. | Truyền value tách biệt, tránh nối string. |
| `.exe` chạy đúng, `.cmd` chạy sai. | `Windows` fallback và CMD parsing. | Kiểm tra executable type, không ép chung quy tắc. |
| Đặt Standard mà batch vẫn nguy hiểm. | CMD còn diễn giải metacharacters. | Không đưa untrusted data qua `/c`/batch. |
| `$PSNativeCommandArgumentPassing` trên 5.1 không tác dụng. | Engine chưa hỗ trợ. | Version gate; không tự tạo preference “giả”. |
| `Start-Process -ArgumentList @('a b','c')` tách sai. | Cmdlet nối array thành một string. | Quoting riêng cho `Start-Process`, hoặc gọi trực tiếp. |
| `$LASTEXITCODE` không phải kết quả `Start-Process`. | Lấy sai kênh status. | `-Wait -PassThru`, đọc `.ExitCode`. |
| `--%` không nội suy `$name`. | Stop-parsing của PowerShell. | Dùng `&` và argument values thay vì `--%` cho dữ liệu động. |
| `%PATH%` sau `--%` vẫn mở rộng. | Ngoại lệ Windows environment expansion. | Tránh `--%` cho dữ liệu chứa `%...%`. |
| `--` không làm PowerShell ngừng parse. | Đây là value được gửi cho native command. | Đừng nhầm với `--%`. |
| `Invoke-Expression` làm lệnh ngoài ý định chạy. | Đã biến dữ liệu thành PowerShell code. | Không dùng eval; truyền argv tách biệt. |
| Command được gọi không phải executable mong đợi. | PATH/alias/function/PATHEXT. | `Get-Command -All`, kiểm tra Source/CommandType. |
| Console hiển thị Unicode lỗi. | Encoding ở stdout/stdin hoặc runtime đích. | Phân biệt byte stream với argv parsing. |
| Script có stderr nhưng exit 0. | Program warning hoặc policy status riêng. | Dựa vào exit code contract, không chỉ màu log. |
| `try/catch` không bắt native nonzero. | Không có terminating error theo mode/version. | Lưu `$LASTEXITCODE` và phân loại tường minh. |
| Truyền JSON dài qua command line lỗi. | Giới hạn độ dài hoặc quote. | Dùng file/stdin có contract. |
| Test chạy trên laptop nhưng lỗi CI. | Khác PS version/mode/OS/target path. | Pin phiên bản, ma trận integration tests. |

## 56. Bài tập tự kiểm tra

### Bài 1 — Native hay cmdlet?

**Hỏi:** `Get-ChildItem` và `git.exe` có nhận arguments qua cùng một binder không?

**Đáp án:** Không. `Get-ChildItem` là cmdlet với PowerShell parameter binding; `git.exe` là native executable được khởi chạy và tự parse các arguments của nó.

### Bài 2 — Dấu cách

**Hỏi:** Khi `$path = 'C:\Work Files\a.txt'`, cách gọi nào diễn tả một path argument?

**Đáp án:**

```powershell
& $exe '--input' $path
```

Không cần tự chèn dấu `"` vào giá trị `$path` chỉ để giữ khoảng trắng.

### Bài 3 — `&`

**Hỏi:** Vì sao `& $exe --version` khác `& "$exe --version"`?

**Đáp án:** Dạng đầu gọi executable `$exe` với một argument; dạng sau tìm command có tên là **toàn bộ chuỗi** ghép, không tự parse thành tên lệnh và options.

### Bài 4 — Splatting

**Hỏi:** `@('--name','Mai Nguyen')` biểu diễn mấy argument?

**Đáp án:** Hai. Khi gọi `& $exe @args`, ranh giới array giúp PowerShell xử lý các value riêng (vẫn phụ thuộc native passing mode của engine).

### Bài 5 — Empty string

**Hỏi:** `['--label','']` khác `['--label']` thế nào?

**Đáp án:** Danh sách đầu có thêm **một argument rỗng**, còn danh sách sau thiếu value. Legacy passing có thể làm mất argument rỗng.

### Bài 6 — Quote dữ liệu

**Hỏi:** Giá trị `'a"b'` trong PowerShell có chứa dấu nháy thật không?

**Đáp án:** Có. Dấu nháy đơn ngoài chỉ delimiting string, còn dấu `"` ở giữa là ký tự dữ liệu.

### Bài 7 — Phiên bản

**Hỏi:** Từ phiên bản nào `$PSNativeCommandArgumentPassing` điều khiển các chế độ mới như tài liệu mô tả?

**Đáp án:** PowerShell **7.3**.

### Bài 8 — Default mode

**Hỏi:** Giá trị mặc định hiện đại của native argument passing trên Windows và Linux/macOS là gì?

**Đáp án:** `Windows` trên Windows, `Standard` trên nền tảng không phải Windows (đối với engine 7.3+ theo tài liệu).

### Bài 9 — Ba mode

**Hỏi:** Mode nào mô phỏng cơ chế lịch sử?

**Đáp án:** `Legacy`.

### Bài 10 — `Windows` mode

**Hỏi:** Windows mode có buộc mọi `.exe` dùng Legacy không?

**Đáp án:** Không. Nó thường dùng cơ chế mới, chỉ fallback với các target được nhận diện, gồm `.cmd`/`.bat` và một số executable Windows cụ thể.

### Bài 11 — Batch injection

**Hỏi:** Vì sao `Standard` không tự loại được rủi ro khi ghép input người dùng vào `cmd.exe /c`?

**Đáp án:** Vì CMD còn **parse command text** và metacharacters theo quy tắc riêng; Standard chỉ điều khiển cách PowerShell chuyển arguments tới process.

### Bài 12 — `--%`

**Hỏi:** `--%` có nội suy `$PowerShellVariable` như chuỗi nháy kép thông thường không?

**Đáp án:** Không. Nó dừng PowerShell parsing phần còn lại theo quy tắc; có ngoại lệ mở rộng `%ENVVAR%` trên Windows.

### Bài 13 — `--`

**Hỏi:** Trong lời gọi native, `--` có được PowerShell chuyển nguyên như một argument không?

**Đáp án:** Có. Chương trình đích quyết định đó có phải end-of-options hay không.

### Bài 14 — `Start-Process`

**Hỏi:** Vì sao `-ArgumentList @('--input','C:\My Files\a.csv')` không bảo đảm luôn thành hai argv đúng?

**Đáp án:** `Start-Process` nối array thành string với dấu cách; cần xử lý quote theo API/đích hoặc dùng direct invocation thích hợp.

### Bài 15 — ExitCode của Start-Process

**Hỏi:** Lấy status của process do `Start-Process` tạo bằng gì?

**Đáp án:** Thường dùng `-Wait -PassThru` rồi đọc `.ExitCode`, không dựa vào `$LASTEXITCODE` như lời gọi trực tiếp.

### Bài 16 — Mã thoát native

**Hỏi:** Sau `& $exe ...`, nên lưu biến gì ngay?

**Đáp án:**

```powershell
$rc = $LASTEXITCODE
```

để bảo toàn status numeric của native command.

### Bài 17 — STDERR

**Hỏi:** Một công cụ in warning lên stderr nhưng trả `0`. Có chắc work thất bại không?

**Đáp án:** Không. Phải đọc contract exit code của chương trình, không chỉ nhìn stderr hoặc màu output.

### Bài 18 — `$OutputEncoding`

**Hỏi:** `$OutputEncoding` dùng để sửa lỗi native argument bị tách bởi dấu cách phải không?

**Đáp án:** Không. Nó liên quan encoding của text gửi tới stdin native, không phải ranh giới argv.

### Bài 19 — Điều tra

**Hỏi:** Ba thông tin tối thiểu cần ghi khi bug chỉ xảy ra trên CI là gì?

**Đáp án:** PowerShell version, native argument passing mode (nếu engine hỗ trợ) và executable thực được resolve/loại target. Thêm OS và argv observer sẽ giúp xác nhận chính xác hơn.

### Bài 20 — Bảo mật

**Hỏi:** Vì sao `Invoke-Expression "$exe $userInput"` nguy hiểm hơn `& $exe $userInput` khi input không đáng tin?

**Đáp án:** `Invoke-Expression` biến chuỗi thành **mã PowerShell để parse và chạy**, còn direct invocation truyền dữ liệu như argument sau khi chọn executable. Tuy vậy, nếu đích là CMD/batch có parser riêng vẫn cần kiểm soát input.

## 57. Checklist trước khi đưa vào production

- [ ] Đã xác định command là cmdlet, function, `.ps1`, `.exe` hay `.cmd`/`.bat`?
- [ ] Đã kiểm tra PowerShell version thật bằng `$PSVersionTable.PSVersion`?
- [ ] Nếu engine 7.3+, đã biết `$PSNativeCommandArgumentPassing` hiện tại?
- [ ] Trên Windows mode, đã xét target có thuộc nhóm fallback Legacy?
- [ ] Đã giải quyết command lookup và kiểm tra đúng executable được chọn?
- [ ] Đường dẫn executable chứa dấu cách được gọi qua `&` đúng cách?
- [ ] Argument values được giữ riêng, ưu tiên `@nativeArgs` thay vì `-join ' '`?
- [ ] Có phân biệt empty argument với missing argument?
- [ ] Đã test embedded quotes và backslash cuối path?
- [ ] Có trường hợp Unicode hoặc ký tự đặc biệt trong tên file/input?
- [ ] Đã dùng cú pháp option đúng hợp đồng **của executable**?
- [ ] Không nhầm `--` của ứng dụng với `--%` của PowerShell?
- [ ] Không dùng `--%` như cách truyền mọi biến PowerShell động?
- [ ] Không đưa untrusted input qua `cmd.exe /c` hoặc `.bat` mà không có contract rõ?
- [ ] Không dùng `Invoke-Expression` để sửa lỗi quoting?
- [ ] Nếu dùng `Start-Process`, đã hiểu `ArgumentList` có thể bị nối thành string?
- [ ] Nếu dùng `Start-Process`, đã thu `.ExitCode` qua process object khi cần?
- [ ] Với lời gọi trực tiếp, đã lưu `$LASTEXITCODE` **ngay sau** command?
- [ ] Đã phân loại nonzero theo contract của tool, không tự coi mọi code là error tuyệt đối?
- [ ] Đã phân biệt lỗi argv với lỗi encoding stdin/stdout?
- [ ] Trace/log không làm lộ token/password/secret arguments?
- [ ] Đã thử trên Windows PowerShell 5.1 nếu phải hỗ trợ phiên bản đó?
- [ ] Đã thử `.exe` và `.cmd` riêng khi cả hai được phân phối?
- [ ] Đã thử PowerShell 7.3+ Standard/Windows theo OS mục tiêu?
- [ ] CI không phụ thuộc preference được đặt riêng trong profile cá nhân?
- [ ] Đã có argv observer hoặc integration test để chứng minh giá trị đích nhận được?

## 58. Tài liệu tham khảo chính thức

Các nguồn sau mô tả sự thay đổi theo phiên bản. Với hệ thống production, hãy dùng **view của đúng phiên bản PowerShell** đang triển khai:

1. [Microsoft Learn — `about_Parsing`: Passing arguments to native commands, stop-parsing token và PowerShell 7.3](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing).
2. [Microsoft Learn — `about_Preference_Variables`: `$PSNativeCommandArgumentPassing` và `$PSNativeCommandUseErrorActionPreference`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables).
3. [Microsoft Learn — `Start-Process`: semantics của `-ArgumentList` và `-Wait -PassThru`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
4. [Microsoft Learn — `about_Special_Characters`: `--` và `--%`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_special_characters).
5. [Microsoft Learn — `about_Automatic_Variables`: `$LASTEXITCODE` và `$?`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
6. [Microsoft Learn — `Trace-Command`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/trace-command).
7. [Microsoft Learn — `about_Redirection`: binary/native stream behavior theo phiên bản](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).

**Giới hạn của tài liệu:** Tên executable có cơ chế `Windows` fallback và chi tiết native error/stream behavior có thể thay đổi giữa các bản; không suy mọi semantics của PowerShell 7.6 sẽ hoàn toàn giống 7.3 hoặc Windows PowerShell 5.1.

## 59. Tổng kết

**Truyền đối số native từ PowerShell có hai ranh giới quan trọng: parser của PowerShell và cơ chế truyền command line/argv cho chương trình đích.** Do đó, cách an toàn và dễ hiểu nhất với executable thông thường là xác định file cần chạy, giữ từng argument thành **một giá trị riêng** và gọi bằng `& $exe @nativeArgs`. Đừng ghép cả câu lệnh thành string hoặc dùng `Invoke-Expression` để “sửa” dấu nháy.

Từ PowerShell **7.3**, `$PSNativeCommandArgumentPassing` cho phép chọn `Legacy`, `Standard`, `Windows`; mặc định `Windows` trên Windows và `Standard` trên Unix-like. `Windows` có **fallback Legacy** cho một số chương trình và đuôi file như `.cmd`/`.bat`, vì vậy cùng một đoạn code có thể hoạt động khác giữa target `.exe` và batch. `--%` là stop-parsing token riêng của Windows, khác `--` được truyền như argument cho native app; `Start-Process -ArgumentList` cũng có semantics **nối string** khác mảng argv của lời gọi trực tiếp.

Cuối cùng, hãy **đo argv thực tế**, ghi lại PowerShell version/mode/target, kiểm tra `$LASTEXITCODE` ngay sau command và phân biệt lỗi truyền arguments với lỗi encoding hoặc CLI contract. Khi cần chạy trong CI/CD hay hỗ trợ Windows PowerShell 5.1, ma trận test theo **phiên bản, hệ điều hành và executable đích** đáng tin hơn bất kỳ mẹo quote thủ công nào.
