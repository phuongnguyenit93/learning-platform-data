# Vai trò của initramfs và cập nhật ảnh khởi động

Kernel có thể đã được nạp nhưng hệ thống vẫn chưa đọc được phân vùng root. Thiết bị root có thể cần driver, LVM, RAID hoặc mở khóa mã hóa trước khi xuất hiện. Initramfs cung cấp môi trường userspace sớm để chuẩn bị những điều kiện đó, rồi chuyển sang hệ thống Ubuntu trên root filesystem.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Khởi động hệ thống**, giải thích vì sao cập nhật kernel hoặc cấu hình lưu trữ có thể kéo theo việc sinh lại ảnh khởi động và cách xác nhận kết quả trước khi reboot.

## 1. Mục tiêu và điều kiện thực hành

Sau bài học, bạn có thể:

- Phân biệt kernel, ảnh initramfs, cấu hình tạo ảnh và cấu hình bootloader.
- Giải thích những thành phần cần có trước khi root filesystem sẵn sàng.
- Nhận diện công cụ sinh ảnh đang được môi trường Ubuntu sử dụng.
- Chọn đúng kernel và đường dẫn ảnh khi cập nhật.
- Kiểm tra dung lượng, kết quả tạo ảnh và khả năng boot sau thay đổi.
- Khoanh vùng lỗi mà không coi việc sinh lại initramfs là cách sửa mọi sự cố boot.

Phần thao tác giả định máy Ubuntu lab độc lập hoặc máy ảo có console và phương án phục hồi. Không dùng WSL hay một container làm môi trường tương đương cho việc thay ảnh boot của máy Ubuntu độc lập. Các nhánh lệnh phải được chọn theo công cụ thật; bài không yêu cầu chuyển đổi công cụ sinh ảnh.

## 2. Initramfs nằm ở đâu trong chuỗi boot?

```text
Firmware
    |
Bootloader hoặc cơ chế nạp tương ứng
    |
Nạp kernel và ảnh initramfs
    |
Kernel giải nén môi trường userspace sớm
    |
Driver, nhận diện thiết bị, storage, mở khóa nếu cần
    |
Tìm và mount root filesystem
    |
Chuyển sang init / system manager của hệ thống
```

Initramfs là một archive chứa cấu trúc hệ thống tệp ban đầu mà kernel có thể giải nén và sử dụng khi boot. Nó có thể chứa chương trình khởi tạo cùng các công cụ cần thiết trước khi root trên đĩa được đưa vào sử dụng. Không nên hình dung nó là bản sao toàn bộ Ubuntu đã cài. [Tài liệu kernel về initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html).

Tên tệp có chữ `initrd` vẫn thường được dùng trong các bố cục hiện đại. Vì vậy, tệp mang tên `initrd.img-...` không tự chứng minh nó là kiểu ramdisk cũ. Dạng nén và cách đóng gói cũng phụ thuộc công cụ và phiên bản; không nên mặc định mọi ảnh đều chỉ là một luồng gzip đơn giản.

### Vì sao có thể cần driver trước khi đọc root?

Giả sử root nằm trên một đĩa có bộ điều khiển cần module kernel. Module đó có thể nằm trong `/lib/modules` trên chính root. Nếu chưa đọc được root, hệ thống chưa thể lấy module từ vị trí đó. Initramfs giải quyết vòng phụ thuộc này bằng cách đưa những thành phần cần sớm vào một ảnh được nạp trước.

Với hệ thống mã hóa, LVM hoặc RAID, còn có các lớp cần chuẩn bị trước khi thiết bị chứa hệ thống tệp root được sử dụng. Mức độ phức tạp phụ thuộc bố cục của máy, không phải mọi Ubuntu đều cần cùng tập thành phần.

## 3. Bốn loại dữ liệu không được nhầm lẫn

| Thành phần | Chức năng | Ví dụ vị trí trong bố cục Ubuntu thông dụng |
|---|---|---|
| Kernel | Chương trình nhân quản lý tài nguyên | `/boot/vmlinuz-PHIEN_BAN` |
| Ảnh initramfs | Môi trường sớm dành cho kernel và điều kiện boot | `/boot/initrd.img-PHIEN_BAN` |
| Cấu hình hoặc hook tạo ảnh | Quy định nội dung mà công cụ sẽ đóng gói | Thư mục cấu hình theo initramfs-tools hoặc Dracut |
| Cấu hình bootloader | Quy định cách chọn, tìm và nạp các thành phần boot | Cấu hình GRUB trong môi trường dùng GRUB |

Các đường dẫn có `PHIEN_BAN` là mẫu minh họa. Phải đọc tên thật trên máy và cách bootloader tham chiếu chúng.

Thay một cấu hình nguồn không tự chứng minh ảnh đã được sinh lại. Ngược lại, ảnh mới đã có trên đĩa chưa tự chứng minh lần boot hiện tại đã sử dụng nó. Cần kiểm tra từng bước của chuỗi.

Tương tự, sinh lại initramfs không cài một kernel mới, không tự tạo driver còn thiếu trong mọi trường hợp và không sửa mọi mục GRUB bị sai. Công cụ lấy dữ liệu từ trạng thái hệ thống và cấu hình hiện có; đầu vào sai có thể được đóng gói lại thành một ảnh vẫn sai.

## 4. Chọn công cụ theo môi trường Ubuntu thật

Không mặc định mọi bản Ubuntu đều sử dụng cùng trình sinh ảnh. Ubuntu 26.04 công bố Dracut là hạ tầng initramfs mặc định, đồng thời vẫn hỗ trợ initramfs-tools. Hệ thống nâng cấp hoặc ảnh được xây riêng có thể có lựa chọn khác với một cài đặt mới. [Ghi chú Ubuntu 26.04 dành cho người dùng LTS](https://github.com/ubuntu/ubuntu-release-notes/blob/main/docs/26.04/summary-for-lts-users.md).

Các tuyến cần phân biệt:

| Tuyến | Công cụ và cấu hình điển hình | Điều cần xác minh |
|---|---|---|
| initramfs-tools | `update-initramfs`, cấu hình dưới `/etc/initramfs-tools/` | Công cụ thực tế được gọi và ảnh mà nó quản lý |
| Dracut | `dracut`, cấu hình Dracut, công cụ xem `lsinitrd` | Chính sách tích hợp và đường ảnh của bản phân phối |
| Công cụ khác hoặc ảnh chuyên biệt | Theo tài liệu của ảnh | Không áp dụng nguyên nhánh Ubuntu thông thường |

Trước hết đọc:

```bash
cat /etc/os-release
uname -r
command -v update-initramfs
command -v dracut
command -v lsinitramfs
command -v lsinitrd
```

Có một tên lệnh chưa đủ để kết luận backend đang tạo ảnh. Một gói có thể cung cấp lớp tương thích; máy cũng có thể chứa công cụ được cài bổ sung nhưng chưa dùng làm tuyến mặc định.

Đối chiếu trạng thái gói liên quan:

```bash
dpkg-query -W initramfs-tools initramfs-tools-core dracut dracut-core
```

Nếu một tên gói không có, truy vấn có thể báo tương ứng; đọc từng kết quả thay vì coi toàn bộ máy bị lỗi. Khi cần, dùng `dpkg-query -S` với đường dẫn lệnh đã xác nhận để biết gói nào sở hữu nó, rồi đọc trang man cục bộ và nhật ký cài kernel.

Không cài Dracut hoặc initramfs-tools chỉ để biến ví dụ của bài thành chạy được. Thay hạ tầng sinh ảnh là một thay đổi riêng, cần kiểm tra khả năng hỗ trợ bố cục boot và tích hợp gói.

## 5. Khi nào cần cập nhật ảnh?

Các trường hợp có thể liên quan gồm:

- Cài hoặc cập nhật kernel và các gói tích hợp boot.
- Thay cấu hình được dùng trong userspace sớm, như một số điều kiện storage hoặc mở khóa.
- Bổ sung thành phần cần trước khi root filesystem được truy cập.
- Sửa một lỗi tạo ảnh đã được xác định trong giao dịch gói.

Trong quy trình quản lý gói Ubuntu phù hợp, cài kernel thường gọi các bước tích hợp để tạo ảnh liên quan. Người quản trị cần đọc kết quả và xử lý lỗi nếu có; không nhất thiết chạy thêm mọi lệnh tạo ảnh sau mỗi `apt upgrade` thành công.

Các thay đổi thông thường như tạo thư mục cá nhân, cài một trình soạn thảo hoặc sửa cấu hình của một dịch vụ chạy sau boot không tự làm phát sinh yêu cầu xây lại initramfs.

### Ví dụ về thời điểm sớm và muộn

Một thiết lập bàn phím được dùng để mở khóa đĩa ngay trong giai đoạn sớm có thể cần được đưa vào ảnh tương ứng. Trong khi đó, input source riêng của một phiên desktop là một lớp khác. Nếu gõ sai ở màn hình mở khóa nhưng đúng sau đăng nhập, cần nhận diện môi trường nhập thay vì sửa ngẫu nhiên cả hai.

Tương tự, cần một driver trước khi truy cập root khác với việc cài một tiện ích người dùng sau khi hệ thống đã hoạt động. Xác định điều kiện sớm là bước đầu để chọn nội dung cần có trong ảnh.

## 6. Đọc cấu hình mà không chỉnh tùy tiện

### Nhánh initramfs-tools

Các vị trí thường gặp gồm:

- `/etc/initramfs-tools/initramfs.conf`: cấu hình chính.
- `/etc/initramfs-tools/conf.d/`: các phần cấu hình bổ sung.
- `/etc/initramfs-tools/modules`: những module được cấu hình để đưa vào và nạp sớm.
- Các hook và script do gói hoặc quản trị viên cung cấp.

Chính sách chọn module và cơ chế nén ảnh được mô tả trong tài liệu của phiên bản đang cài. Một lựa chọn chỉ lấy thành phần suy ra từ máy hiện tại có thể ảnh hưởng khi chuyển đĩa sang bộ điều khiển khác. [Tài liệu initramfs.conf](https://manpages.debian.org/bookworm/initramfs-tools-core/initramfs.conf.5.en.html).

### Nhánh Dracut

Dracut sử dụng các module xây dựng ảnh và cấu hình theo hệ sinh thái của nó, với các tệp cấu hình hoặc snippet tương ứng. **Dracut module** không đồng nghĩa **kernel module**: một bên là thành phần tổ chức việc tạo môi trường boot, bên kia là mã có thể nạp vào kernel.

Chế độ host-only có thể giảm nội dung theo nhu cầu của máy hiện tại, nhưng làm ảnh phụ thuộc hơn vào cấu hình đó. Không bật chỉ để làm tệp nhỏ hơn nếu kế hoạch cần thay bộ điều khiển hoặc chuyển máy. [Hướng dẫn sử dụng Dracut](https://github.com/dracut-ng/dracut/blob/main/man/dracut.usage.adoc).

Không chép một hook dành cho initramfs-tools sang thư mục Dracut rồi giả định nó được xử lý. Cơ chế chạy, thứ tự và môi trường của các hệ thống khác nhau; một thay đổi phải có tài liệu tương ứng.

## 7. Quy trình trước khi tạo lại ảnh

### 7.1. Xác nhận môi trường phục hồi

Với máy ảo lab, có console và trạng thái nền hoặc bản sao có thể khôi phục. Với máy vật lý hay máy chủ từ xa, cần một đường vào khi máy chưa có mạng và phương tiện phục hồi thích hợp.

Không tạo lại đồng loạt mọi ảnh dự phòng ngay từ đầu nếu mục tiêu chỉ liên quan một kernel. Một cấu hình sai có thể ảnh hưởng nhiều lựa chọn boot khi bạn áp dụng nó rộng hơn cần thiết.

Không coi một tệp initramfs được sao lưu trên cùng đĩa là bản sao đầy đủ của hệ thống. Nó cũng có thể chứa cấu hình nhạy cảm hoặc dữ liệu phục vụ mở khóa; giữ quyền truy cập phù hợp, không tải toàn bộ ảnh lên một nơi công khai để xin trợ giúp.

### 7.2. Chọn chính xác kernel mục tiêu

Trên máy đang boot bình thường, phần lab dùng kernel đang chạy làm mục tiêu minh họa:

```bash
kernel_release=$(uname -r)
printf '%s\n' "$kernel_release"
ls -ld "/lib/modules/$kernel_release"
ls -l "/boot/vmlinuz-$kernel_release" "/boot/initrd.img-$kernel_release"
```

Chỉ tiếp tục nếu tên, đường dẫn và công cụ đúng với bố cục đã xác minh. Nếu kernel mục tiêu khác kernel đang chạy, thay biến bằng phiên bản đã xác nhận trong kế hoạch, không mặc định `uname -r` chọn giúp kernel mới đang chờ boot.

Đặc biệt, khi chạy trong một môi trường live để cứu hộ, `uname -r` phản ánh kernel của môi trường live. Nó không phải phép chọn kernel đã cài trong root trên đĩa. Phục hồi qua môi trường đó cần quy trình riêng về root, mount point và phiên bản đích.

### 7.3. Kiểm tra đúng /boot và dung lượng

```bash
findmnt --target /boot
findmnt --target /
df -h /boot /
df -i /boot /
```

Nếu `/boot` là hệ thống tệp riêng, xác nhận nó đã mount đúng. Nếu chưa, ghi ảnh vào một thư mục trống cùng tên trên root không bảo đảm bootloader sẽ đọc được ảnh đó sau khi phân vùng boot thật được mount.

Giữ đủ dung lượng cho ảnh và dữ liệu tạm của công cụ. Không xóa các tệp nhân theo tên đoán để tạo chỗ. Nếu đang có một giao dịch APT/dpkg chạy hoặc lỗi gói chưa rõ, giải quyết tình trạng đó trước khi chạy nhiều tác vụ cùng thay đổi ảnh.

## 8. Cập nhật bằng initramfs-tools

Chỉ dùng phần này khi đã xác nhận môi trường thực hành thật sự sử dụng initramfs-tools và ảnh mục tiêu tồn tại theo bố cục của máy.

```bash
sudo update-initramfs -u -k "$kernel_release"
```

`-u` cập nhật ảnh hiện có; `-k` chọn kernel. Nếu không chỉ định kernel trong hành vi được tài liệu mô tả, công cụ có thể chọn kernel mới nhất theo quy tắc của nó, không nhất thiết kernel đang chạy. `-c` là tạo ảnh mới, còn `-d` là xóa ảnh, nên chúng không phải những cách viết tương đương. [Trang hướng dẫn update-initramfs](https://manpages.debian.org/bookworm/initramfs-tools/update-initramfs.8.en.html).

Ngay sau lệnh, ghi mã thoát trước khi chạy lệnh khác:

```bash
build_status=$?
printf 'Ma thoat tao anh: %s\n' "$build_status"
```

Đọc cả đầu ra. Một cảnh báo cần được giải thích theo thiết bị và cấu hình; không phải mọi cảnh báo đều làm quá trình thất bại, nhưng cũng không nên bỏ qua vì thấy tệp đã được tạo.

Tùy chọn `-k all` có phạm vi rộng hơn và có thể tạo lại nhiều ảnh đã có. Bài lab không yêu cầu dùng nó khi chỉ đang kiểm tra một kernel. Nếu một thay đổi thật sự phải áp dụng cho mọi kernel có thể boot, hãy xác định phạm vi và phương án phục hồi trước.

Nếu ảnh chưa có, không đổi sang `-c` theo phản xạ. Trước hết kiểm tra đó có phải ảnh dự kiến, kernel có đủ module và trạng thái gói có hoàn chỉnh không.

## 9. Cập nhật bằng Dracut

Chỉ dùng phần này khi máy đã dùng Dracut, và bạn đã xác nhận đường dẫn `/boot/initrd.img-$kernel_release` là ảnh mà môi trường Ubuntu đó sử dụng cho kernel mục tiêu. Nếu chính sách của máy dùng đường khác, phải dùng đường đúng thay vì tạo thêm một tệp mà bootloader không đọc.

Dạng lệnh có đường ảnh và phiên bản rõ ràng:

```bash
sudo dracut --force "/boot/initrd.img-$kernel_release" "$kernel_release"
```

`--force` cho phép thay ảnh đã tồn tại, nên cần hoàn tất các kiểm tra trước đó. Dracut nhận đường ảnh và phiên bản kernel; khi thiếu các giá trị này, nó có những mặc định phụ thuộc cấu hình và chính sách bản phân phối. [Trang hướng dẫn Dracut](https://github.com/dracut-ng/dracut/blob/main/man/dracut.8.adoc).

Ghi mã thoát ngay sau lệnh như ở nhánh trước và đọc thông báo sinh ảnh. Không chạy cả nhánh Dracut lẫn initramfs-tools chỉ để có hai lần báo thành công. Công cụ cần phù hợp cách hệ thống quản lý ảnh, không chỉ cần có một tệp đầu ra.

Một số gói tích hợp có lớp tương thích hoặc gọi công cụ theo hook riêng. Nếu tài liệu của bản Ubuntu hướng dẫn một wrapper cụ thể, hãy dùng đúng cơ chế đó. Không suy backend chỉ từ tên một script trong nhật ký.

Bài cũng không yêu cầu tự đổi phương thức nén hoặc bỏ module. Những tối ưu đó có thể làm ảnh nhỏ hơn nhưng thay đổi điều kiện boot; phải có mục tiêu và phép kiểm tra riêng.

## 10. Kiểm tra đầu ra trước khi reboot

### 10.1. Tệp được tạo đúng nơi

```bash
ls -lh "/boot/initrd.img-$kernel_release"
stat "/boot/initrd.img-$kernel_release"
```

Đối chiếu thời điểm sửa, kích thước hợp lý và đường dẫn với kế hoạch. Không lấy việc hash thay đổi làm điều kiện bắt buộc: cách tạo ảnh có thể cho kết quả giống hoặc khác về byte theo đầu vào và công cụ. Mục tiêu là nội dung đúng và đường boot dùng đúng ảnh.

### 10.2. Đọc danh sách nội dung bằng công cụ phù hợp

Với initramfs-tools, khi `lsinitramfs` có sẵn:

```bash
lsinitramfs "/boot/initrd.img-$kernel_release" | less
```

Công cụ liệt kê nội dung ảnh để bạn khảo sát chương trình khởi tạo và thành phần cần thiết. Đọc được danh sách là một phép kiểm tra cấu trúc, chưa bảo đảm mọi điều kiện boot được đáp ứng. [Trang hướng dẫn lsinitramfs](https://manpages.debian.org/bookworm/initramfs-tools-core/lsinitramfs.8.en.html).

Với Dracut, khi có công cụ tương ứng:

```bash
lsinitrd "/boot/initrd.img-$kernel_release" | less
```

`lsinitrd` có thể trình bày nội dung ảnh và thông tin module theo các tùy chọn của nó. Đường dẫn được ghi rõ giúp tránh đọc nhầm một ảnh mặc định khác. [Trang hướng dẫn lsinitrd](https://github.com/dracut-ng/dracut/blob/main/man/lsinitrd.1.adoc).

Không kỳ vọng ảnh nào cũng chứa mọi driver của máy. Một driver có thể đã được xây vào kernel; chính sách tạo ảnh cũng ảnh hưởng tập nội dung. Nếu mục tiêu là xác nhận một driver, phải xem cách nó được cung cấp cho đúng kernel thay vì chỉ tìm một tên tệp `.ko`.

### 10.3. Phân biệt kiểm tra ảnh và cập nhật GRUB

Nếu ảnh được thay tại cùng đường mà cấu hình boot đã tham chiếu, việc sinh lại cấu hình GRUB không phải cùng một thao tác bắt buộc trong mọi trường hợp. Nếu thêm kernel, đổi tên hoặc đổi đường boot, quy trình tích hợp có thể cần cập nhật các tham chiếu tương ứng.

Hãy kiểm tra cơ chế gói và bố cục thật. Không cài lại bootloader hoặc chạy chuỗi lệnh phục hồi GRUB chỉ vì vừa cập nhật initramfs thành công.

## 11. Nếu tạo ảnh thất bại

| Dấu hiệu | Điều cần xác minh | Điều chưa nên làm |
|---|---|---|
| Hết chỗ trên /boot hoặc vùng tạm | Mount point, dung lượng và inode thực tế | Xóa kernel hoặc ảnh dự phòng bằng tay theo phỏng đoán |
| Không có thư mục module cho kernel | Phiên bản đích và trạng thái gói kernel | Dùng module của kernel khác để lấp chỗ trống |
| Hook hoặc module xây ảnh báo lỗi | Tên thành phần, đầu ra, cấu hình gần nhất | Lặp lại mọi kernel trước khi biết nguyên nhân |
| Không tìm ảnh hoặc ghi vào đường lạ | Chính sách đặt tên và /boot đã mount chưa | Tạo một tệp bất kỳ rồi coi boot đã được sửa |
| Cảnh báo firmware | Thiết bị nào cần firmware đó và tác động thực tế | Cài hàng loạt nguồn firmware không kiểm chứng |

Nếu mã thoát khác không hoặc kết quả chưa rõ, chưa coi đó là trạng thái sẵn sàng reboot. Giữ phiên đang hoạt động khi phù hợp và xác định ảnh cũ còn nguyên hay giao dịch đã thay đổi những gì.

Lưu phần thông báo cần thiết và kiểm tra đầu vào. Trước khi chia sẻ, xem lại dữ liệu nội bộ, định danh storage hoặc cấu hình mã hóa trong nhật ký. Không gửi toàn ảnh chỉ vì nội dung danh sách quá dài.

## 12. Xác nhận sau khi khởi động lại

Chỉ reboot khi thao tác đã hoàn tất, ảnh đã kiểm tra và có đường phục hồi phù hợp. Với lab mới không có công việc khác, có thể thực hiện vào thời điểm đã chuẩn bị:

```bash
sudo reboot
```

Sau khi máy trở lại:

```bash
uname -r
cat /proc/cmdline
findmnt --target /
lsblk -f
systemctl --failed --no-pager
journalctl -b -k --no-pager
```

Xác nhận kernel đang chạy đúng mục tiêu và root mount theo kế hoạch. Với bố cục có mở khóa hoặc nhiều lớp lưu trữ, kiểm tra bước đó đã hoạt động, không chỉ việc màn hình đăng nhập xuất hiện.

Nếu chỉ tái tạo ảnh cho cùng kernel, `uname -r` không cần đổi. Nó không cung cấp hash hoặc phiên bản nội dung của initramfs đã dùng, nên kết luận phải kết hợp đường boot, đầu ra tạo ảnh và kết quả thực tế.

Nếu máy rơi vào môi trường sớm, ghi thông báo cùng công cụ đang hiện diện. Shell của initramfs-tools và môi trường emergency của Dracut có thể khác nhau về lệnh và nguồn nhật ký. Đừng áp dụng nguyên một công thức dành cho công cụ kia.

Một lựa chọn kernel cũ hoặc snapshot lab có thể giúp khôi phục đường hoạt động, nhưng cần xác nhận ảnh và cấu hình của lựa chọn đó vẫn còn phù hợp. “Có nhiều kernel” không tự bảo đảm mọi lựa chọn đều boot được.

## 13. Tình huống luyện tập

### Đề bài

Ba tình huống sau độc lập:

**A:** Máy đang chạy kernel A, đã cài kernel B và đang chờ reboot. Quản trị viên muốn cập nhật ảnh cho B nhưng dùng `uname -r` để điền phiên bản.

**B:** Máy có phân vùng `/boot` riêng. Phân vùng đó chưa được mount, nhưng thư mục `/boot` trên root vẫn tồn tại và có thể ghi.

**C:** Một lab Ubuntu mới dùng Dracut. Học viên sửa một tệp dưới `/etc/initramfs-tools/` rồi sinh ảnh bằng công cụ đang có và tin chắc thay đổi đã được đóng gói.

Hãy nêu sai lệch cần kiểm tra và bằng chứng phải có trước reboot.

### Tự đối chiếu

**A:** `uname -r` trả kernel đang chạy A, không chọn B. Cần xác định tên phiên bản B từ trạng thái đã cài, kiểm tra module và ảnh đích, rồi dùng đúng phiên bản khi tạo ảnh.

**B:** Một tệp được ghi thành công vào thư mục cùng tên không bảo đảm nằm trên phân vùng boot mà bootloader sử dụng. Cần xác nhận mount point và kiểm tra lại ảnh ở đúng hệ thống tệp.

**C:** Cấu hình của initramfs-tools không tự trở thành cấu hình Dracut. Cần xác định backend, cơ chế đọc cấu hình, đầu ra tạo ảnh và nội dung cần thiết. Không đủ bằng chứng chỉ vì cả hai đều gọi sản phẩm là initramfs.

## 14. Hồ sơ hoàn thành bài

| Nội dung | Kết quả cần ghi |
|---|---|
| Ubuntu và loại môi trường | ... |
| Công cụ sinh ảnh và gói liên quan | ... |
| Kernel đang chạy và kernel mục tiêu | Ghi riêng nếu khác nhau |
| Đường ảnh được bootloader sử dụng | ... |
| Lý do cần tạo lại | Thay đổi hoặc bài lab đã được xác định |
| Mount point và dung lượng | Đã kiểm tra trước thao tác |
| Lệnh theo đúng nhánh | ... |
| Mã thoát và thông báo cần chú ý | ... |
| Kết quả kiểm tra nội dung | ... |
| Phương án phục hồi | ... |
| Kết quả sau reboot hoặc trạng thái chờ | Không ghi thành công nếu chưa xác minh |

Initramfs là cầu nối giữa kernel vừa khởi động và root filesystem của hệ thống. Quản lý ảnh này đòi hỏi đầu vào đúng, công cụ đúng, phiên bản kernel rõ ràng và kiểm chứng sau thao tác. Giữ được chuỗi bằng chứng đó sẽ giúp bạn xử lý các thay đổi kernel và storage có cơ sở hơn việc chỉ nhớ một lệnh tạo ảnh.