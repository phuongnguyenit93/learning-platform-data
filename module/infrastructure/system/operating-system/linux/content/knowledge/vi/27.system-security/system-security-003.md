# Cấu hình cập nhật bảo mật tự động bằng unattended-upgrades

## Mục tiêu và phạm vi

Một máy chủ có thể được cài đặt an toàn nhưng dần trở nên dễ bị tấn công nếu bản vá không được đưa vào vận hành. Trong chương **Bảo mật hệ thống** của module Linux, bài này xây dựng một quy trình cập nhật tự động có kiểm chứng: chọn nguồn, bật cơ chế định kỳ, chạy thử, đọc bằng chứng và xử lý yêu cầu khởi động lại.

Sau bài học, bạn có thể:

- Cấu hình tự động cài bản vá cho các gói APT trên Ubuntu.
- Phân biệt chính sách chọn bản cập nhật với lịch kích hoạt.
- Kiểm tra cấu hình có hiệu lực thay vì chỉ kiểm tra một tệp.
- Chẩn đoán một lượt chạy không cài được gói.
- Đặt giới hạn gián đoạn và tổ chức kiểm tra sau cập nhật.

Ví dụ thực hành dành cho **Ubuntu Server 24.04 LTS chạy systemd**, trong máy ảo bạn quản trị. Với bản Ubuntu khác, đối chiếu cấu hình được gói cài trên chính máy đó. Không chép nguyên chính sách nguồn Ubuntu sang Debian hoặc bản phân phối dẫn xuất.

Bài này xử lý gói `.deb` do APT quản lý. Không dùng quy trình này thay cho quản lý cập nhật Snap, container, ứng dụng tự triển khai hoặc nâng cấp sang bản Ubuntu LTS khác.

> Tự động hóa việc cài bản vá không có nghĩa là bỏ giám sát. Trên máy thật, cần có sao lưu có thể phục hồi, quyền truy cập console và quy trình kiểm tra dịch vụ.

## 1. Hiểu đúng chuỗi cập nhật

Có thể hình dung quy trình thành năm chặng:

~~~text
Lịch kích hoạt
    → làm mới chỉ mục APT
    → xét phiên bản và nguồn được phép
    → cài các gói đủ điều kiện
    → kiểm tra dịch vụ, tiến trình và yêu cầu reboot
~~~

Ở đây, “đủ điều kiện” quan trọng hơn “có phiên bản mới”. Một gói có thể có bản mới nhưng bị giữ lại bởi chính sách nguồn, phụ thuộc hoặc yêu cầu xử lý cấu hình.

Cần tách ba câu hỏi:

| Câu hỏi | Bằng chứng nên xem |
|---|---|
| Máy được phép tự cài gì? | Cấu hình APT có hiệu lực và nguồn của từng phiên bản |
| Cơ chế định kỳ có gọi công cụ không? | Timer và journal của service |
| Máy đã thực sự được vá và chạy tốt chưa? | Log giao dịch, phiên bản gói, kiểm tra ứng dụng, trạng thái restart |

Không suy ra câu trả lời cho hàng cuối chỉ từ việc timer đang hoạt động.

### Bản vá không nhất thiết có số phiên bản upstream mới nhất

Ubuntu thường đưa bản sửa lỗi bảo mật trở lại phiên bản gói của bản phát hành ổn định. Vì vậy, đối chiếu số phiên bản upstream một cách đơn giản có thể dẫn tới kết luận sai. Khi đánh giá một lỗ hổng cụ thể, xem bản Ubuntu, phiên bản gói Ubuntu và thông báo bảo mật tương ứng. Nguồn cập nhật bảo mật tiêu chuẩn sử dụng suite dạng `<codename>-security`; phạm vi hỗ trợ còn phụ thuộc gói và dịch vụ hỗ trợ đã bật. [Nguồn: Ubuntu Security](https://documentation.ubuntu.com/security/security-updates/).

## 2. Chuẩn bị trước khi thay đổi

Thực hành trước trên VM có snapshot. Snapshot không thay thế sao lưu dữ liệu ứng dụng nhất quán.

Chạy các lệnh khảo sát:

~~~bash
cat /etc/os-release
timedatectl
df -h / /var /boot
sudo dpkg --audit
apt-cache policy unattended-upgrades
~~~

Nếu `/boot` không phải phân vùng riêng, kết quả có thể trỏ tới cùng hệ thống tệp với `/`. Mục tiêu là phát hiện thiếu dung lượng, không yêu cầu ba phân vùng độc lập.

Trước khi tiếp tục:

1. Xác nhận hệ điều hành và múi giờ đúng.
2. Xử lý tình trạng dpkg chưa hoàn tất nếu `dpkg --audit` báo lỗi.
3. Xác nhận kết nối tới các kho cần dùng và chính sách proxy nếu có.
4. Đọc quy định cập nhật hiện hành. Không ghi đè cấu hình do công cụ quản trị tập trung sở hữu.
5. Chọn thời điểm có thể chấp nhận restart dịch vụ.
6. Ghi nhận sức khỏe ứng dụng và phiên bản các gói quan trọng làm mốc.

Sao lưu cấu hình trước khi sửa, ngoài thư mục APT tự nạp:

~~~bash
sudo cp -a /etc/apt/apt.conf.d   "/root/apt.conf.d.before-auto-updates.$(date +%Y%m%d-%H%M%S)"
~~~

Bản sao này phục vụ phục hồi **cấu hình**, không hoàn tác những gói đã cập nhật.

## 3. Cài công cụ và khảo sát cấu hình hiện tại

~~~bash
sudo apt-get update
sudo apt-get install unattended-upgrades
~~~

`update` làm mới chỉ mục, không tự cài bản vá; `install` có thể cài thêm các phụ thuộc cần thiết. Đọc danh sách thay đổi trước khi xác nhận. Nếu làm mới chỉ mục báo lỗi kho, xử lý trước thay vì coi chỉ mục cũ là dữ liệu hiện hành. [Tham khảo: apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Công cụ có thể đã được cài và bật sẵn. Sau cài đặt, kiểm tra ngay, không mặc định rằng máy đang ở trạng thái chưa có cập nhật tự động.

Các vị trí quan trọng:

| Vị trí | Vai trò |
|---|---|
| `/etc/apt/apt.conf.d/20auto-upgrades` | Các tùy chọn chạy định kỳ |
| `/etc/apt/apt.conf.d/50unattended-upgrades` | Chính sách mặc định của gói |
| `/var/log/unattended-upgrades/` | Nhật ký của công cụ |

Trong cấu hình định kỳ, `APT::Periodic::Update-Package-Lists "1";` và `APT::Periodic::Unattended-Upgrade "1";` yêu cầu thực hiện hai hành động theo chu kỳ ngày; `"0"` tắt hành động tương ứng. Đây không phải cú pháp giờ chạy. [Nguồn: Ubuntu Server, Automatic updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Khảo sát bằng:

~~~bash
sudo less /etc/apt/apt.conf.d/50unattended-upgrades
apt-config dump | less
apt-cache policy
~~~

Nếu tệp `20auto-upgrades` tồn tại, đọc nó; nếu không có, vẫn xem cấu hình hiệu lực vì có thể các khóa đã được đặt trong fragment khác.

### Vì sao không chỉ sửa tệp mặc định?

Nên để phần tùy biến trong một fragment riêng, đọc sau `50unattended-upgrades`. Cách này tách chính sách địa phương khỏi tệp do gói cung cấp. Upstream cũng khuyến nghị cách tổ chức đó. `Allowed-Origins` dùng cặp `origin:archive`; có thể tra trường `o=` và `a=` trong `apt-cache policy`. [Nguồn: README của unattended-upgrades](https://github.com/mvo5/unattended-upgrades/blob/main/README.md).

Một điểm dễ sai: các mục danh sách APT được cộng thêm khi mở lại scope, không tự thay thế toàn bộ danh sách cũ. Muốn thay danh sách, dùng chỉ thị `#clear`, có dấu `;`. Đây là chỉ thị cấu hình, không phải dòng chú thích thông thường. APT nạp fragment theo thứ tự tên; tệp cấu hình chính và tham số dòng lệnh còn có thể ảnh hưởng kết quả cuối. [Nguồn: apt.conf(5)](https://manpages.debian.org/bookworm/apt/apt.conf.5.en.html).

## 4. Cấu hình chính sách cho máy thực hành

### 4.1. Chính sách được chọn

Với VM Ubuntu 24.04 trong bài:

- Làm mới chỉ mục và xét cài cập nhật hằng ngày.
- Cho phép kho phát hành gốc, kho bảo mật và các nguồn ESM bảo mật tương ứng nếu máy có quyền sử dụng.
- Không tự mở rộng sang `-updates`, `-proposed`, `-backports` hoặc PPA.
- Không tự khởi động lại toàn bộ máy.

Kho phát hành gốc được giữ lại để không cản các phụ thuộc cần thiết cho bản vá. Có tên ESM trong danh sách cho phép không tự tạo quyền sử dụng ESM, không đăng ký Ubuntu Pro và không bật kho chưa cấu hình.

Mẫu gói Ubuntu phân biệt các pocket này và để những dòng mở rộng như `-updates` ở dạng chú thích. Mẫu của phiên bản mới có thể thêm các nguồn ESM khác; đối chiếu tệp cài trên máy trước khi thu hẹp danh sách. [Nguồn: mẫu cấu hình Ubuntu của upstream](https://github.com/mvo5/unattended-upgrades/blob/main/data/50unattended-upgrades.Ubuntu).

### 4.2. Tạo fragment địa phương

**Chỉ dùng mẫu sau cho VM Ubuntu 24.04 có chính sách như trên.** Nếu nguồn hiện hành khác dự kiến, dừng để đối chiếu, không xóa chính sách của tổ chức theo mẫu bài học.

~~~bash
sudoedit /etc/apt/apt.conf.d/99local-unattended-upgrades
~~~

Nội dung:

~~~text
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";

#clear Unattended-Upgrade::Allowed-Origins;
#clear Unattended-Upgrade::Origins-Pattern;

Unattended-Upgrade::Allowed-Origins {
    "${distro_id}:${distro_codename}";
    "${distro_id}:${distro_codename}-security";
    "${distro_id}ESMApps:${distro_codename}-apps-security";
    "${distro_id}ESM:${distro_codename}-infra-security";
};

Unattended-Upgrade::Automatic-Reboot "false";
~~~

Lưu ý khi nhập:

- Đây là cú pháp APT, không phải YAML hoặc shell.
- Giữ nguyên `${distro_id}` và `${distro_codename}` trong tệp; công cụ xử lý các biến này. Không thay bằng tên máy.
- Dùng dấu ngoặc kép thẳng và kết thúc câu lệnh bằng dấu chấm phẩy.
- Nếu đã có fragment cùng tên, chỉnh bản hiện có sau khi đọc, không ghi đè mù quáng.
- Việc xóa cả hai danh sách nhằm tránh một `Origins-Pattern` cũ cho phép rộng hơn chính sách mới.

Tên `99local-unattended-upgrades` hợp lệ cho fragment APT, nhưng số `99` không bảo đảm nó luôn thắng mọi cấu hình khác. Luôn kiểm tra kết quả hợp nhất.

### 4.3. Kiểm tra cấu hình hiệu lực

~~~bash
apt-config dump | grep -E   'APT::Periodic::(Update-Package-Lists|Unattended-Upgrade)|Unattended-Upgrade::(Allowed-Origins|Origins-Pattern|Automatic-Reboot)'
~~~

Cần nhìn thấy:

- Hai khóa chu kỳ có giá trị `"1"`.
- Không còn mục nguồn rộng ngoài chủ đích.
- `Automatic-Reboot` là `"false"`.

`apt-config dump` giúp xem cây cấu hình APT; các biến nguồn có thể vẫn xuất hiện nguyên dạng ở đây. Bước chạy thử tiếp theo mới giúp đối chiếu nguồn mà unattended-upgrades thực sự sử dụng.

Nếu có lỗi cú pháp, sửa trước. Đừng tiếp tục chỉ vì `grep` không in dòng nào: đó có thể là thiếu khóa hoặc lệnh phía trước đã lỗi.

## 5. Chạy thử trước khi cài thật

~~~bash
sudo apt-get update
sudo unattended-upgrade --dry-run --debug
~~~

`--dry-run` mô phỏng việc cài gói; `--debug` tăng thông tin chẩn đoán. Chạy thử vẫn có thể ghi log và cần quyền truy cập cơ sở dữ liệu gói; nó không phải thử nghiệm không để lại dấu vết. Xem hướng dẫn tùy chọn trong [unattended-upgrade(8)](https://manpages.debian.org/unstable/unattended-upgrades/unattended-upgrades.8.en.html).

Đọc kết quả theo thứ tự:

1. **Nguồn:** danh sách được xét có đúng Ubuntu và codename hiện tại không?
2. **Ứng viên:** gói nào dự kiến được cập nhật, phiên bản lấy từ đâu?
3. **Ngoại lệ:** có gói bị giữ lại, lỗi phụ thuộc hoặc cấu hình không?
4. **Tính chất lượt chạy:** lệnh có thực sự mang `--dry-run` không?

Không có gói để cài có thể là kết quả bình thường. Điều đó cũng có thể do chỉ mục cũ, nguồn thiếu hoặc chính sách quá hẹp; phải đối chiếu trước khi kết luận.

Với một gói cụ thể, chẳng hạn `openssl`:

~~~bash
apt-cache policy openssl
apt-mark showhold
~~~

`apt-cache policy` cho biết phiên bản đã cài, ứng viên và ưu tiên nguồn. Dữ liệu này đến từ cache nên phụ thuộc lần cập nhật chỉ mục gần nhất. Nó giúp điều tra lựa chọn phiên bản, không thay thế kết quả xét chính sách của unattended-upgrades. [Nguồn: apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Không dùng `apt-get upgrade` như phép thử tương đương: nó có thể xét phạm vi gói khác với chính sách nguồn tự động vừa đặt.

> Nếu mọi gói đã hiện hành, không cố cài phiên bản cũ dễ bị tổn thương chỉ để tạo một ảnh chụp “cập nhật thành công”.

## 6. Kiểm tra cơ chế chạy định kỳ

Trên Ubuntu systemd, kiểm tra cả timer tải chỉ mục và timer nâng cấp:

~~~bash
systemctl cat apt-daily.timer apt-daily-upgrade.timer
systemctl list-timers --all 'apt-daily*'
systemctl status apt-daily.timer apt-daily-upgrade.timer --no-pager
~~~

Sau khi chính sách và chạy thử đã đạt yêu cầu, nếu timer chưa được bật và máy không có cơ chế quản lý lịch khác:

~~~bash
sudo systemctl enable --now apt-daily.timer apt-daily-upgrade.timer
~~~

`enable` và `start` không đồng nghĩa: một thao tác thiết lập việc kích hoạt về sau, thao tác kia kích hoạt ngay; `--now` kết hợp hai ý đó. Timer đang chờ không có nghĩa service phải chạy liên tục. Service dạng thực thi ngắn có thể trở về `inactive` sau khi hoàn tất. [Tham khảo: systemctl](https://www.freedesktop.org/software/systemd/man/256/systemctl.html).

### Không nhầm “hằng ngày” với “đúng 03:00”

Khi đọc unit, chú ý:

| Thuộc tính | Ý nghĩa vận hành |
|---|---|
| `OnCalendar=` | Mốc lịch theo đồng hồ |
| `RandomizedDelaySec=` | Độ trễ ngẫu nhiên được cộng thêm |
| `AccuracySec=` | Khoảng dung sai của thời điểm kích hoạt |
| `Persistent=` | Với calendar timer, có thể chạy bù lượt bị lỡ khi timer hoạt động trở lại |

Lượt chạy bù và độ trễ giải thích vì sao cập nhật có thể xảy ra sau lúc bật máy. Không tắt `Persistent` theo thói quen: máy trạm thường tắt ban đêm có thể bỏ lỡ cập nhật. Đây là hành vi timer, không phải bảo đảm giờ hoàn tất giao dịch. [Nguồn: systemd.timer](https://www.freedesktop.org/software/systemd/man/256/systemd.timer.html).

Trong bài thực hành, giữ lịch do gói cung cấp. Nếu vận hành cần giới hạn giờ, thiết kế và kiểm thử drop-in cho **cả hai timer**, kiểm tra múi giờ, độ trễ và chạy bù. Việc đặt giờ bắt đầu không bảo đảm giao dịch kết thúc trước giờ đóng cửa sổ bảo trì. Không sửa trực tiếp unit do gói cung cấp và không thêm cron song song khi chưa hiểu lịch hiện hành.

## 7. Cài thật và xác minh sau cập nhật

Chỉ bỏ chế độ chạy thử trong thời điểm cho phép gián đoạn. Trên VM thực hành:

~~~bash
sudo unattended-upgrade --verbose
~~~

Đây là **lệnh có thay đổi hệ thống**. Trước khi chạy, bảo đảm không có phiên APT/dpkg khác đang thao tác. Chạy trực tiếp giúp kiểm tra công cụ và chính sách; nó không chứng minh timer sẽ hoạt động về sau.

Sau đó kiểm tra:

~~~bash
sudo tail -n 80 /var/log/unattended-upgrades/unattended-upgrades.log
sudo tail -n 80 /var/log/unattended-upgrades/unattended-upgrades-dpkg.log
sudo dpkg --audit
systemctl --failed
~~~

Đối với gói được log xác nhận đã đổi phiên bản, truy vấn lại phiên bản và kiểm tra chức năng liên quan. Ví dụ:

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\n' openssl
~~~

Không mặc định `openssl` phải được nâng cấp trong lượt chạy này. Nếu nó không thuộc giao dịch, dùng gói thực sự xuất hiện trong log.

Kiểm tra sức khỏe nên phù hợp ứng dụng:

- Web: gọi điểm kiểm tra sức khỏe và một đường đi nghiệp vụ cơ bản.
- Worker: kiểm tra một công việc mẫu hoàn thành, không chỉ tiến trình tồn tại.
- Cơ sở dữ liệu: xác nhận truy vấn kiểm tra, kết nối và cơ chế sao lưu vẫn hoạt động.
- Máy trạm: kiểm tra đăng nhập, mạng và ứng dụng cần thiết.

Ghi lại cả trường hợp “không có thay đổi”. Sau lượt định kỳ kế tiếp, đối chiếu journal với log công cụ để xác nhận đường chạy tự động, không chỉ đường chạy thủ công.

## 8. Reboot và restart dịch vụ là hai việc khác nhau

`Automatic-Reboot "false"` chỉ chặn cơ chế reboot tự động của unattended-upgrades. Nó **không cấm restart dịch vụ**, không chặn một quản trị viên hoặc công cụ khác reboot máy.

Trên Ubuntu 24.04, `needrestart` thay đổi hành vi mặc định trong giao dịch APT để tự restart những dịch vụ bị ảnh hưởng. Script của gói cũng có thể restart dịch vụ. Một thư viện đã được thay trên đĩa không chứng minh tiến trình đang chạy đã dùng mã mới. Vì vậy, kiểm soát thời điểm **cài** và kiểm tra ứng dụng quan trọng hơn việc chỉ tắt reboot. [Nguồn: thông báo của nhóm Ubuntu Foundations](https://discourse.ubuntu.com/t/needrestart-changes-in-ubuntu-24-04-service-restarts/44671).

### Theo dõi yêu cầu khởi động lại

~~~bash
if [ -e /run/reboot-required ]; then
    printf '%s\n' 'Máy đang báo cần khởi động lại.'
    cat /run/reboot-required
    if [ -r /run/reboot-required.pkgs ]; then
        cat /run/reboot-required.pkgs
    fi
fi
uname -r
~~~

Đây là tín hiệu vận hành cần theo dõi, không phải công cụ quét mọi lỗ hổng. Không có cờ reboot vẫn cần kiểm tra dịch vụ và các tiến trình liên quan.

Với máy chủ quan trọng, đặt người chịu trách nhiệm và hạn xử lý reboot. Không để “reboot thủ công” trở thành “không bao giờ reboot”.

### Khi nào cân nhắc bật reboot tự động?

Chỉ sau khi đã kiểm thử khả năng máy tự lên lại: truy cập console, giải mã ổ đĩa, phụ thuộc lưu trữ/mạng, khởi động ứng dụng và kiểm tra sức khỏe. Máy đơn lẻ không dự phòng và máy có yêu cầu nhập mật khẩu lúc khởi động cần đặc biệt thận trọng.

Nếu tổ chức đã phê duyệt, có thể **thay** khóa tương ứng trong fragment địa phương, ví dụ:

~~~text
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-WithUsers "false";
Unattended-Upgrade::Automatic-Reboot-Time "03:30";
~~~

Đây là nhánh tùy chọn, **không áp dụng trong bài tập chính**. Giờ reboot không phải giờ bắt đầu cài bản vá. Có thể không xảy ra reboot nếu điều kiện không thỏa; “không có người đăng nhập” cũng không có nghĩa máy không đang phục vụ khách hàng. Các tùy chọn được mô tả trong [mẫu cấu hình unattended-upgrades](https://github.com/mvo5/unattended-upgrades/blob/main/data/50unattended-upgrades.Ubuntu).

## 9. Đọc bằng chứng vận hành

Để kiểm tra những lượt do hệ thống kích hoạt:

~~~bash
sudo journalctl -u apt-daily.service -u apt-daily-upgrade.service   --since '7 days ago' --no-pager
~~~

Có thể thu hẹp thêm khoảng thời gian để ghép một lần kích hoạt với giao dịch gói. `journalctl` có bộ lọc theo unit và thời gian; `sudo` giúp truy cập journal hệ thống khi tài khoản chưa có quyền đọc. [Nguồn: journalctl](https://www.freedesktop.org/software/systemd/man/256/journalctl.html).

Một bản ghi vận hành hữu ích gồm:

| Nội dung ghi lại | Câu hỏi cần trả lời |
|---|---|
| Thời điểm kiểm tra, tên máy, bản Ubuntu | Đang kiểm tra hệ thống nào? |
| Thời điểm làm mới chỉ mục thành công | Công cụ biết trạng thái kho mới đến đâu? |
| Thời điểm lượt cài gần nhất và kết quả | Đã thực sự cài hay chỉ bỏ qua? |
| Gói lỗi hoặc bị giữ lại | Còn phần nào chưa xử lý? |
| Yêu cầu restart/reboot | Mã mới đã được đưa vào chạy chưa? |
| Kết quả kiểm tra ứng dụng | Dịch vụ có tiếp tục đáp ứng không? |

Đề xuất cho một nhóm nhỏ: cảnh báo nếu nhiều chu kỳ liên tiếp không có bằng chứng kiểm tra thành công, nếu có lỗi cài đặt hoặc nếu reboot quá hạn nội bộ. Đừng cảnh báo chỉ vì “hôm nay không có gói mới”.

Nếu muốn nhận email, cần cấu hình đường gửi mail hoạt động và thử nhận thực tế. Điền địa chỉ trong unattended-upgrades không tự thiết lập hệ thống chuyển thư. Không dùng việc “không nhận email” làm bằng chứng duy nhất rằng máy không có lỗi.

## 10. Chẩn đoán các tình huống thường gặp

### 10.1. Có cập nhật nhưng công cụ không cài

Đi theo thứ tự, không vội nới danh sách nguồn:

1. `apt-get update` có hoàn tất với các kho cần dùng không?
2. Phiên bản mới có ở nguồn được chính sách cho phép không?
3. Gói có bị hold, blacklist hoặc chính sách pinning ảnh hưởng không?
4. Chạy thử có nêu xung đột cấu hình hay phụ thuộc không?
5. Đây có phải gói APT hay phần mềm thuộc cơ chế cập nhật khác?

Upstream mô tả việc giữ lại gói cần phụ thuộc từ nguồn không được phép hoặc cần lời nhắc xử lý conffile. Đó là một lớp bảo vệ cho chế độ không tương tác, không phải lý do bật mọi nguồn. [Nguồn: unattended-upgrades README](https://github.com/mvo5/unattended-upgrades/blob/main/README.md).

Gói bị giữ lại cần một công việc xử lý có người phụ trách, nhất là khi liên quan bản vá bảo mật. Nếu cần cập nhật thủ công, xem chênh lệch cấu hình và ảnh hưởng dịch vụ trong cửa sổ bảo trì; không tự động chọn “ghi đè mọi cấu hình”.

### 10.2. Không lấy được khóa APT/dpkg

Có thể lượt chạy tự động đang hoạt động đúng. Kiểm tra:

~~~bash
systemctl status apt-daily.service apt-daily-upgrade.service --no-pager
ps -eo pid,etime,args | grep -E '[a]pt|[d]pkg|[u]nattended'
~~~

Chờ giao dịch hợp lệ hoàn tất. Nếu có dấu hiệu treo, xem log và tình trạng tài nguyên trước khi quyết định phục hồi.

**Không xóa tệp lock và không `kill -9` tiến trình chỉ để chạy tiếp lệnh cài đặt.** Tệp khóa có tên quen thuộc không chứng minh khóa đã bị bỏ quên. Một tiến trình bị ngắt giữa giao dịch có thể để lại trạng thái gói chưa cấu hình.

### 10.3. Lỗi chữ ký, chứng chỉ, DNS hoặc thiếu dung lượng

| Triệu chứng | Hướng kiểm tra an toàn |
|---|---|
| Kho không xác thực | Kiểm tra cấu hình nguồn, keyring hợp lệ và giờ hệ thống |
| Không phân giải được máy chủ kho | Kiểm tra DNS, kết nối, proxy, chính sách mạng |
| Không ghi được hoặc đầy đĩa | Xem dung lượng, inode và điểm gắn kết |
| Không thấy lần chạy mới | Xem timer, journal, cấu hình hiệu lực và thời gian máy được bật |
| Dịch vụ hỏng sau cập nhật | Đối chiếu thời điểm đổi gói, log dịch vụ và kiểm tra cấu hình ứng dụng |

Không khắc phục bằng cách bỏ xác minh chữ ký, thêm nguồn không tin cậy hoặc xóa dữ liệu ứng dụng để giải phóng chỗ. Mỗi cách đó có thể biến lỗi cập nhật thành sự cố bảo mật hoặc mất dữ liệu.

## 11. Tạm dừng và quay lại cấu hình trước

Khi cần dừng **cài tự động** để điều tra, sửa fragment địa phương:

~~~text
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "0";
~~~

Kiểm tra lại cấu hình hợp nhất. Cách này vẫn giữ việc làm mới chỉ mục; không yêu cầu gỡ gói hoặc tắt cả hai timer. Nó cũng không chặn người quản trị chạy lệnh cài thủ công.

Việc đổi khóa không hủy an toàn một giao dịch đã bắt đầu. Hãy để giao dịch hợp lệ hoàn tất và kiểm tra trạng thái. Mỗi lần tạm dừng cần có lý do, người phụ trách và mốc bật lại; nếu không, một biện pháp điều tra ngắn hạn dễ trở thành lỗ hổng vận hành dài hạn.

Để quay lại chính sách trước bài thực hành:

1. So sánh với bản sao cấu hình ban đầu.
2. Hoàn tác **đúng fragment do bài học tạo hoặc sửa**, không chép đè toàn bộ thư mục lên các thay đổi hợp lệ khác.
3. Đọc lại `apt-config dump` và chạy thử.
4. Kiểm tra timer và ứng dụng.

Hoàn tác cấu hình không hạ phiên bản gói. Nếu một cập nhật gây lỗi, phục hồi ứng dụng/hệ thống theo phương án đã kiểm thử. Không xem downgrade hàng loạt là nút “undo” mặc định.

## 12. Bài thực hành tự kiểm chứng

### Đề bài

Bạn quản trị VM **lab-sec-01**, Ubuntu Server 24.04 LTS. VM dùng nguồn Ubuntu chính thức, không đăng ký ESM, không có PPA và không do công cụ quản trị tập trung quản lý. Một dịch vụ thử nghiệm đang chạy trên máy; bạn có console và snapshot trước thay đổi.

Yêu cầu:

- Tự xét cài bản vá bảo mật theo chu kỳ ngày.
- Không mở rộng sang cập nhật thường hoặc kho thử nghiệm.
- Không reboot tự động.
- Chấp nhận restart dịch vụ trong thời gian thực hành.
- Có bằng chứng kiểm tra chính sách và đường chạy định kỳ.
- Không yêu cầu phải có bản vá mới đúng lúc làm bài.

Thực hiện:

1. Ghi bản Ubuntu, múi giờ và sức khỏe dịch vụ ban đầu.
2. Sao lưu cấu hình và khảo sát chính sách đang có.
3. Đặt fragment địa phương theo yêu cầu.
4. Kiểm tra cấu hình hiệu lực và chạy thử.
5. Kiểm tra hai timer; bật chúng nếu chưa bật.
6. Trong thời gian thực hành cho phép gián đoạn, thực hiện một lượt thật nếu cần.
7. Kiểm tra ứng dụng, log và yêu cầu reboot.
8. Sau lượt timer kế tiếp, thu thập journal để xác nhận hoạt động định kỳ.

Trả lời riêng:

- Vì sao có bốn nguồn trong mẫu dù yêu cầu tập trung vào bảo mật?
- Vì sao có mục ESM trong cấu hình nhưng máy không tự nhận được ESM?
- Chạy trực tiếp thành công chứng minh được gì và chưa chứng minh được gì?
- Nếu không có gói mới, cần những bằng chứng nào để vẫn chấp nhận cấu hình?
- Nếu dịch vụ restart dù reboot bị tắt, đó có nhất thiết là lỗi không?

### Gợi ý tự đối chiếu

- Kho gốc hỗ trợ phụ thuộc; kho bảo mật và các nguồn ESM tương ứng có vai trò khác với `-updates`. Danh sách cho phép không tạo quyền truy cập kho.
- Cần nhìn thấy cả chính sách APT và nguồn thực tế trong lượt chạy thử; không chỉ chụp một tệp vừa sửa.
- Lượt thủ công kiểm tra công cụ, còn journal sau timer kiểm tra đường kích hoạt tự động.
- Một máy đã cập nhật đầy đủ có thể không đổi gói nào. Chỉ mục hiện hành, nguồn đúng, chạy thử không lỗi và bằng chứng timer vẫn có giá trị.
- Restart dịch vụ khác reboot. Phải đối chiếu hành vi ứng dụng và chính sách gián đoạn đã chọn.
- Nếu có gói bị giữ lại, ghi rõ nguyên nhân và cách xử lý tiếp; không đánh dấu toàn hệ thống đã được vá chỉ vì lệnh kết thúc.

## 13. Checklist hoàn thành

- [ ] Có bản sao cấu hình và phương án phục hồi dữ liệu/dịch vụ.
- [ ] Nguồn APT đúng, xác thực được và nằm trong phạm vi hỗ trợ cần thiết.
- [ ] Hai khóa chu kỳ có giá trị mong muốn trong cấu hình hiệu lực.
- [ ] Không còn nguồn hoặc pattern cho phép rộng ngoài chủ đích.
- [ ] Chạy thử không báo lỗi chưa được giải thích.
- [ ] Hai timer có trạng thái và lịch tiếp theo hợp lý.
- [ ] Có bằng chứng lượt định kỳ, không chỉ lượt thủ công.
- [ ] Đã kiểm tra dịch vụ sau giao dịch có thay đổi.
- [ ] Có người xử lý gói bị giữ lại và reboot còn chờ.

**Điểm cốt lõi:** một cấu hình tốt phải trả lời được ba việc: máy được phép cập nhật gì, cơ chế tự động có thực sự chạy không, và bản vá đã được đưa vào vận hành mà dịch vụ vẫn khỏe chưa.

