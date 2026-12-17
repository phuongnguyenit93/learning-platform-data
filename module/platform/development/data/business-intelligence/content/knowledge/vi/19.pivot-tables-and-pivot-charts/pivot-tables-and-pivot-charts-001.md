# Chuẩn bị bảng nguồn một dòng tiêu đề và một mức chi tiết cho PivotTable

## 1. Vì sao phải chuẩn bị bảng nguồn trước khi tạo PivotTable?

**PivotTable** là công cụ tổng hợp và khám phá dữ liệu của Excel. Từ một bảng bán hàng, người dùng có thể kéo **Cửa hàng** vào Rows, **Tháng** vào Columns, **Doanh thu** vào Values và lọc **Trạng thái đơn** để có bảng kết quả chỉ sau vài thao tác. PivotChart giúp trình bày kết quả đó thành biểu đồ và khám phá theo bộ lọc.

Tuy nhiên, PivotTable **không tự sửa được cấu trúc nguồn sai**. Một bảng có tiêu đề hai hàng, các ô gộp, dòng “Tổng cộng” nằm trong dữ liệu, số tiền lưu dạng text hoặc nhiều mức chi tiết bị trộn có thể khiến Excel:

- Không nhận diện đúng tên trường hoặc yêu cầu sửa tiêu đề.
- Nhóm theo ngày/tháng không đúng vì cột ngày thực chất là chuỗi.
- **Cộng trùng doanh thu** vì dòng chi tiết và dòng tổng cùng xuất hiện.
- Đếm **số dòng hàng** nhưng đặt nhãn thành **số đơn**.
- Lấy Average không trọng số của các tỷ lệ, dẫn đến KPI tổng sai.
- Không cập nhật số mới vì phạm vi nguồn không mở rộng hoặc PivotTable chưa Refresh.

Vì vậy, trước khi kéo trường vào PivotTable, cần chuẩn bị nguồn theo hai nguyên tắc cốt lõi:

> **Một dòng tiêu đề rõ ràng, duy nhất** và **mọi dòng dữ liệu cùng một mức chi tiết (grain)**.

Bài học thuộc chương **PivotTable và PivotChart**, trong module **BUSINESS_INTELLIGENCE**. Nội dung hướng tới xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, kiểm tra và cập nhật dữ liệu với **Excel**, đồng thời tạo nền tảng dùng chung cho **Power BI, Tableau hoặc Looker**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện bảng nguồn **dạng chữ nhật** phù hợp với PivotTable: một hàng tiêu đề, một trường trên mỗi cột và một quan sát trên mỗi dòng.
2. Xác định **grain**, khóa nghiệp vụ, khóa dòng và sự khác biệt giữa dòng giao dịch, đơn hàng và dữ liệu tổng hợp.
3. Sửa bảng nguồn có **ô gộp, tiêu đề nhiều tầng, dòng tổng, cột tháng trải ngang, hàng trống hoặc kiểu dữ liệu lẫn lộn**.
4. Chuyển nguồn thành **Excel Table**, kiểm tra kiểu dữ liệu và thiết lập cột kỳ báo cáo.
5. Dựng PivotTable doanh thu theo cửa hàng–tháng từ nguồn đã chuẩn hóa; phân biệt **Sum, Count và Distinct Count**.
6. Đối soát số dòng, doanh thu và số đơn với dữ liệu gốc; kiểm soát trạng thái, kỳ chưa chốt và dữ liệu đến muộn.
7. Chuẩn bị nguồn để **Refresh** an toàn và tiếp tục phân tích bằng PivotChart hoặc các công cụ BI khác.

## 2. Một bảng nguồn “đúng chuẩn” trông như thế nào?

Một bảng dùng cho PivotTable thường cần cấu trúc:

| MaDong | MaDon | NgayThanhToan | CuaHang | MaSP | SoLuong | GiaDonViVND | GiamGiaVND | TrangThai | GiaTriDongVND |
|---|---|---|---|---|---:|---:|---:|---|---:|
| L01 | O101 | 2026-10-03 | HN01 | SP01 | 2 | 150.000 | 0 | PAID | 300.000 |
| L02 | O101 | 2026-10-03 | HN01 | SP02 | 1 | 200.000 | 20.000 | PAID | 180.000 |
| L03 | O102 | 2026-10-05 | HN01 | SP01 | 1 | 150.000 | 0 | PAID | 150.000 |

Trong đó:

- **Hàng đầu tiên** chứa tên các cột, mỗi tên thuộc một ô riêng.
- **Các hàng bên dưới** đều mô tả **một dòng hàng của đơn**.
- **Mỗi cột** chỉ biểu diễn một thuộc tính/đại lượng nhất quán: không trộn ngày với ghi chú, không trộn VND với triệu VND.
- **MaDong** là định danh của mỗi dòng hàng và cần duy nhất trong tập này.
- **MaDon** có thể lặp vì một đơn có nhiều dòng sản phẩm.
- **NgayThanhToan** là ngày Excel thực, được định dạng để hiển thị như 2026-10-03.
- **GiaTriDongVND** được tính từ dữ kiện cùng dòng: SoLuong × GiaDonViVND − GiamGiaVND.
- Không có hàng ghi **“Tổng cộng”** nằm lẫn trong tập dữ liệu.

### 2.1. Ba nguyên tắc không được bỏ qua

**Nguyên tắc 1 — Một dòng tiêu đề.** Chỉ một hàng trong vùng dữ liệu là tiêu đề thực sự. Các dòng banner, tên báo cáo, ghi chú và thời điểm cập nhật phải nằm ngoài nguồn dùng cho PivotTable hoặc trong nơi lưu metadata riêng.

**Nguyên tắc 2 — Một mức chi tiết.** Mỗi dòng phải có **cùng ý nghĩa**: một đơn, một dòng đơn, một lượt truy cập hoặc một sản phẩm–tháng. Không trộn các đơn chi tiết với hàng tổng tháng.

**Nguyên tắc 3 — Một trường một cột.** Cửa hàng, ngày, mã sản phẩm, trạng thái, số lượng và giá trị tiền nên là các cột riêng. Không gộp thành chuỗi “HN01 | 03/10/2026 | SP01” nếu sau đó cần lọc từng thuộc tính.

## 3. Phân biệt một hàng tiêu đề với bảng trình bày nhiều tầng

### 3.1. Cấu trúc cần tránh

Một báo cáo thường được người dùng thiết kế để **đọc hoặc in**, như sau:

~~~text
                    BÁO CÁO BÁN HÀNG QUÝ IV
                           Đơn vị: VND

                    THÁNG 10          THÁNG 11
Cửa hàng          Doanh thu | Đơn   Doanh thu | Đơn
HN01                 ...       ...       ...      ...
DN01                 ...       ...       ...      ...
TỔNG CỘNG            ...       ...       ...      ...
~~~

Bảng này dễ nhìn với người nhưng khó dùng làm **nguồn dữ liệu** vì:

- Có **tiêu đề báo cáo và dòng đơn vị** không phải bản ghi.
- Có **hai tầng header**: tên tháng và tên chỉ số.
- Có thể chứa **merged cells** để trải tên tháng qua nhiều cột.
- Có hàng **TỔNG CỘNG**.
- Tên cột “Doanh thu” và “Đơn” có thể lặp nhiều lần.

Khi đưa trực tiếp vào PivotTable, Excel không biết **tháng** là một thuộc tính của dòng hay một phần của tên cột; tổng cũng có thể bị tính thêm một lần.

### 3.2. Cấu trúc nguồn tốt hơn

Chuyển thành:

| CuaHang | Ky | DoanhThuVND | SoDon |
|---|---|---:|---:|
| HN01 | 2026-10 | 730.000 | 3 |
| DN01 | 2026-10 | 1.160.000 | 3 |
| HN01 | 2026-11 | 300.000 | 1 |
| DN01 | 2026-11 | 200.000 | 1 |

Bảng này có **một hàng tiêu đề** và một dòng cho **một cửa hàng × một tháng**. Nó là **bảng tổng hợp**, khác với bảng giao dịch theo dòng sản phẩm ở mục 2. Chỉ dùng bảng này nếu đúng mục đích phân tích và dữ liệu đã được tổng hợp/đối soát từ nguồn chi tiết.

Không dùng bảng tổng hợp cửa hàng–tháng để phân tích **theo sản phẩm** vì bảng đó đã mất chiều sản phẩm. Không tạo một PivotTable rồi cố kéo một trường **MaSP** không tồn tại để suy ra số liệu sản phẩm.

## 4. “Một mức chi tiết” nghĩa là gì?

**Mức chi tiết (grain)** trả lời: **Một dòng đại diện cho một đối tượng/sự kiện nào tại thời điểm nào?**

| Loại bảng | Một dòng biểu diễn | Khóa thường cần | Có thể cộng/đếm trực tiếp điều gì? |
|---|---|---|---|
| **Đơn hàng** | Một đơn ở trạng thái được xác định | MaDon | Cộng giá trị đơn, đếm dòng = đếm đơn nếu không trùng. |
| **Dòng hàng** | Một dòng sản phẩm thuộc một đơn | MaDong hoặc MaDon + SoDong | Cộng tiền dòng; đếm dòng **không đồng nghĩa** đếm đơn. |
| **Giao dịch thanh toán** | Một lần ghi nhận thanh toán | MaGiaoDich | Cộng khoản thu theo quy tắc; một đơn có thể có nhiều lần thanh toán. |
| **Sản phẩm–tháng** | Một mã sản phẩm trong một kỳ tháng | MaSP + Ky | Cộng doanh thu đã tổng hợp, không suy số đơn nếu thiếu chỉ số. |
| **Cửa hàng–tháng** | Một cửa hàng trong một kỳ tháng | CuaHang + Ky | Cộng doanh thu và số đơn đã được chuẩn hóa; không tính lại chi tiết không có trong bảng. |
| **Bảng chiều cửa hàng** | Một cửa hàng hiện tại hoặc một phiên bản lịch sử | Khóa cửa hàng/phiên bản | Dùng phân nhóm/lọc; không mặc nhiên là bảng giao dịch cộng tiền. |

**Một mức chi tiết không có nghĩa một mã đơn chỉ được xuất hiện một lần.** Ở bảng **dòng hàng**, O101 có hai dòng sản phẩm là hợp lệ. Điều bắt buộc là **mỗi dòng có một khóa dòng duy nhất** và tất cả dòng cùng tuân thủ một quy tắc.

### 4.1. Minh họa lỗi đếm đơn

Nếu O101 có hai dòng:

| MaDong | MaDon | GiaTriDongVND |
|---|---|---:|
| L01 | O101 | 300.000 |
| L02 | O101 | 180.000 |

Tổng giá trị đơn O101 là **480.000 VND** nếu hai dòng đã phân bổ đủ tiền đơn. Nhưng:

- **Count of MaDong = 2** → hai dòng hàng.
- **Distinct Count of MaDon = 1** → một đơn.
- Nếu dùng **Count of MaDon**, nhiều PivotTable thường đếm **2 ô MaDon không trống**, **không phải một đơn duy nhất**.
- **Sum of GiaTriDongVND = 480.000 VND** → tổng tiền dòng hàng.

Nếu bảng có thêm cột **GiaTriDonVND = 480.000** lặp trên **cả hai dòng**, **Sum of GiaTriDonVND = 960.000** sẽ sai. Đây là lỗi **nhân dòng do dùng số đo cấp đơn ở bảng cấp dòng hàng**, không phải lỗi tính toán của PivotTable.

### 4.2. Cùng một nguồn, nhiều phép tổng hợp

Trước khi tạo PivotTable, ghi rõ:

- **Số dòng hàng** = Count của MaDong.
- **Số đơn** = Distinct Count của MaDon trong tập đơn đủ điều kiện.
- **Số lượng bán** = Sum của SoLuong.
- **Doanh thu thuần vận hành** = Sum của GiaTriDongVND trên tập bản ghi đủ điều kiện, **nếu** mỗi dòng tiền đã được xác nhận và cộng được.
- **AOV** = Tổng tiền hợp lệ / Số đơn duy nhất; **không** lấy Average của GiaTriDongVND và gọi là AOV.

Không mặc định dữ liệu cấp dòng hàng nào cũng cộng lại bằng giá trị đơn: phí vận chuyển, hoàn hàng, giảm giá toàn đơn và quy đổi ngoại tệ có thể cần quy tắc phân bổ riêng.

## 5. Tình huống xuyên suốt: dữ liệu 12 dòng hàng

Giả sử bộ phận bán hàng quản lý 12 dòng hàng thuộc các đơn từ **tháng 10 đến tháng 11 năm 2026**. Đây là **dữ liệu thực hành giả định**, không phải dữ liệu doanh nghiệp thật.

Quy ước nghiệp vụ của ví dụ:

1. Mỗi dòng có một **MaDong duy nhất**, cùng mức chi tiết **một dòng sản phẩm trong đơn**.
2. Một **MaDon** có thể gồm nhiều MaDong, nhưng trong bộ dữ liệu minh họa tất cả dòng cùng đơn thuộc **cùng cửa hàng, cùng kỳ và trạng thái hiện hành**.
3. **TrangThai = PAID** là đủ điều kiện cho phép tính doanh thu thuần vận hành trong bài; **CANCELLED** và **REFUNDED** được lưu để kiểm tra nhưng **không** cộng vào doanh thu này.
4. **GiaDonViVND** là đơn giá gốc trên một sản phẩm; **GiamGiaVND** là giảm giá **của toàn dòng**, không phải giảm giá trên từng sản phẩm.
5. **GiaTriDongVND = SoLuong × GiaDonViVND − GiamGiaVND** được tính ngay cả cho dòng không PAID để dễ kiểm tra nguồn; phép lọc trạng thái quyết định có đưa vào KPI hay không.
6. **NgayThanhToan** trong ví dụ là ngày sự kiện báo cáo đã được quy định, lưu dưới dạng **Date của Excel**, không phải chuỗi; với đơn chưa thanh toán/đã hủy cần xem đây là ngày tham chiếu được hệ thống giả định cung cấp để thử lọc, **không dùng nó để khẳng định ngày nhận tiền thực tế**.
7. Dữ liệu tháng 10 và 11 trong ví dụ **đã chốt đủ cho mục đích bài học**, múi giờ báo cáo **Asia/Ho_Chi_Minh**.

### 5.1. Bảng gốc đưa vào trang DonHang

Hàng 1 chứa tiêu đề. Từ hàng **2 đến 13** là 12 dòng dữ liệu. **Cột J** có thể nhập công thức ở mục 5.2.

| Hàng | A: MaDong | B: MaDon | C: Ngay | D: CuaHang | E: MaSP | F: SoLuong | G: DonGiaVND | H: GiamGiaVND | I: TrangThai | J: GiaTriDongVND |
|---:|---|---|---|---|---|---:|---:|---:|---|---:|
| 2 | L01 | O101 | 2026-10-03 | HN01 | SP01 | 2 | 150.000 | 0 | PAID | 300.000 |
| 3 | L02 | O101 | 2026-10-03 | HN01 | SP02 | 1 | 200.000 | 20.000 | PAID | 180.000 |
| 4 | L03 | O102 | 2026-10-05 | HN01 | SP01 | 1 | 150.000 | 0 | PAID | 150.000 |
| 5 | L04 | O103 | 2026-10-08 | DN01 | SP03 | 3 | 100.000 | 30.000 | PAID | 270.000 |
| 6 | L05 | O104 | 2026-10-12 | DN01 | SP02 | 2 | 200.000 | 0 | PAID | 400.000 |
| 7 | L06 | O105 | 2026-10-14 | HN01 | SP03 | 1 | 100.000 | 0 | PAID | 100.000 |
| 8 | L07 | O106 | 2026-10-17 | DN01 | SP01 | 2 | 150.000 | 10.000 | PAID | 290.000 |
| 9 | L08 | O106 | 2026-10-17 | DN01 | SP02 | 1 | 200.000 | 0 | PAID | 200.000 |
| 10 | L09 | O107 | 2026-10-20 | HN01 | SP02 | 1 | 200.000 | 0 | CANCELLED | 200.000 |
| 11 | L10 | O108 | 2026-11-02 | HN01 | SP01 | 2 | 150.000 | 0 | PAID | 300.000 |
| 12 | L11 | O109 | 2026-11-05 | DN01 | SP03 | 2 | 100.000 | 0 | PAID | 200.000 |
| 13 | L12 | O110 | 2026-11-06 | DN01 | SP02 | 1 | 200.000 | 0 | REFUNDED | 200.000 |

Không nhập dấu **chấm phân cách hàng nghìn** trực tiếp thành chuỗi text nếu Excel không nhận dạng là số theo locale. Ví dụ ô G2 phải chứa **số 150000**, còn dấu chấm chỉ là định dạng hiển thị. Tương tự, ngày trong cột C phải là **ngày Excel thực**; hình thức hiển thị yyyy-mm-dd không đủ để chứng minh kiểu Date.

### 5.2. Công thức tạo số tiền dòng

Trong **J2**:

~~~excel
=F2*G2-H2
~~~

Sao chép công thức xuống **J13**. Ví dụ:

- L01: **2 × 150.000 − 0 = 300.000 VND**.
- L02: **1 × 200.000 − 20.000 = 180.000 VND**.
- L04: **3 × 100.000 − 30.000 = 270.000 VND**.
- L07: **2 × 150.000 − 10.000 = 290.000 VND**.

Cần xác minh **SoLuong**, **DonGiaVND**, **GiamGiaVND** đều là số hợp lệ, không tự thay NULL thành 0 nếu thiếu. Tùy nghiệp vụ, giá trị âm hoặc giảm giá lớn hơn giá gốc cần được ghi ngoại lệ trước khi công bố.

### 5.3. Thêm cột K: KyThang

Ở **K1**, đặt tên **KyThang**. Tại **K2**:

~~~excel
=DATE(YEAR(C2);MONTH(C2);1)
~~~

Sao chép xuống K13, định dạng ngày theo **yyyy-mm**. Các dòng ngày tháng 10 sẽ có **ngày thực 01/10/2026**, các dòng tháng 11 có **01/11/2026**.

Có thể dùng chức năng **Group** trực tiếp trên trường ngày trong PivotTable, nhưng cột **KyThang** được chuẩn hóa giúp kiểm soát quy tắc thời gian và tái sử dụng khi đối soát. Việc Group có thể thất bại nếu cột nguồn có text, ô trống hoặc giá trị không phải ngày.

**Không gộp doanh thu tháng theo một trường ngày chưa rõ ngữ nghĩa:** ngày tạo đơn, thanh toán, giao hoàn tất và hoàn tiền có thể dẫn tới số kỳ khác nhau. Trong bài, đã chọn trường ngày báo cáo theo quy ước ở đầu ví dụ.

## 6. Kiểm tra chất lượng trước khi đưa vào PivotTable

Một bảng nguồn “trông sạch” không đồng nghĩa đáp ứng hợp đồng dữ liệu. Cần kiểm tra các lớp sau:

| Kiểm tra | Yêu cầu ở ví dụ | Vì sao quan trọng |
|---|---|---|
| **Header** | Một hàng, tên trường không trống và không trùng. | PivotTable cần nhận dạng trường rõ. |
| **Số dòng** | 12 dòng dữ liệu, không gồm dòng tiêu đề. | Phát hiện sót/nhân dòng. |
| **Khóa dòng** | 12 MaDong khác nhau, không NULL. | Đảm bảo một dòng hàng chỉ được tính một lần. |
| **Khóa đơn** | O101/O106 lặp hợp lệ; không coi MaDon là khóa dòng. | Tránh xóa nhầm những dòng hàng cùng đơn. |
| **Trạng thái** | PAID, CANCELLED, REFUNDED theo danh mục. | Lọc đúng tập được phép tính doanh thu. |
| **Ngày** | Date hợp lệ, kỳ tháng nhất quán. | Group/Filter không sai. |
| **Số lượng và tiền** | Kiểu số; VND; giảm giá thuộc đúng dòng. | Sum phải đúng đơn vị và ngữ nghĩa. |
| **Tính toán** | J = F×G−H, không có lỗi công thức. | Phát hiện nguồn không khớp. |
| **Độ đầy đủ** | Kỳ đã chốt; dữ liệu nguồn và các cửa hàng kỳ vọng đầy đủ. | Không nhầm thiếu dữ liệu với 0 doanh thu. |
| **Quyền** | Chỉ chứa và hiển thị dữ liệu trong phạm vi được phép. | Không làm lộ dữ liệu qua Pivot/filter/export. |

### 6.1. Phát hiện khóa MaDong trùng

Tại một cột kiểm soát ngoài bảng, có thể dùng:

~~~excel
=COUNTIF($A$2:$A$13;A2)
~~~

Kết quả kỳ vọng **1** tại mọi dòng. Nếu có dòng trả **2**, kiểm tra nguồn trước khi xóa: có thể bản ghi nạp trùng, hoặc MaDong chỉ duy nhất trong một hệ thống cửa hàng và cần bổ sung **nguồn/cửa hàng** vào khóa.

Với Excel hỗ trợ hàm động, có thể xem số khóa khác nhau bằng **ROWS(UNIQUE(...))**, nhưng phải kiểm soát ô trống và phiên bản Excel. Kiểm tra cấp dòng không nên dùng **COUNTIF(MaDon)=1**, vì O101/O106 hợp lệ có hai dòng.

### 6.2. Phát hiện số lưu dạng text

Ví dụ ở G2:

~~~excel
=ISNUMBER(G2)
~~~

TRUE là kiểu số theo Excel; FALSE cho thấy cần xem lại giá trị. Một ô có **150.000** hiển thị đẹp nhưng thực chất là chuỗi **"150.000 đ"** có thể khiến SUM bỏ qua hoặc công thức lỗi.

Nên dùng **Power Query** hoặc thao tác chuyển kiểu có kiểm soát, xác định đúng dấu thập phân/ngăn cách hàng nghìn theo locale. Không dùng Find/Replace ký tự dấu chấm bừa bãi với nguồn có đơn vị khác.

### 6.3. Kiểm tra tính hợp lệ của ngày

Tại L2, nếu cần kiểm tra ngày:

~~~excel
=AND(ISNUMBER(C2);C2>=DATE(2026;10;1);C2<DATE(2026;12;1))
~~~

Điều kiện ngày trên chỉ kiểm tra **phạm vi tháng của ví dụ**, không phải quy tắc cho mọi năm. Excel lưu ngày dưới dạng số seri; vì vậy ISNUMBER thường TRUE với ngày hợp lệ, nhưng dữ liệu số bất kỳ vẫn có thể bị định dạng thành ngày. Cần kết hợp kiểm tra nghiệp vụ, miền giá trị và nguồn.

### 6.4. Kiểm tra trạng thái và dữ liệu thiếu

Một trường rỗng không nên bị tự hiểu là “PAID”, “đơn không bán được” hoặc “0”. Nếu cột I có trạng thái ngoài danh mục, cần đưa vào danh sách **chưa phân loại**, không mặc định đưa vào phần doanh thu hợp lệ.

Phân biệt:

- **0 VND có thật**: dòng đã đủ dữ liệu, quy tắc nghiệp vụ cho phép giá trị bằng 0.
- **NULL/ô trống**: chưa biết hoặc chưa nhận.
- **Không đủ kỳ**: mới nhận một phần giao dịch, không thể coi tổng là chốt.
- **Lỗi refresh**: PivotTable có thể vẫn còn dữ liệu cache cũ dù truy vấn mới thất bại.

## 7. Những lỗi cấu trúc hay gặp và cách chuẩn hóa

### 7.1. Merged cells: ô gộp ở cột cửa hàng

Nguồn trình bày có thể gộp ô **HN01** qua năm dòng và chỉ hiện tên ở hàng đầu. Khi bỏ gộp, nhiều hàng trong cột cửa hàng trở thành trống. PivotTable sẽ tạo nhóm **(blank)** hoặc làm các dòng không gắn được cửa hàng.

**Cách làm an toàn:**

1. Tạo bản làm việc từ dữ liệu gốc, không phá chứng cứ nguồn.
2. Bỏ gộp ô trong vùng dữ liệu.
3. Nếu nghiệp vụ xác nhận **mỗi dòng rỗng kế tiếp thuộc cùng cửa hàng ở trên**, dùng **Fill Down** trong Power Query hoặc điền giá trị xuống đúng tập.
4. Kiểm tra không có dòng **Tổng cửa hàng** nằm trong phạm vi fill.
5. Đối soát số dòng, mã đơn và số tiền trước/sau.

**Không tự Fill Down** cột mã đơn nếu dòng trống có nghĩa **một đơn mới chưa có mã**; điều đó tạo khóa giả.

### 7.2. Header hai tầng và các cột tháng trải ngang

Nguồn:

~~~text
MaSP | Tháng 10       | Tháng 11
     | Doanh thu | Đơn | Doanh thu | Đơn
SP01 |     ...   | ... |     ...   | ...
~~~

có hai tầng tiêu đề và nhiều cột có cùng nhãn “Doanh thu”. Để dùng PivotTable bền vững, chuyển thành một trong hai cấu trúc:

**Cấu trúc A — mức sản phẩm × tháng:**

| MaSP | KyThang | DoanhThuVND | SoDon |
|---|---|---:|---:|
| SP01 | 2026-10 | ... | ... |
| SP01 | 2026-11 | ... | ... |

**Cấu trúc B — mức dòng giao dịch:** mỗi dòng là một đơn/dòng hàng, **KyThang** là một cột, không có các cột tên “Tháng 10”, “Tháng 11”.

Có thể dùng **Power Query → Unpivot Columns** trên bảng đã chuẩn hóa header, sau đó tách **tên tháng** và **tên chỉ số** từ thuộc tính nếu nguồn gộp chúng trong tên cột. Phải xác minh quy tắc tách và đối soát tổng; không chỉ đặt tên cột lại cho đẹp.

### 7.3. Subtotal, Grand Total và dòng nhóm

Nguồn:

~~~text
HN01  | SP01 | 300.000
HN01  | SP02 | 180.000
TỔNG HN01    | 480.000
~~~

Nếu dòng **TỔNG HN01** nằm trong nguồn, PivotTable cộng cả ba dòng thành **960.000 VND**, gấp đôi phần chi tiết. Hãy đưa **dòng tổng ra ngoài nguồn**, giữ tổng ấy làm **điểm đối soát** nếu đáng tin và cùng phạm vi, không lưu nó như một giao dịch.

PivotTable có thể tự tạo **Subtotals/Grand Totals** khi hiển thị; không nên nhập trước các dòng tổng vào bảng nguồn rồi lại tổng hợp một lần nữa.

### 7.4. Hàng trống, cột trống, ghi chú và nhiều bảng trên một sheet

Tránh:

- Dòng trống phân cách từng cửa hàng.
- Cột trắng để tạo khoảng cách giữa thông tin bán hàng và tài chính.
- Ghi chú “Nguồn: hệ thống A, chốt lúc…” đặt ngay dưới dòng dữ liệu.
- Một bảng bán hàng nằm bên cạnh bảng mục tiêu trong cùng phạm vi đang được PivotTable chọn.
- Các hàng tiêu đề lặp lại giữa từng nhóm để hỗ trợ in.

**Nguồn PivotTable** nên là **một vùng chữ nhật liên tục** với một hàng tiêu đề và nhiều hàng cùng grain. Ghi chú, mục tiêu, mô tả nguồn hay dữ liệu quy tắc có thể nằm ở **bảng riêng**.

## 8. Không trộn các mức chi tiết trong một bảng

### 8.1. Lỗi trộn đơn hàng và dòng hàng

Ví dụ dữ liệu sai:

| LoaiDong | MaDon | MaSP | GiaTriVND |
|---|---|---|---:|
| DONG_HANG | O101 | SP01 | 300.000 |
| DONG_HANG | O101 | SP02 | 180.000 |
| DON_HANG | O101 | — | 480.000 |

Nếu cộng **GiaTriVND** theo O101, PivotTable trả **960.000 VND** dù đúng là **480.000 VND**.

**Không giải quyết bằng việc lọc bừa một loại bản ghi khi chưa biết nguồn.** Cần xác nhận:

- Dòng **DON_HANG** có phải record header/hàng tổng hay một loại sự kiện tài chính khác?
- Phí giao hàng và giảm giá toàn đơn có nằm ở header hay đã phân bổ xuống dòng hàng?
- Mục đích phân tích là cấp **đơn**, **sản phẩm**, hay cả hai?

Thiết kế đúng thường tách:

- **FactOrder:** một dòng trên mỗi đơn.
- **FactOrderLine:** một dòng trên mỗi dòng sản phẩm.

Khi dựng PivotTable, chọn bảng và chỉ số phù hợp; nếu dùng Data Model có quan hệ, phải xác định cardinality và chiều truyền bộ lọc. Không cộng số tiền cấp đơn trên những hàng đã nhân theo dòng hàng.

### 8.2. Lỗi trộn các tháng tổng hợp với ngày giao dịch

Một bảng có 20 dòng giao dịch và thêm hàng **“Tổng tháng 10”** không còn đồng nhất về grain. Nếu cần so actual theo tháng, dùng trường **Ngay/KyThang** để PivotTable tự tổng hợp.

**Sự khác biệt quan trọng:** Bảng chi tiết có nhiều giao dịch trong tháng là hợp lệ; bảng **vừa có chi tiết vừa có tổng tháng** là không hợp lệ cho phép cộng trực tiếp.

## 9. Các trường nên lưu, những trường không nên lặp

Một nguồn cấp dòng hàng có thể lưu:

| Nhóm trường | Ví dụ | Vai trò |
|---|---|---|
| **Định danh** | MaDong, MaDon, MaSP, CuaHang | Phân biệt dòng, đơn, sản phẩm và địa điểm. |
| **Thời gian** | NgayThanhToan, KyThang | Lọc và tổng hợp kỳ. |
| **Số đo cộng được** | SoLuong, GiaTriDongVND | Sum khi đúng phạm vi và grain. |
| **Thành phần tính tiền** | DonGiaVND, GiamGiaVND | Kiểm chứng và tái tính tiền dòng. |
| **Trạng thái** | TrangThai, data_status | Lọc và kiểm tra dữ liệu. |
| **Phân loại** | NhomHang, KenhBan | Nhóm và so sánh. |
| **Metadata** | source_batch, dataset_version, published_at | Truy vết số liệu khi nguồn được cập nhật. |

Một số quy tắc:

- **Đơn giá** không phải lúc nào cũng được phép cộng; thường cần xem giá trung bình **có trọng số**, theo số lượng hoặc tập phù hợp.
- **Tỷ lệ** như tỷ lệ hoàn hoặc AOV không nên cộng giữa các dòng rồi dùng tổng đó như KPI.
- **Target cấp tháng/cửa hàng** không nên lặp trên từng dòng giao dịch rồi Sum vì sẽ nhân mục tiêu.
- Mỗi cột tiền phải ghi **đơn vị** và quy tắc ghi nhận; không trộn USD với VND hoặc VND với triệu VND.
- Mã sản phẩm như **0012** phải giữ **text** nếu số 0 đầu có ý nghĩa, không tự chuyển thành số 12.

## 10. Dùng Excel Table làm nguồn ổn định

Sau khi đã có bảng **A1:K13** hợp lệ trong sheet **DonHang**:

1. Chọn một ô trong bảng, xác nhận không có hàng/cột trống giữa dữ liệu.
2. Chọn **Insert → Table** hoặc dùng **Ctrl+T**.
3. Xác nhận vùng bao gồm **hàng tiêu đề** và bật **My table has headers**.
4. Kiểm tra Excel đã nhận chính xác **11 tên cột** A–K, không tự đổi thành Column1, Column2.
5. Đặt tên Excel Table dễ hiểu, chẳng hạn **tblOrderLines** ở **Table Design → Table Name**.
6. Kiểm tra các cột kiểu số/ngày đúng và cột công thức **GiaTriDongVND/KyThang** được tính nhất quán.
7. Dùng bảng này làm nguồn cho PivotTable thay vì một phạm vi địa chỉ cố định khó mở rộng.

### 10.1. Lợi ích của Excel Table

- Khi thêm dòng vào cuối bảng đúng cấu trúc, **vùng dữ liệu của Table thường tự mở rộng**.
- Các cột công thức trong Table có thể tự điền theo cấu trúc đã định nghĩa.
- Tiêu đề không bị mất khi lọc dữ liệu, hỗ trợ thao tác và truy vết.
- Truy vấn Power Query và PivotTable có thể tham chiếu **tên Table** ổn định hơn.
- Công thức có thể dùng **structured references**, ít phụ thuộc số dòng cuối.

Ví dụ cột tính **GiaTriDongVND** trong Table:

~~~excel
=[@SoLuong]*[@DonGiaVND]-[@GiamGiaVND]
~~~

Cột **KyThang**:

~~~excel
=DATE(YEAR([@Ngay]);MONTH([@Ngay]);1)
~~~

Lưu ý: trong ví dụ tiêu đề gốc ở cột C đặt tên **Ngay**, nên structured reference dùng **[@Ngay]**. Nếu đặt tên **NgayThanhToan**, hãy thay tương ứng trong công thức.

### 10.2. Table mở rộng không có nghĩa PivotTable tự cập nhật

Khi nhập thêm dòng vào **tblOrderLines**, cần **Refresh PivotTable** để nạp bản ghi mới vào Pivot cache/Data Model. Nếu nguồn đến từ Power Query, cần làm mới **truy vấn nguồn** và các PivotTable liên quan đúng thứ tự hoặc dùng **Refresh All** khi cấu hình hỗ trợ.

Sau Refresh, kiểm tra **số dòng đã tải, kỳ mới, trạng thái chất lượng và tổng tiền**, không chỉ nhìn thấy PivotTable đổi số.

### 10.3. Không đổi tên header tùy tiện

Nếu đổi cột **GiaTriDongVND** thành **DoanhThu**, có thể làm công thức, PivotTable hoặc các file kết nối khác không tìm thấy trường cũ. Hãy quản lý **schema** và phiên bản khi nhiều báo cáo phụ thuộc vào Excel Table.

## 11. Hướng dẫn tạo PivotTable đầu tiên từ nguồn đã chuẩn hóa

### 11.1. Mục tiêu

Tạo PivotTable **doanh thu thuần vận hành theo cửa hàng và tháng**. Chỉ tính dòng có **TrangThai = PAID**.

### 11.2. Các bước thao tác

1. Chọn một ô bất kỳ trong **tblOrderLines**.
2. Chọn **Insert → PivotTable**; kiểm tra **Table/Range** là tên bảng **tblOrderLines**.
3. Chọn vị trí **New Worksheet** để bảng tổng không nằm trong nguồn chi tiết.
4. Kéo **CuaHang** vào vùng **Rows**.
5. Kéo **KyThang** vào vùng **Columns**.
6. Kéo **GiaTriDongVND** vào vùng **Values**, đặt thành **Sum**.
7. Kéo **TrangThai** vào vùng **Filters**, chỉ chọn **PAID**.
8. Định dạng số Values theo VND, có phân cách hàng nghìn, không hiển thị dạng Count.
9. Bật **Grand Totals** khi cần kiểm tra; không nhập tay dòng “Tổng” vào nguồn.
10. Đối chiếu tổng theo cửa hàng, tháng và toàn bộ với các số tính trực tiếp ở mục 12.

**Chú ý:** Excel đôi khi chọn **Count** thay vì **Sum** nếu cột tiền có giá trị text/kiểu không nhất quán. Phải kiểm tra **Value Field Settings → Summarize Values By → Sum**, đồng thời xử lý gốc cột tiền. Đổi từ Count sang Sum không tự sửa một cột sai kiểu.

### 11.3. Kết quả PivotTable kỳ vọng

Với bộ dữ liệu 12 dòng, sau khi lọc **PAID**:

| CuaHang | 2026-10 (VND) | 2026-11 (VND) | Grand Total (VND) |
|---|---:|---:|---:|
| **HN01** | 730.000 | 300.000 | **1.030.000** |
| **DN01** | 1.160.000 | 200.000 | **1.360.000** |
| **Grand Total** | **1.890.000** | **500.000** | **2.390.000** |

**Đối soát:**

~~~text
HN01 tháng 10 = L01 + L02 + L03 + L06
              = 300.000 + 180.000 + 150.000 + 100.000
              = 730.000 VND

DN01 tháng 10 = L04 + L05 + L07 + L08
              = 270.000 + 400.000 + 290.000 + 200.000
              = 1.160.000 VND

Tháng 10 = 730.000 + 1.160.000 = 1.890.000 VND
Tháng 11 = 300.000 + 200.000   =   500.000 VND
Toàn kỳ  = 1.890.000 + 500.000 = 2.390.000 VND
~~~

### 11.4. Vì sao phải lọc PAID?

Nếu không lọc:

- L09 **CANCELLED** đóng góp thêm **200.000 VND**.
- L12 **REFUNDED** đóng góp thêm **200.000 VND**.
- Tổng toàn bộ dòng nguồn trở thành **2.790.000 VND**.

Nếu doanh nghiệp có định nghĩa doanh thu khác (ví dụ ghi nhận hoàn tiền âm, theo kỳ hoàn), không tự dùng quy tắc PAID của bài cho báo cáo kế toán. Trong bài học này, **2.390.000 VND** là số đúng theo **hợp đồng KPI giả định đã xác định**.

## 12. Phân biệt Count và Distinct Count khi đếm đơn

### 12.1. Count of MaDong là số dòng hàng

Với bộ dữ liệu PAID:

| Kỳ | Count of MaDong | Số đơn MaDon duy nhất |
|---|---:|---:|
| 2026-10 | **8** | **6** |
| 2026-11 | **2** | **2** |
| **Tổng** | **10** | **8** |

Trong tháng 10, O101 và O106 mỗi đơn có **hai dòng hàng**. Vì thế Count of MaDong = 8 còn số đơn hợp lệ = 6.

**Đếm MaDon bằng Count thường cũng cho 8 ở tháng 10** vì nó đếm số ô MaDon không trống, không tự loại những mã lặp.

### 12.2. Cách đếm số đơn duy nhất bằng Data Model

Ở những phiên bản Excel hỗ trợ **Data Model/Power Pivot**, khi tạo PivotTable có thể chọn **Add this data to the Data Model**. Sau đó tại **Value Field Settings** có thể chọn **Distinct Count** cho trường **MaDon** (cách hiển thị có thể khác theo phiên bản Excel).

Công thức DAX tương đương trong Data Model:

~~~dax
Orders = DISTINCTCOUNT(tblOrderLines[MaDon])
~~~

Measure doanh thu minh họa:

~~~dax
Net Sales VND =
    CALCULATE(
        SUM(tblOrderLines[GiaTriDongVND]),
        tblOrderLines[TrangThai] = "PAID"
    )
~~~

Với measure **Orders**, cần áp dụng cùng tập trạng thái hợp lệ. Nếu PivotTable không được lọc PAID bên ngoài, measure đếm đơn có thể bao gồm **CANCELLED/REFUNDED**. Một cách tường minh:

~~~dax
Paid Orders =
    CALCULATE(
        DISTINCTCOUNT(tblOrderLines[MaDon]),
        tblOrderLines[TrangThai] = "PAID"
    )
~~~

**Lưu ý:** một đơn có thể có nhiều dòng/trạng thái lịch sử trong các kiến trúc khác. Khi đó **MaDon** duy nhất và bộ lọc PAID ở mức dòng có thể chưa đủ để xác định đơn thanh toán hợp lệ tại mốc chốt; cần mô hình trạng thái đơn hiện hành đã chuẩn hóa.

### 12.3. AOV đúng không phải tiền trung bình trên dòng hàng

Tổng PAID **2.390.000 VND** chia cho **8 đơn** cho:

~~~text
AOV = 2.390.000 / 8 = 298.750 VND/đơn
~~~

Trong khi **Average of GiaTriDongVND** trên 10 dòng PAID là:

~~~text
2.390.000 / 10 = 239.000 VND/dòng hàng
~~~

Hai số trả lời hai câu hỏi khác nhau. **Không** dùng Average trên cột tiền dòng hàng rồi đặt nhãn **AOV**.

Nếu PivotTable chỉ có một bảng nguồn đơn giản và không dùng Data Model, có thể tính số đơn duy nhất bằng **Power Query nhóm theo MaDon**, một bảng fact cấp đơn riêng hoặc một bảng tổng hợp có khóa đúng. Tránh tạo cột “đếm đơn đầu tiên” rồi cộng qua các slicer khác nhau mà chưa kiểm chứng tính cộng được của cột đó.

## 13. Đối soát độc lập bằng công thức Excel

Không nên lấy tổng PivotTable làm chuẩn duy nhất. Có thể dùng công thức trên nguồn để đối chiếu.

### 13.1. Đếm dòng và lọc trạng thái

Nếu vẫn dùng phạm vi A2:K13:

~~~excel
=COUNTA(A2:A13)
~~~

Kết quả **12** mã dòng.

~~~excel
=COUNTIF(I2:I13;"PAID")
~~~

Kết quả **10** dòng hàng PAID.

Nếu nguồn đã là Excel Table, có thể dùng:

~~~excel
=COUNTIF(tblOrderLines[TrangThai];"PAID")
~~~

Tương tự, số dòng không PAID bằng **2**.

### 13.2. Doanh thu theo trạng thái, cửa hàng và tháng

Tổng PAID:

~~~excel
=SUMIFS(J2:J13;I2:I13;"PAID")
~~~

Kết quả **2.390.000 VND**.

HN01 tháng 10, giả định K2:K13 là ngày đầu tháng kiểu Date:

~~~excel
=SUMIFS(
    J2:J13;
    I2:I13;"PAID";
    D2:D13;"HN01";
    K2:K13;DATE(2026;10;1)
)
~~~

Kết quả **730.000 VND**.

DN01 tháng 11:

~~~excel
=SUMIFS(
    J2:J13;
    I2:I13;"PAID";
    D2:D13;"DN01";
    K2:K13;DATE(2026;11;1)
)
~~~

Kết quả **200.000 VND**.

**Dấu phân cách:** các công thức trong bài dùng dấu chấm phẩy **;** giữa đối số. Nếu Excel của bạn dùng dấu phẩy làm dấu phân cách đối số, đổi thành **,** theo cấu hình locale. Số tiền trong công thức là giá trị số thực, không phải text có ký hiệu “đ”.

### 13.3. Đối soát cả số lượng và tiền

Khi lọc PAID:

| Kiểm tra | Kết quả kỳ vọng |
|---|---:|
| Số dòng trong bảng gốc | **12** |
| Số dòng PAID | **10** |
| Số dòng CANCELLED | **1** |
| Số dòng REFUNDED | **1** |
| Số MaDong trùng | **0** |
| Số đơn PAID duy nhất | **8** |
| Tổng số lượng PAID | **17** |
| Tổng giảm giá PAID | **60.000 VND** |
| Tổng tiền trước giảm giá PAID | **2.450.000 VND** |
| Tổng tiền sau giảm giá PAID | **2.390.000 VND** |
| Tổng tiền của mọi dòng, chưa lọc | **2.790.000 VND** |

Công thức đối soát:

~~~text
Tổng tiền PAID trước giảm = 2.450.000
Tổng giảm giá PAID        =    60.000
Tổng tiền PAID sau giảm  = 2.450.000 − 60.000
                          = 2.390.000 VND

Tổng toàn nguồn           = 2.390.000 + 200.000 + 200.000
                          = 2.790.000 VND
~~~

Một tổng doanh thu khớp không tự chứng minh **dữ liệu đã đủ**. Hai dòng thiếu và trùng có thể vô tình bù tiền cho nhau; cần đối soát thêm số khóa, tập cửa hàng, thời gian và trạng thái nguồn.

## 14. Tạo PivotChart sau khi PivotTable đã đúng

**PivotChart** hiển thị trực quan kết quả PivotTable, phù hợp so xu hướng và cơ cấu theo cửa hàng/tháng.

Với PivotTable ở mục 11:

1. Chọn một ô trong PivotTable đã kiểm chứng.
2. Chọn **PivotTable Analyze → PivotChart** (tên tab có thể thay đổi theo phiên bản).
3. Chọn **Clustered Column** hoặc **Line** tùy câu hỏi.
4. Đặt tiêu đề: **“Doanh thu thuần PAID theo cửa hàng và tháng — VND”**.
5. Trục tháng phải dùng **KyThang** đúng loại ngày/kỳ; dữ liệu cần hiện đủ hai tháng.
6. Chú thích cho thấy đang lọc **TrangThai = PAID** và phạm vi cửa hàng.
7. Kiểm tra bảng PivotTable và PivotChart thay đổi nhất quán khi lọc.

### 14.1. Biểu đồ nào dùng cho câu hỏi nào?

| Câu hỏi | Cách trình bày |
|---|---|
| Cửa hàng nào có doanh thu tháng 10 cao hơn? | **Cột nhóm** HN01 vs DN01 ở 10/2026. |
| Doanh thu mỗi cửa hàng đổi ra sao qua tháng? | **Line** hoặc cột nhóm theo tháng, kèm số tương ứng. |
| Tỷ trọng cửa hàng trong doanh thu PAID tháng 10? | **100% stacked column** nếu cần cơ cấu, nhưng nêu rõ mẫu số. |
| Tổng doanh thu tháng 10 là bao nhiêu? | **KPI card hoặc số ở PivotTable**, không cần gauge lớn. |
| Số đơn duy nhất theo tháng? | Dùng **Distinct Count**, không dùng Count dòng hàng. |

**Cảnh báo:** một PivotChart đẹp vẫn có thể sai nếu PivotTable đã đếm nhầm độ hạt, loại trạng thái sai, hoặc dùng dữ liệu nguồn chưa đủ kỳ. Xác minh phép tính trước rồi mới thiết kế màu và hình.

## 15. Làm sạch nguồn bằng Power Query khi dữ liệu nhập lặp lại

Khi nguồn được gửi hằng tuần từ nhiều file, việc sửa tay merged cells và định dạng từng tháng khó tái lập. **Power Query** có thể ghi thành chuỗi bước biến đổi có thể chạy lại.

### 15.1. Quy trình gợi ý

1. **Nạp nguồn** từ Excel/CSV bằng **Data → Get Data** hoặc **From Table/Range**.
2. **Xác định đúng hàng tiêu đề**: xóa các dòng banner không thuộc dữ liệu, dùng **Use First Row as Headers** khi hàng đầu sau làm sạch là tên trường thật.
3. **Đổi tên trường có kiểm soát**: một tên rõ ràng cho mỗi cột, không trùng hoặc trống.
4. **Bỏ merged cells/Fill Down** ở cột cần thiết nếu logic nghiệp vụ cho phép.
5. **Loại dòng tổng/ghi chú**, giữ những dòng thực sự cùng grain.
6. **Gán kiểu dữ liệu**: mã text, ngày Date/DateTime, tiền số thập phân với đơn vị xác định, số lượng số nguyên khi hợp lệ.
7. **Chuẩn hóa trạng thái và mã** bằng bảng mapping hoặc quy tắc có thể kiểm thử.
8. **Tạo KyThang** từ ngày báo cáo sau khi thống nhất múi giờ.
9. **Kiểm tra khóa, giá trị thiếu và đối soát** trước khi tải.
10. **Load to Table/Data Model** rồi tạo PivotTable, xác minh refresh từ đầu đến cuối.

### 15.2. Minh họa M code cho dữ liệu đã sạch cấu trúc

Dưới đây là ví dụ **Power Query M** đơn giản với nguồn Excel Table **tblOrderLinesRaw** đã có đúng một hàng tiêu đề và các trường như mục 5:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="tblOrderLinesRaw"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"MaDong", type text},
            {"MaDon", type text},
            {"Ngay", type date},
            {"CuaHang", type text},
            {"MaSP", type text},
            {"SoLuong", Int64.Type},
            {"DonGiaVND", type number},
            {"GiamGiaVND", type number},
            {"TrangThai", type text}
        }
    ),
    WithLineValue = Table.AddColumn(
        Typed,
        "GiaTriDongVND",
        each [SoLuong] * [DonGiaVND] - [GiamGiaVND],
        type number
    ),
    WithMonth = Table.AddColumn(
        WithLineValue,
        "KyThang",
        each Date.StartOfMonth([Ngay]),
        type date
    )
in
    WithMonth
~~~

**Các giả định của đoạn mã:** nguồn đã có tên cột đúng, không có dữ liệu NULL/sai kiểu ở các trường bắt buộc, đơn giá/giảm giá cùng VND, mỗi dòng cùng grain. Đoạn M này **không tự kiểm tra** khóa duy nhất, cột trùng, trạng thái hay chất lượng nguồn. Trong dự án thật, cần thêm bước kiểm soát lỗi và mốc chốt; không được tự coi chạy thành công là đã có báo cáo đáng tin.

Không chạy Power Query như một thao tác “xóa lỗi cho bảng đẹp” nếu nó âm thầm **Remove Errors/Remove Duplicates** làm mất doanh thu hợp lệ. Mọi dòng bị loại phải có lý do và được đối soát.

## 16. Nạp nhiều file/tháng mà vẫn giữ một mức chi tiết

Giả sử tháng 10 và 11 được gửi trong **hai file Excel**, mỗi file có các cột tương ứng:

~~~text
MaDong | MaDon | Ngay | CuaHang | MaSP | SoLuong |
DonGiaVND | GiamGiaVND | TrangThai
~~~

Khi ghép nguồn, cần **Append (nối dòng)** sau khi chuẩn hóa cột, không ghép ngang hai bảng theo vị trí dòng.

### 16.1. Điều kiện an toàn để Append

- Tên cột và **ý nghĩa cột** giống nhau.
- Đơn vị tiền, điều kiện trạng thái, timezone và kỳ được thống nhất.
- Cùng grain **một dòng hàng** ở cả hai file.
- Có khả năng phát hiện bản ghi nạp lại, trùng **MaDong** hoặc lặp file.
- Có **source_file/source_batch/loaded_at** để truy vết nếu cần.
- Mốc chốt kỳ và số liệu **đã công bố** phải được quản trị tách với dữ liệu tạm.

Không Append một file ở mức **một đơn** với một file ở mức **một dòng sản phẩm** chỉ vì chúng có vài cột cùng tên. Khi đó phải chuẩn hóa về **một grain chung** hoặc giữ hai fact khác nhau.

### 16.2. Cẩn trọng với dữ liệu sửa sau chốt

Một đơn có thể được hoàn tiền hoặc điều chỉnh sau ngày chốt. Nếu mỗi lần xuất file đều chứa **ảnh chụp hiện hành của cùng một MaDong**, Append các ảnh chụp sẽ nhân doanh thu. Cần quy tắc **upsert/dedup theo khóa và phiên bản**, hoặc lưu dữ liệu snapshot với trường phiên bản/mốc thời gian và không trộn chúng khi tính KPI hiện hành.

Điều này khác với việc **xóa đơn trùng bằng nút Remove Duplicates**: muốn chọn bản ghi hiện hành phải biết phiên bản nào có hiệu lực và bảo toàn lịch sử khi nghiệp vụ cần.

## 17. Các lỗi thường gặp khi chuẩn bị nguồn PivotTable

| Dấu hiệu | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Excel thông báo tên trường PivotTable không hợp lệ | Header trống, ô gộp hoặc chọn sai vùng. | Đảm bảo một hàng tên cột duy nhất, không trống/trùng. |
| PivotTable tự tạo Column1/Column2 | Hàng tiêu đề không được xác định chính xác. | Chỉnh nguồn trước khi tạo Table/Pivot. |
| Sum hiển thị như Count | Cột tiền đang có text hoặc dữ liệu không thuần số. | Kiểm tra kiểu, nguồn và Value Field Settings. |
| Tháng không Group được | Ngày dạng text, NULL, lỗi ngày hoặc trường lẫn kiểu. | Chuẩn hóa Date và kỳ trước khi Pivot. |
| Có mục **(blank)** ở cửa hàng | Ô gộp để lại khoảng trống hoặc nguồn thiếu cửa hàng. | Fill Down có điều kiện hoặc đưa vào danh sách ngoại lệ. |
| Tổng tăng gấp đôi | Có dòng Subtotal/Grand Total trong nguồn. | Loại dòng tổng khỏi nguồn Pivot, giữ tổng để đối soát. |
| Số đơn trong Pivot lớn hơn thực tế | Count MaDon trên bảng dòng hàng, đơn nhiều sản phẩm. | Dùng Distinct Count hoặc fact cấp đơn. |
| Doanh thu tăng sau Merge | Quan hệ 1:N làm lặp tiền cấp đơn hoặc target. | Kiểm tra grain và cardinality, tổng hợp đúng cấp. |
| Số tháng mới không xuất hiện | Nguồn là vùng cố định/không Refresh. | Dùng Excel Table, Refresh nguồn và Pivot. |
| Một cửa hàng bị thiếu dù có giao dịch | Mã cửa hàng khác định dạng hoặc bộ lọc cũ đang giữ. | Chuẩn hóa khóa, kiểm tra filter/slicer. |
| PivotChart không đổi dù nguồn đã sửa | Pivot cache/Data Model chưa cập nhật. | Refresh và kiểm tra mốc dữ liệu. |
| Tiền hiển thị 2.390 nhưng nguồn tính theo VND | Nhầm đơn vị hoặc định dạng làm tròn. | Ghi VND/triệu VND rõ, so giá trị nền. |
| Dữ liệu chưa nhận bị hiểu là 0 | SUM bỏ qua ô trống, kỳ chưa đủ dữ liệu. | Có quality status/coverage, không công bố tổng sai. |
| Số lượng giao dịch giảm sau Remove Duplicates | Xóa nhầm nhiều dòng thuộc một đơn. | Dùng MaDong để kiểm tra trùng, không xóa MaDon lặp. |
| Xuất bảng tổng có dữ liệu người dùng không được xem | Dùng chung workbook không kiểm soát quyền. | Thực thi phân quyền ở nguồn/quy trình phát hành, không chỉ ẩn slicer. |

## 18. Kiểm soát phạm vi quyền, độ mới và khả năng tái lập

PivotTable là công cụ phân tích, **không phải hệ thống phân quyền dòng dữ liệu độc lập**. Nếu nguồn chứa giao dịch của cả nước nhưng người nhận workbook chỉ được xem một vùng, ẩn các trường/worksheet hoặc đặt slicer vùng không đủ để bảo vệ dữ liệu đã được nhúng.

Trong quy trình BI cần:

1. **Lấy đúng tập dữ liệu được phép** trước khi phân phối workbook hoặc sử dụng cơ chế bảo mật đáng tin trong nền tảng kết nối.
2. Xác định **kỳ, trạng thái chốt, dữ liệu nguồn đến mốc nào và thời điểm refresh**.
3. Giữ **phiên bản công thức, ngưỡng và quy tắc trạng thái** khi nhiều báo cáo dùng chung.
4. Khi export sang PDF/Excel khác, kèm **đơn vị, phạm vi, thời điểm cập nhật và nhãn dữ liệu tạm nếu có**.
5. Không thay “chưa có dữ liệu” bằng 0 trong PivotTable rồi kết luận hiệu suất giảm.
6. Kiểm tra dữ liệu chi tiết đã nạp đủ trước khi báo cáo mức đạt mục tiêu, vì PivotTable có thể tổng hợp chính xác **một tập nguồn chưa đầy đủ**.

Nếu dùng dữ liệu **tháng hiện tại chưa chốt**, có thể lập báo cáo tiến độ riêng nhưng không dùng chung nhãn **“doanh thu cả tháng đã chốt”**.

## 19. Bài tập thực hành độc lập: chỉnh nguồn rồi tổng hợp

**Bộ dữ liệu mới, không cộng với 12 dòng ở ví dụ trước.** Một doanh nghiệp có dữ liệu giao dịch từ hai cửa hàng A và B trong **tháng 12/2026 và tháng 01/2027**. Tất cả giá trị là VND, ngày được nhập là **Date của Excel**. Mỗi dòng là **một dòng sản phẩm trong đơn**; MaDong duy nhất, MaDon có thể lặp.

Giả định quy tắc:

- **PAID** được tính trong doanh thu vận hành; **CANCELLED** và **PENDING** không tính.
- **GiaTriDongVND = SoLuong × DonGiaVND − GiamGiaVND**.
- Mỗi MaDon trong bài thuộc một cửa hàng và một tháng; cả hai kỳ được coi là đã chốt cho mục đích tính toán.
- Dấu **—** trong các cột diễn giải ở tài liệu (nếu có) không phải số 0.

### 19.1. Dữ liệu đầu vào

| MaDong | MaDon | Ngay | CuaHang | MaSP | SoLuong | DonGiaVND | GiamGiaVND | TrangThai |
|---|---|---|---|---|---:|---:|---:|---|
| R01 | X201 | 2026-12-01 | A | P | 2 | 100.000 | 0 | PAID |
| R02 | X201 | 2026-12-01 | A | Q | 1 | 200.000 | 20.000 | PAID |
| R03 | X202 | 2026-12-05 | A | P | 1 | 100.000 | 0 | PAID |
| R04 | X203 | 2026-12-07 | B | Q | 2 | 200.000 | 0 | PAID |
| R05 | X204 | 2026-12-10 | B | P | 1 | 100.000 | 0 | CANCELLED |
| R06 | X205 | 2027-01-03 | A | Q | 1 | 200.000 | 0 | PAID |
| R07 | X206 | 2027-01-04 | B | P | 3 | 100.000 | 30.000 | PAID |
| R08 | X206 | 2027-01-04 | B | Q | 1 | 200.000 | 0 | PAID |
| R09 | X207 | 2027-01-07 | B | Q | 1 | 200.000 | 0 | PENDING |

### 19.2. Các yêu cầu

1. Mô tả **một dòng** của bảng trên biểu thị gì; khóa dòng nào phải duy nhất, khóa nào **được phép lặp**.
2. Vẽ lại cấu trúc nguồn theo yêu cầu **một hàng header duy nhất**; giải thích vì sao không được thêm hàng **“Tổng tháng 12”** vào các dòng giao dịch.
3. Giả sử nhập bảng tại A1:I10; viết công thức cho cột **J: GiaTriDongVND** và **K: KyThang**.
4. Tính tổng **doanh thu PAID theo cửa hàng × tháng**, tổng toàn kỳ.
5. Tính **số dòng PAID**, **số MaDon PAID duy nhất**, số lượng hàng PAID và **AOV toàn kỳ**.
6. Nếu đếm MaDon bằng **Count** của PivotTable, kết quả sai lệch như thế nào so với Distinct Count?
7. Tính tổng **tất cả các dòng không lọc trạng thái** và giải thích vì sao không thể gọi số đó là doanh thu PAID.
8. Hãy nêu **tối thiểu năm ca kiểm thử** cho nguồn và PivotTable sau khi thêm dòng tháng mới.
9. Một người biên tập thêm hàng “Tổng doanh thu tháng 12 = 880.000” ngay dưới R05 rồi Refresh. Kết quả có thể sai như thế nào? Xử lý đúng là gì?
10. Khi phải gộp dữ liệu nhiều file cùng cấu trúc, nên **Append** hay **Merge**? Khi nào cần kiểm tra trùng khóa?

### 19.3. Gợi ý tự đối chiếu

**Câu 1–3.** Một dòng = **dòng sản phẩm trong đơn**. Khóa dòng **MaDong** duy nhất; **MaDon X201, X206** mỗi mã xuất hiện hai lần hợp lệ. Hàng 1 gồm một tên cột cho mỗi trường; tuyệt đối không có hàng tổng ở giữa dữ liệu.

Trong J2:

~~~excel
=F2*G2-H2
~~~

Trong K2:

~~~excel
=DATE(YEAR(C2);MONTH(C2);1)
~~~

Kéo hoặc dùng calculated columns của Excel Table đến hàng 10; `KyThang` chứa ngày đầu tháng kiểu Date.

**Câu 4.** Doanh thu PAID theo cửa hàng–tháng:

| CuaHang | 2026-12 | 2027-01 | Tổng (VND) |
|---|---:|---:|---:|
| **A** | **480.000** | **200.000** | **680.000** |
| **B** | **400.000** | **470.000** | **870.000** |
| **Tổng** | **880.000** | **670.000** | **1.550.000** |

Các giá trị thành phần:

~~~text
X201 = 200.000 + 180.000 = 380.000
X202 = 100.000
X203 = 400.000
X205 = 200.000
X206 = 270.000 + 200.000 = 470.000

Tháng 12 = 380.000 + 100.000 + 400.000 = 880.000 VND
Tháng 01 = 200.000 + 470.000           = 670.000 VND
Toàn kỳ  = 880.000 + 670.000           = 1.550.000 VND
~~~

**Câu 5.** Có **7 dòng PAID** (R01, R02, R03, R04, R06, R07, R08), thuộc **5 MaDon duy nhất** (X201, X202, X203, X205, X206). Tổng **SoLuong PAID = 11**. **AOV = 1.550.000 / 5 = 310.000 VND/đơn**.

**Câu 6.** Count of MaDon trên 7 dòng PAID thường trả **7**; Distinct Count trả **5**. Sai lệch **2 đơn**, do X201 và X206 đều có hai dòng.

**Câu 7.** Tổng tiền **không lọc trạng thái** = 1.550.000 + 100.000 (CANCELLED) + 200.000 (PENDING) = **1.850.000 VND**. Nó gồm những dòng không đủ điều kiện và không phải chỉ số doanh thu PAID.

**Câu 8.** Kiểm thử nên có: header một hàng/không trống; MaDong không lặp; ngày kiểu Date; số tiền dạng number; danh mục trạng thái; đối soát tổng J với F×G−H; Pivot có filter PAID; số dòng vs số đơn unique; Table tự mở rộng; Pivot Refresh và có dấu mốc chốt.

**Câu 9.** Nếu hàng tổng **880.000** được coi như bản ghi cùng nguồn, PivotTable có thể **cộng thêm 880.000 VND** khi không lọc đúng hoặc cấu trúc bị phá; tổng nguồn có thể thành **2.730.000 VND** (1.850.000 + 880.000), hoặc PivotTable tạo nhóm rỗng gây hiểu lầm. Không nhập dòng tổng vào nguồn; chỉ hiển thị tổng trong PivotTable hay bảng đối soát riêng.

**Câu 10.** **Append** khi thêm các dòng giao dịch từ nhiều file cùng schema và grain. **Merge** khi nối thuộc tính/bảng theo khóa đã được kiểm chứng. Trước Append/Merge phải xem khóa dòng trùng, batch nạp lặp, ảnh chụp nhiều phiên bản và quan hệ 1:N có thể nhân tiền.

## 20. Checklist nghiệm thu nguồn trước PivotTable/PivotChart

- [ ] Vùng nguồn là **một bảng chữ nhật liên tục**, không có banner hoặc ghi chú nằm giữa.
- [ ] **Đúng một hàng tiêu đề**; không gộp ô, không có header trống/trùng, tên trường rõ.
- [ ] **Mỗi cột một trường** có cùng kiểu dữ liệu, đơn vị và ý nghĩa.
- [ ] **Mỗi dòng cùng một grain**; không trộn dòng chi tiết với tổng cấp tháng/cửa hàng.
- [ ] Đã xác định **khóa dòng duy nhất**, và biết rõ khóa nào được phép lặp (ví dụ MaDon ở mức dòng hàng).
- [ ] Đã kiểm tra số dòng, số khóa, số dòng lỗi/trùng và những bản ghi được loại.
- [ ] Mã text, ngày Date, số tiền/đơn giá/số lượng kiểu số; kỳ tháng được chuẩn hóa.
- [ ] Mọi dòng tiền/giảm giá có **đơn vị** và quy tắc tính; không nhầm VND với triệu VND.
- [ ] Đã thống nhất **trạng thái đơn hợp lệ**; zero thật và dữ liệu thiếu có xử lý khác nhau.
- [ ] Đã bỏ dòng **Subtotal/Grand Total**, ô gộp và các hàng/chú thích không phải giao dịch khỏi nguồn.
- [ ] Đã quyết định giữ nguồn **dài/tidy** hay chuyển từ bảng rộng bằng Unpivot khi cần.
- [ ] Excel Table đã có tên và **vùng tự mở rộng**, cột công thức được kiểm tra.
- [ ] PivotTable Values đang dùng **Sum/Count/Distinct Count** theo đúng grain.
- [ ] Đã xác minh dữ liệu theo **cửa hàng × tháng** và đối soát với SUMIFS/control totals độc lập.
- [ ] Đã kiểm tra **Refresh**, kỳ mới, bảng nguồn/queries và Pivot cache.
- [ ] Có dữ liệu **chốt kỳ, mốc as-of, quyền truy cập và phiên bản định nghĩa KPI** khi dùng cho báo cáo thực.
- [ ] PivotChart dùng số đã đối soát, nhãn đúng đơn vị, kỳ và bộ lọc.
- [ ] Có danh sách ngoại lệ/nguồn lỗi và người phụ trách xử lý trước công bố.

**Ghi nhớ:** Muốn PivotTable đáng tin, hãy coi **bảng nguồn** là một hợp đồng dữ liệu: **một hàng tên trường, mỗi dòng cùng một mức chi tiết, khóa và kiểu dữ liệu rõ ràng, không trộn tổng với chi tiết**. Khi dữ liệu đã sạch và đối soát, PivotTable/PivotChart mới có thể tổng hợp và minh họa **đúng chỉ số, đúng kỳ, đúng cửa hàng**, phục vụ quyết định kinh doanh bằng Excel hoặc các công cụ BI liên quan.
