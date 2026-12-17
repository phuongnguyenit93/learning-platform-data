# Bàn giao tài liệu kiến trúc, định nghĩa chỉ số và hướng dẫn vận hành

## Mục tiêu bài học

Một hệ thống báo cáo chỉ có thể được tiếp quản ổn định khi người khác hiểu hệ thống được xây dựng như thế nào, các chỉ số có ý nghĩa gì và phải xử lý ra sao khi refresh lỗi hoặc số liệu bất thường. Nếu kiến thức chỉ nằm trong đầu người phát triển, nhóm vận hành dễ phụ thuộc vào một cá nhân, việc điều tra sự cố kéo dài và thay đổi nhỏ có thể làm sai báo cáo mà không ai nhận ra.

Bàn giao BI cần một bộ tài liệu thống nhất, phục vụ cả người dùng nghiệp vụ, chủ sở hữu dữ liệu, analyst, developer và đội vận hành. Bộ tài liệu phải giải thích kiến trúc, luồng dữ liệu, dependency, bảo mật, metric, quy tắc mô hình, lịch cập nhật, SLA, quy trình xử lý sự cố và trách nhiệm sau phát hành.

Bài học này hướng dẫn **bàn giao tài liệu kiến trúc, định nghĩa chỉ số và hướng dẫn vận hành**. Bạn sẽ xây dựng handover package có cấu trúc, mô tả kiến trúc theo nhiều góc nhìn, ghi chép data dictionary và lineage, chuẩn hóa metric contract, viết runbook theo tình huống, xác định SLA và escalation, quản lý phiên bản tài liệu và tổ chức buổi bàn giao có nghiệm thu.

Sau bài học, bạn có thể:

- Xác định mục đích và đối tượng của từng loại tài liệu BI.
- Lập danh mục tài liệu bàn giao theo mức độ quan trọng.
- Mô tả context, logical architecture, physical architecture và deployment.
- Vẽ data flow, dependency và trust boundary.
- Ghi data dictionary, schema, grain, key và lineage.
- Viết metric definition có công thức, grain, filter, owner và ví dụ.
- Tài liệu hóa semantic model, relationship và refresh design.
- Ghi lại identity, access, RLS/CLS và secret reference an toàn.
- Viết runbook cho refresh failure, stale data, KPI mismatch, access issue và performance incident.
- Xác định SLA, alert, support owner và escalation path.
- Ghi nhận backup, restore, rollback, RTO/RPO theo quyết định được phê duyệt.
- Quản lý version, architecture decision và change history.
- Tổ chức walkthrough, chuyển giao quyền sở hữu và nghiệm thu.

Bài thuộc chương **Triển khai** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Nhóm BI bàn giao Sales Performance Dashboard cho đội vận hành dữ liệu và bộ phận Sales. Dashboard dùng BigQuery, một nguồn target theo tháng, semantic model và các trang phân tích theo Region/Channel. Người tiếp nhận cần biết dữ liệu đi qua đâu, Net Revenue được tính thế nào, ai được xem từng khu vực, refresh chạy khi nào và xử lý ra sao nếu số liệu sai hoặc dữ liệu quá hạn.

## 1. Vì sao cần handover package?

### 1.1. Bàn giao là chuyển giao khả năng vận hành

Bàn giao không chỉ là gửi file PBIX, workbook hoặc đường dẫn dashboard. Người tiếp nhận phải có khả năng:

- Hiểu mục đích nghiệp vụ và giới hạn của báo cáo.
- Tìm đúng nguồn và dependency.
- Giải thích KPI và đối soát kết quả.
- Xác định danh tính kết nối và quyền truy cập.
- Theo dõi refresh, freshness và hiệu năng.
- Xử lý sự cố thường gặp hoặc biết khi nào cần escalation.
- Thực hiện thay đổi theo quy trình.
- Khôi phục hoặc rollback theo kế hoạch đã duyệt.

### 1.2. Rủi ro khi thiếu tài liệu

| Thiếu sót | Hệ quả |
|---|---|
| Không có sơ đồ kiến trúc | Khó xác định hệ thống nào tạo hoặc tiêu thụ dữ liệu |
| Không có lineage | Khó biết dashboard bị ảnh hưởng khi nguồn thay đổi |
| KPI không có định nghĩa | Các nhóm tính cùng chỉ số theo cách khác nhau |
| Không ghi grain và relationship | Dễ join sai và nhân bản measure |
| Không có runbook | Sự cố phụ thuộc vào người phát triển cũ |
| Không ghi owner và escalation | Ticket bị chuyển vòng hoặc không ai xử lý |
| Không có change history | Không giải thích được vì sao số liệu thay đổi |
| Không có access documentation | Cấp quyền thừa hoặc không thể khôi phục kết nối |

### 1.3. Nguyên tắc của tài liệu tốt

- **Đúng và kiểm chứng được:** nội dung khớp hệ thống đang chạy.
- **Đủ để hành động:** chỉ rõ bước kiểm tra, owner và điều kiện hoàn tất.
- **Có người chịu trách nhiệm:** mỗi tài liệu quan trọng có owner và reviewer.
- **Có ngày cập nhật:** người đọc biết tài liệu còn hiệu lực hay không.
- **Dễ tìm:** có catalog, cấu trúc thư mục và tên nhất quán.
- **Không chứa bí mật:** chỉ tham chiếu secret manager hoặc credential ID.
- **Đồng bộ với thay đổi:** sửa kiến trúc, metric hoặc runbook thì cập nhật tài liệu tương ứng.

## 2. Thành phần của bộ tài liệu bàn giao

### 2.1. Handover index

Tạo một trang mục lục để người tiếp nhận biết tài liệu nào tồn tại và dùng trong tình huống nào.

| Tài liệu | Nội dung | Đối tượng chính |
|---|---|---|
| Solution overview | Mục tiêu, phạm vi, audience và giới hạn | Business owner, manager |
| Architecture document | Thành phần, luồng dữ liệu, deployment, security | Architect, engineer, operator |
| Data dictionary | Bảng, cột, kiểu dữ liệu, grain và key | Analyst, data engineer |
| Data lineage | Nguồn upstream đến report downstream | Data owner, steward, operator |
| Metric catalogue | Định nghĩa KPI và quy tắc tính | Business user, analyst |
| Semantic model guide | Fact, dimension, relationship, measure | BI developer, analyst |
| Security and access guide | Identity, permission, RLS/CLS và request flow | Admin, data owner |
| Refresh and SLA guide | Lịch chạy, watermark, freshness và alert | Operator, report owner |
| Runbook | Quy trình xử lý tình huống | Support, on-call |
| Release and rollback record | Version, deployment, smoke test, rollback | Release owner |
| Support and ownership | Owner, contact, escalation và giờ hỗ trợ | Tất cả nhóm |
| Change log / ADR | Quyết định kiến trúc và lịch sử thay đổi | Architect, maintainer |

Không phải dự án nào cũng cần mười hai tài liệu tách biệt. Có thể gộp tài liệu nhỏ vào một handbook, nhưng các nội dung cần tìm phải có cấu trúc rõ.

### 2.2. Thông tin đầu trang tài liệu

Mỗi tài liệu nên có metadata:

- Tên hệ thống hoặc report.
- Document ID.
- Version.
- Status: Draft, Reviewed, Approved, Deprecated.
- Owner.
- Reviewer/approver.
- Ngày tạo và ngày cập nhật.
- Phạm vi môi trường.
- Tài liệu liên quan.
- Phân loại thông tin và quyền truy cập.

Ví dụ:

~~~yaml
document:
  id: BI-SALES-ARCH-001
  title: Sales Performance Dashboard Architecture
  version: 1.2
  status: Approved
  owner: BI Platform Team
  reviewer: Data Architecture Lead
  approved_at: 2026-12-15
  environment: Production
  classification: Internal
  related_assets:
    - sales_semantic_model
    - sales_performance_dashboard
~~~

Đây là ví dụ cấu trúc metadata. Tên người, ngày phê duyệt và status trong dự án thật phải phản ánh quyết định thực tế.

### 2.3. Tài liệu bắt buộc và tài liệu theo rủi ro

Một dashboard đơn giản có thể cần solution overview, metric catalogue, source/refresh guide, access guide và support contact. Hệ thống quan trọng hoặc nhiều nguồn cần thêm architecture views, lineage, ADR, recovery plan, performance guide và runbook chi tiết.

Xác định mức tài liệu dựa trên business impact, độ nhạy dữ liệu, số dependency, số người dùng, SLA và mức phức tạp vận hành.

## 3. Tài liệu kiến trúc giải pháp

### 3.1. Solution overview

Bắt đầu bằng một trang trả lời:

- Hệ thống phục vụ quyết định nào?
- Ai sử dụng?
- KPI chính là gì?
- Dữ liệu đến từ đâu?
- Báo cáo được phát hành ở đâu?
- Tần suất cập nhật là bao lâu?
- Những gì nằm ngoài phạm vi?
- Owner nghiệp vụ và owner kỹ thuật là ai?

Viết cho người quản lý có thể hiểu mà không cần đọc sơ đồ kỹ thuật.

### 3.2. Context architecture

Context diagram mô tả hệ thống BI và các hệ thống bên ngoài tương tác với nó.

Ví dụ:

~~~mermaid
flowchart LR
    ERP["ERP / Order System"] --> WH["Data Warehouse"]
    TARGET["Target Planning Sheet"] --> WH
    WH --> MODEL["Semantic Model"]
    MODEL --> BI["BI Dashboard"]
    USERS["Sales / Finance Users"] --> BI
    IAM["Identity Provider"] --> BI
    BI --> AUDIT["Audit / Usage Logs"]
~~~

Sơ đồ cần có chú giải, owner hệ thống ngoài, giao thức hoặc loại kết nối nếu quan trọng. Không cần đưa mọi bảng vật lý vào context diagram.

### 3.3. Logical architecture

Logical architecture mô tả các lớp chức năng:

- Source systems.
- Ingestion/ELT.
- Raw/staging.
- Curated warehouse.
- Semantic layer.
- BI report/dashboard.
- Identity, security và monitoring.

Mỗi lớp cần nêu trách nhiệm và dữ liệu đầu vào/đầu ra. Ví dụ curated layer chuẩn hóa Order Status, currency và Region; semantic layer định nghĩa Net Revenue và Target Attainment.

### 3.4. Physical architecture

Physical architecture ghi công nghệ và tài nguyên triển khai thực tế:

- Cloud project/account/subscription.
- Warehouse/database và schema.
- Storage/bucket nếu có.
- Gateway/agent.
- BI workspace/site/project.
- Semantic model/dataset/extract.
- Scheduler/orchestrator.
- Network path và private endpoint.
- Logging/monitoring destination.

Không ghi password, token, private key hoặc connection string đầy đủ. Dùng resource ID và secret reference được kiểm soát.

### 3.5. Data flow và dependency

Sơ đồ data flow cần chỉ ra:

1. Nguồn nào tạo dữ liệu.
2. Job nào ingest.
3. Bảng nào được biến đổi.
4. Model nào đọc dữ liệu.
5. Report nào sử dụng metric.
6. Lịch chạy và dependency giữa các bước.
7. Watermark được cập nhật ở đâu.
8. Điểm kiểm soát chất lượng ở đâu.

Ví dụ:

~~~mermaid
flowchart TD
    A["Orders source"] --> B["Ingestion job"]
    T["Monthly targets"] --> C["Target load"]
    B --> D["Curated sales fact"]
    C --> E["Curated target fact"]
    D --> F["Sales semantic model"]
    E --> F
    F --> G["Sales Performance Dashboard"]
    D --> H["Quality and reconciliation tests"]
    E --> H
    H --> I["Release / freshness gate"]
~~~

Sơ đồ dependency phải phân biệt luồng dữ liệu với luồng điều khiển. Một job có thể phụ thuộc vào nhiều nguồn và chỉ được công bố khi các kiểm tra bắt buộc đạt.

### 3.6. Deployment architecture

Ghi rõ:

- Development, Test/UAT và Production.
- Cách promotion giữa môi trường.
- Connection và credential theo môi trường.
- Workspace/project/folder.
- Refresh schedule.
- Gateway cluster hoặc private connectivity.
- Người có quyền deploy.
- Smoke test sau deploy.
- Rollback version và điều kiện rollback.

Không dùng sơ đồ logical để thay cho deployment view. Hai sơ đồ trả lời hai câu hỏi khác nhau.

## 4. Tài liệu data dictionary và schema

### 4.1. Data dictionary

Data dictionary mô tả ý nghĩa của bảng và cột.

| Thuộc tính | Ý nghĩa |
|---|---|
| Table / View | Tên đối tượng |
| Column | Tên cột |
| Business description | Ý nghĩa nghiệp vụ |
| Data type | Kiểu dữ liệu |
| Nullable | Có thể NULL không |
| Key role | PK, FK, natural key hoặc non-key |
| Grain | Mức chi tiết liên quan |
| Allowed values | Miền giá trị hợp lệ |
| Sensitivity | Phân loại dữ liệu |
| Source | Hệ thống/cột nguồn |
| Transformation | Quy tắc biến đổi |

Ví dụ:

| Column | Kiểu | Mô tả | Quy tắc |
|---|---|---|---|
| order_id | STRING | Mã đơn hàng | Không NULL, duy nhất ở Orders |
| order_date | DATE | Ngày nghiệp vụ của đơn | Theo timezone nghiệp vụ đã thống nhất |
| region_key | STRING | Khóa khu vực | Tham chiếu Dim Region |
| net_revenue | NUMERIC | Doanh thu thuần | Theo metric contract |
| order_status | STRING | Trạng thái đơn | Dùng tập giá trị chuẩn |

### 4.2. Grain và key

Mỗi bảng cần một grain statement, ví dụ:

- Fact Orders: một dòng mỗi Order ID.
- Fact Order Lines: một dòng mỗi Order ID và Line ID.
- Fact Targets: một dòng mỗi tháng và Region.
- Dim Region: một dòng mỗi Region Key.

Ghi rõ primary key, foreign key, natural key và surrogate key. Nếu dimension có lịch sử SCD Type 2, giải thích business key, surrogate key, valid_from, valid_to và cách fact chọn đúng phiên bản.

### 4.3. Schema change

Tài liệu phải mô tả các thay đổi có thể phá vỡ downstream:

- Đổi tên hoặc xóa cột.
- Đổi kiểu dữ liệu.
- Đổi grain.
- Đổi quy tắc NULL.
- Thêm trạng thái mới.
- Thay khóa.
- Thay timezone hoặc currency.
- Thay đổi logic deduplication.

Ghi owner nguồn, cách thông báo, thời gian tương thích và quy trình kiểm thử trước khi thay đổi.

## 5. Data lineage và dependency

### 5.1. Lineage trả lời câu hỏi nào?

Lineage cho biết một KPI hoặc visual được tạo từ dữ liệu nào và đi qua những bước biến đổi nào.

Ví dụ Net Revenue có thể đi theo đường:

ERP Orders → Raw Orders → Curated Order Lines → Sales Semantic Model → Net Revenue Measure → Sales Dashboard.

Nếu Finance thay đổi cách xử lý refund, lineage giúp xác định bảng, measure và report phải kiểm tra lại.

### 5.2. Ghi lineage ở cấp phù hợp

Có thể ghi ở các mức:

- System-level: hệ thống nguồn đến nền tảng BI.
- Dataset-level: bảng/view/model/report.
- Column-level: cột nguồn đến cột đích.
- Metric-level: KPI đến trường và quy tắc tính.
- Operational-level: job, schedule và downstream dependency.

Ưu tiên chi tiết hơn cho KPI trọng yếu, dữ liệu nhạy cảm và luồng có nhiều dependency.

### 5.3. Ví dụ lineage table

| Asset đích | Nguồn | Biến đổi | Owner |
|---|---|---|---|
| Curated Sales Fact | ERP Orders | Chuẩn hóa status, date, currency | Data Engineering |
| Curated Targets | Target Planning | Chuẩn hóa Month và Region | Sales Operations |
| Net Revenue | Sales Fact | Trừ discount và refund theo policy | Finance |
| Target Attainment | Net Revenue + Targets | Revenue / Target | Finance / Sales |
| Sales Dashboard | Semantic Model | Filter và visual theo Region | BI Team |

### 5.4. Dependency inventory

Liệt kê upstream và downstream:

- Dataset upstream.
- Job hoặc pipeline.
- Semantic model.
- Report/dashboard.
- Scheduled subscription.
- Embedded link hoặc application.
- Owner và criticality.
- SLA và lịch cập nhật.

Không chỉ ghi đường dẫn report. Một thay đổi ở bảng nguồn có thể ảnh hưởng nhiều report hoặc tác vụ downstream.

## 6. Metric catalogue và metric contract

### 6.1. Vì sao cần định nghĩa chỉ số?

Tên KPI không đủ để xác định phép tính. “Doanh thu” có thể là gross sales, net revenue, invoiced revenue, cash collected hoặc recognized revenue. Nếu không thống nhất, các nhóm có thể so sánh những đại lượng khác nhau.

Metric contract giúp mọi người hiểu KPI theo cùng một quy tắc và biết ai có quyền phê duyệt thay đổi.

### 6.2. Thành phần metric contract

Mỗi metric quan trọng nên có:

- Metric ID và tên hiển thị.
- Business definition.
- Formula.
- Grain nguồn.
- Grain báo cáo được phép.
- Numerator/denominator nếu là tỷ lệ.
- Aggregation behavior.
- Dimension và filter được hỗ trợ.
- Exclusion, refund, cancellation và late-arriving rule.
- Currency, unit và timezone.
- Data source và lineage.
- Owner, steward và approver.
- Effective date và version.
- Ví dụ tính và expected result.
- Known limitation.

### 6.3. Ví dụ Net Revenue

| Thuộc tính | Định nghĩa minh họa |
|---|---|
| Metric ID | FIN-NET-REV-001 |
| Tên | Net Revenue |
| Định nghĩa | Giá trị bán hàng sau discount và refund theo chính sách Finance |
| Grain nguồn | Order line đã chuẩn hóa |
| Công thức | Gross line amount − discount − refund amount được ghi nhận |
| Đơn vị | VND |
| Aggregation | SUM ở grain hợp lệ |
| Date basis | Accounting date hoặc business date theo policy |
| Owner | Finance |
| Steward | Finance Data Steward |
| Version | 1.0 |
| Giới hạn | Không đồng nghĩa với cash collected |

Công thức thực tế phải khớp chính sách tài chính và cách ghi nhận refund. Ví dụ này chỉ minh họa cách tài liệu hóa, không thay thế quyết định nghiệp vụ.

### 6.4. Ví dụ Target Attainment

Target Attainment = Net Revenue / Target Revenue.

Metric contract cần xác định:

- Net Revenue và Target có cùng kỳ không?
- Hai thành phần có cùng currency không?
- Target ở grain Month × Region hay Month × Region × Channel?
- Nếu target bằng 0 thì kết quả là blank, N/A hay một trạng thái riêng?
- Target được phân bổ thế nào khi người dùng lọc theo Channel?
- Target thay đổi sau khi tháng bắt đầu có restate báo cáo lịch sử không?

Không chia target tháng cho từng ngày hoặc từng channel nếu chưa có quy tắc phân bổ được duyệt.

### 6.5. Aggregation behavior

Không phải mọi metric đều có thể cộng:

- Revenue thường additive theo dimension phù hợp.
- Distinct customer count thường non-additive qua thời gian.
- Average cần numerator và denominator để tổng hợp đúng.
- Ratio không được cộng hoặc lấy trung bình đơn giản nếu trọng số khác nhau.
- Snapshot balance cần chọn thời điểm hoặc quy tắc closing balance.

Metric catalogue cần ghi cách tổng hợp để người dùng self-service không tính sai grand total.

### 6.6. Metric change control

Khi đổi định nghĩa:

1. Ghi metric ID và version hiện tại.
2. Nêu lý do nghiệp vụ.
3. So sánh công thức cũ và mới.
4. Phân tích ảnh hưởng lịch sử.
5. Xác định report và semantic model phụ thuộc.
6. Xin owner phê duyệt.
7. Chọn ngày hiệu lực.
8. Cập nhật metric catalogue và test.
9. Thông báo người dùng.
10. Lưu change record.

Không ghi đè định nghĩa cũ nếu người dùng cần giải thích chênh lệch lịch sử.

## 7. Tài liệu semantic model và logic báo cáo

### 7.1. Model overview

Mô tả:

- Fact và dimension.
- Grain từng bảng.
- Relationship và cardinality.
- Primary key, foreign key.
- Filter direction.
- Role-playing dimensions.
- Bridge table và many-to-many.
- SCD và temporal join.
- Các measure và calculated field quan trọng.

### 7.2. Metric-to-field mapping

| Metric | Trường nguồn | Bảng | Logic |
|---|---|---|---|
| Net Revenue | net_revenue | Fact Sales | SUM theo metric contract |
| Completed Orders | order_id, status | Fact Orders | Đếm Order ID hợp lệ |
| Target Attainment | Net Revenue, Target | Sales/Target model | Tỷ lệ có trọng số |
| Units Sold | quantity | Fact Order Lines | SUM Quantity |

Bảng mapping giúp người bảo trì truy ra trường và model thực hiện metric. Nếu measure được tính ở nhiều lớp, ghi rõ lớp authoritative.

### 7.3. Filter và security context

Ghi các filter mặc định, date basis, timezone, access filter, RLS/CLS và cách filter truyền giữa bảng.

Ví dụ Regional Manager chỉ được xem Region đã được gán. Ghi nơi enforcement thực hiện: database policy, semantic model hoặc nền tảng BI. Không mô tả filter trên chart như một biện pháp bảo mật.

### 7.4. Refresh và cache

Ghi:

- Import/Extract, DirectQuery/Live hoặc kết nối tương ứng.
- Refresh schedule.
- Dependency trước khi refresh model.
- Incremental refresh policy.
- Data-as-of watermark.
- Cache behavior và giới hạn.
- Retry và timeout.
- Điều kiện report-ready.

Phân biệt batch completion, source watermark, model refresh và dashboard query time.

## 8. Tài liệu bảo mật và quyền truy cập

### 8.1. Identity và credentials

Ghi:

- Runtime identity.
- Database principal hoặc service account.
- Loại authentication.
- Secret manager reference.
- Owner và rotation policy.
- Gateway/service identity.
- Network path và TLS requirement.

Không ghi password, access token, refresh token, private key hoặc secret value vào tài liệu.

### 8.2. Ma trận quyền

| Nhóm | Report | Semantic model | Source data | RLS |
|---|---|---|---|---|
| Executive Viewer | View | Query | Theo thiết kế credential | Phạm vi được duyệt |
| Regional Manager | View | Query | Không mặc định có quyền trực tiếp | Chỉ Region được gán |
| BI Analyst | Create trong workspace | Build/Explore theo quyền | View dữ liệu được duyệt | Test theo vai trò |
| Platform Admin | Admin nền tảng | Admin kỹ thuật | Không mặc định cần đọc nghiệp vụ | Quản trị policy |

Ma trận thật cần theo cấu hình của tổ chức và từng nền tảng.

### 8.3. Quy trình cấp và thu hồi quyền

Tài liệu hóa:

1. Nơi gửi access request.
2. Thông tin cần cung cấp.
3. Data owner phê duyệt.
4. Nhóm nào thực hiện cấp quyền.
5. Thời hạn quyền.
6. Cách kiểm tra sau cấp.
7. Cách thu hồi khi đổi vai trò hoặc nghỉ việc.
8. Nơi lưu audit evidence.

### 8.4. Dữ liệu nhạy cảm

Ghi classification, masking, export/download policy, retention và nơi lưu file extract. Tài liệu cần cho biết ai có thể tải dữ liệu và có được chia sẻ ra ngoài workspace hay không.

## 9. Hướng dẫn vận hành và runbook

### 9.1. Runbook khác gì tài liệu kiến trúc?

Architecture document giải thích hệ thống được thiết kế và kết nối ra sao. Runbook hướng dẫn người vận hành làm gì khi có sự kiện cụ thể.

Một runbook tốt gồm:

- Trigger hoặc triệu chứng.
- Phạm vi và mức độ ảnh hưởng.
- Điều kiện tiên quyết và quyền cần có.
- Bước kiểm tra.
- Hành động khôi phục.
- Điều kiện dừng/escalation.
- Bước xác nhận phục hồi.
- Cách đóng incident và ghi nhận.

### 9.2. Runbook: refresh thất bại

**Triệu chứng:** semantic model hoặc extract refresh báo Failed.

**Thực hiện:**

1. Ghi report/model, run ID, thời điểm và lỗi.
2. Kiểm tra pipeline upstream đã hoàn tất chưa.
3. Kiểm tra credentials, token expiry và database availability.
4. Kiểm tra gateway health, network và connector.
5. Xác định lỗi dữ liệu, schema change, timeout hay permission.
6. Không chạy retry liên tục nếu chưa biết nguyên nhân hoặc có nguy cơ nhân đôi dữ liệu.
7. Khắc phục theo loại lỗi; nếu cần rollback schema/model, theo change procedure.
8. Chạy lại theo thứ tự dependency.
9. Xác nhận refresh SUCCESS và watermark tiến đúng.
10. Mở dashboard bằng viewer và đối soát KPI.
11. Ghi nguyên nhân, thời gian phục hồi và hành động phòng ngừa.

**Escalate khi:** lỗi quyền cần admin, nguồn ngừng hoạt động, dữ liệu sai diện rộng hoặc vượt SLA đã cam kết.

### 9.3. Runbook: dữ liệu quá hạn

**Triệu chứng:** freshness status là AGING hoặc STALE.

1. Kiểm tra data-as-of watermark.
2. Kiểm tra latest run và last successful batch.
3. Phân biệt pipeline FAILED với nguồn không có giao dịch mới.
4. Kiểm tra ingestion, dependency và late-arriving data.
5. Kiểm tra model refresh và connector cache.
6. Xác định KPI/dashboard bị ảnh hưởng.
7. Thông báo owner và người dùng theo mức độ.
8. Khôi phục pipeline hoặc backfill theo quy trình.
9. Xác nhận watermark tiến, dashboard query dữ liệu mới và KPI khớp.
10. Đóng cảnh báo sau khi có bằng chứng phục hồi.

Không đổi freshness thành FRESH chỉ vì job mới nhất báo SUCCESS; cần xác nhận watermark.

### 9.4. Runbook: KPI không khớp

**Triệu chứng:** dashboard và nguồn chuẩn cho kết quả khác nhau.

1. Ghi metric, filter, kỳ và giá trị chênh lệch.
2. Xác nhận metric version và ngày hiệu lực.
3. So sánh date basis, currency, timezone và status filter.
4. Kiểm tra grain, duplicate key và orphan key.
5. Kiểm tra join fanout và relationship.
6. Tính lại metric ở bảng nguồn hoặc view chuẩn.
7. Kiểm tra cache và thời điểm refresh.
8. Xác định lớp phát sinh sai lệch: source, transformation, semantic model hay visual.
9. Sửa theo change control và regression test.
10. Đối soát lại với business owner.

Không sửa số trên visual để làm cho nó khớp nếu chưa xác định nguyên nhân.

### 9.5. Runbook: truy cập bị từ chối

1. Ghi user, report, data source và thời điểm.
2. Xác định lỗi nằm ở report permission, semantic model, connector hay database.
3. Kiểm tra identity thực tế chạy truy vấn.
4. Kiểm tra group membership, token/consent và credential expiry.
5. Kiểm tra RLS/CLS và access filter.
6. Xác nhận request đã được owner phê duyệt.
7. Chỉ cấp quyền tối thiểu qua quy trình.
8. Kiểm tra lại bằng đúng user.
9. Ghi audit và đóng ticket.

Không gửi password qua chat hoặc yêu cầu người dùng dùng chung tài khoản của analyst.

### 9.6. Runbook: báo cáo chậm

1. Ghi trang, visual, thao tác và điều kiện filter.
2. Đo baseline và phân biệt cold/warm cache.
3. Lấy generated SQL hoặc query history.
4. Kiểm tra source execution, queue và query plan.
5. Kiểm tra model grain, relationship, measure và fanout.
6. Kiểm tra số dòng truyền, gateway và network.
7. Kiểm tra visual count, marks và render time.
8. Thử một thay đổi mỗi lần.
9. Đo lại và đối soát KPI.
10. Ghi kết quả hoặc escalation cho platform/database owner.

## 10. SLA, monitoring và escalation

### 10.1. Phân loại mức độ dịch vụ

SLA nên phản ánh mức độ quan trọng và khả năng vận hành, không chỉ là một con số refresh.

Có thể định nghĩa:

- Data freshness target.
- Refresh success target.
- Report availability.
- Response time cho incident.
- Resolution/restore target.
- Support hours.
- Planned maintenance window.

Không cam kết 24/7 nếu tổ chức không có lịch trực và nguồn lực hỗ trợ tương ứng.

### 10.2. Ví dụ SLA catalogue

| Tài sản | Freshness target | Support window | Owner |
|---|---|---|---|
| Sales Executive Dashboard | Trong 2 giờ | Giờ làm việc | BI Operations |
| Finance Month-end | Theo lịch đóng kỳ | Theo lịch Finance | Finance Data Owner |
| Ad hoc Analysis | Theo thỏa thuận | Không có SLA production | Requester |

Các giá trị chỉ là ví dụ. SLA chính thức cần được business owner và service owner phê duyệt.

### 10.3. Monitoring

Theo dõi tối thiểu:

- Pipeline status.
- Last successful run.
- Data-as-of watermark.
- Freshness age.
- Row count và quality test.
- Model refresh status.
- Query duration và timeout.
- Report availability.
- Access/authentication failures.
- Usage và export bất thường.

### 10.4. Escalation matrix

| Mức | Ví dụ | Hành động |
|---|---|---|
| P1 / Critical | Báo cáo điều hành sai diện rộng hoặc lộ dữ liệu | Báo ngay incident owner và security/data owner |
| P2 / High | Dashboard quan trọng quá SLA hoặc refresh thất bại liên tục | Escalate BI Operations và data source owner |
| P3 / Normal | Một visual lỗi, có cách xem thay thế | Ghi ticket và xử lý theo support SLA |
| P4 / Request | Thêm filter hoặc yêu cầu phân tích mới | Đưa vào backlog/change process |

Tổ chức cần định nghĩa tiêu chí severity, người nhận, thời gian phản hồi và kênh liên lạc thực tế. Không ghi số điện thoại hoặc địa chỉ cá nhân trong tài liệu chia sẻ rộng nếu không cần thiết.

## 11. Backup, restore và rollback

### 11.1. Phân biệt backup và rollback

- Backup bảo vệ khả năng khôi phục tài sản hoặc dữ liệu sau mất mát.
- Rollback đưa ứng dụng/model/report về phiên bản trước sau một thay đổi lỗi.
- Rebuild là tạo lại tài sản từ mã nguồn, pipeline hoặc cấu hình đã version hóa.

Một bản PBIX hoặc workbook cũ không nhất thiết là backup đầy đủ nếu thiếu source model, credential, schedule và quyền.

### 11.2. Những gì cần bảo vệ

- Source code và transformation.
- Semantic model và report definition.
- Configuration không chứa secret.
- Metric catalogue và data dictionary.
- Deployment artifacts.
- Connection metadata/secret references.
- Pipeline orchestration definitions.
- Access policy và group mapping.
- Runbook và architecture documents.

Dữ liệu warehouse cần backup theo chính sách của nền tảng dữ liệu và mức criticality.

### 11.3. RTO và RPO

- RTO (Recovery Time Objective): thời gian mục tiêu để khôi phục dịch vụ.
- RPO (Recovery Point Objective): mức mất dữ liệu tối đa tính theo thời gian mà tổ chức chấp nhận.

RTO/RPO phải do business/service owner và nhóm vận hành phê duyệt. Không tự đặt giá trị trong handover chỉ để hoàn thiện biểu mẫu.

### 11.4. Recovery test

Ghi:

- Kịch bản thử.
- Tài sản và dữ liệu phục hồi.
- Người thực hiện.
- Ngày thử.
- Thời gian phục hồi thực tế.
- Điểm dữ liệu khôi phục.
- Kết quả đối soát.
- Vấn đề còn tồn tại.

Nếu chưa từng thử restore, ghi rõ “chưa kiểm thử”, không tuyên bố quy trình đã được xác nhận.

## 12. Quản lý phiên bản, ADR và chất lượng tài liệu

### 12.1. Versioning

Mỗi tài liệu có version và change log. Ví dụ:

| Version | Ngày | Thay đổi | Người cập nhật | Reviewer |
|---|---|---|---|---|
| 1.0 | 2026-10-01 | Bản phát hành đầu | BI Team | Data Owner |
| 1.1 | 2026-11-15 | Thêm metric Target Attainment | BI Analyst | Finance Owner |
| 1.2 | 2026-12-15 | Cập nhật refresh SLA | BI Operations | Service Owner |

Ngày và người trong ví dụ không đại diện cho lịch sử dự án thật.

### 12.2. Architecture Decision Record

ADR ghi quyết định kiến trúc quan trọng:

- Context: vấn đề hoặc bối cảnh.
- Decision: lựa chọn đã chốt.
- Alternatives: phương án đã cân nhắc.
- Consequences: lợi ích, trade-off và rủi ro.
- Owner và ngày quyết định.
- Status: Proposed, Accepted, Superseded.

Ví dụ: chọn Import/Extract thay cho DirectQuery vì dashboard overview ưu tiên tốc độ và freshness 2 giờ là chấp nhận được. ADR phải ghi cả trade-off về độ mới và refresh operation.

### 12.3. Source of truth cho tài liệu

Chọn một vị trí chính thức cho từng loại tài liệu. Có thể lưu Markdown/architecture-as-code trong Git, catalog trong data catalog và runbook trong knowledge base vận hành, nhưng phải có index liên kết và owner.

Không để nhiều bản sao cùng được coi là authoritative. Khi xuất PDF hoặc gửi email, ghi version và đường dẫn tới bản gốc.

### 12.4. Review định kỳ

Tài liệu cần được review khi:

- Source hoặc schema thay đổi.
- KPI hoặc metric version thay đổi.
- Có thay đổi identity, permission hoặc network.
- Refresh schedule/SLA thay đổi.
- Có incident nghiêm trọng.
- Report được chuyển owner.
- Có nền tảng hoặc connector mới.
- Đến kỳ review định kỳ.

Tài liệu sai còn nguy hiểm hơn tài liệu thiếu vì người vận hành có thể làm theo hướng dẫn đã lỗi thời.

## 13. Tổ chức buổi handover và nghiệm thu

### 13.1. Chuẩn bị

Trước buổi bàn giao:

- Gửi handover index.
- Xác nhận người tiếp nhận và vai trò.
- Cấp quyền đọc tài liệu và môi trường cần thiết.
- Chuẩn bị dashboard demo và data sample phù hợp.
- Chuẩn bị runbook và tình huống giả lập.
- Ghi danh sách câu hỏi mở.
- Xác định người có quyền ký nghiệm thu.

Không gửi secret hoặc dữ liệu nhạy cảm trong slide bàn giao.

### 13.2. Nội dung walkthrough

Một buổi walkthrough có thể đi theo thứ tự:

1. Mục tiêu nghiệp vụ và audience.
2. Architecture context và data flow.
3. Nguồn, schema, grain và lineage.
4. Metric catalogue và ví dụ đối soát.
5. Semantic model và report navigation.
6. Identity, access và RLS/CLS.
7. Refresh, watermark và SLA.
8. Demo một runbook xử lý sự cố.
9. Deployment, rollback và recovery.
10. Owner, support và escalation.

### 13.3. Kiểm tra khả năng tiếp quản

Không chỉ hỏi người tiếp nhận đã đọc tài liệu chưa. Yêu cầu họ thực hiện một số thao tác:

- Tìm nguồn của một KPI.
- Giải thích công thức và grain.
- Kiểm tra data-as-of.
- Tìm log của một lần refresh.
- Xác định owner khi quyền bị từ chối.
- Thực hiện bước đầu của runbook trong môi trường phù hợp.
- Xác định version và cách rollback.

Đây là kiểm tra khả năng vận hành, không phải yêu cầu người tiếp nhận tự thực hiện thay đổi production trong buổi đào tạo.

### 13.4. Handover acceptance

Biên bản nghiệm thu cần ghi:

- Hệ thống/report và version.
- Tài liệu đã bàn giao.
- Owner cũ và owner mới.
- Quyền và môi trường đã kiểm tra.
- Runbook đã walkthrough.
- SLA và escalation đã xác nhận.
- Known issues và accepted limitations.
- Hạng mục còn thiếu, người xử lý và deadline.
- Người bàn giao, người tiếp nhận và người phê duyệt.
- Ngày hiệu lực chuyển giao.

Không đánh dấu hoàn tất nếu chưa có người nhận trách nhiệm vận hành hoặc chưa thống nhất các vấn đề tồn đọng quan trọng.

## 14. Ví dụ handover package cho Sales Performance Dashboard

### 14.1. Danh mục bàn giao

| ID | Tài liệu | Nội dung cụ thể |
|---|---|---|
| H01 | Solution Overview | Mục tiêu, audience, KPI, phạm vi |
| H02 | Architecture | BigQuery, target source, semantic model, BI workspace |
| H03 | Data Dictionary | Orders, Order Lines, Targets, Region |
| H04 | Lineage | Nguồn đến curated model và dashboard |
| H05 | Metric Catalogue | Net Revenue, Completed Orders, Target Attainment |
| H06 | Security Guide | Viewer groups, Regional RLS, service identity |
| H07 | Refresh Guide | Schedule, watermark, freshness SLA |
| H08 | Runbook | Refresh failure, stale data, KPI mismatch, access issue |
| H09 | Release Record | Version, UAT, smoke test, rollback |
| H10 | Support Matrix | BI Operations, Sales Owner, Data Owner |

### 14.2. Metric handover sample

| Metric | Công thức | Grain | Owner |
|---|---|---|---|
| Net Revenue | Gross − Discount − Refund theo policy | Order line | Finance |
| Completed Orders | Đếm đơn có trạng thái được duyệt | Order | Sales Operations |
| Target Attainment | Net Revenue / Target Revenue | Month × Region | Sales + Finance |

Khi so sánh với Target, doanh thu cần được tổng hợp về cùng Month × Region. Không join fact order-line với target tháng trực tiếp ở grain khác mà không aggregate trước.

### 14.3. Vận hành

- Refresh pipeline theo lịch đã duyệt.
- Kiểm tra latest run và watermark.
- Chỉ công bố report-ready khi Orders và Targets đạt điều kiện.
- Đối soát Net Revenue với view chuẩn.
- Kiểm tra Regional RLS bằng tài khoản viewer.
- Escalate lỗi nguồn cho data owner; lỗi report cho BI Operations.
- Ghi incident và cập nhật runbook nếu xuất hiện tình huống mới.

### 14.4. Nghiệm thu

Người nhận phải có thể tìm được owner, giải thích ba metric, xác định nguồn upstream, kiểm tra freshness, chạy theo runbook refresh failure trong môi trường test và biết cách yêu cầu rollback. Các quyền production được xác nhận theo quy trình access riêng.

## 15. Checklist bàn giao

### Architecture và data

- [ ] Solution overview mô tả mục tiêu và phạm vi.
- [ ] Context, logical, physical và deployment view cập nhật.
- [ ] Data flow và dependency có owner.
- [ ] Data dictionary có grain, key và schema.
- [ ] Lineage nối source đến report.
- [ ] Schema change và dependency impact được ghi.

### Metrics và semantic model

- [ ] KPI có metric ID, definition, formula và owner.
- [ ] Grain, aggregation và date basis được ghi.
- [ ] Currency, timezone, refund và exclusion rules rõ.
- [ ] Metric-to-field mapping có sẵn.
- [ ] Relationship và filter behavior được mô tả.
- [ ] Metric version và change history được lưu.

### Security và operations

- [ ] Identity, connection và secret reference được ghi an toàn.
- [ ] Permission, RLS/CLS và access workflow rõ.
- [ ] Refresh schedule, watermark và SLA được ghi.
- [ ] Runbook cho sự cố phổ biến đã được review.
- [ ] Monitoring, alert, owner và escalation có sẵn.
- [ ] Backup, rollback và recovery status được nêu trung thực.

### Handover và ownership

- [ ] Tài liệu có owner, version, status và ngày review.
- [ ] Handover index trỏ tới bản chính thức.
- [ ] Buổi walkthrough đã thực hiện.
- [ ] Người nhận đã thực hành các thao tác cơ bản.
- [ ] Known issues và limitation được chấp nhận.
- [ ] Owner mới và support contact được xác nhận.
- [ ] Biên bản nghiệm thu có người phê duyệt.

## 16. Bài tập thực hành

Dùng tình huống Sales Performance Dashboard ở phần mở đầu.

### Bài 1 — Lập handover index

Đề xuất tối thiểu tám tài liệu cần bàn giao. Ghi đối tượng sử dụng và câu hỏi mà từng tài liệu trả lời.

### Bài 2 — Chọn architecture views

Giải thích khi nào cần context diagram, logical architecture, physical architecture, deployment view và data flow. Nêu một nội dung không nên đưa vào tài liệu chia sẻ rộng.

### Bài 3 — Viết metric contract

Tạo metric contract cho Net Revenue gồm definition, formula, grain, unit, date basis, aggregation, owner, version và limitation.

### Bài 4 — Lineage và impact analysis

Net Revenue được dùng trong Sales Dashboard, Finance Monthly Report và Regional Scorecard. Nếu quy tắc refund thay đổi, hãy liệt kê các tài sản và owner cần review.

### Bài 5 — Viết runbook

Viết các bước xử lý khi refresh thất bại và dashboard hiển thị dữ liệu quá hạn. Nêu điều kiện xác nhận phục hồi.

### Bài 6 — SLA và escalation

Đề xuất các trường cần có trong SLA catalogue và escalation matrix. Giải thích vì sao không thể chỉ ghi một con số refresh interval.

### Bài 7 — Recovery và versioning

Phân biệt backup, rollback và rebuild. Nêu RTO/RPO phải được xác định bởi ai và bằng chứng nào cần có sau recovery test.

### Bài 8 — Handover acceptance

Thiết kế checklist cho buổi bàn giao. Nêu ít nhất năm thao tác người tiếp nhận cần thực hiện để chứng minh có thể tiếp quản.

## 17. Gợi ý tự đối chiếu

### Bài 1

Có thể gồm Solution Overview, Architecture, Data Dictionary, Data Lineage, Metric Catalogue, Semantic Model Guide, Security/Access Guide, Refresh/SLA Guide, Runbook, Release/Rollback Record và Support Matrix. Mỗi tài liệu phải có owner và vị trí bản chính thức.

### Bài 2

- Context: hệ thống BI và các bên ngoài.
- Logical: các lớp chức năng và trách nhiệm.
- Physical: dịch vụ, database, project, gateway và tài nguyên thật.
- Deployment: môi trường, kết nối, promotion và release.
- Data flow: dữ liệu di chuyển và biến đổi qua các bước.

Không đưa password, token, private key hoặc dữ liệu nhạy cảm vào sơ đồ chia sẻ rộng.

### Bài 3

Net Revenue cần nêu định nghĩa sau discount/refund theo policy Finance; công thức; grain order line; unit VND; date basis; SUM ở grain hợp lệ; owner Finance; version và ngày hiệu lực; limitation không đồng nghĩa cash collected.

### Bài 4

Review ERP/source owner, curated sales fact, transformation refund, semantic model, metric catalogue, Sales Dashboard, Finance Monthly Report, Regional Scorecard và các test reconciliation. Finance owner phê duyệt định nghĩa mới; BI/data team đánh giá kỹ thuật và downstream.

### Bài 5

Refresh failure: ghi run ID, kiểm tra upstream, credentials, gateway, schema và query error; sửa nguyên nhân; chạy lại theo dependency; xác nhận SUCCESS, watermark tiến, dashboard mới và KPI đối soát.

Stale data: xác nhận watermark, last success, late data, model refresh và cache; xác định KPI bị ảnh hưởng; thông báo owner; khôi phục/backfill; chỉ đóng alert khi watermark tiến và report đọc dữ liệu mới.

### Bài 6

SLA catalogue nên có asset, criticality, freshness target, refresh success target, availability, support hours, response/restore target, owner và maintenance window. Escalation cần severity, trigger, recipient role, channel, response target và closure criteria.

### Bài 7

Backup tạo khả năng khôi phục; rollback quay về version trước; rebuild tái tạo từ source/config đã version hóa. Business/service owner cùng nhóm vận hành xác định RTO/RPO. Recovery test cần ngày, người thực hiện, thời gian phục hồi, điểm dữ liệu, kết quả đối soát và vấn đề tồn tại.

### Bài 8

Người nhận nên thực hiện: tìm source của KPI, giải thích grain và công thức, kiểm tra watermark, tìm log refresh, xác định owner access, đi qua runbook trên môi trường test và xác định version rollback. Biên bản ghi report/version, tài liệu, owner mới, known issues, sign-off và ngày hiệu lực.

## Ghi nhớ để áp dụng

Bàn giao BI là chuyển giao khả năng hiểu, vận hành và thay đổi hệ thống. Handover package cần có solution overview, architecture views, data dictionary, lineage, metric catalogue, semantic model guide, security/access guide, refresh/SLA guide, runbook, release record và support matrix. Mỗi tài liệu phải có owner, version, status, ngày cập nhật và vị trí bản chính thức.

Định nghĩa metric cần nêu công thức, grain, aggregation, date basis, đơn vị, ngoại lệ và owner. Runbook cần chỉ rõ triệu chứng, bước kiểm tra, hành động, escalation và điều kiện đóng sự cố. SLA, RTO/RPO và quyền truy cập phải được người có thẩm quyền phê duyệt; không tự điền giá trị giả định thành cam kết.

Buổi handover cần có walkthrough và thao tác thực hành. Chỉ nghiệm thu khi người nhận tìm được nguồn, giải thích KPI, kiểm tra freshness, xử lý tình huống cơ bản, biết đường escalation và xác nhận trách nhiệm vận hành.

Trước khi kết thúc bàn giao, hãy xác nhận: **kiến trúc và lineage có phản ánh hệ thống đang chạy không? metric có định nghĩa và owner không? runbook có thể làm theo không? SLA và recovery đã được phê duyệt chưa? tài liệu có version và bản chính thức không? người nhận đã chứng minh có thể tiếp quản chưa?**
