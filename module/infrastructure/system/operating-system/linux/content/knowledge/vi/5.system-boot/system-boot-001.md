# Chuỗi khởi động từ firmware đến bootloader, kernel và systemd

Khi bật một máy Ubuntu, nhiều thành phần lần lượt nhận quyền điều khiển trước khi bạn thấy màn hình đăng nhập hoặc dịch vụ sẵn sàng. Một lỗi “máy không lên” có thể xảy ra trước khi nhân Linux chạy, trong lúc tìm root filesystem hoặc sau khi systemd đã bắt đầu khởi động dịch vụ. Hiểu chuỗi này giúp bạn thu thập đúng bằng chứng và tránh sửa nhầm lớp.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này mở đầu chương **Khởi động hệ thống**, kết nối kiến thức firmware, phân vùng, nhân và dịch vụ trước các bài quản lý kernel, cập nhật gói và nâng cấp LTS.

## 1. Mục tiêu và mô hình được sử dụng

Sau bài học, bạn có thể:

- Mô tả vai trò của firmware, bootloader, kernel, initramfs và systemd.
- Phân biệt đường boot UEFI với Legacy BIOS ở mức tổng quan.
- Giải thích vì sao kernel có thể chạy nhưng máy chưa vào được hệ thống hoàn chỉnh.
- Đọc những bằng chứng cơ bản của một lần boot Ubuntu.
- Khoanh vùng giai đoạn cần kiểm tra từ các triệu chứng thường gặp.

Bài dùng mô hình Ubuntu Desktop hoặc Server thông thường trên máy vật lý hoặc máy ảo, với GRUB và systemd. Những ảnh chuyên biệt có thể dùng đường khởi động khác. WSL và container không trải qua cùng một chuỗi firmware và bootloader độc lập như mô hình này.

## 2. Sơ đồ tổng quan: quyền điều khiển đi qua những lớp nào?

```text
Bật nguồn / khởi động lại máy
              |
     Firmware: UEFI hoặc BIOS
              |
  Chọn thiết bị và thành phần boot
              |
       Bootloader, thường GRUB
              |
   Nạp kernel + ảnh initramfs cần thiết
              |
 Kernel khởi tạo và chạy userspace sớm
              |
     Tìm, chuẩn bị root filesystem
              |
  Chuyển sang userspace của hệ thống
              |
       systemd làm system manager
              |
  Các unit, mount, dịch vụ, phiên đăng nhập
```

Đây là sơ đồ trách nhiệm, không phải danh sách mọi thao tác nội bộ. Một số nền tảng có thể để firmware nạp kernel theo đường khác; initramfs không bắt buộc cho mọi Linux tùy biến. Tuy nhiên, mô hình có initramfs rất quan trọng khi học cách Ubuntu thông thường tìm và chuẩn bị root filesystem. [Tổng quan quá trình boot Linux với systemd](https://man7.org/linux/man-pages/man7/bootup.7.html).

Từ lúc kernel bắt đầu hoạt động, firmware không còn là thành phần quản lý tiến trình và bộ nhớ của Linux. Khi systemd bắt đầu, kernel vẫn tiếp tục cung cấp nền tảng tài nguyên. Các lớp sau không thay thế mọi trách nhiệm của lớp trước.

## 3. Giai đoạn firmware: nhận diện phần cứng và chọn đường khởi động

Firmware chạy trước hệ điều hành. Nó thực hiện việc khởi tạo nền tảng cần thiết và chọn nguồn khởi động theo cấu hình hoặc lựa chọn của người dùng.

Ở máy thật, đây là firmware của máy. Ở máy ảo, guest được cung cấp firmware ảo, đĩa ảo và các thiết bị mà hypervisor cấu hình. Nếu máy ảo không có đĩa hoặc ISO phù hợp, không thể kỳ vọng sửa một dịch vụ Linux sẽ giải quyết lỗi ở giai đoạn đó.

### 3.1. Legacy BIOS

Trong đường boot Legacy của PC, firmware chuyển điều khiển tới mã khởi động ở vị trí tương ứng trên thiết bị được chọn; bootloader tiếp tục các giai đoạn cần thiết để tìm cấu hình và nạp hệ điều hành.

Không nên học mô hình này thành quy tắc “toàn bộ GRUB nằm trong MBR”. Bootloader có nhiều thành phần, và cách lưu phụ thuộc bố cục đĩa. Với GPT và GRUB Legacy, một BIOS boot partition có thể là thành phần cần thiết theo phương thức cài.

### 3.2. UEFI

Trong bố cục UEFI thông dụng, firmware có thể nạp chương trình EFI từ EFI System Partition, viết tắt ESP. Các mục boot và thứ tự ưu tiên giúp chỉ định chương trình nào được chạy.

ESP thường được Ubuntu gắn tại `/boot/efi` sau khi hệ điều hành hoạt động. Mount point là cách Linux trình bày hệ thống tệp đó; firmware không cần Linux đã mount thư mục này để bắt đầu boot.

Trên một máy đang chạy Linux thông thường, có thể khảo sát:

```bash
if [ -d /sys/firmware/efi ]; then
    printf '%s\n' 'Phiên hiện tại có giao diện firmware EFI'
else
    printf '%s\n' 'Không thấy giao diện EFI trong phiên hiện tại'
fi
```

Kết quả phản ánh ngữ cảnh hiện tại. Chạy lệnh trong một container hoặc WSL không phải phép kiểm tra firmware của một máy khác mà bạn định cài Ubuntu.

### 3.3. Secure Boot là một bước xác minh, không phải dịch vụ Linux

Trong đường UEFI Secure Boot Ubuntu thông dụng, firmware xác minh thành phần shim, shim tiếp tục xác minh những thành phần như GRUB theo cơ chế tin cậy, rồi chuỗi boot đi tới kernel phù hợp. Chi tiết phụ thuộc kiến trúc và phiên bản. [UEFI Secure Boot trong Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Một lỗi chữ ký ở đây cần được phân biệt với lỗi không tìm thấy root filesystem hoặc lỗi một service. Không mặc định tắt Secure Boot là bước đầu tiên cho mọi hiện tượng không khởi động được.

## 4. Bootloader: chọn và nạp hệ điều hành

Trong tuyến Ubuntu của bài, GRUB thường cung cấp lựa chọn hệ điều hành, kernel và tham số khởi động. Nó đọc cấu hình, tìm các tệp cần thiết, nạp kernel cùng initramfs nếu sử dụng và chuyển quyền điều khiển.

### 4.1. Menu không hiện không có nghĩa GRUB không chạy

Menu có thể được ẩn hoặc có thời gian chờ ngắn. Nếu máy đi thẳng tới Ubuntu, chưa thể suy rằng firmware đã bỏ qua bootloader. Cần đọc cấu hình và môi trường trước khi kết luận.

GRUB cũng không nhất thiết có cùng giao diện trên mọi máy. Một hệ thống cài song song có thể có nhiều lựa chọn, còn máy chỉ chạy Ubuntu có thể tự chọn mục mặc định.

### 4.2. Ba thứ cần được chọn nhất quán

| Thành phần | Điều cần hiểu |
|---|---|
| Kernel | Tệp nhân mà bootloader nạp cho lần boot này |
| Initramfs | Môi trường userspace sớm và những thành phần cần để tiếp cận root |
| Kernel command line | Tham số truyền cho kernel và các thành phần đọc chúng |

Cài một kernel mới bằng APT chưa tự chứng minh lần boot hiện tại đã dùng nó. Việc chọn kernel xảy ra khi hệ thống khởi động; kiểm tra bằng `uname -r` sau đó mới biết nhân thực tế đang chạy.

### 4.3. Vai trò của /boot và ESP

Trong bố cục Ubuntu thông thường, `/boot` chứa những tệp liên quan như kernel và initramfs, còn `/boot/efi` là mount point của ESP nếu được gắn tại đó. `/boot` có thể là thư mục trên root hoặc hệ thống tệp riêng.

Không xóa những tệp “có vẻ cũ” trong các vị trí này theo tên. Chúng có thể thuộc các gói nhân, cấu hình boot hoặc phương án khởi động dự phòng. Bài này chỉ quan sát, chưa sửa GRUB hoặc gỡ kernel.

## 5. Kernel: khởi tạo nền tảng để chương trình chạy

Sau khi nhận quyền điều khiển, kernel thực hiện những công việc như chuẩn bị quản lý bộ nhớ, lập lịch, nhận diện thiết bị qua driver và cung cấp các cơ chế hệ điều hành. Những thông báo kernel đầu tiên cho thấy chuỗi boot đã đi qua được một phần quan trọng, nhưng chưa chứng minh root filesystem hoặc dịch vụ đã sẵn sàng.

Driver có thể được xây dựng sẵn trong kernel hoặc được nạp dưới dạng module. Nếu driver cần để truy cập thiết bị root chưa sẵn sàng ở đúng thời điểm, hệ thống có thể chưa tìm được dữ liệu để tiếp tục.

Có thể đọc kernel đang chạy và các tham số đã nhận:

```bash
uname -r
cat /proc/cmdline
```

`/proc/cmdline` là bằng chứng cho lần boot hiện tại. Nó không phải tệp cấu hình để bạn chỉnh trực tiếp nhằm thay lần boot sau. Nội dung có thể có chi tiết cấu hình nội bộ; khi chia sẻ báo lỗi, giữ phần liên quan thay vì công khai mọi tham số theo thói quen.

Một tham số có ý nghĩa ở một cấu hình không bảo đảm phù hợp cho mọi máy. Ví dụ, đích root có thể được nhận diện qua UUID hoặc qua một thiết bị đã được chuẩn bị bởi các lớp lưu trữ khác. Không sao chép tham số root của máy khác để “thử cho nhanh”.

## 6. Initramfs: userspace sớm giúp tiếp cận root filesystem

Kernel cần tới một root filesystem để chạy môi trường hệ thống. Tuy nhiên, dữ liệu đó có thể nằm trên thiết bị cần module driver, LVM, RAID, mã hóa hoặc cấu hình khác chưa sẵn sàng ngay từ đầu. Initramfs cung cấp một môi trường sớm trong bộ nhớ để chuẩn bị những điều kiện cần thiết.

Initramfs được đóng gói theo định dạng archive mà kernel có thể giải nén để chạy chương trình khởi tạo sớm. Tên tệp có chữ `initrd` vẫn xuất hiện trong nhiều hệ thống dù cách triển khai thực tế là initramfs. [Hỗ trợ early userspace của kernel](https://docs.kernel.org/driver-api/early-userspace/early_userspace_support.html).

### 6.1. Công việc có thể xuất hiện ở giai đoạn này

- Nạp module cần để nhìn thấy thiết bị lưu trữ hoặc đọc hệ thống tệp.
- Chờ thiết bị phù hợp xuất hiện.
- Chuẩn bị các lớp như LVM hoặc RAID theo cấu hình.
- Yêu cầu mở khóa vùng mã hóa khi bố cục cần.
- Tìm và mount root filesystem để tiếp tục.

Không phải máy nào cũng thực hiện toàn bộ danh sách. Một máy lab root nằm trên phân vùng ext4 không mã hóa có thể đơn giản hơn nhiều so với máy dùng nhiều lớp lưu trữ.

### 6.2. Vì sao có thể rơi vào shell initramfs?

Nếu không chuẩn bị được root, môi trường sớm có thể cung cấp shell chẩn đoán hoặc dừng với thông báo lỗi. Khi đó kernel đã chạy, nhưng môi trường Ubuntu đầy đủ trên đĩa chưa nhất thiết được đưa vào hoạt động.

Một thông báo không tìm thấy UUID gợi ý cần kiểm tra cấu hình nhận diện và khả năng nhìn thấy thiết bị. Nó không tự chứng minh ổ đã hỏng; cũng không tự chứng minh chỉ cần dựng lại GRUB là xong.

Các nhóm nguyên nhân có thể gồm:

- Tham số hoặc metadata nhận diện root không còn phù hợp.
- Thiết bị không xuất hiện hoặc lớp lưu trữ chưa được chuẩn bị.
- Driver hay thành phần cần thiết không có trong môi trường sớm.
- Mở khóa hoặc lắp ghép storage chưa thành công.
- Hệ thống tệp có vấn đề cần được xác định đúng cách.

Đừng chạy sửa hệ thống tệp trên một thiết bị đang mount ghi hoặc chọn thiết bị theo tên đoán. Bài đầu chương tập trung nhận diện giai đoạn; quy trình phục hồi cần xác nhận đích và điều kiện riêng.

## 7. Từ root đã chuẩn bị tới systemd

Sau khi môi trường sớm tìm và chuẩn bị root, quá trình chuyển sang userspace của hệ thống trên root đó. Các thao tác chuyển root và thực thi init phụ thuộc bộ công cụ khởi động; không nên hình dung rằng hai hệ điều hành đầy đủ cùng chạy nối tiếp.

Trong Ubuntu thông thường của bài, systemd đảm nhận vai trò system manager với PID 1. Giai đoạn initramfs có thể dùng những script và công cụ riêng; không mặc định systemd luôn đã là trình quản lý của toàn bộ môi trường sớm.

Nếu kernel không chạy được chương trình init cần thiết, hệ thống có thể dừng dù root đã được tìm thấy một phần. Những nguyên nhân như tệp init thiếu, phụ thuộc bị thiếu hoặc kiến trúc không phù hợp thuộc một nhánh điều tra khác với firmware không tìm được thiết bị boot. [Giải thích lỗi không tìm được init trong tài liệu kernel](https://docs.kernel.org/admin-guide/init.html).

Khi máy đã hoạt động, có thể kiểm tra:

```bash
ps -p 1 -o pid=,comm=,args=
readlink -f /sbin/init
```

Tên và đường dẫn có thể phụ thuộc cách bản Ubuntu đóng gói. Mục tiêu là xác nhận vai trò system manager hiện tại; một tệp `/sbin/init` tồn tại không đủ để chứng minh nó đã được thực thi trong lần boot này.

## 8. Systemd: khởi động theo quan hệ giữa các unit

Systemd quản lý những đơn vị như service, mount, socket, timer và target. Với vai trò PID 1, nó đưa userspace của hệ thống vào trạng thái cần thiết và tiếp tục quản lý nhiều thành phần sau khi boot. [Tài liệu systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.html).

### 8.1. Không phải một danh sách tuyến tính duy nhất

Những công việc không có ràng buộc phải chờ nhau có thể khởi động song song. Quan hệ yêu cầu và quan hệ thứ tự là hai khái niệm khác nhau. Vì vậy, không học boot thành một dãy cố định “dịch vụ A xong, rồi B, rồi C” áp dụng cho mọi máy.

Các công việc có thể gồm mount hệ thống tệp, chuẩn bị thiết bị, dịch vụ mạng, ghi nhật ký, quản lý phiên và những dịch vụ được cấu hình. Tập unit thực tế phụ thuộc vai trò của máy.

### 8.2. Target là điểm tập hợp, không phải ứng dụng đang chạy

`default.target` thường trỏ tới mục tiêu như `multi-user.target` hoặc `graphical.target`. Target giúp tổ chức trạng thái và quan hệ khởi động; nó không phải một tiến trình cung cấp mọi chức năng của máy.

Có thể đọc:

```bash
systemctl get-default
systemctl list-dependencies --plain default.target
```

Việc một target được đạt tới không bảo đảm website, cơ sở dữ liệu hoặc mọi thiết bị đã đáp ứng mục tiêu công việc. Cần kiểm tra dịch vụ và chức năng ở phía người dùng khi đánh giá độ sẵn sàng.

### 8.3. Màn hình đăng nhập và SSH là những kết quả khác nhau

Một máy không mở được giao diện đồ họa vẫn có thể chạy kernel, systemd và SSH. Khi SSH được, bạn có bằng chứng rằng nhiều lớp đã hoạt động; không nên bắt đầu từ kết luận bootloader hỏng chỉ vì màn hình desktop đen.

Ngược lại, nhìn thấy màn hình đăng nhập không chứng minh mọi service đều thành công. Máy có thể vào được nhưng còn unit failed, mount dữ liệu thiếu hoặc ứng dụng chưa hoạt động.

## 9. Thu thập bằng chứng của một lần boot đã hoàn thành

Thực hành trên máy Ubuntu lab đang chạy systemd. Các lệnh sau chỉ đọc trạng thái; không cần chỉnh cấu hình boot để học bài.

### Bước 1: Ghi mốc nền tảng

```bash
uname -r
cat /proc/cmdline
ps -p 1 -o pid=,comm=,args=
findmnt --target /
lsblk -f
```

Nối các dữ kiện: kernel nào đang chạy, nhận tham số gì, root hiện được mount từ đâu và PID 1 là gì. Không dùng riêng một dòng để suy toàn bộ đường boot.

### Bước 2: Đọc trạng thái hệ thống

```bash
systemctl is-system-running
systemctl --failed --no-pager
systemctl get-default
```

Một kết quả như `degraded` có thể đồng nghĩa có unit thất bại trong khi máy vẫn cho đăng nhập. Lệnh có thể trả mã khác không cho trạng thái không phải running; điều đó cần được đọc như dữ liệu chẩn đoán chứ không phải lỗi của chính lệnh.

### Bước 3: Đọc nhật ký đúng lần boot

```bash
journalctl --list-boots
journalctl -b -k --no-pager
journalctl -b -p err --no-pager
```

`-b` giới hạn theo lần boot; `-k` chọn thông báo kernel. Nếu có đủ quyền và dữ liệu được giữ lại, có thể đọc lần trước bằng `journalctl -b -1`. Thiếu nhật ký boot trước không chứng minh lần đó không có lỗi; còn phụ thuộc việc lưu giữ, quyền và thời điểm lỗi. [Trang hướng dẫn journalctl](https://man7.org/linux/man-pages/man1/journalctl.1.html).

Các lỗi trước khi journal hoạt động có thể chỉ còn trên console hoặc nguồn nhật ký khác. Không kỳ vọng tìm mọi lỗi firmware trong `journalctl`.

## 10. Đọc thời gian boot mà không suy nguyên nhân quá sớm

Nếu môi trường cung cấp các số liệu tương ứng:

```bash
systemd-analyze time
systemd-analyze blame
systemd-analyze critical-chain
```

`time` giúp quan sát các khoảng được công cụ đo; không phải máy nào cũng có đủ dữ liệu firmware, loader hoặc initrd. `blame` sắp những unit theo thời gian khởi tạo được ghi nhận, còn `critical-chain` trình bày một chuỗi quan hệ ảnh hưởng thời gian theo mô hình công cụ. [Tài liệu systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Cần giữ ba giới hạn:

1. Không cộng tất cả thời gian unit như thể chúng chạy nối tiếp; nhiều việc diễn ra song song.
2. Một unit lâu có thể đang chờ điều kiện khác, chưa chứng minh mã của chính nó là nguyên nhân.
3. Các công cụ không phản ánh đầy đủ mọi dạng sẵn sàng của ứng dụng hoặc mọi khoảng chờ phần cứng.

Nếu một dịch vụ đứng đầu danh sách, đọc trạng thái, nhật ký và phụ thuộc liên quan. Không vô hiệu hóa nó chỉ để số thời gian tổng trông đẹp hơn, vì nó có thể phục vụ điều kiện boot cần thiết.

## 11. Khoanh vùng theo giai đoạn cuối cùng có bằng chứng

| Triệu chứng | Điều có thể suy ra ban đầu | Hướng cần kiểm tra |
|---|---|---|
| Firmware báo không có thiết bị boot | Chưa có bằng chứng bootloader Ubuntu đã chạy | Thiết bị, thứ tự boot, chế độ firmware, thành phần EFI hoặc bố cục boot |
| Có shell hoặc rescue prompt của GRUB | Đã vào được một phần bootloader | Cấu hình, khả năng đọc phân vùng và các tệp mà GRUB cần |
| Có thông báo kernel rồi dừng | Kernel đã bắt đầu | Lỗi kernel, thiết bị, tham số và giai đoạn userspace sớm theo thông báo |
| Có shell initramfs và không tìm root | Đang ở môi trường sớm, hệ thống đầy đủ chưa chắc đã chạy | Nhận diện root, driver và các lớp lưu trữ |
| Systemd vào emergency mode sau lỗi mount | Đã tới system manager của một giai đoạn liên quan | Unit mount, cấu hình, thiết bị và nhật ký; xác nhận đó là root hệ thống hay initrd |
| SSH được nhưng không có desktop | Nhiều lớp boot đã hoạt động | Display manager, phiên đồ họa, driver và cấu hình liên quan |
| Đăng nhập được nhưng ứng dụng không đáp ứng | Hệ thống nền hoạt động một phần | Dịch vụ ứng dụng, phụ thuộc, dữ liệu và đường truy cập |

Bảng giúp chọn bằng chứng tiếp theo, không phải kết luận nguyên nhân duy nhất. Một màn hình đen có thể ở nhiều giai đoạn; một dòng cuối cùng nhìn thấy chưa chắc là dòng gây lỗi.

Khi có thể, ghi nguyên thông báo và hoàn cảnh: máy vật lý hay ảo, thay đổi gần nhất, kernel đã chọn và lỗi xảy ra trước hay sau khi nhập khóa đĩa. Những chi tiết này thường giá trị hơn việc báo chung “Ubuntu không lên”.

## 12. Tình huống tự đối chiếu

### Đề bài

Ba tình huống độc lập:

**A:** Máy báo không có phương tiện boot trước khi xuất hiện dấu hiệu GRUB hoặc kernel.

**B:** Sau một thay đổi lưu trữ, máy hiện thông báo đã bắt đầu kernel rồi rơi vào initramfs vì không tìm thấy đích root.

**C:** Sau cập nhật, người dùng thấy màn hình đồ họa không hoạt động, nhưng quản trị viên SSH vào được và quan sát PID 1 là systemd.

Với mỗi tình huống, hãy nêu giai đoạn đã có bằng chứng, điều chưa thể kết luận và một nhóm kiểm tra tiếp theo.

### Tự đối chiếu

**A:** Chưa có bằng chứng đã tới bootloader hoặc kernel của Ubuntu. Kiểm tra nguồn boot, firmware và thành phần boot; chưa có căn cứ bắt đầu bằng việc sửa một service trong Ubuntu.

**B:** Kernel và userspace sớm đã hoạt động ở mức nào đó. Cần kiểm tra khả năng tiếp cận root, tên định danh, lớp lưu trữ và thành phần initramfs. Chưa đủ cơ sở kết luận đĩa hỏng hoặc chỉ cần cài lại GRUB.

**C:** Đường boot đã đi tới hệ thống có systemd và kết nối SSH. Tập trung vào các thành phần đồ họa cùng nhật ký liên quan, đồng thời kiểm tra mức hoạt động chung; không coi việc thiếu desktop là bằng chứng kernel chưa chạy.

## 13. Hồ sơ quan sát một lần khởi động

| Nội dung | Kết quả cần ghi |
|---|---|
| Môi trường | Máy thật hoặc máy ảo và điều kiện đặc biệt |
| Chế độ firmware đang dùng | Kèm cách xác minh |
| Bootloader theo bố cục thực tế | Không suy chỉ từ việc menu có hiện hay không |
| Kernel đang chạy | Kết quả uname |
| Root filesystem | Nguồn mount và các lớp lưu trữ liên quan |
| PID 1 và default target | Kết quả truy vấn |
| Unit failed | Có hoặc không, cùng ảnh hưởng nếu có |
| Dữ liệu nhật ký có sẵn | Lần boot và phạm vi truy cập |
| Điểm chưa xác minh | Giai đoạn hoặc chức năng còn thiếu bằng chứng |

Chuỗi khởi động là một chuỗi chuyển giao trách nhiệm. Khi chẩn đoán, hãy xác định giai đoạn cuối cùng đã có bằng chứng hoạt động, rồi kiểm tra điều kiện để đi tiếp. Cách tiếp cận này giúp việc học GRUB, initramfs, kernel và systemd ở các bài sau có cùng một nền tảng giải thích.