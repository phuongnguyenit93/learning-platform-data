# Khởi tạo nhân, nhận diện thiết bị và gắn hệ thống tệp gốc

## 1. Từ kernel đã được nạp đến hệ thống có thể chạy ứng dụng

Sau khi firmware và bootloader chuyển quyền điều khiển cho kernel Linux, máy tính vẫn chưa sẵn sàng chạy các ứng dụng thông thường. Kernel phải khởi tạo các cơ chế nền tảng, nhận diện phần cứng, nạp driver cần thiết, tìm thiết bị chứa hệ thống tệp gốc và gắn hệ thống tệp đó vào cây thư mục. Cuối cùng, kernel khởi chạy tiến trình đầu tiên ở không gian người dùng, thường là một hệ thống init như systemd.

**Hệ thống tệp gốc (root filesystem)** là hệ thống tệp được gắn tại đường dẫn gốc / của môi trường Linux đang chạy. Nó cung cấp các thư mục và chương trình thiết yếu như /etc, /bin hoặc /usr, thư viện, cấu hình và chương trình init. Root filesystem không nhất thiết nằm trên một phân vùng đĩa vật lý đơn giản: nó có thể nằm trên LVM, RAID, thiết bị mã hóa, thiết bị mạng hoặc một lớp lưu trữ khác.

Quá trình khởi động cần phối hợp nhiều lớp:

- Kernel quản lý CPU, bộ nhớ, tiến trình, driver, thiết bị và hệ thống tệp.
- Driver điều khiển thiết bị lưu trữ và các bus cần thiết để truy cập thiết bị đó.
- Initramfs cung cấp môi trường người dùng tối thiểu để chuẩn bị root filesystem khi kernel chưa thể truy cập trực tiếp.
- VFS (Virtual Filesystem Switch) cung cấp giao diện chung cho nhiều loại hệ thống tệp.
- Tiến trình PID 1 tiếp quản việc khởi chạy dịch vụ và quản lý vòng đời hệ thống.

Trong môn **Computer Science System Foundations**, đây là ví dụ kết nối giữa kernel, driver, thiết bị, bộ nhớ, hệ thống tệp, tiến trình và không gian người dùng.

## 2. Toàn cảnh chuỗi khởi động

Một chuỗi khởi động Linux phổ biến có thể mô tả như sau:

~~~mermaid
flowchart TD
    FW["Firmware và bootloader<br/>đã nạp kernel + initramfs"]
    K["Kernel: giải nén và khởi tạo lõi"]
    HW["Khám phá bus, thiết bị<br/>và khởi tạo driver"]
    IR["Gắn rootfs ban đầu<br/>và chạy /init trong initramfs"]
    DEV["Nhận diện thiết bị lưu trữ<br/>nạp module và tạo device node"]
    ROOT["Tìm, kiểm tra và mount<br/>root filesystem thật"]
    SWITCH["switch_root / pivot_root<br/>chuyển sang root filesystem thật"]
    PID1["Khởi chạy init, thường là PID 1"]
    SVC["Khởi tạo dịch vụ và mục tiêu hệ thống"]

    FW --> K --> HW --> IR --> DEV --> ROOT --> SWITCH --> PID1 --> SVC
~~~

Đây là mô hình phổ biến khi bootloader cung cấp initramfs. Một số hệ thống có thể bỏ qua initramfs và để kernel tự gắn root filesystem nếu driver, thiết bị và hệ thống tệp cần thiết đã sẵn sàng. Một số hệ thống nhúng hoặc appliance có chuỗi khởi động riêng.

Bài học này tập trung vào giai đoạn từ khi kernel nhận quyền điều khiển đến lúc root filesystem thật được gắn và PID 1 bắt đầu chạy. Việc firmware tìm thiết bị boot và bootloader nạp kernel thuộc giai đoạn trước đó.

## 3. Kernel khởi tạo những gì?

Kernel bắt đầu bằng các bước phụ thuộc kiến trúc CPU và cấu hình build. Sau khi giải nén nếu cần, kernel thiết lập môi trường thực thi đủ để vận hành phần cứng và chạy mã kernel.

Các nhóm công việc chính gồm:

1. **CPU và ngắt:** thiết lập các cấu trúc cần thiết cho CPU, xử lý ngoại lệ, ngắt và bộ định thời.
2. **Bộ nhớ:** khởi tạo quản lý bộ nhớ vật lý, phân vùng vùng nhớ, page table và bộ cấp phát kernel.
3. **Lập lịch:** thiết lập cơ chế lập lịch để kernel và các tiến trình có thể được thực thi.
4. **Các subsystem lõi:** khởi tạo driver framework, VFS, block layer, mạng, IPC và các thành phần khác theo cấu hình.
5. **Console và log:** thiết lập đầu ra console phù hợp để thông báo sự kiện khởi động và lỗi.
6. **Root filesystem ban đầu:** chuẩn bị rootfs trong RAM hoặc môi trường tương đương để có thể chạy chương trình khởi tạo sớm.

Không phải mọi driver đều được khởi tạo ngay trong một thời điểm duy nhất. Một số driver được tích hợp trực tiếp vào kernel; một số khác được nạp sau dưới dạng module. Kernel cũng có thể tiếp tục nhận diện thiết bị khi bus hoặc thiết bị được phát hiện muộn hơn.

Các thông điệp khởi động có thể được xem qua kernel log sau khi hệ thống hoạt động, thường bằng:

~~~sh
dmesg
~~~

Trên hệ thống dùng systemd, có thể xem log của lần boot hiện tại:

~~~sh
journalctl -b -k
~~~

Lệnh và quyền truy cập log có thể khác tùy bản phân phối và cấu hình.

## 4. Kernel nhận diện thiết bị như thế nào?

Kernel cần biết thiết bị nào hiện diện, thiết bị thuộc loại nào và driver nào có thể điều khiển nó. Cách khám phá phụ thuộc bus và nền tảng phần cứng.

### 4.1. Bus và cơ chế mô tả phần cứng

Một máy tính có thể chứa nhiều loại bus hoặc interconnect:

- **PCI/PCI Express:** thường dùng cho card mạng, bộ điều khiển lưu trữ, GPU và nhiều thiết bị mở rộng.
- **USB:** thiết bị ngoại vi có thể được kết nối hoặc tháo ra khi máy đang chạy.
- **SATA/SAS/NVMe:** các giao diện và giao thức thường gặp của thiết bị lưu trữ.
- **I²C, SPI và các bus nhúng:** thường gặp trên bo mạch nhúng và hệ thống SoC.

Firmware và nền tảng cung cấp thông tin mô tả phần cứng theo cách khác nhau:

- Trên nhiều hệ thống x86, **ACPI** mô tả thiết bị, tài nguyên và phương thức quản lý nguồn.
- Trên nhiều hệ thống ARM và hệ thống SoC, **Device Tree** mô tả các thiết bị tích hợp, địa chỉ, ngắt và kết nối bus.
- Một số bus như PCI có thể được kernel dò tìm trực tiếp để phát hiện thiết bị.

Kernel kết hợp thông tin nền tảng với quá trình dò bus để xây dựng mô hình thiết bị. Không phải mọi thiết bị đều được phát hiện theo cùng một cách.

### 4.2. Driver khớp và khởi tạo thiết bị

Driver là phần mã biết cách giao tiếp với một loại thiết bị cụ thể. Khi kernel phát hiện thiết bị, driver framework tìm driver có thể hỗ trợ thiết bị đó dựa trên thông tin nhận dạng hoặc thuộc tính tương thích.

Một quy trình khái quát:

1. Bus hoặc firmware mô tả một thiết bị.
2. Kernel tạo đối tượng thiết bị trong mô hình thiết bị.
3. Driver phù hợp được tìm thấy.
4. Hàm probe của driver kiểm tra thiết bị và tài nguyên cần thiết.
5. Driver thiết lập vùng thanh ghi, ngắt, DMA, hàng đợi hoặc cấu trúc điều khiển.
6. Thiết bị được đăng ký với subsystem tương ứng, ví dụ block layer hoặc network stack.

Nếu driver không có, không được nạp hoặc probe thất bại, thiết bị có thể không xuất hiện dưới dạng thiết bị sử dụng được. Ví dụ, kernel có thể nhận ra bộ điều khiển NVMe trên bus PCIe nhưng không thể đọc phân vùng root nếu driver NVMe chưa sẵn sàng.

### 4.3. Module và driver tích hợp sẵn

Driver có thể được:

- **Tích hợp vào kernel (built-in):** mã driver nằm trong image kernel và sẵn sàng trong giai đoạn khởi tạo phù hợp.
- **Biên dịch thành module:** mã driver được nạp khi cần, thường bằng cơ chế module của kernel và các công cụ userspace như modprobe.

Nếu root filesystem nằm trên thiết bị cần một driver module, module đó phải có sẵn trong initramfs hoặc phải được tích hợp sẵn vào kernel. Nếu không, hệ thống có thể rơi vào tình huống không thể tìm thấy root device để tiếp tục boot.

## 5. Kernel biểu diễn thiết bị bằng những giao diện nào?

Linux cung cấp một số giao diện để quan sát thiết bị và driver:

| Giao diện | Vai trò |
|---|---|
| /sys | sysfs phản ánh mô hình thiết bị, driver, bus và nhiều thuộc tính kernel |
| /dev | Các device node mà chương trình có thể mở để truy cập thiết bị hoặc giao diện kernel |
| /proc | Thông tin tiến trình và nhiều trạng thái runtime của kernel |
| Kernel log | Thông điệp về dò thiết bị, driver, lỗi và hoạt động subsystem |

Ví dụ, có thể xem các thiết bị block mà kernel nhận diện:

~~~sh
ls /sys/block
cat /proc/partitions
~~~

Có thể liệt kê thiết bị và phân vùng theo công cụ userspace:

~~~sh
lsblk
lsblk -f
~~~

Cần phân biệt **thiết bị kernel đã nhận diện** với **device node có tên dễ đọc trong /dev**. Kernel quản lý đối tượng thiết bị và driver; devtmpfs có thể cung cấp device node cơ bản, còn udev thường xử lý sự kiện thiết bị ở userspace để đặt quyền, tạo symlink ổn định và áp dụng quy tắc đặt tên. Cách tổ chức cụ thể phụ thuộc cấu hình hệ thống.

Ví dụ, cùng một thiết bị có thể xuất hiện dưới tên /dev/sda ở một lần boot và /dev/sdb ở lần khác do thứ tự phát hiện thay đổi. Đường dẫn /dev/disk/by-uuid hoặc /dev/disk/by-partuuid giúp tham chiếu thiết bị bằng định danh ổn định hơn.

## 6. Block device và hệ thống tệp gốc

Root filesystem thường nằm trên một block device hoặc một lớp thiết bị được xây dựng từ nhiều block device. Block device cung cấp khả năng đọc/ghi theo các khối dữ liệu; hệ thống tệp tổ chức các khối đó thành tệp, thư mục, inode hoặc cấu trúc tương đương.

Một đường đi lưu trữ có thể gồm nhiều lớp:

~~~mermaid
flowchart TD
    FS["Hệ thống tệp<br/>ext4, XFS, Btrfs..."]
    DM["Device mapper<br/>LVM hoặc mã hóa"]
    RAID["md RAID hoặc lớp ghép khác"]
    PART["Phân vùng hoặc thiết bị block"]
    CTRL["Bộ điều khiển và driver"]
    DEV["SSD / HDD / thiết bị mạng"]

    FS --> DM --> RAID --> PART --> CTRL --> DEV
~~~

Sơ đồ chỉ là một ví dụ minh họa; không phải máy nào cũng có đủ các lớp này hoặc dùng đúng thứ tự trên. Root device có thể là một phân vùng trực tiếp, logical volume, thiết bị RAID, volume giải mã từ LUKS, thiết bị iSCSI hoặc root filesystem qua mạng.

Để mount được root filesystem, kernel hoặc initramfs phải làm cho toàn bộ chuỗi phụ thuộc sẵn sàng:

- Driver bus và bộ điều khiển lưu trữ.
- Driver thiết bị block.
- Lớp RAID, device mapper hoặc mã hóa nếu có.
- Driver hệ thống tệp tương ứng.
- Định danh và tham số mount chính xác.

## 7. Vai trò của tham số root= trên kernel command line

Bootloader thường truyền các tham số cho kernel qua kernel command line. Tham số quan trọng là root=, dùng để chỉ định thiết bị hoặc nguồn chứa root filesystem. Nếu có initramfs, chương trình /init thường đọc tham số này để tìm thiết bị và chuẩn bị các lớp lưu trữ; nếu không có initramfs, kernel có thể tự xử lý việc tìm và mount root khi các driver cùng filesystem cần thiết đã sẵn sàng.

Một ví dụ minh họa:

~~~text
root=UUID=8f2a...-.... ro
~~~

Các cách tham chiếu thường gặp:

- /dev/nvme0n1p2 hoặc /dev/sda2: đường dẫn thiết bị theo tên kernel.
- UUID=...: định danh filesystem.
- PARTUUID=...: định danh phân vùng.
- LABEL=...: nhãn filesystem.

UUID thường ổn định hơn tên thiết bị dạng /dev/sdX, vì thứ tự dò thiết bị có thể thay đổi. Tuy nhiên, UUID có thể bị trùng nếu sao chép nguyên filesystem; khi đó cần kiểm tra định danh và chọn đúng thiết bị. PARTUUID xác định phân vùng, còn UUID thường xác định filesystem, nên hai giá trị không nhất thiết giống nhau.

Một số tham số khác có thể xuất hiện:

| Tham số | Ý nghĩa khái quát |
|---|---|
| rootfstype= | Gợi ý hoặc chỉ định loại hệ thống tệp |
| rootflags= | Tùy chọn mount root filesystem |
| rootwait | Chờ thiết bị root xuất hiện thay vì bỏ cuộc ngay |
| rootdelay= | Chờ một khoảng thời gian trước khi tìm root device |
| ro | Yêu cầu mount root ban đầu ở chế độ chỉ đọc |
| rw | Yêu cầu mount root ở chế độ đọc/ghi |

Cú pháp và hành vi chi tiết có thể phụ thuộc kernel, initramfs và công cụ tạo image. rootwait hữu ích với một số thiết bị xuất hiện muộn, nhưng nó không thể khắc phục driver bị thiếu hoặc tham số root sai.

Có thể xem command line của kernel đang chạy:

~~~sh
cat /proc/cmdline
~~~

## 8. Initramfs và initrd: môi trường người dùng sớm

Một số thiết bị lưu trữ cần driver module hoặc nhiều bước chuẩn bị trước khi kernel có thể gắn root filesystem thật. Để giải quyết vấn đề này, bootloader có thể nạp thêm một image ban đầu vào RAM cùng kernel.

**Initramfs** là một archive, thường theo định dạng cpio, được kernel giải nén vào root filesystem ban đầu trong bộ nhớ. Nó chứa các chương trình, thư viện, module và script cần thiết để tìm, chuẩn bị và mount root filesystem thật. Kernel chạy chương trình /init bên trong môi trường đó.

**Initrd** là cách tiếp cận cũ hơn, thường là một image thiết bị block trong RAM chứa một hệ thống tệp. Tài liệu và công cụ đôi khi dùng từ initrd theo nghĩa rộng để chỉ image khởi tạo ban đầu; cần phân biệt định dạng thực tế mà bootloader và kernel sử dụng.

### 8.1. Vì sao cần initramfs?

Giả sử root filesystem nằm trên logical volume được tạo từ một thiết bị mã hóa. Để mount root, hệ thống cần:

1. Driver cho bộ điều khiển lưu trữ.
2. Driver cho thiết bị block.
3. Công cụ mở khóa volume mã hóa.
4. Công cụ kích hoạt volume group LVM.
5. Driver hệ thống tệp.
6. Chương trình mount root filesystem.

Nếu mọi công cụ đều chỉ nằm trên root filesystem thật, hệ thống rơi vào vòng phụ thuộc: muốn đọc công cụ thì phải mount root, nhưng muốn mount root lại cần công cụ. Initramfs phá vòng phụ thuộc bằng cách cung cấp các thành phần tối thiểu trong RAM.

### 8.2. Các bước trong initramfs

Một quy trình phổ biến:

1. Kernel chuẩn bị rootfs ban đầu và giải nén initramfs.
2. Kernel chạy /init trong initramfs với PID 1 của môi trường khởi tạo sớm.
3. /init hoặc các script gọi module loader để nạp driver còn thiếu.
4. Userspace nhận sự kiện thiết bị, chờ thiết bị xuất hiện và tạo các liên kết thiết bị cần thiết.
5. Các lớp lưu trữ đặc biệt được kích hoạt, chẳng hạn RAID, LUKS hoặc LVM.
6. Initramfs tìm root device theo tham số đã nhận.
7. Hệ thống có thể kiểm tra filesystem theo chính sách của bản phân phối.
8. Root filesystem thật được mount tại một điểm tạm như /sysroot hoặc /root.
9. Tiến trình chuyển root sang filesystem thật và thực thi chương trình init của hệ thống.

Không phải mọi initramfs đều dùng đúng đường dẫn /sysroot hoặc cùng công cụ. Một số môi trường dùng dracut, initramfs-tools, systemd trong initrd hoặc script tự viết.

## 9. Rootfs ban đầu và root filesystem thật

Cần phân biệt hai khái niệm dễ nhầm:

- **Rootfs ban đầu:** filesystem đặc biệt kernel chuẩn bị để có một cây thư mục ban đầu. Initramfs được giải nén vào đây và /init có thể chạy từ môi trường này.
- **Root filesystem thật:** filesystem mà hệ điều hành sẽ dùng làm / trong hoạt động bình thường, thường nằm trên thiết bị lưu trữ bền vững hoặc nguồn root khác.

Khi initramfs hoàn tất công việc, hệ thống cần chuyển từ cây thư mục ban đầu sang root filesystem thật. Hai công cụ hoặc cơ chế thường được nhắc đến là pivot_root và switch_root.

### 9.1. pivot_root

pivot_root là system call thay đổi root mount của mount namespace: root filesystem mới được đặt làm /, còn root cũ được chuyển đến một vị trí khác để có thể tháo bỏ sau đó. Nó hoạt động trên các mount và chịu một số điều kiện về mount point, thư mục và namespace.

### 9.2. switch_root

switch_root là tiện ích userspace thường dùng trong initramfs để chuyển sang root filesystem mới và chạy init của hệ thống. Nó thường xử lý việc di chuyển các mount cần thiết như /proc, /sys, /dev và dọn rootfs ban đầu theo cách phù hợp với môi trường initramfs.

Hai khái niệm liên quan nhưng không phải từ đồng nghĩa ở mọi ngữ cảnh: pivot_root là system call; switch_root là tiện ích hoặc quy trình userspace sử dụng các thao tác chuyển root phù hợp. Cách thực hiện cụ thể phụ thuộc công cụ và môi trường khởi động.

Sau khi chuyển root, initramfs thường thực thi chương trình init thật. Từ thời điểm đó, hệ thống đi vào giai đoạn khởi tạo userspace bình thường.

## 10. Khởi chạy PID 1 và tiếp quản hệ thống

Sau khi root filesystem thật đã được gắn, kernel khởi chạy chương trình init đầu tiên trong userspace. Tiến trình này có PID 1 trong PID namespace ban đầu của hệ thống.

Các lựa chọn phổ biến gồm:

- systemd trên nhiều bản phân phối Linux hiện đại.
- SysV init trên các hệ thống cũ hoặc cấu hình tương thích.
- BusyBox init trên một số hệ thống nhúng.
- Chương trình init chuyên dụng trên appliance hoặc thiết bị nhúng.

PID 1 thường chịu trách nhiệm:

- Khởi chạy các dịch vụ và tiến trình nền.
- Thiết lập các filesystem hoặc mount bổ sung theo cấu hình.
- Quản lý thứ tự phụ thuộc giữa dịch vụ.
- Thu nhận và xử lý tiến trình con đã kết thúc.
- Phản ứng với tín hiệu dừng hoặc khởi động lại hệ thống.
- Đưa hệ thống đến trạng thái hoặc target mong muốn.

Nếu chương trình init không tồn tại, không thể thực thi hoặc thiếu thư viện cần thiết, kernel có thể không tiếp tục khởi động bình thường và phát thông báo lỗi. Vì vậy, root filesystem cần có một init hợp lệ tại đường dẫn mà kernel hoặc initramfs lựa chọn.

## 11. Ví dụ đường đi root filesystem qua LUKS và LVM

Xét một máy có ổ NVMe, phân vùng hệ thống được mã hóa bằng LUKS, bên trong có LVM và logical volume chứa filesystem ext4.

~~~mermaid
flowchart TD
    NVME["NVMe partition"]
    LUKS["LUKS encrypted mapping"]
    PV["LVM physical volume"]
    VG["Volume group"]
    LV["Logical volume"]
    EXT["ext4 root filesystem"]
    ROOT["Mount tại /"]

    NVME --> LUKS --> PV --> VG --> LV --> EXT --> ROOT
~~~

Initramfs cần thực hiện các công việc tương ứng:

1. Nạp driver NVMe nếu chưa có trong kernel.
2. Nhận diện phân vùng chứa LUKS.
3. Yêu cầu khóa hoặc passphrase theo chính sách bảo mật.
4. Mở mapping mã hóa để xuất hiện block device đã giải mã.
5. Quét và kích hoạt volume group.
6. Xác định logical volume được chỉ định làm root.
7. Mount filesystem ext4 vào điểm tạm.
8. Chuyển root và khởi chạy init.

Nếu thiếu công cụ cryptsetup, module device mapper, hỗ trợ LVM hoặc driver filesystem trong initramfs, quá trình có thể dừng trước khi vào userspace chính. Ví dụ này cho thấy root= có thể tham chiếu một lớp thiết bị logic, và initramfs chịu trách nhiệm làm cho lớp đó xuất hiện trước khi mount.

## 12. Chẩn đoán lỗi khi kernel không mount được root

Một số lỗi thường gặp và hướng kiểm tra:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| VFS: Unable to mount root fs | root= sai, filesystem không hỗ trợ hoặc thiết bị chưa sẵn sàng | Kiểm tra command line, driver, UUID, rootfstype |
| unknown-block(0,0) | Kernel chưa xác định được root device | Kiểm tra driver controller, module trong initramfs và root= |
| Không thấy /dev/disk/by-uuid/... | Thiết bị chưa được nhận diện hoặc userspace chưa tạo symlink | Kiểm tra /sys/block, /proc/partitions, udev và log |
| LUKS/LVM không xuất hiện | Initramfs thiếu công cụ hoặc không kích hoạt lớp lưu trữ | Kiểm tra module device mapper, cryptsetup, cấu hình initramfs |
| Filesystem báo lỗi | Metadata filesystem hỏng hoặc loại filesystem không khớp | Xem log; dùng công cụ kiểm tra phù hợp trong môi trường cứu hộ |
| Kernel báo không tìm thấy init | Root đã mount nhưng thiếu chương trình init hoặc đường dẫn sai | Kiểm tra nội dung root filesystem và tham số init |
| Boot dừng trong emergency shell | Script initramfs không tìm hoặc không mount được root | Đọc thông báo lỗi và kiểm tra thiết bị, module, mapping |

Các lệnh quan sát hữu ích trong một shell cứu hộ hoặc initramfs nếu công cụ có sẵn:

~~~sh
cat /proc/cmdline
cat /proc/partitions
ls /sys/block
ls -l /dev/disk/by-uuid
blkid
lsblk -f
dmesg
~~~

Không phải initramfs nào cũng có đầy đủ các lệnh trên. Trong môi trường tối giản, có thể chỉ có busybox và một tập lệnh hạn chế. Hãy dùng công cụ thực sự có trong môi trường và đọc log trước khi thay đổi thiết bị.

Một số bản phân phối cung cấp tùy chọn vào shell debug trong initramfs, ví dụ các tham số break hoặc rd.break. Tên và thời điểm dừng là đặc thù công cụ tạo initramfs; cần tham khảo tài liệu của bản phân phối đang sử dụng.

## 13. Một quy trình điều tra có thứ tự

Khi máy không tìm thấy root filesystem, có thể kiểm tra theo chuỗi phụ thuộc từ ngoài vào trong:

1. **Tham số boot:** xác nhận root=, rootfstype= và các tùy chọn liên quan có trỏ đúng thiết bị hoặc nguồn root.
2. **Bus và controller:** kiểm tra kernel có nhận diện bộ điều khiển SATA, NVMe, SCSI, USB hoặc bus cần thiết hay chưa.
3. **Driver:** xác nhận driver đã built-in hoặc module đã có và được nạp trong initramfs.
4. **Block device:** kiểm tra thiết bị và phân vùng có xuất hiện trong /sys/block, /proc/partitions hoặc công cụ liệt kê không.
5. **Định danh:** xác nhận UUID, PARTUUID hoặc label khớp với filesystem/phân vùng mong muốn.
6. **Lớp lưu trữ:** nếu dùng RAID, LUKS, LVM hoặc iSCSI, kiểm tra từng lớp đã được kích hoạt.
7. **Filesystem:** xác nhận kernel có driver filesystem và metadata có thể được đọc.
8. **Mount:** kiểm tra lỗi mount, tùy chọn mount và trạng thái filesystem.
9. **Init:** sau khi root mount thành công, xác nhận chương trình init tồn tại, có quyền thực thi và thư viện cần thiết.

Cách làm theo thứ tự giúp khoanh vùng đúng tầng. Nếu thiết bị block chưa xuất hiện thì việc kiểm tra cấu hình init của systemd thường chưa giải quyết được nguyên nhân.

## 14. Một số lưu ý về độ tin cậy và an toàn

Khởi động là chuỗi phụ thuộc dài. Một thay đổi nhỏ trong bootloader, kernel command line, initramfs hoặc cấu hình lưu trữ có thể khiến máy không vào được hệ thống bình thường.

- Giữ lại một kernel hoặc mục boot đã biết hoạt động nếu bootloader hỗ trợ.
- Bảo đảm có phương án khởi động từ môi trường cứu hộ hoặc phương tiện cài đặt.
- Sao lưu dữ liệu và cấu hình trước khi thay đổi phân vùng, mã hóa, RAID hoặc LVM.
- Sau khi cập nhật driver hoặc cấu hình root device, tạo lại initramfs theo công cụ của bản phân phối nếu cần.
- Kiểm tra cấu hình trong máy ảo hoặc môi trường thử nghiệm trước khi áp dụng cho máy quan trọng.
- Khi filesystem có lỗi, không chạy công cụ sửa chữa tùy tiện trên filesystem đang được mount ghi; dùng chế độ cứu hộ và làm theo hướng dẫn của filesystem cụ thể.
- Không công khai passphrase, khóa mã hóa hoặc nội dung nhạy cảm khi chia sẻ log khởi động.

Độ tin cậy không chỉ phụ thuộc vào việc boot thành công một lần. Cần có phương án phục hồi khi kernel, driver, initramfs hoặc root filesystem gặp lỗi.

## 15. Kết nối với nền tảng hệ thống

Quá trình khởi tạo kernel và mount root filesystem tập hợp nhiều chủ đề nền tảng:

- **CPU và ngắt:** kernel thiết lập cơ chế thực thi và phản hồi sự kiện phần cứng.
- **Bộ nhớ:** kernel quản lý RAM, page table, allocator và rootfs ban đầu trong bộ nhớ.
- **Tiến trình:** initramfs chạy chương trình /init; sau chuyển root, kernel khởi chạy PID 1 của hệ thống.
- **Driver và bus:** kernel dò thiết bị, ghép driver và đưa thiết bị vào subsystem phù hợp.
- **Hệ thống tệp:** VFS và driver filesystem biến block device thành cây thư mục có thể truy cập.
- **Lưu trữ:** RAID, mã hóa, LVM và thiết bị mạng có thể tạo thành chuỗi lớp trước root filesystem.
- **Userspace:** initramfs và init system minh họa cách kernel phối hợp với chương trình người dùng để hoàn tất khởi động.

Khi hiểu chuỗi này, người học có thể giải thích vì sao kernel đã chạy nhưng máy vẫn không boot xong: thiết bị root chưa xuất hiện, driver chưa sẵn sàng, filesystem không mount được hoặc init không thể thực thi.

## 16. Ghi nhớ

- Kernel cần khởi tạo CPU, bộ nhớ, scheduler và các subsystem trước khi chạy userspace bình thường.
- Kernel nhận diện thiết bị qua bus và thông tin nền tảng như ACPI hoặc Device Tree, sau đó ghép driver phù hợp.
- /sys phản ánh mô hình thiết bị; /dev cung cấp device node; udev thường xử lý sự kiện và quy tắc đặt tên ở userspace.
- root= trên kernel command line chỉ định nguồn root; UUID và PARTUUID thường ổn định hơn tên /dev/sdX.
- Initramfs cung cấp driver và công cụ sớm để tìm, mở khóa, kích hoạt và mount root filesystem thật.
- Rootfs ban đầu trong RAM khác với root filesystem thật được dùng làm / trong hoạt động bình thường.
- pivot_root là system call; switch_root là tiện ích hoặc quy trình userspace chuyển sang root filesystem thật.
- Sau khi chuyển root, kernel khởi chạy init làm PID 1 để tiếp quản việc khởi tạo hệ thống.
- Khi boot lỗi, kiểm tra tuần tự command line, bus, driver, block device, lớp lưu trữ, filesystem, mount và init.

