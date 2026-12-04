# Quyền thực thi và quyền đọc script

Một tệp script đã được viết đúng cú pháp chưa chắc chạy được chỉ bằng `./script.sh`. Trên Linux và macOS, bạn có thể gặp `Permission denied` dù chạy `bash script.sh` vẫn thành công; trên Windows, tệp `.ps1` có thể đọc được nhưng bị chính sách thực thi PowerShell chặn; trong CI, một script chạy trên máy cá nhân lại không chạy sau khi checkout từ Git. Các tình huống đó thường liên quan đến **quyền đọc, quyền thực thi, quyền đi qua thư mục, interpreter** và chính sách bảo mật của môi trường.

Bài học thuộc chương **Cấu trúc script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là giải thích chính xác sự khác biệt giữa **đọc mã script** và **yêu cầu hệ điều hành thực thi script**, cách quản lý quyền trên Unix, phân biệt Bash/POSIX shell với PowerShell, và vận dụng vào script dòng lệnh, `PATH`, tự động hóa và CI/CD một cách **an toàn, dễ kiểm tra**.

> **Điểm mấu chốt:** `chmod +x` không phải câu thần chú chữa mọi lỗi chạy script. Để chạy một script, cần biết **ai đang truy cập tệp, họ dùng phương thức gọi nào, interpreter nào đọc nội dung, thư mục cha có cho phép đi qua hay không và hệ thống có chính sách hạn chế gì khác**.

## 1. “Đọc” và “thực thi” script là hai thao tác khác nhau

Trong hệ Unix/POSIX, một tệp thông thường có thể cấp ba nhóm quyền cơ bản:

- **`r` (read):** cho phép đọc nội dung file theo cơ chế phân quyền tệp.
- **`w` (write):** cho phép sửa/truncate nội dung file nếu các điều kiện khác cũng thỏa.
- **`x` (execute):** cho phép yêu cầu thực thi file theo cơ chế của hệ điều hành, nhưng không bảo đảm file có định dạng thực thi hợp lệ.

Script văn bản chứa **câu lệnh cho một interpreter**, ví dụ Bash hoặc Python. Khi bạn chạy:

```bash
bash ./hello.sh
```

hệ điều hành thực thi **chương trình `bash`**, còn Bash **đọc file `hello.sh` làm đầu vào mã**. Người gọi thường cần quyền đọc file script, nhưng **không cần bit `x` trên chính script**.

Khi bạn chạy:

```bash
./hello.sh
```

shell yêu cầu hệ điều hành **thực thi chính đường dẫn script**. Script cần quyền thực thi phù hợp; nếu dùng shebang như `#!/usr/bin/env bash`, interpreter được chọn còn phải tồn tại/chạy được và phải đọc được nội dung script theo quyền áp dụng cho tiến trình.

| Cách gọi | Cơ chế chính | Cần `x` trên script? | Cần đọc được mã script? |
| --- | --- | --- | --- |
| `./hello.sh` | Yêu cầu hệ điều hành thực thi script | **Có** trong trường hợp thông thường trên Unix | **Có** đối với shell script do interpreter đọc |
| `bash ./hello.sh` | Thực thi Bash, Bash mở file mã | **Không** | **Có** |
| `sh ./hello.sh` | Thực thi `sh`, shell mở file mã | **Không** | **Có**, nhưng cú pháp phải tương thích `sh` |
| `source ./hello.sh` trong Bash | Bash hiện tại đọc và thực thi nội dung | **Không** | **Có** |
| `bash < ./hello.sh` | Shell chuyển file vào stdin của Bash | **Không** | **Có**; cách truyền tham số, `$0` và vị trí script khác |
| `cat ./hello.sh` | Chỉ đọc nội dung để in ra | **Không** | **Có** |

Bảng diễn tả mô hình phổ biến. Quyền thực tế còn phụ thuộc **owner/group, ACL, mount, container, LSM, quyền thực tế của tiến trình và quyền đi qua thư mục**. Một phép kiểm tra `x` riêng lẻ không chứng minh mọi điều kiện đã thỏa.

### 1.1. Thực thi script khác thực thi file nhị phân

Hệ điều hành có thể nạp một **file nhị phân thực thi hợp lệ** dựa trên bit `x` mà không cần chương trình ở không gian người dùng mở file đó theo cùng cách shell mở script văn bản. Với script dùng shebang, sau bước thực thi hệ điều hành, **interpreter thường phải mở và đọc nội dung script**.

Vì vậy, một script có bit `x` nhưng không có quyền đọc đối với tài khoản chạy **có thể vẫn không thực thi thành công**. Đừng diễn giải việc file nhị phân có thể chạy trong một cấu hình quyền nào đó là bằng chứng script văn bản cũng có thể.

## 2. Đọc kết quả `ls -l`: ba bộ `rwx`

Ví dụ giả định:

```bash
ls -l ./hello.sh
```

Đầu ra có thể trông như:

```text
-rwxr-x--- 1 alice devteam 156 Dec  4 09:00 hello.sh
```

Phần quyền `-rwxr-x---` có ý nghĩa:

```text
-  rwx   r-x   ---
│   │    │     └── other (người dùng ngoài owner và group phù hợp)
│   │    └──────── group (nhóm sở hữu file hoặc quyền ACL có hiệu lực)
│   └───────────── owner (chủ sở hữu file)
└───────────────── loại mục: '-' là file thường
```

Trong ví dụ, chủ sở hữu có `rwx`, nhóm có `r-x` và những người dùng khác không có ba quyền cơ bản đó. `alice` là chủ file, `devteam` là nhóm sở hữu. Các hệ thống hỗ trợ ACL có thể hiển thị thêm dấu `+` hoặc chỉ báo khác; khi đó quyền hiệu lực có thể cần xem ACL chi tiết.

### 2.1. Dãy bit bát phân

Bảng quy đổi thường dùng:

| Giá trị | Quyền | Diễn giải |
| ---: | --- | --- |
| 0 | `---` | Không có quyền tương ứng |
| 1 | `--x` | Execute |
| 2 | `-w-` | Write |
| 3 | `-wx` | Write + execute |
| 4 | `r--` | Read |
| 5 | `r-x` | Read + execute |
| 6 | `rw-` | Read + write |
| 7 | `rwx` | Read + write + execute |

Ba chữ số thể hiện **owner–group–other**:

- `644` = `rw-r--r--`: thường phù hợp cho tệp văn bản muốn người khác chỉ đọc.
- `755` = `rwxr-xr-x`: owner đọc/sửa/chạy; nhóm và người khác đọc/chạy.
- `750` = `rwxr-x---`: owner đầy đủ, group đọc/chạy, other không có quyền.
- `700` = `rwx------`: chỉ owner có quyền cơ bản đọc/sửa/chạy.
- `600` = `rw-------`: owner đọc/sửa, **chưa** có bit execute.
- `777` = `rwxrwxrwx`: mọi nhóm có thể sửa và thực thi, **không nên dùng để chữa lỗi quyền**.

Lưu ý: quyền kiểu số này là **mode bits Unix**, không phải mô tả đầy đủ mô hình ACL của Windows.

## 3. Thực hành với file demo: khi nào cần `chmod u+x`?

Chỉ thực hành trong một thư mục thử nghiệm có thể ghi, không đụng đến script sản xuất. Nội dung ví dụ:

```bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
```

Giả sử đã lưu nội dung đó thành `hello.sh`. Kiểm tra:

```bash
ls -l -- ./hello.sh
```

Nếu tệp có quyền `-rw-r--r--`, thì trong nhiều môi trường:

```bash
bash ./hello.sh
```

có thể in `Hello from Bash` vì Bash chỉ cần đọc nội dung. Nhưng:

```bash
./hello.sh
```

thường bị từ chối `Permission denied` do script chưa có bit execute.

Nếu bạn là owner hoặc có quyền thay đổi mode, bật bit thực thi **chỉ cho owner**:

```bash
chmod u+x -- ./hello.sh
./hello.sh
```

`chmod u+x` giữ nguyên những bit khác và thêm quyền execute cho owner. Đó thường là thao tác tối thiểu hơn `chmod 755` hay `chmod 777`.

### 3.1. Bật và tắt theo nhóm nào?

```bash
chmod u+x -- ./hello.sh      # Cho owner chạy
chmod g+x -- ./hello.sh      # Cho group chạy
chmod o+x -- ./hello.sh      # Cho other chạy
chmod a-x -- ./hello.sh      # Bỏ bit execute ở cả ba nhóm
```

Ở đây `u` = owner/user, `g` = group, `o` = other, `a` = all. `--` bảo vệ tên tệp bắt đầu bằng dấu `-` đối với những phiên bản `chmod` hỗ trợ quy ước kết thúc option.

**Đừng chạy lần lượt các lệnh này trên file thật mà không có mục đích**: ví dụ chúng làm thay đổi permission. Khi thiết kế quyền, hỏi trước: **ai thật sự cần chạy script**? Với script chỉ do tài khoản dịch vụ chạy, thường không cần cấp execute cho toàn bộ other.

### 3.2. Quyền đọc không tự kéo theo quyền thực thi

```text
File mode    bash script.sh            ./script.sh

0644         Thường chạy nếu đọc được   Thường bị từ chối (không có x)
0755         Thường chạy               Thường chạy nếu shebang/interpreter hợp lệ
0700         Owner có thể chạy         Owner có thể chạy
0600         Owner có thể chạy         Thường bị từ chối (không có x)
0111         Thiếu r cho nhiều user    Có x nhưng shell script vẫn có thể lỗi đọc
```

Đây là **bảng mô hình**, không phải bảo đảm tuyệt đối: root/quyền đặc biệt, ACL, mount `noexec`, LSM và việc interpreter mở file có thể làm kết quả thực tế khác.

## 4. Shebang quyết định interpreter khi chạy trực tiếp

Shebang là dòng đầu bắt đầu bằng `#!`:

```bash
#!/usr/bin/env bash

printf 'Running with Bash\n'
```

Khi bạn gọi `./hello.sh` trên hệ hỗ trợ shebang, hệ điều hành sử dụng thông tin ở đầu script để chọn chương trình interpreter. Nếu dùng:

```bash
#!/bin/sh
```

thì script được giao cho `/bin/sh`, có thể là Dash, Bash ở chế độ tương thích hoặc một shell khác tùy hệ. Vì vậy, **mã dùng mảng Bash, `[[ ... ]]`, `shopt` hay `PIPESTATUS` không nên tự giả định hoạt động trong mọi `/bin/sh`**.

### 4.1. `/usr/bin/env bash` và `PATH`

`#!/usr/bin/env bash` thường giúp tìm Bash qua `PATH` thay vì hardcode `/bin/bash`. Nhưng:

1. `/usr/bin/env` phải tồn tại và chạy được ở vị trí đó.
2. `PATH` của tiến trình phải tìm được Bash phù hợp.
3. Nếu `PATH` bị thao túng hoặc khác giữa terminal và CI, interpreter được chọn có thể không như dự kiến.
4. Một số môi trường tối giản/container không có Bash hoặc `env` ở đường dẫn trên.

Vì vậy, `env bash` tăng tính linh hoạt trên những hệ có `/usr/bin/env`, **không phải bảo đảm tính di động cho mọi hệ điều hành**.

### 4.2. `bash script.sh` bỏ qua lựa chọn interpreter của shebang

Khi gọi rõ:

```bash
bash ./hello.sh
```

bạn đã **chọn Bash từ lời gọi**. Nội dung shebang không phải cơ chế chọn interpreter trong trường hợp này; Bash xem dòng `#!...` như một dòng comment thích hợp. Nếu thực thi:

```bash
sh ./hello.sh
```

thì `sh` xử lý mã, dù đầu file ghi `#!/usr/bin/env bash`. Cú pháp Bash-only có thể thất bại.

**Nguyên tắc:** dùng `./script.sh` khi muốn tôn trọng shebang và đã xác nhận quyền thực thi; dùng `bash script.sh` khi chủ động chọn Bash để đọc file. Đừng xem hai kiểu gọi là hoàn toàn tương đương.

## 5. Quyền đi qua thư mục: có `r` trên script vẫn chưa đủ

Muốn mở `/home/alice/tools/hello.sh`, tiến trình phải có quyền **traverse/search (`x`)** đối với **từng thư mục trên đường dẫn** theo cơ chế phân quyền hiện hành.

```text
/                   cần quyền đi qua
└── home/           cần quyền đi qua
    └── alice/      cần quyền đi qua
        └── tools/  cần quyền đi qua
            └── hello.sh  cần quyền đọc hoặc execute theo cách gọi
```

Trên **thư mục**, các ký hiệu quyền không có cùng nghĩa với file thường:

| Bit | Trên file | Trên thư mục |
| --- | --- | --- |
| `r` | Đọc nội dung file | Liệt kê tên entry khi kết hợp các điều kiện phù hợp |
| `w` | Sửa nội dung file | Tạo, xóa, đổi tên entry khi có quyền đi qua và các điều kiện khác |
| `x` | Cho phép thực thi file hợp lệ | **Đi qua/tìm entry theo tên** trong thư mục |

Bạn có thể biết chính xác tên file nhưng **không đi qua được thư mục cha**, nên cả `bash path/to/script.sh` lẫn `./script.sh` đều có thể thất bại. Ngược lại, thư mục có `x` nhưng thiếu `r` có thể cho phép truy cập một tên đã biết mà không cho liệt kê toàn bộ tên entry.

### 5.1. Kiểm tra theo từng cấp

```bash
ls -ld -- /home/alice /home/alice/tools
ls -l -- /home/alice/tools/hello.sh
```

`ls -ld` hiển thị thuộc tính **của chính thư mục**, không liệt kê nội dung bên trong. Nếu đang dùng Linux có công cụ `namei`:

```bash
namei -l -- /home/alice/tools/hello.sh
```

`namei -l` thường giúp xem permission của từng thành phần đường dẫn. Không mặc định nó có sẵn trên macOS, Windows hoặc image container tối giản.

**Cảnh báo:** Nếu không có quyền truy cập một thư mục, chính việc `ls` hoặc `namei` đọc thông tin về file phía dưới cũng có thể báo lỗi. Đó là thông tin chẩn đoán, không phải bằng chứng file đích không tồn tại.

## 6. `source`/`.`: đọc script trong shell hiện tại, không cần execute bit

Trong Bash:

```bash
source ./settings.sh
# hoặc:
. ./settings.sh
```

Cả hai yêu cầu **shell đang chạy** đọc và đánh giá nội dung tệp. Thường chỉ cần quyền đọc file và quyền đi qua thư mục, không cần bit `x` của file script.

Nhưng `source` không giống `bash ./settings.sh`:

| Hành vi | `bash ./script.sh` | `source ./script.sh` |
| --- | --- | --- |
| Tiến trình shell mới | Có | Không, chạy trong shell hiện tại |
| Sửa biến của shell gọi | Không trực tiếp | Có thể |
| Thay đổi thư mục làm việc của caller | Không tồn tại sau khi shell con kết thúc | Có thể tồn tại |
| `exit` trong mã | Kết thúc shell con | Có thể kết thúc **chính shell gọi** |
| Dùng tên hàm/alias được khai báo | Không tự kéo dài sang caller | Có thể làm thay đổi môi trường caller |
| Cần bit `x` trên tệp | Không | Không |
| Cần file đọc được | Có | Có |

Ví dụ an toàn để hiểu phạm vi biến, với tệp `settings.sh`:

```bash
project_mode='development'
```

Nếu `source ./settings.sh` thì `project_mode` được gán trong shell hiện tại. Nếu chạy `bash ./settings.sh`, biến đó được gán trong shell con và **không tự xuất hiện** ở shell cha.

**Nguy cơ bảo mật:** Chỉ `source` file đáng tin cậy vì mọi câu lệnh trong file chạy trong chính shell hiện tại với quyền của tiến trình đó. Không `source` một file do người khác tùy ý chỉnh sửa chỉ để “đọc cấu hình”. Với dữ liệu cấu hình không tin cậy, nên dùng một định dạng dữ liệu và parser chuyên dụng.

### 6.1. Khi gọi file không có shebang

Một script văn bản không có `#!` nhưng có bit execute có thể gặp `Exec format error` khi được yêu cầu thực thi trực tiếp bằng API hệ điều hành. Một số shell có **cơ chế fallback** diễn giải file như shell script trong một số hoàn cảnh, nhưng không được coi đó là hành vi được bảo đảm giữa các công cụ và môi trường.

Với script dự kiến chạy trực tiếp, **viết shebang đúng** và chọn interpreter rõ ràng. Với file chỉ dùng cho `source`, đừng tự giả định nó nên được thực thi như một chương trình độc lập.

## 7. Phân biệt lỗi quyền, lỗi interpreter và lỗi lệnh

Một thông báo `Permission denied` không tự nói chính xác bit nào sai; và một file có mode `755` vẫn có thể không chạy vì interpreter hoặc môi trường.

| Hiện tượng | Khả năng thường gặp | Bước kiểm tra phù hợp |
| --- | --- | --- |
| `./script.sh: Permission denied` | Thiếu bit `x`, thiếu quyền đi qua thư mục, mount `noexec`, ACL/chính sách | Kiểm tra `ls -l`, `ls -ld`, mount/ACL theo quyền được phép |
| `bash script.sh: Permission denied` | Bash không đọc được file hoặc không đi qua được đường dẫn | Kiểm tra `r` của file, `x` của thư mục và ACL |
| `No such file or directory` dù file tồn tại | Đường dẫn interpreter trong shebang sai, CRLF ở shebang, interpreter bị thiếu | Xem shebang và kiểu line ending, đường dẫn interpreter |
| `/usr/bin/env: 'bash': No such file...` | `PATH` không tìm được Bash hoặc tên interpreter có ký tự lạ | Kiểm tra `command -v bash`, môi trường `PATH` và CRLF |
| `Exec format error` | Không có định dạng được kernel nhận hoặc thiếu shebang theo cách gọi | Kiểm tra loại file và dòng đầu |
| `syntax error` sau khi dùng `sh script.sh` | Script dùng cú pháp Bash-only nhưng chạy bằng shell khác | Chạy bằng interpreter dự kiến hoặc sửa script theo POSIX |
| `command not found` khi gõ `script.sh` | Thư mục chứa script không có trong `PATH` hoặc tên sai | Dùng `./script.sh`, không thêm `.` vào `PATH` bừa bãi |
| Chạy được ở local nhưng CI lỗi | Metadata Git, checkout, interpreter, user/mount khác | Kiểm tra mode, shebang và môi trường CI |
| `Operation not permitted` | Có thể liên quan chính sách filesystem/security/ownership | Xác định chính sách và quyền được cấp, không tự tăng quyền |

Thông báo chính xác thay đổi giữa Bash, Dash, Zsh, macOS và ứng dụng gọi. Hãy kết hợp **lệnh đã chạy, stderr, mã thoát** và trạng thái file để tìm nguyên nhân.

### 7.1. Mã thoát thường gặp 126 và 127

Trong nhiều shell POSIX/Bash:

- **`126`:** lệnh được tìm thấy nhưng không thể thực thi theo cách yêu cầu.
- **`127`:** không tìm thấy lệnh.

`126`/`127` là quy ước hữu ích để chẩn đoán, không phải phép chứng minh nguyên nhân duy nhất. Ví dụ thiếu interpreter trong shebang có thể tạo chẩn đoán khác với việc không có file script, tùy shell và môi trường. Một chương trình cũng có thể **chủ động trả** các giá trị đó.

Ví dụ tự kiểm tra mã ngay sau lệnh:

```bash
./hello.sh
code=$?
printf 'Command exit status: %s\n' "$code"
```

Đừng chạy một `printf` khác rồi mới đọc `$?`: lúc đó bạn đọc mã của lệnh sau, không còn của `./hello.sh`.

## 8. `umask` và quyền mặc định khi tạo tệp

Tệp script mới do editor, `touch` hoặc redirection tạo thường **không có execute bit theo mặc định**. Trên nhiều hệ Unix, một chương trình tạo file thông thường với mode đề nghị `0666`, rồi `umask` loại các bit bị chặn.

Ví dụ:

```bash
umask
```

Nếu `umask` là `022` thì, với chương trình tạo file mode `0666`:

```text
Mode đề nghị: 0666  (rw-rw-rw-)
Umask:       0022
Mode hiệu lực:0644  (rw-r--r--)
```

Một thư mục thường được tạo với mode đề nghị `0777` trước khi áp dụng `umask`, dẫn đến `0755` ở ví dụ này. Đây là **mô hình thông thường**, không bảo đảm mọi ứng dụng/mount/filesystem đều tạo file chính xác như vậy.

### 8.1. Vì sao `chmod u+x` thường là bước riêng?

Tạo file mới từ editor hoặc `cat > file.sh` không có nghĩa người dùng đã cho phép thực thi nội dung. Bật `u+x` là một **quyết định rõ ràng** của người sở hữu script.

```bash
chmod u+x -- ./hello.sh
```

Đừng giải quyết bằng cách đặt `umask 000` hoặc `chmod 777`. Chúng có thể mở quyền **ghi** không cần thiết cho những người không nên chỉnh script, tạo rủi ro thay đổi mã được chạy bởi người dùng khác hoặc tài khoản dịch vụ.

### 8.2. Chủ sở hữu thay đổi mode, không phải mọi người đọc file

Trong mô hình Unix, quyền đổi mode bằng `chmod` thường thuộc về **owner** hoặc tiến trình có đặc quyền phù hợp. Một người chỉ có quyền đọc/execute file không tự được phép `chmod` nó. Nếu `chmod` báo `Operation not permitted`, cần xác minh ownership và chính sách filesystem thay vì gọi `sudo` theo phản xạ.

Trên tệp được quản lý bởi tổ chức hoặc cấu hình hệ thống, hãy dùng quy trình cấp quyền chính thức. Không sửa ownership/chmod đệ quy toàn dự án chỉ để chạy một file script.

## 9. Line ending và encoding: quyền đúng nhưng shebang vẫn lỗi

Script được soạn trên Windows rồi chạy trên Linux có thể chứa **CRLF** (`\r\n`) thay vì **LF** (`\n`). Nếu ký tự `\r` nằm ở cuối shebang, hệ thống hoặc `env` có thể nhận tên interpreter chứa ký tự lạ:

```text
#!/usr/bin/env bash\r\n
                  ^
            ký tự CR ngoài dự kiến
```

Từ đó, `./hello.sh` có thể báo kiểu:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

Trong khi `bash ./hello.sh` có thể không mắc **đúng lỗi chọn interpreter ở shebang**, vì Bash đã được người gọi chọn trước; tuy vậy **CRLF trong phần thân script vẫn có thể gây lỗi cú pháp hoặc tham số**.

### 9.1. Kiểm tra file có CRLF hay không

Trong nhiều môi trường Unix có tiện ích `file`:

```bash
file ./hello.sh
```

Hoặc kiểm tra dòng đầu với công cụ hiển thị ký tự điều khiển:

```bash
sed -n '1p' ./hello.sh | od -An -tx1
```

Nếu cuối dòng đầu có các byte `0d 0a` thì đó là CRLF; chỉ `0a` là LF. `file` và `od` có thể không sẵn trong image tối giản; đây là các lựa chọn quan sát, không phải điều kiện bắt buộc của script.

Khi đã xác nhận file **nên dùng LF**, chuyển đổi bằng editor hoặc công cụ phù hợp rồi kiểm tra lại. Không tự thay newline trong dữ liệu nhị phân hay file cần giữ CRLF theo giao thức.

### 9.2. BOM trước shebang

Một số editor có thể thêm **UTF-8 BOM** ở đầu file (byte `EF BB BF`). Với shebang truyền thống trên Unix, hai ký tự `#!` cần xuất hiện **ngay ở đầu file**; BOM đứng trước chúng có thể khiến cơ chế nhận biết shebang không hoạt động như dự kiến.

Mẫu ổn định cho shell script Unix là **UTF-8 không BOM** và **LF**, trong trường hợp môi trường dự kiến nhận UTF-8. Tuy vậy, những yêu cầu về encoding và newline vẫn phải tuân theo công cụ build hoặc hệ thống mục tiêu.

## 10. Mount `noexec`: bit `x` không phải quyền quyết định cuối cùng

Một filesystem có thể được mount với tùy chọn **`noexec`**, ngăn thực thi chương trình từ vùng mount ấy theo cơ chế nhất định. Trong trường hợp đó, file có mode `755` vẫn có thể bị chặn khi gọi:

```bash
./hello.sh
```

Trên một số hệ, vì interpreter là chương trình được thực thi ở nơi khác, câu:

```bash
bash ./hello.sh
```

có thể vẫn hoạt động nếu Bash **đọc** nội dung script từ vùng mount `noexec`. Đây là khác biệt giữa **yêu cầu thực thi một file trên mount** và **đọc dữ liệu từ file bằng interpreter**.

**Cảnh báo bảo mật:** Điều này không có nghĩa `noexec` là biện pháp đủ để ngăn mọi cách diễn giải mã từ một nguồn không tin cậy. Ngược lại, không dùng `bash script.sh` như cách tự ý vượt chính sách của tổ chức. Những cơ chế như SELinux, AppArmor, sandbox/container policy và quyền filesystem khác có thể đặt thêm hạn chế.

### 10.1. Kiểm tra mount theo hệ điều hành

Trên Linux có thể xem thông tin mount:

```bash
findmnt -T ./hello.sh -o TARGET,OPTIONS
```

`findmnt` thường thuộc môi trường Linux có util-linux; không có mặt mặc định trên mọi macOS hoặc container. Nếu không có công cụ này, cần tra phương thức quan sát mount của hệ thống đích.

Nếu thấy `noexec`, hỏi quản trị hệ thống hoặc người quản lý container về mục đích policy. **Không tự remount thành `exec`** chỉ để chạy một bài tập.

## 11. POSIX ACL, ownership và cơ chế bảo mật bổ sung

Các bit `rwx` nhìn qua `ls -l` mô tả **lớp quyền cơ bản**, nhưng nhiều filesystem Unix còn có **Access Control List (ACL)** để cấp quyền cụ thể cho người dùng/nhóm.

Một file có thể hiện dấu `+` ở phần mode:

```text
-rwxr-x---+ 1 alice devteam ... deploy.sh
```

Trên Linux có `getfacl`:

```bash
getfacl -- ./deploy.sh
```

Kết quả sẽ cho biết các mục ACL và **mask hiệu lực** nếu có. Không mặc định `getfacl` có sẵn trên mọi nền tảng hoặc filesystem.

### 11.1. Kiểm tra danh tính tiến trình

```bash
id
id -un
```

`id` giúp xem user và các nhóm của tiến trình theo hệ thống. Khi script chạy trong CI, container hay service manager, **user thực thi có thể khác user đăng nhập tương tác**.

Đừng kết luận quyền của một lệnh chỉ từ tên owner trong `ls -l`; còn phải xem người thực thi có thuộc nhóm, có ACL, có quyền qua thư mục và có chính sách hạn chế không.

### 11.2. `test -r` và `test -x` hữu ích nhưng không tuyệt đối

Trong Bash/POSIX shell:

```bash
if [ -r ./hello.sh ]; then
  printf 'Caller appears able to read script\n'
fi

if [ -x ./hello.sh ]; then
  printf 'Caller appears able to execute file\n'
fi
```

Những phép kiểm tra này là **đánh giá khả năng truy cập tại một thời điểm**, không bảo đảm thao tác mở hoặc chạy sau đó thành công. File có thể thay đổi (race condition), interpreter không tồn tại, mount cấm execute hoặc security policy từ chối.

Khi cần chẩn đoán chắc chắn, hãy **thử thao tác dự định và xử lý mã lỗi**, thay vì tin tuyệt đối vào kiểm tra trước.

### 11.3. Tại sao không nên giải quyết bằng `sudo chmod -R 777`?

Lệnh cấp `777` đệ quy có thể làm hàng loạt file và thư mục **ghi được bởi người khác**, kể cả script được một tài khoản có quyền cao hơn chạy sau này. Điều đó có thể tạo đường để thay mã thực thi hoặc sửa dữ liệu.

Giải pháp tốt hơn là xác định file nào cần chạy và **nhóm người nào** phải đọc/chạy nó, sau đó cấp quyền tối thiểu trên đúng file và các thư mục cần thiết. Việc đổi owner/group hoặc mount policy cần theo quy trình quản trị tương ứng.

## 12. Git và executable bit: script chạy được ở máy này, lỗi ở CI

Git trên các hệ hỗ trợ permission kiểu Unix thường lưu trạng thái **file thường không thực thi** hoặc **file thường có executable bit** trong cây Git:

```text
100644  path/to/script.sh    # Không có executable bit trong Git
100755  path/to/script.sh    # Có executable bit trong Git
```

Git **không lưu mọi bit quyền `rwx` đầy đủ** của filesystem. Hai chế độ phổ biến `100644` và `100755` thể hiện chính yếu việc file thường có được đánh dấu executable hay không. Do đó, bạn có thể thay đổi quyền nhóm hoặc other trên máy nhưng Git không ghi lại toàn bộ những khác biệt đó.

### 12.1. Tại sao `chmod +x` ở máy local chưa chắc được CI nhận?

Các khả năng:

- File có `x` ở working tree nhưng thay đổi chưa được ghi vào commit.
- Checkout trên một hệ không bảo toàn executable bit như mong đợi.
- Git config `core.filemode` hoặc filesystem không phát hiện thay đổi mode giống Linux.
- CI runner dùng filesystem/mount hoặc user khác, thiếu các quyền bổ sung.
- Shebang hoặc interpreter không hợp lệ mặc dù bit execute đã đúng.

Khi dùng Git, có thể kiểm tra metadata của file được track bằng:

```bash
git ls-files -s -- path/to/script.sh
```

Ví dụ này **chỉ dùng để đọc metadata** trong repository có track file. Nếu Git hiện `100644` mà pipeline lại yêu cầu `./script.sh`, thay đổi executable bit trong commit có thể là việc cần làm.

### 12.2. Ghi executable bit vào Git khi được phép

Trên môi trường Unix, nếu sở hữu file:

```bash
chmod u+x -- path/to/script.sh
git add -- path/to/script.sh
```

Git thường nhận thay đổi mode. Trong một số môi trường không hỗ trợ phát hiện bit, có thể cập nhật **Git index** một cách có chủ đích:

```bash
git update-index --chmod=+x -- path/to/script.sh
```

`git update-index` **thay đổi trạng thái index**, không chỉ kiểm tra. Chỉ dùng trong repository do bạn quản lý, trên file đã được track, sau khi review ý định và quy trình commit. Đừng chạy nó trên dữ liệu của người khác hoặc thay hàng loạt mode bừa bãi.

### 12.3. `bash script.sh` trong CI: sửa triệu chứng hay quyết định đúng?

Có thể cấu hình CI chạy:

```bash
bash ./scripts/check.sh
```

thay vì:

```bash
./scripts/check.sh
```

Điều này **không cần execute bit trên file script** nhưng **bỏ qua interpreter do shebang chọn**. Với script có ý định chạy qua Bash, đây có thể là lựa chọn rõ ràng. Nhưng nếu shebang là Python, Node hay một shell khác, cố gọi Bash sẽ làm sai cú pháp. Khi dự án cố ý cho phép `./scripts/check.sh`, nên quản lý executable bit trong repository để hành vi đồng nhất.

## 13. Windows và PowerShell: không áp dụng `chmod +x` như Unix

Trên Windows thông thường, quyền tệp dựa vào **NTFS Access Control Lists (ACL)** và các cơ chế bảo mật của hệ thống, không phải ba bộ `rwx` Unix áp dụng nguyên xi cho file `.ps1`.

Một file `deploy.ps1` có thể **đọc được** nhưng không chạy được vì:

- PowerShell **Execution Policy** từ chối tải/chạy script theo chính sách.
- NTFS ACL hoặc chính sách bảo mật của hệ thống hạn chế truy cập.
- File bị đánh dấu tải từ Internet và có yêu cầu chữ ký.
- Phiên PowerShell hiện tại không hỗ trợ cú pháp/phiên bản của script.

Một số môi trường Git Bash/MSYS2/WSL có `chmod`, nhưng ý nghĩa của nó với tệp Windows phụ thuộc lớp compatibility và filesystem.

### 13.1. Cách gọi `.ps1`

Từ PowerShell, nếu file ở thư mục hiện tại:

```powershell
.\deploy.ps1
```

Hoặc chỉ định interpreter khi đã có PowerShell 7:

```powershell
pwsh -NoProfile -File .\deploy.ps1
```

Windows PowerShell 5.1 dùng executable `powershell.exe`. `-File` yêu cầu interpreter xử lý script, **không tự bỏ qua ACL, Execution Policy hay chính sách hệ thống khác**.

Nếu chỉ gõ `deploy.ps1` mà PowerShell báo không tìm thấy, một nguyên nhân là **thư mục hiện tại không nằm trong command search path**. Dùng `.\deploy.ps1` để chỉ rõ vị trí file; đây là lỗi **command lookup**, không nhất thiết là file thiếu quyền.

### 13.2. Xem ACL của file

```powershell
Get-Acl -LiteralPath '.\deploy.ps1' |
    Format-List Owner, AccessToString

icacls '.\deploy.ps1'
```

Các lệnh giúp xem owner và ACE trên Windows. Hiệu lực còn phụ thuộc nhóm, deny entries, inheritance, thư mục cha và ngữ cảnh tiến trình. **Đừng suy toàn bộ quyền hiệu lực từ một ACE riêng lẻ**.

Kiểm tra file có nhận biết được không:

```powershell
Test-Path -LiteralPath '.\deploy.ps1' -PathType Leaf
```

`Test-Path` **không chứng minh script sẽ chạy được**. Nó cũng không ngăn file/quyền thay đổi giữa lúc kiểm tra và lúc sử dụng.

## 14. PowerShell Execution Policy khác quyền đọc file

Execution Policy đặt **quy tắc tải/chạy script** trong những môi trường PowerShell nhất định, đặc biệt trên Windows. Nó **không phải ACL** và **không phải một ranh giới bảo mật tuyệt đối** ngăn mọi hình thức chạy mã.

```powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
```

`-List` có thể hiển thị các phạm vi Group Policy, Process, CurrentUser và LocalMachine. Phạm vi có độ ưu tiên cao hơn có thể khiến cài đặt ở phạm vi thấp hơn không còn hiệu lực.

### 14.1. Đọc được nhưng không được phép chạy

```powershell
Get-Content -LiteralPath '.\deploy.ps1'

# Thao tác khác: yêu cầu thực thi script.
.\deploy.ps1
```

Lệnh đọc có thể thành công, trong khi lệnh chạy bị từ chối bởi chính sách. **Không dùng `chmod 777` hoặc tắt mọi policy như phản xạ khi gặp lỗi này**.

| Chính sách trên Windows | Ý nghĩa tổng quan |
| --- | --- |
| `Restricted` | Hạn chế chạy script theo các quy tắc PowerShell |
| `RemoteSigned` | Một số script được nhận diện có nguồn từ xa phải có chữ ký phù hợp |
| `AllSigned` | Yêu cầu chữ ký theo phạm vi áp dụng |
| `Unrestricted` | Ít hạn chế hơn nhưng không đồng nghĩa bỏ mọi cảnh báo/kiểm soát |
| `Bypass` | Giảm hạn chế từ Execution Policy, **không** cấp quyền NTFS hay vượt mọi lớp bảo mật |

PowerShell trên macOS/Linux **không áp dụng cơ chế Execution Policy giống trên Windows**. Đừng sao chép quy trình thay đổi policy Windows sang môi trường khác.

### 14.2. Nguồn tải xuống và chữ ký

Có thể kiểm tra chữ ký Authenticode của một script trên hệ hỗ trợ:

```powershell
Get-AuthenticodeSignature -LiteralPath '.\deploy.ps1' |
    Format-List Status, SignerCertificate
```

Chữ ký phù hợp giúp xác minh những thuộc tính liên quan đến người ký/tính toàn vẹn, **không tự bảo đảm nội dung script không có tác hại**. Trước khi cân nhắc thay đổi chính sách hoặc gỡ đánh dấu nguồn tải, xác minh nguồn gốc, mục đích và quy trình được phép của tổ chức. Không xem `Set-ExecutionPolicy Bypass` là biện pháp khắc phục mặc định.

## 15. CMD, `.cmd`/`.bat` và khác biệt với `.ps1`

Trên Windows, file `.cmd` hoặc `.bat` thường được xử lý bởi **Command Prompt** (`cmd.exe`), không dùng Unix execute bit như cách hệ thống Linux quyết định chạy file.

Ví dụ từ PowerShell:

```powershell
.\build.cmd
```

Từ CMD:

```bat
build.cmd
```

Việc phân giải lệnh còn liên quan đến `PATH` và `PATHEXT`. Nhưng **tìm được tên lệnh** và **được phép truy cập/chạy file** là hai việc khác nhau; ACL hoặc kiểm soát bảo mật có thể chặn.

### 15.1. Đừng nhầm interpreter của tệp

```powershell
# Gọi PowerShell script bằng PowerShell:
pwsh -NoProfile -File .\deploy.ps1
```

`pwsh` phải tồn tại. Trên hệ chỉ có Windows PowerShell, dùng `powershell.exe` theo cách được hỗ trợ:

```powershell
powershell.exe -NoProfile -File .\deploy.ps1
```

Không gọi `cmd /c deploy.ps1` rồi mặc định CMD hiểu cú pháp PowerShell. Tương tự, `bash deploy.ps1` không phải cách chuyển script PowerShell thành Bash.

## 16. WSL, Git Bash và tệp ở filesystem Windows

Khi WSL truy cập tệp trên Windows qua đường dẫn như `/mnt/c`, biểu diễn quyền có thể phụ thuộc **DrvFs, metadata mount, Windows ACL và cấu hình WSL**.

Ví dụ chỉ kiểm tra, nếu chạy trong WSL:

```bash
ls -l /mnt/c/Projects/hello.sh
```

Không nên suy rằng ba bộ `rwx` hiển thị trên mount Windows luôn tương đương trực tiếp với quyền NTFS của mọi tài khoản Windows. Cũng đừng mặc định `chmod u+x` trên `/mnt/c` chắc chắn tạo ra executable bit được Git/CI Linux ghi nhận như trên filesystem Linux thực.

### 16.1. Cách giảm khác biệt giữa máy local và CI

1. Viết script Unix bằng **LF** và encoding đã thống nhất.
2. Ghi **executable bit trong commit** nếu workflow dùng `./script.sh`.
3. Chọn rõ `#!/usr/bin/env bash` hoặc `bash script.sh` theo hợp đồng.
4. Kiểm tra mode file và quyền thư mục **trên runner/container thực tế**.
5. Đừng trông chờ cấu hình quyền giả lập trên một máy Windows tạo cùng hành vi ở mọi Linux container.

Khi chạy qua WSL, Git Bash hay CI, `PATH`, nguồn interpreter, chính sách filesystem và đường dẫn đều có thể khác nhau. Một kịch bản chạy được ở máy cá nhân **không đủ chứng minh** sẽ chạy được trên runner.

## 17. An toàn: script nào được phép ghi? Ai được phép chạy?

Một script được bảo vệ tốt không chỉ có bit execute phù hợp, mà còn **không dễ bị người không tin cậy sửa nội dung**. Nếu tài khoản dịch vụ có quyền cao chạy một script do nhiều người cùng ghi được, nguy cơ không nằm ở quyền chạy mà ở khả năng **thay mã được chạy**.

Ví dụ rủi ro với mode:

```text
-rwxrwxrwx  shared-deploy.sh
```

`777` cho phép cả other ghi/sửa script. Đây thường là cấu hình **quá rộng** đối với script vận hành. Mode `750` hoặc `700` có thể phù hợp hơn tùy yêu cầu chia sẻ và nhóm triển khai. Nhưng không có một mode số đúng cho mọi kịch bản; còn phải xét ACL, ownership và thư mục chứa file.

### 17.1. Quyền write trên thư mục cũng quan trọng

Ngay cả khi file script **không được sửa trực tiếp**, người có quyền **ghi và đi qua thư mục chứa file** có thể có khả năng đổi tên/xóa/thay thế entry tùy sticky bit, ACL và chính sách filesystem. Vì vậy, bảo vệ script quan trọng phải xét **cả thư mục cha**, không chỉ file.

Chú ý: quyền xóa/đổi tên một file trên Unix thường chịu ảnh hưởng mạnh từ **quyền thư mục chứa file**, không chỉ bit `w` của chính file. Đây là nguyên nhân script trong thư mục dùng chung có thể rủi ro dù `ls -l script.sh` trông hạn chế.

### 17.2. Không dựa vào setuid shell script

Trên nhiều Unix/Linux, setuid/setgid bit trên **shell script** không được xử lý như một cách nâng đặc quyền tin cậy vì rủi ro bảo mật. Không viết hướng dẫn “`chmod u+s script.sh` để script chạy với quyền root” và không dùng nó làm mô hình phân quyền cho automation.

Nếu một tác vụ cần quyền đặc biệt, hãy dùng cơ chế ủy quyền/điều phối được tổ chức chấp thuận (service manager, tài khoản dịch vụ, lệnh được phê duyệt, công cụ có kiểm soát), và giữ script cùng các dependency ở vị trí được quản lý chặt.

### 17.3. Kiểm tra nội dung trước khi cấp quyền chạy

Trước khi cấp execute cho script tải từ bên ngoài hoặc một file chưa rõ nguồn:

- Xác minh **nguồn gốc, owner, lịch sử commit hoặc chữ ký** khi có quy trình tương ứng.
- Đọc những thao tác quan trọng, đặc biệt `rm`, ghi đè file, thay `PATH`, `curl|sh` và lệnh có quyền cao.
- Kiểm tra interpreter được chọn và dependency được gọi bằng đường dẫn/`PATH` nào.
- Không coi `chmod u+x` là thao tác bảo mật hoặc phê duyệt nội dung.
- Thử ở môi trường sandbox dùng dữ liệu không nhạy cảm trước khi đưa vào CI production.

**Quyền thực thi là điều kiện kỹ thuật, không phải sự bảo đảm rằng script đáng tin cậy.**

## 18. Quy trình chẩn đoán khi script không chạy

Khi gặp lỗi, đừng lập tức cấp `777` hoặc chạy bằng `sudo`. Hãy xác định **phương thức gọi** và **lớp kiểm soát đang từ chối**.

### 18.1. Trên Bash/Linux/macOS

Thử các bước **chỉ đọc thông tin** trước khi thay đổi permission:

```bash
pwd
id
ls -ld .
ls -l ./hello.sh

# Xem dòng shebang nếu có quyền đọc:
sed -n '1p' ./hello.sh

# Xem Bash được tìm thấy từ PATH:
command -v bash
```

Sau đó phân loại:

1. File có tồn tại đúng đường dẫn? `./hello.sh` khác với gõ `hello.sh` theo tìm kiếm `PATH`.
2. Bạn đang gọi **`./hello.sh`**, **`bash hello.sh`** hay **`source hello.sh`**?
3. Nếu gọi trực tiếp, bit `x` có hiệu lực cho user/group hiện tại không?
4. Nếu interpreter cần đọc file, quyền `r` có hiệu lực không?
5. Từng thư mục cha có cho phép traverse (`x`) không?
6. Shebang có đúng ở byte đầu, dùng LF, và interpreter có tồn tại không?
7. File nằm trên mount `noexec`, ACL hoặc môi trường có chính sách bổ sung không?
8. Stderr và mã thoát cụ thể là gì?

Khi kiểm tra `bash -n`:

```bash
bash -n ./hello.sh
```

`bash -n` đọc và **kiểm tra cú pháp Bash** mà không thực thi logic thông thường của script. Nếu chạy thành công, nó giúp phân biệt lỗi cú pháp với một số lỗi quyền/đường dẫn, **nhưng không chứng minh script sẽ chạy thành công**, bởi nội dung còn phụ thuộc input, quyền gọi chương trình con, filesystem và runtime.

### 18.2. Trên PowerShell/Windows

Một trình tự quan sát:

```powershell
Get-Location
$PSVersionTable.PSVersion
Test-Path -LiteralPath '.\deploy.ps1' -PathType Leaf
Get-ExecutionPolicy -List
Get-Acl -LiteralPath '.\deploy.ps1' |
    Format-List Owner, AccessToString
```

Sau đó xác định:

1. File đang được gọi bằng `.\deploy.ps1` hay từ một đường dẫn khác?
2. Tài khoản chạy là tài khoản tương tác, service account hay CI runner?
3. Lỗi là **đường dẫn không tìm thấy**, **quyền truy cập**, **Execution Policy**, **chữ ký** hay **cú pháp PowerShell**?
4. Runtime là Windows PowerShell 5.1 hay PowerShell 7+?
5. Script có quyền ghi thay đổi hệ thống, hay chỉ cần đọc? Đã cấp đúng phạm vi chưa?

Không tắt chính sách bảo vệ chỉ vì script chưa chạy được; hãy xác định cơ chế thực sự gây lỗi và giải quyết theo quyền được cấp.

## 19. Mẫu script Bash tự kiểm tra điều kiện trước khi chạy

Giả sử một CI job được thiết kế để thực thi `./scripts/check.sh` như một chương trình. Có thể đặt logic preflight trong **một script điều phối**:

```bash
#!/usr/bin/env bash
set -o pipefail

script_path='./scripts/check.sh'

if [[ ! -f "$script_path" ]]; then
  printf 'ERROR: script file is missing: %s\n' "$script_path" >&2
  exit 2
fi

if [[ ! -r "$script_path" ]]; then
  printf 'ERROR: script is not readable: %s\n' "$script_path" >&2
  exit 3
fi

if [[ ! -x "$script_path" ]]; then
  printf 'ERROR: script is not executable: %s\n' "$script_path" >&2
  exit 4
fi

if "$script_path"; then
  printf 'Script finished successfully\n'
else
  code=$?
  printf 'ERROR: script failed with exit status %d\n' "$code" >&2
  exit "$code"
fi
```

Đây là **mẫu thiết kế**: file `./scripts/check.sh` phải tồn tại và chỉ nên được chạy khi đã được kiểm tra/cho phép. Không sao chép nguyên mẫu để chạy một script chưa rõ nội dung.

**Ý nghĩa:**

- `-f` loại bỏ trường hợp đường dẫn là một thư mục; khi cần hỗ trợ symlink, phải xác định hành vi mong muốn.
- `-r` và `-x` giúp tạo thông báo lỗi sớm, nhưng **không bảo đảm** kernel/interpreter sẽ cho thực thi.
- `"$script_path"` giữ đúng một đối số đường dẫn ngay cả khi tên có dấu cách.
- `if ...; then ... else code=$?` giữ mã thoát gốc trong nhánh lỗi.
- `set -o pipefail` chỉ ảnh hưởng các **pipeline** có trong script; nó không thay cho kiểm tra permission ở đây.

### 19.1. Nếu workflow chủ đích gọi bằng `bash script.sh`

Khi script phải chạy qua Bash, có thể thay kiểm tra `-x` bằng chỉ kiểm tra `-r` và sau đó gọi:

```bash
bash "$script_path"
```

Tuy nhiên, điều này **thay đổi hợp đồng interpreter**: lệnh không dùng shebang để lựa chọn interpreter. Nếu file chứa Python, PowerShell hoặc Bash-incompatible syntax, nó sẽ không hoạt động đúng. Không xem đây là cách lách một chính sách thực thi bắt buộc của môi trường.

### 19.2. Kiểm tra là cần thiết, nhưng bắt lỗi thực tế mới là quyết định cuối

Giữa `[[ -r "$script_path" ]]` và thao tác chạy, người khác hoặc một hệ thống có thể thay file, sửa ACL hoặc làm filesystem mất khả dụng. Tình huống này gọi là **time-of-check to time-of-use (TOCTOU)**.

Với tác vụ nhạy cảm, áp dụng thêm kiểm soát về file owner, vùng deploy đáng tin, tính toàn vẹn artifact, khóa phiên bản hoặc runtime isolation theo yêu cầu; đừng chỉ dựa vào `-r`/`-x` để bảo đảm an toàn.


## 20. Bài thực hành: phân biệt quyền đọc và quyền thực thi

Các bài dưới đây dành cho **một thư mục thử nghiệm mới**, không thao tác lên script production. Nếu bạn đang ở Bash trên một hệ Unix hỗ trợ `mktemp`, có thể tạo demo như sau:

```bash
demo_dir=$(mktemp -d)
printf 'Demo directory: %s\n' "$demo_dir"

cat > "$demo_dir/hello.sh" <<'SCRIPT'
#!/usr/bin/env bash
printf 'Hello from a demo script\n'
SCRIPT

ls -l "$demo_dir/hello.sh"
```

`mktemp -d` tạo thư mục tạm có tên riêng; đường dẫn được giữ trong `demo_dir`. Chỉ thực hành khi đây là môi trường cá nhân/sandbox bạn có quyền thay đổi. Không tự đổi quyền của toàn bộ `/tmp` hoặc file của người khác.

### Bài A — Vì sao `bash file.sh` chạy được trước khi cấp `x`?

```bash
chmod 600 "$demo_dir/hello.sh"
bash "$demo_dir/hello.sh"
```

**Đáp án:** `600` cấp owner quyền đọc/ghi nhưng không cấp execute. Bạn đang **thực thi Bash**, Bash đọc mã trong file, nên thường vẫn in thông báo nếu bạn là owner và thư mục đi qua được.

### Bài B — Cùng file đó có chạy trực tiếp được không?

```bash
"$demo_dir/hello.sh"
printf 'exit code: %s\n' "$?"
```

**Đáp án:** Với owner và mode `600`, thường gặp `Permission denied` khi thực thi trực tiếp vì thiếu bit `x`; mã thoát của shell thường thuộc nhóm lỗi không thể thực thi (thường là `126`). Không suy mã cố định cho mọi shell/hệ điều hành.

### Bài C — Chỉ cấp quyền thực thi cho owner

```bash
chmod u+x "$demo_dir/hello.sh"
ls -l "$demo_dir/hello.sh"
"$demo_dir/hello.sh"
```

**Đáp án:** Khi bắt đầu từ `600`, `chmod u+x` thường tạo `700` và script chạy trực tiếp nếu shebang và interpreter hợp lệ. Lệnh này không cấp thêm quyền cho group/other.

### Bài D — Quyền của file và thư mục có cùng ý nghĩa không?

Giả sử bạn có quyền đọc file script nhưng không có quyền **đi qua** một thư mục cha.

**Đáp án:** File vẫn có thể không mở/chạy được vì cần `x` trên **từng thư mục đường dẫn**. `r` trên thư mục chủ yếu cho phép liệt kê tên, trong khi `x` cho phép tìm/traverse entry đã biết. Không chỉnh quyền thư mục của người khác để thử điều này.

### Bài E — `chmod u+x` có cấp quyền đọc không?

Giả sử file có mode `100` cho owner (chỉ execute). Bạn thực hiện:

```bash
chmod u+x ./example.sh
```

**Đáp án:** Không. `u+x` chỉ thêm quyền `x`, không thêm `r`. Với shell script, interpreter còn cần đọc nội dung, nên một file chỉ execute nhưng không read vẫn có thể không chạy bằng tài khoản thường. Ví dụ chỉ phân tích, **không cần tạo file mode `100`**.

### Bài F — `source` khác chạy Bash con thế nào?

Tệp `settings.sh` chứa:

```bash
project_name='demo'
```

Chạy:

```bash
bash ./settings.sh
printf '%s\n' "$project_name"
```

rồi so với:

```bash
source ./settings.sh
printf '%s\n' "$project_name"
```

**Đáp án:** `bash ./settings.sh` chạy trong shell con, nên không tự sửa biến ở shell cha. `source` đọc và thực thi ngay trong shell hiện tại, có thể thay đổi biến của caller. Cả hai thường cần quyền đọc nhưng không cần execute bit của file. Trong ví dụ, đừng dùng tên biến trùng với biến đang có trong terminal thật khi thử, hoặc chạy trong một shell sandbox.


### Bài G — Shebang và interpreter được chọn

File `tool.sh` có nội dung:

```bash
#!/usr/bin/env bash
items=(apple banana)
printf 'first=%s\n' "${items[0]}"
```

Hai cách gọi:

```bash
./tool.sh
sh ./tool.sh
```

**Đáp án:** `./tool.sh` dùng interpreter do shebang chọn nếu file có execute bit và các điều kiện hệ thống cho phép. `sh ./tool.sh` **chủ động chọn `sh`**, bỏ qua lựa chọn interpreter trong shebang; nếu `sh` không hỗ trợ mảng Bash, script có thể báo lỗi cú pháp. Không giả định mọi `/bin/sh` đều là Bash.

### Bài H — Khi script báo thiếu interpreter

Một file có mode `755` và dòng đầu:

```text
#!/invalid/location/bash
```

**Câu hỏi:** `chmod 777` có giải quyết được không?

**Đáp án:** Không. Vấn đề là đường dẫn interpreter trong shebang không hợp lệ; tăng quyền của script không tạo ra interpreter. Cần sửa shebang cho đúng môi trường, xác minh đường dẫn và chạy với interpreter phù hợp.

### Bài I — CRLF và `/usr/bin/env bash`

Script được chuyển từ Windows có dòng shebang kết thúc bằng byte `0d 0a`. Nó báo:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

**Đáp án:** `env` có thể nhận tên `bash` kèm CR và không tìm thấy executable tương ứng. Chuyển file văn bản sang newline LF theo quy chuẩn dự án. Đừng nhầm lỗi này với thiếu bit execute; cũng cần xem BOM và encoding.

### Bài J — Quyền trong Git khác quyền trên working tree

`git ls-files -s -- scripts/check.sh` báo mode `100644`, nhưng trên máy bạn đã từng chạy `chmod u+x` mà chưa ghi thay đổi vào commit.

**Đáp án:** CI có thể checkout bản `100644` và không cho gọi `./scripts/check.sh`. Nếu workflow yêu cầu gọi trực tiếp, cần **ghi executable bit vào Git** bằng quy trình được phép. Nếu workflow có chủ đích dùng `bash scripts/check.sh`, hãy ghi rõ interpreter và không giả định shebang tự quyết định.

### Bài K — PowerShell đọc được nhưng không chạy được

```powershell
Get-Content -LiteralPath '.\deploy.ps1'
.\deploy.ps1
```

Lệnh đầu thành công, lệnh thứ hai báo script bị chặn bởi chính sách.

**Đáp án:** Đây là dấu hiệu cần kiểm tra **Execution Policy/chữ ký/nguồn script**, không phải bằng chứng rằng NTFS không cấp quyền đọc. Dùng `Get-ExecutionPolicy -List` để xem chính sách; thực hiện sửa theo chính sách được phê duyệt, không mặc định dùng `Bypass`.

### Bài L — `noexec` có phải lỗi `chmod`?

Một script `755` nằm trong vùng mount `noexec`. Lệnh `./tool.sh` bị từ chối.

**Đáp án:** Bit execute của file không phải yếu tố duy nhất. Mount `noexec` có thể ngăn yêu cầu thực thi file. `bash tool.sh` trong một số môi trường có thể đọc/chạy mã vì thực thi Bash ở nơi khác, **nhưng không nên dùng nó để vượt chính sách**. Hãy xác minh mục đích mount và runtime được phép.

### Bài M — Vì sao mode `777` có thể nguy hiểm?

Một script triển khai được tài khoản dịch vụ đặc quyền chạy định kỳ, nhưng quyền là `rwxrwxrwx`.

**Đáp án:** Người dùng không đáng tin có thể có quyền **sửa nội dung**, khiến tài khoản dịch vụ thực thi mã đã bị thay thế. Cấp execute rộng không sửa lỗi interpreter; hãy thiết kế ACL/ownership/thư mục và mode tối thiểu theo chính sách.

### Bài N — File tồn tại và có `x` thì chắc chắn chạy được không?

```bash
if [ -x ./hello.sh ]; then
  printf 'Executable test passed\n'
fi
```

**Đáp án:** Không. `-x` chỉ là một phần đánh giá quyền tại thời điểm kiểm tra. File có thể thiếu shebang, interpreter không có, không đọc được mã, bị mount `noexec` hoặc chịu policy bổ sung. Cần thử thao tác thực và kiểm tra stderr/mã thoát.

### Bài O — Dùng `sudo` để “chữa Permission denied”?

Một script không có execute bit; đồng nghiệp đề xuất chạy `sudo ./hello.sh`.

**Đáp án:** Không nên. `sudo` đổi ngữ cảnh quyền và tăng rủi ro, trong khi nguyên nhân có thể chỉ là thiếu bit `u+x` hoặc lời gọi sai interpreter. Nếu script chứa mã chưa xác minh, chạy với quyền cao còn nguy hiểm hơn. Hãy tìm nguyên nhân và xin cấp quyền đúng theo quy trình, không tăng đặc quyền theo phản xạ.


## 21. Câu hỏi tự kiểm tra

1. **Quyền `r` trên file script cho phép gì?** Cho phép tiến trình đọc nội dung file theo các điều kiện truy cập áp dụng.
2. **Quyền `x` trên file script cho phép gì?** Cho phép yêu cầu hệ điều hành thực thi file theo cơ chế phù hợp; không bảo đảm script hoặc interpreter hợp lệ.
3. **Vì sao `bash ./script.sh` có thể chạy với mode `644`?** Người gọi thực thi Bash và Bash chỉ cần đọc file mã; file script không cần bit execute cho cách gọi này.
4. **Vì sao `./script.sh` thường không chạy với mode `644`?** File không có bit `x` cho người thực thi.
5. **Một shell script mode `111` có chắc chạy được không?** Không; interpreter còn phải đọc được nội dung, và còn các điều kiện khác.
6. **Mode `750` nghĩa là gì?** Owner có `rwx`, group có `r-x`, other không có quyền cơ bản.
7. **`chmod u+x` khác `chmod 777` thế nào?** `u+x` chỉ thêm execute cho owner, còn `777` mở read/write/execute cho cả ba nhóm.
8. **Bit `x` trên một thư mục có nghĩa gì?** Cho phép đi qua/tìm entry theo tên, không phải thực thi thư mục như một chương trình.
9. **Vì sao file readable nhưng vẫn không mở được?** Có thể thiếu quyền traverse trên thư mục cha, ACL/policy khác hoặc file đã thay đổi.
10. **Shebang được dùng khi nào?** Khi hệ thống nhận diện script được yêu cầu thực thi trực tiếp theo cơ chế hỗ trợ shebang.
11. **`bash script.sh` có dùng shebang để chọn Bash không?** Không; caller đã chọn Bash bằng chính lệnh đó.
12. **`sh script.sh` có bảo đảm cú pháp Bash hoạt động không?** Không; `sh` có thể là shell khác.
13. **`source ./script.sh` chạy trong shell nào?** Shell hiện tại; có thể thay đổi biến, hàm và thư mục của caller.
14. **`source` cần bit `x` trên script không?** Thông thường không, vì nó đọc nội dung, nhưng cần file đọc được.
15. **Mã `126` thường gợi ý gì?** Lệnh được tìm thấy nhưng không thể thực thi theo cách được yêu cầu.
16. **Mã `127` thường gợi ý gì?** Không tìm thấy lệnh theo quy tắc command lookup.
17. **`umask 022` thường tạo mode gì cho file đề nghị `0666`?** `0644`.
18. **Vì sao `chmod 777` thường không phải cách sửa lỗi tốt?** Nó cấp cả quyền ghi cho nhóm người không cần thiết, tăng nguy cơ sửa mã.
19. **CRLF có thể gây lỗi gì ở shebang Unix?** Interpreter có thể bị đọc kèm ký tự CR và không tìm được.
20. **UTF-8 BOM trước `#!` có thể gây vấn đề gì?** Khiến shebang không còn ở ngay đầu file theo định dạng kernel mong đợi.
21. **Mount `noexec` ảnh hưởng thế nào?** Có thể cấm thực thi file từ mount dù mode có `x`.
22. **`ls -l` có đủ mô tả mọi quyền Unix không?** Không; ACL, mount, LSM, danh tính tiến trình và quyền thư mục còn quan trọng.
23. **Git mode `100755` biểu thị gì?** File thường được track có executable bit trong metadata Git.
24. **Git mode `100644` biểu thị gì?** File thường được track không có executable bit trong metadata Git.
25. **Trên Windows, NTFS ACL và PowerShell Execution Policy có giống nhau không?** Không; ACL là cơ chế kiểm soát truy cập file, Execution Policy là quy tắc tải/chạy script PowerShell.
26. **`Get-Content script.ps1` thành công có chứng minh `.\script.ps1` sẽ chạy không?** Không.
27. **`pwsh -File script.ps1` có bỏ qua mọi cơ chế bảo mật không?** Không; nó chỉ chọn interpreter và phương thức mở script.
28. **Có thể tự động dùng `sudo` khi gặp `Permission denied` không?** Không; cần tìm nguyên nhân và chỉ tăng quyền theo quy trình được phép.
29. **Vì sao script trong thư mục ghi chung vẫn có rủi ro?** Người khác có thể thay entry hoặc nội dung tùy quyền thư mục/ACL, dù quyền trên file trông hạn chế.
30. **Cách chẩn đoán đáng tin nhất là gì?** Xác định kiểu gọi, danh tính tiến trình, quyền file/thư mục, interpreter, filesystem policy và stderr/mã thoát của thao tác thật.

## 22. Checklist trước khi chia sẻ hoặc triển khai script

- [ ] Đã xác định script dùng interpreter nào và cú pháp của nó có tương thích không?
- [ ] Nếu chạy trực tiếp bằng `./script.sh`, file có shebang hợp lệ và executable bit phù hợp?
- [ ] Nếu gọi `bash script.sh`, đã hiểu cách này chọn Bash **thay vì shebang**?
- [ ] Nếu dùng `source`, đã xác minh nội dung đáng tin và hiểu tác động lên shell hiện tại?
- [ ] Đã phân biệt **quyền đọc file**, **quyền thực thi file** và **quyền đi qua các thư mục cha**?
- [ ] Đã kiểm tra owner, group và ACL nếu mode `rwx` không giải thích đầy đủ lỗi?
- [ ] Đã dùng quyền **tối thiểu** (`u+x` hoặc mode phù hợp) thay vì `777`?
- [ ] Đã xem shebang, `PATH` và sự hiện diện của interpreter trong môi trường chạy thực tế?
- [ ] Đã lưu file text với line ending/encoding phù hợp, đặc biệt khi chuyển từ Windows sang Linux?
- [ ] Đã kiểm tra filesystem/mount `noexec` và security policy khi execute bit đúng mà vẫn lỗi?
- [ ] Nếu script được track bởi Git, đã xác định mode `100644` hay `100755` theo workflow?
- [ ] Đã kiểm tra executable bit trong **artifact/checkout CI**, không chỉ working tree local?
- [ ] Trên Windows, đã phân biệt NTFS ACL với PowerShell Execution Policy?
- [ ] Nếu file tải từ mạng, đã xác minh nguồn, chữ ký và yêu cầu bảo mật trước khi chạy?
- [ ] Đã tránh tăng đặc quyền bằng `sudo`, thay owner/chmod đệ quy hay tắt policy không cần thiết?
- [ ] Đã kiểm tra quyền **ghi** của script và thư mục chứa script để tránh thay mã ngoài ý muốn?
- [ ] Đã đọc stderr và mã thoát, không dựa vào một từ `Permission denied` để đoán nguyên nhân?
- [ ] Đã thử bằng user, shell, container, mount và CI runner **đúng như production**?
- [ ] Đã xác minh script không ghi log chứa secret hoặc sửa/xóa dữ liệu ngoài phạm vi cho phép?
- [ ] Đã hiểu rằng `test -r`/`test -x` là phép kiểm tra tại một thời điểm, không thay thế xử lý lỗi thật?

**Ghi nhớ:** Với script Unix, **đọc** và **thực thi** là hai quyền khác nhau. `bash script.sh` cần interpreter đọc được mã, còn `./script.sh` thường cần bit execute, shebang/interpreter hợp lệ và quyền truy cập trên cả đường dẫn. Quyền thư mục, ACL, mount `noexec`, Git executable bit và line ending có thể quyết định kết quả dù mode nhìn đúng. Trên Windows, phải xét **NTFS ACL và PowerShell Execution Policy** thay vì sao chép `chmod` của Unix. Hãy cấp quyền tối thiểu, chọn cách gọi nhất quán, kiểm tra stderr/mã thoát và chỉ chạy script có nguồn gốc được xác minh để tự động hóa an toàn, dễ kiểm tra.
