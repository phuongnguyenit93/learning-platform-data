# Dùng tham chiếu có cấu trúc để tính giá trị từng dòng trong Excel Table

Trong một bảng tính bán hàng, mỗi dòng có **số lượng**, **đơn giá** và **tỷ lệ giảm giá**. Người lập báo cáo cần tính tiền cho từng dòng, sau đó tổng hợp thành doanh số theo kênh và kỳ. Nếu dùng công thức địa chỉ ô như **=D2*E2**, rồi kéo xuống hàng nghìn dòng, việc chèn thêm dữ liệu, đổi thứ tự cột hoặc quên sao chép công thức có thể khiến báo cáo bị thiếu tiền hoặc tính sai.

**Excel Table** kết hợp với **tham chiếu có cấu trúc (structured references)** cho phép viết công thức theo **tên cột** và **dòng hiện tại**, ví dụ **=[@SoLuong]*[@DonGiaVND]**. Khi bảng được mở rộng đúng cách, Excel có thể tiếp tục áp dụng công thức cho các dòng mới. Đây là một kỹ năng nền tảng trong **Business Intelligence (BI)**: chuẩn hóa cách tính từng giao dịch trước khi tổng hợp bằng bảng tính, PivotTable, Power BI hoặc công cụ phân tích khác.

> **Nguyên tắc:** Phép tính **từng dòng** dùng các trường thuộc **cùng dòng** của một Excel Table; phép tính **toàn bảng** dùng tham chiếu tới **cả cột**. Đừng nhầm hai phạm vi này, và đừng xem khả năng tự điền công thức là bằng chứng dữ liệu đầu vào đã đúng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Chuyển một vùng dữ liệu chuẩn thành **Excel Table**, đặt tên bảng và xác định tên các cột.
2. Phân biệt **[@TenCot]**, **TenBang[TenCot]**, tham chiếu tới phần tiêu đề và hàng tổng.
3. Tạo **calculated columns** để tính tiền gốc, tiền giảm giá và tiền sau giảm giá **cho từng dòng hàng**.
4. Kết hợp tham chiếu có cấu trúc với **IF, AND/OR, ISNUMBER, ROUND** để kiểm tra và tính dữ liệu an toàn.
5. Đối soát **SUM** và **SUBTOTAL**, hiểu tác động của lọc bảng và cách phát hiện dòng công thức bị thiếu.
6. Sử dụng bảng đầu ra làm nguồn cho báo cáo BI mà không nhân doanh thu hoặc che mất lỗi dữ liệu.

## 2. Excel Table khác vùng ô thông thường như thế nào?

Một **vùng ô thông thường** có thể có tiêu đề, màu nền và đường viền nhưng vẫn chỉ là các ô A1:F100. Một **Excel Table** là đối tượng bảng có **tên, cột, vùng dữ liệu và chức năng quản lý hàng**. Table có thể hỗ trợ:

| Khả năng | Giá trị với người xây báo cáo |
|---|---|
| **Tên bảng** | Công thức đọc được theo tên nghiệp vụ, chẳng hạn **tblDonHang**, thay vì chỉ biết **Sheet1!D:D**. |
| **Tên cột** | Công thức dùng **[@SoLuong]** và **[@DonGiaVND]**, giảm phụ thuộc vị trí cột. |
| **Calculated column** | Khi một công thức nhất quán được nhập vào cột, Excel thường đề xuất/tự điền cho cả cột và các dòng bổ sung. |
| **Tự mở rộng vùng** | Thêm dòng hợp lệ liền dưới bảng hoặc thêm bằng Tab có thể mở rộng Table, để các công thức tổng theo tên bảng bao gồm dòng mới. |
| **Lọc và sắp xếp** | Có thể xem riêng nhóm dữ liệu mà các công thức vẫn gắn với đúng trường của từng dòng. |
| **Hàng tổng (Totals Row)** | Có thể dùng các hàm tổng hợp được Table cung cấp, ví dụ **SUBTOTAL** cho những dòng còn hiển thị. |
| **Nguồn cho báo cáo** | Có một tập dữ liệu có tên rõ ràng để tạo PivotTable, biểu đồ hoặc truy vấn Power Query. |

**Table không tự làm sạch dữ liệu.** Nếu cột đơn giá chứa chữ thay vì số, một mã dòng bị lặp hoặc phần trăm giảm giá nhập sai, công thức có cấu trúc vẫn có thể báo lỗi hoặc cho kết quả sai. Cần thiết kế kiểm tra dữ liệu bên cạnh công thức.

### 2.1. Tạo Table từ một bảng dữ liệu

Trong Microsoft Excel:

1. Đảm bảo dữ liệu có **một hàng tiêu đề**: mỗi cột một ý nghĩa, không có ô tiêu đề gộp, không chèn dòng tổng vào giữa tập giao dịch.
2. Chọn một ô trong vùng dữ liệu rồi nhấn **Ctrl+T**, hoặc dùng **Insert → Table**.
3. Xác nhận vùng Excel nhận diện và đánh dấu **My table has headers** (Bảng có tiêu đề), nếu hàng đầu là tên các cột.
4. Vào **Table Design / Thiết kế Bảng**, đặt **Table Name** là **tblDonHang**.
5. Kiểm tra bộ lọc ở hàng tiêu đề, kiểu dữ liệu các cột và việc thêm một dòng mới có nằm **trong Table** hay không.

Tên Table nên có ý nghĩa, không chứa khoảng trắng và không trùng tên bảng hoặc tên tham chiếu khác. Tên cột nên ngắn, ổn định và nhất quán, ví dụ **MaDong**, **SoLuong**, **DonGiaVND**. Excel hỗ trợ nhiều tên cột có dấu hoặc khoảng trắng; bài này dùng tên không dấu để các công thức dễ sao chép và đối chiếu.

**Lưu ý:** Định dạng màu giống Table không đồng nghĩa dữ liệu đã được chuyển thành **đối tượng Table**. Nếu không thấy phần **Table Design** khi chọn một ô thuộc dữ liệu, cần kiểm tra lại.

## 3. Bộ dữ liệu bán hàng giả định

Giả sử có một bảng **tblDonHang** với **một dòng tương ứng một dòng sản phẩm trên đơn bán**. Mỗi đơn có thể chứa nhiều dòng; dữ liệu đã được kiểm tra ở phạm vi ví dụ và tất cả tiền là **VND**, số lượng tính bằng **chiếc**. Các mã kênh **WEB** và **POS** chỉ là mã minh họa.

| MaDong | MaDon | NgayBan | Kenh | MaSP | SoLuong | DonGiaVND | GiamGiaPct |
|---|---|---|---|---|---:|---:|---:|
| D01 | DH001 | 03/11/2026 | WEB | P01 | 2 | 150.000 | 10% |
| D02 | DH001 | 03/11/2026 | WEB | P02 | 1 | 200.000 | 0% |
| D03 | DH002 | 05/11/2026 | POS | P01 | 3 | 150.000 | 5% |
| D04 | DH003 | 08/11/2026 | WEB | P03 | 1 | 350.000 | 20% |
| D05 | DH004 | 10/11/2026 | POS | P02 | 2 | 200.000 | 10% |
| D06 | DH005 | 12/11/2026 | WEB | P04 | 1 | 120.000 | 0% |

Các giá trị là **dữ liệu học tập**, không phải giao dịch thực. **NgayBan** phải là kiểu ngày của Excel, không phải chuỗi văn bản nhìn giống ngày. **GiamGiaPct** được lưu là số phần trăm: nhập **10%** hoặc giá trị số **0,10** rồi định dạng Percentage, **không nhập 10 rồi định dạng thành 10%** khi chưa xác định cách chuyển đổi.

Giả định nghiệp vụ:

- **SoLuong** là số chiếc hợp lệ lớn hơn 0; **DonGiaVND** không âm.
- **GiamGiaPct** nằm từ **0% đến 100%**, áp dụng trực tiếp lên tiền gốc của từng dòng.
- **DonGiaVND** là giá của dòng giao dịch tại thời điểm bán, không tự lấy giá hiện tại trong danh mục để tính lại đơn cũ.
- **TienSauGiamVND = tiền gốc − tiền giảm**, chưa bao gồm thuế, phí giao hàng, hoàn tiền hoặc điều chỉnh kế toán.
- **MaDong** xác định duy nhất một dòng; **MaDon** có thể lặp vì một đơn có nhiều sản phẩm.

Đặt tên Table là **tblDonHang** trước khi thực hành. Sau đó thêm ba cột tính toán: **TienGocVND**, **TienGiamVND**, **TienSauGiamVND**.

## 4. Đọc đúng cú pháp tham chiếu có cấu trúc

Đây là điểm khác biệt quan trọng nhất giữa công thức Excel Table và địa chỉ ô thông thường.

| Cú pháp | Phạm vi dữ liệu được tham chiếu | Dùng khi nào? |
|---|---|---|
| **[@SoLuong]** | Giá trị cột SoLuong của **dòng hiện tại** trong Table. | Tính số tiền từng dòng. |
| **[@[SoLuong]]** | Cũng là SoLuong **của dòng hiện tại**; dạng ngoặc đầy đủ. | Viết theo cú pháp nhất quán hoặc xử lý tên cột phức tạp. |
| **tblDonHang[SoLuong]** | Toàn bộ **các ô dữ liệu** trong cột SoLuong của Table, không gồm tiêu đề/hàng tổng. | SUM, COUNT, SUMIFS hoặc tham chiếu ngoài bảng. |
| **tblDonHang[[#Data],[SoLuong]]** | Phần dữ liệu của cột SoLuong, tương đương phạm vi dữ liệu ở dòng trên. | Khi muốn nêu rõ đặc tả vùng. |
| **tblDonHang[[#Headers],[SoLuong]]** | Ô tiêu đề của cột SoLuong. | Lấy tiêu đề khi thực sự cần, không dùng để cộng tiền. |
| **tblDonHang[[#Totals],[TienSauGiamVND]]** | Ô ở hàng tổng của cột này, **nếu Totals Row được bật**. | Tham chiếu giá trị của hàng tổng. |
| **tblDonHang[[#All],[SoLuong]]** | Tiêu đề, dữ liệu và hàng tổng nếu có. | Các thao tác cần toàn cấu trúc; không dùng bừa trong phép SUM. |

Trong công thức **đang nằm trong dòng dữ liệu của Table**, ký hiệu **@** có nghĩa là **This Row – dòng hiện tại**. Chẳng hạn:

~~~excel
=[@SoLuong]*[@DonGiaVND]
~~~

Khi Excel điền công thức vào dòng D01, nó dùng **2 × 150.000**; ở D03, nó dùng **3 × 150.000**. Công thức hiển thị có thể **giống nhau ở tất cả các dòng** vì mỗi lần Excel tự áp dụng đúng ngữ cảnh dòng.

### 4.1. Cột có khoảng trắng hoặc ký tự đặc biệt

Nếu tiêu đề thực tế là **Số lượng** và **Đơn giá (VND)**, công thức có thể viết:

~~~excel
=[@[Số lượng]]*[@[Đơn giá (VND)]]
~~~

Ngoặc vuông lồng giúp Excel phân biệt **tên cột nguyên văn** với các thành phần cú pháp. Một số dấu đặc biệt trong tiêu đề có quy tắc escape riêng của Excel; nếu công thức khó đọc, nên đặt tiêu đề nhất quán và dùng thao tác chọn ô/cột trong Table để Excel chèn cú pháp đúng.

### 4.2. Phạm vi dòng và phạm vi cả cột không thay thế nhau

So sánh:

~~~excel
=[@SoLuong]*[@DonGiaVND]

=SUM(tblDonHang[SoLuong])
~~~

- Công thức **thứ nhất** tính tiền trên **một dòng hàng**.
- Công thức **thứ hai** trả **tổng số lượng cả Table** trong phạm vi hiện có, không phải số lượng của dòng hiện tại.

Không viết một công thức trả về cả cột vào **calculated column** với kỳ vọng Excel tự hiểu đó là hai trường cùng dòng; ở phiên bản Excel hỗ trợ dynamic arrays, công thức mảng còn có các ràng buộc riêng trong Table. Nếu cần một giá trị cho mỗi dòng, hãy dùng **@** ở mỗi trường đầu vào.

### 4.3. Quy tắc phân cách đối số theo thiết lập Excel

Nhiều bản cài đặt Excel dùng **dấu phẩy (,)** ngăn cách đối số hàm, nhưng một số thiết lập vùng dùng **dấu chấm phẩy (;)**. Ví dụ cùng một công thức:

~~~excel
=ROUND([@SoLuong]*[@DonGiaVND],0)

=ROUND([@SoLuong]*[@DonGiaVND];0)
~~~

Chỉ dùng **một dạng phù hợp với Excel đang chạy**. Các ví dụ tiếp theo dùng **dấu phẩy** và tên hàm Excel tiếng Anh. Việc khác dấu phân cách **không thay đổi logic của structured reference**.

## 5. Tạo ba calculated columns tính tiền từng dòng

### 5.1. Cột TienGocVND – tiền hàng trước giảm

Thêm cột mới ở mép phải Table, đặt tiêu đề **TienGocVND**. Tại ô dữ liệu đầu tiên của cột, nhập:

~~~excel
=[@SoLuong]*[@DonGiaVND]
~~~

Khi Excel nhận diện công thức calculated column, công thức thường được áp dụng xuống những dòng còn lại. Nếu không tự điền, kiểm tra xem cột có bị sửa tay một số ô hoặc tùy chọn tự điền công thức trong Table có bị tắt hay không.

**D01:** 2 chiếc × 150.000 VND/chiếc = **300.000 VND**.

### 5.2. Cột TienGiamVND – số tiền được giảm

Thêm cột **TienGiamVND** và nhập:

~~~excel
=ROUND([@TienGocVND]*[@GiamGiaPct],0)
~~~

**ROUND(...,0)** làm tròn kết quả về **số nguyên VND** theo quy tắc giả định của bài. Trong quy trình thật, đơn vị tiền và chính sách làm tròn phải được xác nhận bởi chủ sở hữu KPI/tài chính; cách làm tròn **từng dòng** có thể khác làm tròn sau khi tổng hợp nếu nguồn có số lẻ.

**D03:** 450.000 × 5% = **22.500 VND**.

### 5.3. Cột TienSauGiamVND – giá trị sau giảm

Thêm cột **TienSauGiamVND** và nhập:

~~~excel
=[@TienGocVND]-[@TienGiamVND]
~~~

**D03:** 450.000 − 22.500 = **427.500 VND**.

Có thể viết trực tiếp:

~~~excel
=ROUND([@SoLuong]*[@DonGiaVND]*(1-[@GiamGiaPct]),0)
~~~

Tuy nhiên, **không được mặc nhiên khẳng định hai cách luôn bằng nhau** nếu dữ liệu có giá trị thập phân và quy tắc làm tròn khác nhau. Bài này dùng **ba cột tách rời** làm ví dụ chuẩn để người đọc thấy và đối soát được **tiền gốc, tiền giảm và số tiền còn lại**.

### 5.4. Kết quả từng dòng cần nhận được

| MaDong | SoLuong | TienGocVND | GiamGiaPct | TienGiamVND | TienSauGiamVND |
|---|---:|---:|---:|---:|---:|
| **D01** | 2 | 300.000 | 10% | 30.000 | **270.000** |
| **D02** | 1 | 200.000 | 0% | 0 | **200.000** |
| **D03** | 3 | 450.000 | 5% | 22.500 | **427.500** |
| **D04** | 1 | 350.000 | 20% | 70.000 | **280.000** |
| **D05** | 2 | 400.000 | 10% | 40.000 | **360.000** |
| **D06** | 1 | 120.000 | 0% | 0 | **120.000** |
| **Tổng** | **10** | **1.820.000** | — | **162.500** | **1.657.500** |

**Đối soát:** 1.820.000 − 162.500 = **1.657.500 VND**.

Trong dữ liệu ví dụ có **6 dòng hàng** nhưng chỉ **5 đơn phân biệt**: DH001 xuất hiện trên D01 và D02. Không dùng tổng số dòng làm **số đơn** khi tính giá trị bình quân/đơn.

## 6. Cột công thức tự áp dụng khi Table có dòng mới

Giả sử sau đó bạn nhập thêm một dòng trực tiếp trong Table:

| MaDong | MaDon | NgayBan | Kenh | MaSP | SoLuong | DonGiaVND | GiamGiaPct |
|---|---|---|---|---|---:|---:|---:|
| **D07** | DH006 | 15/11/2026 | WEB | P05 | 2 | 90.000 | 25% |

Khi đây là **dòng mới của chính Table tblDonHang**, các cột calculated column nhất quán thường tự nhận công thức:

~~~excel
TienGocVND:      =[@SoLuong]*[@DonGiaVND]
TienGiamVND:     =ROUND([@TienGocVND]*[@GiamGiaPct],0)
TienSauGiamVND:  =[@TienGocVND]-[@TienGiamVND]
~~~

Kết quả D07 là **180.000 VND tiền gốc**, **45.000 VND tiền giảm**, **135.000 VND sau giảm**. Tổng mới:

| Tổng sau khi thêm D07 | Giá trị |
|---|---:|
| **Số dòng** | **7** |
| **Tổng số lượng** | **12 chiếc** |
| **Tổng tiền gốc** | **2.000.000 VND** |
| **Tổng tiền giảm** | **207.500 VND** |
| **Tổng tiền sau giảm** | **1.792.500 VND** |

Khả năng mở rộng là một lợi ích lớn nhưng **không tuyệt đối tự động**. Công thức có thể không được áp dụng như mong đợi khi người dùng dán dữ liệu **ngoài phạm vi Table**, thay đổi thiết lập tự điền calculated columns hoặc sửa công thức của từng dòng riêng lẻ. Sau mỗi lần nạp mới, nên **kiểm tra số dòng và số ô công thức đã điền**.

### 6.1. Thử nghiệm bắt buộc sau khi thêm dòng

1. Chọn D07, kiểm tra **Table Design** còn hiện và dòng này thuộc **tblDonHang**.
2. Chọn ô **TienSauGiamVND** tại D07, kiểm tra công thức là tham chiếu **dòng hiện tại**, không phải số gõ tay.
3. So tổng mới với **1.792.500 VND**; nếu tổng vẫn **1.657.500 VND**, có thể dòng mới chưa vào Table hoặc công thức tổng đang tham chiếu phạm vi cố định.
4. Kiểm tra có ô công thức nào khác với mẫu của cả cột (calculated column exceptions) và ghi nhận trường hợp sửa tay được phê duyệt.

## 7. SUM, SUBTOTAL và bộ lọc: hai câu hỏi khác nhau

Tính tiền từng dòng xong, người làm BI thường cần tổng hợp.

### 7.1. Tổng tất cả dòng trong Table

Nhập **ngoài cột tính của Table** tại một ô tổng hợp:

~~~excel
=SUM(tblDonHang[TienSauGiamVND])
~~~

Với **6 dòng ban đầu**, kết quả là **1.657.500 VND**. Nếu thêm D07 đúng vào Table, kết quả tự tính lại thành **1.792.500 VND**. **SUM không tự loại những dòng bị ẩn bằng AutoFilter**; nó tổng tất cả dòng dữ liệu được tham chiếu.

### 7.2. Tổng các dòng còn nhìn thấy sau khi lọc

Nếu người xem chỉ muốn tổng của **các dòng đang hiển thị** sau khi lọc:

~~~excel
=SUBTOTAL(109,tblDonHang[TienSauGiamVND])
~~~

Trong **SUBTOTAL**, mã hàm **109** tính **SUM**, bỏ qua các dòng bị lọc và cả những dòng bị ẩn thủ công theo cách hỗ trợ của Excel. Mã **9** cũng bỏ qua dòng bị lọc nhưng **không bỏ qua các dòng bị ẩn thủ công**; vì thế cần chọn đúng ý nghĩa.

Với **6 dòng ban đầu**, nếu lọc **Kenh = WEB**:

| Cách tính | Kết quả |
|---|---:|
| **SUM(tblDonHang[TienSauGiamVND])** | **1.657.500 VND** – toàn Table. |
| **SUBTOTAL(109,tblDonHang[TienSauGiamVND])** | **870.000 VND** – các dòng WEB đang hiển thị. |
| **Tiền POS**, nếu chỉ xem hai kênh được định nghĩa | **787.500 VND**. |

Đối soát: WEB **270.000 + 200.000 + 280.000 + 120.000 = 870.000 VND**; POS **427.500 + 360.000 = 787.500 VND**; tổng **1.657.500 VND**.

**Hàng tổng (Totals Row)** của Table có thể cung cấp chức năng **Total → Sum** dựa trên cơ chế tổng hợp phù hợp. Hãy kiểm tra công thức thực tế của hàng tổng và ý nghĩa với bộ lọc, thay vì mặc định mọi ô ghi “Tổng” đều bỏ qua dòng ẩn.

### 7.3. Tổng theo một điều kiện không phụ thuộc trạng thái lọc

Khi muốn tổng tiền của **WEB** theo điều kiện rõ ràng, không dựa vào việc người dùng đã lọc bảng hay chưa:

~~~excel
=SUMIFS(tblDonHang[TienSauGiamVND],tblDonHang[Kenh],"WEB")
~~~

Với dữ liệu ban đầu, trả **870.000 VND**, kể cả khi đang hiển thị kênh POS. Dùng **SUMIFS** khi câu hỏi là “WEB đóng góp bao nhiêu?”; dùng **SUBTOTAL** khi câu hỏi là “các dòng đang được hiển thị có tổng bao nhiêu?”.

Trong ví dụ này, tất cả dòng thuộc tháng 11. Nếu có nhiều tháng, cần bổ sung **điều kiện ngày** và xác nhận cột NgayBan thực sự có kiểu Date. Với nhiều điều kiện, tất cả vùng điều kiện trong SUMIFS phải tương thích chiều dài.

### 7.4. Đặt tổng đúng nơi

Không đặt **=SUM(tblDonHang[TienSauGiamVND])** vào **chính cột TienSauGiamVND** của từng dòng để “tạo tổng”: công thức đó tham chiếu cả cột chứa bản thân và có thể dẫn tới **vòng tham chiếu (circular reference)**. Tổng báo cáo nên ở **hàng Totals Row, ô tóm tắt ngoài Table, PivotTable hoặc bảng báo cáo riêng**.

## 8. Kiểm soát kiểu dữ liệu và giá trị không hợp lệ

Excel tính nhanh nhưng rất dễ xuất hiện lỗi lặng lẽ: một người nhập **10** thay vì **10%**, dán **150.000 đ** như text vào cột đơn giá hoặc bỏ trống số lượng. Hãy kiểm soát **đầu vào trước khi tin kết quả của calculated column**.

### 8.1. Kiểm tra ba trường của phép tính

Giả sử thêm cột **KiemTra**. Công thức minh họa:

~~~excel
=IF(
    OR(
        NOT(ISNUMBER([@SoLuong])),
        NOT(ISNUMBER([@DonGiaVND])),
        NOT(ISNUMBER([@GiamGiaPct]))
    ),
    "SAI_KIEU_HOAC_THIEU",
    IF(
        OR(
            [@SoLuong]<=0,
            [@DonGiaVND]<0,
            [@GiamGiaPct]<0,
            [@GiamGiaPct]>1
        ),
        "NGOAI_PHAM_VI",
        "HOP_LE"
    )
)
~~~

**Giải thích:**

- **ISNUMBER** xác nhận Excel đang lưu trường là giá trị số, thay vì text.
- **SoLuong > 0**, **DonGiaVND ≥ 0**, **0 ≤ GiamGiaPct ≤ 1** là những quy tắc được giả định cho bảng bán hàng này.
- Giá trị **10%** được Excel lưu dưới dạng số **0,1** nên hợp lệ; nhập số **10** rồi giữ nguyên sẽ bị đánh dấu **NGOAI_PHAM_VI**.
- Nếu cột có kiểu lỗi Excel như **#VALUE!** ngay từ đầu vào, phép kiểm tra cũng cần được xử lý ở lớp nạp/kiểm tra riêng; không xem công thức trên là bộ kiểm thử đầy đủ cho mọi lỗi Excel.

**Lưu ý về nghiệp vụ:** Nhiều hệ thống có dòng hàng tặng giá 0 hoặc dòng hoàn trả âm. Ví dụ này chấp nhận **đơn giá = 0** nhưng **không** chấp nhận số lượng âm. Nếu nguồn cho phép đổi trả, hoàn tiền hay giá trị âm hợp lệ, nên **xây quy tắc và bảng riêng hoặc có cờ phân loại**, không xóa dấu âm hoặc ép mọi dữ liệu thành bán hàng dương.

### 8.2. Cột tính nên làm gì với dòng không hợp lệ?

Với dữ liệu đã qua kiểm tra, công thức ngắn ở mục 5 là đủ để minh họa. Nếu dữ liệu có thể chưa hợp lệ, có thể dùng:

~~~excel
=IF([@KiemTra]<>"HOP_LE",NA(),[@SoLuong]*[@DonGiaVND])
~~~

Trong trường hợp không hợp lệ, công thức trả **#N/A** để báo rõ rằng dòng **chưa đủ điều kiện tính tiền**. Khi tổng hợp, lỗi này cần được **kiểm tra và xử lý có chủ đích**, không âm thầm cộng số không đầy đủ.

**Không dùng công thức kiểu =IFERROR([@SoLuong]*[@DonGiaVND],0) để biến mọi lỗi thành 0** nếu 0 mang ý nghĩa doanh thu thật bằng không. Làm vậy có thể khiến dashboard **thiếu doanh thu mà không còn dấu vết lỗi**.

Một cách an toàn khi xây quy trình báo cáo là chỉ công bố tổng khi **mọi dòng thuộc phạm vi KPI** đã được giải quyết, hoặc công bố rõ **tổng tạm tính + số dòng/số tiền chưa thể tính**. Với dữ liệu chưa hoàn tất, 0 không đồng nghĩa thiếu.

### 8.3. Dùng Data Validation để giảm lỗi nhập

Có thể đặt **Data → Data Validation** cho:

- **SoLuong:** số nguyên **≥ 1**, nếu sản phẩm được bán theo chiếc; với hàng theo cân, xác định kiểu số thập phân riêng.
- **DonGiaVND:** số **≥ 0**, giới hạn số chữ số và đơn vị phù hợp.
- **GiamGiaPct:** phần trăm từ **0% đến 100%**.
- **NgayBan:** ngày trong khoảng hợp lệ; nên dùng ngày thật, không phải chuỗi bất kỳ.
- **Kenh:** danh sách mã kênh đã chuẩn hóa như WEB, POS.

Data Validation **giúp giảm lỗi nhập thủ công** nhưng không thay thế quy trình kiểm tra dữ liệu được dán từ hệ thống khác, Power Query hay các thao tác thay đổi cấu trúc file. Vẫn phải có kiểm thử sau khi nhận/nạp dữ liệu.

## 9. Kiểm tra khóa dòng và tránh nhân giá trị báo cáo

Trong bảng ví dụ, **MaDon = DH001** xuất hiện hai lần là **hợp lệ** vì đơn có hai dòng. Nhưng **MaDong** được định nghĩa là khóa duy nhất của mỗi dòng hàng: nếu D01 xuất hiện hai lần do nạp lặp, tổng tiền có thể bị cộng thêm **270.000 VND**.

### 9.1. Kiểm tra trùng mã dòng bằng tham chiếu toàn cột

Thêm cột **KiemTraMaDong**:

~~~excel
=IF(COUNTIF(tblDonHang[MaDong],[@MaDong])=1,"DUY_NHAT","TRUNG_HOAC_THIEU")
~~~

Đây là ví dụ kết hợp **hai loại tham chiếu trong cùng một công thức**:

- **tblDonHang[MaDong]** là **toàn bộ cột mã dòng** để COUNTIF tìm các bản giống nhau.
- **[@MaDong]** là **mã của chính dòng đang kiểm tra**.

Với mã dòng rỗng, công thức trên chỉ kiểm tra **tần suất xuất hiện**, không bảo đảm khóa không rỗng. Phiên bản cần thiết khi dữ liệu nhập chưa sạch:

~~~excel
=IF(
    [@MaDong]="",
    "THIEU_MA",
    IF(
        COUNTIF(tblDonHang[MaDong],[@MaDong])=1,
        "DUY_NHAT",
        "TRUNG_MA"
    )
)
~~~

Khi nguồn có nhiều hệ thống, khóa có thể cần **MaNguon + MaDong** thay vì một mã toàn doanh nghiệp. Trong trường hợp đó, phải thay quy tắc duy nhất và công thức kiểm tra bằng một khóa ghép có ý nghĩa, không tự loại các mã trùng chữ giữa hai hệ thống khác nhau.

### 9.2. Không dùng DISTINCT hoặc Remove Duplicates một cách mù quáng

Hai dòng khác nhau có thể có cùng số lượng, đơn giá và tỷ lệ giảm, nhưng là **hai giao dịch thật**. Ngược lại, hai phiên bản của một dòng có thể khác trạng thái hoặc giá, nhưng không nên cộng cả hai vào báo cáo trạng thái hiện tại.

Nếu dữ liệu đến từ nhiều đợt tải, cần quy định **khóa nghiệp vụ, số phiên bản, thời điểm cập nhật và nguyên tắc giữ dòng**, rồi mới khử lặp. **Excel Table không tự bảo đảm tính duy nhất** và không thay thế quy trình tích hợp dữ liệu nguồn.

## 10. Phép tính theo từng dòng và KPI tổng hợp có thể rất khác nhau

### 10.1. Giá thực thu bình quân trên một chiếc

Với 6 dòng ban đầu:

~~~excel
=SUM(tblDonHang[TienSauGiamVND])/SUM(tblDonHang[SoLuong])
~~~

Kết quả: **1.657.500 / 10 = 165.750 VND/chiếc**.

Không lấy **AVERAGE của DonGiaVND** để gọi là giá bán thực thu bình quân theo chiếc: các dòng có **số lượng và giảm giá khác nhau**. Nếu cần đơn giá thực thu của từng dòng:

~~~excel
=IF([@SoLuong]>0,[@TienSauGiamVND]/[@SoLuong],NA())
~~~

Đây là giá trị **từng dòng**; tính bình quân toàn bảng vẫn phải **cộng tổng tiền rồi chia tổng số lượng**, tránh lấy trung bình không trọng số của các dòng khi số lượng khác nhau.

### 10.2. Tỷ lệ giảm giá thực tế toàn tập

~~~excel
=SUM(tblDonHang[TienGiamVND])/SUM(tblDonHang[TienGocVND])
~~~

Kết quả: **162.500 / 1.820.000 ≈ 8,93%**. Đó là tỷ lệ giảm **có trọng số theo số tiền gốc**.

Nếu chỉ lấy:

~~~excel
=AVERAGE(tblDonHang[GiamGiaPct])
~~~

Kết quả là **7,5%** (trung bình sáu tỷ lệ dòng: 10%, 0%, 5%, 20%, 10%, 0%), **khác** với tỷ lệ giảm thực tế theo tổng tiền. Hai phép tính trả lời hai câu hỏi khác nhau; cần đặt tên KPI chính xác.

### 10.3. Giá trị bình quân trên một đơn

Giả sử **MaDon** được xác nhận là khóa đơn duy nhất ở đúng hệ thống và tập dữ liệu đã chọn, **5 đơn** tạo ra 6 dòng. Giá trị tiền hàng bình quân/đơn là:

**1.657.500 / 5 = 331.500 VND/đơn.**

Trong Excel Microsoft 365 có hỗ trợ **UNIQUE** và **FILTER**, có thể đếm mã đơn không rỗng bằng:

~~~excel
=ROWS(UNIQUE(FILTER(tblDonHang[MaDon],tblDonHang[MaDon]<>"")))
~~~

Kết quả **5** cho bảng ví dụ. Các phiên bản Excel không có hàm mảng động cần giải pháp khác, ví dụ PivotTable có **Distinct Count qua Data Model** hoặc truy vấn Power Query/SQL. Nếu mã đơn chỉ duy nhất trong từng nguồn, phải dùng **khóa đơn ghép** trước khi đếm DISTINCT.

**Lưu ý:** Công thức mảng động trên nên đặt ở **ô bên ngoài Table**, nơi có đủ chỗ cho chức năng tính mảng khi cần; không đặt công thức trả về nhiều ô để “spill” bên trong Excel Table.

## 11. Kết hợp tham chiếu của dòng với bảng tra cứu khác

Đôi khi mỗi dòng hàng cần lấy **nhóm sản phẩm** từ một Table danh mục riêng tên **tblSanPham**, gồm **MaSP** và **NhomHang**. Giả sử MaSP trong bảng danh mục được quản lý duy nhất.

Nếu phiên bản Excel hỗ trợ **XLOOKUP**, thêm cột **NhomHang** vào tblDonHang và dùng:

~~~excel
=XLOOKUP(
    [@MaSP],
    tblSanPham[MaSP],
    tblSanPham[NhomHang],
    "CHUA_ANH_XA",
    0
)
~~~

**[@MaSP]** lấy mã của **dòng giao dịch hiện tại**; **tblSanPham[MaSP]** và **tblSanPham[NhomHang]** là **hai cột tương ứng ở bảng tra cứu**. Giá trị **CHUA_ANH_XA** cho biết mã chưa tìm thấy và cần đối chiếu với danh mục; không tự gán vào ngành hàng có thật.

Điều kiện quan trọng:

- **tblSanPham[MaSP]** phải có khóa duy nhất và phạm vi mã tương thích với giao dịch.
- Nếu bảng sản phẩm chứa nhiều **phiên bản lịch sử**, XLOOKUP theo mã đơn lẻ có thể trả không đúng nhóm tại thời điểm bán; cần khóa phiên bản hoặc quy tắc tra theo ngày hiệu lực.
- **XLOOKUP** không có sẵn ở một số phiên bản Excel cũ; khi đó có thể dùng các hàm tra cứu khác hoặc **Power Query Merge** với kiểm soát uniqueness.
- Không lấy **đơn giá hiện tại** trong danh mục để tính lại **tiền của đơn quá khứ**, trừ khi nghiệp vụ chủ động yêu cầu như vậy.

Một phép lookup không tự bảo đảm dữ liệu đúng; cần kiểm tra tỷ lệ **CHUA_ANH_XA** và đối chiếu tổng tiền **trước/sau** khi làm giàu thông tin.

## 12. Khi chỉnh sửa tên cột, kéo công thức hoặc làm mới dữ liệu

### 12.1. Đổi tiêu đề và sắp xếp cột

Công thức tham chiếu theo **tên cột**, giúp dễ hiểu và thường được Excel cập nhật khi bạn đổi tên cột bằng giao diện Table. Tuy vậy, việc đổi tên theo quy ước, dán công thức dạng văn bản hoặc chuyển dữ liệu sang chương trình khác cần được kiểm tra lại.

Khi sắp xếp theo **Kenh** hoặc **NgayBan**, các công thức **[@SoLuong]** và **[@DonGiaVND]** vẫn gắn với dữ liệu của dòng được sắp xếp, thay vì phụ thuộc vào việc mã đơn luôn nằm trên cùng một hàng vật lý. Không dùng vị trí hàng làm khóa giao dịch khi xử lý dữ liệu.

### 12.2. Calculated column exceptions

Nếu người dùng sửa riêng ô TienGocVND của D04 thành **999.999**, trong khi những dòng khác vẫn là **=[@SoLuong]*[@DonGiaVND]**, cột không còn nhất quán. Kết quả báo cáo có thể không phát hiện được chỉ bằng **SUM**, đặc biệt nếu lỗi vô tình bù nhau giữa các dòng.

Quy trình cần:

1. Không sửa công thức tính tiền trực tiếp để “điều chỉnh” một giao dịch; muốn sửa nghiệp vụ phải sửa **nguồn giá/số lượng/tỷ lệ** theo quyền và lịch sử phù hợp.
2. Kiểm tra cảnh báo **inconsistent calculated column formula** nếu Excel hiển thị và xác nhận việc tự điền của cột.
3. Bảo vệ những cột công thức quan trọng bằng quy trình/phân quyền sửa file phù hợp khi có thể.
4. Đối soát một số dòng mẫu và tổng cộng, đặc biệt sau thao tác dán nhiều dòng hoặc thay nguồn.

### 12.3. Nhập dữ liệu bằng Power Query

Nếu dữ liệu lớn hoặc cập nhật định kỳ, có thể dùng **Power Query** để nạp, chuẩn hóa kiểu, chọn phiên bản và kiểm tra dữ liệu trước khi đưa vào Excel Table. Tên Table, phạm vi và cách tải dữ liệu cần được kiểm tra khi refresh; đừng giả định mọi cột tính thủ công đều được giữ đúng nếu quy trình tải **thay thế toàn bộ cấu trúc đầu ra**.

Khi một bảng trở thành nguồn của PivotTable/Power BI, hãy xác nhận **các cột công thức đã được tính, hàng mới đã vào vùng dữ liệu và refresh của công cụ báo cáo đã hoàn tất**. Có thể cần mô hình dữ liệu ở lớp khác nếu dữ liệu vượt nhu cầu/hiệu năng của bảng tính.

## 13. Những lỗi công thức thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách xử lý |
|---|---|---|
| **#VALUE!** tại một dòng | Số lượng hoặc đơn giá được nhập dưới dạng text/giá trị không hợp lệ. | Kiểm tra ISNUMBER, kiểu cột, ký tự tiền tệ; chuẩn hóa dữ liệu đầu vào. |
| **#NAME?** | Tên hàm, tên Table, tên cột sai hoặc khác phiên bản Excel. | Kiểm tra Table Name, tên header và hàm có được hỗ trợ. |
| **#REF!** | Một tham chiếu bị xóa hoặc không còn hợp lệ. | Kiểm tra thay đổi cột/nguồn, khôi phục tham chiếu có chủ đích. |
| **#DIV/0!** | Chia số tiền cho số lượng hoặc số đơn bằng 0. | Kiểm tra mẫu số, trả N/A khi không thể định nghĩa tỷ lệ. |
| **#SPILL!** khi dùng công thức mảng | Công thức cần vùng kết quả, nhưng không có chỗ hoặc đặt ở nơi không cho spill. | Di chuyển phép tính mảng ra ngoài Table; dùng công thức dòng cho calculated column. |
| Dòng mới không có công thức | Dòng ngoài Table hoặc cột có ngoại lệ/thiết lập auto-fill khác. | Kiểm tra vùng Table, calculated column và tự động điền. |
| Tổng không đổi khi thêm D07 | Tổng đang tham chiếu phạm vi ô cố định hoặc D07 ngoài Table. | Dùng tham chiếu cả cột Table; xác nhận dòng đã thuộc Table. |
| Tổng lệch khi lọc | Nhầm **SUM** với **SUBTOTAL** hoặc hiểu nhầm bộ lọc. | Chọn hàm theo mục đích tổng toàn tập hay tổng hiển thị. |
| Giá trị giảm giá quá lớn | Nhập **10** thay vì **10%/0,1**; cột định dạng không đúng. | Kiểm tra giá trị thực, đặt Data Validation 0–1. |
| Tổng tiền đúng nhưng số đơn sai | Dùng COUNT số dòng, một đơn có nhiều dòng. | Đếm **MaDon phân biệt** theo khóa có thẩm quyền. |

**Không xóa các ô báo lỗi hoặc thay toàn bộ bằng 0 để làm báo cáo trông sạch.** Nếu dữ liệu chưa thể tính, cần ghi loại lỗi, số dòng bị ảnh hưởng và điều kiện cho phép công bố.

## 14. Bài thực hành: mở rộng Table và kiểm chứng kết quả

Sử dụng **6 dòng dữ liệu ban đầu ở mục 3**, chưa thêm D07. Bảo đảm Excel đã chuyển vùng dữ liệu thành Table tên **tblDonHang**, các cột SoLuong, DonGiaVND và GiamGiaPct có kiểu số hợp lệ.

**Yêu cầu:**

1. Tạo ba calculated columns **TienGocVND**, **TienGiamVND**, **TienSauGiamVND** bằng tham chiếu có cấu trúc. Ghi công thức chính xác cho mỗi cột.
2. Tính tiền gốc, tiền giảm và tiền sau giảm của **D03**, **D04**. Tính ba tổng của toàn bộ 6 dòng.
3. Ở ô ngoài Table, viết công thức tính **tổng tiền sau giảm của mọi dòng** và **tổng tiền còn hiển thị sau khi lọc Kenh = WEB**. Nêu hai kết quả.
4. Thêm dòng **D07: DH006, 15/11/2026, WEB, P05, SoLuong = 2, DonGiaVND = 90.000, GiamGiaPct = 25%**. Kiểm tra cột calculated column có được áp dụng không. Tính tổng mới của **TienGocVND**, **TienGiamVND**, **TienSauGiamVND** và tổng WEB.
5. Một người nhập **GiamGiaPct = 10** cho D01 vì nghĩ đó là 10%. Hãy cho biết lỗi dữ liệu và cách **kiểm tra/ngăn lỗi**, không sửa bằng cách gán bừa TienGiamVND = 30.000.
6. Giải thích vì sao **COUNT(tblDonHang[MaDon])** hoặc đếm số dòng **không** phải lúc nào cũng là số đơn. Nếu cần doanh thu bình quân trên một đơn trong 6 dòng ban đầu, kết quả đúng là bao nhiêu?

### Đáp án tự đối chiếu

**1. Công thức:**

~~~excel
TienGocVND:      =[@SoLuong]*[@DonGiaVND]
TienGiamVND:     =ROUND([@TienGocVND]*[@GiamGiaPct],0)
TienSauGiamVND:  =[@TienGocVND]-[@TienGiamVND]
~~~

**2. Kết quả dòng và tổng 6 dòng:**

| Đối tượng | TienGocVND | TienGiamVND | TienSauGiamVND |
|---|---:|---:|---:|
| **D03** | **450.000** | **22.500** | **427.500** |
| **D04** | **350.000** | **70.000** | **280.000** |
| **Tổng 6 dòng** | **1.820.000** | **162.500** | **1.657.500** |

**3. Tổng toàn bảng và theo dòng đang hiển thị:**

~~~excel
=SUM(tblDonHang[TienSauGiamVND])

=SUBTOTAL(109,tblDonHang[TienSauGiamVND])
~~~

Tổng toàn bảng ban đầu **1.657.500 VND**. Khi lọc **Kenh = WEB**, SUBTOTAL trả **870.000 VND**. Nếu người dùng thêm điều kiện lọc khác, kết quả SUBTOTAL sẽ thay đổi theo những dòng còn hiển thị.

**4. Sau khi thêm D07 đúng vào Table:**

- D07: **tiền gốc 180.000**, **giảm 45.000**, **sau giảm 135.000 VND**.
- Tổng tiền gốc: **2.000.000 VND**.
- Tổng tiền giảm: **207.500 VND**.
- Tổng tiền sau giảm: **1.792.500 VND**.
- Tổng kênh WEB sau khi thêm D07: **870.000 + 135.000 = 1.005.000 VND**.

**5. D01 bị nhập sai tỷ lệ:** giá trị **10** trong ô dạng số tương ứng **1.000%** nếu được định dạng Percentage, không phải 10%. Công thức tính giảm `300.000 × 10` sẽ ra **3.000.000 VND**, vượt tiền gốc và tạo tiền sau giảm âm. Dùng **Data Validation từ 0 đến 1** và cột **KiemTra** để chặn/đánh dấu giá trị vượt 100%; xác minh lại nguồn trước khi sửa GiamGiaPct thành **10%**.

**6. Số đơn:** DH001 có **hai dòng D01, D02**, nên **6 dòng nhưng 5 đơn phân biệt**. Bình quân tiền hàng sau giảm trên đơn là **1.657.500 / 5 = 331.500 VND/đơn**; cần thống nhất phạm vi khóa MaDon. Nếu mỗi đơn có nhiều dòng, COUNT số dòng sẽ làm mẫu số quá lớn và kéo bình quân xuống sai.

### Tự kiểm tra thêm

Thử tạo một bản sao dữ liệu có **D03 bị lặp MaDong** nhưng khác thời gian cập nhật. Hãy đề xuất cách phát hiện bằng **COUNTIF** và giải thích vì sao không được cộng cả hai dòng vào tổng hiện hành trước khi biết phiên bản nào có thẩm quyền. Sau khi bỏ một bản lặp theo **quy tắc nguồn đã xác nhận**, kiểm tra lại các tổng; không tự dùng **Remove Duplicates** trên mọi cột để quyết định.

## 15. Checklist trước khi dùng Excel Table làm nguồn báo cáo BI

- [ ] Dữ liệu đã là **Excel Table thực sự**, có Table Name rõ và hàng tiêu đề duy nhất.
- [ ] Một dòng tương ứng **một đối tượng/giao dịch ở độ hạt đã định nghĩa**, có khóa xác định.
- [ ] Các trường số/tiền/phần trăm/ngày có **kiểu và đơn vị đúng**, không chỉ định dạng nhìn giống.
- [ ] Công thức từng dòng dùng **[@TenCot]**; phép tổng dùng **TenBang[TenCot]** đúng phạm vi.
- [ ] Các calculated columns nhất quán; dòng mới trong Table nhận đủ công thức.
- [ ] Quy tắc giảm giá, thuế, phí, hoàn trả và làm tròn có chủ sở hữu và được xác nhận trước khi tính KPI thật.
- [ ] Có kiểm tra dữ liệu trống, sai kiểu, giá trị vượt phạm vi, trùng mã dòng và ánh xạ danh mục.
- [ ] Không dùng **IFERROR(...,0)** để che các dòng bị lỗi chất lượng.
- [ ] Phân biệt **SUM** cho toàn bảng với **SUBTOTAL** cho các dòng hiển thị khi lọc.
- [ ] Đối soát **tiền gốc − tiền giảm = tiền sau giảm**, số dòng, số lượng, số đơn phân biệt và các tổng theo kênh.
- [ ] Thao tác dán dữ liệu, thêm hàng, đổi tên cột, refresh Power Query hoặc tạo PivotTable đều được kiểm tra bằng bộ dữ liệu mẫu.
- [ ] Khi làm báo cáo, hiển thị đúng **tên KPI, thời kỳ, đơn vị VND, trạng thái dữ liệu và phạm vi bộ lọc**.

**Kết luận:** Tham chiếu có cấu trúc biến các công thức Excel từ dạng phụ thuộc vị trí ô thành dạng **gắn với ý nghĩa của trường dữ liệu và dòng hiện tại**. Với Excel Table, người làm BI có thể tính từng dòng dễ đọc hơn, mở rộng bảng thuận tiện và tổng hợp theo nguồn có tên ổn định. Giá trị thực sự chỉ có khi kết hợp **cú pháp đúng, dữ liệu đầu vào hợp lệ, công thức nhất quán và đối soát rõ ràng** — để số liệu trong Excel tiếp tục đáng tin khi được đưa vào bảng điều khiển và báo cáo kinh doanh.
