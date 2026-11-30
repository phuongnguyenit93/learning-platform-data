# Bộ nạp khởi động, nạp nhân và hệ thống tệp ban đầu

Khi nhấn nút nguồn, máy tính chưa thể lập tức chạy trình duyệt hay máy chủ ứng dụng. CPU cần được khởi tạo, firmware phải tìm một thiết bị có thể khởi động, một chương trình khởi động phải nạp nhân hệ điều hành, rồi nhân phải thiết lập bộ nhớ, thiết bị và hệ thống tệp để khởi chạy tiến trình đầu tiên trong không gian người dùng.

Chuỗi công việc này gọi là **quá trình khởi động (boot process)**. Trong hệ Linux, một luồng phổ biến là firmware → bootloader → kernel và initramfs → hệ thống tệp gốc (root filesystem) → chương trình init. Mỗi giai đoạn chuẩn bị điều kiện cho giai đoạn kế tiếp. Nếu một mắt xích thiếu tệp, sai cấu hình hoặc không truy cập được thiết bị lưu trữ, hệ thống có thể dừng ở màn hình firmware, menu bootloader, thông báo kernel panic hoặc shell cứu hộ.

Bài học tập trung vào vai trò của **bộ nạp khởi động (bootloader)**, cách **nạp nhân (kernel loading)** và lý do hệ điều hành cần một **hệ thống tệp ban đầu (initial filesystem)** như initramfs. Các ví dụ lệnh chủ yếu dành cho Linux; BIOS/UEFI và một số khác biệt giữa nền tảng được giải thích để hình thành mô hình tổng quát.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả các giai đoạn chính từ firmware đến tiến trình người dùng đầu tiên.
2. Phân biệt vai trò của BIOS truyền thống, UEFI, boot manager và bootloader.
3. Giải thích cách bootloader tìm và nạp kernel, initramfs cùng tham số khởi động.
4. Mô tả vì sao kernel cần initramfs trước khi mount root filesystem thật.
5. Phân biệt initramfs, root filesystem và chương trình init/PID 1.
6. Giải thích vai trò của Secure Boot và chuỗi tin cậy khi khởi động.
7. Đọc một số thông tin khởi động trong Linux và khoanh vùng lỗi theo giai đoạn.

## 1. Bản đồ tổng thể của quá trình khởi động

Một máy tính hiện đại trải qua nhiều lớp phần mềm và phần cứng trước khi ứng dụng có thể chạy. Sơ đồ sau thể hiện luồng Linux thường gặp trên máy dùng UEFI:

~~~mermaid
flowchart TD
    A["Bật nguồn / Reset CPU"] --> B["Firmware UEFI khởi tạo phần cứng"]
    B --> C["Chọn mục khởi động từ Boot Manager"]
    C --> D["Nạp bootloader EFI"]
    D --> E["Đọc cấu hình và chọn kernel"]
    E --> F["Nạp kernel + initramfs + command line"]
    F --> G["Kernel khởi tạo CPU, bộ nhớ, driver"]
    G --> H["Chạy initramfs trong RAM"]
    H --> I["Tìm và mount root filesystem thật"]
    I --> J["Chuyển sang root thật"]
    J --> K["Khởi chạy init / PID 1"]
    K --> L["Dịch vụ hệ thống và đăng nhập"]
    L --> M["Ứng dụng người dùng"]
~~~

Các thuật ngữ trong sơ đồ có ý nghĩa riêng:

- **Firmware:** phần mềm mức thấp nằm trong bo mạch chủ hoặc thiết bị, chạy trước hệ điều hành.
- **Boot manager:** thành phần chọn mục hoặc thiết bị khởi động.
- **Bootloader:** chương trình nạp kernel và dữ liệu cần thiết để kernel bắt đầu chạy.
- **Kernel:** nhân hệ điều hành quản lý CPU, bộ nhớ, thiết bị, tiến trình, hệ thống tệp và mạng.
- **Initramfs:** hệ thống tệp ban đầu thường được nạp vào RAM, cung cấp công cụ và driver cần thiết để tìm root filesystem thật.
- **Root filesystem:** hệ thống tệp gốc của hệ điều hành đang chạy, thường được mount tại /.
- **Init/PID 1:** chương trình người dùng đầu tiên được kernel khởi chạy sau khi chuẩn bị root filesystem.

Đây là mô hình phổ biến, đặc biệt với Linux. Một số hệ thống nhúng, thiết bị di động, hypervisor hoặc hệ điều hành khác có chuỗi khởi động khác. Ngay cả trong Linux, initramfs có thể được tích hợp vào kernel, không dùng ở một số cấu hình đơn giản, hoặc có các lớp boot trung gian bổ sung.

## 2. Firmware: bước đầu sau khi bật nguồn

### 2.1. Firmware làm gì?

Khi CPU được reset, nó bắt đầu thực thi tại một vị trí được kiến trúc nền tảng quy định. Firmware trên bo mạch chủ chịu trách nhiệm đưa hệ thống về trạng thái đủ ổn định để chuyển quyền điều khiển cho phần mềm khởi động.

Các công việc thường gặp:

- Khởi tạo CPU và chipset ở mức cần thiết.
- Kiểm tra hoặc khởi tạo RAM.
- Thiết lập một số bộ điều khiển và thiết bị cơ bản.
- Phát hiện thiết bị lưu trữ, card mạng hoặc thiết bị có khả năng khởi động.
- Áp dụng cấu hình từ NVRAM/CMOS hoặc bộ nhớ cấu hình tương ứng.
- Chọn mục khởi động theo thứ tự hoặc lựa chọn của người dùng.
- Chuyển quyền điều khiển sang chương trình khởi động.

Quá trình kiểm tra phần cứng ban đầu thường được gọi chung là POST (Power-On Self-Test), dù chi tiết và tên gọi khác nhau giữa firmware. POST không phải là toàn bộ quá trình khởi động; sau khi firmware hoàn thành phần việc của mình, hệ thống còn cần bootloader, kernel và các dịch vụ người dùng.

### 2.2. BIOS truyền thống và UEFI

**BIOS (Basic Input/Output System)** là kiểu firmware PC truyền thống. Trong luồng khởi động BIOS cổ điển, firmware đọc sector khởi động đầu tiên của thiết bị, thường là MBR, rồi thực thi đoạn mã khởi động ở đó. Do không gian mã ban đầu nhỏ, đoạn mã này thường chuyển tiếp đến bootloader ở vị trí khác.

**UEFI (Unified Extensible Firmware Interface)** là giao diện firmware hiện đại. UEFI có thể đọc phân vùng hệ thống EFI (EFI System Partition – ESP), thường định dạng FAT, rồi nạp một chương trình EFI có định dạng thực thi phù hợp. UEFI lưu các mục khởi động trong biến NVRAM và có thể cung cấp menu chọn hệ điều hành.

| Đặc điểm | BIOS truyền thống | UEFI |
| --- | --- | --- |
| Cách khởi động PC điển hình | Đọc mã ở vùng khởi động của thiết bị, thường qua MBR | Chạy ứng dụng EFI từ ESP hoặc thiết bị hỗ trợ |
| Cấu trúc phân vùng thường gặp | MBR, có giới hạn lịch sử về dung lượng/partition | Thường dùng GPT; UEFI cũng có thể hỗ trợ các bố cục khác theo nền tảng |
| Môi trường thực thi | Chế độ firmware đơn giản, quy ước legacy | Môi trường firmware có dịch vụ và ứng dụng EFI |
| Quản lý mục boot | Thường dựa vào thứ tự thiết bị và mã boot trên đĩa | Có biến NVRAM như BootOrder và Boot#### |
| Secure Boot | Không có cơ chế UEFI Secure Boot chuẩn theo cách này | Có thể xác minh chữ ký thành phần khởi động theo chính sách |

Không nên đồng nhất MBR với BIOS hoặc GPT với UEFI trong mọi trường hợp. MBR/GPT là kiểu bảng phân vùng; BIOS/UEFI là kiểu firmware và giao diện khởi động. Cấu hình tương thích và ngoại lệ phụ thuộc phần cứng, hệ điều hành và bootloader.

### 2.3. EFI System Partition (ESP)

Trên máy Linux khởi động UEFI phổ biến, ESP là một phân vùng đặc biệt chứa ứng dụng EFI và các tệp liên quan đến khởi động. ESP thường được mount trong Linux tại /boot/efi, dù đường dẫn mount có thể khác.

Ví dụ cấu trúc đơn giản:

~~~text
EFI System Partition
└── EFI/
    ├── BOOT/
    │   └── BOOTX64.EFI
    └── linux/
        └── grubx64.efi
~~~

Tên thư mục và tệp chỉ mang tính minh họa; bản cài đặt thực tế có thể dùng đường dẫn, tên nhà cung cấp hoặc boot manager khác. Một máy có thể có nhiều ứng dụng EFI, chẳng hạn Windows Boot Manager và GRUB, và firmware lựa chọn mục tương ứng.

UEFI không nhất thiết nạp trực tiếp kernel Linux. Thông thường firmware nạp một bootloader hoặc một EFI stub/UKI phù hợp; thành phần đó tiếp tục chuẩn bị kernel và dữ liệu khởi động.

## 3. Bootloader: cầu nối giữa firmware và kernel

### 3.1. Nhiệm vụ của bootloader

**Bootloader** là chương trình chạy trước kernel, chịu trách nhiệm đưa kernel và dữ liệu cần thiết vào bộ nhớ rồi chuyển quyền điều khiển. Một bootloader có thể thực hiện:

1. Đọc cấu hình và hiển thị menu chọn hệ điều hành/kernel.
2. Xác định vị trí kernel và initramfs trên thiết bị lưu trữ.
3. Nạp các tệp đó vào RAM theo quy ước nền tảng.
4. Truyền tham số khởi động, chẳng hạn root device, chế độ debug hoặc cấu hình console.
5. Thiết lập môi trường/định dạng dữ liệu mà kernel cần khi bắt đầu.
6. Chuyển quyền điều khiển cho kernel.

Một số bootloader phổ biến:

- **GRUB 2:** thường dùng trên nhiều bản phân phối Linux, hỗ trợ nhiều hệ điều hành và hệ thống tệp.
- **systemd-boot:** boot manager UEFI đơn giản, đọc các mục boot và kernel image theo quy ước của nó.
- **Windows Boot Manager:** quản lý mục khởi động Windows và chuyển sang bộ nạp hệ điều hành Windows.
- **U-Boot:** phổ biến trong nhiều thiết bị nhúng và hệ thống dùng SoC.

Không phải bootloader nào cũng có menu đồ họa hoặc hỗ trợ mọi hệ thống tệp. Chức năng và cấu hình phụ thuộc sản phẩm.

### 3.2. GRUB trong một luồng Linux điển hình

Với GRUB 2, luồng khái quát có thể là:

- Firmware nạp thành phần GRUB tương ứng với chế độ BIOS hoặc UEFI.
- GRUB đọc cấu hình, thường được tạo từ cấu hình hệ thống và các mục kernel đã cài.
- Người dùng chọn kernel hoặc GRUB dùng mục mặc định.
- GRUB nạp kernel image và initramfs tương ứng.
- GRUB truyền tham số kernel, sau đó chuyển điều khiển cho kernel.

Một mục cấu hình Linux minh họa có thể trông như sau:

~~~text
menuentry 'Linux example' {
    linux /vmlinuz root=UUID=xxxx-xxxx ro quiet
    initrd /initramfs.img
}
~~~

Đây là **mã cấu hình minh họa**, không phải cấu hình có thể sao chép nguyên trạng cho mọi máy. Đường dẫn kernel/initramfs, cú pháp và tham số phụ thuộc bản phân phối, filesystem, mã hóa đĩa, LVM/RAID và cách bootloader được cài.

### 3.3. Tham số dòng lệnh kernel

Bootloader thường truyền một chuỗi tham số (kernel command line) cho kernel. Các tham số này có thể ảnh hưởng đến thiết bị gốc, console, logging và hành vi khởi tạo.

Ví dụ:

| Tham số | Ý nghĩa thường gặp |
| --- | --- |
| root= | Chỉ định thiết bị hoặc filesystem gốc để mount |
| ro | Yêu cầu mount root ban đầu ở chế độ chỉ đọc trong nhiều cấu hình Linux |
| rw | Yêu cầu mount root ở chế độ đọc/ghi |
| quiet | Giảm một số thông báo khởi động hiển thị |
| loglevel= | Điều chỉnh mức thông báo kernel được hiển thị |
| console= | Chọn console đầu ra, hữu ích với máy chủ hoặc thiết bị nhúng |
| init= | Chỉ định chương trình init thay thế trong một số cấu hình |
| systemd.unit= | Chọn target/unit khởi động của systemd khi dùng systemd |

Tên và ý nghĩa tham số cần đối chiếu tài liệu kernel hoặc bản phân phối. Ví dụ, root=UUID=... thường giúp xác định filesystem theo UUID thay vì phụ thuộc tên thiết bị có thể thay đổi. Nhưng kernel chỉ có thể mount root nếu driver và các thành phần cần thiết để truy cập thiết bị đã sẵn sàng.

## 4. Kernel loading: nạp nhân hệ điều hành

### 4.1. Kernel image là gì?

Kernel image là tệp chứa mã nhân và dữ liệu cần thiết để khởi động kernel trên một kiến trúc/nền tảng cụ thể. Tên tệp tùy hệ thống, ví dụ trên Linux có thể thấy vmlinuz hoặc Image. Tệp có thể được nén và cần bootloader hoặc stub giải nén/chuẩn bị theo quy ước.

Bootloader đưa kernel image vào bộ nhớ tại vị trí phù hợp, chuẩn bị tham số và cấu trúc dữ liệu khởi động rồi chuyển quyền điều khiển. Kernel bắt đầu chạy trong môi trường ban đầu do nền tảng quy định; nó không lập tức có toàn bộ driver, thiết bị và filesystem hoạt động.

### 4.2. Các công việc khởi tạo của kernel

Sau khi nhận quyền điều khiển, kernel thực hiện nhiều bước phụ thuộc kiến trúc:

- Thiết lập các chế độ CPU, bảng trang và quản lý bộ nhớ ban đầu.
- Khởi tạo bộ lập lịch, cơ chế ngắt và các cấu trúc dữ liệu cốt lõi.
- Phát hiện hoặc tiếp nhận thông tin về CPU, RAM và phần cứng từ firmware/bootloader.
- Khởi tạo các driver được tích hợp sẵn hoặc nạp sau.
- Thiết lập các subsystem như thiết bị khối, bus, mạng và hệ thống tệp.
- Chuẩn bị môi trường để chạy initramfs hoặc tiến trình init đầu tiên.

Một số driver thiết yếu phải có sẵn trong kernel image để truy cập thiết bị chứa initramfs hoặc root filesystem. Một số driver khác có thể được nạp từ initramfs hoặc sau khi root filesystem thật được mount.

### 4.3. Kernel không đồng nghĩa với toàn bộ hệ điều hành

Kernel quản lý tài nguyên và cung cấp các giao diện hệ thống. Nhưng các chương trình như shell, system manager, dịch vụ mạng, giao diện đăng nhập và ứng dụng đều thuộc không gian người dùng.

Có thể hình dung:

~~~text
Không gian người dùng (user space)
  init / system manager
  dịch vụ hệ thống, shell, ứng dụng
                 ▲
                 │ system call / sự kiện
                 ▼
Kernel space
  scheduler, memory manager, VFS, drivers, network stack
                 ▲
                 │ điều khiển phần cứng
                 ▼
CPU, RAM, thiết bị lưu trữ, mạng, I/O
~~~

Kernel có thể chạy và quản lý phần cứng trước khi dịch vụ người dùng khởi động. Khi init bắt đầu, hệ thống mới tiếp tục dựng các dịch vụ và môi trường làm việc đầy đủ.

## 5. Hệ thống tệp ban đầu: initramfs và initrd

### 5.1. Vấn đề cần giải quyết

Giả sử root filesystem thật nằm trên một ổ NVMe có mã hóa LUKS, bên trong là LVM logical volume, rồi mới đến filesystem ext4. Để mount root thật, kernel có thể cần:

- Driver PCIe/NVMe để nhìn thấy thiết bị.
- Driver device mapper hoặc công cụ mở khóa LUKS.
- Công cụ kích hoạt volume group LVM.
- Driver filesystem để mount ext4.
- Cấu hình hoặc thông tin định danh đúng thiết bị root.

Nhưng các công cụ và module đó có thể nằm **bên trong chính root filesystem chưa mount được**. Đây là vấn đề phụ thuộc vòng tròn: cần root để lấy công cụ truy cập root.

**Initramfs** giải quyết vấn đề bằng cách cung cấp một môi trường user space tối thiểu trong RAM, chứa driver, công cụ và script cần thiết để tìm, chuẩn bị và mount root filesystem thật.

### 5.2. Initramfs là gì?

**Initramfs (initial RAM filesystem)** là một archive chứa hệ thống tệp ban đầu, thường được bootloader nạp vào RAM cùng kernel. Kernel giải nén hoặc thiết lập nội dung này như root filesystem ban đầu và chạy chương trình khởi tạo của nó (thường là /init trong môi trường initramfs).

Nội dung có thể gồm:

- Các module kernel cần thiết cho thiết bị lưu trữ và filesystem.
- Firmware cho thiết bị nếu cần.
- Chương trình và thư viện tối thiểu.
- Script hoặc cấu hình để dò thiết bị, mở khóa mã hóa, kích hoạt RAID/LVM.
- Công cụ tìm root filesystem, mount và chuyển sang root thật.

Initramfs thường được tạo theo cấu hình của bản phân phối, ví dụ từ initramfs-tools hoặc dracut. Nội dung chính xác phụ thuộc phần cứng và cấu hình máy.

### 5.3. Initramfs và initrd có giống nhau?

Hai tên gọi thường được nhắc cùng nhau nhưng có khác biệt kỹ thuật:

- **initrd (initial RAM disk):** cơ chế lịch sử sử dụng một ảnh thiết bị khối trong RAM; kernel thường cần driver filesystem và mount ảnh đó.
- **initramfs:** cơ chế hiện đại dùng archive cpio được kernel giải nén vào rootfs trong RAM, không cần mount một filesystem block riêng theo cách initrd cổ điển.

Trong hội thoại và tài liệu, người ta đôi khi gọi chung ảnh khởi động ban đầu là “initrd” dù thực tế là initramfs. Cần xem định dạng và cơ chế của bản phân phối khi xử lý lỗi.

### 5.4. Luồng hoạt động của initramfs

~~~mermaid
flowchart TD
    A["Kernel nhận initramfs"] --> B["Thiết lập rootfs ban đầu trong RAM"]
    B --> C["Chạy /init trong initramfs"]
    C --> D["Nạp module / firmware cần thiết"]
    D --> E["Phát hiện thiết bị lưu trữ"]
    E --> F["Mở khóa mã hóa / kích hoạt RAID, LVM nếu cần"]
    F --> G["Tìm root filesystem"]
    G --> H["Mount root filesystem thật"]
    H --> I["Chuyển root sang filesystem thật"]
    I --> J["Chạy init thật / PID 1"]
~~~

Không phải máy nào cũng cần đủ mọi bước. Máy đơn giản có thể chỉ cần nạp driver và mount root; máy dùng mã hóa, RAID, LVM hoặc root qua mạng cần thêm công cụ và cấu hình.

### 5.5. Chuyển từ initramfs sang root filesystem thật

Khi initramfs đã chuẩn bị được root filesystem, hệ thống cần chuyển từ root tạm trong RAM sang root thật. Trong Linux, môi trường initramfs có thể dùng các cơ chế như switch_root hoặc pivot_root tùy cách tổ chức user space.

Sau khi chuyển, chương trình init trên root filesystem thật được khởi chạy (hoặc tiến trình initramfs thực hiện exec sang init thật theo quy trình tương ứng). Root filesystem thật thường được mount tại / và trở thành nền tảng cho các dịch vụ còn lại.

Điểm quan trọng:

- Initramfs là môi trường khởi tạo sớm, thường có vòng đời ngắn.
- Root filesystem thật chứa chương trình, thư viện, cấu hình và dữ liệu của hệ điều hành.
- Init/PID 1 quản lý các dịch vụ và tiến trình hệ thống sau khi kernel sẵn sàng.

Không nên nhầm /init bên trong initramfs với /sbin/init hoặc systemd trên root filesystem thật. Chúng có thể là hai chương trình ở hai môi trường và hai giai đoạn khác nhau.

## 6. Root filesystem và tiến trình init/PID 1

### 6.1. Root filesystem là gì?

**Root filesystem** là hệ thống tệp gốc được gắn tại đường dẫn / trong không gian mount của hệ điều hành. Nó cung cấp cây thư mục nền tảng, chẳng hạn:

~~~text
/
├── bin/       chương trình thiết yếu (cách tổ chức tùy bản phân phối)
├── boot/      kernel, initramfs và dữ liệu boot
├── dev/       các nút thiết bị
├── etc/       cấu hình hệ thống
├── home/      thư mục người dùng
├── lib/       thư viện và module thiết yếu (có thể là symlink)
├── proc/      giao diện thông tin tiến trình/kernel
├── root/      thư mục home của root
├── run/       trạng thái runtime
├── sys/       giao diện thông tin thiết bị/kernel
├── tmp/       tệp tạm
├── usr/       chương trình, thư viện và dữ liệu dùng chung
└── var/       log, cache và dữ liệu thay đổi
~~~

Đây là cấu trúc thường gặp trên Linux; bản phân phối có thể hợp nhất /bin với /usr/bin, /lib với /usr/lib hoặc tổ chức khác. /proc và /sys thường là filesystem ảo do kernel cung cấp, không phải dữ liệu thông thường nằm trên ổ đĩa.

Root filesystem có thể nằm trên ổ SATA, NVMe, thiết bị USB, volume mã hóa, RAID, mạng hoặc một lớp lưu trữ ảo. Cách định danh root phải phù hợp với môi trường boot.

### 6.2. Init và PID 1

Sau khi root filesystem thật sẵn sàng, kernel khởi chạy chương trình init làm tiến trình đầu tiên trong user space. Trong Linux thông thường, tiến trình này có PID 1.

Init chịu trách nhiệm tổ chức việc khởi động các dịch vụ và tiến trình hệ thống. Nhiều bản phân phối hiện nay dùng **systemd** làm system manager; các hệ thống khác có thể dùng SysV init, OpenRC, runit hoặc giải pháp riêng.

Với systemd, tiến trình PID 1 đọc cấu hình unit và tổ chức các target/dịch vụ. Ví dụ các nhóm công việc có thể gồm:

- Mount filesystem còn lại.
- Khởi tạo thiết bị và dịch vụ nền.
- Thiết lập mạng.
- Khởi chạy logging, quản lý đăng nhập và các dịch vụ ứng dụng.
- Đưa hệ thống đến trạng thái multi-user hoặc giao diện đồ họa.

Kernel không trực tiếp khởi chạy từng ứng dụng desktop hoặc web server theo cách thủ công; init/system manager tổ chức các dịch vụ ở user space.

### 6.3. Mount các filesystem khác

Root filesystem có thể được mount trước ở chế độ chỉ đọc rồi chuyển sang đọc/ghi sau khi kiểm tra hoặc theo chính sách. Các filesystem khác như /home, /var, /boot, filesystem mạng hoặc thiết bị rời có thể được mount ở các bước tiếp theo.

Tệp /etc/fstab trên nhiều hệ Linux mô tả các filesystem cần mount và tùy chọn tương ứng. systemd có thể tạo mount unit từ cấu hình này. Một lỗi UUID, thiết bị không sẵn sàng hoặc filesystem hỏng có thể khiến quá trình khởi động chờ lâu hoặc chuyển sang chế độ cứu hộ, tùy cấu hình.

## 7. Secure Boot và chuỗi tin cậy khi khởi động

### 7.1. Vì sao cần Secure Boot?

Nếu kẻ tấn công thay bootloader hoặc kernel bằng mã độc, hệ điều hành có thể bị kiểm soát trước khi cơ chế bảo vệ ở user space hoạt động. **Secure Boot** trong UEFI giúp xác minh chữ ký của các thành phần EFI theo chính sách khóa tin cậy của firmware.

Một luồng khái quát có thể là:

1. Firmware chứa khóa/chứng thư tin cậy hoặc cơ sở dữ liệu chữ ký được cấu hình.
2. Firmware xác minh ứng dụng EFI được phép chạy, chẳng hạn boot manager hoặc bootloader đã ký.
3. Bootloader hoặc cơ chế xác minh tiếp theo kiểm tra kernel và thành phần tiếp theo theo chính sách.
4. Kernel được xác minh tiếp tục khởi động.

Chi tiết chuỗi tin cậy khác nhau giữa nền tảng, nhà cung cấp và cấu hình. Secure Boot không tự động bảo đảm mọi tệp trong root filesystem đều an toàn; nó chủ yếu bảo vệ đường khởi động theo các thành phần và chính sách được thiết lập.

### 7.2. Secure Boot không phải mã hóa ổ đĩa

Hai mục tiêu khác nhau:

- **Secure Boot:** kiểm tra tính hợp lệ/nguồn gốc của thành phần khởi động theo chữ ký và khóa tin cậy.
- **Full-disk encryption (FDE):** bảo vệ tính bí mật của dữ liệu lưu trữ khi thiết bị bị truy cập vật lý hoặc ổ bị tháo ra, bằng mã hóa và cơ chế quản lý khóa.

Một hệ thống có thể bật Secure Boot nhưng không mã hóa dữ liệu, hoặc mã hóa ổ nhưng không có Secure Boot. Chúng có thể phối hợp, ví dụ bootloader được xác minh rồi initramfs yêu cầu mở khóa volume root.

### 7.3. Kernel module và chính sách xác minh

Trên một số hệ thống Linux có Secure Boot, việc nạp kernel module ngoài có thể chịu chính sách chữ ký. Nếu module không được ký bằng khóa được kernel tin cậy, kernel có thể từ chối nạp hoặc chuyển sang chế độ hạn chế tùy cấu hình. Điều này có thể ảnh hưởng driver GPU, Wi-Fi hoặc module của nhà cung cấp.

Không nên tắt Secure Boot chỉ vì một thông báo lỗi mà chưa xác định nguyên nhân. Trước tiên cần kiểm tra module, chữ ký, khóa tin cậy, phiên bản kernel và hướng dẫn của bản phân phối.

## 8. Khác biệt khởi động giữa các hệ điều hành

Các khái niệm firmware, boot manager, kernel và root filesystem hữu ích rộng rãi, nhưng thứ tự và tên thành phần khác nhau.

| Nền tảng | Luồng khởi động khái quát |
| --- | --- |
| **Linux trên PC UEFI** | UEFI → ứng dụng EFI/bootloader (ví dụ GRUB) → kernel + initramfs → root filesystem → init/PID 1 |
| **Windows trên PC UEFI** | UEFI → Windows Boot Manager → Windows OS Loader (winload.efi) → kernel và thành phần hệ thống → tiến trình hệ thống/dịch vụ |
| **Linux trên thiết bị nhúng** | Boot ROM/firmware → bootloader (thường có thể là U-Boot) → kernel + device tree/initramfs tùy thiết kế → root filesystem → init |
| **Máy ảo** | Firmware ảo do hypervisor cung cấp → bootloader của guest → kernel guest → root filesystem guest → init guest |
| **Container thông thường** | Không khởi động kernel riêng; runtime tạo môi trường tiến trình cô lập dùng kernel của host |

Trong Windows, khái niệm root filesystem không được tổ chức theo cùng mô hình Unix/Linux. Windows dùng các volume và đường dẫn như C:\; chuỗi khởi động có các thành phần riêng. Vì vậy, khi nói “initramfs” hoặc “PID 1” cần đặt trong ngữ cảnh Linux/Unix phù hợp.

Container thường không có firmware, bootloader và kernel riêng bên trong container. Nó khởi chạy tiến trình trong môi trường cô lập (namespace, cgroup, filesystem root riêng) nhưng dùng kernel host. Đây là khác biệt quan trọng giữa container và máy ảo.

## 9. Chẩn đoán sự cố khởi động theo từng giai đoạn

Khi máy không khởi động, thông báo cuối cùng thường cho biết hệ thống đã đi được đến đâu. Cần xác định ranh giới lỗi trước khi thay đổi cấu hình.

| Triệu chứng | Giai đoạn có thể liên quan | Điều cần kiểm tra |
| --- | --- | --- |
| Không có màn hình/không POST | Nguồn, firmware, phần cứng | Nguồn, RAM, màn hình, mã beep/đèn chẩn đoán |
| Firmware không tìm thấy thiết bị boot | Firmware và cấu hình boot | Thứ tự boot, thiết bị lưu trữ, ESP, BootOrder, cáp/kết nối |
| Báo không tìm thấy bootloader hoặc quay lại firmware | ESP/MBR, boot entry, bootloader | Mục UEFI, tệp EFI, phân vùng boot, chế độ UEFI/legacy |
| GRUB hiện menu nhưng không tìm thấy kernel | Bootloader và tệp kernel | Đường dẫn kernel, filesystem /boot, cấu hình GRUB |
| Kernel bắt đầu chạy rồi báo không tìm thấy root | Driver/initramfs/root device | Tham số root=, UUID, driver lưu trữ, LUKS/LVM/RAID |
| Rơi vào initramfs shell | Môi trường initramfs | Thiết bị đã xuất hiện chưa, filesystem có lỗi không, root có đúng UUID không |
| Kernel panic sau khi mount root hoặc chạy init | Kernel/root filesystem/init | Tệp init, thư viện, cấu hình mount, phiên bản kernel |
| Máy vào rescue/emergency mode | Mount filesystem/dịch vụ khởi động | /etc/fstab, thiết bị vắng mặt, filesystem lỗi, unit phụ thuộc |

### 9.1. Một số lệnh quan sát trên Linux

Các lệnh dưới đây chủ yếu đọc trạng thái; quyền và công cụ có sẵn tùy hệ thống.

~~~sh
# Kiểm tra chế độ firmware và thông tin EFI (nếu hệ thống hỗ trợ)
test -d /sys/firmware/efi && echo "Booted in UEFI mode" || echo "Not booted in UEFI mode"

# Xem ổ đĩa, partition, filesystem và UUID
lsblk -f

# Xem tham số kernel nhận được
cat /proc/cmdline

# Xem các mount hiện tại
findmnt

# Xem log của lần boot hiện tại
journalctl -b

# Xem thông báo kernel trong lần boot hiện tại
dmesg
~~~

Một số lệnh có thể cần quyền root hoặc bị giới hạn bởi chính sách hệ thống. /proc/cmdline cho biết tham số đã truyền vào kernel; lsblk -f giúp đối chiếu thiết bị và UUID; findmnt cho biết filesystem nào đang được mount ở đâu. Các lệnh này giúp thu thập bằng chứng trước khi sửa bootloader hoặc cấu hình mount.

Nếu hệ thống vào initramfs shell, tên lệnh và công cụ có thể rất hạn chế. Một số initramfs cung cấp lệnh như blkid, ls, cat hoặc shell BusyBox; không nên giả định mọi tiện ích đều tồn tại.

### 9.2. Ví dụ: lỗi root UUID

Giả sử bootloader truyền:

~~~text
root=UUID=1111-2222
~~~

nhưng filesystem thật có UUID khác. Kernel/initramfs có thể không tìm được thiết bị root và báo timeout hoặc rơi vào shell cứu hộ.

Quy trình phân tích:

1. Xác định kernel command line bằng /proc/cmdline nếu đã vào được môi trường Linux.
2. Dùng lsblk -f hoặc blkid để xem UUID của các filesystem hiện có.
3. Đối chiếu UUID được cấu hình trong bootloader hoặc cấu hình tạo initramfs.
4. Kiểm tra driver thiết bị và các bước mở khóa/activate nếu root nằm trong LUKS, LVM hoặc RAID.
5. Chỉ cập nhật cấu hình sau khi xác định đúng phân vùng và có phương án phục hồi.

Không thay UUID theo phỏng đoán; một máy có nhiều filesystem hoặc volume có thể có tên và quan hệ phức tạp.

## 10. Tạo và cập nhật initramfs: nguyên tắc vận hành

Initramfs thường được tạo tự động khi cài hoặc cập nhật kernel. Công cụ phụ thuộc bản phân phối:

- Debian/Ubuntu thường dùng initramfs-tools với các lệnh như update-initramfs.
- Fedora/RHEL và một số bản phân phối khác thường dùng dracut.
- Một số hệ thống dùng UKI hoặc cơ chế đóng gói kernel/initramfs khác.

Ví dụ lệnh thường gặp trên một số hệ Debian/Ubuntu:

~~~sh
# Liệt kê kernel image và initramfs trong /boot
ls -lh /boot/vmlinuz* /boot/initrd.img*

# Xem các package kernel đã cài
dpkg -l 'linux-image*'
~~~

Các lệnh cập nhật initramfs hoặc GRUB có thể làm thay đổi trạng thái khởi động và cần dùng đúng bản phân phối, phiên bản kernel, phân vùng boot và quy trình quản trị. Bài này tập trung vào cách hiểu và chẩn đoán; không chạy lệnh sửa cấu hình trên máy đang hoạt động nếu chưa xác minh môi trường và có phương án phục hồi.

### Vì sao cập nhật kernel thường cần cập nhật initramfs?

Kernel mới có thể cần module hoặc cấu hình khởi tạo khác. Initramfs cũ có thể thiếu driver để nhìn thấy thiết bị root hoặc thiếu công cụ mở khóa volume. Vì thế, quy trình cài kernel thường tạo ảnh initramfs tương ứng, cập nhật mục boot và giữ một số kernel cũ để có thể quay lại khi bản mới gặp lỗi.

Một máy có thể có nhiều phiên bản kernel cùng lúc. Bootloader chọn kernel mặc định hoặc cho phép người dùng chọn phiên bản cũ trong menu. Đây là một cơ chế phục hồi hữu ích, nhưng không thay thế backup và quản lý cấu hình boot.

## 11. Tình huống vận dụng

### Tình huống A: Firmware thấy ổ SSD nhưng không vào được Linux

**Quan sát:** UEFI liệt kê SSD trong thiết lập firmware, nhưng khi khởi động lại báo không tìm thấy mục boot.

**Phân tích:** Firmware nhận diện phần cứng lưu trữ không đồng nghĩa nó tìm thấy một ứng dụng EFI hợp lệ. Có thể BootOrder/Boot#### sai, ESP thiếu tệp bootloader, entry bị mất hoặc máy đang ở chế độ UEFI/legacy khác với cách cài đặt.

**Cách tiếp cận:** xác minh chế độ boot, ESP, entry UEFI và tệp EFI trước khi cài lại hệ điều hành. Không vội kết luận SSD hỏng.

### Tình huống B: GRUB chạy được nhưng kernel không tìm thấy root

**Quan sát:** Menu GRUB xuất hiện, kernel bắt đầu khởi động rồi báo không tìm thấy root filesystem.

**Phân tích:** Firmware và bootloader đã thực hiện được phần lớn công việc. Vấn đề có thể nằm ở tham số root=, UUID, initramfs thiếu driver, thiết bị mã hóa chưa mở hoặc volume LVM/RAID chưa được kích hoạt.

**Cách tiếp cận:** kiểm tra kernel command line, nội dung initramfs và khả năng nhìn thấy thiết bị từ môi trường cứu hộ.

### Tình huống C: Root nằm trên mạng

**Quan sát:** Một máy không có ổ đĩa hệ điều hành cục bộ cần mount root qua mạng.

**Phân tích:** Kernel phải có driver mạng và initramfs phải thiết lập kết nối, địa chỉ, định tuyến và cơ chế tìm root từ xa trước khi mount root. Đây là lý do initramfs có thể chứa công cụ mạng và cấu hình đặc biệt.

**Cách tiếp cận:** xác minh driver NIC, liên kết mạng, DHCP hoặc cấu hình IP tĩnh, giao thức root từ xa và dịch vụ máy chủ. Lỗi mạng ở giai đoạn sớm có thể khiến kernel không tìm thấy root dù thiết bị lưu trữ cục bộ không có vấn đề.

### Tình huống D: Sau cập nhật kernel, máy chỉ khởi động được kernel cũ

**Quan sát:** Kernel mới xuất hiện trong menu nhưng không mount được root; kernel cũ vẫn chạy bình thường.

**Phân tích:** Kernel mới có thể không tương thích driver, thiếu module trong initramfs, sai cấu hình boot hoặc gặp lỗi regression. Nếu kernel cũ hoạt động, đây là bằng chứng hữu ích để khoanh vùng thay đổi.

**Cách tiếp cận:** khởi động kernel cũ để lấy log, kiểm tra initramfs và module của kernel mới, đối chiếu cấu hình boot và cập nhật theo quy trình của bản phân phối. Giữ lại kernel hoạt động cho đến khi đã xác minh bản mới.

## 12. Bài tập tự kiểm tra

### Bài 1: sắp xếp các giai đoạn

Sắp xếp các thành phần sau theo một luồng Linux UEFI phổ biến: init, firmware, kernel, bootloader, initramfs, root filesystem.

**Gợi ý:** Firmware → bootloader → kernel → initramfs → root filesystem thật → init/PID 1. Kernel và initramfs được bootloader nạp; initramfs giúp tìm và mount root thật.

### Bài 2: phân biệt UEFI và GRUB

UEFI có phải là bootloader Linux không? Vai trò của GRUB là gì?

**Gợi ý:** UEFI là firmware interface và có thể cung cấp boot manager để chọn ứng dụng EFI. GRUB là bootloader có thể được firmware nạp; GRUB đọc cấu hình, nạp kernel/initramfs và chuyển điều khiển cho kernel.

### Bài 3: vì sao cần initramfs?

Root filesystem nằm trên volume LUKS bên trong LVM. Vì sao kernel có thể cần initramfs trước khi mount root?

**Gợi ý:** Kernel cần driver và công cụ để phát hiện thiết bị, mở khóa LUKS, kích hoạt LVM rồi mount filesystem. Những thành phần này có thể chưa nằm trong kernel image hoặc chưa có sẵn trước khi root thật được mount.

### Bài 4: initramfs hay root filesystem?

Một lỗi xảy ra trong script /init của initramfs trước khi hệ thống mount root thật. Nên kiểm tra cấu hình nào?

**Gợi ý:** Kiểm tra nội dung initramfs, module, script khởi tạo, tham số root=, khả năng phát hiện thiết bị và các bước mở khóa/activate. Không bắt đầu bằng việc sửa dịch vụ systemd của root thật nếu init thật chưa chạy.

### Bài 5: Secure Boot và mã hóa

Bật Secure Boot có đồng nghĩa dữ liệu trong ổ SSD đã được mã hóa không?

**Gợi ý:** Không. Secure Boot xác minh thành phần khởi động theo chuỗi tin cậy; mã hóa ổ bảo vệ dữ liệu lưu trữ. Hai cơ chế có thể phối hợp nhưng có mục tiêu khác nhau.

### Bài 6: chẩn đoán theo thông báo cuối

Máy đã hiển thị menu GRUB, kernel bắt đầu chạy nhưng dừng ở thông báo chờ root device. Giai đoạn firmware có phải nghi phạm đầu tiên không?

**Gợi ý:** Không. Firmware đã chuyển được điều khiển đến bootloader và bootloader đã nạp kernel. Nên kiểm tra tham số root, initramfs, driver lưu trữ, UUID và cấu hình mã hóa/RAID/LVM.

## 13. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Boot process** | Chuỗi khởi tạo từ firmware đến hệ điều hành và dịch vụ người dùng |
| **Firmware** | Phần mềm mức thấp khởi tạo phần cứng và chọn thành phần khởi động |
| **BIOS** | Kiểu firmware PC truyền thống với luồng boot legacy |
| **UEFI** | Giao diện firmware hiện đại, hỗ trợ ứng dụng EFI và mục boot |
| **ESP** | EFI System Partition chứa ứng dụng EFI và tệp khởi động |
| **Boot manager** | Thành phần lựa chọn mục/thiết bị khởi động |
| **Bootloader** | Chương trình nạp kernel và dữ liệu cần thiết |
| **Kernel image** | Tệp chứa mã và dữ liệu nhân hệ điều hành |
| **Kernel command line** | Tham số boot được truyền cho kernel |
| **Initramfs** | Hệ thống tệp ban đầu trong RAM, hỗ trợ khởi tạo và mount root thật |
| **Initrd** | Cơ chế RAM disk lịch sử; tên gọi đôi khi được dùng chung trong thực tế |
| **Root filesystem** | Hệ thống tệp gốc được mount tại / |
| **init / PID 1** | Tiến trình người dùng đầu tiên, tổ chức dịch vụ hệ thống |
| **Secure Boot** | Cơ chế xác minh thành phần khởi động theo chính sách chữ ký |
| **COW** | Copy-on-write; chia sẻ trang đến khi có bên cần ghi |
| **switch_root / pivot_root** | Cơ chế chuyển root từ môi trường ban đầu sang filesystem thật |

Hãy hình dung quá trình khởi động như việc **chuyển giao trách nhiệm qua từng lớp**: firmware chuẩn bị phần cứng và chọn ứng dụng boot; bootloader tìm và nạp kernel; kernel khởi tạo nền tảng và chạy initramfs; initramfs chuẩn bị thiết bị rồi mount root thật; init/PID 1 tổ chức các dịch vụ người dùng. Khi chẩn đoán sự cố, xác định lớp cuối cùng hoạt động thành công thường giúp thu hẹp nguyên nhân nhanh hơn nhiều so với thay đổi nhiều cấu hình cùng lúc.
