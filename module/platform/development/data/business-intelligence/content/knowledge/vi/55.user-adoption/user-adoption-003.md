# Tổ chức thực hành theo các quyết định kinh doanh thường gặp

Người dùng có thể tham gia nhiều buổi đào tạo BI, biết mở dashboard, đổi bộ lọc và xuất Excel nhưng vẫn không dùng dữ liệu trong công việc hằng ngày. Nguyên nhân thường là hoạt động học tập dừng ở thao tác công cụ, trong khi người học chưa thực hành cách biến số liệu thành một quyết định cụ thể.

Muốn BI được tiếp nhận trong tổ chức, hãy tổ chức thực hành xoay quanh những quyết định mà các nhóm thực sự phải đưa ra: điều chỉnh kế hoạch bán hàng, bổ sung tồn kho, kiểm soát ngân sách, phân bổ chiến dịch marketing, giữ chân khách hàng hoặc xử lý điểm nghẽn vận hành. Người học cần nhận diện tín hiệu, đặt câu hỏi, kiểm tra dữ liệu, so sánh lựa chọn, thống nhất hành động và quay lại đánh giá kết quả.

Bài học thuộc chương **Tiếp nhận sử dụng** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn thiết kế chương trình thực hành theo quyết định kinh doanh, xây dựng decision brief, phân vai người tham gia, chuẩn bị dữ liệu và chỉ số, điều phối phiên phân tích, ghi nhận quyết định và theo dõi tác động sau thực hiện.

Sau khi hoàn thành, người học có thể:

1. Phân biệt một quyết định kinh doanh với một yêu cầu xem báo cáo.
2. Lập danh mục quyết định thường gặp và ưu tiên nội dung thực hành.
3. Xây dựng decision brief với trigger, câu hỏi, KPI, lựa chọn và guardrail.
4. Chuẩn bị dữ liệu, định nghĩa metric và bối cảnh trước buổi thực hành.
5. Tổ chức phiên thực hành đa chức năng theo một quy trình nhất quán.
6. Áp dụng BI vào các quyết định về bán hàng, tồn kho, ngân sách, marketing, khách hàng và vận hành.
7. Ghi nhận hành động, người chịu trách nhiệm và kết quả cần đo.
8. Đánh giá mức độ tiếp nhận BI qua chất lượng quyết định và hành động, không chỉ qua lượt xem dashboard.

## 1. Thực hành BI phải bắt đầu từ quyết định

### 1.1. Phân biệt báo cáo, câu hỏi phân tích và quyết định

Ba khái niệm liên quan nhưng không giống nhau:

- **Báo cáo (report):** trình bày số liệu theo một cấu trúc và kỳ cập nhật.
- **Câu hỏi phân tích (analysis question):** điều người dùng cần hiểu từ dữ liệu.
- **Quyết định (business decision):** lựa chọn một hành động trong bối cảnh có mục tiêu, ràng buộc và hậu quả.

Ví dụ:

| Mức | Ví dụ |
|---|---|
| Báo cáo | Dashboard doanh thu theo khu vực |
| Câu hỏi phân tích | Khu vực nào đang hụt mục tiêu và mức hụt đến từ sản phẩm nào? |
| Quyết định | Chuyển ngân sách khuyến mại sang hai khu vực có cơ hội tăng trưởng, giữ nguyên khu vực đang thiếu hàng |

Một buổi thực hành chỉ dừng ở việc mở dashboard và đọc số liệu chưa tạo được năng lực ra quyết định. Người học cần giải thích số liệu có ý nghĩa gì, có những lựa chọn nào và vì sao chọn một phương án.

### 1.2. Một quyết định tốt có cấu trúc

Một quyết định kinh doanh thường có các thành phần:

1. **Trigger:** tín hiệu khiến nhóm cần xem xét.
2. **Decision owner:** người có quyền đưa ra lựa chọn.
3. **Decision deadline:** thời điểm cần quyết định.
4. **Question:** câu hỏi cần trả lời.
5. **Evidence:** dữ liệu và bối cảnh cần kiểm tra.
6. **Options:** các phương án có thể thực hiện.
7. **Constraints:** ngân sách, năng lực, chính sách, rủi ro.
8. **Decision:** phương án được chọn và lý do.
9. **Action owner:** người triển khai.
10. **Success measure:** cách xác định hành động có hiệu quả hay không.

BI cung cấp bằng chứng cho quyết định. Người có thẩm quyền và hiểu bối cảnh nghiệp vụ vẫn phải chịu trách nhiệm lựa chọn.

### 1.3. Tránh biến mọi buổi họp thành buổi đọc dashboard

Một phiên thực hành không cần đi qua mọi biểu đồ. Chỉ dùng phần dữ liệu liên quan tới quyết định đang xét.

Ví dụ, khi quyết định bổ sung hàng cho một cửa hàng, người học cần xem nhu cầu dự kiến, tồn khả dụng, hàng đang về, thời gian cung ứng và mức tồn an toàn. Họ không cần trình bày toàn bộ dashboard doanh thu nếu thông tin đó không làm thay đổi lựa chọn.

## 2. Lập danh mục quyết định thường gặp

### 2.1. Bắt đầu từ công việc lặp lại

Hãy phỏng vấn quản lý và nhân viên về các câu hỏi:

- Mỗi ngày, tuần hoặc tháng họ phải quyết định việc gì?
- Điều gì khiến họ phải xem số liệu?
- Họ thường dùng báo cáo nào?
- Khi thiếu dữ liệu, họ trì hoãn hoặc dựa vào kinh nghiệm ra sao?
- Quyết định nào có chi phí hoặc rủi ro lớn nếu sai?
- Ai có quyền quyết định và ai thực hiện?
- Khi nào cần kiểm tra lại kết quả?

Ghi nhận cả quyết định định kỳ và quyết định phát sinh do sự kiện bất thường.

### 2.2. Ví dụ danh mục quyết định

| Domain | Quyết định thường gặp | Trigger | Nhịp |
|---|---|---|---|
| Sales | Điều chỉnh dự báo và ưu tiên cơ hội bán hàng | Doanh thu hoặc pipeline lệch mục tiêu | Hằng tuần |
| Inventory | Bổ sung, điều chuyển hoặc giảm đặt hàng | Tồn kho thấp, tồn lâu hoặc nhu cầu tăng | Hằng ngày/hằng tuần |
| Finance | Điều tra chênh lệch ngân sách | Actual lệch budget hoặc forecast | Hằng tháng |
| Marketing | Tăng, giảm hoặc dừng ngân sách chiến dịch | CPA/ROAS lệch mục tiêu | Hằng tuần |
| Customer | Chọn nhóm khách hàng cần chăm sóc | Churn risk hoặc giảm tần suất mua | Hằng tuần |
| Operations | Ưu tiên xử lý điểm nghẽn SLA | Backlog hoặc thời gian xử lý tăng | Hằng ngày |
| Workforce | Điều chỉnh lịch và phân bổ nhân lực | Nhu cầu phục vụ lệch năng lực | Theo ca/tuần |

Đây là danh mục tham khảo. Mỗi tổ chức cần dùng đúng thuật ngữ, quyền quyết định và nhịp làm việc của mình.

### 2.3. Ưu tiên quyết định để thực hành

Có thể chấm từng quyết định theo bốn tiêu chí từ 1 đến 5:

- **Business impact:** tác động nếu quyết định đúng hoặc sai.
- **Frequency:** tần suất quyết định diễn ra.
- **Data readiness:** dữ liệu và metric đã đủ tin cậy chưa.
- **Actionability:** nhóm có quyền và nguồn lực để hành động không.

Priority score = Business impact × Frequency × Data readiness × Actionability.

Điểm số chỉ giúp xếp thứ tự thảo luận, không phải mô hình định lượng giá trị kinh tế. Một quyết định có tác động cao nhưng dữ liệu chưa sẵn sàng có thể cần ưu tiên cải thiện dữ liệu trước khi đưa vào chương trình thực hành.

### 2.4. Chọn một quyết định có phạm vi vừa đủ

Buổi đầu tiên nên chọn một quyết định:

- Có owner và người thực hiện rõ.
- Có trigger cụ thể.
- Có dữ liệu đủ dùng.
- Có ít nhất hai phương án có thể so sánh.
- Có thể theo dõi kết quả trong một khoảng thời gian hợp lý.
- Không phụ thuộc vào một thay đổi hệ thống lớn chưa được phê duyệt.

Tránh bắt đầu bằng một chủ đề quá rộng như “tăng trưởng doanh thu toàn công ty”. Có thể thu hẹp thành “chọn ba khu vực cần ưu tiên hỗ trợ trong tuần tới”.

## 3. Xây dựng decision brief

### 3.1. Decision brief là gì?

Decision brief là bản mô tả ngắn giúp người tham gia biết họ đang giải quyết quyết định nào, bằng chứng nào cần xem và kết quả buổi thực hành cần tạo ra.

Một decision brief nên đủ ngắn để đọc trước buổi họp nhưng đủ cụ thể để tránh tranh luận về phạm vi.

### 3.2. Mẫu decision brief

| Trường | Câu hỏi cần trả lời |
|---|---|
| Decision ID | Mã quyết định là gì? |
| Business domain | Thuộc Sales, Finance, Inventory hay domain nào? |
| Decision owner | Ai có quyền quyết định? |
| Action owner | Ai sẽ thực hiện? |
| Trigger | Sự kiện hoặc ngưỡng nào khiến cần quyết định? |
| Deadline | Khi nào cần chốt? |
| Business question | Câu hỏi chính là gì? |
| KPI/metrics | Chỉ số nào được dùng? |
| Scope | Thời gian, khu vực, sản phẩm, khách hàng nào? |
| Data source | Nguồn dữ liệu và thời điểm cập nhật? |
| Options | Các lựa chọn khả thi? |
| Constraints | Ngân sách, năng lực, chính sách hoặc rủi ro? |
| Success measure | Khi nào biết quyết định có hiệu quả? |
| Review date | Khi nào đánh giá lại? |

### 3.3. Mẫu YAML minh họa

~~~yaml
decision_id: INV-REPLENISH-014
domain: inventory
decision_name: Replenish store stock
decision_owner: Regional Inventory Manager
action_owner: Store Operations Lead
trigger:
  metric: days_of_cover
  condition: below_reorder_threshold
deadline: "Every weekday 10:00"
business_question: Which items should be replenished today?
scope:
  period: last_28_days
  level: store_sku
metrics:
  - units_sold
  - available_stock
  - inbound_quantity
  - lead_time_days
options:
  - transfer_from_nearby_store
  - place_supplier_order
  - defer_and_monitor
constraints:
  - supplier_minimum_order
  - storage_capacity
success_measure:
  - stockout_rate
  - excess_inventory
review_after_days: 14
~~~

Đây là cấu trúc minh họa. Các giá trị thật phải lấy từ hệ thống và quy trình đã được tổ chức phê duyệt.

### 3.4. Viết trigger có thể kiểm tra

Trigger nên mô tả điều kiện quan sát được:

- “Doanh thu thấp” còn mơ hồ.
- “Doanh thu thuần tuần này thấp hơn 90% kế hoạch sau khi điều chỉnh số ngày bán” rõ hơn.
- “Tồn kho thấp” còn mơ hồ.
- “Days of cover dưới lead time cộng safety buffer” có thể kiểm tra.
- “Chiến dịch kém” còn mơ hồ.
- “CPA cao hơn target trong ba ngày liên tiếp và conversion tracking đã được xác minh” rõ hơn.

Ngưỡng phải do owner nghiệp vụ thống nhất. Không tự đặt threshold rồi coi là chính sách.

## 4. Chuẩn bị dữ liệu và bằng chứng trước buổi thực hành

### 4.1. Xác định đúng grain

Grain cho biết mỗi dòng dữ liệu đại diện cho điều gì. Một buổi phân tích doanh thu có thể dùng:

- Order.
- Order line.
- Invoice line.
- Store-day.
- Product-week.

Nếu người học cộng các bảng có grain khác nhau mà không hiểu quan hệ, số liệu có thể bị nhân bản.

Trước buổi thực hành, ghi rõ:

- Grain của từng dataset.
- Khóa nghiệp vụ.
- Quan hệ giữa fact và dimension.
- Quy tắc loại trừ.
- Định nghĩa ngày ghi nhận.
- Currency và timezone.

### 4.2. Dùng metric đã được thống nhất

Mỗi KPI cần có:

- Tên và business definition.
- Công thức.
- Grain.
- Kỳ đo.
- Filter/include/exclude rules.
- Source of truth.
- Owner.
- Thời điểm cập nhật.
- Cảnh báo hoặc giới hạn diễn giải.

Ví dụ, Net Sales có thể khác nhau tùy cách ghi nhận chiết khấu, hoàn trả, thuế và ngày ghi nhận. Không so sánh hai dashboard chỉ vì cả hai đều có metric mang tên Net Sales.

### 4.3. Kiểm tra chất lượng trước khi đưa vào lớp

Người điều phối cần xác nhận:

- Batch đã đến đủ chưa?
- Watermark có đạt kỳ cần phân tích không?
- Có bản ghi trùng hoặc thiếu không?
- Tổng kiểm soát có khớp nguồn không?
- Các dimension có giá trị chưa ánh xạ không?
- KPI trọng yếu có trạng thái Certified/Preliminary không?
- Có thay đổi định nghĩa gần đây không?

Nếu dữ liệu chưa đạt, biến việc xác định giới hạn dữ liệu thành một phần của bài tập. Không yêu cầu người học đưa ra kết luận chắc chắn từ dữ liệu thiếu.

### 4.4. Chuẩn bị một trang bối cảnh

Decision brief nên kèm thông tin nền:

- Mục tiêu và kế hoạch hiện tại.
- Các sự kiện ảnh hưởng trong kỳ.
- Thay đổi giá, khuyến mại hoặc chính sách.
- Sự cố nguồn dữ liệu.
- Ràng buộc nguồn lực.
- Các quyết định đã thực hiện trước đó.

Bối cảnh giúp tránh kết luận sai từ một biểu đồ. Ví dụ doanh thu giảm có thể do số ngày bán ít hơn, cửa hàng tạm đóng, thiếu hàng hoặc thay đổi cách ghi nhận.

## 5. Vai trò trong phiên thực hành

### 5.1. Các vai trò cần có

| Vai trò | Trách nhiệm |
|---|---|
| Facilitator | Giữ mục tiêu, thời gian và trình tự phân tích |
| Decision owner | Chốt lựa chọn và giải thích lý do |
| Data/BI analyst | Trình bày bằng chứng, kiểm tra metric và giới hạn |
| Data steward/SME | Giải thích nguồn, định nghĩa và chất lượng |
| Action owner | Nhận việc triển khai sau quyết định |
| Participants | Đặt câu hỏi, đưa ra lựa chọn và phản biện |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng decision owner và action owner vẫn phải được ghi nhận riêng khi quyền quyết định và quyền thực thi khác nhau.

### 5.2. Phân biệt người phân tích với người quyết định

Analyst có trách nhiệm:

- Chọn cách phân tích phù hợp.
- Trình bày giả định và bằng chứng.
- Nêu các cách giải thích khác nhau.
- Chỉ ra điều chưa biết.
- Đưa ra lựa chọn và trade-off có căn cứ.

Decision owner có trách nhiệm:

- Cân nhắc mục tiêu và ràng buộc.
- Chọn phương án.
- Chấp nhận rủi ro trong thẩm quyền.
- Phân công hành động.
- Chịu trách nhiệm về quyết định.

BI hỗ trợ quyết định; không biến người phân tích thành người có quyền phê duyệt ngân sách hoặc chính sách.

## 6. Quy trình một phiên thực hành 75 phút

### 6.1. Trước phiên

Gửi trước cho người tham gia:

- Decision brief.
- Link dashboard hoặc workbook.
- Metric definitions.
- Kỳ dữ liệu và trạng thái freshness.
- Mục tiêu và ràng buộc.
- Những gì cần chuẩn bị.

Người tham gia cần biết họ sẽ ra quyết định gì, không chỉ biết tên dashboard.

### 6.2. Agenda mẫu

| Thời lượng | Hoạt động | Đầu ra |
|---|---|---|
| 0–5 phút | Nhắc quyết định và deadline | Cùng hiểu phạm vi |
| 5–12 phút | Xác nhận metric, nguồn và chất lượng | Thống nhất độ tin cậy |
| 12–25 phút | Đọc tín hiệu và so sánh với baseline/target | Xác định khoảng cách |
| 25–40 phút | Drill-down và tìm driver | Danh sách nguyên nhân khả dĩ |
| 40–55 phút | So sánh các phương án và trade-off | Shortlist lựa chọn |
| 55–65 phút | Decision owner chốt phương án | Decision record |
| 65–72 phút | Giao hành động và success measure | Action register |
| 72–75 phút | Nhắc ngày review và kênh cập nhật | Cam kết theo dõi |

Có thể thay đổi thời lượng theo độ phức tạp. Một quyết định khẩn cấp có thể cần phiên ngắn hơn; quyết định đầu tư lớn có thể cần nhiều vòng phân tích và phê duyệt.

### 6.3. Facilitator dùng câu hỏi dẫn dắt

- Chỉ số nào thực sự vượt ngưỡng?
- So với baseline hoặc kế hoạch nào?
- Phần thay đổi đến từ volume, price, mix hay timing?
- Có phân đoạn nào đang che khuất xu hướng tổng?
- Dữ liệu đã đủ mới và đủ đầy đủ chưa?
- Có giả thuyết nào khác giải thích hiện tượng?
- Phương án nào có thể thực hiện trong thẩm quyền?
- Nếu chọn phương án này, rủi ro và chi phí là gì?
- Chúng ta sẽ đo điều gì để biết quyết định có hiệu quả?

Không gợi ý đáp án quá sớm. Để người học tự đọc, kiểm tra và bảo vệ lập luận.

## 7. Thực hành quyết định về bán hàng

### 7.1. Tình huống: ưu tiên khu vực cần hỗ trợ

**Trigger:** doanh thu tuần thấp hơn kế hoạch tại một số khu vực.

**Câu hỏi:** khu vực nào cần hỗ trợ và hành động nào có khả năng cải thiện kết quả trong tuần tới?

**Dữ liệu cần xem:**

- Net Sales theo tuần, khu vực, cửa hàng và sản phẩm.
- Target và forecast.
- Số ngày bán và giờ hoạt động.
- Units sold, average selling price và discount.
- Pipeline hoặc đơn hàng chưa hoàn tất.
- Stock availability và out-of-stock rate.
- Salesperson coverage nếu được phép sử dụng.

### 7.2. Trình tự phân tích

1. So sánh actual với target và cùng kỳ.
2. Chuẩn hóa số ngày bán và phạm vi cửa hàng.
3. Phân rã chênh lệch theo khu vực, sản phẩm và cửa hàng.
4. Kiểm tra volume, price, mix và discount.
5. Kiểm tra tồn kho để xác định có phải thiếu hàng.
6. Kiểm tra pipeline và khả năng chuyển đổi.
7. So sánh phương án hỗ trợ.

Không kết luận khu vực có nhân viên bán hàng kém chỉ từ doanh thu thấp. Kết quả có thể bị ảnh hưởng bởi hàng hóa, traffic, giá, ngày hoạt động hoặc phân bổ khách hàng.

### 7.3. Các phương án có thể cân nhắc

- Điều chuyển hàng tới khu vực thiếu hàng.
- Tăng hỗ trợ bán hàng hoặc đào tạo.
- Điều chỉnh chương trình khuyến mại trong giới hạn được duyệt.
- Ưu tiên cơ hội pipeline có xác suất cao.
- Giữ nguyên kế hoạch và theo dõi thêm nếu dữ liệu chưa đủ.

### 7.4. Đầu ra của buổi thực hành

Decision record nên ghi:

- Khu vực được ưu tiên.
- Bằng chứng và nguyên nhân khả dĩ.
- Hành động, ngân sách và người thực hiện.
- Kết quả mong đợi.
- KPI theo dõi: Net Sales, conversion, units sold, stockout.
- Ngày xem lại.

## 8. Thực hành quyết định về tồn kho

### 8.1. Tình huống: bổ sung hay điều chuyển hàng?

**Trigger:** một SKU có days of cover thấp hơn ngưỡng trong khi nhu cầu dự kiến tăng.

**Câu hỏi:** nên đặt hàng nhà cung cấp, điều chuyển từ cửa hàng khác hay chờ thêm dữ liệu?

**Dữ liệu cần xem:**

- On-hand stock.
- Available-to-promise.
- Reserved quantity.
- Inbound purchase orders.
- Units sold theo ngày/tuần.
- Forecast demand.
- Lead time.
- Safety stock.
- Supplier minimum order quantity.
- Shelf life hoặc capacity nếu có.

### 8.2. Trình tự phân tích

1. Xác minh tồn khả dụng, không chỉ on-hand.
2. Kiểm tra hàng đang về và ngày dự kiến nhận.
3. Xem tốc độ bán theo mùa vụ và sự kiện.
4. Tính days of cover theo công thức đã thống nhất.
5. So sánh lead time, safety stock và mức đặt hàng tối thiểu.
6. Kiểm tra cửa hàng lân cận có hàng dư hay không.
7. Ước lượng chi phí thiếu hàng so với chi phí tồn dư.

Ví dụ:

- Tồn khả dụng: 120 đơn vị.
- Nhu cầu dự kiến: 30 đơn vị/ngày.
- Hàng đang về: 60 đơn vị sau 3 ngày.

Days of cover hiện tại = 120 / 30 = 4 ngày. Nếu lead time bổ sung là 7 ngày, rủi ro thiếu hàng có thể xuất hiện trước khi lô mới tới. Tuy nhiên, quyết định còn phụ thuộc lịch nhận hàng, forecast, hàng đang về và khả năng điều chuyển.

### 8.3. Các phương án

- Điều chuyển từ cửa hàng có tồn dư.
- Đặt đơn bổ sung theo MOQ và lead time.
- Ưu tiên phân bổ cho cửa hàng có nhu cầu cao.
- Điều chỉnh chương trình bán nếu nguồn cung không đủ.
- Theo dõi thêm nếu dữ liệu bán hàng có bất thường.

### 8.4. Success measure

Theo dõi:

- Stockout rate.
- Fill rate.
- Days of cover.
- Excess inventory.
- Inventory turnover.
- Waste/expiry nếu có.

Không chỉ đo doanh số sau bổ sung. Một quyết định tốt phải cân bằng khả năng phục vụ, vốn tồn kho và chi phí.

## 9. Thực hành quyết định về ngân sách và tài chính

### 9.1. Tình huống: xử lý chênh lệch ngân sách

**Trigger:** Actual expense vượt budget hoặc forecast tại một cost center.

**Câu hỏi:** chênh lệch do timing, volume, price, phân loại hay vượt chi thực sự? Có cần điều chỉnh forecast hoặc hành động kiểm soát?

**Dữ liệu cần xem:**

- Budget, actual và latest forecast.
- Cost center và account.
- Purchase order và invoice.
- Accrual và committed spend.
- Kỳ ghi nhận và ngày thanh toán.
- Headcount hoặc driver vận hành.
- Kế hoạch đã phê duyệt và thay đổi gần đây.

### 9.2. Trình tự phân tích

1. Xác nhận budget version và kỳ tài chính.
2. Kiểm tra actual đã đủ dữ liệu và đúng account chưa.
3. Phân rã variance theo cost center/account.
4. Phân biệt timing variance với permanent variance.
5. Kiểm tra khoản đã cam kết nhưng chưa ghi nhận.
6. Xác định nguyên nhân có thể kiểm soát.
7. So sánh phương án tiết giảm, điều chuyển hoặc forecast lại.

Ví dụ:

- Budget tháng: 500 triệu VND.
- Actual đã ghi nhận: 470 triệu VND.
- Committed spend chưa ghi nhận: 50 triệu VND.

So với budget, actual hiện thấp hơn 30 triệu, nhưng nếu tính cả committed spend thì mức dự kiến là 520 triệu, cao hơn budget 20 triệu. Chỉ nhìn actual có thể tạo cảm giác còn ngân sách trong khi nghĩa vụ chi đã phát sinh.

### 9.3. Các phương án

- Giữ nguyên budget và yêu cầu giải trình.
- Điều chỉnh forecast theo committed spend.
- Hoãn khoản chi chưa cấp thiết.
- Điều chuyển ngân sách theo quy trình phê duyệt.
- Cập nhật giả định nếu hoạt động kinh doanh thay đổi.

BI không tự phê duyệt khoản chi hoặc thay đổi ngân sách. Quyền quyết định thuộc người có thẩm quyền tài chính.

## 10. Thực hành quyết định về marketing

### 10.1. Tình huống: tăng, giảm hay dừng chiến dịch?

**Trigger:** CPA vượt target hoặc ROAS giảm trong nhiều kỳ liên tiếp.

**Câu hỏi:** hiệu quả giảm do chi phí, chất lượng traffic, conversion tracking, mix kênh hay độ trễ ghi nhận?

**Dữ liệu cần xem:**

- Spend.
- Impressions, reach và clicks.
- Sessions và conversions.
- CPA, ROAS và revenue attribution.
- Campaign, channel, audience và creative.
- Attribution window và conversion lag.
- Margin hoặc contribution profit nếu có.

### 10.2. Trình tự phân tích

1. Xác nhận tracking và attribution hoạt động.
2. Kiểm tra dữ liệu đã đủ độ trễ chuyển đổi chưa.
3. So sánh campaign theo cùng attribution window.
4. Phân tách channel, audience và creative.
5. So sánh CPA/ROAS với target và biên lợi nhuận.
6. Kiểm tra chất lượng đơn hàng và tỷ lệ hủy/hoàn.
7. Đề xuất thử nghiệm có giới hạn trước khi thay đổi lớn.

ROAS cao không nhất thiết đồng nghĩa chiến dịch có lợi nhuận. Cần xét margin, chi phí phục vụ, hoàn trả và cách phân bổ doanh thu.

### 10.3. Các phương án

- Tăng ngân sách cho nhóm có hiệu quả và đủ năng lực mở rộng.
- Giảm ngân sách nhóm vượt ngưỡng chi phí.
- Dừng creative hoặc audience có hiệu quả thấp.
- Thử nghiệm A/B có thiết kế phù hợp.
- Sửa tracking trước khi đưa ra quyết định ngân sách.

Không kết luận chiến dịch tạo ra doanh thu tăng chỉ từ tương quan trước/sau. Cần cân nhắc mùa vụ, kênh khác và thiết kế đo lường.

## 11. Thực hành quyết định về khách hàng

### 11.1. Tình huống: chọn nhóm cần chăm sóc

**Trigger:** nhóm khách hàng giảm tần suất mua hoặc có chỉ báo rời bỏ.

**Câu hỏi:** nhóm nào cần chăm sóc trước, hành động nào phù hợp và có thể đo hiệu quả ra sao?

**Dữ liệu cần xem:**

- Recency, frequency và monetary value.
- Lịch sử mua, trả hàng và tương tác.
- Product/category affinity.
- Support tickets hoặc trải nghiệm dịch vụ.
- Churn score nếu mô hình đã được kiểm định.
- Eligibility và consent theo chính sách.

### 11.2. Trình tự phân tích

1. Xác nhận định nghĩa active, churn và kỳ quan sát.
2. Phân nhóm theo giá trị, hành vi và thời gian không mua.
3. Kiểm tra độ mới và tính đầy đủ của dữ liệu.
4. Xem nguyên nhân rời bỏ có thể quan sát.
5. Đánh giá chi phí và khả năng phục vụ.
6. Chọn nhóm ưu tiên và thông điệp phù hợp.
7. Thiết kế nhóm so sánh nếu cần đo uplift.

Churn score là tín hiệu xác suất, không phải kết luận chắc chắn về ý định của từng người. Chỉ sử dụng dữ liệu cá nhân trong phạm vi mục đích, quyền truy cập và chính sách được duyệt.

### 11.3. Success measure

- Retention rate.
- Repeat purchase rate.
- Reactivation rate.
- Incremental margin.
- Cost per retained customer.
- Complaint hoặc opt-out rate.

Nếu có thể, dùng nhóm holdout hoặc phương pháp thử nghiệm phù hợp để phân biệt tác động của chương trình với xu hướng tự nhiên.

## 12. Thực hành quyết định về vận hành và nhân lực

### 12.1. Tình huống: xử lý backlog hoặc SLA trượt

**Trigger:** backlog tăng hoặc tỷ lệ xử lý đúng hạn giảm.

**Câu hỏi:** cần điều phối nhân lực, thay đổi thứ tự ưu tiên hay xử lý một điểm nghẽn quy trình?

**Dữ liệu cần xem:**

- Ticket/case volume.
- Arrival rate và completion rate.
- Backlog theo tuổi.
- Processing time và waiting time.
- SLA attainment.
- Shift coverage và skill mix.
- Reopen rate và quality score.

### 12.2. Trình tự phân tích

1. Kiểm tra định nghĩa SLA và thời điểm bắt đầu/dừng đồng hồ.
2. Xem backlog theo tuổi và mức độ ưu tiên.
3. Phân biệt arrival rate với completion rate.
4. Tìm bước xử lý có queue time cao.
5. So sánh năng lực theo ca và kỹ năng.
6. Xác định việc nào có thể tự động hóa hoặc chuyển tuyến.
7. Đánh giá ảnh hưởng tới chất lượng nếu tăng tốc xử lý.

### 12.3. Các phương án

- Điều chuyển nhân lực theo ca.
- Ưu tiên case theo severity hoặc customer impact.
- Điều chỉnh lịch làm việc trong giới hạn chính sách.
- Xử lý điểm nghẽn hệ thống.
- Thay đổi quy trình hoặc bổ sung hướng dẫn.
- Theo dõi thêm nếu volume tăng chỉ là đột biến ngắn hạn.

Không dùng số lượng case đã đóng làm thước đo duy nhất. Cần theo dõi chất lượng, reopen và mức độ hài lòng để tránh chạy theo sản lượng.

## 13. So sánh phương án và tránh lỗi suy luận

### 13.1. So sánh bằng cùng một bộ tiêu chí

Khi có nhiều lựa chọn, dùng ma trận:

| Tiêu chí | Phương án A | Phương án B | Phương án C |
|---|---|---|---|
| Expected benefit | Ước lượng tác động | Ước lượng tác động | Ước lượng tác động |
| Cost | Chi phí triển khai | Chi phí triển khai | Chi phí triển khai |
| Time to impact | Thời gian thấy kết quả | Thời gian thấy kết quả | Thời gian thấy kết quả |
| Operational risk | Rủi ro vận hành | Rủi ro vận hành | Rủi ro vận hành |
| Reversibility | Có thể hoàn tác? | Có thể hoàn tác? | Có thể hoàn tác? |
| Evidence strength | Mức độ chắc chắn | Mức độ chắc chắn | Mức độ chắc chắn |

Dùng thang điểm hoặc mô tả định tính đã thống nhất. Không cộng các tiêu chí khác đơn vị thành một điểm tổng nếu chưa có trọng số hợp lý.

### 13.2. Phân biệt tương quan và nguyên nhân

Nếu doanh thu tăng sau khi chạy khuyến mại, chưa thể kết luận toàn bộ mức tăng do khuyến mại. Có thể có mùa vụ, thay đổi giá, mở cửa hàng mới hoặc đối thủ hết hàng.

Hãy hỏi:

- Có nhóm so sánh không?
- Có thay đổi nào khác xảy ra cùng lúc?
- Xu hướng trước đó ra sao?
- Có thể đo theo khu vực/nhóm khách hàng tương đồng không?
- Cần thử nghiệm hay thêm dữ liệu trước khi kết luận không?

### 13.3. Cẩn thận với tỷ lệ và mẫu số

Một tỷ lệ có thể tăng chỉ vì mẫu số giảm. Ví dụ conversion rate tăng nhưng số conversion tuyệt đối giảm do traffic giảm mạnh.

Luôn xem cả:

- Numerator.
- Denominator.
- Rate.
- Volume.
- Segment.
- Time period.

### 13.4. Kiểm tra Simpson's paradox và hiệu ứng mix

Tổng thể có thể tăng trong khi từng nhóm chính đều giảm, hoặc ngược lại, do tỷ trọng các nhóm thay đổi. Khi kết quả tổng khác xu hướng phân đoạn, kiểm tra mix, trọng số và thành phần dữ liệu trước khi kết luận.

### 13.5. Ghi rõ điều chưa biết

Một kết luận có thể có ba mức:

- **Đã xác nhận:** dữ liệu và quy tắc đủ để xác nhận.
- **Có bằng chứng hỗ trợ:** phù hợp với dữ liệu nhưng còn giả định.
- **Chưa đủ bằng chứng:** cần thêm dữ liệu hoặc thử nghiệm.

Cách diễn đạt này giúp decision owner hiểu mức độ chắc chắn thay vì coi mọi insight như sự thật tuyệt đối.

## 14. Chuyển quyết định thành hành động và theo dõi

### 14.1. Decision record

Mỗi quyết định quan trọng cần ghi:

- Decision ID.
- Ngày và bối cảnh.
- Decision owner.
- Câu hỏi.
- Bằng chứng và nguồn.
- Các lựa chọn đã xem xét.
- Lựa chọn được chốt.
- Lý do và rủi ro chấp nhận.
- Người phê duyệt nếu cần.
- Ngày review.

### 14.2. Action register

| Trường | Nội dung |
|---|---|
| Action ID | Mã hành động |
| Decision ID | Quyết định liên quan |
| Action | Việc cần làm |
| Owner | Người chịu trách nhiệm |
| Due date | Hạn hoàn thành |
| Expected outcome | Kết quả mong đợi |
| KPI | Chỉ số theo dõi |
| Baseline | Mức trước hành động |
| Target | Mức kỳ vọng |
| Status | Not started / In progress / Done / Blocked |
| Actual result | Kết quả thực tế |
| Review date | Ngày đánh giá |

Không kết thúc phiên thực hành khi mới có insight. Cần ghi rõ ai làm gì, trước khi nào và sẽ đo kết quả bằng chỉ số nào.

### 14.3. Đánh giá sau hành động

Sau thời gian phù hợp:

1. Kiểm tra hành động đã hoàn thành chưa.
2. Xác nhận dữ liệu sau hành động đã cập nhật.
3. So sánh actual với baseline và target.
4. Xem các yếu tố khác có ảnh hưởng không.
5. Ghi nhận điều học được.
6. Quyết định duy trì, mở rộng, điều chỉnh hay dừng hành động.

Không mặc định kết quả tốt sau hành động là do hành động đó. Ghi rõ mức độ tin cậy của đánh giá.

## 15. Tổ chức chương trình thực hành và đo adoption

### 15.1. Bắt đầu bằng pilot

Chọn một domain và một quyết định có tần suất đủ cao để quan sát:

- Sales: ưu tiên khu vực cần hỗ trợ.
- Inventory: bổ sung hàng.
- Finance: xử lý variance.
- Operations: giảm backlog.

Chạy pilot trong vài chu kỳ quyết định. Ghi lại thời gian chuẩn bị, số liệu bị tranh cãi, thời gian ra quyết định, hành động hoàn thành và kết quả sau đó.

### 15.2. Học theo vai trò

| Nhóm | Năng lực cần thực hành |
|---|---|
| Executive | Đọc KPI, nhận diện trade-off và chốt ưu tiên |
| Manager | Drill-down, tìm driver và phân bổ nguồn lực |
| Analyst | Kiểm tra metric, phân tích phân đoạn và nêu giới hạn |
| Frontline user | Nhận diện trigger và thực hiện hành động theo quy trình |
| Data/BI team | Đảm bảo dữ liệu, định nghĩa, freshness và khả năng truy cập |

Không cần dạy mọi người cùng một bộ thao tác. Hãy dạy đúng phần họ cần để thực hiện vai trò trong quyết định.

### 15.3. Nhịp thực hành

Một chương trình có thể tổ chức:

- Hằng ngày: review tín hiệu vận hành và exception.
- Hằng tuần: decision review của Sales, Inventory hoặc Marketing.
- Hằng tháng: budget/forecast review và chất lượng KPI.
- Hằng quý: review chiến lược, hiệu quả danh mục dashboard và nhu cầu dữ liệu.

Tần suất phải theo nhịp quyết định thực tế. Không tạo cuộc họp mới nếu có thể lồng phiên thực hành vào cuộc họp nghiệp vụ hiện hữu.

### 15.4. Đo adoption bằng hành vi và kết quả

Một số chỉ số:

| Chỉ số | Cách đo | Điều cần hiểu |
|---|---|---|
| Decision session coverage | Số quyết định trọng yếu có dùng dữ liệu chuẩn / Tổng quyết định được chọn | BI có tham gia đúng điểm quyết định không? |
| Repeat usage | Số người dùng quay lại dùng báo cáo trong các chu kỳ liên tiếp | Có hình thành thói quen không? |
| Time to decision | Thời gian từ trigger tới khi chốt quyết định | Có giảm thời gian tìm và đối soát dữ liệu không? |
| Action completion | Hành động hoàn thành đúng hạn / Tổng hành động đến hạn | Insight có chuyển thành việc làm không? |
| Metric comprehension | Tỷ lệ người dùng giải thích đúng KPI và phạm vi | Người dùng có hiểu đúng số liệu không? |
| Decision review rate | Quyết định được xem lại theo lịch / Tổng quyết định cần review | Có học từ kết quả thực tế không? |
| Business outcome | Thay đổi KPI kết quả sau hành động | Có cải thiện mục tiêu kinh doanh không? |

Không dùng lượt xem dashboard làm chỉ số adoption duy nhất. Lượt xem cao có thể chỉ phản ánh dashboard được mở trong cuộc họp nhưng không được dùng để hành động.

### 15.5. Kết hợp định lượng và phản hồi

Bổ sung phỏng vấn ngắn:

- Dashboard nào được dùng trong quyết định nào?
- Số liệu nào người dùng chưa tin?
- Có metric nào khó hiểu?
- Người dùng có biết khi nào dữ liệu chưa mới không?
- Quyết định nào vẫn phải đối soát thủ công?
- Hành động nào bị chậm vì thiếu quyền hoặc thiếu owner?

Phản hồi giúp giải thích vì sao adoption tăng hoặc giảm.

## 16. Mẫu tài liệu sử dụng trong buổi thực hành

### 16.1. Mẫu agenda

~~~text
Decision:
Decision owner:
Facilitator:
Date:
Deadline:

1. Trigger and decision question
2. KPI definitions and data quality
3. Baseline, target and variance
4. Segment and driver analysis
5. Alternative options and constraints
6. Decision and rationale
7. Actions, owners and due dates
8. Success measures and review date
~~~

### 16.2. Mẫu decision record

~~~yaml
decision_id: SALES-REGION-021
decision_date: "2026-12-15"
decision_owner: Sales Director
question: Which regions should receive additional support next week?
evidence:
  - net_sales_vs_target
  - stock_availability
  - pipeline_coverage
options_considered:
  - additional_sales_coaching
  - inventory_transfer
  - targeted_promotion
decision: inventory_transfer
rationale: Two regions have demand but insufficient available stock.
assumptions:
  - stock_snapshot_is_complete
  - transfer_arrives_before_weekend
risks:
  - donor_store_stock_cover_may_fall
review_date: "2026-12-29"
~~~

Đây là dữ liệu mẫu để minh họa cấu trúc. Không xem nội dung này là khuyến nghị cho một doanh nghiệp cụ thể.

### 16.3. Mẫu action register

~~~text
Action ID | Decision ID | Action | Owner | Due date | KPI | Baseline | Target | Status | Actual
ACT-001 | SALES-REGION-021 | Transfer 80 units | Inventory Lead | 2026-12-18 | Stockout rate | 7.0% | <4.0% | In progress |
ACT-002 | SALES-REGION-021 | Review regional pipeline | Sales Manager | 2026-12-19 | Pipeline coverage | 1.8x | 2.2x | Not started |
~~~

Mẫu cần được điều chỉnh theo hệ thống theo dõi công việc của tổ chức. Không nhất thiết duy trì action register trong dashboard nếu công cụ quản lý công việc đã có nguồn chuẩn.

## 17. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| Người học chỉ xem biểu đồ | Không có quyết định và đầu ra cụ thể | Bắt đầu bằng decision brief |
| Buổi họp kéo dài nhưng không chốt | Thiếu decision owner hoặc deadline | Chỉ định người quyết định và thời điểm chốt |
| Tranh cãi số liệu | Metric, grain hoặc source chưa thống nhất | Xác nhận định nghĩa và đối soát trước phiên |
| Chọn nguyên nhân quá sớm | Chỉ nhìn một KPI tổng | Drill-down và kiểm tra giả thuyết khác |
| Đưa ra hành động không khả thi | Không xét quyền, ngân sách và năng lực | Ghi constraints và action owner |
| Không biết hành động có hiệu quả | Không có baseline, target hoặc review date | Ghi success measure ngay khi quyết định |
| Adoption chỉ tăng lượt xem | Đo vanity metric | Theo dõi quyết định, hành động và repeat usage |
| Analyst bị yêu cầu tự phê duyệt | Nhầm vai trò phân tích với quyền quyết định | Làm rõ decision owner |
| Dùng score dự báo như sự thật | Không hiểu xác suất và giới hạn mô hình | Nêu confidence, kiểm tra và theo dõi kết quả |
| Kết luận nhân quả từ tương quan | Không có nhóm so sánh hoặc kiểm soát yếu tố khác | Dùng thử nghiệm hoặc diễn đạt mức bằng chứng |
| Chỉ đo doanh thu | Bỏ qua margin, tồn kho hoặc chất lượng | Dùng KPI cân bằng và guardrail |
| Không quay lại review | Phiên thực hành không gắn với lịch vận hành | Tạo action register và nhắc review theo chu kỳ |

## 18. Checklist tổ chức phiên thực hành theo quyết định

### 18.1. Trước phiên

- [ ] Quyết định và trigger được mô tả rõ.
- [ ] Decision owner và action owner đã xác nhận.
- [ ] Có deadline và phạm vi.
- [ ] KPI có định nghĩa và owner.
- [ ] Data source, grain và watermark được xác nhận.
- [ ] Chất lượng dữ liệu và giới hạn được ghi rõ.
- [ ] Có baseline, target và bối cảnh.
- [ ] Người tham gia nhận trước decision brief.

### 18.2. Trong phiên

- [ ] Xác nhận câu hỏi trước khi mở dashboard.
- [ ] Kiểm tra dữ liệu và metric.
- [ ] So sánh với baseline/target.
- [ ] Phân tích phân đoạn và driver.
- [ ] Nêu giả thuyết và mức độ bằng chứng.
- [ ] So sánh ít nhất các phương án khả thi.
- [ ] Decision owner chốt lựa chọn và lý do.
- [ ] Ghi rủi ro và giả định.

### 18.3. Sau phiên

- [ ] Có decision record.
- [ ] Mỗi action có owner và due date.
- [ ] Có success measure và baseline.
- [ ] Có review date.
- [ ] Thông báo cho nhóm thực hiện.
- [ ] Cập nhật trạng thái hành động.
- [ ] Đánh giá kết quả và ghi bài học.
- [ ] Phản hồi được chuyển thành cải tiến report/metric nếu cần.

## 19. Bài tập thực hành

Một chuỗi bán lẻ tổ chức chương trình thực hành BI cho ba nhóm Sales, Inventory và Finance. Dashboard đã có doanh thu, tồn kho, đơn hàng và ngân sách; người dùng thường mở dashboard trong họp nhưng ít ghi lại quyết định hoặc theo dõi hành động.

Hãy dùng tình huống chung này cho các bài sau. Số liệu cụ thể trong từng bài là giả định độc lập.

### Bài 1 — Chuyển yêu cầu report thành quyết định

Người quản lý yêu cầu “làm dashboard doanh thu chi tiết hơn”. Hãy đặt câu hỏi để xác định quyết định thực sự cần hỗ trợ và viết decision brief tối thiểu.

### Bài 2 — Ưu tiên danh mục quyết định

Chọn ba quyết định thường gặp của Sales, Inventory và Finance. Chấm điểm impact, frequency, data readiness và actionability từ 1 đến 5. Giải thích quyết định nào nên làm pilot trước.

### Bài 3 — Thực hành quyết định bán hàng

Một khu vực có Net Sales thấp hơn target 12%, nhưng số ngày bán trong kỳ ít hơn kế hoạch hai ngày và stockout rate tăng. Hãy nêu các bước phân tích trước khi quyết định tăng khuyến mại hay điều chuyển hàng.

### Bài 4 — Thực hành quyết định tồn kho

Một SKU có tồn khả dụng 120 đơn vị, nhu cầu dự kiến 30 đơn vị/ngày, hàng đang về 60 đơn vị sau ba ngày và lead time đặt hàng mới là bảy ngày. Hãy tính days of cover hiện tại và so sánh các lựa chọn điều chuyển, đặt hàng hoặc theo dõi.

### Bài 5 — Thực hành quyết định ngân sách

Budget tháng là 500 triệu VND, actual là 470 triệu VND và committed spend chưa ghi nhận là 50 triệu VND. Tính mức dự kiến sau committed spend và nêu câu hỏi cần xác minh trước khi đề xuất cắt chi.

### Bài 6 — Điều phối phiên 75 phút

Thiết kế agenda cho buổi review marketing có CPA vượt target. Chỉ định facilitator, decision owner, analyst và action owner; nêu đầu ra cuối buổi.

### Bài 7 — Thiết kế action register

Từ một quyết định điều chuyển hàng, tạo ít nhất ba action có owner, due date, KPI, baseline, target và review date.

### Bài 8 — Đo adoption

Đề xuất sáu chỉ số adoption cho chương trình thực hành. Phân biệt chỉ số sử dụng, chất lượng quyết định, hoàn thành hành động và kết quả kinh doanh.

## 20. Gợi ý tự đối chiếu

### Bài 1

Hỏi:

- Doanh thu chi tiết hơn sẽ giúp quyết định điều gì?
- Ai là người quyết định?
- Quyết định diễn ra khi nào?
- Trigger là gì?
- Cần phân tích theo khu vực, sản phẩm hay cửa hàng?
- Phương án nào có thể thực hiện?
- Kết quả nào sẽ được dùng để đánh giá?

Ví dụ decision brief: “Sales Director chọn tối đa ba khu vực cần hỗ trợ trong tuần tới khi Net Sales thấp hơn 90% target đã chuẩn hóa theo ngày bán; so sánh stock availability, pipeline và discount; chốt hành động trước 16:00 thứ Sáu.”

### Bài 2

Một cách chấm minh họa:

| Quyết định | Impact | Frequency | Data readiness | Actionability | Điểm |
|---|---:|---:|---:|---:|---:|
| Ưu tiên khu vực bán hàng | 4 | 5 | 4 | 4 | 320 |
| Bổ sung tồn kho | 5 | 5 | 3 | 4 | 300 |
| Điều tra budget variance | 4 | 3 | 5 | 4 | 240 |

Điểm lần lượt bằng tích bốn tiêu chí. Pilot nên cân nhắc thêm thời gian tạo tác động và khả năng đo kết quả. Bổ sung tồn kho có thể quan trọng hơn dù data readiness thấp hơn nếu đây là rủi ro thiếu hàng trọng yếu.

### Bài 3

- Chuẩn hóa doanh thu theo số ngày bán thực tế.
- Kiểm tra target có được điều chỉnh theo lịch hoạt động không.
- Xác minh stockout theo SKU và cửa hàng.
- Phân rã doanh thu theo volume, price, mix và discount.
- Kiểm tra pipeline và nhu cầu dự kiến.
- So sánh điều chuyển hàng với khuyến mại.
- Đánh giá margin và khả năng cung ứng trước khi quyết định.

Không kết luận doanh thu thấp do thiếu khuyến mại khi hàng hóa đang không sẵn có.

### Bài 4

Days of cover hiện tại = 120 / 30 = 4 ngày.

Nếu hàng đang về 60 đơn vị sau ba ngày và nhu cầu ổn định, lượng hàng này có thể bổ sung trước khi tồn hiện tại hết, nhưng cần kiểm tra thời điểm nhận thực tế, safety stock, nhu cầu biến động và lượng đã đặt khác.

- Điều chuyển phù hợp nếu cửa hàng khác có hàng dư và vận chuyển kịp.
- Đặt hàng mới phù hợp nếu thiếu hụt kéo dài và MOQ/lead time đáp ứng.
- Theo dõi chỉ phù hợp nếu forecast hoặc nguồn cung sắp tới đủ chắc chắn và rủi ro thiếu hàng chấp nhận được.

### Bài 5

Dự kiến chi = 470 + 50 = 520 triệu VND.

Variance dự kiến so với budget = 520 − 500 = 20 triệu VND vượt budget.

Cần xác minh committed spend có thực sự ràng buộc không, có trùng với actual không, khoản nào thuộc kỳ, có accrual hoặc PO bị hủy không, và có thay đổi phạm vi hoạt động đã được duyệt không. Không cắt chi chỉ dựa trên tổng số trước khi hiểu nguyên nhân.

### Bài 6

Agenda có thể theo 75 phút:

- 0–5: mục tiêu, owner và deadline.
- 5–12: xác nhận attribution, conversion lag và tracking.
- 12–25: so sánh CPA/ROAS với target.
- 25–40: phân tích channel, audience và creative.
- 40–55: so sánh tăng/giảm/dừng/thử nghiệm.
- 55–65: decision owner chốt.
- 65–72: giao action và KPI.
- 72–75: xác nhận review date.

Decision owner có thể là Marketing Director; analyst trình bày dữ liệu; campaign manager nhận hành động; facilitator điều phối.

### Bài 7

Ví dụ:

| Action | Owner | Due date | KPI | Baseline | Target | Review |
|---|---|---|---|---|---|---|
| Xác nhận tồn kho tại cửa hàng nguồn và cửa hàng nhận | Inventory Analyst | Ngày 1 | Stock accuracy | 96% | ≥99% | Ngày 3 |
| Điều chuyển 80 đơn vị | Regional Inventory Lead | Ngày 2 | Stockout rate | 7% | <4% | Ngày 14 |
| Theo dõi cửa hàng nhận hàng | Store Manager | Ngày 4 | Fill rate | 91% | ≥97% | Ngày 14 |

Mốc và target là giả định để minh họa. Cần xác nhận năng lực, dữ liệu baseline và chính sách vận hành trước khi áp dụng.

### Bài 8

Ví dụ sáu chỉ số:

1. Repeat usage: tỷ lệ người dùng quay lại trong các chu kỳ quyết định.
2. Decision session coverage: tỷ lệ quyết định trọng yếu có dùng dữ liệu chuẩn.
3. Metric comprehension: tỷ lệ người dùng giải thích đúng KPI.
4. Time to decision: thời gian từ trigger đến khi chốt.
5. Action completion: tỷ lệ hành động hoàn thành đúng hạn.
6. Business outcome: thay đổi KPI kết quả sau hành động.

Có thể thêm decision review rate để đo mức độ học từ kết quả. Không gộp mọi chỉ số thành một điểm adoption duy nhất nếu không có trọng số và cách diễn giải rõ.

**Ghi nhớ:** Hãy tổ chức thực hành BI quanh một quyết định cụ thể, có trigger, owner, deadline, bằng chứng và phương án. Dẫn người học từ việc xác nhận dữ liệu, đọc KPI và tìm driver tới lựa chọn, hành động và ngày đánh giá lại. Adoption bền vững xuất hiện khi người dùng quay lại dùng dữ liệu trong các quyết định thật, hoàn thành hành động và học được điều gì từ kết quả.

