# Phạm vi biến của PowerShell và phạm vi môi trường

## 1. Vì sao hai biến cùng tên lại có thể hành xử khác nhau?

Trong PowerShell, hãy thử một ví dụ nhỏ:

~~~powershell
$ProjectMode = 'development'
$env:PROJECT_MODE = 'development'

& {
    $ProjectMode = 'test'
    $env:PROJECT_MODE = 'test'
    Write-Output "Bên trong: variable=$ProjectMode; environment=$env:PROJECT_MODE"
}

Write-Output "Bên ngoài: variable=$ProjectMode; environment=$env:PROJECT_MODE"
Remove-Item Env:PROJECT_MODE -ErrorAction SilentlyContinue
~~~

Nếu chạy trong một phiên PowerShell thử nghiệm, kết quả thông thường là:

~~~text
Bên trong: variable=test; environment=test
Bên ngoài: variable=development; environment=test
~~~

Điểm khác biệt không nằm ở tên <code>ProjectMode</code> và <code>PROJECT_MODE</code> mà ở **hai cơ chế khác nhau**:

- <code>$ProjectMode</code> là **biến PowerShell** chịu quy tắc *scope* của PowerShell. Script block được gọi bằng <code>&</code> có thể chạy trong **scope con**; phép gán không có scope modifier trong ví dụ tạo/đổi biến trong scope đó, không sửa giá trị của biến parent.
- <code>$env:PROJECT_MODE</code> là **biến môi trường của process** được truy cập qua provider <code>Env:</code>. Scope con vẫn đang thực thi trong **cùng process PowerShell**, nên phép gán này tác động tới environment của process; sau khi script block trả về, giá trị vẫn là <code>test</code>.

**Lưu ý:** ví dụ cuối dùng <code>Remove-Item</code> để dọn biến môi trường bài tập. Chỉ chạy trong session thử nghiệm khi biến đó chưa được sử dụng; nếu biến đã tồn tại từ trước, phải lưu và khôi phục giá trị ban đầu.

Bài học thuộc chương **PowerShell** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành script, điều khiển tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa **an toàn, dễ kiểm tra**. Chủ đề trực tiếp của bài là **phạm vi biến của PowerShell và phạm vi môi trường** — hai tầng cần phân biệt khi viết function, script, module, CI và chạy native programs.

**Sau bài học, bạn có thể:**

1. Phân biệt biến PowerShell, biến môi trường và thiết lập User/Machine trên Windows.
2. Giải thích <code>Local</code>, <code>Script</code>, <code>Global</code>, <code>Private</code>, scope cha–con và cách tra cứu tên biến.
3. Hiểu khác biệt giữa gọi script bằng <code>&</code> và nạp trong scope hiện tại bằng **dot-sourcing**.
4. Dùng <code>Get-Variable</code>, <code>Set-Variable</code>, <code>Get-ChildItem Env:</code> để quan sát đúng tầng.
5. Kiểm soát cách environment đi sang child process, job, runspace và remote session.
6. Tránh nhầm <code>$using:</code> với biến global, tránh sửa PATH/secret ở phạm vi sai.
7. Thiết kế script/module có trạng thái rõ ràng, có cleanup, chạy ổn định trên Windows PowerShell và PowerShell 7+.

## 2. Bốn câu hỏi phải hỏi trước khi nói “biến này có phạm vi nào?”

Một tên giống nhau có thể xuất hiện trong nhiều nơi. Khi gặp lỗi không nhìn thấy biến, hãy hỏi:

1. **Nó là biến gì?** Biến PowerShell <code>$name</code>, biến môi trường <code>$env:NAME</code>, tham số function, item của một provider, hay giá trị trong file cấu hình?
2. **Nó nằm trong process/runspace nào?** PowerShell hiện tại, child <code>pwsh</code>, <code>powershell.exe</code>, background job, runspace khác hay máy remote?
3. **Nó nằm trong scope PowerShell nào?** Local, Script, Global, module hoặc scope được chỉ rõ bằng số?
4. **Nó tồn tại tới khi nào?** Chỉ trong lời gọi function, tới cuối script, tới khi PowerShell process kết thúc, hay được lưu bền vững tại User/Machine?

| Cú pháp/khái niệm | Tầng quản lý | Vòng đời thông thường | Có tự đi sang native child? |
| --- | --- | --- | --- |
| <code>$x</code> | Biến PowerShell trong scope/session state | Theo scope và phiên thực thi | **Không** |
| <code>$script:x</code> | Biến thuộc script scope thích hợp | Theo script/module/session state | **Không** |
| <code>$global:x</code> | Biến thuộc global scope của session state hiện hành | Thường tới cuối phiên PowerShell | **Không** |
| <code>$private:x</code> | Biến PowerShell giới hạn truy cập từ scope con | Theo scope sở hữu | **Không** |
| <code>$env:X</code> | Environment của **process** | Tới khi process sửa/xóa hoặc kết thúc | **Thường có**, khi child kế thừa environment |
| User/Machine environment | Cấu hình môi trường **bền vững trên Windows** | Qua nhiều lần tạo process/đăng nhập | Không trực tiếp; phụ thuộc launcher tạo environment mới |
| <code>$using:x</code> | Cú pháp tham chiếu/chuyển giá trị từ ngữ cảnh gọi sang ngữ cảnh khác được hỗ trợ | Theo hoạt động remoting/job/parallel | **Không phải** biến môi trường |

**Quy tắc nhớ nhanh:** <code>$global:x</code> **không đồng nghĩa** <code>$env:X</code>. Global là một phạm vi trong PowerShell, còn environment là một tập giá trị riêng của process, được OS/launcher dùng khi tạo process con.

## 3. Mô hình scope của PowerShell

PowerShell có khái niệm **scope** để quyết định nơi lệnh nhìn thấy và sửa các biến, function, alias hoặc những thành phần session state. Khi tạo một scope con, PowerShell có thể **tìm lên scope cha** để đọc biến nếu tên chưa được định nghĩa ở scope hiện tại; tuy nhiên, phép **gán không có scope modifier** thường không sửa trực tiếp biến ở parent mà tạo/đổi biến trong scope hiện tại.

~~~mermaid
flowchart TD
    G["Global scope: $setting = global"] --> S["Script scope: $setting = script"]
    S --> F["Function/child scope: không khai báo $setting"]
    F --> R["Đọc $setting: tra lên scope cha"]
    F --> W["Gán $setting = local: làm trong scope hiện tại"]
    G --> E["Environment process: $env:SETTING"]
    E --> C["Child native process nếu kế thừa"]
~~~

Sơ đồ đơn giản hóa để minh họa **scope lookup**. Trong một phiên tương tác, script được gọi từ function, module có session state riêng hoặc script block dot-sourced có thể khiến cây scope thực tế khác; đừng coi đây là một **cây cố định** cho mọi trường hợp.

### 3.1. Các scope thường gặp

| Scope | Cách tham chiếu | Ý nghĩa |
| --- | --- | --- |
| Local | <code>$local:x</code>, thông thường <code>$x</code> khi gán | Scope đang thực thi |
| Script | <code>$script:x</code> | Scope ở tầng script/module đang hoạt động theo ngữ nghĩa PowerShell |
| Global | <code>$global:x</code> | Scope ở tầng cao nhất của session state thích hợp |
| Private | <code>$private:x</code> hoặc tùy chọn <code>Private</code> | Item chỉ truy cập được trong scope định nghĩa, không tự lộ cho scope con |
| Scope bằng số | <code>Get-Variable -Scope 0</code>, <code>-Scope 1</code> | Số 0 là current, 1 là parent, 2 là grandparent, v.v. khi tồn tại |

**Scope không phải môi trường của OS.** Một function tạo scope con vẫn có thể chạy trong cùng process và sửa <code>$env:NAME</code> của process hiện tại.

### 3.2. Đọc được từ cha không có nghĩa đang giữ cùng một biến có thể gán từ con

~~~powershell
$Color = 'blue'

& {
    Write-Output "Đọc từ con trước gán: $Color"
    $Color = 'red'
    Write-Output "Đọc từ con sau gán: $Color"
}

Write-Output "Ở scope gọi: $Color"
~~~

Thường cho:

~~~text
Đọc từ con trước gán: blue
Đọc từ con sau gán: red
Ở scope gọi: blue
~~~

PowerShell thực hiện *scope lookup* khi đọc; việc gán biến không định danh scope trong scope con tạo ra biến của scope con, khiến nó **che khuất** giá trị cùng tên ở parent (*shadowing*).

### 3.3. Đọc và gán một object tham chiếu là hai việc khác

Giả sử parent giữ một object mutable:

~~~powershell
$State = [pscustomobject]@{ Count = 0 }

& {
    $State.Count = 5
}

Write-Output "Count=$($State.Count)"
~~~

Trong trường hợp cùng runspace và object tham chiếu được chia sẻ, giá trị thuộc tính có thể thành <code>5</code> ở scope gọi. Đây **không phải** bằng chứng phép gán <code>$State = ...</code> trong scope con sẽ thay biến parent. Bạn đã thay **nội dung object** mà biến parent trỏ tới.

Muốn tránh side effects, hãy truyền dữ liệu bất biến hoặc tạo bản sao phù hợp và trả kết quả rõ ràng; PowerShell scope không tự deep-copy mọi object khi đọc từ scope cha.

### 3.4. Scope có thể thay đổi theo hình thức gọi

PowerShell có nhiều ranh giới thực thi:

- Gọi function và script bằng call operator <code>&</code> thường tạo scope con theo ngữ nghĩa PowerShell.
- Dot-source <code>. script.ps1</code> hoặc <code>. { ... }</code> thực thi trong **scope hiện tại**.
- Module có **session state/module scope** riêng, không nên coi mọi <code>$script:</code> là global.
- Background job/remote session/runspace có thể là **ranh giới thực thi lớn hơn scope**, không tự truy cập mọi biến parent.

Điểm thực hành: trước khi dùng <code>$global:</code> để chữa một lỗi “không thấy biến”, hãy kiểm tra **cách script/function được gọi**.

## 4. $local:, $script:, $global: và hành vi của hàm

Một ví dụ về tên trùng nhau:

~~~powershell
$global:Mode = 'global'

function Show-Mode {
    $local:Mode = 'local'
    Write-Output "Trong hàm (local): $Mode"
    Write-Output "Global từ hàm: $global:Mode"
}

Show-Mode
Write-Output "Sau hàm (global): $global:Mode"

Remove-Variable Mode -Scope Global -ErrorAction SilentlyContinue
~~~

Trong một session dành cho bài tập, nội dung thường in <code>local</code> ở hàm, còn <code>global</code> khi truy cập qua <code>$global:Mode</code>. **Không** dùng ví dụ gán/xóa global trực tiếp trong session có ứng dụng đang phụ thuộc vào biến <code>Mode</code>.

### 4.1. Global không phải “có hiệu lực toàn bộ Windows”

<code>$global:Mode</code> có nghĩa trong PowerShell session state tương ứng. Nó không đồng bộ sang:

- Một cửa sổ PowerShell khác đã mở trước đó.
- CMD, Git Bash hay một process Python đang chạy.
- Process <code>pwsh</code> mới được tạo từ process hiện tại.
- Máy remote hoặc background job theo cách tự động.

Nếu muốn truyền một giá trị cho child process, cần **environment** hoặc giao thức input/argument/file/IPC phù hợp. Nếu muốn lưu qua các phiên, dùng cấu hình bền vững theo thiết kế, không giả định <code>$global:</code> là persistence.

### 4.2. Script scope dùng cho trạng thái của file hoặc module

Ví dụ trong một script PowerShell:

~~~powershell
$script:Total = 0

function Add-ItemCount {
    param([int]$Increment = 1)
    $script:Total += $Increment
}

Add-ItemCount -Increment 2
Add-ItemCount -Increment 3
Write-Output "Total=$script:Total"
~~~

Khi các dòng thuộc **cùng script/module session state**, function có thể dùng <code>$script:Total</code> để cập nhật trạng thái được chia sẻ giữa các function trong đó.

Nhưng đây là một dạng **mutable shared state**. Trong library hoặc automation nhiều người cùng dùng, trả kết quả qua output/parameter thường dễ test và ít gây xung đột hơn lưu mọi thứ ở <code>$script:</code>.

### 4.3. $script: không tự xuất hiện trong script khác

Hai file khác nhau được gọi bình thường có thể có script scopes riêng. Biến <code>$script:Total</code> của một module không tự trở thành cùng một biến <code>$script:Total</code> trong script gọi module.

Muốn trao đổi dữ liệu qua ranh giới, hãy dùng tham số, return objects, exported commands/variables của module hoặc giao thức được thiết kế, không mặc định tên biến trùng nghĩa là cùng một ô nhớ.

## 5. Dot-sourcing và call operator: cùng nội dung, khác scope

Sự khác biệt giữa **chạy** một script và **nạp nó vào scope hiện tại** rất quan trọng.

| Hình thức | Ý nghĩa thực hành |
| --- | --- |
| <code>& './configure.ps1'</code> | Chạy script được chỉ định; biến thông thường của script không tự rò ra caller |
| <code>. './configure.ps1'</code> | Dot-source; thực thi nội dung trong **scope hiện tại**, nên biến/function mới có thể tồn tại ở caller |
| <code>& { ... }</code> | Chạy script block trong scope con thường gặp |
| <code>. { ... }</code> | Thực thi script block trong scope hiện tại |

### 5.1. Thử bằng script block, không cần ghi file

~~~powershell
$LessonCounter = 10

& {
    $LessonCounter = 20
}
Write-Output "Sau call operator: $LessonCounter"

. {
    $LessonCounter = 30
}
Write-Output "Sau dot-sourcing: $LessonCounter"
~~~

Kết quả thường gặp:

~~~text
Sau call operator: 10
Sau dot-sourcing: 30
~~~

Với <code>&</code>, gán trong child scope không đổi biến local của caller. Với <code>. { ... }</code>, code thực thi trong **scope hiện tại** nên gán trực tiếp tác động tới biến đó.

### 5.2. Dot-sourcing có thể có tác dụng phụ rộng

Khi dot-source file do người khác viết, mọi lệnh trong file chạy ở scope hiện tại:

- Có thể định nghĩa/ghi đè function, alias hoặc biến.
- Có thể đổi environment thông qua <code>$env:</code>.
- Có thể cài session state, thêm module hoặc tạo đối tượng.
- Có thể thực hiện I/O, sửa file, gọi network hoặc native executable.

Vì vậy chỉ dot-source mã **được tin cậy và review**. Không dot-source đường dẫn được cung cấp từ input không tin cậy để “nạp cấu hình”; nếu chỉ cần dữ liệu, dùng định dạng dữ liệu và parser phù hợp.

### 5.3. So với Bash: source và export không phải cùng cơ chế

Trong Bash, <code>source file</code> chạy nội dung trong shell hiện tại và <code>export NAME=value</code> đưa biến vào environment child. Trong PowerShell, **dot-sourcing** cũng giúp chạy trong scope hiện tại, nhưng <code>$env:NAME</code> là biến environment, còn <code>$name</code> vẫn chỉ là PowerShell variable.

Tương ứng ở mức tư duy:

| Bash | PowerShell |
| --- | --- |
| <code>name=value</code> | <code>$name = 'value'</code> |
| <code>export NAME=value</code> | <code>$env:NAME = 'value'</code> |
| <code>source ./setup.sh</code> | <code>. ./setup.ps1</code> |
| <code>bash ./job.sh</code> | <code>pwsh -File ./job.ps1</code> (tạo process mới) |
| <code>./job.sh</code> chạy trong shell con theo mô hình hệ | <code>& ./job.ps1</code> chạy script trong PowerShell hiện có với script scope phù hợp |

Đây là **so sánh mô hình**, không phải ánh xạ một-một mọi quy tắc của Bash sang PowerShell. PowerShell command pipeline vận chuyển **objects** giữa cmdlets, trong khi Bash pipeline thông thường nối **byte streams**.

## 6. Private và AllScope: giới hạn truy cập trong cây scope

<code>Private</code> và <code>AllScope</code> liên quan đến visibility của item trong **PowerShell scope hierarchy**. Chúng không phải quyền Windows ACL và không phải cơ chế mã hóa dữ liệu.

### 6.1. Private không đồng nghĩa Local

~~~powershell
& {
    $local:VisibleToChild = 'yes'
    $private:HiddenFromChild = 'no'

    Write-Output "Owner: $HiddenFromChild"

    & {
        Write-Output "Child local lookup: $VisibleToChild"
        Write-Output "Child private lookup: <$HiddenFromChild>"
    }
}
~~~

Scope con có thể tra lên parent để thấy biến local bình thường như <code>VisibleToChild</code>; nhưng biến được đánh dấu <code>Private</code> trong parent không hiển thị cho scope con theo cơ chế tra cứu thông thường.

| Loại | Nơi định nghĩa | Scope con có thể nhìn thấy không? |
| --- | --- | --- |
| Local thông thường | Scope hiện tại | Thường có thể đọc theo parent lookup |
| Private | Scope hiện tại với tùy chọn Private | Không tìm thấy private item từ scope con |
| Global | Global scope của session state | Thường có thể được tham chiếu trong cùng session state |
| Script | Script/module scope thích hợp | Function trong cùng script/module có thể truy cập qua modifier |

**Private không bảo vệ mật khẩu** trước memory dump, debugger, logs hoặc process có quyền đọc state. Muốn bảo vệ secrets cần cơ chế OS, vault và kiểm soát quyền thật.

### 6.2. AllScope là variable option, không phải cú pháp $allScope:

~~~powershell
& {
    New-Variable -Name LessonShared -Value 1 -Option AllScope -Scope Local

    & {
        $LessonShared = 2
        Write-Output "Inside child: $LessonShared"
    }

    Write-Output "Back in owner: $LessonShared"
}
~~~

Một biến có option <code>AllScope</code> được chia sẻ vào các child scopes theo quy tắc PowerShell, nên thay đổi ở child có thể ảnh hưởng item ở owner. Nhưng **AllScope không đi xuyên process, remote session hoặc mọi runspace**.

Những variable options khác như <code>ReadOnly</code>/<code>Constant</code> quy định khả năng sửa item trong session, không có nghĩa item được lưu bền vững, chia sẻ cho native executable hay dùng để giữ secret an toàn.

## 7. Get-Variable, Set-Variable: quan sát và ghi đúng scope

### 7.1. Scope 0 và scope 1 có ý nghĩa tương đối

~~~powershell
$LessonColor = 'blue'

& {
    $LessonColor = 'red'

    Get-Variable -Name LessonColor -Scope 0 |
        Select-Object Name, Value

    Get-Variable -Name LessonColor -Scope 1 |
        Select-Object Name, Value
}
~~~

<code>Scope 0</code> là current, <code>Scope 1</code> là parent, <code>Scope 2</code> là grandparent khi tồn tại. Với cây scope ở ví dụ, hai giá trị thường là <code>red</code> và <code>blue</code>.

Cẩn trọng: một function được gọi từ các ngữ cảnh khác nhau có thể có **scope 1 khác nhau**. Không hardcode “scope 1 luôn là global” hoặc cố sửa parent bằng số trong thư viện không kiểm soát call context.

### 7.2. Có thể chủ động ghi vào scope cha

~~~powershell
$LessonCounter = 1

& {
    Set-Variable -Name LessonCounter -Value 10 -Scope 1
}

Write-Output "Caller value: $LessonCounter"
~~~

Khác với phép gán không modifier trong child, <code>Set-Variable -Scope 1</code> chủ động ghi vào parent. Nếu muốn tránh tác dụng phụ, thường **trả kết quả** dễ kiểm thử hơn:

~~~powershell
function Add-Ten {
    param([int]$Value)
    return ($Value + 10)
}

$LessonCounter = Add-Ten -Value $LessonCounter
~~~

### 7.3. Không log toàn bộ Get-Variable khi có thông tin nhạy cảm

~~~powershell
Get-Variable -Name LessonCounter -ErrorAction SilentlyContinue
Get-Variable -Scope Local | Select-Object -First 10 Name, Value
~~~

Các cmdlet trên có thể dùng để debug nhưng session có thể chứa token/credentials/objects nhạy cảm. Không dump nguyên <code>Get-Variable</code>, <code>Get-ChildItem Env:</code> hoặc session state vào log chia sẻ.

### 7.4. Tránh tên automatic variables

<code>$PID</code>, <code>$PSVersionTable</code>, <code>$Error</code>, <code>$?</code> và <code>$LASTEXITCODE</code> có vai trò đặc biệt. Một số bị giới hạn ghi hoặc được runtime cập nhật. Hãy đặt tên riêng như <code>$workerPid</code>, <code>$buildResult</code>, <code>$lastToolCode</code> cho state nghiệp vụ.

## 8. Hàm, tham số, vòng lặp và object tham chiếu

### 8.1. Dùng tham số và output thay vì global

~~~powershell
function Get-DiscountedPrice {
    param(
        [decimal]$Price,
        [decimal]$Rate
    )

    $discount = $Price * $Rate
    return ($Price - $discount)
}

$final = Get-DiscountedPrice -Price 100 -Rate 0.20
Write-Output "Final price: $final"
~~~

Function không cần sửa <code>$global:Price</code>; biến tính toán nội bộ chỉ phục vụ function, và caller nhận output có chủ đích.

### 8.2. if/for/foreach không tự tạo scope riêng như function

~~~powershell
$LessonState = 'before'

if ($true) {
    $LessonState = 'after'
}

Write-Output "State: $LessonState"
~~~

Kết quả thông thường là <code>after</code>. Không phải cứ có dấu ngoặc nhọn là code phải ở child scope. Nhưng script block được **một cmdlet gọi** có thể có ngữ nghĩa scope riêng tùy API; không suy rằng mọi script block có cùng hành vi.

### 8.3. Đọc object từ scope cha có thể thay nội dung object

~~~powershell
$State = [pscustomobject]@{ Count = 0 }

& {
    $State.Count = 5
}

Write-Output "Count=$($State.Count)"
~~~

Khi scope con nhìn thấy **cùng object tham chiếu**, việc sửa property làm caller thấy giá trị mới. Điều này khác với **gán lại biến** <code>$State = ...</code> trong child scope; phép gán lại có thể tạo biến local che biến parent.

Để tránh side effect, hãy truyền bản sao/giá trị bất biến theo thiết kế hoặc trả object mới; scope con không tự deep-copy các object được lookup từ parent.

### 8.4. Closure với GetNewClosure()

~~~powershell
function New-Accumulator {
    $total = 0

    $block = {
        param([int]$increment)
        $total += $increment
        $total
    }

    return $block.GetNewClosure()
}

$accumulate = New-Accumulator
& $accumulate 2
& $accumulate 3
~~~

<code>GetNewClosure()</code> hỗ trợ lưu các biến từ ngữ cảnh hiện tại vào closure. **Closure không tự chia sẻ với child process**; cách truyền script block/values cho job hoặc remoting có quy tắc riêng.

### 8.5. Output của function có thể gồm nhiều object

~~~powershell
function Get-Three {
    1
    2
    return 3
}

$result = @(Get-Three)
Write-Output "Count=$($result.Count)"
~~~

PowerShell sử dụng **success output stream**, nên <code>return</code> không xóa những object đã xuất trước đó. Đừng dùng <code>Write-Output</code> để log bên trong function dự định trả một object duy nhất; dùng <code>Write-Verbose</code> hoặc stream phù hợp.

## 9. Module scope: $script: bên trong module không phải $script: của caller

Module PowerShell có session state riêng. Một function được export từ module thường chạy với module session state; trong đó <code>$script:</code> có thể nói tới trạng thái dùng chung **trong module**, không phải biến cùng tên trong file caller.

~~~mermaid
flowchart TD
    A["Caller PowerShell"] --> B["Import-Module"]
    B --> C["Module session state"]
    C --> D["$script:Count nội bộ"]
    C --> E["Function Add-Count export"]
    E --> D
    A -.->|"Không cùng biến"| F["$script:Count của caller"]
~~~

### 9.1. Ví dụ module với state riêng

Nếu bạn tạo một file <code>LessonTools.psm1</code> **trong thư mục thử nghiệm tin cậy**, nội dung có thể là:

~~~powershell
$script:Count = 0

function Add-LessonCount {
    param([int]$Amount = 1)
    $script:Count += $Amount
    return $script:Count
}

function Get-LessonCount {
    return $script:Count
}

Export-ModuleMember -Function Add-LessonCount, Get-LessonCount
~~~

Từ caller:

~~~powershell
Import-Module './LessonTools.psm1' -Force
Add-LessonCount -Amount 2
Get-LessonCount
~~~

Caller nhận API function đã export. Biến <code>$script:Count</code> trong module không tự trở thành biến cùng tên trong caller.

### 9.2. Module có thể tác động environment Process dù state riêng

Một module đổi <code>$env:LESSON_FLAG</code> sẽ thay environment của **PowerShell process đang chạy module**. Module khác trong cùng process có thể đọc giá trị đó, dù không truy cập được module-private <code>$script:Count</code> qua lookup thông thường.

Nên dùng exported functions/parameters/config objects cho giao diện module; tránh cập nhật <code>$global:</code> hoặc <code>$env:</code> một cách ngầm định.

## 10. Env: provider không phải local/script scope

~~~powershell
Get-PSDrive -Name Env
Get-ChildItem Env: | Select-Object -First 10 Name, Value
~~~

<code>Env:</code> cung cấp quyền truy cập environment variables **của PowerShell process hiện tại**. Đây không phải biến PowerShell thông thường được phân chia bằng <code>Local</code>, <code>Script</code> và <code>Global</code>.

### 10.1. $env: và EnvironmentVariableTarget.Process

~~~powershell
$env:LESSON_SCOPE_DEMO = 'one'

[Environment]::SetEnvironmentVariable(
    'LESSON_SCOPE_DEMO',
    'two',
    'Process'
)

Write-Output $env:LESSON_SCOPE_DEMO
Remove-Item Env:LESSON_SCOPE_DEMO -ErrorAction SilentlyContinue
~~~

Cả cú pháp <code>$env:</code> và API target <code>Process</code> đều tác động tới environment của **process hiện tại**. Chúng không trực tiếp sửa User/Machine environment bền vững.

Chỉ sử dụng với tên biến chưa tồn tại và trong session thử nghiệm. Nếu biến có sẵn, phải lưu và khôi phục giá trị ban đầu.

### 10.2. Environment variables được truyền như chuỗi

~~~powershell
$BuildNumber = 42
$env:LESSON_BUILD_NUMBER = [string]$BuildNumber

Write-Output $BuildNumber.GetType().Name
Write-Output $env:LESSON_BUILD_NUMBER.GetType().Name

Remove-Item Env:LESSON_BUILD_NUMBER
~~~

Biến PowerShell có thể là object kiểu <code>Int32</code>; biến môi trường thường là <code>String</code>. Native child không tự nhận cùng object reference hay các method của object PowerShell. Dữ liệu có cấu trúc nên dùng JSON, argv, file hoặc stdin và parse rõ.

### 10.3. Case sensitivity trên Windows và Unix

Trên Windows, tên biến môi trường thường không phân biệt chữ hoa/chữ thường (<code>Path</code>/<code>PATH</code> thường cùng một biến). Trên Linux/macOS, tên có phân biệt case; <code>PATH</code> và <code>Path</code> có thể là hai biến khác nhau.

Khi PowerShell chạy đa nền tảng, dùng đúng tên biến mà công cụ/OS yêu cầu. Không mặc định <code>$env:Path</code> trên Linux sẽ thay search path của Unix.

### 10.4. Rỗng và unset có khác biệt theo PowerShell version

Các version PowerShell có khác biệt trong việc coi phép gán string rỗng là biến tồn tại hay một thao tác xóa. Nếu cần **xóa** biến, dùng rõ ràng:

~~~powershell
Remove-Item Env:LESSON_TMP_NAME -ErrorAction SilentlyContinue
~~~

Nếu cần phân biệt unset với empty, kiểm thử trên PS 5.1/7+ và OS mục tiêu; không suy từ giá trị <code>$env:NAME -eq ''</code> duy nhất.

## 11. Process boundary: biến gì đi vào native child?

Khi PowerShell khởi chạy một executable hoặc PowerShell process khác, OS/launcher thường cấp environment block cho child **kế thừa từ parent** trừ khi có environment override riêng.

### 11.1. $env: được truyền, $variable không tự biến thành environment

Trong PowerShell trên Windows:

~~~powershell
$LessonOnly = 'PowerShell variable'
$env:LESSON_CHILD_ENV = 'from-parent'

cmd.exe /d /c 'echo Child sees %LESSON_CHILD_ENV%'

Remove-Item Env:LESSON_CHILD_ENV
~~~

CMD child có thể in <code>from-parent</code> nhưng không tự có environment variable <code>LessonOnly</code> chỉ vì parent giữ <code>$LessonOnly</code>. Các kênh truyền dữ liệu cho child có thể là environment, command-line arguments, stdin, file hoặc IPC theo hợp đồng.

### 11.2. Child đã chạy không tự cập nhật từ parent

~~~text
T0  Parent environment: MODE=old
T1  Child #1 được tạo, nhận MODE=old
T2  Parent đổi MODE=new
T3  Child #1 vẫn thường giữ MODE=old
T4  Child #2 được tạo, nhận MODE=new
~~~

Parent thay biến ở T2 không tự làm child cũ cập nhật, và child sửa environment của nó cũng không sửa ngược parent.

### 11.3. Start-Process và môi trường của child

<code>Start-Process</code> hỗ trợ tạo process và nhiều tùy chọn chạy. Một số PowerShell 7 mới hỗ trợ tùy chọn environment override; Windows PowerShell 5.1 không nhất thiết có cùng tập tham số.

~~~powershell
$PSVersionTable.PSVersion
Get-Command Start-Process -Syntax
~~~

Nếu một child cần environment riêng, ưu tiên API launcher có explicit environment block khi version hỗ trợ. Nếu tạm thay <code>$env:</code> của parent rồi spawn child, hãy tính tới **concurrency**: trong khoảng thời gian đó, một child khác được tạo cũng có thể nhận cấu hình tạm.

### 11.4. Một pwsh mới là một process mới

~~~powershell
# Chỉ chạy khi host có executable pwsh:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'
~~~

Child <code>pwsh</code> không tự nhận biến <code>$global:MyVar</code> từ parent qua PowerShell scope, nhưng có thể thừa hưởng <code>$env:MY_VAR</code>. Trên Windows PowerShell 5.1, executable thường là <code>powershell.exe</code>, không phải <code>pwsh</code>.
## 12. Trên Windows: Process, User và Machine không phải PowerShell scopes

Ở Windows, một environment variable có thể được xem/đặt theo target:

- **Process:** environment block của process hiện tại.
- **User:** cấu hình môi trường bền vững dành cho tài khoản người dùng.
- **Machine:** cấu hình môi trường bền vững của máy, thường đòi quyền quản trị để sửa.

Chúng **không tương ứng** với <code>$local:</code>, <code>$script:</code>, <code>$global:</code>:

| Khái niệm | Thuộc tầng nào? | Ví dụ |
| --- | --- | --- |
| Local scope | PowerShell session state | <code>$local:Name</code> |
| Script scope | PowerShell script/module state | <code>$script:Name</code> |
| Global scope | PowerShell session state | <code>$global:Name</code> |
| Process environment | OS process | <code>$env:NAME</code> |
| User environment | Windows environment configuration | <code>GetEnvironmentVariable('NAME','User')</code> |
| Machine environment | Windows environment configuration | <code>GetEnvironmentVariable('NAME','Machine')</code> |

### 12.1. Đọc đúng target

~~~powershell
$name = 'Path'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
~~~

Đây là **phép đọc** trên Windows. Giá trị Process có thể là PATH đã được OS/launcher kết hợp và chỉnh sửa, còn User/Machine là các giá trị được lưu theo target. Không lấy chuỗi Process rồi mặc định ghi ngược vào User để “đồng bộ”, vì có thể gây lặp các mục Machine hoặc mất tham chiếu.

### 12.2. Ghi User/Machine là thay đổi bền vững

~~~powershell
# CHỈ minh họa API, không chạy trong bài tập:
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'User')
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'Machine')
~~~

Trên Windows, ghi User/Machine có thể cập nhật Registry configuration, nhưng **không tự thay environment Process** của mọi cửa sổ PowerShell, CMD, IDE hay Windows service đang chạy.

Trên Linux/macOS, mục tiêu User/Machine của .NET **không có cùng cơ chế Registry Windows**, và không nên dùng chúng như phương tiện lưu environment bền vững cross-platform. Cách cấu hình bền vững phụ thuộc shell startup, service manager, hệ thống launch và chính sách của OS.

### 12.3. WM_SETTINGCHANGE là thông báo, không phải lệnh sửa mọi process

Một số công cụ Windows phát <code>WM_SETTINGCHANGE</code> với ngữ cảnh <code>Environment</code> sau khi sửa cấu hình môi trường. Một ứng dụng/launcher có message loop **có thể** nhận và làm mới cấu hình.

Nhưng:

- Broadcast thông báo **không tự copy** giá trị mới vào environment block của tất cả process.
- Không phải mọi process console, service hoặc worker có message loop tương ứng.
- App có thể nhận thông báo nhưng **không có logic** reload environment.
- Process mới tạo từ **launcher đã refresh** có thể thấy giá trị mới; child của launcher cũ vẫn có thể nhận giá trị cũ.

Vì vậy, “vừa sửa User PATH thì mọi tab PowerShell đã mở đều nhận ngay” là kết luận sai.

### 12.4. setx trong CMD cũng không đổi shell hiện tại

~~~cmd
REM Chỉ minh họa, không chạy:
REM setx MY_TOOL_HOME "C:\Tools"
~~~

<code>setx</code> thường lưu biến theo cấu hình bền vững, còn CMD/PowerShell **đã chạy** thường giữ process environment cũ. Đặc biệt không dùng <code>setx PATH "%PATH%;C:\Tools"</code> như công thức vô điều kiện: giá trị PATH của CMD hiện tại có thể là hỗn hợp User/Machine và bị ghi sai vào scope User, cũng có nguy cơ cắt ngắn/biến đổi theo version.

## 13. Start-Job, ThreadJob, runspace: ranh giới khác với scope

**Một scope con** và **một PowerShell job** không đồng nghĩa. Jobs có cơ chế thực thi và truyền dữ liệu riêng.

### 13.1. Start-Job thường chạy out-of-process

~~~powershell
$LessonName = 'worker-A'
$env:LESSON_JOB_MODE = 'demo'

$job = Start-Job -ScriptBlock {
    param([string]$Name)

    [pscustomobject]@{
        Name        = $Name
        ProcessId   = $PID
        Environment = $env:LESSON_JOB_MODE
    }
} -ArgumentList $LessonName

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job

Remove-Item Env:LESSON_JOB_MODE -ErrorAction SilentlyContinue
~~~

Bài này chỉ dùng biến thử nghiệm và trả một object. <code>Start-Job</code> thông thường tạo công việc trong **PowerShell process riêng**, có thể kế thừa environment Process từ launcher, nhưng **không có cùng scope variables và object references** như PowerShell parent.

- <code>-ArgumentList</code> chuyển tham số có chủ đích.
- <code>Wait-Job</code> đợi job ở mức PowerShell.
- <code>Receive-Job</code> nhận output/records của job.
- <code>Remove-Job</code> dọn job record sau khi đã nhận kết quả.

Không suy từ <code>$job.Id</code> rằng đó là PID hệ điều hành. Job ID là định danh object của PowerShell, khác <code>$PID</code> trong worker và khác process handle.

### 13.2. $using: giúp truy cập giá trị ở caller trong ngữ cảnh được hỗ trợ

~~~powershell
$LessonPrefix = 'RUN'

$job = Start-Job -ScriptBlock {
    Write-Output "$using:LessonPrefix-$PID"
}

Wait-Job $job | Out-Null
Receive-Job $job
Remove-Job $job
~~~

<code>$using:</code> được PowerShell hỗ trợ trong một số ngữ cảnh remoting/job/parallel để tham chiếu giá trị từ caller. Nó **không phải** scope modifier thay thế <code>$global:</code> cho mọi function và cũng **không phải** OS environment.

Với out-of-process jobs và remoting, giá trị thường được chuyển/serialize theo cơ chế của PowerShell; đừng kỳ vọng object reference mutable ban đầu được chia sẻ hai chiều hay mọi method/type được giữ nguyên.

### 13.3. Start-ThreadJob chạy trong thread/runspace, không phải một process mới

Trên PowerShell hỗ trợ module <code>ThreadJob</code>, <code>Start-ThreadJob</code> chạy background work trong một **runspace khác của cùng process**. Nếu môi trường không có module này, ví dụ không áp dụng nguyên xi.

~~~powershell
# Chạy khi đã có lệnh Start-ThreadJob:
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue

# Mẫu minh họa:
# $job = Start-ThreadJob -ScriptBlock { $PID }
# Wait-Job $job | Out-Null
# Receive-Job $job
# Remove-Job $job
~~~

Phân biệt:

- **PowerShell variables và functions:** mỗi runspace có session state/scope riêng.
- **OS environment block:** nếu các runspaces nằm trong **cùng process**, các thao tác đổi environment qua OS process APIs có thể ảnh hưởng các runspaces khác.
- **Objects được chia sẻ:** một thread job có thể có reference tới cùng object ở các cơ chế truyền phù hợp, nhưng object **không tự thread-safe**; cần đồng bộ rõ ràng.

Đây là lý do không dùng <code>$env:BUILD_MODE</code> làm một biến “local của từng thread job” nếu nhiều job trong cùng process ghi nó đồng thời.

### 13.4. ForEach-Object -Parallel (PowerShell 7+) có runspaces riêng

~~~powershell
# Chỉ áp dụng trên PowerShell 7+ hỗ trợ -Parallel:
$multiplier = 2

1..3 | ForEach-Object -Parallel {
    $_ * $using:multiplier
}
~~~

Các script blocks chạy song song được quản lý qua runspaces; <code>$using:</code> là cơ chế truy cập dữ liệu của caller trong ngữ cảnh này, không tự làm mọi thao tác trên object chia sẻ an toàn khi có concurrency.

Không chia sẻ và tăng một hashtable/counter mutable từ nhiều runspaces mà không có cơ chế đồng bộ thích hợp.

## 14. Remoting: scope của máy local không tự xuất hiện trên remote

Khi dùng PowerShell Remoting, phần thực thi được chạy ở **remote session/process** và có môi trường/cấu hình riêng.

~~~powershell
# Minh họa khi remoting đã cấu hình và được cấp quyền:
# $localName = 'demo'
# Invoke-Command -ComputerName 'example-server' -ScriptBlock {
#     Write-Output $using:localName
#     Write-Output $env:COMPUTERNAME
# }
~~~

Các điều kiện cần kiểm soát:

- Máy remote có user/account và process environment khác.
- <code>$global:Name</code> local không tự trở thành global của remote runspace.
- <code>$env:PATH</code> trên remote là môi trường **remote process**, không phải PATH PowerShell local.
- <code>$using:</code> giúp chuyển giá trị trong ngữ cảnh được hỗ trợ, nhưng dữ liệu chuyển qua remoting thường được **serialize**.
- Credentials/secret không nên tự được đưa vào arguments/output hay remoting log nếu chưa có thiết kế bảo mật.

Một PSSession có thể giữ state giữa các lời gọi theo quy tắc remote session, nhưng đó là **state của session remote**, không phải một biến global trong tất cả các PowerShell process trên server.

## 15. PATH và việc chọn chương trình: $env:PATH hay $PATH?

### 15.1. PowerShell variable và OS environment PATH

Trong PowerShell:

~~~powershell
$PATH = 'only-a-PowerShell-variable'

Write-Output "PS variable PATH: $PATH"
Write-Output "OS environment PATH: $env:PATH"
~~~

Phép gán <code>$PATH</code> thông thường **không sửa** OS environment PATH mà native executable/launcher dùng. Muốn chỉnh process environment, dùng <code>$env:PATH</code> hoặc target Process; không nhầm vì cùng chữ PATH.

Trong session thật, **không nên** ghi toàn bộ giá trị PATH lên log chia sẻ nếu chứa đường dẫn nội bộ hoặc thông tin môi trường nhạy cảm.

### 15.2. Get-Command có quy tắc riêng của PowerShell

~~~powershell
Get-Command git -ErrorAction SilentlyContinue

# Trên Windows:
where.exe git
~~~

<code>Get-Command</code> có thể tìm cmdlet, function, alias, script hoặc native executable theo quy tắc PowerShell. <code>where.exe</code> tìm file theo quy tắc chương trình Windows; nó không phản ánh mọi loại PowerShell command.

Trên Windows PowerShell, <code>where</code> không có đuôi <code>.exe</code> thường là alias cho <code>Where-Object</code>, không phải tiện ích tìm executable.

### 15.3. Một PATH mới không tự thay tool đã được app cache

Một IDE hoặc service có thể lưu absolute path của compiler/SDK tại startup. Dù process sau đó có PATH mới, app **không nhất thiết tra cứu lại** công cụ hoặc dùng binary phiên bản mới. Kiểm tra command thực được gọi, app settings và khả năng reload/restart, không chỉ PATH trong Registry.

## 16. Profiles và cấu hình lâu dài: không đồng nghĩa global scope

PowerShell có **profile scripts** được nạp theo host/user và chế độ khởi chạy thích hợp. Một profile có thể định nghĩa biến, function, alias, module import hoặc chỉnh <code>$env:</code> cho PowerShell process **đang khởi động**.

~~~powershell
$PROFILE
$PSVersionTable.PSVersion
$Host.Name
~~~

### 16.1. $PROFILE là đường dẫn profile, không phải persistent variable store

<code>$PROFILE</code> có thể cho biết vị trí profile tương ứng host/user. Profile là **script khởi tạo** được PowerShell thực thi theo điều kiện startup, không phải một database mà PowerShell tự lưu mọi phép gán <code>$global:</code> vào đó.

Ví dụ một session có:

~~~powershell
$global:LessonFlag = 'on'
~~~

điều này **không tự sửa profile file**, không lưu Registry User/Machine và không khiến PowerShell khác đã chạy nhận giá trị mới.

### 16.2. -NoProfile loại trừ tác động từ profile trong nhiều workflow

~~~powershell
# Khi có pwsh:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'

# Trên Windows PowerShell:
powershell.exe -NoProfile -Command '$PSVersionTable.PSVersion'
~~~

Trong CI và scripts cần tái lập, <code>-NoProfile</code> giúp tránh phụ thuộc profile cá nhân. Nhưng <code>-NoProfile</code> không đồng nghĩa xóa toàn bộ environment được kế thừa từ launcher. <code>$env:</code> vẫn có thể nhận giá trị mà parent đã đặt.

### 16.3. Biến muốn tồn tại qua các phiên nên được quản lý rõ

Nếu cần một cấu hình bền vững:

- Trên Windows, dùng cơ chế User/Machine environment với quyền/rollback phù hợp **khi thực sự cần environment**.
- Với cấu hình ứng dụng, dùng file config/secret store theo policy.
- Với thiết lập cho PowerShell interactive, profile có thể phù hợp, nhưng không nên ép CI chạy profile cá nhân.
- Với một job, truyền tham số hoặc đặt biến environment **ngay trong launcher/job** có thể rõ và ít side effect nhất.

## 17. Sửa environment tạm thời và khôi phục đúng trạng thái

Thay environment process trong function không tự được rollback khi function return. Vì vậy khi cần sửa tạm để chạy native tool, nên có <code>try/finally</code>, đồng thời lưu cả thông tin **biến có tồn tại hay không** trước khi sửa.

### 17.1. Mẫu không thay PATH thật: chỉ dùng biến thử nghiệm

~~~powershell
$name = 'LESSON_TEMP_MODE'
$existed = Test-Path "Env:$name"

$previous = if ($existed) {
    [Environment]::GetEnvironmentVariable($name, 'Process')
}
else {
    $null
}

try {
    [Environment]::SetEnvironmentVariable($name, 'temporary', 'Process')

    Write-Output "Inside: $env:LESSON_TEMP_MODE"

    # Gọi native executable đã được xác minh ở đây nếu cần.
}
finally {
    if ($existed) {
        [Environment]::SetEnvironmentVariable($name, $previous, 'Process')
    }
    else {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
}
~~~

Cơ chế khôi phục này xử lý một tên biến cụ thể. Trong PowerShell có nhiều threads/runspaces đồng thời, một thread khác vẫn có thể nhìn thấy giá trị tạm và gây race. <code>finally</code> cũng không thể bảo đảm chạy khi process bị OS cưỡng chế kết thúc.

### 17.2. Nếu phải sửa PATH Process tạm thời

~~~powershell
$originalPath = $env:PATH

try {
    $trustedDir = 'C:\Tools\Trusted'

    if (-not (Test-Path -LiteralPath $trustedDir -PathType Container)) {
        throw "Trusted tool directory does not exist: $trustedDir"
    }

    $env:PATH = "$trustedDir;$originalPath"

    # Chỉ chạy executable khi đã kiểm tra đúng nguồn/version.
    # & 'C:\Tools\Trusted\my-tool.exe' --version
}
finally {
    $env:PATH = $originalPath
}
~~~

Ví dụ trên dành cho Windows và **không sửa User/Machine PATH**. Thư mục tên <code>C:\Tools\Trusted</code> chỉ là minh họa; <code>Test-Path</code> xác nhận tồn tại, **không chứng minh nội dung tin cậy** hay permission an toàn.

### 17.3. Không dùng biến môi trường như lock cho job song song

Trong một process có nhiều runspaces hoặc threads, việc thay cùng <code>$env:NAME</code> giữa các worker có thể đua nhau. Dùng input parameters, dữ liệu bất biến hoặc explicit environment khi khởi chạy từng process thay vì để worker sửa biến process-wide rồi tự khôi phục.

## 18. Các nhầm lẫn khác: location, automatic variables và preference variables

### 18.1. $PWD không phải đồng nghĩa $env:PWD

Trong PowerShell:

~~~powershell
Get-Location
$PWD
$env:PWD
~~~

<code>$PWD</code> là một automatic variable chứa thông tin **vị trí hiện tại của PowerShell** theo provider. <code>$env:PWD</code> chỉ là một environment variable tên <code>PWD</code> nếu nó tồn tại. Trên Windows, biến môi trường này không có cam kết luôn trùng với location PowerShell.

Khi cần truyền working directory cho native child, phải hiểu cách launcher tạo process và current directory; chỉ export <code>$env:PWD</code> không phải cách portable bảo đảm child chạy ở một working directory cụ thể.

### 18.2. Preference variables cũng có scope, không phải environment

Các biến như <code>$ErrorActionPreference</code>, <code>$VerbosePreference</code> hoặc <code>$ProgressPreference</code> là biến PowerShell ảnh hưởng hành vi cmdlets theo quy tắc session/scope. Không có nghĩa native executable tự đọc chúng từ environment.

~~~powershell
& {
    $ErrorActionPreference = 'Stop'
    Write-Verbose 'example' -Verbose
}
~~~

Phép gán cục bộ ở child scope không tương đương thiết lập <code>$env:ErrorActionPreference</code>. Khi gọi tool bên ngoài, cần thu exit code/log của tool theo giao thức của nó.

### 18.3. $? khác $LASTEXITCODE

Trong PowerShell, <code>$?</code> thường cho biết trạng thái thành công theo PowerShell của lệnh gần nhất; <code>$LASTEXITCODE</code> thường giữ mã thoát của native executable gần nhất hoặc PowerShell script invoked theo kiểu liên quan.

~~~powershell
# Ví dụ trên Windows:
cmd.exe /d /c 'exit /b 7'
$nativeExitCode = $LASTEXITCODE

Write-Output "Native exit code: $nativeExitCode"
~~~

**Sao chép mã ngay sau khi gọi native executable** thay vì tin giá trị luôn tương ứng lệnh cần quan sát. Một cmdlet như <code>Write-Output</code> không đơn thuần tạo một native exit code, và cách xử lý native errors còn phụ thuộc PowerShell version/preferences.

### 18.4. $PID không phải PID của mọi job hoặc process con

<code>$PID</code> là process ID của PowerShell đang thực thi code. Khi gọi <code>Start-Job</code> ở process riêng, worker có thể có PID khác. Với thread job trong cùng process, PID có thể giống nhưng runspace và biến scope khác nhau.

Không lấy Job ID của PowerShell thay cho process ID khi dùng công cụ OS, và không coi scope con là một process con.
## 19. Bảng chẩn đoán: biến “mất” ở đâu?

| Triệu chứng | Nguyên nhân có thể | Cách xác minh đúng |
| --- | --- | --- |
| Function thấy biến parent khi đọc nhưng gán không đổi parent | Scope con đọc parent, phép gán tạo/shadow local | Thử <code>Get-Variable -Scope 0/1</code> |
| Script chạy bằng <code>&</code> định nghĩa biến nhưng caller không thấy | Script scope riêng | So với dot-source trong session thử nghiệm |
| Dot-source xong caller có biến/function mới | Code chạy trong scope caller | Kiểm tra cách gọi <code>. file.ps1</code> |
| <code>$global:Name</code> có trong tab A nhưng tab B không thấy | Global scope thuộc session, không phải toàn OS | Kiểm tra process/session và cơ chế truyền dữ liệu |
| Function trong module dùng <code>$script:Name</code> nhưng caller thấy giá trị khác | Module session state riêng | Xác định module, exported API và scope của caller |
| <code>$private:Name</code> không hiện trong child function | Private visibility | Đọc trong scope sở hữu và từ child |
| Biến AllScope thay đổi cả parent | Shared AllScope item | Xem <code>Get-Variable</code> và options |
| Native executable không thấy <code>$ProjectMode</code> | Đây không phải environment variable | Kiểm tra <code>$env:PROJECT_MODE</code>, argv hoặc stdin |
| Native child thấy env cũ | Child đã tạo trước thay đổi hoặc launcher override | Đọc env trong đúng child/launcher |
| Process A đổi <code>$env:X</code>, process B đã chạy không đổi | Environment blocks khác nhau | Kiểm tra PID và thời điểm spawn |
| User PATH đã đổi nhưng shell hiện tại vẫn giữ PATH cũ | Registry config khác Process env | So target Process/User/Machine |
| PowerShell mới mở vẫn giữ PATH cũ | Terminal/IDE/runner launcher có environment cũ | Xác định parent/launcher thực tế |
| <code>Start-Job</code> không thấy <code>$LocalVar</code> | Job thường chạy process riêng | Truyền qua <code>-ArgumentList</code> hoặc <code>$using:</code> |
| ThreadJob không thấy cùng PowerShell variable | Runspace/session state khác | Truyền tham số, thiết kế state riêng |
| Hai thread jobs ảnh hưởng nhau qua <code>$env:X</code> | Cùng process environment | Không dùng env làm thread-local state |
| Remote command không thấy local PATH | Máy remote có environment riêng | Kiểm tra env trong remote session |
| <code>$env:Path</code> khác <code>$env:PATH</code> trên Linux | Case-sensitive OS environment | Dùng tên chính xác của runtime |
| <code>$PATH</code> đổi nhưng tool vẫn không tìm thấy | Chỉ sửa PowerShell variable, không sửa OS PATH | Đọc <code>$env:PATH</code> và <code>Get-Command</code> |
| <code>where.exe</code> và <code>Get-Command</code> khác | Quy tắc lookup khác | Kiểm tra alias/function/cmdlet/native |
| Pipeline trả số object nhiều hơn dự kiến | Function đã ghi debug vào success stream | Kiểm tra <code>Write-Output</code> vs <code>Write-Verbose</code> |
| Debug script vô tình làm lộ secret | Dump env/variables/xtrace/log rộng | Chỉ đọc/hiển thị biến không nhạy cảm |
| Function gán env rồi return nhưng env vẫn đổi | Scope của function không rollback process env | Dùng <code>try/finally</code> với giá trị ban đầu |
| CMD/PowerShell child trả mã lỗi mà caller thấy 0 | Đã đọc status sai thời điểm hoặc trộn cmdlet status | Lưu <code>$LASTEXITCODE</code> ngay sau native call |

### 19.1. Mười bước xác định phạm vi lỗi

1. **Xác định tên và cú pháp**: <code>$name</code>, <code>$script:name</code>, <code>$global:name</code> hay <code>$env:NAME</code>?
2. **Xác định PowerShell version/OS**: Windows PowerShell 5.1, PowerShell 7+, Windows, Linux hay macOS?
3. **Xác định process/runspace**: cùng PowerShell session hay một <code>Start-Job</code>, <code>ThreadJob</code>, remote session hoặc executable khác?
4. **Xác định cách gọi code**: function, <code>&</code>, dot-source, imported module, script block?
5. **Đọc scope trực tiếp** với <code>Get-Variable -Scope</code> khi đây là PowerShell variable.
6. **Đọc environment của process đúng** với <code>$env:</code> hoặc target Process khi đây là environment variable.
7. **Nếu Windows có config bền vững**, so User/Machine với Process, không suy rằng các giá trị phải bằng nhau.
8. **Nếu liên quan native tool**, kiểm tra executable path, command resolution, quoting và exit code.
9. **Nếu code chạy song song**, xem có shared mutable state, process-wide environment hoặc object reference bị race không.
10. **Thử lại trong session/job thử nghiệm riêng**, không dump secrets, không sửa Machine PATH hoặc restart service chỉ để debug.

## 20. Bài tập có đáp án định hướng

Các bài sau được thiết kế để chạy trong **PowerShell session thử nghiệm riêng**. Những ví dụ ghi/xóa biến môi trường chỉ dùng tên mang tiền tố <code>LESSON_</code>; nếu một tên đã tồn tại, phải lưu/khôi phục giá trị gốc thay vì ghi đè rồi xóa.

### Bài 1. Scope cha và con khi gán biến

~~~powershell
$LessonX = 'A'
& {
    Write-Output $LessonX
    $LessonX = 'B'
    Write-Output $LessonX
}
Write-Output $LessonX
~~~

**Câu hỏi:** ba dòng lần lượt là gì?

**Đáp án:** thông thường <code>A</code>, <code>B</code>, <code>A</code>. Child đọc được parent trước khi tạo local shadow, còn gán local không đổi parent.

### Bài 2. Dot-source có tác động tới caller?

~~~powershell
$LessonX = 1
. { $LessonX = 5 }
$LessonX
~~~

**Đáp án:** thường là <code>5</code>. Dot-sourcing script block trong scope hiện tại.

### Bài 3. $global: có đi sang pwsh khác không?

**Câu hỏi:** trong cửa sổ A, <code>$global:BuildId = 100</code>. Cửa sổ B đã mở từ trước có tự nhìn thấy 100 không? Native executable do A tạo có environment variable BuildId không?

**Đáp án:** đều **không tự động**. Global là PowerShell session state của A, không phải environment hay IPC. Nếu cần child nhận dữ liệu, truyền argument, stdin, file hoặc environment có chủ đích.

### Bài 4. Tại sao biến Private “mất”?

~~~powershell
& {
    $private:LessonSecretHint = 'inside'
    & { Write-Output "value=<$LessonSecretHint>" }
}
~~~

**Đáp án:** item Private của parent không hiển thị trong child scope. Điều này **không phải** bảo mật secret, chỉ là scope visibility.

### Bài 5. AllScope có giống export không?

**Câu hỏi:** <code>New-Variable -Name X -Option AllScope ...</code> có khiến <code>cmd.exe</code> child nhận environment variable <code>X</code> không?

**Đáp án:** không. AllScope liên quan child scopes trong PowerShell, còn native child chỉ nhận environment/arguments theo launcher.

### Bài 6. if có tạo scope như & { } không?

~~~powershell
$LessonFlag = 'before'
if ($true) { $LessonFlag = 'after' }
$LessonFlag
~~~

**Đáp án:** thường là <code>after</code>. Khối <code>if</code> không tạo scope con như lời gọi script block bằng <code>&</code> trong ví dụ.

### Bài 7. Object có thể thay đổi qua tham chiếu?

~~~powershell
$LessonObj = [pscustomobject]@{ Value = 0 }
& { $LessonObj.Value = 9 }
$LessonObj.Value
~~~

**Đáp án:** có thể là <code>9</code>, vì thay property của cùng object reference. Điều này khác gán lại biến local, và không có nghĩa object được tự chia sẻ xuyên process.

### Bài 8. $env: có bị rollback khi function return?

~~~powershell
function Set-LessonMode {
    $env:LESSON_SAMPLE_MODE = 'on'
}
Set-LessonMode
$env:LESSON_SAMPLE_MODE
Remove-Item Env:LESSON_SAMPLE_MODE -ErrorAction SilentlyContinue
~~~

**Đáp án:** thường in <code>on</code> sau function, vì environment process-wide. Function scope kết thúc **không tự revert** một environment variable.

### Bài 9. Biến PowerShell và environment khác type

~~~powershell
$LessonNum = 10
$env:LESSON_NUM = [string]$LessonNum

$LessonNum.GetType().Name
$env:LESSON_NUM.GetType().Name

Remove-Item Env:LESSON_NUM -ErrorAction SilentlyContinue
~~~

**Đáp án:** một giá trị là kiểu số như <code>Int32</code>; environment value đọc lại là <code>String</code>. Không truyền object PowerShell bằng env rồi kỳ vọng giữ type/reference.

### Bài 10. Hai process thấy environment khác nhau

Một PowerShell cha tạo child A khi <code>$env:MODE = 'old'</code>, sau đó đổi parent thành <code>new</code> rồi tạo child B.

**Đáp án:** A thường giữ <code>old</code>, B thường nhận <code>new</code>. Cùng machine/account không làm environment blocks tự đồng bộ.

### Bài 11. User PATH có phải Process PATH?

~~~powershell
[Environment]::GetEnvironmentVariable('Path','User')
[Environment]::GetEnvironmentVariable('Path','Process')
~~~

**Câu hỏi:** hai giá trị có bắt buộc giống nhau không?

**Đáp án:** không. Process PATH có thể được launcher/OS tạo từ nhiều nguồn rồi chỉnh lại; User PATH là cấu hình bền vững của account trên Windows.

### Bài 12. Job nhận biến nào?

~~~powershell
$LessonMessage = 'hello'
$job = Start-Job -ScriptBlock {
    param($message)
    "Got: $message"
} -ArgumentList $LessonMessage

Wait-Job $job | Out-Null
Receive-Job $job
Remove-Job $job
~~~

**Đáp án:** job nhận <code>hello</code> qua **argument** explicit. Không cần đặt <code>$global:LessonMessage</code> trong job và không nên phụ thuộc job tự lookup biến ở process parent.

### Bài 13. ThreadJob là process mới?

**Câu hỏi:** <code>Start-ThreadJob</code> chạy ở thread/runspace khác thì <code>$PID</code> có nhất thiết khác parent không?

**Đáp án:** không. ThreadJob thường dùng runspace khác **trong cùng process**, nên PID có thể giống, nhưng session state/scope khác. Nếu thread jobs cùng sửa env của process, có race.

### Bài 14. $using: có phải environment variable?

**Câu hỏi:** dùng <code>$using:Label</code> trong <code>Start-Job</code> có làm mọi executable khác nhìn thấy <code>LABEL</code> trong environment không?

**Đáp án:** không. <code>$using:</code> là cơ chế tham chiếu/chuyển giá trị cho một số ngữ cảnh PowerShell job/remoting/parallel. Native executables cần environment/argv/stdin riêng.

### Bài 15. $script: trong module và caller

**Câu hỏi:** một module có <code>$script:Count=2</code>. Caller cũng có <code>$script:Count=100</code>. Có chắc đây là một biến dùng chung không?

**Đáp án:** không. Module có session state/module scope riêng. Dùng API module để giao tiếp; không suy trùng tên là cùng state.

### Bài 16. PATH ở Windows và Linux

**Câu hỏi:** một script chạy PowerShell trên Linux gán <code>$env:Path = '...'</code> rồi kỳ vọng tool lookup đổi theo <code>PATH</code>. Tại sao có thể sai?

**Đáp án:** Unix environment names phân biệt hoa/thường; hệ OS và shell thường sử dụng <code>PATH</code>, không phải tên <code>Path</code>. Trên Windows, tên thường được xử lý không phân biệt case.

### Bài 17. Get-Command khác where.exe

**Câu hỏi:** vì sao <code>Get-Command tool</code> có thể tìm một function nhưng <code>where.exe tool</code> không trả cùng kết quả?

**Đáp án:** Get-Command có command lookup của PowerShell, còn where.exe tìm file/executable theo cách riêng của Windows. Không suy từ một kết quả rằng PATH nhất định bị hỏng.

### Bài 18. Cuối function trả mấy object?

~~~powershell
function Get-LessonResult {
    Write-Output 'log'
    return 42
}
@(Get-LessonResult).Count
~~~

**Đáp án:** thường là <code>2</code>. <code>Write-Output</code> đã phát một string vào success stream; <code>return 42</code> phát thêm số. Dùng <code>Write-Verbose</code> hoặc stream logging phù hợp để không làm nhiễm dữ liệu.

### Bài 19. Vì sao không cập nhật Machine PATH để sửa một test?

**Đáp án:** Machine PATH ảnh hưởng nhiều process/user được tạo sau, có yêu cầu quyền và rủi ro PATH hijacking/trùng mục. Một test thường nên dùng env Process có scope rõ, hoặc launcher cung cấp environment riêng cho đúng child.

### Bài 20. Biến tồn tại tới khi nào?

**Câu hỏi:** phân loại vòng đời của ba giá trị:

- <code>$local:X</code> trong function.
- <code>$env:X</code> đặt trong function.
- <code>[Environment]::SetEnvironmentVariable('X','v','User')</code> trên Windows.

**Đáp án:** giá trị thứ nhất thuộc scope function; thứ hai thuộc environment của PowerShell process và có thể ảnh hưởng child tạo sau; thứ ba cập nhật cấu hình User bền vững theo API, không tự cập nhật mọi process đang chạy.
## 21. Tình huống CI: phân biệt biến scope và environment khi chạy worker

Giả sử một pipeline chạy PowerShell để kiểm tra một gói phần mềm:

- Trạng thái nội bộ dùng <code>$script:RunCount</code>.
- Một background job chạy như worker, nhận tên môi trường build.
- Native tool phía dưới có thể cần một environment variable.
- Pipeline phải giữ exit status và không làm rò biến môi trường sang các bước khác.
- Script không được sửa User/Machine PATH hoặc phụ thuộc profile của tài khoản runner.

### 21.1. Sơ đồ cách dữ liệu đi qua các ranh giới

~~~mermaid
flowchart TD
    A["PowerShell caller/runspace"] --> B["$script:RunCount: state của script"]
    A --> C["$env:LESSON_BUILD_MODE: environment Process"]
    A -->|"Start-Job + -ArgumentList"| D["PowerShell worker process"]
    C -.->|"Có thể được kế thừa"| D
    D --> E["Worker script scope và output objects riêng"]
    E -->|"Receive-Job"| A
    A --> F["Validate kết quả; trả trạng thái CI"]
~~~

**Điểm phân biệt:**

1. <code>$script:RunCount</code> không tự được serialize sang job.
2. <code>-ArgumentList</code> là đường truyền tên mode có chủ đích; worker nhận qua <code>param(...)</code>.
3. Environment Process có thể được **kế thừa khi worker được tạo**, nhưng không nên coi đây là nguồn dữ liệu duy nhất nếu runner có environment overrides.
4. Job trả output dưới dạng records/objects; caller phải nhận và kiểm tra.
5. Nếu caller tạm chỉnh environment, việc khôi phục cần diễn ra qua <code>finally</code> trên đường thực thi được hỗ trợ.

### 21.2. Script minh họa hoàn chỉnh, không sửa Registry

~~~powershell
# Chạy trong PowerShell thử nghiệm, có hỗ trợ Start-Job.
# Tên LESSON_BUILD_MODE chỉ dùng cho ví dụ này.

$name = 'LESSON_BUILD_MODE'
$hadOriginal = Test-Path "Env:$name"
$oldValue = [Environment]::GetEnvironmentVariable($name, 'Process')

$script:RunCount = 0
$job = $null

try {
    $env:LESSON_BUILD_MODE = 'test'
    $requestedMode = 'test'
    $script:RunCount++

    $job = Start-Job -ScriptBlock {
        param([string]$ModeArgument)

        [pscustomobject]@{
            ModeArgument = $ModeArgument
            ModeFromEnv  = $env:LESSON_BUILD_MODE
            WorkerPID    = $PID
            Completed    = $true
        }
    } -ArgumentList $requestedMode

    Wait-Job -Job $job | Out-Null

    $results = @(Receive-Job -Job $job -ErrorAction Stop)

    if ($job.State -ne 'Completed') {
        throw "Worker job did not complete: $($job.State)"
    }

    if ($results.Count -ne 1 -or
        $results[0].ModeArgument -ne 'test' -or
        $results[0].Completed -ne $true) {
        throw 'Worker returned an invalid result'
    }

    Write-Output "Run count in caller script: $script:RunCount"
    $results | Select-Object ModeArgument, ModeFromEnv, WorkerPID
}
finally {
    if ($null -ne $job) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }
        Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    }

    if ($hadOriginal) {
        [Environment]::SetEnvironmentVariable($name, $oldValue, 'Process')
    }
    else {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
}
~~~

**Đây là ví dụ học thuật**, không phải một CI runner production. Nó không chạy chương trình build thật, không đặt timeout, không tính retry và không có bộ điều phối nhiều workers. Kiểm tra trạng thái <code>Completed</code> chỉ là một tín hiệu về vòng đời job, **không thay thế kiểm tra lỗi nghiệp vụ và nội dung output**. Nếu script block có lỗi không kết thúc, cần thêm chiến lược thu error records và chính sách xử lý của job.

### 21.3. Tại sao không cho mọi worker cập nhật $global:RunCount?

Trong <code>Start-Job</code> out-of-process, mỗi worker có PowerShell process/session state riêng. Việc worker đặt <code>$global:RunCount=100</code> chỉ thay global **của worker**, không cập nhật global của caller.

Nếu dùng ThreadJob/runspace cùng process, những PowerShell variables cũng có thể nằm trong session states riêng. Cách đáng tin hơn là **mỗi worker trả một kết quả**, caller tổng hợp sau khi nhận đủ:

~~~powershell
$counts = @(1, 2, 3)
$sum = ($counts | Measure-Object -Sum).Sum
Write-Output "Aggregated count=$sum"
~~~

Đây chỉ là minh họa aggregation; trong workflow nhiều worker, cần đối chiếu mỗi kết quả với job/task ID và trạng thái hoàn thành.

### 21.4. Vì sao vẫn dùng argument khi env cũng được kế thừa?

- Argument làm **contract đầu vào** rõ ngay tại lời gọi worker.
- Dễ test function/worker độc lập với environment của launcher.
- Tránh đọc nhầm một biến environment cũ do CI runner service chưa refresh.
- Dễ kiểm soát schema và validation của từng task.
- Environment phù hợp với **configuration cấp process**, nhưng không nên dùng cho mọi field nghiệp vụ, đặc biệt data structures hoặc secrets nhạy cảm.

Khi child là native executable, argument truyền qua command line có rủi ro lộ thông tin trong process inspection/log; secrets phải đi theo kênh bí mật được hỗ trợ, không mặc định command-line arguments luôn kín.

## 22. Quyết định dùng variable scope, environment hay tham số?

| Nhu cầu | Thường phù hợp | Vì sao |
| --- | --- | --- |
| Tính tạm trong function | <code>$local:var</code> hoặc tham số | Không làm bẩn caller |
| Function cần dùng một state của module | <code>$script:var</code> trong module hoặc object state | Chia sẻ có kiểm soát trong module |
| Nhiều function cần trao đổi kết quả | Parameters và output objects | Rõ API, dễ test |
| Một script setup cần thêm function cho caller | Dot-source file **tin cậy** hoặc import module | Chạy trong scope hoặc module phù hợp |
| Mọi lệnh trong cùng PowerShell session cần giá trị | Global scope **chỉ khi có lý do** | Không đồng nghĩa process persistence |
| Native tool cần một giá trị cấu hình | <code>$env:VAR</code> hoặc arguments/stdin | Native tool không truy cập PS variable scope |
| Child process cần một environment riêng | Launcher explicit environment hoặc process-scoped setup | Giới hạn ảnh hưởng |
| Worker job cần data của caller | <code>-ArgumentList</code>, <code>$using:</code> trong context hỗ trợ | Ranh giới job không dùng scope lookup của parent |
| Worker song song cần dùng chung object mutable | Shared state + synchronization có thiết kế | Tránh race |
| Công cụ cần cấu hình qua nhiều phiên Windows | User/Machine env theo policy hoặc config file | Persistence khác session scope |
| Service cần thay đổi live | API reload của service hoặc restart có kiểm soát | Env không tự cập nhật tài nguyên đã tạo |
| Dữ liệu nhạy cảm | Secret store/credential mechanism | Global/env không phải kho bảo mật mặc định |
| Dữ liệu lớn hoặc có cấu trúc | JSON/file/pipe/objects qua API | Environment thường là string và có giới hạn |

### 22.1. Ưu tiên scope nhỏ nhất đủ dùng

- Biến dùng trong function: để local hoặc truyền parameter.
- Trạng thái chung nội bộ một module: dùng module scope và API rõ.
- Thông số của một native child: ưu tiên explicit child environment/arguments tùy nội dung.
- Thay đổi cần bền vững: quản lý ở nguồn cấu hình với quyền và rollback.
- Không dùng <code>$global:</code> chỉ để tránh sửa API nhận tham số.

Scope nhỏ giúp giảm coupling và giảm khả năng thay một giá trị làm hỏng lệnh khác.

## 23. Những nguyên tắc bảo mật và tính tái lập

### 23.1. Không dùng environment làm vault

Một environment variable có thể được truyền xuống child, xuất hiện trong dump/log/debugger hoặc bị công cụ chẩn đoán hiển thị. Biến <code>$global:</code> hay <code>$private:</code> cũng không phải kho bảo mật.

Không in <code>Get-ChildItem Env:</code> hoặc <code>Get-Variable</code> không lọc trong CI logs. Nếu phải chẩn đoán, chỉ ghi tên trạng thái hoặc một phần **không nhạy cảm**, không dump token/password.

### 23.2. PATH và command hijacking

Khi đặt một thư mục không tin cậy trước PATH, một executable/script trùng tên có thể được shell/native launcher chọn. Nếu job có quyền cao, hậu quả có thể nghiêm trọng.

Trước khi thay PATH:

1. Kiểm tra thư mục tồn tại và được cấp quyền ghi phù hợp.
2. Không tin thư mục writable của user khác khi chạy job đặc quyền.
3. Giữ những thành phần PATH cần thiết và tránh thêm trùng.
4. Xác minh command được chọn bằng <code>Get-Command</code>, path và version.
5. Dùng absolute path cho executable quan trọng khi có thể.
6. Thử trong process/job riêng rồi mới áp dụng phạm vi rộng.

### 23.3. Không dùng Invoke-Expression để “nạp giá trị biến”

Một chuỗi từ environment hoặc tham số có thể chứa ký tự PowerShell có ý nghĩa cú pháp. Đừng biến chuỗi chưa tin cậy thành code:

~~~powershell
# Không khuyến nghị nếu input không đáng tin:
# Invoke-Expression $env:USER_SUPPLIED_SCRIPT
~~~

Nếu nội dung là data, parse data; nếu là command, chọn executable và arguments theo API. Không cố thay lỗi scope bằng việc <code>Invoke-Expression</code> hoặc dot-source một file không tin cậy.

### 23.4. Khi chạy song song, biến môi trường có thể trở thành shared mutable state

Trong cùng OS process, thay <code>$env:NAME</code> ở một runspace có thể ảnh hưởng runspaces khác. Nếu worker A đặt một giá trị rồi worker B đặt giá trị khác, không có bảo đảm worker A sẽ đọc lại giá trị của chính nó.

Cách tốt hơn là truyền config object bất biến qua parameters hoặc tạo **process riêng với environment riêng**, khi workflow đòi cách ly thật.

### 23.5. Profile, imported modules và environment làm tác vụ thiếu tái lập

Một script chạy được trong terminal người viết nhưng lỗi trong CI có thể do:

- Profile của người viết đã import module/đặt function.
- PATH của terminal đã được chỉnh ở session, runner không có.
- Global variable tồn tại từ lệnh chạy thủ công trước đó.
- CI dùng <code>pwsh -NoProfile</code> hoặc Windows PowerShell 5.1.
- Background job chạy process khác, không có same scope state.
- WSL/Git Bash khác OS/environment/case sensitivity.
- Native tool version/encoding/argv khác giữa hai hệ.

Hãy viết **entrypoint tự đủ cấu hình được truyền rõ** và test trong fresh session/job thay vì dựa vào state tích lũy trên máy phát triển.

## 24. Checklist trước khi hoàn tất một PowerShell script

- **Biến ở tầng nào?** <code>$x</code>, <code>$script:x</code>, <code>$global:x</code> hay <code>$env:X</code>?
- **Scope hiện tại là gì?** Gọi function, script bằng <code>&</code>, dot-source hay module?
- **Hiểu shadowing:** child đọc parent nhưng gán không modifier thường tạo local.
- **Dùng Private đúng việc:** giới hạn visibility, không bảo mật secret.
- **Không nhầm AllScope với export:** chỉ là variable option trong session state.
- **Ưu tiên parameter/output:** không sửa global chỉ để truyền dữ liệu.
- **Có thể quan sát bằng Get-Variable -Scope** khi debug PowerShell variables.
- **Phân biệt module script scope với script của caller.**
- **Hiểu objects có thể chia sẻ reference trong một process/runspace phù hợp.**
- **Phân biệt success output stream với log**; không làm nhiễm dữ liệu trả về.
- **Environment là process-wide**, không rollback khi function return.
- **Xem đúng OS:** Windows environment names thường không phân biệt case; Unix thì có.
- **Giá trị env thường là chuỗi**, không giữ type của PSCustomObject.
- **Child mới kế thừa environment theo launcher**, nhưng không nhận PowerShell globals.
- **Child đã sống không tự cập nhật env khi parent đổi.**
- **Start-Job và ThreadJob có ranh giới khác nhau:** process vs runspace.
- **$using: là cơ chế chuyển/tham chiếu giá trị trong ngữ cảnh hỗ trợ**, không phải global/environment.
- **Remote có session và PATH riêng**, không tự đồng bộ local variables.
- **Phân biệt Process/User/Machine** khi dùng Windows Registry environment.
- **Không coi WM_SETTINGCHANGE là phép sửa mọi process đang chạy.**
- **Không nhầm $PATH với $env:PATH** khi cấu hình command lookup.
- **Có try/finally nếu tạm đổi environment Process**, và lưu/khôi phục đúng trạng thái ban đầu.
- **Cẩn trọng race khi nhiều runspaces cùng sửa $env:** không dùng process env làm thread-local config.
- **Không dump secrets/entire environment** lên log hoặc ticket.
- **Xác minh native exit status** bằng <code>$LASTEXITCODE</code> đúng thời điểm.
- **Kiểm thử cả Windows PowerShell 5.1 và PowerShell 7+** nếu project tuyên bố hỗ trợ cả hai.
- **Dùng NoProfile trong automation khi thích hợp**, nhưng biết environment từ launcher vẫn được kế thừa.
- **Có đường rollback khi sửa User/Machine**, không sửa PATH toàn máy để cứu một test nhỏ.

---

**Ghi nhớ:** Trong PowerShell, **phạm vi biến** (<code>Local</code>, <code>Script</code>, <code>Global</code>, <code>Private</code> và các options như <code>AllScope</code>) quyết định nơi một **PowerShell variable** được nhìn thấy và sửa trong session state. Ngược lại, <code>$env:NAME</code> truy cập **environment block của OS process**: các scope PowerShell trong cùng process có thể tác động tới nó, còn child process thường nhận bản sao khi được khởi chạy. Một <code>$global:Name</code> không tự đi sang CMD, <code>pwsh</code> mới, background job hay remote machine; <code>$using:</code> cũng không biến nó thành environment. Trên Windows, cấu hình environment **User/Machine** là tầng bền vững khác với Process và không tự cập nhật mọi app đã chạy. Để tự động hóa an toàn, hãy **dùng scope nhỏ nhất, truyền data qua API/parameters rõ ràng, kiểm soát environment của child, giữ PATH tin cậy, xử lý lỗi/cleanup và kiểm chứng trong đúng process/runspace/OS**.