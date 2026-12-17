# Xây dựng báo cáo bán hàng, cơ hội và dự báo theo giai đoạn

> **Chương:** Ứng dụng nghiệp vụ  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định câu hỏi quản trị mà báo cáo bán hàng, cơ hội và forecast cần trả lời.
- Phân biệt doanh thu đã ghi nhận, bookings, pipeline và forecast.
- Mô hình hóa dữ liệu CRM, đơn hàng và hóa đơn theo grain phù hợp.
- Chuẩn hóa sales funnel, stage, probability và điều kiện chuyển giai đoạn.
- Tính win rate, average deal size, sales cycle, pipeline coverage và weighted pipeline.
- Xây dựng forecast theo close date, stage, forecast category và kỳ báo cáo.
- Theo dõi pipeline aging, slippage, conversion và hiệu suất theo Sales Rep/Team/Region/Product.
- Thiết kế dashboard cho Executive, Sales Manager và Sales Representative.
- Kiểm tra chất lượng dữ liệu, lịch sử thay đổi và tính nhất quán giữa CRM với ERP.
- Triển khai báo cáo trên Excel, Power BI, Tableau hoặc Looker.

## 2. Báo cáo bán hàng cần hỗ trợ quyết định nào?

Báo cáo bán hàng (Sales Reporting) biến dữ liệu từ hoạt động tìm kiếm khách hàng, quản lý cơ hội và chốt đơn thành thông tin phục vụ điều hành. Một hệ thống tốt phải trả lời được ba nhóm câu hỏi:

1. **Kết quả đã đạt:** doanh thu/bookings thực tế so với quota, budget hoặc target là bao nhiêu?
2. **Cơ hội sắp tới:** pipeline hiện tại có đủ để đạt mục tiêu trong kỳ không, và deal nào cần hành động?
3. **Dự báo:** doanh nghiệp có thể kỳ vọng bao nhiêu bookings/revenue trong tháng hoặc quý tới, với mức độ tin cậy nào?

### 2.1. Ba lớp báo cáo

| Lớp | Nội dung | Quyết định hỗ trợ |
|---|---|---|
| Sales performance | Actual, quota, bookings, revenue, margin | Đánh giá kết quả và phân bổ nguồn lực |
| Opportunity pipeline | Deal đang mở, stage, amount, close date, next step | Ưu tiên cơ hội và hỗ trợ Sales Rep |
| Sales forecast | Commit, Best Case, Pipeline, weighted forecast | Điều chỉnh kế hoạch, tuyển dụng, tồn kho và ngân sách |

Không gộp ba lớp thành một chỉ số “Sales” duy nhất. Mỗi lớp có nguồn, thời điểm ghi nhận và ý nghĩa nghiệp vụ khác nhau.

### 2.2. Xác định người dùng báo cáo

- **Executive:** cần tổng quan target, actual, forecast, rủi ro và xu hướng.
- **Sales Director/Manager:** cần pipeline theo team, stage conversion, deal aging, slippage và forecast accuracy.
- **Sales Representative:** cần danh sách cơ hội, next action, close date và deal cần hỗ trợ.
- **Finance:** cần đối soát bookings, invoice, recognized revenue, currency và kỳ tài chính.
- **Sales Operations:** cần chất lượng CRM, stage compliance, quota, territory và quy tắc forecast.

## 3. Phân biệt Bookings, Pipeline, Forecast và Revenue

Đây là nền tảng quan trọng để tránh báo cáo sai.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Pipeline | Giá trị cơ hội đang mở, chưa được chốt thành giao dịch | Deal đang ở Proposal |
| Bookings | Giá trị hợp đồng/đơn hàng được chấp nhận theo quy tắc ghi nhận của doanh nghiệp | Order đã ký/được xác nhận |
| Billings | Giá trị đã xuất hóa đơn trong kỳ | Invoice phát hành tháng 6 |
| Recognized Revenue | Doanh thu được ghi nhận theo chính sách kế toán | Doanh thu ghi nhận theo tiến độ cung cấp |
| Forecast | Ước tính kết quả tương lai dựa trên pipeline, category và giả định | Dự báo bookings quý 3 |
| Quota/Target | Mục tiêu giao cho nhóm hoặc cá nhân trong kỳ | Quota quý 3 của Sales Team |

Một hợp đồng ký trong tháng 6 có thể tạo bookings trong tháng 6 nhưng revenue được ghi nhận ở các kỳ sau. Pipeline không phải doanh thu và forecast không phải kết quả thực tế.

### 3.1. Chọn metric theo quyết định

- Đánh giá hiệu suất ký hợp đồng: dùng bookings.
- Theo dõi thực hiện kế hoạch tài chính: dùng recognized revenue theo Finance.
- Đánh giá cơ hội tương lai: dùng open pipeline và forecast.
- Đánh giá mức đạt mục tiêu bán hàng: dùng metric phù hợp với quota definition.

Tên KPI trên dashboard phải nêu rõ “Bookings”, “Net Revenue” hay “Open Pipeline”, tránh nhãn chung chung như “Sales”.

## 4. Xác định yêu cầu và phạm vi báo cáo

Trước khi xây model, hãy chốt các câu hỏi nghiệp vụ và quy tắc đo lường.

### 4.1. Câu hỏi cần xác nhận

- Báo cáo đo bookings, billings hay recognized revenue?
- Target được giao theo tháng, quý, năm hay theo Sales Rep?
- Opportunity được tính từ stage nào?
- Cơ hội nào được xem là open, won, lost hoặc disqualified?
- Amount là tổng giá trị hợp đồng, ARR, ACV, TCV hay giá trị đơn hàng?
- Close date là ngày dự kiến hay ngày thực tế?
- Probability lấy từ stage mặc định hay xác suất được Sales Manager điều chỉnh?
- Forecast category được định nghĩa thế nào?
- Có tính renewals, upsell, cross-sell và partner deals không?
- Currency quy đổi theo tỷ giá nào và thời điểm nào?
- Deal split/credit được phân bổ cho nhiều Sales Rep ra sao?
- Dữ liệu lịch sử có được restate khi thay đổi stage/probability không?

### 4.2. Tài liệu định nghĩa chỉ số

Mỗi KPI cần có tên, business meaning, công thức, grain, filter, kỳ, currency, owner, nguồn và effective date. Sales Operations sở hữu quy tắc pipeline; Finance sở hữu quy tắc bookings/revenue và currency; BI/Data team chịu trách nhiệm triển khai logic đã được phê duyệt.

## 5. Thiết kế sales funnel và stage

Sales funnel mô tả hành trình từ khách hàng tiềm năng đến cơ hội và giao dịch thành công. Mỗi tổ chức có thể có tên stage khác nhau; cần định nghĩa entry/exit criteria để stage phản ánh tiến độ thật.

### 5.1. Ví dụ stage

| Stage | Mô tả | Điều kiện chuyển tiếp minh họa | Probability mặc định |
|---|---|---|---:|
| Lead/Qualification | Xác nhận nhu cầu và mức phù hợp | Có nhu cầu, contact và bước tiếp theo | 10% |
| Discovery | Hiểu vấn đề, phạm vi và stakeholder | Discovery hoàn tất, use case được xác nhận | 25% |
| Proposal | Đã gửi đề xuất/giải pháp | Proposal được khách hàng xem xét | 50% |
| Negotiation | Đang thương lượng điều khoản | Có tiến triển về giá, pháp lý hoặc procurement | 75% |
| Closed Won | Deal thành công | Có hợp đồng/đơn hàng theo policy | 100% |
| Closed Lost | Deal thất bại | Có lý do lost và ngày đóng | 0% |

Các probability chỉ là ví dụ. Doanh nghiệp nên hiệu chỉnh bằng lịch sử win rate theo stage, phân khúc, sản phẩm và chu kỳ bán hàng.

### 5.2. Stage không chỉ là nhãn

Một cơ hội không nên được chuyển sang Negotiation chỉ vì Sales Rep muốn tăng forecast. Cần có tiêu chí bằng chứng, ví dụ:

- Khách hàng đã xác nhận nhu cầu.
- Có stakeholder và quy trình ra quyết định.
- Proposal đã được gửi và có phản hồi.
- Procurement/legal đã bắt đầu.
- Có next step và ngày thực hiện.

### 5.3. Open và closed status

Open pipeline chỉ gồm cơ hội chưa Closed Won, Closed Lost hoặc Disqualified theo quy tắc. Khi deal đã won, không tiếp tục cộng amount vào open pipeline. Nếu deal được mở lại, cần lưu lịch sử và quy tắc reopen để tránh tính trùng.

## 6. Mô hình dữ liệu cho báo cáo bán hàng

CRM thường lưu trạng thái cơ hội hiện tại, nhưng báo cáo quản trị còn cần lịch sử thay đổi để biết pipeline đã biến động ra sao qua từng tuần/tháng.

### 6.1. Nguồn dữ liệu

| Nguồn | Dữ liệu |
|---|---|
| CRM | Lead, Account, Contact, Opportunity, Stage History, Owner, Activity |
| ERP/Order Management | Sales Order, Order Line, Bookings, Cancellation |
| Finance/Accounting | Invoice, Credit Note, Recognized Revenue, FX Rate |
| HR/Organization | Sales Rep, Manager, Team, Territory |
| Product Catalog | Product, Category, Pricing, Currency |
| Quota/Budget | Target theo kỳ, team, rep và region |
| Calendar | Fiscal period, working day, holiday |

### 6.2. Star schema tham khảo

~~~text
                 Dim_Date
                    |
Dim_Rep ---- Fact_Opportunity_Snapshot ---- Dim_Stage
                    |                         |
Dim_Account --------|                         |
Dim_Product --------|                         |
Dim_Territory ------|                         |
                    |
              Dim_Forecast_Category

Fact_Opportunity_Event ---- Dim_Date / Dim_Rep / Dim_Stage
Fact_Bookings ------------- Dim_Date / Dim_Rep / Dim_Product
Fact_Revenue -------------- Dim_Date / Dim_Rep / Dim_Product
Fact_Quota ---------------- Dim_Date / Dim_Rep / Dim_Territory
~~~

Các fact có grain khác nhau và không nên join tùy tiện vào một bảng phẳng. Ví dụ opportunity snapshot là một cơ hội tại một thời điểm chụp; bookings là một dòng order/booking; revenue có thể là một dòng invoice hoặc journal theo quy tắc Finance.

### 6.3. Bảng fact và grain

| Bảng | Grain đề xuất | Nội dung |
|---|---|---|
| Fact_Opportunity_Current | Một dòng mỗi Opportunity hiện tại | Stage, amount, owner, close date hiện tại |
| Fact_Opportunity_Snapshot | Một dòng mỗi Opportunity mỗi snapshot date | Pipeline tại thời điểm chụp |
| Fact_Opportunity_Event | Một dòng mỗi sự kiện stage/field change | Lịch sử stage và thay đổi |
| Fact_Bookings | Một dòng mỗi order line/booking line | Giá trị booking đã xác nhận |
| Fact_Revenue | Theo grain Finance xác nhận | Revenue được ghi nhận |
| Fact_Quota | Một dòng mỗi Rep/Team/Period/Quota type | Target/quota |

### 6.4. Vì sao cần snapshot?

Nếu chỉ lưu trạng thái hiện tại, không thể tái dựng chính xác forecast mà Sales Manager đã xem vào cuối tháng trước. Snapshot cho phép trả lời:

- Pipeline tuần trước là bao nhiêu?
- Deal nào đã trượt close date?
- Forecast đã thay đổi thế nào?
- Sales Rep đã tăng/giảm amount hoặc probability khi nào?
- Dự báo của từng tháng chính xác đến đâu?

Cần chốt thời điểm snapshot, ví dụ mỗi ngày lúc 23:00 theo timezone tổ chức hoặc mỗi cuối tuần. Snapshot phải idempotent và giữ định danh cơ hội ổn định.

## 7. Chuẩn hóa các KPI bán hàng

### 7.1. Sales performance

| KPI | Công thức/định nghĩa |
|---|---|
| Bookings | Tổng booking amount đủ điều kiện trong kỳ |
| Quota Attainment | Bookings / Quota × 100% |
| Revenue Attainment | Recognized Revenue / Revenue Target × 100% |
| Average Deal Size | Tổng giá trị deal won / Số deal won |
| Win Rate | Won opportunities / (Won + Lost opportunities) × 100% |
| Sales Cycle | Số ngày từ mốc bắt đầu được định nghĩa đến Closed Won |
| New Logo Count | Số khách hàng mới đủ điều kiện trong kỳ |
| Renewal Rate | Số hợp đồng/gia hạn thành công / Số hợp đồng đến hạn theo policy |

Win Rate cần nêu rõ cohort. Có thể tính theo cơ hội đóng trong kỳ hoặc theo cohort tạo cơ hội; hai cách trả lời câu hỏi khác nhau.

### 7.2. Pipeline health

| KPI | Công thức/định nghĩa |
|---|---|
| Open Pipeline | Tổng amount của opportunity đang mở |
| Weighted Pipeline | Tổng amount × probability của opportunity đang mở |
| Pipeline Coverage | Open pipeline / Remaining quota |
| Weighted Coverage | Weighted pipeline / Remaining quota |
| Pipeline Aging | Số ngày cơ hội ở stage hiện tại hoặc tổng tuổi cơ hội |
| Slippage Rate | Tỷ lệ cơ hội chuyển close date sang kỳ sau |
| Stage Conversion | Số cơ hội chuyển sang stage tiếp theo / Số cơ hội đủ điều kiện ở stage trước |
| Stalled Opportunities | Cơ hội không có activity/next step trong ngưỡng quy định |

### 7.3. Sales velocity

Một công thức phổ biến:

~~~text
Sales Velocity
  = (Number of Qualified Opportunities
     * Win Rate
     * Average Deal Size)
    / Average Sales Cycle Days
~~~

Chỉ số này ước tính tốc độ tạo giá trị pipeline theo ngày. Cần dùng cùng phạm vi cơ hội, cùng cohort và cùng đơn vị tiền. Không so sánh hai team nếu một team tính opportunity từ Discovery còn team kia tính từ Proposal.

## 8. Tính pipeline và weighted pipeline

### 8.1. Open pipeline

Open Pipeline = tổng amount của các cơ hội đủ điều kiện đang mở trong phạm vi kỳ và filter đã chọn.

Không cộng Closed Won vào open pipeline. Cần xác định có bao gồm cơ hội quá hạn close date hay không; thường vẫn hiển thị riêng để xử lý, nhưng phải có nhãn overdue.

### 8.2. Weighted pipeline

~~~text
Weighted Pipeline
  = SUM(Open Opportunity Amount * Probability)
~~~

Ví dụ: cơ hội 100 triệu đồng với probability 50% đóng góp 50 triệu đồng vào weighted pipeline. Đây là kỳ vọng thống kê theo giả định, không phải cam kết thu tiền.

### 8.3. Probability theo stage

Có thể dùng probability mặc định của stage, probability được Sales Manager duyệt hoặc mô hình dự báo đã hiệu chỉnh. Không trộn các phương pháp trong cùng một KPI mà không ghi rõ.

Nếu probability được người dùng điều chỉnh, cần lưu:

- Probability mặc định.
- Probability override.
- Người thay đổi và thời điểm.
- Lý do/ghi chú.
- Quy tắc dùng giá trị nào trong forecast chính thức.

### 8.4. Pipeline coverage

~~~text
Pipeline Coverage
  = Open Pipeline for Target Period / Remaining Quota
~~~

Ví dụ coverage 3x nghĩa là open pipeline gấp ba lần quota còn thiếu. Không có nghĩa chắc chắn đạt quota; cần xem win rate, stage mix, aging, deal concentration và thời gian còn lại.

## 9. Forecast theo giai đoạn và category

Forecast chuyển dữ liệu cơ hội thành dự báo kết quả trong một kỳ tương lai. Cần phân biệt stage probability với forecast category.

### 9.1. Forecast category

| Category | Ý nghĩa quản trị minh họa |
|---|---|
| Pipeline | Cơ hội còn sớm, chưa đủ cơ sở cam kết |
| Best Case | Có cơ sở khả quan nhưng còn điều kiện/rủi ro |
| Commit | Sales Owner cam kết theo tiêu chí nội bộ |
| Closed | Đã chốt theo định nghĩa bookings |
| Omitted | Không đưa vào forecast chính thức |

Category là phân loại quản trị, không nhất thiết đồng nhất với stage. Một deal ở Negotiation có thể là Best Case hoặc Commit tùy bằng chứng và chính sách forecast.

### 9.2. Các cách forecast

- **Stage-weighted:** amount nhân probability theo stage.
- **Category roll-up:** tổng amount theo Pipeline/Best Case/Commit/Closed.
- **Rep/Manager judgment:** điều chỉnh có ghi lý do và người duyệt.
- **Historical conversion:** xác suất dựa trên kết quả lịch sử của cohort tương đồng.
- **Statistical/ML forecast:** mô hình dự báo dùng đặc trưng và dữ liệu lịch sử đã kiểm định.

Không cộng weighted pipeline với Commit/Best Case như hai nguồn độc lập nếu chúng chứa cùng cơ hội; sẽ double count.

### 9.3. Forecast theo kỳ

Mỗi opportunity phải có close date và quy tắc gán kỳ. Khi close date bị đẩy sang tháng sau, forecast kỳ hiện tại giảm và slippage tăng. Cần giữ snapshot để giải thích biến động.

### 9.4. Forecast accuracy

Có thể đo:

~~~text
Forecast Error = Forecast - Actual

Absolute Percentage Error
  = ABS(Forecast - Actual) / Actual * 100%
~~~

Khi Actual bằng 0, phần trăm lỗi không xác định; dùng sai lệch tuyệt đối hoặc quy tắc riêng. Có thể đo bias (dự báo liên tục cao hơn/thấp hơn thực tế), WAPE hoặc MAE tùy quy mô và mục tiêu. Luôn so sánh forecast tại cùng lead time, ví dụ forecast chốt ở đầu tháng với actual tháng đó.

## 10. Pipeline aging, slippage và deal inspection

Pipeline lớn chưa chắc khỏe. Cần phát hiện cơ hội đứng yên, close date liên tục bị đẩy và deal tập trung vào một vài khách hàng.

### 10.1. Pipeline aging

Đo số ngày từ lúc cơ hội tạo hoặc từ lần vào stage hiện tại. Nên theo dõi cả hai:

- Opportunity age: số ngày từ Created Date.
- Stage age: số ngày ở stage hiện tại.

So sánh với benchmark theo stage, phân khúc và sales cycle. Một deal ở Discovery 45 ngày có thể bình thường với hợp đồng enterprise nhưng bất thường với giao dịch bán lẻ nhanh.

### 10.2. Slippage

Slippage xảy ra khi close date dự kiến bị chuyển sang kỳ sau. Theo dõi:

- Số lượng và amount bị trượt.
- Số lần thay đổi close date.
- Stage trước và sau khi trượt.
- Lý do trượt.
- Sales Rep/Team/Product/Region.
- Deal có đang nằm trong Commit hay không.

Không coi mọi lần đổi close date là sai; nhưng thay đổi lặp lại cần review và có thể làm giảm độ tin cậy forecast.

### 10.3. Deal inspection

Sales Manager cần xem:

- Amount và currency.
- Stage và stage entry date.
- Forecast category.
- Close date và lịch sử dịch chuyển.
- Contact/stakeholder và decision process.
- Competitor/risk.
- Next step, owner và due date.
- Probability override và lý do.
- Sản phẩm, margin và điều kiện thương mại.

Dashboard nên cho drill từ tổng pipeline đến danh sách deal cần hành động, theo quyền truy cập.

## 11. Thiết kế dashboard bán hàng

Không nên đưa mọi KPI lên một trang. Tổ chức dashboard theo câu hỏi và vai trò.

### 11.1. Executive Sales Overview

Nội dung:

- Bookings và revenue actual.
- Quota/target attainment.
- Forecast cuối kỳ.
- Open và weighted pipeline.
- Pipeline coverage.
- Win rate và average deal size.
- Xu hướng theo tháng/quý.
- Rủi ro forecast và deal lớn.

### 11.2. Pipeline & Opportunity Dashboard

Nội dung:

- Funnel theo stage.
- Open amount và weighted amount.
- Deal aging.
- Close date slippage.
- Stage conversion.
- Deal không có next step.
- Top opportunities theo amount/risk.
- Phân tích theo Rep, Team, Region, Product và Segment.

### 11.3. Forecast Dashboard

Nội dung:

- Commit, Best Case, Pipeline, Closed.
- Forecast theo tháng/quý.
- Forecast snapshot hiện tại so với snapshot trước.
- Forecast accuracy và bias.
- Deal concentration và risk.
- Gap so với quota còn lại.

### 11.4. Sales Rep Workspace

Nội dung:

- Danh sách opportunity được giao.
- Deal quá hạn hoặc không có next action.
- Close date sắp đến.
- Stage cần cập nhật.
- Target attainment cá nhân.
- Hướng dẫn định nghĩa KPI và cập nhật CRM.

### 11.5. Quy tắc thiết kế

- Hiển thị ngày snapshot và source_as_of.
- Cho biết metric là bookings, revenue, pipeline hay forecast.
- Có filter kỳ, currency, team và territory.
- Cho phép drill nhưng tuân thủ RLS.
- Không trộn actual với forecast mà thiếu phân biệt màu/nhãn.
- Hiển thị cả amount và số deal để tránh một deal lớn che khuất rủi ro.
- Ghi rõ target và quota version.

## 12. Data quality và kiểm soát CRM

Sales report chỉ đáng tin khi quy trình cập nhật CRM có kỷ luật.

### 12.1. Các kiểm tra dữ liệu

- Opportunity ID duy nhất.
- Account và owner hợp lệ.
- Stage nằm trong danh mục chuẩn.
- Amount lớn hơn hoặc bằng 0 và có currency.
- Close date có giá trị hợp lệ.
- Closed Won/Lost có closed date và reason phù hợp.
- Open deal có next step/next activity theo policy.
- Stage change có timestamp và actor.
- Không có duplicate opportunity do đồng bộ.
- Probability và forecast category hợp lệ.
- Territory/Rep mapping đúng thời điểm.
- Currency conversion dùng tỷ giá được Finance phê duyệt.

### 12.2. Kiểm soát dữ liệu thiếu

Không tự thay amount null thành 0 nếu null có nghĩa chưa cập nhật. Phân biệt:

- Missing: chưa có dữ liệu.
- Zero: giá trị bằng 0.
- Not applicable: không áp dụng.
- Unknown: chưa xác định.

Dashboard nên hiển thị số deal thiếu close date, amount, owner hoặc next step để Sales Operations xử lý.

### 12.3. Reconciliation CRM với ERP/Finance

- Closed Won trong CRM đối chiếu với Sales Order/booking.
- Order cancellation và amendment được phản ánh đúng.
- Invoice/revenue đối chiếu theo quy tắc Finance.
- Chênh lệch do timing hoặc currency có mã lý do.
- Có ngày đối soát và owner xác nhận.

Không buộc tổng opportunity amount phải bằng recognized revenue; đây là hai khái niệm và grain khác nhau.

## 13. Lịch sử thay đổi và snapshot forecast

Forecast là một dự báo tại một thời điểm. Để đánh giá forecast accuracy, cần giữ snapshot chứ không chỉ lưu trạng thái cuối cùng.

### 13.1. Snapshot fields

- Snapshot date/time.
- Opportunity ID.
- Stage tại thời điểm snapshot.
- Amount và currency.
- Probability.
- Forecast category.
- Expected close date.
- Owner, team, territory.
- Product/segment.
- Source record modified time.

### 13.2. Phân tích movement

Có thể phân loại thay đổi pipeline giữa hai snapshot:

- New: cơ hội mới xuất hiện.
- Increased: amount tăng.
- Decreased: amount giảm.
- Stage advanced: chuyển stage tiến.
- Stage regressed: lùi stage.
- Slipped in/out: close date chuyển vào/ra kỳ.
- Won/Lost: cơ hội đóng.
- Removed: bị loại hoặc không còn đủ điều kiện.

Waterfall pipeline movement giúp giải thích vì sao forecast tăng/giảm, thay vì chỉ nhìn hai con số cuối kỳ.

## 14. Quy trình vận hành báo cáo bán hàng

### 14.1. Hàng ngày

- Đồng bộ CRM và kiểm tra ingestion.
- Kiểm tra deal có close date gần, thiếu next step hoặc stale.
- Theo dõi refresh và cảnh báo dữ liệu.
- Sales Rep cập nhật stage, amount và next action.
- Sales Manager xử lý deal có rủi ro.

### 14.2. Hàng tuần

- Review pipeline theo stage và team.
- Kiểm tra slippage, aging và deal concentration.
- Review Commit/Best Case.
- So sánh forecast snapshot tuần trước.
- Xác định action, owner và due date.

### 14.3. Hàng tháng/quý

- Chốt bookings và đối soát Finance.
- Đánh giá quota attainment và forecast accuracy.
- Review win rate, sales cycle và conversion.
- Phân tích theo product, territory và customer segment.
- Cập nhật quota/territory mapping có kiểm soát.
- Lưu snapshot và release báo cáo kỳ.

### 14.4. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Sales Rep | Cập nhật opportunity, next step, close date và risk |
| Sales Manager | Review stage, probability, forecast category và deal |
| Sales Operations | Stage policy, quota, territory và CRM hygiene |
| Finance | Bookings/revenue definition, FX và reconciliation |
| BI/Data Team | Pipeline, model, KPI, dashboard và data quality |
| Executive | Target, risk tolerance và quyết định nguồn lực |

## 15. Áp dụng trên Excel, Power BI, Tableau và Looker

### 15.1. Excel

Phù hợp cho phân tích nhanh, đối soát và mẫu forecast có kiểm soát:

- Power Query nhập CRM export và ERP booking.
- Excel Table chuẩn hóa dữ liệu.
- PivotTable phân tích theo Stage, Rep và Close Month.
- SUMIFS/COUNTIFS cho quota, bookings và deal count.
- XLOOKUP để nối quota hoặc mapping.
- Data validation cho stage/category trong file nhập thủ công.
- Power Pivot/Data Model khi cần nhiều bảng và relationship.

Không dùng workbook cá nhân làm nguồn forecast chính thức nếu thiếu version, owner và kiểm soát cập nhật. Phải ghi thời điểm extract và nguồn dữ liệu.

### 15.2. Power BI

- Dùng star schema và measure tập trung.
- Tạo measure Open Pipeline, Weighted Pipeline, Bookings và Attainment.
- Dùng snapshot fact cho forecast history.
- Kiểm tra RLS theo Sales Rep/Manager/Region.
- Dùng incremental refresh nếu volume phù hợp.
- Theo dõi refresh và capacity.
- Dùng tooltip/drill-through cho deal inspection.

### 15.3. Tableau

- Chuẩn hóa published data source và calculated fields.
- Kiểm tra level of detail và table calculation để không nhân đôi amount.
- Dùng filter action/drill-down theo territory và stage.
- Quản lý extract refresh và user filter.
- Giữ snapshot source để phân tích forecast movement.

### 15.4. Looker

- Định nghĩa measure và dimension trong LookML.
- Khai báo join relationship đúng cardinality.
- Dùng access filters/user attributes cho phạm vi dữ liệu.
- Tạo Explore theo Opportunity, Snapshot, Bookings và Revenue.
- Dùng PDT/aggregate table khi workload phù hợp.
- Kiểm tra query và content validation.

### 15.5. Nguyên tắc xuyên nền tảng

Metric definition phải giống nhau dù dashboard nằm ở công cụ nào. Không để Excel dùng Gross Amount, Power BI dùng Net Amount và Tableau dùng Amount × Probability nhưng cùng đặt nhãn “Sales”.

## 16. Ví dụ thực hành: pipeline và forecast cuối tháng

Một đội Sales có quota bookings tháng 6 là 300 triệu đồng. Tại snapshot ngày 20/06, có bốn cơ hội đang mở:

| Opportunity | Stage | Amount (triệu đồng) | Probability | Expected Close |
|---|---|---:|---:|---|
| O-101 | Negotiation | 120 | 80% | 25/06 |
| O-102 | Proposal | 200 | 50% | 28/06 |
| O-103 | Discovery | 80 | 25% | 30/06 |
| O-104 | Qualification | 150 | 15% | 05/07 |

Giả sử xác suất là stage probability đã được phê duyệt cho bài tập; tất cả amount cùng currency và chưa có deal nào closed.

### 16.1. Yêu cầu thực hành

1. Tính Open Pipeline theo tháng 6 và tổng pipeline gồm cả O-104.
2. Tính Weighted Pipeline cho từng cơ hội.
3. Tính weighted pipeline của kỳ tháng 6 theo close date.
4. Tính pipeline coverage so với quota còn lại 300 triệu đồng.
5. Xác định cơ hội nào nằm ngoài kỳ tháng 6.
6. Đề xuất các deal cần Sales Manager review.
7. Nêu các field CRM cần kiểm tra trước khi đưa forecast vào báo cáo.
8. Giải thích vì sao weighted pipeline không phải bookings chắc chắn.

### 16.2. Tự đối chiếu

- Tổng open pipeline cả bốn cơ hội = 120 + 200 + 80 + 150 = 550 triệu đồng.
- O-101 weighted = 120 × 80% = 96 triệu đồng.
- O-102 weighted = 200 × 50% = 100 triệu đồng.
- O-103 weighted = 80 × 25% = 20 triệu đồng.
- O-104 weighted = 150 × 15% = 22,5 triệu đồng.
- Tổng weighted pipeline cả bốn cơ hội = 238,5 triệu đồng.
- Open pipeline có expected close trong tháng 6 = 120 + 200 + 80 = 400 triệu đồng.
- Weighted pipeline tháng 6 = 96 + 100 + 20 = 216 triệu đồng.
- Coverage tháng 6 theo raw pipeline = 400 / 300 = 1,33x.
- Weighted coverage tháng 6 = 216 / 300 = 0,72x.
- O-104 dự kiến đóng tháng 7 nên không đưa vào forecast tháng 6.
- O-102 là deal lớn nhất theo amount; cần review stakeholder, proposal feedback và next step. O-103 cần xem stage age và điều kiện qualify. O-101 cần xác nhận procurement/legal và close plan.

Các con số là ví dụ học tập. Trong vận hành thực tế, cần xét quota còn lại sau bookings đã chốt, forecast category, probability override, deal split và định nghĩa close date.

## 17. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Pipeline cao nhưng bookings thấp | Deal sớm, probability lạc quan hoặc close date trượt | Review conversion, aging và slippage |
| Forecast cộng trùng deal | Cộng weighted pipeline với category roll-up | Chọn một phương pháp tổng hợp |
| Actual khác CRM Closed Won | Timing hoặc định nghĩa bookings khác | Đối soát CRM với ERP/Finance |
| Amount bị nhân đôi | Join opportunity với nhiều activity/order line | Giữ đúng grain và aggregate trước khi join |
| Win rate không ổn định | Cohort hoặc mẫu số thay đổi | Chuẩn hóa kỳ và định nghĩa |
| Forecast tháng sau thay đổi liên tục | Không giữ snapshot | Lưu forecast snapshot theo thời điểm |
| Close date luôn dồn cuối tháng | Hành vi nhập liệu hoặc forecast gaming | Review stage evidence và slippage |
| Probability không phản ánh thực tế | Stage rate không hiệu chỉnh | Backtest theo cohort và segment |
| Deal đã won vẫn ở pipeline | Status đồng bộ chậm | Kiểm tra closed status và pipeline filter |
| Quota không đúng Sales Rep | Territory/owner mapping lỗi | Quản lý mapping có effective date |
| Revenue bị nhầm với bookings | KPI đặt tên chung chung | Tách metric và Finance definition |
| Currency cộng trực tiếp | Thiếu FX conversion | Chuẩn hóa reporting currency và rate date |
| Report thiếu deal mới | CRM ingestion hoặc permission lỗi | Kiểm tra source watermark và RLS |
| Dashboard đẹp nhưng không có next action | Thiếu workflow-oriented design | Thêm deal inspection và owner/action |
| Excel khác dashboard | Workbook dùng logic hoặc snapshot khác | Dùng metric contract và source timestamp |

## 18. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Opportunity ID trùng | Phát hiện duplicate |
| **AC-02** | Opportunity thiếu owner | Được đánh dấu data quality issue |
| **AC-03** | Open deal thiếu close date | Không âm thầm gán kỳ |
| **AC-04** | Stage không hợp lệ | Bị từ chối hoặc đưa vào exception |
| **AC-05** | Closed Won | Không còn trong open pipeline |
| **AC-06** | Closed Lost | Không được tính vào forecast open |
| **AC-07** | Probability theo stage | Áp dụng đúng version |
| **AC-08** | Probability override | Có actor, timestamp và reason |
| **AC-09** | Weighted pipeline | Amount × probability đúng |
| **AC-10** | Close date tháng sau | Không tính vào forecast kỳ hiện tại |
| **AC-11** | Pipeline coverage | Chia cho remaining quota đúng |
| **AC-12** | Quota mapping | Đúng Rep/Team/Period |
| **AC-13** | Bookings CRM/ERP | Đối soát theo policy |
| **AC-14** | Revenue | Dùng định nghĩa Finance |
| **AC-15** | Currency conversion | Dùng FX rate được duyệt |
| **AC-16** | Deal split | Không cộng trùng amount |
| **AC-17** | Opportunity snapshot | Có một record theo key và snapshot time |
| **AC-18** | Stage history | Có event, actor và timestamp |
| **AC-19** | Pipeline aging | Tính đúng stage entry date |
| **AC-20** | Slippage | Nhận diện close date chuyển kỳ |
| **AC-21** | Win rate | Cohort và denominator rõ |
| **AC-22** | Average deal size | Chỉ gồm deal won đủ điều kiện |
| **AC-23** | Forecast accuracy | So sánh cùng lead time và kỳ |
| **AC-24** | Pipeline movement | Phân loại new/increased/decreased/won/lost/slipped |
| **AC-25** | RLS Sales Rep | Chỉ xem cơ hội được giao |
| **AC-26** | RLS Sales Manager | Xem đúng team được quản lý |
| **AC-27** | Dashboard filter | Filter không làm sai total |
| **AC-28** | Refresh | Data watermark và snapshot date đúng |
| **AC-29** | Excel/platform parity | KPI khớp metric contract |
| **AC-30** | Forecast sign-off | Có Sales Manager/Finance owner phê duyệt theo policy |

Mỗi test cần lưu dataset/version, kỳ, filter context, expected/actual, người thực hiện, bằng chứng và PASS/FAIL.

## 19. Checklist trước khi phát hành và ghi nhớ

### 19.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Business purpose** | Câu hỏi quyết định và audience rõ |
| **Metric definitions** | Bookings, revenue, pipeline, forecast tách biệt |
| **Sales stages** | Entry/exit criteria và probability có owner |
| **Data grain** | Opportunity, snapshot, bookings, revenue rõ |
| **CRM hygiene** | ID, owner, amount, stage, close date và next step hợp lệ |
| **History** | Có snapshot và stage event cần thiết |
| **Forecast** | Category, probability, close date và override rõ |
| **Quota** | Mapping Rep/Team/Period được xác nhận |
| **Currency** | Có reporting currency và FX policy |
| **Data quality** | Duplicate, null, late data và reconciliation được kiểm soát |
| **Security** | RLS theo Rep/Manager/Region đúng |
| **Dashboard** | Executive, Pipeline, Forecast và Rep views phù hợp |
| **Refresh** | Có SLA, watermark và owner |
| **Governance** | Sales Ops, Finance, BI và Business Owner phê duyệt |
| **Testing** | 30 nhóm kiểm thử phù hợp đã PASS |
| **Communication** | Người dùng hiểu metric và hành động cần làm |

### 19.2. Ghi nhớ

Báo cáo bán hàng cần tách kết quả đã chốt, cơ hội đang mở và dự báo tương lai. Bookings, billings và recognized revenue có thể khác nhau; pipeline là cơ hội chưa chốt; forecast là ước tính theo stage, probability, category và close date.

Một mô hình tốt cần giữ đúng grain, lịch sử stage và snapshot forecast. Weighted pipeline, coverage, win rate, sales cycle, aging và slippage chỉ có ý nghĩa khi metric contract thống nhất. Dashboard phải giúp từng vai trò biết kết quả, rủi ro và hành động tiếp theo; dữ liệu CRM cần đối soát với ERP/Finance và tuân thủ RLS.

**Chỉ phát hành forecast khi định nghĩa KPI, stage, probability, quota, currency, snapshot và quyền truy cập đã được xác nhận; luôn phân biệt rõ dự báo với kết quả thực tế.**