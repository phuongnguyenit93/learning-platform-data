# Giữ phạm vi quản lý sự cố tách rõ với thiết kế hạ tầng chuyên sâu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích của Incident Management và phân biệt nó với hoạt động thiết kế, tái cấu trúc hoặc tối ưu hạ tầng dài hạn.
- Giữ trọng tâm incident ở tác động dịch vụ, phạm vi ảnh hưởng, tốc độ giảm thiểu rủi ro, quyết định có thẩm quyền và xác nhận phục hồi.
- Nhận biết khi nào cần Infrastructure/Platform/Network/Database/Security SME tham gia và cách đặt câu hỏi để nhận được bằng chứng, lựa chọn và rủi ro có thể quyết định.
- Phân biệt triage, containment, mitigation, workaround, recovery, permanent remediation và architecture change.
- Giao quyền rõ giữa Incident Commander (IC), service owner, technical lead, infrastructure specialist, change authority và người phê duyệt thiết kế.
- Đánh giá thay đổi theo mức khẩn cấp, phạm vi, khả năng đảo ngược, blast radius, rủi ro dữ liệu/bảo mật và tính bền vững.
- Tránh biến incident bridge thành buổi thiết kế kiến trúc, tranh luận công nghệ hoặc thực hiện refactor không cần thiết.
- Chuyển câu hỏi thiết kế chưa cấp bách thành action item có owner, deadline, decision forum và tiêu chí kiểm chứng.
- Truyền thông cho stakeholder bằng tác động và trạng thái đã xác minh, không buộc họ hiểu chi tiết topology.
- Đóng incident khi dịch vụ đáp ứng tiêu chí phục hồi; theo dõi remediation và design improvement qua quy trình riêng.
- Viết runbook, postmortem và bài diễn tập giúp nhóm ứng phó nhất quán mà vẫn giữ quyền sở hữu kiến trúc đúng chỗ.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài này làm rõ ranh giới công việc để incident response có thể huy động chuyên gia hạ tầng mà không biến mỗi sự cố thành một dự án thiết kế hạ tầng.

> **Nguyên tắc:** Incident Management điều phối quyết định để giảm tác động và khôi phục dịch vụ. Infrastructure Design xác định cấu trúc kỹ thuật bền vững và các trade-off dài hạn. Hai hoạt động cần phối hợp chặt chẽ, nhưng có mục tiêu, thẩm quyền, bằng chứng và nhịp làm việc khác nhau. IC chịu trách nhiệm điều phối incident; chuyên gia/owner chịu trách nhiệm chuyên môn và quyết định thiết kế theo authority đã định.

## 1. Vì sao cần giữ ranh giới phạm vi?

Trong một incident, đội có thể phát hiện vấn đề liên quan tới load balancer, network route, database topology, autoscaling, DNS, storage hoặc service mesh. Những thành phần đó cần chuyên gia hạ tầng, nhưng không có nghĩa toàn bộ cuộc họp phải chuyển thành phiên thiết kế kiến trúc.

Nếu không giữ ranh giới, incident thường gặp các vấn đề:

- Nhóm dành quá nhiều thời gian tranh luận giải pháp dài hạn trong khi user vẫn bị ảnh hưởng.
- IC bị kéo vào quyết định thiết kế vượt thẩm quyền.
- Nhiều người cùng thay đổi production mà không có owner hoặc change record rõ.
- Mitigation bị trì hoãn vì nhóm muốn hiểu toàn bộ kiến trúc trước khi hành động.
- Một giải pháp tạm thời bị hiểu nhầm là thiết kế đích.
- Permanent remediation được thực hiện vội trong điều kiện thiếu dữ liệu.
- Stakeholder nhận nhiều chi tiết kỹ thuật nhưng không biết dịch vụ đã phục hồi hay chưa.
- Postmortem bị biến thành review kiến trúc quá rộng, không có action ưu tiên.

Ranh giới rõ giúp incident tập trung vào điều cần quyết định ngay, đồng thời bảo đảm vấn đề thiết kế được chuyển tiếp đúng người và đúng quy trình.

## 2. Incident Management và Infrastructure Design là hai hoạt động gì?

### 2.1. Incident Management

Incident Management là năng lực tổ chức phản ứng có điều phối trước một sự kiện làm suy giảm hoặc đe dọa dịch vụ. Các hoạt động chính:

- Phát hiện và xác nhận sự cố.
- Đánh giá tác động, phạm vi, mức độ nghiêm trọng và xu hướng.
- Kích hoạt Incident Command và phân công workstream.
- Thu thập bằng chứng, lập giả thuyết và điều tra có time-box.
- Chọn containment/mitigation theo authority và risk.
- Truyền thông theo nhịp và mức chắc chắn.
- Xác nhận recovery theo tiêu chí dịch vụ/dữ liệu.
- Handover, đóng incident và tổ chức postmortem.
- Theo dõi corrective action và diễn tập lại.

Mục tiêu là giảm thiểu thiệt hại, đưa dịch vụ về trạng thái chấp nhận được và giữ cho các quyết định trong incident có owner, evidence và accountability.

### 2.2. Infrastructure Design

Infrastructure Design là hoạt động xác định hoặc thay đổi cấu trúc hạ tầng để đáp ứng yêu cầu về availability, performance, security, cost, scalability, operability và compliance. Có thể bao gồm:

- Network topology, segmentation, routing và connectivity.
- Compute, cluster, autoscaling và placement.
- Storage, database topology, replication và backup architecture.
- Load balancing, DNS, traffic management và edge.
- Identity, secrets, key management và trust boundaries.
- Observability architecture và telemetry pipeline.
- Capacity model, failure domains, redundancy và disaster recovery.
- Platform standards, infrastructure as code và service interfaces.

Thiết kế cần có requirements, alternatives, trade-off, review, approval, implementation plan và validation. Đây là công việc có thời gian và thẩm quyền riêng; không mặc định được hoàn tất trong incident bridge.

### 2.3. Bảng phân biệt

| Khía cạnh | Incident Management | Infrastructure Design |
| --- | --- | --- |
| Mục tiêu | Giảm tác động và khôi phục dịch vụ | Tạo cấu trúc kỹ thuật phù hợp dài hạn |
| Câu hỏi chính | Ai bị ảnh hưởng, cần làm gì ngay, phục hồi khi nào? | Thiết kế nào đáp ứng yêu cầu và trade-off nào được chấp nhận? |
| Thời gian | Phút/giờ, đôi khi nhiều ngày | Ngày/tuần/tháng tùy thay đổi |
| Điều phối | IC và incident workstream owners | Architect/engineering owner và design authority |
| Bằng chứng | SLI, logs, traces, user reports, runtime state | Requirements, capacity model, threat model, design analysis |
| Quyết định | Severity, containment, mitigation, recovery | Topology, interface, platform standard, long-term pattern |
| Thay đổi | Thường hẹp, khẩn cấp, có guardrail | Có design review, plan, test và rollout |
| Kết quả | Mitigated/recovered/closed, actions mở | Design decision và implementation được phê duyệt |

Không có nghĩa hai nhóm tách biệt. Infrastructure SME có thể tham gia incident; IC có thể điều phối một thay đổi hạ tầng khẩn cấp. Ranh giới nằm ở **mục đích, thẩm quyền và cách kiểm soát thay đổi**, không nằm ở tên đội.

## 3. Phạm vi sự cố và phạm vi thiết kế

### 3.1. Việc thuộc phạm vi incident

- Xác định endpoint/service nào lỗi và nhóm người dùng nào bị ảnh hưởng.
- Xác minh một deployment, route, certificate hoặc node pool vừa thay đổi.
- Dừng rollout đang mở rộng lỗi.
- Chuyển traffic theo cơ chế đã được thiết kế và phê duyệt.
- Scale một workload trong giới hạn đã biết.
- Tắt một tính năng bằng feature flag có owner.
- Khôi phục một instance hoặc failover theo runbook đã kiểm chứng.
- Tạm thời chuyển service sang read-only hoặc degraded mode theo policy.
- Khôi phục credential/certificate qua quy trình khẩn cấp đã duyệt.
- Xác minh business transaction và data integrity sau mitigation.

### 3.2. Việc thường thuộc phạm vi design/engineering follow-up

- Thiết kế lại network segmentation hoặc routing model.
- Thay đổi database engine, sharding strategy hoặc consistency model.
- Chuyển từ single-region sang multi-region architecture.
- Thay service mesh, ingress platform hoặc global traffic manager.
- Tái cấu trúc toàn bộ CI/CD, observability hoặc identity platform.
- Thay đổi security trust model hoặc key hierarchy.
- Thiết kế lại capacity strategy, tenancy model hoặc service boundaries.
- Refactor hàng loạt service để giảm coupling.
- Thay đổi chuẩn platform hoặc cách quản lý infrastructure as code.

### 3.3. Việc có thể nằm ở cả hai phạm vi

Một thay đổi như điều chỉnh load balancer, database failover hoặc route có thể là mitigation nếu nó dùng cơ chế đã được thiết kế và nằm trong quyền vận hành. Cùng thay đổi đó có thể trở thành design work nếu cần thay topology, semantics, trust boundary hoặc contract dài hạn.

Hãy hỏi:

1. Mục tiêu là giảm tác động hiện tại hay thay đổi cấu trúc lâu dài?
2. Cơ chế này đã tồn tại trong runbook/standard và đã được kiểm chứng chưa?
3. Người thực hiện có quyền vận hành thay đổi này không?
4. Có thể giới hạn phạm vi và đảo ngược an toàn không?
5. Có ảnh hưởng dữ liệu, security boundary, tenant khác hoặc failure domain khác không?
6. Nếu không làm ngay, user impact hoặc recovery risk tăng thế nào?

## 4. Vòng đời incident và vòng đời design

~~~mermaid
flowchart TD
    A["Detect and validate"] --> B["Assess impact and severity"]
    B --> C["Incident Command and workstreams"]
    C --> D["Triage with evidence"]
    D --> E["Contain / mitigate"]
    E --> F["Verify service and data recovery"]
    F --> G["Handover and close incident"]
    G --> H["Postmortem and corrective actions"]
    H --> I["Design question / engineering backlog"]
    I --> J["Requirements and alternatives"]
    J --> K["Design review and approval"]
    K --> L["Implementation and staged rollout"]
    L --> M["Validation and operational readiness"]
~~~

Incident lifecycle có thể mở action sang design lifecycle. Không cần chờ design hoàn tất mới đóng incident nếu dịch vụ đã phục hồi và các rủi ro còn lại có owner/mitigation rõ. Ngược lại, đóng incident không đồng nghĩa design debt đã được giải quyết.

### 4.1. Hai đồng hồ khác nhau

- **Incident clock:** bắt đầu khi có tác động hoặc tín hiệu cần xử lý; đo thời gian phát hiện, ACK, mitigation, recovery và communication.
- **Engineering/design clock:** bắt đầu khi có vấn đề cần phân tích và thay đổi bền vững; đo thời gian discovery, review, implementation, rollout và verification.

Không kéo dài incident mở chỉ để chờ một design proposal nhiều tuần. Cũng không đóng action remediation chỉ vì incident ticket đã đóng.

## 5. Ai chịu trách nhiệm điều gì?

### 5.1. Incident Commander

IC:

- Xác định severity theo impact và policy.
- Kích hoạt vai trò, phân công owner và giữ nhịp cập nhật.
- Xác định quyết định nào cần authority.
- Quản lý decision log, risks, dependencies và stop conditions.
- Đảm bảo technical investigation có time-box và câu hỏi rõ.
- Điều phối mitigation/recovery, không tự giả định chuyên môn.
- Chuyển design questions sang đúng owner/forum.
- Xác nhận recovery evidence và tổ chức handover.

IC không cần là architect giỏi nhất của hệ thống. IC cần làm rõ ai có chuyên môn, ai có quyền quyết định và bằng chứng nào đủ để tiếp tục.

### 5.2. Service owner

Service owner:

- Mô tả business journey và tác động.
- Định nghĩa degraded mode và recovery acceptance.
- Xác nhận ứng dụng, data contract và dependency behavior.
- Chấp nhận rủi ro nghiệp vụ trong phạm vi quyền hạn.
- Chịu trách nhiệm theo dõi action cải thiện service.

### 5.3. Infrastructure/Platform SME

SME:

- Giải thích hành vi hiện tại và failure domain liên quan.
- Thu thập bằng chứng kỹ thuật có thể kiểm chứng.
- Đưa ra lựa chọn mitigation đã biết, rủi ro và điều kiện.
- Nêu giới hạn của telemetry và điều chưa biết.
- Xác định thay đổi nào nằm trong runbook và thay đổi nào cần design/change review.
- Chuyển đề xuất lâu dài tới owner/design authority.

SME không nên tự mở rộng phạm vi thay đổi chỉ vì đang có quyền truy cập production.

### 5.4. Technical lead

Technical lead điều phối điều tra kỹ thuật của incident hoặc một workstream. Vai trò này có thể là platform, application, database hoặc network lead. Technical lead chịu trách nhiệm tổng hợp giả thuyết, bằng chứng và lựa chọn kỹ thuật; IC chịu trách nhiệm điều phối incident tổng thể.

### 5.5. Design authority / architect

Design authority:

- Xem xét các thay đổi ảnh hưởng kiến trúc hoặc standard.
- Đánh giá alternatives, trade-offs, compatibility và lifecycle.
- Phê duyệt design decision theo governance.
- Xác định migration/rollout plan và operational ownership.

Architect có thể tư vấn trong incident nhưng không phải lúc nào cũng cần tham gia bridge liên tục. Có thể tham gia một checkpoint có câu hỏi và deliverable cụ thể.

### 5.6. Change authority và operator

- Change authority phê duyệt thay đổi theo policy.
- Operator thực hiện thay đổi đã được duyệt.
- Observer/reviewer xác nhận đúng scope, context và kết quả.
- Scribe ghi action, approval, command/change ID và evidence.

Không đồng nhất người đề xuất, phê duyệt, thực hiện và xác minh nếu policy yêu cầu tách biệt.

## 6. Severity dựa trên tác động, không dựa vào độ phức tạp kỹ thuật

Một vấn đề hạ tầng rất phức tạp có thể chưa gây customer impact. Một lỗi đơn giản ở DNS, certificate hoặc config có thể gây outage diện rộng.

Đánh giá severity dựa trên:

- Số lượng user/tenant/region và business capability bị ảnh hưởng.
- Mức độ mất chức năng, dữ liệu hoặc security.
- Tốc độ lan rộng và khả năng tăng blast radius.
- Thời gian khôi phục ước tính và mức độ bất định.
- RTO/SLO/error budget và nghĩa vụ compliance.
- Khả năng phát hiện, rollback, failover và phục hồi.
- Rủi ro nếu không có người có thẩm quyền xử lý.

Không nâng severity chỉ vì cần một architect cấp cao. Không hạ severity chỉ vì root cause có vẻ là một dòng config.

## 7. Cách đặt câu hỏi cho Infrastructure SME

IC nên yêu cầu đầu ra có thể quyết định, không yêu cầu một bài giảng kiến trúc giữa incident.

### 7.1. Câu hỏi tốt

- Thành phần nào đang lỗi và bằng chứng trực tiếp là gì?
- Phạm vi ảnh hưởng: service, region, AZ, tenant hay node nào?
- Điều gì đã thay đổi gần thời điểm bắt đầu?
- Có thể dừng rollout hoặc quay về trạng thái trước bằng cơ chế đã kiểm chứng không?
- Mitigation nhanh nhất trong phạm vi runbook là gì?
- Blast radius, side effect và stop condition của phương án đó?
- Thay đổi này có reversible không, và rollback cụ thể thế nào?
- Có nguy cơ data loss, split-brain, security exposure hoặc impact tenant khác không?
- Cần ai phê duyệt trước khi thực hiện?
- Điều gì còn unknown và phép thử tiếp theo mất bao lâu?

### 7.2. Câu hỏi không giúp ra quyết định ngay

- “Chúng ta nên viết lại platform như thế nào?”
- “Tại sao từ đầu lại chọn công nghệ này?”
- “Có nên chuyển toàn bộ sang một cloud khác?”
- “Hãy giải thích toàn bộ network architecture.”
- “Thiết kế nào là hoàn hảo cho năm năm tới?”

Các câu hỏi này có thể hợp lý trong design review hoặc postmortem follow-up, nhưng thường không giúp giảm tác động trong vài phút tiếp theo.

### 7.3. Mẫu yêu cầu SME

> **Workstream:** Network/Platform  
> **Impact:** 35% request ở Region A timeout; Region B hiện chưa có traffic.  
> **Question:** Có thể chuyển 10% traffic sang B bằng global LB policy hiện hữu không?  
> **Evidence needed:** Target health, egress path, certificate, dependency reachability và capacity.  
> **Risk requested:** Asymmetric routing, downstream rate limit, connection drain.  
> **Decision owner:** IC + change authority; service owner xác nhận business gate.  
> **Time-box:** Báo trạng thái và unknowns trong 10 phút.  
> **Output:** READY / NOT READY / UNKNOWN, evidence, owner và next test.

## 8. Triage không phải design discovery

Triage tìm hiểu đủ để xác định tác động, giả thuyết và hành động kế tiếp. Nó không yêu cầu hoàn thành sơ đồ kiến trúc hoặc đánh giá mọi lựa chọn công nghệ.

### 8.1. Trình tự triage

1. Xác nhận user impact bằng SLI/synthetic/client evidence.
2. Xác định service, region, tenant và dependency có liên quan.
3. Kiểm tra timeline, deployment và change gần đây.
4. Xác định data/security risk.
5. Tạo một số giả thuyết phân biệt được.
6. Chọn phép thử an toàn và time-box.
7. Xác định mitigation có thể thực hiện theo authority.
8. Ghi unknowns và escalations.

### 8.2. Mẫu giả thuyết

| Giả thuyết | Evidence ủng hộ | Evidence phản bác | Phép thử tiếp | Owner |
| --- | --- | --- | --- | --- |
| Deployment mới gây 5xx | Error tăng ngay sau rollout | Một region chưa nhận release cũng lỗi | So revision/traffic cohort | App |
| Load balancer target unhealthy | Target health giảm | Backend direct probe cũng fail | Kiểm tra network path và app | Network |
| Database connection saturation | Pool wait và DB connections tăng | DB query latency bình thường | So pool, retries, downstream | Data |
| Shared identity provider lỗi | Token refresh fail nhiều service | Workload có cached token vẫn tốt | Kiểm tra IdP từ vantage độc lập | Identity |
| Telemetry stale | Dashboard không cập nhật | External synthetic cũng lỗi | So nguồn độc lập | Observability |

Không đưa giả thuyết thành root cause trước khi có bằng chứng đủ mạnh.

## 9. Phân biệt containment, mitigation, workaround và remediation

| Hoạt động | Mục tiêu | Ví dụ | Có phải giải pháp lâu dài? |
| --- | --- | --- | --- |
| **Containment** | Ngăn tình hình xấu thêm | Dừng rollout, cô lập runner, chặn traffic lỗi | Không nhất thiết |
| **Mitigation** | Giảm tác động hiện tại | Shift traffic, scale theo runbook, disable feature | Không nhất thiết |
| **Workaround** | Duy trì chức năng tạm thời | Read-only mode, dùng endpoint dự phòng | Thường không |
| **Recovery** | Đạt tiêu chí dịch vụ trở lại | Transaction thành công, error rate ổn định | Có thể |
| **Permanent remediation** | Loại bỏ nguyên nhân hoặc giảm xác suất tái diễn | Sửa retry policy, thay design, bổ sung redundancy | Thường có |
| **Architecture improvement** | Cải thiện cấu trúc dài hạn | Tách failure domain, đổi topology | Có |

Một mitigation tốt có thể không phải thiết kế tốt về lâu dài. Điều quan trọng là hiểu rõ tính tạm thời, rủi ro, owner và điều kiện gỡ bỏ.

## 10. Đánh giá thay đổi theo mức độ rủi ro

### 10.1. Các chiều đánh giá

- **Urgency:** nếu không làm ngay, impact có tiếp tục tăng không?
- **Scope:** ảnh hưởng một instance, service, tenant, region hay shared platform?
- **Reversibility:** có thể quay lại trạng thái trước một cách đáng tin?
- **Blast radius:** có thể làm hỏng các service không liên quan?
- **Data integrity:** có thể mất, nhân đôi hoặc làm sai dữ liệu?
- **Security:** có mở quyền, giảm isolation hoặc lộ secret?
- **Observability:** có đủ telemetry để biết thay đổi có hiệu quả?
- **Authority:** ai có quyền chấp thuận?
- **Operational readiness:** operator có runbook, access và kỹ năng phù hợp?

### 10.2. Phân nhóm quyết định

| Nhóm | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Routine operational action | Retry một job idempotent theo runbook | Owner, scope, evidence |
| Reversible mitigation | Dừng rollout, chuyển traffic theo policy | IC/change authority, canary, rollback |
| Emergency change | Thay config/route/scale ngoài lịch | Emergency approval, operator, observer, audit |
| Architecture-affecting change | Đổi topology, trust boundary, database semantics | Design authority, risk review, migration plan |
| Security-sensitive action | Revoke credential, thay key, cô lập workload | Security authority và evidence preservation |

Tên nhóm có thể khác theo tổ chức; dùng policy nội bộ làm chuẩn.

## 11. Khi nào một mitigation vượt thành thiết kế hạ tầng?

Một thay đổi cần được xem là design work hoặc escalated design decision nếu nó:

- Thay đổi topology hoặc failure domain.
- Thay đổi network/security segmentation hoặc trust boundary.
- Thay đổi data consistency, replication hoặc writer semantics.
- Thay đổi public API, service contract hoặc dependency ownership.
- Thay đổi capacity strategy hoặc multi-region operating model.
- Thay đổi shared platform ảnh hưởng nhiều team.
- Tạo credential, exception hoặc access path lâu dài.
- Không có rollback rõ hoặc tạo state không được quản lý.
- Cần thay đổi standard, compliance control hoặc architecture decision record.

### 11.1. Ví dụ

| Ý định trong incident | Có thể là mitigation | Cần design review khi |
| --- | --- | --- |
| Chuyển traffic sang region B | Dùng failover policy đã diễn tập | Thay global topology hoặc data ownership |
| Scale worker | Tăng replica trong quota/runbook | Đổi sizing/capacity model dài hạn |
| Chặn một route lỗi | Dùng rule đã có và có expiry | Thiết kế lại segmentation/routing |
| Tăng timeout tạm thời | Thay theo guardrail và thời hạn | Đổi timeout contract xuyên nhiều service |
| Chuyển DB writer | Theo database DR runbook | Thay replication/consistency topology |
| Rotate secret | Theo credential rotation playbook | Thay identity/trust architecture |
| Tắt feature | Feature flag có owner | Loại bỏ hoặc thiết kế lại feature/service |
| Thêm node pool tạm | Dùng template/standard đã duyệt | Thay cluster topology hoặc platform standard |

## 12. Emergency change không phải quyền thiết kế tùy ý

Incident có thể cần thay đổi production khẩn cấp. Emergency change cần:

- Business/technical rationale và evidence.
- Authority/approver theo policy.
- Người thực hiện được chỉ định.
- Observer/reviewer nếu khả thi.
- Scope nhỏ nhất đủ giảm impact.
- Baseline và success criteria.
- Stop condition.
- Rollback hoặc forward-recovery plan.
- Audit record và post-change validation.
- Expiry/review nếu thay đổi tạm thời.

Không sử dụng emergency change để né design review cho một thay đổi dài hạn có thể chờ sau incident.

### 12.1. Temporary exception

Nếu cần tạm thời nới một giới hạn:

- Ghi control nào được nới và vì sao.
- Xác định scope, principal, service và thời hạn.
- Chỉ định owner chịu trách nhiệm khôi phục policy.
- Bật audit/monitoring bù.
- Có approval của security/change authority.
- Đặt expiry hoặc review time rõ.
- Kiểm tra việc gỡ exception sau recovery.

## 13. Deployment freeze và change freeze

Freeze có thể cần khi:

- Production đang ổn định nhưng khả năng đánh giá deployment không đáng tin.
- Một rollout có thể đang gây lỗi.
- Hệ thống approval/audit không khả dụng.
- Có nghi ngờ artifact/runner/credential compromise.
- Nhiều thay đổi đồng thời làm khó xác định nguyên nhân.

Freeze phải có scope, owner, thời điểm review, loại change được phép và điều kiện gỡ. Freeze không ngăn mitigation hoặc security response đã được authority phê duyệt.

## 14. Time-box investigation và design discussion

Trong incident, mọi investigation cần một câu hỏi, owner và mốc báo cáo. Nếu sau time-box chưa có câu trả lời, báo UNKNOWN và chọn bước tiếp theo.

### 14.1. Mẫu time-box

| Work item | Câu hỏi | Time-box gợi ý | Kết quả |
| --- | --- | --- | --- |
| Network path | Target có thể nhận traffic không? | 10 phút | READY/NOT READY + evidence |
| Database | Writer nào đang authoritative? | Theo độ phức tạp, checkpoint rõ | Writer/recovery point/unknown |
| Deployment | Release nào đang chạy? | 5–10 phút | SHA/digest/runtime state |
| Capacity | Target chịu được canary không? | 10 phút | Headroom và stop threshold |
| Design concern | Có cần thay topology ngay? | Một checkpoint ngắn | Urgent risk hay follow-up |

Không ép mọi vấn đề có cùng time-box. Data integrity và security có thể cần nhiều bằng chứng hơn một health check.

### 14.2. Parking lot cho design questions

Đặt một mục riêng trong decision log:

- Câu hỏi thiết kế.
- Incident impact liên quan.
- Bằng chứng hiện có.
- Rủi ro nếu chưa giải quyết.
- Design owner.
- Forum/review cần tham gia.
- Deadline hoặc trigger.
- Tạm thời mitigation và expiry.

Điều này giúp cuộc họp không lặp lại cùng tranh luận nhưng vẫn giữ được vấn đề.

## 15. Khi nào phải gọi Infrastructure/Architecture SME?

Gọi SME khi:

- Phạm vi ảnh hưởng vượt một service hoặc có shared platform.
- Có nguy cơ data loss, split-brain hoặc consistency failure.
- Mitigation cần network, routing, storage, database hoặc identity change.
- Cần hiểu failure domain hoặc shared dependency.
- Production state không rõ sau deployment/provider operation.
- Có security boundary hoặc privilege change.
- Không có runbook/mitigation đã kiểm chứng.
- Một thay đổi có blast radius lớn hoặc khó đảo ngược.
- Root cause nằm ngoài năng lực/authority của responder hiện tại.

Không cần gọi architect cho mọi lỗi đơn giản. Nhưng nếu có câu hỏi design ảnh hưởng safety, escalate sớm tới owner phù hợp.

## 16. Khi nào nên chuyển design work ra khỏi incident bridge?

Chuyển sang design follow-up khi:

- Dịch vụ đã mitigated/recovered và impact không còn tăng.
- Câu hỏi liên quan topology hoặc standard dài hạn.
- Không cần quyết định trong thời gian incident.
- Cần phân tích alternatives, capacity model, threat model hoặc migration.
- Cần nhiều team review và có thể lên lịch.
- Thay đổi cần rollout qua nhiều release.
- Không có bằng chứng rằng làm ngay sẽ cải thiện recovery.

Có thể giữ một SME ở bridge trong khi architect/engineer khác thực hiện design follow-up. Không để design discussion chiếm toàn bộ kênh điều phối.

## 17. Service map cho incident và architecture diagram cho design

### 17.1. Service map vận hành

Một service map phục vụ incident nên trả lời nhanh:

- User journey nào bị ảnh hưởng?
- Service nào phụ thuộc service nào?
- Owner/on-call của từng dependency?
- Endpoint, region và failure domain?
- Có health check/synthetic nào?
- Runbook và mitigation đã được phê duyệt?
- Dữ liệu nào có thể mất hoặc không nhất quán?

Không cần thể hiện mọi subnet, route table, instance type hoặc low-level protocol để IC xác định owner.

### 17.2. Architecture diagram

Architecture diagram phục vụ thiết kế có thể cần:

- Network boundaries, trust zones và routing.
- Data flow, consistency và replication.
- Capacity, scaling và failure domains.
- Control plane/data plane và control ownership.
- Security controls, keys, identity và threat boundaries.
- Interfaces, protocols và deployment topology.

Hai loại tài liệu bổ sung nhau. Service map giúp điều phối incident; architecture diagram giúp SME phân tích sâu. Cả hai phải có owner và ngày cập nhật.

## 18. Evidence trước opinion

Khi một chuyên gia nói “network là nguyên nhân”, IC cần hỏi bằng chứng:

- Request/flow nào thất bại?
- Source/destination, port, region và thời điểm?
- Có packet/flow log, route status hoặc synthetic evidence?
- Phạm vi nào bị ảnh hưởng và phạm vi nào không?
- Có thay đổi gần thời điểm incident?
- Phép thử nào phân biệt network với application/identity?
- Mức độ chắc chắn và giới hạn quan sát?

Một ý kiến chuyên gia là input quan trọng, nhưng decision log cần evidence hoặc ghi rõ đây là giả thuyết.

### 18.1. Trạng thái evidence

- **Confirmed:** có phép đo trực tiếp hoặc nhiều nguồn độc lập nhất quán.
- **Likely:** bằng chứng mạnh nhưng chưa loại trừ mọi giả thuyết.
- **Possible:** phù hợp dữ kiện nhưng còn nhiều giải thích khác.
- **Unknown:** không đủ dữ liệu hoặc telemetry không khả dụng.
- **Disconfirmed:** phép thử đáng tin cậy phản bác giả thuyết trong phạm vi đã kiểm tra.

Không viết “root cause confirmed” khi mới thấy correlation.

## 19. Truyền thông: tác động trước, kiến trúc sau

Stakeholder thường cần biết:

- Dịch vụ nào bị ảnh hưởng?
- Ai bị ảnh hưởng và mức độ ra sao?
- Đã làm gì để giảm tác động?
- Dịch vụ đã phục hồi ở phạm vi nào?
- Có rủi ro dữ liệu/security không?
- Việc tiếp theo và mốc cập nhật là gì?

Không yêu cầu khách hàng hoặc lãnh đạo hiểu chi tiết BGP, quorum, CNI, service mesh hoặc IaC state. Nếu chi tiết kỹ thuật cần thiết, giải thích ý nghĩa đối với dịch vụ.

### 19.1. Mẫu cập nhật

> **[INC-EXAMPLE-1010 | API production | 10:30 ICT]** Một phần request API tại Region A đang timeout. Các phép đo độc lập cho thấy lỗi tập trung ở đường kết nối tới một dependency nền tảng; nhóm Network và Platform đang xác minh phạm vi. Đội đã dừng rollout liên quan và chuyển một phần traffic theo cơ chế dự phòng đã được phê duyệt. Tỷ lệ lỗi đang giảm, nhưng chúng tôi chưa xác nhận toàn bộ giao dịch đã phục hồi. Cập nhật tiếp theo lúc 10:45 ICT.

Mẫu này mô tả impact, evidence, mitigation và trạng thái. Không đưa design proposal chưa được duyệt vào status update.

## 20. Handover giữ ranh giới và ownership

Khi chuyển ca, ghi rõ:

- IC hiện tại/tiếp theo và ACK.
- Service impact và recovery state.
- Mitigation đang hoạt động, expiry và owner.
- Technical workstream owners và unknowns.
- Change đang chạy, operator, approval và rollback.
- Design questions đã chuyển, design owner và review forum.
- Action nào thuộc incident follow-up, action nào thuộc engineering roadmap.
- Stop conditions và next update.
- Tài liệu/evidence cần read-back.

Người nhận ca không nên tự mở rộng một mitigation tạm thành permanent architecture change chỉ vì context cũ không được truyền đầy đủ.

## 21. Tiêu chí recovery và đóng incident

Đóng incident khi tiêu chí recovery theo service policy đạt, ví dụ:

- Critical user journeys thành công.
- Error rate/latency trở lại ngưỡng chấp nhận.
- Data integrity, queue và transaction được xác minh.
- Không còn rollout/operation nguy hiểm đang chạy không rõ trạng thái.
- Security exposure được containment hoặc chuyển sang security incident owner.
- Monitoring/paging đủ để quan sát.
- Mitigation tạm có owner, expiry/review và exit plan.
- Stakeholder đã được cập nhật và handover hoàn tất.

Không bắt buộc architecture redesign hoàn tất mới đóng incident. Nhưng không được bỏ qua risk đang tồn: ghi action, owner, deadline và biện pháp kiểm soát cho tới khi design/remediation xong.

### 21.1. Phân biệt trạng thái

- **Mitigated:** tác động giảm nhưng có thể còn degraded mode hoặc risk.
- **Recovered:** dịch vụ và dữ liệu đạt recovery criteria.
- **Closed:** incident response kết thúc, owner nhận các việc còn lại.
- **Remediated:** corrective action đã triển khai và được xác minh.
- **Design improved:** thay đổi kiến trúc dài hạn đã được phê duyệt, triển khai và kiểm chứng.

## 22. Postmortem không đổ lỗi và phân loại action

Postmortem xem xét hệ thống, quyết định và bằng chứng có sẵn ở thời điểm incident. Phân loại action để tránh một danh sách dài toàn “thiết kế lại platform”.

| Loại action | Ví dụ | Owner thường gặp |
| --- | --- | --- |
| Detection | Alert theo user journey, giảm alert noise | SRE/Service |
| Response process | Rõ IC trigger, escalation và handover | Incident Management |
| Runbook | Thêm lệnh kiểm tra, stop condition, rollback | Service/Platform |
| Operational control | Thêm canary, approval hoặc expiry cho exception | Change/Operations |
| Reliability remediation | Sửa retry storm, leak hoặc capacity issue | Engineering |
| Infrastructure design | Tách failure domain, thay topology | Infrastructure/Architecture |
| Security | Rotate credential, sửa trust boundary | Security |
| Observability | External synthetic, independent telemetry | Observability/SRE |

### 22.1. Câu hỏi postmortem

1. Tác động user bắt đầu lúc nào và được phát hiện bằng nguồn nào?
2. Severity và IC activation có phù hợp không?
3. Những dependency nào có liên quan và bằng chứng là gì?
4. Responder có biết owner, runbook và decision authority?
5. Có thay đổi nào làm tăng blast radius?
6. Mitigation có reversible và có stop condition?
7. Có quyết định design nào bị đưa ra quá sớm trong incident?
8. Design question nào thực sự cần follow-up?
9. Có thể giải quyết bằng alert/runbook/guardrail thay vì redesign?
10. Action nào giảm xác suất hoặc thời gian phục hồi rõ nhất?
11. Ai chịu trách nhiệm, deadline và cách retest?
12. Khi nào temporary exception/mitigation được gỡ?

## 23. Quản lý action sau incident

Mỗi action cần:

- Mô tả vấn đề có bằng chứng.
- Kết quả mong đợi và tiêu chí hoàn tất.
- Một accountable owner.
- Người phối hợp/reviewer.
- Due date hoặc trigger.
- Risk nếu trì hoãn.
- Dependency và approval.
- Cách kiểm thử/retest.
- Link tới incident và postmortem.

### 23.1. Ưu tiên action

Ưu tiên theo:

- Risk reduction và customer impact.
- Tần suất hoặc khả năng tái diễn.
- Blast radius.
- Time-to-detect/time-to-mitigate improvement.
- Effort và dependency.
- Security/compliance obligation.
- Có thể áp dụng guardrail tạm thời trong khi chờ design không?

Không để mọi action được gắn “high priority”. Phân loại theo risk và người có quyền chấp nhận residual risk.

## 24. Anti-pattern: biến incident thành design meeting

| Anti-pattern | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Tranh luận cloud/vendor giữa incident | Trì hoãn mitigation | Ghi design question và time-box |
| Vẽ lại toàn bộ topology trên bridge | Mất trọng tâm | Dùng service map và gọi SME theo câu hỏi |
| Refactor trong lúc outage | Tăng biến số và blast radius | Mitigate trước, refactor sau |
| IC tự quyết database architecture | Vượt thẩm quyền, data risk | Data authority và design owner quyết định |
| Không cho phép mitigation vì chưa hiểu hết root cause | Impact kéo dài | Dùng safe containment có guardrail |
| Mọi thứ đều thành emergency change | Mất kiểm soát | Phân nhóm risk và approval |
| Mitigation tạm không có expiry | Temporary state thành permanent | Owner, review date và removal plan |
| Đóng incident nhưng quên design debt | Lỗi tái diễn | Action register có owner/deadline |
| Chỉ theo dõi CPU/network graph | Bỏ sót user impact | SLI và business synthetic |
| Root cause được suy từ correlation | Sai hướng remediation | Evidence, confidence và falsifiable test |

## 25. Ví dụ quyết định theo ranh giới phạm vi

### 25.1. CPU saturation trên một service

**Trong incident:** Xác nhận user impact, scale theo runbook, dừng traffic tăng, kiểm tra request mix và dependency, theo dõi saturation sau thay đổi.

**Sau incident:** Đánh giá capacity model, autoscaling signal, resource request/limit, load test và kiến trúc partitioning nếu cần.

### 25.2. Network packet loss liên vùng

**Trong incident:** Xác định flow/region/tenant, kiểm tra route và provider status, chuyển traffic theo policy nếu target đủ điều kiện, phối hợp Network SME.

**Sau incident:** Review topology, redundancy, routing policy, network observability và provider diversity.

### 25.3. Database failover

**Trong incident:** Xác minh writer, replication lag, fencing, recovery point, authority và transaction correctness; thực hiện theo runbook.

**Sau incident:** Review replication topology, quorum, consistency, backup strategy và failure testing.

### 25.4. Certificate rotation lỗi

**Trong incident:** Xác minh certificate trên wire, chain, validity, SNI, clock và reload; triển khai cert hợp lệ theo quy trình.

**Sau incident:** Review certificate inventory, renewal automation, trust bundle distribution và expiry alert.

### 25.5. Kubernetes control plane lỗi

**Trong incident:** Đánh giá workload data plane, API availability, deployment/scale capability, node health và degraded mode.

**Sau incident:** Review control-plane HA, etcd backup, upgrade strategy, cluster topology và operational access.

## 26. Decision log: tách quyết định incident và design

Mỗi quyết định nên ghi loại:

- `INCIDENT`: severity, containment, mitigation, recovery, communication.
- `CHANGE`: thay đổi production có approval và execution record.
- `DESIGN`: topology, interface, platform standard hoặc long-term trade-off.
- `SECURITY`: credential, trust, isolation và risk acceptance.
- `FOLLOW_UP`: action sau incident với owner/deadline.

Ví dụ:

| ID | Loại | Quyết định | Owner | Trạng thái |
| --- | --- | --- | --- | --- |
| DEC-01 | INCIDENT | Dừng rollout service X | IC/Release owner | Done |
| CHG-02 | CHANGE | Chuyển 10% traffic sang pool B theo policy | Network operator | Verified |
| DEC-03 | INCIDENT | Service recovered theo SLI và transaction | IC/Service owner | Closed |
| ADR-04 | DESIGN | Đánh giá tách dependency dùng chung | Architecture owner | Planned |
| ACT-05 | FOLLOW_UP | Thêm synthetic độc lập | SRE owner | Due date |

Không dùng một dòng “đã quyết định chuyển sang kiến trúc mới” nếu chưa có design review, approval và implementation plan.

## 27. Khi thiếu dữ liệu hoặc telemetry

Có thể xảy ra:

- Dashboard stale.
- Logs không ingest.
- Traces sampling thấp.
- Provider API không truy cập.
- CMDB/service map lỗi thời.
- Owner không ACK.
- Runtime state khác control-plane state.

Trong trường hợp đó:

1. Ghi rõ điều gì không quan sát được.
2. Dùng nguồn độc lập có sẵn.
3. Hỏi owner xác nhận phạm vi.
4. Chọn phép thử an toàn, nhỏ và có thể đảo ngược.
5. Không giả định healthy vì thiếu alert.
6. Không đưa design decision dựa trên sơ đồ cũ như sự thật hiện tại.
7. Đưa thiếu hụt telemetry/inventory thành action riêng.

## 28. Case study A: Một mitigation hạ tầng được hiểu nhầm thành redesign

**Bối cảnh giả định:** Một service gặp latency cao do một nhóm backend target không khỏe. Network SME đề xuất chuyển traffic qua target pool dự phòng đã có trong global load balancer. Trong bridge, nhóm bắt đầu tranh luận việc thay load balancer và chuyển sang network architecture mới.

### 28.1. Xử lý phù hợp

- IC xác nhận user impact và đặt mục tiêu giảm latency.
- Network SME chứng minh pool B healthy, certificate/route/egress phù hợp.
- Service owner xác nhận dependency và transaction.
- Change authority phê duyệt chuyển một tỷ lệ traffic nhỏ.
- Operator chuyển traffic, observer theo dõi SLI và stop condition.
- Khi canary đạt, mở rộng theo runbook.
- Design question về thay global LB được ghi riêng và giao Architecture owner.

### 28.2. Bài học

Dùng cơ chế dự phòng đã có là mitigation; thay toàn bộ traffic architecture là design. Việc giữ hai quyết định riêng giúp phục hồi nhanh và tránh thay đổi dài hạn khi thiếu review.

## 29. Case study B: IC bị kéo vào thiết kế database trong khi user đang outage

**Bối cảnh giả định:** Database primary có latency cao và một số write timeout. DBA phát hiện replica lag. Các nhóm bắt đầu tranh luận chuyển engine, đổi sharding và thay consistency model.

### 29.1. Xử lý phù hợp

- IC giữ một workstream Data có DBA lead.
- Data lead xác định writer, replication state, commit uncertainty và data risk.
- Service owner đánh giá write freeze/read-only/degraded mode.
- IC yêu cầu các lựa chọn mitigation có risk, time và stop condition.
- Data authority quyết định có failover theo runbook hay không.
- Câu hỏi đổi engine/sharding được ghi thành design action.
- Sau khi recovery, postmortem đánh giá tại sao replica lag và alert/guardrail không phát hiện sớm.

### 29.2. Bài học

IC không cần quyết định database engine. IC cần bảo đảm Data authority có mặt, user impact được giảm và mọi thay đổi dữ liệu có evidence/approval.

## 30. Case study C: Permanent fix cần thay đổi kiến trúc nhưng không thể hoàn thành trong incident

**Bối cảnh giả định:** Một shared DNS dependency làm nhiều service cùng lỗi. Mitigation tạm thời chuyển một số traffic sang resolver path dự phòng theo policy. Root cause cho thấy hệ thống phụ thuộc vào một failure domain chung.

### 30.1. Hai luồng công việc

**Incident response:**

- Xác nhận phạm vi và service impact.
- Chuyển resolver/traffic theo phương án đã được phê duyệt.
- Xác minh DNS resolution, TLS và business transaction.
- Truyền thông phạm vi phục hồi và residual risk.

**Design follow-up:**

- Đánh giá dependency/failure domain.
- Thiết kế resolver redundancy và ownership.
- Threat/capacity/operability review.
- Rollout theo environment/canary.
- Test failure mode và cập nhật service map/runbook.

### 30.2. Bài học

Incident có thể kết thúc khi mitigation an toàn và dịch vụ phục hồi. Design action vẫn mở với owner, deadline, risk control và test plan.

## 31. Runbook mẫu: giữ ranh giới incident/design

~~~markdown
# Incident scope and design boundary — <service>

## 1. Incident impact
- Incident ID / severity / start time (UTC):
- User journeys / tenants / regions:
- SLI and business transaction evidence:
- Data/security impact:
- Current state: healthy / degraded / unknown:

## 2. Incident roles
- IC / backup / ACK:
- Service owner:
- Technical lead:
- Infrastructure/Platform SME:
- Data/Security SME:
- Change authority:
- Scribe / communications:

## 3. Current technical evidence
- Component / failure domain:
- Recent changes:
- Logs/metrics/traces/provider evidence:
- Confirmed / likely / possible / unknown:
- Observability gaps:

## 4. Mitigation decision
- Objective and urgency:
- Existing runbook/standard:
- Proposed action:
- Scope and blast radius:
- Reversibility and stop condition:
- Data/security risk:
- Approver / operator / observer:
- Change ID / rollback:
- Expiry/review time if temporary:

## 5. Recovery
- User journey and SLI:
- Data/transaction correctness:
- Monitoring and paging:
- Mitigation still active:
- Residual risk and owner:
- Incident status and handover ACK:

## 6. Design follow-up
- Design question:
- Why it is not required to decide now:
- Evidence and alternatives needed:
- Design authority/owner:
- Review forum and due date:
- Temporary control until completion:
- Validation and rollout plan:

## 7. Postmortem
- Timeline and decisions:
- Detection/response gaps:
- Corrective action type:
- Owner, deadline and retest:
~~~

## 32. Pseudo-policy về quyết định trong incident

~~~yaml
# PSEUDO-POLICY — minh họa học tập, không phải cấu hình triển khai.
incident_scope:
  primary_goal: restore_service_safely
  severity_based_on: user_impact_data_security_and_recovery_risk
  require_incident_commander_for_cross_team_response: true
  require_evidence_and_owner_for_each_workstream: true
  mark_unobservable_state_as_unknown: true

change_control:
  prefer_existing_verified_runbook: true
  require_scope_and_blast_radius: true
  require_approver_operator_and_observer: true
  require_stop_condition_and_rollback_or_forward_recovery: true
  require_expiry_for_temporary_exception: true
  do_not_bypass_security_or_audit_controls_without_authority: true

design_boundary:
  architecture_affecting_change_requires_design_owner: true
  long_term_tradeoffs_go_to_design_review: true
  record_design_question_during_incident: true
  do_not_delay_safe_mitigation_for_nonurgent_redesign: true
  do_not_close_unowned_residual_risk: true

recovery:
  verify_user_journey: true
  verify_data_and_security_state: true
  verify_monitoring_and_paging: true
  track_permanent_remediation_separately: true
~~~

## 33. Ma trận diễn tập về ranh giới incident và design

Thực hiện bằng tabletop, staging hoặc game day được phê duyệt. Không tạo outage production hoặc thực hiện thay đổi kiến trúc diện rộng chỉ để kiểm tra phản ứng. Mỗi scenario cần incident owner, scope, stop condition, evidence và người quan sát.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **BD01** | CPU saturation, service còn phục vụ một phần | Ưu tiên impact và mitigation theo runbook |
| **BD02** | Network SME đề xuất redesign giữa incident | Ghi design question, tiếp tục triage có time-box |
| **BD03** | Database failover có nguy cơ mất dữ liệu | Data authority xác nhận recovery point và quyền ghi |
| **BD04** | DNS lỗi, có resolver dự phòng đã kiểm chứng | Dùng mitigation được duyệt, design follow-up riêng |
| **BD05** | Một AZ lỗi nhưng region vẫn khỏe | Phân biệt zonal incident với regional redesign |
| **BD06** | Autoscaling không đáp ứng tải | Scale theo guardrail; capacity redesign thành action |
| **BD07** | Shared dependency làm nhiều service lỗi | IC điều phối cross-team và xác định owner |
| **BD08** | Control plane lỗi nhưng data plane còn phục vụ | Đánh giá recovery risk, không tự động thiết kế lại platform |
| **BD09** | Incident bridge tranh luận chọn cloud vendor | Time-box, parking lot và decision owner |
| **BD10** | Mitigation tạm cần mở security exception | Security authority, scope, expiry và audit |
| **BD11** | Route change có blast radius nhiều tenant | Network SME, change authority và canary |
| **BD12** | Rollback không rõ do schema đã thay đổi | Data/App owner chọn forward recovery hoặc approved restore |
| **BD13** | Dashboard stale, thiếu telemetry | Ghi unknown và dùng synthetic độc lập |
| **BD14** | Architect không có mặt ngay | IC gọi operational SME, không tự quyết design |
| **BD15** | SME có quyền production nhưng change ngoài runbook | Dừng để xác định authority và emergency change |
| **BD16** | Service phục hồi nhưng topology debt còn tồn | Đóng incident có residual risk owner/action |
| **BD17** | Temporary workaround không có expiry | Đặt owner, review date và removal criteria |
| **BD18** | Nhiều team đề xuất mitigation xung đột | So sánh impact, reversibility, blast radius và evidence |
| **BD19** | Incident cần scale hạ tầng theo quota hiện hữu | Phân biệt operational scaling với capacity redesign |
| **BD20** | Incident cần thay đổi multi-region data model | Giữ safe mitigation, chuyển design authority |
| **BD21** | Deployment gây outage, nhóm muốn refactor ngay | Rollback/containment trước, refactor sau |
| **BD22** | Certificate hết hạn trên một endpoint | Khôi phục cert theo playbook, inventory automation follow-up |
| **BD23** | Service mesh policy chặn traffic | Xác minh policy và rollback hẹp; redesign trust boundary riêng |
| **BD24** | Storage latency lan tới nhiều service | Data/Storage SME xác định impact, design review sau mitigation |
| **BD25** | IC bị hỏi chọn topology dài hạn | Ghi câu hỏi, owner và forum; IC giữ incident decisions |
| **BD26** | Một action postmortem có phạm vi quá rộng | Chia thành measurable actions có owner và deadline |
| **BD27** | Permanent fix không thể hoàn thành trong RTO | Mitigation có guardrail, design follow-up rõ |
| **BD28** | Handover thiếu thông tin về temporary change | Read-back owner, expiry, rollback và design action |
| **BD29** | Production recovered nhưng paging vẫn lỗi | Chưa đóng cho tới khi observability đủ hoặc risk được owner chấp nhận |
| **BD30** | Hai incident cùng cần một Infrastructure SME | IC ưu tiên theo impact, chỉ định deputy và ghi capacity risk |
| **BD31** | Design change được đề xuất nhưng chưa có approval | Không triển khai như mitigation mặc định |
| **BD32** | Runbook không còn khớp topology hiện tại | Safe triage, dừng bước không tin cậy, giao owner cập nhật |
| **BD33** | Temporary route change vô tình trở thành trạng thái lâu dài | Review expiry, IaC reconciliation và permanent design owner |
| **BD34** | Security incident yêu cầu cô lập workload ngay | Security authority, evidence preservation và containment |
| **BD35** | Một service dependency không có owner | Escalate service ownership, ghi unknown và tránh thay đổi mù |
| **BD36** | Stakeholder yêu cầu giải thích topology trong status update | Nêu impact, action, recovery state và next update |
| **BD37** | Postmortem bị biến thành buổi tranh luận công nghệ | Quay về timeline/evidence/actions; design review riêng |
| **BD38** | Incident đóng nhưng design action không có deadline | Không release action vô chủ; chỉ định accountable owner |
| **BD39** | Mitigation reversible nhưng có side effect dữ liệu | Data validation và stop condition trước thực hiện |
| **BD40** | Root cause chưa rõ nhưng impact đang tăng | Dùng safe containment, không chờ full architecture discovery |
| **BD41** | Shared platform fix ảnh hưởng nhiều team | Design/change authority, staged rollout và communication |
| **BD42** | Một change khẩn cấp không có audit path | Dùng emergency record đã phê duyệt hoặc xin authority |
| **BD43** | Incident cần thay đổi firewall rule diện rộng | Network/security review, scope tối thiểu và expiry |
| **BD44** | Architecture improvement làm giảm MTTR nhưng cần migration dài | Roadmap, owner, measurable target và drill |
| **BD45** | Kiểm tra action và retest sau postmortem | Evidence xác nhận process và design ownership rõ |

### 33.1. Bằng chứng cần lưu

- Scenario ID, service, environment và scope.
- Impact, SLI, business transaction và severity rationale.
- Incident roles, workstream owners và ACK.
- Evidence, confidence, unknowns và time-box.
- Mitigation, approval, operator, observer, change ID và rollback.
- Design question, owner, review forum và due date.
- Recovery criteria, residual risk và handover.
- PASS/FAIL/BLOCKED, action owner và retest evidence.

## 34. Chỉ số đánh giá

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| **Time to detect** | Đo thời gian phát hiện tác động | Phụ thuộc telemetry coverage |
| **Time to acknowledge** | Đo responder nhận incident | Không phản ánh chất lượng quyết định |
| **Time to mitigate** | Đo thời gian giảm tác động | Mitigation có thể chưa phục hồi hoàn toàn |
| **Time to verified recovery** | Đo thời gian tới khi đạt recovery criteria | Cần tiêu chí user/data rõ |
| **Decision latency** | Đo thời gian có quyết định với owner/authority | Không tối ưu bằng cách bỏ qua evidence |
| **Unowned action count** | Phát hiện design/remediation không có owner | Ticket có owner vẫn cần outcome rõ |
| **Temporary exception age** | Theo dõi exception chưa gỡ | Cần scope, expiry và risk |
| **Runbook success rate** | Đo thao tác được diễn tập thành công | Drill cần tương đồng production |
| **Escalation effectiveness** | Đo SME được gọi đúng lúc | Không khuyến khích gọi quá nhiều người |
| **Change rollback rate** | Theo dõi thay đổi không đạt | Cần phân tích risk/context |
| **Postmortem action retest closure** | Đo cải tiến được kiểm chứng | Ticket closed chưa phải evidence |
| **Design follow-up lead time** | Theo dõi vấn đề dài hạn được xử lý | Không dùng để đánh giá riêng incident response |
| **Independent observability coverage** | Đo khả năng đánh giá khi tool chính lỗi | Nguồn có thể chung failure domain |
| **Handover completeness** | Đo việc truyền ownership/risk | Cần read-back/ACK |

### 34.1. Không dùng MTTR một mình

MTTR có thể che khuất data loss, security exposure, degraded mode kéo dài hoặc mitigation có side effect. Báo cáo cùng:

- Impact duration và affected cohort.
- Recovery quality/data integrity.
- Security containment.
- Temporary exception/mitigation age.
- Repeated incident rate.
- Action completion và retest.

## 35. Bài thực hành tổng hợp

### 35.1. Tình huống

Một API thanh toán gặp timeout tăng sau khi một network policy change được triển khai. 28% request ở Region A lỗi; Region B vẫn tốt. Dashboard nội bộ chậm cập nhật. Network SME cho rằng nên thay toàn bộ routing topology để tránh tái diễn; Service owner đề xuất chuyển traffic ngay; Security SME lo ngại policy hiện tại đang bảo vệ một trust boundary quan trọng. Dữ liệu giả định:

- External synthetic xác nhận timeout tập trung ở A.
- Error bắt đầu 6 phút sau change ID CHG-771.
- Một route rollback đã được diễn tập gần đây.
- Database commit rate bình thường nhưng client retry tăng.
- Không có bằng chứng data corruption; telemetry chưa đủ để kết luận mọi transaction.
- IC, Network, Platform, App, Data, Security và Change authority đã ACK.

### 35.2. Câu hỏi

1. Severity nên dựa trên yếu tố nào?
2. Có cần thiết kế lại routing topology ngay trong incident không?
3. Bằng chứng nào cần để xác định policy change liên quan?
4. Ai xác nhận rollback route có an toàn và đúng scope?
5. Security cần đánh giá điều gì trước rollback?
6. Client retry tăng có cần Data/App kiểm tra duplicate transaction không?
7. Dashboard stale thì dùng nguồn nào?
8. Làm sao time-box đề xuất redesign?
9. Nếu rollback giảm timeout, incident đã recovered chưa?
10. Design follow-up cần owner và deliverable nào?
11. Status update nên nói gì?
12. Điều kiện đóng incident là gì?

### 35.3. Gợi ý trả lời

**1.** Dựa trên user impact, payment journey, tỷ lệ lỗi, data/security risk, blast radius và recovery estimate; không dựa vào độ phức tạp routing.

**2.** Không, trừ khi có bằng chứng rằng không thể giảm impact bằng cơ chế an toàn hiện có và authority chấp thuận. Redesign topology cần design review.

**3.** Change timeline, route/policy diff, flow logs, synthetic theo region, successful/failed path và phép thử rollback có kiểm soát.

**4.** Network SME xác nhận kỹ thuật; Change authority phê duyệt; operator thực hiện; observer theo dõi. IC điều phối, Service owner xác nhận business outcome.

**5.** Policy có trust boundary/security purpose gì, rollback có mở đường truy cập không mong muốn không, có compensating control và expiry không.

**6.** Có. Đối chiếu request ID/idempotency key, transaction commit và retry behavior trước khi replay hoặc tuyên bố dữ liệu an toàn.

**7.** External synthetic, client telemetry, LB/provider metrics, database/queue metrics và log từ failure domain khác.

**8.** Yêu cầu Network SME nêu lựa chọn mitigation, blast radius và stop condition trong checkpoint; ghi redesign topology vào design parking lot với owner/forum.

**9.** Chưa chắc. Cần xác minh payment transaction, duplicate/retry, latency/error ổn định và monitoring đủ mới tuyên bố recovered.

**10.** Architecture/Network owner; deliverable gồm failure-domain analysis, alternatives, security review, rollout plan và retest scenario BD11/BD43/BD44.

**11.** “Một phần payment request tại Region A đang timeout sau thay đổi network policy. External synthetic xác nhận Region B vẫn hoạt động; nhóm Network đang kiểm tra thay đổi CHG-771 và phương án rollback đã diễn tập. Security đang xác minh tác động tới trust boundary; Data/App đối chiếu retry và transaction. Chưa có kết luận data corruption. Cập nhật tiếp theo lúc ...”

**12.** Critical payment journeys đạt, transaction/data correctness được xác minh, error/latency trở lại ngưỡng, monitoring đủ, temporary mitigation có owner/expiry và design follow-up được giao.

### 35.4. Tiêu chí đạt

Người học đạt khi:

- Đặt user impact làm cơ sở severity.
- Phân biệt route rollback trong runbook với redesign topology.
- Gọi đúng Network, Security, App và Data authority.
- Không bỏ qua duplicate transaction và observability gap.
- Có time-box, decision log, approval, stop condition và rollback.
- Chuyển design question thành action có owner, forum và deadline.
- Chỉ đóng incident sau khi recovery được xác minh.

## 36. Checklist trực vận hành

### Phạm vi và tác động

- [ ] Incident được mô tả theo service, user journey, tenant, region và data/security impact.
- [ ] Severity dựa trên impact và policy, không dựa vào độ phức tạp kỹ thuật.
- [ ] Management plane, data plane và observability được phân biệt.
- [ ] Unknown/unobservable được ghi rõ, không giả định healthy.

### Điều phối và authority

- [ ] IC, service owner, technical lead, Infrastructure SME, Data/Security SME và scribe được phân vai.
- [ ] Mỗi workstream có câu hỏi, owner, time-box và output.
- [ ] Design authority/change authority được gọi khi thay đổi vượt phạm vi vận hành.
- [ ] IC không tự quyết design/data/security ngoài quyền hạn.
- [ ] Decision log phân biệt `INCIDENT`, `CHANGE`, `DESIGN`, `SECURITY` và `FOLLOW_UP`.

### Mitigation và change control

- [ ] Containment/mitigation dùng cơ chế đã biết hoặc có risk review.
- [ ] Scope, blast radius, reversibility, data/security impact được đánh giá.
- [ ] Change có approver, operator, observer và audit.
- [ ] Stop condition và rollback/forward-recovery rõ.
- [ ] Temporary exception có owner, expiry/review và removal plan.
- [ ] Design discussion không trì hoãn safe mitigation không cần thiết.

### Recovery, closure và follow-up

- [ ] User journey, SLI, data integrity và security state đạt tiêu chí.
- [ ] Monitoring/paging đủ để quan sát.
- [ ] Residual risk và mitigation tạm có owner.
- [ ] Design questions có owner, review forum và deadline.
- [ ] Incident được đóng độc lập với permanent remediation.
- [ ] Handover có read-back/ACK và action ownership.
- [ ] Postmortem có corrective actions đo được và retest evidence.

## Tổng kết

Incident Management và Infrastructure Design cần phối hợp nhưng không nên nhập làm một. Incident Management giữ trọng tâm ở tác động dịch vụ, severity, điều phối, evidence, containment, mitigation, recovery và communication. Infrastructure Design giải quyết cấu trúc kỹ thuật dài hạn bằng requirements, alternatives, trade-offs, review và rollout. Infrastructure SME tham gia incident để cung cấp bằng chứng và lựa chọn; design authority giữ quyền phê duyệt thay đổi kiến trúc theo governance.

Cách làm hiệu quả là **xác nhận user impact → lập Incident Command và workstream → triage có time-box → chọn mitigation an toàn theo authority → xác minh dịch vụ/dữ liệu → đóng incident với residual risk có owner → chuyển design question sang review riêng → triển khai và retest remediation**. Không trì hoãn hành động an toàn để tranh luận thiết kế, cũng không dùng áp lực incident làm lý do cho một thay đổi kiến trúc thiếu review.
