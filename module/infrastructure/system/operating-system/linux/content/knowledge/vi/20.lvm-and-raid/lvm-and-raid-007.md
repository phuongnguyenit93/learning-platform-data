# Thin provisioning và theo dõi dung lượng pool

Một thin logical volume có thể được công bố với kích thước 200 GiB trong khi thin pool cung cấp dữ liệu cho nó mới có 80 GiB. Điều đó không có nghĩa hệ thống đã tạo thêm 120 GiB lưu trữ vật lý. Nó có nghĩa dung lượng được cấp theo nhu cầu ghi, và người quản trị phải bảo đảm phần cung cấp thật luôn đi trước nhu cầu sử dụng.

Với thin provisioning, chỉ nhìn `df` bên trong hệ thống tệp là chưa đủ. Cần theo dõi riêng **data của pool, metadata của pool, extent tự do của volume group và nhu cầu của các thin LV/snapshot**. Bài học dùng Ubuntu làm môi trường quan sát, tập trung vào cách đọc số liệu, dự báo và xử lý đúng lớp.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Giải thích khác biệt giữa LV cấp phát đầy đủ và thin LV.
- Phân biệt thin pool, phần data, phần metadata, thin LV và thin snapshot.
- Đọc `Data%`, `Meta%` và quan hệ pool từ báo cáo LVM.
- Không nhầm kích thước ảo, lượng dữ liệu đã ánh xạ và dung lượng trống trong hệ thống tệp.
- Tính phần dự phòng và ước lượng thời gian còn lại theo tốc độ tăng.
- Xác minh điều kiện của autoextend, gồm giám sát và extent còn khả dụng.
- Hiểu vì sao xóa tệp, trim hoặc xóa snapshot không luôn giải phóng lượng chỗ như dự kiến.
- Phân biệt xử lý thiếu data với sự cố metadata và tránh sửa chữa mù.
- Thực hành quan sát hoặc phân tích số liệu mà không cố tình làm đầy pool.

Bài không yêu cầu tạo pool trên thiết bị đang có dữ liệu, chạy bài ghi phủ dung lượng, thu nhỏ pool hoặc sửa metadata. Các lệnh thay đổi chỉ là ví dụ cho một cấu hình đã được nhận diện và phạm vi đã được cấp quyền.

## 2. Thin provisioning thay đổi thời điểm cấp phát

### 2.1. LV thông thường cấp phát đầy đủ

Với một LV linear thông thường, LVM dành extent từ VG cho thiết bị logic khi tạo hoặc mở rộng LV. Bên trong có thể còn rất nhiều chỗ trống ở filesystem, nhưng phần extent ấy đã được dành cho LV.

```text
VG
└── 100 GiB extent đã dành cho LV
    └── Filesystem đang dùng 10 GiB
```

Phần 90 GiB chưa dùng trong filesystem không tự trở thành VFree của VG.

### 2.2. Thin LV cấp phát theo phần được ghi

Thin LV có kích thước ảo. Khi dữ liệu cần một vùng mới, hệ thống cấp vùng từ thin pool và cập nhật ánh xạ. Vì vậy, kích thước ảo có thể lớn hơn phần lưu trữ thật đã được dành cho pool.

LVM phân biệt nguồn cấp phát của LV thông thường là VG, còn thin LV dùng thin pool. Pool có thành phần data và metadata để quản lý dữ liệu cùng ánh xạ. [Tài liệu lvmthin](https://man7.org/linux/man-pages/man7/lvmthin.7.html)

```text
VG
├── Thin pool
│   ├── Vùng data đã được dành từ VG
│   └── Vùng metadata đã được dành từ VG
│
└── Extent còn tự do của VG, có thể dùng để tăng pool theo kế hoạch

Thin LV
└── Kích thước ảo ứng dụng nhìn thấy
    └── Các vùng đã được ghi ánh xạ vào pool
```

Thin provisioning giúp tránh dành trước toàn bộ nhu cầu tối đa cho mọi volume. Đổi lại, nhiều bên cùng phụ thuộc một nguồn chung cần được theo dõi liên tục.

### 2.3. Overprovisioning là cam kết có điều kiện

Nếu tổng kích thước ảo các thin LV lớn hơn data pool, hệ thống đang công bố nhiều không gian logic hơn nguồn data hiện có. Đây thường được gọi là overprovisioning.

Nó có thể phù hợp khi nhu cầu thực tế thấp hơn tổng mức tối đa và có khả năng bổ sung dung lượng kịp thời. Nhưng nó là một quyết định quản trị, không phải phần dung lượng miễn phí.

Các câu hỏi phải trả lời:

- Nếu mọi bên cùng tăng dữ liệu, mức nhu cầu nào có thể xảy ra?
- Có thể mua, gắn hoặc cấp thêm dung lượng trong bao lâu?
- VG đã có đủ dự phòng cho các lần tăng kế tiếp chưa?
- Tác vụ tự động có thực sự hoạt động không?
- Khi pool gần cạn, ai được cảnh báo và ai có quyền xử lý?

Một thin LV tạo thành công không chứng minh đã có đủ nơi lưu cho mọi byte trong kích thước ảo.

## 3. Các đối tượng trong mô hình thin

### 3.1. Thin pool data

Đây là vùng lưu các block/chunk dữ liệu đã cấp cho thin LV và snapshot. Pool data được cấp từ VG; kích thước pool báo cho người dùng thường phản ánh dung lượng data.

Data pool không phải filesystem để mount trực tiếp. Nó là một phần của cơ chế cung cấp các thin device.

### 3.2. Thin pool metadata

Metadata theo dõi thông tin ánh xạ và chia sẻ dữ liệu của các thin device. Nó có dung lượng riêng và có thể cạn trước khi data cạn.

Cần phân biệt:

- Metadata VG mô tả cấu trúc LVM.
- Metadata thin pool theo dõi các ánh xạ bên trong pool.
- Metadata filesystem quản lý tệp và thư mục bên trên thin LV.

Một công cụ kiểm tra filesystem không tự sửa metadata thin pool. Một bản sao cấu hình VG cũng không tự chứa toàn bộ trạng thái ánh xạ của thin pool.

### 3.3. Thin LV

Thin LV là thiết bị logic có kích thước ảo được ứng dụng hoặc filesystem sử dụng. Nó có quan hệ với một pool cụ thể.

Các tùy chọn tạo pool và tạo thin LV phân biệt kích thước data pool với virtual size của thin LV. Không lấy cùng một tham số kích thước rồi suy rằng mọi lệnh tạo LV cấp phát giống nhau. [Tài liệu lvcreate](https://man7.org/linux/man-pages/man8/lvcreate.8.html)

Thin LV cũng không tự có filesystem. Tạo thiết bị khối và chuẩn bị lớp sử dụng là hai bước khác nhau.

### 3.4. Thin snapshot

Thin snapshot có thể cùng tham chiếu dữ liệu đã tồn tại, rồi phát sinh vùng riêng khi nội dung thay đổi theo cơ chế chia sẻ/CoW.

Vì có chia sẻ, tổng lượng ánh xạ mà từng LV/snapshot thấy có thể lớn hơn lượng data duy nhất pool đang lưu. Xóa một bên cũng không tự giải phóng block nếu bên khác còn tham chiếu.

Snapshot giữ trong cùng pool còn phụ thuộc pool đó. Nó không tạo một bản sao độc lập trước việc mất hạ tầng hoặc hỏng cấu trúc chung.

### 3.5. Các LV nội bộ

Khi xem sâu, có thể gặp các thành phần có hậu tố như `_tdata`, `_tmeta` và một LV spare metadata theo cấu hình. Chúng phục vụ pool, không phải những volume tệp độc lập để format, mount hoặc dọn tùy tiện.

Một spare metadata không phải bản mirror đồng bộ luôn sẵn sàng thay thế metadata đang chạy. Hiểu đúng vai trò phục hồi và cấu trúc thực tế trước khi tính dự phòng.

Không cộng size pool, size tdata và mọi thin LV size thành tổng lưu trữ vật lý. Đó là nhiều lớp của cùng hệ thống.

## 4. Bốn loại dung lượng cần theo dõi

| Đại lượng | Câu hỏi nó trả lời | Không được suy ra |
|---|---|---|
| Virtual size của thin LV | Thiết bị logic cho lớp trên dài bao nhiêu? | Đã dành đủ từng đó dung lượng thật |
| Data pool size và Data% | Vùng data của pool đang được dùng đến mức nào? | Filesystem nào còn bao nhiêu chỗ theo df |
| Metadata size và Meta% | Tài nguyên ánh xạ còn bao nhiêu? | Data% thấp nghĩa mọi thứ an toàn |
| VG free | Có extent chưa cấp để tăng thành phần LVM không? | Pool đã tự có thêm các extent đó |

Còn một lớp khác là filesystem. `df` mô tả dung lượng filesystem đang chứa đường được hỏi, không phải phần dự phòng của thin pool bên dưới.

### 4.1. Vì sao df còn nhiều chỗ nhưng ghi vẫn lỗi?

Giả sử một filesystem trên thin LV 200 GiB mới dùng 20 GiB. Nó có thể báo còn nhiều chỗ. Nhưng nếu nhiều thin LV khác đã làm pool chung cạn data hoặc metadata, lần ghi cần cấp phát mới có thể thất bại ở lớp dưới.

Hai câu “filesystem còn trống” và “pool cạn” có thể cùng đúng. Việc tăng virtual size của thin LV trong lúc đó không tạo thêm data pool.

### 4.2. Vì sao VG còn free nhưng pool vẫn gần đầy?

Extent tự do của VG chưa được cấp cho pool. Nếu chưa có thao tác mở rộng hoặc tự động hóa không hoạt động, pool vẫn giữ kích thước cũ.

`VFree` là nguồn để xử lý, không phải bằng chứng xử lý đã diễn ra. Cần kiểm tra size và phần trăm của đúng pool sau hành động.

### 4.3. Data% và Meta% có mẫu số khác nhau

Pool data có thể hàng trăm GiB, còn metadata thường nhỏ hơn nhiều. `Data%=70` và `Meta%=70` không có nghĩa hai thành phần còn bằng nhau về byte hoặc có cùng thời gian dự phòng.

Cũng không cộng hai phần trăm thành một “tổng độ đầy”. Phải tính riêng lượng còn lại và tốc độ tăng của từng thành phần.

### 4.4. Phần trăm trên một thin LV khác phần trăm trên pool

Trường phần trăm dữ liệu trên một thin LV liên quan tới phần không gian logic của chính volume đã được ánh xạ. Trên pool, nó liên quan tới sử dụng data chung.

Không cộng Data% của nhiều thin LV hoặc lấy trung bình của chúng để thay Data% pool. Virtual size khác nhau và chia sẻ snapshot làm phép cộng đó càng không có ý nghĩa vật lý.

## 5. Quan sát trên Ubuntu

### 5.1. Đúng máy và đúng pool

Bắt đầu bằng môi trường và cây thiết bị:

```bash
hostname
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
```

Trong máy ảo hoặc container, kết quả có thể chỉ phản ánh một phần cấu trúc. Một ổ đĩa ảo còn có thể nằm trên storage thin của host, tạo thêm một lớp cần quản lý.

Không kết luận host còn nhiều chỗ chỉ từ `df` của máy khách. Nếu có nhiều lớp thin, mỗi lớp cần theo dõi theo phạm vi của nó.

### 5.2. Báo cáo quan hệ và trạng thái

Một báo cáo tương tác:

```bash
sudo lvs -a \
  -o vg_name,lv_name,segtype,lv_size,pool_lv,origin,data_percent,metadata_percent,lv_attr
```

`lvs -a` cho phép nhìn các thành phần nội bộ; các trường báo cáo được chọn giúp tránh phụ thuộc riêng đầu ra mặc định. [Tài liệu lvs](https://man7.org/linux/man-pages/man8/lvs.8.html)

Cần xác định dòng nào là pool, dòng nào là thin LV, dòng nào là snapshot hoặc thành phần nội bộ. Một cột để trống ở loại LV không áp dụng không có nghĩa giá trị bằng 0.

Nếu công cụ không nhận một trường:

```bash
sudo lvs -o help
```

Dùng danh sách trường của phiên bản cài đặt. Không thay hệ thống lưu trữ chỉ vì cú pháp báo cáo mới không tồn tại trên bản Ubuntu đang dùng.

### 5.3. Xem kích thước metadata và extent dự phòng

Với VG giả định `vg_thin`:

```bash
sudo lvs -a -o vg_name,lv_name,lv_size,segtype,devices vg_thin
sudo vgs -o vg_name,vg_size,vg_free,vg_extent_size vg_thin
sudo pvs -o pv_name,vg_name,pv_size,pv_used,pv_free
```

Xem phần metadata để có mẫu số khi tính lượng còn lại. Không lấy size data pool nhân Meta%.

Đối chiếu chính sách bố trí và thiết bị thật. VG free đủ tổng số byte chưa chắc đáp ứng mọi ràng buộc, nhất là nếu các thành phần dùng kiểu RAID hoặc yêu cầu vị trí riêng.

### 5.4. Liên hệ với mount và filesystem

Nếu ứng dụng dùng `/srv/data`:

```bash
findmnt --target /srv/data -o SOURCE,TARGET,FSTYPE,OPTIONS
df -h -- /srv/data
```

Nếu cần xác nhận chính thư mục là điểm gắn riêng:

```bash
findmnt --mountpoint /srv/data -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Từ nguồn filesystem, truy về thin LV rồi tới đúng pool. Không chọn pool chỉ vì có tên giống ứng dụng hoặc vì nó là pool duy nhất mà người quản trị nhớ.

### 5.5. Ghi mốc thời gian và đơn vị

Một lần báo cáo cần tối thiểu:

```text
Thời điểm:
Host / môi trường:
VG / pool và UUID cần đối chiếu:
Data size và Data%:
Metadata size và Meta%:
VG free:
Trạng thái monitoring:
Chính sách mở rộng hiệu lực:
Thin LV / snapshot đáng chú ý:
Lỗi hoặc cảnh báo:
```

Cùng một phần trăm ở hai thời điểm có thể mang lượng sử dụng khác nhau nếu pool đã được mở rộng. Vì vậy, lưu cả size và percent, không chỉ percent.

## 6. Ví dụ xuyên suốt: một pool phục vụ nhiều thin LV

### 6.1. Dữ kiện giả định

Đây là mô hình học tập, không phải đầu ra của máy người học.

VG `vg_thin` có tổng vùng extent `400 GiB`. Mô hình giả định các thành phần đều cấp phát linear, không có chi phí RAID hoặc thành phần ngoài danh sách:

| Thành phần trong VG | Dung lượng đã cấp |
|---|---:|
| Data của pool `pool_data` | 200 GiB |
| Metadata đang dùng của pool | 1 GiB |
| Spare metadata trong mô hình | 1 GiB |
| Các LV thông thường khác | 80 GiB |
| Extent chưa cấp của VG | 118 GiB |
| Tổng | 400 GiB |

Pool phục vụ ba thin LV:

| Thin LV | Virtual size |
|---|---:|
| `lv_app` | 200 GiB |
| `lv_logs` | 200 GiB |
| `lv_test` | 100 GiB |
| Tổng virtual size | 500 GiB |

Tại mốc quan sát:

```text
Data% pool = 72%
Meta% pool = 75%

Data tăng ròng trong cửa sổ đo: 4 GiB/giờ
Metadata tăng ròng trong cửa sổ đo: 32 MiB/giờ
```

Các tốc độ là dữ kiện giả định của bài. Chúng không nói mọi workload thực tế đều tăng đều.

### 6.2. Tính lượng đã dùng và còn lại

Data:

```text
Đã dùng ≈ 200 × 72% = 144 GiB
Còn lại ≈ 200 − 144 = 56 GiB
```

Metadata:

```text
1 GiB = 1.024 MiB
Đã dùng ≈ 1.024 × 75% = 768 MiB
Còn lại ≈ 1.024 − 768 = 256 MiB
```

Dấu gần bằng nhắc rằng phần trăm báo cáo có thể được làm tròn và sử dụng thay đổi trong lúc quan sát. Trên hệ thống thật, dùng đơn vị nhất quán và số liệu đủ độ chính xác cho quyết định.

Không lấy `200 GiB × 75%` làm metadata đã dùng. Mẫu số metadata trong bài là `1 GiB`.

### 6.3. Ước lượng thời gian còn lại

Nếu giả sử tốc độ tăng ròng không đổi:

```text
Data:
56 GiB / 4 GiB mỗi giờ = 14 giờ

Metadata:
256 MiB / 32 MiB mỗi giờ = 8 giờ
```

Theo mô hình, metadata là giới hạn sớm hơn. Data mới 72% không làm tình huống trở thành an toàn trong 14 giờ nếu metadata có thể cạn sau 8 giờ.

Đây là **ước lượng lập kế hoạch**, không phải thời điểm hết dung lượng được bảo đảm. Một đợt snapshot, ghi hàng loạt hoặc thay đổi workload có thể làm tốc độ khác hẳn.

### 6.4. Tỷ lệ công bố không phải độ đầy

Tổng virtual size `500 GiB` chia cho data pool `200 GiB` bằng `2,5 lần`. Đây là tỷ lệ công bố dung lượng logic so với nguồn data hiện tại.

Nó không có nghĩa pool đã đầy 250%, cũng không có nghĩa rủi ro chỉ phụ thuộc con số 2,5. Cần xét lượng dùng thực, mức thay đổi, thời gian bổ sung và các bên dùng chung.

Không cộng metadata, spare và toàn virtual size rồi kết luận VG “đã dùng quá 400 GiB”. Mỗi lớp có mẫu số và quan hệ khác nhau.

### 6.5. Dự báo phải gắn với thời gian xử lý

Giả sử việc bổ sung hạ tầng mới cần 12 giờ từ lúc phát hiện tới lúc hoàn tất. Metadata trong mô hình chỉ còn khoảng 8 giờ theo xu hướng hiện tại.

Khi đó, chờ tới một ngưỡng cao hơn có thể quá muộn. Dù VG còn `118 GiB` để tăng cục bộ, phải xác minh tài nguyên đó thực sự đủ và có thể cấp cho thành phần đang cần, cùng người có quyền thực hiện.

Một cảnh báo hữu ích phải cung cấp thời gian còn lại ước tính và khả năng xử lý, không chỉ một ô màu đỏ.

## 7. Đo xu hướng thay vì chỉ nhìn một lần

### 7.1. Hai mốc cùng kích thước

Nếu data pool không đổi kích thước giữa hai mốc:

```text
Tốc độ tăng ròng
≈ (data_used_later − data_used_earlier) / khoảng thời gian
```

Không dùng chênh lệch phần trăm trực tiếp khi size đã đổi.

Ví dụ một pool `200 GiB` từ `60%` lên `64%` trong 2 giờ:

```text
Data đã dùng tăng:
200 × (64% − 60%) = 8 GiB

Tăng ròng trung bình:
8 GiB / 2 giờ = 4 GiB/giờ
```

Làm tương tự cho metadata với size metadata.

### 7.2. Khi pool đã tăng giữa hai mốc

Một pool đang dùng `144 GiB` trên `200 GiB` có Data%=72. Sau khi tăng data lên `240 GiB` và chưa có ghi thêm, Data%=60.

Phần trăm giảm không có nghĩa đã xóa `12%` dữ liệu. Mẫu số tăng, lượng đã dùng vẫn gần `144 GiB`.

Vì vậy, hệ thống theo dõi cần giữ size tại mỗi mốc để tính used/free theo byte. Một đồ thị phần trăm đơn lẻ có thể che việc tổng lượng dữ liệu vẫn tăng.

### 7.3. Phân biệt tăng ròng với lưu lượng ghi

Ứng dụng ghi `100 GiB/giờ` không bắt buộc pool tăng `100 GiB/giờ`. Ghi đè vùng đã có, dữ liệu chia sẻ, discard và workload ảnh hưởng cấp phát thực.

Ngược lại, ghi đè sau snapshot có thể làm cần vùng mới ngay cả khi kích thước filesystem hoặc tệp không tăng. Với CoW, “không append” không có nghĩa “không cần thêm chỗ”.

Đo I/O giúp đánh giá tải; đo tăng data/metadata giúp đánh giá cạn pool. Hai loại chỉ số bổ sung nhau, không thay thế nhau.

### 7.4. Theo dõi đợt tăng mạnh

Một trung bình dài có thể bỏ qua burst ngắn. Cần giữ các cửa sổ phù hợp:

- Mức dùng hiện tại và tốc độ ngắn hạn.
- Tăng trưởng trong giờ/ngày gần nhất.
- Các lần mở rộng và thời điểm hoàn tất.
- Snapshot tạo/xóa cùng thay đổi workload.
- Lỗi autoextend hoặc lỗi I/O.
- VG free còn đủ cho các lần tăng tiếp không.

Nếu dữ liệu thay đổi thất thường, dùng giả định thận trọng và kịch bản thay vì một đường dự báo duy nhất.

## 8. Thiết kế cảnh báo có hành động rõ ràng

### 8.1. Những điều kiện cần cảnh báo

Không chỉ đặt cảnh báo Data%:

| Điều kiện | Ý nghĩa vận hành |
|---|---|
| Data% vượt ngưỡng đã thiết kế | Nguồn dữ liệu vật lý đang giảm |
| Meta% vượt ngưỡng đã thiết kế | Tài nguyên ánh xạ đang giảm |
| Thời gian cạn ước tính ngắn hơn thời gian xử lý | Cần xử lý sớm dù percent chưa quá cao |
| Monitoring không hoạt động | Cơ chế phản ứng tự động có thể không được gọi |
| Autoextend thất bại | Ý định cấu hình chưa thành hành động thành công |
| VG free không đủ lần tăng tiếp | Autoextend sắp hết nguồn |
| Không thu thập được số liệu hoặc pool inactive ngoài dự kiến | Trạng thái chưa được quan sát đáng tin |
| Có lỗi pool hoặc I/O | Chuyển sang đánh giá sự cố |

Không gán giá trị 0 cho cột trống hoặc phép thu thập thất bại. “Không có dữ liệu quan sát” cần một trạng thái riêng.

### 8.2. Chọn ngưỡng theo tốc độ và thời gian phản ứng

Các mức như `70%` hoặc `85%` chỉ có ý nghĩa khi gắn với dung lượng tuyệt đối và thời gian xử lý. Đây có thể là số dùng trong bài tập, không phải một bộ ngưỡng chung cho mọi hệ thống.

Ví dụ còn `10%` của pool `2 TiB` khác còn `10%` của pool `20 GiB`. Metadata còn `10%` cũng có mẫu số khác data.

Khoảng dự phòng cần bao phủ:

```text
Thời gian phát hiện
+ thời gian chuyển cảnh báo
+ thời gian người/automation phản ứng
+ thời gian mở rộng và xác minh
+ dư địa cho burst hoặc sai số
```

Nếu chỉ có người trực trong giờ hành chính, thiết kế cần xét thời gian ngoài giờ. Không đặt một cảnh báo mà chỉ đến khi pool đầy mới có người đọc.

### 8.3. Nội dung một cảnh báo hữu ích

```text
Host:
VG / pool:
Thời điểm và trạng thái lấy số liệu:

Data size / used / free / percent:
Metadata size / used / free / percent:
Xu hướng và thời gian cạn ước tính:
VG free và nhu cầu lần tăng kế tiếp:
Monitoring và policy:
Snapshot/workload liên quan:
Lỗi gần đây:

Hành động cần làm:
Người hoặc nhóm chịu trách nhiệm:
Mốc cần hoàn thành:
```

Không chỉ gửi “pool 90%”. Người xử lý cần biết đang thiếu data hay metadata, có nguồn để tăng hay không và hệ thống còn ghi bình thường không.

## 9. Autoextend: có cấu hình chưa đủ

### 9.1. Chuỗi điều kiện

```text
Pool được giám sát
        ↓
Sự kiện hoặc kiểm tra trạng thái được xử lý
        ↓
Chính sách autoextend hiệu lực
        ↓
Có đủ extent và bố trí phù hợp
        ↓
Lệnh mở rộng thành công
        ↓
Data/metadata thật sự lớn hơn
        ↓
Thu thập lại số liệu và kiểm tra dịch vụ
```

`dmeventd` là daemon giám sát sự kiện Device Mapper; plugin thin theo dõi mức dùng data/metadata và có thể gọi cơ chế mở rộng theo chính sách. [Tài liệu dmeventd](https://man7.org/linux/man-pages/man8/dmeventd.8.html)

Autoextend không mua thêm ổ, không tự làm hypervisor cấp thêm LUN và không bảo đảm mọi ràng buộc phân bổ được đáp ứng.

### 9.2. Xem monitoring của đúng pool

Với pool giả định `vg_thin/pool_data`:

```bash
sudo lvs -o vg_name,lv_name,seg_monitor vg_thin/pool_data
```

Nếu được cấp quyền bật giám sát cho đúng cấu hình:

```bash
sudo lvchange --monitor y vg_thin/pool_data
```

`lvchange --monitor` đăng ký hoặc dừng giám sát LV với dmeventd theo loại hỗ trợ. Đây là thay đổi trạng thái, không chỉ phép hiển thị. [Tài liệu lvchange](https://man7.org/linux/man-pages/man8/lvchange.8.html)

Sau đó đọc lại `seg_monitor`. Trạng thái dịch vụ chung active không thay thế bằng chứng pool cụ thể đã được giám sát.

Trên các máy có unit `lvm2-monitor.service`, có thể xem trạng thái/log của unit đó theo cách quản lý của máy. Tên unit và trạng thái oneshot không tự chứng minh mọi pool đều đã đăng ký thành công.

### 9.3. Hai tham số cần phân biệt

- `thin_pool_autoextend_threshold`: ngưỡng sử dụng để xét tăng.
- `thin_pool_autoextend_percent`: lượng tăng theo phần trăm kích thước hiện có của thành phần được xử lý.

Ví dụ khái niệm: data pool `200 GiB`, tăng `20%` tương ứng khoảng `40 GiB`, không phải tăng lên 20 GiB và không phải tăng thêm 20 điểm phần trăm sử dụng.

Nếu lượng đã dùng giữ `144 GiB`, sau tăng data lên `240 GiB`, Data% gần `60%`. Metadata phải được đánh giá riêng; đừng dùng phép tính data để dự đoán toàn bộ hành động tự động.

Giá trị threshold bằng `100` trong cơ chế LVM này dùng để vô hiệu hóa autoextend, không phải bảo đảm sẽ mở rộng an toàn đúng lúc đầy. Xem giải thích cấu hình trên phiên bản cài đặt trước khi sửa.

### 9.4. Đọc cấu hình hiệu lực

Có thể xem cấu hình gồm cả mặc định:

```bash
sudo lvmconfig --type full \
  activation/thin_pool_autoextend_threshold \
  activation/thin_pool_autoextend_percent
```

`lvmconfig` có các chế độ hiển thị cấu hình khác nhau. Cấu hình mặc định, cấu hình được khai báo và cấu hình hiệu lực theo profile không phải một khái niệm duy nhất. [Tài liệu lvmconfig](https://man7.org/linux/man-pages/man8/lvmconfig.8.html)

Để xem mô tả của các khóa theo bộ công cụ đang cài:

```bash
sudo lvmconfig --type default --withcomments \
  activation/thin_pool_autoextend_threshold \
  activation/thin_pool_autoextend_percent
```

Không coi một khóa không xuất hiện trong chế độ chỉ in phần đã khai báo là giá trị 0. Đọc đúng chế độ và thông báo lỗi.

### 9.5. Profile cho phạm vi cụ thể

Một metadata profile có thể áp chính sách cho VG/LV thay vì sửa một mặc định chung cho mọi pool. LVM phân biệt command profile với metadata profile, cùng thứ tự áp dụng cấu hình. [Tài liệu lvm.conf](https://man7.org/linux/man-pages/man5/lvm.conf.5.html)

Mẫu nội dung để đọc hiểu:

```text
activation {
    thin_pool_autoextend_threshold = 70
    thin_pool_autoextend_percent = 20
}
```

Đây là số giả định phục vụ bài học. Không chép đè toàn `/etc/lvm/lvm.conf` bằng đoạn này.

Nếu có profile đã được tạo và kiểm tra trong quy trình được cấp quyền, cú pháp gắn có thể là:

```bash
sudo lvchange --metadataprofile pool_growth_lab vg_thin/pool_data
```

Chỉ dùng khi profile đó tồn tại ở nơi công cụ mong đợi và chỉ gồm các khóa được phép cho metadata profile. Ghi nhận profile hiệu lực, không chỉ tên profile.

Khi chuyển VG sang máy khác, tên profile lưu trong metadata không tự mang nội dung tệp profile tới host mới. Kế hoạch bàn giao cần có cấu hình tương ứng.

### 9.6. Không kiểm thử bằng cách làm đầy pool

Kiểm tra trong lab ở mức sử dụng thấp, với giới hạn ghi rõ ràng và dung lượng dự phòng. Có thể kiểm tra cú pháp/chính sách, trạng thái monitoring, log và một lần mở rộng được lên kế hoạch.

Không tắt timeout hoặc cố ghi tới 100% để “xem autoextend có chạy không” trên dữ liệu cần giữ. Một thử nghiệm như vậy còn tác động tới mọi thin LV dùng chung pool.

Nếu cần kiểm thử lỗi đầy pool, phải có bài riêng trên môi trường bỏ được, không có đường phụ thuộc tới dữ liệu vận hành. Bài này không yêu cầu thực hiện.

## 10. Mở rộng đúng đối tượng

### 10.1. Tăng data pool khác tăng virtual size

Hai mục tiêu khác nhau:

```text
Tăng pool:
Bổ sung nơi lưu thật cho các thin LV đang dùng chung

Tăng thin LV:
Công bố thêm không gian địa chỉ cho lớp trên của riêng volume đó
```

Nếu pool gần cạn, tăng virtual size của một thin LV không giải quyết nguồn lưu thật. Thao tác còn có thể làm mức nhu cầu tối đa lớn hơn.

Nếu pool còn đủ nhưng filesystem của một thin LV đã chạm giới hạn kích thước riêng, cần xét thin LV và filesystem. Tăng pool lúc đó có thể có lợi cho dự phòng nhưng không tự tăng `df` của filesystem đó.

### 10.2. Ví dụ mở rộng data có cấp quyền

Giả sử:

- Đúng pool `vg_thin/pool_data` đã được nhận diện.
- Pool đang khỏe, chưa trong trạng thái yêu cầu repair.
- Có đủ PE hợp lệ và kế hoạch backup.
- Quy trình cho phép tăng data thêm `40 GiB`.
- Các workload và khả năng mở rộng của môi trường đã được đánh giá.

Trước thao tác:

```bash
sudo lvs -a -o vg_name,lv_name,lv_size,segtype,data_percent,metadata_percent vg_thin
sudo vgs -o vg_name,vg_size,vg_free vg_thin
```

Lệnh minh họa:

```bash
sudo lvextend -L +40G vg_thin/pool_data
```

Dấu `+` biểu thị lượng tăng thêm trong ví dụ, không phải đặt kích thước tổng là 40 GiB. Công cụ còn có thể cần xử lý metadata phù hợp; đọc toàn bộ thông báo và báo cáo sau.

`lvextend` có ngữ nghĩa mở rộng LV và hỗ trợ mở rộng thành phần metadata pool qua tùy chọn riêng. [Tài liệu lvextend](https://man7.org/linux/man-pages/man8/lvextend.8.html)

Không gọi lệnh trên thin LV có tên gần giống rồi kết luận đã tăng pool. Đối số phải là pool đã xác minh.

### 10.3. Xác minh sau mở rộng data

```bash
sudo lvs -a \
  -o vg_name,lv_name,lv_size,segtype,data_percent,metadata_percent,devices \
  vg_thin

sudo vgs -o vg_name,vg_size,vg_free vg_thin
```

Trong mô hình `200 GiB` data đang dùng `144 GiB`, tăng data lên `240 GiB` và chưa có ghi thêm thì Data% gần `60%`.

Nếu metadata không cần tăng và không có cấp phát khác, VG free từ `118 GiB` còn `78 GiB`. Đây là giả định số học của mô hình; báo cáo thật có thể có cấp phát cho metadata, spare hoặc làm tròn extent cần tính thêm.

Các thin LV vẫn giữ virtual size cũ nếu không có thao tác riêng. Không chạy resize filesystem lên chính pool data.

### 10.4. Ví dụ tăng metadata khi pool chưa có lỗi

Nếu đúng metadata cần tăng, pool đang trong trạng thái cho phép và tài nguyên đã được kiểm tra, một lệnh minh họa là:

```bash
sudo lvextend --poolmetadatasize +1G vg_thin/pool_data
```

Đây không phải lệnh sửa mọi trường hợp metadata đầy hoặc hỏng. Nếu đã có lỗi metadata, cờ needs-check, I/O error hoặc yêu cầu repair, phải chuyển nhánh sự cố.

Sau thao tác, xem size thành phần metadata, Meta%, spare liên quan và VG free. Không chỉ xem size data pool rồi kết luận lệnh metadata không làm gì.

Trong mô hình, tăng metadata từ `1 GiB` lên `2 GiB`, giữ lượng dùng `768 MiB` thì:

```text
Meta% mới ≈ 768 / 2.048 × 100 = 37,5%
```

Nếu spare trong mô hình cũng tăng từ `1 GiB` lên `2 GiB`, tổng phần lấy thêm từ VG là `2 GiB`, không phải chỉ `1 GiB`. Khi đã tăng data thêm `40 GiB` trước đó, VG free còn `76 GiB` theo các giả định này.

Mục đích của phép tính là nhắc phải kiểm tra toàn bộ cấu trúc, không hứa mọi lệnh thực tế đều cấp phát đúng một lượng như mô hình.

### 10.5. Giữ đủ nguồn cho lần tăng tiếp theo

Sau một lần mở rộng, cập nhật kế hoạch:

- Pool hiện lớn bao nhiêu?
- Mức dùng theo byte và theo phần trăm là gì?
- Metadata có còn là giới hạn sớm hơn không?
- VG free đủ những lần tăng nào?
- Các pool khác có cạnh tranh cùng nguồn không?
- Có phải bổ sung PV hoặc tăng hạ tầng trước lần sau không?

Nếu dùng hết `100%FREE` cho data pool, có thể mất phần dự phòng cần cho metadata, spare hoặc volume khác. Không dùng một tùy chọn “lấy hết free” như bước mặc định chỉ vì nó giúp Data% giảm mạnh.

Mở rộng là thay đổi thật, không phải cách chỉ sửa con số hiển thị. Không lên kế hoạch thu nhỏ lại ngay nếu không cần dung lượng; khả năng giảm pool có giới hạn và không tương đương thu nhỏ một filesystem thông thường.

## 11. Thu hồi chỗ: xóa tệp, discard và snapshot

### 11.1. Xóa tệp là thay đổi ở lớp filesystem

Khi xóa tệp, filesystem có thể đánh dấu vùng đó dùng lại được bên trong nó. Thin pool bên dưới chưa chắc đã được báo rằng các vùng không còn cần.

Vì thế, `df` có thể giảm Used trong khi Data% pool chưa giảm. Đây không tự chứng minh công cụ báo sai hoặc có rò rỉ dung lượng.

Còn phải xét tệp đã unlink nhưng tiến trình giữ mở, dữ liệu chia sẻ snapshot và cách discard đi qua các lớp.

### 11.2. fstrim thông báo vùng không dùng

`fstrim` yêu cầu discard các block không được filesystem sử dụng và có ích cho storage thin được hỗ trợ. Số byte verbose báo là phạm vi có thể discard được gửi xuống, không phải cam kết từng đó byte unique đã được pool thu hồi. [Tài liệu fstrim](https://man7.org/linux/man-pages/man8/fstrim.8.html)

Với mount đã xác minh và quy trình cho phép, ví dụ là:

```bash
sudo fstrim -v /srv/data
```

Đây là một thao tác tới hệ thống lưu trữ, không chỉ đọc báo cáo. Không dùng `-a` để trim mọi mount chỉ vì đang điều tra một pool.

Trước/sau thao tác, xem đúng pool và ghi mốc. Đọc lỗi hỗ trợ hoặc quyền, không ẩn chúng rồi coi là đã thu hồi thành công.

### 11.3. Chuỗi discard có thể bị giới hạn ở nhiều lớp

Nếu filesystem nằm trong máy khách, còn có ổ ảo, hypervisor và storage host. Nếu có mã hóa hoặc lớp khác, cấu hình truyền discard cũng cần được hiểu.

Không khẳng định chỉ bật một tùy chọn trong filesystem sẽ làm toàn chuỗi trả dung lượng vật lý. Việc discard đi qua lớp mã hóa còn có ý nghĩa về thông tin mẫu sử dụng, cần theo chính sách của môi trường.

Trong LVM, có các chế độ discard như bỏ qua, xử lý ở pool nhưng không truyền xuống, hoặc xử lý và truyền tiếp. Xem trạng thái thay vì đoán:

```bash
sudo lvs -o vg_name,lv_name,discards vg_thin/pool_data
```

`nopassdown` không có nghĩa pool luôn bỏ qua discard; ý nghĩa là không truyền tiếp xuống thiết bị bên dưới sau khi xử lý theo cơ chế pool. `ignore` mới là một trạng thái khác.

Không đổi chế độ discard trong lúc sự cố chưa rõ chỉ để thử làm Data% giảm.

### 11.4. Snapshot có thể giữ các vùng muốn thu hồi

Nếu snapshot còn cần nội dung cũ, việc origin không dùng nội dung đó nữa không tự làm block trở thành chưa được ai tham chiếu.

Ví dụ:

```text
Origin trước đây dùng vùng X
        │
Tạo snapshot
        │
Origin xóa hoặc thay nội dung ở X
        │
Snapshot vẫn cần nội dung cũ
        ↓
Pool vẫn phải giữ phần dữ liệu cần thiết
```

Do đó, xóa tệp rồi trim chưa chắc trả toàn bộ lượng từng ghi. Kích thước chunk và trạng thái chia sẻ còn ảnh hưởng kết quả.

Không tạo một snapshot “để an toàn trước khi dọn” mà không tính rằng snapshot đó có thể giữ chính dữ liệu đang muốn thu hồi và làm tăng nhu cầu về sau.

### 11.5. Xóa thin LV hoặc snapshot là xóa dữ liệu

Chỉ xóa một volume/snapshot khi xác định đúng đối tượng, chủ quản không còn cần, bên sử dụng đã được giải phóng và dữ liệu cần giữ đã được bảo toàn.

`lvremove` là công cụ loại LV; chọn nhầm phạm vi có thể tác động nhiều đối tượng. [Tài liệu lvremove](https://man7.org/linux/man-pages/man8/lvremove.8.html)

Bài không yêu cầu chạy lệnh xóa snapshot thật. Thông tin “nhiều snapshot” chưa đủ để quyết định snapshot nào được bỏ.

Việc loại một thin LV không đồng nghĩa size data pool giảm và extent quay về VG. Nó có thể làm các vùng không còn được tham chiếu trở lại nguồn dùng bên trong pool. Chỗ vẫn được snapshot khác tham chiếu không tự được giải phóng.

### 11.6. Không ghi đầy bằng số 0 để tạo free

Một mẹo ghi số 0 phủ phần trống bên trong filesystem có thể làm thin pool phải cấp phát thêm, thay vì trả dung lượng. Nó có thể làm pool cạn và ảnh hưởng các thin LV khác.

Không dùng `dd` vào raw thin device hoặc tệp lớn để “dọn chỗ” theo một hướng dẫn chung. Phân biệt zeroing, discard, xóa tệp và giải phóng tham chiếu snapshot.

Để tiết kiệm dung lượng, cần đúng cơ chế của các lớp và chính sách dữ liệu, không chỉ chọn một mẫu byte dễ nén.

## 12. Pool đầy: data và metadata không xử lý giống nhau

### 12.1. Data pool cạn

Khi data không còn đủ để cấp phát, một số ghi cần vùng mới sẽ không thể tiếp tục bình thường. Theo cấu hình, hệ thống có thể trả lỗi hoặc xếp hàng trong một khoảng.

Có thể xem chính sách báo cáo:

```bash
sudo lvs -o vg_name,lv_name,whenfull vg_thin/pool_data
```

Đừng coi queue là bộ đệm vô hạn hoặc một bảo đảm không mất dữ liệu. Ứng dụng có thể bị treo, timeout hoặc nhận lỗi khi nguồn chưa được bổ sung kịp.

Không tắt giới hạn chờ trên toàn hệ thống chỉ để giấu hiện tượng. Cần xử lý nguyên nhân thiếu nguồn và đánh giá trạng thái ứng dụng sau lỗi.

### 12.2. Metadata cạn hoặc thao tác metadata lỗi

Đây có thể là sự cố nghiêm trọng hơn việc chỉ thiếu một vùng data mới. Metadata là phần quản lý ánh xạ của toàn pool, nên lỗi có thể ảnh hưởng nhiều thin LV.

Tài liệu kernel phân biệt data hết chỗ với metadata hết chỗ hoặc thất bại giao dịch; pool có thể trả lỗi I/O và cần nhánh kiểm tra/sửa chữa ngoại tuyến trước khi phục hồi vận hành. [Tài liệu thin provisioning của kernel](https://docs.kernel.org/admin-guide/device-mapper/thin-provisioning.html)

Không hứa rằng chỉ chạy một lệnh tăng metadata là xong mọi ca. Nếu pool đã được đánh dấu cần sửa, trạng thái và thứ tự xử lý phải phù hợp.

Không mount hay fsck trực tiếp `_tmeta` như một filesystem chứa tài liệu.

### 12.3. Những bước đầu của xử lý sự cố

1. Ghi thời điểm, pool, data/metadata percent, size và log lỗi.
2. Xác định các ứng dụng/thin LV chung pool có thể bị ảnh hưởng.
3. Giảm hoặc dừng nguồn ghi bằng cơ chế được phép, tránh phát sinh thêm snapshot/bản sao.
4. Xác minh pool thiếu data đơn thuần hay có lỗi metadata/thiết bị.
5. Kiểm tra VG free và khả năng mở rộng đúng thành phần.
6. Lập kế hoạch bảo toàn dữ liệu, ngừng dịch vụ hoặc kiểm tra ngoại tuyến nếu cần.
7. Sau xử lý lớp pool, kiểm tra lại filesystem và ứng dụng theo dấu hiệu, trạng thái và công cụ phù hợp.

Đừng chạy “repair” trên mọi đối tượng vì chữ metadata xuất hiện trong log. Phải chọn đúng lớp và trạng thái.

### 12.4. Công cụ thin không chạy tùy tiện trên metadata đang dùng

`thin_check` có giới hạn đối với live metadata; một chế độ metadata snapshot chuyên biệt cũng không biến mọi phép kiểm tra thành an toàn và đầy đủ trên mọi đối tượng. [Tài liệu thin_check](https://manpages.debian.org/bookworm/thin-provisioning-tools/thin_check.8.en.html)

`thin_repair` đọc metadata đầu vào và ghi kết quả sang đối tượng khác; tài liệu không cho chạy lên live metadata. [Tài liệu thin_repair](https://manpages.debian.org/bookworm/thin-provisioning-tools/thin_repair.8.en.html)

Vì vậy, bài không cung cấp một lệnh sửa trực tiếp `/dev/..._tmeta` để dùng cho mọi ca. Cần quy trình của đúng phiên bản LVM, có backup, kiểm tra các bên đang dùng, thiết bị đầu ra phù hợp và xác minh sau sửa.

Không xóa cờ kiểm tra hoặc dùng force chỉ để làm pool kích hoạt lại khi nguyên nhân còn chưa xử lý.

## 13. Backup và phạm vi ảnh hưởng

### 13.1. Một pool là tài nguyên chung

Data hoặc metadata cạn có thể tác động tới nhiều thin LV, kể cả bên có filesystem còn rất nhiều chỗ logic.

Kế hoạch giám sát phải gắn pool với các dịch vụ dùng nó, không chỉ gửi cảnh báo tới người sở hữu một thin LV bất kỳ.

Nếu một workload thử nghiệm có thể tăng rất nhanh, cần hạn mức, quản lý vòng đời và khả năng cô lập phù hợp. Chỉ công bố virtual size nhỏ hơn chưa giải quyết mọi nhu cầu chia sẻ và snapshot.

### 13.2. Snapshot không thay thế backup dữ liệu

Snapshot trong pool có thể giúp một số quy trình lấy bản trạng thái, nhưng cần phối hợp để ứng dụng nhất quán và chuyển dữ liệu sang nơi có mức độc lập phù hợp.

Nó không bảo vệ trước mọi lỗi của pool, thiết bị nền, tài khoản quản trị hoặc xóa nhầm cả nhóm. Không làm đầy pool chỉ để giữ mọi snapshot vô thời hạn.

### 13.3. vgcfgbackup có giới hạn rõ ràng

`vgcfgbackup` lưu cấu hình VG, không lưu nội dung các LV. [Tài liệu vgcfgbackup](https://man7.org/linux/man-pages/man8/vgcfgbackup.8.html)

Với thin provisioning, không coi tệp cấu hình đó là bản sao đầy đủ metadata ánh xạ thin pool hoặc cách đảo ngược mọi lần xóa thin LV/snapshot.

Không phục hồi metadata VG cũ một cách tùy tiện sau khi trạng thái thin đã thay đổi. Cần khớp metadata, dữ liệu và lịch sử thay đổi theo quy trình phục hồi.

## 14. Tổ chức việc theo dõi để không bỏ sót pool

### 14.1. Thu thập có định danh

Một hệ thống có thể có nhiều VG và nhiều pool trùng tên LV ngắn. Mỗi chuỗi số liệu phải gắn với host, VG, pool và định danh thích hợp.

Nếu công cụ hỗ trợ, báo cáo cấu trúc thuận tiện hơn để thu thập:

```bash
sudo lvs --reportformat json --units b --nosuffix \
  -o vg_name,lv_name,lv_size,segtype,pool_lv,data_percent,metadata_percent,seg_monitor
```

Đây là lệnh quan sát, không tạo hệ thống cảnh báo hoàn chỉnh. Khi tự động hóa, kiểm tra cú pháp và schema của phiên bản cài đặt, giữ trạng thái lỗi và dữ liệu không áp dụng.

Không cắt cột bằng vị trí cố định của đầu ra căn lề rồi mặc định tên không có khoảng hoặc mọi cột luôn xuất hiện. Không biến một giá trị phần trăm dạng chuỗi thành số nếu chưa kiểm tra hợp lệ.

### 14.2. Tách pool đang hoạt động với trạng thái chưa biết

Một pool không active hoặc công cụ không lấy được số liệu có thể để trống một số trường. Cần quyết định theo thiết kế xem trạng thái đó có được mong đợi hay không.

Không báo “0% dùng” nếu đơn giản không có số. Một biểu đồ phẳng đẹp có thể chỉ phản ánh collector mất quyền.

Các trạng thái cần giữ riêng:

- Đo được và hợp lệ.
- Không áp dụng cho loại LV này.
- Đối tượng inactive theo kế hoạch.
- Lỗi thu thập/quyền.
- Đối tượng không còn hiện diện.
- Có cảnh báo hoặc trạng thái bất thường.

### 14.3. Cảnh báo autoextend thất bại phải đi cùng cảnh báo dự phòng

Sau mỗi lần autoextend, VG free giảm. Khi nguồn dự phòng đã ít hơn một lần tăng cần thiết, có thể đến lúc một pool khác cũng cần cùng nguồn.

Ví dụ trong một VG có hai pool, mỗi pool dự kiến cần tăng thêm `40 GiB`. VG còn `50 GiB` không đủ cho cả hai lần tăng nếu chúng cùng tới ngưỡng, dù từng phép xem riêng có vẻ “đủ một lần”.

Đây là bài toán tài nguyên chung. Kế hoạch phải tính các pool cùng nhóm và thứ tự ưu tiên, không chỉ một biểu đồ pool đẹp.

### 14.4. Theo dõi sau thay đổi và sau khởi động

Sau sửa chính sách, mở rộng hoặc khởi động lại:

- Xác nhận pool vẫn có policy đúng.
- Kiểm tra profile cần thiết còn ở host.
- Xem monitoring của từng pool.
- Kiểm tra collector và cảnh báo còn hoạt động.
- Đối chiếu data/metadata size thực.
- Xem lỗi mới của LVM, kernel và ứng dụng.
- Cập nhật dự báo với mẫu số mới.

Không coi một lần mở rộng thành công trước đó là bằng chứng automation sẽ chạy mãi mãi sau nâng cấp hoặc di chuyển máy.

## 15. Thực hành quan sát có kiểm soát

### 15.1. Bài A — Lập bản đồ thin trên máy đã có

**Điều kiện:** Có quyền xem cấu hình trên máy phù hợp. Không đổi policy, không tạo/xóa snapshot và không ghi tải thử.

Thực hiện:

1. Xác định đúng host/máy khách và phạm vi quan sát.
2. Liệt kê LV, pool, origin và thành phần nội bộ.
3. Chọn một pool được phép quan sát.
4. Ghi data size, Data%, metadata size, Meta%.
5. Xem VG free và những pool khác cùng dùng nguồn.
6. Xem monitoring, chính sách và profile liên quan theo quyền được cấp.
7. Liên hệ ít nhất một thin LV với mount/filesystem của nó nếu có.
8. Ghi cảnh báo hoặc giới hạn quyền.

**Tiêu chí đạt:**

- Đúng dòng pool và đúng mẫu số của từng phần trăm.
- Không cộng các lớp nội bộ và virtual size thành dung lượng vật lý.
- Không dùng df để thay thế Data%/Meta%.
- Không coi cấu hình threshold là bằng chứng autoextend đã hoạt động.
- Không tự sửa cấu hình khi chỉ được giao quan sát.

Nếu máy không có thin pool hoặc không đủ quyền, dùng Bài B. Không chuyển một LV hiện có sang thin để tạo môi trường thực hành.

### 15.2. Bài B — Phân tích pool từ số liệu giả định

Dùng mô hình `vg_thin` đã cho:

```text
VG: 400 GiB
Data pool: 200 GiB, Data%=72
Metadata: 1 GiB, Meta%=75
Spare metadata: 1 GiB
LV khác: 80 GiB
VG free: 118 GiB

Virtual size thin LV:
200 GiB + 200 GiB + 100 GiB

Tăng ròng data: 4 GiB/giờ
Tăng ròng metadata: 32 MiB/giờ
```

Yêu cầu:

1. Tính data dùng/còn.
2. Tính metadata dùng/còn theo MiB.
3. Tính thời gian cạn ước tính của từng thành phần.
4. Xác định giới hạn sớm hơn.
5. Tính tỷ lệ virtual size/data pool.
6. Đề xuất thông tin cần có trước một lần tăng.
7. Tính sau khi data tăng `40 GiB`, chưa có ghi thêm.
8. Tính sau khi metadata tăng lên `2 GiB`, chưa có thay đổi lượng dùng.
9. Tính VG free nếu spare cũng phải tăng thêm `1 GiB`.
10. Nêu điều phép tính chưa chứng minh về an toàn vận hành.

**Kết quả số học để tự đối chiếu:**

| Mục | Kết quả theo mô hình |
|---|---:|
| Data đã dùng | 144 GiB |
| Data còn | 56 GiB |
| Metadata đã dùng | 768 MiB |
| Metadata còn | 256 MiB |
| Thời gian data | 14 giờ |
| Thời gian metadata | 8 giờ |
| Tỷ lệ công bố | 2,5 lần |
| Data size sau tăng | 240 GiB |
| Data% mới | 60% |
| Metadata% khi size là 2 GiB | 37,5% |
| VG free sau data +40, metadata +1, spare +1 | 76 GiB |

Các số chỉ đúng theo giả định không có cấp phát hoặc ghi thêm ngoài đề. Chúng không chứng minh ứng dụng nhất quán, pool khỏe hoặc thủ tục mở rộng được phép trong môi trường thật.

### 15.3. Bài C — Đánh giá một policy trước khi áp dụng

Một kế hoạch giả định:

```text
Ngưỡng autoextend: 70%
Lượng tăng: 20% của thành phần hiện có
Monitoring: chưa xác minh
VG free: đủ một lần tăng data, chưa tính metadata/spare
Collector: chỉ lấy df trong máy khách
```

Hãy nêu những phần kế hoạch chưa đạt.

Các thiếu sót chính:

- Chưa xác minh đúng pool được giám sát.
- Chưa có số liệu data/metadata của pool.
- Chưa tính đủ nguồn cho metadata, spare và các pool khác.
- Chỉ nhìn df máy khách chưa thấy nguồn thin vật lý bên dưới.
- Chưa có cảnh báo thất bại, tốc độ tăng và người chịu trách nhiệm.
- Chưa có kết quả kiểm tra policy/profile hiệu lực.

Không cần thay ngưỡng để “sửa” bài này. Trước hết hoàn chỉnh mô hình và điều kiện vận hành.

### 15.4. Bài D — Mở rộng một pool lab đang khỏe

Bài này chỉ dành cho pool riêng được người phụ trách chuẩn bị, đủ VG free, dữ liệu mẫu đã bảo toàn và có quyền mở rộng.

Làm theo mốc:

1. Ghi cấu trúc và chỉ số trước thay đổi.
2. Xác định chính xác data hay metadata cần tăng.
3. Tính nguồn extent và thành phần có thể tăng kèm.
4. Thực hiện một thay đổi được chỉ định.
5. Đọc kết quả và báo cáo lại.
6. So size/percent/used, không chỉ nhìn percent giảm.
7. Kiểm tra thin LV, filesystem và ứng dụng vẫn đúng.
8. Cập nhật nguồn dự phòng và cảnh báo.

Không cần tạo thêm nhiều thin LV để chứng minh overprovisioning. Không tạo snapshot hoặc viết tệp lớn chỉ để đẩy pool tới ngưỡng.

Nếu gặp pool không khỏe hoặc yêu cầu repair, dừng bài mở rộng thông thường và báo trạng thái. Không tiếp tục bằng force.

## 16. Tình huống tự phân tích

Mỗi tình huống độc lập. Trả lời trước khi xem phần tự đối chiếu.

### Tình huống 1 — df còn trống

Filesystem trên thin LV còn 150 GiB. Pool chung báo Data%=99, còn metadata chưa được xem. Ứng dụng nhận lỗi ghi.

**Cần trả lời:** Vì sao hai dữ kiện không mâu thuẫn? Cần xem thêm và ưu tiên gì?

### Tình huống 2 — Data thấp, metadata cao

Pool data mới 45% nhưng metadata 96%. Người quản trị cho rằng chỉ cần cảnh báo khi data trên 90%.

**Cần trả lời:** Vì sao chính sách bỏ sót rủi ro? Mẫu số nào phải được đọc riêng?

### Tình huống 3 — Autoextend có ngưỡng 100

Cấu hình có threshold `100`. Người quản trị nói hệ thống sẽ tự tăng đúng lúc pool đầy nên không cần cảnh báo sớm.

**Cần trả lời:** Ý nghĩa cấu hình này là gì? Còn điều kiện nào cho autoextend?

### Tình huống 4 — Dịch vụ active nhưng pool không monitored

Unit giám sát trên máy báo active, nhưng trường monitoring của pool mục tiêu chưa được xác minh. Một pool khác trên máy có giám sát bình thường.

**Cần trả lời:** Có thể kết luận pool mục tiêu được bảo vệ không? Cần dữ kiện nào?

### Tình huống 5 — Xóa 20 GiB, pool không giảm

Người dùng xóa 20 GiB tệp trong filesystem và df giảm Used. Data% pool gần như không đổi. Có các snapshot cũ.

**Cần trả lời:** Những lớp hoặc tham chiếu nào có thể giải thích? Có nên xóa mọi snapshot ngay không?

### Tình huống 6 — Trim báo nhiều byte

fstrim verbose báo đã gửi một lượng byte rất lớn, nhưng Data% pool giảm ít hơn. Người dùng kết luận phần cứng bị lỗi.

**Cần trả lời:** Kết luận đó có đủ bằng chứng không? Số verbose và số unique thu hồi khác nhau ra sao?

### Tình huống 7 — Tăng virtual size để chữa cạn pool

Một thin LV được tăng từ 200 lên 400 GiB khi pool gần cạn data. Người quản trị chờ Data% giảm.

**Cần trả lời:** Đã tăng lớp nào? Cần thêm nguồn ở lớp nào để giải quyết vấn đề đang nêu?

### Tình huống 8 — Metadata đã lỗi

Pool báo lỗi metadata và có yêu cầu kiểm tra. VG còn nhiều free. Người dùng muốn tăng metadata rồi mount lại mọi thứ ngay.

**Cần trả lời:** Vì sao đây không còn là mở rộng dự phòng thông thường? Cần xử lý theo thứ tự và trạng thái nào?

### Tình huống 9 — Snapshot làm nhu cầu tăng dù tệp không lớn hơn

Sau khi tạo snapshot, ứng dụng ghi đè dữ liệu ở origin. Tổng kích thước tệp trong filesystem gần như không đổi nhưng data pool tăng.

**Cần trả lời:** Cơ chế nào giải thích? Vì sao tốc độ append chưa đủ dự báo?

### Tình huống 10 — Percent giảm sau mở rộng

Data% từ 72 xuống 60 sau khi data size tăng từ 200 lên 240 GiB, chưa có thao tác xóa dữ liệu.

**Cần trả lời:** Có bao nhiêu GiB đã được thu hồi? Tại sao cần lưu size cùng phần trăm?

### Tình huống 11 — VG free đủ cho từng pool

Hai pool cùng dự kiến cần tăng data 40 GiB. VG chỉ có 50 GiB free. Mỗi người phụ trách đều nói pool của mình đủ nguồn để autoextend.

**Cần trả lời:** Kết luận ở cấp chung còn thiếu gì? Cần dự phòng thêm loại tài nguyên nào?

### Tình huống 12 — Coi vgcfgbackup là undo

Một người có file backup cấu hình VG rồi định xóa thin snapshot, cho rằng có thể hoàn tác mọi thứ bằng restore metadata nếu cần.

**Cần trả lời:** Vì sao giả định nguy hiểm? Cần bảo toàn gì trước một lần xóa?

## 17. Tự đối chiếu các tình huống

### Tình huống 1

Filesystem trống là không gian logic của thin LV. Pool còn là nguồn cấp phát thật chung cho nhiều volume, nên nó có thể gần cạn trong khi một filesystem còn trống.

Cần xem metadata, trạng thái/lỗi pool, VG free, monitoring và workload. Hạn chế phát sinh ghi mới theo quyền, chọn nhánh xử lý đúng thành phần và kiểm tra ứng dụng sau lỗi.

### Tình huống 2

Metadata có tài nguyên riêng và có thể là giới hạn sớm. Data thấp không bù cho metadata đã gần cạn.

Đọc size metadata và Meta%, tính lượng còn cùng tốc độ tăng. Cần cảnh báo/khả năng xử lý cả hai, không chỉ data.

### Tình huống 3

Threshold 100 vô hiệu hóa autoextend theo cơ chế đang nêu, không là điểm tăng an toàn.

Autoextend còn cần đúng monitoring, policy hiệu lực, daemon/cơ chế hoạt động, PE khả dụng và hành động thành công. Cần kiểm chứng toàn chuỗi.

### Tình huống 4

Chưa thể kết luận. Một unit active hoặc pool khác monitored không thay thế trạng thái của pool mục tiêu.

Xem trường monitoring của đúng VG/pool, profile, cấu hình và log liên quan. Phải giữ cả kết quả kiểm tra thất bại hoặc không có dữ liệu.

### Tình huống 5

Filesystem có thể chưa gửi discard, chuỗi discard có thể bị giới hạn, chunk chưa hoàn toàn không dùng hoặc snapshot còn giữ block. Cũng cần kiểm tra các nguồn giữ khác và workload mới.

Không xóa mọi snapshot chỉ để thử. Xác định chủ quản, dữ liệu cần giữ và khả năng thu hồi thực tế trước hành động có tính mất dữ liệu.

### Tình huống 6

Chưa đủ bằng chứng lỗi phần cứng. Số verbose là lượng vùng có thể discard gửi xuống và có thể được báo lại qua nhiều lần chạy; nó không bằng cam kết unique bytes đã thu hồi.

So đúng pool trước/sau, xem chia sẻ snapshot, cấu hình discard và các lớp nền. Không dùng một phép trừ đơn giản để kết luận hỏng thiết bị.

### Tình huống 7

Đã tăng virtual size của riêng thin LV. Chưa bổ sung data pool.

Cần nguồn lưu thật cho pool qua các extent hợp lệ, đồng thời xét metadata và dự phòng. Tăng virtual size còn có thể tăng cam kết logic mà không giải quyết cạn nguồn.

### Tình huống 8

Khi metadata đã lỗi hoặc bị yêu cầu kiểm tra, phải đánh giá sự cố, bảo toàn dữ liệu và ngừng các bên dùng theo kế hoạch trước quy trình kiểm tra/sửa chữa phù hợp.

Không khẳng định một lệnh tăng metadata sẽ xóa mọi lỗi. Sau phục hồi lớp pool còn cần đánh giá filesystem và ứng dụng, đặc biệt nếu đã có lỗi I/O.

### Tình huống 9

CoW/sharing có thể phải giữ nội dung cũ cho snapshot và cấp vùng mới cho nội dung bị ghi đè ở origin.

Kích thước tệp không tăng vẫn có thể làm pool tăng. Dự báo cần xét lượng thay đổi và snapshot, không chỉ dữ liệu append hoặc tổng size tệp.

### Tình huống 10

Trong dữ kiện này chưa có bằng chứng thu hồi byte nào. `144 GiB` đã dùng chia cho `240 GiB` cho `60%`, còn trước đó chia cho `200 GiB` cho `72%`.

Lưu size cùng percent giúp phân biệt thay đổi lượng dùng với thay đổi mẫu số. Một đồ thị percent giảm không tự là kết quả dọn dữ liệu.

### Tình huống 11

Hai yêu cầu dùng chung `80 GiB` trong khi nguồn chỉ `50 GiB`, chưa kể metadata, spare, ràng buộc bố trí và các bên khác.

Phải lập ngân sách ở cấp VG/hạ tầng, xác định ưu tiên, thời gian bổ sung và cảnh báo thiếu nguồn. Kết luận riêng từng pool bỏ qua cạnh tranh.

### Tình huống 12

Backup cấu hình VG không phải bản sao đầy đủ dữ liệu và trạng thái thin có thể đảo ngược tùy ý. Xóa snapshot là thay đổi dữ liệu/tham chiếu có thể không hoàn tác như giả định.

Cần xác định snapshot được phép bỏ, bảo toàn dữ liệu cần giữ bằng quy trình phù hợp và biết cách phục hồi thực tế trước hành động.

## 18. Phiếu kiểm tra vận hành thin pool

| Nhóm | Điều cần biết |
|---|---|
| Định danh | Host, VG, pool và phạm vi hạ tầng bên dưới |
| Dữ liệu | Data size, Data%, lượng còn, tốc độ tăng |
| Ánh xạ | Metadata size, Meta%, lượng còn, tốc độ tăng |
| Nguồn dự phòng | VG free, khả năng cấp phát, metadata/spare và các pool cạnh tranh |
| Cấp phát logic | Virtual size, thin LV, snapshot, workload |
| Giám sát | Collector, thời điểm lấy mẫu, trạng thái lỗi/không có dữ liệu |
| Tự động hóa | Monitoring, policy/profile, log thành công hoặc thất bại |
| Thu hồi | Discard, snapshot giữ dữ liệu và giới hạn các lớp |
| Sự cố | Dấu hiệu data full, metadata error, I/O và quy trình ngoại tuyến nếu cần |
| Bảo toàn | Backup độc lập, tính nhất quán ứng dụng và kiểm tra khôi phục |
| Trách nhiệm | Ai nhận cảnh báo, ai được xử lý, thời gian phản ứng |

Thin provisioning chuyển một phần công việc từ “dành trước mọi dung lượng” sang “quản lý nguồn dùng chung và tăng trưởng”. Theo dõi đủ data, metadata, VG free và các bên sử dụng giúp người quản trị giữ cam kết dung lượng có kiểm soát, thay vì chỉ chờ một filesystem báo đầy.
