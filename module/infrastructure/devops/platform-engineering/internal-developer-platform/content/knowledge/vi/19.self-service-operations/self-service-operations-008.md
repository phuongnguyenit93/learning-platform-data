# Chuyển chủ sở hữu và bàn giao quyền vận hành dịch vụ

Một dịch vụ có thể tồn tại lâu hơn team đã tạo ra nó. Cơ cấu tổ chức thay đổi, nhóm phát triển được hợp nhất, một sản phẩm chuyển sang đơn vị khác, một nhà cung cấp kết thúc hợp đồng hoặc một dịch vụ được tách thành nhiều thành phần. Khi đó, việc chuyển ownership cần bao gồm cả trách nhiệm kỹ thuật, quyền vận hành, kiến thức hệ thống, tài sản hạ tầng, dữ liệu, chi phí và nghĩa vụ hỗ trợ. Chỉ sửa trường `owner_team` trong service catalog không đủ để bảo đảm team mới có thể xử lý incident, triển khai release hoặc phục hồi dữ liệu.

Internal Developer Platform (IDP) có thể chuẩn hóa quá trình này thành một workflow self-service có kiểm soát. Workflow liên kết service catalog, source control, CI/CD, identity, observability, infrastructure provisioning và cost management để lập danh sách tài sản, xác định người bàn giao/tiếp nhận, cấp quyền đúng phạm vi, xác minh runbook và SLO, rồi chuyển trách nhiệm theo từng giai đoạn. Team cũ chỉ kết thúc trách nhiệm sau khi team mới xác nhận tiếp nhận và các quyền, liên hệ, lịch trực cùng tài liệu đã được cập nhật.

Bài viết trình bày cách phân biệt các loại ownership, xác định phạm vi bàn giao, lập ma trận trách nhiệm, chuyển giao quyền vận hành an toàn, tổ chức giai đoạn shadow/handover, xác nhận điều kiện acceptance, xử lý rủi ro và cập nhật metadata trong IDP.

## Ownership dịch vụ gồm những trách nhiệm nào?

Một service có nhiều loại ownership. Một team có thể đảm nhiệm nhiều vai trò, nhưng cần phân biệt chúng để tránh tình trạng team mới được ghi tên là owner nhưng không có quyền hoặc kiến thức cần thiết.

| Loại ownership | Phạm vi trách nhiệm | Ví dụ |
| --- | --- | --- |
| Product / business ownership | Mục tiêu sản phẩm, ưu tiên nghiệp vụ, ngân sách và quyết định business | Product owner hoặc business unit |
| Service ownership | Code, kiến trúc, release, chất lượng, SLO và vòng đời service | Application team |
| Operational ownership | On-call, incident response, deployment, rollback, runbook và bảo trì | SRE hoặc service team theo support model |
| Data ownership | Quyền sử dụng, phân loại, retention, restore và quyết định chia sẻ dữ liệu | Data owner hoặc domain team |
| Infrastructure ownership | Runtime, network, database platform, cluster và resource control plane | Platform team hoặc infrastructure team |
| Security / control ownership | Policy, risk acceptance, security review và compliance evidence | Security/control owner |
| Cost ownership | Cost center, budget, forecast và quyết định tối ưu chi phí | Team owner hoặc budget owner |
| Vendor / external support ownership | Hợp đồng, escalation, support entitlement và trách nhiệm nhà cung cấp | Vendor manager hoặc service owner |

Ownership không nhất thiết chuyển cùng lúc cho mọi vai trò. Ví dụ, application team mới có thể tiếp nhận code và on-call trong khi platform team tiếp tục vận hành database managed service. Data owner có thể vẫn là domain team cũ nếu dữ liệu được chia sẻ cho nhiều ứng dụng. Workflow phải cho biết phần nào được chuyển, phần nào tiếp tục do owner hiện tại chịu trách nhiệm và ai có quyền quyết định.

### Phân biệt owner với người có quyền truy cập

Người có quyền deploy hoặc đọc log chưa chắc là service owner. Owner phải chịu trách nhiệm về kết quả và có khả năng đưa ra quyết định trong phạm vi được giao. Ngược lại, việc gán một team làm owner mà không cấp quyền cần thiết sẽ tạo trách nhiệm trên giấy.

Hãy xác định rõ:

- **Accountable owner:** người hoặc team chịu trách nhiệm cuối cùng cho service.
- **Responsible operator:** người thực hiện các thao tác vận hành thường ngày.
- **Approver:** người có thẩm quyền phê duyệt thay đổi hoặc risk acceptance.
- **Consulted party:** nhóm cần tham vấn như security, data, platform hoặc kiến trúc.
- **Informed party:** nhóm cần nhận thông báo về thay đổi ownership và escalation.

Một service có thể có nhiều người vận hành, nhưng cần có một owner team chính và một kênh liên hệ hoạt động. Danh sách cá nhân có thể thay đổi; ownership nên gắn với group/team có vòng đời quản lý rõ ràng.

## Khi nào cần khởi tạo quy trình chuyển ownership?

Các trigger phổ biến gồm:

- team giải thể, hợp nhất, đổi tên hoặc chuyển phạm vi sản phẩm;
- service chuyển từ một business unit sang đơn vị khác;
- một monolith được tách thành các service có owner riêng;
- service được chuyển từ dự án sang đội vận hành dài hạn;
- nhà cung cấp hoặc managed service partner thay đổi;
- service được tiếp nhận sau acquisition hoặc tái cấu trúc;
- owner hiện tại không còn hoạt động hoặc không thể đáp ứng support model;
- một service được chuyển sang nhóm platform/SRE chuyên trách;
- trách nhiệm dữ liệu, chi phí hoặc compliance thay đổi.

Không nên chờ tới khi team cũ ngừng hoạt động mới bắt đầu bàn giao. Khi có thay đổi tổ chức đã được xác nhận, IDP có thể tạo transfer request, xác định service bị ảnh hưởng và lập kế hoạch trước thời điểm cutover.

### Các loại chuyển giao

| Loại | Phạm vi | Rủi ro cần chú ý |
| --- | --- | --- |
| Team-to-team | Chuyển service nguyên vẹn sang team khác | Kiến thức ngầm, lịch trực, quyền và phụ thuộc |
| Split | Chia một service hoặc domain thành nhiều service | Ranh giới dữ liệu, API, ownership và dependency |
| Merge | Nhiều service/team hợp nhất vào một owner | Quyền chồng lấn, runbook và support model khác nhau |
| Project-to-operations | Chuyển từ nhóm dự án sang team vận hành | Thiếu SLO, monitoring, runbook hoặc quy trình release |
| Vendor-to-internal | Chuyển từ nhà cung cấp về tổ chức | Credential, tài liệu, license, contract và kiến thức độc quyền |
| Internal-to-vendor | Chuyển một phần vận hành cho nhà cung cấp | Quyền truy cập bên ngoài, data processing và escalation |

Với split hoặc merge, cần phân rã inventory theo từng service/resource. Không nên sao chép owner mới cho toàn bộ tài sản nếu một phần vẫn thuộc domain hoặc team khác.

## Phạm vi cần bàn giao

Một handover đầy đủ phải bao gồm các tài sản và thông tin cần để team mới vận hành service độc lập. Service catalog là điểm bắt đầu, không phải nguồn duy nhất cho mọi chi tiết.

### Inventory tài sản và hệ thống

| Nhóm | Nội dung cần xác định | Bằng chứng hoặc liên kết |
| --- | --- | --- |
| Service metadata | Service ID, owner hiện tại, lifecycle, criticality, data classification | Service catalog record |
| Source code | Repository, branch policy, CODEOWNERS, release tags | Source control project |
| Build và delivery | Pipeline, reusable workflow, artifact registry, signing identity | CI/CD project và release record |
| Runtime | Cluster, namespace, account, region, runtime version | Infrastructure inventory |
| Infrastructure as Code | Module, state backend, workspace, provider và dependency | IaC repository và state reference |
| Data services | Database, cache, queue, object storage, schema và retention | Resource catalog và data inventory |
| Identity và secrets | Workload identity, role, secret reference, certificate và rotation | IAM/secret manager record |
| Network | DNS, ingress/egress, firewall, private endpoint và certificate | Network inventory |
| Observability | Dashboard, alert, log/trace scope, retention và access policy | Observability catalog |
| Operations | SLO, runbook, on-call, escalation và maintenance window | Operations documentation |
| Dependencies | Upstream/downstream service, vendor và external API | Dependency map và contract |
| Cost | Cost center, budget, reserved capacity, license và recurring charge | FinOps dashboard và contract |
| Governance | Exception, approval, compliance evidence và risk acceptance | Policy/exception register |

Mỗi tài sản nên có định danh và owner hiện tại. Với resource không thuộc service nhưng được dùng chung, cần ghi rõ owner của resource và cách service phụ thuộc vào nó. Không chuyển quyền quản trị shared cluster hoặc shared database chỉ vì một ứng dụng chuyển team.

### Kiến thức vận hành cần bàn giao

Ngoài tài liệu kiến trúc, team mới cần hiểu những việc thực sự xảy ra khi hệ thống gặp vấn đề:

- các failure mode thường gặp và dấu hiệu nhận biết;
- cách xác định blast radius và dependency bị ảnh hưởng;
- cách deploy, rollback, pause hoặc disable feature;
- cách chạy migration và kiểm tra tính tương thích dữ liệu;
- quy trình backup, restore và kiểm tra recovery;
- alert nào cần phản ứng ngay, alert nào chỉ mang tính thông tin;
- escalation path khi lỗi thuộc platform hoặc vendor;
- maintenance window và lịch certificate/secret rotation;
- giới hạn capacity, quota, rate limit và cost driver;
- các exception đang hiệu lực và điều kiện hết hạn.

Một runbook chỉ có lệnh mà không giải thích điều kiện sử dụng, quyền cần thiết và cách xác minh kết quả thường chưa đủ để bàn giao. Nên có walkthrough hoặc diễn tập để team mới chứng minh họ có thể thực hiện thao tác quan trọng.

## Quy trình chuyển ownership theo từng giai đoạn

Chuyển ownership là một thay đổi có ảnh hưởng tới người dùng và khả năng phản ứng sự cố. Quy trình nên có trạng thái, owner, thời hạn và điều kiện chuyển bước rõ ràng.

```mermaid
flowchart TD
    A[Khởi tạo transfer request] --> B[Inventory service và resource]
    B --> C[Đánh giá rủi ro và phạm vi]
    C --> D[Chuẩn bị tài liệu, quyền và support model]
    D --> E[Shadow: team mới quan sát team cũ]
    E --> F[Reverse shadow: team mới thực hiện, team cũ hỗ trợ]
    F --> G{Acceptance criteria đạt?}
    G -->|Chưa| H[Action items và kéo dài handover]
    H --> F
    G -->|Đạt| I[Cutover ownership và quyền]
    I --> J[Theo dõi sau cutover]
    J --> K{Ổn định và không còn blocker?}
    K -->|Không| L[Escalate hoặc rollback trách nhiệm]
    L --> J
    K -->|Có| M[Đóng transfer, lưu audit]
```

### Giai đoạn 1: Request và xác định phạm vi

Transfer request cần nêu:

- service hoặc nhóm service được chuyển;
- owner hiện tại và owner đề xuất;
- lý do và thời điểm mong muốn;
- loại transfer: team-to-team, split, merge hay vendor handoff;
- môi trường và resource bị ảnh hưởng;
- mức criticality, data classification và SLO;
- approver cần tham gia;
- thời gian overlap giữa hai team.

IDP kiểm tra owner mới tồn tại, có quyền tiếp nhận service và có support capacity phù hợp. Nếu team mới chưa có on-call hoặc chưa được đào tạo về công nghệ chính, request cần có action item trước khi cutover.

### Giai đoạn 2: Inventory và đánh giá khoảng trống

Platform workflow thu thập metadata từ catalog, repository, deployment system, cloud inventory, observability và cost system. Các thông tin chưa có nguồn xác minh phải được đánh dấu cần xác nhận, không tự suy đoán.

Hai team cùng đánh giá:

- tài sản nào sẽ chuyển owner;
- tài sản nào vẫn do platform hoặc domain team khác quản lý;
- quyền nào cần cấp mới hoặc thu hồi;
- dependency và hợp đồng hỗ trợ nào cần cập nhật;
- tài liệu, alert và runbook nào còn thiếu;
- risk acceptance hoặc exception nào cần chuyển tiếp;
- chi phí và ngân sách nào cần thay đổi.

### Giai đoạn 3: Chuẩn bị quyền và tài liệu

Trước khi team mới thực hiện thao tác production, họ cần có quyền theo least privilege và biết cách sử dụng. Có thể cấp quyền đọc trước, sau đó quyền deploy/operate theo môi trường, rồi mới cấp các quyền nhạy cảm như restore, rotate secret hoặc thay đổi network theo policy.

Không nên chia sẻ password cá nhân hoặc token cũ trong buổi bàn giao. Hãy chuyển ownership của role/group, tạo credential mới qua secret manager hoặc workload identity, rotate key khi cần và thu hồi credential không còn hợp lệ.

### Giai đoạn 4: Shadow và reverse shadow

Trong giai đoạn shadow, team mới quan sát team cũ xử lý deployment, alert, backup, incident và maintenance. Team cũ giải thích bối cảnh và các quyết định thường gặp.

Trong reverse shadow, team mới thực hiện các thao tác dưới sự giám sát của team cũ. Đây là lúc kiểm tra runbook có đầy đủ không, quyền có đúng không và các giả định vận hành có chính xác không.

Các tình huống nên diễn tập tùy criticality:

- deploy release và rollback;
- xử lý alert phổ biến;
- xác định log/trace và dependency;
- scale hoặc điều chỉnh capacity trong giới hạn;
- rotate secret/certificate;
- backup/restore hoặc diễn tập recovery;
- failover hoặc chuyển traffic nếu service hỗ trợ;
- escalation tới platform/vendor.

### Giai đoạn 5: Acceptance và cutover

Team mới xác nhận các tiêu chí acceptance. Khi đủ điều kiện, owner record, on-call, quyền và kênh hỗ trợ được chuyển tại một thời điểm đã thống nhất. Cần xác định rõ ai có quyền phê duyệt cutover và ai chịu trách nhiệm nếu xảy ra sự cố trong cửa sổ chuyển giao.

### Giai đoạn 6: Theo dõi và đóng transfer

Sau cutover, có thể duy trì overlap trong một khoảng thời gian để team cũ hỗ trợ theo thỏa thuận. Theo dõi incident, deployment, alert, quyền và các action item còn mở. Chỉ đóng transfer khi không còn blocker và quyền của team cũ đã được thu hồi hoặc chuyển thành quyền hỗ trợ có thời hạn.

## Ma trận trách nhiệm trong quá trình bàn giao

RACI giúp các nhóm biết ai thực hiện, ai chịu trách nhiệm cuối cùng và ai cần tham vấn. Ví dụ:

| Hoạt động | Team cũ | Team mới | Platform team | Security / Data / FinOps |
| --- | --- | --- | --- | --- |
| Khởi tạo và mô tả transfer | A/R | C | I | I |
| Xác nhận phạm vi service/resource | R | A/R | C | C theo tài sản |
| Bàn giao kiến thức và runbook | A/R | R tiếp nhận | C | C |
| Cấp quyền platform/IAM | C | R yêu cầu | A/R theo hệ thống | C/approve theo policy |
| Chuyển workload identity/secret | R phối hợp | A/R tiếp nhận | R về cơ chế | C/approve nếu nhạy cảm |
| Xác nhận SLO và alert | R cung cấp baseline | A/R tiếp nhận | C | I |
| Xác nhận data ownership/retention | C | R vận hành theo quyền | C | A/R của data/control owner |
| Cập nhật cost center/budget | C | A/R tiếp nhận | C | R/approve theo mô hình |
| Cutover service ownership | R bàn giao | A/R tiếp nhận | C | C theo rủi ro |
| Thu hồi quyền cũ | C xác nhận | C | A/R thực hiện | C/audit |
| Đóng transfer | R hỗ trợ overlap | A/R | C | C nếu còn exception |

Ma trận phải được điều chỉnh theo cơ cấu thực tế. Với service có dữ liệu regulated, data owner hoặc compliance owner có thể là approver bắt buộc. Platform team chỉ phê duyệt phần thuộc thẩm quyền của platform, không thay thế người có thẩm quyền chấp nhận rủi ro nghiệp vụ hoặc dữ liệu.

## Bàn giao quyền vận hành an toàn

Quyền vận hành thường trải trên nhiều hệ thống: source control, CI/CD, cloud IAM, Kubernetes, secret manager, database, observability, incident management và cost tooling. Một transfer có thể thất bại nếu chỉ cập nhật quyền ở một hệ thống.

### Lập bản đồ quyền theo hành động

| Hành động | Quyền cần xem xét | Kiểm soát |
| --- | --- | --- |
| Đọc source và tài liệu | Repository read, artifact read | Team membership và data scope |
| Review/merge code | Repository write/maintain, branch protection | CODEOWNERS, required review và separation of duties |
| Build/publish artifact | CI workload identity, registry push | Builder identity, provenance và scope theo service |
| Deploy | Environment deploy role, cluster/API permission | Approval, release gate và audit |
| Rollback | Deployment rollback permission | Incident/change policy và runbook |
| Xem log/trace | Observability read scope | Project/service/environment scope và classification |
| Đọc secret | Secret path/role hoặc workload identity | JIT, least privilege, audit và rotation |
| Backup/restore | Data operation permission | Data owner approval, retention và restore audit |
| Thay đổi network/IAM | Infrastructure admin hoặc scoped role | Approval theo rủi ro và policy |
| Quản lý budget | Cost center/budget permission | Finance governance |

Không cấp một role administrator chung để “cho team mới đủ quyền”. Hãy cấp theo hành động và môi trường. Nếu team mới cần quyền production, quyền đó cần được xác minh riêng với quyền development/staging.

### Credential rotation và thu hồi quyền cũ

Khi ownership chuyển, cần kiểm kê:

- personal access token và deploy key;
- service account và workload identity binding;
- database user, cache ACL và queue/topic credentials;
- API key, certificate và signing key;
- cloud role, Kubernetes RoleBinding và group membership;
- secret reference và external integration account.

Ưu tiên chuyển từ credential gắn với cá nhân sang workload identity hoặc role gắn với team/service. Credential dùng chung hoặc không rõ owner cần được rotate hoặc revoke theo đánh giá rủi ro. Việc thu hồi nên theo thứ tự để không làm gián đoạn workload: xác minh credential mới hoạt động, cập nhật consumer, theo dõi, rồi revoke credential cũ.

Không xóa identity cũ trước khi xác minh service không còn phụ thuộc. Tuy nhiên, không để credential cũ tồn tại vô thời hạn chỉ vì chưa rõ dependency; cần owner, deadline và action item để xử lý.

### Quyền tạm thời cho giai đoạn overlap

Trong thời gian bàn giao, team cũ và team mới có thể cùng cần truy cập. Nên dùng grant có thời hạn, scope rõ và audit:

- team mới nhận quyền vận hành theo phạm vi đã thống nhất;
- team cũ giữ quyền hỗ trợ trong thời gian overlap;
- quyền break-glass vẫn theo quy trình riêng;
- quyền đọc dữ liệu nhạy cảm không tự động mở rộng;
- khi transfer đóng, quyền overlap được thu hồi hoặc chuyển thành support grant có thời hạn.

Nếu team cũ tiếp tục hỗ trợ service sau cutover, cần ghi rõ support contract, escalation path và action được phép. Không duy trì quyền production rộng chỉ vì “có thể cần giúp”.

## Bàn giao vận hành: SLO, alert, runbook và incident

Team mới cần biết service được xem là khỏe khi nào và cần làm gì khi tín hiệu vượt ngưỡng. Chỉ chuyển dashboard mà không giải thích ngữ nghĩa metric có thể dẫn tới xử lý sai.

### SLO và service health

Hồ sơ bàn giao nên gồm:

- user journey hoặc capability quan trọng;
- SLI và SLO hiện tại;
- error budget và chính sách release liên quan;
- dependency quan trọng và failure mode;
- baseline latency, traffic, error và saturation;
- maintenance window và lịch capacity review;
- alert threshold, severity và escalation.

Nếu SLO chưa được định nghĩa, cần ghi rõ đây là gap có owner và deadline. Không nên tự tạo một con số SLO khi chưa có dữ liệu hoặc agreement.

### Alert ownership

Mỗi alert cần có owner và hành động tiếp theo. Một alert không có runbook hoặc kênh escalation dễ trở thành noise.

| Thành phần alert | Nội dung cần bàn giao |
| --- | --- |
| Alert name và condition | Metric/log/trace signal và ngưỡng |
| Severity | Mức độ ảnh hưởng và urgency |
| Owner route | Team, on-call schedule hoặc escalation target |
| Runbook | Các bước chẩn đoán và xử lý |
| Suppression/maintenance | Điều kiện mute hợp lệ và thời hạn |
| Dependency | Hệ thống upstream/downstream liên quan |
| Evidence | Dashboard, query, log/trace link và lịch sử incident |

Team mới nên xác nhận có thể nhận page thử nghiệm hoặc tham gia incident simulation trước khi nhận on-call chính thức.

### Runbook và thao tác nguy hiểm

Runbook cần mô tả:

- điều kiện bắt đầu và quyền cần thiết;
- cách xác minh đúng service/environment/resource;
- lệnh hoặc thao tác được phép;
- expected output và cách xác nhận thành công;
- failure mode và cách dừng an toàn;
- rollback hoặc recovery;
- escalation khi bước xử lý vượt thẩm quyền.

Các thao tác phá hủy như xóa database, rotate encryption key hoặc thay network boundary cần có guardrail và approval; không chỉ dựa vào một dòng lệnh trong runbook.

## Bàn giao dependency và hợp đồng hỗ trợ

Service thường phụ thuộc vào database, queue, identity provider, network, DNS, shared library, API nội bộ và vendor. Team mới cần biết ai sở hữu từng dependency và cách escalation khi lỗi không nằm trong service của họ.

Một dependency record nên có:

| Trường | Mục đích |
| --- | --- |
| `dependency_id` | Định danh service hoặc resource phụ thuộc |
| `dependency_owner` | Team chịu trách nhiệm |
| `dependency_type` | Database, API, queue, identity, network hoặc vendor |
| `criticality` | Mức ảnh hưởng tới service |
| `contract` | API/version, delivery semantics hoặc support tier |
| `failure_behavior` | Timeout, retry, fallback hoặc degraded mode |
| `escalation_path` | Kênh liên hệ và điều kiện escalation |
| `change_notice` | Cách nhận thông báo breaking change |

Nếu dependency owner cũng thay đổi, có thể cần transfer request riêng. Không nên chuyển một service rồi giả định tất cả dependency cũng được chuyển theo.

Với vendor, cần bàn giao support entitlement, account contact, contract end date, escalation SLA, data processing terms, license key ownership và quy trình thu hồi quyền khi hợp đồng kết thúc. Không đưa vendor vào quyền truy cập nội bộ rộng hơn phạm vi hợp đồng.

## Bàn giao dữ liệu, backup và recovery

Data ownership và operational ownership có thể khác nhau. Team mới có thể vận hành database nhưng không tự động có quyền sử dụng mọi dữ liệu trong đó. Trước khi chuyển, cần xác định:

- data owner và classification;
- mục đích xử lý và quyền truy cập được phép;
- vị trí dữ liệu, encryption key và residency;
- retention, deletion và legal hold;
- backup schedule, retention và restore procedure;
- RPO/RTO đã được thống nhất;
- restore test gần nhất và các gap;
- migration hoặc export cần thực hiện khi transfer.

Không chuyển database admin credential bằng cách gửi password cho team mới. Hãy tạo role theo nhiệm vụ, dùng secret manager và ghi audit. Nếu cần đổi key hoặc credential, phối hợp với application deployment để tránh outage.

Nếu transfer bao gồm migration dữ liệu, cần kế hoạch cutover riêng: kiểm tra consistency, freeze hoặc dual-write strategy, replication lag, validation, rollback condition và thời gian chấp nhận downtime. Owner mới cần xác nhận dữ liệu sau cutover trước khi team cũ kết thúc trách nhiệm.

## Bàn giao chi phí và cam kết tài nguyên

Service ownership đi kèm trách nhiệm về chi phí và capacity. Team mới cần biết resource nào đang chạy, mức sử dụng, recurring charge, reservation, license và budget.

Checklist tài chính:

- cost center và budget owner mới;
- resource inventory gắn với service ID;
- chi phí compute, storage, network, database, observability và license;
- reserved instance/commitment hoặc hợp đồng chưa hết hạn;
- quota và capacity limit;
- forecast và xu hướng tăng trưởng;
- resource idle/orphan cần cleanup;
- chargeback/showback rule và thời điểm chuyển trách nhiệm.

Không nên chuyển owner trong catalog trước khi cost allocation được cập nhật nếu hệ thống tính phí dựa trên owner metadata. Cần xác định ngày hiệu lực để tránh tính trùng hoặc bỏ sót chi phí giữa hai team.

## Acceptance criteria cho team tiếp nhận

Transfer chỉ nên được chấp nhận khi team mới có thể thực hiện các nhiệm vụ thiết yếu và hiểu phạm vi trách nhiệm của mình. Một bộ tiêu chí mẫu:

| Nhóm | Tiêu chí acceptance | Bằng chứng |
| --- | --- | --- |
| Ownership | Owner team, technical contact và escalation channel đã cập nhật | Catalog record và team directory |
| Code | Team mới đọc, review và merge thay đổi theo policy | Repository access và CODEOWNERS |
| Delivery | Team mới có thể chạy pipeline, deploy và rollback trong phạm vi được phép | Release walkthrough hoặc deployment rehearsal |
| Runtime | Resource inventory và dependency map đã được xác minh | Inventory sign-off |
| Observability | Team mới đọc được dashboard/log/trace cần thiết | Query/access test và dashboard review |
| Incident | On-call, alert route và runbook hoạt động | Page simulation hoặc incident exercise |
| Data | Data owner, access, backup/restore và retention rõ ràng | Approval, restore evidence hoặc documented gap |
| Security | Role, secret, certificate và credential được chuyển/rotate phù hợp | IAM review và audit record |
| Cost | Cost center, budget và recurring resource đã nhận | FinOps dashboard và budget owner sign-off |
| Governance | Exception, risk acceptance và compliance action có owner | Exception register |
| Knowledge | Team mới hoàn thành shadow/reverse-shadow và biết escalation | Handover notes và acceptance record |

Nếu một tiêu chí chưa đạt, có thể chấp nhận transfer có điều kiện khi rủi ro được ghi nhận, có owner, deadline và biện pháp tạm thời được phê duyệt. Không nên đánh dấu hoàn tất chỉ để đóng ticket khi team mới chưa thể vận hành.

## Thiết kế transfer record trong IDP

IDP nên lưu transfer như một resource có lifecycle và audit trail. Record giúp các bên biết trạng thái, quyết định và action item.

Ví dụ record khái niệm:

```yaml
apiVersion: platform.example/v1
kind: ServiceOwnershipTransfer
metadata:
  id: transfer-ledger-api-2026-014
spec:
  serviceId: ledger-api
  from:
    ownerTeam: payments-core
    technicalContact: team:payments-core
  to:
    ownerTeam: payments-platform
    technicalContact: team:payments-platform
  reason: organizational-realignment
  effectiveAt: "2026-12-15T09:00:00Z"
  scope:
    - source-and-release
    - runtime-operations
    - observability
    - service-cost
  approvals:
    - role: current-service-owner
      status: approved
    - role: receiving-service-owner
      status: approved
  handover:
    shadowCompleted: true
    reverseShadowCompleted: true
    runbookReviewed: true
    onCallValidated: true
  acceptance:
    status: pending-final-cutover
    openActions:
      - id: ACT-17
        owner: payments-platform
        due: "2026-12-12"
        description: Verify production restore procedure
  accessTransition:
    oldTeamOverlapUntil: "2026-12-22T09:00:00Z"
    credentialRotationRequired: true
  status: handover
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Record thực tế cần tham chiếu approval có thể xác minh, resource inventory, action items và access grants. Không ghi secret value hoặc token vào transfer record.

### State machine cho transfer

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Assessing
    Assessing --> Preparing
    Assessing --> Rejected
    Preparing --> Shadowing
    Shadowing --> ReverseShadow
    ReverseShadow --> AcceptanceReview
    AcceptanceReview --> Preparing: gaps remain
    AcceptanceReview --> CutoverApproved: criteria pass
    CutoverApproved --> Cutover
    Cutover --> Hypercare
    Hypercare --> Completed: stable and access reconciled
    Hypercare --> Remediation: issue found
    Remediation --> Hypercare
    Cutover --> Reverted: unsafe transfer
    Reverted --> Preparing
    Rejected --> [*]
    Completed --> [*]
```

Các trạng thái phải phản ánh việc đã xảy ra. Ví dụ, `Completed` chỉ được đặt khi owner, catalog, quyền, on-call, cost center và audit đã được đối soát; không đặt chỉ vì hai team đã nhấn nút approve.

## API và tự động hóa quy trình bàn giao

Một API self-service có thể cung cấp các operation:

| Endpoint minh họa | Mục đích |
| --- | --- |
| `POST /v1/service-transfers` | Tạo transfer request |
| `GET /v1/service-transfers/{id}` | Xem phạm vi, trạng thái và action items |
| `POST /v1/service-transfers/{id}/inventory` | Khởi chạy hoặc xác nhận inventory |
| `POST /v1/service-transfers/{id}/approvals` | Ghi quyết định phê duyệt |
| `POST /v1/service-transfers/{id}/acceptance` | Ghi kết quả acceptance của team mới |
| `POST /v1/service-transfers/{id}/cutover` | Thực hiện cutover khi đủ điều kiện |
| `POST /v1/service-transfers/{id}/complete` | Đóng transfer sau reconciliation |
| `POST /v1/service-transfers/{id}/cancel` | Hủy transfer theo quyền và policy |

API cần kiểm tra caller, service scope, owner hiện tại, owner đích, approval và trạng thái transfer. Client không được tự đặt `status=completed` hoặc thay owner metadata mà bỏ qua workflow. Các bước cấp quyền và thu hồi quyền cần chạy qua identity system tương ứng và trả operation ID để theo dõi.

### Idempotency và partial failure

Một transfer có thể cập nhật nhiều hệ thống. Ví dụ catalog đã đổi owner nhưng on-call schedule chưa cập nhật, hoặc role mới đã cấp nhưng credential cũ chưa revoke. Workflow cần lưu checkpoint theo từng hệ thống, hỗ trợ retry idempotent và có trạng thái partial failure.

Không nên rollback mù quáng mọi thay đổi khi một bước thất bại. Nếu team mới đã xử lý incident hoặc đã deploy release sau cutover, quay lại owner cũ có thể không an toàn. Cần có quyết định remediation dựa trên trạng thái thực tế và người có thẩm quyền.

## Theo dõi giai đoạn hypercare sau cutover

Hypercare là khoảng thời gian hỗ trợ tăng cường ngay sau khi chuyển ownership. Team cũ có thể sẵn sàng tư vấn, nhưng team mới là người thực hiện và chịu trách nhiệm chính theo thỏa thuận.

Trong giai đoạn này, theo dõi:

- incident và alert phát sinh;
- deployment/rollback success;
- lỗi truy cập hoặc thiếu permission;
- action item còn mở;
- dependency hoặc vendor escalation;
- chi phí và resource bất thường;
- quyền cũ chưa thu hồi hoặc grant overlap quá hạn;
- phản hồi của team mới về tài liệu và support model.

Hypercare cần có ngày kết thúc và điều kiện đóng. Nếu kéo dài, cần xác định nguyên nhân: thiếu kiến thức, thiếu quyền, thiếu capacity hay ranh giới trách nhiệm chưa rõ. Không nên để team cũ tiếp tục là owner không chính thức sau khi catalog đã chuyển.

## Rủi ro và cách xử lý

| Rủi ro | Hệ quả | Biện pháp |
| --- | --- | --- |
| Chỉ đổi owner field | Team mới không có quyền hoặc kiến thức vận hành | Transfer workflow có inventory, acceptance và access transition |
| Thiếu resource inventory | Database, bucket hoặc certificate bị bỏ sót | Thu thập từ catalog, cloud inventory và dependency map |
| Chia sẻ credential cũ | Mất khả năng truy vết và khó thu hồi | Rotate, dùng workload identity và secret manager |
| Thu hồi quyền team cũ quá sớm | Không có hỗ trợ khi team mới chưa sẵn sàng | Overlap có thời hạn và cutover criteria |
| Giữ quyền cũ quá lâu | Quyền production không còn cần thiết | Expiry, review và audit grant |
| Team mới không được diễn tập | Incident đầu tiên trở thành buổi học thực tế | Shadow/reverse-shadow và incident simulation |
| Alert không có owner mới | Page bị bỏ lỡ hoặc escalation sai | Cập nhật on-call routing trước cutover |
| Data owner không được tham gia | Vi phạm quyền truy cập hoặc retention | Bắt buộc data/control approval khi cần |
| Không chuyển cost center | Chi phí ghi nhận sai team | Cutover date và FinOps reconciliation |
| Action item không có deadline | Handover kéo dài không kiểm soát | Owner, due date và escalation |
| Đóng transfer khi còn partial failure | Catalog và hệ thống thực tế không đồng nhất | Reconciliation trước khi Completed |
| Không có hypercare | Team mới bị bỏ lại ngay sau cutover | Support window và exit criteria |

## Ví dụ end-to-end: chuyển ledger-api từ payments-core sang payments-platform

Một thay đổi tổ chức chuyển trách nhiệm vận hành `ledger-api` từ team `payments-core` sang `payments-platform`. Service vẫn phục vụ production và phụ thuộc vào PostgreSQL, queue, cache, payment adapter và shared Kubernetes platform.

1. **Request:** team cũ tạo transfer request, khai báo ngày hiệu lực và phạm vi code, runtime, observability, on-call, cost.
2. **Inventory:** IDP liên kết repository, pipeline, image registry, deployment, database, queue, cache, secret reference, dashboard, alert, runbook và cost center.
3. **Dependency review:** hai team xác minh payment adapter thuộc team khác, database platform do platform-data vận hành và data ownership vẫn thuộc payments domain.
4. **Access plan:** team mới nhận repository, CI/CD, deployment và observability scope. Quyền production được cấp theo role; secret mới được tạo/rotate qua secret manager.
5. **Knowledge transfer:** team cũ hướng dẫn release, rollback, database migration, queue lag và incident phổ biến.
6. **Shadow:** team mới tham gia on-call và quan sát một release cùng cách xử lý alert.
7. **Reverse shadow:** team mới tự deploy staging, thực hiện rollback rehearsal và chạy thử truy vấn log/trace trong phạm vi production đã được cấp.
8. **Acceptance:** service owner mới xác nhận SLO, alert route, runbook, backup/restore, resource inventory, budget và escalation.
9. **Cutover:** catalog, CODEOWNERS, on-call schedule, cost center và owner metadata chuyển theo thời điểm đã thống nhất.
10. **Hypercare:** team cũ hỗ trợ trong 7 ngày theo quyền tạm thời và kênh escalation đã ghi.
11. **Access reconciliation:** sau hypercare, quyền overlap của team cũ được thu hồi; workload identity vẫn hoạt động và không dùng credential cá nhân.
12. **Close:** IDP xác nhận không còn action item blocker, audit record đầy đủ và transfer được đánh dấu completed.

Nếu trong hypercare xảy ra lỗi queue backlog, team mới là người xử lý theo runbook; team cũ tư vấn về lịch sử và các failure mode. Nếu nguyên nhân thuộc broker platform, escalation chuyển tới `platform-data`. Ranh giới này giúp service owner mới chủ động mà không nhận nhầm trách nhiệm của dependency owner.

## Chỉ số đánh giá chất lượng handover

| Chỉ số | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| Time to transfer | Thời gian từ request tới completed | Tìm điểm nghẽn trong inventory, approval hoặc training |
| Acceptance pass rate | Tỷ lệ transfer đạt acceptance ở lần review đầu | Đánh giá chất lượng chuẩn bị |
| Ownership coverage | Tỷ lệ service có owner/team contact hợp lệ | Phát hiện service orphan |
| Access readiness | Tỷ lệ quyền cần thiết hoạt động trước cutover | Tránh thiếu quyền trong vận hành |
| Stale access rate | Tỷ lệ quyền cũ còn tồn tại sau overlap | Đo hiệu quả thu hồi quyền |
| Runbook validation | Tỷ lệ runbook đã được team mới thực hành | Đánh giá khả năng vận hành thực tế |
| Post-transfer incident rate | Incident trong giai đoạn hypercare | Phát hiện gap trong bàn giao |
| Action item closure | Tỷ lệ action được đóng đúng hạn | Kiểm soát rủi ro còn mở |
| Cost attribution accuracy | Tỷ lệ resource/chi phí được gán đúng owner | Đảm bảo trách nhiệm ngân sách |
| Dependency ownership coverage | Tỷ lệ dependency có owner và escalation | Giảm khoảng trống hỗ trợ |

Không nên tối ưu để transfer hoàn tất nhanh bằng cách rút ngắn shadow hoặc bỏ acceptance. Một transfer mất thêm vài ngày để xác minh restore và quyền production có thể giảm đáng kể rủi ro vận hành. Nên xem thời gian cùng chất lượng acceptance, incident và stale access.

## Checklist trước và sau cutover

Trước cutover:

- service, resource và dependency inventory đã được xác minh;
- owner hiện tại, owner mới và approver được ghi nhận;
- scope chuyển giao và phần vẫn thuộc owner khác được phân định;
- repository, pipeline, runtime và IaC access hoạt động;
- workload identity, secret, certificate và credential được chuyển/rotate;
- SLO, dashboard, alert, on-call và runbook được bàn giao;
- team mới hoàn thành shadow/reverse-shadow hoặc exercise phù hợp;
- backup/restore, migration và recovery được xác minh;
- data classification, retention và control owner được xác nhận;
- cost center, budget, quota và recurring resource được cập nhật;
- acceptance criteria đạt hoặc gap được chấp nhận có điều kiện;
- overlap window, cutover owner và rollback/escalation path rõ ràng.

Sau cutover:

- catalog và team directory phản ánh owner mới;
- on-call và escalation route gửi đúng team;
- deployment, observability và operational permission hoạt động;
- quyền cũ được thu hồi hoặc chuyển thành grant hỗ trợ có expiry;
- credential cũ được rotate/revoke khi phù hợp;
- action item và exception có owner/deadline;
- hypercare kết thúc theo tiêu chí;
- transfer record và audit được lưu đầy đủ.

Chuyển chủ sở hữu dịch vụ là quá trình chuyển cả trách nhiệm lẫn khả năng thực hiện trách nhiệm đó. Khi IDP kết nối inventory, quyền, runbook, SLO, dependency, dữ liệu và chi phí vào một workflow có acceptance rõ ràng, team mới có thể tiếp nhận dịch vụ một cách chủ động, team cũ rời khỏi phạm vi đúng lúc và tổ chức giữ được tính liên tục trong vận hành.
