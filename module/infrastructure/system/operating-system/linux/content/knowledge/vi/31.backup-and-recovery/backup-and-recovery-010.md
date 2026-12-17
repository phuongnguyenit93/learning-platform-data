# Diễn tập phục hồi toàn hệ thống sang máy mới

## Mục tiêu và phạm vi

Sau bài học này, bạn có thể tổ chức một lần phục hồi Linux từ bản sao lưu khi máy cũ không còn sử dụng được, nhận diện phần cấu hình phải thay đổi trên máy mới và đưa ra kết luận đạt hay không đạt bằng bằng chứng.

Môi trường minh họa là **Ubuntu Server 24.04 LTS, kiến trúc x86_64, UEFI**, dùng hai máy ảo dùng một lần. Bài học thuộc chương **Sao lưu và phục hồi** trong phạm vi cài đặt, quản trị và chẩn đoán Linux. Không kết hợp diễn tập với nâng cấp LTS, đổi kiến trúc CPU hoặc đổi đồng thời cả hệ thống lưu trữ.

> Các lệnh phục hồi dưới đây chỉ dành cho máy ảo thực hành có thể bỏ đi. Không gắn đĩa máy thật hoặc bản sao lưu sản xuất vào máy ảo này. Bài viết là hướng dẫn để người học thực hiện, không phải biên bản khẳng định một lần phục hồi đã chạy thành công.

## 1. “Phục hồi toàn hệ thống” cần chứng minh điều gì?

Khôi phục được thư mục dữ liệu chưa chứng minh rằng máy mới có thể thay thế máy cũ. Một lần diễn tập đầy đủ phải đi hết chuỗi phụ thuộc:

```text
Bản sao lưu truy cập được
  → Dữ liệu và thuộc tính khôi phục được
  → Hệ điều hành khởi động từ đĩa mới
  → Phân vùng, tài khoản và cấu hình đúng
  → Dịch vụ chạy với dữ liệu nhất quán
  → Người dùng thử được chức năng cần thiết
  → Có thể khởi động lại và vận hành tiếp
```

Có ba câu hỏi khác nhau:

- **Bản sao lưu có đọc được không?** Kiểm tra kho, mật khẩu giải mã, checksum và cấu trúc.
- **Máy có phục hồi được không?** Kiểm tra firmware, bootloader, nhân, filesystem, quyền và cấu hình.
- **Dịch vụ có phục hồi được không?** Kiểm tra chức năng, dữ liệu nghiệp vụ, kết nối và quyền truy cập.

Một hệ thống có thể vượt qua câu hỏi thứ nhất nhưng thất bại ở câu thứ hai do thiếu bootloader. Máy cũng có thể boot bình thường nhưng ứng dụng không hoạt động vì thiếu khóa giải mã dữ liệu.

“Toàn hệ thống” không yêu cầu giữ nguyên mọi đặc điểm của phần cứng cũ. MAC, tên card mạng, UUID phân vùng hay mã định danh của bản thử có thể cần thay đổi. Điều cần giữ là trạng thái hệ điều hành, dữ liệu và khả năng cung cấp dịch vụ theo phạm vi đã thống nhất.

## 2. Đặt tiêu chí trước khi bắt đầu

### 2.1. RPO, RTO và các mốc đo

- **RPO** là mức mất dữ liệu tối đa chấp nhận được, thường biểu diễn bằng thời gian.
- **RTO** là thời gian gián đoạn tối đa chấp nhận được.
- **Khoảng mất dữ liệu thực tế** phải tính từ trạng thái dữ liệu nhất quán cuối cùng phục hồi được, không đơn giản từ thời gian tạo tên file backup.
- **Thời gian phục hồi thực tế** phải bao gồm các bước thuộc phạm vi cam kết: lấy máy mới, lấy bản sao lưu, giải mã, chép dữ liệu, sửa cấu hình và kiểm thử.

Ví dụ giả lập, các thời điểm đều cùng ngày và cùng múi giờ:

| Mốc | Thời điểm |
|---|---|
| Trạng thái dữ liệu nhất quán cuối cùng trong backup | 08:50 |
| Sự cố giả định và bắt đầu đo gián đoạn | 09:00 |
| Dịch vụ trên máy mới được nghiệm thu | 09:48 |
| Mục tiêu RPO | Không quá 30 phút |
| Mục tiêu RTO | Không quá 90 phút |

Khoảng mất dữ liệu thực tế là **10 phút**, thời gian phục hồi thực tế là **48 phút**. Cả hai nằm trong mục tiêu. Nếu máy boot lúc 09:25 nhưng đến 09:48 mới kiểm tra xong chức năng thì không lấy 25 phút làm kết quả phục hồi dịch vụ.

Trong diễn tập có chuẩn bị sẵn máy đích, cần báo riêng phần thời gian chuẩn bị đã bị loại khỏi phép đo. Không dùng kết quả ấy để cam kết thời gian cấp máy mới ngoài thực tế.

### 2.2. Tiêu chí nghiệm thu tối thiểu

Chốt tiêu chí trước khi xem kết quả:

1. Có thể lấy bản sao lưu và khóa cần thiết mà không phụ thuộc máy cũ.
2. Máy mới boot từ đĩa của chính nó khi đã tháo ISO và đĩa backup.
3. Các filesystem cần thiết được mount đúng, không còn tham chiếu thiết bị cũ gây lỗi.
4. Tài khoản, UID/GID, quyền và cấu hình dịch vụ đúng với bản sao lưu.
5. Dữ liệu kiểm thử đạt checksum hoặc phép đối chiếu nghiệp vụ đã định trước.
6. Dịch vụ tự chạy sau reboot và chức năng thử đạt yêu cầu.
7. Máy thử không phát sinh tác động tới môi trường thật.
8. Có số liệu thời gian, lỗi gặp phải và kết luận RPO/RTO.

Không thay tiêu chí giữa buổi diễn tập để biến một lần thất bại thành thành công.

## 3. Chuẩn bị hồ sơ phục hồi độc lập với máy cũ

Bản sao lưu dữ liệu cần đi cùng thông tin để hiểu và sử dụng nó.

| Nhóm | Thông tin cần có | Nếu thiếu |
|---|---|---|
| Hệ điều hành | Bản Ubuntu, kiến trúc, nhân đã cài, kiểu firmware | Chọn sai ISO hoặc bootloader |
| Lưu trữ | Bảng phân vùng, filesystem, mountpoint, UUID, dung lượng đã dùng | Mount sai hoặc thiếu volume |
| Mã hóa | Vị trí khóa, quyền lấy khóa, phương án khi TPM máy cũ không còn | Có dữ liệu nhưng không giải mã được |
| Gói phần mềm | Gói APT, nguồn kho, Snap, phần mềm tự cài | Cài lại không tái tạo được môi trường |
| Danh tính và truy cập | UID/GID, tài khoản quản trị, chính sách SSH | Không đăng nhập được hoặc sai quyền |
| Dịch vụ | Unit systemd, cấu hình, dữ liệu, thứ tự phụ thuộc | Máy boot nhưng dịch vụ lỗi |
| Mạng | Netplan, IP, DNS, route, firewall, tên hoặc MAC của NIC | Không truy cập được hoặc trùng IP |
| Vận hành | Timer, cron, job nền, tác vụ gửi ra ngoài | Bản thử chạy job thật |
| Bản sao lưu | Mã bản backup, thời điểm dữ liệu, công cụ, phiên bản, checksum | Không xác định được điểm phục hồi |

Các lệnh đọc trạng thái có thể dùng khi chuẩn bị máy nguồn:

```bash
cat /etc/os-release
uname -m
uname -r
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS
findmnt
ip -br link
ip -br address
ip route
dpkg-query -W -f='${binary:Package}\t${Version}\n'
apt-mark showmanual
systemctl list-unit-files --state=enabled
systemctl list-timers --all
```

Nếu có Snap, lưu thêm kết quả `snap list`, kênh theo dõi và dữ liệu ứng dụng cần thiết. Danh sách gói không thay thế bản sao lưu cấu hình và dữ liệu. Các gói tự biên dịch, container, volume ngoài, giấy phép phần mềm và secret cũng cần được kiểm kê riêng.

Hồ sơ có thể chứa IP nội bộ, thông tin tài khoản hoặc bí mật. Lưu ở nơi được kiểm soát; báo cáo diễn tập chỉ trích phần cần thiết và không ghi mật khẩu hay private key.

## 4. Chọn phương án phù hợp với máy đích

| Phương án | Điểm mạnh | Điều cần đề phòng |
|---|---|---|
| Phục hồi image đĩa hoặc volume | Giữ nguyên bố cục và nhiều thành phần hệ thống | Kích thước đĩa, firmware, UUID trùng và driver phần cứng mới |
| Phục hồi theo file vào filesystem mới | Linh hoạt dung lượng và tạo UUID mới | Phải bảo toàn metadata, sửa mount và dựng lại boot |
| Cài lại OS rồi phục hồi ứng dụng | Môi trường sạch, thuận tiện khi có tự động hóa | Phải tái tạo đủ gói, cấu hình, secret và dữ liệu |

Phục hồi image thường không cho phép lấy một đĩa đích nhỏ hơn rồi ghi thẳng toàn bộ image vào đó. Phục hồi theo file linh hoạt hơn, nhưng dung lượng trống phải đủ cho dữ liệu, metadata, file tạm và tăng trưởng, không chỉ đủ bằng tổng kích thước vài thư mục.

Các thay đổi sau cần một kế hoạch riêng:

- **x86_64 sang ARM64:** không thể chỉ chép root filesystem chứa chương trình x86_64 rồi mong máy chạy.
- **BIOS sang UEFI:** đường boot khác; có thể cần ESP và bộ gói GRUB khác.
- **LUKS, LVM, RAID hoặc ZFS:** cần cả sơ đồ lưu trữ, khóa và quy trình tái dựng tương ứng.
- **Máy vật lý mới:** kiểm tra driver bộ điều khiển đĩa, firmware, NIC và thiết bị chuyên dụng.
- **Secure Boot:** phải giữ được chuỗi khởi động được tin cậy và các module cần ký; không coi tắt Secure Boot là cách sửa mặc định.

Bài thực hành chọn **phục hồi theo file từ máy nguồn đã tắt sạch**, sau đó tạo lại đường boot trên đĩa mới. Đây là một nhánh đơn giản để nhìn rõ các bước, không phải mẫu chung cho mọi cấu hình Linux.

## 5. Thiết kế môi trường diễn tập an toàn

### 5.1. Sơ đồ và giả định

```text
VM nguồn "linux-dr-src"
  └─ Ubuntu 24.04, root ext4, dữ liệu giả lập
          │ tắt sạch, đọc offline
          ▼
Đĩa backup thực hành
  └─ rootfs.tar + checksum + hồ sơ
          │ chỉ đọc khi phục hồi
          ▼
VM đích "linux-dr-target"
  └─ đĩa mới GPT: ESP FAT32 + root ext4
          └─ boot độc lập, kiểm thử qua console
```

Giả định cụ thể:

- Cả hai VM dùng x86_64 và UEFI; Secure Boot **tắt ngay từ lúc tạo hai VM thực hành**.
- Chỉ một root filesystem ext4, không có `/boot`, `/home`, `/var` riêng.
- Không dùng LVM, mã hóa, RAID, cloud image hoặc cấu hình từ dịch vụ metadata.
- Máy nguồn đã có `python3`, `curl`, GNU tar, `initramfs-tools` và bộ GRUB UEFI cho amd64, gồm công cụ `grub-install` cùng module `x86_64-efi`.
- Đĩa backup thực hành đủ chứa archive không nén, có thể đọc trong phiên live Ubuntu 24.04.
- Máy đích có đĩa trống đủ lớn, console trực tiếp và ISO live cùng kiến trúc.
- Không có dữ liệu thật, credential thật hoặc kết nối tới dịch vụ thật.

Nếu thiếu công cụ, chuẩn bị trong VM nguồn trước khi tạo điểm backup. Không đợi tới lúc đã mất máy cũ mới phát hiện phải tải một gói không còn trong kho.

### 5.2. Chặn tác động ra ngoài

Lúc phục hồi và boot đầu tiên, NIC máy đích phải ngắt ở hypervisor. Nếu cần thử mạng về sau, dùng mạng nội bộ riêng không có uplink, không NAT, không bridge sang LAN thật.

Trước khi boot bản khôi phục, phải rà soát:

- Cron, timer, worker hàng đợi và job sao lưu.
- Gửi email, webhook, SMS hoặc gọi API.
- Agent giám sát, đăng ký cụm và tác vụ đồng bộ.
- Địa chỉ IP tĩnh, hostname và cấu hình kết nối nguồn dữ liệu.

Snapshot máy đích giúp quay lại trạng thái thử nghiệm; nó không thay thế một bản backup độc lập. Đĩa nguồn và bản backup không được dùng làm đích ghi phục hồi.

## 6. Tạo dữ liệu mốc trên VM nguồn

Thực hiện phần này trong **VM nguồn thực hành**, không phải máy quản trị hoặc máy chủ thật.

Tạo bộ dữ liệu nhỏ, không chứa thông tin cá nhân:

```bash
sudo install -d -m 0755 /srv/dr-demo
printf 'A001,08:30,complete\nA002,08:40,complete\nA003,08:50,complete\n' |
  sudo tee /srv/dr-demo/records.txt >/dev/null
sudo chmod 0644 /srv/dr-demo/records.txt
sudo sh -c 'cd /srv/dr-demo && sha256sum records.txt > records.sha256'
```

Tạo một dịch vụ HTTP tối giản để kiểm tra cả file và khả năng tự chạy của systemd:

```bash
sudo tee /etc/systemd/system/dr-demo.service >/dev/null <<'EOF'
[Unit]
Description=Disposable recovery drill HTTP service
After=local-fs.target

[Service]
Type=simple
User=www-data
Group=www-data
ExecStart=/usr/bin/python3 -m http.server 8080 --bind 127.0.0.1 --directory /srv/dr-demo
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now dr-demo.service
curl -fsS http://127.0.0.1:8080/records.txt
```

Kết quả mong đợi là ba dòng A001, A002, A003. Ghi checksum và nội dung kỳ vọng vào hồ sơ diễn tập bên ngoài VM. Dịch vụ Python này chỉ dùng cho lab, chỉ nghe trên loopback, không dùng làm máy chủ web sản xuất.

Nếu VM nguồn có cloud-init nhưng bài lab không sử dụng nó để cấp cấu hình, vô hiệu hóa riêng trong VM thực hành trước khi lấy backup:

```bash
if command -v cloud-init >/dev/null 2>&1; then
  sudo touch /etc/cloud/cloud-init.disabled
fi
```

Không áp dụng lựa chọn này cho máy cloud thật mà chưa hiểu vai trò của cloud-init.

Dừng dịch vụ và tắt sạch VM nguồn:

```bash
sudo systemctl stop dr-demo.service
sudo poweroff
```

Unit vẫn ở trạng thái enabled nên có thể tự chạy sau khi phục hồi. Từ đây coi VM nguồn không còn khả dụng cho việc cứu hộ. Chỉ dùng nó trở lại sau khi buổi diễn tập kết thúc.

Với cơ sở dữ liệu thật, phải dùng cơ chế backup nhất quán của DB hoặc dừng ứng dụng theo quy trình. Chép thư mục DB đang ghi không tự tạo ra một backup hợp lệ. Trong bài này, tắt sạch toàn bộ VM giúp tránh vấn đề dữ liệu đang thay đổi.

## 7. Tạo bộ phục hồi từ nguồn offline

### 7.1. Xác nhận thiết bị và mount chỉ đọc

Khởi động một VM cứu hộ bằng ISO live. Gắn đĩa VM nguồn ở chế độ chỉ đọc nếu hypervisor hỗ trợ, đồng thời gắn đĩa backup thực hành. Không cho hai VM cùng ghi vào đĩa nguồn.

Trong terminal Bash của phiên live, xem thiết bị:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS,MODEL,SERIAL
ls -l /dev/disk/by-id/
```

Đối chiếu kích thước, serial và tên đĩa trong hypervisor. Không suy ra đĩa nguồn chỉ vì nó có tên `/dev/sda`.

Ví dụ sau chứa placeholder cố ý chưa chạy được. Thay bằng phân vùng root của **đĩa nguồn thực hành** đã xác nhận:

```bash
SOURCE_ROOT=/dev/disk/by-id/REPLACE_WITH_SOURCE_DISK_ID-part2
test -b "$SOURCE_ROOT" || exit 1
sudo mkdir -p /mnt/source
sudo mount -o ro "$SOURCE_ROOT" /mnt/source
findmnt /mnt/source
cat /mnt/source/etc/os-release
```

Mount đĩa backup riêng tại `/mnt/backup` bằng thiết bị đã xác nhận. Nó phải nằm **ngoài cây `/mnt/source`**. Kiểm tra `findmnt /mnt/backup` và dung lượng trống bằng `df -h /mnt/backup` trước khi ghi.

Nếu nguồn không tắt sạch, việc phục hồi journal hoặc sửa filesystem cần xử lý trên bản sao làm việc theo quy trình riêng. Không bỏ qua lỗi mount rồi ép ghi lên bản nguồn duy nhất.

### 7.2. Đóng gói root filesystem

Chỉ dùng archive tự tạo từ nguồn tin cậy. Trong phiên live:

```bash
sudo tar --create --file=/mnt/backup/rootfs.tar --directory=/mnt/source --one-file-system --acls --xattrs --numeric-owner --sparse --exclude='./dev/*' --exclude='./proc/*' --exclude='./sys/*' --exclude='./run/*' --exclude='./tmp/*' --exclude='./mnt/*' --exclude='./media/*' --exclude='./swap.img' --exclude='./swapfile' .
```

Ở đây:

- `--one-file-system` giới hạn cây được duyệt trong filesystem nguồn.
- `--acls`, `--xattrs` và `--numeric-owner` phục vụ bảo toàn thuộc tính, ACL và UID/GID.
- Không dùng tùy chọn dereference, để giữ symlink thay vì đi theo chúng.
- Các thư mục runtime được giữ làm mountpoint, nhưng nội dung tạm bị loại.
- Swap file bị loại; lab không phục hồi trạng thái ngủ đông.

Các nhóm tùy chọn được mô tả trong [GNU tar Manual](https://www.gnu.org/software/tar/manual/tar.pdf). Đặc biệt, `--one-file-system` có thể bỏ qua dữ liệu ở filesystem riêng; trường hợp đó phải có archive và bước phục hồi riêng, không dùng nguyên lệnh lab này.

Kiểm tra archive và tạo checksum:

```bash
sudo tar --list --file=/mnt/backup/rootfs.tar >/dev/null
sudo sh -c 'cd /mnt/backup && sha256sum rootfs.tar > rootfs.tar.sha256'
```

Mọi lệnh phải kết thúc thành công. Không dùng tùy chọn bỏ qua file đọc lỗi để làm buổi diễn tập có vẻ thành công. Ngoài checksum, lưu thời điểm dữ liệu 08:50, danh mục filesystem và thông tin phiên bản công cụ.

Checksum phát hiện nội dung thay đổi so với giá trị đã lưu; nó không tự chứng minh người tạo archive là đáng tin. Giữ giá trị đối chiếu ở nơi được kiểm soát. Với dữ liệu thật, bảo vệ cả archive và khóa giải mã bằng chính sách truy cập phù hợp.

Tháo mount và ngắt đĩa nguồn khỏi VM cứu hộ. Từ bước tiếp theo, chỉ đĩa backup thực hành được dùng để đưa dữ liệu sang đích.

## 8. Chuẩn bị đĩa mới và phục hồi offline

### 8.1. Tạo bố cục đích

Tạo VM đích mới, boot ISO live ở **UEFI**, chưa nối mạng. Dùng công cụ quản lý đĩa của phiên live để tạo trên đúng **đĩa trống của VM đích**:

| Thành phần | Cấu hình lab |
|---|---|
| Bảng phân vùng | GPT |
| Phân vùng 1 | 512 MiB, FAT32, loại EFI System Partition, cờ ESP |
| Phân vùng 2 | Phần còn lại, ext4, dùng làm root |
| Swap | Chưa dùng trong lab |

Thao tác tạo bảng phân vùng hoặc format sẽ xóa dữ liệu trên đích. Chỉ làm sau khi xác nhận serial, dung lượng và tên đĩa ở hypervisor. Bài không đưa lệnh format dùng tên đĩa chung để tránh sao chép nhầm sang thiết bị thật.

Kiểm tra phiên live đã boot UEFI:

```bash
test -d /sys/firmware/efi && echo "UEFI session"
```

Nếu không có thông báo, dừng và khởi động ISO theo UEFI. Không tiếp tục bằng cách đổi sang lệnh GRUB dành cho BIOS.

### 8.2. Gắn root đích và xác minh backup

Dùng cùng một terminal Bash trong các bước tiếp theo. Thay ba placeholder bằng thiết bị đã xác nhận; biến `ROOT_DEV` và `ESP_DEV` phải cùng thuộc đĩa đích mới:

```bash
ROOT_DEV=/dev/disk/by-id/REPLACE_WITH_TARGET_DISK_ID-part2
ESP_DEV=/dev/disk/by-id/REPLACE_WITH_TARGET_DISK_ID-part1

test -b "$ROOT_DEV" || exit 1
test -b "$ESP_DEV" || exit 1
test "$ROOT_DEV" != "$ESP_DEV" || exit 1

sudo mkdir -p /mnt/target
sudo mount "$ROOT_DEV" /mnt/target
findmnt /mnt/target
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS,MODEL,SERIAL
sudo ls -la /mnt/target
```

Root đích phải là filesystem mới, ngoài `lost+found` không có cây hệ điều hành cũ. Không giải nén đè lên một bản Ubuntu đã cài rồi coi đó là phục hồi sạch: các file thừa từ bản cũ có thể còn lại.

Gắn đĩa backup thực hành chỉ đọc tại `/mnt/backup`. Kiểm tra lại mountpoint trước khi dùng:

```bash
findmnt /mnt/backup
cd /mnt/backup
sha256sum -c rootfs.tar.sha256
cd /
```

Chỉ tiếp tục khi kết quả là `rootfs.tar: OK`. Một archive kiểm tra đạt trên máy nguồn nhưng bị hỏng khi vận chuyển vẫn phải bị loại ở bước này.

### 8.3. Giải nén vào đúng đích

Sau khi xác nhận root đích:

```bash
sudo tar --extract --file=/mnt/backup/rootfs.tar --directory=/mnt/target --numeric-owner --same-owner --same-permissions --acls --xattrs --xattrs-include='*'
```

Chỉ khôi phục toàn bộ xattr từ backup đáng tin cậy. Quyền sở hữu, ACL hoặc capability sai có thể làm dịch vụ không chạy, hoặc tạo quyền vượt quá dự kiến.

Không giải nén vào `/` của phiên live hay máy đang vận hành. Không giải nén archive không rõ nguồn bằng quyền root.

Kiểm tra sơ bộ:

```bash
cat /mnt/target/etc/os-release
sudo ls -l /mnt/target/boot
sudo ls -l /mnt/target/lib/modules
sudo cat /mnt/target/srv/dr-demo/records.txt
```

Đừng dùng `uname -r` của phiên live để kết luận kernel nào đã phục hồi. Lúc này kernel đang chạy là của ISO, chưa phải của root đích.

## 9. Thích nghi cấu hình với máy mới

### 9.1. Sửa UUID và đường mount

Lấy UUID mới:

```bash
sudo blkid "$ROOT_DEV"
sudo blkid "$ESP_DEV"
sudo editor /mnt/target/etc/fstab
```

Trong lab, `fstab` chỉ cần hai dòng tương ứng. Mẫu dưới đây là nội dung minh họa, phải thay UUID thật trước khi lưu:

```fstab
UUID=<UUID_ROOT_MOI>  /          ext4  defaults    0  1
UUID=<UUID_ESP_MOI>   /boot/efi  vfat  umask=0077  0  1
```

Không giữ dòng swap file đã loại khỏi archive. Nếu có cấu hình resume trỏ tới swap cũ trong `/etc/initramfs-tools/conf.d/resume`, sửa trong root đích thành `RESUME=none` cho lab không ngủ đông này.

Rà thêm `/etc/default/grub` và cấu hình lưu trữ có tham chiếu UUID hoặc thiết bị cũ. Không thay mọi chuỗi UUID trong toàn bộ hệ thống bằng một lệnh tìm-thay thế. UUID filesystem, UUID mã hóa và mã định danh ứng dụng có ý nghĩa khác nhau.

Mount ESP mới sau khi đã giải nén root:

```bash
sudo mkdir -p /mnt/target/boot/efi
sudo mount "$ESP_DEV" /mnt/target/boot/efi
findmnt /mnt/target/boot/efi
```

### 9.2. Danh tính máy: bản thay thế hay bản thử?

Cần quyết định trước khi cho máy nối mạng:

| Thành phần | Bản diễn tập tồn tại song song | Máy thay thế thực sự |
|---|---|---|
| Hostname, IP | Dùng giá trị riêng của lab | Chuyển theo kế hoạch cutover |
| Machine ID | Dùng giá trị riêng | Chọn theo chính sách danh tính |
| SSH host key | Tạo bộ riêng nếu mở SSH | Có thể giữ hoặc thay theo chính sách, phải xác minh fingerprint |
| Agent, thành viên cụm | Không đăng ký vào môi trường thật | Tái đăng ký theo quy trình của dịch vụ |
| Secret ứng dụng | Dùng secret thử hoặc vô hiệu hóa kết nối | Lấy từ kho được phép và kiểm tra quyền |

Trong root đích, sửa `/etc/hostname` thành `linux-dr-target` và cập nhật dòng liên quan trong `/etc/hosts`. Không chạy `hostnamectl` ở phiên live để sửa hostname cho root offline.

Với **bản lab độc lập** này, làm rỗng machine ID của đích và bảo đảm D-Bus không giữ một bản ID cũ riêng biệt:

```bash
sudo truncate -s 0 /mnt/target/etc/machine-id
sudo mkdir -p /mnt/target/var/lib/dbus
sudo ln -sfn /etc/machine-id /mnt/target/var/lib/dbus/machine-id
```

systemd có thể tạo ID khi file này trống; nếu D-Bus còn một ID cũ riêng, nó có thể được dùng lại. File trống và file không tồn tại cũng có ngữ nghĩa first boot khác nhau. Tham khảo [systemd machine-id](https://www.freedesktop.org/software/systemd/man/latest/machine-id.html). Chỉ áp dụng các thay đổi này cho đích offline đã xác định, không xóa ID trên máy nguồn đang chạy.

Bài lab dùng console, không cần mở SSH. Nếu muốn kiểm tra SSH về sau, xử lý host key riêng cho bản thử trước khi nối mạng; không tắt kiểm tra host key trên client để bỏ qua cảnh báo.

### 9.3. Mạng và cloud-init

Tên NIC như `ens33`, `enp1s0` hoặc MAC có thể khác máy cũ. Khi boot đầu tiên, vẫn để NIC ngắt. Rà soát toàn bộ YAML Netplan vì nhiều file có thể cùng tham gia cấu hình; không chỉ thêm một file mới rồi mặc định cấu hình cũ đã hết tác dụng.

Nếu dùng mạng lab ở bước mở rộng, xác nhận tên NIC trên máy đích bằng `ip -br link`, sửa cấu hình theo mạng cách ly, rồi dùng:

```bash
sudo netplan generate
sudo netplan try --timeout 120
ip -br address
ip route
```

Các lệnh trên chạy **sau khi đã boot máy đích**, qua console. `netplan try` cần xác nhận cấu hình trong thời hạn; nếu timeout hoặc hủy, phải kiểm tra trạng thái đã thực sự quay lại và nội dung trên đĩa trước khi reboot. Xem [Netplan try](https://netplan.readthedocs.io/en/latest/netplan-try/).

Lab đã không sử dụng cloud-init để cấp cấu hình. Với cloud thật, không chạy `cloud-init clean` chỉ vì chuyển máy: thao tác này có thể làm các giai đoạn khởi tạo và user-data chạy lại. Phải quyết định rõ datasource, instance identity và các tác động của lần boot sau theo [tài liệu CLI cloud-init](https://docs.cloud-init.io/en/24.2/reference/cli.html).

## 10. Dựng lại đường boot trên đĩa mới

### 10.1. Vào root đích bằng chroot

Từ phiên live, kiểm tra root và ESP đã mount đúng, sau đó cung cấp các filesystem cần thiết cho chroot:

```bash
for fs in dev proc sys run; do
  sudo mount --rbind "/$fs" "/mnt/target/$fs" || exit 1
  sudo mount --make-rslave "/mnt/target/$fs" || exit 1
done

sudo chroot /mnt/target /bin/bash
```

`--make-rslave` giúp tránh thao tác unmount bên cây phục hồi lan ngược ra các mount tương ứng của phiên live. chroot đổi root filesystem mà lệnh nhìn thấy; nó không khởi động kernel của hệ điều hành đích.

### 10.2. Tạo initramfs và cài GRUB UEFI

Các lệnh sau chạy **bên trong chroot** của máy đích:

```bash
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
ls /lib/modules
ls /boot/vmlinuz-* /boot/initrd.img-*
update-initramfs -u -k all
grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ubuntu --recheck
update-grub
exit
```

Chạy từng lệnh và dừng nếu có lỗi; không tiếp tục chỉ để hoàn thành danh sách.

- `update-initramfs -u -k all` cập nhật initramfs cho các kernel đã có initramfs. Nếu image của một kernel bị thiếu, phải tạo lại cho đúng phiên bản bằng chế độ `-c`; không mặc định `-u` đã tạo mọi image thiếu. Xem [Ubuntu update-initramfs](https://manpages.ubuntu.com/manpages/jammy/man8/update-initramfs.8.html).
- Cài GRUB UEFI cần ESP được mount đúng; đĩa mới cũng cần đường khởi động mà firmware tìm được. Xem [GNU GRUB Manual](https://www.gnu.org/software/grub/manual/grub/grub.pdf).
- `update-grub` sinh cấu hình `/boot/grub/grub.cfg`; chỉ chạy lệnh này không thay thế bước cài bootloader. Xem [Ubuntu update-grub](https://manpages.ubuntu.com/manpages/noble/man8/update-grub2.8.html).

Nhánh lệnh này dành cho **amd64, UEFI, Secure Boot tắt của lab**. Không dùng nguyên xi cho BIOS, ARM64 hoặc máy bật Secure Boot. Với Secure Boot, cần kiểm tra gói signed GRUB, shim, khóa tin cậy và module ký theo cấu hình Ubuntu tương ứng, không ép cài một bootloader không được tin cậy.

Lỗi “EFI variables are not supported” là dấu hiệu cần kiểm tra chế độ boot ISO và khả năng truy cập EFI variables. Không chọn tùy chọn bỏ qua NVRAM mà chưa hiểu firmware sẽ tìm bootloader bằng cách nào.

### 10.3. Tháo môi trường cứu hộ

Trở lại phiên live sau `exit`:

```bash
cd /
sudo umount -R /mnt/target
sudo umount /mnt/backup
```

Nếu báo busy, kiểm tra terminal còn đứng trong cây mount hoặc tiến trình đang dùng nó; xử lý nguyên nhân rồi thử lại. Không dùng lazy unmount để che một bước dọn dẹp chưa xong.

Tắt VM đích, tháo ISO và đĩa backup tại hypervisor. Đĩa nguồn không được gắn vào VM đích. Đặt đĩa mới là thiết bị boot, giữ NIC ngắt, rồi khởi động máy.

## 11. Nghiệm thu máy đã phục hồi

### 11.1. Kiểm tra nền tảng

Trong console **máy đích đã boot từ đĩa mới**:

```bash
cat /etc/os-release
uname -r
hostname
findmnt /
findmnt /boot/efi
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS
systemctl --failed
journalctl -b -p err
```

Đối chiếu root và ESP với UUID mới trong hồ sơ. Đọc và phân loại lỗi; không coi mọi cảnh báo môi trường ảo hóa là lỗi phục hồi, nhưng cũng không bỏ qua lỗi mount hay mất dữ liệu vì máy đã hiện màn hình đăng nhập.

Kiểm tra quyền:

```bash
getent passwd www-data
stat -c '%u:%g %a %n' /srv/dr-demo /srv/dr-demo/records.txt
```

Trong lab, thư mục do root sở hữu, mode 755; file dữ liệu do root sở hữu, mode 644; dịch vụ đọc được với tài khoản `www-data`. Với ứng dụng thật có ACL, xattr hoặc capability, cần đối chiếu những thuộc tính ấy theo bản mốc, không chỉ nhìn `ls -l`.

### 11.2. Kiểm tra dữ liệu và chức năng

```bash
cd /srv/dr-demo
sha256sum -c records.sha256
systemctl is-enabled dr-demo.service
systemctl is-active dr-demo.service
curl -fsS http://127.0.0.1:8080/records.txt
journalctl -u dr-demo.service -b --no-pager
```

Kỳ vọng:

- Checksum file dữ liệu đạt và trùng giá trị mốc lưu ngoài VM.
- Unit là enabled, dịch vụ là active.
- HTTP trả đúng ba dòng dữ liệu tới A003 lúc 08:50.
- Không có lỗi quyền hoặc đường dẫn của ứng dụng.

Ứng dụng thật cần phép thử sâu hơn: đăng nhập, đọc dữ liệu mốc, thực hiện giao dịch thử trong môi trường riêng, xác minh ràng buộc DB và kiểm tra file liên quan. Một phản hồi HTTP 200 hoặc số lượng file đúng chưa chứng minh nghiệp vụ đúng.

### 11.3. Kiểm tra reboot lần hai

Khởi động lại máy đích:

```bash
sudo reboot
```

Sau reboot, lặp lại kiểm tra mount, dịch vụ và dữ liệu. Đây là cách phát hiện cấu hình chỉ hoạt động do một thao tác thủ công tạm thời hoặc do đĩa backup vẫn còn gắn.

Bài lab có thể kết luận phục hồi thành công khi máy boot độc lập, chức năng giả lập đạt, reboot vẫn đạt, đáp ứng tiêu chí thời gian và không có tác động bên ngoài. Việc phục hồi một dịch vụ Python đơn giản không chứng minh rằng mọi ứng dụng khác trong tổ chức đã có thể phục hồi.

## 12. Chẩn đoán theo tầng thay vì thử lệnh ngẫu nhiên

| Hiện tượng | Tầng ưu tiên kiểm tra | Hướng xử lý |
|---|---|---|
| Firmware không thấy hệ điều hành | Firmware, ESP, boot entry | Kiểm tra UEFI, ESP, vị trí loader và kết quả cài GRUB |
| Có GRUB nhưng không vào được root | UUID root, nhân, initramfs, driver | Đối chiếu UUID, file nhân và module lưu trữ |
| Vào emergency mode, chờ mount | fstab, filesystem, volume ngoài | Tìm tham chiếu cũ và filesystem chưa phục hồi |
| Đăng nhập được nhưng dịch vụ lỗi | Unit, tài khoản, quyền, dữ liệu | Đọc journal của unit, kiểm tra UID/GID và cấu hình |
| Có IP nhưng không tới đích thử | Route, DNS, firewall | Kiểm tra lần lượt, không tắt toàn bộ firewall để thử |
| NIC không được cấu hình | Tên NIC, MAC, Netplan, cloud-init | Đối chiếu phần cứng mới và nguồn sinh cấu hình |
| Checksum đúng nhưng ứng dụng báo dữ liệu lỗi | Tính nhất quán của bộ backup | Kiểm tra cùng điểm phục hồi của DB và file liên quan |
| Chạy được trước reboot, lỗi sau reboot | Cấu hình bền vững, unit enabled, mount | Tìm phụ thuộc vào lệnh thủ công hoặc tài nguyên cứu hộ |

Mỗi lỗi cần ghi: triệu chứng, lệnh quan sát, nguyên nhân, thay đổi đã làm và kết quả kiểm tra lại. Không ghi “đã sửa boot” nếu chưa xác định sửa thành phần nào.

## 13. Từ diễn tập đến chuyển máy thật

Buổi diễn tập không tự cho phép đưa máy khôi phục vào phục vụ thật. Một lần cutover cần thêm kế hoạch:

1. Xác định ai được quyết định chuyển và ai nghiệm thu dữ liệu.
2. Ngăn ghi mới ở nguồn, hoàn tất backup cuối cùng hoặc đồng bộ phần thay đổi.
3. Đối chiếu trạng thái dữ liệu cuối cùng trên đích.
4. Bảo đảm nguồn không còn phục vụ dưới cùng danh tính.
5. Chuyển IP, DNS, cân bằng tải và các tích hợp theo thứ tự đã duyệt.
6. Mở chức năng ghi, chạy kiểm thử có kiểm soát và theo dõi lỗi.
7. Xác nhận backup, giám sát và cảnh báo của máy mới đã hoạt động.

Giữ hai máy cùng nhận ghi vào hai bản dữ liệu độc lập có thể tạo split-brain. Nếu đích đã nhận dữ liệu mới, rollback không còn là “bật lại máy cũ”. Phải có cách giữ hoặc đưa dữ liệu mới trở lại; nếu chưa có, dừng nhận ghi trước khi xử lý.

Đặt điều kiện rollback cụ thể, chẳng hạn không boot được trong ngân sách sửa lỗi, thất bại kiểm tra dữ liệu hoặc chức năng cốt lõi không đạt. Đừng đợi hết RTO mới bắt đầu thảo luận phương án quay lại.

## 14. Báo cáo và cải tiến sau diễn tập

Một mẫu báo cáo ngắn:

```text
Mã diễn tập:
Phạm vi dịch vụ:
Bản Ubuntu / kiến trúc / firmware:
Mã bản backup và điểm dữ liệu:
Nguồn -> đích:
Điều kiện cách ly:
Thời gian chuẩn bị ngoài phép đo:
Bắt đầu đo:
Lấy backup xong:
Giải nén xong:
Boot lần đầu:
Nghiệm thu dịch vụ:
Khoảng mất dữ liệu thực tế / mục tiêu RPO:
Thời gian phục hồi thực tế / mục tiêu RTO:
Kết quả reboot lần hai:
Lỗi và thay đổi cấu hình:
Bằng chứng đối chiếu dữ liệu:
Kết luận đạt / không đạt:
Việc cần sửa, người phụ trách, lần thử lại:
```

Phân tách thời gian để biết điểm nghẽn. Tải backup chậm cần cách cải thiện khác với mất 30 phút tìm khóa, hoặc mất 20 phút sửa Netplan.

Sau buổi diễn tập:

- Cập nhật runbook bằng các tên bước và điều kiện kiểm tra đã xác minh.
- Xử lý nguyên nhân của bước làm tay chưa được ghi lại.
- Lập lịch diễn tập lại sau thay đổi lớn về nhân, firmware, lưu trữ hoặc cách backup.
- Hủy VM và đĩa thực hành theo chính sách dữ liệu; không để bản sao hệ thống chứa secret tồn tại không quản lý.
- Nếu backup bị đánh giá không nhất quán, sửa quy trình tạo backup và thử lại từ một bản mới.

Một lần thất bại có chẩn đoán và hành động khắc phục rõ ràng có giá trị hơn kết luận “thành công” chỉ dựa trên việc chép được file.

## 15. Tự kiểm tra

### Câu hỏi

1. Vì sao archive root đọc được chưa chứng minh máy mới boot được?
2. Nếu backup nhất quán lúc 08:50, sự cố lúc 09:00 và dịch vụ đạt nghiệm thu lúc 09:48, các khoảng thực tế là bao nhiêu?
3. Nếu `/var` là filesystem riêng, lệnh backup của lab có bao phủ dữ liệu trong đó không?
4. Vì sao phải tháo ISO và đĩa backup trước khi nghiệm thu?
5. Tại sao không nối NIC của bản phục hồi vào mạng thật ngay khi boot?
6. Khi nào bật lại máy cũ không còn là phương án rollback an toàn?

### Gợi ý đối chiếu

1. Archive không tự tái tạo ESP, boot entry, initramfs và ánh xạ thiết bị của máy mới.
2. Khoảng mất dữ liệu là 10 phút; thời gian phục hồi dịch vụ là 48 phút nếu phép đo bắt đầu cùng lúc sự cố.
3. Không. Phải backup và phục hồi riêng filesystem đó, rồi mount đúng vị trí.
4. Để chứng minh hệ thống dùng đĩa mới độc lập, không vô tình chạy từ ISO hoặc tài nguyên cứu hộ.
5. Có thể trùng IP, trùng danh tính, chạy job thật hoặc gửi dữ liệu tới dịch vụ ngoài.
6. Khi đích đã nhận ghi mới mà chưa có kế hoạch đối soát hoặc chuyển dữ liệu ngược về nguồn.

## Tài liệu tham khảo chính thức

- [GNU tar Manual](https://www.gnu.org/software/tar/manual/tar.pdf): tùy chọn archive, metadata và ranh giới filesystem.
- [GNU GRUB Manual](https://www.gnu.org/software/grub/manual/grub/grub.pdf): cấu trúc khởi động và cài GRUB.
- [Ubuntu grub-install](https://manpages.ubuntu.com/manpages/noble/man8/grub-install.8.html): tùy chọn nền tảng và EFI.
- [Ubuntu update-initramfs](https://manpages.ubuntu.com/manpages/jammy/man8/update-initramfs.8.html): phân biệt tạo mới và cập nhật initramfs.
- [Ubuntu update-grub](https://manpages.ubuntu.com/manpages/noble/man8/update-grub2.8.html): tạo cấu hình GRUB.
- [systemd machine-id](https://www.freedesktop.org/software/systemd/man/latest/machine-id.html): danh tính máy và xử lý khi nhân bản.
- [Netplan try](https://netplan.readthedocs.io/en/latest/netplan-try/): áp dụng thử cấu hình mạng và giới hạn rollback.
- [cloud-init CLI 24.2](https://docs.cloud-init.io/en/24.2/reference/cli.html): ảnh hưởng của việc làm sạch trạng thái khởi tạo.

