# Shell là gì và vai trò trong hệ điều hành

> **Chương:** Tổng quan
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi mở một cửa sổ Terminal và nhập `git status`, `python app.py` hay `Get-Process`, ta đang làm việc qua **shell**. Shell giúp chuyển yêu cầu của con người hoặc của script thành các thao tác có thể thực hiện trong môi trường hệ điều hành. Hiểu đúng vai trò này là nền tảng để sử dụng dòng lệnh, tự động hóa và khắc phục sự cố một cách có kiểm soát.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích shell là gì, phân biệt shell với terminal, giao diện dòng lệnh (CLI) và kernel.
2. Mô tả hành trình cơ bản từ một dòng lệnh đến chương trình được thực thi và kết quả trả về.
3. Nêu vai trò của shell trong quản trị hệ thống, phát triển phần mềm, vận hành máy chủ và tự động hóa.
4. Nhận diện khác biệt quan trọng giữa Bash và PowerShell, đặc biệt về cú pháp và dữ liệu truyền qua pipeline.
5. Thực hiện một số lệnh quan sát an toàn, xác định shell đang dùng và đọc kết quả ở mức cơ bản.

## 2. Shell là gì?

**Shell là chương trình cung cấp môi trường để người dùng hoặc chương trình khác gửi lệnh, tổ chức việc thực thi lệnh và nhận kết quả.** Shell thường đọc câu lệnh, phân tích cú pháp theo ngôn ngữ của nó, xử lý các thành phần như biến và toán tử, rồi thực hiện lệnh nội bộ hoặc gọi chương trình khác.

Tên *shell* gợi hình ảnh một lớp vỏ giao tiếp nằm ngoài phần lõi (*kernel*) của hệ điều hành. Đây là cách hình dung hữu ích, nhưng không nên hiểu rằng mọi yêu cầu đối với hệ điều hành đều bắt buộc đi qua shell: ứng dụng đồ họa, dịch vụ nền và nhiều chương trình khác có thể gọi API hệ điều hành trực tiếp.

Các shell phổ biến:

| Shell | Môi trường thường gặp | Đặc điểm nổi bật |
| --- | --- | --- |
| **Bash** (Bourne Again Shell) | Linux, máy chủ Unix-like, WSL; có thể cài trên nhiều nền tảng | Cú pháp lệnh và script phổ biến, pipeline dựa trên luồng byte/văn bản. |
| **Zsh** | macOS và nhiều môi trường Unix-like | Có nhiều tính năng tương tác, hoàn thành lệnh và tùy biến; cú pháp gần Bash nhưng không hoàn toàn giống. |
| **PowerShell** | Windows, Linux, macOS | Là shell đồng thời là ngôn ngữ scripting; pipeline giữa các lệnh PowerShell chủ yếu truyền **đối tượng**. |
| **CMD (`cmd.exe`)** | Windows | Bộ thông dịch lệnh truyền thống, cú pháp batch và mở rộng biến khác PowerShell. |
| **sh** | Hệ Unix-like | Tên gọi/giao diện cho shell theo phong cách POSIX; chương trình cụ thể đứng sau `sh` tùy hệ thống. |

Một hệ điều hành có thể cài nhiều shell. **Cùng một câu lệnh không nhất thiết có cùng ý nghĩa ở các shell khác nhau.** Ví dụ, `echo "$HOME"` là cú pháp quen thuộc của Bash, còn PowerShell dùng `$HOME` hoặc `$env:HOME` (nếu biến môi trường đó tồn tại), tùy ý định sử dụng. Khi viết hướng dẫn hay script, cần ghi rõ shell được dùng.

## 3. Phân biệt shell, terminal, CLI và kernel

Những khái niệm này liên quan nhưng có chức năng khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Terminal / terminal emulator** | Cung cấp cửa sổ hoặc giao diện để nhập liệu, hiển thị đầu ra và tương tác với tiến trình dòng lệnh. | Windows Terminal, GNOME Terminal, iTerm2. |
| **Shell** | Hiểu cú pháp dòng lệnh, quản lý trạng thái phiên làm việc và điều phối thực thi. | Bash, Zsh, PowerShell, CMD. |
| **CLI (Command-Line Interface)** | Cách giao tiếp bằng lệnh; một ứng dụng cụ thể cũng có thể cung cấp CLI riêng. | Giao diện lệnh của `git`, `docker`, `kubectl`. |
| **Kernel** | Thành phần lõi của hệ điều hành quản lý tiến trình, bộ nhớ, hệ thống tệp, thiết bị và tài nguyên. | Linux kernel, Windows NT kernel. |

Một terminal có thể mở Bash hôm nay và PowerShell ngày mai; terminal không tự trở thành hai shell đó. Ngược lại, shell có thể chạy **không cần cửa sổ terminal**, chẳng hạn khi một hệ thống CI chạy script hoặc một tác vụ được lên lịch gọi `bash script.sh`.

```mermaid
flowchart TD
    U["Người dùng"] --> T["Terminal: nhận nhập liệu, hiện kết quả"]
    T --> S["Shell: phân tích và điều phối lệnh"]
    A["CI, scheduler hoặc script gọi shell"] --> S
    S --> B["Lệnh nội bộ / chức năng shell"]
    S --> P["Chương trình bên ngoài: git, python, ..."]
    B --> O["API và dịch vụ hệ điều hành"]
    P --> O
    O --> K["Kernel quản lý tài nguyên"]
```

**Ví dụ cụ thể:** Khi nhập `git status` trong Bash, terminal chuyển ký tự bạn gõ cho Bash. Bash hiểu `git` là tên lệnh cần tìm và `status` là đối số, sau đó chạy chương trình Git. Git tương tác với hệ thống tệp qua API hệ điều hành để kiểm tra repository. Kết quả được trả về và terminal hiển thị cho bạn.

> **Điểm dễ nhầm:** Dấu nhắc lệnh như `$`, `#`, `PS>` thường chỉ cho biết shell đang sẵn sàng nhận lệnh, **không phải** một phần cần gõ vào. Dấu `#` còn có thể xuất hiện khi đang ở phiên Unix-like có quyền cao, nhưng không thể dùng riêng ký tự này để khẳng định quyền truy cập thực tế.

## 4. Một lệnh đi qua shell như thế nào?

Để hiểu shell, hãy xem lệnh đơn giản trong Bash:

```bash
printf 'Thư mục hiện tại: %s\n' "$PWD"
```

Diễn biến ở mức khái niệm:

1. **Nhận đầu vào:** Bash nhận chuỗi lệnh từ bàn phím hoặc từ tệp script.
2. **Phân tích cú pháp:** Bash nhận diện tên lệnh `printf`, đối số, dấu nháy, ký hiệu biến `$PWD` và những thành phần cú pháp khác.
3. **Mở rộng biểu thức theo quy tắc shell:** Giá trị biến `$PWD` được sử dụng; dấu nháy kép giúp giữ giá trị đó thành một đối số, ngay cả khi đường dẫn chứa khoảng trắng.
4. **Giải quyết và thực thi lệnh:** Trong Bash, `printf` thường là lệnh *builtin* nên shell có thể thực hiện ngay; với chương trình ngoài như `git`, shell tìm tệp thực thi và khởi chạy tiến trình thích hợp.
5. **Xử lý đầu ra và trạng thái:** Kết quả có thể được in ra terminal, chuyển đến tệp hoặc đến lệnh khác. Shell nhận trạng thái hoàn tất để quyết định bước tiếp theo.

Không phải shell nào cũng áp dụng cùng các bước mở rộng cú pháp, thứ tự tìm lệnh và cách quản lý tiến trình. Mô hình trên giúp hiểu **mục đích chung**, không phải một thuật toán cố định của mọi shell.

### Lệnh nội bộ và chương trình bên ngoài

Trong Bash, `cd` là ví dụ quan trọng của lệnh nội bộ: nó phải đổi thư mục làm việc của **chính phiên shell hiện tại**. Một chương trình bên ngoài thông thường chỉ đổi được thư mục làm việc của tiến trình của nó, không tự thay đổi thư mục của shell cha.

```bash
pwd                # Xem thư mục hiện tại
type cd            # Kiểm tra cd thuộc loại lệnh nào trong Bash
type git           # Xem Bash phân giải tên git ra sao, nếu Git có sẵn
command -v git     # Tìm lệnh git trong môi trường Bash hiện tại
```

PowerShell có thêm các loại lệnh như *cmdlet*, function, alias, script và chương trình thực thi. Có thể kiểm tra bằng:

```powershell
Get-Location
Get-Command Set-Location
Get-Command git -ErrorAction SilentlyContinue
```

Vì có alias và function, hai máy có thể xử lý cùng tên lệnh khác nhau. Khi nghi ngờ, hãy **kiểm tra lệnh thực sự được phân giải thành gì** trước khi chạy một lệnh quan trọng.

## 5. Những khả năng cốt lõi làm shell hữu ích

### 5.1. Điều hướng và làm việc với đường dẫn

Shell duy trì một thư mục làm việc hiện tại (*current working directory*). Đường dẫn tương đối được hiểu theo ngữ cảnh đó; đường dẫn tuyệt đối trỏ đến vị trí cụ thể từ gốc tương ứng của hệ thống tệp.

```bash
# Bash
pwd
ls
cd /tmp
pwd
```

```powershell
# PowerShell
Get-Location
Get-ChildItem
Set-Location $HOME
Get-Location
```

Đường dẫn và dấu phân cách khác nhau giữa nền tảng: Unix-like thường có dạng `/home/user/project`, còn Windows thường có dạng `C:\Users\User\project`. PowerShell có thể chạy trên nhiều hệ điều hành, vì vậy **shell đang sử dụng** và **hệ điều hành bên dưới** là hai yếu tố độc lập cần xác định.

### 5.2. Biến, môi trường và tìm kiếm lệnh qua PATH

Shell có biến để lưu trạng thái ngắn hạn. *Biến môi trường* là các cặp tên–giá trị được cung cấp cho tiến trình con khi tạo tiến trình; chúng thường cấu hình cách chương trình hoạt động. `PATH` là biến môi trường quan trọng chứa các thư mục dùng để tìm chương trình theo tên (cú pháp phân tách thư mục tùy nền tảng).

```bash
# Bash: biến shell và biến môi trường không hoàn toàn giống nhau
project_name='demo'
printf 'Project: %s\n' "$project_name"
printf 'PATH: %s\n' "$PATH"
command -v git
```

```powershell
# PowerShell: biến PowerShell và biến môi trường được truy cập khác nhau
$projectName = 'demo'
Write-Output "Project: $projectName"
Write-Output "PATH: $env:PATH"
Get-Command git -ErrorAction SilentlyContinue
```

Ví dụ, nếu shell báo không tìm thấy `node`, vấn đề có thể là Node.js chưa được cài, thư mục chứa chương trình không thuộc `PATH`, hoặc bạn đang dùng một phiên shell chưa nhận cấu hình mới. Không nên mặc định mọi lỗi “command not found” là lỗi cú pháp.

### 5.3. Quoting và truyền đối số chính xác

Shell cần biết chỗ nào là một đối số, chỗ nào là ký tự mang ý nghĩa đặc biệt. Đường dẫn chứa khoảng trắng là ví dụ dễ thấy:

```bash
# Bash: hai dấu nháy giữ đường dẫn thành một đối số
ls "/tmp/my reports"
```

```powershell
# PowerShell: LiteralPath xử lý đường dẫn theo đúng tên ký tự được cung cấp
Get-ChildItem -LiteralPath 'C:\My Reports'
```

Các đường dẫn trên chỉ là ví dụ, có thể không tồn tại trên máy bạn. Ngoài khoảng trắng, cú pháp quoting/escaping còn quyết định cách shell xử lý ký tự `$`, dấu nháy, dấu sao `*` và chuỗi do bên ngoài cung cấp. **Không sao chép nguyên cú pháp quoting của Bash sang PowerShell** rồi kỳ vọng kết quả giống nhau.

### 5.4. Luồng vào/ra và pipeline

Chương trình dòng lệnh thường làm việc với ba luồng tiêu chuẩn: **stdin** (đầu vào chuẩn), **stdout** (đầu ra chuẩn) và **stderr** (đầu ra lỗi chuẩn). Ở môi trường Unix-like, chúng thường tương ứng với các file descriptor `0`, `1`, `2`.

```bash
# Bash: truyền stdout của printf sang wc để đếm số dòng
printf 'alpha\nbeta\n' | wc -l
```

Kết quả dự kiến là `2`. Dấu `|` tạo một **pipeline**, cho phép đầu ra của lệnh trước làm đầu vào của lệnh sau. Một ví dụ chuyển đầu ra vào tệp trong Bash:

```bash
printf 'Hello, shell!\n' > hello.txt
```

Lệnh này **tạo hoặc ghi đè** `hello.txt` trong thư mục làm việc hiện tại. Trước khi chạy lệnh có `>`, cần xác định đúng đích ghi.

PowerShell cũng dùng `|`, nhưng khi nối các **cmdlet PowerShell**, luồng xử lý là đối tượng có thuộc tính thay vì chỉ là các dòng văn bản:

```powershell
Get-Process | Where-Object { $_.CPU -gt 0 } | Select-Object -First 5 Name, CPU
```

Ví dụ trên lọc các tiến trình có thuộc tính thời gian CPU lớn hơn `0` và chọn tối đa năm đối tượng; kết quả thực tế tùy máy. Khi PowerShell gọi chương trình native (như `git`), dữ liệu truyền qua ranh giới với chương trình đó vẫn cần tuân theo cách chương trình native nhận và ghi luồng văn bản/byte. Đây là một khác biệt quan trọng khi chuyển script giữa Bash và PowerShell.

### 5.5. Mã thoát và điều kiện thành công

Sau khi một chương trình kết thúc, hệ điều hành cung cấp trạng thái hoàn tất cho tiến trình gọi; shell cho phép truy cập hoặc sử dụng trạng thái này. Với nhiều công cụ CLI, **mã thoát `0` nghĩa là thành công**, mã khác `0` biểu thị lỗi hoặc một kết quả không thỏa điều kiện. Ý nghĩa cụ thể phải theo tài liệu của từng công cụ.

```bash
# Bash: đọc mã thoát ngay sau lệnh cần kiểm tra
command -v git >/dev/null 2>&1
printf 'Ma thoat cua lenh vua kiem tra: %s\n' "$?"
```

Trong PowerShell, `$?` thể hiện lệnh cuối thành công hay không dưới dạng Boolean. `$LASTEXITCODE` lưu mã thoát của chương trình native gần nhất hoặc script PowerShell gọi `exit`, nên không nên coi hai biến này là cùng một thứ:

```powershell
git --version
Write-Output "Ma thoat cua git: $LASTEXITCODE"
```

Ví dụ PowerShell giả định Git được cài và có thể được gọi. Mã thoát đặc biệt hữu ích trong CI: một bước kiểm thử thất bại có thể khiến pipeline ngừng triển khai thay vì tiếp tục như thể mọi thứ đã thành công.

### 5.6. Script và điều phối tiến trình

Lệnh có thể gõ từng dòng hoặc lưu thành **script** để chạy nhiều lần. Script giúp các bước kiểm tra, build, sao lưu, triển khai hoặc thu thập dữ liệu có thể lặp lại và được review.

Ví dụ script Bash chỉ kiểm tra môi trường, không sửa hệ thống:

```bash
#!/usr/bin/env bash

printf 'Current directory: %s\n' "$PWD"

if command -v git >/dev/null 2>&1; then
    printf 'Git available: '
    git --version
else
    printf 'Git is not available in PATH\n' >&2
    exit 1
fi
```

Nếu lưu thành `check-git.sh`, có thể chạy bằng `bash check-git.sh` trên máy có Bash. Shell còn có thể quản lý lệnh chạy nền, nhận tín hiệu, đợi tiến trình, xử lý lỗi và dọn tài nguyên; đây là những năng lực nâng cao sẽ cần khi tự động hóa công việc thực tế.

## 6. Vai trò của shell trong công việc thực tế

| Ngữ cảnh | Shell giúp làm gì? | Ví dụ |
| --- | --- | --- |
| **Phát triển phần mềm** | Chạy công cụ, build, test, kiểm tra trạng thái mã nguồn. | `git status`, `npm test`, `dotnet build`. |
| **Quản trị hệ thống** | Quan sát tiến trình, kiểm tra quyền, cấu hình và log. | `ps`, `Get-Process`, công cụ đọc log. |
| **CI/CD và tự động hóa** | Chạy chuỗi bước có điều kiện, phát hiện lỗi qua mã thoát. | Script kiểm tra toolchain trước khi build. |
| **Máy chủ và kết nối từ xa** | Thao tác trên máy không có giao diện đồ họa; tương tác qua SSH hoặc phiên từ xa. | Mở Bash trên máy Linux bằng SSH. |
| **Container và môi trường tạm thời** | Kiểm tra nội dung image, cấu hình và tiến trình khi có shell phù hợp. | Chạy lệnh chẩn đoán trong container. |
| **Xử lý dữ liệu** | Kết hợp công cụ để lọc, đếm, biến đổi đầu ra. | Pipeline giữa `printf` và `wc`. |

Shell đặc biệt hữu ích khi cần **lặp lại cùng một thao tác**, chạy trên máy từ xa, hoặc lưu các bước thành tệp để người khác xem xét. Tuy nhiên, thao tác có thể nguy hiểm nếu nhắm sai đường dẫn, sai máy, sai quyền hoặc xử lý không đúng dữ liệu đầu vào. Khả năng tự động hóa càng cao thì việc kiểm soát ngữ cảnh thực thi càng quan trọng.

## 7. Bash và PowerShell: hai cách tiếp cận cần phân biệt

Hai shell đều cho phép chạy chương trình bên ngoài, sử dụng biến, pipeline và viết script. Sự khác biệt xuất hiện ngay từ cú pháp lẫn kiểu dữ liệu:

| Mục đích | Bash | PowerShell |
| --- | --- | --- |
| Xem thư mục đang đứng | `pwd` | `Get-Location` |
| Liệt kê tệp | `ls` | `Get-ChildItem` |
| Truy cập biến thông thường | `$name` | `$name` |
| Truy cập biến môi trường | `$PATH` | `$env:PATH` |
| Kiểm tra cách tìm lệnh | `type git` / `command -v git` | `Get-Command git` |
| Lọc dữ liệu qua pipeline | Công cụ nhận và phát luồng văn bản/byte | Cmdlet nhận và phát đối tượng có thuộc tính |
| Kiểm tra kết quả lệnh | `$?` chứa trạng thái số của pipeline gần nhất | `$?` là Boolean; `$LASTEXITCODE` áp dụng cho mã thoát native gần nhất |
| Phần mở rộng script phổ biến | `.sh` | `.ps1` |

**Lưu ý:** PowerShell trên Windows có thể định nghĩa alias `ls` và `pwd`, nhưng điều đó không khiến cú pháp và hành vi của Bash tương thích toàn bộ với PowerShell. Ngược lại, ngay cả Bash và Zsh cũng có những khác biệt cần lưu ý khi viết script. Để tạo tài liệu hoặc quy trình ổn định, nên dùng cú pháp đặc trưng của shell đích và kiểm tra trên đúng môi trường chạy.

## 8. Tình huống thực hành: kiểm tra môi trường trước khi chạy dự án

**Bối cảnh:** Một đồng nghiệp gửi bạn repository và yêu cầu chạy thử ứng dụng. Bạn đang ở terminal nhưng chưa chắc terminal mở shell nào, có đứng đúng thư mục hay có Git trong `PATH` hay chưa.

Thay vì chạy ngay một chuỗi lệnh lạ, hãy kiểm tra theo thứ tự:

1. **Xác định shell:** Quan sát ứng dụng/phiên đang mở. Trong Bash có thể xem `printf '%s\n' "$0"` như một gợi ý về tên shell hoặc script đang chạy; trong PowerShell xem `$PSVersionTable.PSVersion`. Lưu ý `$0` không phải công cụ xác nhận tuyệt đối loại shell trong mọi tình huống.
2. **Xác định thư mục:** Dùng `pwd` (Bash) hoặc `Get-Location` (PowerShell). Kiểm tra liệu bạn đã đứng trong thư mục repository chưa.
3. **Kiểm tra Git có sẵn:** Dùng `command -v git` trong Bash hoặc `Get-Command git` trong PowerShell; sau đó dùng `git --version` nếu tìm thấy.
4. **Quan sát trạng thái mã nguồn:** Tại thư mục repository Git hợp lệ, chạy `git status --short`. Nếu Git báo không phải repository, cần kiểm tra vị trí hiện tại thay vì mặc định mã nguồn bị hỏng.
5. **Đọc kết quả và chỉ sửa khi đã rõ nguyên nhân:** Phân biệt lỗi không tìm được lệnh, sai thư mục, quyền truy cập và lỗi của chính công cụ.

Một phiên Bash minh họa khi Git có sẵn và thư mục đã là repository:

```bash
pwd
command -v git
git --version
git status --short
```

Một phiên PowerShell tương đương:

```powershell
Get-Location
Get-Command git -ErrorAction SilentlyContinue
git --version
git status --short
```

Đầu ra phụ thuộc máy và repository; `git status --short` có thể không in gì khi working tree sạch. Những thao tác trên chủ yếu dùng để **quan sát**, thích hợp để thu thập dữ kiện trước khi can thiệp cấu hình hoặc mã nguồn.

## 9. Sai lầm thường gặp và nguyên tắc làm việc an toàn

| Hiểu nhầm / sự cố | Cách hiểu hoặc xử lý đúng |
| --- | --- |
| “Terminal chính là Bash.” | Terminal là nơi tương tác; Bash chỉ là một shell có thể chạy bên trong. |
| “Shell là kernel nên có thể thao tác mọi tài nguyên.” | Shell là một chương trình và vẫn chịu giới hạn quyền của tiến trình đang chạy. |
| “Lệnh có cùng tên sẽ chạy giống nhau trên mọi máy.” | Alias, function, chương trình, `PATH`, phiên bản và shell có thể khác nhau. |
| “Không tìm thấy lệnh nghĩa là script sai.” | Kiểm tra cài đặt chương trình, `PATH` và môi trường trước. |
| “Dòng lệnh thành công vì có chữ in ra màn hình.” | Kiểm tra thông báo lỗi, luồng stderr và mã thoát. |
| “Có thể ghép trực tiếp mọi chuỗi nhập từ người dùng thành một lệnh.” | Dữ liệu không tin cậy phải được truyền như **dữ liệu/đối số** bằng cơ chế phù hợp; tránh `eval`, `Invoke-Expression` hoặc ghép chuỗi tùy tiện. |

Các thói quen nên có ngay từ đầu:

- Xem **shell, thư mục hiện tại, máy đích và quyền thực thi** trước khi chạy lệnh có tác dụng thay đổi dữ liệu.
- Dùng quoting đúng shell, nhất là với đường dẫn chứa khoảng trắng hoặc dữ liệu bên ngoài.
- Hiểu tác dụng của các toán tử ghi tệp như `>` và những lệnh thay đổi/xóa dữ liệu trước khi thực thi.
- Tránh chạy script tải từ Internet khi chưa kiểm tra nội dung, nguồn gốc và tác động của nó.
- Đọc cả kết quả lẫn mã thoát, đặc biệt trong script tự động hóa và CI.

## 10. Tự kiểm tra kiến thức

**Bài tập 1 — Phân loại thành phần.** Với tình huống “mở Windows Terminal, chạy PowerShell rồi nhập `git status`”, hãy xác định terminal, shell và chương trình CLI.

*Đáp án gợi ý:* Windows Terminal là terminal; PowerShell là shell; Git là chương trình cung cấp CLI, với `status` là lệnh con của Git.

**Bài tập 2 — Đọc đường đi của một lệnh.** Hãy giải thích tại sao `cd` cần làm thay đổi trạng thái của phiên shell, trong khi `git --version` có thể chạy như chương trình bên ngoài.

*Đáp án gợi ý:* `cd` cần cập nhật thư mục làm việc mà các lệnh tiếp theo của shell sẽ sử dụng; `git --version` tính toán và xuất thông tin rồi kết thúc, không cần thay đổi trạng thái của shell cha.

**Bài tập 3 — Thử một pipeline chỉ đọc.** Trong môi trường có Bash, chạy `printf 'a\nb\nc\n' | wc -l`. Dự đoán rồi kiểm tra số dòng.

*Đáp án gợi ý:* `3`, vì `printf` xuất ba dòng và `wc -l` đếm ký tự kết thúc dòng trong đầu vào.

**Bài tập 4 — Chẩn đoán nhanh.** Khi chạy `git status` thấy thông báo “not a git repository”, hãy nêu hai điều cần kiểm tra trước khi cài đặt lại Git.

*Đáp án gợi ý:* Kiểm tra thư mục làm việc hiện tại và xác nhận thư mục dự án thực sự là repository Git; thông báo này tự nó không chứng minh Git bị thiếu.

**Bài tập 5 — So sánh shell.** Tại sao không nên giả định `ls`, `$PATH` và pipeline có cùng hành vi trong Bash và PowerShell?

*Đáp án gợi ý:* Cách phân giải lệnh/alias, cú pháp biến môi trường và mô hình truyền dữ liệu qua pipeline của hai shell khác nhau.

## 11. Ghi nhớ

Shell là môi trường thực thi và điều phối lệnh, đóng vai trò cầu nối giữa người dùng hoặc script với các chương trình và dịch vụ hệ điều hành. Terminal là giao diện tương tác, còn kernel quản lý tài nguyên ở tầng lõi. Khi làm việc với shell, cần luôn biết **mình đang ở shell nào, thư mục nào, gọi chương trình nào và kết quả hoàn tất là gì**. Bốn câu hỏi đó sẽ theo bạn xuyên suốt các chủ đề đường dẫn, biến môi trường, quoting, pipeline, mã thoát, script và tự động hóa.
