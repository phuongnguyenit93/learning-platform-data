# Quản lý thay đổi định nghĩa và đánh giá ảnh hưởng đến người dùng

> **Chương:** Quản trị BI  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao thay đổi KPI, dimension, filter hoặc semantic model cần được quản trị.
- Phân biệt thay đổi định nghĩa, thay đổi kỹ thuật, thay đổi giao diện và thay đổi quyền.
- Lập yêu cầu thay đổi có mục đích, owner, lý do, ngày hiệu lực và tiêu chí chấp nhận.
- Dùng data lineage để xác định dashboard, báo cáo, người dùng và quy trình downstream bị ảnh hưởng.
- Đánh giá thay đổi tương thích ngược, thay đổi có điều kiện và breaking change.
- Quản lý version định nghĩa KPI và quyết định có tính lại dữ liệu lịch sử hay không.
- Tổ chức phê duyệt, kiểm thử, truyền thông và phát hành thay đổi.
- Thiết kế kế hoạch rollback và xử lý số liệu sai sau khi phát hành.
- Đánh giá tác động đến quyết định kinh doanh, hợp đồng, hoa hồng và báo cáo quản trị.
- Duy trì catalog, change log và bằng chứng kiểm soát thay đổi BI.

## 2. Vì sao thay đổi định nghĩa cần được quản trị?

Một KPI có thể xuất hiện trên nhiều dashboard, file Excel, báo cáo định kỳ, alert, API và quy trình ra quyết định. Nếu định nghĩa thay đổi ở một nơi mà các nơi khác chưa được cập nhật, cùng một tên chỉ số có thể trả về các kết quả khác nhau.

Ví dụ, báo cáo điều hành đang dùng Sales = tổng giá trị dòng hàng đã hoàn tất trước khi trừ chiết khấu và hàng trả. Nhóm Finance đề xuất chuyển sang Net Sales = giá trị dòng hàng trừ chiết khấu và hàng trả. Nếu chỉ sửa measure trong semantic model mà không thông báo cho Sales Operations, các báo cáo hoa hồng và target attainment có thể thay đổi mà người dùng không hiểu nguyên nhân.

Hậu quả thường gặp:

- Hai dashboard cùng ghi “Doanh thu” nhưng dùng hai công thức khác nhau.
- Số liệu tháng trước thay đổi mà không có thông báo hoặc giải thích.
- Excel tải xuống tiếp tục dùng định nghĩa cũ.
- KPI trên Power BI khác Tableau hoặc Looker.
- Alert tự động kích hoạt do ngưỡng bị thay đổi.
- Người dùng ra quyết định dựa trên số liệu không cùng cơ sở.
- Quy trình downstream như hoa hồng, ngân sách hoặc báo cáo điều hành bị ảnh hưởng ngoài dự kiến.

Quản trị thay đổi giúp bảo đảm mọi bên biết **điều gì thay đổi, vì sao thay đổi, ai bị ảnh hưởng, từ khi nào và cần làm gì**.

### 2.1. Định nghĩa KPI là hợp đồng dùng chung

Một KPI không chỉ là tên và công thức. Định nghĩa đầy đủ cần có:

- Tên hiển thị và business meaning.
- Công thức và đơn vị đo.
- Grain của dữ liệu.
- Phạm vi thời gian và timezone.
- Bộ lọc bao gồm/loại trừ.
- Quy tắc xử lý null, duplicate, return và cancellation.
- Quy tắc aggregation và total.
- Owner nghiệp vụ và steward.
- Nguồn dữ liệu và phiên bản.
- Ngày hiệu lực và chính sách lịch sử.

Khi một thuộc tính trong hợp đồng này thay đổi, cần đánh giá tác động như một thay đổi nghiệp vụ, kể cả khi chỉ sửa một dòng DAX hoặc SQL.

## 3. Phân loại thay đổi BI

Phân loại giúp xác định mức độ kiểm tra và phê duyệt cần thiết.

| Loại thay đổi | Ví dụ | Rủi ro chính |
|---|---|---|
| Định nghĩa KPI | Gross Sales đổi thành Net Sales | Quyết định và so sánh lịch sử thay đổi |
| Logic tính toán | Thay đổi mẫu số của conversion rate | Kết quả thay đổi trên nhiều báo cáo |
| Dimension/hierarchy | Đổi cấu trúc Region → Store | Drill, filter và tổng nhóm thay đổi |
| Grain | Chuyển từ dòng đơn hàng sang đơn hàng | Double count hoặc mất chi tiết |
| Nguồn dữ liệu | Chuyển từ CRM sang master data mới | Mapping, chất lượng và lineage |
| Semantic model | Đổi relationship hoặc measure | Nhiều report downstream bị ảnh hưởng |
| Filter/time logic | Đổi timezone hoặc cách gán kỳ | Số liệu theo ngày/tháng thay đổi |
| Quyền truy cập | Thay đổi RLS hoặc nhóm người xem | Lộ dữ liệu hoặc mất quyền hợp lệ |
| Giao diện | Đổi tên, vị trí, loại biểu đồ | Người dùng khó tìm hoặc hiểu sai |
| Phân phối | Đổi lịch, người nhận hoặc định dạng | Báo cáo không đến đúng đối tượng |

Không phải thay đổi nào cũng có mức rủi ro như nhau. Đổi màu biểu đồ thường có rủi ro thấp hơn đổi định nghĩa doanh thu hoặc phạm vi RLS.

### 3.1. Phân loại theo mức độ tương thích

- **Compatible/additive:** thêm field hoặc visual mới mà không làm thay đổi kết quả cũ.
- **Conditionally compatible:** có thể tương thích nếu người dùng cập nhật cấu hình, ví dụ thêm filter bắt buộc hoặc đổi tên field có alias.
- **Breaking change:** thay đổi khiến query, dashboard, export hoặc quyết định hiện tại không còn hoạt động hay không còn cùng ý nghĩa.

Đổi công thức KPI, grain, đơn vị, timezone, filter mặc định hoặc quyền truy cập thường cần đánh giá như breaking change cho ít nhất một nhóm người dùng.

## 4. Mô hình quản trị và vai trò

Một thay đổi cần có người chịu trách nhiệm về ý nghĩa nghiệp vụ, người chịu trách nhiệm kỹ thuật và người đại diện người dùng.

| Vai trò | Trách nhiệm |
|---|---|
| Business Owner | Nêu mục đích, quyết định định nghĩa và phê duyệt kết quả nghiệp vụ |
| KPI Owner | Duy trì hợp đồng chỉ số, công thức, đơn vị và ngày hiệu lực |
| Data Steward | Catalog, metadata, lineage, chất lượng và mapping |
| BI Developer | Thay đổi semantic model, report, calculation và kiểm thử kỹ thuật |
| Data Engineering | Thay đổi pipeline, warehouse, schema và data contract |
| Security/Privacy | Đánh giá thay đổi quyền, RLS và dữ liệu nhạy cảm |
| QA/Analytics Reviewer | Đối soát kết quả, regression test và bằng chứng |
| Change Manager/BI Governance Council | Điều phối ưu tiên, phê duyệt thay đổi có ảnh hưởng rộng |
| Report Consumer/Department Lead | Xác nhận nhu cầu, tác động và mức sẵn sàng của người dùng |

### 4.1. RACI minh họa

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo.

| Hoạt động | Business Owner | KPI Owner | BI/Data Eng | Security | QA | Change Council |
|---|---|---|---|---|---|---|
| Đề xuất thay đổi | A/R | C | C | I | I | I |
| Chốt định nghĩa KPI | A | R | C | C | C | I |
| Phân tích lineage | C | A | R | C | C | I |
| Đánh giá quyền/RLS | C | C | R | A | C | I |
| Thực hiện thay đổi | I | C | A/R | C | C | I |
| Kiểm thử và đối soát | C | A | R | C | R | I |
| Phê duyệt phát hành | A | R | C | C | C | I |
| Truyền thông | A | R | C | I | I | C |
| Theo dõi sau phát hành | A | R | R | C | R | I |

RACI thực tế cần phù hợp quy mô tổ chức. Với thay đổi ảnh hưởng nhiều phòng ban hoặc KPI quản trị, không để người viết công thức tự phê duyệt ý nghĩa của chính thay đổi đó.

## 5. Hồ sơ yêu cầu thay đổi (Change Request)

Mỗi thay đổi nên có một mã yêu cầu duy nhất để truy vết từ đề xuất đến phát hành.

### 5.1. Trường thông tin cần có

| Trường | Nội dung |
|---|---|
| Change ID | Mã duy nhất |
| Title | Tên ngắn mô tả thay đổi |
| Requester | Người yêu cầu |
| Business owner | Người chịu trách nhiệm nghiệp vụ |
| Current state | Định nghĩa và hành vi hiện tại |
| Proposed state | Định nghĩa và hành vi đề xuất |
| Business reason | Lý do và quyết định cần hỗ trợ |
| Scope | KPI, dataset, report, workspace, tenant hoặc nhóm người dùng |
| Effective date | Ngày/giờ có hiệu lực |
| Historical treatment | Có tính lại dữ liệu lịch sử không |
| Impact assessment | Người dùng và hệ thống bị ảnh hưởng |
| Risk/priority | Mức độ rủi ro và ưu tiên |
| Test plan | Kiểm thử và expected result |
| Approval | Người phê duyệt |
| Communication | Đối tượng và kênh thông báo |
| Rollback plan | Điều kiện và cách quay lại |
| Release evidence | Phiên bản, thời điểm và kết quả |

### 5.2. Viết yêu cầu có thể kiểm chứng

Yêu cầu mơ hồ: “Cập nhật doanh thu cho chính xác hơn.”

Yêu cầu rõ hơn:

“Đổi KPI Sales trên báo cáo Executive từ Gross Sales sang Net Sales. Net Sales = Gross Sales − Discount Amount − Return Amount, chỉ tính các dòng hàng có trạng thái hoàn tất. Hàng hủy không được đưa vào Gross Sales. Gán khoản trả về ngày đặt hàng cho báo cáo cohort doanh thu; báo cáo hoạt động hoàn trả riêng dùng ngày hoàn trả. Có hiệu lực từ 01/04/2026. Finance quyết định có tính lại các kỳ từ đầu năm hay chỉ áp dụng cho kỳ mới.”

Yêu cầu rõ giúp BI team biết cần sửa measure, filter, date logic, báo cáo downstream và tài liệu định nghĩa nào.

## 6. Phân tích ảnh hưởng bằng data lineage

Trước khi sửa, xác định KPI hoặc model đang được sử dụng ở đâu. Lineage không chỉ là sơ đồ bảng nguồn; cần theo dấu tới người dùng và quyết định.

### 6.1. Các lớp cần rà soát

1. **Nguồn:** bảng, file, API, CDC hoặc hệ thống nghiệp vụ.
2. **Pipeline:** job, transform, stored procedure, dbt model hoặc Power Query.
3. **Warehouse/mart:** fact, dimension, aggregate và snapshot.
4. **Semantic layer:** measure, calculated field, relationship, user attribute.
5. **BI asset:** dashboard, report, Explore, workbook, PivotTable.
6. **Phân phối:** subscription, scheduled export, email, PDF, API và embedded report.
7. **Người dùng/quy trình:** phòng ban, nhóm vai trò, target, commission, forecast và quyết định.

### 6.2. Ma trận impact assessment

| Thành phần | Câu hỏi đánh giá | Bằng chứng |
|---|---|---|
| KPI | Công thức, đơn vị hoặc ý nghĩa thay đổi? | Metric contract |
| Data model | Grain, relationship hoặc field đổi? | Model diff/lineage |
| Dashboard | Visual nào hiển thị KPI? | Report inventory |
| Filter | Bộ lọc hoặc default state có thay đổi? | Filter matrix |
| Export | File và subscription nào dùng chỉ số? | Distribution inventory |
| API/embed | Ứng dụng ngoài có đọc field/measure không? | API/consumer registry |
| User | Ai sử dụng và cho quyết định nào? | Usage/owner mapping |
| Finance/Operations | Target, commission, budget bị tác động? | Business process mapping |
| Security | Quyền hoặc PII có thay đổi? | Access/RLS review |
| History | Kỳ cũ có được tính lại? | Restatement decision |

### 6.3. Phân loại mức ảnh hưởng

- **Low:** thay đổi trình bày không đổi số liệu hoặc quyền.
- **Medium:** thêm field/visual, cần người dùng biết nhưng không làm sai báo cáo cũ.
- **High:** thay đổi KPI, filter, grain, thời gian hoặc kết quả trên nhiều phòng ban.
- **Critical:** thay đổi quyền, dữ liệu nhạy cảm, số liệu tài chính trọng yếu hoặc báo cáo theo nghĩa vụ.

Mức độ cuối cùng phải dựa vào phạm vi thực tế, không chỉ số lượng file bị sửa. Một thay đổi trên một measure dùng chung có thể ảnh hưởng hàng chục dashboard.

## 7. Quản lý định nghĩa KPI và semantic model

### 7.1. Metric contract

Một metric contract nên bao gồm:

~~~yaml
metric_id: net_sales
display_name: Net Sales
business_owner: Finance
description: Doanh thu sau chiết khấu và hàng trả
formula: gross_sales - discount_amount - return_amount
unit: VND
grain: order_item
time_basis: order_date
included_status: completed
excluded_status: cancelled
aggregation: sum
effective_from: 2026-04-01
version: 2
status: approved
~~~

Đây là cấu trúc minh họa. Tổ chức có thể dùng catalog hoặc semantic layer thay cho YAML, nhưng các thuộc tính cần được quản lý thống nhất.

### 7.2. Định nghĩa phải nói rõ điều kiện

Cần làm rõ:

- Gross hay net.
- Có gồm thuế, phí vận chuyển hoặc trợ giá không.
- Cách xử lý discount, return, cancellation và refund.
- Ngày ghi nhận là order date, invoice date, shipment date hay return date.
- Tiền tệ và tỷ giá.
- Grain và cách xử lý đơn có nhiều dòng.
- Aggregation và grand total.
- Filter mặc định và ngoại lệ.

Không dùng cùng một nhãn “Doanh thu” cho hai công thức khác nhau mà không ghi rõ phiên bản hoặc phạm vi.

### 7.3. Thay đổi semantic model

Khi sửa semantic model, kiểm tra:

- Tên field và data type.
- Measure expression.
- Default aggregation.
- Relationship/cardinality.
- Filter direction và active relationship.
- Hierarchy và sort key.
- RLS, user attributes và access filter.
- Format string, currency và decimal precision.
- Query/Explore/API consumer.
- Backward compatibility với report hiện có.

Thay đổi tên field có thể làm report hỏng dù số liệu không đổi. Thay đổi relationship có thể làm số liệu nhân lên do fanout. Thay đổi aggregation có thể làm grand total khác subtotal.

## 8. Versioning và quản lý lịch sử

Không nên âm thầm ghi đè định nghĩa cũ khi KPI đã được dùng cho báo cáo quản trị.

### 8.1. Version định nghĩa

Ví dụ:

| Metric | Version | Định nghĩa | Hiệu lực |
|---|---:|---|---|
| Sales | 1 | Gross Sales của đơn hoàn tất | Đến 31/03/2026 |
| Net Sales | 2 | Gross − Discount − Return | Từ 01/04/2026 |

Có thể giữ tên metric_id ổn định nếu semantics không đổi; nếu ý nghĩa thay đổi đáng kể, tạo metric_id mới hoặc version mới để tránh người dùng tưởng hai số liệu tương đương.

### 8.2. Chính sách dữ liệu lịch sử

Có ba lựa chọn phổ biến:

- **Prospective:** định nghĩa mới chỉ áp dụng từ ngày hiệu lực; lịch sử giữ nguyên theo định nghĩa cũ.
- **Restatement:** tính lại các kỳ lịch sử theo định nghĩa mới.
- **Dual reporting:** trong giai đoạn chuyển tiếp, hiển thị cả chỉ số cũ và mới để so sánh.

Lựa chọn phải do Business Owner/Finance phê duyệt. Không tự tính lại lịch sử chỉ vì kỹ thuật cho phép.

### 8.3. Ghi rõ version trong báo cáo

Với KPI trọng yếu, catalog/report có thể hiển thị:

- Metric ID và version.
- Effective date.
- Ngày dữ liệu được cập nhật.
- Link đến định nghĩa.
- Ghi chú thay đổi gần nhất.

Điều này giúp người dùng hiểu vì sao số tháng hiện tại không thể so sánh trực tiếp với báo cáo cũ.

## 9. Quy trình quản lý thay đổi từ đề xuất đến phát hành

Một quy trình có thể gồm các cổng sau:

~~~text
PROPOSED
   |
   v
TRIAGED
   |
   v
IMPACT_ASSESSED
   |
   v
APPROVED
   |
   v
DESIGNED / IMPLEMENTED
   |
   v
TESTED
   |
   v
COMMUNICATED
   |
   v
RELEASED
   |
   v
MONITORED
   |
   v
CLOSED

Nếu không đạt:
REJECTED / ON_HOLD / ROLLED_BACK
~~~

### 9.1. Bước 1 — Tiếp nhận và phân loại

- Cấp Change ID.
- Xác nhận requester và business owner.
- Làm rõ vấn đề cần giải quyết.
- Xác định KPI, report, data source và người dùng liên quan.
- Phân loại mức rủi ro và độ ưu tiên.

Không bắt đầu sửa trực tiếp production chỉ từ một tin nhắn yêu cầu không có owner hoặc expected result.

### 9.2. Bước 2 — Impact assessment

- Truy lineage từ nguồn đến báo cáo.
- Xác định tất cả consumer và downstream process.
- Kiểm tra quyền, RLS và dữ liệu nhạy cảm.
- Đánh giá ảnh hưởng đến lịch sử, target, commission, alert và export.
- Xác định khả năng tương thích và phương án chuyển đổi.

### 9.3. Bước 3 — Phê duyệt

Mức phê duyệt tùy loại thay đổi:

- Owner KPI phê duyệt định nghĩa.
- Finance phê duyệt KPI tài chính.
- Security/Privacy phê duyệt thay đổi quyền và dữ liệu nhạy cảm.
- Change Council xem xét thay đổi ảnh hưởng rộng hoặc critical.
- Report Owner xác nhận trải nghiệm và ngày triển khai.

Phê duyệt cần được lưu cùng Change ID, phiên bản và phạm vi.

### 9.4. Bước 4 — Thiết kế và triển khai

- Cập nhật metric contract/catalog.
- Thay đổi model, measure, pipeline hoặc report.
- Giữ version cũ nếu cần dual reporting.
- Chuẩn bị release note và migration guidance.
- Chuẩn bị rollback trước khi phát hành.

### 9.5. Bước 5 — Kiểm thử

Chạy unit test cho công thức, data reconciliation, integration test, regression test, RLS test và user acceptance test theo phạm vi. Dùng cùng dataset và filter context để so sánh trước/sau.

### 9.6. Bước 6 — Truyền thông và phát hành

- Thông báo đối tượng bị ảnh hưởng.
- Nêu điều gì thay đổi, lý do, ngày hiệu lực và hành động cần làm.
- Phát hành theo môi trường và nhóm người dùng.
- Theo dõi lỗi, số liệu và phản hồi sau phát hành.
- Đóng Change Request khi đủ điều kiện.

## 10. Kiểm thử thay đổi định nghĩa và ảnh hưởng

Không chỉ kiểm tra công thức mới. Cần chứng minh các báo cáo dùng metric vẫn hoạt động và người dùng hiểu đúng kết quả.

### 10.1. Các lớp kiểm thử

| Lớp | Mục tiêu | Ví dụ |
|---|---|---|
| Unit | Công thức riêng lẻ đúng | Net Sales = Gross − Discount − Return |
| Data quality | Dữ liệu đầu vào hợp lệ | Không trùng order_item_id |
| Reconciliation | Tổng khớp nguồn kiểm soát | Sum theo Region khớp grand total |
| Semantic model | Relationship/aggregation đúng | Không fanout, đúng grain |
| Regression | Report cũ không hỏng ngoài dự kiến | Visual, filter, drill vẫn hoạt động |
| Security | Quyền không bị mở rộng | RLS vẫn đúng theo tenant |
| Integration | Consumer downstream vẫn đọc được | API/export/subscription |
| UAT | Người dùng xác nhận quyết định vẫn phù hợp | Finance/Operations ký nghiệm thu |

### 10.2. Đối soát trước và sau

Với KPI thay đổi, lưu:

- Kết quả theo định nghĩa cũ.
- Kết quả theo định nghĩa mới.
- Chênh lệch tuyệt đối và tương đối.
- Phân tích chênh lệch theo thời gian, Region, Product và Customer Segment.
- Những nhóm có biến động vượt ngưỡng.
- Lý do nghiệp vụ của từng chênh lệch lớn.

Không coi mọi chênh lệch là lỗi. Nếu công thức thay đổi có chủ đích, chênh lệch phải giải thích được bằng các thành phần đã thay đổi.

### 10.3. Kiểm thử consumer

Tìm tất cả nơi dùng metric:

- Dashboard và report.
- Excel workbook/PivotTable.
- Scheduled PDF/CSV.
- Email alert và threshold.
- API và embedded application.
- Forecast, budget, commission hoặc quy trình vận hành.

Nếu không thể liệt kê consumer đầy đủ, ghi rõ giới hạn lineage và yêu cầu owner xác nhận trước khi phát hành thay đổi có rủi ro cao.

## 11. Truyền thông thay đổi cho người dùng

Thông báo không nên chỉ ghi “dashboard đã cập nhật”. Người dùng cần biết số liệu thay đổi thế nào và họ phải làm gì.

### 11.1. Nội dung release note

- Change ID và tiêu đề.
- KPI/report/model bị ảnh hưởng.
- Định nghĩa cũ và mới.
- Lý do nghiệp vụ.
- Ngày/giờ hiệu lực.
- Cách xử lý dữ liệu lịch sử.
- Người dùng và quy trình bị ảnh hưởng.
- Hành động cần làm với Excel, API hoặc báo cáo cá nhân.
- Link metric definition và hướng dẫn.
- Owner liên hệ khi có câu hỏi.

### 11.2. Phân nhóm người nhận

| Nhóm | Thông tin cần nhận |
|---|---|
| Executives | Ý nghĩa thay đổi với KPI và quyết định |
| Finance | Công thức, kỳ lịch sử, đối soát và báo cáo liên quan |
| Sales/Operations | Target, commission, filter và hành động cần điều chỉnh |
| Analysts | Metric contract, semantic model, field và migration |
| IT/Security | Quyền, kết nối, API và tác động vận hành |
| External consumers | Ngày hiệu lực, thay đổi schema và hướng dẫn chuyển đổi |

Không gửi một thông báo chung cho mọi người nếu các nhóm có tác động khác nhau.

## 12. Triển khai an toàn và rollback

### 12.1. Các chiến lược phát hành

- **Big bang:** chuyển toàn bộ người dùng cùng lúc; phù hợp khi phạm vi nhỏ và đã kiểm thử đầy đủ.
- **Phased rollout:** triển khai theo nhóm phòng ban hoặc workspace.
- **Pilot:** một nhóm người dùng xác nhận trước khi mở rộng.
- **Parallel run:** chạy metric cũ và mới song song trong một giai đoạn.
- **Feature flag/alias:** chuyển consumer theo cấu hình mà không sửa đồng loạt mọi report.

Chọn chiến lược theo rủi ro, khả năng tương thích và mức độ phụ thuộc.

### 12.2. Điều kiện rollback

Đặt trước điều kiện rollback, ví dụ:

- Số liệu lệch ngoài tolerance đã phê duyệt.
- Dashboard quan trọng lỗi hoặc không tải.
- RLS cho phép truy cập sai phạm vi.
- API consumer bị hỏng.
- Report downstream tạo quyết định sai.
- p95 hoặc error rate vượt ngưỡng vận hành.

Rollback có thể là khôi phục version model, chuyển alias về metric cũ, revert pipeline hoặc tạm ẩn report mới. Không rollback chỉ bằng cách đổi nhãn nếu logic dữ liệu đã thay đổi.

### 12.3. Sau rollback

- Giữ log và phiên bản gây lỗi.
- Ghi thời điểm, phạm vi và lý do.
- Thông báo người dùng bị ảnh hưởng.
- Đánh giá dữ liệu đã xuất hoặc quyết định đã thực hiện.
- Tạo corrective change request.
- Chỉ phát hành lại sau khi root cause và test được xử lý.

## 13. Quản lý thay đổi trên các nền tảng BI

### 13.1. Power BI

- Dùng metric catalog và semantic model làm nơi định nghĩa measure dùng chung.
- Kiểm tra report phụ thuộc khi đổi tên measure, column, relationship hoặc RLS.
- Dùng deployment pipeline/workspace promotion theo môi trường nếu tổ chức triển khai.
- So sánh DAX result và visual trước/sau.
- Kiểm tra Analyze in Excel, export, subscription và embedded report.
- Ghi version model, release note và ngày hiệu lực.

### 13.2. Tableau

- Rà soát published data source, workbook, calculated field, parameter và dashboard action.
- Dùng project/workbook version hoặc source control phù hợp quy trình.
- Kiểm tra workbook phụ thuộc khi đổi field hoặc data source.
- Kiểm thử extract, filter, table calculation, LOD và user filter.
- Thông báo người dùng về thay đổi dimension, hierarchy và KPI.

### 13.3. Looker

- Quản lý LookML trong version control và quy trình review.
- Dùng model validation/content validation nếu phiên bản và môi trường hỗ trợ.
- Tìm Look, dashboard, Explore và scheduled delivery dùng field/measure bị thay đổi.
- Kiểm tra user attributes, access filters, aggregate table và PDT.
- Dùng alias/deprecation period khi cần đổi field để giảm tác động consumer.

### 13.4. Looker Studio

- Kiểm tra report, data source, blend và calculated field sử dụng metric.
- Xác định các report được copy hoặc chia sẻ mà không có catalog tập trung.
- Rà soát chart-level formula và filter control.
- Lưu bản phát hành và hướng dẫn người dùng cập nhật report cá nhân.
- Kiểm tra extract và connector sau khi đổi schema.

### 13.5. Excel

- Tìm workbook, PivotTable, named range, Power Query và formula dùng field cũ.
- Kiểm tra công thức, slicer, refresh và chart.
- Cung cấp mapping field cũ → field mới.
- Đặt thời hạn ngừng hỗ trợ workbook cũ.
- Xác nhận owner của file cá nhân hoặc file chia sẻ trước khi thay thế.

Tên tính năng và cách quản lý version phụ thuộc sản phẩm/edition. Nguyên tắc chung vẫn là xác định consumer, kiểm thử tương thích và ghi lại phiên bản đã phát hành.

## 14. Ví dụ thực hành: đổi Gross Sales sang Net Sales

Một doanh nghiệp bán lẻ đang dùng KPI Sales trên Executive Dashboard. Finance đề xuất thay đổi định nghĩa để phản ánh giá trị sau chiết khấu và hàng trả.

### 14.1. Định nghĩa hiện tại và đề xuất

**Version 1 — Gross Sales**

- Tổng giá trị hàng của các dòng đơn đã hoàn tất.
- Chưa trừ discount và return.
- Loại đơn hàng bị hủy.
- Công thức: Gross Sales = SUM(Gross Amount).

**Version 2 — Net Sales**

- Giá trị sau chiết khấu và hàng trả.
- Chỉ tính các dòng đơn hoàn tất.
- Loại đơn bị hủy.
- Công thức: Net Sales = SUM(Gross Amount − Discount Amount − Return Amount).
- Khoản trả được gán về ngày đặt hàng trong báo cáo doanh thu cohort; báo cáo hoạt động hoàn trả riêng dùng ngày hoàn trả.

### 14.2. Dữ liệu kiểm thử minh họa

Tất cả số tiền tính bằng nghìn VND.

| Phạm vi | Gross Sales | Discount | Return | Net Sales |
|---|---:|---:|---:|---:|
| North | 600 | 40 | 20 | 540 |
| South | 400 | 40 | 30 | 330 |
| **Total** | **1.000** | **80** | **50** | **870** |

Kiểm tra: 1.000 − 80 − 50 = 870; North = 600 − 40 − 20 = 540; South = 400 − 40 − 30 = 330; 540 + 330 = 870.

Có 10 đơn hoàn tất. AOV theo Gross Sales = 1.000 / 10 = 100 nghìn VND/đơn. AOV theo Net Sales = 870 / 10 = 87 nghìn VND/đơn.

Nếu target kỳ là 900 nghìn VND:

- Attainment theo Gross Sales = 1.000 / 900 = 111,11%.
- Attainment theo Net Sales = 870 / 900 = 96,67%.

Thay đổi định nghĩa làm kết luận đạt target chuyển từ vượt mục tiêu sang chưa đạt. Vì vậy, đây là thay đổi có ảnh hưởng cao và cần Finance/Business Owner phê duyệt.

### 14.3. Đánh giá ảnh hưởng

| Tài sản/quy trình | Tác động | Hành động |
|---|---|---|
| Executive Dashboard | KPI Sales và target attainment giảm | Cập nhật metric, chú thích version |
| Region report | Tổng North/South thay đổi | Kiểm tra subtotal và grand total |
| AOV report | Mẫu số giữ nguyên, tử số thay đổi | Tính lại AOV |
| Sales commission | Có thể ảnh hưởng thu nhập | Finance/HR xác nhận chính sách trước khi áp dụng |
| Budget/forecast | Cơ sở so sánh thay đổi | Xác nhận có restatement không |
| Excel workbook | Công thức có thể vẫn dùng Gross Sales | Gửi mapping và migration guide |
| Scheduled PDF | Bản gửi tự động dùng metric mới | Cập nhật release note và ngày hiệu lực |
| API/embedded app | Consumer có thể đọc field cũ | Version API hoặc duy trì alias |

### 14.4. Quyết định lịch sử

Giả sử Finance chọn dual reporting trong tháng chuyển tiếp:

- Sales v1 tiếp tục hiển thị với nhãn Gross Sales.
- Sales v2 hiển thị với nhãn Net Sales.
- Báo cáo so sánh ghi rõ hai định nghĩa không tương đương.
- Từ ngày hiệu lực đã duyệt, dashboard mặc định dùng Net Sales.
- Việc restate các kỳ trước được quyết định riêng và lưu Change ID.

Không đổi tên Gross Sales thành Net Sales rồi ghi đè lịch sử mà không lưu version.

## 15. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| KPI cùng tên nhưng số khác nhau | Công thức khác giữa các report | Chuẩn hóa metric contract và catalog |
| Dashboard cũ hỏng sau đổi field | Không rà soát consumer | Impact assessment theo lineage |
| Lịch sử thay đổi bất ngờ | Không chốt restatement policy | Phê duyệt prospective/restatement/dual reporting |
| Người dùng không hiểu số giảm | Thiếu release note và bridge analysis | Công bố công thức cũ/mới và chênh lệch |
| Excel vẫn dùng logic cũ | Không quản lý file downstream | Lập consumer inventory và migration |
| API consumer lỗi | Breaking change không version hóa | Duy trì compatibility hoặc version API |
| Commission thay đổi ngoài ý muốn | Không đánh giá quy trình downstream | Finance/HR phê duyệt chính sách áp dụng |
| RLS bị mở rộng | Thay đổi model không regression test quyền | Chạy tenant/user scope tests |
| Grand total sai sau thay đổi | Grain hoặc aggregation đổi | Đối soát additive/non-additive measure |
| Alert kích hoạt hàng loạt | Ngưỡng không được đánh giá lại | Review threshold và suppression window |
| Hai metric mới/cũ bị dùng lẫn | Nhãn và version không rõ | Hiển thị metric ID, version và effective date |
| Rollback không khôi phục đủ | Không lưu artifact/model version | Version hóa và diễn tập rollback |
| Thay đổi nhỏ nhưng ảnh hưởng rộng | Measure dùng chung nhiều nơi | Đánh giá dependency và blast radius |
| Không rõ ai phê duyệt | Governance role không được xác định | Gán owner và approval matrix |

## 16. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Tạo Change Request | Có Change ID, requester và owner |
| **AC-02** | Yêu cầu KPI mới | Có current/proposed definition |
| **AC-03** | Đổi công thức KPI | Có metric contract version mới |
| **AC-04** | Đổi grain | Có phân tích aggregation và fanout |
| **AC-05** | Đổi timezone/date basis | Có expected result theo ranh giới ngày |
| **AC-06** | Đổi filter mặc định | Có danh sách report và user bị ảnh hưởng |
| **AC-07** | Đổi relationship | Không tạo duplicate hoặc mất dòng ngoài dự kiến |
| **AC-08** | Đổi RLS | User/tenant scope vẫn đúng |
| **AC-09** | Truy lineage | Liệt kê upstream và downstream liên quan |
| **AC-10** | Xác định report consumer | Có owner và nhóm người dùng |
| **AC-11** | Xác định API/export | Có consumer và phiên bản phụ thuộc |
| **AC-12** | Phân loại breaking change | Có lý do và migration plan |
| **AC-13** | Chốt lịch sử | Có quyết định prospective/restatement/dual |
| **AC-14** | Phê duyệt KPI tài chính | Finance/Business Owner phê duyệt |
| **AC-15** | Unit test công thức | Expected và actual khớp |
| **AC-16** | Reconciliation theo Region | Subtotal khớp grand total |
| **AC-17** | Regression dashboard | Visual/filter/drill vẫn hoạt động |
| **AC-18** | Regression Excel | Query/formula/PivotTable được kiểm tra |
| **AC-19** | Regression API/embed | Consumer tương thích hoặc được migration |
| **AC-20** | Kiểm tra alert | Threshold không gây cảnh báo sai |
| **AC-21** | UAT người dùng | Owner/consumer xác nhận kết quả |
| **AC-22** | Release note | Có lý do, phạm vi, ngày hiệu lực và hành động |
| **AC-23** | Phased rollout | Nhóm pilot đạt tiêu chí trước mở rộng |
| **AC-24** | Kiểm tra rollback | Có thể quay lại version đã biết tốt |
| **AC-25** | Thay đổi thất bại | Không để trạng thái nửa cũ nửa mới |
| **AC-26** | Theo dõi sau phát hành | Có metric lỗi, số liệu và phản hồi |
| **AC-27** | Đóng Change Request | Có approval và release evidence |
| **AC-28** | Deprecate field cũ | Có thời hạn và consumer migration |
| **AC-29** | Thay đổi owner/role | Catalog và approval routing cập nhật |
| **AC-30** | Audit thay đổi | Truy được ai đề xuất, duyệt, triển khai và khi nào |

Mỗi test cần lưu Change ID, metric/model version, môi trường, filter context, expected result, actual result, người thực hiện, người duyệt và bằng chứng.

## 17. Checklist trước khi phát hành

| Hạng mục | Điều kiện đạt |
|---|---|
| **Business reason** | Mục đích và quyết định cần hỗ trợ rõ |
| **Ownership** | Có Business Owner và KPI Owner |
| **Current/proposed definition** | Công thức, grain, unit và filter được ghi |
| **Lineage** | Biết upstream, downstream và consumer |
| **Impact scope** | Đánh giá dashboard, export, API, alert và process |
| **Risk classification** | Low/Medium/High/Critical có lý do |
| **Approval** | Đúng owner và cơ quan phê duyệt |
| **Versioning** | Có version, effective date và lịch sử |
| **Historical policy** | Prospective/restatement/dual được quyết định |
| **Testing** | Unit, reconciliation, regression, security và UAT đạt |
| **Communication** | Người dùng nhận thông tin và migration guide |
| **Deployment** | Có rollout strategy và release window |
| **Rollback** | Có trigger, artifact và owner |
| **Monitoring** | Theo dõi KPI, lỗi và feedback |
| **Documentation** | Catalog, lineage và release note được cập nhật |
| **Closure** | Có evidence và Change Request được đóng |

## 18. Ghi nhớ

Thay đổi định nghĩa KPI hoặc semantic model có thể tác động rộng hơn phạm vi file được sửa. Trước khi triển khai, cần biết metric đang được dùng ở đâu, ai sử dụng, quyết định nào phụ thuộc và dữ liệu lịch sử sẽ được xử lý ra sao.

Một quy trình quản trị tốt bắt đầu từ Change Request có owner và expected result; tiếp theo là phân tích lineage, phân loại rủi ro, phê duyệt, versioning, kiểm thử và truyền thông. Thay đổi breaking cần migration plan, ngày hiệu lực và rollback. Với KPI trọng yếu, giữ định nghĩa cũ và mới song song trong giai đoạn chuyển tiếp có thể giúp người dùng hiểu chênh lệch.

**Chỉ phát hành thay đổi khi định nghĩa mới được phê duyệt, tác động đến người dùng đã được đánh giá, các consumer quan trọng đã kiểm thử và kế hoạch truyền thông/rollback sẵn sàng.**