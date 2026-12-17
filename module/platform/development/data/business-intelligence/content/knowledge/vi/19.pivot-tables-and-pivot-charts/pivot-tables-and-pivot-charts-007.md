# Lọc đồng bộ nhiều PivotTable bằng slicer và timeline

## 1. Tình huống: ba bảng tổng hợp phải trả lời cùng một câu hỏi

Giả sử quản lý kinh doanh mở một dashboard Excel gồm ba góc nhìn: **doanh thu theo vùng**, **số đơn theo kênh** và **doanh thu theo kênh**. Khi chọn vùng **Bắc** và tháng **10/2026**, cả ba bảng và các PivotChart tương ứng phải phản ánh **cùng một tập đơn thuộc vùng Bắc trong tháng 10**. Nếu chỉ một PivotTable thay đổi còn hai bảng kia giữ số toàn công ty, dashboard có thể trông hợp lý nhưng dẫn đến kết luận sai.

Trong **BUSINESS_INTELLIGENCE**, đồng bộ bộ lọc là yêu cầu nghiệp vụ, không chỉ là tính năng giao diện: **mọi KPI đang được so sánh phải dùng cùng kỳ, cùng phạm vi và cùng phiên bản dữ liệu**, trừ những chỉ số được ghi rõ có mẫu số cố định. Excel hỗ trợ thao tác lọc trực quan bằng:

- **Slicer**: bộ lọc dạng nút cho trường phân loại như vùng, kênh, cửa hàng; người dùng chọn một hoặc nhiều giá trị.
- **Timeline**: bộ lọc tương tác dành cho **trường ngày hợp lệ** trong PivotTable, chọn một khoảng ngày ở mức năm, quý, tháng hoặc ngày tùy khả năng giao diện.
- **Report Connections / PivotTable Connections**: nơi xác định **những PivotTable nào được điều khiển bởi slicer hoặc timeline**.
- **PivotChart**: biểu đồ gắn với PivotTable, thường phản ánh bộ lọc và nội dung tổng hợp của PivotTable nguồn khi dữ liệu được làm mới đúng cách.

Vì vậy, bài học thuộc chương **PivotTable và PivotChart** tập trung vào cách thiết lập **liên kết bộ lọc có kiểm soát** để tạo bảng tính và dashboard phục vụ ra quyết định. Nội dung có thể làm nền tảng cho các nguyên tắc filter context khi chuyển sang Power BI, Tableau hoặc Looker; cách cấu hình từng công cụ không hoàn toàn giống Excel.

**Sau bài này, người học có thể:**

1. Chuẩn hóa một bảng dữ liệu nguồn đủ điều kiện tạo PivotTable và timeline.
2. Tạo nhiều PivotTable và PivotChart cùng **PivotCache** hoặc cùng **Data Model/connection tương thích**.
3. Dùng **Insert Slicer**, **Insert Timeline** và **Report Connections** để đồng bộ lọc vùng và thời gian.
4. Kiểm tra bằng số học rằng cả ba KPI thực sự phản ánh cùng lựa chọn.
5. Chẩn đoán PivotTable không hiện trong danh sách kết nối, slicer chỉ lọc một bảng, timeline không tạo được hoặc số cũ còn sau refresh.
6. Thiết kế trạng thái bộ lọc, ngữ cảnh thời gian và kiểm thử trước khi phát hành báo cáo Excel.

## 2. Cơ chế hoạt động: slicer, timeline và PivotCache

### 2.1. Vì sao chung bảng dữ liệu chưa chắc đủ?

Khi Excel tạo một PivotTable từ dữ liệu, nó sử dụng một cấu trúc lưu dữ liệu phục vụ tổng hợp gọi là **PivotCache** (với PivotTable dựa trên nguồn worksheet thông thường). Các PivotTable **chia sẻ cùng PivotCache** thường có thể được một slicer hoặc timeline điều khiển cùng lúc. Nếu chúng dùng **PivotCache khác nhau**, một slicer bình thường không tự liên kết sang PivotTable kia, kể cả khi hai bảng **nhìn như cùng nguồn**.

Với PivotTable dựa trên **Data Model/OLAP**, cơ chế kết nối khác PivotCache worksheet, nhưng nguyên tắc vẫn là: các báo cáo phải sử dụng **kết nối/mô hình tương thích được công cụ cho phép chia sẻ bộ lọc**. Không nên hiểu rằng chỉ cần tên cột giống nhau là có thể kết nối.

| Thành phần | Chức năng | Điều kiện cần chú ý |
| --- | --- | --- |
| **Excel Table** | Lưu dòng giao dịch nguồn, tự mở rộng khi thêm dòng trong bảng | Mỗi cột một thuộc tính, header nhất quán, kiểu dữ liệu đúng |
| **PivotCache** | Dữ liệu/cache cho một hoặc nhiều PivotTable thường | Các PivotTable muốn dùng chung slicer cần chia sẻ cache phù hợp |
| **PivotTable** | Tổng hợp theo Rows, Columns, Values, Filters | Grain và phép tổng hợp của KPI phải được định nghĩa đúng |
| **PivotChart** | Trực quan hóa kết quả PivotTable | Theo lọc của PivotTable liên kết; phải kiểm tra kết quả và cách làm mới |
| **Slicer** | Lọc giá trị rời rạc của một trường | Cần chọn những PivotTable sẽ nhận bộ lọc |
| **Timeline** | Lọc khoảng thời gian từ trường date | Trường nguồn phải là ngày hợp lệ, cùng mô hình/kết nối cho các bảng liên quan |

**Cách tạo đáng tin trong bài này:** tạo PivotTable thứ nhất từ một Excel Table đã chuẩn hóa, sau đó **sao chép PivotTable đó** để tạo các bảng thứ hai và thứ ba rồi đổi cách bố trí trường. Việc sao chép một PivotTable hiện có thường giúp các bảng chia sẻ cùng PivotCache. Không cần tự tạo ba PivotTable từ ba vùng nguồn khác nhau để làm cùng dashboard.

### 2.2. Hai bộ lọc có thể hoạt động đồng thời

Nếu slicer lọc `Region = Bắc` và timeline lọc `SaleDate thuộc tháng 10/2026` thì phạm vi của các PivotTable được kết nối là:

```text
Tập dữ liệu đang xem
 = Các dòng đã được cho phép theo quyền/phạm vi nguồn
   ∩ Region = Bắc
   ∩ SaleDate thuộc khoảng tháng 10/2026
   ∩ Các bộ lọc báo cáo khác đang áp dụng
```

Đây là **giao của các điều kiện**, không phải phép hợp. Khi chọn thêm vùng Nam trong slicer, phạm vi vùng trở thành `Bắc HOẶC Nam`, nhưng vẫn giao với tháng đã chọn trên timeline.

**Đồng bộ không đồng nghĩa xóa các bộ lọc khác.** Một PivotTable có thể có filter riêng trong Rows/Columns/Filters; slicer và timeline không nhất thiết tự hủy những filter đó. Nếu ba PivotTable cho ra phạm vi khác nhau, cần kiểm tra cả **trạng thái lọc cục bộ**.

## 3. Chuẩn bị nguồn: một dòng một đơn, ngày phải là ngày Excel thật

Ví dụ dưới đây là **dữ liệu giả định phục vụ học tập**, không phải số thực của một doanh nghiệp. Có **12 đơn hoàn tất duy nhất**, phát sinh trong **09/2026** và **10/2026**, cùng phạm vi hai vùng Bắc/Nam và hai kênh WEB/STORE. Số tiền được tính bằng **triệu VND thuần chưa VAT**, đã áp dụng chính sách hoàn/giảm trừ tương ứng. Mỗi dòng là một đơn, nên **Count of OrderID** đúng bằng số đơn trong bài tập. Trong hệ thống bán hàng theo dòng hàng, giả định này cần được kiểm tra lại.

Tạo sheet `Sales` có năm trường:

| Cột | Trường | Kiểu/khoảng giá trị |
| --- | --- | --- |
| A | `OrderID` | Text, mỗi đơn một mã duy nhất |
| B | `SaleDate` | Ngày Excel thực, theo ngày nghiệp vụ Việt Nam |
| C | `Region` | Text: Bắc, Nam |
| D | `Channel` | Text: WEB, STORE |
| E | `NetRevenueM` | Số, đơn vị **triệu VND**, có thể bằng 0 nếu hợp lệ |

Nhập dữ liệu sau, với `SaleDate` phải được Excel nhận là **Date** chứ không phải chuỗi văn bản:

| OrderID | SaleDate | Region | Channel | NetRevenueM |
| --- | --- | --- | --- | ---: |
| O01 | 03/09/2026 | Bắc | WEB | 100 |
| O02 | 05/09/2026 | Bắc | STORE | 200 |
| O03 | 08/09/2026 | Nam | WEB | 150 |
| O04 | 12/09/2026 | Nam | STORE | 250 |
| O05 | 18/09/2026 | Bắc | WEB | 300 |
| O06 | 27/09/2026 | Nam | STORE | 200 |
| O07 | 02/10/2026 | Bắc | WEB | 180 |
| O08 | 06/10/2026 | Bắc | STORE | 120 |
| O09 | 10/10/2026 | Nam | WEB | 220 |
| O10 | 15/10/2026 | Nam | STORE | 280 |
| O11 | 21/10/2026 | Bắc | WEB | 400 |
| O12 | 29/10/2026 | Nam | STORE | 200 |

Chọn toàn bộ vùng gồm header, dùng **Insert → Table** hoặc `Ctrl+T`, đánh dấu `My table has headers`, sau đó đặt tên trong **Table Design → Table Name** là **`tblSales`**.

### 3.1. Kiểm soát dữ liệu đầu vào trước khi tạo PivotTable

- Không có hàng tiêu đề phụ, dòng tổng thủ công, ô gộp hoặc dòng trống xen vào bảng.
- Cột `SaleDate` dùng kiểu ngày Excel; định dạng `dd/mm/yyyy` chỉ thay **cách nhìn**, không tự chuyển text thành ngày.
- `OrderID` không rỗng và không trùng trong phạm vi nguồn; nếu thực tế mã đơn chỉ duy nhất theo tenant, phải thêm tenant vào khóa.
- `NetRevenueM` là số có cùng đơn vị; không cộng số text, đơn vị VND và triệu VND như thể chúng cùng đơn vị.
- `Region`, `Channel` dùng mã/nhãn chuẩn, không bị chia thành hai giá trị do khoảng trắng hoặc lỗi nhập.
- Hai tháng trong ví dụ được **giả định đã hoàn tất và đối soát**; PivotTable không tự chứng minh nguồn có đủ các đơn của kỳ.

Các số kiểm soát độc lập:

| Phạm vi | Số đơn | Doanh thu (triệu VND) |
| --- | ---: | ---: |
| Tháng 09/2026 | **6** | **1.200** |
| Tháng 10/2026 | **6** | **1.400** |
| **Cả hai tháng** | **12** | **2.600** |
| Vùng Bắc, cả hai tháng | **6** | **1.300** |
| Vùng Nam, cả hai tháng | **6** | **1.300** |
| Kênh WEB, cả hai tháng | **6** | **1.350** |
| Kênh STORE, cả hai tháng | **6** | **1.250** |

Doanh thu chung kiểm tra bằng `100+200+150+250+300+200+180+120+220+280+400+200=2.600` triệu VND. Phân kênh kiểm tra `1.350+1.250=2.600`; phân vùng kiểm tra `1.300+1.300=2.600`.

## 4. Tạo ba PivotTable chia sẻ cùng nguồn và cùng PivotCache

### 4.1. PivotTable thứ nhất: doanh thu theo vùng

1. Chọn một ô trong `tblSales`.
2. Vào **Insert → PivotTable** (giao diện có thể khác giữa các phiên bản Excel).
3. Nguồn phải là `tblSales`; chọn sheet mới `Pivot_Region` hoặc vị trí trống thích hợp.
4. Trong **PivotTable Fields**, đưa `Region` vào **Rows** và `NetRevenueM` vào **Values**.
5. Mở **Value Field Settings** và xác nhận phép tính là **Sum**, không phải **Count**. Đổi nhãn hiển thị thành `Doanh thu thuần (triệu VND)` nếu thích hợp.
6. Đặt tên PivotTable, ví dụ **`ptRevenueRegion`**, trong phần tùy chọn của PivotTable để dễ nhận diện trong cửa sổ kết nối.

Không áp filter nào, bảng phải cho:

| Region | Sum of NetRevenueM |
| --- | ---: |
| Bắc | **1.300** |
| Nam | **1.300** |
| **Grand Total** | **2.600** |

### 4.2. PivotTable thứ hai: số đơn theo kênh

1. **Sao chép PivotTable thứ nhất** sang một sheet/vùng trống có đủ không gian (ví dụ `Pivot_ChannelOrders`); đặt tên **`ptOrdersChannel`**.
2. Trong Field List của **bản sao**, bỏ `Region` khỏi Rows; đưa `Channel` vào Rows.
3. Thay trường Values bằng `OrderID`, mở Value Field Settings chọn **Count**.
4. Kiểm tra tổng **12 đơn**, trong đó WEB **6** và STORE **6**.

Vì đây là bản sao của PivotTable đầu, trường hợp PivotTable worksheet thông thường **chia sẻ PivotCache** sẽ dễ được cùng slicer điều khiển. Không tự tạo PivotTable thứ hai từ một workbook khác hoặc một bảng được copy độc lập rồi giả định nó luôn có thể liên kết.

### 4.3. PivotTable thứ ba: doanh thu theo kênh

1. Sao chép tiếp một PivotTable cùng cache sang sheet/vùng trống, đặt tên **`ptRevenueChannel`**.
2. Đưa `Channel` vào Rows; Values là **Sum of NetRevenueM**.
3. Không lọc riêng bất kỳ nhóm nào; xác nhận WEB **1.350**, STORE **1.250**, tổng **2.600** triệu.

Kết quả ba PivotTable có thể khác **cách nhóm**, nhưng phải dùng cùng **tập dòng nguồn đang được phép xem** khi áp slicer/timeline chung.

### 4.4. Tạo PivotChart gắn với PivotTable

Tại `ptRevenueRegion`, chọn **PivotTable Analyze → PivotChart** để tạo biểu đồ thanh theo vùng; tại `ptRevenueChannel` tạo biểu đồ cột theo kênh. Tùy phiên bản, mục này cũng có thể nằm dưới **Insert**.

- Biểu đồ doanh thu vùng có thể dùng **thanh ngang** khi so quy mô.
- Biểu đồ doanh thu kênh có thể dùng **cột** hoặc thanh; nếu chỉ có hai kênh, tránh trang trí phức tạp.
- Đặt đơn vị **triệu VND**, trục giá trị phù hợp và tiêu đề có thể đọc được.
- Không nhầm **PivotChart** gắn với PivotTable với biểu đồ thường tham chiếu một vùng ô cố định: biểu đồ thường có thể không mở rộng hoặc phản ứng như mong muốn khi cấu trúc PivotTable đổi.

**Lưu ý kỹ thuật:** cần để các PivotTable và vùng chart đủ khoảng trống để mở rộng khi vùng/kênh thay đổi. Hai PivotTable đặt sát nhau có thể gây lỗi ghi đè khi refresh.

## 5. Chèn slicer để lọc vùng và kết nối cả ba PivotTable

### 5.1. Chèn slicer Region

1. Chọn một ô trong `ptRevenueRegion`.
2. Mở **PivotTable Analyze** (có thể hiển thị là **Analyze** hoặc **Options** trong một số phiên bản) và chọn **Insert Slicer**.
3. Tích chọn trường **`Region`**, bấm OK. Một slicer với các nút **Bắc** và **Nam** xuất hiện.
4. Đặt tên hiển thị như **“Vùng kinh doanh”**; bố trí ở khu vực bộ lọc chung của dashboard.

Ngay lúc mới tạo, slicer thường chỉ gắn với **PivotTable đang được chọn**. Vì vậy, **chèn xong không có nghĩa đã đồng bộ**.

### 5.2. Bật Report Connections

1. Chọn slicer hoặc bấm chuột phải vào slicer.
2. Tìm **Report Connections** (hoặc **PivotTable Connections**, tên có thể thay đổi theo bản Excel).
3. Tích chọn đủ ba PivotTable:
   - `ptRevenueRegion`
   - `ptOrdersChannel`
   - `ptRevenueChannel`
4. Bấm OK, chọn **Bắc** trên slicer.
5. Kiểm tra **cả ba** bảng và hai PivotChart đều đổi.

**Kết quả khi slicer = Bắc, timeline chưa giới hạn tháng:**

| Thành phần | Giá trị kỳ vọng |
| --- | --- |
| `ptRevenueRegion` | Bắc **1.300 triệu**, không còn số Nam trong phạm vi hiển thị thông thường |
| `ptOrdersChannel` | WEB **4 đơn**, STORE **2 đơn**, tổng **6 đơn** |
| `ptRevenueChannel` | WEB **980 triệu**, STORE **320 triệu**, tổng **1.300 triệu** |
| Hai PivotChart | Phản ánh phạm vi Bắc tương ứng với PivotTable nguồn |

Kiểm tra tiền kênh WEB vùng Bắc: `100+300+180+400=980` triệu. STORE vùng Bắc: `200+120=320` triệu. Hai phần cộng đúng `1.300`. Nếu bảng đếm đơn vẫn hiển thị 12 sau khi chọn Bắc, khả năng cao **chưa kết nối slicer tới `ptOrdersChannel`** hoặc còn vấn đề nguồn/logic.

### 5.3. Chọn nhiều giá trị và xóa bộ lọc

Slicer thường hỗ trợ nút **Multi-Select** hoặc thao tác chọn nhiều mục (cách bấm phụ thuộc thiết bị và phiên bản). Nếu chọn **Bắc và Nam**, phạm vi trở về toàn hai vùng của ví dụ: tổng **2.600 triệu**, 12 đơn khi timeline đang mở cả hai tháng.

Nút **Clear Filter** trên slicer bỏ điều kiện **của slicer đó**; không bảo đảm xóa những filter riêng khác đang tồn tại trên từng PivotTable. Trước khi chụp màn hình gửi báo cáo, luôn xác nhận trạng thái lựa chọn và các filter khác.

### 5.4. Vì sao một PivotTable không hiện trong Report Connections?

Các nguyên nhân thường gặp:

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý hợp lý |
| --- | --- | --- |
| `ptOrdersChannel` không có trong danh sách | Dùng PivotCache khác hoặc khác Data Model/connection | Xác minh nguồn; tạo lại bằng **sao chép PivotTable cùng cache** hoặc cùng mô hình tương thích |
| Bảng có mặt nhưng chưa được tích | Chưa thiết lập kết nối | Tích chọn và thử lại một giá trị đơn |
| Đã tích nhưng số vẫn khác | Filter cục bộ, kiểu Values khác, nguồn chưa refresh, cấu hình Field | Xóa/làm rõ filter riêng, so grain và phép tổng hợp |
| Trường `Region` không có hoặc tên khác | Mô hình khác, nguồn/snapshot khác | Chuẩn hóa schema, nguồn và quyền trước khi liên kết |
| Chỉ chart thay đổi một phần | Chart gắn một PivotTable khác hoặc là biểu đồ thường | Xác định PivotTable nguồn thực của từng PivotChart |

**Không sửa bằng cách tạo ba slicer độc lập và đặt chúng cạnh nhau như thể đã đồng bộ.** Người dùng có thể chọn Bắc ở slicer đầu nhưng quên hai slicer còn lại; dashboard sẽ trở nên không nhất quán.

## 6. Chèn timeline lọc ngày và kết nối nhiều PivotTable

### 6.1. Điều kiện trước khi tạo timeline

Trường `SaleDate` cần chứa **ngày Excel thực** có thể được PivotTable nhận diện là trường ngày; không phải chuỗi như `"05/10/2026"`. Nếu nhập từ CSV, dùng Power Query hoặc công cụ chuyển kiểu để xác nhận ngày/tháng và múi giờ nguồn trước khi tạo PivotTable.

Ngoài ra:

- Không để text bất thường, lỗi hoặc các giá trị nguồn gây thất bại nhận diện ngày trong trường dùng cho timeline.
- Các PivotTable dự kiến kết nối sử dụng cùng field ngày trong **cùng cache/connection hỗ trợ**.
- Kỳ mong muốn đã nằm trong dữ liệu cache sau refresh.
- Timeline là **bộ lọc phạm vi ngày**, không tự tạo những ngày chưa có giao dịch và không chứng minh kỳ đã đủ dữ liệu.

### 6.2. Thao tác Insert Timeline

1. Chọn một ô PivotTable thuộc nhóm đã dùng chung cache.
2. Chọn **PivotTable Analyze → Insert Timeline**.
3. Chọn trường **`SaleDate`** và bấm OK.
4. Trong timeline, chọn cấp **Months** rồi chọn **October 2026** (tháng 10/2026) bằng vùng chọn/kéo thời gian trên giao diện.
5. Mở **Report Connections / PivotTable Connections** của **timeline**, tích đủ **ba PivotTable** như đã làm với slicer.
6. Giữ slicer `Region = Bắc`; quan sát kết quả **giao hai bộ lọc**.

**Lưu ý:** cấu hình kết nối của **timeline và slicer là hai thiết lập riêng**. Đã kết nối slicer không tự động làm timeline kết nối tất cả bảng. Phải kiểm tra **cả hai**.

### 6.3. Kết quả đồng bộ khi Bắc + tháng 10

Trong dữ liệu mẫu, tháng 10 tại vùng Bắc có đúng các đơn:

| OrderID | Ngày | Kênh | Doanh thu (triệu VND) |
| --- | --- | --- | ---: |
| O07 | 02/10/2026 | WEB | 180 |
| O08 | 06/10/2026 | STORE | 120 |
| O11 | 21/10/2026 | WEB | 400 |
| **Tổng** | | | **700** |

Do đó:

| PivotTable / PivotChart | Phạm vi **Bắc + 10/2026** |
| --- | --- |
| `ptRevenueRegion` | Bắc = **700 triệu VND** |
| `ptOrdersChannel` | WEB = **2 đơn**, STORE = **1 đơn**, tổng **3** |
| `ptRevenueChannel` | WEB = **580 triệu**, STORE = **120 triệu**, tổng **700 triệu** |
| Biểu đồ vùng/kênh | Chỉ phản ánh đúng các giá trị phía trên |

Nếu một bảng còn 1.300 triệu thì bảng đó **đã nhận slicer Bắc nhưng chưa nhận timeline tháng 10**. Nếu một bảng là 1.400 triệu thì nó **đã nhận timeline tháng 10 nhưng chưa nhận slicer Bắc**. Hai kết quả sai này rất hữu ích để chẩn đoán chính xác phần kết nối còn thiếu.

### 6.4. Chọn nhiều tháng hoặc ngày

Timeline có thể chọn khoảng liên tục ở cấp năm, quý, tháng hoặc ngày tùy giao diện. Khi chọn cả **tháng 09 và 10**, kết quả với vùng Bắc trở lại **1.300 triệu / 6 đơn**. Nếu timeline chỉ có cấp tháng, điều đó không có nghĩa rằng nguồn thiếu ngày: đây là **mức xem bộ lọc**, không phải kiểm tra bao phủ dữ liệu.

**Mốc kỳ phải khớp nghiệp vụ.** Nếu doanh nghiệp dùng lịch tài chính không trùng tháng dương lịch, việc chọn September–October trên timeline lịch dương **không tự chuyển** thành “kỳ tài chính 9–10”. Khi đó cần định nghĩa kỳ tài chính trong mô hình và chọn bộ lọc đáp ứng đúng yêu cầu.

## 7. Bảng kiểm thử đồng bộ bằng số liệu

Sau khi cấu hình, không nên chỉ nhìn “các biểu đồ có đổi màu” rồi kết luận đạt. Cần một **bảng kết quả dự kiến** được tính độc lập với giao diện.

| Slicer Region | Timeline SaleDate | Doanh thu (triệu VND) | Số đơn | WEB: doanh thu / số đơn | STORE: doanh thu / số đơn |
| --- | --- | ---: | ---: | --- | --- |
| Tất cả | 09 và 10/2026 | **2.600** | **12** | 1.350 / 6 | 1.250 / 6 |
| **Bắc** | 09 và 10/2026 | **1.300** | **6** | 980 / 4 | 320 / 2 |
| **Nam** | 09 và 10/2026 | **1.300** | **6** | 370 / 2 | 930 / 4 |
| Tất cả | **09/2026** | **1.200** | **6** | 550 / 3 | 650 / 3 |
| Tất cả | **10/2026** | **1.400** | **6** | 800 / 3 | 600 / 3 |
| **Bắc** | **09/2026** | **600** | **3** | 400 / 2 | 200 / 1 |
| **Bắc** | **10/2026** | **700** | **3** | 580 / 2 | 120 / 1 |
| **Nam** | **09/2026** | **600** | **3** | 150 / 1 | 450 / 2 |
| **Nam** | **10/2026** | **700** | **3** | 220 / 1 | 480 / 2 |

**Ba cách đối soát cho mỗi lượt lọc:**

1. **Tổng trong PivotTable theo vùng = tổng trong PivotTable theo kênh** trên cùng tổ hợp slicer–timeline.
2. **Tổng số đơn** phải bằng số `OrderID` thuộc phạm vi được chọn trong bảng nguồn, với giả định một dòng–một đơn.
3. **Hai PivotChart** phải lấy dữ liệu từ đúng PivotTable tương ứng và phải thể hiện phạm vi lọc hiện hành bằng nhãn/trạng thái có thể đọc.

Nếu chỉ một PivotTable chênh, hãy kiểm tra **Report Connections và field/value settings** trước. Nếu cả ba cùng chênh so với số kiểm soát nguồn, cần kiểm tra **refresh, dòng nguồn, kiểu ngày, logic KPI và dữ liệu thiếu**.

## 8. Dashboard cần hiển thị phạm vi lọc, không chỉ các con số

Một dashboard có bộ lọc động phải cho người đọc biết **đang xem ai và khi nào**. Cấu trúc trang gợi ý:

```mermaid
flowchart TD
    A["tblSales: 12 đơn đã đối soát"] --> B["PivotCache dùng chung"]
    B --> P1["ptRevenueRegion"]
    B --> P2["ptOrdersChannel"]
    B --> P3["ptRevenueChannel"]
    S["Slicer: Region"] --> C["Report Connections: đủ 3 PivotTable"]
    T["Timeline: SaleDate"] --> C
    C --> P1
    C --> P2
    C --> P3
    P1 --> V1["PivotChart doanh thu vùng"]
    P2 --> V2["Bảng số đơn theo kênh"]
    P3 --> V3["PivotChart doanh thu kênh"]
    V1 --> Q["Kiểm tra: cùng kỳ, cùng vùng, tổng tiền và số đơn"]
    V2 --> Q
    V3 --> Q
```

### 8.1. Tiêu đề và nhãn động

Một tiêu đề hữu ích: **“Doanh thu thuần Bắc · Tháng 10/2026: 700 triệu VND, 3 đơn”**. Không được giữ chữ “Toàn công ty” khi slicer đã chọn Bắc. Khi không có khả năng tạo tiêu đề tự cập nhật đáng tin, nên đặt khu vực bộ lọc ở vị trí luôn thấy và ghi chú người xem phải đọc trạng thái vùng/tháng trước khi diễn giải.

Trường hợp chọn nhiều vùng/nhiều tháng, đừng gán nhãn một tháng đơn lẻ nếu tập lọc thực tế dài hơn. Có thể dùng các thẻ tổng hợp hoặc tiêu đề như **“Bắc và Nam · 09–10/2026”** theo trạng thái đã kiểm thử.

### 8.2. Slicer và timeline không thay thế quyền truy cập

Slicer là **công cụ lọc giao diện**, không phải chính sách bảo mật. Ẩn nút Nam hoặc khóa thiết kế slicer không đảm bảo người nhận workbook không thể xem dữ liệu Nam nếu dữ liệu vẫn nằm trong workbook/cache. Khi phát hành cho người dùng chỉ được xem vùng Bắc, cần kiểm soát **quyền ở nguồn/xuất dữ liệu**, không chỉ đặt slicer mặc định Bắc.

Nếu Excel chứa thông tin nhạy cảm, cần tránh gửi dữ liệu gốc hoặc PivotCache vượt quyền qua email. Với hệ thống cần Row-Level Security, sử dụng tầng dữ liệu/BI được quản trị phù hợp thay vì coi slicer là cơ chế phân quyền.

### 8.3. Chỉ số tỷ lệ có thể có mẫu số thay đổi

Doanh thu của WEB **riêng vùng Bắc** là **980 triệu**. Tùy câu hỏi, phải chọn cả tử số lẫn mẫu số tương ứng:

- **Tỷ trọng WEB trong vùng Bắc:** `980/1.300 ≈ 75,38%`.
- **Tỷ trọng toàn bộ WEB trong doanh thu công ty:** `1.350/2.600 ≈ 51,92%` (tính đủ WEB ở cả Bắc và Nam).
- **Phần doanh thu của tổ hợp Bắc × WEB trong toàn công ty:** `980/2.600 ≈ 37,69%`.

Ba tỷ lệ này trả lời **ba câu hỏi khác nhau**. Không gọi tỷ lệ `980/2.600` là “tỷ trọng WEB toàn công ty”, vì tử số đã bị giới hạn chỉ vùng Bắc.

Khi slicer thay đổi, không đặt nhãn `% toàn công ty` cạnh một tỷ lệ tự động lấy tổng phạm vi đang lọc. Đối với tỷ lệ tăng trưởng, hiệu suất hoặc AOV, cần tính lại từ **tử số/mẫu số đúng grain**, không cộng hay lấy trung bình tỷ lệ một cách tùy tiện.

## 9. Refresh, dữ liệu mới và trạng thái bộ lọc còn sót

### 9.1. Excel Table giúp mở rộng nguồn nhưng không tự xác nhận Pivot đã cập nhật

Vì dữ liệu nguồn đang ở `tblSales`, khi thêm đơn mới vào Table, phạm vi nguồn có thể tự mở rộng. Tuy nhiên, PivotTable/PivotChart thường **cần Refresh** để đọc bản dữ liệu mới (trừ các cơ chế cập nhật được cấu hình cụ thể).

Quy trình an toàn:

1. Bổ sung dữ liệu vào đúng `tblSales`; không dán ngoài Table hoặc vào một vùng khác rồi tưởng PivotTable sẽ thấy.
2. Kiểm tra `OrderID`, `SaleDate`, `Region`, `Channel`, `NetRevenueM` và trạng thái nguồn.
3. Dùng **Data → Refresh All** hoặc Refresh đúng PivotTable/connection.
4. Kiểm tra các PivotTable cùng nhận thay đổi, số tổng khớp nguồn; xác minh slicer/timeline không giữ lựa chọn cũ gây hiểu nhầm.
5. Khi công bố, ghi **mốc dữ liệu nghiệp vụ đã đối soát** và thời gian làm mới gần nhất; hai mốc này khác nhau.

### 9.2. Thử thêm đơn mới trong bản sao thực hành

Tạo **một bản sao workbook thực hành** trước khi thử. Thêm vào `tblSales` một đơn giả định mới:

| OrderID | SaleDate | Region | Channel | NetRevenueM |
| --- | --- | --- | --- | ---: |
| O13 | 30/10/2026 | Bắc | WEB | 50 |

Sau Refresh đúng cách, nếu tất cả bộ lọc được xóa, tổng mới phải là **2.650 triệu / 13 đơn**. Nếu đang chọn **Bắc + tháng 10**, tổng mới là **750 triệu / 4 đơn**, WEB = **630 triệu / 3 đơn**, STORE = **120 triệu / 1 đơn**. Nếu một chart không thay đổi trong khi bảng nguồn đã có O13, kiểm tra cache, nguồn chart và kết nối lọc.

**Không dùng kết quả O13 để thay đổi dữ liệu hoặc số kiểm soát chính của bài học.** Đây là một ca kiểm thử refresh **riêng trên bản sao**, không phải một phần 12 đơn đã chốt ban đầu.

### 9.3. Bộ lọc có thể khiến “không thấy dữ liệu” bị hiểu thành “bằng 0”

Nếu người dùng chọn một vùng không phát sinh đơn trong tháng được chọn, PivotTable có thể không hiện dòng hoặc hiện trống tùy thiết lập **Show items with no data** và kiểu nguồn. **Không có dòng trong PivotTable** chưa đủ chứng minh **doanh thu đã chốt bằng 0**. Cần:

- Xác nhận nguồn và kỳ đã nạp, đối soát **đầy đủ**.
- Xác nhận vùng thuộc **phạm vi kỳ vọng** của báo cáo.
- Phân biệt **0 hợp lệ**, **không áp dụng** và **không có dữ liệu/nguồn chưa hoàn tất**.

Timeline chỉ lọc ngày hiện có; nó không tạo lịch đầy đủ cho những ngày không có giao dịch. Nếu cần báo cáo **mỗi ngày** kể cả không bán hàng, dùng bảng lịch (date dimension) và logic completeness phù hợp trước khi tạo PivotTable.

## 10. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Slicer chỉ thay đổi một PivotTable | Chưa chọn tất cả trong **Report Connections** | Mở lại từng slicer, tích đủ ba bảng |
| Timeline đổi tháng nhưng một bảng vẫn theo cả hai tháng | Timeline chưa kết nối PivotTable đó | Mở **Report Connections của timeline** (riêng với slicer) |
| Một PivotTable không xuất hiện trong danh sách kết nối | Khác PivotCache, Data Model hoặc connection | Tạo lại bằng sao chép Pivot cùng cache hoặc dùng cùng mô hình tương thích |
| Không chọn được `SaleDate` trong Insert Timeline | Ngày nguồn là text/lỗi hoặc nguồn không được nhận là date | Chuẩn hóa ngày thật, refresh nguồn/cache và kiểm tra khả năng phiên bản Excel |
| Giá trị bị đếm thay vì cộng | `NetRevenueM` đang ở Values dưới dạng Count hoặc sai kiểu | Sửa kiểu số, chọn **Sum** và đối soát |
| Số đơn nhiều hơn kỳ vọng | Fact có nhiều dòng/đơn; `Count of OrderID` đếm dòng | Đếm distinct trong Data Model hoặc tạo fact đúng grain đơn |
| Filter nhìn đúng nhưng KPI khác giữa hai PivotTable | Filter cục bộ, trường Values khác, khác phạm vi/kỳ hoặc cache cũ | Xóa/ghi rõ filter riêng, so nguồn và trạng thái Refresh |
| Giá trị vùng đã xóa vẫn hiện trong slicer | Cache còn giữ mục cũ hoặc chưa refresh | Kiểm tra tùy chọn **Retain items deleted from the data source**, refresh và reset selection khi phù hợp |
| Chart không đổi cùng PivotTable | Chart thường hoặc gắn Pivot khác, vùng nguồn không cập nhật | Xem PivotTable nguồn, dùng PivotChart phù hợp |
| Chọn một tháng nhưng số trông thiếu | Tháng nguồn chưa hoàn tất hoặc timeline áp phạm vi khác | Xem `data_as_of`/coverage, không tự biến thiếu thành 0 |
| Slicer không dùng được với một Pivot báo cáo khác | Khác workbook/cache/nguồn hoặc cấu trúc không tương thích | Thiết kế lại kiến trúc dùng chung cache/mô hình thay vì gắn bằng tên cột |
| Biểu đồ sai sau khi thay đổi dòng nguồn | Chưa Refresh All hoặc Table không mở rộng | Kiểm tra Table Name, phạm vi dữ liệu, Refresh và đối soát số |

### 10.1. Phân biệt lỗi kết nối và lỗi nghiệp vụ

**Lỗi kết nối** thể hiện ở bảng không phản ứng với lựa chọn; ví dụ chọn Bắc + 10/2026 mà một bảng vẫn hiển thị **1.400 triệu** vì chỉ nhận timeline. **Lỗi nghiệp vụ** xảy ra khi cả ba bảng đều cập nhật nhưng metric được tính sai, ví dụ một đơn có hai dòng sản phẩm khiến Count OrderID = 2 thay vì 1.

Do đó cần kiểm tra theo thứ tự:

1. Bộ lọc đã được **gửi tới đúng PivotTable** chưa?
2. PivotTable có dùng **cùng dữ liệu đã refresh** không?
3. Trường Values và phép tổng hợp (**Sum, Count, Distinct Count**) có đúng hợp đồng KPI không?
4. Dữ liệu nguồn có đủ kỳ, đúng ngày, đúng khóa và đơn vị không?
5. PivotChart và các KPI card bên ngoài có **đọc đúng kết quả mới** không?

Đừng sửa nhầm công thức KPI để che một vấn đề Report Connections; và cũng đừng chỉ tích thêm checkbox để giải quyết trường hợp đếm nhầm dòng hàng thành số đơn.

## 11. Checklist phát hành dashboard có nhiều PivotTable

| Hạng mục | Tiêu chí nghiệm thu |
| --- | --- |
| **Nguồn** | Một Excel Table/cấu trúc nguồn đáng tin, định nghĩa KPI và kỳ rõ ràng |
| **Kiến trúc** | Các PivotTable cần đồng bộ dùng chung PivotCache hoặc Data Model/connection tương thích |
| **Slicer** | Region đã kết nối đủ ba PivotTable, hỗ trợ chọn một/nhiều giá trị và reset |
| **Timeline** | SaleDate là date thực; timeline kết nối đủ ba PivotTable |
| **Tập lọc** | Slicer ∩ timeline ∩ filter riêng được hiểu và mô tả đúng |
| **KPI** | Sum Revenue và Count OrderID đúng grain; không nhân bản ghi |
| **Số kiểm soát** | Tổng 2.600/12, Bắc 1.300/6, Bắc + 10/2026 700/3 trên dữ liệu gốc |
| **PivotChart** | Mỗi biểu đồ dùng PivotTable mong muốn và đổi cùng trạng thái lọc |
| **Refresh** | Đơn mới xuất hiện sau refresh, không mất filter/cột/kỳ cần thiết |
| **Độ mới** | Ghi ngày dữ liệu đối soát và lần làm mới, không gọi số tạm tính là đã chốt |
| **Bảo mật** | Không coi slicer là quyền truy cập; dữ liệu phát hành đúng phạm vi người xem |
| **Khả năng sử dụng** | Người xem thấy vùng, tháng, đơn vị, bộ lọc hiện tại; có hướng dẫn Clear Filter |

### 11.1. Kịch bản UAT tối thiểu

Người kiểm thử nên đi qua bốn trạng thái theo thứ tự, chụp hoặc ghi số từng PivotTable:

1. **Reset toàn bộ**: 2.600 triệu / 12 đơn.
2. **Chỉ chọn Bắc**: 1.300 triệu / 6 đơn, WEB 980 / 4 đơn, STORE 320 / 2 đơn.
3. **Giữ Bắc, chọn 10/2026**: 700 triệu / 3 đơn, WEB 580 / 2 đơn, STORE 120 / 1 đơn.
4. **Bỏ Bắc, giữ 10/2026**: 1.400 triệu / 6 đơn, WEB 800 / 3 đơn, STORE 600 / 3 đơn.

Sau mỗi bước phải kiểm tra **cả ba PivotTable, mọi PivotChart, tổng tiền và bộ lọc đang hiển thị**. Nếu dashboard không đạt một trạng thái, cần sửa trước khi dùng số liệu trong cuộc họp kinh doanh.

## 12. Bài thực hành độc lập: hai vùng và hai kênh dịch vụ

Một bộ phận dịch vụ cần dashboard Excel điều khiển hai PivotTable bằng cùng một slicer vùng và timeline theo tháng. **Tình huống này độc lập với dữ liệu 12 đơn bán hàng phía trên.** Số tiền ở đây là **triệu VND thuần**, dữ liệu đã hoàn tất, mỗi `TicketID` là một hợp đồng dịch vụ được ghi nhận đúng một dòng.

Tạo Excel Table **`tblServices`**:

| TicketID | ServiceDate | Region | Channel | NetRevenueM |
| --- | --- | --- | --- | ---: |
| T01 | 02/04/2026 | Đông | APP | 100 |
| T02 | 05/04/2026 | Tây | APP | 150 |
| T03 | 12/04/2026 | Đông | POS | 200 |
| T04 | 20/04/2026 | Tây | POS | 250 |
| T05 | 03/05/2026 | Đông | APP | 300 |
| T06 | 08/05/2026 | Tây | APP | 100 |
| T07 | 15/05/2026 | Đông | POS | 100 |
| T08 | 27/05/2026 | Tây | POS | 200 |

**Yêu cầu thực hiện:**

1. Kiểm tra kiểu `ServiceDate`, khóa TicketID, vùng/kênh và tổng doanh thu nguồn; tạo `tblServices` đúng cấu trúc.
2. Tạo PivotTable `ptServiceRegion` có Rows = Region, Values = Sum of NetRevenueM.
3. **Sao chép** bảng đó để tạo `ptServiceChannel` có Rows = Channel, Values = Count of TicketID và, nếu muốn, thêm PivotTable thứ ba doanh thu theo kênh.
4. Chèn slicer **Region = Đông/Tây**, timeline **ServiceDate** theo tháng; dùng **Report Connections** để kết nối chúng tới mọi PivotTable.
5. Kiểm thử ba trạng thái: **tất cả hai tháng**, **chỉ tháng 04**, **Đông + tháng 05**. Ghi tổng tiền, số hợp đồng và số liệu từng kênh.
6. Nêu hai nguyên nhân thường gặp khiến `ptServiceChannel` không đổi khi chọn Đông + tháng 05; đề xuất cách phân biệt chúng.
7. Nếu `ptServiceChannel` được tạo từ một bản copy dữ liệu ở một workbook khác và không hiện trong Report Connections, hãy mô tả cách thiết kế lại mà không tạo slicer độc lập giả đồng bộ.
8. Viết hai chú thích bắt buộc cần có trên dashboard khi gửi ảnh hoặc PDF cho lãnh đạo.

### 12.1. Tự đối chiếu sau khi tự làm

| Bộ lọc | Tổng doanh thu (triệu VND) | Số hợp đồng | APP: doanh thu / số hợp đồng | POS: doanh thu / số hợp đồng |
| --- | ---: | ---: | --- | --- |
| Tất cả, 04–05/2026 | **1.400** | **8** | 650 / 4 | 750 / 4 |
| Tất cả, chỉ 04/2026 | **700** | **4** | 250 / 2 | 450 / 2 |
| Tất cả, chỉ 05/2026 | **700** | **4** | 400 / 2 | 300 / 2 |
| Đông, 04–05/2026 | **700** | **4** | 400 / 2 | 300 / 2 |
| **Đông, 05/2026** | **400** | **2** | 300 / 1 | 100 / 1 |
| Tây, 04–05/2026 | **700** | **4** | 250 / 2 | 450 / 2 |

- Tổng `100+150+200+250+300+100+100+200=1.400` triệu VND; `8` dòng/8 TicketID duy nhất. Từng tháng đều 700 triệu nhưng **cơ cấu kênh khác nhau**: tháng 04 APP 250/POS 450, tháng 05 APP 400/POS 300.
- Trạng thái **Đông + 05/2026** chỉ có **T05 (APP 300)** và **T07 (POS 100)**, nên tổng **400 triệu / 2 hợp đồng**. Nếu PivotTable doanh thu đổi nhưng PivotTable đếm hợp đồng vẫn là 8, kiểm tra Report Connections của **cả slicer và timeline**.
- Nếu bảng đếm còn 4 hợp đồng khi chọn Đông + tháng 05, có thể nó chỉ nhận **một trong hai bộ lọc**; thử riêng Đông và riêng tháng 05 để biết lỗi ở đâu. Lưu ý cả hai phạm vi đơn lẻ đều có **4 hợp đồng**, vì vậy phải xem **những hàng cụ thể và kết quả theo kênh**, không chỉ dựa vào số 4.
- Nếu PivotTable không có trong Report Connections, cần đưa nó về **PivotCache/Data Model tương thích** và thiết lập kết nối thật; không dựa vào ba slicer được chọn thủ công. Nếu tất cả liên kết đều đúng nhưng số sai, kiểm tra refresh, loại phép tổng hợp và grain.
- Chú thích mẫu: **“Doanh thu thuần, triệu VND; mỗi TicketID một hợp đồng; vùng và tháng theo slicer/timeline đang chọn.”** và **“Dữ liệu đã đối soát đủ kỳ đến hết tháng 05/2026; lần làm mới hiển thị riêng khi phát hành.”** Nếu chưa có bằng chứng đối soát đủ, phải đổi nhãn phù hợp thay vì tự khẳng định COMPLETE.

**Ghi nhớ:** Để một slicer hoặc timeline lọc **đồng bộ nhiều PivotTable**, không chỉ cần tạo các nút bấm đẹp. Hãy chuẩn bị **nguồn đúng grain và ngày thật**, bảo đảm các PivotTable dùng **PivotCache/mô hình tương thích**, kết nối **riêng cả slicer lẫn timeline** bằng Report Connections, rồi **đối soát kết quả trong nhiều trạng thái lọc**. Chỉ khi cả bảng, biểu đồ và chú thích cùng thể hiện đúng phạm vi, dashboard Excel mới hỗ trợ quyết định kinh doanh đáng tin cậy.
