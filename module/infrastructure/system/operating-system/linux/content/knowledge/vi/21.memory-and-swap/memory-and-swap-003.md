# Tạo swapfile, swap partition và bật swap lâu dài

Một máy Ubuntu có dòng “Swap” trong `free -h` chưa chắc đã có cấu hình swap dùng được sau lần khởi động tiếp theo. Ngược lại, một dòng trong `/etc/fstab` cũng chưa chứng minh kernel đang sử dụng vùng swap đó. Quản trị swap cần theo dõi cả tài nguyên trên đĩa, trạng thái hiện tại và đường đi khi hệ thống khởi động.

Bài học thuộc chương **Bộ nhớ và swap**, hướng đến công việc cài đặt, quản trị và chẩn đoán Linux trên máy trạm hoặc máy chủ Ubuntu. Bạn sẽ tạo một swapfile nhỏ trong môi trường thực hành, hiểu quy trình tương ứng với phân vùng swap, ghi cấu hình bền vững và thu thập bằng chứng để biết phần nào đã kiểm chứng.

## Mục tiêu và môi trường thực hành

Sau bài này, bạn có thể:

- Chọn swapfile hoặc phân vùng swap dựa trên bố trí lưu trữ và yêu cầu vận hành.
- Kiểm kê swap hiện có, xác định filesystem chứa tệp và nhận diện thiết bị trước khi ghi.
- Tách thao tác cấp phát, `mkswap`, `swapon` và khai báo khởi động.
- Cấu hình nguồn swap đúng dạng trong `/etc/fstab`.
- Kiểm tra cấu hình, trạng thái runtime và kết quả sau một lần boot có kế hoạch.
- Gỡ vùng swap thực hành mà không vô tình tắt hoặc xóa vùng khác.

Các lệnh trong bài dành cho **máy ảo Ubuntu có systemd**, tài khoản có `sudo` và quyền quản trị môi trường thử nghiệm. Đây là lệnh minh họa để bạn thực hiện trên máy Linux phù hợp; bài học không yêu cầu chạy chúng trên máy đang đọc tài liệu.

Ví dụ chính có các giả định được kiểm tra trước khi sử dụng:

| Dữ kiện của bài thực hành | Giá trị |
|---|---|
| Nguồn swap mới | `/var/lib/swap-lab/swapfile` |
| Thư mục chứa | Tạo mới, do root sở hữu, quyền `0700` |
| Kích thước tệp | 512 MiB, tức 536.870.912 byte |
| Filesystem chứa tệp | ext4 cục bộ, đang ghi được |
| Swap có sẵn | Giữ nguyên |
| Yêu cầu ngủ đông | Không nằm trong bài thực hành |
| Thử khởi động lại | Chỉ thực hiện khi đã có lịch và đường khôi phục |

512 MiB là kích thước phục vụ học quy trình, không phải khuyến nghị dung lượng cho mọi máy. Nếu không đáp ứng được các giả định, dừng nhánh tạo tệp và chọn môi trường khác. Đặc biệt, không áp dụng nguyên xi nhánh ext4 cho Btrfs, filesystem mạng, tmpfs hoặc lớp filesystem của container.

## 1. Năm trạng thái cần phân biệt

Hãy xem một vùng swap như một tài nguyên đi qua năm mốc:

```text
Có chỗ lưu trữ dành riêng
          |
          v
Có cấu trúc swap hợp lệ
          |
          v
Được kernel kích hoạt ở phiên hiện tại
          |
          v
Có cấu hình để được tìm và kích hoạt khi boot
          |
          v
Đã quan sát nó hoạt động sau một lần boot mới
```

`mkswap` ghi cấu trúc nhận diện swap vào nguồn được chỉ định; `swapon` đưa nguồn đó vào sử dụng. Không chạy lại `mkswap` chỉ vì muốn “bật lại” swap: đây là thao tác ghi metadata và có thể làm mất khả năng nhận diện dữ liệu cũ. [Tài liệu mkswap](https://man7.org/linux/man-pages/man8/mkswap.8.html).

Trong quy trình của bài:

| Mốc | Thao tác chính | Bằng chứng cần giữ |
|---|---|---|
| Chuẩn bị | Tạo tệp mới hoặc nhận một phân vùng được cấp riêng | Đúng đường dẫn, đúng dung lượng, đúng quyền sở hữu |
| Khởi tạo | `mkswap` trên nguồn đã xác minh | Lệnh thành công, thông tin nguồn sau khởi tạo |
| Kích hoạt | `swapon` trên chính nguồn đó | Nguồn xuất hiện trong danh sách swap đang hoạt động |
| Duy trì | Ghi một mục phù hợp vào `/etc/fstab` | Đúng nguồn, đúng trường, không bị khai báo trùng |
| Kiểm chứng boot | Kiểm tra ở lần khởi động sau | Boot mới được xác nhận và nguồn swap thực sự hoạt động |

Với swap đã được khởi tạo hợp lệ, các lần boot thông thường đi từ cấu hình đến kích hoạt. Không có bước “format lại swap” ở mỗi lần khởi động.

Swap cung cấp thêm nơi lưu các trang bộ nhớ có thể được đẩy ra khỏi RAM; nó không biến ổ đĩa thành RAM có cùng độ trễ. Đừng dùng việc thêm swap để kết luận đã sửa xong ứng dụng rò rỉ bộ nhớ hoặc bảo đảm mọi tình huống hết bộ nhớ đều được tránh. Khi chọn dung lượng cho hệ thống thật, cần xem tải, độ trễ cho phép, RAM, dung lượng lưu trữ, giới hạn của dịch vụ và yêu cầu hibernation.

## 2. Kiểm kê trước khi thay đổi

Chạy nhóm lệnh đọc trạng thái sau:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
free -h
cat /proc/swaps
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
```

Nếu một cột chưa được phiên bản công cụ trên máy hỗ trợ, đọc `swapon --help` hoặc `lsblk --help` rồi chọn cột có sẵn; không đổi dữ liệu trên đĩa để làm cho đầu ra “giống bài”. Các trang hướng dẫn trực tuyến có thể mô tả phiên bản mới hơn phiên bản Ubuntu đang dùng.

Ví dụ giả định:

```text
NAME       TYPE SIZE USED PRIO
/swap.img  file   2G   0B   -2
```

Diễn giải trong bài toán thực hành: máy đã có một swapfile đang hoạt động. Nguồn mới sẽ là một dòng bổ sung; không được đổi tên `/swap.img` thành đường dẫn trong bài, không khởi tạo lại nó và không xóa nó.

Trên máy khác, bạn có thể thấy phân vùng, thiết bị `/dev/mapper/...` hoặc `/dev/zram...`. Ghi nhận cấu hình có thật trước khi chọn thao tác tiếp theo. Nguồn do một dịch vụ quản lý có thể cần được sửa thông qua chính dịch vụ đó; việc không thấy nó trong fstab chưa đủ để xem nó là cấu hình thừa.

### Đọc đúng bằng chứng bộ nhớ

`free` tổng hợp dữ liệu RAM và swap từ `/proc/meminfo`. Cột `available` của RAM là một ước lượng phục vụ đánh giá khả năng cấp phát, còn `free` chỉ phản ánh phần đang không dùng theo định nghĩa tương ứng. Đừng coi một ảnh chụp có `Swap used = 0` là bảo đảm cho thao tác tắt swap về sau. [Tài liệu free](https://man7.org/linux/man-pages/man1/free.1.html).

Khi ghi biên bản thực hành, chép lại danh sách các nguồn đang hoạt động, tên nguồn định tạo và thời điểm quan sát. Mục tiêu là trả lời được: “Dòng nào có từ trước, dòng nào do mình vừa thêm?”. Không cần ép máy dùng swap để có một số `USED` khác 0.

### Xác định nơi sẽ chứa swapfile

Đường dẫn trong ví dụ chưa tồn tại, nên bắt đầu từ thư mục cha đã có:

```bash
findmnt --target /var/lib --output TARGET,SOURCE,FSTYPE,OPTIONS
df -h /var/lib
ls -ld /var /var/lib
```

`findmnt --target` tìm filesystem chứa đường dẫn; đường dẫn đưa vào không nhất thiết là một mount point riêng. Khi cần hỏi “đây có đúng là mount point không?”, dùng `--mountpoint` với ý nghĩa khác. [Tài liệu findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Chỉ tiếp tục ví dụ chính nếu:

- Đầu ra chỉ đến đúng filesystem ext4 cục bộ bạn được phép sử dụng.
- Filesystem đang ghi được và còn đủ chỗ cho tệp cùng phần dung lượng vận hành dự phòng.
- Các thư mục cha là thư mục quản trị tin cậy; người dùng thường không thể thay thế đường dẫn.
- Thư mục đích không thuộc cơ chế mã hóa tệp fscrypt; xem phân biệt các lớp mã hóa ở mục 9.
- Đây là môi trường thử nghiệm được cấp quyền cho thay đổi này.
- Bạn đã lưu thông tin swap ban đầu để so sánh.

Ví dụ, nếu filesystem chỉ còn khoảng 550 MiB trống, việc tệp 512 MiB “vừa khít” không phải lý do để tiếp tục. Hệ thống còn cần dung lượng cho log và các thao tác khác. Ngưỡng dự phòng cụ thể thuộc kế hoạch vận hành; bài không đặt một tỷ lệ dùng chung cho mọi máy.

## 3. Chọn swapfile hay swap partition

| Tiêu chí | Swapfile | Phân vùng swap |
|---|---|---|
| Nơi dành dung lượng | Một tệp trên filesystem phù hợp | Một phân vùng block được cấp riêng |
| Thêm trong hệ thống đã cài | Thường thuận tiện nếu còn dung lượng | Cần sẵn phân vùng phù hợp hoặc kế hoạch phân vùng riêng |
| Ràng buộc chính | Cách cấp phát và khả năng hỗ trợ của filesystem | Nhận diện đúng phân vùng và tránh đè dữ liệu |
| Định danh trong bài | Đường dẫn tuyệt đối của tệp | UUID swap thực tế của phân vùng |
| Thay đổi kích thước | Thực hiện khi đã tắt an toàn; thường tạo nguồn mới | Có thể liên quan bố trí phân vùng và các vùng lân cận |
| Quan hệ với boot | Filesystem chứa tệp phải sẵn sàng | Thiết bị, lớp mã hóa nếu có phải sẵn sàng |

Không cần tạo cả hai để hoàn thành bài. Nhánh swapfile là bài thực hành chính; nhánh phân vùng giúp bạn hiểu trường hợp quản trị khác. Tự tạo hoặc thay đổi bảng phân vùng nằm ngoài phạm vi thao tác của bài này.

Quyết định cho môi trường sản xuất còn cần tính đến mã hóa, khả năng khôi phục, giới hạn I/O và công cụ quản lý cấu hình. Nếu mục tiêu là sửa lỗi hibernation, phải xác định thêm cơ chế resume trước khi chọn nguồn swap.

## 4. Tạo một swapfile mới trên ext4

Thực hiện từng bước và đọc kết quả trước khi sang bước tiếp theo. Các khối lệnh trong mục này không phải một script để dán chạy liền. Nếu một bước thất bại, giữ nguyên hiện trạng và xử lý nguyên nhân; không tiếp tục `mkswap` hoặc `swapon` trên một tệp chưa đạt điều kiện.

### Bước 1: Tạo thư mục riêng, không nhận nhầm thư mục cũ

Sau khi hoàn tất kiểm tra ở mục 2, tạo đúng thư mục thực hành:

```bash
sudo mkdir -m 0700 -- /var/lib/swap-lab
```

Lệnh phải tạo thành công một thư mục mới. Nếu báo đã tồn tại, dừng lại để xác định nguồn gốc thư mục; không thêm `-p`, không xóa đường dẫn cũ để ép lệnh thành công và không sử dụng một tệp swap không rõ chủ sở hữu.

Chỉ khi thư mục vừa được tạo thành công, đặt và kiểm tra quyền sở hữu:

```bash
sudo chown root:root -- /var/lib/swap-lab
sudo stat -c '%F %U:%G %a %n' /var/lib/swap-lab
findmnt --target /var/lib/swap-lab --output TARGET,SOURCE,FSTYPE,OPTIONS
df -h /var/lib/swap-lab
```

Kết quả cần cho thấy đây là thư mục root sở hữu, quyền `700`, nằm trên ext4 đã chọn và còn dung lượng thích hợp. Kiểm tra lại sau khi tạo giúp bạn không dựa hoàn toàn vào suy đoán từ tên đường dẫn.

### Bước 2: Cấp phát tệp mới 512 MiB

Dùng lệnh sau trên đúng môi trường ext4 đã xác minh:

```bash
sudo sh -c 'umask 077; exec dd if=/dev/zero of=/var/lib/swap-lab/swapfile bs=1M count=512 conv=excl,fsync status=progress'
```

Lựa chọn trong ví dụ có chủ đích:

- `if=/dev/zero` cung cấp các byte 0; `of=...` là tệp đầu ra cần tạo.
- `bs=1M count=512` ghi 512 khối, mỗi khối 1.048.576 byte.
- `conv=excl` làm lệnh thất bại nếu tệp đầu ra đã tồn tại.
- `conv=fsync` yêu cầu đồng bộ dữ liệu và metadata trước khi hoàn tất.
- `umask 077` hạn chế quyền ngay từ lúc tạo, thay vì đợi đến sau khi tệp đã được ghi.

Các toán hạng `dd` và hậu tố kích thước ở đây theo GNU coreutils trên Ubuntu. `of=` là tham số phải kiểm tra kỹ: thay bằng tên thiết bị block sẽ chuyển thao tác ghi sang thiết bị đó. [Tài liệu dd](https://man7.org/linux/man-pages/man1/dd.1.html).

Nếu lệnh hết chỗ hoặc bị ngắt, có thể đã xuất hiện tệp chưa đủ kích thước. Tệp đó chưa sẵn sàng làm swap. Không chạy tiếp để “xem có dùng được không”. Trước khi dọn hoặc làm lại, kiểm tra nó chưa hoạt động trong danh sách swap và đúng là tệp vừa tạo ở bài này.

### Bước 3: Kiểm tra tệp, dung lượng và quyền

Sau khi `dd` hoàn tất thành công:

```bash
sudo chmod 0600 -- /var/lib/swap-lab/swapfile
sudo stat -c '%F %u:%g %a %s %h %n' /var/lib/swap-lab/swapfile
sudo du -h -- /var/lib/swap-lab/swapfile
```

Đọc các trường của `stat` theo thứ tự đã yêu cầu:

| Trường | Điều cần xác nhận |
|---|---|
| Loại tệp | Tệp thông thường, không phải symlink hay thư mục |
| UID:GID | `0:0` trong môi trường bài này |
| Quyền | `600`, chỉ root đọc và ghi |
| Kích thước byte | `536870912` |
| Số hard link | `1` |
| Tên | Đúng `/var/lib/swap-lab/swapfile` |

`du` cho thêm góc nhìn về dung lượng được cấp phát, còn kích thước logic do `stat` báo là 512 MiB. Hai số này là bằng chứng hỗ trợ kiểm tra, không thay thế được điều kiện hỗ trợ swapfile của filesystem. Đừng suy luận rằng mọi tệp có dung lượng nhìn đúng đều được kernel chấp nhận.

Một tệp tạo bằng cách kéo dài kích thước có thể có “lỗ” chưa được cấp phát. Vì vậy bài không dùng `truncate -s 512M`. Khả năng dùng tệp do `fallocate` tạo cũng phụ thuộc filesystem và phiên bản; nhánh ext4 này chọn cách ghi đầy bằng `dd`. [Ghi chú về swapfile trong swapon](https://man7.org/linux/man-pages/man8/swapon.8.html).

### Bước 4: Khởi tạo cấu trúc swap một lần

Khi đã xác nhận tệp mới, đúng kích thước và chưa là swap hoạt động:

```bash
sudo mkswap /var/lib/swap-lab/swapfile
```

Lệnh phải hoàn tất thành công. Bạn có thể thấy thông tin phiên bản cấu trúc swap, dung lượng sử dụng được và một UUID. Dung lượng swap sử dụng được có thể nhỏ hơn kích thước tệp một chút do phần dành cho cấu trúc quản lý; không yêu cầu con số đầu ra bằng đúng 536.870.912 byte.

UUID được in ở đây không phải lý do để tự đổi nguồn fstab của swapfile sang `UUID=...`. Với tệp, bài sẽ ghi đường dẫn tuyệt đối đã kiểm soát. Giữ nguyên nguồn tệp để đối chiếu xuyên suốt quy trình.

Nếu `mkswap` cảnh báo loại tệp, quyền hoặc phát hiện cấu trúc bất ngờ, dừng lại và kiểm tra. Không thêm tùy chọn `--force` để vượt qua cảnh báo.

### Bước 5: Kích hoạt ở phiên hiện tại

Chỉ sau khi khởi tạo thành công:

```bash
sudo swapon /var/lib/swap-lab/swapfile
```

Sau đó kiểm tra trạng thái:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
free -h
```

Điều cần thấy là một dòng nguồn mới tương ứng với tệp vừa tạo và các nguồn có từ trước vẫn hiện diện. Cột `USED` của tệp mới có thể bằng 0; điều này không làm mất giá trị bằng chứng rằng nguồn đã được kích hoạt.

Không dùng một chương trình cấp phát RAM lớn để ép cột `USED` tăng. Bài thực hành đánh giá thao tác quản trị bằng trạng thái nguồn, không thử khả năng chịu hết bộ nhớ của máy.

Nếu kích hoạt thất bại, ghi lại thông báo và đọc log ở thời điểm tương ứng:

```bash
sudo journalctl -k -b --since "-10 min" --no-pager
```

Không khởi tạo lại tệp một cách mặc định. Trước tiên phân biệt lỗi đường dẫn, filesystem, quyền thực thi đặc quyền, cấu trúc swap và tệp đã hoạt động.

## 5. Nhánh phân vùng swap được cấp sẵn

Nhánh này dành cho trường hợp quản trị viên đã được cấp **một phân vùng riêng, không chứa dữ liệu cần giữ**, dùng cho swap. Bài không hướng dẫn xóa, thu nhỏ hay tạo lại bảng phân vùng.

`/dev/vdb` và `/dev/vdb1` dưới đây là tên của **máy ảo minh họa**. Không suy ra thiết bị của máy bạn từ tên này. Một máy khác có thể dùng tên SATA, NVMe, virtio hoặc device mapper; tên gần giống nhau không chứng minh cùng mục đích sử dụng.

### Nhận diện từ ổ cha đến phân vùng con

Trong máy minh họa, bắt đầu bằng lệnh chỉ đọc:

```bash
lsblk -o NAME,PATH,TYPE,SIZE,MODEL,SERIAL /dev/vdb
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS /dev/vdb
swapon --show=NAME,TYPE,SIZE,USED,PRIO
sudo wipefs /dev/vdb1
sudo blkid -p /dev/vdb1
```

Dùng `lsblk` để đối chiếu quan hệ ổ và phân vùng, dung lượng, model/serial nếu được hypervisor cung cấp. Cột mount point trống không chứng minh nguồn không bị LVM, RAID hoặc lớp mã hóa sử dụng. Cần xét cả cây thiết bị và hồ sơ cấp phát. [Tài liệu lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Trong khối trên, `wipefs` không có tùy chọn xóa: nó chỉ liệt kê chữ ký nhận diện thấy được. Không thêm `-a` hoặc `--all`; các tùy chọn đó chuyển sang xóa chữ ký. [Tài liệu wipefs](https://man7.org/linux/man-pages/man8/wipefs.8.html).

`blkid -p` thăm dò nội dung thiết bị. Đầu ra rỗng hoặc không phát hiện chữ ký không phải chứng nhận phân vùng không có dữ liệu; nó chỉ nói công cụ không nhận diện được cấu trúc tương ứng trong lần kiểm tra đó. [Tài liệu blkid](https://man7.org/linux/man-pages/man8/blkid.8.html).

Trước khi có lệnh ghi, phải trả lời được cả bốn câu:

1. Thiết bị vật lý hoặc đĩa ảo cha có đúng với tài nguyên đã được giao không?
2. Đường dẫn là phân vùng được giao, không phải toàn ổ hay phân vùng hệ thống?
3. Có cấu trúc, mount, swap hoạt động, LVM, RAID, mapping mã hóa hoặc dịch vụ nào còn dùng nó không?
4. Dữ liệu hiện có đã được xác định là có thể loại bỏ, thay vì chỉ “trông có vẻ trống”, hay chưa?

Nếu một câu chưa rõ, không thực hiện khởi tạo. Khi thấy chữ ký ext4, LVM hoặc RAID mà kế hoạch không đề cập, đây là dấu hiệu cần đối chiếu lại việc cấp phát; không phải lời mời chạy lệnh xóa chữ ký.

### Khởi tạo và kích hoạt đúng phân vùng

Chỉ trong máy minh họa đã xác nhận `/dev/vdb1` là phân vùng được cấp riêng, các thao tác tương ứng là:

```bash
sudo mkswap /dev/vdb1
```

Sau khi lệnh trên thành công, đọc lại thông tin:

```bash
sudo blkid -p /dev/vdb1
```

Ghi nhận UUID swap mới từ chính thiết bị này và xác nhận loại nhận diện là `swap`. Không dùng UUID của filesystem đã bị thay thế, UUID của ổ cha hoặc PARTUUID rồi gọi chúng là cùng một loại định danh.

Tiếp theo, kích hoạt:

```bash
sudo swapon /dev/vdb1
```

Rồi đối chiếu:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS /dev/vdb
```

Khi ghi cấu hình lâu dài, nguồn trong fstab của nhánh này sẽ dùng `UUID=` với UUID swap vừa đọc. Nếu bạn chỉ thực hành nhánh swapfile, bỏ qua các lệnh ghi của nhánh phân vùng.

## 6. Khai báo swap lâu dài trong /etc/fstab

Mục tiêu ở bước này là lưu cách tìm nguồn swap cho các lần khởi động sau. Kích hoạt thành công ở mục trước vẫn là một bằng chứng cần giữ, nhưng chưa thay thế cấu hình lâu dài.

### Sao lưu và sửa đúng một mục

Đọc nội dung hiện tại để biết đã có khai báo nào cho nguồn đang làm:

```bash
sudo cat /etc/fstab
```

Đối chiếu theo nguồn thực tế, không chỉ tìm chuỗi tên. Một phân vùng có thể được khai báo bằng UUID trong khi danh sách runtime hiển thị đường dẫn thiết bị; đó có thể là cùng một nguồn. Không thêm hai mục chỉ vì hai cách viết nhìn khác nhau.

Chọn một tên bản sao chưa được dùng. Với tên minh họa dưới đây, kiểm tra trước:

```bash
sudo ls -l /etc/fstab.before-swap-lab
```

Chỉ khi đã xác định đường dẫn bản sao này chưa tồn tại, tạo bản sao:

```bash
sudo cp -a --no-clobber -- /etc/fstab /etc/fstab.before-swap-lab
sudo ls -l /etc/fstab.before-swap-lab
```

Nếu bản sao cũ đã tồn tại, giữ nó và chọn một tên mới phù hợp. Không coi việc `cp --no-clobber` bỏ qua tệp cũ là đã tạo bản sao mới của cấu hình hiện tại. Bản sao cần phản ánh đúng thời điểm trước lần sửa đang thực hiện.

Mở bằng trình soạn thảo dành cho thao tác quản trị:

```bash
sudoedit /etc/fstab
```

Sửa hoặc thêm **đúng một dòng cho nguồn mới**. Giữ các dòng không liên quan. Không lặp một lệnh nối cuối tệp nhiều lần, vì mỗi lần chạy lại có thể tạo thêm khai báo trùng.

### Dòng dành cho swapfile

Với tệp của bài thực hành:

```fstab
/var/lib/swap-lab/swapfile none swap defaults 0 0
```

Dòng này dùng đường dẫn tuyệt đối. `none` là trường đích theo quy ước cho swap; không tạo mount point hay thư mục `/swap` để “mount swap”.

### Dòng dành cho phân vùng swap

Với nhánh phân vùng, dùng UUID swap thực tế đã đọc sau `mkswap`. Mẫu dưới đây là cấu trúc minh họa, **phải thay phần giữ chỗ**, không chép nguyên văn vào cấu hình:

```text
UUID=<UUID-swap-thực-tế> none swap defaults 0 0
```

Định danh dựa trên UUID giúp tránh phụ thuộc thứ tự đặt tên thiết bị như `/dev/vdb1`. Tuy nhiên, vẫn phải đối chiếu UUID đúng nguồn; một bản sao ổ đĩa có thể dẫn đến định danh trùng và cần được xử lý trong kế hoạch lưu trữ. [Định dạng và định danh trong fstab](https://man7.org/linux/man-pages/man5/fstab.5.html).

Hai số `0 0` là cách viết sáu trường thường dùng cho mục swap, không phải yêu cầu chạy kiểm tra filesystem ext4 trên vùng swap.

### Lựa chọn defaults, noauto và nofail

Đối với bài thực hành muốn tự kích hoạt sau boot, giữ `defaults` là đủ. Không cần thêm các tùy chọn tối ưu hóa để hoàn thành quy trình.

Trên hệ thống dùng systemd, `noauto` bỏ việc kéo swap vào quá trình boot thông thường, còn `nofail` cho phép boot tiếp khi vùng đó không được kích hoạt thành công. Các tùy chọn này thay đổi chính sách phụ thuộc; chúng không sửa đường dẫn sai hoặc làm xuất hiện một thiết bị đã mất. [Tùy chọn fstab trong systemd.swap](https://www.freedesktop.org/software/systemd/man/latest/systemd.swap.html).

Ví dụ, nếu mục tiêu bài toán là “nguồn này phải sẵn sàng sau boot”, việc thêm `nofail` để máy không hiện lỗi rồi ngừng kiểm tra sẽ che mất mục tiêu cần chứng minh. Nếu swap chỉ là tài nguyên bổ sung có thể vắng mặt, `nofail` có thể là quyết định vận hành phù hợp sau khi đã cân nhắc tác động.

### Filesystem chứa swapfile phải sẵn sàng

Đường dẫn tuyệt đối không đủ nếu filesystem chứa đường dẫn chưa sẵn sàng. Chẳng hạn, tệp được tạo dưới `/data` khi đó là một mount riêng phải vẫn nằm trên đúng mount ấy ở lần boot sau; nếu mount bị thiếu, cùng tên thư mục có thể trỏ vào filesystem bên dưới.

systemd tạo phụ thuộc tương ứng với thiết bị hoặc mount chứa swap, và chuyển các mục fstab thành unit khi boot hoặc khi nạp lại cấu hình. [Phụ thuộc của swap unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.swap.html).

Vì vậy bài chọn filesystem cục bộ đã quản lý rõ. Không chuyển tệp sang ổ tháo rời hoặc filesystem mạng chỉ để tận dụng dung lượng mà chưa thiết kế lại đường đi lúc boot.

## 7. Kiểm tra cấu hình trước khi tính đến reboot

Sau khi lưu, đọc lại mục mới cùng phần xung quanh trong fstab. Xác nhận không có dấu ngoặc nhọn giữ chỗ, đường dẫn gõ nhầm hoặc mục trùng.

Chạy kiểm tra bảng cấu hình:

```bash
sudo findmnt --verify --verbose
```

Lệnh này phục vụ kiểm tra cú pháp và khả năng sử dụng các mục trong fstab; nó không phải một lần thử đầy đủ cho mọi phụ thuộc boot hoặc bằng chứng rằng swap đã hoạt động. Đọc cả cảnh báo và lỗi, kể cả khi chúng liên quan mục cũ, trước khi quyết định khởi động lại. [Chế độ verify của findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Sau khi đã sửa xong các vấn đề liên quan:

```bash
sudo systemctl daemon-reload
```

Nạp lại cấu hình không đồng nghĩa với đã kích hoạt một nguồn mới, và cũng không tự chứng minh tùy chọn của nguồn đang hoạt động đã được áp dụng lại.

### Kiểm tra runtime và phạm vi của swapon -a

Nếu nguồn mới đã hoạt động từ bước trước, đọc trạng thái:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
systemctl list-units --type=swap --all --no-pager
```

Đối chiếu nguồn, không yêu cầu tên unit systemd nhìn giống nguyên văn đường dẫn: ký tự trong đường dẫn có thể được escape để tạo tên unit.

Trong bảo trì, `swapon -a` đọc các mục swap được chọn từ fstab và có phạm vi rộng hơn một nguồn. Chỉ sử dụng sau khi đã rà soát **tất cả** các mục swap có thể được kích hoạt:

```bash
sudo swapon -a
```

Đây là thao tác thay đổi trạng thái, không phải lệnh kiểm tra chỉ đọc. Nếu cấu hình có các nguồn khác đang cố ý tắt, không chạy nó để thử riêng tệp của bài. Kích hoạt có đích `swapon /đường/dẫn` giữ phạm vi rõ hơn; khi cần thử lại tùy chọn từ fstab, lập kế hoạch riêng cho đúng mục đó.

`mount -a` xử lý việc mount filesystem; không dùng kết quả của nó để kết luận swap đã được bật. Bằng chứng runtime cuối cùng trong bài vẫn là nguồn cần kiểm tra có mặt trong danh sách swap đang hoạt động.

### Có cần tắt rồi bật lại ngay để kiểm tra không?

Không cần thực hiện một vòng tắt swap chỉ để làm cho bài có thêm lệnh. Trên máy đang chạy tải, việc tắt nguồn swap có thể cần chuyển các trang đang lưu về nơi khác và gây áp lực bộ nhớ. Bạn có thể xác minh cấu hình tĩnh cùng trạng thái hiện tại trước, rồi kiểm chứng đường đi boot trong một cửa sổ bảo trì phù hợp.

Nếu cần kiểm tra một thay đổi tùy chọn kích hoạt, chẳng hạn priority, phải đánh giá lại khả năng tắt nguồn đó và thực hiện trên đúng nguồn. Không suy ra rằng chỉnh một dòng fstab sẽ ngay lập tức đổi các thuộc tính của vùng swap đang hoạt động.

## 8. Kiểm chứng sau một lần khởi động có kế hoạch

Đừng khởi động lại máy chủ đang phục vụ chỉ vì bài có mục này. Bước boot cần có quyền thực hiện, thời điểm phù hợp và đường vào console hoặc cơ chế khôi phục nếu cấu hình lưu trữ có vấn đề.

Trước lần reboot được phê duyệt, lưu thông tin boot hiện tại và nguồn swap:

```bash
cat /proc/sys/kernel/random/boot_id
uptime -s
swapon --show=NAME,TYPE,SIZE,USED,PRIO
```

Sau khi máy đã boot và bạn đăng nhập lại, chạy lại:

```bash
cat /proc/sys/kernel/random/boot_id
uptime -s
swapon --show=NAME,TYPE,SIZE,USED,PRIO
systemctl list-units --type=swap --all --no-pager
```

Với nhánh swapfile, thêm kiểm tra nơi chứa tệp:

```bash
findmnt --target /var/lib/swap-lab/swapfile --output TARGET,SOURCE,FSTYPE,OPTIONS
sudo stat -c '%F %u:%g %a %s %n' /var/lib/swap-lab/swapfile
```

Đánh giá kết quả theo ba câu hỏi:

1. `boot_id` đã khác và thời điểm boot có đúng với lần kiểm tra mới không?
2. Nguồn swap của bài có xuất hiện, các nguồn cần giữ có còn hoạt động không?
3. Tệp hoặc thiết bị đó có đúng nguồn dự kiến, thay vì chỉ trùng tên đường dẫn?

Nếu không có nguồn cần tìm, đọc log của **boot hiện tại**:

```bash
sudo journalctl -b --no-pager
sudo journalctl -k -b --no-pager
```

Có thể lọc hoặc tìm theo tên đường dẫn, UUID và swap unit tương ứng khi đã xác định chúng. Lấy bối cảnh quanh thông báo lỗi để phân biệt lỗi mount, thiết bị vắng mặt và lỗi kích hoạt swap.

Nếu chưa được phép reboot, ghi nhận đúng mức kiểm chứng:

> Đã tạo và kích hoạt nguồn ở phiên hiện tại; đã lưu và kiểm tra cấu hình fstab. Chưa xác minh sau một lần boot mới.

Đó là báo cáo đầy đủ về phần đã làm. Chỉ đổi sang “đã kiểm chứng sau boot” khi bạn có bằng chứng của lần boot mới và nguồn cần tìm.

## 9. Những trường hợp cần quy trình riêng

### Btrfs: cùng là tệp nhưng điều kiện khác ext4

Swapfile trên Btrfs cần không có lỗ, NODATACOW, không nén và cách bố trí extent phù hợp. Subvolume có swapfile hoạt động bị hạn chế snapshot; việc bảo trì filesystem cũng bị ảnh hưởng. Công cụ `btrfs filesystem mkswapfile` có từ **btrfs-progs 6.1**, khác với mốc kernel bắt đầu hỗ trợ swapfile Btrfs. Kiểm tra phiên bản và tài liệu đúng máy trước khi dùng. [Swapfile trong tài liệu Btrfs](https://btrfs.readthedocs.io/en/latest/Swapfile.html).

Vì các điều kiện đó, việc thay chữ “ext4” bằng “btrfs” trong biên bản không làm cho nhánh `dd` ở trên trở thành một hướng dẫn Btrfs hoàn chỉnh. Nếu hệ thống dùng Btrfs, chọn bài thực hành ext4 khác hoặc lập quy trình riêng có xét subvolume và chính sách snapshot.

Các phiên bản util-linux mới có thêm khả năng tạo tệp qua `mkswap --file`; không giả định Ubuntu đang dùng đã có tùy chọn ấy. Phần thực hành của bài cố ý không phụ thuộc vào tính năng này.

### Mã hóa: quyền 0600 không thay thế bảo vệ dữ liệu trên đĩa

Swap có thể chứa nội dung bộ nhớ của ứng dụng, kể cả dữ liệu nhạy cảm. `0600` hạn chế việc đọc tệp thông qua quyền truy cập của hệ thống đang chạy; nó không tự mã hóa các byte lưu trên thiết bị.

Cần phân biệt hai lớp:

| Bố trí | Điều cần hiểu trước khi cấu hình swap |
|---|---|
| ext4 thông thường nằm trên thiết bị block được mã hóa | Dữ liệu đi qua lớp mã hóa block đó; lớp thiết bị phải được mở đúng lúc |
| Một tệp/thư mục được mã hóa ở cấp filesystem bằng fscrypt | Không áp dụng trực tiếp nhánh swapfile thông thường của bài |
| Phân vùng swap riêng chưa mã hóa | Không tự được bảo vệ chỉ vì phân vùng root có mã hóa |
| Swap có mapping mã hóa do cấu hình hệ thống quản lý | Phải xét cả tạo mapping, khóa, thứ tự boot và cơ chế quản lý hiện có |

dm-crypt cung cấp mã hóa ở lớp block. Một swapfile thường trên ext4 nằm trên lớp block ấy khác với một tệp được mã hóa riêng bằng fscrypt. [Tài liệu dm-crypt](https://docs.kernel.org/admin-guide/device-mapper/dm-crypt.html).

Tài liệu fscrypt nêu rõ tệp đã mã hóa bằng cơ chế này không dùng trực tiếp làm swapfile. Nếu thư mục đích thuộc trường hợp đó hoặc bạn chưa xác định được kiểu mã hóa, dừng nhánh tạo tệp và làm rõ bố trí trước. [Giới hạn truy cập của fscrypt](https://docs.kernel.org/filesystems/fscrypt.html#access-semantics).

Bài không thêm `discard` vào tùy chọn mẫu. Hiệu quả, khả năng hỗ trợ và tác động của discard cần được xét trong cấu hình thiết bị cụ thể, thay vì trở thành một phần bắt buộc khi mới tạo swap.

### Hibernation: cần thêm cấu hình resume

Hibernation lưu trạng thái để tiếp tục sau khi tắt máy; tạo swap dùng cho paging thông thường chưa chứng minh máy đã có thể ngủ đông.

Với swapfile, cơ chế resume cần xác định thiết bị chứa tệp và vị trí header, thường liên quan `resume_offset`. Xóa rồi tạo lại tệp có thể làm vị trí thay đổi. Vì vậy giữ nguyên đường dẫn không đủ để giữ cấu hình resume hợp lệ. [Tài liệu kernel về swapfile và hibernation](https://docs.kernel.org/power/swsusp-and-swap-files.html).

Nếu yêu cầu công việc có hibernation, cần một kế hoạch riêng cho dung lượng khả dụng, cơ chế mã hóa/khóa, initramfs và cấu hình resume của bản Ubuntu đang dùng. Không thử ngủ đông chỉ để xác minh bài tạo swap này.

### Nhiều nguồn swap và priority

Trong bài, giữ ưu tiên mặc định để quan sát thêm một nguồn mà không tự đặt chính sách I/O mới.

Khi có yêu cầu thiết kế nhiều nguồn, ưu tiên số lớn hơn được sử dụng trước ưu tiên nhỏ hơn. Có thể khai báo `pri=` trong tùy chọn của nguồn, nhưng phải xét cả những nguồn khác và thời điểm áp dụng. Ưu tiên bằng nhau cũng không nên được mô tả như một bảo đảm về thông lượng hoặc thời gian đáp ứng. [Cơ chế ưu tiên swap của kernel](https://man7.org/linux/man-pages/man2/swapon.2.html).

Không thêm `pri=100` vào mọi dòng chỉ vì thấy nó trong một ví dụ. Ưu tiên là quyết định phân bổ giữa nguồn, không làm một thiết bị chậm trở thành thiết bị nhanh.

## 10. Chẩn đoán theo mốc đang thất bại

Đặt câu hỏi “đã đến mốc nào?” trước khi sửa. Điều này tránh biến một lỗi cấu hình đường dẫn thành thao tác khởi tạo lại dữ liệu.

| Hiện tượng | Bằng chứng cần xem tiếp | Hướng xử lý phù hợp |
|---|---|---|
| `mkdir` báo đường dẫn đã tồn tại | Loại đối tượng, chủ sở hữu, lịch sử cấp phát | Dừng ví dụ mới; không nhận đối tượng cũ làm của mình |
| `dd` hết dung lượng hoặc bị ngắt | Dung lượng filesystem, kích thước tệp thực tế | Không khởi tạo swap trên tệp dở; xử lý dung lượng rồi lập lại bước tạo |
| `mkswap` thấy cấu trúc bất ngờ | Nguồn đang chỉ tới đâu, đã được ai dùng | Xác minh lại nguồn; không ép ghi |
| `swapon` báo không tìm thấy nguồn | Đường dẫn, mount chứa tệp, định danh thiết bị | Sửa nhận diện hoặc phụ thuộc sẵn sàng của nguồn |
| `swapon` báo `Invalid argument` | Loại filesystem, cách cấp phát, log kernel | Xác định điều kiện không được hỗ trợ; không tăng dung lượng theo phỏng đoán |
| `swapon` báo đã được sử dụng | Danh sách runtime và nguồn tương ứng | Đối chiếu vùng đang hoạt động; không khởi tạo lại |
| `swapon` báo `Operation not permitted` | Môi trường VM/container, đặc quyền và chính sách host | Dùng môi trường được cấp khả năng quản trị swap |
| Hoạt động trước reboot, mất sau reboot | fstab, boot hiện tại, swap unit, mount/device | Chẩn đoán nhánh boot thay vì mặc định cho là tệp hỏng |
| Có fstab nhưng runtime chưa có nguồn | Trạng thái kích hoạt và lỗi thực tế | Không lấy dòng cấu hình thay cho trạng thái |
| `swapoff` thất bại | Thông báo, tải bộ nhớ, danh sách swap sau lệnh | Giữ nguyên nguồn, hoãn gỡ và đánh giá lại khả năng thu hồi |

Một tài khoản root trong container có thể vẫn không có capability mà lời gọi quản trị swap cần. Thay đổi mode tệp sang `0777` không cấp capability cho container và còn làm quyền tệp rộng hơn. [Yêu cầu đặc quyền của swapon](https://man7.org/linux/man-pages/man2/swapon.2.html).

Với lỗi xuất hiện sau boot, đọc log của đúng boot cần chẩn đoán. Với lỗi đang lặp lại lúc kích hoạt, giữ thông báo ngay sau thao tác cùng các thông tin nhận diện nguồn. Không ghi đè cấu trúc swap để làm mất dấu vết trước khi hiểu nguyên nhân.

## 11. Gỡ swap thực hành an toàn

Tháo nguồn swap cần xử lý cả cấu hình lâu dài lẫn trạng thái hiện tại. Bỏ một dòng fstab không đồng nghĩa nguồn đang hoạt động đã được tắt; ngược lại, tắt nguồn hiện tại không ngăn nó quay lại ở lần boot sau nếu vẫn được cấu hình.

### Bước 1: Đánh giá thời điểm và nguồn cần gỡ

Đọc trạng thái ngay trước khi làm:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
free -h
```

Chỉ chọn nguồn thực hành bạn đã tạo. Nếu máy đang thiếu bộ nhớ, ứng dụng có tải tăng mạnh hoặc bạn không thể đảm bảo thao tác phù hợp, hoãn gỡ. `USED` nhỏ hoặc bằng 0 là một thông tin tại thời điểm đọc, không phải cam kết về mọi cấp phát có thể phát sinh trong lúc tắt swap.

### Bước 2: Loại bỏ đúng cấu hình lâu dài

Sao lưu fstab hiện tại theo cách ở mục 6, với tên bản sao mới. Sau đó:

```bash
sudoedit /etc/fstab
```

Xóa hoặc comment đúng dòng của `/var/lib/swap-lab/swapfile`. Với nhánh phân vùng, thao tác trên đúng mục UUID đã ghi. Giữ các mục swap gốc.

Kiểm tra và nạp lại sau khi sửa thành công:

```bash
sudo findmnt --verify --verbose
sudo systemctl daemon-reload
```

Nếu nguồn còn được quản lý bởi unit tự tạo hoặc công cụ khác, cần gỡ đúng cấu hình quản lý đó. Với bài thực hành chỉ có fstab, không tự tìm và xóa các unit của hệ thống.

### Bước 3: Tắt đúng nguồn, đọc kết quả

Khi đánh giá bộ nhớ cho phép, đối với tệp của bài:

```bash
sudo swapoff /var/lib/swap-lab/swapfile
```

Sau lệnh, kiểm tra lại:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
free -h
```

Nếu `swapoff` thất bại, nguồn có thể vẫn hoạt động. Giữ nguyên tệp, không di chuyển, thu nhỏ, xóa hoặc chạy lại `mkswap`. Thiếu bộ nhớ là một khả năng khiến thao tác tắt swap thất bại. [Trạng thái lỗi của swapoff](https://man7.org/linux/man-pages/man8/swapon.8.html#EXIT_STATUS).

Đừng dùng `swapoff -a` để dọn riêng bài này: phạm vi “tất cả” có thể tác động nguồn gốc của hệ thống. Cũng không ghép `swapoff` và `rm` thành một chuỗi để bỏ qua việc đọc kết quả.

Nếu phải hoãn việc gỡ sau khi đã bỏ mục fstab, ghi rõ nguồn còn hoạt động ở runtime nhưng không còn được cấu hình tự bật qua mục vừa bỏ. Quyết định phục hồi lại mục đó hay hoàn tất gỡ vào lần bảo trì khác phải phù hợp với kế hoạch của máy.

### Bước 4: Chỉ xóa tệp sau khi đã xác nhận không còn hoạt động

Chỉ khi lệnh tắt thành công, nguồn đã biến mất khỏi danh sách swap và tệp vẫn là đúng tệp thực hành, mới xóa:

```bash
sudo rm -- /var/lib/swap-lab/swapfile
```

Tiếp theo, nếu thư mục chỉ được tạo cho bài này và đang rỗng:

```bash
sudo rmdir -- /var/lib/swap-lab
```

`rmdir` sẽ từ chối thư mục không rỗng. Nếu bị từ chối, kiểm tra lý do; không đổi sang xóa đệ quy.

Với nhánh phân vùng, sau khi bỏ mục cấu hình và tắt đúng nguồn thành công, có thể để nguyên phân vùng chưa hoạt động cho quản trị viên tái sử dụng theo kế hoạch. Không cần xóa chữ ký hoặc bảng phân vùng để chứng minh đã tắt swap.

Cuối cùng, đối chiếu với danh sách ban đầu: nguồn thực hành đã được gỡ, các nguồn phải giữ vẫn có trạng thái dự kiến. Nếu có thay đổi khác so với ban đầu, điều tra thay vì cho rằng đó là hậu quả tất yếu của việc thêm swap.

## 12. Bài thực hành có kiểm soát

### Tình huống A: Thêm swapfile trên máy ảo ext4

Bạn quản trị một máy ảo Ubuntu dùng systemd. Máy đã có một nguồn swap hoạt động và bạn phải giữ nguồn đó. Filesystem chứa `/var/lib` là ext4 cục bộ, ghi được, có hơn 4 GiB trống và không dùng mã hóa tệp fscrypt tại đường dẫn dự kiến. Bạn được phép tạo thêm swapfile 512 MiB để thực hành.

Đường dẫn được chọn là `/var/lib/swap-lab/swapfile`. Trước khi bắt đầu, thư mục `/var/lib/swap-lab` chưa tồn tại. Bạn có quyền sửa fstab trong máy ảo, nhưng chưa được phép reboot ở giai đoạn đầu.

Thực hiện yêu cầu theo từng phần:

1. Thu thập bằng chứng về các nguồn swap ban đầu và filesystem sẽ chứa tệp.
2. Tạo thư mục mới được bảo vệ và tệp mới đúng 512 MiB, không ghi đè tệp có sẵn.
3. Xác minh loại tệp, UID/GID, quyền và kích thước byte.
4. Khởi tạo, kích hoạt nguồn mới và chứng minh các nguồn ban đầu vẫn hiện diện.
5. Tạo bản sao fstab hợp lệ, thêm đúng một mục và kiểm tra cấu hình.
6. Viết kết luận về mức kiểm chứng hiện tại khi chưa có reboot.
7. Trong giai đoạn bảo trì được cấp quyền sau đó, kiểm tra nguồn sau một lần boot mới hoặc gỡ nguồn theo yêu cầu của quản trị viên.

Không cần gây áp lực RAM, sửa swappiness hoặc điều chỉnh dịch vụ ứng dụng. Các tác vụ đó không cần để chứng minh yêu cầu của tình huống.

### Tình huống B: Một phân vùng “trống” chưa chắc được phép dùng

Trong một máy ảo khác, một người nhờ bạn “dùng `/dev/vdb1` làm swap vì nó không được mount”. Bạn chưa có hồ sơ cấp phát. Kết quả kiểm tra cho thấy phân vùng không có mount point, nhưng `wipefs` nhận diện một chữ ký `LVM2_member` và cây thiết bị có quan hệ với một mapping.

Yêu cầu:

1. Nêu có được chạy `mkswap /dev/vdb1` ngay hay không.
2. Chỉ ra vì sao thông tin “không được mount” chưa đủ.
3. Nêu những dữ kiện cần xác nhận trước khi có thao tác ghi.
4. Giải thích vì sao `wipefs -a` không phải bước chẩn đoán tiếp theo thích hợp.

Không thực hiện lệnh ghi trong tình huống này. Mục tiêu là quyết định đúng thời điểm dừng để nhận diện nguồn.

### Tình huống C: Hoạt động ở runtime nhưng thiếu sau boot

Một swapfile đã từng xuất hiện trong `swapon --show`. Sau lần bảo trì, máy boot lên bình thường nhưng tệp không có trong danh sách swap. Trong fstab có dòng:

```fstab
/var/lib/swap-lab/swapfile none swap noauto 0 0
```

Người vận hành đề xuất chạy lại `mkswap` và tăng kích thước tệp.

Yêu cầu:

1. Nêu ảnh hưởng của `noauto` trong trường hợp này.
2. Xác định có bằng chứng tệp hỏng hay thiếu dung lượng chưa.
3. Đề xuất thứ tự kiểm tra trước khi thay đổi cấu hình.
4. Nêu bằng chứng cần có sau khi đã sửa để kết luận nguồn tự hoạt động sau boot.

### Tình huống D: Tắt swap thất bại

Bạn đã comment mục fstab của swapfile thực hành, nạp lại cấu hình và chạy `swapoff` có đích. Lệnh báo lỗi liên quan bộ nhớ. Danh sách swap sau đó vẫn còn nguồn `/var/lib/swap-lab/swapfile`.

Yêu cầu:

1. Nêu trạng thái runtime và trạng thái cấu hình lâu dài hiện tại.
2. Quyết định có được xóa tệp hay chưa.
3. Nêu cách báo cáo phần việc chưa hoàn tất.
4. Nêu bước tiếp theo phù hợp với việc máy còn đang chạy tải.

### Mẫu ghi nhận kết quả thực hành

Điền bằng dữ liệu quan sát của máy, không thay kết quả thật bằng ví dụ trong bài:

| Hạng mục | Dữ liệu/bằng chứng |
|---|---|
| Môi trường và thời điểm | Bản Ubuntu, máy ảo nào, lúc quan sát |
| Swap ban đầu | Tên nguồn, loại, dung lượng, trạng thái |
| Nguồn mới được chọn | Đường dẫn tệp hoặc định danh phân vùng |
| Kiểm tra nơi chứa/thiết bị | Filesystem hoặc cây thiết bị và quyền sử dụng |
| Tạo tệp hoặc khởi tạo phân vùng | Kết quả lệnh và điểm đã xác nhận |
| Kích hoạt runtime | Dòng nguồn thực tế trong danh sách swap |
| Cấu hình lâu dài | Mục fstab chính xác và tên bản sao trước sửa |
| Kiểm tra cấu hình | Kết quả verify, cảnh báo đã xử lý |
| Kiểm chứng boot | Chưa thực hiện hoặc bằng chứng boot mới |
| Gỡ nguồn nếu có | Kết quả swapoff, trạng thái sau gỡ |
| Việc còn lại | Nội dung chưa xác minh hoặc cần lịch bảo trì |

Không đưa dữ liệu bí mật từ hệ thống thật vào báo cáo học tập. Chẳng hạn serial, UUID và log có thể cần được rút gọn khi chia sẻ ra ngoài môi trường quản trị; vẫn giữ đủ thông tin đối chiếu trong hồ sơ nội bộ được phép.

## 13. Gợi ý tự đối chiếu bài thực hành

Đọc phần này sau khi đã tự trả lời các yêu cầu.

### Đối chiếu tình huống A

Kết quả đạt yêu cầu phải có chuỗi bằng chứng nối tiếp, không chỉ một ảnh `free -h`:

- Trước khi tạo, đã biết nguồn swap gốc và xác nhận ext4 phù hợp tại đường dẫn đích.
- Thư mục do bài tạo mới, root sở hữu và có quyền `0700`.
- Tệp mới là tệp thông thường, `0:0`, quyền `0600`, một hard link và kích thước `536870912` byte.
- `mkswap` thành công trên đúng tệp; `swapon` thành công và nguồn mới hiện diện.
- Các nguồn ban đầu vẫn hiện diện theo yêu cầu.
- fstab có đúng một mục dùng đường dẫn tuyệt đối của tệp, không dùng UUID nội bộ của swapfile thay cho đường dẫn.
- Kiểm tra cấu hình đã được đọc và xử lý; systemd đã nạp lại cấu hình.
- Khi chưa reboot, báo cáo chỉ xác nhận runtime và cấu hình đã lưu.

Tổng dung lượng khả dụng của swap sau kích hoạt không bắt buộc tăng chính xác 536.870.912 byte theo mọi cách hiển thị. Tệp có cấu trúc quản lý và công cụ có thể làm tròn đơn vị. Nguồn cụ thể trong danh sách runtime là bằng chứng rõ hơn việc chỉ so hai con số đã làm tròn.

Nếu sau đó thực hiện gỡ, cần chứng minh nguồn đã tắt trước khi xóa tệp. Không xóa swap gốc để làm tổng swap trở lại “đúng một con số mẫu”.

### Đối chiếu tình huống B

Chưa được khởi tạo. Chữ ký LVM và quan hệ mapping là dấu hiệu nguồn có vai trò trong bố trí lưu trữ. Không có mount point không loại trừ việc phân vùng đang là thành phần của một lớp thiết bị khác.

Cần xác nhận đĩa cha, phân vùng được giao, quan hệ sử dụng, dữ liệu cần giữ và quyền thay thế cấu trúc hiện có. `wipefs -a` làm thay đổi metadata nhận diện và không giải quyết được câu hỏi về quyền sử dụng; chạy nó sẽ đưa tình huống từ kiểm tra sang phá bỏ cấu trúc khi chưa đủ thông tin.

### Đối chiếu tình huống C

`noauto` giải thích vì sao nguồn không được đưa vào kích hoạt boot thông thường qua mục này. Nó chưa chứng minh tệp hỏng.

Trước hết xác nhận đúng boot, đúng mục fstab, tệp còn tồn tại, nơi chứa đúng filesystem và trạng thái/log của nguồn. Khi quyết định cần tự bật lúc boot, sửa tùy chọn của đúng mục, kiểm tra cấu hình và nạp lại. Thử kích hoạt có đích nếu nguồn đang tắt và điều kiện cho phép. Một lần boot mới có nguồn hoạt động mới kiểm chứng đầy đủ yêu cầu qua boot.

Không cần tăng dung lượng hay chạy lại `mkswap` chỉ vì mục có `noauto`. Hai thao tác đó không sửa ý nghĩa của tùy chọn.

### Đối chiếu tình huống D

Nguồn vẫn hoạt động ở runtime; mục fstab đã bị comment nên không còn là khai báo tự bật thông qua dòng đó ở lần boot sau. Đây là hai trạng thái khác nhau.

Chưa được xóa tệp. Báo cáo cần ghi rõ việc gỡ chưa hoàn tất, lỗi tắt nguồn và hiện trạng nguồn vẫn hoạt động. Đánh giá lại tải/bộ nhớ, chọn thời điểm bảo trì và quyết định có cần phục hồi khai báo lâu dài trong lúc hoãn không. Sau lần tắt thành công mới tiếp tục bước xóa tệp.

## 14. Câu hỏi củng cố

1. `mkswap`, `swapon` và một mục trong fstab lần lượt thay đổi điều gì?
2. Tại sao một swapfile có kích thước logic 512 MiB chưa tự động là nguồn swap hợp lệ?
3. Vì sao bài dùng `conv=excl` khi tạo tệp mới?
4. Nguồn fstab của swapfile và phân vùng swap khác nhau thế nào?
5. `findmnt --verify` thành công có chứng minh swap tự bật sau boot không?
6. Vì sao không dùng `mount -a` làm bằng chứng kích hoạt swap?
7. Khi nào `swapon -a` có phạm vi quá rộng cho thao tác định thực hiện?
8. Tại sao `USED = 0` không thay thế việc kiểm tra kết quả `swapoff`?
9. Vì sao một swapfile dưới root đã mã hóa block khác một tệp được mã hóa riêng bằng fscrypt?
10. Giữ nguyên tên swapfile sau khi tạo lại có bảo đảm `resume_offset` cũ vẫn đúng không?

### Đáp án gợi ý

1. `mkswap` ghi cấu trúc swap; `swapon` kích hoạt nguồn ở phiên hiện tại; fstab lưu khai báo phục vụ công cụ quản lý, gồm đường đi lúc boot.
2. Nó có thể có lỗ, sai quyền, nằm trên filesystem không phù hợp hoặc chưa có cấu trúc swap. Cần kiểm tra cả cách tạo và khả năng kích hoạt.
3. Để lệnh từ chối đầu ra đã tồn tại thay vì làm mất nội dung cũ tại đường dẫn đó.
4. Tệp dùng đường dẫn tuyệt đối; nhánh phân vùng trong bài dùng UUID swap đã xác nhận của thiết bị block.
5. Không. Đó là bằng chứng kiểm tra cấu hình, còn boot mới và trạng thái nguồn là bằng chứng vận hành cần quan sát thêm.
6. Mount filesystem và kích hoạt swap là hai thao tác khác nhau; kết quả mount không chứng minh nguồn có trong danh sách swap.
7. Khi còn mục swap khác có thể được kích hoạt mà bạn chưa rà soát hoặc không định thay đổi trạng thái của chúng.
8. Nó chỉ là ảnh chụp trước thao tác. Sau lệnh vẫn phải xác nhận tắt thành công và nguồn không còn hoạt động.
9. Lớp block mã hóa lưu trữ bên dưới filesystem; mã hóa tệp là cơ chế khác có giới hạn sử dụng trực tiếp làm swap.
10. Không. Vị trí vật lý có thể thay đổi; cấu hình resume phải được kiểm tra lại theo cơ chế của hệ thống.

## 15. Thói quen vận hành cần giữ

Một thay đổi swap có thể báo cáo rõ bằng bốn thông tin: **nguồn nào**, **được chuẩn bị thế nào**, **đang ở trạng thái nào** và **đã kiểm chứng qua boot hay chưa**. Bốn thông tin này hữu ích hơn một câu “đã bật swap” không nêu phạm vi.

Trước lệnh ghi, kiểm soát đúng đích. Sau lệnh kích hoạt, quan sát nguồn cụ thể. Khi sửa cấu hình, giữ bản sao và tránh mục trùng. Khi tháo nguồn, chờ tắt thành công rồi mới xóa hoặc tái sử dụng tài nguyên.

Bạn có thể đọc tài liệu đúng phiên bản ngay trên máy Ubuntu bằng các mục sau:

```bash
man mkswap
man swapon
man fstab
man findmnt
man systemd.swap
```

Khi tùy chọn trong tài liệu trực tuyến chưa xuất hiện trên máy, dùng `--help`, trang man cục bộ và phiên bản đã cài để điều chỉnh quy trình. Việc quản trị thành công được chứng minh bằng trạng thái nguồn và bằng chứng phù hợp với mục tiêu, không bằng việc mọi dòng đầu ra giống hệt một ví dụ.
