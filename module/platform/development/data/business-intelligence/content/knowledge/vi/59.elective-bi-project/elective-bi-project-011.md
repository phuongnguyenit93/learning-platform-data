# Nghiệm thu bằng cùng định nghĩa chỉ số, phạm vi lọc và tổng kiểm soát đã chốt

Một dashboard có thể hiển thị con số hợp lý nhưng vẫn sai. Nguyên nhân thường không nằm ở biểu đồ: người kiểm thử dùng khoảng ngày khác với đặc tả, một trang lọc thêm trạng thái mà trang khác không lọc, measure tính theo ngày tạo trong khi nguồn đối soát tính theo ngày xác nhận, hoặc bảng nguồn đã loại giao dịch trùng nhưng dashboard vẫn cộng cả hai. Nếu mỗi bên kiểm tra bằng một phạm vi và định nghĩa riêng, kết quả không thể được so sánh công bằng.

Nghiệm thu BI phải dựa trên một baseline đã thống nhất. Người kiểm thử, nhóm BI và chủ sở hữu dữ liệu cùng sử dụng một phiên bản định nghĩa chỉ số, một phạm vi lọc, một thời điểm chụp dữ liệu và cùng tổng kiểm soát. Khi phát hiện chênh lệch, nhóm dự án phải xác định nó phát sinh ở nguồn, bước biến đổi, mô hình, measure, bộ lọc hay cách hiển thị. Chỉ khi giải thích được chênh lệch và có bằng chứng, dashboard mới được ký nghiệm thu.

Bài học thuộc chương **Dự án BI tự chọn** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn lập baseline nghiệm thu, khóa định nghĩa KPI và phạm vi lọc, xây dựng control totals độc lập, kiểm tra xuyên suốt từ nguồn tới visual, xác định tolerance, phân loại lỗi, tổ chức UAT, lưu bằng chứng và ký sign-off.

Sau khi hoàn thành, người học có thể:

1. Phân biệt nghiệm thu kỹ thuật, đối soát dữ liệu và nghiệm thu nghiệp vụ.
2. Lập baseline gồm metric contract, filter manifest, snapshot và control totals.
3. Áp dụng cùng điều kiện lọc cho dashboard và nguồn đối chiếu.
4. Kiểm tra số dòng, khóa duy nhất, số lượng và giá trị ở từng lớp dữ liệu.
5. Thiết lập ngưỡng sai lệch theo loại chỉ tiêu và chính sách làm tròn.
6. Phân tích nguyên nhân khi số trên dashboard không khớp nguồn.
7. Kiểm tra bộ lọc, drill-through, bookmark, RLS và refresh.
8. Lập bằng chứng kiểm thử và biên bản nghiệm thu có người chịu trách nhiệm.

## 1. Nghiệm thu BI xác nhận điều gì?

### 1.1. Ba lớp nghiệm thu

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Kỹ thuật | Dataset refresh, query và visual có hoạt động ổn định không? | Refresh log, lỗi query, thời gian tải |
| Dữ liệu | Số dòng, khóa, số lượng và giá trị có khớp nguồn theo cùng phạm vi không? | Control totals, reconciliation, exception log |
| Nghiệp vụ | KPI có đúng định nghĩa và hỗ trợ quyết định đã nêu không? | Metric sign-off, UAT, xác nhận Business Owner |

Ba lớp liên quan nhưng không thay thế nhau. Refresh thành công không chứng minh dữ liệu đúng. Tổng khớp không chứng minh định nghĩa KPI đúng. Người dùng thích giao diện cũng không chứng minh dashboard đã đáp ứng yêu cầu nghiệp vụ.

### 1.2. Điều kiện nghiệm thu

Một dashboard chỉ được chấp nhận khi:

- KPI được tính theo định nghĩa đã phê duyệt.
- Bộ lọc và phạm vi dữ liệu giống baseline.
- Tổng kiểm soát khớp trong tolerance đã thống nhất.
- Không có lỗi nghiêm trọng về grain, duplicate hoặc fan-out.
- Các ngoại lệ đã được phân loại và có owner.
- Refresh, phân quyền và drill-through hoạt động theo yêu cầu.
- Người dùng chủ chốt hoàn thành UAT.
- Bằng chứng và quyết định sign-off được lưu lại.

### 1.3. Nghiệm thu không phải là tìm một con số giống nhau bằng mọi giá

Nếu nguồn và dashboard chênh nhau, không sửa measure chỉ để ép số khớp. Trước tiên phải xác minh hai bên đang đo cùng một thứ, cùng thời gian, cùng currency, cùng trạng thái và cùng snapshot hay chưa.

Một sai khác có thể hợp lệ nếu đã được định nghĩa, ví dụ nguồn có giao dịch đến muộn sau thời điểm snapshot. Khi đó phải ghi nhận nguyên nhân, giá trị, phạm vi ảnh hưởng và người phê duyệt. Sai khác chưa giải thích được không được tự động xem là chấp nhận.

## 2. Lập baseline nghiệm thu trước khi kiểm thử

### 2.1. Baseline gồm những gì?

Một baseline nghiệm thu tối thiểu gồm:

1. Phiên bản yêu cầu và metric dictionary.
2. Filter manifest: khoảng ngày, timezone, trạng thái, kênh, vùng, currency và các điều kiện loại trừ.
3. Data snapshot: thời điểm trích xuất và mã batch.
4. Control totals: số dòng, khóa, số lượng và giá trị kỳ vọng.
5. Phiên bản semantic model, dataset và workbook/report.
6. Danh sách test case và kết quả mong đợi.
7. Tolerance được phê duyệt.
8. Người kiểm thử, người xác nhận nghiệp vụ và người phê duyệt dữ liệu.

Không bắt đầu nghiệm thu chính thức nếu một trong các yếu tố cốt lõi còn thay đổi mà chưa được ghi version.

### 2.2. Khóa metric definition

Mỗi KPI cần có:

| Trường | Nội dung |
|---|---|
| Metric ID | Mã chỉ số ổn định |
| Metric Name | Tên hiển thị |
| Business Definition | Ý nghĩa nghiệp vụ |
| Formula | Công thức và dấu |
| Grain | Cấp độ dữ liệu |
| Date Basis | Ngày ghi nhận |
| Included Status | Trạng thái được tính |
| Excluded Status | Trạng thái bị loại |
| Currency/Unit | Tiền tệ hoặc đơn vị |
| Null/Zero Policy | Cách xử lý null và 0 |
| Rounding | Quy tắc làm tròn |
| Owner | Người phê duyệt |

Ví dụ, hai chỉ số cùng tên “Doanh số” có thể khác nhau nếu một bên tính theo OrderCreatedDate và bên kia theo OrderConfirmedDate. Trước khi kiểm tra số, phải khóa ngày ghi nhận.

### 2.3. Khóa filter scope

Filter manifest phải mô tả điều kiện thực tế, không chỉ ghi “tháng 11” hoặc “toàn bộ dữ liệu”.

| Thuộc tính | Ví dụ baseline |
|---|---|
| Reporting period | 01/11/2026 đến hết 30/11/2026 |
| Timezone | Asia/Ho_Chi_Minh |
| Date basis | OrderConfirmedDate |
| Channels | Online và Retail |
| Geography | Việt Nam |
| Order status | Có sự kiện xác nhận đơn trong kỳ; trạng thái hiện tại có thể là Confirmed, Fulfilled hoặc Delivered |
| Exclusions | Test orders, fraud orders, canceled before confirmation |
| Currency | VND |
| Product scope | Tất cả sản phẩm đang kinh doanh |
| Snapshot | Batch BI-2026-11-30-2359 |
| Data cutoff | 30/11/2026 23:59 ICT |

Nếu dashboard dùng slicer khác với baseline, người kiểm thử phải đưa slicer về đúng giá trị đã chốt trước khi so sánh.

### 2.4. Phân biệt filter cấp báo cáo, trang và visual

Một filter có thể được áp dụng ở nhiều lớp:

- Report-level filter: tác động toàn báo cáo.
- Page-level filter: chỉ tác động một trang.
- Visual-level filter: chỉ tác động một visual.
- Slicer: tương tác theo thiết kế với một hoặc nhiều visual.
- Drill-through filter: truyền ngữ cảnh từ trang nguồn sang trang chi tiết.
- RLS: giới hạn dữ liệu theo danh tính người dùng.

Trong nghiệm thu, cần ghi rõ mỗi điều kiện nằm ở đâu. Một visual bị lọc thêm trạng thái Delivered có thể cho số nhỏ hơn KPI card dù hai visual cùng trang.

## 3. Ví dụ dự án và bộ số liệu chuẩn

### 3.1. Bối cảnh

Một doanh nghiệp bán hàng đa kênh nghiệm thu dashboard doanh số tháng 11/2026. Dashboard cần theo dõi số đơn xác nhận, số lượng bán, giá trị hàng trước chiết khấu, chiết khấu và giá trị đơn sau chiết khấu.

Các định nghĩa đã được chủ sở hữu nghiệp vụ phê duyệt cho bài thực hành:

- Order được tính khi có sự kiện xác nhận trong kỳ; trạng thái hiện tại có thể là Confirmed, Fulfilled hoặc Delivered. Hủy trước xác nhận bị loại; hủy sau xác nhận được xử lý bằng event/adjustment riêng theo metric contract.
- Net Order Value là tổng giá trị dòng hàng sau chiết khấu.
- Thuế và phí vận chuyển không nằm trong Net Order Value; hiển thị riêng.
- Test order, fraud order và đơn hủy trước khi xác nhận bị loại.
- Return Amount được theo dõi riêng theo ReturnCompletedDate, không trừ vào Net Order Value của kỳ đặt hàng.
- Số đơn là distinct OrderID; số lượng là tổng Quantity ở grain dòng hàng.
- Tiền tệ báo cáo là VND; ngày được hiểu theo Asia/Ho_Chi_Minh.

Đây là baseline giả định dùng cho bài tập. Dự án thực tế phải dùng metric definition đã ký của chính tổ chức.

### 3.2. Control totals kỳ vọng

| Chỉ tiêu | Giá trị baseline |
|---|---:|
| Raw source rows | 1.250 |
| Duplicate rows loại bỏ | 10 |
| Test/fraud rows loại bỏ | 5 |
| Canceled before confirmation rows loại bỏ | 15 |
| Accepted fact rows | 1.220 |
| Distinct confirmed orders | 500 |
| Distinct customers | 420 |
| Units sold | 2.400 |
| Gross merchandise amount | 1.250.000.000 VND |
| Discounts | 50.000.000 VND |
| Net Order Value | 1.200.000.000 VND |
| Tax | 96.000.000 VND |
| Shipping | 24.000.000 VND |
| Total billed amount | 1.320.000.000 VND |

Các phép kiểm tra số học:

- Accepted fact rows = 1.250 − 10 − 5 − 15 = 1.220.
- Net Order Value = 1.250.000.000 − 50.000.000 = 1.200.000.000 VND.
- Total billed amount = 1.200.000.000 + 96.000.000 + 24.000.000 = 1.320.000.000 VND.
- Average Order Value = 1.200.000.000 / 500 = 2.400.000 VND.

Return Amount của tháng có thể có control total riêng, ví dụ 20.000.000 VND theo ReturnCompletedDate. Không trừ số này khỏi Net Order Value trong ví dụ vì hai chỉ số dùng date basis và metric definition khác nhau.

### 3.3. Control totals theo kênh

| Kênh | Distinct orders | Net Order Value |
|---|---:|---:|
| Online | 300 | 720.000.000 VND |
| Retail | 200 | 480.000.000 VND |
| Total | 500 | 1.200.000.000 VND |

Kiểm tra tổng các lát cắt phải khớp tổng chung. Nếu visual có thêm kênh Marketplace hoặc Wholesale, phải ghi rõ kênh đó thuộc phạm vi hay không; không tự thêm vào tổng.

### 3.4. Control totals phải độc lập

Control totals nên được tạo từ nguồn đáng tin cậy hoặc một quy trình đối soát độc lập đã được phê duyệt. Nếu lấy số kỳ vọng từ chính measure đang kiểm thử, phép so sánh chỉ xác nhận measure khớp với chính nó.

Có thể dùng:

- Báo cáo trích xuất được Finance hoặc Data Owner xác nhận.
- SQL query trên bảng nguồn đã khóa snapshot.
- File control do hệ thống nguồn xuất.
- Bảng reconciliation được tạo từ pipeline độc lập.
- Tổng kiểm soát từ sổ phụ hoặc hệ thống giao dịch.

Phải lưu câu truy vấn, tham số, thời điểm chạy và snapshot reference.

## 4. Thiết kế control totals theo từng lớp

### 4.1. Từ nguồn đến mô hình

Không chỉ kiểm tra tổng cuối cùng. Chia kiểm tra thành các lớp:

| Lớp | Kiểm tra |
|---|---|
| Source extract | Số file, số dòng, distinct keys, tổng amount |
| Staging | Số dòng đọc được, lỗi parse, header/schema |
| Cleaned data | Dòng được giữ, dòng bị loại và lý do |
| Fact model | Grain, duplicate keys, orphan keys, amount |
| Semantic model | Measure, relationship, filter propagation |
| Report visual | KPI, subtotal, grand total, drill-through |

Khi sai lệch xuất hiện, lớp đầu tiên không khớp sẽ giúp khoanh vùng nguyên nhân.

### 4.2. Bảng reconciliation

| Control | Source expected | Model actual | Variance | Kết quả |
|---|---:|---:|---:|---|
| Accepted rows | 1.220 | 1.220 | 0 | PASS |
| Distinct orders | 500 | 500 | 0 | PASS |
| Units sold | 2.400 | 2.400 | 0 | PASS |
| Gross amount | 1.250.000.000 | 1.250.000.000 | 0 | PASS |
| Discount amount | 50.000.000 | 50.000.000 | 0 | PASS |
| Net Order Value | 1.200.000.000 | 1.200.000.000 | 0 | PASS |
| Tax | 96.000.000 | 96.000.000 | 0 | PASS |
| Shipping | 24.000.000 | 24.000.000 | 0 | PASS |

Variance được tính theo cùng đơn vị và cùng quy tắc dấu. Nếu currency có decimal precision, phải xác định làm tròn ở dòng, giao dịch hay tổng cuối cùng.

Ví dụ truy vấn trên fact đã được làm sạch, với cùng kỳ và cùng phạm vi đã khóa:

~~~sql
SELECT
    COUNT(*) AS AcceptedRows,
    COUNT(DISTINCT OrderID) AS DistinctOrders,
    SUM(Quantity) AS UnitsSold,
    SUM(GrossLineAmount) AS GrossMerchandiseAmount,
    SUM(DiscountAmount) AS DiscountAmount,
    SUM(NetLineAmount) AS NetOrderValue
FROM FactSales
WHERE OrderConfirmedDate >= '2026-11-01'
  AND OrderConfirmedDate < '2026-12-01'
  AND CountryCode = 'VN'
  AND Channel IN ('Online', 'Retail')
  AND IsTestOrder = 0
  AND IsFraudOrder = 0
  AND IsCanceledBeforeConfirmation = 0;
~~~

Truy vấn phải chạy trên đúng BatchID/snapshot đã ký. Nếu fact có dữ liệu của nhiều batch hoặc trạng thái được lưu theo lịch sử, thêm điều kiện batch và chọn phiên bản trạng thái đúng theo cutoff.

### 4.3. Kiểm tra tính duy nhất của khóa

Nếu fact ở grain order line, OrderID được phép lặp. Khóa cần kiểm tra có thể là OrderLineID hoặc tổ hợp OrderID + LineNumber.

Ví dụ SQL:

~~~sql
SELECT
    OrderID,
    LineNumber,
    COUNT(*) AS RowCount
FROM FactSales
GROUP BY
    OrderID,
    LineNumber
HAVING COUNT(*) > 1;
~~~

Kết quả mong đợi là không có dòng nào. Nếu có, phải xác định đó là duplicate ingestion, một line bị tách hợp lệ hay khóa chưa đủ thành phần.

### 4.4. Kiểm tra tổng theo lát cắt

Tổng toàn bộ có thể khớp dù dữ liệu từng nhóm bị sai bù trừ. Ví dụ Online thừa 10 triệu nhưng Retail thiếu 10 triệu, grand total vẫn đúng.

Do đó, đối soát ít nhất theo:

- Ngày hoặc tuần.
- Kênh bán.
- Khu vực.
- Nhóm sản phẩm.
- Trạng thái đơn.
- Currency nếu có nhiều tiền tệ.
- Source system hoặc batch.

Chọn các chiều có ý nghĩa nghiệp vụ và có mặt trong cả nguồn lẫn dashboard.

## 5. Áp dụng cùng phạm vi lọc khi so sánh

### 5.1. Quy trình đồng bộ filter

Trước mỗi lần so sánh:

1. Chọn đúng reporting period.
2. Xác nhận timezone và ranh giới đầu/cuối kỳ.
3. Chọn đúng date basis.
4. Chọn cùng channel, region, product và currency.
5. Áp dụng cùng included/excluded statuses.
6. Xác nhận test/fraud/canceled policy.
7. Xác nhận data snapshot hoặc batch ID.
8. Xóa filter thử nghiệm, cross-highlight và selection còn sót.
9. Ghi lại filter state trước khi chụp bằng chứng.

Không so sánh một visual đã chọn riêng một channel với control total của toàn doanh nghiệp.

### 5.2. Bộ lọc thời gian

Khoảng ngày nên được định nghĩa theo quy tắc rõ ràng, ví dụ:

- Từ 00:00 ngày 01/11/2026.
- Đến trước 00:00 ngày 01/12/2026.
- Timezone Asia/Ho_Chi_Minh.
- Date basis là OrderConfirmedDate.

Cách biểu diễn khoảng nửa mở giúp tránh lỗi timestamp ở cuối ngày. Nếu nguồn lưu UTC, chuyển đổi sang timezone báo cáo theo quy tắc đã duyệt trước khi tạo kỳ.

### 5.3. Kiểm tra filter interaction

Cần kiểm tra:

- Slicer có tác động đúng visual được thiết kế không?
- Có visual nào bị tắt interaction ngoài ý muốn không?
- Page-level filter có khác giữa các trang không?
- Drill-through có truyền đủ OrderID, channel và kỳ không?
- Bookmark có khôi phục đúng filter state không?
- Nút Reset Filters có đưa về baseline không?
- Tooltip có hiển thị ngữ cảnh lọc cần thiết không?
- RLS có giới hạn dữ liệu theo đúng vai trò không?

### 5.4. Kiểm thử RLS riêng

RLS có thể khiến tổng của từng người dùng khác tổng toàn hệ thống. Khi nghiệm thu:

- Chạy kiểm tra bằng tài khoản có quyền xem toàn bộ dữ liệu được phê duyệt.
- Chạy kiểm tra bằng từng role.
- Đối chiếu tập dữ liệu mà role được phép xem.
- Xác nhận người dùng không truy cập được dữ liệu ngoài phạm vi.
- Không coi tổng bị giới hạn bởi RLS là lỗi nếu nó đúng theo chính sách.

RLS không được dùng để che giấu dữ liệu sai hoặc làm cho tổng dashboard khớp một cách giả tạo.

## 6. Kiểm tra measure và biểu đồ

### 6.1. Measure cơ bản

Ví dụ mô hình có fact ở grain order line, các cột đã được chuẩn hóa và phạm vi nghiệp vụ đã áp dụng:

~~~dax
Net Order Value =
SUM ( FactSales[NetLineAmount] )

Units Sold =
SUM ( FactSales[Quantity] )

Confirmed Orders =
DISTINCTCOUNT ( FactSales[OrderID] )

Average Order Value =
DIVIDE (
    [Net Order Value],
    [Confirmed Orders]
)
~~~

Cần xác nhận measure dùng đúng grain. Nếu FactSales có một dòng cho mỗi order line, SUM NetLineAmount là phù hợp khi amount đã được phân bổ xuống line. Không SUM OrderHeaderAmount lặp trên từng line.

### 6.2. Measure đối chiếu với control table

Có thể nạp bảng control totals độc lập vào model với BatchID, MetricID, FilterScopeID và ExpectedValue. Khi đó tạo measure variance theo đúng metric và snapshot.

~~~dax
Net Order Value Variance =
[Net Order Value] - [Expected Net Order Value]
~~~

Bảng control phải được quản lý như dữ liệu kiểm thử, có owner và version. Không để người dùng dashboard sửa expected value tùy ý.

Ví dụ bảng control có một dòng duy nhất cho mỗi tổ hợp BatchID, MetricID và FilterScopeID. Nếu cần đối chiếu theo Channel, thêm Channel vào khóa kiểm soát. Measure expected phải chọn đúng một dòng control; nếu có nhiều dòng hoặc không có dòng, trả blank/error kiểm soát thay vì tự cộng các baseline khác phạm vi.

~~~dax
Expected Net Order Value =
CALCULATE (
    MAX ( ControlTotals[ExpectedValue] ),
    ControlTotals[MetricID] = "NET_ORDER_VALUE",
    ControlTotals[BatchID] = SELECTEDVALUE ( RefreshBatch[BatchID] ),
    ControlTotals[FilterScopeID] = SELECTEDVALUE ( FilterScope[FilterScopeID] )
)
~~~

MAX chỉ an toàn vì khóa control đã được kiểm tra duy nhất. Nếu FilterScopeID hoặc BatchID chưa chọn duy nhất, không hiển thị variance như một kết quả nghiệm thu hợp lệ.

### 6.3. Kiểm tra visual subtotal và grand total

Với mỗi visual:

- Subtotal phải bằng tổng các nhóm con trong cùng filter context.
- Grand total phải khớp control total tương ứng.
- Tỷ lệ phải được tính lại từ tử số/mẫu số ở ngữ cảnh tổng, không cộng các tỷ lệ con.
- Distinct count không nhất thiết cộng được giữa các nhóm nếu một khách xuất hiện ở nhiều nhóm.
- Blank phải được phân biệt với 0.
- Currency format và decimal precision phải đúng.

### 6.4. Kiểm tra tương tác drill-through

Chọn một dòng tổng hợp và drill tới chi tiết:

- Các khóa được truyền đầy đủ.
- Tổng chi tiết cộng lại khớp dòng tổng hợp.
- Không thiếu hoặc lặp transaction.
- Filter state được hiển thị.
- Nút quay lại không làm mất ngữ cảnh ngoài dự kiến.

## 7. Thiết lập tolerance và phân loại sai lệch

### 7.1. Không dùng một tolerance cho mọi KPI

| Loại kiểm tra | Tolerance gợi ý | Nguyên tắc |
|---|---|---|
| Distinct keys | 0 | Khóa phải khớp chính xác |
| Row count | 0 sau khi áp dụng cùng quy tắc loại | Không tự chấp nhận mất dòng |
| Integer quantity | 0 | Không chấp nhận lệch số lượng |
| Currency amount | 0.01 VND hoặc đơn vị làm tròn được duyệt | Theo quy tắc precision của nguồn |
| Percentage | Sai số rất nhỏ do rounding, ví dụ 0,01 điểm phần trăm | So tử số/mẫu số trước |
| Timestamp | Theo timezone và độ chính xác nguồn | Không bỏ qua lệch ngày |
| Refresh duration | Theo SLA | Phân loại vận hành, không phải số liệu |

Các ngưỡng trên chỉ là gợi ý. Owner phải phê duyệt tolerance cho từng KPI và từng hệ thống nguồn.

### 7.2. Phân loại kết quả

- **PASS:** kết quả khớp baseline trong tolerance.
- **PASS WITH APPROVED VARIANCE:** có chênh lệch đã giải thích, có owner và phê duyệt.
- **FAIL:** chênh lệch vượt tolerance hoặc vi phạm định nghĩa.
- **BLOCKED:** chưa đủ dữ liệu, snapshot, quyền hoặc quyết định nghiệp vụ để kết luận.
- **NOT TESTED:** test chưa được thực hiện.

Không đổi FAIL thành PASS bằng cách tăng tolerance sau khi đã thấy kết quả. Thay đổi tolerance phải có lý do, phiên bản và phê duyệt.

### 7.3. Phân loại nguyên nhân sai lệch

| Nhóm | Ví dụ | Hành động |
|---|---|---|
| Scope mismatch | Khác date range, status hoặc channel | Đồng bộ filter |
| Definition mismatch | Khác cách tính discount hoặc booked status | Xác nhận metric contract |
| Timing mismatch | Khác snapshot, late-arriving data | Đồng bộ batch/cutoff |
| Data quality | Duplicate, null key, invalid amount | Sửa nguồn hoặc pipeline |
| Transformation | Join làm nhân dòng, sai mapping | Sửa query/model |
| Semantic model | Relationship hoặc filter propagation sai | Sửa model/measure |
| Presentation | Format, subtotal, visual filter sai | Sửa report |
| Access control | RLS sai role | Sửa permission policy |

## 8. Phân tích sai lệch theo trình tự

Khi dashboard không khớp nguồn, làm theo trình tự:

1. Chụp lại filter state và snapshot ID.
2. Xác nhận metric definition và date basis.
3. So số dòng nguồn trước biến đổi.
4. Kiểm tra duplicate, missing key và rejected rows.
5. So số dòng sau từng bước transform.
6. Kiểm tra join cardinality và fan-out.
7. So control totals ở fact table.
8. Kiểm tra relationship và filter direction.
9. Kiểm tra measure và filter context.
10. Kiểm tra visual-level filter, interaction và rounding.
11. Ghi variance, root cause, owner và cách khắc phục.
12. Chạy lại regression tests sau khi sửa.

Không bắt đầu bằng việc sửa biểu đồ hoặc thay đổi công thức tổng thể khi chưa xác định lớp đầu tiên phát sinh sai lệch.

### 8.1. Ví dụ lỗi do duplicate

Nếu nguồn có 1.250 dòng, loại 10 dòng duplicate, 5 dòng test/fraud và 15 dòng hủy trước xác nhận thì fact hợp lệ còn 1.220 dòng. Nếu dashboard hiển thị 1.230 dòng, cần kiểm tra liệu 10 duplicate đã bị loại hay chưa.

### 8.2. Ví dụ lỗi do filter scope

Nếu baseline Net Order Value là 1,2 tỷ VND cho cả Online và Retail, nhưng dashboard đang lọc Online thì 720 triệu VND là kết quả đúng trong filter context đó. Đây không phải lỗi measure. Lỗi nằm ở việc người kiểm thử so sánh hai phạm vi khác nhau.

### 8.3. Ví dụ lỗi do fan-out

Nếu một order line ghép với nhiều dòng payment hoặc shipment, join có thể nhân bản NetLineAmount. Kiểm tra distinct OrderLineID trước và sau join, tổng amount trước và sau join, cùng cardinality của từng quan hệ.

## 9. Thiết kế test plan và bằng chứng

### 9.1. Cấu trúc test case

Mỗi test case cần:

| Trường | Ý nghĩa |
|---|---|
| Test ID | Mã duy nhất |
| Requirement ID | Yêu cầu được kiểm tra |
| Metric/Visual | KPI hoặc visual |
| Preconditions | Snapshot, role, trạng thái refresh |
| Filter State | Bộ lọc phải áp dụng |
| Test Steps | Các thao tác |
| Expected Result | Kết quả kỳ vọng |
| Actual Result | Kết quả thực tế |
| Variance | Chênh lệch |
| Status | PASS/FAIL/BLOCKED/NOT TESTED |
| Evidence | Ảnh, query result, log |
| Tester | Người thực hiện |
| Defect ID | Mã lỗi nếu có |

### 9.2. Bộ test tối thiểu

| Test ID | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| BI-001 | Refresh snapshot | Đúng BatchID và data cutoff |
| BI-002 | Accepted row count | 1.220 |
| BI-003 | Distinct OrderID | 500 |
| BI-004 | Units Sold | 2.400 |
| BI-005 | Gross merchandise amount | 1.250.000.000 VND |
| BI-006 | Discount amount | 50.000.000 VND |
| BI-007 | Net Order Value | 1.200.000.000 VND |
| BI-008 | AOV | 2.400.000 VND |
| BI-009 | Channel split | Online 720 triệu; Retail 480 triệu |
| BI-010 | Filter reset | Trở về đúng baseline |
| BI-011 | Drill-through | Chi tiết khớp dòng được chọn |
| BI-012 | RLS | Mỗi role chỉ xem đúng phạm vi |
| BI-013 | Return Amount | Dùng ReturnCompletedDate, không trừ vào Net Order Value |
| BI-014 | Refresh failure | Hiển thị trạng thái lỗi và không phát hành dữ liệu cũ như mới |

### 9.3. Bằng chứng cần lưu

- Metric dictionary đã ký.
- Filter manifest.
- Query hoặc file control totals.
- Batch ID và refresh log.
- Kết quả reconciliation.
- Ảnh dashboard với filter state hiển thị.
- Query result cho các test trọng yếu.
- Defect log và bằng chứng retest.
- UAT feedback.
- Biên bản sign-off.

Ảnh chụp không thay thế được query result khi cần xác minh số dòng hoặc khóa. Bằng chứng phải đủ để người khác lặp lại phép kiểm tra.

## 10. User Acceptance Testing

### 10.1. Chọn người kiểm thử

Nên có đại diện:

- Business Owner: xác nhận câu hỏi và KPI.
- Data Owner: xác nhận dữ liệu nguồn và control totals.
- BI Developer: hỗ trợ kỹ thuật và sửa lỗi.
- Analyst: kiểm tra công thức, filter và phân tích.
- End User: xác nhận khả năng sử dụng và hành động.
- Security/Admin Owner: xác nhận RLS và quyền truy cập.

Người phát triển không nên là người duy nhất tự ký nghiệm thu nghiệp vụ.

### 10.2. Kịch bản UAT

Một phiên UAT nên yêu cầu người dùng thực hiện nhiệm vụ thực tế:

1. Chọn kỳ báo cáo đã chốt.
2. Xác định Net Order Value toàn công ty.
3. Phân tích Online và Retail.
4. Tìm nhóm sản phẩm đóng góp lớn nhất.
5. Drill tới một OrderID cụ thể.
6. Xác nhận chi tiết khớp tổng.
7. Reset filter và trở về overview.
8. Xuất danh sách ngoại lệ nếu được cấp quyền.
9. Đọc trạng thái refresh và data cutoff.
10. Nêu quyết định hoặc hành động họ có thể thực hiện từ báo cáo.

UAT không chỉ hỏi người dùng có thích màu sắc hay không. Nó kiểm tra dashboard có giúp họ hoàn thành công việc đã xác định không.

### 10.3. Ghi nhận feedback

Phân loại feedback:

- Defect: kết quả sai hoặc tính năng không hoạt động.
- Requirement gap: thiếu chức năng đã được yêu cầu.
- Change request: yêu cầu mới ngoài baseline.
- Usability issue: khó hiểu hoặc khó thao tác.
- Training need: người dùng cần hướng dẫn.

Không tự động coi mọi feedback là defect. Change request có thể cần ước lượng, phê duyệt và lên phiên bản sau.

## 11. Quản lý defect, retest và regression

### 11.1. Defect log

Mỗi lỗi nên ghi:

- Defect ID.
- Test ID liên quan.
- Mô tả và bước tái hiện.
- Expected vs actual.
- Filter state và snapshot.
- Severity/Priority.
- Root cause.
- Owner.
- Target fix version.
- Retest result.
- Closure evidence.

### 11.2. Severity gợi ý

| Mức | Mô tả | Ví dụ |
|---|---|---|
| Critical | Sai KPI trọng yếu, rò dữ liệu hoặc tổng bị nhân lớn | Net Order Value bị nhân đôi; RLS lộ dữ liệu |
| High | Một nhóm nghiệp vụ hoặc trang chính sai | Kênh Retail bị bỏ khỏi tổng |
| Medium | Lỗi một visual hoặc chức năng phụ | Drill-through thiếu một filter |
| Low | Trình bày hoặc nhãn chưa rõ | Tooltip thiếu đơn vị |

Severity cần được dự án phê duyệt và có thể khác theo mức ảnh hưởng quyết định.

### 11.3. Retest và regression

Sau khi sửa:

1. Chạy lại test thất bại.
2. Chạy các test phụ thuộc cùng query/model/measure.
3. Kiểm tra control totals ở mức tổng và chiều phân tích.
4. Kiểm tra filter interactions và RLS liên quan.
5. Ghi version mới và bằng chứng.
6. Đóng lỗi khi expected và actual khớp.

Không chỉ retest visual bị lỗi nếu thay đổi ảnh hưởng shared measure hoặc relationship.

## 12. Sign-off và quản lý thay đổi baseline

### 12.1. Điều kiện sign-off

Có thể ký nghiệm thu khi:

- Tất cả test Must-have đã PASS.
- Không còn defect Critical hoặc High chưa xử lý.
- Sai lệch được duyệt có owner, lý do và thời hạn.
- Metric definitions và filter scope không còn tranh chấp.
- Control totals khớp trong tolerance.
- RLS và refresh được kiểm tra.
- Business Owner và Data Owner xác nhận.
- Có hướng dẫn vận hành và người nhận ownership.

### 12.2. Mẫu biên bản sign-off

| Trường | Nội dung |
|---|---|
| Project/Dashboard | Tên dashboard |
| Report Version | Phiên bản báo cáo |
| Semantic Model Version | Phiên bản model |
| Metric Contract Version | Phiên bản định nghĩa KPI |
| Filter Manifest Version | Phiên bản phạm vi lọc |
| Data Snapshot/Batch | Batch được nghiệm thu |
| Control Totals | Tài liệu hoặc bảng tổng kiểm soát |
| Test Summary | Tổng test pass/fail/blocked |
| Open Defects | Lỗi còn mở và mức độ |
| Approved Variances | Sai lệch được chấp nhận |
| Business Owner | Người ký nghiệp vụ |
| Data Owner | Người ký dữ liệu |
| BI Owner | Người ký kỹ thuật |
| Sign-off Date | Ngày ký |
| Decision | Approved/Approved with Conditions/Rejected |

### 12.3. Thay đổi sau khi baseline được ký

Nếu đổi định nghĩa KPI, filter scope hoặc control totals:

1. Ghi change request.
2. Nêu lý do và tác động.
3. Xác định metric, trang và nhóm người dùng bị ảnh hưởng.
4. Cập nhật phiên bản contract.
5. Tạo control totals mới.
6. Chạy regression tests.
7. Xin phê duyệt từ owner liên quan.
8. Lưu baseline cũ để có thể truy vết.

Không thay control totals sau khi thấy dashboard lệch chỉ để làm cho kết quả PASS.

## 13. Checklist nghiệm thu cuối cùng

### 13.1. Baseline

- [ ] Metric definitions đã được ký.
- [ ] Grain và date basis được ghi rõ.
- [ ] Filter manifest có version.
- [ ] Timezone, cutoff và currency đã thống nhất.
- [ ] Snapshot ID và BatchID đã khóa.
- [ ] Control totals có nguồn độc lập.
- [ ] Tolerance đã được owner duyệt.

### 13.2. Dữ liệu và mô hình

- [ ] Row count khớp sau cùng quy tắc loại.
- [ ] Distinct keys và grain hợp lệ.
- [ ] Duplicate và orphan keys được kiểm tra.
- [ ] Quantity và amount khớp.
- [ ] Tổng theo channel/region/product khớp.
- [ ] Không có fan-out.
- [ ] Null, zero và rounding được xử lý theo contract.
- [ ] Ngoại lệ có mã, owner và trạng thái.

### 13.3. Báo cáo và vận hành

- [ ] Measure khớp control totals.
- [ ] Visual subtotal và grand total đúng.
- [ ] Slicer, page filter và visual filter đúng.
- [ ] Drill-through và bookmark đúng.
- [ ] RLS được test theo role.
- [ ] Refresh status và data freshness rõ ràng.
- [ ] UAT hoàn thành.
- [ ] Defect được đóng hoặc phê duyệt có điều kiện.
- [ ] Sign-off được lưu.
- [ ] Có owner vận hành sau bàn giao.

## 14. Bài tập thực hành

Một doanh nghiệp nghiệm thu dashboard doanh số tháng 11/2026. Baseline đã được ký:

- Reporting period: 01/11/2026 đến hết 30/11/2026.
- Timezone: Asia/Ho_Chi_Minh.
- Date basis: OrderConfirmedDate.
- Channels: Online và Retail.
- Geography: Việt Nam.
- Included statuses: Confirmed, Fulfilled, Delivered.
- Exclusions: Test, fraud và canceled before confirmation.
- Currency: VND.
- Snapshot: BI-2026-11-30-2359.

Control totals độc lập:

- Raw source rows: 1.250.
- Duplicate rows: 10.
- Test/fraud rows: 5.
- Canceled before confirmation rows: 15.
- Accepted fact rows: 1.220.
- Distinct orders: 500.
- Units sold: 2.400.
- Gross merchandise amount: 1.250.000.000 VND.
- Discounts: 50.000.000 VND.
- Net Order Value: 1.200.000.000 VND.
- Online: 300 orders, 720.000.000 VND.
- Retail: 200 orders, 480.000.000 VND.

Kết quả dashboard khi kiểm thử:

- Accepted fact rows: 1.230.
- Distinct orders: 500.
- Units sold: 2.400.
- Gross merchandise amount: 1.260.000.000 VND.
- Discounts: 60.000.000 VND.
- Net Order Value: 1.200.000.000 VND.
- Online: 730.000.000 VND.
- Retail: 470.000.000 VND.

### Bài 1 — Kiểm tra baseline

Liệt kê các thuộc tính phải giống nhau trước khi so sánh dashboard với control totals. Giải thích vì sao cùng tháng nhưng khác date basis có thể tạo ra số khác.

### Bài 2 — Tính variance

Tính variance cho accepted rows, distinct orders, units sold, gross amount, discounts và Net Order Value. Xác định các chỉ tiêu nào khớp và không khớp.

### Bài 3 — Tìm lỗi bị che bởi grand total

Net Order Value tổng thể trên dashboard bằng 1,2 tỷ VND. Tuy nhiên Online là 730 triệu và Retail là 470 triệu, trong khi baseline lần lượt là 720 triệu và 480 triệu. Giải thích vì sao chỉ kiểm tra grand total không đủ.

### Bài 4 — Xây dựng test case

Viết test case cho row count, Net Order Value, channel split, filter reset và drill-through. Mỗi test phải có filter state, expected result và evidence.

### Bài 5 — Thiết lập tolerance

Đề xuất tolerance cho row count, distinct keys, units, currency amount và percentage. Giải thích trường hợp nào phải bằng 0 tuyệt đối.

### Bài 6 — Phân tích root cause

Dashboard có 1.230 rows thay vì 1.220, gross amount cao hơn 10 triệu, discount cao hơn 10 triệu nhưng Net Order Value tổng vẫn khớp. Nêu các nguyên nhân có thể xảy ra và thứ tự kiểm tra.

### Bài 7 — Nghiệm thu RLS

Một người dùng Retail chỉ được xem dữ liệu Retail. Nêu cách kiểm tra tổng của role này và cách chứng minh dữ liệu Online không bị lộ.

### Bài 8 — Viết biên bản sign-off

Tạo mẫu kết luận nghiệm thu cho tình huống có một số test FAIL, một số test PASS và một defect đang chờ xử lý. Nêu điều kiện để được Approved with Conditions hoặc phải Rejected.

## 15. Gợi ý tự đối chiếu

### Bài 1

Baseline cần gồm reporting period, timezone, date basis, channel, geography, included/excluded statuses, currency, snapshot/batch, metric definitions và tolerance. Cùng tháng nhưng dùng OrderCreatedDate thay OrderConfirmedDate sẽ đưa các đơn tạo trong tháng nhưng xác nhận tháng sau vào phạm vi khác.

### Bài 2

| Chỉ tiêu | Expected | Actual | Variance |
|---|---:|---:|---:|
| Accepted rows | 1.220 | 1.230 | +10 |
| Distinct orders | 500 | 500 | 0 |
| Units sold | 2.400 | 2.400 | 0 |
| Gross amount | 1.250.000.000 | 1.260.000.000 | +10.000.000 |
| Discounts | 50.000.000 | 60.000.000 | +10.000.000 |
| Net Order Value | 1.200.000.000 | 1.200.000.000 | 0 |

Net Order Value khớp vì gross và discount cùng tăng 10 triệu. Nhưng row count, gross và discount đều lệch; không thể kết luận dữ liệu đúng chỉ vì KPI cuối cùng khớp.

### Bài 3

Grand total khớp do sai lệch bù trừ: Online cao hơn 10 triệu và Retail thấp hơn 10 triệu. Phải đối soát theo channel và truy tới order/line để xác định dòng bị phân loại sai hoặc bị chuyển kênh.

### Bài 4

Ví dụ:

| Test | Filter state | Expected | Evidence |
|---|---|---|---|
| Row count | Baseline toàn kỳ | 1.220 | Query result + screenshot filter |
| Net Order Value | Baseline toàn kỳ | 1.200.000.000 VND | Control query + KPI visual |
| Channel split | Baseline, group by Channel | Online 720m; Retail 480m | Bảng chi tiết |
| Filter reset | Sau khi chọn Online, bấm Reset | Trở về toàn bộ baseline | Screenshot trước/sau |
| Drill-through | Chọn một OrderID | Chi tiết cộng lại khớp order | Detail query và report page |

### Bài 5

- Row count: tolerance 0.
- Distinct keys: tolerance 0.
- Units: tolerance 0 nếu là số nguyên và cùng quy tắc.
- Currency amount: theo precision nguồn; có thể 0,01 VND nếu decimal được giữ, hoặc theo đơn vị làm tròn được Finance duyệt.
- Percentage: có thể chấp nhận sai số trình bày nhỏ, ví dụ 0,01 điểm phần trăm, nhưng phải so tử số và mẫu số trước.

Không dùng tolerance để bỏ qua duplicate hoặc thiếu giao dịch.

### Bài 6

Khả năng:

- Dashboard chưa loại 10 duplicate rows.
- Có thêm 10 dòng hợp lệ nhưng control snapshot không cùng batch.
- Gross và discount bị cộng trùng ở một nhánh join hoặc phân bổ.
- Dòng bị chuyển kênh khiến Online tăng và Retail giảm.
- Một số dòng có gross/discount tăng cùng lượng nên Net Order Value vẫn khớp.

Thứ tự kiểm tra: snapshot/filter → raw row count → duplicate key → exclusions → join cardinality → channel mapping → gross/discount transform → measure.

### Bài 7

Dùng tài khoản test Retail và xác nhận:

- Chỉ có channel Retail trong detail rows.
- Net Order Value là 480.000.000 VND theo baseline.
- Không drill-through, export hoặc tooltip để xem Online.
- Thử truy cập một OrderID Online trực tiếp phải bị chặn.
- Kiểm tra role với tài khoản không có quyền toàn cục.
- Lưu ảnh và kết quả truy cập làm bằng chứng.

### Bài 8

**Approved with Conditions** chỉ phù hợp khi các KPI trọng yếu và control totals đạt, không có lỗi bảo mật/critical, các sai lệch còn lại đã được giải thích, có owner, thời hạn và biện pháp hạn chế rõ ràng, Business Owner chấp nhận bằng văn bản.

**Rejected** nếu KPI trọng yếu sai, filter scope không đáng tin, thiếu dữ liệu quan trọng, có fan-out, RLS lộ dữ liệu, hoặc chênh lệch chưa giải thích vượt tolerance. Ghi rõ defect, người phụ trách và điều kiện để kiểm thử lại.

**Ghi nhớ:** Nghiệm thu BI chỉ có ý nghĩa khi tất cả bên cùng kiểm tra trên một baseline: cùng định nghĩa KPI, cùng phạm vi lọc, cùng snapshot và cùng control totals. Hãy kiểm tra từ nguồn đến visual, cả tổng chung lẫn từng lát cắt, phân loại mọi sai lệch và lưu bằng chứng có thể lặp lại. Không dùng một grand total khớp để che đi các nhóm dữ liệu đang sai.

