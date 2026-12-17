# Lập kế hoạch phân vùng EFI, root, home, boot và swap

Một kế hoạch phân vùng tốt phải trả lời ba câu hỏi: máy sẽ khởi động bằng cách nào, dữ liệu được đặt ở đâu và dung lượng có thể tăng ở phần nào. Việc tạo đủ các tên EFI, root, home, boot và swap chưa bảo đảm một bố cục phù hợp. Một số thành phần là điều kiện của đường boot; một số chỉ cần là thư mục trong hệ thống tệp; một số có thể dùng tệp thay vì phân vùng riêng.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán trên máy trạm và máy chủ. Bài này thuộc chương **Cài đặt Ubuntu**, giúp bạn lập bố cục trước khi xác nhận ghi lên đĩa, đồng thời chuẩn bị cho các công việc quản lý nhân, APT, Snap và nâng cấp LTS cần đủ không gian lưu trữ.

## 1. Mục tiêu và giới hạn thực hành

Sau bài học, bạn có thể:

- Phân biệt đĩa, phân vùng, hệ thống tệp, logical volume và mount point.
- Giải thích vai trò của ESP, `/`, `/home`, `/boot` và swap.
- Phân biệt `/boot` với `/boot/efi` và BIOS boot partition.
- Lập ngân sách dung lượng theo nhu cầu cùng khoảng dự phòng.
- Chọn giữa bố cục đơn giản và LVM với điều kiện rõ ràng.
- Đọc bản tổng hợp lưu trữ trước cài và xác nhận bố cục sau cài.

Bài tập chính là lập kế hoạch. Những lệnh trong bài dùng để đọc trạng thái, không tạo bảng phân vùng hoặc định dạng đĩa. Khi thực hiện kế hoạch ở bài cài đặt, nên bắt đầu bằng một đĩa ảo mới dành riêng cho lab.

## 2. Các lớp lưu trữ cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Đĩa hoặc thiết bị khối | Thiết bị lưu trữ thật hoặc ảo được hệ thống thấy | Một đĩa NVMe, SATA hoặc VirtIO |
| Bảng phân vùng | Mô tả các vùng phân chia trên đĩa | GPT |
| Phân vùng | Một vùng được mô tả trong bảng phân vùng | Phân vùng dành cho ESP |
| Logical volume | Thiết bị khối được tạo trong cơ chế LVM | Logical volume dành cho root |
| Hệ thống tệp | Cách tổ chức tệp và thư mục trên thiết bị | ext4, FAT |
| Mount point | Vị trí gắn một hệ thống tệp vào cây thư mục Linux | `/`, `/home`, `/boot/efi` |
| Swap | Không gian hỗ trợ cơ chế hoán đổi trang nhớ | Phân vùng swap hoặc swapfile |

Một mount point không nhất thiết tương ứng một phân vùng riêng. Ví dụ, nếu không có hệ thống tệp khác gắn tại `/home`, dữ liệu bên dưới thư mục đó sử dụng hệ thống tệp đang chứa nó, thường là root.

Bố cục có thể đơn giản:

```text
Đĩa
 +-- ESP, FAT32 ------------------> /boot/efi
 +-- Phân vùng ext4 --------------> /
                                    +-- home/ nằm trong root
                                    +-- boot/ nằm trong root
                                    +-- var/ nằm trong root
```

Hoặc dùng một lớp LVM:

```text
Đĩa
 +-- ESP -------------------------> /boot/efi
 +-- /boot riêng, nếu thiết kế cần -> /boot
 +-- Vùng làm physical volume của LVM
       +-- Volume group
             +-- Logical volume root -> /
             +-- Logical volume home -> /home, nếu chọn
             +-- Dung lượng chưa cấp trong volume group
```

Trong cả hai hình, ESP vẫn có vai trò phục vụ firmware; không đưa nó vào một logical volume tùy ý rồi mong firmware đọc giống phân vùng ESP thông thường.

## 3. Xác định yêu cầu boot trước khi chia dung lượng

Bố cục phải phù hợp chế độ mà bộ cài đang chạy và kế hoạch khởi động của máy đích. Với PC x86-64, cần phân biệt UEFI và Legacy BIOS. Không lấy việc đĩa dùng GPT để tự kết luận phiên cài đang boot UEFI.

Trong một phiên Ubuntu thông thường, có thể kiểm tra:

```bash
if [ -d /sys/firmware/efi ]; then
    printf '%s\n' 'Có giao diện EFI trong phiên hiện tại'
else
    printf '%s\n' 'Không thấy giao diện EFI trong phiên hiện tại'
fi
```

Đọc kết quả trong đúng môi trường máy đích. Nếu chạy trong container hoặc WSL, không dùng nó để suy điều kiện cài của một máy vật lý khác.

Bài kế hoạch mẫu ở phần sau giả định **UEFI, GPT, một đĩa ảo mới và không có dữ liệu cần giữ**. Một máy cài song song hoặc một máy Legacy cần kế hoạch khác; không chuyển nguyên bảng mẫu vào môi trường đó.

## 4. EFI System Partition: nơi firmware tìm thành phần boot

**EFI System Partition**, viết tắt **ESP**, là phân vùng có loại phù hợp cho UEFI. Trong bố cục Ubuntu thông dụng, nó dùng hệ thống tệp FAT phù hợp, thường là FAT32, và được gắn ở `/boot/efi`. Nó chứa các thành phần khởi động EFI, không phải vị trí đặt toàn bộ hệ điều hành. [Cấu hình thiết bị boot trong Subiquity](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/configure-storage.html).

### Những điểm phải có trong kế hoạch ESP

- Đĩa nào là thiết bị boot.
- Tạo ESP mới hay dùng ESP hiện có.
- Dung lượng đáp ứng trình cài và kế hoạch lưu thành phần boot.
- Hệ thống tệp, loại phân vùng và mount point phù hợp.
- Có định dạng hay giữ dữ liệu hiện tại.

Một ESP khoảng 1 GiB là **giá trị mẫu cho lab trong bài**, không phải kích thước bắt buộc cho mọi Ubuntu. Khi làm thật, phải đối chiếu yêu cầu của trình cài, nền tảng và các hệ điều hành cùng sử dụng.

### Nếu đã có ESP của hệ điều hành khác

Nhiều bootloader có thể cùng tồn tại trên một ESP theo cấu hình phù hợp. Không định dạng ESP đang chứa dữ liệu boot cần giữ chỉ vì Ubuntu cần mount point `/boot/efi`. Kế hoạch phải nhận diện đúng phân vùng và trạng thái giữ nguyên, thay vì dựa vào vị trí “phân vùng đầu tiên” trên màn hình.

Nếu ESP hiện tại quá nhỏ hoặc gần đầy, cần đánh giá phương án xử lý trước khi cài. Không xóa các thư mục boot không hiểu rõ để tạo chỗ trống.

## 5. Root /: nền tảng của cây thư mục

`/` là gốc của cây thư mục Linux. Hệ thống cần một root filesystem để tổ chức những thành phần của hệ điều hành. Với một bố cục lab đơn giản, ext4 là lựa chọn dễ theo dõi và thường phù hợp với các bài học cơ bản.

Nếu không tách riêng, các thư mục như `/home`, `/var` và `/boot` đều nằm trên root filesystem. Vì vậy, ngân sách cho `/` không chỉ là kích thước các gói hệ điều hành ban đầu.

### Những nguồn tăng dung lượng cần tính

- Gói cài qua APT, thư viện và cập nhật.
- Nhiều phiên bản nhân và initramfs còn được giữ.
- Cache tải gói.
- Nhật ký và dữ liệu trong `/var`.
- Ảnh hoặc dữ liệu container nếu sử dụng.
- Dữ liệu ứng dụng nằm dưới các đường dẫn của root filesystem.
- Swapfile nếu chọn đặt trong root.
- Không gian tạm cần trong lúc nâng cấp LTS.

Một root filesystem quá nhỏ có thể gây lỗi cập nhật, cài gói hoặc ghi nhật ký dù phân vùng `/home` vẫn còn nhiều chỗ. Dung lượng trống của một hệ thống tệp khác không tự được chuyển sang root.

### Dự phòng phải gắn với nhu cầu

Không có một kích thước root phù hợp mọi máy. Máy lab nhẹ, máy trạm phát triển có nhiều công cụ và máy chủ lưu dữ liệu container có yêu cầu rất khác nhau.

Hãy ước tính hệ điều hành cùng ứng dụng, dữ liệu dự kiến và phần tăng trưởng. Sau đó kiểm tra lại bằng các tác vụ thật trong môi trường thử nghiệm. Mục tiêu không phải tận dụng hết đĩa ngay khi cài mà là duy trì đủ không gian cho vòng đời công việc.

## 6. /home: dữ liệu người dùng và lựa chọn tách riêng

`/home` thường chứa thư mục cá nhân của những tài khoản người dùng thông thường. Bên trong có thể có tài liệu, mã nguồn, khóa SSH, cấu hình ứng dụng và dữ liệu cá nhân khác.

Tách `/home` thành hệ thống tệp riêng có thể giúp quản lý dung lượng hoặc tổ chức việc giữ dữ liệu khi dựng lại hệ điều hành. Nhưng nó cũng chia cố định một phần dung lượng: root đầy không tự sử dụng được phần trống của home.

| Giữ /home trong root | Tách /home riêng |
|---|---|
| Bố cục đơn giản, dùng chung không gian | Có thể quản lý giới hạn và vòng đời lưu trữ riêng |
| Ít phải ước tính ranh giới dung lượng ban đầu | Cần dự báo nhu cầu của cả root và home |
| Dữ liệu người dùng có thể làm đầy root | Home đầy không nhất thiết làm đầy root, nhưng công việc người dùng vẫn bị ảnh hưởng |
| Cài lại phải có kế hoạch sao lưu và phục hồi | Vẫn cần sao lưu và nhận diện đúng lựa chọn giữ dữ liệu |

### /home riêng không phải bản sao lưu

Nếu đĩa vật lý hỏng, root và home trên cùng đĩa có thể cùng mất. Nếu người dùng xóa nhầm tệp hoặc một chương trình làm hỏng dữ liệu, việc có phân vùng riêng không tự tạo bản sao để phục hồi.

Ngay cả khi cài lại và giữ home, cấu hình ứng dụng cũ vẫn có thể không phù hợp với phiên bản mới; quyền truy cập còn liên quan UID, GID và thiết kế tài khoản. “Không format home” chỉ là một lựa chọn trong quy trình, không bảo đảm mọi dữ liệu tự dùng đúng sau cài.

Với máy chủ, dữ liệu ứng dụng thường không nằm trong `/home`. Cần xác định đường dữ liệu thực tế thay vì cấp một home rất lớn rồi để dữ liệu dịch vụ làm đầy `/var` trong root.

## 7. /boot: có nội dung boot, nhưng không luôn cần phân vùng riêng

`/boot` thường chứa những thành phần như ảnh nhân, initramfs và dữ liệu liên quan bootloader. Nó có thể là một thư mục trong root filesystem hoặc là mount point của một hệ thống tệp riêng.

Tách `/boot` có thể là một phần của bố cục mã hóa, LVM hoặc yêu cầu boot cụ thể. Cần dùng bố cục mà trình cài và bootloader hỗ trợ, thay vì suy mọi hệ thống đều bắt buộc có `/boot` riêng.

### Phân biệt ba tên dễ nhầm

| Thành phần | Hệ thống tệp hoặc kiểu dữ liệu | Vị trí và vai trò |
|---|---|---|
| `/boot` riêng, nếu có | Thường là hệ thống tệp Linux theo bố cục được hỗ trợ | Nhân, initramfs và dữ liệu boot liên quan |
| ESP gắn tại `/boot/efi` | FAT phù hợp và loại phân vùng ESP | Thành phần EFI để firmware khởi động |
| BIOS boot partition trên GPT khi cần cho GRUB Legacy | Phân vùng nhỏ dành cho bootloader, không phải hệ thống tệp để dùng như thư mục | Khác với `/boot`, không có mount point thông thường |

Nếu dùng Legacy BIOS cùng GPT, có thể cần BIOS boot partition theo phương thức cài GRUB. Nó không thay thế `/boot` và không phải ESP. Điều kiện cụ thể phải theo trình cài và nền tảng. [Yêu cầu boot theo chế độ của trình cài Ubuntu Server](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/configure-storage.html).

### /boot riêng cần được theo dõi dung lượng

Một phân vùng `/boot` quá nhỏ có thể đầy khi có nhiều nhân và initramfs. Kích thước cần xét số lượng nhân muốn giữ và đặc điểm bản phát hành. Không tự xóa tệp trong `/boot` để giải quyết theo cảm tính; việc quản lý nhân cần phối hợp với hệ thống gói.

Trong ví dụ lab, 2 GiB cho `/boot` là một lựa chọn phục vụ bài tập nhẹ, không phải bảo đảm đủ cho mọi số lượng nhân hoặc vòng đời máy. Nếu để `/boot` trong root, phải tính phần tăng trưởng đó vào ngân sách root.

## 8. Swap: tài nguyên hỗ trợ bộ nhớ, không phải thư mục dữ liệu

Swap có thể dùng một phân vùng hoặc một tệp. Nó không được mount vào `/swap` như một hệ thống tệp chứa tài liệu. Lệnh `swapon --show` có thể trình bày các vùng swap đang hoạt động. [Trang hướng dẫn swapon](https://man7.org/linux/man-pages/man8/swapon.8.html).

| Dạng | Lợi ích cần cân nhắc | Điều kiện cần kiểm tra |
|---|---|---|
| Phân vùng swap | Tách rõ vùng dung lượng cho swap | Thay đổi kích thước liên quan bố cục thiết bị |
| Swapfile | Không phải dành trước một phân vùng riêng | Hệ thống tệp và cách tạo tệp phải phù hợp cho swap |
| Cơ chế swap trong bộ nhớ nén | Có đặc điểm khác swap trên đĩa | Không coi nó là vùng đĩa để ghi ảnh hibernation |

### Không có quy tắc “luôn gấp đôi RAM”

Dung lượng swap cần dựa vào RAM, tải bộ nhớ, yêu cầu ứng dụng và cách hệ thống xử lý áp lực bộ nhớ. Swap không làm đĩa nhanh như RAM; nếu tác vụ thường xuyên phải trao đổi dữ liệu mạnh, cần xem lại tải và tài nguyên chứ không chỉ tăng swap.

Với lab RAM 4 GiB không dùng hibernation, bài mẫu chọn phân vùng swap 4 GiB để có một giá trị rõ cho việc học. Đây là giả định riêng của bài, không phải công thức chọn swap cho máy chủ hoặc laptop của mọi người.

### Hibernation cần kế hoạch riêng

Hibernation lưu trạng thái để phục hồi sau khi tắt nguồn. Chỉ tạo một swap đủ lớn chưa bảo đảm dùng được: còn có cấu hình resume, initramfs, khả năng hỗ trợ, cách mã hóa và điều kiện của hệ thống. Swapfile còn có những chi tiết liên quan vị trí ảnh resume cần được cấu hình đúng. [Hibernation và swap trong tài liệu kernel](https://docs.kernel.org/power/swsusp.html).

Nếu cần hibernation, xác minh quy trình được hỗ trợ cho đúng bản Ubuntu và cấu hình máy trước khi chốt bố cục. Bài lab không bật chức năng này và không đưa một tỷ lệ RAM cố định làm bảo đảm thành công.

### Không cộng hai lần cùng một ngân sách

Nếu chọn swapfile nằm trong root, dung lượng tệp đó phải được tính trong root. Không lấy bảng dành 4 GiB cho một phân vùng swap rồi lại tự tạo thêm swapfile cùng kích thước mà không cập nhật kế hoạch.

## 9. Chọn bố cục thường hay LVM

LVM tổ chức các physical volume thành volume group, từ đó cấp logical volume. Cách này tạo thêm sự linh hoạt trong việc phân bổ dung lượng. Tuy nhiên, thao tác tăng một logical volume và tăng hệ thống tệp bên trong là những bước liên quan nhưng khác nhau; điều kiện thu nhỏ cũng tùy loại hệ thống tệp.

| Bố cục phân vùng trực tiếp | Bố cục dùng LVM |
|---|---|
| Ít lớp, dễ nhận diện trong lab đầu tiên | Có thêm lớp để tổ chức và cấp phát dung lượng |
| Mở rộng thường phụ thuộc vị trí vùng trống và phân vùng liền kề | Có thể cấp thêm từ không gian trống trong volume group theo điều kiện |
| Phần trống cuối đĩa không tự làm root lớn hơn | Phải thật sự chừa free extents trong volume group nếu muốn dự phòng ở lớp đó |
| Cần kế hoạch khi muốn thay ranh giới | Vẫn cần kế hoạch hệ thống tệp, boot và sao lưu |

Mã hóa đĩa là một quyết định bổ sung. LVM không tự đồng nghĩa mã hóa, còn mã hóa không tự tạo bản sao dữ liệu. Khi chọn mã hóa, kế hoạch phải có phương án mở khóa và phục hồi, cùng bố cục boot được trình cài hỗ trợ.

Với người mới, có thể dùng bố cục guided của trình cài rồi đọc bản tổng hợp để hiểu các lớp. Nếu chọn custom để thực hành, cần biết mình đang chọn toàn đĩa, phân vùng, volume group hay logical volume trước khi thay đổi một dòng.

## 10. Kế hoạch mẫu cho một đĩa lab mới

### Dữ kiện và giả định

- Một máy ảo Ubuntu Server dùng UEFI.
- Một đĩa ảo mới có dung lượng danh nghĩa **80 GiB**.
- RAM guest **4 GiB**.
- Không cài song song, không có dữ liệu cần giữ.
- Không dùng mã hóa hoặc LVM trong phương án mẫu.
- Không dùng hibernation.
- Bài lab nhẹ, muốn quan sát rõ các mount point nên chủ động tách `/home` và `/boot`.

Không áp dụng bảng này vào một ổ đang chứa dữ liệu. Các tên thiết bị cần được xác minh tại máy thực tế; bài không giả định đích luôn là `/dev/sda` hoặc một số phân vùng cố định.

| Vai trò | Dung lượng kế hoạch | Kiểu | Mount point / cách dùng | Trạng thái |
|---|---:|---|---|---|
| ESP | 1 GiB | FAT32, loại ESP | `/boot/efi` | Tạo mới trong lab |
| Boot | 2 GiB | ext4 | `/boot` | Tạo mới |
| Root | 35 GiB | ext4 | `/` | Tạo mới |
| Home | 32 GiB | ext4 | `/home` | Tạo mới |
| Swap | 4 GiB | swap | Dùng làm swap, không mount như thư mục | Tạo mới |
| Khoảng ngân sách còn lại | Khoảng 6 GiB | Chưa cấp phát | Dự phòng cho bài học sau | Chưa sử dụng |

Tổng dung lượng dự kiến cấp cho năm thành phần là:

```text
1 + 2 + 35 + 32 + 4 = 74 GiB
80 - 74 = 6 GiB ngân sách chưa cấp
```

Trong trình cài, phần còn thực tế có thể nhỏ hơn con số làm tròn do metadata, căn chỉnh và cách công cụ biểu diễn dung lượng. Dung lượng khả dụng bên trong các hệ thống tệp cũng thấp hơn dung lượng vùng khối dành cho chúng. Không coi hai giá trị đó phải bằng nhau tuyệt đối.

### Dự phòng chưa cấp không bảo đảm mở rộng mọi phân vùng

Nếu khoảng trống nằm cuối đĩa nhưng root bị các phân vùng khác ngăn cách, không thể suy rằng có thể tăng root trực tiếp mà không xử lý bố cục. Phần dự phòng vẫn hữu ích cho tạo vùng mới hoặc bài học tiếp theo, nhưng phải biết giới hạn đó.

Nếu mục tiêu chính là cấp thêm dung lượng cho root và home linh hoạt, hãy đánh giá một phương án LVM và chừa dung lượng trong volume group theo kế hoạch. Không cần chọn LVM chỉ để sao chép một sơ đồ; cần biết lợi ích nào phục vụ nhu cầu của bạn.

### Phương án đơn giản hơn

Với cùng lab không mã hóa, bạn có thể để `/home` và `/boot` trong root, nếu bộ cài và đường boot hỗ trợ. Khi đó, ngân sách của hai phần phải được gộp vào root, không giữ nguyên root 35 GiB rồi tưởng dung lượng đã tự được chia lại.

Một kế hoạch khác cũng có thể chọn swapfile thay phân vùng swap. Đây là phương án độc lập cần cập nhật bảng dung lượng và kiểm tra cơ chế của bản Ubuntu đang cài, không phải cộng thêm mặc định vào phương án trên.

## 11. Khảo sát trước cài và đọc màn hình tổng hợp

Trong môi trường Ubuntu có sẵn hoặc phiên live đầy đủ, có thể đọc:

```bash
lsblk -o NAME,PATH,SIZE,MODEL,TYPE,FSTYPE,MOUNTPOINTS
lsblk -f
```

`lsblk` trình bày thiết bị khối và các quan hệ mà hệ thống biết. Đọc cả cấp đĩa, phân vùng và những lớp như LVM thay vì lấy một dòng dung lượng làm toàn bộ bố cục. [Trang hướng dẫn lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Trước khi xác nhận ghi trong trình cài, kiểm tra từng mục:

1. Đúng đĩa mục tiêu, đúng model và dung lượng.
2. Đúng chế độ boot và thành phần boot cần thiết.
3. Mỗi hệ thống tệp có đúng mount point.
4. Các vùng cần giữ có trạng thái không format và không xóa theo kế hoạch.
5. Các vùng mới có kiểu dữ liệu và kích thước hợp lý.
6. Tổng ngân sách còn đủ cho ứng dụng và cập nhật.
7. Kế hoạch có nêu cách bảo vệ dữ liệu nếu thao tác sai hoặc đĩa hỏng.

Các tùy chọn dùng toàn bộ đĩa trong trình cài có thể thay thế các phân vùng hiện có. Nếu đang có hệ điều hành hoặc dữ liệu cần giữ, không dùng kế hoạch đĩa mới để quyết định thay cho việc khảo sát hiện trạng.

## 12. Xác nhận sau cài bằng bằng chứng

Trên hệ thống đã cài, những lệnh sau đọc bố cục và sử dụng hiện tại:

```bash
lsblk -f
findmnt --target /
findmnt --target /home
findmnt --target /boot
df -h
swapon --show
cat /etc/fstab
```

`findmnt --target /home` cho biết hệ thống tệp chứa đường dẫn đó; nếu không tách home, kết quả có thể là root filesystem. Không kết luận `/home` đã là mount riêng chỉ vì lệnh trả một dòng. Hãy đọc cột `TARGET`, nguồn và so sánh với kế hoạch.

Trên bố cục UEFI có ESP được gắn, kiểm tra thêm:

```bash
findmnt --target /boot/efi
```

`fstab` mô tả thông tin mount và swap tĩnh. Các định danh như UUID thường hữu ích hơn việc dựa vào tên thiết bị có thể đổi theo thứ tự nhận diện. Đọc tệp giúp hiểu cấu hình dự kiến; trạng thái đã mount hoặc swap đang hoạt động vẫn cần được xác nhận bằng các lệnh tương ứng. [Trang hướng dẫn fstab](https://man7.org/linux/man-pages/man5/fstab.5.html).

Nếu root nhỏ hơn mong đợi trên hệ thống LVM, hãy đọc cả dung lượng volume group, logical volume và hệ thống tệp trước khi kết luận đĩa bị thiếu. Bài này không yêu cầu chạy thao tác mở rộng hoặc thu nhỏ.

## 13. Tình huống tự kiểm tra

### Đề bài

Dùng đúng dữ kiện của kế hoạch đĩa 80 GiB ở trên:

1. Tổng đã cấp 74 GiB có bao gồm swap 4 GiB chưa?
2. Nếu chuyển sang swapfile 4 GiB trong root mà muốn giữ nguyên ngân sách hữu ích cho root, bảng cần điều chỉnh thế nào?
3. Nếu `/home` còn nhiều chỗ nhưng `/` đầy, hệ thống có tự chuyển không gian trống sang root không?
4. Nếu máy đã có một ESP cần giữ của hệ điều hành khác, có thể áp dụng dòng “tạo mới ESP” của lab không?
5. Khoảng trống cuối đĩa có tự bảo đảm mở rộng root khi home và swap nằm giữa không?

### Tự đối chiếu

1. Có. Năm thành phần gồm cả swap: `1 + 2 + 35 + 32 + 4 = 74 GiB`.
2. Một cách giữ nguyên tổng ngân sách là bỏ phân vùng swap 4 GiB và tăng vùng root từ 35 lên 39 GiB, trong đó dành 4 GiB cho swapfile. Đây là phép hoạch định dung lượng; cách tạo swapfile còn cần điều kiện kỹ thuật của hệ thống tệp và bản Ubuntu.
3. Không. Chúng là các hệ thống tệp riêng trong phương án mẫu; phải xem phương án bố cục và công cụ phù hợp để thay đổi.
4. Không. Hiện trạng đã thay đổi và cần kế hoạch riêng, gồm nhận diện ESP, dung lượng còn lại và lựa chọn giữ nội dung boot cần thiết.
5. Không. Vị trí vùng trống và các phân vùng liên quan ảnh hưởng khả năng thay đổi ranh giới. Với LVM, cũng phải thật sự có dung lượng chưa cấp ở lớp volume group và hệ thống tệp hỗ trợ thao tác cần thực hiện.

## 14. Hồ sơ kế hoạch cần lưu

Ghi lại mục đích máy, chế độ boot, đĩa mục tiêu, những dữ liệu phải giữ và bảng phân bổ. Với mỗi vùng, nêu rõ kiểu, dung lượng, mount point hoặc cách dùng, cùng lựa chọn format hay giữ nguyên.

Hãy bổ sung lý do cho các quyết định như tách home, tách boot, dùng swapfile hoặc dùng LVM. Khi sau này APT, Snap, dữ liệu ứng dụng hoặc nhiều phiên bản nhân làm tăng sử dụng đĩa, những lý do đó giúp bạn đánh giá lại bố cục bằng bằng chứng thay vì chia thêm phân vùng theo thói quen.