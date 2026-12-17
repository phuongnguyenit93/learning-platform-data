# Khôi phục hệ thống sau mất điện, lỗi ổ đĩa hoặc hỏng hệ thống tệp

## 1. Mục tiêu và nguyên tắc cứu hộ

Trong quản trị Linux, **cứu được dữ liệu** và **làm máy khởi động lại** là hai mục tiêu khác nhau. Một máy có thể khởi động được nhưng cơ sở dữ liệu đã mất giao dịch; ngược lại, hệ điều hành có thể không khởi động dù dữ liệu người dùng vẫn còn nguyên.

Bài thuộc chương **Cứu hộ hệ thống** của nội dung quản trị hệ điều hành Linux, lấy Ubuntu làm môi trường thực hành. Sau bài này, bạn cần:

- Phân biệt dấu hiệu mất điện, lỗi đường truyền/ổ lưu trữ và lỗi cấu trúc hệ thống tệp.
- Chọn giữa phục hồi từ bản sao lưu, tạo ảnh cứu hộ và sửa bản sao.
- Hiểu vì sao phải kiểm tra ngoại tuyến, đúng loại hệ thống tệp và đúng tầng lưu trữ.
- Thực hành một quy trình ext4 trên **tệp ảnh dùng một lần**, không sửa ổ đĩa thật.
- Xác nhận cả dữ liệu lẫn dịch vụ trước khi đưa hệ thống trở lại hoạt động.

> Chỉ cứu hộ hệ thống và dữ liệu bạn được phép quản trị. Với dữ liệu duy nhất, dữ liệu quan trọng hoặc thiết bị có dấu hiệu hỏng vật lý, dừng thử nghiệm và chuyển cho người có chuyên môn. Một thao tác đọc cũng có thể làm ổ đang suy yếu hỏng thêm.

**Thứ tự ưu tiên: bảo toàn nguồn → tạo bản sao → thử trên bản sao làm việc → kiểm tra dữ liệu → khôi phục dịch vụ.** Không đảo thành “chạy một lệnh sửa cho máy lên trước”.

## 2. Hiểu đúng sự cố trước khi sửa

### 2.1. Mất điện không đồng nghĩa hỏng ổ

Khi mất điện, dữ liệu còn trong bộ đệm có thể chưa tới thiết bị lưu trữ. Ứng dụng cũng có thể mới ghi một phần nghiệp vụ gồm nhiều thao tác. Hệ thống tệp có journal giúp khôi phục tính nhất quán của cấu trúc, nhưng không thay thế bản sao lưu hoặc cơ chế phục hồi giao dịch của ứng dụng.

Ví dụ: một tệp cấu hình vẫn có inode và tên hợp lệ, nhưng nội dung có thể chưa chứa lần thay đổi cuối cùng. Vì vậy, kiểm tra cấu trúc thành công chưa chứng minh cấu hình hay dữ liệu nghiệp vụ đúng.

Với ext4, ngay cả mount “chỉ đọc” vẫn có thể phát lại journal và ghi vào thiết bị. Tùy chọn `ro,noload` tránh việc đó, nhưng bỏ qua journal có thể để lại một góc nhìn chưa nhất quán. Đây là lựa chọn bảo toàn khi khảo sát **bản sao**, không phải cách sửa hoặc cách vận hành lâu dài. [Tài liệu ext4 của Linux kernel](https://docs.kernel.org/admin-guide/ext4.html)

### 2.2. Ba nhóm vấn đề thường gặp

| Dấu hiệu | Giả thuyết cần kiểm tra | Hướng xử lý ban đầu |
| --- | --- | --- |
| Máy mất điện rồi yêu cầu kiểm tra hệ thống tệp, không có dấu hiệu I/O khác | Tắt máy không sạch hoặc sai lệch cấu trúc | Bảo toàn dữ liệu, kiểm tra ngoại tuyến trên bản sao |
| Kernel báo `I/O error`, timeout, reset thiết bị; ổ biến mất, đọc rất chậm | Ổ, cáp, nguồn, bộ điều khiển hoặc đường truyền | Ưu tiên thu nhận dữ liệu; không chạy sửa cấu trúc trên nguồn |
| Máy vào emergency mode nhưng thiết bị đọc ổn định | Mount lỗi, UUID sai, cấu hình hoặc hệ thống tệp | Đọc thông báo cụ thể, xác định đúng tầng lỗi |
| Phân vùng đầy dung lượng hoặc hết inode | Lỗi tài nguyên, chưa đủ cơ sở kết luận hỏng cấu trúc | Chẩn đoán dung lượng/inode, không vội chạy công cụ sửa |
| Hệ thống tệp sạch nhưng ứng dụng không chạy | Dữ liệu ứng dụng, quyền, cấu hình hoặc dịch vụ | Kiểm tra ở tầng ứng dụng sau khi bảo toàn |

Đây là bảng định hướng, không phải chẩn đoán tự động. Một lần mất điện có thể đồng thời làm lộ ra ổ đã suy yếu hoặc lỗi bộ điều khiển.

### 2.3. Tách bốn mức “thành công”

1. **Thiết bị đọc được:** chưa chắc mọi vùng đều đọc được.
2. **Hệ thống tệp nhất quán:** chưa chắc nội dung từng tệp đúng.
3. **Nội dung dữ liệu hợp lệ:** chưa chắc dịch vụ dùng đúng cấu hình.
4. **Dịch vụ vận hành đúng:** còn cần xác nhận nghiệp vụ và theo dõi lỗi tái diễn.

Mọi báo cáo cứu hộ nên nói rõ đã kiểm chứng tới mức nào.

## 3. Ứng phó ban đầu: giảm thay đổi và giữ bằng chứng

### 3.1. Việc nên làm

- Ghi lại thời điểm, triệu chứng, thông báo lỗi nguyên văn và thay đổi gần nhất.
- Hạn chế ghi mới. Với máy chủ, cô lập luồng ghi và dừng ứng dụng theo quy trình sự cố đã được phê duyệt; chú ý cơ chế failover để không phát sinh hai máy cùng ghi.
- Kiểm tra bản sao lưu: lần hoàn thành gần nhất, độ mới dữ liệu, khả năng phục hồi và nơi chứa độc lập với thiết bị lỗi.
- Chuẩn bị môi trường Ubuntu Live/Rescue tương thích, nơi lưu bản sao và nhật ký trên thiết bị khỏe.
- Trước khi làm việc ngoại tuyến, xác nhận nguồn không được mount và không bị desktop, dịch vụ hoặc máy khác tự động truy cập.

Nếu phân vùng gốc của hệ điều hành đang bị ảnh hưởng, không cố sửa nó từ chính hệ điều hành đang sử dụng nó. Khởi động môi trường cứu hộ được chuẩn bị trước, tránh mở ổ trong trình quản lý tệp vì có thể kích hoạt mount.

### 3.2. Những việc dễ làm mất cơ hội phục hồi

- Khởi động lại nhiều lần chỉ để thử xem máy có tự hết lỗi không.
- Cài thêm gói, cập nhật hệ điều hành hoặc ghi nhật ký lên chính ổ nghi hỏng.
- Chạy benchmark, quét bề mặt toàn ổ, bài kiểm tra ghi hoặc self-test dài trước khi có bản sao.
- Bỏ qua cảnh báo chỉ đọc và ép hệ thống tệp trở lại ghi.
- Chạy `mkfs`, tạo lại phân vùng, TRIM/discard hoặc công cụ “sửa mọi thứ” trên nguồn.
- Cho công cụ tự đồng ý mọi thay đổi khi chưa hiểu dữ liệu có thể bị bỏ hoặc nối lại như thế nào.

Nếu ổ phát tiếng bất thường, không được nhận diện ổn định hoặc dữ liệu không có bản thay thế, nên dừng truy cập và nhờ dịch vụ phục hồi phù hợp. Không mở vỏ ổ hay thử các mẹo tác động vật lý.

## 4. Khảo sát chỉ đọc và xác định đúng đối tượng

Các lệnh sau chỉ hiển thị thông tin; chúng **không phải bộ lệnh phải chạy hết trên một ổ đang suy yếu**. Ưu tiên dữ liệu sẵn có và tránh đọc lặp không cần thiết.

~~~bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS,MODEL,SERIAL
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo dmesg --level=err,warn
~~~

Đối chiếu dung lượng, model, serial, UUID và sơ đồ tầng lưu trữ. Tên thiết bị có thể đổi sau khi khởi động lại, nên không nhận diện nguồn chỉ bằng một tên như “ổ thứ hai”.

Nếu còn chạy hệ điều hành gốc và nhật ký được giữ trên ổ khỏe, có thể đọc thông tin lần khởi động trước:

~~~bash
journalctl -k -b -1 --no-pager
~~~

Lệnh này không luôn có kết quả: journal có thể không lưu bền vững, hoặc bạn đang ở phiên Live. Nhật ký kernel của phiên Live chỉ phản ánh kernel của phiên Live; muốn đọc log cũ phải dùng bản sao dữ liệu log đã thu nhận, không tự mount nguồn để tìm thêm.

Với hệ thống tệp đang mount, `df -hT` và `df -i` giúp phân biệt đầy dung lượng với hết inode. Chúng không kiểm tra cấu trúc và không chứng minh thiết bị khỏe.

### 4.1. Đọc sức khỏe thiết bị có giới hạn

Khi thiết bị còn phản hồi ổn định, người quản trị có thể đọc báo cáo SMART/NVMe bằng công cụ phù hợp, chẳng hạn chế độ báo cáo `smartctl -x`, sau khi nhận diện đúng ổ vật lý. Dữ liệu sức khỏe là một bằng chứng bổ sung; không dùng chữ `PASSED` để phủ nhận các lỗi I/O đang xuất hiện. Không khởi chạy kiểm tra dài trên thiết bị nghi suy yếu trước khi bảo toàn dữ liệu. [Ubuntu: smartctl](https://manpages.ubuntu.com/manpages/noble/man8/smartctl.8.html)

Không đưa một tên thiết bị đoán mò vào lệnh. Trong môi trường RAID phần cứng, USB bridge hoặc ổ mạng, báo cáo nhìn thấy có thể không phản ánh đầy đủ từng ổ thành viên.

### 4.2. Xác định tầng chứa hệ thống tệp

Một sơ đồ thường gặp:

~~~text
Ổ vật lý
└── Bảng phân vùng
    └── Phân vùng mã hóa LUKS
        └── LVM physical volume / volume group
            └── Logical volume
                └── ext4
                    └── Điểm mount
~~~

Cũng có thể có RAID, multipath, volume đám mây hoặc nhiều thiết bị Btrfs. Không áp dụng sơ đồ trên như thể máy nào cũng giống nhau.

**Công cụ kiểm tra hệ thống tệp phải nhận đúng đối tượng chứa hệ thống tệp.** Không chạy trình kiểm tra ext4 lên toàn ổ có bảng phân vùng, lên vỏ LUKS còn khóa hay lên một thành viên RAID rời rạc. Nếu chưa hiểu tầng ánh xạ, dừng ở khảo sát và thu nhận dữ liệu; không tự lắp ghép hoặc sửa metadata của các tầng đó.

## 5. Chọn chiến lược: phục hồi bản sao lưu hay cứu dữ liệu

### 5.1. Khi có bản sao lưu đã kiểm thử

Nếu thiết bị có dấu hiệu hỏng và bản sao lưu đáp ứng yêu cầu mất dữ liệu cho phép, thường nên:

1. Giữ nguyên nguồn để còn khả năng điều tra hoặc trích xuất phần dữ liệu mới hơn.
2. Thay thiết bị lỗi hoặc tạo volume mới.
3. Khôi phục vào môi trường cách ly.
4. Kiểm tra dữ liệu và ứng dụng.
5. Chuyển dịch vụ có kiểm soát, tránh ghi đè nguồn cũ.

Đây là quyết định theo giá trị dữ liệu, thời gian khôi phục và độ tin cậy của backup, không phải cuộc thi sửa được ổ bằng mọi giá. Snapshot nằm cùng thiết bị hỏng không phải bản sao độc lập.

### 5.2. Khi cần tạo ảnh cứu hộ

GNU ddrescue sao chép dữ liệu sang nơi khác, ưu tiên những vùng có thể đọc; mapfile lưu tiến độ để tiếp tục đúng phiên cứu hộ. Công cụ này không sửa cấu trúc hay phục hồi tên tệp. Không tái dùng mapfile của sự cố khác. [Ubuntu: ddrescue](https://manpages.ubuntu.com/manpages/noble/man1/ddrescue.1.html)

Mô hình lưu trữ nên tách rõ:

~~~text
Nguồn nghi lỗi
    │ thu nhận có kiểm soát
    ▼
Ảnh thu nhận + mapfile + nhật ký        ← giữ nguyên
    │ sao chép
    ▼
Bản sao làm việc                       ← kiểm tra / sửa ở đây
    │ trích xuất
    ▼
Dữ liệu khôi phục trên nơi lưu khỏe    ← kiểm chứng riêng
~~~

Trước khi thu nhận thật, phải biết chắc:

- Đâu là nguồn, đâu là đích; hai bên không trùng hoặc chồng lấn.
- Đích ở trên thiết bị khỏe, đủ chỗ và hỗ trợ kích thước tệp ảnh.
- Ảnh bao phủ toàn ổ hay chỉ một hệ thống tệp; ảnh toàn ổ còn chứa bảng phân vùng và các tầng khác.
- Khóa mã hóa, cấu hình RAID/LVM và thông tin ánh xạ cần được bảo toàn ra sao.
- Khi nào phải dừng vì nguồn xuống cấp hoặc vì thao tác tiếp theo vượt khả năng hiện có.

Không dùng đọc băm toàn bộ ổ đang suy yếu chỉ để có một “checksum nguồn” trước khi cứu dữ liệu: thao tác đó cũng phải đọc toàn nguồn. Có thể băm ảnh thu nhận trên nơi lưu khỏe để theo dõi việc bảo toàn, đồng thời giữ mapfile và thông tin vùng chưa đọc được. Một ảnh có checksum ổn định vẫn có thể thiếu dữ liệu từ nguồn.

Bài này không cung cấp lệnh ghi lên thiết bị thật. Cú pháp và chiều nguồn–đích sẽ được thực hành bằng tệp ảnh ở phần 7.

## 6. Kiểm tra và sửa theo loại hệ thống tệp

### 6.1. Không có một lệnh sửa dùng cho mọi trường hợp

`fsck` là đầu mối gọi chương trình kiểm tra phù hợp, không phải thuật toán sửa chung cho mọi loại hệ thống tệp. Chọn công cụ sau khi đã biết định dạng và xác nhận đối tượng ngoại tuyến. [Ubuntu: fsck](https://manpages.ubuntu.com/manpages/noble/man8/fsck.8.html)

| Loại | Hướng khảo sát trên bản sao | Cảnh báo cần nhớ |
| --- | --- | --- |
| ext2/ext3/ext4 | `e2fsck -f -n` với ảnh chứa trực tiếp hệ thống tệp | Không dùng lên XFS/Btrfs hoặc đối tượng đang mount |
| XFS | `xfs_repair -n`; ảnh tệp thường cần thêm `-f` | Chưa sửa ở chế độ này; log bẩn cần xử lý riêng |
| Btrfs | `btrfs check --readonly` trên bản sao ngoại tuyến được chuẩn bị đúng | Không bật `--repair` như bước thử mặc định |

Với XFS, `-L` xóa log và có thể làm mất dữ liệu. Không dùng nó chỉ vì chế độ kiểm tra báo log bẩn. [Ubuntu: xfs_repair](https://manpages.ubuntu.com/manpages/noble/man8/xfs_repair.8.html)

Tài liệu Btrfs cảnh báo chỉ dùng chế độ sửa khi có hướng dẫn chuyên môn phù hợp. Với hệ thống nhiều thiết bị phải bảo toàn cả tập thiết bị, tránh để thao tác trên bản sao vô tình nhìn thấy và tác động tới nguồn. [Btrfs: btrfs-check](https://btrfs.readthedocs.io/en/latest/btrfs-check.html)

### 6.2. Những điểm cần nhớ với ext4

- `-n`: mở chỉ đọc và từ chối sửa; `-f`: kiểm tra dù cờ trạng thái có vẻ sạch.
- Bỏ `-n` có thể làm thay đổi bản sao. Không mặc định thêm `-y` để tự đồng ý.
- Không kiểm tra hệ thống tệp đang mount; kết quả khi đó không đáng tin.
- Lỗi superblock không có nghĩa nên định dạng lại. Khôi phục từ superblock dự phòng cần đúng hình học và tính năng, không lấy số block từ một ví dụ trên mạng.

Mã thoát có thể kết hợp theo bit:

| Mã | Ý nghĩa |
| --- | --- |
| 0 | Không phát hiện lỗi |
| 1 | Đã sửa lỗi |
| 2 | Đã sửa, cần khởi động lại |
| 4 | Còn lỗi chưa sửa |
| 8 | Lỗi thực thi |
| 16 | Sai cách gọi |
| 32 | Bị hủy |
| 128 | Lỗi thư viện |

Không coi mọi mã khác 0 là cùng một lỗi. Cũng không coi mã 1 là bằng chứng toàn bộ dữ liệu còn nguyên. [Ubuntu: e2fsck](https://manpages.ubuntu.com/manpages/noble/man8/e2fsck.8.html)

## 7. Thực hành an toàn: quy trình cứu hộ ext4 bằng tệp ảnh

### 7.1. Tình huống và giới hạn

Bạn cần diễn tập quy trình “bảo toàn → bản sao làm việc → kiểm tra → trích xuất”. Dữ liệu mẫu là một tệp văn bản, nằm trong ảnh ext4 128 MiB.

- Dùng Ubuntu thử nghiệm hoặc máy ảo khỏe, có khoảng 1 GiB dung lượng trống.
- Không làm bài trên máy đang có sự cố.
- Không có lệnh nào bên dưới nhận đường dẫn thiết bị trong `/dev`.
- Sau bước cài gói, không cần quyền root, không mount và không tạo loop device.
- Ảnh được tạo mới để học. Việc đánh dấu trạng thái không sạch **không mô phỏng đầy đủ mất điện, sector hỏng hoặc hỏng journal**.
- Chạy từng khối trong **cùng một terminal Bash**. Nếu bước chuẩn bị thất bại, dừng; không dán tiếp các khối sau.

Cài công cụ trên môi trường học, không phải lên ổ cần cứu:

~~~bash
sudo apt update
sudo apt install --no-install-recommends e2fsprogs gddrescue
~~~

Gói Ubuntu tên `gddrescue`, chương trình chạy tên `ddrescue`.

### 7.2. Tạo dữ liệu mẫu và ảnh nguồn

~~~bash
umask 077
LAB=$(mktemp -d /tmp/linux-rescue-XXXXXX)
printf 'Thu muc lab: %s\n' "$LAB"

mkdir "$LAB/seed" "$LAB/out"
printf 'Ban ghi mau da duoc xac nhan.\n' > "$LAB/seed/record.txt"

truncate -s 128M "$LAB/source.img"
mkfs.ext4 -F -d "$LAB/seed" "$LAB/source.img"
sha256sum "$LAB/source.img" > "$LAB/source.sha256"
chmod a-w "$LAB/source.img"
~~~

`mkfs.ext4` ở đây **tạo** hệ thống tệp mới trong tệp vừa tạo; đây không phải lệnh khôi phục. `-d` chép dữ liệu mẫu vào ảnh khi tạo. Chỉ dùng `-F` trong bài này với đường dẫn ảnh cố định; tuyệt đối không thay bằng ổ thật. [Ubuntu: mke2fs](https://manpages.ubuntu.com/manpages/noble/man8/mke2fs.8.html)

Quyền chỉ đọc giúp tránh ghi nhầm thông thường, không phải bảo vệ tuyệt đối trước root hoặc người có thể đổi quyền.

### 7.3. Thu nhận và giữ bản gốc

~~~bash
ddrescue -n "$LAB/source.img" "$LAB/acquired.img" "$LAB/rescue.map"
~~~

Đọc phần tổng kết: với nguồn mẫu khỏe, mong đợi sao chép đủ 128 MiB, không còn vùng chưa cứu. `-n` bỏ pha scraping, không có nghĩa “chỉ sao chép một lượt” hay “không đọc lại chỗ nào”.

Để quan sát việc dùng lại tiến độ, chạy lại **đúng cùng bộ ba tệp**:

~~~bash
ddrescue -n "$LAB/source.img" "$LAB/acquired.img" "$LAB/rescue.map"
cmp "$LAB/source.img" "$LAB/acquired.img"
echo "$?"
~~~

Trong bài này, `cmp` không in gì và mã 0 nghĩa là hai tệp giống từng byte. Nếu không phải 0, dừng trước khi sang bước kế tiếp.

Với nguồn thật có vùng không đọc được, không thể đòi hỏi phép so sánh này. Phải dựa thêm vào mapfile, vùng thiếu và các kiểm tra nội dung; tiến trình kết thúc bình thường chưa đủ để kết luận đã thu nhận đủ.

~~~bash
sha256sum "$LAB/acquired.img" > "$LAB/acquired.sha256"
chmod a-w "$LAB/acquired.img"

cp --reflink=never --sparse=always "$LAB/acquired.img" "$LAB/work.img"
chmod u+w "$LAB/work.img"
~~~

Từ đây, `acquired.img` là ảnh được bảo toàn; chỉ sửa `work.img`. Không dùng hard link thay cho sao chép vì hard link vẫn trỏ đến cùng dữ liệu.

### 7.4. Tạo trạng thái diễn tập trên bản sao dùng một lần

~~~bash
debugfs -w -R "dirty" "$LAB/work.img"
~~~

Lệnh `dirty` bỏ cờ hợp lệ của hệ thống tệp trong ảnh làm việc. Đây là thay đổi có chủ đích duy nhất của tình huống diễn tập, **không tạo hỏng vật lý và không xóa dữ liệu mẫu**. Không chạy lệnh này với ảnh bảo toàn hoặc dữ liệu thật. [Ubuntu: debugfs](https://manpages.ubuntu.com/manpages/jammy/man8/debugfs.8.html)

### 7.5. Kiểm tra trước khi cho phép ghi

~~~bash
e2fsck -f -n "$LAB/work.img" > "$LAB/check-before.log" 2>&1
CHECK_RC=$?
cat "$LAB/check-before.log"
printf 'Ma kiem tra: %s\n' "$CHECK_RC"
~~~

Ghi nhận trạng thái, các bước kiểm tra và mã thoát. Vì chỉ thay cờ trạng thái, có thể không phát hiện sai lệch cấu trúc và mã thoát vẫn là 0. **Không yêu cầu phải có mã 4 hoặc thông báo mất tệp để coi bài thực hành đúng.**

Nếu có lỗi thực thi, lỗi định dạng không mong đợi hoặc thông báo không hiểu, dừng tại đây. Không đổi sang tự đồng ý để che lỗi.

Sau khi xác nhận đúng tệp ảnh, không mount và chỉ có dữ liệu mẫu, cho phép công cụ kiểm tra/cập nhật bản sao:

~~~bash
e2fsck -f "$LAB/work.img"
REPAIR_RC=$?
printf 'Ma sau xu ly: %s\n' "$REPAIR_RC"

e2fsck -f -n "$LAB/work.img" > "$LAB/check-after.log" 2>&1
AFTER_RC=$?
cat "$LAB/check-after.log"
printf 'Ma kiem tra lai: %s\n' "$AFTER_RC"
~~~

Với ảnh mẫu này, mong đợi lần kiểm tra cuối không còn lỗi cấu trúc. Nếu có câu hỏi sửa không mong đợi, đọc rõ nội dung trước khi quyết định; có thể dừng và tạo lại bản sao làm việc từ ảnh bảo toàn. Không suy diễn rằng thành công ở bài mẫu chứng minh bạn có thể sửa mọi ảnh ext4 hỏng.

### 7.6. Trích xuất dữ liệu và kiểm tra bảo toàn

Không cần mount ảnh để lấy tệp mẫu:

~~~bash
debugfs -R "dump /record.txt $LAB/out/record.txt" "$LAB/work.img"

cmp "$LAB/seed/record.txt" "$LAB/out/record.txt"
CONTENT_RC=$?
printf 'Doi chieu noi dung: %s\n' "$CONTENT_RC"

sha256sum -c "$LAB/source.sha256"
sha256sum -c "$LAB/acquired.sha256"
~~~

Không có `-w`, debugfs mở ảnh chỉ đọc; `dump` ghi tệp trích xuất ra thư mục đích. Lệnh dùng đường dẫn lab không có khoảng trắng để tránh nhầm cách phân tích đối số bên trong yêu cầu debugfs.

Tiêu chí tự đối chiếu:

- `CONTENT_RC=0`: nội dung tệp mẫu khớp.
- Hai ảnh được bảo toàn đều báo `OK`.
- Ảnh làm việc có thể khác checksum ảnh thu nhận do đã cập nhật metadata, không phải mặc nhiên thất bại.
- Nhật ký kiểm tra được giữ ngoài ảnh làm việc.
- Không có thiết bị thật nào được ghi hoặc mount.

Không in sẵn UUID, số inode hay toàn bộ đầu ra kỳ vọng: các giá trị đó phụ thuộc phiên bản công cụ và lần tạo ảnh.

Thư mục nằm trong `/tmp`, có thể mất khi khởi động lại. Nếu muốn giữ kết quả học tập, chép riêng nhật ký ra nơi an toàn; không xem đây là nơi chứa backup lâu dài.

## 8. Từ bản sao đã xử lý tới hệ thống vận hành

Bài thực hành chỉ có một tệp. Hệ thống thật cần kiểm chứng nhiều tầng hơn.

### 8.1. Kiểm tra dữ liệu

- Kiểm tra danh mục dữ liệu quan trọng, kích thước, thời điểm và quyền truy cập.
- So sánh checksum với bản tin cậy nếu có; không tự tạo checksum mới rồi coi đó là bằng chứng nội dung cũ đúng.
- Mở tệp bằng ứng dụng tương ứng trong môi trường cách ly.
- Với cơ sở dữ liệu, sử dụng quy trình phục hồi và kiểm tra nhất quán riêng của hệ quản trị; tránh khởi chạy dịch vụ trực tiếp trên ảnh bảo toàn.
- Xem xét các tệp được nối lại trong `lost+found` nếu có; tên và đường dẫn ban đầu có thể không được giữ nguyên. Việc xuất hiện tệp ở đó không đảm bảo toàn vẹn nội dung.

Nếu hỏng cấu trúc nặng, mục tiêu hợp lý có thể là trích xuất dữ liệu sang hệ thống tệp mới, thay vì tiếp tục dùng bản đã sửa. Không ghi đè bản sao tốt cuối cùng trong quá trình thử.

### 8.2. Kiểm tra hệ điều hành và dịch vụ

Chỉ thực hiện sau khi đã có đích phục hồi phù hợp và kiểm tra dữ liệu:

1. Kiểm tra cấu hình mount, UUID, quyền, chủ sở hữu và các tệp cấu hình cần thiết.
2. Khởi động trong môi trường hoặc cửa sổ bảo trì được kiểm soát.
3. Đọc lỗi kernel và dịch vụ; xác nhận không phát sinh lại I/O error.
4. Kiểm tra dịch vụ thiết yếu bằng `systemctl --failed` và trạng thái từng dịch vụ liên quan.
5. Thử nghiệp vụ đọc/ghi đại diện, xác nhận với người phụ trách dữ liệu.
6. Tạo bản sao lưu mới và thử phục hồi một phần trước khi kết thúc sự cố.

Nếu hệ thống tệp đã ổn nhưng vẫn không boot, chuyển sang chẩn đoán cấu hình khởi động, initramfs hoặc bootloader đúng phạm vi. Không cài lại bootloader như phản xạ cho mọi lỗi mất điện.

## 9. Ngăn tái diễn và lập biên bản

### 9.1. Biện pháp phòng ngừa

- Có backup độc lập, theo phiên bản và đã diễn tập phục hồi.
- Dùng UPS phù hợp, kiểm thử cơ chế tắt máy có kiểm soát.
- Theo dõi lỗi I/O, sức khỏe thiết bị và dung lượng/inode.
- Sửa nguyên nhân nguồn điện, cáp, bộ điều khiển, firmware hoặc thiết bị lỗi trước khi đưa tải trở lại.
- Giữ cấu hình lưu trữ và khóa khôi phục mã hóa ở nơi an toàn, có kiểm soát truy cập.
- Với máy chủ, xác định mức mất dữ liệu và thời gian ngừng dịch vụ chấp nhận được trước khi có sự cố.

RAID hỗ trợ tính sẵn sàng trong một số tình huống, không thay thế backup trước xóa nhầm, hỏng logic hoặc sự cố lan sang nhiều thành viên.

### 9.2. Mẫu biên bản ngắn

~~~text
Phạm vi được phép cứu hộ:
Triệu chứng và thời điểm:
Danh tính nguồn, sơ đồ tầng lưu trữ:
Backup khả dụng và kết quả thử phục hồi:
Ảnh thu nhận, mapfile, vùng chưa đọc được:
Bản sao làm việc và thay đổi đã thực hiện:
Công cụ/phiên bản, mã thoát, vị trí nhật ký:
Dữ liệu đã kiểm chứng / dữ liệu còn nghi vấn:
Thiết bị hoặc nguyên nhân cần thay thế/khắc phục:
Kết quả kiểm tra dịch vụ và người xác nhận:
~~~

Bảo vệ nhật ký và ảnh cứu hộ như dữ liệu gốc vì chúng có thể chứa thông tin riêng tư hoặc bí mật. Không gửi nguyên ảnh cho bên khác khi chưa có ủy quyền.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Sau mất điện, ext4 báo sạch nhưng ứng dụng mất giao dịch cuối. Vì sao hai điều này không mâu thuẫn?
2. Có lỗi I/O liên tục và chưa có backup. Vì sao không nên chạy công cụ sửa cấu trúc ngay?
3. Một ảnh thu nhận có checksum ổn định nhưng mapfile còn vùng chưa cứu. Có thể công bố “đã cứu đủ” không?
4. Trong lab, vì sao không dùng hard link cho `work.img`?
5. Lần kiểm tra cuối thành công, nhưng tệp mẫu không khớp. Kết luận cứu hộ đã hoàn tất được chưa?
6. Ảnh là toàn ổ có nhiều phân vùng. Có nên đưa nguyên ảnh đó vào e2fsck như ảnh trong lab không?

### Gợi ý tự đối chiếu

1. Nhất quán cấu trúc khác với độ bền vững của giao dịch ứng dụng.
2. Thao tác sửa tạo thêm ghi và đọc trên nguồn chưa đáng tin, có thể mất cơ hội cứu dữ liệu; cần bảo toàn và đánh giá chuyên môn trước.
3. Không. Checksum chỉ giúp nhận biết ảnh có bị thay đổi so với lúc băm, không bổ sung những byte chưa đọc được.
4. Hard link cùng trỏ tới một đối tượng dữ liệu; sửa “bản làm việc” sẽ làm đổi bản cần bảo toàn.
5. Chưa. Cần kiểm tra nội dung, tìm bản tin cậy hoặc nêu rõ phần chưa phục hồi được.
6. Không. Phải xác định lớp chứa hệ thống tệp và ranh giới phân vùng trên bản sao trước; lab cố ý dùng ảnh chứa trực tiếp một ext4.

## 11. Tài liệu chính thức để tra cứu

Các liên kết đã được dùng để đối chiếu cơ chế và tùy chọn. Khi thực hành, đọc thêm `man` của phiên bản cài trên môi trường cứu hộ vì tính năng hỗ trợ có thể khác.

- [Ubuntu: fsck](https://manpages.ubuntu.com/manpages/noble/man8/fsck.8.html): trình điều phối kiểm tra theo loại hệ thống tệp.
- [Ubuntu: ddrescue](https://manpages.ubuntu.com/manpages/noble/man1/ddrescue.1.html): sao chép cứu dữ liệu và mapfile.
- [Ubuntu: e2fsck](https://manpages.ubuntu.com/manpages/noble/man8/e2fsck.8.html): kiểm tra ext2/ext3/ext4 và mã thoát.
- [Ubuntu: mke2fs](https://manpages.ubuntu.com/manpages/noble/man8/mke2fs.8.html): tạo ảnh hệ thống tệp cho bài học.
- [Ubuntu: debugfs](https://manpages.ubuntu.com/manpages/jammy/man8/debugfs.8.html): khảo sát, đánh dấu trạng thái mẫu và trích xuất tệp.
- [Linux kernel: ext4](https://docs.kernel.org/admin-guide/ext4.html): journal và ý nghĩa mount chỉ đọc.
- [Ubuntu: xfs_repair](https://manpages.ubuntu.com/manpages/noble/man8/xfs_repair.8.html): chế độ không sửa và rủi ro xóa log.
- [Btrfs: btrfs-check](https://btrfs.readthedocs.io/en/latest/btrfs-check.html): kiểm tra chỉ đọc và cảnh báo chế độ sửa.
- [Ubuntu: smartctl](https://manpages.ubuntu.com/manpages/noble/man8/smartctl.8.html): báo cáo sức khỏe thiết bị.

**Điểm cốt lõi:** cứu hộ tốt không nằm ở việc chạy được nhiều công cụ, mà ở việc giữ nguyên cơ hội phục hồi, chọn đúng đối tượng và chứng minh dữ liệu sử dụng được.

