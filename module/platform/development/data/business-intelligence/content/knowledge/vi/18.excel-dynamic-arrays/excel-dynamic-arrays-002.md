# Dùng FILTER để lập danh sách đơn lỗi và xử lý trường hợp không có kết quả

Một nhóm vận hành nhận bảng đơn hàng cập nhật mỗi ngày. Người quản lý cần một danh sách chỉ gồm **các đơn có lỗi cần xử lý**, chẳng hạn đã hoàn tất nhưng tiền thu không khớp tiền hàng, thiếu mã khách hàng bắt buộc hoặc số tiền hàng không hợp lệ. Nếu mỗi ngày đều sao chép bảng, bật bộ lọc thủ công rồi dán các dòng lỗi sang trang khác, danh sách có nguy cơ **bị bỏ sót đơn mới** hoặc giữ lại những lỗi đã được giải quyết.

Trong **Excel hiện đại có hỗ trợ mảng động (dynamic arrays)**, hàm **FILTER** cho phép tạo một danh sách kết quả **tự thay đổi theo dữ liệu và điều kiện**. Tuy nhiên, người làm **Business Intelligence (BI)** phải xử lý cẩn thận khi **không có dòng nào khớp**, khi vùng kết quả bị chặn, khi dữ liệu đầu vào chưa hợp lệ và khi danh sách này được dùng để xây báo cáo trên Excel, Power BI, Tableau hoặc Looker.

> **Nguyên tắc:** **FILTER chỉ lấy những dòng đã được đánh dấu đúng theo quy tắc**; nó không tự xác nhận quy tắc phát hiện lỗi. Một kết quả “Không có đơn lỗi” chỉ đáng tin khi bảng nguồn đã được kiểm tra và làm mới đầy đủ trong phạm vi được chọn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Hiểu **mảng động**, vùng **spill** và cú pháp **FILTER(array, include, [if_empty])**.
2. Tạo danh sách đơn lỗi bằng **FILTER** từ một **Excel Table**, không cần sao chép thủ công mỗi lần nguồn thay đổi.
3. Kết hợp nhiều điều kiện bằng phép **AND**, **OR**, lọc kênh và khoảng ngày.
4. Dùng tham số **if_empty** để trình bày trường hợp không có kết quả, đồng thời phân biệt với **#SPILL!**, **#CALC!**, lỗi kích thước mảng và lỗi nguồn.
5. Tạo chỉ số kiểm soát số đơn lỗi, số tiền liên quan và đối soát với bảng nguồn.
6. Kiểm thử danh sách sau khi thêm đơn, giải quyết lỗi, đổi bộ lọc hoặc làm mới dữ liệu.

## 2. FILTER giải quyết bài toán nào?

Một bảng đơn hàng có thể chứa cả giao dịch **hợp lệ**, **chưa hoàn tất**, **đang chờ xử lý** và **cần kiểm tra**. Nhu cầu thường gặp không phải xem toàn bộ bảng mà là lấy **những dòng thỏa một điều kiện cụ thể**, chẳng hạn **KetQuaSoat = LOI**.

Ba cách làm cần phân biệt:

| Cách thực hiện | Kết quả | Hạn chế / lưu ý |
|---|---|---|
| **AutoFilter** trên Excel Table | Ẩn các hàng không phù hợp ngay trong bảng nguồn. | Thuận tiện để xem tại chỗ nhưng không tự tạo một vùng kết quả riêng cho người xử lý. |
| **Sao chép các hàng sau khi lọc** | Tạo bản sao tĩnh ở sheet khác. | Có thể lỗi thời khi nguồn thêm đơn hoặc trạng thái thay đổi. |
| **Hàm FILTER** | Trả về một **mảng các dòng phù hợp** ở nơi đặt công thức, cập nhật khi phụ thuộc thay đổi. | Cần vùng trống để spill, phiên bản Excel phù hợp và quy tắc xử lý trường hợp rỗng. |

**FILTER không thay thế quy trình phát hiện đơn lỗi.** Cần có quy tắc xác định một đơn bị lỗi như thế nào trước khi quyết định cột nào được lọc.

### 2.1. Khái niệm mảng động và vùng spill

Giả sử công thức FILTER được đặt tại **sheet TheoDoi, ô A5**. Nếu có **3 đơn lỗi** và mỗi dòng kết quả gồm **9 cột**, Excel có thể trả một vùng **3 hàng × 9 cột**, bắt đầu từ A5 và lan sang các ô lân cận. Vùng này gọi là **spill range**.

- **A5** là ô chứa **công thức gốc (anchor)**.
- Những ô còn lại trong vùng kết quả do Excel quản lý; **không gõ đè** trực tiếp vào từng ô đã spill.
- Khi thêm một đơn lỗi đủ điều kiện, kết quả có thể **mở rộng**; khi sửa xong lỗi, kết quả có thể **thu hẹp**.
- Cú pháp **A5#** tham chiếu tới toàn bộ vùng đang spill bắt đầu tại A5, khi công thức tại đó tạo được một vùng kết quả hợp lệ.
- Kết quả spill cần đặt **bên ngoài Excel Table**; bản thân Table là nguồn có thể mở rộng, nhưng công thức mảng động không spill bên trong phần dữ liệu của Table.

Vì vùng kết quả thay đổi kích thước, nên bố trí một **khu vực hoặc sheet riêng**, tránh đặt biểu đồ, tiêu đề, ghi chú hoặc công thức khác sát cạnh nơi kết quả có thể lan tới.

## 3. Chuẩn bị bảng ví dụ: mười đơn và ba ngoại lệ

Giả sử doanh nghiệp A có một Excel Table tên **tblDonHang**, mỗi dòng đại diện cho **một đơn hàng**, định danh bằng **MaDon**; một mã đơn xuất hiện đúng một lần trong phạm vi ví dụ. Tất cả giá trị tiền là **VND**, ngày đặt là ngày theo giờ Việt Nam và toàn bộ dữ liệu mẫu thuộc tháng **11/2026**.

| MaDon | NgayDat | Kenh | TrangThai | MaKhach | TienHangVND | TienThuVND |
|---|---|---|---|---|---:|---:|
| DH001 | 02/11/2026 | WEB | COMPLETED | C01 | 300.000 | 300.000 |
| DH002 | 03/11/2026 | POS | COMPLETED | C02 | 250.000 | 240.000 |
| DH003 | 04/11/2026 | WEB | CANCELLED | C03 | 180.000 | 0 |
| DH004 | 05/11/2026 | APP | COMPLETED | C04 | 500.000 | 500.000 |
| DH005 | 06/11/2026 | WEB | COMPLETED | C05 | 0 | 0 |
| DH006 | 07/11/2026 | POS | COMPLETED | *(trống)* | 120.000 | 120.000 |
| DH007 | 08/11/2026 | APP | PENDING | C07 | 150.000 | 0 |
| DH008 | 10/11/2026 | WEB | COMPLETED | C08 | 350.000 | 350.000 |
| DH009 | 12/11/2026 | POS | COMPLETED | C09 | 200.000 | 200.000 |
| DH010 | 15/11/2026 | WEB | COMPLETED | C10 | 100.000 | 100.000 |

Đây là **dữ liệu giả định**, không phải dữ liệu của một tổ chức thực. Từng đơn có thể có nhiều sản phẩm trong thực tế, nhưng bảng này đã được tổng hợp đúng **một dòng/đơn**; không sử dụng số dòng của bảng mặt hàng để thay cho số đơn nếu độ hạt khác.

### 3.1. Quy tắc kiểm tra dùng trong bài

Để tập trung vào FILTER, giả định dữ liệu đã được xác nhận về **kiểu số, kiểu ngày, trạng thái và tính duy nhất của MaDon**. Nhóm nghiệp vụ đưa ra **ba quy tắc minh họa**:

1. **THIEU_KHACH:** MaKhach bắt buộc cho **mọi đơn** trong ví dụ; nếu trống thì lỗi. Doanh nghiệp cho phép khách vãng lai trong thực tế có thể cần mã khách lẻ hợp lệ hoặc quy tắc khác.
2. **TIEN_KHONG_HOP_LE:** đơn ở trạng thái **COMPLETED** phải có **TienHangVND lớn hơn 0**.
3. **LECH_TIEN:** đơn **COMPLETED** phải có **TienThuVND bằng TienHangVND**; quy ước giả định này không áp dụng máy móc khi doanh nghiệp cho phép thanh toán từng phần, thuế/phí riêng, hoàn tiền hoặc công nợ.

Các trạng thái **CANCELLED** và **PENDING** trong bộ dữ liệu này được coi là **không vi phạm ba quy tắc trên**. Điều đó không có nghĩa mọi đơn hủy/đang chờ đều hợp lệ về mọi nghiệp vụ; hệ thống thực tế phải có bộ quy tắc riêng.

### 3.2. Thêm cột LyDoLoi và KetQuaSoat

Sau khi chọn bảng và tạo **Excel Table** bằng **Ctrl+T / Insert → Table**, đặt tên Table là **tblDonHang**. Thêm hai cột ở phía phải theo **đúng thứ tự**:

1. **LyDoLoi** – chứa mã lý do, hoặc chuỗi rỗng nếu không vi phạm ba quy tắc.
2. **KetQuaSoat** – là **LOI** nếu có lý do, ngược lại là **OK**.

Trong cột **LyDoLoi**, nhập công thức calculated column:

~~~excel
=IF(
    [@MaKhach]="",
    "THIEU_KHACH",
    IF(
        AND([@TrangThai]="COMPLETED",[@TienHangVND]<=0),
        "TIEN_KHONG_HOP_LE",
        IF(
            AND(
                [@TrangThai]="COMPLETED",
                [@TienThuVND]<>[@TienHangVND]
            ),
            "LECH_TIEN",
            ""
        )
    )
)
~~~

Trong cột **KetQuaSoat**, nhập:

~~~excel
=IF([@LyDoLoi]="","OK","LOI")
~~~

**Lưu ý công thức:** Tên cột và giá trị trạng thái phải trùng với dữ liệu Excel; các ví dụ dùng **dấu phẩy** làm dấu ngăn cách đối số. Nếu Excel theo thiết lập vùng của bạn dùng **dấu chấm phẩy**, thay dấu ngăn cách phù hợp. Công thức LyDoLoi **ưu tiên một lý do trên một đơn** theo thứ tự kiểm tra; nếu một đơn có nhiều lỗi đồng thời, cần thêm các cờ độc lập hoặc quy tắc lưu nhiều mã lỗi để không mất thông tin.

### 3.3. Kết quả kiểm tra đúng của dữ liệu mẫu

| MaDon | LyDoLoi | KetQuaSoat | TienHangVND |
|---|---|---|---:|
| DH001 | *(trống)* | OK | 300.000 |
| **DH002** | **LECH_TIEN** | **LOI** | **250.000** |
| DH003 | *(trống)* | OK | 180.000 |
| DH004 | *(trống)* | OK | 500.000 |
| **DH005** | **TIEN_KHONG_HOP_LE** | **LOI** | **0** |
| **DH006** | **THIEU_KHACH** | **LOI** | **120.000** |
| DH007 | *(trống)* | OK | 150.000 |
| DH008 | *(trống)* | OK | 350.000 |
| DH009 | *(trống)* | OK | 200.000 |
| DH010 | *(trống)* | OK | 100.000 |

Có **10 đơn**, gồm **3 đơn được gắn LOI** (DH002, DH005, DH006) và **7 đơn OK** theo bộ quy tắc đã nêu.

Tổng **TienHangVND của tất cả các dòng** trong mẫu là **2.150.000 VND**; tổng trường này ở **ba đơn lỗi** là **250.000 + 0 + 120.000 = 370.000 VND**. Đây là **số tiền hàng trên các đơn cần kiểm tra**, **không phải doanh thu bị mất**: bảng còn có đơn CANCELLED/PENDING, và số tiền hàng không đồng nghĩa doanh thu được ghi nhận.

## 4. Cú pháp FILTER và ý nghĩa của từng đối số

Hàm FILTER có cú pháp:

~~~excel
=FILTER(array,include,[if_empty])
~~~

| Đối số | Bắt buộc? | Vai trò |
|---|---|---|
| **array** | Có | Vùng dữ liệu hoặc mảng muốn trả về. |
| **include** | Có | Mảng điều kiện TRUE/FALSE hoặc giá trị có thể diễn giải thành TRUE/FALSE; kích thước phải phù hợp với chiều lọc của array. |
| **if_empty** | Không | Giá trị hiển thị khi không có phần tử nào đáp ứng điều kiện. |

**Đối với bảng dữ liệu theo hàng**, điều kiện include thường có **một giá trị cho mỗi dòng** của array. FILTER không tự quyết định thế nào là “lỗi” hoặc tự sửa dữ liệu; nó chỉ lấy các dòng có include là TRUE.

### 4.1. Công thức FILTER đầu tiên

Đặt công thức dưới đây tại **ô A5 của một sheet TheoDoi riêng**, bên ngoài Table nguồn:

~~~excel
=FILTER(
    tblDonHang,
    tblDonHang[KetQuaSoat]="LOI",
    "Không có đơn lỗi"
)
~~~

**Kết quả mong đợi:** ba dòng **DH002, DH005, DH006** xuất hiện, giữ **thứ tự nguồn** (trừ khi có bước sắp xếp riêng). Vì tham số array là **tblDonHang**, Excel trả **tất cả các cột dữ liệu của Table**, gồm cả LyDoLoi và KetQuaSoat.

**FILTER không tự sinh hàng tiêu đề.** Nên đặt các tiêu đề phù hợp ở phía trên vùng kết quả hoặc tạo cơ chế xuất tiêu đề riêng. Tham chiếu tên Table trong tham số array thông thường lấy **vùng dữ liệu**, không lấy hàng tiêu đề và hàng tổng.

### 4.2. Tại sao dùng Excel Table thay cho vùng cố định?

So sánh:

~~~excel
=FILTER(A2:I11,I2:I11="LOI","Không có đơn lỗi")

=FILTER(tblDonHang,tblDonHang[KetQuaSoat]="LOI","Không có đơn lỗi")
~~~

Vùng **A2:I11** chỉ là minh họa cho một bố cục cụ thể; khi nhập thêm dòng mới ngoài vùng, công thức có thể bỏ sót. Tham chiếu **tblDonHang** dùng tên Table và tên cột, nên dễ duy trì hơn khi Table mở rộng.

**Điều kiện bắt buộc:** dòng mới thực sự phải **nằm trong Table** và các cột calculated column phải được điền đúng. FILTER không nhận diện được dòng nằm ngoài nguồn chỉ vì nó ở sát bên dưới bảng.

## 5. Chỉ trả về những cột người xử lý cần xem

Một danh sách theo dõi không nhất thiết cần toàn bộ cột của đơn. Người xử lý có thể chỉ cần **MaDon**, **Kenh**, **LyDoLoi**, sau đó mở chi tiết theo quyền.

Với Excel có hỗ trợ hàm **CHOOSECOLS**, dùng:

~~~excel
=FILTER(
    CHOOSECOLS(tblDonHang,1,3,8),
    tblDonHang[KetQuaSoat]="LOI",
    "Không có đơn lỗi"
)
~~~

Theo thứ tự cột ở mục 3, các vị trí là:

- Cột **1**: MaDon.
- Cột **3**: Kenh.
- Cột **8**: LyDoLoi.

Kết quả:

| MaDon | Kenh | LyDoLoi |
|---|---|---|
| DH002 | POS | LECH_TIEN |
| DH005 | WEB | TIEN_KHONG_HOP_LE |
| DH006 | POS | THIEU_KHACH |

**CHOOSECOLS là hàm bổ sung, không có trên mọi phiên bản Excel có FILTER.** Công thức dùng **FILTER(tblDonHang,...)** ở mục 4 là ví dụ nền tảng; nếu không có CHOOSECOLS, có thể bố trí các cột nguồn liền nhau rồi dùng tham chiếu cột theo khoảng, hoặc tổ chức nguồn/Power Query để trả đúng các cột cần dùng.

### 5.1. Cách lấy các cột liền nhau

Khi các cột cần xem liên tiếp, Excel Table có cú pháp chọn từ cột đầu đến cột cuối:

~~~excel
=FILTER(
    tblDonHang[[MaDon]:[LyDoLoi]],
    tblDonHang[KetQuaSoat]="LOI",
    "Không có đơn lỗi"
)
~~~

Ví dụ này trả **các cột từ MaDon đến LyDoLoi**, không gồm KetQuaSoat; phạm vi include vẫn tính trên **mọi dòng** của Table. Nếu thay đổi thứ tự cột, phải xác nhận lại danh sách cột đang trả; không coi phép chọn theo khoảng tương đương với chọn đúng ba cột ở ví dụ CHOOSECOLS.

## 6. Kết hợp nhiều điều kiện: AND, OR và khoảng ngày

FILTER nhận một mảng điều kiện. Trong công thức mảng Excel, các biểu thức so sánh có thể kết hợp bằng phép nhân **(*)** cho **AND** hoặc phép cộng **(+)** cho **OR**, với dấu ngoặc rõ ràng.

### 6.1. AND: đơn lỗi và thuộc kênh POS

~~~excel
=FILTER(
    tblDonHang,
    (tblDonHang[KetQuaSoat]="LOI")*
    (tblDonHang[Kenh]="POS"),
    "Không có đơn lỗi POS"
)
~~~

Chỉ hai dòng **DH002** và **DH006** được trả về; **DH005** bị loại vì thuộc WEB.

Giải thích từng dòng:

| Đơn | Là LOI? | Kenh = POS? | Kết quả AND |
|---|---|---|---|
| DH002 | TRUE | TRUE | TRUE – lấy. |
| DH005 | TRUE | FALSE | FALSE – không lấy. |
| DH006 | TRUE | TRUE | TRUE – lấy. |

### 6.2. OR: hai loại lỗi cần kiểm tra

Muốn lấy đơn có lý do **LECH_TIEN** **hoặc** **THIEU_KHACH**:

~~~excel
=FILTER(
    tblDonHang,
    (
        (tblDonHang[LyDoLoi]="LECH_TIEN")+
        (tblDonHang[LyDoLoi]="THIEU_KHACH")
    )>0,
    "Không có đơn thuộc hai loại lỗi"
)
~~~

Kết quả: **DH002** và **DH006**. Trong ví dụ các lý do loại trừ nhau nên tổng hai điều kiện có thể là 0 hoặc 1; dùng **>0** để diễn đạt rõ điều kiện OR và phòng trường hợp nhiều tiêu chí cùng đúng.

**Không nhầm dấu cộng này với cộng tiền.** Đây là cách ghép các mảng điều kiện TRUE/FALSE; giá trị được trả vẫn là các **dòng nguồn**, không phải tổng của hai tập.

### 6.3. AND theo khoảng ngày

Nếu **NgayDat là kiểu ngày Excel hợp lệ**, lấy đơn lỗi thuộc tháng 11/2026:

~~~excel
=FILTER(
    tblDonHang,
    (tblDonHang[KetQuaSoat]="LOI")*
    (tblDonHang[NgayDat]>=DATE(2026,11,1))*
    (tblDonHang[NgayDat]<DATE(2026,12,1)),
    "Không có đơn lỗi trong tháng 11"
)
~~~

Kết quả vẫn là **DH002, DH005, DH006** vì mọi đơn ví dụ đều nằm trong tháng 11. Sử dụng khoảng **[đầu tháng, đầu tháng tiếp theo)** giúp công thức vẫn hợp lý nếu cột có giá trị **ngày giờ**: các thời điểm trong ngày 30/11 đều được tính, còn 01/12 không được tính.

**Lưu ý:** Nếu NgayDat là chuỗi như **"03/11/2026"** thay vì số serial ngày của Excel, phép so sánh ngày có thể sai. Phải xác nhận/chuẩn hóa kiểu ở lớp nguồn thay vì chỉ đổi định dạng hiển thị.

### 6.4. Bộ lọc thay đổi theo lựa chọn của người dùng

Trên sheet TheoDoi, có thể bố trí:

| Ô tham số | Ý nghĩa | Giá trị minh họa |
|---|---|---|
| **B2** | Kênh cần xem | POS |
| **B3** | Từ ngày | 01/11/2026 (ngày Excel) |
| **B4** | Đến ngày, tính cả ngày | 30/11/2026 (ngày Excel) |

Công thức danh sách từ ô **A7** trở xuống:

~~~excel
=FILTER(
    tblDonHang,
    (tblDonHang[KetQuaSoat]="LOI")*
    (tblDonHang[Kenh]=$B$2)*
    (tblDonHang[NgayDat]>=$B$3)*
    (tblDonHang[NgayDat]<$B$4+1),
    "Không có đơn lỗi theo lựa chọn"
)
~~~

Với kênh **POS** và khoảng ngày minh họa, nhận được **2 dòng**: DH002 và DH006. Hai ô B3/B4 phải thực sự chứa **giá trị ngày**, và B3 không được sau B4. Dấu **$** cố định địa chỉ ô tham số khi công thức được sao chép; các cột Table vẫn tham chiếu động theo tên.

Trong ứng dụng thực, nên dùng **Data Validation** cho kênh/ngày và hiển thị các tham số đang chọn ngay trên danh sách. Nếu muốn hỗ trợ lựa chọn **TAT_CA**, cần bổ sung logic tùy chọn có chủ đích; không để giá trị trống tự động mang nghĩa “tất cả” khi chưa thống nhất.

## 7. Khi không có dòng nào phù hợp: xử lý đúng if_empty

Đây là nội dung rất quan trọng của bài: một trường hợp **không có kết quả** có thể **hợp lệ**, và cần được trình bày rõ thay vì khiến người sử dụng tưởng file bị hỏng.

Trong bộ dữ liệu ví dụ, APP có hai đơn **DH004** và **DH007**, nhưng **không có đơn nào được gắn LOI**. Nếu lọc lỗi của APP:

~~~excel
=FILTER(
    tblDonHang,
    (tblDonHang[KetQuaSoat]="LOI")*
    (tblDonHang[Kenh]="APP"),
    "Không có đơn lỗi APP"
)
~~~

Excel hiển thị thông báo **“Không có đơn lỗi APP”** tại ô kết quả thay vì danh sách nhiều dòng.

### 7.1. Không truyền if_empty thì sao?

Nếu dùng:

~~~excel
=FILTER(
    tblDonHang,
    (tblDonHang[KetQuaSoat]="LOI")*
    (tblDonHang[Kenh]="APP")
)
~~~

Ở các phiên bản FILTER thông dụng, khi **không có hàng nào được lấy**, kết quả có thể là **#CALC!** vì Excel chưa hỗ trợ trả trực tiếp một mảng rỗng theo cách thông thường. Đối số **[if_empty]** được thiết kế chính để xử lý trường hợp này.

**#CALC! không phải thông điệp nghiệp vụ “không có đơn lỗi”**. Với một báo cáo, nên cung cấp **if_empty** rõ nghĩa cho người dùng, đồng thời vẫn kiểm tra nguồn và công thức nếu có lỗi ngoài dự kiến.

### 7.2. if_empty có thể là chuỗi rỗng hoặc số 0 không?

Có thể dùng chuỗi rỗng để để ô trông trống:

~~~excel
=FILTER(tblDonHang,tblDonHang[KetQuaSoat]="LOI","")
~~~

Nhưng với người xử lý, **màn hình trống dễ bị hiểu là chưa tải dữ liệu hoặc công thức không chạy**. Văn bản **“Không có đơn lỗi trong phạm vi đã chọn”** thường hữu ích hơn.

**Không mặc định dùng 0** làm if_empty cho danh sách: giá trị 0 có thể bị hiểu nhầm là **mã đơn**, **số tiền**, hoặc một dòng dữ liệu thật. Một thông báo văn bản kết hợp KPI đếm riêng sẽ rõ ràng hơn.

### 7.3. Kết quả rỗng không có cùng cấu trúc với danh sách

Khi có ba đơn lỗi, FILTER có thể trả **3 hàng × 9 cột**. Nhưng khi không có kết quả và if_empty là một câu văn, Excel trả một **thông báo đơn ô**, không phải bảng 0 hàng × 9 cột để các hàm tính tiếp luôn hiểu đúng.

Vì vậy, **không dùng ROWS(A5#) làm số lượng đơn lỗi mà không kiểm tra nhánh rỗng**: vùng chỉ chứa câu “Không có đơn lỗi” cũng có thể được tính là **một hàng**. Muốn đếm, hãy đếm theo **điều kiện trên nguồn**:

~~~excel
=COUNTIF(tblDonHang[KetQuaSoat],"LOI")
~~~

Ví dụ: dữ liệu gốc trả **3**; nếu giải quyết hết các lỗi và làm mới trạng thái, kết quả trả **0**. Số này không phụ thuộc thông báo trình bày trong FILTER.

### 7.4. Không dùng IFERROR để che lỗi thật

Công thức sau không phải lựa chọn mặc định tốt:

~~~excel
=IFERROR(
    FILTER(tblDonHang,tblDonHang[KetQuaSoat]="LOI"),
    "Không có đơn lỗi"
)
~~~

Vì **IFERROR** có thể bắt cả **lỗi thật của mảng điều kiện hoặc nguồn**, nó có nguy cơ hiển thị “không có đơn lỗi” trong khi thực chất dữ liệu bị lỗi tính toán. **if_empty** chỉ nói gì khi không có phần tử thỏa điều kiện; còn lỗi khác cần được phát hiện và xử lý riêng.

**Quy tắc:** dùng **[if_empty]** cho trạng thái không có bản ghi phù hợp, không biến mọi lỗi Excel thành lời khẳng định dữ liệu đã sạch.

## 8. Phân biệt các trạng thái: không có lỗi, không có dữ liệu và công thức lỗi

Một dashboard theo dõi chất lượng đơn hàng nên phân biệt:

| Trạng thái | Ví dụ | Thông báo/ứng xử phù hợp |
|---|---|---|
| **Có đơn lỗi** | 3/10 đơn bị gắn LOI. | Hiện danh sách, số lượng và người chịu trách nhiệm xử lý. |
| **Không có đơn lỗi trong phạm vi** | APP có dữ liệu đủ nhưng không có đơn LOI. | Hiện “Không có đơn lỗi APP” kèm thời điểm kiểm tra. |
| **Không có đơn nào trong phạm vi** | Chọn kênh/kỳ không phát sinh đơn. | Hiện “Không có đơn trong phạm vi” – khác với việc mọi đơn đều tốt. |
| **Chưa nhận đủ dữ liệu** | Nguồn POS chưa cập nhật hôm nay. | Cảnh báo nguồn/kỳ chưa đầy đủ; không kết luận tỷ lệ lỗi 0%. |
| **Lỗi công thức/vùng spill** | #SPILL!, #VALUE!, #REF!. | Kiểm tra cấu trúc, tham chiếu, công thức và nguồn. |
| **Không có quyền xem** | Người dùng chỉ được phép xem một số kênh hoặc vùng. | Thể hiện phạm vi quyền hợp lệ, không gọi phần bị ẩn là không tồn tại. |

Có thể thêm một **ô trạng thái** tách khỏi FILTER:

~~~excel
=IF(
    COUNTIF(tblDonHang[KetQuaSoat],"LOI")=0,
    "Không phát hiện đơn lỗi theo quy tắc hiện tại",
    "Có đơn lỗi cần xử lý"
)
~~~

**Điều kiện trước khi tin ô trạng thái:** nguồn đã nạp đủ kỳ, công thức cột KetQuaSoat không có lỗi/ô thiếu, bảng không bị cắt bớt và các quy tắc kiểm tra phù hợp với nghiệp vụ. Không dùng câu “không phát hiện lỗi” như một chứng nhận rằng toàn bộ dữ liệu đều hoàn hảo.

## 9. Sắp xếp và tái sử dụng danh sách FILTER

### 9.1. Sắp xếp theo ngày đặt

Nếu muốn sắp các đơn lỗi theo **NgayDat tăng dần**, với thứ tự cột ví dụ **NgayDat là cột 2**, có thể kết hợp **SORT**:

~~~excel
=IF(
    COUNTIF(tblDonHang[KetQuaSoat],"LOI")=0,
    "Không có đơn lỗi",
    SORT(
        FILTER(tblDonHang,tblDonHang[KetQuaSoat]="LOI"),
        2,
        1
    )
)
~~~

**SORT(...,2,1)** sắp theo cột thứ hai của mảng trả về (ngày) tăng dần. Bước IF bên ngoài xử lý nhánh không có kết quả trước khi sắp xếp, giúp thông báo rỗng rõ ràng.

Khi có lỗi, thứ tự trong dữ liệu mẫu là **DH002 → DH005 → DH006**, vốn đã theo ngày tăng dần. Khi thêm đơn mới vào nguồn với ngày sớm hơn, vùng FILTER có thể tự sắp lại mà không cần kéo/copy công thức.

### 9.2. Dùng toán tử # để tham chiếu kết quả spill

Nếu FILTER được đặt tại **TheoDoi!A5** và trả bảng có ít nhất một dòng, tại một ô khác trên cùng sheet có thể dùng:

~~~excel
=ROWS(A5#)
~~~

Đây là **số hàng của vùng đang spill**, **không phải KPI số đơn lỗi đáng tin trong mọi trường hợp**. Khi FILTER dùng thông báo **if_empty**, kết quả có thể chỉ có một ô chứa thông điệp. Muốn đo số lỗi, dùng:

~~~excel
=COUNTIF(tblDonHang[KetQuaSoat],"LOI")
~~~

Nếu cần biểu đồ hoặc công thức downstream dựa trên FILTER, phải thiết kế rõ cách xử lý **nhánh không có dòng**, tránh cho biểu đồ hiểu một thông điệp văn bản là một giao dịch.

### 9.3. Giới hạn của danh sách được sinh bằng công thức

Danh sách spill phù hợp cho **quan sát và phân tích**. Không nên gõ thêm ghi chú xử lý trực tiếp vào các ô spill vì chúng không phải các ô dữ liệu gốc để sửa độc lập.

Nếu người xử lý cần ghi **người phụ trách, nguyên nhân, thời hạn, trạng thái giải quyết**, nên lưu các trường đó trong **bảng quản lý ngoại lệ có khóa MaDon hoặc mã sự cố** rồi ghép/tra cứu khi hiển thị. Điều này tránh mất ghi chú khi FILTER đổi thứ tự hoặc thu hẹp vùng.

## 10. Đếm và đối soát để danh sách có thể tin cậy

Một báo cáo “danh sách đơn lỗi” nên có các **KPI chất lượng** bên cạnh các hàng được lọc.

| KPI / Câu hỏi | Công thức Excel dùng trên Table | Kết quả ví dụ |
|---|---|---:|
| Tổng đơn nguồn | **ROWS(tblDonHang[MaDon])** | **10** |
| Tổng đơn lỗi | **COUNTIF(tblDonHang[KetQuaSoat],"LOI")** | **3** |
| Tổng đơn được gắn OK | **COUNTIF(tblDonHang[KetQuaSoat],"OK")** | **7** |
| Tỷ lệ đơn lỗi | **3 / 10** | **30%** |
| Đơn lỗi kênh POS | **COUNTIFS(tblDonHang[KetQuaSoat],"LOI",tblDonHang[Kenh],"POS")** | **2** |
| Đơn lỗi kênh WEB | Điều kiện tương tự với WEB | **1** |
| Đơn lỗi kênh APP | Điều kiện tương tự với APP | **0** |
| Tiền hàng liên quan đơn lỗi | **SUMIFS(tblDonHang[TienHangVND],tblDonHang[KetQuaSoat],"LOI")** | **370.000 VND** |

### 10.1. Công thức KPI dễ áp dụng

~~~excel
=ROWS(tblDonHang[MaDon])

=COUNTIF(tblDonHang[KetQuaSoat],"LOI")

=COUNTIF(tblDonHang[KetQuaSoat],"OK")

=IFERROR(
    COUNTIF(tblDonHang[KetQuaSoat],"LOI")/
    ROWS(tblDonHang[MaDon]),
    NA()
)

=SUMIFS(
    tblDonHang[TienHangVND],
    tblDonHang[KetQuaSoat],
    "LOI"
)
~~~

**Chú ý:** Ở công thức tỷ lệ, **IFERROR** chỉ minh họa xử lý trường hợp mẫu số không tính được; trong báo cáo sản xuất nên kiểm tra rõ **mẫu số = 0** và trả N/A, tránh dùng IFERROR để che các lỗi đầu vào. Có thể viết rõ hơn:

~~~excel
=IF(
    ROWS(tblDonHang[MaDon])=0,
    NA(),
    COUNTIF(tblDonHang[KetQuaSoat],"LOI")/
    ROWS(tblDonHang[MaDon])
)
~~~

Với Table đang được nạp đủ và mỗi dòng là một đơn, tỷ lệ lỗi là **30%**. Định dạng kết quả dưới dạng Percentage; không nhân 100 thêm lần nữa nếu định dạng phần trăm đã xử lý biểu diễn.

**Đối soát bắt buộc:** tổng số đơn được phân loại phải đúng tổng nguồn: **3 LOI + 7 OK = 10 đơn**. Nếu KetQuaSoat còn giá trị lạ, lỗi công thức hoặc ô rỗng, hai số có thể không cộng đủ; cần điều tra trước khi công bố tỷ lệ.

### 10.2. Không nhầm số tiền liên quan lỗi với doanh thu mất

Trong dữ liệu mẫu, các đơn được gắn lỗi có **TienHangVND = 370.000 VND** cộng lại. Nhưng:

- DH002 lệch **10.000 VND** giữa tiền hàng 250.000 và tiền thu 240.000.
- DH005 có tiền hàng **0 VND**, dù vẫn là **một đơn lỗi**.
- DH006 có tiền hàng **120.000 VND** nhưng lỗi là **thiếu mã khách hàng**.

Vì vậy, **370.000 VND không phải khoản thất thoát hay doanh thu bị mất đã được chứng minh**. KPI đúng là **“giá trị tiền hàng nằm trên các đơn cần kiểm tra”**. Muốn đo thất thoát cần định nghĩa bổ sung, nguồn xác nhận thu/hoàn tiền và quy trình đối soát tài chính.

### 10.3. Cần kiểm tra các nhóm lỗi khi lọc

Làm thêm bảng theo lý do:

| LyDoLoi | Số đơn lỗi | Tiền hàng liên quan |
|---|---:|---:|
| LECH_TIEN | 1 | 250.000 VND |
| TIEN_KHONG_HOP_LE | 1 | 0 VND |
| THIEU_KHACH | 1 | 120.000 VND |
| **Tổng lỗi** | **3** | **370.000 VND** |

Ví dụ đếm:

~~~excel
=COUNTIF(tblDonHang[LyDoLoi],"LECH_TIEN")

=SUMIFS(
    tblDonHang[TienHangVND],
    tblDonHang[LyDoLoi],
    "THIEU_KHACH"
)
~~~

Nếu trong nghiệp vụ thật **một đơn có nhiều lý do**, số đếm theo từng lý do có thể **cộng lớn hơn số đơn lỗi duy nhất**. Khi đó phải ghi rõ “số lỗi” và “số đơn có lỗi” là hai KPI khác nhau.

## 11. Các lỗi FILTER thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| **#SPILL!** | Vùng kết quả có ô chứa dữ liệu, ô gộp, vị trí trong Table hoặc không đủ chỗ. | Chọn ô lỗi để xem vùng dự kiến spill; xóa/di chuyển vật cản có chủ đích, tách ô gộp hoặc chuyển công thức ra ngoài Table. |
| **#CALC!** khi không có khớp | Không truyền **if_empty** và FILTER không tạo mảng rỗng thông thường. | Dùng đối số **if_empty** với thông báo phù hợp. |
| **#VALUE!** hoặc lỗi mảng điều kiện | Kích thước **include** không khớp với array, hoặc giá trị điều kiện không diễn giải được. | So số dòng nguồn/điều kiện; dùng cùng Excel Table và kiểm tra lỗi từng cột. |
| **#REF!** khi liên kết tệp khác | Tệp nguồn bên ngoài bị đóng hoặc tham chiếu không còn hợp lệ với một số công thức mảng động liên kết. | Kiểm tra liên kết, mở cả hai workbook nếu cần; cân nhắc nhập dữ liệu vào Table qua Power Query thay vì phụ thuộc liên kết mảng ngoài. |
| **#NAME?** | Phiên bản Excel không hỗ trợ FILTER/CHOOSECOLS hoặc tên hàm/bảng sai. | Kiểm tra phiên bản, tên Table/cột và cú pháp phân cách đối số. |
| **Danh sách rỗng bất ngờ** | Gõ **LOi** khác chuẩn, khoảng trắng, nhầm kiểu ngày, nguồn thiếu dòng hoặc bộ lọc đang chọn sai. | Kiểm tra COUNTIF/COUNTIFS và giá trị thực của cột điều kiện, tham số và tình trạng làm mới. |
| **Chỉ thấy một phần dòng lỗi** | Table không bao gồm các dòng mới hoặc cột KetQuaSoat không được tự tính đầy đủ. | Kiểm tra vùng tblDonHang, calculated columns, dữ liệu dán/refresh. |
| **Danh sách lẫn đơn hợp lệ** | Cột LyDoLoi/KetQuaSoat sai hoặc quy tắc trạng thái chưa thống nhất. | Kiểm thử quy tắc chất lượng ở vài đơn mẫu và cập nhật hợp đồng kiểm tra. |
| **Không thể sửa một ô kết quả** | Ô thuộc vùng spill do ô công thức gốc kiểm soát. | Sửa bảng nguồn hoặc công thức tại ô anchor; không sửa riêng ô spill. |
| **Danh sách không thay đổi khi nguồn sửa** | Excel đang ở chế độ tính thủ công hoặc liên kết/refresh chưa hoàn tất. | Kiểm tra chế độ Calculation, thời điểm làm mới và công thức nguồn. |

### 11.1. Quy trình xử lý #SPILL!

1. Chọn ô chứa FILTER, kiểm tra vị trí Excel dự kiến trả mảng.
2. Tìm **nội dung đang chiếm chỗ, ô gộp hoặc cấu trúc Table** cản vùng kết quả.
3. Chuyển danh sách sang **sheet TheoDoi** có không gian trống đủ rộng nếu nguồn sẽ tiếp tục tăng.
4. Không xóa dữ liệu người dùng đang sử dụng chỉ để công thức hoạt động; phải xác nhận ô nào có thể di chuyển.
5. Kiểm tra lại công thức sau khi khắc phục: số dòng **khớp COUNTIF**, thông tin mỗi đơn và trạng thái đều đúng.

**#SPILL! khác trường hợp không có kết quả:** đây là lỗi **không thể hiển thị mảng**, không thể chữa bằng cách đổi lời nhắn **if_empty**.

### 11.2. Dữ liệu lỗi bên trong include

Nếu một ô trong **KetQuaSoat** chứa **#N/A** hoặc lỗi khác, biểu thức điều kiện **tblDonHang[KetQuaSoat]="LOI"** có thể tạo mảng bao gồm lỗi. Khi đó FILTER có thể trả lỗi, dù có truyền **if_empty**.

Giải pháp là **kiểm tra/giải quyết lỗi tại cột nguồn**, hoặc tách kiểm tra chất lượng của cột trạng thái khỏi báo cáo. Không nên dùng IFERROR quanh toàn bộ FILTER để thay lỗi nguồn bằng thông điệp “không có đơn lỗi”.

## 12. Khi nào nên dùng FILTER, khi nào cần giải pháp khác?

| Nhu cầu | Công cụ/cách làm gợi ý | Ghi chú |
|---|---|---|
| Danh sách đơn lỗi nhỏ/vừa, thay đổi theo công thức | **FILTER trên Excel Table** | Rất phù hợp để học và xây view kiểm soát tại chỗ. |
| Người dùng cần bật/tắt điều kiện ngay trên bảng nguồn | **AutoFilter** | Không tự cung cấp danh sách riêng có thông báo rỗng. |
| Lọc rồi chuẩn hóa nhiều nguồn trước khi báo cáo | **Power Query** | Hữu ích cho kiểu dữ liệu, nạp lại, khử trùng theo khóa và luồng lớn. |
| Cần phân công người xử lý, ghi lịch sử thay đổi | **Bảng quản lý ngoại lệ có khóa và trạng thái riêng** | Không nhập ghi chú vào vùng spill; cần workflow và chủ sở hữu. |
| Cần dashboard đa người dùng có phân quyền | **Power BI/Tableau/Looker** dựa trên nguồn đã được làm sạch | Thống nhất định nghĩa lỗi và kiểm tra RLS, thời điểm làm mới. |
| Excel không có FILTER | **AutoFilter, Power Query hoặc giải pháp tương thích phiên bản** | Không giả định mọi phiên bản Excel đều có mảng động. |

Trong môi trường BI, nên tách **bảng fact nguồn**, **quy tắc chất lượng**, **view danh sách ngoại lệ** và **KPI tổng**. FILTER phù hợp là một lớp trình bày linh hoạt, không phải hệ thống lưu lịch sử xử lý lỗi.

## 13. Bài thực hành: danh sách động có và không có kết quả

Sử dụng **10 đơn mẫu** và các quy tắc ở mục 3. Hãy thực hiện trong một workbook Excel hỗ trợ FILTER:

### Đề bài

1. Tạo Table **tblDonHang** và hai calculated columns **LyDoLoi**, **KetQuaSoat**. Xác định các đơn gắn LOI và lý do.
2. Trên sheet TheoDoi, lập danh sách các đơn lỗi bằng **FILTER** và truyền **if_empty** là **"Không có đơn lỗi"**. Danh sách trả bao nhiêu dòng? Các mã đơn là gì?
3. Tạo bộ lọc **LOI và Kenh = POS** bằng phép nhân hai mảng điều kiện; cho biết các đơn xuất hiện và tổng **TienHangVND** của chúng.
4. Tạo bộ lọc **LOI và Kenh = APP**. Mô tả kết quả của FILTER **có if_empty** và **không có if_empty**.
5. Tính bằng công thức riêng: tổng đơn, đơn LOI, đơn OK, tỷ lệ đơn LOI và tổng tiền hàng liên quan đến đơn LOI. Vì sao không nên lấy **ROWS(vùng FILTER spill)** làm số đơn lỗi cho mọi trường hợp?
6. Giả sử nguồn sửa **DH002** để TienThuVND = **250.000** và bổ sung mã khách **C06** cho **DH006**; dữ liệu khác không đổi. Danh sách LOI còn đơn nào? Số đơn lỗi/tỷ lệ lỗi/tiền hàng liên quan lỗi còn bao nhiêu?
7. Tiếp tục sửa **DH005** thành **TienHangVND = TienThuVND = 200.000** và giữ trạng thái COMPLETED. FILTER toàn bộ LOI hiển thị gì? Tỷ lệ lỗi còn bao nhiêu? Hãy giải thích điều kiện để có thể khẳng định dữ liệu **không còn lỗi theo bộ quy tắc đã chọn**.

### Đáp án tự đối chiếu

**1. Các đơn được gắn LOI:**

| MaDon | LyDoLoi | TienHangVND |
|---|---|---:|
| DH002 | LECH_TIEN | 250.000 |
| DH005 | TIEN_KHONG_HOP_LE | 0 |
| DH006 | THIEU_KHACH | 120.000 |

**2. FILTER danh sách lỗi:**

~~~excel
=FILTER(tblDonHang,tblDonHang[KetQuaSoat]="LOI","Không có đơn lỗi")
~~~

Trả **3 dòng** theo thứ tự dữ liệu mẫu: **DH002, DH005, DH006**.

**3. FILTER hai điều kiện và tổng tiền hàng:**

~~~excel
=FILTER(
    tblDonHang,
    (tblDonHang[KetQuaSoat]="LOI")*
    (tblDonHang[Kenh]="POS"),
    "Không có đơn lỗi POS"
)
~~~

Kết quả **DH002, DH006**, có tổng **250.000 + 120.000 = 370.000 VND** tiền hàng liên quan lỗi.

**4. FILTER APP:** **0 đơn LOI**. Có **if_empty** thì hiện câu **"Không có đơn lỗi APP"**; thiếu if_empty thì Excel có thể hiển thị **#CALC!** do không thể trả mảng rỗng.

**5. KPI ban đầu:** **10 đơn**, **3 LOI**, **7 OK**, tỷ lệ **3/10 = 30%**, tiền hàng ở các đơn LOI **370.000 VND**. Khi if_empty tạo một câu thông báo ở một ô, **ROWS trên vùng spill có thể trả 1** dù **không có đơn lỗi**. Nên đếm từ bảng nguồn bằng **COUNTIF**.

**6. Sau khi sửa DH002 và DH006:** chỉ còn **DH005** bị gắn lỗi. Có **1/10 = 10%** đơn lỗi; tổng **TienHangVND ở các đơn lỗi = 0 VND** vì DH005 là một đơn lỗi có tiền hàng bằng 0. Đây là ví dụ cho thấy **số tiền liên quan lỗi bằng 0 không chứng minh số đơn lỗi bằng 0**.

**7. Sau khi sửa cả DH005:** không còn đơn nào được gắn LOI; FILTER với if_empty hiển thị **"Không có đơn lỗi"**; **COUNTIF(...,"LOI") = 0** và tỷ lệ lỗi **0/10 = 0%**. Chỉ kết luận **không phát hiện lỗi theo ba quy tắc hiện hành trong dữ liệu đã được nạp đủ**. Không kết luận toàn bộ dữ liệu hay giao dịch đã đúng mọi quy định.

### Tự mở rộng

Thêm đơn mới **DH011, ngày 20/11/2026, Kenh = WEB, TrangThai = COMPLETED, MaKhach = C11, TienHangVND = 400.000, TienThuVND = 380.000** vào **bên trong tblDonHang**. Theo ba quy tắc, đơn này bị gắn **LECH_TIEN**. Hãy kiểm tra liệu FILTER **tự tăng thêm một dòng** mà không cần sửa vùng tham chiếu, và giải thích vì sao việc nhập DH011 **ngoài Table** có thể làm danh sách bỏ sót.

## 14. Checklist trước khi dùng FILTER làm danh sách ngoại lệ BI

- [ ] Xác định **grain và khóa đơn**; không nhầm một dòng sản phẩm với một đơn hàng.
- [ ] Quy tắc phân loại **LOI/OK** có định nghĩa, điều kiện, ngoại lệ và chủ sở hữu xác nhận.
- [ ] Dữ liệu kiểu số/ngày/trạng thái và **các calculated columns** được kiểm tra trước khi lọc.
- [ ] Nguồn là **Excel Table có tên**, các dòng mới thực sự nằm trong Table.
- [ ] Tham số **array** và **include** có phạm vi/kích thước phù hợp.
- [ ] Công thức FILTER đặt **ngoài Table**, ở vùng có đủ không gian spill.
- [ ] **if_empty** hiển thị thông điệp nghiệp vụ hữu ích khi **không có kết quả**, không che lỗi kỹ thuật.
- [ ] Bộ lọc nhiều điều kiện dùng **AND/OR** rõ ràng và được kiểm thử với các dòng mẫu.
- [ ] Ngày, kênh và tham số người dùng được kiểm tra kiểu, phạm vi và trạng thái chọn.
- [ ] Số đơn lỗi dùng **COUNTIF/COUNTIFS trên nguồn**, không suy từ ROWS của thông báo rỗng.
- [ ] Tổng tiền liên quan đơn lỗi được đặt tên đúng; không gọi là thất thoát khi chưa xác minh.
- [ ] Phân biệt **không có đơn lỗi**, **không có đơn**, **chưa đủ dữ liệu**, **không có quyền** và **lỗi công thức**.
- [ ] Đã thử thêm dòng, sửa một lỗi, giải quyết hết lỗi, và tình huống **#SPILL! / #CALC!**.
- [ ] Nếu cần ghi người xử lý/hạn xử lý, lưu vào **bảng ngoại lệ có khóa** thay vì gõ lên vùng spill.
- [ ] Thời điểm làm mới, phạm vi dữ liệu và kết quả đối soát được cung cấp cho người sử dụng báo cáo.

**Kết luận:** **FILTER** là một cách linh hoạt để tạo **danh sách đơn lỗi tự cập nhật** từ Excel Table mà không phải lọc rồi sao chép bằng tay. Giá trị thực sự đến từ việc **xác định lỗi đúng**, **kết hợp điều kiện có kiểm chứng**, **xử lý trường hợp không có kết quả bằng if_empty** và **phân biệt trạng thái rỗng với lỗi kỹ thuật hoặc dữ liệu chưa đầy đủ**. Khi được đối soát bằng số đếm và các chỉ số chất lượng, danh sách FILTER trở thành một phần hữu ích của quy trình kiểm soát dữ liệu đầu vào cho báo cáo và dashboard BI.
