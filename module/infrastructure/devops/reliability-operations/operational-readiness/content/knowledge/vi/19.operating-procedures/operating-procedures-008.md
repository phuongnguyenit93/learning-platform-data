# Giữ liên kết tới bảng theo dõi, log, cấu hình và đầu mối hỗ trợ

Trong lúc vận hành bình thường, một dashboard hoặc đường dẫn đến runbook có thể vẫn được mở từ bookmark cũ. Nhưng khi có sự cố, người trực cần tìm đúng dashboard của service và môi trường đang lỗi, đúng log trong khoảng thời gian liên quan, đúng cấu hình đang triển khai và đúng đội có trách nhiệm hỗ trợ. Một liên kết sai, hết quyền hoặc trỏ đến phiên bản tài liệu cũ có thể làm chậm điều tra, khiến người xử lý thay đổi nhầm môi trường hoặc gọi sai đầu mối.

**Giữ liên kết tới bảng theo dõi, log, cấu hình và đầu mối hỗ trợ** là hoạt động tổ chức, xác minh và duy trì các tham chiếu vận hành cần thiết để người được phân quyền có thể đi từ service hoặc alert đến nguồn thông tin có thẩm quyền. Những tham chiếu này có thể bao gồm dashboard, truy vấn log, trace explorer, cấu hình triển khai, repository, change record, runbook, service catalog, lịch trực, ticket queue, nhà cung cấp và kênh liên lạc sự cố.

Trong module DevOps Reliability Operations, các liên kết là một phần của khả năng bàn giao và ứng phó sự cố. Chúng cần gắn với service, environment, owner, mục đích, quyền truy cập và phiên bản. Đội vận hành phải biết link nào là nguồn chuẩn, ai chịu trách nhiệm khi link hỏng, cách truy cập trong tình huống khẩn cấp và cách cập nhật sau mỗi thay đổi. Operational Readiness Review (ORR) cần xác minh rằng người trực có thể tìm và mở đúng tài liệu, telemetry, cấu hình và đầu mối hỗ trợ bằng quyền được cấp.

## 1. Vì sao liên kết vận hành phải được quản lý?

Khi alert kích hoạt, người trực thường cần trả lời nhanh một chuỗi câu hỏi: dịch vụ nào bị ảnh hưởng, người dùng gặp triệu chứng gì, dữ liệu quan sát nằm ở đâu, phiên bản nào đang chạy, thay đổi nào vừa diễn ra, cấu hình chuẩn ở đâu và ai có thể hỗ trợ. Nếu các câu trả lời nằm rải rác trong chat, bookmark cá nhân hoặc tài liệu không có owner, việc điều tra phụ thuộc vào trí nhớ của một vài người.

Một liên kết vận hành được quản lý tốt giúp:

- Đi từ service catalog đến dashboard tổng quan và dashboard chi tiết.
- Mở truy vấn log hoặc trace đúng service, environment và thời gian.
- Xem cấu hình đang mong muốn và cấu hình thực tế.
- Tìm commit, build, artifact digest và deployment record liên quan.
- Mở runbook đúng cho alert hoặc failure mode.
- Tìm owner, on-call rotation, escalation path và support queue.
- Tra cứu dependency, maintenance window và trạng thái nhà cung cấp.
- Tìm evidence cho ORR, change review và incident postmortem.
- Giảm thời gian tìm kiếm và tránh thao tác trên nhầm môi trường.

### Link hỏng là một lỗi vận hành

Một URL có thể vẫn trả HTTP 200 nhưng dẫn đến dashboard không còn dữ liệu, trang tài liệu đã lỗi thời hoặc form hỗ trợ của một đội đã giải thể. Vì vậy, kiểm tra link không chỉ là kiểm tra URL có mở được hay không. Cần xác minh nội dung, phạm vi, freshness, quyền truy cập và khả năng sử dụng trong tình huống thực tế.

Ví dụ, một alert về latency có thể trỏ đến dashboard staging thay vì production. Link vẫn hoạt động nhưng dẫn người trực đến kết luận sai. Một runbook có thể trỏ đến cấu hình cũ với tên secret đã thay đổi; người làm theo có thể mất thời gian hoặc gây thêm lỗi.

### Link cần phục vụ một hành động

Mỗi tham chiếu nên trả lời rõ người vận hành sẽ làm gì khi mở nó:

| Loại liên kết | Hành động cần hỗ trợ |
|---|---|
| Service catalog | Xác định service, owner, criticality và dependency |
| Service overview dashboard | Đánh giá sức khỏe và tác động người dùng |
| Metrics dashboard | Kiểm tra SLI/SLO, latency, errors và saturation |
| Log query | Tìm lỗi theo service, version, trace hoặc incident window |
| Trace explorer | Theo dõi request qua dependency |
| Configuration source | Xác định cấu hình chuẩn và revision hiện hành |
| Runtime configuration view | Xác nhận giá trị thực tế đang áp dụng |
| Deployment history | Tìm release, actor, digest và thời điểm thay đổi |
| Runbook | Thực hiện chẩn đoán, mitigation và recovery |
| On-call directory | Liên hệ người chịu trách nhiệm |
| Support portal | Tạo hoặc theo dõi yêu cầu với platform/provider |
| Incident channel | Phối hợp cập nhật và điều phối sự cố |
| ORR evidence | Xem kết quả kiểm thử và quyết định readiness |

## 2. Xây dựng inventory liên kết theo service

Không nên tạo một danh sách URL rời rạc cho toàn module. Cần tổ chức link theo service hoặc capability để người trực biết tham chiếu nào áp dụng cho thành phần đang xử lý.

### Nhóm liên kết cơ bản

Một service profile có thể có các nhóm:

1. **Service identity:** tên service, mô tả, criticality, environment và owner.
2. **Observability:** dashboard tổng quan, SLI/SLO, metrics, logs, traces và alert definitions.
3. **Configuration:** repository, manifest, IaC, feature flags, secret references và runtime config view.
4. **Release:** source revision, CI pipeline, artifact registry, deployment history và rollback record.
5. **Operations:** runbook, SOP, maintenance procedure, backup/restore và capacity plan.
6. **People and support:** service owner, on-call rotation, escalation contact, platform team và vendor support.
7. **Governance:** change process, risk register, security review, ORR và postmortem.
8. **Dependencies:** database, queue, identity provider, network, external API và upstream/downstream service.

Không phải service nào cũng cần mọi nhóm. Nếu không áp dụng, cần ghi rõ thay vì để người đọc đoán link bị thiếu.

### Mô hình service landing page

Một landing page vận hành có thể tổ chức theo luồng:

~~~text
Service: order-api
  Overview
    - Service catalog
    - Ownership and criticality
    - Dependency map
  Observe
    - Production overview dashboard
    - SLI/SLO dashboard
    - Logs and traces
    - Alert definitions
  Change
    - Configuration source
    - Deployment history
    - Release and artifact records
  Operate
    - Primary runbook
    - Common failure procedures
    - Backup and recovery
    - Capacity and maintenance
  Contact
    - Primary on-call
    - Service owner
    - Platform escalation
    - Vendor support
  Govern
    - ORR evidence
    - Change approvals
    - Incident history
~~~

Landing page nên có một địa chỉ ổn định để đặt trong alert, service catalog và tài liệu bàn giao. Các link con có thể thay đổi theo công cụ, nhưng landing page cần được duy trì như entry point chuẩn.

## 3. Ghi metadata cho từng liên kết

URL một mình không đủ. Cần ghi mục đích, owner, phạm vi và cách sử dụng để link có thể được rà soát và thay thế.

### Metadata khuyến nghị

| Trường | Ý nghĩa |
|---|---|
| Link ID | Định danh ổn định trong inventory |
| Title | Tên dễ hiểu cho người vận hành |
| Type | Dashboard, log, config, runbook, contact hoặc support |
| Purpose | Câu hỏi hoặc hành động mà link hỗ trợ |
| Target | URL, repository path hoặc resource reference |
| Service scope | Service hoặc capability áp dụng |
| Environment | Production, staging, development hoặc shared |
| Region / tenant scope | Phạm vi địa lý hoặc tenant nếu cần |
| Owner | Đội chịu trách nhiệm nội dung và khả dụng |
| Audience | Nhóm người được phép sử dụng |
| Access method | SSO, role, VPN, JIT hoặc support account |
| Source of truth | Có phải nguồn chuẩn hay chỉ là bản tham chiếu |
| Version / revision | Revision, branch, release hoặc policy version |
| Last verified | Thời điểm kiểm tra gần nhất |
| Review due | Thời điểm cần kiểm tra lại |
| Fallback | Cách tìm tài nguyên nếu link chính không hoạt động |
| Sensitivity | Phân loại dữ liệu hoặc mức độ hạn chế |
| Status | Active, deprecated, broken hoặc pending validation |

### Mô tả link theo hành động

Tên như “Dashboard 1” hoặc “Logs” không đủ rõ. Nên dùng tên cụ thể:

- Production overview — order-api.
- SLI/SLO — checkout completion and latency.
- Error logs — order-api production.
- Deployment configuration — production overlay.
- Current release and artifact digest.
- Runbook — database connection saturation.
- Primary on-call — payments service.
- Platform escalation — managed database.

Tên cần nêu service và phạm vi để tránh mở nhầm link khi có nhiều môi trường hoặc region.

### Nguồn chuẩn và bản sao tham khảo

Một dashboard được export thành ảnh hoặc một file cấu hình được copy vào ticket có thể hữu ích làm evidence, nhưng không nhất thiết là nguồn chuẩn. Inventory cần phân biệt:

- Canonical source: nơi có quyền sửa và revision chính thức.
- Read-only view: giao diện xem dữ liệu hoặc trạng thái.
- Snapshot/evidence: bản chụp dùng cho một review hoặc incident cụ thể.
- Fallback reference: nguồn dự phòng khi hệ thống chính không truy cập được.

Nếu có nhiều link cùng tên, cần chỉ rõ link nào là canonical. Không nên để người trực chọn giữa nhiều tài liệu có nội dung khác nhau mà không biết bản nào đang có hiệu lực.

## 4. Duy trì liên kết tới dashboard và telemetry

Dashboard cần mở đúng service, environment, region và khoảng thời gian. Link dashboard tổng quan thường nên là điểm vào đầu tiên; các dashboard chuyên sâu hỗ trợ drill-down theo triệu chứng.

### Dashboard cần có context

Một link dashboard tốt nên:

- Chỉ rõ production hay staging.
- Chỉ rõ service và region nếu dashboard có nhiều scope.
- Có time range mặc định phù hợp cho điều tra.
- Dùng biến hoặc filter có giá trị mặc định an toàn.
- Hiển thị thời điểm dữ liệu gần nhất.
- Có liên kết đến SLI/SLO và alert liên quan.
- Không chứa thông tin xác thực trong URL.
- Không mở rộng quyền truy cập chỉ vì dashboard được chia sẻ.

Nếu link chứa query parameters, cần kiểm tra chúng không mang token, secret hoặc dữ liệu nhạy cảm. Không nên nhúng bearer token vào URL.

### Dashboard và alert cần liên kết hai chiều

Từ alert nên mở dashboard liên quan với service/environment/alert label đã chọn. Từ dashboard nên tìm được alert definition, runbook và owner. Điều này giúp người trực chuyển giữa phát hiện, điều tra và hành động mà không phải tìm lại bằng tay.

Một alert record có thể tham chiếu:

- Alert rule và severity.
- Service và environment.
- Dashboard panel liên quan.
- Log query hoặc trace search.
- Runbook và escalation path.
- Owner và support channel.

Cần xác minh link vẫn đúng sau khi đổi tên metric, label, folder hoặc dashboard UID.

### Kiểm tra freshness

Dashboard mở được nhưng dữ liệu có thể bị stale do collector lỗi hoặc query không còn khớp schema. Link inventory nên nêu cách xác nhận:

- Last successful scrape/ingestion.
- Data freshness hoặc ingestion lag.
- Missing series hoặc empty result.
- Dashboard variables có chọn đúng service.
- Metric/query còn tồn tại sau thay đổi instrumentation.

Không được kết luận hệ thống khỏe chỉ vì dashboard không có cảnh báo hoặc biểu đồ phẳng. Cần kiểm tra chính pipeline telemetry.

## 5. Duy trì liên kết tới log và trace

Log và trace thường được truy vấn trong incident, nhưng link cần giữ đúng ngữ cảnh và không để lộ dữ liệu nhạy cảm.

### Log query link

Một log link nên xác định:

- Backend hoặc dataset.
- Service và environment.
- Namespace, cluster hoặc region nếu cần.
- Time range.
- Severity hoặc error category.
- Trace ID, request ID hoặc correlation ID nếu đã có trong incident.
- Query version hoặc saved-search identifier.
- Owner của query.

Nên ưu tiên query template có filter an toàn thay vì URL chứa một truy vấn tự do quá rộng. Query cần giới hạn khoảng thời gian và scope để tránh quét toàn bộ dữ liệu hoặc hiển thị payload không cần thiết.

### Trace explorer link

Trace link có thể dùng trace ID cụ thể hoặc saved query theo service, operation và latency/error. Cần lưu ý trace ID có thể là định danh liên kết đến hoạt động người dùng; chỉ chia sẻ trong phạm vi được phép.

Link truy vấn trace tổng quan nên có:

- Service và operation.
- Environment/region.
- Error hoặc latency filter.
- Khoảng thời gian.
- Sampling caveat nếu trace được lấy mẫu.
- Hướng dẫn tìm log liên quan bằng correlation ID.

### Quyền truy cập và dữ liệu nhạy cảm

Không đưa raw payload, token, cookie hoặc dữ liệu cá nhân vào URL. Khi log backend yêu cầu role đặc biệt, inventory nên nêu cách xin quyền JIT hoặc cách truy cập theo incident process. Người trực cần biết trước khi sự cố xảy ra rằng tài khoản nào có quyền và ai phê duyệt.

Nếu telemetry backend không khả dụng, fallback có thể là collector buffer, archive query hoặc support procedure của platform team. Fallback cần được thử, không chỉ ghi một URL dự phòng không có quyền.

## 6. Duy trì liên kết tới cấu hình và trạng thái thực tế

Cấu hình vận hành thường nằm ở nhiều nơi: repository, IaC, deployment manifest, configuration service, secret manager và runtime environment. Cần phân biệt cấu hình mong muốn với trạng thái thực tế.

### Nhóm cấu hình cần tham chiếu

- Infrastructure as Code.
- Kubernetes manifests, Helm values hoặc deployment overlays.
- Application configuration.
- Feature flags.
- Network policy và firewall rules.
- IAM/RBAC policy.
- Autoscaling và resource limits.
- Database parameter groups.
- Queue/topic configuration.
- Certificate metadata.
- Secret references và rotation procedure.
- Runtime configuration view.

Inventory chỉ lưu reference đến secret, không lưu giá trị secret hoặc link có thể làm lộ secret. Quyền truy cập secret phải theo chính sách riêng.

### Desired state và actual state

Desired state là cấu hình chuẩn được quản lý trong source hoặc control plane. Actual state là trạng thái đang áp dụng trong môi trường. Trong sự cố, hai trạng thái có thể khác nhau do drift, hotfix hoặc lỗi rollout.

Cần có link đến cả hai khi cần:

- Desired state: repository, revision, change approval.
- Actual state: deployment view, cluster resource, config version hoặc provider console.
- Drift report: sự khác biệt và owner xử lý.
- Reconcile status: controller đã áp dụng desired state hay chưa.

Không dùng ảnh chụp cấu hình cũ thay cho nguồn chuẩn. Nếu cần lưu snapshot cho incident, ghi thời điểm và revision.

### Tránh nhầm môi trường

Tên file hoặc dashboard có thể giống nhau giữa dev, staging và production. Link cần chỉ rõ environment và resource scope. Cấu hình production nên có đường dẫn riêng hoặc view có filter rõ ràng. Trước khi thao tác, người trực phải xác nhận account, cluster, namespace, region và resource ID.

## 7. Duy trì liên kết tới release và change history

Khi sự cố bắt đầu sau một deployment, người trực cần nối được alert với thay đổi gần nhất. Link đến release history cần cung cấp đủ thông tin để xác định phiên bản và actor.

### Release references

- Source revision hoặc commit.
- Pull request/change review.
- CI build run.
- Artifact registry và immutable digest.
- SBOM/provenance/signature evidence nếu áp dụng.
- Promotion approval.
- Deployment event và rollout status.
- Feature flag changes.
- Configuration revision.
- Rollback record.

### Change timeline

Nên có một trang hoặc query giúp đối chiếu:

- Deployment start/completion.
- Config changes.
- IAM/network policy changes.
- Database migration.
- Feature flag update.
- Provider maintenance.
- Certificate rotation.
- Incident hoặc alert bắt đầu.

Timestamp cần dùng timezone rõ ràng và đồng bộ với telemetry. Nếu change record dùng local time nhưng log dùng UTC, cần hiển thị hoặc quy đổi nhất quán.

### Link cần trỏ đến revision bất biến khi điều tra

Trong postmortem hoặc incident evidence, link đến “latest pipeline run” có thể thay đổi theo lần chạy tiếp theo. Nên lưu build ID, commit SHA, artifact digest hoặc release ID cụ thể. Link động có thể được giữ cho trang tổng quan, nhưng evidence của một sự kiện cần reference ổn định.

## 8. Duy trì liên kết tới runbook và quy trình thao tác

Runbook là tài liệu hướng dẫn người trực chẩn đoán và xử lý. Link runbook cần gắn với alert, failure mode hoặc service; không nên chỉ dẫn đến trang chủ tài liệu chung.

### Runbook cần liên kết với gì?

- Triệu chứng và phạm vi ảnh hưởng.
- Dashboard và metric cần kiểm tra.
- Log/trace query phù hợp.
- Cấu hình hoặc release cần đối chiếu.
- Các bước chẩn đoán.
- Mitigation và điều kiện dừng.
- Recovery và rollback.
- Validation sau xử lý.
- Owner và escalation.
- Link đến change record hoặc incident template.

### Link đến đúng phiên bản runbook

Nếu quy trình thay đổi, cần biết người trực đang dùng phiên bản nào. Có thể dùng canonical page với version history hoặc link theo revision đã được phê duyệt. Với một incident cụ thể, lưu snapshot hoặc revision reference để có thể tái dựng quyết định đã thực hiện.

Runbook không nên nhúng credential hoặc lệnh chứa secret. Lệnh thao tác nguy hiểm cần ghi rõ environment, precondition, expected result và rollback. Link đến command console không đồng nghĩa người mở link có quyền hoặc đã được phép chạy lệnh.

### Runbook phải truy cập được khi hệ thống chính lỗi

Nếu toàn bộ tài liệu vận hành nằm trong một hệ thống dùng cùng identity provider hoặc network với production, sự cố của hệ thống đó có thể làm mất khả năng đọc runbook. Cần xác định phương án truy cập dự phòng phù hợp, ví dụ bản sao read-only có kiểm soát hoặc tài liệu offline được bảo vệ. Bản dự phòng cần có ngày đồng bộ và cảnh báo khi quá cũ.

## 9. Duy trì đầu mối hỗ trợ và escalation

Đầu mối hỗ trợ cần được quản lý như dữ liệu vận hành có vòng đời. Một số điện thoại hoặc tên người ghi trong tài liệu có thể đã lỗi thời sau khi đội thay đổi tổ chức.

### Contact inventory

Mỗi đầu mối nên ghi:

- Vai trò: service owner, primary on-call, secondary on-call, platform owner, security, database/network team hoặc vendor.
- Team hoặc rotation name.
- Kênh liên hệ chính.
- Kênh thay thế khi primary channel không hoạt động.
- Giờ hỗ trợ: 24/7, business hours hoặc theo hợp đồng.
- Severity hoặc điều kiện escalation.
- SLA phản hồi nếu có.
- Người/đội chịu trách nhiệm cập nhật.
- Ngày xác minh gần nhất.

Ưu tiên liên kết đến lịch trực hoặc directory được quản lý thay vì ghi tên cá nhân cố định. Nếu phải ghi contact cá nhân, cần xác định backup và cách cập nhật khi người đó thay đổi vai trò.

### Escalation path

Một đường escalation có thể gồm:

1. Primary on-call của service.
2. Secondary on-call hoặc service owner.
3. Platform team phụ trách dependency.
4. Security/incident commander khi có dấu hiệu bảo mật hoặc ảnh hưởng diện rộng.
5. Vendor/provider support theo severity và hợp đồng.
6. Business owner hoặc communications lead khi cần quyết định tác động người dùng.

Không phải incident nào cũng cần gọi tất cả nhóm. Runbook cần nêu trigger, thời gian chờ, thông tin cần cung cấp và ai điều phối.

### Vendor support reference

Với managed database, cloud provider hoặc SaaS, link hỗ trợ nên ghi:

- Customer/tenant/account reference ở nơi được bảo vệ.
- Support portal và severity definition.
- Entitlement hoặc support plan.
- Region/service affected.
- Thông tin cần chuẩn bị trước khi mở ticket.
- Người có quyền tạo hoặc cập nhật ticket.
- Escalation contact nếu không có phản hồi.

Không đưa account secret, token hoặc thông tin nhạy cảm vào URL hoặc tài liệu có quyền truy cập rộng.

## 10. Kiểm soát quyền truy cập tới các liên kết

Link hoạt động không có nghĩa mọi người được phép xem dữ liệu đích. Inventory cần ghi audience và access method, đồng thời xác minh authorization tại hệ thống đích.

### Phân quyền theo vai trò

| Vai trò | Truy cập thường cần | Giới hạn |
|---|---|---|
| Developer | Dashboard service và log đã được phép | Không mặc định xem dữ liệu tenant khác hoặc secret |
| On-call | Dashboard, log, trace, runbook và config view trong phạm vi trực | Raw data restricted có thể cần JIT |
| Service owner | Evidence, release history, operational config và contacts | Thay đổi production vẫn cần change authorization |
| Platform operator | Platform dashboard/configuration trong phạm vi quản lý | Không mặc định đọc payload nghiệp vụ |
| Security responder | Security telemetry và evidence theo incident | Truy cập theo case và audit |
| Auditor | Evidence read-only | Không sửa cấu hình hoặc log |
| Vendor support | Tập dữ liệu tối thiểu được phép chia sẻ | Không cấp quyền truy cập toàn hệ thống |

### Kiểm tra quyền thực tế

Cần thử:

- Người thuộc audience có thể mở link bằng SSO/role dự kiến.
- Người ngoài scope bị từ chối.
- Quyền JIT có thể được yêu cầu và tự hết hạn.
- Link không chứa credential trong query string.
- Dashboard sharing không làm lộ dữ liệu ngoài service/tenant.
- Export hoặc download tuân thủ access policy.
- Fallback link có cùng hoặc mức quyền phù hợp.
- Người trực có thể truy cập runbook trong tình huống identity provider chính bị gián đoạn theo quy trình dự phòng.

Ẩn link trong giao diện không phải access control. Authorization phải được thực thi bởi hệ thống đích.

## 11. Thiết kế link ổn định và tránh phụ thuộc bookmark cá nhân

Một link có thể hỏng khi đổi hostname, project, dashboard UID, repository hoặc folder. Cần ưu tiên địa chỉ ổn định và có cơ chế chuyển hướng hoặc cập nhật.

### Stable entry point

Có thể sử dụng:

- Service catalog URL ổn định.
- Internal documentation landing page.
- Dashboard UID thay vì URL phụ thuộc folder name nếu nền tảng hỗ trợ.
- Repository permalink đến revision cụ thể.
- Support portal URL chuẩn.
- Directory/rotation link thay vì chat room hoặc người cụ thể.
- Redirect alias do tổ chức quản lý.

Không nên dùng URL từ session cá nhân, temporary share link hoặc query có token hết hạn làm canonical reference.

### Canonical URL và link alias

Nếu một dashboard được di chuyển, nên cập nhật canonical link và giữ redirect trong thời gian chuyển tiếp nếu công cụ hỗ trợ. Link cũ cần được đánh dấu deprecated, owner và ngày ngừng. Tránh duy trì nhiều alias không rõ bản nào chuẩn.

### Link động và link bất biến

Hai dạng có mục đích khác nhau:

- **Dynamic link:** mở trạng thái hiện tại, ví dụ service overview hoặc on-call rotation.
- **Immutable link:** mở revision, build, incident record hoặc snapshot cụ thể.

Inventory cần ghi loại link để người vận hành không nhầm “latest” với bằng chứng của một sự kiện trong quá khứ.

## 12. Xác minh link và phát hiện link hỏng

Link cần được kiểm tra định kỳ và khi có thay đổi. Một link có thể hỏng vì resource bị xóa, quyền đổi, domain đổi, dashboard UID đổi hoặc query không còn tương thích.

### Các mức kiểm tra

**Syntactic check**

- URL hoặc resource path đúng định dạng.
- Scheme an toàn.
- Không có credential hoặc secret trong query.
- Không có hostname hoặc path bị cắt.

**Availability check**

- Đích có thể truy cập từ network và identity phù hợp.
- DNS/TLS hợp lệ.
- Redirect không dẫn đến domain ngoài policy.
- Resource không trả lỗi 404/410 hoặc permission error ngoài dự kiến.

**Semantic check**

- Trang đích đúng service và environment.
- Dashboard có dữ liệu mới.
- Query trả về kết quả mong đợi.
- Runbook mô tả đúng phiên bản và thao tác hiện tại.
- Contact/rotation còn hoạt động.
- Config link là nguồn chuẩn.
- Release link mở đúng digest/revision.

**Authorization check**

- Audience hợp lệ có quyền.
- Người ngoài scope bị từ chối.
- JIT/break-glass path hoạt động theo quy trình.
- Link không cấp quyền vượt quá dự kiến.

### Link checker không nên dùng một quyền quá rộng

Automated checker có thể dùng service identity chỉ đọc metadata hoặc health endpoint. Không nên cấp admin access chỉ để kiểm tra mọi link. Với tài nguyên yêu cầu SSO cá nhân hoặc JIT, có thể cần kiểm tra thủ công theo lịch hoặc test bằng role đại diện trong môi trường phù hợp.

### Kết quả kiểm tra

Mỗi lần kiểm tra nên lưu:

- Link ID.
- Target và resource identity.
- Thời điểm.
- Checker identity hoặc role.
- Kết quả availability.
- Kết quả semantic.
- Kết quả authorization.
- Error hoặc redirect chain.
- Owner và remediation ticket nếu lỗi.

Một HTTP 200 không đủ để đánh dấu PASS nếu dashboard rỗng hoặc trỏ sai environment.

## 13. Quản lý thay đổi và vòng đời liên kết

Link inventory thay đổi khi service, công cụ, tổ chức hoặc quy trình thay đổi. Cần đưa cập nhật link vào change process.

### Trigger cần cập nhật inventory

- Đổi dashboard, folder, metric hoặc log backend.
- Di chuyển repository hoặc đổi branch convention.
- Thay cấu hình deployment hoặc IaC location.
- Thay service owner hoặc on-call rotation.
- Thay support portal, vendor hoặc support plan.
- Thay identity provider hoặc access group.
- Đổi cluster, account, project, region hoặc environment.
- Thay runbook sau incident.
- Decommission service hoặc dependency.

### Quy trình cập nhật

1. Xác định link nào bị ảnh hưởng.
2. Xác định owner và người sử dụng.
3. Tạo link mới và kiểm tra quyền.
4. Xác minh nội dung đích và context.
5. Cập nhật canonical inventory.
6. Cập nhật alert, service catalog và tài liệu tham chiếu liên quan.
7. Đánh dấu link cũ deprecated hoặc redirect.
8. Kiểm tra các automation và bookmark hệ thống.
9. Ghi revision, change reference và thời điểm.
10. Thông báo cho đội trực nếu thay đổi ảnh hưởng incident workflow.

### Không xóa link cũ trước khi xác minh dependency

Một runbook có thể được tham chiếu từ nhiều alert hoặc service profile. Trước khi xóa, cần tìm các tham chiếu phụ thuộc trong phạm vi được phép và có kế hoạch chuyển đổi. Với worker vận hành, cần bảo đảm link mới đã được thử trước khi link cũ bị ngừng.

## 14. Tổ chức dự phòng khi nền tảng liên kết không khả dụng

Một số hệ thống quan sát, tài liệu hoặc identity có thể gặp sự cố cùng lúc với service. Cần có đường dự phòng đủ an toàn để người trực vẫn tìm được thông tin tối thiểu.

### Những thông tin tối thiểu cần truy cập

- Service name và criticality.
- Primary/secondary owner và escalation.
- Tóm tắt dependency quan trọng.
- Cách xác định environment và resource.
- Runbook cho failure mode chính.
- Cách truy cập telemetry hoặc archive dự phòng.
- Change/release hiện hành.
- Kênh điều phối incident.
- Hướng dẫn break-glass đã phê duyệt.

### Offline hoặc read-only copy

Có thể duy trì bản sao read-only của một số tài liệu thiết yếu ở vị trí độc lập, có kiểm soát truy cập và mã hóa phù hợp. Bản sao cần:

- Có owner và lịch đồng bộ.
- Ghi ngày cập nhật và revision.
- Không chứa secret hoặc dữ liệu không cần thiết.
- Có quy trình thu hồi khi hết mục đích.
- Được kiểm thử truy cập trong diễn tập.
- Có cảnh báo khi quá cũ.

Không nên biến offline copy thành nguồn cấu hình có thể chỉnh sửa và dùng trực tiếp trong production. Nó là phương án đọc dự phòng; mọi thay đổi vận hành vẫn cần quy trình và source of truth được xác định.

### Fallback contact

Nếu chat hoặc ticket system không hoạt động, cần biết kênh liên lạc thay thế theo incident policy. Ví dụ, phone bridge hoặc provider emergency line. Các thông tin này cần được kiểm tra định kỳ và chỉ chia sẻ với audience phù hợp.

## 15. Đưa link vào alert, runbook và service catalog

Giá trị lớn nhất của inventory là link xuất hiện đúng nơi người vận hành cần.

### Alert annotation

Một alert có thể chứa:

- Service landing page.
- Dashboard panel liên quan.
- Runbook theo alert rule.
- Owner/on-call route.
- Log query hoặc trace search.
- Change/deployment view.

Link nên được tạo từ label ổn định như service, environment, region và alert name. Tránh nối trực tiếp giá trị không được kiểm soát vào URL nếu có thể gây injection hoặc query sai.

### Runbook navigation

Runbook nên liên kết ngược tới:

- Dashboard.
- Log và trace.
- Config source.
- Deployment history.
- Dependency health.
- Support contact.
- Related procedures.

Khi một bước trong runbook yêu cầu kiểm tra cấu hình, link phải mở đúng nguồn và revision cần xem. Nếu có lệnh thay đổi, runbook cần mô tả precondition và authorization.

### Service catalog

Service catalog là điểm tra cứu tổng thể. Mỗi service entry nên có link đến:

- Owner và on-call.
- Architecture/dependency map.
- SLI/SLO và dashboard.
- Alert inventory.
- Runbooks.
- Config/repository.
- Release history.
- Support/escalation.
- ORR và risk record.

Catalog cần có schema hoặc template thống nhất để không phụ thuộc vào cách mỗi đội tự đặt tên.

## 16. Quy trình xây dựng và duy trì link inventory

Một quy trình có thể áp dụng:

1. **Chọn service scope.** Xác định service, environment, region và owner.
2. **Liệt kê câu hỏi vận hành.** Người trực cần xem gì, làm gì và liên hệ ai.
3. **Thu thập canonical references.** Lấy dashboard, logs, config, release, runbook và contact từ owner.
4. **Ghi metadata.** Type, purpose, scope, audience, owner, source of truth và review date.
5. **Kiểm tra context.** Xác nhận service/environment/time range hoặc revision.
6. **Kiểm tra quyền.** Thử với role đại diện và xác nhận deny ngoài scope.
7. **Liên kết vào entry point.** Service catalog, alert annotation và runbook.
8. **Kiểm tra fallback.** Xác định phương án khi link hoặc nền tảng chính lỗi.
9. **Thiết lập lịch review.** Chọn chu kỳ và trigger theo change.
10. **Theo dõi lỗi.** Link checker, owner và remediation SLA.
11. **Lưu evidence.** Kết quả semantic/access test, revision và approval.
12. **Đưa vào ORR.** Xác nhận người trực tìm được và dùng được link.

~~~mermaid
flowchart TD
    A["Chọn service và owner"] --> B["Xác định câu hỏi vận hành"]
    B --> C["Thu thập canonical links"]
    C --> D["Ghi scope, purpose, audience và metadata"]
    D --> E["Kiểm tra nội dung và context"]
    E --> F["Kiểm tra authorization"]
    F --> G["Gắn vào catalog, alert và runbook"]
    G --> H["Kiểm thử fallback"]
    H --> I["Theo dõi link, review và change"]
    I --> J["Lưu evidence cho ORR"]
~~~

## 17. Mẫu link inventory

Mẫu sau minh họa cách tổ chức các tham chiếu vận hành. URL và tên tài nguyên là placeholder, không phải địa chỉ thật của một nền tảng.

~~~yaml
operational_links:
  service: order-api
  environment: production
  owner_team: commerce-platform
  landing_page: "https://ops.example.invalid/services/order-api"

  links:
    - id: order-api-overview
      title: "Production overview dashboard"
      type: dashboard
      purpose: "Đánh giá sức khỏe tổng thể và tác động người dùng"
      target: "https://observe.example.invalid/d/order-api-overview"
      environment: production
      owner: commerce-platform
      audience:
        - oncall
        - service-owner
      source_of_truth: true
      access_method: sso
      last_verified: "YYYY-MM-DD"
      review_due: "YYYY-MM-DD"
      fallback: "read-only-ops-index"

    - id: order-api-error-logs
      title: "Production error logs"
      type: logs
      purpose: "Điều tra lỗi theo service, version và time range"
      target: "https://logs.example.invalid/search/order-api-errors"
      environment: production
      owner: commerce-platform
      audience:
        - oncall
        - security-responder
      access_method: sso-jit
      sensitivity: confidential
      last_verified: "YYYY-MM-DD"

    - id: order-api-runtime-config
      title: "Runtime configuration view"
      type: configuration
      purpose: "Đối chiếu desired state với actual state"
      target: "https://platform.example.invalid/apps/order-api/config"
      environment: production
      owner: platform-operations
      audience:
        - oncall
        - service-owner
      source_of_truth: false
      canonical_source: "https://scm.example.invalid/commerce/order-api-config"
      access_method: role-based
      last_verified: "YYYY-MM-DD"

    - id: order-api-runbook
      title: "Primary operations runbook"
      type: runbook
      purpose: "Chẩn đoán, mitigation và recovery"
      target: "https://docs.example.invalid/runbooks/order-api"
      owner: commerce-platform
      audience:
        - oncall
        - service-owner
      revision: "approved-revision"
      last_verified: "YYYY-MM-DD"

    - id: order-api-oncall
      title: "Primary on-call rotation"
      type: contact
      purpose: "Liên hệ người trực và escalation"
      target: "https://oncall.example.invalid/rotations/commerce-platform"
      owner: commerce-platform
      audience:
        - oncall
        - incident-commander
      last_verified: "YYYY-MM-DD"

  review:
    inventory_owner: commerce-platform
    review_interval_days: 90
    last_reviewed: "YYYY-MM-DD"
    next_review: "YYYY-MM-DD"
~~~

Các trường trong mẫu có thể được điều chỉnh theo service catalog hoặc công cụ quản lý tài liệu. Không ghi secret, token, private key hoặc thông tin cá nhân không cần thiết. Link example.invalid chỉ dùng minh họa; cần thay bằng canonical target đã được xác minh.

## 18. Ví dụ: người trực xử lý alert của Order API

Một alert báo p99 latency của Order API tăng cao. Người trực mở alert và thấy service landing page, dashboard, log query, runbook và on-call owner.

### Bước điều tra

1. Mở dashboard production overview và xác nhận region bị ảnh hưởng.
2. Mở SLI/SLO dashboard để xem success rate, p95/p99 và error budget.
3. Mở trace query theo service và khoảng thời gian alert.
4. Dùng log query có cùng time range để tìm lỗi và correlation ID.
5. Mở deployment history để xác định release hoặc config change gần thời điểm bắt đầu.
6. Mở configuration source để so sánh revision chuẩn với runtime state.
7. Nếu dependency database có dấu hiệu bão hòa, mở dashboard và runbook của database.
8. Liên hệ database on-call theo escalation path khi điều kiện được đáp ứng.
9. Ghi lại link và evidence trong incident record.

### Điều gì xảy ra khi một link hỏng?

Giả sử dashboard database đã được chuyển sang folder mới. Link cũ vẫn mở trang tổng quan nhưng không còn panel connection wait. Người trực có thể nhầm rằng database chưa có vấn đề.

Link inventory có owner và semantic validation sẽ phát hiện panel hoặc query không còn tồn tại. Fallback trỏ đến database service catalog và link dashboard mới. Owner cập nhật canonical link, kiểm thử bằng role on-call và cập nhật runbook liên quan. Alert annotation được đồng bộ để incident tiếp theo không lặp lại lỗi.

### Điều gì xảy ra khi thiếu quyền?

Người trực có thể mở dashboard nhưng không xem được raw logs. Inventory chỉ rõ log dataset thuộc confidential classification và cần JIT access. Runbook hướng dẫn tạo request với incident ID và approver. Sau khi quyền được cấp, query được audit và quyền tự hết hạn theo policy.

## 19. Đo chất lượng và vận hành link inventory

Link inventory cũng cần được quan sát như một tài sản vận hành. Không có chỉ số thì link hỏng có thể tồn tại đến khi xảy ra incident.

### Chỉ số có thể theo dõi

- Link availability rate.
- Semantic validation pass rate.
- Authorization test pass rate.
- Broken link count.
- Links overdue for review.
- Median age since last verification.
- Time to repair a broken critical link.
- Percentage of alerts with runbook and dashboard links.
- Percentage of services with primary and fallback contacts.
- Percentage of critical links accessible to on-call role.

Không nên chỉ tối ưu tỷ lệ URL trả HTTP 200. Semantic correctness và authorization mới cho biết link có dùng được hay không.

### Phân loại mức độ quan trọng

- **Critical:** service landing page, primary dashboard, incident runbook, on-call contact và dependency dashboard cho dịch vụ critical.
- **Important:** release history, configuration source, SLI/SLO và support portal.
- **Reference:** tài liệu nền, báo cáo lịch sử hoặc link ít dùng.

Link critical cần kiểm tra thường xuyên hơn và có fallback. Chu kỳ cụ thể tùy mức criticality, tốc độ thay đổi công cụ và lịch release.

### Owner và remediation

Khi link critical lỗi:

1. Tạo issue hoặc ticket cho owner.
2. Đánh giá ảnh hưởng đến incident response.
3. Cung cấp fallback tạm thời đã xác minh.
4. Sửa canonical link và các tham chiếu liên quan.
5. Kiểm tra quyền và semantic context.
6. Đóng issue sau khi người dùng đại diện xác nhận.
7. Ghi nguyên nhân nếu lỗi do quy trình thay đổi hoặc thiếu ownership.

## 20. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận người trực có thể tìm được và sử dụng các tài nguyên thiết yếu mà không phụ thuộc vào bookmark cá nhân hoặc một thành viên duy nhất.

Các câu hỏi cần trả lời:

- Service có một landing page hoặc inventory canonical không?
- Dashboard, log, trace, config, release và runbook có đúng service/environment không?
- Mỗi link có purpose, owner, audience và source-of-truth status không?
- Link có gắn với revision hoặc release bất biến khi cần làm evidence không?
- Người trực có thể mở bằng role dự kiến không?
- Raw data, secret và restricted evidence có được bảo vệ không?
- Alert có link đến dashboard và runbook phù hợp không?
- Runbook có link tới config, telemetry và escalation không?
- Contact và on-call rotation đã được xác minh gần đây chưa?
- Có fallback khi documentation, observability hoặc identity platform không khả dụng không?
- Link checker có kiểm tra semantic và authorization không?
- Link critical có owner, review date và remediation path không?
- Thay đổi dashboard, repository, team hoặc vendor có trigger cập nhật inventory không?
- Có evidence của kiểm thử link trong diễn tập hoặc ORR không?

Có thể dùng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến operational links |
|---|---|
| **Ready** | Link critical đúng, có owner, quyền hợp lệ, context chính xác và fallback đã kiểm tra |
| **Ready with actions** | Còn link ít quan trọng hoặc fallback chưa hoàn chỉnh, có owner, thời hạn và biện pháp bù |
| **Not ready** | Người trực không tìm được dashboard/runbook/owner thiết yếu hoặc link dẫn sai môi trường, sai cấu hình hay lộ dữ liệu |

Một service không cần có hàng trăm link để được xem là sẵn sàng. Cần có đúng các tham chiếu giúp người trực hiểu tác động, điều tra, hành động và escalation an toàn.

## 21. Những sai lầm thường gặp

**Chỉ lưu URL mà không có owner.** Khi link hỏng không ai chịu trách nhiệm. Cần owner và ngày review.

**Dùng bookmark cá nhân làm nguồn chuẩn.** Bookmark có thể mất khi người trực nghỉ hoặc thay máy. Cần service catalog hoặc landing page chung.

**Không ghi environment.** Link có thể mở staging trong lúc incident production. Cần scope rõ ràng và kiểm tra context.

**Chỉ kiểm tra HTTP status.** Trang có thể mở nhưng dữ liệu rỗng hoặc sai service. Cần semantic validation.

**Dùng link động làm evidence lịch sử.** Trang latest có thể thay đổi sau release khác. Cần revision, digest hoặc record bất biến.

**Nhúng token vào URL.** URL có thể xuất hiện trong history, referrer hoặc log. Cần SSO và access control.

**Cấp quyền rộng để ai cũng mở được link.** Điều này làm lộ raw logs hoặc cấu hình. Cần audience và JIT access.

**Ghi tên người thay vì rotation.** Người đó có thể đổi đội hoặc nghỉ. Cần directory/on-call rotation và backup contact.

**Không cập nhật link sau change.** Dashboard, repo và runbook có thể bị di chuyển. Cần trigger trong change process.

**Không có fallback khi nền tảng chính lỗi.** Người trực có thể mất cả telemetry lẫn runbook. Cần phương án dự phòng được kiểm thử.

**Không kiểm tra quyền của role on-call.** Link có thể hoạt động với tác giả nhưng không mở được cho người trực. Cần test bằng role đại diện.

**Không dọn link deprecated.** Người vận hành có thể mở nhầm tài liệu cũ. Cần lifecycle, redirect và ngày ngừng.

## Kết luận

Giữ liên kết tới dashboard, log, cấu hình và đầu mối hỗ trợ là một phần của năng lực vận hành, không chỉ là công việc biên tập tài liệu. Mỗi link cần có mục đích, service/environment scope, owner, audience, nguồn chuẩn, revision hoặc trạng thái, ngày xác minh và fallback phù hợp.

Một inventory có giá trị khi người trực có thể đi từ alert đến dashboard, log/trace, cấu hình, release, runbook và người hỗ trợ bằng quyền hợp lệ; nội dung đích đúng và đủ mới; các link critical được kiểm tra cả availability, semantics và authorization. Việc tích hợp inventory vào service catalog, alert, runbook và change process giúp ORR xác nhận rằng đội có thể tìm đúng thông tin và đầu mối để vận hành, điều tra và phục hồi dịch vụ an toàn.

