# Tách khả năng tạo thay đổi mới khỏi khả năng ứng dụng đang chạy tiếp tục phục vụ

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Portal, catalog, API self-service và workflow provisioning giúp tạo ra hoặc thay đổi workload. Sau khi được triển khai, workload cần tiếp tục phục vụ người dùng ngay cả khi portal, hệ thống provisioning hoặc một phần control plane gặp sự cố.

Đây là một nguyên tắc quan trọng của độ tin cậy nền tảng: khả năng tạo thay đổi mới và khả năng ứng dụng đang chạy tiếp tục phục vụ phải có mức phụ thuộc và failure domain được thiết kế riêng. Nếu một lần mất kết nối tới developer portal làm mọi request của ứng dụng production thất bại, control plane đã trở thành dependency trên đường phục vụ dữ liệu. Nếu một sự cố của workflow provisioning làm các pod hiện tại bị restart hoặc mất credential, cơ chế quản trị đã ảnh hưởng trực tiếp tới runtime.

Mục tiêu không phải là làm cho control plane không bao giờ lỗi. Mục tiêu là giới hạn tác động: khi không thể tạo resource, deploy hoặc thay đổi cấu hình mới, các workload đã triển khai vẫn hoạt động trong giới hạn an toàn; khi control plane phục hồi, hệ thống có thể tiếp tục reconcile và xử lý các thay đổi còn tồn đọng.

## 1. Phân biệt control plane và data plane

Control plane quản lý trạng thái và điều phối thay đổi. Data plane thực hiện công việc phục vụ traffic hoặc xử lý workload.

Trong IDP, control plane thường bao gồm:

- Developer portal, CLI và self-service API.
- Service catalog và resource registry.
- Template, workflow engine và provisioning controller.
- Policy decision, approval và identity integration.
- Hệ thống lưu desired state, deployment metadata và audit.
- Các adapter gọi cloud provider, Kubernetes hoặc shared services để tạo/cập nhật tài nguyên.

Data plane có thể bao gồm:

- Application pods, VMs, serverless functions hoặc container workloads.
- Ingress, load balancer, service routing và service mesh data path.
- Database, cache, queue và object storage phục vụ ứng dụng.
- Runtime identity và network path cần thiết để ứng dụng giao tiếp.
- Các thành phần xử lý request, job hoặc event của người dùng cuối.

Ranh giới cụ thể tùy kiến trúc. Ví dụ, Kubernetes API server thuộc control plane của cluster, còn kubelet và workload network path tham gia vận hành workload. Một service mesh có control plane phân phối cấu hình và data plane proxy xử lý traffic. Điều quan trọng là xác định thành phần nào nằm trên đường phục vụ request và thành phần nào chỉ cần khi thay đổi cấu hình hoặc điều phối.

| Hoạt động | Thành phần chính | Khi control plane gián đoạn |
|---|---|---|
| Tạo service mới | Portal, catalog, template, provisioning workflow | Có thể tạm dừng hoặc từ chối yêu cầu mới |
| Cấp namespace hoặc database | Provisioning API/controller và provider API | Không thể cấp tài nguyên mới cho tới khi phục hồi |
| Deploy phiên bản mới | Release workflow, artifact registry, deployment controller | Có thể dừng rollout mới hoặc chờ reconcile |
| Phục vụ HTTP request hiện tại | Application runtime, ingress/data path, dependencies | Cần tiếp tục hoạt động nếu runtime và dependency còn khỏe |
| Xử lý message đã nhận | Consumer runtime, broker và storage | Cần tiếp tục xử lý theo khả năng của data plane |
| Thay đổi policy hoặc cấu hình | Policy/config control plane | Có thể tạm dừng thay đổi mới, giữ cấu hình đã xác minh |

```mermaid
flowchart LR
    DEV["Developer"] --> PORTAL["Portal / Self-service API"]
    PORTAL --> WF["Workflow / Controllers"]
    WF --> PROVIDER["Cloud / Cluster APIs"]
    WF -. "verified config and release" .-> RUNTIME["Application runtime"]
    USER["End user"] --> INGRESS["Ingress / Data path"]
    INGRESS --> RUNTIME
    RUNTIME --> DEP["Database / Queue / Cache"]
    CPDOWN["Control plane outage"] -. "pauses new changes" .-> WF
    RUNTIME -->|"continues serving"| USER
```

Mũi tên giữa controller và runtime biểu diễn việc phân phối cấu hình hoặc release đã được xác minh. Request của người dùng đi theo data path và không cần quay lại portal hoặc workflow để hoàn tất.

### Không để portal nằm trên request path của ứng dụng

Một ứng dụng production không nên gọi developer portal hoặc self-service API cho mỗi request để xác định có được phục vụ hay không. Portal là công cụ quản trị và trải nghiệm developer; request path của ứng dụng cần phụ thuộc vào runtime, identity và dịch vụ nghiệp vụ đã được triển khai.

Ví dụ, khi người dùng gọi `orders-api`, ứng dụng không nên cần truy vấn service catalog để lấy database connection string mỗi lần xử lý request. Cấu hình cần được phân phối an toàn tới runtime và có thể sử dụng trong thời gian control plane tạm thời không truy cập được.

## 2. Xác định mục tiêu tin cậy riêng cho hai mặt phẳng

Nếu chỉ đo một SLO chung cho IDP, nhóm nền tảng có thể bỏ sót việc provisioning lỗi nhưng ứng dụng vẫn phục vụ tốt, hoặc portal hoạt động bình thường trong khi runtime gặp sự cố. Nên xác định mục tiêu riêng theo tác vụ.

### SLO cho control plane

Các tín hiệu thường dùng:

- Availability của portal và self-service API.
- Tỷ lệ request tạo service/provisioning thành công.
- Thời gian từ lúc gửi request đến khi resource sẵn sàng.
- Tỷ lệ workflow timeout, retry hoặc stuck.
- Thời gian cập nhật catalog và trạng thái desired/observed.
- Thời gian phục hồi sau lỗi control plane.

### SLO cho data plane

Các tín hiệu thường dùng:

- Availability và latency của ứng dụng.
- Error rate và throughput theo SLI nghiệp vụ.
- Tỷ lệ request được xử lý thành công khi control plane unavailable.
- Độ sẵn sàng của database, queue, ingress và các dependency runtime.
- Tỷ lệ workload bị ảnh hưởng bởi deployment hoặc cấu hình mới.
- Thời gian phục hồi của ứng dụng khi có sự cố runtime.

### Định nghĩa chế độ suy giảm có chủ đích

Một số tác vụ có thể tạm dừng trong sự cố control plane mà không vi phạm mục tiêu dịch vụ:

| Tác vụ | Hành vi khi control plane unavailable |
|---|---|
| Tạo service mới | Trả trạng thái unavailable hoặc nhận request vào durable queue nếu bảo đảm được xử lý an toàn |
| Thay đổi resource profile | Tạm dừng và yêu cầu retry sau khi control plane phục hồi |
| Deploy release mới | Freeze rollout hoặc chỉ cho phép pipeline dự phòng đã được phê duyệt |
| Ứng dụng đang phục vụ traffic | Tiếp tục xử lý với cấu hình đã triển khai và dependency runtime còn khỏe |
| Consumer xử lý message | Tiếp tục xử lý nếu broker, credential và runtime hoạt động |
| Đọc runbook hoặc thông tin vận hành | Có thể dùng bản tài liệu/cache đã công bố nếu được phép |

SLO và degraded mode cần được công bố cho người dùng nền tảng. Developer cần biết tác vụ nào đang tạm dừng và liệu service đang chạy có bị ảnh hưởng hay không.

## 3. Giảm phụ thuộc đồng bộ giữa runtime và control plane

Một nguyên nhân phổ biến gây lỗi lan truyền là runtime phải gọi control plane đồng bộ cho các thao tác thường xuyên. Khi control plane chậm hoặc unavailable, request của ứng dụng bị kéo dài hoặc thất bại.

### Đưa cấu hình đã xác minh tới runtime

Runtime nên nhận cấu hình qua một cơ chế phân phối có kiểm soát, ví dụ:

- Config artifact có version được lưu tại nơi runtime truy cập được.
- Secret được mount hoặc lấy qua agent/sidecar với cache và TTL phù hợp.
- Service discovery data được cập nhật bất đồng bộ.
- Policy bundle đã ký hoặc được xác minh trước khi áp dụng.
- Runtime profile và routing config được nạp trước khi workload nhận traffic.

Ứng dụng có thể tiếp tục sử dụng cấu hình hiện hành khi control plane tạm thời không truy cập được. Tuy nhiên, cache cần có thời hạn và quy tắc xử lý hết hạn rõ ràng; không nên giữ credential cũ vô thời hạn chỉ để duy trì availability.

### Tránh lookup bắt buộc trong request path

Những thông tin cần cho mỗi request như feature configuration, service endpoint hoặc permission decision có thể được cache hoặc đánh giá cục bộ nếu semantics cho phép. Nếu cần gọi remote authorization service, phải xác định timeout, fallback, cache validity và fail-open/fail-closed theo mức nhạy cảm.

Không phải mọi quyết định đều được cache an toàn. Một check quyền truy cập dữ liệu nhạy cảm có thể cần fail-closed khi không thể xác minh; một thông tin không nhạy cảm như nhãn hiển thị có thể tiếp tục dùng giá trị cache. Phải phân loại theo rủi ro.

### Runtime không tự provision khi gặp lỗi

Ứng dụng đang chạy không nên tự tạo database, cloud role hoặc network route khi một dependency thiếu. Provisioning thuộc control plane với policy, quota và audit. Runtime nên báo lỗi dependency rõ ràng và dùng retry/circuit breaker phù hợp, tránh biến sự cố thành việc tạo tài nguyên không kiểm soát.

## 4. Desired state, observed state và reconciliation

Control plane thường lưu desired state: cấu hình mà người dùng hoặc workflow mong muốn. Runtime và provider phản ánh observed state: trạng thái thực tế của workload và tài nguyên.

Một controller so sánh hai trạng thái và reconcile để đưa hệ thống về mục tiêu. Khi control plane gián đoạn, runtime hiện tại có thể tiếp tục hoạt động theo observed state gần nhất. Khi control plane phục hồi, controller cần đối chiếu lại và xử lý drift.

### Tách ghi nhận mong muốn khỏi áp dụng thay đổi

Một request thay đổi có thể trải qua các bước:

1. Xác thực principal và policy.
2. Lưu desired state hoặc change request một cách bền vững.
3. Tạo execution record và version.
4. Controller áp dụng thay đổi tới provider.
5. Thu thập observed state.
6. Đánh dấu success, pending hoặc failure dựa trên kết quả thực tế.

Không nên báo “đã hoàn tất” chỉ vì desired state được ghi thành công. Nếu provider chưa áp dụng, trạng thái phải thể hiện đang chờ hoặc thất bại.

### Desired state trong thời gian control plane outage

Nếu database của control plane hoặc queue không sẵn sàng, hệ thống cần quyết định có nhận request mới hay không. Chỉ nhận request nếu có thể lưu bền vững và đảm bảo xử lý sau đó. Nếu không, trả lỗi retryable với request ID hoặc thông báo rõ rằng yêu cầu chưa được tiếp nhận.

Không nên trả `202 Accepted` khi request chỉ nằm trong memory của một process có thể mất khi restart. Một durable queue hoặc transactional outbox có thể bảo đảm request đã được ghi nhận trước khi trả kết quả.

## 5. Cô lập failure domain

Failure domain là phạm vi thành phần có thể cùng bị ảnh hưởng khi một lỗi xảy ra. Thiết kế IDP cần tránh một sự cố control plane làm ảnh hưởng đồng thời mọi workload.

### Các ranh giới cô lập

- **Cluster boundary:** tách control-plane cluster khỏi workload cluster khi yêu cầu tin cậy và quy mô phù hợp.
- **Account/project boundary:** dùng cloud account hoặc project riêng cho control plane và workload production khi cần giảm blast radius.
- **Network boundary:** giới hạn kết nối từ control plane tới runtime API; runtime không cần quyền gọi ngược mọi API quản trị.
- **Identity boundary:** service identity của portal, controller và workload có quyền riêng.
- **Storage boundary:** dữ liệu trạng thái control plane và dữ liệu nghiệp vụ runtime có backup, access và capacity riêng.
- **Resource quota:** tránh control plane hoặc diagnostic job tiêu thụ hết capacity của workload.
- **Deployment boundary:** thay đổi control plane và runtime không nhất thiết rollout đồng thời.

### Kiến trúc cell hoặc shard

Với nền tảng lớn, có thể chia workload theo cell, cluster hoặc region. Một cell có control components và workload scope riêng, hoặc dùng control plane chung nhưng giới hạn blast radius của từng adapter/controller. Cell architecture giúp một lỗi ở một vùng không làm gián đoạn toàn bộ tenant.

Không phải hệ thống nào cũng cần cell architecture. Cần cân nhắc chi phí vận hành, dữ liệu cần đồng bộ, shared dependency và cách failover. Một control plane toàn cục vẫn có thể là single point of failure nếu mọi cell đều cần nó trong request path.

## 6. Graceful degradation khi control plane không khả dụng

Graceful degradation là khả năng giảm một phần chức năng có kiểm soát trong khi giữ các chức năng cốt lõi. Với IDP, có thể tạm ngừng tạo thay đổi mới nhưng duy trì workload đã triển khai.

### Hành vi mong muốn

- Portal hiển thị trạng thái control plane và tác vụ đang bị ảnh hưởng.
- API trả lỗi có phân loại và `Retry-After` nếu phù hợp.
- Không tạo resource dở dang hoặc trả success giả.
- Deployment mới được freeze nếu không thể xác minh policy/artifact.
- Workload hiện tại tiếp tục chạy theo cấu hình đã được xác minh.
- Các queue và controller không retry dồn dập gây quá tải khi phục hồi.
- Khi control plane trở lại, workflow tiếp tục từ checkpoint an toàn.

### Retry và backoff

Client và controller cần exponential backoff với jitter, retry budget và giới hạn concurrency. Nếu tất cả client retry mỗi giây ngay khi control plane lỗi, hệ thống có thể bị retry storm lúc phục hồi.

Retry chỉ phù hợp với lỗi tạm thời và thao tác idempotent. Với lỗi validation, authorization hoặc quota, retry không giải quyết được nguyên nhân. Với request có outcome không rõ do timeout, cần query trạng thái bằng request ID hoặc idempotency key trước khi gửi lại.

### Circuit breaker và bulkhead

Circuit breaker ngăn gọi liên tục tới dependency đang lỗi. Bulkhead giới hạn tài nguyên dành cho từng loại request hoặc tenant để một nhóm tác vụ không làm cạn thread, connection pool hoặc queue của nhóm khác.

Ví dụ, log query hoặc provisioning backlog không nên chiếm hết connection pool mà portal dùng để hiển thị trạng thái incident. Diagnostic workload cần quota riêng và giới hạn theo team.

## 7. Bảo đảm workload đang chạy không phụ thuộc thao tác quản trị

Để ứng dụng tiếp tục phục vụ, cần kiểm tra các thành phần thường bị liên kết quá chặt với control plane.

### Artifact và image

Workload đang chạy không nên cần build server hoặc template registry để tiếp tục xử lý request. Image/artifact đã deploy cần được lưu tại registry có độ tin cậy và retention phù hợp. Rollout mới có thể tạm dừng khi registry unavailable, nhưng container đang chạy không nên bị dừng chỉ vì build pipeline không truy cập được.

### Secret và credential

Runtime cần có credential hợp lệ trong thời gian control plane outage. Tuy nhiên, secret có TTL ngắn hoặc token cấp động phải có kế hoạch refresh và behavior khi issuer unavailable.

- Credential có thể được cache trong phạm vi TTL an toàn.
- Workload identity cần có cơ chế token refresh độc lập hoặc retry có giới hạn.
- Không kéo dài credential hết hạn vô thời hạn chỉ để duy trì service.
- Khi credential bị compromise, emergency revocation có thể ưu tiên an toàn và chấp nhận gián đoạn.
- Secret rotation cần có overlap window nếu provider và threat model cho phép.

### Certificate và trust

Certificate ngắn hạn cần được gia hạn trước khi hết hạn. Nếu CA/control plane không truy cập được, workload có thể tiếp tục dùng certificate hiện tại cho đến expiry theo policy. Cần cảnh báo đủ sớm và có phương án renewal dự phòng; không nên để mọi certificate hết hạn cùng lúc vì phụ thuộc vào một dịch vụ cấp phát duy nhất.

### Service discovery và network configuration

Runtime cần có routing/discovery data hiện hành hoặc cache được xác minh. Một control-plane outage không nên xóa route đang phục vụ traffic. Tuy nhiên, các thay đổi network mới có thể phải chờ control plane phục hồi để bảo đảm policy và audit.

## 8. Quản lý rollout để không làm sập data plane

Control plane có quyền thay đổi workload nên bản thân nó cũng là nguồn rủi ro. Một lỗi trong controller hoặc policy có thể lan tới hàng loạt service.

### Progressive rollout

Thay đổi control plane nên triển khai qua các giai đoạn:

1. Unit, contract và integration test.
2. Internal environment hoặc test cluster.
3. Canary cho một nhóm workload ít rủi ro.
4. Mở rộng theo cell, cluster hoặc cohort.
5. Theo dõi SLO của cả control plane và data plane.
6. Dừng rollout nếu lỗi runtime hoặc change failure vượt ngưỡng.

Không nên chỉ theo dõi health endpoint của portal. Cần đo xem controller mới có tạo cấu hình sai, restart workload không cần thiết, làm tăng latency hoặc khiến deployment fail hay không.

### Compatibility giữa controller và resource schema

Khi nâng controller, resource schema có thể đang tồn tại ở nhiều version. Controller mới cần đọc được resource cũ hoặc có migration trước khi reconcile. Controller cũ cũng có thể chạy trong một thời gian khi rollout chưa hoàn tất; do đó schema và behavior cần hỗ trợ giai đoạn mixed-version.

### Change freeze

Trong incident data plane, tổ chức có thể freeze các thay đổi không thiết yếu để giảm biến động. Freeze cần có scope, owner, thời điểm hết hạn và ngoại lệ cho remediation cần thiết. Không nên khóa mọi thao tác quản trị kể cả hành động phục hồi sự cố; cần phân biệt change thường lệ với emergency operation.

## 9. Khả năng phục hồi của dependency control plane

Control plane có những dependency riêng như identity provider, database trạng thái, queue, artifact registry, secret manager và cloud API. Sự cố của một dependency có thể làm portal hoặc provisioning không hoạt động.

### Phân loại dependency

| Dependency | Tác động khi unavailable | Cách giảm ảnh hưởng |
|---|---|---|
| Identity provider | Người dùng mới không đăng nhập hoặc token không refresh được | Session/token TTL hợp lý, emergency access có kiểm soát |
| Control-plane database | Không đọc/ghi request và workflow state | HA, backup, restore test và durable write semantics |
| Workflow queue | Provisioning bị chậm hoặc dừng | Durable queue, retry có backoff và dead-letter |
| Artifact registry | Không lấy được artifact cho deploy mới | Registry replication/cache và immutable digest |
| Secret manager | Không cấp hoặc refresh credential | Cache có TTL, dynamic lease monitoring và provider failover |
| Cloud/Kubernetes API | Không tạo hoặc thay đổi resource | Queue/reconcile sau khi phục hồi, rate limit và backoff |
| Policy service | Không đánh giá được quyền hoặc guardrail mới | Cache policy đã ký theo thời hạn; fail-closed cho action nhạy cảm |

Không nên biến mọi dependency thành một hard dependency đồng bộ của mọi API. Portal có thể vẫn hiển thị catalog cache khi provisioning queue unavailable, nhưng không được giả vờ request mới đã được thực thi.

### Fail-open và fail-closed

Khi dependency bảo mật hoặc policy unavailable, cần chọn behavior theo rủi ro:

- **Fail-closed:** từ chối action nhạy cảm nếu không thể xác minh quyền, policy hoặc artifact.
- **Fail-open có giới hạn:** chỉ dùng cho dữ liệu/hoạt động ít nhạy cảm đã có bằng chứng hợp lệ và trong thời hạn cache cho phép.
- **Continue with last-known-good:** giữ cấu hình đã xác minh cho workload hiện tại, không tự nhận cấu hình mới.

Không nên dùng fail-open cho production deploy, secret access hoặc thay đổi IAM chỉ để giữ trải nghiệm portal.

## 10. Backup, restore và disaster recovery

Control plane cần được phục hồi để có thể quản lý và thay đổi workload về lâu dài. Nhưng việc phục hồi control plane không nên yêu cầu xóa hoặc tạo lại toàn bộ workload đang chạy.

### Những dữ liệu cần bảo vệ

- Service catalog và ownership metadata.
- Desired state và resource references.
- Workflow execution state và checkpoint.
- Role bindings, policy revisions và approval records.
- Template/workflow versions và contract artifacts.
- Audit logs và decommission metadata.
- Credential references và secret metadata, theo chính sách phù hợp.

Secret value và private key cần backup theo quy trình riêng có encryption, access control và key recovery. Không nên đưa credential thô vào backup chung của catalog hoặc workflow database.

### RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất khi khôi phục.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để đưa dịch vụ trở lại hoạt động.

Control plane có thể có RTO khác data plane. Ví dụ, portal có thể chấp nhận thời gian phục hồi dài hơn một API production, nhưng workflow state và audit không được mất vượt RPO đã cam kết. Các con số cần dựa trên business impact và kiến trúc thực tế.

### Restore không được phá workload đang chạy

Sau khi restore control-plane database từ backup, observed state ngoài cluster có thể mới hơn snapshot. Controller không nên áp dụng ngay mọi desired state cũ nếu chưa xác minh generation và resource version. Cần reconciliation có kiểm soát, tránh xóa resource được tạo sau thời điểm backup hoặc rollback cấu hình đang phục vụ traffic.

Quy trình DR nên:

1. Khôi phục control-plane services và dữ liệu theo thứ tự dependency.
2. Xác minh identity, policy, queue và provider connectivity.
3. Đọc observed state hiện tại từ runtime/provider.
4. Đối chiếu với desired state đã phục hồi.
5. Phân loại drift và thay đổi phát sinh trong khoảng mất dữ liệu.
6. Reconcile theo batch và theo scope, không áp dụng toàn bộ cùng lúc.
7. Xác minh data-plane SLO trước khi mở lại provisioning rộng rãi.

## 11. Ví dụ: portal và provisioning outage nhưng API production vẫn phục vụ

Giả sử database của control plane gặp sự cố. Developer không thể tạo environment mới hoặc deploy release qua portal. Tuy nhiên, `orders-api` đang chạy trên Kubernetes, đã có image, config, secret và route cần thiết.

Hành vi được thiết kế:

1. Portal hiển thị control plane đang degraded và tạm dừng thao tác tạo/thay đổi.
2. Self-service API không nhận request nếu không thể ghi bền vững vào workflow store; trả lỗi retryable rõ ràng.
3. Deployment controller không áp dụng thay đổi mới nếu policy hoặc desired state không thể xác minh.
4. Pod hiện tại tiếp tục xử lý request; ingress, service routing và database connection vẫn hoạt động.
5. Runtime dùng config/credential hiện hành trong giới hạn TTL và policy.
6. Alert của control plane được gửi qua hệ thống giám sát độc lập với control plane đó.
7. Sau khi database phục hồi, workflow queue và controller tiếp tục từ checkpoint; request mới được mở lại sau khi kiểm tra consistency.
8. Nhóm nền tảng xác minh cả provisioning SLO và application SLO trước khi kết thúc incident.

Kết quả mong muốn là developer tạm thời không thể tạo thay đổi mới, nhưng người dùng cuối vẫn sử dụng ứng dụng. Đây là degraded mode có chủ đích, không phải sự cố khiến toàn hệ thống mất khả năng phục vụ.

## 12. Kiểm thử khả năng độc lập giữa hai mặt phẳng

Không thể chứng minh kiến trúc tách biệt chỉ bằng sơ đồ. Cần kiểm thử khi control plane hoặc dependency của nó bị lỗi.

### Các kịch bản kiểm thử

| Kịch bản | Điều cần xác minh |
|---|---|
| Portal/API unavailable | Workload đang chạy không gọi portal trong request path |
| Control-plane DB unavailable | Request mới không báo accepted giả; workload hiện tại vẫn phục vụ |
| Workflow queue unavailable | Provisioning dừng có kiểm soát; không tạo resource trùng khi retry |
| Identity provider outage | Existing runtime identity tiếp tục theo TTL; action nhạy cảm mới được xử lý theo fail policy |
| Secret manager outage | Workload dùng credential hợp lệ trong giới hạn; không dùng credential hết hạn vô thời hạn |
| Cloud API throttling | Controller backoff, queue được bảo toàn và không làm cạn runtime capacity |
| Control-plane rollout lỗi | Rollout dừng/canary rollback; data-plane SLO không vượt error budget |
| Control-plane restore từ backup | Reconciliation không xóa hoặc rollback workload mới hơn snapshot |
| Certificate renewal failure | Cảnh báo trước expiry và có phương án xử lý an toàn |
| Network partition giữa control/data plane | Runtime tiếp tục trong degraded mode, không phát sinh thay đổi không được xác minh |

### Failure injection và chaos testing

Có thể mô phỏng timeout, DNS failure, queue lag, database failover, API throttling hoặc network partition trong môi trường kiểm thử. Mỗi thử nghiệm cần:

- Giả thuyết và phạm vi rõ.
- Workload đại diện và traffic đủ để quan sát.
- SLO/abort condition để dừng thử nghiệm.
- Kênh giám sát độc lập.
- Runbook khôi phục và owner.
- Bằng chứng rằng workload tiếp tục phục vụ hoặc degraded behavior đúng như thiết kế.

Không bắt đầu chaos experiment trực tiếp trên production nếu chưa có guardrail, approval và khả năng dừng an toàn. Có thể tăng dần độ rộng từ test cluster tới canary cell.

## 13. Vận hành và runbook khi control plane gián đoạn

Runbook cần phân biệt sự cố control plane với sự cố data plane vì hành động khắc phục khác nhau.

### Khi control plane lỗi nhưng data plane khỏe

- Tạm freeze thay đổi không thiết yếu.
- Giữ workload đang chạy và tránh restart hàng loạt.
- Xác định dependency bị lỗi: database, queue, identity, secret manager hay provider API.
- Thông báo rõ tác vụ self-service nào bị ảnh hưởng.
- Kiểm tra durable request và workflow state trước khi retry.
- Khôi phục control plane, sau đó reconcile theo batch.

### Khi control plane rollout gây ảnh hưởng data plane

- Dừng rollout và ngăn controller tiếp tục phát thay đổi.
- Xác định resource nào đã bị tác động và generation nào đã áp dụng.
- Khôi phục controller/config tương thích nếu an toàn.
- Thực hiện compensation hoặc roll-forward cho resource đã thay đổi một phần.
- Xác minh application SLO và dependency health.
- Giữ lại audit và execution state phục vụ điều tra.

### Cảnh báo độc lập

Không nên chỉ dùng alerting stack được quản lý bởi chính control plane đang gặp sự cố. Cần có kênh cảnh báo độc lập đủ để báo lỗi identity, database, queue hoặc controller của IDP. Runbook và thông tin liên lạc khẩn cấp cũng nên truy cập được khi portal unavailable.

## 14. Đo lường độ tin cậy của kiến trúc tách biệt

Các chỉ số nên phản ánh khả năng duy trì phục vụ trong khi control plane gặp sự cố:

| Chỉ số | Ý nghĩa |
|---|---|
| Data-plane availability during control-plane outage | Availability của workload trong các khoảng control plane unavailable |
| Control-plane dependency on request path | Số dependency đồng bộ tới control plane trong đường xử lý request |
| Existing workload continuity | Tỷ lệ workload hiện tại tiếp tục phục vụ khi control plane degraded |
| Provisioning recovery time | Thời gian để provisioning hoạt động ổn định trở lại |
| In-flight workflow recovery rate | Tỷ lệ execution tiếp tục được từ checkpoint sau outage |
| Duplicate resource rate after retry | Tỷ lệ tạo resource trùng sau timeout/retry |
| Reconciliation drift backlog | Số resource chờ đối chiếu sau khi control plane phục hồi |
| Config/credential cache expiry incidents | Số lỗi do cấu hình hoặc credential cache hết hạn trong outage |
| Control-plane change failure rate | Tỷ lệ rollout control plane gây lỗi hoặc ảnh hưởng runtime |
| DR RPO/RTO achievement | Mức đạt mục tiêu phục hồi control plane |

Không nên chỉ đo thời gian portal hoạt động trở lại. Cần đo xem workload có bị ảnh hưởng trong khoảng đó không, execution nào bị kẹt và có bao nhiêu resource cần reconcile sau sự cố.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Ứng dụng gọi portal/catalog trong mỗi request | Control-plane outage làm ứng dụng mất khả năng phục vụ | Đưa cấu hình và metadata cần thiết tới runtime trước |
| Xóa/restart workload khi provisioning service lỗi | Sự cố quản trị lan sang data plane | Tách lifecycle và failure domain |
| Trả success khi request chưa được lưu bền vững | Mất request sau restart hoặc failover | Durable queue/outbox và trạng thái accepted chính xác |
| Runtime cần secret manager online cho mọi request | Secret backend trở thành dependency đồng bộ | Cache/agent có TTL và refresh policy rõ |
| Cache credential vô thời hạn | Credential hết hạn hoặc bị compromise vẫn được dùng | TTL, revocation và emergency policy |
| Controller reconcile ngay sau restore mà không đọc observed state | Có thể xóa hoặc rollback resource mới hơn backup | Reconcile có generation check và rollout theo batch |
| Control plane dùng chung hết capacity với workload | Provisioning/diagnostic làm ảnh hưởng ứng dụng | Resource quota, bulkhead và cluster/account isolation |
| Retry không giới hạn khi provider lỗi | Retry storm và quá tải khi phục hồi | Backoff, jitter, retry budget và circuit breaker |
| Alerting phụ thuộc portal đang lỗi | Operator không biết sự cố hoặc không truy cập runbook | Monitoring và communication channel độc lập |
| Chỉ test portal availability | Không phát hiện coupling trong request path | Failure injection và đo continuity của workload |

## Câu hỏi tự kiểm tra

1. Control plane và data plane có trách nhiệm gì trong một Internal Developer Platform?
2. Vì sao ứng dụng production không nên gọi developer portal hoặc provisioning API trong request path?
3. Khi control plane unavailable, những thao tác nào có thể tạm dừng và những hoạt động nào cần tiếp tục?
4. Làm thế nào để phân phối config, secret và routing data để runtime dùng được trong outage có giới hạn?
5. Desired state và observed state khác nhau thế nào, và vì sao restore control plane cần reconcile có kiểm soát?
6. Failure domain có thể được cô lập ở cluster, account, network, identity và storage như thế nào?
7. Circuit breaker, bulkhead, retry budget và backoff giúp hạn chế lỗi lan truyền ra sao?
8. Khi nào nên fail-closed, dùng last-known-good hoặc cho phép hoạt động với cache?
9. Vì sao credential và certificate cần TTL/renewal policy thay vì cache vô thời hạn?
10. Làm thế nào để rollout control plane không làm thay đổi hàng loạt workload ngoài ý muốn?
11. Restore từ backup có thể gây nguy hiểm gì nếu observed state mới hơn snapshot?
12. Những chaos test nào chứng minh workload vẫn phục vụ khi control plane bị cô lập?
13. Metric nào phản ánh continuity của data plane trong thời gian provisioning bị gián đoạn?

Tách khả năng tạo thay đổi mới khỏi khả năng ứng dụng đang chạy tiếp tục phục vụ là một thuộc tính kiến trúc cần được thiết kế và kiểm chứng. Khi runtime không phụ thuộc đồng bộ vào portal, cấu hình đã xác minh được phân phối an toàn, failure domain được cô lập và reconciliation có thể tiếp tục từ trạng thái bền vững, IDP có thể suy giảm chức năng quản trị trong thời gian sự cố mà vẫn duy trì dịch vụ cho người dùng cuối.
