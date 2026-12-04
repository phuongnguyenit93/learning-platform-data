# Quyền truy cập thư mục và quyền đọc hoặc chạy tệp

Một tệp script có nội dung đúng nhưng `./deploy.sh` báo **Permission denied**. Bạn nhìn thấy tên tệp trong thư mục, song `cat` không đọc được. Một tệp chỉ có quyền đọc vẫn có thể chạy khi gọi `bash script.sh`, nhưng không chạy được bằng `./script.sh`. Trên Windows, người dùng thấy một file `.exe` trong Explorer, nhưng khi mở nhận **Access is denied**; hoặc ứng dụng chạy từ máy cá nhân được, còn Windows Service hay CI agent lại thất bại.

Các trường hợp này minh họa một nguyên tắc quan trọng: **quyền truy cập được kiểm tra cho tiến trình thực sự thao tác, trên đúng đối tượng và đúng loại thao tác**. Nhìn thấy tên file, đọc nội dung, đi xuyên đường dẫn, ghi file, xóa tên file và thực thi chương trình **không phải cùng một quyền**.

Bài nằm trong chương **Quyền và danh tính** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, nơi người học làm chủ shell, đường dẫn, biến môi trường, pipeline, mã thoát, script và tiến trình. Trọng tâm ở đây là quyền **đọc và thực thi tệp**, quyền **truy cập thư mục**, danh tính người dùng/nhóm, các mô hình POSIX và Windows NTFS ACL, cùng cách kiểm tra lỗi an toàn bằng Bash, PowerShell và CMD.

> **Phạm vi an toàn:** ví dụ mặc định chỉ **đọc quyền** hoặc tạo một thư mục thử nghiệm riêng rồi dọn đúng dữ liệu vừa tạo. Không chạy `chmod -R 777`, không thay chủ sở hữu hoặc ACL của thư mục hệ thống, không nâng quyền hay sửa cấu hình dịch vụ chỉ để thử bài học.

## 1. Bốn câu hỏi cần hỏi khi thấy “Permission denied”

Trước khi chỉnh quyền, hãy trả lời:

1. **Ai đang chạy?** Tài khoản, nhóm và quyền hiệu lực của **process** nào?
2. **Đang làm gì?** Liệt kê thư mục, đi qua đường dẫn, đọc, ghi, tạo, xóa hay thực thi?
3. **Đối tượng nào bị kiểm tra?** File, từng thư mục cha, thư mục chứa file, executable interpreter hay tài nguyên khác?
4. **Cơ chế nào quyết định?** POSIX mode bits, ACL, mount options, sandbox, MAC policy, Windows access token, NTFS/share permissions hay chính sách thực thi ứng dụng?

```mermaid
flowchart TD
    A["Lệnh thất bại"] --> B["Danh tính process thực thi"]
    B --> C["Loại thao tác: list / traverse / read / write / execute"]
    C --> D["Tất cả thành phần đường dẫn"]
    D --> E["File mode/ACL hoặc NTFS DACL"]
    E --> F["Mount / policy / interpreter / launcher"]
    F --> G{"Nguyên nhân đã được xác minh?"}
    G -->|"Chưa"| H["Chẩn đoán chỉ đọc, không đổi quyền"]
    G -->|"Rồi"| I["Chỉnh phạm vi nhỏ nhất, test và rollback"]
```

**Quyền truy cập** là một phần của quá trình ra quyết định. Không có lệnh `chmod +x` hay “Run as administrator” nào giải quyết được mọi nguyên nhân.

## 2. Danh tính người dùng, nhóm và tiến trình trên Unix-like

Trên Linux/Unix, mỗi process hoạt động trong một ngữ cảnh danh tính gồm các ID và nhóm có liên quan. Các khái niệm cơ bản:

| Thành phần | Vai trò khái quát |
| --- | --- |
| UID | Mã định danh người dùng. |
| GID | Mã định danh nhóm chính hoặc một nhóm liên quan. |
| Nhóm bổ sung | Các nhóm bổ sung có thể ảnh hưởng quyền truy cập. |
| Real UID/GID | Thường phản ánh danh tính gốc của process. |
| Effective UID/GID | Thường tham gia quyết định quyền và các thao tác được phép. |
| Saved IDs, filesystem IDs | Chi tiết bổ sung tùy hệ điều hành và cơ chế kernel. |
| Root / capabilities | Có thể có khả năng đặc biệt vượt kiểm tra DAC thông thường, theo chính sách hệ thống. |

### 2.1. Xem danh tính hiện tại, chỉ đọc

Trên Linux hoặc macOS có các tiện ích thông dụng:

```bash
id
id -u
id -g
id -nG
```

`id -nG` cho biết tên những nhóm được ghi nhận cho phiên hiện tại theo triển khai của công cụ. **Đừng giả định** thêm người dùng vào nhóm ở hệ thống sẽ lập tức đổi nhóm hiệu lực của mọi process đang chạy; phiên đăng nhập hoặc service cũ có thể giữ tập nhóm trước đó.

Khi CI job được chạy bởi runner hoặc một service dùng tài khoản riêng, **danh tính ấy** mới là đối tượng cần kiểm tra, không phải tài khoản bạn đang đăng nhập vào terminal cá nhân.

### 2.2. Quyền phụ thuộc process, không phụ thuộc biểu tượng terminal

Cửa sổ terminal chỉ là giao diện. Nếu terminal khởi chạy một lệnh bằng tài khoản khác, permission check xảy ra theo **process được khởi chạy** và các ID/quyền hiệu lực của nó.

Ví dụ, một script có thể chạy được khi bạn đăng nhập tương tác, nhưng thất bại trong cron, container hoặc systemd unit vì UID, GID, nhóm hoặc filesystem mount khác.

**Không mặc định giải quyết bằng cách chạy dưới root.** Chạy đặc quyền cao hơn có thể che lỗi cấu hình, mở rộng tác động của script và làm file sinh ra có owner sai.

## 3. POSIX mode: `r`, `w`, `x` cho owner, group và others

Các hệ Unix-like dùng mô hình **mode bits** truyền thống để thể hiện quyền:

- `r`: read.
- `w`: write.
- `x`: execute/search, nhưng ý nghĩa phụ thuộc đối tượng là **file** hay **directory**.

Quyền được chia cho ba lớp:

| Lớp | Ký hiệu | Ai thuộc lớp này? |
| --- | --- | --- |
| Owner / user | `u` | Người dùng được ghi nhận là owner của inode. |
| Group | `g` | Nhóm owner của đối tượng và thành viên tương ứng theo kiểm tra truy cập. |
| Others | `o` | Những người dùng không được áp dụng hai lớp trên trong thuật toán mode truyền thống. |

Ví dụ kết quả `ls -l`:

```text
-rwxr-x--- 1 alice developers 1024 Jan 10 10:00 run.sh
```

Đọc mười ký tự đầu:

```text
-  rwx  r-x  ---
|   |    |    |
|   |    |    +-- Others: không có quyền nào
|   |    +------- Group: đọc và chạy
|   +------------ Owner: đọc, ghi và chạy
+---------------- Loại đối tượng: "-" là file thường
```

Với thư mục, ký tự đầu thường là `d`; với symbolic link thường là `l`. Đừng suy ý nghĩa của `x` từ ba chữ cái mà **bỏ qua loại đối tượng**.

### 3.1. Biểu diễn bằng số octal

Mỗi nhóm ba bit có trọng số:

- `r = 4`.
- `w = 2`.
- `x = 1`.

Ví dụ:

| Octal | Dạng ký hiệu | Ý nghĩa chung khi là file |
| --- | --- | --- |
| `600` | `rw-------` | Owner đọc và ghi. |
| `640` | `rw-r-----` | Owner đọc/ghi, group đọc. |
| `644` | `rw-r--r--` | Owner đọc/ghi; các lớp khác chỉ đọc. |
| `700` | `rwx------` | Chỉ owner có r/w/x. |
| `750` | `rwxr-x---` | Owner đầy đủ, group đọc/chạy. |
| `755` | `rwxr-xr-x` | Owner đầy đủ, group/others đọc/chạy. |

**Đây là quyền mode truyền thống, không phải bảo đảm access cuối cùng.** ACL mở rộng, mount options, policy, ID hiệu lực và các ràng buộc khác có thể làm kết quả thực khác.

### 3.2. Đọc `ls -l` cẩn thận

```bash
ls -l -- ./run.sh
ls -ld -- ./project
```

- `ls -l` hiển thị metadata của file hay từng entry trong directory.
- `ls -ld` hiển thị **chính directory**, không cố liệt kê nội dung của nó.
- `--` là kết thúc options ở nhiều triển khai GNU/BSD, giúp pathname bắt đầu bằng `-` không bị đọc thành option.

Cột sau mode biểu thị số hard links (và những cột khác là owner/group/size/time/name). Dấu `+`, `@` hoặc ký tự bổ sung cạnh mode có thể cho biết **ACL hay metadata mở rộng**, khác nhau theo hệ thống.

## 4. Quyền của file: đọc, ghi, thực thi

Với **file thường** trên POSIX:

| Quyền | Ý nghĩa chính | Không bảo đảm điều gì? |
| --- | --- | --- |
| `r` | Mở và đọc nội dung file theo cơ chế truy cập phù hợp. | Không tự cho phép thực thi trực tiếp. |
| `w` | Ghi/sửa nội dung file nếu các điều kiện khác cho phép. | Không tự cho phép xóa tên file khỏi thư mục. |
| `x` | Cho phép yêu cầu thực thi file theo cơ chế OS phù hợp. | Không bảo đảm file có định dạng executable hợp lệ hoặc interpreter sẵn có. |

Ví dụ `-rw-r-----` có nghĩa:

- Owner có thể đọc/ghi.
- Group có thể đọc.
- Others không được mode truyền thống cấp quyền.

File này **không có bit execute**, dù nội dung bên trong là một shell script hợp lệ.

### 4.1. Đọc file không giống chạy file

```bash
cat -- ./script.sh
```

yêu cầu đọc nội dung. Còn:

```bash
./script.sh
```

yêu cầu shell/kernel **thực thi trực tiếp** file tại đường dẫn đó. Với một script thông thường, việc thực thi còn phụ thuộc **interpreter** được xác định qua shebang và khả năng interpreter đọc nội dung script.

File chỉ có `r` chưa đủ để gọi `./script.sh`. File có `x` nhưng không có định dạng đúng cũng không bảo đảm chạy được.

### 4.2. Ghi file không giống đổi quyền

Một file có `w` cho phép ghi nội dung trong điều kiện phù hợp. Đổi mode bằng `chmod` lại phụ thuộc **chủ sở hữu/quyền quản lý metadata** hoặc đặc quyền tương ứng, không đơn giản vì có `w`.

Một người dùng được phép ghi file chia sẻ chưa chắc được phép tự cấp bit execute hoặc thay group của file đó.

## 5. Quyền của thư mục: `r` là liệt kê, `x` là đi qua, `w` là thay entry

Đây là khác biệt cần nhớ nhất.

Một **directory** chứa ánh xạ từ tên entry tới đối tượng filesystem. Quyền trên **directory** quyết định liệu process có thể tìm tên, đi qua đường dẫn và sửa danh sách entry.

| Bit của directory | Ý nghĩa chính | Cần phối hợp với |
| --- | --- | --- |
| `r` | Đọc danh sách tên entry trong directory. | Thường cần `x` nếu muốn tra metadata/truy cập từng entry. |
| `x` | **Search/traverse**: cho phép lookup một tên cụ thể và đi qua directory trong path. | Quyền trên đối tượng đích và từng directory cha. |
| `w` | Cho phép sửa danh sách entry: tạo, xóa, đổi tên theo quy tắc filesystem. | Thường cần **`x`** để thực hiện các thao tác cụ thể. |

### 5.1. Bốn tình huống dễ nhầm

| Mode áp dụng cho directory (đơn giản hóa) | Có thể làm gì? |
| --- | --- |
| `r-x` | Có thể liệt kê tên và đi qua để truy cập entry **nếu entry có quyền phù hợp**. |
| `--x` | Có thể truy cập **tên đã biết** trong thư mục mà không được liệt kê toàn bộ tên. |
| `r--` | Có thể liệt kê tên ở mức directory nhưng khó/không thể stat hoặc mở từng entry vì thiếu lookup. |
| `-wx` | Có thể tạo/xóa/đổi tên entry theo điều kiện áp dụng, dù không được liệt kê tên toàn bộ. |

Bảng chỉ mô tả **mode bits** trong bối cảnh POSIX thông thường; ACL, sticky bit, policy và mount có thể bổ sung hạn chế. Những thao tác thực tế của `ls` có thể đòi cả `r` và `x` khi cần stat từng entry.

### 5.2. Vì sao cần `x` trên **mọi thư mục cha**?

Để truy cập:

```text
/srv/app/config/settings.json
```

process cần có thể **lookup/traverse** từng directory trong đường dẫn:

```text
/
└── srv
    └── app
        └── config
            └── settings.json
```

Ngay cả khi `settings.json` cho phép `r`, thiếu quyền `x` trên `/srv/app` hoặc `/srv/app/config` có thể làm việc mở file thất bại.

**Lỗi không nhất thiết nằm trên file cuối đường dẫn.** Đó là lý do `chmod +r settings.json` có thể không giải quyết được “Permission denied”.

### 5.3. List khác traverse

Giả sử directory cho phép search (`x`) nhưng không cho liệt kê (`r`). Process có thể truy cập một file **biết trước tên** nếu quyền trên file và các lớp khác cho phép, nhưng không được phép liệt kê mọi tên trong directory.

Điều đó không phải “bảo mật bằng cách ẩn tên file”: nếu tên file đoán được, quyền lookup vẫn có thể cho phép đọc. Thiết kế bảo mật cần dựa vào quyền của **cả directory và file**, không chỉ việc tên có hiển thị trong danh sách.

## 6. Đọc file trong thư mục: điều kiện đồng thời

Trong mô hình POSIX DAC thông thường, để đọc file:

1. Process phải **traverse** toàn bộ directory cha trong đường dẫn.
2. File đích phải cấp quyền **read** phù hợp với danh tính process.
3. Access không bị chặn bởi ACL, policy, mount, sandbox hoặc cơ chế bổ sung khác.
4. File còn tồn tại và thao tác mở file thành công tại thời điểm thực hiện.

Mô hình:

```text
Directory A (x)  -> Directory B (x) -> File (r)
              tất cả đều cần đúng ngữ cảnh process
```

Không có quyền `r` trên directory cuối **chưa chắc** cản việc đọc một file có **tên đã biết** bên trong, nếu có `x` và file cấp `r`. Ngược lại, chỉ có quyền `r` directory nhưng thiếu `x` có thể cho phép nhìn tên mà không mở được file đó.

### 6.1. Kiểm tra từng thành phần

Trên Linux có công cụ `namei` (không phải mọi Unix/macOS đều có):

```bash
namei -l -- /srv/app/config/settings.json
```

Nó có thể hiển thị chuỗi directory, owner/group và mode theo từng thành phần. Đây là công cụ hỗ trợ **chẩn đoán đường dẫn**, không chứng minh effective access cuối cùng khi có ACL/MAC/mount.

Khi `namei` không có, có thể dùng `ls -ld` **trên các directory được phép quan sát**; không tự thử mở các đường dẫn nhạy cảm ngoài phạm vi công việc.

## 7. Tạo, xóa và đổi tên: quyền trên **directory**, không chỉ trên file

Một lỗi phổ biến là nghĩ rằng “muốn xóa file phải có `w` trên chính file”.

Với POSIX truyền thống, thao tác **unlink** xóa một tên khỏi directory. Quyền thường quyết định thao tác là **`w+x` trên directory chứa entry**, không nhất thiết là `w` trên nội dung file.

Ví dụ:

```text
drwxrwx---   project/
-r--r-----   project/report.txt
```

Nếu process có quyền **sửa entry của `project/`** và không bị sticky bit/ACL/policy ngăn, nó có thể xóa tên `report.txt` dù bản thân file không có write bit. Tương tự, quyền rename phụ thuộc các directory nguồn/đích và điều kiện filesystem.

### 7.1. File chỉ đọc có thể bị xóa?

**Có thể**, trong trường hợp directory cha cho phép unlink và không có ràng buộc khác. Vì vậy:

- `chmod 444 file` **không phải** cách bảo vệ đầy đủ trước xóa file.
- Chỉ nhìn mode file không giải thích toàn bộ `rm Permission denied`.
- Cần xem mode/ACL **directory cha**, sticky bit và quyền của process.

**Không thử xóa file thật để kiểm chứng.** Nếu cần thực hành, chỉ sử dụng thư mục tạm do chính bạn tạo, có danh sách file rõ và bước cleanup giới hạn.

### 7.2. Tạo file cần quyền gì?

Thông thường process cần **`w+x` trên directory đích**, cùng quyền và chính sách filesystem/mount. Quyền của file được tạo sau đó lại phụ thuộc **mode yêu cầu, `umask`, default ACL** và các quy tắc khác.

Không nhầm “được tạo file trong directory” với “được ghi mọi file khác trong directory”.

## 8. `chmod`: đổi mode trong phạm vi được phép

`chmod` dùng để thay POSIX permission mode của file/directory khi process có **quyền đổi metadata** tương ứng.

Dạng symbolic rõ ý định:

```bash
chmod u+x -- ./script.sh
```

Nghĩa là **thêm execute cho owner** của `script.sh` nếu được phép. Nó không tự thêm `r`, không bảo đảm script có shebang đúng và không thay mode mọi directory cha.

Một số dạng:

| Lệnh (chỉ minh họa) | Ý nghĩa |
| --- | --- |
| `chmod u+x file` | Thêm execute cho owner. |
| `chmod g+r file` | Thêm read cho group. |
| `chmod o-r file` | Bỏ read của others. |
| `chmod u=rw,g=r,o= file` | Thiết lập ba lớp quyền tường minh cho file. |
| `chmod u=rwx,g=rx,o= dir` | Owner toàn quyền; group read/search; others không có quyền. |
| `chmod 600 file` | Owner read/write; các lớp khác không có quyền mode. |
| `chmod 700 dir` | Owner read/write/traverse; các lớp khác không có quyền mode. |

**Đừng chạy bảng này trên file/thư mục quan trọng để thử.** Dùng một file tạm sở hữu riêng và kiểm tra trước/sau.

### 8.1. Vì sao `chmod 777` là một “cách sửa” nguy hiểm?

`777` cấp `rwx` cho owner, group và **others** theo mode bits. Với directory, nghĩa là những người dùng khác có thể được cấp quyền **tạo, đổi tên, xóa entry**, trừ các lớp kiểm soát khác. Với executable, nó có thể cho người dùng không tin cậy **sửa nội dung rồi để người khác chạy**.

Việc cấp quá rộng có thể biến một lỗi cấu hình nhỏ thành rủi ro sửa/xóa dữ liệu hoặc thực thi mã bị thay thế.

**Không dùng `chmod -R 777` để khắc phục Permission denied**. Recursive chmod còn có thể:

- Thay mode tệp không nên executable.
- Làm lộ config/secret.
- Thay ý nghĩa shared directory.
- Đụng vào symlink/path hoặc metadata không như dự tính.
- Phá hợp đồng của service, build tool, repository và deployment.

### 8.2. `chmod 755` không phải default cho mọi file

`755` thường phù hợp với **thư mục hoặc executable công khai có chủ đích** trong một số hệ thống. Với file dữ liệu chứa config/secret, cấp execute cho cả group/others có thể vô nghĩa và read cho others có thể nguy hiểm.

Hãy dùng **quyền tối thiểu cần thiết cho thao tác**, không sao chép một con số cho cả cây thư mục.

## 9. Thực nghiệm POSIX an toàn: hai loại đối tượng trong thư mục tạm

Ví dụ dành cho Bash trên Linux/macOS có `mktemp`, `chmod`, `ls`, `rm`, `rmdir` và `/bin/sh`. Nó chạy **trong subshell**, tự tạo một directory riêng, chỉ ghi hai file trong đó, rồi xóa đúng hai file đã tạo.

```bash
(
  set -eu
  umask 077

  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/data.txt" "$demo_dir/run.sh"; rmdir -- "$demo_dir"' EXIT

  printf 'sample data\n' > "$demo_dir/data.txt"
  printf '#!/bin/sh\nprintf "script ran\\n"\n' > "$demo_dir/run.sh"

  printf 'Directory metadata:\n'
  ls -ld -- "$demo_dir"

  printf 'Initial file modes:\n'
  ls -l -- "$demo_dir/data.txt" "$demo_dir/run.sh"

  printf 'Run as a script passed to interpreter:\n'
  /bin/sh "$demo_dir/run.sh"

  chmod u+x -- "$demo_dir/run.sh"

  printf 'After granting owner execute:\n'
  ls -l -- "$demo_dir/run.sh"

  printf 'Direct execution:\n'
  "$demo_dir/run.sh"
)
```

Những điều dự kiến quan sát:

- `mktemp -d` tạo một directory riêng, thường không mở quyền cho others.
- `umask 077` làm file được tạo có quyền chặt hơn, thường là `600`, directory thường là `700` trong mô hình mode thông dụng.
- `run.sh` ban đầu **có thể đọc được** bởi owner nhưng **không có execute bit**.
- `/bin/sh "$demo_dir/run.sh"` có thể chạy vì interpreter **đọc nội dung file**; không yêu cầu chính file có bit `x` ở mức gọi như một executable.
- Sau `chmod u+x`, `"${demo_dir}/run.sh"` được yêu cầu thực thi trực tiếp qua shebang.
- `trap EXIT` cố dọn đúng hai file và directory thử nghiệm.

**Giới hạn:** script đã đặt `umask` trong **subshell**, không đổi umask của shell cha. Cleanup không được bảo đảm nếu process bị buộc kết thúc/mất điện. Các tool hoặc quyền trên filesystem đặc biệt có thể làm hành vi khác. Không thay `demo_dir` bằng đường dẫn được nhập từ người dùng hoặc thư mục chứa dữ liệu thật.

### 9.1. Thử đọc khác thử chạy

Sau khi đã tạo hai file trong ví dụ, có thể thêm những phép thử **chỉ đọc** trong cùng subshell:

```bash
test -r "$demo_dir/run.sh" && printf 'Readable\n'
test -x "$demo_dir/run.sh" && printf 'Executable\n'
test -d "$demo_dir" && printf 'Directory exists\n'
```

`test` phản ánh điều kiện theo quy tắc shell/OS, nhưng **không phải bảo đảm** lần mở file hoặc thực thi sau đó sẽ thành công. File và quyền có thể đổi giữa lúc kiểm tra và lúc dùng, hoặc một lớp kiểm soát khác có thể can thiệp.

## 10. Chạy script theo đường dẫn hay đưa file cho interpreter?

Xét ba lệnh Bash:

```bash
./job.sh
bash ./job.sh
sh ./job.sh
```

Chúng **không hoàn toàn tương đương**.

### 10.1. `./job.sh`: yêu cầu thực thi file

Shell yêu cầu OS thực thi đường dẫn `./job.sh`. Để thành công cần xét:

- Quyền traverse directory chứa file.
- Bit execute/ACL có liên quan của file.
- Định dạng executable hợp lệ hoặc shebang được hỗ trợ.
- Interpreter được shebang chỉ định **tồn tại, truy cập được**.
- Interpreter đọc được nội dung script theo cơ chế thực thi phù hợp.
- Mount options và policy không ngăn thao tác.
- Cú pháp script phù hợp với interpreter thực.

Trên nhiều hệ thống Linux, nếu file không có `x`, thao tác thực thi trực tiếp trả lỗi **Permission denied**, dù file đọc được.

### 10.2. `bash ./job.sh`: Bash đọc nội dung như dữ liệu

Lệnh này **thực thi chương trình `bash`**, rồi truyền pathname của script cho Bash mở/đọc. Thông thường, file script cần **read permission** và các directory cha cần traverse; bản thân file **không nhất thiết cần execute bit**.

Điều này không có nghĩa có thể bỏ qua quyền đọc, sandbox hoặc quyền directory. Nó cũng không biến một file không tin cậy thành an toàn: interpreter vẫn **chạy lệnh trong file** với quyền hiện tại.

### 10.3. `sh` và `bash` không đồng nghĩa

Trên nhiều hệ thống, `/bin/sh` có thể trỏ tới dash hoặc shell khác; `bash script.sh` và `sh script.sh` có thể phân tích cú pháp khác nhau.

Nếu script dùng array, `[[ ... ]]` hoặc tính năng Bash-only, `sh script.sh` có thể thất bại dù file được phép đọc. **Đừng coi mọi lỗi chạy script là lỗi quyền.**

### 10.4. Shebang thiếu interpreter hoặc CRLF

Đầu file thường có dạng:

```bash
#!/usr/bin/env bash
```

Nếu đường dẫn interpreter không tồn tại, hoặc shebang chứa ký tự `\r` do CRLF được xử lý không phù hợp, script có thể báo lỗi kiểu **interpreter not found**, **bad interpreter** hay **No such file or directory**, dù file có `x`.

Cách kiểm tra: xem byte/line endings, path interpreter và mode **của cả interpreter**, không tăng bừa quyền cho script.

## 11. `PATH`, command lookup và quyền truy cập

Khi gõ:

```bash
mytool
```

shell tìm theo cách phân giải command của nó (alias/function/builtin/PATH) và có thể xét các entry trong `PATH` để tìm executable.

Nhưng để thực thi chương trình tìm thấy trong một thư mục, process cần quyền **traverse** đường dẫn và **execute** phù hợp trên file, cùng các điều kiện khác.

### 11.1. “Có trong PATH” chưa chắc gọi được

Ví dụ một thư mục được thêm vào PATH:

```text
/home/alice/bin
```

Nếu process không thể traverse `/home/alice` hoặc `/home/alice/bin`, việc executable nằm đúng đường dẫn cũng có thể không giúp gọi được. Một số công cụ lookup hiển thị pathname nhưng lúc thực thi lại gặp ACL/mount/policy.

Chẩn đoán **chỉ đọc**:

```bash
printf 'PATH=%s\n' "$PATH"
command -v mytool
type -a mytool
```

`type -a` là tính năng của Bash; `command -v` có thể trả alias/function/builtin, không chỉ native executable. Nếu `mytool` không có trên máy, ví dụ chỉ in trạng thái không tìm thấy.

### 11.2. Không thêm thư mục writable bởi người khác ở đầu PATH

Nếu người dùng không tin cậy có thể **ghi file executable vào directory đứng đầu PATH**, họ có thể đặt một chương trình trùng tên để process của bạn vô tình chạy.

Với tác vụ nhạy cảm:

- Dùng **đường dẫn executable cụ thể, đã được xác minh**.
- Kiểm tra owner/quyền các directory trong đường dẫn.
- Tránh PATH chứa directory không đáng tin.
- Không chạy lệnh với quyền cao chỉ dựa vào tên không đủ định danh.
- Không giả định quoting của shell giải quyết nguy cơ executable bị thay thế.

## 12. Lệnh chẩn đoán file và directory trên Linux

Những công cụ sau chủ yếu để **quan sát**.

| Lệnh | Cần xem | Lưu ý |
| --- | --- | --- |
| `id` | UID/GID/nhóm của process đang chạy. | Tài khoản process có thể khác người nhập lệnh trong CI. |
| `ls -l -- file` | Mode, owner/group và metadata file. | Không tự tính hết ACL/MAC. |
| `ls -ld -- dir` | Mode **của directory**. | Không liệt kê file con. |
| `stat -c '%A %a %U %G %n' file` | Mode ký hiệu/octal, owner, group trên **GNU/Linux**. | BSD/macOS dùng tùy chọn `stat` khác. |
| `namei -l -- /a/b/file` | Các thành phần path trên hệ có `namei`. | Không luôn có trên macOS. |
| `getfacl -p -- file` | POSIX ACL khi công cụ/filesystem hỗ trợ. | Có thể chưa cài và output tùy quyền. |
| `findmnt` / `mount` | Mount options khi cần chẩn đoán `noexec`, `ro` trên Linux. | Không tự thay mount. |
| `test -r`, `test -w`, `test -x` | Khả năng đọc/ghi/chạy theo phép thử tại thời điểm đó. | Không loại bỏ race/policy. |

### 12.1. GNU `stat` và BSD `stat` khác cú pháp

Trên Linux có GNU coreutils:

```bash
stat -c '%A %a %U %G %n' -- ./job.sh
```

Trên nhiều macOS/BSD:

```bash
stat -f '%Sp %OLp %Su %Sg %N' ./job.sh
```

Các định dạng có khác biệt theo bản `stat`, vì vậy kiểm tra `stat --help` hoặc `man stat` trên chính hệ, không sao chép `-c` từ Linux sang macOS rồi suy rằng file không có quyền.

### 12.2. Xem dấu ACL bên cạnh mode

Một số bản `ls` hiển thị dấu `+` sau nhóm mode khi có ACL mở rộng, hoặc `@` cho extended attributes theo hệ. Đây là **dấu gợi ý**, không phải giải thích đầy đủ effective access.

Nếu đường dẫn có ACL hoặc mount đặc biệt, dùng công cụ chuyên biệt, không chỉ dựa vào chuỗi `rwxr-x---`.

## 13. `umask`: mode lúc tạo file, không phải quyền của file đang tồn tại

`umask` là một **mặt nạ quyền** ảnh hưởng mode lúc **tạo file/directory mới**, theo cơ chế syscall và filesystem.

Trên POSIX thông thường:

- File mới thường được chương trình yêu cầu với mode tối đa `0666`, nên **không tự có execute bit**.
- Directory mới thường được yêu cầu với mode tối đa `0777`.
- `umask` loại bỏ một số bit từ mode được yêu cầu.
- Default ACL hoặc logic riêng của chương trình/filesystem có thể ảnh hưởng kết quả cuối.

Ví dụ:

| `umask` | File mới điển hình khi yêu cầu `0666` | Directory mới điển hình khi yêu cầu `0777` |
| --- | --- | --- |
| `022` | `0644` | `0755` |
| `027` | `0640` | `0750` |
| `077` | `0600` | `0700` |

Đây là **ví dụ mode truyền thống**, không cam kết cho mọi chương trình hay ACL mặc định.

### 13.1. Xem umask

```bash
umask
umask -S
```

`umask -S` hiển thị dạng symbolic trên các shell hỗ trợ.

### 13.2. Chỉ thay umask trong subshell thử nghiệm

```bash
(
  umask 077
  printf 'Umask in this subshell: '
  umask
)
```

Sau khi subshell kết thúc, umask của shell cha không bị phép thay đổi bên trong này sửa.

### 13.3. Vì sao `umask 000` không phải “chữa Permission denied”?

`umask 000` có thể làm **file/directory mới tạo được cấp quyền rộng hơn**, nhưng nó không tự sửa quyền file cũ và có thể khiến dữ liệu mới lộ ra cho người dùng khác. Không giảm mức bảo vệ của toàn phiên để né yêu cầu cấp quyền đúng cho một tệp.

## 14. ACL mở rộng: mode bits chỉ là phần đầu

**Access Control List (ACL)** cho phép mô tả quyền chi tiết hơn so với owner/group/others. Trên Linux, POSIX ACL thường bổ sung entry cho user/group được chỉ định và mask.

Ví dụ đọc ACL trên hệ có `getfacl`:

```bash
getfacl -p -- ./project
```

Một output ACL có thể có các dòng như:

```text
user::rwx
user:bob:r-x
group::r-x
mask::r-x
other::---
```

Ý nghĩa ở mức khái quát:

- `user::`: quyền cho owner.
- `user:bob:...`: entry cho user cụ thể.
- `group::`: quyền nhóm owner, có thể chịu ACL mask.
- `mask::`: giới hạn quyền hiệu lực của nhiều entry user/group có tên và nhóm owner.
- `other::`: quyền lớp others.

**Không đọc `ls -l` rồi khẳng định không có ACL**. Với ACL mở rộng, ký tự group của mode hiển thị có thể phản ánh **ACL mask** thay vì trực tiếp quyền group owner theo cách người mới học dự đoán.

### 14.1. Default ACL cho entry mới

Trên một số filesystem hỗ trợ POSIX ACL, directory có thể có **default ACL** để file và thư mục con **kế thừa ACL khi được tạo**. Vì vậy hai process với cùng `umask` vẫn có thể tạo file với quyền hiệu lực khác nếu directory đích có default ACL.

Khi debug file mới “được tạo khác quyền mong đợi”, cần xét cả:

- Mode được chương trình yêu cầu lúc tạo.
- `umask` của process.
- Default ACL của directory cha.
- Các quy tắc về group ownership và mount/filesystem.

### 14.2. Không tự sửa ACL để “test nhanh”

Những lệnh như `setfacl -m` hoặc `setfacl -b` thực sự **sửa chính sách truy cập**. Chúng có thể vô tình cấp quyền cho người khác hoặc xóa các entry do tổ chức quản lý.

Bài này dùng `getfacl` theo hướng **quan sát**. Muốn sửa ACL thật cần xác định owner hệ thống, nguyên tắc least privilege, backup ACL và rollback.

## 15. Sticky bit, setgid directory và các bit đặc biệt

Ngoài `rwx`, POSIX có các bit đặc biệt cần biết khi đọc mode.

### 15.1. Sticky bit trên directory chia sẻ

Thư mục như `/tmp` trên nhiều hệ thống có mode gần với:

```text
drwxrwxrwt
```

Chữ `t` biểu thị sticky bit cùng execute theo cách hiển thị tương ứng.

Trong directory có sticky bit, người dùng có quyền `w+x` **không mặc định được xóa hoặc đổi tên entry của người khác**, vì còn kiểm tra owner của file/directory và các điều kiện hệ thống.

Do đó, quy tắc “có `w+x` trên directory thì xóa được mọi file” có **ngoại lệ quan trọng**: sticky bit và ACL/policy.

### 15.2. Setgid trên directory

Directory có **setgid bit** thường làm các mục mới trong nó nhận group theo quy tắc kế thừa của directory thay vì chỉ dựa group chính của process. Điều này hữu ích cho thư mục làm việc nhóm.

Một phần mode có thể có dạng:

```text
drwxrws---
```

Chữ `s` ở vị trí group execute liên quan setgid và execute tương ứng. Thiết kế shared directory cần xét **group membership, setgid, umask, default ACL và sticky bit**; chỉ một lệnh `chmod g+w` chưa chắc đủ.

### 15.3. Setuid/setgid trên executable không phải “cách sửa quyền”

Bit setuid hoặc setgid trên executable có thể ảnh hưởng danh tính hiệu lực khi chạy theo điều kiện OS. Đây là tính năng nhạy cảm và có thể bị filesystem/mount/security policy hạn chế.

**Không đặt setuid/setgid cho script hoặc executable để khắc phục lỗi đọc/chạy tệp.** Việc đó có thể tạo rủi ro leo thang đặc quyền và không được hỗ trợ với script theo cách người mới thường nghĩ.

## 16. Mount options và chính sách khác có thể chặn thao tác

POSIX mode bits không phải tầng kiểm soát duy nhất. Những yếu tố khác gồm:

- **`noexec`**: mount option có thể ngăn thực thi trực tiếp file trên filesystem đó theo quy tắc hệ thống.
- **`ro` (read-only)**: ngăn các thao tác ghi theo mount.
- **POSIX ACL**: quyền chi tiết hơn mode truyền thống.
- **SELinux, AppArmor hoặc MAC khác**: chính sách bảo mật có thể chặn dù mode bits cho phép.
- **Container sandbox/namespace**: process có thể thấy đường dẫn hoặc danh tính/mount khác host.
- **NFS/SMB**: quyền máy chủ, ánh xạ user/group và network authentication có thể quyết định thêm.
- **Filesystem attributes**: một số thuộc tính riêng như immutable có thể chặn thao tác sửa/xóa.

### 16.1. `noexec`: có `x` mà vẫn không chạy được

Ví dụ một file có mode `755`, đường dẫn traverse được, nhưng nằm trên mount `noexec`. Chạy trực tiếp có thể bị chặn mặc dù `ls -l` cho thấy `x`.

**Không tự thay mount options để sửa lỗi trên máy dùng chung**. Cần hỏi vì sao mount đó được thiết kế `noexec` và liệu tool/script có nên được cài ở vị trí thực thi đã được phép hay không.

Đối với script **đọc bởi interpreter** (`bash /path/script.sh`), hành vi có thể khác thực thi trực tiếp vì OS thực thi **interpreter ở nơi khác** và interpreter đọc file script. Do đó `noexec` **không phải sandbox ngăn mọi mã script**; chính sách bảo mật cần dựa vào nhiều lớp.

### 16.2. “File có x” không bảo đảm format hợp lệ

Ngay cả khi filesystem cho phép, OS có thể báo lỗi định dạng executable nếu file không phải binary hợp lệ hoặc script không có interpreter/shebang được xử lý. Shell có thể có fallback theo ngữ cảnh, nên **đọc nguyên thông báo lỗi và mã thoát**, không tự kết luận permission.

## 17. Windows dùng access token và ACL, không phải cùng ba bộ `rwx`

Trên Windows, quyền của tệp/thư mục NTFS thường được thể hiện qua **security descriptor** và **DACL** (*Discretionary Access Control List*). Access check sử dụng thông tin từ **access token** của process: user SID, group SIDs, quyền/privileges và trạng thái hạn chế tương ứng.

Khái niệm chính:

| Thành phần Windows | Vai trò |
| --- | --- |
| **User SID** | Định danh bảo mật của tài khoản. |
| **Group SIDs** | Các nhóm và thuộc tính liên quan trong token. |
| **Access token** | Ngữ cảnh bảo mật của process/thread dùng trong access check. |
| **DACL** | Danh sách ACE kiểm soát allow/deny cho object. |
| **ACE** | Entry cho principal và tập quyền cụ thể. |
| **Inheritance** | Quyền từ directory cha có thể được kế thừa theo quy tắc ACL. |
| **UAC/elevation** | Có thể ảnh hưởng token và khả năng sử dụng quyền của tài khoản quản trị. |
| **Share permissions** | Một lớp quyền bổ sung khi truy cập qua chia sẻ mạng SMB. |

**Không dịch máy móc** `chmod 755` thành một lệnh `icacls` có kết quả tương đương về mọi mặt. Mô hình Windows có các quyền và cách kết hợp riêng.

### 17.1. Xem danh tính Windows của process

Trong CMD hoặc PowerShell trên Windows:

```bat
whoami /user
whoami /groups
```

Đây là các lệnh **chỉ đọc**, giúp quan sát SID và nhóm của ngữ cảnh đang chạy. Output có thể lộ thông tin tên miền, nhóm nội bộ hoặc SID; không đăng nguyên bảng vào issue công khai khi chưa che dữ liệu.

Lưu ý process chạy như Windows Service, Scheduled Task hoặc CI runner có thể dùng tài khoản/token khác user đang mở terminal.

### 17.2. Owner của file không phải “được toàn quyền ngay lập tức”

Owner và quyền đổi DACL có liên quan đặc biệt trong mô hình Windows, nhưng **không nên suy rằng owner luôn có quyền đọc/ghi/chạy mọi file bất kể ACL và policy**. Effective access phụ thuộc DACL, token, privileges được dùng, share permissions và các hạn chế khác.

Tương tự, một user thuộc nhóm Administrators không có nghĩa **mọi process bình thường** của user đó luôn chạy với token đầy đủ hoặc có quyền truy cập thực tế giống process đã elevation.

## 18. Windows: Read, Read & execute, List folder, Traverse, Modify, Delete

Trong giao diện Windows **Properties → Security** hoặc công cụ ACL, thường thấy những tên quyền rộng:

| Quyền/nhóm quyền | Ý nghĩa khái quát | Cần lưu ý |
| --- | --- | --- |
| **Read** | Đọc dữ liệu/thuộc tính theo quyền cụ thể. | Không tự bảo đảm thực thi file. |
| **Read & execute** | Gộp quyền đọc và thực thi/traverse theo loại object. | Không cho phép ghi hoặc sửa ACL chỉ vì có RX. |
| **List folder contents** | Liệt kê entry trong directory theo các quyền tương ứng. | Không đồng nghĩa đọc nội dung file đích. |
| **Traverse folder / execute file** | Quyền có nghĩa khác nhau theo object directory hay file. | Windows có cơ chế **bypass traverse checking** qua privilege trong nhiều tài khoản/token. |
| **Write** | Các thao tác ghi theo tập quyền được cấp. | Không nhất thiết tương đương Modify. |
| **Modify** | Quyền đọc/ghi/thực thi và một số thao tác sửa/xóa theo các quyền cụ thể. | Chịu ACE deny, inheritance và điều kiện khác. |
| **Delete** | Quyền xóa object; còn có thể liên quan quyền delete child ở parent. | Không quy gọn thành “file writable”. |
| **Full control** | Tập quyền rất rộng, gồm sửa ACL/ownership theo điều kiện. | Không nên cấp nếu chỉ cần đọc/chạy. |

Các nhãn giao diện là **nhóm quyền**; effective access phải xét ACE cụ thể. Directory còn có quyền lookup/list/traverse, nhưng trên Windows token thông dụng có thể có **SeChangeNotifyPrivilege** cho *bypass traverse checking*: vì vậy không thể áp quy tắc POSIX “thiếu `x` ở một directory cha là chắc chắn bị chặn” y nguyên cho mọi NTFS traversal.

### 18.1. Chỉ thấy file trong Explorer chưa bảo đảm đọc được

Người dùng có thể liệt kê tên file qua directory nhưng không có quyền đọc data của file, hoặc bị deny khi truy cập qua share. Windows còn có các chính sách ứng dụng/bảo mật ngoài NTFS ACL.

Nếu Explorer xem được file nhưng chương trình khác báo Access denied, hãy so **process identity, token, path và cách truy cập thực tế** của hai chương trình.

### 18.2. Read-only attribute khác NTFS ACL

Windows có thuộc tính **Read-only** của file, nhưng đó không phải toàn bộ bảng quyền NTFS. Bỏ thuộc tính read-only không tự cấp quyền **Write** khi DACL từ chối, và cấp một ACE Modify không bảo đảm mọi ứng dụng sẽ không tự kiểm tra thuộc tính.

**Không coi việc gỡ dấu Read-only trong Properties là phương án chuẩn để sửa Access denied.**

## 19. Đọc ACL trên Windows bằng PowerShell và `icacls`

Các lệnh dưới đây **chỉ đọc** metadata; chúng không grant/revoke quyền.

### 19.1. PowerShell `Get-Acl`

Trên Windows, với path được phép quan sát:

```powershell
$path = 'C:\Example Folder\report.txt'

if (Test-Path -LiteralPath $path) {
    $acl = Get-Acl -LiteralPath $path

    $acl | Select-Object Owner, AccessToString
}
```

Path chỉ minh họa, không bảo đảm tồn tại. `Get-Acl` có thể thất bại khi tài khoản thiếu quyền đọc security descriptor hoặc path khác thực tế. `Test-Path` trả trạng thái kiểm tra đường dẫn, **không chứng minh quyền đọc nội dung** hay loại bỏ tình huống path thay đổi sau đó.

### 19.2. CMD hoặc PowerShell với `icacls.exe`

Trong CMD Windows:

```bat
icacls "C:\Example Folder\report.txt"
```

Trong PowerShell:

```powershell
& icacls.exe 'C:\Example Folder\report.txt'
```

`icacls` thường hiển thị những ký hiệu như:

| Ký hiệu thường gặp | Ý nghĩa khái quát |
| --- | --- |
| `(F)` | Full control. |
| `(M)` | Modify. |
| `(RX)` | Read & execute. |
| `(R)` | Read. |
| `(W)` | Write. |
| `(I)` | ACE được kế thừa. |
| `(OI)` | Object inherit: có thể kế thừa tới file. |
| `(CI)` | Container inherit: có thể kế thừa tới directory. |

**Đọc ACL không đồng nghĩa suy được effective rights ngay bằng một dòng.** Allow/deny, inheritance, ACE ordering, group SID và token sẽ tham gia access check.

### 19.3. Các lệnh `icacls /grant`, `/deny`, `/remove` là thao tác ghi

Bài học không yêu cầu chạy chúng. Một lệnh sai có thể:

- Cấp quyền quá rộng cho thư mục chứa code.
- Làm mất quyền của service account.
- Thay inheritance và quyền của file con.
- Chặn chính tài khoản đang quản trị.
- Làm hỏng quyền của dữ liệu dùng chung.

Khi cần sửa ACL thực sự, xác định principal, quyền tối thiểu, file/folder scope, inheritance và phương án khôi phục theo quy trình quản trị.

## 20. Thực nghiệm Windows an toàn: tạo một tệp riêng và chỉ xem ACL

Ví dụ dành cho Windows PowerShell, không sửa quyền User/Machine hoặc ACL của tài nguyên tổ chức. Mẫu tạo một directory ngẫu nhiên trong thư mục tạm, tạo một file văn bản và xem metadata, sau đó dọn đúng directory vừa tạo.

```powershell
$demoDir = Join-Path ([IO.Path]::GetTempPath()) `
    ('permission-demo-' + [Guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $demoDir -ErrorAction Stop |
    Out-Null

try {
    $demoFile = Join-Path $demoDir 'note.txt'
    $utf8 = New-Object System.Text.UTF8Encoding($false)

    [IO.File]::WriteAllText($demoFile, 'Hello', $utf8)

    Get-Item -LiteralPath $demoFile |
        Select-Object FullName, Length, Attributes

    Get-Acl -LiteralPath $demoDir |
        Select-Object Owner, AccessToString

    & icacls.exe $demoFile
}
finally {
    Remove-Item -LiteralPath $demoDir -Recurse -Force `
        -ErrorAction SilentlyContinue
}
```

**Giới hạn và điều kiện:**

- Chỉ chạy trên **Windows** khi có `icacls.exe`, `Get-Acl` và quyền ghi thư mục tạm.
- Thư mục có tên sinh ngẫu nhiên bởi code; không thay `$demoDir` bằng directory khác.
- Script **không grant/deny ACL**, chỉ đọc ACL do hệ thống áp dụng cho file mới.
- `Remove-Item -Recurse` chỉ nên dùng khi chắc chắn đây là directory bài thử sở hữu; `finally` không bảo đảm dọn trong mọi kiểu tắt process.
- Nếu path bị thay thế bởi tác nhân khác trong khi chạy, phải dừng và kiểm tra, không tiếp tục xóa một cách mù quáng.
- Không đăng output ACL có tên tài khoản/nhóm nội bộ lên nơi công khai.

### 20.1. Vì sao script không dùng `Set-Acl`?

Mục tiêu học là **quan sát quyền**, không sửa security descriptor. Trong môi trường doanh nghiệp, `Set-Acl` không phải một lệnh “vô hại”; nó có thể ảnh hưởng nhiều tài khoản và quyền kế thừa.

Trước khi sửa ACL thật, luôn xác định **trạng thái mong muốn** và **đối tượng sở hữu**, không suy rằng một dòng `(RX)` là thiếu và cần `/grant F`.

## 21. Chạy `.exe`, `.cmd` và `.ps1` trên Windows không có cùng bộ kiểm tra

### 21.1. Executable `.exe`

Một `.exe` chạy trên Windows chịu quy tắc Windows access check và các lớp security policy có thể áp dụng, ví dụ AppLocker/Windows Defender Application Control (WDAC), antivirus hoặc chính sách tổ chức. Khả năng liệt kê/đọc file không phải bảo đảm được tạo process executable.

Nếu một `.exe` có ACL cho phép chạy nhưng bị chính sách chặn, **sửa NTFS ACL không phải cách sửa đúng**.

### 21.2. Batch `.bat` / `.cmd`

Khi chạy batch qua CMD, `cmd.exe` là interpreter đọc/xử lý nội dung batch. Quyền đọc file, quyền traversing path, policy và cách CMD được khởi chạy đều liên quan. **Không mô hình hóa batch như một POSIX ELF binary chỉ cần bit `x`**; Windows không dùng bộ ba `chmod rwx` cho `.cmd` theo cách Linux.

Ví dụ từ CMD:

```bat
call ".\trusted-task.cmd"
```

Chỉ dùng khi file **thực sự tồn tại và đáng tin**. `call` có ý nghĩa luồng điều khiển batch-to-batch; nó **không nâng quyền** và không bỏ qua ACL.

### 21.3. PowerShell `.ps1`

Trong PowerShell:

```powershell
& '.\trusted-task.ps1'
```

đòi PowerShell có thể đọc/script được phép thực thi theo chính sách áp dụng, cùng quyền filesystem và các giới hạn khác. Windows PowerShell và PowerShell 7+ có thể khác về module/runtime, nhưng `&` **không phải yêu cầu elevation**.

Trên Windows còn có **PowerShell execution policy**, có thể xem:

```powershell
Get-ExecutionPolicy -List
```

Execution policy **khác ACL** và **không phải security boundary toàn diện**. Đừng tự chạy `Set-ExecutionPolicy Bypass` chỉ vì một script báo lỗi; hãy xác minh nguồn, chữ ký và policy tổ chức.

### 21.4. `Run as administrator` không phải thay thế phân tích quyền

Elevation có thể thay token và khả năng truy cập, nhưng cũng khiến lệnh thao tác với quyền rộng hơn. Nếu script có lỗi đường dẫn hoặc wildcard, hậu quả có thể tăng mạnh.

Nguyên tắc: **đọc lỗi → xác định process identity → kiểm tra đúng ACL/policy → sửa phạm vi nhỏ nhất**, thay vì mặc định chạy elevated.

## 22. ACL NTFS, quyền chia sẻ mạng và access hiệu lực

Một file trên đường dẫn UNC như:

```text
\\server\share\folder\report.csv
```

có thể chịu **ít nhất hai lớp kiểm tra**:

1. **Share permissions** ở cấp SMB share.
2. **Filesystem permissions/NTFS ACL** trên server.

Kết quả access hiệu lực qua share phụ thuộc **cả hai**, cùng identity/trust/network authentication và policy liên quan. Một ACL trên file có `(M)` chưa chắc cho phép ghi qua share nếu share chỉ cho Read.

### 22.1. Vì sao truy cập local được nhưng qua UNC bị chặn?

Các khả năng:

- Share permission khác NTFS DACL.
- Token hoặc credential dùng để truy cập server khác tài khoản local.
- Nhóm domain chưa có trong token/session.
- File bị lock hoặc application policy can thiệp.
- Host/mạng/chia sẻ không sẵn có, không nhất thiết là ACL.

**Không chỉnh quyền Machine hoặc thay ACL file ở client** để sửa sự cố share trên server khi chưa xác định chỗ kiểm tra thực sự.

### 22.2. Service và CI runner có danh tính khác

Windows Service chạy dưới LocalSystem, NetworkService hoặc domain service account sẽ có access token khác user tương tác. Một CI runner cũng có thể chạy như service và không có mapped drive của session người dùng.

Khi job thất bại:

- Kiểm tra **tài khoản thực của service/agent**.
- Xác định path local, UNC hoặc mounted drive.
- Kiểm tra effective access theo đúng tài khoản và share.
- Cấp quyền tối thiểu theo quy trình owner.
- Không dùng “Everyone: Full control” chỉ để job qua lỗi.

## 23. WSL, container và filesystems kết hợp

Trong WSL, cùng máy Windows nhưng process Linux có UID/GID và cơ chế POSIX. Tuy nhiên, filesystems được mount từ Windows (ví dụ những đường `/mnt/c/...` trong cấu hình thông dụng) còn có hành vi **mapping quyền và NTFS ACL**.

### 23.1. Không coi `chmod` trong WSL là toàn quyền với NTFS

Tùy DrvFS mount options và metadata, `chmod` trong WSL có thể:

- Thể hiện mode POSIX theo cách suy diễn.
- Lưu thông tin mode trong metadata khi cấu hình cho phép.
- Vẫn bị giới hạn bởi ACL và quyền của tài khoản Windows tương ứng.

Vì vậy, một file có mode nhìn như `rwxrwxrwx` trong WSL **không đồng nghĩa** Windows access token của một process khác có full control trên NTFS.

### 23.2. Container có danh tính và mount riêng

Một process trong container có thể chạy với UID/GID riêng, user namespace hoặc bind mount có owner/mode khác host. Mount `ro`/`noexec`, policy và ACL ở host vẫn có thể chi phối kết quả.

Nếu một container báo Permission denied, đừng tự `chmod -R` cả volume của host. Trước tiên xác định process identity **trong container**, mount options, UID mapping và ownership của dữ liệu.

## 24. Chẩn đoán lỗi “Permission denied” trên Linux theo thứ tự

Giả sử:

```bash
./tools/report.sh
```

không chạy được.

### Bước 1 — Xác định lỗi thật

Ghi nhận stderr và exit status. Bash thường trả status **126** cho command được tìm thấy nhưng không thể thực thi, và **127** khi không tìm thấy command theo các trường hợp thông dụng.

**126/127 chỉ là gợi ý của shell**, không phải phân loại kernel tuyệt đối: interpreter bị thiếu, file format lỗi, shell khác hoặc launcher có thể cho thông báo/mã khác. Không suy chỉ từ exit code.

### Bước 2 — Kiểm tra danh tính

```bash
id
```

Nếu service/CI khác user, kiểm tra **trong đúng môi trường lỗi**.

### Bước 3 — Kiểm tra file có tồn tại và mode không

```bash
ls -l -- ./tools/report.sh
```

Nếu file thiếu `x`, đó có thể là nguyên nhân khi dùng `./tools/report.sh`. Nhưng **chưa đủ để kết luận**.

### Bước 4 — Kiểm tra các directory cha

```bash
ls -ld -- . ./tools
```

Trên Linux có `namei`:

```bash
namei -l -- ./tools/report.sh
```

Thiếu traverse trên một directory cha có thể làm file không mở được dù có quyền trên file.

### Bước 5 — Kiểm tra ACL, mount, shebang

```bash
getfacl -p -- ./tools/report.sh
```

chỉ khi `getfacl` có sẵn và bạn được phép xem. Nếu mode và ACL đều phù hợp, xét tiếp mount `noexec`, symlink target, interpreter trong shebang, line endings và MAC policy.

### Bước 6 — Thử hành vi có giới hạn

Nếu file là **script đáng tin**, có thể đối chiếu kết quả giữa direct execution và đưa cho interpreter trong môi trường thử nghiệm; không thực thi script chưa xác minh chỉ để “xem có chạy được không”.

```bash
# Chi mo ta, khong chay voi script khong tin cay.
# ./tools/report.sh
# bash ./tools/report.sh
```

Nếu `bash script.sh` chạy mà `./script.sh` không, đó là **dấu hiệu** hướng tới execute bit, mount/shebang hoặc cơ chế thực thi trực tiếp. Cần xác minh thêm, không tự động `chmod 777`.

### Bước 7 — Sửa tối thiểu và xác minh lại

Nếu file do bạn sở hữu, đã xem nội dung, và mục tiêu **thực sự cần** direct execution:

```bash
# CHI CHAY TREN FILE BAN SO HUU VA DA XAC MINH.
# chmod u+x -- ./tools/report.sh
```

Nếu lỗi do directory cha hoặc ACL công việc, cần owner/admin sửa **đúng đối tượng** và kiểm tra lại. Không chạy recursively, không cấp quyền cho mọi người và không chỉnh các lớp bảo mật được tổ chức chủ đích áp dụng.

## 25. Chẩn đoán lỗi đọc file: tệp, directory hay ứng dụng?

Giả sử:

```bash
cat ./data/input.txt
```

báo **Permission denied**.

Kiểm tra:

1. `id`: identity của process.
2. `ls -ld . ./data`: directory cha có traverse không?
3. `ls -l ./data/input.txt`: file cấp `r` cho lớp phù hợp không?
4. ACL `getfacl` nếu được hỗ trợ.
5. Mount, NFS/SMB server permissions và policy liên quan.
6. Symlink/reparse target nếu path là link.
7. File tồn tại và không đổi giữa lần kiểm tra và lần mở.

**Không cần execute bit trên file dữ liệu** để đọc nó. Chạy `chmod +x input.txt` không sửa được việc thiếu `r`, và còn làm file có vẻ executable không cần thiết.

### 25.1. `test -r` không thay thế việc thử mở thật

```bash
if [ -r "$file" ]; then
  printf 'Appears readable\n'
fi
```

là một phép thử nhanh, nhưng sau đó file có thể đổi quyền, biến mất hoặc bị thay qua symlink. Với chương trình sản xuất, hãy **thử mở/đọc dữ liệu thật và kiểm tra lỗi** thay vì chỉ check trước rồi giả định lần sử dụng sau an toàn.

Điều này còn gọi là rủi ro **TOCTOU** (*time of check to time of use*).

## 26. Chẩn đoán Windows “Access is denied” theo đúng lớp

Khi một file `.exe`, `.cmd` hoặc `.ps1` không chạy được, trình tự gợi ý:

1. **Process nào thất bại?** Windows Terminal, PowerShell 5.1/7+, CMD, scheduled task hay service?
2. **Tài khoản/token nào?** `whoami /user`, `whoami /groups` trong đúng ngữ cảnh.
3. **Path thật là gì?** Local NTFS, UNC share, mapped drive, OneDrive/sync folder hay mounted filesystem?
4. **Quyền đọc ACL là gì?** `Get-Acl` hoặc `icacls` trên path được phép.
5. **DACL có allow/deny/inheritance nào?** Có nhóm nào trong token liên quan?
6. **Có share permissions không?** Nếu dùng UNC, kiểm tra quyền trên server.
7. **Loại file gì?** `.exe` trực tiếp, `.cmd` qua CMD, `.ps1` qua PowerShell?
8. **Có execution policy hay application control?** AppLocker/WDAC/antivirus/chữ ký nếu có.
9. **File đã bị khóa, thay thế hoặc đổi path chưa?** Không gán mọi lỗi cho ACL.
10. **Cách sửa nhỏ nhất?** Đúng principal, đúng quyền, đúng phạm vi và có rollback.

Nếu một ứng dụng chạy khi **elevated** nhưng lỗi khi không elevated, đó là bằng chứng cho sự khác biệt token/quyền/policy, **không có nghĩa nên chạy production toàn bộ bằng admin**.

### 26.1. `Test-Path` không đủ kết luận access

PowerShell:

```powershell
Test-Path -LiteralPath '.\report.txt'
```

có thể cho biết trạng thái quan sát path theo ngữ cảnh. Nhưng kết quả **không chứng minh** bạn có thể mở file để đọc, thực thi nội dung, ghi hay xóa; path còn có thể đổi ngay sau phép thử.

Với thao tác đọc thật:

```powershell
try {
    $data = Get-Content -LiteralPath '.\report.txt' `
        -ErrorAction Stop

    'Read operation completed'
}
catch {
    "Read failed: $($_.Exception.Message)"
}
```

Chỉ dùng với **file bạn được phép đọc**. Không in `$data` nếu có thể chứa secret; sample chỉ kiểm tra thao tác, không tự sửa permission.

## 27. So sánh POSIX và Windows cho cùng một mục tiêu

| Mục tiêu | Linux/Bash/POSIX | Windows/PowerShell/CMD |
| --- | --- | --- |
| Xem process identity | `id`, `id -nG`. | `whoami /user`, `whoami /groups`. |
| Xem quyền file | `ls -l`, `stat`, `getfacl`. | `Get-Acl`, `icacls`. |
| Xem quyền directory | `ls -ld`, `getfacl`. | ACL của folder, inheritance, security descriptor. |
| Đọc file | File `r` + traverse trên path, xét ACL/policy. | DACL cho Read, token, share/policy. |
| Đi vào directory | Search/traverse `x` trên directory. | Traverse/lookup, với Windows-specific privilege và ACL semantics. |
| Liệt kê directory | `r` directory, thường phối hợp `x` để stat entry. | List folder rights và ACL. |
| Tạo/xóa entry | Thường directory `w+x`, xét sticky/ACL/policy. | Write/Modify/Delete/Delete child và DACL/share. |
| Chạy binary | File executable + path traverse + loader/mount/policy. | Execute file rights + token/DACL + application control/policy. |
| Chạy script | Direct `./script` khác `bash script`. | `cmd.exe` đọc `.cmd`, PowerShell xử lý `.ps1`, policy/ACL tương ứng. |
| Thay quyền | `chmod`, `setfacl` khi được phép. | `icacls`, `Set-Acl`, GUI với quyền phù hợp. |
| Quyền cao | Root/capabilities/`sudo` theo policy. | Elevated token/privileges/ACL theo UAC/policy. |
| Lỗi do môi trường | UID/GID/ACL/umask/mount/SELinux/container. | Token/NTFS/share inheritance/UAC/AppLocker/WDAC/service account. |

**Hai hệ có cùng mục tiêu bảo vệ tài nguyên nhưng không phải cùng mô hình quyền.** Đừng tìm một bảng ánh xạ chmod-to-icacls một-một.

## 28. Những tình huống vận hành cần suy luận đủ lớp

### 28.1. Script nhìn thấy nhưng không chạy

```text
-rw-r--r-- 1 alice team 450 report.sh
```

- Owner có thể đọc file.
- Không có execute bit.
- `./report.sh` thường không chạy trực tiếp được.
- `bash report.sh` có thể chạy **nếu Bash đọc được file và nội dung hợp lệ**.
- Nếu thật sự muốn direct execution, owner có thể cần cấp **`u+x`** sau khi xác minh mã và policy.

Không cần `chmod 777`.

### 28.2. File mode cho phép read nhưng không mở được

```text
/srv/private/data.txt
```

Giả sử file có `644`, nhưng `/srv/private` không cấp `x` cho process. Việc file có `r` cho others **không giải quyết** thiếu traverse trên directory cha.

Kiểm tra từng thành phần path và ACL, thay vì chỉ mode file.

### 28.3. File read-only nhưng tên vẫn bị xóa

Giả sử file `0444` trong directory được chia sẻ với `w+x` và không có sticky/ACL ngăn cản. Người dùng có thể xóa directory entry, dù không sửa nội dung file.

Nếu muốn chống xóa, phải xét **directory permission/policy**, không chỉ `chmod 444 file`.

### 28.4. CI runner tạo file mà người phát triển không sửa được

Runner có thể chạy UID/GID khác, tạo file với `umask 077`, default ACL khác hoặc ghi lên bind mount. Người phát triển có thể đọc được directory nhưng không có quyền ghi file.

Cách xử lý: xác nhận identity của runner, ownership, ACL, directory chính sách và output artifact workflow. **Không chạy `sudo chmod -R 777` lên workspace**.

### 28.5. Windows local đọc được, share không đọc được

NTFS DACL có thể cấp Read, nhưng SMB share permission hoặc credential remote lại chặn. Phải xác định cách process kết nối UNC và quyền trên **server**, không chỉnh local ACL một cách mù quáng.

### 28.6. Script PowerShell bị chặn dù đọc được

`.ps1` có thể đọc được và ACL không có deny, nhưng execution policy, chữ ký hoặc application control chặn thực thi. Không giảm ACL hoặc dùng execution-policy bypass trước khi xác định chính sách và nguồn script.

## 29. Các lỗi và hiểu lầm phổ biến

| Hiểu lầm | Vì sao sai | Hướng đúng |
| --- | --- | --- |
| “Có `r` trên directory là mở được mọi file.” | Còn cần traverse `x` và file permission. | Kiểm tra từng directory cha và file. |
| “Không thấy tên file thì chắc không mở được.” | Directory `x` có thể cho lookup tên đã biết dù không có `r`. | Phân biệt list và traverse. |
| “Có `w` trên file là xóa file được.” | Unlink chủ yếu dựa directory entry và các policy. | Kiểm tra directory cha, sticky bit, ACL. |
| “File `444` không thể bị xóa.” | Directory có thể cho phép unlink. | Bảo vệ directory và policy phù hợp. |
| “Thiếu quyền thì chmod 777.” | Cấp quyền quá rộng, có thể nguy hiểm. | Cấp quyền tối thiểu đúng đối tượng. |
| “chmod +x làm mọi script chạy được.” | Còn shebang, interpreter, parent traverse, noexec, format. | Chẩn đoán từng lớp. |
| “Có file trong PATH là gọi được.” | Lookup, execute, ACL, owner/path có thể chặn. | Kiểm tra executable và directory. |
| “umask thay file đang tồn tại.” | Umask ảnh hưởng file tạo mới. | Dùng quản lý mode/ACL đúng scope. |
| “`ls -l` là effective rights tuyệt đối.” | ACL, mask, mount, MAC, user/group vẫn tác động. | Xem ACL, identity và policy. |
| “Nếu là owner luôn đọc được trên Windows.” | DACL/token/policy có thể giới hạn. | Kiểm tra access thực tế. |
| “Administrator luôn có mọi quyền ngay.” | UAC token/elevation và ACL/policy khác nhau. | Chọn account/token phù hợp. |
| “Share Read thì NTFS Write vẫn ghi được qua UNC.” | Hai lớp quyền có thể hạn chế nhau. | Kiểm tra share và NTFS trên server. |
| “PowerShell script chạy không được là do NTFS ACL.” | Execution policy/WDAC/module/engine cũng có thể chặn. | Xác định lỗi và chính sách thực. |
| “`Test-Path` true là đã có quyền dùng.” | Chỉ là một phép kiểm tra tại một thời điểm. | Thử thao tác thật và xử lý lỗi. |
| “WSL chmod giải quyết mọi NTFS permission.” | DrvFS mapping và Windows ACL có thể áp dụng. | Kiểm tra cả WSL mount và Windows ACL. |
| “File có thể chạy trong terminal của tôi thì CI cũng chạy.” | Identity, group, mount, PATH/launcher khác. | Test đúng môi trường CI. |
| “Có bit execute nghĩa là file đáng tin.” | Bit `x` không xác minh nội dung, nguồn hay chữ ký. | Review code và trust executable. |
| “Permission denied luôn là mã thoát 126.” | Shell/OS/tool có nhiều trường hợp khác. | Đọc stderr, exit status và ngữ cảnh. |

## 30. Checklist trước khi sửa quyền thật

1. **Đã xác định đúng process và danh tính?** Không dùng danh tính terminal khác để suy luận.
2. **Đang đọc, chạy, tạo, xóa hay đổi tên?** Quyền cần thiết khác nhau.
3. **Đối tượng nào thực sự bị chặn?** File, directory cha, interpreter, share hay policy?
4. **Đã xem đường dẫn đầy đủ?** Path, symlink target, CWD, mount?
5. **Đã xem owner/group và ACL?** Không chỉ mode `ls -l`.
6. **Có rủi ro file hoặc directory dùng chung không?** Xác định owner vận hành.
7. **Có thể test bằng thao tác chỉ đọc?** Ưu tiên `id`, `ls`, `getfacl`, `Get-Acl`, `icacls`.
8. **Có default ACL, sticky/setgid hoặc umask?** Nhất là file vừa được tạo.
9. **Có mount `noexec`/`ro`, MAC hoặc container policy?**
10. **Trên Windows, có UAC/share permissions/application control?**
11. **Có thể sửa bằng cấu hình đúng tài khoản/launcher?** Tránh cấp quyền rộng cho mọi user.
12. **Nếu cần chỉnh quyền, thao tác có giới hạn vào một object?** Tránh recursive.
13. **Đã backup quyền trước khi thay?** Nhất là DACL, nhóm, shared directories.
14. **Có kế hoạch rollback và xác minh quyền hậu thay đổi?**
15. **Test có xác nhận cả thao tác thành công và quyền người không liên quan vẫn bị chặn?**
16. **Có đang lộ secret/path nội bộ trong log chẩn đoán không?**
17. **Nếu cần script executable, đã review mã và interpreter chưa?** Quyền `x` không phải chứng nhận an toàn.

## 31. Bài thực hành

### Bài A — Đọc mode trên file

Giả sử:

```text
-rwxr-x--- 1 alice dev 250 tool.sh
```

Hãy cho biết quyền của owner, group, others. User khác nhóm `dev` có thể đọc nội dung theo mode truyền thống không? Còn nếu ACL có entry riêng thì kết luận có thay đổi không?

### Bài B — `rwx` của directory khác file thế nào?

Một directory có `r-x` và một directory khác có `--x`. So sánh khả năng **liệt kê tên**, **đi qua một tên đã biết**, **đọc file bên trong** khi file có quyền riêng phù hợp. Tại sao `x` trên directory không có nghĩa “thực thi thư mục”?

### Bài C — Truy cập đường dẫn nhiều tầng

Cho:

```text
/srv          drwxr-xr-x
/srv/private  drwx------
/srv/private/report.txt  -rw-r--r--
```

Một user thuộc lớp others, không phải owner/đặc quyền, có đọc được `report.txt` bằng path đầy đủ không? Chỉ ra directory nào chặn và vì sao tăng quyền đọc trên file **không đủ**.

### Bài D — Đọc khác chạy

Một script hợp lệ có mode `-rw-r-----`. Giả sử owner có thể traverse directory chứa nó và Bash đã được cài. So sánh:

```bash
cat script.sh
bash script.sh
./script.sh
```

Quyền nào thường cần cho từng lệnh? Vì sao `bash script.sh` không chứng minh direct execute được phép?

### Bài E — Byte của shebang và quyền

Một script có mode `755`, nhưng shebang trỏ tới interpreter không tồn tại hoặc file chứa CRLF bất thường. Có thể vẫn lỗi khi `./script.sh` không? Nêu ba nhóm nguyên nhân khác **thiếu execute bit**.

### Bài F — Quan sát an toàn trong thư mục tạm

Chạy hoặc đọc giải thích ví dụ `mktemp -d` ở phần 9 trong một môi trường thử được phép. Ghi lại mode directory, mode file, việc gọi `/bin/sh` trước `chmod`, và direct execution sau `chmod u+x`.

Tại sao ví dụ dùng **subshell**, `umask 077` và cleanup giới hạn hai file?

### Bài G — `umask` và mode tạo file

Giả sử một chương trình yêu cầu mode `0666` cho file và `0777` cho directory. Dự đoán kết quả điển hình với `umask 022`, `027`, `077`. Một default ACL có thể làm dự đoán mode truyền thống khác đi như thế nào?

### Bài H — File chỉ đọc vẫn bị xóa

Một file có mode `0444` trong directory `0777` không có sticky bit. Theo mode truyền thống, vì sao người dùng khác có thể unlink tên file? Điều gì thay đổi nếu directory có sticky bit hoặc ACL deny?

Không cần thực hiện xóa file để làm bài.

### Bài I — ACL và mask

Cho output giả định:

```text
user::rwx
user:bob:rwx
group::r-x
mask::r-x
other::---
```

Vì sao `user:bob:rwx` **không nhất thiết** có quyền write hiệu lực khi `mask::r-x`? Tại sao `ls -l` không đủ để kết luận mọi quyền của user có tên?

### Bài J — `noexec` và script interpreter

Một script mode `755` nằm trên mount `noexec`. Tại sao direct execution có thể bị chặn? Nếu nó vẫn đọc được bằng Bash interpreter ở nơi khác, điều đó cho thấy `noexec` có giới hạn bảo mật nào?

### Bài K — Kiểm tra danh tính trong CI

Một file output do CI runner tạo không thể được người phát triển sửa. Hãy kiểm tra theo giả thuyết UID/GID, groups, `umask`, default ACL, mount và ownership. Đề xuất cách sửa **đúng process tạo artifact** thay vì `chmod -R 777` cả workspace.

### Bài L — Phân biệt NTFS ACL với chmod

Trên Windows, một file có ACL `Read & execute` cho một nhóm. Tại sao không thể dịch đơn giản thành một phép `chmod 550` có hiệu quả như nhau? Nêu vai trò của token, ACE, inheritance và application control.

### Bài M — Đọc ACL Windows

Trong một directory Windows bạn được phép xem, dùng `whoami /user`, `whoami /groups`, `Get-Acl` hoặc `icacls` với path tường minh. Xác định owner và ít nhất hai ký hiệu ACL như `(RX)`, `(I)`, `(M)`.

Không dùng `icacls /grant`, `Set-Acl` hoặc sửa ACL thật.

### Bài N — File thấy được nhưng không chạy được trên Windows

Một `.exe` có mặt trên đĩa và đọc được, nhưng khi chạy báo Access denied. Liệt kê những nhóm nguyên nhân cần điều tra: NTFS execute rights, process token/UAC, AppLocker/WDAC, antivirus, đường dẫn share và tình trạng file. Vì sao “Run as administrator” không phải bước sửa mặc định?

### Bài O — `.cmd`, `.ps1` và `.exe`

So sánh cách CMD chạy `.cmd`, PowerShell thực thi `.ps1`, Windows tạo process `.exe` và Bash chạy `./script.sh`. Quyền/policy của interpreter, execution policy và native executable khác nhau ở những điểm nào?

### Bài P — UNC share và quyền hiệu lực

Một user được cấp Modify trong NTFS DACL nhưng share chỉ cho Read. Khi truy cập qua `\\server\share\file.txt`, có thể ghi file không? Vì sao một local path trên server có thể cho kết quả khác? Tài khoản nào phải được kiểm tra nếu ứng dụng chạy dưới service account?

### Bài Q — WSL và NTFS

Một file trong `/mnt/c/...` của WSL hiển thị mode có `x`, nhưng một process Windows khác vẫn không chạy được. Nêu vì sao phải xét DrvFS mount options, NTFS ACL và identity của process Windows, thay vì kết luận `chmod +x` đã giải quyết.

### Bài R — Command lookup và PATH

Bạn gọi `tool` từ Bash nhưng nhận Permission denied. Hãy thiết kế chuỗi kiểm tra `type -a`, `command -v`, quyền executable, `x` các directory cha, ACL, mount `noexec` và interpreter khi có. Tại sao một directory PATH writable bởi người không tin cậy là nguy hiểm?

### Bài S — Đánh giá rủi ro trước `chmod -R`

Một đồng nghiệp đề xuất:

```bash
# KHONG CHAY
chmod -R 777 /srv/project
```

Hãy chỉ ra ít nhất năm rủi ro và đề xuất quy trình thay thế: xác định process identity, thao tác cần thiết, object cụ thể, owner/group, ACL, mode tối thiểu, backup, test và rollback.

### Bài T — Case study tổng hợp Linux và Windows

Một ứng dụng mới triển khai có hai lỗi:

- Linux CI: `./scripts/generate.sh` báo Permission denied.
- Windows service: không đọc được `\\server\share\config.json`.

Hãy viết hai checklist chẩn đoán riêng. Trong cả hai trường hợp, xác định **danh tính process**, **đối tượng và thao tác bị chặn**, **cơ chế quyền cụ thể**, **các lớp khác ngoài file permission**, và **cách sửa ít đặc quyền nhất**. Vì sao cùng một thông điệp “permission denied” không có nghĩa dùng chung một lệnh sửa quyền?

**Kết quả cần đạt:** người học phân biệt được quyền **đọc, ghi, chạy file** với quyền **liệt kê, đi xuyên và sửa entry của directory**; hiểu UID/GID, owner/group/others, POSIX mode, `umask`, ACL, sticky/setgid, mount/policy; biết vì sao `./script.sh` khác `bash script.sh`; biết quan sát bằng `id`, `ls`, `stat`, `namei`, `getfacl`, đồng thời hiểu NTFS DACL, token, inheritance, share permissions, `icacls`/`Get-Acl` trên Windows. Khi gặp lỗi quyền, người học sẽ xác định đúng **process–thao tác–đối tượng–cơ chế**, tránh `chmod 777`/cấp Full control tràn lan và kiểm chứng thay đổi với quyền tối thiểu.
