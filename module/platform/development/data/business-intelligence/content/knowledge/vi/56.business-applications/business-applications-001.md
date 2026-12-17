# Thiết kế báo cáo doanh thu, chiết khấu và lợi nhuận theo nhiều chiều

> **Chương:** Ứng dụng nghiệp vụ  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Báo cáo doanh thu thường bắt đầu bằng một câu hỏi đơn giản: tháng này bán được bao nhiêu? Nhưng để ra quyết định, nhà quản lý còn cần biết doanh thu đến từ sản phẩm, khách hàng, khu vực, kênh bán và chương trình khuyến mãi nào; mức chiết khấu có đang tăng nhanh hơn doanh thu không; sản phẩm bán chạy có thực sự tạo lợi nhuận tốt không.

Một báo cáo đa chiều cần thống nhất định nghĩa doanh thu, chiết khấu, hoàn trả, giá vốn và lợi nhuận trước khi thiết kế biểu đồ. Nếu không, hai trang dashboard có thể dùng cùng tên KPI nhưng tính khác nhau; tổng doanh thu theo sản phẩm có thể đúng trong khi tổng theo chương trình khuyến mãi bị nhân đôi do quan hệ nhiều-nhiều.

Bài này hướng dẫn thiết kế bộ báo cáo doanh thu, chiết khấu và lợi nhuận từ định nghĩa nghiệp vụ, grain dữ liệu, mô hình sao, phép tính KPI, đến dashboard và kiểm thử đối soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định câu hỏi kinh doanh mà báo cáo doanh thu và lợi nhuận cần trả lời.
2. Chuẩn hóa doanh thu trước chiết khấu, chiết khấu, hoàn trả, doanh thu thuần, giá vốn và lợi nhuận.
3. Chọn grain phù hợp cho dữ liệu bán hàng và tránh cộng trùng.
4. Thiết kế fact table và dimension cho phân tích đa chiều.
5. Phân bổ chiết khấu cấp đơn hàng về dòng hàng theo quy tắc có thể đối soát.
6. Xử lý hoàn trả, hủy đơn, thuế, tiền tệ và thời điểm ghi nhận.
7. Viết truy vấn và measure để tính KPI nhất quán.
8. Thiết kế trang tổng quan, phân tích chiết khấu và phân tích lợi nhuận.
9. Đọc kết quả theo sản phẩm, khách hàng, khu vực, kênh và chương trình.
10. Kiểm tra số liệu với hệ thống nguồn và xác định giới hạn của chỉ số lợi nhuận.

## 2. Câu hỏi kinh doanh cần trả lời

Trước khi tạo bảng hoặc biểu đồ, hãy xác định người dùng cần ra quyết định gì.

| Nhóm người dùng | Câu hỏi điển hình | Quyết định hỗ trợ |
|---|---|---|
| Ban điều hành | Doanh thu thuần và lợi nhuận gộp có đạt mục tiêu? | Điều chỉnh mục tiêu và phân bổ nguồn lực |
| Sales Manager | Khu vực/kênh/nhân viên nào tăng hoặc giảm doanh thu? | Phân bổ đội bán hàng và kế hoạch bán |
| Product Manager | Sản phẩm nào tạo doanh thu và biên lợi nhuận tốt? | Danh mục sản phẩm, giá và tồn kho |
| Promotion Manager | Chương trình nào dùng nhiều chiết khấu nhưng ít tạo lợi nhuận tăng thêm? | Tiếp tục, sửa hoặc dừng khuyến mãi |
| Finance | Doanh thu, giảm giá, hoàn tiền và giá vốn có đối soát được không? | Chốt kỳ và kiểm soát tài chính |
| Channel Manager | Kênh nào có doanh thu và lợi nhuận sau phí tốt? | Điều chỉnh ngân sách và chính sách kênh |

Một báo cáo tốt không chỉ xếp hạng doanh thu. Nó cho thấy phần doanh thu đó đã phải dùng bao nhiêu chiết khấu, phát sinh bao nhiêu hoàn trả, tiêu tốn bao nhiêu giá vốn và còn lại bao nhiêu lợi nhuận.

## 3. Chuẩn hóa định nghĩa KPI

Các tên KPI dưới đây là một quy ước mẫu để xây dựng mô hình. Tổ chức cần được Finance và business owner phê duyệt định nghĩa chính thức, đặc biệt về thời điểm ghi nhận doanh thu, xử lý thuế và hoàn trả.

### 3.1. Doanh thu trước chiết khấu (Gross Sales)

Giá trị hàng hóa/dịch vụ được ghi nhận trước khi trừ chiết khấu, theo giá bán quy định và không bao gồm thuế thu hộ nếu chính sách kế toán coi thuế đó là khoản phải nộp.

\[
\text{Gross Sales} = \sum(\text{Quantity} \times \text{List Unit Price})
\]

Nếu doanh nghiệp có giá bán thực tế khác giá niêm yết, cần xác định trường giá nào là cơ sở. Không dùng giá niêm yết để tính doanh thu nếu hệ thống nguồn ghi nhận doanh thu theo giá giao dịch khác.

### 3.2. Chiết khấu (Discount Amount)

Tổng mức giảm giá được ghi nhận cho giao dịch:

\[
\text{Discount Amount} =
\text{Line Discount} + \text{Allocated Order Discount}
\]

Chiết khấu có thể đến từ:

- Giảm giá trực tiếp trên dòng sản phẩm.
- Mã khuyến mãi áp dụng cho toàn đơn hàng.
- Chiết khấu theo hợp đồng hoặc khách hàng.
- Voucher do doanh nghiệp tài trợ.
- Voucher do đối tác tài trợ.

Nếu cần phân tích hiệu quả chương trình, phải lưu loại chiết khấu và bên chịu chi phí. Voucher do đối tác tài trợ có thể được hạch toán khác với khoản giảm giá doanh nghiệp tự chịu.

### 3.3. Hoàn trả/giảm trừ doanh thu (Returns and Allowances)

Giá trị hàng trả lại, hoàn tiền hoặc khoản giảm trừ sau bán, được quy đổi về cùng quy ước tiền tệ và không bao gồm phần thuế thu hộ nếu chính sách yêu cầu.

Phải xác định hoàn trả được ghi nhận theo ngày yêu cầu, ngày chấp thuận, ngày hoàn tiền hay ngày chứng từ kế toán. Không trộn các mốc này trong một KPI mà không ghi rõ.

### 3.4. Doanh thu thuần (Net Sales Revenue)

Theo quy ước mẫu:

\[
\text{Net Sales Revenue} =
\text{Gross Sales} - \text{Discount Amount} - \text{Returns}
\]

Nếu hệ thống tài chính có các khoản giảm trừ khác như rebate, allowance hoặc credit note, cần đưa vào định nghĩa và mô hình riêng. Không tự ý gộp chúng vào discount nếu Finance phân loại khác.

### 3.5. Giá vốn và lợi nhuận gộp

Giá vốn hàng bán (Cost of Goods Sold, COGS) là chi phí hàng hóa/dịch vụ tương ứng với phần doanh thu đã ghi nhận, theo chính sách tính giá vốn của doanh nghiệp.

\[
\text{Gross Profit} = \text{Net Sales Revenue} - \text{Net COGS}
\]

\[
\text{Gross Margin \%} =
\frac{\text{Gross Profit}}{\text{Net Sales Revenue}}
\]

Net COGS cần phản ánh điều chỉnh giá vốn khi hàng trả lại được nhập kho và đủ điều kiện bán lại. Hàng hư hỏng hoặc không thể tái nhập kho có thể được xử lý khác.

### 3.6. Lợi nhuận đóng góp, lợi nhuận hoạt động và lợi nhuận ròng

Không gọi mọi chỉ số còn lại sau giá vốn là “lợi nhuận” mà không nêu rõ phạm vi chi phí.

| Chỉ số | Công thức khái quát | Phạm vi |
|---|---|---|
| Gross Profit | Net Sales Revenue - Net COGS | Sau giá vốn |
| Contribution Profit | Gross Profit - Variable Selling Costs | Trừ phí biến đổi như phí thanh toán, hoa hồng hoặc giao hàng nếu được phân loại |
| Operating Profit | Contribution Profit - Fixed/Other Operating Expenses, nếu Contribution Profit đã trừ chi phí biến đổi | Hoặc Gross Profit - Total Operating Expenses nếu Total Operating Expenses đã bao gồm toàn bộ chi phí biến đổi |
| Net Profit | Operating Profit + Non-operating Income - Non-operating Expenses - Tax | Cần dữ liệu tài chính đầy đủ |

Nếu mô hình chỉ có doanh thu, chiết khấu và giá vốn thì chỉ nên báo cáo lợi nhuận gộp. Không suy diễn lợi nhuận ròng khi chưa có chi phí vận hành, chi phí tài chính và thuế.

Net Sales Revenue ở đây là chỉ số thương mại theo quy ước mẫu, trừ toàn bộ discount áp dụng cho khách hàng. Báo cáo lãi lỗ kế toán có thể phân loại khoản nhà cung cấp tài trợ hoặc rebate khác với discount doanh nghiệp chịu; cần có mapping riêng để đối soát với Finance.

### 3.7. Các tỷ lệ hỗ trợ

\[
\text{Discount Rate} =
\frac{\text{Discount Amount}}{\text{Gross Sales}}
\]

\[
\text{Return Rate} =
\frac{\text{Returns}}{\text{Gross Sales}}
\]

\[
\text{Average Selling Price} =
\frac{\text{Net Sales Revenue}}{\text{Net Units Sold}}
\]

Net Units Sold = số lượng đã ghi nhận bán trừ số lượng hoàn trả theo cùng date basis. Nếu mẫu số bằng 0, không tính Average Selling Price.

Tỷ lệ phải được tính lại từ tổng tử số và mẫu số trong filter context hiện tại. Không lấy trung bình đơn giản của tỷ lệ theo từng sản phẩm hoặc từng khu vực khi tổng hợp lên toàn công ty.

## 4. Quy ước nghiệp vụ trước khi xây dựng mô hình

Tạo một metric definition sheet hoặc data contract ghi rõ:

| Thuộc tính | Câu hỏi cần chốt |
|---|---|
| Revenue recognition date | Ghi nhận theo ngày giao hàng, xuất hóa đơn hay mốc kế toán nào? |
| Gross sales basis | Dùng list price hay transaction price trước discount? |
| Discount | Bao gồm loại voucher, rebate và chiết khấu nào? |
| Returns | Dùng ngày hoàn tiền hay ngày chấp thuận hoàn trả? |
| Tax | VAT/thuế bán hàng có được loại khỏi doanh thu không? |
| Shipping | Phí vận chuyển là doanh thu, khoản thu hộ hay chi phí? |
| COGS | Theo FIFO, bình quân hay phương pháp được Finance phê duyệt? |
| Currency | Dùng tiền tệ giao dịch hay tiền tệ báo cáo? |
| Exchange rate | Dùng tỷ giá ngày giao dịch, ngày ghi nhận hay tỷ giá kế toán? |
| Grain | Một dòng là order line, invoice line hay một sự kiện ghi nhận? |
| Status | Đơn pending, cancelled, partially fulfilled được xử lý ra sao? |

Các quy tắc này cần có owner và ngày hiệu lực. Khi định nghĩa thay đổi, lưu version để người dùng hiểu vì sao số liệu lịch sử khác với báo cáo hiện tại.

## 5. Các chiều phân tích (Dimensions)

Một báo cáo đa chiều thường phân tích theo các nhóm sau:

| Dimension | Thuộc tính ví dụ | Câu hỏi |
|---|---|---|
| Date | Ngày, tuần, tháng, quý, năm, fiscal period | Doanh thu thay đổi theo thời gian ra sao? |
| Product | SKU, tên, brand, category, subcategory | Sản phẩm nào đóng góp doanh thu/lợi nhuận? |
| Customer | Customer ID, segment, cohort, loyalty tier | Nhóm khách hàng nào mua nhiều và có biên tốt? |
| Geography | Country, region, province, store | Khu vực nào đạt mục tiêu? |
| Channel | Online, retail, marketplace, distributor | Kênh nào hiệu quả? |
| Salesperson | Nhân viên, nhóm, manager | Hiệu quả bán hàng theo đội ra sao? |
| Promotion | Campaign, coupon, promotion type, funding party | Chiết khấu nào tạo giá trị? |
| Order | Order type, fulfillment mode, payment method | Loại giao dịch nào ảnh hưởng kết quả? |

### 5.1. Phân cấp chiều thời gian

Ngày → Tuần → Tháng → Quý → Năm.

Nếu doanh nghiệp dùng fiscal calendar khác năm dương lịch, cần có fiscal year, fiscal period và week definition riêng. Không dùng tuần ISO và tuần bán lẻ thay thế nhau nếu kỳ chốt không giống.

### 5.2. Phân cấp sản phẩm và địa lý

- Product: Category → Subcategory → Brand → SKU.
- Geography: Country → Region → Province/City → Store.
- Sales organization: Business Unit → Sales Team → Salesperson.

Dimension cần có surrogate key và quy tắc quản lý lịch sử khi thuộc tính thay đổi. Ví dụ một cửa hàng chuyển Region; nếu cần báo cáo theo vùng tại thời điểm bán, dùng slowly changing dimension hoặc thuộc tính lịch sử tương ứng.

## 6. Xác định grain và mô hình dữ liệu

Grain phải được chốt trước khi tạo fact table. Một grain phù hợp cho báo cáo bán hàng chi tiết là:

**Một dòng trong FactSalesLine đại diện cho một dòng sản phẩm của một đơn hàng tại một sự kiện ghi nhận bán hàng đã được xác nhận.**

Nếu một order line được giao nhiều lần hoặc xuất hóa đơn nhiều lần, cần quyết định grain là order line hay shipment/invoice line. Không trộn nhiều grain trong cùng fact table.

### 6.1. Mô hình sao tham khảo

~~~text
                    DimDate
                       |
DimProduct ---- FactSalesLine ---- DimCustomer
                       |
                 DimGeography
                       |
                   DimChannel
                       |
                  DimSalesperson
                       |
                  DimPromotion

FactReturnsLine ---- DimDate (Return Date)
FactSalesTarget ---- DimDate / Product / Geography / Channel
~~~

Đây là sơ đồ logic. Một số dimension có thể liên kết bằng role-playing date key hoặc bridge tùy thiết kế. FactReturnsLine và FactSalesLine cần được tổng hợp/ghép theo khóa phù hợp trước khi đưa vào cùng một grain báo cáo.

### 6.2. FactSalesLine

Các trường gợi ý:

| Trường | Ý nghĩa |
|---|---|
| SalesLineKey | Khóa dòng trong warehouse |
| OrderID, OrderLineID | Khóa giao dịch nguồn |
| RecognitionDateKey | Ngày ghi nhận doanh thu |
| ProductKey | Sản phẩm |
| CustomerKey | Khách hàng |
| GeographyKey | Khu vực |
| ChannelKey | Kênh |
| SalespersonKey | Nhân viên |
| PromotionKey | Chương trình chính nếu có |
| Quantity | Số lượng ghi nhận bán |
| GrossSalesReportingCurrency | Doanh thu trước discount |
| LineDiscountReportingCurrency | Chiết khấu cấp dòng |
| AllocatedOrderDiscountReportingCurrency | Chiết khấu cấp đơn đã phân bổ |
| ReturnsReportingCurrency | Giá trị hoàn trả đã ghi nhận |
| NetCOGSReportingCurrency | Giá vốn sau điều chỉnh hàng trả |

Trong ví dụ FactSalesLine, ReturnsReportingCurrency là khoản hoàn trả được phân bổ về dòng bán gốc để phân tích net sales theo kỳ ghi nhận doanh thu. Nếu cần báo cáo theo ngày hoàn trả, dùng FactReturnsLine và ReturnDateKey riêng. Không dùng cùng một khoản hoàn trả ở cả hai fact trong cùng phép cộng.

NetCOGSReportingCurrency trong cùng ví dụ cũng được điều chỉnh theo chính sách attribution đã chọn. Nếu trả hàng được ghi nhận theo kỳ hoàn trả, hãy giữ COGS reversal trong FactReturnsLine theo ReturnDateKey; nếu restate kỳ bán gốc, phân bổ điều chỉnh về SalesLineKey. Ghi rõ lựa chọn để Net Sales và Net COGS dùng cùng date basis.

Nếu một dòng có nhiều chương trình khuyến mãi, không lưu nhiều PromotionKey vào một cột rồi join trực tiếp sang bảng promotion. Hãy dùng fact/bridge riêng cho quan hệ nhiều-nhiều hoặc quy tắc phân bổ được duyệt.

### 6.3. Các fact bổ sung

- **FactReturnsLine:** một dòng cho sự kiện hoàn trả/credit note, có ReturnDateKey, OriginalSalesLineKey, quantity returned, refund amount và inventory disposition.
- **FactDiscountApplication:** một dòng cho từng lần áp dụng discount/coupon/promotion, có discount type, funding party và amount.
- **FactSalesTarget:** chỉ tiêu doanh thu/lợi nhuận theo kỳ và chiều quản trị.
- **FactCost:** chi phí biến đổi hoặc chi phí phân bổ nếu cần báo cáo contribution/operating profit.

Không join trực tiếp hai fact table có nhiều dòng cho cùng order line rồi cộng measure. Hãy tổng hợp mỗi fact về grain chung trước hoặc dùng measure/relationship phù hợp để tránh fanout.

FactSalesTarget thường có grain khác FactSalesLine, chẳng hạn tháng × Region × Channel. Hãy tổng hợp actual và target riêng về cùng grain phân tích rồi mới so sánh; không join target tháng vào từng order line vì sẽ lặp giá trị target theo số giao dịch.

Trong sơ đồ sao, DimPromotion chỉ nối trực tiếp với FactSalesLine khi mỗi dòng có đúng một promotion chính hoặc đã có quy tắc phân bổ. Nếu một order line được áp dụng nhiều promotion, dùng FactDiscountApplication/bridge và chỉ phân tích amount additive sau khi đã phân bổ; nếu không, lọc theo promotion có thể nhân doanh thu.

## 7. Phân bổ chiết khấu cấp đơn hàng

Một đơn hàng có nhiều dòng sản phẩm nhưng chỉ có một mã giảm giá cấp đơn. Để báo cáo doanh thu thuần và lợi nhuận theo sản phẩm, cần phân bổ chiết khấu đó về dòng hàng.

Một quy tắc phổ biến là phân bổ theo tỷ trọng giá trị đủ điều kiện của dòng hàng. Ví dụ dưới đây dùng Gross Line Amount trước order-level discount; nếu chính sách quy định order discount chỉ áp dụng sau line discount, mẫu số và tử số phải dùng cùng cơ sở đủ điều kiện sau line discount:

\[
\text{Allocated Order Discount}_i =
\text{Order Discount} \times
\frac{\text{Gross Line Amount}_i}{\text{Order Gross Amount}}
\]

Ví dụ:

| Dòng hàng | Giá trị trước discount | Tỷ trọng | Discount phân bổ |
|---|---:|---:|---:|
| Sản phẩm A | 600.000 VND | 60% | 60.000 VND |
| Sản phẩm B | 400.000 VND | 40% | 40.000 VND |
| Tổng | 1.000.000 VND | 100% | 100.000 VND |

Quy tắc triển khai:

1. Chỉ phân bổ discount đủ điều kiện theo chính sách.
2. Chọn mẫu số là tổng giá trị đủ điều kiện của các dòng trong đơn.
3. Làm tròn theo precision tiền tệ.
4. Phân bổ phần chênh lệch làm tròn vào một dòng theo quy tắc xác định để tổng phân bổ khớp đúng discount cấp đơn.
5. Lưu discount gốc và số tiền phân bổ để có thể đối soát.

Nếu tổng giá trị đủ điều kiện bằng 0 hoặc không có dòng đủ điều kiện, không chia cho 0; ghi khoản discount vào exception/unallocated bucket để Finance hoặc promotion owner xử lý. Nếu chương trình chỉ áp dụng cho một số SKU, phân bổ trong tập dòng đủ điều kiện. Nếu chiết khấu được tài trợ bởi đối tác, lưu riêng funding party để phân tích chi phí khuyến mãi đúng trách nhiệm.

## 8. Xử lý hoàn trả và hủy đơn

Hoàn trả cần được mô hình hóa như một sự kiện có liên kết về giao dịch gốc:

- Order ID và Order Line ID gốc.
- Ngày yêu cầu, ngày chấp thuận và ngày ghi nhận hoàn tiền.
- Số lượng trả.
- Giá trị hoàn lại sau discount.
- Thuế được hoàn.
- Tình trạng hàng: nhập lại kho, hư hỏng hoặc không thể bán lại.
- Giá vốn được điều chỉnh.

Không xóa dòng bán ban đầu khi có hoàn trả. Ghi nhận sự kiện hoàn trả riêng để báo cáo được cả doanh số ban đầu, hoàn trả và doanh thu thuần.

Đơn cancelled trước khi ghi nhận doanh thu thường không nằm trong Gross Sales đã ghi nhận. Đơn partially returned cần giữ phần doanh thu còn lại và ghi phần hoàn trả tương ứng. Nếu doanh nghiệp có quy tắc ghi nhận khác, áp dụng chính sách Finance và lưu rõ.

Để tránh trừ hai lần:

- Nếu Returns đã là số tiền hoàn trả sau discount thì không trừ lại discount của phần hàng trả.
- Nếu nguồn trả về refund trước discount, phải tính phần discount được hoàn lại theo chính sách.
- Nếu hàng được nhập lại kho, điều chỉnh COGS theo giá vốn được khôi phục; không tự động cộng lại toàn bộ COGS khi hàng không thể bán lại.

### 8.1. Chọn kỳ báo cáo cho hoàn trả

Có hai cách phân tích hợp lệ nhưng không nên trộn trong cùng một chuỗi thời gian:

- **Theo kỳ bán gốc:** gắn khoản hoàn trả về order line gốc để xem lợi nhuận cuối cùng của cohort bán hàng sau khi các khoản trả hàng được biết. Kỳ lịch sử có thể thay đổi khi phát sinh hoàn trả muộn.
- **Theo kỳ hoàn trả:** ghi nhận khoản hoàn theo ReturnDateKey để xem dòng tiền/hoàn trả phát sinh trong kỳ hiện tại. Kết quả của kỳ bán ban đầu không tự thay đổi trong báo cáo này.

Hãy đặt tên rõ như “Net Sales theo kỳ bán” và “Returns theo ngày hoàn trả”. Nếu dashboard cần cả hai, hiển thị riêng và ghi rõ date basis trong tiêu đề/tooltip.

## 9. Tiền tệ, thuế và thời điểm ghi nhận

### 9.1. Tiền tệ

Nếu giao dịch có nhiều currency:

- Giữ amount và currency gốc.
- Chọn reporting currency.
- Lưu exchange rate, ngày áp dụng và nguồn tỷ giá.
- Quy đổi từng giao dịch theo chính sách được duyệt.
- Không cộng trực tiếp VND, USD và EUR trong cùng một measure.

### 9.2. Thuế

Nếu VAT/thuế bán hàng được thu hộ và phải nộp, thông thường cần tách khỏi doanh thu. Tuy nhiên, mô hình phải theo chính sách kế toán và loại hình giao dịch thực tế. Không lấy tổng tiền khách thanh toán làm doanh thu nếu tổng đó bao gồm thuế thu hộ.

### 9.3. Ngày ghi nhận

Một giao dịch có thể có Order Date, Shipment Date, Invoice Date, Payment Date và Accounting Recognition Date. Báo cáo quản trị doanh thu cần chỉ rõ đang dùng ngày nào.

Nên dùng một date key chính cho KPI doanh thu đã được Finance phê duyệt; các ngày khác có thể là role-playing dimensions cho phân tích vận hành. Không dùng ngày tạo đơn để thay thế ngày ghi nhận doanh thu nếu chính sách không cho phép.

## 10. Tính KPI bằng SQL

Giả sử warehouse đã chuẩn hóa FactSalesLine ở grain một order line đã ghi nhận; discount cấp đơn đã phân bổ; ReturnsReportingCurrency được phân bổ về dòng bán gốc theo quy ước kỳ bán; net COGS đã được xác định theo chính sách. Các amount dưới đây đều ở reporting currency và loại trừ thuế thu hộ. Nếu cần báo cáo hoàn trả theo kỳ hoàn, truy vấn FactReturnsLine theo ReturnDateKey riêng.

~~~sql
SELECT
    d.calendar_month,
    g.region_name,
    ch.channel_name,
    p.category_name,
    SUM(f.gross_sales_reporting_currency) AS gross_sales,
    SUM(f.line_discount_reporting_currency
        + f.allocated_order_discount_reporting_currency) AS discount_amount,
    SUM(f.returns_reporting_currency) AS returns_amount,
    SUM(f.gross_sales_reporting_currency
        - f.line_discount_reporting_currency
        - f.allocated_order_discount_reporting_currency
        - f.returns_reporting_currency) AS net_sales_revenue,
    SUM(f.net_cogs_reporting_currency) AS net_cogs,
    SUM(f.gross_sales_reporting_currency
        - f.line_discount_reporting_currency
        - f.allocated_order_discount_reporting_currency
        - f.returns_reporting_currency
        - f.net_cogs_reporting_currency) AS gross_profit
FROM fact_sales_line AS f
JOIN dim_date AS d
  ON d.date_key = f.recognition_date_key
JOIN dim_geography AS g
  ON g.geography_key = f.geography_key
JOIN dim_channel AS ch
  ON ch.channel_key = f.channel_key
JOIN dim_product AS p
  ON p.product_key = f.product_key
WHERE f.recognition_status = 'RECOGNIZED'
  AND d.calendar_date >= DATE '2026-01-01'
  AND d.calendar_date <  DATE '2027-01-01'
GROUP BY
    d.calendar_month,
    g.region_name,
    ch.channel_name,
    p.category_name;
~~~

SQL trên là ví dụ theo cú pháp gần ANSI; kiểu DATE literal và tên cột có thể cần điều chỉnh theo warehouse. Trước khi dùng, xác nhận dimension join là một-một theo surrogate key tại thời điểm giao dịch, nếu không có thể nhân số dòng. Không join FactDiscountApplication hoặc FactReturnsLine thô vào truy vấn này nếu các bảng đó có nhiều dòng cho mỗi order line.

## 11. Tạo measure trong semantic model

Ví dụ DAX nếu fact table đã có các cột amount được chuẩn hóa:

~~~dax
Gross Sales =
    SUM ( FactSalesLine[GrossSalesReportingCurrency] )

Discount Amount =
    SUM ( FactSalesLine[LineDiscountReportingCurrency] )
    + SUM ( FactSalesLine[AllocatedOrderDiscountReportingCurrency] )

Returns Amount =
    SUM ( FactSalesLine[ReturnsReportingCurrency] )

Net Sales Revenue =
    [Gross Sales] - [Discount Amount] - [Returns Amount]

Net COGS =
    SUM ( FactSalesLine[NetCOGSReportingCurrency] )

Gross Profit =
    [Net Sales Revenue] - [Net COGS]

Gross Margin % =
    DIVIDE ( [Gross Profit], [Net Sales Revenue] )

Discount Rate =
    DIVIDE ( [Discount Amount], [Gross Sales] )

Return Rate =
    DIVIDE ( [Returns Amount], [Gross Sales] )
~~~

Các measure tự động phản ứng với filter context của Date, Product, Geography, Channel, Customer và Promotion nếu relationship được thiết kế đúng.

Các measure Returns Amount và Net COGS ở ví dụ DAX phản ánh date basis của FactSalesLine (kỳ bán gốc). Muốn xem returns theo ngày hoàn trả, tạo measure riêng trên FactReturnsLine và dùng ReturnDateKey; không cộng measure đó với Returns Amount đã phân bổ về kỳ bán gốc.

Nguyên tắc:

- Dùng DIVIDE hoặc cách xử lý mẫu số bằng 0 tương đương.
- Không tính Gross Margin % bằng trung bình các margin phần trăm ở từng dòng.
- Tính lại tỷ lệ từ tổng Gross Profit và tổng Net Sales Revenue trong context hiện tại.
- Không cộng measure phần trăm qua các tháng hoặc khu vực.
- Dùng một reporting currency thống nhất trong cùng phép tổng hợp.

## 12. Phân tích doanh thu theo nhiều chiều

Các lát cắt phổ biến:

### 12.1. Theo thời gian

- Ngày, tuần, tháng, quý, năm.
- Actual vs target.
- Current period vs previous period.
- Year-over-year và month-over-month.
- Cumulative/YTD.

Khi so sánh kỳ, bảo đảm cùng số ngày hoạt động hoặc cùng fiscal period. Tháng hiện tại chưa kết thúc không nên so trực tiếp với toàn bộ tháng trước mà không chú thích.

### 12.2. Theo sản phẩm

- Gross Sales và Net Sales Revenue theo Category/SKU.
- Gross Profit và Gross Margin %.
- Discount Rate và Return Rate.
- Sản phẩm doanh thu cao nhưng biên thấp.
- Sản phẩm bán chéo hoặc bundle.

Doanh thu cao không đồng nghĩa lợi nhuận cao. Một SKU có thể đứng đầu doanh thu nhưng margin thấp do giá vốn hoặc mức chiết khấu.

### 12.3. Theo khu vực và kênh

- Region/Province/Store.
- Online/Retail/Marketplace/Distributor.
- Doanh thu, discount rate, returns và gross margin.
- Phí biến đổi theo kênh nếu muốn tính Contribution Profit.

Không so sánh lợi nhuận kênh nếu chi phí giao hàng, hoa hồng và phí nền tảng chưa được phân bổ nhất quán.

### 12.4. Theo khách hàng và nhân viên

- Customer segment, cohort, loyalty tier.
- New vs returning customers.
- Salesperson, team và manager.
- Revenue per customer/order.
- Discount per customer và margin theo segment.

Khi dùng Customer ID hoặc Salesperson ID, tuân thủ chính sách bảo vệ dữ liệu cá nhân và chỉ hiển thị chi tiết cho người có quyền.

## 13. Phân tích hiệu quả chiết khấu và khuyến mãi

Một chương trình có nhiều đơn hàng được áp dụng discount chưa chắc tạo ra lợi nhuận tăng thêm.

Các chỉ số cần xem cùng nhau:

- Discount Amount.
- Discount Rate.
- Số đơn hàng được áp dụng.
- Net Units Sold.
- Net Sales Revenue.
- Gross Profit và Gross Margin %.
- Return Rate.
- Chi phí campaign và funding party.
- Incremental revenue/profit nếu có thiết kế đo lường phù hợp.

### 13.1. So sánh chương trình

| Campaign | Gross Sales | Discount | Net Sales | Gross Profit | Discount Rate |
|---|---:|---:|---:|---:|---:|
| Campaign A | 500 triệu | 25 triệu | 475 triệu | 170 triệu | 5% |
| Campaign B | 420 triệu | 42 triệu | 378 triệu | 118 triệu | 10% |

Trong ví dụ này, Campaign B có tỷ lệ discount cao hơn nhưng doanh thu thuần và lợi nhuận gộp thấp hơn. Chưa thể kết luận Campaign B kém hiệu quả chỉ từ bảng này: cần xét quy mô, thời gian, nhóm khách hàng, mùa vụ, hàng hóa được quảng bá và kịch bản không chạy campaign.

### 13.2. Đo hiệu quả tăng thêm

Để ước tính incremental lift, cần một baseline hợp lý:

\[
\text{Incremental Revenue} =
\text{Observed Revenue} - \text{Estimated Baseline Revenue}
\]

\[
\text{Incremental Profit} =
\text{Observed Profit} - \text{Estimated Baseline Profit}
- \text{Campaign Cost}
\]

Campaign Cost trong công thức cần loại trừ khoản discount đã được trừ trong Net Sales/Observed Profit; nếu đưa lại cùng khoản discount vào Campaign Cost sẽ bị tính hai lần. Chỉ cộng thêm các chi phí campaign chưa phản ánh trong profit đang dùng, theo quy ước Finance.

Baseline có thể đến từ nhóm holdout/control, thử nghiệm A/B, matched stores hoặc mô hình so sánh đã được phê duyệt. So sánh trước/sau đơn giản dễ bị ảnh hưởng bởi mùa vụ, thay đổi giá, tồn kho và xu hướng thị trường; không nên gọi chênh lệch đó là tác động nhân quả của campaign.

### 13.3. Discount funding

Nếu doanh nghiệp và nhà cung cấp cùng tài trợ chương trình:

- Lưu tổng discount cho khách hàng.
- Lưu phần doanh nghiệp chịu.
- Lưu phần đối tác tài trợ/hoàn lại.
- Đối soát khoản reimbursement với chứng từ.

Nếu chỉ trừ toàn bộ discount khỏi lợi nhuận mà bỏ qua khoản tài trợ đối tác, báo cáo có thể đánh giá sai hiệu quả kinh tế của campaign.

## 14. Phân tích lợi nhuận theo nhiều chiều

Các câu hỏi nên có:

- Sản phẩm nào tạo gross profit lớn nhất?
- Nhóm sản phẩm nào có gross margin thấp dù doanh thu cao?
- Kênh nào tạo contribution profit tốt sau phí biến đổi?
- Khu vực nào tăng doanh thu nhưng discount rate tăng nhanh?
- Campaign nào tạo incremental profit sau chi phí?
- Khách hàng nào có doanh thu lớn nhưng cost-to-serve cao?

### 14.1. Waterfall lợi nhuận

Một biểu đồ waterfall có thể trình bày:

Gross Sales  
→ trừ Discount Amount  
→ trừ Returns  
→ Net Sales Revenue  
→ trừ Net COGS  
→ Gross Profit  
→ trừ Variable Selling Costs  
→ Contribution Profit.

Nếu chưa có chi phí biến đổi, dừng ở Gross Profit. Không đặt tên cột cuối là Net Profit nếu chưa tính đầy đủ chi phí hoạt động, tài chính và thuế.

### 14.2. Margin và profit không giống nhau

- Profit là giá trị tiền tuyệt đối.
- Margin là tỷ lệ profit trên revenue.
- Một sản phẩm có profit lớn có thể có margin thấp do doanh thu lớn.
- Một sản phẩm có margin cao có thể tạo ít profit do sản lượng nhỏ.

Nên hiển thị cả Gross Profit và Gross Margin % để người dùng không chỉ nhìn một chiều.

## 15. Thiết kế dashboard nhiều trang

Một dashboard có thể chia thành các trang theo quyết định:

### 15.1. Trang Executive Overview

KPI cards:

- Gross Sales.
- Discount Amount và Discount Rate.
- Returns.
- Net Sales Revenue.
- Net COGS.
- Gross Profit và Gross Margin %.

Biểu đồ:

- Xu hướng doanh thu thuần và lợi nhuận gộp theo tháng.
- Actual vs Target.
- Waterfall từ Gross Sales đến Gross Profit.
- Top/bottom region hoặc channel.

### 15.2. Trang Sales Performance

- Trend theo ngày/tuần/tháng.
- Drill-down Product Category → SKU.
- Region → Province → Store.
- Channel và Salesperson.
- Bảng giao dịch chi tiết có quyền truy cập phù hợp.

### 15.3. Trang Discount & Promotion

- Discount Rate theo campaign, channel và product.
- Số đơn/đơn vị được áp dụng promotion.
- Net Sales và Gross Profit sau discount.
- Funding party và campaign cost.
- Incremental lift nếu có control/baseline đáng tin cậy.

### 15.4. Trang Profitability

- Gross Profit và Gross Margin % theo sản phẩm/khu vực/kênh.
- Waterfall doanh thu thuần trừ giá vốn.
- Scatter plot: Net Sales Revenue so với Gross Margin %.
- Danh sách sản phẩm doanh thu cao nhưng margin thấp.
- Contribution Profit nếu có đủ chi phí biến đổi.

### 15.5. Trang Reconciliation & Detail

- Row count, source watermark và loaded watermark.
- Tổng số theo ngày/kênh/đơn vị.
- Danh sách đơn hàng hoặc order line theo quyền.
- Giá trị chênh lệch và trạng thái đối soát.
- Link tới nguồn hoặc chứng từ được phép truy cập.

Không nên đưa toàn bộ chi tiết giao dịch lên trang tổng quan. Giữ overview gọn và cho phép drill-through đến chi tiết khi người dùng có quyền.

## 16. Chọn biểu đồ phù hợp

| Câu hỏi | Biểu đồ phù hợp | Lưu ý |
|---|---|---|
| Doanh thu thay đổi theo thời gian? | Line chart | Dùng date axis liên tục và chú thích kỳ chưa hoàn tất |
| Khu vực nào có doanh thu cao? | Bar chart | Sắp xếp theo metric, hiển thị đơn vị |
| Discount làm giảm doanh thu ra sao? | Waterfall | Dùng dấu âm/dương nhất quán |
| Doanh thu và margin có quan hệ gì? | Scatter plot | Mỗi điểm là sản phẩm/kênh; có thể dùng bubble size |
| Campaign nào có discount rate cao? | Bar/dot plot | Không chỉ xếp hạng discount; thêm profit |
| Tỷ trọng doanh thu theo channel? | Stacked bar | Chỉ dùng khi tổng thể có ý nghĩa và số nhóm vừa phải |
| Chi tiết giao dịch nào tạo chênh lệch? | Table | Có filter, sort, subtotal và quyền dữ liệu |

Tránh dùng pie chart cho quá nhiều nhóm hoặc nhiều kỳ. Tránh dùng hai trục tung nếu dễ làm người xem hiểu sai quan hệ giữa doanh thu và margin.

## 17. Tương tác và trải nghiệm người dùng

Các tương tác hữu ích:

- Date range và fiscal period.
- Region, channel, product category và campaign.
- Drill-down từ tổng quan đến chi tiết.
- Drill-through từ KPI đến transaction.
- Tooltip có định nghĩa KPI và data-as-of.
- Bookmark/view lưu góc nhìn thường dùng.
- Export có kiểm soát theo quyền.

Khi người dùng chọn một sản phẩm, các KPI doanh thu, discount, returns và profit phải cùng phản ánh filter context. Tránh visual có filter interaction bị tắt ngoài ý muốn khiến các biểu đồ trên cùng trang thể hiện phạm vi khác nhau.

Nên hiển thị:

- Reporting currency.
- Ngày dữ liệu cập nhật gần nhất.
- Kỳ đang chọn.
- Định nghĩa ngắn của KPI.
- Cảnh báo khi kỳ dữ liệu chưa hoàn tất.

## 18. Ví dụ tính toán xuyên suốt

Giả sử trong tháng, một nhóm sản phẩm có dữ liệu đã được chuẩn hóa:

| Chỉ số | Giá trị |
|---|---:|
| Gross Sales | 1.200.000.000 VND |
| Line + Order Discounts | 60.000.000 VND |
| Returns | 20.000.000 VND |
| Net COGS sau điều chỉnh hàng trả | 700.000.000 VND |
| Variable Selling Costs | 80.000.000 VND |

Tính:

\[
\text{Net Sales Revenue}
= 1.200 - 60 - 20 = 1.120 \text{ triệu VND}
\]

\[
\text{Gross Profit}
= 1.120 - 700 = 420 \text{ triệu VND}
\]

\[
\text{Gross Margin}
= \frac{420}{1.120} = 37,5\%
\]

\[
\text{Discount Rate}
= \frac{60}{1.200} = 5\%
\]

\[
\text{Return Rate}
= \frac{20}{1.200} \approx 1,67\%
\]

\[
\text{Contribution Profit}
= 420 - 80 = 340 \text{ triệu VND}
\]

Trong ví dụ này, có thể báo cáo Gross Profit là 420 triệu và Contribution Profit là 340 triệu. Không gọi 340 triệu là Net Profit nếu chưa trừ các khoản chi phí hoạt động khác, chi phí tài chính và thuế theo chính sách.

### 18.1. Phân rã theo hai sản phẩm

| Chỉ số | Sản phẩm A | Sản phẩm B | Tổng |
|---|---:|---:|---:|
| Gross Sales | 700 triệu | 500 triệu | 1.200 triệu |
| Discount | 20 triệu | 40 triệu | 60 triệu |
| Returns | 10 triệu | 10 triệu | 20 triệu |
| Net Sales | 670 triệu | 450 triệu | 1.120 triệu |
| Net COGS | 430 triệu | 270 triệu | 700 triệu |
| Gross Profit | 240 triệu | 180 triệu | 420 triệu |
| Gross Margin | 35,82% | 40,00% | 37,50% |

Gross Margin tổng được tính là 420/1.120 = 37,5%, không phải trung bình đơn giản của 35,82% và 40,00%. Trọng số doanh thu của mỗi sản phẩm khác nhau.

## 19. Đối soát và kiểm tra chất lượng số liệu

Trước khi công bố báo cáo:

### 19.1. Kiểm tra cấu trúc

- Mỗi fact có grain được mô tả rõ.
- Khóa giao dịch không bị trùng ngoài quy tắc.
- Dimension key tìm được dimension row tương ứng.
- SCD join trả đúng phiên bản dimension tại thời điểm giao dịch.
- Không có join nhiều-nhiều làm nhân dòng ngoài ý muốn.

### 19.2. Kiểm tra số liệu

- Tổng Gross Sales đối chiếu với hệ thống bán hàng.
- Discount Amount đối chiếu với discount ledger/coupon application.
- Returns đối chiếu với refund/credit note.
- Net Sales Revenue đối chiếu với Finance theo cùng kỳ và chính sách.
- Net COGS đối chiếu với inventory/costing system.
- Gross Profit bằng Net Sales Revenue trừ Net COGS.
- Tổng theo sản phẩm, khu vực và kênh khớp tổng toàn công ty khi các dimension phân loại đầy đủ và loại trừ giống nhau.

### 19.3. Kiểm tra tỷ lệ và số âm

- Discount Rate nằm trong phạm vi hợp lý theo chính sách; điều tra nếu âm hoặc vượt bất thường.
- Return Rate có thể vượt 100% trong kỳ do hoàn trả hàng bán từ kỳ trước; cần diễn giải đúng thay vì tự động chặn.
- Net Sales Revenue có thể âm khi credit note/returns của kỳ lớn hơn doanh số ghi nhận kỳ đó.
- Gross Margin có thể âm khi giá vốn cao hơn doanh thu thuần.
- Mẫu số bằng 0 phải trả blank/NA hoặc cách hiển thị được quy định, không tạo lỗi chia cho 0.

Không ép mọi tỷ lệ vào khoảng 0–100% nếu nghiệp vụ cho phép trường hợp ngoài khoảng. Tạo rule cảnh báo theo ngữ cảnh và lưu lý do.

## 20. Hiệu năng và quản trị mô hình

Để báo cáo đa chiều phản hồi tốt:

- Dùng star schema và dimension có khóa rõ ràng.
- Tránh relationship hai chiều tràn lan.
- Giảm cột không cần thiết trong fact.
- Chuẩn hóa currency và business rules ở warehouse khi có thể.
- Tổng hợp dữ liệu theo tháng/khu vực nếu mức chi tiết giao dịch quá lớn.
- Dùng incremental refresh/partition khi phù hợp.
- Đẩy phép biến đổi nặng về warehouse/ETL thay vì lặp ở nhiều visual.
- Tạo measure dùng chung trong semantic layer.
- Theo dõi query latency, refresh và model size.

Trong Power BI, Tableau hoặc Looker, cách triển khai cụ thể khác nhau nhưng nguyên tắc vẫn là dùng một semantic definition được quản trị và tránh mỗi dashboard tự viết lại công thức doanh thu.

## 21. Bảo mật và quyền xem báo cáo

Doanh thu, giá vốn, chiết khấu và lợi nhuận có thể là thông tin nhạy cảm.

- Phân quyền theo workspace/project/folder và nội dung.
- Dùng RLS/access filter khi người dùng chỉ được xem một Region, Store hoặc Business Unit.
- Tách quyền xem với quyền build/edit/export.
- Kiểm tra quyền truy cập underlying data và file export.
- Không hiển thị Customer PII hoặc chi tiết giao dịch cho người không có quyền.
- Kiểm tra RLS bằng tài khoản thử nghiệm đại diện cho từng nhóm.
- Ghi rõ owner phê duyệt và ngày rà soát quyền.

Một dashboard tổng hợp có thể được chia sẻ rộng hơn trang chi tiết giao dịch. Hãy thiết kế audience và mức chi tiết phù hợp với mục đích sử dụng.

## 22. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng Order Total làm doanh thu thuần | Có thể gồm thuế, phí hoặc đơn chưa ghi nhận | Chuẩn hóa revenue recognition và tax treatment |
| Bỏ qua order-level discount | Doanh thu theo SKU bị cao | Phân bổ discount theo quy tắc đã duyệt |
| Join promotion trực tiếp gây fanout | Doanh thu bị nhân đôi | Dùng bridge/fact riêng hoặc phân bổ |
| Xóa đơn khi hoàn trả | Mất lịch sử bán và hoàn | Ghi returns như sự kiện riêng |
| Trừ discount hai lần khi hoàn | Net Sales bị thấp sai | Xác định refund đã net discount hay chưa |
| Dùng COGS trước điều chỉnh hàng trả | Gross Profit sai | Đối soát inventory disposition và cost adjustment |
| Trung bình các margin | Tổng margin sai | Tính tổng profit / tổng net revenue |
| Gọi gross profit là net profit | Người dùng hiểu sai hiệu quả | Ghi rõ lớp chi phí đã trừ |
| So sánh campaign không có baseline | Kết luận sai về hiệu quả khuyến mãi | Dùng control hoặc baseline phù hợp |
| Cộng nhiều currency | Tổng doanh thu vô nghĩa | Chuẩn hóa reporting currency và tỷ giá |
| Dùng ngày tạo đơn thay ngày ghi nhận | Lệch kỳ doanh thu | Chốt recognition date với Finance |

## 23. Quy trình triển khai báo cáo

1. Phỏng vấn người dùng và chốt quyết định cần hỗ trợ.
2. Finance/business owner duyệt định nghĩa Gross Sales, Discount, Returns, Net Sales, COGS và Profit.
3. Chốt reporting currency, tax treatment và recognition date.
4. Chốt grain của fact và danh sách dimensions.
5. Thiết kế star schema và quy tắc phân bổ discount.
6. Xây transformation, test và đối soát với nguồn.
7. Tạo semantic model và measure dùng chung.
8. Thiết kế trang Executive, Sales, Discount, Profitability và Reconciliation.
9. Kiểm tra filter context, drill-through và RLS.
10. Chạy UAT với Finance, Sales và Promotion owner.
11. Công bố data-as-of, metric glossary và hướng dẫn sử dụng.
12. Theo dõi freshness, hiệu năng, phản hồi và cập nhật định nghĩa khi được phê duyệt.

## 24. Checklist nghiệm thu

### KPI và quy tắc nghiệp vụ

- [ ] Gross Sales có định nghĩa và thời điểm ghi nhận rõ?
- [ ] Discount gồm đúng các loại và đã phân bổ discount cấp đơn?
- [ ] Returns không bị trừ hai lần?
- [ ] Net Sales Revenue được tính theo cùng chính sách Finance?
- [ ] Net COGS xử lý hàng trả và hàng hư hỏng đúng?
- [ ] Gross Profit, Contribution Profit và Net Profit được phân biệt?
- [ ] Thuế, phí vận chuyển, currency và exchange rate có quy tắc?

### Mô hình và dữ liệu

- [ ] Grain của từng fact table đã được mô tả?
- [ ] Dimension key và SCD join đúng thời điểm?
- [ ] Không có fanout khi join fact/bridge?
- [ ] Tổng theo chiều khớp tổng toàn công ty theo cùng phạm vi?
- [ ] Có test duplicate, missing key, negative và null?

### Dashboard và người dùng

- [ ] Có trang overview, sales, discount, profitability và reconciliation?
- [ ] Có actual vs target và xu hướng theo thời gian?
- [ ] Có filter/drill-down theo sản phẩm, khu vực, kênh và campaign?
- [ ] Margin được tính lại từ tổng profit/tổng revenue?
- [ ] Có data-as-of, currency và định nghĩa KPI?
- [ ] RLS/access filter và export permissions đã được kiểm tra?
- [ ] Finance và business owner đã xác nhận UAT?

**Ghi nhớ:** Báo cáo doanh thu, chiết khấu và lợi nhuận chỉ đáng tin khi định nghĩa KPI, grain dữ liệu, cách phân bổ discount, xử lý hoàn trả và giá vốn thống nhất. Thiết kế đa chiều phải giữ được tổng số đúng khi người dùng chuyển từ thời gian sang sản phẩm, khách hàng, khu vực, kênh hoặc campaign. Dashboard khi đó mới giúp nhà quản lý nhìn thấy không chỉ bán được bao nhiêu, mà còn giữ lại được bao nhiêu giá trị.
