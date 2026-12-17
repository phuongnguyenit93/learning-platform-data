# Cơ chế PAM và chính sách xác thực ở mức hệ thống

## Mục tiêu và phạm vi

Bài thuộc chương **Bảo mật hệ thống** của module `OPERATING_SYSTEM_LINUX`. Sau bài này, người học có thể:

- Giải thích PAM đứng ở đâu trong quá trình đăng nhập.
- Phân biệt xác thực, kiểm tra tài khoản, đổi mật khẩu và thiết lập phiên.
- Đọc cấu hình PAM và nhận biết ảnh hưởng của thứ tự module.
- Thực hành chính sách chất lượng mật khẩu trên Ubuntu mà không tự khóa đường quản trị.
- Chẩn đoán lỗi bằng cấu hình thực tế, phiên thử mới và nhật ký.

Môi trường minh họa là **Ubuntu 24.04 LTS**, trong máy ảo dùng riêng cho thực hành. Những bản Ubuntu khác, máy đã tham gia miền hoặc đã được hardening có thể có stack khác. Luôn đối chiếu `man` và gói đang cài; không thay cấu hình của máy bằng một mẫu lấy từ bản phân phối khác.

Các lệnh dưới đây là hướng dẫn cho người học, không phải kết quả đã chạy. Chỉ thao tác trên hệ thống mình được phép quản trị. Bài không hướng dẫn bỏ qua xác thực, vô hiệu hóa module bảo vệ hay khôi phục quyền truy cập trái phép.

## 1. PAM giải quyết vấn đề gì?

**PAM**, viết tắt của *Pluggable Authentication Modules*, là cơ chế thư viện cho phép ứng dụng sử dụng các module xác thực theo chính sách quản trị. Ứng dụng tích hợp PAM gọi giao diện chung; cách xác thực cụ thể được lựa chọn bằng cấu hình. PAM không phải một tiến trình mạng để khởi động lại bằng `systemctl restart pam`. Một ứng dụng không tích hợp PAM không tự chịu tác động chỉ vì máy có thư viện PAM. [Linux-PAM: giới thiệu](https://github.com/linux-pam/linux-pam/blob/v1.5.3/doc/man/pam.8.xml)

Ví dụ, khi cần điều tra một lần đăng nhập bị từ chối, đừng chỉ hỏi “mật khẩu có đúng không?”. Hãy xác định:

1. Ứng dụng nào đang xử lý yêu cầu?
2. Tên dịch vụ PAM của ứng dụng là gì?
3. Nhóm tác vụ nào trả lỗi?
4. Module nào đưa ra quyết định?
5. Chính sách và dữ liệu phía sau module có sẵn không?

Một mô hình tư duy hữu ích:

```text
Ứng dụng có tích hợp PAM
        |
        v
Dịch vụ PAM và cấu hình tương ứng
        |
        v
Chuỗi module cho tác vụ đang được gọi
        |
        v
Kết quả trả về ứng dụng
        |
        v
Ứng dụng tiếp tục hoặc từ chối theo kết quả và quy tắc riêng
```

PAM không thay thế toàn bộ hệ thống phân quyền. Được đăng nhập không đồng nghĩa được thực hiện mọi lệnh quản trị; quyền tệp, nhóm và chính sách của ứng dụng vẫn cần được kiểm tra riêng.

### PAM khác tra cứu danh tính như thế nào?

Trong hệ thống dùng SSSD, cả giao diện PAM và NSS đều tham gia tích hợp nguồn người dùng từ xa. Vì vậy, “hệ thống tìm được tên người dùng” và “người dùng được xác thực, được phép vào dịch vụ” là hai việc cần kiểm tra riêng. Một kết quả tra cứu thành công chưa chứng minh đường đăng nhập hoạt động. [Ubuntu: xác thực người dùng với SSSD](https://ubuntu.com/server/docs/service-sssd/)

## 2. Bốn nhóm tác vụ, không phải bốn bước luôn chạy nối tiếp

| Nhóm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| `auth` | Người yêu cầu có chứng minh được danh tính không? | Kiểm tra mật khẩu hoặc yếu tố xác thực khác |
| `account` | Tài khoản có hợp lệ để sử dụng dịch vụ không? | Kiểm tra hết hạn và hạn chế truy cập |
| `password` | Thông tin xác thực được thay đổi như thế nào? | Kiểm tra mật khẩu mới rồi cập nhật |
| `session` | Cần chuẩn bị và dọn dẹp gì cho phiên? | Mở phiên, áp dụng thiết lập, đóng phiên |

Ở mức giao diện, `pam_authenticate()` thực hiện xác thực. Không nên đồng nhất mọi lỗi ở đây với mật khẩu gõ sai: nguồn thông tin xác thực không truy cập được cũng là một tình huống riêng. [Linux-PAM: pam_authenticate](https://github.com/linux-pam/linux-pam/blob/v1.5.3/doc/man/pam_authenticate.3.xml)

`pam_acct_mgmt()` kiểm tra tính hợp lệ của tài khoản, thời hạn và giới hạn truy cập. Một người đã xác thực thành công vẫn có thể bị từ chối ở nhóm `account`. [Linux-PAM: pam_acct_mgmt](https://github.com/linux-pam/linux-pam/blob/v1.5.3/doc/man/pam_acct_mgmt.3.xml)

`pam_chauthtok()` phục vụ thay đổi thông tin xác thực. Vì vậy, nhóm `password` không có nghĩa là “kiểm tra mật khẩu mỗi lần đăng nhập”. [Linux-PAM: pam_chauthtok](https://github.com/linux-pam/linux-pam/blob/v1.5.3/doc/man/pam_chauthtok.3.xml)

`pam_open_session()` thiết lập phiên; ứng dụng cần đóng phiên tương ứng bằng `pam_close_session()`. Lỗi chuẩn bị phiên không nhất thiết là lỗi xác thực. [Linux-PAM: pam_open_session](https://github.com/linux-pam/linux-pam/blob/v1.5.3/doc/man/pam_open_session.3.xml)

Sơ đồ dưới đây chỉ minh họa một luồng đăng nhập, không phải mã triển khai bắt buộc cho mọi ứng dụng:

```text
Xác thực -> Kiểm tra tài khoản -> Chuẩn bị phiên -> Sử dụng -> Đóng phiên
                  |
                  +-> Có thể cần đổi mật khẩu hết hạn theo hỗ trợ của ứng dụng

Yêu cầu đổi mật khẩu riêng -> Xử lý nhóm password
```

Khi kiểm thử, phải đi qua ứng dụng đích. Thành công với một công cụ thử PAM không thay thế được kiểm tra đăng nhập SSH, console hoặc giao diện đồ họa thực tế.

## 3. Đọc một quy tắc PAM

Trong `/etc/pam.d/<service>`, tên file xác định dịch vụ; mỗi quy tắc có dạng:

```text
type    control    module-path    module-arguments
```

Ví dụ minh họa, **không thay thế file hiện có**:

```text
account    required    pam_unix.so
```

Dòng trên chọn nhóm `account`, control `required` và module `pam_unix.so`. Dạng `/etc/pam.conf` thêm tên dịch vụ ở đầu.

| Control | Cách tổng hợp kết quả |
|---|---|
| `required` | Ghi nhận lỗi, tiếp tục; cuối cùng thất bại |
| `requisite` | Lỗi kết thúc ngay stack tương ứng |
| `sufficient` | Thành công kết thúc sớm nếu chưa có lỗi `required`; thất bại riêng dòng này được bỏ qua |
| `optional` | Thường không quyết định, trừ trường hợp module duy nhất |
| `include` | Nạp dòng cùng nhóm từ file khác |
| `substack` | Chuỗi con có phạm vi kết thúc riêng |

Cú pháp mở rộng `[value=action ...]` ánh xạ mã trả về sang hành động. [Linux-PAM: cú pháp và control](https://github.com/linux-pam/linux-pam/blob/v1.5.3/doc/man/pam.conf-syntax.xml)

**Bài đọc luồng:** kiểm tra `required` thất bại trước một kiểm tra thành công. Kết quả cuối vẫn thất bại.

Không dùng việc đổi control hoặc loại bỏ dòng từ chối làm cách “sửa nhanh” lỗi đăng nhập. Cách đúng là xác định điều kiện bị vi phạm và khôi phục cấu hình hợp lệ đã được phê duyệt.

## 4. Ubuntu tổ chức cấu hình như thế nào?

Các file `/etc/pam.d/common-*` chứa chính sách dùng chung; profile do gói cung cấp nằm ở `/usr/share/pam-configs/`. `pam-auth-update` quản lý việc lựa chọn và sắp xếp profile. Công cụ cố giữ thay đổi cục bộ; phần đã sửa tay có thể khiến nó ngừng tự cập nhật. Không dùng `--force` như một lệnh sửa lỗi mặc định. [Ubuntu: pam-auth-update](https://manpages.ubuntu.com/manpages/noble/man8/pam-auth-update.8.html)

Khi khảo sát một máy Ubuntu, hãy lập bản đồ thực tế thay vì giả định tất cả dịch vụ dùng chung mọi nhóm:

```bash
ls -l /etc/pam.d/
sed -n '1,220p' /etc/pam.d/sudo
sed -n '1,220p' /etc/pam.d/common-auth
sed -n '1,220p' /etc/pam.d/common-account
sed -n '1,220p' /etc/pam.d/common-password
sed -n '1,220p' /etc/pam.d/common-session
ls -l /usr/share/pam-configs/
```

Nếu gặp chỉ thị nạp file khác, tiếp tục đọc đúng file được tham chiếu. Ghi riêng nhóm `auth`, `account`, `password`, `session`; không xem toàn bộ file là một danh sách chạy liên tục từ đầu đến cuối.

Các đường dẫn hay gặp và điều cần xác minh:

| Vị trí | Câu hỏi kiểm tra |
|---|---|
| `/etc/pam.d/sshd` nếu cài máy chủ SSH | Những nhóm nào được gọi hoặc nạp thêm? |
| `/etc/pam.d/passwd` | Việc đổi mật khẩu đi qua đâu? |
| `/etc/security/` | Module nào đọc file chính sách nào? |
| `/usr/share/pam-configs/` | Profile nào thuộc gói đang cài? |

Không mang nguyên cấu hình `system-auth`, `password-auth` hoặc lệnh quản lý riêng của bản phân phối khác sang Ubuntu.

## 5. Chọn module theo mục tiêu chính sách

### 5.1. Xác thực và trạng thái tài khoản cục bộ

`pam_unix` hỗ trợ cơ chế tài khoản Unix truyền thống, thường dựa vào dữ liệu `passwd` và `shadow`. Thành phần `account` của nó sử dụng các thông tin thời hạn tài khoản, thời hạn mật khẩu. Trong chuỗi đổi mật khẩu, `use_authtok` yêu cầu dùng mật khẩu mới đã được module trước cung cấp. Đây là điểm cần kiểm tra khi ghép module kiểm tra chất lượng với module cập nhật mật khẩu. [Linux-PAM: pam_unix](https://github.com/linux-pam/linux-pam/blob/v1.5.3/modules/pam_unix/pam_unix.8.xml)

Không chép nội dung `/etc/shadow` vào báo cáo hoặc ảnh chụp bài thực hành. Việc chẩn đoán chính sách không đòi hỏi công khai giá trị băm mật khẩu.

### 5.2. Chất lượng mật khẩu mới

`pam_pwquality` kiểm tra mật khẩu trong nhóm `password`, rồi chuyển mật khẩu mới cho module tiếp theo. Tham số đặt trực tiếp trên dòng module có thể ghi đè file cấu hình. Khi yêu cầu áp dụng cả với thao tác đổi mật khẩu do quản trị viên thực hiện, xem xét `enforce_for_root`; vẫn cần thử bằng tài khoản người dùng thông thường. [libpwquality: pam_pwquality](https://github.com/libpwquality/libpwquality/blob/libpwquality-1.4.5/doc/man/pam_pwquality.8.pod)

Một chính sách minh họa cho phòng lab, **không phải một chuẩn bắt buộc cho mọi tổ chức**:

```ini
# /etc/security/pwquality.conf
minlen = 14
dcredit = 0
ucredit = 0
lcredit = 0
ocredit = 0
dictcheck = 1
usercheck = 1
enforcing = 1
enforce_for_root
```

Bốn `credit` bằng 0 tránh cộng điểm làm ngắn yêu cầu `minlen`. `dictcheck` và `usercheck` bật kiểm tra từ điển và tên người dùng. Cần kiểm tra cả `pwquality.conf.d/*.conf`, file chính và tham số module để tìm giá trị xung đột. Chỉ tạo một mục có hiệu lực cho mỗi thiết lập trong file đang chỉnh. [Ubuntu: pwquality.conf](https://manpages.ubuntu.com/manpages/noble/man5/pwquality.conf.5.html)

Mật khẩu đủ chiều dài vẫn có thể bị từ chối vì các kiểm tra khác. Đừng chọn một chuỗi có thể đoán được chỉ để đạt số ký tự. Dùng bí mật thử riêng, không dùng lại mật khẩu thật và không ghi bí mật vào lệnh shell.

Thay chính sách chất lượng không tự viết lại tất cả mật khẩu đã tồn tại. Cần thiết kế riêng việc chuyển đổi người dùng, hỗ trợ và thời điểm áp dụng, thay vì giả định mọi tài khoản lập tức đáp ứng chính sách mới.

### 5.3. Lịch sử mật khẩu

`pam_pwhistory` kiểm tra việc dùng lại mật khẩu và thường lưu lịch sử cục bộ. Nó không phải thay thế chung cho chính sách lịch sử của Kerberos, LDAP hoặc hệ thống danh tính tập trung. Nếu triển khai, phải kiểm tra thứ tự kiểm tra chất lượng, kiểm tra lịch sử và cập nhật mật khẩu trong cùng luồng. [Linux-PAM: pam_pwhistory](https://github.com/linux-pam/linux-pam/blob/v1.5.3/modules/pam_pwhistory/pam_pwhistory.8.xml)

### 5.4. Khóa tạm sau lỗi xác thực

`pam_faillock` cần được tích hợp đúng đường đi của stack. Các vai trò gồm kiểm tra trước xác thực (`preauth`), ghi lỗi (`authfail`) và xử lý thành công (`authsucc`); cũng có cách tích hợp qua nhóm `account`. Không thể kết luận tính năng đã hoạt động chỉ vì module có trên đĩa. [Linux-PAM: pam_faillock](https://github.com/linux-pam/linux-pam/blob/v1.5.3/modules/pam_faillock/pam_faillock.8.xml)

Ví dụ **đọc và thảo luận**, không phải hướng dẫn bật tính năng bằng cách chỉ tạo file:

```ini
# Ví dụ tham số trong /etc/security/faillock.conf
deny = 5
fail_interval = 900
unlock_time = 600
```

`deny` xác định ngưỡng lỗi; `fail_interval` là khoảng xét lỗi, ở đây 15 phút; `unlock_time` là thời gian chờ sau khi khóa, ở đây 10 phút. Ưu tiên file chính sách thay vì rải tham số nhiều nơi. Việc giữ bản ghi sau khởi động lại phụ thuộc vị trí lưu và tính bền vững của thư mục đó. [Linux-PAM: faillock.conf](https://github.com/linux-pam/linux-pam/blob/v1.5.3/modules/pam_faillock/faillock.conf.5.xml)

Để xem bản ghi của đúng tài khoản thử khi tính năng đã được triển khai:

```bash
sudo faillock --user pam-lab
```

Đây là thao tác quan sát; nếu hệ thống dùng thư mục lưu riêng, cần đối chiếu cấu hình trước khi diễn giải kết quả. [Linux-PAM: công cụ faillock](https://github.com/linux-pam/linux-pam/blob/v1.5.3/modules/pam_faillock/faillock.8.xml)

Đánh giá cả nguy cơ từ chối dịch vụ: một ngưỡng khóa quá chặt có thể làm người dùng hợp lệ mất khả năng làm việc. Với tài khoản tập trung, thống nhất trách nhiệm giữa chính sách máy trạm và nhà cung cấp danh tính, không áp hai cơ chế khóa độc lập mà chưa thử nghiệm.

### 5.5. Hạn chế truy cập và thiết lập phiên

- `pam_access` phục vụ quyết định truy cập theo người dùng, nhóm và nguồn truy cập. Dùng nó khi bài toán là “ai được vào từ đâu”, không phải kiểm tra độ mạnh mật khẩu. [Linux-PAM: pam_access](https://github.com/linux-pam/linux-pam/blob/v1.5.3/modules/pam_access/pam_access.8.xml)
- `pam_limits` đặt giới hạn tài nguyên cho phiên người dùng. Nó không phải chính sách xác thực và không nên được xem là cách cấu hình mọi dịch vụ hệ thống. [Linux-PAM: pam_limits](https://github.com/linux-pam/linux-pam/blob/v1.5.3/modules/pam_limits/pam_limits.8.xml)

Bài thực hành bên dưới chỉ thay đổi chất lượng mật khẩu. Không đồng thời thêm khóa tài khoản, giới hạn nguồn đăng nhập và MFA; nếu có lỗi sẽ khó xác định thay đổi nào gây ra.

## 6. SSH: cần kiểm tra lớp ứng dụng

Với OpenSSH Portable, `UsePAM yes` cho phép xử lý PAM `account` và `session` cho các kiểu xác thực; việc xác thực qua PAM còn liên quan tới phương thức được bật. Đăng nhập khóa công khai thành công không chứng minh chuỗi kiểm tra mật khẩu đã được chạy. Ngược lại, dùng khóa công khai không có nghĩa kiểm tra tài khoản và phiên đều bị bỏ qua. [OpenSSH: UsePAM](https://github.com/openssh/openssh-portable/blob/V_9_6_P1/sshd_config.5)

Trên máy có `openssh-server`, dùng các lệnh kiểm tra:

```bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T | grep -Ei 'usepam|passwordauthentication|kbdinteractiveauthentication|authenticationmethods'
```

Lệnh thứ nhất kiểm tra cấu hình SSH; nó **không kiểm tra đúng/sai của toàn bộ chính sách PAM**. Nếu cấu hình có điều kiện `Match`, cần kiểm tra cấu hình hiệu lực cho đúng người dùng và nguồn kết nối theo tài liệu của phiên bản đang dùng. [OpenSSH: chế độ kiểm tra của sshd](https://github.com/openssh/openssh-portable/blob/V_9_6_P1/sshd.8)

Không bật thêm phương thức đăng nhập hoặc thay chính sách SSH chỉ để làm bài thử chất lượng mật khẩu. Có thể thực hiện bài thử qua console của máy ảo.

## 7. Thực hành: kiểm chứng chính sách mật khẩu trên Ubuntu

### 7.1. Điều kiện trước khi thay đổi

Chuẩn bị:

- Máy ảo Ubuntu 24.04 LTS độc lập, có snapshot và console quản trị được phép sử dụng.
- Một tài khoản quản trị riêng và tài khoản thường `pam-lab`, không nằm trong nhóm quản trị.
- Một cửa sổ bảo trì thử nghiệm, không có dữ liệu hoặc người dùng thật.
- Một phiên quản trị đã được xác thực, giữ mở trong suốt thay đổi.
- Cách quay về snapshot đã kiểm chứng. Không xem một cửa sổ `sudo` có thể hết thời gian xác thực là phương án hoàn tác duy nhất.

Ghi lại trạng thái ban đầu:

```bash
cat /etc/os-release
dpkg-query -W libpam0g libpam-runtime libpam-modules
getent passwd pam-lab
id pam-lab
```

Nếu `pam-lab` chưa tồn tại, tạo bằng công cụ quản lý người dùng của Ubuntu trong VM, đặt bí mật thử riêng và xác minh không cấp quyền quản trị. Nếu trùng tài khoản có sẵn hoặc tài khoản miền, chọn tên thử khác và thay nhất quán ở mọi bước.

### 7.2. Sao lưu và cài đúng gói

Trong shell của tài khoản quản trị:

```bash
backup="/root/pam-lab-$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 700 "$backup"
sudo cp -a /etc/pam.d "$backup/"
sudo apt update
sudo apt install libpam-pwquality
```

Đọc danh sách thay đổi của APT trước khi chấp nhận. Gói `libpam-pwquality` cung cấp module kiểm tra chất lượng mật khẩu trên Ubuntu Noble. [Ubuntu: gói libpam-pwquality](https://packages.ubuntu.com/noble/libpam-pwquality)

Xem profile và cấu hình thực tế sau khi cài:

```bash
dpkg -L libpam-pwquality | grep -E 'pam-configs|pam_pwquality'
sed -n '1,220p' /etc/pam.d/common-password
```

Nếu profile chất lượng chưa được chọn, dùng giao diện quản lý của Ubuntu:

```bash
sudo pam-auth-update
```

Giữ nguyên các lựa chọn cần thiết hiện có, chỉ bổ sung profile chất lượng tương ứng với gói vừa kiểm tra. Nếu công cụ báo cấu hình cục bộ khác biệt, dừng để đối chiếu; không ép ghi đè.

Trước khi tiếp tục, xác minh:

- Module chất lượng xuất hiện trong đường đổi mật khẩu được dùng.
- Việc không đạt kiểm tra chất lượng khiến yêu cầu thất bại.
- Module cập nhật mật khẩu sử dụng mật khẩu đã kiểm tra.
- Các thành phần còn lại không bị vô tình loại bỏ.

Nếu các điều kiện chưa rõ, chưa sửa tay stack để “cho chạy được”.

### 7.3. Chỉnh một chính sách, không chép lại toàn bộ stack

Sau khi gói đã được cài, sao lưu file chính sách có sẵn:

```bash
sudo cp -a /etc/security/pwquality.conf "$backup/pwquality.conf.before"
sudoedit /etc/security/pwquality.conf
```

Áp dụng bộ tham số minh họa ở mục 5.2 bằng cách sửa các mục tương ứng, không thêm hàng loạt mục trùng lặp ở cuối file. Xem cả file bổ sung và dòng module để bảo đảm giá trị không bị ghi đè.

Ghi bản đối chiếu chỉ gồm cấu hình:

```bash
sudo diff -u "$backup/pwquality.conf.before" /etc/security/pwquality.conf
sudo diff -ru "$backup/pam.d" /etc/pam.d
```

`diff` trả mã 1 khi phát hiện khác biệt; đây không tự động là lỗi thao tác. Giữ bản sao lưu ở vị trí chỉ quản trị viên truy cập được, vì cấu hình có thể chứa thông tin nội bộ.

### 7.4. Thử bằng đúng tài khoản và phiên mới

Đăng nhập console VM bằng `pam-lab` theo cách bình thường. Xác nhận danh tính rồi tự đổi mật khẩu:

```bash
whoami
passwd
```

Không chạy `sudo passwd pam-lab` để thay cho toàn bộ ca thử người dùng tự đổi mật khẩu. Hai luồng có ngữ cảnh khác nhau.

Thực hiện tuần tự, nhập bí mật tại dấu nhắc chứ không đặt trong lệnh:

| Ca | Thao tác | Kết quả cần kiểm tra |
|---|---|---|
| A | Nhập mật khẩu hiện tại sai một lần rồi dừng yêu cầu | Không được đổi mật khẩu |
| B | Xác thực đúng, đề xuất mật khẩu mới ngắn hơn 14 ký tự | Không cập nhật bằng giá trị bị từ chối |
| C | Xác thực đúng, chọn mật khẩu mới dài, khó đoán và không chứa tên tài khoản | Chỉ thành công khi vượt mọi kiểm tra |
| D | Mở phiên console khác, đăng nhập bằng mật khẩu mới | Đăng nhập hợp lệ, phiên hoạt động bình thường |
| E | Từ phiên quản trị khác, kiểm tra tác vụ quản trị bình thường | Không làm hỏng đường quản trị hợp lệ |

Không lặp nhiều lần ca A nếu VM đã có cơ chế khóa tài khoản. Nếu ca C bị từ chối vì tiêu chí khác, đọc lý do và chọn bí mật phù hợp; không nới chính sách để ép ca thử thành công.

Ghi thời điểm, tài khoản thử, dịch vụ, kết quả, module được ghi nhận. Tuyệt đối không ghi mật khẩu vào báo cáo.

### 7.5. Tiêu chí đạt và hoàn tác

Bài thử đạt khi có bằng chứng:

1. Chính sách được đọc từ đúng nguồn và đúng đường đổi mật khẩu.
2. Giá trị không đạt bị từ chối, giá trị đạt được cập nhật.
3. Một phiên đăng nhập mới hoạt động với thông tin mới.
4. Người quản trị vẫn thực hiện được tác vụ hợp lệ.
5. Đã xác định được mọi file thay đổi và cách quay về trạng thái đã phê duyệt.

Nếu xuất hiện lỗi ngoài dự kiến, giữ phiên quản trị, ngừng thử thêm, lưu bằng chứng cấu hình và nhật ký. Trong VM dùng riêng, quay về snapshot ban đầu theo kế hoạch. Trên máy vận hành, chỉ khôi phục bản cấu hình đã được kiểm chứng, phù hợp phiên bản gói hiện tại và quy trình thay đổi của đơn vị. Không gỡ cơ chế bảo vệ hoặc đặt chính sách cho phép tất cả.

Đổi mật khẩu là thay đổi dữ liệu tài khoản; chỉ khôi phục một file cấu hình không tự trả mật khẩu về giá trị trước đó.

## 8. Chẩn đoán dựa trên bằng chứng

### 8.1. Thu thập nhật ký theo đúng khoảng thử

Ví dụ trên Ubuntu dùng systemd:

```bash
sudo journalctl --since "10 minutes ago" --no-pager
sudo journalctl -u ssh.service --since "10 minutes ago" --no-pager
```

Lọc theo thời gian và đơn vị giúp giảm nhiễu, nhưng một bộ lọc đơn vị có thể không chứa mọi sự kiện liên quan. Nếu chưa thấy gì, xem khoảng thời gian tương ứng trong nhật ký rộng hơn. [systemd: journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

Nếu máy cấu hình ghi `/var/log/auth.log`, kiểm tra file đó nữa. Đường ghi log phụ thuộc cấu hình; không có file này không chứng minh PAM không hoạt động. Che tên người dùng thật, địa chỉ mạng và dữ liệu nhạy cảm trước khi chia sẻ.

Một nhãn dạng `pam_unix(sshd:account)` giúp định vị module, dịch vụ và nhóm tác vụ. Đọc cả sự kiện trước/sau, mã lỗi và thời điểm; không sửa chính sách dựa trên một dòng rời rạc.

### 8.2. Bảng định hướng điều tra

| Hiện tượng | Kiểm tra tiếp | Tránh kết luận vội |
|---|---|---|
| Mật khẩu đúng nhưng bị từ chối | Nhóm account, thời hạn, hạn chế dịch vụ | Không mặc định là lỗi mật khẩu |
| Đổi mật khẩu không đạt yêu cầu vẫn thành công | Đúng đường password chưa, tham số hiệu lực, ngữ cảnh người đổi | Không chỉ nhìn file pwquality.conf |
| Sau cài gói mà stack không đổi | Profile được chọn chưa, có sửa cục bộ không | Không dùng ép ghi đè ngay |
| SSH khác console | Dịch vụ PAM, phương thức SSH, điều kiện kết nối | Không cho rằng hai luồng giống nhau |
| Xác thực xong nhưng không có phiên dùng được | Nhóm session, home, tài nguyên và log ứng dụng | Không nới auth để chữa lỗi session |
| Một tài khoản từ xa thất bại | Nguồn danh tính, kết nối và chính sách trung tâm | Không thay hàng loạt tài khoản cục bộ |

Thứ tự xử lý đề xuất:

1. Xác nhận đúng người dùng, dịch vụ và thời gian.
2. Đọc cấu hình hiệu lực cùng các file được nạp.
3. So sánh với lần thay đổi gần nhất.
4. Phân loại lỗi theo nhóm tác vụ.
5. Kiểm tra module, gói và nguồn dữ liệu liên quan.
6. Thay đổi tối thiểu trong VM, rồi thử lại cả ca được phép và bị từ chối.
7. Chỉ triển khai khi có phương án quay lui và bằng chứng kiểm thử.

## 9. Bài tự kiểm tra

### Đề bài

Một VM Ubuntu có tài khoản thường `pam-lab`. Người quản trị vừa cài module chất lượng và đặt chính sách tối thiểu 14 ký tự. Báo cáo thử nghiệm hiện có:

- Đã đọc `pwquality.conf`, chưa đọc `common-password`.
- Đăng nhập SSH bằng khóa công khai thành công.
- Chưa thử người dùng tự chạy `passwd`.
- Chưa mở phiên console mới sau thay đổi.

Trả lời:

1. Báo cáo đã chứng minh chính sách mật khẩu hoạt động chưa?
2. Cần thêm ba bằng chứng nào?
3. Vì sao đổi mật khẩu và đăng nhập là hai ca thử khác nhau?
4. Nếu xác thực thành công nhưng account bị từ chối, nên điều tra đâu?
5. Có nên bật đồng thời khóa lỗi đăng nhập trong lần thử này không?

### Tự đối chiếu

1. Chưa. Việc đọc file và đăng nhập bằng khóa không chứng minh đường đổi mật khẩu đã gọi module chất lượng.
2. Cần bản đồ đường password thực tế; ca mật khẩu không đạt bị từ chối và ca đạt được cập nhật; phiên mới đăng nhập hợp lệ cùng xác nhận đường quản trị còn hoạt động.
3. Đổi mật khẩu xử lý việc cập nhật thông tin xác thực; đăng nhập kiểm tra quyền sử dụng dịch vụ và thiết lập phiên theo luồng ứng dụng.
4. Kiểm tra nhóm account của đúng dịch vụ, dữ liệu thời hạn và các hạn chế truy cập, không làm yếu nhóm auth.
5. Không nên gộp. Tách thay đổi để biết chính xác cơ chế nào gây ra kết quả.

## 10. Ghi nhớ

PAM là một chuỗi quyết định có ngữ cảnh, không phải một công tắc bật/tắt đăng nhập. Muốn quản trị an toàn, luôn gắn **dịch vụ**, **nhóm tác vụ**, **thứ tự module**, **nguồn chính sách** và **bằng chứng kiểm thử** với nhau. Trên Ubuntu, tôn trọng cấu hình do gói quản lý, thay đổi nhỏ, giữ đường quản trị hợp lệ và thử bằng phiên mới trước khi coi công việc hoàn tất.
