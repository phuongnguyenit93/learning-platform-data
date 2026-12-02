# Đĩa ảo, snapshot máy ảo và tính nhất quán của dữ liệu

Máy ảo (virtual machine, VM) nhìn thấy ổ đĩa như một thiết bị block thông thường, nhưng dữ liệu của ổ đĩa đó thường được lưu trong một file image hoặc volume do hypervisor quản lý. Khi cần thử nâng cấp hệ điều hành, thay đổi cấu hình hoặc phục hồi sau lỗi, quản trị viên có thể tạo **snapshot** để giữ lại trạng thái tại một thời điểm và quay lại khi cần.

Snapshot giúp tạo điểm khôi phục nhanh, nhưng việc có một snapshot không tự chứng minh dữ liệu bên trong VM nhất quán. Một snapshot có thể chỉ bảo đảm trạng thái đĩa giống như máy vừa mất điện; ứng dụng đang ghi dở có thể cần tự phục hồi. Muốn có bản chụp nhất quán với filesystem hoặc database, cần phối hợp flush dữ liệu, tạm dừng ghi (quiesce) và chụp các đĩa liên quan tại cùng một mốc.

Bài học này kết nối ba lớp: **virtual disk** (đĩa ảo), **snapshot/checkpoint** (điểm chụp trạng thái) và **data consistency** (tính nhất quán dữ liệu). Các ví dụ dùng QEMU/KVM và libvirt để minh họa; nguyên tắc tương tự xuất hiện trong VMware, Hyper-V và các nền tảng cloud, dù tên gọi và semantics cụ thể khác nhau.

## 1. Đĩa ảo là gì?

Đĩa ảo là thiết bị lưu trữ block được hypervisor trình bày cho hệ điều hành khách (guest OS). Guest có thể phân vùng, tạo filesystem, cài hệ điều hành và ghi dữ liệu như trên ổ đĩa vật lý. Hypervisor ánh xạ các thao tác đọc/ghi block đó tới một file image, logical volume hoặc thiết bị lưu trữ ở host.

```mermaid
flowchart TD
    A[Application trong guest] --> B[Guest filesystem]
    B --> C[Virtual block device]
    C --> D[Hypervisor / virtual storage controller]
    D --> E[Virtual disk image hoặc host volume]
    E --> F[Host filesystem / storage pool]
    F --> G[SSD, HDD, SAN hoặc distributed storage]
```

Đĩa ảo tạo một lớp trừu tượng giữa guest và phần cứng lưu trữ. Guest thường không cần biết dữ liệu thực nằm trong file qcow2, VMDK, VHDX hay một volume trên storage array.

## 2. Các định dạng virtual disk phổ biến

| Định dạng | Nền tảng thường gặp | Đặc điểm khái quát |
| --- | --- | --- |
| RAW | QEMU/KVM và nhiều hypervisor | Ánh xạ block đơn giản, ít metadata; có thể dùng file sparse tùy filesystem host. |
| QCOW2 | QEMU/KVM | Có metadata, hỗ trợ backing file, thin allocation và internal snapshot theo khả năng định dạng/phiên bản. |
| VMDK | VMware và một số nền tảng khác | Có nhiều biến thể và cách tổ chức extent; thường gặp trong VM VMware. |
| VHD/VHDX | Microsoft Hyper-V và công cụ liên quan | Hỗ trợ disk image; VHDX là định dạng mới hơn VHD, có khả năng mở rộng và metadata tốt hơn. |
| VDI | VirtualBox | Định dạng đĩa ảo riêng của VirtualBox, có thể hỗ trợ dynamic allocation. |

Không nên đánh giá định dạng chỉ bằng phần mở rộng. Cần biết image thực sự là loại nào, có backing file hay không, có mã hóa hay không và hypervisor nào đang quản lý nó.

### RAW và image có metadata

RAW biểu diễn nội dung block theo cách trực tiếp, nên dễ chuyển đổi và thường có ít overhead định dạng. Tuy vậy, khả năng snapshot, sparse allocation hoặc metadata phụ thuộc storage bên dưới và công cụ quản lý.

QCOW2 lưu metadata để ánh xạ guest block tới cluster dữ liệu trong file. Nó có thể hỗ trợ backing file để tạo overlay, giúp snapshot theo cơ chế copy-on-write. Đổi lại, việc tra cứu qua nhiều lớp metadata hoặc backing chain sâu có thể ảnh hưởng hiệu năng.

### Kiểm tra image

Với QEMU, có thể xem định dạng, virtual size, actual size và backing file bằng:

```bash
qemu-img info vm-disk.qcow2
qemu-img info --backing-chain vm-overlay.qcow2
```

`virtual size` là dung lượng mà guest nhìn thấy; `disk size` hoặc actual allocation là lượng dung lượng host đang dùng tại thời điểm kiểm tra. Hai giá trị có thể rất khác nhau với thin-provisioned image.

## 3. Thin provisioning và thick provisioning

**Provisioning** mô tả cách dung lượng của đĩa ảo được cấp trên storage vật lý.

- **Thick provisioned:** storage dành trước dung lượng cho đĩa theo cách triển khai của hypervisor/storage. Guest có thể nhìn thấy toàn bộ dung lượng đã cấu hình và host đã cam kết phần lớn hoặc toàn bộ dung lượng đó.
- **Thin provisioned:** guest nhìn thấy dung lượng logic lớn, nhưng host chỉ cấp block vật lý khi dữ liệu được ghi hoặc theo cơ chế cấp phát của storage.

Ví dụ, một VM có đĩa ảo 500 GB nhưng mới ghi 80 GB. Thin image có thể chỉ chiếm gần 80 GB cộng metadata và overhead; thick image có thể đã dành trước gần 500 GB.

| Tiêu chí | Thin | Thick |
| --- | --- | --- |
| Dung lượng host ban đầu | Thường thấp hơn | Thường được dành trước nhiều hơn |
| Hiệu quả sử dụng storage | Cao khi guest dùng ít hơn dung lượng logic | Dễ dự báo mức dung lượng đã cấp |
| Rủi ro vận hành | Overcommit; host có thể hết chỗ khi VM tiếp tục ghi | Ít bất ngờ hơn về allocation nếu đã reserve đúng |
| Snapshot/delta | Có thể tăng nhanh theo lượng block thay đổi | Snapshot vẫn có thể cần dung lượng bổ sung |

Thin provisioning không tạo ra dung lượng vật lý. Nếu tổng dung lượng logic cấp cho VM vượt xa dung lượng thực, host hoặc datastore có thể hết chỗ. Khi đó, nhiều VM có thể bị pause, lỗi ghi hoặc hỏng dữ liệu cùng lúc.

## 4. Luồng ghi dữ liệu qua các lớp

Một thao tác ghi từ ứng dụng trong guest có thể đi qua nhiều bộ đệm:

1. Ứng dụng ghi dữ liệu.
2. Guest filesystem cập nhật page cache, journal hoặc metadata.
3. Guest block layer gửi request qua virtual storage controller.
4. Hypervisor xử lý request và có thể dùng cache của host.
5. Host filesystem hoặc storage layer ghi dữ liệu xuống thiết bị.
6. Controller/drive có thể có write cache riêng.

Do đó, một lần `write()` thành công trong ứng dụng không nhất thiết có nghĩa dữ liệu đã nằm bền vững trên media. Để bảo vệ dữ liệu trước mất điện hoặc crash, filesystem và ứng dụng dựa vào flush, barrier, FUA hoặc cơ chế đồng bộ tương ứng; hypervisor và storage phải truyền đúng semantics đó xuống lớp dưới.

### Write cache và flush

Guest có thể yêu cầu flush để bảo đảm các ghi trước đó được đẩy tới một mốc bền vững. Nếu một lớp ở giữa báo đã hoàn tất khi dữ liệu vẫn chỉ nằm trong volatile cache, snapshot hoặc recovery sau sự cố có thể thiếu những ghi mà guest tin rằng đã commit.

Chất lượng durability phụ thuộc cấu hình cache của guest, hypervisor, host filesystem, storage controller và thiết bị. Không nên tắt flush hoặc bật write-back cache chỉ để tăng benchmark nếu không có bảo vệ nguồn điện hoặc cơ chế bảo đảm dữ liệu tương ứng.

## 5. Snapshot máy ảo là gì?

**Snapshot** giữ lại một góc nhìn về trạng thái của VM hoặc một hay nhiều virtual disk tại một thời điểm. Hypervisor thường dùng copy-on-write (COW) hoặc cơ chế storage snapshot tương đương để tránh phải sao chép toàn bộ đĩa ngay khi tạo snapshot.

Snapshot có thể bao gồm:

- Trạng thái một hoặc nhiều virtual disk.
- Cấu hình VM tại thời điểm chụp, tùy nền tảng.
- Trạng thái RAM và thiết bị ảo nếu tạo checkpoint có memory state.
- Metadata để quản lý quan hệ giữa snapshot và disk image.

Một snapshot chỉ chụp disk state không tự chứa RAM của guest. Một checkpoint có memory state có thể lưu thêm trạng thái RAM/CPU/device để tiếp tục từ trạng thái đang chạy hoặc tạm dừng, nếu hypervisor hỗ trợ và cấu hình phù hợp.

### Snapshot khác backup

Snapshot thường được tạo nhanh và hữu ích cho rollback ngắn hạn. Nhưng snapshot có thể vẫn phụ thuộc vào cùng datastore, host hoặc backing chain với VM gốc. Nếu storage đó hỏng hoặc bị mã hóa bởi ransomware, VM và snapshot có thể cùng mất.

Backup cần có bản sao độc lập, retention và quy trình restore đã kiểm thử. Snapshot có thể là một bước trong quy trình backup, nhưng một snapshot đơn lẻ không thay thế backup.

## 6. Copy-on-write và snapshot chain

Với cơ chế external snapshot dựa trên backing file, image gốc được giữ làm lớp nền và các lần ghi mới chuyển sang một overlay/delta file. Khi guest đọc block:

1. Hypervisor kiểm tra block trong lớp mới nhất.
2. Nếu block đã được ghi ở overlay, đọc từ overlay.
3. Nếu chưa có, lần lượt tìm trong backing file cho tới lớp chứa block.

Khi guest ghi block sau snapshot, dữ liệu mới được ghi vào lớp delta hiện hành. Bản dữ liệu cũ vẫn có thể được đọc từ lớp cha khi cần khôi phục snapshot trước đó.

```mermaid
flowchart TD
    VM[Guest virtual disk] --> D2[Current overlay: delta-02]
    D2 -->|Block chưa có| D1[Previous overlay: delta-01]
    D1 -->|Block chưa có| B[Base image]
    D2 --> W[New writes go to current overlay]
```

Một chain có thể trông như sau:

```text
base.qcow2
   └── snap-01.qcow2
          └── snap-02.qcow2
                 └── active.qcow2
```

Các lớp phụ thuộc lẫn nhau. Nếu xóa hoặc di chuyển một backing file mà không cập nhật chain, image phía trên có thể không đọc được dữ liệu.

### Internal và external snapshot

- **Internal snapshot:** metadata và trạng thái snapshot được lưu bên trong một disk image có hỗ trợ tính năng này, ví dụ một số image QCOW2.
- **External snapshot:** tạo image/delta mới bên ngoài; VM tiếp tục ghi vào lớp mới, còn image cũ trở thành backing layer.

Hypervisor có thể dùng snapshot của storage array hoặc cơ chế riêng khác. Không phải mọi snapshot đều được biểu diễn thành chuỗi file QCOW2.

## 7. Snapshot đĩa và checkpoint có memory state

| Loại | Thành phần được lưu | Khi restore |
| --- | --- | --- |
| Disk-only snapshot | Trạng thái virtual disk tại mốc chụp | VM thường khởi động lại từ disk state đã chụp; RAM đang chạy không được khôi phục. |
| Snapshot có memory state | Disk state cùng RAM/CPU/device state theo hỗ trợ hypervisor | Có thể tiếp tục VM từ trạng thái đang chạy hoặc paused tại thời điểm chụp. |
| VM configuration checkpoint | Có thể lưu cấu hình thiết bị/VM cùng disk hoặc memory tùy nền tảng | Khôi phục một tập trạng thái rộng hơn; semantics phụ thuộc sản phẩm. |

Snapshot có memory state hữu ích khi cần quay lại trạng thái đang chạy, nhưng nó không tự làm ứng dụng bên trong nhất quán. Nếu RAM chứa dữ liệu chưa flush, snapshot có thể giữ cả dữ liệu trong RAM và trạng thái đĩa tương ứng; việc restore phải khôi phục đúng cặp trạng thái đó.

Disk-only snapshot thường phù hợp cho điểm khôi phục sau nâng cấp hoặc thay đổi cấu hình, miễn là dữ liệu trên disk đã được quiesce hoặc ứng dụng chấp nhận crash recovery.

Tên gọi của vendor khác nhau: “snapshot”, “checkpoint”, “standard checkpoint” hoặc “production checkpoint” có thể có semantics riêng. Luôn xác định rõ snapshot có bao gồm RAM không và guest được quiesce theo cách nào.

## 8. Ba mức tính nhất quán của snapshot

Không phải snapshot nào cũng có cùng mức bảo đảm. Có thể phân biệt ba mức khái quát:

### Crash-consistent

Snapshot crash-consistent tương tự trạng thái đĩa tại thời điểm máy bị mất điện đột ngột. Các block đã được ghi tới storage theo semantics của hypervisor có thể được giữ, nhưng dữ liệu còn trong RAM hoặc cache chưa flush có thể mất.

Filesystem có journal thường có thể replay journal khi boot lại. Tuy vậy, ứng dụng có thể cần phục hồi transaction chưa hoàn tất. Crash-consistent thường là mức cơ bản khi snapshot disk mà không phối hợp với guest.

### Filesystem-consistent

Snapshot filesystem-consistent cố gắng đưa filesystem về trạng thái có thể mount và phục hồi sạch hơn bằng cách flush dữ liệu/metadata và tạm dừng ghi trong lúc chụp. Trên Linux, cơ chế `fsfreeze` có thể đóng băng filesystem để các ghi mới bị chặn trong thời gian snapshot. Guest agent của hypervisor có thể điều phối freeze/thaw.

Filesystem-consistent không đồng nghĩa database hoặc ứng dụng đã hoàn tất transaction. Một database có thể đang có nhiều buffer nội bộ trong RAM mà filesystem không hiểu.

### Application-consistent

Snapshot application-consistent phối hợp với ứng dụng để flush/checkpoint hoặc tạm dừng hoạt động ghi theo giao thức riêng. Ví dụ:

- Database tạo checkpoint hoặc dùng online backup API.
- Dịch vụ ghi file hoàn tất transaction và flush dữ liệu.
- Windows dùng Volume Shadow Copy Service (VSS) cùng các VSS writer để quiesce ứng dụng hỗ trợ.
- Ứng dụng phân tán dừng nhận lệnh ghi hoặc tạo checkpoint logic trước khi chụp.

Application-consistent là mức phù hợp khi cần khôi phục trạng thái nghiệp vụ, nhưng phải được ứng dụng hoặc agent hỗ trợ; hypervisor không thể tự hiểu mọi định dạng dữ liệu.

| Mức | Điều được phối hợp | Điều vẫn cần lưu ý |
| --- | --- | --- |
| Crash-consistent | Điểm chụp block theo semantics storage | Ứng dụng có thể phải crash recovery; cache chưa flush có thể mất. |
| Filesystem-consistent | Flush/freeze filesystem trong lúc chụp | Database/app có thể chưa ở application checkpoint. |
| Application-consistent | Ứng dụng flush/checkpoint/quiesce theo giao thức | Cần kiểm tra tất cả dịch vụ và volume liên quan cùng được phối hợp. |

## 9. Quiescing guest trước khi snapshot

**Quiesce** là tạm dừng hoặc điều phối ghi để tạo một điểm chụp nhất quán. Một quy trình điển hình:

1. Hypervisor yêu cầu guest agent bắt đầu chuẩn bị snapshot.
2. Ứng dụng/database flush hoặc tạo checkpoint nếu có tích hợp.
3. Guest filesystem flush dữ liệu và được freeze.
4. Hypervisor tạo snapshot cho các disk cần thiết.
5. Guest filesystem được thaw và ứng dụng tiếp tục ghi.
6. Hypervisor/guest agent báo kết quả và log lại trạng thái.

```mermaid
sequenceDiagram
    participant H as Hypervisor
    participant G as Guest agent
    participant A as Application / DB
    participant F as Guest filesystem
    H->>G: Request quiesce
    G->>A: Flush / checkpoint (nếu tích hợp)
    A-->>G: Ready
    G->>F: Freeze filesystems
    F-->>G: Frozen
    G-->>H: Quiesced
    H->>H: Create disk snapshot(s)
    H->>G: Request thaw
    G->>F: Unfreeze filesystems
    F-->>G: Writable
    G-->>H: Guest resumed
```

Nếu guest agent không chạy, thiếu quyền hoặc filesystem không hỗ trợ freeze, thao tác quiesce có thể thất bại. Hypervisor có thể từ chối snapshot hoặc tạo snapshot không quiesced tùy cấu hình; không được mặc định kết quả là application-consistent.

Không nên freeze filesystem thủ công rồi quên thaw. Nếu tiến trình snapshot bị lỗi giữa chừng, guest có thể bị treo ghi. Dùng orchestration/guest agent có timeout và cơ chế thaw khi lỗi.

## 10. Ví dụ quiesce bằng guest agent

Với QEMU guest agent trên Linux, libvirt có thể yêu cầu freeze filesystem trong lúc tạo disk-only snapshot:

```bash
virsh snapshot-create-as vm01 before-maintenance \
  --disk-only --atomic --quiesce
```

Đây là ví dụ cho môi trường libvirt hỗ trợ các tùy chọn đó. `--quiesce` cần QEMU guest agent đang hoạt động trong guest và guest phải hỗ trợ thao tác freeze/thaw. `--atomic` yêu cầu thao tác snapshot disk được thực hiện theo semantics atomic mà driver hỗ trợ. Hãy kiểm tra cấu hình VM, loại disk và phiên bản libvirt trước khi dùng trong production.

Có thể xem snapshot do libvirt quản lý bằng:

```bash
virsh snapshot-list vm01
virsh snapshot-info vm01 before-maintenance
```

Trên Windows guest, guest integration có thể phối hợp VSS để yêu cầu các ứng dụng hỗ trợ VSS writer tạo trạng thái nhất quán. Chỉ có VSS service hoặc guest tools được cài đặt chưa chắc mọi ứng dụng đều có writer hoạt động; cần kiểm tra trạng thái writer và kết quả snapshot.

## 11. Database và tính nhất quán application-level

Database thường dùng write-ahead log (WAL), transaction log hoặc cơ chế tương đương để phục hồi transaction. Nếu database lưu data file và log trên các virtual disk khác nhau, snapshot riêng từng đĩa tại hai thời điểm khác nhau có thể tạo ra một tổ hợp không hợp lệ.

Ví dụ:

- Data volume được snapshot lúc 10:00:00.
- WAL volume được snapshot lúc 10:00:05.
- Transaction commit diễn ra giữa hai mốc.

Khi restore, data file và WAL có thể không phản ánh cùng một thời điểm. Database có thể từ chối khởi động, cần recovery đặc biệt hoặc mất transaction đã commit tùy thứ tự ghi và semantics của storage.

Các cách giảm rủi ro:

- Dùng database-native backup hoặc snapshot integration.
- Tạo checkpoint và flush theo hướng dẫn của database.
- Đặt data, WAL và các volume liên quan trong cùng một consistency group snapshot nếu storage/hypervisor hỗ trợ.
- Dùng backup tool hiểu database và log chain.
- Kiểm tra restore bằng cách khởi động database trên bản phục hồi và chạy integrity check phù hợp.

Không nên tự suy ra rằng `fsfreeze` đủ để tạo database-consistent snapshot. Nó có thể bảo vệ filesystem state nhưng không thay thế giao thức backup/checkpoint của database.

## 12. Snapshot nhiều đĩa và consistency group

Một VM có thể có nhiều virtual disk:

- Disk 0: hệ điều hành.
- Disk 1: database data.
- Disk 2: transaction log/WAL.
- Disk 3: dữ liệu ứng dụng.

Nếu mỗi disk được snapshot độc lập, thời điểm chụp có thể lệch nhau. Khi ứng dụng cần các disk nhất quán với nhau, cần **atomic multi-disk snapshot** hoặc **consistency group** được hypervisor/storage hỗ trợ.

```mermaid
flowchart TD
    A[Quiesce application / guest] --> B[Flush relevant filesystems]
    B --> C[Coordinated snapshot operation]
    C --> D[Snapshot OS disk]
    C --> E[Snapshot data disk]
    C --> F[Snapshot WAL disk]
    D --> G[Consistent recovery point]
    E --> G
    F --> G
    G --> H[Thaw and resume guest]
```

Atomic ở tầng hypervisor chỉ nói về cách tạo các snapshot theo thao tác được hỗ trợ; nó không tự đảm bảo ứng dụng đã quiesce đúng. Muốn application consistency, phải phối hợp cả application quiesce lẫn nhóm disk snapshot.

## 13. Tạo overlay và xem backing chain với QEMU

Với VM đã tắt và image QCOW2 nền `base.qcow2`, có thể tạo một overlay mới để minh họa copy-on-write:

```bash
qemu-img create -f qcow2 -F qcow2 \
  -b base.qcow2 overlay-01.qcow2

qemu-img info --backing-chain overlay-01.qcow2
```

Lệnh đầu tạo image mới tham chiếu backing file. Khi VM dùng overlay, các ghi mới đi vào overlay; dữ liệu chưa được ghi ở overlay được đọc từ base. Đây là ví dụ thao tác image offline, không phải hướng dẫn thay thế snapshot manager cho VM đang chạy.

Không chạy `qemu-img` để sửa hoặc chuyển đổi image đang được VM sử dụng đồng thời nếu hypervisor không bảo đảm thao tác đó an toàn. Với VM đang chạy, dùng API/CLI của hypervisor hoặc storage platform để quản lý snapshot và block job.

## 14. Restore hoặc revert snapshot

**Revert** đưa VM hoặc disk về trạng thái của snapshot đã chọn. Các ghi phát sinh sau snapshot có thể bị bỏ khỏi trạng thái đang hoạt động, tùy cách hypervisor tổ chức chain và thao tác revert.

Trước khi revert:

1. Xác định snapshot nào chứa trạng thái cần khôi phục.
2. Kiểm tra snapshot có gồm RAM hay chỉ disk.
3. Kiểm tra snapshot bao gồm đủ mọi disk và cấu hình VM cần thiết.
4. Xác nhận dữ liệu phát sinh sau snapshot có thể bị mất hoặc đã được sao lưu.
5. Nếu cần, tắt VM hoặc dùng quy trình revert online được hypervisor hỗ trợ.
6. Restore trong môi trường cô lập trước nếu có nguy cơ ghi đè dữ liệu production.
7. Boot guest, kiểm tra filesystem, database và dịch vụ trước khi đưa trở lại phục vụ.

Revert snapshot không giống khôi phục một file riêng lẻ. Nó có thể đưa toàn bộ disk về trạng thái cũ và làm mất các thay đổi hợp lệ được tạo sau thời điểm snapshot.

## 15. Xóa snapshot và consolidate/merge

Xóa một snapshot khỏi giao diện không phải lúc nào cũng đồng nghĩa xóa một file delta ngay lập tức. Hypervisor có thể cần **merge/consolidate** dữ liệu của delta vào parent hoặc chuyển chain để giữ lại trạng thái hiện tại.

Ví dụ chain:

```text
base.qcow2 <- snap-01.qcow2 <- snap-02.qcow2 <- active.qcow2
```

Khi xóa `snap-01`, hệ thống phải bảo toàn dữ liệu mà `snap-02` và `active` đang phụ thuộc. Công việc có thể cần đọc/ghi lượng dữ liệu lớn, tiêu thụ I/O và dung lượng tạm.

Quy tắc an toàn:

- Dùng snapshot manager của hypervisor để xóa hoặc consolidate.
- Không tự xóa file delta/backing file bằng `rm` khi chưa hiểu chain.
- Kiểm tra dung lượng datastore và thời gian cần cho merge.
- Không ngắt host hoặc storage trong lúc consolidation nếu không có quy trình recovery được hỗ trợ.
- Xác minh chain sau thao tác và kiểm tra VM đọc/ghi bình thường.

Trong QEMU/libvirt, external snapshot có thể cần block commit hoặc block pull để hợp nhất chain. Chọn thao tác nào phụ thuộc lớp dữ liệu cần giữ và trạng thái active image; cần kiểm tra tài liệu đúng phiên bản trước khi thực hiện.

## 16. Snapshot chain ảnh hưởng hiệu năng và dung lượng

Snapshot chain sâu có thể làm tăng số lớp phải kiểm tra khi đọc block chưa có ở lớp mới nhất. Nhiều delta cũng làm metadata phức tạp và tăng chi phí quản lý.

Các tác động thường gặp:

- Read latency tăng khi phải tra cứu nhiều backing layer.
- Write amplification và metadata update tăng.
- Delta file tăng nhanh khi workload ghi nhiều block khác nhau.
- Consolidation tạo I/O lớn và cạnh tranh với workload VM.
- Backup/replication phải hiểu chain để lấy đủ dữ liệu.
- Mất một backing file có thể làm các lớp phía trên không đọc được.

Không có một độ sâu chain tối đa đúng cho mọi hypervisor. Nên đặt giới hạn vận hành, theo dõi tuổi snapshot và consolidate theo lịch thay vì để chain tăng vô hạn.

## 17. Snapshot, thin provisioning và nguy cơ hết dung lượng

Snapshot COW thường tăng dung lượng theo lượng block bị thay đổi sau snapshot. Một VM có đĩa logic 1 TB nhưng đang dùng 200 GB vẫn có thể tạo delta lớn nếu workload liên tục ghi và thay thế nhiều block.

Trong môi trường thin-provisioned, có thể xảy ra hai mức overcommit:

- Dung lượng logic cấp cho tất cả VM lớn hơn dung lượng vật lý của datastore.
- Snapshot/delta tăng nhanh hơn dự báo, làm datastore đầy dù guest vẫn báo còn nhiều dung lượng.

Khi datastore gần đầy, hypervisor có thể không ghi được delta mới. Điều này có thể làm VM pause, I/O error hoặc gây rủi ro dữ liệu. Vì vậy cần theo dõi:

- Dung lượng thực còn trống ở datastore/volume.
- Tốc độ tăng của snapshot delta.
- Tổng dung lượng logical provisioned so với physical capacity.
- Snapshot tồn tại lâu và chain sâu.
- Cảnh báo write latency và storage queue.

Đừng chỉ dựa vào `df` bên trong guest. Guest thấy filesystem riêng; host cần quan sát datastore thực sự chứa virtual disk và delta.

## 18. TRIM/discard và thu hồi block trống

Khi guest xóa file, filesystem đánh dấu block là trống nhưng hypervisor không nhất thiết biết block đó không còn cần. Với hỗ trợ **TRIM/discard/UNMAP**, guest có thể thông báo các block không dùng để tầng ảo hóa/storage thu hồi hoặc tái sử dụng.

Luồng khái quát:

1. Guest filesystem xóa file và đánh dấu block trống.
2. Guest phát discard/TRIM qua block device.
3. Virtual controller/hypervisor nhận yêu cầu nếu được cấu hình hỗ trợ.
4. Virtual disk/storage pool đánh dấu block có thể thu hồi.
5. Host storage có thể giảm allocation thực tế hoặc dùng lại block.

Discard không phải lúc nào cũng làm file image nhỏ đi ngay. Kết quả phụ thuộc format, storage pool, backing chain, snapshot và cách hypervisor thực hiện reclaim. Khi snapshot còn giữ bản cũ của block, block đó vẫn có thể cần thiết cho việc revert.

Không bật discard một cách máy móc nếu storage backend hoặc workload không hỗ trợ đúng; cần kiểm tra semantics, hiệu năng và yêu cầu bảo mật của nền tảng.

## 19. Snapshot và bảo mật dữ liệu

Snapshot có thể chứa toàn bộ dữ liệu guest tại thời điểm chụp, bao gồm:

- File đã xóa khỏi filesystem nhưng block cũ còn trong snapshot.
- Password hash, token, SSH key, certificate và secret trong RAM hoặc disk.
- Database record hoặc dữ liệu cá nhân.
- Thông tin cấu hình mạng và hệ thống.

Do đó:

- Áp dụng quyền truy cập tối thiểu cho snapshot và datastore.
- Mã hóa snapshot/backup khi yêu cầu bảo vệ dữ liệu.
- Quản lý vòng đời khóa mã hóa; mất key có thể làm snapshot không thể phục hồi.
- Không chia sẻ snapshot với người không có quyền truy cập VM gốc.
- Có retention và quy trình xóa an toàn theo chính sách dữ liệu.
- Xem xét snapshot memory như dữ liệu nhạy cảm vì RAM có thể chứa secret đang hoạt động.

Xóa snapshot khỏi danh sách không nhất thiết ghi đè vật lý mọi block cũ trên storage. Nếu cần đáp ứng yêu cầu xóa dữ liệu, phải theo quy trình secure deletion của storage/backend và chính sách mã hóa/khóa.

## 20. Snapshot không thay thế backup

| Đặc điểm | Snapshot | Backup |
| --- | --- | --- |
| Mục tiêu | Điểm rollback nhanh hoặc trạng thái tức thời | Khôi phục dữ liệu/VM sau sự cố dài hạn |
| Vị trí | Thường cùng datastore hoặc cùng hệ thống storage | Nên có bản sao độc lập/failure domain khác |
| Phụ thuộc | Có thể phụ thuộc base image và delta chain | Backup tốt cần tự mô tả đủ dữ liệu hoặc có chain được quản lý |
| Retention | Thường ngắn hạn để phục vụ thay đổi/rollback | Có chính sách ngày/tuần/tháng hoặc theo yêu cầu tuân thủ |
| Rủi ro | Hỏng datastore có thể làm mất VM và snapshot cùng lúc | Bản sao độc lập giúp giảm rủi ro sự cố storage/host |
| Kiểm thử | Cần thử revert và kiểm tra ứng dụng | Cần thử restore toàn bộ quy trình, không chỉ xác nhận job thành công |

Một chiến lược tốt có thể dùng snapshot ngắn hạn trước bảo trì, sau đó backup độc lập theo lịch. Snapshot giúp rollback nhanh; backup giúp phục hồi khi snapshot hoặc datastore không còn.

## 21. Quy trình snapshot nhất quán cho VM có database

Giả sử VM có một disk hệ điều hành, một disk data và một disk WAL. Một quy trình có kiểm soát có thể là:

1. Xác định tất cả disk và volume mà database phụ thuộc.
2. Kiểm tra backup gần nhất và dung lượng datastore còn trống.
3. Dùng database-native checkpoint/backup integration để đưa database tới trạng thái có thể chụp.
4. Yêu cầu guest agent freeze các filesystem liên quan.
5. Tạo atomic snapshot/consistency group cho cả OS, data và WAL disk.
6. Thaw guest ngay sau khi snapshot hoàn tất.
7. Xác minh snapshot metadata, disk chain và trạng thái database.
8. Sao chép dữ liệu snapshot/backup tới failure domain độc lập nếu cần retention dài hạn.
9. Thử restore trên VM cô lập, kiểm tra database recovery và tính toàn vẹn nghiệp vụ.
10. Sau khi điểm khôi phục đã được xác nhận, quản lý snapshot ngắn hạn và consolidate theo chính sách.

Nếu database hỗ trợ online backup API hoặc backup tool riêng, ưu tiên làm theo hướng dẫn chính thức của database. Snapshot VM chỉ là một lớp phối hợp với backup ứng dụng, không thay thế semantics của nó.

## 22. Ví dụ: snapshot trước khi nâng cấp hệ điều hành

Một VM chạy dịch vụ nội bộ cần nâng cấp package và kernel. Mục tiêu là có thể quay lại nếu VM không boot hoặc service lỗi.

Quy trình:

1. Kiểm tra backup độc lập gần nhất và khả năng restore.
2. Xác nhận snapshot sẽ bao gồm mọi disk chứa dữ liệu cần rollback.
3. Dừng hoặc quiesce ứng dụng nếu cần tính nhất quán application-level.
4. Tạo snapshot có tên và mô tả rõ thời điểm, lý do, người thực hiện.
5. Thực hiện nâng cấp.
6. Kiểm tra boot, service, log, database và kết nối mạng.
7. Nếu thành công, xóa snapshot qua hypervisor và consolidate theo quy trình.
8. Nếu thất bại, đánh giá dữ liệu phát sinh sau snapshot; revert có thể làm mất các thay đổi đó.
9. Sau revert, kiểm tra filesystem và ứng dụng trước khi đưa VM trở lại production.

Snapshot trước nâng cấp không bảo vệ khỏi lỗi phần cứng của datastore. Không bỏ qua backup độc lập chỉ vì snapshot đã tạo thành công.

## 23. Kiểm tra snapshot và backing chain

Trước và sau snapshot, cần xác minh:

- VM đang dùng đúng virtual disk và backing file.
- Tất cả disk dự kiến đều có snapshot tương ứng.
- Snapshot có memory state hay disk-only.
- Guest quiesce thành công hay chỉ tạo crash-consistent snapshot.
- Chain không có backing file bị thiếu.
- Dung lượng datastore còn đủ cho delta và consolidation.
- Snapshot metadata và mô tả phù hợp với thay đổi thực tế.

Với QEMU image offline:

```bash
qemu-img info --backing-chain active.qcow2
```

Với libvirt:

```bash
virsh snapshot-list vm01
virsh domblklist vm01 --details
```

Các lệnh trên chỉ giúp quan sát một phần trạng thái; cần dùng công cụ quản trị của hypervisor/storage để xác nhận mọi disk, checkpoint và consistency group.

## 24. Khắc phục sự cố snapshot

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Snapshot quiesce thất bại | Guest agent không chạy, VSS writer lỗi, filesystem freeze không thành công | Kiểm tra guest agent/tools, log guest, writer và quyền. |
| Snapshot tạo được nhưng app recovery lỗi | Chỉ crash-consistent hoặc thiếu app checkpoint | Kiểm tra mức consistency, database log và quy trình quiesce. |
| VM chậm sau nhiều snapshot | Backing chain sâu, metadata/I/O tăng | Kiểm tra chain, latency và kế hoạch consolidate. |
| Datastore gần đầy | Delta tăng nhanh, thin overcommit, snapshot giữ block cũ | Xem actual allocation, snapshot age và capacity. |
| VM không mở được image | Thiếu backing file hoặc path chain sai | Dùng công cụ info/backing-chain, khôi phục đúng dependency. |
| Restore boot được nhưng dữ liệu thiếu | Snapshot disk không đồng bộ, bỏ sót volume hoặc commit chưa flush | Kiểm tra consistency group, disk list, application recovery. |
| Xóa snapshot lâu | Cần merge/consolidate lượng delta lớn | Theo dõi block job, I/O và dung lượng tạm; không xóa file thủ công. |

### Datastore đầy khi VM đang chạy

Ưu tiên giữ lại bằng chứng và xác định file/volume nào tăng nhanh. Không xóa delta đang được VM sử dụng. Dùng công cụ hypervisor để đánh giá snapshot chain và kế hoạch giải phóng dung lượng an toàn. Nếu cần thêm storage, thực hiện theo quy trình mở rộng datastore/volume của nền tảng.

### Snapshot chain bị đứt

Không tạo một file backing rỗng cùng tên để làm VM mở được. Việc đó có thể làm mất khả năng đọc dữ liệu thật. Xác định backing file đúng từ metadata, backup hoặc inventory; phục hồi file còn thiếu từ bản sao phù hợp rồi xác minh chain trước khi bật VM.

## 25. Checklist vận hành

Trước khi tạo snapshot:

- Xác định mục tiêu rollback và thời gian giữ snapshot.
- Liệt kê đủ disk, data volume, WAL và dependency liên quan.
- Kiểm tra guest agent, VSS writer hoặc database integration nếu cần quiesce.
- Chọn disk-only hay checkpoint có memory state.
- Chọn mức crash-, filesystem- hay application-consistent.
- Kiểm tra datastore capacity, thin overcommit và chain hiện tại.
- Kiểm tra backup độc lập và quyền truy cập snapshot.

Sau khi tạo snapshot:

- Xác minh snapshot đã được tạo cho đúng VM và tất cả disk cần thiết.
- Kiểm tra guest đã thaw và tiếp tục I/O.
- Kiểm tra log hypervisor/guest và tình trạng ứng dụng.
- Ghi nhận owner, thời điểm, mục đích và hạn xóa snapshot.
- Theo dõi delta growth và datastore free space.
- Nếu snapshot là thành phần backup, xác minh bản sao đã ra storage độc lập và thử restore.

Khi kết thúc:

- Xác nhận có thể xóa snapshot mà không cần rollback nữa.
- Dùng hypervisor để delete/consolidate/merge.
- Theo dõi quá trình hoàn tất và kiểm tra backing chain.
- Xác minh VM hoạt động ổn định sau consolidation.
- Cập nhật inventory và retention record.

## 26. Những hiểu nhầm thường gặp

- **“Snapshot là backup.”** Snapshot thường phụ thuộc cùng datastore và backing chain; backup cần bản sao độc lập và restore test.
- **“Snapshot disk-only luôn application-consistent.”** Disk-only không tự phối hợp với database hoặc flush mọi buffer trong guest.
- **“Filesystem-consistent đồng nghĩa database-consistent.”** Freeze filesystem không thay thế checkpoint/backup API của database.
- **“Snapshot có memory state luôn tốt hơn.”** Memory checkpoint có thể hữu ích để resume, nhưng tăng dung lượng và vẫn cần phối hợp trạng thái ứng dụng.
- **“Thin disk ảo 1 TB đã có 1 TB vật lý.”** Guest virtual size có thể lớn hơn nhiều actual allocation; datastore vẫn có thể hết chỗ.
- **“Xóa snapshot chỉ cần xóa file delta.”** Hypervisor cần giữ dữ liệu trong chain và có thể phải merge/consolidate.
- **“Có snapshot cho disk data là đủ.”** Database có thể còn phụ thuộc WAL, config hoặc disk khác; cần consistency group.
- **“Guest đã freeze thì snapshot chắc chắn thành công.”** Freeze chỉ là một bước; cần xác minh snapshot hoàn tất và guest được thaw.
- **“Snapshot chain sâu không ảnh hưởng.”** Nhiều lớp có thể tăng latency, metadata overhead và rủi ro quản lý.
- **“Revert không làm mất dữ liệu.”** Revert thường bỏ các thay đổi sau snapshot; cần đánh giá dữ liệu mới trước khi thực hiện.

## 27. Bài tập tự kiểm tra

### Bài 1: Virtual size và actual size

Một guest nhìn thấy disk 400 GB nhưng file QCOW2 trên host chỉ chiếm 65 GB. Điều đó có thể giải thích thế nào?

**Lời giải:** Đây có thể là thin/sparse image. `virtual size` là dung lượng guest nhìn thấy; actual allocation phản ánh block host đã cấp tại thời điểm kiểm tra.

### Bài 2: Snapshot chain

Sau khi tạo external snapshot, guest tiếp tục ghi dữ liệu. Dữ liệu mới thường được ghi vào đâu?

**Lời giải:** Ghi vào overlay/delta hiện hành. Block chưa có trong overlay được đọc từ backing layer.

### Bài 3: Mức consistency

Một snapshot được tạo khi guest vẫn ghi, không có guest agent hay application quiesce. Mức consistency nên giả định là gì?

**Lời giải:** Nên coi là crash-consistent theo semantics snapshot/storage, không tự khẳng định filesystem- hoặc application-consistent.

### Bài 4: Database nhiều disk

Database lưu data file và WAL trên hai virtual disk. Nếu snapshot hai disk tại hai thời điểm khác nhau, rủi ro là gì?

**Lời giải:** Hai volume có thể phản ánh các thời điểm khác nhau, khiến data và WAL không tạo thành một recovery point hợp lệ. Cần application checkpoint và coordinated/atomic multi-disk snapshot hoặc backup database-native.

### Bài 5: Snapshot và backup

VM và snapshot cùng nằm trên một datastore. Datastore bị hỏng hoàn toàn. Snapshot có giúp phục hồi không?

**Lời giải:** Có thể không; VM và snapshot cùng failure domain. Cần backup độc lập ở storage hoặc failure domain khác.

### Bài 6: Hết dung lượng khi snapshot

Datastore gần đầy và một VM có delta file tăng nhanh. Có nên xóa trực tiếp file delta đang hoạt động không?

**Lời giải:** Không. Dùng hypervisor để xác định chain và consolidate/delete snapshot đúng quy trình; xóa thủ công có thể làm mất dữ liệu hoặc khiến VM không mở được disk.

## Ghi nhớ

- Virtual disk là thiết bị block ảo được ánh xạ tới image hoặc volume trên host; virtual size khác actual allocation.
- Thin provisioning tiết kiệm dung lượng ban đầu nhưng có nguy cơ overcommit và datastore đầy; snapshot delta cũng tiêu thụ storage.
- Snapshot COW giữ block cũ ở lớp nền và ghi block mới vào overlay; backing chain phải được quản lý nguyên vẹn.
- Disk-only snapshot không chứa RAM; checkpoint có memory state giữ thêm trạng thái VM theo khả năng hypervisor.
- Crash-consistent, filesystem-consistent và application-consistent là ba mức bảo đảm khác nhau.
- Guest agent, filesystem freeze và application/database checkpoint giúp quiesce guest; phải xác minh cả snapshot lẫn thao tác thaw.
- VM nhiều disk cần coordinated/atomic snapshot hoặc consistency group khi dữ liệu phụ thuộc lẫn nhau.
- Snapshot không thay thế backup độc lập; phải thử restore và kiểm tra ứng dụng.
- Revert có thể làm mất mọi thay đổi sau mốc snapshot; delete snapshot có thể cần merge/consolidate.
- Theo dõi chain depth, delta growth, datastore capacity, flush semantics và quyền truy cập để duy trì tính nhất quán và khả năng phục hồi.
