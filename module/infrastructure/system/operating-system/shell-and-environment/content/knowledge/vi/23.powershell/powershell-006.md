# Mảng đối số, splatting và toán tử gọi

## 1. Tại sao truyền đối số trong PowerShell không chỉ là ghép chuỗi?

Giả sử công cụ nhận đường dẫn `C:\Work Files\report 2026.txt`. Nếu viết script bằng cách nối tên lệnh, tên tệp và các option vào **một chuỗi**, người viết thường gặp lỗi dấu cách, dấu nháy, dấu gạch ngang hoặc vô tình thực thi một phần dữ liệu như mã lệnh. PowerShell cung cấp ba công cụ riêng có mục đích rõ:

- **Mảng đối số:** lưu *nhiều giá trị* một cách có cấu trúc, thay vì đặt các từ trong một chuỗi.
- **Splatting:** dùng `@tenBien` để cung cấp một tập đối số/parameter cho lời gọi lệnh.
- **Toán tử gọi `&` (call operator):** thực thi tên lệnh hoặc script block lưu trong biểu thức/biến, **không phân tích cả chuỗi như một script mới**.

Ví dụ thuần PowerShell, không cần công cụ ngoài:

```powershell
$items = @('one', 'two words', 'three')

function Show-Arguments {
    param([string[]]$Values)
    foreach ($value in $Values) {
        "VALUE=[$value]"
    }
}

$command = 'Show-Arguments'
& $command -Values $items
```

Đầu ra minh họa:

```text
VALUE=[one]
VALUE=[two words]
VALUE=[three]
```

`'two words'` là **một phần tử mảng**, dù chứa khoảng trắng. Ở đây `-Values` là một **parameter được khai báo** của hàm, còn `&` dùng tên hàm lưu trong `$command` để gọi. Đừng suy rằng mọi chương trình native trên Windows nhận mảng giống hệt một hàm PowerShell: ranh giới **PowerShell → native executable** có thêm bước mã hóa đối số và khác biệt theo phiên bản.

Bài thuộc chương **PowerShell**, trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Chủ đề nối trực tiếp với kiến thức shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và exit status; mục tiêu là viết automation an toàn, dễ kiểm tra trên Windows và phân biệt đúng giữa PowerShell, Bash và CMD.

**Sau bài học, bạn có thể:**

1. Phân biệt một chuỗi, mảng `object[]` và mảng kiểu xác định như `string[]` khi làm đối số.
2. Dựng mảng đúng bằng `@(...)`, hiểu `,`, unary comma và quy tắc không tự tách chuỗi theo khoảng trắng.
3. Phân biệt *argument mode* với *expression mode* của PowerShell, named/positional parameters và biến tự động `$args`.
4. Sử dụng **array splatting** `@array` và **hashtable splatting** `@hashtable` đúng tình huống, tránh truyền trùng parameter.
5. Gọi cmdlet/function/script/native executable an toàn với `&`, hiểu khác biệt với dot sourcing `.` và `Invoke-Expression`.
6. Nêu được giới hạn đối số native ở Windows PowerShell 5.1 và hành vi mới trong PowerShell 7.3+.
7. Chọn `Start-Process` hay lời gọi trực tiếp, kiểm tra stdout/stderr/exit code, chống command injection và kiểm thử ví dụ có dấu cách, dấu nháy, chuỗi rỗng.

## 2. Bức tranh tổng thể: command, parameter và argument

Một lời gọi PowerShell có thể được tách thành các tầng:

```mermaid
flowchart TD
    A["Tên lệnh hoặc biểu thức command"] --> B["PowerShell command discovery"]
    B --> C{"Loại command?"}
    C -->|"Cmdlet / function / script"| D["Parameter binder: named, positional, type conversion"]
    C -->|"Native executable"| E["Native argument passing / Windows process launch"]
    F["Mảng / hashtable + splatting"] --> D
    F --> E
    G["Call operator &"] --> A
    D --> H["Thực thi trong PowerShell runtime"]
    E --> I["Process ngoài nhận argument theo runtime riêng"]
```

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Command name** | `Get-ChildItem` | Cmdlet được PowerShell tìm qua command discovery |
| **Parameter name** | `-LiteralPath` | Tên được binder ghép với khai báo của cmdlet/function |
| **Parameter argument** | `'C:\Work Files'` | Giá trị được gán cho parameter |
| **Positional argument** | `'hello'` | Giá trị được binder gán dựa vào vị trí (nếu command khai báo) |
| **Argument array** | `@('a','b')` | Một đối tượng mảng, có thể dùng làm giá trị hoặc splat |
| **Splat** | `@options` | Mở tập giá trị thành các mục cho lời gọi |
| **Call operator** | `& $cmd @options` | Gọi command được xác định động và truyền đối số |

Mấu chốt: **một mảng là dữ liệu**; `@arr` ngay tại vị trí argument của lời gọi là cú pháp **splat**. Hai cách dùng không tương đương ở mọi trường hợp.

### 2.1. PowerShell không phải CMD cũng không phải Bash

Trong CMD, ký hiệu `%NAME%` là mở rộng biến và `&` nối lệnh tuần tự. Trong Bash, `"$@"` truyền riêng các đối số vị trí và `&` đưa một job ra nền. Trong PowerShell:

- `$name` tham chiếu biến.
- `@argsArray` tại vị trí lời gọi thực hiện **splatting**.
- `& $command` là **call operator**, không phải dấu chạy nền ở đầu.
- `&` có thể là toán tử chạy nền ở cuối pipeline trong **PowerShell 6+** ở ngữ cảnh hỗ trợ; không nhầm với call operator đứng trước command.
- `|` giữa cmdlet thường truyền **object**, không phải byte stream kiểu Unix trong mọi tình huống.

Một dòng trông tương tự trên ba shell có thể mang ba ý nghĩa hoàn toàn khác nhau. Đối với automation, luôn xác định shell/phiên bản trước khi dùng ký hiệu.

## 3. Hai chế độ phân tích: expression mode và argument mode

PowerShell có **expression mode** khi phân tích biểu thức và **argument mode** khi xử lý phần đối số của command. Đây là lý do mã nhìn như một câu lệnh có thể phân tích khác nhau tùy vị trí.

Ví dụ:

```powershell
$sum = 2 + 3
Write-Output (2 + 3)
Write-Output 2 + 3
```

Hai dòng đầu xử lý `2 + 3` như biểu thức toán học (5). Dòng cuối ở argument mode có thể truyền **nhiều đối số**/ký hiệu riêng (cho `Write-Output`) chứ không phải tự tính tổng; không nên dùng nó như cách biểu diễn phép cộng. Khi cần kết quả tính toán làm đối số, dùng **ngoặc biểu thức**:

```powershell
Write-Output (2 + 3)
```

### 3.1. Một chuỗi có dấu cách không tự bị chia thành nhiều parameter

```powershell
$path = 'C:\Work Files\my report.txt'

# Một giá trị string; không cần tự thêm dấu nháy vào nội dung biến.
Write-Output $path
```

Khi một biến chuỗi được sử dụng như **một đối số**, PowerShell không tự cắt chuỗi theo dấu cách giống cách word splitting không quote trong nhiều tình huống Bash. Đừng làm:

```powershell
# Sai mục tiêu nếu muốn dữ liệu là đường dẫn, không phải chuỗi chứa quote:
$path = '"C:\Work Files\my report.txt"'
```

Hai dấu `"` ở đây có thể trở thành **ký tự thực trong string**. Đặt quote **trong mã nguồn quanh string literal** hoặc truyền biến trực tiếp, không tự nhét quote như một phần dữ liệu trừ khi API đích thật sự yêu cầu.

### 3.2. Đừng ghép một command line nguyên chuỗi

```powershell
$path = 'C:\Work Files\my report.txt'
$commandLine = "Get-Item -LiteralPath $path"

# Không đúng: & coi toàn bộ chuỗi là tên một lệnh, không parse lại như script.
# & $commandLine
```

Đúng hơn:

```powershell
$command = 'Get-Item'
& $command -LiteralPath $path
```

Chỉ khi bản thân `$command` là một script block thì toán tử gọi mới thực thi các câu lệnh **đã được phân tích là mã** bên trong block đó. Đây là phân biệt quan trọng để tránh việc dùng `Invoke-Expression` như cách “chữa” lỗi đường dẫn chứa dấu cách.

## 4. Tạo mảng đối số trong PowerShell

Mảng giúp giữ ranh giới giữa các giá trị, nhất là khi có khoảng trắng, dấu phẩy, ký tự đặc biệt hoặc giá trị được sinh ở runtime.

```powershell
$names = @('alpha', 'two words', 'gamma')

"Type: $($names.GetType().FullName)"
"Count: $($names.Count)"
"First: $($names[0])"
"Second: $($names[1])"
```

`@(...)` là **array subexpression**: các output object bên trong được thu thành mảng. Với các string literal tách bằng dấu phẩy, thường tạo một mảng `System.Object[]` hoặc kiểu mảng do engine suy/ép; đừng giả định phần tử có kiểu chính xác theo cách bạn tưởng nếu dữ liệu đến từ cmdlet.

### 4.1. Dấu phẩy tạo danh sách, không phải dấu phân tách trong một string

```powershell
$a = 'red', 'green', 'blue'
$b = 'red,green,blue'

"a.Count=$($a.Count)"
"b.Count=$($b.Count)"
```

`$a` có ba phần tử; `$b` là một chuỗi duy nhất. Một chương trình nhận ba positional arguments **không** thể được cung cấp chính xác bằng cách ghép `'red green blue'` rồi hy vọng PowerShell tự tách cho đúng.

### 4.2. Cẩn thận toán tử unary comma

```powershell
$one = , 'alpha'
$many = @('alpha', 'beta')

"one.Count=$($one.Count)"
"many.Count=$($many.Count)"
```

Toán tử `,` đứng trước một biểu thức tạo **mảng một phần tử chứa biểu thức đó**. Điều này hữu ích khi cần ngăn pipeline/parameter binding tự trải một collection, nhưng cũng có thể tạo **mảng lồng nhau** ngoài ý muốn:

```powershell
$nested = , @('a', 'b')
"Outer count: $($nested.Count)"
"Inner count: $($nested[0].Count)"
```

Kết quả ở đây có outer count 1 và inner count 2. Việc khai báo một mảng **có một phần tử là mảng khác** khác với mảng chứa hai string. Khi thiết kế splatting, cần biết command đích đang mong đợi *hai argument* hay *một array object*.

### 4.3. Cập nhật mảng và hiệu năng

```powershell
$argsList = @('-LiteralPath', 'C:\Work Files\doc.txt')
$argsList += '-ErrorAction'
$argsList += 'Stop'
```

`+=` trên array của PowerShell thường tạo một mảng mới rồi chép phần tử; tiện cho vài đối số nhỏ nhưng không tối ưu khi lặp hàng chục nghìn lần. Với tập lớn, cân nhắc `System.Collections.Generic.List[object]`:

```powershell
$argsList = [System.Collections.Generic.List[object]]::new()
$argsList.Add('-LiteralPath')
$argsList.Add('C:\Work Files\doc.txt')
$argsList.Add('-ErrorAction')
$argsList.Add('Stop')

# Biến chứa List có thể được splat trong các trường hợp hỗ trợ IEnumerable,
# nhưng array rõ ràng thường dễ kiểm thử hơn.
$argumentArray = $argsList.ToArray()
```

Ví dụ này minh họa kỹ thuật tạo cấu trúc dữ liệu, **không** yêu cầu tệp `doc.txt` tồn tại. Sử dụng API phiên bản phù hợp: cú pháp `::new()` hoạt động trên các phiên bản PowerShell mới như 5.0+, nhưng ứng dụng cũ có thể cần `New-Object`.

### 4.4. Mảng rỗng, `$null` và chuỗi rỗng khác nhau

```powershell
$none = @()
$oneNull = @($null)
$oneEmpty = @('')

"none: $($none.Count)"
"oneNull: $($oneNull.Count)"
"oneEmpty: $($oneEmpty.Count)"
```

Ở mức cấu trúc dữ liệu, có 0, 1 và 1 phần tử. Nhưng **khi làm đối số cho native executable**, `$null` và `''` có thể được xử lý khác nhau theo phiên bản PowerShell và cơ chế chuyển đối số. Nếu ứng dụng native cần nhận **một đối số rỗng có ý nghĩa**, phải kiểm tra trên runtime mục tiêu; đừng suy từ `.Count` của mảng trong PowerShell.

## 5. Hàm và script: tham số khai báo khác biến tự động `$args`

PowerShell khuyến khích khai báo `param(...)` để có named parameters, positional parameters, kiểu dữ liệu, kiểm tra ràng buộc và tài liệu rõ ràng:

```powershell
function Publish-Message {
    param(
        [Parameter(Mandatory)]
        [string]$Text,

        [ValidateSet('Info', 'Warning', 'Error')]
        [string]$Level = 'Info'
    )

    "[$Level] $Text"
}

Publish-Message -Text 'Hello'
Publish-Message -Text 'Needs attention' -Level Warning
```

Parameter binder thực hiện ánh xạ `-Text`, `-Level` vào biến tương ứng, có thể kiểm tra/convert kiểu. Tên tùy chọn và vị trí được quyết định bởi **khai báo hàm/cmdlet**, không phải do mảng đối số tự áp một quy tắc chung.

### 5.1. `$args` là biến tự động, không phải “mảng mọi tham số”

Trong những hàm không khai báo đủ parameter, biến tự động `$args` thường chứa các argument **chưa được bind** vào parameter được khai báo:

```powershell
function Show-Remainder {
    param([string]$First)

    "First=[$First]"
    "OtherCount=$($args.Count)"
    foreach ($item in $args) {
        "Other=[$item]"
    }
}

Show-Remainder 'A' 'B' 'two words'
```

Kết quả thường có `First=[A]`, hai mục còn lại là `B` và `two words`. Nhưng trong **advanced function** có `[CmdletBinding()]`, các parameter chưa biết có thể dẫn đến lỗi binding thay vì chỉ “rơi” vào `$args`; không nên dùng `$args` để xây API public không rõ ràng.

**Đừng tạo một biến riêng tên `$args` để lưu argument array cho command khác:** đó là tên có vai trò tự động theo scope/ngữ cảnh. Hãy đặt `$commandArgs`, `$nativeArgs` hoặc `$fileArgs` để tránh hiểu nhầm.

### 5.2. `ValueFromRemainingArguments` và positional binding

Hàm có thể công bố các argument còn lại như một parameter:

```powershell
function Show-Names {
    param(
        [Parameter(Position = 0)]
        [string]$Category,

        [Parameter(ValueFromRemainingArguments)]
        [string[]]$Names
    )

    "Category=$Category"
    foreach ($name in $Names) {
        "Name=[$name]"
    }
}

Show-Names 'team' 'Lan Anh' 'Minh'
```

Đây là ví dụ **hàm PowerShell**, không phải hợp đồng của mọi native executable. Cách binding và hỗ trợ còn tùy phiên bản PowerShell; với API quan trọng, nên ưu tiên named parameter hoặc mảng tường minh.

### 5.3. Đối số vị trí có thứ tự, nhưng switch parameter có kiểu riêng

```powershell
function Invoke-DemoTask {
    param(
        [string]$Name,
        [switch]$DryRun
    )

    if ($DryRun) {
        "DRY RUN: $Name"
    } else {
        "EXECUTE DEMO: $Name"
    }
}

Invoke-DemoTask -Name 'task-01' -DryRun
Invoke-DemoTask -Name 'task-02' -DryRun:$false
```

`-DryRun` là **switch parameter**, không phải string `'true'`. Khi dùng hashtable splatting, bạn có thể gán Boolean `$true`/`$false` cho khóa tương ứng; đừng gửi `'false'` là string rồi hy vọng binder hiểu như Boolean false.

## 6. Array splatting: `@array` triển khai đối số theo thứ tự

Khi một mảng nằm ở vị trí argument của command và được dùng với `@variableName`, PowerShell **splat** các mục theo thứ tự:

```powershell
function Show-Triplet {
    param(
        [string]$First,
        [string]$Second,
        [string]$Third
    )
    "1=[$First] 2=[$Second] 3=[$Third]"
}

$triplet = @('alpha', 'two words', 'gamma')
Show-Triplet @triplet
```

Kết quả: `1=[alpha] 2=[two words] 3=[gamma]`. Cú pháp `@triplet` không giống `$triplet`: trong một số cmdlet, truyền `$triplet` cho parameter đầu tiên có kiểu array là hoàn toàn đúng, nhưng không có nghĩa PowerShell sẽ tự bind lần lượt ba string vào ba parameter khác nhau như cách splat.

### 6.1. Array splatting phù hợp nhất với positional arguments

```powershell
$arguments = @('Get-Date')

Get-Command @arguments
```

Đối số đầu tiên được binder gán cho positional parameter `-Name`. **Không nên nhét các chuỗi** như `'-ErrorAction'` và `'Stop'` vào một mảng rồi mặc định chúng sẽ được xử lý như named parameters theo mọi phiên bản/ngữ cảnh. Khi muốn truyền named parameters, **hashtable splatting** có hợp đồng rõ hơn (mục kế tiếp).

### 6.2. Ghép splatting với argument cố định

```powershell
function Show-Items {
    param(
        [string]$Category,
        [string]$First,
        [string]$Second
    )

    "$Category : [$First] [$Second]"
}

$values = @('a b', 'c')
Show-Items -Category 'example' @values
```

Trong ví dụ, `Category` được truyền bằng named parameter, còn hai phần tử `@values` được bind theo các positional parameters còn lại. Với command có nhiều parameter sets hoặc optional positional parameters, **đừng dựa vào thứ tự ngầm định phức tạp**; dùng named parameters cho độ rõ ràng.

### 6.3. Splat không có nghĩa “ép mọi nested array thành tham số phẳng”

Nếu một phần tử của mảng lại là một mảng khác, binder có thể nhận **một object là mảng** hoặc trải/phân tích collection theo quy tắc parameter đích. Không suy rằng `@outer` luôn đệ quy bung tất cả cấp lồng nhau.

Nếu cần một parameter `[string[]]` nhận cả một danh sách, gọi trực tiếp theo tên thường rõ hơn:

```powershell
$names = @('Lan Anh', 'Minh')
Show-Arguments -Values $names
```

Hàm `Show-Arguments` được khai báo ở mục 1; đoạn này giả định đang thực hành trong cùng phiên có hàm đó. Tách “một parameter kiểu mảng” khỏi “nhiều positional parameters” là nguyên tắc quan trọng.

## 7. Hashtable splatting: `@hashtable` cho named parameters

Khi cần tập **parameter có tên**, dùng hashtable có key là **tên parameter, không kèm dấu gạch ngang**:

```powershell
$options = @{
    Name        = 'Get-Date'
    ErrorAction = 'Stop'
}

Get-Command @options
```

Tương đương về ý định với `Get-Command -Name 'Get-Date' -ErrorAction Stop`. PowerShell binder kiểm tra tên parameter, kiểu, positional/name conflicts và parameter set của **lệnh được gọi**. Nếu key không phải parameter hợp lệ, thường nhận lỗi binding — không phải mặc nhiên được thêm vào environment hay truyền dưới dạng option không hiểu.

### 7.1. Tên parameter không kèm `-`

```powershell
# Đúng: key là tên parameter.
$p = @{ Name = 'Get-Process' }
Get-Command @p

# Không nên xây key theo cú pháp CLI có dấu '-':
# $p = @{ '-Name' = 'Get-Process' }
```

Đừng nhập nhằng hai thứ: `-Name` là token cú pháp trong lời gọi trực tiếp, còn `Name` là key trong hashtable splatting.

### 7.2. Switch parameter nhận Boolean rõ ràng

```powershell
function Invoke-SafeDemo {
    param(
        [string]$Label,
        [switch]$VerboseOutput
    )
    if ($VerboseOutput) {
        "Verbose demo: $Label"
    } else {
        "Demo: $Label"
    }
}

$params = @{
    Label         = 'sample'
    VerboseOutput = $true
}
Invoke-SafeDemo @params

$params.VerboseOutput = $false
Invoke-SafeDemo @params
```

Ở đây `$false` tắt switch, không giống chuỗi `'false'`. Hashtable là **dữ liệu có thể kiểm tra/sửa trước khi gọi**, giúp nhóm option tùy chọn mà không cần nhiều nhánh if lặp cả một câu lệnh.

### 7.3. Thêm tham số có điều kiện

```powershell
$params = @{
    Name = 'Get-Date'
}

$stopOnError = $true
if ($stopOnError) {
    $params.ErrorAction = 'Stop'
}

Get-Command @params
```

Các key bạn thêm phải **hợp lệ với command đích**. Nếu nhận một dictionary từ JSON hoặc nguồn không tin cậy, đừng splat nguyên vào lệnh quản trị nhạy cảm: một key như `Force`, `Recurse` hoặc `WhatIf` có thể làm thay đổi ý nghĩa thao tác nếu command hỗ trợ.

### 7.4. Hashtable không phải thứ tự positional arguments

Hashtable không đảm bảo các entry sẽ được dùng **theo thứ tự chèn** để gán positional parameters. Khi splat hashtable, binder dựa vào **key của parameter**, không phải vị trí của từng cặp key–value:

```powershell
$params = @{
    Text  = 'an important message'
    Level = 'Warning'
}

Publish-Message @params
```

Hàm `Publish-Message` ở mục 5 phải có mặt trong phiên thực hành. Không cần `[ordered]@{ ... }` để đảm bảo thứ tự khi splat named parameters; đó là mục tiêu khác của ordered dictionary.

### 7.5. Có thể kết hợp splatting với argument viết trực tiếp

```powershell
$params = @{
    Name = 'Get-Date'
}

Get-Command @params -ErrorAction Stop
```

Kết hợp như vậy hợp lệ khi các parameter khác nhau. Nếu **cùng một parameter** xuất hiện cả trong splat lẫn trực tiếp, hành vi giải quyết trùng có thể khác theo phiên bản và ngữ cảnh; PowerShell 7.1+ có các thay đổi về precedence của đối số viết trực tiếp so với splatting. **Không viết script dựa trên việc override ngầm tên trùng** để chạy xuyên phiên bản: xóa key cũ hoặc cập nhật hashtable **trước** lời gọi, chỉ để mỗi parameter được cung cấp một lần.

### 7.6. Kiểm tra kiểu và lỗi binding trước khi thực thi hành động

```powershell
function Test-BatchInput {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$Name,

        [ValidateRange(1, 100)]
        [int]$Count = 1
    )

    "Name=$Name, Count=$Count"
}

$params = @{ Name = 'demo'; Count = 3 }
Test-BatchInput @params
```

Hàm này chỉ in giá trị, không thay đổi hệ thống. Khi dùng `@params` với `Count = 200`, binder/validation có thể từ chối trước khi function chạy. Nhưng type validation **không** tự bảo vệ mọi tác vụ nhạy cảm; vẫn cần kiểm tra quyền, đường dẫn, hậu điều kiện và nguồn dữ liệu.

## 8. Toán tử gọi `&`: command động nhưng không eval chuỗi

Trong PowerShell, call operator `&` thực thi một command được xác định từ **biểu thức**, chẳng hạn string chứa tên command, đường dẫn tệp script/executable hoặc script block:

```powershell
$cmd = 'Get-Date'
& $cmd

$another = 'Get-Command'
& $another -Name 'Get-Date'
```

**Giới hạn quan trọng:** `&` **không** tái phân tích một string gồm cả command và arguments thành mã PowerShell. Hãy xây command và argument list như **hai thành phần riêng**.

### 8.1. Script có dấu cách trong đường dẫn

Giả sử tệp `C:\Work Files\tool.ps1` thực sự tồn tại:

```powershell
$scriptPath = 'C:\Work Files\tool.ps1'
$scriptArgs = @('-Mode', 'Preview')

& $scriptPath @scriptArgs
```

Không cần viết `$scriptPath = '"C:\Work Files\tool.ps1"'`; dấu nháy bao quanh đường dẫn là **cú pháp string literal**, không phải nội dung file path. Script mẫu chỉ có ý nghĩa khi đường dẫn tồn tại và người gọi được phép chạy script theo chính sách hệ thống.

### 8.2. `&` với script block

```powershell
$task = {
    param([string]$Subject, [int]$Times)

    for ($i = 1; $i -le $Times; $i++) {
        "Hello $Subject ($i)"
    }
}

& $task -Subject 'Lan Anh' -Times 2
```

Script block là **một đối tượng mã được PowerShell phân tích**, không phải string được dựng từ input ngẫu nhiên. Nó có thể khai báo `param` và được binder gán đối số. Dùng script block cho logic được viết/cấp bởi ứng dụng, không tạo script block tùy ý từ dữ liệu không tin cậy.

### 8.3. Gọi function động với splatting

```powershell
function Get-DemoRecord {
    param(
        [string]$Id,
        [switch]$Summary
    )

    if ($Summary) {
        "Record: $Id"
    } else {
        [pscustomobject]@{ Id = $Id; State = 'Ready' }
    }
}

$commandName = 'Get-DemoRecord'
$options = @{
    Id      = 'R-001'
    Summary = $true
}
& $commandName @options
```

Đây là kết hợp điển hình: **tên command được chọn động**, **named parameters có cấu trúc**. Nếu command name được người dùng cung cấp, hãy kiểm tra qua allowlist hoặc resolve một command object đáng tin cậy, không cho người dùng tự chọn bất kỳ tên executable quản trị nào.

## 9. `&` khác dot sourcing `.`, pipeline và Invoke-Expression

### 9.1. Gọi script bằng `&` tạo script scope riêng

Khi chạy một tệp script PowerShell bằng `&`, script thường chạy trong **script scope** riêng; biến PowerShell thông thường được tạo trong script không tự đi ra caller như khi dot source:

```powershell
$block = {
    $localDemo = 'inside block'
    "Inside=[$localDemo]"
}

& $block
"Outside=[$localDemo]"
```

Ở ví dụ một script block được gọi qua `&`, biến `$localDemo` được tạo trong child scope của lời gọi nên ngoài block thường rỗng (nếu caller không có biến cùng tên). **Không đồng nhất scope PowerShell với process OS**: `& $block` không tạo tiến trình Windows mới.

### 9.2. Dot sourcing cố ý thực thi trong scope hiện tại

```powershell
$localDemo = 'outside'
$block = { $localDemo = 'changed from block' }

. $block
"After dot-source: $localDemo"
```

Dấu chấm `.` theo sau bởi một **dấu cách**, rồi biểu thức/script path thực hiện dot sourcing: mã chạy **trong scope của caller**, nên có thể sửa/định nghĩa biến, hàm ở đó. Đây là cơ chế nạp thư viện/script khi chủ động muốn nhập hàm và cấu hình vào session, **không** phải phương thức an toàn để thử mã lạ.

Một script được dot source cũng có thể thay alias, functions hoặc environment của process. Chỉ dot source nội dung **đã kiểm chứng**.

### 9.3. `Invoke-Expression` là thao tác khác, có nguy cơ

```powershell
$inputPath = 'C:\Work Files\report.txt'

# Không khuyến nghị: dựng mã từ chuỗi rồi diễn giải lại.
# Invoke-Expression "Get-Item $inputPath"

# Dùng API dữ liệu, không ghép mã lệnh.
Get-Item -LiteralPath $inputPath
```

`Invoke-Expression` phân tích/thi hành một **chuỗi như mã PowerShell**. Nếu chuỗi chứa nội dung không tin cậy, ký tự `;`, `|`, `$()` hoặc cấu trúc script khác có thể đổi ý nghĩa thành **command injection**. `&` không tự làm việc này cho một chuỗi `'Get-Item -Path ...'`; đó là một trong những lý do sử dụng `&` với argument tách riêng thường an toàn hơn.

### 9.4. `&` không tự động gửi output ra terminal

```powershell
$command = 'Get-Date'
$result = & $command

$result.GetType().FullName
```

Output của command vẫn đi qua **PowerShell success stream**, có thể gán biến, xử lý trong pipeline hoặc redirect. `&` chỉ quyết định cách gọi; nó **không** ngăn output vào pipeline, không đảm bảo cmdlet thành công và không thay đổi cách phát warning/error.

## 10. Đối số của native executable: ranh giới quan trọng nhất

Với PowerShell cmdlet/function, binder nhận **đối tượng PowerShell** và chuyển kiểu theo khai báo parameter. Với **native executable** như `git.exe`, `python.exe`, `robocopy.exe` hoặc `curl.exe`, PowerShell phải khởi chạy một process OS và truyền các **argument được chương trình đích giải mã**.

```mermaid
flowchart LR
    A["PowerShell array: item[0], item[1], ..."] --> B["Native argument marshalling<br/>theo phiên bản/chế độ"]
    B --> C["Windows process creation<br/>command line"]
    C --> D["Native runtime/program<br/>giải mã argv"]
    D --> E["Ý nghĩa của các option"]
```

Trên Windows, API nền tảng `CreateProcessW` nhận **command-line string**, không có một giao diện kernel phổ quát truyền trực tiếp `argv[]` theo cách POSIX `execve` làm. Nhiều runtime C/C++/.NET áp dụng quy tắc chuyển command line thành các argument, nhưng một số chương trình, đặc biệt CMD/batch hoặc ứng dụng tự parse, có **quy tắc riêng**.

Do đó có ba tầng không được nhầm:

1. **Mảng argument của PowerShell** — các phần tử do script tạo.
2. **Cách PowerShell mã hóa khi tạo native process** — phụ thuộc version/mode.
3. **Cách chương trình đích phân tích option** — phụ thuộc executable/runtime.

### 10.1. Lời gọi native nên tách command path và argument array

Giả sử `$exe` đã được gán đường dẫn của một executable đáng tin cậy:

```powershell
$nativeArgs = @(
    '--input',
    'C:\Work Files\input data.txt',
    '--format',
    'json'
)

& $exe @nativeArgs
```

`$exe` trong ví dụ chỉ là **placeholder được caller phải khởi tạo**, không phải một chương trình đã xác định. Trong một ứng dụng thật, hãy kiểm tra command/executable tồn tại và các option tương thích trước khi gọi. Đường dẫn chứa dấu cách được giữ là **một phần tử mảng** ở phía PowerShell; cần kiểm tra tiếp rằng native program nhận đúng argument trên phiên bản mục tiêu.

### 10.2. Chuỗi rỗng và quote bên trong có thể thay đổi theo phiên bản

```powershell
$nativeArgs = @(
    '--label',
    '',
    '--note',
    'She said "hello"'
)
```

Ở phía PowerShell, đây là bốn giá trị, gồm **một string rỗng** và **một string chứa dấu nháy kép**. Nhưng Windows PowerShell 5.1 có hành vi truyền native arguments kiểu legacy, có thể **làm mất argument rỗng hoặc thay đổi embedded quote** ở một số trường hợp; các phiên bản PowerShell 7.3+ có cơ chế mới nhằm bảo toàn tốt hơn. Không lấy `$nativeArgs.Count` làm bằng chứng rằng native executable sẽ nhận **đúng 4 argument** trên tất cả phiên bản.

| Trường hợp | Windows PowerShell 5.1 | PowerShell 7.3+ |
|---|---|---|
| String đơn giản | Thường truyền như mong đợi | Thường truyền như mong đợi |
| Argument chứa dấu cách | Thường được quote, vẫn cần test theo executable | Quy tắc mới được thiết kế để giữ ranh giới tốt hơn |
| Argument string rỗng | Có trường hợp bị bỏ mất trong legacy | `Standard`/`Windows` xử lý bảo toàn tốt hơn |
| Embedded quote | Có thể mất/sửa quote vì chuyển command line legacy | Được cải thiện theo chế độ mới |
| Chạy `.bat/.cmd` hoặc `cmd.exe` | CMD parser còn áp quy tắc riêng | Chế độ `Windows` có thể chuyển sang legacy cho một số executable |

**Không giả định PowerShell 7.3+ làm mọi chương trình Windows hiểu argument giống nhau.** Nó cải thiện tầng marshalling, nhưng chương trình đích vẫn có thể dùng parser riêng.

### 10.3. Tùy chọn `$PSNativeCommandArgumentPassing`

Trong PowerShell 7.3+, biến preference `$PSNativeCommandArgumentPassing` kiểm soát chế độ truyền đối số native. Các chế độ chính:

- `Standard`: truyền đối số theo cơ chế mới, chú trọng bảo toàn string rỗng/embedded quote.
- `Windows`: chế độ mặc định phổ biến trên Windows, sử dụng cơ chế mới nhưng có fallback cho một số executable/script như CMD và Windows script hosts.
- `Legacy`: hành vi tương thích kiểu cũ.

```powershell
$PSVersionTable.PSVersion

# PowerShell 7.3+:
$PSNativeCommandArgumentPassing
```

Trên Windows PowerShell 5.1, biến này không có cơ chế chuẩn tương ứng. Nếu một script thay preference để làm việc với một công cụ legacy, cần **giới hạn thay đổi trong phạm vi thích hợp** và khôi phục trạng thái; không sửa profile toàn máy như cách “chữa” lỗi quoting.

Ví dụ PowerShell 7.3+ chạy trong **phạm vi script riêng**:

```powershell
$originalMode = $PSNativeCommandArgumentPassing
try {
    $PSNativeCommandArgumentPassing = 'Standard'
    # Gọi native executable đã được kiểm chứng tại đây.
}
finally {
    $PSNativeCommandArgumentPassing = $originalMode
}
```

Không nên đặt `Standard` trong một script rồi mặc định mọi batch/CMD vẫn hành xử giống khi `Windows` mode làm fallback. Ghi rõ version/mode trong log chẩn đoán khi thực sự gặp khác biệt truyền argument.

### 10.4. Kiểm tra đối số bằng chương trình đích, không bằng cách in string ghép

Một native tool dùng để kiểm thử argv nên in **số lượng argument** và từng **giá trị** có ranh giới rõ, ví dụ thông qua JSON hoặc biểu diễn có escape. Đừng chỉ in:

```powershell
$nativeArgs -join ' '
```

vì hai mảng `@('one', 'two words')` và `@('one two', 'words')` có thể tạo chuỗi hiển thị rất giống nhau nhưng khác ranh giới. Một số argument còn chứa newline, quote, string rỗng hoặc ký tự Unicode khiến log thô không đủ để phân biệt.

Nếu máy đã cài Python và xác nhận `python` trên PATH là executable mong muốn, ví dụ **tùy chọn**:

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$script = 'import json,sys; print(json.dumps(sys.argv[1:], ensure_ascii=False))'
$argsToTest = @('-c', $script, '', 'two words', 'a"b', 'Tiếng Việt')

& $python @argsToTest
"Native exit code: $LASTEXITCODE"
```

Kết quả JSON thường cho thấy bốn đối số sau `-c script` (string rỗng, string có khoảng trắng, string có dấu quote, string Unicode). **Đây không phải bài yêu cầu cài Python**; nó chỉ dùng để chứng minh trên máy đã có một công cụ in argv. Nếu test khác mong đợi, ghi lại OS/PowerShell/version/mode và kiểm tra chính chương trình native nhận gì.

### 10.5. `--%`: stop-parsing token của PowerShell có giới hạn

Trên Windows, PowerShell hỗ trợ token `--%` để ngừng phần lớn việc phân tích argument remainder của **một lời gọi native** theo cú pháp PowerShell. Nó có thể giúp tương thích câu lệnh vốn dùng ký tự CMD-like:

```powershell
# Minh họa trên Windows: phần sau --% không qua parser thông thường của PowerShell.
cmd.exe --% /d /c echo Hello
```

Câu lệnh trên minh họa cấu trúc `native.exe --% literal arguments`. Sau token, biến PowerShell như `$name` không còn được mở rộng theo quy tắc thông thường, nhưng biến environment dạng `%NAME%` vẫn có thể được xử lý theo cơ chế đặc biệt. Không coi `--%` là phương pháp tổng quát để dựng argument động hoặc để vượt qua mọi tầng parse của CMD.

Với script tạo argument từ dữ liệu runtime, **mảng đối số và API phù hợp** thường rõ hơn `--%`. Token này có giới hạn về vị trí/dòng lệnh, platform và loại executable; cần thử trên PowerShell Windows mục tiêu.

## 11. `Start-Process -ArgumentList` khác lời gọi native trực tiếp

`Start-Process` là cmdlet tạo process, hỗ trợ các tính năng như `-Wait`, `-PassThru`, `-WorkingDirectory` và chuyển hướng luồng. Nó không phải bản sao của toán tử `&`.

Ví dụ trên Windows, gọi CMD con trả exit code 7:

```powershell
$proc = Start-Process -FilePath $env:ComSpec -ArgumentList '/d', '/c', 'exit /b 7' -Wait -PassThru
"Child PID=$($proc.Id)"
"Native exit code=$($proc.ExitCode)"
```

`-PassThru` trả `System.Diagnostics.Process`; `-Wait` đợi hoàn tất rồi mới đọc `ExitCode`. Lưu ý: `-ArgumentList` của `Start-Process` có kiểu `string[]`, nhưng cơ chế xây **argument string** cho process mới không đảm bảo mỗi phần tử array luôn giữ đúng ranh giới như `& $exe @nativeArgs` trong cơ chế native argument passing mới.

### 11.1. Trường hợp có đường dẫn chứa dấu cách

```powershell
$nativeArgs = @('--input', 'C:\Work Files\input.txt')

# Không được mặc định đoạn sau luôn giữ hai argv token đúng như trên:
# Start-Process -FilePath $exe -ArgumentList $nativeArgs
```

Nếu phải điều khiển chặt các argument native:

1. **Ưu tiên `& $exe @nativeArgs`** khi muốn gọi/đợi trong cùng PowerShell pipeline và kiểm tra `$LASTEXITCODE`.
2. Nếu cần `Start-Process` để kiểm soát process lifecycle, hãy kiểm thử với executable thật, xử lý dấu nháy trong argument string theo tài liệu đúng phiên bản và đọc `Process.ExitCode`.
3. Trên .NET hiện đại, `ProcessStartInfo.ArgumentList` cho phép thêm từng argument với API hỗ trợ. Windows PowerShell 5.1 dùng .NET Framework và không có đầy đủ API đó, nên code PowerShell 7 mới không mặc nhiên chạy được trên 5.1.

### 11.2. Exit code của native process khác terminating exception

```powershell
& $env:ComSpec /d /c 'exit /b 9'
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Warning "Native command returned code $code"
}
```

`$LASTEXITCODE` là mã kết thúc của native command gọi trực tiếp gần nhất theo quy tắc PowerShell. `$?` là Boolean thành công/thất bại của thao tác gần nhất và có thể thay đổi **sau mỗi lệnh**. Trên Windows PowerShell 5.1, native command trả mã khác 0 không tự động trở thành terminating exception để `try/catch` bắt. Nếu nghiệp vụ coi exit code khác 0 là lỗi, hãy tự kiểm tra mã rồi `throw` hoặc `exit` theo hợp đồng.

### 11.3. Start-Process, Start-Job và Process.Id

`Start-Job`, `Wait-Job`, `Receive-Job` dùng cho PowerShell background jobs và có cách thu output theo cơ chế job. `Job.Id` **không phải** `Process.Id`. Khi quản lý native process, giữ process object/handle để đợi và lấy exit code; không dùng số Job.Id để dừng một PID Windows.

## 12. Đường dẫn, tên command và quoting trên Windows

### 12.1. Đường dẫn executable có dấu cách

```powershell
$exe = 'C:\Program Files\ExampleTool\tool.exe'
$arguments = @('--version')

# Chỉ gọi khi tệp demo thực sự tồn tại.
if (Test-Path -LiteralPath $exe -PathType Leaf) {
    & $exe @arguments
} else {
    Write-Verbose 'Không có executable demo trên máy này'
}
```

Hai dấu nháy quanh đường dẫn trong **mã nguồn** xác định string literal; chúng không là ký tự được tự chèn vào biến `$exe`. Toán tử `&` gọi đường dẫn lưu trong một string có dấu cách nên không cần dựng một chuỗi có quote lồng nhau chứa cả `exe` lẫn các option.

### 12.2. `-Path` và `-LiteralPath`

```powershell
$file = 'C:\Work\[draft] report.txt'

# Dấu [ ] là ký tự trong đường dẫn, không phải wildcard pattern.
Get-Item -LiteralPath $file -ErrorAction Stop
```

Ví dụ yêu cầu tệp `$file` tồn tại; nếu không, cmdlet trả lỗi. `-LiteralPath` tránh wildcard interpretation của nhiều cmdlet FileSystem. **Nó không phải tham số phổ quát cho native executable**: một native program có thể dùng `--input`, `/file` hoặc positional filename. Khi dựng wrapper, cần phân tách cách gọi cmdlet và chương trình ngoài.

### 12.3. Kiểm soát command discovery

```powershell
$command = Get-Command -Name 'Get-Date' -CommandType Cmdlet -ErrorAction Stop
& $command
```

`Get-Command` phân giải command theo loại như Alias, Function, Cmdlet, Application, ExternalScript. Một tên command do người dùng cung cấp có thể trỏ đến function/alias/executable khác với kỳ vọng. Nếu automation thực thi thao tác nhạy cảm, hãy **giới hạn danh sách command được cho phép**, xác nhận `CommandType` và đường dẫn/nguồn command trước khi gọi.

Với công cụ native, `Get-Command git` có kết quả chưa chứng minh binary an toàn: PATH có thể chứa thư mục không tin cậy ở đầu. Kiểm tra source/path của executable nếu quyền hạn và tác động yêu cầu độ tin cậy cao.

### 12.4. Argument bắt đầu bằng dấu gạch ngang

```powershell
$fileName = '-draft.txt'
Get-Item -LiteralPath $fileName
```

Một giá trị `-draft.txt` có thể bị chương trình native tự hiểu là option. Nhiều CLI hỗ trợ dấu `--` để kết thúc option parsing trước positional filenames, nhưng **không có quy tắc này cho mọi executable Windows**. Cần đọc cú pháp chương trình đích; splatting không tự biến một string thành đối số positional an toàn nếu parser đích xem nó là option.

### 12.5. Thêm `cmd /c` là thêm một tầng parser

```powershell
$value = 'a&b'
"Value=[$value]"

# Không ghép $value vào cmd /c để diễn giải như một command line.
```

Trong CMD, ký tự `&` phân tách lệnh, `|` tạo pipe, `%VAR%` mở rộng biến, `^` là escape, và `!VAR!` có thể mở rộng theo delayed expansion. Khi gọi `cmd.exe /c` với chuỗi dựng từ dữ liệu, bạn cố ý đặt input qua **một parser khác**: dữ liệu có thể trở thành cú pháp thực thi nếu ghép/quote sai.

**Không dùng `Invoke-Expression` hoặc `cmd /c "$input"` với dữ liệu không tin cậy.** Thay bằng gọi executable trực tiếp với đường dẫn xác minh và các argument riêng, hoặc dùng API/cmdlet phù hợp.

## 13. `$PSBoundParameters` và chuyển tiếp tham số giữa các hàm

PowerShell có dictionary tự động `$PSBoundParameters` trong function/script có khai báo parameter, chứa các **parameter được caller bind một cách rõ ràng**. Đây là công cụ hữu ích để viết wrapper:

```powershell
function Write-DemoRecord {
    param(
        [string]$Name,
        [int]$Count = 1
    )
    "Name=$Name Count=$Count"
}

function Invoke-DemoRecord {
    [CmdletBinding()]
    param(
        [string]$Name,
        [int]$Count = 1
    )

    Write-DemoRecord @PSBoundParameters
}

Invoke-DemoRecord -Name 'alpha' -Count 3
```

`@PSBoundParameters` splat các key–value đã bind vào hàm đích. **Giá trị mặc định không được caller truyền** thường không xuất hiện trong dictionary; command đích sẽ dùng default **của chính nó**. Vì vậy, không suy rằng `$PSBoundParameters` chứa mọi giá trị effective của function.

### 13.1. Lọc khóa trước khi forward

Trong advanced function, `$PSBoundParameters` có thể chứa common parameters như `Verbose`, `ErrorAction` khi caller cung cấp. Nếu hàm đích không hỗ trợ tất cả key, việc splat nguyên dictionary có thể lỗi hoặc làm thay đổi hành vi ngoài ý muốn.

```powershell
function Invoke-DemoRecordSafe {
    [CmdletBinding()]
    param(
        [string]$Name,
        [int]$Count = 1
    )

    $forward = @{}
    foreach ($key in 'Name', 'Count') {
        if ($PSBoundParameters.ContainsKey($key)) {
            $forward[$key] = $PSBoundParameters[$key]
        }
    }

    Write-DemoRecord @forward
}

Invoke-DemoRecordSafe -Name 'beta' -Count 2 -Verbose
```

Chỉ `Name` và `Count` được chuyển tiếp. Cách này làm rõ API wrapper: không truyền bừa `Force`, `Recurse` hoặc parameter nhạy cảm chỉ vì chúng xuất hiện trong một dictionary.

### 13.2. Không splat nguyên `$PSBoundParameters` sang native executable

Common parameters như `-ErrorAction Stop` có ý nghĩa đối với cmdlet/function hỗ trợ, nhưng không tự trở thành option của mọi native executable. Một native program thường cần option riêng, ví dụ `--format`, `--input`, `/Q`; nó không có PowerShell parameter binder.

Do đó, khi wrapper muốn gọi một native CLI, nên có **lớp chuyển đổi tường minh**:

```powershell
function Get-NativeOptionsDemo {
    param(
        [ValidateSet('text', 'json')]
        [string]$Format = 'text',

        [string]$InputPath
    )

    $native = @('--format', $Format)
    if ($PSBoundParameters.ContainsKey('InputPath')) {
        $native += @('--input', $InputPath)
    }
    return ,$native
}

# Minh họa object/array được tạo; chưa gọi native executable.
$generated = Get-NativeOptionsDemo -Format json -InputPath 'C:\Work Files\doc.txt'
$generated | ForEach-Object { "ARG=[$_]" }
```

Việc `return ,$native` sử dụng unary comma để giảm khả năng pipeline tự enumerate mảng khi return, nhưng **caller vẫn phải hiểu cách PowerShell pipeline truyền collections**. Với function chỉ thuần trả argument array cho wrapper, có thể quy định rõ kiểu return và dùng `Write-Output -NoEnumerate` phù hợp.

### 13.3. Vì sao mapping tường minh an toàn hơn?

Một tham số `-InputPath` của wrapper không nhất thiết có cùng tên hoặc ý nghĩa với option `--input` của native tool. Việc ánh xạ cho phép:

1. Xác thực đường dẫn và domain giá trị tại biên API.
2. Bảo toàn mỗi argument thành **phần tử riêng**.
3. Giới hạn option nào caller có thể điều khiển.
4. Kiểm tra đúng thứ tự hoặc các option xung đột của native executable.
5. Không lộ common parameters hay token quản trị mà native tool không nhận.

## 14. Hàm mẫu: tạo lời gọi linh hoạt có kiểm soát

Một wrapper thực tế nên **tách việc chọn command**, **tạo arguments** và **thực thi**. Ví dụ sau dùng **cmdlet PowerShell chỉ đọc dữ liệu**, nên không cần file demo tồn tại để hiểu cấu trúc.

```powershell
function Get-SafeDirectoryInventory {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$Root,

        [switch]$IncludeHidden,
        [switch]$Recurse
    )

    if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
        throw "Directory not found: $Root"
    }

    $cmd = Get-Command Get-ChildItem -CommandType Cmdlet -ErrorAction Stop
    $params = @{
        LiteralPath  = $Root
        File         = $true
        Recurse      = [bool]$Recurse
        ErrorAction  = 'Stop'
    }
    if ($IncludeHidden) {
        $params.Force = $true
    }

    & $cmd @params | Select-Object -Property FullName, Length
}

# Ví dụ: chỉ liệt kê file dưới thư mục hiện hành, không sửa file.
Get-SafeDirectoryInventory -Root (Get-Location).Path
```

**Đọc cấu trúc:**

- `-Root` là đường dẫn do caller cung cấp; được kiểm tra là thư mục.
- `Get-ChildItem` được giải quyết là cmdlet; không gọi một native executable không rõ nguồn.
- `@params` truyền parameter **theo tên**, không phụ thuộc vào thứ tự của hashtable.
- `LiteralPath` tránh wildcard interpretation của tên thư mục.
- `File = $true` yêu cầu FileSystem provider trả file (tham số động phụ thuộc provider); `Recurse` và `Force` có ý nghĩa rõ.
- Output là các object có `FullName` và `Length`, không làm bẩn success stream bằng prompt/debug text.

**Giới hạn:** trong phiên Windows PowerShell 5.1/PowerShell 7 trên FileSystem provider, `-File` được hỗ trợ; nhưng không giả định tất cả PowerShell providers có `-File`. `Test-Path` và hành động liệt kê có khoảng thời gian thay đổi, nên filesystem có thể bị thay đổi giữa hai bước; `ErrorAction Stop` mới là lớp xử lý lỗi lúc thực thi.

### 14.1. Có thể truyền array splatting để tạo positional arguments

```powershell
function Show-ThreeItems {
    param([string]$One, [string]$Two, [string]$Three)
    "[$One] [$Two] [$Three]"
}

$values = @('A', 'B C', 'D')
$callTarget = 'Show-ThreeItems'
& $callTarget @values
```

Một array trong trường hợp này là cách phù hợp vì ba parameter nhận **theo vị trí**. Ngược lại, ví dụ `Get-SafeDirectoryInventory` dùng hashtable vì muốn chọn named parameters tùy điều kiện.

### 14.2. Không tạo một “command string” rồi parse lại

Anti-pattern:

```powershell
$root = 'C:\Work Files'
$commandLine = "Get-ChildItem -LiteralPath $root -Recurse"

# Không chạy lệnh sau với input không tin cậy:
# Invoke-Expression $commandLine
```

Không có nhu cầu tái phân tích một command string trong hai ví dụ trên. Mảng, hashtable, `&` và parameter binder đã đủ để giữ cấu trúc lệnh mà không biến dữ liệu thành mã.

## 15. Những lỗi phổ biến khi kết hợp array, splatting và toán tử gọi

### 15.1. “The term ... is not recognized” dù lệnh có thật

```powershell
$commandLine = 'Get-Date -Format yyyy-MM-dd'

# Sai: & không phân tích lại chuỗi thành tên lệnh + tham số.
# & $commandLine
```

Sửa bằng cách giữ tên command và tham số riêng:

```powershell
$command = 'Get-Date'
$parameters = @{ Format = 'yyyy-MM-dd' }
& $command @parameters
```

Nếu tên command là đường dẫn, cũng giữ nguyên **một string chứa đường dẫn**, không tự chèn quote vào dữ liệu.

### 15.2. Splat hashtable chứa key sai

```powershell
$params = @{
    Name = 'Get-Date'
    UnknownOption = 'value'
}

# Gọi sẽ có nguy cơ lỗi binding vì UnknownOption không hợp lệ:
# Get-Command @params
```

PowerShell parameter binder xác minh parameter được công bố. Đối với wrapper xử lý dữ liệu bên ngoài, dùng allowlist key và validation thay vì splat nguyên dictionary chưa được kiểm soát.

### 15.3. Truyền mảng vào parameter kiểu mảng nhưng lại splat

```powershell
function Measure-DemoGroup {
    param([string[]]$Names)
    "Count: $($Names.Count)"
}

$names = @('A', 'B', 'C')

# Rõ nghĩa: Names nhận một array.
Measure-DemoGroup -Names $names

# Không suy rằng @names luôn tương đương tham số -Names $names.
# Measure-DemoGroup @names
```

Hàm `Measure-DemoGroup` nhận một parameter có kiểu `[string[]]`, nên `-Names $names` rõ ràng hơn việc bung các phần tử thành nhiều positional arguments. Khi dùng `@names`, binder có thể phải giải quyết một số positional values không phù hợp với chữ ký hàm.

### 15.4. Mảng lồng nhau làm sai số argument

```powershell
$flat = @('a', 'b')
$nested = , @('a', 'b')

"Flat count=$($flat.Count)"
"Nested outer count=$($nested.Count)"
"Nested first element type=$($nested[0].GetType().FullName)"
```

Nếu command đích cần **hai** positional arguments, không gửi một phần tử chứa array và giả định splatting tự flatten đệ quy mọi tầng. Thử với function nhận từng argument và in **type** để biết binder đang nhận gì.

### 15.5. Dùng `Write-Output` trong hàm tạo arguments

Trong PowerShell, output của function đi qua pipeline; collections có thể bị **enumerate** thành nhiều output objects:

```powershell
function New-Options {
    @('--name', 'two words')
}

$values = @(New-Options)
"Count=$($values.Count)"
```

Ví dụ cho thấy caller có thể thu lại các output object thành mảng bằng `@(...)`. Nhưng khi muốn **một object duy nhất là array**, cần kiểm soát enumeration (ví dụ unary comma hoặc `Write-Output -NoEnumerate`) và kiểm thử type cụ thể. Các hàm wrapper được gọi từ pipeline thường nên công bố chính xác chúng xuất một collection hay nhiều object.

### 15.6. Native program vẫn nhận dấu quote sai

```powershell
$nativeArgs = @('--name', 'A "quoted" word', '--empty', '')
```

Đầu tiên, kiểm tra PowerShell array đúng 4 phần tử. Tiếp theo, chạy tool **in argv thực tế**, kiểm tra string rỗng và quote, ghi lại PowerShell version/OS/mode. Không “sửa” bằng cách tự thêm quote vào mọi giá trị: điều đó có thể khiến chương trình đích nhận dấu quote như dữ liệu hoặc bị parser thứ hai hiểu sai.

### 15.7. CMD/batch là ngoại lệ khác với native EXE thông thường

Một script `.cmd` không phải một executable C/C++ nhận argv theo cùng cách mọi chương trình native khác. Khi PowerShell khởi chạy `cmd.exe` hoặc `.bat/.cmd`, có parser CMD, mở rộng `%VAR%`, escaping bằng `^`, quote và command separator `&` riêng.

Nếu bạn không kiểm soát hoàn toàn dữ liệu, **đừng dựng lệnh CMD phức tạp từ string**. Với thao tác filesystem phổ biến, dùng cmdlet PowerShell như `Get-ChildItem`, `Copy-Item`, `Join-Path`, `Test-Path` thay vì đưa input qua CMD một cách không cần thiết.

## 16. Bảo mật: command injection và parameter injection là hai lớp khác nhau

### 16.1. Command injection qua việc diễn giải lại string

```powershell
$userText = 'report.txt; Write-Output MALICIOUS'

# KHÔNG thực hiện theo kiểu này với input không tin cậy:
# Invoke-Expression "Get-Item $userText"

# Dùng dữ liệu qua parameter có hợp đồng:
Get-Item -LiteralPath $userText -ErrorAction SilentlyContinue
```

`Invoke-Expression` sẽ diễn giải input được ghép **như mã PowerShell**, nên dấu `;`, ký tự pipeline và substitution có thể tạo lệnh ngoài ý muốn. `Get-Item -LiteralPath` chỉ xem chuỗi là tên đường dẫn; nếu tệp không tồn tại sẽ báo lỗi/không có kết quả, nhưng không biến nó thành lệnh mới.

**Không đồng nghĩa “dùng & thì luôn an toàn”:** nếu attacker được tự chọn `$commandName`, call operator vẫn có thể chạy một command nguy hiểm thật. Cần xác minh/allowlist **cả command path lẫn arguments**.

### 16.2. Parameter injection qua option của chính chương trình đích

Giả sử một native tool hỗ trợ `--delete`, và input người dùng được dùng trực tiếp như option không giới hạn:

```powershell
$userValue = '--delete'
$nativeArgs = @($userValue)

# Không gọi native tool khi chưa rõ userValue được phép là option hay data.
```

Mảng đối số giúp giữ ranh giới argument, nhưng **không tự ngăn ứng dụng đích hiểu một string là option**. Nếu người dùng chỉ được cung cấp tên file, hãy:

- Dùng option như `--input` với value ở vị trí được tài liệu hóa.
- Dùng `--` nếu **đúng chương trình đích** hỗ trợ option terminator.
- Kiểm tra domain/path và giới hạn thao tác.
- Không forward nguyên các key trong hashtable của người dùng vào lệnh có `-Force`, `-Recurse` hoặc option xóa dữ liệu.

### 16.3. Splatting không phải sandbox

```powershell
$options = @{
    LiteralPath = 'C:\Data'
    Recurse = $true
    Force = $true
}

# Đừng splat dictionary tự tạo từ user input vào Remove-Item.
# Remove-Item @options
```

Đây là **anti-pattern chỉ để đọc hiểu**, không thực thi: với lệnh xóa, những switch trong dictionary có tác dụng thật. Tốt hơn là wrapper công bố một tập option tối thiểu, thực thi `-WhatIf`/dry-run hợp lệ ở môi trường test, kiểm tra owner, scope và yêu cầu xác nhận độc lập khi có tác động nguy hiểm.

### 16.4. Script block và code signing

`& { ... }` gọi code trong script block được tạo bởi ứng dụng. Nếu biến string được chuyển thành code qua `[scriptblock]::Create($untrustedString)` rồi gọi `&`, bạn vẫn đang **biến dữ liệu thành mã**, có nguy cơ tương tự việc eval chuỗi.

Một script `.ps1` được tải từ nguồn bên ngoài cũng không an toàn chỉ vì gọi bằng `&`; cần kiểm tra nguồn, nội dung, quyền và chính sách script execution của môi trường. Execution policy **không phải ranh giới bảo mật tuyệt đối** và không thay thế code review hoặc kiểm soát quyền thực thi.

### 16.5. Không log secret qua argument list

Argument và command-line text của native process có thể bị quan sát qua công cụ quản trị/process inspection theo quyền tương ứng. Mảng đối số **không mã hóa secret**. Nếu CLI hỗ trợ nhận secret từ stdin/credential manager hoặc cấu hình có quyền bảo vệ, nên dùng cơ chế đó thay vì truyền token dưới dạng `--password VALUE` rồi ghi log toàn bộ arguments.

Khi cần debug, log **tên option và số lượng argument**, che dữ liệu nhạy cảm, tránh in nguyên `$nativeArgs` nếu mảng chứa token, mật khẩu, email cá nhân hoặc thông tin nội bộ.

## 17. Output, lỗi và trạng thái khi gọi bằng `&`

Call operator không tự biến mọi command thành một hàm “trả về string”. PowerShell có **nhiều output streams**, và native process có **stdout/stderr** của hệ điều hành. Quan sát kết quả phải đúng loại lệnh.

### 17.1. PowerShell cmdlet và success stream

```powershell
$command = 'Get-Date'
$value = & $command

"Type: $($value.GetType().FullName)"
$value.ToString('yyyy-MM-dd')
```

`Get-Date` thông thường xuất `DateTime` object vào success stream. Khi gán biến, bạn nhận object, không phải dòng text do một shell con in ra.

Lệnh `Get-ChildItem` có thể xuất **nhiều object**. Khi gán kết quả của pipeline vào biến, PowerShell có thể cho `$null`, một object đơn hoặc mảng tùy số output; nếu cần xử lý đồng nhất kiểu collection:

```powershell
$items = @(Get-ChildItem -LiteralPath (Get-Location).Path -ErrorAction Stop)
"Item count: $($items.Count)"
```

`@(...)` đảm bảo mảng kết quả để duyệt; nó không thay nội dung các object và không tự bảo đảm truy cập thư mục thành công nếu cmdlet báo lỗi.

### 17.2. Non-terminating error và `-ErrorAction Stop`

Nhiều cmdlet có thể phát **non-terminating error** trên Error stream mà vẫn tiếp tục. Nếu wrapper cần dừng ngay:

```powershell
try {
    $result = Get-Item -LiteralPath 'C:\missing-demo-file.txt' -ErrorAction Stop
    "Found: $($result.FullName)"
}
catch {
    Write-Warning "Không đọc được file demo: $($_.Exception.Message)"
}
```

Ở đây path là ví dụ, không cần tệp tồn tại. `-ErrorAction Stop` liên quan cmdlet/function hỗ trợ common parameter, **không tự đảm bảo** native process trả mã khác 0 sẽ được bắt như một exception.

### 17.3. Mã của native executable và các biến tự động

```powershell
& $env:ComSpec /d /c 'exit /b 4'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    "Native process failed with code $rc"
}
```

Chỉ chạy ví dụ này trên Windows có `ComSpec` hợp lệ. Lưu `$LASTEXITCODE` **ngay sau lời gọi native**. Biến `$?` thể hiện thành công/thất bại gần nhất dưới dạng Boolean và bị tác động bởi những lệnh tiếp theo; nó không thay cho việc đọc đúng `$LASTEXITCODE`.

Khi PowerShell script được gọi từ CI/CD, wrapper nên quyết định rõ **mã exit của chính script**:

```powershell
& $env:ComSpec /d /c 'exit /b 0'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "Step failed: $rc"
    exit $rc
}

'Step passed'
```

Đoạn sau giả định chạy trong script/tiến trình thử nghiệm, không phải đoạn cần `exit` trong phiên PowerShell đang chứa công việc chưa lưu. Đây là một ví dụ mã 0; nếu thay bằng mã 9, nhánh lỗi sẽ chủ động truyền thất bại ra runner.

### 17.4. Không giả định pipe là byte stream trên mọi command

```powershell
$paths = @('C:\Temp', 'C:\Work Files')

# Mỗi string đi qua pipeline như một object.
$paths | ForEach-Object { "Path=[$_]" }
```

Giữa cmdlet/function, pipeline thường truyền **object**. Nhưng khi gọi native executable, PowerShell có thể chuyển output thành **text/bytes** và encoding phù hợp với runtime/phiên bản. Nếu file nhị phân hoặc dữ liệu cần bảo toàn byte chính xác, tránh dựng pipeline text tùy tiện; ưu tiên API/file/stream có hợp đồng encoding rõ.

### 17.5. `&` không tự thay working directory hay environment

```powershell
$here = (Get-Location).Path
$env:LESSON_FLAG = 'demo'

& Get-Date

"Location remains: $((Get-Location).Path)"
```

Call operator không tự tạo một process Windows cho cmdlet, không tự tạo shell mới hay environment mới; nó chỉ chọn cách gọi. Nếu gọi **external executable**, OS tạo process riêng với môi trường theo cơ chế launcher; nếu gọi **function/script block**, mã chạy trong PowerShell runtime theo scope quy định. Trong ví dụ, `$env:LESSON_FLAG` được đặt trong **process hiện tại**; cần khôi phục nếu thực hành trong phiên dùng chung.

## 18. Bảng đối chiếu: PowerShell, Bash và CMD

| Mục tiêu | PowerShell | Bash/POSIX sh | CMD |
|---|---|---|---|
| Mảng giá trị | `$a = @('x','two words')` | Bash `a=('x' 'two words')`; POSIX sh không có array tổng quát | Batch không có typed array tương tự |
| Tham số positional | `param(...)`, `$args` | `$1`, `$2`, `"$@"` | `%1`, `%2`, `%*` |
| Bung mảng làm arguments | `Command @a` | Bash `command "${a[@]}"` | Không có cùng cơ chế |
| Named parameters | `Command -Name value` | Tùy chương trình, getopt/CLI | Tùy chương trình |
| Named parameter splatting | `Command @hashtable` | Không có cú pháp chung tương đương | Không có cú pháp chung tương đương |
| Gọi tên command lưu trong biến | `& $cmd @a` | `"$cmd" "${a[@]}"` (Bash, khi cmd là một tên/đường dẫn) | Phụ thuộc batch parser/escaping |
| Gọi shell code trong scope hiện tại | `. .\script.ps1` (dot-source) | `. ./script.sh` / `source` trong shell hỗ trợ | `call script.cmd` khác cơ chế |
| Chuỗi chứa lệnh như dữ liệu | Không tự eval bằng `&` | `"$cmd"` không tự parse nhiều lệnh | CMD có nhiều lần expansion |
| Chạy code từ string | `Invoke-Expression` (nguy cơ) | `eval` (nguy cơ) | `cmd /c` với string (nguy cơ) |
| Native exit code | `$LASTEXITCODE` | `$?` | `%ERRORLEVEL%` |
| Kết quả cmdlet/function | Object trên success stream | Thường byte/text trên stdout | Text/bytes |

Mục tiêu của bảng không phải khuyên “dịch cú pháp từng ký tự”. Ngữ nghĩa shell khác nhau, nên cần chuyển **mục đích và hợp đồng**: một tên command, mỗi argument tách riêng, output/error rõ và mã thoát được kiểm tra đúng loại.

### 18.1. Điểm giống với Bash `"$@"` nhưng không đồng nhất

Trong Bash, `"$@"` mở rộng thành từng positional argument giữ ranh giới theo quoting. Trong PowerShell, `@myArray` cũng là công cụ truyền nhiều argument, nhưng:

- Quy tắc **PowerShell parameter binding** là riêng khi command là cmdlet/function.
- Windows native process dùng cơ chế **command-line marshalling** phụ thuộc PowerShell và parser của executable.
- Mảng PowerShell là **object collection** có thể chứa số, Boolean, array lồng nhau, không chỉ string.
- `@hashtable` cung cấp named parameter splatting, không tương đương một Bash `"$@"` bất kỳ.

Không dùng một script Bash gọi `"$@"` làm bằng chứng chắc chắn cho mọi trường hợp native argument passing trên Windows PowerShell 5.1.

## 19. Ma trận kiểm thử trước khi đưa wrapper vào CI/CD

Mảng và splatting thường hoạt động tốt với input đơn giản, nhưng dễ sai khi gặp quote, empty string, nested array hoặc parameter set. Hãy kiểm tra cả **số lượng argument**, **giá trị**, **kiểu**, **exit status** và **command được thực thi**.

| Tình huống | Đầu vào | Điều cần xác minh |
|---|---|---|
| Chuỗi đơn giản | `alpha` | Một argument, không đổi nội dung |
| Khoảng trắng | `two words` | Không tự tách thành hai |
| Chuỗi rỗng | `''` | Native argv bảo toàn hay bỏ mất theo phiên bản |
| Quote bên trong | `a"b` | Native argv có giữ dấu nháy không |
| Dấu phẩy | `a,b` | Một string hay hai phần tử theo khai báo |
| Ký tự shell | `a&b`, `x;y` | Không bị đánh giá thành command khác |
| Bắt đầu bằng dấu gạch ngang | `-draft.txt` | Parser native có hiểu là option không |
| Đường dẫn chứa ngoặc vuông | `C:\Work\[draft].txt` | Cmdlet dùng `-LiteralPath` |
| Unicode | `Tiếng Việt` | Encoding thực của native executable |
| Key sai trong hashtable | `UnknownParameter` | Binder từ chối, không âm thầm bỏ qua |
| Switch Boolean | `$true`, `$false` | Bật/tắt chính xác |
| Nested array | `, @('a','b')` | Một nested object hay hai arguments |
| Command path chứa dấu cách | `C:\Program Files\tool.exe` | `& $exe` gọi đúng path |
| CMD/batch | `tool.cmd` | Có parser CMD bổ sung |
| PowerShell 5.1 so với 7.3+ | Cùng native arguments | Cách truyền argv khác nhau không |
| Native exit code | Process trả 7 | Wrapper báo lỗi thay vì chỉ in stdout |

### 19.1. Bài kiểm thử thuần PowerShell, không sửa file

```powershell
function Assert-TextEqual {
    param(
        [string]$Expected,
        [string]$Actual,
        [string]$Label
    )
    if ($Expected -cne $Actual) {
        throw "FAIL $Label: expected=[$Expected], actual=[$Actual]"
    }
}

function Join-DemoArgs {
    param([string]$First, [string]$Second, [string]$Third)
    "[$First]|[$Second]|[$Third]"
}

function Format-Demo {
    param([string]$Label, [switch]$Upper)
    if ($Upper) {
        $Label.ToUpperInvariant()
    } else {
        $Label
    }
}

$target = 'Join-DemoArgs'
$arr = @('alpha', 'two words', 'a&b')
$actual = & $target @arr
Assert-TextEqual '[alpha]|[two words]|[a&b]' $actual 'array splatting'

$target = 'Format-Demo'
$p = @{ Label = 'safe'; Upper = $true }
$actual = & $target @p
Assert-TextEqual 'SAFE' $actual 'hashtable splatting'

$p.Upper = $false
$actual = & $target @p
Assert-TextEqual 'safe' $actual 'switch false'

$nested = , @('a', 'b')
if ($nested.Count -ne 1 -or $nested[0].Count -ne 2) {
    throw 'FAIL nested array'
}

'PASS: pure PowerShell tests'
```

Đoạn này chỉ khai báo hàm và kiểm tra output; không đụng Registry, file hay chương trình ngoài. Nó **chứng minh PowerShell parameter binding**, chứ **không chứng minh native executable nhận argv thế nào**.

### 19.2. Bài kiểm thử native cần một executable quan sát argv

Một test native tốt cần in **số phần tử sau khi chương trình đích giải mã** và nội dung từng phần tử dưới dạng có escape (ví dụ JSON). Công cụ in argv chuyên dụng hoặc Python ví dụ ở mục 10.4 có thể đáp ứng nếu máy đã cài.

```text
ARG_COUNT=4
ARG[0]=<empty string>
ARG[1]=two words
ARG[2]=a"b
ARG[3]=Tiếng Việt
```

Đây chỉ là **định dạng mong muốn của một test**, không phải kết quả bảo đảm trên mọi môi trường. Khi kiểm thử, ghi nhận:

1. `$PSVersionTable.PSVersion` và `$PSVersionTable.PSEdition`.
2. Windows/Unix và runtime của native executable.
3. `$PSNativeCommandArgumentPassing` nếu phiên bản hỗ trợ.
4. Đường dẫn executable, số argument, mỗi nội dung, mã thoát và stderr.
5. Test cả quote, empty string, khoảng trắng, dấu gạch ngang và Unicode.

Không đưa secret thật vào process command line, test snapshot hoặc log CI.

### 19.3. Kiểm tra trường hợp command không tìm thấy

```powershell
$name = 'Not-A-Real-Command-For-This-Demo'
try {
    $cmd = Get-Command -Name $name -ErrorAction Stop
    & $cmd
}
catch {
    'Command not found or not usable'
}
```

Khi làm việc thật, tên lệnh không thể chắc chắn “không tồn tại” ở mọi máy; test phải có môi trường/fixture rõ ràng. Nguyên tắc là **resolve và fail sớm**, không lấy chuỗi đầu vào rồi nhét vào `Invoke-Expression`.

## 20. Bài tập thực hành có đáp án

### Bài 1 — Một string hay hai array items?

```powershell
$a = 'red', 'two words'
$b = 'red two words'
```

**Đáp án:** `$a` có hai phần tử, phần tử thứ hai chứa dấu cách; `$b` là một string. Dấu cách trong một string không tự tạo thêm argument.

### Bài 2 — `@(...)` dùng khi kết quả có 0 hoặc 1 object

```powershell
$items = @(Get-ChildItem -LiteralPath (Get-Location).Path)
```

**Đáp án:** Array subexpression thu output thành mảng, kể cả khi không có hoặc chỉ có một object. `$items.Count` sẽ dễ dùng thống nhất hơn khi xử lý collection; vẫn cần kiểm tra lỗi truy cập filesystem.

### Bài 3 — Unary comma và nested array

```powershell
$nested = , @('x', 'y')
```

**Đáp án:** Mảng ngoài có một phần tử, phần tử đó là mảng trong gồm hai phần tử. Không được mặc định `@nested` sẽ flatten đệ quy mọi tầng.

### Bài 4 — Splat ba positional arguments

```powershell
function Show-Triplet {
    param([string]$A, [string]$B, [string]$C)
    "$A|$B|$C"
}

$items = @('one', 'two words', 'three')
Show-Triplet @items
```

**Đáp án:** Output là `one|two words|three`. `@items` lần lượt bind các phần tử vào positional parameters; `'two words'` vẫn là **một đối số**.

### Bài 5 — Hashtable key có cần chứa dấu gạch ngang?

```powershell
$params = @{ Name = 'Get-Date'; ErrorAction = 'Stop' }
Get-Command @params
```

**Đáp án:** Không. Key là `Name`, `ErrorAction`, không phải `'-Name'`. PowerShell binder ánh xạ key với parameter của `Get-Command`.

### Bài 6 — Switch false khác chuỗi 'false'

**Câu hỏi:** Với `[switch]$DryRun`, hashtable nên dùng `DryRun = $false` hay `DryRun = 'false'`?

**Đáp án:** Dùng `$false` kiểu Boolean. Một string chứa chữ `false` không phải cách biểu diễn switch off rõ ràng và nhất quán theo mọi tình huống binding.

### Bài 7 — Vì sao call operator không gọi được cả câu lệnh?

```powershell
$commandLine = 'Get-Date -Format yyyy'
& $commandLine
```

**Đáp án:** `&` coi chuỗi là **tên command**, không parse lại thành `Get-Date` và các option. Cách đúng:

```powershell
$command = 'Get-Date'
$params = @{ Format = 'yyyy' }
& $command @params
```

### Bài 8 — Gọi script path có dấu cách

Giả sử có `C:\Work Files\Demo\demo.ps1`, cần gọi với `-Name 'Lan Anh'`.

```powershell
$scriptPath = 'C:\Work Files\Demo\demo.ps1'
& $scriptPath -Name 'Lan Anh'
```

**Đáp án:** `&` gọi path lưu trong một string; không cần nhét dấu nháy kép **vào chính nội dung biến**. Script phải có thật và được phép chạy theo chính sách.

### Bài 9 — Call operator và dot sourcing

**Câu hỏi:** `& $block` khác `. $block` ra sao?

**Đáp án:** `&` gọi script block trong scope riêng theo quy tắc PowerShell; dot sourcing thực thi trong scope **hiện tại**, có thể làm thay đổi biến/hàm của caller. Cả hai không mặc định tạo Windows process mới.

### Bài 10 — Chuỗi rỗng sang native executable

```powershell
$nativeArgs = @('--label', '', '--note', 'a"b')
```

**Câu hỏi:** `$nativeArgs.Count` bằng 4 có chứng minh executable nhận đủ bốn argument không?

**Đáp án:** Không. PowerShell array có bốn phần tử, nhưng bước native argument passing có thể thay đổi empty string/embedded quote theo phiên bản và chế độ. Hãy dùng executable kiểm tra argv thật; đặc biệt so sánh Windows PowerShell 5.1 với PowerShell 7.3+.

### Bài 11 — `Start-Process -ArgumentList` có giữ biên argument như `&` không?

**Đáp án:** Không thể mặc định. `Start-Process` xây argument string theo hợp đồng riêng; mảng `-ArgumentList` không giống hoàn toàn cơ chế native argument marshalling của một lời gọi `& $exe @nativeArgs`. Với path có dấu cách/quote, phải kiểm thử trên chương trình đích.

### Bài 12 — `$PSBoundParameters` chứa giá trị mặc định không?

```powershell
function Test-Default {
    param([string]$Name = 'default')
    "EffectiveName=$Name"
    "WasBound=$($PSBoundParameters.ContainsKey('Name'))"
}

Test-Default
Test-Default -Name 'explicit'
```

**Đáp án:** Khi không truyền `-Name`, giá trị effective là `default` nhưng `PSBoundParameters` thường không chứa key đó. Khi caller chỉ định `-Name`, key được bind rõ và có mặt trong dictionary.

### Bài 13 — `Invoke-Expression` có phải cách sửa lỗi quoting?

Một user cung cấp:

```powershell
$path = 'C:\Work Files\data.txt'
```

**Câu hỏi:** Có nên dùng `Invoke-Expression "Get-Item $path"`?

**Đáp án:** Không. Nó biến một chuỗi thành mã PowerShell và có nguy cơ command injection nếu path không tin cậy. Dùng `Get-Item -LiteralPath $path`. Nếu muốn chọn tên cmdlet động, dùng `& $cmd -LiteralPath $path` sau khi kiểm tra `$cmd`.

### Bài 14 — Splat từ dữ liệu không tin cậy

Caller gửi hashtable:

```powershell
$userOptions = @{
    LiteralPath = 'C:\Work'
    Recurse = $true
    Force = $true
}
```

**Câu hỏi:** Có nên truyền thẳng `@userOptions` vào `Remove-Item` không?

**Đáp án:** Không. Splatting không phải sandbox; `Recurse` và `Force` có thể thay đổi phạm vi/xác nhận của thao tác. Wrapper phải allowlist tùy chọn, giới hạn đường dẫn, kiểm tra quyền và xác nhận độc lập. **Không thực thi lệnh xóa trong ví dụ này.**

### Bài 15 — Vì sao `-LiteralPath` hữu ích?

```powershell
$path = 'C:\Work\[draft].txt'
Get-Item -LiteralPath $path
```

**Đáp án:** `-LiteralPath` xử lý `[draft]` là ký tự đường dẫn, không coi dấu ngoặc vuông là wildcard expression. Đây là parameter cmdlet khi được hỗ trợ; không được mặc định mọi native tool cũng có `-LiteralPath`.

### Bài 16 — Exit code của native command

```powershell
# Windows có cmd.exe:
& $env:ComSpec /d /c 'exit /b 5'
$rc = $LASTEXITCODE
```

**Đáp án:** `$rc` thường là 5, cho biết native command trả nonzero. `try/catch` không tự bảo đảm bắt lỗi này như terminating exception trong Windows PowerShell 5.1. Wrapper cần so mã và tự phát lỗi/thoát theo hợp đồng.

### Bài 17 — CMD parser có thể làm thay đổi đối số

Một script PowerShell cần truyền tên tệp chứa ký tự `&` cho công cụ ngoài. **Câu hỏi:** Việc dùng `& $exe @nativeArgs` có đủ nếu `$exe` thực chất là `cmd.exe` nhận `/c` và một chuỗi lệnh không?

**Đáp án:** Không đủ để bỏ qua parser CMD. PowerShell tạo argument cho `cmd.exe`, sau đó CMD còn **phân tích lại chuỗi lệnh**. Nếu có thể, gọi executable cần làm việc **trực tiếp**; nếu buộc qua CMD, dùng escaping/quoting theo CMD và giới hạn dữ liệu.

### Bài 18 — Chọn kiểu splatting cho tình huống

**Yêu cầu:** Chọn cách phù hợp nhất: (a) hai positional values cần truyền theo thứ tự; (b) ba named parameters tùy chọn; (c) một hàm nhận một parameter `[string[]]`.

**Đáp án:** (a) Array splatting `@values`. (b) Hashtable splatting `@parameters`. (c) Gọi `-Names $values` rõ ràng để truyền **một argument kiểu array** cho parameter, thay vì giả định splat sẽ bind giống nhau.

## 21. Tổng kết: bốn quy tắc để xây lời gọi PowerShell đúng

### 21.1. Quy tắc 1 — Tách tên command khỏi argument

```powershell
$command = 'Get-Date'
$options = @{ Format = 'yyyy-MM-dd' }
& $command @options
```

Không dựng `'Get-Date -Format yyyy-MM-dd'` rồi gọi `&` và chờ PowerShell parse nó thành nhiều token. Nếu cần dynamic invocation, tên command và các argument phải là **hai cấu trúc tách biệt**.

### 21.2. Quy tắc 2 — Chọn đúng loại splatting

- **Array splatting `@array`:** phù hợp đối số positional có thứ tự.
- **Hashtable splatting `@hashtable`:** phù hợp named parameters của cmdlet/function.
- **Truyền biến array trực tiếp:** phù hợp một parameter có kiểu mảng, ví dụ `-Names $names`.
- **Đừng dùng một string chứa các khoảng trắng làm “argument array”** và đừng cố tách nó bằng `-split ' '` khi dữ liệu có khoảng trắng/quote hợp lệ.

### 21.3. Quy tắc 3 — Ranh giới PowerShell/native cần kiểm chứng

Windows PowerShell 5.1 có native argument passing legacy; PowerShell 7.3+ có các chế độ `Standard`, `Windows`, `Legacy`. Cùng một mảng có thể được **native process** diễn giải khác nhau, đặc biệt với quote, empty string hoặc CMD/batch. Dùng executable in argv, kiểm tra mode/version và đọc exit status.

### 21.4. Quy tắc 4 — Splatting không thay thế validation

`&` tránh việc đánh giá lại **cả chuỗi lệnh** như `Invoke-Expression`, nhưng một tên command không tin cậy vẫn có thể chọn lệnh nguy hiểm. Một hashtable chứa `Recurse`/`Force` vẫn có thể gây tác động lớn, và native program vẫn có thể hiểu string bắt đầu bằng `-` như option. Phải kiểm tra **nguồn command, key, path, các giá trị và hậu điều kiện**.

Tóm lại, PowerShell cung cấp mảng dữ liệu, splatting và toán tử gọi để **giữ cấu trúc lời gọi thay vì lắp ghép chuỗi**. Hiểu đúng phạm vi mỗi công cụ giúp script nhất quán khi chuyển giữa cmdlet, function, script block và native executable, đặc biệt trên Windows và trong CI/CD.

### Tài liệu kỹ thuật tra cứu

- [Microsoft Learn — about_Splatting](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_splatting).
- [Microsoft Learn — about_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_operators).
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing).
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules).
- [Microsoft Learn — about_Arrays](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_arrays).
- [Microsoft Learn — about_Hash_Tables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_hash_tables).
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters).
- [Microsoft Learn — about_Command_Precedence](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_command_precedence).
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables).
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command).
- [Microsoft Learn — ProcessStartInfo.ArgumentList](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist).
- [Microsoft Learn — ProcessStartInfo.Arguments](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.arguments).
