# Thu nhỏ LV có kiểm soát theo khả năng hệ thống tệp

## 1. Thu nhỏ một LV là thay đổi hai lớp

Một logical volume có thể lớn hơn nhu cầu hiện tại, trong khi volume group cần trả lại extent để cấp cho mục đích khác. Tuy nhiên, giảm kích thước LV không chỉ thay một con số: phần không gian địa chỉ ở cuối thiết bị sẽ bị loại khỏi LV. Nếu filesystem vẫn sử dụng hoặc mô tả phần đó, dữ liệu có thể mất và cấu trúc filesystem có thể hỏng.

Nguyên tắc của bài:

~~~text
Dữ liệu được bảo vệ và ngừng thay đổi
  → filesystem hỗ trợ thu nhỏ theo cách đã xác minh
    → thu nhỏ filesystem trước
      → chứng minh filesystem nằm trọn trong kích thước LV đích
        → mới giảm LV
          → kiểm tra filesystem và dữ liệu sau thay đổi
~~~

Sau bài này, bạn có thể:

- Quyết định thu nhỏ tại chỗ hay tạo filesystem mới rồi di chuyển dữ liệu.
- Nhận diện filesystem, topology LVM và các lớp cần xử lý.
- Phân biệt kích thước filesystem, lượng dữ liệu đã dùng và kích thước LV.
- Lập kế hoạch kích thước theo đơn vị byte, filesystem block và LVM extent.
- Thu nhỏ ext4 offline trên một LV thử đã chuẩn bị.
- Dừng đúng lúc khi kiểm tra lỗi, resize bị từ chối hoặc kích thước không khớp.

Môi trường thực hành là Ubuntu. Lab chỉ áp dụng cho **ext4 trực tiếp trên một LV thường kiểu linear**, trên VM riêng có dữ liệu thử bỏ được. Nó không thu nhỏ root đang chạy, PV, partition, LUKS, RAID LV, thin pool, snapshot, VDO hoặc cache.

Thực hành cần một cấu trúc thử đã được chuẩn bị đúng điều kiện. Nếu chưa có, hoàn thành bản kế hoạch và bài tập số liệu. Không chọn một LV đang dùng trên máy thật để thay thế.

## 2. Vì sao không được giảm LV trước?

### 2.1. Filesystem quản lý nội dung, LVM quản lý thiết bị

~~~text
VG
  → LV cung cấp khoảng địa chỉ block
    → filesystem sử dụng khoảng đó cho dữ liệu và metadata
      → tệp/thư mục mà ứng dụng thấy
~~~

LVM không biết tệp nào đang nằm ở block nào theo ngữ nghĩa của filesystem. Khi cắt ngắn LV, LVM không tự di chuyển các tệp ở vùng cuối vào chỗ trống phía đầu.

`lvreduce` trả logical extents đã bỏ về VG. Tài liệu cảnh báo rằng dữ liệu trong vùng bị loại sẽ mất và filesystem phải được xử lý trước để không còn cần vùng ấy. Xem [lvreduce(8)](https://man7.org/linux/man-pages/man8/lvreduce.8.html).

Đừng coi câu hỏi xác nhận của lệnh là kiểm tra nội dung đầy đủ. Một phiên bản/cấu hình công cụ có kiểm tra hỗ trợ không biến mọi topology trở thành được bảo vệ.

### 2.2. Đĩa dùng ít không có nghĩa phần cuối không chứa gì

Một filesystem 100 GiB có 10 GiB dữ liệu không bảo đảm toàn bộ dữ liệu nằm trong 10 GiB đầu. Metadata, inode tables, journal hoặc extent của tệp có thể nằm ở nhiều vị trí.

~~~text
Filesystem trước thu nhỏ:
[metadata][data][free][data][free][metadata][data]
                              ↑
                  vùng cuối vẫn có thể quan trọng
~~~

Công cụ resize đúng filesystem mới hiểu và tổ chức lại cấu trúc trong phạm vi được hỗ trợ. Dọn bớt tệp hoặc chạy một công cụ chống phân mảnh không thay thế thao tác resize filesystem.

`df`/`du` hữu ích để đánh giá nhu cầu, nhưng không phải bằng chứng được phép cắt thiết bị xuống bằng tổng Used. Còn cần metadata, không gian làm việc, khả năng di chuyển cấu trúc và biên vận hành sau thay đổi.

### 2.3. Bất biến cần giữ

Ở topology ext4 trực tiếp trên LV của bài:

~~~text
Kích thước filesystem tính bằng byte
  ≤ kích thước thiết bị LV hiện tại
~~~

Trước lvreduce, cần mạnh hơn:

~~~text
Kích thước filesystem đã thu nhỏ
  ≤ kích thước LV dự định sau giảm
  ≤ kích thước LV hiện tại
~~~

Đây là quan hệ về **kích thước cấu trúc filesystem**, không phải tổng dung lượng tệp. Một filesystem có rất ít tệp vẫn có thể có tổng block count bằng toàn bộ thiết bị cũ.

Lab tạo một khoảng đệm giữa filesystem tạm sau shrink và LV đích để phép đối chiếu rõ ràng. Khoảng đệm đó không phải bản sao dữ liệu và không bù cho sai thiết bị hoặc lỗi filesystem.

### 2.4. Kích thước các lớp không phải một con số chung

| Đại lượng | Ý nghĩa |
|---|---|
| Used/Avail trong df | Thống kê tài nguyên bên trong filesystem đang mount |
| Kích thước logic của tệp | Độ dài nội dung nhìn từ ứng dụng |
| Block count × block size | Kích thước filesystem ext theo geometry được đọc |
| Kích thước LV | Số byte thiết bị logic mà LVM cung cấp |
| VFree | Extent chưa cấp cho LV trong VG |
| Kích thước PV/partition/đĩa | Các lớp chứa VG ở bên dưới |

Giảm LV thường làm VFree tăng theo lượng extent trả lại. Nó không tự giảm PV hoặc dung lượng đĩa ảo của VM. Nếu mục tiêu là trả dung lượng cho hypervisor hay cloud volume, đó là kế hoạch nhiều lớp khác, không được hoàn thành chỉ bằng lvreduce.

## 3. Khả năng thu nhỏ phụ thuộc filesystem và phiên bản

### 3.1. ext4: nhánh offline của bài

`resize2fs` hỗ trợ thay kích thước họ ext2/ext3/ext4. Với nhánh thu nhỏ được dùng ở đây, filesystem phải unmount. Khả năng mở rộng online của ext4 không đồng nghĩa hỗ trợ thu nhỏ online.

Lab dùng trình tự offline: dừng nguồn ghi, unmount, kiểm tra, resize ext4, kiểm tra geometry, giảm LV và kiểm tra lại. Không chạy resize2fs shrink trên root đang mount.

Các điều kiện mounted/unmounted và đơn vị size của công cụ được mô tả trong [resize2fs(8)](https://man7.org/linux/man-pages/man8/resize2fs.8.html).

Không thay đổi feature 64bit, block size, journal hoặc các thông số khác cùng lúc chỉ vì đang resize. Tách các thay đổi để có thể đánh giá và khôi phục rõ ràng.

### 3.2. XFS: không áp dụng công thức ext4

Nhiều hệ thống XFS triển khai phổ biến không có đường thu nhỏ tại chỗ phù hợp với nhu cầu người quản trị. Với các hệ thống như vậy, lựa chọn thực tế là tạo filesystem nhỏ hơn, sao chép/khôi phục dữ liệu rồi chuyển điểm gắn.

Cần diễn đạt theo phiên bản: tài liệu upstream mới của `xfs_growfs` đã mô tả khả năng thu nhỏ giới hạn ở allocation group cuối với các ràng buộc cụ thể. Điều đó không chứng minh kernel, xfsprogs và cấu hình XFS trên máy Ubuntu của bạn hỗ trợ một kế hoạch shrink bất kỳ. Xem [xfs_growfs(8)](https://man7.org/linux/man-pages/man8/xfs_growfs.8.html).

Quy tắc cho bài:

- Không dùng resize2fs cho XFS.
- Không giảm LV chứa XFS chỉ vì dữ liệu Used thấp.
- Chỉ thực hiện in-place shrink khi tài liệu của đúng tổ hợp phiên bản và topology xác nhận hỗ trợ, có quy trình riêng và đã được kiểm thử.
- Nếu chưa xác nhận, thiết kế migration sang filesystem nhỏ hơn.

Bài không cung cấp lệnh XFS shrink. Nêu khả năng mới nhằm tránh một khẳng định tuyệt đối lỗi thời, không mở rộng phạm vi lab.

### 3.3. Btrfs và filesystem khác

Btrfs có lệnh resize ở lớp filesystem, nhưng cách tính dung lượng, data/metadata, nhiều device và profile khác ext4. Một thao tác resize filesystem không tự thay đổi kích thước LV chứa nó.

Với Btrfs nhiều device, còn phải xác định đúng device ID và giới hạn cấp phát liên quan. Không lấy “btrfs có shrink” làm lý do gọi lvreduce trên một LV chưa được đối chiếu với geometry mới. Xem phần resize trong [btrfs-filesystem](https://btrfs.readthedocs.io/en/latest/btrfs-filesystem.html).

Filesystem không nhận diện được hoặc không có tài liệu hỗ trợ thì không thu nhỏ tại chỗ theo phỏng đoán. Tạo đích mới và di chuyển dữ liệu thường cho phép kiểm chứng rõ hơn, dù cần dung lượng tạm và kế hoạch chuyển dịch vụ.

### 3.4. Các topology không thuộc lab

| Topology | Vì sao phải có kế hoạch riêng |
|---|---|
| LUKS nằm trên LV | Còn lớp mã hóa và kích thước mapping; ext4 có thể không bắt đầu tại byte 0 của LV |
| LVM thin/thin pool | Phân biệt virtual size, data pool, metadata và phạm vi được hỗ trợ |
| Snapshot | Snapshot origin/COW có quan hệ khác với một LV dữ liệu thường |
| RAID/striped/mirror LV | Cấp phát và ràng buộc segment có thể khác; cần nhiều PV trong góc nhìn lệnh |
| Cache/VDO | Có thành phần phụ và cơ chế metadata riêng |
| Filesystem nhiều device | Một filesystem không tương ứng một thiết bị duy nhất |
| Root hoặc volume dịch vụ | Cần môi trường bảo trì và nhất quán ứng dụng |
| Partition/PV cũng cần shrink | Còn tính toán lớp thấp, offset và extent placement |

Không bỏ qua lớp trung gian khi tính bất biến filesystem ≤ LV. Trong một stack phức tạp, tổng byte của ext4 và thiết bị LV không nhất thiết so trực tiếp được mà không tính offset/cấu trúc khác.

## 4. Chuẩn bị dữ liệu và khả năng quay lại

### 4.1. Backup phải ở ngoài volume đang thu nhỏ

Một bản sao trong cùng filesystem hoặc cùng LV không bảo vệ được khi LV bị cắt sai. Với dữ liệu thật, backup cần bao phủ nội dung, metadata và trạng thái ứng dụng phù hợp.

Một kế hoạch nên xác định:

~~~text
Cái gì cần phục hồi?
  → dữ liệu, quyền, ACL, xattr, cấu hình ứng dụng, database consistency

Bản sao ở đâu?
  → ngoài phạm vi thiết bị đang thay đổi, có khả năng truy cập khi lỗi

Đã kiểm chứng thế nào?
  → đọc/khôi phục thử và đối chiếu bằng chứng phù hợp

Mất bao lâu để quay lại?
  → có phù hợp cửa sổ bảo trì và yêu cầu dịch vụ không?
~~~

Copy tệp của database đang chạy không tự bảo đảm bản sao nhất quán. Dùng cơ chế backup/quiesce của ứng dụng hoặc dừng ứng dụng theo kế hoạch. Một lần `sync` không thay thế việc tạo trạng thái nhất quán ở tầng ứng dụng.

### 4.2. Metadata LVM backup khác bản sao nội dung LV

`vgcfgbackup` lưu cấu hình metadata VG, không sao lưu nội dung các LV. Nó hữu ích để biết mapping và cấu trúc trước thay đổi, nhưng không lấy lại các byte đã bị ghi đè chỉ bằng việc khôi phục tên/extent.

Tài liệu [vgcfgbackup(8)](https://man7.org/linux/man-pages/man8/vgcfgbackup.8.html) nói rõ giới hạn này.

Tương tự, snapshot cùng VG không phải bản sao độc lập miễn mọi rủi ro. Không dùng một snapshot bất kỳ làm lý do bỏ backup ngoài phạm vi.

### 4.3. Xác định điểm quay lại theo giai đoạn

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa thay filesystem | Có thể hủy kế hoạch, mount lại sau kiểm tra phù hợp |
| Filesystem đã nhỏ, LV vẫn lớn | Quan hệ chứa vẫn hợp lệ; có thể dừng với filesystem nhỏ trong thiết bị lớn |
| LV đã giảm đúng, dữ liệu kiểm chứng được | Có thể giữ cấu hình mới; phần extent trả lại đã là VFree |
| LV đã giảm quá nhỏ hoặc có lỗi | Dừng ghi; không tiếp tục resize/mkfs để “sửa”; chuyển sang phục hồi |
| Extent được trả đã cấp cho LV khác | Không còn được giả định dữ liệu cũ vẫn ở đó để hoàn tác |

Tăng LV trở lại kích thước cũ không bảo đảm khôi phục dữ liệu sau khi cắt sai. Các extent được cấp lại có thể không phải extent cũ hoặc đã bị ghi. Không dùng một lệnh lvextend như nút undo tổng quát.

### 4.4. Khi nào nên chọn migration ngay từ đầu?

Chọn đích mới khi:

- Filesystem/topology chưa có hỗ trợ shrink đã xác nhận.
- Không thể tạo một cửa sổ offline phù hợp.
- Muốn đổi filesystem, block size, mã hóa hoặc cách cấp phát.
- Mục tiêu mới quá sát nhu cầu dữ liệu hoặc ước lượng tối thiểu không đáng tin.
- Cần một đường quay lại dễ kiểm chứng bằng cách giữ nguồn nguyên vẹn.

Migration vẫn cần xử lý quyền, UID/GID, hard link, ACL/xattr, sparse file, dữ liệu ứng dụng và lượng thay đổi phát sinh giữa các lần copy. Đừng xóa nguồn hoặc chuyển ứng dụng trước khi xác nhận đích đầy đủ và nhất quán.

## 5. Lập kích thước đích trước khi chạy lệnh

### 5.1. Dùng kích thước tuyệt đối để dễ kiểm chứng

Trong `lvreduce`, hai ý định khác nhau:

~~~text
-L 192M   → kích thước cuối là 192 MiB theo đơn vị LVM của ví dụ
-L -64M   → giảm bớt 64 MiB so với hiện tại
~~~

Nếu chạy lại lệnh giảm tương đối, bạn có thể giảm thêm một lần. Vì vậy, lab dùng kích thước cuối tuyệt đối và vẫn kiểm tra trạng thái trước mỗi lần thực thi.

Không thay `-L` bằng `-l` mà giữ nguyên số: `-L` dùng dung lượng, `-l` dùng số extent hoặc biểu thức được hỗ trợ. Cần đọc cẩn thận dấu âm, đơn vị và tên LV trong lời nhắc.

### 5.2. Extent của LVM và block của filesystem khác nhau

Thiết kế của lab:

~~~text
LV ban đầu:                 256 MiB
PE size của VG:              4 MiB
Filesystem tạm sau shrink:  176 MiB
LV đích:                   192 MiB
~~~

Tính theo LVM:

~~~text
LE ban đầu: 256 / 4 = 64
LE đích:    192 / 4 = 48
LE trả VG:   64 - 48 = 16
Dung lượng trả VG: 16 × 4 = 64 MiB
~~~

Tính theo byte:

~~~text
256 MiB = 268.435.456 byte
176 MiB = 184.549.376 byte
192 MiB = 201.326.592 byte
Khoảng đệm trước khi cắt LV: 16 MiB
~~~

Nếu ext4 dùng block 4096 byte, geometry lý tưởng tương ứng:

~~~text
176 MiB / 4096 = 45.056 filesystem blocks
192 MiB / 4096 = 49.152 filesystem blocks
~~~

Lấy block count và block size thật từ filesystem rồi nhân; không tự dùng số 4096 chỉ vì đó là cấu hình phổ biến.

### 5.3. Kích thước tối thiểu là một thông tin tham khảo

`resize2fs -P` đưa ra ước lượng số filesystem block nếu thu về mức tối thiểu theo cơ chế của công cụ. Nó không phải cam kết rằng mọi yêu cầu bằng con số đó sẽ thành công và vận hành tốt.

Công cụ có ghi nhận giới hạn của ước lượng, đặc biệt với một số block size. Không thu tới đúng ước lượng tối thiểu để tiết kiệm từng MiB trên dữ liệu thật. Lab chọn đích rộng so với tập dữ liệu thử và để chính công cụ từ chối nếu không thể đáp ứng.

`resize2fs -M` thực hiện thu về mức tối thiểu, không phải thao tác chỉ xem. Hai chữ hoa `-P` và `-M` không được đổi cho nhau.

### 5.4. Biên còn trống sau thay đổi

Đủ chứa dữ liệu hiện tại chưa đủ cho nhu cầu sau resize. Cần chỗ cho:

- Tệp tạm và thao tác thay tệp kiểu tạo mới rồi rename.
- Metadata, journal và các giao dịch của filesystem.
- Tăng trưởng trong thời gian cảnh báo/xử lý.
- Hoạt động ứng dụng có mức dùng đỉnh khác mức dùng bình thường.
- Dự phòng theo vai trò volume và chính sách của tổ chức.

Nếu không thể vừa thu nhỏ vừa giữ biên cần thiết, hãy giữ kích thước hiện tại hoặc di chuyển dữ liệu. Không giảm reserved blocks hay xóa metadata để làm một đích quá nhỏ trở nên có vẻ phù hợp.

## 6. Phiếu kế hoạch và điều kiện thực hành

### 6.1. Bản kế hoạch trên giấy

Trước khi làm nhánh runtime, điền:

~~~text
Máy thực hành:
Nguồn PV và bằng chứng nhận diện:
VG/LV, UUID và kiểu LV:
Filesystem và UUID:
Điểm gắn, mọi nơi khác đang dùng thiết bị:
Kích thước LV cũ:
Block count/block size filesystem cũ:
Kích thước filesystem tạm:
Kích thước LV đích theo byte và extent:
Mức dùng dữ liệu và biên sau thay đổi:
Cách dừng nguồn ghi:
Backup dữ liệu, nơi lưu, cách kiểm chứng:
Backup metadata:
Điểm dừng nếu kiểm tra không đạt:
Cách kiểm tra ứng dụng/dữ liệu sau thay đổi:
~~~

Một phiếu có nguồn “/dev/sdX tùy máy” chưa đủ để thực hiện. Cần đường dẫn cụ thể được đối chiếu với thiết bị thật trong môi trường được giao, không suy ra theo thứ tự nhận đĩa.

### 6.2. Fixture của lab phải được chuẩn bị trước

Người chuẩn bị VM cung cấp đúng cấu trúc:

~~~text
Một backing image dùng riêng cho thử, không chứa dữ liệu thật
  → một loop device đã gắn và có hồ sơ association
    → một PV
      → VG vgshrink_lab, PE size 4 MiB
        → một LV data kiểu linear, kích thước 256 MiB
          → ext4 trực tiếp trên LV, đã mount tại /mnt/shrink-lab
            → dataset/LAB-MARKER.txt
            → dataset/payload.bin
~~~

Điều kiện bổ sung:

- Backing image tối thiểu 512 MiB; loop/PV/VG chỉ thuộc lab.
- Không LUKS, RAID, thin, snapshot, cache, VDO hoặc lớp filesystem nhiều device.
- Hai tệp dataset là dữ liệu thử nhỏ, tổng không quá 16 MiB và user thực hành đọc được; nội dung marker đã biết.
- Không có database, dịch vụ, swap, container hoặc namespace khác dùng LV.
- Không có fstab/automount hay tiến trình tự mount lại volume trong lúc bảo trì.
- Filesystem đang khỏe, công cụ hiện tại hỗ trợ shrink ext4 của fixture.
- Có filesystem cục bộ khác ngoài LV mục tiêu để lưu backup, còn ít nhất 512 MiB khả dụng.
- User có sudo và console; chạy từng bước trong cùng Bash shell, không thực thi toàn bài như script.

Nếu thiếu fixture, làm phần kế hoạch và bài tập. Bài không yêu cầu tự định dạng một LV có sẵn để tạo điều kiện.

### 6.3. Những thứ lab sở hữu và những thứ được giữ lại

Lab thay đổi kích thước filesystem/LV thử đã được cấp, tạo bản báo cáo và backup, cùng một loop chỉ đọc tạm để kiểm chứng backup. Nó không xóa PV/VG/backing image của fixture ở cuối.

Kết quả thành công là LV thử còn 192 MiB, ext4 vừa trong LV, dataset vẫn kiểm chứng được và volume được mount lại đúng chỗ. Backup được giữ để người chuẩn bị VM quyết định vòng đời sau bài.

Phân định này tránh việc một bài shrink kết thúc bằng xóa toàn bộ cấu trúc đã được cung cấp, làm mất bằng chứng sau thay đổi.

## 7. Thực hành — xác minh, ngừng ghi và sao lưu

### 7.1. Nhận diện công cụ và đối tượng

Kiểm tra phiên bản/công cụ:

~~~bash
uname -r
sudo lvm version
resize2fs -V
e2fsck -V
lvreduce --help
command -v dumpe2fs
command -v losetup
~~~

Một số công cụ in phiên bản ra stderr; xem đầu ra, không diễn giải riêng vị trí in là lỗi. Đọc local man nếu tùy chọn khác bài.

Gán đúng đường dẫn PV loop được hồ sơ VM cấp. Dòng nguồn dưới là chỗ điền, không chạy nguyên văn:

~~~bash
pv_device='/dev/LOOP_DA_DUOC_XAC_MINH'
vg_name='vgshrink_lab'
lv_name='data'
lv_path="/dev/$vg_name/$lv_name"
mount_dir='/mnt/shrink-lab'
~~~

`pv_device` phải là loop của backing fixture, không phải một loop tự chọn trong danh sách. Không thay bằng root PV hoặc LV khác có kích thước tương tự.

Xem đầy đủ:

~~~bash
sudo losetup --list --output NAME,BACK-FILE,OFFSET,SIZELIMIT "$pv_device"
sudo pvs --devices "$pv_device" -o pv_name,pv_uuid,vg_name,pv_size,pv_free "$pv_device"
sudo vgs --devices "$pv_device" -o vg_name,vg_uuid,pv_count,lv_count,vg_extent_size,vg_free_count "$vg_name"
sudo lvs --devices "$pv_device" -o vg_name,lv_name,lv_path,lv_uuid,lv_size,segtype,lv_attr,devices "$vg_name/$lv_name"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS "$pv_device"
sudo blkid "$lv_path"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --source "$lv_path" -o SOURCE,TARGET,FSTYPE,OPTIONS
swapon --show
sudo blockdev --getsize64 "$lv_path"
~~~

Kỳ vọng LV 268.435.456 byte, ext4 trực tiếp, đúng VG/PV và exact mount. Cần xác nhận không có mount khác hoặc người dùng khác của LV. Giới hạn `--devices` chỉ làm góc nhìn LVM của lệnh hẹp lại; nó không chứng minh cả hệ thống không có người dùng khác.

Bài dùng một PV nên việc giới hạn thiết bị là đầy đủ cho VG fixture. Không áp nó cho một VG nhiều PV rồi bỏ qua cảnh báo thiết bị missing. Cách chọn thiết bị được mô tả trong [lvmdevices(8)](https://man7.org/linux/man-pages/man8/lvmdevices.8.html).

### 7.2. Tạo nơi lưu báo cáo ở ngoài LV

Ví dụ dùng `/var/tmp` của VM, nhưng phải xác nhận nó không nằm trên LV mục tiêu:

~~~bash
findmnt --target /var/tmp -o SOURCE,TARGET,FSTYPE
df -B1 -- /var/tmp
shrink_report=$(mktemp -d /var/tmp/lv-shrink-report.XXXXXX)
printf '%s\n' "$shrink_report"
stat -c '%U:%G %a %n' -- "$shrink_report"
~~~

Thư mục mới có quyền hạn chế theo mktemp, nằm ngoài filesystem sẽ thu nhỏ và không nằm trong backing image. Nếu /var/tmp thuộc LV mục tiêu, không dùng vị trí này; người chuẩn bị VM phải cung cấp một filesystem khác phù hợp.

Lưu báo cáo và UUID:

~~~bash
sudo lvs --devices "$pv_device" -o vg_name,lv_name,lv_uuid,lv_size,segtype,devices "$vg_name/$lv_name" > "$shrink_report/lv.before.txt"
sudo vgs --devices "$pv_device" -o vg_name,vg_uuid,vg_extent_size,vg_free_count "$vg_name" > "$shrink_report/vg.before.txt"
sudo blkid "$lv_path" > "$shrink_report/filesystem.before.txt"
sudo vgcfgbackup --devices "$pv_device" --file "$shrink_report/vg.before.conf" "$vg_name"
~~~

Các tệp này phục vụ đối chiếu. Chúng không thay bản sao dữ liệu ở bước sau.

### 7.3. Ngừng nguồn ghi và ghi checksum của dữ liệu thử

Theo điều kiện fixture, không có dịch vụ khác ghi. Đóng trình soạn thảo/trình xem có thể giữ dữ liệu, xác nhận marker bằng user thường, rồi tạo manifest ở ngoài LV:

~~~bash
cat -- "$mount_dir/dataset/LAB-MARKER.txt"
manifest_path="$shrink_report/files.before.sha256"
(
  cd "$mount_dir" || exit 1
  sha256sum -- dataset/LAB-MARKER.txt dataset/payload.bin
) > "$manifest_path"
~~~

Manifest dùng đường dẫn tương đối để kiểm tra cùng dataset ở bản backup và volume sau thay đổi. Nếu lệnh thất bại hoặc marker không khớp, dừng trước resize.

Đây là kiểm chứng hai tệp mẫu, không phải một thuật toán backup đầy đủ cho ứng dụng thật. Với dữ liệu production, phải có manifest/phép thử và phương pháp nhất quán phù hợp phạm vi.

### 7.4. Unmount hoàn toàn trước fsck/shrink

~~~bash
cd /
sudo umount "$mount_dir"
findmnt --mountpoint "$mount_dir"
findmnt --source "$lv_path"
lsblk -o NAME,PATH,TYPE,FSTYPE,MOUNTPOINTS "$pv_device"
~~~

Không còn exact mount tại điểm gắn và không còn mount nào của LV trong môi trường lab. Điều kiện không có namespace khác cũng phải được đảm bảo từ chuẩn bị VM.

Unmount busy là một điểm dừng. Xác định terminal, FD hoặc ứng dụng còn dùng rồi đóng việc sử dụng đó bình thường. Không dùng lazy unmount để làm mount table trông sạch trong khi filesystem vẫn được tham chiếu.

Không chạy e2fsck trên filesystem đang mount, kể cả nếu dùng `-n` rồi coi báo cáo là phép kiểm tra offline hợp lệ. Tài liệu [e2fsck(8)](https://man7.org/linux/man-pages/man8/e2fsck.8.html) cảnh báo về tính an toàn và tính hợp lệ của kết quả trên filesystem mounted.

### 7.5. Kiểm tra ext4 offline và xử lý mã trả về

Với đúng LV fixture đã unmount:

~~~bash
sudo e2fsck -f -p "$lv_path"
fsck_rc=$?
printf 'e2fsck_exit=%s\n' "$fsck_rc"
~~~

`-f` yêu cầu kiểm tra dù filesystem có vẻ clean; ở e2fsck nó không mang ý nghĩa bỏ các bước bảo vệ của resize2fs. `-p` cho phép sửa các vấn đề mà công cụ coi có thể sửa tự động trong phạm vi của nó; lệnh này có thể ghi metadata, không phải chỉ đọc.

Cách xử lý cho lab:

| Mã | Ý nghĩa chính | Hành động |
|---:|---|---|
| 0 | Không có lỗi | Có thể chuyển bước nếu các điều kiện khác đạt |
| 1 | Đã sửa lỗi | Đọc thông báo, chạy lại một lần để yêu cầu kết quả sạch 0 |
| 2 hoặc tổ hợp có bit 2 | Công cụ yêu cầu xử lý liên quan reboot | Dừng nhánh shrink, không tự reboot để bỏ qua |
| Có bit 4 | Còn lỗi chưa sửa | Dừng, không resize |
| 8, 16, 32, 128 hoặc tổ hợp lỗi | Lỗi vận hành/cú pháp/hủy/thư viện | Dừng và xác định nguyên nhân |

Mã e2fsck là tổ hợp bit, không chỉ một danh sách số loại trừ nhau. Không dùng điều kiện “khác 0 đều tiếp tục” hoặc tự thêm `-y`. Nếu sau lần kiểm tra lại vẫn không đạt 0, dừng lab.

### 7.6. Sao chép toàn LV đã unmount và sạch

Chỉ sau fsck đạt 0, filesystem không được mount lại hoặc ghi tiếp trước khi bản sao hoàn tất.

~~~bash
backup_image="$shrink_report/lv.before.img"
sudo dd if="$lv_path" of="$backup_image" bs=1M conv=excl,fsync status=progress
backup_rc=$?
printf 'backup_exit=%s\n' "$backup_rc"
sudo chmod 0600 "$backup_image"
sudo stat -c '%U:%G %a %s %n' -- "$backup_image"
~~~

Nguồn `if=` là LV thử; đích `of=` là tệp mới ngoài LV, không phải một thiết bị khối. `conv=excl` từ chối ghi đè tệp đã tồn tại. Thư mục cha đã được hạn chế trước lúc tạo bản sao.

Cần mã trả về 0 và kích thước backup đúng 268.435.456 byte. Nếu không, dừng trước resize; không dùng bản sao một phần.

So sánh checksum toàn LV và image trong trạng thái nguồn không thay đổi:

~~~bash
sudo sha256sum -- "$lv_path"
sudo sha256sum -- "$backup_image"
~~~

Hai chuỗi hash phải bằng nhau. Hash bằng nhau chứng minh byte copy khớp lúc đo, chưa thay thế việc thử đọc cấu trúc/dữ liệu và chưa là backup độc lập chịu mọi lỗi vật lý của VM.

### 7.7. Kiểm chứng đọc backup bằng loop chỉ đọc

Bản sao là nội dung **LV ext4**, không phải image toàn PV. Vì vậy không chạy pvcreate/vgimport cho backup.

~~~bash
backup_loop=$(sudo losetup --find --show --read-only --nooverlap "$backup_image")
verify_mount=$(sudo mktemp -d /mnt/shrink-verify.XXXXXX)
sudo chmod 0755 "$verify_mount"
sudo losetup --list --output NAME,BACK-FILE,RO "$backup_loop"
sudo mount -t ext4 -o ro,noload,nodev,nosuid,noexec "$backup_loop" "$verify_mount"
findmnt --mountpoint "$verify_mount" -o SOURCE,TARGET,FSTYPE,OPTIONS
~~~

Cần xác nhận backing file đúng backup và loop có trạng thái chỉ đọc. Nguồn gốc đã clean trước copy; `noload` tránh journal replay trong phép đọc bản sao. Không dùng noload để bỏ qua việc một backup không nhất quán cần được phục hồi đúng cách.

Đối chiếu hai tệp:

~~~bash
(
  cd "$verify_mount" || exit 1
  sha256sum -c "$manifest_path"
)
~~~

Cả hai phải báo OK. Nếu không, dừng nhánh shrink để xử lý backup/dữ liệu.

Thu hồi riêng loop kiểm chứng trước khi resize nguồn:

~~~bash
cd /
sudo umount "$verify_mount"
findmnt --mountpoint "$verify_mount"
sudo losetup --detach "$backup_loop"
sudo udevadm settle
sudo losetup --associated "$backup_image"
sudo rmdir "$verify_mount"
~~~

Không còn mount/association với backup. Nếu một bước chưa thành công, không xóa image hoặc dùng detach-all. Cơ chế loop có thể hủy trễ nên phải xác nhận association; xem [losetup(8)](https://man7.org/linux/man-pages/man8/losetup.8.html).

Giữ nguyên backup_image và manifest. Phép thử này chứng minh backup có thể mount chỉ đọc và dữ liệu mẫu khớp; phục hồi toàn dịch vụ production còn cần quy trình/phép thử riêng.

## 8. Thực hành — thu nhỏ filesystem rồi mới giảm LV

### 8.1. Cổng kiểm tra trước thay đổi kích thước

Chỉ tiếp tục khi tất cả điều kiện đạt:

- Đúng PV/VG/LV fixture, LV vẫn 256 MiB và kiểu linear.
- Ext4 trực tiếp trên LV, không có lớp ẩn cần resize khác.
- Filesystem đã unmount, không có nguồn ghi hoặc tự mount lại.
- E2fsck offline đạt 0 sau cách xử lý đã mô tả.
- Backup toàn LV có byte/hash khớp và mount chỉ đọc kiểm chứng hai tệp OK.
- Loop kiểm chứng backup đã tháo; bản backup vẫn giữ nguyên ngoài LV.
- Kế hoạch ghi rõ ext4 tạm 176 MiB, LV cuối 192 MiB và extent size 4 MiB.

Các bước sau không dành cho một LV khác dù cũng là ext4. Nếu fixture khác kích thước hoặc cấu trúc, không tự sửa số để thực hiện một kế hoạch mới chưa tính.

### 8.2. Xem geometry và ước lượng trước resize

~~~bash
sudo env LC_ALL=C dumpe2fs -h "$lv_path"
sudo resize2fs -P "$lv_path"
~~~

Đọc block count, block size, UUID và trạng thái filesystem. `-P` chỉ là ước lượng; nếu ước lượng đã lớn hơn hoặc sát đích, dừng thay vì thu tới tối thiểu.

Không dùng `du` hoặc `df` thay phép geometry này. Khi volume offline, `df` còn không phải cách đọc kích thước cấu trúc của filesystem chưa mount.

`dumpe2fs -h` đọc phần thông tin superblock; dữ liệu đọc khi filesystem đang mount có thể cũ hoặc không nhất quán. Bài đang ở trạng thái offline để quan sát ổn định; xem [dumpe2fs(8)](https://man7.org/linux/man-pages/man8/dumpe2fs.8.html).

### 8.3. Thu nhỏ ext4 xuống 176 MiB

Đối chiếu lại trạng thái không mount, rồi:

~~~bash
sudo resize2fs "$lv_path" 176M
resize_rc=$?
printf 'resize2fs_exit=%s\n' "$resize_rc"
~~~

Chỉ mã 0 cùng thông báo hoàn tất phù hợp mới cho phép đi tiếp. Nếu resize bị từ chối, báo không đủ chỗ, feature không hỗ trợ hoặc có lỗi, **không chạy lvreduce**.

Ở `resize2fs`, size không có hậu tố được hiểu theo filesystem block, không mặc nhiên là byte. `176M` ở lab dùng đơn vị nhị phân theo công cụ. Không đổi thành số 176 không hậu tố.

Không dùng `resize2fs -f` để bỏ kiểm tra. Không dùng `-M` để thay một mục tiêu có biên bằng thao tác tối thiểu hóa.

Filesystem lúc này nhỏ hơn nhưng LV vẫn giữ 256 MiB. Đó là trạng thái chứa hợp lệ; nếu cần dừng ở đây, ghi lại trạng thái và giữ backup. Chưa có 64 MiB extent nào được trả về VG.

### 8.4. Kiểm tra lại filesystem offline

~~~bash
sudo e2fsck -f -p "$lv_path"
fsck_after_resize_rc=$?
printf 'e2fsck_after_resize_exit=%s\n' "$fsck_after_resize_rc"
~~~

Áp dụng cùng quy tắc mã trả về: nếu 1 thì đọc thông báo và kiểm tra lại một lần để yêu cầu 0; bất kỳ kết quả không sạch hoặc cần xử lý thêm đều dừng trước giảm LV.

Không mount hoặc cho ứng dụng ghi giữa bước resize filesystem và cổng kiểm tra kích thước dưới đây. Giữ trạng thái offline giúp bằng chứng không bị thay đổi bởi tác vụ khác.

### 8.5. Tính byte từ geometry thật

Đọc header và giữ mã thoát ngay sau lệnh:

~~~bash
fs_header=$(sudo env LC_ALL=C dumpe2fs -h "$lv_path")
header_rc=$?
printf 'dumpe2fs_exit=%s\n' "$header_rc"
printf '%s\n' "$fs_header"
~~~

Chỉ dùng header khi mã 0 và đúng UUID/type đã ghi. Các lệnh sau trích hai trường trong đầu ra tiếng Anh đã yêu cầu:

~~~bash
fs_blocks=$(printf '%s\n' "$fs_header" | awk -F: '$1 == "Block count" {gsub(/[[:space:]]/, "", $2); print $2}')
fs_block_size=$(printf '%s\n' "$fs_header" | awk -F: '$1 == "Block size" {gsub(/[[:space:]]/, "", $2); print $2}')
target_lv_bytes=$((192 * 1024 * 1024))
geometry_ok=0
unset fs_bytes
if [[ "$header_rc" == 0 && "$fs_blocks" =~ ^[0-9]+$ && "$fs_block_size" =~ ^[0-9]+$ ]]; then
  fs_bytes=$((fs_blocks * fs_block_size))
  printf 'filesystem_bytes=%s target_lv_bytes=%s\n' "$fs_bytes" "$target_lv_bytes"
  if (( fs_bytes > 0 && fs_bytes <= target_lv_bytes )); then
    geometry_ok=1
  fi
fi
printf 'geometry_ok=%s\n' "$geometry_ok"
~~~

Cần `geometry_ok=1`, và kết quả thực phải phù hợp một filesystem vừa được thu về 176 MiB. Với đích đúng, kích thước filesystem dự kiến là 184.549.376 byte, nhỏ hơn 201.326.592 byte của LV cuối.

Nếu không trích được số, không điền số phỏng đoán để làm biến bằng 1. Kiểm tra phiên bản/đầu ra và tính lại độc lập từ block count × block size. Nếu con số không khớp mục tiêu hoặc UUID, dừng.

Bất đẳng thức chỉ có giá trị cùng các bằng chứng khác: đúng thiết bị, sạch và offline. Nó không xác nhận toàn bộ dữ liệu chỉ từ hai trường số.

### 8.6. Đối chiếu LV hiện tại và kế hoạch extent

~~~bash
sudo blockdev --getsize64 "$lv_path"
sudo lvs --devices "$pv_device" --units b -o vg_name,lv_name,lv_size,segtype,devices "$vg_name/$lv_name"
sudo vgs --devices "$pv_device" -o vg_name,vg_extent_size,vg_free_count "$vg_name"
findmnt --source "$lv_path"
findmnt --mountpoint "$mount_dir"
~~~

LV vẫn phải là 268.435.456 byte, PE 4 MiB và không mount. Đích 192 MiB tương ứng 48 extent, bỏ 16 extent của LV hiện tại. Không lấy VFree hiện tại rồi tính phần trăm cho một mục tiêu khác.

Nếu LVM báo missing PV hoặc topology khác, dừng; không giảm với tập thiết bị không đầy đủ.

### 8.7. Giảm LV tới kích thước tuyệt đối 192 MiB

Đây là điểm cắt không gian thiết bị. Chỉ chạy sau khi tất cả cổng kiểm tra trước đạt.

~~~bash
if [[ "$geometry_ok" == 1 ]]; then
  sudo lvreduce --devices "$pv_device" --size 192M "$vg_name/$lv_name"
else
  printf '%s\n' 'STOP: chưa xác minh geometry phù hợp, không giảm LV.' >&2
fi
~~~

Đọc tên LV và kích thước trong lời nhắc. Chỉ xác nhận khi đúng fixture và kế hoạch. Không dùng `--force`, `-y`, `--fs ignore` hoặc tùy chọn bỏ bảo vệ để vượt một thông báo từ chối.

Một số phiên bản LVM có kiểm tra kích thước filesystem hoặc tùy chọn `--fs checksize`. Nếu công cụ vẫn từ chối, dừng và đọc nguyên nhân thay vì vô hiệu hóa kiểm tra. Lab đã xử lý filesystem tường minh nên không yêu cầu helper tự resize lần nữa.

Sau lệnh:

~~~bash
sudo blockdev --getsize64 "$lv_path"
sudo lvs --devices "$pv_device" --units b -o vg_name,lv_name,lv_size,segtype,devices "$vg_name/$lv_name"
sudo vgs --devices "$pv_device" -o vg_name,vg_extent_size,vg_free_count "$vg_name"
~~~

LV phải là 201.326.592 byte. VG free count tăng 16 extent so với baseline nếu không có thay đổi khác, tương ứng 64 MiB. Filesystem vẫn ở mức tạm 176 MiB.

Không cấp 64 MiB vừa trả cho LV khác trong lab. Giữ phạm vi đơn giản trong lúc kiểm chứng kết quả không có nghĩa đó là một cơ chế undo đảm bảo.

### 8.8. Kiểm tra sau giảm và tùy chọn lấp đầy LV mới

Chạy kiểm tra offline:

~~~bash
sudo e2fsck -f -p "$lv_path"
fsck_after_lv_rc=$?
printf 'e2fsck_after_lv_exit=%s\n' "$fsck_after_lv_rc"
~~~

Phải đạt sạch 0 theo quy tắc đã nêu. Nếu có lỗi, không tiếp tục grow, mount ghi hoặc sửa bằng mkfs.

Khoảng trống giữa ext4 176 MiB và LV 192 MiB là hợp lệ. Lab có thể ghi nhận mốc này để thấy hai lớp độc lập. Sau khi mốc đạt, mở rộng ext4 để dùng kích thước thiết bị mới:

~~~bash
sudo resize2fs "$lv_path"
grow_to_fit_rc=$?
printf 'resize2fs_fill_exit=%s\n' "$grow_to_fit_rc"
~~~

Không truyền size ở đây khiến resize2fs dùng kích thước thiết bị chứa filesystem. Đây là bước **mở rộng filesystem từ 176 lên kích thước LV mới 192 MiB**, không phải giảm LV thêm lần nữa.

Chỉ sau mã 0:

~~~bash
sudo e2fsck -f -p "$lv_path"
final_fsck_rc=$?
printf 'final_e2fsck_exit=%s\n' "$final_fsck_rc"
sudo env LC_ALL=C dumpe2fs -h "$lv_path" > "$shrink_report/filesystem.after.header.txt"
sudo blkid "$lv_path" > "$shrink_report/filesystem.after.txt"
~~~

Yêu cầu kết quả sạch, UUID filesystem vẫn đúng và geometry cuối không vượt LV. Nếu không chọn bước fill, ghi rõ ext4 đang 176 MiB trong LV 192 MiB; không gọi phần chênh là lỗi.

### 8.9. Mount chỉ đọc và đối chiếu dữ liệu

Điểm gắn cũ phải chưa có mount hoặc dữ liệu nền được thêm trong lúc offline:

~~~bash
sudo mount -t ext4 -o ro,nodev,nosuid "$lv_path" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
(
  cd "$mount_dir" || exit 1
  sha256sum -c "$manifest_path"
)
cat -- "$mount_dir/dataset/LAB-MARKER.txt"
df -hT -- "$mount_dir"
~~~

Cần đúng source/target, ext4, trạng thái ro và hai checksum OK. Chỉ mount thành công chưa đủ để xác nhận dữ liệu, nhưng hai checksum của lab cũng chưa đại diện toàn dữ liệu production.

Không tạo lại marker nếu thiếu hoặc khác. Không copy bản đúng đè lên ngay rồi báo shrink bảo toàn dữ liệu; giữ bằng chứng lỗi để xác định nguyên nhân.

### 8.10. Kết thúc ở trạng thái được cấp cho lab

Nếu mọi kiểm tra đạt, unmount phép đọc rồi mount lại chế độ dữ liệu như trạng thái ban đầu của fixture:

~~~bash
cd /
sudo umount "$mount_dir"
sudo mount -t ext4 -o nodev,nosuid "$lv_path" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo lvs --devices "$pv_device" -o vg_name,lv_name,lv_uuid,lv_size,segtype,devices "$vg_name/$lv_name" > "$shrink_report/lv.after.txt"
sudo vgs --devices "$pv_device" -o vg_name,vg_uuid,vg_extent_size,vg_free_count "$vg_name" > "$shrink_report/vg.after.txt"
sudo vgcfgbackup --devices "$pv_device" --file "$shrink_report/vg.after.conf" "$vg_name"
~~~

Không cần tạo dữ liệu mới để hoàn tất mục tiêu shrink. Chỉ người chuẩn bị môi trường mới quyết định việc tiếp tục dùng hoặc thu hồi toàn fixture sau bài.

Giữ thư mục báo cáo, raw backup và manifest. Loop chỉ đọc của backup đã được tháo; PV loop gốc, VG, LV và mount của fixture được giữ ở trạng thái cuối đã ghi. Không chạy lvremove/vgremove/pvremove hoặc xóa backing image như cleanup của bài này.

### 8.11. Bảng kết quả mong đợi

| Mốc | Filesystem | LV | VFree |
|---|---:|---:|---|
| Trước thay đổi | Khoảng 256 MiB theo geometry fixture | 256 MiB | Baseline |
| Sau resize ext4 | 176 MiB | 256 MiB | Chưa tăng vì LV chưa giảm |
| Sau lvreduce | 176 MiB | 192 MiB | Tăng 16 extent × 4 MiB |
| Sau fill tùy chọn | Vừa thiết bị 192 MiB | 192 MiB | Giữ mức sau giảm |
| Sau kiểm chứng | Mount đúng, checksum mẫu OK | Không đổi | Không đổi nếu không có thao tác khác |

`df` có thể không in đúng các số geometry này vì metadata, dự trữ và làm tròn. Lấy size/block count để chứng minh bất biến, dùng df để đánh giá khả dụng của filesystem sau thay đổi.

## 9. Dùng -r hoặc --resizefs có thay quy trình không?

### 9.1. Helper phối hợp vẫn phải hiểu filesystem

Một số phiên bản LVM có `--resizefs` hoặc tùy chọn `--fs` để phối hợp với công cụ filesystem. Chúng có thể kiểm tra, mount/unmount và resize theo khả năng hỗ trợ.

Không suy ra rằng một lệnh ngắn hoạt động an toàn trên mọi filesystem, root đang chạy hoặc stack có mã hóa. Cú pháp và hành vi khác nhau theo phiên bản; cần xem local man và helper thực tế.

Lab thực hiện hai lớp riêng để thấy điểm kiểm tra: ext4 nhỏ trước, LV giảm sau. Trong triển khai đã được kiểm thử, helper có thể giảm thao tác thủ công, nhưng không thay backup, xác minh topology hay kiểm chứng dữ liệu.

### 9.2. Dry run không chứng minh dữ liệu sẽ toàn vẹn

LVM test mode hoặc fsadm dry-run có thể giúp xem một số phép kiểm tra/kế hoạch. Chúng không di chuyển thật các block và không thay resize trên một bản thử tương đương.

Tài liệu [fsadm(8)](https://man7.org/linux/man-pages/man8/fsadm.8.html) nêu rõ dry run thành công không bảo đảm resize sau đó thành công.

Không dùng `lvreduce --test` như bước duy nhất trước khi cắt. Cũng không bỏ fsck vì “dry run đã PASS”.

### 9.3. Không biến lỗi từ chối thành hướng dẫn bỏ kiểm tra

Nếu helper nói filesystem lớn hơn đích hoặc không hỗ trợ, thông báo đó xác nhận một điều kiện chưa đạt. Thêm `--fs ignore`, nofsck, force hoặc ép trả lời yes không giải quyết điều kiện ấy.

Đặc biệt, “đã unmount” chỉ là một tiền đề cho ext4 shrink; nó không tự chứng minh filesystem đã thu nhỏ đủ. Kích thước geometry thật mới là dữ kiện để so với LV đích.

## 10. Chẩn đoán và hành động khi không đạt

### 10.1. Phân loại theo mốc cuối thành công

| Triệu chứng | Trạng thái cần giữ | Hành động phù hợp |
|---|---|---|
| Không xác minh được nguồn/UUID | Chưa thay đổi | Dừng, hoàn thiện hồ sơ thiết bị |
| Không unmount được | Giữ LV và lớp dưới nguyên | Xử lý tiến trình/FD/dependency còn dùng |
| E2fsck chưa sạch | Không resize, không giảm LV | Điều tra lỗi và khả năng phục hồi |
| Backup một phần hoặc checksum sai | Không shrink | Sửa quy trình backup, kiểm chứng lại |
| Resize2fs báo đích quá nhỏ | LV vẫn lớn | Chọn đích hợp lý hơn hoặc migration |
| Resize2fs thất bại giữa chừng | Không cắt LV | Giữ nguyên lớp dưới, thu thập lỗi, phục hồi nếu cần |
| Geometry lớn hơn LV đích | Không lvreduce | Xem lại resize và mục tiêu |
| Lvreduce bị kiểm tra từ chối | Giữ trạng thái hiện có | Đọc nguyên nhân, không dùng ignore/force |
| Lvreduce đúng, fsck sau đó lỗi | Không mount ghi | Bảo toàn bản sao và điều tra/phục hồi |
| Mount được nhưng checksum sai | Không cho ứng dụng ghi | Xem dữ liệu và nguồn, không ghi đè để che lỗi |
| VFree tăng khác kế hoạch | Không cấp tiếp extent | Kiểm tra baseline, đơn vị và thao tác khác |
| LV giảm nhầm hoặc quá nhỏ | Dừng ghi vào VG liên quan | Chuyển sang xử lý sự cố, không thử nhiều lệnh sửa |

Khi có dấu hiệu I/O error hoặc thiết bị bất ổn, resize không còn là công việc capacity thông thường. Cần ưu tiên bảo toàn và phục hồi, không tiếp tục biến đổi cấu trúc.

### 10.2. Filesystem đã nhỏ nhưng LV chưa giảm

Đây là một điểm dừng có thể kiểm soát:

~~~text
Filesystem 176 MiB
LV vẫn 256 MiB
Lớp bên trong vẫn vừa lớp bên ngoài
~~~

Có thể giữ trạng thái đó để kiểm tra thêm. Nếu quyết định quay lại trước khi giảm LV, một quy trình mở rộng filesystem tới thiết bị hiện tại có thể được dùng sau khi xác minh; không cần cắt LV chỉ vì đã chạy xong bước filesystem.

Tuy nhiên, không đưa ứng dụng trở lại ghi rồi tiếp tục dùng geometry cũ làm bằng chứng. Khi trạng thái thay đổi, phải đánh giá và kiểm tra lại trước lần shrink tiếp theo.

### 10.3. LV đã giảm sai: không sửa bằng mkfs

Nếu filesystem bị cắt ngắn, chạy mkfs tạo filesystem mới chứ không khôi phục cấu trúc cũ. Fsck với các câu trả lời ép cũng có thể ghi thêm thay đổi trong khi nguồn đã mất phần không gian.

Một phản ứng có kiểm soát là:

1. Dừng nguồn ghi và tránh cấp phát các extent vừa trả.
2. Ghi kích thước cũ/mới, UUID, metadata và lệnh thực sự đã chạy.
3. Giữ bản backup/manifest không thay đổi.
4. Xác định đích phục hồi có đủ kích thước và đúng lớp.
5. Thực hiện phục hồi theo quy trình đã thử trên bản sao hoặc môi trường riêng.

Bài không cung cấp một lệnh ghi raw backup ngược vào thiết bị bất kỳ. Việc phục hồi cần xác minh đích, bảo đảm đủ kích thước và biết dữ liệu nào có thể mất sau thời điểm backup. Đừng đảo `if=`/`of=` trong một lệnh dd theo trí nhớ.

### 10.4. Thời điểm trả extent và tính không đảm bảo của hoàn tác

Sau lvreduce, extent trở thành free của VG. Một LV khác có thể được cấp các extent ấy và ghi nội dung mới. Ngay cả chưa cấp lại, việc lvextend sau đó không phải chứng cứ hệ thống sẽ phục hồi cùng mapping một cách tự động như cũ.

Metadata archive có thể giúp chuyên gia hiểu ánh xạ trước thay đổi. Nó không làm nội dung đã ghi đè xuất hiện lại. Một kế hoạch rollback phải dựa trên backup và quy trình được kiểm chứng, không chỉ giữ số kích thước cũ trong ghi chú.

### 10.5. Tệp bị mất và quyền bị sai là hai vấn đề khác nhau

Nếu marker tồn tại nhưng user không đọc được, xem source/target, UID/GID, mode/ACL và trạng thái mount. Resize không nên được dùng làm lý do chmod/chown rộng.

Nếu marker hoặc payload thật sự không khớp checksum, giữ nguyên dữ liệu để điều tra. Không sửa quyền rồi coi lỗi nội dung đã được giải quyết. Ngược lại, checksum nội dung OK chưa chứng minh mọi ACL/xattr hoặc cấu hình ứng dụng production đã được bảo toàn; lab chỉ có tập tiêu chí nhỏ đã biết.

### 10.6. Giữ log có phạm vi

Các thông tin nên giữ:

~~~text
Phiên bản kernel/LVM/e2fsprogs
Thiết bị và quan hệ PV→VG→LV→filesystem
Kích thước cũ, kích thước đích, extent size
Mã trả về và thông báo fsck/resize/reduce
Geometry trước và sau
Checksum và kết quả đọc backup
Trạng thái mount trước/sau
VFree trước/sau
~~~

Có thể xem kernel log trong khoảng thời gian xảy ra lỗi:

~~~bash
sudo journalctl -b -k --since "10 minutes ago" --no-pager
~~~

Không thêm các tùy chọn debug/force ngẫu nhiên để lấy một đầu ra khác. Báo cáo phải phân biệt lệnh dự định chạy với lệnh thực sự đã chạy, nhất là dấu âm và đơn vị.

## 11. Phương án migration khi không nên shrink tại chỗ

### 11.1. Trình tự khái niệm

~~~text
Nguồn còn nguyên
  → tạo LV/FS đích đủ cho dữ liệu và biên
    → copy/restore theo phương pháp phù hợp
      → kiểm tra dữ liệu và metadata
        → ngừng ghi hoặc đồng bộ lần cuối
          → chuyển ứng dụng/điểm gắn
            → kiểm chứng
              → giữ nguồn để quay lại trong thời gian đã định
~~~

Migration cần dung lượng tạm cho nguồn và đích cùng tồn tại. Nếu VG không đủ free, phải cung cấp nơi lưu khác hoặc dùng kế hoạch backup/restore có downtime phù hợp; không cắt nguồn trước để “lấy chỗ tạo đích” khi chưa có bản sao độc lập.

### 11.2. Những gì cần bảo toàn

| Loại dữ liệu | Điều cần đánh giá |
|---|---|
| Tệp thường | Nội dung, ownership, mode và timestamps cần giữ |
| Cây có hard link | Quan hệ nhiều tên tới cùng inode theo mục tiêu |
| ACL/xattr/capability | Công cụ sao chép và filesystem đích có giữ được không |
| Sparse file | Có bảo toàn hole hay làm tăng dung lượng thực |
| Database | Backup/restore hoặc luồng copy được ứng dụng hỗ trợ |
| Socket/PID/tệp tạm | Có nên tái tạo thay vì sao chép |
| Mount lồng/subvolume | Phạm vi dữ liệu thật cần chuyển |
| Danh tính | UID/GID ở đích có cùng ý nghĩa không |

Một lệnh copy thông thường không tự chứng minh đủ các thuộc tính này. Chọn công cụ theo yêu cầu, xem lỗi và kiểm chứng đích. Không dùng chỉ tổng byte hoặc số tệp như bằng chứng dữ liệu đã đầy đủ.

### 11.3. Chuyển mount và tránh ghi vào thư mục nền

Khi chuyển điểm gắn, ứng dụng phải dùng đúng filesystem đích. Nếu mount thất bại mà ứng dụng vẫn ghi vào thư mục nền trên root, bạn có thể tạo thêm một bộ dữ liệu khác.

Cần kiểm tra exact mountpoint, source/UUID và dependency dịch vụ. Dòng fstab mới không tự đồng bộ nội dung từ nguồn cũ. Giữ nguồn nguyên vẹn cho tới khi tiêu chí chuyển đổi đạt và chính sách thu hồi cho phép.

## 12. Bài tập tự luyện

Các bài tập là tình huống độc lập để thiết kế và tính toán. Tên thiết bị/UUID là ký hiệu; không thực thi trên hệ thống thật từ dữ kiện trong đề.

### Bài 1 — Thứ tự của hai lớp

Một LV ext4 100 GiB có 20 GiB dữ liệu. Quản trị viên muốn LV còn 40 GiB và dự định giảm LV trước rồi chạy resize2fs sau.

Giải thích điều gì có thể hỏng và viết thứ tự công việc đúng ở mức khái niệm, bao gồm backup và kiểm chứng.

### Bài 2 — Used không phải geometry

`df` báo Used 20 GiB. Header ext4 vẫn mô tả filesystem 100 GiB. Có thể coi filesystem hiện tại vừa trong LV 40 GiB chưa?

Nêu đại lượng cần so sánh ngay trước lvreduce và vì sao tổng nội dung tệp chưa đủ.

### Bài 3 — Tính extent và byte

Cho:

~~~text
LV cũ: 256 MiB
PE size: 4 MiB
LV đích: 192 MiB
Filesystem tạm: 176 MiB
~~~

Tính số LE cũ, số LE đích, số extent trả về VG và khoảng đệm giữa filesystem tạm với LV đích. Đổi LV đích sang byte.

### Bài 4 — Geometry vượt đích

Sau một thao tác được cho là shrink, header báo:

~~~text
Block count: 52000
Block size: 4096
LV đích: 192 MiB
Dữ liệu tệp: 40 MiB
~~~

Tính kích thước filesystem và quyết định có được giảm LV theo đích này không. Vì sao 40 MiB dữ liệu không thay đổi kết luận?

### Bài 5 — Không có hậu tố

Một người định dùng `resize2fs DEVICE 176` để thu filesystem còn 176 MiB.

Điều gì sai về đơn vị? Hậu quả nào có thể xuất hiện? Có nên thêm force nếu công cụ từ chối không?

### Bài 6 — Tuyệt đối và tương đối

LV hiện có 256 MiB. Phân biệt ý định của:

~~~text
lvreduce -L 192M ...
lvreduce -L -192M ...
~~~

Nếu lệnh thứ hai được hiểu là giảm tương đối và thực hiện được, kích thước cuối theo số học là bao nhiêu? Vì sao cần đọc lời nhắc và dùng đích tuyệt đối trong lab?

### Bài 7 — Mã e2fsck

Một lần e2fsck trả 1; lần khác trả 5.

1. Mã 1 có nhất thiết nghĩa không sửa được gì không?
2. Mã 5 kết hợp những trạng thái nào?
3. Khi nào lab mới cho phép chuyển sang shrink?
4. Có nên dùng `-y` để làm mã trả về hết lỗi không?

### Bài 8 — XFS và phiên bản

Máy Ubuntu đang dùng XFS. Một người đọc một bài cũ nói XFS không có shrink; người khác thấy man upstream mới nhắc shrink allocation group cuối.

Nêu quyết định phù hợp cho môi trường chưa xác nhận khả năng kernel/xfsprogs/filesystem. Có được dùng chuỗi resize2fs rồi lvreduce của ext4 không?

### Bài 9 — Backup không cùng phạm vi

Một bản backup được lưu vào thư mục nằm bên trong LV sắp thu nhỏ. Có thêm một tệp vgcfgbackup.

Đã có khả năng phục hồi nội dung độc lập chưa? Nêu hạn chế của cả hai loại bản sao.

### Bài 10 — Filesystem nhỏ nhưng LV còn lớn

Ext4 đã resize thành công xuống 176 MiB, LV vẫn 256 MiB, nhưng cửa sổ bảo trì sắp hết. Quản trị viên thấy chưa có VFree tăng và định chạy lvreduce ngay cho xong.

Có bắt buộc hoàn thành bước cắt không? Trạng thái hiện tại có hợp lệ về quan hệ kích thước không? Nếu mount lại cho ghi rồi quay lại shrink sau, bằng chứng nào cần làm mới?

### Bài 11 — Thử backup

Hash raw backup khớp LV offline. Đã đủ để khẳng định cả dịch vụ production phục hồi được chưa?

Trong lab, mount chỉ đọc backup và kiểm checksum mẫu bổ sung bằng chứng gì? Vì sao backup loop dùng đúng path thay vì tự chọn theo UUID trùng?

### Bài 12 — Shrink nhầm và “undo”

LV đã bị giảm quá nhỏ. Sau đó extent trả về được cấp cho LV khác và có ghi mới. Có người đề xuất lvextend về kích thước cũ rồi khôi phục metadata archive để chắc chắn lấy lại dữ liệu.

Vì sao sự chắc chắn đó không có cơ sở? Hành động đầu tiên cần ưu tiên là gì?

### Bài 13 — PV/đĩa chưa nhỏ lại

Sau giảm LV đúng 64 MiB, VFree tăng 64 MiB nhưng PV và đĩa ảo vẫn giữ kích thước cũ.

Có phải lvreduce chưa hoàn tất không? Phân biệt mục tiêu trả extent cho VG với trả dung lượng ở lớp đĩa/hypervisor.

### Bài 14 — Tiêu chí báo hoàn thành

Một báo cáo có nội dung: “Lvreduce exit 0, mount lại được, xong.” Hãy bổ sung ít nhất tám mục bằng chứng quan trọng, trong đó có dữ liệu, geometry, backup và VFree.

Nêu một điều lab runtime chưa kiểm thử và các đối tượng fixture không được xóa khi kết thúc bài.

## 13. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

Giảm LV có thể loại bỏ vùng vẫn chứa dữ liệu hoặc metadata của filesystem 100 GiB. Chạy resize2fs sau không làm các block đã bị cắt xuất hiện lại.

Thứ tự là xác minh topology và hỗ trợ, tạo/kiểm chứng backup, ngừng ghi, unmount theo yêu cầu, kiểm tra filesystem, thu filesystem xuống kích thước phù hợp, kiểm chứng geometry ≤ LV đích, giảm LV, kiểm tra lại filesystem, mount và đối chiếu dữ liệu/ứng dụng. Mỗi lỗi trước khi cắt đều là điểm dừng.

### Bài 2

Chưa. Header còn mô tả một filesystem 100 GiB dù tệp dùng ít hơn. Cần resize filesystem thực sự và đọc geometry mới trước khi cắt thiết bị.

Đại lượng so trực tiếp ở topology đơn giản của bài là block count × block size của filesystem và số byte LV cuối. Tổng tệp không phản ánh metadata hay vị trí các vùng đang dùng.

### Bài 3

~~~text
LE cũ: 256 / 4 = 64
LE mới: 192 / 4 = 48
Extent trả: 64 - 48 = 16
Dung lượng trả: 16 × 4 = 64 MiB
Khoảng đệm: 192 - 176 = 16 MiB
LV đích: 192 × 1024 × 1024 = 201.326.592 byte
~~~

Số liệu thật phải được đọc lại sau lệnh; công cụ có ràng buộc làm tròn và topology khác có thể không dùng mô hình đơn giản này.

### Bài 4

~~~text
52.000 × 4096 = 212.992.000 byte
212.992.000 / 1.048.576 = 203,125 MiB
~~~

203,125 MiB lớn hơn 192 MiB, nên không được cắt LV xuống đích. 40 MiB nội dung không thay thế kích thước cấu trúc filesystem. Cần kiểm tra vì sao resize chưa tới mục tiêu hoặc chọn kế hoạch khác; không force lvreduce.

### Bài 5

Không có hậu tố, size của resize2fs được hiểu theo số filesystem block. Với block 4096 byte, 176 block chỉ là 720.896 byte, không phải 176 MiB.

Công cụ có thể từ chối vì quá nhỏ; không ép bỏ kiểm tra. Dùng đơn vị đúng theo kế hoạch và kiểm chứng geometry, không dựa vào phỏng đoán công cụ “tự hiểu”.

### Bài 6

Lệnh đầu đặt kích thước cuối 192 MiB. Lệnh thứ hai yêu cầu bớt 192 MiB theo dạng tương đối, nên số học từ 256 còn 64 MiB.

Cả hai đều không tự chứng minh filesystem vừa thiết bị. Đích tuyệt đối dễ đối chiếu và tránh giảm lặp thêm theo một delta, nhưng vẫn phải kiểm tra nguồn, geometry và lời nhắc. Không chạy lại lệnh dựa trên giả định trạng thái chưa đổi.

### Bài 7

Mã 1 nghĩa đã sửa lỗi. Mã 5 là 1 + 4: có sửa nhưng vẫn còn lỗi chưa sửa.

Lab chỉ chuyển bước khi offline check đạt 0 sau cách xử lý đã nêu; với mã 1 cần đọc thông báo và kiểm tra lại một lần. Mã còn lỗi hoặc lỗi vận hành thì dừng. Ép yes không phải cách biến một filesystem chưa được hiểu thành an toàn để shrink.

### Bài 8

Phải xác minh khả năng của đúng tổ hợp phiên bản và ràng buộc của filesystem hiện tại. Một khả năng giới hạn trong tài liệu upstream mới không bảo đảm máy triển khai hỗ trợ shrink mong muốn.

Không dùng resize2fs cho XFS và không cắt LV theo công thức ext4. Khi chưa xác nhận, chọn kế hoạch migration sang một filesystem nhỏ hơn, giữ nguồn và backup để kiểm chứng/quay lại.

### Bài 9

Backup trong chính LV nằm cùng vùng có thể bị cắt hoặc hỏng; nó chưa là bản sao độc lập khỏi thao tác đang làm. Nó còn tiêu thụ không gian trên filesystem mục tiêu.

Vgcfgbackup lưu metadata LVM, không có nội dung đầy đủ của tệp trong LV. Cần backup dữ liệu ngoài phạm vi, đúng tính nhất quán và đã kiểm chứng khả năng đọc/phục hồi.

### Bài 10

Không bắt buộc cắt chỉ để hoàn thành chuỗi lệnh. Filesystem 176 MiB trong LV 256 MiB đáp ứng quan hệ chứa; VFree chưa tăng vì chưa giảm LV.

Nếu mount lại cho ghi, mức dùng và metadata có thể đổi. Trước một lần shrink sau cần đánh giá/kiểm chứng lại dữ liệu, trạng thái nguồn ghi, backup, fsck và geometry phù hợp; không dùng biến geometry cũ như một chứng chỉ còn hiệu lực.

### Bài 11

Hash bằng nhau của bản copy offline chứng minh byte copy khớp tại thời điểm đo, chưa chứng minh quy trình phục hồi toàn dịch vụ, tính đầy đủ của ứng dụng hoặc khả năng chịu lỗi vật lý của nơi lưu backup.

Mount chỉ đọc và kiểm checksum mẫu chứng minh filesystem trong image có thể đọc được cùng nội dung thử dự kiến. Backup mang UUID filesystem như nguồn; chỉ định rõ loop/path giúp không lựa nhầm một đối tượng khác có cùng UUID khi cả hai được hệ thống nhìn thấy.

### Bài 12

Extent cũ có thể đã bị ghi bởi LV khác. Tăng kích thước và khôi phục mapping không tái tạo byte nội dung đã bị ghi đè; việc cấp lại cũng không tự đảm bảo đúng extent cũ.

Ưu tiên dừng ghi/cấp phát thêm và giữ bằng chứng cùng bản sao không đổi, rồi thực hiện quy trình phục hồi phù hợp. Không tiếp tục nhiều lệnh sửa lên nguồn khi chưa có kế hoạch.

### Bài 13

Không phải dấu hiệu thất bại. Mục tiêu lvreduce là giảm LV và trả extent về VG; kích thước PV/partition/đĩa bên dưới không tự thay đổi.

Muốn trả dung lượng cho lớp đĩa/hypervisor cần quy trình được hỗ trợ ở từng lớp, bao gồm vị trí extent còn sử dụng và cấu trúc bên dưới. Bài không thực hiện công việc đó và không có lệnh truncate backing file.

### Bài 14

Báo cáo nên có:

- Nhận diện đúng PV/VG/LV và UUID filesystem.
- Phiên bản/cơ chế và loại LV/filesystem phù hợp.
- Kích thước LV cũ/đích cùng PE size.
- Backup bên ngoài với byte/hash khớp và phép đọc dữ liệu mẫu.
- Filesystem đã ngừng ghi/unmount và fsck offline sạch.
- Geometry sau shrink không vượt LV đích trước lvreduce.
- Lvreduce trả đúng kích thước, VFree tăng đúng extent.
- Fsck sau thay đổi sạch.
- Exact mount source/target/type/options đúng.
- Checksum dữ liệu mẫu OK, UUID và trạng thái cuối được ghi.

Lab không kiểm thử boot, root shrink, phục hồi toàn ứng dụng hoặc thu nhỏ PV/đĩa. Không xóa PV loop gốc, VG, LV, backing image hay điểm gắn fixture. Chỉ loop kiểm chứng backup và thư mục tạm tương ứng được tháo/gỡ; báo cáo và backup được giữ theo vòng đời đã nêu.

## 14. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi giải thích được khả năng shrink của filesystem đang dùng, chọn đúng đích với biên phù hợp và chứng minh filesystem đã nằm trọn trong kích thước LV dự định trước khi cắt.

Với ext4 lab, kết quả cần là backup đã được kiểm chứng, mọi bước offline check đạt yêu cầu, LV giảm đúng, VFree tăng hợp lý và dữ liệu mẫu vẫn khớp sau mount. Ghi rõ phạm vi runtime và những gì chưa kiểm thử.

Một quy trình có kiểm soát luôn cho phép dừng khi điều kiện chưa đạt. Lệnh bị từ chối là thông tin cần xử lý; force, format lại hoặc tăng LV về số cũ không thay thế bằng chứng và kế hoạch phục hồi.

