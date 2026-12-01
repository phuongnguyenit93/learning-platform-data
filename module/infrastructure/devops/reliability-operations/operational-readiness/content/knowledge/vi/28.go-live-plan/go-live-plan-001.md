# Lập trình tự chuyển đổi cùng mốc thời gian và người thực hiện

Đưa một dịch vụ vào production là một chuỗi hoạt động có phụ thuộc: chuẩn bị hạ tầng, xác nhận cấu hình, chuyển dữ liệu hoặc traffic, kiểm tra hành trình nghiệp vụ, theo dõi chỉ số và bàn giao cho đội vận hành. Nếu chỉ có một mốc “go-live” mà không có thứ tự thao tác, người thực hiện, điều kiện bắt đầu và tiêu chí hoàn tất, các nhóm có thể làm đúng phần việc của mình nhưng sai thứ tự hoặc chờ nhau mà không biết ai có quyền quyết định.

Kế hoạch chuyển đổi (cutover plan) biến quyết định phát hành thành một lịch trình thực thi có thể điều phối. Kế hoạch phải chỉ rõ phạm vi, chiến lược chuyển đổi, các mốc thời gian, người chịu trách nhiệm, phụ thuộc, bằng chứng cần thu, điều kiện go/no-go, phương án dừng hoặc quay lui và cách duy trì hỗ trợ sau khi traffic đã chuyển. Mốc thời gian phải gắn với hành động và kết quả kiểm chứng; một dòng lịch ghi “database migration – 10:00” chưa đủ nếu không nói ai chạy, điều kiện bắt đầu là gì và ai xác nhận dữ liệu sau migration.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kế hoạch go-live nối các nội dung readiness như ownership, SLI/SLO, capacity, monitoring, runbook, backup/restore, security, vendor support và incident response thành một quyết định vận hành cụ thể. Kế hoạch cần đủ rõ để một người điều phối có thể theo dõi tiến độ, phát hiện sai lệch, dừng đúng lúc và bàn giao dịch vụ cho đội chịu trách nhiệm production.

## 1. Mục tiêu và nguyên tắc của cutover plan

Một cutover plan tốt cần đạt các mục tiêu:

- Chuyển từ trạng thái hiện tại sang trạng thái đích theo trình tự có kiểm soát.
- Giảm thời gian gián đoạn và giới hạn blast radius.
- Bảo vệ tính toàn vẹn dữ liệu và tránh side effect trùng lặp.
- Xác định rõ ai thực hiện, ai phê duyệt, ai xác minh và ai truyền thông.
- Có tiêu chí khách quan để tiếp tục, tạm dừng, rollback hoặc chuyển sang contingency.
- Bảo đảm monitoring và on-call sẵn sàng trước khi traffic hoặc workload chuyển sang hệ thống mới.
- Duy trì liên lạc giữa kỹ thuật, support, business, vendor và người dùng.
- Thu thập bằng chứng đủ để chứng minh từng gate đã đạt.
- Bàn giao ownership, tài liệu, action còn mở và lịch hypercare sau go-live.

Các nguyên tắc cần giữ:

**Một timeline chung:** mọi nhóm dùng cùng mốc thời gian, timezone và nguồn cập nhật. Không để mỗi nhóm giữ một bảng lịch khác nhau.

**Một người điều phối cutover:** Cutover Lead theo dõi toàn bộ trình tự, phụ thuộc, thời gian và quyết định. Người điều phối không nhất thiết là người thực hiện thao tác kỹ thuật.

**Một owner cho mỗi task:** mỗi bước có một người/vai trò accountable, người thực hiện và người xác minh khi cần. Không giao một dòng công việc cho “team” mà không có đầu mối.

**Gate trước hành động rủi ro:** bước có side effect lớn chỉ bắt đầu khi precondition và approval đã đạt.

**Bằng chứng trước khi chuyển trạng thái:** không đánh dấu task hoàn tất chỉ vì command đã chạy; cần kết quả mong đợi và xác nhận.

**Có điểm dừng và đường lui:** rollback, abort hoặc contingency phải được thiết kế trước khi cutover bắt đầu, với trigger và authority rõ.

**Ownership sau chuyển đổi:** đội vận hành nhận service, dashboard, alert, runbook, vendor contacts và open actions trước khi dự án kết thúc.

## 2. Phân biệt deployment, release, migration và cutover

Các hoạt động này có liên quan nhưng không đồng nghĩa.

- **Deployment:** đưa artifact hoặc cấu hình vào môi trường đích.
- **Release:** làm cho capability hoặc version trở nên khả dụng cho người dùng, có thể qua feature flag hoặc routing.
- **Migration:** chuyển dữ liệu, workload, account, endpoint hoặc ownership từ hệ thống cũ sang hệ thống mới.
- **Cutover:** thời điểm và chuỗi thao tác chuyển hoạt động chính sang trạng thái đích.
- **Go-live:** dịch vụ bắt đầu phục vụ production theo phạm vi đã phê duyệt.
- **Hypercare:** giai đoạn hỗ trợ tăng cường ngay sau go-live.
- **Handover:** chuyển trách nhiệm vận hành thường xuyên cho service/on-call owner.

Có thể deployment hoàn tất trước cutover nhiều ngày. Có thể release được bật theo từng tenant sau khi infrastructure đã sẵn sàng. Có thể migration dữ liệu chạy trước, sau đó traffic mới chuyển. Kế hoạch phải chỉ ra mối quan hệ giữa các hoạt động này.

## 3. Chọn chiến lược chuyển đổi

Chiến lược quyết định cách phân bổ rủi ro, thời gian, độ phức tạp và khả năng quay lui.

| Chiến lược | Cách thực hiện | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|---|
| Big bang | Chuyển toàn bộ traffic/workload tại một thời điểm | Phạm vi nhỏ, downtime được chấp nhận, quy trình đơn giản | Blast radius lớn, rollback khó |
| Phased rollout | Chuyển theo nhóm chức năng, tenant, region hoặc tỷ lệ traffic | Có thể chia nhỏ và quan sát từng phần | Trạng thái hỗn hợp, cần tương thích phiên bản |
| Canary | Chuyển một phần nhỏ traffic trước rồi tăng dần | Có telemetry tốt và khả năng route linh hoạt | Mẫu traffic ban đầu có thể không đại diện |
| Blue-green | Duy trì hai môi trường, chuyển traffic giữa chúng | Có đủ capacity và môi trường tương đương | Chi phí gấp đôi, dữ liệu hai phía phải đồng bộ |
| Rolling migration | Thay từng instance/node/worker theo thứ tự | Hệ thống nhiều replica, hỗ trợ tương thích | Version mix, capacity và schema compatibility |
| Shadow traffic | Gửi bản sao request để quan sát mà không tạo side effect nghiệp vụ | Cần so sánh hành vi trước khi chuyển thật | Rò rỉ dữ liệu, tải tăng, side effect nếu không cách ly |
| Parallel run | Hai hệ thống xử lý song song có kiểm soát, đối chiếu kết quả | Cần xác minh tính đúng đắn hoặc chuyển đổi nghiệp vụ | Duplicate processing và reconciliation phức tạp |

### Tiêu chí chọn chiến lược

- Downtime tối đa được chấp nhận.
- RTO/RPO và yêu cầu data consistency.
- Khả năng tương thích schema/API giữa version cũ và mới.
- Khả năng route traffic theo tenant, region hoặc tỷ lệ.
- Capacity dự phòng để chạy song song.
- Cơ chế đồng bộ dữ liệu và chống xử lý trùng.
- Khả năng rollback trong thời gian cho phép.
- Observability và khả năng phân biệt lỗi theo cohort/version.
- Hợp đồng, vendor window, maintenance window và business calendar.
- Khả năng support người dùng trong trạng thái chuyển tiếp.

Không chọn canary chỉ vì đó là phương pháp phổ biến nếu không thể tách cohort hoặc không có metric đủ nhạy để phát hiện lỗi. Không chọn blue-green nếu database migration không tương thích với hai phiên bản cùng chạy.

## 4. Xác định phạm vi và trạng thái đích

Trước khi lập timeline, xác định chính xác điều gì sẽ thay đổi.

### Phạm vi kỹ thuật

- Service, component, API, worker và scheduled job.
- Environment, region, zone, cluster và account.
- Database, schema, storage, queue và cache.
- DNS, certificate, firewall, ingress, load balancer và routing.
- Identity, service account, secret và permission.
- Monitoring, alert, dashboard và incident integration.
- Vendor/API/SDK và external dependency.
- Deployment artifact, configuration và feature flag.

### Phạm vi nghiệp vụ

- Người dùng, tenant, nhóm khách hàng hoặc business unit.
- Chức năng được bật và chức năng còn giữ ở trạng thái disabled.
- Giao dịch, dữ liệu hoặc quy trình chuyển đổi.
- Kênh hỗ trợ và thông báo người dùng.
- Thời gian downtime hoặc degraded mode.
- Những hành động người dùng cần tránh trong cutover.

### Trạng thái đích

Mô tả trạng thái cần đạt sau từng phase, ví dụ:

- Traffic của cohort đầu tiên được route đến version mới.
- Database schema và application version tương thích.
- Background worker xử lý đúng queue và không tạo duplicate side effect.
- SLI/SLO và alert được thu thập theo service mới.
- Support và on-call nhận đúng incident.
- Dữ liệu sau migration khớp reconciliation criteria.
- Service owner chấp nhận ownership và open risk.

Một trạng thái đích có thể có nhiều điều kiện. Hãy biến mỗi điều kiện thành một task hoặc verification item trong kế hoạch.

## 5. Xác định mốc thời gian và timezone

Timeline cần có một mốc chuẩn, thường là thời gian địa phương của đội điều phối hoặc UTC. Với nhóm nhiều khu vực, lưu timestamp theo timezone có offset và hiển thị timezone rõ ràng trong lịch họp.

### Các trường của một mốc

| Trường | Mô tả |
|---|---|
| Task ID | Mã duy nhất |
| Start time | Thời điểm dự kiến bắt đầu |
| Duration | Thời lượng ước tính |
| Deadline/end time | Thời điểm dự kiến hoàn tất |
| Timezone | Múi giờ áp dụng |
| Owner | Người chịu trách nhiệm |
| Executor | Người thực hiện |
| Verifier/approver | Người xác nhận hoặc phê duyệt |
| Predecessor | Task phải hoàn thành trước |
| Preconditions | Điều kiện cần đạt |
| Expected result | Kết quả mong đợi |
| Evidence | Link log, test, report hoặc approval |
| Status | Planned, ready, in progress, blocked, done, failed |
| Decision gate | Gate liên quan |
| Contingency | Hành động nếu task thất bại hoặc trễ |

### Thời gian dự kiến và thời gian thực tế

Ghi cả planned start/end và actual start/end. Sai lệch thời gian có thể làm các bước sau mất cửa sổ, đặc biệt khi có vendor, DNS propagation, data copy hoặc approval. Khi task trễ, Cutover Lead đánh giá lại critical path và quyết định giữ lịch, giảm scope, chuyển cửa sổ hoặc abort.

Không tự động dồn mọi task còn lại vào cùng một mốc mới. Cần xem dependency, thời gian kiểm chứng và khoảng an toàn.

### Buffer

Đưa buffer vào các bước có độ bất định cao:

- Data migration và reconciliation.
- Vendor support window.
- DNS/certificate propagation.
- Cache warm-up.
- Replica scale-up.
- Approval và access provisioning.
- Business validation.
- Rollback/restore.

Buffer không phải thời gian nhàn rỗi; nó bảo vệ các bước sau khỏi một sai lệch nhỏ. Không dùng hết buffer để tăng scope nếu chưa đánh giá rủi ro.

## 6. Xác định critical path và dependency

Critical path là chuỗi task quyết định thời điểm sớm nhất có thể hoàn tất cutover. Một task có thể không dài nhưng nằm trên critical path vì các bước sau phải chờ nó.

Ví dụ chuỗi:

1. Procurement xác nhận support entitlement.
2. Vendor mở quyền account production.
3. Security phê duyệt network path.
4. Platform triển khai endpoint mới.
5. Data team hoàn tất migration.
6. Application team chạy smoke test.
7. Business owner xác nhận transaction.
8. Cutover Lead cho phép tăng traffic.
9. Operations nhận handover.

### Phân loại dependency

- **Technical:** service, database, network, identity, certificate, storage.
- **Data:** export, copy, schema, consistency, reconciliation.
- **Security/access:** approval, role, secret, firewall, key.
- **Vendor:** entitlement, maintenance window, support engineer, quota.
- **People:** SME, approver, on-call, business validator.
- **Process:** change approval, CAB, release freeze, communication.
- **External calendar:** giờ giao dịch, ngày nghỉ, settlement hoặc partner window.

### Quản lý dependency

Mỗi dependency cần owner, ngày cần, trạng thái và fallback nếu trễ. Nếu dependency không đạt đúng thời điểm, Cutover Lead phải biết task nào bị ảnh hưởng và có thể tiếp tục phần nào an toàn.

Không đánh dấu task ready chỉ vì dependency owner nói “sẽ xong”. Cần có evidence hoặc xác nhận theo mức rủi ro.

## 7. Vai trò và trách nhiệm trong cutover

Một mô hình điển hình:

| Vai trò | Trách nhiệm |
|---|---|
| Executive/business sponsor | Quyết định ưu tiên, chấp nhận rủi ro thuộc thẩm quyền và hỗ trợ nguồn lực |
| Cutover Lead | Điều phối timeline, gate, status, dependency và quyết định tiếp tục/dừng theo authority |
| Release Manager | Quản lý artifact, version, release notes và deployment sequence |
| Service Owner | Chịu trách nhiệm readiness và kết quả vận hành của service |
| Technical Lead | Điều phối thao tác kỹ thuật và xác nhận kỹ thuật |
| Database/Data Lead | Migration, backup, consistency và reconciliation |
| Platform/Network Lead | Hạ tầng, routing, DNS, capacity và connectivity |
| Security/IAM Lead | Quyền, secret, certificate và security validation |
| QA/Test Lead | Smoke, regression, synthetic và business validation |
| Business Owner/SME | Xác nhận workflow và dữ liệu nghiệp vụ |
| SRE/Operations | Monitoring, SLI/SLO, alert, incident response và handover |
| Support/Communications Lead | Thông báo, support readiness và customer updates |
| Vendor Coordinator | Liên hệ provider, case ID và escalation |
| Scribe | Ghi timeline, decision, evidence và action |

### RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Hoạt động | Cutover Lead | Service Owner | Technical Lead | Data Lead | Ops/SRE | Business | Security |
|---|---|---|---|---|---|---|---|
| Phê duyệt kế hoạch | R | A | C | C | C | C | C |
| Xác nhận readiness | C | A | R | C | R | C | C |
| Backup/data migration | C | A | C | R | C | I | I |
| Deploy và routing | C | A | R | C | C | I | C |
| Security/access gate | I | C | C | I | C | I | A/R |
| Business validation | C | A | C | C | I | R | I |
| Go/no-go recommendation | R | A | C | C | C | C | C |
| Incident/rollback execution | C | A | R | R | R | I | C |
| Handover | R | A | C | C | R | I | C |

Điều chỉnh RACI theo tổ chức. Mỗi hoạt động chỉ nên có một accountable owner rõ. Cutover Lead có quyền điều phối và thực thi quyết định theo mandate đã phê duyệt; không mặc nhiên có quyền chấp nhận risk thuộc executive/security authority.

### Backup role

Với task critical, ghi người thay thế nếu primary vắng mặt. Xác minh họ có quyền, thông tin và khả năng tham gia trong đúng cửa sổ cutover.

## 8. Thiết kế milestone và decision gate

Milestone đánh dấu một kết quả quan trọng; gate là điểm ra quyết định dựa trên tiêu chí. Một mốc hoàn tất công việc không nhất thiết là gate.

Các gate tham khảo:

| Gate | Thời điểm | Điều kiện chính | Quyết định |
|---|---|---|---|
| G0 – Plan approved | Trước cửa sổ cutover | Scope, strategy, timeline, owner, rollback và communications được duyệt | Cho phép chuẩn bị |
| G1 – Readiness confirmed | Trước thay đổi production | Critical readiness evidence, access, monitoring, support và vendor sẵn sàng | Cho phép bắt đầu |
| G2 – Pre-cutover checks | Trước thao tác có side effect | Backup, baseline, dependency, capacity và freeze condition đạt | Cho phép thực hiện |
| G3 – Migration/deployment complete | Sau triển khai hoặc data migration | Task hoàn tất, technical verification đạt | Cho phép smoke/business test |
| G4 – Traffic switch approval | Trước route traffic | Data consistency, health, SLI và business validation đạt | Cho phép chuyển/tăng traffic |
| G5 – Stabilization | Sau chuyển traffic | SLI/SLO ổn định trong observation window, không có trigger dừng | Tiếp tục rollout hoặc giữ scope |
| G6 – Handover accepted | Kết thúc hypercare theo tiêu chí | Runbook, dashboard, ownership, open risk và support được nhận | Đóng cutover project |

### Gate phải có người quyết định

Mỗi gate cần:
- Người cung cấp evidence.
- Người review.
- Người có quyền quyết định.
- Tiêu chí pass/fail.
- Điều kiện defer/hold.
- Thời điểm quyết định.
- Decision log và liên kết evidence.

Không để quyết định go/no-go chỉ là phản ứng “mọi người có đồng ý không?” trong bridge. Cutover Lead tổng hợp facts và recommendation; authority phù hợp quyết định.

## 9. Xác định go/no-go criteria

Tiêu chí phải cụ thể và đo được, gắn với service tier, SLO, RTO/RPO và risk tolerance.

### Điều kiện go có thể gồm

- Không có gap Critical chưa xử lý hoặc chấp nhận hợp lệ.
- Backup/restore và rollback capability đáp ứng yêu cầu.
- Deployment artifact và configuration đúng version/checksum.
- Schema/API tương thích với trạng thái chuyển tiếp.
- Monitoring, alert và on-call routing hoạt động.
- SLI/SLO baseline và dashboard có thể quan sát.
- Capacity đủ cho traffic dự kiến và surge.
- Security/IAM, certificate, secret và network path đạt.
- Vendor support entitlement và escalation contact sẵn sàng.
- Business smoke test và data reconciliation đạt.
- Support, communications và incident command có coverage.
- Runbook và handover owner đã xác nhận.

### No-go hoặc hold khi

- Backup không hợp lệ hoặc restore path chưa có bằng chứng cần thiết.
- Data migration/reconciliation không đạt.
- Critical dependency hoặc security control không sẵn sàng.
- Alert/on-call không hoạt động cho incident nghiêm trọng.
- Capacity không đủ cho rollout plan.
- Rollback không khả thi trong cửa sổ cho phép.
- Có incident production khác làm thay đổi risk.
- Người quyết định hoặc người thực hiện critical task không sẵn sàng.
- Evidence thiếu hoặc không thể xác minh.

### Không biến go/no-go thành checklist hình thức

Mỗi điều kiện phải có evidence và owner. Một ô checkbox được đánh dấu không chứng minh control hoạt động nếu chưa có kết quả kiểm tra.

## 10. Lập timeline từ chuẩn bị đến bàn giao

Một timeline thường có các phase:

1. Planning và approval.
2. Pre-cutover readiness.
3. Change freeze hoặc hạn chế thay đổi.
4. Backup và pre-migration checks.
5. Deployment/migration.
6. Technical verification.
7. Business validation.
8. Traffic/data cutover.
9. Monitoring/stabilization.
10. Hypercare.
11. Handover và closure.

### Ví dụ timeline tương đối

| Mốc | Thời điểm | Hoạt động | Owner | Điều kiện hoàn tất |
|---|---|---|---|---|
| T-14 ngày | Trước go-live 14 ngày | Chốt scope, strategy, vendor window, owners | Cutover Lead | Plan và RACI được duyệt |
| T-7 ngày | Trước 7 ngày | Rehearsal, backup/restore evidence, access review | Service/Technical/Data Lead | Finding critical đóng hoặc có quyết định |
| T-2 ngày | Trước 2 ngày | Change freeze, xác nhận contact, capacity và support | Release/Ops | Checklist pre-cutover đạt |
| T-60 phút | Trước chuyển đổi | Bridge mở, baseline và go/no-go readiness | Cutover Lead | Tất cả role critical hiện diện |
| T0 | Bắt đầu | Backup/checkpoint cuối và thực hiện cutover | Data/Technical Lead | Precondition đạt |
| T+30 phút | Sau thao tác | Smoke test, synthetic và business validation | QA/Business | Tiêu chí chức năng đạt |
| T+60 phút | Sau validation | Chuyển/tăng traffic theo phase | Cutover Lead/Platform | SLI và error threshold đạt |
| T+2 giờ | Observation | Theo dõi health, backlog, error và support case | Ops/SRE | Không có stop trigger |
| T+1 ngày | Sau go-live | Review stability và open actions | Service Owner | Handover/hypercare tiếp tục theo plan |
| T+N ngày | Theo kế hoạch | Kết thúc hypercare và review | Service Owner/Ops | Ownership và action được chấp nhận |

Đây là ví dụ tương đối, không phải lịch áp dụng cho mọi service. Điều chỉnh theo độ dài migration, business window, dữ liệu, vendor và thời gian quan sát cần thiết.

## 11. Quản lý critical path và cửa sổ cutover

Cửa sổ cutover phải bao gồm thao tác, xác minh và thời gian dự phòng. Không chỉ đặt lịch cho thời điểm deploy.

Xác định:
- Maintenance window và downtime được phép.
- Thời gian backup/checkpoint.
- Thời gian migration và reconciliation.
- Thời gian deploy/route.
- Thời gian smoke/business test.
- Thời gian observation.
- Thời gian rollback hoặc restore.
- Giới hạn phải kết thúc trước giờ business critical.
- Thời gian vendor support có thể tham gia.
- Thời gian chuyển giao sang ca trực tiếp theo.

### Freeze window

Freeze có thể giảm thay đổi cạnh tranh trong cutover. Cần ghi rõ:
- Bắt đầu/kết thúc.
- Hệ thống và nhóm áp dụng.
- Loại emergency change được phép.
- Người phê duyệt exception.
- Cách truyền thông.
- Cách xử lý release khác có dependency.

Không áp dụng freeze rộng hơn cần thiết nếu làm ảnh hưởng các hoạt động khẩn cấp. Nhưng mọi thay đổi ngoài kế hoạch cần được đánh giá ảnh hưởng tới cutover.

## 12. Chuẩn bị dữ liệu, backup và migration

Dữ liệu thường là phần khó rollback nhất. Kế hoạch phải nêu nguồn, đích, thứ tự, consistency model và cách đối soát.

### Trước migration

- Xác định dataset, table, object, topic và retention.
- Chốt schema/version và compatibility.
- Xác nhận quyền truy cập và encryption.
- Đo data volume, transfer rate và thời gian ước tính.
- Kiểm tra backup, restore và checksum.
- Xác định write freeze, dual-write hoặc change capture nếu cần.
- Định nghĩa duplicate, ordering và conflict handling.
- Xác định RPO và mốc dữ liệu cuối.
- Chuẩn bị reconciliation query/report.
- Xác định người có quyền xác nhận dữ liệu.

### Trong migration

- Ghi start/end và source/target.
- Theo dõi throughput, lag, error và retry.
- Lưu checkpoint để resume an toàn.
- Tránh chạy hai job migration cùng lúc.
- Xác minh số lượng và checksum theo batch.
- Ghi lại record lỗi và cách xử lý.
- Giữ nguồn dữ liệu theo policy cho đến khi cutover được chấp nhận.

### Sau migration

- So sánh row/object/event count.
- Đối chiếu tổng tiền, trạng thái giao dịch hoặc business invariant nếu có.
- Kiểm tra foreign key/reference và orphan record.
- Xác minh timestamp, timezone và ordering.
- Kiểm tra dữ liệu mới phát sinh trong khoảng chuyển đổi.
- Ghi reconciliation exception và owner.
- Chỉ mở write path/traffic theo gate đã định.

Không chỉ so sánh tổng số bản ghi. Cần kiểm tra tập dữ liệu quan trọng và invariant nghiệp vụ để phát hiện sai lệch có cùng số lượng nhưng khác nội dung.

## 13. Lập trình tự deployment, configuration và routing

Các bước triển khai nên có thứ tự rõ và dependency. Ví dụ:

1. Xác nhận artifact, image digest và release version.
2. Kiểm tra config/secret/certificate reference.
3. Cấp quyền và network route cần thiết.
4. Triển khai infrastructure hoặc resource mới.
5. Triển khai schema backward-compatible.
6. Deploy application ở trạng thái chưa nhận traffic.
7. Kiểm tra startup/readiness và dependency.
8. Deploy worker/scheduler theo thứ tự phù hợp.
9. Chạy smoke và synthetic test.
10. Chuyển traffic theo canary/phase.
11. Theo dõi SLI/SLO và business metrics.
12. Bật feature flag theo phạm vi được duyệt.
13. Tắt endpoint/consumer cũ sau khi xác nhận không còn usage.

### Expand-contract cho schema

Nếu phiên bản cũ và mới cùng chạy:
- Expand schema để hỗ trợ cả hai version.
- Deploy code tương thích.
- Chuyển traffic/consumer.
- Đối chiếu và xác nhận không còn client cũ.
- Contract schema sau thời gian an toàn.

Không xóa cột hoặc thay đổi format dữ liệu ngay khi một số instance cũ vẫn đang hoạt động. Schema contract thường cần một release riêng sau khi migration ổn định.

### Configuration drift

Kế hoạch phải xác định config source of truth và cách xác minh giá trị ở runtime. Không chỉ kiểm tra file manifest; kiểm tra instance thực tế đã nạp đúng version và secret reference.

## 14. Chuyển traffic và workload theo phase

Với phased/canary rollout, mỗi phase cần tỷ lệ/phạm vi, thời gian quan sát và gate để tăng tiếp.

Ví dụ:

| Phase | Phạm vi | Observation | Điều kiện tăng |
|---|---|---|---|
| Canary | Internal/synthetic hoặc cohort nhỏ được chọn | Đủ mẫu request đại diện | Error, latency và business checks đạt |
| Phase 1 | Một nhóm tenant/region nhỏ | Theo SLO và impact | Không có regression và support load trong giới hạn |
| Phase 2 | Tỷ lệ traffic trung bình | Quan sát dependency/capacity | SLI ổn định, backlog và saturation bình thường |
| Phase 3 | Phần lớn traffic | Kiểm tra hành trình chính | Không có stop trigger |
| Full cutover | Toàn bộ scope được duyệt | Hypercare | Service owner chấp nhận trạng thái |

Tỷ lệ cụ thể phải dựa trên traffic, risk và khả năng route. Nếu một tenant có workload đặc biệt hoặc dữ liệu nhạy cảm, không mặc định cohort đầu tiên đại diện cho tất cả.

### Stop condition giữa các phase

- Error rate hoặc latency vượt threshold.
- SLO burn rate tăng bất thường.
- Business transaction fail hoặc data mismatch.
- Queue lag/oldest age vượt giới hạn.
- Dependency quota hoặc saturation gần ngưỡng.
- Security alert hoặc access anomaly.
- Support case tăng vượt năng lực.
- Monitoring mất tín hiệu hoặc không thể xác minh.

Khi stop condition xảy ra, dừng tăng traffic, giữ hoặc giảm scope và chuyển đến decision owner.

## 15. Chuẩn bị monitoring, SLI/SLO và guardrail

Monitoring phải sẵn sàng trước khi traffic chuyển. Không chờ người dùng báo lỗi mới bật dashboard.

### Baseline

Trước cutover, ghi:
- Request/transaction rate.
- Availability và error rate.
- Latency percentile.
- CPU, memory, disk và network saturation.
- Connection pool và dependency latency.
- Queue lag, backlog và processing rate.
- Business success/failure.
- Data consistency/reconciliation.
- Alert status và on-call delivery.

### Guardrail

Mỗi guardrail cần:
- Metric/SLI.
- Threshold hoặc burn-rate condition.
- Window và sample size.
- Owner nhận alert.
- Hành động khi vi phạm.
- Stop/rollback authority.
- Link runbook.
- Điều kiện tiếp tục sau khi phục hồi.

Không dùng một threshold tuyệt đối mà không xem baseline và traffic volume. Với canary traffic thấp, tỷ lệ error có thể biến động mạnh; cần kết hợp số lượng lỗi, tỷ lệ, synthetic và business validation.

### Observability readiness

Kiểm tra dashboard, alert, log/trace correlation, service label, version, region và deployment annotation. Nếu không thể phân biệt traffic cũ/mới, khả năng đánh giá canary bị hạn chế.

## 16. Chuẩn bị support, communication và vendor

Kế hoạch truyền thông cần chỉ rõ ai nhận thông tin, kênh, thời điểm và nội dung.

### Nhóm nhận

- Internal engineering và on-call.
- Service desk/L1/L2 support.
- Business owner và operation team.
- Customer success/account team.
- Người dùng hoặc khách hàng bị ảnh hưởng.
- Vendor/partner nếu có dependency.
- Management và incident leadership.

### Các mốc truyền thông

- Thông báo trước maintenance/cutover.
- Xác nhận bắt đầu cửa sổ.
- Thông báo downtime/degraded mode.
- Thông báo chuyển đổi thành công hoặc bị trì hoãn.
- Cập nhật incident nếu có stop/rollback.
- Thông báo service ổn định và kênh hỗ trợ.
- Handover và kết thúc hypercare.

### Nội dung thông báo

- Service/feature bị ảnh hưởng.
- Thời gian theo timezone rõ.
- Tác động và hành động người dùng cần thực hiện.
- Trạng thái hiện tại.
- Kênh hỗ trợ.
- Thời điểm cập nhật tiếp theo.
- Cách nhận biết chuyển đổi hoàn tất.

Không công bố chi tiết nội bộ, topology, secret hoặc giả thuyết chưa xác minh. Communications Lead dùng thông tin được Cutover Lead/Incident Commander phê duyệt.

### Vendor coordination

Nếu cần provider tham gia:
- Xác nhận entitlement và support channel.
- Ghi vendor case/reference ID.
- Đặt support window và escalation contact.
- Chia sẻ diagnostic đã redaction.
- Ghi thời gian phản hồi và người nội bộ theo dõi.
- Xác định workaround nếu vendor không sẵn sàng.

## 17. Runbook và checklist thực thi

Cutover plan mô tả trình tự tổng thể; runbook mô tả thao tác cụ thể. Mỗi task kỹ thuật quan trọng cần link đến runbook có version và owner.

Một task runbook cần:

- Mục tiêu và phạm vi.
- Preconditions và access.
- Người thực hiện và approver.
- Lệnh hoặc thao tác đã được kiểm tra.
- Expected output/state.
- Timeout và retry limit.
- Điều kiện dừng.
- Rollback/contingency.
- Post-check và evidence.
- Escalation path.

### Checklist theo phase

**Trước cutover**
- Plan và RACI được duyệt.
- Change window và freeze được xác nhận.
- Tất cả owner/backup có mặt.
- Backup/restore evidence còn hiệu lực.
- Artifact/config/secret đúng version.
- Access và vendor support sẵn sàng.
- Monitoring, alert, bridge và communication test đạt.
- Rollback/abort path được kiểm tra.
- Baseline và test data được chuẩn bị.

**Trong cutover**
- Cutover Lead mở bridge và xác nhận attendance.
- Scribe bắt đầu timeline.
- Gate được đọc và xác nhận.
- Task chạy đúng thứ tự và owner.
- Evidence được gắn vào task.
- Sai lệch được ghi và đánh giá impact.
- Không tự ý bỏ qua gate hoặc mở rộng scope.
- Stop trigger được theo dõi.

**Sau cutover**
- Smoke/synthetic/business test đạt.
- Data reconciliation đạt.
- SLI/guardrail ổn định.
- Traffic và worker cũ được xử lý theo kế hoạch.
- Support nhận thông tin và biết cách escalation.
- Runbook/dashboard/service catalog cập nhật.
- Handover và open action được chấp nhận.
- Hypercare owner và checkpoint được xác nhận.

## 18. Thiết kế rollback, abort và contingency

Ba khái niệm này cần phân biệt:

- **Abort:** dừng cutover trước khi hoàn tất, giữ trạng thái hiện tại hoặc dừng tại checkpoint an toàn.
- **Rollback:** quay về version/config/route/data state trước đó theo một quy trình đã chuẩn bị.
- **Contingency:** phương án thay thế khi rollback không khả thi hoặc không an toàn.

### Rollback plan cần nêu

- Trigger và người có quyền quyết định.
- Thời điểm cuối có thể rollback an toàn.
- Component/traffic/config/data cần quay lại.
- Thứ tự thao tác.
- Data compatibility và reverse migration nếu có.
- Điều kiện backup/checkpoint.
- Thời gian dự kiến và RTO.
- Người thực hiện và verifier.
- Monitoring và business validation sau rollback.
- Communication và support message.

### Rollback không phải lúc nào cũng đảo ngược dữ liệu

Nếu hệ thống mới đã nhận write, rollback application có thể không tương thích schema hoặc dữ liệu mới. Có thể cần forward fix, dual-read, restore, replay hoặc reconciliation. Phải xác định trước:
- Có thể giữ schema backward-compatible không?
- Có dual-write không?
- Có event đã phát ra ngoài không thể thu hồi không?
- Có giao dịch đã capture/settle không?
- Có dữ liệu nào chỉ hệ thống mới hiểu không?
- Có thể chuyển traffic về hệ thống cũ mà không mất write không?

Không tuyên bố “rollback 5 phút” nếu chưa thử với dữ liệu và trạng thái tương tự.

### Abort trigger

Ví dụ:
- Backup/checkpoint không hợp lệ.
- Data validation sai.
- Không có người phê duyệt tại gate.
- Dependency critical không sẵn sàng.
- Capacity hoặc SLI vượt stop threshold.
- Security/access issue chưa xử lý.
- Vendor support không có mặt khi điều khoản cutover yêu cầu.
- Thời gian còn lại không đủ để xác minh hoặc rollback an toàn.

## 19. Điều phối go/no-go và decision log

Go/no-go là quyết định tại một gate, dựa trên evidence và risk. Cần ghi lại cả recommendation và người ra quyết định.

### Decision record

Mỗi quyết định nên có:
- Gate ID và timestamp.
- Cutover plan/version.
- Scope đang xét.
- Facts và evidence.
- Tiêu chí đạt/chưa đạt.
- Open gap/risk/exception.
- Recommendation của Cutover Lead và Service Owner.
- Decision: go, hold, abort, rollback hoặc conditional go.
- Người có thẩm quyền và rationale.
- Điều kiện kèm theo, owner và deadline.
- Next checkpoint.

### Khi ý kiến bất đồng

Nếu Technical Lead đề xuất tiếp tục nhưng Data Lead chưa xác nhận consistency, không giải quyết bằng biểu quyết cảm tính. Quay lại tiêu chí gate và authority. Người có quyền quyết định phải nhận được impact và evidence rõ. Nếu không có authority hoặc evidence cần thiết, hold là trạng thái an toàn cho đến khi làm rõ.

## 20. Quản lý sai lệch timeline và thay đổi scope

Cutover thực tế có thể trễ, task thất bại hoặc dependency thay đổi. Kế hoạch cần cơ chế điều chỉnh.

Khi task trễ:
1. Ghi actual time và lý do.
2. Xác định critical path bị ảnh hưởng.
3. Đánh giá thời gian còn lại cho validation và rollback.
4. Xem có thể tiếp tục task độc lập nào an toàn.
5. Đánh giá business window/vendor window.
6. Cutover Lead đề xuất giữ lịch, giảm scope, defer hoặc abort.
7. Người có thẩm quyền quyết định.
8. Cập nhật timeline, owner, communication và decision log.

Không bỏ qua bước validation để bù thời gian. Nếu không còn đủ thời gian quan sát hoặc rollback, cần hold hoặc chuyển cửa sổ.

### Scope change

Mọi thay đổi scope trong cửa sổ cutover cần đánh giá:
- Risk mới.
- Dependency mới.
- Capacity.
- Data/security/privacy impact.
- Timeline và rollback.
- Approval và communication.

Không thêm tenant/region/feature ngoài phạm vi đã phê duyệt chỉ vì bước đầu thành công.

## 21. Hypercare sau go-live

Hypercare là giai đoạn hỗ trợ tăng cường để phát hiện sớm vấn đề và bảo đảm đội vận hành tiếp nhận dịch vụ.

### Nội dung hypercare

- On-call coverage tăng cường hoặc SME standby.
- Dashboard và alert review theo cadence.
- Theo dõi SLI/SLO, business metric và dependency.
- Review support ticket/customer feedback.
- Theo dõi backlog, reconciliation và delayed job.
- Vendor case và escalation.
- Daily checkpoint và issue review.
- Open risk/action tracking.
- Xác nhận runbook, known issue và workaround.

### Tiêu chí kết thúc hypercare

- SLI/SLO ổn định trong observation period đã định.
- Không còn incident nghiêm trọng liên quan cutover chưa được xử lý.
- Support volume và ticket trend trong mức chấp nhận.
- Data reconciliation và background processing đạt.
- Runbook, alert, dashboard và contact map đã cập nhật.
- Service owner/on-call nhận ownership.
- Open action có owner, deadline và risk decision.
- Người có thẩm quyền xác nhận kết thúc.

Không kết thúc hypercare chỉ vì đã qua một số ngày. Dùng outcome và evidence.

## 22. Handover cho đội vận hành

Handover cần là một gate, không chỉ gửi link tài liệu.

Gói bàn giao gồm:
- Service description, architecture và dependency map.
- Service owner, technical owner, on-call và backup.
- SLI/SLO, error budget và dashboard.
- Alert, routing, threshold và runbook.
- Incident response, escalation và communication path.
- Backup/restore, RTO/RPO và recovery evidence.
- Capacity/performance baseline.
- Security/access, certificate/secret lifecycle.
- Vendor inventory, support entitlement và contact.
- Release/rollback procedure.
- Known issues, residual risk, exception và action.
- Hypercare outcome và support trend.
- Evidence index và quyết định ORR.

Người nhận xác nhận:
- Đã truy cập được tài liệu/công cụ.
- Biết cách page/escalate.
- Hiểu task/action còn mở.
- Có quyền phù hợp.
- Biết người có quyền quyết định và stop trigger.
- Chấp nhận ownership theo thời điểm đã định.

## 23. Mẫu cutover task và timeline

Một bảng thực thi có thể dùng các trường sau:

| ID | Planned time | Duration | Task | Owner | Executor | Predecessor | Preconditions | Expected result | Evidence | Status |
|---|---|---:|---|---|---|---|---|---|---|---|
| CUT-01 | T-60m | 10m | Mở bridge và xác nhận role | Cutover Lead | Scribe | — | Owner/backup có mặt | Roster và bridge hoạt động | Attendance record | Planned |
| CUT-02 | T-50m | 10m | Kiểm tra baseline/guardrail | SRE Lead | On-call | CUT-01 | Dashboard và alert healthy | Baseline được ghi | Dashboard snapshot | Planned |
| CUT-03 | T-40m | 15m | Xác nhận backup/checkpoint | Data Lead | DBA | CUT-02 | Backup job hoàn tất | Restore point hợp lệ | Backup verification | Planned |
| CUT-04 | T-25m | 10m | Go/no-go pre-cutover | Cutover Lead | Decision authority | CUT-03 | Critical gate đạt | Quyết định ghi nhận | Decision log | Planned |
| CUT-05 | T0 | 30m | Deploy/migrate theo runbook | Technical Lead | Platform/Data | CUT-04 | Change approved | Target state đạt | Deployment/migration log | Planned |
| CUT-06 | T+30m | 20m | Smoke và reconciliation | QA/Data Lead | QA/Business | CUT-05 | Service ready | Business/data checks đạt | Test/reconciliation report | Planned |
| CUT-07 | T+50m | 10m | Gate chuyển traffic | Cutover Lead | Decision authority | CUT-06 | SLI và business gate đạt | Go/hold decision | Decision record | Planned |
| CUT-08 | T+60m | 30m | Chuyển traffic phase đầu | Platform Lead | Network/Platform | CUT-07 | Routing target healthy | Cohort mới hoạt động | Routing/metric evidence | Planned |
| CUT-09 | T+90m | 30m | Observation và support check | Ops Lead | On-call/Support | CUT-08 | Alert và support active | Guardrail đạt | SLI/ticket review | Planned |
| CUT-10 | T+120m | 15m | Hypercare checkpoint | Service Owner | Cutover Lead | CUT-09 | Không có stop trigger | Tiếp tục/hold/rollback | Checkpoint log | Planned |

Thời gian trong bảng chỉ là ví dụ tương đối. Kế hoạch thực tế cần điền timestamp, timezone, duration, owner, approver, predecessor và evidence cụ thể.

## 24. Ví dụ: chuyển Order Service sang database cluster mới

Một Order Service chuyển từ database cluster cũ sang cluster mới. Ứng dụng có API và background worker; dữ liệu mới phát sinh trong thời gian cutover phải được bảo toàn.

### Chiến lược

- Dùng schema expand-contract để hai application version tương thích.
- Đồng bộ dữ liệu trước bằng replication/CDC.
- Chốt write freeze ngắn hoặc cơ chế dual-write được thiết kế và thử nghiệm.
- Chuyển traffic theo một cohort nhỏ rồi tăng dần.
- Giữ database cũ read-only trong thời gian đối soát theo policy.
- Có phương án chuyển lại traffic hoặc forward-fix nếu write đã phát sinh trên cluster mới.

### Timeline

| Mốc | Hoạt động | Owner | Điều kiện hoàn tất |
|---|---|---|---|
| T-7 ngày | Rehearsal migration và rollback | Data/Technical Lead | Thời gian và reconciliation đạt |
| T-1 ngày | Xác nhận backup, replication lag và access | DBA/Security | Checkpoint và quyền đạt |
| T-60 phút | Mở bridge, baseline SLI và xác nhận owner | Cutover Lead/SRE | Roster và guardrail sẵn sàng |
| T-30 phút | Xác nhận replication lag trong giới hạn | Data Lead | Data gate đạt |
| T0 | Tạm dừng write theo kế hoạch, chốt checkpoint | Application/Data | Không còn write ngoài luồng |
| T+10 phút | Đồng bộ delta và reconciliation | Data Lead | Count/checksum/business invariant đạt |
| T+25 phút | Chuyển connection/config và deploy target | Technical Lead | Readiness đạt |
| T+40 phút | Smoke test API và worker | QA/Business | Tạo/đọc/cập nhật đơn thành công |
| T+55 phút | Go/no-go chuyển cohort đầu | Decision authority | Evidence và risk đạt |
| T+60 phút | Route traffic phase đầu | Platform | Guardrail ổn định |
| T+90 phút | Review queue, latency, error và data | SRE/Data | Không có stop trigger |
| T+120 phút | Tăng traffic hoặc hold | Cutover Lead | Gate đạt |

### Rollback/contingency

- Nếu data reconciliation thất bại trước khi mở write: giữ write freeze và xử lý migration hoặc quay về nguồn cũ.
- Nếu application không đạt readiness: giữ traffic ở cluster cũ, rollback deployment.
- Nếu lỗi xuất hiện sau khi cluster mới đã nhận write: không đơn giản route về cluster cũ. Dừng tăng traffic, xác định write đã commit, đối soát và chọn reverse sync, replay hoặc forward fix theo kế hoạch.
- Nếu replication lag vượt ngưỡng trước cutover: hold, không bắt đầu chuyển đổi.

### Bàn giao

Sau observation window, DBA và Service Owner xác nhận data consistency; SRE xác nhận SLI/alert; Support xác nhận kênh tiếp nhận; On-call xác nhận runbook và quyền. Database cũ chỉ được decommission sau khi retention, backup và rollback window kết thúc theo quyết định.

## 25. Ví dụ: go-live SaaS integration phụ thuộc vendor

Một service nội bộ chuyển sang dùng identity/payment SaaS mới. Cutover phụ thuộc vào vendor tenant, production credential, allowlist, quota và support entitlement.

Kế hoạch cần:
- Vendor Coordinator xác nhận tenant production, support tier và emergency contact.
- Security Lead phê duyệt data flow, scopes và network access.
- Technical Lead cấu hình credential và callback/webhook.
- Platform xác minh DNS, TLS, egress và secret distribution.
- QA chạy authentication/payment synthetic test.
- Business owner xác nhận giao dịch đại diện.
- Support nhận template thông báo và hướng dẫn người dùng.
- Cutover Lead chuyển cohort theo phase và theo dõi provider latency, rate limit, authentication failure.
- Nếu vendor không đáp ứng, dùng fallback đã kiểm chứng hoặc giữ luồng cũ.

Không chuyển traffic chỉ vì vendor portal hiển thị tenant active. Cần test integration từ runtime và xác nhận support channel thực sự dùng được.

## 26. Quản lý rủi ro và điều kiện dừng trong cutover

Các rủi ro thường gặp:

- Timeline lạc quan, thiếu buffer.
- Task critical không có backup owner.
- Migration vượt cửa sổ hoặc reconciliation thiếu.
- Version/schema không tương thích trong trạng thái hỗn hợp.
- Traffic chuyển trước khi alert và on-call sẵn sàng.
- DNS/certificate propagation không đồng đều.
- Vendor không hỗ trợ đúng cửa sổ.
- Rollback không tương thích với write mới.
- Capacity thiếu khi chạy blue-green hoặc rolling.
- Người dùng không nhận được thông báo.
- Hypercare kết thúc trước khi service ổn định.

### Stop condition tổng thể

Dừng hoặc hold nếu:
- Một gate critical không đạt.
- Evidence quan trọng thiếu hoặc không thể xác minh.
- Data integrity/reconciliation sai.
- SLI/guardrail vượt threshold.
- Security incident hoặc access anomaly xuất hiện.
- Dependency critical không sẵn sàng.
- Người có thẩm quyền không thể đưa quyết định.
- Không còn đủ thời gian để validation hoặc rollback an toàn.
- Blast radius vượt scope đã phê duyệt.

Mọi stop decision phải ghi timestamp, người quyết định, trạng thái hệ thống, action tiếp theo và communication. Không để một nhóm tiếp tục task độc lập có thể làm thay đổi trạng thái chung sau khi Cutover Lead đã hold.

## 27. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận kế hoạch không chỉ có lịch mà còn có trình tự, ownership, gate và phương án khi sai lệch.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Cutover strategy | Big bang/phased/canary/blue-green/rolling và rationale | Chiến lược có phù hợp downtime, data và rollback không? |
| Scope/target state | Service, tenant, region, data, component và trạng thái đích | Biết chính xác phần nào được chuyển đổi không? |
| Timeline | Planned/actual time, timezone, duration, buffer và critical path | Các task có thứ tự và đủ thời gian xác minh không? |
| Ownership/RACI | Cutover Lead, executor, verifier, approver và backup | Ai thực hiện, ai quyết định và ai xác nhận? |
| Dependencies | Technical, data, security, vendor, people và process | Dependency có owner và fallback không? |
| Decision gates | Preconditions, pass/fail, authority và decision log | Có điều kiện khách quan để go/hold/abort không? |
| Data/migration | Backup, checkpoint, schema, consistency và reconciliation | Dữ liệu được bảo vệ và đối soát như thế nào? |
| Deployment/routing | Artifact, config, sequence, traffic phase và feature flag | Có thể chuyển từng bước và xác minh không? |
| Monitoring/guardrail | Baseline, SLI/SLO, thresholds, alert và stop trigger | Có phát hiện regression đủ sớm không? |
| Communication/support | Audience, channel, timing, templates và vendor contacts | Người dùng và support biết điều gì đang diễn ra không? |
| Rollback/contingency | Trigger, authority, data compatibility, steps và timing | Có đường lui khả thi tại từng checkpoint không? |
| Hypercare/handover | Coverage, observation, open risk và acceptance | Ai chịu trách nhiệm sau go-live? |
| Evidence/action | Runbook, test, approvals, gap, owner và due date | Có thể audit kết quả và theo dõi việc còn mở không? |

### Câu hỏi review trước go-live

- Chiến lược cutover đã được chọn dựa trên downtime, consistency, capacity và rollback chưa?
- Scope và trạng thái đích có được định nghĩa cho từng phase không?
- Timeline có timezone, duration, buffer, critical path và predecessor không?
- Mỗi task có owner, executor, verifier, precondition và evidence không?
- Có backup owner và coverage cho critical role không?
- Dependencies và vendor windows có được xác nhận không?
- Gate có pass/fail criteria và decision authority không?
- Backup/checkpoint, migration và reconciliation đã được thử chưa?
- Schema/API có tương thích trong trạng thái version hỗn hợp không?
- Traffic switch có canary/phase và stop condition không?
- SLI/SLO, baseline, alert và on-call có sẵn trước khi chuyển traffic không?
- Support và communications có template, cadence và escalation không?
- Rollback/abort/contingency có khả thi sau từng mốc dữ liệu và traffic không?
- Hypercare có owner, coverage, observation window và exit criteria không?
- Handover có xác nhận của service owner và operations không?
- Open risk/action có decision, owner, deadline và guardrail không?

## 28. Checklist lập kế hoạch chuyển đổi trước go-live

1. Phạm vi kỹ thuật, nghiệp vụ, tenant, region và trạng thái đích đã rõ chưa?
2. Chiến lược cutover có phù hợp downtime, data consistency, capacity và rollback không?
3. Planned time, actual time, duration, timezone và buffer có được quy định không?
4. Critical path, predecessor và dependency có owner, deadline và fallback không?
5. Cutover Lead, task owner, executor, verifier, approver và backup đã được chỉ định chưa?
6. Timeline có rehearsal và change/freeze window phù hợp không?
7. Backup, checkpoint, migration, schema compatibility và reconciliation có bằng chứng không?
8. Artifact, configuration, secret, certificate và access có đúng version/scope không?
9. Deployment, routing, feature flag và traffic phase có trình tự rõ không?
10. Decision gate có precondition, pass/fail, authority và decision log không?
11. Monitoring, SLI/SLO baseline, alert, on-call và stop trigger có sẵn không?
12. Communication plan có audience, channel, timing, owner và next update không?
13. Vendor entitlement, support contact và emergency escalation đã được xác minh chưa?
14. Abort, rollback và contingency có trigger, thời điểm cuối có thể rollback và data strategy không?
15. Hypercare có coverage, observation window, checkpoint và exit criteria không?
16. Handover có runbook, dashboard, ownership, access, known issue và residual risk không?
17. Các gap Critical/High có được xử lý hoặc quyết định theo đúng thẩm quyền không?
18. Evidence được lưu tập trung, có timestamp, version và quyền truy cập phù hợp không?

Lập trình tự chuyển đổi cùng mốc thời gian và người thực hiện giúp go-live trở thành một hoạt động có thể điều phối và kiểm chứng. Khi chiến lược được chọn theo rủi ro, timeline phản ánh dependency và buffer, từng task có owner cùng điều kiện hoàn tất, decision gate dựa trên evidence, rollback có thể thực hiện và đội vận hành nhận ownership rõ ràng, tổ chức có cơ sở để chuyển dịch vụ sang production an toàn và duy trì hỗ trợ sau go-live.

