# Tổ chức quy trình phát triển từ yêu cầu đến phát hành báo cáo

## Mục tiêu bài học

Một báo cáo BI có thể được xây dựng nhanh nhưng vẫn thất bại nếu nhóm hiểu sai câu hỏi kinh doanh, dùng KPI chưa thống nhất, phát hành trước khi kiểm thử quyền hoặc không có người chịu trách nhiệm sau khi bàn giao. Quy trình phát triển báo cáo cần biến yêu cầu ban đầu thành một sản phẩm dữ liệu có mục đích, phạm vi, tiêu chí nghiệm thu và owner rõ ràng.

Quy trình không chỉ gồm thiết kế biểu đồ và viết công thức. Nó bắt đầu từ việc tiếp nhận và sàng lọc yêu cầu, làm rõ quyết định cần hỗ trợ, xác nhận định nghĩa KPI, kiểm tra nguồn dữ liệu, thiết kế trải nghiệm, xây dựng model và report, kiểm thử, UAT, phê duyệt, phát hành và theo dõi sau phát hành.

Bài học này hướng dẫn **tổ chức quy trình phát triển từ yêu cầu đến phát hành báo cáo**. Bạn sẽ thiết kế vòng đời có stage gate, xác định đầu ra và người chịu trách nhiệm ở từng giai đoạn, quản lý thay đổi phạm vi, lập kế hoạch kiểm thử, tổ chức UAT, triển khai production và bàn giao vận hành.

Sau bài học, bạn có thể:

- Tiếp nhận và phân loại yêu cầu báo cáo.
- Chuyển câu hỏi kinh doanh thành mục tiêu, quyết định và tiêu chí thành công.
- Viết report brief và acceptance criteria.
- Xác định owner, stakeholder, audience và quyền truy cập.
- Chuẩn hóa KPI, grain, dimension và quy tắc lọc.
- Đánh giá nguồn dữ liệu, chất lượng, freshness và tính khả thi.
- Thiết kế wireframe và luồng tương tác trước khi xây dựng.
- Lập kế hoạch model, semantic layer, dashboard và kiểm thử.
- Quản lý thay đổi phạm vi và dependency.
- Thực hiện QA kỹ thuật, nghiệp vụ, bảo mật và hiệu năng.
- Tổ chức UAT và ghi nhận sign-off.
- Phát hành, truyền thông, bàn giao và theo dõi báo cáo.
- Quản lý lỗi, thay đổi và retirement sau phát hành.

Bài thuộc chương **Triển khai** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Ban kinh doanh yêu cầu một dashboard theo dõi doanh thu, số đơn và tỷ lệ đạt mục tiêu theo khu vực. Họ muốn dùng dashboard trong cuộc họp tuần sau. Nhóm BI cần xác định chính xác doanh thu được tính thế nào, dữ liệu có sẵn đến đâu, ai được xem khu vực nào và điều kiện nào phải đạt trước khi đưa dashboard vào production.

## 1. Vòng đời phát triển báo cáo BI

### 1.1. Các giai đoạn chính

Một quy trình có thể chia thành các giai đoạn sau:

1. Intake: tiếp nhận và phân loại yêu cầu.
2. Discovery: làm rõ mục tiêu, người dùng, quyết định và KPI.
3. Feasibility: xác minh nguồn, chất lượng, quyền và freshness.
4. Design: thiết kế mô hình, wireframe và tương tác.
5. Build: xây dựng pipeline/model/semantic layer/report.
6. QA: kiểm thử dữ liệu, chức năng, bảo mật và hiệu năng.
7. UAT: người dùng nghiệp vụ xác nhận đáp ứng yêu cầu.
8. Release: phê duyệt và triển khai production.
9. Operate: theo dõi, hỗ trợ, thay đổi và cải tiến.

Không phải yêu cầu nào cũng cần cùng mức tài liệu hoặc quy trình nặng như nhau. Một phân tích cá nhân có thể đi qua các bước rút gọn; dashboard điều hành hoặc báo cáo tài chính cần cổng kiểm soát chặt hơn.

### 1.2. Sơ đồ quy trình và stage gate

~~~mermaid
flowchart TD
    A["Intake: tiếp nhận yêu cầu"] --> B["Discovery: mục tiêu, audience, KPI"]
    B --> C{"Gate 1: yêu cầu đủ rõ?"}
    C -->|Không| B
    C -->|Có| D["Feasibility: nguồn, quyền, chất lượng"]
    D --> E{"Gate 2: dữ liệu khả thi?"}
    E -->|Không| F["Làm rõ giới hạn / đổi phạm vi"]
    F --> B
    E -->|Có| G["Design: model, wireframe, tương tác"]
    G --> H["Build: dữ liệu, semantic model, report"]
    H --> I["QA: số liệu, chức năng, security, performance"]
    I --> J{"Gate 3: QA đạt?"}
    J -->|Không| H
    J -->|Có| K["UAT: người dùng xác nhận"]
    K --> L{"Gate 4: sign-off?"}
    L -->|Không| H
    L -->|Có| M["Release: phê duyệt và triển khai"]
    M --> N["Operate: monitor, support, change"]
~~~

Stage gate là điểm quyết định có được chuyển giai đoạn hay không. Không nên xem sơ đồ là một chuỗi tuyến tính cứng: phát hiện vấn đề ở UAT có thể đưa nhóm quay lại thiết kế hoặc build.

### 1.3. Đầu ra theo giai đoạn

| Giai đoạn | Đầu ra tối thiểu | Người xác nhận |
|---|---|---|
| Intake | Request record, priority, requester | BI lead / Product owner |
| Discovery | Report brief, KPI definitions, acceptance criteria | Business owner |
| Feasibility | Source assessment, data gaps, access plan | Data owner / Technical lead |
| Design | Wireframe, model design, interaction spec | Business owner / BI lead |
| Build | Dataset/model/report và tài liệu kỹ thuật | Developer / Analyst |
| QA | Test evidence, defect log, reconciliation | QA / Data owner |
| UAT | UAT results, accepted issues, sign-off | Business owner / Key users |
| Release | Release record, deployment plan, rollback | Release owner |
| Operate | Runbook, support owner, monitoring | Service owner |

## 2. Tiếp nhận và phân loại yêu cầu

### 2.1. Nguồn yêu cầu

Yêu cầu có thể đến từ:

- Lãnh đạo hoặc quản lý bộ phận.
- Sales, Marketing, Finance, Operations hoặc HR.
- Kiểm toán, Risk hoặc Compliance.
- Đội dữ liệu phát hiện cơ hội cải thiện.
- Dashboard hiện tại có lỗi hoặc không còn đáp ứng.
- Thay đổi KPI, nguồn dữ liệu hoặc quy định.

Ghi nhận mọi yêu cầu trong một backlog chung hoặc hệ thống quản lý công việc để tránh phụ thuộc vào chat và trao đổi miệng.

### 2.2. Phân loại yêu cầu

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| New report | Dashboard doanh thu theo khu vực | Discovery và phát triển mới |
| Enhancement | Thêm dimension Channel | Đánh giá ảnh hưởng và change request |
| Defect | KPI sai sau refresh | Incident/bug triage |
| Data access | Xin quyền xem dữ liệu khách hàng | Access workflow |
| Metric change | Đổi định nghĩa Net Revenue | Metric governance và impact analysis |
| Ad hoc analysis | Phân tích một chiến dịch | Phân tích có thời hạn, không mặc định production |
| Retirement | Ngừng dashboard cũ | Dependency review và decommission |

Phân loại đúng giúp nhóm chọn mức ưu tiên, quy trình và người xử lý phù hợp.

### 2.3. Ưu tiên backlog

Có thể đánh giá theo:

- Business impact: quyết định hoặc quy trình nào được cải thiện?
- Urgency: có deadline hoặc rủi ro thời gian không?
- Audience: bao nhiêu người hoặc bộ phận sử dụng?
- Reuse: dữ liệu hoặc model có dùng lại được không?
- Effort: độ phức tạp và nguồn lực.
- Data readiness: dữ liệu đã sẵn sàng chưa?
- Risk: ảnh hưởng bảo mật, pháp lý hoặc tài chính.

Không ưu tiên chỉ vì người yêu cầu có chức danh cao hoặc yêu cầu được gửi gần nhất. Ghi lý do ưu tiên để các bên hiểu trade-off.

## 3. Discovery: làm rõ câu hỏi kinh doanh

### 3.1. Bắt đầu từ quyết định

Hỏi người yêu cầu:

- Họ cần đưa ra quyết định gì?
- Quyết định được đưa ra hàng ngày, hàng tuần hay hàng tháng?
- Điều gì sẽ thay đổi sau khi xem báo cáo?
- Họ cần phát hiện xu hướng, ngoại lệ hay theo dõi mục tiêu?
- Nếu không có dashboard, họ đang dùng cách nào?
- Báo cáo có thay thế quy trình hiện tại hay bổ sung?

Ví dụ “cần dashboard doanh thu” chưa phải yêu cầu đủ rõ. Có thể mục tiêu thực tế là phát hiện khu vực không đạt kế hoạch để điều chỉnh phân bổ nhân sự bán hàng.

### 3.2. Xác định audience và hành động

Phân biệt:

- Executive: cần xu hướng, KPI tổng hợp và ngoại lệ.
- Manager: cần so sánh theo nhóm, khu vực và mục tiêu.
- Analyst: cần drill-down, filter và dữ liệu chi tiết.
- Operational user: cần danh sách hành động hoặc trường hợp cần xử lý.

Không tạo một trang duy nhất chứa mọi mức chi tiết nếu nhu cầu và hành động khác nhau.

### 3.3. Viết report brief

Report brief tối thiểu nên có:

~~~yaml
report_name: Sales Performance Overview
business_owner: Head of Sales
technical_owner: BI Team
business_decision: Điều chỉnh nguồn lực bán hàng theo khu vực
audience:
  - Sales Director
  - Regional Manager
primary_questions:
  - Khu vực nào đạt hoặc chưa đạt mục tiêu?
  - Doanh thu thay đổi thế nào so với kỳ trước?
  - Kênh nào đóng góp chính?
kpis:
  - Net Revenue
  - Completed Orders
  - Target Attainment
dimensions:
  - Date
  - Region
  - Channel
freshness_sla: Dữ liệu trong vòng 2 giờ
security: Regional managers chỉ xem khu vực được phân quyền
acceptance_owner: Head of Sales
~~~

Đây là ví dụ cấu trúc brief; tên trường và cách lưu phụ thuộc quy trình quản lý dự án của tổ chức.

### 3.4. Phân biệt yêu cầu và giải pháp

Yêu cầu mô tả kết quả người dùng cần. Giải pháp mô tả cách BI đáp ứng.

Ví dụ:

- Yêu cầu: “Tôi cần biết khu vực nào có doanh thu thấp hơn mục tiêu trong tuần”.
- Giải pháp có thể là KPI card, trend chart và bảng xếp hạng khu vực.

Không cam kết một biểu đồ cụ thể trước khi hiểu câu hỏi và dữ liệu. Một bảng hoặc cảnh báo có thể phù hợp hơn dashboard nhiều chart.

## 4. Xác định KPI và tiêu chí nghiệm thu

### 4.1. KPI contract

Mỗi KPI quan trọng cần có:

- Tên và định nghĩa nghiệp vụ.
- Công thức.
- Grain nguồn và grain báo cáo.
- Đơn vị, currency và timezone.
- Quy tắc trạng thái, loại trừ và hoàn tiền.
- Date field được sử dụng.
- Aggregation và cách tính tổng.
- Owner và ngày hiệu lực.

Ví dụ Target Attainment = Net Revenue / Target Revenue. Cần xác định doanh thu và target có cùng kỳ, cùng currency và cùng grain trước khi tính tỷ lệ.

### 4.2. Acceptance criteria

Tiêu chí nghiệm thu phải quan sát và kiểm tra được.

Ví dụ:

- Dashboard hiển thị Net Revenue theo Date, Region và Channel.
- Tổng Net Revenue khớp view chuẩn trong sai số được phê duyệt.
- Regional Manager chỉ xem được khu vực được cấp.
- Dữ liệu hiển thị mốc data-as-of và đáp ứng SLA 2 giờ.
- Bộ lọc ngày và khu vực hoạt động đúng.
- Trang overview tải trong ngưỡng hiệu năng đã thống nhất ở môi trường kiểm thử.
- Dashboard có owner, mô tả và hướng dẫn sử dụng.

Tránh tiêu chí như “dashboard đẹp”, “nhanh” hoặc “dễ dùng” nếu không có cách đánh giá cụ thể.

### 4.3. Definition of Ready và Definition of Done

**Definition of Ready** trước khi build:

- Business owner và audience đã xác định.
- Câu hỏi và quyết định đã rõ.
- KPI và grain đã thống nhất.
- Nguồn và quyền truy cập đã được đánh giá.
- Acceptance criteria đã được duyệt.
- Scope và deadline đã thống nhất.

**Definition of Done** trước khi phát hành:

- Data model và report hoàn tất.
- QA số liệu, chức năng, quyền và hiệu năng đạt.
- UAT có sign-off.
- Release plan và rollback sẵn sàng.
- Tài liệu, owner và runbook được bàn giao.
- Monitoring và support đã được cấu hình.

## 5. Feasibility: xác minh nguồn và dữ liệu

### 5.1. Source assessment

Với mỗi nguồn, ghi:

- Hệ thống và owner.
- Bảng/view/API/file.
- Grain và khóa.
- Trường cần dùng.
- Lịch cập nhật và freshness.
- Lịch sử dữ liệu.
- Chất lượng và các vấn đề đã biết.
- Quyền truy cập và phân loại bảo mật.
- Giới hạn connector, API hoặc quota.
- Chi phí truy vấn hoặc refresh nếu đáng kể.

### 5.2. Data readiness

Kiểm tra:

- Có đủ trường cần thiết không?
- Có khóa để nối dữ liệu không?
- Grain có phù hợp với KPI không?
- Có duplicate, null hoặc orphan key không?
- Định nghĩa trạng thái và thời gian có nhất quán không?
- Có lịch sử để so sánh kỳ trước không?
- Dữ liệu có được cập nhật đúng SLA không?
- Có cần xử lý late-arriving data hoặc backfill không?

### 5.3. Xử lý khoảng trống dữ liệu

Nếu thiếu dữ liệu, ghi rõ:

- Trường hoặc nguồn còn thiếu.
- Tác động đến KPI.
- Phương án thay thế.
- Giả định tạm thời.
- Người chấp nhận rủi ro.
- Điều kiện để hoàn thiện sau này.

Không tự suy đoán hoặc tạo số liệu giả để lấp khoảng trống trong báo cáo production.

### 5.4. Gate khả thi

Có thể quyết định:

- Proceed: nguồn và quyền đáp ứng yêu cầu.
- Proceed with limitation: có giới hạn đã được business owner chấp nhận.
- Re-scope: cần giảm phạm vi hoặc đổi KPI.
- Block: không có nguồn hợp lệ, không có quyền hoặc rủi ro chưa được xử lý.

## 6. Thiết kế trải nghiệm và mô hình dữ liệu

### 6.1. Wireframe trước khi build

Wireframe nên thể hiện:

- KPI quan trọng ở vị trí đầu.
- Xu hướng và so sánh mục tiêu.
- Dimension người dùng cần phân tích.
- Filter và phạm vi mặc định.
- Drill-down hoặc drill-through.
- Cảnh báo freshness.
- Ghi chú định nghĩa và giới hạn.

Review wireframe với đại diện audience để tránh xây dashboard không phù hợp hành động thực tế.

### 6.2. Thiết kế model

Xác định:

- Fact và dimension.
- Grain từng bảng.
- Primary key và foreign key.
- Relationship/cardinality.
- Measure và calculated field.
- Filter direction.
- Semantic layer và quyền.
- Aggregation cần thiết cho trang overview.

Không bắt đầu thiết kế visual trước khi biết measure được tính ở grain nào.

### 6.3. Thiết kế nguồn và refresh

Chọn Import/Extract, DirectQuery/Live hoặc kết nối phù hợp theo:

- Freshness SLA.
- Dung lượng dữ liệu.
- Hiệu năng.
- Quyền và security.
- Khả năng của connector.
- Chi phí vận hành.
- Yêu cầu tương tác.

Ghi rõ lịch refresh, owner, retry, watermark và cách xử lý khi nguồn lỗi.

### 6.4. Design review

Business owner xác nhận câu hỏi và nội dung. Technical lead xác nhận model, nguồn và tính khả thi. Security/data owner xác nhận quyền và dữ liệu nhạy cảm. Ghi lại quyết định và các điểm còn mở.

## 7. Build: xây dựng theo từng lớp

### 7.1. Chuẩn bị dữ liệu

- Tạo hoặc cập nhật pipeline.
- Chuẩn hóa kiểu dữ liệu và timezone.
- Làm sạch giá trị và khóa.
- Xử lý duplicate, late-arriving và null theo quy tắc.
- Tạo curated table/view.
- Ghi lineage và freshness metadata.

### 7.2. Xây semantic model

- Tạo dimension và fact ở grain rõ.
- Khai báo relationship đúng cardinality.
- Tạo metric theo KPI contract.
- Đặt tên field theo glossary.
- Thiết lập RLS/CLS nếu cần.
- Kiểm tra measure bằng truy vấn độc lập.

### 7.3. Xây dashboard/report

- Dùng template và design system được phê duyệt.
- Tạo visual theo câu hỏi đã thống nhất.
- Cấu hình filter, drill-down và interactions.
- Hiển thị đơn vị, currency, date range và freshness.
- Thêm mô tả, owner và giới hạn.
- Tối ưu số visual và lượng dữ liệu trả về.

### 7.4. Quản lý phiên bản và thay đổi

Lưu thay đổi trong repository, version history hoặc cơ chế nền tảng phù hợp. Mỗi thay đổi quan trọng cần ghi:

- Người thay đổi.
- Thời điểm.
- Lý do.
- Thành phần bị ảnh hưởng.
- Kết quả kiểm thử.
- Cách rollback.

Không sửa trực tiếp production mà không có audit hoặc kế hoạch phục hồi.

## 8. QA: kiểm thử trước UAT

### 8.1. Data validation

- Đối chiếu tổng KPI với nguồn chuẩn.
- Kiểm tra row count và grain.
- Kiểm tra duplicate key và orphan key.
- Kiểm tra null, status và date range.
- Kiểm tra join fanout và many-to-many.
- Kiểm tra tổng và subtotal.
- Kiểm tra dữ liệu kỳ hiện tại và lịch sử.

### 8.2. Functional testing

- Filter ngày, khu vực, kênh.
- Cross-filter và drill-through.
- Sort, Top N và search.
- Export và download.
- Default state và reset filter.
- Empty state và lỗi kết nối.
- Responsive layout nếu report được dùng trên nhiều thiết bị.

### 8.3. Security testing

- Viewer chỉ thấy report được chia sẻ.
- RLS/CLS đúng theo nhóm.
- Export và drill-through không vượt quyền.
- Owner credentials và viewer credentials được kiểm tra.
- Không lộ dữ liệu nhạy cảm trong tooltip hoặc hidden field.
- Quyền chỉnh sửa source và report được tách biệt.

### 8.4. Performance testing

- Đo thời gian mở trang.
- Đo từng visual và truy vấn.
- Kiểm tra query plan, scan và số dòng trả về.
- Kiểm tra gateway, network và cache.
- Thử với phạm vi dữ liệu lớn hợp lý.
- Ghi median/p95 khi phù hợp.

### 8.5. Defect management

Mỗi lỗi cần có:

- ID và mô tả.
- Mức độ nghiêm trọng.
- Bước tái hiện.
- Kết quả mong đợi và thực tế.
- Ảnh hưởng KPI/người dùng.
- Owner xử lý.
- Trạng thái và bằng chứng retest.

Không đóng lỗi chỉ vì code đã sửa; phải retest và kiểm tra regression.

## 9. UAT: xác nhận từ người dùng nghiệp vụ

### 9.1. Mục đích UAT

UAT xác nhận báo cáo giải quyết đúng câu hỏi nghiệp vụ trong bối cảnh sử dụng thật. Đây không phải thay thế QA kỹ thuật; nó kiểm tra liệu người dùng có thể thực hiện quyết định dự kiến với nội dung báo cáo hay không.

### 9.2. Chuẩn bị UAT

- Chọn đại diện từng nhóm audience.
- Cung cấp kịch bản và dữ liệu thử.
- Xác định KPI và kết quả mong đợi.
- Cấp quyền đúng vai trò.
- Chuẩn bị môi trường UAT.
- Thống nhất cách ghi lỗi và hạn phản hồi.
- Chỉ định người có quyền sign-off.

### 9.3. Kịch bản UAT ví dụ

| Kịch bản | Hành động | Kết quả mong đợi |
|---|---|---|
| Tổng quan | Mở dashboard với date range tuần | KPI và xu hướng hiển thị đúng |
| So sánh khu vực | Chọn Region North | Chỉ số lọc đúng khu vực |
| Đạt mục tiêu | Xem Target Attainment | Tỷ lệ khớp công thức đã duyệt |
| Phân quyền | Đăng nhập Regional Manager | Chỉ thấy khu vực được cấp |
| Freshness | Kiểm tra Data As Of | Timestamp và trạng thái đúng |
| Drill-through | Mở chi tiết đơn hàng | Chi tiết khớp KPI tổng và quyền |
| Export | Tải dữ liệu được phép | File không vượt phạm vi quyền |

### 9.4. Phân loại kết quả UAT

- Pass: đáp ứng acceptance criteria.
- Pass with accepted limitation: có giới hạn được owner chấp nhận và ghi lại.
- Fail: không đáp ứng tiêu chí quan trọng.
- Blocked: không thể kiểm thử do môi trường, dữ liệu hoặc quyền.

Không coi im lặng là sign-off. Cần có xác nhận của người có thẩm quyền.

### 9.5. Sign-off

Sign-off cần ghi:

- Report/version được xác nhận.
- Người phê duyệt.
- Ngày và môi trường.
- Kịch bản đã chạy.
- Các giới hạn còn lại.
- Các lỗi được chấp nhận hoặc cần xử lý.
- Điều kiện phát hành.

## 10. Release và triển khai production

### 10.1. Release readiness

Trước release, xác nhận:

- QA và UAT đạt.
- Owner và support contact rõ.
- Credentials/connection production đã cấu hình.
- Workspace, permissions và RLS đúng.
- Refresh schedule và freshness monitoring hoạt động.
- Release note và hướng dẫn người dùng sẵn sàng.
- Rollback plan đã được chuẩn bị.
- Các dependency đã được kiểm tra.

### 10.2. Kế hoạch triển khai

Một release plan có thể gồm:

1. Chốt version và change list.
2. Sao lưu hoặc lưu version production hiện tại.
3. Deploy model và report theo thứ tự dependency.
4. Cấu hình production connection và credentials.
5. Chạy refresh hoặc smoke test.
6. Kiểm tra KPI, quyền và freshness.
7. Mở quyền cho audience dự kiến.
8. Ghi thời điểm phát hành và người thực hiện.
9. Theo dõi lỗi trong giai đoạn đầu.
10. Rollback nếu tiêu chí an toàn không đạt.

### 10.3. Smoke test sau triển khai

Smoke test kiểm tra các luồng thiết yếu:

- Report mở được.
- Data source kết nối được.
- KPI chính có dữ liệu.
- Filter chính hoạt động.
- Viewer role đúng.
- Timestamp freshness đúng.
- Không có lỗi visual nghiêm trọng.
- Refresh schedule được kích hoạt.

### 10.4. Rollback

Rollback có thể cần khi:

- KPI sai hoặc bị nhân bản.
- Quyền truy cập mở rộng ngoài dự kiến.
- Refresh production thất bại liên tục.
- Dashboard không tải được.
- Hiệu năng vượt giới hạn đã thống nhất.
- Thay đổi gây ảnh hưởng báo cáo phụ thuộc.

Xác định trước version quay lại, người quyết định và cách khôi phục credentials/schedule. Không chỉ rollback file report nếu model hoặc source cũng đã thay đổi.

## 11. Bàn giao và vận hành sau phát hành

### 11.1. Tài liệu bàn giao

Mỗi báo cáo production nên có:

- Business purpose và audience.
- Owner và support contact.
- KPI definitions và glossary link.
- Data sources và lineage.
- Grain/model overview.
- Security và access groups.
- Freshness SLA và refresh schedule.
- Known limitations.
- Runbook và escalation path.
- Release version và change history.

### 11.2. Runbook

Runbook mô tả cách xử lý sự cố thường gặp:

- Refresh failed.
- Data stale.
- KPI mismatch.
- Access denied.
- Gateway unavailable.
- Query timeout.
- Visual/report rendering error.

Mỗi sự cố cần bước kiểm tra, owner, mức độ ưu tiên và điều kiện đóng incident.

### 11.3. Theo dõi sau phát hành

Trong giai đoạn đầu, theo dõi:

- Refresh success rate.
- Freshness lag.
- Query duration và report load time.
- Error/timeout rate.
- User feedback.
- Số lần truy cập và mức sử dụng.
- Các vấn đề về quyền và dữ liệu.

Đặt lịch review sau một hoặc hai chu kỳ nghiệp vụ để xác nhận dashboard thực sự hỗ trợ quyết định như kỳ vọng.

## 12. Quản lý thay đổi và vòng đời báo cáo

### 12.1. Change request

Khi người dùng yêu cầu thêm KPI, filter hoặc nguồn mới:

1. Ghi nhận yêu cầu.
2. Xác định lý do và lợi ích.
3. Đánh giá ảnh hưởng tới model, KPI, quyền và hiệu năng.
4. Ước lượng effort và ưu tiên.
5. Phê duyệt phạm vi.
6. Cập nhật acceptance criteria.
7. Build, QA, UAT và release theo mức rủi ro.

Không thêm yêu cầu mới vào giữa sprint mà không đánh giá lại phạm vi và deadline.

### 12.2. Versioning KPI và report

Khi định nghĩa KPI thay đổi, ghi version và ngày hiệu lực. Nếu thay đổi làm số liệu lịch sử khác đi, thông báo rõ liệu báo cáo có restate dữ liệu cũ hay áp dụng từ kỳ mới.

### 12.3. Retirement

Khi báo cáo không còn được dùng:

- Kiểm tra usage và dependency.
- Xác định dashboard thay thế.
- Thông báo ngày ngừng.
- Chuyển lịch gửi và liên kết embed.
- Lưu dữ liệu/tài liệu theo chính sách.
- Thu hồi quyền và connection không còn cần.
- Đánh dấu deprecated rồi retired.

Không xóa report chỉ dựa trên số lượt xem thấp mà chưa hỏi owner và kiểm tra lịch gửi hoặc quy trình downstream.

## 13. Vai trò và trách nhiệm trong delivery

| Hoạt động | Business Owner | BI Lead | Analyst/Developer | Data Owner/Steward | QA/UAT User |
|---|---|---|---|---|---|
| Xác định mục tiêu | A/R | C | C | C | C |
| Ưu tiên backlog | A | R | C | C | I |
| Định nghĩa KPI | A | C | R/C | R/C | C |
| Xác nhận nguồn | C | R | R | A | I |
| Thiết kế report | A/C | R | R | C | C |
| Build model/report | I | A | R | C | I |
| QA kỹ thuật | I | A | R | C | C |
| UAT và sign-off | A | C | C | C | R |
| Release | A/C | R | R | C | I |
| Vận hành | A | R | R | C | I |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Điều chỉnh theo cơ cấu thực tế; mỗi quyết định quan trọng cần một accountable owner.

## 14. Ví dụ kế hoạch phát triển Sales Performance Dashboard

### 14.1. Yêu cầu

Ban kinh doanh cần theo dõi Net Revenue, Completed Orders và Target Attainment theo tuần, Region và Channel. Dashboard dùng trong họp điều hành. Regional Manager chỉ xem khu vực được phân quyền.

### 14.2. Kế hoạch theo giai đoạn

| Giai đoạn | Công việc | Đầu ra |
|---|---|---|
| Intake | Ghi yêu cầu, deadline, audience | Request record |
| Discovery | Xác nhận quyết định, KPI và filter | Report brief, KPI contract |
| Feasibility | Kiểm tra BigQuery view, target source, RLS | Source assessment |
| Design | Wireframe, model grain, interaction | Design spec |
| Build | Semantic model, measures, dashboard | Development version |
| QA | Reconciliation, RLS, freshness, performance | Test evidence |
| UAT | Regional Manager và Sales Director thử | UAT sign-off |
| Release | Deploy, smoke test, mở quyền | Production release |
| Operate | Monitor refresh, usage và issue | Runbook, support log |

### 14.3. Acceptance criteria mẫu

- Net Revenue khớp view tài chính đã duyệt theo kỳ và khu vực.
- Completed Orders chỉ đếm đơn có trạng thái được Finance/Sales thống nhất.
- Target Attainment dùng cùng kỳ và cùng currency.
- Regional Manager không xem được dữ liệu ngoài khu vực.
- Data As Of hiển thị đúng watermark.
- Dashboard tải trong ngưỡng đã được owner chấp nhận.
- Owner, support contact và refresh schedule được ghi trong tài liệu.

### 14.4. Quyết định tại các gate

- Gate 1: Sales Director xác nhận câu hỏi, KPI và audience.
- Gate 2: Data Owner xác nhận nguồn, quyền và chất lượng.
- Gate 3: BI Lead xác nhận QA đạt.
- Gate 4: Sales Director hoặc người được ủy quyền ký UAT.
- Release gate: release owner xác nhận connection, permission, rollback và smoke test.

## 15. Checklist từ yêu cầu đến phát hành

### Intake và Discovery

- [ ] Request có owner, mục tiêu và deadline.
- [ ] Quyết định kinh doanh và audience được xác định.
- [ ] KPI, grain, filter và đơn vị được thống nhất.
- [ ] Acceptance criteria có thể kiểm tra.
- [ ] Scope và ưu tiên được phê duyệt.

### Feasibility và Design

- [ ] Source, quyền và freshness được xác minh.
- [ ] Data quality và khoảng trống được ghi nhận.
- [ ] Model và relationship có grain rõ.
- [ ] Wireframe được audience review.
- [ ] Security và performance được xem xét từ đầu.

### Build và QA

- [ ] Data pipeline/model/report hoàn tất.
- [ ] KPI đối soát với nguồn.
- [ ] Functional test đạt.
- [ ] RLS/CLS và export được kiểm tra.
- [ ] Freshness và refresh được kiểm tra.
- [ ] Performance test đạt ngưỡng.
- [ ] Defect nghiêm trọng đã được xử lý.

### UAT và Release

- [ ] UAT có kịch bản và người phê duyệt.
- [ ] Sign-off ghi rõ version và giới hạn.
- [ ] Production credentials và permission đúng.
- [ ] Deployment và rollback plan sẵn sàng.
- [ ] Smoke test sau deploy đạt.
- [ ] Release note và hướng dẫn người dùng được gửi.

### Operate

- [ ] Owner và support contact được bàn giao.
- [ ] Runbook và lineage có sẵn.
- [ ] Refresh/freshness/error được monitor.
- [ ] Có lịch review usage và feedback.
- [ ] Change và retirement có quy trình.

## 16. Bài tập thực hành

Dùng tình huống Sales Performance Dashboard ở mục 14.

### Bài 1 — Viết report brief

Viết brief gồm mục tiêu, quyết định, audience, KPI, dimension, freshness, security và acceptance owner.

### Bài 2 — Phân loại yêu cầu

Phân loại các yêu cầu sau: tạo dashboard mới, thêm filter Channel, KPI Net Revenue thay đổi, refresh thất bại, xin quyền xem dữ liệu khách hàng và ngừng dashboard cũ.

### Bài 3 — KPI contract

Viết KPI contract cho Target Attainment. Nêu grain, numerator, denominator, currency, kỳ thời gian và quy tắc khi target bằng 0.

### Bài 4 — Feasibility assessment

BigQuery có doanh thu theo ngày và khu vực; target nằm trong Google Sheets theo tháng và khu vực. Nêu các kiểm tra grain, khóa, freshness, quyền và cách tổng hợp trước khi blend.

### Bài 5 — Acceptance criteria

Viết ít nhất sáu tiêu chí nghiệm thu có thể kiểm tra cho dashboard Sales.

### Bài 6 — Test plan

Thiết kế kiểm thử data validation, functional, security và performance. Mỗi nhóm nêu ít nhất hai trường hợp.

### Bài 7 — UAT và sign-off

Viết ba kịch bản UAT cho Sales Director và Regional Manager. Nêu ai có quyền sign-off và thông tin phải lưu.

### Bài 8 — Release và rollback

Lập release checklist và nêu ba điều kiện khiến nhóm phải rollback.

## 17. Gợi ý tự đối chiếu

### Bài 1

Brief cần nói rõ dashboard hỗ trợ điều chỉnh nguồn lực bán hàng theo khu vực; audience gồm Sales Director và Regional Manager; KPI gồm Net Revenue, Completed Orders, Target Attainment; dimension gồm Date, Region, Channel; freshness và RLS được nêu; Sales Director hoặc người được ủy quyền là acceptance owner.

### Bài 2

- Dashboard mới: New report.
- Thêm Channel: Enhancement/change request.
- Đổi Net Revenue: Metric change governance.
- Refresh thất bại: Defect/incident.
- Xin quyền khách hàng: Access request.
- Ngừng dashboard: Retirement request.

### Bài 3

Target Attainment = Net Revenue / Target Revenue. Cần xác định hai thành phần cùng kỳ, currency, Region và quy tắc điều chỉnh. Nếu Target Revenue = 0, trả BLANK/Not applicable hoặc trạng thái riêng theo chính sách; không tự trả vô cực hoặc 0% nếu chưa có định nghĩa.

### Bài 4

- BigQuery grain ngày × khu vực; target grain tháng × khu vực.
- Tổng hợp doanh thu về tháng × khu vực trước khi so sánh target.
- Kiểm tra khóa Region và calendar mapping.
- Xác nhận target duy nhất mỗi tháng × khu vực.
- Xác nhận timezone và định nghĩa doanh thu.
- Kiểm tra quyền BigQuery và Google Sheets.
- Kiểm tra freshness riêng cho hai nguồn.
- Đối soát tổng trước/sau blend để tránh nhân bản target.

### Bài 5

Ví dụ: Net Revenue khớp view chuẩn theo tháng/khu vực; filter Region hoạt động; target attainment đúng công thức; Regional Manager chỉ thấy vùng được cấp; timestamp freshness đúng; dashboard tải trong ngưỡng đã thống nhất; export không vượt quyền.

### Bài 6

- Data validation: tổng doanh thu đối soát; duplicate/orphan key và target grain.
- Functional: filter date/region; drill-through và export.
- Security: thử viewer North/South; kiểm tra export và hidden detail.
- Performance: đo mở trang; đo visual/query nặng và kiểm tra p95 khi có nhiều người dùng.

### Bài 7

Kịch bản có thể gồm xem tổng tuần, lọc Region, kiểm tra Target Attainment và xác nhận quyền vùng. Sales Director hoặc người được ủy quyền sign-off nghiệp vụ; lưu version, môi trường, ngày, kịch bản, kết quả, giới hạn và người duyệt.

### Bài 8

Release checklist gồm version, QA/UAT sign-off, connection, credentials, permissions, RLS, refresh, freshness, smoke test, release note và rollback. Rollback nếu KPI sai, quyền mở rộng ngoài dự kiến, hoặc dashboard/refresh không hoạt động trong giới hạn chấp nhận.

## Ghi nhớ để áp dụng

Một báo cáo BI production cần đi qua quy trình có đầu ra và người chịu trách nhiệm rõ ràng: intake, discovery, feasibility, design, build, QA, UAT, release và operate. Bắt đầu từ quyết định kinh doanh; chuẩn hóa KPI và acceptance criteria; xác minh nguồn, grain, quyền và freshness trước khi build.

QA phải bao gồm số liệu, chức năng, bảo mật và hiệu năng. UAT cần kịch bản và sign-off rõ ràng. Release cần production connection, quyền, smoke test và rollback plan. Sau phát hành, bàn giao owner, runbook, monitoring và quy trình change/retirement.

Trước khi phát hành, hãy xác nhận: **yêu cầu có gắn với quyết định cụ thể không? KPI và tiêu chí nghiệm thu đã được duyệt chưa? nguồn và quyền đã sẵn sàng chưa? QA và UAT có bằng chứng không? ai phê duyệt release? rollback, owner và monitoring đã sẵn sàng chưa?**
