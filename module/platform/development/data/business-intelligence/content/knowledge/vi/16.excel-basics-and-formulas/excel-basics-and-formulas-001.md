# Tách dữ liệu gốc, bảng tính toán và trang báo cáo trong workbook

Trong công việc **Business Intelligence (BI)**, Excel thường là nơi người phân tích nhận bảng giao dịch, viết công thức, tạo PivotTable, vẽ biểu đồ rồi gửi báo cáo cho quản lý. Một workbook có thể cho kết quả đúng hôm nay nhưng sai ở lần cập nhật sau nếu dữ liệu nguồn, công thức và trang trình bày được đặt lẫn nhau: người dùng sửa nhầm số gốc, một dòng mới không được kéo công thức, PivotTable còn cache cũ hoặc không biết số tiền nào đã loại khoản hoàn.

Bài học thuộc chương **Excel và công thức cơ bản** trong mô-đun **BUSINESS_INTELLIGENCE**. Mục tiêu là tổ chức workbook thành ba lớp tách biệt nhưng liên kết được: **Raw (dữ liệu gốc) → Calculations (tính toán/kiểm tra) → Report (báo cáo)**. Cách làm này giúp chuẩn hóa chỉ số, kiểm tra và cập nhật báo cáo với Excel; đồng thời hình thành thói quen thiết kế dữ liệu có thể chuyển sang Power BI, Tableau, Looker hoặc data mart khi cần.

Sau bài học, người học có thể thiết kế ba sheet theo đúng vai trò, dùng **Excel Table, structured references, SUMIFS, COUNTIFS và PivotTable**, phân biệt dữ liệu nguồn với dữ liệu đã xử lý, đối soát các cấp tổng, tổ chức refresh và giải thích vì sao KPI thay đổi.

## 1. Vì sao cần tách ba lớp?

Giả sử cùng một sheet chứa dữ liệu POS ở cột A:J, công thức doanh thu ở K:M, một hàng tổng giữa dữ liệu, PivotTable ở P:U và biểu đồ ở cuối trang. Ngày mai có thêm 150 giao dịch nhưng chỉ 100 dòng được kéo công thức. Một bảng tổng dùng phạm vi cố định có thể bỏ 50 dòng còn lại. Nếu ai đó sửa giá bán trực tiếp trong bảng nguồn để số tổng khớp kế hoạch, báo cáo mất dấu vết.

| Vấn đề | Hậu quả | Cách tổ chức an toàn hơn |
|---|---|---|
| Chèn công thức vào dữ liệu nhận | Khó phân biệt cột nguồn với cột dẫn xuất | Tính KPI trong Calculations |
| Dán thêm dữ liệu nhưng bỏ sót công thức | Báo cáo thiếu tiền của dòng mới | Dùng Table/query tự mở rộng và kiểm tra số dòng |
| Chèn hàng “Tổng” trong bảng giao dịch | Pivot có thể cộng hàng tổng như một bản ghi | Hàng tổng chỉ nằm ngoài tập bản ghi hoặc trong Report |
| Gõ sửa số nguồn | Không thể giải thích chênh lệch sau refresh | Giữ bản nhận ở Raw; quản lý sửa nguồn riêng |
| Mỗi biểu đồ có công thức riêng | Hai báo cáo cùng tên KPI nhưng số khác nhau | Một định nghĩa/nguồn tính dùng chung |
| Nhấn Refresh nhưng Pivot vẫn cũ | Người dùng tin sai rằng dữ liệu đã cập nhật | Kiểm tra refresh từng lớp và phiên bản công bố |
| Chỉ ghi “cập nhật hôm nay” | Không biết ngày nghiệp vụ nguồn bao phủ | Tách mốc bao phủ, refresh và công bố |

**Tách lớp không tự làm số liệu đúng**; nó cho phép xác định lỗi nằm ở nguồn, phép biến đổi hay bộ lọc trình bày. Mỗi lớp cần có **đầu vào, đầu ra và quyền sửa** rõ ràng.

## 2. Cấu trúc workbook đề xuất

~~~text
Workbook: BI_Sales.xlsx
|
+-- 01_Raw_Sales
|   +-- tblRawSales: các dòng POS đã nhận
|   +-- metadata nguồn/lần nhận, không dùng để tính lại KPI
|
+-- 02_Calculations
|   +-- tblCalcSales: dòng đã chuẩn hóa, cột tính KPI
|   +-- cờ chất lượng và các phép đối soát
|
+-- 03_Report
    +-- ngày bắt đầu/kết thúc, đơn vị, trạng thái
    +-- bảng KPI, PivotTable/PivotChart, biểu đồ
    +-- nguồn, lần cập nhật thành công và phiên bản
~~~

Các tên trên là **quy ước minh họa**. Với nhiều nguồn, có thể dùng nhiều sheet Raw hoặc nhiều bảng/query riêng, nhưng không nên nhét fact bán, giao dịch hoàn và snapshot tồn kho vào cùng một bảng nếu chúng khác grain.

| Lớp | Mục tiêu chính | Được thay đổi như thế nào? |
|---|---|---|
| **Raw** | Giữ dữ liệu đã nhận và khóa/trường nguồn để đối chiếu | Chỉ nạp hoặc refresh có kiểm soát; không sửa tay để đạt KPI |
| **Calculations** | Chuẩn kiểu, tính công thức, kiểm tra khóa/tiền và quản lý lỗi | Sửa logic bằng query/công thức có phiên bản; không gõ giá trị thay công thức |
| **Report** | Hiển thị số liệu theo câu hỏi nghiệp vụ và bộ lọc | Người dùng đổi kỳ, cửa hàng, nhóm hàng; thay công thức KPI cần được duyệt |

Luồng phụ thuộc nên **một chiều**: Raw cấp dữ liệu cho Calculations, Calculations cấp dữ liệu cho Report. Tránh công thức trong Raw trỏ ngược vào Report hoặc công thức Calculations lấy kết quả PivotTable đã lọc làm dữ liệu đầu vào.

## 3. Sheet Raw: giữ dữ liệu nhận từ nguồn

### 3.1. Raw trong Excel không phải lúc nào cũng là tệp gốc nguyên byte

Khi nhập CSV hoặc XLSX, Excel/Power Query có thể **tự nhận kiểu cột**. Nếu mã sản phẩm là 0007 mà tự đổi thành số 7, dữ liệu trên sheet Raw đã khác bản nguồn. Vì vậy cần giữ tệp/snapshot gốc ở nơi được quản lý khi có yêu cầu tái xử lý hoặc kiểm toán; bảng Raw là **bản đại diện của dữ liệu nguồn sau nhập**, có metadata để truy vết.

Không chỉnh trực tiếp giá hay xóa bản ghi ở Raw khi phát hiện lỗi. Thay vào đó, lưu dấu ngoại lệ và sửa ở nguồn hoặc ở bước xử lý được phê duyệt.

### 3.2. Dữ liệu ví dụ

Một doanh nghiệp bán lẻ giả định có hệ thống **POS_A**. Grain của dữ liệu là **một dòng sản phẩm trong một đơn bán đã thanh toán**; ngày kinh doanh theo **Asia/Ho_Chi_Minh**, tiền tệ VND, giá chưa gồm thuế và phí vận chuyển.

Để tập trung vào Excel, ví dụ giả định **RefundVND đã được liên kết về dòng bán gốc**, chứa các khoản hoàn được xác nhận **đến hết 10/11/2026**. Vì vậy KPI NetVND sẽ thể hiện **giá trị bán ròng sau hoàn của tập dòng bán trong kỳ**, không phải doanh thu ghi theo ngày phát sinh hoàn. Dữ liệu dưới đây chỉ dùng cho học tập.

| SourceSystem | OrderID | LineNo | BusinessDate | StoreID | CategoryAtSale | Qty | UnitPriceVND | DiscountVND | RefundVND |
|---|---|---:|---|---|---|---:|---:|---:|---:|
| POS_A | O101 | 1 | 05/11/2026 | CH01 | Phụ kiện | 2 | 150.000 | 20.000 | 0 |
| POS_A | O101 | 2 | 05/11/2026 | CH01 | Thời trang | 1 | 400.000 | 0 | 0 |
| POS_A | O102 | 1 | 06/11/2026 | CH01 | Phụ kiện | 1 | 150.000 | 0 | 150.000 |
| POS_A | O103 | 1 | 06/11/2026 | CH02 | Phụ kiện | 3 | 140.000 | 30.000 | 140.000 |
| POS_A | O104 | 1 | 07/11/2026 | CH02 | Thời trang | 1 | 350.000 | 50.000 | 0 |
| POS_A | O105 | 1 | 07/11/2026 | CH02 | Gia dụng | 2 | 100.000 | 0 | 0 |

Tại đây, **CategoryAtSale** là nhóm hàng **tại thời điểm bán**, đã được nguồn xác nhận. Nếu danh mục sản phẩm thay đổi trong thực tế, phải quản lý mapping và thời điểm hiệu lực trước khi đưa nhóm vào báo cáo.

### 3.3. Tạo Excel Table và định kiểu

Tại **01_Raw_Sales**, chọn vùng dữ liệu, dùng **Insert → Table** và xác nhận bảng có header; đặt tên **tblRawSales**. Excel Table hỗ trợ structured references và quản lý vùng dữ liệu mở rộng khi nạp thêm đúng cách. Nó không thay thế việc kiểm tra nguồn và số dòng.

| Trường | Kiểu đề xuất | Lưu ý |
|---|---|---|
| SourceSystem, OrderID, StoreID | Text | Giữ mã 0007 nếu nguồn có số 0 đầu |
| LineNo | Whole Number hoặc Text theo hợp đồng nguồn | Không ghép khóa bằng cách làm mất phần định danh |
| BusinessDate | Date thật, theo ngày nghiệp vụ | Tránh giá trị Text dễ nhầm dd/mm và mm/dd |
| CategoryAtSale | Text | Có thể cần danh mục lịch sử và cờ chưa ánh xạ |
| Qty | Number | Sản phẩm cân ký cần số thập phân/đơn vị riêng |
| UnitPriceVND, DiscountVND, RefundVND | Number phù hợp đơn vị VND | Không để tiền dưới dạng chuỗi có ký hiệu tùy tiện |

Không chèn dòng **“Tổng cộng”** vào tblRawSales; không xóa dòng nguồn vì “làm tổng lệch”; không dùng màu ô để ngầm thay cho trạng thái lỗi được quản trị.

Nếu dữ liệu đến từ API, ERP hoặc file của nhiều hệ thống, cần thêm **source_system, source_file/run_id, thời điểm nhận, nguồn phát hành và phạm vi dữ liệu đã xác nhận**. Raw chỉ có ý nghĩa khi có thể trả lời “nguồn đã gửi gì?” và “bản nào được dùng để tạo báo cáo?”.

## 4. Sheet Calculations: từ dữ liệu nhận đến chỉ số có thể kiểm chứng

### 4.1. Bảng tính toán cần có gì?

Trên **02_Calculations**, tạo **tblCalcSales** với các cột gốc cần thiết cùng các cột dẫn xuất:

| Cột | Vai trò |
|---|---|
| SourceSystem, OrderID, LineNo | Truy vết khóa dòng |
| BusinessDate, StoreID, CategoryAtSale | Kỳ và chiều phân tích |
| Qty, UnitPriceVND, DiscountVND, RefundVND | Các thành phần tính chỉ số |
| GrossVND | Qty × UnitPriceVND |
| SalesVND | GrossVND − DiscountVND |
| NetVND | SalesVND − RefundVND |
| MonthStart | Ngày đầu tháng của BusinessDate |
| LineKey / KeyMatches | Kiểm soát trùng dòng |
| QualityStatus | OK hoặc REVIEW và lý do xử lý |

**Không phải mọi trường hợp RefundVND đều được gắn vào dòng bán gốc.** Khi hệ thống ghi hoàn như một sự kiện độc lập theo ngày phát sinh, cần bảng sự kiện hoàn hoặc quy tắc kết hợp riêng; không thể áp dụng nguyên công thức cohort của bài rồi gọi đó là doanh thu theo ngày kế toán.

### 4.2. Hai cách triển khai có thể chọn

**Cách A — Power Query (phù hợp workbook có refresh định kỳ):**

1. Dùng **Data → Get Data** nhập nguồn, xác nhận encoding, tên cột và kiểu mã/ngày/tiền.
2. Tạo query **qRawSales**, load vào sheet Raw dưới tên tblRawSales.
3. Dùng **Reference** từ query nguồn để tạo **qCalcSales**; tại đây chuẩn hóa, kiểm tra và tính cột mới.
4. Load qCalcSales vào sheet Calculations thành **tblCalcSales** hoặc Data Model.
5. Refresh theo phụ thuộc, xác minh query đã hoàn tất và các dòng lỗi được giữ vết.

**Cách B — Excel Table và calculated columns:**

Dùng khi bảng nhỏ và đã có **quy trình đồng bộ dữ liệu từ Raw sang bảng Calculations** ổn định. Các cột công thức thuộc tblCalcSales, không nằm trong Raw. Cần kiểm tra dòng mới được nạp đủ và công thức tự mở rộng. Không sao chép thủ công một phần bảng mỗi kỳ rồi coi đó là refresh đáng tin.

**Chọn một nơi tính chính thức:** nếu qCalcSales đã tính NetVND, không viết một công thức NetVND thứ hai trong Report và để hai định nghĩa trôi khác nhau. Các công thức Excel dưới đây là minh họa logic; nếu dùng Power Query, phải triển khai tương đương **trong qCalcSales**. Không gõ cột thủ công vào vùng table do Power Query quản lý rồi kỳ vọng chúng được bảo toàn khi refresh.

### 4.3. Structured references

Trong Excel Table, cấu trúc **[@Qty]** là ô Qty của dòng hiện tại; **tblCalcSales[NetVND]** là toàn bộ cột NetVND của bảng. Công thức structured references thường dễ đọc và tránh giới hạn A2:A100 cố định.

Các công thức cho **calculated columns** của tblCalcSales, giả định kiểu đã được xác thực:

**Giá trị gốc:**

~~~excel
=[@Qty]*[@UnitPriceVND]
~~~

**Bán sau chiết khấu:**

~~~excel
=[@GrossVND]-[@DiscountVND]
~~~

**Ròng sau hoàn:**

~~~excel
=[@SalesVND]-[@RefundVND]
~~~

**Ngày đầu tháng:**

~~~excel
=DATE(YEAR([@BusinessDate]),MONTH([@BusinessDate]),1)
~~~

**Khóa dòng minh họa:**

~~~excel
=[@SourceSystem]&"|"&[@OrderID]&"|"&TEXT([@LineNo],"0")
~~~

Nếu order_id chỉ duy nhất trong cửa hàng, khóa còn cần **StoreID**. Nếu mã có thể chứa ký tự phân cách, cách nối chuỗi đơn giản có thể tạo va chạm; ở hệ thống lớn, hãy dùng **khóa ghép được kiểm tra** hoặc mã sự kiện chuẩn của nguồn.

**Lưu ý thiết lập vùng:** Excel ở một số máy dùng **dấu chấm phẩy (;)** thay vì dấu phẩy để phân cách đối số hàm. Khi đó điều chỉnh dấu phân cách trong DATE, TEXT, SUMIFS, COUNTIFS... theo cài đặt máy. Không thay dấu nằm trong nội dung chuỗi hoặc nhầm định dạng hiển thị với giá trị số gốc.

### 4.4. Kiểm tra khóa và số tiền

Giả sử tổ hợp SourceSystem + OrderID + LineNo phải là duy nhất. Công thức đếm số lần một khóa xuất hiện trong tblCalcSales:

~~~excel
=COUNTIFS(
  tblCalcSales[SourceSystem],[@SourceSystem],
  tblCalcSales[OrderID],[@OrderID],
  tblCalcSales[LineNo],[@LineNo]
)
~~~

Cột **KeyMatches** mong đợi bằng **1** ở mọi dòng. Nếu lớn hơn 1, cần xác minh nạp lặp hay khóa chưa đủ; không dùng **Remove Duplicates** tùy tiện vì có thể xóa giao dịch hợp lệ.

Một cờ kiểm tra số học đơn giản khi các cột đã được xác nhận là Number:

~~~excel
=IF(
  OR(
    [@Qty]<=0,
    [@UnitPriceVND]<0,
    [@DiscountVND]<0,
    [@RefundVND]<0,
    [@DiscountVND]>[@GrossVND],
    [@RefundVND]>[@SalesVND],
    [@KeyMatches]<>1
  ),
  "REVIEW",
  "OK"
)
~~~

Công thức giả định **số lượng bán dương; giá/chiết khấu/hoàn không âm; hoàn không vượt giá trị bán của dòng**. Đây không phải quy tắc phổ quát cho giao dịch điều chỉnh, đổi hàng hoặc hoàn có chính sách khác. Phải có bước **kiểm tra cột bắt buộc, NULL, kiểu ngày/tiền, ánh xạ danh mục và trạng thái nguồn** trước khi kết luận OK.

**Không tự dùng IFERROR(...,0) với tiền lỗi.** Nếu giá không chuyển được từ Text sang số, cho 0 sẽ biến lỗi thành giao dịch miễn phí và giảm tổng. Nên ghi REVIEW, lý do, giá gốc và mức ảnh hưởng; công bố theo chính sách chất lượng đã duyệt.

## 5. Tính và đối soát bộ dữ liệu sáu dòng

Khi áp các công thức ở mục 4, kết quả dự kiến:

| OrderID–LineNo | GrossVND | DiscountVND | SalesVND | RefundVND | NetVND |
|---|---:|---:|---:|---:|---:|
| O101-1 | 300.000 | 20.000 | 280.000 | 0 | 280.000 |
| O101-2 | 400.000 | 0 | 400.000 | 0 | 400.000 |
| O102-1 | 150.000 | 0 | 150.000 | 150.000 | 0 |
| O103-1 | 420.000 | 30.000 | 390.000 | 140.000 | 250.000 |
| O104-1 | 350.000 | 50.000 | 300.000 | 0 | 300.000 |
| O105-1 | 200.000 | 0 | 200.000 | 0 | 200.000 |
| **Tổng** | **1.820.000** | **100.000** | **1.720.000** | **290.000** | **1.430.000** |

Phép đối soát:

- GrossVND = **1.820.000 VND**.
- DiscountVND = **100.000 VND**.
- SalesVND = 1.820.000 − 100.000 = **1.720.000 VND**.
- RefundVND = 150.000 + 140.000 = **290.000 VND**.
- NetVND = 1.720.000 − 290.000 = **1.430.000 VND**.
- Số dòng bán **6**, số đơn phân biệt **5** (O101 đến O105 trong POS_A), tổng số lượng **10** chiếc theo giả định cùng đơn vị đo.

Theo cửa hàng:

| StoreID | SalesVND | RefundVND | NetVND |
|---|---:|---:|---:|
| CH01 | 830.000 | 150.000 | **680.000** |
| CH02 | 890.000 | 140.000 | **750.000** |
| **Tổng** | **1.720.000** | **290.000** | **1.430.000** |

Theo nhóm sản phẩm tại thời điểm bán:

| CategoryAtSale | NetVND |
|---|---:|
| Phụ kiện | **530.000** |
| Thời trang | **700.000** |
| Gia dụng | **200.000** |
| **Tổng** | **1.430.000** |

Các tổng theo cửa hàng và nhóm **phải bằng grand total** vì cùng một tập dòng hợp lệ. Nếu tổng theo nhóm thấp hơn, cần kiểm tra mã chưa ánh xạ, bộ lọc, kiểu dữ liệu và JOIN danh mục trước khi công bố. Một lỗi JOIN có thể nhân doanh thu ngay cả khi công thức NetVND đúng.

**Không nhầm số dòng với số đơn:** O101 có hai dòng. Trong nguồn khác, các hệ thống có thể trùng OrderID, vì thế đếm đơn phải dựa trên **khóa đơn đủ phạm vi**, không chỉ tên cột OrderID.

## 6. Sheet Report: chỉ tổng hợp và trình bày

### 6.1. Bố cục tối thiểu

Sheet **03_Report** nên mở đầu bằng tiêu đề, kỳ, đơn vị và trạng thái dữ liệu; tiếp theo là KPI tổng, bảng theo cửa hàng/nhóm và biểu đồ phục vụ quyết định. Một góc hoặc khu vực metadata chứa nguồn, mốc chốt hoàn, lần refresh thành công và phiên bản.

Người xem được thay **bộ lọc hợp lệ**, không chỉnh giá nguồn hoặc sửa công thức KPI chính thức ngay trên Report.

### 6.2. Tính theo cửa hàng với SUMIFS

Giả sử ô **B2** là ngày bắt đầu **05/11/2026**, ô **C2** là ngày kết thúc **07/11/2026**, cả hai có **kiểu Date thực**, và A5 = CH01, A6 = CH02.

Công thức tại **B5** (sao chép xuống B6):

~~~excel
=SUMIFS(
  tblCalcSales[NetVND],
  tblCalcSales[StoreID],$A5,
  tblCalcSales[BusinessDate],">="&$B$2,
  tblCalcSales[BusinessDate],"<"&($C$2+1),
  tblCalcSales[QualityStatus],"OK"
)
~~~

Công thức cộng NetVND theo **StoreID**, lọc BusinessDate từ B2 đến hết C2 bằng điều kiện **[B2, C2+1 ngày)**, và chỉ dùng dòng đã kiểm tra OK. Đối với cột timestamp có giờ thay vì Date, cần chuẩn hóa đúng múi giờ/ngày nghiệp vụ trước khi so.

**Tổng kỳ độc lập với danh sách cửa hàng trên Report:**

~~~excel
=SUMIFS(
  tblCalcSales[NetVND],
  tblCalcSales[BusinessDate],">="&$B$2,
  tblCalcSales[BusinessDate],"<"&($C$2+1),
  tblCalcSales[QualityStatus],"OK"
)
~~~

Kết quả dự kiến **1.430.000 VND**. Nếu Report chỉ có CH01 và CH02 thì B5+B6 cũng bằng 1.430.000. Nhưng nếu sau này nguồn có CH03 mà Report chưa thêm hàng, **tổng từ bảng cửa hàng hiển thị không còn đại diện cho toàn bộ phạm vi**; do đó cần đối soát với tổng kỳ độc lập.

**Tham chiếu $B$2 và $C$2** giữ ngày cố định khi sao chép công thức; **$A5** giữ cột cửa hàng A nhưng cho phép hàng thay từ 5 sang 6. Không dùng tham chiếu tương đối vô ý làm ô kỳ dịch theo hàng/cột.

### 6.3. PivotTable và PivotChart

Khi cần phân tích linh hoạt theo **cửa hàng × nhóm hàng**, tạo PivotTable từ **tblCalcSales**:

| Vùng Pivot | Trường/thiết lập |
|---|---|
| Rows | StoreID |
| Columns | CategoryAtSale |
| Values | **Sum of NetVND**, không phải Count |
| Filter | BusinessDate từ 05 đến 07/11/2026 |
| Filter | QualityStatus = OK theo chính sách |
| Grand Total | Phải đối soát **1.430.000 VND** |

Nếu NetVND bị lưu dưới dạng Text, Excel có thể dùng **Count** thay vì Sum khi thêm trường vào Values. Kiểm tra tên phép tổng hợp và kiểu số.

Nếu đã cập nhật Power Query, PivotTable không nhất thiết hiển thị ngay bản mới. Cần **Refresh All và xác nhận các query hoàn tất**, sau đó kiểm tra Pivot/PivotChart đã refresh theo cấu hình, số dòng và tổng tiền khớp. Dữ liệu đang hiển thị trong workbook có thể cũ dù người dùng vừa mở file.

### 6.4. Tránh tính KPI lần hai từ Raw

Report nên đọc **tblCalcSales**, không tự viết lại công thức trừ chiết khấu, hoàn, lọc trạng thái và ngày từ tblRawSales. Viết logic ở hai nơi khiến cùng tên KPI có thể cho kết quả khác nhau khi sửa chính sách.

Nếu cần thêm KPI **số đơn phân biệt**, không dùng COUNT(*) trên dòng bán. Excel 365 có thể dùng UNIQUE/FILTER khi khóa đơn rõ; Pivot Data Model hỗ trợ Distinct Count trong một số cấu hình. Nếu số đơn có thể trùng giữa nguồn, phải dùng **khóa đơn gồm source_system và order_id**, không chỉ OrderID.

## 7. Định dạng, bảo vệ và trách nhiệm người dùng

- Đơn vị phải sát giá trị: **1.430.000 VND** hoặc **1,43 triệu VND**, không viết 1,43 VND.
- Ngày nên hiển thị **dd/mm/yyyy** cùng ghi chú múi giờ nghiệp vụ; giá trị Date phải thực sự là Date, không phải chuỗi trông giống ngày.
- Tỷ lệ phần trăm có mẫu số rõ; không cộng phần trăm của các cửa hàng khi muốn tỷ lệ toàn công ty.
- Phân biệt ô **được phép nhập bộ lọc** với ô chứa công thức. Có thể dùng Data Validation và nhãn trực quan.
- Bảo vệ sheet Raw và vùng công thức quan trọng để giảm sửa nhầm; nhưng **Protect Sheet không thay thế phân quyền dữ liệu hoặc mã hóa**.
- Không lưu token API, mật khẩu hoặc thông tin khách hàng nhạy cảm trong workbook rồi trông chờ việc ẩn sheet là đủ an toàn.
- Khi gửi PDF hoặc ảnh chụp Report, giữ **đơn vị, kỳ, trạng thái và nguồn**; bản xuất không có tooltip vẫn phải hiểu được.

**Trang Report dành cho việc sử dụng chỉ số, không phải nơi sửa nguồn hoặc truy vết lỗi bằng chỉnh trực tiếp kết quả.** Khi có khiếu nại số liệu, phải lần theo Report → Calculations → Raw → bản nguồn đã nhận.

## 8. Các phép kiểm tra phải chạy trước khi phát hành

Một workbook có ba sheet nhưng không có quy trình **đối soát** vẫn có thể trình bày số liệu sai. Nên bố trí một vùng kiểm tra ngay trong Calculations và chỉ hiển thị **trạng thái tổng hợp** trên Report.

### 8.1. Danh sách kiểm tra tối thiểu

| Kiểm tra | Cách xác minh | Kết quả mẫu |
|---|---|---|
| Số dòng nhận | Đếm bản ghi tblRawSales, không tính tiêu đề | **6** |
| Số dòng xử lý | Đếm bản ghi tblCalcSales | **6** nếu không có bản ghi bị cách ly |
| Khóa dòng | Kiểm tra SourceSystem + OrderID + LineNo | **6 khóa duy nhất**, mỗi KeyMatches = 1 |
| Kiểu ngày | BusinessDate là Date, đúng múi giờ nghiệp vụ | Ngày 05–07/11/2026 |
| Kiểu tiền/số lượng | Number hợp lệ, không có NULL bắt buộc | Tất cả hợp lệ trong bộ mẫu |
| Công thức | Gross − Discount = Sales; Sales − Refund = Net | Đúng từng dòng |
| Tổng nguồn và tính toán | Đối soát số dòng, gross, chiết khấu, hoàn | Gross **1.820.000**, Discount **100.000**, Refund **290.000** |
| Tổng ròng | SUM NetVND | **1.430.000 VND** |
| Phân nhóm cửa hàng | Tổng CH01 + CH02 | **680.000 + 750.000 = 1.430.000** |
| Phân nhóm sản phẩm | Tổng ba nhóm | **530.000 + 700.000 + 200.000 = 1.430.000** |
| Trạng thái ngoại lệ | Đếm REVIEW và ghi mức ảnh hưởng | **0** theo dữ liệu học tập |
| Kỳ và phiên bản | Ngày bán và mốc hoàn được xác nhận | Ngày bán 05–07/11, hoàn đến hết 10/11 |

Không chỉ kiểm tra tổng tiền. Ví dụ một dòng bị mất và một dòng khác bị nhân đôi cùng số tiền có thể khiến tổng vẫn khớp. Vì vậy cần kiểm tra **tập khóa, số dòng, số lượng, trường hợp trùng và giá trị theo chiều phân tích**.

### 8.2. Công thức cân bằng số tiền

Trên tập dòng đã được duyệt, có thể dùng:

~~~excel
=SUM(tblCalcSales[GrossVND])
 -SUM(tblCalcSales[DiscountVND])
 -SUM(tblCalcSales[RefundVND])
 -SUM(tblCalcSales[NetVND])
~~~

Kết quả phải bằng **0 VND** theo công thức chỉ số của bài. Tuy nhiên phép kiểm tra này chỉ xác nhận **quan hệ đại số giữa các cột**, không phát hiện mọi lỗi nguồn, JOIN sai hoặc phân loại nhầm.

Với dòng cụ thể, có thể thêm cột kiểm tra:

~~~excel
=[@GrossVND]-[@DiscountVND]-[@RefundVND]-[@NetVND]
~~~

Nếu kết quả khác 0, một công thức hoặc giá trị đã sai. Nếu dòng bị lỗi kiểu và biểu thức trả thông báo lỗi Excel thay vì số, cần **xử lý dòng lỗi**, không diễn giải một lỗi công thức là 0 chênh lệch.

### 8.3. Xử lý dữ liệu không hợp lệ

Không tự xóa khỏi Raw. Quy trình hợp lý:

1. Ghi **nguồn, khóa dòng, batch/run_id và giá trị ban đầu**.
2. Phân loại lỗi: thiếu mã, trùng khóa, sai kiểu tiền, ngày không hợp lệ, hoàn vượt quy tắc hoặc danh mục chưa ánh xạ.
3. Tách **accepted / quarantined / excluded** theo chính sách được duyệt.
4. Ghi số dòng và giá trị bị ảnh hưởng; khi sửa phải giữ bằng chứng và mã lần xử lý lại.
5. Đối soát **Raw = Accepted + Quarantined + Excluded** theo phạm vi; nếu quy trình cho phép tái xử lý, kiểm tra một dòng không bị đếm hai lần.
6. Chỉ đánh dấu Report “Đã kiểm tra” khi các phép kiểm tra bắt buộc đạt; nếu phát hành bản sơ bộ, phải nêu ngoại lệ và ảnh hưởng.

**Không dùng IFERROR(...,0) không điều kiện.** Một giá bán nhập sai kiểu có thể làm toàn bộ dòng thành 0 và gây thiếu doanh thu. Nên hiển thị REVIEW, lý do và người phụ trách.

### 8.4. Vì sao không dùng COUNT thay số đơn?

Các hàm đếm phục vụ những câu hỏi khác nhau:

- **COUNT** đếm ô chứa số, không phù hợp cho mã đơn kiểu Text.
- **COUNTA** đếm ô không rỗng, nhưng một mã có thể xuất hiện trên nhiều dòng.
- **ROWS** trên cột của Excel Table đếm số dòng được chứa trong cột đó.
- **COUNTIFS** kiểm tra số lần xuất hiện của bộ khóa thỏa điều kiện.
- **COUNT(DISTINCT)** hoặc tương đương dùng cho số đơn/khách duy nhất theo grain, không thể thay bằng COUNT(*) trên dòng sản phẩm.

O101 có hai dòng nhưng chỉ **một đơn**. Nếu có nhiều hệ thống cùng sử dụng mã O101, phải định nghĩa khóa đơn **(SourceSystem, OrderID)** hoặc mã chuẩn được xác minh trước khi đếm.

## 9. Refresh workbook theo đúng thứ tự

Workbook không tự trở thành dữ liệu mới chỉ vì người dùng vừa mở file. Nên có một **quy trình refresh có kiểm soát**, ghi thời điểm và điều kiện thành công.

### 9.1. Quy trình bảy bước

1. **Xác minh nguồn:** tệp hoặc kết nối đúng, có đủ kỳ, không đang được ghi dở; kiểm tra tên cột và phiên bản.
2. **Refresh Raw:** query nhập hoàn tất, số dòng và kiểu dữ liệu được kiểm tra; ghi thông tin nguồn.
3. **Refresh Calculations:** query hoặc calculated columns cập nhật đủ dòng; chạy kiểm tra khóa, số tiền, trạng thái REVIEW.
4. **Đối soát:** tổng Gross, Discount, Refund, Net và chiều cửa hàng/nhóm đều khớp; làm rõ thay đổi so lần trước.
5. **Refresh Report:** PivotTable/PivotChart và các bộ lọc dùng dataset mới; không lẫn cache cũ.
6. **Kiểm tra metadata:** kỳ, đơn vị, cutoff của hoàn, mốc nguồn bao phủ, thời điểm refresh thành công, phiên bản báo cáo.
7. **Công bố:** khi chất lượng đạt; nếu nguồn chưa đầy đủ, ghi **Sơ bộ/Thiếu dữ liệu** theo quyết định nghiệp vụ, không gắn “Đã chốt” tùy tiện.

Trong một số cấu hình Excel, **Refresh All** có thể khởi chạy nhiều query và có tùy chọn refresh nền. Nút bấm được nhấn không chứng minh mọi query, Pivot và kết nối đã hoàn tất. Hãy kiểm tra trạng thái/lần cập nhật của từng nguồn và đối soát sau khi chạy.

### 9.2. Dữ liệu mới có thể không làm đổi KPI đang xem

Giả sử nguồn POS_A thêm dòng đã xác minh:

| SourceSystem | OrderID | LineNo | BusinessDate | StoreID | CategoryAtSale | Qty | UnitPriceVND | DiscountVND | RefundVND |
|---|---|---:|---|---|---|---:|---:|---:|---:|
| POS_A | O106 | 1 | 08/11/2026 | CH02 | Gia dụng | 1 | 120.000 | 0 | 0 |

Nếu đã refresh thành công và không thay đổi dòng trước:

- Raw và Calculations tăng từ **6 lên 7 dòng**.
- Gross, Sales và Net tăng thêm **120.000 VND**.
- Tổng NetVND của **05–08/11** là **1.550.000 VND**.
- Nhưng nếu Report vẫn đặt B2 = 05/11 và C2 = 07/11, KPI phải tiếp tục là **1.430.000 VND**.

Điều này giúp phân biệt **nguồn đã được làm mới** với **phạm vi kỳ báo cáo đang chọn**. Nếu Report đổi khi dữ liệu mới nằm ngoài kỳ, hãy kiểm tra bộ lọc, công thức hoặc trạng thái các dòng cũ.

### 9.3. Thay đổi công thức là một phiên bản nghiệp vụ

Giả sử phòng kinh doanh quyết định từ tháng 12 chỉ tiêu phải trừ thêm một loại phí. Không được sửa công thức NetVND trong Calculations và giữ nguyên nhãn “Doanh thu” trên Report mà không lưu **định nghĩa, thời điểm hiệu lực, phiên bản và ảnh hưởng dữ liệu lịch sử**.

Quy trình tối thiểu:

1. Chủ KPI phê duyệt công thức mới, tên KPI và phạm vi.
2. Người quản lý dữ liệu xác định cột phí có nguồn hợp lệ và có đủ lịch sử hay không.
3. Tạo phiên bản logic mới, thử trên tập dữ liệu có kết quả kỳ vọng.
4. Đối soát sự khác biệt so bản cũ, xác định kỳ nào cần tính lại.
5. Cập nhật nhãn công thức, metadata và báo cáo; giải thích nếu đã phát hành bản điều chỉnh.

**Sửa định nghĩa chỉ số khác với sửa lỗi nhập liệu.** Hai loại thay đổi cần log và cơ chế đối soát khác nhau.

## 10. Metadata: kỳ, nguồn, đơn vị và thời điểm cập nhật

Tại đầu hoặc cuối sheet Report nên có vùng metadata dễ đọc, không cần mở sheet Raw để biết KPI dùng dữ liệu nào.

~~~text
BÁO CÁO GIÁ TRỊ BÁN RÒNG SAU HOÀN — THEO COHORT

Kỳ dòng bán:          05–07/11/2026
Múi giờ nghiệp vụ:    Asia/Ho_Chi_Minh (UTC+07)
Đơn vị:               VND
Chỉ số:               GrossVND - DiscountVND - RefundVND
Phạm vi nguồn:        POS_A, dòng bán đã thanh toán
Mốc hoàn được chốt:   Hết ngày 10/11/2026
Trạng thái kiểm tra:  PASS, 0 dòng REVIEW
Đối soát tổng:        1.430.000 VND
Refresh thành công:   [đọc từ nhật ký lần chạy thực tế]
Phiên bản báo cáo:    [mã phiên bản đã công bố]
~~~

**Không điền thời gian giả cho các trường trong ngoặc vuông.** Trong workbook vận hành, mốc refresh phải đến từ **log hoặc metadata của lượt chạy thành công**, không phải một ô =NOW() tự thay đổi khi mở file.

| Thời gian | Câu hỏi nó trả lời |
|---|---|
| BusinessDate | Giao dịch được nhóm vào ngày nghiệp vụ nào? |
| Source cutoff | Tập hoàn hoặc nguồn nào đã được chốt đến đâu? |
| IngestedAt | Raw nhận dữ liệu lúc nào? |
| CalculatedAt | Bảng tính toán hoàn thành và kiểm tra lúc nào? |
| PivotRefreshedAt | Pivot/công cụ báo cáo dùng dữ liệu mới từ lúc nào? |
| PublishedAt | Bản số liệu nào đã được gửi cho người dùng lúc nào? |

Lúc người dùng mở workbook là **ViewedAt**, không phải bằng chứng nguồn đã đầy đủ. Một file có thể mở lúc 10:00 nhưng nguồn vẫn chỉ bao phủ đến hết ngày trước đó.

### Bản xuất và bản được chia sẻ

Khi gửi PDF, ảnh chụp hay trích một bảng sang email:

- Giữ **kỳ, đơn vị, tên KPI và trạng thái nguồn** gần số liệu.
- Có đường dẫn hoặc mô tả nguồn để người nhận biết báo cáo từ POS hay từ bảng đã sửa tay.
- Ghi phiên bản và thời điểm công bố nếu số liệu có thể điều chỉnh.
- Không để bản xuất mất bối cảnh hoàn được gắn theo cohort hoặc kỳ nguồn chưa chốt.

Nếu có thông tin khách hàng, mã định danh cá nhân hoặc dữ liệu nhạy cảm, chỉ chia sẻ theo phạm vi quyền được duyệt. **Ẩn sheet hoặc Protect Sheet không phải một cơ chế bảo mật dữ liệu đáng tin cậy** khi người dùng đã có quyền nhận bản workbook chứa dữ liệu.

## 11. Những lỗi công thức và cấu trúc thường gặp

### 11.1. Tham chiếu tương đối và tuyệt đối

| Công thức chứa | Sao chép xuống | Sao chép sang phải |
|---|---|---|
| A5 | Đổi số hàng | Đổi cột |
| $A5 | Đổi hàng, giữ cột A | Giữ cột A |
| A$5 | Giữ hàng 5 | Đổi cột |
| $A$5 | Giữ cả hàng và cột | Giữ cả hàng và cột |

Với Report, ô ngày B2/C2 thường cần giữ cố định; mã cửa hàng tại A5 cần đổi thành A6 khi sao chép xuống. Nếu tham chiếu sai, mỗi dòng báo cáo có thể lọc **một kỳ khác nhau** mà không có cảnh báo.

### 11.2. Ngày và tiền dưới dạng Text

Chuỗi **"05/11/2026"** có thể trông như ngày nhưng không nhất thiết là Date trong Excel. Tương tự, **"150000"** là Text không chắc được các hàm SUM hoặc SUMIFS xử lý giống Number. Nên định kiểu ở lớp nhập, kiểm tra kiểu ở Calculations, rồi mới cho vào Report.

### 11.3. Lỗi Excel có ý nghĩa cần xử lý

| Lỗi | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **#VALUE!** | Kiểu không phù hợp hoặc tính với chuỗi | Kiểm tra cột nguồn và chuyển kiểu có kiểm soát |
| **#N/A** | Tra cứu mã/danh mục không có kết quả | Quản lý unmapped, không gắn nhầm nhóm |
| **#REF!** | Phạm vi/bảng/cột đã bị xóa hoặc đổi | Sửa tham chiếu đúng nguồn, kiểm tra toàn workbook |
| **#DIV/0!** | Mẫu số bằng 0 | Dùng quy tắc không áp dụng, không giả định 0% |
| Tổng khác nhau giữa Pivot và SUMIFS | Pivot cache cũ, filter khác, dùng Count thay Sum | Kiểm tra refresh, điều kiện lọc và loại giá trị |

Không đặt một SUM toàn bộ Raw cạnh tổng nhóm của Report rồi gọi là hai phép tính tương đương nếu Report đang lọc kỳ hoặc chất lượng. Hai phép đối soát phải có **cùng phạm vi**.

### 11.4. SUBTOTAL và tổng khi lọc

**SUM** cộng mọi giá trị trong phạm vi; **SUBTOTAL** có thể phản ánh bộ lọc và cách ẩn hàng tùy mã hàm. Nếu người dùng đang lọc chỉ CH01, một tổng của các dòng hiển thị có thể khác **tổng toàn chuỗi**. Phải ghi rõ trên Report là **“Tổng phạm vi đang chọn”** hay **“Tổng toàn bộ kỳ”**; không tráo đổi hai nhãn.

### 11.5. Trộn nguồn khác grain

Một bảng doanh thu theo **dòng đơn** và bảng tồn kho theo **snapshot cuối ngày** không nên JOIN trực tiếp theo sản phẩm/ngày rồi SUM cả hai. Một sản phẩm có nhiều dòng đơn sẽ nhân số tồn kho snapshot. Tách dữ liệu theo grain và tính ở mức phù hợp trước khi trình bày; workbook ba lớp là khung trách nhiệm, không phải giấy phép gộp mọi loại fact vào một Table.

## 12. Quy trình xây dựng workbook từ đầu

Một nhóm BI có thể dùng quy trình sau:

1. **Đặt câu hỏi báo cáo:** doanh thu loại nào, theo cửa hàng/nhóm, kỳ nào, hạn cập nhật nào?
2. **Chốt grain và khóa:** một dòng sản phẩm đã thanh toán; (SourceSystem, OrderID, LineNo) trong bộ mẫu.
3. **Chuẩn bị nguồn:** giữ tệp/snapshot gốc nếu cần kiểm toán; ghi tên hệ thống, khoảng dữ liệu và mốc chốt.
4. **Tạo Raw:** dùng Get Data hoặc import có kiểm soát; định kiểu mã, ngày, số tiền; tạo tblRawSales.
5. **Tạo Calculations:** dùng query tham chiếu Raw hoặc bảng công thức có quy trình đồng bộ; tạo GrossVND, SalesVND, NetVND, MonthStart và kiểm tra chất lượng.
6. **Đối soát:** số dòng, khóa, kiểu, Gross/Discount/Refund/Net, chi tiết theo cửa hàng và nhóm.
7. **Tạo Report:** nhập ngày đầu/cuối, đặt tên đơn vị, SUMIFS/Pivot và biểu đồ; giữ metadata nguồn.
8. **Thử nạp mới:** thêm dòng O106, kiểm tra ngày ngoài kỳ và ngày trong kỳ để không lẫn hiệu ứng refresh với filter.
9. **Thử ngoại lệ:** trùng khóa, mã thiếu, tiền Text, file nguồn đổi schema; xem workbook có cảnh báo không.
10. **Nghiệm thu/phát hành:** chủ nghiệp vụ duyệt KPI; người quản lý dữ liệu xác nhận nguồn, chất lượng và phiên bản công bố.

### Checklist bàn giao

| Nội dung kiểm tra | Kết quả cần đạt |
|---|---|
| Sheet Raw đúng chức năng | Không có KPI/hàng tổng chỉnh tay trong bảng nguồn |
| Tên Table ổn định | tblRawSales và tblCalcSales được gọi đúng |
| Dữ liệu đúng kiểu | Ngày là Date, tiền là Number, mã là Text khi cần |
| Khóa dòng đủ phạm vi | Có kiểm tra trùng và cách xử lý |
| Công thức có thể tái tạo | Không phụ thuộc kéo tay một phần hoặc dán giá trị |
| Mọi dòng mới được tính | Số dòng/khóa theo query đã được đối soát |
| Tổng nghiệp vụ đúng | Gross 1.820.000; Discount 100.000; Refund 290.000; Net 1.430.000 VND |
| Tổng theo chiều khớp | CH01 + CH02 và ba nhóm đều = 1.430.000 |
| Report có kỳ, đơn vị và nguồn | Có, cùng mốc hoàn và trạng thái kiểm tra |
| Refresh thực sự hoàn tất | Query/Pivot có kiểm tra sau lần chạy thành công |
| Metadata có phiên bản | Có log/phiên bản cho lần công bố |
| Quyền và chia sẻ được xét | Không lộ credential/dữ liệu nhạy cảm |
| Người mới có thể vận hành | Có hướng dẫn lỗi/refresh và người chịu trách nhiệm |

## 13. Khi nào workbook ba lớp chưa đủ?

Workbook là công cụ phù hợp cho nhiều báo cáo nhỏ/vừa, nhưng **không thay thế hệ thống dữ liệu được quản trị** khi yêu cầu tăng.

Cân nhắc chuyển lớp xử lý sang warehouse/data mart khi:

- Nhiều người đồng thời sửa/refresh gây xung đột phiên bản.
- Dữ liệu quá lớn, thời gian tải và tính toán không đáp ứng hạn báo cáo.
- Nguồn có CDC, lịch sử SCD hoặc hoàn về trễ đòi hỏi replay thường xuyên.
- Cần phân quyền theo hàng/cột và kiểm toán chi tiết các thao tác.
- Nhiều workbook cùng viết lại KPI, phát sinh định nghĩa không đồng nhất.
- Có nhu cầu backfill, kiểm soát chất lượng và phát hành lịch sử ở quy mô doanh nghiệp.

Khi chuyển, ba trách nhiệm vẫn giữ nguyên: Raw tương ứng **landing**, Calculations tương ứng **staging/curated hoặc semantic KPI**, và Report là **lớp tiêu thụ**. Excel có thể tiếp tục làm công cụ trình bày nếu dữ liệu đã được quản trị ở nguồn bên ngoài.

## 14. Bài tập thực hành

### Bài 1 — Xác định trách nhiệm của mỗi sheet

Một file đang chứa giao dịch, cột doanh thu, PivotTable và biểu đồ trong cùng trang. Người dùng sửa giá ở một dòng POS để khớp mục tiêu và thêm một lô dữ liệu mới nhưng quên kéo công thức.

Hãy trả lời:

1. Điều gì có thể sai và vì sao lỗi khó phát hiện?
2. Dữ liệu nguồn, công thức và biểu đồ nên nằm ở các lớp nào?
3. Người xem được thay điều gì khi sử dụng Report; phần nào không được sửa tùy tiện?
4. Cần lưu những thông tin nào để giải thích số liệu tại lần phát hành?

### Bài 2 — Tính và đối soát

Dùng sáu dòng POS_A ở mục 3:

1. Tính GrossVND, SalesVND và NetVND từng dòng.
2. Tính tổng Gross, Discount, Sales, Refund và Net.
3. Tính Net theo CH01, CH02.
4. Tính Net theo Phụ kiện, Thời trang, Gia dụng.
5. Giải thích vì sao có 6 dòng bán nhưng chỉ 5 đơn phân biệt.

### Bài 3 — Viết công thức Table

Giả sử tblCalcSales đã có các cột Qty, UnitPriceVND, DiscountVND, RefundVND, GrossVND, SalesVND, NetVND, BusinessDate, StoreID, QualityStatus.

1. Viết công thức structured references tính GrossVND, SalesVND và NetVND.
2. Viết công thức lấy MonthStart.
3. Viết SUMIFS ở Report!B5 tính NetVND cho cửa hàng trong A5, ngày bắt đầu B2 và kết thúc C2, chỉ lấy dòng OK.
4. Giải thích ý nghĩa của $A5, $B$2 và $C$2.

### Bài 4 — Phát hiện sai kiểu và trùng khóa

Giả sử nguồn gửi hai bản ghi cùng khóa **POS_A/O101/1** do retry. Một dòng khác có UnitPriceVND là chuỗi không thể chuyển sang Number.

1. Dùng điều kiện nào để phát hiện hai bản ghi trùng?
2. Vì sao không chỉ chọn Remove Duplicates và IFERROR(...,0)?
3. Khi cách ly lỗi, cần lưu những trường nào để đối soát Raw với các dòng đã chấp nhận?
4. Khi nào báo cáo được đánh dấu chính thức?

### Bài 5 — Kiểm tra refresh và kỳ dữ liệu

Nguồn nhận thêm **O106-1** ngày **08/11/2026**, CH02, Gia dụng, Qty = 1, UnitPriceVND = 120.000, không chiết khấu hoặc hoàn.

1. Tổng NetVND kỳ **05–08/11** sau refresh là bao nhiêu?
2. Kỳ **05–07/11** đã chọn trên Report vẫn có giá trị nào?
3. Nếu Raw có 7 dòng nhưng Pivot chưa thấy O106, cần kiểm tra những bước nào?
4. Vì sao không thể hiển thị “Cập nhật đến lúc mở file” làm mốc dữ liệu nguồn?

### Bài 6 — Thiết kế Report cho quản lý cửa hàng

Lập bố cục tối giản gồm bộ lọc kỳ, bán sau chiết khấu, hoàn, NetVND, bảng theo cửa hàng/nhóm, trạng thái lỗi và metadata nguồn. Giải thích cách ghi nhãn để người dùng hiểu **RefundVND được gắn với dòng bán gốc, chốt đến hết 10/11**, chứ không phải doanh thu theo ngày hoàn thực tế.

### Gợi ý tự đối chiếu

- **Bài 1:** Sửa Raw làm mất dấu vết; công thức không đủ dòng gây thiếu tiền; bảng dữ liệu có thể lẫn tổng. Đặt nguồn ở Raw, công thức/kiểm tra ở Calculations, KPI/Pivot/biểu đồ ở Report. Người dùng chỉ đổi tham số được phép; giữ mốc nguồn, cutoff, định nghĩa và phiên bản.
- **Bài 2:** Gross từng dòng **300.000, 400.000, 150.000, 420.000, 350.000, 200.000**. Sales lần lượt **280.000, 400.000, 150.000, 390.000, 300.000, 200.000**. Net lần lượt **280.000, 400.000, 0, 250.000, 300.000, 200.000**. Tổng Gross **1.820.000**, Discount **100.000**, Sales **1.720.000**, Refund **290.000**, Net **1.430.000 VND**. CH01 **680.000**, CH02 **750.000**; Phụ kiện **530.000**, Thời trang **700.000**, Gia dụng **200.000**. O101 có hai dòng thuộc cùng một đơn.
- **Bài 3:** Gross **=[@Qty]*[@UnitPriceVND]**; Sales **=[@GrossVND]-[@DiscountVND]**; Net **=[@SalesVND]-[@RefundVND]**; MonthStart **=DATE(YEAR([@BusinessDate]),MONTH([@BusinessDate]),1)**. SUMIFS giống mục 6.2. Dấu $ cố định cột/hàng để công thức vẫn dùng cùng kỳ khi sao chép.
- **Bài 4:** Kiểm tra khóa ghép SourceSystem + OrderID + LineNo và kiểu Number trước phép tính. Không xóa/sửa 0 khi thiếu căn cứ. Lưu khóa, giá trị nguồn, run_id, loại lỗi, số lượng/giá trị ảnh hưởng, người xử lý và trạng thái xử lý. Chỉ công bố sau khi chất lượng đạt, hoặc bản sơ bộ có người phê duyệt và cảnh báo.
- **Bài 5:** Sau O106, tổng **05–08/11 = 1.550.000 VND**; kỳ **05–07/11 = 1.430.000 VND**. Xác nhận Raw đã nhận, Calculations có cột tính cho dòng mới, Pivot đã refresh và bộ lọc không loại 08/11. Giờ mở file không thể chứng minh nguồn đầy đủ.
- **Bài 6:** Tiêu đề và kỳ/đơn vị ở đầu; KPI và bảng/biểu đồ ở giữa; nguồn, cutoff hoàn, thời gian refresh và trạng thái ở nơi dễ thấy. Nên ghi **“Giá trị bán ròng sau hoàn theo cohort dòng bán”**, không đặt tên mơ hồ khiến người xem hiểu là doanh thu theo ngày hoàn.

**Ghi nhớ:** Workbook BI cần có thể **truy vết, tính lại và giải thích**, không chỉ tạo được PivotChart. **Raw** giữ dữ liệu nhận và bối cảnh nguồn; **Calculations** là nơi kiểm soát kiểu, khóa, công thức và chất lượng; **Report** hiển thị dữ liệu đã nghiệm thu theo kỳ, đơn vị và bộ lọc rõ ràng. Khi tách ba trách nhiệm và thực hiện đối soát sau mỗi lần refresh, số liệu Excel trở thành đầu vào đáng tin cậy cho quyết định kinh doanh thay vì bảng tính phụ thuộc thao tác thủ công.



