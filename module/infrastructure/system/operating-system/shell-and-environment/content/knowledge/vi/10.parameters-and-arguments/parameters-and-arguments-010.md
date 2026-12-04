# Khác biệt theo phiên bản PowerShell khi gọi chương trình native

## 1. Bối cảnh: cùng cú pháp, argv có thể khác nhau

Một script PowerShell chạy tốt với PowerShell 7.4 nhưng thất bại khi chạy bằng Windows PowerShell 5.1. Người viết lệnh muốn truyền ba giá trị: tên chứa dấu cách, chuỗi rỗng và nhãn có dấu nháy kép bên trong:

~~~powershell
$tool = 'C:\Tools\demo.exe'
$arguments = @('--name', 'Lan Anh', '--optional', '', '--label', 'a"b')
& $tool @arguments
~~~

Tại lớp PowerShell, mảng chứa **sáu giá trị** với ranh giới rõ ràng. Nhưng khi PowerShell gọi một **chương trình native** (file thực thi độc lập), nó phải chuyển những giá trị đó sang cơ chế khởi chạy tiến trình của hệ điều hành. Cách chuyển đổi đã thay đổi giữa các phiên bản PowerShell, đặc biệt đối với **đối số rỗng** và **dấu nháy kép nằm trong dữ liệu**.

Trong chương **Tham số và đối số** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, chủ đề này giúp bạn kiểm soát cách shell truyền tham số, phân biệt quoting và argv, xác định đúng chương trình trên PATH, xử lý luồng vào/ra và mã thoát, từ đó viết script Bash/PowerShell an toàn và dễ kiểm tra.

Sau bài này, bạn có thể:

- Phân biệt Windows PowerShell 5.1 với PowerShell 7.0–7.2 và PowerShell 7.3 trở lên về cơ chế gọi chương trình native.
- Hiểu vai trò của <code>$PSNativeCommandArgumentPassing</code> cùng ba chế độ <code>Legacy</code>, <code>Standard</code>, <code>Windows</code>.
- Xác định đúng thứ tự xử lý: PowerShell parse cú pháp, tạo giá trị, chuyển sang native process, rồi chương trình đích nhận đối số.
- Kiểm tra những ca khó: chuỗi rỗng, dấu cách, dấu nháy nhúng, đường dẫn Windows và wrapper CMD/batch.
- Dùng call operator <code>&amp;</code>, mảng và splatting thay cho ghép chuỗi lệnh.
- Thu mã thoát native chính xác để CI hoặc script cấp trên nhận được kết quả đáng tin cậy.

## 2. Chương trình native khác cmdlet như thế nào?

Trong PowerShell, các lệnh có thể thuộc nhiều loại:

| Loại lệnh | Ví dụ | Cách tham số được xử lý |
| --- | --- | --- |
| **Cmdlet** | <code>Get-ChildItem -LiteralPath ...</code> | PowerShell tự bind tham số theo tên, vị trí, kiểu dữ liệu |
| **Function** | Hàm có khối <code>param(...)</code> | PowerShell bind giá trị vào tham số của hàm |
| **Script PowerShell** | <code>&amp; ./build.ps1 -Mode Release</code> | PowerShell xử lý script và tham số theo ngữ nghĩa PowerShell |
| **Ứng dụng native** | <code>git.exe</code>, <code>python.exe</code>, <code>git</code> trên Unix | PowerShell phải gọi một tiến trình bên ngoài và truyền đối số qua ranh giới hệ điều hành |
| **Wrapper CMD/batch** | <code>tool.cmd</code>, <code>build.bat</code> | Có thể đi qua cơ chế <code>cmd.exe</code> và parser của batch |

Ví dụ gọi cmdlet:

~~~powershell
Get-ChildItem -LiteralPath './data[backup].txt'
~~~

Ví dụ gọi chương trình native (giả sử có Git):

~~~powershell
git --version
$code = $LASTEXITCODE
Write-Output "ExitCode=$code"
~~~

Với cmdlet, ký hiệu <code>-LiteralPath</code> được PowerShell nhận diện và bind như một tham số có nghĩa. Với Git, giá trị <code>--version</code> là **đối số truyền cho chương trình Git**, rồi Git tự quyết định cách hiểu nó.

Đừng giả định rằng cách xử lý dấu nháy, đối số rỗng và lỗi của cmdlet cũng áp dụng hoàn toàn cho ứng dụng native.

### 2.1. Bốn lớp trong quá trình gọi native

~~~mermaid
flowchart TD
    A["Văn bản lệnh PowerShell"] --> B["Parser và expansion của PowerShell"]
    B --> C["Các giá trị đối số"]
    C --> D["Cơ chế native argument passing theo phiên bản"]
    D --> E{"Hệ điều hành"}
    E -->|Windows| F["Chuỗi command line và parser của chương trình đích"]
    E -->|Linux/macOS| G["argv theo cơ chế tạo tiến trình Unix"]
    F --> H["Chương trình nhận đối số thực tế"]
    G --> H
~~~

Trên Unix, hệ thống tạo tiến trình thông thường truyền mảng argv. Trên Windows, API tạo tiến trình phổ biến nhận một **chuỗi command line**, sau đó runtime hoặc ứng dụng đích có thể tự diễn giải chuỗi đó thành argv. Vì các chương trình Windows không bắt buộc dùng một parser duy nhất, cùng một chuỗi command line có thể được giải thích khác nhau ở các chương trình khác nhau.

Do đó, **đọc lệnh từ phía người gọi không đủ**. Cách chắc chắn nhất là quan sát **số lượng và giá trị đối số ở phía chương trình đích**.

## 3. Nhận diện đúng phiên bản đang chạy

Trên Windows, có thể cài đồng thời Windows PowerShell 5.1 và PowerShell 7.x:

| Thành phần | Windows PowerShell 5.1 | PowerShell 7.x |
| --- | --- | --- |
| Lệnh khởi chạy thường dùng | <code>powershell.exe</code> | <code>pwsh.exe</code> trên Windows; <code>pwsh</code> trên Unix |
| Edition thường gặp | <code>Desktop</code> | <code>Core</code> |
| Môi trường phổ biến | Hệ thống Windows cũ và tác vụ tương thích | Windows, Linux, macOS |
| Cơ chế native argument passing mới từ 7.3 | Không hỗ trợ như một tính năng mặc định | Hỗ trợ ở các bản 7.3 trở lên |

Kiểm tra ngay trong phiên đang gặp lỗi:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSHOME
~~~

Một số phiên bản PowerShell còn cung cấp thông tin hệ điều hành qua <code>$PSVersionTable.OS</code>. Không nên chỉ nhìn prompt hoặc tên terminal để suy ra phiên bản: Windows Terminal chỉ là ứng dụng terminal và có thể chứa nhiều loại shell.

Tìm chương trình thực tế đang có trong PATH:

~~~powershell
Get-Command powershell.exe -ErrorAction SilentlyContinue
Get-Command pwsh -ErrorAction SilentlyContinue
Get-Command git -CommandType Application -All -ErrorAction SilentlyContinue
~~~

Nếu Git hoặc PowerShell 7 chưa được cài, những lệnh kiểm tra đó có thể không trả ứng viên tương ứng. Đây là trạng thái bình thường, không phải bằng chứng phần mềm tự động dùng phiên bản còn lại.

## 4. Bản đồ khác biệt theo phiên bản PowerShell

| Phiên bản | Cơ chế cần lưu ý | Đối số rỗng và dấu nháy nhúng |
| --- | --- | --- |
| **Windows PowerShell 5.1** | **Legacy** | Có thể không được bảo toàn chính xác khi truyền cho native process |
| **PowerShell 6.x, 7.0–7.2** | Chủ yếu hành vi tương thích cũ; một số cải tiến từng xuất hiện dưới dạng thử nghiệm | Không mặc định kỳ vọng tính năng ổn định như 7.3+ |
| **PowerShell 7.3+ trên Linux/macOS** | Mặc định thường là **Standard** | Cơ chế cải tiến bảo toàn ranh giới đối số tốt hơn |
| **PowerShell 7.3+ trên Windows** | Mặc định thường là **Windows** | Cải tiến cho nhiều file thực thi, nhưng có nhánh tương thích Legacy cho một số loại chương trình |

**PowerShell 7.3** là mốc quan trọng vì cơ chế truyền native arguments cải tiến trở thành hành vi ổn định, điều khiển bằng <code>$PSNativeCommandArgumentPassing</code>. Không nên gom mọi phiên bản PowerShell 7 vào cùng một nhóm rồi khẳng định hành vi giống hệt nhau.

Có ba biến số độc lập:

1. **Phiên bản PowerShell** đang gọi.
2. **Nền tảng** Windows hoặc Linux/macOS.
3. **Loại chương trình đích**, ví dụ file <code>.exe</code> thông thường hay wrapper <code>.cmd</code>.

Cùng một lời gọi có thể thay đổi kết quả khi thay một trong ba biến số này.

## 5. Windows PowerShell 5.1 và cơ chế Legacy

Cơ chế Legacy tạo ra những vấn đề quen thuộc khi cần bảo toàn giá trị có **dấu nháy kép literal** hoặc **đối số rỗng**.

Xét mảng:

~~~powershell
$values = @('one two', '', 'a"b')
Write-Output "So phan tu trong PowerShell: $($values.Count)"
~~~

Mảng chứa ba phần tử. Khi chuyển mảng này cho một chương trình native trong Windows PowerShell 5.1, chương trình có thể **không nhận đủ cả ba giá trị nguyên vẹn**. Một số tình huống có thể khiến chuỗi rỗng biến mất hoặc dấu nháy nhúng không được giữ đúng.

Điều này khác với **word splitting** của Bash. PowerShell không tự tách giá trị biến chuỗi thành nhiều đối số chỉ vì nó chứa dấu cách theo cơ chế IFS của Bash. Vấn đề xuất hiện ở **bước chuyển từ các giá trị PowerShell sang cách gọi native** và ở cách chương trình đích parse command line.

### 5.1. Không phải mọi dấu cách đều gây thất bại

~~~powershell
$name = 'Lan Anh'
& $exe --name $name
~~~

Trong nhiều trường hợp, ngay cả cơ chế Legacy vẫn có thể truyền đúng giá trị <code>Lan Anh</code>. Không nên từ một ví dụ dấu cách suy ra rằng mọi đối số native ở phiên bản cũ đều sai, cũng không nên từ một ví dụ thành công suy ra chuỗi rỗng và dấu nháy nhúng đều được bảo toàn.

### 5.2. Vì sao mẹo escape cũ có thể hỏng ở bản mới?

Một số script cũ chèn thêm dấu nháy kép hoặc dấu gạch chéo ngược để thích nghi với việc tạo chuỗi command line của Windows. Chúng có thể phụ thuộc vào đồng thời:

- Hành vi Legacy của Windows PowerShell 5.1.
- Cách runtime của chương trình đích diễn giải dấu nháy và dấu gạch chéo ngược.
- Việc có hoặc không đi qua <code>cmd.exe</code>.
- Số lớp shell đã phân tích chuỗi trước khi đến chương trình cuối.

Một mẹo hoạt động với một file <code>.exe</code> có thể không phù hợp cho file <code>.cmd</code> hoặc khi chuyển sang PowerShell 7.3+.

Khi xây dựng code mới, ưu tiên mô tả đối số bằng **mảng**, kiểm tra thực tế argv ở đích và chỉ duy trì mẹo escape phiên bản cũ khi có yêu cầu tương thích rõ ràng.

## 6. PowerShell 7.3+ và PSNativeCommandArgumentPassing

Trong PowerShell 7.3 trở lên, biến:

~~~powershell
$PSNativeCommandArgumentPassing
~~~

điều khiển cơ chế truyền đối số cho lệnh native. Các giá trị chính:

| Giá trị | Ý nghĩa |
| --- | --- |
| <code>Legacy</code> | Dùng cách truyền đối số kiểu cũ, phục vụ tương thích |
| <code>Standard</code> | Dùng cơ chế cải tiến nhằm giữ chuỗi rỗng, dấu nháy nhúng và ranh giới đối số |
| <code>Windows</code> | Trên Windows, dùng cơ chế cải tiến khi phù hợp nhưng chuyển sang Legacy cho một số trường hợp tương thích như batch/CMD |

Mặc định thông thường từ PowerShell 7.3+:

- **Windows:** <code>Windows</code>.
- **Linux/macOS:** <code>Standard</code>.

Không áp các mặc định này cho Windows PowerShell 5.1. Bản 5.1 không cung cấp cùng cấu hình mới một cách mặc định.

### 6.1. Kiểm tra chế độ trên phiên hiện tại

~~~powershell
Write-Output "Version: $($PSVersionTable.PSVersion)"

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Passing mode: $PSNativeCommandArgumentPassing"
} else {
    Write-Output 'Can kiem tra native arguments theo co che phien ban cu.'
}
~~~

Kiểm tra phiên bản trước khi dựa vào biến cấu hình mới giúp script không vô tình giả định tính năng không có trên host cũ.

### 6.2. Thay đổi tạm và khôi phục chế độ

Với PowerShell 7.3+:

~~~powershell
$previousMode = $PSNativeCommandArgumentPassing

try {
    $PSNativeCommandArgumentPassing = 'Standard'
    & $exe @arguments
    $exitCode = $LASTEXITCODE
}
finally {
    $PSNativeCommandArgumentPassing = $previousMode
}
~~~

Trong ví dụ, <code>$exe</code> và <code>$arguments</code> giả định đã được khai báo. <code>try/finally</code> bảo đảm khôi phục chế độ ngay cả khi có exception.

**Không nên ép mọi job Windows sang Standard** mà chưa kiểm tra phần mềm đích. Một số wrapper cần hành vi Legacy hoặc có parser command line riêng.

### 6.3. Windows mode không phải Standard mode với tên khác

Chế độ <code>Windows</code> được thiết kế để cân bằng **cải tiến** và **tương thích ứng dụng Windows**. Với một số kiểu file và ứng dụng, đặc biệt khi đi qua <code>cmd.exe</code>, <code>.bat</code> hoặc <code>.cmd</code>, PowerShell có thể chọn cách truyền tương thích Legacy.

Vì vậy, dù lời gọi nhìn giống nhau, hai file dưới đây không nhất thiết đi qua cùng đường truyền argv:

~~~powershell
& 'C:\Tools\tool.exe' '--label' 'a"b'
& 'C:\Tools\tool.cmd' '--label' 'a"b'
~~~

Các đường dẫn chỉ minh họa; không chạy được nếu chưa có file tương ứng. Ngoài các trường hợp phổ biến trên, PowerShell có cơ chế tương thích riêng cho một số ứng dụng Windows khác. Hãy kiểm tra trên phiên bản thực tế trước khi dựa vào một danh sách cố định.

## 7. Kiểm chứng bằng chương trình in argv

Đừng chỉ nhìn log của PowerShell hoặc chuỗi lệnh đã ghép. Hãy dùng chương trình có thể in **chính xác danh sách đối số nó nhận**.

Nếu máy có Python:

~~~powershell
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'one two' 'a"b'
$code = $LASTEXITCODE
Write-Output "ExitCode=$code"
~~~

Trong môi trường bảo toàn argv như mong muốn, Python sẽ in danh sách tương đương:

~~~text
['', 'one two', 'a"b']
~~~

Ở cơ chế Legacy, kết quả có thể khác: chuỗi rỗng có thể mất hoặc dấu nháy kép trong <code>a"b</code> có thể bị thay đổi. Đây là **thí nghiệm cần quan sát**, không phải kết quả đã đo được trên mọi runtime.

Nếu máy chưa cài Python, có thể thay bằng bất kỳ tiện ích **in argv thật** nào mà môi trường của bạn cung cấp; đừng suy luận kết quả khi công cụ thử chưa chạy.

### 7.1. So sánh các chế độ trên Windows PowerShell 7.3+

~~~powershell
$previousMode = $PSNativeCommandArgumentPassing

try {
    foreach ($mode in @('Legacy', 'Standard', 'Windows')) {
        $PSNativeCommandArgumentPassing = $mode
        Write-Output "=== $mode ==="
        python -c 'import sys; print(repr(sys.argv[1:]))' '' 'one two' 'a"b'
        Write-Output "ExitCode=$LASTEXITCODE"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $previousMode
}
~~~

Ví dụ này dành cho **PowerShell 7.3+ trên Windows** có Python. Trên Linux/macOS, trọng tâm là so sánh <code>Legacy</code> với <code>Standard</code>, thay vì giả định Windows mode có cùng ngữ nghĩa.

### 7.2. Những gì cần ghi lại từ thí nghiệm

| Trường hợp | Mong muốn ở phía ứng dụng |
| --- | --- |
| <code>''</code> | Một đối số tồn tại nhưng có độ dài 0 |
| <code>'one two'</code> | Một đối số chứa dấu cách ở giữa |
| <code>'a"b'</code> | Một đối số chứa dấu nháy kép literal |
| Tên file có dấu cách | Một đường dẫn, không bị tách thành hai đối số |
| Chuỗi Unicode | Nội dung ký tự đúng, không bị hỏng encoding |

Thử trước với một chương trình native trực tiếp, sau đó mới thử lại qua wrapper <code>.cmd</code> nếu dự án thật sự dùng wrapper đó. Hai kết quả có thể khác nhau vì đường đi qua parser của CMD/batch.

## 8. Quoting đúng ở PowerShell vẫn chưa giải quyết mọi vấn đề

Để truyền đối số native, ta cần phân biệt hai câu hỏi:

1. **PowerShell tạo ra chuỗi giá trị nào?** Đây là nhiệm vụ của quoting, nội suy biến và phân tích cú pháp PowerShell.
2. **Chương trình native nhận được chuỗi nào?** Đây là nhiệm vụ của cơ chế truyền đối số theo phiên bản/nền tảng và parser phía ứng dụng đích.

### 8.1. Single quote và double quote của PowerShell

~~~powershell
$name = 'Lan Anh'
Write-Output 'Hello $name'
Write-Output "Hello $name"
~~~

Dòng dùng single quote in literal <code>Hello $name</code>; dòng dùng double quote nội suy biến thành <code>Hello Lan Anh</code>.

Để tạo giá trị có một dấu nháy kép nằm bên trong, single quote thường dễ hiểu:

~~~powershell
$label = 'a"b'
Write-Output $label
~~~

Biến <code>$label</code> có đúng ba ký tự: <code>a</code>, <code>"</code>, <code>b</code>. Nếu truyền cho ứng dụng native:

~~~powershell
& $exe '--label' $label
~~~

PowerShell đã tạo một **giá trị dữ liệu** đúng ở phía caller. Tuy nhiên, Windows PowerShell 5.1 vẫn có thể thay đổi dấu nháy khi chuyển giá trị đó đến native process. Đừng đánh đồng “<code>Write-Output</code> in đúng” với “ứng dụng native nhận đúng”.

### 8.2. Escape bằng backtick, không phải backslash của Bash

Ký tự escape chính của PowerShell là **backtick**. Trong double-quoted string, nó có thể bảo vệ dấu nháy kép:

~~~powershell
$label = "a`"b"
Write-Output $label
~~~

Sau khi viết bằng cú pháp PowerShell, biến vẫn có nội dung <code>a"b</code>. Dấu backtick trước dấu nháy đóng vai trò **escape của parser PowerShell**, không phải một bảo đảm mới về serializer argv cho ứng dụng native.

Để đặt dấu nháy đơn literal trong một single-quoted string của PowerShell, hãy lặp đôi dấu nháy đơn:

~~~powershell
$label = 'It''s ready'
Write-Output $label
~~~

Không sao chép cơ học cú pháp <code>\"</code> của Bash để escape dấu nháy trong PowerShell. Đồng thời, trên Windows, dấu gạch chéo ngược trong đường dẫn thường là **dữ liệu đường dẫn**, không phải ký tự escape của PowerShell.

### 8.3. Khi có nhiều lớp shell, mỗi lớp có parser riêng

Ví dụ một công cụ được gọi qua chuỗi:

~~~text
PowerShell
  → cmd.exe /c
    → tool.cmd
      → mytool.exe
        → parser tham số của mytool
~~~

Một chuỗi đã được PowerShell quote đúng vẫn có thể đi qua **parser CMD**, **batch expansion** hoặc quy tắc khác của ứng dụng cuối. Các ký tự như <code>%</code>, dấu mũ, dấu nháy và dấu cách có thể bị xử lý thêm.

Nếu không thực sự cần wrapper, ưu tiên gọi file native cuối bằng đường dẫn rõ ràng. Khi phải đi qua CMD/batch, hãy viết thí nghiệm argv cho **đúng đường dẫn thực thi thực tế**, không chỉ thử file <code>.exe</code> riêng.

## 9. Call operator và mảng: cách diễn đạt ranh giới tham số

### 9.1. Lưu đường dẫn chương trình riêng với đối số

~~~powershell
$exe = 'C:\Program Files\Demo Tool\demo.exe'
& $exe '--version'
~~~

Call operator <code>&amp;</code> gọi chương trình theo giá trị chuỗi của <code>$exe</code>. Đường dẫn có dấu cách được lưu như **một giá trị**; không cần nhúng thêm dấu quote vào nội dung đường dẫn.

Không nên làm:

~~~powershell
$commandLine = 'C:\Program Files\Demo Tool\demo.exe --version'
# & $commandLine khong tu tach thanh exe va --version.
~~~

Toán tử <code>&amp;</code> **không tự phân tích một chuỗi dài** thành tên executable và các đối số. Để gọi đúng, hãy tách chương trình khỏi dữ liệu argv ngay từ đầu.

### 9.2. Dùng mảng và splatting thay cho chuỗi ghép

~~~powershell
$exe = 'C:\Tools\demo.exe'
$argv = @('--name', 'Lan Anh', '--label', 'a"b', '--optional', '')
& $exe @argv
$exitCode = $LASTEXITCODE
~~~

Mỗi phần tử của <code>$argv</code> mô tả một đối số mong muốn. Trong môi trường PowerShell 7.3+ với cơ chế phù hợp, đây là cách thường dễ bảo toàn các giá trị nhất.

**Giới hạn không nên bỏ qua:** mảng và splatting bảo toàn **cấu trúc trong PowerShell**, nhưng không nâng cấp cơ chế Legacy ở Windows PowerShell 5.1. Nếu phải hỗ trợ 5.1, hãy chạy một công cụ in argv để xác minh những giá trị khó.

### 9.3. Đừng nhầm dấu -- của CLI với token --% của PowerShell

Một số ứng dụng native tuân theo quy ước <code>--</code> để kết thúc phần tùy chọn, giúp tên file bắt đầu bằng dấu trừ không bị hiểu là option:

~~~powershell
$argv = @('--', '-report.txt')
& $exe @argv
~~~

Đây là **quy ước do chương trình đích hỗ trợ**, không phải cơ chế sửa native argument passing của PowerShell. Không phải mọi ứng dụng đều nhận <code>--</code> theo cùng cách.

Token <code>--%</code> của PowerShell lại có chức năng khác, được trình bày ở phần sau.

### 9.4. Tránh Invoke-Expression với đầu vào động

Không tạo một chuỗi mã lệnh từ dữ liệu người dùng rồi gọi:

~~~powershell
# Khong nen:
# Invoke-Expression "$exe --name $userInput"
~~~

Cách đó làm dữ liệu có thể bị **phân tích lại thành cú pháp PowerShell**, tăng rủi ro command injection, khó escape và khó kiểm tra ranh giới đối số. Hãy gọi trực tiếp:

~~~powershell
& $exe '--name' $userInput
~~~

Việc truyền dữ liệu bằng đối số theo cấu trúc là một lớp phòng vệ quan trọng. Vẫn cần kiểm tra đường dẫn executable, quyền truy cập và những quy tắc riêng của ứng dụng đích.

## 10. Token --% trên Windows: công dụng và ranh giới

PowerShell có token **stop-parsing** <code>--%</code> dành cho những ngữ cảnh native trên Windows. Token này yêu cầu PowerShell ngừng diễn giải phần văn bản theo sau bằng cú pháp PowerShell thông thường trong phạm vi được hỗ trợ.

Ví dụ minh họa cấu trúc, chỉ chạy nếu thực sự có công cụ tương ứng:

~~~powershell
my-native-tool.exe --% /pattern:"a&b" /literal:$value
~~~

Token này có thể hữu ích với ứng dụng Windows đòi hỏi một chuỗi cú pháp phức tạp mà PowerShell bình thường dễ diễn giải khác mong muốn.

**Tuy nhiên, <code>--%</code> không phải giải pháp tổng quát:**

- Nó chủ yếu dùng cho những trường hợp native trên Windows, không phải phương án di động sang Linux/macOS.
- Không hỗ trợ nội suy biến PowerShell ở phần bị dừng phân tích như cú pháp bình thường; điều đó khiến việc truyền dữ liệu động kém linh hoạt.
- Một số mẫu biến môi trường Windows kiểu <code>%NAME%</code> vẫn có cách mở rộng riêng trong ngữ cảnh stop-parsing.
- Nó không vô hiệu hóa parser của CMD, batch hoặc ứng dụng native ở những lớp tiếp theo.
- Nó không biến chương trình native thành cmdlet có parameter binding PowerShell.

Đối với script tự động hóa cần bảo trì lâu dài, mảng argv và cơ chế native passing thích hợp thường dễ kiểm tra hơn. Chỉ dùng <code>--%</code> khi bạn đã hiểu hợp đồng cụ thể của công cụ Windows đang gọi.

## 11. Start-Process không tự động bảo toàn argv giống splatting

PowerShell có cmdlet <code>Start-Process</code> để tạo tiến trình, có thể đợi hoàn tất và nhận về đối tượng tiến trình:

~~~powershell
$process = Start-Process -FilePath 'C:\Tools\demo.exe' -ArgumentList '--version' -Wait -PassThru
Write-Output "ExitCode=$($process.ExitCode)"
~~~

Ví dụ dành cho môi trường có executable tương ứng.

Điều dễ hiểu nhầm là tham số <code>-ArgumentList</code>. Trên những phiên bản phổ biến, nếu truyền **mảng chuỗi**, cmdlet có thể **nối các phần tử bằng dấu cách** để tạo một chuỗi command line. Vì vậy:

~~~powershell
$argv = @('--name', 'Lan Anh')
# Start-Process -FilePath $exe -ArgumentList $argv
~~~

không mặc nhiên bảo đảm ứng dụng native nhận đúng **hai** đối số <code>--name</code> và <code>Lan Anh</code>. Người viết vẫn phải xét cách tạo chuỗi, quoting và parser ở phía ứng dụng đích.

So sánh mục tiêu:

| Nhu cầu | Cách tiếp cận thường phù hợp |
| --- | --- |
| Gọi ứng dụng ngay, giữ ranh giới đối số | <code>&amp; $exe @argv</code> trên môi trường native passing phù hợp |
| Khởi chạy và quản lý tiến trình riêng | <code>Start-Process</code> với <code>-Wait</code>, <code>-PassThru</code> khi cần |
| Chạy nền và đọc trạng thái tiến trình | Chọn cơ chế job/process phù hợp, lập kế hoạch log và chờ |
| Truyền đối số phức tạp qua Start-Process | Đọc hợp đồng <code>-ArgumentList</code> và kiểm chứng argv ở chương trình đích |

Không dùng <code>Start-Process</code> chỉ vì tưởng rằng nó tự sửa mọi lỗi quoting của Windows PowerShell 5.1.

## 12. PowerShell cha gọi PowerShell con: -File và -Command

Khi gọi <code>pwsh</code> hoặc <code>powershell.exe</code> từ một shell khác, có thể có **hai tầng phân tích**:

1. Shell cha truyền đối số tới chương trình PowerShell con.
2. Chương trình PowerShell con đọc tham số khởi chạy và file script hoặc đoạn mã được yêu cầu.

Ví dụ gọi file script:

~~~powershell
pwsh -NoProfile -File ./build.ps1 -Configuration 'Release'
$exitCode = $LASTEXITCODE
~~~

Lệnh chỉ chạy khi file <code>build.ps1</code> tồn tại. <code>-File</code> thường đơn giản hơn khi script đã có tham số được định nghĩa rõ.

Ví dụ yêu cầu shell con thực thi đoạn mã:

~~~powershell
pwsh -NoProfile -Command 'Write-Output "Hello from child"'
$exitCode = $LASTEXITCODE
~~~

Với <code>-Command</code>, PowerShell con cần **phân tích cú pháp mã lệnh**. Nếu ghép đầu vào không tin cậy vào chuỗi mã này, bạn tạo thêm tầng rủi ro quoting và injection. Truyền dữ liệu qua tham số script thường dễ kiểm soát hơn.

**Lưu ý host:** một câu lệnh viết cho PowerShell không thể sao chép nguyên xi sang CMD hoặc Bash rồi mặc định giữ cùng ý nghĩa. Dấu quote của shell **cha** được xử lý theo quy tắc của chính shell đó trước khi chương trình con nhận dữ liệu.

## 13. Exit code, stderr và $LASTEXITCODE

Gọi đúng chương trình và truyền đủ argv không bảo đảm nó thành công. Ứng dụng native vẫn có thể thất bại do file thiếu, quyền truy cập, cấu hình PATH, giá trị tham số không hợp lệ hoặc lỗi nghiệp vụ.

~~~powershell
& $exe @argv
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    throw "Native tool failed with exit code $exitCode"
}
~~~

<code>$LASTEXITCODE</code> cho biết mã thoát của chương trình native thích hợp vừa được gọi. Hãy lưu ngay sau lời gọi trước khi chạy native command khác.

Phân biệt:

- **stdout:** dữ liệu ứng dụng xuất ra bình thường.
- **stderr:** luồng chẩn đoán, lỗi hoặc cảnh báo theo quy ước chương trình.
- **exit code:** số nguyên biểu thị trạng thái kết thúc của tiến trình.
- **<code>$?</code>:** Boolean phản ánh trạng thái thành công gần nhất theo PowerShell; không thay thế cho mã lỗi native cụ thể.

Một số chương trình ghi cảnh báo ra stderr nhưng vẫn trả 0. Một số chương trình trả mã khác 0 mà không ghi nhiều thông tin ra stderr. Vì vậy, không dùng riêng việc “có chữ Error trong log” để quyết định job thành công hay thất bại.

### 13.1. Lỗi native và ErrorActionPreference khác với cách truyền argv

Một số phiên bản PowerShell hiện đại có thêm biến/tùy chọn xử lý lỗi native như <code>$PSNativeCommandUseErrorActionPreference</code> khi tính năng được hỗ trợ. Tùy chọn này liên quan cách **mã thoát khác 0** tham gia vào cơ chế lỗi PowerShell; nó không đồng nghĩa với việc đổi <code>Legacy</code>/<code>Standard</code>/<code>Windows</code> cho native argv.

Đừng suy ra rằng cấu hình <code>$ErrorActionPreference</code> hoặc <code>try/catch</code> luôn thay được việc đọc <code>$LASTEXITCODE</code>. Khi viết wrapper chạy trong CI, hãy định nghĩa rõ mã nào có nghĩa thành công và mã nào cần báo lỗi.

### 13.2. Script trả mã thoát tường minh cho caller

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$ToolPath
)

& $ToolPath '--version'
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    [Console]::Error.WriteLine("Tool failed: exit code $exitCode")
    exit $exitCode
}

Write-Output 'Tool completed'
exit 0
~~~

Trong tiến trình PowerShell chạy riêng phục vụ CI/scheduler, <code>exit</code> trả trạng thái tường minh cho caller. Khi thử trong một phiên tương tác, **không dot-source script chứa <code>exit</code>** nếu bạn không muốn ảnh hưởng tới phiên đang dùng.

## 14. PATH, encoding và pipeline là những lớp lỗi riêng

### 14.1. Chương trình nào được chọn từ PATH?

~~~powershell
Get-Command git -CommandType Application -All -ErrorAction SilentlyContinue
~~~

Nếu máy cài nhiều phiên bản chương trình cùng tên, PATH hoặc một wrapper có thể làm job chọn executable không mong muốn. Khi thấy hành vi khác nhau, hãy xác định **đúng file đã được gọi** trước khi điều tra native argument passing.

~~~powershell
$exe = (Get-Command git -CommandType Application -ErrorAction Stop |
    Select-Object -First 1).Source

& $exe --version
~~~

Ví dụ chỉ chạy khi có Git. Việc gọi bằng đường dẫn cụ thể giúp giảm mơ hồ do tên trùng nhau.

### 14.2. Encoding có thể sai dù argv vẫn đúng

Một công cụ có thể nhận **đủ số đối số** nhưng ký tự tiếng Việt hoặc Unicode bị biến dạng do encoding/code page. Các phiên bản PowerShell cũng khác nhau về xử lý nội dung văn bản và chuyển hướng luồng.

Nên tách các giả thuyết:

| Hiện tượng | Lớp cần kiểm tra trước |
| --- | --- |
| Đối số rỗng biến mất | Native argument passing |
| Dấu nháy kép nhúng bị mất | Native serialization và parser ứng dụng đích |
| Chương trình không đúng phiên bản | PATH, tên file, alias/function |
| Tiếng Việt bị lỗi ký tự | Encoding và cách chương trình đích đọc dữ liệu |
| stdout/stderr trộn lẫn hoặc bị đổi nội dung | Pipeline, redirection, encoding |
| Job báo thành công dù lệnh lỗi | Exit code, <code>$LASTEXITCODE</code>, kiểm tra điều kiện |

Đừng đổi đồng thời encoding, PATH và native passing mode khi chưa có phép thử tối thiểu chứng minh nguyên nhân.

### 14.3. Pipeline đối tượng khác luồng stdin/stdout native

~~~powershell
Get-Process | Select-Object -First 3
~~~

Giữa các cmdlet, PowerShell thường truyền **đối tượng**. Khi đưa dữ liệu sang native process, còn có bước chuyển thành văn bản/byte theo cơ chế của phiên bản và nền tảng. Vấn đề này khác với việc truyền **argv** tại thời điểm khởi chạy chương trình.

Khi dữ liệu dài hoặc có nhiều ký tự đặc biệt, cân nhắc chuyển qua stdin/file bằng định dạng rõ ràng thay vì nhồi toàn bộ nội dung vào một đối số command line.

## 15. Quy trình chẩn đoán lỗi theo phiên bản

Khi cùng script tạo kết quả khác nhau trên hai máy, đừng thay hàng loạt dấu quote một cách thử–sai. Hãy kiểm tra từng lớp theo thứ tự:

1. **Ghi phiên bản PowerShell:** <code>$PSVersionTable.PSVersion</code> và <code>$PSVersionTable.PSEdition</code>.
2. **Xác định hệ điều hành/host:** Windows, Linux/macOS, CI runner, IDE, Task Scheduler hoặc dịch vụ.
3. **Xác định loại lệnh được gọi:** <code>Get-Command ten_lenh -All</code> để phân biệt alias, function, cmdlet, PowerShell script và native executable.
4. **Xác minh file native thực tế:** xem đường dẫn đầy đủ; kiểm tra có đi qua <code>cmd.exe</code> hoặc <code>.cmd</code>/<code>.bat</code> không.
5. **Kiểm tra mode:** chỉ trên PowerShell hỗ trợ, đọc <code>$PSNativeCommandArgumentPassing</code>.
6. **In argv ở đích:** thử chuỗi rỗng, dấu cách, dấu nháy trong dữ liệu và ký tự Unicode.
7. **Giảm số lớp parser:** thử gọi executable trực tiếp thay vì qua chuỗi <code>Invoke-Expression</code> hoặc wrapper CMD.
8. **Kiểm tra mã thoát:** đọc <code>$LASTEXITCODE</code> ngay sau lời gọi native, đối chiếu stdout/stderr.
9. **Chọn giải pháp có phạm vi nhỏ:** cấu hình đúng PowerShell cho job, dùng splatting, hoặc chỉnh mode cho công cụ cụ thể.
10. **Chạy lại cùng bài thử trên các máy đích:** không chỉ kiểm tra ở terminal của người phát triển.

~~~mermaid
flowchart TD
    A["Cùng lệnh nhưng khác kết quả"] --> B{"Cùng executable thực tế?"}
    B -->|Không| C["Kiểm tra PATH, alias, wrapper"]
    B -->|Có| D{"Cùng phiên bản PowerShell và OS?"}
    D -->|Không| E["Kiểm tra mode Legacy / Standard / Windows"]
    D -->|Có| F["In argv phía ứng dụng"]
    E --> F
    F --> G{"argv có đúng không?"}
    G -->|Không| H["Xử lý quoting, splatting, parser nhiều lớp"]
    G -->|Có| I["Kiểm tra encoding, dữ liệu, quyền, exit code"]
~~~

Nếu có lỗi trên Windows PowerShell 5.1 nhưng không trên PowerShell 7.3+, đó là **manh mối mạnh**, chưa phải kết luận duy nhất. Cần so sánh cùng executable, cùng dữ liệu và cùng môi trường để loại trừ những khác biệt về PATH và chương trình đích.

## 16. Bài tập thực hành

### Bài 1. Tự xác định phiên bản và chế độ

~~~powershell
[pscustomobject]@{
    PSVersion = $PSVersionTable.PSVersion.ToString()
    Edition   = $PSVersionTable.PSEdition
    PID       = $PID
}

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Native passing = $PSNativeCommandArgumentPassing"
}
~~~

**Câu hỏi:** Máy đang chạy Windows PowerShell hay PowerShell hiện đại? Có đủ điều kiện để dùng biến điều khiển native argument passing không? Nếu không, script cần xử lý tương thích theo hướng nào?

**Đáp án định hướng:** xác định dựa trên số phiên bản thực tế, không chỉ nhìn tên terminal. Với máy cũ, cần thử hành vi native trên môi trường đó và tránh giả định chế độ mới có sẵn.

### Bài 2. Quan sát chuỗi rỗng và dấu nháy

Nếu có Python:

~~~powershell
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'Lan Anh' 'a"b'
$code = $LASTEXITCODE
Write-Output "ExitCode=$code"
~~~

**Cần ghi lại:** số đối số, phần tử rỗng, ký tự dấu nháy và exit code. Thử trên Windows PowerShell 5.1 và PowerShell 7.3+ nếu máy hoặc hệ thống CI có cả hai.

**Gợi ý:** trong môi trường bảo toàn giá trị mong muốn, chương trình đích nhận danh sách tương đương <code>['', 'Lan Anh', 'a"b']</code>. Nếu khác, cần phân biệt lỗi của PowerShell caller với parser của Python launcher/hệ điều hành.

### Bài 3. Mảng tốt hơn chuỗi command line ở điểm nào?

Giả sử có executable in argv:

~~~powershell
$exe = 'C:\Tools\argv-printer.exe'
$arguments = @('--name', 'Lan Anh', '--tag', 'a"b', '--empty', '')
& $exe @arguments
~~~

**Câu hỏi:** PowerShell đang giữ bao nhiêu giá trị đối số? Vì sao một chuỗi như <code>'--name Lan Anh --tag a"b --empty'</code> không đủ mô tả ranh giới đối số?

**Đáp án:** mảng có sáu phần tử. Một chuỗi dài không nói rõ đâu là phần tử chứa dấu cách, đâu là chuỗi rỗng và đâu là dấu nháy literal. Lưu ý mảng vẫn phải đi qua native passing mode của phiên bản PowerShell.

### Bài 4. So sánh Legacy, Standard và Windows

Trên Windows dùng PowerShell 7.3+ có Python:

~~~powershell
$oldMode = $PSNativeCommandArgumentPassing

try {
    foreach ($mode in @('Legacy', 'Standard', 'Windows')) {
        $PSNativeCommandArgumentPassing = $mode
        Write-Output "Mode=$mode"
        python -c 'import sys; print(repr(sys.argv[1:]))' '' 'a b' 'c"d'
        Write-Output "Exit=$LASTEXITCODE"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $oldMode
}
~~~

**Cần quan sát:** đối số rỗng có bị loại bỏ không? Dấu nháy trong <code>c"d</code> có giữ được không? Nếu gọi một wrapper <code>.cmd</code> thay vì executable trực tiếp, kết quả có thay đổi không?

**Giải thích:** Standard và Windows khác nhau ở đường tương thích cho một số loại chương trình trên Windows. Không nên suy ra kết quả của file <code>.cmd</code> bằng cách chỉ thử file native thông thường.

### Bài 5. Đọc exit code của tiến trình con

Nếu có PowerShell 7:

~~~powershell
pwsh -NoProfile -Command 'exit 7'
$exitCode = $LASTEXITCODE

if ($exitCode -eq 7) {
    Write-Output 'Caller nhan dung ma thoat 7'
}
~~~

**Kỳ vọng:** tiến trình PowerShell cha tiếp tục, và <code>$LASTEXITCODE</code> chứa 7. Nếu máy không có <code>pwsh</code>, bài tập này không chạy trực tiếp; cần dùng trình chạy thực tế và kiểm tra cách gọi.

### Bài 6. Viết wrapper native có thể kiểm chứng

Viết một function PowerShell nhận đường dẫn ứng dụng và mảng đối số, gọi trực tiếp và kiểm tra mã thoát:

~~~powershell
function Invoke-NativeChecked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [string[]]$ArgumentList = @()
    )

    & $FilePath @ArgumentList
    $exitCode = $LASTEXITCODE

    if ($exitCode -ne 0) {
        throw "Native command failed: exit code $exitCode"
    }
}
~~~

**Tiêu chí hoàn thành:** đường dẫn có thể chứa dấu cách; gọi qua <code>&amp;</code> và splatting; thử một đối số rỗng và một dấu nháy literal; không dùng <code>Invoke-Expression</code>; khai báo rõ những phiên bản PowerShell được hỗ trợ.

**Lưu ý:** đây là ví dụ wrapper cơ bản, không giải quyết hết khác biệt của Legacy và không bao gồm timeout, hủy tiến trình, log hoặc chính sách retry. Khi dùng thực tế, cần bổ sung theo yêu cầu hệ thống.

### Bài 7. Phân biệt hai lớp lỗi

Một job báo:

~~~text
Tool exit=2
Usage: tool --input PATH --name NAME
~~~

Ở máy phát triển, lời gọi hoạt động; ở CI, tên người dùng có dấu cách không được xử lý đúng.

**Câu hỏi:** Cần thu những thông tin nào trước khi sửa?

**Đáp án định hướng:** ghi PowerShell version, OS, executable path, mode native passing, argv đích nhận được, chuỗi tham số trong PowerShell, stderr và exit code. Từ đó xác định lỗi thuộc parser của caller, cơ chế native passing, parser chương trình đích hay dữ liệu đầu vào.

## 17. Câu hỏi tự kiểm tra

1. **Windows PowerShell 5.1 có cùng cơ chế native argument passing mặc định với PowerShell 7.3+ không?** Không. Bản 5.1 dùng cơ chế Legacy; các bản mới có chế độ cải tiến và tùy chọn tương thích.
2. **Hai nhóm giá trị nào dễ lộ khác biệt Legacy?** Chuỗi rỗng và chuỗi có dấu nháy kép literal.
3. **Biến điều khiển native argument passing trong PowerShell 7.3+ là gì?** <code>$PSNativeCommandArgumentPassing</code>.
4. **Ba giá trị mode chính là gì?** <code>Legacy</code>, <code>Standard</code>, <code>Windows</code>.
5. **Mode mặc định thông thường trên Windows từ PowerShell 7.3+?** <code>Windows</code>.
6. **Mode mặc định thông thường trên Linux/macOS từ PowerShell 7.3+?** <code>Standard</code>.
7. **Windows mode có luôn giống Standard với mọi ứng dụng?** Không. Có đường tương thích Legacy cho một số chương trình như CMD/batch.
8. **Splatting có tự sửa hạn chế Legacy của Windows PowerShell 5.1 không?** Không; nó chỉ giúp mô tả ranh giới đối số rõ ràng trong PowerShell.
9. **<code>Start-Process -ArgumentList</code> có đảm bảo mảng chuỗi thành các argv riêng biệt không?** Không nên giả định; cần kiểm tra hợp đồng cmdlet và ứng dụng đích.
10. **Tại sao <code>--%</code> không thay cho mảng đối số?** Nó dừng một phần parsing của PowerShell trong ngữ cảnh Windows, nhưng gây hạn chế truyền dữ liệu động và không loại bỏ các parser tiếp theo.
11. **Nên xem biến nào để lấy mã thoát cụ thể của native command?** <code>$LASTEXITCODE</code> ngay sau lời gọi.
12. **Vì sao cần kiểm tra argv ở phía ứng dụng?** Vì chuỗi dữ liệu đúng ở PowerShell chưa chắc đồng nghĩa parser của ứng dụng nhận đúng ranh giới và giá trị.

## 18. Checklist trước khi đưa script vào CI hoặc production

- **Ghi rõ phiên bản mục tiêu.** Dùng <code>powershell.exe</code> hay <code>pwsh</code>? Có cần hỗ trợ Windows PowerShell 5.1 không?
- **Xác định OS và host.** Mode mặc định trong PowerShell 7.3+ thay đổi theo nền tảng.
- **Biết loại lệnh đang gọi.** Cmdlet/function/script PowerShell không có cùng cơ chế truyền native như executable ngoài.
- **Xác minh executable và PATH.** Không để alias, wrapper hoặc phiên bản công cụ khác làm sai kết quả kiểm thử.
- **Dùng mảng để mô tả argv.** Không ghép dữ liệu vào chuỗi code rồi gọi <code>Invoke-Expression</code>.
- **Kiểm tra ca khó.** Chuỗi rỗng, dấu nháy nhúng, đường dẫn có khoảng trắng và Unicode.
- **Phân biệt file .exe với .cmd/.bat.** Đường đi qua parser có thể khác nhau trên Windows mode.
- **Không mặc định --% hay Start-Process sửa mọi lỗi.** Chúng có ngữ nghĩa và giới hạn riêng.
- **Đọc mã thoát.** Lưu <code>$LASTEXITCODE</code> ngay sau native call.
- **Tách argv khỏi encoding và luồng dữ liệu.** Kiểm tra riêng nếu tên tiếng Việt hoặc stdout/stderr sai.
- **Khôi phục cấu hình nếu chỉnh mode.** Dùng <code>try/finally</code> khi đổi <code>$PSNativeCommandArgumentPassing</code>.
- **Thử trên môi trường thực.** Chạy lại cùng bài thử trong runner, service hoặc scheduler sử dụng khi triển khai.

---

**Ghi nhớ:** Sự khác biệt giữa các phiên bản PowerShell khi gọi **chương trình native** nằm ở bước chuyển những giá trị đối số của PowerShell thành lời gọi tiến trình. Windows PowerShell 5.1 dùng hành vi Legacy có thể làm thay đổi chuỗi rỗng hoặc dấu nháy kép nhúng; PowerShell 7.3+ cung cấp các chế độ <code>Legacy</code>, <code>Standard</code> và <code>Windows</code> thông qua <code>$PSNativeCommandArgumentPassing</code>. Mảng và call operator giúp diễn đạt đúng cấu trúc argv, nhưng **bằng chứng cuối cùng vẫn là đối số chương trình đích nhận được** cùng exit code sau khi chạy. Khi viết automation, hãy chủ động kiểm tra đúng phiên bản, OS, loại executable và từng lớp parser thay vì sửa quoting theo phỏng đoán.
