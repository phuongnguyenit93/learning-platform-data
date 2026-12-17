# Chia sẻ tệp, clipboard và tích hợp guest tools

Khi thực hành Ubuntu trong máy ảo, người học thường cần đưa tệp từ host vào guest, lấy log ra ngoài hoặc dán một đoạn văn bản. Các thao tác này sử dụng những kênh khác nhau: **shared folder, clipboard, kéo thả hoặc truyền tệp qua mạng**. Guest tools hỗ trợ một số kênh, nhưng cài tools không tự làm mọi tính năng xuất hiện.

Bài học thuộc chương Môi trường thực hành, tập trung xây dựng cách trao đổi dữ liệu rõ ràng giữa host và Ubuntu guest. Kết quả cần đạt là có một đường truyền tệp được kiểm chứng, hiểu phạm vi clipboard, chọn đúng guest tools theo hypervisor và biết khoanh vùng lỗi mà không mở quyền rộng không cần thiết.

## 1. Phân biệt những cơ chế đang dùng

| Cơ chế | Hoạt động khái quát | Điều kiện chính | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Shared folder | Guest truy cập một thư mục được host xuất ra | Hypervisor, cấu hình share và driver/thành phần guest tương ứng | Ghi/xóa có thể tác động trực tiếp tệp thật trên host |
| Clipboard dùng chung | Trao đổi dữ liệu copy/paste giữa các phiên | Hỗ trợ của console/client và agent trong phiên guest | Văn bản, ảnh và tệp có mức hỗ trợ khác nhau |
| Kéo thả | Trao dữ liệu qua giao diện host–guest | Tools, phiên đồ họa và ứng dụng tương thích | Không phải kênh đáng tin cho mọi loại tệp/phiên |
| SCP/SFTP | Sao chép qua kết nối SSH | Mạng truy cập được, SSH server và xác thực đúng | Không tự có vì đã cài guest tools |
| Ổ/thiết bị được chuyển tiếp | Guest sử dụng tài nguyên được host redirect hoặc gắn vào | Tính năng nền tảng và cấu hình cụ thể | Khác shared folder và có thể ảnh hưởng quyền dùng ở host |

Shared folder thường không yêu cầu guest có địa chỉ IP trên mạng LAN. SCP/SFTP lại cần một đường kết nối mạng thích hợp. Nếu clipboard lỗi nhưng shared folder đọc được, không nên sửa Netplan trước khi kiểm tra cơ chế clipboard.

Clipboard của cửa sổ console, clipboard của một phiên RDP và clipboard của SSH terminal cũng không nhất thiết là cùng một kênh. Cần biết đang tương tác với guest qua ứng dụng nào.

## 2. Guest tools gồm nhiều loại thành phần

Tùy nền tảng, guest tools có thể hỗ trợ:

- Driver hoặc giao diện tới thiết bị ảo.
- Agent hệ thống phục vụ trao đổi thông tin và một số thao tác quản lý VM.
- Agent trong phiên người dùng để tích hợp màn hình, chuột, clipboard hoặc kéo thả.
- Thành phần filesystem dành cho shared folder.

Một service hệ thống đang chạy không đủ chứng minh agent đồ họa của người dùng đã hoạt động. Ngược lại, màn hình tự đổi độ phân giải chưa chứng minh filesystem shared folder được mount.

### Chọn đúng bộ công cụ

| Nền tảng | Công cụ/thành phần thường gặp trong Ubuntu guest | Phân biệt quan trọng |
| --- | --- | --- |
| VirtualBox | Guest Additions; có các gói guest của Ubuntu tùy bản/kiến trúc | Guest Additions trong guest khác Extension Pack của host |
| VMware Workstation/Fusion và môi trường VMware phù hợp | `open-vm-tools`; thêm `open-vm-tools-desktop` cho tích hợp desktop khi cần | Core tools và phần desktop không có cùng phạm vi |
| QEMU/KVM với SPICE | SPICE agent cho clipboard/hiển thị; agent QEMU phục vụ quản lý riêng | `qemu-guest-agent` không tự thay agent clipboard SPICE |
| QEMU/KVM với virtiofs | Thiết bị và dịch vụ virtiofs ở host cùng khả năng mount ở guest | Cài SPICE agent không tự xuất thư mục host |
| Hyper-V | Driver tích hợp Linux và tính năng kết nối được hỗ trợ | Basic console không tự có clipboard như Enhanced Session |

Không cài tất cả các bộ tools để thử “bộ nào chạy”. Trước hết xác định nền tảng và cách kết nối của VM. Tên menu, package và khả năng hỗ trợ còn phụ thuộc phiên bản host, guest và công cụ.

## 3. Chuẩn bị một phạm vi chia sẻ nhỏ và dễ kiểm chứng

Trên host, tạo một thư mục riêng cho lab, chẳng hạn `LinuxLabShare`, chỉ chứa tệp mẫu hoặc dữ liệu học tập. Có thể dùng hai thư mục riêng khi cần:

- **Đầu vào:** tài liệu/script cần đưa vào guest, đặt read-only từ phía host nếu công cụ hỗ trợ.
- **Đầu ra:** log hoặc kết quả guest cần ghi ra host, bật ghi có chủ đích.

Không cần xuất toàn bộ ổ hệ thống, thư mục cá nhân hay kho chứa khóa SSH để chuyển một tệp văn bản. Tính năng chia sẻ tạo đường dữ liệu xuyên qua ranh giới VM; quyền guest được cấp trên share là quyền cần quản lý.

### Điều kiện trước thực hành

1. Có Ubuntu VM dùng cho học tập, đã đăng nhập bằng tài khoản thường có `sudo` khi cần cài gói.
2. Biết hypervisor cùng phiên bản ở host và loại Ubuntu guest.
3. Có thư mục host dành riêng cho lab, không chứa dữ liệu quan trọng.
4. Có mốc khôi phục phù hợp trước khi cài hoặc thay guest tools nếu môi trường cần.
5. Chọn **một nhánh công cụ phù hợp**, không thực hiện toàn bộ các nhánh của bài trên cùng VM.

Snapshot của đĩa guest thường không bao gồm nội dung thư mục host đang được chia sẻ. Khôi phục VM không phải cách hoàn tác một tệp host đã bị guest sửa. Libvirt nêu giới hạn này rõ đối với [virtiofs và snapshot](https://www.libvirt.org/kbase/virtiofs.html).

## 4. Kiểm tra trước khi cài tools trong Ubuntu

### 4.1. Nhận diện môi trường

```bash
cat /etc/os-release
uname -r
systemd-detect-virt
```

Lệnh phát hiện ảo hóa là một nguồn thông tin bổ sung; đối chiếu với cấu hình VM ở host. Nếu công cụ không có sẵn, có thể dựa vào hồ sơ VM thay vì cài thêm chỉ để nhận diện.

Trong terminal của phiên đồ họa:

```bash
printf '%s\n' "$XDG_SESSION_TYPE"
```

Giá trị như `x11` hoặc `wayland` giúp xác định phiên desktop. Trong SSH hoặc console text, biến có thể trống hoặc không mô tả phiên đồ họa đang dùng. Không dùng giá trị từ một phiên SSH để kết luận chắc khả năng clipboard của một phiên desktop khác.

### 4.2. Xem gói và thành phần đã có

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' \
  virtualbox-guest-utils virtualbox-guest-x11 \
  open-vm-tools open-vm-tools-desktop spice-vdagent qemu-guest-agent
```

Một số tên không có hoặc chưa cài sẽ tạo thông báo; đó là điều bình thường. Phải đọc trạng thái đầy đủ, không coi chỉ có tên gói là đã cài thành công.

Nếu tools được cài từ ISO của nhà cung cấp thay vì gói Ubuntu, cơ sở dữ liệu dpkg có thể không phản ánh cùng một tên gói. Cần kiểm tra cách cài đã dùng trước khi bổ sung một bộ khác.

## 5. Nhánh VirtualBox: shared folder và clipboard

### 5.1. Chọn một phương thức cài Guest Additions

Có thể gặp hai phương thức: các gói guest do bản Ubuntu cung cấp hoặc Guest Additions từ ISO của phiên bản VirtualBox trên host. Chọn phương thức được tài liệu và tổ hợp phiên bản hỗ trợ, tránh cài chồng hai phương thức mà không có kế hoạch chuyển đổi.

Ví dụ, khi dùng Ubuntu 24.04 amd64 và kho phù hợp có cung cấp gói, có thể kiểm tra trước:

```bash
apt-cache policy virtualbox-guest-utils virtualbox-guest-x11
```

[Danh mục gói Ubuntu 24.04](https://packages.ubuntu.com/search?keywords=virtualbox&suite=noble) giúp đối chiếu tên và phạm vi kiến trúc. Không thêm kho của phiên bản Ubuntu khác khi gói đang tìm không có trên hệ hiện tại.

Nếu chọn phương thức APT và cần shared folder/tools lõi:

```bash
sudo apt update
sudo apt install virtualbox-guest-utils
```

Với Ubuntu Desktop, nếu cần và gói phù hợp tổ hợp phiên đang dùng:

```bash
sudo apt install virtualbox-guest-x11
```

Đọc kế hoạch giao dịch trước khi đồng ý. Tên gói `x11` không cho phép suy ra mọi mức hỗ trợ Wayland của mọi phiên bản; phải kiểm tra tài liệu tools tương ứng. Sau cài, đăng nhập lại hoặc khởi động lại guest theo yêu cầu của phương thức đã chọn và bảo đảm đã lưu công việc.

Nếu dùng ISO Guest Additions, làm theo tài liệu nhà cung cấp về phiên bản kernel, headers, công cụ build và chữ ký module khi cần. Không chạy script tải từ một trang không xác định; không tắt Secure Boot theo thói quen để bỏ qua lỗi module. Xem [Guest Additions của VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/guestadditions.html).

### 5.2. Cấu hình share trên host

Trong phần Shared Folders của VM, theo giao diện phiên bản đang dùng:

1. Chọn đường dẫn host tới thư mục `LinuxLabShare`.
2. Đặt **share name** là `labshare`; đây là tên export, không phải toàn bộ đường dẫn host.
3. Với thư mục đầu vào, chọn read-only nếu mục tiêu chỉ cần đọc.
4. Chọn auto-mount nếu muốn công cụ tự gắn, và cấu hình lưu lâu dài nếu cần dùng sau lần khởi động sau.

Nếu nền tảng yêu cầu tắt VM để đổi một cấu hình cụ thể, tắt guest theo cách bình thường sau khi lưu dữ liệu. Không giả định mọi cấu hình chia sẻ đều thay đổi nóng được.

### 5.3. Xác minh mount trong guest

Với share name `labshare`, auto-mount trên Linux guest thường có thể xuất hiện tại `/media/sf_labshare`, tùy cấu hình. Kiểm tra thật:

```bash
findmnt -t vboxsf
ls -ld /media/sf_labshare
id
```

Tên thư mục ví dụ không phải bằng chứng mount tồn tại; `findmnt` giúp xác nhận filesystem. Các share auto-mount thường dùng nhóm `vboxsf` để giới hạn quyền. Nếu mount có thật, tên nhóm có thật và tài khoản lab cần truy cập:

```bash
sudo usermod -aG vboxsf "$USER"
```

Lệnh phải thực hiện trong phiên của tài khoản cần cấp quyền; `-aG` thêm nhóm mà giữ các nhóm bổ sung khác. Sau đó đăng xuất hoàn toàn phiên guest và đăng nhập lại rồi kiểm tra `id`. Không sửa bằng `chmod -R 777` lên toàn bộ thư mục host hoặc mount.

Việc thêm vào `vboxsf` có thể cấp quyền tới nhiều shared folder của VM, nên cần xem danh sách share chứ không chỉ một tệp đang thử. [Tài liệu VBoxManage](https://docs.oracle.com/en/virtualization/virtualbox/7.1/user/vboxmanage.html) mô tả quyền sở hữu và nhóm của share Linux.

### 5.4. Kiểm tra nội dung trước, ghi sau

Trên host, tạo `host-note.txt` trong thư mục share với nội dung vô hại, ví dụ `host to guest test`. Trong guest:

```bash
cat /media/sf_labshare/host-note.txt
```

Nếu share chỉ đọc, đến đây có thể coi chiều host → guest đạt mục tiêu. Chỉ khi đã cấu hình một share đầu ra cho phép ghi, dùng một **tên tệp mới** để thử:

```bash
printf '%s\n' 'guest to host test' > /media/sf_labshare/guest-note.txt
```

Quan sát tệp mới từ host. Không dùng tên tệp quan trọng vì chuyển hướng `>` ghi đè tệp có sẵn. Với một share read-only, thao tác ghi bị từ chối là kết quả đúng thiết kế, không phải lý do bỏ hạn chế.

### 5.5. Bật clipboard theo chiều cần dùng

Trong cấu hình Shared Clipboard hoặc menu Devices của VM, chọn một trong các chế độ được công cụ cung cấp: tắt, host → guest, guest → host hoặc hai chiều. Để đưa lệnh mẫu vào VM, trước hết có thể dùng host → guest.

Dùng một chuỗi thử như `clipboard-test-123`, dán vào trình soạn thảo văn bản trong guest. Chưa dán vào shell để tránh thực thi một dòng lệnh ngoài dự kiến. Nếu cần chiều ngược lại, thử một chuỗi khác từ guest sang host.

Clipboard text hoạt động không chứng minh copy tệp hoặc kéo thả cũng được hỗ trợ. Khả năng phụ thuộc host, tools, phiên đồ họa và ứng dụng nhận. Các bản VirtualBox có thay đổi hỗ trợ Wayland theo phiên bản; không dùng kết luận “Wayland luôn không hỗ trợ” từ một bài cũ. [Tài liệu cấu hình VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.1/user/BasicConcepts.html) mô tả hướng clipboard và điều kiện Guest Additions.

## 6. Nhánh VMware: tools lõi khác phần desktop

Dự án [open-vm-tools chính thức](https://github.com/vmware/open-vm-tools) phân biệt gói lõi với phần desktop có các phụ thuộc giao diện. Chỉ áp nhánh này cho guest chạy trên nền tảng VMware phù hợp.

Nếu chưa có gói và chọn cách cài từ kho Ubuntu:

```bash
sudo apt update
sudo apt install open-vm-tools
```

Với guest Desktop cần tích hợp phiên đồ họa:

```bash
sudo apt install open-vm-tools-desktop
```

Không cài desktop tools vào Server chỉ để có khả năng paste trong console text. Shared clipboard và kéo thả còn phụ thuộc sản phẩm, tùy chọn VM và phiên đồ họa. Tính năng Shared Folders của Workstation/Fusion cũng không phải một bảo đảm cho mọi sản phẩm VMware khác.

Có thể đọc trạng thái thành phần lõi:

```bash
systemctl status open-vm-tools.service --no-pager
vmware-toolbox-cmd -v
```

Tên/lệnh cần phù hợp gói đã cài. Nếu một unit không tồn tại, xem nội dung gói và tài liệu phiên bản trước khi tự tạo service mới.

Khi host đã xuất một shared folder, kiểm tra cơ chế HGFS/FUSE được công cụ hỗ trợ. Có thể gặp đường dẫn `/mnt/hgfs` nhưng không mặc định mọi bản cài tự mount tại đó. [Hướng dẫn Broadcom về HGFS cho Linux guest](https://knowledge.broadcom.com/external/article/316336/enabling-hgfs-shared-folders-on-fusion-o.html) mô tả nhánh cấu hình tương ứng.

Không sao chép tùy chọn `allow_other` trong lệnh FUSE mà chưa hiểu nó mở truy cập cho ai. Đầu tiên xác minh tên share, điểm mount và quyền người dùng. Chỉ thêm mount tự động sau khi mount thử đã hoạt động theo đúng phạm vi mong muốn.

## 7. Nhánh QEMU/KVM: phân biệt agent quản lý, clipboard và filesystem

### 7.1. SPICE dùng cho tích hợp phiên

Nếu VM và client hiển thị dùng SPICE, clipboard thường cần agent guest cùng kênh giao tiếp được cấu hình. Trên Ubuntu có gói phù hợp, có thể dùng:

```bash
sudo apt update
sudo apt install spice-vdagent
```

Việc cài gói chưa đủ nếu host chưa có kênh cần thiết hoặc client không dùng giao thức tương ứng. Xem [SPICE User Manual](https://spice.pages.freedesktop.org/spice-space/spice-user-manual.html) về agent, channel và tích hợp clipboard.

Khả năng X11/Wayland cần đối chiếu phiên bản, desktop và client thực tế. Không tự đổi toàn bộ môi trường đồ họa chỉ để thử một tính năng trước khi đọc giới hạn được hỗ trợ.

`qemu-guest-agent` phục vụ giao tiếp quản lý khác; thấy agent đó active không chứng minh clipboard SPICE được bật. Hai agent có thể cùng tồn tại nhưng không phải một chương trình.

### 7.2. virtiofs dùng cho một thư mục được host xuất

Với host và nền tảng hỗ trợ virtiofs, phải cấu hình export thư mục ở host cùng một mount tag. Giả sử quản trị viên đã tạo tag `labshare` tới thư mục lab, guest có thể dùng điểm mount riêng:

```bash
sudo mkdir -p /mnt/labshare
sudo mount -t virtiofs labshare /mnt/labshare
findmnt /mnt/labshare
```

`labshare` là tag cấu hình trên host, không phải đường dẫn host. Không chạy lệnh mount trước rồi mong nó tự tạo export. Quyền, UID/GID, chính sách host và chế độ read-only phải được xem theo cấu hình nền tảng.

[Libvirt về virtiofs](https://www.libvirt.org/kbase/virtiofs.html) mô tả điều kiện host và guest. Trước hết dùng mount tạm để xác minh; việc ghi `/etc/fstab` cho mỗi lần boot là bước riêng sau khi đã có cấu hình đúng.

## 8. Nhánh Hyper-V và guest chỉ có console

Driver tích hợp Linux giúp nhiều chức năng cơ bản của Hyper-V hoạt động, nhưng không biến Basic Session thành một desktop có clipboard chia sẻ đầy đủ. Enhanced Session sử dụng một cơ chế kết nối có yêu cầu riêng; không mặc định một Ubuntu cài thủ công từ ISO đã có cùng cấu hình như ảnh gallery được chuẩn bị sẵn.

Tài liệu [chia sẻ thiết bị qua Enhanced Session của Microsoft](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/enhanced-session-mode) tập trung Windows guest. Khi guest là Ubuntu, cần kiểm tra hướng dẫn cho đúng ảnh, phiên bản và cơ chế desktop; không chuyển nguyên các bước Windows guest sang Linux.

Với Ubuntu Server không có GUI, một lựa chọn thực tế là SSH để làm việc và SCP/SFTP để chuyển tệp. Khi SSH client chạy trong terminal ở host, thao tác paste là của terminal host đưa dữ liệu vào phiên SSH, không phải bằng chứng guest tools clipboard đang hoạt động.

Không cài desktop chỉ để đạt một checkbox “clipboard hoạt động” nếu mục tiêu bài học chỉ cần chuyển log và chạy shell.

## 9. Phương án truyền tệp qua SSH khi đã có kết nối

Phần này giả định Ubuntu lab **đã có SSH server được chuẩn bị**, có tài khoản `labuser`, thư mục nhận và đường mạng host → guest được xác minh. Không tự bật SSH ra Internet để chuyển một tệp nội bộ.

Trong guest, dùng tài khoản lab tạo thư mục riêng:

```bash
mkdir -p "$HOME/lab-transfer"
```

Trên host có OpenSSH client, ví dụ cú pháp:

```bash
scp ./host-note.txt labuser@192.0.2.10:lab-transfer/
scp labuser@192.0.2.10:lab-transfer/guest-note.txt ./guest-note-from-vm.txt
```

`192.0.2.10` là địa chỉ minh họa dành cho tài liệu, phải thay bằng IP hoặc tên guest thật truy cập được. `labuser` cũng phải thay bằng tài khoản thực. Tệp nguồn cần tồn tại; lệnh chiều guest → host sẽ lỗi nếu chưa tạo `guest-note.txt` trong thư mục đó.

Với NAT và một cấu hình port forwarding đã được chuẩn bị, có thể phải dùng cổng khác bằng `scp -P CONG_THAT`; chữ `P` viết hoa là tùy chọn cổng của scp. Không suy rằng IP nội bộ guest luôn truy cập trực tiếp được từ host.

Ở lần kết nối đầu, xác minh fingerprint host key qua console hoặc thông tin triển khai đáng tin. Không thêm tùy chọn bỏ kiểm tra host key chỉ để tránh lời nhắc. Nếu khóa thay đổi sau khi dựng lại VM, xác minh nguyên nhân trước khi thay bản ghi đã tin cậy.

SCP/SFTP không bảo toàn mọi thuộc tính như khi làm việc trực tiếp trên filesystem Linux trong mọi tình huống. Nếu cần đầy đủ symlink, quyền hoặc ownership cho bài quản trị, dùng phương pháp đóng gói/khôi phục phù hợp và xác minh kết quả.

## 10. Kiểm tra tệp và tránh hiểu nhầm về filesystem chia sẻ

### 10.1. So checksum khi cần biết nội dung giữ nguyên

Trên Ubuntu guest:

```bash
sha256sum ./host-note.txt
```

Trên host Linux cũng có thể dùng `sha256sum`; trên host Windows PowerShell:

```powershell
Get-FileHash -LiteralPath '.\host-note.txt' -Algorithm SHA256
```

So giá trị hash của đúng tệp trước và sau sao chép. Hash trùng giúp kiểm tra nội dung byte giữ nguyên; không tự xác nhận nguồn tệp đáng tin nếu nguồn ban đầu chưa được xác minh.

Nếu tạo lại tệp bằng trình soạn thảo trên hai hệ, encoding hoặc xuống dòng có thể khác nên hash khác. Khi kiểm tra chuyển tệp, chuyển nguyên tệp thay vì gõ lại nội dung rồi mong checksum giống nhau.

### 10.2. Shared folder không luôn có ngữ nghĩa như đĩa guest

Chia sẻ từ Windows vào Linux có thể khác filesystem guest về phân biệt hoa/thường, ownership, quyền Unix, symlink hoặc bit thực thi. Không áp kết quả `chmod` trên một share vào mọi đường dẫn Linux.

Nếu bài yêu cầu luyện `chown`, quyền tệp, symlink, service hoặc build có yêu cầu filesystem cụ thể, nên chép dữ liệu vào một thư mục trên đĩa guest rồi thực hành tại đó. Dùng share làm nơi trao đổi thay vì mặc định đặt toàn bộ dữ liệu service lên share.

## 11. Chẩn đoán theo từng lớp

| Hiện tượng | Kiểm tra trước | Bước tiếp theo có mục tiêu |
| --- | --- | --- |
| Không thấy thư mục chia sẻ | Share ở host có được bật và đúng đường dẫn không? | Kiểm tra driver, mount tag/share name và `findmnt` |
| Thấy mount nhưng không truy cập được | Quyền mount, nhóm và tài khoản hiện tại | Đối chiếu `id`, quyền host và chính sách share |
| Thêm nhóm rồi vẫn bị từ chối | Phiên đã lấy nhóm mới chưa? | Đăng xuất hoàn toàn, đăng nhập lại và kiểm tra `id` |
| Đọc được nhưng ghi lỗi | Share có read-only theo thiết kế không? | Chỉ bật ghi trên thư mục đầu ra khi cần |
| Clipboard không làm việc | Đúng chiều chia sẻ, đúng client và phiên đồ họa chưa? | Kiểm tra agent phiên, công cụ cùng phiên bản và dạng dữ liệu |
| Dán text được nhưng kéo tệp không được | Tính năng đó có hỗ trợ loại dữ liệu/client này không? | Dùng shared folder hoặc SCP/SFTP đã kiểm chứng |
| Sau đổi kernel thì share lỗi | Module/driver phù hợp kernel mới có hoạt động không? | Đọc log tools/module và quy trình build/chữ ký nếu cần |
| SCP timeout | Đường mạng và cổng đúng chưa? | Kiểm tra địa chỉ, forwarding và trạng thái SSH theo phạm vi lab |
| SCP báo permission denied | Lỗi xác thực hay quyền ghi đích? | Đọc thông báo cụ thể, tài khoản và đường dẫn |

Có thể đọc log theo thành phần đang dùng, chẳng hạn:

```bash
journalctl -b -u open-vm-tools.service --no-pager
journalctl -b -t spice-vdagentd -t spice-vdagent --no-pager
```

Đây là các ví dụ cho những nhánh tương ứng, không phải lệnh phải có kết quả trên mọi VM. Không có log theo một tag chưa chứng minh agent chưa từng hoạt động; cần xem cách đóng gói và ghi log của phiên bản đó.

Sau một thay đổi, chỉ thử lại chức năng liên quan. Không cài lại mọi bộ tools, đổi backend mạng và đổi phiên đồ họa cùng lúc, vì sẽ khó biết điều gì làm kết quả thay đổi.

## 12. Bài thực hành hoàn chỉnh

### Đề bài

Trên một VM Ubuntu học tập, chọn đúng nhánh hypervisor và thực hiện một trong hai phương án:

- Có shared folder được hỗ trợ: dùng thư mục host riêng và xuất tên `labshare`.
- Không dùng được shared folder trong cấu hình hiện tại: dùng SCP/SFTP với SSH lab đã được chuẩn bị.

Yêu cầu:

1. Ghi host, hypervisor/client, Ubuntu guest và phương thức cài guest tools nếu có.
2. Chuyển một tệp văn bản từ host vào guest mà không sửa nội dung.
3. Đọc tệp bằng tài khoản guest thường và đối chiếu hash khi cả hai phía có công cụ.
4. Nếu cần chiều ngược lại, tạo một tệp kết quả mới trong thư mục lab và lấy ra host; không ghi đè tệp gốc.
5. Với guest Desktop có clipboard được hỗ trợ, thử một chuỗi văn bản vô hại theo đúng chiều đã cấu hình. Nếu không áp dụng, ghi rõ lý do.
6. Tắt kênh chia sẻ không cần dùng sau buổi học và ghi lại phần dữ liệu nằm ngoài snapshot guest.

### Tiêu chí tự đối chiếu

| Mục | Đạt khi |
| --- | --- |
| Đúng công cụ | Tools thuộc hypervisor thật, không cài chồng nhiều bộ |
| Phạm vi chia sẻ | Chỉ thư mục lab và chiều clipboard cần thiết |
| Tệp đầu vào | Đọc được nội dung và xác định rõ vị trí thật |
| Quyền | Tài khoản cần dùng truy cập được, không mở quyền toàn bộ filesystem |
| Tệp đầu ra | Có tệp mới ở host đúng đường dẫn, đúng nội dung |
| Clipboard | Kết quả được kiểm tra riêng với tệp và đúng phiên/client |
| Khôi phục | Biết snapshot guest không tự khôi phục tệp host đã sửa |
| Báo cáo giới hạn | Tính năng không hỗ trợ được ghi rõ, có phương án chuyển tệp phù hợp |

Không có clipboard trên một guest Server text không làm bài thực hành thất bại nếu phương thức làm việc đã chọn không cần tính năng đó. Mục tiêu là trao đổi dữ liệu có kiểm chứng, không bật mọi tích hợp của VM.

## 13. Tự kiểm tra kiến thức

1. **Guest Additions và Extension Pack có phải cùng thành phần không?** Không. Cần phân biệt phần cài trong guest với tính năng bổ sung ở host.
2. **`qemu-guest-agent` active có chứng minh clipboard SPICE hoạt động không?** Không. Agent quản lý và agent tích hợp phiên có vai trò khác nhau.
3. **Read-only share ghi không được có phải lỗi phải sửa bằng chmod không?** Không. Đó có thể là đúng phạm vi chia sẻ được cấu hình.
4. **Khôi phục snapshot có đưa tệp host đã bị guest sửa về bản cũ không?** Không nên giả định; shared folder thường nằm ngoài đĩa được snapshot.
5. **Dán được một dòng text có chứng minh copy tệp qua clipboard được không?** Không. Loại dữ liệu và mức hỗ trợ phải kiểm tra riêng.
6. **Vì sao nhóm mới chưa có hiệu lực ngay trong phiên đang mở?** Tiến trình phiên thường giữ tập nhóm tại thời điểm khởi tạo; cần phiên đăng nhập mới và xác minh bằng `id`.
7. **SCP lỗi có nên bắt đầu bằng cài lại guest tools không?** Không. Cần kiểm tra mạng, SSH, xác thực và quyền đường dẫn của chính kênh SCP.

Một môi trường tích hợp tốt phải cho biết rõ dữ liệu đi qua đâu, ai có quyền và thành phần nào chịu trách nhiệm. Khi các kênh đó được phân biệt, người học có thể chuyển tài liệu, lấy log và thử quản trị Ubuntu thuận tiện mà vẫn giữ môi trường dễ hiểu và dễ khôi phục.