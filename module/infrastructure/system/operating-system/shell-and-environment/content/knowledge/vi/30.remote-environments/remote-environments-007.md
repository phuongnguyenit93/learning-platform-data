# Chuyển đổi đường dẫn khi qua ranh giới nền tảng

## 1. Vấn đề: một file, nhiều cách gọi nhưng không phải đường dẫn nào cũng dùng được

Bạn có một dự án trong Windows:

```text
C:\Users\Mai\Projects\reporting\data\input.csv
```

Một chương trình Windows có thể mở file bằng đường dẫn trên. Khi gọi chương trình chạy trong WSL, vị trí tương ứng **trong cấu hình WSL thông dụng** có thể là:

```text
/mnt/c/Users/Mai/Projects/reporting/data/input.csv
```

Nếu cùng chương trình ấy được chạy **trong container**, đường dẫn phải là nơi file thực sự được mount, ví dụ:

```text
/workspace/data/input.csv
```

Nếu được chạy qua SSH trên một máy Linux **khác**, không có cơ sở nào kết luận file đó tồn tại ở bất kỳ đường dẫn nào của remote host: phải chuyển dữ liệu qua kết nối, mount storage hoặc cấu hình một path thực của remote host.

Điểm quyết định: **chuyển đổi cách viết đường dẫn không đồng nghĩa di chuyển dữ liệu hoặc tạo quyền truy cập**. Thay dấu `\` bằng `/` cũng không tự biến một file trên Windows thành file trên server Linux.

Bài **“Chuyển đổi đường dẫn khi qua ranh giới nền tảng”** thuộc chương **Môi trường từ xa** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module tập trung vào shell, quoting, biến môi trường, `PATH`, I/O, pipeline, mã thoát, Bash, PowerShell và automation có thể kiểm chứng. Bài này nối các nền tảng đó qua **ranh giới nơi một process khác diễn giải file path**.

## 2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt *filesystem path*, *shell token*, *URL/URI*, *mount path* và *remote path*.
2. Hiểu các kiểu đường dẫn tuyệt đối, tương đối, drive-qualified, drive-relative và UNC trên Windows.
3. Nhận diện khi nào đường dẫn Unix cần mapping thật, không chỉ thay separator.
4. Sử dụng có điều kiện `wslpath`, `cygpath` và các cơ chế chuyển path được môi trường hỗ trợ.
5. Phân biệt host path với container path và local path với SSH remote path.
6. Quote đường dẫn ở **đúng shell/parser**, giữ ranh giới đối số khi gọi native executable.
7. Kiểm tra owner, mount, symlink, case, Unicode và quyền truy cập tại phía **process đích**.
8. Chọn cơ chế truyền file, bind mount hoặc API path thích hợp trong script đa nền tảng.

Các lệnh thăm dò trong bài là ví dụ quan sát; không tự thay mounts, quyền hệ thống, remote files hoặc cấu hình WSL/Docker.

## 3. Một path chỉ có nghĩa trong một ngữ cảnh diễn giải

Một chuỗi như `C:\data\report.csv` hay `/data/report.csv` chưa đủ để xác định file. Cần biết:

- **Hệ điều hành và filesystem namespace:** Windows, Linux, macOS, WSL distro, container mount namespace, remote server.
- **Working directory** của process nếu path là tương đối.
- **Path grammar:** drive, UNC, POSIX slash, shell provider path hoặc URI.
- **Volume/mount mapping:** host folder nào được mount tại đâu trong container/WSL.
- **Identity và quyền:** user/group/ACL có đọc được file ấy không.
- **File tồn tại tại thời điểm truy cập:** path có thể bị thay hoặc không được đồng bộ.
- **Chương trình đang parse:** shell, native tool, runtime library hoặc một file config.

Đừng kết luận hai chuỗi cùng chỉ một file chỉ vì **phần cuối của chúng giống nhau**.

## 4. Ba ranh giới: parser, process và filesystem

```mermaid
flowchart LR
    A["Input path như một chuỗi"] --> B["Shell/parser của bên gọi"]
    B --> C["argv hoặc stdin tới process đích"]
    C --> D["Path API của OS/runtime đích"]
    D --> E["Filesystem namespace và mount"]
    E --> F["File thật + permissions"]
```

Ví dụ `PowerShell → wsl.exe → Bash trong WSL → chương trình Linux` có nhiều tầng. Một dấu quote có thể bị xử lý ở PowerShell rồi không còn tới Bash; một dấu backslash có thể là separator Windows nhưng là escape trong một shell Unix; `/mnt/c` là path WSL, không tự tồn tại trên Linux server khác.

**Chuyển path** là thao tác liên quan chủ yếu tới tầng **process/namespace**; **quoting** liên quan tới tầng **parser**; **cấp quyền/mount** liên quan tới tầng **filesystem**. Ba loại vấn đề cần giải quyết riêng.

## 5. Nhóm đường dẫn cần phân biệt

| Loại | Ví dụ | Ai hiểu? |
|---|---|---|
| POSIX absolute path | `/home/mai/report.csv` | Process trong một namespace Unix tương ứng |
| POSIX relative path | `reports/2026.csv` | Process giải theo working directory |
| Windows drive-absolute | `C:\Work\report.csv` | Win32/Windows APIs trong context hỗ trợ |
| Windows drive-relative | `C:report.csv` | Theo *current directory của ổ C*, không tự là `C:\report.csv` |
| Windows rooted-on-current-drive | `\Work\report.csv` | Gốc của current drive; không ghi rõ drive |
| UNC network path | `\\server\share\report.csv` | Windows SMB/network path với authentication phù hợp |
| Extended-length Windows path | `\\?\C:\long\path` | Một số Win32 APIs với semantics riêng |
| WSL mount view | `/mnt/c/Work/report.csv` | WSL distro với mount layout tương ứng |
| MSYS2/Git Bash view | `/c/Work/report.csv` | Môi trường MSYS tùy cách cài/mount |
| Container bind-mount path | `/app/input/report.csv` | Process bên trong container |
| Remote SSH path | `/srv/data/report.csv` | Filesystem của remote host |
| File URI | `file:///C:/Work/report.csv` | URI parser/app có hỗ trợ, **không phải OS path raw** |

Một **path đúng cú pháp** vẫn có thể sai namespace hoặc sai ý nghĩa. Đặc biệt, POSIX path trên hai máy Linux khác nhau **không đương nhiên** chỉ cùng một file.

## 6. Unix path: dấu `/` và root thuộc một namespace

Trong các môi trường POSIX-like, `/` thường là separator và path bắt đầu bằng `/` là absolute **trong namespace hiện tại**:

```bash
pwd -P
printf 'Candidate: %s\n' '/home/mai/project/data.csv'
```

Path `/home/mai/...` bên trong container có thể **không cùng filesystem** với `/home/mai/...` trên host. WSL cũng có filesystem Linux riêng; mount Windows drive vào `/mnt/c` là một cơ chế mapping có thể được cấu hình, không là quy luật của mọi Linux.

Đường dẫn tương đối như `../data.csv` cần cwd; `~` là tilde expansion do shell thực hiện ở vị trí cú pháp thích hợp, không phải một marker phổ quát mà mọi API tự hiểu.

## 7. Windows path: `C:\x` không đồng nghĩa `C:x`

Ví dụ quan trọng:

```text
C:\reports\a.csv    Drive-absolute, tại root C:
C:reports\a.csv     Drive-relative, theo cwd được giữ cho drive C:
\reports\a.csv      Rooted path theo current drive
reports\a.csv       Relative theo current directory
\\server\share\a.csv  UNC path tới share
```

`C:reports\a.csv` **không phải** một cách viết ngắn của `C:\reports\a.csv`. Script có thể chạy khác khi current directory của drive C khác nhau.

Để automation ổn định, dùng **fully qualified path** khi tài nguyên cần xác định cố định. Trong .NET `Path.IsPathRooted` và `Path.IsPathFullyQualified` **không luôn đồng nghĩa**; phương thức `IsPathFullyQualified` còn phụ thuộc .NET version. Kiểm tra runtime mục tiêu trước khi dựa vào một API cụ thể.

## 8. UNC path có quy tắc không thể thay bằng dấu `/`

`\\server\share\folder\file.txt` là đường dẫn tới tài nguyên trên server/share được Windows hỗ trợ. Nó cần network, protocol, authentication, ACL và có thể phụ thuộc phiên làm việc.

**Không thay `\\server\share` thành `/server/share`** rồi khẳng định đã đổi sang Linux path. Trên Linux, server/share có thể cần mount SMB theo policy, ví dụ một mount ở `/mnt/team`; path thực khi đó có thể là `/mnt/team/folder/file.txt`.

Trong container hoặc WSL, việc truy cập UNC share còn phụ thuộc network/mount/integration. Đừng mang credential của người dùng Windows qua môi trường khác bằng cách copy secret vào script.

## 9. Windows separator `\` và `/` không là quy tắc thay thế tuyệt đối

Nhiều Win32 APIs chấp nhận dấu `/` làm separator trong một số normal paths, nhưng không phải mọi chương trình, shell, switch parser, extended path hoặc tool CLI đều có cùng quy tắc.

Ví dụ một công cụ Windows có thể coi `/help` là **option**, không phải path. Một tool Unix có thể coi dấu `\` là **escape** trước ký tự tiếp theo nếu đi qua Bash unquoted.

Vì vậy **không chuẩn hóa chung mọi path bằng `replace("\\", "/")`** mà không biết format đích. Cần path adapter/OS API theo từng loại đường dẫn và từng executable.

## 10. Case sensitivity không đồng nhất giữa các filesystem

Nhiều filesystem Windows mặc định có cách tra tên **không phân biệt hoa thường** nhưng giữ cách viết, trong khi các filesystem Linux phổ biến **phân biệt hoa thường**. macOS có thể dùng filesystem case-insensitive hoặc case-sensitive tùy cấu hình.

Ví dụ:

```text
reports/Q1.csv
reports/q1.csv
```

Hai tên có thể chỉ cùng một file trên filesystem này nhưng là hai files khác nhau trên filesystem khác. Khi chuyển mã nguồn/build sang WSL, container hoặc Linux CI, một import path sai chữ hoa có thể hỏng dù chạy được trên laptop.

Đừng chỉ sửa separator khi nguyên nhân là **case collision**, Git case-only rename hoặc ứng dụng tự chuyển chữ hoa/thường.

## 11. Unicode normalization và tên file bản địa hóa

Tên `Tổng kết.txt` có thể được lưu theo các biểu diễn Unicode khác nhau. Một số filesystem giữ các dạng normalization khác nhau hoặc có quy tắc so sánh tên riêng.

Điều này ảnh hưởng khi:

- Đồng bộ file giữa macOS và Linux/Windows.
- So filename bằng bytes thay vì so theo Unicode policy.
- Parse output của CLI theo encoding khác nhau.
- Dùng shell quoting với tên có dấu, khoảng trắng hoặc newline.

**Không mặc định Unicode normalization là tương đương trên mọi filesystem** và không tự đổi tên file người dùng bằng cách normalize toàn bộ directory. Với data pipeline, xác định encoding/normalization rule cần thiết rồi kiểm thử trên filesystem đích.

## 12. Symlink, junction và canonicalization làm path không còn là chuỗi đơn giản

Cùng tài nguyên có thể được truy cập qua nhiều paths do symlink (Unix), junction/reparse point (Windows) hoặc bind mount. `pwd -P`, `realpath`, `Resolve-Path` và các APIs filesystem có thể giúp quan sát đường dẫn hiện hữu, nhưng **chúng không tự chứng minh path an toàn tại mọi thời điểm**.

- Symlink resolution phụ thuộc filesystem và quyền.
- Một đường dẫn chưa tồn tại không thể được canonicalize giống file đã tồn tại.
- Path có thể bị đổi giữa kiểm tra và thao tác (**TOCTOU**).
- Canonical path trong host không nhất thiết tồn tại trong container/remote.
- Resolve file path không tự chuyển thư mục thành storage mount ở môi trường khác.

Khi cần cô lập một directory an toàn, còn phải xem ownership, symlink policies, directory handles và access control; không coi `startsWith("/safe")` là kiểm tra đủ mạnh.

## 13. Chuyển path phải xác định cặp không gian nguồn–đích

Một phép chuyển có ý nghĩa cần khai báo:

```text
source_platform: Windows host
source_namespace: C: filesystem
source_path: C:\Work\example\data.csv
target_platform: Linux container
target_namespace: container filesystem
mount_mapping: C:\Work\example -> /workspace
target_path: /workspace/data.csv
```

Nếu không có `mount_mapping` hay cơ chế chia sẻ tương đương, **không có phép đổi chuỗi nào bảo đảm target đọc được file**.

Với file không được mount nhưng cần thiết trên server, chọn cơ chế copy/upload (SFTP/SCP/rsync/API) được cấp quyền. Với process cùng máy nhưng khác namespace, có thể dùng path adapter và mount mapping rõ. Với storage object như S3, dùng URI/object key theo contract thay vì giả là POSIX filesystem path.

## 14. Một hàm `replace` không phải bộ chuyển path phổ quát

Ý tưởng sai:

```text
windows_path.replace("\\", "/")
=> "C:/Work/example/data.csv"
```

Kết quả có thể là cú pháp path được **một số** chương trình Windows chấp nhận, nhưng **không phải** path trong WSL, container hay Linux server. Ngược lại:

```text
/mnt/c/Work/example/data.csv
=> C:\Work\example\data.csv
```

chỉ đúng nếu WSL đã mount drive C ở `/mnt/c`, filesystem correspondence tồn tại và file có thể truy cập ở Windows process.

Một conversion function đúng phải biết **distro/mounts, target OS, shared volume, quyền và path type**. Nếu không biết, nên trả lỗi “mapping chưa được định nghĩa” thay vì đoán.

## 15. WSL có filesystem Linux riêng và khả năng truy cập Windows drive

**Windows Subsystem for Linux (WSL)** cung cấp một môi trường Linux trên Windows, nhưng không phải mọi path Windows đều có bản sao Linux tương ứng.

Hai nhóm path thường gặp:

- File thuộc **Windows drive** được WSL truy cập qua DrvFs mount khi cấu hình hỗ trợ, mặc định phổ biến `/mnt/c` cho ổ C.
- File thuộc **filesystem Linux của một WSL distro** có thể nằm tại `/home/mai`, **không tự có** đường dẫn `C:\home\mai` tương ứng.

Một WSL distro có thể thay đổi cấu hình automount/mount root. Vì vậy `/mnt/c` là một ví dụ phổ biến, **không phải hằng số của mọi installation**.

## 16. Windows path sang WSL path bằng `wslpath`

Trong nhiều WSL distributions có tiện ích `wslpath`, có thể chuyển đường dẫn giữa cách viết Windows và WSL:

```bash
# Ví dụ chạy TRONG WSL, chỉ chuyển chuỗi, không ghi file:
wslpath -u 'C:\Users\Mai\Projects\reporting\data.csv'
```

Trong cấu hình WSL thông dụng, kết quả có thể như:

```text
/mnt/c/Users/Mai/Projects/reporting/data.csv
```

Lựa chọn `-u` chỉ output dạng Unix. **Không suy** file chắc tồn tại hoặc readable sau khi chuyển: kiểm tra riêng bằng `test -f` và quyền trên chính WSL process nếu muốn truy cập.

Bọc đường dẫn Windows bằng single quotes trong Bash để giữ các dấu `\` literal. Đường dẫn có ký tự đặc biệt/Unicode cần kiểm thử theo locale/encoding của môi trường.

## 17. WSL path sang Windows path bằng `wslpath -w`

Ví dụ khi đang ở WSL:

```bash
# Chuyển path trong WSL sang dạng Windows, nếu hỗ trợ:
wslpath -w '/mnt/c/Users/Mai/Projects/reporting/data.csv'
```

Đối với file dưới DrvFs C drive với cấu hình thông dụng, kết quả có thể là:

```text
C:\Users\Mai\Projects\reporting\data.csv
```

Với path nằm trong filesystem Linux của distro, `wslpath -w` có thể biểu diễn theo Windows UNC view của WSL hoặc phụ thuộc implementation. **Đừng tự gán mọi path Linux thành C drive**.

Lựa chọn `-m` của `wslpath` thường yêu cầu dạng Windows-style với forward slashes (mixed style), không là phép chuyển tới máy remote. Đọc help của phiên bản WSL được triển khai nếu cần option/format chính xác.

## 18. Truy cập file Linux WSL từ Windows qua UNC của WSL

Windows Explorer và một số chương trình Windows có thể truy cập filesystem của WSL distro qua những dạng UNC được hỗ trợ như:

```text
\\wsl.localhost\Ubuntu\home\mai\project\README.md
```

`Ubuntu` ở đây là **tên distro minh họa**; phải dùng tên thực mà WSL instance cung cấp. Một số thiết lập/phiên bản còn dùng cú pháp `\\wsl$\...`.

Không coi dạng UNC này là network share SMB thông thường hay tự xây nó từ path Linux chưa xác minh. Nó cần Windows/WSL integration phù hợp, distro đúng, quyền truy cập và lifecycle hoạt động.

**Đừng sửa trực tiếp files Linux trong backing store bằng đường dẫn ổ đĩa Windows nội bộ** nằm trong các thư mục hệ thống của WSL; hãy dùng cách truy cập do WSL hỗ trợ hoặc thao tác trong distro để tránh hỏng metadata.

## 19. `wslpath` và `wsl.exe` không cùng vai trò

- `wslpath` là tiện ích chuyển cách biểu diễn một path giữa Windows và môi trường WSL theo mapping hiện hành.
- `wsl.exe` là lệnh ở phía Windows để gọi WSL, chọn distribution hoặc chạy Linux command.
- `pwd` trong Bash/WSL cho biết working directory của process Linux.
- `Get-Location` trong PowerShell Windows cho location của **PowerShell Windows**, không tự là cwd của Linux process vừa được gọi.

Khi gọi `wsl.exe` từ PowerShell/CMD, có **hai lớp parser và hai kiểu path**. Chỉ chuyển path sau khi biết đường dẫn thuộc máy nào và interpreter nào sẽ sử dụng nó.

`wslpath` không phải công cụ đổi path trên một máy Linux bất kỳ; chỉ sử dụng khi có WSL và mapping hợp lệ.

## 20. `WSLENV` hỗ trợ một số quy tắc truyền biến qua ranh giới Windows–WSL

WSL có cơ chế `WSLENV` để khai báo những environment variables được chia sẻ giữa Windows và WSL và tùy chọn cách chúng được xử lý. Một số flags có thể yêu cầu **path translation** hoặc xử lý biến chứa danh sách paths.

Tuy nhiên, cần phân biệt:

- Cơ chế này liên quan **environment variables** khi qua WSL interop, không tự rewrite mọi path trong argv hay file config.
- Biến ở Windows dùng `;` làm separator danh sách path phổ biến, phía Unix thường dùng `:`.
- Các flags và chiều chuyển phụ thuộc syntax `WSLENV` và cơ chế WSL tương ứng.
- Truyền secret hoặc toàn bộ `PATH` qua ranh giới chưa được duyệt có thể gây rủi ro.

**Không tự ghép một giá trị `WSLENV` theo suy đoán rồi dùng trên service quan trọng**. Đọc tài liệu cho phiên bản WSL cần triển khai, và kiểm tra từ cả bên Windows lẫn process WSL đích.

## 21. WSL interop: gọi chương trình Windows từ Bash không đổi grammar của tool đích

Trong WSL có interop được bật, shell Linux có thể gọi executable Windows như `notepad.exe` hoặc `cmd.exe`. Nhưng:

1. Bash vẫn parse command line theo cú pháp Bash trước.
2. Windows executable có quy tắc arguments và path riêng.
3. Path WSL `/mnt/c/...` chưa chắc được mọi executable Windows tự hiểu.
4. Cần chuyển path sang Windows form khi tool yêu cầu.
5. Việc chuyển PATH/encoding/environment có thể xảy ra ở các lớp interop khác.

Ví dụ logic, **không tự mở ứng dụng trong bài học**:

```bash
# Cấu trúc minh họa khi WSL interop và executable đều có:
# windows_file="$(wslpath -w '/mnt/c/Users/Mai/README.txt')"
# notepad.exe "$windows_file"
```

Quote `"$windows_file"` để giữ một argument. Không gọi `eval` chỉ để “giữ dấu gạch chéo”; nó có thể biến path chưa tin cậy thành code.

## 22. Git Bash, MSYS2 và Cygwin có mô hình path riêng

Trên Windows, Bash-like environments có các lớp emulation/translation khác nhau:

| Môi trường | Dạng path thường gặp | Cần nhớ |
|---|---|---|
| **Git Bash** (Git for Windows) | `/c/Users/Mai/project` | Thường dựa trên MSYS environment của Git for Windows |
| **MSYS2 shell** | `/c/Users/Mai/project` | Mount layout và automatic argument conversion có thể ảnh hưởng native apps |
| **Cygwin** | `/cygdrive/c/Users/Mai/project` (thường) | Runtime emulation và mount prefix có thể được cấu hình |
| **WSL Bash** | `/mnt/c/Users/Mai/project` (thường) | Linux distro và WSL DrvFs mapping |
| **PowerShell Windows** | `C:\Users\Mai\project` | Windows path semantics và providers |

**Không coi `/c/...`, `/cygdrive/c/...` và `/mnt/c/...` là ba aliases chắc chắn hoạt động trong mọi shell.** Chúng thuộc các runtimes khác nhau và có cấu hình mount riêng.

## 23. `cygpath` cho môi trường hỗ trợ

Trong Cygwin, MSYS2 hoặc Git Bash có `cygpath`, công cụ này có thể chuyển giữa Unix-style path của runtime và Windows-style path:

```bash
# Chỉ minh họa khi cygpath thực sự có trong shell:
# cygpath -w '/c/Users/Mai/Projects/reporting'
# cygpath -u 'C:\Users\Mai\Projects\reporting'
```

`-w` và `-u` là các cách chuyển phổ biến nhưng **chi tiết path mount** phụ thuộc runtime; `cygpath` không tự làm path tồn tại trên Linux container hoặc SSH server.

Khi viết script cho nhiều nền tảng, nên **phát hiện runtime rồi chọn adapter đúng**, thay vì thử `cygpath` trên WSL hoặc `wslpath` trên Cygwin một cách mù quáng.

## 24. Git Bash/MSYS2 có thể tự chuyển argument path khi gọi Windows executable

Một số MSYS-based environments có cơ chế chuyển Unix-style path arguments thành Windows paths khi gọi native Windows programs. Điều này tiện khi dùng `/c/Users/...` nhưng cũng có thể gây lỗi:

- Một argument **dạng path nhưng thực ra là dữ liệu** bị rewrite ngoài ý muốn.
- Một option có slash hoặc colon bị diễn giải nhầm thành path.
- Cùng command hoạt động khác khi gọi executable MSYS so với native Windows executable.
- Một giá trị `PATH`/path list có thể được chuyển theo quy tắc đặc thù.
- Quoting đúng chỉ giữ ranh giới argument, **không tự tắt conversion layer**.

Một số phiên bản Git Bash/MSYS2 có tùy chọn environment để hạn chế argument conversion (ví dụ `MSYS_NO_PATHCONV` trong những thiết lập Git for Windows, `MSYS2_ARG_CONV_EXCL` trong những MSYS2 environments). **Không mặc định chúng có cùng semantics hoặc luôn được hỗ trợ**; dùng tài liệu chính runtime/version và test argv quan sát trước khi điều chỉnh.

## 25. “Đường dẫn Unix” trong Git Bash không phải Unix filesystem trên server

Ví dụ từ Git Bash:

```text
/c/Users/Mai/reports/q1.csv
```

Trên Git Bash máy Windows, có thể ánh xạ đến:

```text
C:\Users\Mai\reports\q1.csv
```

Nhưng gửi chuỗi `/c/Users/...` qua SSH tới Linux server không tự mở file Windows ấy. Trên remote Linux, đó chỉ là absolute POSIX path trong filesystem **của server** (thường không có).

Cần quyết định: bạn muốn **đọc file local và stream qua SSH**, **copy file tới remote**, hay **cho remote truy cập shared filesystem**? Mỗi lựa chọn có giao thức và quyền khác nhau.

## 26. Danh sách `PATH` không thể đổi separator mà bỏ qua nội dung

Trên Unix, process environment `PATH` thường có dạng:

```text
/usr/local/bin:/usr/bin:/bin
```

Trên Windows:

```text
C:\Tools;C:\Windows\System32
```

Một thuật toán chia Windows PATH theo dấu `:` sẽ cắt nhầm ký tự sau drive letter; thay toàn bộ `:` thành `;` cũng không đổi `/usr/bin` thành Windows executable directory.

Không tự gửi PATH local sang remote hoặc container: môi trường đích cần **được cung cấp PATH của chính nó**, theo image/toolchain, trừ khi có hợp đồng mapping cụ thể.

## 27. Docker: host path và container path là hai tên độc lập

Một bind mount có mapping như:

```text
Host Windows: C:\Work\example\data
Container:    /workspace/data
```

Process trong Linux container đọc:

```text
/workspace/data/input.csv
```

chứ không đọc `C:\Work\example\data\input.csv` chỉ vì Docker đang chạy trên Windows. Người tạo container/mount config quyết định source và destination.

Ngược lại, một process trên host Windows **không tự** dùng `/workspace/data` làm path của mình, trừ khi có một mount/adapter cụ thể.

## 28. Docker Desktop không biến Windows path thành Linux path của mọi engine

Docker Desktop trên Windows có thể tạo cơ chế chia sẻ files Windows với Linux container engine thông qua lớp tích hợp/virtualization. Tuy nhiên:

- Docker engine có thể chạy ở **host khác** (remote Docker context).
- Client CLI đang ở Windows không có nghĩa daemon sẽ mount chính filesystem Windows của client.
- Một local bind source chỉ có nghĩa với filesystem namespace mà **daemon** có quyền truy cập theo engine/integration.
- Path và permissions trong container vẫn theo OS/user của container và mount semantics.
- Tool Windows, WSL Docker CLI và Docker Desktop có thể có cách chuẩn hóa source path khác nhau.

Không coi một câu lệnh mount hoạt động trên Docker Desktop là syntax portable sang một Linux server chạy Docker Engine độc lập.

## 29. Docker `--mount` và `-v` có cách parse khác nhau

Khi tạo bind mount, Docker CLI thường có các forms như:

```text
--mount type=bind,source=<host-path>,target=/workspace/data
-v <host-path>:/workspace/data
```

Trên Windows, drive letter `C:` có thể xung đột nếu bạn tự split `-v` theo `:`, đặc biệt khi có thêm mode suffix. Cú pháp chính xác còn tùy Docker CLI, OS host, engine context và shell.

**Không viết một parser riêng bằng `split(':')` cho mọi volume specification.** Dùng format có tên fields (`--mount`) hoặc API/config của Docker được tài liệu hóa, sau đó kiểm tra mapping thật bằng inspect/log hợp lệ.

Quoting giúp CLI nhận một argument, nhưng không làm daemon hiểu source path nếu source không được share/mount.

## 30. Docker Compose: relative bind source được giải theo context Compose

Trong Compose, một source path tương đối như `./data` thường được giải theo quy tắc **project directory/Compose file location**, chịu ảnh hưởng cách chọn files và `--project-directory`. Không phải mọi cách gọi `docker compose` đều lấy cwd hiện tại làm root ngầm duy nhất.

```yaml
# Trích đoạn minh họa của Compose, không phải file deploy hoàn chỉnh:
services:
  worker:
    image: example/worker:pinned
    working_dir: /workspace
    volumes:
      - type: bind
        source: ./data
        target: /workspace/data
```

Nếu `./data` không tồn tại hoặc mapping khác giữa môi trường, container có thể nhận directory rỗng, mount lỗi hoặc đọc file khác, tùy short/long syntax và engine behavior.

Trong CI, cần biết Compose file nào đang được dùng, project directory, Docker context và policy create-host-path. **Không tự tạo directory/volume trên host production chỉ để hết lỗi “file missing”.**

## 31. Bind mount, named volume và file trong image là ba loại nơi lưu

| Loại | Nguồn dữ liệu | Tác động khi container bị thay |
|---|---|---|
| **Bind mount** | Directory/file trong namespace của host/daemon | Dữ liệu nguồn vẫn ở host; quyền và mount mapping cần kiểm tra |
| **Named volume** | Vùng Docker/volume driver quản lý | Có lifecycle riêng; không suy ra host path từ tên volume |
| **Image layer** | Nội dung được build/copy vào image | Không phải thư mục ghi dữ liệu bền của process |
| **Container writable layer** | Nội dung được ghi trong instance | Có thể mất khi container bị xóa/thay |
| **Tmpfs mount** | Bộ nhớ/ephemeral storage theo config | Không phải nơi lưu persistent artifacts |

Tên volume `report-data` không phải là filesystem path. Một ứng dụng trong container có thể mở `/var/lib/app/state.db` bất kể vùng đó là bind mount, named volume hay writable layer; **chỉ inspect/deployment config** mới cho biết nguồn thật.

Không chuyển `C:\...` sang `/var/lib/docker/volumes/...` theo phỏng đoán, vì volume path và storage driver/remote daemon không có mapping portable kiểu đó.

## 32. Kubernetes: container path và PVC không tự hiển thị trên laptop

Một Kubernetes Pod có thể mount một PersistentVolumeClaim vào `/var/lib/app`:

```yaml
# Trích đoạn container/pod volume minh họa, không phải manifest deploy:
containers:
  - name: worker
    image: example/worker:pinned
    volumeMounts:
      - name: data
        mountPath: /var/lib/app
volumes:
  - name: data
    persistentVolumeClaim:
      claimName: example-data
```

**`mountPath` là vị trí mà process trong container thấy**, không phải đường dẫn trên máy dùng `kubectl` và cũng không tự mô tả backend storage path của PVC.

`kubectl cp` có thể hỗ trợ sao chép files khi container đáp ứng điều kiện công cụ/permissions phù hợp; `kubectl exec` chạy command trong một namespace process khác. Cả hai không làm local path tự tồn tại ở pod. Khi xử lý secrets hoặc production data, cần tuân chính sách và kiểm chứng owner, target namespace, pod và container trước khi truyền file.

## 33. Remote SSH: local và remote có filesystem khác nhau

Một câu lệnh dạng:

```text
ssh user@example-host "cat /srv/reporting/input.csv"
```

(nội dung chỉ minh họa, không yêu cầu thực thi) khiến chương trình `cat` chạy **ở remote host** và mở `/srv/reporting/input.csv` trên **filesystem remote**. Nó không đọc `/srv/reporting/input.csv` của máy local chỉ vì hai chuỗi giống nhau.

Nếu cần gửi file từ laptop để chương trình remote xử lý, các mô hình hợp lệ có thể là:

1. Copy file được phép sang remote rồi dùng **remote destination path**.
2. Stream file local qua stdin của remote process nếu tool hỗ trợ.
3. Dùng shared filesystem/storage đã mount ở remote.
4. Gọi remote API/object storage thay vì truyền raw filesystem path.

Không có giải pháp chung bằng cách chạy `realpath` trên máy local rồi gửi kết quả qua SSH.

## 34. Quoting qua SSH có ít nhất hai lớp diễn giải

Khi gọi `ssh` từ Bash hoặc PowerShell:

```text
local shell → ssh client arguments → remote command interpretation
           → remote executable argv → remote filesystem
```

Lỗi phổ biến: dấu quote được shell **local** dùng để nhóm chuỗi đã bị loại bỏ trước khi remote shell nhận. Remote side có thể lại parse whitespace, wildcard, `$HOME` hoặc dấu nháy theo shell của nó.

Đừng lấy path remote từ người dùng rồi ghép:

```bash
# MẪU KHÔNG AN TOÀN — KHÔNG CHẠY:
# ssh "$host" "cat $remote_path"
```

Nếu `remote_path` chứa space, metacharacters hoặc text do bên khác kiểm soát, một vòng parse remote có thể làm sai ranh giới arguments hoặc gây command injection.

**Giải pháp thiết kế**: ưu tiên SFTP/subsystem hay remote API có giao thức path riêng; nếu bắt buộc chạy shell remote, dùng một protocol truyền dữ liệu/arguments được thiết kế và escape theo **đúng remote shell**, không tự ghép chuỗi “trông đã được quote”.

## 35. `$HOME` local và `$HOME` remote là hai biến khác nhau

Xét cấu trúc Bash:

```bash
# Minh họa cú pháp, KHÔNG kết nối:
# ssh example-host 'printf "remote HOME=%s\n" "$HOME"'
```

Single quotes bên **local Bash** giữ `$HOME` nguyên dạng trong chuỗi command để shell remote (nếu được dùng) có thể mở rộng `$HOME` của **remote process**. Ngược lại, nếu dùng double quotes bên local, `$HOME` có thể đã được local shell mở rộng trước khi SSH gửi chuỗi đi.

**Không dùng cách này làm giao thức truyền path chưa tin cậy.** Đây chỉ là ví dụ minh họa hai giai đoạn expansion của một shell command cố định và đã kiểm soát.

Trên remote Windows dùng OpenSSH Server, shell mặc định có thể là PowerShell hoặc CMD theo cấu hình. Không áp dụng cú pháp Bash `$HOME` khi chưa biết remote command interpreter.

## 36. Chạy lệnh remote không tự chuyển cwd sang nơi chứa file

Nếu một script local chạy:

```text
local cwd:  C:\Work\reporting
remote cwd: /home/deploy
remote executable: /usr/bin/python3
remote script: /opt/reporting/run.py
```

thì `python3 run.py` ở remote có thể tìm `/home/deploy/run.py` chứ không phải `/opt/reporting/run.py`.

Nếu tool remote cần cwd cụ thể, cấu hình **trên remote side** bằng launcher hoặc một command đã review, ví dụ kết hợp `cd /opt/reporting` với executable path tin cậy. Đừng nghĩ rằng chỉ đổi local cwd sẽ đổi remote cwd.

Tương tự, `PATH`, `HOME`, locale và `XDG_CONFIG_HOME` của remote process đến từ remote launcher/session/policy, không phải tự động sao chép từ local terminal.

## 37. `scp` có cú pháp local/remote riêng, không phải path conversion phổ quát

Cú pháp khái niệm:

```text
scp LOCAL_FILE user@host:REMOTE_PATH
scp user@host:REMOTE_FILE LOCAL_DESTINATION
```

Một dấu `:` có thể giúp `scp` phân biệt remote spec với local path; điều này dễ gây nhầm khi path chứa colon hoặc Windows drive syntax.

Những yếu tố thay đổi theo OpenSSH version và mode:

- Một số bản `scp` mới dùng giao thức SFTP mặc định, các bản cũ có legacy SCP semantics.
- Remote path expansion/quoting có thể khác giữa các protocol modes.
- Path chứa spaces, dấu `*`, leading dash, colon hoặc Unicode phải được thử với client/protocol thực.
- Một path remote đích không có nghĩa parent directory sẽ tự tồn tại.
- Copy thành công còn phụ thuộc authentication và quyền ghi vào destination.

**Không tự xây câu lệnh `scp` bằng cách nối user input vào một raw command string**; ưu tiên API/SFTP library có tham số path rõ và validate local/remote endpoint.

## 38. SFTP xử lý path theo remote filesystem và subsystem

SFTP cung cấp các operations như list, stat, open, read, write, rename trên **remote filesystem** thông qua subsystem/server. Một client dùng path `/home/mai/file.csv` để nói tới file phía server mà **SFTP server** quản lý, không phải `/home/mai` của laptop.

Ưu điểm khi cần gửi **remote filenames** là API SFTP có thể giảm phụ thuộc vào shell quoting của một command line lồng qua SSH. Tuy vậy:

- Remote path syntax/normalization theo server implementation.
- Một server có thể chroot người dùng: `/` của SFTP account không phải root OS ngoài chroot.
- Quyền đọc/ghi và symlink policies vẫn áp dụng.
- Một upload không đồng nghĩa dữ liệu đã được publish/commit atomically cho mọi ứng dụng.

Khi cần automation bảo mật, nên dùng **SFTP API/library có param riêng** và error/status checking thay vì ghép path vào interactive shell commands.

## 39. `rsync` phân biệt trailing slash và remote endpoint

Cú pháp truyền thống trên Unix:

```text
rsync -a source_dir/ user@host:/srv/backups/source/
rsync -a source_dir  user@host:/srv/backups/
```

**Dấu `/` ở cuối source directory có ý nghĩa riêng theo `rsync`**: thường phân biệt copy contents của directory với copy chính directory vào destination. Đây là **quy tắc của công cụ**, không phải khác biệt POSIX path syntax thuần túy.

`rsync` cũng phân biệt remote-shell destination, daemon/module syntax, absolute/relative paths và options. Không chạy các ví dụ này trong bài: backup vào remote thật cần authorization và có thể ghi đè nhiều file.

Không tự chuyển destination `C:\Backup` bằng thay separator rồi nhét vào remote spec của `rsync`; hãy chọn transport/remote OS và path grammar đúng.

## 40. Lưu bản sao local và remote phải có quy trình xác nhận

Sao chép dữ liệu qua một ranh giới gồm nhiều trạng thái:

```mermaid
flowchart TD
    A["File local đã xác nhận"] --> B["Chọn transport và remote destination"]
    B --> C["Copy/stream qua kênh được ủy quyền"]
    C --> D["Remote kiểm tra file tồn tại/quyền"]
    D --> E["Validate size/checksum/schema"]
    E --> F{"Đã đạt?"}
    F -->|"Không"| G["Báo lỗi và dọn staging có kiểm soát"]
    F -->|"Có"| H["Publish/rename theo semantics storage"]
```

Đổi một path string là **không có bước copy trong flow trên**. Chỉ khi remote process và local process cùng truy cập một shared filesystem có mapping đã được cấu hình thì mới có thể không cần transfer.

Với dữ liệu quan trọng, cần retention, checksum, collision handling và idempotency nếu retry; tránh kết luận “remote đã có file” chỉ từ việc local `stat` thành công.

## 41. Windows network shares và drive letters trong remote sessions

Một tài khoản Windows có thể dùng mapped drive `Z:` trỏ tới SMB share ở desktop session. Nhưng trong Windows Service hoặc Task Scheduler chạy theo account/logon session khác:

- Drive `Z:` có thể không tồn tại.
- Network authentication/ticket có thể khác.
- Một UNC path `\\server\share\...` cũng cần account có quyền phù hợp.
- Một process chạy elevated có thể không thấy mapping đã được tạo ở token/session khác.

Đừng cố sửa bằng `net use` với password hardcode trong script. Chọn UNC hoặc network API theo mô hình xác thực chính thức, và khai báo destination path/permissions cho **identity thực của job**.

## 42. PowerShell location có thể là một provider path, không phải filesystem path

PowerShell hỗ trợ nhiều providers, ví dụ:

```powershell
Get-Location
Get-PSDrive | Select-Object Name, Provider
```

Một location có thể thuộc registry hoặc provider khác, không phải thư mục filesystem mà native executable có thể `chdir` tới.

Khi cần path thật đưa cho executable:

1. Xác minh path thuộc **FileSystem provider**.
2. Dùng `Resolve-Path -LiteralPath` và `ProviderPath` khi path đã tồn tại.
3. Với path chưa tồn tại, dùng path API phù hợp để giải path dự kiến.
4. Không biến một registry provider path thành POSIX pathname bằng thay separator.
5. Kiểm tra platform của **native executable**, không chỉ platform của PowerShell.

`Join-Path` hữu ích để ghép paths theo provider, nhưng không map một local directory vào container/remote server.

## 43. PowerShell `$PSScriptRoot` khác remote cwd

Trong PowerShell file script:

```powershell
Write-Output "Script directory: $PSScriptRoot"
Write-Output "Caller location: $(Get-Location)"
Write-Output "Home: $HOME"
```

Các giá trị trên thuộc **process PowerShell đang thực thi**. Nếu PowerShell dùng `ssh` để gọi script khác, `$PSScriptRoot` của local script không tự trở thành script directory hoặc cwd ở remote host.

`$PSScriptRoot` còn có thể rỗng tại interactive prompt; đường dẫn dự án nên được cung cấp explicit khi automation đòi một workspace ổn định.

## 44. Python `pathlib` phân biệt cú pháp Windows và POSIX ở mức chuỗi

`PureWindowsPath` và `PurePosixPath` có thể parse **cú pháp** path mà không cần file thật:

```python
from pathlib import PureWindowsPath, PurePosixPath

win = PureWindowsPath(r"C:\Work Area\Project\data.csv")
posix = PurePosixPath("/workspace/data.csv")

print("Windows drive:", win.drive)
print("Windows filename:", win.name)
print("POSIX filename:", posix.name)
print("Windows parent:", win.parent)
```

`PureWindowsPath` là công cụ để **phân tích, ghép hoặc chuẩn hóa dạng path Windows** ngay cả trên Linux; nó **không tự mount drive C**. `Path` thông thường thì dùng filesystem flavour của OS đang chạy, không phù hợp nếu bạn muốn diễn giải raw Windows path như local POSIX file.

**Không lấy `str(PureWindowsPath(...))` rồi giả nó là path valid trong Linux container.** Để chuyển giữa host/container/remote namespaces cần mapping được định nghĩa riêng.

## 45. Python `os.path` và `pathlib.Path` không tự hiểu mọi path trên mọi OS

Ví dụ code Python chạy trên Linux:

```python
from pathlib import Path
from pathlib import PureWindowsPath

raw_windows = r"C:\Users\Mai\report.csv"
local = Path(raw_windows)
windows_syntax = PureWindowsPath(raw_windows)

print("Local Path representation:", local)
print("Windows drive:", windows_syntax.drive)
```

Trên Linux, `Path(raw_windows)` **không** tự đọc được file ở ổ C Windows; chuỗi chứa `\` thường được coi là ký tự tên file theo POSIX semantics. Đó là điểm khác biệt giữa **phân tích path string** và **truy cập tài nguyên**.

Khi ứng dụng Python chạy cả Windows và Linux, truyền host path vào API đúng OS hoặc cung cấp adapter rõ giữa namespaces; đừng “normalize” rồi dùng `exists()` ở namespace sai.

## 46. Node.js `path.win32` và `path.posix` là bộ phân tích cú pháp

Trong Node.js, module `node:path` cung cấp hai bộ xử lý:

```javascript
const path = require("node:path");

const windowsInput = "C:\\Work Area\\project\\data.csv";
const linuxInput = "/workspace/data.csv";

console.log(path.win32.basename(windowsInput)); // data.csv
console.log(path.posix.basename(linuxInput));    // data.csv
console.log(path.win32.dirname(windowsInput));
```

`path.win32`/`path.posix` cho phép xử lý cú pháp của từng flavour dù host khác, nhưng **không tự tạo bind mount, sửa drive mapping hoặc chép file**.

Đối với filesystem thực của process hiện tại, Node APIs như `fs.stat` vẫn làm việc trong namespace OS/runtime hiện tại. Một filename giống nhau không làm hai filesystem tự đồng bộ.

## 47. Go `path` và `path/filepath` có hai mục đích khác nhau

Trong Go:

- Package `path` xử lý slash-separated paths, phù hợp một số path trong URL và format không theo OS.
- Package `path/filepath` xử lý filesystem path **theo OS đang biên dịch/chạy**, với các quy tắc separator và volume.
- `filepath.FromSlash` và `filepath.ToSlash` chuyển dấu phân cách path theo OS, **không map host volume hay remote filesystem**.

```go
package main

import (
    "fmt"
    "path"
    "path/filepath"
)

func main() {
    fmt.Println(path.Join("api", "v1", "reports"))
    fmt.Println(filepath.Join("workspace", "data.csv"))
    fmt.Println(filepath.FromSlash("workspace/data.csv"))
}
```

Kết quả separator của `filepath` có thể khác trên Windows và Unix. Đừng dùng `filepath.Join` để tạo một URL hoặc remote POSIX path khi app đang chạy trên Windows: nó có thể sinh `\` theo host semantics.

Để thao tác với đường dẫn **remote Linux** trong một ứng dụng Go chạy trên Windows, dùng một path grammar phù hợp remote protocol hoặc thư viện API remote; không tự lấy `filepath` của host làm remote path.

## 48. Java/.NET `Path` cũng thuộc OS của process hiện tại

Các API filesystem như `java.nio.file.Path`, `Paths.get`, `System.IO.Path.Combine` hoặc `Path.GetFullPath` thường làm việc theo filesystem provider và nền tảng của **process hiện tại**.

Ví dụ một chương trình .NET Windows:

```csharp
using System;
using System.IO;

string localPath = Path.Combine(@"C:\Work Area", "reports", "data.csv");
Console.WriteLine(localPath);
```

Đoạn code chỉ ghép một path trong ngữ cảnh Windows. Đưa string ấy vào Linux container **không làm nó thành Linux filesystem path**. Tương tự, Java `Path.of("C:\\Work\\...")` chạy trên Linux không tự tìm ổ C.

Với runtime chạy đa hệ, code nên phân biệt ba lớp: **parse theo grammar nguồn**, **map namespace** nếu được cấu hình, rồi **truy cập theo API đích**.

## 49. `file://` URI và filesystem path không thay thế lẫn nhau

Ví dụ:

```text
Windows path: C:\Work Area\report.csv
URI form:     file:///C:/Work%20Area/report.csv

POSIX path:   /home/mai/report.csv
URI form:     file:///home/mai/report.csv
```

`file://` là một **URI scheme**; dấu cách được percent-encode thành `%20` theo cú pháp URI. Một ứng dụng có thể hỗ trợ URI nhưng không hỗ trợ raw filesystem path, hoặc ngược lại.

Một URI còn có authority, query/fragment semantics tùy scheme; Windows UNC có ánh xạ URI khác file local drive. **Không tự chuyển bằng `"file://" + path.replace(...)`** rồi giả kết quả luôn hợp lệ.

Trong Python, `Path.as_uri()` chỉ có ý nghĩa cho path tuyệt đối và dựa trên hệ hiện tại. Dùng URI library đúng scheme để encode/decode; tránh double-encoding `%` hoặc nhầm `+` với space.

## 50. Path của HTTP/S3/object storage không phải local file

Đối chiếu:

```text
https://example.org/data/report.csv
s3://example-bucket/reports/report.csv
C:\Reports\report.csv
/mnt/data/report.csv
```

Hai URI đầu không là filesystem paths có thể truyền trực tiếp vào `open()`/`Get-Content` trong mọi runtime. Chúng cần HTTP client, object-storage SDK, mounted filesystem hoặc một adapter do chương trình hỗ trợ.

Một object key có thể chứa `/` như ký tự phân cấp logic, nhưng không nhất thiết có POSIX permissions, symlinks hoặc directory tồn tại theo filesystem truyền thống.

**Không dùng `os.path.join` hoặc `Path.Combine` của Windows để nối URL** khi bạn cần bảo toàn slash và URI escaping rules. Phân biệt URL path normalization với filesystem path normalization.

## 51. Quoting giữ đối số; conversion thay nội dung; chúng không tương đương

Ví dụ Bash:

```bash
local_path='/home/mai/My Reports/2026.csv'
printf 'One argument: <%s>\n' "$local_path"
```

Quote `"$local_path"` giữ dấu cách bên trong **một argument**. Nó **không biến `/home/mai/...` thành remote path** và không đảm bảo file tồn tại.

Ví dụ PowerShell:

```powershell
$windowsPath = 'C:\Work Area\My Reports\2026.csv'
Write-Output "Path string: $windowsPath"
```

Single quotes giữ backslashes literal trong PowerShell string. Nhưng khi truyền qua `cmd.exe /c`, một CLI legacy hoặc `ssh`, sẽ có thêm tầng parser; phải kiểm tra **argv/wire bytes phía đích** khi path chứa quote, space, wildcard hoặc newline.

Không lấy một đoạn text “đã escape cho Bash” rồi dùng nguyên như giá trị đã escape cho CMD/PowerShell.

## 52. `--` và `-LiteralPath` giải quyết hai rủi ro khác nhau

Tên file bắt đầu bằng `-` có thể bị nhiều Unix CLI diễn giải là option. Dấu `--` thường đánh dấu hết options của chương trình **nếu chương trình hỗ trợ**:

```bash
# Chỉ minh họa khi file đã tồn tại:
# cat -- '-leading-dash.txt'
```

Trong PowerShell, cmdlet có `-LiteralPath` sẽ xử lý path không mở rộng wildcard:

```powershell
# Chỉ minh họa:
# Get-Content -LiteralPath 'C:\Data\[final]\report.txt'
```

**Không đồng nhất hai cách trên với conversion path qua nền tảng**. `--` bảo vệ command-line option parsing; `-LiteralPath` điều khiển wildcard interpretation của cmdlet; mapping filesystem vẫn phải hợp lệ.

## 53. Path list và delimiter thuộc format, không phải path đơn

Ngoài `PATH`, một ứng dụng có thể nhận danh sách:

```text
Windows PATH list: C:\Tools;D:\Scripts;C:\Windows\System32
Unix PATH list:    /usr/local/bin:/usr/bin:/bin
CSV list:          "C:\Tools","D:\Scripts"
JSON list:         ["C:\\Tools","D:\\Scripts"]
```

**Không split path list bằng delimiter của nền tảng khác.** Windows drive letter chứa colon; JSON backslash phải escape; YAML/CSV có quoting semantics riêng. Một list có paths chứa delimiter hợp lệ cần format có cấu trúc, không tự ghép strings rồi split máy móc.

WSLENV hoặc các adapter có thể chuyển path list nếu được cấu hình, nhưng phải biết từng item có thực sự map được không. **Không chuyển toàn bộ PATH của client** sang remote Linux theo chuỗi, vì executable locations của remote độc lập.

## 54. Môi trường, cwd và user trong remote process đều là đầu vào riêng

Khi remote command chạy qua SSH, container or CI, hãy phân biệt:

| Thành phần | Ví dụ bên local | Ví dụ bên đích |
|---|---|---|
| Identity | Windows developer | Linux service account |
| Cwd | `C:\Work\project` | `/opt/service` |
| Home | `C:\Users\Mai` | `/home/service` |
| PATH | `C:\Tools;...` | `/usr/local/bin:/usr/bin` |
| Config | `C:\Work\job.json` | `/etc/service/job.json` |
| Input | `C:\Work\data.csv` | `/workspace/data.csv` sau transfer/mount |
| Output | `C:\Work\report.csv` | `/var/lib/service/report.csv` |
| Shell | PowerShell hoặc CMD | Bash, `sh` hoặc không dùng shell |

Không dùng `HOME`, `PWD`, `USER` hoặc `SHELL` bên client để kết luận môi trường đích. Những biến ấy còn có thể được launcher thay hoặc làm giả về mặt text; quyền thực do OS process identity/ACL quyết định.

## 55. Chuyển đổi phải xác minh ở phía process thực sự mở file

Một cách debug theo lớp:

1. Xác định **process đích**: Linux WSL, Windows native, container, remote SSH, pod hay local.
2. Xác định **path grammar đích** mà executable/API mong đợi.
3. Ghi lại path nguồn, mapping mount hoặc transfer.
4. Tại phía đích, kiểm tra cwd và path thực — chỉ trong phạm vi được phép.
5. Xác minh file/directory tồn tại và owner/permissions/mount mode.
6. Nếu tool dùng config relative path, xem nó resolve theo cwd hay theo file config.
7. Kiểm tra symlink/case/Unicode và loại dữ liệu (file, directory, socket, URI).
8. Chạy chức năng read-only nhỏ trước thao tác ghi/xóa.
9. Với production data, kiểm soát checksum/backup/rollback.

**Không dùng thành công của local `Test-Path` làm bằng chứng** remote `open()` sẽ thành công. Chỉ process remote biết namespace/permissions cuối cùng nó đang dùng.

## 56. Security boundary: `../`, absolute path và remote command injection

Một ứng dụng nhận path do client cung cấp có thể bị tấn công nếu:

- Nối `../` vào destination directory để thoát vùng cho phép.
- Chấp nhận một absolute path thay vì relative resource name.
- Theo symlink/reparse point ra ngoài directory được phép.
- Ghép remote path vào `ssh "cmd $path"` thành shell command text.
- Để path chưa tin cậy trở thành option của chương trình (leading `-`).
- Tự chuyển path mà không kiểm tra mount/owner rồi ghi vào vị trí đặc quyền.

Cơ chế phòng thủ tùy môi trường: validate input, allowlist tên hợp lệ, định nghĩa root directory thực, xử lý path resolution an toàn theo OS, dùng APIs mở file dựa trên directory handles khi cần chống race, và tách arguments bằng process API.

**Không coi `candidate.startsWith(root)` là sandbox**, vì `/safe2` bắt đầu bằng `/safe`, chưa kể symlinks/TOCTOU. Không dùng `eval` hoặc `Invoke-Expression` để “giải mã” user-supplied path.

## 57. Security boundary: chuyển path không tự chuyển quyền truy cập

Một file Windows có thể có NTFS ACL, trong khi process WSL/container có Linux UID/GID và mount metadata tương ứng. Trên SMB share lại có network credentials/session; remote SSH có server-side account và chroot; object storage có IAM/API policy.

Vì vậy:

- Chuyển `C:\...` sang `/mnt/c/...` chưa đủ nếu Windows file ACL từ chối truy cập.
- Bind mount `C:\Work` vào container chưa đảm bảo UID trong container có quyền ghi.
- Copy file qua SFTP có thể tạo owner/mode/ACL khác file nguồn.
- Chuyển UNC path sang mount Linux không tự mang Windows Kerberos/SMB session theo user.
- Dùng `sudo`/root để “chữa mọi lỗi path” có thể tạo file sai owner và vượt nguyên tắc least privilege.

**Hãy debug lần lượt path namespace → mount/transfer → identity/permission → application format**, không trộn các lỗi với nhau.

## 58. Phân biệt path cho log và path để truy cập thật

Một hệ thống quan sát có thể hiển thị:

```text
source_path=C:\Work\project\data.csv
container_path=/workspace/data.csv
remote_host=worker-01
remote_path=/srv/queue/data.csv
```

Đây là **ba referents** có thể cùng chứa một bản dữ liệu (sau mount/copy), không nhất thiết là ba tên cho cùng inode/file. Log cần nêu rõ **platform/namespace của từng path**, tránh chỉ dùng khóa `path=...` chung không rõ nguồn.

Không log secrets hoặc private paths ở mức độ không cần thiết. Nếu dữ liệu đi qua copy, ghi một checksum/content ID giúp chứng minh tính liên hệ đáng tin hơn việc tên file giống nhau.

## 59. Đường dẫn output và input có thể map theo hai chiều khác nhau

Ví dụ CI local build trên Windows, chạy converter trong Linux container:

```text
Input host:       C:\work\job\in.csv
Input container:  /workspace/in.csv
Output container: /workspace/out.csv
Output host:      C:\work\job\out.csv
```

Đây là mô hình hợp lệ **chỉ khi bind mount cùng host directory được cấu hình đúng và writable**. Nếu container ghi `/tmp/out.csv` không được mount, host sẽ không tự có `C:\work\job\out.csv`.

Một job cần khai báo **output path mapping** riêng, không chỉ biết input path được mount. Với artifact quan trọng, kiểm tra output ở cả container và host sau khi process hoàn thành theo contract.

## 60. Path resolution có thể thay đổi khi container/remote được tạo lại

Một path xuất hiện hôm nay có thể biến mất khi:

- Container bị thay và writable layer bị bỏ.
- WSL distro bị thay cấu hình automount hoặc được export/import.
- CI runner ephemeral bị thu hồi sau job.
- Remote host khác được chọn sau load balancing.
- NFS/SMB mount bị unmount hoặc không có quyền.
- Kubernetes Pod mới có PVC mount khác, file staging ở `emptyDir` cũ không còn.
- Username/distro name thay nhưng code hardcode đường dẫn theo tên cũ.

Vì vậy path mapping là **cấu hình triển khai có vòng đời**, không là biến đổi chuỗi vĩnh cửu. Tài liệu automation nên gắn path với platform/host/runtime và kiểm tra preflight mỗi invocation.

## 61. Thực hành A — phân biệt drive-absolute và drive-relative trong Python

Bài dùng `pathlib` thuần cú pháp, không mở file và chạy được cả trên Windows lẫn Linux/macOS:

```python
from pathlib import PureWindowsPath

samples = [
    r"C:\Work\report.csv",
    r"C:Work\report.csv",
    r"\Work\report.csv",
    r"\\server\share\report.csv",
]

for raw in samples:
    p = PureWindowsPath(raw)
    print(repr(raw), "drive=", repr(p.drive),
          "root=", repr(p.root), "absolute=", p.is_absolute())
```

**Quan sát:** `C:\Work\report.csv` thường được xem là fully absolute theo grammar Windows. `C:Work\report.csv` có drive nhưng thiếu root; `\Work\report.csv` có root nhưng thiếu drive; UNC `\\server\share\...` có drive/anchor kiểu share.

Câu hỏi: vì sao thay `\` bằng `/` trong `C:Work\report.csv` không biến nó thành `C:\Work\report.csv`? Vì thiếu root vẫn là **một thuộc tính của path**, không phải loại dấu phân cách.

## 62. Thực hành B — Bash quote một path có space mà không mở file

```bash
candidate='/mnt/c/Users/Mai/My Reports/2026.csv'
printf 'Path as one string: <%s>\n' "$candidate"
printf 'Text bytes (not file content): %s\n' "${#candidate}"
```

Mẫu chỉ in chuỗi, không truy cập `/mnt/c`. `"$candidate"` giữ path thành một đối số; không có phép chuyển path hoặc mở file.

Câu hỏi: nếu bạn gọi một executable Windows qua WSL, việc quote chuỗi path theo Bash đã đủ chưa? **Chưa** — còn cần path format mà executable Windows chấp nhận, interop/mapping và quyền truy cập thực.

## 63. Thực hành C — WSL `wslpath` khi tiện ích được hỗ trợ

Chỉ chạy trong **WSL Bash** có `wslpath`; nếu không có, nhánh thông báo thay vì thử giả lập:

```bash
if command -v wslpath >/dev/null 2>&1; then
  printf 'WSL-form candidate:\n'
  wslpath -u 'C:\Users\Mai\My Reports\report.csv'
else
  printf 'wslpath unavailable: not a WSL path conversion test\n'
fi
```

Bài chỉ chuyển **một chuỗi đường dẫn giả định**, không tạo, mở hay sửa file. Kết quả dạng `/mnt/c/...` là dự kiến phổ biến, không là cam kết trên distro dùng mount root khác.

Để dùng path thật, còn cần kiểm tra mount/layout và có quyền truy cập file theo WSL process; không suy từ việc `wslpath` đã trả về một chuỗi.

## 64. Thực hành D — `cygpath` trong MSYS2/Cygwin/Git Bash khi có

```bash
if command -v cygpath >/dev/null 2>&1; then
  printf 'Windows representation of current directory:\n'
  cygpath -w .
else
  printf 'cygpath unavailable in this shell\n'
fi
```

Chỉ tra một path, không ghi file. Giá trị trả về phụ thuộc shell runtime và current directory của chính máy, nên có thể không giống ví dụ `C:\Work\...`.

Nhiệm vụ: so kết quả với `pwd -P`. Vì sao khác cú pháp nhưng có thể chỉ cùng thư mục **trong runtime này**, trong khi `/c/...` được gửi sang SSH server khác lại không có mapping?

## 65. Thực hành E — PowerShell phân biệt path string, filesystem và provider

```powershell
Write-Output "Location: $(Get-Location)"
Write-Output "Home: $HOME"

$current = Get-Location
Write-Output "Provider: $($current.Provider.Name)"
Write-Output "Path: $($current.Path)"
```

Đây là bài quan sát, không sửa location. **Provider** cho biết `Get-Location` đang thuộc namespace nào; một path thuộc Registry provider không thể đưa nguyên làm cwd của native Linux process.

Với Windows file path thật, PowerShell có thể dùng `Test-Path -LiteralPath ...` để kiểm tra tồn tại trong **process Windows hiện tại**. Nhưng kết quả ấy không có nghĩa container/SSH remote đã có file.

## 66. Thực hành F — Python: parse Windows path không đồng nghĩa mở được nó

```python
import os
from pathlib import Path, PureWindowsPath

raw = r"C:\Users\Mai\report.csv"
syntactic = PureWindowsPath(raw)
host_path = Path(raw)

print("OS:", os.name)
print("Parsed Windows drive:", syntactic.drive)
print("Windows filename:", syntactic.name)
print("Host Path object:", host_path)
```

Không gọi `open()`/`unlink()`. Trên POSIX host, `Path(raw)` không biến `C:\Users\Mai\report.csv` thành filesystem path của Windows; `PureWindowsPath` chỉ phân tích grammar.

Bài học: hãy xây một **mapping được cấu hình** trước khi yêu cầu filesystem operation ở namespace đích.

## 67. Thực hành G — lập bảng host/container mount trên giấy

Cho cấu hình giả định:

```text
host_windows = C:\Work\example
container_target = /workspace

inside_host:
  C:\Work\example\input\data.csv
  C:\Work\example\output\report.csv
```

Nếu bind mount host root `C:\Work\example` tại `/workspace` trong container, điền:

1. Input trong container: `/workspace/input/data.csv`.
2. Output trong container: `/workspace/output/report.csv`.
3. Host tìm output ở `C:\Work\example\output\report.csv` **nếu container thật sự ghi vào mapped directory và có quyền**.
4. Nếu tool ghi output `/tmp/report.csv` trong container, có tự có file host ở `C:\Work\example\output` không? **Không**.

Bài không cần Docker. Nó nhấn mạnh mapping cả input **và** output, không chỉ một nửa workflow.

## 68. Thực hành H — local expansion và remote expansion trong một câu lệnh mẫu

Xét hai chuỗi Bash, **không chạy SSH trong lab**:

```bash
# A: local shell sẽ mở rộng $HOME trước khi tạo arguments.
# ssh example-host "printf '%s\n' '$HOME'"

# B: local Bash giữ $HOME cho remote shell (nếu là Bash/sh phù hợp).
# ssh example-host 'printf "%s\n" "$HOME"'
```

A chứa **double quotes ở tầng local**, B chứa **single quotes ở tầng local**. Bài hỏi: hai bên dự kiến in home của máy nào? A thường in **local HOME** dưới dạng chuỗi; B có thể in **remote HOME** khi remote shell parse command.

Đây là bài hiểu expansion layers, không là template an toàn cho path user-supplied. Khi remote shell không phải Unix `sh`/Bash, phải thiết kế lại cú pháp, không áp dụng nguyên vẹn.

## 69. Thực hành I — path và file URI khác nhau

Trong Python chạy ở bất kỳ OS hiện hành:

```python
from pathlib import Path

current = Path.cwd()
print("Filesystem path:", current)
print("File URI:", current.as_uri())
```

`as_uri()` yêu cầu path absolute (ở đây `cwd()` đã absolute) và chuyển **theo OS hiện tại**. Nếu cwd có dấu cách, URI có thể biểu diễn bằng `%20`.

**Không** lấy URI sinh trên Windows rồi xem nó như một Linux absolute path. Một ứng dụng nhận file URI cần parse URI; ứng dụng nhận filesystem path cần path theo OS/namespace đích.

## 70. Thực hành J — nhận diện mapping không xác định

Đặt câu hỏi cho bốn tình huống:

| Nguồn | Đích | Có thể suy path đích chỉ bằng đổi chuỗi không? |
|---|---|---|
| `C:\Work\a.csv` | WSL với C drive mount `/mnt/c` đã xác minh | Có thể chuyển qua `wslpath`, nhưng còn phải kiểm tra file |
| `C:\Work\a.csv` | Linux server không có shared mount | **Không**; phải transfer/mount/API |
| `/workspace/a.csv` trong container | Host Windows không biết mount config | **Không**; cần inspect mapping |
| `/home/mai/a.csv` trên Linux A | Linux B có cùng username | **Không**; cần xác minh shared storage/transfer |

Tự bổ sung một ví dụ: cùng là `/srv/data/x`, nhưng hai container khác nhau có volumes khác nhau. Vì sao path string giống hệt mà file content có thể khác? Vì **namespace/mount** chứ không phải ký tự path quyết định tài nguyên.

## 71. Tình huống 1 — Git Bash gọi Windows tool nhận sai đường dẫn

Một script Git Bash truyền `/c/Work/reports` hoặc một chuỗi dữ liệu trông giống path cho Windows executable, nhưng giá trị executable nhận khác dự định.

Các nguyên nhân có thể:

1. Local Bash đã expansion/word splitting do quote thiếu.
2. Lớp MSYS/Git Bash tự chuyển path-like argument sang dạng Windows.
3. Native Windows tool coi `/` là option prefix hoặc có parser path riêng.
4. Executable thật là bản MSYS thay vì bản Windows, semantics khác.
5. Process nhận đúng path nhưng cwd hoặc quyền truy cập sai.

Chẩn đoán: xác định shell, executable path/version, **argv thực mà process nhận**, runtime path conversion và filesystem ở đích. Nếu cần thay rule conversion, chỉ thay có chọn lọc theo đúng phiên bản/ứng dụng; không tắt toàn bộ chuyển path của shell tùy tiện.

## 72. Tình huống 2 — `wslpath` đúng nhưng file không tồn tại ở server Linux

Windows file `C:\Users\Mai\report.csv` được WSL chuyển thành `/mnt/c/Users/Mai/report.csv`. Gửi path ấy đến `ssh linux-server` thì remote báo `No such file`.

**Nguyên nhân:** `wslpath` chỉ map Windows ↔ WSL theo cấu hình của **máy local**, không tạo file trên remote server. `/mnt/c` phía remote là một directory hoàn toàn khác nếu có tồn tại.

Phương án theo đúng nhu cầu:

- SFTP/SCP transfer file qua kết nối được phép rồi dùng remote destination path.
- Stream local file vào stdin remote tool khi tool có protocol hỗ trợ.
- Dùng shared mount/storage được triển khai ở cả hai bên.
- Để remote đọc object storage qua API và identity đúng.

Không tạo `/mnt/c` trống bằng quyền root trên remote để “sửa lỗi” — việc ấy không chuyển dữ liệu qua mạng.

## 73. Tình huống 3 — Docker daemon ở host khác với Docker CLI

Trên laptop Windows, Docker CLI được cấu hình source path `C:\Work\project`. Nhưng Docker context trỏ đến **remote Linux daemon**. Lệnh bind mount fail hoặc container không thấy input.

Thủ phạm không phải thiếu dấu gạch chéo. Bind mount source phải có nghĩa **ở host/engine phía daemon** hoặc qua cơ chế tích hợp được hỗ trợ. File client local không tự được chuyển đến daemon.

Quy trình: xác định Docker context → host engine thực → nguồn mount truy cập được ở đó → container target → permission/UID → output transfer nếu muốn đưa kết quả về laptop. Khi thiếu shared storage, cần transfer hoặc artifact mechanism có chủ đích.

## 74. Tình huống 4 — Linux CI thất bại vì khác case/Unicode

Repository trên Windows có file `Assets/Logo.PNG` nhưng code tham chiếu `assets/logo.png`. Trên Linux filesystem case-sensitive, file lookup có thể thất bại.

Những yếu tố cần kiểm tra:

- Case-sensitive/insensitive policy của filesystem đích.
- File thật sự đã commit hay chỉ có ở workspace local.
- Git case-only rename được ghi nhận đúng chưa.
- Filename Unicode normalization và encoding.
- Path được tạo theo Windows separator trên Linux hay không.
- Symlink target, cwd và import path trong build config.

Sửa references đúng tên/case, kiểm tra trên target OS và dùng công cụ hỗ trợ phát hiện collisions. Đừng sửa bằng mở rộng chmod hoặc buộc filesystem hệ thống đổi policy theo cảm tính.

## 75. Tình huống 5 — PowerShell Task Scheduler không thấy ổ `Z:`

PowerShell tương tác có `Z:\reports\input.csv`, nhưng Task Scheduler chạy theo service account thì không thấy mapped drive.

**Nguyên nhân phổ biến:** mapping `Z:` thuộc logon session khác; account hoặc elevated token của task không có mapping đó. Ngay cả UNC `\\server\share` cũng cần authentication/ACL phù hợp.

Thiết kế: chọn UNC/network API nếu ứng dụng hỗ trợ, cấp service identity và quyền thích hợp, dùng secret store/authentication đã duyệt, hoặc transfer dữ liệu về local staging. Không chèn plaintext SMB password vào command line hoặc job log để ép một mapped drive xuất hiện.

## 76. Ma trận chẩn đoán chuyển đường dẫn qua nền tảng

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Linux không mở `C:\data\a.csv` | Windows path đưa vào POSIX namespace | Chuyển bằng mapping phù hợp |
| `C:data.csv` mở file khác `C:\data.csv` | Drive-relative không phải drive-absolute | Fully qualified path |
| `\data\a.csv` vào sai ổ | Rooted nhưng thiếu drive | Xác định drive rõ |
| WSL không có `/mnt/c` | Automount root thay đổi/không ở WSL | Xác minh distro, mount |
| `wslpath` chạy nhưng `test -f` fail | Mapping string hợp lệ, file/quyền không | Kiểm tra bằng WSL process |
| Windows không đọc `/home/mai/file` | Path Linux thuộc distro | Dùng WSL UNC view có hỗ trợ |
| `\\wsl.localhost\Ubuntu` không mở | Distro name/WSL lifecycle/integration | Xác minh context |
| `cygpath` không tìm thấy | Không có runtime/tool phù hợp | Chọn adapter đúng |
| `/c` đúng trong Git Bash nhưng sai trong WSL | Mount layout khác | Phân biệt MSYS/WSL |
| Native Windows app nhận argument bị đổi | MSYS path conversion | So argv và runtime config |
| Path `/x` bị coi là option | Cú pháp option của CLI Windows | Dùng API/grammar đúng |
| Windows PATH bị split ở `C:` | Dùng colon như Unix | Parser danh sách đúng OS |
| Thay `\` thành `/` không mở được file | Chỉ đổi ký tự, chưa mapping | Mount/transfer chính xác |
| Docker container không thấy host file | Bind mount thiếu/sai | Inspect daemon source/target |
| Remote Docker không thấy C drive | Daemon ở máy khác client | Transfer hoặc remote storage |
| Compose `./data` sai folder | Project directory khác dự định | Xem Compose project/file config |
| Docker named volume không có Windows path | Volume driver quản lý riêng | Query volume configuration |
| Container thấy file, không ghi được | UID/GID/ACL/mount read-only | Kiểm tra process identity |
| Kubernetes Pod không thấy file laptop | Chưa mount/transfer vào Pod | PVC/ConfigMap/Secret/API |
| SSH không mở local `/mnt/c` | Remote không share ổ WSL local | SCP/SFTP/stream |
| Remote `$HOME` lại là home local | Local shell expanded trước | Kiểm tra hai tầng quoting |
| SSH path có space bị vỡ | Remote command shell parsing | SFTP/API hoặc protocol an toàn |
| Remote path gây command injection | Ghép user input vào shell string | Bỏ shell concat, validate |
| SCP nhầm `C:...` thành remote spec | Dấu colon có nghĩa đặc biệt | Chọn client/path mode đúng |
| SFTP root khác remote OS root | Chroot/virtual root | Query namespace SFTP |
| rsync copy thừa một cấp directory | Trailing slash source semantics | Review tree trước transfer |
| PowerShell location là Registry | Provider không phải filesystem | Chọn FileSystem ProviderPath |
| `$PSScriptRoot` local được dùng ở remote | Script directory khác host | Khai báo remote cwd riêng |
| Python `Path(r"C:\...")` trên Linux không tìm thấy | Path theo host OS | PureWindowsPath + mapping |
| Node `path.win32` đúng nhưng `fs` fail | Parser không chuyển filesystem | Kiểm tra host namespace |
| Go `filepath.Join` ghép URL sai | Host path grammar không là URI | URI/path parser thích hợp |
| `file://` bị lỗi space | Percent-encoding sai | Dùng URI APIs |
| `s3://` đưa vào `open()` lỗi | Object URI không là local path | Object-storage SDK |
| File không tìm thấy vì chữ hoa/thường | Case sensitivity khác | Sửa đúng filename/reference |
| Filename tiếng Việt lỗi sau copy | Encoding/Unicode normalization | Kiểm tra bytes/normalization |
| Path canonical nhưng file đổi sau | Symlink/reparse/TOCTOU | Handle-based secure open nếu cần |
| `/safe2` bị lọt qua check `/safe` | String prefix không phải sandbox | Validate path components |
| Local `Test-Path` đúng, remote fail | Namespace/identity khác | Xác minh từ process đích |
| Container ghi file nhưng host không thấy | Output nằm ngoài bind mount | Map cả input và output |
| Windows Task không thấy `Z:` | Mapped drive thuộc session khác | Dùng UNC và quyền phù hợp |
| CI dùng cùng path nhưng content khác | Workspace/volume/image khác | Log context, checksum |
| Output cũ bị publish | Không kiểm tra dữ liệu sau transfer | Validate checksum/schema/freshness |

**Trình tự chẩn đoán:** xác định process đích → phân loại grammar path → xác minh mount/transfer mapping → kiểm tra cwd và quyền tại đích → xem quoting/argv → xác minh file và output. Không sửa đồng thời PATH, mount, ACL và filename khi chưa xác định được tầng lỗi.

## 77. Chọn cơ chế đúng với từng ranh giới

| Nguồn và đích | Giải pháp phù hợp | Không nên làm |
|---|---|---|
| Windows file → WSL process cùng máy | `wslpath`, DrvFs mount đã xác minh | Đoán mọi Windows drive ở `/mnt` |
| Linux WSL file → Windows app | WSL UNC view/interop adapter | Đụng backing-store WSL nội bộ |
| Git Bash/MSYS → Windows native app | `cygpath` hoặc runtime conversion được kiểm chứng | Xem `/c` là grammar phổ quát |
| Windows host → Linux Docker container | Bind mount theo Docker daemon/context | Đưa `C:\...` trực tiếp cho Linux process |
| Laptop → remote Docker daemon | Transfer hoặc storage phía daemon | Dùng local client path như remote source |
| Local → remote Linux SSH | SFTP/SCP/rsync/API đã được cấp phép | Chỉ thay dấu `\` bằng `/` |
| Remote Linux → laptop | Download/stream theo hợp đồng | Dùng raw remote path trong local `open()` |
| Kubernetes Pod → persistent storage | PVC/volume/object storage | Dùng Pod `/tmp` giữ bản duy nhất |
| App → HTTP endpoint | URL parser và HTTP client | Dùng filesystem `Path.Combine` |
| App → S3/object store | Provider SDK và IAM policy | `open()` trực tiếp trên `s3://` |
| Tên file do user cung cấp | Validate path và filesystem APIs | `eval`/raw remote shell concat |

**Điểm chung:** path adapter không thay file transfer; một URI không phải tự là file path; quoting không cấp quyền. Phải có cơ chế tương ứng giữa hai namespaces trước khi thực thi.

## 78. Checklist khi chuyển đường dẫn qua ranh giới nền tảng

1. **Xác định source platform, host và process** sở hữu đường dẫn gốc.
2. **Xác định target platform, host và process** sẽ thật sự mở file.
3. **Phân biệt path với URI, object key và shell token**.
4. **Phân biệt POSIX absolute/relative paths** với Windows drive-qualified/UNC.
5. **Không coi `C:folder` là `C:\folder`**.
6. **Không coi `\folder` trên Windows là drive-absolute**.
7. **Không chuyển bằng thao tác thay separator đơn giản** khi namespace khác nhau.
8. **Kiểm tra mount mapping hoặc transfer contract** trước khi tạo target path.
9. **Không đoán mọi drive Windows đều ở `/mnt/<letter>`** trong WSL.
10. **Dùng `wslpath` đúng trong WSL** nếu công cụ/mapping được hỗ trợ.
11. **Kiểm tra tên WSL distro** khi dùng Windows UNC view.
12. **Không truy cập trực tiếp backing-store WSL theo đường Windows nội bộ**.
13. **Phân biệt Git Bash/MSYS2, Cygwin và WSL**.
14. **Dùng `cygpath` đúng runtime** khi cần.
15. **Kiểm tra argument conversion của MSYS trước khi thay policy**.
16. **Giữ args tách riêng** khi gọi executable, không ghép shell source từ user input.
17. **Quote đúng local shell** và nhận diện remote parser thứ hai khi SSH.
18. **Không chèn raw remote path vào command string** nếu chưa xử lý an toàn.
19. **Đừng gửi `$HOME` local thay cho home remote** do quoting không rõ.
20. **Xác định remote cwd và PATH** riêng, không suy từ terminal client.
21. **Không coi SFTP/SCP là công cụ đổi path string**; đó là transfer.
22. **Xem SCP client/protocol version** khi dùng wildcard/remote path.
23. **Dùng SFTP API cho remote filename khi muốn tránh shell quoting** nếu phù hợp.
24. **Kiểm tra dấu slash cuối của nguồn `rsync`**.
25. **Kiểm tra Docker context và host của daemon**, không chỉ client shell.
26. **Dùng source/target bind mount có tên rõ** và validate hai phía.
27. **Không tự split `-v` theo colon trên Windows drive path**.
28. **Phân biệt named volume, bind mount, tmpfs và image layer**.
29. **Với Compose, xác định project directory và file config**.
30. **Với Kubernetes, xác định `volumeMounts`/PVC và process target path**.
31. **Không coi Pod/container `/tmp` là storage bền vững**.
32. **Không coi local `Test-Path` đủ chứng minh remote path truy cập được**.
33. **Xác minh file ở phía process thực** với quyền được cấp.
34. **Kiểm tra owner/ACL, UID/GID và mount read-only state**.
35. **Kiểm tra case-sensitive filename chính xác** trên filesystem đích.
36. **Kiểm thử Unicode, spaces, leading dash, wildcard và newline** trong tên file.
37. **Phân biệt `-LiteralPath` với conversion namespace**.
38. **Dùng `--` kết thúc options của tool nếu tool hỗ trợ**.
39. **Không dùng `eval` hoặc `Invoke-Expression` cho path input chưa tin cậy**.
40. **Không lấy `startsWith(root)` làm sandbox** nếu chưa có path safety model.
41. **Phòng traversal `..`, symlink/reparse và TOCTOU** theo OS APIs phù hợp.
42. **Dùng `PureWindowsPath`/`PurePosixPath` để parse grammar**, không coi là mount.
43. **Không dùng host `filepath` hay `Path.Combine` để tạo URL**.
44. **Dùng URI API để encode/decode `file://` và URL**.
45. **Chọn object-storage SDK/API cho `s3://`/tương tự**.
46. **Không sao chép `PATH` local sang remote/container tùy tiện**.
47. **Tách conversion input và mapping output**, xác minh cả hai chiều.
48. **Kiểm tra checksum/freshness sau copy/publish**, tránh dùng artifact cũ.
49. **Ghi log namespace, mapping, tool/OS version** đã lọc thông tin nhạy cảm.
50. **Test trên runtime/host đích và có rollback** trước khi cập nhật production paths.

## 79. Câu hỏi tự kiểm tra

1. Vì sao `C:\Work\a.csv` không thể dùng trực tiếp trong mọi Linux process?
2. Có phải thay `\` thành `/` là đã chuyển path từ Windows sang Linux không?
3. Vì sao `C:data.csv` khác `C:\data.csv`?
4. `\data.csv` trên Windows thiếu thông tin gì so với fully qualified path?
5. UNC path `\\server\share` khác POSIX path `/server/share` ở đâu?
6. Vì sao `/srv/data` trên hai Linux hosts có thể chỉ hai tài nguyên khác nhau?
7. Ranh giới parser, process và filesystem khác nhau ở chức năng nào?
8. `PATH` environment và một filesystem path có cùng định dạng danh sách không?
9. Case sensitivity có thể làm một Linux CI job hỏng dù Windows chạy thành công thế nào?
10. Unicode normalization có thể ảnh hưởng filename ra sao?
11. Vì sao `realpath` không đủ tạo sandbox chống symlink race?
12. `wslpath` phục vụ ranh giới nào?
13. `wslpath -u` có bảo đảm file đã tồn tại không?
14. Trong WSL, ổ C luôn phải mount ở `/mnt/c` trong mọi cấu hình không?
15. Làm thế nào Windows app truy cập filesystem Linux trong WSL qua giao diện được hỗ trợ?
16. `\\wsl.localhost\Ubuntu` có nghĩa Ubuntu luôn là tên distro của mọi máy không?
17. `WSLENV` liên quan môi trường/path conversion theo cách nào?
18. Gọi Windows executable từ WSL có bắt nó hiểu POSIX path không?
19. `/c` ở Git Bash có đồng nghĩa `/mnt/c` của WSL trên mọi máy không?
20. Cygwin `/cygdrive/c` có phải một path Linux server phổ quát không?
21. `cygpath` có chuyển file qua SSH không?
22. Vì sao MSYS argument conversion có thể phá một argument chỉ là dữ liệu?
23. Docker bind mount source path có nghĩa tại client hay host/daemon phù hợp?
24. Docker Desktop trên Windows có tạo bind mount giống remote Linux daemon không?
25. Vì sao Docker volume name không là một filesystem path?
26. `source: ./data` trong Compose phụ thuộc project directory thế nào?
27. `mountPath` ở Kubernetes có phải path trên laptop chạy `kubectl` không?
28. Vì sao một file trong Pod `/tmp` có thể biến mất sau restart?
29. Một path Windows local được WSL chuyển sang `/mnt/c` có tự tồn tại trên SSH remote không?
30. Vì sao single quotes/double quotes khi gọi SSH có thể quyết định local hay remote `$HOME`?
31. Tại sao raw remote path từ user không nên nối vào `ssh "cmd $path"`?
32. `scp` và `sftp` thực hiện path mapping hay transfer?
33. Dấu `:` trong `scp` có thể gây nhầm với loại Windows path nào?
34. Tại sao SFTP root path có thể khác remote OS root path?
35. Dấu `/` cuối nguồn `rsync` ảnh hưởng nội dung copy như thế nào?
36. Windows mapped drive `Z:` có chắc tồn tại trong Windows Service không?
37. PowerShell provider path Registry có dùng làm cwd native Linux executable được không?
38. `PureWindowsPath` của Python có tự đọc được drive C khi chạy Linux không?
39. Node `path.win32` có thể parse path Windows trên Linux, nhưng `fs.stat` vẫn làm việc ở đâu?
40. Go `filepath.ToSlash` có tự map local file sang remote không?
41. Khi nào dùng `file://` URI thay vì raw filesystem path?
42. Vì sao dấu cách trong URI thường xuất hiện dưới dạng `%20`?
43. `s3://bucket/key` có phải tên file POSIX thông thường không?
44. `--` của CLI và `-LiteralPath` của PowerShell có cùng mục đích với path adapter không?
45. Vì sao `/safe2/file` qua được prefix check `/safe` dù không nằm trong directory `/safe`?
46. Khi file được copy qua SFTP, metadata owner/permission có nhất thiết giống nguồn không?
47. Khi container ghi output ngoài bind mount, host có nhận file tự động không?
48. Vì sao path local `Test-Path` trả true không chứng minh remote executable mở được?
49. Vì sao nên ghi source namespace và target namespace vào log?
50. Hãy mô tả các bước để một Linux container xử lý file nằm trên Windows host rồi trả artifact về Windows một cách kiểm chứng được.

**Gợi ý đáp án:** (1) khác grammar/namespace; (2) không; (3) drive-relative vs drive-absolute; (4) drive; (5) UNC network semantics, auth và share; (6) namespace/mount độc lập; (7) shell parsing, process argv và filesystem lookup; (8) không, PATH là path list; (9) filename case mismatch; (10) tên có thể khác biểu diễn bytes; (11) TOCTOU và symlinks; (12) Windows–WSL mapping; (13) không; (14) không; (15) WSL UNC view; (16) không; (17) env var interop/path conversion theo rule; (18) không; (19) không; (20) không; (21) không; (22) rewrite path-like data; (23) phía daemon/engine theo integration; (24) không chắc; (25) resource do driver quản lý; (26) theo context Compose file/project directory; (27) không; (28) ephemeral storage; (29) không; (30) local expansion trước remote parse; (31) injection/quoting; (32) transfer; (33) drive letter colon; (34) chroot/virtual root; (35) copy contents vs directory; (36) không; (37) không; (38) không; (39) process OS namespace; (40) không; (41) khi interface nhận URI; (42) percent encoding; (43) không; (44) không; (45) string prefix không đồng nghĩa containment; (46) không; (47) không; (48) namespace và identity khác; (49) có thể tái lập mapping đúng; (50) chọn host source → bind mount vào container target → validate input/UID → chạy tool → ghi vào mounted output → kiểm tra checksum/artifact trên host.

## 80. Kết luận

**Chuyển đổi đường dẫn khi qua ranh giới nền tảng không chỉ là thay dấu `\` thành `/`.** Một path có nghĩa khi biết **OS grammar, shell/parser, working directory, filesystem namespace và mount mapping** của process sẽ sử dụng nó.

Trên Windows, hãy phân biệt drive-absolute, drive-relative và UNC. Giữa Windows và WSL, dùng adapter như `wslpath` với layout đã xác minh; giữa Git Bash/MSYS/Cygwin và Windows native tools, hiểu conversion layer của runtime. Trong Docker/Kubernetes, phải có mount/source/target rõ; qua SSH/SFTP, phải phân biệt **remote filename** với **transfer dữ liệu**. Các thư viện `pathlib`, `path.win32`, `filepath` hay `System.IO.Path` chủ yếu xử lý *cú pháp và đường dẫn của process hiện tại*, không tạo khả năng truy cập filesystem khác.

Khi tự động hóa trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, hãy chọn đúng adapter hoặc transport, giữ ranh giới đối số, validate dữ liệu ở phía đích, kiểm tra quyền và xác nhận output sau cùng. Một workflow như vậy có thể kiểm thử, bảo vệ dữ liệu và tái lập qua Bash, PowerShell, WSL, container, CI và máy chủ từ xa.
