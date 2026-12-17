# Snapshot máy ảo, clone và lưu ý tính nhất quán dữ liệu

## Mục tiêu và phạm vi

Trong chương **Ảo hóa và container** của module **OPERATING_SYSTEM_LINUX**, bài này giúp người học:

- Chọn snapshot, clone hay backup theo mục đích quản trị.
- Phân biệt tính nhất quán của đĩa, filesystem và ứng dụng.
- Nhận diện phụ thuộc của ảnh đĩa trước khi khôi phục hoặc nhân bản.
- Thực hiện một bài thực hành cô lập trên Ubuntu với QEMU/KVM và libvirt.

Chỉ thao tác với máy ảo thuộc quyền quản trị hoặc đã được cho phép. Bài thực hành không dùng dữ liệu thật, không kết nối mạng sản xuất và không hướng dẫn sao chép máy của người khác. Các lệnh dưới đây là hướng dẫn thực hành, không phải kết quả đã chạy trên một hệ thống cụ thể.

## 1. Snapshot, clone và backup trả lời ba câu hỏi khác nhau

| Công cụ | Câu hỏi chính | Kết quả mong muốn |
|---|---|---|
| Snapshot | Có thể quay về trạng thái trước thay đổi không? | Một mốc khôi phục cho máy hiện có |
| Clone | Có thể tạo một máy riêng từ trạng thái này không? | Một máy ảo mới, có định danh và đĩa phù hợp |
| Backup | Nếu mất máy chủ hoặc kho lưu trữ, còn phục hồi được không? | Bản sao được bảo vệ, có đủ thành phần và quy trình phục hồi đã kiểm thử |

Snapshot thuận tiện trước một thay đổi cấu hình ngắn hạn. Nó không tự tạo bản sao độc lập trên thiết bị khác. Nếu đĩa vật lý chứa ảnh gốc và snapshot hỏng, cả hai có thể mất cùng lúc.

Clone cũng chưa mặc nhiên là backup: bản clone trên cùng kho đĩa vẫn có chung điểm hỏng, còn linked clone có thể phụ thuộc trực tiếp vào ảnh nguồn. Mục tiêu backup đòi hỏi quản lý nơi lưu, quyền truy cập, thời hạn giữ và khả năng phục hồi, không chỉ tạo thêm một tên máy.

Libvirt có luồng backup riêng, hỗ trợ sao chép dữ liệu ra đích bằng cơ chế push hoặc pull. Vì vậy, không nên đồng nhất thao tác tạo snapshot với một công việc backup đã hoàn thành. Xem [tài liệu backup chính thức của libvirt](https://libvirt.org/kbase/live_full_disk_backup.html).

**Quy tắc lựa chọn:** dùng snapshot cho rollback có thời hạn; clone cho máy mới; backup cho phục hồi sau mất mát. Có thể phối hợp chúng, nhưng phải kiểm chứng từng mục tiêu.

## 2. Snapshot thực sự lưu những gì?

### 2.1. Phạm vi trạng thái

Libvirt phân biệt:

- **Snapshot đĩa:** ghi nhận nội dung các đĩa được chọn, không mặc nhiên lưu RAM.
- **Trạng thái bộ nhớ:** lưu RAM và trạng thái thiết bị để tiếp tục thực thi; phải khớp với trạng thái đĩa.
- **Snapshot toàn hệ thống:** kết hợp đĩa với bộ nhớ và trạng thái thực thi.

Snapshot toàn hệ thống gần với việc tạm dừng rồi tiếp tục hơn là một lần khởi động sạch. Kết nối tới bên ngoài vẫn có thể hết hạn. Nếu phục hồi RAM cũ nhưng dùng đĩa đã bị thay đổi độc lập, có thể làm hỏng dữ liệu. [Libvirt: các loại snapshot](https://www.libvirt.org/formatsnapshot.html)

Không suy phạm vi chỉ từ tên snapshot. Trước khi tin vào nó, hãy kiểm tra đĩa nào được đưa vào, RAM có được lưu hay không, cấu hình nào được ghi nhận, và các thành phần ngoài ảnh đĩa như NVRAM, vTPM hoặc thư mục chia sẻ có được công cụ hiện tại xử lý không.

### 2.2. Internal và external snapshot

- **Internal:** mốc snapshot và thay đổi sau mốc cùng nằm trong một ảnh hỗ trợ định dạng đó, thường là qcow2.
- **External:** trạng thái trước mốc nằm ở lớp cũ; thay đổi mới được ghi vào một lớp overlay bên ngoài. [Libvirt: cách lưu snapshot](https://www.libvirt.org/formatsnapshot.html)

Sơ đồ khái niệm của một chuỗi external:

```text
base.qcow2  <-  lop-1.qcow2  <-  lop-hien-tai.qcow2
giữ nguyên     giữ nguyên      nhận ghi mới

Mũi tên: lớp bên phải tham chiếu backing file bên trái.
```

Khi đọc một khối chưa có trong lớp hiện tại, hệ thống có thể cần đọc lớp bên dưới. Vì thế, mang riêng overlay sang nơi khác thường không đủ để có một máy chạy được. Không đổi tên, xóa hay sửa trực tiếp các lớp còn được tham chiếu.

Một **full clone** cần đủ nội dung đĩa để không phụ thuộc vào chuỗi ảnh nguồn. Một **linked clone** cố ý giữ phụ thuộc để tiết kiệm dung lượng. Việc hai máy có tên khác nhau không chứng minh đĩa đã độc lập. Tài liệu [QEMU về backing chain và thông tin ảnh đĩa](https://www.qemu.org/docs/master/tools/qemu-img.html) giải thích cách liệt kê các lớp và phân biệt dung lượng đĩa ảo với dung lượng thực chiếm trên host.

## 3. Tính nhất quán: máy khởi động được chưa phải là dữ liệu đúng

### 3.1. Ba mức cần phân biệt

| Mức | Ý nghĩa | Điều chưa được bảo đảm |
|---|---|---|
| Crash-consistent | Trạng thái tương tự sau một lần mất điện đột ngột | Ứng dụng có thể cần phát lại nhật ký hoặc khôi phục giao dịch |
| Filesystem-consistent | Filesystem được đồng bộ và đóng băng thích hợp tại mốc chụp | Bộ đệm và giao dịch bên trong ứng dụng chưa chắc đã được xử lý |
| Application-consistent | Ứng dụng đã hoàn tất quy trình chuẩn bị backup hoặc dừng sạch theo thiết kế | Các dịch vụ bên ngoài VM chưa chắc cùng một mốc |

QEMU Guest Agent có thao tác đồng bộ và đóng băng các filesystem cục bộ có thể đóng băng, rồi mở băng sau đó. Đây là thao tác filesystem, không tự hiểu mọi giao dịch nghiệp vụ. Cần có đường khôi phục thao tác mở băng nếu quy trình bị gián đoạn; không để hệ thống treo ghi vô thời hạn. [QEMU Guest Agent: fsfreeze](https://www.qemu.org/docs/master/interop/qemu-ga-ref.html#command-guest-fsfreeze-freeze)

Các nhầm lẫn thường gặp:

- Chạy `sync` trên host không thay thế việc ứng dụng trong guest xử lý bộ đệm của chính nó.
- Pause VM dừng thực thi CPU nhưng không tương đương dừng sạch ứng dụng.
- Lệnh yêu cầu shutdown thành công chưa chứng minh guest đã tắt.
- Cài Guest Agent không có nghĩa mọi lần snapshot đều sử dụng quiesce hoặc thành công ở mức ứng dụng.

### 3.2. Nhiều đĩa và dữ liệu bên ngoài

Cơ sở dữ liệu có thể đặt dữ liệu, nhật ký giao dịch và tablespace trên các đĩa khác nhau. Chụp từng đĩa ở các thời điểm lệch nhau có thể tạo một bộ không phục hồi được.

PostgreSQL yêu cầu chú ý tính đồng thời khi dùng snapshot cho dữ liệu trên nhiều filesystem và phải bao gồm WAL cần thiết. Một bản phục hồi từ snapshot có thể vẫn cần crash recovery. Không nên diễn giải “có snapshot” thành “không cần cơ chế backup của cơ sở dữ liệu”. [PostgreSQL: filesystem-level backup](https://www.postgresql.org/docs/current/backup-file.html)

Snapshot của VM cũng không quay ngược một dịch vụ bên ngoài: thư đã gửi, thay đổi trong database từ xa hoặc thao tác trên hàng đợi có thể vẫn tồn tại. Đây là lý do thực hành rollback phải cô lập, còn production phải có kế hoạch phối hợp ở mức ứng dụng.

Với libvirt, `--quiesce` cần Guest Agent và đi kèm `--disk-only` trong lệnh snapshot được tài liệu mô tả. `--atomic` liên quan đến việc thực hiện thay đổi trên bộ đĩa, không chứng nhận tính nhất quán nghiệp vụ. Khi một tính năng không được hỗ trợ, dừng lại và xem lỗi, không bỏ cờ bảo vệ để “chạy cho xong”. [Virsh: snapshot-create](https://www.libvirt.org/manpages/virsh.html#snapshot-create)

## 4. Clone cần định danh mới ở cả hai phía

`virt-clone` sao chép đĩa và tạo định nghĩa guest mới. Công cụ có thể sinh UUID máy ảo và MAC mới, nhưng không tự sửa nội dung bên trong hệ điều hành. Máy nguồn phải ở trạng thái tắt. [Tài liệu upstream của virt-clone](https://github.com/virt-manager/virt-manager/blob/main/man/virt-clone.rst)

Trước khi cho bản clone tham gia mạng hoặc cung cấp dịch vụ, kiểm tra:

| Phía quản lý ảo hóa | Bên trong Ubuntu guest |
|---|---|
| Tên domain, UUID, đường dẫn đĩa không trùng | Hostname, machine-id phù hợp cho máy mới |
| MAC mới nếu có NIC | IP tĩnh, định tuyến và cấu hình Netplan không gây xung đột |
| Không cùng ghi vào đĩa nguồn | SSH host keys, chứng thư, token và thông tin đăng ký dịch vụ được xử lý đúng |
| Phạm vi thiết bị passthrough, NVRAM, vTPM đã được xem xét | Scheduled job và tác vụ tự động không vô tình chạy như máy nguồn |

Không đổi UUID filesystem hàng loạt chỉ vì đang clone: thay đổi thiếu kiểm soát có thể làm sai tham chiếu trong `fstab` hoặc cấu hình khởi động.

Với quy trình tạo template, `virt-sysprep` có các thao tác chuẩn bị định danh. Nó sửa ảnh tại chỗ, yêu cầu máy tắt và không có công cụ khác đồng thời sửa đĩa. Chỉ chọn các thao tác đã hiểu và áp dụng trên bản sao cần chuẩn bị, không tùy tiện làm sạch máy nguồn. [Libguestfs: virt-sysprep](https://libguestfs.org/virt-sysprep.1.html)

## 5. Một bài thực hành cô lập: snapshot offline, rollback, rồi full clone

### 5.1. Điều kiện bắt buộc

Dùng **một VM phòng lab được phép quản trị**, tên `snap-lab`:

- Host Ubuntu đã có QEMU/KVM, libvirt, `virsh`, `qemu-img` và `virt-clone`.
- Guest Ubuntu có console dùng được trong virt-manager; không cần SSH.
- VM không có NIC, không có thư mục chia sẻ, đĩa dùng chung hay thiết bị passthrough.
- Dùng BIOS thông thường, không UEFI/NVRAM riêng, không vTPM.
- Chỉ có một đĩa ghi `vda`, là qcow2 độc lập tại `/var/lib/libvirt/images/snap-lab.qcow2`; không có backing file.
- Không có snapshot cũ, managed-save state hoặc công việc backup/block job đang chạy.
- Host đủ chỗ cho thêm một bản đĩa và phần phát sinh của snapshot.
- Tên `snap-lab-copy` và tệp đích của bản clone chưa tồn tại.

Đây là điều kiện của bài lab, không phải yêu cầu áp dụng cho mọi VM. Nếu cấu hình khác, không tự thay đường dẫn rồi chạy tiếp. Kiểm tra hỗ trợ snapshot của phiên bản libvirt/QEMU đang cài; bài này không thay thế quy trình production.

Mọi lệnh ghi **host** chạy trong terminal của host Ubuntu. Mọi lệnh ghi **guest** chạy trong console của đúng guest. Dừng ngay nếu có lỗi hoặc đầu ra không khớp điều kiện.

### 5.2. Tạo dữ liệu gốc và xác nhận máy tắt sạch

Trong **guest `snap-lab`**, dùng một tệp lab chưa tồn tại:

```bash
sudo test ! -e /var/tmp/snapshot-lab.txt
```

Chỉ khi lệnh trên thành công mới tạo tệp:

```bash
printf 'goc\n' | sudo tee /var/tmp/snapshot-lab.txt
sudo poweroff
```

Trên **host**, xác nhận guest đã tắt rồi xem cấu hình:

```bash
sudo virsh -c qemu:///system domstate snap-lab
sudo virsh -c qemu:///system domblklist snap-lab --details
sudo virsh -c qemu:///system domiflist snap-lab
sudo virsh -c qemu:///system snapshot-list snap-lab
sudo virsh -c qemu:///system dominfo snap-lab
```

Chỉ tiếp tục khi trạng thái là `shut off`, không có NIC, không có snapshot và không có managed-save state. `domblklist` phải xác nhận đúng một đĩa ghi theo điều kiện lab.

Khi VM đã tắt và không tiến trình khác sử dụng đĩa:

```bash
sudo qemu-img info --backing-chain /var/lib/libvirt/images/snap-lab.qcow2
df -h /var/lib/libvirt/images
```

Ảnh phải có định dạng `qcow2` và không có backing file. Không dùng `qemu-img` để sửa một ảnh đang được VM chạy sử dụng; cả việc truy vấn ảnh đang thay đổi cũng có thể cho thông tin không nhất quán. [Cảnh báo của QEMU](https://www.qemu.org/docs/master/tools/qemu-img.html)

### 5.3. Chụp mốc offline

Trên **host**:

```bash
sudo virsh -c qemu:///system snapshot-create-as snap-lab \
  moc-goc "Lab offline: tep dang co gia tri goc"
sudo virsh -c qemu:///system snapshot-info snap-lab moc-goc
sudo virsh -c qemu:///system snapshot-dumpxml snap-lab moc-goc
```

Với cấu hình lab này, mốc là snapshot internal của đĩa qcow2 khi guest đã tắt. Kiểm tra XML cho thấy không lưu RAM và đĩa được chụp internal. Không có trạng thái RAM cần tiếp tục; lần chạy tiếp theo là khởi động guest.

Lệnh không dùng `--halt` để thay cho shutdown sạch, cũng không dùng `--quiesce` vì guest đã tắt. Nếu backend không hỗ trợ hoặc mốc không có phạm vi như dự kiến, dừng bài lab.

### 5.4. Tạo thay đổi rồi rollback

Trên **host**:

```bash
sudo virsh -c qemu:///system start snap-lab
```

Trong console của **guest `snap-lab`**:

```bash
printf 'sau-snapshot\n' | sudo tee /var/tmp/snapshot-lab.txt
cat /var/tmp/snapshot-lab.txt
sudo poweroff
```

Kết quả trước khi tắt phải là `sau-snapshot`. Trên **host**, kiểm tra lại:

```bash
sudo virsh -c qemu:///system domstate snap-lab
```

Chỉ sau khi có `shut off`, thực hiện:

> **Rollback làm mất thay đổi sau mốc.** Trong bài này, thay đổi cần bỏ là giá trị thử nghiệm `sau-snapshot`. Không thực hiện nếu có dữ liệu mới cần giữ.

```bash
sudo virsh -c qemu:///system snapshot-revert snap-lab moc-goc
sudo virsh -c qemu:///system start snap-lab
```

Trong **guest**:

```bash
cat /var/tmp/snapshot-lab.txt
sudo poweroff
```

Kết quả phải trở lại `goc`. Nếu không, không đánh dấu rollback thành công.

### 5.5. Bỏ mốc lab rồi tạo bản clone độc lập

Sau khi kiểm chứng và chấp nhận bỏ mốc `moc-goc`, trên **host** xác nhận VM lại là `shut off`. Sau đó:

```bash
sudo virsh -c qemu:///system snapshot-delete snap-lab moc-goc
sudo virsh -c qemu:///system snapshot-list snap-lab
```

Danh sách phải không còn snapshot. Xóa mốc không có nghĩa quay về mốc; rollback và xóa snapshot là hai thao tác khác nhau. Không dùng `--metadata` trong bước này vì mục tiêu là bỏ snapshot internal của lab, không chỉ bỏ bản ghi quản lý.

Tạo clone từ trạng thái hiện tại đã kiểm chứng, khi nguồn vẫn tắt:

```bash
sudo virt-clone --connect qemu:///system \
  --original snap-lab \
  --name snap-lab-copy \
  --file /var/lib/libvirt/images/snap-lab-copy.qcow2
```

Lệnh dùng tệp đích mới, không dùng tùy chọn tái sử dụng dữ liệu hay thay thế một domain hiện có. Nếu đích trùng, dừng và xem lại, không ghi đè.

Kiểm tra bản clone **trước khi khởi động**:

```bash
sudo virsh -c qemu:///system domstate snap-lab-copy
sudo virsh -c qemu:///system domblklist snap-lab-copy --details
sudo virsh -c qemu:///system domiflist snap-lab-copy
sudo virsh -c qemu:///system domuuid snap-lab
sudo virsh -c qemu:///system domuuid snap-lab-copy
sudo qemu-img info --backing-chain /var/lib/libvirt/images/snap-lab-copy.qcow2
```

Tiêu chí: clone đang tắt, UUID khác nguồn, không có NIC, dùng tệp đích riêng và không có backing file trỏ về ảnh nguồn. Nếu chưa đạt, không coi đây là full clone độc lập. Bài lab chủ ý bỏ snapshot trước khi clone để không coi lịch sử snapshot của nguồn là một phần cần chuyển sang máy mới.

### 5.6. Kiểm chứng bằng một thay đổi riêng trên clone

Trên **host**, khởi động `snap-lab-copy`. Trong console của **clone**:

```bash
cat /var/tmp/snapshot-lab.txt
printf 'chi-o-clone\n' | sudo tee /var/tmp/snapshot-lab.txt
sudo poweroff
```

Lần đọc đầu phải là `goc`. Khi clone đã tắt sạch, khởi động **máy nguồn `snap-lab`** và đọc lại tệp trong console của nguồn:

```bash
cat /var/tmp/snapshot-lab.txt
sudo poweroff
```

Nguồn phải vẫn là `goc`, không phải `chi-o-clone`.

Kết thúc với cả hai VM đã tắt. Bản clone vẫn chỉ là máy thử cô lập; chưa được chuẩn bị định danh để đưa lên mạng. Không xóa VM hay ảnh đĩa trong bài này. Khi dọn lab sau đó, kiểm tra riêng tên domain, đường dẫn và quyền sở hữu của từng tài nguyên trước khi xóa.

## 6. Quy trình vận hành ngoài phòng lab

### Trước khi chụp

1. Xác định mục tiêu, thời hạn giữ và dữ liệu có thể chấp nhận mất nếu rollback.
2. Liệt kê toàn bộ đĩa, lớp backing, RAM và dữ liệu nằm ngoài VM.
3. Chọn cách đạt tính nhất quán: dừng sạch có kiểm soát, hoặc quy trình quiesce/backup được ứng dụng hỗ trợ.
4. Kiểm tra dung lượng trống, job đang chạy và khả năng khôi phục của đúng phiên bản công cụ.
5. Ghi lại mốc thời gian, phạm vi, trạng thái dịch vụ và bằng chứng thao tác thành công.

### Trước khi khôi phục

- Giữ lại dữ liệu hiện tại cần bảo toàn bằng một phương án riêng đã xác minh.
- Cô lập mạng và phối hợp với các dịch vụ liên quan; không đưa hai máy cùng định danh lên mạng.
- Kiểm tra snapshot có đủ đĩa và trạng thái cần thiết, không chỉ có metadata.
- Không ép `--force` để bỏ qua cảnh báo khi chưa hiểu nguyên nhân.
- Sau khôi phục, kiểm tra ứng dụng, dữ liệu và giao dịch, không chỉ màn hình đăng nhập.

### Trong thời gian giữ snapshot

Theo dõi dung lượng thực còn trống và thời gian lưu mốc. Các khối bị thay đổi có thể làm phần snapshot hoặc overlay tăng lên; VM ghi nhiều dữ liệu có thể làm đầy kho đĩa.

Không tự `rm` một overlay để giải phóng chỗ. Hợp nhất chuỗi external là một công việc quản lý block job/backing chain riêng, không phải thao tác xóa tệp thông thường. Bài này không đưa lệnh hợp nhất để tránh áp dụng nhầm cho một chuỗi chưa được khảo sát.

## 7. Dấu hiệu lỗi và hướng kiểm tra

| Hiện tượng | Kiểm tra trước tiên |
|---|---|
| Snapshot báo không hỗ trợ | Loại storage, định dạng ảnh, trạng thái guest và hỗ trợ của phiên bản đang dùng |
| Snapshot dùng quiesce thất bại | Guest Agent có hoạt động và kênh kết nối có sẵn không; không bỏ quiesce mà giữ nguyên tuyên bố “application-consistent” |
| Clone mất dữ liệu hoặc không boot | Đã sao đủ đĩa, đủ backing chain và dùng đúng trạng thái nguồn tắt chưa |
| Kho đĩa tăng nhanh | Dung lượng thực của snapshot/overlay, tốc độ thay đổi dữ liệu và các mốc giữ quá lâu |
| Clone xung đột mạng | Không chỉ MAC; kiểm tra IP tĩnh, hostname, machine-id và cấu hình dịch vụ |
| Guest boot được nhưng ứng dụng lỗi | Nhật ký khôi phục, phạm vi dữ liệu/WAL, trạng thái các đĩa và dịch vụ ngoài VM |

Một kiểm tra cấu trúc ảnh đĩa không thay thế kiểm tra tính đúng đắn của ứng dụng. Một VM khởi động được cũng chưa chứng minh backup phục hồi đủ dữ liệu.

## 8. Tự kiểm tra

1. Vì sao một snapshot trên cùng ổ vật lý không bảo vệ được trước hỏng ổ?
2. Overlay có đủ để chuyển một linked clone sang host khác không?
3. Vì sao đóng băng filesystem chưa chắc tạo snapshot nhất quán ở mức ứng dụng?
4. Trong bài lab, điều gì chứng minh rollback và điều gì chứng minh clone độc lập?
5. Vì sao clone có UUID mới vẫn chưa nên được đưa ngay lên mạng?

### Gợi ý đối chiếu

1. Snapshot và dữ liệu nguồn vẫn chung điểm hỏng; cần bản sao được bảo vệ ở nơi phù hợp.
2. Không mặc nhiên đủ. Phải có mọi lớp được tham chiếu hoặc tạo bản sao đầy đủ đã kiểm chứng.
3. Ứng dụng có thể còn bộ đệm hoặc giao dịch riêng; cần quy trình do ứng dụng hỗ trợ.
4. Rollback: giá trị trở lại `goc`. Clone: đĩa riêng không phụ thuộc nguồn, UUID mới, và sửa tệp ở clone không đổi tệp nguồn.
5. UUID là định danh phía hypervisor; IP, machine-id, SSH host keys và thông tin dịch vụ trong guest có thể vẫn giống nguồn.

## Tổng kết

Snapshot là mốc quay lui có phạm vi cụ thể, không phải lời hứa bảo vệ mọi dữ liệu. Clone tạo máy mới nhưng phải kiểm tra cả phụ thuộc đĩa lẫn định danh trong guest. Quyết định quan trọng nhất là **cần phục hồi dữ liệu nào, ở mức nhất quán nào, và đã kiểm chứng bằng cách nào**.
