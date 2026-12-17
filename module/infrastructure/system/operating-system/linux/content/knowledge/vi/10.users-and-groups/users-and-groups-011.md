# Dùng getent và id để phân biệt lỗi tra cứu tài khoản qua SSSD với lỗi quyền trên Ubuntu

Một người dùng miền không đăng nhập được, một lệnh `chown` báo không biết tên tài khoản, và một ứng dụng báo không đọc được tệp. Cả ba sự cố có thể bị gọi chung là “lỗi quyền”, nhưng chúng nằm ở những tầng khác nhau. Sửa mode của tệp sẽ không làm Ubuntu tìm thấy một tài khoản mà NSS chưa tra được; khởi động lại SSSD cũng không tự bổ sung nhóm vào một tiến trình đã chạy từ trước.

Bài học thuộc chương Người dùng và nhóm của module OPERATING_SYSTEM_LINUX. Mục tiêu là dùng các phép quan sát nhỏ trên Ubuntu để xác định tầng đang có vấn đề, thu thập bằng chứng và chọn bước xử lý phù hợp. Bài không hướng dẫn gia nhập mới Active Directory, triển khai LDAP hoặc thay đổi chính sách xác thực của tổ chức.

## 1. Phạm vi và kết quả cần đạt

Bạn sẽ học cách:

- Tra cứu một tài khoản hoặc nhóm cụ thể bằng `getent`, thay vì chỉ tìm tên trong `/etc/passwd` hoặc liệt kê toàn bộ thư mục.
- Đọc UID, GID chính và nhóm bổ sung bằng `id`; phân biệt dữ liệu được tra cứu với danh tính mà tiến trình đang mang.
- So sánh nguồn `files` và `sss` trên Ubuntu dùng glibc để khoanh vùng NSS/SSSD.
- Nhận ra kết quả từ cache, tên tài khoản không đúng định dạng, xung đột tài khoản cục bộ và khác biệt UID/GID.
- Tách lỗi tra cứu danh tính khỏi lỗi mật khẩu, chính sách đăng nhập, sudo và quyền truy cập tệp.
- Ghi lại kết quả đủ cụ thể để chuyển cho người quản trị SSSD hoặc dịch vụ danh tính.

Có hai môi trường học tập:

1. **Máy Ubuntu đã tích hợp SSSD:** dùng quy trình chỉ đọc và tài khoản thử đã được quản trị viên cung cấp. Không dùng tên miền minh họa để truy vấn hệ thống thật.
2. **Máy ảo Ubuntu độc lập:** làm lab tài khoản cục bộ ở phần sau để quan sát quyền và nhóm của phiên cũ. Lab này không mô phỏng kết nối LDAP/AD và không chứng minh SSSD đang hoạt động.

Các lệnh trong bài là hướng dẫn thực hành, không phải báo cáo đã thực thi trên máy của bạn. Tên miền `corp.example.test`, tài khoản `linh@corp.example.test` và các số ID trong tình huống là dữ liệu giả lập để phân tích.

## 2. Mô hình ba tầng cần giữ riêng

### 2.1. Tra cứu danh tính: tên này tương ứng với ai?

Ứng dụng cần ánh xạ một tên người dùng sang UID, GID, home, shell; hoặc một tên nhóm sang GID. Trên Ubuntu, nhiều chương trình gọi các hàm của Name Service Switch, viết tắt **NSS**.

NSS chọn nguồn và thứ tự tra cứu theo `/etc/nsswitch.conf`. Nguồn `files` thường phục vụ tài khoản cục bộ; nguồn `sss` gọi thư viện NSS của SSSD. SSSD có thể trả lời từ cache hoặc liên lạc với nhà cung cấp danh tính như AD/LDAP. [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html)

Một luồng khái quát:

```text
getent / id có chỉ định tài khoản / ứng dụng dùng NSS
                       |
                 cấu hình NSS
                  /         \
               files        sss
                 |           |
        dữ liệu cục bộ   SSSD NSS responder
                             |
                     cache / backend miền
                             |
                  nhà cung cấp danh tính
```

Sơ đồ mô tả đường tra cứu tên, không mô tả đầy đủ đường xác thực mật khẩu.

### 2.2. Xác thực và cho phép đăng nhập: người này có được vào không?

Sau khi biết tài khoản là ai, dịch vụ còn có thể xác thực mật khẩu, khóa, Kerberos hoặc phương thức khác. PAM và chính sách truy cập có thể quyết định cho phép hoặc từ chối một phiên.

SSSD hỗ trợ cả thông tin danh tính lẫn các chức năng xác thực/truy cập, nhưng đó là những chức năng cần kiểm tra riêng. Thành công của `getent passwd` chưa chứng minh mật khẩu đúng hoặc SSH sẽ cho đăng nhập. Khi danh tính chưa tra được, cần giải quyết bước đó trước khi phân tích sâu hơn việc đăng nhập. [SSSD: Troubleshooting Basics](https://sssd.io/troubleshooting/basics.html)

### 2.3. Quyền thực thi: tiến trình hiện tại có làm được việc không?

Một khi tiến trình đã tồn tại, nhân Linux kiểm tra các UID/GID và nhóm mà tiến trình mang, quyền tệp/thư mục, ACL và các cơ chế hạn chế khác. Nhân không gửi một truy vấn LDAP mới cho mỗi lần chương trình mở tệp.

Một tài khoản được tra cứu thành công vẫn có thể không có quyền ghi vào một thư mục. Ngược lại, phiên đã có UID và nhóm phù hợp có thể tiếp tục truy cập tài nguyên cục bộ ngay cả khi việc chuyển một UID sang tên tạm thời thất bại.

| Câu hỏi | Phép quan sát chính | Chưa đủ để kết luận |
| --- | --- | --- |
| NSS tìm thấy tài khoản không? | `getent passwd <ten>` | Mật khẩu đúng, miền online, quyền tệp đúng |
| Tra cứu được các nhóm nào cho tài khoản? | `id <ten>`, `getent initgroups <ten>` | Phiên đang chạy đã mang các nhóm ấy |
| Tiến trình hiện tại mang UID/GID nào? | `id`, `id -u`, `id -G` | Mọi hạn chế của ứng dụng hoặc dịch vụ đã được tái hiện |
| Có đăng nhập được qua một dịch vụ không? | Kiểm tra dịch vụ/PAM và log tương ứng | Có quyền sudo hoặc quyền ghi vào một thư mục |
| Có đọc/ghi được đúng tài nguyên không? | Thao tác thực tế dưới danh tính cần thử | Nhà cung cấp danh tính đang trả dữ liệu mới nhất |

## 3. getent: hỏi đúng cơ sở dữ liệu và đúng khóa

### 3.1. Tra một tài khoản cụ thể

Trên máy đã tích hợp miền, thay giá trị sau bằng tên thử được cấp cho bạn:

```bash
account='linh@corp.example.test'
getent passwd "$account"
printf 'getent_exit=%s\n' "$?"
```

Ví dụ một bản ghi giả lập:

```text
linh@corp.example.test:*:210100:210001:Linh:/home/linh@corp.example.test:/bin/bash
```

Các trường được phân cách bởi dấu hai chấm:

```text
tên : trường mật khẩu : UID : GID chính : thông tin mô tả : home : shell
```

Dấu `*` hoặc `x` trong trường thứ hai không cung cấp mật khẩu để bạn kiểm tra. Không dùng `getent shadow` để xử lý một sự cố tra cứu tên thông thường.

Mã thoát của `getent` trên glibc có ý nghĩa: 0 là thành công; 1 liên quan đối số hoặc cơ sở dữ liệu không được biết; 2 là có khóa yêu cầu không tìm được; 3 là cơ sở dữ liệu không hỗ trợ liệt kê. Mã 2 cho biết **đường tra cứu này không trả về khóa**, không chứng minh tài khoản chắc chắn không tồn tại trên máy chủ danh tính. [getent(1)](https://man7.org/linux/man-pages/man1/getent.1.html)

Đặt lệnh in `$?` ngay sau lệnh cần kiểm tra. Nếu đã chạy một lệnh khác, `$?` thuộc lệnh mới nhất ấy.

### 3.2. Tra tên và tra số để đối chiếu

Khi đã có UID/GID từ bản ghi hoặc từ tệp:

```bash
getent passwd 210100
getent group 210001
```

Các số trên chỉ thuộc dữ kiện giả lập. Trên máy thật, dùng số vừa quan sát, không đoán UID từ tên.

So sánh tra theo tên và theo số có thể phát hiện:

- Tên ngắn và tên đầy đủ trả về các tài khoản khác nhau.
- Dữ liệu UID/GID không thống nhất giữa các máy hoặc nguồn.
- Tệp vẫn mang một số ID cũ dù tên hiển thị đã thay đổi.
- Phép đổi UID sang tên gặp lỗi, trong khi tiến trình vẫn giữ nguyên UID số.

Không tự sửa ID mapping hoặc chạy `chown` hàng loạt chỉ để làm tên hiển thị trở nên quen thuộc. Quyền sở hữu được lưu bằng số; đổi ánh xạ có thể làm nhiều tệp trỏ đến danh tính khác.

### 3.3. Không dùng liệt kê toàn bộ làm phép thử tồn tại

Hai lệnh sau hỏi những việc khác nhau:

```bash
getent passwd
getent passwd "$account"
```

Lệnh đầu yêu cầu liệt kê; lệnh sau hỏi một khóa cụ thể. Trong triển khai SSSD, việc liệt kê tài khoản miền thường không được bật. Vì vậy, không thấy người dùng miền trong toàn bộ đầu ra `getent passwd` không đủ để kết luận không tra được người đó.

Cũng không dùng `grep linh /etc/passwd` để chứng minh tài khoản AD/LDAP không tồn tại: tài khoản mạng không nhất thiết có bản ghi cục bộ trong tệp này. Khi kiểm tra lỗi một người dùng, hãy truy vấn đúng người dùng đó để giảm nhiễu và tránh gửi yêu cầu liệt kê lớn tới dịch vụ danh tính.

## 4. id: tài khoản được tra cứu khác tiến trình đang chạy

### 4.1. Khi có đối số tài khoản

```bash
id "$account"
id -u "$account"
id -g "$account"
id -G "$account"
getent initgroups "$account"
```

Các lệnh có tên tài khoản hỏi hệ thống về tài khoản được chỉ định. Chúng không đổi danh tính của shell đang đứng. `getent initgroups` giúp quan sát danh sách nhóm được tính cho người dùng, thay vì chỉ xem trường thành viên của một bản ghi nhóm.

Ví dụ giả lập:

```text
uid=210100(linh@corp.example.test) gid=210001(domain-users@corp.example.test) groups=210001(domain-users@corp.example.test),210500(project@corp.example.test)
```

Điều cần giữ lại khi phân tích là các số UID/GID, tên chuẩn trả về, nhóm mong đợi có hiện diện hay không, mã thoát và thời điểm tra cứu.

### 4.2. Khi không có đối số tài khoản

Chạy trong đúng phiên đang gặp lỗi:

```bash
id
id -u
id -g
id -G
```

Lúc này thông tin định danh thuộc tiến trình đang chạy lệnh. Dạng in tên có thể cần NSS để chuyển các số sang tên; các lệnh in số giúp tách việc hiển thị tên khỏi danh sách ID mà phiên đang mang. [id(1)](https://manpages.debian.org/bookworm/coreutils/id.1.en.html)

Đây là cặp so sánh quyết định trong nhiều sự cố nhóm:

```bash
id "$account"
id
```

Giả sử tài khoản vừa được thêm vào nhóm dự án. `id "$account"` đã có GID 210500 nhưng `id` trong shell cũ chưa có số đó. Bạn đang thấy dữ liệu tra cứu mới và danh tính phiên cũ khác nhau. Chạy lại `id "$account"` nhiều lần không bổ sung GID vào shell cũ.

Phiên mới phải được tạo qua cơ chế phù hợp để nhận danh sách nhóm mới. Với daemon hoặc tác vụ lâu dài, cần đối chiếu danh tính của chính tiến trình đó và quy trình khởi tạo của nó. Không mặc định rằng một shell sudo thử nghiệm tái hiện đầy đủ dịch vụ systemd.

### 4.3. Vì sao getent group chưa nói hết thành viên?

```bash
getent group 'project@corp.example.test'
```

Đầu ra thường có dạng:

```text
tên_nhóm : trường_mật_khẩu : GID : danh_sách_thành_viên
```

Không thấy tên người dùng trong trường cuối chưa đủ để phủ nhận thành viên nhóm:

- Nhóm chính của tài khoản được ghi qua GID trong bản ghi passwd, không bắt buộc lặp tên ở trường thành viên nhóm.
- SSSD có tùy chọn và cách lấy thành viên tối ưu hóa, ví dụ không trả đầy đủ danh sách thành viên trong tra cứu nhóm.
- Với nhóm lồng nhau, kết quả mở rộng thành viên còn phụ thuộc provider và cấu hình.

Hãy dùng `id "$account"` hoặc `getent initgroups "$account"` để hỏi nhóm của người dùng, rồi so với `id` trong phiên gặp lỗi. Không tự thêm một thành viên cục bộ cùng tên để che sự khác biệt chưa giải thích được.

## 5. Khoanh vùng giữa files, NSS tổng hợp và SSSD

### 5.1. Đọc cấu hình NSS trước khi sửa bất cứ thứ gì

```bash
grep -E '^[[:space:]]*(passwd|group|initgroups):' /etc/nsswitch.conf
```

Ví dụ minh họa giản lược:

```text
passwd: files sss
group:  files sss
```

Máy thật có thể có thêm `systemd`, `compat` hoặc các biểu thức điều khiển như `[STATUS=ACTION]`. Thứ tự và điều kiện dừng ảnh hưởng nguồn nào có cơ hội được hỏi. Nếu có dòng `initgroups:` riêng, cần xem cả dòng đó khi điều tra việc thiếu nhóm.

Không chép đè ví dụ hai dòng lên máy thật. Một cấu hình khác ví dụ không tự động là cấu hình sai.

### 5.2. So sánh nguồn bằng tùy chọn của glibc

Trên Ubuntu dùng glibc:

```bash
getent -s files passwd "$account"
printf 'files_exit=%s\n' "$?"

getent -s sss passwd "$account"
printf 'sss_exit=%s\n' "$?"

getent passwd "$account"
printf 'combined_exit=%s\n' "$?"
```

`-s` chọn nguồn cho truy vấn của lệnh này; không sửa `/etc/nsswitch.conf`. Dùng nó để so sánh có kiểm soát, không coi đây là cách ứng dụng thông thường sẽ tự động vận hành.

**Nguồn `sss` vẫn đi qua thư viện NSS của SSSD và SSSD, có thể được trả lời từ cache. Đây không phải phép truy vấn LDAP/AD trực tiếp và không bỏ qua mọi lớp cache.**

| Kết quả quan sát | Giả thuyết cần kiểm tra tiếp |
| --- | --- |
| `files` tìm thấy, `sss` không tìm thấy, truy vấn tổng hợp trả bản ghi local | Có thể chỉ là tài khoản cục bộ; phải xác định tài khoản mong đợi thuộc nguồn nào |
| `sss` trả đúng bản ghi miền nhưng truy vấn tổng hợp không trả hoặc trả bản ghi khác | Thứ tự/điều kiện NSS, xung đột tên hoặc ngữ cảnh chương trình khác |
| Cả hai nguồn đều trả cùng một tên nhưng UID khác nhau | Xung đột danh tính; so sánh tên chuẩn và ID trước khi thay quyền |
| `files` không có, `sss` không có, truy vấn tổng hợp cũng không có | Tiếp tục từ định dạng tên, thư viện NSS, responder, miền và backend; chưa kết luận tài khoản bị xóa |
| Truy vấn tổng hợp thành công nhưng chương trình riêng vẫn không biết người dùng | Kiểm tra container/chroot, thư viện, cache hoặc cách chương trình tra danh tính |

Một phép thử có thể không có ý nghĩa nếu tên được đưa vào sai định dạng mà provider yêu cầu. Luôn dùng cùng một khóa để so sánh nguồn, sau đó mới thay từng yếu tố.

### 5.3. Tên ngắn, tên đầy đủ và xung đột

Một cấu hình SSSD có thể yêu cầu tên dạng `user@domain`. Ví dụ Ubuntu tích hợp AD dùng `use_fully_qualified_names` để biểu diễn tên đầy đủ. Tên ngắn thất bại nhưng tên đầy đủ thành công không phải bằng chứng quyền tệp có vấn đề. [Ubuntu: SSSD với Active Directory](https://ubuntu.com/server/docs/how-to/sssd/with-active-directory/)

Nếu tổ chức cho phép cả hai dạng, so sánh:

```bash
getent passwd 'linh'
getent passwd 'linh@corp.example.test'
getent -s files passwd 'linh'
getent -s sss passwd 'linh@corp.example.test'
```

Đây vẫn là tên giả lập. Trong kết quả thật, so sánh **UID/GID**, không chỉ phần tên. Tài khoản cục bộ `linh` có thể được tìm thấy trước tài khoản miền cùng tên ngắn. Tạo thêm người dùng local cùng tên không sửa đường tra cứu miền và có thể làm sự cố khó hiểu hơn.

## 6. Khi getent hoặc id không tra được tài khoản miền

Quy trình này dành cho máy đã được cấu hình SSSD. Chỉ thu thập thông tin trong phạm vi quản trị được cấp; không cần hiển thị mật khẩu bind, khóa hoặc toàn bộ cấu hình vào bản báo cáo.

### 6.1. Ghi một lần tái hiện có thời điểm

```bash
date -Is
getent passwd "$account"
printf 'passwd_exit=%s\n' "$?"
id "$account"
printf 'id_exit=%s\n' "$?"
```

Dùng tài khoản đã được xác nhận tồn tại bởi quản trị viên danh tính. Ghi cả máy xảy ra lỗi, tên chuẩn được dùng, thời điểm thay đổi gần nhất và tài khoản này đã từng được tra thành công trên máy đó chưa.

Không chạy liên tục nhiều phép thử ngẫu nhiên giữa các lần đọc log. Một lần tái hiện có thời điểm rõ thường hữu ích hơn hàng trăm dòng không biết gắn với yêu cầu nào.

### 6.2. Kiểm tra thành phần và trạng thái

```bash
systemctl status sssd --no-pager
systemctl list-units --all 'sssd*'
command -v sssctl
```

Trạng thái `active` của dịch vụ không chứng minh một người dùng cụ thể tra được, mọi responder đều nhận yêu cầu hoặc domain đang online. Tùy phiên bản và cách đóng gói, responder có thể liên quan đến socket activation; đọc trạng thái thực tế thay vì kết luận từ việc một unit phụ có hay không.

Nếu `sssctl` có sẵn:

```bash
sudo sssctl config-check
sudo sssctl domain-list
```

Sau đó chọn **đúng tên miền trong đầu ra**, không mặc định tên miền SSSD bằng tên DNS bạn đang đoán:

```bash
domain='corp.example.test'
sudo sssctl domain-status "$domain" --online
```

`sssctl` có các lệnh xem miền, máy chủ và đối tượng cache; dùng `sssctl <lenh> --help` để đối chiếu phiên bản. Thiếu công cụ `sssctl` không đồng nghĩa SSSD chưa cài hoặc chưa chạy: công cụ quản trị trên Ubuntu thuộc gói `sssd-tools`. [sssctl(8)](https://manpages.debian.org/bookworm/sssd-tools/sssctl.8.en.html), [Ubuntu: Troubleshooting SSSD](https://ubuntu.com/server/docs/how-to/sssd/troubleshooting/)

`config-check` phát hiện các vấn đề cấu hình mà công cụ hỗ trợ, nhưng không xác nhận được mọi liên kết mạng, mọi tài khoản hoặc mật khẩu. Một domain báo offline vẫn có thể trả thông tin từng được cache; một domain online cũng không bảo đảm tài khoản có đúng thuộc tính hay nằm trong phạm vi tìm kiếm.

### 6.3. Theo đường yêu cầu thay vì chỉ nhìn một log

```bash
sudo journalctl -u sssd --since '-10 min' --no-pager
sudo ls -l /var/log/sssd
```

Nếu hệ thống ghi log NSS responder ra tệp này, xem đoạn gần thời điểm tái hiện:

```bash
sudo tail -n 100 /var/log/sssd/sssd_nss.log
```

Với tệp log domain, chọn tên thực tế đã thấy trong thư mục. Không giả định một log rỗng hoặc một tệp chưa được tạo có nghĩa là không có lỗi; nơi ghi và mức chi tiết phụ thuộc cấu hình.

Các câu hỏi theo thứ tự:

1. Yêu cầu có vào thư viện NSS `sss` và NSS responder không?
2. Có được trả lời từ cache hay gửi tới backend miền?
3. Backend có chọn đúng domain/provider không?
4. Nếu cần hỏi máy chủ, việc tìm máy chủ, kết nối và truy vấn có thành công không?
5. Người dùng có các thuộc tính và ánh xạ ID mà cấu hình yêu cầu không?

Backend là thành phần giao tiếp với nhà cung cấp và quản lý dữ liệu cache cho miền. Lỗi DNS, kết nối, chứng chỉ hoặc phạm vi tìm kiếm cần được điều tra theo provider thực tế; không tự đổi sang kết nối không kiểm tra chứng chỉ để làm phép thử qua được. [SSSD: Troubleshooting Backend](https://sssd.io/troubleshooting/backend.html)

Nếu log hiện tại chưa đủ, quản trị viên có thể bật mức debug tạm thời cho đúng thành phần, ghi lại mức trước đó và khôi phục sau phép tái hiện. Không bật debug rộng rồi bỏ quên hoặc gửi nguyên log chứa dữ liệu tổ chức ra ngoài.

## 7. Cache và danh tính phiên là hai vấn đề khác nhau

Cache giúp giảm độ trễ và hỗ trợ một số tình huống offline. Vì vậy:

- `getent` trả bản ghi không chứng minh máy chủ danh tính vừa được truy vấn.
- Thay thành viên nhóm trên AD/LDAP không bắt buộc hiện ra ngay ở mọi máy.
- Thông tin người dùng cũ còn được cache không chứng minh tài khoản đang được phép đăng nhập theo mọi dịch vụ.
- Kết quả mới của `id "$account"` không sửa danh sách nhóm của shell hoặc daemon đang sống.

Nếu công cụ hỗ trợ, xem đối tượng cache bằng:

```bash
sudo sssctl user-show "$account"
```

Đọc thời điểm và trạng thái trong ngữ cảnh phiên bản đang dùng. Đối tượng có trong cache là một bằng chứng về dữ liệu lưu cục bộ, không thay thế xác nhận ở nguồn danh tính.

Khi đã ghi nhận lỗi, xác nhận backend phù hợp đang online và quyết định cần nạp lại **một đối tượng cụ thể**, quản trị viên có thể dùng cơ chế hết hạn có phạm vi:

```bash
sudo sss_cache -u "$account" -d "$domain"
```

Lệnh này làm hết hạn bản ghi cache phù hợp để backend nạp lại khi có thể; nó không đổi UID/GID của các tiến trình đã chạy. Đối tượng nhóm liên quan có thể cần được xem xét riêng theo kết quả điều tra. Không coi một lệnh hết hạn người dùng là cam kết làm mới mọi nhóm lồng nhau hoặc mọi cache của ứng dụng. [sss_cache(8)](https://manpages.debian.org/bookworm/sssd-tools/sss_cache.8.en.html)

Không bắt đầu bằng xóa toàn bộ cơ sở dữ liệu cache hoặc ngắt dịch vụ trên máy đang phụ thuộc xác thực offline. Ghi nhận dữ liệu trước, chọn phạm vi nhỏ, kiểm tra khả năng truy cập nguồn và đánh giá tác động đến đăng nhập. Xóa cache không sửa mode tệp, không bổ sung nhóm cho phiên cũ và có thể làm mất dữ liệu cần để tiếp tục hoạt động offline.

## 8. Khi danh tính đã tra được: kiểm tra đúng loại quyền

Giả sử `getent passwd "$account"` và `id "$account"` đã trả đúng UID/GID. Tiếp theo cần xác định triệu chứng cụ thể.

### 8.1. Đăng nhập bị từ chối

Chuyển sang dịch vụ thật đang từ chối, chẳng hạn SSH, console hoặc một ứng dụng PAM. Kiểm tra cơ chế xác thực, trạng thái tài khoản và access policy của dịch vụ; không suy ra “mật khẩu sai” chỉ từ một thông báo chung.

Nếu công cụ và dịch vụ PAM tương ứng có sẵn, có thể kiểm tra pha account, ví dụ với SSH:

```bash
sudo sssctl user-checks -a acct -s sshd "$account"
```

Chỉ dùng `sshd` khi đó là dịch vụ cần kiểm tra và máy có cấu hình PAM tương ứng. Pha `acct` kiểm tra account management, **không phải phép kiểm tra mật khẩu thành công**. Kết quả cũng không tái hiện toàn bộ điều kiện kết nối SSH như khóa, cấu hình sshd hoặc thư mục home.

### 8.2. sudo không cho chạy

Một người dùng được NSS nhận diện vẫn cần quyền sudo phù hợp. Thông báo không được phép chạy lệnh phải được điều tra ở chính sách sudo/RunAs/chương trình/đối số. Không sửa quyền thư mục hoặc bật mật khẩu root để xử lý việc chưa được cấp sudo.

### 8.3. Mở tệp bị từ chối

Quan sát trong phiên gặp lỗi:

```bash
id -u
id -g
id -G
ls -ln /duong/dan/tep
namei -l /duong/dan/tep
```

Thay bằng đường dẫn thật và chỉ đọc trong quyền được cấp. `ls -ln` hiển thị UID/GID số để việc đổi tên qua NSS không che mất dữ kiện. `namei -l` giúp nhìn các thư mục cha và liên kết trên đường đi.

Cần đối chiếu loại thao tác: đọc nội dung tệp, đi qua thư mục, tạo mục mới hay xóa/đổi tên mục. Quyền trên tệp cuối không đủ nếu thiếu quyền tìm kiếm `x` trên một thư mục cha. Nếu có ACL, đọc ACL và mask; nếu các quyền này phù hợp, tiếp tục xem mount chỉ đọc, AppArmor, namespace hoặc cơ chế của hệ thống tệp.

Quản trị viên có thể chạy một phép thử nhỏ bằng `sudo -u "$account" -- <chuong_trinh>` nếu được cấp quyền. Đây là một tiến trình mới với ngữ cảnh do sudo tạo, không mặc nhiên tái hiện nhóm của phiên cũ hay mọi giới hạn của dịch vụ thật.

## 9. Lab trên máy ảo: tra được tài khoản vẫn có thể thiếu quyền

### 9.1. Dữ kiện lab

Thực hiện trên máy ảo Ubuntu riêng với hai terminal. Người thao tác có tài khoản quản trị thường được phép dùng sudo. Lab chỉ dùng dữ liệu cục bộ:

| Đối tượng | Tên hoặc đường dẫn | Vai trò |
| --- | --- | --- |
| Tài khoản thử | `labnss_user` | Người dùng thường, có Bash, không có quyền sudo |
| Nhóm chính riêng | `labnss_user` | Nhóm tạo cùng tài khoản |
| Nhóm dự án | `labnss_team` | Cấp quyền ghi thư mục qua thành viên nhóm |
| Thư mục dự án | `/srv/labnss-demo` | Root sở hữu, nhóm labnss_team, mode 2770 |
| Terminal A | Shell quản trị thường | Tạo đối tượng và thay thành viên nhóm |
| Terminal B | Shell labnss_user được mở trước khi thay nhóm | Quan sát danh tính của phiên cũ |

Lab không cần cài SSSD, không gia nhập miền và không sửa `nsswitch.conf`. Các kết quả ở đây chứng minh cơ chế NSS cục bộ và danh tính tiến trình; muốn kiểm tra backend SSSD phải dùng máy đã tích hợp miền.

### 9.2. Kiểm tra không trùng đối tượng

Tại terminal A:

```bash
id -u
sudo -v
getent passwd labnss_user
getent group labnss_user
getent group labnss_team
sudo ls -ld -- /home/labnss_user /srv/labnss-demo
```

Chỉ tiếp tục khi:

- `id -u` khác 0 và tài khoản hiện tại được cấp quyền quản trị cần thiết.
- Không có tài khoản hoặc nhóm mang các tên được đặt trong lab.
- Cả hai đường dẫn đều chưa tồn tại; lỗi phải là không có đường dẫn, không phải thiếu quyền khảo sát.

Nếu thấy một đối tượng đã tồn tại hoặc không xác định được trạng thái nguồn tài khoản, dừng phần tạo. Không xóa đối tượng hoặc tái sử dụng thư mục chưa rõ dữ liệu để làm cho ví dụ chạy được.

### 9.3. Tạo người dùng nhưng chưa cấp nhóm dự án

Tại terminal A:

```bash
sudo groupadd labnss_team
sudo useradd -m -U -s /bin/bash labnss_user
sudo install -d -o root -g labnss_team -m 2770 /srv/labnss-demo

getent -s files passwd labnss_user
getent passwd labnss_user
id labnss_user
getent initgroups labnss_user
ls -ldn /srv/labnss-demo
```

Dự kiến:

- `getent` tìm thấy bản ghi người dùng.
- `id labnss_user` có UID/GID đã được hệ thống cấp.
- Chưa có GID của labnss_team trong danh sách nhóm của labnss_user.
- Thư mục thuộc UID 0, GID của labnss_team, mode 2770.

Không đặt một UID/GID cố định để khớp ví dụ. Ghi lại số thực tế trên máy bạn. Tài khoản được tạo chưa có mật khẩu đăng nhập dùng được; việc chạy lệnh thử bên dưới dựa vào quyền sudo của quản trị viên, không yêu cầu mở mật khẩu tài khoản.

Nếu một lệnh tạo thất bại, dừng và giải thích lỗi trước khi tiếp tục. Trạng thái tạo được một phần không đủ làm nền cho kết luận về quyền.

### 9.4. Mở phiên cũ và chứng minh lỗi quyền

Tại terminal B, bắt đầu từ shell quản trị thường:

```bash
cd /tmp
sudo -u labnss_user -- /bin/bash --noprofile --norc
```

Từ đây, các lệnh trong terminal B đang chạy bên trong shell labnss_user. Kiểm tra:

```bash
id
id -u
id -G
getent passwd labnss_user
printf 'before-group-change\n' > /srv/labnss-demo/before.txt
printf 'write_exit=%s\n' "$?"
```

Mong đợi: tài khoản tra được nhưng thao tác tạo tệp bị từ chối, mã thoát khác 0. UID hiện tại không phải 0; danh sách nhóm chưa có labnss_team, trong khi thư mục chỉ cho owner và nhóm dự án truy cập.

Đây là lỗi quyền có dữ kiện rõ ràng. Việc thêm bản ghi local khác, xóa cache SSSD hoặc sửa mật khẩu không giải thích được sự thiếu GID của tiến trình.

**Giữ terminal B và shell này đang mở.** Không chạy `newgrp`, không mở shell đăng nhập khác ở terminal B trước bước so sánh tiếp theo.

### 9.5. Cập nhật nhóm trong cơ sở dữ liệu

Quay về terminal A:

```bash
sudo usermod -aG labnss_team labnss_user
id labnss_user
getent initgroups labnss_user
getent group labnss_team
```

Mong đợi: tra tài khoản nay thấy nhóm labnss_team. `-aG` thêm nhóm bổ sung và giữ những nhóm bổ sung khác; không bỏ `-a` khi dùng ví dụ này.

Quay lại **đúng shell cũ trong terminal B**:

```bash
id -u
id -G
id -G labnss_user
getent initgroups labnss_user
printf 'still-old-session\n' > /srv/labnss-demo/stale-session.txt
printf 'write_exit=%s\n' "$?"
```

Mong đợi:

- `id -G labnss_user` và `getent initgroups labnss_user` đã có GID dự án trong kết quả tra cứu.
- `id -G` không có tên tài khoản vẫn thiếu GID đó trong shell cũ.
- Phép ghi vẫn thất bại.

Chỉ gọi đây là sự khác biệt giữa dữ liệu nhóm và phiên cũ khi bạn đã xác nhận UID của phiên chính là UID của tài khoản đang so sánh. So `id` ở shell quản trị với `id labnss_user` đơn thuần là so hai người dùng khác nhau.

### 9.6. Tạo tiến trình mới để nhận danh sách nhóm

Tại terminal B, thoát shell labnss_user:

```bash
exit
```

Đảm bảo đã trở lại tài khoản quản trị thường, rồi chạy:

```bash
id
sudo -u labnss_user -- /bin/sh -c 'id; umask 077; printf "new-process\n" > /srv/labnss-demo/after.txt'
printf 'new_process_exit=%s\n' "$?"
sudo ls -ln /srv/labnss-demo/after.txt
```

Với chính sách sudo thông thường khởi tạo nhóm theo tài khoản đích, lệnh mới có labnss_team và tạo được tệp. Dữ liệu của lab không có default ACL; `umask 077` làm tệp được tạo với quyền riêng của owner, còn bit setgid của thư mục làm nhóm sở hữu của tệp theo nhóm thư mục.

Bạn cần chứng minh hai kết quả riêng:

1. Tra cứu tài khoản đã trả nhóm mới trước khi shell cũ thay đổi.
2. Một tiến trình mới mang nhóm phù hợp đã ghi được theo quyền thư mục.

Không kết luận “SSSD đã được sửa” từ lab này: toàn bộ dữ liệu được thay trong cơ sở dữ liệu cục bộ. Với người dùng miền, cache và nhóm từ provider là thêm một lớp cần xem xét trước khi tạo phiên mới.

### 9.7. Ghi kết quả và kết thúc lab

Ghi lại:

```text
UID labnss_user: số thực tế
GID labnss_team: số thực tế
Trước thay nhóm: getent thành công, phiên thiếu GID dự án, ghi thất bại
Sau thay nhóm: id theo tên có GID dự án, id của phiên cũ chưa có, ghi vẫn thất bại
Tiến trình mới: mang GID dự án, tạo after.txt thành công
```

Thoát các shell thử nghiệm còn mở. Dữ liệu được giữ để bạn đối chiếu; bài không chạy xóa đệ quy hoặc thay thành viên nhóm của tài khoản thật. Việc thu hồi thành viên nhóm sau này cũng không tự loại GID khỏi những tiến trình đã mang nó.

## 10. Năm tình huống phân tích trên máy tích hợp SSSD

Đây là **năm ca giả lập độc lập**, không phải kết quả của lab cục bộ. Không cộng dồn trạng thái giữa các ca. Mọi số UID/GID chỉ có giá trị trong ca đã nêu.

### Ca A — Không thấy trong danh sách nhưng tìm riêng được

Dữ kiện:

- `getent passwd` không liệt kê linh@corp.example.test.
- `getent passwd 'linh@corp.example.test'` trả UID 210100, GID chính 210001, mã thoát 0.
- `id 'linh@corp.example.test'` trả UID 210100 và các nhóm dự kiến.
- Quản trị viên xác nhận cấu hình không bật liệt kê toàn bộ người dùng miền.

Kết luận được hỗ trợ: tra khóa cụ thể thành công; không có bằng chứng lỗi danh tính chỉ từ việc người dùng vắng trong danh sách liệt kê. Chưa có dữ kiện để nói người dùng đã đăng nhập được, máy chủ danh tính vừa được hỏi hoặc người đó ghi được một tệp.

Bước tiếp theo phải dựa vào triệu chứng thật: nếu cần đăng nhập, kiểm tra dịch vụ/PAM; nếu cần ghi tệp, quan sát phiên và quyền tài nguyên.

### Ca B — SSSD trả được nhưng đường NSS tổng hợp dừng trước đó

Dữ kiện:

- Tên đầy đủ được dùng thống nhất.
- `getent -s sss passwd 'linh@corp.example.test'` trả đúng UID 210100.
- `getent -s files passwd 'linh@corp.example.test'` không tìm thấy.
- `getent passwd 'linh@corp.example.test'` không trả bản ghi, mã thoát 2.
- Dòng passwd của cấu hình giả lập là:

```text
passwd: files [NOTFOUND=return] sss
```

Điều kiện sau `files` yêu cầu dừng khi nguồn này không tìm được. Nó giải thích vì sao truy vấn tổng hợp chưa đến `sss`, trong khi chọn riêng `sss` lại thành công.

Kết luận được hỗ trợ: cần điều tra chính sách định tuyến NSS của ca này. Chưa có lý do thay quyền home, reset mật khẩu hoặc xóa cache SSSD. Một thay đổi cấu hình thật phải được quản trị viên đánh giá với toàn bộ tệp và các nguồn đang dùng; không thay bằng ví dụ tối giản chỉ vì trông ngắn hơn.

### Ca C — Nhóm tra cứu mới, phiên cũ thiếu nhóm

Dữ kiện:

- Bản ghi tài khoản có UID 210100, GID chính 210001.
- `id 'linh@corp.example.test'` có các GID 210001 và 210500.
- Trong chính phiên của linh, `id -u` là 210100 nhưng `id -G` chỉ có 210001.
- Thư mục `/srv/project-case-c` thuộc UID 0, GID 210500, mode 2770.
- Các thư mục cha cho phép đi qua; không có ACL hay hạn chế khác trong ca.
- Tạo tệp từ phiên cũ bị từ chối.

Kết luận được hỗ trợ: kết quả tra cứu đã có nhóm cần thiết nhưng tiến trình thử chưa mang GID 210500. Dữ kiện phù hợp với một phiên được tạo trước thay đổi nhóm.

Bước tiếp theo: tạo phiên mới qua cơ chế đăng nhập phù hợp, xác minh `id -G` trong phiên ấy, rồi thử lại đúng thao tác. Nếu là dịch vụ lâu dài, kiểm tra nhóm của tiến trình dịch vụ và kế hoạch tạo lại tiến trình. Xóa cache lúc này không tự sửa nhóm của phiên cũ.

### Ca D — Tra cứu đúng và từ chối truy cập cũng đúng

Dữ kiện:

- NSS trả UID 210100, nhóm 210001 và 210500.
- Phiên thử cũng mang đúng các số này.
- Tệp `/srv/reports-case-d/report.txt` thuộc UID 0, GID 210700, mode 0640.
- Thư mục cha đều cho phép đi qua; không có ACL hoặc cơ chế hạn chế khác.
- Phiên không có GID 210700 và không có đặc quyền bỏ qua DAC.
- Root đọc được tệp; người dùng 210100 không đọc được.

Kết luận được hỗ trợ: chưa có dấu hiệu lỗi SSSD. Theo dữ kiện, người dùng không thuộc owner và không thuộc nhóm được cấp quyền đọc, còn others không có quyền.

Bước tiếp theo: làm rõ ai cần được đọc và cấp quyền theo thiết kế được duyệt, chẳng hạn nhóm hoặc ACL phù hợp. Không chạy ứng dụng bằng root chỉ vì phép thử của root thành công.

### Ca E — Cache thành công khi domain offline

Dữ kiện:

- `getent passwd 'linh@corp.example.test'` trả một bản ghi từng được lưu.
- `sssctl domain-status` báo domain offline ở thời điểm kiểm tra.
- Một lần SSH bị từ chối, nhưng chưa có log đủ chi tiết về pha thất bại.
- Chưa biết tài khoản có dữ liệu xác thực offline phù hợp hoặc access policy nào áp dụng.

Kết luận được hỗ trợ: hệ thống vẫn có thể trả dữ liệu danh tính dù backend đang offline. Chưa đủ dữ kiện kết luận mật khẩu sai, tài khoản bị xóa hoặc quyền tệp gây lỗi SSH.

Bước tiếp theo: nối thời điểm SSH với log dịch vụ/PAM và SSSD; kiểm tra nguyên nhân offline theo provider, đồng thời giữ dữ liệu cần cho hoạt động offline. Không xóa toàn bộ cache để “thử lại từ đầu” khi chưa đánh giá ảnh hưởng.

## 11. Bảng định hướng từ triệu chứng đến bằng chứng

| Triệu chứng | Điều đã biết | Bằng chứng cần lấy tiếp |
| --- | --- | --- |
| `getent passwd` không liệt kê người dùng miền | Phép liệt kê không hiện người đó | Tra đúng khóa bằng `getent passwd <ten>` |
| `getent passwd <ten>` trả mã 2 | Đường tra cứu hiện tại không trả khóa đó | Tên chuẩn, nguồn files/sss, NSS, trạng thái miền và log cùng thời điểm |
| `getent` có người dùng nhưng `id <ten>` thiếu nhóm dự kiến | Lookup người dùng và nhóm chưa cho cùng kỳ vọng | Initgroups, cấu hình group/initgroups, provider, cache nhóm và thành viên tại nguồn |
| `id <ten>` có nhóm nhưng `id` trong phiên thiếu | Dữ liệu tra cứu khác credential phiên, nếu cùng UID | Thời điểm tạo phiên, danh tính tiến trình thật, phiên mới có nhóm nào |
| `ls -l` hiện số thay vì tên owner | Việc hiển thị tên chưa giải được số đó | `ls -ln`, lookup theo số, UID/GID của tiến trình; chưa kết luận quyền đã đổi |
| Chương trình báo `unknown user` trước khi chạy | Không chuyển được tên cần dùng thành danh tính trong ngữ cảnh ấy | NSS và tên tài khoản trong chính container/chroot/máy đó |
| SSH từ chối sau khi tra tài khoản thành công | Tra danh tính qua đường đã thử hoạt động | Log SSH/PAM, pha xác thực/pha account, trạng thái tài khoản và chính sách |
| sudo không cấp quyền chạy | Không có quyền thực thi yêu cầu theo chính sách đã áp dụng | Quy tắc sudo, RunAs, chương trình, đối số |
| Đúng UID/GID nhưng mở tệp bị từ chối | Danh tính chưa đủ để giải thích toàn bộ truy cập | Đường dẫn cha, mode/ACL, thao tác cụ thể, mount và cơ chế hạn chế |

Một thông báo chung `Permission denied` cần được gắn với thành phần phát ra nó. Nếu PAM từ chối tạo phiên, chưa có tiến trình ứng dụng với danh tính đích để kiểm tra mode tệp. Nếu shell không mở được vế chuyển hướng, chương trình sau sudo có thể chưa được chạy. Ghi đủ dòng lệnh và thông báo lỗi giúp phân biệt những trường hợp này.

## 12. Những thay đổi thường che mất nguyên nhân

**Tạo tài khoản local cùng tên để hết báo unknown user.** Điều này có thể làm tra cứu tên thành công bằng UID khác tài khoản miền. Kết quả trông quen mắt nhưng quyền sở hữu tệp và chính sách nhận diện đã thay đổi.

**Dùng chmod rộng hoặc chown đệ quy trước khi so UID/GID.** Nếu vấn đề là NSS hoặc nhầm tài khoản, thay quyền không sửa đường tra cứu. Nếu UID mapping đang không thống nhất, đổi quyền sở hữu hàng loạt có thể tác động vượt xa tệp đang kiểm tra.

**Đồng nhất mọi cache.** SSSD có dữ liệu danh tính, có thể có dữ liệu phục vụ xác thực offline; ứng dụng có thể giữ cache riêng; danh sách nhóm của tiến trình lại là một loại trạng thái khác. Hết hạn một bản ghi SSSD không thay tất cả những trạng thái đó.

**Restart dịch vụ liên tục mà không ghi thời điểm tái hiện.** Trạng thái có thể tạm thay đổi nhưng thiếu bằng chứng xác định yêu cầu dừng ở đâu. Một tiến trình đang hoạt động cũng có thể bị gián đoạn trong khi nguồn danh tính vẫn chưa sẵn sàng.

**Dùng phép thử của root thay cho người dùng gặp lỗi.** Root có thể có khả năng vượt qua một số kiểm tra mà người dùng không có. Phải đối chiếu đúng danh tính và ngữ cảnh, đồng thời nhớ rằng root cũng không bỏ qua mọi hạn chế trên mọi hệ thống tệp.

**Cho rằng getent thành công nghĩa là hệ thống đã đồng bộ hoàn toàn.** Một lần trả lời có thể đến từ cache hoặc một nguồn khác với nguồn mong đợi. Kết luận chỉ nên rộng bằng bằng chứng vừa lấy.

## 13. Mẫu ghi nhận sự cố

Một báo cáo có ích nên gồm dữ kiện thay vì chỉ ghi “SSSD lỗi”:

```text
Máy và môi trường: Ubuntu, phiên bản SSSD/công cụ nếu đã biết
Thời điểm tái hiện: có múi giờ
Tên tài khoản được hỏi: dạng đầy đủ đã xác nhận
Nguồn mong đợi: local hay SSSD, domain nào
getent passwd theo tên: mã thoát, UID/GID trả về hoặc không có
getent theo UID: tên/UID có khớp không
getent -s files và -s sss: kết quả đối chiếu
id theo tên tài khoản: UID/GID và nhóm liên quan
id của phiên gặp lỗi: UID/GID và nhóm số thực tế
Trạng thái domain: online/offline/chưa thu thập
Tài nguyên và thao tác: đường dẫn, đọc/ghi/tạo/xóa, mã lỗi
Quyền tài nguyên: owner/group số, mode, ACL nếu có
Log liên quan: đoạn nhỏ cùng thời điểm, đã loại dữ liệu nhạy cảm
Kết luận được hỗ trợ: tầng nào đang thất bại
Điều chưa biết: thông tin nào còn cần xác minh
```

Nếu đầu ra cần chia sẻ ra ngoài nhóm quản trị, loại bỏ mật khẩu, token, khóa và chi tiết tổ chức không cần thiết. Giữ lại tính nhất quán của tên thay thế và UID/GID trong cùng một ca để người đọc vẫn kiểm tra được lập luận.

## 14. Bài tập tự kiểm tra

Hãy trả lời trước khi đọc phần gợi ý. Các câu độc lập, không yêu cầu sửa cấu hình máy.

### Bài 1 — Không tìm thấy có nghĩa tài khoản không tồn tại?

`getent passwd 'mai@corp.example.test'` không in bản ghi và trả mã 2. Một người đề nghị tạo ngay tài khoản local `mai`.

Bạn có thể kết luận gì từ mã 2? Cần kiểm tra tối thiểu những gì trước khi quyết định nguồn danh tính có vấn đề?

### Bài 2 — Trường thành viên của nhóm rỗng

`getent group 'design@corp.example.test'` trả GID 220500 nhưng trường thành viên rỗng. Trong khi đó, `id 'mai@corp.example.test'` có GID 220500.

Có mâu thuẫn bắt buộc không? Phép quan sát nào trả lời trực tiếp hơn câu hỏi “tài khoản này được tra ra những nhóm nào”?

### Bài 3 — Chỉ khác ở phiên cũ

Tra theo tên cho UID 220100 và nhóm 220001, 220500. Trong phiên của người dùng, `id -u` là 220100 nhưng `id -G` chỉ có 220001. Thư mục cần truy cập có nhóm 220500 và mode 2770.

Nêu giả thuyết mạnh nhất và phép thử xác nhận. Vì sao một lệnh hết hạn cache chưa đủ?

### Bài 4 — Hiển thị số thay vì tên

Một tệp có owner UID 220100. Sau sự cố tra cứu tên, `ls -l` hiện số 220100 thay cho tên người dùng. Phiên đang chạy vẫn có UID 220100 và đọc được tệp mode 0600 do mình sở hữu.

Điều này có thể xảy ra không? Việc hiển thị số có tự làm mất quyền owner không?

### Bài 5 — Nhầm tài khoản local với tài khoản miền

`getent -s files passwd mai` trả UID 1005. `getent -s sss passwd 'mai@corp.example.test'` trả UID 220100. Tệp cần dùng thuộc UID 220100 nhưng một chương trình được chạy bằng tài khoản local mai.

Vì sao giống phần tên chưa đủ? Bạn cần đối chiếu điều gì trước khi sửa quyền sở hữu tệp?

### Bài 6 — Tệp cho everyone đọc nhưng vẫn bị từ chối

Tệp `/srv/private-case/data.txt` có mode 0644. Thư mục `/srv/private-case` có mode 0750, owner root, nhóm GID 230500. Phiên thử không có GID 230500; các dữ kiện khác không gây hạn chế.

Đâu là quyền còn thiếu? Công cụ nào giúp nhìn cả đường đi thay vì chỉ tệp cuối?

### Bài 7 — NSS thành công nhưng đăng nhập thất bại

`getent` và `id <ten>` đều trả đúng thông tin. Kiểm tra pha account của PAM cho một dịch vụ cũng thành công, nhưng kết nối SSH vẫn bị từ chối.

Có được kết luận mật khẩu đã được xác thực thành công không? Nêu nhóm bằng chứng cần tiếp tục xem.

## 15. Gợi ý đối chiếu

**Bài 1.** Mã 2 nói khóa không được đường tra cứu hiện tại trả về, chưa chứng minh không có tại nguồn. Xác nhận tên chuẩn và domain, so nguồn files/sss, đọc đường NSS, trạng thái SSSD/domain và log của một lần tái hiện. Tạo local có thể tạo UID khác và che lỗi gốc.

**Bài 2.** Không bắt buộc mâu thuẫn. Trường thành viên nhóm không thể hiện mọi trường hợp nhóm chính, cấu hình bỏ qua danh sách thành viên hoặc cách mở rộng nhóm của provider. Dùng `id <ten>` và `getent initgroups <ten>` để quan sát nhóm của tài khoản, rồi xem nhóm số trong phiên nếu đang điều tra quyền thực thi.

**Bài 3.** Phiên có thể được tạo trước thay đổi nhóm. Vì UID đã khớp, khác biệt không đơn thuần là đang so hai tài khoản. Tạo phiên mới phù hợp, kiểm tra GID 220500 trong `id -G` và thử lại thao tác. Hết hạn cache không thay nhóm mà nhân đã gắn cho tiến trình cũ.

**Bài 4.** Có thể xảy ra. Ánh xạ UID sang tên phục vụ hiển thị và tra cứu; quyền owner của tệp dùng UID số. Phiên và tệp vẫn cùng UID nên thiếu tên hiển thị không tự làm mất quyền trong dữ kiện đã cho. Các cơ chế khác nếu có vẫn cần xem riêng.

**Bài 5.** Hai bản ghi có UID khác nhau nên là hai danh tính khác trong kiểm tra quyền số. Đối chiếu tên chuẩn, nguồn NSS, UID/GID của tệp và UID/GID thực tế của chương trình. Đừng đổi ownership của tệp miền sang UID local chỉ để khớp cách gọi tên nhầm.

**Bài 6.** Phiên thiếu quyền tìm kiếm `x` trên thư mục cha private-case. Quyền đọc ở tệp cuối không giúp đi qua thư mục bị chặn. Dùng `namei -l`, quyền thư mục cha và các ID số để kiểm tra đường đi; không cần thay mode tệp cuối trong ca này.

**Bài 7.** Chưa được. Tra cứu danh tính và pha account không chứng minh pha xác thực mật khẩu/khóa của SSH đã thành công. Tiếp tục nối log sshd/PAM và SSSD theo thời điểm, kiểm tra phương thức xác thực, cấu hình dịch vụ và điều kiện phiên liên quan. Không chuyển ứng dụng sang root hoặc thay quyền tệp không liên quan.

## 16. Tiêu chí hoàn thành

Bạn đạt mục tiêu bài khi trình bày được một chuỗi bằng chứng nhất quán:

- Khóa tài khoản, nguồn mong đợi và UID/GID trả về đã được xác định.
- Bạn dùng truy vấn theo khóa để kết luận về một tài khoản, không dựa riêng vào liệt kê toàn bộ hoặc `/etc/passwd`.
- Bạn phân biệt được `id <ten>` với `id` của phiên gặp lỗi, và kiểm tra cùng UID trước khi giải thích khác biệt nhóm.
- Bạn biết kết quả từ SSSD có thể đến từ cache và biết giới hạn của phép so nguồn `getent -s sss`.
- Bạn chỉ chuyển sang điều tra xác thực, access policy hoặc quyền tài nguyên khi đã nêu rõ bằng chứng của từng tầng.
- Bạn giải thích được cả một trường hợp từ chối hợp lệ do quyền tệp và một trường hợp lỗi tra cứu trước khi chương trình có danh tính đích.

Để tra đúng phiên bản đang vận hành, dùng `man getent`, `man id`, `man nsswitch.conf`, `man sssd.conf`, `man sss_cache` và phần trợ giúp của từng lệnh `sssctl`. Bắt đầu bằng một câu hỏi cụ thể, thay một yếu tố mỗi lần và giữ lại kết quả đủ để kiểm tra lập luận.
