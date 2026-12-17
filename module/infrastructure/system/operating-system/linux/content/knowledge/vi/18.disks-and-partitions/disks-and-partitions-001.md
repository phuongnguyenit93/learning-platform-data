# Định danh ổ đĩa SATA, NVMe, thiết bị ảo và phân vùng

Một lệnh quản trị đĩa chỉ an toàn khi bạn biết chính xác đường dẫn đó đại diện cho đối tượng nào. `/dev/sda` và `/dev/sda1` có quan hệ nhưng không cùng phạm vi. `/dev/nvme0` và `/dev/nvme0n1` còn khác cả loại node. Một volume ở `/dev/mapper` có thể nằm trên nhiều lớp hoặc nhiều ổ bên dưới.

Tên đánh số giúp truy cập thiết bị trong phiên hiện tại, nhưng chưa phải danh tính bền vững. Mục tiêu của bài là đọc tên, loại đối tượng, quan hệ phụ thuộc và các định danh để lập được một chuỗi đối chiếu rõ ràng trước các thao tác quản trị tiếp theo.

Bài học thực hành trên Ubuntu 24.04 LTS bằng Bash. Tên ổ, model, serial, UUID và sơ đồ bên dưới là dữ liệu minh họa. Máy thật có thể dùng cấu trúc khác; không cố làm cấu hình giống ví dụ.

## 1. Mục tiêu và giới hạn thực hành

Sau bài học, bạn có thể:

- Phân biệt ổ/thiết bị khối, namespace, phân vùng, filesystem và điểm mount.
- Đọc các tên SATA/SCSI, NVMe, VirtIO, Xen và một số thiết bị khối tổng hợp.
- Dùng lsblk để nhận diện đối tượng và các lớp liên quan.
- Phân biệt tên kernel, serial/WWN, UUID filesystem và PARTUUID.
- Truy từ một thư mục đang dùng về nguồn filesystem rồi đối chiếu với thiết bị bên dưới.
- Ghi lại đúng đối tượng, phạm vi và điều chưa xác minh.

Các lệnh trong bài dùng để đọc thông tin. Không tạo hoặc xóa phân vùng, tạo filesystem, mount/unmount, bật/tắt swap, mở/đóng volume mã hóa hoặc thay đổi tên thiết bị.

Đọc metadata có thể cần quyền quản trị và có thể tạo hoạt động đọc trên thiết bị. Chỉ truy vấn đúng đối tượng cần thiết, đặc biệt khi hệ thống đang có sự cố lưu trữ.

Không có một cột “chưa mount” nào đủ chứng minh thiết bị được phép ghi đè. Bài này giúp xác định danh tính; việc sử dụng hoặc xóa dữ liệu cần nhiệm vụ và kiểm tra riêng.

## 2. Năm lớp cần tách biệt

| Lớp | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Thiết bị lưu trữ nhìn từ hệ điều hành | /dev/sda, /dev/vda, /dev/nvme0n1 | Kernel đang cung cấp đối tượng khối nào? |
| Phân vùng | /dev/sda2, /dev/nvme0n1p2 | Đối tượng này là một vùng được bảng phân vùng mô tả ở đâu? |
| Volume hoặc lớp tổng hợp | /dev/mapper/vg0-root, /dev/md0 | Dữ liệu được ánh xạ, ghép hoặc mã hóa qua lớp nào? |
| Filesystem hoặc nội dung có chữ ký | ext4, xfs, crypto_LUKS, LVM2_member | Trong đối tượng đó đang có kiểu nội dung nào được nhận diện? |
| Điểm mount | /, /home, /srv/data | Filesystem đang xuất hiện ở đâu trong cây thư mục? |

Không phải mọi nội dung có chữ ký đều là filesystem có thể mount trực tiếp. `crypto_LUKS` mô tả một lớp mã hóa; `LVM2_member` mô tả thành phần LVM; `linux_raid_member` mô tả thành viên RAID.

Một sơ đồ đơn giản:

```text
Thiết bị đĩa /dev/sda
        |
Phân vùng /dev/sda2
        |
Filesystem ext4
        |
Điểm mount /srv/data
```

Một sơ đồ khác:

```text
Namespace NVMe /dev/nvme0n1
        |
Phân vùng /dev/nvme0n1p3
        |
Volume mã hóa
        |
LVM và logical volume
        |
Filesystem
        |
Điểm mount /
```

Đó chỉ là hai cách tổ chức. Filesystem có thể nằm trực tiếp trên cả một thiết bị, không qua phân vùng. LVM, RAID hoặc mã hóa cũng có thể được sắp theo thứ tự khác. Không suy ra cấu trúc chỉ từ thói quen cài đặt.

### 2.1. “Disk” trong công cụ chưa chắc là một ổ vật lý độc lập

Một namespace NVMe, virtual disk của máy ảo hoặc logical drive của RAID phần cứng có thể xuất hiện như một thiết bị kiểu disk. Hệ điều hành đang nói về đối tượng khối được cung cấp cho nó.

Muốn báo cáo số ổ vật lý, phải biết môi trường và ánh xạ tới phần cứng hoặc nền tảng lưu trữ. Không đếm các dòng TYPE=disk rồi mặc định đó là số SSD/HDD gắn trong chassis.

### 2.2. Một tên /dev không phải thư mục chứa các tệp người dùng

Device node cho phép truy cập đối tượng thiết bị qua giao diện kernel. Nó không phải tệp dữ liệu thông thường để mở bằng trình soạn thảo.

Trong bài chỉ dùng các công cụ đọc cấu trúc và metadata. Không chạy cat lên cả ổ để “xem bên trong”, không chuyển hướng đầu ra lệnh vào một đường dẫn /dev và không tạo node bằng tay.

## 3. Đọc tên SATA, SCSI và USB

### 3.1. Quy tắc tên sd

Các ví dụ thường gặp:

| Tên | Cách hiểu trong sơ đồ thông thường |
|---|---|
| /dev/sda | Một thiết bị đĩa theo lớp sd của kernel. |
| /dev/sdb | Một thiết bị khác được lớp đó đánh tên. |
| /dev/sda1 | Phân vùng số 1 trên sda. |
| /dev/sda2 | Phân vùng số 2 trên sda. |
| /dev/sda10 | Phân vùng số 10 trên sda, không phải phân vùng 1 của “ổ sda1”. |

Tên sd không chỉ dành cho HDD SCSI vật lý. SATA qua lớp libata, SAS, nhiều USB mass storage, virtual SCSI và logical drive của controller cũng có thể mang tên này.

Vì vậy, `sda` không chứng minh thiết bị là SATA, là HDD có đĩa quay hoặc là ổ trong máy. Phải đối chiếu TYPE, TRAN, model, thông tin udev và môi trường.

Sau sdz có thể còn sdaa và các tên tiếp theo. Phân loại bằng “chỉ lấy ba ký tự đầu” sẽ làm sai khi tên dài hơn. Dùng thông tin quan hệ mà công cụ cung cấp thay vì tự cắt chuỗi.

### 3.2. Chữ a/b không phải số cổng SATA được bảo đảm

sda thường là một thiết bị được phát hiện trước trong lớp tên đó, nhưng thứ tự có thể đổi khi boot, thay controller, thêm ổ hoặc thay topology. sda không mặc định là ổ hệ điều hành; sdb cũng không mặc định là ổ trống.

Một USB cắm thêm có thể xuất hiện dưới một tên sd. Nếu tháo rồi cắm lại, tên và số major/minor cũng có thể khác. Đối chiếu danh tính lại trước mỗi tác vụ, không dùng tên từ ghi chú cũ như một bằng chứng đủ.

### 3.3. Số phân vùng là chỉ số, không phải vị trí vật lý hay loại filesystem

Phân vùng số 1 không buộc phải là filesystem gốc, còn số 2 không buộc là swap. Sau xóa/thêm hoặc thay đổi bảng phân vùng, chỉ số và thứ tự vùng trên đĩa không nhất thiết diễn giải được bằng một suy đoán đơn giản.

Tên sda5 không tự chứng minh đang dùng LVM hay ext4. Trên bảng phân vùng MBR truyền thống, số từ 5 có ý nghĩa trong cách đánh số logical partition, nhưng GPT có cách tổ chức khác. Chủ đề hiện tại chỉ yêu cầu nhận diện bằng dữ liệu thực tế, chưa chỉnh bảng phân vùng.

## 4. Đọc tên NVMe mà không nhầm lớp

### 4.1. Controller, namespace và partition

Trong cấu hình NVMe cục bộ đơn giản, bạn thường gặp:

| Tên | Đối tượng |
|---|---|
| /dev/nvme0 | Node ký tự dùng giao tiếp với controller NVMe. |
| /dev/nvme0n1 | Thiết bị khối namespace NVMe. |
| /dev/nvme0n1p1 | Phân vùng số 1 trong namespace đó. |
| /dev/nvme0n1p2 | Phân vùng số 2 trong namespace đó. |
| /dev/nvme1n1 | Một tên namespace NVMe khác trên hệ thống. |

Dấu p tách chỉ số phân vùng khỏi tên thiết bị đã kết thúc bằng số. Với `nvme0n1p2`, đối tượng cha của partition là `nvme0n1`; đừng bỏ cả n1 rồi trỏ nhầm tới node controller.

NVMe namespace là một không gian block address được subsystem cung cấp. Nó không phải phân vùng GPT/MBR do bạn nhìn thấy với hậu tố p. NVM Express giải thích namespace như một lớp trừu tượng lưu trữ riêng trong [tài liệu NVMe namespaces](https://nvmexpress.org/resource/nvme-namespaces/).

### 4.2. Không biến phần số thành định danh vật lý cố định

Trong bài nhập môn có thể đọc tên để nhận ra họ đối tượng, nhưng không dùng tiền tố nvme0 làm mã ổ vật lý hoặc số khe cố định. Các chỉ số là cách kernel biểu diễn trong môi trường đó.

Với multipath, NVMe over Fabrics hoặc cấu hình namespace phức tạp, quan hệ giữa tên block namespace, controller và subsystem không còn đơn giản như một ổ cục bộ một controller. Một namespace có thể truy cập qua nhiều đường. Tài liệu [Linux NVMe multipath](https://www.kernel.org/doc./html/latest/admin-guide/nvme-multipath.html) mô tả cơ chế này.

Không suy số ổ vật lý từ số namespace. Cũng không dùng riêng một hậu tố trong tên để thay cho kết quả truy vấn namespace/controller khi nhiệm vụ cần ánh xạ chính xác.

### 4.3. M.2 không đồng nghĩa NVMe

M.2 mô tả dạng kết nối/kích thước của một nhóm module; một SSD M.2 có thể dùng SATA hoặc NVMe tùy phần cứng. Tên kernel và giao thức phải được đối chiếu từ hệ thống.

Tương tự, một node NVMe có thể do nền tảng ảo hóa hoặc hệ thống lưu trữ cung cấp. Tên nvme không tự chứng minh một SSD vật lý nằm ngay trong máy khách.

## 5. Nhận diện thiết bị ảo và các lớp tổng hợp

### 5.1. Virtual disk của máy ảo

| Tên thường gặp | Nguồn cung cấp thường gặp | Điều chưa chứng minh |
|---|---|---|
| /dev/vda, /dev/vdb | VirtIO block. | Không cho biết đĩa host nằm ở SATA hay NVMe. |
| /dev/vda1 | Phân vùng trong virtual disk vda. | Không phải phân vùng trực tiếp của host mà máy khách luôn nhìn được. |
| /dev/xvda, /dev/xvdb | Thiết bị khối kiểu Xen. | Không cho biết chính xác số ổ vật lý phía sau. |
| /dev/sda | Có thể là virtual SCSI. | Tên sd chưa chứng minh chạy trên phần cứng trực tiếp. |
| /dev/nvme0n1 | Có thể là namespace qua controller NVMe ảo. | Không tự là SSD riêng được gắn vật lý cho máy khách. |

Một máy ảo dùng VirtIO SCSI có thể mang tên sd thay vì vd. Vì vậy, tên node chỉ là một phần của cách nhận diện, không phải phép phát hiện hypervisor đáng tin cậy.

Virtual disk có thể dựa trên một tệp image, logical volume, storage pool hoặc volume mạng phía host. Trong máy khách, bạn chỉ kết luận được phạm vi được nền tảng cung cấp; muốn truy tới host cần dữ liệu từ quản trị nền tảng.

### 5.2. Device mapper, LVM và mã hóa

Các đường dẫn thường thấy:

```text
/dev/dm-0
/dev/mapper/cryptdata
/dev/mapper/vg0-root
/dev/vg0/root
```

Chúng có thể là các tên hoặc symlink dẫn tới đối tượng ánh xạ, tùy cấu hình. Số dm-0 là tên kernel hiện tại, không phải tên một ổ vật lý bền vững. Không tự tạo đường dẫn mapper bằng cách ghép tên đoán.

lsblk có thể hiển thị TYPE như crypt hoặc lvm để mô tả lớp đang thấy. Tên mapper không tự nói có bao nhiêu ổ bên dưới; một logical volume có thể sử dụng nhiều physical volume.

Không đánh đồng logical volume với logical partition của MBR. Hai thuật ngữ có chữ “logical” nhưng thuộc hai cơ chế khác nhau.

### 5.3. RAID, loop, zram và các đối tượng khác

| Tên | Nhận diện ban đầu |
|---|---|
| /dev/md0 hoặc tên md khác | Thiết bị RAID phần mềm theo cấu hình. |
| /dev/loop0 | Thiết bị khối ánh xạ tới dữ liệu nền, thường là tệp image. |
| /dev/zram0 | Thiết bị khối dùng bộ nhớ nén theo cấu hình. |
| /dev/mmcblk0 | Một thiết bị qua lớp MMC/SD/eMMC tương ứng. |
| /dev/mmcblk0p1 | Phân vùng số 1 trên mmcblk0. |
| /dev/sr0 | Thiết bị quang hoặc dạng thiết bị quang được hệ thống cung cấp. |

Trên Ubuntu có Snap, bạn có thể thấy nhiều loop device chỉ đọc gắn với filesystem squashfs của gói. Chúng không phải mỗi cái tương ứng một ổ SSD mới. Không tháo loop hoặc xóa image chỉ để danh sách đĩa ngắn hơn.

Loop là một đối tượng ánh xạ, không tự chứng minh dữ liệu nằm trong RAM hay trên một ổ vật lý riêng. Xem mô hình tại [tài liệu loop device](https://man7.org/linux/man-pages/man4/loop.4.html). Nếu cần xem nguồn của loop đã có, dùng truy vấn:

```bash
losetup --list --output NAME,BACK-FILE,RO
```

Lệnh chỉ liệt kê, không tạo hoặc tháo loop. Nếu quyền hiện tại không đủ đọc hết thông tin nền, ghi giới hạn đó.

Các quy tắc số thiết bị và một số họ tên được ghi trong [Linux allocated devices](https://docs.kernel.org/admin-guide/devices.html). Không cần ghi nhớ mọi tiền tố; cần biết dùng công cụ để xác nhận đối tượng khi tên chưa quen.

## 6. Khảo sát bằng lsblk theo từng câu hỏi

### 6.1. Ghi bối cảnh và đọc cây tổng thể

```bash
date -Is
uname -r
lsblk --version
lsblk -o NAME,KNAME,PATH,TYPE,MAJ:MIN,SIZE,PKNAME,MOUNTPOINTS
```

| Cột | Cách dùng |
|---|---|
| NAME | Tên hiển thị trong cây quan hệ. |
| KNAME | Tên kernel, hữu ích khi NAME dùng tên ánh xạ dễ đọc. |
| PATH | Đường dẫn thiết bị được công cụ cung cấp. |
| TYPE | Loại đối tượng như disk, part, lvm, crypt hoặc loop. |
| MAJ:MIN | Cặp số thiết bị trong hệ thống đang chạy. |
| SIZE | Dung lượng của chính đối tượng ở dòng đó. |
| PKNAME | Tên kernel của lớp cha được biểu diễn khi có. |
| MOUNTPOINTS | Các điểm mount mà công cụ biết cho filesystem liên quan. |

Cặp major:minor giúp đối chiếu hai tên đang dẫn tới cùng đối tượng trong phiên hiện tại. Nó không phải serial phần cứng và không dùng làm định danh ổ qua nhiều lần boot.

Giữ cột NAME để thấy cây; không lấy các ký tự vẽ cây làm một phần đường dẫn. Nếu không có cột trên phiên bản đang dùng, xem `lsblk --help` và chọn cột hỗ trợ; ô trống cũng cần được ghi là chưa có dữ liệu, không điền số 0.

lsblk không chỉ trình bày danh sách ổ mà còn có thể biểu diễn quan hệ nhiều lớp, nhiều cha. Cách định dạng mặc định có thể thay đổi, nên bài chọn rõ các cột thay vì dựa vào vị trí mặc định.

### 6.2. Thêm thông tin danh tính và đường truyền

```bash
lsblk -d -o NAME,PATH,TYPE,SIZE,MODEL,SERIAL,WWN,TRAN,ROTA,RM,RO
```

`-d` giảm hiển thị các quan hệ phụ thuộc trong lượt xem này; nó không biến đầu ra thành danh sách “chỉ ổ vật lý”. Đọc TYPE của từng dòng, kể cả khi có loop hoặc đối tượng khác.

Các cột hỗ trợ đối chiếu:

- MODEL và SERIAL: chuỗi do nguồn thiết bị hoặc môi trường cung cấp.
- WWN: định danh theo cơ chế thiết bị hỗ trợ, nếu có.
- TRAN: loại đường truyền mà hệ thống xác định được.
- ROTA: đặc tính rotational mà lớp block báo.
- RM: cờ removable được báo, không đồng nghĩa với khái niệm “ổ cắm ngoài”.
- RO: trạng thái chỉ đọc ở lớp được báo, không phải quyền ghi của tài khoản.

ROTA=0 chưa chứng minh một SSD vật lý riêng: thiết bị ảo hoặc lớp tổng hợp cũng có thể báo giá trị đó. TRAN trống không chứng minh ổ không có kết nối. RO=0 không có nghĩa được phép ghi đè và cũng không bảo đảm mọi lớp bên dưới chấp nhận ghi.

Một tên model chung như “Virtual Disk”, một serial rỗng hoặc một WWN trùng cần được xem theo bối cảnh. Không thêm giả định danh tính duy nhất chỉ vì cột có giá trị.

### 6.3. Xem dung lượng theo byte khi cần đối chiếu

```bash
lsblk --bytes -o NAME,PATH,TYPE,SIZE
```

Ví dụ một ổ danh định 500 GB có khoảng 500.000.000.000 byte, tương đương khoảng 465,7 GiB. Dạng hiển thị human-readable của nhiều công cụ dùng lũy thừa 1024 nhưng viết tắt G; không coi chênh lệch đó tự là dung lượng bị mất.

SIZE của đĩa, phân vùng, volume và dung lượng filesystem dùng được không buộc bằng nhau. Có metadata, vùng chưa phân bổ và nhiều lớp; `df` đo filesystem đang dùng, không thay cho kích thước đĩa hoặc bản đồ phân vùng.

Không cộng SIZE của một đĩa với các phân vùng nằm trên nó để tính tổng phần cứng. Đó là các cách nhìn chồng lên cùng dung lượng.

### 6.4. Đọc nội dung và định danh filesystem ở lượt riêng

```bash
lsblk -o NAME,PATH,TYPE,FSTYPE,LABEL,UUID,PARTLABEL,PARTUUID,MOUNTPOINTS
```

Phân biệt TYPE và FSTYPE:

```text
TYPE=part, FSTYPE=ext4          -> một phân vùng chứa ext4 được nhận diện
TYPE=part, FSTYPE=crypto_LUKS   -> một phân vùng có lớp mã hóa LUKS
TYPE=lvm,  FSTYPE=xfs           -> một logical volume chứa XFS
```

FSTYPE trống chỉ có nghĩa chưa có nội dung được nhận diện trong nguồn dữ liệu hiện tại. Nó không chứng minh vùng trống, không có dữ liệu hoặc có thể dùng tùy ý. Có thể là nội dung không hỗ trợ, metadata chưa được đọc, lớp đang khóa hoặc đối tượng không chứa filesystem theo cách thông thường.

MOUNTPOINTS trống cũng không có nghĩa chưa được dùng. Đối tượng có thể là swap, thành viên RAID, physical volume, lớp mã hóa hoặc backing device của một volume đang hoạt động.

Nếu thiết bị vừa xuất hiện, udev có thể chưa hoàn thành việc điền dữ liệu. Đợi quá trình nhận thiết bị phù hợp rồi đọc lại trước khi kết luận thiếu thông tin; không yêu cầu quét hoặc kích hoạt lại toàn máy chỉ vì một ô trống.

## 7. Phân biệt các định danh

| Giá trị | Thường định danh cho | Có thể thay đổi hoặc trùng khi nào? |
|---|---|---|
| /dev/sda, /dev/nvme0n1 | Tên runtime của đối tượng. | Thứ tự phát hiện hoặc bố trí hệ thống thay đổi. |
| Serial, WWN | Thiết bị/LUN theo nguồn cung cấp. | Thiết bị ảo, bridge, thay phần cứng hoặc nguồn khai báo không duy nhất. |
| UUID | Nội dung có chữ ký, thường là filesystem hoặc một lớp như LUKS. | Tạo lại, đổi UUID hoặc clone metadata. |
| PARTUUID | Bản ghi phân vùng. | Tạo lại/đổi định danh hoặc clone bảng phân vùng. |
| LABEL | Nhãn nội dung, thường là filesystem. | Người quản trị thay nhãn; nhiều đối tượng có thể dùng cùng nhãn. |
| PARTLABEL | Nhãn của phân vùng khi bảng phân vùng hỗ trợ. | Có thể thay, trùng và không nói filesystem bên trong. |

UUID và PARTUUID không dùng thay nhau chỉ vì cả hai đều trông như chuỗi định danh dài. Một partition có thể giữ PARTUUID trong khi filesystem bên trong được tạo lại và có UUID mới.

UUID của lớp LUKS bên ngoài cũng khác UUID filesystem trong volume đã mở. Khi nhìn một chuỗi có nhãn UUID, phải ghi nó thuộc lớp nào.

Trên GPT, partition GUID và partition type GUID là hai khái niệm khác nhau: một cái nhận diện bản ghi cụ thể, một cái mô tả loại phân vùng. Tên phân vùng hoặc loại “Linux filesystem” không chứng minh filesystem thực tế đang là ext4.

## 8. Đọc các liên kết bền vững trong /dev/disk

### 8.1. Mỗi nhóm tên theo một tiêu chí khác nhau

```bash
ls -l /dev/disk/by-id
ls -l /dev/disk/by-path
ls -l /dev/disk/by-uuid
ls -l /dev/disk/by-partuuid
```

Chỉ các nhóm có dữ liệu phù hợp mới tồn tại. Một thư mục không có trên máy chưa đủ để kết luận udev hoặc phần cứng bị lỗi.

| Nhóm liên kết | Tiêu chí chính | Cần lưu ý |
|---|---|---|
| by-id | Đặc điểm định danh do thiết bị/nguồn cung cấp. | Có thể có tên cho cả thiết bị và phân vùng; đọc đích thật. |
| by-path | Đường đi kết nối mà hệ thống biểu diễn. | Đổi cổng/controller/topology có thể đổi tên. |
| by-uuid | UUID của nội dung được nhận diện. | Không phải serial ổ; clone có thể tạo UUID trùng. |
| by-partuuid | Định danh phân vùng. | Không chứng minh kiểu filesystem hoặc điểm mount. |

Những liên kết này là tên bổ sung tới device node, không phải bản sao dữ liệu. Một partition có thể được truy cập qua nhiều symlink nhưng vẫn là cùng một đối tượng.

Cách chọn tên phải phù hợp mục tiêu: theo thiết bị, theo vị trí kết nối hay theo nội dung. Xem phân biệt các nhóm tại [tài liệu persistent naming của Red Hat](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_storage_devices/persistent-naming-attributes_managing-storage-devices). Các tên thực tế trên Ubuntu phụ thuộc rule và thuộc tính được cung cấp.

### 8.2. Giải liên kết rồi đối chiếu thuộc tính

Chọn một liên kết thật từ máy, không dùng nguyên tên giữ chỗ:

```bash
readlink -e -- /dev/disk/by-id/TEN_LIEN_KET_THUC_TE
```

`-e` chỉ trả kết quả khi các thành phần đường dẫn tồn tại. Không có kết quả cần được phân biệt với một liên kết đã giải thành công; thiết bị có thể đã bị ngắt hoặc đường dẫn gõ sai.

Sau khi xác định node đích, dùng nó trong lượt đối chiếu. Ví dụ nếu đích thật là /dev/sdb1:

```bash
lsblk -o NAME,PATH,TYPE,MAJ:MIN,PKNAME,SIZE,FSTYPE,UUID,PARTUUID /dev/sdb1
udevadm info --query=property --name=/dev/sdb1
```

Đối chiếu lớp part, cha, định danh và thuộc tính cần thiết. Không suy từ chuỗi by-id rằng đích chắc chắn là cả ổ; một tên có thể đại diện partition.

udevadm info là truy vấn cơ sở dữ liệu/thuộc tính của thiết bị. Nó không đổi rule hoặc phát lại sự kiện. Các cách truy vấn được mô tả trong [tài liệu udevadm](https://www.freedesktop.org/software/systemd/man/255/udevadm.html).

### 8.3. “Bền vững” không có nghĩa bất biến và luôn duy nhất

Một tên theo serial có thể đổi khi thay enclosure hoặc nguồn serial. Một tên theo đường đi có thể đổi sau di chuyển cổng. UUID/PARTUUID được clone có thể trùng giữa hai đối tượng.

Nếu phát hiện trùng định danh, ghi rõ các node cùng xuất hiện và phạm vi. Không dùng một phép tra trả về một kết quả để mặc định chỉ có một thiết bị khớp. Bài này chưa đổi UUID, nhãn hoặc bảng phân vùng để xử lý trùng.

Một symlink hỏng, một metadata cũ hoặc một tên trong ghi chú không thay thế lần đối chiếu hiện tại. Giữ thời điểm thu thập trong báo cáo.

## 9. Đọc chữ ký nội dung bằng blkid

### 9.1. Chọn đúng node cần hỏi

Sau khi đã xác nhận node, ví dụ:

```bash
node='/dev/sdb1'
sudo blkid -p "$node"
```

Đây là truy vấn low-level tới metadata của đối tượng đã chọn, không tạo filesystem. Nếu cần kiểm tra một cả namespace/thiết bị có filesystem trực tiếp, chọn đúng node cấp đó; không mặc định mọi nội dung đều nằm trên partition số 1.

Thông tin có thể gồm TYPE, UUID, LABEL và metadata phân vùng. Trong chế độ -p, tên một số trường có thể khác chế độ tổng hợp, chẳng hạn PART_ENTRY_UUID thay vì PARTUUID. Xem [tài liệu blkid](https://man7.org/linux/man-pages/man8/blkid.8.html).

Chạy blkid không có quyền đầy đủ ở một số chế độ có thể chỉ nhận dữ liệu cache chưa xác minh. Khi độ chính xác cần đọc trực tiếp, dùng truy vấn có mục tiêu và quyền phù hợp; không diễn giải đầu ra cache như một lần kiểm tra mới trên thiết bị.

### 9.2. Diễn giải kết quả theo lớp

Ví dụ:

```text
/dev/sdb1: LABEL="DATA" UUID="11111111-2222-3333-4444-555555555555" TYPE="ext4" ...
```

Đây là chữ ký được nhận diện trên sdb1. Nó chưa chứng minh filesystem đang mount, toàn bộ cấu trúc không lỗi hoặc tệp bên trong còn đúng.

Nếu TYPE là crypto_LUKS, bạn đang đọc lớp ngoài. Nếu TYPE là LVM2_member, đó không phải tên filesystem của mọi logical volume bên trong. Nếu không có kết quả hoặc có cảnh báo mơ hồ, ghi nguyên trạng thái và mã trả về; không coi là “trống”.

Một đối tượng có thể còn nhiều dấu vết metadata từ lịch sử sử dụng. Không tự xóa chữ ký, tạo bảng phân vùng hoặc format để làm kết quả rõ hơn trong bài nhận diện.

## 10. Truy từ thư mục đang dùng về nguồn lưu trữ

### 10.1. Hỏi filesystem chứa đường dẫn

```bash
findmnt --target / -o SOURCE,TARGET,FSTYPE,MAJ:MIN,OPTIONS
findmnt --target /home -o SOURCE,TARGET,FSTYPE,MAJ:MIN,OPTIONS
```

Lệnh thứ hai không chứng minh /home là một mount riêng. Nếu /home nằm trong filesystem gốc, findmnt có thể trả dòng của /. `--target` hỏi filesystem chứa đường dẫn.

Nếu chỉ muốn kiểm tra /home có đúng là điểm mount riêng hay không:

```bash
findmnt --mountpoint /home -o SOURCE,TARGET,FSTYPE,MAJ:MIN
```

Không có kết quả có thể nghĩa đường dẫn đó không là một mountpoint riêng trong phạm vi hiện tại. Sự khác nhau giữa target và mountpoint được mô tả trong [tài liệu findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Các kết quả mô tả mount namespace mà tiến trình quan sát. Trong container hoặc một dịch vụ có namespace riêng, nguồn thấy được có thể khác host.

### 10.2. Đọc nguồn, chưa tự tách chuỗi bằng shell

SOURCE có thể là một node /dev, một nguồn mạng, overlay hoặc nguồn kèm thông tin thư mục/subvolume. Không đưa nguyên chuỗi SOURCE bất kỳ vào lệnh quản trị block device rồi mặc định nó là node hợp lệ.

Nếu SOURCE được xác định là một block device, chọn đúng node từ findmnt/lsblk. Ví dụ hệ thống thật trả /dev/mapper/vg0-root:

```bash
source_node='/dev/mapper/vg0-root'
lsblk --inverse -o NAME,PATH,TYPE,MAJ:MIN,PKNAME,SIZE "$source_node"
```

`--inverse` giúp nhìn phụ thuộc theo hướng ngược từ đối tượng đã chọn. Đọc toàn bộ quan hệ được hiện, không chỉ lấy một PKNAME rồi coi đó là toàn bộ phần cứng.

Với Btrfs nhiều thiết bị, RAID, multipath hoặc volume phức tạp, không phải mọi ánh xạ đều được giải thích đầy đủ bằng một nhánh cây đơn giản. Khi cần danh sách vật lý chính xác, bổ sung công cụ của lớp đó và dữ liệu triển khai.

### 10.3. Ví dụ chuỗi truy ngược

Giả sử dữ liệu của một máy đơn giản cho biết:

```text
findmnt:
  SOURCE=/dev/mapper/vg0-root
  TARGET=/
  FSTYPE=ext4

lsblk:
  sda          disk
  └─sda3       part, FSTYPE=LVM2_member
    └─vg0-root lvm, FSTYPE=ext4, MOUNTPOINTS=/
```

Có thể ghi: “Filesystem gốc ext4 đang ở logical volume vg0-root; sơ đồ hiện tại cho thấy volume này phụ thuộc sda3 trên sda.” Tiếp tục đối chiếu model/serial của sda để định danh nguồn thiết bị.

Nếu logical volume trải trên nhiều physical volume, có thể có thêm nhiều nhánh. Không dùng sơ đồ ví dụ để loại bỏ các nhánh thật đang thấy.

### 10.4. Không phải nguồn mount nào cũng có ổ cục bộ để truy ngược

NFS, CIFS hoặc overlay không nhất thiết dẫn tới một ổ vật lý có thể liệt kê đầy đủ từ môi trường hiện tại. tmpfs là filesystem dựa trên bộ nhớ theo cơ chế của nó, không phải một partition bị thiếu trong lsblk.

Ghi đúng nguồn và phạm vi: “nguồn mạng”, “overlay của container” hoặc “chưa có ánh xạ host”. Không suy ra host không có đĩa chỉ vì filesystem gốc của container là overlay.

### 10.5. Đối tượng không mount vẫn có thể đang được sử dụng

Xem swap hiện hoạt bằng lệnh chỉ hiển thị:

```bash
swapon --show
```

Đầu ra có thể là partition, volume hoặc swapfile. Đây là truy vấn --show, không phải lệnh bật swap. Không chạy swapon với tên thiết bị trong bài này.

Ngoài swap, một node có thể là lớp nền cho LVM/RAID/mã hóa, thành phần của một storage pool hoặc được ứng dụng dùng trực tiếp. Vì vậy, MOUNTPOINTS trống là dữ kiện cần đọc theo cấu trúc, không phải sự cho phép xóa.

## 11. Xem bảng phân vùng ở chế độ liệt kê

Nếu nhiệm vụ cần phân biệt cả thiết bị với các partition trong bảng, sau khi đã xác nhận đúng node đích có thể đọc:

```bash
disk='/dev/sdb'
sudo fdisk --list "$disk"
```

Ví dụ chỉ áp dụng cho sdb thật đã đối chiếu; với NVMe, đích bảng phân vùng thường là namespace block device như /dev/nvme0n1, không phải controller /dev/nvme0.

Chỉ dùng chế độ --list trong bài. Không mở phiên chỉnh sửa tương tác, không ghi thay đổi và không yêu cầu kernel đọc lại bảng bằng công cụ khác.

Đối chiếu:

- Dung lượng và model của thiết bị.
- Kiểu disklabel/bảng phân vùng được báo.
- Từng partition, sector bắt đầu/kết thúc và kích thước theo đơn vị công cụ.
- Loại phân vùng và UUID/nhãn của đúng lớp khi cần.

Partition type cho biết mục đích được bảng mô tả, không tự xác nhận nội dung filesystem bên trong. Một bảng chưa được nhận diện cũng chưa chứng minh không có dữ liệu, vì cả thiết bị có thể dùng trực tiếp hoặc dùng cơ chế khác.

Không tự sửa cảnh báo GPT, vùng chưa khớp hoặc chữ ký bất thường trong lúc chỉ đang khảo sát. Ghi nguyên thông báo để có nhiệm vụ xử lý riêng.

## 12. Bổ sung quan hệ NVMe bằng công cụ chuyên dụng

Nếu nvme-cli đã có:

```bash
sudo nvme list -v
```

Dạng verbose giúp nhìn riêng subsystem, controller và namespace cùng quan hệ, tùy phiên bản. Với namespace thật đã xác nhận, có thể hỏi:

```bash
sudo nvme list-subsys /dev/nvme0n1
```

Thay đường dẫn minh họa bằng đối tượng đúng. Không tạo/xóa namespace hoặc đổi cấu hình multipath trong bài. Cách liệt kê được mô tả tại [nvme list](https://manpages.debian.org/bookworm/nvme-cli/nvme-list.1.en.html) và [nvme list-subsys](https://manpages.debian.org/bookworm/nvme-cli/nvme-list-subsys.1.en.html).

Nếu công cụ không có, vẫn hoàn thành phần họ tên và cây block device, đồng thời ghi ánh xạ nâng cao chưa kiểm chứng. Không lấy việc thiếu công cụ làm lý do đoán controller từ một phần tên.

Thông tin dạng kết nối cũng phải được phân biệt với hình dáng ổ. Ví dụ một module M.2 có thể dùng SATA hoặc NVMe; xem [giải thích M.2/SATA/NVMe của Kingston](https://www.kingston.com/en/support/technical/products/snvs). Đây là lý do cần giữ cột giao thức/đường truyền và thông tin hệ thống bên cạnh tên sản phẩm.

## 13. Quy trình thực hành: lập bản đồ lưu trữ chỉ đọc

### 13.1. Bối cảnh

Bạn được giao xác định nguồn lưu trữ đang phục vụ Ubuntu và một thư mục dữ liệu. Nhiệm vụ là chỉ ra đúng các đối tượng theo lớp, chưa thay đổi dung lượng hoặc nội dung.

Chọn một thư mục có thật mà bạn được phép khảo sát, chẳng hạn /home hoặc một đường dẫn dữ liệu do môi trường cung cấp. Không tạo mount mới để mô phỏng ví dụ. Nếu đang trong VM/container, giữ nguyên phạm vi đó trong kết luận.

### 13.2. Bước 1 — Ghi thời điểm và môi trường

Ghi thời điểm, kernel và môi trường triển khai. Nếu có systemd-detect-virt, dùng nó làm một nguồn bổ sung; không mặc định máy vật lý chỉ vì công cụ không phát hiện một loại ảo hóa.

Xác định dữ liệu bạn đang thấy thuộc host, máy khách hay container. Nếu nhiệm vụ cần host nhưng bạn chỉ có quyền trong máy khách, hoàn thành bản đồ máy khách và ghi phần còn thiếu.

### 13.3. Bước 2 — Đọc ba lượt lsblk

Dùng các lượt ở mục 6:

1. Cây quan hệ với TYPE, MAJ:MIN và PKNAME.
2. Danh tính với model, serial/WWN và transport.
3. Chữ ký nội dung với FSTYPE, UUID/PARTUUID và mount.

Làm riêng các lượt giúp đọc đúng câu hỏi và giữ bảng không quá rộng. Không lấy số dòng làm số ổ vật lý, không cộng kích thước các lớp chồng nhau.

Đánh dấu các đối tượng chưa nhận diện: model rỗng, serial trùng, kiểu volume hoặc quan hệ nhiều cha. Một trường chưa biết cần kiểm tra thêm, không phải giá trị có thể tự điền bằng tên node.

### 13.4. Bước 3 — Chọn filesystem đang dùng

Hỏi findmnt cho / và thư mục được giao. Ghi SOURCE, TARGET và FSTYPE.

Nếu thư mục không có mount riêng, ghi nó nằm trong filesystem nào. Nếu SOURCE không phải block device cục bộ, báo đúng loại nguồn và chưa cố ánh xạ tới một ổ không có trong phạm vi.

Với SOURCE là block device, xác nhận node bằng lsblk và truy ngược các phụ thuộc. Giữ mọi nhánh liên quan thay vì chỉ chọn dòng đầu.

### 13.5. Bước 4 — Đối chiếu một định danh bền vững

Chọn một UUID/PARTUUID hoặc liên kết by-id thật có liên quan. Giải symlink và đối chiếu lại TYPE, major:minor và các metadata.

Nếu phải đọc trực tiếp chữ ký, dùng blkid -p với đúng node và quyền phù hợp. Không hỏi mọi ổ trên hệ thống chỉ vì muốn xác minh một partition.

Khi có trùng định danh, giữ danh sách các đối tượng trùng và dừng ở kết luận nhận diện mơ hồ. Không sửa metadata trong bài.

### 13.6. Bước 5 — Ghi bản đồ theo lớp

Mẫu:

```text
Thời điểm:
Môi trường và phạm vi:
Công cụ/giới hạn quyền:

Đường dẫn được khảo sát:
Filesystem chứa đường dẫn:
  SOURCE:
  TARGET:
  FSTYPE:
  UUID của đúng lớp, nếu có:

Volume/lớp trung gian:
  Node:
  TYPE:
  Quan hệ với lớp dưới:

Phân vùng, nếu có:
  Node:
  Thiết bị cha:
  PARTUUID/PARTLABEL nếu có:

Thiết bị nền nhìn thấy:
  Node hiện tại:
  TYPE, SIZE:
  Model, serial/WWN nội bộ:
  Transport:
  Liên kết bền vững và đích:
  Là ổ vật lý đã xác minh hay đối tượng máy khách/LUN:

Điều đã xác nhận:
Điều chưa xác định:
Bước đối chiếu tiếp theo:
```

Không ép mọi hệ thống vào một chuỗi có partition: nếu filesystem trực tiếp trên thiết bị, ghi rõ không có lớp partition trong sơ đồ đã xác nhận. Nếu có nhiều nhánh, liệt kê chúng cùng vai trò.

## 14. Luyện đọc hai sơ đồ độc lập

Hai sơ đồ sau thuộc hai môi trường khác nhau, không được cộng thành cấu hình của một máy.

### Sơ đồ A — Máy có SATA và NVMe cục bộ

Dữ liệu giả định đã đối chiếu với hồ sơ triển khai:

```text
NAME             TYPE  SIZE    FSTYPE       MOUNTPOINTS
sda              disk  465.8G
├─sda1           part  512M    vfat         /boot/efi
└─sda2           part  465.3G  ext4         /
nvme0n1          disk  931.5G
└─nvme0n1p1      part  931G    LVM2_member
  └─vgdata-data  lvm   900G    xfs          /srv/data
loop0            loop  63M     squashfs     /snap/example/1
```

Những kết luận có cơ sở:

- Filesystem gốc ext4 nằm trên partition sda2 trong thiết bị sda.
- /boot/efi là mount riêng của sda1 ở mẫu này.
- Namespace NVMe nvme0n1 có partition p1 làm thành phần LVM.
- Logical volume vgdata-data chứa XFS đang mount tại /srv/data.
- loop0 là đối tượng ánh xạ chứa squashfs, không tính thêm như một ổ vật lý.

Điều cần tránh:

- Không gán TYPE=lvm cho nvme0n1p1 chỉ vì nó chứa LVM2_member; TYPE của dòng đó vẫn là part.
- Không coi LVM2_member là filesystem XFS đang mount.
- Không cộng 931.5G + 931G + 900G để tính dung lượng lưu trữ.
- Không kết luận phần chênh của LVM là một partition trống có thể xóa/tạo tùy ý.
- Không coi kích thước root hoặc số thứ tự tên là danh tính đủ của ổ.

Muốn báo cáo đúng chiếc SATA/NVMe, cần thêm model, serial/WWN và liên kết đã đối chiếu. Sơ đồ này không tự cung cấp những dữ kiện đó.

### Sơ đồ B — Máy khách ảo

```text
NAME       TYPE SIZE FSTYPE MOUNTPOINTS
vda        disk 80G
├─vda1     part  1G vfat    /boot/efi
└─vda2     part 79G ext4    /
vdb        disk 200G
└─vdb1     part 200G xfs    /srv/data
```

Có thể ghi máy khách thấy hai virtual disk theo lớp VirtIO block, với root trên vda2 và dữ liệu trên vdb1. Chưa biết hai virtual disk nằm trên một hay nhiều ổ host, dùng SATA/NVMe, storage pool nào hoặc có cùng failure domain hay không.

Một serial ảo hoặc tên volume của nền tảng có thể giúp truy mapping, nhưng cần nguồn quản trị host. Không dùng sơ đồ máy khách làm chứng nhận về số ổ vật lý hoặc mức dự phòng dữ liệu.

## 15. Các dấu hiệu cần dừng suy đoán và đối chiếu thêm

| Quan sát | Kết luận nên ghi | Bước đọc tiếp phù hợp |
|---|---|---|
| Hai ổ cùng dung lượng/model | Chưa đủ phân biệt chỉ bằng model/SIZE. | Serial/WWN, symlink và mapping vật lý/nền tảng. |
| Node thay từ sdb sang sdc | Tên runtime đã khác, chưa chứng minh dữ liệu chuyển ổ. | Đối chiếu serial và định danh nội dung. |
| FSTYPE trống | Chưa nhận diện nội dung ở lớp đang xem. | Kiểm tra quyền/metadata có mục tiêu và các lớp liên quan. |
| Không có mountpoint | Chưa xác định mọi cách sử dụng. | Swap, holder/dependency và dữ liệu triển khai. |
| Có nhiều UUID giống nhau | Nhận diện theo UUID đang mơ hồ. | Liệt kê các đối tượng và lịch sử clone. |
| Có PARTUUID nhưng UUID trống | Có metadata phân vùng, chưa có/đọc được định danh nội dung. | Hỏi đúng lớp bằng công cụ phù hợp, chưa format. |
| Có filesystem nhưng không thấy partition | Filesystem có thể dùng trực tiếp cả thiết bị hoặc đang nhìn lớp volume. | TYPE, bảng phân vùng và quan hệ thực tế. |
| ROTA=0 và TRAN trống | Chưa đủ kết luận SSD NVMe vật lý. | Thông tin driver/thiết bị và môi trường. |
| /dev/dm-0 có cùng MAJ:MIN với một tên mapper | Có thể là hai tên của cùng đối tượng hiện tại. | Giải symlink và đọc TYPE/quan hệ. |
| NVMe có nhiều controller/path | Có cấu trúc cần ánh xạ thêm. | nvme list/list-subsys và thông tin subsystem. |
| Root là overlay hoặc mạng | Phạm vi hiện tại chưa là một block device cục bộ đơn giản. | Nguồn triển khai, host hoặc hệ thống lưu trữ. |

Một định danh đúng còn cần bối cảnh sử dụng. Đừng chọn đích cho thao tác khác từ một ảnh chụp cũ, kể cả khi UUID hoặc serial trong ghi chú trông hợp lệ.

## 16. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Đọc họ tên**

Phân loại các đường dẫn sau: /dev/sdc, /dev/sdc12, /dev/nvme2, /dev/nvme2n1, /dev/nvme2n1p3 và /dev/vda2. Với tên NVMe, nêu giới hạn khi dùng phần số để ánh xạ ổ vật lý.

**Bài 2 — Cùng chữ s**

Một ổ SATA, một USB HDD và một virtual SCSI disk đều xuất hiện dưới dạng sd. Có thể phân biệt giao thức và môi trường chỉ bằng tiền tố này không? Nêu ít nhất ba nguồn bổ sung.

**Bài 3 — Hai lớp định danh**

Một partition được tạo lại filesystem nhưng giữ nguyên bản ghi phân vùng. UUID filesystem có thể thay đổi trong khi PARTUUID không đổi không? Nếu clone cả metadata, các định danh có thể trùng không?

**Bài 4 — Không mount không có nghĩa trống**

lsblk báo TYPE=part, FSTYPE=LVM2_member và MOUNTPOINTS trống. Một người muốn format vì “chưa dùng”. Thiếu bước suy luận nào?

**Bài 5 — Từ đường dẫn tới ổ**

findmnt --target /home trả SOURCE=/dev/sda2, TARGET=/. Có thể nói /home đang mount riêng trên sda2 không? Lệnh nào giúp kiểm tra đúng mountpoint?

**Bài 6 — Đếm dung lượng**

Cây có disk 1T, một part 1T và logical volume 900G nằm trên part đó. Có được cộng ba số làm tổng dung lượng phần cứng không? Vì sao?

**Bài 7 — Hai tên mapper**

/dev/mapper/vg0-root và /dev/dm-0 cùng dẫn tới một major:minor ở lần quan sát. Có thể đếm thành hai ổ độc lập không? Cặp số đó có phải định danh phần cứng bền vững không?

**Bài 8 — Namespace và partition**

Một máy có /dev/nvme0n1 và /dev/nvme0n2, mỗi cái có hậu tố p1. Có thể khẳng định có hai SSD vật lý không? Namespace khác partition ở lớp nào?

**Bài 9 — Máy ảo và ROTA**

Một virtual disk vda báo ROTA=0, SIZE=200G và MODEL là tên chung. Có thể kết luận máy host dùng SSD NVMe 200 GB cho riêng VM này không?

**Bài 10 — Symlink thay đích tên**

Hôm trước by-id của một ổ trỏ tới sdb, hôm nay trỏ tới sdc. Serial và UUID của lớp nội dung được đối chiếu vẫn khớp. Báo cáo nên ưu tiên điều gì thay vì sửa mọi ghi chú theo giả định ổ đã bị thay?

### Gợi ý đáp án

**Bài 1:** sdc là thiết bị đĩa theo lớp sd; sdc12 là partition số 12 của sdc. nvme2 là node controller theo họ NVMe; nvme2n1 là namespace block device, p3 là partition của namespace đó trong cấu hình tên thông thường. vda2 là partition của virtual disk vda theo cách đặt tên VirtIO block. Các số không là mã khe vật lý và với multipath không được dùng riêng để suy quan hệ controller; cần truy vấn topology.

**Bài 2:** Không. Đối chiếu cột TRAN, model/serial/WWN, property udev/sysfs, driver và thông tin môi trường. Tên sd thể hiện lớp kernel, chưa chỉ ra chính xác công nghệ media hoặc host/guest.

**Bài 3:** Có. PARTUUID thuộc metadata partition, UUID filesystem thuộc nội dung được tạo lại. Clone có thể sao chép cả hai làm chúng trùng; tính duy nhất không được mặc định trong tình huống đó.

**Bài 4:** LVM2_member là lớp thành phần của LVM, có thể chứa dữ liệu cho volume đang dùng. MOUNTPOINTS ở chính partition trống không phản ánh mọi phụ thuộc. Cần truy các lớp volume và phạm vi sử dụng; chưa có cơ sở format.

**Bài 5:** Không. Kết quả nói filesystem gốc hiện chứa /home. Dùng findmnt --mountpoint /home để hỏi mountpoint chính xác. Không có kết quả ở truy vấn đó có thể nghĩa không có mount riêng trong namespace đang quan sát.

**Bài 6:** Không. Chúng là dung lượng của các lớp chồng nhau, không phải ba thiết bị vật lý độc lập. Tổng tài nguyên phải theo mapping và phạm vi cần tính, tránh đếm lại cùng dữ liệu qua partition/volume.

**Bài 7:** Không. Hai đường dẫn có thể là hai cách gọi cùng đối tượng device mapper hiện tại. Major:minor giúp đối chiếu runtime nhưng không thay serial/WWN hoặc metadata định danh qua mọi lần boot.

**Bài 8:** Không. Hai namespace có thể cùng subsystem/thiết bị hoặc cấu hình khác; cần truy mapping. Namespace là không gian block mà NVMe cung cấp, còn p1 là phân vùng do bảng phân vùng trong namespace mô tả.

**Bài 9:** Không. ROTA mô tả thuộc tính block device được cung cấp, còn SIZE là dung lượng máy khách thấy. Chưa biết media, dung lượng vật lý, cách cấp phát hay mức chia sẻ phía host.

**Bài 10:** Ghi tên node hiện tại và liên kết by-id đã giải, cùng bằng chứng serial/UUID và phạm vi. Việc đổi chữ đánh số có thể là đổi thứ tự runtime; nó chưa chứng minh thay ổ. Vẫn xác nhận các định danh không trùng và không dùng dữ liệu cũ như phép đo hiện tại.

## 17. Tiêu chí hoàn thành

Bạn hoàn thành bài khi bản khảo sát thể hiện được:

- Tên node và TYPE của đúng đối tượng, không nhầm cả thiết bị với partition.
- Quan hệ controller/namespace/partition NVMe ở mức đã xác minh.
- Các lớp volume, mã hóa hoặc RAID có liên quan thay vì gọi mọi node là ổ vật lý.
- Model, serial/WWN và transport có nguồn, hoặc ghi rõ dữ kiện thiếu.
- UUID, PARTUUID và nhãn được gắn với đúng lớp.
- Một liên kết bền vững đã được giải và đối chiếu lại đích.
- Một đường dẫn đang dùng đã được truy về nguồn mount và các lớp block nhìn thấy, hoặc giải thích vì sao không áp dụng.
- Phân biệt dung lượng theo lớp và tránh cộng chồng.
- Không coi FSTYPE/MOUNTPOINTS trống là bằng chứng thiết bị được phép ghi đè.
- Ghi thời điểm, môi trường và điều chưa xác định mà không thay đổi lưu trữ.
