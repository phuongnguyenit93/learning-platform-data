# Diễn tập nâng cấp Ubuntu LTS trên bản sao máy chủ

## 1. Mục tiêu và giới hạn

Bài thực hành tổng hợp của module **OPERATING_SYSTEM_LINUX** nối các kỹ năng quản trị nhân Linux, APT, Snap, dịch vụ, mạng Netplan và chẩn đoán hệ thống thành một quy trình thay đổi có thể kiểm chứng.

Người học cần tạo được ba kết quả:

1. Quyết định **GO/NO-GO** cho đường nâng cấp Ubuntu Server **24.04 LTS → 26.04 LTS** trên một bản sao.
2. Nếu được đề nghị nâng cấp theo kênh bình thường và mọi điều kiện đều đạt, thực hiện có giám sát rồi kiểm tra cả hệ điều hành lẫn dịch vụ.
3. Chứng minh có thể quay lại bản 24.04 bằng **khôi phục ảnh đã kiểm thử**, không bằng hạ phiên bản gói.

Đây là runbook để người học thực hiện trong phòng lab. Tài liệu **không phải biên bản một lần nâng cấp đã chạy**. Những thời gian, ngưỡng và cấu hình dưới đây là yêu cầu thiết kế của lab; các ô kết quả quan sát phải do người thực hành điền.

> Không chạy trên máy chủ thật. Không đổi bản phân phối bằng cách sửa tên bản phát hành trong nguồn APT. Không dùng cờ development/proposed, tùy chọn ép nâng cấp hoặc chế độ tự trả lời mọi câu hỏi. Không có đề nghị nâng cấp phù hợp trên chính máy lab thì dừng ở nhánh NO-GO.

Canonical hướng dẫn nâng cấp LTS theo từng LTS liền kề, đọc release notes và dùng công cụ nâng cấp bản phát hành cho Ubuntu Server. Tham khảo [hướng dẫn nâng cấp chính thức](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/) trước khi thao tác.

## 2. Đề bài: máy chủ web trong mạng cô lập

### 2.1. Tình huống và giả định

Một nhóm vận hành muốn đánh giá việc đưa máy chủ web nội bộ từ 24.04 sang 26.04. Máy gốc được giữ nguyên. Bạn chỉ làm việc với **bản sao máy ảo**, không chuyển người dùng thật sang bản sao.

Môi trường mẫu của bài:

| Thành phần | Quy ước lab |
|---|---|
| Máy nguồn | Ubuntu Server 24.04 LTS, đã có nginx và OpenSSH |
| Máy diễn tập | `lts-rehearsal`, bản sao đầy đủ, không dùng ổ ghi chung với máy nguồn |
| Tài nguyên dự kiến | 4 vCPU, RAM 4 GiB, đĩa hệ thống 40 GiB; phải đo lại dung lượng trống |
| Mạng thử | VLAN/virtual switch riêng, ví dụ `10.77.0.0/24` nếu không trùng mạng hiện có |
| Địa chỉ bản sao | Ví dụ `10.77.0.10`; chỉ dùng sau khi xác nhận địa chỉ còn trống |
| Máy kiểm tra | Một máy khác trong cùng mạng thử, có curl và SSH |
| Kết nối ngoài | Chỉ đủ truy cập nguồn cập nhật được phép; không có đường tới dịch vụ sản xuất |
| Dữ liệu | Nội dung web giả lập, không có dữ liệu khách hàng, cơ sở dữ liệu hay dịch vụ ghi ngoài VM |
| Thời gian khôi phục mục tiêu | RTO không quá 20 phút, đo từ lúc quyết định khôi phục đến khi dịch vụ đạt kiểm thử |
| Mức mất dữ liệu mục tiêu | RPO bằng 0 so với điểm đóng băng dữ liệu lab trước nâng cấp |

Các con số trên **không phải cấu hình tối thiểu chính thức** của Ubuntu và không bảo đảm đủ cho một máy chủ khác. Nếu máy thật có database, cluster, container, mã hóa ràng buộc TPM hay ổ dữ liệu ngoài VM, phải thiết kế thêm quy trình riêng trước khi áp dụng bài này.

RTO là thời gian khôi phục chấp nhận được. RPO là lượng dữ liệu có thể mất khi quay lại bản sao lưu. Trong lab này, không có ghi nghiệp vụ sau điểm đóng băng, nên mục tiêu RPO bằng 0 có thể kiểm chứng bằng nội dung và checksum.

### 2.2. Cô lập trước lần bật đầu tiên

Thực hiện ở trình quản lý máy ảo:

1. Tạo clone đầy đủ theo quy trình được hỗ trợ của nền tảng, gồm mọi đĩa cần thiết và cấu hình boot tương ứng.
2. Ngắt NIC của clone trước khi bật. Xác nhận không gắn nhầm ổ hay thư mục ghi dùng chung.
3. Từ console, kiểm tra danh tính máy, mạng tĩnh, cloud-init, lịch cron và các systemd timer.
4. Loại bỏ hoặc thay thế cấu hình gửi email, webhook, backup đẩy ra ngoài, replication và thông tin xác thực sản xuất. Chỉ vô hiệu hóa những tác vụ đã xác định; không tắt hàng loạt dịch vụ hệ thống.
5. Cấp MAC, IP và hostname riêng. Dùng quy trình tạo clone của nền tảng để bảo đảm machine-id và SSH host key phù hợp; không sao chép danh tính sang mạng sản xuất hoặc xóa các tệp này một cách tùy tiện.
6. Chỉ nối NIC với mạng lab sau khi người kiểm tra xác nhận ranh giới cách ly.

Mở được **console ngoài băng** của VM và đăng nhập bằng tài khoản quản trị trước khi bắt đầu. SSH là một kênh thuận tiện, không phải con đường cứu hộ duy nhất. Không nối lại clone vào mạng sản xuất để “thử cho giống thật”.

## 3. Hồ sơ bằng chứng và trạng thái ban đầu

### 3.1. Bắt đầu nhật ký

Các lệnh shell trong bài dành cho **Bash bên trong máy Ubuntu lab**, không phải máy nguồn hay máy quản lý VM. Đăng nhập bằng tài khoản có quyền sudo.

```bash
umask 077
EVIDENCE="$HOME/lts-rehearsal-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$EVIDENCE"
printf 'UTC=%s\nHOST=%s\n' "$(date -u --iso-8601=seconds)" "$(hostname)" \
  | tee "$EVIDENCE/session.txt"
```

Ghi thêm tên/ID VM và ảnh chụp màn hình cấu hình NIC từ trình quản lý VM. Trước mỗi nhóm lệnh làm thay đổi hệ thống, kiểm tra lại hostname và VM ID.

Khi đăng nhập lại sau reboot, gán `EVIDENCE` về đúng thư mục vừa tạo, không vô tình tạo một hồ sơ khác. Sao chép hồ sơ sang nơi lưu bằng chứng ngoài VM trước các lần khôi phục. Tệp cấu hình và log có thể chứa địa chỉ nội bộ hoặc bí mật, vì vậy giữ quyền truy cập giới hạn.

### 3.2. Thu thập baseline chỉ đọc

```bash
{
  date -u --iso-8601=seconds
  hostnamectl
  cat /etc/os-release
  dpkg --print-architecture
  uname -r
  ip -br address
  ip route
  lsblk -f
  findmnt /
  df -hT / /var /boot
  df -i / /var /boot
  systemctl --failed --no-pager
  dpkg --audit
  apt-mark showhold
} 2>&1 | tee "$EVIDENCE/baseline.txt"
```

Nếu máy dùng UEFI, kiểm tra thêm `findmnt /boot/efi` và `df -hT /boot/efi`. Với mount riêng cho `/var`, `/boot`, dữ liệu web hoặc vùng tải gói, phải xem từng filesystem thực tế. Dung lượng trống trên `/` không bù được cho một `/boot` đã đầy; inode cũng có thể cạn dù còn nhiều GiB.

Xác nhận `VERSION_ID="24.04"` và kiến trúc mong đợi. Không lấy riêng `uname -r` để kết luận phiên bản Ubuntu: kernel đang chạy và bản phát hành hệ điều hành là hai thông tin khác nhau.

Kiểm tra thêm:

```bash
sudo nginx -t
sudo sshd -t
systemctl status nginx --no-pager
systemctl status ssh.service ssh.socket --no-pager
sudo ss -lntup
sudo netplan get
resolvectl status
dpkg-query -W nginx openssh-server ubuntu-release-upgrader-core
```

OpenSSH có thể dùng socket activation. Ghi rõ unit nào đang phục vụ theo thiết kế; không kết luận lỗi chỉ vì một unit còn lại không active. Với renderer không dùng systemd-resolved, dùng cách kiểm tra DNS tương ứng thay cho việc mặc định coi `resolvectl` là bắt buộc.

`netplan get` giúp đọc cấu hình, chưa chứng minh đường mạng hoạt động. Không chạy `netplan apply` chỉ để thu baseline.

Nếu có Snap:

```bash
if command -v snap >/dev/null 2>&1; then
  snap list | tee "$EVIDENCE/snap-before.txt"
  snap changes | tee "$EVIDENCE/snap-changes-before.txt"
fi
```

Ghi track/channel và revision của Snap có liên quan. Trạng thái cập nhật Snap phải được xem riêng; nâng cấp APT không thay thế kiểm thử ứng dụng Snap.

### 3.3. Tạo phép thử dịch vụ có đầu ra xác định

Với cấu hình nginx mặc định dùng `/var/www/html`, tạo một fixture không chứa bí mật:

```bash
printf 'upgrade-rehearsal: baseline-v1\n' \
  | sudo tee /var/www/html/upgrade-marker.txt >/dev/null
sha256sum /var/www/html/upgrade-marker.txt \
  | tee "$EVIDENCE/marker-before.sha256"
curl --fail --show-error --max-time 5 \
  http://127.0.0.1/upgrade-marker.txt \
  | tee "$EVIDENCE/http-before.txt"
```

Nếu web root khác, xác định vị trí từ cấu hình nginx rồi thay đường dẫn nhất quán trong toàn bộ hồ sơ. Không sửa một tệp bất kỳ rồi cho rằng nó đang được phục vụ.

Từ **máy kiểm tra**, dùng IP lab thực tế:

```bash
curl --fail --show-error --max-time 5 \
  http://10.77.0.10/upgrade-marker.txt
ssh labadmin@10.77.0.10
```

Thay `labadmin` bằng tài khoản thử đã được cấp. Xác minh SSH host key qua console, không bỏ kiểm tra host key khi có cảnh báo. Trong phiên SSH mới, kiểm tra `id` và `sudo -v`. Ghi kết quả, không ghi mật khẩu.

Mức đạt baseline:

- HTTP từ loopback và máy kiểm tra đều thành công, trả đúng `upgrade-rehearsal: baseline-v1`.
- Đăng nhập SSH mới và xác thực sudo thành công.
- Không có lỗi cấu hình nginx/sshd.
- Không có unit failed chưa được giải thích và chấp thuận trước.
- Mạng, DNS, mount và gói quan trọng có trạng thái được ghi nhận.

Nếu baseline đã lỗi, sửa và kiểm thử lại trên clone trước. Không dùng nâng cấp bản phát hành như một biện pháp sửa lỗi chưa chẩn đoán.

## 4. Thiết kế rollback và bắt buộc thử khôi phục

### 4.1. Hai lớp bảo vệ

Dùng hai lớp tách biệt:

- **Ảnh VM đầy đủ ngoài VM:** bản sao đĩa cùng metadata khởi động, bộ điều khiển và firmware cần thiết. Đây là điểm có thể dựng lại khi ổ hoặc snapshot chain không còn dùng được.
- **Điểm khôi phục nhanh của clone:** snapshot/checkpoint nhất quán trên nền tảng có hỗ trợ, phục vụ quay lại nhanh trong lab.

Snapshot trên cùng datastore không phải bản sao lưu độc lập. Lưu riêng cấu hình hypervisor cần để gắn lại đúng đĩa và boot mode. Nếu có UEFI NVRAM, trạng thái vTPM hoặc khóa giải mã, phải biết chính xác cách nền tảng sao lưu và phục hồi chúng. Không tiếp tục nếu chưa kiểm thử phần đó.

Bài chọn phương án dễ kiểm chứng: dữ liệu giả lập nằm trong VM, ngừng ghi rồi tắt máy sạch để tạo ảnh. Nếu không thể tắt máy, cần một quy trình nhất quán ứng dụng khác; không coi snapshot khi đang ghi là tương đương.

### 4.2. Thử restore trước khi cho phép nâng cấp

1. Ngừng mọi nguồn ghi vào dữ liệu lab và lưu checksum fixture cùng kết quả baseline ra ngoài VM.
2. Tắt clone sạch bằng hệ điều hành. Chờ hypervisor báo đã tắt, không dùng power-off cưỡng bức.
3. Tạo ảnh đầy đủ **B0** cùng thông tin boot. Ghi ID, thời điểm, đĩa được bao gồm và nơi lưu.
4. Khôi phục B0 thành VM kiểm thử riêng **restore-check**, NIC ban đầu ngắt.
5. Chỉ bật restore-check trên mạng cô lập. Không để hai VM cùng IP/MAC hoạt động trên cùng mạng; tắt hoặc ngắt NIC clone diễn tập trước.
6. Kiểm tra boot, đăng nhập console, mount, HTTP, SSH mới và checksum fixture.
7. Đo thời gian thực tế. Nếu quá 20 phút hoặc thiếu bất kỳ đĩa/dữ liệu nào, kết luận rollback chưa đạt.
8. Tắt restore-check, giữ B0 và trở về clone diễn tập. Chưa được nâng cấp chỉ vì tác vụ “backup completed” trên giao diện.

Đây là **bằng chứng restore**, khác với việc đọc danh sách snapshot. Không cần phá hỏng máy nguồn để chứng minh khôi phục.

### 4.3. Điểm quay lại ngay trước nâng cấp

Sau khi hoàn tất cập nhật 24.04 ở mục 6 và xác nhận baseline vẫn đạt, đóng băng dữ liệu lần cuối. Tạo ảnh/điểm khôi phục **R0-pre-release** theo phương thức đã thử.

Nếu R0 khác B0 do có cập nhật gói hoặc cấu hình, phải thử restore **chính R0** vào restore-check và chạy lại kiểm thử. Ghi R0 là điểm rollback được chấp thuận; không gọi B0 cũ là trạng thái ngay trước nâng cấp.

| Nội dung phải có trong phiếu rollback | Người học điền |
|---|---|
| ID ảnh R0, ID VM nguồn của ảnh, thời điểm UTC | ... |
| Danh sách đĩa, boot mode, firmware/metadata đã bao gồm | ... |
| Nơi lưu độc lập và người có quyền restore | ... |
| Thời gian bắt đầu/kết thúc thử restore | ... |
| Kết quả console, mount, checksum, HTTP và SSH | ... |
| RTO quan sát; có đạt 20 phút không | ... |
| RPO quan sát so với dữ liệu đóng băng | ... |
| Thao tác ngăn hai máy cùng địa chỉ hoạt động | ... |

Không hạ phiên bản hàng loạt bằng APT, không đổi repository về 24.04 và không dùng lại đĩa dữ liệu đã đổi định dạng với OS cũ. Khôi phục toàn bộ tập trạng thái đã kiểm thử là phương án quay lại của bài.

## 5. Đọc release notes thành danh sách rủi ro

Không xem “nâng cấp thành công” của công cụ là chứng minh ứng dụng tương thích.

Đọc [release notes Ubuntu 26.04 LTS](https://documentation.ubuntu.com/release-notes/26.04/) và [tóm tắt dành cho người dùng 24.04 LTS](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/). Các thay đổi cần chú ý gồm OpenSSH bỏ DSA, chuyển nhà cung cấp sudo mặc định sang sudo-rs, thay đổi Netplan và systemd, cùng thay đổi các dịch vụ phía máy chủ. Đây là lý do phải kiểm thử quản trị từ xa, quyền sudo, mạng và ứng dụng riêng.

Từ inventory thực tế, hoàn thành bảng sau. Một rủi ro không có trên máy được ghi “không áp dụng” kèm bằng chứng, không bỏ trống.

| Vùng rủi ro | Câu hỏi trước GO | Phép thử do lab quy định |
|---|---|---|
| SSH và đặc quyền | Client/khóa, PAM, sudo policy có còn dùng được không? | Đăng nhập mới bằng phương thức được cấp; chạy `sudo -v` |
| Kernel và boot | Có DKMS, driver riêng, filesystem hoặc cấu hình boot đặc biệt không? | Console sau reboot, kernel đang chạy, mount và log boot |
| Netplan và dịch vụ mạng | Có cấu hình route, DNS, VLAN hoặc unit phụ thuộc mạng không? | So sánh địa chỉ/route/DNS, truy cập từ máy kiểm tra |
| nginx và nội dung web | Cấu hình, module hoặc đường dẫn có thay đổi không? | `nginx -t`, HTTP từ hai vị trí, checksum fixture |
| APT/PPA | Có gói không thuộc kho Ubuntu hoặc pin/hold không? | Lập danh sách nguồn, kiểm tra ứng viên gói và phương án hỗ trợ |
| Snap nếu có | Ứng dụng dùng channel nào, dữ liệu nằm ở đâu? | Kiểm tra revision/channel và chức năng ứng dụng thực tế |

Đọc cả phần **Known issues**, các mục Server, Common changes và kiến trúc tương ứng trong [thay đổi và vấn đề đã biết của 26.04](https://documentation.ubuntu.com/release-notes/26.04/changes-since-previous-interim/). Ghi ngày đọc, liên kết mục liên quan, tác động lên inventory, cách giảm rủi ro và tiêu chí kiểm thử. Với gói có migration dữ liệu, cần runbook riêng; không áp dụng bài web tĩnh để suy ra database cũng an toàn.

Nếu đích công cụ đề nghị là 26.04.x, đọc thêm ghi chú point release tương ứng, ví dụ [thay đổi trong 26.04.1](https://documentation.ubuntu.com/release-notes/26.04/1/). Không cố ép chuỗi phiên bản hiển thị phải đúng “26.04.0”.

## 6. Chuẩn bị hệ thống 24.04 và kiểm tra đề nghị cục bộ

### 6.1. Kiểm tra APT trước khi thay đổi

Liệt kê nguồn dạng cũ và deb822, không chỉ tìm tệp `.list`:

```bash
if [ -f /etc/apt/sources.list ]; then
  sudo cat /etc/apt/sources.list
fi
sudo find /etc/apt/sources.list.d -maxdepth 1 -type f \
  \( -name '*.list' -o -name '*.sources' \) -print \
  -exec cat {} \;
apt-mark showhold
sudo dpkg --audit
```

Lưu inventory nguồn với quyền hạn chế. Phân loại kho Ubuntu, PPA và kho nhà cung cấp; kiểm tra hỗ trợ 26.04 của từng phần mềm liên quan. Không thêm repository lạ hoặc bỏ kiểm tra chữ ký để vượt lỗi. Có hold không tự động nghĩa là phải unhold: tìm lý do và đánh giá tác động trước.

Cập nhật gói **trong bản phát hành 24.04** trên clone, có giám sát:

```bash
sudo apt update
sudo apt -s full-upgrade
```

Đọc kế hoạch mô phỏng. Nếu định xóa gói quan trọng hoặc có lỗi dependency, dừng để điều tra. Mô phỏng APT chỉ kiểm tra giao dịch gói hiện tại, **không phải dry-run nâng cấp 26.04**.

Sau khi chấp thuận kế hoạch:

```bash
sudo apt full-upgrade
if [ -e /run/reboot-required ]; then
  cat /run/reboot-required
fi
```

Không thêm `-y`. Nếu có yêu cầu reboot, reboot clone trong lúc console đang sẵn sàng rồi chạy lại baseline. Lặp lại việc kiểm tra cập nhật và package audit cho đến khi không còn thay đổi bắt buộc. Nếu có phased/deferred update còn chặn, lab chọn **NO-GO và chờ/điều tra theo quy trình được duyệt**, không tự thêm tùy chọn để vượt chặn.

Phân biệt ba tình huống: cập nhật gói 24.04, nâng cấp kernel trong 24.04 và nâng cấp bản phát hành sang 26.04. Chỉ tình huống cuối mới dùng công cụ release upgrader.

### 6.2. Chuẩn bị công cụ và chính sách LTS

```bash
command -v do-release-upgrade
grep -E '^Prompt=' /etc/update-manager/release-upgrades
```

Nếu thiếu công cụ, sau khi xác nhận APT lành mạnh, cài gói chính thức:

```bash
sudo apt install ubuntu-release-upgrader-core
```

Chính sách yêu cầu `Prompt=lts`. Nếu chưa đúng, dùng `sudoedit /etc/update-manager/release-upgrades` để thay đúng giá trị và lưu thay đổi vào hồ sơ. Không chuyển sang `normal` để tìm bản interim.

Hoàn tất R0 đã thử restore theo mục 4.3 sau các thay đổi này.

### 6.3. Chỉ kiểm tra đề nghị, chưa nâng cấp

```bash
sudo do-release-upgrade -c 2>&1 | tee "$EVIDENCE/offer-check.txt"
check_rc=${PIPESTATUS[0]}
printf 'offer_check_exit=%s\n' "$check_rc" \
  | tee -a "$EVIDENCE/offer-check.txt"
```

`-c` là kiểm tra có bản nâng cấp, không chứng minh mọi kiểm tra tương thích sẽ đạt. Trong Bash, lấy `PIPESTATUS[0]` ngay sau pipeline để không nhầm mã thoát của `tee` với mã thoát của công cụ.

Ubuntu đã có [thông báo chính thức mở đường 24.04 → 26.04.1](https://discourse.ubuntu.com/t/upgrades-from-ubuntu-24-04-lts-to-ubuntu-26-04-1-lts-now-enabled/88502). Tuy vậy, thông báo công khai không thay thế đầu ra trên máy đang thực hành. Tình trạng đề nghị có thể thay đổi; không suy ra GO từ ngày lịch hay việc đã tải được ISO.

Xử lý đầu ra:

- **Đề nghị 26.04 LTS/26.04.x LTS:** ghi nguyên văn phiên bản và thời điểm, chuyển sang phiếu GO/NO-GO.
- **Không có bản nâng cấp:** kết luận NO-GO cho bước nâng cấp, giữ log và dừng. Vẫn có thể hoàn tất bài kiểm thử restore.
- **Lỗi mạng, TLS, proxy hoặc metadata:** ghi là “không kiểm tra được”, không gộp thành “không có bản mới”.
- **Đề nghị sai đích hoặc cần kênh thử nghiệm:** NO-GO; không sửa metadata, codename hoặc thêm cờ ép để đi tiếp.

### 6.4. Cổng GO/NO-GO

Chỉ đánh dấu GO khi **tất cả** điều kiện sau có bằng chứng:

- [ ] Đúng VM clone, đúng 24.04 LTS, đã cô lập và không còn thông tin truy cập sản xuất.
- [ ] Đã đọc release notes/known issues liên quan; không còn blocker chưa giải quyết.
- [ ] APT khỏe, không có cập nhật bắt buộc tồn đọng hay hold chưa giải thích.
- [ ] Đã reboot khi cần; baseline sau cập nhật 24.04 đạt.
- [ ] Dung lượng và inode ở mọi filesystem liên quan đủ cho kế hoạch, có dự phòng.
- [ ] R0 đã được restore thử đạt, có bản sao độc lập và số đo RTO/RPO.
- [ ] Console, tài khoản quản trị và máy kiểm tra hoạt động.
- [ ] Kiểm tra cục bộ theo chính sách LTS đề nghị đúng nhánh 26.04.
- [ ] Có người theo dõi toàn bộ thao tác và đủ cửa sổ thời gian để rollback.

Ngưỡng dung lượng không đặt bằng một con số chung cho mọi máy. Ghi dung lượng trống thực tế, nhu cầu công cụ tính toán và phần dự phòng cho log, tải gói, boot và snapshot datastore. Nếu chưa xác định được thì NO-GO.

## 7. Thực hiện nâng cấp có giám sát khi đã GO

> Bỏ qua toàn bộ mục này nếu chưa đạt cổng GO. Không chạy một lệnh “thử xem” trên máy chưa có rollback được kiểm thử.

Ưu tiên console VM đã thử đăng nhập. Nếu làm qua SSH, giữ console sẵn sàng và làm theo cảnh báo của công cụ về phiên dự phòng; không mở thêm cổng Internet tùy tiện.

Lệnh nâng cấp bình thường là:

```bash
sudo do-release-upgrade
```

Ghi thời gian bắt đầu. Trước khi chấp thuận giao dịch chính, đọc đích, dung lượng, danh sách gói thêm/xóa và các cảnh báo. Nếu khác với phiếu GO, dừng ở điểm công cụ còn cho phép hủy. Khi bước cài đặt đã bắt đầu, không tắt VM, giết dpkg hay reboot để “quay lại”; dùng quy trình khôi phục từ console khi đã đánh giá trạng thái.

Nhật ký quyết định cần ghi:

| Điểm hỏi | Cách quyết định |
|---|---|
| Tệp cấu hình đã sửa | Xem diff, giữ hoặc hợp nhất theo mục đích của từng tệp; không trả lời một lựa chọn cho mọi tệp |
| Gói dự kiến bị xóa | Kiểm tra vai trò thật và dependency; gói phục vụ truy cập/quản trị không được bỏ qua |
| Phần mềm ngoài kho Ubuntu | Đối chiếu kế hoạch tương thích, không bật lại đồng loạt các nguồn |
| Reboot cuối quy trình | Xác nhận console hoạt động rồi reboot; sau đó mới kiểm tra hệ thống đã nâng cấp |

Dùng [hướng dẫn Canonical về bước nâng cấp và xử lý cấu hình](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/) làm tài liệu thao tác. Số lượng gói, dung lượng tải và thời gian phải lấy từ lần chạy thực tế, không chép ví dụ trong tài liệu.

Sau khi công cụ kết thúc, giữ log ở `/var/log/dist-upgrade/` nếu có và ghi mã lỗi/cảnh báo nguyên văn. Chỉ sao chép log cần thiết ra kho bằng chứng được phép, không công khai toàn bộ cấu hình.

## 8. Kiểm thử sau reboot

### 8.1. Hệ điều hành và quyền quản trị

```bash
{
  date -u --iso-8601=seconds
  cat /etc/os-release
  uname -r
  findmnt /
  df -hT / /var /boot
  df -i / /var /boot
  ip -br address
  ip route
  systemctl --failed --no-pager
  dpkg --audit
} 2>&1 | tee "$EVIDENCE/post-reboot.txt"

sudo journalctl -b -p err --no-pager
sudo sshd -t
sudo nginx -t
sudo apt update
apt-cache policy nginx openssh-server
```

Cần xác nhận phiên bản Ubuntu thuộc 26.04 LTS và kernel đang chạy phù hợp với gói/stack của máy. Không bắt buộc một chuỗi kernel cố định cho mọi image.

Mở **một phiên SSH mới** từ máy kiểm tra, xác minh host key, tài khoản và `sudo -v`. Một phiên SSH cũ còn mở chưa chứng minh người quản trị có thể đăng nhập lại.

### 8.2. Dịch vụ, mạng và dữ liệu

```bash
systemctl is-active nginx
sudo ss -lntup
curl --fail --show-error --max-time 5 \
  http://127.0.0.1/upgrade-marker.txt
sha256sum /var/www/html/upgrade-marker.txt
```

Từ máy kiểm tra, chạy lại curl đến địa chỉ lab. So sánh chính xác nội dung và checksum với baseline. Kiểm tra DNS, route, firewall và mount theo thiết kế; không chỉ ping rồi tuyên bố mạng đạt.

Nếu có ứng dụng Snap, kiểm tra lại `snap list`, `snap changes` và chức năng ứng dụng. Revision có thể thay đổi độc lập với APT; ghi sự thay đổi và kiểm thử, không mặc định giữ nguyên.

Tiêu chí nghiệm thu của lab:

| Phép thử | Kỳ vọng, chưa phải quan sát |
|---|---|
| Boot và release | Đăng nhập console được; OS là 26.04 LTS; không mắc rescue/emergency mode |
| Gói và dịch vụ | Không có lỗi audit; nginx cấu hình hợp lệ; không có unit lỗi mới chưa giải thích |
| Quản trị | Phiên SSH mới và sudo hoạt động bằng phương thức được cấp |
| HTTP | Loopback và máy kiểm tra đều trả đúng fixture, không timeout |
| Dữ liệu | Checksum bằng baseline, đủ các mount bắt buộc |
| Mạng | Đúng IP/route/DNS; không xuất hiện kết nối đến hệ thống sản xuất |
| Nguồn phần mềm | Các nguồn còn bật đều hợp lệ cho đích; không còn nguồn trộn sai bản phát hành |

Không dùng `systemctl reset-failed`, xóa log hoặc xóa gói để làm bảng trông “sạch”. Trước hết ghi nhận và giải thích khác biệt.

## 9. Diễn tập quay lại R0

Ngay cả khi nâng cấp đạt, thực hiện một lần rollback trên clone để chứng minh đường quay lại. Nếu không được đề nghị nâng cấp, dùng thay đổi fixture giả lập để kiểm thử khôi phục; ghi rõ **chưa nâng cấp**, không báo “rollback từ 26.04”.

1. Xuất log, phiếu quyết định và kết quả sau nâng cấp ra ngoài VM.
2. Ghi mốc bắt đầu tính RTO. Ngừng dùng clone nâng cấp, tắt sạch khi có thể.
3. Khôi phục R0 bằng đúng cơ chế đã kiểm thử. Nếu cần tạo VM mới, NIC ban đầu ngắt và VM cũ phải bị cách ly.
4. Bật máy khôi phục, kiểm tra console và đĩa trước, sau đó nối mạng lab.
5. Xác nhận OS trở lại **24.04**, đủ mount và checksum fixture đúng điểm đóng băng.
6. Từ máy kiểm tra, xác nhận HTTP, phiên SSH mới và sudo.
7. Ghi mốc kết thúc khi toàn bộ tiêu chí đạt; tính RTO thực đo và đối chiếu 20 phút.
8. Kiểm tra VM thất bại không tự bật lại bằng cơ chế HA/autostart. Giữ ảnh và log theo thời hạn lab.

Để kiểm chứng ảnh thực sự khôi phục nội dung, có thể đổi fixture trên clone diễn tập thành `rollback-probe-v2` **sau khi đã tạo R0**, kiểm tra thấy nội dung mới, rồi restore và xác nhận trở lại `baseline-v1`. Chỉ sửa fixture giả lập, không cố làm hỏng package database hay cấu hình boot.

**RPO đạt** trong bài nghĩa là dữ liệu ở R0 khớp checksum đã ghi và không có ghi nghiệp vụ cần giữ sau R0. Một máy chủ có giao dịch phát sinh sau backup sẽ cần chiến lược replay/đồng bộ được thiết kế riêng; không thể tuyên bố RPO bằng 0 chỉ vì web đã lên.

## 10. Chẩn đoán và quyết định dừng

| Hiện tượng | Kiểm tra đầu tiên | Quyết định an toàn |
|---|---|---|
| Không có đề nghị nâng cấp | Log `-c`, `Prompt=lts`, khả năng truy cập metadata | NO-GO, không ép đường nâng cấp |
| APT lỗi chữ ký hoặc nguồn trộn bản | Nguồn `.list` và `.sources`, đồng hồ, log APT | Sửa nguyên nhân được xác minh; không tắt xác thực |
| Dung lượng/inode không đủ | Filesystem thật của /var, /boot và datastore | Hoãn, điều chỉnh dung lượng có kiểm soát rồi thử lại |
| Mất SSH | Console, trạng thái mạng, ssh/socket, `sshd -t`, log boot | Không reboot mù; sửa đã hiểu hoặc restore theo runbook |
| Có mạng nhưng HTTP lỗi | `nginx -t`, service, listener, log, web root | Phân biệt lỗi ứng dụng với mạng trước khi sửa |
| Boot lỗi hoặc thiếu mount dữ liệu | Console, boot mode, cấu hình đĩa và ảnh R0 | Khôi phục tập trạng thái đầy đủ đã kiểm thử |
| HTTP lên nhưng checksum khác | Fixture, đúng virtual host, mount và thời điểm backup | Không nghiệm thu dữ liệu chỉ theo mã HTTP |

Trong cửa sổ diễn tập, dành trước ngân sách thời gian cho rollback. Ví dụ, nếu còn ít hơn RTO đã đo cộng phần dự phòng, không tiếp tục một thử nghiệm chẩn đoán không giới hạn. Ghi quyết định và chuyển sang khôi phục.

## 11. Bài nộp và tự đối chiếu

### 11.1. Hồ sơ người học phải nộp

- Sơ đồ clone, mạng cô lập và vị trí backup độc lập.
- Inventory trước thay đổi và bảng rủi ro có dẫn release notes.
- Log kiểm tra đề nghị cục bộ và phiếu GO/NO-GO.
- Bằng chứng restore R0 trước nâng cấp, gồm RTO/RPO thực đo.
- Nếu được nâng cấp: nhật ký quyết định, log, phép thử sau reboot.
- Bằng chứng rollback cuối buổi hoặc restore với fixture giả lập nếu NO-GO.
- Kết luận: có đủ cơ sở lập kế hoạch cho máy thật hay còn thiếu điều gì.

Dùng mẫu sau cho từng phép thử:

| Thời điểm UTC | Bước/VM ID | Kỳ vọng | Quan sát nguyên văn hoặc tệp bằng chứng | PASS/FAIL/CHƯA CHẠY |
|---|---|---|---|---|
| Người học điền | Kiểm tra đề nghị | Đích 26.04 LTS được đề nghị bình thường | Người học điền | CHƯA CHẠY |
| Người học điền | Restore R0 | 24.04 boot, HTTP/SSH/checksum đạt, RTO ≤ 20 phút | Người học điền | CHƯA CHẠY |
| Người học điền | Sau nâng cấp | Đạt toàn bộ bảng nghiệm thu | Người học điền | CHƯA CHẠY |
| Người học điền | Rollback cuối buổi | Trở lại R0 và dịch vụ đạt | Người học điền | CHƯA CHẠY |

Không điền PASS bằng suy đoán. Nếu nhánh nâng cấp bị chặn, đánh dấu “CHƯA CHẠY do NO-GO” và giữ những bằng chứng đã hoàn tất; đó là một quyết định vận hành đúng, không phải lý do tìm cách ép công cụ.

### 11.2. Câu hỏi tự đối chiếu

1. Vì sao `apt full-upgrade` thành công chưa chứng minh có thể lên 26.04?
2. Vì sao phải thử restore đúng R0, không chỉ dựa vào B0 được tạo trước khi cập nhật?
3. Làm sao phân biệt “không có bản mới” với “không truy cập được thông tin bản mới”?
4. Vì sao HTTP 200 chưa đủ để nghiệm thu dữ liệu và quyền quản trị?
5. Nếu backup ở cùng datastore với VM bị mất, lớp bảo vệ nào còn dùng được?
6. Thay đổi cấu hình nào của máy thật khiến kết luận từ lab web tĩnh không còn đủ?

**Gợi ý kiểm tra câu trả lời:** tách cập nhật gói khỏi nâng cấp release; gắn rollback với một trạng thái cụ thể; đọc cả đầu ra lẫn lỗi của kiểm tra đề nghị; kiểm thử nội dung và đăng nhập mới; duy trì backup độc lập; đánh giá lại database, phần mềm ngoài kho, driver, boot và các dịch vụ ngoại vi.

Bài hoàn tất khi hồ sơ thể hiện rõ **đã làm gì, quan sát được gì, chưa chạy gì và vì sao**, có bằng chứng khôi phục. Kết quả tốt trên clone giúp giảm rủi ro, nhưng không tự cấp phép nâng cấp máy chủ sản xuất.
