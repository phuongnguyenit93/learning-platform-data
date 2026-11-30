# Nhật ký khởi động, chế độ cứu hộ và khoanh vùng lỗi khởi động

Khi bật máy, hệ thống phải đi qua nhiều giai đoạn trước khi người dùng đăng nhập được: firmware khởi tạo phần cứng, bootloader chọn kernel, kernel nạp driver và tìm filesystem gốc, sau đó tiến trình khởi tạo đầu tiên đưa các dịch vụ lên trạng thái hoạt động. Lỗi ở mỗi giai đoạn có biểu hiện và nguồn log khác nhau. Một máy không vào được màn hình đăng nhập chưa chắc là lỗi của desktop; nguyên nhân có thể nằm ở firmware, bootloader, initramfs, thiết bị lưu trữ, cấu hình mount hoặc một dịch vụ hệ thống.

Để xử lý có hệ thống, cần hiểu **boot sequence**, biết log được ghi ở đâu và còn tồn tại sau reboot hay không, phân biệt **rescue mode**, **emergency mode** và shell của **initramfs**, rồi khoanh vùng lỗi theo giai đoạn. Nguyên tắc quan trọng là thu thập bằng chứng trước, xác định đúng lớp lỗi, thay đổi nhỏ nhất có thể và kiểm tra lại sau mỗi thay đổi.

## 1. Các giai đoạn khởi động của một hệ thống Linux

Một máy Linux dùng UEFI hoặc BIOS thường đi qua các giai đoạn chính sau:

```mermaid
flowchart TD
    A[Power on] --> B[Firmware: POST, thiết bị, boot order]
    B --> C[Bootloader: GRUB hoặc systemd-boot]
    C --> D[Linux kernel + initramfs]
    D --> E[Phát hiện thiết bị và tìm root filesystem]
    E --> F[Switch root / init]
    F --> G[PID 1: systemd hoặc init khác]
    G --> H[Targets và system services]
    H --> I[Login prompt / graphical session]
```

| Giai đoạn | Nhiệm vụ | Dấu hiệu lỗi thường gặp |
| --- | --- | --- |
| Firmware (UEFI/BIOS) | POST, khởi tạo CPU/RAM/thiết bị, chọn thiết bị boot | Không POST, không tìm thấy thiết bị boot, thông báo firmware |
| Bootloader | Đọc cấu hình, chọn kernel và initramfs, chuyển tham số kernel | GRUB prompt, boot entry biến mất, lỗi đọc EFI/system partition |
| Kernel và initramfs | Khởi tạo kernel, nạp driver, phát hiện storage, mở LUKS/LVM/RAID nếu cần | Kernel panic, không tìm thấy root UUID, rơi vào initramfs shell |
| Root filesystem và init | Mount root thật, chuyển root, khởi chạy PID 1 | `switch_root` thất bại, không tìm thấy `/sbin/init`, root mount lỗi |
| Userspace/systemd | Mount filesystem còn lại, khởi động service và target | Emergency mode, service fail, boot chờ device hoặc network |
| Login | Cung cấp console hoặc graphical session | Máy đã boot nhưng không có display manager/login |

Không phải mọi hệ thống đều có đúng cấu trúc giống nhau. Một số dùng systemd-boot, GRUB, initramfs-tools, dracut, OpenRC hoặc init khác. Tuy nhiên, cách phân chia theo giai đoạn vẫn hữu ích để định vị lỗi.

## 2. Firmware, UEFI và BIOS

Firmware là phần mềm mức thấp chạy trước hệ điều hành. Nó thực hiện POST (Power-On Self-Test) ở mức nền tảng, khởi tạo thiết bị cần thiết và chọn đường boot theo cấu hình.

### BIOS và UEFI

- **Legacy BIOS** thường tìm mã boot trong boot sector của thiết bị, sau đó chuyển quyền điều khiển cho bootloader ở giai đoạn tiếp theo.
- **UEFI** đọc các EFI application từ EFI System Partition (ESP), thường là phân vùng FAT32. Firmware lưu các boot entry và thứ tự ưu tiên trong NVRAM.

Trên hệ UEFI, có thể xem một số thông tin boot bằng:

```bash
sudo efibootmgr -v
lsblk -f
findmnt /boot/efi
```

`efibootmgr` hiển thị các UEFI boot entry nếu hệ thống khởi động ở UEFI và công cụ có quyền truy cập biến firmware. Máy boot theo Legacy BIOS có thể không cung cấp thông tin này.

### Secure Boot

Secure Boot kiểm tra chữ ký của các thành phần boot theo trust chain được firmware cấu hình. Một kernel, bootloader hoặc module không được tin cậy có thể bị từ chối nạp. Nếu lỗi xuất hiện ngay sau khi cài kernel hoặc driver ngoài cây, cần kiểm tra trạng thái Secure Boot và chữ ký module thay vì mặc định filesystem bị hỏng.

### Log của firmware

Firmware thường không ghi log vào Linux journal vì Linux chưa chạy. Một số máy lưu event log trong firmware, UEFI variables hoặc BMC/IPMI System Event Log (SEL). Máy chủ có BMC có thể hỗ trợ xem log bằng công cụ quản trị của nhà cung cấp hoặc `ipmitool sel list`; không phải máy cá nhân nào cũng có BMC hay SEL.

Nếu máy không qua được firmware hoặc không tìm thấy thiết bị boot, log Linux có thể hoàn toàn không tồn tại cho lần bật đó. Cần quan sát thông báo trên màn hình, firmware setup và log phần cứng nếu nền tảng hỗ trợ.

## 3. Bootloader và kernel command line

Bootloader như GRUB hoặc systemd-boot cho phép chọn hệ điều hành/kernel, nạp kernel image và initramfs, rồi truyền tham số dòng lệnh cho kernel.

Các tham số có thể điều khiển:

- Thiết bị hoặc UUID được dùng làm root filesystem.
- Chế độ console và mức log kernel.
- Cách initramfs mở LUKS, kích hoạt LVM/RAID hoặc tìm root device.
- Target systemd muốn vào, ví dụ rescue hoặc emergency.
- Tùy chọn debug của kernel, initramfs hoặc systemd.

Sau khi kernel chạy, có thể xem tham số đã nhận:

```bash
cat /proc/cmdline
```

Nếu máy không boot bình thường, menu GRUB thường cho phép chọn kernel cũ hoặc sửa tham số cho một lần boot. Có thể tạm bỏ `quiet`/`splash` để nhìn thông báo chi tiết hơn, hoặc thêm tham số debug phù hợp. Thay đổi trong màn hình chỉnh sửa entry thường chỉ áp dụng cho lần boot đó; cách lưu cấu hình lâu dài phụ thuộc bootloader và bản phân phối.

## 4. Kernel và initramfs

Kernel khởi tạo bộ nhớ, scheduler, driver và các subsystem nền tảng. Trước khi mount được root filesystem thật, hệ thống có thể cần một môi trường nhỏ gọi là **initramfs** (initial RAM filesystem).

Initramfs thường chứa:

- Driver cần để nhận diện storage controller và filesystem.
- Công cụ dò thiết bị và UUID.
- Công cụ mở mã hóa như LUKS.
- Công cụ kích hoạt LVM hoặc RAID.
- Script hoặc init nhỏ để chuẩn bị root filesystem.

Khi root device đã sẵn sàng, initramfs chuyển sang root filesystem thật bằng cơ chế như `switch_root` hoặc `pivot_root`, rồi chạy init của hệ thống.

### Vì sao máy rơi vào initramfs shell?

Các nguyên nhân thường gặp:

- UUID trong kernel command line hoặc cấu hình boot không còn tồn tại.
- Driver storage không có trong initramfs hoặc không được nạp.
- Thiết bị mã hóa chưa mở hoặc thiếu key.
- Volume group LVM hoặc RAID chưa được kích hoạt.
- Root filesystem có lỗi hoặc không thể mount.
- Initramfs cũ không tương thích với kernel/driver mới.

Trong shell initramfs, tập lệnh có thể rất hạn chế. Tùy công cụ tạo initramfs, các lệnh như `lsblk`, `blkid`, `lvm` hoặc `cryptsetup` có thể có hoặc không. Cần dựa vào thông báo lỗi và công cụ hiện diện trong môi trường đó.

## 5. PID 1, systemd và các target

Sau khi root filesystem thật được mount và chuyển root hoàn tất, kernel chạy tiến trình init đầu tiên trong userspace, có PID 1. Trên nhiều bản phân phối Linux hiện đại, PID 1 là systemd.

Systemd quản lý các unit như service, mount, socket, timer và target. **Target** là một nhóm trạng thái hoặc tập hợp unit có quan hệ phụ thuộc.

Một số target thường gặp:

| Target | Mục đích |
| --- | --- |
| `sysinit.target` | Khởi tạo các thành phần hệ thống cơ bản, thiết bị và mount nền tảng. |
| `basic.target` | Mốc hệ thống cơ bản đã được thiết lập. |
| `multi-user.target` | Môi trường nhiều người dùng dạng text, thường có các dịch vụ hệ thống. |
| `graphical.target` | Môi trường đồ họa, thường kéo theo `multi-user.target`. |
| `rescue.target` | Môi trường cứu hộ với một số dịch vụ cơ bản và shell quản trị. |
| `emergency.target` | Môi trường tối thiểu để xử lý lỗi nghiêm trọng. |

Target mặc định có thể xem bằng:

```bash
systemctl get-default
systemctl list-units --type=target
```

Máy có thể hoàn thành phần lớn boot nhưng không tới được `graphical.target` do display manager lỗi. Trong trường hợp đó, kernel và root filesystem có thể vẫn hoạt động bình thường; cần chẩn đoán service/target thay vì sửa bootloader.

## 6. Các nguồn nhật ký khởi động

Không có một file log duy nhất chứa toàn bộ quá trình boot. Mỗi giai đoạn có thể phát thông tin tới một nơi khác nhau.

| Nguồn | Nội dung | Giới hạn |
| --- | --- | --- |
| Màn hình firmware/bootloader | POST, boot entry, thông báo GRUB/UEFI | Có thể không lưu lại sau khi màn hình biến mất. |
| Kernel ring buffer | Thông báo kernel, driver, thiết bị, lỗi mount sớm | Có giới hạn dung lượng; nội dung có thể bị ghi đè hoặc mất khi reboot. |
| systemd journal | Log kernel và userspace khi journald hoạt động | Log có thể chỉ lưu trong RAM nếu cấu hình volatile. |
| `/var/log/*` | Log truyền thống hoặc log riêng của distro/service | Vị trí và nội dung phụ thuộc bản phân phối, daemon và cấu hình. |
| initramfs console | Thông báo tìm root device, mở mã hóa, kích hoạt volume | Có thể không được chuyển đầy đủ vào journal chính. |
| pstore/ramoops | Một số log/panic được giữ qua reboot bằng vùng nhớ dành riêng | Cần kernel, firmware và phần cứng hỗ trợ; không có trên mọi máy. |
| Serial console/netconsole | Log gửi ra thiết bị hoặc máy khác | Cần cấu hình trước khi sự cố xảy ra. |
| BMC/firmware event log | Sự cố phần cứng, nguồn, nhiệt, ECC, watchdog | Chỉ có trên nền tảng hỗ trợ và không thay thế log OS. |

Vì log có thể phân tán, khi chẩn đoán cần xác định giai đoạn lỗi trước rồi chọn nguồn dữ liệu phù hợp.

## 7. systemd journal và log theo từng lần boot

Trên hệ thống dùng systemd, `journalctl` là công cụ chính để truy vấn journal.

```bash
journalctl -b
journalctl -b 0
journalctl -b -1
journalctl --list-boots
```

- `-b` hoặc `-b 0`: log của lần boot hiện tại.
- `-b -1`: lần boot trước.
- `--list-boots`: liệt kê các boot ID mà journal còn lưu.

Mỗi lần boot có một boot ID riêng. Dùng boot ID giúp phân biệt log của các lần khởi động, đặc biệt khi máy đã reboot nhiều lần trong lúc xử lý sự cố.

### Lọc theo mức độ nghiêm trọng

```bash
journalctl -b -p warning
journalctl -b -p err
journalctl -b -p alert
```

Các mức priority theo syslog gồm `debug`, `info`, `notice`, `warning`, `err`, `crit`, `alert` và `emerg`. `-p warning` lấy warning và mức nghiêm trọng hơn; nó không chỉ lấy đúng warning.

### Chỉ xem log kernel

```bash
journalctl -k -b
journalctl -k -b -1
```

`-k` giới hạn truy vấn vào thông điệp kernel được journal lưu. Nếu cần xem riêng một service:

```bash
journalctl -u NetworkManager.service -b
journalctl -u ssh.service -b -1
```

Tên unit khác nhau giữa các bản phân phối; dùng tên service thực tế của hệ thống.

### Xem log theo thời gian

```bash
journalctl -b --since "2026-11-29 08:00:00"
journalctl -b --since "10 minutes ago"
journalctl -b -o short-monotonic
```

Định dạng `short-monotonic` hiển thị thời gian tương đối từ đầu boot, hữu ích khi đồng hồ hệ thống chưa được đồng bộ NTP hoặc thay đổi trong lúc khởi động.

### Theo dõi log trực tiếp

```bash
journalctl -f
journalctl -u example.service -f
```

`-f` theo dõi log mới phát sinh, thích hợp khi thử khởi động lại một service hoặc tái hiện lỗi.

## 8. Journal có còn sau khi reboot không?

systemd-journald có thể lưu journal ở chế độ volatile hoặc persistent.

- Journal volatile thường nằm dưới `/run/log/journal` và mất khi reboot.
- Journal persistent thường nằm dưới `/var/log/journal` và có thể giữ log qua reboot.
- Với `Storage=auto`, systemd-journald thường dùng lưu trữ persistent nếu `/var/log/journal` tồn tại; nếu không, journal có thể chỉ ở volatile storage.

Kiểm tra dung lượng và thư mục:

```bash
journalctl --disk-usage
ls -ld /var/log/journal /run/log/journal
```

Để bật lưu persistent trên hệ thống hỗ trợ systemd-journald, quản trị viên có thể tạo thư mục journal và cấu hình `Storage=persistent` trong `/etc/systemd/journald.conf` hoặc file cấu hình drop-in phù hợp, sau đó khởi động lại journald theo quy trình của distro. Cần bảo đảm filesystem chứa `/var/log` còn dung lượng và quyền sở hữu đúng.

Không nên mặc định `journalctl -b -1` luôn có dữ liệu. Nếu journal trước đó chỉ nằm trong `/run`, lần reboot đã xóa nó. Khi cần điều tra sự cố boot, hãy bật persistent logging trước khi lỗi xảy ra.

### Giới hạn và bảo vệ log

Journal có thể được giới hạn dung lượng hoặc dọn theo retention policy. Log cũng có thể chứa hostname, username, đường dẫn, thông tin thiết bị, đôi khi cả dữ liệu nhạy cảm do ứng dụng ghi sai cách. Cần giới hạn quyền đọc và tránh gửi toàn bộ log ra ngoài mà chưa kiểm tra dữ liệu nhạy cảm.

## 9. Kernel ring buffer và dmesg

Kernel ghi nhiều thông báo vào ring buffer. `dmesg` đọc buffer đó:

```bash
dmesg
dmesg -T
dmesg --level=err,warn
dmesg -w
```

- `dmesg -T` cố gắng chuyển timestamp sang thời gian dễ đọc; timestamp wall-clock có thể không chính xác nếu đồng hồ hệ thống thay đổi.
- `--level=err,warn` lọc mức lỗi và cảnh báo trên phiên bản `dmesg` hỗ trợ tùy chọn này.
- `-w` theo dõi thông báo mới.

Ring buffer có kích thước hữu hạn. Nếu có nhiều log, thông báo cũ có thể bị ghi đè. `dmesg` sau reboot không phải kho lưu lịch sử của các lần boot trước; muốn xem kernel log cũ, cần journal persistent hoặc nguồn log khác.

Một số hệ thống hạn chế quyền đọc `dmesg` qua `kernel.dmesg_restrict`. Nếu gặp `Operation not permitted`, cần dùng quyền phù hợp hoặc truy vấn journal; không nên tắt giới hạn bảo mật chỉ để tiện xem log.

## 10. systemd-analyze và thời gian boot

Nếu hệ thống đã boot đủ để chạy systemd, có thể dùng:

```bash
systemd-analyze time
systemd-analyze blame
systemd-analyze critical-chain
systemd-analyze plot > boot.svg
```

- `time` tóm tắt thời gian firmware, loader, kernel và userspace nếu nền tảng cung cấp được các mốc tương ứng.
- `blame` liệt kê thời gian unit ở trạng thái activating; không tự chứng minh unit đó là nguyên nhân làm chậm toàn bộ boot.
- `critical-chain` thể hiện chuỗi phụ thuộc ảnh hưởng tới mốc target; hữu ích hơn để hiểu các dependency tuần tự.
- `plot` tạo sơ đồ thời gian để xem unit nào chạy song song hoặc nối tiếp.

Một service có thời gian khởi động dài chưa chắc nằm trên critical path. Nếu service chạy song song với các unit khác và hoàn tất trước khi target cần nó, nó có thể không kéo dài tổng thời gian boot.

## 11. Rescue mode và emergency mode

Trên systemd, `rescue.target` và `emergency.target` đều cung cấp môi trường sửa chữa, nhưng mức tối giản khác nhau.

### Rescue mode

`rescue.target` đưa hệ thống vào môi trường bảo trì một người dùng với một số thành phần cơ bản đã được khởi tạo. Các filesystem cục bộ thường đã được mount; một số dịch vụ cơ bản có thể hoạt động. Môi trường này phù hợp khi cần:

- Sửa cấu hình service hoặc boot target.
- Kiểm tra `/etc/fstab` và mount.
- Tắt một service gây treo boot.
- Khôi phục cấu hình mạng hoặc package ở mức userspace.

Có thể yêu cầu systemd chuyển target từ hệ thống đang chạy:

```bash
sudo systemctl isolate rescue.target
```

Lệnh này thay đổi trạng thái hệ thống và có thể dừng các service không thuộc target rescue. Chỉ thực hiện khi có quyền quản trị, hiểu tác động và có console/đường truy cập phục hồi.

### Emergency mode

`emergency.target` là môi trường tối thiểu hơn, dùng khi không thể vào rescue mode hoặc cần kiểm tra vấn đề rất sớm. Nhiều service và mount bổ sung chưa được khởi động; root filesystem có thể ở chế độ read-only. Nó hữu ích khi lỗi trong `sysinit.target`, mount hoặc dependency khiến rescue target cũng không thể đạt được.

```bash
sudo systemctl isolate emergency.target
```

Trong emergency shell, cần kiểm tra trạng thái mount trước khi sửa file. Nếu root đang read-only, không nên mặc định remount read-write khi chưa xác định nguyên nhân.

### So sánh

| Đặc điểm | Rescue mode | Emergency mode |
| --- | --- | --- |
| Mục tiêu | Bảo trì hệ thống cơ bản | Sửa lỗi tối thiểu, rất sớm |
| Thành phần userspace | Một số thành phần cơ bản đã chạy | Ít phụ thuộc và service hơn |
| Filesystem | Filesystem cục bộ thường đã được mount | Có thể chỉ có root tối thiểu, thường read-only tùy đường boot |
| Dùng khi | Service/target hoặc cấu hình userspace lỗi | Mount/init sớm hoặc dependency hệ thống lỗi |
| Công cụ | Có thể dùng thêm tiện ích hệ thống đã khởi tạo | Công cụ có thể rất hạn chế |

Chi tiết phụ thuộc distro và cấu hình unit. Không nên coi rescue và emergency là hai tên gọi cho cùng một môi trường.

## 12. Vào rescue hoặc emergency từ bootloader

Nếu hệ thống không vào được userspace bình thường, có thể dùng menu bootloader để yêu cầu systemd vào target sửa chữa.

Với GRUB, thường có thể:

1. Mở menu GRUB (có thể cần nhấn giữ hoặc bấm phím hiển thị menu tùy cấu hình).
2. Chọn entry kernel cần boot và mở chế độ chỉnh sửa tạm thời.
3. Tìm dòng bắt đầu bằng `linux` hoặc `linuxefi`.
4. Thêm một trong các tham số sau ở cuối dòng:

```text
systemd.unit=rescue.target
```

Hoặc:

```text
systemd.unit=emergency.target
```

5. Boot bằng tổ hợp phím mà GRUB hiển thị, thường là `Ctrl+X` hoặc `F10`.

Tham số này yêu cầu systemd khởi động vào target tương ứng. Nếu lỗi xảy ra trước khi systemd chạy, ví dụ initramfs không tìm thấy root filesystem, tham số target systemd có thể không giúp được; khi đó cần shell initramfs hoặc môi trường live/rescue media.

Một số bản phân phối có menu recovery riêng. Tên menu và cách chỉnh tham số khác nhau giữa GRUB, systemd-boot và bootloader của nhà cung cấp.

## 13. Shell initramfs khác rescue shell của systemd

Đây là khác biệt quan trọng khi khoanh vùng:

- **Initramfs shell:** chạy trước khi root filesystem thật được mount và chuyển root. Dùng để sửa lỗi tìm root device, mở LUKS, kích hoạt LVM/RAID hoặc mount root.
- **Systemd rescue shell:** chạy sau khi kernel đã chuyển sang root filesystem thật và systemd đang quản lý userspace. Dùng để sửa service, cấu hình, mount và target.
- **Systemd emergency shell:** môi trường userspace tối thiểu, thường được gọi khi một bước khởi tạo sớm thất bại hoặc theo tham số boot.
- **Live/rescue media:** một hệ điều hành độc lập boot từ USB/network, có thể mount filesystem của máy lỗi để kiểm tra ngoại tuyến.

Với dracut, các tham số như `rd.break` hoặc `rd.shell` có thể đưa người quản trị vào shell ở các mốc initramfs. Vị trí break có thể được chỉ định cụ thể, ví dụ `rd.break=pre-mount` hoặc `rd.break=pre-pivot`, tùy phiên bản. Với initramfs-tools trên Debian/Ubuntu, tham số `break=` có semantics và vị trí khác. Cần tra đúng công cụ tạo initramfs của distro.

## 14. Thu thập log khi boot không hoàn tất

Nếu boot thất bại trước khi journald của root filesystem hoạt động, journal chính có thể thiếu phần log quan trọng. Một số cách thu thập bổ sung:

### Bỏ quiet/splash

Tạm bỏ `quiet` hoặc `splash` trong kernel command line để quan sát thông báo kernel và initramfs trên console.

### Tăng mức log kernel

Tham số `loglevel=` hoặc `ignore_loglevel` có thể làm hiện nhiều thông báo kernel hơn. Mức cụ thể và cách hiển thị phụ thuộc kernel console configuration.

### Serial console

Máy chủ hoặc thiết bị nhúng có thể gửi log ra serial console. Ví dụ tham số kernel có dạng:

```text
console=ttyS0,115200n8
```

Phải dùng đúng thiết bị serial, baud rate và cấu hình đầu nhận. Serial console hữu ích khi màn hình local không hiển thị hoặc máy boot từ xa.

### Early console

`earlycon` có thể giúp hiển thị log kernel rất sớm, trước khi driver console đầy đủ hoạt động. Cú pháp phụ thuộc phần cứng và firmware; dùng sai có thể không tạo ra output.

### pstore và ramoops

Một số nền tảng cấu hình pstore/ramoops để giữ log panic hoặc console qua reboot. Có thể kiểm tra:

```bash
mount | grep pstore
ls -l /sys/fs/pstore
```

Nếu có `systemd-pstore`, dữ liệu có thể được lưu trữ lại ở vị trí như `/var/lib/systemd/pstore/`. Không phải kernel hay phần cứng nào cũng hỗ trợ; pstore cũng có giới hạn dung lượng và retention.

## 15. Quy trình khoanh vùng lỗi theo dấu hiệu

Thay vì thử sửa nhiều thành phần cùng lúc, hãy xác định giai đoạn cuối cùng đã hoàn thành.

| Dấu hiệu | Lớp nghi ngờ đầu tiên | Bằng chứng nên thu thập |
| --- | --- | --- |
| Không có POST hoặc máy tự tắt sớm | Nguồn, mainboard, RAM, CPU, nhiệt | Firmware/BMC event log, mã POST, kiểm tra phần cứng |
| Firmware báo không có boot device | Boot order, ESP, ổ lưu trữ | UEFI boot entries, nhận diện disk, trạng thái ESP |
| GRUB prompt hoặc không thấy kernel entry | Bootloader/config/partition | Ảnh màn hình, GRUB config, EFI entry, filesystem boot |
| Kernel panic rất sớm | Kernel, initramfs, driver, phần cứng | Console, `pstore`, serial log, kernel version |
| Rơi vào initramfs shell | Root UUID, storage driver, LUKS/LVM/RAID | `/proc/cmdline`, `blkid`, `ls`, log initramfs |
| Vào emergency mode | `fstab`, filesystem, mount unit, sysinit dependency | `journalctl -xb`, `systemctl --failed`, `findmnt` |
| Multi-user boot được nhưng không có GUI | Display manager, GPU driver, graphical target | `systemctl status display-manager`, journal service |
| Boot rất chậm | Device timeout, network mount, service dependency | `systemd-analyze`, journal theo monotonic time |

Một triệu chứng có thể có nhiều nguyên nhân. Bảng trên chỉ giúp chọn nơi bắt đầu điều tra, không thay thế bằng chứng.

## 16. Đọc journal để tìm lỗi boot

Một quy trình ban đầu trên máy đã boot được:

```bash
# Liệt kê các lần boot còn trong journal
journalctl --list-boots

# Xem warning/error của lần boot hiện tại
journalctl -b -p warning

# Xem log kernel của lần boot hiện tại
journalctl -k -b

# Xem log lần boot trước nếu journal đã lưu persistent
journalctl -b -1

# Xem các unit đang failed
systemctl --failed
```

Tìm log từ thời điểm gần cuối boot trước:

```bash
journalctl -b -1 -o short-monotonic
journalctl -b -1 -p err
```

Khi một service lỗi:

```bash
systemctl status example.service
journalctl -u example.service -b
systemctl cat example.service
```

`systemctl status` thường cho biết trạng thái gần nhất và một phần log; `journalctl -u` giúp xem lịch sử đầy đủ hơn. `systemctl cat` hiển thị unit và drop-in đã áp dụng, hữu ích khi cấu hình bị override.

## 17. Khoanh vùng lỗi `/etc/fstab` và mount

Một entry sai trong `/etc/fstab` có thể khiến boot chờ thiết bị không tồn tại hoặc chuyển sang emergency mode.

Các nguyên nhân thường gặp:

- UUID hoặc LABEL đã thay đổi sau khi thay ổ/partition.
- Gõ sai mount point hoặc filesystem type.
- Thiết bị mạng chưa sẵn sàng.
- Tùy chọn mount không hợp lệ.
- Thiết bị tùy chọn không có `nofail` hoặc timeout phù hợp.
- Filesystem cần kiểm tra/sửa chữa trước khi mount.

Lệnh kiểm tra:

```bash
cat /etc/fstab
lsblk -f
blkid
findmnt --verify --verbose
systemctl status local-fs.target
systemctl --failed
```

`findmnt --verify` kiểm tra cú pháp và khả năng phân giải một số thông tin trong fstab; nó không chứng minh mọi thiết bị sẽ luôn sẵn sàng trong boot thực tế.

Nếu một mount là tùy chọn và không nên chặn boot khi thiết bị vắng mặt, có thể cân nhắc `nofail` cùng timeout phù hợp. Không thêm `nofail` bừa bãi cho root filesystem, filesystem chứa dữ liệu ứng dụng bắt buộc hoặc mount mà service phụ thuộc; làm vậy có thể khiến hệ thống boot trong trạng thái thiếu dữ liệu.

Sau khi sửa cấu hình, kiểm tra lại bằng `findmnt --verify --verbose` và thử mount theo cách phù hợp trước khi reboot. Giữ một bản sao cấu hình cũ và chỉ thay đổi dòng liên quan.

## 18. Khoanh vùng lỗi root UUID, LUKS, LVM và RAID

Khi initramfs không tìm thấy root filesystem, kiểm tra các lớp theo thứ tự:

1. Xem kernel command line bằng `cat /proc/cmdline` nếu shell có `/proc`.
2. Liệt kê thiết bị và filesystem bằng `ls`, `blkid` hoặc `lsblk -f` nếu có.
3. So sánh `root=UUID=...` với UUID thực tế.
4. Nếu root được mã hóa, kiểm tra thiết bị LUKS đã mở chưa và key có đúng không.
5. Nếu root nằm trên LVM, kiểm tra volume group và logical volume đã được kích hoạt chưa.
6. Nếu dùng RAID, kiểm tra array đã assemble và trạng thái thành viên.
7. Xem driver storage/controller có được nạp trong initramfs không.

Các công cụ có thể có trong initramfs:

```bash
cat /proc/cmdline
blkid
ls /dev/disk/by-uuid
ls /dev/mapper
```

Không phải initramfs nào cũng có đủ lệnh. Nếu môi trường quá hạn chế hoặc cần thao tác phức tạp, dùng rescue media có công cụ phù hợp và mount đúng volume.

## 19. Kernel regression và initramfs không đồng bộ

Nếu lỗi bắt đầu ngay sau khi cập nhật kernel hoặc driver, hãy thử boot một kernel cũ từ menu bootloader. Nếu kernel cũ boot thành công, khả năng cao lỗi liên quan kernel mới, module, firmware hoặc initramfs tương ứng.

Kiểm tra:

```bash
uname -r
ls -lh /boot
```

`uname -r` cho biết kernel đang chạy, không phải kernel đã thất bại ở lần boot trước. Cần ghi lại version trong menu boot hoặc log trước khi thử.

Initramfs có thể cần được tạo lại nếu thiếu module hoặc cấu hình storage mới. Công cụ khác nhau theo distro, ví dụ `update-initramfs` trên Debian/Ubuntu hoặc `dracut` trên Fedora/RHEL. Không chạy lệnh tái tạo initramfs một cách máy móc trước khi xác định đúng kernel, boot layout và công cụ của hệ thống.

Nếu lỗi liên quan module ngoài cây kernel, kiểm tra Secure Boot, chữ ký module, DKMS/build status và tính tương thích với kernel đang chọn.

## 20. Service fail và boot target không đạt

Khi hệ thống đã vào userspace nhưng boot không hoàn tất, kiểm tra unit failed và dependency:

```bash
systemctl --failed
systemctl status example.service
journalctl -u example.service -b -p warning
systemctl list-dependencies multi-user.target
```

Không phải mọi unit failed đều chặn boot. Một service tùy chọn có thể fail nhưng target mặc định vẫn đạt. Cần xem unit đó có nằm trên dependency path bắt buộc hay không.

Nếu lỗi xuất hiện sau khi cài đặt hoặc thay đổi service:

1. Đọc thông báo lỗi đầy đủ trong journal.
2. Xem `systemctl cat` để kiểm tra unit và drop-in.
3. Kiểm tra user/group, quyền file, biến môi trường, đường dẫn và dependency.
4. Kiểm tra cổng mạng hoặc tài nguyên mà service cần.
5. Sửa một nguyên nhân, chạy `systemctl daemon-reload` nếu unit file thay đổi, rồi restart unit.
6. Xác minh trạng thái và log sau khi restart.

Không nên disable hàng loạt service chỉ để boot nhanh hơn; điều đó có thể che lỗi hoặc làm mất chức năng phụ thuộc.

## 21. Sửa chữa filesystem an toàn

Filesystem error có thể khiến root hoặc data volume không mount được. Trước khi sửa, cần xác định đúng filesystem, loại filesystem, trạng thái mount và mức độ quan trọng của dữ liệu.

Các nguyên tắc:

- Không chạy công cụ sửa chữa filesystem trên filesystem đang được mount; chỉ dùng cơ chế kiểm tra/sửa online khi tài liệu của filesystem xác nhận rõ hỗ trợ trường hợp đó.
- Với root filesystem, thường cần boot từ rescue/live media hoặc môi trường initramfs phù hợp để unmount trước khi sửa.
- Xác định đúng thiết bị bằng UUID, `lsblk -f`, `blkid` và mapping LUKS/LVM/RAID; không đoán `/dev/sda1`.
- Sao lưu dữ liệu quan trọng hoặc tạo snapshot phù hợp trước thao tác có thể thay đổi metadata.
- Dùng công cụ đúng filesystem. Ví dụ ext4 dùng `e2fsck`; XFS dùng `xfs_repair` theo hướng dẫn XFS; Btrfs có công cụ và quy trình riêng.
- Đọc output và dừng nếu công cụ báo thiết bị không đúng, đang mounted hoặc có lỗi phần cứng nghiêm trọng.

`fsck` là frontend có thể gọi checker theo filesystem type; không có nghĩa mọi filesystem đều được sửa theo cùng cách. Đặc biệt, không dùng tùy chọn sửa chữa mạnh hoặc thao tác ghi trực tiếp khi chưa hiểu hậu quả.

Sau khi sửa, kiểm tra lại filesystem, mount và log kernel. Nếu lỗi I/O hoặc bad sector tiếp tục xuất hiện, cần điều tra thiết bị lưu trữ; sửa filesystem không chữa được phần cứng đang hỏng.

## 22. Khôi phục từ live/rescue media

Nếu hệ thống không thể vào initramfs shell hoặc rescue target, boot bằng USB/DVD/network rescue media có thể cung cấp môi trường độc lập.

Quy trình tổng quát:

1. Chọn boot device từ firmware menu.
2. Khởi chạy môi trường live/rescue tương thích kiến trúc và filesystem.
3. Xác định disk, partition, LUKS, LVM và RAID bằng `lsblk -f`, `blkid` và công cụ tương ứng.
4. Mount filesystem cần kiểm tra vào mount point riêng, không ghi đè dữ liệu.
5. Sao lưu log/cấu hình quan trọng trước khi sửa.
6. Nếu cần chroot để sửa bootloader, initramfs hoặc package, mount đúng các filesystem phụ như `/dev`, `/proc`, `/sys` và `/run` theo hướng dẫn distro.
7. Sửa đúng lớp lỗi, kiểm tra lại cấu hình, unmount sạch sẽ rồi reboot.

Chroot không tự tạo môi trường boot hoàn chỉnh. Nếu mount sai root hoặc bỏ sót ESP/boot partition, lệnh cập nhật bootloader/initramfs có thể ghi vào sai vị trí. Cần xác minh layout trước khi chạy công cụ sửa chữa.

## 23. Một số tình huống thực tế

### Tình huống A: Emergency mode sau khi thêm ổ đĩa

Máy vào emergency shell ngay sau khi thêm một entry vào `/etc/fstab`.

Khoanh vùng:

1. Chạy `journalctl -xb` để xem unit mount hoặc local-fs dependency thất bại.
2. Kiểm tra `systemctl --failed` và `systemctl status local-fs.target`.
3. Đối chiếu UUID trong `/etc/fstab` với `blkid`.
4. Nếu UUID sai, sửa đúng entry hoặc xử lý thiết bị tùy chọn theo yêu cầu vận hành.
5. Kiểm tra bằng `findmnt --verify --verbose`, rồi thử mount.
6. Reboot và xác nhận mount/service đã hoạt động.

Không nên xóa mọi entry fstab hoặc thêm `nofail` cho tất cả mount; cần sửa đúng thiết bị gây lỗi.

### Tình huống B: Rơi vào initramfs sau cập nhật kernel

Kernel mới không tìm thấy root filesystem, nhưng kernel cũ boot được.

Khoanh vùng:

1. Ghi lại kernel version mới và cũ.
2. Xem `root=UUID` trong `/proc/cmdline` nếu có.
3. Kiểm tra thiết bị storage, LUKS/LVM và driver có xuất hiện trong initramfs không.
4. So sánh initramfs mới với cấu hình storage hiện tại.
5. Boot kernel cũ để khôi phục dịch vụ tạm thời.
6. Tạo lại initramfs cho kernel mới bằng công cụ đúng distro, sau khi kiểm tra nguyên nhân.

### Tình huống C: Boot xong nhưng không có giao diện đồ họa

Máy hiển thị console login, nhưng desktop không xuất hiện.

Khoanh vùng:

1. Kiểm tra `systemctl get-default`.
2. Kiểm tra `systemctl status display-manager`.
3. Đọc `journalctl -u display-manager -b`.
4. Kiểm tra driver GPU, cấu hình display server và dung lượng filesystem.
5. Nếu multi-user.target hoạt động, xử lý display manager/driver thay vì sửa bootloader.

### Tình huống D: Boot chậm do mount mạng

Máy chờ lâu trước khi login vì mount NFS không sẵn sàng.

Khoanh vùng:

1. Xem `systemd-analyze critical-chain`.
2. Tìm unit `.mount` hoặc `.automount` trong journal.
3. Kiểm tra DNS, route, network-online target và máy chủ NFS.
4. Xác định mount có bắt buộc cho boot không; chỉ dùng `nofail`, automount hoặc timeout khác nếu ứng dụng chấp nhận hành vi đó.

## 24. Tạo quy trình log và phục hồi trước khi sự cố xảy ra

Khả năng điều tra phụ thuộc nhiều vào chuẩn bị trước:

- Bật persistent journal nếu cần xem log qua reboot.
- Giữ retention phù hợp và bảo đảm filesystem log có dung lượng.
- Cấu hình serial console hoặc remote console cho máy chủ quan trọng.
- Kiểm tra pstore/ramoops nếu phần cứng hỗ trợ.
- Ghi nhận kernel version, bootloader, initramfs tool và cấu hình storage.
- Duy trì rescue media đã kiểm tra khả năng boot và nhận diện ổ đĩa.
- Lưu bản sao cấu hình quan trọng như fstab, bootloader entry và cấu hình mã hóa ở nơi an toàn.
- Có quy trình truy cập console ngoài băng (out-of-band) cho máy chủ từ xa.
- Kiểm tra backup và quy trình khôi phục định kỳ, không đợi đến khi máy không boot được.

Log chỉ có giá trị khi có thể truy cập đúng lúc, có timestamp/boot ID để đối chiếu và không bị mất ngay sau reboot.

## 25. Bảo mật khi dùng rescue mode và chia sẻ log

Rescue shell thường cấp quyền quản trị cao. Người có quyền truy cập console có thể đọc dữ liệu, sửa boot configuration hoặc thay đổi tài khoản tùy cách hệ thống được bảo vệ. Vì vậy:

- Bảo vệ firmware setup bằng mật khẩu và giới hạn boot từ thiết bị ngoài nếu phù hợp.
- Dùng mã hóa toàn bộ đĩa khi mô hình đe dọa yêu cầu bảo vệ dữ liệu khi mất thiết bị.
- Giới hạn quyền truy cập console và rescue media.
- Không để shell rescue mở trên máy chủ không giám sát.
- Kiểm tra log trước khi gửi ra ngoài; loại bỏ token, session ID, địa chỉ nội bộ hoặc dữ liệu cá nhân nếu không cần.
- Sau khi sửa, thoát rescue mode, xác nhận target bình thường và kiểm tra không còn tài khoản/khóa tạm thời được thêm trong quá trình cứu hộ.

## 26. Những hiểu nhầm thường gặp

- **“Mọi lỗi boot đều nằm trong journal.”** Firmware và bootloader chạy trước journald; initramfs cũng có thể không chuyển toàn bộ log sang journal chính.
- **“`journalctl -b -1` luôn xem được lần boot trước.”** Chỉ khi journal của lần boot trước được lưu persistent và chưa bị dọn.
- **“Rescue mode và emergency mode giống nhau.”** Rescue có môi trường cơ bản đầy đủ hơn; emergency tối thiểu và dùng cho lỗi sớm/nghiêm trọng.
- **“Initramfs shell là systemd emergency shell.”** Initramfs chạy trước root filesystem thật; emergency target thuộc userspace sau khi systemd đã chạy.
- **“Một unit failed luôn làm boot thất bại.”** Unit tùy chọn có thể fail mà target mặc định vẫn đạt.
- **“`systemd-analyze blame` cho biết chính xác nguyên nhân boot chậm.”** Cần đối chiếu dependency và critical chain; thời gian activating không đồng nghĩa tác động lên tổng thời gian boot.
- **“Có thể chạy fsck trên root đang mount.”** Công cụ sửa chữa filesystem thường cần filesystem unmounted; thao tác trên filesystem đang dùng có thể làm hỏng dữ liệu.
- **“Thêm `nofail` sửa được lỗi mount.”** Nó thay đổi việc mount có chặn boot hay không, nhưng có thể khiến service chạy khi dữ liệu cần thiết chưa sẵn sàng.
- **“Tạo lại initramfs luôn sửa được lỗi root device.”** Chỉ hữu ích nếu nguyên nhân là nội dung initramfs; cần xác định driver, UUID, LUKS/LVM/RAID và cấu hình trước.
- **“Boot được kernel cũ nghĩa là ổ đĩa đã hỏng.”** Có thể là regression kernel/module/initramfs hoặc Secure Boot; cần so sánh log và phiên bản.

## 27. Bài tập tự kiểm tra

### Bài 1: Chọn nguồn log

Máy không tìm thấy boot device và dừng trong firmware trước khi GRUB xuất hiện. Có thể tìm thông tin ở đâu?

**Lời giải:** Kiểm tra firmware setup, boot order, UEFI boot entries, trạng thái thiết bị lưu trữ và firmware/BMC event log nếu có. Journal Linux có thể chưa được tạo cho lần boot đó.

### Bài 2: Xem lần boot trước

Máy đã reboot sau một sự cố. Lệnh nào giúp xem log của lần boot trước nếu journal đã được lưu persistent?

**Lời giải:** `journalctl -b -1`; dùng `journalctl --list-boots` để xác nhận boot ID còn trong journal.

### Bài 3: Phân biệt initramfs và emergency

Máy báo không tìm thấy root UUID rồi đưa ra shell trước khi có prompt systemd. Đây là môi trường nào?

**Lời giải:** Đây thường là initramfs shell, trước khi root filesystem thật được mount và chuyển root. Cần kiểm tra kernel command line, UUID, storage driver, LUKS/LVM/RAID.

### Bài 4: Emergency mode do fstab

Sau khi thêm một mount vào `/etc/fstab`, máy vào emergency mode. Nên kiểm tra gì trước?

**Lời giải:** Xem `journalctl -xb`, `systemctl --failed`, `systemctl status local-fs.target`, đối chiếu UUID bằng `blkid` và kiểm tra cú pháp bằng `findmnt --verify --verbose`.

### Bài 5: Boot chậm

`systemd-analyze blame` cho thấy một service mất 40 giây. Có thể kết luận service đó làm tổng boot chậm 40 giây không?

**Lời giải:** Không. Cần xem `systemd-analyze critical-chain` và dependency để biết service có nằm trên đường găng hay chạy song song.

### Bài 6: Sửa filesystem

Root filesystem đang được mount read-write nhưng có cảnh báo corruption. Có nên chạy công cụ sửa chữa trực tiếp trên mount đó không?

**Lời giải:** Không nên. Cần xác định loại filesystem và boot vào môi trường phù hợp để unmount trước khi dùng công cụ sửa chữa theo hướng dẫn của filesystem.

## Ghi nhớ

- Boot đi qua firmware, bootloader, kernel/initramfs, root filesystem, PID 1/systemd, services/targets và login; xác định giai đoạn cuối cùng hoàn thành giúp thu hẹp nguyên nhân.
- Firmware và bootloader có thể lỗi trước khi journal hoạt động; cần firmware screen, UEFI/BMC log, serial console hoặc nguồn log riêng.
- `journalctl -b`, `-b -1`, `--list-boots`, `-k`, `-u` giúp truy vấn log theo boot, kernel và service; log boot cũ cần persistent journal.
- `dmesg` đọc kernel ring buffer hiện tại; buffer hữu hạn và không thay thế kho log lịch sử.
- `systemd-analyze critical-chain` giúp hiểu dependency trên đường boot; `blame` chỉ là một góc nhìn về thời gian activating của unit.
- Rescue target cung cấp môi trường bảo trì cơ bản; emergency target tối thiểu hơn; initramfs shell chạy trước root filesystem thật.
- Lỗi `fstab`, UUID, driver storage, LUKS/LVM/RAID, initramfs và service cần được kiểm tra ở đúng giai đoạn.
- Persistent logging, serial console và pstore nên được chuẩn bị trước sự cố nếu hệ thống cần khả năng điều tra cao.
- Chỉ sửa filesystem sau khi xác định đúng thiết bị, filesystem type và trạng thái mount; thường phải unmount trước khi repair.
- Thu thập bằng chứng, thay đổi nhỏ, xác minh sau mỗi bước và bảo vệ rescue shell/log để phục hồi an toàn.
