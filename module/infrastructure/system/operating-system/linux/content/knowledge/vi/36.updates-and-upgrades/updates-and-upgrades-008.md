# Nâng cấp Ubuntu Server bằng do-release-upgrade trong phiên từ xa ổn định

## 1. Mục tiêu và phạm vi

Bài thuộc chương **Cập nhật và nâng cấp** của module **OPERATING_SYSTEM_LINUX**. Sau bài học, người học cần biết thiết kế một phiên quản trị từ xa có thể nối lại, nhận diện điểm phải dừng trước nâng cấp và xác minh máy chủ sau khi khởi động lại.

Môi trường nền vẫn là **Ubuntu Server 24.04 LTS**. Ubuntu 26.04 LTS chỉ là **đích nâng cấp có điều kiện**: máy thực sự được công cụ đề nghị nâng cấp theo kênh LTS được hỗ trợ, tổ chức đã duyệt thay đổi, phần mềm tương thích và đã thử trên bản sao có phương án quay lui. Không đổi môi trường nền của toàn bộ module chỉ vì đã có bản LTS mới.

> Đây là tài liệu học tập. Các lệnh trong ví dụ bên dưới chưa được thực thi khi biên soạn. Không thử nâng cấp trực tiếp một máy chủ sản xuất chỉ có duy nhất đường SSH.

Phân biệt ba việc:

| Việc | Phạm vi thay đổi | Ý nghĩa vận hành |
|---|---|---|
| Cập nhật gói trong 24.04 | Gói và bản vá của bản phát hành hiện tại | Không tự biến máy thành 26.04 |
| Nâng cấp bản phát hành | Nhiều thành phần hệ điều hành cùng chuyển sang bản mới | Cần kiểm thử lại dịch vụ, truy cập và quy trình vận hành |
| Triển khai máy mới rồi chuyển tải | Xây máy đích riêng | Có thể phù hợp hơn nếu cần giữ nguyên máy cũ để quay lui |

“Phiên ổn định” không có nghĩa là mạng không bao giờ đứt. Nó có nghĩa người vận hành vẫn có cách quan sát, nối lại hoặc cứu hộ khi đường điều khiển hiện tại mất.

## 2. Ràng buộc của công cụ và đích nâng cấp

Theo [hướng dẫn nâng cấp Ubuntu Server của Canonical](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/), chuyển LTS đi theo bản LTS kế tiếp; dùng `do-release-upgrade`, không thay mã bản phát hành trong nguồn APT bằng tay. Cần cập nhật đầy đủ máy nguồn, kiểm tra dung lượng, sao lưu và theo dõi câu hỏi tương tác. PPA/kho bên thứ ba bị vô hiệu hóa trong quá trình nâng cấp. Công cụ trình bày thay đổi trước khi xác nhận; các lựa chọn cấu hình cần được xem xét. Cần reboot để hoàn tất. Không dùng `-d` để ép nâng cấp máy sản xuất khi chưa có lời đề nghị hợp lệ.

Dùng `do-release-upgrade -c` để kiểm tra bản mới; đây không phải thao tác bắt đầu cài bản phát hành. Nếu không được đề nghị bản mong muốn, dừng và kiểm tra kênh LTS, cập nhật còn thiếu, kết nối tới nguồn thông tin và thông báo phát hành. Không kết luận “máy hỏng” hoặc cố vượt rào chỉ từ kết quả đó. Tham khảo [manual do-release-upgrade của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/do-release-upgrade.8.html).

[Bản tóm tắt Ubuntu 26.04 cho người dùng LTS](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/) bao gồm thay đổi tích lũy từ 24.04, không chỉ một lần cập nhật cuối. Riêng OpenSSH đã thay đổi và bỏ DSA; phải kiểm thử client, khóa và chính sách xác thực đang dùng. Dovecot cũng thay đổi định dạng cấu hình. Vì vậy, “SSH hiện tại vào được” hay “APT không báo lỗi” chưa chứng minh dịch vụ sẽ chạy đúng trên đích mới.

Đừng hạ chính sách mật mã để giữ một client quá cũ hoạt động. Hãy nâng cấp client, chuyển khóa phù hợp hoặc hoãn chuyển máy cho đến khi đường truy cập được kiểm thử.

## 3. Ba lớp bảo vệ cho quản trị từ xa

### 3.1. Đường truyền SSH

Máy quản trị nên có nguồn điện và mạng đáng tin cậy. Tránh để laptop ngủ, VPN hết hạn hoặc người vận hành phải rời đi giữa cửa sổ bảo trì.

Tùy chọn client `ServerAliveInterval` gửi kiểm tra qua kênh SSH; `ServerAliveCountMax` giới hạn số lần không nhận phản hồi trước khi ngắt. Chúng giúp phát hiện mất kết nối, không khôi phục máy bị treo và không bảo đảm phiên sống mãi. Xem [manual cấu hình OpenSSH client](https://man.openbsd.org/ssh_config.5).

Giữ thêm một kết nối SSH độc lập để quan sát. Một phiên đang mở không chứng minh rằng kết nối mới vẫn đăng nhập được sau khi dịch vụ thay đổi.

### 3.2. Phiên terminal phía máy chủ

Terminal multiplexer như `tmux` giữ chương trình ở phía máy chủ khi terminal phía client mất. Dùng tên phiên rõ ràng để nối lại đúng phiên; thoát shell cuối cùng khác với detach. Không dùng lệnh kết thúc phiên để “làm sạch” khi tiến trình nâng cấp đang chạy. Xem [Terminal multiplexers của Ubuntu](https://ubuntu.com/server/docs/reference/other-tools/terminal-multiplexers/).

Một multiplexer chỉ bảo vệ khỏi việc mất terminal. Nó không bảo vệ khỏi reboot, mất điện, hết đĩa hoặc lỗi hệ điều hành. Không coi tmux là bản sao lưu, và không giả định phiên tmux sẽ còn sau reboot.

Theo [hướng dẫn tmux của dự án](https://github.com/tmux/tmux/wiki/Getting-Started), có thể tạo phiên đặt tên, detach rồi attach từ một terminal khác. Người quan sát không nên cùng nhập vào terminal của người điều khiển; hai người bấm phím vào một lời nhắc có thể đưa ra hai quyết định trái nhau.

### 3.3. Đường cứu hộ độc lập với SSH

Cần kiểm thử console của hypervisor, serial console của nhà cung cấp hoặc hệ quản trị ngoài băng phù hợp. “Có nút console trên giao diện” chưa đủ; phải biết tài khoản nào truy cập được và có thể nhìn thấy màn hình đăng nhập hay boot.

Nếu công cụ nâng cấp thông báo mở SSH dự phòng, ghi lại cổng và kiểm tra đường đi thực tế. Không mặc định cổng đó sẽ được mọi firewall cho qua. Firewall trong máy, security group, ACL, VPN và máy trung gian đều có thể chặn. Chỉ mở quyền tạm thời từ nguồn quản trị được duyệt, không tắt toàn bộ firewall. SSH dự phòng vẫn dùng cùng máy và thường cùng mạng nên không thay thế console.

## 4. Cổng kiểm soát trước khi bắt đầu

Bảng dưới là đề xuất runbook vận hành cho bài học, không phải cam kết rằng mọi hệ thống chỉ cần đúng các mục này.

| Cổng | Bằng chứng cần có | Dừng nếu |
|---|---|---|
| Phê duyệt | Đúng máy, đúng đích, cửa sổ bảo trì, người chịu trách nhiệm | Chưa rõ ai chấp nhận gián đoạn |
| Bản sao thực hành | Clone được cách ly, thử nâng cấp và thử dịch vụ | Clone có thể gửi mail, chạy lịch hoặc ghi vào dữ liệu thật |
| Khôi phục | Backup ngoài máy, biết cách restore, đã thử đường quay lui | Chỉ có snapshot chưa từng kiểm tra |
| Dữ liệu | Điểm nhất quán, giới hạn mất dữ liệu chấp nhận được | Khôi phục ảnh cũ sẽ làm mất giao dịch không thể bù |
| Truy cập | SSH mới, sudo và console đều được thử | Chỉ còn một phiên SSH duy nhất |
| Phần mềm | Danh mục dịch vụ, kho ngoài, gói giữ phiên bản và phụ thuộc | Chưa xác định ứng dụng hỗ trợ đích mới |
| Tài nguyên | Dung lượng và inode ở các filesystem liên quan | Phân vùng gốc hoặc /boot đã sát giới hạn |
| Kiểm chứng | Danh sách kiểm thử trước/sau và ngưỡng quay lui | Chỉ định kiểm tra tên phiên bản Ubuntu |

Cần biết đâu là dữ liệu thật: volume cơ sở dữ liệu, thư mục upload, cấu hình bí mật, chứng chỉ và các mount ngoài có thể không nằm trong snapshot đĩa hệ điều hành. Với cơ sở dữ liệu, chọn cách sao lưu nhất quán với ứng dụng, không mặc nhiên coi sao chép file đang mở là backup hợp lệ.

Trước thay đổi, ghi lại địa chỉ quản trị, route, DNS, cấu hình Netplan, các mount, trạng thái dịch vụ và lỗi đã tồn tại. Mục đích là so sánh sau nâng cấp, không gom toàn bộ bí mật vào một file log dễ chia sẻ.

Không sửa Netplan, đổi khóa SSH và nâng cấp bản phát hành trong cùng một thay đổi nếu không có lý do bắt buộc. Tách biến giúp xác định nguyên nhân và giảm khả năng tự mất đường vào.

## 5. Một ví dụ an toàn: diễn tập trên clone Ubuntu 24.04 LTS

### 5.1. Dữ kiện giả định

Chỉ có **một tình huống xuyên suốt**:

- Máy `lab-upgrade-01` là clone Ubuntu Server 24.04 LTS được phép hủy; địa chỉ quản trị minh họa là `192.0.2.20`.
- Clone nằm trong mạng lab, không nhận tải thật, không dùng volume ghi của sản xuất; tác vụ gửi mail và lịch chạy tự động đã được cách ly.
- Tài khoản `labadmin` có sudo. Console đã thử đăng nhập thành công.
- Có backup/snapshot phù hợp và đã diễn tập khôi phục; tài liệu khôi phục nằm ngoài clone.
- tmux và công cụ nâng cấp đã được chuẩn bị từ trước. Nếu thiếu, dừng để chuẩn bị qua quy trình cài gói của lab.
- Đích 26.04 LTS chỉ được cân nhắc khi kiểm tra chính thức có lời đề nghị hợp lệ và kế hoạch đã được duyệt.

`192.0.2.20` là địa chỉ tài liệu, không phải máy để người đọc kết nối. Các khối dưới là từng chặng của cùng một ví dụ, không phải script để dán chạy một lượt.

### 5.2. Kết nối và thử khả năng nối lại trước khi nâng cấp

Từ terminal trên máy quản trị, minh họa kết nối:

```bash
ssh -o ServerAliveInterval=30 -o ServerAliveCountMax=6 labadmin@192.0.2.20
```

Sau khi vào đúng clone, kiểm tra danh tính rồi tạo phiên:

```bash
hostname
cat /etc/os-release
sudo -v
tmux new-session -s lts-upgrade-lab
```

Trong phiên tmux chưa chạy nâng cấp, nhấn **Ctrl+b**, thả phím rồi nhấn **d** để detach. Từ shell ngoài, dùng:

```bash
tmux list-sessions
tmux attach-session -t lts-upgrade-lab
```

Chỉ thử detach/nối lại ở đây, khi chưa có cài đặt đang diễn ra. Sau đó mở terminal SSH thứ hai, xác thực bằng chính phương thức dự định dùng sau nâng cấp và giữ console sẵn sàng. Không mở hai phiên nâng cấp song song.

### 5.3. Thu thập trạng thái và quyết định có đủ điều kiện không

Bên trong phiên đã nối lại, các lệnh sau minh họa kiểm tra, không tự sửa hệ thống:

```bash
cat /etc/os-release
df -h / /boot /var
df -i / /boot /var
sudo dpkg --audit
apt-mark showhold
systemctl --failed
ip -brief address
ip route
resolvectl status
sudo /usr/sbin/sshd -t
grep '^Prompt=' /etc/update-manager/release-upgrades
do-release-upgrade -c
```

Cách đọc:

- Kiểm tra đúng máy và đúng 24.04 trước mọi quyết định. Nếu không đúng, dừng.
- So sánh dung lượng với kế hoạch và tổng tải công cụ thông báo; không có một mức trống cố định bảo đảm mọi máy đều đủ.
- `dpkg --audit` giúp tìm trạng thái gói bất thường; nếu có kết quả cần xử lý, chưa đi tiếp. Xem [manual dpkg của Debian](https://manpages.debian.org/unstable/dpkg/dpkg.1.en.html).
- Có gói hold không đồng nghĩa phải bỏ hold tất cả. Xác định lý do giữ và tác động tới ứng dụng.
- `sshd -t` kiểm tra cấu hình, không thay thế thử đăng nhập thật.
- Với runbook LTS này, giá trị mong đợi là `Prompt=lts`. Nếu khác, xác định chính sách trước, không tự chuyển sang kênh interim.
- Lưu kết quả dịch vụ, mạng và DNS làm mốc đối chiếu; che thông tin nhạy cảm trước khi chia sẻ.

### 5.4. Chặng thay đổi, chỉ sau khi mọi cổng đều đạt

Dưới đây cố ý để các lệnh thay đổi ở dạng **chú thích**. Chúng không chạy khi dán nguyên khối. Người học chỉ bỏ dấu chú thích cho từng lệnh trong clone được duyệt, sau khi đọc và hiểu kết quả bước trước:

```bash
# sudo apt update
# sudo apt dist-upgrade -o APT::Get::Always-Include-Phased-Updates=true
# test -e /run/reboot-required && echo "Can reboot truoc khi nang cap"
# sudo reboot
# Sau reboot: ket noi lai, tao phien tmux moi va kiem tra lai cac cong.
# Chi khi loi de nghi nang cap dung dich va da duoc duyet:
# sudo do-release-upgrade
```

Dòng kiểm tra file không tự reboot. Nếu cần reboot sau cập nhật 24.04, thực hiện trong cửa sổ đã duyệt rồi xác minh SSH, sudo, mạng và dịch vụ hoạt động trên **24.04** trước. Reboot làm mất phiên tmux cũ; không tìm cách attach vào phiên đã chấm dứt.

Không dùng `-y`, `yes |` hoặc frontend không tương tác để né quyết định. Không dùng `-d` hay sửa nguồn APT để ép đến 26.04.

Khi công cụ trình bày kế hoạch, đối chiếu các gói bị gỡ với danh mục dịch vụ. Nếu đề nghị gỡ thành phần truy cập, lưu trữ hoặc ứng dụng quan trọng mà chưa được giải thích, không xác nhận bắt đầu cài đặt. Nếu đích không phải bản LTS đã duyệt, cũng không tiếp tục.

Trong các câu hỏi cấu hình, đọc đường dẫn và khác biệt. `ssh_config` là cấu hình client; `sshd_config` là cấu hình server. “Giữ hết” có thể bỏ lỡ thay đổi cần thiết, còn “thay hết” có thể mất cấu hình xác thực hoặc dịch vụ. Quyết định dựa trên bản cấu hình đã kiểm thử, lưu lại phần cần hợp nhất.

Đến giai đoạn cài đặt, không coi Ctrl+C, đóng terminal hoặc tắt máy là cách hủy an toàn. Người vận hành cần tiếp tục quan sát và xử lý theo trạng thái thực tế.

## 6. Nếu kết nối bị đứt

Tách bốn trường hợp thay vì đoán ngay rằng nâng cấp đã thất bại:

| Quan sát | Cách tiếp cận |
|---|---|
| SSH mất nhưng máy vẫn vào lại được | Đăng nhập cùng tài khoản, liệt kê phiên tmux và attach đúng tên; không chạy lại nâng cấp |
| SSH không vào nhưng console còn | Dùng console xem máy đang cài, chờ câu hỏi hay đã lỗi; khôi phục quyền quan sát trước |
| Công cụ đã hoàn tất và đang reboot | Theo dõi boot bằng console rồi tạo kết nối SSH mới |
| Máy không boot hoặc không có đường vào | Dùng quy trình cứu hộ/khôi phục đã thử và người chịu trách nhiệm đã chỉ định |

Nếu công cụ tạo phiên screen riêng bên trong hoặc thay cho giao diện hiện tại, dùng thông tin phiên mà nó thực tế cung cấp. Không giả định mọi lần chạy đều dùng một tên screen cố định.

Khi vẫn còn tiến trình gói đang chạy, không mở một lệnh APT khác để “chạy tiếp”, không xóa lock và không reboot cưỡng bức. Mất phản hồi terminal không chứng minh tiến trình đã dừng. Trước mọi sửa chữa phải xác định trạng thái qua console và nhật ký.

Nhật ký nâng cấp thường cần xem tại `/var/log/dist-upgrade/`, đặc biệt `main.log` và `apt.log`; thông báo của công cụ cũng chỉ tới các file này trong [báo cáo lỗi Ubuntu chứa thông báo chẩn đoán của upgrader](https://lists.ubuntu.com/archives/foundations-bugs/2025-February/530790.html). Ghi thời điểm, thông báo cuối và tình trạng tiến trình để chuyển cho người xử lý. Không công bố toàn bộ log trước khi kiểm tra dữ liệu nhạy cảm.

## 7. Xác minh sau reboot và kết thúc thay đổi

Kết nối bằng **một phiên SSH mới**. Phiên cũ còn tồn tại trước reboot không phải phép kiểm chứng cho hệ điều hành mới. Không kỳ vọng tmux sống qua reboot.

Dùng các kiểm tra đã thu thập ở chặng 5.3 để so sánh, đồng thời kiểm tra:

1. **Hệ điều hành và boot:** phiên bản đúng đích được duyệt; kernel đang chạy phù hợp; đĩa và các mount cần thiết đều có.
2. **Truy cập quản trị:** SSH mới, sudo, xác thực khóa và console vẫn hoạt động; không nới lỏng host-key checking để bỏ qua cảnh báo.
3. **Mạng:** địa chỉ, route, DNS và kết nối tới phụ thuộc đúng; kiểm thử từ bên ngoài máy chủ, không chỉ từ localhost.
4. **Dịch vụ:** unit cần thiết chạy, không phát sinh lỗi ngoài mốc nền; bài kiểm thử nghiệp vụ có cả đọc và ghi dữ liệu lab.
5. **Vận hành:** log, giám sát, đồng bộ giờ, backup và tác vụ định kỳ hoạt động; các agent bên ngoài tương thích với bản mới.
6. **An toàn cấu hình:** xem lại thay đổi đã giữ/thay thế và kho ngoài. Chỉ bật lại kho đã xác nhận hỗ trợ đích, không bật đồng loạt.
7. **Dọn quyền tạm:** đóng quyền firewall cứu hộ đã thêm, xác minh đường truy cập chuẩn còn tốt rồi mới kết thúc thay đổi.

Không đánh dấu thành công chỉ từ `VERSION_ID`. Một máy báo 26.04 nhưng ứng dụng không truy cập được vẫn chưa đáp ứng mục tiêu.

## 8. Quay lui không phải là “hạ phiên bản bằng APT”

Trước khi nâng cấp, xác định ai quyết định quay lui, mốc thời gian và điều kiện kích hoạt. Chẳng hạn, nếu mất khả năng quản trị hoặc bài kiểm thử dữ liệu quan trọng không đạt trong thời hạn cho phép, chuyển sang phương án đã thử thay vì sửa chữa không giới hạn.

Quay lui thường là khôi phục ảnh/backup hoặc chuyển tải về máy cũ. Không lập kế hoạch bằng cách đổi nguồn APT về 24.04 rồi hạ đồng loạt gói. Ảnh hệ điều hành cũ có thể không đọc được dữ liệu đã di trú bởi ứng dụng mới.

Nếu máy đích đã nhận giao dịch sau nâng cấp, phục hồi snapshot sẽ đưa dữ liệu lùi về thời điểm snapshot. Phải có kế hoạch đối soát hoặc tái áp dụng dữ liệu; không đồng thời cho hai máy đã tách nhánh ghi vào cùng dữ liệu sản xuất.

Với clone của ví dụ, tiêu chí thành công là có thể nâng cấp, nối lại, kiểm thử và khôi phục clone một cách lặp lại được. Điều đó là bằng chứng cho bước chuẩn bị, **chưa phải quyền tự động nâng cấp sản xuất**.

## 9. Tự đối chiếu kiến thức

Trước một lần nâng cấp thật, người học cần giải thích được:

- Vì sao keepalive, tmux và console giải quyết ba rủi ro khác nhau?
- Nếu kiểm tra không có lời đề nghị LTS hợp lệ, tại sao không ép bằng `-d`?
- Khi SSH rớt, làm thế nào tránh khởi chạy hai tiến trình quản lý gói?
- Vì sao cần thử SSH mới và nghiệp vụ sau reboot?
- Quay lui sẽ xử lý thế nào với dữ liệu được ghi sau thời điểm backup?

Nguyên tắc chốt: **có đường trở lại trước khi thay đổi, giữ quyền quan sát trong khi thay đổi và kiểm chứng dịch vụ sau thay đổi**.

