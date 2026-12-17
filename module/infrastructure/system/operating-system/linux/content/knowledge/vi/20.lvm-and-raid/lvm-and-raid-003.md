# Mở rộng LV cùng hệ thống tệp và kiểm tra kết quả

## 1. Mục tiêu và điều kiện thực hành

Một logical volume tăng kích thước chưa có nghĩa filesystem bên trong đã dùng được phần dung lượng mới. Bài này theo dõi hai lớp đó riêng, sau đó ghép lại thành một kết quả có thể kiểm chứng.

Sau bài, bạn có thể:

- Nhận diện đúng LV, VG, nguồn filesystem và mountpoint.
- Tính dung lượng cần cấp thêm theo physical extent.
- Mở rộng một LV thick/linear phụ và grow ext4 bên trong.
- Phân biệt quy trình hai bước với lựa chọn lvextend --resizefs.
- Đọc trạng thái thực khi chỉ LV hoặc chỉ một phần quy trình thay đổi.
- Xác minh dung lượng, UUID, mount, dữ liệu và phần dự trữ VG sau thao tác.

Môi trường là Ubuntu 24.04 LTS trong VM có console, sudo và bộ công cụ LVM2/e2fsprogs phù hợp. Thực hành cần nguồn **đã được chuẩn bị sẵn**:

- Một VG thử dành riêng, không dùng cho hệ điều hành hoặc dịch vụ khác.
- Một LV thick, segment linear, dung lượng hiện tại **1 GiB**.
- Ext4 đã tồn tại trực tiếp trên LV đó, đang mount read-write tại điểm thử đã biết.
- VG còn đủ extent để cấp thêm 1 GiB và vẫn giữ phần dự trữ theo kế hoạch.
- Có backup dữ liệu thử hoặc dữ liệu được phép phục hồi/tạo lại; nguồn không có lỗi I/O.
- Không có thin pool, snapshot, cache, RAID LV, LUKS nằm giữa LV và ext4 hoặc workload thật trên nguồn.

Bài không tạo PV/VG/LV, không format, không chạy pvresize/vgextend và không chuyển LV hệ thống thành nguồn thử. Nếu chưa có môi trường đáp ứng, hoàn thành phần phân tích rồi chuẩn bị lab riêng trước khi chạy thao tác ghi; không chọn root hoặc một LV đang dùng chỉ vì tên gần giống ví dụ.

Mục tiêu cố định của diễn tập là **LV 1 GiB → 2 GiB**, rồi ext4 dùng phần mới. Không shrink/loại bỏ LV để dọn bài. Các lệnh chạy trong Bash, từng bước sau khi đọc kết quả; placeholder phải được thay bằng giá trị thật đã đối chiếu.

## 2. Hai lớp dung lượng phải cùng được kiểm chứng

Một bố trí đơn giản:

```text
Physical volume (PV) trong volume group (VG)
                   |
              Extent đã cấp
                   |
             Logical volume
                   |
              Filesystem ext4
                   |
               Mountpoint
                   |
             Tệp và ứng dụng
```

Gọi D là kích thước block device của LV mà kernel cung cấp; F là phạm vi filesystem quản lý. Trong bố trí đơn giản của bài, cần giữ F không vượt D.

Mở rộng LV cấp thêm extent từ VG cho D. Grow filesystem cập nhật F để sử dụng phần đã được cấp. Df chủ yếu trình bày filesystem đang mount, không là phép đo toàn VG hoặc LV còn chưa được filesystem dùng.

| Mốc | LV D | Filesystem F | Ý nghĩa |
|---|---:|---:|---|
| Trước thay đổi | 1 GiB | Khoảng phạm vi 1 GiB theo geometry | Nguồn ban đầu. |
| Sau lvextend chưa resizefs | 2 GiB | Vẫn phạm vi cũ | Trạng thái trung gian có thể hợp lệ. |
| Sau grow ext4 | 2 GiB | Phạm vi mới gần toàn LV | Hai lớp đã hoàn tất mục tiêu. |

Số Total/Avail trong df có thể không bằng đúng kích thước LV do metadata, phần dự trữ và cách tính. Không dùng chênh lệch đó làm lý do format hoặc ép resize.

Việc tăng từ ngoài vào trong là nguyên tắc chính: **VG có extent phù hợp → LV lớn hơn → filesystem dùng thêm → kiểm chứng dữ liệu**.

## 3. Tách hai câu hỏi: VG có chỗ và filesystem có chỗ

### 3.1. Df còn trống không phải VG free

Filesystem có thể còn 500 MiB trống nhưng VG không còn extent chưa cấp. Ngược lại, VG còn nhiều GiB chưa cấp trong khi filesystem đã gần đầy.

Nếu yêu cầu là tăng LV, cần đọc vgs/pvs/lvs. Nếu triệu chứng là ứng dụng không ghi được, còn phải xét inode, quota, quyền, metadata hoặc lỗi nguồn; tăng LV không tự chữa mọi nguyên nhân.

### 3.2. Đĩa ảo lớn hơn chưa chắc VG đã có thêm extent

Một nền tảng có thể đã tăng virtual disk nhưng phân vùng/PV hoặc kernel chưa nhận phần mới. Bài chỉ bắt đầu khi VG đã có free extent; không đưa thêm thao tác thay bảng phân vùng hoặc PV vào cùng chuỗi.

Nếu VG không đủ, dừng ở bước lập kế hoạch. Việc mở rộng PV hoặc thêm PV là nhiệm vụ khác với nhận diện nguồn, backup và ranh giới tác động riêng.

### 3.3. Free extent tổng chưa đủ cho mọi loại LV

Linear LV của bài có mô hình cấp phát đơn giản. Với striped/RAID/mirror, cần phân bố extent theo số nhánh, policy và PV phù hợp; có tổng free không có nghĩa yêu cầu allocation sẽ đạt.

Không thêm --alloc anywhere, --force hoặc đổi segtype để vượt một lỗi chưa hiểu. Các policy có thể thay đổi đặc tính bố trí, hiệu năng hoặc dự phòng. Cơ chế lvextend cấp extent từ VG được mô tả trong [lvextend của LVM2](https://manpages.debian.org/bookworm/lvm2/lvextend.8.en.html).

## 4. Đọc trạng thái trước khi chọn nguồn

### 4.1. Ghi phiên bản và inventory

```bash
cat /etc/os-release
uname -r
sudo lvm version
command -v lvs vgs pvs lvextend vgcfgbackup   resize2fs blkid blockdev findmnt
```

Đọc trạng thái LVM và mount:

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_size,pv_free
sudo vgs -o vg_name,vg_uuid,vg_attr,vg_size,vg_free
sudo lvs -a -o lv_path,lv_uuid,vg_name,lv_size,lv_attr,segtype,pool_lv,origin,devices

lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
swapon --show
```

Đối chiếu với hồ sơ lab, không chọn theo suy đoán “LV có chữ data thì là nguồn thử”. Lvs -a có thể hiện internal LV không phải nguồn filesystem độc lập; không thao tác chúng như LV bình thường.

Công cụ báo cáo có thể khác về cột theo phiên bản. Nếu có cột không hỗ trợ, đọc lvs -o help hoặc vgs -o help để chọn trường tương ứng; không bỏ qua thông tin loại/pool/origin chỉ để lệnh chạy được. Xem [lvs](https://manpages.debian.org/bookworm/lvm2/lvs.8.en.html) và [vgs](https://manpages.debian.org/bookworm/lvm2/vgs.8.en.html).

### 4.2. Chọn đúng tên logic và đường dẫn thiết bị

Sau khi đã biết nguồn, đặt biến:

```bash
vg_name='<TEN_VG_THU_DA_XAC_NHAN>'
lv_name='<TEN_LV_THU_DA_XAC_NHAN>'
lv_ref="$vg_name/$lv_name"
lv_path="/dev/$vg_name/$lv_name"
mount_dir='<MOUNTPOINT_EXT4_THAT_DA_XAC_NHAN>'
```

Trong bài, tên VG/LV là tên thực đã tồn tại, không có khoảng trắng. Placeholder phải được thay trước khi chạy.

```bash
test -b "$lv_path"
sudo lvs -o lv_path,lv_uuid,vg_name,lv_size,lv_attr,segtype "$lv_ref"
sudo lvs --segments -o lv_name,segtype,seg_size,devices "$lv_ref"
readlink -f -- "$lv_path"
sudo blkid -p "$lv_path"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

/Dev/VG/LV và /dev/mapper/... có thể là các tên trỏ cùng device; không kết luận nhầm nguồn chỉ từ cách hiển thị khác. Đối chiếu đường dẫn đã phân giải, major:minor, UUID và báo cáo LVM.

Đừng tự ghép tên /dev/mapper với dấu gạch ngang: quy tắc escape tên có thể khác cách nhìn trong VG/LV. Dùng lv_path do công cụ và hệ thống cung cấp.

### 4.3. Chứng minh target là đúng mountpoint

```bash
lv_device_id=$(lsblk -dn -o MAJ:MIN "$lv_path")
printf 'LV MAJ:MIN: %s\n' "$lv_device_id"
findmnt --mountpoint "$mount_dir" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
findmnt --source "$lv_device_id" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Mount phải chỉ ra đúng ext4 trực tiếp trên LV; giá trị nhận diện không được rỗng hoặc khác dự kiến.

Findmnt --target với một thư mục con có thể trả filesystem cha chứa nó. Vì vậy bài dùng --mountpoint cho target thật; không lấy một thư mục bất kỳ làm bằng chứng mount riêng. Xem [findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Nếu thấy crypto_LUKS, LVM PV, một device khác, mount read-only hoặc nhiều mount ngoài dự kiến, dừng để xác định bố trí. Không chạy resize2fs lên lớp không chứa ext4.

## 5. Tính extent và phần dự trữ

### 5.1. Đọc số chính xác

```bash
sudo vgs --units m   -o vg_name,vg_extent_size,vg_extent_count,vg_free_count,vg_free "$vg_name"

sudo lvs --units b --nosuffix   -o lv_path,lv_uuid,lv_size,segtype "$lv_ref"

sudo blockdev --getsize64 "$lv_path"
df -B1 -T -- "$mount_dir"
```

Lvm input suffix và report output units có quy tắc riêng. Trong lệnh -L 2G của bài, G được dùng theo dung lượng nhị phân của LVM, tương ứng 2 GiB; không nhầm với 2.000.000.000 byte.

Blockdev --getsize64 đọc kích thước device theo byte. Đây là phép đo khác df và không chứng minh filesystem đã dùng hết device, theo [blockdev](https://man7.org/linux/man-pages/man8/blockdev.8.html).

### 5.2. Ví dụ tính có đầy đủ dữ kiện

Giả sử báo cáo lab thật cho biết:

- PE size = 4 MiB.
- VG có 1.023 extent dùng được.
- LV duy nhất của bài có 256 extent = 1 GiB.
- VG free trước = 767 extent.
- Không có tác vụ cấp phát đồng thời.
- Mục tiêu LV = 2 GiB.

Tính:

```text
Dung lượng thêm = 2 GiB - 1 GiB = 1 GiB = 1.024 MiB
Extent thêm = 1.024 / 4 = 256 PE

LV sau = 256 + 256 = 512 extent = 2.048 MiB
VG free sau = 767 - 256 = 511 extent = 2.044 MiB
```

Đây là ví dụ dựa trên **số extent dùng được**, không giả định một đĩa danh nghĩa 4 GiB luôn cho đúng 1.024 PE. Metadata/alignment có thể làm dung lượng PV dùng được khác dung lượng đĩa.

Nếu PE size hoặc VG free thật khác, tính lại theo báo cáo. Chỉ tiếp tục khi còn đủ extent cho yêu cầu và phần dự trữ sau thay đổi đáp ứng kế hoạch.

### 5.3. Mục tiêu tuyệt đối khác lượng thêm

```text
-L 2G       Đưa LV đến tổng 2 GiB.
-L +1G      Thêm 1 GiB vào kích thước hiện tại.
-l +256     Thêm 256 logical extent theo PE của VG.
-l +100%FREE Dùng toàn bộ free extent phù hợp theo cú pháp/phạm vi.
```

Bài chọn mục tiêu tuyệt đối 2G để dễ đối chiếu. Một lệnh +1G bị chạy hai lần có thể làm LV tăng hai lần; không lặp vì lần đầu thiếu đầu ra hoặc mất SSH.

Bài không dùng +100%FREE, vì cần giữ dự trữ và tránh biến một phép học có mục tiêu thành cấp toàn VG. Mục tiêu tuyệt đối cũng không thay nhận diện đúng nguồn; gửi lệnh đúng dung lượng vào LV sai vẫn là sai.

## 6. Bảo toàn dữ liệu và metadata trước thay đổi

### 6.1. Hai loại backup khác nhau

Backup dữ liệu giữ nội dung, quyền và trạng thái ứng dụng cần khôi phục. Metadata LVM mô tả bố trí VG/LV; nó không chứa bản sao byte của các tệp bên trong LV.

Lệnh vgcfgbackup tạo metadata backup, không backup dữ liệu LV, như [tài liệu vgcfgbackup](https://man7.org/linux/man-pages/man8/vgcfgbackup.8.html) nêu rõ.

Cần backup dữ liệu thử theo điều kiện lab. Với ứng dụng thật, dùng cơ chế nhất quán phù hợp; một bản chép database đang thay đổi chưa đủ làm backup tốt.

Không xem snapshot cùng storage là bảo vệ trước mọi lỗi. Nó có cơ chế dung lượng riêng và có thể cùng phạm vi sự cố với nguồn.

### 6.2. Nơi giữ log ở ngoài LV đang mở rộng

```bash
umask 077
report_dir=$(mktemp -d /var/tmp/lv-grow.XXXXXX)
printf 'Bao cao: %s\n' "$report_dir"
findmnt --target "$report_dir" -o SOURCE,TARGET,FSTYPE
```

Chỉ tiếp tục nếu mktemp thành công và report_dir không nằm trên LV mục tiêu. Nếu /var/tmp thuộc nguồn đó, chọn nơi khác đã được xác minh trước khi ghi báo cáo.

Lưu metadata riêng của đúng VG, không backup toàn bộ VG vì bỏ đối số:

```bash
metadata_before="$report_dir/vg.before.conf"
test ! -e "$metadata_before"
sudo vgcfgbackup --file "$metadata_before" "$vg_name"
sudo ls -l -- "$metadata_before"
sudo sha256sum "$metadata_before"
```

Chỉ chạy khi đích chưa tồn tại, giữ bản trước với tên riêng. Kiểm tra lệnh backup thực sự thành công. Không tắt tự động backup/archive metadata của LVM trong bài.

Bản report trên cùng VM có ích để đối chiếu nhưng không thay bản độc lập khi phạm vi sự cố gồm mất VM/ổ.

### 6.3. Kiểm tra điều kiện vận hành

Trước grow, xác nhận:

1. Đúng LV/VG thử, segtype linear, filesystem ext4 trực tiếp.
2. Kích thước hiện tại đúng 1 GiB và mục tiêu được thống nhất là 2 GiB.
3. VG free đủ và phần dự trữ đã tính.
4. Không có cảnh báo PV missing, partial LV, I/O error hoặc filesystem chuyển read-only.
5. Không có thay đổi allocation/resize khác đang chạy cùng nguồn/VG.
6. Backup và console/phương án phục hồi phù hợp.
7. Có thời gian theo dõi, tải không gồm ứng dụng thật trong lab.

Online grow nghĩa là thao tác được hỗ trợ khi mount; không có nghĩa không cần bảo trì, backup hoặc quan sát. Bài không chạy e2fsck trên filesystem đang mount để “chuẩn bị online”; checker offline có điều kiện riêng.

## 7. Ghi baseline của nguồn và dữ liệu thử

### 7.1. Số đo trước

Lưu thông tin trước thay đổi ở report_dir:

```bash
sudo lvs --units b --nosuffix   -o lv_path,lv_uuid,lv_size,lv_attr,segtype "$lv_ref"   >"$report_dir/lv.before.txt"

sudo vgs --units b --nosuffix   -o vg_name,vg_uuid,vg_size,vg_free,vg_extent_size,vg_free_count "$vg_name"   >"$report_dir/vg.before.txt"

sudo blockdev --getsize64 "$lv_path"
findmnt --mountpoint "$mount_dir" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -B1 -T -- "$mount_dir"
```

Vì report_dir là thư mục mới của bài, các tên log chưa được dùng. Nếu đã thực hiện trước đó, chọn tên mới thay vì ghi đè baseline.

Ghi LV UUID và filesystem UUID riêng. Đây là hai định danh của hai lớp, không thay thế lẫn nhau. Tăng dung lượng thông thường không yêu cầu đổi chúng.

```bash
fs_uuid_before=$(sudo blkid -p -s UUID -o value "$lv_path")
lv_bytes_before=$(sudo blockdev --getsize64 "$lv_path")
printf 'FS UUID: %s\nLV bytes: %s\n' "$fs_uuid_before" "$lv_bytes_before"
test "$lv_bytes_before" -eq 1073741824
```

Nếu giá trị khác 1.073.741.824 byte, dừng để đọc lại trạng thái và mục tiêu. Không đổi thành +1G rồi tăng một nguồn chưa khớp điều kiện của bài.

### 7.2. Tạo tệp kiểm chứng mới có phạm vi

Chỉ tạo sau khi findmnt chứng minh mount_dir là đúng ext4 trên LV. Tệp thử không chứa bí mật và tên được mktemp cấp mới:

```bash
proof_file=$(sudo mktemp "$mount_dir/.lv-grow-proof.XXXXXX")
printf '%s\n' 'Du lieu kiem chung grow LV va ext4.' |
  sudo tee "$proof_file" >/dev/null

proof_hash_before=$(sudo sha256sum "$proof_file" | awk '{print $1}')
printf 'Proof: %s\nSHA256: %s\n' "$proof_file" "$proof_hash_before"
sudo cat -- "$proof_file"
```

Chỉ tiếp tục khi mktemp và ghi/đọc thành công, proof_file nằm đúng trong mount_dir và hash không rỗng. Ghi đường dẫn/hash ra bản báo cáo ngoài nguồn.

Tệp này chỉ chứng minh một nội dung đại diện của lab. Với dữ liệu thật, phải có danh sách tệp/metadata và phép kiểm tra ứng dụng phù hợp; một hash không thay kiểm tra toàn volume.

Không chown/chmod toàn bộ LV để làm được bài. Sudo được dùng cho một tệp mới có phạm vi, không đổi chính sách quyền của nguồn.

## 8. Xem trước thay đổi LVM bằng test mode

### 8.1. Test yêu cầu cấp dung lượng

Với LV vẫn đúng 1 GiB và kế hoạch còn phù hợp:

```bash
sudo lvextend --test --size 2G "$lv_ref"
test_rc=$?
printf 'lvextend test rc=%s\n' "$test_rc"
```

Đọc thông báo số extent/cỡ dự kiến và mọi cảnh báo. Bài không thêm --resizefs ở chế độ test để tránh nhầm một quy trình nhiều bước đã thật sự chạy.

--Test tắt việc ghi metadata, không đặt chỗ trước cho extent và không thực hiện một cuộc kiểm tra đầy đủ về grow filesystem thật. Thành công test không bảo đảm sau đó VG vẫn có cùng số free extent.

Theo [lvextend — test mode](https://manpages.debian.org/bookworm/lvm2/lvextend.8.en.html), các tác vụ nhiều giai đoạn còn có thể có thông báo lạ vì giai đoạn sau không đọc được một thay đổi mà test đã không ghi.

### 8.2. Chứng minh test chưa đổi nguồn

```bash
sudo lvs --units b --nosuffix -o lv_path,lv_uuid,lv_size "$lv_ref"
sudo vgs -o vg_name,vg_free_count,vg_free "$vg_name"
sudo blockdev --getsize64 "$lv_path"
df -B1 -T -- "$mount_dir"
```

Mong đợi kích thước LV vẫn 1 GiB và VG free chưa bị tiêu thụ bởi phép test. Nếu trạng thái khác baseline, có thể đã có thao tác thực hoặc tác vụ đồng thời; dừng để xác định thay vì tiếp tục trên giả định cũ.

Test là lớp bằng chứng giúp xem yêu cầu, không thay backup, quyền bảo trì, số đo hiện tại hoặc kết quả sau thao tác thật.

## 9. Cách A: mở rộng LV rồi grow ext4

Đây là quy trình thực hành chính. Cách B dùng --resizefs ở phần sau là **lựa chọn thay thế từ cùng trạng thái ban đầu**, không chạy nối tiếp để tăng thêm lần nữa.

### 9.1. Đọc lại điều kiện ngay trước khi ghi

```bash
sudo lvs --segments   -o lv_name,lv_uuid,segtype,seg_size,devices "$lv_ref"

sudo vgs -o vg_name,vg_extent_size,vg_free_count,vg_free "$vg_name"
sudo blockdev --getsize64 "$lv_path"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Xác nhận đúng LV linear, D vẫn 1 GiB, ext4 read-write và VG đủ extent. Đây cũng là mốc phát hiện thay đổi đồng thời từ người/quy trình khác.

Nếu khác mục tiêu, không “sửa nhanh” bằng force hoặc chọn lại tên gần giống. Cập nhật kế hoạch sau khi hiểu trạng thái thật.

### 9.2. Tăng đúng LV đến tổng 2 GiB

```bash
sudo lvextend --size 2G "$lv_ref"
lvextend_rc=$?
printf 'lvextend rc=%s\n' "$lvextend_rc"
```

Lệnh này không có --resizefs nên mục tiêu của nó là lớp LV. Không thêm --yes hoặc --force để bỏ thông báo. Đọc đầu ra về số extent, kích thước trước/sau và metadata backup.

Nếu lệnh trả lỗi hoặc mất kết nối, **không chạy lại ngay**. Đọc trạng thái LV/kernel trước để biết đã thay đổi hay chưa; đặc biệt tránh thay lệnh tuyệt đối thành +1G rồi thử tiếp.

### 9.3. Kiểm tra LV và VG trước bước filesystem

```bash
sudo lvs --units b --nosuffix   -o lv_path,lv_uuid,lv_size,lv_attr,segtype "$lv_ref"

sudo lvs --segments -o lv_name,segtype,seg_size,devices "$lv_ref"
sudo vgs -o vg_name,vg_free_count,vg_free "$vg_name"

lv_bytes_after_extend=$(sudo blockdev --getsize64 "$lv_path")
printf 'LV sau extend: %s bytes\n' "$lv_bytes_after_extend"
test "$lv_bytes_after_extend" -eq 2147483648

lsblk -b -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS "$lv_path"
df -B1 -T -- "$mount_dir"
```

Đạt mốc LV khi báo cáo LVM và kernel đều cho 2.147.483.648 byte, LV UUID không đổi ngoài dự kiến và free extent giảm đúng lượng đã cấp trong điều kiện không có tác vụ khác.

Trong ví dụ PE 4 MiB ở phần 5, mong đợi 256 extent thêm và VG free từ 767 xuống 511. Nếu đầu ra khác, đọc số thật và nguyên nhân; không ghi số kỳ vọng vào báo cáo như kết quả.

Df ở mốc này có thể vẫn cho filesystem cỡ cũ. Điều đó phù hợp với quy trình hai bước; không cần format lại hoặc khởi động lại chỉ vì df chưa đổi.

Nếu LVM báo 2 GiB nhưng blockdev vẫn cỡ cũ, dừng ở lớp device/kernel và xử lý môi trường. Chưa gọi grow với giả định D đã đủ.

### 9.4. Grow ext4 trên đúng block device

Chỉ sau khi D đạt, filesystem vẫn đúng UUID/ext4 và không có lỗi nguồn:

```bash
sudo resize2fs "$lv_path"
resize_rc=$?
printf 'resize2fs rc=%s\n' "$resize_rc"
```

Không truyền kích thước để công cụ dùng phạm vi có sẵn của device theo khả năng được hỗ trợ. Đối số là **block device chứa ext4**, không phải mountpoint, VG hoặc PV.

Ext4 có thể grow khi đang mount nếu kernel và feature hỗ trợ; trường hợp không hỗ trợ cần quy trình offline riêng. Khả năng này và việc resize2fs không tự thay lớp chứa được mô tả trong [resize2fs](https://manpages.debian.org/bookworm/e2fsprogs/resize2fs.8.en.html).

Đọc thông báo online resize và số block mới. Không thêm -f để vượt kiểm tra. Nếu resize2fs yêu cầu kiểm tra offline hoặc báo feature không hỗ trợ, giữ LV lớn, ghi trạng thái và lập kế hoạch phù hợp; không chạy e2fsck trên mount hiện tại.

### 9.5. Kiểm tra filesystem và dữ liệu ngay sau grow

```bash
findmnt --mountpoint "$mount_dir" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -B1 -T -- "$mount_dir"
df -i -- "$mount_dir"

fs_uuid_after=$(sudo blkid -p -s UUID -o value "$lv_path")
proof_hash_after=$(sudo sha256sum "$proof_file" | awk '{print $1}')

printf 'UUID truoc: %s\nUUID sau:   %s\n' "$fs_uuid_before" "$fs_uuid_after"
printf 'Hash truoc: %s\nHash sau:   %s\n' "$proof_hash_before" "$proof_hash_after"

test "$fs_uuid_after" = "$fs_uuid_before"
test "$proof_hash_after" = "$proof_hash_before"
```

Đạt khi source/major:minor đúng, filesystem size tăng phù hợp, UUID giữ nguyên theo dự kiến và tệp đọc khớp. Không chỉ nhìn Use% giảm: phần trăm có thể đổi do nhiều nguyên nhân.

Inode total có thể thay đổi theo cấu trúc grow; không yêu cầu nó tăng theo một tỷ lệ tùy ý khi chưa biết layout. Ghi dữ liệu thực.

Không cần tạo một tệp đủ lớn để lấp phần mới. Workload ghi kiểm chứng thêm chỉ nên là tệp nhỏ có phạm vi và còn dung lượng, không là benchmark toàn LV.

## 10. Cách B: yêu cầu LV và filesystem bằng --resizefs

### 10.1. Lựa chọn thay thế, không phải bước tiếp của cách A

Nếu lab còn đúng trạng thái ban đầu 1 GiB, helper và filesystem phù hợp, có thể chọn:

```bash
# Chi chon thay cho cach A, tu baseline 1 GiB da xac nhan.
sudo lvextend --resizefs --size 2G "$lv_ref"
combined_rc=$?
printf 'lvextend --resizefs rc=%s\n' "$combined_rc"
```

Không chạy thêm lệnh này sau khi cách A đã hoàn thành như một phép thử thứ hai. Nếu muốn so sánh hai cách, dùng hai lab độc lập hoặc phục hồi baseline theo kế hoạch riêng; không thu nhỏ nguồn đang mở rộng chỉ để “đặt lại”.

Trên nền LVM2 của Ubuntu 24.04, --resizefs liên hệ tới helper như fsadm theo khả năng được cung cấp. Fsadm hỗ trợ một số filesystem và có thể phối hợp kiểm tra/resize; không coi đây là cơ chế chung cho mọi kiểu. Xem [fsadm Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/fsadm.8.html).

### 10.2. Đọc toàn bộ đầu ra của từng giai đoạn

Cần phân biệt:

- Phần metadata/activation LV có thành công không?
- Kernel thấy kích thước mới chưa?
- Helper nào đã được gọi và công cụ có tồn tại không?
- Filesystem có thực sự tăng hay báo không hỗ trợ/không tìm được mount?
- Có yêu cầu unmount hoặc điều kiện không phù hợp không?

Không thêm --nofsck, --force, --nolocking hoặc --noudevsync để làm một lần chạy báo thành công. Các lựa chọn đó thay điều kiện kiểm tra/phối hợp, không giải quyết thiếu hiểu biết về lỗi.

Không coi tổ hợp này là giao dịch nguyên tử bảo đảm mọi lớp tự quay về cũ nếu giai đoạn sau lỗi. Khi lỗi phải đọc D và F thật. Có thể LV đã lớn nhưng filesystem chưa tăng; đó là lý do không được chạy lại lượng tương đối hoặc giảm LV để hoàn tác.

### 10.3. Nghiệm thu giống cách A

Dù dùng --resizefs, vẫn đọc lvs, vgs, blockdev, findmnt, df và hash/UUID như quy trình hai bước. Helper thành công chưa thay bằng chứng mount đúng nguồn hoặc dữ liệu vẫn đọc được.

Một dòng đầu “Logical volume successfully resized” chưa đủ để bỏ các dòng lỗi helper phía sau. Ngược lại, một mã lỗi cuối chưa cho phép suy ra mọi giai đoạn đều chưa tác động.

## 11. Nếu LV đã lớn mà filesystem chưa tăng

### 11.1. Giữ nguyên lớp chứa đã tăng

Đây là trạng thái thường có thể tiếp tục xử lý có phạm vi, nếu nguồn lành mạnh và F vẫn nằm trong D. Phần cuối LV chưa được filesystem dùng không tự là mất dữ liệu.

Không chạy lvreduce để “trả về như trước”, không restore metadata VG cũ trên nguồn đang dùng và không format lại LV. Sau một lần grow filesystem, block/metadata có thể đã nằm trong vùng mới; giảm D không có kiểm chứng có thể cắt dữ liệu.

### 11.2. Chẩn đoán theo thứ tự

1. Đọc lvs và blockdev để xác định D thật.
2. Đọc findmnt để biết nguồn/mount/kiểu/trạng thái thực.
3. Đọc log của helper/resize và phiên bản công cụ.
4. Xác định filesystem có hỗ trợ grow trong trạng thái hiện tại không.
5. Nếu ext4 trực tiếp, nguồn lành và đủ điều kiện online, chỉ gọi resize2fs trên đúng LV lớn đã xác nhận.
6. Nếu cần offline hoặc có lỗi storage, dừng và lập cửa sổ phù hợp; không ép trong phiên.

Ở bước 5 không cần cấp thêm LV nữa. Bằng chứng D đã là 2 GiB giúp tránh chạy +1G lần hai khi vấn đề thực nằm ở F.

### 11.3. Khi cần grow ext4 offline

Đây là nhánh riêng nếu cấu hình không hỗ trợ online hoặc quy trình môi trường yêu cầu:

- Dừng người dùng nguồn và các phụ thuộc.
- Unmount bình thường, xác minh mọi mount/bind/namespace liên quan không còn dùng nguồn.
- Chạy checker ext4 offline theo kế hoạch, đọc mã và xử lý lỗi trước.
- Grow bằng resize2fs trên LV đã đủ D.
- Kiểm tra lại offline, mount đúng nguồn và đối chiếu dữ liệu.

Read-only mount, sync hoặc lazy unmount không thay điều kiện offline. Bài không yêu cầu chuyển root vào recovery vì nguồn phụ đã được chọn.

Không biến “helper muốn fsck” thành lệnh fsck -y chạy lên nguồn đang mount. Nếu điều kiện chưa đạt, giữ trạng thái và hoàn thành kế hoạch bảo trì trước.

## 12. XFS hoặc Btrfs bên trong LV: công cụ filesystem khác

### 12.1. XFS

Chỉ áp dụng khi đã xác minh filesystem trực tiếp là XFS và kế hoạch LV phù hợp. Sau khi LV/kernel đã có D mới, XFS thường grow khi đang mount:

```bash
xfs_mount='<MOUNTPOINT_XFS_THAT_DA_XAC_NHAN>'
findmnt --mountpoint "$xfs_mount" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
xfs_info "$xfs_mount"

# Thao tac grow chi sau khi da xac minh nguon va D moi.
sudo xfs_growfs -d "$xfs_mount"
xfs_resize_rc=$?
printf 'xfs_growfs rc=%s\n' "$xfs_resize_rc"
```

Xfs_growfs dùng mountpoint thật trong mẫu này, khác resize2fs nhận device. -d grow phần data đến phạm vi có thể dùng; layout external log/realtime có điều kiện riêng. Xem [xfs_growfs](https://manpages.debian.org/bookworm/xfsprogs/xfs_growfs.8.en.html).

Không unmount XFS rồi áp lệnh ext4. Không chọn --resizefs trên một phiên bản/cấu hình mà helper không hỗ trợ theo cách bạn cần.

### 12.2. Btrfs

Không suy helper fsadm trong nền bài hỗ trợ Btrfs vì btrfs-progs đã cài. Với Btrfs, đọc profile/thành viên và devid, rồi dùng cơ chế filesystem riêng.

Mẫu sau chỉ minh họa nhánh đã xác minh đúng thành viên là LV được tăng:

```bash
btrfs_mount='<MOUNTPOINT_BTRFS_DA_XAC_NHAN>'
sudo btrfs filesystem show --raw "$btrfs_mount"
sudo btrfs filesystem usage -b "$btrfs_mount"

btrfs_devid='<DEVID_CUA_THANH_VIEN_LV_DA_XAC_NHAN>'
sudo btrfs filesystem resize "${btrfs_devid}:max" "$btrfs_mount"
```

Max ở đây cho devid chỉ định sử dụng phạm vi device hiện có. Nó không mở rộng mọi LV/VG hoặc mọi thành viên, không tự cấp dung lượng ngoài filesystem. Devid không phải số thứ tự phân vùng. Xem [btrfs filesystem resize](https://btrfs.readthedocs.io/en/latest/btrfs-filesystem.html).

Nguồn nhiều thiết bị cần kế hoạch toàn filesystem, không thay ext4 trong bài bằng một cây Btrfs bất kỳ rồi chạy mẫu.

### 12.3. Kiểu khác hoặc không nhận diện

FAT/exFAT, swap, raw database device, PV lồng hoặc nguồn mã hóa không dùng resize2fs theo tên LV. Chỉ mở rộng lớp chứa chưa xác định không chứng minh ứng dụng/định dạng bên trong sẽ dùng phần mới.

Dừng và chọn quy trình hỗ trợ đúng loại. Không gọi mkfs như một bước “đánh thức” filesystem sau lvextend.

## 13. Những bố trí không thuộc phép thực hành linear đơn giản

### 13.1. Thin LV: dung lượng logic khác dung lượng pool

Trong thin provisioning, kích thước LV là dung lượng logic có thể lớn hơn phần storage vật lý đang cấp. Thin LV dùng block từ thin pool khi ghi, khác LV thick cấp extent từ VG theo mô hình bài.

Cần đọc riêng kích thước/thống kê pool, data percent, metadata percent, policy autoextend và phần VG có thể cấp cho pool. Mở rộng virtual size của thin LV không tự tạo thêm data/metadata capacity cho pool.

Ví dụ phân tích độc lập: thin pool có 40 GiB physical data; một thin LV được trình bày 100 GiB. Tăng virtual LV lên 120 GiB không làm pool thành 60 GiB hoặc 120 GiB. Nếu pool gần đầy, khả năng ghi vẫn cần được xử lý ở lớp pool theo kế hoạch.

Không dùng công thức “LV thêm 1 GiB nên VG free giảm đúng 1 GiB” của thick linear cho mọi thin LV. Đặc điểm phân bổ được giải thích trong [lvmthin](https://man7.org/linux/man-pages/man7/lvmthin.7.html).

Bài không sửa pool metadata, bật autoextend hoặc overcommit. Khi phát hiện thin, chuyển sang kế hoạch thin phù hợp thay vì chạy lệnh lab.

### 13.2. Snapshot LV không phải dung lượng filesystem gốc

Một classic snapshot có vùng COW lưu thay đổi theo cơ chế của nó. Tăng vùng COW snapshot không đồng nghĩa filesystem của origin được tăng.

Origin, snapshot, thin snapshot và pool có những quan hệ khác nhau. Cột origin/pool_lv/segtype giúp nhận diện; đừng chọn LV internal theo kích thước giống nhu cầu rồi grow.

Snapshot có thể hỗ trợ một kế hoạch bảo trì nhưng không tự là backup độc lập và không làm grow có khả năng rollback an toàn bằng một lệnh. Cần biết dung lượng, điểm nhất quán và cách restore thật.

### 13.3. Striped/RAID LV cần đủ phân bổ đúng nơi

Với một LV có nhiều stripe hoặc bản dự phòng, tăng dung lượng logic có thể đòi lượng extent vật lý và phân bố trên PV khác ví dụ linear.

Nếu báo không thể cấp theo policy, chưa được phép đổi policy, giảm số bản dự phòng hoặc đưa thêm PV chưa xác định. Một hệ thống degraded/partial cần xử lý sức khỏe trước bài mở rộng.

LVM RAID và RAID phần mềm MD cũng là các lớp khác nhau; không dùng lvextend để tự tăng một array MD phía ngoài hoặc đổi mức RAID.

### 13.4. LUKS ở trước hoặc sau LVM

Hai bố trí sau có trình tự grow khác:

```text
A: nguon ma hoa → mapping mo khoa → PV/VG → LV → filesystem
B: PV/VG → LV → mapping ma hoa → filesystem
```

Trong A, mở rộng LV bằng free extent VG hiện có có thể không cần thay mapping bên ngoài nếu phần cần thiết đã nằm trong phạm vi VG. Trong B, sau LV tăng có thể còn phải cập nhật mapping bên trong trước khi filesystem nhìn thấy D mới.

Không đoán bằng tên /dev/mapper; cả LVM và dm-crypt đều có thể xuất hiện trong cùng cây. Nhận diện TYPE, cấu hình và các lớp thực trước.

Bài cố ý yêu cầu ext4 trực tiếp trên LV để tránh tự mở rộng nhiệm vụ sang thay cấu hình mã hóa. Không chạy resize2fs lên LV đang chứa crypto_LUKS.

### 13.5. Shared VG và cluster

Một VG được nhiều host phối hợp quản lý có cơ chế locking/ownership riêng. Lệnh đơn giản trên một VM không là quy trình quản trị cluster.

Nếu phát hiện shared/foreign VG, locking chưa rõ hoặc LV dùng bởi host khác, dừng. Không thêm --nolocking hoặc bỏ cảnh báo để giành quyền thay metadata.

## 14. Kiểm tra kết quả theo từng lớp bằng chứng

### 14.1. Lớp LVM

Cần chứng minh:

- Đúng LV UUID/VG UUID đã được chọn.
- Kích thước LV thực đạt mục tiêu.
- Segment type, devices và trạng thái không có thay đổi ngoài kế hoạch.
- VG free giảm phù hợp allocation, vẫn giữ dự trữ.
- Không có cảnh báo missing/partial hoặc metadata failure mới.

Một bảng đơn giản cho ví dụ PE 4 MiB:

| Chỉ số | Trước | Sau hoàn tất | Nguồn quan sát |
|---|---:|---:|---|
| LV size | 1.024 MiB | 2.048 MiB | Lvs và blockdev. |
| LV extent | 256 | 512 | Kích thước và PE/lvdisplay nếu dùng. |
| VG free extent | 767 | 511 | Vgs trong VG thử không có cấp phát khác. |
| VG free | 3.068 MiB | 2.044 MiB | Quy đổi từ extent thật. |
| LV UUID | Giá trị trước | Giữ nguyên theo dự kiến | Lvs. |

Các số chỉ hợp lệ nếu dữ kiện thực khớp ví dụ. Nếu VG có thay đổi khác trong lúc bảo trì, không ép kết quả về bảng; cần giải thích được mọi allocation trước khi kết luận.

### 14.2. Lớp kernel và filesystem

Lvs mô tả metadata LVM; blockdev/lsblk bổ sung điều kernel đang trình bày. Df bổ sung dung lượng filesystem đang mount. Cần có cả các lớp này.

Nếu ext4 không dùng hết LV từ trước, phần dung lượng F tăng có thể không bằng đúng số byte vừa thêm D. Đó là lý do lưu baseline thay vì chỉ so một giá trị tổng mới.

Muốn đối chiếu geometry ext4 chính xác bằng dumpe2fs, tốt hơn dùng nguồn offline trong một bước bảo trì riêng; đầu ra lúc mount có thể cũ/chưa nhất quán. Bài không unmount chỉ để ép mọi phép đo online thành một con số tuyệt đối.

Không chạy checker offline như e2fsck lên mounted source để bổ sung bằng chứng “sạch”. Online grow thành công và kiểm tra cấu trúc offline là những hoạt động có điều kiện khác nhau.

### 14.3. Lớp mount và dữ liệu

Cần xác minh source/target/type/options/UUID. Một target vẫn tồn tại hoặc df --target một thư mục trả về filesystem cha không đủ chứng minh đúng volume.

Kiểm tra dữ liệu gồm nội dung đại diện, hash tin cậy và các thuộc tính cần giữ. Với ứng dụng thật, còn cần kiểm tra đọc/ghi bằng tài khoản ứng dụng, tính nhất quán và chức năng nghiệp vụ.

Một lệnh sudo cat đọc được tệp không chứng minh tài khoản service có quyền đúng. Bài chỉ tạo tệp proof cho cơ chế grow, không thiết kế quyền dịch vụ.

### 14.4. Giới hạn sau hoàn tất

Một phép grow thành công chưa chứng minh:

- Backup có thể restore sau mất toàn bộ VG.
- Tất cả ứng dụng được kiểm thử.
- Hiệu năng cải thiện.
- Root/boot được kiểm tra sau reboot.
- Storage phía dưới khỏe mạnh trong mọi tình huống.
- Quota của người dùng đã được tăng theo nhu cầu.

Tăng filesystem có thể thêm tổng capacity nhưng user vẫn bị quota chặn. Nếu mục tiêu là giải lỗi ghi của một user, đọc quota và giới hạn ứng dụng riêng.

## 15. Lưu metadata sau và cập nhật hồ sơ vận hành

Sau khi cả D/F và dữ liệu đã đạt:

```bash
metadata_after="$report_dir/vg.after.conf"
test ! -e "$metadata_after"
sudo vgcfgbackup --file "$metadata_after" "$vg_name"
sudo sha256sum "$metadata_after"

sudo lvs --units b --nosuffix   -o lv_path,lv_uuid,lv_size,lv_attr,segtype "$lv_ref"   >"$report_dir/lv.after.txt"

sudo vgs --units b --nosuffix   -o vg_name,vg_uuid,vg_size,vg_free,vg_extent_size,vg_free_count "$vg_name"   >"$report_dir/vg.after.txt"
```

Chỉ tạo bản after khi đích chưa tồn tại; giữ bản before riêng. Metadata sau không thay backup nội dung sau thay đổi, nhưng giúp hồ sơ phản ánh bố trí hiện tại.

Thông thường grow giữ filesystem UUID và mountpoint nên không cần chỉnh fstab chỉ để dung lượng mới có hiệu lực. Nếu thấy định danh thay đổi ngoài dự kiến, xác minh nguyên nhân; không sửa fstab để che việc đã thao tác nhầm nguồn.

Không cần reboot để kết luận một online grow đã đạt phạm vi hiện tại. Nếu môi trường có kế hoạch kiểm tra sau boot, báo đó là phép thử riêng; không viết đã đạt khi chưa thực hiện.

Cập nhật tài liệu dung lượng, phần dự trữ còn lại, cảnh báo và kế hoạch tăng trưởng. Một LV vừa tăng không phải lý do bỏ điều tra nguồn tăng log/dữ liệu nếu sự gia tăng đó bất thường.

## 16. Xử lý lỗi mà không làm phạm vi lớn hơn

| Quan sát | Điều cần phân biệt | Bước tiếp theo |
|---|---|---|
| Không tìm thấy VG/LV | Sai tên, devices filter, host/namespace khác hoặc metadata không có. | Đọc inventory và hồ sơ; không tạo LV/PV mới trùng tên. |
| LV path không phải block device | Chưa active, đường dẫn sai hoặc trạng thái mapping có vấn đề. | Xác định nguyên nhân; không ghép /dev/mapper bằng đoán. |
| VG free không đủ | Chưa có capacity hoặc số extent/policy không đáp ứng. | Dừng nhánh grow; lập nhiệm vụ mở rộng VG/cấp lại kế hoạch. |
| Free đủ nhưng allocation thất bại | Policy, PV constraint hoặc LV không phải linear đơn giản. | Đọc segments/devices; chưa đổi policy/force. |
| Test thành công nhưng chạy thật không đạt | Test không đặt chỗ, điều kiện đã đổi hoặc lỗi tác động thật. | Đọc trạng thái và log hiện tại trước khi thử lại. |
| Lvextend trả lỗi nhưng LV đã 2 GiB | Có giai đoạn đã thay đổi. | Giữ D, xác định lỗi còn lại; không dùng +1G lần nữa. |
| Lvs đã lớn, blockdev còn cũ | Metadata/mapping/kernel chưa đồng bộ như dự kiến. | Dừng ở lớp device, xử lý phù hợp môi trường. |
| LV 2 GiB, df vẫn cỡ cũ | Filesystem chưa grow hoặc đang đo mount khác. | Xác minh source/type rồi dùng công cụ đúng lớp. |
| Resize2fs báo not ext filesystem/bad magic | Nhầm lớp, nhầm kiểu hoặc nguồn hỏng. | Đọc blkid/cây thiết bị; không mkfs để “sửa”. |
| Helper thiếu/không hỗ trợ | Gói/công cụ/filesystem không phù hợp --resizefs. | Dùng kế hoạch hai bước đúng loại sau khi đã đọc D thật. |
| Ext4 grow yêu cầu offline | Điều kiện online chưa đáp ứng. | Cửa sổ unmount/check/grow riêng, không ép trên mount. |
| Filesystem grow đạt nhưng user vẫn hết chỗ | Quota, inode, metadata hoặc ứng dụng giới hạn. | Đọc lớp giới hạn đúng; không tự cấp hết VG. |
| I/O error hoặc partial LV | Sức khỏe storage/metadata có sự cố. | Bảo toàn dữ liệu và xử lý sự cố trước mở rộng tiếp. |
| Mất SSH khi đang chạy | Không rõ tiến trình/kết quả hiện tại. | Vào console, đọc process/state/log; chưa chạy trùng. |

Không dùng việc “chưa đạt df như mong đợi” để kích hoạt lvreduce, vgcfgrestore, pvcreate hoặc mkfs. Những lệnh đó không là bước sửa lỗi chung của quy trình mở rộng.

Nếu bất thường liên quan dữ liệu quan trọng, dừng ghi ứng dụng theo kế hoạch và bảo toàn bằng chứng. Một trạng thái được mô tả rõ giúp phục hồi hơn một chuỗi thao tác ép không lưu kết quả.

## 17. Kết thúc lab mà không thu nhỏ để hoàn tác

Grow không có một thao tác đảo ngược miễn phí. Sau khi filesystem đã dùng vùng mới, giảm LV trở lại có thể cắt block được cấp phát.

Kết thúc bài bằng:

1. Ghi LV/filesystem/VG free cuối cùng.
2. Giữ metadata before/after, log và bằng chứng dữ liệu theo quy định lab.
3. Ghi rõ nguồn vẫn mount hay đã unmount theo kế hoạch.
4. Chỉ bỏ tệp proof mới do bài tạo nếu không còn cần, sau khi xác minh đúng đường dẫn và source.
5. Không xóa LV/VG/PV hoặc thu nhỏ volume như bước dọn mặc định.

Nếu cần hoàn trả môi trường học tập, dùng phương án tạo lại/restore lab đã thống nhất trước, sau khi chắc không có dữ liệu khác. Đừng áp một bài shrink lên nguồn đang dùng chỉ để đưa thông số về baseline.

Metadata backup trước không tái tạo phần nội dung bị cắt hoặc mất. Restore metadata là tác vụ phục hồi có điều kiện, không phải công cụ undo một lần grow mà filesystem đã tham gia.

## 18. Mẫu báo cáo thực hành

```text
Bối cảnh:
- Ubuntu/kernel/LVM2/filesystem tools:
- Phạm vi LV thử và trạng thái không có workload thật:
- Backup dữ liệu và đường phục hồi:
- Nơi giữ báo cáo ngoài LV:

Nhận diện:
- VG name/UUID:
- LV name/path/UUID:
- Segtype, pool/origin và các PV:
- Filesystem type/UUID:
- Mountpoint, source và major:minor:

Kế hoạch:
- LV trước, mục tiêu tuyệt đối và đơn vị:
- PE size, extent cần thêm:
- VG free trước và dự kiến sau:
- Cách A hay cách B, lý do:
- Điều kiện online/offline:

Thực hiện:
- Metadata before:
- Test mode, mã và giới hạn:
- Lệnh tác động, mã và đầu ra:
- D sau theo lvs/blockdev:
- F sau theo công cụ filesystem/df:
- Nếu lỗi: giai đoạn nào đã đổi, bước nào chưa đổi:

Nghiệm thu:
- Mount/UUID trước và sau:
- Hash/tệp/metadata đã đối chiếu:
- Kiểm tra ứng dụng nếu có:
- VG free và segment cuối:
- Metadata after:
- Phần chưa thử, đặc biệt reboot/restore:

Kết thúc:
- Trạng thái mount:
- Dữ liệu proof còn giữ hay đã bỏ:
- Phần dự trữ và hồ sơ capacity đã cập nhật:
- Lỗi còn lại hoặc bước tiếp có chủ sở hữu:
```

Ví dụ kết luận phù hợp:

> LV thử linear đã tăng từ 1 GiB lên 2 GiB theo lvs và blockdev. Ext4 trên đúng mountpoint đã grow; UUID và hash tệp proof khớp baseline. VG free giảm theo lượng extent đã cấp trong VG thử không có tác vụ đồng thời. Chưa thực hiện reboot hoặc restore backup; hai phép đó không được ghi là đã đạt.

Nếu chỉ LV đã tăng còn filesystem chưa grow, báo **hoàn tất lớp LV, chưa hoàn tất mục tiêu filesystem**. Không dùng một câu “resize thành công” để che trạng thái trung gian.

## 19. Bài tập tự thực hiện

Các câu sau là tình huống phân tích độc lập, không là kích thước để áp lên nguồn của bạn.

1. VG có PE 4 MiB, LV hiện 256 extent và mục tiêu 512 extent. Tính dung lượng LV trước/sau và số extent phải cấp.
2. VG free trước 767 extent và không có allocation khác. Sau bài còn bao nhiêu extent/MiB? Vì sao không giả định một đĩa danh nghĩa 4 GiB luôn cho đúng 1.024 PE dùng được?
3. So sánh -L 2G và -L +1G khi LV đang 1 GiB. Nếu gọi lại +1G sau khi lần đầu đã đạt 2 GiB thì điều gì có thể xảy ra?
4. Lvs/blockdev cho LV 2 GiB nhưng df của ext4 vẫn cỡ 1 GiB. Đây có nhất thiết là mất dữ liệu không? Cần kiểm tra và làm gì tiếp?
5. Bạn muốn dùng +100%FREE vì VG còn nhiều chỗ. Rủi ro quản trị khác với mục tiêu 2G là gì?
6. Vgcfgbackup đã tạo một file trước thay đổi. File đó có khôi phục được mọi tệp khi dữ liệu LV bị ghi đè không?
7. Lvextend --test thành công. Vì sao chưa được nói extent đã được giữ chỗ và ext4 đã thử grow?
8. Lvextend --resizefs trả lỗi ở helper; đọc lại cho thấy LV đã 2 GiB. Có nên chạy lvextend -L +1G thêm lần nữa không?
9. Filesystem trực tiếp trên LV là XFS. Công cụ grow filesystem dùng trong mẫu nên nhận LV device hay mountpoint theo cách bài đã chọn? XFS có cần mount trong quy trình grow thông thường không?
10. Lvs cho thấy thin LV và một pool gần đầy. Vì sao tăng virtual LV size không tự giải quyết dung lượng physical pool?
11. LV chứa crypto_LUKS, filesystem ở mapping bên trong. Có được chạy resize2fs trực tiếp lên LV đó không?
12. Sau grow, hash tệp proof khớp. Có thể tuyên bố mọi ứng dụng và backup/restore đã được kiểm chứng chưa?
13. Bạn muốn dùng lvreduce hoặc restore metadata before để dọn lab về 1 GiB. Vì sao đó không là bước hoàn tác mặc định an toàn?
14. Df báo nhiều chỗ trống nhưng user vẫn gặp quota exceeded. Có nên tiếp tục tăng LV để hết lỗi không?

## 20. Gợi ý tự đối chiếu

1. 256 × 4 = 1.024 MiB = 1 GiB; 512 × 4 = 2.048 MiB = 2 GiB. Cần thêm 256 extent = 1 GiB.
2. Còn 767 - 256 = 511 extent, tức 2.044 MiB. PV/VG có metadata/alignment và số dùng được phải lấy từ báo cáo thật, không từ dung lượng đĩa quảng cáo.
3. Từ 1 GiB, cả hai có thể đưa đến 2 GiB theo điều kiện bài. Gọi lại +1G có thể tăng tới 3 GiB; mục tiêu tuyệt đối và lượng cộng có ý nghĩa khác, nên đọc trạng thái trước khi lặp.
4. Không nhất thiết; D lớn hơn F có thể là mốc trung gian hợp lệ. Xác minh mount/source/type và lỗi, rồi grow ext4 đúng device nếu điều kiện phù hợp. Không format hoặc giảm LV.
5. Có thể lấy hết phần dự trữ và ảnh hưởng kế hoạch capacity của VG/nguồn khác. Một mục tiêu học cụ thể không cần cấp toàn free; allocation policy/phạm vi vẫn phải được hiểu.
6. Không. Nó giữ metadata cấu hình VG/LV, không chứa nội dung filesystem hoặc nghiệp vụ. Cần backup dữ liệu độc lập phù hợp.
7. Test không ghi metadata và không đặt chỗ. Nó không thực hiện đầy đủ helper/filesystem thật; trạng thái free hoặc môi trường có thể đổi trước lần chạy thực.
8. Không. Cần giữ D đã tăng, đọc lỗi helper và dùng bước filesystem đúng loại sau khi điều kiện đạt. Chạy lượng cộng lại có thể cấp thêm ngoài mục tiêu.
9. Mẫu dùng mountpoint XFS thật với xfs_growfs -d; XFS cần đang mount cho grow thông thường đó. Không dùng resize2fs hoặc áp điều kiện ext4 shrink.
10. Thin LV là dung lượng logic; data/metadata physical nằm trong pool có giới hạn riêng. Tăng virtual size không tự tăng pool hoặc cấp thêm tài nguyên vật lý.
11. Không. LV đang chứa container mã hóa; cần nhận diện mapping/stack và kế hoạch các lớp riêng. Resize2fs chỉ áp lên block device thực chứa ext4 phù hợp.
12. Chưa. Hash là bằng chứng giới hạn của tệp được đối chiếu; ứng dụng, metadata khác, restore và reboot cần phép thử riêng theo mục tiêu.
13. Filesystem có thể đã đặt block/metadata trong vùng mới. Giảm D hoặc phục hồi geometry cũ không tự di chuyển dữ liệu lại; có thể cắt mất nội dung. Reset lab phải theo phương án riêng.
14. Không mặc định. Capacity tổng và quota là hai giới hạn khác nhau; cần đọc quota, policy và nhu cầu user trước quyết định.

## 21. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Nhận diện chính xác LV/VG và filesystem trực tiếp bên trong.
- Tính extent, mục tiêu và phần dự trữ bằng dữ kiện thực.
- Phân biệt baseline, test và thay đổi ghi thật.
- Thực hiện một trong hai cách grow được hỗ trợ, không chạy nối tiếp như hai lần cấp phát.
- Chứng minh D và F đều đạt mục tiêu, mount đúng nguồn và dữ liệu đại diện khớp.
- Xử lý kết quả từng phần bằng quan sát trước, không shrink/format để undo.
- Nhận ra thin/RAID/snapshot/mã hóa không thuộc giả định linear đơn giản.
- Giữ báo cáo, metadata trước/sau và giới hạn kiểm chứng rõ ràng.

Kết quả cần đạt là LV và filesystem cùng cung cấp dung lượng mới đúng kế hoạch, với dữ liệu đã được đối chiếu và phần dự trữ còn lại được ghi nhận.
