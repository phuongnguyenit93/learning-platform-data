# Tạo PV, VG, LV và gắn hệ thống tệp

## 1. Mục tiêu và phạm vi

LVM cho phép tổ chức thiết bị lưu trữ thành một vùng dung lượng có thể cấp phát cho các logical volume. Sau khi tạo một LV, hệ thống vẫn cần filesystem và điểm gắn trước khi ứng dụng sử dụng nó như thư mục chứa tệp.

Chuỗi chính của bài:

~~~text
Thiết bị khối mới
  → Physical Volume (PV)
    → Volume Group (VG)
      → Logical Volume (LV)
        → filesystem
          → mount vào cây thư mục Linux
~~~

Sau bài này, bạn có thể:

- Giải thích PV, VG, LV, physical extent và logical extent.
- Phân biệt dung lượng chưa cấp cho LV với dung lượng trống bên trong filesystem.
- Tạo một PV, VG và LV tuyến tính trên môi trường thử có phạm vi rõ ràng.
- Tạo ext4 đúng trên LV mới, mount và xác nhận dữ liệu nằm đúng lớp.
- Soạn dòng fstab dùng UUID của filesystem khi triển khai trên thiết bị bền vững.
- Thu hồi lab từ trên xuống mà không tác động các volume có sẵn.

Môi trường là Ubuntu dùng LVM2. Bài thuộc chương LVM và RAID nhưng chỉ tạo một LV kiểu linear trên một PV. Cấu hình này **không có dự phòng RAID**, không mã hóa và không thay thế sao lưu.

Lab sử dụng một tệp image mới được tạo riêng trong VM, đưa ra thành loop device. Các lệnh tạo PV và filesystem chỉ được dùng trên đối tượng mới của lab đã được xác minh. Không thay loop device bằng một đĩa nhìn có vẻ trống; không thực hiện trên root, boot, swap, PV cũ hoặc dữ liệu thật.

Nếu chưa có VM có quyền quản trị và công cụ phù hợp, hãy làm phần thiết kế trên giấy. Không cần tạo một cấu hình lưu trữ trên máy đang phục vụ công việc để hoàn thành mục tiêu lý thuyết.

## 2. Ba lớp đối tượng của LVM

### 2.1. Physical Volume — vùng lưu trữ tham gia LVM

PV là một thiết bị khối được khởi tạo để LVM nhận diện và sử dụng. Nó có thể nằm trên cả thiết bị hoặc trên một phân vùng, tùy thiết kế.

~~~text
Thiết bị khối
  ├─ nhãn/metadata LVM
  └─ vùng physical extents để cấp phát
~~~

Lệnh `pvcreate` ghi nhãn LVM và khởi tạo vùng metadata. Nó không chỉ “đăng ký tên” trong một tệp cấu hình; nó ghi lên thiết bị được chỉ định. Tài liệu [pvcreate(8)](https://man7.org/linux/man-pages/man8/pvcreate.8.html) mô tả rõ thao tác khởi tạo này.

Vì vậy:

- Có một thiết bị chưa mount không có nghĩa nó chưa chứa dữ liệu.
- Cột MOUNTPOINTS trống không chứng minh được phép chạy pvcreate.
- Một partition có thể là thành viên RAID, LUKS hoặc PV dù không có filesystem đang mount trực tiếp.
- PV không phải filesystem để mount như ext4.

Trong lab, PV nằm trên toàn bộ loop device mới, không có bước tạo partition. Trong triển khai thật, lựa chọn whole-disk hay partition phải theo chuẩn quản trị và topology của hệ thống.

### 2.2. Volume Group — tập dung lượng để cấp phát

VG tập hợp một hoặc nhiều PV thành một phạm vi quản lý. Nó có tên, UUID, kích thước extent và metadata mô tả các LV cùng ánh xạ.

~~~text
PV_A ─┐
      ├─ VG dữ liệu ── phần đã cấp cho các LV
PV_B ─┘            └─ phần extent còn tự do
~~~

VG không tự là một filesystem, không tạo thư mục và không làm các PV trở thành RAID. Một VG có hai PV chỉ cho biết hai PV cùng thuộc vùng quản lý; chưa cho biết dữ liệu có được sao chép dự phòng hay không.

`vgcreate` tạo VG trên các thiết bị/PV được nêu. Công cụ có thể tự khởi tạo PV trên thiết bị chưa khởi tạo trong những trường hợp hỗ trợ; bài vẫn thực hiện pvcreate riêng để thấy rõ ranh giới từng lớp. Xem [vgcreate(8)](https://man7.org/linux/man-pages/man8/vgcreate.8.html).

### 2.3. Logical Volume — thiết bị khối được cấp từ VG

LV là thiết bị khối logic được cấp phát từ VG. Với LV thường kiểu linear của bài, một lượng extent trong VG được ánh xạ thành không gian địa chỉ của LV.

~~~text
VG có dung lượng tự do
  → cấp một phần cho LV data
  → /dev/TEN_VG/data
  → có thể tạo filesystem trên thiết bị LV
~~~

Một LV mới chưa mặc nhiên có ext4. Lệnh lvcreate không đồng nghĩa mkfs và mount. Ba bước tạo LV, tạo filesystem và mount trả lời ba câu hỏi khác nhau:

| Bước | Đối tượng được tạo/cấu hình | Kết quả |
|---|---|---|
| lvcreate | Thiết bị khối logic | Có LV với kích thước và kiểu segment |
| mkfs.ext4 | Cấu trúc ext4 trên LV mới | Có filesystem để chứa tệp |
| mount | Liên kết filesystem vào cây thư mục | Có đường dẫn cho ứng dụng truy cập |

Nếu LV đã có dữ liệu/filesystem, không chạy mkfs để “mount lại”. Đó là thao tác tạo cấu trúc mới và có thể phá dữ liệu.

### 2.4. LVM quản lý block, filesystem quản lý tệp

LVM không biết một tệp cụ thể có tên gì hoặc thuộc ứng dụng nào. Filesystem quản lý tên, inode, thư mục và phân bổ dữ liệu trong thiết bị mà nó nhận được.

Hai lớp dung lượng trống:

~~~text
VFree của VG:
  extent chưa cấp cho bất kỳ LV nào

Avail của filesystem:
  tài nguyên còn dùng được bên trong LV đã cấp
~~~

Ví dụ một VG có 100 GiB chưa cấp, nhưng một LV 20 GiB chứa filesystem đã đầy. 100 GiB tự do của VG chưa tự xuất hiện trong filesystem 20 GiB. Cần một quy trình mở rộng LV và filesystem phù hợp; đó là công việc khác với tạo cấu trúc ban đầu.

Ngược lại, xóa tệp trong filesystem thường trả block cho chính filesystem, không tự thu nhỏ một LV thường để tăng VFree. Các cơ chế thin/discard có ngữ nghĩa khác, không được dùng trong lab này.

## 3. Extent và tính dung lượng

### 3.1. PE và LE

Physical extent (PE) là đơn vị cấp phát ở phía PV/VG. Logical extent (LE) là đơn vị tương ứng trong không gian của LV.

Ở LV linear đơn giản:

~~~text
LE 0 của LV → một PE đã cấp trong VG
LE 1 của LV → một PE đã cấp trong VG
...
~~~

Kích thước LV được cấp theo bội của extent. Khi yêu cầu một kích thước không chia hết, công cụ có thể phải làm tròn theo quy tắc cấp phát. Đọc kích thước thực thay vì chỉ nhớ số đã gõ.

Lab đặt extent size 4 MiB tường minh để dễ tính. Đây là lựa chọn học tập, không phải lời khuyên mọi VG cần dùng cùng kích thước.

### 3.2. Metadata và alignment làm PV nhỏ hơn thiết bị danh nghĩa

Một image 256 MiB không có nghĩa VG dùng được đủ 256 MiB làm extents. Nhãn, vùng metadata và alignment chiếm chỗ; phần còn lại còn phải chia thành các extent nguyên.

Mô hình giả định:

~~~text
Thiết bị:                         256 MiB
Vùng trước PE đầu tiên:             1 MiB
Phần còn lại trước làm tròn:       255 MiB
Extent size:                        4 MiB
Số extent có thể cấp: floor(255/4) = 63
Dung lượng extent:                  252 MiB
~~~

Đây là mô hình có giả định PE bắt đầu ở 1 MiB. Thiết lập và topology thực tế có thể khác; xem báo cáo `pvs`/`vgs` để lấy số thật.

Nếu tạo LV 128 MiB trên VG theo mô hình đó:

~~~text
LE của LV: 128 / 4 = 32
Extent tự do còn: 63 - 32 = 31
Dung lượng tự do: 31 × 4 = 124 MiB
~~~

Filesystem ext4 trên LV 128 MiB lại có metadata và chính sách riêng, nên `df` không nhất thiết báo 128 MiB khả dụng cho user.

### 3.3. -L và -l khác nhau

| Tùy chọn lvcreate | Ý nghĩa |
|---|---|
| `-L 128M` | Yêu cầu kích thước theo đơn vị dung lượng |
| `-l 32` | Yêu cầu số extent |
| `-l 100%FREE` | Dùng phần extent tự do theo ngữ nghĩa tùy chọn |

Lab dùng `-L 128M`, giữ lại một phần VFree để quan sát. Không dùng 100%FREE như mẫu mặc định: phần tự do có thể cần cho LV khác, mở rộng hoặc chức năng sau này.

Các kiểu LV khác nhau có nhu cầu metadata và cấp phát khác nhau. LV thin, snapshot, RAID hoặc cache không được suy ra bằng bài tính tuyến tính một PV. Cú pháp và các loại LV được mô tả trong [lvcreate(8)](https://man7.org/linux/man-pages/man8/lvcreate.8.html).

### 3.4. GiB, GB và số được hiển thị

Trong bài, MiB và GiB là bội 1024. Đơn vị hiển thị của công cụ có thể được chọn rõ bằng `--units m` hoặc `--units b`. Luôn đọc header và làm tròn.

Không lấy con số dung lượng ổ đĩa từ quảng cáo rồi trừ trực tiếp với `df -h` mà bỏ qua đơn vị và các lớp metadata. Không coi chênh lệch nhỏ giữa thiết bị, PV, VG, LV và filesystem là dữ liệu bị mất trước khi giải thích từng lớp.

## 4. Đọc trạng thái theo đúng lớp

### 4.1. Bộ ba pvs, vgs, lvs

| Lệnh | Câu hỏi chính |
|---|---|
| `pvs` | Thiết bị nào là PV, thuộc VG nào, còn bao nhiêu dung lượng chưa cấp? |
| `vgs` | VG có bao nhiêu PV/LV, tổng và phần tự do là bao nhiêu? |
| `lvs` | LV nào tồn tại, kích thước, kiểu segment và nằm trên thiết bị nào? |
| `lsblk` | Cây thiết bị khối, filesystem và mountpoint hiện có? |
| `blkid` | Chữ ký/UUID của đối tượng được đọc? |
| `findmnt` | Filesystem nào đang mount tại điểm cần kiểm tra? |
| `df` | Filesystem được gắn còn bao nhiêu tài nguyên khả dụng? |

Các lệnh dạng số nhiều là báo cáo, không tạo đối tượng. Tài liệu [pvs](https://man7.org/linux/man-pages/man8/pvs.8.html), [vgs](https://man7.org/linux/man-pages/man8/vgs.8.html) và [lvs](https://man7.org/linux/man-pages/man8/lvs.8.html) mô tả các tập cột tương ứng.

Dùng cột tường minh giúp không phụ thuộc cách hiển thị mặc định và giảm nhầm đối tượng khi nhiều VG tồn tại.

### 4.2. UUID ở các lớp không hoán đổi

Trong cấu trúc của bài, có ít nhất:

~~~text
PV UUID        → nhận diện PV của LVM
VG UUID        → nhận diện volume group
LV UUID        → nhận diện logical volume
Filesystem UUID→ nhận diện ext4 bên trong LV
~~~

Dòng fstab loại ext4 cần nguồn filesystem hoặc thiết bị LV đúng, không lấy PV UUID hoặc VG UUID đưa vào `UUID=`.

Tên VG/LV có ý nghĩa quản trị, nhưng không thay thế việc đối chiếu quan hệ thiết bị. Một bản sao image hoặc đĩa có thể mang định danh trùng nếu được nhân bản; gắn nhiều bản cùng lúc cần quy trình riêng.

### 4.3. Đường dẫn LV và device-mapper

Đường dẫn dễ đọc trong lab:

~~~text
/dev/TEN_VG/data
~~~

Nó thường tương ứng với một thiết bị trong `/dev/mapper` và một thiết bị `dm-N` trong kernel. Các tên là các góc nhìn của cùng lớp thiết bị, không phải ba bản sao nội dung.

Tên có dấu gạch ngang có thể được escape trong tên device-mapper. Bài chọn tên VG/LV đơn giản để giảm việc phải tự dựng tên mapper. Khi gặp tên phức tạp, dùng `lvs -o lv_path` và đối chiếu `lsblk`; đừng ghép chuỗi theo phỏng đoán.

### 4.4. Active không đồng nghĩa mounted

LV active có mapping thiết bị sẵn sàng. Filesystem trên đó có thể chưa mount. Unmount không tự xóa LV, và deactivation không phải xóa dữ liệu.

Trạng thái cần tách:

~~~text
LV tồn tại trong metadata
  → LV active, thiết bị truy cập được
    → filesystem có chữ ký hợp lệ
      → filesystem mounted
        → ứng dụng có quyền và đọc/ghi được
~~~

Không nhảy thẳng từ `lvs` thấy tên sang kết luận ứng dụng đã dùng đúng volume.

## 5. Trước khi tạo: xác định đối tượng nào được phép ghi

### 5.1. Các lệnh tạo ghi metadata thật

| Lệnh | Nơi bị ghi | Điều phải xác minh |
|---|---|---|
| `pvcreate` | Thiết bị được chọn làm PV | Thiết bị mới, đúng phạm vi, không chứa dữ liệu cần giữ |
| `vgcreate` | Metadata trên các PV của VG | PV đúng và tên VG chưa trùng |
| `lvcreate` | Metadata VG và mapping LV | Dung lượng/kiểu LV đúng, tên LV chưa trùng |
| `mkfs.ext4` | Thiết bị được định dạng | Chính xác LV mới, chưa có dữ liệu/filesystem cần giữ |
| `mount` | Trạng thái mount và có thể tác động filesystem | Đúng nguồn, đúng điểm gắn rỗng |

Không thêm `--force`, `-ff` hoặc chấp nhận xóa signature lạ để làm một lệnh đi qua. Một cảnh báo bất ngờ là lý do dừng và đọc lại quan hệ thiết bị.

Bài không dùng lệnh tự chọn “đĩa trống đầu tiên”. Mỗi biến thiết bị phải được gắn với bằng chứng cụ thể và được đối chiếu trước bước ghi tiếp theo.

### 5.2. Vì sao lab dùng image và loop device?

Loop device cho phép truy cập một tệp thường như thiết bị khối:

~~~text
Filesystem của VM chứa tệp image mới
  → loop device của riêng image đó
    → PV → VG → LV → ext4
~~~

Ưu điểm học tập là có thể tạo một vùng thử mới mà không chọn `/dev/sdX` hay `/dev/nvme...`. Tuy nhiên, đây vẫn là thao tác có quyền quản trị và có tài nguyên thật:

- Image dùng dung lượng của filesystem chứa nó.
- LVM tạo mapping device-mapper và metadata quản trị trên máy.
- Một loop device khác có thể thuộc Snap hoặc công việc khác.
- Chọn sai biến vẫn có thể gây hại; chữ “loop” không làm mọi thiết bị cùng loại được phép xóa.

Lab cần VM riêng, không có tác vụ đồng thời quản lý image/loop của bài. Không dùng image nằm trên share mạng, vùng container khó xác định hoặc chính LV sắp xóa.

### 5.3. Tệp image không phải bản sao của đĩa có sẵn

Image của bài được tạo mới bằng các byte 0, chỉ có kích thước 256 MiB. Không lấy một ảnh đĩa backup, ISO, VM disk hoặc tệp có nội dung rồi đưa vào loop để thực hành ghi.

Tệp backing có vòng đời rõ:

~~~text
Chưa tồn tại
  → tạo trong thư mục lab mới
  → gắn đúng một loop
  → chứa PV/LV/filesystem của lab
  → unmount, xóa LVM của lab, tháo loop
  → chỉ sau đó mới xóa tệp backing
~~~

Không xóa/truncate backing file khi loop/LV còn dùng. Điều đó không phải unmount hay thu hồi LVM đúng cách.

### 5.4. Phạm vi thiết bị với --devices

LVM hiện đại hỗ trợ `--devices` để giới hạn thiết bị nhìn thấy bởi một lệnh. Lab chỉ có một PV nên mỗi lệnh thao tác LVM sẽ nêu đúng loop device đó:

~~~text
--devices "$loop_dev"
~~~

Cách này giúp tránh việc lệnh dựa vào toàn bộ tập thiết bị hệ thống. Nó không biến tên VG/LV sai thành đúng và không thay thế kiểm tra biến.

Theo [lvmdevices(8)](https://man7.org/linux/man-pages/man8/lvmdevices.8.html), `--devices` giới hạn thiết bị cho lệnh và ghi đè cách chọn qua devices file. Bài dùng nó nhất quán để không cần thêm loop thử vào `system.devices`.

Nếu phiên bản LVM không hỗ trợ tùy chọn hoặc chính sách thiết bị của VM từ chối loop, dừng nhánh thực hành và dùng VM được chuẩn bị phù hợp. Không sửa global filter, tắt bảo vệ, bỏ locking hoặc thay tập thiết bị của LVM hệ thống chỉ để tiếp tục bài.

Đây không phải cách vô hiệu hóa mọi hoạt động nền của LVM. VM thử và tên VG riêng vẫn cần thiết.

## 6. Thực hành A — thiết kế và tính trước khi tạo

### 6.1. Bản thiết kế của lab

~~~text
Backing file: một image mới 256 MiB
Thiết bị PV: loop device do losetup cấp, không gõ cố định số loop
VG: tên riêng sinh theo thư mục lab
PE size: 4 MiB
LV: data, linear, 128 MiB
Filesystem: ext4
Mount: thư mục mới dưới /mnt
Dữ liệu thử: một marker văn bản trong thư mục student
Boot: không cấu hình, không reboot
~~~

Vẽ cây từ backing file tới marker. Gạch chân hai vị trí sẽ có metadata khác nhau: metadata LVM trên PV và metadata ext4 trên LV.

Tính số extent cho LV 128 MiB, phần tự do dự kiến theo mô hình PE đầu ở 1 MiB, rồi ghi rằng các con số thật phải lấy từ báo cáo.

### 6.2. Tiêu chí dừng

Trước khi thực hành, viết câu trả lời:

1. Nếu loop trả về không phải thiết bị vừa gắn với image mới, có tiếp tục không?
2. Nếu phát hiện chữ ký cũ trên loop mới, có dùng force không?
3. Nếu tên VG đã tồn tại, có xóa VG ấy để dùng tên không?
4. Nếu LV chưa hiện đường dẫn, có tạo ext4 lên loop thay thế không?
5. Nếu mountpoint đã có dữ liệu, có xóa nó để làm rỗng không?
6. Nếu unmount busy, có xóa LV ngay không?

Cả sáu câu trả lời phải là dừng để xác minh hoặc chọn một môi trường/đối tượng mới đúng phạm vi. Không có bước sửa bằng force hoặc xóa đối tượng ngoài lab.

## 7. Thực hành B — tạo từng lớp trên VM Ubuntu

### 7.1. Điều kiện môi trường

Cần:

- VM Ubuntu riêng có console và quyền sudo, không phải máy cung cấp dịch vụ thật.
- Công cụ LVM2 có hỗ trợ `--devices`, loop device và ext4.
- Filesystem cục bộ chứa image còn ít nhất 512 MiB khả dụng và inode trống phù hợp.
- Không có người hoặc tiến trình khác dùng đối tượng của lab.
- Chạy từng bước trong cùng một Bash shell của user thường; không dán toàn bộ bài thành script chạy mù.

Kiểm tra công cụ:

~~~bash
command -v pvcreate
command -v vgcreate
command -v lvcreate
command -v losetup
command -v mkfs.ext4
sudo lvm version
pvcreate --help
~~~

Nếu thiếu LVM2 trong VM học tập, cài gói `lvm2` từ kho APT của phiên bản Ubuntu đang dùng. Các tiện ích loop/ext4 thường do util-linux/e2fsprogs cung cấp; xác minh gói thực tế trước khi cài.

Không cài lại hoặc gỡ LVM đang quản lý root để sửa một lệnh lab không chạy.

### 7.2. Xem hệ thống trước thay đổi

~~~bash
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
findmnt --mountpoint / -o SOURCE,TARGET,FSTYPE
swapon --show
sudo pvs -o pv_name,pv_uuid,vg_name,pv_size,pv_free
sudo vgs -o vg_name,vg_uuid,pv_count,lv_count,vg_size,vg_free
sudo lvs -o vg_name,lv_name,lv_path,lv_size,segtype,devices
df -B1 -- /var/tmp
df -i -- /var/tmp
~~~

Đây là bước quan sát các đối tượng có sẵn để không nhầm với lab. Không chọn một thiết bị trong danh sách để tái sử dụng.

Ghi lại rằng root/boot/swap và các VG/LV đã có không thuộc quyền thu hồi của bài.

### 7.3. Tạo thư mục và image mới

Tạo một thư mục riêng dưới `/var/tmp`:

~~~bash
lvm_lab_dir=$(sudo mktemp -d /var/tmp/lvm-lab.XXXXXX)
printf '%s\n' "$lvm_lab_dir"
~~~

Chỉ tiếp tục nếu đường dẫn đúng thư mục mới được tạo, không rỗng và không phải một tệp/thư mục có sẵn được tự nhập thay thế.

Gán đường dẫn image và tên VG:

~~~bash
image_path="$lvm_lab_dir/pv.img"
vg_name="vglab_${lvm_lab_dir##*.}"
lv_name='data'
printf 'image=%s\nvg=%s\nlv=%s\n' "$image_path" "$vg_name" "$lv_name"
~~~

Tên VG có hậu tố riêng để giảm xung đột; vẫn cần kiểm tra:

~~~bash
sudo vgs "$vg_name"
sudo test -e "$image_path"
~~~

Kỳ vọng chưa có VG mang tên đó và image chưa tồn tại. Các lệnh kiểm tra có thể trả mã khác 0 do đối tượng chưa có; đó là trạng thái dự kiến ở bước này. Nếu VG/image đã tồn tại, dừng và không ghi đè.

Tạo đúng 256 MiB, không dùng sparse:

~~~bash
sudo dd if=/dev/zero of="$image_path" bs=1M count=256 conv=excl,fsync status=progress
sudo stat -c 'name=%n type=%F size=%s owner=%U:%G mode=%a' -- "$image_path"
~~~

Kỳ vọng size bằng 268.435.456 byte. `conv=excl` giúp từ chối một đường dẫn đầu ra đã tồn tại; không bỏ tùy chọn để chạy lại lên một image đang dùng.

Nếu tạo thất bại hoặc image không đúng kích thước, dừng trước losetup. Không nối tiếp bằng image một phần.

### 7.4. Gắn image vào loop do hệ thống chọn

~~~bash
loop_dev=$(sudo losetup --find --show --nooverlap "$image_path")
printf 'loop=%s\n' "$loop_dev"
sudo losetup --list --output NAME,BACK-FILE,SIZELIMIT,OFFSET "$loop_dev"
sudo blockdev --getsize64 "$loop_dev"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$loop_dev"
~~~

Cần xác nhận:

- Biến chứa đúng một đường dẫn thiết bị loop do lệnh thành công trả về.
- Backing file khớp image trong thư mục lab.
- Không có offset hoặc size limit ngoài dự kiến.
- Kích thước bằng 256 MiB.
- Không có mount hoặc cấu trúc cũ.

`--find` không có nghĩa cứ dùng `/dev/loop0`; số loop được cấp có thể khác. `--nooverlap` giúp tránh tạo mapping độc lập thứ hai cho cùng backing file. Cơ chế và giới hạn của losetup được mô tả trong [losetup(8)](https://man7.org/linux/man-pages/man8/losetup.8.html).

Đọc signature theo chế độ không ghi:

~~~bash
sudo wipefs --no-act "$loop_dev"
sudo pvs --devices "$loop_dev" "$loop_dev"
~~~

Image mới toàn 0 chưa được có chữ ký filesystem/RAID/LUKS/PV hoặc VG cũ. `pvs` có thể báo không tìm thấy PV; đó là dự kiến trước pvcreate. Nếu thấy signature hoặc PV cũ, dừng; không chạy wipefs ở chế độ xóa để làm bài tiếp tục.

### 7.5. Tạo PV trên đúng loop đã xác minh

Đối chiếu lại `loop_dev` với backing file, rồi:

~~~bash
sudo pvcreate --devices "$loop_dev" "$loop_dev"
sudo pvs --devices "$loop_dev" -o pv_name,pv_uuid,vg_name,pv_size,pv_free "$loop_dev"
~~~

Kỳ vọng một PV mới, có PV UUID và chưa thuộc VG. Dung lượng thực có thể nhỏ hơn thiết bị vì metadata/alignment.

Không dùng tham số force hoặc trả lời đồng ý với yêu cầu xóa signature lạ. Lệnh thành công là một mốc: image lúc này đã chứa metadata LVM, không còn là tệp toàn 0.

### 7.6. Tạo VG với extent size rõ ràng

~~~bash
sudo vgcreate --devices "$loop_dev" --physicalextentsize 4M --setautoactivation n "$vg_name" "$loop_dev"
sudo vgs --devices "$loop_dev" -o vg_name,vg_uuid,pv_count,lv_count,vg_size,vg_free,vg_extent_size,vg_extent_count,vg_free_count "$vg_name"
sudo pvs --devices "$loop_dev" -o pv_name,pv_uuid,vg_name,pv_size,pv_free "$loop_dev"
~~~

Lab tắt autoactivation cho VG mới để tránh xem nó như cấu hình boot bền vững. Điều này khác activation chủ động trong bước tạo LV tiếp theo.

Kỳ vọng:

~~~text
PV count: 1
LV count: 0
PE size: 4 MiB
VG free: gần toàn bộ phần dung lượng cấp phát của PV
~~~

Dùng số extent thực để đối chiếu bài tính. Nếu lệnh báo tên đã dùng hoặc thiếu thiết bị, không chọn VG cũ để tiếp tục và không bỏ hạn chế thiết bị.

### 7.7. Tạo LV linear 128 MiB và kiểm tra ánh xạ

~~~bash
sudo lvcreate --devices "$loop_dev" --type linear --activate y --size 128M --name "$lv_name" "$vg_name"
lv_path="/dev/$vg_name/$lv_name"
sudo lvs --devices "$loop_dev" -o vg_name,lv_name,lv_path,lv_uuid,lv_size,lv_attr,segtype,devices "$vg_name/$lv_name"
sudo vgs --devices "$loop_dev" -o vg_name,vg_size,vg_free,vg_extent_count,vg_free_count "$vg_name"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS "$loop_dev"
~~~

Kỳ vọng LV là linear, kích thước 128 MiB, thiết bị phía dưới thuộc loop lab và VG còn extent tự do. LV active phải có thiết bị khối tại đường dẫn được báo.

Kiểm tra:

~~~bash
sudo test -b "$lv_path"
sudo blockdev --getsize64 "$lv_path"
sudo wipefs --no-act "$lv_path"
~~~

LV 128 MiB tương ứng 134.217.728 byte. Nếu không thấy thiết bị hoặc có chữ ký dữ liệu bất ngờ, dừng trước mkfs. Không tạo filesystem trên PV/loop để thay thế một LV chưa hoạt động.

### 7.8. Tạo ext4 trên LV mới

Đây là bước định dạng của lab. Chỉ tiếp tục khi đã xác nhận `lv_path` là LV mới của chính VG lab, đúng 128 MiB, không chứa dữ liệu cần giữ và không mount.

~~~bash
sudo lvs --devices "$loop_dev" -o vg_name,lv_name,lv_path,lv_size,segtype,devices "$vg_name/$lv_name"
findmnt --source "$lv_path"
sudo mkfs.ext4 -L labdata "$lv_path"
sudo blkid "$lv_path"
~~~

Không dùng `-F` để ép. Nếu công cụ cảnh báo thiết bị đang dùng, có filesystem cũ hoặc target không đúng, dừng thay vì chấp nhận xóa.

`mkfs.ext4` tạo cấu trúc filesystem; nó không chỉ đặt label. `labdata` là label của filesystem, khác tên LV `data`. Sau tạo, `blkid` cần báo `TYPE="ext4"` và một UUID filesystem mới.

Mối quan hệ lúc này:

~~~text
loop → LVM2_member/PV UUID
  → VG tên riêng
    → LV data/LV UUID
      → ext4/filesystem UUID và label labdata
~~~

Lệnh `mke2fs` hoặc tên gọi `mkfs.ext4` dùng để tạo filesystem thuộc họ ext; xem [mke2fs(8)](https://man7.org/linux/man-pages/man8/mke2fs.8.html). Không chạy lại lệnh trên một LV cần giữ dữ liệu để sửa lỗi mount.

### 7.9. Tạo điểm gắn mới và mount

~~~bash
mount_dir=$(sudo mktemp -d /mnt/lvm-mount.XXXXXX)
printf 'mount=%s\n' "$mount_dir"
sudo chmod 0755 "$mount_dir"
findmnt --mountpoint "$mount_dir"
sudo mount -t ext4 -o nodev,nosuid "$lv_path" "$mount_dir"
~~~

Trước mount, exact mountpoint phải chưa có filesystem được gắn. Thư mục do mktemp tạo phải rỗng và không thuộc cấu hình khác.

Sau mount:

~~~bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT -- "$mount_dir"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS "$loop_dev"
~~~

Xác nhận source là LV lab hoặc tên thiết bị tương đương được đối chiếu bằng cây thiết bị, target đúng thư mục mới và FSTYPE ext4. `nodev` và `nosuid` là lựa chọn cho vùng dữ liệu học tập; chúng không mã hóa volume hoặc thay phân quyền tệp.

`df` mô tả tài nguyên bên trong ext4. Kích thước khả dụng cho user có thể nhỏ hơn LV vì metadata và chính sách dự trữ. Đừng sửa reserved blocks để ép `df` khớp số 128 MiB.

### 7.10. Tạo dữ liệu nhỏ bằng user thường

Filesystem mới có thư mục gốc thuộc root. Cấp cho user hiện tại một thư mục riêng bên trong mount, chỉ sau khi source/target đã được xác minh:

~~~bash
lab_uid=$(id -u)
lab_gid=$(id -g)
sudo install -d -o "$lab_uid" -g "$lab_gid" -m 0700 "$mount_dir/student"
printf 'LVM lab: PV -> VG -> LV -> ext4 -> mount\n' > "$mount_dir/student/LAB-MARKER.txt"
cat -- "$mount_dir/student/LAB-MARKER.txt"
stat -c 'name=%n owner=%u:%g size=%s' -- "$mount_dir/student/LAB-MARKER.txt"
~~~

Không chown toàn bộ mount hoặc thay quyền của các thư mục ngoài lab. Lệnh `install -d` chỉ tạo một thư mục mới của user trong filesystem thử.

Nếu lệnh ghi báo permission denied, kiểm tra identity và thư mục vừa tạo. Không kết luận phải định dạng lại LV, tăng dung lượng hoặc chmod 777.

### 7.11. Chứng minh dữ liệu tồn tại qua unmount/mount

Rời mountpoint và đóng mọi trình xem:

~~~bash
cd /
sudo umount "$mount_dir"
findmnt --mountpoint "$mount_dir"
sudo lvs --devices "$loop_dev" -o lv_path,lv_size,lv_attr "$vg_name/$lv_name"
~~~

Exact mount không còn, nhưng LV vẫn tồn tại. Không ghi vào đường dẫn `student` dưới thư mục nền sau khi unmount.

Mount lại cùng LV chỉ đọc:

~~~bash
sudo mount -t ext4 -o ro,nodev,nosuid "$lv_path" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
cat -- "$mount_dir/student/LAB-MARKER.txt"
~~~

Nội dung marker phải khớp. Đây là chứng cứ filesystem và dữ liệu vẫn trên LV qua thao tác unmount, không phải thư mục local đã có sẵn.

Cuối phép thử:

~~~bash
cd /
sudo umount "$mount_dir"
findmnt --mountpoint "$mount_dir"
~~~

Không cần reboot. Một lần unmount/mount lại không chứng minh VG loop sẽ được tự dựng ở boot; đó còn là một quy trình khác.

### 7.12. Báo cáo từng mốc

| Mốc | Bằng chứng cần ghi |
|---|---|
| Image mới | Đường dẫn riêng, kích thước 256 MiB, không lấy từ dữ liệu cũ |
| Loop | Tên được cấp, backing file chính xác, offset/size đúng |
| PV | PV UUID và chưa có VG trước bước vgcreate |
| VG | Tên riêng, một PV, PE size, tổng/free extents |
| LV | Tên data, linear, size, path và thiết bị nền |
| Filesystem | ext4, UUID, label trên đúng LV |
| Mount | Exact target, source/type/options |
| Dữ liệu | User thường tạo/đọc marker |
| Sau unmount | Mount vắng, LV vẫn tồn tại |
| Sau remount | Marker vẫn đúng trên source đã xác minh |

Đừng chụp toàn bộ danh sách volume của một môi trường thật nếu báo cáo chỉ cần lab. Che định danh hạ tầng khi chia sẻ ra ngoài nhưng giữ quan hệ giữa các lớp nhất quán.

## 8. Thu hồi lab theo thứ tự ngược

### 8.1. Phân biệt “giữ dữ liệu” với “xóa bài thử”

Các bước bên dưới xóa cấu trúc LVM và filesystem của lab. Dữ liệu marker được bỏ cùng LV. Chỉ dùng khi bạn đã hoàn thành quan sát, không cần giữ bất kỳ tệp nào trong volume thử và các biến vẫn trỏ đúng đối tượng do bài tạo.

Trình tự:

~~~text
Dừng sử dụng filesystem
  → unmount
    → xóa đúng LV thử
      → xóa VG thử đã rỗng
        → gỡ nhãn PV thử
          → tháo đúng loop
            → xóa image mới và thư mục rỗng
~~~

Không đảo thứ tự bằng cách xóa image, tháo loop hoặc xóa PV khi lớp trên còn sử dụng.

### 8.2. Kiểm tra lại quyền sở hữu phạm vi

~~~bash
printf 'image=%s\nloop=%s\nvg=%s\nlv=%s\nmount=%s\n' "$image_path" "$loop_dev" "$vg_name" "$lv_path" "$mount_dir"
sudo losetup --list --output NAME,BACK-FILE,SIZELIMIT,OFFSET "$loop_dev"
sudo pvs --devices "$loop_dev" -o pv_name,pv_uuid,vg_name,pv_size,pv_free "$loop_dev"
sudo vgs --devices "$loop_dev" -o vg_name,pv_count,lv_count,vg_size,vg_free "$vg_name"
sudo lvs --devices "$loop_dev" -o vg_name,lv_name,lv_path,lv_size,segtype,devices "$vg_name/$lv_name"
findmnt --mountpoint "$mount_dir"
~~~

Đối chiếu với báo cáo vừa ghi. Chỉ một PV là loop lab, một VG mang tên riêng và một LV data thuộc bài. Exact mount phải đã vắng sau bước trước.

Nếu biến mất sau khi đóng terminal, không gán lại bằng phỏng đoán tên loop hoặc VG. Dùng hồ sơ và lệnh đọc để xác minh từng đối tượng; nếu không đủ chứng cứ, dừng phần xóa.

Không xóa một VG chỉ vì tên bắt đầu bằng `vglab`. Tên giống quy ước không thay bằng chứng sở hữu.

### 8.3. Xóa đúng LV

Khi filesystem không còn mount và không có người dùng thiết bị:

~~~bash
sudo lvremove --devices "$loop_dev" "$vg_name/$lv_name"
~~~

Đọc kỹ đối tượng trong lời nhắc trước khi xác nhận. Không dùng `-y` hoặc force để bỏ qua bước đối chiếu. Nếu báo in use, dừng để kiểm tra mount/FD/dependency; không ép xóa.

Sau đó:

~~~bash
sudo lvs --devices "$loop_dev" "$vg_name"
sudo vgs --devices "$loop_dev" -o vg_name,lv_count,vg_size,vg_free "$vg_name"
~~~

Kỳ vọng VG còn tồn tại với LV count 0 và phần extent của LV đã trả về VFree. Kết quả này khác việc xóa một tệp trong filesystem: bạn đã loại bỏ toàn bộ thiết bị LV và không còn filesystem khả dụng theo đường dẫn LV cũ.

`lvremove` là thao tác loại bỏ LV; các điều kiện sử dụng và phạm vi được mô tả trong [lvremove(8)](https://man7.org/linux/man-pages/man8/lvremove.8.html).

### 8.4. Xóa VG rỗng rồi gỡ nhãn PV

Chỉ khi LV count bằng 0:

~~~bash
sudo vgremove --devices "$loop_dev" "$vg_name"
sudo pvs --devices "$loop_dev" -o pv_name,pv_uuid,vg_name,pv_size,pv_free "$loop_dev"
~~~

PV vẫn có thể tồn tại nhưng không còn thuộc VG. Xóa VG không đồng nghĩa tháo loop.

Gỡ nhãn LVM của đúng PV thử:

~~~bash
sudo pvremove --devices "$loop_dev" "$loop_dev"
~~~

Không dùng force. Nếu công cụ báo PV vẫn dùng hoặc thuộc VG, kiểm tra trạng thái thật thay vì tiếp tục.

Hai thao tác có phạm vi khác nhau: [vgremove](https://man7.org/linux/man-pages/man8/vgremove.8.html) loại bỏ VG; [pvremove](https://man7.org/linux/man-pages/man8/pvremove.8.html) loại bỏ nhãn LVM của PV. Chúng không phải công cụ xóa an toàn toàn bộ dữ liệu lưu trữ.

Không chạy lệnh trên PV nào khác ngoài loop đã được đối chiếu.

### 8.5. Tháo đúng loop và đợi xác nhận

Kiểm tra lại backing file vẫn khớp, rồi:

~~~bash
sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
sudo losetup --detach "$loop_dev"
sudo udevadm settle
sudo losetup --associated "$image_path"
~~~

Lệnh cuối phải không còn liệt kê association với image. Linux có thể trì hoãn hủy loop khi vẫn còn người dùng thiết bị; một lệnh detach trả về thành công không đủ để bỏ bước xác minh.

Không dùng `losetup -D`: nó tháo tất cả loop và có thể ảnh hưởng Snap hoặc công việc khác. Không xóa image nếu còn association hoặc còn nghi ngờ lớp trên chưa thu hồi.

### 8.6. Xóa image và thư mục do lab tạo

Sau khi xác nhận loop đã tháo:

~~~bash
printf '%s\n' "$image_path" "$lvm_lab_dir" "$mount_dir"
sudo stat -c 'name=%n type=%F size=%s' -- "$image_path"
sudo rm -- "$image_path"
sudo rmdir -- "$lvm_lab_dir"
sudo rmdir -- "$mount_dir"
~~~

Các target phải đúng đường dẫn riêng đã tạo ở đầu. Không dùng ký tự đại diện hoặc xóa đệ quy. Nếu một thư mục không rỗng, kiểm tra nội dung và trạng thái; đừng thay `rmdir` bằng `rm -rf`.

LVM có thể tạo bản sao/archive metadata trong vùng quản trị của nó theo cấu hình chuẩn. Bài không xóa các archive hệ thống đó. Chúng phục vụ quản lý metadata, không phải image backing còn đang hoạt động và cũng không phải bản sao đầy đủ dữ liệu.

### 8.7. Khi không thu hồi được

Nếu unmount busy, LV in use, VG chưa rỗng hoặc loop còn association:

1. Giữ nguyên lớp bên dưới.
2. Ghi trạng thái và thông báo lỗi.
3. Xác định lớp nào còn sử dụng tài nguyên.
4. Đóng việc sử dụng đúng đối tượng rồi thử lại thao tác bình thường.
5. Chỉ tiếp tục xuống lớp thấp hơn khi bước trên đã được xác nhận.

Không reboot, force hoặc xóa metadata để làm danh sách “sạch” khi chưa hiểu trạng thái. Một báo cáo còn blocker rõ ràng tốt hơn một báo cáo hoàn tất dựa trên việc bỏ qua lỗi.

## 9. Mount lâu dài: dùng đúng UUID và đúng vòng đời thiết bị

### 9.1. Ví dụ cho LV nằm trên thiết bị bền vững

Trong triển khai thật, sau khi PV/VG/LV trên thiết bị bền vững đã có và filesystem được kiểm chứng, có thể dùng UUID ext4 trong fstab:

~~~text
UUID=UUID_FILESYSTEM_DA_XAC_MINH /srv/app-data ext4 defaults,nodev,nosuid 0 2
~~~

UUID phải lấy từ `blkid` trên LV chứa ext4. Nó không phải PV/VG/LV UUID của báo cáo LVM.

Một lựa chọn khác là nguồn `/dev/TEN_VG/TEN_LV`. Dùng UUID filesystem giúp tách đường mount khỏi một số thay đổi tên, nhưng phải quản lý bản sao có định danh trùng và đúng activation của thiết bị.

Hướng dẫn [quản lý logical volume của Ubuntu](https://ubuntu.com/server/docs/how-to/storage/manage-logical-volumes/) cũng phân biệt thiết bị LV với filesystem sử dụng nó. Dòng fstab chỉ mount filesystem đã tồn tại, không tự tạo PV/VG/LV.

### 9.2. Không đặt loop lab vào boot theo một dòng đơn giản

Tệp image phải tồn tại và loop phải được gắn đúng trước khi LVM nhận PV. Loop number có thể đổi. VG lab còn được chủ ý không autoactivate.

Vì vậy, thêm UUID ext4 của lab vào fstab không tự tạo toàn bộ chuỗi cần thiết:

~~~text
Tệp backing sẵn sàng
  → loop association
    → PV thấy được
      → activation VG/LV
        → filesystem mount
~~~

Bài không thiết kế service dựng loop ở boot và không yêu cầu lưu cấu hình tạm này qua reboot. Giữ phần fstab ở mức bản nháp cho thiết bị bền vững; lab runtime được thu hồi ở phần trước.

### 9.3. Quy trình áp dụng fstab cần được kiểm chứng riêng

Với một LV bền vững trong phạm vi triển khai riêng:

- Chọn điểm gắn mới hoặc có kế hoạch di chuyển dữ liệu nền.
- Ghi nhận UUID filesystem đúng.
- Sao lưu fstab để đối chiếu, sửa đúng một dòng.
- Kiểm tra cú pháp, nạp lại manager nếu dùng systemd.
- Mount đích danh và kiểm tra exact source/target.
- Xác định chính sách bắt buộc, tùy chọn hoặc mở theo yêu cầu.
- Kiểm tra boot trong giai đoạn có console và khả năng khôi phục.

Không dùng `mount -a` để thử một dòng mới khi chưa muốn tác động các mount khác. `noauto` hoặc `nofail` cũng không thay thế việc thiết kế dịch vụ phụ thuộc vào đúng filesystem.

Nếu mount chưa có mà ứng dụng vẫn ghi vào `/srv/app-data`, dữ liệu có thể rơi vào thư mục nền trên root. Xác nhận exact mountpoint trước khi cho ứng dụng chạy.

## 10. Chẩn đoán theo từng lớp

### 10.1. Khi lệnh tạo bị từ chối

| Triệu chứng | Cần xác minh | Không làm để vượt lỗi |
|---|---|---|
| Thiết bị không có hoặc biến rỗng | Kết quả losetup, đường dẫn và loại thiết bị | Gõ một loop number phỏng đoán |
| Có signature cũ | Image có thực sự mới, association đúng không | Wipe signature hoặc dùng force |
| PV đã thuộc VG khác | Phạm vi thiết bị và dữ liệu có sẵn | Khởi tạo lại PV bằng -ff |
| Thiết bị bị filter/devices policy từ chối | Phiên bản, chính sách và VM được chuẩn bị | Sửa global filter để mở mọi đĩa |
| Tên VG đã tồn tại | Tên/UUID và chủ sở hữu | Xóa hoặc dùng lại VG cũ |
| VG không đủ free extents | VFree, extent size, đơn vị và kiểu LV | Xóa LV khác để nhường chỗ |
| LV chưa có device path | Activation, udev, report path | Định dạng PV thay thế |
| mkfs báo in use/chữ ký bất ngờ | Source/target, mount và lịch sử LV | Thêm -F |
| Mount báo sai filesystem | Đúng LV và chữ ký filesystem chưa | Chạy lại mkfs trên dữ liệu cần giữ |
| Ghi tệp báo permission denied | Quyền filesystem, user và thư mục | Chmod toàn cây 777 |
| Thu hồi báo busy/in use | Lớp trên còn mount/FD/tiến trình | Force, detach trước hoặc xóa backing |

Khi lỗi xảy ra, giữ thông báo nguyên văn và mốc cuối thành công. Không chạy lại toàn bộ chuỗi từ pvcreate lên một image đã có trạng thái.

### 10.2. Dừng ở mốc nào thì quan sát mốc đó

~~~text
Chưa có loop
  → kiểm tra image và tài nguyên filesystem chứa nó

Có loop, chưa có PV
  → kiểm tra backing association, kích thước và chính sách thiết bị

Có PV, chưa có VG
  → kiểm tra PV UUID, nguồn và tên VG dự kiến

Có VG, chưa có LV
  → kiểm tra số extent tự do và yêu cầu cấp phát

Có LV, chưa có filesystem
  → kiểm tra activation/path trước khi tạo ext4

Có filesystem, chưa mount
  → kiểm tra source, type và điểm gắn

Có mount, user không ghi được
  → kiểm tra quyền thư mục bên trong filesystem

Không tháo được
  → xác định người dùng tài nguyên từ trên xuống
~~~

Một lỗi ở lớp trên không tự là hỏng lớp dưới. Mount lỗi không phải chỉ thị tạo lại PV; permission denied không phải lý do xóa VG.

### 10.3. VFree không bằng Avail

Một trường hợp điển hình:

~~~text
vgs: VG còn 40 GiB chưa cấp
lvs: LV data chỉ có 10 GiB
df: filesystem trong data còn 0 byte khả dụng
~~~

Không có mâu thuẫn. 40 GiB đang ở ngoài LV nên filesystem chưa sử dụng được. Cần xác định yêu cầu mở rộng và thực hiện đúng lớp theo quy trình riêng.

Trường hợp ngược:

~~~text
vgs: VFree bằng 0
df: filesystem data còn 8 GiB
~~~

Filesystem có thể còn chỗ ghi trong LV đã được cấp, dù VG không còn extent để tạo/mở rộng LV thường khác. Đừng xóa tệp chỉ để kỳ vọng VFree tự tăng.

### 10.4. VG nhiều PV không tự có dự phòng

Giả sử một LV linear có đoạn trên PV A và đoạn trên PV B. Nếu PV B mất, một phần không gian địa chỉ của LV có thể không còn truy cập được. Filesystem trên LV có thể hỏng hoặc không sử dụng được.

Có nhiều PV làm tăng khả năng tổ chức/cấp phát, không mặc nhiên tạo bản sao. RAID, mirror hoặc các kiểu LV có dự phòng phải được cấu hình và kiểm chứng riêng. Ngay cả có RAID vẫn cần backup vì xóa nhầm, lỗi phần mềm hoặc mã hóa tống tiền có thể tác động mọi bản dự phòng đang hoạt động.

Không rút một PV khỏi VG đang dùng để thử “LVM có chịu lỗi không” trong bài tạo cơ bản.

### 10.5. Metadata backup không phải dữ liệu backup

LVM có thể lưu bản sao cấu hình metadata của VG để hỗ trợ quản trị/phục hồi ánh xạ. Bản đó mô tả cấu trúc, không chứa bản sao đầy đủ các tệp ứng dụng trong LV.

Nếu đã ghi đè dữ liệu bằng mkfs hoặc ứng dụng, việc có một archive tên VG không bảo đảm lấy lại nội dung. Không thử phục hồi metadata trên một VG thật theo một bài lệnh chung.

Cần tách:

~~~text
Sao lưu metadata LVM → cấu trúc/ánh xạ quản lý
Sao lưu dữ liệu      → nội dung cần phục hồi
Snapshot            → trạng thái theo cơ chế và phạm vi riêng
RAID                → dự phòng một số lỗi thiết bị theo cấu hình
~~~

Bốn khái niệm không thay thế lẫn nhau.

### 10.6. Lab image chỉ mô phỏng giao diện block

Image nằm trên filesystem của VM, mà VM còn có backing store của host. Hiệu năng, độ bền, alignment và lỗi thiết bị thật có thể khác hệ thống vật lý.

Các con số tốc độ từ loop lab không đủ để chọn thiết kế production. Mục tiêu là hiểu đối tượng, lệnh tạo, quan hệ cấp phát và thứ tự thu hồi.

Tương tự, không dùng lab để kiểm chứng an toàn mất điện hoặc hỏng RAID. Muốn kiểm thử các tình huống đó cần mô hình riêng và dữ liệu bỏ được.

## 11. Checklist diễn giải cấu trúc đã tạo

Trước khi báo hoàn tất, tự trả lời bằng dữ liệu quan sát:

| Câu hỏi | Nguồn bằng chứng |
|---|---|
| Loop được cấp có backing file nào? | losetup |
| PV nào nằm trên loop đó? | pvs và PV UUID |
| PV thuộc đúng VG nào? | pvs/vgs |
| VG có bao nhiêu extent và còn bao nhiêu? | vgs |
| LV data thực sự có kích thước/kiểu gì? | lvs |
| Segment của LV dùng thiết bị nào? | lvs devices/lsblk |
| Ext4 nằm trên LV hay nhầm trên PV? | blkid và cây thiết bị |
| UUID dùng cho bản nháp fstab thuộc lớp nào? | blkid của LV |
| Marker nằm trên filesystem nào? | exact mount + source/type + đọc marker |
| Sau unmount, đối tượng nào còn? | findmnt so với lvs |
| Sau thu hồi, còn association nào? | losetup theo image |
| Các volume hệ thống có thuộc phạm vi đã xóa không? | Đối chiếu baseline và tên/UUID lab |

Không dùng một ảnh `lsblk` đơn lẻ để thay mọi bằng chứng. Cây thiết bị hữu ích nhưng không thể hiện đầy đủ hạn mức, metadata, cấu hình boot hay nội dung dữ liệu.

## 12. Bài tập tự luyện

Các bài dưới đây dùng số liệu giả định độc lập. Không chạy lệnh trên thiết bị thật chỉ từ tên trong đề.

### Bài 1 — Ghép thao tác với lớp

Ghép mỗi thao tác với kết quả:

~~~text
pvcreate
vgcreate
lvcreate
mkfs.ext4
mount
~~~

Các kết quả: tạo cấu trúc filesystem; tạo thiết bị logic; khởi tạo thiết bị cho LVM; gắn filesystem vào thư mục; tạo vùng quản lý/cấp phát từ PV.

Vì sao chạy lvcreate thành công chưa đủ để user có thư mục ghi tệp?

### Bài 2 — Tính extent theo mô hình

Giả sử thiết bị 256 MiB, PE đầu ở offset 1 MiB, PE size 4 MiB, bỏ qua mọi chi tiết ngoài mô hình đã nêu.

1. Có tối đa bao nhiêu PE nguyên?
2. VG có bao nhiêu MiB dung lượng theo PE?
3. LV 128 MiB dùng bao nhiêu LE?
4. Còn bao nhiêu PE và MiB tự do?
5. Vì sao cần đọc báo cáo thay vì ép đầu ra thật phải bằng mô hình?

### Bài 3 — Hai loại không gian trống

Một VG còn 50 GiB free. LV data là 20 GiB, filesystem trong LV đã đầy. Người học muốn xóa metadata LVM để “đưa 50 GiB vào đĩa”.

Giải thích sai lầm và nêu các lớp cần được mở rộng trong một quy trình riêng. Không viết lệnh thay đổi kích thước.

### Bài 4 — Xóa tệp có trả VFree không?

Một LV thường linear đã được cấp 100 GiB. User xóa 10 GiB dữ liệu trong filesystem.

Theo mô hình LV thường của bài, VFree có tự tăng 10 GiB không? Con số nào có thể thay đổi ở filesystem và vì sao không áp dụng suy luận này máy móc cho mọi thin pool?

### Bài 5 — UUID đúng cho fstab

Bạn có:

~~~text
PV UUID: PV_A
VG UUID: VG_B
LV UUID: LV_C
Ext4 UUID: FS_D
LV path: /dev/vgdata/data
~~~

Viết nguồn fstab theo UUID và một phương án theo thiết bị cho filesystem ext4. Vì sao không chọn PV_A?

### Bài 6 — Device đã có signature

Loop được gán vào một image người học tìm trong thư mục backup. `wipefs --no-act` cho thấy ext4 cũ.

Có nên chạy pvcreate với force để biến nó thành thiết bị lab không? Nêu điều kiện đã bị vi phạm và cách tiếp tục đúng phạm vi.

### Bài 7 — Nhầm target của mkfs

Sau lvcreate, đường dẫn LV chưa xuất hiện. Người học định chạy `mkfs.ext4` lên loop chứa PV để có filesystem trước.

Vì sao cách này sai? Cần kiểm tra những gì ở lớp LV thay vì đổi target?

### Bài 8 — Trùng tên VG

Tên `vglab_demo` đã tồn tại từ trước. Người học định xóa VG cũ rồi dùng lại để đầu ra giống tài liệu.

Nêu hành động phù hợp. Nếu VG cũ đang active nhưng chưa mount, có đủ bằng chứng được xóa không?

### Bài 9 — Hai PV và RAID

VG có PV A và B; LV linear có segment trên cả hai. Một người nói VG đã “gộp hai đĩa nên có bản sao dự phòng”.

Giải thích tại sao chưa đúng. Nếu một PV mất, hệ quả có thể là gì? RAID có thay backup được không?

### Bài 10 — Mount và quyền

Ext4 mới đã mount đúng nguồn/đích, nhưng user thường ghi vào gốc mount bị permission denied. Có cần tạo lại LV hoặc mkfs không?

Nêu lớp cần kiểm tra và cách phân quyền có phạm vi cho bài thực hành.

### Bài 11 — Loop và boot

Sau runtime lab, người học thêm UUID ext4 của LV loop vào fstab rồi reboot. Người đó kỳ vọng fstab tự tạo image/loop/PV/VG.

Những tiền đề nào còn thiếu? Vì sao lab không cấu hình chuỗi này cho boot?

### Bài 12 — Thu hồi còn busy

Filesystem chưa unmount được vì terminal đang ở bên trong. Có đề xuất detach loop trước để lệnh unmount hết thấy thiết bị.

Nêu thứ tự đúng và lý do giữ lớp bên dưới khi lớp trên còn dùng.

### Bài 13 — Metadata backup

Một LV bị ghi đè bằng một filesystem mới. Người quản trị có archive metadata VG và kết luận chắc chắn dữ liệu ứng dụng vẫn khôi phục đầy đủ được.

Điều gì chưa được chứng minh? Phân biệt bản sao metadata với bản sao nội dung.

### Bài 14 — Báo cáo hoàn tất

Một báo cáo chỉ có “pvcreate, vgcreate, lvcreate đều exit 0”. Hãy bổ sung ít nhất sáu loại bằng chứng để xác nhận đã tạo và mount đúng filesystem, cùng ít nhất ba bằng chứng thu hồi lab đúng phạm vi.

## 13. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

- pvcreate → ghi cấu trúc nhận diện/metadata ban đầu cho PV.
- vgcreate → tạo VG quản lý các PV và phần extent có thể cấp.
- lvcreate → tạo thiết bị khối logic được cấp từ VG.
- mkfs.ext4 → tạo cấu trúc filesystem trên đúng thiết bị đích.
- mount → gắn filesystem vào cây thư mục.

LV chỉ là thiết bị khối. User cần filesystem, mount đúng và quyền thư mục phù hợp mới ghi tệp qua đường dẫn được.

### Bài 2

Theo giả định:

~~~text
floor((256 - 1) / 4) = 63 PE
63 × 4 = 252 MiB theo extent
128 / 4 = 32 LE cho LV
63 - 32 = 31 PE tự do
31 × 4 = 124 MiB tự do
~~~

PE start, metadata, alignment và cấu hình có thể khác trên thiết bị thật. Lấy số thực của pvs/vgs/lvs để xác minh, không dùng force hoặc đổi metadata để làm kết quả khớp một ví dụ.

### Bài 3

50 GiB free còn ở VG, ngoài LV data 20 GiB. Filesystem chưa nhận phần đó nên có thể đã đầy mà VG vẫn free.

Một quy trình mở rộng cần xét cấp thêm cho LV rồi mở rộng filesystem bằng công cụ phù hợp và kiểm tra topology/khả năng hỗ trợ. Không xóa metadata LVM; metadata là phần mô tả cấu trúc cần giữ, không phải nút chuyển dung lượng.

### Bài 4

Không tự tăng VFree của một LV thường đã cấp cố định. Việc xóa dữ liệu có thể trả block cho filesystem và tăng khả dụng theo cách filesystem báo, khi các tham chiếu đã được thu hồi.

Thin provisioning có cơ chế cấp phát/chia sẻ và discard riêng, nên phải xét pool và đường trả block tương ứng. Bài chỉ dùng LV linear thường, không đưa ra quy tắc chung cho thin pool.

### Bài 5

Nguồn theo UUID:

~~~text
UUID=FS_D
~~~

Nguồn theo thiết bị:

~~~text
/dev/vgdata/data
~~~

Đây là nguồn của dòng fstab loại ext4. PV_A thuộc lớp LVM bên dưới, không phải định danh ext4 để mount. Các ký hiệu là dữ liệu bài tập, không phải UUID để chạy.

### Bài 6

Không. Image backup không phải image mới của lab, và signature cũ là bằng chứng có dữ liệu/cấu trúc có sẵn.

Giữ nguyên đối tượng đó, không khởi tạo hoặc xóa signature. Dùng một image mới được tạo từ đầu trong thư mục riêng của VM thử, rồi xác minh association và trạng thái trước khi ghi.

### Bài 7

Loop đang chứa PV cùng metadata LVM. Định dạng nó trực tiếp phá mô hình và có thể ghi đè cấu trúc cần thiết để truy cập LV.

Cần xem lvcreate đã thành công tới đâu, lvs báo path nào, trạng thái activation, udev và lỗi thiết bị. Không đổi target xuống PV để né lỗi ở lớp LV.

### Bài 8

Chọn tên mới chưa trùng cho một lab mới, hoặc dừng nếu chưa xác minh được phạm vi. Không xóa VG cũ.

Active/chưa mount chỉ là một phần trạng thái. LV có thể được ứng dụng dùng trực tiếp, làm swap, chứa cấu trúc khác hoặc thuộc công việc khác. Không có bằng chứng sở hữu và ủy quyền thì không được thu hồi.

### Bài 9

Nhiều PV trong VG chỉ là tập dung lượng. LV linear ánh xạ các đoạn, không tự tạo bản sao trên PV còn lại.

Mất một PV có thể làm một phần LV mất truy cập, khiến filesystem không dùng được hoặc hỏng. RAID cần được cấu hình đúng kiểu và vẫn không thay thế backup vì nhiều loại lỗi/xóa nhầm tác động mọi bản đang hoạt động.

### Bài 10

Không cần tạo lại LVM hoặc filesystem khi đã chứng minh mount đúng. Cần xem owner/mode/ACL của filesystem và thư mục mà user muốn ghi.

Lab tạo một thư mục student mới bên trong mount, gán đúng UID/GID và quyền 0700 cho user thường. Không chown/chmod đệ quy cả cây hệ thống và không dùng quyền 777 để bỏ qua việc hiểu ownership.

### Bài 11

Trước mount cần tệp backing tồn tại trên filesystem phù hợp, loop association đúng, PV được LVM nhìn thấy và VG/LV được activate. Loop number có thể đổi; dòng fstab không tạo các lớp này.

Lab được thiết kế runtime và có autoactivation tắt cho VG thử. Giữ bài boot ngoài phạm vi giúp không biến một vùng lưu trữ tạm thành dependency khởi động chưa có cơ chế quản lý/khôi phục.

### Bài 12

Rời thư mục, đóng người dùng tài nguyên, unmount bình thường và xác nhận exact mount đã vắng. Sau đó mới xóa đúng LV, VG rỗng, nhãn PV, detach loop, xác nhận không association rồi xóa image.

Detach lớp dưới trước không phải cách xử lý busy. Nó có thể làm hỏng truy cập của lớp trên hoặc để tài nguyên ở trạng thái chờ; cần giữ đường lưu trữ tới khi lớp dùng nó đã thu hồi.

### Bài 13

Archive LVM mô tả cấu trúc và ánh xạ; chưa chứng minh nội dung tệp chưa bị ghi đè. Khôi phục mapping không tự khôi phục mọi byte đã thay bằng filesystem mới.

Cần bản sao dữ liệu hoặc một phương án phục hồi có bằng chứng phù hợp. Không thực hiện phục hồi metadata theo phỏng đoán lên VG thật.

### Bài 14

Bằng chứng tạo/mount có thể gồm:

- Image mới đúng kích thước và backing association đúng.
- PV UUID trên đúng loop.
- VG đúng tên/UUID, một PV, số extent và VFree hợp lý.
- LV đúng path, size, linear và thiết bị nền.
- Ext4 và UUID filesystem nằm trên LV.
- Exact mountpoint có đúng source/type/options.
- User thường ghi/đọc marker.
- Unmount/mount lại cùng LV vẫn đọc đúng marker.

Bằng chứng thu hồi gồm exact mount vắng, LV đã xóa và VG rỗng trước vgremove, PV không còn VG rồi được gỡ nhãn, loop không còn association trước khi xóa image, các thư mục lab được rmdir và không có đối tượng có sẵn bị chọn.

Exit 0 là một tín hiệu của từng lệnh, không thay toàn bộ kiểm chứng quan hệ nguồn–đích.

## 14. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi có thể giải thích chuỗi thiết bị → PV → VG → LV → filesystem → mount bằng dữ liệu thật của lab, đọc đúng dung lượng ở từng lớp và chỉ ra UUID nào thuộc filesystem.

Với phần thực hành, mỗi thao tác ghi phải nhắm đúng đối tượng mới đã xác minh. Sau thử marker, thu hồi từ trên xuống và giữ nguyên mọi volume có sẵn. Kết quả runtime không được ghi thành chứng nhận RAID, backup, hiệu năng hoặc khả năng tự dựng qua boot.

Thói quen quan trọng là xem trạng thái sau mỗi lớp trước khi tạo lớp tiếp theo. Tạo đúng cấu trúc và chứng minh đúng nơi dữ liệu được ghi là hai phần của cùng một công việc quản trị.

