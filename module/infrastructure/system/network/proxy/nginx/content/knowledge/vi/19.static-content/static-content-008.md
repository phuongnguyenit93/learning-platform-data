# Quyền tệp, quyền thư mục và chính sách truy cập của hệ điều hành

## 1. Nginx có tìm thấy file nhưng vẫn không đọc được

Trong chương **Nội dung tĩnh** của module **NETWORK_PROXY_NGINX**, Nginx phục vụ website và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Các chủ đề mở rộng gồm cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Khi phục vụ file tĩnh, cấu hình `root` hoặc `alias` chỉ xác định đường dẫn filesystem. Hệ điều hành vẫn quyết định tiến trình Nginx có được phép đi tới và đọc file đó hay không.

Một request có thể ánh xạ đúng tới `/srv/www/site/assets/app.css`, file thực sự tồn tại, nhưng Nginx vẫn trả 403 vì worker không có quyền đọc file hoặc không có quyền traverse một thư mục cha. Ngược lại, file có quyền Unix phù hợp vẫn có thể bị SELinux, AppArmor, systemd sandbox hoặc container mount policy chặn.

Cần phân biệt hai câu hỏi:

1. **Nginx đang tìm file ở đâu?** Kiểm tra `location`, `root`, `alias` và `$request_filename`.
2. **Worker có được phép truy cập file đó không?** Kiểm tra user/group, mode, ACL, quyền trên mọi thư mục cha và các chính sách hệ điều hành.

Sau bài này, bạn có thể:

- Xác định user/group thực tế của Nginx worker.
- Giải thích quyền đọc file và quyền traverse thư mục trên Unix/Linux.
- Tạo mô hình owner/group/mode phù hợp cho nội dung web tĩnh.
- Sử dụng `chmod`, `chown`, setgid, umask và POSIX ACL đúng mục đích.
- Nhận biết giới hạn do SELinux, AppArmor, systemd và container tạo ra.
- Phân biệt 403 do filesystem với 404 do ánh xạ hoặc file không tồn tại.
- Thiết kế thư mục public, upload và private theo nguyên tắc quyền tối thiểu.
- Thực hành kiểm tra quyền bằng `namei`, `stat`, `getfacl`, log Nginx và một lab độc lập.

## 2. Nginx truy cập file bằng danh tính nào?

### 2.1. Master process và worker process

Trong cấu hình Nginx thông thường trên Linux, master process có thể chạy với quyền root để bind port đặc quyền, đọc cấu hình và quản lý worker. Các worker xử lý request thường chạy bằng user ít quyền hơn. Directive `user` ở context chính khai báo user/group mà worker sẽ dùng:

```nginx
user nginx nginx;

worker_processes auto;
```

Trên một số hệ điều hành hoặc gói cài đặt, tên phổ biến là `www-data`; trên hệ khác là `nginx`. Không giả định tên user chỉ dựa trên distro. Một số container hoặc môi trường unprivileged chạy master ngay dưới user thường; khi đó hành vi có thể khác cấu hình máy chủ truyền thống.

Quyền đọc file được đánh giá theo danh tính của **worker xử lý request**, không phải theo user đang đăng nhập SSH hay quyền root của master. Vì vậy, thử `cat file` bằng tài khoản quản trị thành công không chứng minh worker cũng đọc được file.

### 2.2. Xác định worker user đang chạy

Kiểm tra process:

```bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
```

Kết quả thường có master process và một hoặc nhiều dòng `nginx: worker process`. Ghi lại user/group của worker.

Có thể xem cấu hình đang được Nginx nạp:

```bash
sudo nginx -T 2>&1 | grep -E '^[[:space:]]*user[[:space:]]'
```

`nginx -T` in cấu hình đầy đủ; chỉ lọc phần cần xem và tránh phát tán output nếu file cấu hình có thông tin nhạy cảm.

Kiểm tra danh tính của một worker cụ thể:

```bash
ps -o pid,user,group,comm -p <WORKER_PID>
grep -E '^(Uid|Gid|Groups):' /proc/<WORKER_PID>/status
```

Các trường `Uid`, `Gid` và `Groups` giúp xác định UID, GID và supplementary groups của process. Đây là thông tin quan trọng khi quyền truy cập dựa trên group hoặc ACL.

### 2.3. Không nhầm user Nginx với user deploy

Một mô hình thường dùng:

| Vai trò | User/group ví dụ | Trách nhiệm |
| --- | --- | --- |
| Quản lý mã nguồn/deploy | `deploy` | Cập nhật file website |
| Nginx worker | `www-data` hoặc `nginx` | Đọc và gửi nội dung tới client |
| Backend upload | User riêng của ứng dụng | Ghi file upload vào vùng được cấp quyền |
| Quản trị hệ thống | `root` hoặc sudo | Quản lý owner, group, service và policy |

Nginx worker thường chỉ cần quyền đọc nội dung tĩnh. Không cần cho worker sở hữu toàn bộ website hoặc có quyền ghi vào thư mục deploy. Tách user deploy và user phục vụ web giúp giảm thiệt hại nếu một tiến trình web bị xâm nhập.

## 3. Quyền Unix: owner, group và others

### 3.1. Ba lớp quyền cơ bản

Một file hoặc thư mục Unix có owner, group và các bit quyền:

- **Owner:** người dùng sở hữu inode.
- **Group:** nhóm gắn với inode.
- **Others:** các user còn lại.
- **Read (`r`):** đọc nội dung file; với thư mục là đọc danh sách tên entry.
- **Write (`w`):** sửa nội dung file; với thư mục là tạo, xóa hoặc đổi tên entry (còn phụ thuộc quyền trên thư mục).
- **Execute (`x`):** chạy file thực thi; với thư mục là traverse/search để truy cập entry bên trong.

Ví dụ:

```bash
ls -l /srv/www/site/index.html
```

Kết quả minh họa:

```text
-rw-r----- 1 deploy www-data 2450 Dec  6 10:00 index.html
```

`rw-r-----` có nghĩa owner được đọc/ghi, group chỉ được đọc, others không có quyền. Nếu worker thuộc group `www-data`, nó có thể đọc file; nếu không thuộc owner/group phù hợp thì quyền others là `---` và request sẽ bị từ chối.

### 3.2. Quyền trên thư mục khác quyền trên file

Đây là điểm thường gây nhầm lẫn:

| Quyền thư mục | Ý nghĩa |
| --- | --- |
| `r` | Đọc danh sách tên file/entry trong thư mục |
| `w` | Tạo, xóa, đổi tên entry (thường cần cả `x`) |
| `x` | Traverse/search: truy cập một entry đã biết tên trong thư mục |

Để đọc file `/srv/www/site/index.html`, worker cần:

1. Quyền `x` trên `/srv`.
2. Quyền `x` trên `/srv/www`.
3. Quyền `x` trên `/srv/www/site`.
4. Quyền `r` trên `index.html`.

Worker không nhất thiết cần quyền `r` trên mọi thư mục cha nếu chỉ truy cập một tên file đã biết. Tuy nhiên, thao tác liệt kê thư mục cần `r` và `x` trên chính thư mục đó. Nginx `autoindex` cần khả năng đọc danh sách; phục vụ một file cụ thể không đồng nghĩa phải bật directory listing.

Sơ đồ:

```text
/                         x cần để đi vào /srv
└── srv/                  x cần để đi vào /srv/www
    └── www/              x cần để đi vào /srv/www/site
        └── site/         x cần để tìm index.html
            └── index.html   r cần để đọc nội dung
```

Nếu chỉ một thư mục cha thiếu quyền `x`, file con có thể vẫn hiện `-rw-r--r--` nhưng worker không thể mở file bằng đường dẫn đầy đủ.

### 3.3. Quyền dạng số bát phân

Mỗi nhóm quyền được biểu diễn bằng tổng:

| Bit | Giá trị |
| --- | ---: |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |

Ví dụ:

| Mode | Ý nghĩa |
| --- | --- |
| `0644` | Owner đọc/ghi; group và others đọc |
| `0640` | Owner đọc/ghi; group đọc; others không quyền |
| `0755` | Owner toàn quyền; group/others đọc và traverse |
| `0750` | Owner toàn quyền; group đọc và traverse; others không quyền |
| `0700` | Chỉ owner có toàn quyền |
| `0777` | Mọi user đọc/ghi/traverse; thường không phù hợp cho web content |

Số `0` đầu giúp thể hiện mode bát phân. Có thể đọc `0640` thành `rw-r-----`.

### 3.4. Nginx cần quyền gì cho từng tác vụ?

| Tác vụ | Quyền hệ điều hành thường cần |
| --- | --- |
| Phục vụ file tĩnh đã biết tên | `x` trên từng thư mục cha và `r` trên file |
| Phục vụ `index.html` | Traverse tới thư mục và `r` trên file index |
| Liệt kê thư mục bằng autoindex | `r` và `x` trên thư mục |
| Ghi file upload | `w` và `x` trên thư mục đích, cùng quyền cần thiết trên file |
| Xóa/đổi tên file trong thư mục | `w` và `x` trên thư mục chứa entry |
| Chỉ đọc nội dung website | Không cần quyền ghi trên file hoặc thư mục |

Đối với nội dung tĩnh, hãy cấp quyền đọc tối thiểu cho worker. Nếu một ứng dụng cần ghi upload, cấp quyền ghi cho user của ứng dụng trong thư mục upload riêng, không mở quyền ghi trên toàn bộ document root.

## 4. Mô hình owner/group/mode an toàn

### 4.1. Tách deploy owner khỏi worker

Một cấu trúc triển khai phổ biến:

```text
/srv/www/site/
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
└── images/
    └── logo.png
```

Giả sử user deploy là `deploy`, group đọc của Nginx là `www-data`. Có thể dùng:

- Thư mục: owner `deploy`, group `www-data`, mode `0750`.
- File: owner `deploy`, group `www-data`, mode `0640`.
- Worker là thành viên group `www-data`.
- Worker không có quyền ghi vào thư mục hoặc file website.

Lệnh mẫu:

```bash
sudo chown -R deploy:www-data /srv/www/site
sudo find /srv/www/site -type d -exec chmod 0750 {} \;
sudo find /srv/www/site -type f -exec chmod 0640 {} \;
```

Đây là ví dụ cho một cây nội dung do deploy quản lý. Trước khi áp dụng lên hệ thống thật, xác minh chính xác đường dẫn và owner hiện tại; không chạy `chown -R` trên thư mục không thuộc ứng dụng.

### 4.2. Vì sao không dùng chmod 777?

`chmod -R 777` cấp quyền đọc, ghi và traverse cho tất cả user trên toàn cây. Nếu một process khác trên máy bị xâm nhập, nó có thể sửa hoặc thay thế nội dung web. Điều này có thể biến một lỗi quyền đọc thành khả năng ghi nội dung trái phép.

Không dùng `777` để “chữa” 403. Hãy xác định worker user, group, thư mục cha và chính sách MAC rồi chỉ cấp đúng quyền cần thiết.

### 4.3. Setgid trên thư mục deploy

Bit setgid trên thư mục khiến file/thư mục mới tạo bên trong thường kế thừa group của thư mục cha thay vì group chính của user tạo file.

Ví dụ:

```bash
sudo chgrp -R www-data /srv/www/site
sudo find /srv/www/site -type d -exec chmod 2750 {} \;
```

`2` ở đầu mode là setgid. Owner vẫn có quyền ghi; group `www-data` chỉ có quyền đọc/traverse theo mode `2750`. Đây là cách giúp các file được deploy bởi nhiều user giữ group phục vụ web nhất quán.

Setgid không tự cấp quyền đọc cho group nếu mode file mới không có bit group-read. Cần phối hợp umask hoặc default ACL.

### 4.4. Umask ảnh hưởng file mới

Umask loại bỏ một số bit quyền khỏi mode mà chương trình yêu cầu khi tạo file. Ví dụ, với ứng dụng tạo file theo mode thông dụng `0666` và thư mục theo `0777`:

| Umask | File mới thường có mode | Thư mục mới thường có mode |
| --- | --- | --- |
| `0022` | `0644` | `0755` |
| `0027` | `0640` | `0750` |
| `0077` | `0600` | `0700` |

Kết quả còn phụ thuộc mode mà chương trình yêu cầu và ACL mặc định trên thư mục. Nginx không tự quyết định umask của tiến trình deploy hoặc backend tạo file. Nếu worker không đọc được file mới sau mỗi lần deploy, kiểm tra umask của pipeline tạo artifact.

## 5. POSIX ACL: cấp quyền cho worker mà không đổi owner

### 5.1. Khi group mode chưa đủ

Có lúc file thuộc về user deploy và group dự án, nhưng không thể thay group chỉ để Nginx đọc. POSIX ACL cho phép cấp quyền cụ thể cho một user hoặc group bổ sung.

Kiểm tra ACL:

```bash
getfacl /srv/www/site
getfacl /srv/www/site/index.html
```

Cấp quyền đọc cho worker trên file:

```bash
sudo setfacl -m u:www-data:r-- /srv/www/site/index.html
```

Để worker đi tới file, các thư mục cha vẫn phải cho phép traverse. Ví dụ cấp quyền `--x` cho worker trên một thư mục cha cụ thể:

```bash
sudo setfacl -m u:www-data:--x /srv /srv/www
```

Với thư mục cần liệt kê nội dung, quyền phù hợp thường là `r-x`, nhưng chỉ cấp nếu chức năng thực sự cần. Cấp ACL cho đúng cây ứng dụng; tránh thay đổi các thư mục hệ thống dùng chung một cách tùy tiện.

### 5.2. ACL mask có thể giới hạn quyền hiệu lực

POSIX ACL có `mask`, xác định quyền tối đa hiệu lực cho named user, named group và group class. Vì vậy `getfacl` có thể hiển thị entry `user:www-data:rwx` nhưng quyền hiệu lực chỉ còn `r-x` do mask.

Ví dụ đầu ra:

```text
user::rwx
user:www-data:r-x
group::r-x
mask::r-x
other::---
```

Đọc cả entry lẫn mask và trường `effective` nếu có. Không kết luận chỉ từ một dòng ACL.

### 5.3. Default ACL cho file được tạo sau này

Default ACL trên thư mục được kế thừa khi ứng dụng tạo entry mới bên trong:

```bash
sudo setfacl -m d:u:www-data:rx /srv/www/site
```

Trong thực tế, cần chọn default ACL theo mục tiêu cho file và thư mục, và kiểm tra kết quả trên file mới bằng `getfacl`. Default ACL không thể cấp quyền vượt quá mode mà chương trình yêu cầu; mask vẫn có thể giới hạn quyền hiệu lực.

Nếu pipeline deploy xóa rồi tạo lại toàn bộ thư mục, ACL cũ có thể mất. Đưa ACL cần thiết vào quy trình tạo release và xác minh sau deploy.

### 5.4. Khi nào nên chọn ACL?

Dùng group mode khi mô hình owner/group rõ ràng và đơn giản. Dùng ACL khi cần cấp quyền cho một worker hoặc nhóm đọc bổ sung mà không muốn đổi group sở hữu. ACL làm policy phức tạp hơn; ghi lại mục đích và kiểm tra bằng `getfacl` để người vận hành sau hiểu được quyền thực tế.

## 6. Các lớp chính sách ngoài quyền Unix

Quyền Unix không phải lớp kiểm soát duy nhất. Một request có thể được phép theo owner/group/mode nhưng vẫn bị hệ thống từ chối.

```mermaid
flowchart TD
    A["Nginx worker mở file"] --> B{"DAC: owner/group/mode/ACL cho phép?"}
    B -->|Không| X["Permission denied"]
    B -->|Có| C{"SELinux/AppArmor cho phép?"}
    C -->|Không| X
    C -->|Có| D{"systemd sandbox cho phép?"}
    D -->|Không| X
    D -->|Có| E{"Container mount/UID mapping cho phép?"}
    E -->|Không| X
    E -->|Có| F["Đọc file và trả response"]
```

### 6.1. SELinux

SELinux áp dụng policy dựa trên security context của process và file. Trên hệ thống dùng policy web server phổ biến, file nội dung tĩnh thường cần type phù hợp như `httpd_sys_content_t` để web server đọc. Loại `httpd_sys_rw_content_t` dành cho nội dung mà web process cần ghi theo policy tương ứng; không dùng loại writable cho toàn bộ document root nếu chỉ phục vụ tĩnh.

Kiểm tra context:

```bash
ls -Zd /srv/www/site
ls -Z /srv/www/site/index.html
```

Khôi phục context theo policy mặc định:

```bash
sudo restorecon -Rv /srv/www/site
```

Nếu đường dẫn tùy chỉnh cần context bền vững, quản trị viên có thể định nghĩa file context bằng `semanage fcontext`, rồi chạy `restorecon`:

```bash
sudo semanage fcontext -a -t httpd_sys_content_t '/srv/www/site(/.*)?'
sudo restorecon -Rv /srv/www/site
```

Tên type và policy phụ thuộc distribution, service domain và chính sách cài đặt. Trước khi gán type, kiểm tra Nginx đang chạy trong domain nào và policy nào đang áp dụng. Không tắt SELinux hoặc đặt permissive toàn hệ thống để chữa một lỗi truy cập đơn lẻ.

Tìm denial gần đây:

```bash
sudo ausearch -m AVC -ts recent
```

Nếu hệ thống không có `ausearch`, kiểm tra audit log hoặc journal theo cách quản trị của distribution.

### 6.2. AppArmor

AppArmor giới hạn process theo profile và đường dẫn. Nginx có thể đọc được file theo Unix mode nhưng profile AppArmor không cho phép đường dẫn đó.

Kiểm tra trạng thái/profile:

```bash
sudo aa-status
```

Tìm thông báo DENIED trong kernel journal hoặc log bảo mật:

```bash
sudo journalctl -k --since "15 minutes ago" | grep -i apparmor
```

Nếu profile chặn đường dẫn, hãy cập nhật profile đúng cho Nginx và reload profile theo quy trình quản trị. Chỉ cấp quyền đọc cho cây nội dung cần thiết; tránh chuyển profile sang complain/disable như một giải pháp production lâu dài.

### 6.3. systemd sandbox

Service Nginx có thể chạy với các giới hạn filesystem do systemd đặt, ví dụ `ProtectSystem`, `ReadOnlyPaths`, `InaccessiblePaths` hoặc `ReadWritePaths`. Một đường dẫn tồn tại trên host nhưng bị ẩn hoặc không thể truy cập trong namespace của service.

Xem thuộc tính service và unit thực tế:

```bash
systemctl cat nginx
systemctl show nginx -p User -p Group -p ProtectSystem -p ReadOnlyPaths -p ReadWritePaths -p InaccessiblePaths
```

Tên service có thể là `nginx` hoặc khác tùy distribution. Nếu systemd sandbox chặn đường dẫn, sửa override/unit theo chính sách của máy và chỉ mở đúng path cần thiết. `ReadOnlyPaths` vẫn cho phép đọc nhưng chặn ghi; `InaccessiblePaths` có thể khiến path không thể truy cập.

### 6.4. Container và volume mount

Khi Nginx chạy trong container, cần xét cả filesystem bên trong container lẫn mount từ host:

- UID/GID của worker trong container có thể khác UID/GID trên host.
- Bind mount có thể ở chế độ read-only.
- User namespace hoặc rootless container có thể remap UID/GID.
- Volume có thể không chứa file dự kiến hoặc mount sai thư mục.
- SELinux label của bind mount có thể không phù hợp.
- `readOnlyRootFilesystem` hoặc security context có thể giới hạn ghi.

Kiểm tra từ bên trong đúng container/process namespace, không chỉ kiểm tra host. Với Kubernetes, đối chiếu `runAsUser`, `runAsGroup`, `fsGroup`, volume mount và security context. Không giải quyết mismatch bằng cách chạy container root hoặc mở toàn bộ volume cho mọi user nếu không có lý do.

## 7. Symlink, filesystem mạng và quyền trên đường dẫn

### 7.1. Symbolic link

Một file trong document root có thể là symlink trỏ tới vị trí khác. Khi đó cần kiểm tra quyền traverse/read trên đường dẫn đích và chính sách symlink của Nginx.

Xem liên kết và đường dẫn đã resolve:

```bash
ls -l /srv/www/site/current
readlink -f /srv/www/site/current
namei -l /srv/www/site/current/index.html
```

Nginx có directive `disable_symlinks` để hạn chế truy cập qua symlink:

```nginx
location /public/ {
    root /srv/www/site;
    disable_symlinks on;
}
```

Directive có thể ảnh hưởng hiệu năng và yêu cầu hỗ trợ filesystem phù hợp. Chỉ bật sau khi xác định cách deploy đang dùng symlink release; cấu hình `disable_symlinks on` có thể làm hỏng mô hình release symlink có chủ đích.

### 7.2. NFS và filesystem dùng chung

Với NFS hoặc filesystem mạng, quyền truy cập còn phụ thuộc UID/GID mapping, export options, ACL phía server và cơ chế như `root_squash`. Quyền root trên Nginx host không nhất thiết tương đương root trên NFS server.

Khi lỗi chỉ xuất hiện trên một node:

- So sánh UID/GID của worker trên các node.
- Kiểm tra mount options và trạng thái mount.
- Kiểm tra ACL/owner ở phía filesystem server.
- Xác nhận các node nhìn cùng một release/path.
- Đối chiếu lỗi NFS trong kernel log.

### 7.3. Upload không nên ghi vào document root

Nội dung tĩnh nên được deploy thành release chỉ đọc đối với worker. Nếu ứng dụng cho phép upload, lưu vào thư mục riêng với owner là user ứng dụng, kiểm tra loại file và quyền truy cập trước khi phân phối.

Không cấp quyền ghi cho Nginx worker trên toàn document root chỉ vì một endpoint cần lưu file. Tách vùng upload, vùng public và vùng private; nếu cần phục vụ file riêng tư, dùng authorization của ứng dụng và cơ chế internal redirect phù hợp.

## 8. Chẩn đoán lỗi 403 và Permission denied

### 8.1. Đọc error log trước khi thay quyền

Một lỗi thường gặp:

```text
open() "/srv/www/site/assets/app.css" failed (13: Permission denied)
```

Thông báo này cho biết Nginx đã thử mở một đường dẫn nhưng hệ điều hành từ chối. Đừng vội đổi toàn bộ cây thành `777`. Trước hết xác định worker user, file mode, từng thư mục cha và các lớp MAC/sandbox.

Một số triệu chứng:

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| 403 và `Permission denied` | File thiếu `r`, thư mục cha thiếu `x`, ACL mask hoặc policy MAC chặn |
| 403 `directory index ... is forbidden` | Request trỏ thư mục nhưng không có index phù hợp và autoindex không cho listing |
| 404 `No such file or directory` | Đường dẫn tính sai, file thiếu, symlink đích không tồn tại hoặc mount không có |
| File đọc được bằng root nhưng Nginx 403 | Worker user/group khác root; ACL/SELinux/AppArmor/systemd/container |
| Chỉ một node bị 403 | Owner/group, UID mapping, mount hoặc policy giữa node không đồng nhất |
| Sau deploy mới bị 403 | Umask, group inheritance, ACL hoặc context của file mới thay đổi |

### 8.2. Kiểm tra từng thành phần đường dẫn

Dùng `namei -l`:

```bash
namei -l /srv/www/site/assets/app.css
```

Lệnh hiển thị quyền và owner của từng thành phần đường dẫn. Tìm thư mục cha nào thiếu `x` đối với worker.

Xem metadata file và thư mục:

```bash
stat /srv/www/site
stat /srv/www/site/assets
stat /srv/www/site/assets/app.css
```

Kiểm tra worker có thể đọc file không. Thay `www-data` bằng user worker thực tế:

```bash
sudo -u www-data test -r /srv/www/site/assets/app.css
echo $?
```

Exit code `0` nghĩa là phép kiểm tra read thành công; giá trị khác `0` nghĩa là user đó không đọc được theo kiểm tra DAC/ACL mà lệnh thực hiện. Nếu lệnh này thành công nhưng Nginx vẫn 403, tiếp tục kiểm tra SELinux, AppArmor, systemd sandbox, container namespace và log của Nginx.

Kiểm tra group của user:

```bash
id www-data
```

Nếu vừa thêm user vào group, process worker đang chạy có thể chưa nhận supplementary group mới. Cần reload/restart service theo quy trình phù hợp để worker được tạo lại với group membership mới.

### 8.3. Đối chiếu đường dẫn Nginx tính ra

Nếu nghi ngờ `root` hoặc `alias`, ghi log tạm:

```nginx
log_format static_access_debug
    '$remote_addr "$request" status=$status '
    'uri="$uri" file="$request_filename" '
    'root="$document_root"';

server {
    access_log /var/log/nginx/static-debug.log static_access_debug;
    # Các location phục vụ nội dung tĩnh ở đây.
}
```

Nếu `file` không phải đường dẫn mong muốn, sửa ánh xạ URI trước. Nếu đường dẫn đúng nhưng worker không mở được, tiếp tục điều tra quyền hệ điều hành. Không để log debug chứa thông tin nhạy cảm lâu hơn cần thiết.

### 8.4. Trình tự điều tra ngắn

1. Ghi lại URI, status và error log cùng timestamp.
2. Xác minh `location`, `root`/`alias` và `$request_filename`.
3. Xác định user/group thực tế của worker.
4. Dùng `namei -l` kiểm tra quyền `x` trên mọi thư mục cha.
5. Dùng `stat`, `getfacl` và `id` kiểm tra file, group và ACL.
6. Kiểm tra SELinux AVC, AppArmor DENIED và systemd sandbox.
7. Nếu chạy container/NFS, kiểm tra mount, UID/GID mapping và policy phía host.
8. Chỉ sửa đúng owner/group/mode/ACL hoặc policy bị thiếu; gửi lại request để xác nhận.

## 9. Lab: tái hiện và sửa lỗi quyền đọc file

Lab tạo một website nhỏ, cho worker đọc bằng group, sau đó cố ý bỏ quyền traverse trên thư mục để quan sát 403. Chạy trong Linux lab có Nginx; thay `www-data` bằng user/group worker thực tế của hệ thống. Một số policy SELinux hoặc AppArmor chặn Nginx đọc nội dung trong `/tmp`; nếu gặp denial ở lớp policy, hãy chuyển lab sang thư mục thử nghiệm được policy cho phép và gán context phù hợp, không tắt cơ chế bảo vệ.

### 9.1. Xác định worker và group

```bash
ps -eo pid,user,group,args | grep '[n]ginx: worker'
id www-data
```

Nếu worker không phải `www-data`, thay tên trong các bước sau bằng user/group phù hợp. Ví dụ bên dưới giả định group đọc là `www-data` và bạn có quyền sudo.

### 9.2. Tạo nội dung và cấp quyền tối thiểu

Tạo thư mục:

```bash
sudo install -d -o root -g www-data -m 0750 /tmp/nginx-permission-lab
sudo install -d -o root -g www-data -m 0750 /tmp/nginx-permission-lab/site
```

Tạo file và cấp quyền đọc cho group:

```bash
printf 'permission lab works\n' | sudo tee /tmp/nginx-permission-lab/site/index.html
sudo chown root:www-data /tmp/nginx-permission-lab/site/index.html
sudo chmod 0640 /tmp/nginx-permission-lab/site/index.html
```

Trong ví dụ này, group `www-data` có quyền traverse thư mục `0750` và đọc file `0640`. User root sở hữu nội dung; worker chỉ đọc.

### 9.3. Cấu hình Nginx lab độc lập

Tạo file `/tmp/nginx-permission-lab.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-permission-lab.pid;
error_log /tmp/nginx-permission-lab-error.log info;

events {
    worker_connections 128;
}

http {
    log_format permission_lab
        '$time_iso8601 "$request" status=$status '
        'file="$request_filename"';

    access_log /tmp/nginx-permission-lab-access.log permission_lab;

    server {
        listen 127.0.0.1:18083;
        server_name localhost;

        root /tmp/nginx-permission-lab/site;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
```

Cấu hình `user` phải khớp user/group worker trên máy. Nếu môi trường Nginx hiện tại không cho chạy một instance riêng dưới user đó, thực hiện lab trong máy ảo/container thử nghiệm thay vì thay đổi service production.

Kiểm tra và khởi động instance lab:

```bash
sudo nginx -t -c /tmp/nginx-permission-lab.conf
sudo nginx -c /tmp/nginx-permission-lab.conf
```

### 9.4. Kiểm tra request thành công

```bash
curl -i http://127.0.0.1:18083/
```

Kết quả mong đợi: HTTP 200 và nội dung `permission lab works`.

Kiểm tra quyền bằng danh tính worker:

```bash
sudo -u www-data test -r /tmp/nginx-permission-lab/site/index.html
echo $?
namei -l /tmp/nginx-permission-lab/site/index.html
```

### 9.5. Cố ý bỏ quyền traverse

Bỏ quyền execute của group trên thư mục site:

```bash
sudo chmod 0740 /tmp/nginx-permission-lab/site
```

Gửi request lại:

```bash
curl -i http://127.0.0.1:18083/
tail -n 20 /tmp/nginx-permission-lab-error.log
```

Worker thuộc group `www-data` không còn quyền `x` trên thư mục `site`, nên không thể traverse tới `index.html`. Nginx thường trả 403 và error log có thể ghi `Permission denied`.

### 9.6. Khôi phục quyền đúng

```bash
sudo chmod 0750 /tmp/nginx-permission-lab/site
curl -i http://127.0.0.1:18083/
```

Request phải trở lại HTTP 200. Bài lab minh họa rằng file `0640` vẫn có thể không đọc được nếu thư mục cha thiếu quyền traverse.

### 9.7. Dừng instance lab

```bash
sudo nginx -s quit -c /tmp/nginx-permission-lab.conf
```

Không dùng `systemctl restart nginx` để dừng instance lab có PID riêng. Dọn thư mục `/tmp/nginx-permission-lab` sau khi chắc chắn đó là dữ liệu lab và không còn process nào sử dụng.

## 10. Bài tập thực hành

### Bài tập A — File có quyền đọc nhưng vẫn 403

File `/srv/www/site/index.html` có mode `0644`. Thư mục `/srv/www/site` có mode `0700`, owner là `deploy`, worker chạy bằng `www-data`.

**Câu hỏi:** Vì sao worker không đọc được file?

**Đáp án:** Worker không có quyền `x` trên thư mục `site`, nên không thể traverse tới file. Quyền đọc `0644` của file không bù được quyền thiếu trên thư mục cha. Có thể cấp group/ACL traverse phù hợp sau khi xác minh owner và group.

### Bài tập B — Chọn mode cho website chỉ đọc

User deploy sở hữu file; worker là thành viên group `nginx`. Hãy chọn mode cho thư mục và file để deploy user quản lý nội dung, worker chỉ đọc.

**Đáp án gợi ý:** thư mục `0750`, file `0640`, owner `deploy`, group `nginx`. Worker không có quyền ghi. Có thể dùng setgid trên thư mục để file mới kế thừa group và cấu hình umask phù hợp.

### Bài tập C — Nginx đọc được file bằng sudo nhưng request vẫn 403

Quản trị viên chạy `sudo cat /srv/www/site/app.js` thành công. Nginx trả 403.

**Câu hỏi:** ba việc đầu tiên cần kiểm tra?

**Đáp án:** xác định worker user/group thực tế; dùng `namei -l` kiểm tra quyền traverse trên từng thư mục và quyền đọc file; đọc error log để xem `Permission denied` và đường dẫn Nginx mở. Sau đó mới kiểm tra ACL, SELinux/AppArmor và sandbox.

### Bài tập D — ACL có vẻ cho phép nhưng vẫn bị từ chối

`getfacl` hiển thị `user:www-data:rwx` nhưng `effective` là `r-x`.

**Câu hỏi:** vì sao?

**Đáp án:** ACL mask giới hạn quyền hiệu lực của named user/group. Đọc cả `mask::` và điều chỉnh ACL/mask có chủ đích; không chỉ nhìn entry riêng lẻ.

### Bài tập E — File mới sau deploy bị 403

Các file cũ đọc được nhưng file mới do pipeline tạo ra không đọc được.

**Câu hỏi:** cần so sánh những gì?

**Đáp án:** owner/group, mode, umask của pipeline, setgid của thư mục cha, default ACL và SELinux context của file mới. Có thể pipeline tạo file với group khác hoặc mode quá chặt.

### Bài tập F — Unix mode cho phép nhưng SELinux từ chối

Worker thuộc group đúng và file là `0640`, nhưng error log báo Permission denied. Audit log có AVC denial cho Nginx domain.

**Câu hỏi:** hướng xử lý?

**Đáp án:** xác định context của process và file, dùng policy type phù hợp cho nội dung tĩnh, khai báo file context bền vững nếu cần rồi chạy `restorecon`. Không tắt SELinux toàn hệ thống.

### Bài tập G — Phân biệt quyền đọc và quyền liệt kê

Worker có quyền `x` nhưng không có `r` trên thư mục. Nó có thể đọc một file đã biết tên không? Có thể liệt kê directory bằng autoindex không?

**Đáp án:** nếu có quyền `x` trên thư mục và quyền `r` trên file cùng các thư mục cha, worker có thể truy cập file đã biết tên. Để liệt kê tên entry, cần `r` và `x` trên thư mục; autoindex không thể hoạt động nếu thiếu quyền đọc danh sách.

## 11. Checklist quyền truy cập trước production

- [ ] Đã xác định user, primary group và supplementary groups của Nginx worker đang chạy.
- [ ] Đã phân biệt quyền của master process với worker process.
- [ ] Đường dẫn do `root`/`alias` tạo ra đúng với file dự kiến.
- [ ] Worker có `x` trên mọi thư mục cha và `r` trên file cần phục vụ.
- [ ] Chỉ cấp `r` trên thư mục khi cần liệt kê; `autoindex` được tắt trừ khi có chủ đích.
- [ ] File và thư mục có owner/group rõ ràng; worker không sở hữu hoặc ghi toàn bộ document root.
- [ ] Không dùng `chmod -R 777` để sửa lỗi 403.
- [ ] Setgid, umask và default ACL được phối hợp để file mới giữ group/mode đúng.
- [ ] ACL mask và quyền hiệu lực được kiểm tra bằng `getfacl`.
- [ ] SELinux context đúng với domain/policy Nginx; không tắt SELinux để né lỗi.
- [ ] AppArmor profile cho phép đọc đúng cây nội dung.
- [ ] systemd sandbox cho phép truy cập đường dẫn cần thiết.
- [ ] Container UID/GID, supplementary groups, volume mount và read-only policy nhất quán.
- [ ] Symlink và filesystem mạng được kiểm tra theo policy thực tế.
- [ ] Upload/private files tách khỏi document root và có authorization ở ứng dụng.
- [ ] Error log, `namei`, `stat` và `$request_filename` được dùng để khoanh vùng 403.
- [ ] Đã thử request với file hợp lệ, thiếu file và thiếu quyền trong môi trường lab.
- [ ] Chỉ sửa đúng user/group/mode/ACL/policy cần thiết rồi kiểm thử lại.

---

### Ghi nhớ

Nginx worker cần quyền `r` trên file và quyền `x` trên **mọi thư mục cha** để mở một file theo đường dẫn. Quyền `r` trên thư mục chủ yếu cho phép đọc danh sách entry; quyền `w` trên thư mục cho phép thay đổi entry khi kết hợp với `x`. Vì thế file `0644` vẫn có thể trả 403 nếu một thư mục cha không cho worker traverse.

Hãy xác định đúng worker user/group, áp dụng owner/group/mode tối thiểu, dùng ACL khi cần quyền bổ sung và kiểm tra các lớp SELinux, AppArmor, systemd hoặc container. Khi điều tra lỗi, xác minh `$request_filename` trước, sau đó dùng `namei -l`, `stat`, `getfacl` và error log để tìm chính xác lớp đang từ chối. Không dùng `777` hoặc tắt cơ chế bảo vệ toàn hệ thống để che một lỗi quyền cục bộ.
