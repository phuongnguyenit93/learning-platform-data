# Thiết lập người phê duyệt, thời hạn và bằng chứng chấp thuận

> **Chương:** Cổng kiểm soát  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế chính sách phê duyệt theo mức rủi ro và phạm vi tác động của release.
2. Chỉ định đúng người có thẩm quyền, vai trò tham vấn và số lượng phê duyệt cần thiết.
3. Phân biệt người thực hiện, người đánh giá, người phê duyệt và người chịu trách nhiệm vận hành.
4. Đặt thời hạn phản hồi, thời điểm triển khai và thời hạn hiệu lực của bằng chứng.
5. Xác định bộ bằng chứng tối thiểu để đánh giá một release trước khi mở rộng traffic.
6. Gắn quyết định phê duyệt với artifact, cấu hình, môi trường và giai đoạn rollout cụ thể.
7. Thiết kế trạng thái pending, approved, rejected, expired, revoked và superseded trong workflow.
8. Xử lý quá hạn, thiếu bằng chứng, thay đổi release và trường hợp khẩn cấp có kiểm toán.
9. Tích hợp cổng tự động và phê duyệt thủ công trong pipeline triển khai Kubernetes hoặc cloud.
10. Lưu lại quyết định và bằng chứng để có thể truy vết, kiểm toán và cải tiến chính sách.

## 1. Vì sao cần quy định người phê duyệt, thời hạn và bằng chứng?

Một quality gate chỉ có ý nghĩa khi biết ai có quyền quyết định, họ cần quyết định trước thời điểm nào và dựa trên thông tin nào. Nếu pipeline chỉ hiển thị một nút Approve mà không giới hạn phạm vi hoặc không lưu bằng chứng, quyết định đó khó bảo đảm release đã được xem xét đúng cách.

Ví dụ một release thay đổi API, migration database và tăng traffic Canary từ 5% lên 50%. Các câu hỏi cần trả lời:

- Ai có thẩm quyền xác nhận contract API tương thích?
- Ai đánh giá migration có thể rollback hay cần forward fix?
- Ai chịu trách nhiệm về SLO, capacity và khả năng phục hồi?
- Người phê duyệt đã xem đúng image digest và cấu hình sắp triển khai chưa?
- Kết quả kiểm thử có còn mới khi release thực sự bắt đầu không?
- Nếu chưa có ai phản hồi trước thời hạn thì pipeline xử lý thế nào?
- Nếu image hoặc cấu hình đổi sau khi được duyệt thì quyết định cũ còn hiệu lực không?

Một quy trình có thể ghi nhận "đã duyệt" nhưng vẫn không an toàn nếu người duyệt không đúng thẩm quyền, evidence thuộc release khác hoặc quyết định đã hết hạn.

**Một approval hợp lệ phải có đủ bốn yếu tố: người có thẩm quyền, phạm vi rõ ràng, bằng chứng phù hợp và thời hạn còn hiệu lực.**

## 2. Phân biệt quality gate tự động và approval gate thủ công

### 2.1. Quality gate tự động

Quality gate tự động đánh giá điều kiện có thể kiểm tra bằng máy, ví dụ:

- Unit, integration và contract test đạt.
- Image được scan và đáp ứng policy bảo mật.
- Manifest hợp lệ, image digest tồn tại.
- Deployment đạt readiness và availability.
- Error rate, latency và saturation nằm trong guardrail.
- Backfill hoàn tất và reconciliation đạt.
- Không có drift ngoài release manifest.
- Rollback artifact và cấu hình còn sẵn sàng.

Kết quả phải có trạng thái rõ ràng như pass, fail hoặc inconclusive. Không xem thiếu dữ liệu là pass.

### 2.2. Approval gate thủ công

Approval gate yêu cầu một người hoặc nhóm có thẩm quyền đưa ra quyết định dựa trên bằng chứng và bối cảnh, ví dụ:

- Service owner xác nhận release phù hợp với phạm vi nghiệp vụ.
- SRE/on-call lead xác nhận capacity và kế hoạch vận hành.
- Database owner xác nhận migration và phương án phục hồi.
- Security approver đánh giá thay đổi quyền truy cập hoặc ranh giới bảo mật.
- Business owner chấp thuận maintenance window hoặc tác động người dùng.

Approval thủ công không thay thế test hoặc metric có thể tự động hóa. Người phê duyệt cần xem kết quả gate, rủi ro còn lại và quyết định có tiếp tục trong phạm vi được yêu cầu hay không.

### 2.3. Kết hợp hai loại gate

Một workflow thường có thứ tự:

1. Pipeline kiểm tra artifact, test và policy.
2. Candidate triển khai vào phạm vi nhỏ hoặc môi trường xác minh.
3. Hệ thống thu thập health metrics và business metrics.
4. Gate tự động đánh giá guardrail.
5. Người có thẩm quyền xem evidence và quyết định promotion nếu chính sách yêu cầu.
6. Pipeline mở rộng traffic hoặc dừng release.

Không nên để một người bấm Approve có thể làm cho test thất bại hoặc hard safety gate tự động chuyển thành pass. Nếu cần ngoại lệ, phải có quy trình override riêng, quyền hạn riêng và audit record.

## 3. Xác định mức rủi ro trước khi chọn người phê duyệt

Số lượng và loại approver nên phụ thuộc vào khả năng ảnh hưởng người dùng, dữ liệu, bảo mật và khả năng phục hồi. Không phải release nào cũng cần cùng một nhóm người duyệt.

### 3.1. Các chiều đánh giá rủi ro

| Chiều rủi ro | Câu hỏi đánh giá |
|---|---|
| Phạm vi tác động | Một service, một tenant, một region hay toàn production? |
| Tính quan trọng | Có ảnh hưởng thanh toán, đơn hàng, xác thực hoặc dữ liệu cốt lõi? |
| Khả năng đảo ngược | Có thể rollback nhanh và an toàn không? |
| Thay đổi dữ liệu | Có migration, backfill, drop schema hoặc thay đổi semantics? |
| Tương thích | Old/new version, client, worker và consumer có thể cùng chạy? |
| Bảo mật | Có thay đổi IAM, secret, network policy hoặc quyền dữ liệu? |
| Downtime | Có maintenance window hoặc gián đoạn được chấp thuận? |
| Blast radius | Lỗi có thể lan sang shared dependency hoặc nhiều tenant? |
| Độ mới | Đây là thay đổi đã diễn tập hay một kiến trúc/technology mới? |
| Khả năng quan sát | Có metric, alert và rollback signal đủ rõ không? |

Có thể dùng thang điểm để hỗ trợ phân loại, nhưng không để điểm tổng che khuất một rủi ro nghiêm trọng. Ví dụ migration xóa dữ liệu không thể phục hồi có thể cần phê duyệt chuyên biệt dù phạm vi chỉ một service.

### 3.2. Ví dụ phân loại

| Mức | Ví dụ | Approval thường cần |
|---|---|---|
| Thấp | Patch nhỏ, không đổi schema/API, rollback nhanh | Tự động gate và service owner theo policy |
| Trung bình | Thay đổi logic service, rollout production theo Rolling Update | Service owner hoặc release owner; SRE nếu có rủi ro vận hành |
| Cao | Canary tới nhiều tenant, Blue-Green cutover, thay đổi protocol hoặc shared dependency | Service owner và SRE; thêm owner dữ liệu/security theo phạm vi |
| Rất cao | Drop schema, thay đổi dữ liệu khó đảo ngược, auth/IAM diện rộng, downtime toàn hệ thống | Các owner chuyên môn liên quan, release/change authority và quy trình kiểm soát tăng cường |

Đây là ví dụ chính sách. Tổ chức cần định nghĩa tiêu chí và quyền hạn thực tế của mình, không chỉ dùng tên mức rủi ro.

### 3.3. Chọn gate theo chiến lược triển khai

- **Recreate:** cần xác nhận downtime được chấp thuận, readiness sau khởi động và khả năng khôi phục; phù hợp có approval vận hành khi tác động người dùng đáng kể.
- **Rolling Update:** cần gate về surge/unavailable, readiness, version compatibility và health theo từng batch.
- **Blue-Green:** cần xác nhận Green đủ điều kiện nhận traffic, Blue còn khả năng phục hồi, data compatibility và điều kiện cutover.
- **Canary:** cần gate ở từng bước tăng traffic, với số mẫu tối thiểu, cửa sổ quan sát và guardrail đã định nghĩa.

Một approval cho bước bắt đầu Canary 5% không mặc nhiên cho phép tăng lên 50% hoặc 100%. Promotion gate ở mỗi mức cần được đánh giá theo policy đã công bố.

## 4. Chỉ định người phê duyệt và trách nhiệm

### 4.1. Các vai trò thường gặp

| Vai trò | Trách nhiệm chính | Có thể phê duyệt nội dung nào? |
|---|---|---|
| Service owner | Chịu trách nhiệm service, contract và hành vi nghiệp vụ | Release scope, compatibility, readiness của service |
| Release manager | Điều phối lịch, dependency và release record | Điều kiện quy trình, cửa sổ triển khai, completeness |
| SRE/operations lead | SLO, capacity, alert, rollback và incident readiness | Health gate, rollout plan, operational risk |
| Database owner | Schema, migration, backup/restore và data integrity | Expand/contract, backfill, data recovery |
| Security approver | IAM, secrets, network, threat model và security findings | Security exception và thay đổi quyền |
| Product/business owner | Tác động người dùng, nghiệp vụ và thời điểm phát hành | Business acceptance, downtime hoặc feature exposure |
| Change authority | Điều phối thay đổi có tác động rộng theo policy | Release/change có rủi ro hoặc yêu cầu kiểm soát đặc biệt |

Một người có thể giữ nhiều vai trò ở đội nhỏ, nhưng cần ghi rõ vai trò nào họ đang thực hiện và các trường hợp yêu cầu tách biệt người tạo với người phê duyệt.

### 4.2. RACI

RACI giúp xác định ai thực hiện, ai chịu trách nhiệm cuối cùng, ai được tham vấn và ai cần được thông báo.

- **R — Responsible:** thực hiện công việc.
- **A — Accountable:** chịu trách nhiệm cuối cùng và đưa ra quyết định thuộc phạm vi.
- **C — Consulted:** cung cấp chuyên môn trước quyết định.
- **I — Informed:** được thông báo về kết quả.

Ví dụ:

| Hoạt động | Developer | Service owner | SRE | DB owner | Security |
|---|---|---|---|---|---|
| Chuẩn bị artifact và test | R | A | C | C | C |
| Đánh giá rollout/health | C | A | R | I | I |
| Migration database | R | C | C | A | I |
| Thay đổi IAM/network | R | C | C | I | A |
| Promotion production | R | A | C/A theo policy | C nếu có data change | C nếu có security change |
| Đóng rollback window | R | A | C | A nếu schema liên quan | I |

Bảng này minh họa. Cần tránh tình trạng một vai trò được gán A cho mọi thứ hoặc không có người chịu trách nhiệm cuối cùng.

### 4.3. Tách biệt người tạo và người duyệt

Với release rủi ro cao, người tạo thay đổi không nên tự phê duyệt ngoại lệ cho chính thay đổi đó nếu chính sách yêu cầu independent review.

Có thể áp dụng:

- Người tạo release không được là approver duy nhất.
- Người phê duyệt phải có quyền đúng phạm vi service/environment.
- Approval của security phải đến từ role được chỉ định.
- Người trực production có thể được quyền dừng release, nhưng không nhất thiết có quyền chấp thuận mọi thay đổi dữ liệu.
- Một approval không thể được tái sử dụng cho release khác.

Tách biệt không có nghĩa mọi thao tác cần hai người. Mức kiểm soát cần tương xứng với rủi ro và quy mô đội ngũ.

### 4.4. Quorum và nhiều approver

Một gate có thể yêu cầu:

- Một approval từ service owner.
- Một approval từ SRE khi thay đổi ảnh hưởng availability.
- Một approval từ database owner khi có destructive migration.
- Một approval từ security khi thay đổi IAM hoặc dữ liệu nhạy cảm.

Nếu cần nhiều người, định nghĩa rõ quorum: tất cả vai trò bắt buộc, một người trong nhóm được ủy quyền, hay số lượng tối thiểu. Không dùng cụm "cần team approve" mà không xác định danh sách và điều kiện.

## 5. Xây dựng approval matrix theo loại thay đổi

Approval matrix giúp pipeline chọn đúng người mà không cần hỏi tất cả mọi người cho mọi release.

| Loại thay đổi | Service owner | SRE | DB owner | Security | Business/change |
|---|---|---|---|---|---|
| Patch không đổi contract | Theo policy | Theo policy | — | — | — |
| Thay đổi resource/replica | Bắt buộc nếu ảnh hưởng service | Bắt buộc khi ảnh hưởng capacity | — | Khi có network/IAM | Theo phạm vi |
| Canary/traffic split | Bắt buộc | Bắt buộc | Khi có data change | Khi có exposure nhạy cảm | Theo policy |
| Blue-Green cutover | Bắt buộc | Bắt buộc | Khi shared schema thay đổi | Khi có security scope | Khi có user impact |
| Schema expand/backfill | Bắt buộc | Tham vấn | Bắt buộc | Khi có dữ liệu nhạy cảm | Theo tác động |
| Drop column/table | Bắt buộc | Bắt buộc theo policy | Bắt buộc | Khi liên quan retention/data policy | Change authority |
| IAM/auth/network policy | Bắt buộc | Tham vấn | — | Bắt buộc | Theo phạm vi |
| Downtime có kế hoạch | Bắt buộc | Bắt buộc | Khi database liên quan | Theo policy | Bắt buộc |

Dấu "—" nghĩa là không mặc định cần vai trò đó; vẫn có thể cần nếu phạm vi thực tế liên quan.

### 5.1. Approval theo stage

Thay vì một approval bao trùm cả release, có thể tách:

1. **Build approval:** thường tự động, kiểm tra artifact và provenance.
2. **Deploy to test/staging:** tự động hoặc service owner.
3. **Start production rollout:** approval theo mức rủi ro.
4. **Promote Canary/Blue-Green:** approval hoặc auto gate sau quan sát.
5. **Contract/destructive change:** approval riêng sau rollback window.
6. **Close release:** xác nhận evidence và audit record.

Tách stage giúp người phê duyệt biết họ đang cho phép hành động nào. Không nên dùng một nút "Approve release" mơ hồ cho cả deploy, mở traffic và xóa schema.

## 6. Nội dung bắt buộc trong yêu cầu phê duyệt

Một approval request cần cho người duyệt biết điều gì sẽ xảy ra và họ đang chấp thuận phạm vi nào.

### 6.1. Thông tin release

- Release ID và service.
- Environment/cluster/region/tenant scope.
- Image digest hoặc artifact immutable ID.
- Source commit và build provenance.
- Config revision, feature flag revision.
- Database/schema migration version.
- API/event/protocol contract version.
- Chiến lược rollout và traffic steps.
- Thời gian dự kiến và timezone.

### 6.2. Mô tả tác động

- Thay đổi chính và lý do.
- Người dùng/workload bị ảnh hưởng.
- Downtime hoặc degradation dự kiến.
- Dependency/shared resource liên quan.
- Version skew được cho phép.
- Rủi ro đã biết và biện pháp giảm thiểu.
- Điều gì không nằm trong phạm vi approval.

### 6.3. Kế hoạch vận hành

- Pre-deploy checks.
- Readiness/health checks.
- Canary/rollout schedule.
- Metrics và guardrail.
- Điều kiện pause/rollback.
- Người trực và người chịu trách nhiệm.
- Rollback artifact, config và data compatibility.
- Runbook hoặc link tới hướng dẫn phục hồi.
- Điều kiện dừng nếu quá deadline.

### 6.4. Bằng chứng phải xem được

Yêu cầu phê duyệt không nên chỉ có một dòng "CI passed". Cần liên kết tới kết quả cụ thể:

- Test report theo commit/artifact.
- Contract/integration test.
- Security scan và policy result.
- Image digest/provenance.
- Deployment plan hoặc manifest diff.
- SLO/health dashboard.
- Canary analysis và số mẫu.
- Migration/backfill/reconciliation report.
- Backup/restore rehearsal nếu thay đổi dữ liệu.
- Rollback rehearsal hoặc bằng chứng tương thích.
- Incident/exception record nếu có.

Evidence phải gắn với đúng release candidate. Nếu link trỏ tới dashboard tổng không có filter theo version, người duyệt khó xác minh kết quả thuộc candidate nào.

## 7. Bằng chứng tốt cần có nguồn gốc và thời điểm

### 7.1. Provenance

Mỗi evidence nên có metadata tối thiểu:

- Evidence ID hoặc URL ổn định.
- Loại evidence.
- Nguồn tạo: pipeline, scanner, test system, observability platform.
- Release ID/image digest/commit liên quan.
- Environment và scope.
- Thời điểm tạo.
- Kết quả và ngưỡng policy.
- Người hoặc service tạo.
- Chữ ký/attestation nếu hệ thống hỗ trợ.

Không chỉ lưu ảnh chụp dashboard nếu có thể lưu query, report hoặc machine-readable result. Ảnh chụp hữu ích để minh họa nhưng khó lọc, kiểm tra và xác minh provenance.

### 7.2. Evidence freshness

Bằng chứng có thể hết giá trị theo thời gian:

- Test chạy trước khi artifact được build lại.
- Security scan chạy trên digest cũ.
- Backup verification đã quá lâu hoặc backup policy thay đổi.
- Capacity dashboard phản ánh giờ thấp điểm, trong khi release vào peak.
- Canary metrics thuộc candidate/config khác.
- Migration report được tạo trước khi backfill mới chạy lại.

Đặt freshness policy theo loại evidence. Không cần mọi report hết hạn cùng một thời điểm.

### 7.3. Evidence completeness

Thiếu evidence phải có trạng thái rõ:

- `PASS`: bằng chứng có, đúng scope và đạt policy.
- `FAIL`: bằng chứng cho thấy điều kiện không đạt.
- `MISSING`: chưa có bằng chứng.
- `STALE`: bằng chứng quá hạn hoặc không còn đúng release.
- `INCONCLUSIVE`: dữ liệu không đủ hoặc không đáng tin.

Không biến MISSING, STALE hoặc INCONCLUSIVE thành PASS chỉ vì thời hạn approval sắp hết.

### 7.4. Không đưa bí mật vào evidence

Evidence có thể chứa log, manifest, environment variable hoặc URL. Trước khi đính kèm:

- Redact secret, token, private key và credential.
- Hạn chế dữ liệu cá nhân và payload production.
- Dùng quyền truy cập tối thiểu.
- Không nhúng credential vào URL.
- Giữ audit log về người truy cập evidence nếu cần.
- Dùng link có thời hạn hoặc hệ thống phân quyền phù hợp.

## 8. Thiết lập deadline và thời hạn hiệu lực

Từ "deadline" thường bị dùng cho nhiều loại mốc khác nhau. Cần tách rõ để pipeline không hiểu nhầm.

### 8.1. Bốn loại thời hạn

| Loại thời hạn | Ý nghĩa | Ví dụ |
|---|---|---|
| Response deadline | Hạn người duyệt phản hồi | Trước 16:00 ngày phát hành |
| Deployment window | Khoảng thời gian được phép triển khai | 20:00–22:00 UTC+7 |
| Evidence freshness/expiry | Bằng chứng còn được xem là hợp lệ tới khi nào | Canary report tối đa 30 phút |
| Approval validity | Quyết định đã duyệt được dùng trong bao lâu | 4 giờ kể từ lúc duyệt |

Một release có thể được duyệt đúng hạn nhưng deployment window đã qua. Khi đó cần xác nhận lịch mới và freshness của evidence trước khi triển khai.

### 8.2. Đặt response deadline

Deadline nên được tính ngược từ thời điểm triển khai:

1. Xác định deployment window.
2. Ước tính thời gian xử lý nếu approver yêu cầu bổ sung.
3. Dành thời gian cho escalation.
4. Đặt response deadline trước thời điểm bắt đầu.
5. Ghi timezone và người nhận thông báo.

Không đặt deadline quá ngắn khiến người duyệt chỉ có thể bấm đồng ý mà không xem evidence. Cũng không đặt deadline quá dài khiến release treo không có người chịu trách nhiệm.

### 8.3. Approval validity

Approval nên có TTL hoặc mốc hết hạn. Ví dụ một approval production hợp lệ trong 4 giờ kể từ thời điểm ký, với điều kiện release digest và config revision không thay đổi.

Khi hết hạn:

- Approval chuyển sang expired.
- Pipeline yêu cầu đánh giá lại evidence cần freshness.
- Không tự động coi approval cũ là chấp thuận cho deployment window khác.
- Có thể tái sử dụng evidence chưa hết hạn nếu policy cho phép và release scope vẫn giống.

### 8.4. Deadline quá hạn thì làm gì?

Với promotion production, mặc định an toàn là không tự động promote khi thiếu approval bắt buộc.

Có thể:

- Giữ pipeline ở trạng thái blocked/expired.
- Gửi nhắc và escalation tới approver dự phòng.
- Hủy deployment window đã qua.
- Yêu cầu người điều phối chọn lịch mới.
- Chạy lại evidence đã hết hạn.
- Đóng request nếu không còn cần phát hành.

Không dùng "không phản hồi nghĩa là đồng ý" cho gate production hoặc thay đổi phá hủy trừ khi tổ chức có chính sách cụ thể, được phê duyệt và phạm vi cực kỳ rõ. Một timeout không phải là bằng chứng an toàn.

### 8.5. Evidence có deadline riêng

Ví dụ:

- Unit test gắn với digest có thể còn hợp lệ lâu hơn dashboard capacity.
- Canary result chỉ hợp lệ cho candidate, traffic split và cửa sổ đã đo.
- Backup restore test có thể có chu kỳ định kỳ, nhưng cần đánh giá lại nếu backup policy hoặc database topology đổi.
- Security scan có thể cần chạy lại khi image digest hoặc dependency thay đổi.

Đặt freshness TTL theo bản chất evidence và rủi ro mà nó kiểm soát.

## 9. Trạng thái approval và vòng đời quyết định

### 9.1. Các trạng thái nên có

- **Draft:** yêu cầu đang được chuẩn bị.
- **Pending:** đã gửi tới approver, đang chờ.
- **Approved:** các điều kiện phê duyệt bắt buộc đã đạt.
- **Rejected:** approver từ chối và nêu lý do.
- **Expired:** quá response deadline hoặc approval validity.
- **Revoked:** approval bị thu hồi do phát hiện rủi ro hoặc điều kiện thay đổi.
- **Superseded:** release/request mới thay thế request cũ.
- **Cancelled:** release bị hủy bởi người có thẩm quyền.

Không gộp Rejected, Expired và Cancelled thành một trạng thái chung vì chúng có ý nghĩa vận hành khác nhau.

### 9.2. State machine

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: gửi yêu cầu
    Pending --> Approved: đủ approver chấp thuận
    Pending --> Rejected: có quyết định từ chối
    Pending --> Expired: hết response deadline
    Pending --> Cancelled: hủy release
    Approved --> Revoked: evidence/risk thay đổi
    Approved --> Expired: hết approval validity
    Approved --> Superseded: release mới thay thế
    Approved --> Deployed: gate và deployment window hợp lệ
    Rejected --> Draft: sửa và gửi lại
    Expired --> Draft: gia hạn/tạo request mới
    Revoked --> Draft: khắc phục và đánh giá lại
    Superseded --> [*]
    Cancelled --> [*]
    Deployed --> [*]
```

Các trạng thái và chuyển tiếp cần được lưu bằng event/audit record. Không cho phép sửa trực tiếp lịch sử quyết định để làm như approval chưa từng bị revoke.

### 9.3. Từ chối và yêu cầu sửa đổi

Approver nên có lựa chọn:

- Approve.
- Reject với lý do bắt buộc.
- Request changes hoặc yêu cầu evidence bổ sung.
- Abstain nếu không thuộc chuyên môn hoặc có xung đột lợi ích.

Request changes có thể đưa yêu cầu về Draft hoặc trạng thái cần bổ sung, nhưng phải giữ lại lịch sử phản hồi và deadline mới.

## 10. Approval phải gắn với release scope bất biến

### 10.1. Phạm vi approval

Một approval nên gắn ít nhất với:

- Release ID.
- Artifact/image digest.
- Source commit.
- Config revision.
- Feature flag revision nếu ảnh hưởng behavior.
- Database migration/schema target.
- Environment/cluster/region.
- Traffic stage hoặc promotion step.
- Rollout strategy.
- Evidence set/version.
- Policy version.

Ví dụ approval cho image digest A ở staging không thể tự động dùng cho digest B ở production.

### 10.2. Thay đổi nào làm approval mất hiệu lực?

Tùy policy, các thay đổi sau thường yêu cầu đánh giá lại hoặc phê duyệt lại:

- Image digest thay đổi.
- Manifest hoặc Helm values thay đổi ngoài phạm vi cho phép.
- Resource limit, replica count hoặc rollout strategy đổi đáng kể.
- Traffic percentage hoặc cohort scope vượt mức đã duyệt.
- Migration hoặc schema target thay đổi.
- Feature flag bật code path mới.
- Security finding mới xuất hiện.
- Evidence bị thu hồi hoặc hết hạn.
- Deployment window thay đổi quá phạm vi approval.
- Risk classification tăng.

Một thay đổi nhỏ có thể được policy cho phép mà không cần phê duyệt lại, nhưng phải định nghĩa trước. Không tự suy luận rằng "chỉ đổi config" là không đáng kể.

### 10.3. Promotion approval không phải blanket approval

Ví dụ:

- Approve Canary 5% trong 30 phút.
- Sau khi health gate đạt, pipeline yêu cầu approve hoặc auto gate riêng để lên 25%.
- Tới 50%, cần kiểm tra thêm business metrics/capacity.
- 100% traffic cần promotion decision cuối theo policy.

Phạm vi approval phải ghi rõ stage, tỷ lệ, audience và thời gian. Nếu candidate thay đổi trong lúc thử nghiệm, evidence và approval liên quan có thể phải làm lại.

## 11. Bằng chứng cho từng giai đoạn triển khai

### 11.1. Trước deploy

Bằng chứng thường gồm:

- Build provenance và image digest.
- Unit/integration/contract test.
- Security scan.
- Manifest/config diff.
- Dependency và compatibility matrix.
- Migration plan và backfill estimate.
- Backup/restore readiness.
- Rollback plan và artifact cũ.
- SLO/capacity baseline.
- Change record và approver assignment.

### 11.2. Sau khi candidate vào môi trường nhỏ

Bằng chứng bổ sung:

- Pod/instance readiness và restart.
- Smoke test.
- Error/latency theo version.
- Dependency saturation.
- Canary sample size và observation duration.
- Business operation success.
- Session/connection behavior nếu có.
- Data correctness và reconciliation.
- Log/trace có release ID.

### 11.3. Trước promotion

Cần kiểm tra:

- Tất cả hard guardrail đạt.
- Metric window đủ dài và sample đủ.
- Không có data loss hoặc security regression.
- Candidate không gây spillover nghiêm trọng lên stable.
- Version/config thực tế đúng với release đã duyệt.
- Evidence chưa stale.
- Rollback vẫn khả thi trong rollback window.
- Approval cho promotion stage còn hiệu lực.

### 11.4. Trước contract hoặc destructive operation

Đây là gate riêng, không dùng approval deploy thông thường:

- Không còn old reader/writer/worker.
- Backfill và reconciliation hoàn tất.
- Rollback window đã đóng có phê duyệt.
- Backup/PITR đã kiểm chứng theo policy.
- DDL lock/duration đã đánh giá.
- Data owner và service owner chấp thuận.
- Có forward recovery hoặc restore plan.
- Có change window và người trực.

## 12. Tích hợp approval trong pipeline Kubernetes hoặc cloud

### 12.1. Approval không phải tính năng transaction nguyên tử của Kubernetes

Kubernetes Deployment controller tự reconcile desired state; nó không cung cấp một approval transaction tổng quát cho nhiều Deployment hoặc cho việc promotion giữa các ring.

Approval thường được điều phối bởi:

- CI/CD pipeline.
- GitOps workflow có policy/approval integration.
- Release orchestration platform.
- Cloud deployment service có stage/approval.
- Policy engine hoặc custom controller được tổ chức xây dựng.

Dù công cụ nào, cần giữ release manifest, approval record và trạng thái deployment có thể đối chiếu.

### 12.2. Ví dụ manifest approval (minh họa)

Cấu trúc dưới đây là dữ liệu minh họa cho một hệ thống release nội bộ, không phải Kubernetes API chuẩn:

```yaml
release:
  id: checkout-api-r42
  artifact:
    image: registry.example.com/checkout-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    source_commit: 8f3a1c2
  target:
    environment: production
    region: ap-southeast-1
    stage: canary-10-percent
  rollout:
    strategy: canary
    traffic_percent: 10
    observation_minutes: 30
  risk:
    level: high
    reasons:
      - payment-path-change
      - shared-database-query-change
  approval:
    required_roles:
      - service-owner
      - sre-lead
    response_deadline: "2026-12-01T09:00:00+07:00"
    valid_until: "2026-12-01T13:00:00+07:00"
    quorum: all_required_roles
  evidence:
    test_report: "evidence://checkout-api-r42/tests"
    security_report: "evidence://checkout-api-r42/security"
    compatibility_report: "evidence://checkout-api-r42/contracts"
    rollback_plan: "evidence://checkout-api-r42/rollback"
```

Các URL, digest và thời điểm chỉ là ví dụ. Pipeline cần sinh metadata từ release thực tế, dùng timezone rõ ràng và kiểm tra evidence reference có thể truy cập.

### 12.3. Ví dụ pipeline pseudocode

```text
release = resolve_immutable_release()

assert automated_checks_pass(release)
assert evidence_is_complete_and_fresh(release)

risk = classify_risk(release)
approvers = policy.required_approvers(risk, release.scope)

request = create_approval_request(
    release_id = release.id,
    artifact_digest = release.digest,
    scope = release.target,
    evidence = release.evidence,
    approvers = approvers,
    response_deadline = policy.deadline(risk),
    approval_ttl = policy.approval_ttl(risk)
)

decision = wait_for_decision(request)

if decision == "approved":
    assert approval_matches_release_and_stage(request, release)
    assert evidence_is_still_fresh(release)
    deploy_or_promote(release)
else:
    block_promotion_and_record_reason(decision)
```

Đây là pseudocode mô tả policy, không phải cú pháp của một CI/CD vendor cụ thể. Implementation cần lưu trạng thái bền vững, xử lý webhook/retry idempotent và kiểm tra quyền approver ở server side.

### 12.4. Không tin dữ liệu approval do client gửi

Pipeline phải xác minh approval ở phía server:

- Danh tính đã xác thực.
- Role và scope hiện còn hiệu lực.
- Người duyệt có thuộc danh sách được chỉ định không.
- Approval chưa hết hạn hoặc bị revoke.
- Artifact digest và release scope trùng khớp.
- Quorum đã đạt.
- Evidence không bị thay thế hoặc thu hồi.

Không chấp nhận một biến môi trường do người chạy pipeline tự đặt thành `APPROVED=true` làm bằng chứng phê duyệt.

## 13. Escalation, quá hạn và phê duyệt khẩn cấp

### 13.1. Escalation khi approver không phản hồi

Một quy trình có thể:

1. Gửi yêu cầu tới approver chính.
2. Nhắc trước response deadline.
3. Khi gần hết hạn, thông báo cho approver dự phòng hoặc release manager.
4. Khi hết hạn, chuyển request thành Expired.
5. Giữ deployment blocked và yêu cầu lịch/approval mới.

Escalation không tự chuyển quyền phê duyệt cho người nhận thông báo. Người dự phòng phải có quyền được cấp trước trong approval policy.

### 13.2. Approver vắng mặt

Chuẩn bị trước:

- Primary approver.
- Backup approver.
- Nhóm role được phép thay thế.
- Điều kiện chuyển quyền.
- Thời gian phản hồi dự kiến.
- Cách ghi lại người thực sự quyết định.

Không dùng tài khoản dùng chung cho nhiều approver vì audit trail sẽ không xác định được cá nhân đã quyết định.

### 13.3. Emergency/break-glass approval

Có thể cần phát hành khẩn cấp để khắc phục incident. Quy trình khẩn cấp phải hẹp và có kiểm soát:

- Gắn với incident ID và mục tiêu phục hồi rõ ràng.
- Chỉ cho phép phạm vi thay đổi cần thiết.
- Dùng người có quyền break-glass được chỉ định.
- Có thể yêu cầu hai người với thay đổi phá hủy hoặc rủi ro cao.
- Approval có thời hạn ngắn và tự hết hiệu lực.
- Ghi lý do, evidence tối thiểu, người quyết định và hành động.
- Thực hiện post-incident review sau khi hệ thống ổn định.
- Bổ sung evidence còn thiếu và ghi nhận ngoại lệ policy.

Break-glass không phải đường tắt để bỏ qua review thường xuyên. Không tự động nới quyền hoặc giữ quyền khẩn cấp sau incident.

## 14. Audit trail và khả năng truy vết

### 14.1. Approval record cần lưu gì?

| Trường | Nội dung |
|---|---|
| Approval ID | ID duy nhất của quyết định |
| Release ID | Release được xét |
| Artifact digest | Image/artifact bất biến |
| Scope | Environment, cluster, region, stage |
| Approver identity | Người thực hiện quyết định |
| Approver role | Vai trò và quyền tại thời điểm duyệt |
| Decision | Approve/reject/request changes/revoke |
| Reason | Lý do hoặc điều kiện kèm theo |
| Evidence refs | ID/link tới evidence đã xem |
| Timestamp | Thời điểm tạo và quyết định |
| Deadline/expiry | Response deadline và validity |
| Policy version | Quy tắc được áp dụng |
| Change/incident ID | Liên kết change hoặc incident |
| Correlation ID | Nối với pipeline/deployment event |

### 14.2. Lưu lịch sử theo kiểu append-only

Mỗi thay đổi trạng thái nên tạo một event mới:

- Request created.
- Approver assigned.
- Evidence attached/updated.
- Approval granted/rejected.
- Approval expired/revoked.
- Release superseded.
- Deployment started/completed/rolled back.

Không sửa đè quyết định cũ để xóa dấu vết. Nếu có sai sót, ghi event sửa đổi hoặc thu hồi với lý do.

### 14.3. Phân quyền và retention

- Chỉ approver được chỉ định mới có thể quyết định.
- Developer có thể xem status nhưng không tự sửa audit event.
- Evidence có quyền truy cập theo nguyên tắc tối thiểu.
- Lưu retention theo chính sách kiểm toán và dữ liệu.
- Bảo vệ log khỏi sửa/xóa trái phép.
- Đồng bộ thời gian hệ thống để timestamp có thể đối chiếu.
- Không lưu secret hoặc payload nhạy cảm không cần thiết.

## 15. Ví dụ thực hành: phê duyệt Canary cho Checkout API

### 15.1. Bối cảnh

Checkout API v2 thay đổi query tồn kho và thêm một bước kiểm tra shipping fee. Release dự kiến Canary 5%, sau đó 20%, 50% và 100%. Shared database được dùng bởi stable và candidate.

### 15.2. Chỉ định approver

- Service owner: xác nhận API contract và business flow.
- SRE lead: xác nhận capacity, alert, drain và rollback.
- Database owner: tham gia vì query/schema có thay đổi.
- Security: tham gia nếu có thay đổi quyền truy cập hoặc dữ liệu nhạy cảm.

Không nhất thiết tất cả vai trò đều phải duyệt nếu policy xác định thay đổi không chạm phạm vi của họ. Trong ví dụ này, database owner là approver bắt buộc cho migration.

### 15.3. Deadline và evidence

- Response deadline: trước deployment window 2 giờ.
- Deployment window: 20:00–22:00 giờ Việt Nam.
- Approval validity: 4 giờ sau khi tất cả approver hoàn tất.
- Canary evidence freshness: metrics phải thuộc đúng digest và cửa sổ quan sát hiện tại.
- Nếu deployment window bị bỏ lỡ, approval hết hiệu lực hoặc cần xác nhận lại theo policy.

Bộ evidence:

- Test/contract report.
- Image digest và manifest diff.
- Migration compatibility matrix.
- Database query/load test.
- SLO baseline và dashboard.
- Rollback plan và rehearsal.
- Guardrail cho checkout success, payment failure, inventory mismatch và latency.

### 15.4. Gate theo từng bước

| Stage | Điều kiện tự động | Quyết định |
|---|---|---|
| Start 5% | Smoke test, readiness, hard guardrail | Approval production đã cấp |
| Promote 20% | Đủ sample, error/latency và business metrics đạt | Auto gate hoặc SRE/service owner theo policy |
| Promote 50% | Capacity, DB saturation, mismatch và checkout success đạt | Approval stage nếu risk policy yêu cầu |
| Promote 100% | Không có regression, evidence còn fresh | Promotion approval cuối |
| Contract schema cũ | Không còn old reader/writer, rollback window đóng, reconciliation đạt | DB owner và service owner phê duyệt riêng |

### 15.5. Trường hợp quá hạn

Nếu chưa đủ approval trước 20:00:

- Pipeline không mở Canary.
- Request chuyển Expired khi hết response deadline.
- Release manager chọn deployment window mới.
- Evidence có TTL hết hạn được chạy lại.
- Người duyệt đánh giá lại đúng release digest và config revision.

Không tự promote vì lịch đã đến hoặc vì không có ai phản hồi.

### 15.6. Trường hợp candidate thay đổi sau khi duyệt

Nếu image digest thay đổi từ A sang B:

- Approval của A không tự áp dụng cho B.
- Test/security/provenance cần được gắn với B.
- Approver đánh giá lại những phần bị ảnh hưởng.
- Pipeline tạo approval request mới hoặc revision mới có liên kết với request trước.

## 16. Những sai lầm thường gặp

1. **Không chỉ định approver theo role.** Yêu cầu gửi cho người không có thẩm quyền; dùng approval matrix.
2. **Một người duyệt tất cả loại rủi ro.** Bỏ qua chuyên môn database/security/operations; thêm approver theo phạm vi.
3. **Người tạo release tự duyệt ngoại lệ của mình.** Thiếu independent review; áp dụng separation of duties khi cần.
4. **Approval không gắn image digest.** Có thể deploy artifact khác với artifact đã xem; pin digest và release ID.
5. **Một approval dùng cho mọi stage.** Approval Canary 5% bị dùng để mở 100%; giới hạn stage và traffic scope.
6. **Không có response deadline.** Pipeline treo vô thời hạn; đặt deadline và escalation.
7. **Timeout tự động thành approve.** Không có bằng chứng chấp thuận; production gate phải block khi thiếu approval.
8. **Approval không hết hạn.** Điều kiện môi trường thay đổi nhưng quyết định cũ còn dùng; đặt approval validity.
9. **Evidence không có timestamp/provenance.** Không biết report thuộc release nào; lưu nguồn, digest, thời gian và scope.
10. **Dùng dashboard tổng thay cho evidence theo version.** Stable và candidate bị trộn; filter theo release/cohort.
11. **Chỉ có ảnh chụp màn hình.** Khó tái kiểm tra; lưu report/query/machine-readable result khi có thể.
12. **Không revoke approval khi config đổi.** Release đã duyệt không còn đúng nội dung; invalidation theo scope.
13. **Không phân biệt missing với fail/pass.** Thiếu dữ liệu bị xem như đạt; dùng trạng thái inconclusive/missing.
14. **Không quy định quorum.** Không rõ cần một hay tất cả approver; định nghĩa role và quorum.
15. **Break-glass không có hậu kiểm.** Ngoại lệ trở thành quy trình thường; gắn incident, TTL và post-review.
16. **Audit log có thể bị sửa đè.** Mất khả năng truy vết; lưu event append-only và phân quyền.
17. **Phê duyệt deploy được dùng cho destructive migration.** Drop schema cần điều kiện và evidence riêng; tạo gate contract riêng.
18. **Không đánh giá lại evidence khi deployment window thay đổi.** Capacity hoặc trạng thái hệ thống đã khác; kiểm tra freshness trước deploy.

## 17. Checklist thiết lập approval gate

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Risk policy | Đã có tiêu chí phân loại rủi ro? | Risk matrix |
| Approver roles | Vai trò bắt buộc theo loại thay đổi? | Approval matrix |
| Authority | Người duyệt có quyền đúng service/environment? | Role/permission record |
| Separation | Có yêu cầu independent approval? | Policy |
| Quorum | Cần tất cả role hay số người tối thiểu? | Quorum rule |
| Scope | Approval gắn digest, config, env và stage? | Release manifest |
| Evidence | Test, security, compatibility, health và rollback đủ? | Evidence set |
| Provenance | Evidence có nguồn, timestamp và release ID? | Attestation/report |
| Freshness | Có TTL theo từng loại evidence? | Evidence policy |
| Response deadline | Có hạn phản hồi và timezone? | Approval request |
| Deployment window | Có lịch được phép triển khai? | Change calendar |
| Approval validity | Có thời điểm hết hiệu lực? | Approval record |
| Timeout | Quá hạn thì block/escalate? | Workflow rule |
| Invalidation | Thay artifact/config có yêu cầu duyệt lại? | Policy test |
| Emergency | Có break-glass hẹp, TTL và hậu kiểm? | Incident runbook |
| Audit | Quyết định có append-only và truy vết? | Audit event |
| Promotion | Mỗi traffic stage có gate phù hợp? | Rollout policy |
| Contract | Destructive migration có approval riêng? | Migration gate |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Một quality gate tự động và một approval gate thủ công khác nhau thế nào?

*Gợi ý trả lời:* Gate tự động kiểm tra điều kiện đo được như test, scan, health và metric. Approval thủ công là quyết định của người có thẩm quyền dựa trên evidence, scope và rủi ro. Approval không biến một hard gate thất bại thành pass.

**Câu 2.** Vì sao approval phải gắn với image digest và config revision?

*Gợi ý trả lời:* Để bảo đảm artifact và cấu hình thực tế triển khai đúng với thứ người phê duyệt đã xem. Thay digest/config có thể làm approval cũ mất hiệu lực.

**Câu 3.** Response deadline khác approval validity thế nào?

*Gợi ý trả lời:* Response deadline là hạn người duyệt phản hồi. Approval validity là khoảng thời gian quyết định đã duyệt còn được dùng. Cả hai đều khác deployment window.

**Câu 4.** Nếu approver không phản hồi trước deadline, pipeline nên làm gì?

*Gợi ý trả lời:* Block/expire request, gửi escalation và yêu cầu lịch hoặc approval mới. Không mặc định im lặng là đồng ý.

**Câu 5.** Khi nào cần database owner phê duyệt?

*Gợi ý trả lời:* Khi thay đổi schema, backfill, constraint, index, data migration hoặc thao tác có thể ảnh hưởng integrity/khả năng phục hồi.

**Câu 6.** Approval Canary 5% có cho phép tự động lên 100% không?

*Gợi ý trả lời:* Không mặc định. Approval phải giới hạn stage/traffic scope; từng promotion cần gate và evidence phù hợp, có thể yêu cầu approval mới.

**Câu 7.** Evidence có thể bị xem là stale trong trường hợp nào?

*Gợi ý trả lời:* Artifact/config thay đổi, report quá TTL, Canary metrics thuộc candidate khác, hoặc môi trường/dependency thay đổi khiến bằng chứng không còn đại diện.

**Câu 8.** Break-glass cần những kiểm soát nào?

*Gợi ý trả lời:* Gắn incident ID, scope hẹp, approver có quyền riêng, thời hạn ngắn, audit đầy đủ và post-incident review.

## Kết luận

Một approval gate đáng tin phải kết nối đúng **người có thẩm quyền, phạm vi release, thời hạn và bằng chứng**. Hãy phân loại rủi ro trước, xây dựng approval matrix theo chuyên môn, xác định quorum và tách người tạo khỏi người duyệt khi cần. Mỗi quyết định cần gắn với image digest, config revision, environment, rollout stage và evidence có nguồn gốc rõ ràng.

Đặt response deadline, deployment window, evidence freshness và approval validity thành các mốc riêng. Khi quá hạn hoặc thiếu bằng chứng, giữ gate ở trạng thái blocked/expired và escalation theo policy. Khi artifact hoặc phạm vi thay đổi, đánh giá lại approval. Với Canary, Blue-Green và migration phá hủy, tạo gate theo từng promotion/destructive stage. Lưu quyết định theo lịch sử append-only và kiểm soát break-glass bằng incident, TTL và hậu kiểm để release có thể được truy vết và đánh giá lại.

