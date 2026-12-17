# Đọc syslog, auth.log và nhật ký riêng trong /var/log

Khi một dịch vụ trên Ubuntu gặp lỗi, việc đầu tiên là chọn đúng nhật ký, đọc đúng khoảng thời gian và phân biệt điều log thực sự ghi nhận với điều còn phải kiểm tra. Bài này tập trung vào các tệp trong `/var/log`, dùng một ca đăng nhập SSH để minh họa cách ghép thông tin từ nhiều nguồn.

## Mục tiêu và phạm vi thực hành

Sau bài học, bạn có thể:

- Chọn giữa `syslog`, `auth.log` và log riêng của ứng dụng.
- Đọc dấu thời gian, tên máy, tên tiến trình, PID và nội dung sự kiện.
- Tìm một chuỗi, xem các dòng xung quanh, theo dõi log đang ghi và đọc bản đã xoay vòng.
- Viết kết luận có bằng chứng mà không để lộ thông tin nhạy cảm.

Thực hành trên máy Ubuntu của bạn hoặc máy chủ bạn được phép quản trị. Các lệnh bên dưới dùng để quan sát, không yêu cầu thay cấu hình hay khởi động lại dịch vụ. Chỉ dùng `sudo` khi tài khoản được cấp quyền đọc log; không đổi quyền tệp sang công khai để vượt lỗi truy cập. Bản thân thao tác `sudo` có thể tạo thêm sự kiện xác thực mới.

Các đường dẫn trong bài là vị trí thường gặp, không phải danh sách bắt buộc trên mọi bản Ubuntu LTS. Máy tối giản, container và các image đám mây có thể chỉ dùng journal hoặc gửi log sang nơi khác. Trước khi chạy lệnh đọc một tệp, kiểm tra tệp đó có tồn tại.

## 1. Chọn đúng nguồn trước khi tìm kiếm

Ubuntu có thể lưu nhật ký hệ thống trong journal và có các tệp văn bản trong `/var/log`. Một số ứng dụng tự ghi vào thư mục riêng. Journal là dữ liệu có cấu trúc, thường ở dạng nhị phân; không dùng `cat` hay `grep` trực tiếp lên tệp `.journal`. Tài liệu Ubuntu trình bày cả journal, rsyslog và các log riêng của ứng dụng. [Ubuntu: System logging](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging/).

| Nguồn thường gặp | Câu hỏi phù hợp | Giới hạn cần nhớ |
|---|---|---|
| `/var/log/syslog` | Có thay đổi trạng thái dịch vụ, lỗi daemon hoặc sự kiện hệ thống gần lúc lỗi không? | Không mặc định chứa mọi thông điệp của máy |
| `/var/log/auth.log` | SSH, `sudo`, PAM hoặc phiên đăng nhập đã ghi nhận gì? | Phụ thuộc cơ chế ghi log, mức log và quy tắc định tuyến |
| `/var/log/kern.log` nếu có | Có thông điệp liên quan nhân, trình điều khiển hoặc thiết bị không? | Có thể có cùng sự kiện trong journal |
| `/var/log/apt/history.log`, `/var/log/apt/term.log` | Giao dịch APT hoặc đầu ra cài đặt có liên quan đến thời điểm sự cố không? | Không đại diện cho mọi cách cài phần mềm |
| `/var/log/dpkg.log` | Gói Debian đã đổi trạng thái hoặc phiên bản vào lúc nào? | Không phải log chạy của ứng dụng |
| Thư mục như `/var/log/nginx/`, `/var/log/apache2/` | Yêu cầu web và lỗi xử lý phía máy chủ có gì bất thường? | Tên tệp, định dạng và vị trí có thể được cấu hình lại |
| `/var/log/journal/` nếu có | Cần tra cứu journal lưu bền vững | Đọc bằng `journalctl`, không coi là thư mục log văn bản |

Không phải mọi tệp trong `/var/log` đều là văn bản. Chẳng hạn, các bản ghi đăng nhập dạng `wtmp` hoặc `btmp` cần công cụ chuyên dụng, không phải quy trình tìm chuỗi áp dụng cho `auth.log`. Khi chưa rõ định dạng, có thể kiểm tra bằng `file` trước.

### Vì sao syslog và auth.log có thể khác nhau?

Một mô hình khái niệm là:

```text
Ứng dụng / dịch vụ / nhân
        |
        +--> cơ chế thu thập log --> journal
        |
        +--> rsyslog, nếu được cấu hình --> các tệp văn bản theo quy tắc
        |
        +--> tệp log riêng của ứng dụng
```

Sơ đồ không quy định thứ tự truyền bắt buộc giữa journal và rsyslog. Đường đi thực tế phụ thuộc image, gói đã cài và cấu hình.

Ví dụ minh họa hai quy tắc rsyslog, chỉ để đọc hiểu, không phải yêu cầu thêm chúng vào máy:

```text
auth,authpriv.*             /var/log/auth.log
*.*;auth,authpriv.none      /var/log/syslog
```

Trong cú pháp này, `auth` và `authpriv` là nhóm nguồn thông điệp, gọi là *facility*. Dấu `*` sau dấu chấm chọn mọi mức ưu tiên; `none` loại facility tương ứng khỏi quy tắc đó. Với hai dòng trên, việc không thấy thông điệp xác thực trong `syslog` là điều có thể dự kiến. Không suy rằng `auth.log` chỉ chứa lỗi, vì tên tệp không biểu thị mức nghiêm trọng. Xem giải thích selector trong [rsyslog: Filter Conditions](https://docs.rsyslog.com/doc/configuration/filters.html).

Nếu cần xác minh định tuyến, đọc cấu hình thực tế bằng công cụ được cấp quyền, ví dụ:

```bash
sudo less /etc/rsyslog.conf
sudo ls -l /etc/rsyslog.d/
```

Chỉ mở các tệp cấu hình liên quan đã thấy trong danh sách; không sửa hay tải toàn bộ cấu hình lên nơi chia sẻ. Một dòng quy tắc riêng lẻ chưa mô tả toàn bộ pipeline nếu còn include, bộ lọc hoặc hành động khác.

## 2. Kiểm tra máy và tệp hiện có

Một lượt kiểm tra ban đầu:

```bash
date --iso-8601=seconds
timedatectl status
ls -ld /var/log
sudo ls -l /var/log/syslog* /var/log/auth.log*
systemctl status rsyslog.service --no-pager
```

Đọc kết quả theo mục đích:

- `date` và `timedatectl` giúp ghi lại thời gian, múi giờ và trạng thái đồng bộ của máy đang xem. Chúng không tự chứng minh đồng hồ đã đúng trong quá khứ.
- `ls -l` cho biết tệp đang có, quyền đọc, kích thước và thời điểm sửa đổi. Thời điểm sửa đổi của tệp không thay thế dấu thời gian từng sự kiện.
- Mẫu `syslog*` hoặc `auth.log*` có thể khớp cả tệp đang ghi lẫn tệp cũ. Nếu một nhóm không tồn tại, `ls` có thể báo lỗi cho nhóm đó.
- `rsyslog.service` không tồn tại hoặc không chạy chưa đủ để kết luận hệ thống không có log. Máy có thể dùng journal hay giải pháp thu thập khác.

Với tệp đã xác nhận tồn tại:

```bash
sudo stat /var/log/auth.log
sudo file /var/log/auth.log
```

Không tự tạo `auth.log` rỗng chỉ vì chưa thấy tệp. Tạo tệp không làm dịch vụ bắt đầu ghi vào đó.

## 3. Đọc cấu trúc một dòng log

Dòng minh họa, không lấy từ một hệ thống thật:

```text
2026-04-15T09:17:24+07:00 lab-ubuntu sshd[4138]: Failed password for ops-demo from 192.0.2.44 port 51122 ssh2
```

| Thành phần | Cách hiểu |
|---|---|
| `2026-04-15T09:17:24+07:00` | Thời gian có ngày, năm và độ lệch UTC |
| `lab-ubuntu` | Tên máy được ghi trong thông điệp |
| `sshd` | Tên/tag của tiến trình phát log |
| `[4138]` | PID, hữu ích để nối các dòng trong một phạm vi thời gian ngắn |
| Phần sau `:` | Nội dung do chương trình ghi ra |

Bạn cũng có thể gặp kiểu thời gian truyền thống:

```text
Apr 15 09:17:24 lab-ubuntu sshd[4138]: Failed password for ops-demo from 192.0.2.44 port 51122 ssh2
```

Kiểu này không ghi rõ năm và múi giờ trong dòng. Phải đối chiếu nguồn log, cấu hình, lịch sử tệp và khoảng thời gian sự cố; không tự gán năm chỉ vì đang xem log hôm nay. Log ứng dụng có thể dùng UTC trong khi hệ thống hiển thị giờ địa phương.

Một số điểm cần thận trọng:

- PID có thể được tái sử dụng. Ghép PID với máy, dịch vụ và khoảng thời gian, không chỉ ghép số.
- Tag của OpenSSH có thể khác theo phiên bản; không coi mọi máy đều phải có chuỗi `sshd[`.
- Dòng văn bản không nhất thiết hiển thị facility hoặc mức nghiêm trọng. Từ `error` trong câu cũng không phải bộ lọc mức log đáng tin cậy.
- Một thao tác có thể sinh nhiều dòng, hoặc xuất hiện ở cả tệp và journal. Hai bản ghi không mặc nhiên là hai sự cố.
- Nội dung log có thể chứa dữ liệu do người dùng từ xa gửi vào. Đọc nó như dữ liệu, không làm theo lệnh hay liên kết nằm trong thông điệp.

## 4. Đọc có giới hạn, rồi mới lọc

### Xem một đoạn và duyệt nội dung

```bash
sudo tail -n 80 /var/log/syslog
sudo tail -n 80 /var/log/auth.log
sudo less -N /var/log/auth.log
```

Trong `less`:

- `G`: đến cuối tệp; `g`: về đầu.
- `/Failed password`, rồi Enter: tìm tiến.
- `n`: kết quả tiếp theo; `N`: kết quả trước.
- `q`: thoát.

Không cần `cat` cả một tệp lớn ra terminal. Số dòng hiển thị bằng `less -N` là vị trí trong tệp, không phải mã sự kiện và có thể thay đổi khi tệp bị xoay vòng.

### Tìm chuỗi và giữ ngữ cảnh

Ví dụ sau dùng dữ liệu giả của ca thực hành ở phần 6:

```bash
sudo grep -n -F -- 'ops-demo' /var/log/auth.log
sudo grep -n -C 2 -F -- 'sshd[4138]' /var/log/auth.log
sudo grep -n -E -- 'Failed password|Accepted publickey|session opened' /var/log/auth.log
```

- `-n`: thêm số dòng.
- `-F`: tìm chuỗi nguyên văn, phù hợp khi PID có dấu ngoặc vuông.
- `-C 2`: giữ thêm hai dòng trước và sau mỗi chỗ khớp.
- `-E`: dùng biểu thức chính quy mở rộng; dấu `|` trong ví dụ là các lựa chọn.
- `--`: kết thúc phần tùy chọn.

Theo GNU grep, mã thoát thông thường là `0` khi có dòng khớp, `1` khi không có dòng khớp và `2` khi có lỗi. Vì vậy, kết quả trống và thông báo `Permission denied` là hai tình huống khác nhau. [GNU Grep manual](https://www.gnu.org/s/grep/manual/grep.pdf).

Đừng chỉ lọc `error` hoặc `fail`: bạn có thể bỏ mất dòng thành công, mở phiên hoặc thay đổi dịch vụ giúp giải thích toàn bộ diễn biến.

### Theo dõi những dòng mới

```bash
sudo tail -n 30 -F /var/log/auth.log
```

Dừng bằng `Ctrl+C`. `-F` tương đương theo dõi theo tên tệp và thử mở lại, hữu ích khi log được đổi tên rồi tạo tệp mới. `tail -f` mặc định theo dõi mô tả tệp nên có thể tiếp tục bám tệp cũ sau khi đổi tên. Không coi `-F` là bảo đảm thu thập đầy đủ mọi sự kiện trong mọi kiểu rotation. [GNU Coreutils: tail](https://www.gnu.org/s/coreutils/manual/coreutils.pdf#page=44).

Chỉ tái hiện thao tác trong phạm vi được phép. Không cố đăng nhập sai nhiều lần trên máy sản xuất để “tạo đủ log”, vì có thể gây khóa tài khoản hoặc cảnh báo.

## 5. Đừng bỏ quên log đã xoay vòng

Một bộ tệp có thể trông như sau:

```text
auth.log
auth.log.1
auth.log.2.gz
auth.log.3.gz
```

Đây chỉ là một cách đặt tên. Chính sách thực tế có thể dùng hậu tố ngày, giữ số lượng khác hoặc nén ở thời điểm khác. `auth.log.1` không mặc nhiên là “log hôm qua”. Tùy chọn `delaycompress` của logrotate có thể trì hoãn nén bản cũ đến chu kỳ tiếp theo. [Ubuntu manpage: logrotate(8)](https://manpages.ubuntu.com/manpages/noble/man8/logrotate.8.html).

Sau khi kiểm tra tên tệp, chọn lệnh tương ứng. Các ví dụ giả định những tệp được nêu đều tồn tại:

```bash
sudo grep -n -F -- 'sshd[4138]' /var/log/auth.log /var/log/auth.log.1
sudo zgrep -n -F -- 'sshd[4138]' /var/log/auth.log.2.gz
```

`zgrep` tìm trong dữ liệu nén mà không cần thay thế tệp nguồn bằng một bản giải nén. Chức năng này được mô tả trong [manual zgrep của gói gzip](https://manpages.debian.org/unstable/gzip/zgrep.1.en.html).

Khi đọc nhiều tệp:

1. Ghi lại tên tệp đi kèm kết quả để biết bằng chứng đến từ đâu.
2. Dựa vào dấu thời gian sự kiện để dựng trình tự; thứ tự liệt kê tên tệp không bảo đảm là thứ tự thời gian.
3. Kiểm tra cả ngày và năm nếu tìm PID hoặc tên tài khoản có thể xuất hiện nhiều lần.
4. Không cộng số dòng khớp thành số lần đăng nhập nếu chưa xác định một lần thử sinh bao nhiêu dòng.

Không chạy xoay vòng cưỡng bức, xóa, làm rỗng hoặc sửa log để thực hành đọc. Các thao tác đó có thể làm mất bằng chứng đang cần chẩn đoán.

## 6. Ví dụ xuyên suốt: một lần SSH thất bại, sau đó thành công

### Đề bài và dữ kiện

Bạn được giao kiểm tra máy Ubuntu thực hành `lab-ubuntu`. Người vận hành cho biết tài khoản `ops-demo` không đăng nhập được lúc khoảng 09:17, nhưng vào được lúc 09:18 ngày 15/04/2026, múi giờ UTC+07:00. Máy này có rsyslog ghi `syslog` và `auth.log`; hai tệp đều bao phủ khoảng cần xem.

Hãy xác định:

- Máy chủ đã ghi nhận kết quả xác thực nào?
- Có bằng chứng dịch vụ SSH dừng hẳn trong khoảng đó không?
- Kết luận nào còn thiếu dữ kiện?

Toàn bộ đoạn dưới là dữ liệu học tập tự tạo. `192.0.2.44` là địa chỉ ví dụ, không phải mục tiêu kết nối. Tên máy, tài khoản và PID đều giả; dấu vân tay khóa được thay bằng `[DA_AN]`.

Trích `/var/log/syslog`:

```text
2026-04-15T09:16:59+07:00 lab-ubuntu systemd[1]: Reloading ssh.service - OpenBSD Secure Shell server...
2026-04-15T09:16:59+07:00 lab-ubuntu systemd[1]: Reloaded ssh.service - OpenBSD Secure Shell server.
```

Trích `/var/log/auth.log`:

```text
2026-04-15T09:17:24+07:00 lab-ubuntu sshd[4138]: Failed password for ops-demo from 192.0.2.44 port 51122 ssh2
2026-04-15T09:17:25+07:00 lab-ubuntu sshd[4138]: Connection closed by authenticating user ops-demo 192.0.2.44 port 51122 [preauth]
2026-04-15T09:18:10+07:00 lab-ubuntu sshd[4172]: Accepted publickey for ops-demo from 192.0.2.44 port 51180 ssh2: ED25519 SHA256:[DA_AN]
2026-04-15T09:18:10+07:00 lab-ubuntu sshd[4172]: pam_unix(sshd:session): session opened for user ops-demo(uid=1001) by (uid=0)
```

### Bước 1: tìm đúng tài khoản và khoảng thời gian

Trên máy được phép kiểm tra, thay tên tài khoản và thời điểm bằng dữ kiện thật:

```bash
sudo grep -n -F -- 'ops-demo' /var/log/auth.log
sudo grep -n -F -- '2026-04-15T09:17:' /var/log/auth.log
sudo grep -n -F -- '2026-04-15T09:18:' /var/log/auth.log
```

Hai lệnh thời gian chỉ phù hợp với định dạng ISO của dữ kiện này, không phải bộ phân tích thời gian tổng quát. Nếu tệp dùng `Apr 15`, có độ chính xác khác, hoặc ghi UTC thì phải đổi cách tìm sau khi đọc vài dòng mẫu.

Trong đoạn trích, cùng tài khoản xuất hiện ở cả lần thất bại và lần thành công, nhưng ở hai PID khác nhau.

### Bước 2: nối các dòng của từng kết nối

```bash
sudo grep -n -C 2 -F -- 'sshd[4138]' /var/log/auth.log
sudo grep -n -C 2 -F -- 'sshd[4172]' /var/log/auth.log
```

Với PID `4138`, máy ghi nhận xác thực bằng mật khẩu thất bại, rồi kết nối đóng khi chưa xác thực xong. Với PID `4172`, máy chấp nhận khóa công khai và sau đó ghi mở phiên PAM. Không gộp hai PID thành một phiên chỉ vì có cùng tên tài khoản.

Dòng `by (uid=0)` mô tả ngữ cảnh tiến trình mở phiên; nó không biến `ops-demo` thành tài khoản root.

### Bước 3: đối chiếu trạng thái dịch vụ

```bash
sudo grep -n -F -- 'ssh.service' /var/log/syslog
```

Hai dòng đã cho ghi nhận một lần reload hoàn thành lúc 09:16:59. Reload không đồng nghĩa với stop hoặc restart. Quan hệ “reload trước, đăng nhập thất bại sau” chưa chứng minh reload là nguyên nhân.

Để đối chiếu journal trong chính cửa sổ này:

```bash
sudo journalctl -u ssh.service --since '2026-04-15 02:16:00 UTC' --until '2026-04-15 02:20:00 UTC' --utc -o short-iso --no-pager
```

09:16–09:20 ở UTC+07:00 tương ứng 02:16–02:20 UTC. Đổi múi giờ rõ ràng tránh so hai mốc lệch nhau bảy giờ. `-u` giới hạn theo unit, `--since` và `--until` giới hạn thời gian; `--utc` chọn cách hiển thị. Xem [Ubuntu manpage: journalctl(1)](https://manpages.ubuntu.com/manpages/noble/man1/journalctl.1.html). Ubuntu cũng dùng `ssh.service` trong hướng dẫn theo dõi OpenSSH. [Ubuntu: OpenSSH server](https://ubuntu.com/server/docs/service-openssh/).

Đây là nguồn đối chiếu nếu journal còn giữ dữ liệu. Không có kết quả journal không làm mất giá trị của các dòng văn bản đã tìm thấy, cũng không tự chứng minh chưa từng có sự kiện.

### Phần tự đối chiếu

Một kết luận phù hợp với **chính dữ kiện đã cho**:

> Trong khoảng 09:16–09:20 ngày 15/04/2026, UTC+07:00, đoạn log được cung cấp ghi một lần xác thực SSH bằng mật khẩu thất bại cho tài khoản ops-demo lúc 09:17:24. Kết nối đó đóng trước khi xác thực xong. Lúc 09:18:10, một kết nối khác được chấp nhận bằng khóa công khai và có bản ghi mở phiên. Syslog ghi reload SSH hoàn tất trước đó. Các đoạn trích này không cho thấy SSH dừng hẳn, nhưng chưa đủ để đánh giá tính liên tục của dịch vụ trong toàn bộ khoảng thời gian.

Những điều **chưa được chứng minh**:

- Người dùng gõ sai mật khẩu cụ thể nào hoặc mật khẩu có phải nguyên nhân duy nhất hay không.
- Hai kết nối từ cùng địa chỉ có chắc do cùng một người thực hiện hay không.
- Reload đã gây lỗi xác thực.
- Không có thêm lần thử khác ngoài bốn dòng trích.
- Mọi thao tác sau khi mở phiên đều thành công.

Bước kiểm tra tiếp theo nên phục vụ đúng câu hỏi còn mở: xem thêm ngữ cảnh log trong cửa sổ được giao, kiểm tra lịch sử thay đổi được phép truy cập, hoặc đối chiếu thông báo lỗi phía máy khách do người vận hành cung cấp. Không đổi cấu hình xác thực chỉ dựa vào một dòng thất bại.

## 7. Đọc log riêng của ứng dụng

Với một ứng dụng ghi tệp riêng, bắt đầu từ vị trí đã được tài liệu hoặc cấu hình xác nhận. Ví dụ, nếu máy có nginx và các tệp này tồn tại:

```bash
sudo ls -l /var/log/nginx/
sudo tail -n 60 /var/log/nginx/error.log
sudo tail -n 60 /var/log/nginx/access.log
```

Giữ hai vai trò riêng:

- Access log thường mô tả yêu cầu và kết quả trả về theo định dạng được cấu hình.
- Error log ghi chẩn đoán phía ứng dụng. Không phải mọi lỗi HTTP đều có một dòng error log tương ứng.

Cách đối chiếu vẫn như ca SSH: cùng thời gian, đúng máy, đúng dịch vụ, rồi dùng mã yêu cầu nếu hệ thống có. Đừng lấy PID SSH để nối với PID nginx. Cũng đừng áp dụng vị trí cột của access log cho log khác nếu chưa biết định dạng.

URL có thể chứa token, email hoặc tham số cá nhân. Một đoạn access log ngắn vẫn có thể nhạy cảm; chỉ lấy phần cần cho lỗi đang điều tra.

## 8. Khi kết quả không như dự kiến

| Hiện tượng | Kiểm tra tiếp theo, không phá dữ liệu |
|---|---|
| `Permission denied` | Xác nhận quyền đọc được cấp; dùng cơ chế nâng quyền đã được cho phép, không `chmod 777` |
| Không có `syslog` hoặc `auth.log` | Kiểm tra cơ chế thu thập đang dùng và journal; không tự tạo tệp để “sửa” |
| Tệp có nhưng không có dòng mới | Kiểm tra nguồn có phát log không, trạng thái dịch vụ thu thập, định tuyến và dung lượng lưu trữ |
| `grep` không có kết quả | Phân biệt mã thoát không khớp với lỗi; kiểm tra tag, chữ hoa/thường, thời gian, múi giờ và tệp cũ |
| `grep` báo dữ liệu nhị phân | Xác minh định dạng; dùng `zgrep` cho gzip hoặc `journalctl` cho journal |
| Chỉ thấy đầu hoặc cuối diễn biến | Mở rộng vài phút, đọc ngữ cảnh và ranh giới giữa các tệp xoay vòng |
| Thứ tự thời gian có vẻ ngược | Kiểm tra múi giờ, điều chỉnh đồng hồ, nguồn chuyển tiếp và dấu thời gian từng dòng |

Nếu nghi ngờ thiếu dung lượng, lệnh quan sát là:

```bash
df -h /var/log
```

Dung lượng còn trống hiện tại không chứng minh trước đó chưa từng đầy. Không xóa log để thử giả thuyết; việc thay đổi chính sách lưu giữ là công việc riêng cần được phê duyệt.

## 9. Chia sẻ bằng chứng mà không lộ bí mật

Trước khi đưa log vào ticket hoặc gửi cho người khác:

1. Chọn đúng khoảng thời gian và nguồn liên quan, thay vì gửi toàn bộ `/var/log`.
2. Làm bản trích đã che dữ liệu; giữ nguyên bản gốc trong hệ thống được phép lưu giữ.
3. Che mật khẩu, token, cookie, khóa, chuỗi kết nối, email, đường dẫn riêng tư và tham số URL nhạy cảm.
4. Thay tên máy, tài khoản hoặc IP bằng nhãn nhất quán nếu người nhận không cần biết giá trị thật, ví dụ `HOST_A`, `USER_A`, `IP_A`.
5. Giữ thời gian và múi giờ, tên dịch vụ, thông điệp lỗi cần thiết cùng mối liên hệ giữa các dòng. Nếu phải thay PID, dùng nhãn nhất quán.
6. Đọc lại cả các dòng ngữ cảnh do `-C` đưa vào. Không giả định chúng vô hại chỉ vì không khớp từ khóa tìm kiếm.

Một ghi chú chẩn đoán ngắn nên có: phạm vi máy được kiểm tra, cửa sổ thời gian kèm múi giờ, nguồn log, sự kiện quan sát được, giới hạn của bằng chứng và bước xác minh tiếp theo.

## Tóm tắt

Quy trình cốt lõi là **xác định nguồn → kiểm tra thời gian và quyền → đọc một đoạn → lọc có ngữ cảnh → tra tệp cũ → đối chiếu nguồn khác → kết luận có giới hạn**.

`syslog` giúp nhìn bối cảnh hệ thống, `auth.log` giúp theo dấu xác thực khi được cấu hình, còn log riêng giải thích hành vi của từng ứng dụng. Tệp không tồn tại, truy vấn không có kết quả và sự kiện không xảy ra là ba nhận định khác nhau.
