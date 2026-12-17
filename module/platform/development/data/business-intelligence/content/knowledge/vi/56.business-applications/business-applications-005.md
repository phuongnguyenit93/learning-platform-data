# Xây dựng báo cáo tài chính quản trị và thực tế so với ngân sách

## 1. Mục đích của báo cáo tài chính quản trị

Báo cáo tài chính quản trị giúp lãnh đạo và quản lý hiểu kết quả hoạt động, kiểm soát chi phí và quyết định phân bổ nguồn lực. Báo cáo thường trình bày doanh thu, giá vốn, lợi nhuận, chi phí theo phòng ban, đơn vị kinh doanh và kỳ kế toán; đồng thời so sánh kết quả thực tế với ngân sách hoặc dự báo.

Báo cáo quản trị có liên quan đến báo cáo tài chính kế toán nhưng phục vụ câu hỏi điều hành cụ thể. Một báo cáo có thể phân tích sâu theo kênh bán, sản phẩm, vùng hoặc trung tâm chi phí, trong khi báo cáo tài chính theo quy định phải tuân thủ cấu trúc, chuẩn mực và phạm vi công bố tương ứng.

Trong **BUSINESS_INTELLIGENCE**, doanh nghiệp xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài học thuộc chương **Ứng dụng nghiệp vụ**, tập trung xây dựng báo cáo tài chính quản trị và phân tích thực tế so với ngân sách.

Sau bài học, người học có thể:

1. Xác định mục đích, đối tượng và nhịp phát hành báo cáo tài chính quản trị.
2. Thiết kế cấu trúc báo cáo lãi lỗ quản trị (management P&L).
3. Phân biệt actual, approved budget, forecast và latest estimate.
4. Chuẩn hóa tài khoản, trung tâm chi phí, kỳ kế toán và đơn vị tiền tệ.
5. Mô hình hóa dữ liệu actual và budget ở grain phù hợp.
6. Tính variance, variance percentage, margin và favorable/unfavorable.
7. Phân tích chênh lệch theo doanh thu, giá vốn, chi phí và đơn vị kinh doanh.
8. Đối soát, kiểm soát phiên bản và công bố báo cáo có trách nhiệm.

## 2. Xác định người đọc và quyết định cần hỗ trợ

Trước khi thiết kế bảng, hãy xác định ai sẽ dùng báo cáo và họ cần quyết định điều gì. Nếu báo cáo chỉ tập trung liệt kê số liệu mà không chỉ ra câu hỏi điều hành, người đọc khó biết cần hành động ra sao.

| Người đọc | Câu hỏi thường gặp | Mức chi tiết phù hợp |
| --- | --- | --- |
| Ban điều hành | Doanh thu, lợi nhuận và ngân sách có đạt không? | Tổng quan, xu hướng, rủi ro và dự báo |
| CFO / Finance Director | Chênh lệch đến từ đâu? Số liệu đã đối soát chưa? | P&L, variance bridge, kỳ kế toán và ghi chú |
| Trưởng đơn vị kinh doanh | Đơn vị nào vượt/thiếu kế hoạch? | Theo vùng, kênh, sản phẩm và khách hàng theo quyền |
| Trưởng phòng ban | Chi phí nào vượt ngân sách? | Theo cost center, account group và owner |
| Finance Business Partner | Cần giải thích và cập nhật forecast thế nào? | Driver, giả định, xu hướng và kịch bản |
| Kế toán quản trị | Actual đã khóa sổ và mapping đúng chưa? | Tài khoản, bút toán, đối soát và lịch sử điều chỉnh |

### 2.1. Viết câu hỏi quản trị

Ví dụ câu hỏi tốt:

- Doanh thu thuần tháng này thấp hơn hay cao hơn ngân sách?
- Giá vốn tăng nhanh hơn doanh thu ở kênh nào?
- Chi phí marketing vượt ngân sách do chiến dịch, thời điểm ghi nhận hay phân bổ?
- Lợi nhuận hoạt động dự kiến cuối năm có còn đạt kế hoạch?
- Trung tâm chi phí nào cần giải trình hoặc cập nhật kế hoạch?

Mỗi câu hỏi nên gắn với một chỉ số, một phạm vi, một kỳ và người chịu trách nhiệm hành động.

## 3. Phân biệt báo cáo quản trị, báo cáo tài chính và forecast

| Loại thông tin | Mục đích | Ví dụ |
| --- | --- | --- |
| Financial statements | Báo cáo tài chính theo chuẩn mực/chính sách và kỳ báo cáo được quy định | Báo cáo kết quả kinh doanh, bảng cân đối kế toán, lưu chuyển tiền tệ |
| Management report | Hỗ trợ điều hành và phân tích nội bộ | P&L theo vùng, kênh, sản phẩm, cost center |
| Approved budget | Kế hoạch đã được phê duyệt cho kỳ | Ngân sách doanh thu và chi phí năm |
| Forecast | Ước tính kết quả dựa trên thông tin cập nhật | Dự báo doanh thu và chi phí cuối quý |
| Latest estimate | Bản dự báo cập nhật gần nhất theo quy ước tổ chức | LE tháng 09 sau khi cập nhật pipeline bán hàng |

Không thay thế ngân sách đã phê duyệt bằng forecast mới. Báo cáo actual vs budget cần giữ nguyên phiên bản ngân sách dùng làm chuẩn so sánh; forecast được trình bày thành một cột hoặc kịch bản riêng.

Actual thường được ghi nhận theo cơ sở kế toán dồn tích, tùy chính sách và hệ thống nguồn. Không lấy số tiền đã thu làm doanh thu nếu định nghĩa doanh thu của báo cáo dựa trên thời điểm ghi nhận kế toán. Doanh thu, lợi nhuận và dòng tiền là các góc nhìn khác nhau.

## 4. Thiết kế cấu trúc báo cáo lãi lỗ quản trị

### 4.1. Cấu trúc P&L điển hình

Một P&L quản trị có thể được tổ chức như sau:

1. Doanh thu thuần.
2. Giá vốn hàng bán (COGS).
3. Lợi nhuận gộp.
4. Chi phí bán hàng và marketing.
5. Chi phí quản lý doanh nghiệp.
6. Các chi phí hoạt động khác.
7. Lợi nhuận hoạt động theo định nghĩa quản trị.
8. Chi phí tài chính, thu nhập khác và thuế nếu nằm trong phạm vi báo cáo.
9. Lợi nhuận sau thuế nếu nguồn và chính sách phân bổ cho phép.

Lợi nhuận gộp = Doanh thu thuần − Giá vốn hàng bán.

Lợi nhuận hoạt động trong ví dụ đơn giản = Lợi nhuận gộp − Tổng chi phí hoạt động.

Tên và phạm vi từng dòng phải theo chart of accounts, chính sách kế toán và quy ước quản trị của doanh nghiệp. Không mặc định “lợi nhuận hoạt động” trong báo cáo nội bộ hoàn toàn tương đương một chỉ tiêu được định nghĩa trong chuẩn mực kế toán.

### 4.2. Các KPI thường gặp

| KPI | Công thức minh họa | Ý nghĩa |
| --- | --- | --- |
| Net Revenue | Gross Revenue − Returns − Discounts theo chính sách | Doanh thu thuần |
| Gross Profit | Net Revenue − COGS | Lợi nhuận gộp |
| Gross Margin | Gross Profit / Net Revenue × 100% | Tỷ suất lợi nhuận gộp |
| Operating Expenses | Tổng chi phí hoạt động trong phạm vi đã định nghĩa | Chi phí vận hành |
| Operating Profit | Gross Profit − Operating Expenses (trong mô hình đơn giản) | Lợi nhuận hoạt động |
| Operating Margin | Operating Profit / Net Revenue × 100% | Tỷ suất lợi nhuận hoạt động |
| Budget Utilization | Actual Expense / Budget Expense × 100% | Mức sử dụng ngân sách chi phí |

Nếu báo cáo có EBITDA, EBIT, contribution margin hoặc adjusted profit, phải ghi rõ công thức và khoản điều chỉnh. Không dùng các thuật ngữ này như thể chúng có cùng định nghĩa ở mọi doanh nghiệp.

### 4.3. Chuẩn hóa dấu và cách trình bày

Sổ cái có thể lưu doanh thu và chi phí với dấu Nợ/Có theo quy ước kế toán. Lớp báo cáo nên chuẩn hóa để người đọc hiểu thống nhất, ví dụ hiển thị doanh thu và chi phí dưới dạng số dương, rồi tính lợi nhuận bằng phép trừ. Cần ghi rõ phép chuyển đổi dấu từ nguồn và không thay đổi số gốc trong sổ cái.

## 5. Chuẩn hóa ngân sách và phiên bản kế hoạch

### 5.1. Ngân sách cần có phạm vi và owner

Ngân sách cần xác định:

- Năm tài chính và kỳ tháng/quý.
- Legal entity, business unit hoặc vùng.
- Tài khoản hoặc nhóm tài khoản.
- Cost center / department.
- Sản phẩm, kênh hoặc dự án nếu được lập kế hoạch ở mức đó.
- Currency và quy tắc quy đổi.
- Scenario và version.
- Người lập, người duyệt và ngày phê duyệt.

Một con số budget không có version hoặc trạng thái phê duyệt sẽ khó dùng làm baseline đáng tin cậy.

### 5.2. Phân biệt budget, reforecast và actual

- **Budget:** kế hoạch gốc đã được phê duyệt, thường dùng làm baseline.
- **Reforecast:** bản dự báo cập nhật trong năm theo dữ liệu và giả định mới.
- **Latest estimate:** ước tính mới nhất theo định nghĩa nội bộ.
- **Actual:** số đã ghi nhận từ hệ thống kế toán hoặc nguồn được phê duyệt.

Khi trình bày, hãy ghi rõ cột nào là Approved Budget, cột nào là Forecast và version nào đang được dùng. Không ghi nhãn “Budget” cho một bản dự báo đã điều chỉnh nếu chưa được phê duyệt thành ngân sách mới.

### 5.3. Ngân sách phân bổ theo kỳ

Nếu ngân sách năm được phân bổ đều theo tháng nhưng hoạt động có mùa vụ, so sánh actual với monthly budget có thể tạo tín hiệu sai. Dùng ngân sách theo mùa vụ hoặc phasing đã được phê duyệt. Ghi rõ ngân sách tháng được lập theo kế hoạch nào và cách xử lý thay đổi giữa năm.

## 6. Nguồn dữ liệu và quy trình khóa sổ

### 6.1. Nguồn dữ liệu thường gặp

| Nguồn | Dữ liệu | Kiểm tra cần thiết |
| --- | --- | --- |
| General Ledger / ERP | Bút toán actual, account, entity, period | Tổng Nợ/Có, kỳ khóa sổ, trạng thái bút toán |
| Accounts Receivable | Hóa đơn, ghi nhận doanh thu, công nợ | Mapping doanh thu và thời điểm ghi nhận |
| Accounts Payable | Hóa đơn nhà cung cấp, chi phí phải trả | Cost center, account và accrual |
| Payroll | Lương, thưởng và phúc lợi | Quyền riêng tư, phân bổ phòng ban và kỳ |
| Sales / CRM | Đơn hàng, pipeline và doanh thu vận hành | Phân biệt dữ liệu vận hành với actual kế toán |
| Inventory / Procurement | Tồn kho, giá vốn và mua hàng | Định giá, thời điểm xuất kho và accrual |
| Budget planning | Ngân sách và giả định | Version, approval và grain |
| FX rates | Tỷ giá kế toán/quản trị | Loại tỷ giá, ngày hiệu lực và currency |

### 6.2. Actual chưa khóa sổ và actual đã khóa sổ

Trong tháng, số liệu có thể còn thay đổi do accrual, invoice đến muộn, điều chỉnh và bút toán khóa sổ. Báo cáo cần gắn trạng thái:

- Preliminary: số tạm tính.
- In close: đang trong quy trình khóa sổ.
- Closed / Final: đã khóa theo quy trình được công bố.
- Restated: kỳ trước đã được điều chỉnh lại.

Không trộn số preliminary của tháng hiện tại với số final của tháng trước mà không chú thích.

### 6.3. Lịch đóng sổ và thời điểm phát hành

Một lịch báo cáo nên nêu ngày cut-off, thời điểm nhận dữ liệu cuối, thời gian đối soát, người phê duyệt và ngày phát hành. Nếu actual tháng được khóa vào ngày làm việc thứ năm, hãy hiển thị rõ thời điểm báo cáo phản ánh và không gọi dữ liệu ngày thứ hai là final.

## 7. Mô hình dữ liệu cho actual và budget

### 7.1. Grain của dữ liệu actual

Actual từ sổ cái có thể ở grain một dòng bút toán:

- Journal line ID.
- Accounting period.
- Legal entity.
- Account.
- Cost center.
- Project / product / region nếu có.
- Transaction currency và functional currency.
- Debit, credit hoặc signed amount.
- Source system và posting status.

Không phải mọi bút toán đều có đầy đủ product hoặc customer. Không tự phân bổ các chiều còn thiếu nếu chưa có quy tắc được duyệt.

### 7.2. Grain của dữ liệu budget

Budget thường ở grain tổng hợp hơn, ví dụ:

**Tháng × Entity × Account × Cost Center × Scenario × Version × Currency**.

Budget có thể không có journal line, invoice hay customer. Không join fact actual với fact budget ở grain chi tiết bằng cách ghép các dòng không tương ứng; điều đó có thể nhân đôi số tiền. Nên dùng dimension dùng chung và tổng hợp mỗi fact về grain so sánh trước khi đặt cạnh nhau.

### 7.3. Mô hình sao minh họa

```mermaid
flowchart TD
    A[Fact Actual GL] --> D[Dim Account]
    A --> E[Dim Period]
    A --> F[Dim Entity]
    A --> G[Dim Cost Center]
    B[Fact Budget] --> D
    B --> E
    B --> F
    B --> G
    B --> H[Dim Scenario and Version]
    A --> I[Management P&L]
    B --> I
    I --> J[Actual vs Budget Dashboard]
```

Các dimension dùng chung giúp actual và budget được so sánh trên cùng hệ phân cấp tài khoản, kỳ, entity và cost center. Cần kiểm soát dimension key, mapping và phiên bản phân cấp.

### 7.4. Account mapping và hierarchy

Một chart of accounts có thể khác nhau giữa entity hoặc hệ thống. Cần mapping về hệ phân cấp quản trị chuẩn:

- Revenue.
- Cost of Goods Sold.
- Selling and Marketing.
- General and Administrative.
- Other Operating Expenses.
- Finance / Other Income and Expense.

Mapping phải có effective date, owner và lịch sử thay đổi. Nếu một tài khoản đổi nhóm giữa năm, báo cáo cần quyết định có restate lịch sử để so sánh hay trình bày theo mapping tại thời điểm phát sinh.

Với báo cáo hợp nhất nhiều entity, cần thống nhất fiscal calendar, functional currency, loại tỷ giá và ngày tỷ giá, đồng thời xử lý giao dịch nội bộ (intercompany elimination) theo chính sách hợp nhất. Không cộng thẳng số liệu các entity trước khi loại trừ giao dịch nội bộ nếu mục tiêu là kết quả hợp nhất.

### 7.5. Phân bổ chi phí

Chi phí dùng chung có thể cần phân bổ theo headcount, diện tích, doanh thu, giờ sử dụng hoặc driver khác. Quy tắc phân bổ cần:

- Có owner và mục đích nghiệp vụ.
- Nêu driver, công thức và tần suất.
- Tổng phân bổ phải reconcile với số chi phí nguồn.
- Tránh phân bổ cùng khoản chi phí hai lần.
- Có khả năng xem trước và sau phân bổ khi cần.

Không phân bổ tùy tiện chỉ để báo cáo theo phòng ban có vẻ đầy đủ.

## 8. Tính variance giữa actual và budget

### 8.1. Variance tuyệt đối

Variance = Actual − Budget.

Variance dương nghĩa actual cao hơn budget. Tuy nhiên, điều đó không tự động tốt hay xấu:

- Với doanh thu và lợi nhuận: cao hơn thường thuận lợi.
- Với chi phí: cao hơn thường bất lợi.
- Với margin: cần xem chênh lệch theo điểm phần trăm.

### 8.2. Variance percentage

Variance % = (Actual − Budget) / |Budget| × 100%.

Nếu Budget bằng 0, không chia cho 0. Hãy hiển thị “N/A”, “New” hoặc một nhãn phù hợp và giải thích khoản actual phát sinh ngoài ngân sách.

Với chỉ tiêu có budget âm hoặc sign convention phức tạp, Finance phải thống nhất cách tính và cách hiển thị; không áp dụng công thức tỷ lệ máy móc.

### 8.3. Favorable và unfavorable

Có thể chuẩn hóa một chỉ báo favorable variance:

- Doanh thu/lợi nhuận: Actual − Budget.
- Chi phí: Budget − Actual.

Giá trị dương theo công thức này là favorable; âm là unfavorable. Tuy vậy, báo cáo vẫn nên giữ raw variance (Actual − Budget) để có thể truy vết và giải thích.

Không phải mọi chi phí thấp hơn ngân sách đều tốt. Chi phí thấp có thể do tuyển dụng chậm, bảo trì bị hoãn hoặc hoạt động bán hàng không được thực hiện. Cần xem kết quả kinh doanh và nguyên nhân trước khi đánh giá.

### 8.4. So sánh margin

Gross Margin = Gross Profit / Net Revenue × 100%.

Margin variance nên hiển thị theo **percentage points (pp)**:

Margin variance = Actual Margin − Budget Margin.

Ví dụ 37,5% so với 40,0% là giảm **2,5 điểm phần trăm**, không phải giảm 2,5%.

## 9. Ví dụ P&L thực tế so với ngân sách

Giả sử báo cáo tháng có đơn vị tiền là triệu đồng. Actual và budget đã được tổng hợp theo cùng kỳ, cùng entity, cùng account mapping và cùng quy tắc ghi nhận.

| Chỉ tiêu | Actual | Budget | Variance (A−B) | Variance % | Đánh giá |
| --- | ---: | ---: | ---: | ---: | --- |
| Net Revenue | 1.200 | 1.100 | +100 | +9,1% | Favorable |
| COGS | 750 | 660 | +90 | +13,6% | Unfavorable |
| Gross Profit | 450 | 440 | +10 | +2,3% | Favorable |
| Gross Margin | 37,5% | 40,0% | −2,5 pp | — | Unfavorable |
| Sales & Marketing | 115 | 100 | +15 | +15,0% | Unfavorable |
| General & Administrative | 125 | 120 | +5 | +4,2% | Unfavorable |
| Total Operating Expenses | 240 | 220 | +20 | +9,1% | Unfavorable |
| Operating Profit | 210 | 220 | −10 | −4,5% | Unfavorable |
| Operating Margin | 17,5% | 20,0% | −2,5 pp | — | Unfavorable |

Đơn vị: triệu đồng, trừ các dòng tỷ lệ.

### 9.1. Kiểm tra phép tính

- Gross Profit actual = 1.200 − 750 = **450**.
- Gross Profit budget = 1.100 − 660 = **440**.
- Total OPEX actual = 115 + 125 = **240**.
- Total OPEX budget = 100 + 120 = **220**.
- Operating Profit actual = 450 − 240 = **210**.
- Operating Profit budget = 440 − 220 = **220**.
- Actual Gross Margin = 450 / 1.200 = **37,5%**.
- Budget Gross Margin = 440 / 1.100 = **40,0%**.
- Actual Operating Margin = 210 / 1.200 = **17,5%**.
- Budget Operating Margin = 220 / 1.100 = **20,0%**.

### 9.2. Diễn giải quản trị

Doanh thu cao hơn ngân sách 100 triệu đồng, nhưng giá vốn cao hơn 90 triệu đồng. Vì vậy lợi nhuận gộp chỉ cao hơn 10 triệu đồng và gross margin thấp hơn 2,5 điểm phần trăm. Chi phí hoạt động vượt thêm 20 triệu đồng, khiến operating profit thấp hơn ngân sách 10 triệu đồng.

Kết luận phù hợp: doanh thu vượt kế hoạch nhưng chất lượng lợi nhuận và kiểm soát chi phí chưa đạt mục tiêu. Không nên chỉ báo cáo “doanh thu vượt 9,1%” rồi kết luận tháng kinh doanh tốt.

## 10. Phân tích nguyên nhân chênh lệch

### 10.1. Phân rã theo doanh thu

Có thể phân tích doanh thu theo:

- Volume: số lượng đơn hoặc sản phẩm.
- Price: giá bán thực tế so với kế hoạch.
- Mix: cơ cấu sản phẩm, khách hàng, vùng hoặc kênh.
- Timing: ghi nhận khác kỳ hoặc mùa vụ.
- Returns / discounts: hoàn tiền, giảm giá và điều chỉnh.

Không gán toàn bộ variance doanh thu cho volume nếu chưa kiểm tra price và mix.

### 10.2. Phân rã giá vốn và biên lợi nhuận

Giá vốn tăng có thể đến từ:

- Giá mua nguyên vật liệu hoặc hàng hóa.
- Cơ cấu sản phẩm thay đổi sang nhóm biên lợi nhuận thấp.
- Hao hụt, phế phẩm hoặc năng suất.
- Chi phí vận chuyển và logistics.
- Tồn kho, định giá hoặc thời điểm ghi nhận.
- Thay đổi tỷ giá hoặc chính sách phân bổ.

Gross margin giảm dù doanh thu tăng là tín hiệu cần phân tích sâu theo sản phẩm, kênh và vùng.

### 10.3. Phân tích chi phí hoạt động

Với chi phí vượt budget, hãy xem:

- Chi phí tăng do volume hoạt động hay đơn giá?
- Có khoản one-off hoặc phát sinh ngoài kế hoạch không?
- Chi phí được ghi nhận đúng kỳ và cost center chưa?
- Có khoản accrual hoặc invoice đến muộn không?
- Mức vượt có được phê duyệt không?
- Chi phí thấp hơn kế hoạch có làm giảm kết quả hoặc tạo rủi ro không?

### 10.4. Variance bridge

Với ví dụ ở phần trước:

- Operating Profit budget: 220 triệu.
- Gross Profit variance: +10 triệu.
- OPEX variance: +20 triệu chi phí bất lợi.
- Operating Profit actual: 220 + 10 − 20 = **210 triệu đồng**.

Bridge giúp giải thích cách đi từ budget đến actual. Mỗi thành phần cần gắn với driver và owner có thể xác minh.

## 11. Thiết kế dashboard tài chính quản trị

### 11.1. Trang tổng quan điều hành

Nên hiển thị:

- Net Revenue, Gross Profit, Gross Margin.
- Operating Expenses, Operating Profit và Operating Margin.
- Actual vs Budget, variance và trạng thái favorable/unfavorable.
- Xu hướng theo tháng và YTD.
- Forecast hoặc latest estimate ở cột riêng.
- Trạng thái actual: preliminary, in close hay final.
- Ghi chú các chênh lệch trọng yếu và hành động.

### 11.2. Trang phân tích chi tiết

Cho phép phân rã theo:

- Entity / business unit.
- Vùng, kênh hoặc sản phẩm.
- Account group và account.
- Department / cost center.
- Project hoặc chương trình nếu được lập kế hoạch.

Chỉ bật drill tới mức chi tiết mà người dùng có quyền xem. Dữ liệu lương, chi phí cá nhân hoặc thông tin nhà cung cấp có thể cần hạn chế audience.

### 11.3. Thiết kế biểu đồ

| Mục đích | Biểu đồ phù hợp |
| --- | --- |
| Actual vs Budget theo KPI | Cột nhóm hoặc bảng variance |
| Xu hướng theo tháng | Line chart |
| Giải thích bridge lợi nhuận | Waterfall |
| Cơ cấu chi phí | Stacked bar hoặc bảng phân cấp |
| So sánh cost center | Bar chart có variance |
| Theo dõi forecast theo kịch bản | Line chart hoặc bảng scenario |

Tránh dùng biểu đồ tròn cho quá nhiều nhóm. Luôn ghi đơn vị, kỳ, currency và định nghĩa KPI; dùng màu thuận lợi/bất lợi nhất quán nhưng không chỉ dựa vào màu để truyền đạt.

### 11.4. Ghi chú giải trình variance

Một variance trọng yếu nên có:

- Số tiền và tỷ lệ chênh lệch.
- Driver hoặc nguyên nhân đã xác minh.
- Phần chưa xác minh và giả định.
- Tác động đến forecast hoặc kỳ sau.
- Hành động, owner và ngày hoàn tất.

Không biến ghi chú thành lời giải thích chung chung như “do tình hình thị trường”. Cần mô tả bằng chứng hoặc bước xác minh tiếp theo.

## 12. Forecast và kịch bản quản trị

Budget là baseline được phê duyệt; forecast là ước tính cập nhật. Báo cáo có thể trình bày:

| Chỉ tiêu | Actual YTD | Budget còn lại | Forecast còn lại | Full-year forecast |
| --- | ---: | ---: | ---: | ---: |
| Net Revenue | 7.200 | 4.800 | 4.500 | 11.700 |
| Operating Profit | 1.050 | 900 | 760 | 1.810 |

Đơn vị: triệu đồng. Đây là số minh họa, giả định actual YTD đã khóa sổ và forecast còn lại dùng cùng định nghĩa P&L.

Full-year forecast = Actual YTD + Forecast phần còn lại.

Không cộng Actual YTD với Budget phần còn lại rồi gọi đó là forecast nếu chưa nêu đây là một giả định “actual plus budget”. Có thể so Full-year Forecast với Full-year Budget để thấy mức dự kiến đạt kế hoạch.

### 12.1. Kịch bản

Một số kịch bản thường dùng:

- Base case: giả định hiện tại được xem là khả dĩ nhất.
- Upside: doanh thu hoặc năng suất tốt hơn dự kiến.
- Downside: doanh thu giảm, giá vốn hoặc chi phí tăng.

Mỗi kịch bản cần giả định rõ về volume, price, mix, FX, headcount, chi phí và thời điểm. Không chỉ thay một tỷ lệ tổng mà không nêu driver.

## 13. Đối soát và kiểm soát chất lượng báo cáo

### 13.1. Kiểm tra tổng thể

- Tổng actual trong báo cáo khớp nguồn GL đã được phê duyệt.
- Budget khớp đúng version được duyệt.
- Tổng theo account group khớp tổng P&L.
- Actual và budget dùng cùng currency hoặc quy tắc quy đổi đã ghi.
- Không trùng journal line, budget version hoặc mapping.
- Kỳ và trạng thái khóa sổ rõ ràng.
- Các phép tính gross profit, margin và operating profit được kiểm tra độc lập.

### 13.2. Kiểm soát mapping

Mỗi tài khoản cần được map vào đúng dòng quản trị. Các tài khoản chưa map phải được liệt kê và xử lý; không âm thầm bỏ khỏi báo cáo. Mapping cần version và effective date để có thể tái lập kết quả lịch sử.

### 13.3. Kiểm soát điều chỉnh và restatement

Khi có bút toán điều chỉnh sau khóa sổ:

1. Xác định kỳ và tài khoản bị ảnh hưởng.
2. Kiểm tra phê duyệt và nguồn bút toán.
3. Cập nhật fact actual và các báo cáo phụ thuộc theo quy trình.
4. Chạy lại reconciliation và KPI regression.
5. Gắn nhãn restated hoặc phiên bản báo cáo mới.
6. Thông báo người nhận nếu kết quả đã công bố thay đổi trọng yếu.

### 13.4. Audit trail

Lưu phiên bản budget, thời điểm trích xuất actual, mapping version, FX rate, rule phân bổ, người duyệt, người phát hành và lịch sử chỉnh sửa. Người khác cần có thể tái lập số liệu đã công bố.

## 14. Quyền truy cập và phân phối báo cáo

Tài chính quản trị thường chứa thông tin nhạy cảm. Cần phân quyền theo vai trò và phạm vi:

- Ban điều hành xem tổng hợp toàn doanh nghiệp.
- Trưởng vùng xem dữ liệu vùng được giao.
- Trưởng phòng xem cost center thuộc trách nhiệm.
- Finance và accounting xem chi tiết theo quyền nghiệp vụ.
- Người dùng chỉ xem báo cáo đã duyệt, không tự ý tải hoặc chia sẻ dữ liệu nhạy cảm.

RLS hoặc access filter phải được kiểm tra bằng tài khoản đại diện. Quyền xem dashboard, quyền truy cập semantic model và quyền export có thể khác nhau.

Khi phân phối PDF, Excel hoặc email định kỳ:

- Xác nhận danh sách người nhận và quyền.
- Kiểm tra nội dung file, sheet ẩn và metadata.
- Ghi thời điểm dữ liệu và trạng thái final/preliminary.
- Dùng kênh được phê duyệt và quy tắc lưu trữ.
- Thu hồi quyền hoặc ngừng lịch gửi khi người nhận đổi vai trò.

## 15. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Actual không khớp GL | Thiếu journal, sai period hoặc mapping | Đối chiếu journal line, posting status và account |
| Budget bị nhân đôi | Join fact actual và budget ở grain khác nhau | Kiểm tra key, cardinality và mức tổng hợp |
| Chi phí vượt budget bất thường | Sai dấu Nợ/Có hoặc phân loại account | Kiểm tra sign normalization và mapping |
| Variance% quá lớn | Budget bằng 0 hoặc gần 0 | Dùng nhãn N/A/New và giải thích khoản phát sinh |
| Gross margin giảm dù doanh thu tăng | Giá vốn, mix hoặc giá bán thay đổi | Phân tích theo sản phẩm, kênh và volume/price/mix |
| YTD khác báo cáo tháng | Kỳ, cut-off hoặc restatement khác nhau | Kiểm tra calendar, close status và version |
| Forecast bị hiểu là budget | Nhãn scenario hoặc version không rõ | Hiển thị Approved Budget và Forecast riêng |
| Chi phí phòng ban không hợp lý | Phân bổ thiếu hoặc phân bổ trùng | Kiểm tra driver và reconciliation |
| Một số người thấy số khác | Filter, RLS hoặc currency khác | Kiểm tra role, scope và FX rule |
| Báo cáo gửi ra ngoài phạm vi | Danh sách nhận hoặc quyền export sai | Rà soát distribution list và access log |

## 16. Quy trình xây dựng và phát hành báo cáo actual vs budget

1. Xác định người đọc, quyết định và phạm vi báo cáo.
2. Chốt cấu trúc P&L và định nghĩa KPI.
3. Xác nhận chart of accounts, account mapping và cost center hierarchy.
4. Chốt budget version, currency, calendar và phasing.
5. Nạp actual, budget, FX và dữ liệu phân bổ.
6. Kiểm tra grain, khóa, mapping và trạng thái khóa sổ.
7. Đối soát actual với GL và budget với bản đã phê duyệt.
8. Tính variance, variance%, margin và favorable/unfavorable.
9. Phân tích driver và ghi chú các chênh lệch trọng yếu.
10. Xây dashboard, bảng chi tiết và ghi chú giải trình.
11. Kiểm tra RLS, export, hiệu năng và định dạng.
12. Finance owner/business owner xác nhận và phê duyệt phát hành.
13. Phân phối theo quyền, lưu audit trail và theo dõi yêu cầu điều chỉnh.
14. Cập nhật forecast, mapping và báo cáo khi có thay đổi được duyệt.

## 17. Bài thực hành: phân tích P&L tháng so với ngân sách

**Tình huống:** Finance Business Partner cần trình bày kết quả tháng cho ban điều hành. Tất cả số tiền dưới đây tính bằng triệu đồng; actual và budget đã được tổng hợp cùng kỳ và cùng currency.

| Chỉ tiêu | Actual | Approved Budget |
| --- | ---: | ---: |
| Net Revenue | 1.200 | 1.100 |
| COGS | 750 | 660 |
| Sales & Marketing | 115 | 100 |
| General & Administrative | 125 | 120 |

Doanh thu theo kênh:

| Kênh | Actual Revenue | Budget Revenue |
| --- | ---: | ---: |
| Online | 500 | 450 |
| Retail | 450 | 430 |
| Wholesale | 250 | 220 |

Quy ước: Gross Profit = Net Revenue − COGS; Total OPEX = Sales & Marketing + General & Administrative; Operating Profit = Gross Profit − Total OPEX. Variance = Actual − Budget. Với doanh thu/lợi nhuận, variance dương thường thuận lợi; với chi phí, variance dương thường bất lợi. Margin variance tính theo điểm phần trăm.

**Yêu cầu:**

1. Tính Gross Profit, Total OPEX và Operating Profit cho actual và budget.
2. Tính variance tuyệt đối và variance percentage cho từng dòng P&L.
3. Tính Gross Margin và Operating Margin; nêu chênh lệch theo pp.
4. Xác định dòng nào favorable và dòng nào unfavorable.
5. Phân rã mức vượt doanh thu theo ba kênh.
6. Giải thích vì sao doanh thu vượt budget nhưng Operating Profit vẫn thấp hơn budget.
7. Nêu ba dữ kiện cần thu thập để giải thích COGS vượt kế hoạch.
8. Đề xuất nội dung executive summary và hai hành động quản trị.
9. Liệt kê các kiểm soát cần hoàn tất trước khi phát hành báo cáo.

### 17.1. Phần tự đối chiếu

- Gross Profit actual = 1.200 − 750 = **450**; budget = 1.100 − 660 = **440**.
- Total OPEX actual = 115 + 125 = **240**; budget = 100 + 120 = **220**.
- Operating Profit actual = 450 − 240 = **210**; budget = 440 − 220 = **220**.
- Revenue variance = 1.200 − 1.100 = **+100**, tương đương **+9,1%**, favorable.
- COGS variance = 750 − 660 = **+90**, tương đương **+13,6%**, unfavorable.
- Gross Profit variance = 450 − 440 = **+10**, tương đương **+2,3%**, favorable.
- OPEX variance = 240 − 220 = **+20**, tương đương **+9,1%**, unfavorable.
- Operating Profit variance = 210 − 220 = **−10**, tương đương **−4,5%**, unfavorable.
- Gross Margin actual = 450/1.200 = **37,5%**; budget = 440/1.100 = **40,0%**; chênh lệch **−2,5 pp**.
- Operating Margin actual = 210/1.200 = **17,5%**; budget = 220/1.100 = **20,0%**; chênh lệch **−2,5 pp**.
- Online variance = +50; Retail = +20; Wholesale = +30; tổng = **+100 triệu đồng**.
- Bridge Operating Profit: 220 + 10 − 20 = **210 triệu đồng**.
- Cần kiểm tra price, volume, product mix, logistics, hao hụt, tỷ giá và thời điểm ghi nhận trước khi kết luận nguyên nhân COGS.
- Kiểm soát trước phát hành gồm GL reconciliation, approved budget version, account mapping, currency, period/close status, variance formulas, phân quyền và owner sign-off.

**Ghi nhớ:** Báo cáo actual vs budget chỉ hữu ích khi actual và budget cùng phạm vi, grain, kỳ và quy tắc. Hãy giữ rõ phiên bản ngân sách, chuẩn hóa dấu, phân biệt favorable theo loại chỉ tiêu, giải thích variance bằng driver và đối soát trước khi phát hành. Doanh thu vượt kế hoạch không đồng nghĩa lợi nhuận đạt kế hoạch.
