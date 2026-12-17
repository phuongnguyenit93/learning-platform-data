# Chẩn đoán cập nhật APT hoặc Snap thất bại

## 1. Mục tiêu và phạm vi

Bài thuộc chương **Chẩn đoán sự cố** của module **OPERATING_SYSTEM_LINUX**, sử dụng Ubuntu làm môi trường thực hành. Mục tiêu là tìm đúng nguyên nhân một lần cập nhật thất bại, khôi phục với thay đổi nhỏ nhất và chứng minh hệ thống đã trở lại trạng thái nhất quán.

Sau bài học, người học cần phân biệt được:

- Lỗi lấy danh mục gói với lỗi tải, giải nén hoặc cấu hình gói.
- Lỗi mạng dùng chung với lỗi riêng của APT hoặc daemon `snapd`.
- Tiến trình đang làm việc hợp lệ với giao dịch bị lỗi.
- Cập nhật bị trì hoãn theo chính sách với cập nhật thật sự thất bại.

Các lệnh dành cho máy trạm hoặc máy chủ mà bạn được phép quản trị. Lệnh có `sudo` và thao tác sửa nguồn, cấu hình hoặc tiếp tục giao dịch phải được thực hiện trong phạm vi được cấp quyền. Trên máy chủ, cần có bản sao lưu dữ liệu, cửa sổ bảo trì và đường truy cập dự phòng trước thao tác có thể khởi động lại dịch vụ. Không thực hiện thay đổi mạng tùy tiện trong phiên SSH.

Bài dùng Ubuntu 22.04/24.04 LTS làm mốc minh họa, không khẳng định đó là các bản LTS mới nhất. Phiên bản APT và snapd thực tế quyết định các tùy chọn có sẵn. Đây là xử lý cập nhật gói trong bản Ubuntu đang chạy, **không phải** quy trình nâng cấp sang một bản LTS khác.

## 2. Hiểu giao dịch trước khi sửa

### 2.1. APT và dpkg làm những việc khác nhau

Một giao dịch APT thường đi qua:

```text
Đọc nguồn → lấy chỉ mục → xác minh metadata → chọn phiên bản/phụ thuộc
         → tải .deb → dpkg giải nén → cấu hình, trigger → kiểm tra ứng dụng
```

`apt-get update` làm mới chỉ mục, không cài bản mới của gói. `apt-get upgrade` nâng cấp theo chỉ mục đã có; `dpkg` thực hiện các bước cài đặt và cấu hình ở tầng dưới. Vì vậy, chạy `dpkg --configure -a` không sửa được DNS, còn đổi mirror không sửa được một script cấu hình gói bị lỗi. Xem [tài liệu apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 2.2. Snap có daemon và lịch sử change

```text
snap CLI → socket cục bộ → snapd → Snap Store/CDN
         → tải revision, kiểm tra assertions → chuyển revision, chạy hook/dịch vụ
```

Một **change** là giao dịch gồm nhiều **task**. Cần biết task nào lỗi, không chỉ nhìn thông báo cuối của giao diện đồ họa. APT và Snap có trạng thái giao dịch riêng; sửa cơ sở dữ liệu dpkg không giải quyết trực tiếp một change Snap.

Quy tắc lựa chọn nhánh:

| Quan sát | Nhánh kiểm tra đầu tiên |
|---|---|
| APT và Snap cùng lỗi phân giải tên hoặc TLS | Mạng, proxy, đồng hồ, chứng thư |
| APT báo `dpkg was interrupted` | Trạng thái dpkg và giao dịch trước |
| APT báo lock đang được PID khác giữ | Tiến trình sở hữu lock |
| Snap báo không kết nối được socket cục bộ | Daemon/socket snapd |
| Snap tải xong nhưng một hook thất bại | Task lỗi, nhật ký và cấu hình ứng dụng |
| Có gói chưa nâng cấp nhưng không có lỗi | Hold, phasing, phụ thuộc hoặc channel |

Bảng chỉ giúp chọn phép kiểm tra tiếp theo. Việc hai công cụ cùng lỗi không tự nó chứng minh máy mất Internet.

## 3. Thu thập bằng chứng tối thiểu

Trước khi chạy lại, ghi lại thời điểm, lệnh đã chạy, thông báo đầu tiên có ý nghĩa, gói/snap liên quan và thay đổi gần nhất: reboot, thêm repository, sửa proxy hay hết đĩa. Không chỉ chép dòng `Sub-process /usr/bin/dpkg returned an error code (1)`: đó thường là kết quả tổng hợp, còn nguyên nhân nằm phía trên.

### 3.1. Xác định nền tảng và tài nguyên

Các lệnh sau không cài hoặc gỡ gói:

```bash
cat /etc/os-release
uname -r
dpkg --print-architecture
apt-get --version
date -Is
timedatectl status
df -h / /var /boot
df -i / /var /boot
findmnt -T /var
```

Nếu máy có Snap:

```bash
snap version
snap list
snap changes
```

`df -h` cho dung lượng, `df -i` cho inode. Một phân vùng vẫn còn GB trống nhưng hết inode vẫn không tạo được tệp mới. Chú ý phân vùng thực sự chứa đường dẫn bị lỗi; `/boot`, `/var` và `/` có thể nằm trên các filesystem khác nhau.

### 3.2. Đọc đúng nhật ký

Với APT/dpkg:

```bash
sudo tail -n 80 /var/log/apt/history.log
sudo tail -n 120 /var/log/apt/term.log
sudo tail -n 120 /var/log/dpkg.log
systemctl status apt-daily.service apt-daily-upgrade.service --no-pager
sudo journalctl -u apt-daily-upgrade.service --since "1 hour ago" --no-pager
```

- `history.log`: tìm giao dịch, gói và hành động đã yêu cầu.
- `term.log`: xem đầu ra từ bước cài đặt/cấu hình.
- `dpkg.log`: đối chiếu chuyển trạng thái gói.
- Nếu lỗi thuộc cập nhật tự động, xem thêm `/var/log/unattended-upgrades/` nếu có.

Không phải lỗi lấy chỉ mục nào cũng xuất hiện đầy đủ trong các tệp này. Với lỗi `update`, đầu ra của chính lần chạy đó là bằng chứng quan trọng.

Với Snap:

```bash
systemctl status snapd.service snapd.socket --no-pager
sudo journalctl -u snapd.service --since "1 hour ago" --no-pager
```

Trước khi chia sẻ log, che token, mật khẩu proxy, URI chứa thông tin đăng nhập, hostname hoặc địa chỉ nội bộ không cần thiết. Chỉ lấy khoảng thời gian liên quan.

## 4. Kiểm tra các nguyên nhân dùng chung

### 4.1. DNS, đường đi và proxy

Từ URL trong lỗi, xác định hostname đang thất bại. Ví dụ dưới đây dùng mirror Ubuntu công cộng; thay bằng hostname thật của nguồn lỗi:

```bash
repo_host=archive.ubuntu.com
getent ahosts "$repo_host"
ip route
resolvectl status
```

`resolvectl` phù hợp khi máy dùng systemd-resolved. Nếu dịch vụ này không được sử dụng, kiểm tra cơ chế DNS thực tế của máy, không mặc định mọi lỗi đều do resolved.

Nếu `curl` đã có sẵn, có thể thử một URL metadata cụ thể:

```bash
curl -I --connect-timeout 10 --max-time 20 \
  https://archive.ubuntu.com/ubuntu/dists/noble/InRelease
```

URL trên chỉ minh họa cho suite `noble`; không chép nó làm nguồn cho máy thuộc bản phát hành khác. Đọc riêng từng tầng:

1. Không phân giải được hostname: kiểm tra DNS và kết nối/VPN cần thiết.
2. Phân giải được nhưng timeout: kiểm tra tuyến, proxy hoặc chính sách firewall.
3. Bắt tay TLS thất bại: kiểm tra đồng hồ, chuỗi chứng thư và proxy kiểm tra HTTPS.
4. HTTP `404`: kiểm tra đường dẫn, suite và sự tồn tại của repository.
5. HTTP `407`: kiểm tra xác thực proxy, không sửa key ký repository.

Một phép thử `curl` thành công chưa chứng minh APT/snapd thành công: chúng có thể dùng proxy, môi trường thực thi hoặc endpoint khác. Không cài thêm công cụ bằng APT chỉ để chẩn đoán một APT đang hỏng.

Có thể xem cấu hình proxy APT bằng:

```bash
apt-config dump | grep -i proxy
```

Kết quả có thể chứa bí mật. Proxy của snapd cần được đối chiếu theo cấu hình daemon/system của Snap; đặt `https_proxy` trong terminal không bảo đảm daemon đã nhận cùng giá trị. Với Snap Store, cần kiểm tra cả API và máy chủ tải nội dung, không chỉ một hostname. Tham khảo [yêu cầu mạng của Snap](https://snapcraft.io/docs/reference/administration/network-requirements/) và [trạng thái Snap Store](https://status.snapcraft.io/).

### 4.2. Đồng hồ và chứng thư

Những lỗi như `Release file ... is not valid yet`, metadata hết hạn hoặc chứng thư chưa có hiệu lực cần được đối chiếu với `date -Is` và `timedatectl status`.

Không tắt kiểm tra thời gian/chứng thư để đi tiếp. Nếu đồng hồ sai, khôi phục dịch vụ đồng bộ thời gian theo chính sách của hệ thống. Trên máy phù hợp với cơ chế NTP do timedatectl quản lý, quản trị viên có thể bật:

```bash
sudo timedatectl set-ntp true
timedatectl status
```

Bật NTP không đồng nghĩa đã đồng bộ ngay; cần kiểm tra kết quả và khả năng tới máy chủ thời gian. Máy dùng chrony, cấu hình doanh nghiệp hoặc container có thể cần cách xử lý khác. Không đặt giờ lùi tùy tiện trên máy chủ đang phục vụ giao dịch. Xem [tài liệu timedatectl](https://www.freedesktop.org/software/systemd/man/latest/timedatectl.html).

### 4.3. Hết đĩa, hết inode hoặc filesystem chỉ đọc

Với `No space left on device`, tìm đúng filesystem trước. Có thể khảo sát mức sử dụng:

```bash
sudo du -xhd1 /var/cache/apt /var/log
```

Nếu cache tải APT chiếm nhiều chỗ và không cần giữ để phục hồi ngoại tuyến, `sudo apt-get clean` xóa cache gói đã tải, không gỡ gói đang cài. Nó không giải quyết được `/boot` đầy và không sửa phụ thuộc.

Không xóa tay kernel trong `/boot`, cơ sở dữ liệu `/var/lib/dpkg`, file `.snap` hoặc `/var/lib/snapd/state.json`. Nếu có `Read-only file system` hay I/O error, ưu tiên chẩn đoán lưu trữ và bảo vệ dữ liệu; không ép remount đọc/ghi chỉ để tiếp tục cập nhật.

Các loop mount SquashFS của Snap có thể hiện mức sử dụng 100% vì là ảnh chỉ đọc. Điều cần xem là dung lượng filesystem lưu ảnh, dữ liệu và snapshot, không phải cố “dọn” loop mount.

## 5. APT: lỗi lấy chỉ mục, repository và xác thực

### 5.1. Chạy lại đúng bước và đọc toàn bộ kết quả

Khi đã chắc không có giao dịch quản lý gói khác đang chạy, thử riêng bước lấy chỉ mục:

```bash
sudo apt-get --error-on=any update
rc=$?
printf 'APT update exit code: %s\n' "$rc"
```

Tùy chọn `--error-on=any` yêu cầu update báo thất bại ngay cả với lỗi lấy dữ liệu tạm thời; kiểm tra `man apt-get` trên phiên bản đang dùng. Một lần update thông thường có thể để lại cảnh báo rằng một số chỉ mục cũ được dùng lại. “Đọc xong danh sách gói” không đủ để kết luận mọi nguồn đã được làm mới.

Không ghép ngay `upgrade` vào lần chẩn đoán đầu tiên. Mục tiêu trước mắt là biết nguồn nào thất bại và metadata nào đã được xác minh.

### 5.2. Đối chiếu nguồn với hệ điều hành

Xem `VERSION_CODENAME` trong `/etc/os-release` và nguồn thực tế:

- Ubuntu 24.04 mặc định dùng định dạng deb822, thường ở `/etc/apt/sources.list.d/ubuntu.sources`.
- Hệ cũ hoặc đã tùy chỉnh có thể dùng `/etc/apt/sources.list`, tệp `.list` hoặc nhiều tệp `.sources`.
- Không suy định dạng chỉ từ phiên bản hệ điều hành; phải xem cấu hình đang có.

Trong deb822, kiểm tra `URIs`, `Suites`, `Components`, `Signed-By` và `Enabled`. Không trộn gói Ubuntu với Debian hoặc thay codename sang bản mới chỉ vì một repository chưa hỗ trợ bản hiện tại. Cấu trúc nguồn và ràng buộc key được mô tả trong [sources.list(5)](https://manpages.ubuntu.com/manpages/noble/man5/sources.list.5.html).

| Thông báo/triệu chứng | Hướng kiểm tra | Cách xử lý có điều kiện |
|---|---|---|
| `Temporary failure resolving` | Hostname trong lỗi, DNS/VPN | Sửa kết nối hoặc DNS đúng thiết kế |
| `404 Not Found` khi tải một `.deb` | Chỉ mục cũ, mirror đang đồng bộ | Update lại sau khi mạng/nguồn ổn; thử lại có giới hạn |
| `does not have a Release file` | URI hoặc suite sai, repo không hỗ trợ, bản hệ điều hành hết vòng đời | Xác minh nhà cung cấp và chính sách hỗ trợ; không bỏ xác thực |
| `Hash Sum mismatch` | Mirror/proxy cache không đồng bộ, nội dung tải sai | Kiểm tra proxy, đợi mirror đồng bộ hoặc chọn mirror chính thức phù hợp |
| `Conflicting values set for option Signed-By` | Nguồn trùng cùng URI/suite nhưng khai báo key khác | So sánh các khai báo, giữ cấu hình đúng sau khi sao lưu |
| `Malformed entry` | Tệp và dòng APT nêu tên | Sửa cú pháp đúng định dạng, không xóa toàn bộ danh sách nguồn |

Với repository bên thứ ba hỏng, có thể cần tạm vô hiệu hóa **đúng nguồn đó**, sau khi lưu cấu hình và đánh giá gói nào sẽ mất đường cập nhật. Trong deb822 có `Enabled: no`; trong định dạng một dòng có thể comment đúng dòng. Đây là cô lập nguồn lỗi, không phải sửa nhà cung cấp hay gỡ các gói đã cài. Ghi nhận việc phải khôi phục nguồn hoặc thay thế phần mềm.

Nếu máy đã hết hỗ trợ, cần kế hoạch nâng cấp bản phát hành. Chuyển tạm sang kho lưu trữ lịch sử, nếu phù hợp quy trình phục hồi, cũng không biến hệ điều hành cũ thành hệ được bảo trì bảo mật.

### 5.3. Lỗi key không phải lý do bỏ bảo mật

`NO_PUBKEY`, `EXPKEYSIG` hoặc lỗi chữ ký có thể liên quan đến key thiếu/hết hạn, keyring sai, quyền đọc của keyring, nguồn sai hoặc metadata không đúng. Kiểm tra theo thứ tự:

1. Đồng hồ có đúng không?
2. URI/suite có đúng repository dự kiến không?
3. Nhà cung cấp có công bố đổi key qua kênh chính thức không?
4. `Signed-By` có trỏ đúng keyring và người dùng `_apt` có đọc được không?
5. Fingerprint có khớp tài liệu chính thức không?

Chỉ lấy key từ nguồn chính thức đã xác minh; không tìm một key bất kỳ theo mã lỗi rồi tin cậy toàn hệ thống. Với nguồn bên thứ ba, giới hạn key theo repository bằng `Signed-By`, theo [hướng dẫn repository bên thứ ba của Ubuntu](https://ubuntu.com/server/docs/explanation/software/third-party-repository-usage/).

Không chữa bằng `trusted=yes`, `--allow-unauthenticated`, tắt kiểm tra TLS hoặc cho phép repository không an toàn. APT dùng xác thực metadata để bảo vệ chuỗi tải gói; vượt qua lỗi bằng cách tắt kiểm tra làm mất điều kiện an toàn của giao dịch. Xem [apt-secure(8)](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

## 6. APT: lock, giao dịch dở dang và phụ thuộc

### 6.1. Có file lock không có nghĩa là bị kẹt

Desktop updater, APT chạy tay và unattended-upgrades có thể tranh cùng tài nguyên. Khi thông báo cho biết PID đang giữ lock:

- Xem PID và nhật ký để biết nó đang tải, cấu hình hay chờ tương tác.
- Nếu còn tiến triển, chờ hoặc kết thúc thao tác qua giao diện đã khởi chạy nó.
- Trạng thái timer “waiting” không tự nó chứng minh đang có một tiến trình dpkg hoạt động.
- Không chạy nhiều terminal sửa gói cùng lúc.

Có thể kiểm tra danh sách tiến trình:

```bash
ps -eo pid,ppid,etime,stat,args | grep -E '[a]pt|[d]pkg|[u]nattended'
```

Nếu có sẵn `fuser`, nó giúp xác định tiến trình mở file:

```bash
sudo fuser -v /var/lib/dpkg/lock-frontend \
  /var/lib/dpkg/lock /var/lib/apt/lists/lock
```

**Không xóa lock file.** Lock gắn với tiến trình, không được xác định bằng việc file có tồn tại hay không; xóa file có thể cho phép hai tiến trình sửa cơ sở dữ liệu đồng thời. Không mặc định `kill -9` hoặc reboot là bước đầu. Nếu thực sự không tiến triển, cần đánh giá tiến trình và cách dừng có kiểm soát trước khi phục hồi dpkg. Xem [FAQ của nhóm dpkg về lock](https://wiki.debian.org/Teams/Dpkg/FAQ).

### 6.2. dpkg bị ngắt hoặc gói chưa cấu hình

Sau khi xác nhận không còn tiến trình quản lý gói khác:

```bash
sudo dpkg --audit
```

Nếu gói đã giải nén nhưng chưa cấu hình vì giao dịch bị ngắt, lệnh tiếp tục là:

```bash
sudo dpkg --configure -a
```

Đây là **thao tác thay đổi hệ thống**: có thể chạy script của gói, trigger, tạo initramfs hoặc khởi động lại dịch vụ. Nó không phải một phép kiểm tra chỉ đọc. `--audit` và `--configure` có vai trò khác nhau, theo [dpkg(1)](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

Nếu cấu hình lại thất bại, dừng ở thông báo đầu tiên có nguyên nhân cụ thể. Ví dụ script `postinst` trả lỗi vì cấu hình dịch vụ sai thì cần kiểm tra cấu hình dịch vụ đó. Không xóa script trong `/var/lib/dpkg/info/`, không sửa tay `/var/lib/dpkg/status` và không lặp lại lệnh vô hạn.

### 6.3. Phụ thuộc hỏng cần xem kế hoạch sửa

Nếu đã có bằng chứng lỗi phụ thuộc, sau khi nguồn và chỉ mục hợp lệ, xem mô phỏng:

```bash
sudo apt-get -s --fix-broken install
```

Đọc danh sách sẽ cài, nâng cấp và **gỡ bỏ**. Chỉ khi kế hoạch phù hợp với hệ thống đang quản trị mới thực hiện:

```bash
sudo apt-get --fix-broken install
```

Không thêm `-y` để bỏ qua đánh giá. Nếu kế hoạch gỡ SSH, dịch vụ dữ liệu, desktop, kernel cần dùng hoặc hàng loạt gói không dự kiến, dừng và kiểm tra nguồn/phiên bản trước. Mô phỏng không chạy script cài đặt và không chứng minh giao dịch thật sẽ thành công; trạng thái cũng có thể đổi giữa hai lần chạy.

### 6.4. “Kept back” chưa chắc là lỗi

Các kiểm tra hữu ích:

```bash
apt-mark showhold
apt-cache policy
```

Với một gói cụ thể, dùng `apt-cache policy ten-goi`, thay `ten-goi` bằng tên thật. Xem Installed, Candidate và nguồn cung cấp phiên bản. Candidate chỉ đáng tin trong phạm vi chỉ mục đã lấy được; `apt-cache` vẫn có thể đọc dữ liệu cũ khi máy ngoại tuyến. Xem [apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html) và [apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

Một gói chưa nâng cấp có thể do hold có chủ ý, pinning, phụ thuộc cần thay đổi hoặc **phased updates**. Ubuntu phân phối một số bản cập nhật theo từng nhóm máy để giảm tác động của lỗi mới; không nên ép vượt phasing chỉ để danh sách cập nhật trống. Xem [giải thích phased updates của Ubuntu](https://ubuntu.com/server/docs/explanation/software/about-apt-upgrade-and-phased-updates/).

Đặc biệt, `apt-get upgrade` bảo thủ hơn về thay đổi tập gói so với `apt upgrade`. `full-upgrade`/`dist-upgrade` có thể gỡ gói để giải quyết phụ thuộc, không phải “lệnh sửa tất cả”, cũng không tự chuyển Ubuntu sang LTS mới. Phải xem mô phỏng và mục tiêu trước khi chọn.

## 7. Snap: tách lỗi daemon, Store và ứng dụng

### 7.1. Đọc change trước khi thử lại

```bash
snap changes
```

Chọn ID liên quan đúng thời điểm và snap, rồi xem task. Ví dụ ID `42` chỉ là minh họa:

```bash
snap tasks 42
```

Đọc cả trạng thái, thời điểm và phần lỗi của task:

- `Doing`: giao dịch đang thực hiện; kiểm tra tiến triển, không tự kết luận bị treo.
- `Done`: giao dịch đã xong; nếu ứng dụng vẫn lỗi thì chuyển sang kiểm tra sau cập nhật.
- `Error`: tìm task thất bại và nguyên nhân kèm theo.
- `Undo`/`Undone`: đang hoặc đã hoàn tác; không coi đó là một lần cập nhật thành công.

Không gửi thêm nhiều lệnh refresh khi đã có change liên quan đang chạy. Nhật ký `snapd` và task là bằng chứng chính cho nhánh lỗi này, theo [hướng dẫn chẩn đoán Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/fix-common-issues/).

### 7.2. Không liên lạc được daemon cục bộ

Thông báo chứa `/run/snapd.socket`, `connection refused` hoặc `cannot communicate with server` cần được đọc theo endpoint thực tế. Từ “server” có thể chỉ daemon trên cùng máy, không phải Snap Store.

Kiểm tra `snap version`, trạng thái service/socket và journal trước. Nếu snapd bị dừng/lỗi, đã lưu bằng chứng và không có giao dịch cần bảo toàn, có thể khởi động lại có kiểm soát trong cửa sổ phù hợp:

```bash
sudo systemctl restart snapd.service snapd.socket
```

Sau đó kiểm tra lại service, `snap version` và `snap changes`. Không dùng restart liên tục để che một lỗi lặp lại, và không xóa state của snapd. Khởi động lại daemon cũng không sửa được DNS của Store.

### 7.3. Lỗi tải từ Store/CDN

Nếu task tải báo timeout, lỗi DNS hoặc `x509`, quay lại các phép kiểm tra mạng, proxy, thời gian và CA. Nếu truy vấn thông tin được nhưng tải revision thất bại, có thể đường tới CDN khác đường tới API. Đối chiếu hostname trong lỗi với tài liệu yêu cầu mạng hiện hành, không mở firewall toàn bộ.

Sự cố Store được xác nhận thì đợi và thử lại có giới hạn; không purge snapd để “đổi kết nối”. Đăng nhập lại tài khoản không phải phương án chung cho lỗi DNS hoặc chứng thư.

### 7.4. Refresh bị hoãn hoặc ứng dụng còn chạy

Kiểm tra lịch và trạng thái:

```bash
snap refresh --time
snap refresh --list
snap list
```

`--list` truy vấn bản cập nhật, không cài chúng. Channel/track đang theo dõi cũng ảnh hưởng bản được đề nghị. Với snapd hỗ trợ refresh hold, trạng thái `held` có thể là chính sách quản trị; không tự bỏ hold hay đổi sang `edge` để thử sửa.

Lưu ý: hold cho cập nhật tự động không bảo đảm chặn một lệnh refresh thủ công nhắm đích. Đánh giá chính sách trước khi chạy `sudo snap refresh ten-snap`. Xem [quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Nếu lỗi nói ứng dụng đang chạy, lưu công việc rồi đóng đúng ứng dụng và thử cập nhật riêng snap đó. Ví dụ với Firefox đã cài bằng Snap:

```bash
sudo snap refresh firefox
```

Không dùng kill cưỡng bức ngay vì có thể mất dữ liệu chưa lưu. Cơ chế nhận biết ứng dụng đang chạy và trì hoãn cập nhật được mô tả trong [Refresh awareness](https://snapcraft.io/docs/explanation/how-snaps-work/refresh-awareness/).

### 7.5. Change thực sự không tiến triển hoặc hook lỗi

Nếu cần hủy một change đang thực hiện, `sudo snap abort ID` là cơ chế yêu cầu hủy theo ID. Chỉ dùng sau khi xác định đúng change, đánh giá tác động và lưu log; việc hủy có thể cần hoàn tác và không tức thời. Theo dõi lại `snap tasks ID`, không giả định lệnh abort trả về là ứng dụng đã khỏe. Tham khảo [tài liệu theo dõi và hủy change](https://forum.snapcraft.io/t/monitor-snap-changes/15706).

Với task configure hook hay start service thất bại, kiểm tra cấu hình, dữ liệu, quyền truy cập và log của snap liên quan. Không tự tắt AppArmor hoặc chuyển confinement để vượt lỗi. Nếu lỗi ứng dụng xuất hiện **sau** một refresh thành công, revert là quyết định phục hồi khác, cần đánh giá tương thích dữ liệu và bản sao lưu; nó không phải phương án chữa mọi lỗi tải/cập nhật.

## 8. Ví dụ xuyên suốt: phục hồi APT sau lần cập nhật bị ngắt

### 8.1. Dữ kiện

Đây là tình huống và đầu ra **mô phỏng**, không phải kết quả chạy trên máy của người đọc:

- Một máy ảo Ubuntu 24.04 dùng để thực hành đã cài gói `hello`.
- Máy bị tắt ngoài dự kiến sau khi dpkg giải nén bản mới của gói này nhưng trước khi cấu hình xong.
- Lần cập nhật tiếp theo báo `dpkg was interrupted`.
- Không có lỗi mạng, nguồn hoặc chữ ký trong bằng chứng hiện có.
- Mục tiêu: hoàn tất trạng thái gói bị ngắt, không thêm repository hoặc nâng cấp bản Ubuntu.

Không tạo sự cố bằng cách cắt nguồn khi APT đang chạy trên máy thật.

### 8.2. Bước một: loại trừ giao dịch vẫn đang chạy

Đọc tiến trình, trạng thái hai service APT và log liên quan theo mục 3 và 6. Trong tình huống này:

```text
Không còn tiến trình apt/dpkg/unattended-upgrade đang sửa gói.
Hai service APT không thực hiện giao dịch.
Filesystem /var còn dung lượng và inode; không có lỗi chỉ đọc/I/O.
```

**Quyết định:** có thể kiểm tra trạng thái dpkg. Không xóa lock, vì chưa có bằng chứng lock file là nguyên nhân.

### 8.3. Bước hai: xác nhận trạng thái chưa hoàn tất

Chạy:

```bash
sudo dpkg --audit
dpkg-query -W -f='${Status}\n' hello
```

Kết quả rút gọn của tình huống:

```text
dpkg --audit: hello đã được giải nén nhưng chưa cấu hình.
dpkg-query:
install ok unpacked
```

**Lập luận:** `unpacked` khớp lịch sử mất điện giữa hai giai đoạn. Không có cơ sở để đổi DNS, thêm key hay chạy full-upgrade. Ta cần tiếp tục cấu hình, không tải lại toàn bộ hệ điều hành.

### 8.4. Bước ba: tiếp tục giao dịch có kiểm soát

Trong cửa sổ bảo trì của máy thực hành:

```bash
sudo dpkg --configure -a
```

Giả định trong ví dụ, lệnh hoàn tất với mã thoát 0 và không phát sinh lỗi script.

Nếu lệnh thực tế báo lỗi phụ thuộc, chuyển sang mô phỏng `--fix-broken install` và xem kế hoạch. Nếu báo script cấu hình thất bại, kiểm tra nguyên nhân script thay vì chạy đi chạy lại. Không áp dụng kết quả giả định của ví dụ cho mọi máy.

### 8.5. Bước bốn: chứng minh phục hồi

Chạy từng lệnh, kiểm tra kết quả trước khi tiếp tục:

```bash
sudo dpkg --audit
sudo apt-get check
dpkg-query -W -f='${Status}\n' hello
hello --version
```

Tiêu chí của ca này:

- `dpkg --audit` không còn báo gói dở dang.
- `apt-get check` hoàn tất không có lỗi phụ thuộc.
- Trạng thái `hello` là `install ok installed`.
- Chương trình chạy được và hiển thị phiên bản.

Tiếp theo, trước lần nâng cấp bình thường, chạy `sudo apt-get --error-on=any update`. Khi các nguồn cần thiết đã cập nhật hợp lệ, xem kế hoạch bằng `sudo apt-get -s upgrade`. Chỉ thực hiện giao dịch thật nếu còn gói cần cập nhật và danh sách thay đổi phù hợp.

**Kết luận ca:** giao dịch bị ngắt ở giai đoạn cấu hình, không phải repository hỏng. Phục hồi được chứng minh bằng trạng thái gói, kiểm tra phụ thuộc và thử chương trình, không chỉ bằng việc lệnh sửa đã hết báo lỗi. Với gói dịch vụ thật, phải thêm kiểm tra dịch vụ và chức năng phục vụ người dùng.

## 9. Điều kiện kết thúc và bàn giao

Một lần sửa chỉ đủ điều kiện kết thúc khi có bằng chứng tương ứng với nhánh lỗi:

| Nhánh | Bằng chứng cần có |
|---|---|
| APT lấy chỉ mục | Các nguồn cần thiết được tải/xác minh; không dùng cảnh báo chỉ mục cũ làm bằng chứng thành công |
| dpkg/phụ thuộc | Audit không còn giao dịch dở, kiểm tra phụ thuộc không lỗi, phiên bản/trạng thái đúng |
| Snap refresh | Change đúng ID đã `Done`, revision/channel phù hợp, không còn task lỗi mới |
| Ứng dụng/dịch vụ | Chạy được chức năng cần thiết, log mới không lặp lỗi liên quan |
| Cô lập nguồn lỗi | Nêu rõ nguồn đang tắt và phần mềm nào tạm mất đường cập nhật |

APT/dpkg không cung cấp một nút hoàn tác toàn bộ giao dịch tương đương snapshot máy ảo. Không giả định hạ phiên bản sẽ khôi phục dữ liệu ứng dụng. Khi có thay đổi nguồn/cấu hình, lưu bản trước đó và chỉ hoàn nguyên phần thay đổi đã xác định nếu cần.

Mẫu biên bản ngắn:

```text
Thời điểm và máy:
Lệnh hoặc change ID gặp lỗi:
Thông báo gốc:
Giả thuyết đã kiểm chứng:
Thay đổi đã thực hiện:
Bằng chứng sau sửa:
Nguồn/hold/chính sách còn tạm thời:
Việc tiếp theo và người chịu trách nhiệm:
```

Nếu vẫn bị chặn, bàn giao log đã che bí mật cùng phiên bản Ubuntu, kiến trúc, phiên bản APT/snapd, trạng thái dung lượng và các bước đã thử. Với I/O error, mất dữ liệu hoặc kế hoạch sửa đòi gỡ các gói nền tảng, dừng thay đổi và chuyển cho người phụ trách thay vì ép công cụ hoàn tất.

## 10. Những nguyên tắc cần nhớ

1. Xác định lỗi ở giai đoạn nào trước khi chọn lệnh sửa.
2. Giữ bằng chứng; mỗi lần chỉ thay đổi một nguyên nhân có cơ sở.
3. Không xóa lock, cơ sở dữ liệu quản lý gói hoặc state snapd.
4. Không tắt xác thực, TLS hay cơ chế cô lập để vượt lỗi cập nhật.
5. Mô phỏng kế hoạch cài/gỡ, nhưng vẫn phải kiểm chứng giao dịch thật.
6. “Không còn lỗi lệnh” và “dịch vụ đã phục hồi” là hai tiêu chí khác nhau.

