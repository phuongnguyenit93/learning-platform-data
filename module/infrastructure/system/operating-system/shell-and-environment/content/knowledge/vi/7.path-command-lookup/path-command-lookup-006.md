# Phân biệt PATH với đường dẫn mô-đun hoặc thư viện

## 1. Tại sao đã tìm thấy lệnh nhưng chương trình vẫn báo thiếu thư viện?

Bạn nhập lệnh:

```bash
python3 -c 'import example_package'
```

Shell tìm được chương trình `python3`, nhưng Python có thể báo `ModuleNotFoundError`. Hoặc bạn chạy `java` thành công mà JVM lại báo không tìm được lớp ứng dụng. Trên một máy khác, executable đã được tìm thấy nhưng chương trình không nạp được `libexample.so` hoặc một DLL cần thiết.

Những lỗi ấy nói về **các giai đoạn tìm kiếm khác nhau**. Đường dẫn tìm chương trình thực thi, đường dẫn tìm mô-đun của một ngôn ngữ và đường dẫn tìm thư viện native không phải một danh sách duy nhất.

Bài thuộc chương **PATH và tìm lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Khi làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script và tiến trình Bash/PowerShell, hiểu ranh giới này giúp bạn cấu hình ứng dụng đúng chỗ, chẩn đoán lỗi nhanh và tự động hóa an toàn.

Sau bài học, bạn có thể:

- Giải thích chính xác `PATH` được dùng để tìm executable theo tên và khi nào shell không cần tra cứu `PATH`.
- Phân biệt **đường dẫn executable**, **module/package search path**, **classpath/module path** và **đường dẫn thư viện liên kết động**.
- Kiểm tra cơ chế tìm lệnh của Bash, PowerShell và Windows mà không đánh đồng alias, hàm, cmdlet với chương trình ngoài.
- Nhận biết vai trò của `sys.path`/`PYTHONPATH`, `PSModulePath`, cơ chế phân giải package Node.js, Java classpath/module path và native library loader.
- Chẩn đoán một chương trình chạy được nhưng không import được module hoặc không nạp được shared library.
- Tránh thêm thư mục không đáng tin vào các đường dẫn tìm kiếm chỉ để khắc phục lỗi tạm thời.

## 2. Ba câu hỏi khác nhau, ba hệ thống trả lời

Khi nói “không tìm thấy”, trước hết cần làm rõ **thành phần nào** đang bị tìm kiếm:

| Câu hỏi | Thành phần thường trả lời | Ví dụ |
|---|---|---|
| **Lệnh `python` nằm ở đâu?** | Shell hoặc API tìm executable, dựa trên `PATH` cùng quy tắc nền tảng | Bash `command -v python3`, PowerShell `Get-Command python` |
| **Package `requests` nằm ở đâu để Python import?** | Trình thông dịch Python, sử dụng `sys.path` và import system | `python -c 'import requests'` |
| **File `libexample.so`/`example.dll` nằm ở đâu để nạp?** | Bộ nạp liên kết động của hệ điều hành hoặc runtime tương ứng | ELF loader, macOS dyld, Windows DLL loader |

Không nên gọi cả ba là “`PATH`” rồi sử dụng chung một cách sửa. Mỗi loại đường dẫn có **nguồn cấu hình**, **cơ chế phân giải tên**, **thời điểm áp dụng** và **giới hạn bảo mật** riêng.

Một hệ thống ứng dụng phức tạp có thể phải đi qua cả ba lớp:

```mermaid
flowchart TD
    A["Người dùng gõ python -m app"] --> B["Bash / PowerShell phân giải tên python"]
    B --> C["Executable Python được chọn"]
    C --> D["Python tìm module app trong import paths"]
    D --> E["Import package Python khác"]
    E --> F{"Có native extension / thư viện ngoài?"}
    F -->|"Không"| G["Ứng dụng tiếp tục chạy"]
    F -->|"Có"| H["Runtime và bộ nạp native tìm .so / .dylib / .dll"]
    H --> G
    B -. "PATH: tìm executable" .-> C
    D -. "sys.path: tìm module Python" .-> E
```

Ví dụ ở sơ đồ không mặc định mọi ứng dụng có thư viện native. Đường dẫn import của Python và đường dẫn bộ nạp native có thể tương tác khi dùng extension, nhưng **không thay thế cho nhau**.

## 3. PATH thực sự chứa gì?

`PATH` là biến môi trường liệt kê các **thư mục** mà shell hoặc một cơ chế tìm executable có thể kiểm tra khi người dùng yêu cầu chạy lệnh bằng **tên**, chẳng hạn `git`, `python` hoặc `node`.

Trên Linux/macOS, các thư mục trong `PATH` thường được ngăn bằng dấu hai chấm `:`:

```bash
printf '%s\n' "$PATH"
printf '%s\n' "$PATH" | tr ':' '\n'
```

Ví dụ minh họa, không phải giá trị cố định trên mọi máy:

```text
/usr/local/bin:/usr/bin:/bin:/home/user/.local/bin
```

Trên Windows, các mục `Path` thường được phân tách bởi dấu chấm phẩy `;`. PowerShell có thể hiển thị các mục theo dấu phân tách của nền tảng:

```powershell
$env:Path -split [IO.Path]::PathSeparator
```

`[IO.Path]::PathSeparator` là cách viết linh hoạt hơn việc giả định dấu `;` trên mọi nền tảng PowerShell, vì PowerShell cũng chạy trên Linux/macOS.

### PATH chứa thư mục, không phải danh sách package

Ví dụ có một executable ở `/opt/tools/bin/mytool`. Nếu `/opt/tools/bin` nằm trong `PATH`, shell có thể tìm `mytool` khi gõ tên lệnh. Điều đó **không có nghĩa** Python sẽ tìm thấy thư viện `my_package` trong `/opt/tools/bin`, hay JVM sẽ tự thêm các file JAR ở thư mục đó vào classpath.

Ngược lại, thêm thư mục chứa Python package vào `PYTHONPATH` không bảo đảm tìm thấy executable `mytool`. Hai cơ chế nhận những loại đối tượng khác nhau.

### Không phải mọi tên lệnh đều cần PATH

Trong shell, một tên lệnh có thể trỏ đến:

- **Alias** hoặc **hàm** được định nghĩa trong phiên.
- **Builtin/cmdlet** do shell cung cấp.
- **Executable/script** được tìm theo quy tắc của shell và hệ điều hành.

Với Bash, nếu gọi bằng đường dẫn có dấu `/` như `./bin/mytool` hoặc `/usr/bin/git`, Bash thường thực thi theo đường dẫn đã chỉ định thay vì tìm tên executable trong `PATH`. Với PowerShell, có thể dùng đường dẫn như `./tool` hoặc `.\tool.exe`, tùy hệ điều hành.

Đừng nhầm “tìm được tên lệnh” với “chương trình đã chạy thành công” hoặc “mọi phụ thuộc của chương trình đã được giải quyết”.

## 4. Bash: kiểm tra executable và sự che khuất tên lệnh

Trong Bash, các lệnh kiểm tra phổ biến gồm:

```bash
type -a python3
command -v python3
type -a git
```

- `type -a` giúp xem nhiều cách phân giải tên mà Bash biết: alias, function, builtin và các executable tìm được.
- `command -v` in cách shell nhận diện một tên lệnh; **không nhất thiết luôn là đường dẫn file executable**, vì tên ấy có thể là builtin hoặc hàm.
- Nếu cần đường dẫn executable, xác minh kết quả là chương trình ngoài, thay vì giả định đầu ra của `command -v` luôn là đường dẫn tuyệt đối.

Bash có cơ chế nhớ đường dẫn của lệnh ngoài từng tìm thấy trong bảng `hash`. Khi executable được di chuyển hoặc danh sách lệnh thay đổi, việc kiểm tra bảng này có thể giúp chẩn đoán:

```bash
hash                 # liệt kê bảng đường dẫn đã được nhớ (nếu có)
hash -r              # xóa bảng nhớ đường dẫn lệnh ngoài
```

`hash -r` chỉ xóa thông tin tra cứu của **Bash hiện tại**, không gỡ cài đặt chương trình, không xóa `PATH` và không tác động tới Python import cache. Bash thường loại bỏ các mục hash khi gán lại `PATH`, nhưng kiểm tra bảng hash vẫn hữu ích khi nghi ngờ kết quả phân giải không còn phù hợp.

### Vai trò của quoting

```bash
tool_dir='/opt/My Tools/bin'
export PATH="$tool_dir:$PATH"
```

Dấu nháy kép giữ dấu cách bên trong tên thư mục khi gán chuỗi. Nhưng điều này chỉ thay đổi **nội dung biến `PATH`**, không làm cho các package hoặc thư viện ở đó được import.

Nếu muốn chạy executable ở vị trí đã biết, chỉ rõ đường dẫn thường giúp tránh sự nhập nhằng tên:

```bash
"/opt/My Tools/bin/mytool" --version
```

Lệnh chỉ chạy khi executable thực sự tồn tại và có quyền phù hợp. `PATH` không cấp quyền chạy; nó chỉ ảnh hưởng tìm kiếm tên lệnh. Nếu đường dẫn chứa tên thư mục không đáng tin, việc thêm nó vào đầu `PATH` có thể khiến shell chọn chương trình giả mạo cùng tên.

## 5. PowerShell: tìm lệnh không chỉ có executable

PowerShell có một hệ thống lệnh gồm alias, function, cmdlet và ứng dụng native.

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command Get-ChildItem -All
Get-Command ls -All
```

Thông tin `CommandType` và `Source` giúp phân biệt một tên đang trỏ tới gì:

| CommandType thường gặp | Bản chất | PATH có quyết định duy nhất không? |
|---|---|---|
| `Alias` | Tên thay thế cho lệnh khác | Không |
| `Function` | Hàm PowerShell | Không |
| `Cmdlet` | Lệnh do module PowerShell cung cấp hoặc có sẵn | Không; module có cơ chế phát hiện riêng |
| `Application` | Executable native tìm được | Có thể liên quan `Path` và quy tắc hệ điều hành |
| `ExternalScript` | Script PowerShell theo đường dẫn | Theo quy tắc phân giải script của PowerShell |

Ví dụ `ls` trong một phiên PowerShell có thể là alias của `Get-ChildItem` chứ không phải `ls` native. Trên Windows, `where` cũng có thể được hiểu thành `Where-Object` nếu dùng trong PowerShell; khi cần tiện ích Windows `where.exe`, hãy gọi rõ `where.exe`:

```powershell
where.exe python
```

Lệnh trên chỉ phù hợp trên Windows và tìm executable theo các quy tắc của tiện ích `where.exe`; với PowerShell đa nền tảng, `Get-Command` thường rõ ràng hơn.

PowerShell không mặc định chạy executable trong thư mục hiện tại chỉ vì bạn gõ tên trần. Khi muốn chỉ rõ chương trình ở đó, dùng đường dẫn như `./tool` hoặc `.\tool.exe`. Điều này hạn chế việc vô tình chạy một chương trình trùng tên trong thư mục không tin cậy.

## 6. Vì sao “chạy được Python” không đồng nghĩa “import được package”?

Python là ví dụ điển hình cho sự khác biệt giữa executable search và module search.

Giả sử Bash tìm thấy `python3`:

```bash
command -v python3
python3 -c 'import sys; print(sys.executable)'
```

Dòng đầu hỏi **Bash** sẽ phân giải tên `python3` như thế nào. Dòng thứ hai chạy Python và hỏi **trình thông dịch Python** executable nào đang thực thi. Hai kết quả có thể khác cách biểu diễn, đặc biệt khi có symlink, wrapper hoặc trình quản lý phiên bản.

Để xem nơi Python tìm module:

```bash
python3 -c 'import sys; print("\n".join(sys.path))'
```

`sys.path` là một danh sách đường dẫn tìm module cho hệ thống import Python, được xây dựng từ nhiều nguồn như vị trí chương trình/script, `PYTHONPATH`, thư viện chuẩn, các site-packages và cấu hình môi trường Python. Nó **không đơn giản là bản sao của `PATH`**.

### Tìm một module cụ thể mà không thực thi module

Nếu tên module hợp lệ và bạn muốn biết có thể tìm thấy ở đâu, có thể dùng `importlib.util.find_spec`:

```bash
python3 -c 'import importlib.util; print(importlib.util.find_spec("json"))'
```

`json` là module của thư viện chuẩn Python. Kết quả có thể là đối tượng `ModuleSpec` mô tả vị trí/loader, hoặc `None` nếu module không được tìm thấy. Với tên module con, cơ chế `find_spec` có thể cần import package cha; vì vậy không chạy việc dò module từ nguồn không tin cậy như một phương thức bảo mật.

Một package đã được cài cho **trình thông dịch Python A** không mặc nhiên có trong `sys.path` của **trình thông dịch Python B**. Điều này rất thường gặp khi máy có nhiều bản Python hoặc virtual environment.

## 7. PYTHONPATH, sys.path và virtual environment

`PYTHONPATH` là biến môi trường Python dùng để bổ sung các thư mục vào đường dẫn import khi Python khởi tạo theo cơ chế thông thường. Nó không phải `PATH` của shell.

| Cấu hình | Tác động chính | Không tự làm điều gì? |
|---|---|---|
| `PATH=/.../bin:...` | Giúp shell tìm executable, có thể chọn bản Python khác | Không tự thêm package tùy ý vào `sys.path` của bản Python đang chạy |
| `PYTHONPATH=/.../modules` | Bổ sung đường dẫn để Python tìm module | Không giúp shell tìm executable mới |
| `sys.path.insert(...)` | Sửa đường dẫn import trong tiến trình Python hiện tại | Không lưu cấu hình lâu dài hoặc sửa `PATH` của shell |
| Python virtual environment | Cung cấp môi trường interpreter và package riêng; activation thường chỉnh `PATH` | Không có nghĩa mọi chương trình trên máy dùng cùng các package |
| `python -m pip` | Chạy `pip` bằng đúng Python được gọi | Không bảo đảm tên `python` trỏ tới bản Python bạn tưởng nếu `PATH` khác |

Ví dụ trên Bash, giả sử bạn có directory chứa các module riêng:

```bash
export PYTHONPATH="/home/user/project/shared_python:${PYTHONPATH-}"
python3 -c 'import sys; print("\n".join(sys.path))'
```

Cách thêm này là ví dụ minh họa, không phải công thức áp dụng mọi nơi: nếu `PYTHONPATH` trước đó rỗng, dấu `:` cuối trên Unix có thể biểu diễn thành phần rỗng, ảnh hưởng đường dẫn import. Trong code cần an toàn và tái hiện được, hãy tránh tạo các mục đường dẫn rỗng ngoài ý muốn và ưu tiên môi trường ảo/cài package rõ ràng.

**Không nên dùng `PYTHONPATH` như giải pháp mặc định để “sửa mọi lỗi import”.** Đường dẫn import tùy ý có thể làm che khuất package đúng, khiến ứng dụng import mã từ thư mục khác với dự kiến.

### Virtual environment thay đổi hai cơ chế theo cách khác nhau

Ví dụ tạo môi trường ảo, nếu máy có Python 3:

```bash
python3 -m venv .venv
source .venv/bin/activate

command -v python
python -c 'import sys; print(sys.executable); print(sys.prefix)'
python -m pip --version
```

- `activate` thường thêm thư mục executable của môi trường ảo vào đầu `PATH` của **shell hiện tại**, nên `python` trỏ tới interpreter trong môi trường ảo.
- Interpreter trong môi trường ảo có cấu hình đường dẫn import riêng, thường bao gồm site-packages của môi trường ấy.
- Hai hiệu ứng có liên quan nhưng không phải một biến duy nhất: `PATH` giúp **chọn Python**, còn cấu hình Python quyết định **tìm package**.
- Bạn **không bắt buộc phải activate** để sử dụng venv: có thể gọi trực tiếp `.venv/bin/python` trên Unix hoặc `.venv\Scripts\python.exe` trên Windows.

Không xem một lệnh `pip install ...` thành công là bằng chứng rằng bản `python` được gọi sau đó nhìn thấy package. Dùng `python -m pip` với **đúng interpreter** cần chạy thường tránh lỗi cài vào nhầm môi trường.

## 8. Chẩn đoán “python chạy được, module không tồn tại”

Một quy trình chẩn đoán không cần sửa file cấu hình ngay:

1. Xem shell chọn interpreter nào: Bash `type -a python3`, PowerShell `Get-Command python -All`.
2. Xem interpreter đang chạy: `python -c 'import sys; print(sys.executable)'`.
3. Xem nơi interpreter tìm module: `python -c 'import sys; print(sys.path)'`.
4. Xem package được cài bằng chính interpreter đó: `python -m pip show ten-package` nếu có pip; tên distribution khi cài có thể khác **tên module để import**.
5. Kiểm tra virtual environment đang dùng: `sys.prefix` và `sys.base_prefix`, cùng đường dẫn executable.
6. Chỉ sau khi hiểu nguyên nhân mới quyết định cài package đúng môi trường, sửa cấu trúc project hoặc cấu hình import path.

Một ví dụ kết quả dễ gây nhầm:

```text
PATH chọn /usr/bin/python3
Package lại được cài trong /home/user/project/.venv/...
=> /usr/bin/python3 có thể không tìm thấy package đó.
```

Thêm `.venv/bin` vào `PYTHONPATH` là sai mục tiêu: thư mục đó chủ yếu chứa executable/scripts, không phải mặc định nơi Python lưu packages. Cần dùng đúng interpreter venv hoặc cấu hình import của ứng dụng có chủ đích.

Trên PowerShell, khi Python có sẵn:

```powershell
Get-Command python -All
python -c 'import sys; print(sys.executable); print(sys.path)'
python -m pip --version
```

Các lệnh trên chỉ đọc thông tin và không cần thay đổi `PATH` hay profile.

## 9. PowerShell module path: PSModulePath không phải PATH

PowerShell có hệ thống **module** cung cấp cmdlet, function, provider hoặc những thành phần PowerShell khác. Biến môi trường `PSModulePath` chứa những thư mục được PowerShell sử dụng khi **tìm module**.

```powershell
$env:PSModulePath -split [IO.Path]::PathSeparator
Get-Module -ListAvailable | Select-Object -First 10 Name, Version, Path
```

Trong khi đó:

```powershell
$env:Path -split [IO.Path]::PathSeparator
Get-Command pwsh -All -ErrorAction SilentlyContinue
```

Hai danh sách phục vụ hai mục tiêu khác nhau:

| Giá trị | Tác dụng | Ví dụ lỗi liên quan |
|---|---|---|
| `$env:Path` | Tìm executable native, ví dụ `pwsh`, `git` | `pwsh` không tìm được từ terminal |
| `$env:PSModulePath` | Hỗ trợ tìm module PowerShell khi import/tự nạp | `Import-Module MyModule` không tìm được module |
| Đường dẫn truyền vào `Import-Module` | Chỉ đích danh một module hoặc manifest | Module tồn tại nhưng không ở thư mục tìm mặc định |

Ví dụ kiểm tra module, khi máy có module đó:

```powershell
Get-Module -ListAvailable Microsoft.PowerShell.Management
Import-Module Microsoft.PowerShell.Management -ErrorAction Stop
Get-Command Get-ChildItem -All
```

PowerShell có cơ chế **module autoloading**: gọi một cmdlet/function được module xuất ra có thể khiến PowerShell tìm và nạp module phù hợp. Vì vậy, `Get-Command -All` cần được hiểu trong hệ thống phân giải lệnh của PowerShell, không chỉ như việc dò một file executable trong `PATH`.

### Không nhầm tên module với tên executable

Một thư mục có file `MyModule.psm1` không mặc nhiên làm Bash tìm thấy lệnh `MyModule`; ngược lại, một executable `mytool.exe` nằm trong `PATH` không mặc nhiên trở thành PowerShell module có thể `Import-Module` theo tên.

Để nhập module từ một đường dẫn cụ thể khi phù hợp:

```powershell
# Ví dụ; chỉ chạy khi module thực sự tồn tại và đã được kiểm tra.
# Import-Module -Name '/path/to/MyModule.psm1'
```

Chỉ import module đáng tin cậy. Module PowerShell có thể thực thi mã trong quá trình import; không nên thêm thư mục không kiểm soát vào `PSModulePath` để “thử cho chạy được”.

## 10. Node.js: PATH tìm node, module resolver tìm package

Trong dự án Node.js, shell cần tìm executable `node` hoặc `npm`. Nhưng khi JavaScript chứa:

```javascript
const path = require('node:path');
const packageName = require('some-package');
```

Node.js thực hiện **module resolution** theo quy tắc của runtime, không đơn giản tìm `some-package` trong biến môi trường `PATH`.

Đối với package thông thường, việc phân giải phụ thuộc file đang import, cấu trúc `node_modules`, các trường trong `package.json`, cấu hình package exports và cơ chế CommonJS/ESM. Node.js có sự khác biệt quan trọng giữa:

- **Executable** của công cụ CLI, chẳng hạn `node`, `npm`.
- **Package/module** được `require(...)` hoặc `import`.
- **Executable của package** được cung cấp trong `node_modules/.bin` khi package khai báo bin.

Ví dụ kiểm tra vị trí của runtime:

```bash
command -v node
node -p 'process.execPath'
```

Khi có một package được cài trong dự án, có thể kiểm tra vị trí phân giải với CommonJS:

```bash
node -p 'require.resolve("some-package")'
```

Nếu package chưa được cài hoặc tên đó không được export theo quy tắc package, Node.js có thể báo lỗi. Ví dụ chỉ có ý nghĩa khi thay `some-package` bằng package thật của dự án. Đừng coi cơ chế `require.resolve` là hoàn toàn giống mọi trường hợp `import` ESM; các điều kiện xuất và thuật toán phân giải có thể khác.

### Vì sao chạy được npm script nhưng không gõ trực tiếp được CLI?

Khi chạy `npm run <script>`, npm thường bổ sung các thư mục `node_modules/.bin` phù hợp vào `PATH` **cho môi trường thực thi script**. Do đó, một lệnh CLI từ package có thể chạy được trong npm script nhưng không tìm thấy khi gõ tên trực tiếp ở terminal thông thường.

Điều này **không có nghĩa** npm đã thêm toàn bộ `node_modules` vào `PATH` của shell cha, cũng không có nghĩa Node.js import package qua `PATH`. Hai tính năng độc lập được sử dụng cùng nhau.

Node.js cũng có biến `NODE_PATH` phục vụ một số hành vi tra cứu **CommonJS** cũ; nó không thay thế giải pháp chuẩn dựa vào package resolution, và không được ESM áp dụng theo cùng cách. Tránh giới thiệu `NODE_PATH` như cơ chế tìm package phổ quát của Node.js hiện đại.

## 11. Java: PATH, classpath và module path là ba lớp khác nhau

Đối với Java, `PATH` giúp shell tìm `java` và `javac`. Còn JVM cần tìm **lớp và tài nguyên của ứng dụng** bằng classpath hoặc cơ chế module tương ứng.

| Cơ chế | Thành phần được tìm | Ví dụ |
|---|---|---|
| `PATH` | Executable `java`, `javac` | `java -version` |
| **Classpath** (`-cp`/`-classpath`, đôi khi biến `CLASSPATH`) | Class và tài nguyên, gồm directory và JAR | `java -cp build/classes:lib/example.jar com.example.Main` trên Unix |
| **Module path** (`--module-path`/`-p`) | Java named modules theo JPMS | `java --module-path mods -m com.example.app/com.example.Main` |
| **Native library lookup** | Các thư viện native phục vụ JNI hoặc phụ thuộc khác | Có thể liên quan `java.library.path` và bộ nạp của hệ điều hành |

Đây là ví dụ classpath trên Unix (giả sử đã có các class/JAR):

```bash
java -cp 'build/classes:lib/example.jar' com.example.Main
```

Trên Windows, dấu phân tách mục classpath thường là `;`, vì vậy cú pháp sẽ khác. Mẫu trên không tạo file `com.example.Main`; nó yêu cầu lớp đó đã được build và thực sự nằm trong đường dẫn lớp.

Đối với Java module system:

```bash
java --module-path mods -m com.example.app/com.example.Main
```

Câu lệnh là ví dụ cấu trúc, cần module `com.example.app` và lớp chính phù hợp. Nó không thể được “sửa” chỉ bằng cách thêm thư mục `mods` vào `PATH`.

### Lưu ý về JAR và thư viện native

Chạy `java -jar app.jar` liên quan đến manifest và cấu hình đóng gói của JAR; khi dùng `-jar`, cấu hình classpath do người dùng truyền qua `-cp` không có cùng hiệu lực như lời gọi class thông thường. Không vì `java` chạy được mà kết luận mọi dependency JAR đã được JVM nhìn thấy.

Với JNI và thư viện native, Java có thể cần tra cứu một thư viện hệ điều hành. `java.library.path` liên quan tới việc tìm thư viện native của JVM, còn các thư viện phụ thuộc của native library có thể tiếp tục do **bộ nạp hệ điều hành** xử lý. Đây lại là lớp khác với classpath Java.

## 12. Thư viện native: Linux, macOS và Windows không dùng chung một loader path

“Thư viện” có thể là package ngôn ngữ, JAR, module PowerShell hoặc **thư viện native liên kết động** như `.so`, `.dylib`, `.dll`. Loại cuối thường do trình nạp của hệ điều hành/runtime giải quyết.

### Linux và ELF shared libraries

Một executable Linux có thể đã được shell tìm thấy trong `PATH` nhưng vẫn không chạy nếu bộ nạp liên kết động không tìm được `libexample.so`. Các nguồn tìm kiếm thường liên quan đến tên/đường dẫn được nhúng trong binary, `RPATH`/`RUNPATH` tùy trường hợp, biến `LD_LIBRARY_PATH` khi được cho phép, cache của loader và các thư mục hệ thống.

```bash
# Kiểm tra thông tin phụ thuộc trên binary đáng tin cậy (nếu có công cụ):
# readelf -d /path/to/program
# ldd /path/to/trusted-program
```

Không thực hiện `ldd` lên executable không tin cậy chỉ để “kiểm tra”, vì một số cách triển khai và tình huống có rủi ro thực thi mã. Khi cần kiểm tra file không tin cậy, chọn công cụ phân tích tĩnh phù hợp.

`LD_LIBRARY_PATH` **không giống `PATH`**. Nó có thể ảnh hưởng tìm kiếm thư viện ELF trong một số ngữ cảnh nhưng bị bỏ qua hoặc bị hạn chế trong chế độ thực thi bảo mật như một số chương trình set-user-ID. Đặt nó toàn cục để sửa một lỗi có thể vô tình nạp phiên bản thư viện khác, gây lỗi ABI hoặc mở ra nguy cơ bảo mật.

### macOS và dynamic loader

macOS sử dụng `dyld`; cơ chế tìm thư viện liên quan đường dẫn được liên kết, `@rpath`, `@loader_path`, `@executable_path` và những thiết lập phù hợp. Một số biến `DYLD_*` có thể ảnh hưởng quá trình nạp trong tình huống cho phép, nhưng **System Integrity Protection** và các cơ chế khác có thể hạn chế hoặc loại bỏ ảnh hưởng của chúng với các executable được bảo vệ.

Vì vậy, không suy rằng thao tác chỉnh `PATH` hoặc `DYLD_LIBRARY_PATH` trên macOS sẽ sửa được mọi lỗi nạp thư viện.

### Windows và DLL loading

Trên Windows, executable có thể tìm thấy qua `Path` hoặc được gọi bằng đường dẫn đầy đủ, nhưng Windows DLL loader vẫn sử dụng **quy tắc tìm DLL riêng**. Quy tắc này phụ thuộc nhiều yếu tố như cách ứng dụng nạp DLL, KnownDLLs, thư mục ứng dụng, system directories, cơ chế Safe DLL Search Mode và cấu hình loader. `PATH` có thể tham gia vào một số trường hợp tìm DLL trên Windows, nhưng **không phải cơ chế duy nhất hay được ưu tiên giống mọi lần tìm executable**.

Do đó, câu “PATH hoàn toàn không liên quan DLL trên Windows” cũng không chính xác. Điều đúng là **cách tìm executable và cách tìm DLL có các quy tắc khác nhau**, không thể thay cho nhau chỉ bằng một phép gán biến.

**Nguyên tắc vận hành:** với thư viện native, ưu tiên các cơ chế đóng gói, đường dẫn liên kết và API nạp thư viện được nền tảng hỗ trợ, thay vì thêm thư mục bất kỳ vào các biến loader path toàn cục.

## 13. Shell script, source và module không phải một cơ chế

Trong Bash, một script hoặc đoạn shell được nạp bằng `source`/`.` không giống một package Python hay module PowerShell.

```bash
# Chạy file script bằng Bash con:
bash ./scripts/task.sh

# Thực thi file đã có quyền/shebang phù hợp:
./scripts/task.sh

# Nạp nội dung file trong shell hiện tại:
source ./scripts/helpers.sh
```

`source` thực thi nội dung file trong shell hiện tại, có thể thay đổi biến, alias, hàm, tùy chọn và thư mục làm việc. Nó không phải thao tác “import thư viện” thuần túy hoặc an toàn mặc định; chỉ source file đã kiểm tra và tin cậy.

Khi dùng đường dẫn có dấu `/` như `./scripts/helpers.sh`, vị trí file được chỉ rõ tương đối so với working directory. Không nên mặc định Bash sẽ tìm file source qua cùng một danh sách với Python import path.

Một hàm Bash được định nghĩa nhờ source file sẽ thuộc phiên shell đang chạy; khi mở shell mới hoặc gọi chương trình ngoài, hàm đó không tự trở thành executable mà `PATH` có thể tìm.

PowerShell `Import-Module`, Python `import` và Node.js `import` là những ngữ nghĩa riêng của môi trường tương ứng; không được coi là từ đồng nghĩa của `source` chỉ vì tất cả đều giúp tái sử dụng mã.

## 14. Cấu hình tạm và cấu hình lâu dài: đừng nhầm phạm vi

Khi bạn chạy:

```bash
export PATH="/opt/tools/bin:$PATH"
```

bạn đang thay đổi môi trường **Bash hiện tại**, và những tiến trình con được tạo sau đó có thể kế thừa giá trị. Bạn **chưa** ghi cấu hình lâu dài cho Bash mới hoặc hệ thống.

Tương tự, ở PowerShell:

```powershell
$env:PSModulePath = '/some/modules' + [IO.Path]::PathSeparator + $env:PSModulePath
```

đây là thay đổi môi trường **tiến trình PowerShell hiện tại**. Nó không tự đặt chính sách User/Machine trên Windows, không bảo đảm ứng dụng đã chạy từ trước thấy giá trị mới và không biến module ở thư mục đó thành lệnh native có thể tìm bằng `PATH`.

### Mỗi môi trường chạy có thể có nguồn khác nhau

| Nơi chạy | Nguồn cấu hình thường liên quan | Cạm bẫy |
|---|---|---|
| Bash tương tác | `PATH` được kế thừa và các file khởi động Bash phù hợp | `~/.bashrc` không phải nơi mọi dịch vụ tự đọc |
| PowerShell tương tác | Môi trường tiến trình, profile PowerShell khi được nạp | `$PROFILE` không phải cấu hình cho mọi chương trình Windows |
| CI job | Biến môi trường của workflow/runner, image, từng step | Step khác có thể có scope hoặc shell khác |
| Container | Image, cấu hình runtime, biến khi tạo container | Sửa shell bên ngoài không tự đổi container đang chạy |
| Systemd service | Cấu hình service manager và môi trường của service | Không mặc định đọc profile người dùng |
| Python virtual environment | Interpreter và site-packages riêng; activation thường sửa `PATH` | `python -m pip` của interpreter khác cài nhầm nơi |
| Java application | Executable JVM, classpath/module path và package dependencies | `java` có trong `PATH` không đồng nghĩa app JAR đã đủ dependency |

Trước khi “sửa môi trường”, hãy xác định thành phần nào thực sự không được tìm thấy và cấu hình đó cần tồn tại ở **tiến trình nào**.

## 15. Bảo mật: đường dẫn tìm kiếm cũng là ranh giới tin cậy

Một danh sách đường dẫn không chỉ quyết định tính tiện lợi; nó ảnh hưởng **mã nào có thể được chạy hoặc import**.

### PATH và nguy cơ executable bị che khuất

Nếu một thư mục có quyền ghi bởi người khác đứng trước thư mục tin cậy trong `PATH`, shell có thể chọn executable giả mạo cùng tên. Trên Unix, để `.` hoặc thành phần rỗng trong `PATH` có thể khiến thư mục hiện tại tham gia tìm executable tùy shell/cơ chế thực thi, từ đó tăng rủi ro khi làm việc trong thư mục chứa nội dung không tin cậy.

Ưu tiên:

- Gọi đường dẫn executable đã xác minh trong tác vụ nhạy cảm.
- Không thêm thư mục tạm hoặc thư mục làm việc của người dùng khác vào đầu `PATH`.
- Kiểm tra kết quả thực tế bằng `type -a` hoặc `Get-Command -All` trước khi quy kết tên chương trình.
- Không tin rằng `PATH` tự đảm bảo chữ ký, nguồn gốc hoặc quyền của executable.

### Module path và nguy cơ import nhầm mã

Tương tự, `PYTHONPATH`, `PSModulePath` hoặc cơ chế tìm `node_modules` có thể khiến runtime **nạp mã không mong muốn**. Tên package giống nhau nhưng đến từ thư mục khác nhau có thể tạo lỗi hoặc rủi ro *module shadowing/dependency confusion*.

- Không thêm thư mục không tin cậy vào import path.
- Không tự động import module từ dữ liệu tải về nếu chưa kiểm tra nguồn gốc.
- Cố định/cấp phát dependency phù hợp dự án và xác minh interpreter/runtime.
- Không dùng `LD_LIBRARY_PATH` hay đường dẫn DLL toàn cục để “thử hết tất cả thư mục” khi chẩn đoán.
- Tránh in toàn bộ biến môi trường vào log; chúng có thể chứa đường dẫn nhạy cảm hoặc secret.

Việc dùng dấu nháy và truyền đối số riêng giúp bảo toàn đường dẫn có khoảng trắng, nhưng **không biến một thư mục không tin cậy thành nguồn mã an toàn**.

## 16. Ma trận chẩn đoán: thông báo lỗi chỉ đến loại đường dẫn nào?

| Thông báo/triệu chứng | Lớp có khả năng lỗi | Kiểm tra trước |
|---|---|---|
| Bash: `command not found: python3` | Tìm executable qua shell/`PATH` | `type -a python3`; kiểm tra thư mục cài Python |
| PowerShell: `The term 'git' is not recognized` | Phân giải tên lệnh PowerShell | `Get-Command git -All`; kiểm tra `Path` |
| Python: `ModuleNotFoundError: No module named 'x'` | Python import path/package | `sys.executable`, `sys.path`, đúng môi trường Python |
| Python: package có trong pip nhưng không import được | Package cài vào interpreter khác hoặc tên import khác | `python -m pip show ...`; kiểm tra bản Python |
| PowerShell: `Import-Module: ... was not loaded` | Vị trí, tính tương thích hoặc lỗi của module | `Get-Module -ListAvailable`, `PSModulePath`, thông tin lỗi thực |
| Node.js: `Cannot find module 'x'` | Node module resolution | Cấu trúc dự án, `node_modules`, `package.json` |
| Java: `ClassNotFoundException` hoặc `NoClassDefFoundError` | Classpath/module/dependency | `-cp`, `--module-path`, JAR và dependency |
| Linux: `error while loading shared libraries` | Native ELF loader | Tên `.so`, RUNPATH/RPATH, loader config; không chỉ `PATH` |
| macOS: `Library not loaded: ...` | dyld/native linking | `@rpath` và các đường dẫn liên kết phù hợp |
| Windows: “DLL not found” hoặc lỗi nạp native DLL | DLL loader/runtime | Đúng kiến trúc, dependency, cơ chế DLL search |
| Có thể gọi `python` nhưng chạy nhầm bản | Executable lookup/venv | `Get-Command -All` hoặc `type -a`, `sys.executable` |
| Chạy được trong npm script, gõ CLI lại không tìm thấy | `PATH` được bổ sung riêng cho npm script | `node_modules/.bin`, môi trường của script |

**Một thông báo lỗi có thể có nhiều nguyên nhân.** Ví dụ `NoClassDefFoundError` có thể do thiếu class khi khởi tạo hoặc lỗi phụ thuộc, không chỉ vì một mục classpath không đúng. Hãy dùng bảng như điểm bắt đầu điều tra, không phải quy tắc kết luận tuyệt đối.

## 17. Quy trình chẩn đoán từng bước trước khi chỉnh cấu hình

1. **Ghi nguyên văn lỗi và tên thành phần không tìm thấy.** Có phải một lệnh, module, class hay file thư viện native?
2. **Xác định tiến trình và shell đã khởi chạy.** Terminal Bash, PowerShell, IDE, job CI hay service có môi trường khác nhau.
3. **Nếu thiếu lệnh:** hỏi shell phân giải tên ra sao bằng `type -a`/`command -v` trong Bash hoặc `Get-Command -All` trong PowerShell.
4. **Nếu thiếu package/module:** hỏi chính runtime bằng công cụ của runtime (`sys.path`, `Get-Module -ListAvailable`, `require.resolve`, `-cp`/`--module-path`).
5. **Nếu thiếu native library:** kiểm tra tên và kiến trúc binary, các phụ thuộc native, thiết lập loader trên nền tảng tương ứng.
6. **So sánh cấu hình giữa môi trường chạy tốt và môi trường lỗi:** cùng phiên bản công cụ, interpreter, môi trường ảo, working directory và các đường dẫn tìm kiếm không?
7. **Chọn sửa đúng tầng:** thêm executable directory vào `PATH`, cài package cho đúng Python, cài/import module PowerShell đúng nơi, khai báo Java classpath, hoặc sửa đóng gói native dependency.
8. **Kiểm tra trong phiên mới/tác vụ thực tế** nếu cấu hình được lưu lâu dài. Thay đổi biến ở terminal của bạn không tự cập nhật một service đã chạy.
9. **Không che lỗi bằng cách mở rộng phạm vi quá mức.** Đừng thêm toàn bộ dự án, thư mục tạm hoặc một thư mục không tin cậy vào mọi biến tìm kiếm.

Đối với lỗi phát sinh khi tự động hóa, nên ghi log **đường dẫn executable/interpreter đã chọn**, phiên bản runtime và loại đường dẫn đang dùng, thay vì công bố toàn bộ môi trường chứa secret.

## 18. Thực hành A: cùng một Python, thay đổi module path mà không đổi PATH

Bài này dùng thư viện chuẩn Python và một thư mục tạm. Nó chứng minh rằng Python có thể tìm thêm một module nhờ `PYTHONPATH` của **tiến trình con**, dù `PATH` của tiến trình cha không thay đổi.

```python
import os
import sys
import tempfile
import subprocess
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="path-vs-module-") as tmp:
    module_dir = Path(tmp) / "modules"
    module_dir.mkdir()
    (module_dir / "lesson_module.py").write_text(
        "VALUE = 42\n", encoding="utf-8"
    )

    env = os.environ.copy()
    env["PYTHONPATH"] = str(module_dir)

    code = "import lesson_module; print(lesson_module.VALUE)"
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    print("Executable:", sys.executable)
    print("Giá trị từ module:", result.stdout.strip())
print("PATH cha không bị thay đổi:", os.environ.get("PATH") == env.get("PATH"))
```

Kết quả dự kiến: `Giá trị từ module: 42`. `sys.executable` vẫn là executable Python của bài thực hành, còn Python con nhận `PYTHONPATH` riêng để import `lesson_module`. Thư mục và file tạm được thu dọn khi thoát khối `with`.

Lệnh kiểm tra dùng `get` để vẫn hoạt động nếu cả hai môi trường không có biến `PATH`. Không cần sửa `PATH` để bài thực hành hoạt động. Nếu Python được cấu hình đặc biệt để bỏ qua biến môi trường (ví dụ chạy ở isolated mode), kết quả có thể khác; khi đó cần kiểm tra chế độ của interpreter.

## 19. Thực hành B: kiểm tra riêng hai danh sách trong PowerShell

Trong PowerShell, các lệnh sau chỉ **đọc thông tin**, không sửa profile hay cấu hình môi trường:

```powershell
Write-Output '--- Thư mục tìm executable ---'
$env:Path -split [IO.Path]::PathSeparator |
    Select-Object -First 8

Write-Output '--- Thư mục tìm PowerShell module ---'
$env:PSModulePath -split [IO.Path]::PathSeparator |
    Select-Object -First 8

Write-Output '--- Ví dụ cmdlet/module ---'
Get-Command Get-ChildItem -All |
    Select-Object -First 3 Name, CommandType, Source

Get-Module -ListAvailable |
    Select-Object -First 5 Name, Version, Path
```

**Quan sát:** những thư mục chứa executable và những thư mục chứa module không nhất thiết giống nhau. Các cmdlet có `Source` là module/nguồn lệnh tương ứng chứ không nhất thiết là đường dẫn đến executable.

Thử tiếp `Get-Command python -All -ErrorAction SilentlyContinue` nếu đã cài Python để thấy một ứng dụng native. Sự khác nhau nằm ở **loại đối tượng được tìm** chứ không chỉ ở ký tự phân tách danh sách đường dẫn.

## 20. Câu hỏi tự kiểm tra

1. Vì sao `python` có trong `PATH` nhưng `import requests` vẫn có thể thất bại?
2. `PATH` và `sys.path` của Python khác nhau ở đối tượng được tìm và bên chịu trách nhiệm tìm như thế nào?
3. Vì sao dùng `python -m pip` với đúng interpreter thường có ích hơn gõ một lệnh `pip` bất kỳ?
4. Khi activate Python virtual environment, cơ chế tìm executable và cơ chế import của Python thay đổi theo hai bước gì?
5. `PSModulePath` dùng để tìm cái gì? Nó có thay thế được `Path` để tìm executable `pwsh` không?
6. Trong PowerShell, vì sao `Get-Command ls` có thể không chỉ tới một executable native?
7. `node_modules/.bin` phục vụ nhu cầu gì, và vì sao npm script có thể chạy được CLI mà terminal thường không tìm thấy?
8. Đối với Java, thêm JAR vào `PATH` có tương đương `java -cp ...` không? `--module-path` khác classpath thế nào?
9. Vì sao lỗi `libexample.so` không tìm thấy trên Linux không được sửa mặc định bằng cách thêm thư mục thư viện vào `PATH`?
10. Trên Windows, có đúng là `PATH` tuyệt đối không liên quan quá trình tìm DLL không?
11. Khi một script chạy được trong terminal nhưng thất bại ở service, bạn sẽ kiểm tra những gì trước khi sửa profile?
12. Vì sao thêm thư mục không đáng tin vào đầu `PATH`, `PYTHONPATH` hoặc `PSModulePath` có thể nguy hiểm?

**Gợi ý đáp án:** (1) `PATH` tìm executable, còn Python import theo `sys.path` của interpreter đang chạy; (2) hai danh sách phục vụ hai bộ phân giải khác nhau; (3) tránh cài package vào nhầm interpreter; (4) activation thường chọn executable venv qua `PATH`, còn interpreter venv có site-packages riêng; (5) tìm PowerShell modules, không thay thế executable search; (6) tên có thể là alias/function/cmdlet; (7) chứa executable do package cung cấp và npm bổ sung `PATH` riêng trong script; (8) không, classpath cho class/JAR và module path cho named modules; (9) ELF loader không tìm thư viện theo executable `PATH`; (10) không, `PATH` có thể tham gia một số chế độ tìm DLL nhưng không phải cơ chế duy nhất; (11) executable thực, phiên bản runtime, môi trường cha, working directory, module path và phụ thuộc; (12) có nguy cơ thực thi/import mã bị che khuất hoặc giả mạo.

**Ghi nhớ:** `PATH` trả lời câu hỏi **“chạy chương trình nào?”**, còn mỗi runtime và bộ nạp thư viện trả lời câu hỏi **“nạp mã/phụ thuộc nào?”**. Một shell tìm thấy executable chỉ là **bước đầu tiên**. Chẩn đoán đúng tên thành phần và đúng cơ chế tìm kiếm trước khi sửa cấu hình sẽ giúp Bash, PowerShell và các môi trường tự động hóa vận hành nhất quán, an toàn và có thể kiểm chứng.
