# PATH là danh sách nơi tìm chương trình

## 1. PATH giải quyết vấn đề gì?

Khi gõ `git status`, `python --version` hoặc `node app.js` trong terminal, người dùng thường không nhập đường dẫn đầy đủ đến tệp thực thi. Shell phải tìm xem tên `git`, `python` hay `node` ứng với chương trình nào. Biến môi trường **`PATH`** là một trong những nguồn thông tin chính để shell tìm chương trình.

`PATH` chứa **danh sách thư mục**, không phải danh sách tệp thực thi. Shell thường tra cứu các thư mục theo thứ tự được ghi trong biến để tìm một chương trình mang tên cần gọi. Nếu một tên chương trình có mặt ở nhiều nơi, thứ tự và các quy tắc phân giải lệnh có thể làm thay đổi phiên bản được chạy.

Đây là nền tảng của chương **PATH và tìm lệnh** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ đường dẫn, quoting, biến môi trường, luồng vào/ra, mã thoát và sự khác biệt giữa Bash với PowerShell để tự động hóa công việc dễ kiểm tra. Một script có thể đúng cú pháp nhưng vẫn lỗi vì tìm nhầm chương trình hoặc không tìm được chương trình nào.

Các tình huống thực tế:

- Đã cài Git nhưng chạy `git` báo “command not found” hoặc “not recognized”.
- Máy có nhiều phiên bản Python; terminal A chạy phiên bản khác terminal B.
- Trình biên dịch được cài nhưng tác vụ CI hoặc service không tìm thấy.
- Một công cụ không đáng tin được đặt sớm hơn công cụ thật trong danh sách tìm kiếm.
- Đã thêm thư mục vào PATH nhưng shell đang mở vẫn chưa dùng cấu hình mới.

> Ghi nhớ: **PATH hỗ trợ tìm tệp chương trình khi gọi bằng tên**. Nó không tự quyết định thư mục làm việc hiện tại, nơi chương trình đọc dữ liệu, quyền thực thi hay việc một chương trình đã được cài đặt thành công.

## 2. Cấu trúc của PATH và ví dụ minh họa

### 2.1. PATH trên Unix/Linux/macOS

Một chuỗi PATH giả định:

```text
/usr/local/bin:/usr/bin:/bin:/home/learner/.local/bin
```

Trên các hệ Unix thông thường, dấu **hai chấm `:`** tách các thư mục. Khi shell cần tìm tên chương trình ngoài, nó có thể xét lần lượt `/usr/local/bin`, `/usr/bin`, `/bin` rồi `/home/learner/.local/bin`.

Thứ tự này có ý nghĩa. Nếu cả `/usr/local/bin/tool` lẫn `/usr/bin/tool` đều tồn tại và đủ điều kiện chạy, vị trí xuất hiện trước thường được ưu tiên trong quá trình tìm chương trình ngoài.

Đọc PATH của phiên Bash đang sử dụng:

```bash
printf 'PATH=%s\n' "$PATH"
```

Để hiển thị dễ đọc hơn:

```bash
printf '%s\n' "$PATH" | tr ':' '\n'
```

Lệnh `tr` biến dấu phân cách thành xuống dòng để quan sát; ví dụ này áp dụng cho PATH kiểu Unix và giả định công cụ `tr` có sẵn. Nếu PATH chứa một thành phần rỗng, cách hiển thị có thể cho dòng trống: không nên tự động bỏ qua vì trên nhiều môi trường Unix, một thành phần rỗng có ý nghĩa đặc biệt.

### 2.2. PATH trên Windows

Một chuỗi PATH minh họa của Windows:

```text
C:\Windows\System32;C:\Windows;C:\Tools\bin;C:\Program Files\Acme\bin
```

Trên Windows, các mục thường được phân tách bằng dấu **chấm phẩy `;`**. Đường dẫn có khoảng trắng như `C:\Program Files\Acme\bin` là hợp lệ. Khi cấu hình PATH, không nên thêm dấu quote `"..."` vào chính nội dung từng mục chỉ vì thư mục có dấu cách.

Xem PATH trong PowerShell:

```powershell
$env:PATH
$env:PATH -split [regex]::Escape([string][IO.Path]::PathSeparator)
```

`[IO.Path]::PathSeparator` trả về dấu phân cách theo nền tảng, thường là `;` trên Windows và `:` trên Unix. PowerShell chạy được trên nhiều nền tảng, vì vậy dùng giá trị nền tảng phù hợp thay vì cố định dấu phân cách trong các script dùng chung.

### 2.3. Hình dung quá trình tìm kiếm

```mermaid
flowchart TD
    A["Người dùng nhập: tool --version"] --> B["Shell phân giải tên tool"]
    B --> C{"Đã khớp alias / hàm / builtin / cmdlet?"}
    C -->|"Có"| D["Thực thi lệnh theo loại đã nhận diện"]
    C -->|"Chưa"| E["Tra cứu chương trình ngoài"]
    E --> F["Duyệt các thư mục PATH theo quy tắc shell/OS"]
    F --> G{"Tìm được chương trình hợp lệ?"}
    G -->|"Có"| H["Khởi chạy chương trình"]
    G -->|"Không"| I["Báo không tìm được lệnh"]
```

Sơ đồ là mô hình khái quát: **PATH không phải tầng phân giải duy nhất**. Alias, hàm, builtin/cmdlet, chính sách thực thi, cache tra cứu và quy tắc riêng trên Windows cũng có thể ảnh hưởng kết quả.

## 3. PATH là danh sách *thư mục*, không phải đường dẫn đến một tệp

Giả sử có tệp thực thi:

```text
/opt/acme/bin/acme-cli
```

Nếu muốn chạy bằng lệnh `acme-cli`, thành phần cần bổ sung vào PATH là thư mục **`/opt/acme/bin`**, không phải đường dẫn tệp `/opt/acme/bin/acme-cli`.

**Sai ý định:**

```bash
# Không áp dụng ví dụ sai này cho môi trường thực:
# PATH="/opt/acme/bin/acme-cli:$PATH"
```

**Đúng ý định:**

```bash
# Chỉ áp dụng khi /opt/acme/bin thật sự chứa công cụ cần dùng:
PATH="/opt/acme/bin:$PATH"
```

Trường hợp không cần chỉnh PATH, có thể gọi chương trình bằng **đường dẫn rõ ràng**:

```bash
# Ví dụ cú pháp, chỉ chạy nếu tệp này thực sự tồn tại:
# /opt/acme/bin/acme-cli --version
```

Trong PowerShell trên Windows, nếu tệp thực thi nằm ở `C:\Tools\Acme\acme-cli.exe`, cũng có thể gọi trực tiếp:

```powershell
# Ví dụ cú pháp, chỉ chạy khi tệp có thật:
# & 'C:\Tools\Acme\acme-cli.exe' --version
```

Toán tử gọi `&` của PowerShell rất hữu ích khi đường dẫn chương trình chứa khoảng trắng hoặc được lưu trong biến. Quoting ở đây bảo đảm đường dẫn là **một đối số chỉ định chương trình**, khác với cách lưu danh sách thư mục bên trong biến `PATH`.

## 4. Thứ tự PATH và quy tắc chọn phiên bản

Giả sử một máy có hai bản công cụ:

```text
/usr/local/bin/tool      # Bản A
/opt/company/bin/tool    # Bản B
```

Với PATH:

```text
/opt/company/bin:/usr/local/bin:/usr/bin:/bin
```

Khi lệnh `tool` được tra cứu như một chương trình ngoài, bản trong `/opt/company/bin` thường thắng vì thư mục đó xuất hiện trước. Nếu đảo lại thứ tự, kết quả có thể đổi.

Không nên suy ra “phiên bản mới nhất sẽ được chọn” hoặc “bản vừa cài sẽ được dùng”. PATH quy định **thứ tự tìm kiếm**, không kiểm tra số phiên bản. Một chương trình vừa cài có thể bị một bản cũ ở thư mục phía trước che khuất.

### 4.1. Kiểm tra đúng chương trình trong Bash

```bash
command -v git
type -a git
type -P git
```

- `command -v git` cho biết Bash nhận diện tên `git` ra sao; kết quả có thể là alias, hàm, builtin hoặc đường dẫn chương trình ngoài.
- `type -a git` liệt kê các cách Bash có thể phân giải tên, hữu ích khi nghi có nhiều phiên bản.
- `type -P git` yêu cầu Bash tìm một tệp thực thi theo đường tìm kiếm, hữu ích khi muốn phân biệt đường dẫn tệp với alias/hàm; hành vi cụ thể là tính năng của Bash.

Ví dụ với một công cụ có tên giống builtin:

```bash
type -a printf
type -a cd
```

`printf` thường là builtin của Bash dù cũng có thể có chương trình ngoài cùng tên. `cd` là builtin đổi thư mục của shell. Vì vậy **chỉ tìm tệp trong PATH không đủ để kết luận lệnh thực sự được chạy**.

### 4.2. Kiểm tra trong PowerShell

```powershell
Get-Command git
Get-Command git -All
Get-Command Get-Location -All
```

`Get-Command` trả thông tin về loại lệnh và đường dẫn hoặc nguồn lệnh nếu phù hợp. PowerShell có hệ thống phân giải lệnh gồm alias, function, cmdlet và chương trình ngoài; lệnh được ưu tiên có thể không phải tệp mà bạn đang mong đợi.

Để xem thuộc tính chính:

```powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition
```

Trên Windows có công cụ `where.exe`:

```powershell
where.exe git
```

`where.exe` tìm tệp theo quy tắc của tiện ích Windows, hữu ích khi tìm tệp thực thi và các bản sao. Nó **không thay thế `Get-Command`** để kiểm tra toàn bộ alias, function và cmdlet PowerShell. Trong PowerShell, `where` còn thường là alias của `Where-Object`, nên viết rõ `where.exe` khi muốn gọi tiện ích Windows.

## 5. Đường dẫn có dấu phân cách: khi nào PATH không được dùng?

Trên Bash, nếu tên lệnh chứa dấu gạch chéo `/`, shell thường xem đó là **đường dẫn được chỉ định**, không tìm tên ấy tuần tự trong PATH.

```bash
./build.sh          # Tệp trong thư mục hiện tại
../tools/runner     # Tệp ở thư mục tools cấp trên
/usr/bin/git        # Đường dẫn tuyệt đối
```

Các ví dụ là cú pháp minh họa, chỉ chạy được khi tệp có thật và đủ điều kiện thực thi. Đường dẫn `./build.sh` phụ thuộc thư mục làm việc hiện tại (CWD), không liên quan đến việc thư mục chứa script có xuất hiện trong PATH hay không.

Trên PowerShell, cũng nên dùng đường dẫn rõ ràng khi chạy tệp tại vị trí hiện tại:

```powershell
.\build.ps1
& '.\my tool.exe' --help
```

Trong PowerShell, file `.ps1` có thể chịu chính sách thực thi hoặc điều kiện bảo mật riêng trên máy; **có đường dẫn đúng và thấy tệp tồn tại** chưa bảo đảm có thể chạy thành công.

Một khác biệt cần nhớ: PowerShell không mặc nhiên ưu tiên thực thi một chương trình từ thư mục hiện tại chỉ vì gõ tên ngắn của nó. Với công cụ nằm ngay tại CWD, cú pháp `.\tool.exe` hoặc `./tool` thể hiện ý định rõ ràng. Đối với chương trình native và các API trên Windows, quy tắc tra cứu có thể khác nhau, nên luôn kiểm tra công cụ thực tế bằng `Get-Command` hoặc gọi đường dẫn cụ thể.

## 6. PATH, thư mục làm việc và đường dẫn dữ liệu

Ba khái niệm dễ bị nhầm:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **PATH** | Shell tìm tệp thực thi của tên lệnh ở những thư mục nào? | `/usr/bin:/bin` |
| **Thư mục làm việc (CWD)** | Đường dẫn tương đối của chương trình được tính từ đâu? | `./config.yml` |
| **Đường dẫn tệp cụ thể** | Chính xác tệp hoặc thư mục nào được gọi/mở? | `/opt/tools/run`, `C:\Work\data.csv` |

Giả sử chạy:

```bash
python ./scripts/report.py
```

Shell tìm **chương trình `python`** theo cách phân giải lệnh và PATH; sau đó `./scripts/report.py` thường được truyền như một đối số đường dẫn tương đối cho Python xử lý theo ngữ cảnh của chương trình. Thêm thư mục `scripts` vào PATH **không tự sửa đường dẫn `./scripts/report.py`**.

Một chương trình có thể được tìm thấy chính xác nhưng đọc nhầm `./config.yml` nếu CWD sai. Khi gặp lỗi “không thấy tệp”, hãy xác định đó là **không tìm thấy chương trình** hay **chương trình không tìm thấy tệp dữ liệu** trước khi chỉnh PATH.

## 7. Thêm thư mục vào PATH trong Bash

### 7.1. Chỉ thay đổi phiên shell hiện tại

Giả sử một công cụ đã được cài tại `$HOME/.local/bin`. Thao tác tham khảo:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Lệnh đặt thư mục mới ở **đầu** danh sách, để nó được ưu tiên khi tìm chương trình ngoài. Biến `PATH` đã export nên các tiến trình con thường nhận được giá trị cập nhật.

Đặt ở **cuối** để giữ thứ tự ưu tiên của những thư mục đã có:

```bash
export PATH="$PATH:$HOME/.local/bin"
```

Quyết định thêm đầu hay cuối phải có chủ đích. Đặt đầu thường cần khi muốn dùng bản công cụ của dự án; đặt cuối phù hợp hơn nếu chỉ muốn đường dẫn dự phòng. **Không thêm thư mục không tin cậy lên đầu PATH**.

### 7.2. Chỉ thay đổi cho một lệnh

Để tránh thay đổi cả phiên shell, có thể chỉ cấp PATH mới cho một lần gọi chương trình:

```bash
PATH="$HOME/.local/bin:$PATH" bash -c 'command -v git || true'
```

Bash con nhận PATH được truyền cho lần gọi này; PATH ở shell cha vẫn giữ giá trị cũ. Ví dụ chỉ kiểm tra khả năng tìm `git`; nó không yêu cầu công cụ nào trong thư mục `$HOME/.local/bin` thực sự tồn tại.

Hoặc cô lập việc sửa PATH trong một **subshell**:

```bash
(
    export PATH="$HOME/.local/bin:$PATH"
    printf 'PATH trong subshell: %s\n' "$PATH"
)
printf 'PATH o shell cha: %s\n' "$PATH"
```

Nhóm `( ... )` của Bash chạy trong ngữ cảnh subshell, nên thay đổi PATH bên trong không cập nhật biến PATH ở shell bên ngoài.

### 7.3. Thay đổi trong script và thay đổi lâu dài

Một script Bash tự thay đổi PATH thường chỉ tác động đến **tiến trình script** và các tiến trình do nó khởi chạy. Nếu chạy:

```bash
bash setup-env.sh
```

thì thao tác `export PATH=...` bên trong script thường **không đổi PATH của terminal cha**. Nếu cố ý muốn script cập nhật biến trong shell tương tác, Bash có `source setup-env.sh`, nhưng nên chỉ source script đáng tin và hiểu rõ các tác động của nó vì nội dung chạy trong shell hiện tại.

Để cấu hình lâu dài, shell tương tác có thể đọc các tệp khởi tạo như `~/.bashrc` hoặc `~/.profile` tùy kiểu phiên và cách hệ thống thiết lập. **Không có một tệp khởi tạo duy nhất đúng cho mọi Bash trên mọi hệ điều hành**; kiểm tra loại shell đăng nhập/tương tác và quy ước của môi trường trước khi chỉnh.

Trong CI hoặc service, nên khai báo PATH rõ ràng tại cấu hình job/service thay vì phụ thuộc tệp cấu hình terminal cá nhân.

## 8. Thay đổi PATH trong PowerShell

### 8.1. Chỉ trong tiến trình PowerShell hiện tại

Ở Windows, ví dụ khi công cụ nằm trong `C:\Tools\bin`:

```powershell
$env:PATH = 'C:\Tools\bin' + [IO.Path]::PathSeparator + $env:PATH
```

Trên Linux/macOS dùng PowerShell, thay tiền tố bằng thư mục đúng nền tảng; phép ghép dựa vào `[IO.Path]::PathSeparator` giúp dùng dấu phân cách phù hợp.

Lệnh này chỉ cập nhật môi trường **tiến trình PowerShell hiện tại** và những tiến trình con khởi chạy về sau. Nó không tự thay đổi giá trị PATH vĩnh viễn trong cấu hình hệ điều hành.

Nếu cần khôi phục giá trị sau một khối thao tác:

```powershell
$LpdOriginalPath = $env:PATH
try {
    $env:PATH = 'C:\Tools\bin' + [IO.Path]::PathSeparator + $LpdOriginalPath
    Get-Command git -ErrorAction SilentlyContinue
} finally {
    $env:PATH = $LpdOriginalPath
}
```

Ví dụ chỉ minh họa việc khôi phục trạng thái, không yêu cầu thư mục mẫu tồn tại. Biến `$LpdOriginalPath` giữ giá trị trước thao tác; `finally` bảo đảm đoạn khôi phục được thực hiện khi thoát khối theo cơ chế `try/finally`.

### 8.2. PATH phiên hiện tại và PATH lưu trong Windows

Trên Windows thường có cấu hình môi trường ở các phạm vi khác nhau, chẳng hạn **User** và **Machine**. Một tiến trình nhận môi trường khi được khởi chạy; vì vậy thay đổi giá trị đã lưu ở hệ thống không tự đồng bộ tới mọi tiến trình đã hoạt động.

PowerShell có thể đọc giá trị theo phạm vi bằng API .NET:

```powershell
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
```

Đây là thao tác đọc. Việc ghi PATH User/Machine có tác động ngoài phiên hiện tại và có thể đòi hỏi quyền tương ứng. Khi thực hiện thay đổi lâu dài, cần bảo toàn các mục PATH đã có, tránh trùng lặp hoặc làm hỏng cấu hình. Các tiến trình/terminal mới cần được khởi chạy theo cơ chế lấy môi trường mới; không giả định mọi cửa sổ hiện hữu tự cập nhật ngay.

### 8.3. PATHEXT trên Windows

Windows còn có biến `PATHEXT`, thường liệt kê các phần mở rộng chương trình được xem xét khi người dùng gọi tên không kèm phần mở rộng, ví dụ `.COM`, `.EXE`, `.BAT` và `.CMD`. Quy tắc thực tế phụ thuộc shell và cơ chế Windows được sử dụng.

Quan sát trong PowerShell trên Windows:

```powershell
$env:PATHEXT
Get-Command python -All
```

Vì vậy, khi gõ `tool` trên Windows, cơ chế tra cứu không nhất thiết chỉ tìm tệp có đúng tên `tool` mà còn có thể xem các tên mang phần mở rộng phù hợp. Không cố sửa `PATHEXT` để giải quyết lỗi cài đặt khi chưa xác định rõ điều gì đang sai.

## 9. Những yếu tố khác có thể làm kết quả tìm lệnh khác dự đoán

### 9.1. Alias, function, builtin và cmdlet

Trong Bash, alias, shell function và builtin có thể được nhận diện trước khi phải tìm tệp chương trình ngoài qua PATH. Trong PowerShell, alias, function, cmdlet và application cũng có quy tắc ưu tiên riêng.

```bash
type -a ls
type -a echo
```

```powershell
Get-Command ls -All
Get-Command echo -All
```

Điều này giải thích vì sao hai người dùng có cùng PATH nhưng cùng gõ `ls` lại nhận kết quả hoặc cách định dạng khác nhau. Nên dựa trên công cụ tra cứu của **shell thực tế**, không chỉ in PATH.

### 9.2. Cache tìm lệnh của shell

Bash có cơ chế ghi nhớ đường dẫn chương trình đã tìm được, thường gọi là **hash table**. Trong một số tình huống thay đổi vị trí tệp thực thi, cache có thể khiến kết quả không còn như dự đoán.

```bash
hash                 # Hiển thị thông tin cache nếu có
hash -r              # Xóa các mục đường dẫn đã nhớ
type -a git
```

Việc gán lại PATH trong Bash thường làm mất hiệu lực cache tra cứu, nhưng khi chẩn đoán trường hợp có tệp bị di chuyển hoặc lệnh cũ, `hash -r` là công cụ hữu ích. Không phải shell nào cũng có cùng cú pháp `hash`.

### 9.3. Quyền, tệp thực thi và chính sách bảo vệ

Có tệp trong một thư mục PATH **chưa đủ để lệnh chạy được**. Trên Unix, tệp có thể thiếu quyền thực thi, định dạng tệp không phù hợp, thiếu trình thông dịch trong shebang hoặc không truy cập được do quyền trên thư mục cha.

Kiểm tra trên Unix:

```bash
command -v git
ls -l "$(command -v git)"   # Chỉ dùng khi command -v trả về đường dẫn tệp hợp lệ
```

Trên Windows, còn có thể gặp chính sách bảo mật, quyền ACL hoặc giới hạn khởi chạy. Đừng “sửa” lỗi tìm chương trình bằng cách mở quyền toàn bộ thư mục hoặc tắt cơ chế bảo vệ; hãy kiểm tra đường dẫn và nguyên nhân thực.

### 9.4. Cùng một tên nhưng phiên bản khác nhau

Khi nhiều bản runtime cùng tồn tại, PATH chỉ phản ánh **thứ tự ưu tiên**, còn trình quản lý phiên bản, shim hoặc launcher có thể quyết định bước tiếp theo. Ví dụ `python` trỏ tới một shim mà shim chọn runtime dựa vào cấu hình dự án.

Để kiểm tra, kết hợp:

```bash
type -a python
python --version
```

hoặc trong PowerShell:

```powershell
Get-Command python -All
python --version
```

Lệnh in phiên bản phải được chạy trong **chính ngữ cảnh** của job/script cần chẩn đoán, vì PATH ở terminal cá nhân và trong CI/service có thể khác nhau.

## 10. Rủi ro bảo mật khi cấu hình PATH

### 10.1. Thư mục không tin cậy xuất hiện trước

Nếu một thư mục mà người khác có thể tùy ý ghi được đặt trước thư mục công cụ tin cậy, họ có thể tạo tệp thực thi trùng tên lệnh mà script thường dùng. Khi script gọi tên ngắn, chương trình không mong muốn có thể được chọn.

Ví dụ PATH giả định trên Unix:

```text
/tmp/shared-tools:/usr/bin:/bin
```

Nếu `/tmp/shared-tools` cho phép người không tin cậy đưa tệp vào, việc đặt nó ở đầu PATH tiềm ẩn rủi ro. **Không sao chép ví dụ này vào PATH thực tế**. Nên sử dụng thư mục do người vận hành hoặc hệ thống quản lý, có quyền ghi phù hợp và nguồn công cụ được xác minh.

### 10.2. Thành phần rỗng và thư mục hiện tại

Trên nhiều shell Unix, PATH chứa thành phần rỗng, chẳng hạn:

```text
/usr/bin::/bin
```

có thể khiến thư mục hiện tại được xem là một điểm tìm chương trình. Tương tự, đặt `.` vào PATH thể hiện việc tìm chương trình ở CWD. Điều này tạo nguy cơ chạy chương trình trùng tên được đặt trong thư mục làm việc không đáng tin.

Tránh:

```bash
# Ví dụ cần tránh:
# PATH=".:$PATH"
# PATH="$PATH:"
```

Không đồng nhất hành vi này với mọi phiên bản PowerShell hoặc mọi API khởi chạy Windows; mỗi môi trường có quy tắc riêng. Khi cần chạy một tệp tại CWD, hãy **chỉ định đường dẫn rõ ràng** sau khi xác minh tệp, thay vì thêm CWD vào danh sách tìm kiếm chung.

### 10.3. Biến môi trường PATH không phải vùng bí mật

PATH có thể chứa thông tin về vị trí cài công cụ, tên thư mục hoặc cấu trúc máy. Không nhúng token hay mật khẩu vào tên thư mục PATH rồi in toàn bộ PATH vào log công khai. Khi cần hỗ trợ vận hành, có thể báo **thư mục liên quan** và lệnh tìm được thay vì xuất toàn bộ môi trường.

## 11. Chẩn đoán lỗi “không tìm được lệnh”

| Triệu chứng | Nguyên nhân nên kiểm tra | Cách tiếp cận |
| --- | --- | --- |
| `command not found` trong Bash | Tên sai, chưa cài, PATH thiếu thư mục hoặc file không thể thực thi | `type -a name`, `command -v name`, kiểm tra thư mục đã cài. |
| `not recognized` trong PowerShell | Tên/đường dẫn không khớp, PATH phiên hiện tại thiếu mục | `Get-Command name -All`, quan sát `$env:PATH`. |
| Chạy trong terminal được nhưng CI không được | PATH, shell, CWD và môi trường khởi chạy khác | In thông tin không nhạy cảm ngay trong job; so sánh đường dẫn chương trình. |
| Chạy sai phiên bản | Một bản khác đứng trước trong PATH, alias/shim/launcher | `type -a` hoặc `Get-Command -All`; xem phiên bản chương trình thực tế. |
| Cài xong nhưng terminal cũ không thấy | Tiến trình đang chạy chưa nhận PATH cấu hình mới | Kiểm tra PATH hiện tại, mở phiên mới theo cơ chế cấu hình, hoặc đặt tạm đúng mục. |
| Tìm thấy tệp nhưng không chạy | Thiếu quyền, định dạng sai, phụ thuộc thiếu, chính sách bảo mật | Kiểm tra tệp thực thi, quyền và lỗi cụ thể của hệ điều hành. |
| Chương trình chạy nhưng không thấy `./config.yml` | Đường dẫn dữ liệu phụ thuộc CWD | Kiểm tra CWD và đường dẫn tệp; không chỉnh PATH một cách máy móc. |

Quy trình điều tra đề xuất:

1. **Xác định đúng shell và phiên bản:** Bash, Windows PowerShell 5.1 hay PowerShell 7+.
2. **Tìm cách shell phân giải lệnh:** dùng `type -a`/`command -v` trên Bash hoặc `Get-Command -All` trên PowerShell.
3. **Xác nhận tệp thực thi thực tế:** vị trí cài đặt, phần mở rộng cần thiết trên Windows, quyền truy cập và phiên bản.
4. **Quan sát PATH đang dùng trong tiến trình lỗi:** không dùng PATH của terminal khác để suy ra cấu hình của CI/service.
5. **Chỉnh phạm vi nhỏ nhất rồi kiểm tra lại:** thử đường dẫn tuyệt đối hoặc PATH tạm; chỉ sau khi xác định đúng nguyên nhân mới quyết định lưu cấu hình lâu dài.

Khi báo cáo một lỗi, ghi lại *lệnh đã chạy*, *shell và phiên bản*, *cách phân giải tên lệnh*, *đường dẫn kết quả*, *mã thoát* và *thông báo lỗi*. Những thông tin này giúp phân biệt vấn đề cài đặt, tìm lệnh và chạy chương trình.

## 12. Bài tập thực hành

### Bài tập A — Phân tích thứ tự

Giả sử có hai tệp thực thi phù hợp:

```text
/opt/course/bin/demo   -> bản course
/usr/local/bin/demo    -> bản local
```

PATH là:

```text
/usr/local/bin:/opt/course/bin:/usr/bin
```

**Câu hỏi:** khi Bash cần tìm tệp chương trình ngoài tên `demo` mà không có alias/hàm/builtin che khuất, bản nào được ưu tiên?

**Đáp án:** bản tại `/usr/local/bin/demo` vì thư mục chứa nó đứng trước. Đảo thứ tự hai thư mục có thể làm thay đổi kết quả.

### Bài tập B — Xác định mục PATH cần thêm

Một công cụ có đường dẫn đầy đủ:

```text
/home/learner/tools/report-cli
```

**Câu hỏi:** cần thêm đường dẫn nào vào PATH để gọi `report-cli` theo tên, giả sử tệp có quyền thực thi phù hợp?

**Đáp án:** thêm **`/home/learner/tools`**. Không thêm cả đường dẫn đến `report-cli` vào danh sách thư mục.

### Bài tập C — PATH của shell cha có thay đổi không?

Chạy trong Bash:

```bash
lpd_before_path=$PATH
(
    PATH="$HOME/.local/bin:$PATH"
    export PATH
    printf 'Trong con: %s\n' "$PATH"
)
if [[ $PATH == "$lpd_before_path" ]]; then
    printf 'Shell cha khong thay doi\n'
fi
```

**Dự đoán:** in thông báo `Shell cha khong thay doi`. Việc gán PATH ở trong subshell không quay ngược về môi trường của Bash cha.

### Bài tập D — Vì sao PowerShell không chạy tệp trong CWD?

Giả sử `tool.exe` nằm trong thư mục hiện tại, không có thư mục đó trong PATH. Gọi `tool` không tìm được chương trình.

**Cách diễn đạt rõ ý định trong PowerShell trên Windows:**

```powershell
# Chỉ chạy nếu tệp tồn tại và được tin cậy:
# .\tool.exe
```

Không cần thêm thư mục hiện tại vào PATH chỉ để gọi một tệp cụ thể. Với tệp ở thư mục khác, dùng đường dẫn đầy đủ và toán tử gọi `&` khi cần.

### Bài tập E — Lệnh nào cho biết loại lệnh?

Trong Bash:

```bash
type -a cd
type -a printf
```

Trong PowerShell:

```powershell
Get-Command cd -All
Get-Command Get-Location -All
```

**Quan sát:** `cd` có thể là builtin trong Bash nhưng là alias đến `Set-Location` trong PowerShell. Hai shell không dùng PATH theo cùng một cách cho mọi tên lệnh.

### Bài tập F — Nhận diện cấu hình rủi ro

PATH trên Unix có dạng:

```text
.:/tmp/untrusted:/usr/bin:/bin
```

**Câu hỏi:** có những rủi ro gì?

**Đáp án:** `.` làm CWD trở thành vị trí tìm chương trình; `/tmp/untrusted` có thể cho người khác đặt tệp thực thi trùng tên. Nên bỏ các mục không đáng tin khỏi chuỗi tìm kiếm và chỉ thêm thư mục do mình kiểm soát.

## 13. Nguyên tắc sử dụng PATH trong tự động hóa

Khi viết script cho laptop, terminal tương tác, CI hoặc service, hãy xác định rõ **công cụ cần chạy được cài ở đâu** và **tiến trình thực sự nhận PATH nào**. PATH có thể khác nhau giữa người dùng, giữa phiên shell, giữa môi trường nâng quyền và giữa các job tự động hóa.

Một script đáng tin cậy nên:

- Dùng cách tra cứu lệnh của chính shell khi cần xác minh công cụ; nếu phải dùng phiên bản cụ thể, cân nhắc gọi đường dẫn thực thi được xác định rõ.
- Thêm **thư mục** vào PATH ở phạm vi nhỏ nhất, giữ thứ tự có chủ đích và tránh thư mục không đáng tin.
- Hiểu rằng PATH dùng để tìm **chương trình**, còn CWD dùng để giải quyết nhiều **đường dẫn dữ liệu tương đối**.
- Giữ đường dẫn có khoảng trắng thành một giá trị khi gọi lệnh và không nhúng dấu quote vào từng thành phần của biến PATH.
- Kiểm tra kết quả sau khi sửa bằng chính lệnh, phiên bản shell và môi trường triển khai sẽ sử dụng.

PATH là một danh sách đường tìm kiếm có thứ tự; nó kết nối tên lệnh ngắn với chương trình có thể thực thi. Nắm được cách shell ưu tiên alias, hàm, builtin/cmdlet và cách nó tìm chương trình ngoài giúp bạn tránh nhầm phiên bản, sửa đúng lỗi cấu hình và giảm nguy cơ chạy nhầm mã không đáng tin.
