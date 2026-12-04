# Ổ đĩa, đường dẫn gốc và UNC trên Windows

Trên Windows, một đường dẫn không nhất thiết bắt đầu bằng dấu `/` như trên nhiều hệ Unix. Nó có thể chứa **chữ cái ổ đĩa** (`C:`, `D:`), bắt đầu từ **gốc ổ đĩa** (`C:\`), tham chiếu **thư mục hiện tại**, hoặc trỏ đến **thư mục chia sẻ qua mạng** bằng cú pháp UNC (`\\server\share`). Việc gõ thiếu hoặc thừa một dấu gạch chéo ngược có thể làm chương trình xử lý một vị trí hoàn toàn khác.

Trong chương **Đường dẫn** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giúp bạn nhận diện và sử dụng các dạng đường dẫn Windows khi chạy lệnh bằng **Command Prompt** (`cmd.exe`) và **PowerShell**, viết script, xử lý `PATH` và tự động hóa trên máy cá nhân, máy chủ hoặc CI/CD. Trọng tâm là phân biệt đường dẫn tuyệt đối, tương đối, đường dẫn theo ổ đĩa, đường dẫn UNC; hiểu rõ nơi một lệnh sẽ đọc hoặc ghi tệp trước khi chạy.

## 1. Bức tranh tổng thể: một hệ thống, nhiều kiểu đường dẫn

| Dạng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Có tên ổ đĩa và thư mục gốc (*drive-absolute*) | `C:\Projects\App\readme.md` | Đường dẫn đầy đủ từ gốc ổ `C:` |
| Gốc ổ đĩa | `D:\` | Thư mục gốc của ổ `D:` |
| Tương đối theo thư mục hiện tại | `.\logs\app.log` hoặc `logs\app.log` | Tính từ thư mục làm việc hiện tại |
| Tương đối theo thư mục cha | `..\data\input.csv` | Từ thư mục cha của thư mục hiện tại |
| Tương đối theo ổ đĩa (*drive-relative*) | `C:logs\app.log` | Tính từ **thư mục hiện hành riêng của ổ C:** theo ngữ cảnh Windows; không mặc định là `C:\logs` |
| Có gốc nhưng không ghi ổ đĩa (*root-relative*) | `\logs\app.log` | Từ gốc **ổ hiện hành** trong ngữ cảnh tệp Windows |
| UNC (*Universal Naming Convention*) | `\\fileserver\team\reports\q4.xlsx` | Từ gốc thư mục chia sẻ `team` trên máy `fileserver` |
| Đường dẫn thiết bị/mở rộng Win32 | `\\?\C:\very\long\path` | Cú pháp dành cho một số API/công cụ Windows; cần hiểu giới hạn riêng |

Các ví dụ trên giả định ngữ cảnh **hệ thống tệp Windows**. PowerShell còn có các *provider* khác hệ thống tệp, chẳng hạn Registry, vì vậy cùng một cú pháp đường dẫn có thể được PowerShell diễn giải theo provider hiện hành. Không thể coi mọi đường dẫn PowerShell đều là đường dẫn tệp thuần túy.

Sơ đồ minh họa:

```text
WINDOWS
│
├── Ổ C:
│   └── C:\
│       ├── Windows\
│       ├── Users\
│       └── Projects\
│           └── App\
│               └── readme.md
│
├── Ổ D:
│   └── D:\
│       ├── Data\
│       └── Backups\
│
└── Tài nguyên mạng qua UNC
    └── \\fileserver\team\
        ├── reports\
        └── shared\
```

Lưu ý: `C:` và `D:` là **ký tự định danh ổ đĩa/volume trong không gian tên Windows**; chúng không nhất thiết là hai thiết bị vật lý riêng. Một volume có thể được gán chữ cái, gắn vào một thư mục hoặc không có chữ cái ổ đĩa.

## 2. Chữ cái ổ đĩa và đường dẫn tuyệt đối

Một đường dẫn đầy đủ trên ổ đĩa thường có dạng:

```text
C:\Users\Lan\Documents\report.docx
│ │    │   │         └── tên tệp
│ │    │   └──────────── thư mục
│ │    └──────────────── thư mục người dùng (ví dụ)
│ └───────────────────── dấu \ đầu tiên: bắt đầu từ gốc ổ đĩa
└─────────────────────── C: là ký hiệu ổ
```

`C:\` là **gốc ổ C**, trong khi `C:\Users` là thư mục con của gốc này. `D:\Backups\2026` là đường dẫn tuyệt đối trên ổ D, không phụ thuộc thư mục hiện tại của phiên shell khi bạn dùng nó.

Trong PowerShell, có thể kiểm tra vị trí hiện tại:

```powershell
Get-Location
# Hoặc alias quen thuộc:
pwd
```

Để xem các ổ do **FileSystem provider** của PowerShell quản lý:

```powershell
Get-PSDrive -PSProvider FileSystem
```

Trong Command Prompt:

```bat
cd
echo %CD%
```

Hai cách kiểm tra vị trí trên khác cú pháp nhưng cùng phục vụ câu hỏi: **tôi đang ở thư mục nào?** Kết quả có thể khác giữa các cửa sổ, tab hoặc tiến trình do mỗi phiên có trạng thái riêng.

### 2.1. Gốc ổ đĩa không giống ký hiệu ổ đĩa

So sánh:

```text
C:                 ký hiệu ổ (có thể tham chiếu vị trí hiện hành trên ổ C:)
C:\                gốc ổ C
C:\Temp            thư mục Temp ở gốc ổ C
C:Temp             đường dẫn tương đối theo ổ C
\Temp              thư mục Temp từ gốc ổ hiện hành
.\Temp             thư mục Temp dưới thư mục hiện tại
```

**Quy tắc dễ nhớ:** Nếu mục tiêu là “luôn ở gốc ổ C”, hãy viết đầy đủ `C:\...`. Đừng dùng `C:...` rồi giả định nó tương đương.

## 3. Đường dẫn tương đối: `.`, `..` và thư mục làm việc

Dấu chấm đơn `.` biểu thị **thư mục hiện tại**. Dấu chấm kép `..` biểu thị **thư mục cha**.

Giả sử vị trí hiện tại là:

```text
C:\Projects\Demo
```

Khi đó:

| Đường dẫn nhập | Vị trí được hiểu trong ví dụ |
| --- | --- |
| `.\README.md` | `C:\Projects\Demo\README.md` |
| `logs\app.log` | `C:\Projects\Demo\logs\app.log` |
| `..\shared\config.json` | `C:\Projects\shared\config.json` |
| `..\..\notes.txt` | `C:\notes.txt` |
| `C:\Projects\Demo\README.md` | Không phụ thuộc vị trí hiện tại |

Các ví dụ trong bảng là kết quả **diễn giải đường dẫn**, không có nghĩa tệp hoặc thư mục nhất thiết đã tồn tại.

Trong PowerShell:

```powershell
# Kiểm tra vị trí hiện tại
Get-Location

# Chuyển đến một thư mục cụ thể (nếu tồn tại)
Set-Location -LiteralPath 'C:\Projects\Demo'

# Di chuyển lên thư mục cha
Set-Location ..

# Quay về gốc ổ hiện tại
Set-Location \
```

Trong `cmd.exe`:

```bat
cd C:\Projects\Demo
cd ..
cd \
```

Khi tự động hóa, nên dùng **đường dẫn được kiểm soát rõ ràng** (từ tham số, cấu hình hoặc vị trí của script) thay vì phụ thuộc người chạy đã `cd` đến đâu.

## 4. Bẫy `C:folder`: đường dẫn tương đối theo ổ đĩa

Đây là một khác biệt rất quan trọng của Windows:

```text
C:\Logs\app.log    khác    C:Logs\app.log
```

Dấu `\` **ngay sau `C:`** làm thay đổi ý nghĩa:

- `C:\Logs\app.log`: đường dẫn tuyệt đối, đi từ **gốc ổ C**.
- `C:Logs\app.log`: đường dẫn **tương đối theo ổ C**, nghĩa là từ vị trí hiện hành được lưu cho ổ C trong ngữ cảnh Windows, không mặc nhiên từ gốc.

Trên Windows, `cmd.exe` có thể duy trì **thư mục hiện hành riêng theo từng ổ**. Giả sử vị trí hiện hành trên C là `C:\Work`, khi đó `C:notes.txt` có thể được phân giải thành `C:\Work\notes.txt`, không phải `C:\notes.txt`.

Hình dung:

```text
Vị trí hiện hành trên ổ C = C:\Work

C:notes.txt     --> C:\Work\notes.txt
C:\notes.txt    --> C:\notes.txt

Vị trí hiện hành thay đổi:
C:\Work\Archive

C:notes.txt     --> C:\Work\Archive\notes.txt
C:\notes.txt    --> C:\notes.txt
```

**Hệ quả trong script:** cùng chuỗi `C:notes.txt` có thể trỏ đến hai tệp khác nhau theo ngữ cảnh tiến trình. Với đầu vào cấu hình, file log, backup hoặc thao tác có khả năng ghi đè, dùng đường dẫn tuyệt đối `C:\...` để giảm sự phụ thuộc vào phiên làm việc.

PowerShell cũng có cú pháp đường dẫn theo ổ/provider, nhưng **trạng thái vị trí của PowerShell provider** không nên tùy tiện đồng nhất với thư mục hiện hành theo API Win32 hay `cmd.exe` trong mọi trường hợp. Nếu cần chắc chắn đường dẫn tệp thực tế, hãy làm rõ tên ổ và phần gốc; tránh sử dụng dạng `C:relative` trong các script đa công cụ.

## 5. Dạng `\folder`: đường dẫn có gốc nhưng thiếu chữ cái ổ

So sánh ba chuỗi:

```text
D:\reports\q4.csv
\reports\q4.csv
reports\q4.csv
```

Giả sử bạn đang ở `D:\Work` trong ngữ cảnh hệ thống tệp Windows:

- `D:\reports\q4.csv` chỉ thẳng đến gốc ổ D và thư mục `reports`.
- `\reports\q4.csv` trỏ đến thư mục `reports` ở **gốc ổ hiện hành D**.
- `reports\q4.csv` trỏ đến `D:\Work\reports\q4.csv`.

Nếu chuyển sang ổ C, đường dẫn `\reports\q4.csv` có thể trỏ đến `C:\reports\q4.csv`. Với `cmd.exe`, đó là đặc tính của kiểu **root-relative path**. Trong PowerShell, ý nghĩa dấu `\` còn chịu ảnh hưởng của PSDrive/provider đang hiện hành; nên chọn đường dẫn `D:\...` đầy đủ khi gọi công cụ bên ngoài hoặc truyền đường dẫn giữa các shell.

Để tránh nhầm trong môi trường nhiều ổ đĩa, **đường dẫn có gốc nhưng không có ổ** thường chưa đủ rõ cho công việc tự động hóa quan trọng.

## 6. UNC là gì và cấu trúc của một đường dẫn mạng

**UNC** (*Universal Naming Convention*) là cách đặt tên tài nguyên mạng theo dạng:

```text
\\server\share\folder\file.ext
  │      │     │      └── tên tệp
  │      │     └──────── thư mục bên trong share
  │      └────────────── tên tài nguyên chia sẻ (share)
  └───────────────────── tên máy chủ / điểm phục vụ
```

Ví dụ:

```text
\\filesrv01\team\docs\guide.pdf
\\nas01\backups\weekly\report.zip
\\192.0.2.10\public\readme.txt
```

Các địa chỉ trên **chỉ mang tính minh họa**; cần có máy chủ, share và quyền truy cập tương ứng mới dùng được.

Một UNC path tới hệ thống tệp thường có hai phần gốc bắt buộc:

1. **`server`**: tên hoặc địa chỉ máy cung cấp dịch vụ.
2. **`share`**: tên thư mục chia sẻ được cung cấp.

Phần `\\server\share` là **gốc của share**. Chỉ `\\server` chưa xác định đầy đủ đường dẫn đến một tệp trong share. Phần đằng sau `share` mô tả thư mục và tệp tương đối với gốc share, không phải gốc của ổ đĩa vật lý trên máy chủ.

### 6.1. UNC khác đường dẫn ổ đĩa như thế nào?

| Đặc điểm | `C:\Data\file.txt` | `\\filesrv\team\file.txt` |
| --- | --- | --- |
| Cách định vị | Ổ/volume được đặt tên trong Windows | Máy chủ và tên share |
| Cần chữ cái ổ đĩa? | Có (dạng ví dụ) | Không |
| Phụ thuộc thư mục hiện tại? | Không | Không, vì UNC đầy đủ |
| Có luôn hoạt động ngoại tuyến? | Tùy ổ và thiết bị | Thường cần kết nối/đường truy cập đến máy chủ |
| Có thể cần quyền riêng? | Có: quyền NTFS/quyền khác | Có: quyền share, quyền tệp và thông tin xác thực |
| Dùng trong script và CI? | Có, nếu máy chạy có ổ đó | Có, nếu runner truy cập được máy chủ/share |

Trong thực tế, đường dẫn UNC của tệp Windows thường được hỗ trợ qua chia sẻ **SMB**, nhưng chính cú pháp UNC là cách **đặt tên**; nó không tự chứng minh máy chủ đang dùng đúng một giao thức hoặc đã cho phép truy cập.

### 6.2. Dùng UNC trong PowerShell

PowerShell có thể làm việc trực tiếp với UNC của FileSystem provider nếu share tồn tại và tài khoản có quyền:

```powershell
# Ví dụ đường dẫn mạng; thay bằng share có thật
$share = '\\filesrv01\team'
$report = '\\filesrv01\team\reports\q4.csv'

# Kiểm tra trước khi truy cập
Test-Path -LiteralPath $share
Test-Path -LiteralPath $report

# Nếu share có thật và được phép truy cập:
Get-ChildItem -LiteralPath $share
```

Đặt đường dẫn trong **nháy đơn** giúp PowerShell giữ nguyên các dấu `\` và dấu cách, đồng thời không mở rộng biến. `-LiteralPath` yêu cầu cmdlet hiểu chuỗi đường dẫn theo nghĩa nguyên văn thay vì xử lý các ký tự đại diện như `*` hoặc `?`. Tuy nhiên, không phải mọi công cụ ngoài PowerShell đều có tùy chọn `-LiteralPath`; kiểm tra tài liệu của lệnh cụ thể.

Có thể lưu và khôi phục vị trí trong PowerShell:

```powershell
Push-Location
try {
    Set-Location -LiteralPath '\\filesrv01\team'
    Get-Location
}
finally {
    Pop-Location
}
```

Ví dụ chỉ hoạt động khi UNC truy cập được. `Push-Location` và `Pop-Location` ở đây là cơ chế ngăn xếp vị trí **của PowerShell**, khác cơ chế ánh xạ tạm ổ đĩa `pushd` của Command Prompt.

### 6.3. Giới hạn của `cmd.exe` khi làm việc với UNC

Trong Command Prompt, lệnh `cd` **không hỗ trợ dùng đường dẫn UNC làm thư mục hiện hành** theo cách trực tiếp như đường dẫn ổ đĩa. Chẳng hạn:

```bat
cd \\filesrv01\team
```

Có thể xuất hiện thông báo rằng CMD không hỗ trợ UNC paths làm current directories. Điều đó **không có nghĩa mọi lệnh CMD đều không mở được tệp UNC**. Nhiều tiện ích có thể nhận đường dẫn UNC đầy đủ như một đối số:

```bat
dir "\\filesrv01\team"
type "\\filesrv01\team\readme.txt"
```

Các lệnh trên chỉ là ví dụ, có thể lỗi nếu share không có hoặc không đủ quyền.

Nếu cần tạm làm việc trong một thư mục chia sẻ từ CMD, với **command extensions** được bật, `pushd` có thể tạo ánh xạ ổ đĩa tạm và chuyển đến đó; `popd` khôi phục vị trí và xóa ánh xạ tạm do `pushd` tạo:

```bat
pushd "\\filesrv01\team"
dir
popd
```

**Điều kiện:** Chỉ chạy ví dụ khi share tồn tại, có quyền và hiểu rõ kết quả; `pushd` có thể thất bại khi không truy cập được share hoặc không còn ký tự ổ đĩa có thể dùng. Không coi việc ánh xạ thành công trong phiên người dùng là bằng chứng tác vụ CI hay Windows service cũng có thể dùng cùng ổ đĩa.

## 7. Ổ mạng được ánh xạ (mapped drive) khác UNC

Một đường dẫn như `Z:\reports\q4.csv` đôi khi chỉ là **ký tự ổ đĩa Z được ánh xạ** đến `\\filesrv01\team`. Khi đó:

```text
Phiên người dùng có ánh xạ:
Z:\reports\q4.csv

Tài nguyên mạng tương ứng:
\\filesrv01\team\reports\q4.csv
```

Đây là ví dụ về **cùng mục tiêu** trong một cấu hình cụ thể, không phải mọi ổ `Z:` đều tương ứng với share này.

Điểm cần chú ý:

- Ánh xạ ổ đĩa có thể phụ thuộc **tài khoản đăng nhập**, phiên người dùng hoặc ngữ cảnh bảo mật. Một tiến trình chạy bằng tài khoản khác có thể không nhìn thấy `Z:`.
- Tác vụ theo lịch, Windows service, CI runner và phiên chạy với quyền khác có thể không kế thừa ánh xạ ổ mạng của cửa sổ tương tác.
- Nếu mục đích là truy cập share đã biết, **UNC đầy đủ** thường dễ hiểu hơn trong cấu hình tự động hóa; vẫn cần quản lý kết nối, DNS, chứng thực và quyền.
- `Get-PSDrive -PSProvider FileSystem` cho biết các ổ hệ thống tệp trong phiên PowerShell, nhưng một PSDrive không nhất thiết tương đương ổ vật lý, và trạng thái ánh xạ có thể thay đổi theo tiến trình.

Lệnh `net use` của Windows có thể dùng để xem ánh xạ trong một ngữ cảnh, nhưng tạo/xóa ánh xạ là thao tác thay đổi môi trường. Khi đang chẩn đoán một hệ thống thật, hãy **kiểm tra ánh xạ hiện có trước**:

```bat
net use
```

Lệnh chỉ mang tính quan sát. Đừng tự tạo hoặc xóa ánh xạ ổ đĩa đang được ứng dụng khác sử dụng nếu chưa xác định tác động.

## 8. Đường dẫn UNC và PowerShell: `-Path` so với `-LiteralPath`

PowerShell có nhiều cmdlet nhận hai dạng tham số liên quan:

- `-Path`: nhiều cmdlet có thể xử lý **wildcard** (`*`, `?`, `[...]`) theo quy tắc provider.
- `-LiteralPath`: dùng **đúng chuỗi ký tự** được cung cấp, không mở rộng wildcard.

Ví dụ tên tệp chứa ký tự có ý nghĩa với wildcard:

```powershell
$target = 'C:\Reports\plan[final].txt'

# Để kiểm tra đúng tên literal:
Test-Path -LiteralPath $target

# Với một UNC hợp lệ:
Test-Path -LiteralPath '\\filesrv01\team\plan[final].txt'
```

Tại sao cần quan tâm? Một script nhận đường dẫn từ cấu hình hoặc đầu vào người dùng có thể vô tình coi dấu `[`/`]` là mẫu lọc nếu gọi cmdlet qua `-Path`. Khi bạn cần xử lý **một đường dẫn xác định**, ưu tiên tham số `-LiteralPath` ở những cmdlet hỗ trợ.

Dấu `\` trong nháy đơn PowerShell được giữ nguyên; **PowerShell không dùng dấu `\` làm ký tự escape chuỗi như nhiều ngôn ngữ khác**. Ký tự escape đặc biệt của PowerShell là dấu huyền (backtick), và trong nháy đơn, muốn đưa dấu nháy đơn vào chuỗi thì lặp đôi dấu nháy đơn.

Ví dụ:

```powershell
$folder = 'C:\Work Files\Project A'
Test-Path -LiteralPath $folder
```

Còn trong Command Prompt:

```bat
dir "C:\Work Files\Project A"
```

Nháy kép giúp bảo toàn khoảng trắng trong đối số của CMD. Không tự động chuyển quy tắc quoting của Bash sang PowerShell hoặc CMD; ba shell có cơ chế phân tích khác nhau.

## 9. Ghép, tách, chuẩn hóa và kiểm tra đường dẫn

### 9.1. Ghép đường dẫn bằng `Join-Path`

Khi tạo đường dẫn trong PowerShell, thường dễ đọc và ít sai hơn nếu dùng `Join-Path` thay vì tự nối chuỗi:

```powershell
$base = 'C:\Projects\Demo'
$child = 'logs\app.log'

Join-Path -Path $base -ChildPath $child
# Kết quả dự kiến: C:\Projects\Demo\logs\app.log
```

Với UNC:

```powershell
$share = '\\filesrv01\team'
$child = 'reports\q4.csv'

Join-Path -Path $share -ChildPath $child
# Kết quả dự kiến: \\filesrv01\team\reports\q4.csv
```

Hai ví dụ **chỉ xây dựng chuỗi đường dẫn**, không chứng minh thư mục/tệp đã tồn tại hay share mạng có thể truy cập.

### 9.2. Tách đường dẫn bằng `Split-Path`

```powershell
$path = 'C:\Projects\Demo\readme.md'

Split-Path -Path $path -Parent
Split-Path -Path $path -Leaf
```

Kết quả lần lượt thường là thư mục cha `C:\Projects\Demo` và tên tệp `readme.md`. Việc tách chuỗi không bắt buộc tệp phải tồn tại.

### 9.3. Phân giải bằng `Resolve-Path` và kiểm tra bằng `Test-Path`

```powershell
# Ví dụ thường tồn tại trên máy Windows có phiên PowerShell thông thường
Test-Path -LiteralPath $env:TEMP
Resolve-Path -LiteralPath $env:TEMP
```

`Test-Path` trả giá trị Boolean cho đường dẫn được kiểm tra. `Resolve-Path` tìm đường dẫn thực sự **đang tồn tại** theo provider và trả thông tin đường dẫn; khi đường dẫn không tồn tại, nó thông thường báo lỗi. Không dùng `Resolve-Path` như một phép chuẩn hóa chắc chắn cho đường dẫn tệp **chưa được tạo**.

Để dựng đường dẫn chưa tồn tại, dùng `Join-Path` hoặc API đường dẫn phù hợp. Các API .NET như `[System.IO.Path]::GetFullPath(...)` có quy tắc riêng về thư mục hiện hành của tiến trình; khi PowerShell đang ở provider không phải FileSystem hoặc dùng đường dẫn theo ổ như `C:foo`, kết quả có thể không đồng nhất với quy tắc PowerShell provider. Vì thế nên ưu tiên **đường dẫn đã có tên ổ và gốc rõ ràng** trong cấu hình có tính di động.

### 9.4. `Get-PSDrive` và `Get-Volume` không hỏi cùng một câu

- `Get-PSDrive -PSProvider FileSystem`: xem các **PowerShell drive** dùng FileSystem provider trong phiên.
- `Get-Volume`: khi module/lệnh Windows tương ứng hiện diện, cung cấp thông tin **volume** của Windows, nhưng không phải cmdlet có sẵn trên mọi phiên bản PowerShell hoặc môi trường.
- `Get-Location`: vị trí hiện tại của PowerShell (có thể thuộc provider khác FileSystem).
- `Get-ChildItem -LiteralPath ...`: liệt kê nội dung tệp/thư mục theo đường dẫn literal nếu có quyền.

Không suy rằng `Get-PSDrive` liệt kê tất cả thiết bị vật lý, cũng không suy rằng một volume bắt buộc có chữ cái ổ đĩa.

## 10. Dấu `\`, dấu `/` và khác biệt giữa Windows, Bash, WSL

Trong đường dẫn Windows thông thường, dấu phân cách thư mục quen thuộc là **gạch chéo ngược** (`\`). Nhiều API Windows chấp nhận `/` trong một số ngữ cảnh, nhưng không thể suy rằng **mọi shell và chương trình** xử lý `/` giống nhau.

| Môi trường | Ví dụ đường dẫn | Lưu ý |
| --- | --- | --- |
| PowerShell trên Windows | `C:\Projects\Demo` | Cú pháp thường gặp của FileSystem provider |
| CMD trên Windows | `C:\Projects\Demo` | Dùng nháy kép nếu có khoảng trắng |
| Bash trên Linux | `/home/lan/projects/demo` | Dấu `/` là phân cách thư mục, `\` thường dùng escape trong shell |
| Bash trong WSL | `/mnt/c/Projects/Demo` | Ví dụ ánh xạ ổ Windows qua WSL, phụ thuộc cách cấu hình mount |
| UNC ở Windows | `\\filesrv01\team\docs` | Không được hiểu là đường dẫn Linux thông thường |

Một dòng Bash như:

```bash
cd /mnt/c/Projects/Demo
```

không đồng nhất với:

```powershell
Set-Location -LiteralPath 'C:\Projects\Demo'
```

Hai lệnh **có thể** đến cùng dữ liệu khi WSL mount ổ C vào `/mnt/c`, nhưng đường dẫn được diễn giải bởi hai môi trường khác nhau. Dòng `C:\...` nếu đưa thẳng cho Bash thường bị tác động bởi quy tắc escape/quoting của Bash. Khi gọi công cụ giữa Windows và WSL, phải chuyển đổi đường dẫn theo giao diện công cụ thay vì nối chuỗi tùy tiện.

## 11. Đường dẫn mở rộng `\\?\`: khi nào cần biết?

Windows có một số **cú pháp đường dẫn dành cho API/namespace đặc biệt**. Hai dạng thường được nhắc đến là:

```text
\\?\C:\very\long\path\file.txt
\\?\UNC\filesrv01\team\very\long\path\file.txt
```

Ý tưởng: prefix `\\?\` được một số Win32 API hỗ trợ để làm việc với đường dẫn ở chế độ xử lý đặc biệt, thường liên quan hỗ trợ đường dẫn dài và tránh một số bước chuẩn hóa đường dẫn kiểu Win32. Với UNC, dạng mở rộng dùng **`\\?\UNC\server\share\...`**, không chỉ lấy `\\?\` ghép trực tiếp trước UNC thông thường.

**Đây không phải cú pháp thay thế mặc định cho mọi lệnh:**

- Không phải tất cả ứng dụng, bản PowerShell, công cụ ngoài hoặc API đều chấp nhận mọi đường dẫn mở rộng.
- Cách xử lý dấu `.`, `..` và dấu gạch chéo có thể khác với đường dẫn Win32 thông thường; cần dùng đường dẫn đầy đủ, chính xác theo API đích.
- Hỗ trợ đường dẫn dài còn phụ thuộc cấu hình và việc **ứng dụng có thực sự hỗ trợ** hay không; thêm prefix không tự chữa mọi lỗi.
- Không nhầm `\\?\...` với `\\.\...`, vốn được dùng cho một số tên thiết bị trong Windows; đây không phải cách viết đường dẫn tệp thông thường.

Nếu tác vụ không có yêu cầu đặc biệt về API hoặc giới hạn đường dẫn, hãy dùng `C:\...` hoặc `\\server\share\...` thông thường để nội dung dễ hiểu, dễ bảo trì và tương thích hơn.

## 12. Tình huống thực tế: đường dẫn đúng ở máy cá nhân nhưng sai trong CI

Một script chạy tay:

```powershell
Get-ChildItem -LiteralPath 'Z:\reports'
```

hoạt động tốt, nhưng một Windows service/CI runner báo “path not found”. Có thể người dùng đã ánh xạ `Z:` tới share mạng, trong khi tài khoản chạy dịch vụ **không có cùng ánh xạ**. Đường dẫn `Z:\reports` đối với service có thể không tồn tại dù share vẫn hoạt động.

Quy trình chẩn đoán hợp lý:

1. **Xác nhận ngữ cảnh:** tiến trình đang chạy bằng tài khoản nào, đang dùng PowerShell hay CMD, hiện tại ở thư mục và ổ nào?
2. **Kiểm tra đường dẫn literal:** `Test-Path -LiteralPath 'Z:\reports'` hoặc `Test-Path -LiteralPath '\\filesrv01\team\reports'` (trong đúng môi trường bị lỗi).
3. **Kiểm tra mạng và share:** DNS, kết nối, tài khoản xác thực, quyền share và quyền tệp.
4. **Kiểm tra môi trường chạy:** ổ `Z:` có thực sự được ánh xạ trong phiên service/runner không?
5. **Sửa cấu hình nguồn:** dùng UNC có kiểm soát và thiết lập xác thực/phân quyền phù hợp cho tài khoản chạy tác vụ, thay vì dựa vào ổ được ánh xạ thủ công.

Một ví dụ script PowerShell có lỗi rõ ràng:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $SourceDir
)

if (-not (Test-Path -LiteralPath $SourceDir -PathType Container)) {
    [Console]::Error.WriteLine("ERROR: Cannot access directory: $SourceDir")
    exit 3
}

$items = Get-ChildItem -LiteralPath $SourceDir -File -ErrorAction Stop
Write-Output ("File count: {0}" -f @($items).Count)
exit 0
```

Ở đây `-LiteralPath` giúp xử lý đúng chuỗi đầu vào và `-PathType Container` xác minh đường dẫn trỏ đến thư mục. Tuy nhiên, `Test-Path` có thể trả `False` cho cả **đường dẫn không tồn tại** và **đường dẫn không truy cập được trong một số tình huống**; thông báo “Cannot access” cố ý không khẳng định sai nguyên nhân. Để chẩn đoán chi tiết, đọc thêm lỗi truy cập/nhật ký và thử trong đúng ngữ cảnh bảo mật của tiến trình.

## 13. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Khả năng cần kiểm tra | Cách kiểm tra thích hợp |
| --- | --- | --- |
| `C:logs` trỏ vào chỗ lạ | Thiếu `\` sau ký hiệu ổ đĩa | Dùng `C:\logs` nếu muốn từ gốc |
| `\logs` thay đổi ý nghĩa khi đổi ổ | Đường dẫn gốc tương đối theo ổ hiện hành | Viết đầy đủ `D:\logs` hoặc `C:\logs` |
| CMD báo không dùng được UNC làm thư mục hiện tại | Hạn chế `cd` của CMD | Dùng UNC làm đối số, hoặc `pushd`/`popd` nếu phù hợp |
| PowerShell đọc sai tên tệp có dấu `[`, `]` | `-Path` coi đó là wildcard | Dùng `-LiteralPath` |
| `Z:\...` không tồn tại trong service | Mapped drive thuộc phiên/tài khoản khác | Kiểm tra UNC và quyền của account chạy service |
| Đường dẫn có dấu cách bị chia thành nhiều đối số | Thiếu quoting | Đặt đúng kiểu dấu nháy cho shell |
| UNC có thể thấy tên nhưng không đọc tệp được | Quyền share/NTFS, xác thực hoặc mạng | Kiểm tra lỗi và quyền ở cả hai lớp |
| Đường dẫn quá dài báo lỗi | Giới hạn API/ứng dụng hoặc cấu hình | Kiểm tra hỗ trợ long paths trước khi dùng prefix đặc biệt |
| Tệp “không thấy” dù đã gõ đúng | Thư mục hiện tại khác, đường dẫn tương đối hoặc quyền | `Get-Location`, `Test-Path -LiteralPath`, tên ổ |
| Đường dẫn Windows thất bại trong Bash WSL | Không gian tên và dấu phân cách khác | Dùng đường dẫn của môi trường WSL và cách chuyển đổi phù hợp |

## 14. Bài thực hành kiểm chứng an toàn

### Bài A — Nhận diện các đường dẫn

Giả sử vị trí hiện tại là `D:\Work\Demo`. Không cần chạy lệnh, hãy cho biết chuỗi nào là đường dẫn đầy đủ:

```text
D:\Work\Demo\notes.txt
D:notes.txt
\notes.txt
.\notes.txt
..\notes.txt
\\filesrv01\team\notes.txt
```

**Đáp án:** `D:\Work\Demo\notes.txt` là drive-absolute; `\\filesrv01\team\notes.txt` là UNC đầy đủ. `D:notes.txt` là drive-relative; `\notes.txt` là root-relative; `.\notes.txt` và `..\notes.txt` là tương đối. Không thể coi cả sáu đều trỏ đến cùng tệp.

### Bài B — Ghép đường dẫn trong PowerShell mà không tạo tệp

```powershell
$base = Join-Path -Path $env:TEMP -ChildPath 'shell-lesson'
$target = Join-Path -Path $base -ChildPath 'report.txt'

Write-Output $target
Test-Path -LiteralPath $target
```

**Quan sát:** `Join-Path` tạo một chuỗi đường dẫn hợp lệ theo provider. `Test-Path` có thể trả `False` vì ví dụ **không tạo** thư mục hoặc tệp nào. Bài tập này an toàn vì không ghi dữ liệu.

### Bài C — Tách tên tệp và thư mục cha

```powershell
$example = 'C:\Work Files\Team A\report.txt'
Split-Path -Path $example -Parent
Split-Path -Path $example -Leaf
```

**Đáp án dự kiến:** `C:\Work Files\Team A` và `report.txt`. Không cần tệp tồn tại để tách chuỗi đường dẫn.

### Bài D — Nhận diện UNC trước khi truy cập

Xét đường dẫn:

```text
\\filesrv01\finance\year-end\summary.xlsx
```

Hãy xác định: server, share, đường dẫn bên trong share và tên tệp.

**Đáp án:** server là `filesrv01`; share là `finance`; thư mục con là `year-end`; tệp là `summary.xlsx`. Một địa chỉ UNC đầy đủ không chứng minh dữ liệu tồn tại hoặc tài khoản có quyền đọc.

### Bài E — Kiểm tra vị trí và các ổ trong phiên PowerShell của bạn

```powershell
Get-Location
Get-PSDrive -PSProvider FileSystem
Test-Path -LiteralPath $env:TEMP
```

**Quan sát:** vị trí có thể là ổ C, D hoặc một nơi khác; kết quả `Get-PSDrive` phụ thuộc phiên; thư mục tạm Windows thường tồn tại nhưng không nên suy ra cùng đường dẫn trên mọi máy.

## 15. Tự kiểm tra kiến thức

1. **`C:report.txt` có phải `C:\report.txt` không?** Không. Dạng đầu tương đối theo ổ C, dạng sau bắt đầu tại gốc ổ C.
2. **`\logs` luôn là `C:\logs`?** Không. Với ngữ cảnh FileSystem Windows, nó dựa vào gốc ổ hiện hành.
3. **UNC path tối thiểu đến gốc một share có cấu trúc gì?** `\\server\share`.
4. **Thư mục share mạng là một phần của ổ C trên máy chủ?** Không thể suy ra từ UNC: tên share là một điểm chia sẻ, vị trí vật lý của nó được máy chủ cấu hình.
5. **Tại sao `cd \\server\share` lỗi trong CMD nhưng `Get-ChildItem '\\server\share'` có thể hoạt động trong PowerShell?** CMD không hỗ trợ UNC làm working directory trực tiếp; PowerShell FileSystem provider có thể thao tác với đường dẫn UNC hợp lệ.
6. **Vì sao CI không nhìn thấy `Z:` của người dùng?** Ánh xạ ổ đĩa có thể gắn với người dùng/phiên bảo mật khác.
7. **Khi nào nên dùng `-LiteralPath` trong PowerShell?** Khi muốn tên đường dẫn được hiểu đúng nguyên văn, nhất là khi có ký tự wildcard.
8. **`Resolve-Path` có luôn hoạt động với tệp chưa tồn tại?** Không. Nó thường yêu cầu đường dẫn hiện hữu theo provider.
9. **Có nên dùng `\\?\` cho mọi đường dẫn để tránh lỗi không?** Không. Nó phục vụ một số API/ngữ cảnh đặc biệt và có ràng buộc tương thích.
10. **Khi truyền đường dẫn có khoảng trắng từ CMD hay PowerShell, cần quan tâm gì?** Quoting theo shell để đường dẫn được truyền thành một đối số duy nhất.

**Ghi nhớ:** `C:\folder` là đường dẫn từ gốc ổ, `C:folder` tương đối theo ổ, `\folder` tương đối từ gốc ổ hiện hành, `.\folder` tương đối từ thư mục hiện tại, còn `\\server\share\folder` định vị tài nguyên qua UNC. Nhận diện đúng loại đường dẫn, dùng quoting và tham số literal phù hợp, kiểm tra quyền truy cập trước khi thao tác sẽ giúp script Windows hoạt động dễ dự đoán hơn giữa PowerShell, CMD, CI và môi trường mạng.
