# Kiểm tra kết quả autoinstall và lần chạy đầu của cloud-init qua trạng thái, nhật ký và cấu hình thực tế

Một máy Ubuntu đã hiện màn hình đăng nhập chưa chắc đã hoàn tất cấu hình tự động. SSH có thể hoạt động trong khi cloud-init còn cài gói hoặc chạy kịch bản. Ngược lại, cloud-init kết thúc không có lỗi cũng chưa chứng minh máy có đúng cấu hình mà bạn cần.

Bài học thuộc nhóm **Tự động hóa vận hành** của Linux, tập trung nghiệm thu máy vừa cài bằng autoinstall. Môi trường thực hành là Ubuntu Server LTS dùng systemd và cloud-init; Ubuntu Desktop có thể dùng bộ quản lý mạng khác. Không suy tên dịch vụ hay định dạng đầu ra chỉ từ tên bản LTS: cần kiểm tra phiên bản cài thực tế.

## 1. Mục tiêu và nguyên tắc nghiệm thu

Sau bài học, bạn có thể:

- Phân biệt nhật ký trình cài đặt với cloud-init trên hệ điều hành đã cài.
- Đọc trạng thái, mã thoát và nhật ký theo đúng lần khởi động.
- Đối chiếu ý định cấu hình với tài khoản, gói, mạng và tệp thực tế.
- Lập kết luận có bằng chứng thay vì chỉ ghi “cài thành công”.

Dùng ba lớp bằng chứng:

| Lớp | Câu hỏi cần trả lời | Chưa chứng minh được điều gì? |
|---|---|---|
| Autoinstall | Trình cài nhận cấu hình nào, có hoàn tất công việc không? | Các tác vụ cloud-init trên hệ điều hành đích đã xong |
| Cloud-init | Đã chạy đúng nguồn dữ liệu, các giai đoạn có lỗi không? | Mọi yêu cầu vận hành đều đúng |
| Hệ thống thực tế | Người dùng, gói, mạng và kết quả bootstrap có đúng không? | Ai tạo ra kết quả đó, nếu thiếu nhật ký đối chiếu |

**Điều kiện làm bài:** có quyền quản trị máy thử nghiệm do bạn quản lý, quyền đọc nhật ký bằng `sudo`, và bản yêu cầu cấu hình để đối chiếu. Nên giữ console của máy ảo nếu SSH chưa sử dụng được.

Các bước chẩn đoán dưới đây chủ yếu chỉ đọc. Không chạy lại installer, phân vùng đĩa, sửa mạng hay cài thêm gói để “làm cho kết quả kiểm tra xanh”. Làm vậy sẽ che mất lỗi của quá trình tự động hóa ban đầu.

## 2. Tách môi trường cài đặt khỏi hệ điều hành đích

Cloud-init có thể chạy ở hai nơi:

1. **Môi trường cài đặt tạm thời:** khởi động từ ISO; cloud-init có thể đưa dữ liệu autoinstall cho Subiquity.
2. **Hệ điều hành đích:** hệ thống trên đĩa, khởi động sau khi cài; cloud-init xử lý phần cấu hình dành cho lần chạy đầu.

Cloud-init không tự thực thi các chỉ thị autoinstall của Subiquity. Trong dữ liệu cung cấp theo kiểu cloud-config, chỉ thị cloud-init đặt ngoài `autoinstall` tác động đến môi trường tạm thời; phần dành cho hệ điều hành đích đặt dưới `autoinstall.user-data`. Đây là nguyên nhân phổ biến của tình trạng “lệnh đã chạy nhưng khởi động lại không thấy kết quả”. [Tài liệu tương tác cloud-init và autoinstall](https://canonical-subiquity.readthedocs-hosted.com/en/latest/explanation/cloudinit-autoinstall-interaction.html).

Trước khi đánh giá, xác định máy đang ở đâu:

```bash
cat /etc/os-release
findmnt /
date -Is
uptime -s
cloud-init --version
```

Đối chiếu nguồn gắn của `/` với đĩa hệ điều hành dự kiến và thông tin console. Chỉ riêng `/etc/os-release` không phân biệt được live ISO với Ubuntu đã cài vì cả hai đều có thể báo cùng phiên bản.

Trên máy đã cài bằng Ubuntu installer, tệp `/var/log/installer/autoinstall-user-data` là cấu hình được tạo để có thể lặp lại việc cài đặt. Nó hữu ích khi đối chiếu, nhưng không phải biên bản chứng minh mọi thao tác đã thành công. [Tạo cấu hình autoinstall](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/creating-autoinstall-configuration.html).

```bash
sudo ls -lah /var/log/installer
sudo test -f /var/log/installer/autoinstall-user-data
```

Đọc riêng những phần liên quan trong bản cấu hình này khi cần. Không đưa nguyên tệp vào ticket công khai: có thể chứa hash mật khẩu, địa chỉ nội bộ hoặc thông tin xác thực.

Khi cài đặt chưa hoàn tất, nhật ký `/var/log/installer` ở môi trường live là nguồn cần xem; báo cáo crash có thể nằm trong `/var/crash`. Đừng tìm trạng thái lần boot đầu của hệ điều hành đích trong khi máy vẫn đang ở installer. [Tham chiếu autoinstall](https://canonical-subiquity.readthedocs-hosted.com/en/latest/reference/autoinstall-reference.html), [xử lý lỗi installer](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/report-bugs.html).

## 3. Kiểm tra cloud-init đã kết thúc như thế nào

### 3.1. Đọc trạng thái trước, chờ có giới hạn sau

```bash
sudo cloud-init status --long
```

Cần phân biệt:

| Trường hoặc trạng thái | Cách đọc |
|---|---|
| `running` | Chưa nghiệm thu các tác vụ còn chạy |
| `done` | Đã kết thúc, chưa đủ để kết luận đúng yêu cầu |
| `extended_status` có `degraded` | Có vấn đề cần xem xét dù đã kết thúc |
| `errors`, `recoverable_errors` | Đọc chi tiết, không bỏ qua chỉ vì máy đăng nhập được |
| `boot_status_code` | Giải thích việc bật/tắt cloud-init |
| `detail` hoặc `datasource` | Đối chiếu nguồn dữ liệu với cách cấp cấu hình dự kiến |

Nếu cloud-init bị `disabled` ngoài dự kiến, kiểm tra lý do thay vì xem đó là thành công. Ví dụ marker vô hiệu hóa hoặc không phát hiện datasource là hai nhánh khác nhau. [Ý nghĩa trạng thái cloud-init](https://docs.cloud-init.io/en/latest/howto/status.html).

Từ shell đăng nhập độc lập, có thể chờ tối đa 5 phút:

```bash
if sudo timeout 300 cloud-init status --wait --long; then
    ci_rc=0
else
    ci_rc=$?
fi
printf 'cloud_init_check_rc=%s\n' "$ci_rc"
```

Cấu trúc `if` giữ được mã thoát khác 0, kể cả khi shell gọi có chế độ dừng khi lỗi. Không chèn `echo` trước khi lưu `$?`, và không nối `|| true` rồi mất dấu lỗi.

Với phiên bản hỗ trợ cơ chế mã thoát hiện hành:

- `0`: cloud-init không báo lỗi; vẫn cần kiểm tra trạng thái hoàn tất và cấu hình thực tế.
- `1`: lỗi nghiêm trọng của cloud-init.
- `2`: hoàn tất nhưng có lỗi có thể phục hồi; chưa tự động chấp nhận.
- `124`: lệnh `timeout` đã hết thời gian chờ, không phải mã thành công của cloud-init.

Mã khác cần phân biệt lỗi của lệnh kiểm tra, quyền truy cập hoặc môi trường. Phiên bản cũ có thể báo lỗi khác; xem `cloud-init status --help`. Nếu cần phân tích tự động và phiên bản hỗ trợ, dùng `cloud-init status --format json` thay vì tách chuỗi đầu ra cho người đọc. [Tham chiếu CLI](https://docs.cloud-init.io/en/latest/reference/cli.html).

**Không đặt lệnh chờ này trong `bootcmd` hoặc `runcmd`.** Nó có thể chờ chính cloud-init hoàn tất trong khi cloud-init đang chờ lệnh đó kết thúc, gây bế tắc. [Hướng dẫn chẩn đoán cloud-init](https://docs.cloud-init.io/en/latest/howto/debugging.html).

### 3.2. Tìm giai đoạn đang lỗi

Các giai đoạn chính đi theo thứ tự Detect → Local → Network → Config → Final. Tên unit Network khác nhau giữa các bản cloud-init; thường gặp `cloud-init.service` ở bản cũ và `cloud-init-network.service` ở bản mới.

| Giai đoạn | Unit thường gặp | Điểm kiểm tra |
|---|---|---|
| Local | `cloud-init-local.service` | Phát hiện datasource, chuẩn bị mạng |
| Network | Một trong hai tên nêu trên | Xử lý dữ liệu sau khi có mạng |
| Config | `cloud-config.service` | Các module cấu hình |
| Final | `cloud-final.service` | Gói, kịch bản và tác vụ cuối |

[Tài liệu các giai đoạn khởi động](https://docs.cloud-init.io/en/latest/explanation/boot.html).

Khám phá unit có thật trên máy trước:

```bash
systemctl list-unit-files 'cloud*'
systemctl --failed
systemctl list-jobs
systemctl status cloud-final.service --no-pager -l
```

Unit kiểu oneshot hoàn thành có thể hiện `active (exited)`; không cần một tiến trình cloud-init chạy thường trực mới là đúng. Ngược lại, unit được `enabled` chỉ nói về cấu hình kích hoạt, không chứng minh tác vụ thành công. [Tham chiếu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Một điểm dễ nhầm: module `runcmd` chuẩn bị kịch bản; `scripts_user` mới thực thi nó trong Final. Thấy bước chuẩn bị xong không có nghĩa toàn bộ lệnh đã chạy. [Tham chiếu module Runcmd](https://docs.cloud-init.io/en/latest/reference/modules.html#runcmd).

## 4. Đọc đúng nhật ký và đúng lần khởi động

### 4.1. Chọn nguồn bằng chứng

| Nguồn | Dùng để tìm |
|---|---|
| `/var/log/installer/` | Diễn biến cài đặt bằng Subiquity và công cụ liên quan |
| `/var/log/cloud-init.log` | Module, datasource và diễn biến cloud-init chi tiết |
| `/var/log/cloud-init-output.log` | Đầu ra của các giai đoạn, đặc biệt kịch bản người dùng |
| `/run/cloud-init/ds-identify.log` | Lý do nhận diện nền tảng/datasource ở boot hiện tại |
| `/run/cloud-init/cloud-init-generator.log` | Quyết định bật/tắt sớm nếu bản cài có tệp này |

Các tệp trong `/var/log` có thể nối tiếp nhiều lần boot; dữ liệu trong `/run` không phải kho lưu lịch sử qua reboot. [Tham chiếu log cloud-init](https://docs.cloud-init.io/en/latest/reference/user_files.html).

```bash
sudo tail -n 120 /var/log/cloud-init.log
sudo tail -n 120 /var/log/cloud-init-output.log
sudo grep -nEi 'warning|error|traceback|failed' /var/log/cloud-init.log
```

Tìm từ khóa chỉ để định vị. Sau đó đọc các dòng trước/sau để hiểu nguyên nhân và timestamp. Có chữ “error” chưa chắc là lỗi chặn; không có chữ đó cũng không chứng minh mọi yêu cầu đều đúng.

### 4.2. Giới hạn journal theo boot

```bash
sudo journalctl --list-boots
sudo journalctl -b -o short-iso --no-pager \
    -u cloud-init-local.service \
    -u cloud-init.service \
    -u cloud-init-network.service \
    -u cloud-config.service \
    -u cloud-final.service
```

`-b` chọn boot hiện tại; unit không tồn tại ở bản cài sẽ không có bản ghi. Nếu đã reboot sau lần đầu, chọn boot tương ứng từ `--list-boots`, chẳng hạn `-b -1` chỉ khi lần boot trước đúng là lần cần xem. Journal có thể không còn lịch sử nếu chưa lưu bền hoặc đã bị dọn. [Tham chiếu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Ghi nhận ít nhất: boot nào, thời điểm lỗi, giai đoạn/module, thông báo đầu tiên có ý nghĩa, và yêu cầu cấu hình liên quan. Không chỉ sao chép dòng cuối cùng “failed”.

## 5. Đối chiếu cấu hình thực tế

Một yêu cầu nên có phép kiểm tra độc lập với nhật ký của công cụ đã tạo ra nó.

| Yêu cầu | Lệnh chỉ đọc | Điều phải đối chiếu |
|---|---|---|
| Đúng hệ điều hành, kernel | `cat /etc/os-release`, `uname -r` | Phiên bản yêu cầu |
| Đúng hostname | `hostnamectl --static` | Tên máy đã thống nhất |
| Đúng người dùng | `getent passwd opsadmin`, `id opsadmin` | Tài khoản, shell và nhóm dự kiến |
| Đúng múi giờ | `timedatectl show -p Timezone --value` | Múi giờ trong yêu cầu |
| Đúng mount | `findmnt /`, `lsblk -f` | Thiết bị, filesystem, điểm gắn dự kiến |
| Có sản phẩm của bootstrap | `stat`, `cat` trên tệp không nhạy cảm | Nội dung, chủ sở hữu và quyền |

Không cần đọc `/etc/shadow`, khóa riêng hay token để xác minh một người dùng tồn tại.

### Gói APT và dịch vụ là hai phép kiểm tra khác nhau

```bash
dpkg-query -W -f='${Package}\t${Status}\t${Version}\n' curl
```

Tìm trạng thái `install ok installed`; có tên gói trong cơ sở dữ liệu chưa chắc gói đã được cấu hình xong. `dpkg-query` chỉ tra gói Debian, không xác minh gói Snap. Nếu yêu cầu có Snap, đối chiếu thêm `snap list`. [Tham chiếu dpkg-query](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

Với dịch vụ được yêu cầu, kiểm tra unit tương ứng bằng `systemctl status`, rồi kiểm tra khả năng phục vụ thực tế theo giao thức của ứng dụng. “Đã cài gói”, “unit không failed” và “ứng dụng dùng được” là ba kết luận khác nhau.

### Mạng: cấu hình khai báo không đồng nghĩa trạng thái đang chạy

```bash
sudo netplan get network.ethernets
ip -br address
ip route
resolvectl status
```

`netplan get` cho góc nhìn YAML đã hợp nhất; các lệnh sau cho địa chỉ, route và DNS đang hoạt động. Đối chiếu đúng interface, cơ chế DHCP/tĩnh và mạng được phép. Không yêu cầu địa chỉ cố định nếu đặc tả dùng DHCP. [Tham chiếu Netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Không chạy `netplan apply` trong bước nghiệm thu chỉ đọc. Trên máy trạm, không mặc định renderer là networkd. Cũng lưu ý `netplan status` ở các bản hiện hành có thể cố khởi động systemd-networkd nếu nó không bị mask, nên không xem mọi lệnh có tên “status” đều tuyệt đối không có tác dụng phụ. [Tham chiếu Netplan status](https://netplan.readthedocs.io/en/stable/netplan-status/).

Nếu cần xác minh kết nối hoặc DNS, chỉ truy vấn đích được quản trị viên cho phép. Một địa chỉ IP hoạt động không tự chứng minh phân giải tên hoạt động.

## 6. Thực hành xuyên suốt: nghiệm thu máy ops-lab-01

### 6.1. Đề bài và dữ kiện

Bạn quản lý một máy ảo Ubuntu Server 24.04 LTS vừa được cài bằng autoinstall. Đây là lần boot đầu trên đĩa hệ điều hành, không phải phiên live ISO. Yêu cầu đã thống nhất:

| Hạng mục | Kết quả cần có |
|---|---|
| Hostname | `ops-lab-01` |
| Tài khoản quản trị | `opsadmin`, thuộc nhóm `sudo` |
| Gói Debian | `curl` được cài hoàn chỉnh |
| Mạng | Ethernet dùng DHCP; có route và DNS của mạng lab |
| Múi giờ | `Asia/Ho_Chi_Minh` |
| Tệp phiên bản | `/etc/lab-bootstrap-version`, nội dung `bootstrap-v1` |
| Dấu kết thúc kịch bản | `/var/lib/lab-bootstrap/ready`, nội dung `bootstrap-v1` |

Phần identity, storage, network và packages đã nằm trong cấu hình cài đặt được phê duyệt. Đoạn **trích** sau giải thích riêng phần cloud-init trên hệ điều hành đích; không phải tệp autoinstall hoàn chỉnh và không dùng để cài lại máy:

```yaml
#cloud-config
autoinstall:
  version: 1
  user-data:
    timezone: Asia/Ho_Chi_Minh
    write_files:
      - path: /etc/lab-bootstrap-version
        owner: root:root
        permissions: '0644'
        content: |
          bootstrap-v1
    runcmd:
      - [sh, -eu, -c, 'install -d -m 0755 /var/lib/lab-bootstrap; printf "bootstrap-v1\n" > /var/lib/lab-bootstrap/ready']
```

Đặt toàn bộ câu lệnh shell liên quan trong cùng một lần gọi `sh -eu` giúp bước ghi dấu không chạy nếu việc tạo thư mục thất bại. Dấu này chỉ đánh dấu đoạn bootstrap trên, không khẳng định mọi phần của autoinstall đều đúng.

**Nhiệm vụ:** thu thập trạng thái, đọc nhật ký, kiểm tra từng yêu cầu, rồi kết luận đạt/chưa đạt. Không sửa máy trước khi ghi bằng chứng.

### 6.2. Lời giải đối chiếu

**Bước 1: xác định ngữ cảnh.** Chạy nhóm lệnh ở mục 2, lưu phiên bản Ubuntu, cloud-init, thời gian và nguồn mount của `/`. Xác nhận đã thoát live ISO.

**Bước 2: kiểm tra trạng thái.** Chạy khối chờ có giới hạn ở mục 3. Không nghiệm thu nếu còn `running`, hết thời gian, có lỗi chưa giải thích hoặc bị vô hiệu hóa ngoài dự kiến.

**Bước 3: đọc nhật ký của chính lần boot này.** Dùng journal và hai tệp log ở mục 4. Đối chiếu nguồn dữ liệu và việc thực thi tác vụ cuối; xem thêm thư mục installer nếu yêu cầu cài đặt chưa khớp.

**Bước 4: kiểm chứng sản phẩm thực tế.**

```bash
hostnamectl --static
getent passwd opsadmin
id opsadmin
timedatectl show -p Timezone --value
dpkg-query -W -f='${Package}\t${Status}\n' curl

sudo stat -c '%U:%G %a %n' /etc/lab-bootstrap-version
sudo cat /etc/lab-bootstrap-version
sudo stat -c '%U:%G %a %n' /var/lib/lab-bootstrap/ready
sudo cat /var/lib/lab-bootstrap/ready

sudo netplan get network.ethernets
ip -br address
ip route
resolvectl status
```

Kết quả kỳ vọng, không phải đầu ra đã đo trên máy của bạn:

- Hostname, múi giờ, tài khoản và nhóm khớp bảng yêu cầu.
- `curl` hiện `install ok installed`.
- Tệp phiên bản có `root:root`, quyền `644`, đúng nội dung.
- Tệp dấu tồn tại, đúng nội dung; đối chiếu thời điểm với nhật ký.
- Interface Ethernet lab có lease DHCP, route và DNS phù hợp. Không dùng một IP minh họa làm điều kiện đạt.

**Bước 5: lập kết luận.** Chỉ ghi đạt khi cả ba lớp bằng chứng phù hợp. Nếu trạng thái sạch nhưng tệp dấu không có, kết luận **chưa đạt yêu cầu bootstrap**, không tự tạo tệp để hoàn tất bài.

Cách thu hẹp ngay trong tình huống đó:

1. Tệp phiên bản cũng không có: kiểm tra dữ liệu có đi vào đúng `autoinstall.user-data` và đúng máy/instance hay không.
2. Tệp phiên bản có nhưng tệp dấu không có: ưu tiên xem đầu ra kịch bản và Final; chưa thể kết luận nguyên nhân chỉ từ hai phép kiểm tra này.
3. Nhật ký nói ghi thành công nhưng tệp không còn: kiểm tra timestamp, đúng boot, đúng đường dẫn và khả năng bị thao tác khác thay đổi.

Các nhánh trên là giả thuyết để điều tra, không phải chẩn đoán chắc chắn. Bằng chứng thực tế quyết định bước tiếp theo.

## 7. Những sai lầm cần tránh

- **Chỉ kiểm tra một unit:** cloud-init có nhiều giai đoạn; một unit xong không thay thế trạng thái tổng thể.
- **Chỉ thấy `done` rồi bỏ qua lỗi:** phải đọc trạng thái mở rộng và đối chiếu yêu cầu.
- **Đọc nhầm boot:** lỗi cũ và kết quả mới có thể cùng nằm trong tệp log nối tiếp.
- **Sửa cấu hình rồi reboot và mong mọi thứ chạy lại:** nhiều module chỉ chạy một lần cho mỗi instance. Cloud-init dùng cache và thông tin instance để xác định lần chạy đầu; reboot không đồng nghĩa một instance mới. [Cơ chế xác định first boot](https://docs.cloud-init.io/en/latest/explanation/first_boot.html).
- **Xóa cache, chạy `cloud-init clean` hoặc ép module chạy lại để thử:** có thể làm mất bằng chứng và thay đổi khóa SSH, tài khoản hoặc cấu hình. Chỉ tái hiện trên máy thử nghiệm có thể bỏ đi, với kế hoạch phục hồi; không dùng trên production như bước chẩn đoán mặc định. [Cảnh báo khi chạy lại cloud-init](https://docs.cloud-init.io/en/latest/howto/rerun_cloud_init.html).
- **Chia sẻ log nguyên trạng:** đầu ra kịch bản và cấu hình có thể chứa bí mật. Chỉ gửi phần cần thiết đã che dữ liệu nhạy cảm cho người được phép xem.

## 8. Biên bản nghiệm thu tối thiểu

Dùng mẫu ngắn sau cho máy trong bài:

```text
Máy / môi trường: ops-lab-01 / lab
Ubuntu và cloud-init: <phiên bản thực tế>
Boot được kiểm tra, thời điểm: <boot ID hoặc mốc đối chiếu>
Autoinstall: <nguồn cấu hình và kết quả kiểm tra installer>
Cloud-init: <status, extended_status, mã thoát>
Lỗi/cảnh báo: <không có hoặc nội dung, ảnh hưởng>
Đối chiếu: hostname, user/nhóm, curl, mạng, timezone, hai tệp
Kết luận: ĐẠT / CHƯA ĐẠT
Bằng chứng: <vị trí lưu nội bộ, không chứa bí mật>
Việc còn lại: <nguyên nhân cần điều tra hoặc thay đổi được duyệt>
```

**Tự kiểm tra:** nếu máy đăng nhập được, cloud-init báo đã kết thúc nhưng sai múi giờ, có được nghiệm thu không? Không. Trạng thái công cụ và yêu cầu vận hành là hai lớp kiểm tra khác nhau.

Nguyên tắc cuối cùng: **xác minh đúng hệ thống, đúng lần boot, đúng dữ liệu và đúng kết quả**. Trạng thái cho biết nên điều tra ở đâu; nhật ký giải thích diễn biến; cấu hình thực tế mới trả lời máy đã đáp ứng yêu cầu hay chưa.
