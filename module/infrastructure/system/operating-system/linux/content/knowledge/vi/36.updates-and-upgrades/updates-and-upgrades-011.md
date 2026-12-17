# Kiểm tra kernel, mạng, SSH, dữ liệu và dịch vụ sau nâng cấp LTS

## 1. Mục tiêu và phạm vi

Một máy khởi động được sau nâng cấp chưa chắc đã sẵn sàng phục vụ. Có thể kernel mới chạy nhưng driver mạng thiếu, SSH cũ vẫn giữ kết nối trong khi kết nối mới thất bại, hoặc ứng dụng ghi nhầm vào thư mục trên phân vùng gốc vì ổ dữ liệu chưa được mount.

Bài này thuộc chương **Cập nhật và nâng cấp** của module **OPERATING_SYSTEM_LINUX**. Môi trường thực hành là Ubuntu; trọng tâm là xác minh hệ thống sau khi nâng cấp sang một bản LTS đã được chọn, không phải thực hiện lại quy trình nâng cấp. Ví dụ dùng máy ảo Ubuntu Server nâng từ 22.04 LTS lên 24.04 LTS. Đây là cặp phiên bản minh họa, không hàm ý 24.04 luôn là bản LTS mới nhất hay mọi máy đều dùng cùng phiên bản kernel.

Sau bài học, bạn có thể:

- Tách biệt phiên bản hệ điều hành, kernel đã cài và kernel đang chạy.
- Kiểm tra mạng và SSH từ cả phía máy chủ lẫn máy khách.
- Xác nhận đúng nguồn dữ liệu, quyền truy cập và chức năng ứng dụng.
- Đưa ra kết luận có bằng chứng: được mở lưu lượng, tiếp tục cách ly để sửa, hoặc kích hoạt phương án phục hồi.

Theo hướng dẫn nâng cấp Ubuntu Server, lần reboot cuối là một phần của việc hoàn tất nâng cấp. Vì vậy, kết quả kiểm tra trước reboot không thay thế cho kiểm tra sau reboot. [Tài liệu nâng cấp Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

## 2. Điều kiện thực hành và nguyên tắc an toàn

Chỉ chạy các ví dụ trên máy bạn được phép quản trị. Ưu tiên bản sao máy ảo trong mạng lab cô lập, có console của hypervisor và bản sao lưu đã thử khôi phục. Trên máy sản xuất, việc mở lưu lượng, sửa mạng, restart dịch vụ, reboot hay phục hồi phải theo phạm vi và cửa sổ bảo trì đã được phê duyệt.

Các lệnh quan sát trong bài không chủ động sửa cấu hình. Một số lệnh cần `sudo` để đọc đủ log hoặc thông tin tiến trình. Chúng vẫn có thể tạo bản ghi xác thực và truy cập. Những thao tác ghi thử hoặc áp dụng cấu hình được đánh dấu riêng; không chạy chỉ vì một lệnh kiểm tra báo lỗi.

Trước khi nghiệm thu cần có hồ sơ chuẩn trước nâng cấp, gọi là **baseline**:

| Nhóm | Dữ liệu cần đối chiếu |
| --- | --- |
| Hệ điều hành | Bản LTS đích, kiến trúc, nhánh kernel/flavour dự kiến |
| Mạng | Interface/MAC, địa chỉ, route, DNS, VLAN/bond/VPN nếu có |
| Truy cập | Tài khoản quản trị, cách xác thực, cổng SSH, fingerprint host key |
| Lưu trữ | UUID/nguồn volume, mount point, quyền, dung lượng, tập dữ liệu kiểm chứng |
| Ứng dụng | Unit, cổng, phụ thuộc, endpoint, ca nghiệp vụ và ngưỡng chấp nhận |
| Phục hồi | Bản backup nhất quán, vị trí lưu, cách truy cập console, người quyết định |

Nếu thiếu baseline, vẫn thu thập trạng thái hiện tại nhưng ghi rõ phần nào **chưa xác minh**. Không tự coi một cấu hình bất kỳ là đúng chỉ vì không biết cấu hình cũ.

Phân loại mỗi mục thành `PASS`, `FAIL`, `CHƯA XÁC MINH` hoặc `KHÔNG ÁP DỤNG` kèm lý do. Một mục bắt buộc chưa xác minh cũng ngăn nghiệm thu, dù chưa thấy lỗi.

## 3. Xác nhận đang kiểm tra đúng máy và đúng lần boot

Chạy tại console hoặc phiên quản trị được xác thực:

```bash
hostnamectl
cat /etc/os-release
uname -r
uname -m
uptime -s
cat /proc/sys/kernel/random/boot_id
```

Ghi lại hostname, địa chỉ quản trị, thời điểm, `VERSION_ID`, `VERSION_CODENAME`, kernel và boot ID trong biên bản. Trong lab 22.04 → 24.04, hệ điều hành đích phải là Ubuntu 24.04 với codename `noble`; số point release có thể thay đổi theo thời điểm cập nhật.

`/etc/os-release` mô tả bản hệ điều hành, còn `uname -r` cho biết kernel **đang chạy**. Chuỗi kernel có cả ABI và flavour; không chọn kernel đúng chỉ bằng cách so số phiên bản lớn nhất. Máy cloud có thể dùng flavour khác máy generic. [Cấu trúc gói kernel Ubuntu](https://ubuntu.com/kernel/docs/reference/ubuntu-kernel-source-packaging/).

Kiểm tra cờ yêu cầu reboot nếu có:

```bash
if [ -e /run/reboot-required ]; then
    cat /run/reboot-required
    if [ -f /run/reboot-required.pkgs ]; then
        cat /run/reboot-required.pkgs
    fi
fi
```

Không có cờ này không chứng minh mọi dịch vụ đã khỏe. Nếu xuất hiện yêu cầu reboot mới, tìm nguyên nhân, thống nhất lần reboot tiếp theo rồi kiểm tra lại toàn bộ hạng mục liên quan. Không reboot máy từ xa khi chưa có đường console dự phòng.

### 3.1. Kiểm tra tình trạng gói trước khi sửa lỗi dịch vụ

```bash
sudo dpkg --audit
sudo apt-get check
apt-mark showhold
apt list --upgradable
```

`dpkg --audit` tìm trạng thái cài đặt chưa hoàn chỉnh hoặc thông tin gói không hợp lệ; `apt-get check` kiểm tra phụ thuộc hỏng và cập nhật cache nội bộ của APT, không phải lệnh sửa tự động. Danh sách nâng cấp dùng metadata hiện có; nếu metadata cũ, kết quả chưa đủ để kết luận đã cập nhật đầy đủ. [dpkg trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/dpkg.1.html), [APT trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

Xem riêng các gói giữ lại và thay đổi của đợt nâng cấp:

```bash
sudo less /var/log/dist-upgrade/main.log
sudo less /var/log/dist-upgrade/apt.log
sudo less /var/log/apt/history.log
```

File có thể đã được xoay vòng hoặc không tồn tại trong ảnh máy hiện tại. Khi đó ghi nhận khoảng trống bằng chứng, không dựng lại nội dung log. Không chia sẻ log chưa loại bỏ thông tin riêng tư.

Nếu cần làm mới danh mục gói, chỉ chạy `sudo apt update` khi đã được phép dùng các repository cấu hình trên máy. Kiểm tra lỗi chữ ký, suite và nguồn gói. Nguồn APT có thể nằm trong cả `.list` và `.sources`; không thay codename hàng loạt hoặc bật lại PPA cũ để làm mất thông báo lỗi. Ubuntu có thể vô hiệu hóa nguồn bên thứ ba trong nâng cấp; phải xác minh nguồn đó hỗ trợ bản đích trước khi dùng lại.

Không chạy ngay `dpkg --configure -a`, `apt --fix-broken install`, `full-upgrade` hoặc `autoremove` như một phần của kiểm tra. Đây là thay đổi hệ thống. Đọc lỗi, xem phương án dự kiến và phê duyệt sửa chữa trước; giữ kernel dự phòng cho đến khi nghiệm thu xong.

## 4. Kernel, driver và tình trạng boot

### 4.1. Đối chiếu kernel đang chạy với kernel đã cài

```bash
uname -r
dpkg -l 'linux-image*'
ls -ld "/lib/modules/$(uname -r)"
lsmod
```

Trong `dpkg -l`, chú ý trạng thái `ii` của gói đã cài; dòng có tên gói không đồng nghĩa kernel đó đang chạy. Đối chiếu kernel hiện tại với kế hoạch GA/HWE/OEM hoặc kernel cloud của chính máy. Nếu không dùng gói `linux-image` theo cách này, ví dụ container dùng chung kernel host, cần cách kiểm tra riêng và không tuyên bố đã kiểm thử boot của host từ bên trong container.

Chỉ khi máy có DKMS hoặc Secure Boot và công cụ tương ứng đã cài, kiểm tra thêm:

```bash
dkms status
mokutil --sb-state
```

DKMS hỗ trợ các module bổ sung qua thay đổi kernel; trạng thái của module phải khớp kernel hiện tại. Chỉ module mà máy thực sự cần mới là điều kiện nghiệm thu. Không cài thêm DKMS chỉ để lệnh tồn tại, không tắt Secure Boot để che lỗi module. [Thuật ngữ kernel Ubuntu](https://ubuntu.com/kernel/docs/reference/glossary/).

### 4.2. Đọc lỗi của lần boot hiện tại

```bash
sudo journalctl -k -b --no-pager
sudo journalctl -b -p err --no-pager
sudo journalctl --list-boots
```

`-b` giới hạn lần boot hiện tại; `-k` tập trung log kernel; mức `err` không bao gồm toàn bộ cảnh báo. Nếu cần so sánh, dùng `sudo journalctl -b -1` khi journal của boot trước còn lưu. Không có log boot trước không có nghĩa boot trước không lỗi. [System logging của Ubuntu](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging/).

Tìm tương quan giữa lỗi và chức năng: driver NIC không khởi tạo, thiết bị lưu trữ biến mất, lỗi I/O, filesystem chuyển read-only, module bị từ chối hoặc thiết bị tăng tốc không dùng được. Trên máy trạm cần kiểm tra thêm đồ họa, Wi-Fi, âm thanh và suspend/resume theo nhu cầu; trên máy chủ ưu tiên NIC, storage và phần cứng phục vụ workload.

**Điều kiện đạt:** kernel thuộc nhánh được duyệt, thiết bị bắt buộc dùng được, không có lỗi mới chưa giải thích ảnh hưởng an toàn hoặc dịch vụ. Một dòng cảnh báo đã có trước nâng cấp có thể được chấp nhận khi có bằng chứng và người chịu trách nhiệm, không phải bằng cách xóa log.

## 5. Mạng: kiểm tra theo từng lớp

Đừng bắt đầu bằng sửa Netplan. Trước hết xác định lỗi nằm ở link, địa chỉ, route, DNS hay kết nối ứng dụng.

```bash
ip -br link
ip -br address
ip route show
ip -6 route show
resolvectl status
```

Đối chiếu interface/MAC, địa chỉ, prefix, default route và DNS với baseline. `UP` chưa đủ chứng minh đường truyền hoạt động. Nếu hệ thống không dùng `systemd-resolved`, `resolvectl` có thể không áp dụng; kiểm tra resolver thực tế của máy. Ubuntu dùng Netplan để mô tả mạng, còn renderer có thể là `systemd-networkd` hoặc NetworkManager. [Cấu hình mạng Ubuntu](https://ubuntu.com/os/docs/latest/explanation/networking/configuring-networks/).

Với hệ thống dùng Netplan, có thể đọc cấu hình hợp nhất bằng `sudo netplan get` nếu phiên bản cài hỗ trợ. Cấu hình có thể chứa bí mật Wi-Fi; không đưa nguyên đầu ra vào báo cáo công khai. Kiểm tra trạng thái đúng backend, không yêu cầu cả hai backend đều chạy.

Ví dụ lab đã được cấp mạng `10.77.0.0/24`, gateway `10.77.0.1`, máy dịch vụ `10.77.0.20`, tên `app.lab.test`:

```bash
ip route get 10.77.0.1
ping -c 3 -W 2 10.77.0.1
getent ahosts app.lab.test
```

Các địa chỉ chỉ dùng trong lab được cấu hình sẵn. Không gửi kiểm tra vào mạng khác khi chưa được phép. `getent` đi qua cơ chế phân giải tên của hệ thống, có thể nhận kết quả từ `/etc/hosts`; nó không tự chứng minh truy vấn DNS thành công. Khi dùng resolved, bổ sung `resolvectl query app.lab.test` và xem DNS/link được dùng. Kiểm tra cả IPv6 nếu đó là đường được ứng dụng sử dụng.

| Quan sát | Nhánh cần điều tra |
| --- | --- |
| Interface hoặc carrier mất | NIC, driver, kết nối ảo/vật lý, cấu hình backend |
| Có IP nhưng chọn sai route | Gateway, metric, policy routing, VPN |
| Truy cập bằng IP được nhưng tên sai | Resolver, DNS server, search domain hoặc hosts |
| TCP nội bộ được, máy khách không tới | Listen address, firewall, ACL, route hoặc load balancer |
| ICMP không trả lời nhưng TCP đúng vẫn được | Có thể ICMP bị lọc; chưa đủ kết luận mạng hỏng |

### 5.1. Nếu phải sửa Netplan

Đây là bước **thay đổi**, chỉ thực hiện sau khi xác định lỗi và có quyền sửa. Có console, bản sao cấu hình trước sửa và phương án khôi phục. `sudo netplan generate` tạo cấu hình backend để phát hiện một số lỗi, không chứng minh mạng sẽ hoạt động. Khi đã chuẩn bị đầy đủ, có thể thử:

```bash
sudo netplan try --timeout 120
```

Chỉ xác nhận trong thời hạn khi một máy khách độc lập kiểm tra được các đường cần thiết. Nếu hủy hoặc hết thời gian, xác minh cả mạng đang chạy lẫn YAML trên đĩa đã trở lại trạng thái mong muốn. Tài liệu Netplan lưu ý rollback có thể gặp lỗi; không xem timeout là bảo đảm cứu được SSH. Không reboot trước khi kiểm tra cấu hình trên đĩa. [Netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

## 6. SSH: phiên đang mở không phải bằng chứng đủ

Một phiên SSH đã thiết lập có thể sống tiếp ngay cả khi cấu hình mới làm kết nối mới thất bại. Giữ phiên cũ và console trong khi thử đăng nhập mới từ đúng mạng quản trị.

Trên máy chủ có cài OpenSSH Server:

```bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T
systemctl status ssh.service ssh.socket --no-pager
sudo ss -lntp
```

`sshd -t` kiểm tra cấu hình và tính hợp lệ của khóa host; không có đầu ra khi thành công là bình thường, nhưng phải xem mã thoát. `-T` hiển thị cấu hình hiệu lực; nếu dùng khối `Match`, cần kiểm tra thêm theo ngữ cảnh kết nối với tùy chọn `-C` của phiên bản đang cài. Cấu hình snippet trong `sshd_config.d` có thể quyết định giá trị thực tế. [OpenSSH Server trên Ubuntu](https://ubuntu.com/os/docs/latest/how-to/security/ssh/openssh-server/), [sshd(8)](https://manpages.ubuntu.com/manpages/noble/man8/sshd.8.html).

Ubuntu có thể dùng socket activation cho SSH. Vì vậy, xem cả `ssh.socket`, `ssh.service`, cấu hình unit và cổng thực tế; không kết luận SSH hỏng chỉ vì chưa thấy daemon chạy thường trực. Máy đã tùy biến hoặc nâng cấp có thể khác cài mới. Không tự đổi cơ chế khởi động chỉ để làm bảng trạng thái đẹp hơn. [Thông báo kỹ thuật SSH socket activation của Ubuntu](https://discourse.ubuntu.com/t/sshd-now-uses-socket-based-activation-ubuntu-22-10-and-later/30189).

Trên **máy khách lab**, dùng tài khoản `hocvien` và khóa đã được cấp. Cổng `22` là giả định của lab, không phải cổng bắt buộc của mọi máy:

```bash
ssh -o ControlMaster=no -o ControlPath=none -o BatchMode=yes \
    -o ConnectTimeout=5 -p 22 hocvien@10.77.0.20 \
    'id; hostname; uname -r'
```

Tắt dùng lại kết nối multiplex trong phép thử để thực sự mở kết nối mới. `BatchMode=yes` phù hợp bài kiểm tra xác thực bằng khóa, không kiểm tra được quy trình mật khẩu/MFA có tương tác. Nếu hệ thống dùng MFA, thực hiện thêm đăng nhập tương tác đúng chính sách. Kiểm tra quyền quản trị được giao, chẳng hạn `sudo -v`, trong phiên mới.

Nếu máy khách báo host key thay đổi, dừng và đối chiếu fingerprint qua console hoặc hồ sơ tin cậy. Ví dụ với khóa Ed25519 đang được máy chủ sử dụng:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Không xóa mục `known_hosts` hoặc tắt kiểm tra host key một cách mù quáng. Nâng cấp không phải lý do tự động chấp nhận mọi thay đổi danh tính máy chủ.

**Điều kiện đạt:** kết nối mới vào đúng máy từ đường quản trị thật, đúng cổng, đúng chính sách xác thực và quyền. Không mở root login, bật lại mật khẩu hoặc tắt firewall toàn bộ để vượt qua bài kiểm tra.

## 7. Dữ liệu: đúng volume trước, đúng nội dung sau

### 7.1. Đừng nhầm thư mục tồn tại với ổ dữ liệu đã mount

Ví dụ lab dùng volume riêng tại `/srv/lesson-data`:

```bash
lsblk -f
findmnt --mountpoint /srv/lesson-data
findmnt --target /srv/lesson-data --output TARGET,SOURCE,FSTYPE,OPTIONS
df -hT / /srv/lesson-data
df -i / /srv/lesson-data
```

`--mountpoint` kiểm tra mount point chính xác. `--target` tìm filesystem chứa đường dẫn, nên có thể trả về filesystem gốc khi volume riêng chưa mount. Đối chiếu `SOURCE`/UUID và tùy chọn với baseline, không chỉ nhìn việc lệnh trả ra một dòng. [findmnt(8) của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/findmnt.8.html).

Nếu volume thiếu hoặc nguồn sai, dừng workload ghi và giữ hệ thống cách ly. Nếu ứng dụng đã ghi vào thư mục nằm bên dưới mount point, cần kế hoạch giữ và đối soát dữ liệu đó; mount volume phủ lên không tự giải quyết dữ liệu ghi nhầm.

Kiểm tra dung lượng, inode, read-only ngoài dự kiến, UID/GID số, quyền và ACL nếu dùng. Không `chmod -R 777`, `chown -R` hay chạy `fsck` trên filesystem đang mount để chữa nhanh lỗi quyền hoặc I/O.

### 7.2. Kiểm tra nội dung bằng dữ liệu chuẩn

Trong lab, giả định đã có tài khoản dịch vụ `appcheck`, file bất biến `/srv/lesson-data/fixtures/known.txt` và manifest được tạo **trước nâng cấp** tại `/opt/lts-check/baseline.sha256`:

```bash
stat -c '%u:%g %a %n' /srv/lesson-data/fixtures/known.txt
sudo -u appcheck test -r /srv/lesson-data/fixtures/known.txt
sudo -u appcheck sha256sum -c /opt/lts-check/baseline.sha256
```

Manifest phải chỉ chứa đường dẫn fixture được phép kiểm tra và được giữ ở nơi tin cậy. Tạo checksum sau nâng cấp rồi so với chính nó không chứng minh dữ liệu không đổi. File đang được ứng dụng ghi có thể thay đổi hợp lệ; không dùng checksum toàn bộ thư mục database đang hoạt động làm phép kiểm tra nhất quán.

Với database, cần kiểm tra ở tầng database và ứng dụng: kết nối bằng tài khoản phù hợp, truy vấn bản ghi chuẩn, phiên bản/schema dự kiến, hàng đợi và replication nếu có. Không mở database mới hơn bằng binary cũ trong nỗ lực rollback tùy tiện.

### 7.3. Ghi thử chỉ trong vùng thử đã được cho phép

Nếu lab đã dành `/srv/lesson-data/lts-probe` cho `appcheck` và cho phép tạo/xóa file thử, có thể thực hiện đoạn dưới. Chỉ chạy **sau khi mount/nguồn volume đã PASS**. Không thay đường dẫn bằng thư mục dữ liệu thật:

```bash
sudo -u appcheck bash <<'EOF'
set -eu
probe=$(mktemp /srv/lesson-data/lts-probe/lts-canary.XXXXXX)
trap 'rm -f -- "$probe"' EXIT
printf '%s\n' 'lts-write-probe' > "$probe"
grep -Fxq 'lts-write-probe' "$probe"
printf '%s\n' 'PASS: tao, ghi va doc file thu'
EOF
```

Đây chỉ là kiểm tra quyền tạo/ghi/đọc file của tài khoản dịch vụ trong vùng thử; không chứng minh độ bền dữ liệu khi mất điện, tính toàn vẹn database hoặc toàn bộ chức năng ứng dụng. Xác minh file thử đã được dọn; không dùng lệnh xóa đệ quy để dọn lab.

## 8. Dịch vụ: từ tiến trình đến nghiệp vụ

### 8.1. Kiểm tra đúng các thành phần bắt buộc

```bash
systemctl --failed --no-pager
systemctl list-timers --all --no-pager
```

Với từng unit trong danh sách nghiệm thu, thay `lesson-api.service` bằng tên thực tế:

```bash
systemctl status lesson-api.service --no-pager
systemctl is-enabled lesson-api.service
systemctl show lesson-api.service \
    -p ActiveState -p SubState -p Result -p NRestarts
sudo journalctl -b -u lesson-api.service --no-pager
```

`active` là trạng thái hiện tại; `enabled` là cấu hình kích hoạt, không phải kết quả kiểm tra nghiệp vụ. Unit `static` có thể được kéo lên qua phụ thuộc; oneshot có thể hoàn thành rồi không chạy thường trực. Không yêu cầu mọi unit đều `enabled` và `running`. `systemctl --failed` rỗng cũng không phát hiện dịch vụ đã bị gỡ hoặc chưa từng được khởi động. [Quản lý unit với systemctl](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/manage-units-with-systemctl/).

Đối chiếu cả timer/cron, worker nền, backup, đồng bộ thời gian và giám sát. Dịch vụ phục vụ TLS hoặc xác thực còn phụ thuộc đồng hồ, chứng chỉ và đường tới các hệ thống bên ngoài. Khi cần, xem `timedatectl status` cùng trạng thái công cụ đồng bộ thời gian thực tế, không tự bật thêm daemon thời gian thứ hai.

Nếu máy dùng ứng dụng Snap, kiểm tra riêng:

```bash
snap list
snap services
snap changes
```

`snap services` cho biết startup/current của dịch vụ Snap; đọc `snap logs <snap>.<service>` cho đúng thành phần. Snap không được kiểm tra đầy đủ chỉ bằng danh sách gói APT. Không `snap refresh` để chữa lỗi trong lúc đang cố cô lập nguyên nhân nếu chưa có kế hoạch thay đổi. [Điều khiển dịch vụ Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/control-services/).

### 8.2. Thử đường truy cập thật

Giả sử lab đã có endpoint HTTPS `https://app.lab.test:8443/health/ready`, DNS đúng và CA lab đã được máy khách tin cậy. Chạy từ máy khách:

```bash
curl --fail --show-error --silent \
    --connect-timeout 3 --max-time 10 \
    https://app.lab.test:8443/health/ready
```

Kiểm tra nội dung phản hồi theo hợp đồng endpoint, không chỉ mã thoát. Không dùng `-k` để bỏ qua lỗi chứng chỉ. Kết quả localhost không thay cho kết quả qua DNS, firewall, reverse proxy hoặc load balancer mà người dùng thật sử dụng.

Một bộ kiểm thử nghiệm thu nên có ba lớp:

| Lớp | Ví dụ | Chưa chứng minh được |
| --- | --- | --- |
| Tiến trình | Unit không crash, đúng cổng listen | Database/phụ thuộc có dùng được không |
| Readiness | Endpoint kiểm tra phụ thuộc trả kết quả mong đợi | Người dùng có hoàn thành nghiệp vụ không |
| Nghiệp vụ | Đăng nhập, đọc dữ liệu chuẩn, ghi thử trong tenant lab | Mọi đường đi và mọi mức tải đều đã được kiểm tra |

Sau đó quan sát lỗi, độ trễ, CPU/RAM, dung lượng và restart count trong khoảng được quy định trước. Không tự đặt một ngưỡng chung cho mọi hệ thống. Chỉ kết luận trong phạm vi tải và khoảng quan sát đã kiểm tra; một request thành công không đủ chứng minh ổn định lâu dài.

## 9. Quyết định mở dịch vụ hay phục hồi

### 9.1. Cổng nghiệm thu

Chỉ đề nghị mở lưu lượng khi **tất cả mục bắt buộc** đạt:

- Đúng bản LTS, kernel/flavour và lần boot cần kiểm thử.
- Không còn trạng thái gói hỏng chưa xử lý; nguồn gói cần dùng hợp lệ.
- Thiết bị, mạng, DNS và chính sách truy cập đạt theo baseline.
- Phiên SSH mới và quyền quản trị cần thiết hoạt động.
- Đúng volume, quyền và dữ liệu kiểm chứng; không có lỗi I/O chưa giải thích.
- Các dịch vụ bắt buộc và ca nghiệp vụ đạt; giám sát, backup và tác vụ nền được kiểm tra.
- Không còn blocker; phương án phục hồi vẫn khả dụng và người phụ trách chấp nhận kết quả.

Mở lưu lượng từng phần nếu kiến trúc và kế hoạch cho phép. Việc đã boot kernel cũ để tạm cứu máy phải được ghi thành ngoại lệ, không tự động tính là nghiệm thu thành công kernel mới.

### 9.2. Chọn phạm vi sửa hoặc rollback đúng mức

| Tình huống | Hướng xử lý có điều kiện |
| --- | --- |
| Một cấu hình riêng bị sai, hệ thống và dữ liệu còn ổn | Giữ cách ly, sửa thay đổi nhỏ đã xác định; kiểm tra cú pháp, áp dụng có kiểm soát, chạy lại phép thử bị ảnh hưởng |
| Nghi kernel mới gây mất thiết bị, kernel cũ còn được cài | Qua console, cân nhắc boot kernel đã biết hoạt động nếu phù hợp hệ điều hành và được phê duyệt; chỉ là bước phục hồi/chẩn đoán |
| Hỏng dữ liệu, volume sai, boot không ổn định hoặc vượt hạn xử lý | Ngừng nhận ghi, kích hoạt phương án phục hồi đã thử theo quyết định người phụ trách |

**Rollback kernel không rollback LTS.** User space, cấu hình và schema có thể đã thay đổi. Không coi đổi APT suite về bản cũ, ép hạ hàng loạt gói hay chạy lại công cụ nâng cấp là quy trình hoàn tác.

Phục hồi toàn máy cần bản sao hệ điều hành **và** trạng thái dữ liệu nhất quán với ứng dụng. Nếu có dữ liệu mới sau nâng cấp, xác định phải giữ, đối soát hay chấp nhận mất theo RPO đã duyệt trước khi phục hồi snapshot. Với nhiều node, bảo đảm không có hai bản sao cùng nhận ghi. Sau phục hồi phải kiểm tra lại kernel, mạng, SSH, dữ liệu và dịch vụ; phục hồi xong không đồng nghĩa hệ thống đã sẵn sàng.

## 10. Bài thực hành: lập biên bản trước khi mở lưu lượng

### Đề bài

Bạn được giao bản sao máy ảo trong mạng lab cô lập, đã nâng Ubuntu Server 22.04 lên 24.04 và reboot. Không có dữ liệu người dùng thật. Người hướng dẫn đã cấp quyền đọc chẩn đoán và chạy phép ghi thử đúng thư mục `lts-probe`, chưa cấp quyền sửa cấu hình, restart hoặc phục hồi.

Hồ sơ lab cung cấp:

- Máy chủ `lab-lts`, địa chỉ `10.77.0.20/24`, gateway `10.77.0.1`; client lab có đường tới máy chủ.
- Tên `app.lab.test` phải phân giải về địa chỉ dịch vụ dự kiến; cổng SSH `22`, tài khoản `hocvien` dùng khóa, fingerprint đã lưu qua kênh tin cậy.
- Kernel đích thuộc nhánh `generic` do người hướng dẫn chọn; phải đối chiếu phiên bản cụ thể trong phiếu lab, không tự đoán.
- Volume riêng tại `/srv/lesson-data`; UUID được ghi trong phiếu lab. Tài khoản `appcheck`, fixture và manifest có sẵn như mục 7.
- `lesson-api.service` là dịch vụ lab đã được chuẩn bị; endpoint readiness ở cổng `8443`, CA lab đã tin cậy.
- Cần đọc được fixture, ghi thử trong vùng riêng, đăng nhập SSH mới và gọi endpoint từ client. Quan sát trong 15 phút theo yêu cầu riêng của lab, không phát sinh lỗi mới ở các thành phần bắt buộc.

Thực hiện kiểm tra theo thứ tự phụ thuộc và lập bảng bằng chứng. Nếu thiếu phiếu kernel/UUID hoặc một công cụ không có sẵn, ghi rõ điều chưa xác minh; không cài thêm hoặc bịa kết quả. Không tạo dữ liệu thật chỉ để hoàn thành bài.

Tại phút thứ 5, bạn thấy tình huống giả định sau:

1. `systemctl --failed` rỗng; API trả readiness thành công tại localhost.
2. Phiên SSH cũ vẫn hoạt động nhưng client không mở được SSH mới.
3. `findmnt --mountpoint /srv/lesson-data` không tìm thấy mount point; `findmnt --target /srv/lesson-data` trả filesystem `/`.

Trả lời: máy đã sẵn sàng chưa, cần chặn hoạt động nào, cần xin phép thay đổi gì và vì sao không chạy ghi thử ngay?

### Tự đối chiếu

Máy **chưa sẵn sàng**. SSH mới chưa đạt, volume dữ liệu riêng chưa được xác nhận; localhost readiness và danh sách failed rỗng không bù được hai blocker này. Giữ máy ngoài lưu lượng thật, ngăn workload ghi theo quy trình quản trị được phê duyệt, không chạy canary vào đường dẫn đang nằm trên filesystem gốc.

Thu thập bằng chứng mạng/SSH và nguồn volume qua console. Báo người phụ trách, đề xuất thay đổi cụ thể sau khi chẩn đoán; không tự mở firewall toàn bộ, restart mọi dịch vụ hoặc mount đè rồi bỏ qua khả năng dữ liệu đã ghi nhầm. Sau sửa được phê duyệt phải kiểm tra lại các lớp phụ thuộc và chạy đủ các ca từ client.

## 11. Mẫu biên bản ngắn

```text
Máy / môi trường / người kiểm tra:
Thời điểm / boot ID / bản LTS đích:
Kernel đang chạy / kernel dự kiến:

Hạng mục        Trạng thái        Bằng chứng / đối chiếu baseline
Gói hệ thống    ...               ...
Kernel/driver   ...               ...
Mạng/DNS        ...               ...
SSH mới         ...               ...
Volume/dữ liệu  ...               ...
Dịch vụ/API     ...               ...
Nghiệp vụ       ...               ...
Giám sát/backup ...               ...

Khoảng quan sát và tải đã kiểm tra:
Blocker / ngoại lệ / người chịu trách nhiệm:
Thay đổi đã được duyệt và thực hiện:
Quyết định: tiếp tục cách ly / đề nghị mở lưu lượng / đề nghị phục hồi
Điều kiện phải kiểm tra lại:
```

**Điểm cần nhớ:** nghiệm thu sau nâng cấp là chứng minh hệ thống phục vụ đúng chức năng và dữ liệu trong phạm vi đã kiểm thử. Không thay thế bằng một lệnh, một đèn xanh, hay lời khẳng định “đã reboot nên đã xong”.
