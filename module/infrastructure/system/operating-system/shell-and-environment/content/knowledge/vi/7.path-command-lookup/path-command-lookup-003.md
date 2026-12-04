# Dấu phân cách PATH trên Unix và Windows

> **Chương:** PATH và tìm lệnh
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi gõ `git`, `python` hoặc `node` mà không chỉ rõ đường dẫn, shell thường phải xác định chương trình cần chạy từ tên lệnh. Một thông tin quan trọng cho công việc này là biến môi trường **`PATH`**: một danh sách các thư mục được ngăn cách bằng ký tự quy ước. Trên hệ Unix-like, ký tự phân cách danh sách `PATH` thông thường là dấu hai chấm **`:`**; trong môi trường Windows gốc, ký tự đó là dấu chấm phẩy **`;`**.

Nếu đem `PATH` Windows đi tách bằng `:`, một mục như `C:\Program Files\Tool` sẽ bị cắt sai ở ký tự sau `C`. Nếu đem `PATH` Linux đi nối bằng `;`, shell có thể coi cả chuỗi là một mục thay vì nhiều thư mục. Hiểu đúng dấu phân cách là bước cơ bản để cấu hình môi trường dòng lệnh ổn định và viết script chạy được trên nhiều nền tảng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `PATH` là danh sách các thư mục tìm chương trình, không phải đường dẫn tới một tệp duy nhất.
2. Nhận diện dấu **`:` trên Unix-like** và **`;` trên Windows gốc**, đồng thời phân biệt chúng với dấu phân cách thành phần thư mục `/` và `\`.
3. Đọc, tách, nối và thêm thư mục vào `PATH` trong Bash, PowerShell và CMD mà không gây ra phần tử rỗng ngoài ý muốn.
4. Hiểu vì sao `PATH` trong WSL, Git Bash, Cygwin hoặc PowerShell 7 có thể khác nhau dù tất cả đều đang chạy trên một máy Windows.
5. Chẩn đoán lỗi “command not found” hoặc “not recognized” do sai dấu phân cách, sai thứ tự tìm lệnh, thiếu thư mục hay môi trường chưa được làm mới.
6. Biết khi nào dùng công cụ và hằng số đa nền tảng như `os.pathsep` của Python hoặc `[IO.Path]::PathSeparator` của .NET.
7. Hạn chế rủi ro khi đưa thư mục không đáng tin cậy, mục rỗng hoặc đường dẫn tương đối vào `PATH`.

## 2. PATH là gì và vì sao cần dấu phân cách?

Biến môi trường `PATH` thường chứa **danh sách các thư mục** mà shell và cơ chế tìm lệnh có thể tham khảo khi người dùng nhập tên chương trình. Mỗi mục đại diện cho một thư mục; các mục được phân biệt bằng một ký tự **phân cách danh sách** (*path-list separator*).

Ví dụ khái niệm:

```text
Unix-like:
PATH=/usr/local/bin:/usr/bin:/bin
     └─────1─────┘ └──2──┘ └─3─┘

Windows:
PATH=C:\Tools;C:\Windows\System32;C:\Windows
     └──1───┘ └─────────2────────┘ └───3────┘
```

Trong cả hai trường hợp, ta có **ba thư mục**, không phải một tên tệp đặc biệt. Thứ tự các mục quan trọng: nếu nhiều thư mục chứa chương trình có cùng tên, công cụ tìm lệnh có thể ưu tiên một mục dựa trên thứ tự tìm kiếm, bên cạnh những quy tắc khác của shell và hệ điều hành.

Cần phân biệt bốn thứ:

| Khái niệm | Unix-like | Windows gốc |
| --- | --- | --- |
| **Dấu phân cách các mục của `PATH`** | `:` | `;` |
| **Dấu phân cách thư mục trong đường dẫn** | `/` | `\` thường gặp; một số API chấp nhận `/` |
| **Ví dụ một thư mục trong danh sách** | `/usr/local/bin` | `C:\Program Files\Tools` |
| **Ví dụ danh sách hai thư mục** | `/opt/tools/bin:/usr/bin` | `C:\Tools;C:\Windows\System32` |

> **Cốt lõi:** Dấu `:` hay `;` trong `PATH` dùng để tách **các thư mục khác nhau**. Dấu `/` hay `\` dùng để phân cách **các thành phần bên trong một đường dẫn**. Hai loại dấu thực hiện hai nhiệm vụ khác nhau.

## 3. Unix-like dùng dấu hai chấm `:`

Trên Linux, macOS và phần lớn hệ thống POSIX/Unix-like, mỗi mục `PATH` thường cách nhau bằng `:`.

```bash
# Minh họa giá trị PATH có ba thư mục.
PATH='/usr/local/bin:/usr/bin:/bin'
printf '%s\n' "$PATH"
```

Kết quả:

```text
/usr/local/bin:/usr/bin:/bin
```

Trong shell thực tế, `PATH` thường đã được xuất sang môi trường tiến trình con; nếu đặt lại có chủ đích để phục vụ một lệnh hoặc script, hãy hiểu rằng việc gán `PATH` có thể thay đổi chương trình nào được tìm thấy. Đoạn trên **chỉ minh họa cú pháp**: không cần chạy lệnh gán `PATH` này trong phiên làm việc của bạn.

### 3.1. Dấu `/` không phân cách các mục PATH

Xét một mục `/home/user/tools/bin`. Dấu `/` tạo cấu trúc thư mục:

```text
/
└── home
    └── user
        └── tools
            └── bin
```

Toàn bộ `/home/user/tools/bin` vẫn là **một mục** trong `PATH`. Khi ghép thêm `/usr/bin` vào danh sách, dùng dấu hai chấm:

```bash
# Ví dụ đọc, không thay đổi môi trường.
printf '%s\n' '/home/user/tools/bin:/usr/bin'
```

### 3.2. Khoảng trắng trong tên thư mục không phải dấu tách PATH

Đường dẫn `/home/user/My Tools/bin` có khoảng trắng nhưng vẫn có thể là **một mục** trong danh sách `PATH`. Shell không dùng khoảng trắng để phân tách các mục `PATH` theo cơ chế tìm lệnh thông thường.

```bash
# Ví dụ có tên thư mục chứa khoảng trắng.
tool_dir="$HOME/My Tools/bin"
printf 'Mot thu muc: <%s>\n' "$tool_dir"

# Minh họa cách tạo một chuỗi danh sách hai thư mục.
example_path="$tool_dir:/usr/bin"
printf 'Danh sach: <%s>\n' "$example_path"
```

Dấu nháy kép cần thiết để khi sử dụng các biến trong nhiều câu lệnh, giá trị chứa khoảng trắng không bị tách thành các đối số ngoài ý muốn. Nó **không thay thế** dấu phân cách `:` của danh sách `PATH`.

### 3.3. Dấu `:` bên trong tên thư mục là một trường hợp khó

Trên nhiều hệ thống tệp Unix-like, dấu `:` có thể xuất hiện trong tên một thư mục. Nhưng khi một chuỗi `PATH` dùng chính `:` để phân cách danh sách, tên thư mục có dấu này **không thể được biểu diễn nguyên vẹn theo quy ước đơn giản thông thường của PATH**. Không nên nghĩ rằng thêm dấu nháy kép xung quanh một mục sẽ luôn giải quyết được vấn đề: dấu nháy trong giá trị `PATH` không tạo ra một cú pháp CSV có khả năng escape dấu phân cách chung.

Khi thiết kế tên thư mục chứa chương trình, nên tránh ký tự dùng làm dấu phân cách `PATH` của môi trường đích.

## 4. Windows gốc dùng dấu chấm phẩy `;`

Trong môi trường Windows gốc (CMD, Windows PowerShell, PowerShell 7 chạy trực tiếp trên Windows), danh sách thư mục trong biến môi trường `PATH` thường dùng dấu chấm phẩy **`;`**.

```text
C:\Tools;C:\Program Files\App\bin;C:\Windows\System32
```

Danh sách này có ba thư mục. Dấu `:` trong `C:\Tools` là **một phần của cú pháp ổ đĩa** (`C:`), không phải dấu phân cách danh sách `PATH`.

Đây là một nguyên nhân quan trọng khiến ta không thể “đổi `;` thành `:` rồi hy vọng Windows đọc như Unix”. Ví dụ:

```text
ĐÚNG theo quy ước PATH Windows:
C:\Tools;D:\SDK\bin

SAI nếu tách Windows PATH theo dấu hai chấm:
C  \Tools;D  \SDK\bin
^         ^
dấu ':' thuộc C: và D:, không phân cách mục PATH
```

Đường dẫn UNC như `\\server\share\tools` cũng là một mục đường dẫn Windows có thể xuất hiện trong một số môi trường, nhưng việc chạy chương trình từ mạng còn phụ thuộc chính sách bảo mật, quyền truy cập và cách công cụ sử dụng đường dẫn.

### 4.1. PATH Windows không nhất thiết chỉ chứa các thư mục dưới `C:\`

Một mục có thể nằm trên ổ `D:`, trong thư mục chứa khoảng trắng, thư mục người dùng hoặc đường dẫn được cung cấp bởi hệ thống triển khai. Dấu chấm phẩy vẫn là dấu ngăn cách **các mục**, bất kể nội dung từng mục có dấu `\` hay dấu `:` của ký hiệu ổ đĩa.

Ví dụ:

```text
C:\Windows\System32;D:\Dev Tools\bin;C:\Users\Demo\AppData\Local\Programs\Tool
```

Nếu muốn đưa một thư mục có dấu cách vào `PATH`, giá trị thư mục trong danh sách thường được lưu **không kèm dấu nháy bao quanh chính mục đó**; việc đặt dấu nháy dùng khi **gán hoặc chạy lệnh** theo cú pháp shell, không phải để tạo một định dạng phân cách mới bên trong `PATH`.

### 4.2. PATH và PATHEXT khác nhau

Trong CMD, `PATH` giúp tìm **thư mục**, còn `PATHEXT` quy định những phần mở rộng tệp thực thi hoặc script có thể được thử khi bạn gọi một tên không có phần mở rộng, ví dụ `tool` có thể được xem xét tương ứng với `tool.exe`, `tool.cmd`, `tool.bat` theo quy tắc của môi trường Windows.

```bat
@echo off
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
```

`PATHEXT` cũng thường là một danh sách dùng dấu chấm phẩy, nhưng nó chứa **phần mở rộng tệp**, không phải thư mục. Không được nhầm việc chỉnh `PATHEXT` với việc chỉnh `PATH`.

## 5. Phân biệt dấu phân cách danh sách và dấu phân cách thư mục

Hãy tưởng tượng `PATH` là **một danh sách địa chỉ**. Dấu `:` hoặc `;` chia danh sách thành những địa chỉ riêng; còn `/` hoặc `\` mô tả các cấp thư mục bên trong từng địa chỉ.

```mermaid
flowchart TD
    A["PATH là một chuỗi chứa các thư mục"] --> B{"Môi trường sử dụng quy ước nào?"}
    B -->|Unix-like| C["Tách danh sách bằng dấu :"]
    B -->|Windows gốc| D["Tách danh sách bằng dấu ;"]
    C --> E["Mỗi mục: ví dụ /usr/local/bin"]
    D --> F["Mỗi mục: ví dụ C:\\Tools\\bin"]
    E --> G["Tìm chương trình theo quy tắc shell"]
    F --> G
```

Một cách kiểm tra đơn giản:

| Chuỗi | Là gì? | Dấu có ý nghĩa |
| --- | --- | --- |
| `/usr/local/bin` | Một đường dẫn thư mục Unix-like. | `/` ngăn cách cấp thư mục. |
| `/usr/local/bin:/usr/bin` | Hai mục `PATH` Unix-like. | `:` ngăn cách hai thư mục. |
| `C:\Tools\bin` | Một đường dẫn thư mục Windows. | `:` chỉ định ổ đĩa; `\` ngăn cấp thư mục. |
| `C:\Tools\bin;D:\SDK\bin` | Hai mục `PATH` Windows. | `;` ngăn cách hai thư mục. |

Một đường dẫn đầy đủ tới chương trình như `/usr/bin/git` hoặc `C:\Tools\git.exe` là một khái niệm khác với `PATH`. Khi gọi bằng đường dẫn đầy đủ, shell thường không phải tìm tên chương trình qua danh sách `PATH` giống trường hợp chỉ gõ `git`.

## 6. Cách xem PATH trong Bash

Trong Bash trên Unix-like, bạn có thể xem giá trị hiện tại:

```bash
printf 'PATH=%s\n' "$PATH"
```

Đây là thao tác quan sát, không sửa môi trường. Không dùng `echo $PATH` khi muốn bảo toàn cách hiển thị giá trị của biến vì việc mở rộng không có dấu nháy có thể bị ảnh hưởng bởi các quy tắc shell và cách `echo` diễn giải đối số.

Nếu muốn xem mỗi mục trên một dòng để kiểm tra dấu `:`, có thể dùng đoạn **Bash** sau. Nó giữ được các mục rỗng ở đầu, giữa và cuối chuỗi:

```bash
path_rest="${PATH-}"
index=0

while :; do
    entry="${path_rest%%:*}"
    printf '%02d: <%s>\n' "$index" "$entry"

    if [[ "$path_rest" != *:* ]]; then
        break
    fi

    path_rest="${path_rest#*:}"
    ((index += 1))
done
```

Ví dụ đầu vào `/usr/local/bin:/usr/bin:/bin` sẽ được trình bày thành:

```text
00: </usr/local/bin>
01: </usr/bin>
02: </bin>
```

Nếu có hai dấu `:` liền nhau hoặc dấu `:` ở đầu/cuối, đoạn kiểm tra sẽ hiển thị phần tử `<>`. Điều đó hữu ích để phát hiện trường hợp có thể khiến chương trình được tìm ngay trong thư mục làm việc hiện tại.

### 6.1. Tìm đường dẫn thực tế mà Bash chọn

```bash
# Xem shell đang nhận diện lệnh git như thế nào.
command -v git

# Xem nhiều khả năng phân giải (alias, function, builtin, file...) trong Bash.
type -a git
```

Không nên xem kết quả `command -v` là bằng chứng tuyệt đối về mọi cơ chế tìm lệnh. Bash có thể gặp alias, function hoặc builtin trước khi sử dụng đường dẫn chương trình ngoài. Sau khi thay đổi `PATH` trong Bash, nếu vẫn thấy kết quả tìm lệnh được ghi nhớ từ trước, có thể xem xét cơ chế **hash command** và dùng `hash -r` khi phù hợp. Không cần xóa mọi cache hoặc thay đổi cấu hình hệ thống chỉ để thử ví dụ.

## 7. Cách xem PATH trong PowerShell

PowerShell dùng `$env:Path` (hoặc `$env:PATH` ở nhiều môi trường) để đọc biến môi trường. Trên Windows, cách viết `Path`/`PATH` nhìn chung được xử lý không phân biệt hoa thường trong môi trường Windows; trên Linux/macOS, tên biến môi trường là phân biệt hoa thường nên nên dùng `PATH` nhất quán.

```powershell
# Chỉ đọc, không sửa PATH.
Write-Output $env:PATH
```

PowerShell 7 chạy trên Windows, Linux và macOS. Vì vậy, dùng `;` cố định trong mọi script PowerShell là không đúng nếu script cần chạy trên Unix-like.

.NET có hằng số thích hợp:

```powershell
$delimiter = [System.IO.Path]::PathSeparator
Write-Output "Dau phan cach danh sach PATH cua he dieu hanh: [$delimiter]"
```

Giá trị dự kiến:

- Trên **Windows**: `;`.
- Trên **Linux/macOS** khi dùng .NET/PowerShell gốc của nền tảng đó: `:`.

Hằng số này thể hiện **quy ước danh sách đường dẫn của hệ điều hành mà .NET đang chạy**. Với môi trường lai như Git Bash gọi chương trình Windows gốc, cần xem cụ thể chuỗi `PATH` thuộc định dạng của **shell hay tiến trình nào** trước khi áp dụng.

### 7.1. Tách PATH thành các mục trong PowerShell

```powershell
$delimiter = [System.IO.Path]::PathSeparator
$pathText = [string]$env:PATH

# Split theo ký tự phân cách của nền tảng; giữ cả mục rỗng để chẩn đoán.
$entries = $pathText.Split([char[]]@($delimiter))

$index = 0
foreach ($entry in $entries) {
    '{0:D2}: <{1}>' -f $index, $entry
    $index++
}
```

Đoạn trên sử dụng phương thức tách chuỗi của .NET, thay vì viết cố định `-split ';'` hoặc `-split ':'`. Nếu dùng toán tử `-split` của PowerShell, nhớ rằng tham số mẫu tách là **biểu thức chính quy**, nên với ký tự đặc biệt nói chung cần escape thích hợp.

### 7.2. Kiểm tra lệnh trong PowerShell

```powershell
Get-Command git -All -ErrorAction SilentlyContinue
```

Lệnh `Get-Command` có thể trả về cmdlet, function, alias, script hoặc chương trình ngoài. Trên Windows, bạn cũng có thể tham khảo `where.exe git` để tìm tệp thực thi theo cơ chế của công cụ `where.exe`. Trong PowerShell, cần ghi rõ `where.exe` vì `where` có thể là alias của `Where-Object`; kết quả của `where.exe` không phải lúc nào cũng trùng hoàn toàn với mọi quy tắc phân giải của PowerShell.

## 8. Cách xem PATH trong CMD trên Windows

Trong CMD, biến môi trường được tham chiếu bằng `%NAME%`:

```bat
@echo off
echo %PATH%

rem Kiem tra duong dan mot chuong trinh theo co che cua where.exe.
where git
```

Trên CMD, dấu `;` tách các mục của `PATH`; dấu `\` thường được dùng trong từng đường dẫn. `where` là công cụ hỗ trợ chẩn đoán chương trình có thể tìm thấy trong ngữ cảnh Windows, nhưng đường dẫn mà ứng dụng khác thực sự chọn còn chịu ảnh hưởng của quy tắc phân giải lệnh, phần mở rộng, thư mục làm việc và cách ứng dụng khởi chạy tiến trình.

**Cú pháp CMD khác Bash và PowerShell:**

| Mục đích | Bash trên Unix-like | CMD trên Windows | PowerShell |
| --- | --- | --- | --- |
| In giá trị PATH | `printf '%s\n' "$PATH"` | `echo %PATH%` | `$env:PATH` |
| Dấu phân cách mặc định | `:` | `;` | Phụ thuộc hệ điều hành chạy PowerShell |
| Xem lệnh Git được tìm thấy | `command -v git` | `where git` | `Get-Command git` |
| Biến môi trường trong cú pháp lệnh | `$PATH` | `%PATH%` | `$env:PATH` |
| Thêm thư mục cho phiên hiện tại | `export PATH="/opt/tools/bin:$PATH"` | `set "PATH=C:\Tools;%PATH%"` | Gán `$env:PATH` bằng dấu phù hợp |

Đừng dùng `%PATH%` trong Bash hoặc `$PATH` để đọc biến môi trường trên Windows PowerShell theo cùng một ý nghĩa như Bash.

## 9. Cách thêm thư mục vào PATH mà không làm hỏng danh sách

Về mặt cú pháp, “thêm thư mục” nghĩa là **nối thêm một mục** và một dấu phân cách **đúng môi trường**. Thêm vào đầu danh sách (*prepend*) và cuối danh sách (*append*) có hệ quả khác nhau về ưu tiên tìm chương trình.

### 9.1. Bash trên Unix-like

Nếu muốn chương trình trong `$HOME/.local/bin` được tìm thấy trước chương trình trùng tên ở các thư mục sau, có thể **thêm vào đầu** `PATH`:

```bash
tool_dir="$HOME/.local/bin"

if [[ -d "$tool_dir" ]]; then
    if [[ -n "${PATH-}" ]]; then
        export PATH="$tool_dir:$PATH"
    else
        export PATH="$tool_dir"
    fi
fi
```

Ví dụ kiểm tra thư mục có tồn tại trước khi thêm; nó không cần quyền quản trị và chỉ sửa **môi trường của phiên Bash hiện tại**. Nếu muốn giữ thứ tự ưu tiên của các công cụ sẵn có, có thể **thêm vào cuối**:

```bash
tool_dir="$HOME/.local/bin"

if [[ -d "$tool_dir" ]]; then
    if [[ -n "${PATH-}" ]]; then
        export PATH="$PATH:$tool_dir"
    else
        export PATH="$tool_dir"
    fi
fi
```

**Vì sao cần xử lý `PATH` rỗng?** Nếu nối vô điều kiện `PATH="$tool_dir:$PATH"` khi `PATH` đang rỗng, kết quả kết thúc bằng dấu `:`. Trong nhiều shell Unix-like, mục rỗng có thể biểu thị **thư mục làm việc hiện tại**, gây khác biệt tìm lệnh và rủi ro bảo mật. Điều kiện trên tránh tạo thêm mục rỗng không chủ ý.

Trước khi thêm một đường dẫn vào `PATH`, cần biết thư mục đó đáng tin cậy và có những chương trình nào. Cách viết này dùng một thư mục do người dùng kiểm soát; không có nghĩa mọi thư mục người dùng đều an toàn trong một tiến trình đặc quyền.

### 9.2. PowerShell đa nền tảng

PowerShell có thể lấy dấu phân cách từ hệ điều hành đang chạy:

```powershell
$toolDir = Join-Path $HOME 'tools'
$delimiter = [System.IO.Path]::PathSeparator

if (Test-Path -LiteralPath $toolDir -PathType Container) {
    if ([string]::IsNullOrEmpty($env:PATH)) {
        $env:PATH = $toolDir
    } else {
        $env:PATH = "$toolDir$delimiter$env:PATH"
    }
}
```

Khi chạy PowerShell gốc trên Windows, biểu thức dùng `;`; khi chạy PowerShell gốc trên Linux/macOS, nó dùng `:`. `Join-Path` xây đường dẫn thư mục theo provider phù hợp, còn `PathSeparator` chọn dấu ngăn cách **danh sách**; hai chức năng này khác nhau.

Đoạn trên sửa `PATH` của tiến trình PowerShell hiện tại và có thể ảnh hưởng các tiến trình con được khởi chạy sau đó. Nó **không tự sửa PATH vĩnh viễn** của mọi terminal hay toàn hệ thống.

### 9.3. CMD trên Windows

```bat
@echo off
rem Them C:\Tools o dau PATH chi trong phien CMD hien tai.
set "PATH=C:\Tools;%PATH%"

rem Kiem tra lai gia tri.
echo %PATH%
```

Cú pháp `set "PATH=..."` đặt dấu nháy bao quanh **toàn phép gán**, giúp tránh đưa dấu nháy và khoảng trắng thừa vào giá trị. Đường dẫn ở ví dụ cần được kiểm tra là thư mục tin cậy và có tồn tại trước khi dùng. Nếu `PATH` đã rỗng hoặc chưa được định nghĩa, cách nối cố định này có thể tạo thành phần rỗng; script dùng trong môi trường thực tế nên xử lý riêng trường hợp đó.

Lệnh `set` chỉ đổi biến ở phiên CMD hiện tại. Muốn thay đổi môi trường đã lưu cho các phiên mới trên Windows, cần sử dụng cơ chế cấu hình môi trường phù hợp và hiểu rõ phạm vi người dùng/máy; không dùng `setx PATH ...` một cách máy móc vì có thể phát sinh khác biệt về độ dài, cách mở rộng giá trị và việc không cập nhật phiên hiện tại.

## 10. Git Bash, Cygwin, MSYS2 và WSL: đừng chỉ nhìn hệ điều hành chủ

Một máy Windows có thể chạy nhiều môi trường shell với quy ước đường dẫn khác nhau.

| Môi trường | Cách biểu diễn PATH thường gặp | Điểm cần lưu ý |
| --- | --- | --- |
| **CMD trên Windows** | Các thư mục Windows, tách bằng `;`. | Có đường dẫn ổ đĩa `C:\...` và cơ chế tìm lệnh Windows. |
| **Windows PowerShell / PowerShell 7 trên Windows** | Thường dùng `;`. | `[IO.Path]::PathSeparator` trả dấu theo Windows. |
| **Git Bash (MSYS2) trên Windows** | Trong phiên Bash, thường là các đường dẫn kiểu Unix/MSYS2 tách bằng `:`. | Có cơ chế chuyển đổi đường dẫn/môi trường khi giao tiếp với chương trình Windows; không đồng nhất mọi chuỗi PATH giữa hai bên. |
| **Cygwin Bash trên Windows** | Thường dùng quy ước POSIX, dấu `:`. | Có lớp môi trường Unix-like và quy tắc chuyển đổi riêng. |
| **WSL (Linux trong Windows)** | `PATH` bên trong Linux thường dùng `:` và đường dẫn Linux, ví dụ `/usr/bin`. | Đây là môi trường Linux, dù máy chủ là Windows; việc đưa đường dẫn Windows vào có quy tắc chuyển đổi/mount riêng. |
| **PowerShell 7 trên Linux/macOS** | Dùng `:` theo nền tảng Unix-like. | Dấu `;` là cú pháp phân tách câu lệnh trong PowerShell, không phải dấu mặc định phân cách `PATH` ở đây. |

**Hai câu hỏi cần xác nhận:** Bạn đang đọc `PATH` **bên trong tiến trình/shell nào**, và chuỗi đó dùng **quy ước của môi trường nào**?

Ví dụ một phiên Git Bash trên Windows có thể hiển thị:

```bash
printf '%s\n' "$PATH"
```

Kết quả có thể gồm các thư mục như `/usr/bin:/mingw64/bin:/c/Windows/System32`, dùng `:` trong biểu diễn POSIX của Bash. Trong khi đó, CMD chạy trực tiếp trên Windows vẫn dùng `C:\...;C:\...`. Việc chuyển `PATH` giữa Git Bash và chương trình Windows gốc có thể cần cơ chế chuyển đổi của môi trường; **không thay mọi dấu `:` bằng `;` bằng phép thay chuỗi đơn giản**, vì sẽ làm hỏng cả dấu `:` của ký hiệu ổ đĩa Windows nếu có.

Trong WSL, một thư mục Windows có thể được mount dưới dạng `/mnt/c/...`, nhưng vị trí và việc tự đưa Windows PATH vào WSL phụ thuộc cấu hình. Một script Bash trong WSL phải xử lý `PATH` theo **quy ước Linux**, không theo CMD chỉ vì máy tính vật lý dùng Windows.

## 11. Viết mã đa nền tảng: lấy dấu phân cách từ runtime

Nếu bạn viết chương trình thao tác trực tiếp với `PATH`, nên dùng hằng số của runtime hoặc thư viện, thay vì suy dấu từ giao diện terminal.

### Python: `os.pathsep` khác `os.sep`

```python
import os

path_value = os.environ.get("PATH", "")

print("PATH list separator:", repr(os.pathsep))
print("Directory separator:", repr(os.sep))

entries = path_value.split(os.pathsep)
for index, entry in enumerate(entries):
    print(f"{index:02}: {entry!r}")
```

- `os.pathsep`: dấu tách **các mục trong danh sách PATH**, thường `:` trên Unix-like và `;` trên Windows.
- `os.sep`: dấu tách **thành phần đường dẫn thư mục**, thường `/` trên Unix-like và `\` trên Windows.

Hai hằng số không được dùng thay thế cho nhau.

Nếu bạn dùng Python native trên Windows để xử lý chuỗi `PATH` của một phiên Git Bash, `os.pathsep` phản ánh môi trường **Python đang chạy**, không nhất thiết phản ánh định dạng chuỗi đặc thù mà Git Bash vừa cung cấp. Cần xác định nguồn dữ liệu trước khi áp dụng.

### PowerShell/.NET: `PathSeparator` và `DirectorySeparatorChar`

```powershell
Write-Output "PATH list delimiter: $([IO.Path]::PathSeparator)"
Write-Output "Directory delimiter: $([IO.Path]::DirectorySeparatorChar)"
```

- `[IO.Path]::PathSeparator` dành cho danh sách đường dẫn theo quy ước runtime.
- `[IO.Path]::DirectorySeparatorChar` dành cho thành phần của một đường dẫn.
- `Join-Path` hoặc các hàm đường dẫn của thư viện thường thích hợp hơn việc tự ghép `\` và `/` vào các đường dẫn phức tạp.

Trong JavaScript chạy Node.js, các hằng số tương tự là `path.delimiter` (cho danh sách PATH) và `path.sep` (cho thành phần thư mục). Nguyên tắc xuyên suốt là **xác định chức năng của dấu phân cách**, sau đó dùng API đúng mục đích.

## 12. Thứ tự PATH ảnh hưởng tới lệnh thực sự được chạy

Dấu phân cách đúng chưa đủ để bảo đảm kết quả như mong đợi. **Thứ tự** thư mục cũng quan trọng.

Giả sử hai thư mục đều có chương trình `tool`:

```text
/opt/team-v1/bin/tool
/opt/team-v2/bin/tool
```

Trong Bash, nếu `PATH=/opt/team-v1/bin:/opt/team-v2/bin`, việc tìm chương trình ngoài tên `tool` thông thường ưu tiên thư mục `team-v1` trước. Đảo thứ tự hai mục có thể đổi chương trình được chọn.

Trên Windows, quy tắc tìm lệnh còn phụ thuộc CMD, PowerShell, phần mở rộng, thư mục làm việc và API khởi chạy chương trình. Một `tool.cmd` và `tool.exe` có thể chịu ảnh hưởng của `PATHEXT` và ngữ cảnh thực thi. Do đó, đừng diễn giải `PATH` là **toàn bộ quy tắc tìm lệnh** của mọi chương trình.

Kiểm tra từng môi trường:

```bash
# Bash: nơi lệnh node được phân giải trong phiên này.
command -v node
type -a node
```

```powershell
# PowerShell: các ứng viên có tên node trong ngữ cảnh phiên.
Get-Command node -All -ErrorAction SilentlyContinue
```

Sau khi tìm được ứng viên, có thể kiểm tra phiên bản chương trình bằng lệnh chỉ đọc, ví dụ `node --version` khi đã cài Node.js. Nếu chương trình không tồn tại hoặc PATH cấu hình sai, các lệnh kiểm tra có thể không cho ra đường dẫn.

## 13. Thành phần rỗng trong PATH: một lỗi nhỏ có thể đáng ngại

Trên nhiều shell và hệ Unix-like, mục rỗng trong `PATH` có thể được hiểu là **thư mục làm việc hiện tại**. Ví dụ:

```text
/usr/bin:/bin        -> hai thư mục /usr/bin và /bin
:/usr/bin            -> một mục rỗng ở đầu, sau đó /usr/bin
/usr/bin:            -> /usr/bin, sau đó một mục rỗng
/usr/bin::/bin       -> /usr/bin, mục rỗng, rồi /bin
```

Bash và các cơ chế tìm lệnh tương ứng có thể hiểu các mục rỗng đó là dấu hiệu cần xét thư mục làm việc hiện tại. Nếu thư mục hiện tại chứa chương trình giả mạo trùng tên, một lệnh được gọi bằng tên đơn giản có thể vô tình chạy chương trình ngoài ý định.

Bởi vậy:

- Tránh tạo `:` thừa do nối chuỗi khi `PATH` rỗng.
- Tránh thêm `.` hoặc thư mục không tin cậy lên đầu `PATH` của tiến trình đặc quyền.
- Không tự động đưa thư mục dự án của người khác vào đầu `PATH` rồi chạy lệnh quản trị.
- Với tác vụ nhạy cảm, cân nhắc đường dẫn tuyệt đối tới chương trình đã được xác minh hoặc một môi trường `PATH` được kiểm soát.

Trên Windows, quy tắc tìm chương trình trong thư mục hiện tại **không hoàn toàn giống Bash**; CMD và một số API Windows có thể xét thư mục hiện tại theo cơ chế riêng. PowerShell lại thường yêu cầu `.\tool.exe` khi gọi trực tiếp một chương trình trong thư mục hiện tại mà thư mục đó không thuộc cơ chế tìm lệnh đang áp dụng. Vì vậy, **đừng suy từ mục rỗng của PATH Unix sang hành vi Windows** mà không kiểm tra tài liệu của công cụ.

### 13.1. PATH có thể chứa thư mục không tồn tại

Một mục `PATH` trỏ đến thư mục không tồn tại có thể được bỏ qua hoặc không tìm được lệnh tại đó, tùy chương trình. Điều này không tự động làm toàn bộ biến `PATH` vô hiệu. Tuy nhiên, danh sách dài chứa nhiều thư mục thiếu hoặc trùng lặp có thể làm gỡ lỗi khó hơn và gây khác biệt môi trường.

Khi chuẩn hóa danh sách, không nên tự động xóa mọi mục trùng theo so sánh chuỗi đơn giản: các quy tắc chữ hoa/chữ thường, symlink, quyền truy cập hoặc đường dẫn tương đối khác nhau giữa nền tảng. Hãy kiểm tra tác động lên quy tắc tìm lệnh trước khi sửa cấu hình dùng chung.

## 14. Phạm vi thay đổi PATH và cách lưu cấu hình

Một câu lệnh sửa `PATH` trong shell thường chỉ thay đổi **môi trường tiến trình shell hiện tại** và những tiến trình con mới nhận giá trị đó.

- Trong **Bash**, `export PATH="..."` sửa biến của Bash hiện tại. Nếu lệnh nằm trong script chạy bằng `bash script.sh`, thay đổi ở Bash con không tự quay ngược về Bash cha. Muốn tác động tới phiên Bash hiện tại từ script **đáng tin cậy**, có thể dùng `source`, nhưng cần hiểu rằng mọi lệnh trong script được thực thi với quyền của phiên.
- Trong **PowerShell**, `$env:PATH = ...` thay đổi môi trường của tiến trình PowerShell hiện tại. Khi gọi `pwsh -File script.ps1` để tạo tiến trình PowerShell mới, thay đổi trong tiến trình đó không tự sửa tiến trình cha.
- Trong **CMD**, `set "PATH=..."` thay đổi phiên CMD hiện tại; `cmd /c ...` tạo phiên CMD mới mà thay đổi không tự quay lại cha.

Để cấu hình cho **những phiên sau**, mỗi hệ điều hành và shell có cơ chế riêng, chẳng hạn tệp cấu hình khởi động Bash/Zsh, cấu hình môi trường người dùng/hệ thống Windows, công cụ quản lý phiên hoặc cách CI/CD truyền biến giữa các job. Việc sửa một tệp cấu hình không tự thay đổi môi trường của mọi tiến trình đang chạy.

Không nên thêm lệnh sửa `PATH` vĩnh viễn chỉ để thử một ví dụ trong bài học. Trước khi thay đổi cấu hình chung, hãy có bản ghi giá trị ban đầu và xác định nơi sẽ nhận thay đổi.

## 15. Chẩn đoán lỗi do dấu phân cách PATH

Một tình huống phổ biến là chạy lệnh `tool --version` và nhận thông báo “command not found” trong Bash hoặc “not recognized” trong CMD.

Hãy kiểm tra có hệ thống:

1. **Xác định shell và môi trường:** Bash trên Linux/WSL/Git Bash, CMD hay PowerShell? Đừng suy chỉ từ tên ứng dụng terminal.
2. **Đọc `PATH` của chính tiến trình bị lỗi:** `printf '%s\n' "$PATH"` trong Bash, `echo %PATH%` trong CMD, `$env:PATH` trong PowerShell.
3. **Kiểm tra dấu phân cách đúng ngữ cảnh:** `:` cho PATH kiểu Unix, `;` cho PATH Windows gốc. Dấu `:` của `C:` không phải dấu phân cách mục.
4. **Tách danh sách và kiểm tra từng thư mục:** Có dấu phân cách lặp, mục rỗng, đường dẫn không tồn tại, dấu nháy lạc chỗ hoặc khoảng trắng thừa?
5. **Xác định chương trình thực sự có ở đâu:** Kiểm tra đúng thư mục chứa tệp chạy, không chỉ thư mục dự án cha. Một công cụ có thể nằm ở `bin` bên trong thư mục cài đặt.
6. **Kiểm tra thứ tự tìm lệnh:** Có phiên bản khác của cùng chương trình đứng trước trong `PATH` không? Kiểm tra bằng `type -a` hoặc `Get-Command -All` khi phù hợp.
7. **Kiểm tra cú pháp và quyền thực thi:** Trên Unix-like, tệp có thể thiếu quyền thực thi; trên Windows, phần mở rộng và chính sách chạy script có thể ảnh hưởng.
8. **Kiểm tra phạm vi cập nhật:** Có phải `PATH` đã thay đổi trong script/tiến trình con, trong khi bạn lại kiểm tra lệnh từ terminal cha? Phiên mới đã nhận cấu hình chưa?
9. **Đọc stderr và mã thoát:** Không mặc định mọi lỗi gọi lệnh là lỗi `PATH`; chương trình có thể tồn tại nhưng tự thất bại khi chạy.

### Ví dụ chẩn đoán nhanh trong Bash

```bash
printf 'PATH=%s\n' "$PATH"
type -a git
git --version
```

Nếu `type -a git` báo không tìm được lệnh, hãy kiểm tra cài đặt Git và các thư mục hiện có. `git --version` chỉ có ích khi chương trình thực sự được tìm thấy.

### Ví dụ chẩn đoán nhanh trong PowerShell

```powershell
Write-Output "PATH list separator: $([IO.Path]::PathSeparator)"
Get-Command git -All -ErrorAction SilentlyContinue
```

Nếu đầu ra không có Git, cần kiểm tra cách cài đặt và môi trường của phiên PowerShell đó, thay vì gán ngay một đường dẫn không xác minh vào `PATH`.

## 16. Các lỗi thường gặp

| Sai lầm | Hệ quả có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Tách `PATH` Windows bằng `:` | `C:\Tools` bị cắt thành các đoạn sai. | Dùng `;` trong môi trường Windows gốc. |
| Tách `PATH` Linux bằng `;` | Nhiều thư mục bị gộp thành một chuỗi. | Dùng `:` trong môi trường Unix-like. |
| Nhầm `/` hoặc `\` là dấu tách các mục PATH | Không phân biệt một thư mục với nhiều thư mục. | Tách danh sách bằng dấu riêng của nền tảng. |
| Thêm `:` hoặc `;` dư khi PATH rỗng | Có thể tạo mục rỗng; hành vi khác theo môi trường. | Kiểm tra giá trị hiện tại trước khi nối. |
| Lưu nguyên dấu nháy bao quanh từng thư mục vào PATH | Một số công cụ không phân giải mục như mong đợi. | Quote **lệnh gán** cho đúng shell; lưu chuỗi đường dẫn đúng quy ước. |
| Dùng `;` cho PowerShell đang chạy trên Linux | `PATH` không theo quy ước Unix. | Dùng `[IO.Path]::PathSeparator` hoặc runtime tương ứng. |
| Thấy Windows nên luôn dùng `;` trong Git Bash/WSL | Định dạng `PATH` của môi trường Unix-like bên trong khác Windows gốc. | Xác nhận quy ước của tiến trình thực sự sử dụng `PATH`. |
| Đưa thư mục không đáng tin lên đầu PATH | Có thể chạy nhầm chương trình trùng tên. | Kiểm tra thư mục, thứ tự và dùng đường dẫn tuyệt đối khi cần. |
| Sửa PATH ở Bash con rồi mong Bash cha đổi theo | Terminal cha vẫn dùng môi trường cũ. | Sửa đúng tiến trình hoặc dùng cơ chế cấu hình phiên phù hợp. |
| Dùng `where` trong PowerShell mà không chỉ rõ `.exe` | Có thể gọi alias `Where-Object`. | Sử dụng `where.exe` khi muốn chạy công cụ Windows. |

## 17. Tình huống thực tế: công cụ hoạt động trên CMD nhưng không có trong WSL

Một nhóm phát triển cài chương trình ở `C:\DevTools\bin`, thêm thư mục này vào Windows `PATH` rồi kiểm tra thành công từ CMD:

```bat
where tool
```

Sau đó mở WSL và nhập:

```bash
command -v tool
```

Lệnh thứ hai có thể không tìm thấy chương trình vì đang kiểm tra **môi trường Linux** với `PATH` khác, dù cả hai nằm trên cùng máy tính. Kể cả khi WSL được cấu hình nhập một phần Windows PATH, đường dẫn có thể xuất hiện ở dạng Linux như `/mnt/c/DevTools/bin`; chương trình Windows có thực sự chạy được hay không còn phụ thuộc cách tích hợp WSL và loại chương trình.

Quy trình xử lý hợp lý:

- Xác định chương trình thuộc môi trường Windows hay Linux; một công cụ Windows không tự trở thành executable Linux chỉ vì một thư mục được thêm vào `PATH`.
- Kiểm tra giá trị `PATH` và dấu phân cách **bên trong WSL**, không sao chép trực tiếp chuỗi `C:\DevTools\bin;...` từ CMD.
- Dùng cơ chế tích hợp và đường dẫn phù hợp để chạy chương trình Windows từ WSL khi nền tảng hỗ trợ; hoặc cài phiên bản Linux riêng nếu đó là nhu cầu của dự án.
- Kiểm tra lệnh thực tế, mã thoát và phiên bản công cụ trước khi đưa vào script tự động hóa.

Tình huống này cho thấy dấu phân cách là một phần của **môi trường thực thi**, không phải chỉ là thuộc tính của phần cứng.

## 18. Bài tập tự kiểm tra

### Bài 1 — Xác định dấu phân cách

Cho hai chuỗi:

```text
A = /opt/acme/bin:/usr/local/bin:/usr/bin
B = C:\Acme\bin;D:\SDK\bin;C:\Windows\System32
```

**Câu hỏi:** Chuỗi nào dùng định dạng PATH Unix-like, chuỗi nào dùng định dạng Windows gốc? Mỗi chuỗi có bao nhiêu mục?

**Đáp án gợi ý:** `A` dùng dấu `:`, `B` dùng dấu `;`; cả hai có ba mục.

### Bài 2 — Vì sao không thể `split(':')` trên Windows PATH?

```text
C:\Tools;D:\Apps\bin
```

**Câu hỏi:** Nếu tách bằng `:` thì sai chỗ nào?

**Đáp án gợi ý:** Hai dấu `:` thuộc tiền tố ổ đĩa `C:` và `D:`. Dấu phân cách đúng giữa hai mục `PATH` là `;`.

### Bài 3 — Hai loại dấu phân cách

**Câu hỏi:** Trong đường dẫn `C:\Program Files\App\bin`, dấu `\` có cùng nhiệm vụ với dấu `;` giữa hai mục `PATH` không?

**Đáp án gợi ý:** Không. Dấu `\` chia thành phần của **một đường dẫn**; dấu `;` chia **danh sách nhiều đường dẫn** trên Windows.

### Bài 4 — Phát hiện mục rỗng

```text
PATH=/usr/bin::/bin:
```

**Câu hỏi:** Có bao nhiêu mục khi tách theo dấu `:`, và tại sao cần chú ý?

**Đáp án gợi ý:** Có bốn mục: `/usr/bin`, một mục rỗng, `/bin` và một mục rỗng cuối chuỗi. Trên nhiều môi trường Unix-like, mục rỗng có thể khiến thư mục làm việc hiện tại được xét khi tìm chương trình.

### Bài 5 — PowerShell đa nền tảng

Một script PowerShell cần thêm thư mục `tools` vào `PATH` và chạy trên cả Windows lẫn Linux.

**Câu hỏi:** Nên dùng dấu `;` cố định hay `[IO.Path]::PathSeparator`? Vì sao?

**Đáp án gợi ý:** Dùng `[IO.Path]::PathSeparator` khi xử lý PATH theo quy ước hệ điều hành mà PowerShell/.NET đang chạy. Nó trả `;` trên Windows và `:` trên Unix-like; đồng thời cần xử lý giá trị `PATH` rỗng và kiểm tra thư mục trước khi thêm.

### Bài 6 — Khoảng trắng trong thư mục

```text
C:\Program Files\Demo\bin;C:\Windows\System32
```

**Câu hỏi:** Dấu cách trong `Program Files` có làm danh sách thành ba mục không?

**Đáp án gợi ý:** Không. Danh sách Windows được phân cách bằng `;`, nên đây vẫn là hai mục. Khi xây câu lệnh cần quote đúng theo CMD hoặc PowerShell để bảo toàn đường dẫn có dấu cách.

### Bài 7 — Bash và Git Bash

**Câu hỏi:** Vì sao khi đang sử dụng Git Bash trên Windows, bạn không nên lấy nguyên `PATH` của CMD rồi tách bằng `:`?

**Đáp án gợi ý:** Git Bash có thể dùng biểu diễn POSIX với dấu `:` bên trong shell và chuyển đổi đường dẫn khi giao tiếp với chương trình Windows. `PATH` Windows gốc lại dùng dấu `;` và chứa tiền tố ổ đĩa `C:`, `D:`. Cần xác định định dạng của chính chuỗi đang xử lý thay vì thay dấu máy móc.

### Bài 8 — Tình huống kiểm tra lỗi

Bạn thêm `/opt/team/bin` vào `PATH` bằng `export PATH="/opt/team/bin:$PATH"` trong tệp `setup.sh`, sau đó gọi `bash setup.sh`. Khi quay lại Bash tương tác, `command -v tool` vẫn báo không tìm thấy.

**Câu hỏi:** Có chắc dấu phân cách bị sai không?

**Đáp án gợi ý:** Chưa chắc. Dấu `:` là đúng trên Unix-like, nhưng lệnh `export` đã chạy trong **Bash con** do `bash setup.sh` tạo ra. Giá trị `PATH` của Bash cha không tự được cập nhật. Cần kiểm tra phạm vi tiến trình và cách chạy script trước khi sửa dấu phân cách.

## 19. Ghi nhớ

- **PATH là danh sách thư mục để tìm chương trình.** Trên Unix-like, các mục thường được ngăn bằng **`:`**; trên Windows gốc, ngăn bằng **`;`**.
- **Dấu phân cách danh sách không phải dấu phân cách thư mục:** `/` và `\` thuộc cấu trúc của từng đường dẫn, trong khi `:`/`;` phân tách nhiều mục `PATH`.
- **Xác định môi trường sử dụng chuỗi PATH:** Windows có thể chạy CMD, PowerShell, Git Bash và WSL với cách biểu diễn khác nhau.
- **Dùng API đúng mục đích khi viết mã đa nền tảng:** `os.pathsep`, `[IO.Path]::PathSeparator` hoặc hằng số tương ứng, đồng thời xem xét nguồn dữ liệu nếu chuỗi đi qua môi trường lai.
- **Cẩn thận khi nối PATH:** kiểm tra giá trị hiện tại, tránh mục rỗng, thư mục không tin cậy, trùng lặp không cần thiết và sai phạm vi tiến trình; dùng `command -v`, `type -a`, `Get-Command` hoặc `where.exe` để xác minh chương trình thực sự được tìm thấy.

Nắm vững dấu phân cách `PATH` giúp bạn cấu hình đường dẫn tìm lệnh chính xác, xử lý quoting và biến môi trường đúng shell, cũng như viết script có thể kiểm tra và vận hành đáng tin cậy trên cả Unix lẫn Windows.
