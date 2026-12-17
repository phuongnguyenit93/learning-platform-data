# Xử lý đầy đĩa, hết inode và phân vùng chuyển sang chỉ đọc

## Mục tiêu và phạm vi

Trong chương **Chẩn đoán sự cố** của module Linux, bài này hướng dẫn xác định vì sao một ứng dụng không ghi được dữ liệu và chọn biện pháp khôi phục ít rủi ro. Môi trường tham chiếu là Ubuntu 24.04 LTS, Bash, systemd và hệ thống tệp ext4 trên máy trạm hoặc máy chủ.

Sau bài học, bạn có thể:

- Phân biệt thiếu dung lượng khối dữ liệu, cạn inode và hệ thống tệp chỉ đọc.
- Tìm đúng hệ thống tệp chứa đường dẫn bị lỗi, thay vì chỉ kiểm tra ổ gốc.
- Giải thích trường hợp `df` và `du` báo khác nhau.
- Thu hồi tài nguyên có kiểm soát và biết khi nào phải dừng để sửa ngoại tuyến.
- Xác minh ứng dụng hoạt động trở lại, đồng thời xử lý nguyên nhân tái diễn.

Chỉ thực hiện trên máy bạn được phép quản trị. Lệnh quan sát được tách khỏi lệnh xóa dữ liệu, dừng dịch vụ và sửa hệ thống tệp. Không thử làm đầy ổ hoặc gây hỏng hệ thống tệp trên máy đang phục vụ người dùng.

## 1. Ba dạng lỗi cần phân biệt

**Filesystem** là hệ thống tệp được gắn tại một điểm trong cây thư mục. Nó có thể nằm trên phân vùng, logical volume của LVM, thiết bị mã hóa hoặc thiết bị khác. Vì vậy, “phân vùng chuyển sang chỉ đọc” trong thực tế thường là trạng thái của filesystem hoặc một mount cụ thể.

| Hiện tượng | Ý nghĩa cần kiểm tra | Dấu hiệu ưu tiên |
|---|---|---|
| `No space left on device` | Không cấp phát được tài nguyên cần cho thao tác | Khối dữ liệu, inode, đúng mount và giới hạn liên quan |
| `Disk quota exceeded` | Người dùng/nhóm đã chạm hạn mức | Quota dung lượng hoặc inode, dù filesystem còn trống |
| `Read-only file system` | Thao tác ghi bị từ chối bởi trạng thái chỉ đọc | Mount, thiết bị nền, kernel log |
| `Permission denied` | Không được phép truy cập theo quyền/chính sách | Owner, mode, ACL, AppArmor; không mặc định là đầy ổ |

### 1.1. Khối dữ liệu và inode là hai tài nguyên khác nhau

Khối dữ liệu chứa nội dung và một phần cấu trúc quản lý. Inode lưu thông tin của đối tượng như loại tệp, quyền và tham chiếu tới dữ liệu. Tệp rỗng vẫn cần inode; thư mục cũng dùng inode. Nhiều tên hard link có thể cùng tham chiếu một inode.

Một filesystem có thể còn nhiều GiB nhưng không tạo thêm được tệp vì hết inode. Ngược lại, nó có thể còn nhiều inode nhưng không đủ khối để ghi nội dung. Cần quan sát **cả hai**, trên **cùng filesystem**.

`df -hT` hiển thị dung lượng và loại filesystem; `df -i` chuyển sang thống kê inode. Cột `Avail` là dung lượng sẵn có cho người dùng thông thường, không nhất thiết bằng `Size - Used`. Xem [Ubuntu: df(1)](https://manpages.ubuntu.com/manpages/noble/man1/df.1.html).

### 1.2. Chỉ đọc là một nhánh chẩn đoán riêng

Đầy dung lượng không tự động chứng minh filesystem đã chuyển sang chỉ đọc. Với ext4, chính sách `errors=remount-ro` cho phép chuyển sang chỉ đọc khi gặp lỗi filesystem. Sự hiện diện của chuỗi này trong mount options **không có nghĩa trạng thái hiện tại đã là `ro`**.

Mount `ro` cũng có thể là chủ ý, chẳng hạn môi trường cứu hộ, ảnh ISO hoặc ảnh SquashFS dùng bởi Snap. Không cố biến các ảnh đó thành nơi ghi dữ liệu. Cơ chế lỗi ext4 được mô tả trong [Linux kernel: ext4 General Information](https://docs.kernel.org/admin-guide/ext4.html).

## 2. Thu thập bằng chứng trước khi dọn

Trước một thao tác thay đổi hệ thống:

1. Ghi lại đường dẫn ghi thất bại, thông báo nguyên văn, ứng dụng, tài khoản chạy và thời điểm lỗi.
2. Xác định ảnh hưởng: một ứng dụng, một mount hay toàn máy.
3. Nếu dữ liệu tăng nhanh, phối hợp tạm dừng đúng tác vụ sinh dữ liệu theo quy trình dịch vụ. Không dừng cơ sở dữ liệu hoặc tiến trình ngẫu nhiên.
4. Giữ lại log cần điều tra theo chính sách lưu trữ. Nếu ổ gốc đã đầy, không xuất báo cáo lớn vào chính ổ đó.
5. Nếu thấy lỗi I/O hoặc dấu hiệu thiết bị hỏng, ưu tiên bảo vệ dữ liệu và chuyển sang nhánh chỉ đọc ở mục 6.

Không cài thêm gói, chạy nâng cấp LTS hoặc tải nhiều công cụ vào filesystem đang hết tài nguyên. Các thao tác ấy có thể cần thêm dung lượng, inode và tệp tạm.

### 2.1. Bộ lệnh quan sát ban đầu

Thay đường dẫn dưới đây bằng **thư mục đang tồn tại mà ứng dụng thực sự cần ghi vào**:

```bash
path=/var/lib/myapp

findmnt -T "$path" -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT "$path"
df -i "$path"

lsblk -o NAME,TYPE,SIZE,FSTYPE,RO,MOUNTPOINTS
sudo journalctl -k -b -n 100 --no-pager
```

Nếu ứng dụng chưa tạo được tệp, kiểm tra thư mục cha của tệp đó. `findmnt -T` tìm filesystem chứa đường dẫn; `SOURCE` là nguồn, `TARGET` là điểm gắn. Đây là cơ sở chọn phạm vi điều tra, theo [Ubuntu: findmnt(8)](https://manpages.ubuntu.com/manpages/noble/man8/findmnt.8.html).

Lưu ý khi đọc kết quả:

- `/var`, `/home`, `/boot` và `/` có thể nằm trên các filesystem khác nhau. Dọn `/home` không giúp `/var` nếu chúng độc lập.
- Cột `RO` của `lsblk` phản ánh thiết bị khối. Giá trị `0` không chứng minh mount đang cho phép ghi.
- Ưu tiên thông báo kernel về đúng thiết bị và đúng khoảng thời gian. Một trăm dòng gần nhất chỉ là điểm bắt đầu; cần mở rộng khoảng log nếu lỗi xảy ra trước đó.
- Nếu journal không truy cập được, thử đọc `sudo dmesg --level=err,warn`. Không coi thiếu log là bằng chứng thiết bị khỏe.
- Với container hoặc dịch vụ bị cô lập, góc nhìn mount của ứng dụng có thể khác shell quản trị. Đối chiếu môi trường chạy và cấu hình bảo vệ filesystem của dịch vụ trước khi kết luận.

### 2.2. Quyết định nhánh xử lý

| Kết quả | Hướng tiếp theo |
|---|---|
| `Avail` gần 0, inode còn nhiều, không có lỗi I/O | Tìm phần dùng nhiều khối, kiểm tra tệp đã xóa còn mở |
| `IFree = 0`, vẫn còn dung lượng | Tìm cây thư mục có nhiều inode, thu hồi đúng nhóm tệp nhỏ |
| `ro`, lỗi ghi chỉ đọc, hoặc kernel báo lỗi filesystem/I/O | Hạn chế ghi, bảo vệ dữ liệu, đánh giá sửa ngoại tuyến |
| Dung lượng và inode đều ổn | Kiểm tra quota, quyền, mount trong ứng dụng, tmpfs hoặc lớp lưu trữ khác |

Các nhánh có thể đồng thời xảy ra. Khi xuất hiện dấu hiệu hỏng thiết bị hoặc filesystem, ưu tiên an toàn dữ liệu hơn việc dọn để đạt một tỷ lệ đẹp.

## 3. Nhánh đầy dung lượng khối dữ liệu

### 3.1. Khoanh vùng từ lớn đến nhỏ

Giả sử kết quả `findmnt` cho biết filesystem cần kiểm tra gắn tại `/var`:

```bash
sudo du -x -h --max-depth=1 /var
```

Chọn thư mục đáng nghi rồi khảo sát sâu hơn, chẳng hạn:

```bash
sudo du -x -h --max-depth=1 /var/log
```

`du` duyệt cây thư mục để ước tính dung lượng được cấp phát cho tệp. `-x` tránh đi sang filesystem khác trong quá trình duyệt; `--max-depth=1` giảm số dòng kết quả, **không loại bỏ việc phải khảo sát cây con**. Không thêm `2>/dev/null` để che lỗi quyền hoặc lỗi đọc vì kết quả khi ấy có thể thiếu dữ liệu. Tham khảo [Ubuntu: du(1)](https://manpages.ubuntu.com/manpages/noble/man1/du.1.html).

Không bắt đầu bằng việc liệt kê và sắp xếp toàn bộ tệp trên máy. Quá trình đó có thể tạo tải I/O lớn; `sort` còn có thể cần tệp tạm. Khảo sát theo nhánh, vào thời điểm phù hợp với tải dịch vụ.

### 3.2. Vì sao xóa rồi mà dung lượng chưa giảm?

Một tệp đã mất tên trong thư mục vẫn có thể đang được tiến trình giữ mở. Các khối dữ liệu và inode chưa được thu hồi hoàn toàn cho tới khi không còn tham chiếu cần giữ chúng.

```bash
sudo lsof +L1
```

`+L1` chọn các tệp mở có số hard link nhỏ hơn 1. Đối chiếu PID, thiết bị và tệp với filesystem đang đầy. Kết quả trống không phải lúc nào cũng loại trừ mọi trường hợp, nhất là khi thiếu quyền quan sát. Xem [tài liệu chính thức của lsof](https://lsof.readthedocs.io/en/latest/manpage/).

Cách xử lý:

1. Xác định dịch vụ sở hữu tiến trình và tệp đó.
2. Dùng cơ chế đóng/mở lại log hoặc xoay log được dịch vụ hỗ trợ.
3. Nếu cần khởi động lại, thực hiện có kiểm soát sau khi đánh giá gián đoạn.
4. Đo lại dung lượng trên mount bị ảnh hưởng.

Không cộng tất cả dòng `lsof` thành dung lượng: cùng một tệp có thể được nhiều tiến trình hoặc descriptor giữ mở. Không ghi đè vào `/proc/PID/fd/...` hoặc giết tiến trình hàng loạt để “giải phóng nhanh”.

### 3.3. Những nguyên nhân khác khiến df và du lệch nhau

Đây là các giả thuyết cần kiểm chứng, không phải kết luận chỉ từ một con số:

- `du` không đọc được một phần cây do quyền hoặc lỗi I/O.
- Hai lệnh đang khảo sát khác filesystem hoặc khác thời điểm trong khi ứng dụng liên tục ghi.
- Tệp nằm dưới một thư mục bị mount khác che khuất. Không unmount dịch vụ đang chạy chỉ để nhìn thử; cần kế hoạch bảo trì.
- Metadata, journal và phần dự trữ của filesystem không trùng với tổng nội dung tệp nhìn thấy.
- Kích thước logic từ `ls -l` khác dung lượng cấp phát, đặc biệt với sparse file.
- Snapshot hoặc cơ chế chia sẻ khối trên filesystem khác ext4 cần công cụ và cách diễn giải riêng.

Trên ext4, có thể đọc cấu hình bằng `tune2fs -l` với **đúng thiết bị chứa filesystem đã xác minh**. Các khối dự trữ là một yếu tố làm `Avail` khác phần dung lượng trống tổng thể. Không tự hạ tỷ lệ dự trữ để che một sự cố tăng trưởng dữ liệu; xem [Ubuntu: tune2fs(8)](https://manpages.ubuntu.com/manpages/noble/man8/tune2fs.8.html).

### 3.4. Thu hồi dung lượng theo chủ sở hữu dữ liệu

| Nhóm dữ liệu | Cách tiếp cận |
|---|---|
| Cache tải gói APT | Đánh giá nhu cầu giữ gói để cài lại ngoại tuyến; dùng công cụ APT |
| Journal của systemd | Giữ bằng chứng cần thiết rồi áp dụng chính sách lưu log |
| Log ứng dụng | Dùng rotation/retention và cơ chế reopen đúng dịch vụ |
| Cache hoặc tệp tạm ứng dụng | Chỉ xóa khi tài liệu ứng dụng xác nhận có thể tái tạo |
| Dữ liệu database, container, Snap | Dùng công cụ quản lý tương ứng, không xóa trực tiếp kho nội bộ |
| Tệp người dùng, bản sao lưu | Có người sở hữu xác nhận, kiểm tra bản sao trước khi xóa |

Nếu cache APT thực sự chiếm dung lượng trên mount bị đầy và việc xóa cache đã được chấp thuận:

```bash
sudo apt-get clean
```

Lệnh này xóa các gói đã tải trong kho cache cục bộ, không gỡ các gói đang cài. Nó không phải lệnh tổng vệ sinh mọi dữ liệu APT. Tham khảo [Ubuntu: apt-get(8)](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

Với journal, quan sát trước:

```bash
sudo journalctl --disk-usage
```

Sau khi đã giữ log cần thiết và chấp thuận mức lưu trữ, có thể dùng:

```bash
sudo journalctl --rotate --vacuum-size=500M
```

`--rotate` chuyển journal đang hoạt động sang dạng lưu trữ; vacuum xóa các journal lưu trữ cũ. Tổng dung lượng thực tế có thể vẫn vượt 500M do journal đang hoạt động. Đây là thao tác xóa log, không chạy nếu mâu thuẫn yêu cầu điều tra hoặc lưu trữ. Xem [systemd 255: journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

**Các bẫy thường gặp:**

- Đổi tên hoặc di chuyển tệp trong cùng filesystem không giải phóng dung lượng của filesystem đó.
- Chuyển sang ổ khác chỉ có ích khi đích thật sự thuộc filesystem khác, đủ chỗ và bản sao đã được kiểm tra trước khi bỏ nguồn.
- Nén hoặc tạo archive trên ổ đã đầy có thể cần thêm khối, inode và tệp tạm.
- Không xóa thủ công `/var/lib/dpkg`, `/var/lib/snapd`, dữ liệu database hoặc tệp kernel trong `/boot`.
- Một loop device SquashFS của Snap báo 100% không phải bằng chứng ổ ghi của hệ thống đã đầy.

## 4. Nhánh hết inode

### 4.1. Tìm nơi có quá nhiều đối tượng

Khi `df -i` cho thấy không còn inode, hãy đếm theo cây thư mục thay vì chỉ tìm tệp lớn:

```bash
sudo du --inodes -x --max-depth=1 /var
```

Thu hẹp vào nhánh có số lượng cao. Những nguồn thường cần kiểm tra là cache theo từng yêu cầu, session, thư hàng đợi, kết quả build và tệp tạm không hết hạn.

Không mặc định rằng tệp nhỏ là vô dụng. Tệp session đang hoạt động, hàng đợi thư và các thành phần database có thể nhỏ nhưng quan trọng.

### 4.2. Thu hồi inode đúng cách

- Tạm dừng nguồn sinh tệp theo quy trình ứng dụng trước khi dọn, nếu không inode vừa giải phóng có thể cạn lại ngay.
- Ưu tiên cơ chế hết hạn/cache cleanup của ứng dụng.
- Giới hạn đường dẫn, loại tệp, tuổi hoặc điều kiện hết hạn; xem trước tập dữ liệu trước khi xóa.
- Không dùng glob hàng triệu tên tệp rồi truyền vào `rm`: có thể vượt giới hạn chiều dài đối số.
- Xóa tên tệp không chắc giải phóng inode ngay nếu còn hard link hoặc tiến trình đang mở.
- Di chuyển trong cùng filesystem vẫn giữ inode. Muốn chuyển sang nơi lưu khác, phải kiểm tra ranh giới filesystem và tính toàn vẹn bản sao.

Trên ext4, mật độ inode được lựa chọn khi tạo filesystem. Không có thao tác “dọn bảng inode” an toàn thay cho xóa các đối tượng không còn cần thiết. Nếu khối lượng tệp hợp lệ thực sự quá lớn, cần kế hoạch mở rộng hoặc chuyển dữ liệu; không format lại filesystem đang dùng. Các tham số tạo inode và ảnh hưởng của việc resize được mô tả trong [Ubuntu: mke2fs(8)](https://manpages.ubuntu.com/manpages/noble/man8/mke2fs.8.html).

## 5. Ví dụ xuyên suốt: còn 11 GiB nhưng ứng dụng không tạo được tệp

### 5.1. Dữ kiện và yêu cầu

Đây là **tình huống mô phỏng**, không phải kết quả đo trên máy của bạn. Không cần tạo hàng triệu tệp để học theo.

Một máy Ubuntu trong phòng lab chạy `report-demo.service`. Dịch vụ báo:

```text
Cannot create cache file: No space left on device
```

Dữ kiện đã xác minh:

- `/var` là filesystem ext4 riêng trên `/dev/mapper/vg0-var`.
- Dịch vụ ghi cache tại `/var/cache/report-demo`.
- Thư mục `expired` chỉ chứa cache đã hết hạn, có thể tái tạo, không chứa dữ liệu nghiệp vụ.
- Người quản trị đã cho phép dừng dịch vụ và xóa cache hết hạn này.
- Không có timer, socket hay tác vụ khác tiếp tục ghi cache khi dịch vụ đã dừng.
- `expired` là thư mục thật tại đúng đường dẫn, không phải symlink hoặc điểm gắn phụ.
- Không có lỗi I/O, lỗi ext4 hoặc trạng thái chỉ đọc.

Yêu cầu: xác định tài nguyên cạn, thu hồi có giới hạn và chứng minh dịch vụ hoạt động trở lại.

### 5.2. Đọc bằng chứng

```bash
findmnt -T /var/cache/report-demo -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT /var/cache/report-demo
df -i /var/cache/report-demo
```

Đầu ra minh họa rút gọn:

```text
TARGET SOURCE                 FSTYPE OPTIONS
/var   /dev/mapper/vg0-var     ext4   rw,relatime

Filesystem              Type Size Used Avail Use% Mounted on
/dev/mapper/vg0-var      ext4  20G  8.0G   11G  43% /var

Filesystem              Inodes  IUsed    IFree IUse% Mounted on
/dev/mapper/vg0-var      1310720 1310720  0     100%  /var
```

**Suy luận:** filesystem còn dung lượng ghi nội dung, nhưng không còn inode để tạo đối tượng mới. Việc dọn một tệp lớn sẽ không phải lựa chọn tốt nếu nguyên nhân là rất nhiều cache nhỏ hết hạn. Các số dung lượng từ `df -h` đã được làm tròn; không dùng chúng để tính lại số byte chính xác.

Khoanh vùng:

```bash
sudo du --inodes -x --max-depth=1 /var/cache/report-demo
```

Kết quả minh họa:

```text
300001  /var/cache/report-demo/expired
800001  /var/cache/report-demo/live
1100003 /var/cache/report-demo
```

Giả thiết kiểm tra tiếp cho biết `expired` chứa đúng **300.000 tệp thường rỗng**, tên kết thúc bằng `.cache`, mỗi tệp có một hard link. Các inode còn lại trong con số 300.001 là inode của chính thư mục `expired`.

### 5.3. Dừng nguồn ghi và xem trước tập xóa

Các bước sau chỉ áp dụng cho dữ kiện lab trên. Không đổi thành `/var/cache` hoặc `/tmp` trên máy thật.

```bash
sudo systemctl stop report-demo.service
systemctl is-active report-demo.service
readlink -f /var/cache/report-demo/expired
findmnt -T /var/cache/report-demo/expired -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Chỉ tiếp tục khi dịch vụ là `inactive`, đường dẫn chuẩn hóa đúng và filesystem vẫn đúng như đã xác minh. `systemctl is-active` trả mã khác 0 khi dịch vụ không hoạt động; ở bước này đó là kết quả mong đợi.

Trong Bash, bật `pipefail` để lỗi của `find` không bị kết quả thành công của `wc` che đi:

```bash
set -o pipefail

sudo find /var/cache/report-demo/expired -xdev -depth \
  -mindepth 1 -maxdepth 1 -type f -name '*.cache' \
  -size 0c -links 1 -printf '.' | wc -c
```

Kết quả phải là `300000`, không có lỗi quyền hoặc lỗi đọc. Điều kiện giới hạn chỉ chọn tệp thường rỗng có một hard link, ngay dưới thư mục đã xác minh. Quyền xóa đến từ dữ kiện cache đã hết hạn, **không** đến từ việc tệp rỗng hay có hậu tố `.cache`.

### 5.4. Xóa đúng tập đã kiểm tra và đo lại

Sau khi chấp thuận kết quả xem trước:

```bash
sudo find /var/cache/report-demo/expired -xdev -depth \
  -mindepth 1 -maxdepth 1 -type f -name '*.cache' \
  -size 0c -links 1 -delete -printf '.' | wc -c

df -i /var/cache/report-demo
df -hT /var/cache/report-demo
```

`-delete` được đặt sau bộ lọc; nếu lệnh báo lỗi hoặc trả mã thất bại, dừng để kiểm tra thay vì coi con số in ra là bằng chứng hoàn tất. `-xdev` không phải rào chắn bảo mật cho mọi kiểu bind mount; tính an toàn còn dựa vào việc đã xác minh đường dẫn và giới hạn một tầng. Tham khảo [Ubuntu: find(1)](https://manpages.ubuntu.com/manpages/noble/man1/find.1.html).

Giả sử cả 300.000 tệp đã được xóa, không tệp nào còn mở và không có hoạt động thay đổi inode khác. Kết quả inode trước khi khởi động lại là:

```text
Filesystem              Inodes  IUsed    IFree   IUse% Mounted on
/dev/mapper/vg0-var      1310720 1010720  300000  78%   /var
```

Tự đối chiếu:

- `1.310.720 - 300.000 = 1.010.720` inode còn dùng.
- `1.310.720 - 1.010.720 = 300.000` inode trống.
- Xóa 300.000 tệp rỗng không đồng nghĩa thu hồi một lượng GiB tương ứng. Dung lượng khối có thể thay đổi ít.

Cuối cùng:

```bash
sudo systemctl start report-demo.service
systemctl is-active report-demo.service
sudo journalctl -u report-demo.service -n 30 --no-pager
```

Chạy một yêu cầu tạo báo cáo nhỏ qua giao diện ứng dụng, bằng tài khoản và luồng sử dụng bình thường. Kiểm tra báo cáo hoàn tất, không còn lỗi tạo cache và inode không giảm nhanh bất thường. Sau khi dịch vụ chạy, số inode có thể thay đổi so với ảnh chụp lúc đã dừng.

Nguyên nhân cần sửa lâu dài là cơ chế hết hạn cache bị thiếu hoặc hỏng. Chỉ xóa một lần mà không khôi phục cleanup sẽ làm sự cố lặp lại.

## 6. Nhánh filesystem chuyển sang chỉ đọc

### 6.1. Xác định đây là chủ ý hay cơ chế bảo vệ

Đối chiếu:

- Trạng thái mount và cấu hình khởi động.
- Loại filesystem: ext4 ghi được khác ảnh ISO/SquashFS vốn chỉ đọc.
- Thông báo kernel liên quan thiết bị, chẳng hạn lỗi I/O, lỗi metadata hoặc journal bị hủy.
- Cột chỉ đọc của thiết bị và tình trạng tầng lưu trữ bên dưới.
- Cấu hình chỉ đọc riêng của container/dịch vụ nếu host vẫn ghi được ở cùng vị trí.

Không dùng `chmod 777` để chữa lỗi `Read-only file system`. Quyền tệp không thay đổi trạng thái mount.

Nếu chủ ý cấu hình chỉ đọc và không có lỗi nền, thay đổi chế độ ghi phải theo đúng mục đích và quy trình bảo trì. Nếu kernel đã báo lỗi, **không lặp lệnh remount thành rw** hoặc đổi `errors=remount-ro` sang tiếp tục ghi để ép ứng dụng chạy.

### 6.2. Khi có lỗi I/O hoặc nghi hỏng thiết bị

Runbook đề xuất:

1. Giảm hoạt động ghi và phối hợp dừng dịch vụ phụ thuộc một cách có kiểm soát.
2. Ghi nhận thiết bị, UUID, cấu trúc LVM/mã hóa và các thông báo lỗi.
3. Bảo vệ dữ liệu quan trọng bằng bản sao sang nơi lưu độc lập còn khỏe. Nếu thiết bị đang xuống cấp, cân nhắc tạo ảnh cứu hộ và hỗ trợ chuyên môn trước khi quét hoặc sửa.
4. Đánh giá thiết bị, kết nối, bộ điều khiển hoặc tầng lưu trữ máy ảo. Không coi một kết quả sức khỏe đơn lẻ là bảo đảm không hỏng.
5. Chỉ lập kế hoạch sửa filesystem sau khi đã bảo vệ dữ liệu và kiểm tra tầng lưu trữ.

Không chạy tác vụ quét ghi thử toàn ổ hoặc sửa lặp đi lặp lại trên thiết bị đang có lỗi đọc. Sửa metadata không chữa được phần cứng hỏng.

### 6.3. Sửa ext4 ngoại tuyến

`fsck` là bộ điều phối các trình kiểm tra theo loại filesystem, không phải một thuật toán sửa dùng chung cho mọi định dạng. Xem [Ubuntu: fsck(8)](https://manpages.ubuntu.com/manpages/noble/man8/fsck.8.html).

Với ext4:

- Chuẩn bị bản sao và cửa sổ bảo trì. Nếu là filesystem gốc, dùng môi trường Live/rescue; kiểm tra vì môi trường cứu hộ có thể tự động mount ổ.
- Xác định **thiết bị đang chứa ext4**, không chọn nhầm toàn bộ ổ, LVM physical volume hoặc lớp mã hóa bên dưới.
- Unmount filesystem và xác minh nó không còn được mount ở nơi khác. Mount chỉ đọc vẫn là đang mount.
- Sau đó mới dùng trình kiểm tra. Cú pháp tham chiếu, không phải lệnh để dán nguyên văn:

```text
sudo e2fsck -f THIET_BI_EXT4_DA_XAC_MINH_VA_UNMOUNT
```

`-f` yêu cầu kiểm tra cả khi filesystem được đánh dấu sạch. Không mặc định thêm `-y` để tự đồng ý mọi sửa chữa. `-n` không biến kết quả kiểm tra trên filesystem đang mount thành kết quả đáng tin cậy.

Mã thoát quan trọng: `0` không có lỗi, `1` đã sửa lỗi, `2` đã sửa và cần reboot, `4` còn lỗi chưa sửa, `8` lỗi vận hành. Mã có thể là tổng nhiều trạng thái; không diễn giải mọi mã khác 0 là cùng một kiểu thất bại. Chi tiết an toàn và mã thoát: [Ubuntu: e2fsck(8)](https://manpages.ubuntu.com/manpages/noble/man8/e2fsck.8.html).

Nếu trình kiểm tra yêu cầu quyết định vượt ngoài hiểu biết về dữ liệu, dừng để đánh giá. Không đoán tham số superblock dự phòng. Không dùng `e2fsck` cho XFS hoặc Btrfs; công cụ sửa của chúng có quy trình riêng.

Sau khi sửa thành công và tầng lưu trữ ổn định, mount lại theo cấu hình, kiểm tra log mới rồi mới khởi động dịch vụ. Nếu lỗi I/O quay lại, chưa thể kết luận đã khắc phục.

## 7. Xác minh kết quả và ngăn tái diễn

Một lệnh dọn thành công không đồng nghĩa hệ thống đã phục hồi. Dùng danh sách sau để chốt:

| Kiểm tra | Điều kiện cần đạt |
|---|---|
| Đúng đối tượng | Đã xác định đường dẫn, mount, loại filesystem và nguồn thiết bị |
| Tài nguyên | Có đủ dung lượng và inode cho tải bình thường lẫn tác vụ bảo trì |
| Trạng thái ghi | Mount cho phép ghi khi thiết kế yêu cầu; không phát sinh lỗi filesystem/I/O mới |
| Ứng dụng | Thực hiện được một thao tác nghiệp vụ nhỏ bằng đúng tài khoản |
| Tính toàn vẹn | Dữ liệu còn đọc được; kiểm tra nhất quán ứng dụng nếu quy trình yêu cầu |
| Tốc độ tăng | Sau thời gian quan sát, tài nguyên không tiếp tục cạn nhanh |
| Nguyên nhân | Cleanup, rotation, quota hoặc thiết kế lưu trữ đã được xử lý |

### Theo dõi theo thời gian, không chỉ theo phần trăm

Giám sát riêng:

- Dung lượng còn dùng được của các mount quan trọng.
- Inode trống và tốc độ tạo tệp.
- Lỗi I/O, lỗi filesystem và sự kiện thay đổi trạng thái ghi.
- Tốc độ phát sinh log/cache, trạng thái tác vụ cleanup.
- Dung lượng các tầng nền nếu dùng LVM thin, snapshot hoặc máy ảo.

Không có ngưỡng 80% hay 90% phù hợp cho mọi hệ thống. Ví dụ, còn 12 GiB nhưng tăng 3 GiB mỗi giờ chỉ còn khoảng 4 giờ theo xu hướng tuyến tính, chưa tính tải đột biến. Chọn ngưỡng để đội vận hành còn đủ thời gian xử lý và luôn giữ khoảng trống cho công việc bảo trì.

Tách log/cache khỏi dữ liệu hệ thống khi thiết kế phù hợp, nhưng nhớ rằng mỗi filesystem riêng cũng cần được giám sát. Kiểm tra chính sách retention và diễn tập phục hồi trên máy thử nghiệm, không chỉ kiểm tra rằng tác vụ xóa đã chạy.

## 8. Tóm tắt quy trình

1. Đọc lỗi nguyên văn, tìm đúng filesystem theo đường dẫn ứng dụng.
2. Kiểm tra đồng thời dung lượng, inode và khả năng ghi.
3. Có dấu hiệu lỗi I/O/filesystem: bảo vệ dữ liệu và đánh giá sửa ngoại tuyến.
4. Thiếu khối: khoanh vùng dung lượng, kiểm tra tệp đã xóa còn mở và dọn đúng chủ sở hữu.
5. Thiếu inode: tìm cây có quá nhiều đối tượng, thu hồi có giới hạn.
6. Đo lại, thử một thao tác nghiệp vụ và sửa cơ chế gây tăng trưởng.

Điểm quan trọng nhất: **chỉ thay đổi hệ thống sau khi đã biết tài nguyên nào cạn hoặc lớp nào đang từ chối ghi**. Giải phóng đúng tài nguyên và bảo toàn dữ liệu có giá trị hơn một lệnh “dọn tất cả”.

