# Kết nối dashboard điều hành với chỉ số phòng ban và mục tiêu doanh nghiệp

## 1. Vì sao cần liên kết mục tiêu và KPI giữa các cấp?

Một doanh nghiệp có thể có dashboard tổng quan cho ban điều hành, dashboard doanh số cho kinh doanh, dashboard chiến dịch cho marketing và dashboard giao hàng cho vận hành. Tuy nhiên, nếu mỗi dashboard dùng định nghĩa, kỳ đo hoặc mục tiêu riêng, các phòng ban có thể đưa ra những kết luận trái ngược nhau.

Ví dụ, marketing tăng số phiên truy cập, kinh doanh tăng số đơn đặt hàng, nhưng vận hành giao hàng trễ và tỷ lệ hoàn tiền tăng. Mỗi phòng ban có thể đạt chỉ tiêu riêng trong khi doanh thu thuần và lợi nhuận của doanh nghiệp không đạt kế hoạch. Điều này xảy ra khi mục tiêu phòng ban không được kết nối với kết quả chung và thiếu chỉ số cân bằng.

Liên kết mục tiêu và KPI giúp tổ chức:

- Chuyển chiến lược doanh nghiệp thành kết quả có thể đo.
- Làm rõ phòng ban đóng góp vào mục tiêu chung như thế nào.
- Phân biệt kết quả cuối cùng với các yếu tố dẫn dắt.
- Dùng định nghĩa KPI thống nhất trên dashboard các cấp.
- Phát hiện sớm xung đột và hành vi tối ưu cục bộ.
- Phân công owner và hành động khi kết quả lệch mục tiêu.

Trong **BUSINESS_INTELLIGENCE**, doanh nghiệp xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài học thuộc chương **Ứng dụng nghiệp vụ**, tập trung kết nối dashboard điều hành với chỉ số phòng ban và mục tiêu doanh nghiệp.

Sau bài học, người học có thể:

1. Chuyển mục tiêu chiến lược thành outcome và KPI doanh nghiệp.
2. Xây dựng cây chỉ số (metric tree) liên kết kết quả với driver.
3. Phân biệt lagging indicator, leading indicator và guardrail metric.
4. Cascade mục tiêu xuống phòng ban dựa trên khả năng tác động và dữ liệu.
5. Thiết kế KPI chung cho các quy trình liên phòng ban.
6. Chuẩn hóa định nghĩa, grain, owner, target và chiều phân tích.
7. Thiết kế dashboard theo cấp điều hành, quản lý và vận hành.
8. Tổ chức review, cảnh báo và hành động dựa trên KPI.

## 2. Bắt đầu từ mục tiêu chiến lược

KPI nên bắt đầu từ mục tiêu kinh doanh, không bắt đầu từ những trường dữ liệu đang có sẵn. Việc chọn một chỉ số dễ đo nhưng không gắn với quyết định thường tạo ra dashboard nhiều số liệu nhưng ít giá trị.

### 2.1. Viết mục tiêu theo kết quả

Một mục tiêu tốt nêu được:

- Kết quả doanh nghiệp muốn đạt.
- Đối tượng hoặc phạm vi áp dụng.
- Thời hạn.
- Lý do kinh doanh.
- Ràng buộc cần giữ.

Ví dụ:

**Mục tiêu:** tăng trưởng doanh thu thuần có lợi nhuận trong năm tài chính, đồng thời duy trì trải nghiệm giao hàng và khả năng quay lại mua hàng.

Mục tiêu này có nhiều chiều: tăng doanh thu, bảo vệ biên lợi nhuận, giao hàng đúng hạn và giữ chân khách hàng. Nếu chỉ đo doanh thu, doanh nghiệp có thể khuyến khích giảm giá quá mức hoặc tăng đơn mà không quan tâm chi phí phục vụ.

### 2.2. Phân biệt mục tiêu, kết quả then chốt và KPI

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Strategic objective | Định hướng kết quả dài hạn | Tăng trưởng có lợi nhuận |
| Key result | Kết quả cụ thể cần đạt trong một giai đoạn | Tăng doanh thu thuần 12% và giữ contribution margin ≥ 28% |
| KPI | Chỉ số theo dõi hiệu suất liên tục | Net Revenue, Contribution Margin |
| Target | Giá trị mong muốn trong kỳ | Net Revenue = 12 tỷ đồng/tháng |
| Initiative | Hoạt động nhằm cải thiện kết quả | Tối ưu chuyển đổi và giảm giao hàng thất bại |

KPI không phải là sáng kiến. “Triển khai chiến dịch quảng cáo” là hoạt động; “qualified sessions” hoặc “conversion rate” là chỉ số để đánh giá kết quả hoạt động đó.

### 2.3. Chọn ít mục tiêu trọng yếu

Một dashboard điều hành nên ưu tiên một số ít mục tiêu có ảnh hưởng lớn. Quá nhiều mục tiêu cấp doanh nghiệp khiến người đọc không biết ưu tiên. Có thể nhóm theo:

- Tài chính: tăng trưởng, lợi nhuận, dòng tiền.
- Khách hàng: giữ chân, hài lòng, khiếu nại.
- Quy trình: chất lượng, tốc độ, giao hàng.
- Năng lực tổ chức: dữ liệu, công nghệ, kỹ năng và khả năng thực thi.

Các nhóm này có thể được tổ chức theo Balanced Scorecard hoặc một framework chiến lược phù hợp với doanh nghiệp. Framework chỉ là cách sắp xếp; nội dung KPI phải phản ánh chiến lược thực tế.

## 3. Xây dựng cây mục tiêu và cây chỉ số

### 3.1. Từ outcome đến driver

Outcome KPI cho biết kết quả đã đạt đến đâu. Driver KPI cho biết những yếu tố có thể góp phần tạo ra kết quả đó.

Ví dụ, Net Revenue là outcome. Các driver có thể gồm số phiên đủ điều kiện, conversion rate, tỷ lệ đơn hoàn tất, giá trị đơn thuần bình quân và tỷ lệ hoàn tiền.

Một metric tree minh họa:

```mermaid
flowchart TD
    A[Profitable growth] --> B[Net Revenue]
    A --> C[Contribution Margin]
    A --> D[Customer Retention]
    B --> E[Completed Orders]
    B --> F[Net Average Order Value]
    E --> G[Qualified Sessions]
    E --> H[Conversion Rate]
    E --> I[Order Completion Rate]
    C --> J[Net Revenue]
    C --> K[Variable Cost]
    D --> L[Repeat Purchase Rate]
    D --> M[Customer Experience]
```

Cây chỉ số giúp đặt câu hỏi phân tích theo cấu trúc. Nó không tự chứng minh quan hệ nhân quả giữa các biến. Mỗi mối liên hệ cần được kiểm chứng bằng dữ liệu, hiểu biết nghiệp vụ hoặc thiết kế thử nghiệm phù hợp.

### 3.2. Ví dụ công thức doanh thu

Trong một mô hình đơn giản:

Completed Orders = Qualified Sessions × Conversion Rate × Order Completion Rate.

Net Revenue = Completed Orders × Net AOV.

Trong đó:

- Qualified Sessions: số phiên đủ điều kiện theo quy tắc tracking.
- Conversion Rate: phiên tạo ít nhất một đơn đặt hàng / phiên đủ điều kiện.
- Order Completion Rate: đơn hoàn tất / đơn đặt hàng thuộc cohort được theo dõi.
- Net AOV: doanh thu thuần / số đơn hoàn tất theo cùng định nghĩa.

Các tỷ lệ phải dùng cùng cohort và cửa sổ thời gian phù hợp. Không nhân các tỷ lệ lấy từ những mẫu số hoặc kỳ khác nhau rồi coi kết quả là phép phân rã chính xác.

### 3.3. Driver thuộc quyền tác động của ai?

Một chỉ số có thể chịu ảnh hưởng từ nhiều phòng ban. Marketing có thể tác động qualified sessions; sản phẩm và kinh doanh ảnh hưởng conversion; vận hành ảnh hưởng order completion; chính sách giá và cơ cấu sản phẩm ảnh hưởng net AOV; dịch vụ khách hàng và chất lượng sản phẩm ảnh hưởng repeat purchase.

Không nên giao toàn bộ Net Revenue cho marketing chỉ vì marketing tạo traffic, hoặc giao toàn bộ repeat purchase cho chăm sóc khách hàng. Hãy phân biệt:

- Người chịu trách nhiệm cuối cùng về outcome.
- Nhóm đóng góp vào driver.
- Nhóm cung cấp dữ liệu hoặc nền tảng.
- Nhóm phê duyệt định nghĩa và target.

## 4. Phân biệt lagging, leading và guardrail metrics

### 4.1. Lagging indicators

Lagging indicator phản ánh kết quả đã xảy ra. Ví dụ:

- Net Revenue.
- Operating Profit.
- Contribution Margin.
- Customer Churn.
- Repeat Purchase Rate.

Các chỉ số này cần thiết để đánh giá kết quả nhưng thường không đủ sớm để thay đổi hành động trong kỳ.

### 4.2. Leading indicators

Leading indicator có thể cung cấp tín hiệu sớm về kết quả tương lai:

- Qualified Sessions.
- Product Availability.
- Quote-to-Order Conversion.
- On-time Fulfillment.
- First Response Time.
- Tỷ lệ hoàn thành đào tạo sản phẩm.

Leading indicator chỉ hữu ích khi có cơ sở cho thấy nó liên quan tới outcome. Một chỉ số dễ tăng nhưng không dự báo kết quả thì có thể trở thành vanity metric.

### 4.3. Guardrail metrics

Guardrail là chỉ số bảo vệ chất lượng hoặc giới hạn rủi ro khi tối ưu một mục tiêu khác.

| Mục tiêu tối ưu | Driver có thể tăng | Guardrail cần theo dõi |
| --- | --- | --- |
| Tăng số đơn | Conversion rate | Refund rate, cancellation rate |
| Tăng doanh thu | Average order value | Contribution margin, complaint rate |
| Giảm chi phí giao hàng | Cost per order | On-time delivery, damage rate |
| Tăng tốc xử lý ticket | Tickets closed per agent | Reopen rate, customer satisfaction |
| Tăng traffic | Sessions | Qualified traffic, conversion, acquisition cost |

Nếu conversion tăng nhờ giảm giá sâu nhưng contribution margin giảm mạnh, mục tiêu tăng trưởng có thể không tạo giá trị. Guardrail giúp dashboard thể hiện cả lợi ích và đánh đổi.

## 5. Cascade mục tiêu xuống phòng ban

### 5.1. Nguyên tắc cascade

Cascade không phải chia đều target cấp doanh nghiệp cho các phòng ban. Cần xác định đóng góp, khả năng tác động, phạm vi dữ liệu và trách nhiệm của từng đơn vị.

Các bước:

1. Xác định outcome cấp doanh nghiệp.
2. Xây metric tree và xác định driver quan trọng.
3. Xác định phòng ban tác động trực tiếp hoặc gián tiếp tới từng driver.
4. Chọn KPI mà phòng ban có thể ảnh hưởng bằng hành động cụ thể.
5. Thiết lập target dựa trên baseline, năng lực, ngân sách và giả định.
6. Thêm guardrail để tránh tối ưu cục bộ.
7. Ghi rõ owner, contributor và nguồn dữ liệu.
8. Kiểm tra tổng hợp các target phòng ban có nhất quán với mục tiêu chung.

### 5.2. Ví dụ ánh xạ mục tiêu

| Mục tiêu doanh nghiệp | KPI doanh nghiệp | Phòng ban đóng góp | Driver/KPI phòng ban |
| --- | --- | --- | --- |
| Tăng doanh thu thuần | Net Revenue | Sales, Marketing, Product | Qualified Sessions, Conversion, Completed Orders, Net AOV |
| Bảo vệ lợi nhuận | Contribution Margin | Finance, Sales, Procurement, Operations | Variable Cost Rate, Discount Rate, Cost per Order |
| Cải thiện trải nghiệm | On-time Delivery, Repeat Purchase | Operations, Customer Service, Product | On-time Fulfillment, First Response Time, Resolution Rate |
| Tăng độ tin cậy điều hành | Data Freshness, KPI Reconciliation | Data/BI, Finance, Source Owners | Refresh SLA, Quality Pass Rate, Reconciliation Status |

Một KPI chung có thể xuất hiện trên nhiều dashboard, nhưng phải dùng cùng định nghĩa và nguồn chuẩn. Dashboard phòng ban có thể thêm driver riêng để giải thích kết quả.

### 5.3. Phân biệt accountability và influence

Ví dụ, Operations có thể chịu trách nhiệm chính về On-time Delivery; Sales và Customer Service là contributor vì cam kết giao hàng và thay đổi địa chỉ cũng ảnh hưởng kết quả. Nếu xảy ra trễ do thiếu hàng, Procurement hoặc Planning cần tham gia.

Không giao trách nhiệm cho một phòng ban đối với yếu tố họ không thể tác động hoặc không có dữ liệu để theo dõi. Nếu KPI là shared outcome, cần ghi rõ một accountable owner và các contributor.

## 6. Thiết lập target có căn cứ

### 6.1. Baseline và target

Target nên dựa trên:

- Kết quả lịch sử và xu hướng.
- Mùa vụ và cơ cấu ngày làm việc.
- Năng lực vận hành và giới hạn nguồn lực.
- Ngân sách, kế hoạch và ưu tiên chiến lược.
- Benchmark phù hợp nếu có cơ sở so sánh.
- Các sáng kiến đã được phê duyệt và giả định đi kèm.

Không đặt target chỉ vì muốn con số tròn hoặc cao hơn kỳ trước. Target quá dễ không thúc đẩy cải thiện; target phi thực tế làm giảm độ tin cậy và khuyến khích hành vi làm đẹp số liệu.

### 6.2. SMART target

Target nên cụ thể, đo được, có thể đạt, liên quan mục tiêu và có thời hạn. Ví dụ:

“Tăng On-time Delivery từ baseline 90% lên ít nhất 95% vào cuối quý IV, đo trên các đơn đủ điều kiện giao trong kỳ theo định nghĩa vận hành đã duyệt.”

Mô tả này rõ hơn “cải thiện giao hàng”.

### 6.3. Phân bổ target theo đơn vị

Khi phân bổ doanh thu theo vùng, có thể cân nhắc:

- Quy mô thị trường và cơ hội.
- Doanh thu nền hiện tại.
- Năng lực đội bán hàng.
- Tồn kho và khả năng giao hàng.
- Mùa vụ, cơ cấu kênh và chiến lược giá.

Target phân bổ phải cộng khớp target tổng nếu các vùng là tập phân hoạch không trùng lặp. Nếu một khách hàng hoặc đơn hàng có thể thuộc nhiều vùng, cần quy tắc phân vùng để tránh cộng trùng.

### 6.4. Target cho tỷ lệ và chỉ số chi phí

Với tỷ lệ, cần ghi rõ tử số, mẫu số và cách tính. Với chỉ số chi phí, chiều tốt thường là thấp hơn; với doanh thu, chiều tốt thường là cao hơn. Không áp dụng một quy tắc màu hoặc attainment chung cho mọi KPI.

## 7. Chuẩn hóa định nghĩa KPI xuyên suốt các dashboard

### 7.1. Metric contract

Mỗi KPI nên có:

| Trường | Nội dung |
| --- | --- |
| metric_id / name | Định danh và tên chuẩn |
| business_definition | Ý nghĩa nghiệp vụ |
| formula | Tử số, mẫu số và phép tính |
| grain | Mức chi tiết của dữ liệu |
| dimensions | Chiều phân tích được hỗ trợ |
| inclusions/exclusions | Điều kiện tính và loại trừ |
| time_basis | Event date, posting date hoặc business date |
| unit / currency | Đơn vị và quy tắc quy đổi |
| direction | Higher-is-better, lower-is-better hoặc range |
| owner | Người xác nhận định nghĩa |
| source / lineage | Nguồn và các bước biến đổi |
| target / threshold | Mục tiêu và ngưỡng cảnh báo |
| version / effective date | Phiên bản và ngày hiệu lực |

### 7.2. Ví dụ định nghĩa

**Net Revenue**

- Ý nghĩa: doanh thu thuần được ghi nhận theo chính sách quản trị đã duyệt.
- Công thức minh họa: Gross Revenue − Returns − Discounts.
- Grain: có thể ở mức journal line hoặc sales transaction trước khi tổng hợp.
- Thời gian: theo ngày ghi nhận được quy định.
- Owner: Finance.
- Chiều tốt: higher-is-better, nhưng phải xem cùng contribution margin.

**On-time Delivery**

- Ý nghĩa: tỷ lệ đơn đủ điều kiện được giao đúng hoặc trước thời hạn cam kết.
- Công thức: số đơn giao đúng hạn / tổng đơn đủ điều kiện đã đến hạn trong cohort.
- Owner: Operations.
- Guardrail: damage rate và customer complaint rate.

Định nghĩa phải nêu cách xử lý đơn khách hàng hẹn lại, đơn giao nhiều lần, đơn bị hủy và đơn chưa đến hạn. Nếu mỗi dashboard dùng một cách loại trừ, KPI không còn so sánh được.

### 7.3. Không tạo KPI trùng tên khác nghĩa

Nếu “Active Customer” trong Marketing tính người có tương tác còn trong Finance tính người có giao dịch, không nên dùng cùng một tên mà không có phân biệt. Hãy đặt tên rõ, ví dụ `Engaged Customer` và `Transacting Customer`, hoặc dùng metric ID khác nhau.

## 8. Chọn KPI phòng ban có thể hành động

Một KPI phòng ban nên đáp ứng:

- Có liên hệ rõ với mục tiêu doanh nghiệp.
- Phòng ban có thể tác động bằng hành động cụ thể.
- Dữ liệu đo được với chất lượng phù hợp.
- Có owner và nhịp xem xét.
- Có target hoặc ngưỡng hợp lý.
- Không khuyến khích hành vi gây hại cho mục tiêu khác.

Ví dụ KPI theo phòng ban:

| Phòng ban | KPI/driver | Guardrail |
| --- | --- | --- |
| Sales | Completed Orders, Net AOV, Pipeline Coverage | Discount Rate, Cancellation Rate |
| Marketing | Qualified Sessions, Cost per Qualified Session | Conversion Rate, CAC, Lead Quality |
| Product | Checkout Success, Search-to-Product Click Rate | Defect Rate, Return Rate |
| Operations | On-time Delivery, Fulfillment Cost per Order | Damage Rate, Re-delivery Rate |
| Customer Service | First Response Time, Resolution Rate | Reopen Rate, CSAT |
| Finance | Contribution Margin, Forecast Accuracy | Reconciliation Exceptions |
| Data/BI | Data Freshness, KPI Quality Pass Rate | Incident Rate, Access Violations |

Không nên đánh giá một phòng ban chỉ bằng số KPI họ có thể làm tăng. Cần kiểm tra tác động tổng thể và guardrail.

## 9. Thiết kế dashboard theo cấp quản trị

### 9.1. Dashboard điều hành doanh nghiệp

Dashboard cấp doanh nghiệp nên trả lời:

- Các mục tiêu chiến lược đang đạt đến đâu?
- KPI nào đang lệch target và xu hướng ra sao?
- Rủi ro lớn nhất nằm ở đâu?
- Forecast cuối kỳ có thay đổi không?
- Quyết định hoặc hỗ trợ nào cần từ ban điều hành?

Nội dung thường gồm:

- Một nhóm nhỏ enterprise KPI.
- Actual, target, variance và trend.
- Forecast hoặc expected outcome.
- Trạng thái freshness và độ tin cậy.
- Các driver chính và guardrail.
- Ghi chú, owner và action cần quyết định.

### 9.2. Dashboard phòng ban

Dashboard phòng ban cần kết nối KPI phòng ban với enterprise KPI:

- Hiển thị mục tiêu doanh nghiệp mà phòng ban đóng góp.
- Theo dõi driver thuộc phạm vi phòng ban.
- Phân rã theo vùng, kênh, sản phẩm hoặc quy trình.
- So sánh target, actual và forecast.
- Hiển thị guardrail và các phụ thuộc liên phòng ban.
- Có owner và hành động tiếp theo.

### 9.3. Dashboard vận hành

Dashboard vận hành hỗ trợ hành động hằng ngày:

- Đơn trễ hoặc sắp trễ.
- Giao dịch cần xác minh.
- Ticket quá SLA.
- Hàng tồn dưới ngưỡng.
- Lỗi refresh hoặc quality check.

Dashboard vận hành cần dữ liệu đủ mới và trạng thái xử lý rõ. Không nên dùng dashboard tháng đã tổng hợp để điều phối tác vụ thời gian thực.

### 9.4. Cấu trúc điều hướng

Người dùng nên đi từ mục tiêu đến driver rồi đến chi tiết:

```mermaid
flowchart TD
    A[Enterprise strategy dashboard] --> B[Department performance dashboard]
    B --> C[Operational action dashboard]
    C --> D[Record or workflow detail]
    A --> E[Decision and action log]
    B --> E
```

Drill-down cần giữ ngữ cảnh KPI, kỳ và filter. Khi đi tới dữ liệu chi tiết, phải áp dụng đúng quyền truy cập.

## 10. Đo lường mức độ đóng góp và KPI liên phòng ban

### 10.1. Shared outcome

Một số kết quả cần nhiều phòng ban cùng đóng góp:

- Net Revenue phụ thuộc marketing, sales, product, pricing và operations.
- Repeat Purchase phụ thuộc chất lượng sản phẩm, giao hàng, chăm sóc khách hàng và chính sách.
- Contribution Margin phụ thuộc giá bán, chiết khấu, giá vốn, vận chuyển và hoàn tiền.

Hãy đặt một accountable owner cho outcome và liệt kê contributors. Không chia một KPI chung thành các bản định nghĩa khác nhau chỉ để mỗi phòng ban có một con số riêng.

### 10.2. KPI phụ thuộc và SLA nội bộ

Ví dụ, Sales cần Operations xác nhận khả năng giao hàng trước khi cam kết ngày giao. Hai nhóm có thể thống nhất:

- Tỷ lệ đơn có xác nhận tồn kho trước khi cam kết.
- Thời gian phản hồi xác nhận khả năng giao.
- Tỷ lệ đơn giao đúng hạn.

Các chỉ số này giúp nhìn thấy điểm bàn giao giữa các nhóm. Cần có quy tắc khi đơn bị khách đổi lịch hoặc nguồn hàng đến trễ.

### 10.3. Tránh tối ưu cục bộ

| Hành vi tối ưu cục bộ | Tác động phụ | KPI cân bằng |
| --- | --- | --- |
| Marketing tối đa traffic | Traffic không phù hợp, CAC tăng | Qualified Sessions, Conversion, CAC |
| Sales tăng đơn bằng giảm giá sâu | Net AOV và margin giảm | Net Revenue, Contribution Margin, Discount Rate |
| Operations giảm chi phí mỗi đơn | Giao trễ hoặc hư hỏng tăng | Cost per Order, On-time Delivery, Damage Rate |
| Customer Service đóng ticket nhanh | Ticket mở lại, khách không hài lòng | Resolution Time, Reopen Rate, CSAT |
| Finance giảm chi phí bằng trì hoãn | Hoạt động thiết yếu bị ảnh hưởng | Expense Variance, Service/Outcome Guardrails |

KPI cân bằng không loại bỏ đánh đổi, nhưng làm đánh đổi trở nên nhìn thấy và có thể thảo luận.

## 11. Thiết kế scorecard và trạng thái KPI

### 11.1. Scorecard mẫu

| KPI | Actual | Target | Variance | Direction | Trạng thái |
| --- | ---: | ---: | ---: | --- | --- |
| Net Revenue | 11,4 tỷ | 12,0 tỷ | −0,6 tỷ | Higher | Below target |
| Contribution Margin | 26% | 28% | −2 pp | Higher | Below target |
| On-time Delivery | 92% | 95% | −3 pp | Higher | Below target |
| 90-day Repeat Purchase | 29% | 32% | −3 pp | Higher | Below target |
| Qualified Sessions | 206.522 | 200.000 | +6.522 | Higher, with quality guardrail | Above target |

Đây là ví dụ minh họa. Trạng thái thực tế cần xét tolerance, độ tin cậy dữ liệu và chính sách cảnh báo.

### 11.2. Direction và variance

Không thể áp dụng cùng công thức “actual lớn hơn target là tốt” cho mọi KPI:

- Higher-is-better: Net Revenue, On-time Delivery trong ngưỡng hợp lý.
- Lower-is-better: Cost per Order, Defect Rate.
- Target range: Inventory Days hoặc Utilization có thể có vùng tối ưu.
- Guardrail: chỉ số cần nằm trong giới hạn an toàn.

Raw variance có thể giữ là Actual − Target; trạng thái favorable/unfavorable phải dựa trên direction và quy tắc của metric.

### 11.3. Trạng thái không chỉ dựa trên màu

| Trạng thái | Cách hiểu |
| --- | --- |
| On track | Đạt target hoặc nằm trong tolerance |
| Watch | Xu hướng xấu hoặc gần ngưỡng cảnh báo |
| Off track | Không đạt target và cần hành động |
| At risk | Forecast cho thấy có khả năng không đạt cuối kỳ |
| Data issue | Dữ liệu thiếu, trễ hoặc chưa đối soát; chưa thể đánh giá |

Không gắn Green khi dữ liệu đang stale hoặc chưa xác minh. “Data issue” phải được tách khỏi “performance issue”.

### 11.4. Không dùng điểm tổng để che KPI trọng yếu

Nếu tạo điểm tổng hợp hoặc trọng số, hãy công bố công thức và mục đích. Một KPI bảo mật, chất lượng hoặc lợi nhuận trọng yếu không nên bị bù bởi điểm cao ở một KPI khác. Có thể đặt hard gate cho các điều kiện bắt buộc.

## 12. Nhịp review và chuyển KPI thành hành động

### 12.1. Nhịp review theo cấp

| Cấp | Nhịp | Nội dung |
| --- | --- | --- |
| Vận hành | Hằng ngày hoặc theo ca | Ngoại lệ, SLA, backlog và hành động tức thời |
| Phòng ban | Hằng tuần | Driver, variance, phụ thuộc và sáng kiến |
| Điều hành | Hằng tháng | Enterprise KPI, forecast, rủi ro và quyết định |
| Chiến lược | Hằng quý | Mục tiêu, target, giả định và thay đổi ưu tiên |

Nhịp review phải phù hợp tốc độ thay đổi của quy trình và độ trễ dữ liệu. Không cần xem KPI chiến lược hằng ngày nếu dữ liệu chỉ được chốt theo tháng.

### 12.2. Agenda cho buổi review

1. Xác nhận dữ liệu và kỳ báo cáo.
2. Xem KPI lệch target và mức độ ảnh hưởng.
3. Phân rã theo driver và nhóm liên quan.
4. Tách nguyên nhân đã xác minh khỏi giả thuyết.
5. Xem guardrail và tác động ngoài dự kiến.
6. Chốt hành động, owner, deadline và kết quả mong đợi.
7. Ghi quyết định và ngày kiểm tra lại.

### 12.3. Action log

| Trường | Ý nghĩa |
| --- | --- |
| action_id | Mã hành động |
| related_kpi | KPI và mục tiêu liên quan |
| issue / evidence | Vấn đề và bằng chứng |
| action | Việc cần thực hiện |
| owner / contributors | Người chịu trách nhiệm và nhóm hỗ trợ |
| due_date | Hạn hoàn thành |
| expected_impact | Kết quả kỳ vọng và cách đo |
| status | Open, In progress, Blocked, Done |
| review_date | Ngày kiểm tra hiệu quả |

Không đóng action chỉ vì đã hoàn tất hoạt động. Cần kiểm tra driver hoặc outcome có thay đổi như kỳ vọng không.

## 13. Quản trị mục tiêu và thay đổi KPI

### 13.1. Governance

Một hệ thống KPI cần có:

- Strategy owner xác nhận mục tiêu.
- Metric owner chịu trách nhiệm định nghĩa.
- Data owner xác nhận nguồn và chất lượng.
- Department owner chịu trách nhiệm hành động.
- BI owner duy trì model, dashboard và lineage.
- Finance/PMO hoặc nhóm quản trị xác nhận target và phiên bản kế hoạch.

### 13.2. Khi nào thay đổi KPI?

Chỉ thay đổi khi có lý do rõ, ví dụ:

- Chiến lược hoặc mô hình kinh doanh thay đổi.
- Định nghĩa nghiệp vụ được chuẩn hóa lại.
- Nguồn dữ liệu không còn phù hợp.
- KPI không còn dẫn dắt quyết định.
- Hành vi tối ưu sai lệch xuất hiện.

Thay đổi cần ghi ngày hiệu lực, phiên bản, owner, tác động tới lịch sử và cách so sánh. Không âm thầm đổi công thức giữa kỳ khiến dashboard trước và sau không còn tương đương.

### 13.3. So sánh lịch sử

Khi định nghĩa thay đổi:

- Có thể restate lịch sử nếu đủ dữ liệu và được phê duyệt.
- Nếu không thể restate, đánh dấu điểm gãy chuỗi và giải thích.
- Không ghép hai định nghĩa khác nhau thành một xu hướng liên tục mà không chú thích.
- Lưu phiên bản metric dictionary và target theo thời gian.

## 14. Mô hình dữ liệu và kiến trúc cho dashboard đa cấp

### 14.1. Dimension dùng chung

Các dashboard cấp doanh nghiệp và phòng ban nên dùng dimension chuẩn khi có thể:

- Date / fiscal period.
- Organization / business unit.
- Legal entity.
- Region / channel.
- Product / service.
- Customer segment.
- Cost center.
- Scenario / target version.

Dimension dùng chung giúp người dùng drill từ KPI doanh nghiệp xuống phòng ban mà không đổi ý nghĩa phân loại giữa các dashboard.

### 14.2. Actual, target và forecast

Actual, target và forecast thường có grain khác nhau. Actual có thể ở mức giao dịch; target ở mức tháng × phòng ban × KPI; forecast ở mức tháng × scenario × version. Cần tổng hợp hoặc ánh xạ về grain so sánh trước khi kết hợp.

Không join trực tiếp fact giao dịch với fact target ở grain khác nếu quan hệ có thể nhân dòng. Nên dùng dimension dùng chung và measure riêng cho từng fact.

### 14.3. Lineage và freshness

Mỗi KPI trên dashboard điều hành cần truy được:

- Nguồn dữ liệu.
- Các phép biến đổi.
- Metric definition và version.
- Thời điểm cập nhật.
- Owner xác nhận.
- Các dashboard và phòng ban tiêu thụ.

Nếu KPI cấp doanh nghiệp stale, dashboard phòng ban có thể vẫn có dữ liệu mới hơn. Cần hiển thị rõ as-of time và tránh so sánh các cấp có kỳ dữ liệu khác nhau.

## 15. Lỗi thường gặp và cách cải thiện

| Triệu chứng | Nguyên nhân có thể | Cách cải thiện |
| --- | --- | --- |
| Phòng ban đạt KPI nhưng doanh nghiệp không đạt mục tiêu | KPI cục bộ không gắn outcome hoặc thiếu guardrail | Xây metric tree và shared outcome |
| Cùng KPI có số khác giữa dashboard | Định nghĩa, grain, filter hoặc kỳ khác nhau | Metric contract và semantic layer dùng chung |
| Target được chia đều thiếu căn cứ | Không xét baseline, năng lực và mùa vụ | Phân bổ theo driver và giả định được duyệt |
| Dashboard điều hành có quá nhiều chỉ số | Không ưu tiên mục tiêu trọng yếu | Giới hạn enterprise KPI, drill xuống dashboard phòng ban |
| KPI leading không dự báo outcome | Chỉ số dễ đo nhưng không có quan hệ kiểm chứng | Kiểm tra lịch sử và giả thuyết driver |
| Doanh thu tăng nhưng lợi nhuận giảm | Thiếu margin, discount hoặc cost guardrail | Bổ sung contribution margin và chi phí phục vụ |
| Trạng thái xanh dù dữ liệu trễ | Không tách data quality khỏi performance | Thêm trạng thái Data issue |
| Không ai nhận action | Owner và deadline không rõ | Action log và accountable owner |
| KPI thay đổi nhưng lịch sử không giải thích được | Không version hóa định nghĩa | Effective date, restatement hoặc điểm gãy chuỗi |
| Review chỉ đọc số liệu | Không chốt quyết định và theo dõi | Agenda, action log và review hiệu quả |

## 16. Quy trình kết nối dashboard điều hành với KPI phòng ban

1. Xác định mục tiêu chiến lược và quyết định cần hỗ trợ.
2. Chọn enterprise outcomes và guardrails trọng yếu.
3. Xây metric tree, xác định leading và lagging indicators.
4. Xác định phòng ban tác động và accountable owner cho từng KPI.
5. Cascade KPI và target dựa trên baseline, năng lực và giả định.
6. Chuẩn hóa metric contract, grain, dimension, source và version.
7. Thiết kế dashboard cấp điều hành, phòng ban và vận hành.
8. Kiểm tra actual, target, forecast và freshness.
9. Đối chiếu tổng hợp và kiểm tra KPI dùng chung giữa các dashboard.
10. Thiết lập scorecard, tolerance, guardrail và trạng thái Data issue.
11. Tổ chức review theo nhịp phù hợp.
12. Ghi action, owner, deadline và expected impact.
13. Đánh giá hiệu quả hành động và cập nhật target khi được phê duyệt.
14. Version hóa thay đổi KPI, target và lịch sử.

## 17. Bài thực hành: kết nối mục tiêu tăng trưởng với KPI phòng ban

**Tình huống:** một doanh nghiệp bán lẻ trực tuyến đặt mục tiêu tăng trưởng doanh thu thuần có lợi nhuận. Target tháng:

| KPI cấp doanh nghiệp | Target |
| --- | ---: |
| Net Revenue | 12.000 triệu đồng |
| Contribution Margin | 28% |
| On-time Delivery | 95% |
| 90-day Repeat Purchase | 32% |

Kết quả hiện tại:

| KPI cấp doanh nghiệp | Actual |
| --- | ---: |
| Net Revenue | 11.400 triệu đồng |
| Contribution Margin | 26% |
| On-time Delivery | 92% |
| 90-day Repeat Purchase | 29% |

Driver bán hàng và marketing:

| Driver | Target | Actual |
| --- | ---: | ---: |
| Qualified Sessions | 192.000 | 206.522 |
| Completed-order Conversion Rate | 2,5% | 2,3% |
| Completed Orders | 4.800 | 4.750 |
| Net AOV | 2,5 triệu đồng | 2,4 triệu đồng |

Quy ước: Net Revenue = Completed Orders × Net AOV. Trong bài tập, Completed-order Conversion Rate = Completed Orders / Qualified Sessions, tức là tỷ lệ phiên tạo ra đơn đã hoàn tất. Contribution Margin = (Net Revenue − Variable Costs) / Net Revenue. Các KPI giao hàng và mua lại dùng định nghĩa cohort đã được phê duyệt. Số liệu đã cùng kỳ và cùng phạm vi trong bài tập.

**Yêu cầu:**

1. Kiểm tra Net Revenue actual từ Completed Orders × Net AOV.
2. Tính chênh lệch actual so với target của bốn KPI cấp doanh nghiệp.
3. Xác định driver nào đang cao hơn target và driver nào thấp hơn.
4. Giải thích vì sao Qualified Sessions vượt target nhưng Net Revenue chưa đạt.
5. Đề xuất KPI và guardrail cho Marketing, Sales, Operations và Customer Service.
6. Chọn accountable owner và contributors cho Net Revenue và On-time Delivery.
7. Đề xuất ba nội dung cần có trên dashboard điều hành và ba nội dung cho dashboard phòng ban.
8. Đề xuất agenda review và hai hành động có owner, deadline.
9. Nêu các định nghĩa và dữ liệu cần xác minh trước khi kết luận nguyên nhân.

### 17.1. Phần tự đối chiếu

- Net Revenue actual = 4.750 × 2,4 triệu = **11.400 triệu đồng**, khớp dữ liệu tình huống.
- Net Revenue variance = 11.400 − 12.000 = **−600 triệu đồng**, tương đương **−5%** target.
- Contribution Margin variance = 26% − 28% = **−2 điểm phần trăm**.
- On-time Delivery variance = 92% − 95% = **−3 điểm phần trăm**.
- 90-day Repeat Purchase variance = 29% − 32% = **−3 điểm phần trăm**.
- Qualified Sessions cao hơn target 14.522 phiên, tương đương khoảng **7,56%**.
- Completed-order Conversion Rate thấp hơn target **0,2 điểm phần trăm**; Completed Orders thấp hơn 50 đơn; Net AOV thấp hơn 0,1 triệu đồng.
- Traffic cao hơn nhưng doanh thu chưa đạt vì conversion, số đơn hoàn tất và AOV đều thấp hơn mục tiêu. Cần kiểm tra chất lượng traffic, funnel, tồn kho, giá/discount, tỷ lệ hoàn tất và hoàn tiền trước khi kết luận nguyên nhân.
- Marketing có thể chịu trách nhiệm qualified sessions và chất lượng traffic; Sales/Product cùng đóng góp conversion; Operations chịu trách nhiệm chính về on-time delivery; Customer Service và Product cùng đóng góp repeat purchase. Net Revenue là shared outcome với một accountable business owner được chỉ định.
- Dashboard điều hành cần hiển thị outcome, target/actual/variance, trend, forecast và guardrail; dashboard phòng ban cần driver, phân rã, owner, action và dependency.

**Ghi nhớ:** Dashboard điều hành và dashboard phòng ban phải cùng phục vụ một hệ mục tiêu. Hãy nối outcome với driver, phân công owner rõ ràng, đặt target có căn cứ và bổ sung guardrail để tránh tối ưu cục bộ. Dùng định nghĩa KPI thống nhất, hiển thị trạng thái dữ liệu và biến review thành hành động có thể theo dõi.
