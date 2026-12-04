# Splatting và ràng buộc tham số trong PowerShell

Một lệnh PowerShell thường có nhiều tham số:

~~~powershell
Get-ChildItem -LiteralPath 'C:\Work\My Project' -Recurse -File -ErrorAction Stop
~~~

Khi cần sử dụng cùng bộ tùy chọn ở nhiều nơi, hoặc xây dựng tham số từ cấu hình, bạn có thể đưa chúng vào một **hashtable** và dùng **splatting**:

~~~powershell
$options = @{
    LiteralPath = 'C:\Work\My Project'
    Recurse     = $true
    File        = $true
    ErrorAction = 'Stop'
}

Get-ChildItem @options
~~~

Ký hiệu `@options` tại vị trí gọi lệnh yêu cầu PowerShell **trải các phần tử của hashtable thành những tham số được đặt tên**. Đây không phải nối chuỗi dòng lệnh: các giá trị vẫn là dữ liệu PowerShell, có thể là đường dẫn chứa khoảng trắng, số, Boolean, mảng hoặc đối tượng.

Tuy nhiên, splatting chỉ là **cách cung cấp đối số**. PowerShell vẫn phải **ràng buộc tham số (parameter binding)**: quyết định đối số nào ứng với tham số nào, chuyển kiểu khi cần, kiểm tra ràng buộc và xác định *parameter set*. Nếu tên tham số không tồn tại, thiếu tham số bắt buộc hoặc các tham số xung đột, lệnh có thể báo lỗi trước khi phần thân chạy.

Bài học thuộc chương **Tham số và đối số** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Mục tiêu là giúp bạn viết script PowerShell dễ bảo trì, truyền đường dẫn và tùy chọn CLI an toàn, quan sát lỗi/mã thoát, đồng thời phân biệt với cách Bash chuyển tiếp đối số qua `"$@"`.

> **Phạm vi:** Ví dụ PowerShell dùng cú pháp cơ bản có mặt trong Windows PowerShell 5.1 và PowerShell 7+, trừ những phần nêu rõ khác biệt phiên bản. Một số lệnh FileSystem phụ thuộc hệ điều hành hoặc provider; hãy dùng đường dẫn thực tế trên máy của bạn thay cho những đường dẫn minh họa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ý nghĩa của **parameter**, **argument**, **parameter binding** và **splatting**.
- Dùng **hashtable splatting** `@options` cho tham số có tên và **array splatting** `@arguments` cho đối số vị trí.
- Phân biệt `@options` với `$options`, `@{...}` với `@(...)`, và một biến mảng với cách trải phần tử mảng.
- Hiểu những quy tắc ràng buộc tên, vị trí, kiểu dữ liệu, tham số bắt buộc, tham số switch và *parameter set*.
- Sử dụng `param(...)`, `[CmdletBinding()]`, `[Parameter(...)]`, `[ValidateSet(...)]` và `$PSBoundParameters` trong hàm.
- Chuyển tiếp tham số có chủ đích cho cmdlet/hàm khác, tránh chuyển nhầm khóa hoặc thay đổi trạng thái gọi.
- Biết giới hạn của splatting khi gọi **native executable** như `git`, `python` hay chương trình Windows.
- Chẩn đoán lỗi từ `Get-Command -Syntax`, `Get-Help`, `Trace-Command` và các thông báo binder, không dùng `Invoke-Expression` để ghép lệnh.

## 2. Bốn khái niệm cần phân biệt

### Tham số (*parameter*)

**Tham số** là một phần được **khai báo trong hợp đồng của lệnh** để nhận dữ liệu. Ví dụ cmdlet `Get-ChildItem` có tham số `-LiteralPath` và `-Recurse`. Một hàm PowerShell cũng có thể khai báo tham số riêng bằng `param(...)`.

### Đối số (*argument*)

**Đối số** là giá trị bạn **cung cấp khi gọi lệnh**:

~~~powershell
Get-ChildItem -LiteralPath 'C:\Work\My Project'
~~~

Ở đây `-LiteralPath` là tên tham số; chuỗi `'C:\Work\My Project'` là giá trị đối số được truyền vào tham số ấy.

### Ràng buộc tham số (*parameter binding*)

**Parameter binder** của PowerShell xác định cách nối các đối số với tham số đã khai báo. Nó có thể:

- Nhận diện **tên tham số**, tên viết tắt đủ rõ hoặc alias tham số.
- Gắn **đối số vị trí** vào tham số cho phép binding theo vị trí.
- Thực hiện chuyển đổi kiểu được hỗ trợ, ví dụ chuỗi số sang `[int]`.
- Xác định một **parameter set** hợp lệ khi lệnh có nhiều bộ tham số.
- Thực thi kiểm tra bắt buộc, ràng buộc validation và các quy tắc liên quan.
- Kết hợp binding từ **pipeline** với cú pháp mà lệnh hỗ trợ.

Quá trình này có thể báo lỗi; nó không đảm bảo mọi đối số đều hợp lệ chỉ vì cú pháp dòng lệnh đã được phân tích thành công.

### Splatting

**Splatting** là cú pháp đưa **một tập các đối số/giá trị đã được lưu trong một biến** vào lời gọi lệnh:

~~~powershell
Get-ChildItem @options
Join-Path @parts
~~~

Đây là thao tác của **PowerShell tại điểm gọi lệnh**, không phải cơ chế mà hệ điều hành tự hiểu ký hiệu `@`. Nếu sau cùng chương trình được gọi là một executable native, PowerShell vẫn phải biến các giá trị thành các đối số mà executable đó nhận.

## 3. Mô hình từ dữ liệu đến lời gọi hàm

~~~mermaid
flowchart TD
    A["Tập dữ liệu PowerShell: hashtable hoặc array"] --> B["Splatting tại điểm gọi lệnh"]
    B --> C["Bộ ràng buộc tham số PowerShell"]
    C --> D{"Tên / vị trí / parameter set hợp lệ?"}
    D -->|Không| E["Lỗi binding: lệnh có thể chưa chạy phần thân"]
    D -->|Có| F["Chuyển kiểu và kiểm tra validation"]
    F --> G{"Giá trị hợp lệ?"}
    G -->|Không| E
    G -->|Có| H["Hàm hoặc cmdlet nhận tham số đã gắn"]
    H --> I["Thực thi và xuất kết quả / lỗi"]
~~~

Hãy tách ba lớp:

1. **Cú pháp PowerShell:** nhận diện biểu thức, biến, hashtable, mảng và `@options`.
2. **Parameter binder:** diễn giải **tham số của cmdlet/hàm PowerShell**; có quy tắc tên, vị trí, kiểu, validation, parameter set.
3. **Chương trình được gọi:** cmdlet/hàm chạy logic, hoặc native executable nhận argv theo các quy tắc riêng của nó.

Khi lệnh không hoạt động, hãy tìm đúng lớp gây lỗi thay vì mặc định cho rằng quoting hoặc biến môi trường bị sai.

## 4. Hashtable splatting: truyền tham số theo tên

Hashtable của PowerShell sử dụng dạng `@{ key = value }`. Những khóa khi splat được dùng như **tên tham số**:

~~~powershell
$searchOptions = @{
    LiteralPath = (Get-Location).Path
    File        = $true
    Recurse     = $true
    ErrorAction = 'Stop'
}

Get-ChildItem @searchOptions
~~~

Trong ví dụ:

- `LiteralPath` nhận đường dẫn **nguyên văn**, phù hợp khi đường dẫn có ký tự wildcard như `[`, `]` hoặc `*`.
- `File = $true` yêu cầu lọc đối tượng là tệp trong FileSystem provider.
- `Recurse = $true` yêu cầu tìm đệ quy.
- `ErrorAction = 'Stop'` yêu cầu các lỗi không kết thúc (*non-terminating errors*) do cmdlet báo được chuyển thành lỗi kết thúc trong những trường hợp hỗ trợ; điều này hữu ích cho xử lý `try/catch`.

PowerShell xử lý các khóa như tên tham số. **Dấu `-` không nằm trong tên khóa**:

~~~powershell
$options = @{
    LiteralPath = '.'
    Recurse     = $true
}

Get-ChildItem @options
~~~

Không viết `'-LiteralPath' = '.'` theo thói quen lấy nguyên văn token CLI; thông thường hãy dùng khóa `LiteralPath` theo tên khai báo.

### Giá trị trong hashtable vẫn có kiểu

~~~powershell
$options = @{
    LiteralPath = (Get-Location).Path   # Chuỗi
    Recurse     = $true                # Boolean cho switch
    Depth       = 2                    # Số nguyên
}

Get-ChildItem @options
~~~

Bạn không cần tạo chuỗi chứa toàn bộ lệnh, ví dụ `'-Recurse -Depth 2'`. Bộ binder nhận từng cặp tên–giá trị và kiểm tra kiểu theo hợp đồng `Get-ChildItem`.

Một số tham số có thể không dùng chung trong một parameter set hoặc provider. Hãy xem cú pháp lệnh thực tế trước khi giả định mọi khóa đều tương thích.

## 5. `@options` không giống `$options`

Hai cách viết có ý nghĩa khác:

~~~powershell
$options = @{ LiteralPath = '.'; Recurse = $true }

Get-ChildItem @options
~~~

`@options` ở vị trí đối số là **splatting**. Còn:

~~~powershell
Write-Output $options
~~~

`$options` là một **biến chứa hashtable**, được chuyển như một giá trị trong ngữ cảnh lời gọi này. Nó **không tự biến thành hai tham số `-LiteralPath` và `-Recurse`**.

Tương tự:

| Cú pháp | Vai trò |
| --- | --- |
| `@{ Name = 'demo' }` | Tạo một **hashtable literal** |
| `$options` | Tham chiếu **giá trị biến** hashtable |
| `@options` | **Splat** nội dung biến thành đối số tại điểm gọi lệnh |
| `@('a', 'b')` | Tạo **array expression** với các phần tử |
| `$parts` | Tham chiếu giá trị mảng |
| `@parts` | **Splat** các phần tử mảng thành các đối số vị trí |

Dấu `@` không phải một toán tử “giải nén đối tượng” dùng ở mọi chỗ. Splatting hoạt động trong **ngữ cảnh gọi lệnh**. Đừng đưa `@options` vào một biểu thức tùy ý rồi kỳ vọng nó mang cùng ý nghĩa.

## 6. Array splatting: truyền đối số theo vị trí

Nếu một lệnh cho phép tham số vị trí, bạn có thể lưu những đối số vào mảng:

~~~powershell
$parts = @(
    (Get-Location).Path
    'reports'
)

Join-Path @parts
~~~

Mục tiêu tương đương về mặt tham số với:

~~~powershell
Join-Path -Path (Get-Location).Path -ChildPath 'reports'
~~~

Từng phần tử `$parts` được chuyển tại điểm gọi theo **thứ tự trong mảng**. Binder quyết định phần tử nào khớp với tham số vị trí hợp lệ của `Join-Path`.

### Thứ tự trong mảng là một phần của hợp đồng

~~~powershell
$parts = @('reports', (Get-Location).Path)
Join-Path @parts
~~~

Cách này đảo `Path` và `ChildPath`, nên kết quả có thể sai mục đích. Array splatting thường **ít tự mô tả hơn** hashtable splatting đối với cmdlet có nhiều tham số.

Vì vậy:

- Dùng **hashtable** khi có nhiều tham số có tên hoặc các switch tùy chọn.
- Dùng **array** khi có một danh sách đối số **cần giữ thứ tự**, đặc biệt khi gọi native executable.
- Khi API phức tạp hoặc có parameter set, ưu tiên **tên tham số tường minh** để tránh phụ thuộc vị trí.

### Mảng rỗng và phần tử rỗng khác nhau

~~~powershell
$noArguments = @()
$oneEmptyArgument = @('')

Write-Output $noArguments.Count
Write-Output $oneEmptyArgument.Count
~~~

Kết quả lần lượt là `0` và `1`. Khi dùng với native executable, **một phần tử là chuỗi rỗng** khác với **không có phần tử**. Khả năng chuyển chuỗi rỗng sang argv native chính xác còn tùy phiên bản PowerShell và cơ chế truyền đối số.

## 7. Tham số đặt tên, tham số vị trí và binder

Một hàm PowerShell có thể khai báo tham số rõ ràng:

~~~powershell
function Get-TaskLabel {
    param(
        [Parameter(Position = 0, Mandatory = $true)]
        [string]$Name,

        [Parameter(Position = 1)]
        [int]$Attempt = 1
    )

    "Task=$Name; Attempt=$Attempt"
}
~~~

Hai cách gọi:

~~~powershell
Get-TaskLabel -Name 'backup' -Attempt 2
Get-TaskLabel 'backup' 2
~~~

Nếu binder chọn đúng tham số, kết quả đều là:

~~~text
Task=backup; Attempt=2
~~~

Hashtable splatting:

~~~powershell
$named = @{ Name = 'backup'; Attempt = 2 }
Get-TaskLabel @named
~~~

Array splatting:

~~~powershell
$positional = @('backup', 2)
Get-TaskLabel @positional
~~~

Cả hai đều có thể thành công, nhưng ràng buộc xuất phát từ **những thông tin khác nhau**: khóa theo tên hoặc phần tử theo vị trí.

### Tên tham số viết tắt: tiện nhưng dễ gây mơ hồ

PowerShell có thể nhận các dạng viết tắt tên tham số khi **đủ để nhận diện duy nhất**. Tuy nhiên, một hàm hoặc cmdlet có thể bổ sung tham số mới trong phiên bản sau, khiến tên viết tắt trước đây trở nên mơ hồ.

Với script cần bảo trì, ưu tiên khóa splatting là **tên tham số đầy đủ**, ví dụ `LiteralPath` thay vì `Lit`, để người đọc biết chính xác ý định và hạn chế xung đột.

### Chuyển đổi kiểu không phải kiểm tra nghiệp vụ đầy đủ

~~~powershell
Get-TaskLabel -Name 'backup' -Attempt '2'
~~~

Binder có thể chuyển chuỗi `'2'` thành số nguyên vì tham số khai báo `[int]`. Nhưng chuỗi không phải số hợp lệ sẽ gây lỗi; và `-Attempt -10` vẫn là số nguyên mặc dù có thể không hợp lý trong nghiệp vụ. Cần thêm validation rõ ràng khi muốn giới hạn.

## 8. Validation: nhận đúng kiểu vẫn chưa đủ

Bạn có thể khai báo ràng buộc để binder kiểm tra dữ liệu:

~~~powershell
function Invoke-TaskPreview {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$Name,

        [ValidateRange(1, 10)]
        [int]$Attempt = 1,

        [ValidateSet('Short', 'Detailed')]
        [string]$Format = 'Short'
    )

    "Name=$Name; Attempt=$Attempt; Format=$Format"
}
~~~

Gọi thành công:

~~~powershell
$options = @{
    Name    = 'backup'
    Attempt = 3
    Format  = 'Detailed'
}

Invoke-TaskPreview @options
~~~

Những lỗi dự kiến:

~~~powershell
# Giá trị nằm ngoài phạm vi:
# Invoke-TaskPreview -Name backup -Attempt 99

# Giá trị ngoài tập cho phép:
# Invoke-TaskPreview -Name backup -Format Unknown

# Thiếu tham số bắt buộc trong môi trường không tương tác:
# Invoke-TaskPreview -Attempt 2
~~~

Tùy ngữ cảnh tương tác, PowerShell có thể **nhắc nhập tham số bắt buộc** thay vì chỉ báo lỗi tức thì. Trong CI hoặc script tự động, đừng dựa vào việc người dùng sẽ nhập bổ sung; hãy cung cấp đủ tham số và kiểm tra dữ liệu trước khi gọi.

**Splatting không bỏ qua validation.** Mọi giá trị truyền qua `@options` vẫn phải tuân theo ràng buộc của hàm/cmdlet.

## 9. Switch parameter: có mặt, không có mặt và giá trị Boolean

Một **switch parameter** có kiểu `[switch]`, thường biểu thị việc bật/tắt một hành vi:

~~~powershell
function Show-Status {
    param(
        [string]$Name = 'demo',
        [switch]$VerboseLine
    )

    if ($VerboseLine) {
        "Chi tiết: $Name"
    } else {
        "Ngắn gọn: $Name"
    }
}
~~~

Gọi trực tiếp:

~~~powershell
Show-Status -Name 'api'
Show-Status -Name 'api' -VerboseLine
Show-Status -Name 'api' -VerboseLine:$false
~~~

Dùng hashtable:

~~~powershell
$options = @{
    Name        = 'api'
    VerboseLine = $true
}

Show-Status @options

$options.VerboseLine = $false
Show-Status @options
~~~

Khi splat, giá trị Boolean gắn với khóa switch cho phép thể hiện bật/tắt có chủ đích. Đừng coi `$false` là chuỗi `'false'` hoặc tự ghép token `'-VerboseLine'` vào một chuỗi lệnh.

### Bẫy khi nhận cấu hình chuỗi từ environment

~~~powershell
$env:ENABLE_DETAILS = 'false'
~~~

Giá trị môi trường là **chuỗi**. Trong PowerShell, một chuỗi không rỗng có thể chuyển thành Boolean true trong những ngữ cảnh thông thường. Vì vậy **không nên** dùng cách ép kiểu mơ hồ như `[bool]$env:ENABLE_DETAILS` để diễn giải cấu hình text:

~~~powershell
# Không khuyến nghị với text "false":
# $enabled = [bool]$env:ENABLE_DETAILS
~~~

Hãy kiểm tra hoặc parse theo hợp đồng cho phép:

~~~powershell
$enabled = $false

if (-not [string]::IsNullOrEmpty($env:ENABLE_DETAILS)) {
    $enabled = [System.Boolean]::Parse($env:ENABLE_DETAILS)
}

$options = @{ Name = 'api'; VerboseLine = $enabled }
Show-Status @options
~~~

`Boolean.Parse` chỉ nhận những dạng hợp lệ theo quy tắc .NET và có thể báo lỗi cho dữ liệu không hợp lệ. Nếu ứng dụng muốn chấp nhận `1/0`, `yes/no` hay một tập từ khác, hãy triển khai quy tắc chuyển đổi riêng và kiểm tra lỗi.

## 10. Parameter sets: không phải khóa nào cũng dùng cùng nhau được

Một số lệnh có nhiều **bộ tham số (parameter sets)**. Mỗi lần gọi phải phù hợp với **một bộ hợp lệ**; không thể tùy ý ghép tất cả các tùy chọn đã biết.

Ví dụ tự chứa:

~~~powershell
function Show-Source {
    [CmdletBinding(DefaultParameterSetName = 'ByPath')]
    param(
        [Parameter(Mandatory = $true, ParameterSetName = 'ByPath')]
        [string]$LiteralPath,

        [Parameter(Mandatory = $true, ParameterSetName = 'ByName')]
        [string]$Name,

        [ValidateSet('Short', 'Detailed')]
        [string]$Format = 'Short'
    )

    "Set=$($PSCmdlet.ParameterSetName); Format=$Format"
}
~~~

Gọi theo một bộ:

~~~powershell
$byPath = @{
    LiteralPath = (Get-Location).Path
    Format      = 'Detailed'
}
Show-Source @byPath

$byName = @{
    Name   = 'daily-report'
    Format = 'Short'
}
Show-Source @byName
~~~

Không hợp lệ:

~~~powershell
# Hai khóa buộc hai parameter sets loại trừ nhau:
# Show-Source -LiteralPath . -Name 'daily-report'
~~~

Vì `LiteralPath` chỉ có trong bộ `ByPath` còn `Name` chỉ có trong bộ `ByName`, hai khóa không thể đồng thời ràng buộc vào một bộ tham số duy nhất trong ví dụ này.

Khi dùng splatting động, **lọc các khóa theo bộ đã chọn**, thay vì đưa tất cả biến cấu hình vào một hashtable lớn rồi hy vọng PowerShell tự chọn được bộ hợp lệ.

## 11. `$PSBoundParameters`: biết người gọi thực sự đã truyền gì

Trong **hàm hoặc script advanced** của PowerShell, biến tự động `$PSBoundParameters` chứa ánh xạ **các tham số đã được ràng buộc bởi lời gọi**, cùng giá trị của chúng.

~~~powershell
function Show-Binding {
    [CmdletBinding()]
    param(
        [string]$Name = 'default-name',
        [int]$Count = 1
    )

    "Name=$Name; Count=$Count"
    "Bound keys: $($PSBoundParameters.Keys -join ', ')"
}

Show-Binding -Name 'api'
~~~

Kết quả dự kiến về ý nghĩa:

~~~text
Name=api; Count=1
Bound keys: Name
~~~

Dù tham số `Count` có giá trị mặc định `1`, nó **thông thường không có mặt trong `$PSBoundParameters`** nếu người gọi không truyền `-Count`. Điều này rất hữu ích khi bạn cần phân biệt **người gọi đã đặt tham số** với **giá trị có sẵn do mặc định**.

Nếu gọi:

~~~powershell
Show-Binding -Name 'api' -Count 1
~~~

thì cả `Name` và `Count` đã được truyền rõ ràng, dù `Count` có cùng giá trị với mặc định.

### Dùng để chuyển tiếp tham số

Giả sử hai hàm chia sẻ cùng tên tham số:

~~~powershell
function Write-TaskSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [int]$Count = 1
    )

    "Summary: $Name x $Count"
}

function Invoke-TaskSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [int]$Count = 1
    )

    Write-TaskSummary @PSBoundParameters
}

Invoke-TaskSummary -Name 'backup' -Count 2
~~~

Khi `Invoke-TaskSummary` được gọi, `@PSBoundParameters` chuyển tiếp các tham số mà người gọi đã ràng buộc tới `Write-TaskSummary`. Hàm nhận vẫn dùng parameter binding riêng để xác định giá trị hợp lệ.

**Không coi đây là phép chuyển tiếp an toàn cho mọi cặp hàm.** Nếu hàm ngoài có tham số mà hàm trong không nhận, splatting nguyên `$PSBoundParameters` có thể gây lỗi binding hoặc thay đổi hành vi.

## 12. Lọc và thay đổi bộ tham số trước khi chuyển tiếp

Ví dụ hàm ngoài có một tùy chọn chỉ dành cho nó là `-PreviewOnly`, trong khi cmdlet bên trong không có tham số đó:

~~~powershell
function Invoke-Report {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [int]$Count = 1,

        [switch]$PreviewOnly
    )

    $forward = @{}

    foreach ($key in $PSBoundParameters.Keys) {
        if ($key -ne 'PreviewOnly') {
            $forward[$key] = $PSBoundParameters[$key]
        }
    }

    if ($PreviewOnly) {
        "Preview for $Name"
    } else {
        Write-TaskSummary @forward
    }
}
~~~

Ví dụ giả định `Write-TaskSummary` đã được khai báo ở mục trước.

Các bước:

1. Tạo hashtable `$forward` riêng.
2. Chỉ copy khóa mà hàm đích có khả năng nhận.
3. Không sửa trực tiếp `$PSBoundParameters` nếu không có lý do và hợp đồng rõ ràng.
4. Splat `@forward` cho hàm đích sau khi đã lọc.

Nếu hàm bên ngoài có nhiều tham số khác, cần **allowlist** tên tham số được chuyển tiếp thay vì chỉ loại một tên. Cách này đặc biệt quan trọng trong wrapper có nhiều đường thực thi, nơi các common parameters hoặc cấu hình từ người dùng có thể xuất hiện.

### Tránh xung đột tham số được truyền hai lần

Không nên vừa splat một hashtable chứa `Name`, vừa truyền thêm `-Name` trực tiếp, vì hành vi xử lý khóa trùng có thể phụ thuộc phiên bản và cách lời gọi được phân tích.

Thay vì viết:

~~~powershell
# Dễ mơ hồ khi options đã có khóa Name:
# Invoke-TaskSummary @options -Name 'new-name'
~~~

hãy tạo một bộ tham số cuối cùng rõ ràng:

~~~powershell
$options = @{
    Name  = 'old-name'
    Count = 2
}

$options.Name = 'new-name'
Invoke-TaskSummary @options
~~~

Đây là cách dễ hiểu hơn khi cần xác định **giá trị nào thực sự được truyền**.

## 13. Pipeline binding: ràng buộc theo giá trị và theo tên thuộc tính

PowerShell có khả năng chuyển **đối tượng qua pipeline**. Với những tham số được khai báo hỗ trợ pipeline, binder có thể gắn dữ liệu theo hai cơ chế chính:

- **ByValue**: thử gắn chính giá trị object vào tham số chấp nhận đầu vào từ pipeline.
- **ByPropertyName**: xem tên thuộc tính của object và gắn giá trị thuộc tính tương ứng vào tham số đã khai báo cho phép nhận qua tên thuộc tính.

Đây là một cơ chế khác với splatting: **pipeline cung cấp dữ liệu từ lệnh trước**, còn splatting cung cấp **một tập tham số/đối số ở nơi gọi lệnh**.

Ví dụ pipeline theo tên thuộc tính:

~~~powershell
function Show-TaskName {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string]$Name
    )

    process {
        "Task: $Name"
    }
}

[pscustomobject]@{ Name = 'backup' } | Show-TaskName
~~~

Kết quả:

~~~text
Task: backup
~~~

PowerShell nhìn thuộc tính `Name` của object trong pipeline và gắn nó với tham số `Name` được đánh dấu `ValueFromPipelineByPropertyName`.

Một ví dụ **ByValue**:

~~~powershell
function Show-InputWord {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [string]$Word
    )

    process {
        "Word: $Word"
    }
}

'alpha', 'beta' | Show-InputWord
~~~

Tham số `Word` nhận từng chuỗi được đưa qua pipeline và đoạn `process` chạy cho từng phần tử.

**Không đồng nhất pipeline với argv.** Một pipeline PowerShell giữa cmdlet thường truyền đối tượng .NET; còn các chương trình native có cơ chế nhận stdin và argv của riêng chúng. Những chi tiết của pipeline binding, chuyển kiểu, lựa chọn tham số và thứ tự ưu tiên phụ thuộc metadata của từng cmdlet/hàm.

## 14. Splatting với native executable: giữ ranh giới argv

Khi gọi chương trình ngoài như Git, không có parameter binder của PowerShell để kiểm tra `-C`, `status` hay `--short` theo metadata cmdlet. Các token này là **đối số của Git**.

Có thể dùng **array splatting**:

~~~powershell
$repo = 'C:\Work\My Project'

$gitArgs = @(
    '-C'
    $repo
    'status'
    '--short'
)

& git @gitArgs
~~~

Ở đây:

- `&` là *call operator* của PowerShell; nó thực thi chương trình hoặc tên lệnh đã xác định.
- `@gitArgs` trải các phần tử theo thứ tự thành các đối số tại điểm gọi.
- `$repo` là một phần tử chứa toàn bộ đường dẫn, **không cần tự thêm dấu nháy vào trong giá trị biến**.
- Git tự phân tích `-C`, `status` và `--short` theo hợp đồng của nó, không theo bảng tham số PowerShell.

**Lưu ý phiên bản:** PowerShell 7.3 trở lên có cơ chế truyền đối số native mới hơn, với cấu hình `$PSNativeCommandArgumentPassing`; Windows PowerShell 5.1 và các cấu hình legacy có những giới hạn khác nhau khi truyền dấu nháy nhúng hoặc **đối số rỗng**. Với công cụ CLI thực tế, hãy kiểm chứng bằng một chương trình in argv và kiểm tra phiên bản đang chạy thay vì tuyên bố mọi chuỗi đều truyền giống hệt trên mọi môi trường.

### Không tạo một chuỗi lệnh rồi cố chạy lại

Sai hướng:

~~~powershell
# Tránh xây nguyên một dòng lệnh từ dữ liệu:
# $commandText = 'git -C "' + $repo + '" status --short'
# Invoke-Expression $commandText
~~~

`Invoke-Expression` yêu cầu PowerShell **phân tích chuỗi như mã lệnh**, có thể biến dữ liệu không tin cậy thành câu lệnh hoặc toán tử shell. Nếu có các đối số động, hãy giữ **tên executable** và **các đối số** trong cấu trúc dữ liệu tách biệt, rồi gọi bằng `&` và mảng.

### Chỉ chọn executable đáng tin cậy

~~~powershell
$gitCommand = Get-Command git -CommandType Application -ErrorAction Stop
& $gitCommand.Source @gitArgs
~~~

Đoạn này có ích khi muốn kiểm tra Git là một **ứng dụng** trong môi trường hiện tại thay vì alias/function cùng tên. Vẫn cần kiểm tra **đường dẫn và nguồn gốc** công cụ được chọn khi công việc đòi hỏi tin cậy cao.

## 15. Theo dõi lỗi và exit status sau khi dùng splatting

Splatting **không làm thay đổi bản chất** của lỗi trong PowerShell:

- Lỗi **parameter binding** có thể ngăn hàm/cmdlet thực thi.
- Lỗi **runtime** của cmdlet có thể là terminating hoặc non-terminating.
- Chương trình **native** có exit code riêng; cần đọc `$LASTEXITCODE` theo ngữ cảnh.
- `$?` trong PowerShell là trạng thái thành công dạng Boolean, không phải exit code số của Bash.

Ví dụ gọi cmdlet với xử lý lỗi:

~~~powershell
$options = @{
    LiteralPath = (Get-Location).Path
    File        = $true
    ErrorAction = 'Stop'
}

try {
    $files = Get-ChildItem @options
    "Count: $(@($files).Count)"
}
catch {
    Write-Error "Không thể liệt kê tệp: $($_.Exception.Message)"
}
~~~

Với `ErrorAction = 'Stop'`, nhiều lỗi non-terminating của `Get-ChildItem` trở thành terminating để `catch` nhận. Nhưng tham số này **không áp dụng** như một cơ chế đổi mọi exit code khác 0 của native executable thành exception trong mọi phiên bản PowerShell.

Ví dụ native:

~~~powershell
& git @gitArgs

$gitExitCode = $LASTEXITCODE
if ($gitExitCode -ne 0) {
    throw "Git thất bại với exit code $gitExitCode"
}
~~~

Không chen thêm lệnh native khác trước khi đọc `$LASTEXITCODE`, bởi biến này có thể được cập nhật khi chạy native command tiếp theo.

### PowerShell và Bash có quy ước khác nhau

| Ngữ cảnh | Bash | PowerShell |
| --- | --- | --- |
| Kiểm tra exit code lệnh vừa chạy | `$?` là mã trạng thái số | `$?` là Boolean thành công/thất bại |
| Exit code native | `$?` ngay sau lệnh | `$LASTEXITCODE` |
| Ràng buộc tham số cmdlet | Không phải cơ chế mặc định của Bash | Binder hiểu metadata tên/vị trí/kiểu/validation |
| Chuyển tiếp nhiều đối số | `"$@"` hoặc `"${array[@]}"` | Array splatting `@args` |
| Chuyển tiếp tùy chọn đặt tên | Tùy CLI, thường tự xây argv | Hashtable splatting `@options` cho cmdlet/function |

## 16. Khác biệt với Bash: argv không có parameter binder PowerShell

Trong Bash, bạn có thể giữ danh sách đối số trong mảng:

~~~bash
repo='/home/lan/My Project'
args=(-C "$repo" status --short)

git "${args[@]}"
~~~

`"${args[@]}"` bảo toàn từng phần tử argv. Đây là thao tác **mở rộng mảng của Bash**; Bash **không** có một cơ chế giống PowerShell trong đó hashtable tự được binder hiểu thành các tham số `-Name value` của cmdlet.

Trong PowerShell:

~~~powershell
$gitArgs = @('-C', '/home/lan/My Project', 'status', '--short')
& git @gitArgs
~~~

Hai ví dụ nhằm đạt cùng mục tiêu: **giữ ranh giới đối số**. Nhưng ngôn ngữ, ký hiệu và cơ chế quoting khác nhau.

**Không nhầm hashtable splatting với biến môi trường.** Trong PowerShell, `$options = @{ ... }` là một hashtable trong bộ nhớ PowerShell. Nó không tự xuất thành môi trường của tiến trình con. Cấu hình môi trường của chương trình native vẫn dùng `$env:NAME` hoặc API tạo tiến trình tương ứng.

## 17. Xây dựng công cụ PowerShell có tham số rõ ràng

Một ví dụ tổng hợp:

~~~powershell
function Find-ProjectLog {
    [CmdletBinding(DefaultParameterSetName = 'ByRoot')]
    param(
        [Parameter(Mandatory = $true, ParameterSetName = 'ByRoot')]
        [ValidateNotNullOrEmpty()]
        [string]$Root,

        [Parameter(Mandatory = $true, ParameterSetName = 'ByFile')]
        [ValidateNotNullOrEmpty()]
        [string]$LiteralFile,

        [ValidateSet('Info', 'Warn', 'Error')]
        [string]$Level = 'Error',

        [switch]$Recurse
    )

    $fileCandidates = @()

    if ($PSCmdlet.ParameterSetName -eq 'ByRoot') {
        if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
            throw "Thư mục gốc không tồn tại: $Root"
        }

        $getOptions = @{
            LiteralPath = $Root
            Filter      = '*.log'
            File        = $true
            Recurse     = [bool]$Recurse
            ErrorAction = 'Stop'
        }

        $fileCandidates = @(Get-ChildItem @getOptions)
    }
    else {
        if (-not (Test-Path -LiteralPath $LiteralFile -PathType Leaf)) {
            throw "Tệp không tồn tại: $LiteralFile"
        }

        $fileCandidates = @(Get-Item -LiteralPath $LiteralFile -ErrorAction Stop)
    }

    foreach ($file in $fileCandidates) {
        Select-String -LiteralPath $file.FullName -Pattern $Level -SimpleMatch |
            ForEach-Object {
                [pscustomobject]@{
                    File       = $file.FullName
                    LineNumber = $_.LineNumber
                    Text       = $_.Line
                }
            }
    }
}
~~~

Cách gọi với hashtable:

~~~powershell
$search = @{
    Root    = (Get-Location).Path
    Level   = 'Error'
    Recurse = $true
}

Find-ProjectLog @search
~~~

Hoặc với tham số thuộc *parameter set* khác:

~~~powershell
$fileSearch = @{
    LiteralFile = './app.log'
    Level       = 'Warn'
}

# Chỉ chạy khi ./app.log thực sự tồn tại.
# Find-ProjectLog @fileSearch
~~~

Cấu trúc trên minh họa:

1. Hai parameter sets `ByRoot` và `ByFile`.
2. Validation cho đường dẫn và `Level`.
3. Splatting để gọi `Get-ChildItem`.
4. Dùng `-LiteralPath` để tránh tình huống wildcard trong tên file bị diễn giải ngoài ý muốn.
5. Các đối tượng kết quả có thuộc tính `File`, `LineNumber` và `Text`, thuận tiện cho PowerShell pipeline.
6. `ErrorAction='Stop'` để các lỗi liên quan việc liệt kê tệp dễ được xử lý bởi caller.

Ví dụ này **không phải chương trình phân tích log đầy đủ**; `-SimpleMatch` tìm chuỗi `Info/Warn/Error` theo cách so khớp text, không phân tích schema định dạng log. Nếu ứng dụng dùng JSON log hoặc log đa dòng, cần parser phù hợp.

## 18. Debug parameter binding và kiểm tra hợp đồng lệnh

Khi một lệnh báo lỗi như “A parameter cannot be found”, “Cannot bind parameter”, “Parameter set cannot be resolved” hoặc “Missing an argument”, hãy bắt đầu bằng **metadata của chính lệnh**:

~~~powershell
Get-Command Get-ChildItem -Syntax
Get-Help Get-ChildItem -Parameter LiteralPath
Get-Help Get-ChildItem -Examples
~~~

Một số thông tin trợ giúp chi tiết cần tải/cập nhật bộ help phù hợp với môi trường; tuy vậy `Get-Command -Syntax` thường cho cấu trúc tham số có sẵn từ command metadata.

### Quan sát binding bằng `Trace-Command`

PowerShell hỗ trợ công cụ tracing nâng cao để quan sát parameter binding:

~~~powershell
Trace-Command -Name ParameterBinding -PSHost -Expression {
    Get-ChildItem -LiteralPath (Get-Location).Path -File
}
~~~

Trace có thể rất nhiều dòng và có thể chứa **dữ liệu nhạy cảm trong tham số**, nên chỉ bật trong môi trường thử nghiệm thích hợp. Nó hữu ích khi cần biết binder chọn tham số, chuyển kiểu hoặc xử lý input từ pipeline như thế nào.

### In hashtable trước khi splat

~~~powershell
$options = @{
    LiteralPath = (Get-Location).Path
    Recurse     = $true
}

$options.GetEnumerator() |
    Sort-Object Key |
    ForEach-Object { '{0} = {1}' -f $_.Key, $_.Value }
~~~

Cách này giúp nhìn ra khóa viết sai hoặc giá trị không mong đợi trước khi thực thi. **Không in toàn bộ hashtable** nếu nó chứa token, mật khẩu hoặc dữ liệu bí mật.

### Xác nhận tên tham số ở runtime

~~~powershell
(Get-Command Get-ChildItem).Parameters.Keys |
    Sort-Object
~~~

Danh sách cho biết các tham số mà command discovery công bố. Với hàm/cmdlet có dynamic parameters, bộ tham số còn có thể phụ thuộc ngữ cảnh và đối số; hãy tra cứu tài liệu lệnh khi cần.

## 19. Sai lầm phổ biến

| Sai lầm | Vì sao xảy ra? | Cách xử lý |
| --- | --- | --- |
| Viết `Get-ChildItem $options` thay vì `@options` | Hashtable được truyền như một **giá trị**, không trải thành tham số | Dùng `Get-ChildItem @options` |
| Viết khóa `'-LiteralPath'` theo thói quen token CLI | Hashtable splatting dùng **tên tham số**, không cần dấu `-` | Dùng `LiteralPath = '...'` |
| Dùng array splatting nhưng đảo thứ tự | Đối số vị trí phụ thuộc thứ tự | Dùng hashtable theo tên cho cmdlet phức tạp |
| Đưa tham số không tồn tại vào hashtable | Binder không tìm thấy tên hợp lệ | `Get-Command -Syntax`, sửa khóa |
| Kết hợp tham số từ hai parameter sets | Không có một bộ hợp lệ chứa tất cả | Chọn một parameter set và lọc hashtable |
| Dùng chuỗi `'false'` làm giá trị switch | Chuỗi không rỗng không tương đương Boolean false | Parse và lưu `$false` kiểu Boolean |
| Chuyển tiếp mọi `$PSBoundParameters` | Hàm đích có thể không nhận một số khóa | Tạo hashtable mới với **allowlist** |
| Trùng khóa splat và tham số trực tiếp | Có thể mơ hồ hoặc phụ thuộc phiên bản | Xây bộ tham số cuối cùng trước khi gọi |
| Dùng `Invoke-Expression` để ghép lệnh | Phân tích lại dữ liệu thành mã PowerShell | Dùng `&` + mảng argv hoặc hashtable splatting |
| Giả định native CLI có PowerShell parameter sets | Native executable tự phân tích argv | Kiểm tra tài liệu CLI và exit code |
| Lấy `$?` như mã thoát số Bash | Trong PowerShell `$?` là Boolean | Đọc `$LASTEXITCODE` với native command |
| Bật trace rồi ghi log secrets | Trace có thể lộ giá trị tham số | Chỉ trace dữ liệu không nhạy cảm |

## 20. Bài tập thực hành có đáp án

### Bài 1 — Viết lại lệnh bằng hashtable

Lệnh ban đầu:

~~~powershell
Get-ChildItem -LiteralPath '.' -Recurse -File
~~~

**Yêu cầu:** Dùng hashtable splatting.

**Đáp án:**

~~~powershell
$params = @{
    LiteralPath = '.'
    Recurse     = $true
    File        = $true
}

Get-ChildItem @params
~~~

Không cần thêm dấu `-` vào các khóa của hashtable.

### Bài 2 — Chọn array splatting đúng thứ tự

Cho:

~~~powershell
$parts = @((Get-Location).Path, 'logs')
~~~

**Câu hỏi:** `Join-Path @parts` sẽ cố gắn phần tử đầu tiên và thứ hai vào tham số nào?

**Đáp án:** `Path` và `ChildPath` theo vị trí mà `Join-Path` định nghĩa. Kết quả là đường dẫn `logs` bên dưới thư mục hiện tại, không phải theo thứ tự ngược.

### Bài 3 — Truyền switch tắt

Cho hàm:

~~~powershell
function Show-Toggle {
    param([switch]$Enabled)
    "Enabled=$([bool]$Enabled)"
}
~~~

**Yêu cầu:** Gọi hàm bằng splatting sao cho `Enabled` là false.

**Đáp án:**

~~~powershell
$opts = @{ Enabled = $false }
Show-Toggle @opts
~~~

`$false` là Boolean; không truyền chuỗi `'false'` với hy vọng binder tự hiểu nó mang nghĩa tắt.

### Bài 4 — `$PSBoundParameters` có bao gồm default không?

~~~powershell
function Show-Input {
    [CmdletBinding()]
    param(
        [string]$Name = 'default',
        [int]$Count = 1
    )
    $PSBoundParameters.Keys -join ','
}

Show-Input -Name 'demo'
~~~

**Đáp án:** Bộ khóa thông thường có `Name`, **không có `Count`**, dù biến `$Count` trong hàm mang giá trị mặc định `1`. Nếu người gọi truyền `-Count 1` thì `Count` xuất hiện trong `$PSBoundParameters`.

### Bài 5 — Xung đột parameter set

Hàm `Show-Source` ở mục 10 có `-LiteralPath` thuộc bộ `ByPath` và `-Name` thuộc bộ `ByName`.

**Câu hỏi:** Vì sao hashtable sau thất bại?

~~~powershell
$opts = @{
    LiteralPath = '.'
    Name        = 'daily-report'
}

# Show-Source @opts
~~~

**Đáp án:** Hai khóa chọn **hai parameter sets loại trừ nhau**. Hãy loại khóa không thuộc bộ cần gọi hoặc xây hai hashtable riêng.

### Bài 6 — Native CLI chứa dấu cách

Bạn có repo ở `C:\Work\My Project` và muốn gọi Git status.

**Đáp án:**

~~~powershell
$repo = 'C:\Work\My Project'
$argsForGit = @('-C', $repo, 'status', '--short')
& git @argsForGit

if ($LASTEXITCODE -ne 0) {
    throw "Git thất bại: $LASTEXITCODE"
}
~~~

Giá trị `$repo` là **một phần tử** trong mảng; không tự nhúng dấu nháy vào nội dung biến.

### Bài 7 — Đoạn lệnh nào thực sự splat?

~~~powershell
$opts = @{ Path = '.' }

Write-Output $opts
Get-ChildItem @opts
~~~

**Đáp án:** Chỉ lời gọi `Get-ChildItem @opts` dùng splatting. `Write-Output $opts` chuyển hashtable dưới dạng giá trị đầu vào cho `Write-Output`, không biến `Path` thành tham số của cmdlet ấy.

### Bài 8 — Xác định lỗi trước khi đổi mã nguồn

Khi gọi `Get-ChildItem @params`, PowerShell báo một khóa trong hashtable không phải tham số hợp lệ.

**Đáp án:** Dùng `Get-Command Get-ChildItem -Syntax` để xem metadata tham số, kiểm tra `$params.Keys` và giá trị từng khóa, rồi sửa tên hoặc lọc tham số. Không dùng `Invoke-Expression` như một giải pháp thay thế binder.

## 21. Checklist trước khi đưa vào automation

1. **Xác định loại lệnh:** cmdlet/function PowerShell hay executable native.
2. **Đọc hợp đồng:** tên tham số, tham số bắt buộc, kiểu dữ liệu, vị trí, parameter sets và validation.
3. **Chọn kiểu splatting:** hashtable cho named parameters, array cho positional argv.
4. **Giữ giá trị đúng kiểu:** Boolean thật cho switch; số cho tham số số; không tự tạo chuỗi lệnh.
5. **Kiểm tra đường dẫn:** ưu tiên `-LiteralPath` nếu phải giữ tên tệp chứa wildcard thành literal.
6. **Giới hạn chuyển tiếp:** chỉ đưa khóa hàm đích hiểu; không tùy tiện truyền nguyên mọi `$PSBoundParameters`.
7. **Kiểm soát lỗi:** phân biệt binding error, terminating/non-terminating error và native exit status.
8. **Kiểm tra phiên bản:** đặc biệt khi native executable nhận dấu nháy, chuỗi rỗng hoặc đối số có ký tự đặc biệt.
9. **Tránh lộ secrets:** đừng in nguyên hashtable/tracing khi tham số chứa thông tin nhạy cảm.
10. **Thử bằng dữ liệu nhỏ:** xác nhận số lượng, thứ tự đối số và đầu ra trước khi dùng trên CI hoặc production.

## 22. Ghi nhớ

**Splatting** giúp bạn truyền các đối số đã được tổ chức thành **hashtable** hoặc **array** thay vì ghép lại một dòng lệnh. `@options` thường biểu diễn **tham số có tên** cho cmdlet/function; `@args` biểu diễn các **đối số theo thứ tự**. Cú pháp này không bỏ qua **parameter binding**: PowerShell vẫn kiểm tra tên, vị trí, kiểu, validation, switch và parameter sets.

Trong hàm advanced, `$PSBoundParameters` hữu ích để biết **tham số nào thật sự được caller truyền** và chuyển tiếp có chọn lọc. Khi gọi native executable, hãy dùng **mảng đối số tách biệt** và kiểm tra `$LASTEXITCODE`, vì native CLI có parser của riêng nó và cách chuyển argv có thể phụ thuộc phiên bản PowerShell.

So với Bash `"$@"`, PowerShell splatting cung cấp thêm khả năng ràng buộc **named parameters** với metadata của cmdlet/function. Hiểu rõ ranh giới giữa **dữ liệu**, **cú pháp gọi lệnh** và **bộ binder** là nền tảng để viết script PowerShell dễ đọc, ít lỗi quoting, dễ kiểm tra và an toàn hơn.
