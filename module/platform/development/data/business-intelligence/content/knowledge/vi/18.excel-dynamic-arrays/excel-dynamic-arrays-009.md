# Khoanh vùng lỗi #SPILL! do ô bị chiếm, ô gộp hoặc vị trí đặt công thức

> **Chương:** Mảng động trong Excel  
> **Phạm vi:** Business Intelligence (BI) — xây dựng bảng tính và báo cáo, chuẩn hóa chỉ số, kiểm tra số liệu và tổ chức cập nhật dữ liệu có thể dùng trong Excel, Power BI, Tableau hoặc Looker.

Một công thức Excel `FILTER` có thể hoàn toàn đúng nhưng ô kết quả lại hiển thị **`#SPILL!`**. Nguyên nhân thường không phải công thức lọc sai mà là **Excel không có đủ vùng ô hợp lệ, trống và không bị gộp để đặt toàn bộ kết quả**. Ví dụ, công thức cần trả về 5 dòng × 4 cột nhưng chỉ một ô trong hình chữ nhật kết quả đang chứa ghi chú; cả kết quả có thể không hiển thị.

Khi dùng Excel làm công cụ BI, lỗi này có hậu quả vượt khỏi một ô: danh sách giao dịch đối soát không xuất hiện, công thức phía sau không nhận đủ dữ liệu, và người dùng có thể hiểu nhầm “không có đơn hàng” thay vì “báo cáo chưa tính được”. Để xử lý đúng, cần **xác định kích thước mảng**, **khoanh vùng ô neo và vùng tràn**, **phân loại vật cản**, rồi **kiểm chứng kết quả sau sửa**.

**Nguyên tắc:** `#SPILL!` không có nghĩa tập dữ liệu rỗng, không phải tiền bằng 0 và không phải bằng chứng khóa không tồn tại. Đây là **trạng thái lỗi tạo đầu ra** cho đến khi xác định nguyên nhân cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khái niệm **dynamic array**, **ô neo (anchor)** và **vùng tràn (spill range)**.
2. Dự đoán kích thước và vị trí vùng kết quả của `FILTER`, `UNIQUE`, `SORT` và `SEQUENCE`.
3. Khoanh vùng `#SPILL!` do **ô bị chiếm** (kể cả công thức trả chuỗi rỗng), **ô gộp**, **công thức đặt trong Excel Table**, hoặc **vị trí vượt giới hạn trang tính**.
4. Chọn cách sửa an toàn: di chuyển ghi chú, xóa nội dung không cần thiết, bỏ gộp, dời ô neo hoặc tổ chức lại vùng đầu ra — **không xóa dữ liệu nguồn tùy tiện**.
5. Phân biệt `#SPILL!` với `#CALC!`, `#N/A`, giá trị rỗng hợp lệ và mảng chỉ có một kết quả.
6. Thiết kế vùng kết quả có thể mở rộng khi dữ liệu được làm mới, rồi kiểm thử số dòng, doanh thu, quyền và phạm vi báo cáo.

## 2. Mảng động hoạt động như thế nào?

Trong Excel hỗ trợ **dynamic arrays**, công thức có thể trả **nhiều giá trị** và tự điền vào các ô lân cận. Người dùng chỉ nhập công thức ở **một ô neo**, các ô còn lại của kết quả do Excel quản lý.

Ví dụ, tại `B3` nhập:

~~~excel
=SEQUENCE(3,2,10,5)
~~~

Các đối số lần lượt là **3 hàng**, **2 cột**, **giá trị bắt đầu 10** và **bước tăng 5**. Vùng kết quả dự kiến là `B3:C5`:

| Hàng | B | C |
|---|---:|---:|
| 3 | 10 | 15 |
| 4 | 20 | 25 |
| 5 | 30 | 35 |

Chỉ `B3` có **công thức gốc**. Các ô `B4:C5` là các **ô kết quả mảng tràn**: bạn không thể chỉnh riêng từng phần tử bằng cách ghi đè vào chúng như ô thông thường. Muốn thay kết quả, phải thay nguồn hoặc công thức ở ô neo.

### 2.1. Ba khái niệm cần phân biệt

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| **Ô neo** | Ô chứa công thức mảng động | `B3` |
| **Vùng tràn** | Toàn bộ hình chữ nhật cần chứa kết quả | `B3:C5` |
| **Ô bị chiếm** | Ô trong vùng cần tràn nhưng có nội dung khác, không cho mảng sử dụng | `C4` có ghi chú hoặc công thức |

Trong điều kiện bình thường, Excel có thể hiển thị **viền vùng tràn** khi bạn chọn ô neo. Khi lỗi `#SPILL!` xuất hiện, Excel thường có **đường viền nét đứt dự kiến** và menu cảnh báo để xác định chỗ bị chặn; tên lệnh có thể khác theo phiên bản/giao diện.

### 2.2. Kích thước không phải lúc nào cố định

- `SEQUENCE(3,2,10,5)` luôn muốn trả **3 × 2** khi các đối số không đổi.
- `UNIQUE(range)` trả số dòng phụ thuộc **bao nhiêu giá trị duy nhất**.
- `FILTER(array,include,[if_empty])` trả số dòng phụ thuộc **bao nhiêu bản ghi thỏa điều kiện**.
- `SORT(array)` sắp xếp mảng, kích thước thường giữ như mảng đầu vào.

Khi nguồn có thêm giao dịch sau refresh, một công thức `FILTER` hôm nay trả 5 dòng có thể ngày mai trả 6 hoặc 50 dòng. Vì vậy **vùng đang trống hôm nay** chưa chắc đủ chỗ cho bản cập nhật kế tiếp.

## 3. Các nhóm nguyên nhân #SPILL! cần tách riêng

| Nhóm | Biểu hiện | Dấu hiệu chẩn đoán | Hướng xử lý |
|---|---|---|---|
| **Ô bị chiếm** | Công thức đúng, vùng kết quả có dữ liệu/ghi chú ở một ô | Thông báo kiểu *Spill range isn't blank* | Xác định ô cản, bảo tồn nội dung cần giữ, dời hoặc xóa đúng phạm vi |
| **Ô gộp (merged cells)** | Vùng dự kiến giao với một ô/vùng đã gộp | Thông báo kiểu *Spill range has merged cell* | Bỏ gộp hoặc dời ô neo/vùng đầu ra |
| **Đặt trong Excel Table** | Công thức muốn trả nhiều ô nhưng nằm trong cột dữ liệu Table | Thông báo kiểu *Spill in table* | Đặt công thức mảng động **ngoài Table**, vẫn có thể đọc dữ liệu từ Table |
| **Vượt mép trang tính** | Kết quả cần nhiều hàng/cột hơn không gian từ vị trí neo | Thông báo kiểu *Spill range is too big* | Dời ô neo lên/trái hoặc giới hạn mảng theo phạm vi cần thiết |
| **Kích thước thay đổi liên tục** | Kích thước kết quả phụ thuộc hàm dễ đổi giữa các lượt tính | Có thể báo *Indeterminate size* | Làm ổn định số hàng/cột hoặc bỏ nguồn kích thước biến động |
| **Khác/giới hạn tài nguyên** | Một số mảng quá lớn hoặc tình huống không được hỗ trợ | Thông báo khác hoặc thiếu bộ nhớ | Thu hẹp dữ liệu, tối ưu công thức, kiểm tra phiên bản/tài nguyên |

Bài này tập trung vào **ba nguyên nhân chính: ô bị chiếm, ô gộp và vị trí đặt công thức**. Những nhóm khác được đưa vào để tránh chữa nhầm, vì thông báo `#SPILL!` không tự chỉ ra mọi nguyên nhân giống nhau.

## 4. Tình huống mẫu: FILTER danh sách đơn hoàn tất

Đây là **dữ liệu giả lập** độc lập để luyện tập, không phải dữ liệu vận hành của tổ chức. Trên sheet `Data`, tạo **Excel Table** tên `tblOrders` có đúng bốn cột theo thứ tự `order_id`, `store_id`, `status`, `net_vnd`. **Mỗi dòng là một đơn tại một snapshot**; tiền lưu kiểu số VND; không có đơn trùng.

| order_id | store_id | status | net_vnd (VND) |
|---|---|---|---:|
| O-101 | CH-A | COMPLETED | 240.000 |
| O-102 | CH-B | PENDING | 100.000 |
| O-103 | CH-A | COMPLETED | **0** |
| O-104 | CH-C | COMPLETED | 350.000 |
| O-105 | CH-B | CANCELLED | 200.000 |
| O-106 | CH-B | COMPLETED | 120.000 |
| O-107 | CH-A | COMPLETED | 180.000 |
| O-108 | CH-C | PENDING | 75.000 |

Trên sheet riêng tên `Report`, nhập vào ô `H5`:

~~~excel
=FILTER(
    tblOrders[[order_id]:[net_vnd]],
    tblOrders[status]="COMPLETED",
    "Không có đơn hoàn tất"
)
~~~

**Lưu ý:** công thức có thể viết trên một dòng; dấu phẩy giữa các đối số có thể là dấu chấm phẩy `;` tùy cài đặt dấu phân cách trong Excel. Hai dấu hai chấm trong structured reference có nghĩa là lấy **dải cột từ order_id đến net_vnd**, không phải cắt lọc theo trạng thái.

### 4.1. Kết quả đúng khi không có vật cản

Có **5** đơn `COMPLETED`, mỗi đơn có **4 cột**. Ô neo `H5` phải tràn đúng vùng **`H5:K9`**:

| Hàng trên Report | H: order_id | I: store_id | J: status | K: net_vnd (VND) |
|---|---|---|---|---:|
| 5 | O-101 | CH-A | COMPLETED | 240.000 |
| 6 | O-103 | CH-A | COMPLETED | **0** |
| 7 | O-104 | CH-C | COMPLETED | 350.000 |
| 8 | O-106 | CH-B | COMPLETED | 120.000 |
| 9 | O-107 | CH-A | COMPLETED | 180.000 |

**Đối soát độc lập:**

\[
\text{Số đơn hoàn tất}=5
\]

\[
\text{Doanh thu hợp lệ}=240000+0+350000+120000+180000
=\boxed{890000\ \text{VND}}
\]

Theo cửa hàng: **CH-A = 420.000 VND (3 đơn)**; **CH-B = 120.000 VND (1 đơn)**; **CH-C = 350.000 VND (1 đơn)**. Tổng ba cửa hàng bằng **890.000 VND**.

**Cảnh báo BI:** đơn O-103 có **giá trị 0 thực**, vẫn thuộc tập `COMPLETED`. Đừng diễn giải `#SPILL!`, một ô trống hoặc giá trị 0 là cùng một trạng thái: chúng mang ý nghĩa hoàn toàn khác nhau.

### 4.2. Vẽ vùng dự kiến trước khi sửa

Khi công thức ở `H5` muốn trả 5 × 4, hãy hình dung vùng `H5:K9` trước khi chạm tới bất kỳ ô nào:

~~~text
Sheet Report                    Cột H     I        J         K
Hàng 5: H5 (ô neo FILTER)       O-101     CH-A     COMPLETED  240000
Hàng 6:                        O-103     CH-A     COMPLETED       0
Hàng 7:                        O-104     CH-C     COMPLETED  350000
Hàng 8:                        O-106     CH-B     COMPLETED  120000
Hàng 9:                        O-107     CH-A     COMPLETED  180000
                               <-------- H5:K9 -------->
~~~

Nếu một ô trong **I5:K9 hoặc H6:H9** đang có nội dung độc lập, Excel cần có cách giải quyết xung đột trước khi điền tràn. Không tìm vật cản chỉ bằng cách nhìn ô H5.

## 5. Lỗi thứ nhất: một ô trong vùng kết quả đang bị chiếm

Giả sử `Report!I7` chứa chữ **“đã duyệt”** do đồng nghiệp nhập từ hôm trước, còn `H5` chứa công thức `FILTER`. Vì `I7` nằm trong vùng `H5:K9`, Excel không thể ghi đủ 5 × 4 ô và hiển thị **`#SPILL!`** ở H5.

### 5.1. Vì sao ô nhìn trắng vẫn có thể là vật cản?

Một ô có thể **trông rỗng** nhưng vẫn bị chiếm bởi:

- Công thức `=""` — kết quả nhìn như khoảng trắng nhưng **ô vẫn chứa công thức**.
- Một dấu cách, dấu nháy đơn hoặc ký tự không in được.
- Một số hoặc văn bản được định dạng màu trùng nền.
- Nội dung nằm trong hàng/cột đang ẩn.
- Giá trị hoặc công thức do dữ liệu nhập từ tệp khác để lại.

**Chỉ định dạng màu nền, đường viền hoặc ô trống đã format thường không phải nguyên nhân `Spill range isn't blank`.** Đừng xóa toàn bộ định dạng của khu vực khi chưa kiểm tra nội dung.

### 5.2. Quy trình xác định ô cản

1. **Chọn ô neo H5**, xác nhận Formula Bar hiển thị công thức `FILTER`, không phải một giá trị tĩnh.
2. Nhấp dấu cảnh báo cạnh `#SPILL!`, đọc **lý do lỗi**. Nếu Excel có mục **Select Obstructing Cells**, sử dụng để tới ô đang cản; tên lệnh và vị trí có thể khác giữa các phiên bản.
3. Quan sát **viền vùng tràn dự kiến** và đối chiếu `H5:K9` với thiết kế. Nếu Excel chưa hiện viền hoặc công thức không tính được kích thước, xác định mảng dự kiến từ nguồn/điều kiện lọc.
4. Kiểm tra ô được chỉ ra bằng **Formula Bar**; nếu nhìn trắng, bật hiển thị công thức hoặc kiểm tra khoảng trắng, hàng/cột ẩn.
5. Xác nhận **nội dung cản có phải dữ liệu cần giữ hay không**. Di chuyển ghi chú tới vùng không thuộc output (ví dụ `N2`); chỉ dùng **Clear Contents** nếu người phụ trách xác nhận nội dung không cần thiết.
6. Tính lại công thức; kiểm tra cả **5 dòng, 4 cột, 890.000 VND**, không chỉ việc lỗi biến mất.

**Không nên:** chọn cả `H5:K9` và xóa tất cả. Làm vậy có thể xóa ô neo, ghi chú quan trọng hoặc công thức có quyền sở hữu khác. Cần xác định **đúng ô cản** và **người sở hữu nội dung** trước khi sửa.

### 5.3. Khi có nhiều vật cản

Nếu `I7` có ghi chú và `J8` có công thức `=""`, xóa hoặc dời **chỉ I7** có thể làm H5 vẫn hiển thị `#SPILL!`. Mỗi lần sửa, kiểm tra lại vùng hoặc dùng lệnh chọn ô cản để tìm **các ô còn lại**. Không kết luận “FILTER lỗi” chỉ vì đã xử lý một ô mà lỗi chưa hết.

## 6. Lỗi thứ hai: vùng tràn giao với ô gộp

Giả sử trên `Report`, người thiết kế đã **Merge Cells I6:J6** để đặt một nhãn giữa bảng. Công thức `FILTER` ở H5 vẫn cần chiếm **I6** và **J6** như **hai ô kết quả riêng**, nên mảng không thể tràn qua vùng gộp.

### 6.1. Vì sao không thể “tự tràn vào ô gộp”?

Mảng 5 × 4 cần có **20 vị trí ô riêng biệt** trong vùng `H5:K9`. Ô gộp I6:J6 hợp nhất không gian của hai cột thành một vùng trình bày; Excel không thể đặt **hai giá trị độc lập** vào một ô đã gộp. Không phải lỗi tính tổng hay lỗi `FILTER` chọn sai dòng.

### 6.2. Cách sửa an toàn

1. Chọn ô neo H5 và xem thông báo; nếu báo **merged cells**, kiểm tra vùng `H5:K9`.
2. Xác định vùng gộp, trong ví dụ **I6:J6**. Nếu nó đang chứa văn bản, **sao chép hoặc ghi nhận nội dung cần giữ** trước khi thay đổi, bởi thao tác bỏ gộp có thể khiến chỉ ô trên-trái giữ nội dung.
3. Trên Excel, dùng lệnh **Unmerge Cells** (thường trong vùng Home → Merge & Center) với đúng vùng đó, hoặc dời cả phần hiển thị sang ngoài `H5:K9`.
4. Không gộp các ô nằm **trong vùng output dự kiến**. Nếu cần tiêu đề đẹp, đặt ở **hàng phía trên** hoặc dùng định dạng không làm mất các ô riêng (ví dụ tùy hoàn cảnh có thể dùng *Center Across Selection* thay vì merge).
5. Xác minh H5 có thể tràn đầy đủ `H5:K9`, gồm giá trị **0** hợp lệ ở O-103.

**Ngoại lệ:** bỏ gộp một vùng không nằm trong vùng tràn **không giúp** chữa lỗi bị chiếm ở ô khác. Luôn đọc lý do và xác định giao nhau cụ thể.

## 7. Lỗi thứ ba: đặt công thức ở vị trí không hỗ trợ mảng tràn

### 7.1. Đặt công thức dynamic array ngay trong Excel Table

Excel Table rất hữu ích để giữ nguồn `tblOrders` **mở rộng theo dữ liệu mới**. Nhưng công thức muốn trả về mảng nhiều ô **không được tràn bên trong vùng các ô của Excel Table**.

Ví dụ, nếu thêm một cột `Result` vào chính `tblOrders`, rồi nhập:

~~~excel
=FILTER(tblOrders[order_id],tblOrders[status]="COMPLETED")
~~~

công thức đó muốn điền **nhiều mã** vào nhiều ô, trái với cấu trúc cột tính toán theo từng dòng của Table; Excel có thể báo **`#SPILL!` do đặt trong Table**.

**Cách tổ chức đúng:**

- Giữ `tblOrders` làm **bảng dữ liệu nguồn** có cấu trúc.
- Đặt công thức `FILTER` ở **ô thường ngoài Table**, ví dụ `Report!H5`.
- Vẫn dùng `tblOrders[status]` và `tblOrders[[order_id]:[net_vnd]]` trong công thức, để nguồn có thể mở rộng khi bổ sung dòng.
- Nếu muốn một giá trị tính cho **mỗi dòng của Table**, dùng công thức trả **một giá trị cho mỗi dòng** (ví dụ `=[@qty]*[@unit_price_vnd]` nếu có các cột ấy), thay vì cố tràn nhiều dòng/cột.

**Lưu ý:** không có nhu cầu phải chuyển `tblOrders` về range thường chỉ để dùng `FILTER`. Đổi Table thành range làm mất một số lợi ích quản lý vùng nguồn; phần lớn trường hợp chỉ cần **di chuyển ô neo ra ngoài Table**.

### 7.2. Đặt quá gần rìa trang tính

Một sheet Excel hiện đại có **1.048.576 hàng** và **16.384 cột (tới XFD)**. Mảng không được kéo dài ra ngoài giới hạn ấy.

Với tập 5 dòng × 4 cột của mục 4, nếu nhập `FILTER` tại ô **H1048574**, Excel sẽ cần dùng đến hàng **1048578**, vượt quá hàng cuối **1048576**. Dù các ô ở đó trống, kết quả **không có đủ không gian** để tràn.

Biện pháp:

1. Dời ô neo lên một vị trí có đủ ít nhất 5 hàng trống và 4 cột trống, ví dụ `H5`.
2. Nếu mảng quá lớn, **lọc đúng tập cần dùng** thay vì tham chiếu cả cột không cần thiết.
3. Kiểm tra **mức hạt và số dòng dự kiến** sau refresh; không ép `TAKE(...)` hoặc cắt dữ liệu để “hết lỗi” nếu nghiệp vụ yêu cầu đủ tất cả bản ghi.
4. Coi việc rút gọn mảng là **thay đổi phạm vi báo cáo** và cần ghi rõ, không lặng lẽ bỏ bớt giao dịch.

### 7.3. Công thức trả mảng quá lớn hoặc kích thước không ổn định

Một ví dụ dễ lãng phí tài nguyên là đặt công thức tham chiếu **cả cột** khi mục tiêu chỉ cần vài nghìn dòng. Nếu công thức cố tràn một mảng có kích thước bằng toàn bộ chiều cao sheet từ hàng 2 trở xuống, nó sẽ vượt mép dưới. Giải pháp là **dùng phạm vi nguồn có cấu trúc và lọc theo kỳ**.

Một số công thức có **số hàng thay đổi giữa các lần tính**, ví dụ:

~~~excel
=SEQUENCE(RANDBETWEEN(1,1000))
~~~

Vì `RANDBETWEEN` có thể thay đổi kết quả mỗi lần Excel tính lại, kích thước mảng có thể không ổn định và Excel có thể báo `#SPILL!` thuộc nhóm **indeterminate size**. Nên cố định số dòng bằng tham số đã kiểm tra, ví dụ:

~~~excel
=SEQUENCE($B$2)
~~~

với `B2` là số nguyên dương trong phạm vi cho phép, không phải hàm ngẫu nhiên thay đổi liên tục. Nếu `B2` bằng 0, âm, quá lớn hoặc sai kiểu, đó là một **lỗi đầu vào khác** cần kiểm tra trước khi dùng.

## 8. Cây quyết định khoanh vùng #SPILL! trong thực tế

~~~text
                  Ô neo hiển thị #SPILL!
                           |
              Xác nhận ô chứa công thức gì?
                           |
              Xem lý do trong cảnh báo Excel
                           |
       +-------------------+-------------------+
       |                   |                   |
   Vùng bị chiếm        Có ô gộp          Đặt công thức/
       |                   |              kích thước sai chỗ
  Kiểm tra viền      Xác định giao              |
  và nội dung        vùng với merge         +----+-------+
       |                   |                |            |
  Ghi chú/giá trị/     Lưu nội dung       Trong Table  Vượt rìa /
  công thức ""         rồi Unmerge            |        quá lớn
       |                   |                |            |
  Dời/xóa đúng ô       Hoặc dời neo      Dời ra ngoài  Đổi vị trí/
  theo quyền sở hữu                         Table       giới hạn mảng
       |                   |                |            |
       +-------------------+----------------+------------+
                           |
             Tính lại, kiểm tra 5 × 4 ô
                  và tổng 890.000 VND
                           |
              Nếu còn #SPILL!: đọc lại lý do,
                     tìm vật cản tiếp theo
~~~

Đây là quy trình **điều tra có bằng chứng**, không phải “xóa mọi thứ quanh ô lỗi”. Các lý do có thể **đồng thời tồn tại**: sau khi bỏ gộp, một ô ghi chú khác vẫn có thể chặn mảng.

### 8.1. Trình tự tối ưu khi sửa một workbook đang được sử dụng

1. **Ghi nhận hiện trạng:** ô neo, công thức gốc, sheet, thời điểm, nguồn, phiên bản Excel và ảnh vùng lỗi nếu cần.
2. **Xem nguyên nhân chính xác:** menu lỗi, viền vùng tràn; đừng sửa nguồn trước khi biết vật cản.
3. **Xác định phạm vi cần bảo toàn:** ô có ghi chú của bộ phận khác, tiêu đề gộp, ô đầu vào hay output của công thức khác?
4. **Chọn sửa ít xâm lấn nhất:** dời ghi chú, bỏ merge tại output hoặc dời neo tới vùng riêng.
5. **Tính lại/refresh đúng nguồn:** kiểm tra mảng đã tràn, không còn lỗi ở ô neo.
6. **Đối soát theo nghiệp vụ:** số hàng, thứ tự cột, số tiền, trạng thái nguồn và quyền truy cập.
7. **Thử mở rộng dữ liệu:** thêm dòng hợp lệ trong bản kiểm thử để xem vùng tràn có đủ không gian.
8. **Ghi lại thay đổi:** ai dời ô, thay bố cục gì, kết quả kiểm thử và tài liệu phát hành.

Không kiểm thử trực tiếp bằng cách phá dữ liệu thật trong workbook đang dùng để chốt số. Nên thao tác trên bản sao/nhánh kiểm thử khi bài toán có ảnh hưởng tới báo cáo chính thức.

## 9. Phân biệt #SPILL! với các trường hợp dễ nhầm

| Tình huống | Điều Excel đang nói | Hướng kiểm tra |
|---|---|---|
| `#SPILL!` do ô bị chiếm | Có kết quả dạng mảng nhưng **không có chỗ để hiển thị** | Vùng tràn dự kiến, ô cản, merged cells, vị trí |
| `FILTER` không tìm được bản ghi, thiếu `if_empty` | Có thể trả **`#CALC!`** do không hỗ trợ kết quả mảng rỗng | Kiểm tra điều kiện lọc, dùng `if_empty` có chủ đích |
| `FILTER(...,"Không có đơn hoàn tất")` không có dòng khớp | Trả **một ô văn bản** thông báo, không phải mảng 5 × 4 | Kiểm tra kết quả lọc và không tính văn bản như doanh thu |
| `XLOOKUP` không tìm thấy mã | Thường là **`#N/A`** nếu không cấu hình `if_not_found` | Kiểm tra tồn tại khóa, không biến thành 0 |
| Ô nguồn có tiền **0** hợp lệ | Có dữ liệu số bằng 0 | Giữ số 0 trong kết quả và trong tổng |
| Ô nguồn trống/NULL | Không có số đầu vào đã xác minh | Có quy tắc riêng cho thiếu dữ liệu; không suy ra bằng 0 |
| Công thức trả một kết quả duy nhất | Không cần nhiều ô để tràn | Xác nhận đúng câu hỏi, không bắt buộc phải có nhiều dòng |
| Excel phiên bản không hỗ trợ hàm mảng động | Có thể hiển thị lỗi hàm không được nhận diện, như `#NAME?` hoặc tiền tố `_xlfn` | Kiểm tra tính năng và phiên bản; không chẩn đoán thành ô bị chiếm |

**Lưu ý với `FILTER`:** đối số `if_empty` là một *giá trị thay thế khi không có dòng thỏa*, không phải chỉ dẫn sửa `#SPILL!`. Công thức:

~~~excel
=FILTER(tblOrders[order_id],tblOrders[status]="COMPLETED","Không có đơn")
~~~

không tự loại bỏ vật cản. Nếu kết quả hợp lệ còn bị chặn, lỗi vẫn là `#SPILL!`.

### 9.1. Đừng “chữa” bằng IFERROR trả 0

~~~excel
=IFERROR(FILTER(tblOrders[net_vnd],tblOrders[status]="COMPLETED"),0)
~~~

Trong ví dụ này, công thức có thể biến một lỗi thành **giá trị 0 trông giống doanh thu hợp lệ**, làm báo cáo BI che khuất vấn đề. Thay vào đó, nên **giữ lỗi có thể chẩn đoán** và xử lý môi trường đặt công thức; nếu cần chỉ báo cho người xem, dùng một **trạng thái lỗi riêng** và chặn công bố KPI chưa tính được.

### 9.2. Đừng dùng toán tử @ để làm mất kết quả tràn

Toán tử `@` trong Excel liên quan **implicit intersection**, có thể khiến biểu thức nhiều giá trị bị thu về một giá trị trong một số ngữ cảnh. Dùng `@` để tránh `#SPILL!` có thể làm mất **những dòng hợp lệ**. Chỉ chọn công thức trả **một giá trị vô hướng** khi câu hỏi nghiệp vụ thực sự chỉ yêu cầu một giá trị, và phải kiểm tra cách xác định phần tử đó.

## 10. Kiểm tra kết quả sau khi vùng tràn được giải phóng

Khi H5 không còn lỗi, chưa thể kết luận dashboard sẵn sàng. Thực hiện ba nhóm kiểm tra:

### 10.1. Kiểm tra số hàng, số cột và ô neo

Với công thức mẫu và đúng snapshot:

- **Ô neo:** `Report!H5`.
- **Vùng tràn:** `Report!H5:K9`.
- **Số hàng:** 5.
- **Số cột:** 4.
- **Khóa đầu/cuối:** O-101 / O-107 trong thứ tự nguồn mẫu.
- **Số 0 thực:** O-103 có `net_vnd=0`, không bị loại bỏ chỉ vì bằng 0.

Khi mảng đã tràn thành công, có thể đặt công thức bên **ngoài vùng tràn** để tham chiếu mảng qua toán tử `#`:

~~~excel
=ROWS(H5#)
~~~

Kỳ vọng **5**. Tương tự:

~~~excel
=COLUMNS(H5#)
~~~

Kỳ vọng **4**.

**Điều kiện:** `H5#` chỉ hữu dụng khi ô H5 thực sự là **ô neo của mảng đã tràn thành công**. Nếu H5 đang `#SPILL!`, các phép tính phụ thuộc chưa thể chứng minh dữ liệu đã sẵn sàng. Không đưa công thức kiểm thử vào `H5:K9` vì chính nó sẽ lại chặn đầu ra.

### 10.2. Kiểm tra doanh thu hai cách

Từ mảng đã tràn, cột thứ tư là `net_vnd`. Bên ngoài vùng tràn:

~~~excel
=SUM(INDEX(H5#,0,4))
~~~

Kỳ vọng **890.000 VND**. Có thể đối chiếu với một công thức trên bảng nguồn:

~~~excel
=SUMIFS(tblOrders[net_vnd],tblOrders[status],"COMPLETED")
~~~

Cũng kỳ vọng **890.000 VND**. Hai công thức dùng cùng nguồn nhưng con đường tổng hợp khác nhau; thêm phép tính tay \(240000+0+350000+120000+180000\) để có **đáp án độc lập**.

Nếu hai kết quả không bằng nhau, kiểm tra vùng mảng đang lọc trạng thái gì, kiểu số tiền, lỗi nguồn, dòng trùng, cách áp bộ lọc và snapshot. Không điều chỉnh công thức để cho ra số “mong muốn” khi chưa giải thích chênh lệch.

### 10.3. Kiểm tra theo cửa hàng

Từ dữ liệu gốc đã chứng nhận:

| Cửa hàng | Đơn COMPLETED | Net (VND) |
|---|---:|---:|
| CH-A | 3 | 420.000 |
| CH-B | 1 | 120.000 |
| CH-C | 1 | 350.000 |
| **Tổng** | **5** | **890.000** |

Không lấy **số hàng có net khác 0** làm số đơn, vì O-103 là đơn hoàn tất có doanh thu 0 hợp lệ. Số lượng dòng đúng phải được xác nhận theo **trạng thái giao dịch**, không theo độ lớn tiền.

## 11. Thiết kế vùng output có thể lớn lên sau refresh

### 11.1. Đừng gắn ghi chú vào nơi mảng có thể mở rộng

Ngày đầu, bộ lọc trả **5** dòng nên vùng H5:K9 đủ chỗ. Ngày sau có thêm đơn `COMPLETED`, kết quả có thể cần **H5:K10**. Nếu người thiết kế đặt dòng tổng, ghi chú hoặc một bảng khác ở hàng 10, công thức có thể chuyển sang `#SPILL!` dù hôm trước vẫn chạy.

Một bố cục bền vững hơn:

~~~text
Sheet Data:
  tblOrders — dữ liệu nguồn dạng Excel Table, có thể cập nhật.

Sheet Report:
  H2: tiêu đề, kỳ, snapshot và thời điểm làm mới.
  H5: ô neo FILTER.
  H5:K...: hành lang kết quả tràn, không đặt ô nhập/tổng tĩnh bên dưới.
  N2: ghi chú, trạng thái refresh, hướng dẫn.
  N5...: KPI hoặc bảng kiểm tra dùng H5# khi mảng đã sẵn sàng.
~~~

Đây là mô tả bố cục, **không phải địa chỉ phải dùng trong mọi workbook**. Quan trọng là có một **khoảng không phát triển** cho vùng tràn hoặc tách output ra sheet chuyên biệt.

### 11.2. Đừng đặt dòng tổng trực tiếp ngay dưới vùng tràn biến động

Nếu hôm nay tổng tại H10 còn hợp lý khi mảng tràn H5:K9, ngày mai danh sách tăng thành 6 dòng, H10 sẽ **chặn kết quả**. Nên:

- Đặt KPI/tổng ở một vùng khác, không nằm trong đường phát triển của mảng.
- Dùng `H5#` để tham chiếu kết quả khi đã tràn, hoặc tính KPI trực tiếp từ `tblOrders` nếu muốn tránh phụ thuộc vào một vùng giao diện.
- Với báo cáo chính thức lớn/được làm mới thường xuyên, cân nhắc dùng **Power Query/Data Model** để quản lý chuyển đổi và tổng hợp thay vì lệ thuộc vị trí tràn trên sheet.

### 11.3. Không xóa dữ liệu để “lấy chỗ” mà không kiểm tra quyền

Một ghi chú trong vùng output có thể là **kết luận điều tra** của người khác. Về kỹ thuật, xóa nó làm hết lỗi; về nghiệp vụ, đó có thể là mất bằng chứng. Quy trình có trách nhiệm là **xác nhận chủ sở hữu, dời nội dung, lưu vết thay đổi**, rồi đối soát lại.

## 12. Kết hợp với UNIQUE, SORT và chuỗi thao tác

Không chỉ `FILTER` mới gặp `#SPILL!`. Ví dụ lấy danh sách cửa hàng duy nhất đã sắp xếp:

~~~excel
=SORT(UNIQUE(tblOrders[store_id]))
~~~

Với bộ mẫu, ba cửa hàng duy nhất theo thứ tự chữ là:

| Hàng kết quả | store_id |
|---|---|
| 1 | CH-A |
| 2 | CH-B |
| 3 | CH-C |

Nếu nhập ở `Report!N5`, nó cần khoảng **N5:N7**; ô N6 đang chứa ghi chú cũng có thể gây `#SPILL!`.

**Một nguyên tắc:** khi các hàm được lồng với nhau, hãy xác định **kích thước của kết quả cuối**. Có thể cần kiểm tra từng bước trên vùng thử trống, nhưng không để nhiều công thức thử ở những vùng tràn **đè lên nhau**.

### 12.1. SORT và FILTER có thể thay thứ tự nhưng không thay tập dữ liệu

Nếu mục tiêu là trình bày giao dịch `COMPLETED` theo số tiền giảm dần, có thể cân nhắc `SORT` trên mảng `FILTER`; nhưng phải ghi rõ **thứ tự hiển thị khác thứ tự nguồn**, và bảo toàn tổng, số dòng. Nếu chỉ cần một danh sách cửa hàng duy nhất thì `UNIQUE` là hợp lý; nếu cần toàn bộ giao dịch thì **không** dùng `UNIQUE` trên cả dòng như một cách chống lỗi tràn hoặc “khử trùng” mà chưa kiểm tra nghiệp vụ.

### 12.2. Khi dùng nhiều spill ranges trên cùng sheet

Vùng `H5:K9` của `FILTER` và `N5:N7` của `SORT(UNIQUE(...))` không giao nhau. Nếu đặt danh sách `UNIQUE` ở `J5`, hai mảng sẽ cần chiếm một số ô cùng khu vực; ít nhất một công thức không thể tràn như dự kiến. Sơ đồ phân khu giúp tránh xung đột không cố ý.

## 13. Ảnh hưởng tới báo cáo Excel và các nền tảng BI

| Nền tảng/cách dùng | Điểm cần quan tâm | Thực hành nên làm |
|---|---|---|
| **Excel báo cáo trực tiếp** | `#SPILL!` có thể chặn toàn bộ danh sách chi tiết | Đặt mảng ngoài Table, dành vùng trống, có kiểm tra số hàng và tổng |
| **Excel Table làm nguồn** | Bảng nguồn có thể tăng thêm dòng, làm spill range lớn lên | Giữ Table cho nguồn, dùng structured references; không đặt công thức tràn trong Table |
| **Power Query** | Truy vấn có thể trả bảng được quản lý theo dữ liệu thay vì phải tràn ra ô | Dùng khi cần quy trình lặp, nhiều dòng, kiểm tra kiểu/khóa và làm mới |
| **Power BI** | Semantic model và measure không được phép phụ thuộc vào một ô Excel đang lỗi mà không có kiểm tra | Ưu tiên nguồn dữ liệu đã chuẩn hóa/đã chứng nhận; kiểm tra row count, totals, snapshot |
| **Tableau / Looker** | Không tự hiểu toán tử spill `#` của Excel như một giao diện dữ liệu chuẩn | Xuất/đọc dữ liệu dưới hợp đồng rõ về cột, khóa, kỳ và quyền; kiểm tra tính đầy đủ |
| **File xuất cho quản lý** | Một vùng bị lỗi có thể bị hiểu nhầm là báo cáo “không có dữ liệu” | Ghi trạng thái refresh, kiểm tra `#SPILL!` trước phát hành, đối soát số liệu |

**Phân biệt:** `#SPILL!` là vấn đề tại **cơ chế đặt đầu ra trên sheet Excel**. Nếu dữ liệu nguồn đã thiếu đơn, sai tiền hoặc trùng khóa, việc giải phóng vùng tràn **không sửa chất lượng dữ liệu**. Ngược lại, một nguồn đúng cũng có thể không thể hiện được vì chướng ngại vật lý trên sheet.

### 13.1. Phiên bản và tương thích

Các hàm mảng động như `FILTER`, `UNIQUE`, `SORT`, `SEQUENCE` cần **phiên bản Excel có hỗ trợ các hàm tương ứng** (ví dụ Microsoft 365 hoặc những bản Excel hiện đại hỗ trợ dynamic arrays). Phiên bản cũ có thể không nhận diện hàm, phát sinh lỗi khác hoặc có hành vi công thức khác.

Nếu workbook dùng cho nhiều máy, hãy ghi rõ **phiên bản Excel tối thiểu**, các hàm cần hỗ trợ và môi trường tính toán. Không quy chụp mọi lỗi trên Excel cũ là `#SPILL!`; trước hết xác nhận công thức có được hỗ trợ không.

## 14. Những cách sửa nhanh dễ gây tác dụng phụ

| Cách làm vội | Vì sao có rủi ro | Cách làm đúng hơn |
|---|---|---|
| Xóa toàn bộ `H5:K9` khi thấy lỗi | Có thể mất ô neo, ghi chú hoặc dữ liệu cần lưu | Xác định và xử lý **đúng ô cản**, giữ chứng cứ trước khi dời |
| Chỉ kiểm tra ô H6 ngay dưới ô neo | Vật cản có thể ở I7, J8 hoặc K9 | Xem **toàn bộ hình chữ nhật** dự kiến |
| Thấy ô trắng, kết luận không bị chiếm | Có thể có `=""`, dấu cách, công thức ẩn | Xem **Formula Bar** và nội dung thực |
| Bỏ gộp toàn sheet | Có thể phá bố cục các phần không liên quan | Bỏ gộp **đúng vùng giao với spill range** |
| Chuyển Table nguồn thành range | Mất lợi ích mở rộng và quản trị bảng nguồn | Giữ Table, dời công thức mảng **ra ngoài Table** |
| Chuyển `FILTER` thành một giá trị duy nhất bằng `@` | Có thể làm mất nhiều dòng hợp lệ | Chỉ trả scalar khi nghiệp vụ thực sự cần |
| Dùng `IFERROR(...,0)` | Che lỗi thành KPI 0 giả | Giữ trạng thái lỗi, giải quyết nguyên nhân trước khi công bố |
| Cắt mảng còn 5 dòng để vừa chỗ | Có thể bỏ bản ghi thứ 6 sau refresh | Thiết kế không gian lớn lên hoặc thay kiến trúc dữ liệu |
| Dời ô neo sang vùng khác nhưng không cập nhật công thức liên quan | `H5#` ở nơi khác có thể không còn đúng | Cập nhật tham chiếu phụ thuộc và đối soát |
| Đặt tiêu đề/tổng ngay dưới danh sách biến động | Sớm muộn sẽ có bản ghi mới chặn output | Dời KPI/ghi chú sang khu vực khác |
| Thấy không có dòng lọc, ghi 0 doanh thu mà không kiểm tra | “Không có dữ liệu phù hợp” khác “doanh thu bằng 0 đã xác nhận” | Dùng trạng thái `NO_MATCH` riêng và chính sách KPI |

## 15. Tiêu chí chấp nhận có thể kiểm thử

Với dữ liệu giả lập mục 4 và các tình huống độc lập được nêu rõ:

| Mã | Thao tác kiểm thử | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Nhập `=SEQUENCE(3,2,10,5)` ở B3 trên vùng trống | Tràn đúng **B3:C5**, các giá trị theo hàng `10/15`, `20/25`, `30/35` |
| **AC-02** | Nhập công thức `FILTER` mẫu vào Report!H5 khi vùng trống | Có đúng **5 dòng × 4 cột**, vùng **H5:K9**, không `#SPILL!` |
| **AC-03** | Ghi `"đã duyệt"` tại Report!I7 trước khi tính FILTER | H5 hiển thị `#SPILL!` do **ô bị chiếm**; xác định I7 là chướng ngại |
| **AC-04** | Thay nội dung I7 bằng công thức `=""` | Dù nhìn trắng, I7 vẫn có công thức và **chặn vùng tràn** |
| **AC-05** | Dời ghi chú khỏi I7 nhưng còn một ô J8 chứa nội dung | Lỗi vẫn còn; xử lý tiếp J8, không kết luận FILTER sai |
| **AC-06** | Gộp I6:J6 trong vùng dự kiến | H5 báo `#SPILL!`; sau khi bỏ gộp đúng vùng và bảo toàn nội dung thì tính lại được |
| **AC-07** | Đưa công thức FILTER trả nhiều dòng vào ô của Excel Table | Không tràn được trong Table; dời ô neo ra ngoài Table và giữ nguồn `tblOrders` |
| **AC-08** | Đặt FILTER cần 5 dòng tại H1048574 | Kết quả vượt hàng 1048576; dời ô neo lên vùng đủ chỗ |
| **AC-09** | Bỏ hết vật cản, kiểm tra `ROWS(H5#)`, `COLUMNS(H5#)` | Kết quả lần lượt **5** và **4** |
| **AC-10** | Đối soát tiền tại vùng tràn và trên bảng nguồn | Tổng đúng **890.000 VND**, gồm O-103 có tiền **0** hợp lệ |
| **AC-11** | Đối soát theo cửa hàng | CH-A **3 đơn/420.000**, CH-B **1/120.000**, CH-C **1/350.000 VND** |
| **AC-12** | Thêm một đơn `COMPLETED` trong bản thử; đặt nội dung vào vùng hàng mới cần tràn | Phát hiện `#SPILL!` mới nếu output bị chặn; dời vật cản và kiểm tra số dòng/tổng cập nhật |
| **AC-13** | Lọc không có đơn và có `if_empty` là chuỗi thông báo | Hiển thị **một ô thông báo**, không tuyên bố kết quả 0 hay tạo `#SPILL!` khi vùng trống |
| **AC-14** | Lọc không có đơn và bỏ đối số `if_empty` | Phân biệt lỗi mảng rỗng (thường `#CALC!`) với `#SPILL!` do không gian |
| **AC-15** | Dùng `SORT(UNIQUE(tblOrders[store_id]))` tại N5 với vùng N5:N7 trống | Danh sách **CH-A, CH-B, CH-C** theo thứ tự, không xung đột H5:K9 |
| **AC-16** | Refresh hoặc xuất báo cáo khi ô neo còn `#SPILL!` | Chặn phát hành đầu ra như “không có giao dịch”; ghi lỗi, snapshot và trạng thái |
| **AC-17** | Dùng tài khoản giới hạn quyền và thử xuất dữ liệu chi tiết | Bản xuất không tiết lộ các đơn/cửa hàng ngoài quyền; không dùng “ẩn hàng” làm lớp bảo mật |
| **AC-18** | Mở lại cùng nguồn, snapshot, công thức và bố cục trống | Số dòng, thứ tự cột, tiền và cờ lỗi tái lập; có thông tin phiên bản và bằng chứng |

Với mỗi AC, lưu **vị trí ô neo, ảnh hoặc phạm vi vùng cản, công thức, bản snapshot, giá trị mong đợi, kết quả thực tế, PASS/FAIL/BLOCKED**. Với AC-03 đến AC-08, `#SPILL!` là **kết quả mong đợi của kiểm thử lỗi**; PASS chỉ khi hệ thống **nhận diện đúng nguyên nhân, sửa có kiểm soát và kiểm chứng sau sửa**.

## 16. Bài tập độc lập: bảng vé dịch vụ bị chặn khi FILTER

**Bài thực hành độc lập**, không cộng với bảng đơn hàng mục 4. Trên sheet `PracticeData`, tạo Table `tblTickets` với đúng bốn cột theo thứ tự `ticket_id`, `branch`, `status`, `revenue_vnd`, mỗi dòng một hồ sơ:

| ticket_id | branch | status | revenue_vnd (VND) |
|---|---|---|---:|
| T-01 | HN | CLOSED | 300.000 |
| T-02 | HCM | OPEN | 200.000 |
| T-03 | HN | CLOSED | **0** |
| T-04 | DN | CLOSED | 120.000 |
| T-05 | HCM | CLOSED | 80.000 |
| T-06 | HN | CANCELLED | 60.000 |
| T-07 | DN | CLOSED | 150.000 |

Trên sheet riêng `PracticeReport`, nhập `FILTER` ở ô **B4**:

~~~excel
=FILTER(
    tblTickets[[ticket_id]:[revenue_vnd]],
    tblTickets[status]="CLOSED",
    "Không có vé đã đóng"
)
~~~

Giả sử ban đầu:

- `PracticeReport!C6` chứa chữ **“nháp”** do người khác nhập.
- `PracticeReport!D7:E7` đang là **vùng gộp** có nhãn trình bày.
- Các ô khác trong vùng dự kiến trống, sheet có đủ chỗ và không nằm trong Excel Table.

**Yêu cầu:**

1. Dự đoán **số hàng, số cột và phạm vi tràn** nếu không có vật cản.
2. Giải thích vì sao Excel báo `#SPILL!`, gồm **hai nguyên nhân đồng thời**. Nếu chỉ dời chữ ở C6, lỗi đã hết chưa?
3. Trình bày các bước xử lý an toàn để giữ ghi chú và nhãn trình bày, không xóa dữ liệu nguồn.
4. Liệt kê các mã `CLOSED`, tính tổng tiền của chúng và giải thích vì sao T-03 bằng 0 vẫn phải giữ.
5. Nếu thêm **T-08, HN, CLOSED, 50.000 VND** vào `tblTickets`, vùng tràn mới là gì, tổng cập nhật là bao nhiêu? Nếu tại B9 có ô chứa ghi chú, sẽ có chuyện gì?
6. Nếu đưa công thức `FILTER` vào một cột tính toán của `tblTickets`, phải đổi cách đặt công thức ra sao? Vì sao chuyển Table về range không phải giải pháp đầu tiên?
7. Viết ít nhất hai tiêu chí kiểm thử: một cho ô có `=""` nằm trong vùng tràn và một cho tình huống vùng giao với merged cells.

### 16.1. Gợi ý tự đối chiếu

- Các dòng `CLOSED` là **T-01, T-03, T-04, T-05, T-07**: tổng **5 dòng × 4 cột**, vùng **B4:E8**.
- **C6** là một ô đang có chữ trong vùng B4:E8. **D7:E7** cũng nằm trong vùng ấy nhưng đã bị gộp. **Cả hai đều chặn** kết quả. Sau khi chỉ dời C6, vẫn phải xử lý vùng gộp.
- Bảo tồn chữ “nháp” và nhãn khỏi merged cells ở nơi không chiếm vùng output, bỏ gộp **đúng D7:E7** hoặc dời ô neo sang vùng khác đủ trống; tính lại và kiểm tra.
- Tổng doanh thu:

\[
300000+0+120000+80000+150000
=\boxed{650000\ \text{VND}}
\]

- Khi có thêm T-08 (CLOSED, 50.000 VND), mảng thành **6 × 4**, vùng **B4:E9**, tổng **700.000 VND**. Nếu `B9` chứa ghi chú trước đó, ô neo sẽ xuất hiện `#SPILL!` cho đến khi dời hoặc giải phóng vật cản.
- Giữ `tblTickets` làm nguồn có cấu trúc; đặt công thức tại `PracticeReport!B4` hoặc ô **ngoài Table** có hành lang tràn. Bỏ gộp và dời ghi chú, không cần xóa nguồn.
- Kiểm thử đạt khi xác định được **ô có công thức `=""` không thật sự trống**, và **vùng gộp không thể nhận nhiều phần tử mảng**, rồi kết quả được đối soát đúng.

## 17. Checklist xử lý #SPILL! trước khi bàn giao workbook BI

- [ ] Ô lỗi có đúng là **ô neo của công thức trả nhiều giá trị** không?
- [ ] Đã đọc **lý do lỗi** từ Excel và ước lượng đủ hàng × cột của vùng tràn?
- [ ] Đã kiểm tra toàn bộ spill range, không chỉ ô ngay dưới ô neo?
- [ ] Có ô chứa ghi chú, giá trị, dấu cách, công thức `=""`, nội dung trong hàng/cột ẩn không?
- [ ] Đã bảo tồn nội dung cần giữ và xử lý **đúng ô cản**, không xóa cả sheet?
- [ ] Có merged cells giao vùng tràn? Đã bỏ gộp đúng chỗ hoặc dời output?
- [ ] Công thức dynamic array có bị đặt **bên trong Excel Table** không? Đã chuyển ra ngoài Table?
- [ ] Ô neo có đủ chỗ tới giới hạn 1.048.576 hàng và cột XFD không?
- [ ] Kích thước mảng có ổn định, không phát sinh từ phép tính ngẫu nhiên/volatile không kiểm soát?
- [ ] Vùng tràn có thể tăng sau refresh? Đã giữ **khoảng trống phát triển** hoặc tách sheet đầu ra?
- [ ] `#SPILL!` có được phân biệt với `#CALC!`, `#N/A`, `NO_MATCH`, `NULL` và số 0 hợp lệ?
- [ ] Không dùng `IFERROR(...,0)` hoặc `@` như cách che lỗi làm mất bản ghi?
- [ ] Kết quả có đúng số dòng, số cột, thứ tự cột và tổng tiền theo đáp án độc lập?
- [ ] Những công thức phụ thuộc `H5#` có được đặt ngoài vùng tràn và cập nhật khi dời ô neo?
- [ ] Dữ liệu nguồn có đúng grain, khóa, trạng thái, snapshot và phạm vi quyền?
- [ ] Trước phát hành, đã kiểm tra không còn `#SPILL!` và lưu bằng chứng, phiên bản, thời điểm refresh?

**Ghi nhớ:** `#SPILL!` là tín hiệu Excel **không thể đặt trọn mảng kết quả tại vị trí đã chọn**. Hãy **xác định hình chữ nhật cần tràn**, phân loại **ô bị chiếm — ô gộp — vị trí không hợp lệ**, sửa tối thiểu với quyền sở hữu rõ, rồi **đối soát số dòng và KPI**. Cách xử lý này giúp bảng tính không chỉ hết thông báo lỗi mà còn đủ tin cậy để sử dụng trong quy trình Business Intelligence.
