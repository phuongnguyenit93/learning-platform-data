# Di chuyển dữ liệu, thay đĩa và mở rộng volume group

LVM cho phép thay đổi nơi đặt dữ liệu của logical volume mà không phải sao chép từng thư mục sang một điểm gắn khác. Tuy nhiên, thêm một đĩa vào volume group, di chuyển extent và tháo đĩa cũ là những bước riêng. Một bước thành công không có nghĩa toàn bộ lần thay đĩa đã hoàn tất.

Bài học dùng Ubuntu làm môi trường thực hành. Quy trình chính áp dụng cho **VG cục bộ, các LV thông thường kiểu linear, thiết bị nguồn còn đọc được và một thiết bị đích đã được xác minh**. Các cấu hình RAID, thin pool, cache, cluster hoặc đĩa đã mất cần được nhận diện và xử lý theo nhánh phù hợp, không tự áp dụng nguyên một chuỗi lệnh.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Phân biệt mở rộng VG, tăng kích thước PV, tăng LV và tăng hệ thống tệp.
- Lập bản đồ từ ứng dụng xuống LV, PV và thiết bị vật lý.
- Tính lượng extent cần di chuyển và phần trống hợp lệ ở đích.
- Dùng `vgextend` để bổ sung PV vào đúng nhóm theo kế hoạch.
- Dùng `pvmove` để đổi vị trí extent, đồng thời theo dõi trạng thái.
- Xác minh PV nguồn đã hết cấp phát trước khi dùng `vgreduce`.
- Phân biệt loại PV khỏi VG, xóa nhãn PV và tháo thiết bị vật lý.
- Xử lý gián đoạn bằng thông tin trạng thái, không dùng force như bước mặc định.
- Nhận biết giới hạn của di chuyển trực tuyến, metadata backup và khả năng thay đĩa khởi động.

Phần quan sát và bài tính có thể thực hiện mà không thay đổi cấu hình. Các lệnh ghi chỉ được minh họa cho **máy thử nghiệm hoặc thay đổi đã được cấp quyền**, có dữ liệu đã bảo toàn và thiết bị đích được bàn giao đúng mục đích.

Không chạy lệnh khởi tạo lên một thiết bị chỉ vì tên giống ví dụ. Không rút thiết bị để kiểm tra xem LVM có còn cần nó không.

## 2. Chọn đúng loại công việc

### 2.1. Bốn thay đổi dung lượng khác nhau

| Mục tiêu | Lớp thay đổi chính | Công cụ cần nhận diện |
|---|---|---|
| Thêm một PV vào VG | Thành viên và nguồn extent của VG | `vgextend` |
| PV hiện có nhận thêm dung lượng từ thiết bị nền đã lớn hơn | Kích thước PV | `pvresize` |
| Một LV nhận thêm extent | Kích thước LV | `lvextend` |
| Hệ thống tệp sử dụng phần thiết bị lớn thêm | Cấu trúc hệ thống tệp | Công cụ của đúng filesystem hoặc quy trình phối hợp được hỗ trợ |

Thêm đĩa vào VG không tự tăng mọi LV. Tăng LV cũng không tự chứng minh hệ thống tệp đã dùng thêm không gian.

Nếu nhu cầu chỉ là “VG có thêm nguồn cấp phát”, có thể dừng sau khi xác minh `vgextend`. Nếu nhu cầu là “ứng dụng có thêm dung lượng tại điểm gắn”, phải theo dõi các lớp tiếp theo.

### 2.2. Ba mục tiêu di chuyển thường gặp

**Giải phóng một PV:** chuyển toàn bộ extent được cấp trên PV đó sang nơi khác trong cùng VG, sau đó loại PV khỏi nhóm.

**Đổi vị trí một phần dữ liệu:** chỉ chuyển extent của LV hoặc vùng được chọn. PV nguồn có thể vẫn còn dữ liệu khác và vẫn là thành viên cần thiết.

**Thay thiết bị:** chuẩn bị đích, bổ sung vào nhóm, giải phóng PV trên thiết bị cũ, loại PV và kiểm tra mọi vai trò ngoài LVM trước khi ngắt phần cứng.

Trong LVM, `pvmove` chuyển các physical extent đã cấp phát từ PV nguồn tới một hoặc nhiều PV đích; có thể giới hạn phạm vi hoặc chỉ rõ đích. [Tài liệu pvmove](https://man7.org/linux/man-pages/man8/pvmove.8.html)

Một lệnh di chuyển một LV không đồng nghĩa cả đĩa cũ đã trống. Một đĩa cũng có thể chứa nhiều phân vùng, nhiều PV hoặc dữ liệu không thuộc LVM.

### 2.3. Di chuyển trong VG khác với chuyển dữ liệu giữa hai VG

`pvmove` trong quy trình này dùng tài nguyên của cùng VG. Một PV còn trống ở VG khác không tự trở thành đích hợp lệ.

Nếu cần chuyển dữ liệu giữa hai hệ thống tệp, hai VG độc lập hoặc hai máy, phải thiết kế cách sao chép/khôi phục, bảo toàn metadata và chuyển ứng dụng phù hợp. Không tùy tiện xóa PV khỏi VG khác để biến nó thành đích.

Cũng không clone nguyên đĩa đang hoạt động rồi cắm cả nguồn và clone vào cùng máy theo thói quen. Metadata và UUID trùng cần quy trình riêng; bài này không dùng phương pháp đó.

## 3. Phân biệt thay đĩa có kế hoạch với phục hồi đĩa hỏng

### 3.1. Nguồn còn đọc được là một điều kiện quan trọng

Di chuyển extent cần đọc dữ liệu từ nguồn. Nếu nguồn đã mất hoàn toàn và LV không có dự phòng phù hợp, thêm một đĩa trắng không làm dữ liệu mất xuất hiện lại.

| Trạng thái nguồn | Hướng xử lý |
|---|---|
| Hoạt động ổn định, muốn thay vì dung lượng hoặc bảo trì | Có thể lập kế hoạch di chuyển |
| Có cảnh báo nhưng còn đọc được | Đánh giá bảo toàn dữ liệu và rủi ro trước tải đọc lớn |
| Lỗi đọc hoặc mất kết nối lặp lại | Ưu tiên nhánh sự cố, không mặc định pvmove sẽ hoàn tất |
| Đã mất thiết bị | Xác định cấu trúc dự phòng hoặc khôi phục từ backup |
| Một thành viên RAID bị lỗi | Dùng quy trình thay thành viên của đúng lớp RAID |

Một đĩa đang suy giảm có thể xấu đi dưới tải di chuyển. Cần đánh giá dữ liệu quan trọng, bản sao hiện có, mức đọc được và phương án phục hồi trước khi bắt đầu công việc dài.

Không lặp pvmove với force để vượt lỗi I/O. Force không tạo ra dữ liệu không đọc được.

### 3.2. Nhiều PV không tự tạo khả năng chịu lỗi

Một LV linear có thể trải trên nhiều PV nhưng không có bản sao cho mỗi khối. Mất một PV có thể làm LV không đọc được đầy đủ.

LVM RAID có cơ chế và cấu trúc thành phần riêng. Thay thiết bị trong một RAID LV hoặc trong một mảng RAID nằm dưới PV cần đúng quy trình của lớp đó. [Tài liệu LVM RAID](https://man7.org/linux/man-pages/man7/lvmraid.7.html)

Không suy từ `#PV=2` rằng được phép rút một thiết bị. Hai PV có thể còn là hai phân vùng trên cùng một ổ, không độc lập về lỗi phần cứng.

### 3.3. Di chuyển trực tuyến không có nghĩa không có rủi ro vận hành

LVM có thể di chuyển dữ liệu khi volume đang được dùng trong những cấu hình được hỗ trợ. Ubuntu mô tả khả năng di chuyển trực tuyến như một lợi ích của LVM. [Tổng quan LVM của Ubuntu](https://ubuntu.com/server/docs/about-logical-volume-management-lvm/)

Tuy vậy, phải dự kiến tải I/O, độ trễ ứng dụng, nguồn điện, kết nối quản trị và thời gian theo dõi. Không cam kết “không gián đoạn” chỉ từ tên công cụ.

Di chuyển trực tuyến bảo toàn quan hệ ánh xạ ở lớp lưu trữ theo cơ chế của nó; nó không tạo một bản sao lưu nhất quán của toàn ứng dụng để dùng khi có sự cố.

## 4. Lập bản đồ trước khi thay đổi

### 4.1. Đúng máy, đúng thiết bị, đúng vai trò

Xem tổng quan:

```bash
hostname
lsblk -p -o NAME,TYPE,SIZE,MODEL,SERIAL,WWN,FSTYPE,UUID,MOUNTPOINTS
```

Nếu công cụ không hỗ trợ một cột, xem `lsblk --help` và điều chỉnh danh sách. Tên `/dev/vdb` hoặc `/dev/sdb` có thể thay đổi sau cắm lại hoặc khởi động; đối chiếu nhiều dấu hiệu nhận diện.

`lsblk` mô tả các lớp thiết bị và có thể hiển thị cùng đối tượng ở nhiều quan hệ. Không cộng mọi dòng trong cây như các ổ độc lập. [Tài liệu lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html)

Lập bảng bàn giao:

| Vai trò | Định danh cần ghi |
|---|---|
| PV nguồn sẽ giải phóng | Thiết bị hiện tại, UUID PV, VG, ổ/khe vật lý |
| PV khác cần giữ | UUID, dung lượng, extent tự do và quan hệ LV |
| Thiết bị đích mới | Model/serial/WWN nếu có, dung lượng, đường phân vùng đã bàn giao |
| VG mục tiêu | Tên, UUID, extent size và trạng thái |
| LV liên quan | Tên đầy đủ, UUID, loại segment, kích thước |
| Bên sử dụng | Mount, swap, dịch vụ, máy ảo hoặc ứng dụng trực tiếp |
| Ngoài LVM trên đĩa cũ | Boot, EFI, filesystem khác, RAID, phân vùng khác |

Không coi thiết bị mới xuất hiện là thiết bị trống. “Không mount” hoặc “không hiện FSTYPE” chưa đủ để cấp quyền ghi metadata.

### 4.2. Báo cáo PV, VG và LV

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_size,pv_used,pv_free,pv_attr
sudo vgs -o vg_name,vg_uuid,pv_count,lv_count,vg_size,vg_free,vg_extent_size
sudo lvs -a -o vg_name,lv_name,lv_size,lv_attr,segtype,devices
```

Đọc cả cảnh báo. Tên trường hoặc đầu ra có thể khác giữa các phiên bản; xem trợ giúp thay vì đoán hoặc sửa cấu hình để bỏ lỗi.

`pvs` là báo cáo cấp PV, còn việc thiết bị được nhìn thấy chịu ảnh hưởng cấu hình và phạm vi lệnh. [Tài liệu pvs](https://man7.org/linux/man-pages/man8/pvs.8.html)

Để xem ánh xạ của một PV đã xác minh:

```bash
sudo pvdisplay --maps /dev/vdb1
```

Đây là đường ví dụ. Dùng đúng PV đã đối chiếu trên máy. Báo cáo ánh xạ giúp biết những LV nào còn có vùng trên nguồn. [Tài liệu pvdisplay](https://man7.org/linux/man-pages/man8/pvdisplay.8.html)

### 4.3. Xem loại segment và thành phần nội bộ

```bash
sudo lvs -a --segments \
  -o vg_name,lv_name,segtype,seg_start,seg_size,devices \
  vg_migrate
```

`vg_migrate` là tên dùng trong tình huống minh họa phía sau. Không chạy với một VG khác chỉ để có đầu ra giống mẫu.

`lvs -a` có thể hiển thị LV nội bộ; chúng không phải các volume dữ liệu độc lập để mount hoặc format. Trong lúc di chuyển, còn có thể có cấu trúc tạm do LVM quản lý. [Tài liệu lvs](https://man7.org/linux/man-pages/man8/lvs.8.html)

Không tự xóa một LV có tên lạ vì cho rằng nó là phần dư. Phải xác định công việc nào đang dùng cấu trúc đó.

### 4.4. Thiết bị không được phát hiện cần điều tra riêng

Nếu có devices file hoặc bộ lọc thiết bị, LVM có thể chỉ dùng một tập thiết bị được chọn. Không nhìn thấy một PV không đồng nghĩa đĩa đã mất dữ liệu hoặc có thể tái khởi tạo.

`lvmdevices` quản lý tập thiết bị trong những môi trường dùng cơ chế đó; việc xóa một mục có thể làm LVM không còn dùng thiết bị, chứ không di chuyển dữ liệu khỏi nó. [Tài liệu lvmdevices](https://man7.org/linux/man-pages/man8/lvmdevices.8.html)

Không sửa devices file, filter hoặc system ID chỉ để làm một lệnh di chuyển vượt qua cảnh báo chưa hiểu. Trước hết xác định nguồn của giới hạn và đúng môi trường quản lý.

## 5. Bảo toàn dữ liệu và chuẩn bị thao tác

### 5.1. Hai loại backup khác nhau

Cần phân biệt:

- **Backup dữ liệu:** bảo toàn nội dung ứng dụng và khả năng khôi phục.
- **Backup metadata LVM:** bảo toàn thông tin cấu hình VG/PV/LV.

`vgcfgbackup` lưu metadata VG, không sao lưu nội dung các LV. [Tài liệu vgcfgbackup](https://man7.org/linux/man-pages/man8/vgcfgbackup.8.html)

Một bản metadata không thay thế dữ liệu đã mất do hỏng thiết bị. Một snapshot cùng hạ tầng cũng không tự bảo vệ trước mọi lỗi phần cứng hoặc xóa nhầm.

Trước thay đổi, có kế hoạch sao lưu theo ứng dụng, kiểm tra khả năng đọc/khôi phục cần thiết và lưu bản ghi cấu trúc ở nơi còn truy cập được nếu nguồn gặp sự cố.

### 5.2. Giữ thay đổi đồng thời trong kiểm soát

Trong cửa sổ di chuyển:

- Tránh một người khác tạo LV hoặc mở rộng vào vùng đích đã dành.
- Tránh thao tác song song thay loại LV, snapshot, cache hoặc thành viên VG.
- Theo dõi nguồn ghi có thể làm tải hệ thống tăng.
- Có phiên quản trị ổn định và cách tiếp tục theo dõi nếu mất kết nối.
- Ghi từng mốc đã hoàn tất; không chạy lại cả chuỗi từ đầu sau một lần mất terminal.

Có đủ PE tại lúc tính toán không bảo đảm chúng vẫn tự do nếu tác vụ khác tiếp tục cấp phát.

### 5.3. Xác định trạng thái dừng

Trước khi bắt đầu, viết rõ các điều kiện phải dừng:

- Sai hoặc không chắc danh tính thiết bị.
- Thiếu PV, VG không đầy đủ hoặc có metadata/UUID trùng chưa xử lý.
- Lỗi I/O hoặc mất kết nối ở nguồn/đích.
- Không đủ extent hợp lệ theo chính sách cấp phát.
- Loại LV hoặc cấu trúc thực tế ngoài phạm vi kế hoạch.
- Có thao tác LVM đang chạy chưa xác định.
- Không có phương án bảo toàn dữ liệu phù hợp.
- Chưa kiểm tra vai trò khởi động hoặc dữ liệu khác trên đĩa sẽ tháo.

Dừng ở đây nghĩa là giữ nguyên những gì còn cần cho dữ liệu và thu thập trạng thái. Không tự thay thế bằng lệnh ép hoặc xóa thành phần.

## 6. Tính khả năng di chuyển bằng extent

### 6.1. Dùng lượng cấp phát trên PV, không dùng dữ liệu tệp

Với LV linear cấp phát đầy đủ, `pvmove` làm việc ở lớp extent đã cấp cho LV. Hệ thống tệp bên trong dùng ít dữ liệu không tự làm các extent đó trở thành tự do ở VG.

Ví dụ: PV có `24 GiB` extent đã cấp cho LV, nhưng `df` trong một filesystem chỉ báo đang dùng `6 GiB`. Không thể lấy `6 GiB` làm nhu cầu đích cho toàn bộ PV.

Nhu cầu đầu tiên phải lấy từ báo cáo extent cấp phát và loại cấu trúc thực tế. Các cơ chế thin, RAID, cache hoặc snapshot cần mô hình riêng.

### 6.2. Không tính phần trống của nguồn làm đích thay chính nó

Giả sử:

```text
PV nguồn:
24 GiB đã cấp, 8 GiB tự do

PV khác:
8 GiB tự do
```

VG báo tổng tự do `16 GiB`. Khi mục tiêu là đưa toàn bộ dữ liệu khỏi PV nguồn, chỉ có `8 GiB` trên PV khác là nguồn đích hiện có trong ví dụ đơn giản.

Phần `8 GiB` tự do của chính PV nguồn sẽ rời VG khi PV đó bị loại, không giúp thay nguồn bằng một thiết bị khác.

Cần tính theo **tập đích được phép**, không chỉ nhìn cột tổng free của VG.

### 6.3. Đủ tổng PE chưa luôn đủ bố trí

Một LV có chính sách contiguous, striped hoặc yêu cầu phân tách thành phần có thể không phân bổ được theo cách mong muốn dù tổng PE tự do có vẻ đủ.

Không chuyển sang chính sách `anywhere` để vượt lỗi mà chưa đánh giá tác động tới hiệu năng và miền lỗi. Việc có thể ép đặt hai thành phần lên cùng thiết bị không đồng nghĩa cấu hình còn đáp ứng thiết kế ban đầu.

Trong tình huống xuyên suốt, ta chủ động giới hạn ở LV linear và một đích đủ lớn để bài toán số học rõ ràng.

## 7. Tình huống xuyên suốt: thay PV cũ bằng PV lớn hơn

### 7.1. Dữ kiện giả định

Một máy lab có VG `vg_migrate`, extent `4 MiB`. Các dung lượng sau là **vùng extent có thể quản lý đã được đề bài xác định**, không phải dung lượng thô trên nhãn ổ.

| PV | Vai trò | Tổng PE | PE đã cấp | PE tự do | Vùng extent |
|---|---|---:|---:|---:|---:|
| PV-OLD | Sẽ thay | 8.192 | 6.144 | 2.048 | 32 GiB |
| PV-KEEP | Giữ lại | 6.144 | 4.096 | 2.048 | 24 GiB |
| PV-NEW | Đích mới, chưa vào VG | 12.288 | 0 | 12.288 | 48 GiB |

Ánh xạ ban đầu:

- `vg_migrate/lv_app`: `16 GiB`, toàn bộ trên PV-OLD.
- `vg_migrate/lv_logs`: `8 GiB`, toàn bộ trên PV-OLD.
- `vg_migrate/lv_archive`: `16 GiB`, toàn bộ trên PV-KEEP.
- Tất cả là LV linear cấp phát đầy đủ.
- Không có LV ẩn, thin, RAID, cache hoặc snapshot trong mô hình ban đầu.
- Thiết bị hệ điều hành và dữ liệu ngoài lab nằm ở nơi khác.
- Nguồn còn đọc ổn định và dữ liệu đã được bảo toàn.

Đường thiết bị minh họa:

```text
PV-OLD  → /dev/vdb1
PV-KEEP → /dev/vdc1
PV-NEW  → /dev/vdd1
```

Đây là các tên giả định cho việc đọc lệnh. Trên máy thật phải đối chiếu danh tính và cấu trúc, không gán vai trò theo chữ cái cuối.

### 7.2. Trước khi thêm đích

```text
VG ban đầu:
32 + 24 = 56 GiB vùng extent

Đã cấp:
24 + 16 = 40 GiB

Tự do:
8 + 8 = 16 GiB
```

Muốn đưa `24 GiB` khỏi nguồn, nhưng PV-KEEP chỉ có `8 GiB` tự do. Không đủ để giải phóng nguồn nếu chỉ dùng những PV đang có.

Không cần thu nhỏ filesystem hoặc xóa LV để tạo chỗ trong bài này vì đã có đích mới `48 GiB` được bàn giao.

### 7.3. Sau khi thêm PV-NEW vào VG

```text
Tổng VG:
56 + 48 = 104 GiB

Đã cấp cho các LV dữ liệu:
40 GiB

Tự do ở trạng thái ổn định:
16 + 48 = 64 GiB
```

Phần trống của riêng PV-NEW là `48 GiB`, đủ chứa `24 GiB` dữ liệu extent cần chuyển theo giả định.

Thêm đích không tự di chuyển dữ liệu cũ. Ở thời điểm này PV-OLD vẫn đang phục vụ app và logs.

### 7.4. Sau khi di chuyển toàn bộ khỏi PV-OLD

Khi di chuyển kết thúc, không có cấp phát mới ngoài kế hoạch và cấu trúc tạm đã được dọn:

| PV | Đã cấp | Tự do | Vai trò hiện tại |
|---|---:|---:|---|
| PV-OLD | 0 GiB | 32 GiB | Chưa còn extent LV, vẫn có thể còn là thành viên VG |
| PV-KEEP | 16 GiB | 8 GiB | Giữ archive |
| PV-NEW | 24 GiB | 24 GiB | Giữ app và logs |

Ở hai mốc ổn định trước/sau di chuyển, tổng LV dữ liệu vẫn `40 GiB`; VG vẫn `104 GiB` và tự do `64 GiB`. `pvmove` đổi vị trí, không tự tăng kích thước LV.

Trong lúc đang chạy, công cụ có thể tạo cấu trúc tạm và phản ánh trạng thái trung gian. Không ép mọi số trong thời điểm đó phải giống bảng hoàn tất.

### 7.5. Sau khi loại PV-OLD khỏi VG

```text
VG cuối:
24 GiB PV-KEEP + 48 GiB PV-NEW = 72 GiB

LV dữ liệu:
40 GiB

Tự do:
72 − 40 = 32 GiB
```

Dung lượng VG tăng ròng so với ban đầu:

```text
72 − 56 = 16 GiB
```

Không phải tăng ròng `48 GiB`, vì đã thêm `48 GiB` nhưng đồng thời loại `32 GiB` khỏi nhóm.

Các filesystem bên trên LV vẫn có kích thước như trước nếu không có bước mở rộng riêng. Đây là thay đĩa và tăng quỹ VG, chưa phải tăng dung lượng sử dụng cho một điểm gắn.

## 8. Quy trình minh họa có kiểm tra giữa từng bước

Các lệnh trong mục này chỉ áp dụng khi điều kiện của tình huống đã được thiết lập và được cấp quyền. Nếu chỉ học lý thuyết hoặc không có đúng lab, đọc lệnh và làm bài phân tích; không tạo các tên thiết bị tương tự bằng cách dùng ổ đang có dữ liệu.

### 8.1. Bước 1 — Ghi nhận trạng thái và backup metadata

Báo cáo ban đầu:

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_used,pv_free,pv_attr
sudo vgs -o vg_name,vg_uuid,vg_size,vg_free,vg_extent_size
sudo lvs -a --segments \
  -o vg_name,lv_name,segtype,seg_size,devices \
  vg_migrate
```

Xác nhận:

- Đúng VG và UUID.
- PV nguồn/giữ lại đúng danh tính.
- Loại và vị trí LV đúng kế hoạch.
- Không có công việc pvmove chưa hoàn tất.
- Không có cảnh báo thiếu thiết bị hoặc lỗi metadata chưa xử lý.

Nếu cần tạo nơi ghi metadata cho lab, dùng một thư mục mới ở vị trí đã được xác nhận đủ chỗ và phù hợp chính sách. Ví dụ cho phiên lab:

```bash
record_dir=$(mktemp -d "$HOME/lvm-migrate-records.XXXXXX")
printf 'Thu muc ghi nhan: %s\n' "$record_dir"
```

Chỉ sau khi thư mục được tạo đúng:

```bash
sudo vgcfgbackup -f "$record_dir/vg_migrate-before.conf" vg_migrate
```

Đọc kết quả và giữ bản này theo kế hoạch. Nếu thư mục cá nhân nằm trên chính nguồn sẽ thay, phải có bản lưu khác ngoài phạm vi sự cố dự kiến; tạo một thư mục mới không tạo độc lập về thiết bị.

Không dùng metadata backup như bằng chứng đã sao lưu nội dung ứng dụng.

### 8.2. Bước 2 — Kiểm tra đầu vào đích

Trong ví dụ, `/dev/vdd1` là phân vùng lab đã được tạo sẵn và bàn giao để khởi tạo. Bài không yêu cầu tự chia lại ổ.

Quan sát:

```bash
lsblk -p -o NAME,TYPE,SIZE,MODEL,SERIAL,FSTYPE,UUID,MOUNTPOINTS /dev/vdd
sudo wipefs /dev/vdd1
sudo pvs -o pv_name,pv_uuid,vg_name /dev/vdd1
```

`wipefs` không có tùy chọn xóa dùng để liệt kê các chữ ký nhìn thấy. Xóa chữ ký cũng không phải xóa an toàn toàn bộ dữ liệu. [Tài liệu wipefs](https://man7.org/linux/man-pages/man8/wipefs.8.html)

Đọc cả trường hợp lệnh báo không phải PV hoặc bị giới hạn truy cập. Việc không liệt kê chữ ký không chứng minh không có dữ liệu cần giữ.

Chỉ tiếp tục khi danh tính và quyền khởi tạo đã được xác nhận độc lập, thiết bị không có người dùng khác và không nằm trong cấu trúc lưu trữ cần bảo toàn. Nếu thấy chữ ký cũ ngoài dự kiến, dừng để giải quyết bàn giao; không tự thêm lệnh xóa chữ ký.

### 8.3. Bước 3 — Khởi tạo PV đích mới

Chỉ với phân vùng mới được phép ghi trong lab:

```bash
sudo pvcreate /dev/vdd1
```

Lệnh ghi nhãn và chuẩn bị metadata PV. Nó không phải thao tác đọc. [Tài liệu pvcreate](https://man7.org/linux/man-pages/man8/pvcreate.8.html)

Sau lệnh:

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_size,pv_used,pv_free /dev/vdd1
```

Ghi UUID mới, dung lượng thực tế và trạng thái. Không thay UUID của nguồn hoặc khôi phục metadata cũ lên đích để bắt chước PV cũ trong quy trình di chuyển này.

Nếu báo đã thuộc nhóm, có dữ liệu hoặc cần force, dừng. Điều đó không khớp giả định đích mới của ví dụ.

### 8.4. Bước 4 — Thêm PV vào đúng VG

```bash
sudo vgextend vg_migrate /dev/vdd1
```

`vgextend` thêm PV vào nhóm; nó còn có thể khởi tạo một thiết bị chưa là PV nếu được gọi theo cách đó. Bài tách bước khởi tạo để mỗi thay đổi có thể kiểm tra riêng. [Tài liệu vgextend](https://man7.org/linux/man-pages/man8/vgextend.8.html)

Xác minh ngay:

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_used,pv_free
sudo vgs -o vg_name,pv_count,vg_size,vg_free vg_migrate
```

PV-NEW phải thuộc đúng nhóm và còn đủ extent tự do. Không chuyển sang di chuyển chỉ vì một câu thông báo có chữ “extended”; kiểm tra cấu trúc hiện tại.

Nếu mục tiêu chỉ là mở rộng VG để dùng về sau, có thể kết thúc nhánh đó sau kiểm tra và ghi nhận. Không cần chạy pvmove nếu không có nhu cầu thay vị trí hoặc giải phóng nguồn.

### 8.5. Bước 5 — Ngăn cấp phát mới lên nguồn sắp bỏ

Trong kế hoạch thay PV, có thể đánh dấu nguồn không nhận extent cấp phát mới:

```bash
sudo pvchange -x n /dev/vdb1
```

Tùy chọn allocatable điều khiển khả năng cấp phát PE trên PV. Nó không di chuyển dữ liệu hiện có và không có nghĩa thiết bị đã an toàn để tháo. [Tài liệu pvchange](https://man7.org/linux/man-pages/man8/pvchange.8.html)

Xem lại `pv_attr` hoặc hiển thị PV theo tài liệu phiên bản:

```bash
sudo pvs -o pv_name,vg_name,pv_attr,pv_used,pv_free /dev/vdb1
```

Không chạy tùy chọn thay đổi mọi PV. Nếu kế hoạch bị hủy và PV vẫn tiếp tục phục vụ, việc bật lại cấp phát là một quyết định quản trị cần ghi nhận; không tự đặt lại cờ nếu PV đã bị loại khỏi cấu trúc.

### 8.6. Bước 6 — Di chuyển tới đích chỉ định

Khi nguồn và đích đã được xác minh lại:

```bash
sudo pvmove /dev/vdb1 /dev/vdd1
```

Thứ tự là **nguồn trước, đích sau**. Đây không phải lệnh copy từ thư mục sang thư mục. Chỉ rõ đích giúp giới hạn phương án đang thực hiện trong ví dụ; nếu không chỉ rõ, công cụ có thể chọn các PV hợp lệ theo quy tắc cấp phát của VG.

Ubuntu mô tả việc chọn toàn bộ nguồn hoặc giới hạn LV và các PV đích trong hướng dẫn quản lý volume. [Hướng dẫn LVM trên Ubuntu](https://ubuntu.com/server/docs/how-to/storage/manage-logical-volumes/)

Không thêm `--name` nếu mục tiêu là giải phóng toàn bộ nguồn mà chưa có kế hoạch kiểm tra các LV còn lại. Không chỉ định dải PE theo phỏng đoán.

Chạy trong phiên được theo dõi. Không chọn chạy nền chỉ để terminal trả prompt nhanh; trả prompt không đồng nghĩa hoàn tất nếu đã dùng chế độ nền.

### 8.7. Bước 7 — Theo dõi, không sửa cấu trúc tạm

Trong một phiên quan sát khác, có thể xem:

```bash
sudo lvs -a -o vg_name,lv_name,lv_attr,segtype,devices vg_migrate
sudo pvs -o pv_name,vg_name,pv_used,pv_free,pv_attr
```

Công cụ có thể hiển thị phần trăm hoặc cấu trúc tạm. Dùng trợ giúp của phiên bản nếu cần trường tiến độ cụ thể, thay vì suy một trường trống là chưa có công việc.

Theo dõi thêm lỗi kernel và tình trạng ứng dụng. Một tiến trình di chuyển còn tồn tại chưa chứng minh mọi I/O đều khỏe; một thao tác chậm cũng chưa đủ bằng chứng để hủy.

Không dùng `lvremove` lên LV tạm pvmove. Không chạy thêm một loạt pvmove chồng nhau chỉ để “đẩy nhanh”.

### 8.8. Bước 8 — Xác minh nguồn không còn cấp phát

Sau khi lệnh hoàn tất thành công, xem lại:

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_used,pv_free,pv_attr /dev/vdb1
sudo pvdisplay --maps /dev/vdb1
sudo lvs -a --segments \
  -o vg_name,lv_name,segtype,seg_size,devices \
  vg_migrate
```

Cần đồng thời xác nhận:

- Extent đã cấp trên PV nguồn bằng không theo báo cáo chính xác.
- Không còn ánh xạ LV cần nguồn.
- Không còn cấu trúc pvmove đang hoạt động hoặc chưa hoàn tất.
- LV và ứng dụng liên quan hoạt động theo kế hoạch.
- Đích thực tế đúng PV đã chọn.

Nếu chỉ chuyển một LV hoặc một phần vùng, nguồn có thể vẫn còn cấp phát. Nếu còn bất kỳ phần cần thiết nào, chưa thực hiện bước loại nguồn.

### 8.9. Bước 9 — Loại đúng PV đã trống khỏi VG

Chỉ khi mọi điều kiện ở bước trước đạt:

```bash
sudo vgreduce vg_migrate /dev/vdb1
```

`vgreduce` loại PV không còn được dùng khỏi VG. Chỉ rõ đúng nguồn, không dùng tùy chọn loại mọi PV trống hoặc loại PV bị mất để thay cho kế hoạch này. [Tài liệu vgreduce](https://man7.org/linux/man-pages/man8/vgreduce.8.html)

Kiểm tra sau thao tác:

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_used,pv_free
sudo vgs -o vg_name,pv_count,vg_size,vg_free vg_migrate
sudo lvs -a -o vg_name,lv_name,lv_size,segtype,devices vg_migrate
```

Nguồn có thể vẫn được nhận diện là một PV nhưng trường VG không còn tên nhóm cũ. Đây là trạng thái khác với việc xóa nhãn PV.

Trong mô hình, VG còn PV-KEEP và PV-NEW, dung lượng vùng extent là `72 GiB` và phần tự do `32 GiB`. Với thiết bị thật, dùng báo cáo thực tế thay vì yêu cầu số làm tròn khớp tuyệt đối bảng học tập.

Nếu vgreduce báo PV còn dùng, dừng và quay lại bản đồ cấp phát. Không dùng force hoặc removemissing để làm thông báo biến mất.

### 8.10. Bước 10 — Xóa nhãn PV nếu có mục tiêu tái sử dụng

Sau khi nguồn đã được loại khỏi VG và đối chiếu lại đúng UUID/thiết bị, có thể có yêu cầu bỏ nhãn LVM:

```bash
sudo pvremove /dev/vdb1
```

Đây là bước tùy mục tiêu, không bắt buộc chỉ để chứng minh dữ liệu đã di chuyển. `pvremove` xóa nhãn khiến LVM không còn nhận thiết bị là PV; nó không phải phương pháp xóa an toàn mọi dữ liệu trên đĩa. [Tài liệu pvremove](https://man7.org/linux/man-pages/man8/pvremove.8.html)

Không thực hiện bước này khi còn ý định giữ metadata cũ phục vụ điều tra hoặc bàn giao theo một quy trình khác. Không thêm force để xóa một PV vẫn thuộc VG.

Việc tái sử dụng, thanh lý hoặc xử lý dữ liệu nhạy cảm là công việc riêng, có yêu cầu bảo mật và phần cứng tương ứng. Bài này không cung cấp một lệnh “wipe mọi thứ” làm phần kết mặc định.

### 8.11. Bước 11 — Kiểm tra cả đĩa vật lý trước khi tháo

PV minh họa nằm trên `/dev/vdb1`. Trước khi ngắt `/dev/vdb`, còn phải xem toàn đĩa:

```bash
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS /dev/vdb
swapon --show
```

Đối chiếu có phân vùng khác, filesystem, swap, boot, RAID hoặc lớp sử dụng ngoài PV vừa xử lý hay không. Không giới hạn kiểm tra ở một phân vùng nếu sẽ rút cả ổ.

Nếu phần cứng không hỗ trợ tháo nóng hoặc quy trình nền tảng yêu cầu tắt máy, lên kế hoạch tắt đúng cách. Với máy ảo, ngắt gán thiết bị theo hypervisor cũng là bước riêng sau khi máy khách không còn phụ thuộc.

Không rút ổ để “xem có lỗi gì không”. Việc máy vẫn chạy trong vài giây đầu không chứng minh dữ liệu hoặc khả năng khởi động đã độc lập khỏi ổ cũ.

### 8.12. Bước 12 — Ghi nhận và kiểm tra sau cùng

Sau cấu trúc LVM cuối đã ổn định:

```bash
sudo vgcfgbackup -f "$record_dir/vg_migrate-after.conf" vg_migrate
```

Lưu metadata sau thay đổi và báo cáo trước/sau theo kế hoạch. Không ghi đè mốc trước chỉ vì muốn giữ một tên tệp duy nhất.

Kiểm tra theo ba hướng:

| Hướng | Nội dung |
|---|---|
| Cấu trúc | PV cũ đã rời, đích đúng, LV không đổi danh tính ngoài dự kiến |
| Dữ liệu/dịch vụ | Mount đúng nguồn, ứng dụng đọc/ghi theo phép thử được phép, không có lỗi mới |
| Vận hành | Cấu hình phát hiện thiết bị, theo dõi dung lượng, bàn giao phần cứng và yêu cầu boot nếu có |

Một số tệp mẫu có mã băm giống trước/sau hỗ trợ kiểm tra dữ liệu, nhưng không thay thế kiểm tra ứng dụng, toàn bộ dữ liệu hoặc sức khỏe thiết bị.

Không cần chạy fsck trên filesystem đang dùng chỉ vì vừa pvmove. Nếu có dấu hiệu lỗi, xử lý theo công cụ và trạng thái phù hợp của hệ thống tệp.

## 9. Gián đoạn và trạng thái chưa hoàn tất

### 9.1. Mất terminal không đồng nghĩa dữ liệu mất hoặc đã xong

Sau mất SSH hoặc gián đoạn, không bắt đầu lại từ pvcreate. Những bước đã ghi metadata có thể đã hoàn tất; công việc di chuyển cũng có thể còn chạy hoặc có trạng thái cần tiếp tục.

Bắt đầu bằng:

- Xác minh đúng host và các thiết bị còn hiện diện.
- Xem báo cáo PV/VG/LV và cấu trúc di chuyển.
- Kiểm tra lỗi I/O, trạng thái ứng dụng và tác vụ quản trị hiện có.
- Xác định hành động cuối cùng đã được ghi nhận.
- Không tạo thêm công việc chồng vào trạng thái chưa hiểu.

Một phiên terminal mới không làm công việc trước trở thành chưa từng thực hiện.

### 9.2. Cơ chế tiếp tục và hủy cần đúng ngữ nghĩa

LVM có checkpoint cho pvmove. Tài liệu mô tả cách tiếp tục công việc đang dở bằng `pvmove` không có đối số PV, và cách hủy bằng tùy chọn abort. Đây là thao tác lên trạng thái hiện có, cần kiểm tra phạm vi trước khi gọi.

Hủy không mặc định đưa mọi thứ trở về nguyên vị trí trước. Nếu không dùng chế độ atomic, phần đã chuyển có thể ở đích còn phần chưa chuyển ở nguồn; atomic có ngữ nghĩa hủy khác. [Tài liệu pvmove về gián đoạn và abort](https://man7.org/linux/man-pages/man8/pvmove.8.html)

Vì lệnh tiếp tục/hủy có thể tác động tới công việc hiện có ngoài điều người dùng đang nhớ, bài không coi chúng là nút “thử sửa lỗi” tự động. Trước hết xác định có bao nhiêu công việc, nguồn/đích nào, kiểu LV nào và dữ liệu còn đọc được ra sao.

Nếu chưa đủ thông tin, giữ các thiết bị cần thiết và chuyển trạng thái chi tiết cho người quản trị. Không xóa LV tạm bằng tay.

### 9.3. Atomic không phải bản sao lưu hoặc rollback về quá khứ

Chế độ atomic liên quan tới tính nhất quán của quá trình chuyển vị trí và hành vi khi hủy theo công cụ. Nó không tạo một bản lịch sử ứng dụng độc lập để phục hồi mọi ghi mới.

Sau di chuyển thành công, dữ liệu cũ còn sót trên thiết bị nguồn cũng không được coi là một filesystem độc lập có thể mount để rollback. Metadata và dữ liệu đã được quản lý theo trạng thái mới.

Không quay lại bằng cách phục hồi bừa metadata trước thay đổi trong khi các vùng dữ liệu đã di chuyển hoặc tiếp tục được ghi. Khôi phục metadata phải khớp trạng thái dữ liệu và cần quy trình chuyên biệt.

### 9.4. Một phần đã chuyển vẫn có thể cần cả hai phía

Nếu công việc bị dừng ở giữa, hệ thống có thể cần nguồn, đích hoặc cấu trúc tạm theo trạng thái checkpoint. Không rút bất kỳ bên nào chỉ vì nó đã có một phần trăm cao hoặc một LV cụ thể có vẻ hoạt động.

Tài liệu quy trình thay PV mô tả trình tự di chuyển dữ liệu trước, rồi mới loại PV khỏi VG. [Hướng dẫn loại PV khỏi VG](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_managing_logical_volumes/managing-lvm-volume-groups_configuring-and-managing-logical-volumes#removing-physical-volumes-from-a-volume-group_managing-lvm-volume-groups)

Khi trạng thái không khớp kế hoạch, ghi nhận vị trí hiện tại thay vì ép báo cáo thành hình mong muốn.

## 10. Các lỗi thường gặp và hướng điều tra

### 10.1. Không đủ extents

Cần kiểm tra:

1. Đã tính theo PE cấp phát của nguồn hay nhầm dung lượng tệp đang dùng?
2. Có cộng nhầm phần free của chính nguồn không?
3. Đích có thuộc cùng VG và còn allocatable không?
4. Có giới hạn PV đích hoặc dải PE quá hẹp không?
5. Chính sách bố trí hoặc kiểu LV có yêu cầu thêm không?
6. Có cấp phát đồng thời làm thay đổi lượng free không?

Không xóa bớt tệp trong filesystem rồi kỳ vọng toàn bộ thiếu extent ở lớp VG được giải quyết cho LV cấp phát đầy đủ.

Không thu nhỏ LV để tạo chỗ bằng một phép trừ từ `df`. Nếu thực sự cần thay kích thước, đó là kế hoạch riêng theo đúng filesystem và dữ liệu.

### 10.2. PV vẫn được dùng sau khi di chuyển

Các khả năng cần đối chiếu:

- Chỉ chọn một LV hoặc một phần PE.
- Lệnh chưa hoàn tất hoặc đã hủy giữa chừng.
- Có LV nội bộ hoặc lớp khác chưa được xem.
- Tác vụ khác cấp phát lại lên nguồn.
- Đang xem nhầm thiết bị sau đổi tên.
- Phạm vi báo cáo không đầy đủ.

Xem maps của PV và báo cáo segment của cả nhóm. Nếu còn cấp phát, chưa đủ điều kiện loại nguồn.

### 10.3. Nguồn hoặc đích có lỗi I/O

Giữ thông báo và thời điểm, xác định thiết bị vật lý, cáp và hạ tầng liên quan. Đánh giá khả năng tiếp tục đọc cùng phương án bảo toàn dữ liệu.

Không coi restart một dịch vụ LVM là cách sửa block không đọc được. Không chạy fsck để chữa lỗi kết nối hoặc phần cứng.

Nếu cần cứu dữ liệu, chuyển sang quy trình sự cố phù hợp trước khi thực hiện nhiều lần đọc/ghi nặng. Bài này không thay thế một kế hoạch khôi phục thiết bị hỏng.

### 10.4. PV báo missing

Missing có thể là đĩa thật sự mất, lớp mã hóa chưa mở, đường SAN chưa sẵn sàng, thiết bị bị lọc hoặc môi trường quản trị không đúng.

Không dùng `vgreduce --removemissing` để thay bước di chuyển dữ liệu. Tùy chọn đó không tái tạo nội dung của PV mất; các nhánh ép xử lý có thể loại thông tin của dữ liệu/LV bị ảnh hưởng.

Cần phân biệt loại PV trống đã xác minh với chấp nhận mất một thành phần không còn đọc được. Đây là hai quyết định hoàn toàn khác nhau.

### 10.5. VG mở rộng nhưng df không đổi

Đây có thể là trạng thái đúng. `vgextend` bổ sung nguồn extent cho VG, không tự mở rộng LV và filesystem.

Xem từng lớp:

```text
VFree đã tăng?
    ↓
LV mục tiêu đã nhận thêm extent chưa?
    ↓
Filesystem có được tăng và mount đúng chưa?
    ↓
Ứng dụng đang nhìn đúng đường và có giới hạn riêng không?
```

`lvextend` cấp thêm extent cho LV; tùy chọn phối hợp filesystem còn phụ thuộc công cụ và hỗ trợ thực tế. [Tài liệu lvextend](https://man7.org/linux/man-pages/man8/lvextend.8.html)

Nếu yêu cầu ban đầu chỉ là tăng quỹ VG, không tự mở rộng một LV bất kỳ chỉ để làm `df` tăng.

## 11. Mở rộng VG bằng tăng thiết bị hiện có

### 11.1. Khác với thêm PV

Nếu hypervisor hoặc hạ tầng tăng dung lượng một đĩa/LUN hiện có, không nhất thiết phải tạo PV mới. PV có thể cần nhận lại kích thước sau khi các lớp dưới đã được xử lý phù hợp.

Chuỗi khái niệm:

```text
Thiết bị nền lớn hơn
    ↓
Phân vùng / mã hóa / RAID liên quan được cập nhật nếu cần
    ↓
PV nhận kích thước phù hợp
    ↓
VG có thêm extent tự do
    ↓
LV và filesystem được tăng theo yêu cầu riêng
```

`pvresize` dùng để điều chỉnh kích thước PV hiện có và có thể làm việc với PV đã ở trong VG. [Tài liệu pvresize](https://man7.org/linux/man-pages/man8/pvresize.8.html)

Không dùng pvcreate để “quét lại dung lượng” của một PV chứa dữ liệu.

### 11.2. Không ép kích thước khi lớp nền chưa lớn

Xác minh từng lớp bằng công cụ thích hợp. Một con số dung lượng mới trong giao diện hypervisor chưa chứng minh kernel máy khách, phân vùng hoặc thiết bị đã giải mã đã thấy phần tăng.

Không dùng tùy chọn ép khai báo PV lớn hơn thiết bị để vượt sự không khớp. Báo cáo phải phản ánh không gian thật có thể truy cập.

Bài không hướng dẫn sửa bảng phân vùng đang có dữ liệu theo một chuỗi chung. Cần quy trình đúng loại bảng, hệ điều hành và hạ tầng đang dùng.

## 12. Thay đĩa có thành phần khởi động hoặc cấu trúc đặc biệt

### 12.1. pvmove không chuyển mọi dữ liệu trên cả đĩa

Nếu đĩa cũ còn chứa EFI System Partition, `/boot` riêng, bootloader, phân vùng khác hoặc cấu hình phụ thuộc thiết bị, di chuyển extent của một PV không tự chuyển các phần đó.

Ngay cả khi filesystem gốc nằm trên LV và đã đổi nơi lưu, máy có thể còn phụ thuộc đường khởi động cũ. “Ứng dụng đang chạy” chưa là kiểm tra khả năng boot khi đĩa cũ mất.

Cần kế hoạch riêng cho kiểu khởi động, bootloader, initramfs, cấu hình mở mã hóa, thiết bị nền và kiểm tra khởi động có đường cứu hộ. Không đưa một lệnh cài GRUB chung làm bước cuối cho mọi máy.

### 12.2. Mã hóa và lớp bên dưới PV

Nếu PV nằm trên một thiết bị đã giải mã, tên đích để LVM dùng có thể là thiết bị mapper, không phải phân vùng chứa ciphertext.

Tạo PV ở sai lớp có thể làm mất metadata mã hóa hoặc phá cấu trúc đang có. Xác định toàn cây trước khi chọn nguồn/đích.

Nếu mã hóa nằm trên LV, bước di chuyển extent thay vị trí lớp dưới nhưng không tự thay cấu hình mở khóa. Không suy rằng phải đổi mọi UUID filesystem hoặc crypttab chỉ vì PV nền thay đổi.

### 12.3. RAID, multipath và storage dùng chung

Với mảng RAID dưới LVM, thay một ổ vật lý là thao tác của mảng; PV có thể vẫn là cùng thiết bị logic. Với LVM RAID, có thành phần và quy trình thay riêng.

Multipath còn có nhiều đường tới một thiết bị. Một đường biến mất không đồng nghĩa PV đã biến mất; cũng không khởi tạo hai đường như hai đĩa độc lập.

Với VG chia sẻ nhiều host hoặc cluster, phải có cơ chế khóa và phối hợp phù hợp. Quy trình VG cục bộ trong bài không cấp quyền thao tác trên nhóm dùng chung.

Nếu gặp các cấu trúc này, giữ phần quan sát nhưng không áp dụng nguyên các lệnh ghi của ví dụ linear.

## 13. Thực hành có kiểm soát

### 13.1. Bài A — Kiểm kê và lập kế hoạch, không thay đổi cấu trúc

**Điều kiện:** Có quyền quan sát LVM trên một máy phù hợp. Nếu máy không có LVM hoặc quyền không đủ, dùng tập dữ liệu `vg_migrate` trong bài để phân tích trên giấy.

**Yêu cầu:**

1. Xác định host/máy khách và phạm vi thiết bị nhìn thấy.
2. Ghi danh tính PV, VG và LV được phép quan sát.
3. Xem loại segment và ánh xạ của một PV giả định cần thay.
4. Xác định lượng PE đã cấp trên nguồn.
5. Xác định PE tự do trên tập đích hợp lệ, loại phần free của nguồn khỏi phép tính.
6. Kiểm tra có dữ liệu ngoài LVM hoặc vai trò khởi động trên đĩa nguồn không.
7. Lập các mốc kiểm tra trước thêm đích, sau thêm, sau move và sau loại nguồn.
8. Nêu những thông tin còn thiếu khiến chưa thể thực hiện.

Không chạy pvcreate, vgextend, pvchange, pvmove, vgreduce hoặc pvremove trong Bài A. Không thử tháo thiết bị.

**Sản phẩm tự ghi:**

| Mốc | Điều kiện dự kiến | Cách xác minh |
|---|---|---|
| Bắt đầu | Nguồn đúng, dữ liệu bảo toàn | Danh tính, báo cáo, backup đã kiểm tra |
| Đích sẵn sàng | Không chứa dữ liệu cần giữ, đủ PE | Bàn giao, cấu trúc thiết bị, báo cáo PV |
| Sau thêm | Đích đúng VG | pvs/vgs và UUID |
| Sau move | Nguồn hết cấp phát | pvs, maps, lvs và trạng thái tác vụ |
| Sau reduce | Nguồn không còn thành viên | pvs/vgs và cấu trúc LV |
| Trước tháo | Cả đĩa không còn phụ thuộc | Các phân vùng/lớp dùng và quy trình phần cứng |
| Kết thúc | Dữ liệu và dịch vụ hoạt động | Phép kiểm tra ứng dụng, log, hồ sơ mới |

**Tiêu chí đạt:** Có thể giải thích vì sao mỗi điều kiện là cần thiết và vì sao một lệnh thành công chưa đủ thay cho mọi kiểm tra phía sau.

### 13.2. Bài B — Thực hiện trên lab đã được chuẩn bị

Chỉ thực hiện khi người phụ trách đã cấp một máy thử nghiệm có:

- VG dữ liệu riêng, không phải VG hệ điều hành.
- Nguồn và đích được nhận diện rõ.
- Các LV thuộc phạm vi linear thông thường của quy trình.
- Đích mới đã có vùng thiết bị phù hợp và được quyền ghi.
- Dữ liệu mẫu có bản sao kiểm tra được.
- Không có nguồn lỗi I/O hoặc PV missing.
- Có đủ PE đích và kế hoạch nếu thao tác gián đoạn.
- Không có thao tác cấp phát LVM khác chạy đồng thời.

Nếu không đủ điều kiện, dừng ở Bài A. Không tự lấy ổ đang rảnh trên máy làm đích hoặc tạo loop device dựa trên filesystem đang phụ thuộc nguồn để lấp thiếu dung lượng.

**Thực hiện theo các mốc ở mục quy trình minh họa**, thay bằng đường và tên đã xác minh trên lab. Chỉ chuyển bước khi kiểm tra mốc trước đạt.

Không cần cố tình tắt nguồn hoặc rút đĩa giữa pvmove để thử khả năng tiếp tục. Kiểm thử gián đoạn cần một bài riêng có dữ liệu bỏ được và phương án phục hồi.

**Bằng chứng cần giữ:**

- Bản đồ trước và sau.
- Danh tính nguồn/đích.
- PE đã cấp và tự do tại mốc ổn định.
- Kết quả pvmove và kiểm tra nguồn hết cấp phát.
- Kết quả loại nguồn khỏi VG.
- Kết quả đọc dữ liệu mẫu và hoạt động được phép của ứng dụng.
- Giới hạn: phần nào chưa kiểm tra, chẳng hạn boot hoặc khả năng hot-plug.

Hoàn thành LVM trong máy khách không tự có nghĩa đã được phép tháo cáp hoặc xóa đĩa trong giao diện nền tảng.

### 13.3. Bài C — Phân tích trạng thái từng phần

Không tạo sự cố thật. Dùng các dữ kiện giả định:

```text
Đã hoàn tất:
- PV-NEW đã được thêm vào vg_migrate.
- Nguồn đã đặt không nhận cấp phát mới.

Đang quan sát:
- PV-OLD vẫn có 1.536 PE được cấp.
- Có cấu trúc pvmove hiện tại.
- Ứng dụng vẫn đọc được dữ liệu mẫu.

Chưa thực hiện:
- vgreduce
- pvremove
- tháo thiết bị
```

Với extent `4 MiB`, hãy tính lượng cấp phát còn thấy trên nguồn và quyết định bước nào chưa được phép thực hiện.

Kết quả số học là `1.536 × 4 MiB = 6.144 MiB = 6 GiB`. Dữ kiện còn cấu trúc pvmove và còn cấp phát khiến chưa thể loại hoặc tháo nguồn.

Ứng dụng đọc được một tệp không chứng minh tất cả dữ liệu đã chuyển. Cần xác định trạng thái tác vụ hiện tại và tiếp tục/hủy theo quy trình phù hợp; không lấy khả năng đọc mẫu làm tín hiệu bỏ qua phần còn lại.

## 14. Tình huống tự phân tích

Các tình huống độc lập. Trả lời trước khi xem phần tự đối chiếu.

### Tình huống 1 — df còn nhiều chỗ

Một PV có `30 GiB` extent đã cấp cho các LV. Các filesystem bên trong hiện chỉ dùng tổng `8 GiB`. Đích có `10 GiB` PE tự do.

**Cần trả lời:** Có đủ chỗ để di chuyển toàn bộ PV theo mô hình cấp phát đầy đủ không? Vì sao không dùng `8 GiB` để quyết định?

### Tình huống 2 — VFree lớn nhưng nằm trên nguồn

VG có `22 GiB` free, gồm `18 GiB` trên PV nguồn và `4 GiB` trên PV khác. Nguồn có `12 GiB` đã cấp.

**Cần trả lời:** Đích hiện có đủ không? Lượng nào cần được loại khỏi phép tính?

### Tình huống 3 — Di chuyển một LV rồi rút đĩa

Người quản trị dùng phạm vi chỉ một LV để chuyển app sang đích. PV nguồn vẫn còn logs. App hoạt động tốt nên họ muốn rút đĩa cũ.

**Cần trả lời:** Điều kiện nào chưa đạt? Cần kiểm tra báo cáo nào?

### Tình huống 4 — Đã báo 100%

Terminal từng hiển thị 100% của một bước. Sau đó mất kết nối, chưa thấy kết quả cuối. Người dùng muốn chạy vgreduce ngay khi đăng nhập lại.

**Cần trả lời:** Cần xác minh gì trước? Vì sao một dòng tiến độ chưa đủ?

### Tình huống 5 — Hủy rồi coi mọi thứ ở nguồn

Một pvmove không dùng atomic đã bị hủy sau khi một phần dữ liệu được chuyển. Người quản trị cho rằng đích mới lại hoàn toàn không cần thiết.

**Cần trả lời:** Vì sao kết luận không đúng? Cần đối chiếu quan hệ nào?

### Tình huống 6 — Đĩa đã chết

Một PV linear mất hoàn toàn, không có bản sao dự phòng ở lớp khác. Có đĩa trắng mới cùng kích thước. Người dùng định thêm đích rồi pvmove từ tên nguồn cũ.

**Cần trả lời:** Vì sao đây không còn là thay đĩa có kế hoạch? Nguồn dữ liệu phục hồi có thể đến từ đâu?

### Tình huống 7 — Thêm 48, bỏ 32

Dùng mô hình `vg_migrate`: ban đầu VG có `56 GiB` vùng extent. Thêm `48 GiB`, chuyển toàn bộ `24 GiB` khỏi PV cũ rồi bỏ PV cũ `32 GiB`.

**Cần trả lời:** VG cuối bao nhiêu? Tăng ròng bao nhiêu? LV app và logs có tự lớn thêm không?

### Tình huống 8 — Đĩa cũ còn EFI

PV trên đĩa cũ đã được loại khỏi VG. Đĩa đó vẫn chứa một EFI System Partition đang phục vụ máy. Người dùng nói “LVM xong rồi nên rút được”.

**Cần trả lời:** Phạm vi kiểm tra còn thiếu là gì? Có cần một kế hoạch boot riêng không?

### Tình huống 9 — Missing vì chưa mở mã hóa

Sau khởi động, PV trên thiết bị đã mã hóa không hiện. Lớp mã hóa chưa mở. Người dùng muốn chạy removemissing để làm VG hết cảnh báo.

**Cần trả lời:** Vì sao cần điều tra lớp dưới trước? Removemissing có tạo lại dữ liệu không?

### Tình huống 10 — VG tăng nhưng ứng dụng chưa có thêm chỗ

vgextend thành công, VFree tăng. Filesystem tại `/srv/data` không đổi dung lượng.

**Cần trả lời:** Đây có thể là trạng thái đúng không? Những bước nào còn thuộc yêu cầu tăng dung lượng ứng dụng?

### Tình huống 11 — pvremove được dùng thay pvmove

Một người định dùng pvremove để “bỏ nguồn”, sau đó mới tìm cách copy dữ liệu sang đích.

**Cần trả lời:** Thứ tự đúng cần bảo đảm gì? Xóa nhãn khác di chuyển và loại thành viên ra sao?

### Tình huống 12 — Nguồn đang lỗi đọc

Trong lúc di chuyển, kernel liên tục báo I/O error trên nguồn. Người dùng định tăng force hoặc chạy nhiều pvmove song song để nhanh thoát khỏi đĩa.

**Cần trả lời:** Vì sao cần đổi sang đánh giá sự cố? Những thông tin và dữ liệu nào cần ưu tiên?

## 15. Tự đối chiếu các tình huống

### Tình huống 1

Chưa đủ. Theo giả định LV cấp phát đầy đủ, cần xử lý các PE đang cấp trên nguồn, ở đây tương ứng `30 GiB`, không phải chỉ các byte filesystem đang sử dụng.

`10 GiB` đích chưa đáp ứng. Không thu nhỏ hoặc cắt LV theo con số `df` một cách tùy tiện; cần bổ sung nguồn hợp lệ hoặc lập kế hoạch khác.

### Tình huống 2

Chỉ có `4 GiB` free ở phía ngoài nguồn trong dữ kiện này, chưa đủ chuyển `12 GiB`.

`18 GiB` free trên nguồn sẽ bị loại cùng nguồn và không giúp chứa dữ liệu ở đích thay thế. Tổng VFree chưa trả lời được bài toán tháo một PV.

### Tình huống 3

PV chưa hết cấp phát vì còn logs. App hoạt động chỉ nói về một phần công việc.

Xem pvs, maps của nguồn và báo cáo segment của cả VG, gồm thành phần nội bộ liên quan. Chỉ khi nguồn hết mọi cấp phát cần thiết và các điều kiện khác đạt mới xét vgreduce.

### Tình huống 4

Kiểm tra tác vụ còn tồn tại, cấu trúc tạm, kết quả/mã thoát nếu đã ghi nhận, PE nguồn và ánh xạ LV hiện tại. Xem lỗi I/O và trạng thái ứng dụng.

Một phần trăm có thể thuộc bước hoặc trạng thái quan sát trước đó. Quyết định loại nguồn phải dựa vào trạng thái cuối được xác minh, không dựa ký ức về một dòng terminal.

### Tình huống 5

Hủy theo chế độ không atomic có thể để phần đã chuyển ở đích và phần còn lại ở nguồn. Cả hai có thể tiếp tục là thành phần cần thiết.

Phải xem ánh xạ hiện tại và công việc đang dở. Không rút, xóa nhãn hoặc format đích như thể nó tự quay về trước thay đổi.

### Tình huống 6

pvmove cần đọc extent từ nguồn; một tên thiết bị cũ không chứa dữ liệu khi thiết bị đã mất. Đĩa trắng chỉ bổ sung nơi lưu, không là bản sao nguồn.

Đây là nhánh phục hồi: xác định backup, cấu trúc dự phòng có thật hoặc khả năng cứu dữ liệu của thiết bị. Không ép bỏ missing rồi gọi đó là đã thay dữ liệu thành công.

### Tình huống 7

`56 + 48 − 32 = 72 GiB`. Tăng ròng `16 GiB`.

App và logs giữ kích thước logic cũ nếu không có thay đổi LV riêng. pvmove thay nơi đặt dữ liệu, không tự cấp phần tăng cho filesystem.

### Tình huống 8

Còn phụ thuộc ngoài LVM trên cùng đĩa vật lý. Cần kế hoạch cho EFI, bootloader và cấu hình khởi động phù hợp môi trường, cùng cách kiểm tra có khả năng cứu hộ.

PV đã rời VG không đồng nghĩa cả đĩa không còn vai trò. Không rút dựa riêng kết quả LVM.

### Tình huống 9

PV có thể chưa nhìn thấy vì lớp nền chưa được cung cấp. Cần xác minh việc mở mã hóa, đường thiết bị và quyền/phạm vi phát hiện.

Removemissing không giải mã hoặc tạo lại dữ liệu. Dùng nó sai lúc có thể biến vấn đề nhận diện tạm thời thành thay đổi cấu trúc không mong muốn.

### Tình huống 10

Đây là trạng thái có thể hoàn toàn đúng sau mở rộng VG. Còn phải cấp thêm extent cho đúng LV và tăng filesystem nếu yêu cầu cùng khả năng hỗ trợ cho phép, sau đó kiểm tra đúng mount và ứng dụng.

Nếu mục tiêu chỉ là thêm dung lượng dự phòng vào VG, không cần tự làm những bước tiếp theo.

### Tình huống 11

Cần đưa dữ liệu cần giữ khỏi nguồn trước, xác minh nguồn hết cấp phát, loại nguồn khỏi VG rồi mới xét xóa nhãn theo mục tiêu.

pvremove không copy extent, không giữ tên LV hoạt động và không là bước chuẩn bị để cứu dữ liệu sau đó. Không dùng force để vượt kiểm tra nguồn còn thuộc nhóm.

### Tình huống 12

Lỗi đọc có thể làm di chuyển không hoàn tất và việc tăng tải có thể không phù hợp. Force không sửa được dữ liệu không đọc được.

Ưu tiên bảo toàn dữ liệu quan trọng, log lỗi, nhận diện thiết bị, trạng thái checkpoint/ánh xạ và khả năng khôi phục đã có. Giữ các thiết bị cần thiết, đánh giá có tiếp tục đọc hay chuyển quy trình cứu dữ liệu thay vì tăng số tác vụ.

## 16. Bảng kiểm tra hoàn tất một lần thay PV

| Mốc | Bằng chứng cần có |
|---|---|
| Quyền và dữ liệu | Phạm vi thay đổi, backup dữ liệu, yêu cầu ứng dụng |
| Danh tính | Nguồn/đích đúng UUID và thiết bị vật lý |
| Cấu trúc | Kiểu LV và mọi lớp bên dưới/bên trên đã được nhận diện |
| Dung lượng | Đích có đủ PE hợp lệ ngoài nguồn |
| Thêm đích | PV mới vào đúng VG, dung lượng thực được ghi nhận |
| Di chuyển | Công việc hoàn tất, không có lỗi chưa xử lý |
| Nguồn trống | Không còn PE cấp hoặc ánh xạ cần nguồn |
| Loại thành viên | vgreduce thành công và báo cáo sau phù hợp |
| Xử lý nhãn | Chỉ thực hiện khi có mục tiêu và nguồn đã được loại |
| Tháo phần cứng | Cả đĩa không còn phụ thuộc, đúng quy trình nền tảng |
| Kiểm tra sau | Dữ liệu, dịch vụ và boot nếu thuộc phạm vi đã được xác minh |
| Bàn giao | Metadata và bản đồ mới, giới hạn kiểm tra, trạng thái thiết bị cũ |

Một bản bàn giao ngắn nên trả lời được: **đã thêm tài nguyên nào, dữ liệu đã đổi vị trí tới đâu, nguồn còn vai trò gì và ứng dụng đã được kiểm tra bằng cách nào**.

Di chuyển dữ liệu bằng LVM là chuỗi thay đổi có trạng thái. Giữ đúng thứ tự “đủ đích → đưa dữ liệu đi → xác minh nguồn trống → loại thành viên → kiểm tra toàn đĩa” giúp người quản trị thay thiết bị và mở rộng VG với bằng chứng rõ ràng ở từng bước.
