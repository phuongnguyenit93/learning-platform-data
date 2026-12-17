# Sao lưu, phục hồi và kiểm tra khả năng khôi phục tài sản BI

## Mục tiêu bài học

Một hệ thống BI không chỉ gồm dashboard. Nó còn có định nghĩa metric, semantic model, pipeline, cấu hình kết nối, lịch refresh, quyền truy cập, extract, dữ liệu warehouse và tài liệu vận hành. Nếu chỉ lưu một bản PDF hoặc file báo cáo, tổ chức có thể xem lại giao diện nhưng không thể tái tạo phép tính, khôi phục refresh hay đưa dịch vụ trở lại trạng thái hoạt động.

Sao lưu (backup) tạo bản có thể dùng để phục hồi khi tài sản bị xóa, hỏng, thay đổi sai hoặc nền tảng gặp sự cố. Phục hồi (restore) đưa tài sản hoặc dữ liệu từ bản backup về môi trường đích. Kiểm tra khả năng khôi phục (recoverability test) chứng minh rằng bản backup có thể đọc, đúng phạm vi, đủ dependency và có thể khôi phục trong mục tiêu thời gian đã cam kết.

Bài học này hướng dẫn **sao lưu, phục hồi và kiểm tra khả năng khôi phục tài sản BI**. Bạn sẽ lập inventory, phân loại tài sản, chọn cơ chế backup, xác định RPO/RTO, quản lý retention và bản sao bất biến, xây dựng thứ tự restore theo dependency, kiểm tra tính toàn vẹn và quyền truy cập, tổ chức restore drill và lưu bằng chứng nghiệm thu.

Sau bài học, bạn có thể:

- Phân biệt backup, version control, replication, snapshot, export và archive.
- Xác định tài sản BI cần bảo vệ và mức độ quan trọng.
- Lập backup inventory có owner, nguồn, tần suất và retention.
- Chọn chiến lược full, incremental, snapshot hoặc point-in-time recovery phù hợp.
- Xác định RPO, RTO và retention theo yêu cầu nghiệp vụ.
- Bảo vệ backup bằng encryption, access control và immutability.
- Lập thứ tự phục hồi theo dependency.
- Khôi phục report, semantic model, pipeline, configuration, metadata và dữ liệu.
- Kiểm tra connection, credentials, schedule, permission và RLS/CLS sau restore.
- Đối soát dữ liệu và KPI sau khi phục hồi.
- Thực hiện restore drill trong môi trường cô lập.
- Ghi nhận bằng chứng, hạn chế và hành động khắc phục.

Bài thuộc chương **Vận hành** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Một thay đổi production làm hỏng semantic model và xóa nhầm một số định nghĩa measure trong Sales Performance Dashboard. Nhóm có file report version cũ, mã nguồn model trong Git, backup warehouse và cấu hình deployment. Cần xác định bản nào khôi phục được gì, thứ tự phục hồi ra sao và cách chứng minh dashboard sau restore cho ra kết quả đúng.

## 1. Phân biệt các cơ chế bảo vệ

### 1.1. Backup

Backup là bản sao được tạo để khôi phục tài sản hoặc dữ liệu sau khi mất mát, hỏng hoặc thay đổi ngoài ý muốn. Backup cần có phạm vi, thời điểm tạo, retention, owner và quy trình restore.

Backup không có giá trị chỉ vì job báo SUCCESS. Phải kiểm tra bản sao có thể đọc, đúng version và khôi phục được.

### 1.2. Version control

Version control lưu lịch sử thay đổi của các định nghĩa hoặc mã nguồn, ví dụ SQL, Python, dbt model, LookML, PBIP project hoặc cấu hình dạng text.

Version control giúp so sánh, review và quay lại commit trước. Nó không tự động bảo vệ toàn bộ dữ liệu warehouse, extract, credential, permission hoặc trạng thái dịch vụ BI.

### 1.3. Replication

Replication duy trì bản sao dữ liệu ở hệ thống hoặc vùng khác để tăng khả năng sẵn sàng hoặc giảm thời gian chuyển đổi. Replication có thể sao chép cả thao tác xóa hoặc dữ liệu đã bị ghi sai, nên không thay thế backup có lịch sử.

### 1.4. Snapshot và point-in-time recovery

Snapshot lưu trạng thái tại một thời điểm. Point-in-time recovery (PITR) cho phép phục hồi dữ liệu về một thời điểm trong khoảng retention được hỗ trợ.

Khả năng PITR phụ thuộc nền tảng, loại tài nguyên và cấu hình retention. Không giả định mọi bảng, object hoặc dịch vụ BI đều hỗ trợ cùng một khoảng thời gian.

### 1.5. Export và archive

Export tạo bản có thể trao đổi hoặc sử dụng ở nơi khác, ví dụ PDF, CSV, XLSX, PBIX, TWBX hoặc package triển khai. Archive lưu giữ tài sản trong thời gian dài theo mục đích kiểm toán hoặc lịch sử.

Export có thể thiếu connection, credential, refresh schedule, permission, lineage hoặc semantic behavior. Một file PDF chỉ giữ nội dung đã render; nó không phải bản backup có thể tái tạo dashboard.

### 1.6. So sánh

| Cơ chế | Mục tiêu chính | Giới hạn |
|---|---|---|
| Backup | Khôi phục tài sản/dữ liệu | Cần kiểm tra restore và retention |
| Version control | Lịch sử mã và định nghĩa | Không bảo vệ toàn bộ runtime/data |
| Replication | Sẵn sàng và sao chép | Có thể sao chép lỗi hoặc xóa nhầm |
| Snapshot/PITR | Khôi phục trạng thái theo thời điểm | Phụ thuộc khả năng và cửa sổ retention |
| Export | Trao đổi hoặc lưu bản tĩnh/package | Có thể thiếu dependency và quyền |
| Archive | Lưu giữ dài hạn | Không nhất thiết phục hồi nhanh được |

## 2. Xác định phạm vi tài sản BI cần bảo vệ

### 2.1. Tài sản ứng dụng và báo cáo

- Dashboard, report và workbook definitions.
- Semantic model, dataset và measure.
- Calculated field, DAX, SQL, M query và LookML.
- Theme, template, custom visual và extension được phê duyệt.
- Parameter, filter, navigation và interaction.
- Extract hoặc data cache nếu cần giữ theo yêu cầu.

### 2.2. Tài sản dữ liệu

- Source data và landing files.
- Raw, staging và curated tables.
- Dimension, fact và aggregate.
- Materialized view, stored procedure và function.
- Data quality rules và reconciliation result.
- Data catalog, glossary và lineage metadata.
- Partition, watermark và checkpoint.

### 2.3. Tài sản vận hành

- Pipeline/orchestration definitions.
- Schedule, trigger và dependency.
- Connection metadata.
- Gateway configuration và mapping.
- Deployment configuration.
- Environment variables không chứa secret.
- Alert, monitoring và notification rules.
- Runbook, architecture document và change history.

### 2.4. Tài sản bảo mật

- Role, group mapping và permission policy.
- RLS/CLS definitions.
- Service identity configuration.
- Secret manager references và rotation metadata.
- Certificate metadata và expiration tracking.

Không xuất secret value vào backup package thông thường. Secret store cần cơ chế backup/recovery riêng, mã hóa và quyền truy cập nghiêm ngặt. Khi restore, có thể cần tái cấp credential thay vì khôi phục nguyên giá trị bí mật.

### 2.5. Inventory theo tài sản

| Asset | Ví dụ | Cách bảo vệ |
|---|---|---|
| Report definition | Sales Dashboard | Version control/export theo nền tảng |
| Semantic model | Sales Model | Source project, deployment artifact và platform backup |
| Pipeline | Orders ELT | Git và orchestration export |
| Warehouse tables | Fact Sales | Snapshot/PITR/backup theo nền tảng |
| Extract | Tableau extract | Refresh/rebuild hoặc backup nếu cần |
| Permission | Workspace roles, RLS | Policy-as-code hoặc export/configuration record |
| Schedule | Refresh/subscription | Configuration backup và inventory |
| Documentation | Runbook, metric catalogue | Version control và repository backup |

## 3. Phân loại mức độ quan trọng và mục tiêu phục hồi

### 3.1. Business criticality

Đánh giá tài sản theo:

- Quyết định nghiệp vụ phụ thuộc.
- Số lượng người dùng và bộ phận.
- Thời điểm sử dụng quan trọng.
- Tác động tài chính hoặc tuân thủ.
- Độ nhạy dữ liệu.
- Dependency upstream/downstream.
- Khả năng dùng báo cáo thay thế.

Một dashboard dùng trong họp điều hành hoặc chốt kỳ có thể cần RTO thấp hơn một phân tích cá nhân.

### 3.2. Recovery tier

Ví dụ phân tầng:

| Tier | Mức quan trọng | Ví dụ | Kỳ vọng |
|---|---|---|---|
| Tier 1 | Trọng yếu | Finance close, executive KPI | Backup và restore test thường xuyên, RTO/RPO được phê duyệt |
| Tier 2 | Quan trọng | Sales Operations, inventory | Có backup, runbook và restore drill định kỳ |
| Tier 3 | Thông thường | Department analytics | Có thể rebuild từ nguồn chuẩn và version control |
| Tier 4 | Cá nhân/thử nghiệm | Sandbox workbook | Retention ngắn, có thể không cần restore như production |

Tier là ví dụ thiết kế; tổ chức cần xác định theo impact assessment.

### 3.3. RPO

Recovery Point Objective là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian.

Ví dụ RPO 4 giờ nghĩa là sau sự cố, tổ chức chấp nhận phục hồi dữ liệu đến một điểm không cũ hơn 4 giờ so với thời điểm sự cố theo cách đo đã thống nhất.

RPO phải dựa trên mức độ thay đổi dữ liệu, khả năng tái tạo từ nguồn và quyết định nghiệp vụ. Không lấy lịch backup hiện tại làm lý do duy nhất để đặt RPO.

### 3.4. RTO

Recovery Time Objective là thời gian mục tiêu để khôi phục dịch vụ hoặc tài sản về trạng thái có thể sử dụng theo tiêu chí đã định.

Cần làm rõ RTO kết thúc ở mốc nào:
- Nền tảng truy cập được.
- Dashboard mở được.
- Dữ liệu được đối soát đúng.
- Người dùng nghiệp vụ xác nhận report-ready.

Với BI, có thể theo dõi riêng service RTO và data recovery time vì dashboard có thể mở trước khi dữ liệu được xác nhận.

### 3.5. Ví dụ RPO/RTO

Một Sales dashboard có RPO 2 giờ và service RTO 4 giờ. Nếu sự cố xảy ra lúc 14:00, điểm dữ liệu phục hồi cần đáp ứng giới hạn RPO đã duyệt, còn dịch vụ cần đạt tiêu chí restore trong thời gian RTO. Các con số này chỉ là ví dụ; owner nghiệp vụ và đội vận hành phải phê duyệt giá trị thực tế.

## 4. Thiết kế chính sách backup

### 4.1. Tần suất theo RPO

Tần suất backup và cơ chế transaction log/PITR phải đủ để đáp ứng RPO. Nếu chỉ backup mỗi ngày, không thể cam kết RPO 1 giờ trừ khi có cơ chế bổ sung như continuous log backup hoặc nguồn có thể replay.

### 4.2. Các loại backup

- Full backup: bản sao đầy đủ theo phạm vi.
- Incremental backup: chỉ lưu thay đổi kể từ lần backup trước theo cơ chế nền tảng.
- Differential backup: lưu thay đổi kể từ full backup gần nhất, nếu hệ thống hỗ trợ.
- Snapshot: lưu trạng thái tại thời điểm.
- Transaction log backup: hỗ trợ phục hồi đến điểm thời gian với hệ thống tương ứng.
- Configuration backup: lưu cấu hình, policy và metadata.
- Logical export: xuất schema/data/definitions theo định dạng có thể nhập lại.

Không phải tất cả các loại đều áp dụng cho mọi warehouse hoặc SaaS BI.

### 4.3. Backup theo lớp

Có thể thiết kế lịch khác nhau:

| Lớp tài sản | Cơ chế | Tần suất tham khảo |
|---|---|---|
| Code/model definitions | Git/version control | Mỗi thay đổi được review |
| Report/workbook | Platform versioning và export/package | Khi release và theo lịch |
| Warehouse data | Snapshot/PITR/native backup | Theo RPO và chính sách nền tảng |
| Pipeline/config | Git + export cấu hình | Mỗi thay đổi |
| Permissions/policies | IaC hoặc export cấu hình | Mỗi thay đổi và review định kỳ |
| Documentation | Repository backup/versioning | Mỗi thay đổi |
| Extract/cache | Rebuild từ nguồn hoặc backup nếu cần | Theo SLA và chi phí rebuild |

### 4.4. Backup consistency

Backup cần nhất quán giữa các thành phần phụ thuộc. Nếu semantic model version 3 yêu cầu schema version 5 nhưng restore report version 2 cùng schema version 4, dashboard có thể không chạy.

Ghi release manifest hoặc compatibility matrix để biết những version nào đi cùng nhau.

### 4.5. Backup verification

Sau mỗi backup cần kiểm tra:

- Job status và log.
- Thời điểm snapshot.
- Phạm vi asset.
- Kích thước hoặc số object.
- Checksum hoặc integrity metadata nếu có.
- Encryption và access policy.
- Retention expiration.
- Restore point có thể chọn.

Backup job thành công không đồng nghĩa restore thành công; cần restore drill định kỳ.

## 5. Retention, immutability và bảo vệ bản sao

### 5.1. Retention policy

Retention xác định backup được giữ trong bao lâu. Cần xem xét:

- Business recovery need.
- Audit/legal retention.
- Data privacy and deletion obligations.
- Chi phí lưu trữ.
- Khả năng phục hồi theo thời gian.
- Vòng đời của source data và report.

Không giữ mọi dữ liệu vô thời hạn nếu chính sách yêu cầu xóa hoặc giới hạn lưu trữ.

### 5.2. Ví dụ retention tiers

| Loại bản sao | Retention minh họa | Mục đích |
|---|---|---|
| Frequent recovery points | 7 ngày | Khôi phục lỗi gần đây |
| Daily snapshots | 30 ngày | Khôi phục theo ngày |
| Monthly archive | 12 tháng | Audit và lịch sử |
| Release artifacts | Theo vòng đời sản phẩm | Quay lại version đã phát hành |

Đây là ví dụ, không phải chuẩn bắt buộc. Cần phê duyệt theo quy định và chi phí.

### 5.3. Immutability

Immutable backup hạn chế sửa hoặc xóa bản sao trong thời hạn bảo vệ. Có thể dùng object lock, retention lock hoặc cơ chế tương đương của nền tảng.

Immutability giúp chống xóa nhầm và một số tình huống ransomware, nhưng không thay thế encryption, access control hoặc restore testing.

### 5.4. Encryption và access control

- Mã hóa khi truyền và khi lưu.
- Hạn chế quyền đọc backup.
- Tách quyền tạo backup và quyền xóa backup.
- Audit thao tác restore, delete và policy change.
- Dùng key management được tổ chức phê duyệt.
- Kiểm tra khả năng truy cập key khi disaster recovery.

Nếu key mã hóa không thể truy cập trong sự cố, backup có thể tồn tại nhưng không phục hồi được.

### 5.5. Offsite hoặc cross-region copy

Với tài sản quan trọng, cân nhắc bản sao ở account, project, subscription hoặc region khác. Kiểm tra giới hạn data residency, chi phí transfer, quyền và khả năng phục hồi ở vị trí dự phòng.

Replication sang vùng khác không tự bảo đảm backup độc lập nếu quyền xóa và policy được dùng chung.

## 6. Quản lý backup inventory và manifest

### 6.1. Inventory cần có gì?

- Asset ID và tên.
- Loại tài sản.
- Environment.
- Business owner và technical owner.
- Criticality tier.
- Backup method.
- Backup schedule.
- Retention.
- RPO/RTO.
- Storage location.
- Encryption/access policy.
- Dependency và restore order.
- Last successful backup.
- Last successful restore test.
- Known limitation.

### 6.2. Ví dụ backup manifest

~~~yaml
backup_manifest:
  asset_id: sales_semantic_model
  asset_type: semantic_model
  environment: production
  owner: BI Platform Team
  criticality: tier_2
  source_version: release_1_8
  backup_method:
    - source_control
    - platform_export
  backup_reference: backup://bi/sales/model/release_1_8
  created_at_utc: 2026-12-15T02:00:00Z
  retention_days: 30
  encryption: managed_key
  restore_dependencies:
    - curated_sales_schema_v5
    - connection_sales_prod
  rpo_hours: 2
  rto_hours: 4
  last_restore_test: 2026-11-20
~~~

Đây là ví dụ manifest. URI, identity, version, retention và RPO/RTO trong môi trường thật phải lấy từ cấu hình được phê duyệt. Không đưa secret value vào manifest.

### 6.3. Theo dõi backup drift

Backup drift xảy ra khi cấu hình thực tế thay đổi nhưng manifest hoặc bản backup không được cập nhật. Ví dụ schedule mới được thêm nhưng export cấu hình vẫn là bản cũ.

So sánh định kỳ asset inventory với cấu hình production để phát hiện:

- Asset mới chưa được backup.
- Schedule thay đổi.
- Permission thay đổi.
- Model version khác backup.
- Source dependency mới.
- Backup job bị disable.
- Owner không còn phù hợp.

## 7. Thứ tự phục hồi theo dependency

### 7.1. Vì sao thứ tự quan trọng?

Dashboard phụ thuộc semantic model; semantic model phụ thuộc schema và bảng dữ liệu; pipeline phụ thuộc source, identity và scheduler. Khôi phục dashboard trước khi source hoặc model sẵn sàng có thể tạo lỗi mới hoặc công bố dữ liệu chưa đầy đủ.

### 7.2. Recovery sequence mẫu

~~~mermaid
flowchart TD
    A["Xác định incident và restore point"] --> B["Khôi phục nền tảng, identity và network"]
    B --> C["Khôi phục source/schema và warehouse data"]
    C --> D["Khôi phục pipeline và configuration"]
    D --> E["Chạy quality/reconciliation checks"]
    E --> F["Khôi phục semantic model và metadata"]
    F --> G["Khôi phục report/workbook"]
    G --> H["Khôi phục schedule, permission và delivery"]
    H --> I["Smoke test, viewer test và business sign-off"]
    I --> J["Mở lại dịch vụ và theo dõi"]
~~~

Thứ tự cụ thể phải dựa trên dependency graph. Một số hệ thống cần identity/network trước warehouse; một số dịch vụ SaaS quản lý phần nền tảng thay cho người dùng.

### 7.3. Recovery dependency matrix

| Thành phần | Phụ thuộc | Kiểm tra trước khi tiếp tục |
|---|---|---|
| Warehouse data | Storage, key, source snapshot | Schema, row count, point-in-time |
| Pipeline | Source, target, scheduler, identity | Connection, permissions, code version |
| Semantic model | Warehouse schema, connection | Relationship, measures, refresh |
| Report | Semantic model, visual assets | Page, filter, interaction |
| Schedule | Report/model, identity, recipients | Refresh and delivery test |
| RLS/CLS | Identity groups, policy tables | Viewer role tests |

### 7.4. Tách restore môi trường thử nghiệm

Nếu có thể, restore vào một workspace/project/database cô lập trước. Không ghi đè production ngay khi chưa biết backup có hợp lệ và tương thích không.

## 8. Phục hồi dữ liệu warehouse

### 8.1. Chọn restore point

Xác định:

- Thời điểm trước khi lỗi xảy ra.
- Partition hoặc bảng bị ảnh hưởng.
- Dữ liệu mới phát sinh sau restore point.
- RPO được chấp nhận.
- Các giao dịch có thể replay.
- Tác động tới downstream model.

### 8.2. Snapshot và PITR

Dùng snapshot/PITR native nếu nền tảng hỗ trợ và retention còn hiệu lực. Xác minh phạm vi: database, schema, table, partition hay toàn bộ project. Cú pháp và giới hạn phụ thuộc nhà cung cấp.

Không giả định PITR cho phép phục hồi mọi loại object, quyền hoặc metadata.

### 8.3. Phục hồi có chọn lọc

Nếu chỉ một partition bị hỏng, có thể phục hồi partition hoặc bảng staging riêng rồi kiểm tra trước khi thay thế dữ liệu production. Cách làm này giảm phạm vi tác động nhưng cần bảo đảm key, partition boundary và dependency.

### 8.4. Replay dữ liệu sau restore point

Nếu restore về thời điểm cũ hơn trạng thái hiện tại, các giao dịch phát sinh sau đó có thể cần replay từ source hoặc log. Cần có event ID, checkpoint, deduplication và quy tắc xử lý cập nhật đến muộn.

### 8.5. Đối soát sau restore

- Row count và distinct key.
- Min/max date.
- Tổng amount/quantity.
- Phân bố theo dimension.
- Referential integrity.
- Quality test.
- Watermark.
- KPI sample và kỳ đối chiếu.
- Downstream dependencies.

## 9. Phục hồi report, semantic model và pipeline

### 9.1. Report và workbook

Khôi phục definition từ version control, platform version history hoặc export/package đã kiểm tra. Sau restore, xác nhận:

- Report pages và visual.
- Filters, parameters và interactions.
- Data source binding.
- Theme và custom visual dependency.
- Owner và workspace.
- Export và subscription settings.

Một file export có thể không giữ được mọi connection hoặc permission.

### 9.2. Semantic model

Khôi phục model definition, relationship, measure, calculation group, role và mapping. Sau đó:

- Bind tới đúng production source.
- Kiểm tra schema compatibility.
- Xác nhận refresh mode và partition.
- Refresh dữ liệu theo đúng dependency.
- Kiểm tra measure và RLS/CLS.
- So sánh kết quả với metric catalogue.

### 9.3. Pipeline và orchestration

Khôi phục code và configuration theo version đã phát hành. Không chạy pipeline production ngay nếu chưa xác nhận target, credentials, schedule và idempotency.

Kiểm tra:

- Environment parameter.
- Source/target endpoint.
- Service identity.
- Schedule và trigger.
- Dependency order.
- Retry/timeout.
- Watermark/checkpoint.
- Alert và log destination.

### 9.4. Configuration và secret

Khôi phục connection metadata và secret references. Credential có thể cần cấp lại hoặc rotate theo chính sách. Không chép secret từ log hoặc backup không được phê duyệt vào môi trường mới.

### 9.5. Permission và sharing

Khôi phục group mapping, role và policy theo bản được phê duyệt. Kiểm tra user thực tế, RLS/CLS, export, download và embed. Không tự động khôi phục mọi quyền cũ nếu membership hoặc chính sách đã thay đổi sau backup.

## 10. Khôi phục theo nền tảng BI

### 10.1. Power BI

Các tài sản cần xem xét:

- PBIX/PBIP hoặc project/source representation.
- Semantic model definitions và measures.
- Report definitions.
- Workspace và deployment configuration.
- Data source connection metadata.
- Refresh schedule và gateway mapping.
- RLS roles và group assignment.
- Paginated reports, subscriptions và related assets nếu dùng.

PBIX hoặc PBIP không nhất thiết chứa toàn bộ trạng thái workspace, permission, refresh schedule, gateway mapping hoặc credential. Cần backup riêng configuration và inventory theo khả năng nền tảng.

Sau restore:

1. Publish/deploy vào workspace thử nghiệm.
2. Bind connection đúng environment.
3. Xác nhận credentials và gateway.
4. Refresh model.
5. Kiểm tra measures và relationship.
6. Test RLS bằng viewer account.
7. Kiểm tra report interactions và subscriptions.
8. Promote production theo release process.

### 10.2. Tableau

Các tài sản cần xem xét:

- Workbook và packaged workbook.
- Published data source.
- Extract và extract refresh configuration.
- Project/site content.
- User/group permissions.
- Schedules, subscriptions và embedded credentials configuration.
- Tableau Server/Cloud settings theo phạm vi quản trị.

TWB/TWBX hoặc export workbook có thể không thay thế backup đầy đủ của Tableau Server/site. Với Tableau Server, dùng cơ chế backup/restore được nền tảng hỗ trợ và kiểm tra cả repository, file store, configuration và dependency theo version. Với Tableau Cloud, xác định phần nào được nhà cung cấp quản lý và phần nào tổ chức phải export hoặc tái tạo.

Sau restore, kiểm tra extract, connection, permissions, user filters, subscriptions và workbook bằng viewer.

### 10.3. Looker

Các tài sản cần xem xét:

- LookML project và Git repository.
- Model/view definitions.
- Connection configuration.
- Access filters, user attributes và model access grants.
- PDT definitions và scratch schema dependency.
- Schedules, alerts và delivery configuration.
- User/group/role mapping theo khả năng quản trị.

Git project bảo vệ LookML source nhưng không nhất thiết chứa toàn bộ trạng thái Looker instance, connection secrets, user permissions, schedules hoặc dữ liệu PDT. Tài liệu hóa và backup phần cấu hình được quản trị riêng.

Sau restore, kiểm tra Git commit, connection, PDT rebuild, Explore, access filters và scheduled delivery.

### 10.4. Looker Studio

Các tài sản cần xem xét:

- Report definition.
- Reusable data sources.
- Connector configuration.
- Ownership và sharing.
- Extracted data nếu có.
- Community connector dependencies.
- Credential mode và access settings.

Không giả định một bản sao report bao gồm toàn bộ data source, credentials hoặc quyền. Với connector và owner credentials, cần xác nhận người sở hữu và quyền nguồn sau khi chuyển giao.

Sau restore, kiểm tra data source binding, credentials mode, viewer access, filter, cache/freshness và các report được chia sẻ.

### 10.5. Excel và Power Query

Các tài sản cần xem xét:

- Workbook và worksheet.
- Power Query M definitions.
- Power Pivot/Data Model.
- PivotTables, formulas, named ranges và connections.
- External data source configuration.
- VBA/Office Scripts nếu có.
- File liên kết và template.

Version history trong OneDrive/SharePoint hữu ích để phục hồi workbook nhưng không tự backup database, credentials hoặc nguồn ngoài. Workbook tải về có thể mất liên kết hoặc dùng credentials của người tạo.

Sau restore, kiểm tra query dependencies, refresh, data model, formula, macro/script policy và quyền chia sẻ.

## 11. Kiểm tra khả năng khôi phục (restore drill)

### 11.1. Mục đích

Restore drill chứng minh rằng tổ chức có thể tìm đúng backup, giải mã, khôi phục, kết nối dependency và xác nhận dữ liệu trong thời gian mục tiêu. Đây là bằng chứng thực tế, không phải chỉ là review tài liệu hoặc xem log backup.

### 11.2. Phạm vi drill

Có thể chọn:

- Một report/workbook.
- Một semantic model.
- Một pipeline.
- Một partition hoặc bảng warehouse.
- Một workspace/project.
- Một kịch bản mất toàn bộ môi trường.
- Một kịch bản mất credential hoặc configuration.

Bắt đầu từ phạm vi nhỏ nhưng có đại diện cho dependency quan trọng; sau đó tăng phạm vi theo tier.

### 11.3. Chuẩn bị

- Chọn restore point.
- Xác định RPO/RTO.
- Chuẩn bị môi trường cô lập.
- Xác nhận quyền và encryption key.
- Chuẩn bị dependency inventory.
- Ghi baseline KPI và row count.
- Xác định người quan sát và người phê duyệt.
- Chuẩn bị rollback nếu drill gây ảnh hưởng.

### 11.4. Thực hiện

1. Ghi thời gian bắt đầu.
2. Lấy backup đúng ID/version.
3. Kiểm tra checksum/integrity nếu có.
4. Restore vào môi trường cô lập.
5. Khôi phục dependency theo thứ tự.
6. Rebind connection và secret reference.
7. Chạy refresh hoặc rebuild cần thiết.
8. Kiểm tra quyền và RLS/CLS.
9. Đối soát dữ liệu và KPI.
10. Ghi thời gian hoàn tất và vấn đề.
11. Xác nhận không ảnh hưởng production.
12. Lưu bằng chứng và kết quả.

### 11.5. Pass/fail criteria

Drill chỉ PASS khi:

- Backup đúng và đọc được.
- Restore hoàn tất trong RTO mục tiêu.
- Điểm dữ liệu đáp ứng RPO.
- Dependency cần thiết được khôi phục.
- KPI và dữ liệu đạt reconciliation.
- Permission và security đúng.
- Report hoạt động bằng viewer role.
- Không còn blocker chưa được chấp nhận.

Nếu một phần không phục hồi được, ghi rõ phạm vi fail, tác động và kế hoạch khắc phục. Không đổi kết quả thành PASS chỉ vì phần dashboard mở được.

## 12. Kiểm tra tính toàn vẹn và bảo mật sau restore

### 12.1. Integrity checks

- File/object checksum nếu nền tảng hỗ trợ.
- Schema và column count.
- Row count và distinct key.
- Null/duplicate/orphan checks.
- Partition coverage.
- Min/max timestamp.
- Aggregated totals.
- Referential integrity.
- Metric regression tests.

### 12.2. Security checks

- Identity runtime đúng.
- Credential còn hợp lệ và được lưu đúng nơi.
- TLS/network policy đúng.
- Workspace/report permission đúng.
- RLS/CLS được test.
- Export/download không vượt quyền.
- Không khôi phục group membership đã bị thu hồi nếu chính sách mới không cho phép.
- Audit logging tiếp tục hoạt động.

### 12.3. Functional checks

- Report mở được.
- Filter, drill-through và interaction hoạt động.
- Visual không lỗi hoặc thiếu field.
- Refresh schedule và subscription đúng.
- Freshness indicator phản ánh đúng watermark.
- Owner và support contact đúng.

### 12.4. Business acceptance

Data owner hoặc business owner xác nhận KPI trọng yếu, kỳ dữ liệu và giới hạn đã biết. Technical restore không thay thế business validation.

## 13. Tổ chức lịch backup và restore test

### 13.1. Tần suất theo tier

| Tier | Backup review | Restore test tham khảo |
|---|---|---|
| Tier 1 | Theo dõi hàng ngày hoặc tự động | Hàng quý hoặc theo yêu cầu chính sách |
| Tier 2 | Theo dõi theo lịch vận hành | Nửa năm hoặc theo release lớn |
| Tier 3 | Theo lịch backup đã duyệt | Hàng năm hoặc khi thay đổi lớn |
| Tier 4 | Theo nhu cầu và retention | Có thể chỉ kiểm tra khả năng rebuild |

Tần suất thực tế cần dựa trên criticality, RPO/RTO, nền tảng và quy định tổ chức. Không coi lịch tham khảo là tiêu chuẩn bắt buộc.

### 13.2. Backup monitoring

Theo dõi:

- Backup job status.
- Backup age.
- Asset coverage.
- Storage capacity.
- Retention expiry.
- Replication lag.
- Encryption/key availability.
- Immutable lock status.
- Restore test age.
- Backup failures và retry.

### 13.3. Restore test calendar

Duy trì lịch có:

- Asset/tier.
- Kịch bản.
- Người thực hiện.
- Người chứng kiến.
- Restore point.
- Môi trường.
- RPO/RTO mục tiêu.
- Ngày dự kiến và ngày thực tế.
- Kết quả và follow-up.

### 13.4. Khi restore test thất bại

- Mở remediation item.
- Xác định nguyên nhân: backup thiếu, key không truy cập được, dependency thiếu, version không tương thích hoặc quyền sai.
- Xác định asset bị ảnh hưởng.
- Bổ sung backup hoặc tài liệu.
- Cập nhật runbook.
- Thực hiện lại drill.
- Chỉ đóng remediation khi có bằng chứng PASS.

## 14. Ví dụ phục hồi Sales Performance Dashboard

### 14.1. Tình huống

Thay đổi production làm hỏng semantic model và xóa một số measure. Dashboard không tính đúng Net Revenue và Target Attainment.

Tài sản hiện có:

- Report definition version 1.8.
- Semantic model source version 1.8 trong Git.
- Warehouse snapshot tại 02:00 UTC.
- Pipeline definition version 1.8.
- Metric catalogue và data dictionary.
- Connection metadata và secret reference.
- RLS policy theo Region.
- Refresh schedule và support runbook.

### 14.2. Kế hoạch phục hồi

1. Xác nhận incident và dừng promotion tiếp theo.
2. Chọn version model 1.8 và restore point warehouse phù hợp.
3. Restore dữ liệu vào vùng cô lập.
4. Kiểm tra schema, row count, key và KPI.
5. Khôi phục pipeline definition và environment configuration.
6. Rebind connection bằng credential được cấp lại từ secret manager.
7. Deploy semantic model vào workspace test.
8. Kiểm tra measure Net Revenue và Target Attainment.
9. Test RLS với Regional Manager.
10. Khôi phục report version 1.8.
11. Chạy refresh và kiểm tra freshness.
12. Business owner xác nhận trước khi promote production.

### 14.3. Kết quả kiểm thử minh họa

| Kiểm tra | Baseline đã xác nhận | Sau restore | Kết quả |
|---|---:|---:|---|
| Orders row count | 125.400 | 125.400 | PASS |
| Net Revenue | 48,2 tỷ | 48,2 tỷ | PASS |
| Target Revenue | 52,0 tỷ | 52,0 tỷ | PASS |
| Target Attainment | 92,69% | 92,69% | PASS |
| Regional RLS | Theo mapping | Theo mapping | PASS |
| Report load | Trong ngưỡng | Trong ngưỡng | PASS |

Số liệu là dữ kiện giả lập để minh họa restore validation. Trong dự án thật, baseline phải đến từ nguồn chuẩn và thời điểm được ghi nhận.

### 14.4. Điều kiện mở lại production

- Restore package và version được xác nhận.
- Warehouse data đạt integrity checks.
- Semantic model measures khớp metric catalogue.
- RLS/CLS và viewer access đúng.
- Refresh và watermark đạt SLA.
- Dashboard và subscription được kiểm tra.
- Business owner ký xác nhận.
- Incident/recovery record được cập nhật.

## 15. Bằng chứng và báo cáo kết quả restore

### 15.1. Restore evidence pack

Lưu:

- Restore test ID.
- Asset và environment.
- Backup ID/version.
- Restore point.
- Người thực hiện và người chứng kiến.
- Start/end time.
- RPO/RTO target và actual.
- Dependency được phục hồi.
- Integrity/reconciliation result.
- Security test result.
- Known limitation.
- PASS/FAIL và approval.

### 15.2. Ví dụ biên bản

~~~yaml
restore_test:
  test_id: DR-BI-SALES-2026-04
  asset: sales_performance_dashboard
  environment: isolated_test
  backup_version: release_1_8
  restore_point_utc: 2026-12-15T02:00:00Z
  rpo_target_hours: 2
  rto_target_hours: 4
  result: PASS
  validation:
    data_integrity: PASS
    metric_reconciliation: PASS
    permissions: PASS
    report_functionality: PASS
  limitations:
    - Scheduled email delivery was not enabled in test
  approved_by: Business Owner
~~~

Ví dụ chỉ minh họa cấu trúc bằng chứng. Không dùng PASS, tên người hoặc timestamp giả làm kết quả restore thực tế.

### 15.3. Báo cáo gap

Nếu restore test không đạt, ghi:

- Tiêu chí thất bại.
- Nguyên nhân.
- Rủi ro và asset bị ảnh hưởng.
- Biện pháp tạm thời.
- Owner.
- Deadline.
- Kết quả retest.

## 16. Checklist sao lưu và phục hồi

### Backup design

- [ ] Inventory bao gồm report, model, pipeline, data, config và documentation.
- [ ] Mỗi asset có owner và criticality tier.
- [ ] RPO/RTO được business/service owner phê duyệt.
- [ ] Backup frequency đáp ứng RPO.
- [ ] Retention phù hợp chính sách và chi phí.
- [ ] Backup được mã hóa và giới hạn quyền.
- [ ] Có immutable/offsite copy cho tài sản phù hợp.
- [ ] Secret được quản lý riêng, không nằm trong manifest.
- [ ] Backup consistency và dependency được ghi.

### Restore readiness

- [ ] Có restore point và backup ID.
- [ ] Có dependency graph và thứ tự phục hồi.
- [ ] Có môi trường restore cô lập.
- [ ] Có key/identity và quyền cần thiết.
- [ ] Có runbook và người chịu trách nhiệm.
- [ ] Có cách khôi phục connection, schedule và permissions.
- [ ] Có phương án rollback khi restore sai.

### Restore validation

- [ ] File/object và schema integrity đạt.
- [ ] Row count, key và partition coverage đạt.
- [ ] KPI đối soát với baseline.
- [ ] Freshness và watermark đúng.
- [ ] Model/report interaction hoạt động.
- [ ] RLS/CLS và viewer access đúng.
- [ ] Refresh schedule và downstream dependency được kiểm tra.
- [ ] RPO/RTO actual được ghi.
- [ ] Evidence và sign-off được lưu.

## 17. Bài tập thực hành

Dùng tình huống Sales Performance Dashboard ở mục 14.

### Bài 1 — Phân loại tài sản

Liệt kê ít nhất mười tài sản cần backup cho Sales Dashboard. Phân biệt tài sản nào được bảo vệ bằng Git/version control, platform export, warehouse backup hoặc secret manager.

### Bài 2 — Xác định RPO/RTO

Một dashboard dùng trong họp điều hành mỗi sáng. Đề xuất các câu hỏi cần hỏi business owner để xác định RPO và RTO. Không tự gán một con số mà chưa có căn cứ.

### Bài 3 — Thiết kế retention

Đề xuất retention cho frequent recovery points, daily snapshot, monthly archive và release artifacts. Nêu các yếu tố pháp lý, privacy, chi phí và khả năng phục hồi cần cân nhắc.

### Bài 4 — Thứ tự restore

Vẽ thứ tự phục hồi từ warehouse data đến pipeline, semantic model, report, schedule và permissions. Giải thích vì sao cần restore trong môi trường cô lập trước.

### Bài 5 — Kiểm tra consistency

Report version 1.8 yêu cầu schema version 5, nhưng backup warehouse chỉ có schema version 4. Nêu cách phát hiện và xử lý compatibility gap.

### Bài 6 — Restore drill

Thiết kế restore drill cho một semantic model gồm mục tiêu, phạm vi, restore point, người thực hiện, test data, validation và pass/fail criteria.

### Bài 7 — Platform-specific

Nêu những thành phần cần backup hoặc tái tạo riêng cho Power BI, Tableau, Looker, Looker Studio và Excel. Chỉ ra những thứ không thể mặc định nằm trong một file export.

### Bài 8 — Restore evidence

Thiết kế một restore evidence pack có RPO/RTO actual, integrity checks, KPI reconciliation, security validation, limitations và approval.

## 18. Gợi ý tự đối chiếu

### Bài 1

Có thể gồm report definition, semantic model, measures, pipeline code, orchestration schedule, warehouse tables, extracts, connection metadata, permissions/RLS, metric catalogue, data dictionary và runbook.

- Git: code, model definition, text configuration.
- Platform export/versioning: report và model artifacts theo khả năng nền tảng.
- Warehouse backup/PITR: dữ liệu và schema thuộc phạm vi hỗ trợ.
- Secret manager: secret value và key theo chính sách riêng.

### Bài 2

Cần hỏi thời gian dữ liệu cũ tối đa có thể chấp nhận, thời điểm dashboard phải sẵn sàng, quyết định bị ảnh hưởng nếu dữ liệu chậm, khả năng tái tạo từ source, tần suất phát sinh dữ liệu và nguồn lực phục hồi. Business/service owner phê duyệt RPO/RTO; technical team xác nhận tính khả thi và chi phí.

### Bài 3

Retention phải cân bằng recovery need, audit, privacy, deletion policy, chi phí và khả năng khôi phục. Ví dụ có thể giữ recovery points ngắn hạn, daily snapshot theo tháng, monthly archive dài hơn và release artifacts theo vòng đời sản phẩm. Mọi giá trị cần được phê duyệt.

### Bài 4

Khôi phục identity/network và source/storage trước; sau đó warehouse data/schema, pipeline/config, quality checks, semantic model, report, schedule/permissions và cuối cùng viewer/business validation. Môi trường cô lập giúp kiểm tra compatibility và dữ liệu trước khi ghi đè production.

### Bài 5

Phát hiện bằng release manifest, schema version và dependency matrix. Không deploy model 1.8 vào schema 4 nếu không tương thích. Chọn restore schema 5, hoặc phục hồi model version tương thích schema 4 sau khi owner chấp nhận, kiểm thử và ghi rõ giới hạn.

### Bài 6

Drill phải có asset, mục tiêu RPO/RTO, backup ID, restore point, môi trường test, identity/keys, dependency, thao tác restore, integrity, measure reconciliation, RLS, report test, start/end time và người chứng kiến. PASS chỉ khi toàn bộ tiêu chí bắt buộc đạt.

### Bài 7

- Power BI: PBIX/PBIP, model/report definitions, workspace/configuration, refresh schedule, gateway mapping, permissions và RLS.
- Tableau: workbook/package, published data source, extract, site/project permissions, schedule/subscription và Server/site backup theo khả năng.
- Looker: LookML Git project, connection config, access filters, PDT dependency, schedules và user/group mapping.
- Looker Studio: report definition, reusable data source, connector config, ownership/sharing và credential mode.
- Excel: workbook, M query, Data Model, formula, connection references, scripts/macros và linked files.

Một export thường không bao gồm đầy đủ credentials, permission, schedule, source data hoặc runtime state.

### Bài 8

Evidence pack gồm test ID, asset, backup ID/version, restore point, môi trường, start/end time, RPO/RTO target và actual, integrity, row count, KPI reconciliation, permission/RLS, functional result, limitations, remediation và approval.

## Ghi nhớ để áp dụng

Backup chỉ có giá trị khi có thể phục hồi. Hãy lập inventory cho report, semantic model, pipeline, warehouse data, configuration, permission, schedule và tài liệu; phân loại criticality; đặt RPO/RTO theo nhu cầu nghiệp vụ; cấu hình tần suất, retention, encryption, access control và immutable/offsite copy phù hợp.

Version control, replication, export và backup giải quyết các nhu cầu khác nhau. Khôi phục phải theo dependency: identity/network, source và warehouse, pipeline, quality checks, semantic model, report, schedule và permissions. Secret value được quản lý riêng; không giả định file report chứa đầy đủ credential hoặc trạng thái workspace.

Restore drill cần chạy trong môi trường cô lập, đo RPO/RTO thực tế, kiểm tra integrity, row count, KPI, freshness, security và chức năng bằng viewer. Lưu evidence, gap và action có owner. Chỉ công nhận recoverability khi người khác có thể lặp lại quy trình và đạt tiêu chí đã phê duyệt.

Trước khi kết thúc một restore test, hãy xác nhận: **backup bao phủ đủ tài sản chưa? restore point có đáp ứng RPO không? thứ tự dependency có đúng không? KPI và quyền đã được kiểm tra chưa? thời gian thực tế có đạt RTO không? bằng chứng và người phê duyệt đã được ghi nhận chưa?**
