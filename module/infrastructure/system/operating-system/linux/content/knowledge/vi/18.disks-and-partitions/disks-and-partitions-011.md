# Chuẩn bị, kiểm tra và tháo thiết bị lưu trữ rời an toàn

Một ổ USB xuất hiện trong trình quản lý tệp chưa có nghĩa là ổ đã sẵn sàng để ghi. Một cửa sổ sao chép biến mất cũng chưa chứng minh rằng có thể rút cáp ngay. Với thiết bị lưu trữ rời, công việc quản trị bắt đầu từ việc nhận diện đúng thiết bị và kết thúc khi toàn bộ bên đang sử dụng thiết bị đã được giải phóng.

Bài học dùng Ubuntu làm môi trường thực hành. Các lệnh minh họa chạy trong Bash trên đúng máy đang quản lý ổ. Tên ổ, nhãn, dung lượng và đường dẫn trong ví dụ đều là dữ liệu giả định; người học phải thay bằng kết quả đã xác minh trên máy của mình. Không chạy nguyên các lệnh thay đổi trạng thái nếu chưa nhận diện được ổ.

## 1. Mục tiêu và phạm vi thực hành

Sau bài học, người học có thể:

- Phân biệt ổ vật lý, phân vùng, hệ thống tệp, điểm gắn và lớp ánh xạ mã hóa.
- Chuẩn bị kế hoạch sử dụng ổ mà không mặc định phải chia lại phân vùng hoặc định dạng.
- Đọc thông tin thiết bị, trạng thái mount và dấu hiệu lỗi trước khi sử dụng.
- Gắn một hệ thống tệp bằng công cụ phù hợp, rồi xác nhận đúng nguồn và đúng điểm gắn.
- Xử lý tình huống thiết bị đang bận mà vẫn bảo toàn công việc của ứng dụng.
- Tháo các hệ thống tệp và lớp sử dụng liên quan trước khi yêu cầu tháo an toàn toàn bộ ổ.
- Phân biệt việc đồng bộ dữ liệu, unmount, khóa mã hóa, tắt nguồn logic và rút thiết bị.

Thực hành cơ bản chỉ cần quan sát. Phần có mount, ghi tệp mẫu, unmount hoặc power-off chỉ dành cho thiết bị thực hành do người học được quyền quản lý, không chứa dữ liệu duy nhất và không phục vụ hệ thống khác.

Không dùng ổ đang chứa hệ điều hành chạy hiện tại, phân vùng gốc, vùng swap của máy, dữ liệu máy ảo đang hoạt động hoặc bản sao lưu đang được ghi để tập tháo thiết bị. Một máy Ubuntu khởi động từ USB vẫn có thể đang phụ thuộc chính USB đó.

## 2. Hiểu đúng đối tượng trước khi thao tác

### 2.1. Các lớp thường gặp

Một ổ ngoài đơn giản có thể được biểu diễn như sau:

```text
Ổ vật lý /dev/sdb
└── Phân vùng /dev/sdb1
    └── Hệ thống tệp
        └── Điểm gắn /media/lan/DU_LIEU
            └── Tệp đang được ứng dụng đọc hoặc ghi
```

Đây là một ví dụ, không phải cấu trúc bắt buộc. Có ổ chứa nhiều phân vùng, có hệ thống tệp đặt trực tiếp trên cả thiết bị, có thiết bị là thành viên RAID hoặc LVM, và có ổ chứa vùng mã hóa.

| Đối tượng | Ý nghĩa trong công việc | Ví dụ minh họa |
|---|---|---|
| Ổ hoặc thiết bị khối | Đối tượng cung cấp không gian khối cho hệ thống | `/dev/sdb` |
| Phân vùng | Một vùng được mô tả trong bảng phân vùng | `/dev/sdb1` |
| Hệ thống tệp | Cấu trúc quản lý thư mục, tên tệp và dữ liệu | ext4, exFAT |
| Điểm gắn | Vị trí trong cây thư mục để truy cập hệ thống tệp | `/media/lan/DU_LIEU` |
| Ánh xạ mã hóa đã mở | Thiết bị khối trung gian chứa dữ liệu đã giải mã | Một đường dẫn trong `/dev/mapper/` |
| Vỏ ổ hoặc đầu đọc | Phần cứng kết nối ổ với máy, có thể phục vụ nhiều khe hoặc ổ | Đầu đọc thẻ nhiều khe |

Unmount một điểm gắn không đồng nghĩa đã tắt nguồn cả ổ. Khóa lớp mã hóa không đồng nghĩa đã rút kết nối USB. Tắt một ổ trong đầu đọc nhiều khe cũng có thể tác động đến thiết bị khác dùng chung phần cứng. Cần chọn đúng phạm vi cho mỗi hành động.

### 2.2. Thiết bị “rời” không chỉ được xác định bằng một cột

Khi xem `lsblk`, có thể gặp SSD ngoài nối USB nhưng cột `RM` bằng `0`. Cờ removable và giao tiếp USB mô tả những khía cạnh khác nhau. Vì vậy, không lọc tất cả ổ cần tháo bằng riêng điều kiện `RM=1`.

Tên `/dev/sdb` cũng chỉ là tên hiện tại. Sau khi rút, cắm lại hoặc thay đổi thứ tự phát hiện thiết bị, cùng ổ có thể nhận tên khác. Trước một thao tác mới, đối chiếu lại dung lượng, model, serial nếu có, giao tiếp, cấu trúc phân vùng và liên hệ với thiết bị vật lý. Không lấy tên trong lần thao tác trước làm bằng chứng duy nhất.

Một thiết bị vừa cắm vào máy có thể đã chứa dữ liệu từ máy khác. “Mới xuất hiện trên máy này” không có nghĩa là “ổ trống”.

### 2.3. Chu trình sử dụng

```text
Xác định mục đích và quyền thao tác
        ↓
Nhận diện đúng ổ và các lớp bên trong
        ↓
Kiểm tra trạng thái, quyết định giữ nguyên hay chuẩn bị lại
        ↓
Mount đúng hệ thống tệp và xác minh
        ↓
Sử dụng, lưu công việc, chờ tác vụ hoàn tất
        ↓
Giải phóng ứng dụng, unmount mọi điểm gắn liên quan
        ↓
Đóng các lớp sử dụng còn lại
        ↓
Yêu cầu tháo an toàn theo khả năng của thiết bị
        ↓
Chờ thành công rồi mới rút vật lý
```

Nếu một bước thất bại, trạng thái dừng lại ở bước đó. Không suy ra rằng các bước phía sau đã được thực hiện thay.

## 3. Chuẩn bị trước khi dùng ổ

### 3.1. Xác định công việc cần làm

Trước khi kết nối hoặc thay đổi trạng thái ổ, ghi rõ ba điều:

1. **Dữ liệu cần bảo vệ:** ổ có dữ liệu quan trọng không, có bản sao khác không, ai đang chịu trách nhiệm về dữ liệu?
2. **Mục đích sử dụng:** chỉ đọc, chép tài liệu, nhận bản sao lưu hay dùng cho ứng dụng cần giữ ổ gắn lâu dài?
3. **Phạm vi quyền hạn:** được đọc, được ghi tệp, được tháo hay được phép xóa và chuẩn bị lại toàn bộ ổ?

Được phép chép một thư mục không tự động đồng nghĩa được phép định dạng ổ. Được phép unmount một phân vùng cũng cần xem liệu người khác, dịch vụ nền hoặc máy ảo có đang dùng ổ hay không.

Kiểm tra cáp, cổng kết nối và nguồn điện theo yêu cầu phần cứng. Nếu ổ liên tục mất kết nối, phát ra dấu hiệu bất thường hoặc đang có lỗi đọc, ưu tiên bảo toàn dữ liệu. Không bắt đầu bằng bài kiểm tra ghi dung lượng lớn để “xem còn dùng được không”.

### 3.2. Giữ nguyên hay chuẩn bị lại?

Phần lớn lần sử dụng ổ có sẵn chỉ cần nhận diện, kiểm tra và mount. Việc tạo bảng phân vùng, tạo hệ thống tệp hoặc xóa chữ ký cũ thuộc nhánh chuẩn bị lại có khả năng mất dữ liệu.

| Kết quả quan sát | Hướng xử lý phù hợp |
|---|---|
| Nhận diện được hệ thống tệp và dữ liệu cần giữ | Giữ cấu trúc hiện có, kiểm tra khả năng truy cập |
| Không thấy `FSTYPE` | Thu thập thêm thông tin; chưa kết luận là trống |
| Có chữ ký mã hóa | Dùng quy trình mở khóa đã được cấp quyền |
| Có cấu trúc LVM hoặc RAID | Xác định toàn bộ cấu hình và người quản lý trước khi can thiệp |
| Mount thất bại | Đọc lỗi, phân biệt sai loại, thiếu hỗ trợ, trạng thái hệ thống tệp và lỗi thiết bị |
| Được bàn giao ổ thử nghiệm để xóa | Xác nhận danh tính và phạm vi xóa trước quy trình riêng |

Bài này không yêu cầu chạy lệnh định dạng. Những lệnh như `mkfs`, `wipefs` ở chế độ xóa, ghi trực tiếp bằng `dd` hoặc tạo lại bảng phân vùng không phải thao tác kiểm tra thông thường.

Nếu thực sự cần chọn hệ thống tệp mới, lập yêu cầu trước: hệ điều hành nào phải đọc/ghi được, kích thước tệp lớn nhất, nhu cầu quyền sở hữu và quyền truy cập, công cụ sao lưu, yêu cầu mã hóa và khả năng phục hồi. Kiểm tra hỗ trợ trên từng hệ điều hành đích trước khi quyết định; không chọn chỉ vì một loại đang mount được trên máy Ubuntu hiện tại.

## 4. Nhận diện đúng thiết bị trên Ubuntu

### 4.1. Bắt đầu bằng thông tin tổng quan

Lệnh sau chỉ phục vụ quan sát:

```bash
lsblk -p -o NAME,TYPE,SIZE,MODEL,SERIAL,TRAN,RM,FSTYPE,LABEL,UUID,MOUNTPOINTS
```

Nếu phiên bản cài đặt không có một cột, dùng `lsblk --help` để xem các cột được hỗ trợ và bỏ cột đó khỏi danh sách. Không cần nâng cấp toàn bộ hệ thống chỉ để chạy đúng một mẫu hiển thị.

Nên chọn rõ cột thay vì phụ thuộc đầu ra mặc định. Cột `MOUNTPOINTS` giúp nhìn nhiều điểm gắn gắn với một thiết bị; thông tin thiết bị mới xuất hiện cũng có thể cần thời gian để cập nhật. [Tài liệu lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html)

Ví dụ giả định:

```text
NAME          TYPE SIZE MODEL          SERIAL     TRAN RM FSTYPE LABEL    UUID     MOUNTPOINTS
/dev/nvme0n1  disk 477G Internal_SSD    SYS-001    nvme  0
├─...
/dev/sdb      disk  58G USB_Storage     LAB-247    usb   1
├─/dev/sdb1   part  50G                                  exfat  CHIA_SE  12AB-34CD /media/lan/CHIA_SE
└─/dev/sdb2   part   8G                                  ext4   LUU_TRU  7e...     /media/lan/LUU_TRU
```

Đầu ra được rút gọn để giải thích, không phải kết quả của máy người học. Từ ví dụ có thể thấy ổ giả định chứa hai hệ thống tệp đang gắn. Không thể chỉ tháo `/dev/sdb1` rồi kết luận toàn bộ `/dev/sdb` đã sẵn sàng để rút.

Không công khai serial hoặc tên nhãn chứa thông tin riêng khi gửi báo cáo ra ngoài. Trong ghi chép nội bộ, các thông tin này hữu ích để tránh nhầm hai thiết bị có cùng dung lượng.

### 4.2. Đối chiếu nhiều dấu hiệu

Một quy trình nhận diện thực tế:

1. Xem danh sách trước khi cắm nếu có thể.
2. Cắm đúng một thiết bị cần quản lý.
3. Xem lại thiết bị xuất hiện, dung lượng và các phân vùng.
4. Đối chiếu model hoặc serial với thiết bị được bàn giao nếu thông tin có sẵn.
5. Xem điểm gắn và xác nhận nội dung nhận biết khi việc đọc được phép.
6. Ghi tên thiết bị hiện tại để sử dụng trong chính phiên thao tác này.

Nếu hai ổ giống nhau cùng xuất hiện và không thể phân biệt chắc chắn, dừng thao tác thay đổi trạng thái. Không thử unmount hoặc power-off một ổ để suy đoán xem ổ nào biến mất.

### 4.3. Đúng máy và đúng môi trường

Trước khi đọc các kết quả, xác định mình đang ở máy vật lý, phiên SSH, máy ảo hay container. Thiết bị nhìn thấy trong máy khách không nhất thiết là toàn bộ thiết bị của máy chủ.

```bash
hostname
findmnt --target / -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Tên host giúp đối chiếu với phiên quản trị dự kiến; nó không tự chứng minh thiết bị nào thuộc người nào. Container còn có thể chỉ thấy một phần cây mount. Nếu ổ được truyền vào máy ảo, việc giải phóng phía máy khách và phía máy chủ phải được phối hợp theo quy trình của nền tảng đó.

## 5. Kiểm tra trước khi mount hoặc ghi

### 5.1. Xem chữ ký và bố cục hiện có

Sau khi đã xác minh ổ minh họa là `/dev/sdb`, có thể xem bảng phân vùng và thăm dò chữ ký của đúng phân vùng:

```bash
sudo fdisk -l /dev/sdb
sudo blkid -p /dev/sdb1
```

`fdisk -l` liệt kê thông tin; không mở phiên chỉnh sửa bảng phân vùng. `blkid -p` thăm dò trực tiếp đối tượng đã chỉ định. Đối số phải là đối tượng đang cần kiểm tra: cả ổ khi kiểm tra lớp đó, hoặc đúng phân vùng khi kiểm tra chữ ký bên trong. [Tài liệu fdisk](https://man7.org/linux/man-pages/man8/fdisk.8.html), [tài liệu blkid](https://man7.org/linux/man-pages/man8/blkid.8.html)

Không thấy chữ ký có thể do nhiều nguyên nhân: đối tượng chọn sai, cấu trúc chưa được công cụ nhận diện, vùng mã hóa, dữ liệu hỏng hoặc thiết bị không đọc được. Cần đọc cả thông báo lỗi và mã thoát; một dòng kết quả trống không cấp quyền xóa dữ liệu.

Nhãn và UUID là thông tin hữu ích để đối chiếu, nhưng bản sao toàn ổ có thể mang cùng giá trị. Đừng dùng một nhãn quen thuộc để bỏ qua việc kiểm tra thiết bị vật lý. [Tài liệu mount về nhãn và UUID](https://man7.org/linux/man-pages/man8/mount.8.html)

### 5.2. Kiểm tra trạng thái mount hiện tại

Để xem nguồn nào đang được gắn, dùng:

```bash
findmnt --source /dev/sdb1 -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Để kiểm tra một thư mục có thực sự là điểm gắn dự kiến:

```bash
findmnt --mountpoint /media/lan/CHIA_SE -o SOURCE,TARGET,FSTYPE,OPTIONS
```

`--mountpoint` tìm đúng điểm gắn. `--target` nhận một đường dẫn và tìm hệ thống tệp chứa đường dẫn đó, kể cả khi đường dẫn chỉ là thư mục con. Thông tin mặc định phản ánh namespace mount của tiến trình đang chạy lệnh. [Tài liệu findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html)

Phân biệt này đặc biệt quan trọng khi mount thất bại. Thư mục `/mnt/usb-lab` vẫn có thể tồn tại trên ổ hệ thống; `df /mnt/usb-lab` khi ấy có thể báo dung lượng của hệ thống tệp cha. Điều đó không chứng minh USB đã được mount.

Nếu thấy cùng nguồn xuất hiện ở nhiều nơi hoặc có mount con bên dưới điểm gắn dự kiến, ghi lại từng quan hệ. Không xóa thư mục hoặc rút ổ để “làm sạch” sự khác biệt trong đầu ra.

### 5.3. Đọc dấu hiệu lỗi kết nối

Nếu việc nhận diện chậm, mount thất bại hoặc có lỗi I/O, xem thông báo kernel gần thời điểm cắm:

```bash
sudo journalctl -k --since "10 minutes ago" --no-pager
```

Chỉ đọc log không làm thay đổi dữ liệu trên ổ. Tuy nhiên, log có thể chứa thông tin của nhiều thiết bị; đối chiếu thời điểm và tên thiết bị hiện tại thay vì kết luận từ một từ khóa đơn lẻ.

Một số hướng phân loại:

| Dấu hiệu | Câu hỏi cần giải quyết tiếp |
|---|---|
| Không thấy thiết bị khối xuất hiện | Cáp, cổng, nguồn, đầu đọc và khả năng nhận thiết bị có phù hợp không? |
| Có ổ nhưng không có cấu trúc mong đợi | Đã chọn đúng ổ chưa; ổ dùng bảng phân vùng, hệ thống tệp trực tiếp hay lớp khác? |
| Có hệ thống tệp nhưng mount báo không hỗ trợ | Hệ thống hiện tại có hỗ trợ đúng loại đó không? |
| Lỗi đọc, reset hoặc mất kết nối lặp lại | Có vấn đề phần cứng hoặc kết nối; cần ưu tiên sao lưu/cứu dữ liệu không? |
| Ổ xuất hiện ở chế độ chỉ đọc ngoài dự kiến | Cơ chế bảo vệ, trạng thái hệ thống tệp hoặc chính sách thiết bị nào đang tác động? |
| Không đủ quyền | Đây là lỗi quyền thao tác; không suy ra hệ thống tệp hỏng |

Không cố remount đọc/ghi ngay khi hệ thống đã chuyển sang chỉ đọc do lỗi. Cũng không dùng việc cài thêm công cụ làm bước thay thế cho đọc thông báo gốc.

### 5.4. “Kiểm tra ổ” có nhiều nghĩa

Cần nêu rõ đang kiểm tra điều gì:

- **Nhận diện:** đúng thiết bị, đúng lớp và đúng dung lượng dự kiến.
- **Khả năng truy cập:** mount được, đọc được một số tệp.
- **Tính toàn vẹn của bản sao:** dữ liệu chép có khớp nguồn hay không.
- **Tính nhất quán của hệ thống tệp:** cấu trúc quản lý dữ liệu có vấn đề hay không.
- **Tình trạng phần cứng:** có lỗi đọc/ghi, mất kết nối hoặc dấu hiệu suy giảm hay không.

Một vài tệp đọc được không chứng minh toàn bộ ổ khỏe. Hai mã băm giống nhau không chứng minh thiết bị có đúng dung lượng quảng cáo. Kết quả mount thành công cũng không thay thế đánh giá phần cứng.

Không chạy bài kiểm tra ghi phủ toàn bộ dung lượng trên ổ có dữ liệu cần giữ. Không dùng thao tác sửa hệ thống tệp như một bước chuẩn bị bắt buộc mỗi lần cắm ổ.

## 6. Mount đúng và xác nhận kết quả

### 6.1. Trên Ubuntu Desktop

Với phiên desktop quản lý ổ qua Files, chọn ổ đã được nhận diện và mở nó. Nếu có yêu cầu xác thực, đọc rõ đối tượng và thao tác được yêu cầu. Sau khi mở, ghi nhận điểm gắn thực tế bằng `findmnt` hoặc `lsblk`.

Không mặc định tên hiển thị trong sidebar giống tên thư mục. Nhãn có khoảng trắng, nhãn trùng hoặc cấu hình khác có thể tạo đường dẫn khác dự đoán của người dùng.

Thiết bị lạ có thể chứa chương trình, script hoặc tài liệu không đáng tin cậy. Chỉ mở dữ liệu phục vụ công việc đã xác định; không chạy chương trình từ thiết bị chỉ để “kiểm tra xem ổ hoạt động chưa”.

### 6.2. Dùng UDisks trong phiên tương tác

Nếu máy có UDisks, có thể xem thông tin và yêu cầu mount:

```bash
udisksctl status
udisksctl info -b /dev/sdb1
udisksctl mount -b /dev/sdb1
```

Đây là lệnh minh họa cho **phân vùng đã xác minh**, không phải yêu cầu mount cả ổ trong mọi trường hợp. Công cụ được thiết kế cho người dùng tương tác; việc cấp quyền được dịch vụ kiểm tra qua polkit, nên không cần tự thêm `sudo` vào mọi lệnh. Nó cũng không được cam kết là giao diện ổn định để viết chương trình tự động. [Hướng dẫn udisksctl](https://storaged.org/doc/udisks2-api/latest/udisksctl.1.html)

Mount thành công trả về điểm gắn. Dùng đúng đường dẫn đó, rồi kiểm tra lại nguồn và loại hệ thống tệp. Không cố định rằng mọi Ubuntu đều dùng một đường dẫn dưới `/run/media` hoặc đều dùng `/media`. Vị trí trả về còn phụ thuộc cấu hình và môi trường. [Giao diện mount của UDisks](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Filesystem.html)

Ví dụ sau giả định lệnh vừa trả về `/media/lan/CHIA_SE`:

```bash
mnt='/media/lan/CHIA_SE'
findmnt --mountpoint "$mnt" -o SOURCE,TARGET,FSTYPE,OPTIONS
df -h -- "$mnt"
```

Biến `mnt` là đường dẫn đã đối chiếu, không phải một giá trị để đoán trước rồi dùng cho mọi ổ. Lệnh `df` giúp xem dung lượng của hệ thống tệp tại đường dẫn; việc xác nhận mount đúng nguồn vẫn dựa vào kết quả `findmnt`.

### 6.3. Mount thủ công khi quản trị viên cần kiểm soát điểm gắn

Trên máy chủ hoặc phòng lab không dùng UDisks, quản trị viên có thể dùng điểm gắn riêng. Trước tiên xác nhận `/mnt/usb-lab` là đường dẫn thực hành được phép sử dụng, không phải liên kết tượng trưng hoặc nơi đang chứa dữ liệu cần giữ.

Ví dụ cho một thư mục **đã tạo sẵn, rỗng và được kiểm tra**:

```bash
findmnt --mountpoint /mnt/usb-lab -o SOURCE,TARGET,FSTYPE,OPTIONS
ls -ld -- /mnt/usb-lab
ls -A -- /mnt/usb-lab
```

Không có kết quả mount cần được phân biệt với lỗi của lệnh. Nếu thư mục chưa tồn tại, chỉ tạo trong phạm vi phòng lab đã được phép; không dùng `mkdir` để hợp thức hóa một đường dẫn chưa xác định.

Sau khi đã xác minh phân vùng và thư mục, ví dụ mount đọc/ghi thông thường là:

```bash
sudo mount /dev/sdb1 /mnt/usb-lab
findmnt --mountpoint /mnt/usb-lab -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Chỉ bắt đầu dùng nếu nguồn đúng, mount thành công và các tùy chọn phù hợp yêu cầu. Khi mount lên một thư mục có dữ liệu sẵn, dữ liệu cũ bị che trong thời gian mount chứ không được chuyển vào ổ mới. Vì vậy, dùng điểm gắn riêng đã kiểm tra giúp tránh nhầm lẫn. [Tài liệu mount](https://man7.org/linux/man-pages/man8/mount.8.html)

Không chạy lệnh mount này sau lệnh UDisks chỉ để “chắc chắn hơn”. Chọn một quy trình quản lý mount phù hợp và theo dõi kết quả của quy trình đó.

### 6.4. Giới hạn của mount chỉ đọc

Đọc metadata bằng công cụ nhận diện khác với mount một hệ thống tệp. Khi cần chỉ đọc dữ liệu thông thường, có thể yêu cầu tùy chọn `ro` theo công cụ đang dùng, nhưng phải hiểu giới hạn.

Với một số hệ thống tệp, mount `ro` vẫn có thể phát sinh ghi do phát lại journal; tài liệu mount nêu trường hợp ext3/ext4. Tùy chọn như `noload` mang tính đặc thù và việc bỏ qua journal có thể ảnh hưởng cách nhìn trạng thái dữ liệu. [Tài liệu mount về chế độ chỉ đọc](https://man7.org/linux/man-pages/man8/mount.8.html)

Do đó, bài này không coi `mount -o ro` là quy trình bảo toàn chứng cứ hoặc bảo đảm tuyệt đối không ghi. Nếu yêu cầu là không được thay đổi bất kỳ byte nào trên thiết bị gốc, phải áp dụng quy trình chuyên biệt, có kiểm soát chống ghi và bản sao phù hợp.

## 7. Sử dụng ổ và kiểm tra bản sao

### 7.1. Ghi dữ liệu có kiểm soát

Khi đã mount đúng ổ:

1. Chọn thư mục đích rõ ràng, tránh ghi vào thư mục gốc một cách tùy tiện.
2. Xem dung lượng còn trống và yêu cầu công việc.
3. Dùng tên đích mới hoặc xác nhận rõ việc thay thế tệp cũ.
4. Theo dõi kết quả thao tác và các lỗi phát sinh.
5. Lưu công việc trong ứng dụng trước khi bắt đầu tháo ổ.

Đối với ứng dụng có quy trình xuất dữ liệu, cơ sở dữ liệu hoặc phần mềm sao lưu, cần dùng chức năng hoàn tất của ứng dụng. Sao chép một tệp đang được ứng dụng cập nhật có thể tạo bản sao không nhất quán ở mức ứng dụng, dù thao tác sao chép không báo lỗi.

Ổ ngoài chứa dữ liệu duy nhất vẫn là một điểm mất dữ liệu duy nhất. Hoàn thành một phiên sao chép không thay thế kế hoạch sao lưu.

### 7.2. So sánh nội dung trong trường hợp cần thiết

Giả sử một tệp thực hành đã tồn tại ở nguồn và đã được chép sang thư mục mới trên ổ. Có thể so sánh bằng mã băm:

```bash
sha256sum -- "$HOME/Documents/usb-demo.txt" "$mnt/usb-demo.txt"
```

Chỉ áp dụng ví dụ khi hai đường dẫn đó là tệp thực sự cần so sánh, các tệp không đang bị sửa, và `mnt` đã được xác minh như phần trước. Đối chiếu toàn bộ mã băm của hai dòng; nếu lệnh báo lỗi đọc thì không coi việc kiểm tra là đạt.

Mã băm khớp hỗ trợ kết luận rằng hai chuỗi dữ liệu đọc được trong lần kiểm tra đó giống nhau. Nó không tự xác minh nguồn tệp đáng tin, không chứng minh toàn bộ thiết bị không hỏng và không thay thế bước tháo an toàn. Nếu tệp đích vừa ghi vẫn nằm trong bộ đệm, việc đọc lại trong cùng phiên còn không phải bằng chứng độc lập rằng dữ liệu đã bền vững trên phần cứng.

Trong công việc cần độ tin cậy cao hơn, kết hợp mã thoát của công cụ sao chép, nhật ký ứng dụng, bản kê dữ liệu và việc kiểm tra lại theo quy trình sao lưu. Tránh mở rộng thành bài kiểm tra ghi toàn ổ khi không được cấp quyền.

## 8. Kết thúc sử dụng: lưu, đóng và giải phóng

Trước khi yêu cầu unmount, thực hiện các việc thuộc phía ứng dụng:

- Chờ tác vụ sao chép, giải nén, tải xuống và sao lưu kết thúc thực sự.
- Lưu tài liệu, hoàn tất phiên làm việc và đóng tệp nằm trên ổ.
- Dừng công việc nền bằng chức năng bình thường của chương trình, kiểm tra kết quả dừng.
- Đưa mọi terminal có thư mục làm việc trên ổ ra một thư mục khác.
- Kiểm tra máy ảo, container hoặc dịch vụ được giao sử dụng dữ liệu trên ổ.

Một terminal không chạy lệnh ghi vẫn có thể giữ thư mục hiện tại trên ổ. Trong terminal đó, có thể chuyển ra ngoài:

```bash
cd /
pwd
```

Thao tác này chỉ xử lý terminal đang chạy lệnh, không chuyển thư mục làm việc cho terminal khác. Đóng cửa sổ Files cũng không tự dừng ứng dụng đã mở tệp từ cửa sổ đó.

### 8.1. Vai trò và giới hạn của sync

`sync` yêu cầu đồng bộ các phần ghi đang được đệm. Lệnh không đóng tệp, không chặn ứng dụng ghi tiếp và không thực hiện unmount. Mức bảo đảm về lưu bền còn phụ thuộc hệ thống và thiết bị. [Tài liệu sync](https://man7.org/linux/man-pages/man1/sync.1.html)

```bash
sync
```

Đây là ví dụ giải thích chức năng, không phải tín hiệu cho phép rút ổ. Nếu một ứng dụng tiếp tục ghi ngay sau đó, trạng thái lại thay đổi. Nếu lệnh bị treo hoặc báo lỗi, cần điều tra thay vì coi thời gian chờ đủ lâu là thành công.

Trong quy trình unmount bình thường, việc hoàn tất ghi là một phần quan trọng của quá trình tháo hệ thống tệp. Không cần biến việc gõ thêm `sync` thành nghi thức thay thế cho kiểm tra unmount. Mấu chốt là các bên sử dụng đã kết thúc và thao tác tháo bình thường đã hoàn tất.

### 8.2. Tháo từ giao diện desktop

Trong GNOME Files, tìm đúng thiết bị ở sidebar và dùng biểu tượng tháo hoặc mục Eject phù hợp. Nếu hiện thông báo thiết bị đang bận, hủy yêu cầu, đóng các tệp liên quan rồi thử lại. Đợi thao tác thành công trước khi rút. Tên nút có thể khác theo bản dịch và phiên bản desktop. [Hướng dẫn tháo ổ của GNOME](https://help.gnome.org/gnome-help/files-removedrive.html)

Nếu có lựa chọn ép tháo khi vẫn bận, không dùng nó làm cách xử lý thường lệ. Trước hết xác định công việc đang giữ ổ. Với ổ có nhiều phân vùng, cần hiểu nút đang tác động lên một volume hay toàn thiết bị; việc một mục biến mất khỏi sidebar chưa đủ để suy đoán các phân vùng khác.

### 8.3. Unmount bằng UDisks

Nếu hệ thống tệp được quản lý theo quy trình UDisks và đã xác minh `/dev/sdb1` là phân vùng cần tháo:

```bash
udisksctl unmount -b /dev/sdb1
```

Đọc kết quả ngay. Chỉ gọi cho đối tượng hiện đang mount; nếu báo lỗi, giữ thiết bị kết nối và xử lý nguyên nhân. Đối chiếu lại bằng:

```bash
findmnt --source /dev/sdb1 -o SOURCE,TARGET,FSTYPE,OPTIONS
lsblk -p -o NAME,TYPE,FSTYPE,MOUNTPOINTS /dev/sdb
```

Nếu `findmnt` không tìm thấy, cần phân biệt kết quả không có mount với lỗi thực thi hoặc đọc thông tin. Kiểm tra cùng môi trường đang quản lý thiết bị. Không mở lại tệp trong Files giữa bước unmount và bước tháo toàn ổ, vì hành động đó có thể mount lại.

### 8.4. Unmount thủ công

Với điểm gắn do quản trị viên quản lý thủ công:

```bash
sudo umount -- "$mnt"
```

Biến `mnt` phải chứa đúng điểm gắn đã kiểm tra. Ưu tiên chỉ rõ điểm gắn khi có nhiều quan hệ mount. Một hệ thống tệp có thể bận do tệp mở, thư mục làm việc hoặc swapfile. [Tài liệu umount](https://man7.org/linux/man-pages/man8/umount.8.html)

Không dùng `umount -a` để tháo một USB; phạm vi của nó rộng hơn yêu cầu. Không dùng mẫu `/dev/sdb*` để tháo hàng loạt: kết quả mở rộng tên không mô tả đầy đủ quan hệ mount, lớp ánh xạ và phạm vi an toàn.

### 8.5. Nhiều phân vùng cần được xử lý riêng

Trong ví dụ ổ `/dev/sdb` có hai phân vùng, sau khi tháo `/dev/sdb1` thành công vẫn còn `/dev/sdb2`. Xác minh tác vụ trên phân vùng thứ hai cũng đã kết thúc, rồi mới yêu cầu:

```bash
udisksctl unmount -b /dev/sdb2
```

Sau mỗi lệnh, đọc kết quả và kiểm tra lại. Chuỗi tháo không phải giao dịch nguyên tử: phân vùng thứ nhất có thể đã tháo, phân vùng thứ hai có thể thất bại. Khi đó giữ nguyên kết nối, ghi nhận trạng thái từng phần và xử lý phân vùng còn bận.

Một điểm gắn đã tháo thành công không cần mount lại chỉ để làm cho hai phân vùng “đồng bộ trạng thái”. Cũng không rút cả ổ vì phần lớn các phân vùng đã tháo xong.

## 9. Xử lý “target is busy” hoặc “Volume is busy”

### 9.1. Tìm nguyên nhân trước khi ép buộc

Những bên giữ ổ thường gặp:

| Bên đang sử dụng | Dấu hiệu hoặc cách kiểm tra ban đầu |
|---|---|
| Terminal | Thư mục làm việc nằm trong điểm gắn |
| Trình soạn thảo, trình xem ảnh, trình phát media | Tệp trên ổ còn được mở |
| Trình quản lý tệp | Cửa sổ, xem trước hoặc thao tác tệp còn hoạt động |
| Công cụ sao lưu, đồng bộ, lập chỉ mục | Tác vụ nền chưa hoàn tất |
| Máy ảo hoặc container | Ổ hay thư mục đang được truyền vào môi trường khác |
| Loop device | Tệp ảnh trên ổ đang làm nguồn cho thiết bị loop |
| Swap | Phân vùng hoặc tệp trên ổ đang phục vụ swap |
| Hệ thống tệp lồng bên trong | Còn điểm gắn con chưa tháo |

Đây là danh sách để định hướng điều tra, không phải bằng chứng rằng bất kỳ ứng dụng nào trong danh sách chắc chắn đang giữ thiết bị.

Nếu biết chương trình nào đang sử dụng ổ, ưu tiên hoàn tất hoặc dừng theo giao diện của chương trình. Không gửi tín hiệu kết thúc mạnh trước khi biết công việc nào và dữ liệu nào bị ảnh hưởng.

### 9.2. Quan sát tiến trình với fuser

Sau khi `mnt` đã được xác nhận là **đúng điểm gắn**, có thể xem tiến trình sử dụng:

```bash
sudo fuser -v -m -M -- "$mnt"
```

`-m` tìm các bên sử dụng hệ thống tệp được chỉ định; `-M` yêu cầu đối số là điểm gắn. Tùy chọn bảo vệ này giúp tránh vô tình kiểm tra toàn bộ hệ thống tệp cha khi USB chưa mount. Kết quả có thể cho thấy truy cập kiểu thư mục hiện tại, tệp mở hoặc ánh xạ. [Tài liệu fuser](https://man7.org/linux/man-pages/man1/fuser.1.html)

Không thêm `-k` vào ví dụ; tùy chọn đó gửi tín hiệu kết thúc tiến trình. Cần phân biệt PID quan sát được với quyền được dừng tiến trình đó.

`fuser` còn bị giới hạn bởi quyền truy cập và namespace. Kết quả rỗng hoặc mã thoát khác không không tự chứng minh rằng toàn bộ thiết bị vật lý đã hết người sử dụng. Xem thông báo lỗi, đối chiếu với quản trị viên của máy chủ hoặc môi trường khác nếu cần.

### 9.3. Các bước giải quyết

1. Xác nhận lại đúng điểm gắn đang bị bận.
2. Lưu công việc và đóng tệp bằng ứng dụng liên quan.
3. Chuyển các terminal ra ngoài điểm gắn.
4. Chờ tác vụ nền hoàn tất hoặc dừng chúng theo quy trình được phép.
5. Tháo mount con hoặc giải phóng môi trường đang dùng thư mục, nếu thuộc phạm vi quản lý.
6. Thử unmount bình thường một lần nữa và kiểm tra kết quả.

Nếu không biết dịch vụ nào đang giữ ổ, tiếp tục điều tra. Trên máy nhiều người dùng, cần phối hợp với người phụ trách công việc đó; không tự dừng một dịch vụ quan trọng chỉ để mang ổ đi sớm.

### 9.4. Vì sao không dùng lazy hoặc force để rút USB?

Unmount lazy, thường được gọi bằng `umount -l`, có thể tách hệ thống tệp khỏi cây thư mục ngay và dọn phần còn lại sau khi các tham chiếu được giải phóng. Do đó, đường dẫn không còn xuất hiện chưa chứng minh các bên dùng dữ liệu đã kết thúc. [Tài liệu umount về lazy unmount](https://man7.org/linux/man-pages/man8/umount.8.html)

Force cũng không phải một cam kết rằng mọi dữ liệu đã được ghi an toàn. Trong bài thực hành tháo ổ cục bộ, không dùng lazy, force, “eject anyway”, hủy toàn bộ tiến trình hoặc reset USB để vượt qua thông báo bận.

Nếu thật sự cần một phương án khẩn cấp, người quản trị phải đánh giá tác động theo tình huống. Bài này không biến phương án khẩn cấp thành lệnh tháo an toàn chung.

## 10. Giải phóng các lớp ngoài mount

### 10.1. Không có mount chưa chắc đã hết sử dụng

Sau khi các cột điểm gắn trống, kiểm tra xem còn lớp nào giữ thiết bị:

- Một phân vùng đang dùng làm swap.
- Một tệp ảnh trên ổ đang được gắn qua loop.
- Một ánh xạ mã hóa đang mở.
- Thiết bị thuộc volume group hoặc mảng lưu trữ đang hoạt động.
- Một ứng dụng hoặc máy ảo truy cập trực tiếp thiết bị khối.

Có thể quan sát swap hiện tại bằng:

```bash
swapon --show
```

Lệnh này phục vụ nhận diện, không yêu cầu tắt swap. Nếu thấy swap liên quan đến ổ, phải đánh giá bộ nhớ và vai trò hệ thống trước quy trình giải phóng riêng. Không chạy hàng loạt lệnh tắt swap, tháo loop hoặc vô hiệu hóa volume group chỉ vì muốn làm cho cây `lsblk` biến mất.

### 10.2. Ví dụ với mã hóa

Một cấu trúc minh họa:

```text
Ổ ngoài
└── Phân vùng mã hóa
    └── Ánh xạ đã mở khóa
        └── Hệ thống tệp đang mount
```

Thứ tự xử lý là kết thúc ứng dụng, unmount hệ thống tệp đã giải mã, rồi khóa lại lớp mã hóa theo công cụ đã dùng. UDisks phân biệt đối tượng chứa dữ liệu mã hóa và đối tượng cleartext được tạo khi mở khóa. [Giao diện Encrypted của UDisks](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Encrypted.html)

Không đoán đường dẫn ánh xạ dựa trên ví dụ của người khác. Đọc quan hệ thiết bị thực tế và dùng chức năng khóa tương ứng trong công cụ quản lý. Nếu khóa thất bại vì vẫn được sử dụng, giữ ổ kết nối và giải quyết bên sử dụng còn lại.

Khóa mã hóa giúp kết thúc quyền truy cập qua ánh xạ đang mở; nó không thay thế thao tác tháo an toàn toàn bộ thiết bị. Ngược lại, rút cáp để làm cho ánh xạ tự biến mất không phải cách khóa bình thường.

### 10.3. Máy ảo và máy chủ

Khi USB được chuyển vào máy ảo, cần biết ai đang kiểm soát thiết bị ở từng thời điểm. Thông thường phải hoàn tất ứng dụng và tháo đúng các lớp trong máy khách, rồi thực hiện thao tác ngắt gán thiết bị theo hypervisor và kiểm tra phía máy chủ trước khi rút vật lý.

Không dựa vào danh sách mount trong máy khách để khẳng định máy chủ không còn dùng ổ. Nếu chỉ có quyền trong máy khách, hoàn tất phần việc trong quyền hạn và chuyển yêu cầu tháo vật lý cho người quản lý máy chủ.

## 11. Tháo an toàn toàn bộ ổ và rút vật lý

### 11.1. Yêu cầu power-off khi được hỗ trợ

Sau khi mọi hệ thống tệp và bên sử dụng liên quan đã được giải phóng, xác minh lại danh tính **toàn ổ**. Với ổ giả định `/dev/sdb` được quản lý bằng UDisks:

```bash
udisksctl power-off -b /dev/sdb
```

Đây là bước riêng với unmount phân vùng. UDisks kiểm tra sử dụng, yêu cầu hoàn tất các phần ghi đang chờ và thực hiện thao tác tháo/tắt phù hợp kết nối khi thiết bị hỗ trợ. Chờ lệnh trả về thành công; nếu báo lỗi, chưa rút ổ. [Giao diện Drive của UDisks](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Drive.html)

Không đoán danh tính ổ sau khi vừa cắm lại thiết bị. Đối số `/dev/sdb` trong ví dụ không phải tên cố định của USB.

Sau kết quả thành công, có thể quan sát danh sách thiết bị để đối chiếu. Ổ thường biến mất khỏi danh sách như khi ngắt kết nối, nhưng riêng hiện tượng biến mất không chứng minh đã tháo an toàn: mất nguồn hoặc lỗi cáp cũng có thể làm thiết bị biến mất.

LED có thể có cách hoạt động khác nhau giữa các vỏ ổ. Không yêu cầu tất cả LED phải tắt mới coi lệnh thành công, cũng không coi LED hết nhấp nháy là bằng chứng đủ để rút. Dựa vào kết quả thao tác và trạng thái đã kiểm tra.

### 11.2. Chú ý đầu đọc nhiều khe và vỏ nhiều ổ

Một thiết bị vật lý có thể chứa nhiều drive. Tác vụ power-off trên một drive có thể ảnh hưởng drive khác dùng chung thiết bị, chẳng hạn đầu đọc thẻ nhiều khe. Xác định các ổ liên quan trước khi thao tác. [Tài liệu UDisks về thiết bị dùng chung](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Drive.html)

Đừng rút cáp của cả vỏ nhiều ổ khi mới hoàn tất một ổ. Tương tự, không ngắt cả hub USB chỉ để tháo một USB trong khi hub còn phục vụ bàn phím, ổ khác hoặc thiết bị quan trọng.

Hãy gắn thao tác logic với phần cứng thực tế: đang tháo một thẻ khỏi khe, một ổ khỏi vỏ, hay cả vỏ khỏi máy? Phạm vi kiểm tra phải bao phủ đúng phần sẽ bị ngắt.

### 11.3. Khi không có power-off được hỗ trợ

Không phải thiết bị và môi trường nào cũng hỗ trợ thao tác power-off này. Eject media, unmount hệ thống tệp và power-off drive cũng là các hành động khác nhau; không mặc định một lệnh có tên “eject” luôn thực hiện đúng mọi bước cho mọi ổ USB.

Nếu power-off không được hỗ trợ:

1. Kiểm tra lại rằng unmount bình thường đã hoàn tất cho tất cả hệ thống tệp liên quan.
2. Xác nhận không còn lớp sử dụng thiết bị theo phạm vi mình quản lý.
3. Thực hiện quy trình tháo thiết bị do desktop, nền tảng hoặc nhà quản trị cung cấp.
4. Nếu chưa xác lập được trạng thái an toàn, giữ thiết bị kết nối và lên phương án ngừng sử dụng có kiểm soát; có thể cần một lần tắt máy đúng quy trình.

Không dùng các lệnh điều khiển nguồn ATA, xóa thiết bị qua sysfs, reset USB hoặc ép flush ở tầng khối làm chuỗi thay thế tự động. Chúng có phạm vi và điều kiện riêng; việc một lệnh không báo lỗi chưa chứng minh các yêu cầu ở tầng ứng dụng và hệ thống tệp đã hoàn tất.

### 11.4. Điểm quyết định trước khi rút

Trước khi rút vật lý, tự xác nhận:

- Đúng ổ và đúng cáp hoặc khe sẽ tháo.
- Các công việc đọc/ghi đã hoàn tất; lỗi đã được xử lý hoặc bàn giao.
- Mọi hệ thống tệp liên quan đã unmount bình thường.
- Các lớp sử dụng còn lại đã giải phóng theo đúng công cụ quản lý.
- Yêu cầu tháo an toàn của môi trường đã hoàn tất, không còn thông báo bận chưa giải quyết.
- Phần cứng dùng chung không còn công việc bị ảnh hưởng ngoài dự kiến.

Nếu một mục chưa xác định, giữ ổ kết nối. Việc chờ một số giây tùy ý không thay thế được những điều kiện trên.

## 12. Các lỗi cần dừng và thu thập bằng chứng

### 12.1. Thao tác thất bại

Một cách ghi nhận ngắn gọn gồm:

```text
Thời điểm:
Máy hoặc môi trường đang quản lý:
Ổ và dấu hiệu nhận diện đã đối chiếu:
Lệnh hoặc thao tác vừa thực hiện:
Thông báo đầy đủ:
Phân vùng/điểm gắn đã tháo thành công:
Phân vùng/điểm gắn còn hoạt động:
Tác vụ hoặc ứng dụng liên quan:
Bước tiếp theo trong phạm vi được phép:
```

Không chỉ ghi “USB lỗi”. Một lỗi quyền hạn, lỗi mount, lỗi dữ liệu và lỗi mất kết nối cần những hướng xử lý khác nhau.

Nếu dùng Bash và cần ghi lại mã thoát, xem ngay sau lệnh liên quan:

```bash
printf 'Ma thoat vua roi: %s\n' "$?"
```

Lệnh khác chạy xen giữa sẽ thay đổi giá trị `$?`. Mã thoát cần được đọc cùng thông báo và trạng thái thực tế; nó không thay thế các kiểm tra còn lại.

### 12.2. Rút nhầm hoặc mất kết nối bất ngờ

Nếu thiết bị đã bị rút trong lúc dùng:

1. Dừng các công việc dự kiến ghi tiếp và ghi lại tình huống.
2. Không coi các tệp ứng dụng còn đang hiển thị là bản sao đã lưu đầy đủ.
3. Không format khi hệ thống đề nghị chỉ vì thiết bị chưa mount lại được.
4. Nếu có lỗi đọc hoặc mất kết nối lặp lại, ưu tiên kế hoạch bảo toàn dữ liệu thay vì nhiều lần thử ghi.
5. Khi kết nối lại, nhận diện từ đầu và xem log, không dùng tên thiết bị cũ theo thói quen.

Sau khi đã có bản sao dữ liệu phù hợp và xác định loại hệ thống tệp, mới lựa chọn công cụ kiểm tra hoặc sửa ngoại tuyến. Công cụ sửa ext4 không phải công cụ sửa chung cho exFAT hoặc mọi định dạng khác.

Đối với ext2/ext3/ext4, `e2fsck` nhìn chung không được chạy để sửa hệ thống tệp đang mount. Ngay cả trường hợp cho phép chạy `-n` không sửa, kết quả in ra vẫn không hợp lệ nếu hệ thống tệp đang mount. [Tài liệu e2fsck](https://man7.org/linux/man-pages/man8/e2fsck.8.html)

Không chạy `fsck -y` như phản xạ sau mọi lần rút nhầm. Tùy chọn chấp nhận sửa tự động có thể làm thay đổi dữ liệu quản lý hệ thống tệp; quyết định sửa cần gắn với bản sao, đúng đối tượng, đúng công cụ và đúng tình trạng thiết bị.

### 12.3. Phân biệt lỗi phần cứng và lỗi cấu trúc

Nếu kết nối không ổn định, một lần kiểm tra hệ thống tệp thất bại có thể chỉ phản ánh việc không đọc được các khối cần thiết. Sửa cấu trúc trên phần cứng đang mất dữ liệu hoặc kết nối liên tục có thể không giải quyết nguyên nhân.

Ngược lại, sửa một lỗi logic thành công không chứng minh ổ và cáp đã khỏe. Sau sự cố, đánh giá riêng:

- Dữ liệu nào đã được bảo toàn và dữ liệu nào còn chưa xác minh.
- Kết nối có ổn định không.
- Có lỗi đọc/ghi mới không.
- Hệ thống tệp có cần kiểm tra ngoại tuyến không.
- Thiết bị có còn phù hợp để giữ vai trò hiện tại không.

Nếu dữ liệu là duy nhất và quan trọng, giữ nguyên trạng thái càng nhiều càng tốt và chuyển sang quy trình cứu dữ liệu phù hợp. Không dùng bài thực hành này làm quy trình phục hồi chuyên sâu.

## 13. Thực hành có kiểm soát

### 13.1. Bài A — Chỉ quan sát, không thay đổi trạng thái

**Điều kiện:** Có một thiết bị được phép quan sát. Không yêu cầu cắm/rút, mount, unmount hoặc ghi dữ liệu trong bài này. Nếu không có thiết bị phù hợp, dùng đầu ra giả định trong bài học để phân tích trên giấy.

**Yêu cầu:**

1. Xác định mình đang ở máy nào và có phải máy quản lý thiết bị vật lý không.
2. Liệt kê thiết bị khối với các cột đã chọn ở phần nhận diện.
3. Chọn một thiết bị được bàn giao và ghi các dấu hiệu nhận diện.
4. Vẽ sơ đồ từ ổ tới các phân vùng, lớp ánh xạ và điểm gắn đang thấy.
5. Dùng `findmnt` để đối chiếu một điểm gắn nếu nó tồn tại.
6. Xem danh sách swap để biết có quan hệ nào cần điều tra thêm.
7. Kết luận thao tác nào còn thiếu để có thể xem xét tháo toàn bộ thiết bị.

**Sản phẩm tự ghi:** Một bảng ngắn gồm đối tượng, nguồn thông tin, trạng thái quan sát và điều chưa xác định. Không cần tạo tệp báo cáo trên USB.

**Tiêu chí đạt:**

- Phân biệt rõ toàn ổ và phân vùng.
- Không lấy một cột duy nhất làm bằng chứng danh tính.
- Không gọi lệnh làm thay đổi trạng thái.
- Nêu được giới hạn quan sát trong namespace hoặc môi trường hiện tại.
- Không kết luận sẵn sàng rút chỉ vì không thấy một điểm gắn.

### 13.2. Bài B — Một phiên dùng và tháo ổ thực hành

**Điều kiện bắt buộc:** Có ổ thực hành riêng đã được cấp quyền mount, ghi tệp mẫu và tháo. Ổ không chứa dữ liệu duy nhất, không đang làm swap, không thuộc hệ thống lưu trữ dùng chung và không phục vụ ứng dụng khác. Người phụ trách đã xác nhận phần cứng sẽ ngắt.

Nếu không đáp ứng điều kiện, chỉ thực hiện Bài A.

**Giai đoạn 1: Nhận diện**

- Đối chiếu ổ thực hành bằng nhiều dấu hiệu.
- Ghi lại toàn ổ, từng phân vùng có hệ thống tệp và trạng thái mount ban đầu.
- Đọc các lỗi xuất hiện; nếu có I/O error hoặc mất kết nối, dừng bài ghi.

**Giai đoạn 2: Mount và dùng thử**

- Nếu đã mount, xác nhận nguồn và điểm gắn; không mount lần thứ hai.
- Nếu chưa mount, chọn quy trình UDisks hoặc quy trình quản trị thủ công phù hợp.
- Dùng điểm gắn thực tế đã xác nhận.
- Tạo một thư mục thực hành mới có tên không trùng bằng công cụ quản lý tệp.
- Chép một tệp văn bản mẫu không nhạy cảm vào thư mục đó, tránh thay thế dữ liệu có sẵn.
- Xem kết quả sao chép; nếu cần, so sánh mã băm với nguồn khi cả hai tệp đã ngừng thay đổi.

Không tự thêm bước format, thay UUID hoặc đổi quyền hàng loạt vào bài thực hành.

**Giai đoạn 3: Kết thúc ứng dụng**

- Lưu và đóng tệp mẫu.
- Đóng hoặc chuyển các cửa sổ đang duyệt thư mục trên ổ.
- Đưa terminal ra ngoài điểm gắn.
- Xác nhận không còn tác vụ sao chép hoặc đồng bộ liên quan.

**Giai đoạn 4: Unmount và tháo toàn ổ**

- Unmount từng hệ thống tệp liên quan, kiểm tra sau từng thao tác.
- Nếu gặp bận, thực hiện chẩn đoán trước khi thử lại.
- Xác nhận các lớp ngoài mount đã giải phóng.
- Yêu cầu tháo an toàn hoặc power-off khi được hỗ trợ.
- Chờ kết quả thành công rồi mới rút đúng thiết bị vật lý.

**Tiêu chí đạt:** Người học giải thích được bằng chứng cho mỗi bước chuyển trạng thái. Chỉ nói “lệnh chạy xong” hoặc “đã chờ lâu” chưa đạt nếu vẫn còn lỗi chưa xử lý.

### 13.3. Bài C — Tạo tình huống bận bằng terminal

Chỉ thực hiện trên ổ thực hành của Bài B, khi không còn công việc khác. Không cần tạo tình huống bằng cách giữ tệp đang ghi hoặc ngắt tiến trình.

1. Trong terminal thứ nhất, chuyển vào một thư mục trên hệ thống tệp thực hành và giữ terminal đó mở.
2. Trong terminal thứ hai, từ ngoài ổ, thử unmount bình thường.
3. Nếu hệ thống báo bận, ghi lại thông báo và dùng `fuser` theo hướng dẫn để quan sát.
4. Trong terminal thứ nhất, chạy `cd /`.
5. Thử unmount lại và đối chiếu kết quả.

Nếu unmount không báo bận như dự kiến, không cố tạo lỗi bằng force, ghi liên tục hoặc thay đổi namespace. Ghi lại khác biệt và kiểm tra môi trường thực hành. Mục tiêu là hiểu quan hệ giữ thư mục, không phải ép máy tạo đúng một thông báo.

## 14. Tình huống để tự phân tích

Đọc từng tình huống độc lập. Trước khi xem phần tự đối chiếu, nêu quyết định tiếp theo và lý do.

### Tình huống 1 — Đã tháo một phân vùng

Một ổ ngoài có hai phân vùng. `udisksctl unmount` cho phân vùng thứ nhất thành công. Phân vùng thứ hai báo bận do chương trình sao lưu còn chạy. Người dùng muốn rút cả ổ vì các tệp vừa chép nằm ở phân vùng thứ nhất.

**Cần trả lời:** Có thể rút không? Trạng thái hiện tại cần ghi nhận thế nào? Bước tiếp theo là gì?

### Tình huống 2 — sync đã trả về

Người dùng chạy `sync`, thấy terminal trả prompt và chuẩn bị rút SSD ngoài. Trình soạn thảo vẫn mở tệp trên SSD; tính năng tự lưu còn hoạt động.

**Cần trả lời:** Điều kiện nào chưa đáp ứng? `sync` đã giải quyết được phần nào?

### Tình huống 3 — RM bằng 0

Một SSD ngoài có `TRAN=usb`, `RM=0`, model và serial trùng với ổ được bàn giao. Người dùng cho rằng đây là ổ trong nên không cần thao tác tháo.

**Cần trả lời:** Suy luận sai ở đâu? Cần đối chiếu thêm những gì trước khi thao tác?

### Tình huống 4 — Điểm gắn không còn xuất hiện

Sau khi gặp thông báo bận, người dùng chạy lazy unmount. Điểm gắn không còn trong đầu ra kiểm tra hiện tại. Một tiến trình trước đó vẫn giữ tệp.

**Cần trả lời:** Vì sao chưa được kết luận có thể rút? Cần tránh điều gì khi xử lý tiếp?

### Tình huống 5 — Mã hóa đã unmount

Hệ thống tệp trong ổ mã hóa đã được unmount, nhưng cây thiết bị vẫn còn ánh xạ đã mở khóa. Người dùng muốn rút cáp để “khóa luôn”.

**Cần trả lời:** Nên thực hiện thứ tự nào? Phân biệt kết thúc truy cập dữ liệu với tháo vật lý ra sao?

### Tình huống 6 — Đầu đọc nhiều khe

Một đầu đọc USB chứa hai thẻ. Thẻ thứ nhất đã hoàn tất công việc; thẻ thứ hai vẫn đang ghi. Công cụ cung cấp thao tác power-off cho drive của thẻ thứ nhất.

**Cần trả lời:** Có nên thực hiện ngay không? Phạm vi phần cứng nào cần được xác định?

### Tình huống 7 — Mount lỗi, df vẫn có số liệu

Quản trị viên thử mount USB vào `/mnt/usb-lab` nhưng lệnh báo lỗi. Sau đó `df -h /mnt/usb-lab` vẫn hiển thị dung lượng lớn và còn trống. Họ định chép bản sao lưu vào thư mục đó.

**Cần trả lời:** Vì sao số liệu này chưa đủ? Lệnh kiểm tra nào giúp xác định đúng điểm gắn?

### Tình huống 8 — Cắm lại và đổi tên

Hôm qua ổ thực hành là `/dev/sdb`. Hôm nay máy có thêm một ổ ngoài khác; sau khi cắm lại, ổ thực hành xuất hiện dưới tên `/dev/sdc`. Một ghi chú cũ vẫn hướng dẫn power-off `/dev/sdb`.

**Cần trả lời:** Cần làm gì với ghi chú cũ? Bằng chứng nào phải được thu thập lại?

## 15. Tự đối chiếu các tình huống

### Tình huống 1

Chưa rút cả ổ. Hiện trạng là một phân vùng đã unmount, một phân vùng còn hoạt động và bận. Hoàn tất hoặc dừng công việc sao lưu theo quy trình được phép, kiểm tra dữ liệu và unmount phân vùng còn lại. Sau đó mới xét các lớp sử dụng khác và thao tác tháo toàn ổ.

Phân vùng thứ nhất không cần mount lại để “quay về ban đầu”. Điều cần bảo vệ là công việc còn đang dùng phần cứng sẽ bị ngắt.

### Tình huống 2

Ứng dụng vẫn có thể ghi tiếp và hệ thống tệp còn mount. `sync` liên quan đến phần ghi đang được đệm, không hoàn tất phiên làm việc của trình soạn thảo và không ngăn lần tự lưu kế tiếp. Lưu, đóng tệp, giải phóng ứng dụng rồi unmount và tháo an toàn theo quy trình.

### Tình huống 3

Cờ `RM` không thay thế thông tin giao tiếp và danh tính thiết bị. SSD ngoài vẫn cần được quản lý khi tháo. Đối chiếu ổ vật lý, dung lượng, model/serial, cấu trúc và các bên đang dùng; không thay đổi quy trình chỉ vì một cột bằng `0`.

### Tình huống 4

Lazy unmount có thể làm mất đường truy cập trong cây mount trước khi mọi tham chiếu hết hiệu lực. Cần bảo toàn kết nối, xác định tiến trình và hoàn tất việc sử dụng còn lại. Không lặp thêm force hoặc rút cáp để biến trạng thái không rõ thành “đã tháo”.

Nếu trạng thái trở nên khó xác minh, chuyển cho người quản trị có đủ quyền và thông tin thay vì kết luận từ một lệnh quan sát.

### Tình huống 5

Thứ tự là kết thúc ứng dụng, unmount hệ thống tệp, khóa lớp mã hóa theo công cụ quản lý, kiểm tra các bên sử dụng khác rồi tháo toàn ổ. Rút cáp có thể làm ánh xạ biến mất do thiết bị không còn; đó không phải bằng chứng quy trình khóa đã hoàn tất bình thường.

### Tình huống 6

Chưa power-off khi chưa xác định tác động lên thẻ còn đang ghi. Cần biết đầu đọc quản lý nguồn và các drive ra sao, thao tác nào chỉ tháo thẻ và thao tác nào ngắt cả thiết bị vật lý. Hoàn tất các công việc có thể bị ảnh hưởng trước khi ngắt phần cứng dùng chung.

### Tình huống 7

Thư mục điểm gắn vẫn nằm trên một hệ thống tệp cha khi mount USB thất bại. Số liệu `df` có thể thuộc ổ hệ thống. Dùng `findmnt --mountpoint /mnt/usb-lab` với các cột nguồn, đích, loại và tùy chọn để xác minh đúng mount, đồng thời xử lý lỗi mount ban đầu trước khi chép.

Không bắt đầu ghi chỉ vì thư mục tồn tại và có dung lượng trống.

### Tình huống 8

Ghi chú chứa tên thiết bị cũ không được dùng làm lệnh cho phiên hiện tại. Nhận diện lại cả hai ổ bằng thông tin đang có, xác nhận quan hệ với phần cứng rồi mới chọn đối tượng. Cập nhật ghi chép phiên thao tác bằng danh tính và trạng thái mới; tránh đổi nhầm trạng thái ổ đang mang tên `/dev/sdb` hôm nay.

## 16. Phiếu kiểm tra cho một phiên thao tác thực tế

| Thời điểm | Điều cần xác nhận | Nếu chưa xác nhận được |
|---|---|---|
| Trước sử dụng | Quyền thao tác, dữ liệu cần giữ và đúng thiết bị | Chỉ quan sát, chưa ghi hoặc chuẩn bị lại |
| Trước mount | Đúng lớp chứa hệ thống tệp, trạng thái và lỗi hiện có | Thu thập thêm thông tin |
| Sau mount | Đúng nguồn, đúng điểm gắn, tùy chọn phù hợp | Chưa bắt đầu ghi |
| Sau sao chép | Kết quả tác vụ, dữ liệu cần kiểm tra và lỗi | Giữ kết nối, xử lý công việc |
| Trước unmount | Ứng dụng đã lưu/đóng, tác vụ nền đã giải phóng | Hoàn tất bên sử dụng |
| Sau unmount | Mọi điểm gắn liên quan đã tháo bình thường | Xử lý từng phần còn hoạt động |
| Trước tháo toàn ổ | Không còn lớp sử dụng khác, đúng phạm vi phần cứng | Xác định hoặc phối hợp quản trị |
| Trước rút | Thao tác tháo an toàn đã hoàn tất | Chưa rút vật lý |

Một bản ghi phiên thao tác có thể ngắn nhưng phải giữ được chuỗi bằng chứng: **đúng thiết bị nào, đã dùng qua lớp nào, đã giải phóng phần nào và kết quả tháo cuối cùng là gì**. Đây là thông tin giúp bàn giao rõ ràng khi ổ cần được chuyển sang máy khác hoặc khi một bước chưa hoàn tất.

Để tra cứu đúng tùy chọn trên máy đang dùng, xem `man lsblk`, `man findmnt`, `man mount`, `man umount`, `man fuser` và `udisksctl help`. Có thể đọc thêm [tùy chọn journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html) và [cách hiển thị swap với swapon](https://man7.org/linux/man-pages/man8/swapon.8.html) khi cần đối chiếu các lệnh quan sát trong bài.
