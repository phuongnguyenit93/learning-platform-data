# Xây tiêu chí lựa chọn từ hành trình người dùng và yêu cầu tích hợp

Lựa chọn giải pháp cho Internal Developer Platform (IDP) không nên bắt đầu bằng việc so sánh danh sách sản phẩm hoặc chọn công cụ đang phổ biến. Platform team cần hiểu developer đang cố hoàn thành công việc gì, các bước hiện tại bị cản trở ở đâu và hệ thống nào phải phối hợp để tạo ra kết quả. Từ hành trình đó, team mới xác định yêu cầu, ranh giới tích hợp, tiêu chí đánh giá và bằng chứng cần thu thập.

Một giải pháp có giao diện đẹp nhưng không tích hợp được với source control, identity, CI/CD, cloud provisioning hoặc service catalog hiện tại có thể làm quy trình phức tạp hơn. Ngược lại, một nền tảng có nhiều connector nhưng không hỗ trợ hành trình developer thực sự cần cũng khó tạo adoption. Quyết định tốt cần cân bằng trải nghiệm, mức độ phù hợp, khả năng tích hợp, bảo mật, độ tin cậy, chi phí vòng đời và khả năng thay đổi trong tương lai.

Bài viết trình bày cách chuyển hành trình người dùng thành yêu cầu có thể kiểm chứng, mô tả integration contract, so sánh các hướng build/buy/adapt/compose, xây dựng tiêu chí và trọng số, kiểm tra fit-gap, thực hiện proof of concept (PoC), tính total cost of ownership (TCO), đánh giá lock-in và ghi lại quyết định. Ví dụ xuyên suốt là lựa chọn giải pháp giúp developer tạo một service mới, đăng ký catalog, cấp môi trường và triển khai staging.

## Bắt đầu từ quyết định cần đưa ra

Trước khi thu thập sản phẩm để so sánh, cần viết rõ quyết định. Một câu hỏi như “Chúng ta nên dùng công cụ IDP nào?” quá rộng vì không nêu người dùng, phạm vi capability, hệ thống hiện hữu và kết quả mong muốn.

Một câu hỏi tốt hơn có thể là: “Giải pháp nào giúp team backend tạo service Go mới từ một yêu cầu đã được validate, tự động tạo repository và pipeline, đăng ký service catalog, cấp namespace staging và xác minh deployment, đồng thời tích hợp với identity, Git và Kubernetes hiện có?”

### Xác định decision boundary

Ghi rõ:

- **Decision owner:** ai chịu trách nhiệm đưa ra quyết định cuối cùng?
- **Users:** developer, tech lead, platform operator, security, SRE hay finance?
- **Capability scope:** journey hoặc capability nào cần giải quyết?
- **System boundary:** hệ thống nào thuộc giải pháp, hệ thống nào là dependency hiện hữu?
- **Constraints:** policy, data residency, network, identity, procurement, deadline và budget nào bắt buộc?
- **Decision horizon:** giải pháp được đánh giá cho pilot, production hay roadmap nhiều năm?
- **Success evidence:** bằng chứng nào cho thấy giải pháp phù hợp?

Phạm vi rõ giúp tránh so sánh một sản phẩm portal hoàn chỉnh với một thư viện API đơn lẻ như thể chúng thay thế trực tiếp cho nhau. Nếu các lựa chọn giải quyết những phần khác nhau, hãy chia thành capability layer hoặc tổ hợp giải pháp.

### Phân biệt problem, requirement và solution

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Problem | Developer đang gặp khó khăn gì? | Tạo service mới cần nhiều ticket và nhập lại metadata |
| User outcome | Developer cần đạt kết quả nào? | Có repository, pipeline và staging deployment sẵn sàng |
| Requirement | Điều kiện nào giải pháp phải đáp ứng? | Một request tạo được operation có thể theo dõi và retry an toàn |
| Constraint | Điều gì không được vi phạm? | Phải dùng corporate identity và không lưu secret trong portal |
| Solution option | Có cách nào đáp ứng? | Mua platform, mở rộng catalog hiện tại hoặc compose API và workflow |

Không đưa tên sản phẩm vào requirement nếu chưa có lý do. “Phải dùng Product X” là một quyết định hoặc constraint, không phải nhu cầu người dùng. Nếu đã có quyết định đó, ghi nhận như assumption để tránh giả vờ rằng việc đánh giá vẫn trung lập.

## Khám phá hành trình người dùng

Hành trình người dùng mô tả công việc từ trigger đến outcome. Nó cho thấy các điểm chờ, handoff, thao tác lặp, quyết định và hệ thống tham gia. Đây là cơ sở để xác định giải pháp cần làm gì và cần tích hợp ở đâu.

### Chọn actor và job-to-be-done

Một journey thường có nhiều actor. Với hành trình tạo service, developer là người khởi tạo; team owner xác nhận ownership; security/policy engine đánh giá quyền; platform workflow provision tài nguyên; SRE vận hành shared capability.

Mô tả job theo ngôn ngữ công việc:

> Khi team cần một service mới, developer muốn tạo service theo chuẩn của tổ chức, biết trạng thái từng bước và có thể bắt đầu phát triển ngay khi môi trường staging được xác minh.

Job này không phụ thuộc vào việc tổ chức dùng portal, CLI hay API. Nó tập trung vào kết quả mà người dùng cần.

### Lập bản đồ current journey

Ghi lại từng bước thực tế:

1. Developer tìm tài liệu và chọn mẫu phù hợp.
2. Tạo repository hoặc sao chép project mẫu.
3. Nhập owner, project, environment và metadata vào catalog/ticket.
4. Chờ approval hoặc nhờ platform team kiểm tra.
5. Yêu cầu namespace, database, secret và network.
6. Cấu hình CI/CD và quyền truy cập repository.
7. Build artifact, deploy staging và xử lý lỗi.
8. Kiểm tra service health, catalog ownership và support path.

Ở mỗi bước, ghi actor, input/output, hệ thống, thời gian active, thời gian chờ, lỗi thường gặp và bằng chứng hoàn tất. Phân biệt thời gian người dùng thao tác với thời gian chờ approval hoặc provider.

```mermaid
flowchart TD
    A[Developer cần service mới] --> B[Tìm tài liệu và template]
    B --> C[Tạo repository và điền metadata]
    C --> D[Gửi catalog / resource request]
    D --> E[Chờ owner hoặc platform approval]
    E --> F[Provision namespace và dependency]
    F --> G[Cấu hình pipeline và identity]
    G --> H[Build và deploy staging]
    H --> I[Kiểm tra rollout và health]
    I --> J[Service sẵn sàng]
```

### Xác định target journey

Target journey có thể bắt đầu từ portal hoặc CLI, nhưng cần giữ các bước kiểm soát:

- chọn golden path theo workload;
- nhập metadata một lần;
- validate owner, naming, policy và dependency;
- tạo repository, pipeline và catalog record;
- provision resource theo profile được phép;
- theo dõi operation và retry an toàn;
- xác minh deployment và health;
- trả về resource link, evidence, owner và next step.

Giải pháp không nhất thiết tự động hóa mọi bước. Với quyết định production nhạy cảm, approval của con người có thể là yêu cầu hợp lệ. Mục tiêu là giảm thao tác không tạo giá trị và làm rõ handoff, không bỏ qua control bắt buộc.

### Phân loại journey và biến thể

Một hành trình có thể có biến thể theo:

- greenfield service hoặc migration;
- API, worker, batch hoặc event consumer;
- development, staging hoặc production;
- dữ liệu public, internal hoặc nhạy cảm;
- workload stateless hoặc có database;
- team mới với platform hoặc team đã có automation;
- một region hoặc multi-region.

Không gom mọi biến thể vào một requirement chung nếu chúng có policy, integration hoặc acceptance khác nhau. Xác định profile chính cho lựa chọn đầu tiên và ghi các biến thể nằm ngoài phạm vi.

## Chuyển hành trình thành yêu cầu có thể kiểm chứng

Requirement tốt mô tả hành vi hoặc chất lượng cần đạt, có mức ưu tiên, owner và cách kiểm tra. Tránh yêu cầu mơ hồ như “dễ dùng”, “tích hợp tốt” hoặc “enterprise-ready” mà không có tiêu chí quan sát.

### Functional requirements

Functional requirements mô tả việc giải pháp phải làm:

- khám phá template/golden path theo loại service;
- thu thập và validate service metadata;
- kiểm tra owner, project, environment và naming;
- tạo repository hoặc mở pull request từ template;
- tạo pipeline và cấu hình build/test;
- provision namespace và resource profile;
- liên kết secret reference và workload identity;
- đăng ký service catalog và dependency;
- khởi chạy deployment và theo dõi operation;
- hiển thị trạng thái, lỗi, evidence và next action;
- hỗ trợ update, deprecation và lifecycle của template/service.

### Non-functional requirements

| Nhóm | Câu hỏi | Ví dụ tiêu chí có thể kiểm tra |
| --- | --- | --- |
| Availability | Capability cần sẵn sàng khi nào? | Portal/API đáp ứng SLO đã xác định |
| Performance | Thao tác và truy vấn mất bao lâu? | P95 catalog search hoặc request acceptance dưới ngưỡng |
| Scalability | Số team/service/operation tăng thì sao? | Đạt tải dự kiến với queue backlog trong giới hạn |
| Reliability | Lỗi dependency có làm mất operation không? | Retry/idempotency/recovery không tạo duplicate resource |
| Security | Ai có thể làm gì và dữ liệu đi đâu? | SSO, least privilege, audit và secret isolation |
| Usability | Developer có tự hoàn thành journey không? | Tỷ lệ hoàn tất không cần platform intervention |
| Operability | Ai theo dõi và xử lý khi lỗi? | Dashboard, alert, runbook và ownership rõ |
| Portability | Có thể đổi provider/runtime không? | Contract không phụ thuộc implementation không cần thiết |
| Maintainability | Ai nâng cấp và mở rộng? | Có versioning, test và release ownership |
| Accessibility | Người dùng có thể tiếp cận bằng các phương thức cần thiết? | UI/CLI/API phù hợp môi trường sử dụng |

Tiêu chí định lượng cần có scope và điều kiện đo. Ví dụ “99,9% availability” phải nói rõ API nào, cửa sổ đo, loại lỗi bị loại trừ và cách tính. Không so sánh SLO của portal với availability của toàn bộ workflow nếu chúng có boundary khác nhau.

### Phân loại MoSCoW hoặc mức ưu tiên

- **Must:** điều kiện bắt buộc để journey an toàn và hoàn tất.
- **Should:** quan trọng nhưng có workaround chấp nhận được trong pilot.
- **Could:** cải thiện trải nghiệm hoặc hiệu quả, chưa cần cho lựa chọn đầu tiên.
- **Won't now:** chủ động để ngoài phạm vi hiện tại.

Có thể dùng thêm priority score theo impact, frequency và confidence. Tuy nhiên, security, compliance, data ownership hoặc integration contract bắt buộc nên là hard constraint thay vì bị bù điểm bởi tính năng khác.

### Viết acceptance criteria

Ví dụ requirement: “Developer có thể tạo service từ golden path và theo dõi provisioning.” Acceptance criteria:

- request hợp lệ tạo một operation ID duy nhất;
- gửi lại cùng idempotency key không tạo operation/resource thứ hai;
- owner và service metadata được validate trước khi provision;
- trạng thái hiển thị riêng operation, resource và health;
- partial failure liệt kê resource đã tạo và bước cần xử lý;
- developer có thể tìm log/evidence qua correlation ID;
- terminal success chỉ được hiển thị sau khi deployment postcondition đạt.

Acceptance criteria biến yêu cầu thành test có thể chạy trong PoC và production acceptance.

## Xác định yêu cầu tích hợp trước khi so sánh sản phẩm

Tích hợp thường là nơi một giải pháp IDP phù hợp trên slide nhưng thất bại khi đưa vào môi trường thật. Cần xác định hệ thống nào là source of truth, hệ thống nào thực thi action, dữ liệu nào được trao đổi và contract nào phải được giữ.

### Lập integration inventory

| Hệ thống | Vai trò trong journey | Dữ liệu/action | Câu hỏi cần xác minh |
| --- | --- | --- | --- |
| Identity provider | Authentication và group/role | User, group, token, claims | SSO, SCIM/JIT, MFA, token audience và revoke? |
| Source control | Repository và source revision | Repo, branch, PR, webhook | Org boundary, app installation, branch protection? |
| CI/CD | Build, test và deployment workflow | Pipeline, artifact, release status | API, runner model, secret scope, webhook và retry? |
| Service catalog | Ownership và service metadata | Service ID, owner, lifecycle, dependency | Ai là authoritative source cho từng field? |
| Cloud/Kubernetes | Resource provisioning và runtime state | Namespace, database, cluster, rollout | Provider API, quota, policy và observed state? |
| Secrets/KMS | Credential và key lifecycle | Secret reference, token, certificate | Workload identity, rotation, audit và access boundary? |
| Observability | Metrics, logs, traces và alert | Telemetry, health, incident | Correlation, retention, SLO và data access? |
| Ticket/approval | Human decision và exception | Request, approver, state, reason | Workflow, SLA, escalation và audit? |
| Finance/FinOps | Cost allocation và budget | Cost center, usage, chargeback/showback | Resource mapping, effective date và cost basis? |

Integration inventory cần owner kỹ thuật và business owner cho mỗi hệ thống. Không nên giả định một connector “có sẵn” nghĩa là integration đã được hỗ trợ trong phiên bản, license và deployment model đang đánh giá.

### Vẽ data flow và trust boundary

Với mỗi luồng, ghi:

- producer và consumer;
- direction và protocol;
- data classification;
- identity/credential được dùng;
- authorization scope;
- sync/async semantics;
- event ordering, retry và idempotency;
- network path, TLS/mTLS và egress;
- audit, retention và data residency;
- failure mode và owner xử lý.

```mermaid
flowchart LR
    DEV[Developer] -->|SSO| IDP[Identity provider]
    DEV --> PORTAL[IDP portal / API]
    PORTAL -->|validated request| WF[Workflow engine]
    WF -->|create repo| GIT[Source control]
    WF -->|configure build| CI[CI/CD]
    WF -->|provision| CLOUD[Cloud / Kubernetes]
    WF -->|register metadata| CAT[Service catalog]
    WF -->|secret reference| SEC[Secret manager]
    CI -->|artifact digest| REG[Artifact registry]
    CI -->|deploy request| WF
    CLOUD -->|observed state| OBS[Observability]
    OBS --> PORTAL
    CAT --> PORTAL
```

Sơ đồ cần được tinh chỉnh theo kiến trúc thật. Mục đích là làm rõ trust boundary, nơi dữ liệu đi qua và hệ thống nào có quyền thực hiện side effect.

## Đánh giá integration contract

Một integration không chỉ là kết nối mạng thành công. Contract cần mô tả semantics để hai hệ thống hiểu cùng một request, event, state và lỗi.

### API contract

Kiểm tra:

- authentication: OAuth, workload identity, mTLS hoặc cơ chế được phê duyệt;
- authorization: scope, role, resource boundary và delegated access;
- schema: field, type, required/optional, validation;
- semantics: ý nghĩa status, error code và postcondition;
- pagination/filtering và API rate limit;
- timeout, retryability và `Retry-After`;
- idempotency key và conflict behavior;
- versioning, backward compatibility và deprecation;
- audit, correlation ID và support diagnostics.

Một connector gọi được endpoint nhưng không hỗ trợ idempotency có thể tạo resource trùng khi timeout. Một API trả `202 Accepted` không thể được hiểu là resource đã sẵn sàng. Cần kiểm tra behavior, không chỉ endpoint availability.

### Event và webhook contract

Nếu integration dùng event, cần đánh giá:

- event ID và schema version;
- publisher identity và signature;
- delivery semantics at-least-once hoặc best-effort;
- ordering guarantee và partition key;
- deduplication và replay handling;
- retry/backoff và dead-letter queue;
- schema evolution và unknown field behavior;
- event time so với ingestion time;
- consumer ownership và recovery process.

Đặc biệt, event có thể đến trùng hoặc sai thứ tự. Consumer cần version check và idempotent handler. Không coi webhook delivery một lần là bảo đảm nếu provider không cam kết điều đó.

### Data contract và source of truth

Với mỗi field, xác định nguồn chuẩn. Ví dụ:

| Field | Nguồn có thẩm quyền | Vai trò của IDP |
| --- | --- | --- |
| User identity | Corporate IdP/HR system theo field | Đọc và map principal |
| Team membership | Directory/group authority | Dùng để authorize và hiển thị |
| Service owner | Service catalog hoặc ownership registry đã chọn | Validate và hiển thị owner |
| Repository URL | Source control | Lưu reference và trạng thái sync |
| Deployment desired state | Git/config hoặc release system theo mô hình | Gửi request/hiển thị revision |
| Runtime observed state | Cluster/provider controller | Đọc và tổng hợp evidence |
| Cost allocation | FinOps ledger/policy engine | Hiển thị và liên kết explanation |

Nếu hai hệ thống cùng có thể sửa một field, cần quy tắc conflict resolution, effective date và audit. Tránh để portal trở thành nguồn chuẩn mới cho mọi metadata chỉ vì nó là giao diện trung tâm.

### Identity và delegated authorization

Đánh giá giải pháp có phân biệt user identity, service identity và workload identity hay không. Một portal có thể thực hiện thao tác thay mặt developer; cần lưu actor, delegated context, approver và operation ID. Không dùng một admin token dùng chung cho mọi team nếu có thể giới hạn theo user/team/resource.

Các tiêu chí cần kiểm tra:

- SSO và MFA;
- group/role synchronization;
- service principal hoặc workload federation;
- token audience và scope;
- credential rotation/revocation;
- audit ai yêu cầu, ai phê duyệt và ai thực thi;
- quyền theo environment và data classification;
- break-glass và emergency access.

### Network và data residency

Giải pháp có thể cần kết nối private network, proxy, private registry hoặc cluster trong nhiều region. Xác định nơi control plane và metadata được lưu, nơi plugin thực thi, log/telemetry đi đâu và vendor/subprocessor nào có thể truy cập dữ liệu.

Kiểm tra TLS/mTLS, egress allowlist, DNS, firewall, proxy support, certificate rotation và khả năng vận hành khi kết nối gián đoạn. Một connector cần inbound public webhook có thể không phù hợp với network policy hiện tại nếu không có phương án bảo vệ.

### Integration lifecycle

Connector cần có versioning, health check, rate limit, retry, alert, owner, support và deprecation policy. Cần biết ai nâng connector khi API đích đổi, ai xử lý credential expiry và cách khôi phục khi integration bị revoke.

## So sánh các hướng giải pháp

Thông thường có bốn hướng chính: build, buy, adapt hoặc compose. Chúng có thể kết hợp theo capability layer.

### Build

Tự phát triển portal, workflow engine, API hoặc plugin.

Phù hợp khi:

- journey có yêu cầu đặc thù tạo lợi thế nội bộ;
- integration hoặc governance không được giải pháp hiện có đáp ứng;
- tổ chức có năng lực phát triển và vận hành lâu dài;
- cần kiểm soát sâu data model, policy hoặc user experience.

Rủi ro: thời gian xây dựng, chi phí bảo trì, thiếu feature phụ trợ, phụ thuộc nhân sự và tự chịu trách nhiệm security/reliability.

### Buy

Mua sản phẩm thương mại hoặc managed service.

Phù hợp khi:

- capability phổ biến và có sản phẩm trưởng thành;
- vendor có integration, support, roadmap và SLA phù hợp;
- thời gian triển khai quan trọng;
- chi phí subscription thấp hơn chi phí tự xây/vận hành trong TCO.

Rủi ro: license/seat/usage cost, data residency, vendor roadmap, hạn chế customization, lock-in và chi phí thoát.

### Adapt

Mở rộng hoặc cấu hình nền tảng/tool hiện có như source control portal, service catalog, workflow engine hoặc CI/CD platform.

Phù hợp khi:

- tổ chức đã vận hành tool và có owner;
- API/extension point đủ ổn định;
- journey có thể hoàn thiện mà không tạo quá nhiều custom code;
- reuse identity, audit và operational model hiện có.

Rủi ro: extension bị giới hạn, upgrade conflict, phụ thuộc plugin ecosystem hoặc biến công cụ hiện tại thành monolith.

### Compose

Kết hợp nhiều capability chuyên biệt qua API/event contract, ví dụ portal + catalog + workflow engine + IaC controller + CI/CD.

Phù hợp khi:

- không có một sản phẩm đáp ứng toàn bộ journey;
- các hệ thống hiện hữu đã làm tốt từng phần;
- platform team có năng lực integration và observability;
- cần thay thế từng component độc lập.

Rủi ro: nhiều integration boundary, ownership phân tán, failure propagation và trải nghiệm không nhất quán nếu thiếu orchestration.

### So sánh tổng quát

| Hướng | Time to initial value | Control/customization | Operational burden | Lock-in profile |
| --- | --- | --- | --- | --- |
| Build | Thường dài hơn | Cao | Tổ chức chịu phần lớn | Internal code/knowledge/personnel |
| Buy | Có thể nhanh nếu fit tốt | Theo khả năng sản phẩm | Chia sẻ với vendor nhưng vẫn cần owner | Vendor data/API/workflow |
| Adapt | Trung bình hoặc nhanh nếu extension phù hợp | Trung bình | Phụ thuộc tool owner và extension | Tool/plugin ecosystem |
| Compose | Tùy số integration | Cao ở cấp kiến trúc | Cao hơn nếu contract không chuẩn hóa | Phân tán qua nhiều provider |

Không có hướng nào luôn tốt nhất. Quyết định có thể là buy catalog capability, adapt workflow hiện tại và build một adapter nhỏ cho hệ thống nội bộ; cần đánh giá theo journey và capability, không theo nhãn giải pháp.

## Xây dựng bộ tiêu chí lựa chọn

Tiêu chí phải xuất phát từ requirement và decision boundary. Nên phân biệt hard gate với weighted criteria để một điểm số cao không che lấp điều kiện bắt buộc bị vi phạm.

### Hard gates

Ví dụ hard gate:

- hỗ trợ corporate identity và authorization model bắt buộc;
- đáp ứng data residency/classification policy;
- không lưu hoặc lộ secret ngoài approved boundary;
- tích hợp được với source control và runtime target bắt buộc;
- có audit trail cho privileged action;
- có cách xử lý operation timeout, duplicate và partial failure;
- có owner/support model đáp ứng yêu cầu production;
- đáp ứng license/procurement/compliance constraints.

Nếu một lựa chọn không đạt hard gate, ghi `not eligible` hoặc yêu cầu remediation có owner/deadline. Không cộng điểm UX hoặc giá rẻ để bù.

### Weighted criteria

| Nhóm tiêu chí | Câu hỏi đánh giá | Ví dụ trọng số |
| --- | --- | ---: |
| Journey fit | Có hoàn thành trọn hành trình và hỗ trợ exception path không? | 20% |
| Integration fit | Contract, identity, API/event và data mapping có phù hợp không? | 20% |
| Security/governance | Permission, audit, policy và trust controls tốt đến đâu? | 15% |
| Operability/reliability | Monitoring, recovery, support, SLO và lifecycle ra sao? | 15% |
| Developer experience | Discoverability, usability, feedback và self-service thế nào? | 10% |
| Extensibility/portability | Có thể thay đổi, mở rộng và di chuyển không? | 8% |
| TCO/value | Tổng chi phí vòng đời so với giá trị đạt được? | 8% |
| Delivery risk/time | Có thể đưa vào pilot đúng thời gian và với nguồn lực hiện có? | 4% |
| **Tổng** |  | **100%** |

Trọng số chỉ là ví dụ. Trước khi chấm, stakeholder cần thống nhất trọng số và định nghĩa từng mức điểm. Không thay trọng số sau khi đã biết lựa chọn nào đang dẫn đầu nếu không ghi lý do và tính lại toàn bộ phương án.

### Thang điểm có anchor

Một thang 1–5 có thể định nghĩa:

| Điểm | Ý nghĩa |
| ---: | --- |
| 1 | Không đáp ứng; cần workaround lớn hoặc không có bằng chứng |
| 2 | Đáp ứng một phần; gap đáng kể, rủi ro hoặc custom work cao |
| 3 | Đáp ứng yêu cầu chính; có gap có thể quản lý |
| 4 | Đáp ứng tốt; integration và vận hành đã được chứng minh |
| 5 | Đáp ứng đầy đủ, có evidence mạnh và ít dependency bổ sung |

Điểm cần kèm evidence link, assumption, confidence và owner xác minh. Không cho điểm 5 chỉ vì vendor nói có feature; cần demo hoặc PoC trên use case thực tế.

### Fit-gap analysis

Với từng requirement, phân loại:

- **Native fit:** có sẵn và đáp ứng contract;
- **Configurable fit:** cần cấu hình trong capability được hỗ trợ;
- **Extension fit:** cần plugin/adapter/custom code;
- **Process workaround:** phải thay đổi quy trình hoặc yêu cầu người dùng làm thêm;
- **Gap:** không đáp ứng hoặc cần thay đổi lớn.

Ghi thêm mức độ effort, owner, upgrade impact, supportability và security review cho mỗi gap. Một giải pháp có nhiều extension fit có thể phù hợp nhưng chi phí bảo trì phải được đưa vào TCO.

## Đánh giá kiến trúc và integration fit

Ngoài feature checklist, cần đánh giá giải pháp có khớp với kiến trúc và operating model của tổ chức không.

### Architecture fit

- control plane nằm ở đâu và ai vận hành;
- data plane/plugin/runner chạy ở đâu;
- có hỗ trợ private deployment hoặc hybrid topology không;
- multi-tenancy và tenant isolation thế nào;
- API gateway, event bus và policy engine tích hợp ra sao;
- có hỗ trợ region/cluster/environment boundary;
- scaling model và failure domain là gì;
- có thể export data/config và migrate khỏi nền tảng không.

### Integration fit matrix

| Integration | Native connector | API/event coverage | Auth model | Operational ownership | PoC evidence |
| --- | --- | --- | --- | --- | --- |
| Identity | Có/Không/Partial | Groups, roles, lifecycle | OIDC/OAuth/SCIM/workload identity | Team identity | Login, revoke, group change |
| Source control | Có/Không/Partial | Repo, PR, webhook | App installation/OAuth | Developer platform + Git owner | Repo create, permission, webhook replay |
| CI/CD | Có/Không/Partial | Pipeline, artifact, status | Service identity | CI owner | Build, failure, retry, deploy |
| Catalog | Có/Không/Partial | Metadata, ownership, dependency | Scoped API | Catalog owner | Create/update/read and source-of-truth |
| Runtime/cloud | Có/Không/Partial | Provision, observe, delete | Workload/service identity | Infrastructure owner | Idempotent provision and observed state |
| Secrets | Có/Không/Partial | Reference, rotation, audit | Workload identity | Security/secrets owner | No secret leakage, revoke/rotate |
| Observability | Có/Không/Partial | Logs, metrics, traces, health | Scoped read/API | SRE/observability | Correlation and stale status |

“Native connector” không tự động bằng “fit”. Cần kiểm tra connector hỗ trợ đúng phiên bản, authentication, field mapping, event semantics và failure behavior trong môi trường thực tế.

### Failure-mode fit

Hãy thử các trường hợp:

- identity provider unavailable;
- Git API timeout sau khi repository đã tạo;
- webhook gửi trùng hoặc sai thứ tự;
- cloud API rate limit;
- secret manager revoke credential;
- catalog update conflict;
- deployment operation accepted nhưng rollout chưa hoàn tất;
- plugin/connector version không tương thích;
- một integration bị mất mạng trong khi workflow đang chạy.

Giải pháp cần hiển thị trạng thái trung thực, retry an toàn, giữ operation history và có recovery path. Một demo happy path không chứng minh integration đủ tin cậy cho production.

## Đánh giá security, governance và trust

IDP có quyền tạo resource, truy cập repository, gọi API và khởi chạy deployment. Lựa chọn giải pháp cần đánh giá cả control plane, plugin, connector, build system và runtime permission.

### Security criteria

- SSO, MFA và lifecycle identity;
- RBAC/ABAC và least privilege;
- delegated user action so với machine identity;
- secret management, rotation và redaction;
- encryption in transit/at rest;
- audit log có actor, resource, operation và correlation;
- tenant/environment isolation;
- plugin sandbox và egress control;
- signed artifact, provenance và dependency scanning;
- vulnerability response và patch cadence;
- backup, recovery và incident support.

### Governance criteria

- ai sở hữu template, plugin và integration;
- ai approve policy và exception;
- versioning/deprecation/retirement;
- data retention và export;
- audit evidence và legal hold nếu cần;
- vendor/subprocessor access;
- support tier, escalation và incident notification;
- khả năng disable hoặc revoke component bị compromise.

Security questionnaire hoặc chứng chỉ vendor có thể là evidence ban đầu, nhưng không thay thế test permission và data flow trong context thực tế. Đặc biệt, cần xác minh plugin hoặc hosted control plane có thể truy cập dữ liệu gì và ai có quyền quản trị.

## Proof of concept có mục tiêu

PoC nên kiểm tra những giả định có rủi ro cao nhất, không phải trình diễn mọi tính năng của sản phẩm. Một PoC có phạm vi rõ giúp so sánh lựa chọn dựa trên evidence.

### Chọn giả định cần kiểm chứng

Ví dụ:

- giải pháp có thể dùng corporate SSO và group mapping đúng;
- tạo repository và pipeline bằng service identity có scope hẹp;
- provision namespace qua API hiện có;
- operation có idempotency khi client retry sau timeout;
- catalog metadata được ghi đúng source of truth;
- deployment status phản ánh observed state;
- plugin không đọc được secret ngoài scope;
- có thể export metadata và workflow definition khi rời sản phẩm.

Ưu tiên giả định có xác suất sai hoặc tác động lớn. Nếu license cost là rủi ro lớn, PoC cũng cần xác minh pricing unit và scaling assumptions.

### PoC test plan

| Test | Cách thực hiện | Evidence/acceptance |
| --- | --- | --- |
| User journey | Developer mới tạo service từ đầu tới staging | Journey hoàn tất, steps và time được ghi |
| Identity | Login, group change, revoke access | Quyền được cập nhật trong SLA đã định |
| Source control | Tạo repo, branch protection, webhook | Repo đúng owner, event có signature/dedup |
| CI/CD | Build/test và tạo artifact | Digest, log, failure/retry behavior |
| Provisioning | Tạo namespace/resource | Operation ID, resource ID, idempotent retry |
| Catalog | Đăng ký owner và dependency | Field đúng authority, conflict được xử lý |
| Secrets | Cấp reference và rotate/revoke | Secret không lộ trong log/portal |
| Deployment | Deploy staging và verify rollout | Desired/observed state và health evidence |
| Failure recovery | Inject timeout và dependency outage | Workflow recover, không tạo duplicate |
| Export/exit | Export config, metadata và audit | Dữ liệu đọc được ở định dạng đã thỏa thuận |

### PoC không phải production rollout

PoC có thể dùng test tenant, fake credential và workload không nhạy cảm. Ghi rõ điều gì chưa được kiểm chứng: scale, HA, DR, production support, compliance review, data residency hoặc operational staffing. Không biến “PoC thành công” thành “đã sẵn sàng production” nếu còn gate chưa đạt.

### So sánh cùng điều kiện

Nếu đánh giá nhiều sản phẩm, dùng cùng journey, test data, workload profile và acceptance criteria. Ghi phiên bản sản phẩm, cấu hình, connector/license và mức hỗ trợ vendor trong PoC. Nếu một lựa chọn được vendor engineer hỗ trợ sát còn lựa chọn khác tự triển khai, phải ghi nhận khác biệt này.

## Tính total cost of ownership

Giá license hoặc phí subscription chỉ là một phần chi phí. TCO cần bao gồm triển khai, tích hợp, vận hành, thay đổi, hỗ trợ và thoát khỏi giải pháp.

### Các thành phần TCO

| Nhóm | Chi phí cần tính |
| --- | --- |
| License/subscription | Seat, active user, service, environment, feature tier, API call hoặc usage fee |
| Infrastructure | Compute, storage, network, database, backup, logging và monitoring |
| Implementation | Setup, migration, connector, customization, data import |
| Integration maintenance | API changes, credential rotation, webhook, schema evolution |
| Operations | On-call, upgrades, incident response, capacity và support |
| Security/compliance | Review, audit, scan, penetration test và evidence retention |
| Training/adoption | Documentation, onboarding, office hour và change management |
| Opportunity cost | Platform engineer time và developer time bị tiêu tốn |
| Exit/migration | Export, rewrite adapter, chuyển workflow/data và dual-run |

### TCO theo thời gian

Có thể tính theo 3 năm hoặc 5 năm tùy horizon:

`TCO = initial_cost + sum(periodic_license + infrastructure + operations + integration_maintenance + support + change_cost) + exit_cost`

Nếu so sánh các phương án có thời điểm chi phí khác nhau, cân nhắc discount rate hoặc net present value theo phương pháp Finance chấp nhận. Ghi rõ assumption về số developer, service, operation volume và growth rate.

### Chi phí theo unit economics

Ngoài tổng TCO, xem:

- cost per active developer;
- cost per managed service;
- cost per successful provisioning journey;
- cost per deployment;
- cost per integration/connector;
- platform support hours per 100 journeys.

Unit economics giúp thấy giải pháp có hiệu quả khi adoption tăng hay chi phí tăng tuyến tính theo user/operation. Không chọn mẫu số chỉ để phương án trông rẻ; cần cùng scope và quality level.

### Hidden cost và pricing risk

Hỏi rõ:

- user inactive có bị tính seat không;
- service account, bot và contractor có tính license không;
- API call, workflow run, storage hoặc plugin có giới hạn/overage không;
- production/non-production có tier khác nhau không;
- premium connector hoặc support tier có tính thêm không;
- price có thay đổi theo region hoặc data egress không;
- vendor có quyền thay đổi pricing hoặc deprecate feature thế nào.

Đánh giá sensitivity theo adoption thấp, expected và cao. Một giải pháp có giá ban đầu thấp nhưng tăng mạnh theo API calls có thể trở nên đắt khi self-service thành công.

## Đánh giá extensibility, portability và lock-in

Một lựa chọn tốt cần đáp ứng hiện tại và cho phép thay đổi khi nhu cầu phát triển. Lock-in không chỉ là dữ liệu không export được; còn có workflow definition, plugin API, policy model, identity mapping, event schema và kỹ năng vận hành.

### Các dạng lock-in

- **Data lock-in:** metadata, audit, workflow history không export đầy đủ.
- **API lock-in:** logic phụ thuộc API proprietary hoặc schema khó thay thế.
- **Workflow lock-in:** business process chỉ chạy trong engine/vendor format.
- **Extension lock-in:** plugin phải viết bằng SDK hoặc runtime riêng.
- **Identity lock-in:** permission và principal mapping khó chuyển.
- **Operational lock-in:** chỉ vendor mới có thể debug/upgrade hoặc restore.
- **Commercial lock-in:** pricing, renewal hoặc contract tạo chi phí chuyển đổi cao.

### Tiêu chí portability

- export service metadata và dependency;
- export template, pipeline và workflow definition;
- API có versioning và tài liệu rõ;
- hỗ trợ standard protocol/format khi phù hợp;
- có thể thay connector mà không đổi toàn bộ journey;
- giữ source of truth ở hệ thống phù hợp;
- có backup/restore và test migration;
- có exit assistance, data deletion và audit export.

Không cần tránh mọi proprietary feature. Nếu feature tạo giá trị rõ, có thể chấp nhận lock-in có chủ đích. Điều quan trọng là hiểu chi phí, phạm vi và cách giảm rủi ro trước khi ký hoặc xây sâu.

### Adapter boundary

Nếu compose nhiều hệ thống hoặc dùng vendor platform, có thể đặt adapter layer cho các integration quan trọng. Adapter giúp giữ contract nội bộ ổn định khi provider API thay đổi. Tuy nhiên, không nên xây abstraction quá sớm cho mọi API; chỉ tạo boundary khi có nhu cầu thay thế, kiểm thử hoặc chuẩn hóa thực tế.

## Ra quyết định và ghi lại rationale

Lựa chọn giải pháp thường liên quan nhiều stakeholder. Cần có quy trình để tiêu chí, evidence, trade-off và owner được thống nhất.

### Stakeholder tham gia

| Stakeholder | Trách nhiệm trong đánh giá |
| --- | --- |
| Developer/design partner | Xác nhận journey, usability và pain point |
| Platform product owner | Xác định outcome, scope và roadmap |
| Platform engineering | Đánh giá architecture, extensibility và integration |
| Security | Đánh giá identity, permission, data flow và trust |
| SRE/operations | Đánh giá SLO, recovery, support và on-call |
| Enterprise architecture | Kiểm tra fit với architecture principles và system boundaries |
| Procurement/legal | Contract, license, data processing và vendor risk |
| Finance/FinOps | TCO, pricing model, budget và unit economics |
| Application owner | Xác nhận khả năng áp dụng vào workload thực |

Một người hoặc body có thẩm quyền cần chịu trách nhiệm quyết định cuối cùng. Ý kiến stakeholder là input có trọng lượng, nhưng không nên để việc đồng thuận không có owner làm quyết định kéo dài vô hạn.

### Architecture Decision Record (ADR)

ADR ghi lại quyết định, bối cảnh và hệ quả để team sau hiểu vì sao giải pháp được chọn.

```markdown
# ADR-012: Chọn giải pháp orchestration cho service provisioning

## Status
Accepted

## Context
- Developer cần tạo service mới từ golden path.
- Existing systems: corporate IdP, Git, CI/CD, Kubernetes và service catalog.
- Constraints: least privilege, audit, idempotent provisioning.

## Decision
- Dùng workflow engine hiện có để orchestrate.
- Giữ catalog làm authority cho service ownership.
- Xây adapter cho cloud provisioning API.

## Alternatives considered
- Build custom orchestrator.
- Buy full IDP suite.
- Extend current portal without workflow engine.

## Evidence
- Journey PoC results, integration test, security review, TCO model.

## Consequences
- Reuse được identity và workflow operations hiện tại.
- Platform team chịu trách nhiệm adapter và workflow lifecycle.
- Cần theo dõi vendor/API dependency và export path.

## Review triggers
- Workflow volume vượt capacity.
- API/contract không còn đáp ứng requirement.
- TCO hoặc support model thay đổi đáng kể.
```

Nội dung là ví dụ cấu trúc. ADR thực tế phải ghi phương án đã đánh giá, evidence, người phê duyệt, ngày quyết định và trigger xem xét lại. Không ghi `Accepted` trước khi decision owner phê duyệt.

### Ghi lại assumption và open question

Mỗi assumption cần owner, cách kiểm chứng và deadline. Ví dụ “vendor hỗ trợ SCIM group sync” cần được xác minh trên phiên bản/license được mua; “API có idempotency” cần test timeout và retry; “export đầy đủ” cần thử export và import, không chỉ dựa vào tài liệu marketing.

## Ví dụ end-to-end: lựa chọn giải pháp cho hành trình tạo service

Tổ chức muốn developer tạo service Go API mới và deploy staging. Các hệ thống hiện có gồm corporate IdP, Git organization, CI/CD, Kubernetes, secret manager và service catalog.

### 1. Journey và outcome

Developer chọn golden path, nhập service name/owner/environment; IDP validate, tạo repository/pipeline, provision namespace, đăng ký catalog và deploy staging. Terminal success là rollout đã xác minh và service có owner/support link.

### 2. Requirements

- SSO và group-based authorization;
- repo creation qua Git app identity;
- workflow async có idempotency và retry;
- catalog ownership giữ source of truth;
- provisioning qua Kubernetes/cloud API;
- secret reference qua secret manager;
- deployment state lấy từ runtime observed state;
- audit/correlation và support diagnostics;
- developer có thể theo dõi operation và lỗi.

### 3. Các phương án

| Option | Mô tả | Điểm cần xác minh |
| --- | --- | --- |
| A. Build custom | Tự xây portal và workflow orchestration | TCO, time to value, on-call và maintenance |
| B. Buy full suite | Mua IDP product có portal/catalog/workflow | Connector depth, data residency, pricing và export |
| C. Adapt existing tools | Mở rộng portal/catalog hiện có và CI workflow | Có thể hoàn thiện async lifecycle và UX không? |
| D. Compose | Dùng portal/catalog hiện tại, workflow engine và adapter API | Integration ownership, failure handling và consistency |

### 4. Hard gates

Tất cả lựa chọn phải hỗ trợ SSO, least privilege, audit, operation tracking, idempotency cho provisioning và data residency phù hợp. Option nào không đạt thì không đi tiếp nếu không có remediation được phê duyệt.

### 5. Weighted scoring minh họa

Giả sử sau khi xác minh sơ bộ, team chấm theo thang 1–5 và trọng số đã thống nhất:

| Tiêu chí | Trọng số | A: Build | B: Buy | C: Adapt | D: Compose |
| --- | ---: | ---: | ---: | ---: | ---: |
| Journey fit | 20% | 4 | 4 | 3 | 4 |
| Integration fit | 20% | 4 | 3 | 4 | 4 |
| Security/governance | 15% | 4 | 4 | 4 | 4 |
| Operability/reliability | 15% | 2 | 4 | 3 | 3 |
| Developer experience | 10% | 4 | 4 | 3 | 4 |
| Extensibility/portability | 8% | 5 | 2 | 3 | 4 |
| TCO/value | 8% | 2 | 3 | 4 | 3 |
| Delivery risk/time | 4% | 2 | 4 | 4 | 3 |
| **Weighted score / 5** | **100%** | **3,54** | **3,56** | **3,47** | **3,73** |

Điểm giả định chỉ minh họa cách tổ chức đánh giá. Chênh lệch nhỏ không đủ để chọn D nếu evidence yếu hoặc hard gate chưa đạt. Team cần dùng PoC và TCO thực tế để cập nhật score, đồng thời giữ record về độ tin cậy của từng điểm.

### 6. PoC tập trung vào rủi ro tích hợp

Thử cùng một journey trên các option đủ điều kiện: tạo repository, retry request sau timeout, provision namespace, ghi catalog metadata, deploy staging, revoke identity và kiểm tra audit. Với option D, đặc biệt kiểm tra workflow engine và adapter khi cloud API rate limit hoặc webhook gửi trùng.

### 7. Quyết định có điều kiện

Nếu compose option đạt acceptance, team có thể chọn nó vì tận dụng hệ thống đã vận hành và cho phép thay adapter độc lập. Quyết định phải kèm điều kiện: owner workflow/adapter rõ, SLO và runbook được thiết lập, export metadata có thể kiểm chứng và TCO được cập nhật theo adoption. Nếu PoC cho thấy failure recovery hoặc support ownership không đạt, cần iterate hoặc chọn option khác.

### 8. Review sau pilot

Sau một cohort pilot, đo journey completion, time to verified staging, manual intervention, failure/retry, security exception, support effort và cost per successful journey. Dùng kết quả để xác nhận hoặc mở lại quyết định nếu giả định chính không đúng.

## Theo dõi quyết định sau khi triển khai

Lựa chọn giải pháp không kết thúc ở ngày ký hợp đồng hoặc go-live. Cần theo dõi liệu giải pháp có tiếp tục đáp ứng journey và integration contract khi adoption, volume và hệ thống xung quanh thay đổi.

### Metrics sau triển khai

| Nhóm | Metric | Mục đích |
| --- | --- | --- |
| Journey | Completion rate, time to verified outcome | Giải pháp có hoàn thành công việc không? |
| Adoption | Eligible team/service activation và repeat usage | Capability có được dùng đúng đối tượng không? |
| Integration | Connector success, sync lag, API error, webhook replay | Contract có hoạt động ổn định không? |
| Reliability | Operation failure, recovery time, duplicate resource | Workflow có đáng tin không? |
| Security | Permission exception, audit coverage, secret incident | Guardrail có được duy trì không? |
| Operability | Support hours, MTTR, upgrade effort | Chi phí vận hành có chấp nhận được không? |
| Economics | TCO actual, cost per journey, license utilization | Business case có còn đúng không? |
| Portability | Export test, adapter replacement effort | Exit path còn khả thi không? |

### Trigger xem xét lại lựa chọn

- vendor thay đổi pricing hoặc deprecate connector quan trọng;
- API contract không còn đáp ứng semantics cần thiết;
- adoption tăng làm capacity hoặc cost vượt ngưỡng;
- security posture hoặc data residency thay đổi;
- support/SLO không đáp ứng production need;
- platform roadmap thay đổi và có option mới phù hợp hơn;
- exit/export test thất bại;
- custom extension trở thành phần lõi khó nâng cấp.

Review trigger giúp quyết định được quản lý như một tài sản có vòng đời, thay vì một lần chọn công cụ rồi không xem lại.

## Những lỗi lựa chọn giải pháp thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn sản phẩm trước khi hiểu journey | Tối ưu feature thay vì outcome | Bắt đầu từ job-to-be-done và current journey |
| Viết requirement theo tên vendor | So sánh thiên lệch | Mô tả hành vi và acceptance criteria |
| Chỉ demo happy path | Không phát hiện integration failure | Test timeout, retry, revoke, partial failure và recovery |
| Coi connector có sẵn là integration hoàn chỉnh | Thiếu auth, mapping hoặc semantics | Kiểm tra contract/version/license thực tế |
| Không xác định source of truth | Dữ liệu owner/deployment mâu thuẫn | Field-level authority và conflict rule |
| Dùng điểm trung bình thay hard gate | Security hoặc compliance gap bị che | Gate bắt buộc trước weighted scoring |
| Chấm điểm không có evidence | Kết quả chủ quan và khó audit | Evidence link, confidence và owner cho từng score |
| Chỉ tính license fee | TCO bị đánh giá thấp | Tính implementation, integration, operations và exit |
| Bỏ qua lock-in | Chi phí chuyển đổi tăng ngoài dự kiến | Export test, adapter boundary và exit plan |
| PoC không cùng điều kiện | So sánh không công bằng | Cùng journey, data, workload và acceptance |
| Không ghi assumption | Rủi ro bị quên sau quyết định | Owner, deadline và validation record |
| Không có decision owner | Quyết định kéo dài | RACI/decision authority rõ |
| Coi PoC pass là production ready | Thiếu HA, DR, support và scale evidence | Production readiness gate riêng |
| Không review sau rollout | Giải pháp lệch khỏi nhu cầu theo thời gian | Metrics và review triggers |

## Checklist xây tiêu chí lựa chọn từ journey và integration

Trước khi đưa ra quyết định, team nên xác nhận:

- decision question, owner, scope và horizon rõ;
- user/job-to-be-done và current journey có evidence;
- target journey và terminal outcome được định nghĩa;
- actor, system, handoff, approval và failure path được lập bản đồ;
- functional, non-functional và integration requirements được tách;
- requirement có priority, acceptance criteria và source;
- integration inventory có owner và data flow;
- API/event/data contract, identity, network và trust boundary được đánh giá;
- source of truth và conflict resolution được xác định;
- build/buy/adapt/compose options được xem xét công bằng;
- hard gates được thống nhất trước scoring;
- weighted criteria, trọng số và thang điểm có anchor;
- fit-gap có effort, risk và upgrade impact;
- PoC tập trung vào giả định/rủi ro lớn nhất và dùng acceptance thống nhất;
- TCO gồm license, infrastructure, integration, operations, training và exit;
- lock-in, portability, export và migration path được kiểm chứng;
- security, support, SLA, ownership và procurement được review;
- decision record ghi alternatives, evidence, assumptions và consequences;
- post-deployment metrics và review triggers được xác định.

Tiêu chí lựa chọn có chất lượng khi chúng bắt nguồn từ hành trình developer và các contract tích hợp cần thiết. Khi team mô tả rõ outcome, kiểm chứng fit bằng cùng một journey, tách hard gate khỏi weighted score, tính đủ chi phí vòng đời và ghi lại trade-off, quyết định sẽ dễ giải thích, có thể kiểm tra và có đường xem xét lại khi nhu cầu hoặc hệ sinh thái thay đổi.
