# Thư mục hiện tại và tác động của đổi thư mục

> **Chương:** Đường dẫn  
> **Mục tiêu:** Hiểu thư mục làm việc hiện tại (current working directory, **CWD**) là gì, cách shell và chương trình dùng CWD để giải quyết đường dẫn tương đối, điều gì thực sự thay đổi khi gọi `cd` hoặc `Set-Location`, và cách kiểm soát CWD trong script Bash/PowerShell để tự động hóa có thể dự đoán và kiểm tra được.

## 1. Sau bài này bạn làm được gì?

Bạn có thể:

1. Phân biệt **thư mục hiện tại**, **thư mục home**, **thư mục chứa script**, **thư mục gốc** và biến **PATH**.
2. Dự đoán một đường dẫn tương đối sẽ trỏ đến đâu trước và sau khi đổi thư mục.
3. Dùng `pwd` / `cd` trong Bash và `Get-Location` / `Set-Location` trong PowerShell; kiểm tra lỗi và quay lại vị trí trước đó.
4. Giải thích vì sao `./file.txt`, `../config.yml`, đường dẫn chuyển hướng như `> output.log` hoặc tên chương trình `./tool` thay đổi ý nghĩa khi CWD đổi.
5. Phân biệt tác động đổi thư mục trong **cùng phiên shell**, **subshell/tiến trình con** và **script**.
6. Viết đoạn script biết rõ vị trí đọc/ghi file, xử lý đường dẫn có khoảng trắng và khôi phục vị trí làm việc khi cần.

**Phạm vi:** Ví dụ tập trung vào Bash và PowerShell. Phần khái niệm áp dụng rộng cho các hệ điều hành, nhưng cú pháp lệnh, cách tìm chương trình và cách xử lý đường dẫn khác nhau theo shell, nền tảng, phiên bản.

## 2. CWD là trạng thái của phiên làm việc, không phải thuộc tính của file

**Current working directory** (CWD) là thư mục mà một tiến trình dùng làm điểm xuất phát cho nhiều thao tác với **đường dẫn tương đối**. Khi mới mở shell, bạn thường đã đứng ở một thư mục nào đó. Shell có thể cho bạn di chuyển mà không cần gõ đường dẫn tuyệt đối mỗi lần.

Ví dụ cấu trúc dự án:

~~~text
/home/lan/project/                   (ví dụ Unix)
├── README.md
├── config/
│   └── app.yml
├── src/
│   ├── main.sh
│   └── helper.sh
└── logs/
    └── run.log
~~~

Nếu CWD là `/home/lan/project`:

| Đường dẫn được dùng | Điểm đến khi CWD = `/home/lan/project` |
|---|---|
| `README.md` hoặc `./README.md` | `/home/lan/project/README.md` |
| `./config/app.yml` | `/home/lan/project/config/app.yml` |
| `src/main.sh` | `/home/lan/project/src/main.sh` |
| `../project/README.md` | Trở lên `/home/lan` rồi vào lại `project`. |
| `/home/lan/project/README.md` | Đường dẫn tuyệt đối; không cần dựa vào CWD. |

Sau khi chạy `cd src` (Bash), CWD là `/home/lan/project/src`. Lúc này:

| Đường dẫn giữ nguyên cách viết | Điểm đến mới |
|---|---|
| `README.md` | `/home/lan/project/src/README.md`, có thể **không tồn tại**. |
| `./main.sh` | `/home/lan/project/src/main.sh`. |
| `../README.md` | `/home/lan/project/README.md`. |
| `../config/app.yml` | `/home/lan/project/config/app.yml`. |
| `/home/lan/project/README.md` | Vẫn là file ban đầu vì đường dẫn tuyệt đối không phụ thuộc CWD. |

**CWD thay đổi cách diễn giải đường dẫn tương đối; nó không di chuyển file.** File `README.md` vẫn nằm ở vị trí cũ. Đường dẫn `README.md` đơn thuần không còn chỉ tới file đó sau khi CWD đổi.

### 2.1. Các ký hiệu thường gặp

| Ký hiệu / thuật ngữ | Cách hiểu |
|---|---|
| `.` trong đường dẫn | Thư mục hiện tại. |
| `..` trong đường dẫn | Thư mục cha. |
| `./notes.txt` | File `notes.txt` tương đối với thư mục hiện tại. |
| `../notes.txt` | File ở thư mục cha. |
| `/` trên Unix | Gốc của cây thư mục; đường dẫn bắt đầu từ đây là tuyệt đối. |
| `C:\` trên Windows | Gốc của ổ C; không giống gốc `/` của Unix. |
| `~` | Ký hiệu thường biểu diễn thư mục home trong ngữ cảnh shell phù hợp, không đồng nghĩa với CWD. |
| `$HOME` | Thường biểu diễn thư mục home trong Bash; PowerShell cũng cung cấp biến tự động `$HOME`, nhưng cú pháp biến môi trường khác. |
| `$PWD` trong Bash | Biến do shell duy trì về CWD, thường theo đường dẫn logic. |
| `$PWD` trong PowerShell | Biến tự động trả về đối tượng vị trí hiện tại (`PathInfo`). |

**Không nhầm “current directory” với “PATH”.** CWD là vị trí hiện tại; `PATH` là danh sách thư mục dùng khi tìm chương trình theo **tên lệnh**. Đổi CWD không đồng nghĩa thêm thư mục mới vào PATH.

## 3. CWD ở đâu trong mô hình thực thi?

~~~text
Terminal A                           Terminal B
    |                                     |
    v                                     v
Shell A (CWD = project/src)          Shell B (CWD = project)
    |                                     |
    | chạy chương trình                   | đổi thư mục
    v                                     v
Child process (ban đầu thường       Shell B (CWD = project/logs)
nhận CWD từ Shell A)
    |
    +-- mở "./file.txt" theo CWD của chính nó
~~~

Mỗi tiến trình thông thường có trạng thái CWD riêng. Khi shell khởi chạy chương trình ngoài, chương trình con thường bắt đầu với CWD do shell cha truyền/kế thừa. Nếu tiến trình con đổi CWD, thay đổi đó **không tự quay ngược** làm đổi CWD của shell cha.

Đổi thư mục trong một terminal thường không làm terminal khác đang mở đổi vị trí. Tuy nhiên, shell, ứng dụng và các công cụ tích hợp vẫn có thể chủ động đồng bộ vị trí theo cơ chế riêng; đừng giả định hai terminal luôn chia sẻ cùng CWD.

### 3.1. Vì sao `cd` phải tác động lên shell đang chạy?

Trong Bash, `cd` là **shell builtin**. Nếu shell chỉ chạy một chương trình con tên “cd” rồi chương trình con tự đổi thư mục, khi chương trình con kết thúc shell cha sẽ vẫn ở chỗ cũ. Vì vậy lệnh `cd` cần được shell đang xử lý câu lệnh thực hiện để vị trí của phiên hiện tại thay đổi.

PowerShell cung cấp cmdlet `Set-Location` để thay đổi vị trí của phiên PowerShell. Alias `cd` thường dẫn đến cmdlet này. Khác biệt quan trọng là PowerShell có **provider** như FileSystem, Registry và Environment, nên “location” có thể là vị trí trong một provider thay vì thư mục thật trên ổ đĩa.

### 3.2. CWD khác thư mục chứa script

Giả sử bạn đang ở:

~~~text
/home/lan/project/
~~~

và chạy:

~~~bash
bash ./src/main.sh
~~~

Bên trong script, `./config/app.yml` thường được hiểu từ CWD **/home/lan/project**, chứ không mặc nhiên từ `/home/lan/project/src`. Script được **lưu ở đâu** và tiến trình đang **đứng ở đâu** là hai thông tin độc lập. Điều tương tự cần lưu ý khi chạy script PowerShell từ thư mục khác.

## 4. Bash: xem, đổi và khôi phục thư mục hiện tại

### 4.1. Các lệnh cơ bản

~~~bash
pwd               # In thư mục hiện tại.
cd /tmp            # Đổi đến /tmp (nếu tồn tại và có quyền truy cập).
pwd               # Xác minh vị trí sau khi đổi.
cd ..             # Lên thư mục cha.
cd "$HOME"         # Về home.
cd -              # Về thư mục trước đó, Bash thường in vị trí mới.
~~~

Không phải hệ thống nào cũng có `/tmp` theo cùng ý nghĩa. Các dòng trên minh họa cú pháp trên môi trường Unix/Bash; khi thực hành hãy dùng thư mục mà bạn có quyền truy cập.

Trong Bash, `cd` không truyền gì thường chuyển về home của người dùng, nếu biến môi trường và cấu hình hợp lệ:

~~~bash
cd
pwd
~~~

Quy tắc thường dùng:

| Bash | Ý nghĩa |
|---|---|
| `pwd` | Hiển thị CWD. |
| `cd ./folder` | Đi vào thư mục con `folder` tính từ CWD. |
| `cd ../folder` | Lên thư mục cha, rồi vào `folder`. |
| `cd /absolute/path` | Dùng đường dẫn tuyệt đối. |
| `cd -` | Chuyển về thư mục trước đó mà Bash nhớ trong `OLDPWD`. |
| `cd "$HOME"` | Chuyển về home được lưu trong biến. |
| `pushd ./folder` / `popd` | Vào thư mục và sau đó quay về bằng **directory stack**. |

### 4.2. Quoting khi đổi thư mục

~~~bash
cd "/home/lan/my projects"
~~~

Dấu nháy giữ toàn bộ đường dẫn có khoảng trắng thành **một đối số**. Không viết:

~~~bash
# Ví dụ sai khi tên thư mục thực sự có khoảng trắng:
cd /home/lan/my projects
~~~

Trong Bash, từ `my` và `projects` có thể bị phân tích thành hai đối số. Với đường dẫn lấy từ biến, ưu tiên:

~~~bash
target_dir="./my projects"
cd -- "$target_dir"
~~~

`--` giúp Bash ngừng đọc tùy chọn, tránh nhầm tên đường dẫn bắt đầu bằng dấu `-` với cờ `cd`. Nó không thay thế quoting: dấu nháy vẫn cần để giữ nguyên khoảng trắng và ký tự wildcard của giá trị.

**Phân biệt `~` với `"~"`:** trong Bash, tilde expansion thường chỉ xảy ra khi `~` không bị quote trong vị trí thích hợp. Vì vậy `cd ~` thường về home, còn `cd "~"` có thể cố tìm một thư mục tên thật là `~`.

### 4.3. Nếu đổi thư mục thất bại thì sao?

~~~bash
cd -- "./not-existing" || {
  printf '%s\n' 'Cannot change directory' >&2
  exit 1
}
~~~

Trong **script Bash**, nếu `cd` thất bại mà không kiểm tra, các lệnh sau vẫn có thể chạy ở **CWD cũ** và đọc/ghi nhầm file. Kiểm tra trạng thái hoặc dùng kết nối điều kiện như `cd ... && command` giúp tránh tiếp tục với giả định sai.

Ví dụ khi chỉ muốn chạy một bước trong thư mục khác:

~~~bash
( cd -- "./subproject" && pwd )
pwd
~~~

Cặp ngoặc tròn trong Bash tạo **subshell**. `cd` bên trong nhóm chỉ đổi vị trí của subshell; lệnh `pwd` bên ngoài vẫn cho CWD của shell cha. Cách này rất hữu ích khi thao tác tạm thời với một dự án con.

### 4.4. Đường dẫn logic và vật lý khi có symbolic link

Trong Bash, bạn có thể gặp:

~~~bash
pwd -L   # Hiển thị đường dẫn logic, có thể giữ tên symbolic link.
pwd -P   # Hiển thị đường dẫn vật lý, giải quyết các symbolic link.
cd -P ./linked-dir
~~~

Khi một thư mục là symbolic link trỏ tới nơi khác, đường dẫn logic bạn đã đi qua có thể khác đường dẫn vật lý thực tế. Điều này ảnh hưởng việc dùng `..` nếu bạn cần chính xác semantics vật lý, đặc biệt khi script theo dõi liên kết. Nếu chỉ cần thao tác trong cây file thông thường, biết rằng hai cách hiển thị có thể khác nhau là đủ ở giai đoạn này.

## 5. PowerShell: vị trí, FileSystem provider và đổi thư mục

### 5.1. Lệnh cơ bản

~~~powershell
Get-Location                   # Xem vị trí của phiên PowerShell.
Set-Location -Path './docs'    # Vào thư mục docs nếu tồn tại.
Get-Location                   # Xác minh vị trí mới.
Set-Location -Path '..'        # Quay lên thư mục cha.
Set-Location -LiteralPath $HOME
~~~

PowerShell có alias `pwd` cho `Get-Location` và `cd` cho `Set-Location` trong các cấu hình thông dụng. Khi viết tài liệu/script, dùng tên cmdlet tường minh giúp giảm mơ hồ so với lệnh cùng tên trên Unix.

| PowerShell | Ý nghĩa |
|---|---|
| `Get-Location` | Trả đối tượng vị trí hiện tại (`PathInfo`). |
| `$PWD.Path` | Lấy chuỗi đường dẫn từ đối tượng vị trí hiện tại. |
| `Set-Location -Path './docs'` | Đi đến vị trí phù hợp, có thể xử lý wildcard theo provider. |
| `Set-Location -LiteralPath './my [draft] docs'` | Xử lý đường dẫn literal, bảo vệ ký tự như dấu ngoặc vuông. |
| `Set-Location -Path '..'` | Lên vị trí cha trong provider hiện tại. |
| `Push-Location -Path './docs'` | Lưu vị trí vào stack rồi chuyển vào `docs`. |
| `Pop-Location` | Khôi phục vị trí từ directory/location stack. |

`Get-Location` trả **đối tượng**, trong khi `pwd` ở Bash thông thường in ra chuỗi đường dẫn. Khi cần xử lý đường dẫn trong PowerShell, hãy dùng thuộc tính phù hợp như `(Get-Location).Path` hoặc `$PWD.Path`.

### 5.2. Vì sao dùng `-LiteralPath`?

~~~powershell
Set-Location -LiteralPath './report [2026]'
Get-ChildItem -LiteralPath './summary [final].txt'
~~~

Trong PowerShell, nhiều cmdlet coi `-Path` là mẫu có thể chứa wildcard. Các ký tự `[` và `]` có thể được hiểu theo ngữ nghĩa pattern. Nếu tên thư mục/file có các ký tự đó và bạn muốn chỉ chính xác tên hiện có, `-LiteralPath` thường là lựa chọn đúng.

Đường dẫn có khoảng trắng vẫn cần được quote:

~~~powershell
$target = './my projects'
Set-Location -LiteralPath $target -ErrorAction Stop
~~~

`-ErrorAction Stop` yêu cầu lỗi không kết thúc của cmdlet trở thành lỗi có thể bắt bằng `try/catch`, hữu ích cho script cần chặn bước sau nếu đổi thư mục thất bại.

### 5.3. Vị trí PowerShell không luôn là thư mục trên đĩa

PowerShell có **provider** cung cấp giao diện đường dẫn cho cả dữ liệu ngoài filesystem. Ví dụ:

~~~powershell
Get-PSDrive
Get-Location
~~~

Các provider có thể biểu diễn `Env:` hoặc `Alias:` như những vùng dữ liệu có cấu trúc đường dẫn. Vì vậy `Set-Location Env:` (trong phiên phù hợp) có thể đổi vị trí của PowerShell sang provider Environment, không có nghĩa tiến trình đang đứng trong một thư mục vật lý tên `Env:` trên ổ đĩa.

Khi gọi chương trình ngoài, các API filesystem và PowerShell provider có thể xử lý vị trí khác nhau. Với script cần gọi công cụ native, nên làm việc với một đường dẫn filesystem rõ ràng, ví dụ `C:\work\project` trên Windows hoặc `/home/lan/project` trên Unix, và xác nhận vị trí trước khi chạy.

### 5.4. Quay về vị trí cũ có kiểm soát

~~~powershell
Push-Location -Path './subproject' -ErrorAction Stop
try {
    Get-Location
    # Thực hiện công việc dự kiến trong subproject.
}
finally {
    Pop-Location
}
~~~

`try/finally` đảm bảo `Pop-Location` được thực hiện khi khối `try` hoàn tất hoặc phát sinh lỗi được ném ra. Chỉ đưa `Pop-Location` vào `finally` **sau khi** `Push-Location` đã thành công, để không lấy nhầm một vị trí khác từ stack.

## 6. Những tác động thật sự khi đổi thư mục

Cùng một lệnh hoặc đường dẫn có thể cho kết quả khác chỉ vì CWD khác. Bảng sau minh họa tác động đó:

| Thao tác | Khi CWD = `project` | Sau khi đổi sang `project/src` |
|---|---|---|
| Mở `./config/app.yml` | Trỏ tới `project/config/app.yml`. | Trỏ tới `project/src/config/app.yml`, có thể không tồn tại. |
| Ghi `> output.log` | Tạo/ghi `project/output.log`. | Tạo/ghi `project/src/output.log`. |
| Đọc `../README.md` | Trỏ tới file ở **thư mục cha của project**. | Trỏ tới `project/README.md`. |
| Dùng `./tool` | Tìm công cụ `project/tool`. | Tìm công cụ `project/src/tool`. |
| Liệt kê `.` | Liệt kê nội dung `project`. | Liệt kê nội dung `project/src`. |
| Chạy script bằng đường dẫn tuyệt đối | Đường dẫn script vẫn trỏ đúng script. | Đường dẫn script vẫn trỏ đúng script, nhưng file tương đối **bên trong script** còn phụ thuộc CWD thực tế. |

### 6.1. Thao tác đọc và ghi file

Giả sử một script Bash có dòng:

~~~bash
printf '%s\n' 'started' > run.log
~~~

`run.log` được giải quyết theo CWD tại lúc chuyển hướng được thực hiện. Nếu script chạy từ thư mục bất ngờ, file log có thể được tạo **sai chỗ**, hoặc lỗi vì thiếu quyền. Cùng một vấn đề xuất hiện với:

~~~bash
cat ./input.txt
grep -F 'READY' ./status.txt
~~~

và PowerShell:

~~~powershell
Get-Content -LiteralPath './input.txt'
Set-Content -LiteralPath './run.log' -Value 'started'
~~~

**Chỉ đường dẫn tương đối phụ thuộc CWD.** Đường dẫn tuyệt đối có điểm neo riêng, nhưng có thể vẫn bị ảnh hưởng bởi quyền, symbolic link, mount, drive hoặc khả năng tồn tại của file.

### 6.2. Tìm chương trình để chạy: CWD khác PATH

Trong Bash:

~~~bash
./tool
tool
~~~

- `./tool` là **đường dẫn tương đối** tới chương trình trong CWD; shell không cần dò một danh sách thư mục PATH để tìm tên này.
- `tool` là tên lệnh không có dấu `/`; shell phân giải theo builtin, function, alias hoặc các thư mục trong PATH, tùy cấu hình.

Trên hệ thống Unix thông thường, chỉ cần chương trình nằm trong thư mục hiện tại **chưa có nghĩa** gõ `tool` sẽ tìm ra nó; cần dùng `./tool` hoặc một đường dẫn phù hợp. Thêm `.` vào PATH để tự động tìm chương trình trong CWD có thể tạo nguy cơ chạy nhầm chương trình cùng tên, nên không làm như một cách sửa lỗi mặc định.

Trong PowerShell, với script ở thư mục hiện tại, cách viết rõ ràng là:

~~~powershell
./script.ps1
~~~

PowerShell thường yêu cầu chỉ ra đường dẫn như `./` hoặc `.\` khi chạy script/chương trình từ CWD, nhằm tránh tự động tìm chương trình ở vị trí không mong đợi. Khả năng thực thi còn phụ thuộc quyền, chính sách chạy script và chương trình thực tế.

### 6.3. Glob/wildcard thay đổi tập file được chọn

Trong Bash:

~~~bash
printf '%s\n' ./*.txt
~~~

Biểu thức `./*.txt` được Bash mở rộng dựa trên file `.txt` ở **thư mục hiện tại** (với hành vi cụ thể phụ thuộc thiết lập glob). Đổi CWD thì tập kết quả đổi.

Trong PowerShell:

~~~powershell
Get-ChildItem -Path './*.txt'
~~~

Cmdlet/provider diễn giải wildcard trong `-Path` theo vị trí hiện tại. Nếu muốn một file có ký tự `*` hoặc `[` trong tên, dùng tham số `-LiteralPath` nơi được hỗ trợ.

### 6.4. Chạy nhiều lệnh liên tiếp

~~~bash
cd ./src
cat ./config.yml
~~~

Dòng thứ hai tìm `config.yml` trong `src`, không trong thư mục mà bạn đứng trước dòng đầu. Nếu `cd` thất bại, shell có thể tiếp tục thực thi dòng sau ở vị trí **cũ**. Hãy kiểm tra trạng thái đổi thư mục.

~~~bash
cd -- "./src" && cat "./config.yml"
~~~

Dạng `&&` giúp chỉ gọi `cat` khi `cd` thành công; nếu muốn giữ nguyên CWD của phiên cha thì đặt cả nhóm trong subshell:

~~~bash
( cd -- "./src" && cat "./config.yml" )
~~~

PowerShell có thể viết:

~~~powershell
Set-Location -LiteralPath './src' -ErrorAction Stop
Get-Content -LiteralPath './config.yml'
~~~

Nhưng nếu cần làm việc tạm thời và phục hồi vị trí, dùng `Push-Location` / `Pop-Location` cùng `try/finally`.

## 7. Ranh giới thay đổi: shell cha, shell con, function và script

Đây là phần thường gây nhầm lẫn nhất khi tự động hóa.

### 7.1. Bash: đổi thư mục trong phiên tương tác

~~~bash
pwd
cd -- "./project"
pwd
~~~

Lệnh `cd` chạy trong phiên shell hiện tại, nên lệnh `pwd` tiếp theo phản ánh vị trí mới.

### 7.2. Bash: subshell không đổi CWD của shell cha

~~~bash
pwd
( cd -- "./project" && pwd )
pwd
~~~

Hai lần `pwd` ở ngoài cặp ngoặc tròn cho cùng CWD của shell cha, miễn không có thay đổi khác. `cd` bên trong tác động đến subshell.

### 7.3. Bash: script chạy như tiến trình con

Giả sử `change-dir.sh` chứa:

~~~bash
#!/usr/bin/env bash
cd -- "/tmp" || exit 1
pwd
~~~

Chạy:

~~~bash
bash ./change-dir.sh
pwd
~~~

Script chạy trong một tiến trình Bash con; việc nó `cd` tới `/tmp` **không đổi CWD của shell cha**. Ngược lại, nếu bạn **source** script bằng `. ./change-dir.sh` hoặc `source ./change-dir.sh`, các lệnh được thực thi trong shell hiện tại và có thể làm đổi CWD của phiên đang dùng.

**Cẩn thận với source:** source script không đáng tin cũng khiến các lệnh của nó chạy trực tiếp trong shell hiện tại, ảnh hưởng biến, function, vị trí và nhiều trạng thái khác. Chỉ source file bạn tin tưởng và hiểu mục đích.

### 7.4. PowerShell: vị trí trong phiên và tiến trình riêng

`Set-Location` làm thay đổi vị trí của phiên PowerShell đang thực thi lệnh; function và script chạy trong cùng phiên có thể tác động đến vị trí phiên theo cách cần kiểm soát. Nếu muốn thao tác tạm thời, lưu/khôi phục vị trí qua stack hoặc `try/finally`, thay vì mặc định tin rằng script tự phục hồi.

Khi khởi động **tiến trình PowerShell riêng** từ một tiến trình khác (ví dụ chạy `pwsh -File ...`), việc đổi CWD bên trong tiến trình con không tự làm tiến trình cha đổi CWD. Đây là ranh giới tiến trình của hệ điều hành, khác với phạm vi biến của script trong cùng phiên.

### 7.5. Chức năng và nhóm lệnh

Một **function Bash** chạy trong shell hiện tại có thể đổi CWD của người gọi:

~~~bash
enter_project() {
    cd -- "./project" || return
}
~~~

Một lệnh trong subshell được nhóm bằng `(...)` thì không. Hãy chọn cơ chế dựa trên mục tiêu: **muốn di chuyển thật** hay **chỉ muốn chạy thao tác ở thư mục khác trong chốc lát**.

## 8. CWD và đường dẫn tới script: hai loại điểm neo

Giả sử có cây dự án:

~~~text
project/
├── data/
│   └── input.txt
└── scripts/
    └── import.sh
~~~

Bạn đang ở `project` và chạy:

~~~bash
bash ./scripts/import.sh
~~~

Nếu `import.sh` chứa:

~~~bash
cat ./data/input.txt
~~~

thao tác có thể thành công khi CWD là `project`. Nhưng nếu một chương trình tự động đứng ở `project/scripts` rồi chạy script, lệnh `./data/input.txt` sẽ trỏ tới `project/scripts/data/input.txt`, nơi file có thể không tồn tại.

### 8.1. Ba chiến lược thiết kế

| Chiến lược | Cách làm | Khi phù hợp |
|---|---|---|
| **Nhận đường dẫn tuyệt đối** | Caller cung cấp `/path/to/input.txt` hoặc `C:\work\input.txt`. | Công cụ xử lý file ở nhiều nơi. |
| **Nhận thư mục gốc dự án** | Script nhận tham số `--workspace` hoặc `Workspace` rồi nối đường dẫn con dựa trên gốc này. | Công việc có nhiều file liên quan trong một workspace. |
| **Lấy thư mục chứa script** | Dùng cơ chế của shell để xác định nơi lưu script, rồi xây đường dẫn từ đó. | File cấu hình hoặc tài nguyên đóng gói cùng script. |

Không có chiến lược đúng cho mọi trường hợp. Điều cốt lõi là **chọn một điểm neo rõ ràng** rồi dùng nhất quán, thay vì trông chờ CWD tình cờ của người chạy.

### 8.2. Bash: đường dẫn từ script và những giới hạn

Trong script Bash, biến `$0` thường biểu diễn tên/cách gọi script, nhưng có thể là đường dẫn tương đối và không đủ để xác định vị trí script ở mọi trường hợp. Bash có mảng `BASH_SOURCE` để truy cập thông tin nguồn script/function; tuy nhiên lấy đường dẫn vật lý chính xác còn cần xét symbolic link, cách source và môi trường.

Ví dụ minh họa lấy thư mục chứa file script **trong tình huống đơn giản**, không xử lý mọi trường hợp symbolic link:

~~~bash
#!/usr/bin/env bash
script_dir=$(cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
printf 'Script directory: %s\n' "$script_dir"
~~~

Đoạn này giả định `$0` trỏ đến file script theo cách đủ để `dirname` xác định thư mục của script đang chạy. Nếu script được gọi qua PATH, được source hoặc liên quan symlink, cần đánh giá thêm thay vì coi đây là công thức vạn năng.

### 8.3. PowerShell: `$PSScriptRoot` và `$PWD`

Trong file `.ps1`:

~~~powershell
Write-Output "Working location: $($PWD.Path)"
Write-Output "Script directory: $PSScriptRoot"

$inputPath = Join-Path -Path $PSScriptRoot -ChildPath '../data/input.txt'
Get-Content -LiteralPath $inputPath
~~~

`$PSScriptRoot` biểu diễn thư mục chứa script đang thực thi trong ngữ cảnh script phù hợp. `$PWD` biểu diễn vị trí hiện tại của phiên. `Join-Path` ghép các phần của đường dẫn nhưng **không đảm bảo file tồn tại**. Khi đọc file thật, dùng `Test-Path`, `Get-Item` hoặc thao tác đọc có xử lý lỗi nếu cần.

## 9. Thiết kế script không phụ thuộc CWD tình cờ

Một script tin cậy nên cho biết nó dựa vào vị trí nào. Nếu nhận tham số đường dẫn workspace, cần xác minh có tồn tại và là thư mục trước khi dùng. Có hai cách: **không đổi CWD** mà luôn thao tác qua đường dẫn gốc đã chuẩn hóa, hoặc **đổi CWD có kiểm soát** rồi phục hồi khi phải quay về phiên trước.

### 9.1. Bash: chạy công việc trong subshell để giữ CWD của người gọi

Ví dụ file `inspect-workspace.sh`:

~~~bash
#!/usr/bin/env bash
# Chạy: bash inspect-workspace.sh "/path/to/project"

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s WORKSPACE_DIR\n' "$0" >&2
    exit 2
fi

workspace_dir=$1

if [ ! -d "$workspace_dir" ]; then
    printf 'Not a directory: %s\n' "$workspace_dir" >&2
    exit 1
fi

(
    cd -- "$workspace_dir" || exit 1
    printf 'Inspecting: %s\n' "$PWD"

    if [ -f './README.md' ]; then
        printf '%s\n' 'README.md exists'
    else
        printf '%s\n' 'README.md not found in this workspace'
    fi

    # Các đường dẫn tương đối phía trên nay có gốc là workspace_dir.
)
~~~

Vì nhóm công việc nằm trong `(...)`, lệnh `cd` trong nhóm không ảnh hưởng đến CWD của shell cha, kể cả khi script này được source trong phiên hiện tại. Script kiểm tra trạng thái đổi thư mục trước khi đọc file.

Trong đoạn trên, nếu `workspace_dir` là đường dẫn tương đối, nó được tính từ CWD **trước** khi chuyển; đó là ý đồ vì tham số được người gọi cung cấp. Nếu muốn chạy lại từ nhiều nơi với cùng dữ liệu, caller nên truyền đường dẫn tuyệt đối hoặc một root dự án xác định.

### 9.2. PowerShell: kiểm tra vị trí và khôi phục sau khi thao tác

Ví dụ file `Inspect-Workspace.ps1`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Workspace
)

if (-not (Test-Path -LiteralPath $Workspace -PathType Container)) {
    [Console]::Error.WriteLine("Not a directory: $Workspace")
    exit 1
}

$previousLocation = Get-Location

try {
    Set-Location -LiteralPath $Workspace -ErrorAction Stop
    Write-Output "Inspecting: $($PWD.Path)"

    if (Test-Path -LiteralPath './README.md' -PathType Leaf) {
        Write-Output 'README.md exists'
    }
    else {
        Write-Output 'README.md not found in this workspace'
    }
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    throw
}
finally {
    Set-Location -LiteralPath $previousLocation.Path -ErrorAction Stop
}
~~~

**Lưu ý kiểm soát lỗi:** ở ví dụ trên, `finally` được thực thi để hoàn nguyên vị trí ngay cả khi thao tác trong `try` phát sinh lỗi. Khi viết script thực tế, nếu vị trí ban đầu là một provider đặc biệt hoặc ổ đĩa bị tháo giữa lúc chạy, thao tác hoàn nguyên cũng có thể thất bại và cần xử lý phù hợp. Khi muốn quản lý nhiều lần đổi vị trí lồng nhau, `Push-Location` và `Pop-Location` thường thuận tiện hơn một biến duy nhất.

## 10. Các lỗi hay gặp và cách chẩn đoán

### 10.1. “File tồn tại nhưng lệnh nói không tìm thấy”

Hãy tự hỏi: **lệnh đang tìm file tương đối từ đâu?** Kiểm tra CWD, sau đó so sánh với thư mục thực sự chứa file.

~~~bash
pwd
ls -l -- "./config.yml"
~~~

~~~powershell
Get-Location
Get-Item -LiteralPath './config.yml' -ErrorAction Stop
~~~

Nếu file ở thư mục cha, đổi đường dẫn thành `../config.yml` hoặc chuyển sang đường dẫn tuyệt đối đúng đích.

### 10.2. “Script chạy thủ công nhưng lỗi trong CI/cron/scheduler”

Một tác vụ tự động có thể được khởi chạy từ CWD khác terminal của bạn. Ví dụ, cấu hình CI, cron, Windows Task Scheduler, IDE và tiến trình dịch vụ có cách chọn thư mục ban đầu riêng. Đừng đoán nơi khởi chạy; ghi nhận CWD ở đầu quá trình, kiểm tra cấu hình **working directory** của job, rồi dùng đường dẫn gốc rõ ràng.

### 10.3. “Lệnh chạy được trước khi `cd`, sau đó không chạy được”

Nếu bạn gọi `./tool`, việc đổi CWD làm nó trỏ đến một file khác. Nếu bạn gọi `tool` không có dấu `/`, quá trình phân giải lệnh phụ thuộc PATH, alias, function hoặc cmdlet. Trong Bash, kiểm tra:

~~~bash
pwd
command -v tool
~~~

Trong PowerShell, kiểm tra:

~~~powershell
Get-Location
Get-Command tool -ErrorAction SilentlyContinue
~~~

Không tự sửa PATH khi lỗi có thể chỉ là gọi sai đường dẫn tương đối.

### 10.4. “Đổi thư mục không có hiệu lực sau khi script kết thúc”

Trong Bash, chạy script như tiến trình con khác với source vào shell đang mở. Script con không thể đổi CWD của shell cha. Nếu ý định là **di chuyển phiên tương tác**, hãy gõ `cd` trực tiếp hoặc gọi một function được định nghĩa trong phiên đó; đừng mong một script con thay đổi shell cha.

### 10.5. “Đổi thư mục thất bại nhưng tác vụ vẫn ghi file”

Trong Bash, có thể quên kiểm tra exit status của `cd`. Trong PowerShell, có thể xử lý sai một lỗi không kết thúc hoặc không dùng `-ErrorAction Stop` trong script. Khi đổi thư mục là bước bắt buộc, hãy coi thất bại của bước đó là điều kiện **dừng công việc**, đặc biệt trước các lệnh ghi file.

### 10.6. “Thư mục có dấu cách hoặc ký tự `[`, `]`”

Luôn quote đường dẫn Bash khi chứa trong biến:

~~~bash
cd -- "$target_dir"
~~~

Trong PowerShell, dùng `-LiteralPath` nếu tên có ký tự có thể bị hiểu như wildcard:

~~~powershell
Set-Location -LiteralPath $targetDir -ErrorAction Stop
~~~

Quoting và literal path giải quyết **hai lớp vấn đề**: quoting giữ ranh giới argument; literal path giữ cách diễn giải tên file nguyên văn.

### 10.7. “`pwd` in tên khác đường dẫn vật lý”

Có thể đường dẫn đã đi qua symbolic link. Bash có `pwd -L` / `pwd -P`. Trong PowerShell, `Resolve-Path` giải quyết một đường dẫn hiện có theo provider; việc hiểu symbolic link và cách hiển thị còn phụ thuộc nền tảng và phiên bản. Đừng so sánh chuỗi đường dẫn logic với đường dẫn vật lý rồi kết luận file khác nhau mà chưa kiểm tra liên kết.

## 11. Lab Bash: quan sát tác động của việc đổi CWD

**Chuẩn bị:** chọn thư mục làm việc mà bạn có quyền ghi. Đảm bảo tại đó **chưa tồn tại** thư mục `cwd-lab`; lab sẽ tạo dữ liệu mẫu mới. Chạy toàn bộ khối trong Bash, không yêu cầu quyền quản trị. Cặp ngoặc tròn bao ngoài giữ an toàn cho CWD của phiên tương tác nếu có bước lỗi.

~~~bash
(
# 1. Ghi nhận vị trí ban đầu.
starting_dir=$PWD
printf 'Start: %s\n' "$starting_dir"

# 2. Tạo workspace và các thư mục con.
mkdir -- cwd-lab || exit 1
cd -- cwd-lab || exit 1
mkdir -- docs logs || exit 1
printf '%s\n' 'demo input' > docs/input.txt

# 3. Đọc dữ liệu từ gốc lab.
pwd
cat ./docs/input.txt

# 4. Đổi vào docs, quan sát cùng một đường dẫn tương đối.
cd -- docs || exit 1
pwd
cat ./input.txt
cat ../docs/input.txt

# 5. Thử ghi vào logs bằng đường dẫn từ docs.
printf '%s\n' 'processed' > ../logs/output.txt

# 6. Trở về gốc lab, xác nhận nơi file thực sự được tạo.
cd .. || exit 1
pwd
cat ./logs/output.txt

# 7. Thử đổi thư mục tạm trong subshell.
( cd -- ./logs && printf 'Inside subshell: %s\n' "$PWD" )
printf 'Outside subshell: %s\n' "$PWD"

# 8. Khôi phục chính xác vị trí ban đầu.
cd -- "$starting_dir" || exit 1
pwd
)
~~~

**Kết quả cần quan sát:**

- Tại gốc lab, `./docs/input.txt` đọc được chuỗi `demo input`.
- Tại `cwd-lab/docs`, cả `./input.txt` và `../docs/input.txt` trỏ đến cùng file trong lab.
- File `output.txt` thực sự nằm trong `cwd-lab/logs` vì dấu `..` được đánh giá từ `docs`.
- Trong subshell, `$PWD` là `cwd-lab/logs`; sau khi subshell kết thúc, `$PWD` của shell cha vẫn là `cwd-lab`.
- Ở bước cuối, bạn trở về vị trí trước bài lab nhờ lưu `starting_dir`; cặp ngoặc ngoài cùng cũng bảo đảm shell cha không bị chuyển thư mục.

**Nếu lab gặp lỗi:** kiểm tra lại CWD bằng `pwd` trước khi gõ lệnh tiếp theo. Đừng cố sửa bằng cách xóa đệ quy một đường dẫn khi chưa xác nhận vị trí hiện tại.

### 11.1. Lab phụ: đường dẫn có khoảng trắng

Chạy khi đang đứng tại thư mục gốc lab (nếu đã hoàn thành lab thì trước tiên chuyển lại vào `cwd-lab`):

~~~bash
mkdir -- "folder with spaces"
( cd -- "folder with spaces" && pwd )
pwd
~~~

Thử giải thích bằng lời: dấu nháy đã làm gì với ranh giới argument? Nếu thay tên thư mục bằng biến, cần quote biến ra sao?

## 12. Lab PowerShell: vị trí phiên và đường dẫn tương đối

**Chuẩn bị:** mở PowerShell trong thư mục có quyền ghi và chưa có thư mục con `cwd-lab`. Đây là **nhánh thay thế** cho lab Bash; không chạy hai nhánh trên cùng cây thư mục nếu chưa kiểm tra dữ liệu hiện có.

~~~powershell
# 1. Ghi nhận location ban đầu.
$startingLocation = Get-Location
Write-Output "Start: $($startingLocation.Path)"

# 2. Tạo thư mục mẫu.
New-Item -ItemType Directory -Path './cwd-lab' -ErrorAction Stop | Out-Null
Set-Location -LiteralPath './cwd-lab' -ErrorAction Stop
New-Item -ItemType Directory -Path './docs' -ErrorAction Stop | Out-Null
New-Item -ItemType Directory -Path './logs' -ErrorAction Stop | Out-Null
Set-Content -LiteralPath './docs/input.txt' -Value 'demo input'

# 3. Quan sát đường dẫn từ gốc lab.
Get-Location
Get-Content -LiteralPath './docs/input.txt'

# 4. Đổi vào docs và đọc file bằng hai đường dẫn tương đối.
Set-Location -LiteralPath './docs' -ErrorAction Stop
Get-Location
Get-Content -LiteralPath './input.txt'
Get-Content -LiteralPath '../docs/input.txt'

# 5. Ghi file ở logs bằng đường dẫn tương đối từ docs.
Set-Content -LiteralPath '../logs/output.txt' -Value 'processed'

# 6. Quay về gốc lab và xác nhận file.
Set-Location -LiteralPath '..' -ErrorAction Stop
Get-Location
Get-Content -LiteralPath './logs/output.txt'

# 7. Thử Push/Pop để giữ location của phiên.
Push-Location -Path './logs' -ErrorAction Stop
try {
    Write-Output "Inside: $($PWD.Path)"
}
finally {
    Pop-Location
}
Write-Output "Outside: $($PWD.Path)"

# 8. Khôi phục vị trí ban đầu.
Set-Location -LiteralPath $startingLocation.Path -ErrorAction Stop
Get-Location
~~~

**Kết quả cần quan sát:** file `input.txt` nằm trong `docs`, file `output.txt` nằm trong `logs`. `Get-Location` thay đổi khi gọi `Set-Location`. `Push-Location` / `Pop-Location` cho phép vào `logs` tạm thời rồi quay lại gốc lab, kể cả khi công việc trong khối `try` xảy ra lỗi được ném ra.

### 12.1. Lab phụ: tên thư mục chứa dấu ngoặc vuông

Chạy khi đang đứng ở thư mục gốc lab:

~~~powershell
New-Item -ItemType Directory -Path '.' -Name 'report [final]' -ErrorAction Stop | Out-Null
Set-Location -LiteralPath './report [final]' -ErrorAction Stop
Get-Location
Set-Location -LiteralPath '..' -ErrorAction Stop
~~~

Thử giải thích vì sao `-LiteralPath` là lựa chọn tốt hơn `-Path` khi tên thật có `[` và `]`. Nếu lệnh tạo file gặp xung đột tên đã tồn tại, xác minh trước thay vì ghi đè hoặc xóa dữ liệu không rõ nguồn gốc.

## 13. Bài tập đọc hiểu và đáp án

### Câu hỏi

1. CWD là gì? Nó thuộc về file, thư mục hay tiến trình/phiên làm việc?
2. Khi CWD là `project/src`, đường dẫn `../config/app.yml` trỏ về đâu?
3. Chạy `cd logs` có làm thư mục `logs` bị di chuyển không?
4. Nếu Bash đang ở `project` rồi gọi `bash scripts/task.sh`, đường dẫn `./data/input.txt` bên trong script thường tính từ đâu?
5. Vì sao `bash change-dir.sh` không thể đổi CWD của terminal Bash cha sau khi kết thúc?
6. Trong Bash, câu lệnh nào giúp chạy ở thư mục con mà không để lại thay đổi CWD trong shell cha?
7. Trong PowerShell, `$PWD` có kiểu thông tin gì? Làm sao lấy đường dẫn dạng chuỗi?
8. `-LiteralPath` giúp điều gì khi tên thư mục có `[` và `]`?
9. Tại sao không nên kết luận “script không chạy được vì PATH sai” khi script đang được gọi bằng `./script.sh`?
10. Vì sao `Set-Location -ErrorAction Stop` hữu ích trong script có `try/catch`?
11. Nêu một tình huống chuyển hướng `> output.log` tạo log ở sai thư mục.
12. Giải thích sự khác nhau giữa `$PSScriptRoot` và `$PWD` trong file PowerShell script.

### Đáp án gợi ý

1. CWD là vị trí hiện tại được shell/tiến trình dùng khi xử lý nhiều đường dẫn tương đối; đây là trạng thái thực thi, không phải thuộc tính file.
2. `project/config/app.yml`; `..` đi từ `src` lên `project`.
3. Không. Nó chỉ đổi vị trí của phiên shell đến thư mục `logs` đã tồn tại, nếu lệnh thành công.
4. Từ `project` nếu đó là CWD của tiến trình khởi chạy và script không đổi CWD trước lệnh đọc.
5. Vì script chạy trong tiến trình con có CWD riêng; tiến trình con không sửa CWD của tiến trình cha.
6. Dùng subshell, ví dụ `( cd -- './subproject' && pwd )`.
7. `$PWD` là đối tượng vị trí; `$PWD.Path` lấy thuộc tính đường dẫn.
8. Nó ngăn provider/cmdlet diễn giải đường dẫn thành mẫu wildcard, để chọn đúng tên literal.
9. `./script.sh` trỏ tương đối tới CWD, nên thay đổi CWD có thể khiến đường dẫn trỏ file khác; còn lỗi quyền hoặc interpreter là các khả năng riêng.
10. Để lỗi đổi thư mục được ném ra và script có thể ngừng thao tác, thay vì vô tình tiếp tục ở CWD cũ.
11. Job được chạy từ thư mục mặc định của scheduler thay vì gốc dự án; `output.log` được ghi vào thư mục job, không vào thư mục script.
12. `$PSScriptRoot` biểu diễn vị trí chứa script trong ngữ cảnh phù hợp, còn `$PWD` là vị trí hiện tại của phiên tại thời điểm chạy.

## 14. Kiểm tra trước khi chạy lệnh phụ thuộc CWD

Đối với bất cứ đoạn lệnh nào mở/ghi file bằng đường dẫn tương đối, hãy trả lời được các câu sau:

| Câu hỏi kiểm tra | Cách làm tương ứng |
|---|---|
| **Shell nào đang thực thi?** | Xác định Bash hay PowerShell trước khi dùng cú pháp đặc thù. |
| **CWD chính xác là gì?** | Bash: `pwd`; PowerShell: `Get-Location`. |
| **Đường dẫn tương đối đang được neo ở đâu?** | Ghép trong đầu CWD + đường dẫn; dùng `..` một cách có chủ đích. |
| **Tên có khoảng trắng/wildcard?** | Bash: quote đường dẫn; PowerShell: cân nhắc `-LiteralPath`. |
| **Đổi thư mục có thể thất bại?** | Bash: kiểm tra exit status; PowerShell: dùng `-ErrorAction Stop` khi thích hợp. |
| **Có cần quay về vị trí trước?** | Bash: subshell hoặc lưu CWD; PowerShell: Push/Pop và `try/finally`. |
| **Script được gọi từ đâu?** | Phân biệt CWD với thư mục chứa script, thiết kế điểm neo đường dẫn. |
| **Lệnh sắp ghi vào file nào?** | Xác minh đích trước khi dùng `>`, `Set-Content` hoặc thao tác xóa/ghi đè. |

**Ghi nhớ:** `cd` và `Set-Location` thay đổi điểm xuất phát của các đường dẫn tương đối được dùng sau đó. Vì vậy chỉ cần đổi CWD là cùng một dòng lệnh có thể đọc file khác, ghi log sang nơi khác, chọn tập file khác hoặc không còn tìm thấy script. Tự động hóa đáng tin cậy bắt đầu từ việc xác định rõ CWD, kiểm tra kết quả đổi thư mục và chọn điểm neo đường dẫn nhất quán.
