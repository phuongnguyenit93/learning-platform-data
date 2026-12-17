# Snapshot LVM, mục đích sử dụng và giới hạn về tính nhất quán

## 1. Mục tiêu và phạm vi thực hành

Snapshot LVM cung cấp một góc nhìn dữ liệu của logical volume tại một thời điểm theo cơ chế lưu trữ được dùng. Nó có ích khi cần một nguồn ổn định để đọc, sao lưu hoặc kiểm thử, nhưng không tự bảo đảm database hay nhiều volume liên quan ở trạng thái nghiệp vụ nhất quán.

Sau bài này, bạn có thể:

- Phân biệt origin, snapshot, vùng copy-on-write và thin snapshot.
- Chọn snapshot cho một mục đích có thời hạn, có kế hoạch dung lượng.
- Giải thích khác nhau giữa nhất quán block, filesystem và ứng dụng.
- Tạo snapshot COW của một LV thử trong điều kiện nguồn đã unmount sạch.
- Đọc phiên bản dữ liệu cũ qua snapshot, trong khi origin có thay đổi mới.
- Theo dõi dung lượng, xác minh nguồn và bỏ đúng snapshot thử khi kết thúc.
- Nêu điều kiện phải có trước khi tính đến rollback bằng merge.

Môi trường là Ubuntu 24.04 LTS trong VM có console, sudo và LVM2. Cần được chuẩn bị sẵn:

- Một VG thử riêng, không chứa nguồn hệ thống hoặc dịch vụ thật.
- Một LV thick/linear khoảng 1 GiB hoặc lớn hơn, có ext4 trực tiếp và dữ liệu được phép thử.
- Origin đang mount read-write tại một điểm riêng đã xác minh.
- Có thể unmount hoàn toàn origin trong lúc tạo snapshot.
- VG đủ cấp **256 MiB COW** và còn phần dự trữ theo kế hoạch lab.
- Có backup độc lập hoặc dữ liệu thử có thể phục hồi; không có lỗi I/O, partial LV hay PV missing.
- Không có thin pool, LUKS, cache, RAID LV hoặc snapshot khác cần quản lý trong nguồn thực hành.

Bài không tạo PV/VG/origin, không format, không cố làm đầy snapshot, không merge để ghi đè origin và không thay root/boot. Nếu chưa có nguồn phù hợp, làm phần phân tích và chuẩn bị lab riêng trước; không chọn một LV hệ thống vì tiện truy cập.

Các lệnh chạy từng bước trong Bash. Placeholder phải được thay bằng định danh thật đã đối chiếu. Không ghép cả bài thành script và không chạy mọi nhánh như một chuỗi tác vụ.

## 2. Origin và snapshot nhìn cùng lịch sử như thế nào?

### 2.1. Mô hình classic COW trong bài

Origin là LV nguồn. Classic snapshot có vùng lưu thay đổi riêng gọi là COW store. Ban đầu snapshot không chép toàn bộ origin thành một bản độc lập.

Khi origin chuẩn bị ghi đè một chunk cần giữ cho snapshot, cơ chế lưu phần dữ liệu cũ thích hợp vào vùng COW. Snapshot đọc vùng chưa thay đổi từ origin và phần cần giữ cũ từ COW.

```text
                    Góc nhìn origin hiện tại
                              |
                           Origin
                              |
               Ghi mới → giữ chunk cũ cần thiết
                              |
                           COW store
                              |
          Snapshot = chunk cũ đã giữ + phần origin chưa đổi
```

Cơ chế theo chunk khác một thư mục lưu các tệp đã sửa. Nó không hiểu giao dịch bán hàng, bản ghi database hoặc ý nghĩa của một câu lệnh ứng dụng.

Nếu cho ghi vào snapshot, thay đổi đó được giữ riêng theo cơ chế snapshot, không tự cập nhật origin. Bài chỉ mount snapshot read-only để giữ góc nhìn trước làm bằng chứng.

Vai trò origin/COW và cách snapshot đọc được giải thích trong [device-mapper snapshot](https://docs.kernel.org/admin-guide/device-mapper/snapshot.html).

### 2.2. Những điều snapshot không phải

Snapshot không mặc nhiên là:

- Một bản sao đủ dữ liệu có thể tháo origin đi mà vẫn hoạt động.
- Một backup độc lập khỏi hỏng ổ/VG.
- Một bản ghi liên tục mọi thời điểm lịch sử.
- Một lần chụp RAM, cache ứng dụng hoặc kết nối mạng.
- Một giao dịch nguyên tử đồng thời trên mọi LV của máy.
- Một cam kết tự phục hồi khi COW/pool hết chỗ.

Một snapshot ở thời điểm T0 giữ góc nhìn T0 theo cơ chế đó, không tự có các cập nhật T1, T2 để chọn tùy ý. Muốn nhiều mốc cần chính sách tạo/giữ/xóa cùng khả năng dung lượng.

### 2.3. Có cùng nội dung filesystem không có cùng định danh LVM

Snapshot block-level chứa metadata filesystem giống trạng thái nguồn, nên filesystem UUID thường được chép cùng. Nhưng snapshot là một LV riêng với LV UUID/định danh LVM riêng.

Phân biệt:

| Định danh | Origin và snapshot |
|---|---|
| LV UUID | Là định danh của hai LV, phải được đọc riêng. |
| Filesystem UUID | Có thể trùng vì snapshot giữ cùng nội dung metadata. |
| Major:minor của device đang active | Khác nhau theo mapping hiện tại. |
| Mountpoint | Phải chọn riêng để không che dữ liệu gốc. |

Khi cả hai có cùng filesystem UUID, không mount bằng UUID rồi đoán đó là snapshot. Bài dùng đường device LV cụ thể và kiểm chứng major:minor/source.

Không sửa UUID origin hoặc fstab chỉ để giải sự trùng này trong diễn tập.

## 3. Mục đích phù hợp và câu hỏi đi kèm

| Mục đích | Snapshot có thể giúp | Điều phải bổ sung |
|---|---|---|
| Nguồn ổn định để backup | Đọc một góc nhìn không tiếp tục đổi theo origin. | Tính nhất quán ứng dụng, thời gian tồn tại, dung lượng và bản backup ra nơi độc lập. |
| So sánh trước/sau | Xem nội dung ở mốc đã chụp. | Ghi mốc, nguồn, hash và điều kiện tạo. |
| Kiểm thử trên bản tách nhánh | Cho phép một số thử nghiệm không sửa origin theo cơ chế hỗ trợ. | Môi trường/danh tính khác, tránh ứng dụng test kết nối dịch vụ thật, đủ capacity. |
| Quay về trước thay đổi | Có thể là thành phần của kế hoạch rollback. | Chấp nhận mất cập nhật sau mốc, nhất quán nhiều nguồn và điều kiện merge/restore. |
| Lưu lịch sử dài hạn | Có thể giữ nhiều mốc theo thiết kế. | Đánh giá hiệu năng, giới hạn, retention và backup độc lập; không mặc định giữ vô hạn. |

Một bản snapshot ngắn để đọc backup trong một giờ có yêu cầu khác snapshot giữ bảy ngày giữa workload ghi mạnh. “Tạo nhanh” không đồng nghĩa “giữ rẻ” hoặc “phục hồi đã sẵn sàng”.

Không snapshot chỉ vì trước mọi lệnh đều muốn có một nút undo. Phải biết chính xác phần dữ liệu nào được giữ và cách sử dụng nó khi sự cố xảy ra.

## 4. Ba mức nhất quán và một câu hỏi xuyên suốt

### 4.1. Góc nhìn block tại một mốc

Snapshot làm việc với trạng thái của block device theo cơ chế lưu trữ. Nó có thể giữ đúng một mốc ở nguồn đó, nhưng những gì ứng dụng chưa đưa xuống lưu trữ chưa tự được bổ sung vào mốc.

Nói “snapshot hoàn tất” là thông tin về thao tác storage. Chưa thể suy “mọi giao dịch đã được commit và mọi hàng đợi đã flush”.

### 4.2. Nhất quán filesystem và khả năng recovery

Filesystem có journal/cơ chế giao dịch riêng. Một ảnh chụp khi hệ đang hoạt động có thể cần recovery khi truy cập; một ảnh lấy sau unmount sạch có điều kiện dễ phân tích hơn.

Công cụ LVM/device-mapper có thể phối hợp với filesystem trong lúc tạo snapshot qua đường hỗ trợ, nhưng điều đó không là lời gọi backup API của ứng dụng. Không bỏ qua yêu cầu database chỉ vì filesystem mount được.

Crash-consistent thường chỉ mức có thể xử lý như trạng thái sau gián đoạn theo cơ chế liên quan; nó không có nghĩa mọi byte mới nhất hay nghiệp vụ đều đầy đủ.

### 4.3. Nhất quán ứng dụng

Ứng dụng có thể giữ dữ liệu trong RAM, đang thay nhiều tệp hoặc chia trạng thái trên nhiều nguồn. Cần biết điều gì phải flush/quiesce, dừng ghi hoặc dùng backup mode để ảnh chụp có thể được phục hồi đúng.

Ví dụ một giao dịch chuyển tiền cần cập nhật hai đối tượng. Filesystem lưu được cả hai tệp không tự chứng minh ứng dụng đã đạt trạng thái hợp lệ của giao dịch, nhất là khi bản chụp cắt giữa các bước.

Database có thể có cơ chế WAL/recovery giúp xử lý một crash-consistent image trong điều kiện được hỗ trợ. Điều này phải được xác minh với đúng database, phiên bản và bố trí; không hứa chung cho mọi ứng dụng.

### 4.4. Câu hỏi quan trọng

Thay vì hỏi “snapshot có nhất quán không?” một cách chung, hãy hỏi:

> Nhất quán ở lớp nào, trong phạm vi dữ liệu nào và phục hồi bằng thủ tục nào?

Một snapshot dùng để đọc một tệp cấu hình tĩnh có yêu cầu khác một bộ database kèm upload, queue và dịch vụ ngoài. Báo cáo phải nêu phạm vi, không dùng một từ “consistent” thay toàn bộ bằng chứng.

## 5. Sync, freeze và quiesce không thay thế lẫn nhau

### 5.1. Sync không chặn ghi mới

Sync hỗ trợ đẩy dữ liệu theo cơ chế của hệ thống, nhưng không khóa ứng dụng khỏi lần ghi tiếp theo. Nó cũng không tự yêu cầu ứng dụng flush buffer riêng hoặc hoàn tất giao dịch nghiệp vụ.

“Chạy sync rồi lvcreate” chưa là quy trình application-consistent hoàn chỉnh.

### 5.2. Filesystem freeze làm các ghi chờ

Freeze giữ trạng thái filesystem ổn định ở lớp phù hợp, có thể khiến tiến trình ghi bị chặn cho đến unfreeze. Nó không tự hiểu database đang ở backup mode hay giao dịch phân tán nào đã hoàn tất.

Với device-mapper/LVM, đường snapshot có cơ chế phối hợp filesystem được tài liệu mô tả; không nên chèn fsfreeze thủ công theo thói quen. Đặc biệt freeze root có thể chặn công cụ, log hoặc việc tạo metadata cần thiết nếu quy trình thiết kế sai. Xem [fsfreeze](https://man7.org/linux/man-pages/man8/fsfreeze.8.html).

Bài không thực hành freeze. Nếu một hệ thống dùng freeze/quiesce chuyên biệt, cần có cách đảm bảo resume/unfreeze cả khi bước snapshot lỗi, giới hạn thời gian và console/phục hồi. Không kết thúc một script lỗi rồi để filesystem hoặc ứng dụng bị giữ trạng thái đó.

### 5.3. Quiesce ứng dụng là hợp đồng riêng

Một quy trình ứng dụng có thể cần:

1. Tạm ngừng nhận ghi mới hoặc chuyển ứng dụng sang chế độ phù hợp.
2. Hoàn tất/flush trạng thái theo API hoặc tài liệu ứng dụng.
3. Giữ cửa sổ nhất quán đủ để lấy mọi nguồn liên quan.
4. Tạo snapshot và kiểm chứng thao tác storage.
5. Dù thành công hay lỗi, đưa ứng dụng về trạng thái vận hành đúng.
6. Đọc snapshot theo thủ tục recovery/backup được hỗ trợ.
7. Thử restore, không chỉ thử mở thư mục.

Nếu app không có API backup nhưng có thể dừng sạch, stop dịch vụ theo kế hoạch có thể là lựa chọn phù hợp. Dừng một process không kiểm soát chưa chắc tương đương dừng sạch toàn ứng dụng.

Trong lab, ta có dữ liệu thử rất nhỏ và unmount sạch origin khi tạo snapshot. Đây là điều kiện được thiết kế để quan sát storage, không là ví dụ backup online cho database.

## 6. Nhiều LV không tự có cùng một thời điểm

Giả sử dữ liệu ứng dụng trên LV data, WAL trên LV wal và upload trên LV files. Tạo ba snapshot tuần tự có thể cho ba mốc khác nhau.

Nếu ứng dụng vẫn ghi giữa các mốc, bản khôi phục có thể có dữ liệu mới nhưng file tham chiếu chưa có, hoặc WAL không khớp trạng thái cần. Một snapshot mỗi LV đều hợp lệ ở lớp block vẫn chưa đủ làm bộ phục hồi.

Phương án cần được hỗ trợ theo ứng dụng/storage:

- Giữ một cửa sổ quiesce bao trùm toàn tập nguồn liên quan.
- Sử dụng consistency group nếu nền tảng thực có cơ chế đáp ứng.
- Dùng backup/replication của ứng dụng để tạo bộ nhất quán.
- Tính cả dữ liệu ở ngoài host, object storage và queue nếu nghiệp vụ phụ thuộc.

Không giả định một lệnh shell chứa nhiều đối số tự tạo điểm chụp nguyên tử toàn hệ thống. Phải kiểm chứng khả năng thật, không suy từ việc các lệnh chạy gần nhau.

## 7. Classic snapshot và thin snapshot khác cách dùng capacity

### 7.1. Classic COW của bài

Lệnh tạo classic snapshot cấp một COW store có kích thước cụ thể từ VG. Phạm vi dữ liệu mà snapshot nhìn thấy là phạm vi origin, không chỉ số MiB COW được cấp.

Ví dụ origin 1 GiB và COW 256 MiB: snapshot có thể trình bày filesystem 1 GiB, nhưng không có nghĩa nó đã có một bản độc lập đủ 1 GiB. COW giữ các chunk cần theo cơ chế, cùng metadata.

Lượng dùng COW tăng theo các chunk thay đổi liên quan và cách ghi, không đơn thuần theo số byte mới mà ứng dụng báo.

### 7.2. Thin snapshot

Thin snapshot thường chia sẻ block trong thin pool; block mới được cấp khi ghi theo cơ chế thin. Không cấp một vùng COW classic riêng bằng cùng mô hình -L của bài.

Cần theo dõi data/metadata và khả năng cấp của pool. Pool đầy có phạm vi ảnh hưởng lớn hơn một snapshot classic đơn lẻ; đừng dùng Data% của một snapshot classic để giải nghĩa mọi chỉ số thin. Xem [lvmthin](https://man7.org/linux/man-pages/man7/lvmthin.7.html).

Lệnh lvcreate --snapshot trên thin origin và trên thick origin có khác biệt/khả năng khác. Tài liệu lvcreate nêu việc chỉ định size có thể tạo COW snapshot thay cho thin snapshot trong các trường hợp tương ứng; vì vậy phải nhận diện loại trước, không thêm --size theo thói quen.

Phần thực hành chỉ dùng classic COW trên origin thick đã xác minh. Không chạy lệnh mẫu lên thin origin để “cũng ra snapshot”.

### 7.3. Snapshot không là RAID

COW hoặc thin sharing không tự tạo bản dự phòng chống hỏng thiết bị. Origin và snapshot cùng VG/thiết bị có thể mất cùng lúc. RAID cũng không thay snapshot lịch sử hay backup chống xóa nhầm.

Chọn rõ phạm vi sự cố cần bảo vệ, rồi kết hợp cơ chế phù hợp. Đừng dùng từ “có snapshot” để kết luận dữ liệu đã có backup.

## 8. Tính dung lượng và thời gian sống trước khi tạo

Một mô hình dự toán classic snapshot:

```text
COW cần dự toán ≈ chunk thay đổi phân biệt trong thời gian giữ
                 + thay đổi vào snapshot nếu cho ghi
                 + metadata và headroom
```

Ghi đi ghi lại cùng một vùng không nhất thiết tăng COW như ghi vào nhiều vùng chưa từng thay kể từ lúc chụp. Ngược lại, thao tác nhỏ có thể làm phát sinh mức chunk lớn hơn số byte logic của nó.

Ví dụ dự toán độc lập: một backup cần giữ snapshot 2 giờ, workload ước tính tác động tới tối đa 3 GiB chunk phân biệt mỗi giờ. Chỉ riêng phần dự báo đã là 6 GiB; còn cần metadata, burst, biến động và thời gian khi backup chậm hơn. Không cấp 1 GiB chỉ vì origin hiện có ít tệp.

Bài dùng 256 MiB cho diễn tập vài thao tác ghi nhỏ và giữ ngắn, không phải tỷ lệ khuyến nghị cho production. Không dùng nó để bảo vệ một workload ghi lớn trong nhiều giờ.

Classic snapshot có thể mất hiệu lực nếu COW đầy. Cần cảnh báo và can thiệp **trước** ngưỡng đó; thêm chỗ sau khi đã invalid không tự tái tạo các chunk lịch sử đã không còn giữ được. Trạng thái đầy được mô tả trong [device-mapper snapshot](https://docs.kernel.org/admin-guide/device-mapper/snapshot.html).

VG free còn nhiều không tự làm snapshot tăng. Autoextend/monitoring cần đúng dịch vụ, policy và tài nguyên; bài chỉ quan sát, không giả định cơ chế đó đã được cấu hình.

## 9. Khảo sát và giữ đúng phạm vi lab

### 9.1. Inventory trước mọi thao tác tạo

```bash
cat /etc/os-release
uname -r
sudo lvm version

sudo pvs -o pv_name,pv_uuid,vg_name,pv_size,pv_free
sudo vgs -o vg_name,vg_uuid,vg_size,vg_free
sudo lvs -a -o lv_path,lv_uuid,lv_size,lv_attr,segtype,origin,pool_lv,devices

lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Đối chiếu hồ sơ lab để chọn đúng VG/origin. Lvs -a có thể hiện internal LV; không xem mọi dòng là một nguồn độc lập có thể mount.

Nếu cột khác theo phiên bản, đọc lvs -o help để chọn trường tương ứng. Phải giữ thông tin về segtype, origin/pool và thiết bị, không bỏ chúng chỉ để đầu ra ngắn hơn. Vai trò báo cáo được mô tả trong [lvs](https://manpages.debian.org/bookworm/lvm2/lvs.8.en.html).

Dừng nếu thấy thin, cache, RAID, partial hoặc quan hệ snapshot không nằm trong phạm vi nguồn thử. Không đổi kiểu LV hay bỏ locking để làm lệnh mẫu phù hợp.

### 9.2. Đặt biến bằng giá trị đã nhận diện

```bash
vg_name='<TEN_VG_THU_DA_XAC_NHAN>'
origin_name='<TEN_LV_ORIGIN_THU_DA_XAC_NHAN>'
origin_ref="$vg_name/$origin_name"
origin_path="/dev/$vg_name/$origin_name"
origin_mount='<MOUNTPOINT_EXT4_ORIGIN_THAT>'

snap_name='snap_lab_t0'
snap_ref="$vg_name/$snap_name"
snap_path="/dev/$vg_name/$snap_name"
```

Các tên trên là biến của cùng phiên Bash. Placeholder phải được thay trước khi chạy. Tên snapshot chỉ là đề xuất cho lab; phải kiểm tra nó **chưa tồn tại trong metadata VG**, không chỉ kiểm tra file device.

```bash
sudo lvs -o lv_name,lv_uuid,lv_attr,segtype,origin,pool_lv "$vg_name"
test ! -e "$snap_path"
```

Đọc lvs để xác nhận không có LV cùng snap_name, kể cả LV inactive chưa có device path. Nếu tên đã dùng, chọn tên mới chưa tồn tại và cập nhật cả snap_ref/snap_path; không xóa LV cũ để lấy tên.

Nếu LVM không đọc được VG, đó không phải bằng chứng tên còn trống. Dừng để xử lý inventory trước.

### 9.3. Chứng minh origin và mount trỏ cùng nguồn

```bash
test -b "$origin_path"
sudo lvs --segments -o lv_name,lv_uuid,segtype,seg_size,devices "$origin_ref"
sudo blkid -p "$origin_path"

origin_device_id=$(lsblk -dn -o MAJ:MIN "$origin_path")
printf 'Origin MAJ:MIN: %s\n' "$origin_device_id"
findmnt --mountpoint "$origin_mount" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Mount phải là ext4 trực tiếp trên origin, read-write và đúng major:minor/UUID. Đường /dev/VG/LV và /dev/mapper có thể là alias cùng device, nên đối chiếu định danh chứ không chỉ chuỗi hiển thị.

Không dùng findmnt --target trên một thư mục con để kết luận nó là mount riêng. Trong bài phải biết origin_mount thật; khác biệt truy vấn được giải thích trong [findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

## 10. Chuẩn bị báo cáo, metadata và phiên bản T0

### 10.1. Nơi lưu bằng chứng ở ngoài origin

```bash
umask 077
report_dir=$(mktemp -d /var/tmp/lvm-snapshot.XXXXXX)
printf 'Bao cao: %s\n' "$report_dir"
findmnt --target "$report_dir" -o SOURCE,TARGET,FSTYPE
```

Chỉ tiếp tục khi thư mục mới tạo thành công và không nằm trên origin. Nếu /var/tmp thuộc nguồn thử, chọn nơi khác đã xác minh.

Lưu metadata riêng đúng VG:

```bash
metadata_before="$report_dir/vg.before.conf"
test ! -e "$metadata_before"
sudo vgcfgbackup --file "$metadata_before" "$vg_name"
sudo sha256sum "$metadata_before"
```

Chỉ chạy khi tên file chưa tồn tại và đọc thông báo backup thành công. Vgcfgbackup giữ metadata cấu hình VG/LV, **không chứa nội dung tệp trong origin hoặc snapshot**, theo [vgcfgbackup](https://man7.org/linux/man-pages/man8/vgcfgbackup.8.html).

Giữ backup dữ liệu độc lập theo điều kiện lab. Không coi metadata backup hoặc report ở cùng VM là bảo vệ trước mất toàn bộ VM.

### 10.2. Tạo thư mục proof mới, không sửa tệp đã có

Sau khi đã xác minh mount nguồn:

```bash
proof_dir=$(sudo mktemp -d "$origin_mount/snapshot-proof.XXXXXX")
proof_name=$(basename -- "$proof_dir")
state_file="$proof_dir/state.txt"
after_file="$proof_dir/after-snapshot.txt"

printf '%s\n' 'T0: du lieu truoc snapshot.' |
  sudo tee "$state_file" >/dev/null

hash_t0=$(sudo sha256sum "$state_file" | awk '{print $1}')
printf 'Proof directory: %s\nHash T0: %s\n' "$proof_dir" "$hash_t0"
sudo cat -- "$state_file"
```

Chỉ tiếp tục khi mktemp và ghi/đọc thành công. Proof_dir phải là thư mục mới nằm trực tiếp dưới origin_mount; hash không được rỗng.

Ghi proof_name, nội dung và hash T0 vào báo cáo ngoài origin. Tệp proof không chứa passphrase hay dữ liệu riêng. Không chown/chmod toàn origin để chạy lab; sudo chỉ thao tác với thư mục mới này.

### 10.3. Unmount sạch để tạo điểm chụp dễ kiểm chứng

Dừng mọi người dùng nguồn thử, rời thư mục đó trong shell và đóng các cửa sổ/tác vụ đang giữ nó:

```bash
cd /
findmnt --mountpoint "$origin_mount" -o SOURCE,TARGET,FSTYPE,UUID
sudo umount "$origin_mount"
umount_rc=$?
printf 'umount origin rc=%s\n' "$umount_rc"
```

Chỉ tiếp tục khi unmount bình thường thành công. Nếu busy, xác định người dùng/mount con và dừng đúng phạm vi; không dùng force/lazy unmount để vượt điều kiện.

```bash
findmnt --mountpoint "$origin_mount"
findmnt --source "$origin_device_id" -o SOURCE,TARGET,FSTYPE
lsblk -o NAME,PATH,FSTYPE,UUID,MOUNTPOINTS "$origin_path"
```

Không còn mount/bind mount của nguồn trong VM đã kiểm soát. Nếu môi trường có container/namespace khác, phải xác minh chúng không dùng origin; một truy vấn trong namespace hiện tại chưa đủ cho toàn host.

Unmount sạch và giữ nguồn không bị tự mount lại là điều kiện mốc T0 của bài. Không có ứng dụng/database thật cần flush, nên không cần thủ tục quiesce nghiệp vụ bổ sung trong lab này.

Có thể kiểm tra ext4 không ghi trên nguồn đã offline:

```bash
sudo e2fsck -f -n "$origin_path"
origin_check_rc=$?
printf 'origin check rc=%s\n' "$origin_check_rc"
```

Mong đợi mã 0 và không có lỗi chưa xử lý. Nếu khác, dừng để phân tích; chưa repair hay tạo snapshot để che lỗi gốc. Không chạy lại checker này khi origin đã mount.

## 11. Tạo snapshot COW chỉ đọc từ origin offline

### 11.1. Đọc lại chỗ trống và tên trước khi tạo

```bash
sudo vgs -o vg_name,vg_extent_size,vg_free_count,vg_free "$vg_name"
sudo lvs -o lv_name,lv_uuid,lv_size,lv_attr,segtype,origin,pool_lv "$vg_name"
```

Cần đủ COW 256 MiB được làm tròn theo extent và giữ reserve; không có LV trùng snap_name và origin vẫn đúng nguồn thử. Nếu có tác vụ LVM đồng thời thay allocation, cập nhật kế hoạch theo trạng thái thật.

Không dùng 100%FREE. Snapshot cần khả năng can thiệp trước khi đầy; cấp hết phần tự do ngay từ đầu làm mất dự trữ của VG.

### 11.2. Tạo classic snapshot

```bash
sudo lvcreate --snapshot --size 256M --permission r   --name "$snap_name" "$origin_ref"
snapshot_rc=$?
printf 'lvcreate snapshot rc=%s\n' "$snapshot_rc"
```

--Size là phần cấp cho COW classic trong điều kiện origin thick của bài. --Permission r giới hạn truy cập thiết bị snapshot thành chỉ đọc; không biến nó thành backup bất biến trước người quản trị có quyền cao.

Đây là thao tác ghi metadata/cấp phát, không phải lệnh chỉ đọc. Đọc đường dẫn origin, tên mới, dung lượng và mọi thông báo xác nhận. Không thêm force/yes hoặc bỏ udev/locking để vượt lỗi.

Nếu lệnh lỗi hoặc mất kết nối, đọc lvs trước khi thử lại. Có thể đã có LV snapshot được tạo; không gọi lại với tên khác mà không biết lần đầu đã làm gì.

Cú pháp COW snapshot và sự khác nhau với thin snapshot được mô tả trong [lvcreate](https://manpages.debian.org/bookworm/lvm2/lvcreate.8.en.html).

### 11.3. Xác minh quan hệ và quyền

```bash
sudo lvs -a   -o lv_name,lv_uuid,lv_size,lv_attr,segtype,origin,pool_lv,data_percent "$vg_name"

test -b "$snap_path"
sudo blkid -p "$snap_path"
sudo blockdev --getro "$snap_path"
sudo blockdev --getsize64 "$origin_path"
sudo blockdev --getsize64 "$snap_path"
```

Mong đợi:

- Có snapshot thuộc đúng origin, loại classic snapshot.
- LV UUID snapshot khác origin theo metadata.
- Filesystem UUID được chép từ origin và có thể trùng.
- Snapshot device trình bày phạm vi origin cho filesystem, dù COW store chỉ 256 MiB.
- Getro của snapshot là 1 theo quyền read-only đã chọn.
- Chưa có cảnh báo invalid/overflow hoặc lỗi đọc.

Lvs có thể hiển thị kích thước vùng COW ở dòng snapshot và các thành phần nội bộ; đừng nhầm nó với dung lượng filesystem mà device snapshot trình bày.

Ghi snapshot UUID, origin UUID, tên và thời điểm ngoài VG. Chỉ nhận diện theo tên ngắn là chưa đủ cho bước xóa sau này.

## 12. Cho origin có phiên bản T1 trong khi snapshot giữ T0

### 12.1. Mount origin bằng device cụ thể

Vì filesystem UUID trùng, không dùng mount UUID để chọn nguồn:

```bash
sudo mount "$origin_path" "$origin_mount"
findmnt --mountpoint "$origin_mount" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Đối chiếu major:minor đúng origin, không phải snapshot. Chỉ tiếp tục khi mount/source đúng và read-write theo lab.

Đọc lại T0 trước thay đổi:

```bash
sudo cat -- "$state_file"
sudo sha256sum "$state_file"
```

Hash phải khớp hash_t0. Nếu không, dừng để nhận diện nguồn/tệp thay vì ghi đè một đối tượng chưa chắc thuộc bài.

### 12.2. Ghi T1 vào đúng thư mục proof

```bash
printf '%s\n' 'T1: du lieu moi tren origin.' |
  sudo tee "$state_file" >/dev/null

test ! -e "$after_file"
printf '%s\n' 'Tep nay duoc tao sau snapshot.' |
  sudo tee "$after_file" >/dev/null

hash_t1=$(sudo sha256sum "$state_file" | awk '{print $1}')
printf 'Hash T0: %s\nHash T1: %s\n' "$hash_t0" "$hash_t1"
test "$hash_t1" != "$hash_t0"
```

Chỉ ghi after_file khi đường dẫn mới chưa tồn tại. Lab sửa duy nhất state_file do chính bài vừa tạo và bổ sung tệp mới trong proof_dir, không chạm dữ liệu khác.

COW có thể tăng do cả dữ liệu lẫn metadata filesystem. Không cố tạo lượng ghi lớn để xem Data% đạt một số cụ thể.

```bash
sudo lvs -o lv_name,lv_size,origin,lv_attr,data_percent "$snap_ref"
```

Đọc trạng thái snapshot ngay sau thao tác. Nếu usage tăng bất thường hoặc có invalid/overflow, dừng mọi bước đọc snapshot tiếp theo để đánh giá. Lab không yêu cầu tự mở rộng COW hay làm đầy để thử.

## 13. Mount snapshot để đọc T0 mà không ghi recovery

### 13.1. Tạo target riêng rỗng

```bash
snap_mount="$report_dir/snapshot-mount"
test ! -e "$snap_mount"
mkdir -- "$snap_mount"
findmnt --mountpoint "$snap_mount"
ls -la -- "$snap_mount"
```

Chỉ tiếp tục khi đó là thư mục mới đúng vị trí, rỗng và chưa mount. Không mount snapshot chồng lên origin_mount hoặc thư mục có dữ liệu cần nhìn thấy.

### 13.2. Vì sao mẫu dùng ro,noload cho ext4?

Mount read-only có thể vẫn replay journal tùy filesystem/trạng thái. Với ext4, noload bỏ việc nạp/replay journal; trên một ảnh chưa unmount sạch, bỏ replay có thể để cấu trúc chưa nhất quán.

Trong lab, snapshot được tạo khi origin đã unmount sạch và kiểm tra không lỗi. Đó là cơ sở để đọc ảnh ext4 bằng ro,noload mà không lấy replay làm một thao tác ghi vào snapshot. Không áp mẫu này như cách chữa mọi snapshot online đang dirty.

```bash
sudo mount -t ext4 -o ro,noload "$snap_path" "$snap_mount"
snapshot_mount_rc=$?
printf 'mount snapshot rc=%s\n' "$snapshot_mount_rc"

findmnt --mountpoint "$snap_mount" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Đối chiếu source/major:minor với **snapshot**, UUID filesystem và tùy chọn ro,noload. Nếu mount không đạt, không đổi snapshot sang read-write hay bỏ noload chỉ để vượt lỗi; đọc trạng thái và điều kiện tạo.

Tùy chọn journal recovery được mô tả trong [ext4](https://man7.org/linux/man-pages/man5/ext4.5.html). Filesystem khác có quy tắc khác; không dùng noload lên XFS/Btrfs hoặc một nguồn chưa nhận diện.

### 13.3. So sánh T0 trong snapshot với T1 trên origin

```bash
snapshot_state="$snap_mount/$proof_name/state.txt"
snapshot_after="$snap_mount/$proof_name/after-snapshot.txt"

sudo cat -- "$snapshot_state"
hash_from_snapshot=$(sudo sha256sum "$snapshot_state" | awk '{print $1}')
test "$hash_from_snapshot" = "$hash_t0"
sudo test ! -e "$snapshot_after"

sudo cat -- "$state_file"
current_origin_hash=$(sudo sha256sum "$state_file" | awk '{print $1}')
test "$current_origin_hash" = "$hash_t1"
sudo test -f "$after_file"
```

Kết quả mong đợi:

| Đối tượng | Snapshot T0 | Origin hiện tại T1 |
|---|---|---|
| State.txt | Nội dung/hash T0. | Nội dung/hash T1. |
| After-snapshot.txt | Không tồn tại. | Tồn tại với nội dung được tạo sau. |

Các test trên đường snapshot dùng sudo khi cần traverse proof_dir do root tạo. Một lỗi quyền không được tính là bằng chứng tệp không tồn tại; đọc mã/thông báo và xác minh truy cập phù hợp.

Nếu hai bên đều T1, chưa kết luận snapshot hỏng: đầu tiên kiểm tra có đang đọc cùng mount/source hay nhầm biến không. Nếu hash không đọc được, báo phép thử chưa đạt, không thay bằng kết quả kỳ vọng.

### 13.4. Phạm vi đã được chứng minh

Phép thử đạt chứng minh snapshot classic còn hợp lệ và trình bày mốc T0 cho các tệp được kiểm tra, trong khi origin đã có T1.

Nó **không** chứng minh:

- Backup online của database nhất quán.
- Snapshot độc lập khỏi origin/VG.
- COW 256 MiB đủ cho workload dài hạn.
- Merge/rollback đã được kiểm thử.
- Mọi tệp/ứng dụng trong filesystem đã được xác minh.

Viết giới hạn đó vào báo cáo thay vì dùng “snapshot thành công” như một kết luận bao trùm.

## 14. Theo dõi snapshot trong toàn thời gian sử dụng

### 14.1. Usage không phải tỷ lệ dữ liệu đã được backup

Đọc trạng thái theo chu kỳ phù hợp với thời gian giữ và tốc độ thay đổi:

```bash
sudo lvs -a   -o lv_name,lv_uuid,lv_attr,segtype,origin,lv_size,data_percent "$vg_name"
```

Với classic snapshot, Data% giúp quan sát mức dùng vùng COW theo báo cáo phiên bản. Nó không phải phần trăm tệp đã sao lưu, phần trăm filesystem của origin đang dùng hay tiến độ copy dữ liệu độc lập.

Đọc cả lv_attr, loại/quan hệ và thông báo lỗi. Một giá trị phần trăm trống không phải mặc định 0%; có thể trường đó không áp dụng cho dòng đang đọc hoặc trạng thái không hợp lệ.

Nếu muốn ghi một báo cáo dài hơn, dùng lịch quan sát đã thiết kế. Không chạy vòng truy vấn vô hạn chỉ vì snapshot còn tồn tại.

### 14.2. Cảnh báo phải để lại thời gian phản ứng

Giả sử COW có 8 GiB, đang dùng 6 GiB và mức tăng thực đo khoảng 1 GiB/giờ trong workload hiện tại. Theo mô hình đơn giản còn khoảng:

```text
(8 - 6) / 1 = 2 giờ
```

Đây không là bảo đảm vì burst hoặc tốc độ thay đổi chunk có thể tăng. Nếu đội vận hành cần ba giờ để can thiệp, cảnh báo ở mốc này đã quá muộn dù tỷ lệ dùng mới là 75%.

Theo dõi cả thời gian sống dự kiến, tốc độ tăng và thời gian hoàn thành backup. Một backup kéo dài hơn kế hoạch làm tăng nhu cầu COW ngay cả khi công cụ đọc không ghi vào snapshot.

### 14.3. Autoextend không tự xuất hiện từ VG free

Một cơ chế tự mở rộng cần monitoring, policy, dịch vụ và phần extent còn có thể cấp. Có cấu hình threshold không đủ nếu dịch vụ không theo dõi hoặc VG hết chỗ.

Nếu snapshot sắp đầy, các lựa chọn có thể gồm mở rộng COW theo quy trình đã chuẩn bị, giảm thời gian giữ, dừng workload theo kế hoạch hoặc kết thúc backup chưa đạt rồi tạo mốc mới phù hợp. Không có lựa chọn nào được suy ra tự động chỉ từ chữ “snapshot”.

Lab không thực hành mở rộng COW. Đừng dùng một lệnh grow origin để tăng COW: hai đối tượng có vai trò khác nhau.

### 14.4. Khi snapshot mất hiệu lực

Classic snapshot đầy có thể bị invalid/disabled và trả lỗi. Không tiếp tục báo backup tốt chỉ vì job copy vẫn đang chạy hoặc một số tệp đầu đã đọc được.

Cần ghi thời điểm, trạng thái và phạm vi backup đã bị ảnh hưởng; bảo toàn log, dừng sử dụng nguồn snapshot không hợp lệ theo kế hoạch. Thêm capacity sau khi invalid không tự khôi phục lịch sử thiếu.

Không cố làm đầy COW trong bài để quan sát lỗi. Mục tiêu là hiểu và ngăn điều kiện đó, không tạo một sự cố mà phải thử phục hồi.

## 15. Dùng snapshot làm nguồn backup ổn định

### 15.1. Quy trình có hai thời điểm khác nhau

Một thiết kế backup có thể là:

```text
Chuẩn bị/quiesce ứng dụng
        ↓
Tạo và kiểm chứng snapshot T0
        ↓
Cho origin hoạt động lại theo đúng quy trình
        ↓
Đọc dữ liệu T0 từ snapshot sang nơi backup độc lập
        ↓
Kiểm tra backup/restore và trạng thái snapshot
        ↓
Unmount, bỏ snapshot khi không còn cần
```

Lợi ích là thời gian ứng dụng phải giữ trạng thái chuẩn bị có thể ngắn hơn toàn bộ thời gian copy, nếu cơ chế ứng dụng/storage thực sự hỗ trợ. Không hứa điều này cho mọi database hoặc hệ thống nhiều nguồn.

Một snapshot T0 tốt không bảo đảm tác vụ copy ra đích hoàn tất. Ngược lại, copy hoàn tất mã 0 chưa đủ nếu snapshot đã invalid giữa chừng hoặc bị lấy ở trạng thái ứng dụng không thể phục hồi.

### 15.2. Nội dung, metadata và danh tính

Backup cần giữ đúng những thuộc tính mục tiêu phục hồi yêu cầu:

- Nội dung tệp và checksum/đối chiếu phù hợp.
- Ownership, mode, ACL và extended attributes cần thiết.
- Symlink, hard link và sparse file theo ứng dụng.
- Phiên bản cấu hình/schema và quy trình recovery.
- Mốc chụp, nguồn, định danh snapshot và giới hạn nhất quán.

Không dùng tổng byte hoặc số lượng tệp làm bằng chứng duy nhất. Một cây database đọc được qua filesystem vẫn có thể cần log replay/backup API.

Nếu đọc snapshot bằng một công cụ có thể sửa hoặc khởi chạy ứng dụng test, cần môi trường tách biệt. Một database clone có thể mang cùng định danh, replication config hoặc đường gửi thông báo như nguồn thật; đọc snapshot không phải quyền cho nó kết nối production.

### 15.3. Nơi backup phải tách phạm vi lỗi

Classic snapshot còn dựa vào origin cho phần chưa thay đổi. Nếu mất nguồn/VG, bản snapshot có thể không dùng được. Vùng COW đặt trên một PV khác trong cùng bố trí cũng chưa biến snapshot thành một bản đủ độc lập.

Một backup đáp ứng mất máy/ổ cần được giữ ở nơi phù hợp với phạm vi sự cố đó và có quyền truy cập/retention được thiết kế. Snapshot chỉ là nguồn trung gian khi dùng cho luồng backup này.

Không xóa snapshot trước khi tác vụ đọc kết thúc; cũng không giữ nó vô thời hạn sau khi đã có bản backup độc lập đạt tiêu chí. Thời hạn snapshot cần có chủ sở hữu và điều kiện kết thúc.

### 15.4. Khôi phục một tệp khác với merge cả volume

Nếu mục tiêu là lấy lại một tệp từ T0, có thể đọc tệp đó ra vị trí phục hồi riêng sau khi xác minh snapshot còn hợp lệ. Phải đối chiếu nội dung và quyền trước khi thay tệp đang vận hành.

Không ghi đè trực tiếp tệp database active hoặc cấu hình đang được ứng dụng sửa chỉ vì thấy bản cũ trong snapshot. Phục hồi ở mức tệp vẫn cần nhất quán ứng dụng.

Một yêu cầu lấy lại một tài liệu không đồng nghĩa cần merge toàn origin về T0. Chọn phạm vi phục hồi nhỏ nhất đáp ứng mục tiêu và không bỏ các cập nhật cần giữ khác.

## 16. Rollback bằng merge: thay đổi có tác động lên origin

### 16.1. Merge không phải đọc snapshot

Merge COW snapshot đưa nội dung từ góc nhìn snapshot trở lại origin theo cơ chế LVM. Những cập nhật sau T0 trên origin có thể bị mất khi rollback về mốc đó.

Nếu snapshot đã cho ghi thử, góc nhìn dùng cho merge còn có thể gồm những thay đổi riêng trên snapshot. Vì vậy một snapshot đã bị dùng làm môi trường test không mặc nhiên vẫn là mốc rollback nguyên bản.

Bài không chạy merge. Khả năng merge được mô tả để người học hiểu rủi ro và lập điều kiện, không để thêm một lệnh ghi đè origin vào cuối diễn tập.

### 16.2. Lệnh được chấp nhận chưa có nghĩa rollback đã xong

LVM có thể thực hiện merge ngay hoặc chờ điều kiện origin/snapshot không còn open và được kích hoạt lại theo trường hợp. Với nguồn khó đóng như root, tác vụ có thể bị hoãn tới một giai đoạn kích hoạt sau.

Cần đọc loại snapshot và trạng thái merge thật; đừng thấy một yêu cầu được chấp nhận rồi tuyên bố dữ liệu đã quay về T0. Khi merge hoàn tất, snapshot được xử lý theo cơ chế đó và không còn là đối tượng độc lập như trước. Xem [lvconvert — merge COW snapshot](https://manpages.debian.org/bookworm/lvm2/lvconvert.8.en.html).

Không dùng reboot như cách thử xem “merge có tự chạy không” trên hệ thống chưa có kế hoạch. Một merge bị hoãn là trạng thái cần được ghi nhận và quản lý.

### 16.3. Các điều kiện trước một rollback thật

Một kế hoạch cần nêu:

1. Snapshot nào, origin nào và bằng chứng snapshot còn hợp lệ.
2. Mốc T0 có mức nhất quán nào; những LV/dịch vụ nào còn liên quan.
3. Dữ liệu sau T0 nào sẽ bị bỏ và ai chấp nhận điều đó.
4. Bản bảo toàn trạng thái hiện tại trước rollback, nếu cần điều tra/khôi phục cập nhật.
5. Cách dừng toàn bộ người dùng và phụ thuộc của nguồn.
6. Điều kiện merge bắt đầu/kết thúc trên phiên bản LVM đang dùng.
7. Cách kiểm tra filesystem và recovery ứng dụng sau đó.
8. Tiêu chí mở dịch vụ trở lại và phương án nếu không đạt.

Rollback một LV nhưng để LV còn lại ở trạng thái mới có thể làm hệ thống không nhất quán hơn. Nếu có schema migration, dịch vụ ngoài, giao dịch đã gửi hoặc người dùng đã tải dữ liệu, snapshot storage không tự đảo các tác động đó.

### 16.4. Bỏ snapshot khác với merge

Bỏ snapshot chỉ xóa góc nhìn lịch sử và trả vùng COW theo cơ chế quản lý. Nó không chép T0 về origin và không tự xóa các ghi T1 trên origin.

Merge là thao tác phục hồi/ghi đè theo kế hoạch. Hai hành động có mục tiêu khác nhau; không chọn merge chỉ để “dọn snapshot”.

## 17. Thu dọn đúng snapshot của bài

### 17.1. Ngừng đọc và unmount snapshot

Giữ origin ở trạng thái T1 theo lab; dừng các lệnh/tác vụ đang đọc snapshot, rời thư mục mount:

```bash
cd /
findmnt --mountpoint "$snap_mount" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,OPTIONS
sudo umount "$snap_mount"
snapshot_umount_rc=$?
printf 'umount snapshot rc=%s\n' "$snapshot_umount_rc"
```

Chỉ tiếp tục khi unmount bình thường thành công. Nếu snapshot chưa từng mount, không mount nó chỉ để thực hiện thao tác này; vẫn kiểm tra mọi điểm dùng nguồn.

```bash
snapshot_device_id=$(lsblk -dn -o MAJ:MIN "$snap_path")
findmnt --mountpoint "$snap_mount"
findmnt --source "$snapshot_device_id" -o SOURCE,TARGET,FSTYPE
```

Không còn mount từ device snapshot trong VM đã kiểm soát. Kiểm tra tác vụ backup, bind mount và namespace nếu môi trường có những thành phần đó.

Không dùng force/lazy unmount để vượt một nguồn còn đang sử dụng. Điều kiện busy và các giới hạn của unmount được mô tả trong [umount](https://man7.org/linux/man-pages/man8/umount.8.html).

### 17.2. Đọc lại quan hệ trước thao tác xóa

```bash
sudo lvs -a -o lv_name,lv_uuid,lv_attr,segtype,origin,lv_size,data_percent "$vg_name"
```

Đối chiếu:

- Snap_ref là đúng LV đã tạo trong bài.
- LV UUID snapshot khớp bản ghi.
- Origin là origin_name đã nhận diện.
- Không chọn origin, internal LV hoặc một snapshot của tác vụ khác.
- Không có merge/backup/reader còn dùng nguồn.

Tên gần giống không đủ. Nếu quan hệ hoặc trạng thái đã thay đổi từ lần đọc trước, dừng để xác định.

### 17.3. Bỏ riêng snapshot thử

Chỉ sau khi đã xác minh đúng đối tượng không còn được dùng và không cần giữ T0 nữa:

```bash
sudo lvremove "$snap_ref"
remove_rc=$?
printf 'lvremove snapshot rc=%s\n' "$remove_rc"
```

Đọc prompt và tên LV thật trước khi chấp nhận. Không thêm --yes, force, wildcard, tag hoặc đối số chỉ là VG.

**Không dùng origin_ref cho thao tác này.** Xóa origin có thể kéo theo snapshot phụ thuộc, nên một lỗi chọn nguồn không chỉ mất lịch sử mà còn có thể mất nguồn hiện tại. Quy tắc remove được mô tả trong [lvremove](https://manpages.debian.org/bookworm/lvm2/lvremove.8.en.html).

Nếu có thông báo đang open/busy, không ép xóa; tìm người dùng còn lại và cập nhật kế hoạch.

### 17.4. Kiểm tra origin còn T1 và VG có thay đổi đúng

```bash
sudo lvs -a -o lv_name,lv_uuid,lv_attr,segtype,origin,lv_size "$vg_name"
sudo vgs -o vg_name,vg_free_count,vg_free "$vg_name"

findmnt --mountpoint "$origin_mount" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
sudo cat -- "$state_file"

origin_hash_after_remove=$(sudo sha256sum "$state_file" | awk '{print $1}')
test "$origin_hash_after_remove" = "$hash_t1"
sudo test -f "$after_file"
```

Mong đợi snapshot không còn trong danh sách hiện tại, origin vẫn đúng LV và dữ liệu T1 còn nguyên. VG free tăng theo vùng COW được trả trong điều kiện lab không có allocation khác.

Không mong đợi filesystem origin tăng dung lượng sau khi bỏ snapshot: COW được trả về VG, không tự cấp vào origin filesystem.

Nếu bỏ thư mục mount do bài tạo, chỉ rmdir sau khi chắc unmount và rỗng. Giữ báo cáo/hash và tệp proof theo yêu cầu lab. Bài không xóa cả origin/VG hay chỉnh tệp của người khác để dọn.

### 17.5. Lưu metadata cuối với tên riêng

```bash
metadata_after="$report_dir/vg.after-cleanup.conf"
test ! -e "$metadata_after"
sudo vgcfgbackup --file "$metadata_after" "$vg_name"
sudo sha256sum "$metadata_after"
```

Chỉ tạo khi đích chưa có và nguồn VG đã xác minh. Báo trạng thái cuối: snapshot đã bỏ, origin còn mount T1 hay đã unmount theo kế hoạch. Không ghi “đã rollback” khi thực tế chỉ remove snapshot.

## 18. Xử lý lỗi theo đúng lớp

| Hiện tượng | Cần phân biệt | Bước tiếp có phạm vi |
|---|---|---|
| Không đủ VG free | COW chưa được cấp đủ hoặc chính sách phân bổ không đạt. | Dừng tạo; tính lại dung lượng/reserve, không dùng hết free hoặc giảm origin. |
| Tên snapshot đã tồn tại | LV cũ có thể inactive hoặc thuộc tác vụ khác. | Đọc UUID/quan hệ; chọn tên mới khi được phép, không xóa đối tượng cũ. |
| Origin là thin thay vì thick | Mô hình và capacity khác. | Chọn kế hoạch thin riêng; không áp size COW theo lab. |
| Lvcreate trả lỗi/mất SSH | Có thể một phần đã tạo hoặc thao tác còn chạy. | Vào console, đọc process/lvs/log trước khi lặp. |
| Filesystem UUID trùng | Là hệ quả dự kiến của chụp block. | Chọn device rõ, kiểm tra major:minor; không sửa origin UUID. |
| Mount snapshot không được | Trạng thái recovery, read-only, nguồn sai hoặc snapshot không còn hợp lệ. | Đọc log và điều kiện tạo; chưa cho ghi/ép mount. |
| Snapshot và origin đều có T1 | Có thể đọc nhầm mount/device/biến. | Xác minh source trước khi quy lỗi cơ chế. |
| Không đọc được file proof | Lỗi quyền, đường dẫn, mount hoặc dữ liệu. | Phân biệt mã lỗi; không tính là file vắng đúng kỳ vọng. |
| Data% tăng nhanh | Chunk thay đổi hoặc workload giữ lâu hơn dự báo. | Giảm thời gian giữ/điều chỉnh kế hoạch trước đầy; không bỏ qua vì origin còn trống. |
| Snapshot invalid/overflow | Điểm lịch sử có thể đã mất hiệu lực. | Không dùng làm nguồn backup đạt; giữ log và tạo kế hoạch mới phù hợp. |
| Backup đọc xong nhưng ứng dụng restore lỗi | Mức nhất quán hoặc thủ tục ứng dụng chưa đúng. | Xem quiesce/recovery và tập nguồn; không chỉ chạy fsck. |
| Lvremove báo open | Có mount/reader/process còn dùng snapshot. | Dừng đúng người dùng rồi xác minh; không force. |
| Merge đã yêu cầu nhưng dữ liệu chưa về mốc | Tác vụ có thể chờ điều kiện kích hoạt/close. | Quản lý trạng thái merge theo kế hoạch, không coi là đã hoàn tất. |
| I/O error hoặc PV missing | Có sự cố storage bên dưới. | Bảo toàn nguồn và xử lý sự cố trước tiếp tục diễn tập. |

Đọc được một số tệp không chứng minh toàn snapshot lành mạnh. Theo dõi trạng thái trong cả thời gian backup, không chỉ ngay lúc tạo.

Nếu có cảnh báo chưa hiểu, báo “chưa xác định/không đạt điều kiện” cùng đầu ra. Không thêm force, bỏ locking hoặc repair để biến một tình huống chưa được nhận diện thành kết quả xanh.

## 19. Báo cáo có mức nhất quán rõ ràng

```text
Môi trường và phạm vi:
- Ubuntu/kernel/LVM2:
- VG/origin path và LV UUID:
- Kiểu thick/linear, filesystem và UUID:
- Backup dữ liệu, nguồn dự trữ và console:
- Tác vụ/ứng dụng liên quan:

Mốc T0:
- Origin đã unmount sạch hay chụp online:
- Nếu online: quy trình quiesce/recovery được hỗ trợ:
- Những LV/dịch vụ ngoài phạm vi:
- Hash/nội dung proof T0:

Snapshot:
- Tên/path/LV UUID:
- Loại classic/thin, origin/pool:
- COW size hoặc pool capacity:
- Thời điểm tạo, mã lệnh và log:
- Trạng thái/usage ban đầu và trong lúc sử dụng:

Đối chiếu:
- Origin T1 và hash:
- Mount snapshot: source, major:minor, ro/noload:
- Snapshot giữ T0, tệp sau mốc vắng theo bằng chứng:
- Dữ liệu/ứng dụng chưa kiểm chứng:

Backup/khôi phục:
- Đã copy ra nơi độc lập hay chưa:
- Đã thử restore hay chưa:
- Mức nhất quán được chứng minh:
- Merge chưa thực hiện hoặc kế hoạch riêng:

Kết thúc:
- Snapshot còn giữ hay đã remove đúng UUID:
- Origin T1 còn đọc đúng:
- VG free và metadata cuối:
- Trạng thái mount:
- Lỗi/giới hạn và chủ sở hữu bước tiếp:
```

Ví dụ kết luận:

> Classic snapshot được tạo từ ext4 đã unmount sạch trong VG thử. Sau khi origin đổi sang T1, snapshot read-only vẫn cho hash T0 và không có tệp tạo sau mốc. COW còn hợp lệ trong suốt phép thử. Chưa thử database online, copy backup độc lập hoặc merge. Snapshot đã được bỏ riêng; origin vẫn giữ T1.

Chỉ dùng kết luận khi dữ kiện thực đáp ứng. Nếu snapshot chưa mount được hoặc invalid, báo rõ phép đối chiếu chưa đạt, không chép kết quả mẫu.

## 20. Bài tập tự kiểm tra

Các tình huống độc lập, không phải yêu cầu thao tác lên dữ liệu thật.

1. Origin 1 GiB, COW store 256 MiB. Snapshot device có thể trình bày filesystem 1 GiB không? Vì sao không được kết luận đã có một bản copy độc lập 1 GiB?
2. Chạy sync rồi snapshot database đang ghi. Vì sao chưa đủ kết luận application-consistent?
3. Một filesystem được freeze, nhưng ứng dụng còn trạng thái trong RAM hoặc dữ liệu nằm trên LV khác. Freeze có tự giải quyết cả hai phần không?
4. Data, WAL và upload nằm trên ba LV. Bạn snapshot tuần tự trong khi ứng dụng tiếp tục ghi. Mỗi snapshot hợp lệ có bảo đảm bộ restore nhất quán không?
5. Lượng ghi ứng dụng trong một giờ là 10 GiB nhưng chủ yếu ghi lại cùng vùng nhỏ. Vì sao COW dùng không nhất thiết bằng 10 GiB? Tại sao vẫn không thể dự toán chỉ từ số byte tệp mới?
6. Một snapshot classic đầy và invalid. Có được tiếp tục backup và ghi “đã có snapshot trước thay đổi” không? Thêm dung lượng sau đó có tự cứu mốc lịch sử không?
7. Thin snapshot chia sẻ pool. Vì sao không áp trực tiếp mô hình mỗi snapshot có COW 256 MiB riêng như lab?
8. Snapshot và origin có cùng filesystem UUID. Bạn cần đọc source nào để chắc mount đúng? Có nên sửa UUID origin không?
9. Snapshot ext4 được lấy online, trạng thái journal chưa rõ. Vì sao không bỏ noload hoặc cho ghi chỉ để mount được theo mẫu lab?
10. Bạn muốn lấy lại một tài liệu T0. Vì sao merge cả origin có thể là phạm vi quá lớn?
11. Origin có giao dịch T1 quan trọng. Merge về snapshot T0 có thể ảnh hưởng gì, và ai phải chấp nhận?
12. Bạn remove snapshot sau unmount. Origin có tự trở về T0 không?
13. Snapshot trên cùng VG giúp backup nhanh. Nó có bảo vệ trước mất toàn bộ VG không?
14. Sau một yêu cầu merge, lệnh trả thành công nhưng origin vẫn open. Vì sao chưa đủ để báo rollback hoàn tất?
15. COW 8 GiB đã dùng 6 GiB, tăng 1 GiB/giờ. Theo mô hình đơn giản còn bao lâu? Nếu cần 3 giờ để phản hồi, cảnh báo đã đủ sớm chưa?

## 21. Gợi ý tự đối chiếu

1. Có thể trình bày phạm vi origin, nhưng đọc vẫn kết hợp phần origin chưa đổi với phần COW giữ lại. Không có bản độc lập đủ mọi block chỉ từ việc device báo 1 GiB.
2. Sync không chặn ghi mới và không tự yêu cầu database tạo trạng thái backup được hỗ trợ. Cần quy trình quiesce/backup/recovery của đúng ứng dụng.
3. Không. Freeze kiểm soát một filesystem ở lớp của nó, không tự chụp RAM hoặc đồng bộ các nguồn khác. Cần kế hoạch ứng dụng và phạm vi nhiều nguồn.
4. Không. Các mốc khác nhau có thể không khớp tham chiếu/trạng thái. Cần cửa sổ nhất quán, cơ chế consistency group được hỗ trợ hoặc backup ứng dụng phù hợp.
5. COW giữ theo chunk thay đổi phân biệt và metadata, không là tổng mọi byte ghi logic. Ghi nhỏ ở nhiều vùng, chunk size và thao tác filesystem có thể làm nhu cầu khác số byte file mới.
6. Không được coi snapshot invalid là nguồn bảo vệ hợp lệ. Thêm capacity sau khi mất hiệu lực không tự dựng lại các chunk lịch sử thiếu; cần đánh giá lại backup/mốc mới.
7. Thin snapshot chia sẻ block và data/metadata capacity của pool; không phải mỗi snapshot luôn có vùng COW classic cấp riêng. Cần quan sát pool và mô hình thin.
8. Dùng LV path cụ thể, LV UUID/quan hệ origin và major:minor tại mountpoint. Không sửa UUID origin/fstab để giải một đặc tính dự kiến của snapshot.
9. Bài dựa vào origin đã unmount sạch. Ảnh online cần quy trình recovery phù hợp; bỏ replay trên ảnh dirty có thể để trạng thái chưa nhất quán, còn cho ghi làm thay đổi snapshot. Phải xử lý theo kế hoạch, không ép mẫu.
10. Merge có thể bỏ mọi cập nhật sau T0 trong phạm vi origin, không chỉ một tài liệu. Phục hồi tệp ra vị trí riêng rồi kiểm chứng có thể đúng phạm vi hơn.
11. Các cập nhật sau T0 có thể bị mất hoặc không còn khớp dữ liệu ngoài volume. Chủ sở hữu nghiệp vụ/vận hành phải chấp nhận theo kế hoạch có bản bảo toàn và tiêu chí rõ.
12. Không. Remove bỏ góc nhìn snapshot/COW theo cơ chế, giữ origin hiện tại; không chép T0 trở lại như merge.
13. Không. Classic snapshot còn phụ thuộc origin và storage liên quan. Cần bản backup ở nơi độc lập theo phạm vi sự cố và thử restore.
14. Merge có thể chờ điều kiện không còn open/activation. Phải đọc trạng thái tiến trình và xác minh dữ liệu sau hoàn tất, không chỉ mã chấp nhận yêu cầu.
15. Còn khoảng (8 - 6)/1 = 2 giờ theo tốc độ không đổi. Nếu cần 3 giờ thì cảnh báo ở đây đã muộn; còn phải tính burst và thay đổi tốc độ.

## 22. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Nhận diện origin/snapshot và phân biệt LV UUID với filesystem UUID.
- Giải thích classic COW, thin sharing và sự phụ thuộc vào nguồn/pool.
- Chọn dung lượng và thời hạn dựa trên thay đổi chunk, không chỉ phần trăm origin.
- Nêu mức nhất quán block/filesystem/ứng dụng của mốc đang dùng.
- Thực hiện phép thử T0/T1 trên nguồn lab phù hợp và đối chiếu đúng mount/device.
- Theo dõi snapshot còn hiệu lực trong toàn khoảng sử dụng.
- Phân biệt copy backup độc lập, lấy lại tệp, merge và remove.
- Bỏ riêng snapshot của bài mà origin vẫn giữ T1, hoặc báo trạng thái còn giữ rõ ràng.
- Ghi điều chưa thử, đặc biệt là backup online database và rollback.

Snapshot hữu ích khi mục tiêu, phạm vi dữ liệu và thời gian sống được xác định. Giá trị của nó phải được chứng minh bằng khả năng đọc/khôi phục đúng trạng thái cần thiết, không chỉ bằng việc có thêm một dòng LV.
