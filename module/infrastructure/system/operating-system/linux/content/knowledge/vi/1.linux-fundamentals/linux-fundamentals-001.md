# Kiến trúc Linux: nhân, không gian người dùng và các thành phần hệ điều hành

Một máy Ubuntu vẫn có thể nhận kết nối SSH khi giao diện đồ họa gặp lỗi. Một chương trình có thể báo `Permission denied` dù ổ đĩa hoạt động bình thường. Sau khi cài gói kernel mới, `uname -r` có thể vẫn hiển thị phiên bản cũ. Những hiện tượng này dễ hiểu hơn khi ta phân biệt **nhân Linux**, **không gian người dùng** và các thành phần mà bản phân phối ghép thành hệ điều hành hoàn chỉnh.

Bài học thuộc phần Tổng quan Linux, lấy một máy Ubuntu được cài đặt thông thường làm môi trường quan sát. Mục tiêu là xây dựng bản đồ kiến trúc để phục vụ cài đặt, quản trị và chẩn đoán trên cả máy trạm lẫn máy chủ. Các thao tác APT, Snap, Netplan và nâng cấp LTS được đặt đúng vị trí trong bản đồ đó; bài này chưa đi vào quy trình cấu hình từng công cụ.

## 1. Phân biệt Linux kernel, hệ điều hành và bản phân phối

Trong nghĩa kỹ thuật hẹp, **Linux là kernel**, thành phần trung tâm quản lý tài nguyên và cung cấp giao diện cho chương trình sử dụng tài nguyên đó. Trong giao tiếp hằng ngày, “Linux” cũng thường chỉ cả hệ điều hành dùng kernel Linux. Khi quản trị, cần nói rõ mình đang đề cập thành phần nào.

| Khái niệm | Nội dung | Ví dụ trên Ubuntu |
| --- | --- | --- |
| Kernel | Quản lý thực thi, bộ nhớ, thiết bị, hệ thống tệp, mạng và các cơ chế bảo vệ | Kernel đang chạy được nhận diện bằng `uname -r` |
| Không gian người dùng — user space | Chương trình và thư viện chạy bên ngoài kernel, bao gồm cả dịch vụ có quyền quản trị | Bash, thư viện C, `systemd`, SSH server, trình duyệt |
| Bản phân phối — distribution | Tích hợp kernel, công cụ, gói phần mềm, kho gói, cấu hình mặc định và cơ chế bảo trì | Ubuntu |
| Hệ điều hành đang hoạt động | Các thành phần phối hợp để cung cấp môi trường thực thi cho người dùng và ứng dụng | Máy Ubuntu đã khởi động, có lưu trữ, mạng, dịch vụ và phiên đăng nhập |

Một hệ thống Ubuntu dùng nhiều công cụ GNU cùng phần mềm từ các dự án khác. Các hệ thống cùng dùng kernel Linux vẫn có thể khác nhau về thư viện, hệ quản lý gói, hệ khởi tạo và giao diện. Vì thế, biết phiên bản kernel chưa đủ để xác định phiên bản bản phân phối hay toàn bộ môi trường phần mềm.

Ví dụ: cập nhật Bash là thay đổi một chương trình user space; cập nhật driver nằm trong kernel là thay đổi ở lớp kernel; nâng cấp Ubuntu LTS là thay đổi tập hợp lớn các thành phần và chính sách tích hợp của bản phân phối.

## 2. Bản đồ kiến trúc của một máy Linux

```mermaid
flowchart TB
    U[Người dùng hoặc hệ thống tự động]
    A[Ứng dụng: trình duyệt, CLI, máy chủ web]
    S[Shell và các dịch vụ hệ thống]
    L[Thư viện và môi trường thực thi]
    I[Giao diện kernel: system call và các API liên quan]
    K[Kernel Linux: lập lịch, bộ nhớ, VFS, mạng, bảo vệ]
    D[Driver và các phân hệ thiết bị]
    H[CPU, RAM, đĩa, card mạng và thiết bị khác]
    U --> A
    U --> S
    A --> L
    S --> L
    L --> I
    A --> I
    S --> I
    I --> K
    K --> D
    D --> H
```

Đây là sơ đồ trách nhiệm, không phải chuỗi bắt buộc cho mọi lệnh. Một ứng dụng có thể gọi giao diện kernel trực tiếp, dùng thư viện hoặc gửi yêu cầu tới dịch vụ khác. Các chương trình user space cũng trao đổi với nhau qua pipe, socket hay các cơ chế giao tiếp liên tiến trình.

### 2.1. Kernel làm gì?

- **Lập lịch CPU:** quyết định tác vụ nào được thực thi, trên CPU nào và vào thời điểm nào. Trên Linux, luồng là đơn vị có thể được lập lịch.
- **Quản lý bộ nhớ:** tổ chức không gian địa chỉ ảo, ánh xạ bộ nhớ, bảo vệ vùng nhớ và quản lý tài nguyên RAM. Bộ nhớ ảo không đồng nghĩa với swap; hệ thống vẫn dùng bộ nhớ ảo khi không bật swap.
- **Quản lý hệ thống tệp và I/O:** cung cấp các thao tác mở, đọc, ghi; dùng lớp hệ thống tệp ảo VFS để thống nhất nhiều loại hệ thống tệp và đối tượng I/O.
- **Quản lý thiết bị:** phối hợp driver, ngắt và các cơ chế I/O để giao tiếp với phần cứng.
- **Xử lý mạng:** triển khai các cơ chế như socket, IP, TCP, UDP, định tuyến và nhiều phần của việc lọc gói.
- **Thực thi cơ chế bảo vệ:** kiểm tra thông tin định danh, quyền truy cập, capabilities và các chính sách bảo mật được cấu hình.

Kernel không tự quyết định máy nên chạy ứng dụng kinh doanh nào hay người quản trị muốn cài gói nào. Những quyết định đó thường được biểu diễn bằng cấu hình, công cụ và dịch vụ user space. Tài liệu kernel mô tả các năng lực nền tảng như đa nhiệm, bộ nhớ ảo và mạng trong [phần giới thiệu Linux kernel](https://docs.kernel.org/admin-guide/README.html).

### 2.2. Kiến trúc nguyên khối có mô-đun

Linux thường được mô tả là **kernel nguyên khối có hỗ trợ mô-đun**: nhiều phân hệ cốt lõi và driver hoạt động trong không gian kernel; một số chức năng có thể được biên dịch tích hợp hoặc nạp dưới dạng mô-đun khi chạy.

Một mô-đun kernel không phải daemon. Nó chạy với đặc quyền của kernel, nên lỗi nghiêm trọng trong driver có thể ảnh hưởng toàn hệ thống. Ngược lại, lỗi của một ứng dụng thường chỉ làm hỏng tiến trình đó, dù ứng dụng vẫn có thể gây tác động rộng nếu tiêu thụ tài nguyên quá mức hoặc thay đổi dữ liệu quan trọng.

Không phải mọi khả năng của kernel đều xuất hiện trong `lsmod`: chức năng được biên dịch sẵn vào kernel không nằm trong danh sách mô-đun đang nạp. Cũng không nên suy luận rằng mọi loại driver đều bắt buộc nằm trong kernel; một số mô hình thiết bị có thành phần user space.

## 3. Không gian người dùng và ranh giới đặc quyền

### 3.1. User space khác kernel space ở đâu?

Hai khái niệm này liên quan đến vùng thực thi và quyền truy cập mà CPU, bộ nhớ và kernel phối hợp bảo vệ. Chương trình thông thường không được tùy ý sửa bộ nhớ kernel hay trực tiếp điều khiển thiết bị theo ý muốn. Nó yêu cầu kernel thực hiện thao tác qua giao diện được cung cấp.

Mỗi tiến trình thông thường có không gian địa chỉ ảo riêng. Kernel kiểm soát việc ánh xạ và chia sẻ bộ nhớ. Cơ chế này giúp một tiến trình không tự nhiên đọc hoặc ghi bộ nhớ của tiến trình khác, dù vẫn tồn tại các phương thức chia sẻ, gỡ lỗi và quản trị khi đáp ứng điều kiện quyền hạn.

**Tài khoản root không đồng nghĩa với kernel mode.** Một lệnh chạy bằng `sudo` vẫn là chương trình user space. Quyền của tiến trình giúp nhiều yêu cầu được kernel chấp nhận hơn; nó không biến chương trình đó thành một phần của kernel. Ngoài UID, quyền còn có thể chịu giới hạn từ capabilities, namespace, seccomp hoặc chính sách như AppArmor.

### 3.2. System call là cầu nối

System call là điểm vào có kiểm soát để chương trình yêu cầu kernel cung cấp dịch vụ. Ví dụ thường gặp:

| Nhu cầu | Ví dụ giao diện system call | Kernel cần xử lý |
| --- | --- | --- |
| Mở tệp | `openat` | Phân giải đường dẫn, kiểm tra quyền và tạo file descriptor |
| Đọc hoặc ghi | `read`, `write` | Làm việc với đối tượng I/O tương ứng và trả số byte hoặc lỗi |
| Tạo hoặc thay thế chương trình | Các giao diện thuộc họ `clone`, `execve` | Tạo tác vụ hoặc thay ảnh chương trình của tiến trình |
| Dùng mạng | `socket`, `connect` | Tạo đầu cuối giao tiếp, thực hiện kết nối và áp dụng các kiểm tra liên quan |
| Ánh xạ bộ nhớ | `mmap` | Thiết lập vùng ánh xạ trong không gian địa chỉ của tiến trình |

Tên hàm thư viện và tên system call không luôn trùng nhau. Một hàm thư viện có thể chỉ xử lý dữ liệu trong user space, gọi một system call, hoặc phối hợp nhiều system call. Chẳng hạn, không thể kết luận mỗi lần gọi hàm xuất văn bản có đệm đều dẫn đến đúng một lần ghi xuống đĩa. Khái niệm điểm vào kernel và vai trò của lớp bọc thư viện được trình bày trong [Linux manual: intro(2)](https://man7.org/linux/man-pages/man2/intro.2.html).

### 3.3. Theo dõi một lệnh đọc tệp

Xét lệnh trên terminal Ubuntu:

```bash
cat /etc/hostname
```

Một luồng xử lý khái quát là:

1. Shell phân tích dòng lệnh và tìm chương trình `cat` theo quy tắc tìm lệnh.
2. Shell khởi chạy chương trình; các cơ chế tạo tiến trình và nạp ảnh chương trình có thể tham gia.
3. `cat` yêu cầu mở tệp và đọc nội dung qua giao diện kernel, thường thông qua thư viện.
4. Kernel kiểm tra đường dẫn và quyền, rồi phối hợp hệ thống tệp để cung cấp dữ liệu. Dữ liệu có thể đã ở bộ nhớ đệm, nên không phải mỗi lần đọc đều truy cập thiết bị vật lý.
5. `cat` ghi dữ liệu ra standard output. Trong phiên terminal thông thường, đầu ra được chuyển qua cơ chế terminal để trình giả lập terminal hiển thị.
6. Chương trình kết thúc và trả mã thoát; shell tiếp tục chờ lệnh.

Nếu thêm `> ten-tep`, shell chuẩn bị chuyển hướng đầu ra trước khi chương trình chạy. Khi đó đích ghi thay đổi, trong khi `cat` vẫn làm việc với standard output. Ví dụ này cho thấy shell, chương trình, kernel, hệ thống tệp và terminal giữ những trách nhiệm khác nhau.

## 4. Những thành phần quan trọng trong user space

### 4.1. Thư viện và môi trường thực thi

Thư viện cung cấp các hàm dùng lại cho chương trình, chẳng hạn xử lý chuỗi, cấp phát bộ nhớ trong tiến trình và lớp bọc giao diện hệ điều hành. Trên Ubuntu, nhiều chương trình dùng GNU C Library — glibc. Các môi trường như Python hoặc Java bổ sung lớp thực thi cho ứng dụng, nhưng cuối cùng vẫn cần dịch vụ từ kernel để làm việc với tệp, mạng và tài nguyên hệ thống.

Không phải mọi chương trình đều dùng liên kết động hoặc cùng một thư viện. Vì vậy, lỗi thiếu thư viện là vấn đề ở môi trường user space; nó không tự chứng minh kernel đã hỏng.

### 4.2. Shell, terminal và công cụ dòng lệnh

- **Shell** diễn giải lệnh, quản lý biến, chuyển hướng, pipeline và việc khởi chạy chương trình. Bash là một shell phổ biến trên Ubuntu.
- **Terminal** cung cấp kênh nhập và xuất cho phiên tương tác; ứng dụng terminal đồ họa và shell là hai chương trình khác nhau.
- **Tiện ích dòng lệnh** như `cat`, `ps` và `ip` thực hiện các công việc cụ thể. Một số lệnh, như `cd` trong phiên shell thông thường, phải là lệnh nội tại của shell để thay đổi trạng thái của chính shell đó.

Đóng cửa sổ terminal, thoát shell và tắt hệ điều hành là ba hành động khác nhau. Tương tự, mở một terminal khác không tạo một kernel mới.

### 4.3. Hệ khởi tạo và quản lý dịch vụ

Trên một máy Ubuntu thông thường dùng `systemd`, tiến trình quản lý hệ thống chạy với PID 1. Nó tổ chức quá trình khởi tạo và quản lý dịch vụ theo các unit cùng quan hệ phụ thuộc. `systemctl` là công cụ giao tiếp với bộ quản lý đó; nó không phải kernel. Một máy có thể còn có các phiên `systemd` quản lý dịch vụ cho từng người dùng, khác với phiên hệ thống PID 1. Xem [tài liệu systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.html).

Daemon là chương trình cung cấp dịch vụ, thường chạy nền, chẳng hạn dịch vụ SSH. Một daemon chạy dưới sự quản lý của systemd không nhất thiết phải tự tách nền; nó có thể chạy ở foreground và vẫn được quản lý như một dịch vụ.

### 4.4. Giao diện đồ họa

Máy trạm có thể có display manager, compositor hoặc display server, desktop environment và ứng dụng đồ họa. Các thành phần này phối hợp với driver và giao diện đồ họa do kernel cung cấp.

Kernel không phải GNOME. Máy chủ có thể chạy kernel, mạng và dịch vụ mà không cài desktop. Lỗi phiên đồ họa vì thế không đủ để kết luận toàn hệ điều hành đã ngừng hoạt động.

### 4.5. Công cụ quản trị trong phạm vi module

| Thành phần | Vị trí kiến trúc | Điều cần phân biệt |
| --- | --- | --- |
| APT và `dpkg` | Công cụ user space quản lý gói Debian trên Ubuntu | Có thể cài gói kernel; bản thân APT không phải kernel |
| Snap và dịch vụ `snapd` | Cơ chế phân phối, cài đặt và quản lý ứng dụng trong user space | Việc cô lập ứng dụng có thể dùng các cơ chế do kernel cung cấp |
| Netplan | Lớp cấu hình mạng khai báo trong user space | Cấu hình được chuyển cho backend thích hợp; kernel thực hiện nhiều cơ chế mạng bên dưới |
| NetworkManager hoặc systemd-networkd | Dịch vụ user space quản lý cấu hình mạng | Dịch vụ cấu hình địa chỉ và tuyến; không thay thế phân hệ mạng của kernel |
| Nâng cấp Ubuntu LTS | Quy trình thay đổi bản phân phối và tập gói liên quan | Khác với việc chỉ thay một gói ứng dụng hoặc chỉ cập nhật kernel |

Cách phân lớp này giúp chọn đúng nơi kiểm tra. Khi máy không có địa chỉ IP, cần phân biệt thiết bị và driver, cấu hình mạng, dịch vụ quản lý mạng và trạng thái kết nối; không nên quy toàn bộ vấn đề cho một tệp Netplan.

## 5. Từ bật nguồn đến đăng nhập

Một chuỗi khởi động thường gặp trên Ubuntu có thể giản lược như sau:

```text
Firmware BIOS/UEFI
        ↓
Bootloader, thường là GRUB trong nhiều cách cài Ubuntu
        ↓
Kernel và initramfs
        ↓
Tìm và gắn hệ thống tệp gốc thực
        ↓
Bộ quản lý hệ thống của bản cài đặt, thường là systemd
        ↓
Các dịch vụ và phiên đăng nhập dòng lệnh hoặc đồ họa
```

- Firmware chuẩn bị môi trường ban đầu và chuyển điều khiển cho thành phần khởi động tiếp theo.
- Bootloader chọn và nạp kernel, thường cùng ảnh initramfs và tham số khởi động.
- Kernel khởi tạo các cơ chế cốt lõi. Môi trường user space ban đầu trong initramfs hỗ trợ tìm và chuẩn bị hệ thống tệp gốc, ví dụ khi cần driver lưu trữ, LVM hoặc mở khóa ổ mã hóa.
- Sau khi chuyển sang hệ thống tệp gốc thực, bộ quản lý hệ thống tổ chức việc khởi chạy dịch vụ và cung cấp môi trường đăng nhập.

Đây là mô hình phổ biến, không phải điều kiện bắt buộc cho mọi thiết bị Linux. Có cách khởi động không cần bootloader riêng, và không phải mọi hệ thống đều dùng initramfs hoặc systemd. Trong initramfs cũng có thể tồn tại một bộ quản lý khởi tạo; không nên hiểu rằng PID 1 chỉ xuất hiện sau mọi hoạt động ở giai đoạn đầu. [Tài liệu bootup của systemd](https://www.freedesktop.org/software/systemd/man/latest/bootup.html) mô tả các chặng và những biến thể này.

Các dịch vụ không nhất thiết khởi động lần lượt theo một danh sách duy nhất. Những công việc độc lập có thể chạy song song; quan hệ phụ thuộc và thứ tự cấu hình quyết định các ràng buộc cần giữ.

## 6. Hệ thống tệp như một giao diện quan sát

Cây thư mục Linux kết hợp dữ liệu trên thiết bị lưu trữ với các hệ thống tệp ảo. Một đường dẫn trông giống tệp văn bản chưa chắc tương ứng một tệp được lưu bền trên đĩa.

| Vị trí | Vai trò khái quát | Cách hiểu khi chẩn đoán |
| --- | --- | --- |
| `/etc` | Phần lớn cấu hình hệ thống của bản cài đặt | Tệp cấu hình là đầu vào; sửa tệp chưa chắc dịch vụ đã áp dụng |
| `/usr` | Nhiều chương trình, thư viện và dữ liệu dùng chung | Không phải thư mục chứa dữ liệu cá nhân của từng người dùng |
| `/var` | Dữ liệu biến đổi như log, trạng thái và dữ liệu dịch vụ | Cần phân biệt dữ liệu ứng dụng với phần mềm thực thi |
| `/home` | Thư mục cá nhân của người dùng thông thường | Không bắt buộc nằm trên cùng phân vùng với `/` |
| `/dev` | Các nút thiết bị và đối tượng liên quan | Truy cập nút thiết bị đi qua cơ chế kernel; không coi là tệp văn bản tùy ý |
| `/proc` | Giao diện tới thông tin tiến trình và một số trạng thái, tham số kernel | Nội dung phần lớn được sinh từ trạng thái hiện tại |
| `/sys` | Giao diện phản ánh các đối tượng, thuộc tính và quan hệ trong kernel | Hữu ích để quan sát thiết bị và phân hệ |
| `/run` | Dữ liệu trạng thái phục vụ lúc hệ thống đang chạy | Trên Ubuntu thông thường, dữ liệu ở đây không được giữ qua lần khởi động lại |

Kernel mô tả `/proc` là giao diện tới cấu trúc dữ liệu nội bộ, còn sysfs xuất các đối tượng và thuộc tính kernel ra user space. Một số mục cho phép ghi để thay đổi trạng thái; việc nhìn thấy chúng không có nghĩa được phép sửa tùy ý. Xem [tài liệu procfs](https://docs.kernel.org/filesystems/proc.html) và [tài liệu sysfs](https://docs.kernel.org/filesystems/sysfs.html).

Trên nhiều bản Ubuntu, các đường dẫn truyền thống như `/bin` hoặc `/sbin` có thể là liên kết tới vị trí dưới `/usr`. Khi tìm chương trình thực, nên kiểm tra liên kết thay vì suy luận chỉ từ tên thư mục.

## 7. Thực hành quan sát trên Ubuntu

Thực hiện trong terminal **Bash** của máy Ubuntu được cài đặt đầy đủ hoặc máy ảo Ubuntu. Các lệnh chính dưới đây chỉ đọc trạng thái. Không cần cài thêm gói hoặc đổi cấu hình để hoàn thành bài.

Nếu dùng container hoặc WSL, hãy ghi rõ môi trường: container thường dùng chung kernel với máy chủ và có thể không chạy systemd; với WSL, kernel và mô hình khởi tạo còn phụ thuộc thế hệ, cấu hình của môi trường. Kết quả khác máy Ubuntu khởi động độc lập là dữ kiện cần giải thích.

### 7.1. Nhận diện bản phân phối và kernel

```bash
cat /etc/os-release
uname -r
uname -m
```

Ghi lại ba thông tin: tên và phiên bản bản phân phối, phiên bản kernel đang chạy, kiến trúc máy mà kernel báo cáo. Không dùng số phiên bản trong một dòng để thay thế thông tin của dòng khác.

Sau khi cài gói kernel mới, kernel đang chạy thường vẫn là kernel đã được nạp ở lần khởi động hiện tại. Trong quy trình cập nhật thông thường, máy cần khởi động vào kernel mới để sử dụng nó. Đây là lý do “gói đã cài” và “phiên bản đang chạy” có thể khác nhau; không suy luận ngay rằng cài đặt đã thất bại.

### 7.2. Nhận diện bộ quản lý hệ thống và shell

```bash
ps -p 1 -o pid,comm,args
ps -p $$ -o pid,ppid,user,comm
readlink -f /sbin/init
```

Trong Bash, `$$` được mở rộng thành PID của shell. Ở máy Ubuntu dùng systemd theo cách thông thường, tiến trình PID 1 là systemd. Đường dẫn liên kết của `/sbin/init` giúp quan sát chương trình khởi tạo được cấu hình, nhưng khi xác định tiến trình đang hoạt động cần đọc cả kết quả `ps`.

Nếu PID 1 là chương trình khác trong container, hãy mô tả điều đang quan sát; không kết luận rằng mọi hệ thống Linux bắt buộc phải chạy systemd.

### 7.3. Quan sát tiến trình và bộ nhớ qua procfs

```bash
head -n 12 /proc/$$/status
head -n 8 /proc/meminfo
cat /proc/sys/kernel/ostype
```

Đường dẫn đầu tiên dùng PID của shell do Bash thay vào trước khi chạy `head`, nên nó mô tả shell. PID và số liệu bộ nhớ sẽ khác giữa các lần chạy. Không cần khớp một bộ số cụ thể; yêu cầu là giải thích nguồn dữ liệu và ý nghĩa kiến trúc của nó.

Đọc `MemFree` thấp cũng chưa đủ để kết luận hết bộ nhớ. Kernel dùng RAM cho bộ nhớ đệm và cung cấp thêm các trường như `MemAvailable` để hỗ trợ đánh giá. Bài này chỉ nhận diện nơi lấy thông tin, chưa thay thế quy trình phân tích áp lực bộ nhớ.

### 7.4. Quan sát mô-đun, mount và dịch vụ

```bash
lsmod
findmnt -t proc,sysfs,devtmpfs,tmpfs
systemctl --failed --no-pager
```

Với `lsmod`, quan sát tên mô-đun và quan hệ sử dụng nếu có; không cần nhận diện mọi driver. Với `findmnt`, phân biệt các hệ thống tệp ảo với một phân vùng lưu trữ thông thường. Với `systemctl`, kiểm tra xem hệ thống có unit thất bại hay không. Danh sách rỗng là một kết quả hợp lệ.

Nếu `lsmod` chưa được cài trong một môi trường tối giản, ghi nhận giới hạn đó thay vì cài gói chỉ để hoàn thành bài. Nếu `systemctl` báo không kết nối được bộ quản lý hệ thống, kiểm tra lại PID 1 và môi trường thực thi. Đó không tự động là lỗi kernel.

### 7.5. Quan sát system call nếu đã có strace

Phần này tùy chọn. Chỉ thực hiện khi `strace` có sẵn và môi trường cho phép theo dõi tiến trình:

```bash
strace -e trace=openat,read,write,close cat /etc/hostname
```

Hãy tìm thao tác mở `/etc/hostname`, đọc dữ liệu, ghi ra file descriptor `1` và đóng các descriptor tương ứng. File descriptor `1` là standard output. Ngoài tệp đích, có thể thấy các lần mở thư viện hoặc dữ liệu khác phục vụ khởi chạy chương trình.

`strace` thường ghi kết quả theo dõi ra standard error, còn `cat` ghi nội dung tệp ra standard output. Hai luồng có thể cùng xuất hiện trong terminal. Mục tiêu là nhận ra ranh giới ứng dụng–kernel, không học thuộc toàn bộ thứ tự system call của một lần chạy.

Nếu bị từ chối quyền theo dõi, ghi nhận chính sách môi trường và tiếp tục phần còn lại; không đổi chính sách bảo mật cho bài quan sát này.

## 8. Dùng kiến trúc để khoanh vùng sự cố

| Hiện tượng | Lớp cần xem xét trước | Bằng chứng cần tìm |
| --- | --- | --- |
| Trình duyệt đóng đột ngột nhưng shell vẫn dùng được | Ứng dụng, thư viện, tài nguyên của tiến trình | Thông báo ứng dụng, mã thoát hoặc log liên quan |
| Không đăng nhập được giao diện đồ họa nhưng SSH hoạt động | Dịch vụ và phiên đồ họa | Trạng thái display manager, log phiên và lỗi đồ họa |
| Lệnh báo `Permission denied` | Quyền và chính sách truy cập | Người chạy lệnh, quyền đường dẫn, mount và chính sách bảo mật |
| Không thấy card mạng mong đợi | Thiết bị, driver và môi trường phần cứng/ảo hóa | Thiết bị có được nhận diện, driver có gắn với thiết bị, thông báo kernel |
| Có card mạng nhưng không có IP mong đợi | Cấu hình và dịch vụ quản lý mạng | Trạng thái interface, cấu hình Netplan và backend đang dùng |
| Không vào được hệ thống tệp gốc trong lúc boot | Tham số boot, initramfs, lưu trữ và hệ thống tệp | Thông báo lỗi chỉ rõ thiết bị, UUID, mã hóa hoặc driver |
| Dịch vụ web không khởi động nhưng máy vẫn đăng nhập được | Unit dịch vụ, cấu hình ứng dụng và phụ thuộc | Trạng thái unit và log lỗi của chính dịch vụ |

Bảng này đưa ra hướng kiểm tra ban đầu, không khẳng định nguyên nhân. Ví dụ một tiến trình bị kết thúc có thể do lỗi chương trình, quản trị viên gửi signal hoặc cơ chế xử lý thiếu bộ nhớ; cần bằng chứng để phân biệt.

Trên máy dùng systemd, có thể đọc một phần log lỗi của lần khởi động hiện tại bằng:

```bash
journalctl -b -p err --no-pager -n 20
```

Khả năng xem toàn bộ log tùy quyền của tài khoản và cấu hình lưu log. Không thấy dòng lỗi trong phạm vi lệnh này không chứng minh hệ thống hoàn toàn không có lỗi; lệnh chỉ lọc một số mức nghiêm trọng và tối đa 20 bản ghi.

Một quy trình suy luận phù hợp là: xác định hành vi hỏng, kiểm tra thành phần phụ trách hành vi đó, thu thập trạng thái và log, rồi mới quyết định thay đổi. Không cần khởi động lại hoặc nâng cấp kernel chỉ vì một ứng dụng thất bại.

## 9. Tự kiểm tra và tự đối chiếu

### Câu hỏi

1. Máy Ubuntu đã cài gói kernel mới nhưng `uname -r` không đổi. Hai thông tin này có nhất thiết mâu thuẫn không? Cần phân biệt những trạng thái nào?
2. Một quản trị viên chạy `sudo cat /etc/hostname`. Tiến trình `cat` nằm trong không gian nào? Điều gì thay đổi khi dùng quyền quản trị?
3. Nếu GNOME gặp lỗi nhưng SSH vẫn hoạt động, điều đó cho thấy gì về quan hệ giữa desktop và kernel?
4. Tại sao không dùng danh sách `lsmod` làm danh sách đầy đủ mọi khả năng hoặc driver của kernel?
5. Một tệp trong `/proc` đọc được như văn bản có nhất thiết là dữ liệu lưu bền trên đĩa không?
6. Khi Netplan chứa đúng cấu hình mong muốn nhưng máy chưa có IP, vì sao vẫn cần kiểm tra dịch vụ backend và trạng thái kernel?

### Gợi ý đối chiếu

1. Không nhất thiết mâu thuẫn. Gói được cài trên hệ thống tệp và kernel đang thực thi là hai trạng thái khác nhau. Cần biết kernel nào đã cài, kernel nào được chọn khi boot và kernel nào đang chạy.
2. `cat` vẫn là chương trình user space. Thông tin định danh và quyền hạn của tiến trình ảnh hưởng việc kernel chấp nhận yêu cầu; chúng không chuyển chương trình thành mã kernel.
3. Desktop là tập thành phần user space. Kênh SSH còn hoạt động là bằng chứng một phần mạng, kernel và dịch vụ vẫn làm việc; nó không chứng minh mọi thành phần khác đều tốt.
4. `lsmod` liệt kê các mô-đun đang nạp, không bao gồm mọi chức năng được biên dịch sẵn và không đại diện cho mọi mô hình driver.
5. Không. Nhiều mục trong `/proc` là giao diện được kernel tạo từ trạng thái hiện tại. Cần phân biệt đường dẫn trong cây thư mục với cách dữ liệu được lưu hoặc sinh ra.
6. Tệp cấu hình chỉ là một phần chuỗi. Cần xác nhận cấu hình được áp dụng, đúng backend đang quản lý interface, thiết bị hoạt động và trạng thái địa chỉ thực tế khớp mong muốn.

Khi giải thích một thao tác quản trị, hãy chỉ rõ chương trình user space nào nhận yêu cầu, kernel cung cấp cơ chế nào và bằng chứng nằm ở đâu. Khả năng đi theo ba điểm đó là nền tảng để cài gói, quản lý kernel, cấu hình mạng và nâng cấp Ubuntu có kiểm soát.