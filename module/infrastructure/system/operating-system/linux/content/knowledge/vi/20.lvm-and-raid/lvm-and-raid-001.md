# Khái niệm physical volume, volume group và logical volume

Khi quản trị Ubuntu, ta có thể thấy một hệ thống tệp không nằm trực tiếp trên `/dev/sda2` mà trên một đường như `/dev/vg_data/lv_app`. Thiết bị đó được LVM cung cấp. Để hiểu dung lượng đang ở đâu và thay đổi nào tác động đến lớp nào, cần nắm ba đối tượng: **physical volume**, **volume group** và **logical volume**.

LVM giúp tổ chức thiết bị khối linh hoạt hơn, nhưng không tự tạo thêm dung lượng, không tự tạo hệ thống tệp và không mặc định bảo vệ trước hỏng ổ. Bài học dùng Ubuntu làm môi trường quan sát, tập trung vào cách đọc cấu trúc và suy luận cấp phát. Các bài tính dùng LV thông thường kiểu linear, cấp phát đầy đủ, trừ khi nêu rõ ngoại lệ.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Phân biệt thiết bị khối, PV, VG, LV, hệ thống tệp và điểm gắn.
- Giải thích quan hệ một VG chứa nhiều PV và cung cấp nhiều LV.
- Hiểu physical extent và logical extent trong ví dụ cấp phát linear.
- Phân biệt phần trống của thiết bị, PV, VG và hệ thống tệp.
- Đọc các báo cáo `pvs`, `vgs`, `lvs` và liên hệ với `lsblk`, `findmnt`.
- Nhận ra một LV có thể phụ thuộc nhiều thiết bị bên dưới.
- Phân biệt LVM thông thường với thin provisioning, RAID, mã hóa và sao lưu.
- Xác định thông tin cần có trước một thao tác tạo, mở rộng hoặc tháo thành phần.

Phần thực hành chỉ quan sát cấu hình đã có hoặc phân tích dữ liệu giả định. Không cần tạo PV, tạo VG, tạo LV, định dạng hoặc mount thêm thiết bị để hoàn thành bài.

Trên máy chưa dùng LVM, kết quả không có PV/VG/LV là một trạng thái có thể hợp lệ. Không khởi tạo ổ hệ thống chỉ để tạo dữ liệu cho bài học.

## 2. LVM nằm ở đâu trong hệ thống lưu trữ?

### 2.1. Mô hình thông thường

Một cấu trúc đơn giản:

```text
Thiết bị hoặc phân vùng cung cấp lưu trữ
              ↓
       Physical volume — PV
              ↓
        Volume group — VG
              ↓
       Logical volume — LV
              ↓
          Hệ thống tệp
              ↓
           Điểm gắn
              ↓
      Tệp và dữ liệu ứng dụng
```

LVM cung cấp thiết bị khối ảo từ các thiết bị bên dưới. VG tập hợp một hoặc nhiều PV; LV là thiết bị khối logic được hệ thống hoặc ứng dụng sử dụng. Ánh xạ dữ liệu xuống PV được thực hiện qua cơ chế Device Mapper trong kernel. [Tài liệu tổng quan LVM](https://man7.org/linux/man-pages/man8/lvm.8.html)

Không bắt buộc mọi LV đều có hệ thống tệp được mount. LV có thể phục vụ swap hoặc một ứng dụng dùng thiết bị khối trực tiếp theo thiết kế riêng. Bài này chủ yếu dùng trường hợp có hệ thống tệp để liên hệ với dung lượng người quản trị thường nhìn thấy.

### 2.2. So sánh với dùng phân vùng trực tiếp

Không dùng LVM:

```text
Ổ → phân vùng → hệ thống tệp → /srv/app
```

Dùng LVM theo mô hình cơ bản:

```text
Ổ → phân vùng làm PV → VG → LV → hệ thống tệp → /srv/app
```

Lớp LVM tạo sự tách biệt giữa thiết bị vật lý và thiết bị mà hệ thống tệp dùng. Một LV có thể được cấp phát từ nhiều vùng thuộc các PV trong VG, thay vì luôn phải là một dải phân vùng cố định trên một ổ.

Đổi lại, người quản trị phải đọc thêm metadata, cấu trúc ánh xạ và quan hệ phụ thuộc. Khi chẩn đoán, không thể chỉ nhìn điểm gắn rồi đoán ngay ổ vật lý.

### 2.3. Các từ không dùng thay thế cho nhau

| Khái niệm | Đối tượng chính | Ví dụ giả định |
|---|---|---|
| Thiết bị khối | Giao diện truy cập theo khối | `/dev/vdb` |
| Phân vùng | Vùng được mô tả trong bảng phân vùng | `/dev/vdb1` |
| PV | Thiết bị đã được LVM nhận diện và quản lý làm physical volume | PV trên `/dev/vdb1` |
| VG | Nhóm tài nguyên cấp phát và metadata LVM | `vg_data` |
| LV | Thiết bị khối logic trong một VG | `vg_data/lv_app` |
| Hệ thống tệp | Cấu trúc quản lý thư mục và tệp | ext4 trên LV |
| Điểm gắn | Vị trí truy cập hệ thống tệp trong cây thư mục | `/srv/app` |

Một VG không phải thư mục chứa tệp. Một LV không phải tên khác của điểm gắn. Một phân vùng có kiểu dành cho LVM cũng chưa tự chứng minh đã có metadata PV hợp lệ.

## 3. Physical volume — PV

### 3.1. Đầu vào được LVM quản lý

PV là một đối tượng LVM gắn với thiết bị khối đã được chuẩn bị cho LVM. Thiết bị bên dưới có thể là cả ổ hoặc một phân vùng; cũng có thể là thiết bị khối được một lớp khác cung cấp.

Ví dụ:

```text
/dev/vdb1 → PV thứ nhất
/dev/vdc1 → PV thứ hai
```

Từ “physical” không có nghĩa PV luôn tương ứng một ổ vật lý độc lập. Hai phân vùng trên cùng một ổ có thể được tạo thành hai PV; một thiết bị RAID hoặc thiết bị đã giải mã cũng có thể là đầu vào cho lớp PV.

Vì vậy, đếm `2 PV` không đủ để kết luận có hai miền lỗi phần cứng độc lập.

### 3.2. PV có định danh và thông tin quản lý

Một PV có metadata nhận diện, UUID cùng thông tin vùng có thể cấp phát. Khi khởi tạo PV, công cụ có thể ghi nhãn và các vùng metadata lên thiết bị; đây là thao tác ghi, không phải phép kiểm tra vô hại. [Tài liệu pvcreate](https://man7.org/linux/man-pages/man8/pvcreate.8.html)

Không chạy `pvcreate` lên một thiết bị chỉ vì `pvs` chưa liệt kê nó. Thiết bị đó có thể chứa hệ thống tệp khác, lớp mã hóa, RAID, dữ liệu cần giữ hoặc metadata chưa được môi trường hiện tại phát hiện.

Tên `/dev/vdb1` cũng không phải định danh vĩnh viễn. Thứ tự phát hiện thiết bị có thể đổi. Khi lập bản đồ, cần giữ cả thông tin nhận diện phần cứng/phân vùng và UUID LVM phù hợp phạm vi công việc.

### 3.3. PV chưa vào VG và PV đã thuộc VG

Trong cấu hình thông thường, một PV có thể đã được khởi tạo nhưng chưa được đưa vào VG, hoặc đã là thành viên của một VG. Một PV không đồng thời là thành viên cấp phát thông thường của nhiều VG độc lập.

Nếu thấy PV có trường tên VG trống, đừng lập tức kết luận nó “trống hoàn toàn” hoặc được phép tái sử dụng. Trạng thái dữ liệu, lịch sử bàn giao và mục tiêu sử dụng vẫn phải được xác minh.

Nếu một PV đã thuộc VG, mọi hành động xóa hoặc tái khởi tạo phải xét toàn bộ quan hệ VG/LV. Không định dạng trực tiếp thiết bị PV để tạo một hệ thống tệp mới trong khi vẫn cần các LV bên trên.

### 3.4. Dung lượng thiết bị không bằng toàn bộ dung lượng extent

Một phần thiết bị có thể dùng cho nhãn, metadata, căn chỉnh và phần dư không đủ một extent. Vì thế, dung lượng cấp phát trong PV không nhất thiết bằng chính xác dung lượng thô của ổ/phân vùng.

Khi làm bài tính, phải biết con số đã cho là:

- Dung lượng thiết bị thô.
- Dung lượng PV được báo bởi công cụ.
- Số extent quản lý được.
- Số extent còn chưa cấp phát.

Không lấy dung lượng quảng cáo trên vỏ ổ rồi cộng trực tiếp thành dung lượng VG chính xác. Dùng báo cáo thực tế và đơn vị nhất quán.

## 4. Volume group — VG

### 4.1. Một miền quản lý cấp phát

VG tập hợp PV và cung cấp nguồn extent cho các LV trong nhóm. Có thể hình dung nó như một kho tài nguyên được quản lý, nhưng không phải nơi mọi byte của các ổ được dùng tự do mà không có cấu trúc.

```text
PV-A ──┐
       ├── VG vg_data ──┬── LV lv_app
PV-B ──┘               ├── LV lv_logs
                       └── extent còn tự do
```

Một VG có thể chỉ có một PV. LVM vẫn có giá trị ở việc chia và quản lý nhiều LV trong phạm vi thiết bị đó; không cần nhiều ổ để mới được gọi là LVM.

### 4.2. Tổng dung lượng, phần đã cấp và phần tự do

Với VG thông thường trong ví dụ cấp phát đầy đủ:

```text
Tổng extent của VG
    = extent đã cấp cho các cấu trúc LVM
    + extent còn tự do trong VG
```

Cột `VFree` của báo cáo VG liên quan tới phần chưa cấp phát ở lớp VG. Nó không phải lượng trống bên trong hệ thống tệp của một LV.

Một VG có thể `VFree=0` trong khi hệ thống tệp trên LV còn trống 80%. Ngược lại, VG còn nhiều extent tự do nhưng một hệ thống tệp nhỏ bên trên LV vẫn báo đầy.

Trước khi đề xuất mở rộng, phải xác định đang thiếu dung lượng ở lớp nào.

### 4.3. VG không tự làm dung lượng vật lý dư thừa

Đưa thêm một PV vào VG thường mở rộng nguồn tài nguyên cấp phát, nhưng không tự sao chép dữ liệu giữa các PV. Hai PV trong cùng VG chưa nói LV được bố trí theo linear, striped hay RAID.

Công cụ tạo VG cũng có thể khởi tạo các thiết bị chưa là PV tùy cách gọi. Do đó, việc tên lệnh là `vgcreate` không làm nó trở thành thao tác chỉ ghi một tên nhóm ở bộ nhớ. [Tài liệu vgcreate](https://man7.org/linux/man-pages/man8/vgcreate.8.html)

Bài này chỉ nêu tên công cụ để phân biệt vai trò, không yêu cầu chạy tạo VG.

### 4.4. Không tự chuyển tài nguyên giữa các VG

Nếu `vg_app` hết extent tự do còn `vg_backup` có nhiều extent tự do, `vg_app` không tự dùng được tài nguyên của `vg_backup`.

Tên VG là ranh giới quản lý cấp phát. Việc chuyển, tách hoặc gộp tài nguyên giữa các nhóm là một thay đổi cấu trúc cần kế hoạch riêng, xét dữ liệu đang nằm trên PV và các LV đang sử dụng.

Không xóa một PV khỏi VG nguồn chỉ để làm nó xuất hiện ở VG khác. Có thể dữ liệu của nhiều LV vẫn nằm trên PV đó.

## 5. Logical volume — LV

### 5.1. Thiết bị khối được cung cấp cho lớp trên

LV thông thường là thiết bị khối logic lấy dung lượng từ VG. Với một LV linear cấp phát đầy đủ, LVM gán các extent trong VG để hình thành không gian địa chỉ mà lớp trên nhìn thấy.

Ví dụ:

```text
VG vg_data
├── LV lv_app   16 GiB
└── LV lv_logs   8 GiB
```

Trên Ubuntu, đường truy cập thường gặp có dạng:

```text
/dev/vg_data/lv_app
/dev/vg_data/lv_logs
```

Các đường Device Mapper tương ứng cũng có thể xuất hiện. Chúng có thể là những tên khác của cùng một thiết bị, không phải bản sao dữ liệu riêng.

Không cộng dung lượng mọi dòng trong `lsblk` như các ổ độc lập nếu cây đang thể hiện nhiều lớp hoặc cùng thiết bị qua quan hệ khác nhau.

### 5.2. Tên LV có phạm vi trong VG

`vg_data/lv_app` và `vg_test/lv_app` là hai đối tượng khác nhau. Chỉ ghi `lv_app` trong một báo cáo bàn giao có thể gây nhầm.

Dùng đầy đủ tên VG/LV và UUID cần thiết khi có nhiều nhóm. Tên có thể được quản trị viên đổi; UUID và thông tin lớp bên dưới giúp đối chiếu, nhưng cũng cần cẩn trọng với thiết bị sao chép mang metadata trùng.

Không tự suy đường `/dev/mapper` bằng cách nối chuỗi nếu tên chứa dấu gạch ngang. Xem trường `lv_path` và kết quả nhận diện trên máy thay vì đoán quy tắc escape.

### 5.3. LV chưa có hệ thống tệp

Tạo LV không tự đồng nghĩa đã có ext4 hoặc XFS. Một LV có thể mới chỉ là thiết bị khối chưa được chuẩn bị cho mục đích lớp trên.

```text
LV được tạo
    ↓
Chọn mục đích sử dụng
    ↓
Chuẩn bị hệ thống tệp, swap hoặc ứng dụng theo thiết kế
    ↓
Mount hoặc gán cho bên dùng phù hợp
```

Tương tự, một LV không đang mount không có nghĩa không có dữ liệu. Nó có thể chứa dữ liệu cần giữ, đang dùng dạng khác hoặc chưa được kích hoạt đúng môi trường.

Không dùng `mkfs` như phép kiểm tra LV có hoạt động không. Đây là thao tác tạo hệ thống tệp và có thể phá dữ liệu cũ.

### 5.4. Một LV có thể dùng nhiều PV

Một LV linear không bắt buộc nằm trọn trên một PV. Nó có thể có nhiều đoạn ánh xạ tới các vùng khác nhau của các PV trong cùng VG.

Kernel có target linear để ánh xạ một dải địa chỉ logic tới dải tương ứng trên thiết bị bên dưới; đây là một thành phần nền tảng cho quản lý volume. [Tài liệu dm-linear](https://docs.kernel.org/admin-guide/device-mapper/linear.html)

Từ phía hệ thống tệp, LV có thể hiện như một thiết bị liền mạch. Về quan hệ phụ thuộc, nó vẫn có thể cần nhiều thiết bị bên dưới để đọc đầy đủ dữ liệu.

Không tháo một PV vì “hệ thống tệp chỉ mount một LV”. Lớp trên nhìn một thiết bị không có nghĩa lớp dưới chỉ có một nguồn.

### 5.5. Kiểu LV ảnh hưởng cách tính tài nguyên

LVM có nhiều loại LV và cấu trúc nội bộ. LV linear thường được dùng để học cấp phát cơ bản; striped, RAID, snapshot, thin và cache cần mô hình chi tiết hơn.

Các LV thông thường cần extent cấp phát từ VG, còn các loại đặc biệt có thể có thành phần hoặc quy tắc riêng. [Tài liệu lvcreate](https://man7.org/linux/man-pages/man8/lvcreate.8.html)

Vì vậy, bài tính “1 GiB LV cần 1 GiB extent dữ liệu” trong bài chỉ áp dụng cho giả định linear cấp phát đầy đủ đã nêu, không mở rộng thành công thức chung cho mọi loại LV.

## 6. Physical extent và logical extent

### 6.1. Đơn vị cấp phát

LVM chia vùng dữ liệu quản lý được của PV thành các **physical extent**, viết tắt PE. Không gian logic của LV được mô tả bằng các **logical extent**, viết tắt LE, với kích thước extent phù hợp trong VG.

Trong ví dụ linear cấp phát đầy đủ, có thể theo dõi mỗi LE của LV được ánh xạ tới một PE:

```text
LV:  LE 0  LE 1  LE 2  LE 3
       │     │     │     │
       ▼     ▼     ▼     ▼
PV:  PE 8  PE 9  PE 20 PE 21
```

LE liền nhau về logic không bắt buộc mọi PE nằm liền nhau trên thiết bị. Lớp ánh xạ giữ quan hệ này.

Kích thước extent là tham số cấu hình, phải đọc từ VG đang dùng. Không mặc định mọi hệ thống đều dùng con số trong ví dụ.

### 6.2. Không nhầm extent LVM với block hệ thống tệp

Giả sử VG dùng extent `4 MiB`, còn hệ thống tệp trên LV có đơn vị quản lý dữ liệu nhỏ hơn. Hai lớp có mục tiêu khác nhau:

- LVM quản lý ánh xạ và phân bổ các vùng thiết bị khối.
- Hệ thống tệp quản lý cấu trúc và nội dung bên trong thiết bị được cung cấp.

Tạo một tệp 1 KiB không có nghĩa LVM tạo thêm một PE 4 MiB cho LV thông thường. Với LV đã cấp phát đầy đủ, phần extent đó đã được dành cho LV; hệ thống tệp sử dụng không gian bên trong nó.

Đây là điểm giúp phân biệt vì sao xóa một tệp thường không làm `VFree` của VG tăng.

### 6.3. Đọc số extent để tính chính xác

Với một bài tính sử dụng đơn vị nhị phân:

```text
1 MiB = 1.048.576 byte
1 GiB = 1.024 MiB
```

Nếu extent là `4 MiB`:

```text
1 GiB / 4 MiB = 256 extent
8 GiB / 4 MiB = 2.048 extent
16 GiB / 4 MiB = 4.096 extent
```

Khi xem báo cáo thực, các giá trị có thể được làm tròn hoặc có dấu chỉ không bằng con số in ra tuyệt đối. Dùng số extent và kích thước extent khi cần đối chiếu chính xác.

Không trộn `GB` thập phân trên nhãn ổ với `GiB` nhị phân trong bài tính rồi coi phần chênh là dữ liệu bị mất.

### 6.4. Dung lượng yêu cầu có thể cần làm tròn

Nếu kích thước cần cấp không phải bội của extent, công cụ phải xử lý theo đơn vị cấp phát phù hợp và có thể báo làm tròn.

Ví dụ khái niệm: yêu cầu `10 MiB` với extent `4 MiB` không tương ứng một số nguyên extent. Nếu bố trí được làm tròn lên `3 extent` thì dung lượng kết quả là `12 MiB`. Không lấy kích thước yêu cầu thay cho kích thước thực tế sau lệnh.

Trong thay đổi thật, đọc thông báo và báo cáo kết quả. Bài không yêu cầu tạo LV chỉ để kiểm chứng quy tắc làm tròn.

## 7. Ví dụ xuyên suốt: hai PV, một VG, ba LV

### 7.1. Dữ kiện giả định

Đây là **mô hình học tập**, không phải đầu ra thu thập từ một máy thật.

- Có một VG tên `vg_lab`.
- Kích thước extent của VG là `4 MiB`.
- PV-A cung cấp đúng `8.192 PE` có thể quản lý.
- PV-B cung cấp đúng `4.096 PE` có thể quản lý.
- Các số PE đã loại trừ nhãn, metadata, căn chỉnh và phần dư của thiết bị.
- Chỉ có ba LV linear cấp phát đầy đủ, không RAID, không thin, không snapshot hoặc cache.
- Không có thành phần LVM nội bộ nào khác chiếm extent trong mô hình.

Hai PV có dung lượng vùng extent:

| Thành phần | Số PE | Phép tính | Dung lượng extent |
|---|---:|---|---:|
| PV-A | 8.192 | `8.192 × 4 MiB` | 32 GiB |
| PV-B | 4.096 | `4.096 × 4 MiB` | 16 GiB |
| Toàn VG | 12.288 | `12.288 × 4 MiB` | 48 GiB |

Dung lượng `32 GiB` và `16 GiB` ở bảng là **vùng extent được cho trong đề**, không phải khẳng định thiết bị thô cùng kích thước đó sẽ cho đúng từng đó dung lượng PV thực tế.

### 7.2. Cấp phát ban đầu

Ba LV:

| LV | Dung lượng | Số LE | PE được cấp trong mô hình |
|---|---:|---:|---|
| `vg_lab/lv_app` | 16 GiB | 4.096 | PV-A: PE `0–4.095` |
| `vg_lab/lv_logs` | 8 GiB | 2.048 | PV-A: PE `4.096–6.143` |
| `vg_lab/lv_archive` | 4 GiB | 1.024 | PV-B: PE `0–1.023` |

Các dải bao gồm cả hai đầu. Ví dụ `4.096–6.143` có `6.143 − 4.096 + 1 = 2.048` PE.

Phần tự do:

| Thành phần | PE đã cấp | PE còn tự do | Dung lượng tự do |
|---|---:|---:|---:|
| PV-A | 6.144 | 2.048 | 8 GiB |
| PV-B | 1.024 | 3.072 | 12 GiB |
| VG | 7.168 | 5.120 | 20 GiB |

Kiểm tra tổng:

```text
Dung lượng LV:
16 + 8 + 4 = 28 GiB

Vùng extent của VG:
28 GiB đã cấp + 20 GiB tự do = 48 GiB
```

Sơ đồ:

```text
PV-A: 32 GiB vùng extent
┌──────────────────┬─────────────┬─────────────┐
│ lv_app: 16 GiB   │ logs: 8 GiB │ free: 8 GiB │
└──────────────────┴─────────────┴─────────────┘

PV-B: 16 GiB vùng extent
┌─────────────────┬────────────────────────────┐
│ archive: 4 GiB  │ free: 12 GiB               │
└─────────────────┴────────────────────────────┘

Cả hai PV thuộc vg_lab
```

Không dùng sơ đồ này để suy rằng mọi VG thực tế sẽ đặt LV theo thứ tự hay vị trí như vậy. Đây là một phương án bố trí đã được đề bài quy định.

### 7.3. Đọc bốn loại dung lượng trong cùng cấu hình

Giả sử hệ thống tệp trên `lv_logs` chỉ còn `500 MiB` trống, còn `lv_app` có `10 GiB` trống bên trong hệ thống tệp.

Ta có thể cùng lúc nói:

- `lv_logs` có thiết bị logic kích thước `8 GiB`.
- Hệ thống tệp bên trong `lv_logs` còn khoảng `500 MiB` theo phép đo đã cho.
- `lv_app` còn `10 GiB` bên trong hệ thống tệp của nó.
- VG còn `20 GiB` extent chưa cấp.

Bốn con số không được cộng hoặc chuyển đổi tùy ý. `10 GiB` trống bên trong `lv_app` chưa phải `10 GiB` tự do mà `lv_logs` có thể dùng ngay.

Trong mô hình này, mở rộng `lv_logs` có thể xét phần `20 GiB` tự do ở VG mà chưa phải đụng đến kích thước `lv_app`. Việc thực hiện còn cần kế hoạch cho hệ thống tệp và ứng dụng.

### 7.4. Nhu cầu tăng logs thêm 12 GiB

Nhu cầu thêm:

```text
12 GiB = 12 × 1.024 MiB = 12.288 MiB
12.288 MiB / 4 MiB = 3.072 extent
```

VG có `5.120` extent tự do nên xét riêng dung lượng linear trong mô hình, đủ cho `3.072` extent mới. Sau thay đổi dự kiến:

```text
lv_logs:
8 GiB + 12 GiB = 20 GiB
2.048 LE + 3.072 LE = 5.120 LE

VG còn tự do:
5.120 PE − 3.072 PE = 2.048 PE
2.048 × 4 MiB = 8 GiB
```

Một cách bố trí thêm có thể là:

- Lấy `2.048 PE` cuối còn trống của PV-A.
- Lấy `1.024 PE` từ vùng trống của PV-B.

Khi đó `lv_logs` trải trên hai PV. Cụ thể trong phương án đã chọn:

| LE của lv_logs | PE bên dưới | Dung lượng |
|---|---|---:|
| `0–2.047` | PV-A `4.096–6.143` | 8 GiB ban đầu |
| `2.048–4.095` | PV-A `6.144–8.191` | 8 GiB thêm |
| `4.096–5.119` | PV-B `1.024–2.047` | 4 GiB thêm |

Phần PV-A liền kề có thể được công cụ gộp thành một segment hiển thị lớn hơn. Số dòng segment không bắt buộc bằng số bước cấp phát đã mô tả.

Đây là tính toán thiết kế, không phải yêu cầu chạy lệnh mở rộng. Phương án thật còn phụ thuộc chính sách cấp phát, ràng buộc vị trí và trạng thái hệ thống.

### 7.5. Điều thay đổi và điều chưa thay đổi

Sau khi **chỉ xét lớp LV** đã tăng đến `20 GiB`:

- Thiết bị khối LV có thêm không gian địa chỉ.
- VG giảm extent tự do tương ứng theo mô hình.
- LV bắt đầu phụ thuộc thêm PV-B trong phương án trên.
- Hệ thống tệp bên trên chưa được chứng minh đã dùng thêm dung lượng.

Một số công cụ có thể phối hợp mở rộng LV và hệ thống tệp trong một quy trình, nhưng đó là hành vi có điều kiện, không phải quy luật “LV lớn thì filesystem tự lớn”.

Nếu ứng dụng vẫn báo dung lượng cũ, phải kiểm tra lớp hệ thống tệp và đường mount đúng trước khi kết luận mở rộng LV thất bại.

## 8. Các lớp “free” không dùng thay thế nhau

| Lớp có phần trống | Ví dụ | Ý nghĩa | Chưa tự trở thành |
|---|---|---|---|
| Thiết bị | Cuối ổ chưa thuộc phân vùng | Chưa được phân vùng tương ứng dùng | PE tự do trong PV |
| PV/VG | PE còn chưa cấp cho LV | Có thể xét cấp phát theo ràng buộc LVM | Dung lượng filesystem đã mở rộng |
| LV | Thiết bị lớn hơn phạm vi filesystem đang dùng | Có không gian lớp trên chưa dùng tới | Thư mục mới hoặc quyền ghi |
| Hệ thống tệp | Blocks còn cho tệp và metadata | Ứng dụng có thể dùng theo quyền/quota | VFree của VG |
| Thin pool | Dữ liệu/metadata pool chưa dùng | Tài nguyên cho thin LV theo cơ chế riêng | Toàn bộ VFree của VG |

### 8.1. Thêm ổ chưa đồng nghĩa tăng filesystem

Một chuỗi thay đổi có thể cần nhiều bước khái niệm:

```text
Thiết bị được mở rộng hoặc thêm mới
    ↓
Lớp phân vùng / RAID / mã hóa liên quan được xử lý nếu có
    ↓
PV nhìn nhận vùng tài nguyên phù hợp
    ↓
VG có thêm nguồn cấp phát
    ↓
LV được tăng theo kế hoạch
    ↓
Hệ thống tệp được tăng nếu hỗ trợ và phù hợp
    ↓
Ứng dụng thấy dung lượng qua đúng điểm gắn
```

Không phải tình huống nào cũng cần mọi bước, nhưng phải biết bước nào đã làm và bước nào chưa. Không chạy một chuỗi lệnh mẫu chung lên mọi máy.

### 8.2. Xóa tệp thường không làm VFree tăng

Với LV linear cấp phát đầy đủ, LVM đã dành extent cho LV. Khi ứng dụng xóa tệp bên trong, hệ thống tệp có thể tái sử dụng phần đó cho tệp khác, nhưng kích thước LV và số extent dành cho LV không tự giảm.

Đừng gọi đó là “LVM không thu hồi dung lượng” nếu yêu cầu thực tế chỉ là tái sử dụng bên trong filesystem. Cần phân biệt tái sử dụng dữ liệu lớp trên với trả extent về VG.

Thin provisioning và discard có cơ chế riêng; không áp dụng kết luận hoặc lệnh của chúng cho LV thông thường mà chưa nhận diện loại.

### 8.3. Thu nhỏ không phải thao tác ngược đơn giản

Muốn trả một phần dung lượng LV về VG, có thể phải thay đổi cấu trúc bên trong trước và xác minh filesystem có hỗ trợ thu nhỏ hay không. Thu nhỏ thiết bị khối khi dữ liệu cần thiết còn ở ngoài giới hạn mới có thể làm mất dữ liệu.

Không lấy dung lượng trống do `df` báo làm kích thước được phép cắt ngay. Vị trí dữ liệu, metadata và khả năng của filesystem quan trọng hơn phép trừ đơn giản.

Bài khái niệm này không cung cấp lệnh thu nhỏ. Khi có nhu cầu thật, cần kế hoạch riêng cho đúng hệ thống tệp, ứng dụng, sao lưu và cửa sổ vận hành.

## 9. LVM, RAID, mã hóa và sao lưu

### 9.1. Hai PV trong VG không tự tạo RAID

Một LV linear trải trên hai PV cần các phần dữ liệu đã phân bổ ở cả hai. Không có nghĩa mỗi khối tự có thêm một bản sao.

Nếu một thiết bị bị mất, các LV phụ thuộc vùng trên thiết bị đó có thể không đọc đầy đủ hoặc không hoạt động. Không thể dự đoán phạm vi chỉ từ tên VG; cần bản đồ LV và kiểu segment thực tế.

LVM có kiểu RAID LV riêng với quy tắc bố trí, số thiết bị và đánh đổi về dung lượng, khả năng chịu lỗi. Đó là cấu hình phải được xác định rõ, không tự sinh khi thêm PV. [Tài liệu LVM RAID](https://man7.org/linux/man-pages/man7/lvmraid.7.html)

### 9.2. Miền lỗi nằm dưới lớp tên

Hai PV trên hai phân vùng của cùng ổ vẫn mất cùng nhau nếu ổ đó hỏng. Hai ổ trong một vỏ hoặc trên cùng hạ tầng cũng có thể chia sẻ các điểm lỗi khác.

Thiết kế chịu lỗi cần xét thiết bị thật, bộ điều khiển, nguồn, đường kết nối và cấu hình RAID thực tế. `#PV=2` không phải một bằng chứng đủ.

Không rút thử một thành viên trên máy vận hành để kiểm tra suy luận trong bài. Kiểm thử lỗi cần môi trường và kế hoạch riêng.

### 9.3. Mã hóa có thể đặt ở nhiều vị trí

Hai mô hình khái niệm có thể gặp:

```text
Mô hình A:
Ổ/phân vùng → lớp mã hóa đã mở → PV → VG → LV → filesystem

Mô hình B:
Ổ/phân vùng → PV → VG → LV → lớp mã hóa đã mở → filesystem
```

Đây là hai cách bố trí khác nhau, với phạm vi bảo vệ và thứ tự mở/đóng khác nhau. Không khẳng định LVM luôn nằm trên hoặc luôn nằm dưới mã hóa.

Khi quan sát `lsblk`, đọc quan hệ thực tế. Nếu nhìn thấy chữ ký mã hóa mà chưa mở, việc không thấy PV ở lớp sau không cấp quyền khởi tạo lại đầu vào.

### 9.4. Metadata LVM không phải nội dung ứng dụng

Thông tin cấu hình LVM mô tả PV, VG, LV và ánh xạ; dữ liệu tệp nằm trong lớp lưu trữ của LV theo cách filesystem/ứng dụng quản lý.

`vgcfgbackup` tạo bản sao metadata cấu hình VG, không sao lưu nội dung dữ liệu các LV. [Tài liệu vgcfgbackup](https://man7.org/linux/man-pages/man8/vgcfgbackup.8.html)

Có bản metadata tốt không có nghĩa đã bảo toàn tài liệu, cơ sở dữ liệu hay tệp máy ảo. Cần sao lưu dữ liệu ứng dụng và kiểm tra khôi phục theo yêu cầu.

LVM snapshot, nếu dùng, cũng cần được đánh giá riêng về dung lượng, tính nhất quán ứng dụng và mức độc lập trước sự cố. Tên “snapshot” không tự thay thế một bản sao lưu phù hợp.

## 10. Quan sát LVM trên Ubuntu

### 10.1. Bắt đầu từ đúng máy và phiên làm việc

Xác định đang ở host, máy ảo, phiên SSH hay container. Chạy trong môi trường không thấy đầy đủ thiết bị có thể cho báo cáo thiếu so với host thật.

Có thể xem:

```bash
hostname
lsblk -p -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
```

`lsblk` thể hiện thiết bị khối và quan hệ giữa chúng. Một thiết bị có thể xuất hiện nhiều lần trong cây khi quan hệ phức tạp; đầu ra mặc định và cột hỗ trợ phụ thuộc phiên bản. [Tài liệu lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html)

Nếu không hỗ trợ `MOUNTPOINTS`, xem `lsblk --help` và chọn cột phù hợp. Không cần nâng cấp kernel hoặc thay cấu hình lưu trữ chỉ để hiển thị đúng một mẫu.

Trong cây có thể thấy `LVM2_member` ở lớp PV và ext4/XFS ở lớp LV. Đây là gợi ý phân tầng; phải đối chiếu thêm báo cáo LVM để biết quan hệ cụ thể.

### 10.2. Ba lệnh báo cáo tương ứng ba lớp

```bash
sudo pvs
sudo vgs
sudo lvs
```

Đây là các lệnh báo cáo, khác với lệnh tạo hoặc sửa cấu trúc. Dùng quyền phù hợp để đọc thiết bị và metadata theo chính sách của máy.

LVM phân biệt nhóm lệnh thiên về báo cáo với nhóm xử lý làm thay đổi trạng thái. Tên có chữ scan hoặc backup cũng không nên mặc định coi là hoàn toàn tương đương nhóm báo cáo. [Tài liệu lvmreport](https://man7.org/linux/man-pages/man7/lvmreport.7.html)

Không tự thêm `--nolocking` hoặc tùy chọn bỏ kiểm tra khi gặp lỗi. Đọc thông báo, xác định quyền và môi trường trước.

### 10.3. Đọc PV: nguồn đang thuộc nhóm nào?

Một báo cáo có chọn cột:

```bash
sudo pvs -o pv_name,pv_uuid,vg_name,pv_size,pv_free
```

Các câu hỏi cần trả lời:

- PV được trình bày qua thiết bị nào?
- UUID PV nào cần đối chiếu?
- Nó thuộc VG nào?
- Dung lượng và phần chưa cấp được báo là bao nhiêu?
- Có cảnh báo thiếu thiết bị, định danh trùng hoặc phạm vi quét bị giới hạn không?

`pvs` hỗ trợ báo cáo có chọn trường và tùy chọn đơn vị. Thiết bị nhìn thấy còn chịu cấu hình và cách công cụ chọn nguồn. [Tài liệu pvs](https://man7.org/linux/man-pages/man8/pvs.8.html)

Đừng coi một dòng PV là một đĩa vật lý độc lập. Truy tiếp từ đường thiết bị xuống các lớp bên dưới nếu mục tiêu là hiểu quan hệ phần cứng.

### 10.4. Đọc VG: phần cấp phát chung

```bash
sudo vgs -o vg_name,vg_uuid,pv_count,lv_count,vg_size,vg_free
```

Để xem extent khi phiên bản hỗ trợ các trường tương ứng:

```bash
sudo vgs -o vg_name,vg_extent_size,vg_extent_count,vg_free_count
```

Tên trường dài thường được công cụ rút gọn thành tiêu đề cột. Ghi rõ đơn vị và ý nghĩa thay vì chỉ chép tiêu đề tắt vào phiếu bàn giao.

`vgs` báo thông tin ở cấp VG; số LV hoặc dung lượng nhóm phải được diễn giải cùng loại LV và cấu trúc nội bộ khi có. [Tài liệu vgs](https://man7.org/linux/man-pages/man8/vgs.8.html)

Nếu công cụ không nhận một trường, xem danh sách hỗ trợ:

```bash
sudo vgs -o help
```

Không đoán tên trường rồi sửa cấu hình LVM để làm nó xuất hiện. Các trường báo cáo có thể khác phiên bản; mục tiêu là lấy cùng loại dữ kiện.

### 10.5. Đọc LV: thiết bị nào được cung cấp?

```bash
sudo lvs -o vg_name,lv_name,lv_uuid,lv_size,lv_attr,lv_path
```

Cần phân biệt:

- Tên nhóm và tên volume.
- Kích thước thiết bị logic.
- Thuộc tính trạng thái/loại, phải đọc theo tài liệu.
- Đường thiết bị hiện có để đối chiếu lớp trên.
- Dấu hiệu đây là thin, pool, snapshot, RAID hoặc cấu trúc khác.

Không học thuộc một chuỗi `lv_attr` mẫu rồi suy rằng mọi ký tự cùng vị trí đều có ý nghĩa đơn giản trong mọi loại LV. Dùng tài liệu phiên bản đang cài khi cần giải mã thuộc tính cụ thể.

### 10.6. Xem segment và thiết bị bên dưới

Khi đã xác định một VG/LV cụ thể, ví dụ giả định `vg_data/lv_app`:

```bash
sudo lvs --segments \
  -o vg_name,lv_name,segtype,seg_start,seg_size,devices \
  vg_data/lv_app
```

Một LV có thể có nhiều dòng segment. Trường thiết bị có thể hiển thị thêm offset hoặc tham chiếu tới thành phần nội bộ, tùy kiểu LV.

`lvs` hỗ trợ báo cáo segment; `-a` còn có thể hiển thị các LV nội bộ không dùng độc lập như một LV dữ liệu thông thường. [Tài liệu lvs](https://man7.org/linux/man-pages/man8/lvs.8.html)

Ví dụ dùng để quan sát sâu hơn:

```bash
sudo lvs -a -o vg_name,lv_name,segtype,lv_size,devices
```

Không mount hoặc format một thành phần nội bộ chỉ vì nó xuất hiện thành một dòng. Cần giữ nguyên quan hệ của cấu trúc LVM mà nó phục vụ.

Nếu muốn xem dạng trình bày khác cho đúng LV đã xác minh:

```bash
sudo lvdisplay -m vg_data/lv_app
```

`-m` hiển thị thông tin ánh xạ phù hợp. Đây là cách đọc bổ sung, không cần chạy lặp mọi công cụ khi một báo cáo đã trả lời đủ câu hỏi. [Tài liệu lvdisplay](https://man7.org/linux/man-pages/man8/lvdisplay.8.html)

### 10.7. Liên hệ với hệ thống tệp và điểm gắn

Giả sử `/srv/app` là thư mục ứng dụng cần kiểm tra:

```bash
findmnt --target /srv/app -o SOURCE,TARGET,FSTYPE,OPTIONS
df -h -- /srv/app
```

`--target` tìm hệ thống tệp chứa một đường dẫn, kể cả khi đường đó không phải điểm gắn riêng. Nếu cần xác nhận chính `/srv/app` là một mountpoint:

```bash
findmnt --mountpoint /srv/app -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Đây là hai câu hỏi khác nhau. `findmnt` phản ánh cây mount của môi trường đang chạy lệnh theo nguồn thông tin được chọn. [Tài liệu findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html)

Nếu `/srv/app` không có mount riêng và đang là thư mục trên hệ thống tệp gốc, `df` có thể báo dung lượng của filesystem gốc. Không dùng kết quả đó để kết luận một LV giả định đã được mount.

### 10.8. Một phiếu liên hệ các lớp

| Lớp | Dữ kiện ghi nhận |
|---|---|
| Ứng dụng | Đường dữ liệu cần quan sát |
| Mount | Nguồn, đích, kiểu filesystem và tùy chọn |
| LV | VG/LV, UUID, kích thước và loại segment |
| VG | UUID, extent size, tổng và phần tự do |
| PV | UUID, thiết bị hiện tại, phần đã cấp và tự do |
| Lớp thiết bị | Ổ, phân vùng, RAID, mã hóa hoặc hạ tầng liên quan |
| Giới hạn | Quyền, namespace, thiết bị bị thiếu, cảnh báo |

Phiếu này hữu ích hơn một ảnh chụp duy nhất chỉ có tên LV. Nó giúp biết dung lượng và quan hệ nào đã được xác minh, phần nào còn chưa rõ.

## 11. Đọc báo cáo giả định mà không thay đổi máy

### 11.1. Tập dữ liệu để phân tích

Dùng lại mô hình `vg_lab` của phần extent. Báo cáo học tập được chuẩn hóa dưới dạng bảng, không mô phỏng nguyên văn mọi trường của một phiên bản công cụ.

**PV và dung lượng vùng extent:**

| PV | Thiết bị minh họa | VG | Tổng PE | PE tự do |
|---|---|---|---:|---:|
| PV-A | `/dev/vdb1` | `vg_lab` | 8.192 | 2.048 |
| PV-B | `/dev/vdc1` | `vg_lab` | 4.096 | 3.072 |

**VG:**

| VG | Số PV | Số LV dữ liệu trong mô hình | Extent size | Tổng PE | PE tự do |
|---|---:|---:|---:|---:|---:|
| `vg_lab` | 2 | 3 | 4 MiB | 12.288 | 5.120 |

**LV:**

| VG/LV | Kiểu | Kích thước | Hệ thống tệp giả định | Điểm gắn |
|---|---|---:|---|---|
| `vg_lab/lv_app` | linear, cấp phát đầy đủ | 16 GiB | ext4 | `/srv/app` |
| `vg_lab/lv_logs` | linear, cấp phát đầy đủ | 8 GiB | ext4 | `/srv/logs` |
| `vg_lab/lv_archive` | linear, cấp phát đầy đủ | 4 GiB | Chưa được cung cấp dữ kiện | Chưa được cung cấp dữ kiện |

Từ hàng archive, không được tự suy rằng LV rỗng, không dùng hoặc được phép format. Đề chỉ chưa cung cấp thông tin lớp trên.

### 11.2. Truy từ điểm gắn xuống nguồn

Câu hỏi: `/srv/logs` phụ thuộc gì ở thời điểm ban đầu?

Chuỗi cần dựng:

```text
/srv/logs
    ↑
filesystem ext4
    ↑
vg_lab/lv_logs, 8 GiB, linear
    ↑
VG vg_lab
    ↑
các PE 4.096–6.143 của PV-A theo bản đồ đề
    ↑
thiết bị /dev/vdb1 trong ví dụ
```

PV-B là thành viên cùng VG nhưng chưa cấp dữ liệu cho `lv_logs` ở phương án ban đầu. Điều này không khiến PV-B được phép tháo: nó đang phục vụ `lv_archive` và là thành viên VG cần quản lý.

Sau phương án mở rộng logs đã phân tích, chuỗi phụ thuộc của `lv_logs` thêm PV-B. Vì thế, bản đồ cần được cập nhật sau thay đổi, không giữ nguyên sơ đồ trước đó trong tài liệu vận hành.

### 11.3. Điều có thể và không thể suy ra

**Có thể suy ra trong mô hình:**

- VG có 48 GiB vùng extent quản lý được.
- Các LV dữ liệu đang được cấp 28 GiB.
- Còn 20 GiB extent tự do.
- LV logs ban đầu lấy dữ liệu từ PV-A.
- Tăng logs thêm 12 GiB đủ nguồn extent theo giả định linear và không có ràng buộc khác.

**Chưa thể suy ra:**

- Hai thiết bị minh họa là hai ổ vật lý độc lập.
- Có dự phòng phần cứng.
- Hệ thống tệp archive là loại gì.
- Ứng dụng có thể mở rộng không gián đoạn.
- Dữ liệu đã có bản sao lưu.
- Các thiết bị thật có đúng tên này trên máy người học.

Một bài phân tích tốt giữ nguyên ranh giới dữ kiện. Không lấp thông tin còn thiếu bằng mặc định quen thuộc của máy khác.

## 12. Ngoại lệ cần biết nhưng chưa triển khai

### 12.1. Thin provisioning có thêm lớp pool

Trong thin provisioning, thin LV lấy vùng lưu trữ từ thin pool theo quá trình sử dụng. Kích thước ảo của các thin LV có thể lớn hơn dung lượng vật lý pool đang có, nên phép cộng LV size không diễn giải như mô hình cấp phát đầy đủ.

Cần theo dõi cả phần dữ liệu và metadata của pool; VG còn trống không tự chứng minh pool đã được mở rộng hoặc đã có chính sách mở rộng đúng. [Tài liệu lvmthin](https://man7.org/linux/man-pages/man7/lvmthin.7.html)

Trong báo cáo, nếu thấy pool và các LV nội bộ, dừng áp dụng phép tính đơn giản của bài cho tới khi nhận diện đúng loại.

### 12.2. RAID hoặc mirrored LV cần nguồn cho dự phòng

Một LV có bản sao hoặc parity có thể cần nhiều tài nguyên vật lý hơn dung lượng logic được cung cấp. Vị trí trên PV và các miền lỗi còn quan trọng, không chỉ tổng số PE tự do.

Không lấy phép tính `LE = PE` của ví dụ linear để lập dự toán RAID. Cần mô hình của đúng RAID level và cấu trúc nội bộ.

### 12.3. Snapshot và cache thêm thành phần

Snapshot có thể giữ thay đổi hoặc chia sẻ theo cơ chế riêng. Cache có thể thêm lớp dữ liệu và metadata. Các thành phần đó có thể xuất hiện khi báo cáo sâu bằng `lvs -a`.

Số dòng LV tăng không nhất thiết là người quản trị đã tạo thêm từng volume dữ liệu độc lập. Cần đọc vai trò từng thành phần trước khi cộng dung lượng hoặc đề xuất xóa.

### 12.4. Thiết bị lớn hơn chưa chắc PV đã dùng hết

Một ổ ảo được hypervisor tăng kích thước chưa có nghĩa phân vùng, lớp mã hóa, PV, LV và filesystem đều đã tăng tương ứng.

Đây là lý do cần lần theo các lớp. Khi số liệu không khớp, tìm lớp đầu tiên vẫn giữ giới hạn cũ. Không chạy tạo lại PV để “nhận dung lượng mới”; đó là khác hoàn toàn với thao tác điều chỉnh kích thước đã có.

## 13. Thực hành quan sát, không tạo hoặc sửa LVM

### 13.1. Nhánh A — Máy đã có LVM và được phép xem

**Điều kiện:** Có quyền đọc thông tin lưu trữ trên đúng máy. Không có yêu cầu thay đổi cấu hình, không tự kích hoạt LV và không chỉnh cơ chế phát hiện thiết bị.

Thực hiện:

1. Ghi máy và môi trường đang quan sát.
2. Xem cây thiết bị bằng `lsblk` với cột đã chọn.
3. Xem báo cáo PV, VG và LV.
4. Chọn một LV được phép quan sát.
5. Xem loại segment và thiết bị liên quan.
6. Nếu LV có filesystem đang mount, đối chiếu nguồn và điểm gắn.
7. Ghi tổng VG, extent tự do, kích thước LV và dung lượng filesystem thành các mục riêng.
8. Ghi cảnh báo hoặc giới hạn quan sát.

Không cần đọc nội dung tệp ứng dụng. Mục tiêu là cấu trúc lưu trữ, không phải thu thập dữ liệu người dùng.

**Tiêu chí đạt:**

- Gọi đúng tên PV/VG/LV, không dùng lẫn với filesystem.
- Xác định được nguồn báo cáo của mỗi dữ kiện.
- Không cộng trùng các lớp trong cây thiết bị.
- Không biến VFree thành số trống bên trong filesystem.
- Không suy dự phòng từ số PV.
- Ghi rõ loại LV trước khi áp dụng công thức cấp phát.

Nếu có bất kỳ báo cáo thiếu PV, UUID trùng hoặc lỗi truy cập, giữ nguyên trạng thái và báo người phụ trách. Không dùng lệnh tạo/xóa để “sửa” trong bài quan sát.

### 13.2. Nhánh B — Máy không có LVM hoặc không đủ quyền xem

Dùng tập dữ liệu giả định `vg_lab` trong bài. Hoàn thành trên giấy hoặc ghi chú cá nhân:

- Vẽ hai PV, một VG và ba LV.
- Tính tổng vùng extent, đã cấp và còn tự do.
- Đánh dấu PE nào của mỗi PV thuộc từng LV.
- Vẽ lại phụ thuộc sau khi logs tăng thêm 12 GiB theo phương án cho trước.
- Tách những điều được chứng minh với thông tin chưa có.
- Nêu lệnh báo cáo nào sẽ lấy từng loại dữ kiện trên một máy thật.

Không cài LVM, gắn loop device hoặc khởi tạo đĩa chỉ để vượt qua điều kiện thiếu cấu hình. Đây là bài khái niệm, kết quả phân tích đúng đã đáp ứng mục tiêu.

### 13.3. Mẫu ghi kết quả

| Mục | Kết quả quan sát hoặc dữ kiện đề | Kết luận | Điều còn thiếu |
|---|---|---|---|
| Môi trường | Host/VM/container | Phạm vi đang xem | Có cần đối chiếu host không? |
| PV | Tên thiết bị, UUID, VG | Thành viên và dung lượng | Thiết bị vật lý nào? |
| VG | Extent size/count/free | Nguồn cấp phát còn lại | Có ràng buộc cấp phát khác không? |
| LV | Tên đầy đủ, UUID, kiểu, size | Thiết bị logic được cấp | Phụ thuộc nào chưa xem? |
| Filesystem | Loại và mount | Cách ứng dụng truy cập | Có quota hoặc giới hạn riêng không? |
| Dự phòng | Kiểu và bố trí đã xác minh | Phạm vi chịu lỗi biết được | Miền lỗi phần cứng? |

Một ô “chưa xác định” có giá trị nếu thể hiện đúng giới hạn. Không cần điền một câu đoán để làm bảng trông hoàn chỉnh.

### 13.4. Nhận diện lệnh trước khi thực hành tạo ở bài khác

| Nhóm | Ví dụ tên công cụ | Vai trò cần nhớ |
|---|---|---|
| Báo cáo | `pvs`, `vgs`, `lvs` | Quan sát các lớp LVM |
| Hiển thị chi tiết | `pvdisplay`, `vgdisplay`, `lvdisplay` | Đọc thuộc tính hoặc ánh xạ theo lựa chọn |
| Khởi tạo | `pvcreate`, `vgcreate`, `lvcreate` | Tạo cấu trúc, có thể ghi metadata và ảnh hưởng dữ liệu |
| Thay đổi kích thước/thành viên | `pvresize`, `vgextend`, `lvextend` | Thay đổi ở các lớp khác nhau |
| Loại bỏ/thu nhỏ | `lvremove`, `vgremove`, `pvremove`, `lvreduce` | Có thể làm mất khả năng truy cập hoặc mất dữ liệu |
| Cấu hình/activation | Các thao tác change tương ứng | Thay trạng thái hoặc cách cung cấp thiết bị |

Bảng này để nhận diện ý nghĩa, không phải danh sách lệnh cần chạy. Không thêm force hoặc tự trả lời yes khi chưa hiểu cảnh báo.

Tùy chọn test cũng không thay thế một thiết kế lab và kế hoạch dữ liệu. Một phép kiểm tra cú pháp không chứng minh lựa chọn thiết bị đúng hoặc dữ liệu được bảo toàn.

## 14. Tình huống tự phân tích

Các tình huống độc lập trừ khi nêu dùng mô hình `vg_lab`. Hãy nêu quyết định và bằng chứng cần thêm trước khi đọc phần tự đối chiếu.

### Tình huống 1 — Phân vùng có nhãn LVM

Một thiết bị được hiển thị là phân vùng dành cho LVM. Người học cho rằng nó chắc chắn là PV hợp lệ, đã có VG và có thể tìm LV ngay.

**Cần trả lời:** Đang gộp những lớp nào? Cần báo cáo nào để xác minh?

### Tình huống 2 — VFree bằng 0, df còn trống

VG có `VFree=0`. Filesystem trên một LV trong VG còn 60 GiB trống. Người quản trị nói LVM bị lỗi vì hai lệnh không thống nhất.

**Cần trả lời:** Hai con số có nhất thiết mâu thuẫn không? Mỗi số mô tả lớp nào?

### Tình huống 3 — Filesystem đầy, VG còn trống

Filesystem `/srv/logs` trên LV 8 GiB gần đầy. VG có 20 GiB extent tự do trong mô hình linear của bài.

**Cần trả lời:** Cần xem xét những lớp nào trước khi mở rộng? Có phải xóa LV khác ngay không?

### Tình huống 4 — Đếm hai PV là hai ổ

Một VG có hai PV. Cả hai là phân vùng trên cùng một ổ vật lý. Người học cho rằng đã có khả năng chịu lỗi một ổ.

**Cần trả lời:** Vì sao kết luận sai? Thông tin nào cần có để đánh giá chịu lỗi?

### Tình huống 5 — Tạo LV rồi thử mount

Một LV mới được tạo nhưng chưa có mục đích sử dụng lớp trên. Người dùng thử mount, bị lỗi và định tạo lại PV bên dưới.

**Cần trả lời:** Vì sao bước tạo lại PV sai phạm vi? Cần xác định gì trước?

### Tình huống 6 — Logs trải trên hai PV

Sau phương án tăng logs trong ví dụ, một người muốn rút PV-B vì phần lớn dữ liệu logs trước đây ở PV-A.

**Cần trả lời:** Điều gì đã thay đổi trong phụ thuộc? “Phần lớn dữ liệu” có đủ để tháo PV không?

### Tình huống 7 — Có bản vgcfgbackup

Quản trị viên có tệp backup metadata VG và cho rằng không cần sao lưu dữ liệu trong LV.

**Cần trả lời:** Bản backup đó bảo vệ điều gì? Nó còn thiếu gì để phục hồi ứng dụng sau mất thiết bị?

### Tình huống 8 — Nhiều thin LV lớn hơn pool

Một báo cáo có thin pool và nhiều thin LV với tổng kích thước ảo lớn hơn dung lượng vật lý của pool. Người học dùng công thức của LV linear và kết luận metadata chắc chắn sai.

**Cần trả lời:** Vì sao mô hình tính cần đổi? Cần theo dõi tài nguyên nào?

### Tình huống 9 — Ổ ảo đã tăng kích thước

Hypervisor báo ổ được tăng từ 100 lên 150 GiB, nhưng filesystem bên trong máy khách vẫn có kích thước cũ.

**Cần trả lời:** Có thể có những lớp nào chưa thay đổi? Vì sao không dùng pvcreate để “nhận lại ổ”?

### Tình huống 10 — Free ở VG khác

`vg_app` hết extent tự do. `vg_store` còn 100 GiB tự do. Người quản trị định tăng LV trong `vg_app` ngay vì “trên máy còn chỗ”.

**Cần trả lời:** Còn thiếu quan hệ cấp phát nào? Cần xác định phạm vi thay đổi ra sao?

### Tình huống 11 — Không có mountpoint

`lvs` liệt kê một LV nhưng `lsblk` không hiện điểm gắn. Một người cho rằng LV đó không có dữ liệu và có thể xóa.

**Cần trả lời:** Vì sao thiếu điểm gắn chưa đủ? Những mục đích hoặc trạng thái nào cần được kiểm tra?

### Tình huống 12 — Tính extent sau mở rộng

Dùng mô hình `vg_lab`: ban đầu có `5.120 PE` tự do, extent `4 MiB`. Tăng `lv_logs` thêm `12 GiB`, không có thay đổi khác.

**Cần trả lời:** Cần bao nhiêu extent mới? VG còn bao nhiêu? Kích thước LV logs mới là gì?

## 15. Tự đối chiếu các tình huống

### Tình huống 1

Kiểu phân vùng, metadata PV, thành viên VG và LV là các lớp khác nhau. Một dấu hiệu ở bảng phân vùng không tự khởi tạo tất cả lớp sau.

Xem `pvs` để xác nhận PV và thành viên VG, `vgs` cho nhóm, `lvs` cho volume. Đọc cảnh báo và phạm vi nhận diện; không tạo mới chỉ vì thiếu một dòng.

### Tình huống 2

Không nhất thiết mâu thuẫn. `VFree=0` nghĩa extent của VG đã được cấp hết cho cấu trúc LVM theo báo cáo, còn `df` nói phần trống bên trong filesystem.

Với LV cấp phát đầy đủ, phần trống trong filesystem vẫn nằm trong dung lượng đã cấp cho LV. Nó không tự trở về nguồn extent của VG.

### Tình huống 3

Xác nhận đúng mount, filesystem, LV, kiểu segment, kích thước và VG có nguồn extent phù hợp. Sau đó lập kế hoạch mở rộng LV và filesystem theo hỗ trợ, cùng yêu cầu ứng dụng.

Trong mô hình bài, không cần xóa LV khác chỉ để có extent nếu 20 GiB tự do đã đáp ứng nhu cầu. Nhưng “đủ extent” chưa là phép bảo đảm mọi bước thực hiện đều được phép hoặc không gián đoạn.

### Tình huống 4

Hai PV vẫn chung điểm lỗi là một ổ. Chúng là hai đối tượng quản lý LVM, không phải hai nguồn độc lập về phần cứng.

Đánh giá chịu lỗi cần kiểu LV/RAID, cách đặt bản sao/parity và các miền lỗi của thiết bị thật. VG có nhiều PV không tự tạo dự phòng.

### Tình huống 5

LV là thiết bị khối, chưa chắc chứa filesystem phù hợp để mount. Lỗi mount không chứng minh PV hỏng.

Tạo lại PV có thể phá metadata và dữ liệu của nhiều LV. Cần xác định LV mới có thật sự trống, mục đích sử dụng được cấp quyền là gì và lớp trên cần được chuẩn bị ra sao.

### Tình huống 6

Phương án tăng đã cấp một phần LE mới của logs lên PV-B. Đọc đầy đủ thiết bị LV phụ thuộc các vùng mới đó, không chỉ dữ liệu ban đầu.

Không rút hoặc xóa PV khi còn cấp phát cần thiết. Cần quy trình di chuyển hoặc thay cấu trúc có kiểm soát nếu có nhu cầu loại thiết bị; bài này không thực hiện thao tác ấy.

### Tình huống 7

Backup metadata giữ thông tin cấu trúc VG/LVM, không giữ toàn bộ nội dung dữ liệu của LV.

Để phục hồi ứng dụng sau mất thiết bị, cần bản sao dữ liệu và thông tin cấu hình ứng dụng phù hợp, cùng quy trình kiểm tra khôi phục. Có metadata không làm các byte dữ liệu đã mất xuất hiện lại.

### Tình huống 8

Thin LV có kích thước ảo và được cấp phát theo thin pool, không theo công thức cộng mọi LV linear cấp phát đầy đủ.

Cần xem loại LV, dung lượng pool, mức dùng data/metadata, dung lượng VG cho phương án tăng và cơ chế giám sát. Tổng kích thước ảo lớn chưa tự chứng minh lỗi, nhưng vẫn có rủi ro cạn pool nếu quản lý không đúng.

### Tình huống 9

Có thể ổ nền đã tăng nhưng phân vùng, lớp mã hóa/RAID nếu có, PV, LV hoặc filesystem chưa tăng tương ứng. Phải lần theo cấu trúc thật để tìm lớp đang giữ giới hạn cũ.

`pvcreate` là khởi tạo, không phải bước nhận thêm kích thước cho PV đang chứa dữ liệu. Không dùng nó để thử sửa một thay đổi dung lượng chưa hoàn tất.

### Tình huống 10

Extent tự do nằm trong VG khác không tự trở thành nguồn của `vg_app`. Cần thiết kế cách bổ sung hoặc tổ chức lại tài nguyên theo cấu trúc thật.

Việc này có thể ảnh hưởng PV và LV ở cả hai nhóm. Không xóa thành viên khỏi nhóm khác nếu còn dữ liệu, không dùng một tổng free toàn máy để bỏ qua ranh giới VG.

### Tình huống 11

LV có thể chứa filesystem chưa mount, swap, dữ liệu ứng dụng dùng trực tiếp hoặc nội dung cần giữ trong trạng thái không hoạt động. Cũng có thể chưa thấy đầy đủ do môi trường hoặc activation.

Cần xác minh chủ quản, mục đích, chữ ký và quan hệ sử dụng bằng quan sát được phép. Thiếu mountpoint không cấp quyền xóa.

### Tình huống 12

Phần tăng cần:

```text
12 × 1.024 / 4 = 3.072 extent
```

VG còn:

```text
5.120 − 3.072 = 2.048 extent = 8 GiB
```

LV logs mới:

```text
8 + 12 = 20 GiB
```

Các kết quả chỉ mô tả mô hình linear đã cho. Kích thước filesystem sau đó vẫn phải được quan sát hoặc cập nhật theo quy trình phù hợp, không suy từ phép tính LV.

## 16. Những thông tin cần có trước một thay đổi LVM

| Câu hỏi | Dữ kiện cần chuẩn bị |
|---|---|
| Đang sửa đối tượng nào? | Đường thiết bị, UUID, tên đầy đủ VG/LV và lớp liên quan |
| Dữ liệu nằm ở đâu? | Segment, PV, thiết bị vật lý hoặc lớp nền |
| Thiếu dung lượng ở lớp nào? | Raw device, phân vùng, PV, VG, LV, filesystem hay pool |
| Công thức nào áp dụng? | Linear, RAID, thin hoặc cấu trúc đặc biệt đã nhận diện |
| Có thể ảnh hưởng gì? | Các LV chung PV/VG, ứng dụng, boot và cơ chế mã hóa |
| Bảo toàn thế nào? | Sao lưu dữ liệu, metadata phù hợp và kiểm tra khôi phục |
| Kết quả cần đạt là gì? | Kích thước, trạng thái và phạm vi ứng dụng nhìn thấy |
| Kiểm tra sau thay đổi ra sao? | Báo cáo LVM, mount/filesystem và kiểm tra ứng dụng |
| Nếu một bước thất bại? | Trạng thái từng lớp, phương án dừng/khôi phục đã đánh giá |

Một thay đổi lưu trữ thường có nhiều lớp và có thể hoàn tất từng phần. Khi một bước thất bại, ghi lại lớp nào đã đổi và lớp nào chưa; không chạy lại toàn chuỗi với force theo thói quen.

Hiểu PV, VG và LV giúp người quản trị nói chính xác điều đang quan sát: **PV là nguồn được LVM quản lý, VG là phạm vi tập hợp và cấp phát, LV là thiết bị logic được cung cấp cho lớp sử dụng**. Filesystem và ứng dụng nằm ở các lớp khác, nên dung lượng, quyền truy cập và khả năng chịu lỗi phải được xác minh ở đúng nơi.
