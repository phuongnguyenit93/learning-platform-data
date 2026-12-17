# Chuẩn bị kế hoạch chuyển đổi, phát hành và quay lui

> **Chương:** Triển khai  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định phạm vi một lần phát hành BI và các thành phần phụ thuộc.
- Lập kế hoạch chuyển đổi giữa môi trường phát triển, kiểm thử và production.
- Quản lý version của mã nguồn, semantic model, report, cấu hình và dữ liệu.
- Chuẩn bị migration cho schema, pipeline, partition và quyền truy cập.
- Chọn chiến lược phát hành phù hợp: big-bang, phased rollout, pilot, parallel run hoặc blue-green.
- Xác định điều kiện sẵn sàng, người phê duyệt và cửa sổ triển khai.
- Viết runbook có thứ tự thao tác, người thực hiện, expected result và phương án xử lý lỗi.
- Xác định trigger, phạm vi và cách thực hiện rollback.
- Phân biệt rollback ứng dụng/model với rollback dữ liệu.
- Theo dõi sau phát hành và đóng release bằng bằng chứng.

## 2. Vì sao BI cần kế hoạch chuyển đổi và quay lui?

Một thay đổi BI thường gồm nhiều thành phần liên quan: nguồn dữ liệu, pipeline, warehouse, data mart, semantic model, dashboard, quyền truy cập, lịch refresh, cache, export và ứng dụng nhúng. Nếu chỉ cập nhật dashboard mà chưa triển khai model hoặc schema tương ứng, người dùng có thể gặp lỗi field, số liệu sai hoặc quyền không đúng.

Các rủi ro thường gặp:

- Report mới tham chiếu cột chưa có ở production.
- Semantic model đã cập nhật nhưng dashboard cũ vẫn dùng field đã xóa.
- Pipeline mới ghi dữ liệu theo schema mới trong khi model vẫn đọc schema cũ.
- RLS thay đổi làm người dùng nhìn thấy dữ liệu ngoài phạm vi.
- Lịch refresh chạy trước khi migration hoàn tất.
- Cache giữ kết quả cũ sau khi release.
- Một lỗi nghiêm trọng được phát hiện nhưng không có artifact hoặc dữ liệu để quay lui.
- Khôi phục database cũ làm mất giao dịch mới phát sinh sau thời điểm backup.

Kế hoạch phát hành phải trả lời: **đưa phiên bản nào lên môi trường nào, theo thứ tự nào, ai chịu trách nhiệm, điều kiện nào cho phép tiếp tục và khi nào phải quay lui**.

## 3. Thuật ngữ triển khai cần phân biệt

| Thuật ngữ | Ý nghĩa |
|---|---|
| Release | Phiên bản đã được đóng gói và chấp thuận phát hành |
| Deployment | Thao tác đưa artifact/cấu hình lên môi trường đích |
| Migration | Thay đổi schema, dữ liệu, model hoặc cấu trúc cần thiết để hỗ trợ release |
| Cutover | Chuyển người dùng hoặc luồng xử lý sang phiên bản mới |
| Rollback | Khôi phục phiên bản/hành vi trước đó theo kế hoạch |
| Hotfix | Bản sửa khẩn cấp có phạm vi nhỏ và quy trình kiểm soát rút gọn |
| Release candidate | Bản ứng viên được đưa qua kiểm thử cuối trước khi phát hành |
| Freeze window | Khoảng thời gian hạn chế thay đổi để giảm xung đột khi cutover |
| Smoke test | Kiểm tra nhanh các chức năng trọng yếu ngay sau triển khai |
| Post-release monitoring | Theo dõi hệ thống sau khi người dùng bắt đầu sử dụng |

Rollback không phải lúc nào cũng có nghĩa phục hồi toàn bộ database. Với BI, nhiều trường hợp chỉ cần chuyển report hoặc semantic model về artifact trước đó, trong khi vẫn giữ dữ liệu mới đã nạp.

## 4. Xác định phạm vi release

Trước khi lên lịch, lập danh sách tất cả thành phần thay đổi và phụ thuộc.

### 4.1. Release inventory

| Thành phần | Ví dụ | Nội dung cần ghi |
|---|---|---|
| Source connection | ERP, CRM, POS | Endpoint, credential reference, owner |
| Data pipeline | ETL/ELT, Power Query, scheduled job | Version, lịch, dependency |
| Warehouse/schema | Fact, dimension, view | Migration, compatibility |
| Data mart | Sales mart, Finance mart | Bảng thay đổi, partition |
| Semantic model | Dataset, LookML, published data source | Measure, relationship, RLS |
| Report/dashboard | Power BI, Tableau, Looker | Artifact, owner, consumer |
| Distribution | Subscription, email, export | Lịch, người nhận, định dạng |
| Security | Role, group, RLS, tenant mapping | Quyền cũ/mới và test |
| Embedded app/API | Embed config, endpoint, field contract | Version, consumer |
| Operations | Refresh, cache, alert, monitoring | Lịch, ngưỡng, runbook |

### 4.2. Xác định phạm vi ảnh hưởng

Ghi rõ:

- Những report hoặc dashboard nào thay đổi.
- Nhóm người dùng nào bị ảnh hưởng.
- Các API, workbook, subscription hoặc ứng dụng nhúng nào phụ thuộc.
- Có thay đổi KPI, grain, filter, timezone hoặc RLS không.
- Có dữ liệu lịch sử cần backfill/reprocess không.
- Có thời gian gián đoạn hoặc dữ liệu tạm thời chưa cập nhật không.
- Có cần phối hợp với Finance, Sales, Operations, Security hoặc nhà cung cấp không.

Không coi một release chỉ là thay đổi giao diện nếu nó còn thay đổi semantic model hoặc cách tính KPI.

## 5. Quản lý môi trường và luồng promotion

Một luồng phổ biến gồm Development, Test/QA, Staging/UAT và Production. Tổ chức nhỏ có thể gộp một số môi trường, nhưng vẫn cần tách nơi thử nghiệm khỏi nơi người dùng ra quyết định.

| Môi trường | Mục đích | Dữ liệu |
|---|---|---|
| Development | Phát triển và thử nhanh | Synthetic hoặc dữ liệu đã giảm nhạy cảm |
| Test/QA | Kiểm thử chức năng, dữ liệu, quyền | Bộ dữ liệu kiểm thử có kiểm soát |
| Staging/UAT | Xác nhận gần production và người dùng nghiệm thu | Snapshot/volume đại diện, đã được phép sử dụng |
| Production | Phục vụ người dùng thực tế | Dữ liệu vận hành theo quyền chính thức |

### 5.1. Promotion theo một chiều

Artifact nên đi theo luồng đã kiểm soát:

~~~text
Development
    |
    v
Build / Package
    |
    v
Test / QA
    |
    v
Staging / UAT
    |
    v
Approval Gate
    |
    v
Production
    |
    v
Monitor / Close
~~~

Không sửa thủ công một bản production khác với artifact đã kiểm thử nếu không tạo change record. Nếu phải hotfix trực tiếp, cần đưa thay đổi trở lại source control và đồng bộ với các môi trường còn lại.

### 5.2. Dùng dữ liệu kiểm thử phù hợp

- Ưu tiên synthetic data khi có thể.
- Mask hoặc pseudonymize dữ liệu cá nhân nếu cần dữ liệu gần thực tế.
- Giữ nguyên đặc điểm cần kiểm thử như null, duplicate, late-arriving data và phân bố theo thời gian.
- Không sao chép dữ liệu production nhạy cảm sang môi trường dev mà không có phê duyệt và kiểm soát.
- Ghi rõ snapshot date và giới hạn của bộ dữ liệu kiểm thử.

## 6. Version hóa và đóng gói artifact

Một release cần nhận diện được chính xác những gì đã được kiểm thử và phát hành.

### 6.1. Những thứ cần version hóa

- SQL, transformation và pipeline definition.
- Schema migration.
- Semantic model, measure và calculation.
- Report/dashboard definition hoặc project/workbook.
- RLS, role mapping và policy.
- Configuration template.
- Test case, expected result và release note.
- Tài liệu runbook và rollback.

### 6.2. Release manifest minh họa

~~~yaml
release_id: bi-sales-2026.04.1
source_commit: 8f31c2a
artifacts:
  - sales_pipeline: 2.4.0
  - sales_mart_schema: 3.1
  - sales_semantic_model: 2.2.0
  - executive_dashboard: 2.2.0
environments:
  from: staging
  to: production
effective_at: 2026-04-01T02:00:00+07:00
rollback_release: bi-sales-2026.03.4
owner: BI-Platform
approval: approved
~~~

Đây là ví dụ cấu trúc. Tên artifact, cách đánh version và trường metadata phải phù hợp hệ thống quản lý release của tổ chức.

### 6.3. Artifact bất biến

Sau khi release candidate đã qua kiểm thử, không chỉnh sửa âm thầm chính artifact đó. Nếu có thay đổi, tạo build/version mới và chạy lại các kiểm thử bị ảnh hưởng.

Cách này giúp production chạy đúng bản đã được QA và cho phép truy vết khi cần rollback.

## 7. Quản lý cấu hình và secret theo môi trường

Cùng một artifact có thể cần kết nối khác nhau giữa dev, staging và production. Cấu hình môi trường phải được tách khỏi mã nguồn.

### 7.1. Cấu hình cần quản lý

- Connection string/endpoint của từng môi trường.
- Tên database, schema, workspace hoặc project.
- Refresh schedule và timezone.
- Feature flag và tham số vận hành.
- Report ID, model ID hoặc site/project mapping.
- Tenant mapping và nhóm quyền.
- Cache policy và timeout.
- Alert recipient và distribution group.

### 7.2. Secret

Không đưa password, API key, private key, client secret hoặc warehouse credential vào repository, file report hoặc log. Dùng secret manager/kho credential được tổ chức phê duyệt và cấp quyền tối thiểu.

Khi deploy:

1. Artifact tham chiếu tên secret hoặc connection đã cấu hình.
2. Deployment identity lấy secret từ kho an toàn.
3. Secret được gắn vào môi trường đích theo quyền.
4. Kiểm tra kết nối mà không in secret ra log.
5. Ghi nhận version/reference của secret nếu cần audit, không ghi giá trị bí mật.

### 7.3. Kiểm tra cấu hình sai môi trường

Một lỗi phổ biến là dashboard production vô tình trỏ về warehouse staging. Hãy kiểm tra endpoint, workspace/site, tenant, dataset và credential bằng allowlist hoặc policy; không chỉ dựa vào tên hiển thị.

## 8. Lập kế hoạch migration dữ liệu và schema

Migration dữ liệu thường là phần khó quay lui nhất. Trước khi thay đổi schema hoặc dữ liệu, cần xác định tính tương thích và cách khôi phục.

### 8.1. Expand-contract

Khi đổi cấu trúc được nhiều consumer dùng, có thể dùng chiến lược expand-contract:

1. **Expand:** thêm cột/bảng/view mới mà vẫn giữ cấu trúc cũ.
2. **Dual support:** pipeline ghi hoặc model đọc được cả cấu trúc cũ và mới trong giai đoạn chuyển tiếp.
3. **Migrate:** backfill dữ liệu và chuyển consumer từng bước.
4. **Validate:** so sánh kết quả cũ/mới và xác nhận mọi consumer đã chuyển.
5. **Contract:** chỉ xóa cột/bảng cũ sau khi hết thời gian tương thích và có phê duyệt.

Không xóa field cũ trong cùng release mà consumer vẫn còn sử dụng.

### 8.2. Backfill và reprocess

Với dữ liệu lịch sử cần tính lại:

- Xác định khoảng ngày/partition.
- Ước tính thời gian và tài nguyên.
- Kiểm tra idempotency.
- Chạy ở vùng staging hoặc bảng version mới.
- Đối soát row count, key uniqueness và control total.
- Chỉ publish khi đạt validation.
- Ghi watermark và thời điểm dữ liệu.

### 8.3. Snapshot và backup

Trước migration có rủi ro cao, xác định:

- Snapshot/backup nào có thể khôi phục.
- RPO: mức mất dữ liệu tối đa chấp nhận được.
- RTO: thời gian mục tiêu để phục hồi.
- Ai có quyền restore.
- Restore có làm mất dữ liệu phát sinh sau snapshot không.
- Có cần replay CDC/event sau khi restore không.

Backup tồn tại không đồng nghĩa rollback đã sẵn sàng. Phải biết thời gian restore, quyền truy cập và cách đồng bộ dữ liệu mới phát sinh.

## 9. Xác định dependency và thứ tự triển khai

Các thành phần BI có quan hệ phụ thuộc. Thứ tự triển khai sai có thể làm report hỏng hoặc refresh đọc schema chưa sẵn sàng.

### 9.1. Ví dụ dependency

~~~text
Source / Connection
       |
       v
Warehouse Schema
       |
       v
ETL / ELT Pipeline
       |
       v
Data Mart
       |
       v
Semantic Model
       |
       v
Report / Dashboard
       |
       v
Subscription / Embed / Export
~~~

Security policy, refresh schedule, cache và monitoring có thể là dependency song song hoặc gate bắt buộc trước khi mở người dùng.

### 9.2. Thứ tự triển khai tham khảo

1. Xác nhận connection và quyền của deployment identity.
2. Triển khai schema tương thích.
3. Triển khai pipeline và cấu hình refresh.
4. Backfill/refresh dữ liệu cần thiết.
5. Chạy validation và đối soát.
6. Triển khai semantic model.
7. Kiểm tra relationship, measure và RLS.
8. Triển khai report/dashboard.
9. Cấu hình subscription, embed và export.
10. Chuyển người dùng sang phiên bản mới.
11. Refresh cache theo đúng thứ tự.
12. Chạy smoke test và bắt đầu monitoring.

Thứ tự thực tế phụ thuộc kiến trúc. Nếu semantic model mới có thể đọc schema cũ và mới, có thể triển khai trước cutover; nếu không, phải giữ các bước tương thích.

## 10. Release readiness gate

Không phát hành chỉ vì build thành công. Cần các cổng xác nhận độc lập.

| Gate | Điều kiện đạt | Người xác nhận |
|---|---|---|
| Scope | Inventory và impact assessment đầy đủ | Release Owner |
| Artifact | Version/checksum đúng với bản đã test | BI/DevOps |
| Data | Migration, backfill và reconciliation đạt | Data Engineering/QA |
| Metric | KPI và total đúng theo định nghĩa đã duyệt | KPI Owner |
| Security | Role, RLS, tenant isolation đạt | Security/Data Owner |
| Compatibility | Consumer quan trọng đã được kiểm tra | BI/Consumer Owner |
| Operations | Refresh, alert, log và capacity sẵn sàng | Operations |
| Rollback | Artifact cũ, dữ liệu và runbook sẵn sàng | Release Owner |
| Communication | Người dùng và help desk đã nhận thông tin | Business Owner |
| Approval | Đúng người có thẩm quyền phê duyệt | Change Owner |

### 10.1. Không bỏ qua hard gate

Các lỗi sau thường phải chặn release:

- RLS cho phép xem dữ liệu ngoài phạm vi.
- KPI trọng yếu lệch ngoài tolerance đã duyệt.
- Migration làm mất hoặc nhân đôi dữ liệu.
- Report quan trọng không tải được.
- Credential hoặc secret bị lộ.
- Không có cách khôi phục trạng thái đã biết tốt.
- Nguồn dữ liệu production chưa sẵn sàng.

Warning có thể được chấp nhận nếu có owner, lý do, thời hạn xử lý và phê duyệt rõ ràng.

## 11. Chọn chiến lược phát hành

### 11.1. Big-bang

Chuyển tất cả người dùng sang phiên bản mới tại một thời điểm.

Phù hợp khi phạm vi nhỏ, ít consumer, thời gian gián đoạn được chấp nhận và rollback đơn giản. Rủi ro là lỗi ảnh hưởng đồng loạt.

### 11.2. Phased rollout

Chuyển từng nhóm workspace, phòng ban, tenant hoặc report.

Phù hợp khi người dùng nhiều và cần giảm blast radius. Cần quản lý hai phiên bản trong thời gian chuyển tiếp và tránh việc cùng một KPI mang ý nghĩa khác nhau giữa các nhóm mà không có nhãn.

### 11.3. Pilot/canary

Cho một nhóm nhỏ dùng trước, theo dõi lỗi và phản hồi rồi mới mở rộng. Chọn nhóm có đại diện nghiệp vụ và quyền phù hợp; không chỉ chọn người dùng kỹ thuật.

### 11.4. Parallel run

Chạy phiên bản cũ và mới song song để đối chiếu kết quả trong một khoảng thời gian. Phù hợp với thay đổi KPI, logic tài chính hoặc semantic model có ảnh hưởng rộng.

Phải ghi rõ phiên bản nào là nguồn chính thức trong giai đoạn chạy song song.

### 11.5. Blue-green

Chuẩn bị môi trường hoặc bộ artifact mới độc lập (green) trong khi phiên bản hiện hành (blue) tiếp tục phục vụ. Sau khi kiểm thử, chuyển traffic/alias/pointer sang green. Nếu lỗi, chuyển lại blue.

Blue-green có thể giảm thời gian gián đoạn nhưng cần tài nguyên, cách đồng bộ dữ liệu và cơ chế chuyển đổi phù hợp với nền tảng BI.

## 12. Chuẩn bị cutover

Cutover là thời điểm chuyển từ phiên bản đang phục vụ sang phiên bản mới. Trước thời điểm này, cần chốt:

- Ngày, giờ, timezone và cửa sổ triển khai.
- Người điều phối và người có quyền quyết định tiếp tục/dừng.
- Danh sách thao tác theo thứ tự.
- Thời gian dự kiến cho từng bước.
- Người dùng bị ảnh hưởng và thông báo.
- Refresh nào cần tạm dừng hoặc xếp hàng.
- Snapshot/watermark cần ghi lại.
- Kiểm tra dữ liệu, quyền và report sau chuyển đổi.
- Trigger rollback và thời hạn ra quyết định.
- Kênh liên lạc khi có sự cố.

### 12.1. Freeze window

Nếu cần, tạm dừng thay đổi liên quan hoặc lịch refresh có thể xung đột trong cửa sổ cutover. Không nhất thiết dừng toàn bộ nguồn nghiệp vụ; phải xác định chính xác job nào cần pause và cách xử lý backlog sau đó.

### 12.2. Ghi baseline trước cutover

Lưu các số liệu chuẩn để so sánh:

- Row count theo bảng/partition.
- Tổng Sales, Cost, Profit hoặc KPI trọng yếu.
- Số đơn/khách hàng duy nhất.
- Watermark và source as-of.
- Refresh duration và error rate.
- Kết quả RLS theo user/role mẫu.
- Danh sách report và URL/ID đang hoạt động.

## 13. Runbook phát hành

Runbook biến kế hoạch thành các thao tác có thể thực hiện và kiểm chứng.

### 13.1. Mẫu bảng thao tác

| Bước | Người thực hiện | Thao tác | Expected result | Bằng chứng |
|---|---|---|---|---|
| 1 | Release Lead | Xác nhận change window và approvals | Tất cả gate đạt | Approval record |
| 2 | Data Engineer | Pause job xung đột | Không có refresh ghi cùng phạm vi | Scheduler state |
| 3 | Data Engineer | Apply schema migration | Schema version đúng | Migration log |
| 4 | Data Engineer | Deploy pipeline và backfill | Batch hoàn tất | Run ID/log |
| 5 | QA/KPI Owner | Reconcile dữ liệu | Control totals đạt | Test result |
| 6 | BI Developer | Deploy semantic model | Model xử lý thành công | Model version |
| 7 | BI Developer | Deploy report/dashboard | Visual và filter tải đúng | Smoke test |
| 8 | Security | Kiểm tra RLS/permissions | Quyền đúng | Access test |
| 9 | Release Lead | Switch alias/URL/workspace | Người dùng vào bản mới | Cutover timestamp |
| 10 | Operations | Resume schedule/cache | Refresh theo lịch | Refresh history |
| 11 | QA/Business Owner | Smoke test và UAT nhanh | Chức năng trọng yếu đạt | Sign-off |
| 12 | Release Lead | Công bố trạng thái | Release hoàn tất hoặc rollback | Release log |

### 13.2. Mỗi bước cần đủ thông tin

Một bước runbook phải nêu:

- Người thực hiện và người hỗ trợ.
- Môi trường và đối tượng tác động.
- Điều kiện bắt đầu.
- Lệnh/thao tác hoặc link hướng dẫn được kiểm soát.
- Expected result.
- Timeout và điều kiện thất bại.
- Cách xử lý nếu không đạt.
- Bằng chứng cần lưu.

Không dùng câu “triển khai model” mà không nêu model version, môi trường, kiểm tra sau triển khai và người chịu trách nhiệm.

## 14. Thiết kế rollback

Rollback phải được thiết kế trước khi deploy, không chờ đến khi xảy ra lỗi mới tìm bản cũ.

### 14.1. Các lớp rollback

| Lớp | Ví dụ | Cách quay lui |
|---|---|---|
| Report | Dashboard mới gây lỗi | Khôi phục artifact/report version cũ |
| Semantic model | Measure/relationship sai | Chuyển về model version cũ |
| Pipeline | ETL mới tạo dữ liệu sai | Tạm dừng job, deploy pipeline cũ hoặc forward-fix |
| Schema | Cột mới/đổi tên gây lỗi consumer | Giữ compatibility, revert migration nếu an toàn |
| Data | Backfill hoặc partition sai | Restore snapshot/partition hoặc chạy corrective migration |
| Security | RLS/role sai | Khôi phục policy đã biết tốt và xác minh quyền |
| Schedule/cache | Refresh hoặc cache sai | Khôi phục lịch/cấu hình cũ, invalidate cache phù hợp |
| Embed/API | Consumer không tương thích | Chuyển endpoint/version hoặc giữ API cũ |

### 14.2. Rollback không phải lúc nào cũng an toàn

Một số thay đổi có thể không đảo ngược trực tiếp:

- Dữ liệu production đã được ghi mới sau cutover.
- Cột cũ đã bị xóa và consumer vẫn phụ thuộc.
- Migration đã biến đổi dữ liệu làm mất thông tin gốc.
- Token/quyền đã được cấp ra bên ngoài.
- File export đã được tải xuống.
- Một kỳ báo cáo đã được gửi cho khách hàng hoặc cơ quan quản lý.

Trong các trường hợp này, có thể cần forward-fix, corrective migration, giữ song song schema cũ/mới hoặc phát hành bản sửa. Không khôi phục backup cũ một cách máy móc nếu sẽ làm mất giao dịch mới.

### 14.3. Phân biệt rollback và roll-forward

- **Rollback:** trở về artifact/configuration hoặc trạng thái dữ liệu trước đó.
- **Roll-forward:** sửa lỗi bằng một phiên bản mới hơn mà vẫn giữ dữ liệu hiện tại.

Dùng rollback khi trạng thái cũ còn an toàn và có thể phục hồi. Dùng roll-forward khi thay đổi dữ liệu không thể đảo ngược an toàn hoặc việc quay lại sẽ làm mất dữ liệu mới.

## 15. Trigger và quy trình ra quyết định rollback

Trigger cần đo được và được thống nhất trước khi release.

| Trigger | Ví dụ điều kiện | Hành động |
|---|---|---|
| KPI mismatch | Sai lệch vượt tolerance được phê duyệt | Dừng mở rộng, điều tra hoặc rollback |
| Security breach | User xem dữ liệu ngoài scope | Dừng truy cập ngay, xử lý incident |
| Critical report failure | Dashboard điều hành không tải | Khôi phục report/model cũ |
| Data loss/duplication | Row count hoặc key integrity không đạt | Dừng pipeline, giữ snapshot, đánh giá phục hồi |
| Refresh failure | Job trọng yếu lỗi liên tiếp | Dùng bản publish trước và khôi phục lịch |
| Performance regression | p95/error rate vượt ngưỡng release | Dừng rollout hoặc rollback |
| Consumer breakage | API/export/embedded app lỗi diện rộng | Chuyển consumer về version tương thích |

### 15.1. Trình tự khi kích hoạt rollback

1. Người phát hiện ghi nhận release ID, thời điểm và triệu chứng.
2. Release Lead đánh giá trigger và quyết định dừng rollout.
3. Tạm dừng job hoặc thao tác có thể làm tình hình xấu hơn.
4. Bảo toàn log, snapshot, watermark và trạng thái hiện tại.
5. Chọn rollback hay roll-forward theo loại thay đổi.
6. Thực hiện theo runbook và xác nhận từng bước.
7. Chạy smoke test, KPI reconciliation và RLS test.
8. Thông báo người dùng về trạng thái và ảnh hưởng.
9. Ghi incident/change record và kế hoạch khắc phục.

Nếu có sự cố bảo mật, ưu tiên cô lập quyền truy cập và xử lý theo incident response; không chờ quyết định rollback dashboard thông thường.

## 16. Theo dõi sau phát hành và đóng release

Một release chỉ nên đóng khi phiên bản mới ổn định và các điều kiện bàn giao đã đạt.

### 16.1. Theo dõi

- Refresh success/failure và duration.
- Query latency, p50/p95 và timeout.
- KPI/control totals.
- Row count, duplicate và null bất thường.
- RLS/access denied và sự kiện truy cập bất thường.
- Report usage, lỗi visual và feedback.
- Subscription, export và embed.
- Capacity, quota và chi phí vận hành.

### 16.2. Hypercare

Sau release quan trọng, bố trí một giai đoạn hypercare với owner kỹ thuật và nghiệp vụ sẵn sàng hỗ trợ. Thời lượng tùy mức rủi ro và SLA; không cần áp dụng cùng một số ngày cho mọi thay đổi.

### 16.3. Điều kiện đóng

- Tất cả gate bắt buộc đạt.
- Không còn incident mức nghiêm trọng chưa xử lý.
- Người dùng chính đã xác nhận.
- Tài liệu, catalog, lineage và runbook đã cập nhật.
- Lịch refresh, alert và phân phối hoạt động.
- Rollback artifact và bằng chứng được lưu theo chính sách.
- Change/release record có người phê duyệt và thời điểm đóng.

## 17. Áp dụng trên các nền tảng BI

Tên tính năng và khả năng triển khai phụ thuộc phiên bản, edition, license và kiến trúc tổ chức. Các hướng dẫn sau tập trung vào nguyên tắc cần kiểm tra.

### 17.1. Power BI

- Tách workspace/môi trường Development, Test và Production theo mô hình tổ chức.
- Dùng deployment pipeline hoặc quy trình promotion được quản lý nếu có.
- Kiểm tra semantic model, report, data source mapping, credentials và parameters.
- Xác minh refresh schedule, gateway, incremental refresh và partition.
- Kiểm tra RLS, app audience, export và Analyze in Excel.
- Lưu bản report/model trước release và ghi lại version sau deploy.
- Sau cutover, chạy refresh và smoke test trên workspace production.

Không giả định deployment pipeline tự chuyển mọi credential, gateway mapping hoặc quyền người dùng đúng như môi trường nguồn; phải xác nhận cấu hình ở đích.

### 17.2. Tableau

- Quản lý workbook, published data source, extract và project permission.
- Dùng project/workbook promotion hoặc quy trình đóng gói đã được tổ chức kiểm soát.
- Kiểm tra connection, extract refresh, user filter và subscription.
- Xác nhận revision/artifact cũ có thể phục hồi.
- Kiểm thử workbook trên site/project đích, không chỉ trên máy phát triển.
- Sau cutover, kiểm tra dashboard, download/export và quyền truy cập.

### 17.3. Looker

- Quản lý LookML trong version control và review workflow.
- Dùng quy trình deploy model/project đã được tổ chức cấu hình.
- Kiểm tra connection, model, Explore, PDT, aggregate table và datagroup.
- Xác nhận build các bảng dẫn xuất trước khi mở dashboard mới.
- Kiểm tra content validation, dashboard và scheduled delivery.
- Giữ version model trước đó và kế hoạch chuyển lại nếu release lỗi.

### 17.4. Looker Studio

- Kiểm tra report, data source, connector credentials và Extract Data.
- Quản lý quyền chia sẻ và danh sách người nhận.
- Lưu bản sao/version hoặc quy trình backup phù hợp với cách tổ chức quản lý report.
- Kiểm tra filter, blend, freshness và embed URL.
- Phát hành theo nhóm người xem và xác minh quyền tại nguồn.
- Không coi việc copy report là đủ để sao lưu mọi credential hoặc quyền nguồn.

### 17.5. Excel và Power Query

- Quản lý workbook mẫu trong vùng lưu trữ có version/history.
- Kiểm tra query connection, parameter, credential, PivotTable và Data Model.
- Phân biệt file mẫu với bản người dùng đã tùy biến.
- Có bản workbook trước release và hướng dẫn khôi phục.
- Kiểm tra Refresh All, formula, named range, macro và link ngoài nếu có.
- Tránh ghi đè file dùng chung khi người dùng đang chỉnh sửa.

## 18. Ví dụ thực hành: phát hành Sales Reporting v2

Một doanh nghiệp chuẩn bị phát hành Sales Reporting v2. Phiên bản mới bổ sung Product Category hierarchy, thêm filter Region Group và cập nhật semantic model. Các KPI Sales hiện hành phải giữ nguyên.

### 18.1. Phạm vi thay đổi

| Thành phần | Hiện tại | Phiên bản mới |
|---|---|---|
| Sales mart | Có Region và Store | Thêm Region Group |
| Semantic model | Region → Store | Region Group → Region → Store |
| Dashboard | Filter Region | Thêm Region Group filter |
| Product analysis | Category phẳng | Category hierarchy |
| RLS | Theo Region | Giữ nguyên phạm vi quyền |
| Refresh | Hàng ngày | Giữ lịch, cập nhật dependency |

### 18.2. Kế hoạch chuyển đổi

**Trước release**

1. Tạo Change/Release ID và chốt owner.
2. Kiểm tra lineage của Region, Store, Product và các dashboard.
3. Thêm Region Group vào schema theo cách tương thích.
4. Backfill Region Group cho dữ liệu lịch sử.
5. Deploy pipeline và semantic model vào staging.
6. Đối soát Sales, Orders và quyền RLS.
7. Cho nhóm Sales Operations pilot dashboard mới.
8. Chuẩn bị artifact cũ, snapshot và rollback runbook.

**Trong cutover**

1. Tạm dừng job có thể ghi vào bảng đang migration.
2. Áp dụng schema và pipeline đã kiểm thử.
3. Chạy validation và xác nhận backfill.
4. Deploy semantic model và dashboard v2.
5. Kiểm tra RLS theo user/Region mẫu.
6. Chuyển URL/app audience hoặc workspace sang bản mới.
7. Resume refresh và xác nhận cache.
8. Chạy smoke test với Business Owner.

**Sau release**

- Theo dõi refresh, query latency, KPI và RLS.
- Thu thập phản hồi pilot và người dùng.
- Giữ report v1 trong thời gian tương thích đã duyệt.
- Chỉ xóa field cũ sau khi consumer inventory xác nhận không còn phụ thuộc.

### 18.3. Điều kiện rollback minh họa

Rollback nếu xảy ra một trong các trường hợp:

- Sales hoặc Orders lệch baseline ngoài tolerance đã duyệt.
- Store Manager nhìn thấy Region ngoài quyền.
- Dashboard Executive không tải được sau thời gian khắc phục cho phép.
- Backfill thiếu Region Group hoặc tạo duplicate.
- Refresh production thất bại liên tiếp và không thể phục hồi trong cửa sổ release.

Nếu chỉ filter mới hiển thị sai nhưng dữ liệu và quyền vẫn an toàn, có thể tắt filter hoặc roll-forward bằng hotfix. Nếu RLS sai, dừng truy cập report bị ảnh hưởng ngay.

### 18.4. Phương án quay lui

1. Chuyển dashboard/app audience về report v1.
2. Chuyển semantic model về version đã biết tốt.
3. Khôi phục mapping/connection và refresh schedule trước đó.
4. Giữ Region Group mới trong schema nếu nó không gây xung đột và vẫn cần cho lần sửa tiếp theo.
5. Không xóa dữ liệu mới nếu không có bằng chứng dữ liệu sai hoặc yêu cầu phục hồi.
6. Chạy lại KPI, refresh và RLS smoke test trên version cũ.
7. Thông báo người dùng và ghi incident.

## 19. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Report lỗi field sau deploy | Schema/model/report triển khai sai thứ tự | Kiểm tra dependency và expand-contract |
| Production khác staging | Sửa tay hoặc config không được version hóa | Promote artifact đã kiểm thử, diff cấu hình |
| Refresh chạy giữa migration | Scheduler không được điều phối | Pause/queue job theo runbook |
| Credential staging bị dùng ở production | Mapping môi trường sai | Dùng secret/config riêng và allowlist |
| KPI sai sau release | Thiếu reconciliation hoặc metric test | Dừng rollout, đối soát và rollback/forward-fix |
| RLS bị mở rộng | Không test theo user/role | Chạy security gate trước cutover |
| Dashboard vẫn hiển thị kết quả cũ | Cache chưa refresh/invalidate | Kiểm tra thứ tự publish và cache |
| Rollback làm mất dữ liệu mới | Restore backup cũ không replay dữ liệu | Đánh giá RPO/RTO, CDC và roll-forward |
| Field cũ bị xóa quá sớm | Consumer chưa migration | Dùng expand-contract và deprecation period |
| Không biết ai quyết định rollback | Thiếu Release Lead và authority | Chỉ định decision owner trước release |
| Release kéo dài quá cửa sổ | Ước lượng thiếu hoặc dependency chưa sẵn sàng | Dừng ở checkpoint an toàn, reschedule |
| Người dùng không biết dashboard đổi | Thiếu communication plan | Gửi release note và hướng dẫn |
| Hotfix không được đồng bộ | Sửa trực tiếp production | Đưa patch về source control và các môi trường |
| Artifact cũ không còn | Không lưu immutable release | Lưu artifact/version và kiểm tra restore định kỳ |
| Không đóng được release | Thiếu owner, evidence hoặc hypercare | Dùng closure checklist và gán người xử lý |

## 20. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Tạo release record | Có release ID, owner, scope và ngày dự kiến |
| **AC-02** | Kiểm kê artifact | Có pipeline, schema, model, report và config |
| **AC-03** | Xác định dependency | Có thứ tự triển khai và owner |
| **AC-04** | Promotion Dev → Test | Đúng artifact/version |
| **AC-05** | Promotion Test → Staging | Không sửa khác artifact đã test |
| **AC-06** | Kiểm tra production config | Endpoint, workspace và tenant đúng |
| **AC-07** | Kiểm tra secret | Không lộ secret trong source/log |
| **AC-08** | Schema migration | Tương thích với consumer theo kế hoạch |
| **AC-09** | Backfill | Đủ partition và idempotent |
| **AC-10** | Data reconciliation | Row count/key/control total đạt |
| **AC-11** | Semantic model deploy | Measure, relationship và hierarchy đúng |
| **AC-12** | Report deploy | Visual, filter, drill hoạt động |
| **AC-13** | RLS test | User chỉ thấy dữ liệu được cấp |
| **AC-14** | Refresh schedule | Job chạy đúng dependency/timezone |
| **AC-15** | Cache | Không trả kết quả cũ ngoài policy |
| **AC-16** | Release readiness | Tất cả hard gate đạt |
| **AC-17** | Approval | Có đúng người phê duyệt |
| **AC-18** | Cutover | Chuyển sang version mới đúng thời điểm |
| **AC-19** | Smoke test | Report trọng yếu tải và hiển thị đúng |
| **AC-20** | Pilot | Nhóm pilot xác nhận theo tiêu chí |
| **AC-21** | Phased rollout | Nhóm sau chỉ mở khi nhóm trước đạt |
| **AC-22** | Parallel run | Chênh lệch cũ/mới được ghi nhận |
| **AC-23** | Trigger rollback | Điều kiện đo được và người quyết định rõ |
| **AC-24** | Rollback report/model | Khôi phục version đã biết tốt |
| **AC-25** | Rollback data migration | Không mất dữ liệu mới ngoài kế hoạch |
| **AC-26** | Roll-forward | Có corrective release và test |
| **AC-27** | Resume scheduler | Không tạo job chồng lấn hoặc batch trùng |
| **AC-28** | Post-release monitoring | KPI, refresh, latency và security đạt |
| **AC-29** | Communication | Người dùng nhận release note và hướng dẫn |
| **AC-30** | Release closure | Có evidence, owner, trạng thái và action còn lại |

Mỗi test cần lưu release ID, artifact version, môi trường, người thực hiện, thời điểm, expected result, actual result, log/screenshot phù hợp và PASS/FAIL.

## 21. Checklist trước khi phát hành và ghi nhớ

### 21.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Scope** | Biết rõ thành phần và người dùng bị ảnh hưởng |
| **Dependency** | Có thứ tự triển khai |
| **Environment** | Dev/Test/Staging/Production được phân biệt |
| **Artifact** | Có version và release manifest |
| **Configuration** | Tách theo môi trường và được kiểm tra |
| **Secrets** | Lưu an toàn, không nằm trong artifact client |
| **Migration** | Có expand-contract/backfill/validation khi cần |
| **Data snapshot** | Có watermark, baseline và phương án phục hồi |
| **Security** | RLS, role, tenant và export đã test |
| **Readiness gates** | Các điều kiện bắt buộc đạt |
| **Strategy** | Big-bang/phased/pilot/parallel/blue-green đã chọn |
| **Cutover** | Có cửa sổ, owner và runbook |
| **Rollback** | Có trigger, artifact cũ và cách xử lý dữ liệu |
| **Communication** | Người dùng và support biết kế hoạch |
| **Monitoring** | Có KPI, refresh, latency và error alert |
| **Closure** | Có bằng chứng và người chịu trách nhiệm |

### 21.2. Ghi nhớ

Phát hành BI là chuyển đồng bộ dữ liệu, pipeline, semantic model, dashboard, quyền và lịch vận hành. Trước khi triển khai, hãy kiểm kê artifact và dependency, quản lý version, tách cấu hình/secret theo môi trường và kiểm tra migration dữ liệu.

Chọn chiến lược release theo blast radius và khả năng tương thích. Cutover cần runbook có thứ tự, owner, expected result và checkpoint. Rollback phải có trigger đo được và phân biệt rõ việc khôi phục report/model với việc khôi phục dữ liệu. Nếu rollback có nguy cơ làm mất dữ liệu mới, cân nhắc roll-forward hoặc corrective migration.

**Chỉ đóng release khi các gate đã đạt, người dùng có thể sử dụng phiên bản mới, dữ liệu và quyền được xác minh, monitoring ổn định và phương án quay lui đã được ghi nhận.**