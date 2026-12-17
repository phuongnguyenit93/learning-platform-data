# So sánh ext4, XFS, Btrfs, FAT và exFAT theo nhu cầu sử dụng

## 1. Mục tiêu: chọn theo yêu cầu, không chọn theo tên quen

Một filesystem quyết định cách tổ chức tệp, metadata, quyền truy cập, cấp phát dung lượng và khôi phục cấu trúc sau sự cố. Chọn đúng cần xét cả ứng dụng, hệ điều hành sẽ đọc đĩa và khả năng vận hành của người quản trị.

Sau bài này, bạn có thể:

- Giải thích điểm phù hợp và giới hạn của ext4, XFS, Btrfs, FAT32 và exFAT.
- Phân biệt journaling, checksum, snapshot, RAID và backup.
- Chọn filesystem cho máy Ubuntu, volume dữ liệu máy chủ hoặc thiết bị trao đổi tệp.
- Kiểm tra kiểu filesystem hiện tại bằng lệnh đọc, không format để thử đoán.
- Viết một quyết định có tiêu chí, giả định và phép kiểm chứng cụ thể.

Môi trường thực hành là Ubuntu 24.04 LTS. Tính năng thực tế phụ thuộc kernel, công cụ userspace, cờ định dạng và cách mount. Tài liệu upstream có thể mô tả tính năng mới hơn bản đang cài; phải đối chiếu phiên bản trước khi triển khai.

Trong bài, **FAT** là tên họ định dạng FAT12, FAT16 và FAT32; phần lựa chọn USB tập trung vào **FAT32**, không coi mọi thành viên FAT có giới hạn giống nhau. Trên Linux, kiểu vfat thường dùng để truy cập FAT với tên dài; vfat không phải một tên khác của exFAT.

Bài này so sánh và khảo sát bằng lệnh đọc. Không cần tạo lại filesystem, chia phân vùng, thu nhỏ volume, chạy sửa lỗi hay thay /etc/fstab.

## 2. Đặt filesystem đúng vị trí trong hệ thống lưu trữ

```text
Đĩa vật lý hoặc đĩa ảo
        |
Phân vùng / RAID / LVM / lớp mã hóa, tùy thiết kế
        |
Filesystem: ext4, XFS, Btrfs, FAT32 hoặc exFAT
        |
Điểm mount trong cây thư mục
        |
Ứng dụng và người dùng
```

Một filesystem có thể nằm trực tiếp trên một phân vùng, logical volume hoặc thiết bị đã mở khóa. Btrfs còn có cơ chế quản lý nhiều thiết bị bên trong nó. Không phải sơ đồ nào cũng có đầy đủ các lớp.

Phân biệt những câu hỏi sau:

| Câu hỏi | Thuộc lớp nào? |
|---|---|
| Ổ SSD hay HDD, độ trễ bao nhiêu? | Thiết bị và hạ tầng lưu trữ. |
| Dùng GPT hay MBR? | Bảng phân vùng. |
| Volume có được mã hóa bằng LUKS không? | Lớp mã hóa theo thiết kế. |
| Có quyền uid/gid, symlink và snapshot không? | Filesystem và các tính năng được bật. |
| Tệp xuất hiện ở /srv/data hay /media/... ? | Mount và cấu hình hệ thống. |
| Ứng dụng đã ghi bền dữ liệu khi mất điện chưa? | Ứng dụng, filesystem và toàn bộ đường I/O. |

Đổi kiểu phân vùng không chuyển ext4 thành exFAT. Đổi mount option cũng không biến FAT32 thành filesystem có quyền Linux được lưu riêng cho từng tệp.

Các filesystem trong bài không tự tạo một kênh chia sẻ mạng. Nếu máy Ubuntu chia sẻ thư mục qua SMB, máy khách Windows truy cập giao thức SMB; nó không cần đọc trực tiếp ext4 hoặc XFS trên ổ của máy chủ. Chọn exFAT chỉ vì có người dùng Windows qua mạng là nhầm hai lớp tương thích.

## 3. Sáu câu hỏi trước khi chọn

### 3.1. Ai sẽ đọc và ghi trực tiếp thiết bị?

Liệt kê đầy đủ hệ điều hành và thiết bị: Ubuntu, Windows, macOS, TV, máy ảnh, bộ ghi hình hoặc firmware. “USB đọc được trên máy tính” chưa chứng minh TV hay máy ảnh hỗ trợ định dạng đó.

Cần phân biệt đọc và ghi. Một driver bên thứ ba có thể không đáp ứng toàn bộ tính năng hoặc quy trình phục hồi của filesystem Linux. Đừng coi việc cài thêm driver ở một máy là tương đương hỗ trợ mặc định trên mọi máy sẽ sử dụng ổ.

### 3.2. Có ràng buộc về nội dung và metadata không?

Ghi kích thước tệp lớn nhất, số lượng tệp, tên có phân biệt hoa/thường, symlink, hard link, uid/gid, mode, ACL và extended attributes cần giữ.

Một bản sao có đầy đủ byte nội dung nhưng mất executable bit hoặc symlink có thể không còn dùng được như cây ứng dụng Linux ban đầu.

### 3.3. Dữ liệu được ghi theo kiểu nào?

Một kho video lớn, thư mục mã nguồn nhiều tệp nhỏ và cơ sở dữ liệu cập nhật ngẫu nhiên liên tục là ba workload khác nhau. Cần biết kích thước I/O, số luồng, mức đồng thời và yêu cầu độ trễ, không chỉ tổng dung lượng đĩa.

### 3.4. Có thật sự cần snapshot, nén hoặc checksum dữ liệu không?

Đây là nhu cầu cụ thể, không phải các dấu cộng miễn phí. Snapshot cần chính sách giữ/xóa; nén cần xét CPU và dữ liệu; checksum chỉ tự sửa được khi có bản đúng để phục hồi theo cơ chế tương ứng.

### 3.5. Dung lượng sẽ tăng hay còn phải giảm?

Dự báo tăng trưởng và cách cấp volume quan trọng hơn một giá trị dung lượng tối đa lý thuyết. Hãy hỏi cả khả năng thu nhỏ, thời gian dừng và phương án chuyển dữ liệu nếu kích thước bố trí không phù hợp.

### 3.6. Ai vận hành và phục hồi?

Chọn filesystem còn là chọn bộ công cụ, kiến thức của đội ngũ, lịch bảo trì và cách kiểm thử khôi phục. Một tính năng mạnh nhưng không có người hiểu quy trình xử lý sự cố có thể làm tăng thời gian gián đoạn.

Chốt **ràng buộc bắt buộc** trước, rồi mới so điểm thuận tiện. Nếu thiết bị chỉ hỗ trợ FAT32, Btrfs có nhiều tính năng hơn cũng không giải quyết được việc thiết bị không đọc nó.

## 4. Bảng định hướng ban đầu

Bảng mô tả cấu hình phổ biến, không thay cho việc kiểm tra feature thực trên volume.

| Tiêu chí | ext4 | XFS | Btrfs | FAT32 | exFAT |
|---|---|---|---|---|---|
| Vai trò thường phù hợp | Filesystem Linux dùng chung, bố trí đơn giản. | Volume Linux với dữ liệu lớn hoặc nhiều I/O đồng thời. | Linux cần subvolume, snapshot, nén và kiểm tra checksum. | Trao đổi với thiết bị cần tương thích FAT32. | Trao đổi tệp lớn giữa các hệ thống có hỗ trợ exFAT. |
| Quyền Linux theo từng tệp | Có. | Có. | Có. | Không lưu như filesystem Linux. | Không lưu như filesystem Linux. |
| Cơ chế cập nhật cấu trúc chính | Journal. | Metadata log/journal. | Copy-on-write và cơ chế giao dịch. | Không có journal kiểu ext4/XFS. | exFAT thông thường không có journal kiểu ext4/XFS. |
| Checksum nội dung tệp thông thường | Không có checksum toàn bộ dữ liệu mặc định. | Không có checksum toàn bộ dữ liệu mặc định. | Có theo cấu hình thông thường; có ngoại lệ. | Không. | Không phải checksum toàn bộ nội dung tệp. |
| Snapshot thư mục/subvolume tích hợp | Không. | Không phải snapshot subvolume kiểu Btrfs. | Có. | Không. | Không. |
| Nén dữ liệu trong filesystem | Không phải tính năng nén trong suốt thông thường. | Không phải tính năng nén trong suốt thông thường. | Có. | Không. | Không. |
| Một tệp lớn hơn 4 GiB | Có, trong giới hạn cấu hình. | Có, trong giới hạn cấu hình. | Có, trong giới hạn cấu hình. | Không. | Có, trong giới hạn thiết bị/driver. |
| Trực tiếp dùng qua nhiều hệ điều hành | Cần kiểm tra hỗ trợ/driver phía ngoài Linux. | Cần kiểm tra hỗ trợ/driver phía ngoài Linux. | Cần kiểm tra hỗ trợ/driver phía ngoài Linux. | Phổ biến, vẫn phải kiểm tra thiết bị. | Phổ biến trên hệ thống hiện đại, vẫn phải kiểm tra thiết bị. |

Các đặc điểm kỹ thuật được giải thích ở từng phần bên dưới. Không dùng bảng như xếp hạng “filesystem tốt nhất”: tiêu chí có trọng số khác nhau theo tình huống.

## 5. Ext4: lựa chọn Linux tổng quát, dễ chuẩn hóa quy trình

### 5.1. Điểm phù hợp

Ext4 phù hợp khi máy chỉ cần ngữ nghĩa tệp Linux đầy đủ và không có yêu cầu bắt buộc về snapshot/nén tích hợp. Đây là ứng viên hợp lý cho máy trạm Ubuntu hoặc volume dữ liệu chung khi đội ngũ muốn quy trình cài đặt, mount, kiểm tra và backup quen thuộc.

Nó hỗ trợ quyền Linux, symlink, hard link và các tính năng metadata cần cho cây hệ thống hoặc mã nguồn. Những nhu cầu này khác với ổ chỉ mang tệp video giữa các máy.

Đừng hiểu “tổng quát” là chậm với mọi workload nặng. Một ứng dụng hoạt động tốt trên ext4 không cần đổi filesystem chỉ vì dung lượng dữ liệu tăng; cần đo giới hạn thật trước.

### 5.2. Journal và checksum có phạm vi

Journal giúp giữ hoặc phục hồi tính nhất quán của cấu trúc sau gián đoạn. Với chế độ phổ biến, không được suy ra toàn bộ nội dung tệp đều được ghi qua journal hoặc mọi lần ghi ứng dụng đều tồn tại sau mất điện.

Ext4 có tính năng checksum metadata, nhưng đó không phải checksum liên tục cho mọi byte của các tệp người dùng. Các feature như fs-verity có phạm vi và cách sử dụng riêng, không làm cho mọi volume ext4 mặc nhiên có kiểm tra dữ liệu kiểu Btrfs. Xem [ext4(5)](https://man7.org/linux/man-pages/man5/ext4.5.html) và [thiết kế journal ext4](https://www.kernel.org/doc/html/v6.8/filesystems/ext4/globals.html).

Nếu yêu cầu là phát hiện dữ liệu tệp âm thầm thay đổi, cần cơ chế phù hợp như checksum ứng dụng, backup có xác minh hoặc thiết kế filesystem cung cấp chức năng đó. Journal không thay thế yêu cầu này.

### 5.3. Tăng và giảm kích thước

Ext4 có thể tăng online khi kernel, feature và lớp bên dưới đáp ứng; việc thu nhỏ filesystem cần thực hiện khi unmount trong quy trình được hỗ trợ. Resize filesystem không tự thay kích thước phân vùng hay LV. Đây là điểm cần ghi trong kế hoạch bố trí, theo [resize2fs](https://manpages.ubuntu.com/manpages/noble/man8/resize2fs.8.html).

Không diễn giải “có thể shrink” thành “cắt LV trước rồi tính tiếp”. Shrink là thay đổi dữ liệu cần backup, xác định thứ tự lớp và thời gian dừng; bài so sánh không thực hành thao tác đó.

### 5.4. Những điểm cần đưa vào dự báo

Ext4 có kế hoạch cấp inode khi tạo filesystem. Volume có rất nhiều tệp nhỏ có thể cạn inode trong khi vẫn còn byte trống. Dung lượng dự trữ và metadata cũng ảnh hưởng số byte người dùng thấy khả dụng.

Vì vậy báo cáo sử dụng cần đọc cả byte và inode, không chỉ kiểm tra một cột Use%. Đừng sửa tỷ lệ dự trữ hoặc tạo lại filesystem ngay khi thấy số liệu khác dung lượng quảng cáo của ổ.

## 6. XFS: tăng trưởng và xử lý đồng thời trên Linux

### 6.1. Điểm phù hợp

XFS là ứng viên đáng đánh giá cho volume dữ liệu lớn, tệp lớn và workload có nhiều hoạt động cấp phát/I/O đồng thời. Thiết kế allocation group tạo khả năng song song trong quản lý cấp phát; metadata log hỗ trợ phục hồi giao dịch cấu trúc. Xem [xfs(5) trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man5/xfs.5.html).

Điều này không chứng minh XFS luôn nhanh hơn ext4 hoặc Btrfs. Một luồng đọc video trên USB chậm, ứng dụng bị giới hạn mạng hoặc cơ sở dữ liệu đang chờ fsync có thể bị chi phối bởi thành phần khác.

Chọn XFS khi cả yêu cầu ứng dụng, bộ công cụ và kế hoạch tăng trưởng phù hợp; sau đó đo trên phần cứng và dữ liệu đại diện.

### 6.2. Metadata log và reflink không phải mọi loại snapshot

XFS có kiểm tra metadata ở định dạng hiện đại và có thể hỗ trợ reflink khi feature tương ứng được bật. Reflink cho phép các tệp chia sẻ extent rồi tách khi ghi, giúp sao chép hiệu quả trong phạm vi hỗ trợ.

Nhưng reflink một tệp không đồng nghĩa filesystem có hệ thống subvolume/snapshot kiểu Btrfs. Snapshot ở lớp LVM hoặc storage vẫn là tính năng của lớp đó. Điều kiện reflink được mô tả trong [mkfs.xfs](https://manpages.ubuntu.com/manpages/noble/man8/mkfs.xfs.8.html).

Không dùng metadata checksum như bằng chứng XFS kiểm tra checksum toàn bộ nội dung tệp thông thường. Nếu ứng dụng cần tính toàn vẹn nội dung, phải thiết kế cơ chế tương ứng.

### 6.3. Tính trước nhu cầu thu nhỏ

XFS thường được mở rộng khi đang mount, sau khi lớp thiết bị nền đã có thêm dung lượng. Công cụ mở rộng không tự cấp thêm dung lượng cho phân vùng/LV.

Với môi trường Ubuntu 24.04 và bộ công cụ nền của bài, hãy lập kế hoạch **không phụ thuộc vào thu nhỏ XFS tại chỗ**. Nếu bắt buộc chuyển sang volume nhỏ hơn, chuẩn bị volume mới, sao chép có kiểm tra và chuyển dịch vụ theo kế hoạch.

Không khẳng định quy tắc của một phiên bản là giới hạn vĩnh viễn của dự án. Tài liệu upstream mới hơn có thể có khả năng thu nhỏ rất giới hạn, chẳng hạn phần allocation group cuối; điều đó không có nghĩa mọi XFS cũ hỗ trợ shrink tùy ý. Luôn đối chiếu kernel và xfsprogs thực tế với [xfs_growfs](https://man7.org/linux/man-pages/man8/xfs_growfs.8.html).

Điểm quyết định thực tế: nếu đội ngũ thường xuyên phải thu hồi dung lượng từ volume và không chấp nhận di chuyển dữ liệu, cần đánh giá yêu cầu đó trước khi chọn XFS.

## 7. Btrfs: tính năng mạnh đi cùng chính sách vận hành

### 7.1. Copy-on-write và bộ tính năng tích hợp

Btrfs dùng copy-on-write: thay đổi dữ liệu/metadata thường được ghi vào vị trí mới thay vì ghi đè trực tiếp bản đang được tham chiếu. Cơ chế này hỗ trợ snapshot, reflink và nhiều tính năng quản lý dữ liệu.

Những điểm nổi bật gồm subvolume, snapshot, checksum dữ liệu/metadata, nén và send/receive. Đây là lý do nên cân nhắc Btrfs khi cần các chức năng đó như một phần quy trình, theo [giới thiệu Btrfs](https://btrfs.readthedocs.io/en/latest/Introduction.html).

Chọn chỉ vì “có nhiều tính năng” là chưa đủ. Cần có quy tắc đặt subvolume, giới hạn snapshot, theo dõi dung lượng, kiểm tra lỗi và khôi phục độc lập.

### 7.2. Snapshot nhanh nhưng không phải bản sao độc lập

Snapshot ban đầu chia sẻ extent với subvolume gốc; nó không sao chép ngay toàn bộ dữ liệu sang một thiết bị khác. Khi dữ liệu thay đổi, các block cũ còn được snapshot tham chiếu có thể tiếp tục chiếm chỗ.

Một snapshot trên cùng filesystem không bảo vệ khỏi mất toàn bộ thiết bị, hỏng các block dùng chung hoặc quyền quản trị bị chiếm. Snapshot phù hợp cho quay lại trạng thái cục bộ và làm điểm cố định phục vụ backup, theo [btrfs-subvolume](https://btrfs.readthedocs.io/en/latest/btrfs-subvolume.html).

Snapshot cũng không tự biến ứng dụng đang ghi thành bản sao nhất quán ở mức nghiệp vụ. Cơ sở dữ liệu hoặc nhiều subvolume liên quan có thể cần cơ chế phối hợp riêng.

### 7.3. Phát hiện khác với tự sửa

Checksum giúp phát hiện dữ liệu hoặc metadata không khớp giá trị dự kiến. Muốn tự sửa một block hỏng cần có bản sao đúng mà Btrfs truy cập được theo profile/cấu hình.

Volume một thiết bị với một bản data không tự sinh dữ liệu đúng từ checksum. Scrub có thể phát hiện lỗi nhưng không có phép màu tái tạo nội dung. Cấu hình NOCOW/NODATASUM còn có thể làm dữ liệu của một số tệp không được checksum như mặc định. Xem [btrfs-scrub](https://btrfs.readthedocs.io/en/latest/btrfs-scrub.html).

Không đồng nhất “hai ổ trong máy”, RAID ở lớp dưới và các bản sao mà Btrfs có thể chọn để tự sửa. Cần biết profile data/metadata thật và đường phục hồi đã thiết kế.

### 7.4. Dung lượng và workload cần được theo dõi riêng

Snapshot có thể giữ lại block của tệp đã xóa khỏi cây hiện tại. Khi gần đầy, không chỉ nhìn tổng byte trống; cần đọc phân bổ data, metadata và phần dùng chung bằng công cụ Btrfs.

CoW, snapshot và nén có thể đem lại lợi ích, nhưng workload ghi đè ngẫu nhiên như image VM hoặc cơ sở dữ liệu cần được kiểm thử. Tùy chọn giảm CoW có thể thay đổi cả bảo vệ checksum/nén; không dùng một mẹo hiệu năng rồi vẫn quảng bá đầy đủ mọi tính năng ban đầu.

Khả năng hỗ trợ có thể khác theo kernel và tổ hợp feature. Đặc biệt, không lấy trạng thái của snapshot đơn thiết bị để suy ra mọi chế độ nhiều thiết bị, nhất là RAID5/6, đều phù hợp production. Kiểm tra [trạng thái tính năng Btrfs](https://btrfs.readthedocs.io/en/latest/Status.html) theo phiên bản triển khai.

## 8. FAT32: tương thích với thiết bị có yêu cầu cụ thể

### 8.1. Khi nào FAT32 có lợi?

FAT32 thường là ứng viên khi cần một thiết bị hoặc firmware đọc trực tiếp ổ và tài liệu của nó yêu cầu FAT32. Điểm mạnh là mức phổ biến trong các môi trường đó, không phải tính năng quản trị máy chủ.

Luôn kiểm tra đúng model thiết bị, dung lượng thẻ/ổ, sơ đồ phân vùng và yêu cầu của hãng. “Hỗ trợ USB” không có nghĩa hỗ trợ mọi USB, mọi bảng phân vùng và mọi filesystem.

Các phân vùng phục vụ firmware/khởi động có yêu cầu riêng. Không đổi một phân vùng boot sang định dạng khác chỉ vì muốn bỏ giới hạn tệp lớn; đây là thiết kế khởi động, không phải một ổ trao đổi tùy ý.

### 8.2. Giới hạn tệp quan trọng hơn dung lượng còn trống

Kích thước tệp FAT32 tối đa là 4.294.967.295 byte, tức **4 GiB trừ 1 byte**. Vì vậy tệp 6 GiB không lưu được trên FAT32 dù USB còn hàng trăm GiB trống.

Đây là giới hạn của một tệp, khác với giới hạn dung lượng volume hoặc giới hạn mà một công cụ format cụ thể áp đặt. Không dùng con số dung lượng tối đa của hộp thoại format để suy ra giới hạn định dạng trên mọi hệ thống. So sánh tính năng và giới hạn được Microsoft trình bày trong [File System Functionality Comparison](https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison).

Chia tệp thành nhiều phần chỉ là phương án khi cả bên gửi/nhận biết ghép lại và quy trình cho phép. Nó không làm thiết bị phát video tự hiểu một tệp đã chia.

### 8.3. Ngữ nghĩa Linux không được giữ nguyên

FAT32 không lưu uid/gid, mode và liên kết như ext4/XFS/Btrfs. Trên Linux, quyền hiển thị thường được suy từ tùy chọn mount như uid, gid và mask, không phải quyền độc lập bền vững của từng tệp. Xem [tài liệu VFAT của kernel](https://docs.kernel.org/filesystems/vfat.html).

Hệ quả thực tế:

- Chmod/chown không thể biến FAT32 thành nơi lưu nguyên vẹn quyền Linux theo từng tệp.
- Một cây mã nguồn hoặc bộ cài có symlink/executable bit cần kiểm tra cách đóng gói và khôi phục.
- Hai tên chỉ khác chữ hoa/thường có thể xung đột khi chuyển sang môi trường này.
- Tên và timestamp có quy tắc khác; phải thử trên cả hệ điều hành nhận.

Có thể đóng gói cây Linux thành archive giữ metadata rồi đặt archive đó trên ổ trao đổi, nếu kích thước archive và phần mềm nhận phù hợp. Khi giải nén, filesystem đích cũng phải có khả năng biểu diễn metadata cần giữ. Archive không giúp vượt giới hạn kích thước một tệp trên FAT32.

### 8.4. Tháo thiết bị đúng cách

FAT32 không có journal kiểu ext4/XFS. Cần hoàn tất hoạt động ghi và unmount/eject trước khi rút thiết bị. Đèn ghi dừng hoặc cửa sổ sao chép biến mất chưa thay cho kết quả tháo thiết bị thành công.

Điều này không có nghĩa filesystem có journal được phép rút tùy ý. Journal cũng không biến một lần ghi bị cắt giữa chừng thành dữ liệu ứng dụng hoàn chỉnh.

## 9. ExFAT: trao đổi tệp lớn với các hệ thống hỗ trợ

### 9.1. Khi nào nên đưa vào danh sách ngắn?

ExFAT phù hợp để cân nhắc cho USB/ổ di động mang các tệp video, ảnh đĩa hoặc dữ liệu lớn qua Ubuntu, Windows, macOS và thiết bị đã xác nhận hỗ trợ.

Nó bỏ ràng buộc kích thước tệp kiểu FAT32 bằng trường mô tả kích thước 64 bit. Tuy nhiên khả năng thực tế còn phụ thuộc dung lượng volume, driver, công cụ và thiết bị. Không hứa mọi thiết bị đọc được mọi tệp chỉ vì định dạng cho phép, theo [đặc tả exFAT của Microsoft](https://learn.microsoft.com/en-us/windows/win32/fileio/exfat-specification).

Trước khi format ổ dùng chung, phải thử chính các máy nhận và một tệp đại diện lớn hơn 4 GiB nếu đó là nhu cầu. TV hoặc máy ảnh đời cũ chỉ hỗ trợ FAT32 có thể không đọc được exFAT.

### 9.2. Không phải filesystem Linux dùng chung cho mọi tác vụ

ExFAT thông thường không lưu ngữ nghĩa quyền Linux theo từng tệp, symlink/hard link và các tính năng tương ứng như các filesystem Linux trong bài. Nó cũng không có journal kiểu ext4/XFS; các checksum cấu trúc nhất định không tương đương checksum toàn bộ nội dung tệp.

Linux có driver đọc/ghi exFAT và bộ công cụ exfatprogs. Quyền trình bày có thể điều chỉnh theo uid/gid và mask ở lúc mount, theo [tài liệu driver exFAT](https://www.kernel.org/doc/html/latest/filesystems/exfat.html).

Vì vậy “mang một tệp video” và “chạy trực tiếp cây ứng dụng Linux có quyền/symlink” là hai yêu cầu khác nhau. ExFAT có thể đáp ứng yêu cầu đầu, nhưng cần đánh giá lại yêu cầu thứ hai.

Không dùng exFAT làm lựa chọn mặc định cho filesystem gốc Ubuntu hoặc dữ liệu dịch vụ nhiều người dùng chỉ vì nó đọc được trên Windows. Khả năng trao đổi trực tiếp không thay thế quyền, ngữ nghĩa tệp và công cụ vận hành cần thiết.

### 9.3. Tính tương thích cần được thử từ đầu đến cuối

Một phép thử trao đổi hữu ích gồm:

1. Ghi một tệp đại diện trên máy nguồn.
2. Ghi checksum để so nội dung, không coi checksum là mã hóa.
3. Unmount/eject thành công.
4. Đọc tệp trên từng máy/thiết bị nhận.
5. Nếu nhận cũng phải ghi, thử chiều ngược lại.
6. Kiểm tra tên tệp, timestamp và ứng dụng thật, không chỉ mở được thư mục.

Chỉ thử một tệp văn bản nhỏ chưa chứng minh đáp ứng video 12 GiB hoặc phần mềm cần tên phân biệt hoa/thường.

## 10. So sánh những khái niệm thường bị gộp

### 10.1. Journal, checksum, snapshot, RAID và backup

| Cơ chế | Câu hỏi chính nó giúp trả lời | Điều không được mặc định suy ra |
|---|---|---|
| Journal/log | Cấu trúc cập nhật có thể được khôi phục nhất quán sau gián đoạn thế nào? | Mọi nội dung mới nhất đã bền trên đĩa, hoặc có bản lịch sử để phục hồi. |
| Checksum | Block/nội dung đang đọc có khớp giá trị kiểm tra dự kiến không? | Có một bản đúng để tự sửa, hoặc dữ liệu được xác thực trước kẻ tấn công. |
| Snapshot | Có thể truy cập một trạng thái trước của phạm vi đã chụp không? | Có bản sao ngoài thiết bị hoặc ứng dụng đã nhất quán ở mức nghiệp vụ. |
| RAID/bản sao dự phòng trong storage | Hệ thống chịu một số kiểu lỗi thiết bị và duy trì truy cập ra sao? | Phục hồi được tệp đã xóa nhầm hay chống ransomware. |
| Backup độc lập có kiểm thử | Có thể khôi phục dữ liệu theo mục tiêu mất dữ liệu/thời gian phục hồi không? | Không cần kiểm tra source, metadata và tính toàn vẹn bản khôi phục. |

Một thiết kế có thể dùng nhiều lớp cùng lúc. Ví dụ Btrfs snapshot cục bộ hỗ trợ quay lại nhanh; backup sang nơi độc lập vẫn cần cho mất máy hoặc hỏng toàn bộ volume.

Checksum không tự xác thực người ghi. Nếu yêu cầu chống sửa nội dung có chủ ý, cần cơ chế phù hợp ở mức bảo mật/ứng dụng; đừng dùng từ “checksum” như cam kết chống mọi tấn công.

### 10.2. Snapshot filesystem khác backup ứng dụng

Một snapshot có thể giữ trạng thái block/extent tại thời điểm chụp nhưng ứng dụng đang có dữ liệu trong bộ nhớ hoặc nhiều tệp cập nhật theo trình tự riêng. Khôi phục snapshot có thể cần ứng dụng replay log hoặc cần bản dump nhất quán được tạo đúng cách.

Không chụp riêng một phần dữ liệu rồi cho rằng trạng thái nhiều volume đã đồng bộ. Điều kiện quiesce, flush, backup API hoặc trình tự dịch vụ phụ thuộc ứng dụng.

Điểm lựa chọn: nếu cần snapshot để phục hồi cập nhật máy trạm, Btrfs đáng đánh giá; nếu cần phục hồi giao dịch cơ sở dữ liệu, phải kết hợp yêu cầu backup của cơ sở dữ liệu chứ không chỉ chọn Btrfs.

### 10.3. Quyền được lưu khác quyền được trình bày

Trên ext4/XFS/Btrfs, ownership và mode là metadata của tệp, kết hợp với quy tắc kernel và cấu hình mount. Trên FAT32/exFAT, quyền mà ls hiển thị có thể là phép trình bày chung của driver.

Do đó cùng lệnh ls -l không chứng minh hai volume có khả năng bảo toàn quyền giống nhau. Hãy hỏi quyền có được lưu độc lập cho từng tệp và khôi phục qua máy khác hay không.

Các tùy chọn như noexec là chính sách mount, không phải cách chuyển filesystem này thành filesystem khác. Chúng cũng không thay cho việc kiểm tra quyền và hành vi ứng dụng thực tế.

### 10.4. Dung lượng dùng, dung lượng khả dụng và dung lượng chia sẻ

Chênh lệch giữa kích thước thiết bị và df có thể đến từ đơn vị GB/GiB, metadata, phần dự trữ, cấu trúc cấp phát hoặc các lớp bên dưới. Không vội kết luận mất dữ liệu.

Với snapshot/reflink/nén, tổng kích thước logic của tệp, số block riêng và số block dùng chung có thể khác nhau đáng kể. Cộng kích thước mọi snapshot không phải lúc nào cũng cho lượng dung lượng vật lý đang chiếm.

Btrfs có thống kê cấp phát riêng; các subvolume cùng filesystem thường chia sẻ pool dung lượng. Đặt nhiều tên subvolume không tự tạo nhiều phân vùng dung lượng độc lập.

## 11. Chọn theo tình huống cụ thể

### 11.1. Máy trạm Ubuntu cho học tập và phát triển

**Dữ kiện:** Chỉ dùng Ubuntu trực tiếp, cần quyền Linux và symlink; chưa có nhu cầu snapshot/nén bắt buộc; người quản trị mới muốn quy trình đơn giản.

**Định hướng:** Bắt đầu đánh giá ext4. Nó đáp ứng ngữ nghĩa Linux mà không bắt buộc đưa chính sách snapshot/subvolume vào thiết kế ngay.

**Điều có thể đổi lựa chọn:** Nếu việc quay lại trạng thái hệ thống là yêu cầu rõ ràng và đội ngũ quản lý được layout, chính sách giữ snapshot và backup, cân nhắc Btrfs. Không cho rằng cứ chọn Btrfs là trình cài đặt và bootloader tự tạo mọi quy trình rollback mong muốn.

### 11.2. Volume dữ liệu máy chủ tăng trưởng, nhiều luồng

**Dữ kiện:** Chỉ Linux truy cập trực tiếp; tệp và dung lượng lớn; có nhiều tác vụ đồng thời; ưu tiên tăng volume online; không cần thu nhỏ tại chỗ.

**Định hướng:** Đưa XFS và ext4 vào thử nghiệm. XFS là ứng viên phù hợp để đánh giá song song/cấp phát; ext4 vẫn là mốc so sánh hữu ích.

**Phép kiểm chứng:** Workload giống thật, mức đầy đại diện, độ trễ đuôi, throughput, thời gian backup/restore và thời gian kiểm tra khi có lỗi. Không quyết định chỉ bằng một lượt cp tệp lớn.

### 11.3. Máy có yêu cầu snapshot và nén

**Dữ kiện:** Cần nhiều trạng thái trước của thư mục làm việc, có dữ liệu nén được và chấp nhận vận hành Btrfs.

**Định hướng:** Btrfs có bộ tính năng sát yêu cầu. Thiết kế subvolume, snapshot retention, backup độc lập và quan sát dung lượng trước khi sử dụng thật.

**Điều cần làm rõ:** Snapshot nào chứa dữ liệu gì, có bao gồm subvolume lồng không, ai được xóa, khi gần đầy xử lý ra sao và khôi phục ứng dụng cần những bước nào.

### 11.4. USB chuyển video 12 GiB giữa Ubuntu và Windows

**Dữ kiện:** Cả hai máy đã hỗ trợ exFAT; cần giữ nguyên một tệp, không yêu cầu uid/gid hoặc symlink.

**Định hướng:** ExFAT là ứng viên hợp lý. FAT32 bị loại vì giới hạn một tệp; ext4/XFS/Btrfs không đáp ứng yêu cầu đọc trực tiếp theo hỗ trợ đã nêu trên hai máy.

**Phép kiểm chứng:** Thử ghi/đọc hai chiều, checksum và tháo an toàn. Nếu thêm TV vào luồng sử dụng, phải kiểm tra hỗ trợ của TV trước.

### 11.5. Thiết bị cũ chỉ đọc FAT32, tệp nhỏ

**Dữ kiện:** Tài liệu đúng model yêu cầu FAT32; mọi tệp nhỏ hơn giới hạn; không có ngữ nghĩa Linux cần giữ.

**Định hướng:** Chọn FAT32 theo ràng buộc thiết bị, đồng thời đáp ứng yêu cầu bảng phân vùng/dung lượng của nó.

**Nếu yêu cầu đổi:** Một video 8 GiB không thể được giải quyết chỉ bằng việc chọn cluster khác. Cần thay quy trình/chia nội dung nếu thiết bị hiểu, hoặc thay thiết bị/định dạng mà thiết bị hỗ trợ.

### 11.6. Backup cây Linux ra ổ trao đổi

**Dữ kiện:** Cần giữ uid/gid, mode, symlink và nhiều tên tệp; ổ cũng phải đọc được trên máy khác.

**Định hướng:** Làm rõ mục tiêu là đọc trực tiếp từng tệp hay vận chuyển một archive/định dạng backup. FAT32/exFAT không tự bảo toàn mọi metadata khi chép cây tệp thô.

**Phương án đánh giá:** Filesystem Linux trên ổ backup nếu các máy phục hồi hỗ trợ; hoặc archive/backup có lưu metadata trên exFAT rồi thử giải nén phục hồi lên filesystem phù hợp. Nếu dùng FAT32, còn phải xử lý giới hạn archive một tệp.

Một lượt chép “không báo lỗi” chưa đủ. Phép thử cần kiểm tra tệp, liên kết, quyền và ứng dụng sau restore.

### 11.7. Windows truy cập thư mục máy chủ Ubuntu qua SMB

**Dữ kiện:** Ổ không được tháo sang Windows; máy chủ chia sẻ thư mục qua mạng.

**Định hướng:** Chọn filesystem máy chủ theo workload và quy trình Linux; tính tương thích Windows chủ yếu nằm ở giao thức/cấu hình SMB và cách ánh xạ quyền.

Không bắt buộc dùng exFAT chỉ để Windows nhìn thấy thư mục mạng. Ngược lại, POSIX ACL trên ổ cũng không tự tạo cấu hình chia sẻ SMB đúng; phải kiểm tra toàn bộ đường truy cập.

## 12. Một quy trình ra quyết định có thể giải thích

1. **Ghi yêu cầu bắt buộc.** Hệ điều hành/thiết bị nhận, kích thước tệp lớn nhất và metadata không được mất.
2. **Loại ứng viên không đáp ứng.** Ví dụ FAT32 không đáp ứng tệp 12 GiB; exFAT không đáp ứng yêu cầu lưu quyền Linux theo từng tệp.
3. **Chọn hai hoặc ba ứng viên còn lại.** Tránh đánh giá mọi tính năng không liên quan.
4. **Xét vòng đời.** Tăng/giảm volume, cập nhật kernel, máy phục hồi, công cụ backup và kỹ năng đội ngũ.
5. **Định nghĩa phép thử đại diện.** Bao gồm chức năng, hiệu năng, đầy dung lượng và khôi phục.
6. **Ghi quyết định và giới hạn.** Nêu điều kiện nào sẽ làm đánh giá lại, không ghi “nhanh nhất” khi chưa có số đo.

Mẫu ngắn:

```text
Nhu cầu:
- Ai đọc/ghi trực tiếp:
- Tệp lớn nhất, số lượng và metadata cần giữ:
- Workload, mức đồng thời:
- Snapshot/nén/checksum có bắt buộc không:
- Tăng/giảm dung lượng, thời gian dừng:
- Backup và môi trường phục hồi:

Lựa chọn:
- Ứng viên được chọn:
- Yêu cầu mà lựa chọn đáp ứng:
- Ứng viên bị loại và lý do cụ thể:
- Phiên bản kernel/công cụ và feature cần xác nhận:
- Phép thử trước triển khai:
- Giới hạn/điều kiện phải đánh giá lại:
```

Một câu “chọn ext4 vì quen” nên được phát triển thành lý do kiểm chứng được, chẳng hạn quy trình backup/restore đã thử, cần ngữ nghĩa Linux và chưa có yêu cầu bắt buộc mà các tính năng khác giải quyết tốt hơn.

## 13. Thực hành trên Ubuntu: khảo sát bằng lệnh đọc

Mục tiêu là ghi nhận **filesystem đang dùng**, không tạo đủ năm loại trên máy. Máy của bạn chỉ có ext4 vẫn có thể hoàn thành phần khảo sát; các tình huống còn lại phân tích từ dữ kiện của bài.

### 13.1. Ghi phiên bản và cây thiết bị

```bash
cat /etc/os-release
uname -r
lsblk --version
findmnt --version
lsblk -o NAME,PATH,TYPE,FSTYPE,FSVER,SIZE,UUID,MOUNTPOINTS
```

Đọc cây để phân biệt disk, part, lvm, crypt hoặc các lớp khác. Một ổ có nhiều dòng không có nghĩa có nhiều bản sao dữ liệu; đó có thể là quan hệ cha/con.

Fstype và UUID trong lsblk là thông tin nhận diện nội dung được tìm thấy. Thiết bị chưa mount vẫn có thể có filesystem; cột mountpoint trống không có nghĩa trống dữ liệu. Các cột nên được chọn rõ để tránh phụ thuộc đầu ra mặc định, theo [lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Nếu xuất hiện vfat, xem FSVER nếu có để phân biệt thông tin FAT12/16/32 mà công cụ nhận diện. Đừng tự ghi “FAT32” chỉ vì thấy từ vfat khi chưa có bằng chứng phiên bản.

### 13.2. Kiểm tra filesystem chứa một đường dẫn

Bắt đầu với root:

```bash
target=/
findmnt --target "$target" -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT -- "$target"
df -i -- "$target"
```

Ghi source, mount target thật, fstype, tổng/khả dụng và inode nếu đầu ra có ý nghĩa với loại đó.

Tiếp theo, chọn một thư mục hiện có mà bạn muốn khảo sát. Thay đường dẫn bằng thư mục thật, không tạo mount mới:

```bash
target=/var
findmnt --target "$target" -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --mountpoint "$target" -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Hai truy vấn có thể khác nhau:

- --target tìm filesystem chứa đường dẫn đó; nếu /var nằm trên root, có thể trả mount /.
- --mountpoint hỏi chính /var có phải điểm mount hay không; có thể không tìm thấy.

Vì thế kết quả --target không chứng minh /var là volume riêng. Phân biệt này được mô tả trong [findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Với Btrfs, source có thể hiển thị thông tin subvolume trong ngoặc vuông hoặc nhiều mount cùng UUID. Không cắt chuỗi SOURCE một cách máy móc rồi đưa vào công cụ sửa thiết bị.

### 13.3. Đọc tùy chọn riêng khi đúng loại

Đây là các nhánh thay thế. Chỉ chọn nhánh đúng với filesystem đã nhận diện; nếu công cụ thiếu thì ghi nhận, không cần cài mọi bộ công cụ để đủ bảng.

**Nếu là XFS đang mount:**

```bash
command -v xfs_info
xfs_info "$target"
```

Dùng đường dẫn nằm trên XFS đã xác nhận. Đọc geometry và feature được báo; không suy reflink hoặc checksum metadata chỉ từ tên xfs. Đây là truy vấn, không chạy mkfs.xfs.

**Nếu là Btrfs đang mount:**

```bash
command -v btrfs
sudo btrfs filesystem usage "$target"
sudo btrfs subvolume list "$target"
sudo btrfs device stats "$target"
```

Các lệnh trên đọc thống kê/layout. Không thêm tùy chọn reset thống kê. Ghi profile data/metadata theo đầu ra thật; không suy profile từ số ổ vật lý.

Btrfs chia các thao tác quản trị thành nhóm filesystem, subvolume, device, scrub và những nhóm khác; lệnh xem thông tin không đồng nghĩa đã chạy scrub hay kiểm tra toàn bộ cấu trúc, theo [btrfs trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/btrfs.8.html).

**Nếu là ext4 và cần đọc header:**

Trước hết xác định chính xác block device chứa ext4 từ cây đã đọc. Nó có thể là LV hoặc mapping đã mở khóa, không phải thiết bị cha chứa LUKS. Chỉ đặt source_node thành đường dẫn thực đã đối chiếu, không đoán theo tên sda1.

```bash
# Thay placeholder bang duong dan block device ext4 da xac nhan.
source_node='<DUONG_DAN_EXT4_DA_XAC_NHAN>'
command -v dumpe2fs
sudo dumpe2fs -h "$source_node"
```

Placeholder phải được thay trước khi chạy. Dumpe2fs ở đây đọc thông tin header; chưa thực hiện kiểm tra/sửa mọi tệp. Đọc feature, block và inode; không dùng kết quả đó làm giấy chứng nhận toàn bộ dữ liệu đúng.

**Nếu là FAT32/exFAT:**

Ghi thông tin lsblk/findmnt, tùy chọn uid/gid/mask nếu được hiển thị và cách ổ được mount bởi desktop. Không thử chmod/chown để chứng minh nó có quyền Linux giống ext4. Chưa thực hiện ghi tệp hoặc unmount ổ đang được ứng dụng khác sử dụng.

### 13.4. Nộp một bản quan sát có giới hạn

```text
Đường dẫn khảo sát:
Filesystem chứa đường dẫn:
Điểm mount thật:
Nguồn và các lớp thiết bị:
Fstype/phiên bản nhận diện:
Tùy chọn mount liên quan:
Dung lượng byte/inode:
Feature hoặc profile đọc được:
Công cụ/phiên bản:
Điều đã quan sát:
Điều chưa kiểm chứng: hiệu năng, sửa lỗi, backup/restore, boot...
```

Nếu không có XFS/Btrfs/FAT32/exFAT trên máy, ghi “không có nguồn phù hợp để khảo sát trực tiếp”. Không format một ổ khác để điền ô còn thiếu.

Một truy vấn thành công chỉ chứng minh phạm vi truy vấn đó. Nó không cho phép kết luận nguồn không lỗi phần cứng, dữ liệu đã có backup hoặc filesystem sẽ phục hồi sau mọi kiểu mất điện.

## 14. Đánh giá hiệu năng mà không tạo kết luận sai

### 14.1. Vì sao một lần copy không đủ?

Kết quả cp có thể bị chi phối bởi cache RAM, tốc độ nguồn, đường USB, mạng, nén, dữ liệu rỗng hoặc cache ghi của thiết bị. Nếu ba filesystem ở ba ổ khác nhau, khó tách ảnh hưởng định dạng khỏi phần cứng.

Cũng phải phân biệt:

- Throughput tuần tự với độ trễ ghi nhỏ.
- Dữ liệu còn trong cache với dữ liệu đã ghi bền theo cam kết cần đo.
- Tệp mới với ghi đè tệp có sẵn.
- Volume trống với volume đã dùng nhiều dung lượng.
- Một luồng với nhiều tác vụ đồng thời.
- Nội dung logic với lượng byte vật lý sau nén/reflink.

Không ghi “Btrfs nhanh hơn vì copy xong ngay” khi lệnh dùng reflink chỉ tạo tham chiếu dùng chung; đó là một tính năng khác với sao chép độc lập toàn bộ byte.

### 14.2. Thiết kế thử nghiệm theo mục tiêu

Nếu cần chọn cho sản xuất, dùng môi trường thử được phép tạo lại và xác định:

1. Phiên bản kernel, bộ công cụ và feature định dạng.
2. Phần cứng, lớp LVM/RAID/mã hóa và mount option.
3. Bộ dữ liệu đại diện: kích thước, số lượng và độ nén được.
4. Kiểu I/O, số luồng, thời lượng và cách bảo đảm điều kiện so sánh.
5. Chỉ số: throughput, độ trễ p95/p99, CPU, dung lượng và mức ổn định.
6. Kiểm tra chức năng, đầy dung lượng và phục hồi theo quy trình.
7. Số lần chạy và cách giải thích biến động.

Không chạy công cụ ghi benchmark lên block device đang chứa dữ liệu vận hành. Bài này không cung cấp bài đo ghi phá hủy hoặc yêu cầu xóa cache toàn hệ thống.

Khi báo cáo kết quả, viết “với workload và cấu hình này” thay vì mở rộng thành thứ hạng cho mọi máy chủ. Một lựa chọn có thể chậm hơn vài phần trăm nhưng có quy trình khôi phục phù hợp hơn mục tiêu dịch vụ.

## 15. Đổi filesystem là một kế hoạch di chuyển dữ liệu

Chọn mới và chuyển một volume đang dùng là hai tác vụ khác nhau. Không coi mkfs là lệnh đổi định dạng mà vẫn giữ tệp.

Một kế hoạch chuyển đổi điển hình cần:

1. Kiểm kê dữ liệu, metadata, ứng dụng và điểm mount.
2. Tạo backup độc lập có kiểm thử khôi phục.
3. Chuẩn bị nguồn đích có dung lượng/feature phù hợp.
4. Chép dữ liệu bằng công cụ giữ đúng metadata mà cả nguồn và đích hỗ trợ.
5. Dừng hoặc đồng bộ ứng dụng theo phương án để có trạng thái cuối nhất quán.
6. So nội dung, quyền, liên kết, extended attributes và hành vi ứng dụng cần giữ.
7. Chuyển cấu hình có phương án quay lại, kiểm tra nguồn mount thật.
8. Chỉ xử lý nguồn cũ sau khi đạt tiêu chí và hết thời gian giữ theo kế hoạch.

Không phải mọi cặp filesystem có chuyển đổi tại chỗ được hỗ trợ. Một công cụ chuyển đổi tồn tại cũng không thay thế backup và thử nghiệm. Khi nguồn đích thiếu tính năng, phải điều chỉnh cách đóng gói/khôi phục hoặc loại lựa chọn đó, không bỏ qua cảnh báo mất metadata.

Phương án rollback không nên dựa duy nhất vào snapshot trên chính thiết bị đang thay đổi. Xác định ai chịu trách nhiệm, khi nào dừng và cách trở về nguồn cũ có kiểm chứng.

## 16. Những kết luận dễ sai và cách sửa

| Kết luận dễ sai | Cách diễn đạt đúng hơn |
|---|---|
| “Ext4 chỉ dành cho máy nhỏ.” | Ext4 là filesystem Linux tổng quát; phải đo giới hạn workload và cấu hình thực. |
| “XFS luôn nhanh nhất với tệp lớn.” | XFS là ứng viên phù hợp để đánh giá; kết quả phụ thuộc toàn bộ đường I/O. |
| “XFS có reflink nên có snapshot Btrfs.” | Reflink chia sẻ extent giữa tệp; mô hình subvolume/snapshot là khả năng khác. |
| “Btrfs có checksum nên tự sửa mọi lỗi.” | Checksum phát hiện khác biệt; sửa cần bản đúng phù hợp và dữ liệu phải nằm trong phạm vi được kiểm tra. |
| “Snapshot là backup.” | Snapshot cục bộ còn chia sẻ nguồn/rủi ro; cần backup độc lập và kiểm thử. |
| “Có journal thì rút USB lúc nào cũng được.” | Phải hoàn tất ghi và tháo thiết bị thành công ở mọi filesystem. |
| “ExFAT tốt hơn FAT32 nên mọi thiết bị đều đọc.” | Phải kiểm tra đúng thiết bị; hỗ trợ FAT32 không tự bao gồm exFAT. |
| “Còn 100 GiB nên FAT32 chứa được tệp 8 GiB.” | Giới hạn một tệp độc lập với tổng dung lượng trống. |
| “Ls hiện uid/gid nên ổ lưu quyền Linux đầy đủ.” | Driver có thể chỉ trình bày quyền chung theo mount option. |
| “Windows dùng máy chủ thì ổ máy chủ phải là exFAT.” | Truy cập mạng qua SMB khác đọc trực tiếp định dạng ổ. |
| “Một loại filesystem có giới hạn tối đa cố định trên mọi máy.” | Phải xét cấu hình, kernel, driver, công cụ và thiết bị. |
| “Volume gần đầy chỉ cần xóa tệp là xong.” | Snapshot dùng chung, metadata, inode và tệp còn mở có thể ảnh hưởng lượng chỗ được giải phóng. |

## 17. Bài tập lựa chọn và giải thích

Các tình huống độc lập; không cộng dồn thành một hệ thống.

1. Một USB cần chuyển một tệp 6 GiB giữa Ubuntu và Windows. Cả hai máy đã xác nhận hỗ trợ exFAT. Tệp không cần quyền Linux. Loại ứng viên nào bị loại ngay và chọn gì để thử đầu tiên?
2. Một thiết bị phát nhạc cũ chỉ hỗ trợ FAT32; các tệp đều nhỏ hơn 100 MiB. Bạn có nên chọn exFAT chỉ vì nó mới hơn không? Cần xác nhận thêm điều gì?
3. Máy Ubuntu cần cây mã nguồn có symlink và executable bit. Người dùng muốn làm việc trực tiếp trên ổ, không qua archive. FAT32/exFAT có phải lựa chọn tương đương ext4 không? Giải thích.
4. Volume dữ liệu Linux tăng trưởng, nhiều tác vụ đồng thời, không có yêu cầu snapshot/nén và không cần thu nhỏ tại chỗ. Nêu hai ứng viên đáng đo và những tiêu chí ngoài throughput.
5. Btrfs một thiết bị có checksum dữ liệu báo một block tệp sai; profile data không có bản dự phòng. Vì sao chưa thể khẳng định scrub sẽ sửa được?
6. Sau khi xóa một thư mục lớn trên Btrfs, dung lượng chưa giảm như dự kiến. Một snapshot vẫn giữ trạng thái cũ. Giải thích mối liên hệ và việc cần quan sát trước khi thay đổi.
7. Có một bản snapshot trên cùng ổ. Ổ đó hỏng hoàn toàn. Snapshot có bảo đảm phục hồi không? Nêu lớp bảo vệ còn thiếu.
8. Một quản trị viên nói “ext4 có journal và metadata checksum nên mọi tệp đều được xác minh nội dung khi đọc”. Hãy chỉ ra hai khái niệm bị gộp.
9. /var không phải mountpoint riêng nhưng findmnt --target /var trả về ext4 ở /. Có thể ghi rằng /var dùng một phân vùng ext4 độc lập không? Dùng truy vấn nào để phân biệt?
10. Máy chủ Ubuntu chia sẻ dữ liệu cho Windows qua SMB. Có bắt buộc chọn exFAT cho ổ trong máy chủ không? Tại sao?
11. Một dự án yêu cầu thường xuyên thu nhỏ volume và không chấp nhận chép sang volume khác. Bạn có nên chọn XFS trên nền Ubuntu 24.04 mà chưa kiểm tra khả năng phiên bản không?
12. Bạn backup cây Linux sang exFAT bằng chép tệp thô và chỉ so tổng byte. Kết quả đó đã chứng minh khả năng khôi phục ứng dụng chưa? Nêu metadata và phép thử còn thiếu.

## 18. Gợi ý tự đối chiếu

1. FAT32 bị loại vì một tệp vượt 4 GiB trừ 1 byte. ExFAT là ứng viên thử đầu theo hỗ trợ đã xác nhận. Cần ghi/đọc tệp thật, so checksum và tháo thiết bị đúng cách.
2. Không. Ràng buộc hỗ trợ của thiết bị quyết định. Kiểm tra model/firmware, dung lượng ổ, bảng phân vùng và quy tắc tệp theo tài liệu của nó; dữ kiện hiện tại phù hợp FAT32.
3. Không tương đương. Cây cần ngữ nghĩa Linux theo từng tệp; FAT32/exFAT không giữ đầy đủ quyền và liên kết đó. Ext4 là ứng viên phù hợp hơn nếu các hệ thống trực tiếp truy cập đều hỗ trợ; XFS/Btrfs cũng cần xét theo yêu cầu bổ sung.
4. Có thể bắt đầu với XFS và ext4. Cần đo độ trễ, CPU, dung lượng ở mức đầy đại diện, quản trị quota nếu cần, thời gian backup/restore và quy trình xử lý lỗi.
5. Checksum chỉ ra nội dung không khớp. Nếu không có bản đúng mà cơ chế phục hồi truy cập được, không thể tạo lại dữ liệu từ checksum; có thể cần backup hoặc phục hồi ở mức khác.
6. Snapshot tiếp tục tham chiếu extent cũ nên chúng chưa được giải phóng. Đọc thống kê data/metadata, phần chia sẻ và chính sách giữ snapshot; không xóa snapshot cần thiết chỉ để làm số liệu giảm ngay.
7. Không. Snapshot còn phụ thuộc ổ/filesystem đó. Cần backup độc lập với phạm vi sự cố này, cùng phương án và phép thử restore.
8. Journal phục vụ cập nhật/khôi phục tính nhất quán cấu trúc; metadata checksum kiểm tra metadata. Không tính năng nào ở đây tự chứng minh toàn bộ dữ liệu tệp thông thường được checksum khi đọc.
9. Không. --target báo filesystem chứa đường dẫn. Dùng --mountpoint /var và đối chiếu TARGET/SOURCE cùng cây lsblk để xác định mount riêng hay thư mục trong root.
10. Không. Windows dùng giao thức SMB do máy chủ cung cấp, không đọc trực tiếp filesystem trên ổ. Chọn ext4/XFS/Btrfs theo nhu cầu máy chủ rồi cấu hình quyền/chia sẻ thích hợp.
11. Không nên chốt. Đây là điều kiện vòng đời bắt buộc; trên nền bài phải lập kế hoạch không dựa vào shrink XFS tại chỗ. Đối chiếu đúng kernel/xfsprogs và quy trình được hỗ trợ, hoặc chọn bố trí/filesystem khác đáp ứng yêu cầu.
12. Chưa. Cần xác minh ownership, mode/executable bit, symlink/hard link, ACL/xattr và những thuộc tính ứng dụng cần. Thử restore lên filesystem phù hợp rồi chạy kiểm tra ứng dụng; cân nhắc archive/định dạng backup giữ metadata thay cho chép thô.

## 19. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Nêu ràng buộc đọc/ghi trực tiếp và loại được ứng viên không đáp ứng.
- Phân biệt FAT như một họ định dạng, FAT32 và kiểu mount vfat.
- Giải thích giới hạn một tệp FAT32 mà không nhầm với dung lượng volume.
- So sánh quyền Linux, journal/log, checksum, snapshot, nén và vòng đời dung lượng.
- Nhận diện đúng filesystem chứa đường dẫn và một mountpoint riêng bằng lệnh đọc.
- Chọn một phương án theo tình huống, kèm điều kiện kiểm chứng và giới hạn.
- Phân biệt snapshot/RAID với backup độc lập có thể khôi phục.
- Tránh dùng mkfs, sửa lỗi hoặc resize như phép thử nhận diện filesystem.

Một quyết định tốt không cần tuyên bố một filesystem thắng mọi tiêu chí. Nó cần giải thích được vì sao lựa chọn đáp ứng nhu cầu cụ thể và bằng chứng nào phải có trước khi đưa dữ liệu thật vào.
