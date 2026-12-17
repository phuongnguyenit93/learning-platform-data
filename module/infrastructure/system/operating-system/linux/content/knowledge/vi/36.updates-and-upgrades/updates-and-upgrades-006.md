# Cập nhật hoàn chỉnh bản hiện tại và kiểm tra sức khỏe hệ thống

## 1. Mục tiêu và phạm vi

Một đợt cập nhật chỉ hoàn tất khi gói phần mềm được cài đúng, máy khởi động bình thường và công việc của người dùng vẫn chạy. Dòng thông báo thành công của APT là một bằng chứng, không thay thế việc kiểm tra dịch vụ và ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt cập nhật chỉ mục, cập nhật gói trong bản phát hành hiện tại và nâng cấp sang bản Ubuntu khác.
- Kiểm tra điều kiện an toàn, xem trước thay đổi và áp dụng cập nhật có kiểm soát.
- Giải thích gói còn chờ, yêu cầu khởi động lại và trạng thái dịch vụ sau cập nhật.
- Lập biên bản kết luận: đạt, còn việc được hoãn có lý do, hoặc phải dừng để xử lý lỗi.

**Môi trường thực hành chuẩn:** máy ảo Ubuntu 24.04 LTS, mã `noble`, có quyền `sudo`, Internet và console của trình ảo hóa. Đây là mốc phòng lab, không phải khẳng định 24.04 là bản LTS mới nhất. Tài liệu Ubuntu trực tuyến có thể dùng ví dụ của bản mới hơn; không chép mã bản phát hành trong ví dụ đó vào máy `noble`. Trước khi áp dụng cho bản khác, kiểm tra `man apt`, `man apt-get` và ghi chú phát hành tương ứng. Giao diện APT có thể thay đổi giữa các phiên bản. [Nguồn: apt(8) cho Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/apt.8.html).

Bài này **không thực hiện chuyển bản phát hành**, không thay cấu hình Netplan và không đổi nhánh nhân Linux. Những thay đổi đó cần kế hoạch riêng, dù việc cập nhật và kiểm tra ở đây là bước chuẩn bị cần thiết cho chúng.

## 2. Hiểu đúng thế nào là cập nhật hoàn chỉnh

### 2.1. Ba thao tác dễ nhầm

| Thao tác | Tác dụng chính | Điều cần nhớ |
|---|---|---|
| `apt update` | Tải lại thông tin gói từ các nguồn đang cấu hình | Chưa cài phiên bản mới của các gói |
| `apt upgrade` | Cập nhật gói, có thể thêm phụ thuộc mới nhưng không gỡ gói đang cài | Có thể để lại thay đổi cần gỡ gói |
| `apt full-upgrade` | Giải quyết thay đổi phụ thuộc, có thể gỡ gói | Phải xem danh sách gỡ trước khi đồng ý |

Đây là ngữ nghĩa của `apt`; đừng đồng nhất mọi mặc định của nó với `apt-get`. Trong quy trình dưới đây, `apt-get dist-upgrade` được dùng để mô phỏng kế hoạch cập nhật đầy đủ. Với nguồn gói vẫn thuộc bản hiện tại, tên `dist-upgrade` không có nghĩa là tự chuyển Ubuntu 24.04 sang một bản Ubuntu khác. [Nguồn: APT apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html), [apt-get(8) trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

### 2.2. Bốn lớp cần kiểm chứng

```text
Nguồn gói đọc được và đúng bản phát hành
                  ↓
Cơ sở dữ liệu gói và phụ thuộc nhất quán
                  ↓
Phiên bản mới đã có hiệu lực trong tiến trình/nhân đang chạy
                  ↓
Dịch vụ, mạng và thao tác ứng dụng đạt kiểm thử
```

Trong bài này, “đầy đủ” luôn gắn với **nguồn gói, thời điểm và chính sách đã chọn**. Nó không đồng nghĩa với có phiên bản upstream mới nhất của mọi phần mềm. Một chương trình cài bằng Snap, một container hoặc ứng dụng cài thủ công cũng không được chứng nhận cập nhật chỉ vì APT không còn gì để làm.

## 3. Chuẩn bị an toàn trước khi thay đổi

### 3.1. Chỉ thực hành trên máy ảo dùng để thử

Tạo một VM riêng, chẳng hạn 2 vCPU, 4 GiB RAM và đĩa 30 GiB. Đây là cấu hình đề xuất cho bài lab, không phải công thức tính dung lượng cho mọi máy chủ. Không dùng VM chứa dữ liệu duy nhất hoặc đang phục vụ người khác.

Trước đợt cập nhật:

1. Tắt VM đúng cách và tạo snapshot có tên dễ nhận biết, ví dụ `before-current-release-update`.
2. Bật VM, đăng nhập và thử mở console khôi phục của trình ảo hóa.
3. Ghi lại dịch vụ hoặc thao tác cần kiểm tra sau cập nhật.
4. Nếu VM có dữ liệu quan trọng, giữ thêm bản sao ngoài VM. Snapshot nằm cùng nơi lưu trữ không phải bản sao lưu độc lập.

Với máy thật hoặc máy chủ sản xuất, cần cửa sổ bảo trì, nguồn điện ổn định, bản sao lưu đã kiểm tra khả năng khôi phục và đường truy cập ngoài SSH. Không suy ra khả năng hoàn tác từ việc APT có lưu lịch sử. APT không cung cấp một giao dịch đảo ngược toàn bộ hệ điều hành và dữ liệu ứng dụng.

### 3.2. Ghi trạng thái ban đầu

Chạy từng nhóm, đọc kết quả rồi mới tiếp tục:

```bash
cat /etc/os-release
uname -r
apt --version
uptime
free -h
df -h / /var /boot
df -i / /var /boot
```

Ghi `VERSION_ID`, `VERSION_CODENAME`, nhân đang chạy và các vùng đĩa còn trống. Nếu `/boot/efi` tồn tại và được mount riêng, kiểm tra thêm vùng đó. Nếu các đường dẫn cùng nằm trên một filesystem, chúng có thể cho kết quả trùng nhau.

- `df -h` giúp nhận ra thiếu dung lượng; `df -i` giúp phát hiện cạn inode dù còn dung lượng tính theo byte.
- So sánh dung lượng tải và dung lượng tăng thêm mà APT sẽ đề xuất với chỗ trống trên các filesystem liên quan. Còn phải dành khoảng dự phòng cho log, giải nén, initramfs và hoạt động của ứng dụng.
- Không đặt một ngưỡng kiểu “còn 1 GiB là luôn đủ”. Với `/boot` gần đầy hoặc lỗi I/O, dừng để xử lý trước.
- RAM dùng nhiều không tự chứng minh máy lỗi. Chú ý bộ nhớ khả dụng, swap và dấu hiệu tiến trình bị kết thúc do thiếu bộ nhớ.

Kiểm tra mạng và đồng hồ ở mức cơ bản:

```bash
ip -br address
ip route
timedatectl status
```

Không có default route có thể là chủ ý trên mạng biệt lập. Nhưng nếu VM phải ra Internet để lấy gói, cần chứng minh đường tới kho gói hoạt động. Một lần `ping` thất bại không đủ kết luận Internet hỏng; ICMP có thể bị chặn. Ở bước cập nhật chỉ mục, việc truy cập được các nguồn gói mới là phép kiểm tra sát mục tiêu hơn.

### 3.3. Chụp mốc sức khỏe ban đầu

```bash
systemctl is-system-running
systemctl --failed --no-pager
sudo journalctl -b -p err --no-pager
```

`running` cho biết systemd đã vận hành và không có unit thất bại; `degraded` cho biết có unit lỗi dù máy vẫn có thể sử dụng. Nếu thấy `starting`, chờ hệ thống khởi động xong rồi kiểm tra lại. [Nguồn: systemctl(1)](https://manpages.ubuntu.com/manpages/noble/man1/systemctl.1.html).

`journalctl -b` giới hạn vào lần khởi động hiện tại; `-p err` lấy mức lỗi và các mức nghiêm trọng hơn. Việc lọc này có thể bỏ qua cảnh báo hữu ích, nên mở rộng log theo dịch vụ khi có triệu chứng. [Nguồn: journalctl(1)](https://manpages.ubuntu.com/manpages/noble/man1/journalctl.1.html).

Ghi các lỗi có sẵn để tránh quy mọi lỗi sau đó cho bản cập nhật. Nếu một dịch vụ quan trọng đã hỏng từ trước, xử lý hoặc giải thích rõ trước khi dùng VM làm mốc so sánh. Không chạy `reset-failed` chỉ để làm danh sách trông sạch.

## 4. Kiểm tra nền tảng quản lý gói

### 4.1. Không chạy hai trình quản lý gói cùng lúc

Đóng cửa sổ trình cập nhật đồ họa nếu nó đang thực hiện thao tác. Xem các tác vụ tự động:

```bash
systemctl list-timers 'apt-daily*' --all --no-pager
systemctl status apt-daily.service apt-daily-upgrade.service --no-pager
```

Timer được cấu hình không đồng nghĩa đang cài gói. Nếu APT báo khóa đang do tiến trình khác giữ, đọc thông báo và chờ tác vụ hợp lệ hoàn tất. Trạng thái unit `inactive` giữa hai lần chạy có thể hoàn toàn bình thường. [Nguồn: Ubuntu Automatic updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Không xóa file khóa, không `kill -9` tiến trình `dpkg`, và không tắt cập nhật bảo mật lâu dài để “sửa” lỗi khóa. Nếu tác vụ thực sự mắc kẹt, giữ nguyên bằng chứng và chẩn đoán riêng trước khi tiếp tục.

### 4.2. Kiểm tra cơ sở dữ liệu và gói bị giữ

```bash
sudo dpkg --audit
sudo apt-get check
apt-mark showhold
```

- `dpkg --audit` tìm trạng thái gói chưa hoàn chỉnh hoặc bất thường về dữ liệu quản lý gói. Không có đầu ra là dấu hiệu thuận lợi, không phải kiểm định toàn bộ hệ thống.
- `apt-get check` kiểm tra phụ thuộc hỏng.
- `apt-mark showhold` liệt kê gói được đánh dấu giữ lại. Danh sách rỗng không loại trừ nguyên nhân trì hoãn khác.

Nguồn: [dpkg(1)](https://manpages.ubuntu.com/manpages/noble/man1/dpkg.1.html), [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html), [apt-mark(8)](https://manpages.ubuntu.com/manpages/noble/man8/apt-mark.8.html).

Một gói `hold` có thể bảo vệ tính tương thích của ứng dụng. Trước khi bỏ giữ, phải biết ai đặt, vì sao đặt và bản mới đã được thử chưa. Không bỏ giữ hàng loạt để ép bộ đếm về 0.

Nếu một lần cài trước bị ngắt và thông báo chỉ rõ còn gói chưa cấu hình, sau khi bảo đảm không còn trình quản lý gói khác chạy, có thể xử lý trên VM:

```bash
sudo dpkg --configure -a
```

Lệnh này **thực sự chạy cấu hình gói**, không phải kiểm tra chỉ đọc. Nếu thất bại, đọc lỗi đầu tiên và log, không chạy lặp vô hạn. Khi lỗi là phụ thuộc hỏng, xem trước phương án sửa:

```bash
sudo apt-get -s --fix-broken install
```

Chỉ khi phương án hợp lý mới thực thi cùng lệnh nhưng bỏ `-s`, sau đó chạy lại các phép kiểm tra. Mục đích là khôi phục tính nhất quán, không chấp nhận mọi đề xuất gỡ bỏ. [Nguồn: dpkg về configure](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html), [APT về fix-broken và simulation](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

## 5. Làm mới chỉ mục và xem kế hoạch cập nhật

### 5.1. Làm mới chỉ mục theo chế độ phát hiện lỗi nghiêm ngặt

```bash
sudo apt-get --error-on=any update
```

Tùy chọn này làm tác vụ cập nhật thất bại khi có bất kỳ lỗi nào, kể cả lỗi tạm thời. Nếu lệnh thất bại, dừng trước bước cài gói. [Nguồn: tùy chọn error-on của apt-get](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

Đọc toàn bộ đầu ra. Cảnh báo dùng lại chỉ mục cũ, lỗi DNS, TLS, chữ ký hoặc kho không có Release file đều cần điều tra. Không chỉ nhìn dòng cuối hoặc số lượng gói có thể nâng cấp.

Các câu hỏi chẩn đoán nên theo thứ tự:

1. Đồng hồ máy có đúng không?
2. Máy có phân giải được tên và kết nối tới đúng kho không?
3. Nguồn đó có phục vụ đúng bản Ubuntu hiện tại không?
4. Nguồn bên thứ ba có được tin cậy và còn được duy trì không?

Không dùng tùy chọn cho phép kho không xác thực, không tắt kiểm tra chữ ký, và không thay chuỗi `noble` bằng mã bản mới chỉ để hết lỗi. Cập nhật bản hiện tại phải giữ ranh giới bản phát hành đã xác định.

### 5.2. Xem trước thay đổi đầy đủ

```bash
apt list --upgradable
sudo apt-get -s dist-upgrade
```

`-s` mô phỏng phương án tại thời điểm chạy, không cài gói. Thao tác thật vẫn cần xem lại vì chỉ mục hoặc trạng thái máy có thể đã thay đổi. [Nguồn: apt-get simulation](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Trước khi đồng ý, trả lời được:

| Cần xem | Câu hỏi ra quyết định |
|---|---|
| Gói nâng cấp | Có ảnh hưởng nhân, thư viện nền, SSH hoặc ứng dụng chính không? |
| Gói mới | Đây có phải phụ thuộc hoặc nhân mới hợp lý không? |
| Gói bị gỡ | Vì sao bị gỡ? Sau đó còn dịch vụ, trình điều khiển và gói nền cần thiết không? |
| Dung lượng | Đủ cho cả tải về và thao tác cài đặt trên từng filesystem liên quan không? |
| Gói còn chờ | Do chính sách có chủ ý, phased updates hay phụ thuộc chưa giải quyết? |

**Điểm dừng:** phương án gỡ dịch vụ truy cập từ xa đang cần dùng, gỡ hàng loạt gói desktop, gỡ meta-package nhân ngoài dự kiến hoặc gỡ ứng dụng nghiệp vụ chưa có giải thích. Chọn không tiếp tục rồi điều tra; không đánh giá độ an toàn chỉ từ số gói gỡ ít hay nhiều.

### 5.3. Phân biệt các nguyên nhân còn chờ

`kept back` hoặc `not upgraded` không tự đồng nghĩa với gói hỏng:

- **Hold:** xem `apt-mark showhold` và lý do giữ.
- **Phased updates:** bản cập nhật được triển khai từng phần; có thể xem thông tin qua `apt policy TEN_GOI`, thay `TEN_GOI` bằng tên thực tế. Giữ cơ chế mặc định khi cập nhật thường kỳ; không ép cài riêng chỉ để xóa thông báo. [Nguồn: Ubuntu phased updates](https://ubuntu.com/server/docs/explanation/software/about-apt-upgrade-and-phased-updates/).
- **Phụ thuộc hoặc chính sách nguồn:** so sánh phương án mô phỏng, phiên bản và nguồn trong `apt policy TEN_GOI`. Không kết luận mọi gói chờ đều do phasing.

Có hai tiêu chuẩn kết luận khác nhau:

1. **Bảo trì thường kỳ:** có thể ghi nhận gói đang chờ phasing như một việc hoãn đã xác minh, thay vì thay chính sách mặc định.
2. **Ngay trước nâng cấp sang bản Ubuntu khác:** hướng dẫn Ubuntu yêu cầu cập nhật đầy đủ bản hiện tại; gói phased còn chờ có thể chặn bước chuyển bản. Hướng dẫn đưa ra tùy chọn một lần `APT::Get::Always-Include-Phased-Updates=true`. Đây là ngoại lệ theo kế hoạch nâng cấp, không phải cấu hình nên bật vĩnh viễn. [Nguồn: Ubuntu pre-upgrade checklist](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/).

Nếu mục tiêu của đợt bảo trì là chuẩn bị chuyển bản và đã chấp nhận ngoại lệ đó, xem trước riêng:

```bash
sudo apt-get -s -o APT::Get::Always-Include-Phased-Updates=true dist-upgrade
```

Chỉ sau khi duyệt toàn bộ thay đổi mới thực thi phương án tương ứng bằng cách bỏ `-s`. Không làm nhánh này chỉ vì bài tập yêu cầu bộ đếm đẹp. Nếu vẫn còn hold hoặc xung đột chưa xử lý, chưa được kết luận sẵn sàng chuyển bản.

## 6. Áp dụng cập nhật trong bản hiện tại

Sau khi tất cả điều kiện trước đó đạt:

```bash
sudo apt full-upgrade
```

Không thêm `-y` trong bài thực hành. Đọc lại tóm tắt cuối cùng và chỉ xác nhận khi nó phù hợp với kế hoạch đã duyệt. Không cần chạy cả `apt upgrade` rồi `apt full-upgrade` theo thói quen; ở đây đã chọn phương án đầy đủ sau mô phỏng.

Trong lúc cập nhật:

- Giữ VM bật và theo dõi console. Không đóng máy, ngắt nguồn hoặc khởi động lại khi `dpkg` còn làm việc.
- Nếu được hỏi về file cấu hình đã sửa, xem khác biệt và quyết định theo cấu hình cần bảo toàn. Không tự động thay tất cả bằng bản của nhà cung cấp.
- Ghi lại gói hoặc dịch vụ báo lỗi; giữ thông báo gốc để điều tra.
- Chuẩn bị cho gián đoạn dịch vụ ngay trong lúc cập nhật, không chỉ khi reboot.

Trên Ubuntu 24.04, `needrestart` thay đổi hành vi để mặc định tự khởi động lại các dịch vụ bị ảnh hưởng, với những ngoại lệ cấu hình. Vì vậy không nên dựa vào kinh nghiệm từ bản Ubuntu cũ rằng “chưa reboot thì dịch vụ chưa bị động tới”. [Nguồn: thay đổi needrestart của Ubuntu 24.04](https://discourse.ubuntu.com/t/needrestart-changes-in-ubuntu-24-04-service-restarts/44671).

Đọc lịch sử của đợt vừa chạy:

```bash
sudo tail -n 80 /var/log/apt/history.log
sudo tail -n 80 /var/log/apt/term.log
sudo tail -n 80 /var/log/dpkg.log
```

Số dòng 80 chỉ là cửa sổ xem ban đầu; một đợt lớn có thể cần xem thêm. Đối chiếu thời gian, lệnh và tên gói thay vì coi bất kỳ lỗi lịch sử nào cũng thuộc đợt mới. Log xoay vòng cũ có thể nằm ở tệp khác. Ubuntu ghi hoạt động quản lý gói vào log để hỗ trợ chẩn đoán. [Nguồn: Ubuntu package management](https://ubuntu.com/server/docs/package-management/).

Sau khi tác vụ kết thúc, chạy lại:

```bash
sudo dpkg --audit
sudo apt-get check
sudo apt-get -s dist-upgrade
```

Nếu có lỗi, chưa chuyển sang bước khởi động lại như thể cập nhật đã thành công. Riêng máy có sự cố nghiêm trọng cần reboot để cứu hệ thống phải có quyết định phục hồi riêng qua console, không áp dụng máy móc quy trình thông thường.

## 7. Khởi động lại có kiểm soát

### 7.1. Kiểm tra yêu cầu

```bash
if [ -e /run/reboot-required ]; then
    echo 'Can khoi dong lai'
    if [ -r /run/reboot-required.pkgs ]; then
        cat /run/reboot-required.pkgs
    fi
else
    echo 'Khong co co yeu cau reboot cua Ubuntu'
fi
```

Sự hiện diện của `/run/reboot-required` là tín hiệu cần reboot trong quy trình Ubuntu. Không có cờ không chứng minh tất cả ứng dụng đã nạp mã mới. Đừng xóa cờ để coi như đã hoàn tất. [Nguồn: Ubuntu về reboot trước chuyển bản](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/).

Nhân vừa cài trên đĩa chưa thay thế nhân đang chạy; `uname -r` chỉ báo nhân của lần boot hiện tại. Trong lab này, thực hiện một lần reboot sau đợt cập nhật thành công để kiểm tra cả đường khởi động, kể cả khi không thấy cờ yêu cầu. Đây là lựa chọn kiểm thử của bài lab, không phải quy tắc phải reboot sau mọi lần cập nhật.

### 7.2. Thực hiện và xác nhận máy quay lại

Đảm bảo không có giao dịch APT/Snap đang chạy, lưu công việc và biết cách mở console, sau đó:

```bash
sudo systemctl reboot
```

Chờ VM quay lại rồi đăng nhập mới. Nếu dùng SSH, kết nối cũ bị ngắt là bình thường; cần kiểm chứng mở được một kết nối mới. Nếu không vào được qua mạng, dùng console để phân biệt máy chưa boot, mạng lỗi hay dịch vụ SSH lỗi.

Nếu VM không khởi động hoặc kiểm thử hỏng nặng, giữ lại thông báo lỗi trước khi khôi phục snapshot. Khôi phục snapshot có thể làm mất các thay đổi dữ liệu sau thời điểm chụp; với VM thực hành không dữ liệu quan trọng, đây là phương án phục hồi rõ ràng hơn việc thử hạ hàng loạt gói.

## 8. Kiểm tra sức khỏe sau cập nhật

### 8.1. Các tầng kiểm tra và bằng chứng

| Tầng | Kiểm tra | Điều kiện kết luận |
|---|---|---|
| Danh tính | `cat /etc/os-release`, `uname -r`, `uptime` | Vẫn đúng bản Ubuntu; đã boot lại khi có kế hoạch; nhân phù hợp với thay đổi đã cài |
| Gói | Audit, kiểm tra phụ thuộc, mô phỏng lại | Không có trạng thái dở dang; mọi gói còn chờ được giải thích |
| Tài nguyên | `df -h`, `df -i`, `free -h` | Không cạn đĩa/inode hoặc xuất hiện suy giảm tài nguyên bất thường |
| Dịch vụ | `systemctl --failed`, trạng thái dịch vụ chính | Không có thất bại mới chưa xử lý |
| Log | Journal của lần boot mới | Lỗi mới được phân loại và xử lý, không chỉ đếm số dòng |
| Người dùng | Thao tác ứng dụng hoặc đăng nhập mới | Công việc thật hoàn thành như mốc ban đầu |

Tập lệnh kiểm tra tối thiểu, chạy từng lệnh và giữ đầu ra:

```bash
cat /etc/os-release
uname -r
uptime
sudo dpkg --audit
sudo apt-get check
systemctl is-system-running
systemctl --failed --no-pager
sudo journalctl -b -p err --no-pager
df -h / /var /boot
df -i / /var /boot
free -h
```

Nếu đã cài nhân mới mà máy vẫn chạy nhân cũ, kiểm tra lựa chọn khởi động và loại nhân đang sử dụng; không tự gỡ nhân cũ trước khi hiểu nguyên nhân. Máy có HWE, nhân OEM hoặc nhân cloud có thể khác máy dùng nhân generic. Không dự đoán chuỗi `uname -r` chính xác từ mỗi số phiên bản Ubuntu.

### 8.2. Kiểm thử dịch vụ và ứng dụng

Ví dụ VM đã có OpenSSH Server trước bài học:

```bash
systemctl status ssh.service --no-pager
sudo journalctl -u ssh.service -b --no-pager
```

Nếu dịch vụ dùng socket activation, xem thêm `ssh.socket`; không chỉ dựa vào việc `ssh.service` đang inactive. Từ máy quản trị, thử đăng nhập SSH bằng một phiên mới. `active` của unit chỉ là kiểm tra một tầng; đăng nhập thật kiểm tra thêm mạng, listener và xác thực.

Với máy trạm, thử đăng nhập giao diện, mạng và ứng dụng thường dùng. Với máy chủ web, thử một yêu cầu có nội dung mong đợi từ phía khách hàng. Với cơ sở dữ liệu, dùng tài khoản thử nghiệm và phép đọc phù hợp. Không dùng một thao tác có khả năng sửa dữ liệu thật chỉ để chứng minh hệ thống “sống”.

Nếu kiểm thử hỏng, ghi rõ lần đầu xảy ra, đầu ra và khác biệt so với trước cập nhật. Một lỗi thiết bị ảo đã có từ trước có mức độ khác lỗi mất mạng mới xuất hiện sau reboot; cả hai đều cần được ghi nhận đúng, không bị xóa cho đẹp báo cáo.

### 8.3. Bao quát Snap nếu có dùng

APT không cập nhật các ứng dụng Snap. Trên VM có Snap:

```bash
snap list
snap refresh --list
snap changes
```

Nếu đã duyệt việc cập nhật Snap trong cửa sổ bảo trì, chạy riêng:

```bash
sudo snap refresh
```

Kiểm tra `snap changes`; với một thay đổi lỗi, dùng `snap tasks ID` và thay `ID` bằng mã thực tế để xem chi tiết. Không đổi channel chỉ để lấy bản mới hơn. Nếu không cài Snap, ghi “không áp dụng”; không cần cài thêm chỉ để làm bài. [Nguồn: Snap Manage updates](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Tương tự, ghi rõ container hoặc ứng dụng cài thủ công nào nằm ngoài phạm vi bảo trì. Chúng cần quy trình của chính ứng dụng, không được gộp vào kết luận của APT.

## 9. Dọn dẹp và điều kiện kết thúc

Dọn gói thừa không phải tiêu chí bắt buộc để chứng nhận cập nhật thành công. Nếu cần dọn, chỉ xem trước sau khi VM đã boot và đạt kiểm thử:

```bash
sudo apt-get -s autoremove
```

Đọc danh sách rồi mới cân nhắc thực thi. Không xóa thủ công nội dung `/boot`, không xóa nhân đang chạy và không vội mất phương án boot dự phòng vừa dùng được. `autoremove` xác định gói không còn cần theo quan hệ phụ thuộc, không biết toàn bộ nhu cầu phục hồi của người quản trị. [Nguồn: APT về autoremove](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

Chốt đợt bảo trì bằng các điều kiện sau:

- [ ] Làm mới chỉ mục thành công từ các nguồn cần dùng, đúng bản Ubuntu.
- [ ] Không còn gói cấu hình dở dang hoặc lỗi phụ thuộc.
- [ ] Đã duyệt gói được thêm, nâng cấp và gỡ; không có thay đổi ngoài dự kiến.
- [ ] Mọi gói còn chờ được phân loại, có lý do và bước tiếp theo.
- [ ] Đã thực hiện reboot/restart cần thiết; không còn chỉ dựa vào phiên bản nằm trên đĩa.
- [ ] Mạng, dịch vụ và kiểm thử ứng dụng đạt sau khi máy quay lại.
- [ ] Có bản ghi kết quả và phương án phục hồi còn dùng được.

Mẫu biên bản ngắn:

```text
May / thoi diem bao tri:
Ubuntu / codename truoc va sau:
Nhan dang chay truoc va sau:
Snapshot / ban sao luu:
Phuong an cap nhat da duyet:
Ket qua APT / dpkg:
Goi con cho va ly do:
Reboot / restart da thuc hien:
Dich vu va thao tac nguoi dung da thu:
Loi moi / loi da co tu truoc:
Snap / ung dung ngoai APT:
Ket luan: DAT / CON VIEC HOAN / KHONG DAT
Buoc tiep theo:
```

Nếu còn phased updates đã xác minh, có thể kết luận bảo trì thường kỳ đạt với việc hoãn được ghi rõ. Không dùng cùng bản ghi đó để tuyên bố “đã cài mọi cập nhật, sẵn sàng chuyển bản” khi điều kiện của quy trình chuyển bản chưa đạt.

## 10. Bài thực hành và tự đối chiếu

### 10.1. Đề thực hành

Trên VM Ubuntu 24.04 LTS dùng để thử, không có dữ liệu quan trọng:

1. Tạo snapshot trước thay đổi và ghi lại cách quay về snapshot.
2. Ghi bản Ubuntu, nhân, dung lượng, trạng thái unit lỗi và một thao tác người dùng trước cập nhật.
3. Kiểm tra audit, phụ thuộc và hold. Nếu phát hiện lỗi, dừng và ghi bằng chứng.
4. Làm mới chỉ mục nghiêm ngặt. Xem trước cập nhật đầy đủ và giải thích mọi gói sẽ bị gỡ.
5. Chỉ thực thi khi kế hoạch hợp lý; ghi kết quả và gói còn chờ.
6. Sau khi cập nhật thành công, reboot VM và lặp lại kiểm tra sức khỏe.
7. Kiểm tra riêng Snap nếu có; nộp biên bản theo mẫu mục 9.

Không yêu cầu một số lượng gói nâng cấp cố định. Một VM mới cập nhật có thể không còn gói mới; vẫn có thể hoàn thành bài bằng quy trình kiểm chứng. Không thêm kho thử nghiệm để tạo ra thay đổi giả.

### 10.2. Tình huống ra quyết định

Các tình huống dưới đây độc lập, chỉ là dữ kiện học tập, không phải đầu ra đã đo trên VM của bạn:

| Tình huống | Dữ kiện |
|---|---|
| A | Chỉ mục cập nhật thành công; audit sạch; mô phỏng đề xuất gỡ gói cung cấp dịch vụ truy cập từ xa mà bạn đang cần |
| B | Cập nhật xong; không còn gói được đề xuất theo chính sách hiện tại; vẫn tồn tại `/run/reboot-required` |
| C | Không có hold; nguồn hợp lệ; thông tin policy xác nhận gói còn chờ do phasing; mục tiêu chỉ là bảo trì thường kỳ |
| D | APT thành công, máy boot được, nhưng thao tác người dùng sau cập nhật thất bại |

Với mỗi tình huống, chọn: tiếp tục, dừng kiểm tra, hoặc chưa được kết luận hoàn thành. Nêu bằng chứng cần thêm.

### 10.3. Tự đối chiếu

- **A:** dừng trước cài đặt. Làm rõ vì sao gói bị gỡ và dịch vụ sẽ được cung cấp bằng gì; phải có đường truy cập khôi phục. Một kế hoạch giải được phụ thuộc vẫn có thể không phù hợp nhu cầu vận hành.
- **B:** chưa hoàn tất việc đưa bản cập nhật vào sử dụng. Bảo đảm giao dịch đã kết thúc, thực hiện reboot theo kế hoạch rồi kiểm tra lại hệ thống và ứng dụng.
- **C:** không ép cập nhật chỉ để xóa dòng còn chờ. Ghi việc hoãn do phasing, giữ cơ chế mặc định và kiểm tra lại ở đợt sau. Nếu đổi mục tiêu sang chuyển bản, phải xét điều kiện chặt hơn.
- **D:** chưa đạt. So sánh log và mốc trước cập nhật, xác định phạm vi ảnh hưởng, sửa hoặc phục hồi VM theo kế hoạch. Thành công của APT không phủ định lỗi ứng dụng.

## 11. Ghi nhớ

Quy trình đáng tin cậy là: **chuẩn bị phục hồi → ghi mốc ban đầu → kiểm tra gói và nguồn → xem trước → cập nhật → khởi động lại khi cần → kiểm thử thực tế → ghi kết luận**. Đừng chuyển sang nâng cấp LTS khi vẫn chưa biết vì sao máy hiện tại có gói hỏng, lỗi dịch vụ hoặc kiểm thử thất bại.

