# Quản lý bí mật, khóa riêng, quyền tệp cấu hình và dữ liệu nhạy cảm

## Mục tiêu và môi trường

Bảo mật trên Linux không kết thúc ở việc đặt `chmod 600`. Một mật khẩu có quyền tệp đúng vẫn có thể bị đưa vào Git, log, bản sao lưu hoặc tham số dòng lệnh. Bài này hướng dẫn xây dựng cách lưu, cấp phát và thu hồi bí mật trên máy trạm và máy chủ Ubuntu.

Sau bài học, bạn có thể:

- Phân biệt bí mật xác thực với dữ liệu nhạy cảm và dữ liệu công khai.
- Chọn chủ sở hữu, nhóm và quyền cho tệp, thư mục chứa cấu hình.
- Kiểm tra quyền hiệu lực mà không in nội dung bí mật.
- Bảo vệ khóa riêng SSH và tránh phát tán bí mật qua các kênh vận hành.
- Hiểu cách cấp credential cho dịch vụ systemd và xử lý khi có dấu hiệu lộ lọt.

Môi trường minh họa là Ubuntu 24.04 LTS, Bash và hệ thống tệp Linux hỗ trợ quyền Unix. Với bản LTS khác, kiểm tra `man` tại máy, đặc biệt cho systemd. Trên FAT, một số ổ chia sẻ, WSL hoặc filesystem mạng, cách ánh xạ quyền có thể khác; phải xác minh trên đúng nơi lưu dữ liệu.

> Chỉ thực hành trên máy ảo hoặc tài khoản lab do bạn quản lý. Chuỗi `LAB_ONLY_NOT_A_SECRET` trong bài là dữ liệu giả, không có quyền truy cập hệ thống nào. Không thay nó bằng token thật, không gửi khóa riêng, mật khẩu hay bản dump dữ liệu để nhờ kiểm tra.

## 1. Xác định thứ cần bảo vệ

| Loại | Ví dụ | Điều cần bảo vệ |
| --- | --- | --- |
| Bí mật xác thực | Mật khẩu dịch vụ, API token, cookie phiên | Không để người hoặc tiến trình ngoài phạm vi được sử dụng |
| Khóa riêng và khóa đối xứng | Khóa riêng SSH/TLS, khóa giải mã backup | Giữ kín vật liệu khóa và kiểm soát nơi có thể sử dụng nó |
| Dữ liệu nhạy cảm | Hồ sơ khách hàng, bản dump cơ sở dữ liệu | Giới hạn truy cập, sao chép, thời hạn lưu và mục đích sử dụng |
| Vật liệu công khai | Khóa công khai, chứng chỉ công khai | Bảo vệ tính toàn vẹn; thường không cần giữ kín bản thân vật liệu |
| Metadata vận hành | Tên môi trường, tài khoản, mã phiên bản secret | Không chứa giá trị bí mật; vẫn có thể cần giới hạn đối tượng xem |

Không đánh đồng **công khai** với **được phép sửa**. Khóa công khai trong `authorized_keys` không phải bí mật, nhưng người sửa được tệp đó có thể thay đổi danh sách được phép đăng nhập. Tương tự, tệp cấu hình không có mật khẩu vẫn nguy hiểm nếu người không được phép sửa được lệnh khởi động hoặc đích kết nối.

Một tệp có tên bắt đầu bằng dấu chấm, như `.env`, chỉ được ẩn khỏi cách liệt kê thông thường; tên đó không tạo ra cơ chế bảo mật. Base64 cũng chỉ là biểu diễn dữ liệu, không phải mã hóa.

### Bốn câu hỏi trước khi cấp quyền

1. **Ai cần đọc?** Tài khoản dịch vụ cụ thể, không phải toàn bộ người dùng máy.
2. **Ai được thay đổi?** Thường là quản trị viên hoặc hệ thống triển khai, không phải chính ứng dụng.
3. **Bí mật còn giá trị đến khi nào?** Có hết hạn, thu hồi và thay thế được không?
4. **Bản sao xuất hiện ở đâu?** Backup, máy lập trình, CI, log, ảnh chụp máy ảo và tệp tạm.

Ví dụ: dịch vụ báo cáo chỉ đọc một cơ sở dữ liệu không cần token quản trị toàn bộ hạ tầng. Tách bí mật theo ứng dụng và môi trường giúp một sự cố không kéo theo mọi hệ thống.

## 2. Quản lý theo vòng đời, không theo một tệp

Một quy trình vận hành nên bao phủ:

```text
Tạo → Lưu có kiểm soát → Cấp cho đúng danh tính → Sử dụng
  → Thay thế hoặc gia hạn → Thu hồi tại hệ thống đích → Xử lý bản sao
```

Sổ quản lý bí mật nên ghi **mã định danh**, chủ sở hữu, dịch vụ sử dụng, phạm vi quyền, nơi cấp, phiên bản và thủ tục thu hồi. Không ghi giá trị vào bảng theo dõi, ticket hay tài liệu hướng dẫn.

Nếu có nhiều máy hoặc nhiều nhóm vận hành, nên dùng hệ thống quản lý bí mật tập trung với danh tính riêng cho từng workload, phân quyền và nhật ký truy cập. Đừng chỉ chuyển vấn đề từ “mật khẩu trong tệp” thành “token quản trị kho bí mật trong tệp”. Danh tính ban đầu dùng để truy cập kho cũng cần được bảo vệ.

Ưu tiên credential ngắn hạn khi hệ thống đích hỗ trợ. Một thời hạn ghi trong kho không tự làm token hết hiệu lực tại dịch vụ đích: dịch vụ phải kiểm tra hạn hoặc có cơ chế thu hồi tương ứng. Đây là điểm quan trọng trong hướng dẫn [quản lý bí mật của OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## 3. Quyền tệp và quyền thư mục giải quyết những việc khác nhau

### 3.1 Đọc đúng `rwx`

Với quyền Unix thông thường:

| Quyền | Trên tệp thường | Trên thư mục |
| --- | --- | --- |
| `r` | Đọc nội dung | Liệt kê tên các mục |
| `w` | Sửa nội dung | Cùng `x`, cho phép thay đổi các mục trong thư mục, tùy các ràng buộc khác |
| `x` | Thực thi | Tìm kiếm, đi qua thư mục để truy cập đường dẫn bên trong |

Để mở `/etc/demoapp/secrets/token`, tiến trình cần quyền đi qua các thư mục cha và quyền đọc tệp cuối. Vì vậy, chỉ nhìn quyền tệp cuối chưa đủ. Quyền tìm kiếm thư mục là một bước trong [cơ chế phân giải đường dẫn của Linux](https://man7.org/linux/man-pages/man7/path_resolution.7.html).

Quyền ghi vào thư mục cha cũng đáng chú ý: một người có thể không được sửa nội dung tệp nhưng vẫn có khả năng thay thế mục tên tệp nếu thư mục cho phép. Đừng đặt cấu hình được tin cậy trong thư mục mà tài khoản ứng dụng hoặc người khác được tùy ý ghi.

### 3.2 Các mẫu quyền thường dùng

Các giá trị dưới đây là **mẫu thiết kế**, không phải lệnh áp dụng hàng loạt:

| Đối tượng | Chủ sở hữu gợi ý | Quyền gợi ý | Lý do |
| --- | --- | --- | --- |
| Thư mục riêng chứa bí mật của người dùng | Chính người dùng | `0700` | Chỉ chủ sở hữu đi vào và quản lý |
| Tệp token riêng của người dùng | Chính người dùng | `0600` | Chủ sở hữu đọc, ghi |
| Cấu hình bí mật được quản trị viên cấp cho dịch vụ | `root:demoapp` | `0640` | Root cập nhật, nhóm riêng của dịch vụ đọc |
| Thư mục chứa cấu hình ở hàng trên | `root:demoapp` | `0750` | Dịch vụ đi qua được nhưng không thay tệp |
| Khóa riêng do một daemon đọc khi còn đặc quyền | Theo tài liệu daemon, thường là root | Có thể là `0600` | Phụ thuộc thời điểm daemon nạp khóa |
| Cấu hình không chứa bí mật | Chủ thể quản trị | Có thể là `0644` | Cho phép đọc nếu nội dung thực sự công khai |

`0600` nghĩa là `rw-------`, `0640` là `rw-r-----`. Một nhóm đọc bí mật phải là nhóm dành riêng cho đúng dịch vụ; không dùng một nhóm rộng chỉ vì tiện.

Đừng đổi khóa riêng thành `0644` để chữa lỗi `Permission denied`. Hãy sửa đúng danh tính dịch vụ, nhóm đọc hoặc cơ chế cấp phát. Cũng không chạy `chmod -R 777`, `chmod -R 600` hay `chown -R` trên toàn bộ `/etc` hoặc thư mục nhà. Quyền của thư mục và tệp khác nhau, còn phần mềm có thể có yêu cầu riêng.

### 3.3 Giới hạn của quyền Unix

Quyền này chủ yếu phân tách các danh tính trên hệ thống đang chạy:

- Hai ứng dụng cùng UID thường không được cách ly chỉ bằng việc đặt tệp `0600`.
- Root hoặc tiến trình có đặc quyền phù hợp có thể vượt qua nhiều kiểm tra quyền thông thường.
- Quyền tệp không thay thế mã hóa ổ đĩa khi thiết bị bị mất.
- Mã hóa ổ đĩa không bảo vệ bí mật khỏi ứng dụng đã được cấp quyền đọc khi máy đang hoạt động.
- Một ứng dụng bị chiếm quyền có thể sử dụng chính bí mật mà nó cần để làm việc.

Vì vậy, cần kết hợp tài khoản dịch vụ riêng, quyền tối thiểu tại hệ thống đích, hạn chế ghi cấu hình và giảm số nơi giữ bản sao.

## 4. Kiểm tra metadata trước khi đọc nội dung

Trong một cuộc chẩn đoán quyền, thường không cần mở tệp bí mật. Với **đúng đường dẫn đã được giao quyền kiểm tra**, có thể dùng:

```bash
# Ví dụ đường dẫn minh họa; không quét toàn bộ máy.
stat -c '%A %a %U:%G %n' /etc/demoapp/secrets/token
namei -l /etc/demoapp/secrets/token
getfacl -p /etc/demoapp/secrets/token
```

- `stat` cho biết mode và chủ sở hữu.
- `namei -l` giúp xem từng thành phần của đường dẫn.
- `getfacl` cho biết ACL, tức danh sách quyền chi tiết ngoài ba lớp owner/group/other.

Nếu không có `getfacl`, trên Ubuntu có thể cài gói `acl` bằng APT trong môi trường được phép thay đổi. Bản thân các lệnh trên không in giá trị secret, nhưng đường dẫn, UID và tên tài khoản vẫn là thông tin vận hành; không mặc định đưa chúng lên nơi công khai.

### ACL có thể làm kết quả khác với suy đoán từ mode

ACL có thể cấp quyền cho một người hoặc nhóm được chỉ định. **ACL mask** giới hạn quyền hiệu lực của các mục người dùng có tên, nhóm sở hữu và nhóm có tên; nó không giới hạn mục chủ sở hữu và `other`. Khi có ACL mở rộng, nhóm bit hiển thị bởi `ls -l` phản ánh mask, không nhất thiết chỉ là quyền của nhóm sở hữu. Đọc cả mục `effective` nếu có. Xem [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html).

Khi gặp lỗi, kiểm tra theo thứ tự:

1. Xác định UID, GID và nhóm phụ của tài khoản dịch vụ.
2. Kiểm tra chủ sở hữu, mode, ACL của tệp và thư mục cha.
3. Kiểm tra đường dẫn có đi qua symlink hay không.
4. Nếu quyền thông thường đã đúng, xem chính sách AppArmor, cơ chế sandbox của dịch vụ hoặc tùy chọn mount.
5. Kiểm thử quyền bằng đúng danh tính cần đọc, không dùng việc “root đọc được” làm bằng chứng ứng dụng cũng đọc được.

Không tắt AppArmor hoặc bỏ toàn bộ sandbox chỉ để làm mất thông báo lỗi. Tìm quy tắc chặn cụ thể trước.

## 5. Tạo dữ liệu với quyền hẹp ngay từ đầu

### 5.1 Hiểu đúng `umask`

Nếu không có default ACL ở thư mục cha, quyền khi tạo tệp được tính bằng cách **loại bỏ bit** trong umask khỏi mode mà chương trình yêu cầu:

```text
quyền tạo = mode_yêu_cầu & ~umask

tệp thường: 0666 & ~0077 = 0600
thư mục:    0777 & ~0077 = 0700
```

Đây không phải phép trừ số học. `umask 077` không thêm quyền thực thi cho tệp, không sửa tệp đã tồn tại và không đảm bảo mọi chương trình sẽ không đổi quyền về sau. Nếu thư mục cha có default ACL, quy tắc kế thừa ACL tham gia quyết định quyền thay cho cách áp dụng umask thông thường. Xem [umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html).

Đặt umask trong terminal không tự thay đổi umask của một dịch vụ đã chạy. Với dịch vụ systemd, cấu hình `UMask=0077` khi phù hợp và kiểm tra tệp mà dịch vụ thực sự tạo.

### 5.2 Lab không cần sudo

Chạy bằng Bash với tài khoản thường. Thư mục ngẫu nhiên mới giúp tránh ghi đè một tệp đang tồn tại. Biến `LAB` chỉ chứa đường dẫn, không chứa bí mật.

```bash
LAB="$(mktemp -d "$HOME/linux-secret-lab.XXXXXX")" || exit 1
chmod 0700 "$LAB"

(
    umask 077
    printf '%s\n' 'LAB_ONLY_NOT_A_SECRET' > "$LAB/app.token"
)

chmod 0600 "$LAB/app.token"
stat -c '%A %a %U:%G %n' "$LAB" "$LAB/app.token"
namei -l "$LAB/app.token"
```

Kết quả cần có: thư mục `700` và tệp `600`, đều thuộc tài khoản lab. Lệnh không in nội dung token. Nếu filesystem có ACL, kiểm tra thêm `getfacl -p "$LAB" "$LAB/app.token"`.

Có thể minh họa sửa quyền sai **chỉ trên dữ liệu giả này**:

```bash
chmod 0644 "$LAB/app.token"
stat -c '%a %n' "$LAB/app.token"
chmod 0600 "$LAB/app.token"
stat -c '%a %n' "$LAB/app.token"
```

Thư mục `0700` vẫn cản người khác đi qua đường dẫn, nhưng đó không phải lý do chấp nhận tệp `0644`: tệp có thể được di chuyển hoặc sao chép sang một vị trí rộng quyền hơn.

Sau khi học xong, xóa đúng các đối tượng lab đã tạo, không dùng lệnh xóa đệ quy:

```bash
rm -- "$LAB/app.token"
rmdir -- "$LAB"
unset LAB
```

Các lệnh xóa ở đây chỉ dọn dữ liệu giả; chúng không chứng minh dữ liệu đã được xóa an toàn khỏi thiết bị.

## 6. Khóa riêng SSH: bảo vệ nơi lưu và nơi sử dụng

### 6.1 Không nhầm các vai trò

- **Khóa riêng người dùng:** nằm ở phía client, dùng chứng minh danh tính; không gửi lên máy chủ để đăng nhập.
- **Khóa công khai người dùng:** có thể được cấp cho máy chủ theo quy trình quản trị.
- **Khóa riêng host:** thuộc máy chủ SSH, giúp client xác minh máy chủ; không dùng làm khóa đăng nhập cá nhân.
- **Passphrase:** bảo vệ khóa riêng được lưu trên đĩa; khác với mật khẩu tài khoản máy chủ.

Tệp `authorized_keys` ở máy chủ cần được bảo vệ khỏi sửa trái phép dù chứa khóa công khai. Không thay khóa host tùy tiện vì việc đó ảnh hưởng cơ chế nhận diện máy chủ của client.

### 6.2 Tạo một khóa lab độc lập

Không ghi đè khóa đang dùng trong `~/.ssh`. Tạo khóa trong thư mục mới; khóa này **không được cài vào máy chủ hoặc dịch vụ thật**:

```bash
KEYLAB="$(mktemp -d "$HOME/ssh-key-lab.XXXXXX")" || exit 1
chmod 0700 "$KEYLAB"

ssh-keygen -t ed25519 -a 64 \
    -f "$KEYLAB/id_ed25519" \
    -C 'linux-secret-lab'

chmod 0600 "$KEYLAB/id_ed25519"
chmod 0644 "$KEYLAB/id_ed25519.pub"

stat -c '%a %U:%G %n' "$KEYLAB/id_ed25519"
ssh-keygen -l -f "$KEYLAB/id_ed25519.pub"
```

Nhập passphrase khi được hỏi; không đưa passphrase vào tùy chọn dòng lệnh. `-a` điều chỉnh số vòng KDF để tăng chi phí thử passphrase khi tệp khóa bị lấy cắp, không thay đổi độ mạnh toán học của khóa Ed25519. `.pub` là phần công khai; lệnh cuối chỉ hiển thị fingerprint của nó. Tra cứu tùy chọn tại [ssh-keygen(1) của OpenSSH](https://man.openbsd.org/ssh-keygen) và `man ssh-keygen` trên Ubuntu.

Chọn passphrase dài, khó đoán và có cách khôi phục công việc khi mất nó. Passphrase không giúp giữ kín khóa khi chính tiến trình đang sử dụng khóa đã bị kiểm soát.

### 6.3 Agent không phải một ranh giới an toàn tuyệt đối

`ssh-agent` giúp sử dụng khóa mà không phải nhập lại passphrase cho mỗi lần xác thực. Nhưng quyền truy cập socket agent là một quyền nhạy cảm. Không coi agent là cách biến một máy trạm bị xâm nhập thành máy trạm an toàn. Xem [ssh-agent(1)](https://man.openbsd.org/ssh-agent).

Nếu phiên lab đã có agent đang chạy, có thể nạp **riêng khóa lab** với thời gian giới hạn:

```bash
ssh-add -t 15m "$KEYLAB/id_ed25519"

# Gỡ riêng danh tính lab khi xong, không xóa toàn bộ khóa trong agent.
ssh-add -d "$KEYLAB/id_ed25519.pub"
```

`-t` giới hạn thời gian danh tính nằm trong agent, không thu hồi quyền của khóa công khai tại máy chủ. Xem [ssh-add(1)](https://man.openbsd.org/ssh-add).

Không bật `ForwardAgent yes` trên mọi host cho tiện. Máy trung gian có quyền truy cập agent được chuyển tiếp có thể yêu cầu dùng khóa để xác thực dù không lấy được bản thân vật liệu khóa. Đây là cảnh báo trực tiếp trong [ssh_config(5), ForwardAgent](https://man.openbsd.org/ssh_config#ForwardAgent).

Sau khi đã gỡ khóa lab khỏi agent nếu có nạp:

```bash
rm -- "$KEYLAB/id_ed25519" "$KEYLAB/id_ed25519.pub"
rmdir -- "$KEYLAB"
unset KEYLAB
```

## 7. Đừng biến kênh vận hành thành kho bí mật

| Kênh | Lỗi thường gặp | Cách xử lý nên chọn |
| --- | --- | --- |
| Mã nguồn, image, gói cài | Nhúng mật khẩu cố định trong sản phẩm | Tách cấu hình và cấp bí mật khi triển khai |
| Tham số tiến trình | Truyền token trực tiếp trong câu lệnh | Dùng cơ chế tệp, file descriptor hoặc prompt do chương trình hỗ trợ |
| Shell history, ghi hình terminal | Gõ giá trị vào lệnh; dùng shell tracing | Không gõ bí mật vào lệnh; không bật `set -x` ở đoạn xử lý bí mật |
| Biến môi trường | Coi môi trường tiến trình là kho bí mật | Chỉ dùng khi buộc phải tương thích; ưu tiên cơ chế cấp credential |
| Log và báo lỗi | Ghi toàn bộ header, cấu hình, request body | Ghi sự kiện và mã định danh, bỏ giá trị nhạy cảm |
| Tệp tạm, bản backup của editor | Dùng tên đoán được hoặc quyền rộng | Dùng thư mục riêng, quyền hẹp, kiểm soát bản sao phụ |
| Ticket, chat, công cụ hỗ trợ | Dán token hoặc khóa để nhờ kiểm tra | Chia sẻ lỗi đã che dữ liệu và metadata tối thiểu |

Không có một cú pháp stdin “an toàn cho mọi công cụ”. Phải kiểm tra chương trình nhận dữ liệu thế nào, có ghi lại input hay không và người nào truy cập được đầu ra.

### 7.1 Biến môi trường và `.env`

Một tệp `.env` có quyền hẹp chỉ bảo vệ bản tệp, không bảo vệ mọi bản sao của các biến sau khi ứng dụng nạp chúng. Biến có thể được truyền cho tiến trình con hoặc xuất hiện trong chẩn đoán của ứng dụng. Không suy diễn rằng mọi người dùng đều đọc được mọi môi trường tiến trình, nhưng cũng không xem môi trường là ranh giới bảo vệ bí mật.

Với systemd, tài liệu cảnh báo không dùng `Environment=` để chứa bí mật và hướng tới cơ chế credential. Xem [systemd.exec(5), Environment](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html#Environment=).

Không chạy `source` một tệp cấu hình không tin cậy chỉ để đọc các cặp khóa–giá trị: shell sẽ thực thi mã trong tệp đó. `EnvironmentFile=` của systemd cũng không phải một shell script; không giả định cú pháp của hai loại tệp tương đương.

### 7.2 Log cần giúp điều tra mà không tạo thêm sự cố

Ví dụ sự kiện tốt:

```text
event=credential_reload service=reporting credential_id=db-readonly
version=v3 outcome=success
```

Không ghi giá trị token, khóa riêng, mật khẩu, cookie phiên hoặc toàn bộ chuỗi kết nối chứa mật khẩu. Không dùng hash của một mật khẩu ngắn như cách “che” mặc định vì vẫn có thể hỗ trợ việc đoán. Ghi mã phiên bản do hệ thống cấp thay vì tự tạo dấu vết từ giá trị bí mật.

Hạn chế người đọc log, thời gian giữ và việc xuất log sang nền tảng khác. Một hệ thống che token trong giao diện chưa chắc đã xóa token khỏi dữ liệu gốc. Các nhóm dữ liệu cần loại khỏi log được nêu trong [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

## 8. Cấp credential cho dịch vụ systemd

### 8.1 Cơ chế và giới hạn

`LoadCredential=` cho phép service manager nạp dữ liệu từ nguồn và cung cấp tệp credential chỉ đọc cho dịch vụ. Ứng dụng tìm tệp qua đường dẫn trong biến `CREDENTIALS_DIRECTORY`; biến này chứa **đường dẫn**, không chứa giá trị bí mật. Dịch vụ cần hỗ trợ đọc bí mật từ tệp hoặc có lớp tích hợp phù hợp.

Dữ liệu credential được nạp khi kích hoạt dịch vụ và không thay đổi trong lần chạy đó. Sửa tệp nguồn không đồng nghĩa dịch vụ đang chạy đã nhận phiên bản mới. Thường cần khởi động lại để nạp lại, kết hợp quy trình kiểm thử ứng dụng. Xem [System and Service Credentials](https://systemd.io/CREDENTIALS/).

`LoadCredential=` không tự mã hóa tệp nguồn trên đĩa. Có thể xem xét `LoadCredentialEncrypted=` và `systemd-creds` theo phiên bản và cách bảo vệ khóa của máy; phải lập kế hoạch khôi phục khi thay máy hoặc TPM. Cơ chế credential không che giá trị khỏi root hay khỏi chính dịch vụ được cấp.

### 8.2 Lab chỉ kiểm tra khả năng nhận tệp, không in nội dung

Chạy phần này trên **VM Ubuntu có systemd là PID 1**, có sudo. Kiểm tra phiên bản và tài liệu cục bộ:

```bash
systemd --version
man systemd.exec
```

Lab dùng tên `lesson-secrets-demo`. Khối lệnh sẽ dừng nếu phát hiện đường dẫn lab đã tồn tại. Không sửa điều kiện để ghi đè dữ liệu có sẵn.

```bash
(
    set -eu

    if sudo test -e /etc/lesson-secrets-demo ||
       sudo test -L /etc/lesson-secrets-demo ||
       sudo test -e /etc/systemd/system/lesson-secrets-demo.service ||
       sudo test -L /etc/systemd/system/lesson-secrets-demo.service; then
        printf '%s\n' 'Duong dan lab da ton tai; dung de tranh ghi de.' >&2
        exit 1
    fi

    sudo install -d -o root -g root -m 0700 /etc/lesson-secrets-demo
    sudo install -o root -g root -m 0600 /dev/null \
        /etc/lesson-secrets-demo/token

    printf '%s\n' 'LAB_ONLY_NOT_A_SECRET' |
        sudo tee /etc/lesson-secrets-demo/token >/dev/null

    sudo tee /etc/systemd/system/lesson-secrets-demo.service >/dev/null <<'UNIT'
[Unit]
Description=Lab kiem tra cap credential khong in gia tri

[Service]
Type=oneshot
DynamicUser=yes
UMask=0077
NoNewPrivileges=yes
LoadCredential=token:/etc/lesson-secrets-demo/token
ExecStart=/usr/bin/test -r ${CREDENTIALS_DIRECTORY}/token
ExecStart=/usr/bin/test -s ${CREDENTIALS_DIRECTORY}/token
UNIT

    sudo chmod 0644 /etc/systemd/system/lesson-secrets-demo.service
    sudo systemd-analyze verify \
        /etc/systemd/system/lesson-secrets-demo.service
    sudo systemctl daemon-reload
    sudo systemctl start lesson-secrets-demo.service
    sudo systemctl show lesson-secrets-demo.service \
        -p Result -p ExecMainStatus
)
```

Ý nghĩa của cấu hình:

- `DynamicUser=yes` tạo danh tính dịch vụ động, không dùng tài khoản cá nhân.
- Tệp nguồn chỉ root đọc được; service manager nạp nó và cấp bản credential cho danh tính dịch vụ.
- Hai lệnh `test` chỉ xác minh tệp đọc được và có kích thước khác không; không in hoặc xác minh tính hợp lệ của một token thật.
- `Type=oneshot` cho phép chuỗi lệnh ngắn hoàn thành rồi kết thúc. Với unit này, trạng thái `inactive` sau khi thành công là bình thường.
- Không có `Environment=TOKEN=...` và không có giá trị bí mật trong unit file.

Kết quả mong đợi là `Result=success` và `ExecMainStatus=0`. Đây là kiểm thử **kênh cấp tệp**, không phải bằng chứng rằng ứng dụng thật đã xác thực thành công. Ứng dụng thật phải đọc đúng tệp và sử dụng đúng định dạng. Cú pháp cùng quyền truy cập credential được mô tả trong [systemd.exec(5), LoadCredential](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html#LoadCredential=).

Không dùng `SetCredential=` chứa văn bản bí mật để rút gọn bài lab. Giá trị đặt trực tiếp trong unit không được coi là dữ liệu kín.

Dọn đúng lab đã tạo; không xóa thư mục nào khác:

```bash
sudo systemctl stop lesson-secrets-demo.service
sudo rm -- /etc/systemd/system/lesson-secrets-demo.service
sudo systemctl daemon-reload
sudo rm -- /etc/lesson-secrets-demo/token
sudo rmdir -- /etc/lesson-secrets-demo
```

Không áp dụng trực tiếp cấu hình này cho daemon đang phục vụ người dùng. Khi chuyển ứng dụng thật sang credential, cần tính đến thời gian dừng, định dạng đầu vào và cách quay lại cấu hình trước.

## 9. Git không phải nơi lưu bí mật

Một quy ước cho dự án có thể gồm:

```gitignore
.env
.env.*
!.env.example
secrets/
*.key
```

`.env.example` chỉ nên chứa tên biến và giá trị giả. Các mẫu trên không nhận diện được mọi bí mật và có thể bỏ qua cả tệp không nhạy cảm; điều chỉnh theo dự án.

Quan trọng hơn, `.gitignore` áp dụng cho tệp chưa được theo dõi, không tự loại tệp đã được Git theo dõi. Chạy lệnh sau trong repository lab để kiểm tra quy tắc, không cần mở nội dung tệp:

```bash
git check-ignore -v --no-index -- .env
git ls-files -- .env
```

Lệnh đầu tìm quy tắc ignore, lệnh sau cho biết tệp có đang được theo dõi không. Không lấy kết quả ignore làm bằng chứng tệp chưa từng có trong lịch sử. Xem [tài liệu gitignore](https://git-scm.com/docs/gitignore).

Nếu bí mật đã được commit hoặc đẩy lên remote:

1. Coi giá trị đó có khả năng đã bị sao chép.
2. Thu hồi hoặc thay credential tại nơi cấp trước; không chỉ xóa dòng khỏi tệp.
3. Đánh giá bản clone, fork, CI artifact, log và cache liên quan.
4. Phối hợp xử lý lịch sử nếu cần, tránh làm hỏng công việc của người khác.
5. Thêm biện pháp ngăn lặp lại như kiểm tra trước commit và quét khi push.

Xóa commit không bảo đảm xóa mọi bản sao. GitHub cũng yêu cầu ưu tiên [thu hồi hoặc thay bí mật đã lộ trước khi xử lý lịch sử](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

## 10. Backup, mã hóa và kết thúc thời hạn lưu

Bản backup của một máy chủ có thể chứa mọi bí mật mà máy chủ đó đọc được. Đừng chỉ kiểm tra quyền tệp đang hoạt động rồi bỏ qua backup, snapshot VM, volume snapshot hoặc ổ cứng cũ.

Một thiết kế phù hợp cần xác định:

- Những dữ liệu nào thực sự phải sao lưu, và giữ bao lâu.
- Ai có thể tải, giải mã và phục hồi backup.
- Khóa giải mã được giữ ở đâu, ai có quyền sử dụng và cách khôi phục khi mất máy.
- Cách kiểm thử phục hồi mà không chép dữ liệu sản xuất sang môi trường rộng quyền hơn.
- Quyền owner/group/ACL sau phục hồi có đúng với danh tính trên máy mới không.
- Cách thay credential sau khi khôi phục một bản sao cũ.

Mã hóa backup rồi đặt khóa giải mã cạnh backup với cùng tập người đọc thường không đạt mục tiêu tách quyền. Ngược lại, mất khóa giải mã mà không có phương án khôi phục có thể làm mất dữ liệu vĩnh viễn.

Đối với dữ liệu nhạy cảm không phải credential, thu hồi token không giải quyết được việc dữ liệu đã bị đọc. Cần giảm lượng thu thập, giới hạn bản xuất, ẩn danh khi có thể và xóa theo chính sách lưu giữ. Một bản dump thử nghiệm nên dùng dữ liệu tổng hợp thay vì bản sao hồ sơ thật.

### Không hứa quá mức về xóa an toàn

`rm` loại bỏ mục tệp, không cam kết ghi đè vật lý mọi bản sao. `shred` cũng không phải bảo đảm phổ quát trên SSD, lưu trữ có snapshot, copy-on-write hoặc lớp lưu trữ giữ nhiều phiên bản. Tài liệu [GNU coreutils về shred](https://www.gnu.org/software/coreutils/manual/coreutils.pdf) nêu giới hạn do filesystem và thiết bị.

Với dữ liệu quan trọng, dùng mã hóa từ đầu và quy trình xử lý thiết bị, bản sao lưu, khóa mã hóa phù hợp chính sách tổ chức. Không chạy thao tác ghi đè thiết bị hoặc hủy khóa như một bước “dọn lab” thông thường.

## 11. Thay bí mật định kỳ và ứng phó lộ lọt là hai quy trình khác nhau

### Thay thế có kế hoạch

Khi không có dấu hiệu bị lộ và hệ thống hỗ trợ khoảng chuyển tiếp:

1. Tạo phiên bản mới có quyền tối thiểu tại hệ thống đích.
2. Cấp phiên bản mới cho các bên sử dụng.
3. Khởi động lại hoặc nạp lại theo khả năng của từng ứng dụng.
4. Kiểm tra tác vụ thật bằng kết quả không chứa bí mật.
5. Thu hồi phiên bản cũ tại nơi cấp và kiểm tra các tác vụ định kỳ.
6. Cập nhật mã phiên bản, thời gian và chủ sở hữu trong hồ sơ vận hành.

Không giữ hai phiên bản hoạt động vô thời hạn. Nếu phải quay lui, chỉ quay về credential còn hợp lệ và không nghi ngờ bị lộ.

### Khi nghi ngờ bị lộ

Ưu tiên ngăn tiếp tục sử dụng credential bị lộ, kể cả phải chấp nhận gián đoạn theo quy trình ứng cứu. Ghi lại thời điểm, mã credential, phạm vi quyền và vị trí xuất hiện, **không sao chép thêm giá trị** vào báo cáo.

Với SSH key, đổi passphrase của bản khóa tại máy bạn không vô hiệu hóa bản khóa người khác đã lấy được. Cần loại quyền của khóa cũ ở mọi nơi liên quan hoặc áp dụng cơ chế thu hồi của hệ thống đang dùng. Với TLS, xử lý cấp lại và thu hồi chứng chỉ theo quy trình CA. Với API token, thu hồi tại nhà cung cấp, không chỉ xóa tệp local.

Sau đó điều tra trong phạm vi được ủy quyền: credential có được dùng bất thường không, dữ liệu nào có thể đã bị truy cập, bản sao nào cần hạn chế, nguyên nhân nào cần khắc phục. Không xóa log để “làm sạch” dấu vết sự cố.

## 12. Tình huống tự kiểm tra

### Đề bài

Một dịch vụ chạy bằng tài khoản `reportapp` trên Ubuntu. Người quản trị dự định đặt:

- `/etc/reportapp`: `root:root`, mode `0700`.
- `/etc/reportapp/db.conf`: `root:reportapp`, mode `0640`.
- Nội dung tệp có mật khẩu cơ sở dữ liệu.
- Ứng dụng chỉ cần đọc cấu hình, không cần sửa.
- Không có ACL mở rộng; `reportapp` không có đặc quyền vượt kiểm tra quyền.

Trả lời mà không cần xem mật khẩu:

1. Vì sao `reportapp` vẫn không đọc được tệp?
2. Đề xuất owner/group/mode cho thư mục và tệp.
3. Nếu muốn tránh cho dịch vụ đọc trực tiếp tệp nguồn, có thể cân nhắc cơ chế nào?
4. Nếu tệp từng có trong Git, `chmod 0640` và thêm `.gitignore` có đủ không?

### Tự đối chiếu

1. Thư mục `0700 root:root` không cho `reportapp` đi qua. Quyền đọc tệp cuối không bù được quyền tìm kiếm bị thiếu ở thư mục cha.
2. Một phương án là thư mục `root:reportapp 0750`, tệp `root:reportapp 0640`; nhóm `reportapp` phải chỉ gồm các danh tính được phép đọc. Dịch vụ không được ghi vào thư mục hoặc tệp.
3. Có thể dùng systemd credentials nếu ứng dụng đọc được bí mật từ tệp được cấp. Tệp nguồn vẫn phải được bảo vệ.
4. Không. Quyền local không thu hồi bản đã sao chép; ignore không xóa lịch sử. Phải đánh giá lộ lọt và thu hồi/thay credential tại hệ thống đích.

## 13. Checklist trước khi đưa vào vận hành

- [ ] Có chủ sở hữu và cách thu hồi cho từng credential; không lưu giá trị trong hồ sơ theo dõi.
- [ ] Mỗi dịch vụ, môi trường có danh tính và phạm vi quyền phù hợp.
- [ ] Tệp được cấp quyền hẹp từ đầu; đã kiểm tra thư mục cha, nhóm và ACL.
- [ ] Ứng dụng đọc được nhưng không tự sửa cấu hình được quản trị.
- [ ] Không nhúng bí mật vào mã nguồn, image, tham số lệnh hay log.
- [ ] Việc kiểm thử không in giá trị bí mật hoặc xuất môi trường tiến trình.
- [ ] Đã kiểm thử thay phiên bản và thu hồi tại hệ thống đích.
- [ ] Backup, snapshot, tệp tạm và phương án khôi phục khóa nằm trong phạm vi kiểm soát.
- [ ] Có quy trình riêng cho lộ lọt, không chỉ một lịch thay định kỳ.
- [ ] Các bước đã được kiểm tra trên đúng phiên bản Ubuntu và tài liệu cục bộ.

**Ghi nhớ:** giữ bí mật không phải là giấu một tệp, mà là kiểm soát ai được đọc, ai được sử dụng, các bản sao đi đâu và quyền đó kết thúc như thế nào.

