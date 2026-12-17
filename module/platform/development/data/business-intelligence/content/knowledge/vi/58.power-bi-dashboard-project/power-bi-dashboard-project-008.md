# Thiết kế trang điều hành và trang truy vết từng giao dịch lệch

Ban điều hành cần biết tổng doanh thu đã đối soát có đạt mục tiêu không, khu vực nào có chênh lệch đáng chú ý và mức độ ảnh hưởng là bao nhiêu. Khi phát hiện một chỉ số bất thường, nhóm tài chính và vận hành cần đi tiếp đến đúng giao dịch, xem các thành phần tạo nên số tiền, nguồn ghi nhận, lý do chênh lệch và người đang xử lý. Nếu dashboard chỉ có các KPI tổng hợp, người dùng biết có vấn đề nhưng không thể tìm nguyên nhân. Nếu trang chi tiết không có ngữ cảnh từ trang tổng quan, người dùng phải tự tìm lại giao dịch và bộ lọc.

Trong chương **Dự án dashboard Power BI** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn xây dựng một báo cáo Power BI gồm hai trang liên kết: **Trang điều hành** để theo dõi tình hình và ưu tiên vấn đề; **Trang truy vết giao dịch lệch** để kiểm tra từng giao dịch và ghi nhận hướng xử lý. Người học sẽ xác định KPI, thiết kế mô hình dữ liệu, viết measure DAX, bố trí visual, cấu hình drill-through, kiểm soát quyền, kiểm thử số liệu và chuẩn bị bàn giao.

> **Nguyên tắc:** Trang điều hành trả lời “điều gì đang xảy ra và cần chú ý ở đâu?”. Trang truy vết trả lời “giao dịch nào tạo ra chênh lệch, chênh bao nhiêu và cần kiểm tra bằng chứng gì?”. Hai trang phải dùng cùng định nghĩa KPI, cùng bộ lọc và cùng snapshot dữ liệu.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Chuyển yêu cầu điều hành thành KPI và câu hỏi phân tích cụ thể.
2. Thiết kế mô hình dữ liệu phù hợp để đối soát giao dịch.
3. Xác định chênh lệch thuần, chênh lệch tuyệt đối và ngưỡng cảnh báo.
4. Viết measure DAX cho trang tổng quan và trang chi tiết.
5. Bố trí trang điều hành với KPI cards, xu hướng, phân tích theo vùng và danh sách giao dịch lệch.
6. Thiết kế trang truy vết hiển thị thành phần tiền, nguồn dữ liệu và trạng thái xử lý.
7. Cấu hình drill-through, giữ ngữ cảnh bộ lọc và nút quay lại.
8. Phân biệt báo cáo nhiều trang trong Power BI với dashboard một trang trong Power BI Service.
9. Kiểm thử số liệu, quyền truy cập, tương tác và hiệu năng.
10. Bàn giao báo cáo cùng định nghĩa KPI, hướng dẫn sử dụng và quy trình xử lý sai lệch.

## 2. Xác định mục tiêu và người dùng

### 2.1. Người dùng chính

| Nhóm | Câu hỏi cần trả lời | Mức chi tiết |
|---|---|---|
| Ban điều hành | Doanh thu ghi nhận có khớp số tính toán không? Chênh lệch tập trung ở đâu? | Tổng công ty, vùng, tháng |
| Giám đốc vùng | Vùng/cửa hàng nào có nhiều giao dịch lệch? | Vùng, cửa hàng, ngày |
| Finance | Thành phần Gross, Discount, Refund và Recorded Net khác nhau thế nào? | Từng giao dịch và chứng từ |
| Vận hành dữ liệu | Sai lệch bắt nguồn từ nguồn, mapping hay quy trình nạp? | Khóa giao dịch, nguồn, thời điểm |
| BI Support | Ai đang xử lý, lỗi đã được xác nhận và khắc phục chưa? | Case, owner, trạng thái |

### 2.2. Câu hỏi thiết kế

Trước khi mở Power BI Desktop, chốt:

- Giao dịch nào được tính vào báo cáo?
- Số tiền kỳ vọng được tính từ những thành phần nào?
- Số tiền ghi nhận lấy từ hệ thống nào?
- Chênh lệch nào được xem là đáng chú ý?
- Người dùng cần xem theo ngày, vùng, cửa hàng hay nhân viên?
- Trang chi tiết có được xem dữ liệu khách hàng hoặc chứng từ nhạy cảm không?
- Có cần giữ lịch sử điều tra và trạng thái xử lý không?

Không dùng một KPI có tên “Sai lệch” nếu chưa nói rõ đó là chênh lệch có dấu, tổng trị tuyệt đối hay số giao dịch vượt ngưỡng. Ba khái niệm này phục vụ các quyết định khác nhau.

## 3. Định nghĩa KPI và quy tắc phát hiện giao dịch lệch

Để minh họa, giả sử doanh nghiệp đối chiếu số tiền ghi nhận với số tiền kỳ vọng từ giao dịch bán hàng.

### 3.1. Định nghĩa

- **Expected Net Sales:** Gross Amount − Discount − Refund.
- **Recorded Net Sales:** số doanh thu thuần đã ghi nhận trong sổ hoặc hệ thống đích.
- **Transaction Variance:** Recorded Net Sales − Expected Net Sales.
- **Absolute Variance:** trị tuyệt đối của chênh lệch từng giao dịch.
- **Mismatch:** giao dịch có trị tuyệt đối chênh lệch lớn hơn ngưỡng kiểm tra.

Trong bài thực hành, ngưỡng mặc định là **10.000 VND**:

\[
\text{Mismatch} =
\left|\text{Recorded Net Sales}-\text{Expected Net Sales}\right| > 10.000
\]

Ngưỡng này chỉ là giả định minh họa. Khi triển khai thật, Finance/Data Owner phải phê duyệt ngưỡng theo đơn vị tiền, quy mô giao dịch, chính sách làm tròn và mức rủi ro.

### 3.2. Phân biệt ba chỉ số chênh lệch

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| Net Variance | Tổng Recorded − Tổng Expected | Chênh lệch ròng; có thể triệt tiêu giữa giao dịch dương và âm |
| Absolute Variance | Tổng trị tuyệt đối của chênh lệch từng giao dịch | Quy mô sai lệch trước khi bù trừ |
| Mismatch Count | Số Transaction ID vượt ngưỡng | Khối lượng giao dịch cần xem xét |

Ví dụ có một giao dịch lệch +50.000 VND và một giao dịch lệch −50.000 VND. Net Variance bằng 0 nhưng Absolute Variance là 100.000 VND và vẫn có hai giao dịch cần điều tra. Vì vậy không dùng riêng Net Variance làm chỉ báo chất lượng.

### 3.3. Phạm vi và snapshot

Ghi rõ:

- Kỳ báo cáo và trường ngày dùng để lọc.
- Múi giờ của Order Date hoặc Transaction Date.
- Thời điểm chốt dữ liệu nguồn và thời điểm refresh model.
- Trạng thái giao dịch được tính.
- Đơn vị tiền tệ và quy tắc làm tròn.
- Ngưỡng mismatch đang áp dụng.

Trang điều hành và trang truy vết phải dùng cùng snapshot. Nếu dữ liệu nguồn cập nhật sau khi người dùng mở trang tổng quan, refresh hoặc điều hướng lại để hai trang không hiển thị hai trạng thái khác nhau.

## 4. Dữ liệu mẫu và kết quả kỳ vọng

Bảng FactReconciliation có một dòng cho mỗi Transaction ID. Mỗi giao dịch đã được đối chiếu giữa nguồn bán hàng và số ghi nhận.

| Transaction ID | Ngày | Khu vực | Cửa hàng | Gross | Discount | Refund | Recorded Net |
|---|---|---|---|---:|---:|---:|---:|
| TX001 | 01/03/2025 | HCM | S01 | 1.000.000 | 100.000 | 0 | 900.000 |
| TX002 | 02/03/2025 | HCM | S01 | 500.000 | 0 | 50.000 | 500.000 |
| TX003 | 03/03/2025 | Hanoi | S02 | 800.000 | 80.000 | 0 | 700.000 |
| TX004 | 04/03/2025 | Danang | S03 | 700.000 | 70.000 | 100.000 | 530.000 |
| TX005 | 05/03/2025 | HCM | S01 | 600.000 | 60.000 | 40.000 | 460.000 |
| TX006 | 06/03/2025 | Hanoi | S02 | 400.000 | 0 | 0 | 400.000 |

### 4.1. Tính từng giao dịch

| ID | Expected Net | Recorded Net | Variance | Absolute Variance | Kết quả |
|---|---:|---:|---:|---:|---|
| TX001 | 900.000 | 900.000 | 0 | 0 | Khớp |
| TX002 | 450.000 | 500.000 | +50.000 | 50.000 | Lệch |
| TX003 | 720.000 | 700.000 | −20.000 | 20.000 | Lệch |
| TX004 | 530.000 | 530.000 | 0 | 0 | Khớp |
| TX005 | 500.000 | 460.000 | −40.000 | 40.000 | Lệch |
| TX006 | 400.000 | 400.000 | 0 | 0 | Khớp |

### 4.2. Tổng hợp toàn bộ

| Chỉ số | Kết quả |
|---|---:|
| Số giao dịch | 6 |
| Expected Net Sales | 3.500.000 VND |
| Recorded Net Sales | 3.490.000 VND |
| Net Variance | −10.000 VND |
| Absolute Variance | 110.000 VND |
| Mismatch Count với ngưỡng > 10.000 | 3 |
| Mismatch Rate | 50,00% |

### 4.3. Tổng hợp theo khu vực

| Khu vực | Expected | Recorded | Net Variance | Absolute Variance | Mismatch Count |
|---|---:|---:|---:|---:|---:|
| HCM | 1.850.000 | 1.860.000 | +10.000 | 90.000 | 2 |
| Hanoi | 1.120.000 | 1.100.000 | −20.000 | 20.000 | 1 |
| Danang | 530.000 | 530.000 | 0 | 0 | 0 |
| **Tổng** | **3.500.000** | **3.490.000** | **−10.000** | **110.000** | **3** |

Tổng Net Variance bằng −10.000 VND dù có 110.000 VND sai lệch tuyệt đối. Đây là lý do trang điều hành phải hiển thị cả chênh lệch ròng và trị tuyệt đối.

## 5. Thiết kế mô hình dữ liệu

### 5.1. Grain của bảng fact

FactReconciliation có grain một dòng cho mỗi Transaction ID tại snapshot đối chiếu. Các cột chính:

- TransactionID: khóa giao dịch duy nhất.
- TransactionDateKey: khóa ngày.
- RegionKey, StoreKey, SalespersonKey: khóa dimension.
- GrossAmount, DiscountAmount, RefundAmount.
- RecordedNetSales.
- SourceSystem, SourceReference.
- ReconciliationStatus, ReasonCode, AssignedOwner.

Không nối trực tiếp bảng fact giao dịch với bảng ledger có nhiều dòng bút toán cho mỗi giao dịch rồi cộng Recorded Net Sales. Hãy tổng hợp ledger về Transaction ID trước khi merge hoặc giữ hai fact riêng và đối chiếu ở đúng grain. Nếu không, join fanout có thể nhân số tiền.

### 5.2. Star schema đề xuất

~~~mermaid
flowchart TD
    Date[DimDate] --> Fact[FactReconciliation]
    Region[DimRegion] --> Fact
    Store[DimStore] --> Fact
    Sales[DimSalesperson] --> Fact
    Transaction[DimTransaction] --> Fact
    Transaction --> Audit[FactAuditEvent]
~~~

Mô hình thực tế:

- DimDate: ngày, tháng, quý, năm.
- DimRegion: vùng và đơn vị quản lý.
- DimStore: cửa hàng, mã vùng và trạng thái.
- DimSalesperson: nhân viên hoặc nhóm phụ trách.
- DimTransaction: mã giao dịch và thuộc tính định danh.
- FactReconciliation: số tiền kỳ vọng, số tiền ghi nhận và chênh lệch.
- FactAuditEvent: lịch sử điều tra, một dòng cho mỗi sự kiện cập nhật.

### 5.3. Quan hệ

- Dimension có khóa duy nhất ở phía 1.
- Fact có thể có nhiều dòng ở phía * theo grain đã xác định.
- Dùng quan hệ một-nhiều và hướng lọc đơn từ dimension sang fact làm mặc định.
- Nếu FactReconciliation có đúng một dòng/TransactionID, có thể dùng TransactionID duy nhất cho drill-through.
- Không tạo quan hệ fact-to-fact nhiều-nhiều chỉ để hiển thị lịch sử điều tra.

Nếu FactAuditEvent có nhiều sự kiện cho một giao dịch, dùng DimTransaction làm dimension chung nối tới cả fact đối chiếu và fact sự kiện. Khi đó trang truy vết có thể hiển thị một giao dịch cùng nhiều sự kiện mà không nhân số tiền giao dịch.

### 5.4. Kiểm tra trước khi tạo model

- TransactionID không NULL và không trùng ở grain một dòng/giao dịch.
- Amount có kiểu Decimal/Currency phù hợp, không dùng Float cho phép đối soát chính xác.
- Ngày đã chuẩn hóa về timezone nghiệp vụ.
- Refund và Discount có dấu/ý nghĩa thống nhất.
- Bảng ledger được tổng hợp đúng grain.
- ReasonCode và ReconciliationStatus thuộc danh mục chuẩn.

## 6. Chuẩn bị dữ liệu trong Power Query

1. Kết nối nguồn giao dịch và nguồn sổ ghi nhận.
2. Chọn đúng cột khóa, ngày, vùng và các thành phần tiền.
3. Chuẩn hóa kiểu dữ liệu: TransactionID là Text; ngày là Date/DateTime; tiền là Decimal Number hoặc Fixed Decimal phù hợp.
4. Trim và chuẩn hóa mã vùng, cửa hàng, trạng thái.
5. Kiểm tra khóa trùng ở bảng nguồn.
6. Tổng hợp bút toán ledger theo TransactionID nếu có nhiều dòng cho một giao dịch.
7. Merge với bảng giao dịch theo khóa đã xác minh.
8. Tạo cột kiểm tra dữ liệu thiếu hoặc không ghép được.
9. Tạo cột ExpectedNetSales và TransactionVariance nếu cần kiểm tra ở cấp dòng.
10. Giữ SourceReference và SourceSystem để trang truy vết có thể lần về nguồn.

Không xóa dòng không ghép được trong quá trình làm sạch. Đưa chúng vào bảng lỗi hoặc trạng thái Unmatched để người vận hành biết nguồn nào chưa đối soát.

## 7. Viết measure DAX

Giả sử tên bảng là FactReconciliation và mỗi dòng là một giao dịch duy nhất.

### 7.1. Giá trị kỳ vọng ở cấp giao dịch

Có thể tạo calculated column:

~~~dax
ExpectedNetSales =
    FactReconciliation[GrossAmount]
    - FactReconciliation[DiscountAmount]
    - FactReconciliation[RefundAmount]
~~~

### 7.2. Chênh lệch ở cấp giao dịch

~~~dax
TransactionVariance =
    FactReconciliation[RecordedNetSales]
    - FactReconciliation[ExpectedNetSales]
~~~

### 7.3. Measure tổng hợp

~~~dax
Expected Net Sales :=
SUM(FactReconciliation[ExpectedNetSales])
~~~

~~~dax
Recorded Net Sales :=
SUM(FactReconciliation[RecordedNetSales])
~~~

~~~dax
Net Variance :=
[Recorded Net Sales] - [Expected Net Sales]
~~~

~~~dax
Absolute Variance :=
SUMX(
    FactReconciliation,
    ABS(FactReconciliation[TransactionVariance])
)
~~~

### 7.4. Đếm giao dịch lệch

~~~dax
Mismatch Count :=
CALCULATE(
    DISTINCTCOUNT(FactReconciliation[TransactionID]),
    FILTER(
        FactReconciliation,
        ABS(FactReconciliation[TransactionVariance]) > 10000
    )
)
~~~

### 7.5. Tỷ lệ và mức chênh lệch

~~~dax
Transaction Count :=
DISTINCTCOUNT(FactReconciliation[TransactionID])
~~~

~~~dax
Mismatch Rate :=
DIVIDE([Mismatch Count], [Transaction Count])
~~~

~~~dax
Net Variance % :=
DIVIDE([Net Variance], [Expected Net Sales])
~~~

Định dạng Mismatch Rate và Net Variance % theo Percentage. Không dùng phần trăm có dấu để thay cho số tiền chênh lệch; hai KPI phải có nhãn riêng.

### 7.6. Đếm giao dịch có thiếu dữ liệu

Nếu Power Query tạo cột DataQualityStatus, có thể dùng:

~~~dax
Data Quality Issue Count :=
CALCULATE(
    DISTINCTCOUNT(FactReconciliation[TransactionID]),
    FactReconciliation[DataQualityStatus] <> "Valid"
)
~~~

Không coi giao dịch thiếu dữ liệu là giao dịch khớp. Tách trạng thái Invalid, Unmatched hoặc Pending Review khỏi nhóm đã đối soát thành công.

## 8. Thiết kế trang 1 — Trang điều hành

Tên trang gợi ý: 01_Executive.

### 8.1. Mục đích

Trang điều hành phải giúp người quản lý trong vài giây nhận biết:

- Quy mô giao dịch đang được kiểm tra.
- Tổng tiền kỳ vọng và tiền đã ghi nhận.
- Chênh lệch ròng và chênh lệch tuyệt đối.
- Số lượng/tỷ lệ giao dịch vượt ngưỡng.
- Khu vực hoặc cửa hàng cần ưu tiên.
- Giao dịch nào cần mở để truy vết.

### 8.2. Bố cục đề xuất

~~~text
+------------------------------------------------------------------+
| ĐỐI SOÁT DOANH THU                 Data as of | Refresh | Version |
+------------------------------------------------------------------+
| Kỳ báo cáo [________]  Khu vực [________]  Cửa hàng [________]   |
+--------------+--------------+--------------+--------------------+
| Expected Net | Recorded Net | Net Variance | Absolute Variance  |
| 3.500.000    | 3.490.000    | -10.000      | 110.000            |
+--------------+--------------+--------------+--------------------+
| Giao dịch     | Giao dịch lệch| Tỷ lệ lệch   | Ngưỡng             |
| 6             | 3             | 50,00%       | > 10.000 VND       |
+--------------------------------+---------------------------------+
| Net Variance theo ngày         | Số giao dịch lệch theo khu vực |
| [Line chart]                   | [Bar chart]                     |
+--------------------------------+---------------------------------+
| Top giao dịch lệch                                                |
| ID | Ngày | Vùng | Expected | Recorded | Variance | Trạng thái    |
+------------------------------------------------------------------+
~~~

Đây là wireframe bố cục, không phải giao diện bắt buộc. Điều chỉnh kích thước theo màn hình và nhóm người dùng.

### 8.3. KPI cards

Đặt các KPI quan trọng ở hàng đầu:

1. Expected Net Sales.
2. Recorded Net Sales.
3. Net Variance.
4. Absolute Variance.
5. Mismatch Count và Mismatch Rate.

Hiển thị đơn vị VND rõ ràng. Nếu dùng đơn vị triệu hoặc tỷ để rút gọn, ghi đơn vị ở tiêu đề hoặc chú thích. Không hiển thị −10K mà không giải thích đó là Recorded trừ Expected.

### 8.4. Biểu đồ xu hướng

Dùng line chart hoặc column chart theo ngày/tháng:

- Trục X: DimDate[Date] hoặc Month.
- Values: Net Variance.
- Có thể thêm đường tham chiếu 0.
- Tooltip: Expected, Recorded, Net Variance, Absolute Variance và Mismatch Count.

Biểu đồ cho thấy thời điểm phát sinh chênh lệch. Nếu dữ liệu có ngày giao dịch đến trễ, tooltip nên thể hiện Data as of.

### 8.5. Biểu đồ theo khu vực/cửa hàng

Dùng bar chart:

- Axis: Region hoặc Store.
- Values: Mismatch Count hoặc Absolute Variance.
- Sort giảm dần theo chỉ số cần ưu tiên.
- Tooltip bổ sung Net Variance và Transaction Count.

Không chỉ xếp hạng theo Net Variance vì các giao dịch dương và âm có thể bù trừ.

### 8.6. Bảng Top giao dịch lệch

Các cột gợi ý:

- Transaction ID.
- Transaction Date.
- Region/Store.
- Expected Net Sales.
- Recorded Net Sales.
- Transaction Variance.
- Reconciliation Status.

Sắp xếp theo Absolute Variance giảm dần. Giới hạn Top N nếu dữ liệu lớn, nhưng cung cấp cách mở danh sách đầy đủ qua trang truy vết hoặc trang danh sách riêng.

Đảm bảo bảng có Transaction ID để người dùng nhấp chuột phải và chọn Drill through → Chi tiết giao dịch lệch.

### 8.7. Bộ lọc

Đặt slicer cho:

- Khoảng ngày.
- Region.
- Store.
- Reconciliation Status.

Chỉ thêm Salesperson hoặc Source System nếu người dùng có nhu cầu thực tế. Slicer phải có nhãn và trạng thái mặc định rõ ràng.

## 9. Thiết kế trang 2 — Trang truy vết giao dịch lệch

Tên trang gợi ý: 02_TransactionTrace.

### 9.1. Mục đích

Trang này chỉ mở khi người dùng chọn một giao dịch hoặc điều hướng từ một ngữ cảnh cụ thể. Nó cần trả lời:

- Giao dịch nào đang được xem?
- Ngày, cửa hàng, vùng và người phụ trách là ai?
- Số tiền kỳ vọng được tạo từ thành phần nào?
- Hệ thống đích ghi nhận bao nhiêu?
- Chênh lệch có dấu và trị tuyệt đối là bao nhiêu?
- Nguồn đối chiếu và chứng từ tham chiếu ở đâu?
- Case đang chờ, đã xác nhận hay đã xử lý?

### 9.2. Bố cục đề xuất

~~~text
+------------------------------------------------------------------+
| ← Quay lại điều hành       CHI TIẾT GIAO DỊCH: TX002             |
+------------------------------------------------------------------+
| Ngày | Khu vực | Cửa hàng | Nguồn | Trạng thái đối soát          |
+-------------------------------+----------------------------------+
| Gross Amount                  | 500.000                          |
| Discount                      |       0                          |
| Refund                        |  50.000                          |
| Expected Net Sales            | 450.000                          |
| Recorded Net Sales            | 500.000                          |
| Transaction Variance          | +50.000                          |
+-------------------------------+----------------------------------+
| KẾT QUẢ KIỂM TRA                | THÔNG TIN XỬ LÝ                  |
| Vượt ngưỡng 10.000             | Reason: Refund chưa áp dụng     |
| Absolute Variance: 50.000      | Owner: Finance Ops              |
|                               | Status: Pending Review          |
+------------------------------------------------------------------+
| Nguồn và bằng chứng                                               |
| Source Reference | Ledger Reference | Last Updated | Audit Events |
+------------------------------------------------------------------+
~~~

### 9.3. Thành phần bắt buộc

- Transaction ID nổi bật ở đầu trang.
- Các thành phần Gross, Discount, Refund.
- Expected và Recorded Net.
- Net Variance và Absolute Variance.
- Ngưỡng mismatch.
- Source System và Source Reference.
- ReasonCode hoặc ghi chú điều tra nếu đã có.
- Assigned Owner và trạng thái xử lý.
- Thời điểm cập nhật gần nhất.

Không tự tạo nguyên nhân từ phép tính. Nếu hệ thống chưa xác định được lý do, hiển thị Chưa xác định hoặc Pending Review.

### 9.4. Lịch sử điều tra

Nếu cần nhiều sự kiện cho một giao dịch, dùng bảng FactAuditEvent có một dòng cho mỗi lần cập nhật:

| Transaction ID | Event Time | Event Type | Actor | Note |
|---|---|---|---|---|
| TX002 | 02/03/2025 09:10 | Case Created | Reconciliation Bot | Variance vượt ngưỡng |
| TX002 | 02/03/2025 10:25 | Assigned | Finance Lead | Giao Finance Ops |
| TX002 | 02/03/2025 14:40 | Evidence Added | Finance Ops | Đối chiếu refund |

Không nối bảng audit nhiều dòng trực tiếp vào fact giao dịch rồi cộng lại tiền. Dùng dimension giao dịch chung hoặc một mô hình quan hệ phù hợp để không nhân số tiền.

## 10. Cấu hình Drill-through và điều hướng

### 10.1. Thiết lập trang đích

Trong Power BI Desktop:

1. Tạo trang 02_TransactionTrace.
2. Mở vùng Drill-through filters của trang.
3. Kéo TransactionID vào trường Drill-through.
4. Bật Keep all filters nếu muốn giữ ngày, vùng, cửa hàng và trạng thái từ trang nguồn.
5. Thêm các visual chi tiết theo TransactionID.
6. Thêm nút Back bằng Insert → Buttons → Back.
7. Kiểm tra nút Back trở lại đúng trang và ngữ cảnh.

### 10.2. Thiết lập visual nguồn

Trên trang 01_Executive, bảng Top giao dịch lệch phải chứa TransactionID. Người dùng:

1. Nhấp chuột phải vào một dòng giao dịch.
2. Chọn Drill through.
3. Chọn 02_TransactionTrace.
4. Xác nhận trang đích chỉ hiển thị giao dịch đã chọn.

Nếu menu Drill through không xuất hiện, kiểm tra:

- TransactionID có mặt trong visual nguồn không?
- TransactionID có đúng cùng field với trang đích không?
- Trang đích đã đưa field vào Drill-through filters chưa?
- Có đang chọn đúng một dòng dữ liệu không?

### 10.3. Giữ hoặc bỏ bộ lọc

Keep all filters phù hợp khi trang chi tiết phải giữ nguyên kỳ, vùng, cửa hàng và trạng thái đang xem. Nếu người dùng cần trang chi tiết luôn mở toàn bộ bối cảnh giao dịch bất kể slicer nguồn, hãy cân nhắc tắt và giải thích rõ.

Không để slicer trên trang đích âm thầm ghi đè TransactionID được truyền vào. Kiểm thử các filter đồng bộ (Sync slicers) và filter pane.

### 10.4. Điều hướng bổ sung

- Back button quay lại trang trước.
- Page navigation button đưa người dùng đến trang hướng dẫn hoặc danh sách case.
- Tooltip page cho giải thích ngắn mà không cần rời trang điều hành.
- Bookmark có thể lưu trạng thái hiển thị, nhưng không thay thế quyền truy cập dữ liệu.

## 11. Màu sắc và trạng thái cảnh báo

Dùng màu nhất quán và có ý nghĩa:

| Trạng thái | Cách thể hiện gợi ý |
|---|---|
| Khớp | Nhãn Khớp, biểu tượng check, màu trung tính/xanh |
| Lệch dương | Nhãn Ghi nhận cao hơn, dấu + và giá trị |
| Lệch âm | Nhãn Ghi nhận thấp hơn, dấu − và giá trị |
| Vượt ngưỡng | Cảnh báo nổi bật, có số tiền và ngưỡng |
| Chưa xác định | Nhãn Pending Review |
| Đã xử lý | Nhãn Resolved và thời điểm xử lý |

Không chỉ dựa vào màu đỏ/xanh; cần có nhãn, dấu âm/dương hoặc icon để người dùng phân biệt khi in hoặc khi khó nhận biết màu.

## 12. Bảo mật và phạm vi dữ liệu

Trang điều hành và trang truy vết có thể chứa mức dữ liệu khác nhau. Phải kiểm tra quyền ở cả hai trang.

### 12.1. Row-Level Security

Ví dụ:

- Ban điều hành xem toàn công ty.
- Giám đốc vùng chỉ xem Region được gán.
- Quản lý cửa hàng chỉ xem Store được giao.
- Finance được xem dữ liệu đối soát trong phạm vi được phê duyệt.

Dùng bảng ánh xạ người dùng với Region/Store và dynamic RLS nếu phù hợp. Kiểm thử bằng tài khoản Viewer thực tế. Trong Power BI, workspace role Admin, Member và Contributor có quyền chỉnh sửa và không bị RLS giới hạn giống người dùng Viewer; không cấp các role này cho người chỉ cần xem.

### 12.2. Field nhạy cảm

Trang truy vết có thể chứa Customer ID, chứng từ, tài khoản hoặc thông tin nhân viên. Chỉ hiển thị field thực sự cần thiết; dùng OLS nếu mô hình và cấu hình hỗ trợ, hoặc tách nội dung nhạy cảm sang báo cáo/quy trình được bảo vệ riêng.

### 12.3. Export

Kiểm tra quyền export summarized data, underlying data và file PBIX. Không cho phép người xem trang điều hành tải toàn bộ dữ liệu chi tiết nếu họ chỉ cần KPI tổng hợp.

## 13. Hiệu năng và trải nghiệm sử dụng

### 13.1. Giữ trang điều hành gọn

- Ưu tiên KPI và chart phục vụ quyết định.
- Không đặt quá nhiều slicer hoặc visual.
- Tránh nhiều biểu đồ cùng thể hiện một thông tin.
- Dùng tooltip cho ngữ cảnh phụ.
- Giới hạn Top N giao dịch lệch khi dữ liệu lớn.

### 13.2. Tối ưu mô hình

- Dùng star schema và dimension dùng chung.
- Loại bỏ cột không cần thiết.
- Dùng kiểu số phù hợp cho tiền.
- Tránh calculated column phức tạp nếu có thể xử lý ở nguồn/Power Query.
- Tránh quan hệ hai chiều và many-to-many nếu không có lý do rõ.
- Kiểm tra query folding ở Power Query khi nguồn hỗ trợ.

### 13.3. Tối ưu measure

- Dùng measure có thể tái sử dụng.
- Tránh lặp logic tính Expected Net ở nhiều visual bằng các công thức khác nhau.
- Tạo cột TransactionVariance ở Power Query/model nếu logic cố định và cần lọc nhiều lần.
- Dùng Performance Analyzer để tìm visual hoặc DAX chậm.
- Không hiển thị hàng chục nghìn giao dịch trên trang điều hành.

### 13.4. Tách report và dashboard

Power BI Desktop thường dùng để xây dựng **report nhiều trang**, gồm trang điều hành và trang drill-through chi tiết. Trong Power BI Service, dashboard là canvas một trang ghim các visual từ report. Drill-through giữa hai trang được thiết kế trong report; có thể ghim visual tổng quan lên Service dashboard để người dùng xem nhanh, rồi mở report để truy vết.

## 14. Quy trình xây dựng dự án

1. Thu thập yêu cầu từ Executive, Finance và Operations.
2. Phê duyệt định nghĩa Expected, Recorded, Variance và ngưỡng mismatch.
3. Xác nhận grain, khóa giao dịch và snapshot.
4. Chuẩn hóa dữ liệu trong Power Query hoặc warehouse.
5. Xây dựng star schema và quan hệ.
6. Tạo calculated column/measure DAX.
7. Thiết kế trang 01_Executive.
8. Thiết kế trang 02_TransactionTrace.
9. Cấu hình drill-through và Back button.
10. Thiết lập slicer, filter, tooltip và conditional formatting.
11. Áp dụng RLS/OLS và kiểm tra quyền export.
12. Đối chiếu KPI với baseline độc lập.
13. Kiểm thử bằng user đại diện và giao dịch mẫu.
14. Tối ưu hiệu năng và trải nghiệm.
15. Publish vào workspace, cập nhật App và bàn giao hướng dẫn.

## 15. Bộ kiểm thử và kết quả mong đợi

| Test ID | Trường hợp | Kết quả mong đợi |
|---|---|---|
| T01 | Mở trang điều hành không filter | Expected 3.500.000; Recorded 3.490.000 |
| T02 | Kiểm tra Net Variance | −10.000 VND |
| T03 | Kiểm tra Absolute Variance | 110.000 VND |
| T04 | Ngưỡng > 10.000 | Mismatch Count = 3 |
| T05 | Lọc Region = HCM | Expected 1.850.000; Recorded 1.860.000; mismatch 2 |
| T06 | Lọc Region = Hanoi | Expected 1.120.000; Recorded 1.100.000; mismatch 1 |
| T07 | Lọc Region = Danang | Variance = 0; mismatch 0 |
| T08 | Drill-through TX002 | Chỉ hiển thị TX002; variance +50.000 |
| T09 | Drill-through TX003 | Chỉ hiển thị TX003; variance −20.000 |
| T10 | Drill-through TX001 | Hiển thị trạng thái Khớp |
| T11 | Dùng Back button | Quay về trang điều hành đúng ngữ cảnh |
| T12 | Người dùng vùng HCM | Không xem được giao dịch ngoài HCM |
| T13 | Người không có quyền | Không mở được nội dung/model |
| T14 | Kiểm tra source reference | Mở/đọc được tham chiếu theo quyền được cấp |
| T15 | Refresh snapshot mới | Hai trang hiển thị cùng watermark |

### 15.1. Đối chiếu tổng

Phải luôn thỏa:

\[
\text{Net Variance}
= \text{Recorded Net Sales} - \text{Expected Net Sales}
\]

Với dữ liệu mẫu:

\[
3.490.000 - 3.500.000 = -10.000\ \text{VND}
\]

Absolute Variance phải bằng:

\[
50.000 + 20.000 + 40.000 = 110.000\ \text{VND}
\]

Mismatch Count phải bằng 3 với điều kiện trị tuyệt đối lớn hơn 10.000 VND.

## 16. Bài thực hành có đáp án

Một báo cáo Power BI có hai trang. Trang điều hành hiển thị:

- Expected Net Sales.
- Recorded Net Sales.
- Net Variance.
- Absolute Variance.
- Mismatch Count.
- Biểu đồ sai lệch theo Region.
- Bảng Top giao dịch lệch.

Trang truy vết hiển thị thành phần tiền, nguồn ghi nhận, trạng thái điều tra và lịch sử sự kiện.

Dữ liệu có sáu giao dịch TX001–TX006 như phần 4; ngưỡng mismatch là trị tuyệt đối lớn hơn 10.000 VND.

### Yêu cầu

1. Tính Expected Net Sales và Recorded Net Sales toàn bộ.
2. Tính Net Variance và Absolute Variance.
3. Xác định số giao dịch lệch.
4. Khu vực nào có Net Variance dương nhưng vẫn có giao dịch lệch?
5. Khi chọn TX002 trên bảng Top giao dịch lệch, trang đích cần hiển thị gì?
6. Vì sao không nên nối trực tiếp bảng audit nhiều dòng vào bảng giao dịch rồi cộng Recorded Net Sales?
7. Cần kiểm thử gì để đảm bảo người quản lý HCM không xem được giao dịch Hanoi?

### Đáp án tự đối chiếu

**1. Tổng:**

- Expected Net Sales = 900.000 + 450.000 + 720.000 + 530.000 + 500.000 + 400.000 = **3.500.000 VND**.
- Recorded Net Sales = 900.000 + 500.000 + 700.000 + 530.000 + 460.000 + 400.000 = **3.490.000 VND**.

**2. Chênh lệch:**

- Net Variance = 3.490.000 − 3.500.000 = **−10.000 VND**.
- Absolute Variance = 50.000 + 20.000 + 40.000 = **110.000 VND**.

**3. Giao dịch lệch:** TX002, TX003 và TX005; tổng cộng **3 giao dịch**.

**4. HCM:** Net Variance = +10.000 VND, nhưng có hai giao dịch lệch TX002 (+50.000) và TX005 (−40.000). Hai sai lệch bù trừ một phần.

**5. TX002:** Hiển thị Gross 500.000, Discount 0, Refund 50.000, Expected 450.000, Recorded 500.000, Variance +50.000, Absolute Variance 50.000 và trạng thái điều tra.

**6. Join audit:** Một giao dịch có thể có nhiều sự kiện audit. Join trực tiếp sẽ lặp dòng fact và nhân Recorded Net Sales. Dùng dimension giao dịch chung hoặc tổng hợp audit trước khi kết hợp.

**7. Kiểm thử RLS:** Đăng nhập bằng tài khoản Viewer HCM, kiểm tra KPI và danh sách giao dịch; thử filter, drill-through và URL trực tiếp; xác nhận chỉ giao dịch HCM xuất hiện và giao dịch Hanoi bị chặn.

## 17. Checklist bàn giao

- [ ] Định nghĩa Expected, Recorded, Variance và ngưỡng đã được phê duyệt.
- [ ] Grain một dòng/giao dịch và khóa TransactionID đã kiểm tra.
- [ ] Dữ liệu nguồn, ledger và audit có quan hệ đúng grain.
- [ ] Mô hình star schema và quan hệ đã kiểm tra.
- [ ] Measure DAX đã đối chiếu với baseline.
- [ ] Trang điều hành hiển thị đủ KPI và xu hướng.
- [ ] Trang truy vết hiển thị thành phần tiền, nguồn và trạng thái.
- [ ] Bảng Top mismatch có TransactionID để drill-through.
- [ ] Drill-through giữ đúng TransactionID và filter context.
- [ ] Back button hoạt động.
- [ ] Net Variance và Absolute Variance được phân biệt rõ.
- [ ] RLS/OLS đã thử bằng tài khoản đại diện.
- [ ] Quyền export phù hợp mức dữ liệu.
- [ ] Hai trang dùng cùng snapshot/watermark.
- [ ] Đã kiểm tra hiệu năng và định dạng số.
- [ ] Có hướng dẫn sử dụng, owner và quy trình điều tra.

## 18. Tài liệu tham khảo

- [Microsoft Learn — Drill through in Power BI reports](https://learn.microsoft.com/power-bi/create-reports/desktop-drillthrough)
- [Microsoft Learn — Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Microsoft Learn — Understand relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Microsoft Learn — Row-level security (RLS) with Power BI](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
- [Microsoft Learn — Use Performance Analyzer to examine report element performance](https://learn.microsoft.com/power-bi/create-reports/desktop-performance-analyzer)

**Kết luận:** Một dự án đối soát hiệu quả cần hai lớp trải nghiệm liên kết: trang điều hành giúp phát hiện và ưu tiên sai lệch; trang truy vết cho phép mở đúng giao dịch, xem phép tính, nguồn và lịch sử xử lý. Hãy giữ cùng định nghĩa KPI, grain, snapshot và quyền giữa hai trang; kiểm thử cả số liệu tổng hợp lẫn từng giao dịch trước khi publish và bàn giao.
