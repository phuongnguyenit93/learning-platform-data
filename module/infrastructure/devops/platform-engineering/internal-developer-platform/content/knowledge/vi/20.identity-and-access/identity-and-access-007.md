# Cấp quyền tối thiểu cho từng adapter và loại công việc

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để thực hiện các thao tác này, IDP thường kết nối với nhiều hệ thống bên ngoài hoặc hệ thống nội bộ: source control, CI/CD, cloud provider, Kubernetes, container registry, secret manager, DNS, monitoring, ticketing và service catalog. Mỗi kết nối được thực hiện qua một adapter hoặc integration service.

Một adapter cần có danh tính và quyền đủ để hoàn thành công việc được giao. Nếu mọi adapter đều dùng một token quản trị rộng, một lỗi trong adapter hoặc một credential bị lộ có thể ảnh hưởng toàn bộ tổ chức. Nếu chỉ cấp quyền theo tên hệ thống mà không xét hành động và tài nguyên, adapter đọc log có thể vô tình có quyền xóa resource; adapter tạo namespace có thể có quyền sửa cluster-wide policy. Vì vậy, quyền cần được xác định theo **adapter, loại công việc, tài nguyên, môi trường và thời hạn**.

Nguyên tắc least privilege (quyền tối thiểu) yêu cầu mỗi principal chỉ nhận đúng các quyền cần cho nhiệm vụ cụ thể, trong đúng phạm vi và thời gian cần thiết. Trong IDP, điều này có nghĩa tách danh tính người dùng, danh tính điều phối của control plane và danh tính thực thi của từng adapter/job; phân quyền theo action và resource; cấp credential ngắn hạn; kiểm tra policy ở mỗi request; và thu hồi quyền khi operation kết thúc.

## Vì sao mỗi adapter cần quyền riêng?

Adapter là ranh giới giữa IDP và một hệ thống có API, dữ liệu và mô hình quyền riêng. Một adapter Kubernetes có thể tạo namespace; adapter source control có thể tạo repository; adapter registry có thể publish image; adapter observability chỉ cần đọc metric và dashboard metadata. Những công việc này không cần cùng một quyền.

Nếu dùng một service account quản trị chung cho tất cả adapter, các rủi ro gồm:

- **Blast radius lớn:** lỗi hoặc xâm nhập một adapter có thể tác động đến nhiều hệ thống.
- **Khó quy trách nhiệm:** audit chỉ thấy một service account chung, không biết adapter hoặc operation nào thực hiện.
- **Khó thu hồi:** cần rotate credential toàn hệ thống khi chỉ một integration gặp sự cố.
- **Quyền thừa tích lũy:** adapter cũ tiếp tục giữ quyền sau khi chức năng đã thay đổi.
- **Lateral movement:** credential của adapter đọc metadata có thể bị dùng để sửa hoặc xóa tài nguyên.
- **Khó kiểm tra tuân thủ:** không chứng minh được mỗi loại công việc chỉ truy cập dữ liệu cần thiết.
- **Sai phạm vi tenant:** adapter có thể dùng quyền của một service để truy cập resource thuộc service khác.

Tách quyền theo adapter và job giúp giới hạn tác động, làm audit rõ ràng và cho phép thay đổi policy mà không cần cấp lại quyền cho toàn bộ IDP.

## Phân biệt các loại danh tính

Trong một workflow self-service, nhiều principal có thể xuất hiện. Không nên gộp chúng thành một danh tính chung.

| Danh tính | Đại diện cho ai/cái gì? | Ví dụ |
| --- | --- | --- |
| Human identity | Người dùng khởi tạo thao tác | Developer thuộc team-commerce |
| Service identity | Dịch vụ trong service catalog | svc-7f31 / order-api |
| Control plane identity | IDP điều phối operation | idp-orchestrator |
| Adapter identity | Thành phần tích hợp gọi một provider | adapter-kubernetes-dev |
| Job/workload identity | Một lần thực thi hoặc workload cụ thể | job-provision-82d1 |
| Provider resource identity | Tài nguyên được tạo trong hệ thống đích | cloud role, Kubernetes service account hoặc resource ID |

Human identity trả lời “ai yêu cầu?”. Service identity trả lời “thao tác phục vụ dịch vụ nào?”. Adapter identity trả lời “thành phần nào đang gọi provider?”. Job identity trả lời “lần thực thi cụ thể nào đang dùng quyền?”. Các trường này cần được liên kết trong audit context, nhưng không thay thế nhau.

Ví dụ, developer yêu cầu tạo database cho order-api ở staging. IDP xác thực developer, kiểm tra họ có quyền trên service, tạo operation ID, sau đó gọi adapter database. Adapter dùng workload identity riêng để gọi cloud API. Provider audit ghi principal của adapter; IDP audit liên kết principal đó với developer, service ID, environment ID và operation ID.

Không nên truyền token người dùng trực tiếp đến mọi adapter nếu không có nhu cầu delegation rõ ràng. Cũng không nên để adapter dùng một token quản trị chung rồi tự tin vào service ID do client gửi. Control plane cần xác minh quyền của actor và cấp context đã được xác thực cho job.

## Mô hình quyền theo adapter, job và resource

Một quyết định cấp quyền nên xét tối thiểu năm chiều:

1. **Principal:** ai hoặc thành phần nào yêu cầu hành động?
2. **Action:** thao tác nào được phép?
3. **Resource:** thao tác áp dụng lên tài nguyên nào?
4. **Context:** service, team, environment, tenant, trust level và trạng thái operation nào?
5. **Time:** quyền có hiệu lực trong khoảng thời gian nào?

Có thể mô hình hóa quyết định:

\[
\text{Allow} = \text{Identity valid}
\land \text{Action allowed}
\land \text{Resource in scope}
\land \text{Context satisfies policy}
\land \text{Grant not expired}
\]

Nếu một điều kiện không thỏa mãn, thao tác phải bị từ chối hoặc chuyển sang quy trình phê duyệt phù hợp. Không nên suy ra quyền từ việc người dùng nhìn thấy nút trong portal; backend vẫn phải kiểm tra authorization.

### Action cần cụ thể

Không nên dùng một quyền chung như admin, manage hoặc write cho mọi công việc. Tách hành động theo nhu cầu:

- catalog.read, catalog.update-owner
- repository.create, repository.read, repository.configure-webhook
- pipeline.trigger, pipeline.read-status, pipeline.cancel
- artifact.publish, artifact.read-metadata
- environment.create, environment.read, environment.suspend
- resource.provision, resource.update, resource.delete
- secret.read-reference, secret.issue-lease, secret.revoke-lease
- telemetry.read-metrics, telemetry.read-logs, telemetry.read-traces

Các tên trên là capability minh họa. Hệ thống đích có thể dùng API permission khác; adapter ánh xạ capability nội bộ sang quyền provider cụ thể.

### Resource scope phải giới hạn

Một quyền resource.delete chỉ có ý nghĩa khi gắn với phạm vi cụ thể. Ví dụ: resource do IDP quản lý, thuộc service svc-7f31, environment development, trong cloud project hoặc Kubernetes namespace được cấp. Không cấp quyền xóa mọi resource trong toàn organization nếu job chỉ thu hồi một preview environment.

Scope có thể được xác định bằng:

- Tenant hoặc organization.
- Service ID và owner team.
- Environment ID/type.
- Cloud account/project/subscription và region.
- Kubernetes cluster, namespace và resource label.
- Repository/project ID.
- Registry/repository path.
- Resource tag hoặc ownership record.

Không dựa hoàn toàn vào tên resource hoặc tag do client tự gửi. Adapter cần xác minh resource mapping từ control plane hoặc provider API có thẩm quyền.

## Ma trận quyền theo loại công việc

Mỗi loại job cần một permission bundle riêng. Bảng dưới đây là điểm khởi đầu để thiết kế policy; quyền provider thực tế phụ thuộc API và mô hình hạ tầng.

| Loại công việc | Adapter thường dùng | Quyền cần thiết | Quyền không nên cấp mặc định |
| --- | --- | --- | --- |
| Đọc catalog/service metadata | Catalog adapter | Read đúng service/team được phép | Update owner, delete entity |
| Tạo repository | Source control adapter | Create repo trong organization/team được phép; gắn template | Org admin, delete mọi repository |
| Đọc trạng thái CI | CI adapter | Read run/status/report của project được liên kết | Trigger, cancel hoặc sửa workflow |
| Trigger pipeline | CI adapter | Trigger pipeline cụ thể với parameters allowlist | Quản trị runner, đọc secret tùy ý |
| Publish artifact | Registry adapter | Push vào repository/path của service | Xóa registry hoặc pull/push toàn tổ chức |
| Provision namespace | Kubernetes adapter | Create namespace và gắn label/quota chuẩn trong cluster đích | Cluster-admin, sửa node hoặc CRD tùy ý |
| Deploy workload | Deployment adapter | Apply resource types và namespace được phép | Sửa cluster-wide RBAC hoặc privileged policy |
| Đọc telemetry | Observability adapter | Query signal theo service/environment scope | Xóa dashboard, sửa alert hoặc đọc mọi tenant |
| Cấp secret lease | Secret adapter | Cấp reference/lease cho secret path đã được policy cho phép | Đọc toàn bộ secret store |
| Cleanup preview | Lifecycle adapter | Suspend/delete resource có ownership và TTL hợp lệ | Xóa production hoặc shared resource |
| Đổi owner service | Catalog/identity adapter | Update owner qua workflow có xác nhận | Tự gán owner tùy ý hoặc thay đổi directory |

Một adapter có thể phục vụ nhiều loại job nhưng không nên dùng một credential có quyền rộng cho tất cả. Có thể dùng cùng adapter process nhưng cấp token khác nhau cho từng operation, hoặc tách worker pool theo trust boundary khi yêu cầu cách ly cao.

## Permission bundle theo capability

Permission bundle là tập quyền nhỏ được đặt tên theo mục đích. Ví dụ:

- catalog-reader: đọc metadata service và resource được phép.
- repository-bootstrap: tạo repository mới, gắn team và thiết lập branch protection chuẩn.
- pipeline-observer: đọc run status, test summary và artifact reference.
- pipeline-trigger: trigger một pipeline đã được phê duyệt với parameters giới hạn.
- artifact-publisher: publish image/package vào path của một service.
- environment-provisioner: tạo resource thuộc profile và environment được chỉ định.
- runtime-deployer: apply workload trong namespace đã liên kết.
- telemetry-reader: query metrics/logs/traces trong phạm vi được cấp.
- secret-lease-issuer: cấp lease cho một nhóm secret path, không đọc secret store tổng thể.
- preview-cleaner: suspend hoặc xóa resource tạm thời sau khi policy và dependency check đạt.

Bundle nên có owner, version, action list, resource scope rule, thời hạn và compatibility mapping với provider. Không nên tạo một bundle tên platform-admin rồi gán cho mọi adapter vì sẽ mất lợi ích của phân quyền theo job.

Khi một job cần hai capability, policy engine có thể kết hợp hai bundle có scope riêng. Ví dụ pipeline deployment có thể cần artifact-reader và runtime-deployer, nhưng không cần artifact-publisher hoặc quyền quản trị cluster.

## RBAC, ABAC và policy theo ngữ cảnh

RBAC (Role-Based Access Control) gán quyền qua role. Nó phù hợp với các vai trò ổn định như developer, service owner, platform operator hoặc auditor. Tuy nhiên, role đơn thuần thường chưa đủ để giới hạn tài nguyên và môi trường.

ABAC (Attribute-Based Access Control) quyết định dựa trên thuộc tính của principal, resource và request. Ví dụ:

- Principal thuộc team-commerce.
- Service có owner là team-commerce.
- Environment là development.
- Resource có managedBy=idp và serviceId=svc-7f31.
- Job type là provision.
- Operation được tạo bởi người dùng đã xác thực và chưa hết hạn.

Một policy có thể yêu cầu team của actor khớp owner team, environment không phải production, resource nằm trong project đã gán và adapter chỉ có capability provision. Với production, có thể cần thêm approval, change reference và thời gian triển khai được phép.

RBAC giúp quản lý vai trò; ABAC giúp giới hạn scope và context. Hai cơ chế có thể kết hợp: role cho phép yêu cầu provision, policy thuộc tính xác minh service, environment, quota, owner và approval.

### Ví dụ policy quyết định

~~~yaml
apiVersion: platform.example/v1
kind: AccessPolicy
metadata:
  name: provision-development-resource
spec:
  principal:
    adapter: cloud-provisioner
    jobType: provision
  actions:
    - resource.create
    - resource.read
  resourceScope:
    managedBy: idp
    serviceIdFrom: verified-operation
    environment:
      in:
        - development
        - staging
  constraints:
    requireOwnerTeamMatch: true
    requireQuotaCheck: true
    denySharedResourceMutation: true
    maxGrantDuration: 15m
  effect: allow
~~~

Đây là schema minh họa, không phải policy engine cụ thể. Trường serviceIdFrom: verified-operation có nghĩa service ID phải đến từ operation context đã được control plane xác minh, không lấy từ payload tùy ý của client.

Policy nên theo nguyên tắc **default deny**: nếu không có rule cho phép khớp đầy đủ principal, action, resource, context và thời hạn thì request bị từ chối. Explicit deny cần được ưu tiên khi có xung đột giữa các rule. Tránh wildcard trên action hoặc resource nếu không có lý do được phê duyệt; khi buộc phải dùng wildcard cho một capability, hãy giới hạn bằng account/project, environment, resource type, tag condition và thời hạn. Policy decision cần trả reason code để developer biết cần sửa owner, scope, approval hay cấu hình job.

## Cấp quyền cho từng adapter

Adapter cần được đăng ký như một principal riêng và chỉ được gán permission bundle phù hợp. Một bản đăng ký adapter có thể chứa:

- Adapter ID và owner team.
- Provider/system đích.
- Environment hoặc tenant scope.
- Job type được phép thực hiện.
- Permission bundle và version.
- Workload identity hoặc trust configuration.
- Token audience và thời hạn.
- Network egress destination được phép.
- Rate limit và concurrency limit.
- Audit destination và alert owner.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: AdapterRegistration
metadata:
  adapterId: adapter-kubernetes-dev
  ownerTeam: team-platform-runtime
spec:
  provider: kubernetes
  target:
    clusterRef: cluster-development
    namespacePattern: "team-*-dev"
  allowedJobTypes:
    - provision-namespace
    - deploy-workload
  permissionBundles:
    - environment-provisioner
    - runtime-deployer
  identity:
    mode: workload-federation
    audience: kubernetes-api
    tokenLifetime: 10m
  limits:
    maxConcurrentJobs: 20
    requestsPerMinute: 120
~~~

Đây là ví dụ cấu hình nội bộ. Namespace pattern không thay thế kiểm tra owner và service mapping; adapter cần xác minh mỗi namespace được phép thuộc tenant nào. Với production, nên dùng registration hoặc identity scope riêng, có policy và approval riêng.

### Tách adapter theo môi trường

Có thể tách adapter hoặc workload identity cho development, staging và production:

- Adapter development có quyền provision trong project dev.
- Adapter staging chỉ thao tác trên account/cluster staging.
- Adapter production chỉ được gọi bởi workflow promotion đã qua gate và dùng identity riêng.

Tách theo môi trường giúp giới hạn blast radius. Một job chạy mã từ pull request không nên có cách chuyển sang production identity chỉ bằng cách đổi tham số environment=production.

## Cấp quyền theo loại job và từng operation

Ngay cả cùng một adapter cũng có thể thực hiện các công việc khác nhau. Ví dụ cloud adapter có thể đọc inventory, tạo database, rotate credential hoặc xóa resource. Các job này cần quyền khác nhau.

| Job type | Capability | Credential lifetime gợi ý | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Inventory/read | list/get/describe | Vài phút hoặc phiên truy vấn | Chỉ account/project được gán |
| Validate plan | read metadata và policy | Trong thời gian validation | Không có quyền mutate |
| Provision | create/get/tag | Trong operation, có giới hạn | Quota, owner và environment hợp lệ |
| Update configuration | update một số field | Trong operation | Version check, allowlist field |
| Deploy | apply workload resource | Trong rollout | Artifact và manifest đã qua policy |
| Observe | query metric/log/trace | Trong phiên truy vấn | Data access scope và redaction |
| Cleanup | suspend/delete resource đã xác minh | Rất ngắn, theo từng operation | TTL, dependency, retention và approval |
| Break-glass | thao tác khẩn cấp đặc biệt | Cực ngắn, có session | MFA, approval/incident, audit và review |

Quyền cấp cho job nên được phát hành ngay trước khi thực thi và hết hạn sau khi hoàn tất. Với workflow dài, có thể dùng lease gia hạn có điều kiện thay vì token dài hạn. Mỗi lần gia hạn cần kiểm tra operation vẫn hợp lệ, chưa bị cancel và vẫn thuộc cùng scope.

## Workload identity và credential ngắn hạn

Workload identity cho phép adapter chứng minh danh tính với provider mà không cần lưu một secret tĩnh lâu dài. Các cơ chế thường gặp:

- OIDC federation từ workload hoặc CI runner đến cloud provider.
- Kubernetes service account token có audience và thời hạn giới hạn.
- SPIFFE/SPIRE identity cho workload trong môi trường hỗ trợ.
- OAuth client credentials hoặc token exchange qua broker.
- Cloud STS cấp temporary credentials theo role/session.

Luồng tổng quát:

1. Adapter chạy trong môi trường được xác thực.
2. Workload chứng minh identity với identity provider.
3. Token broker kiểm tra issuer, subject, audience và claims.
4. Policy xác định role/bundle phù hợp với adapter, job type và resource scope.
5. Provider cấp credential ngắn hạn.
6. Adapter dùng credential cho đúng operation.
7. Credential hết hạn hoặc bị revoke sau operation.

~~~mermaid
sequenceDiagram
    participant J as IDP Job
    participant B as Identity Broker
    participant P as Policy Engine
    participant S as STS / Provider
    participant A as Adapter
    J->>B: Workload identity assertion
    B->>P: Principal + job + verified scope
    P-->>B: Least-privilege role and constraints
    B->>S: Exchange for short-lived credential
    S-->>B: Temporary token
    B-->>A: Scoped credential / lease
    A->>S: Allowed provider API action
    S-->>A: Result
    A-->>J: Operation result and audit reference
~~~

Credential ngắn hạn giảm thời gian sử dụng nếu bị lộ nhưng không thay thế scope hẹp. Một token quản trị có thời hạn 5 phút vẫn có blast radius lớn trong 5 phút đó. Thời hạn và permission scope phải được thiết kế cùng nhau.

### Không truyền credential qua browser

Browser chỉ nên gửi request đã xác thực đến IDP. Token provider được cấp ở backend cho adapter. Không trả cloud secret, Kubernetes bearer token hoặc secret manager credential về trình duyệt. UI chỉ cần operation ID, trạng thái và resource reference.

Không ghi token vào log, trace, exception message hoặc job parameter có thể được xem bởi người không có quyền. Nếu provider yêu cầu secret tĩnh trong trường hợp đặc biệt, cần lưu trong secret manager, giới hạn quyền đọc, rotation và kế hoạch loại bỏ.

## Delegation và ngăn confused deputy

IDP thường thay mặt developer gọi hệ thống khác. Điều này tạo nguy cơ confused deputy: adapter có quyền rộng hơn người yêu cầu và bị dụ sử dụng quyền đó cho resource mà người dùng không được phép truy cập.

Ví dụ, developer thuộc team-commerce gửi request với service ID của team-payments. Nếu adapter chỉ tin service ID trong payload và dùng cloud role có quyền toàn account, adapter có thể tạo hoặc sửa tài nguyên ngoài phạm vi của caller.

Để ngăn điều này:

- Xác thực actor và kiểm tra quyền trên service trước khi tạo operation.
- Lấy owner, environment và resource mapping từ nguồn có thẩm quyền.
- Ký hoặc lưu operation context để adapter kiểm chứng nguồn gốc.
- Ràng buộc token với audience, adapter, job type và resource scope.
- Không cho client tự chọn role hoặc provider account.
- Adapter kiểm tra operation ID và quyền của operation trước mỗi hành động nhạy cảm.
- Không cho phép một job đổi scope giữa chừng mà không có policy evaluation mới.
- Ghi actor ban đầu và execution principal trong audit.

Nếu cần delegation theo người dùng, dùng token exchange hoặc on-behalf-of flow có audience và scope giới hạn. Nếu dùng automation identity, phải giữ actor context để audit và policy vẫn kiểm tra người dùng có quyền yêu cầu công việc đó.

## Kiểm tra quyền ở mỗi bước của workflow

Một operation bất đồng bộ có thể kéo dài nhiều phút. Quyền hợp lệ lúc khởi chạy chưa chắc vẫn hợp lệ lúc thực thi: người dùng có thể bị loại khỏi team, service đổi owner, environment bị đóng hoặc request bị cancel.

Với các bước nhạy cảm, workflow nên kiểm tra:

1. Actor còn hợp lệ và được phép yêu cầu action không?
2. Operation chưa bị cancel/expire không?
3. Service và environment vẫn ở lifecycle cho phép không?
4. Owner/team và resource scope có thay đổi từ lúc plan không?
5. Permission lease còn hiệu lực không?
6. Policy version hiện tại có còn cho phép thao tác không?
7. Có approval hoặc change record bắt buộc không?

Đối với thao tác phá hủy hoặc thay đổi production, nên kiểm tra lại ngay trước commit. Có thể dùng optimistic concurrency bằng resource version/ETag để tránh thao tác dựa trên context cũ. Nếu scope hoặc owner đã đổi, operation dừng và chuyển sang review thay vì tiếp tục bằng quyền cũ.

## Quyền đọc và quyền ghi phải tách biệt

Nhiều adapter chỉ cần đọc dữ liệu để validate hoặc hiển thị trạng thái. Không nên cấp quyền ghi chỉ để dùng chung một client:

- Adapter inventory chỉ cần list/get/describe.
- Adapter telemetry chỉ cần query trong phạm vi được phép.
- Adapter CI observer chỉ cần đọc run/status/report.
- Adapter policy validator chỉ cần đọc metadata và evaluate policy.
- Adapter provisioner cần create và có thể read/tag resource do nó tạo.
- Adapter cleanup cần delete/suspend trong phạm vi ownership đã xác minh.

Tách read-only principal với mutation principal giúp giảm rủi ro. Có thể cùng một service cung cấp cả hai API nhưng dùng credential riêng. Đặc biệt, thao tác delete, rotate key, update IAM, đổi owner và sửa network policy cần permission riêng, điều kiện rõ và audit chi tiết.

## Kubernetes RBAC minh họa

Một adapter chỉ tạo và đọc namespace trong cluster development không cần ClusterRoleBinding tới cluster-admin. Có thể cấp Role ở namespace quản lý hoặc một ClusterRole giới hạn resource type và verb nếu thao tác tạo namespace bắt buộc ở cấp cluster.

Ví dụ Role chỉ cho phép adapter quản lý một số resource trong namespace ứng dụng:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: idp-workload-deployer
  namespace: team-commerce-dev
rules:
  - apiGroups: [""]
    resources: ["configmaps", "services"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
~~~

Đây là ví dụ minh họa, không phải manifest áp dụng trực tiếp. Cần xem xét quyền delete, secrets, serviceaccounts, jobs, ingress và các resource khác theo workload. Nếu adapter chỉ apply deployment, không cấp quyền đọc secret chỉ vì ứng dụng có secret. Không cấp quyền tạo Role/RoleBinding cho adapter triển khai ứng dụng trừ khi có một workflow quản lý quyền riêng.

Tạo namespace là thao tác cluster-scoped. Nếu cần, dùng một adapter provisioner riêng với quyền tối thiểu trên namespaces và các bước gắn label/quota/network policy chuẩn. Adapter deploy workload không cần quyền tạo namespace hoặc thay đổi RBAC cluster.

## Quyền cloud IAM minh họa

Cloud adapter nên dùng role riêng cho từng capability. Ví dụ:

- inventory-reader: đọc danh sách resource và metadata.
- development-provisioner: tạo một số loại resource trong account/project development.
- artifact-publisher: ghi vào registry path của service.
- runtime-deployer: cập nhật workload trong cluster/project được chỉ định.
- cleanup-worker: xóa resource được xác nhận do IDP quản lý và đã qua lifecycle policy.

Policy nên giới hạn action, resource ARN/ID, region, account/project và tag condition nếu provider hỗ trợ. Với create operation, resource ID có thể chưa tồn tại trước khi tạo; khi đó cần giới hạn theo account, region, resource type và request tags, sau đó xác minh ownership và ghi mapping ngay khi resource được tạo.

Không nên dựa vào một tag do client tự gửi như owner=team-commerce để cấp quyền. Tag có thể được giả mạo nếu caller có quyền ghi tùy ý. Nguồn ownership phải đến từ catalog/control plane đã xác thực; adapter chỉ gắn tag do control plane cấp.

## Quản lý secret và quyền đọc secret

Quyền sử dụng secret cần tách thành các hành động:

- Đọc metadata/reference của secret.
- Cấp lease hoặc mount secret cho workload.
- Đọc giá trị secret.
- Rotate secret.
- Revoke lease.
- Delete secret.

Adapter provisioning thường chỉ cần yêu cầu secret lease hoặc gắn reference; không cần đọc secret value. Adapter catalog không cần quyền truy cập secret. Adapter runtime có thể cho phép workload nhận secret ở runtime qua identity, trong khi IDP chỉ lưu reference và policy.

Secret path nên được giới hạn theo service và environment, ví dụ services/svc-7f31/staging/database. Không cấp quyền read/* toàn bộ secret store cho một adapter chỉ phục vụ staging. Cần audit actor, workload identity, secret path, lease ID, thời gian và lý do truy cập; không ghi secret value vào audit.

## Quyền cho CI/CD và mã chưa tin cậy

CI adapter có thể trigger pipeline hoặc đọc trạng thái, nhưng runner mới là nơi thực thi mã. Hai quyền này cần được tách.

- Adapter trigger chỉ được gọi pipeline key đã được catalog liên kết và parameters nằm trong allowlist.
- Adapter observer chỉ được đọc status/report và không được cancel hoặc sửa workflow.
- Runner của pull request từ fork không tin cậy không nhận secret production hoặc token có quyền ghi source control.
- Publish artifact và deploy là các capability riêng, được cấp sau khi quality gate và policy đạt.
- Production promotion cần workflow/approval được bảo vệ; không dựa vào tham số do PR tự gửi.
- Cache, artifact và workspace phải được phân vùng theo trust level.

Không để token của IDP control plane được chuyển nguyên vẹn vào container chạy mã ứng dụng. Runner nhận credential riêng với audience và scope cụ thể, có thời hạn theo job.

## Quyền cho quan sát và hỗ trợ vận hành

Adapter observability thường cần read-only nhưng dữ liệu log/trace có thể chứa thông tin nhạy cảm. Quyền đọc nên được giới hạn theo:

- Service và environment.
- Signal type: metrics, logs, traces, events.
- Data classification và field redaction.
- Khoảng thời gian và retention.
- Tenant hoặc team.
- Hành động query/export.

Một developer có thể xem metric và log của service mình sở hữu nhưng không được export toàn bộ log của tenant khác. Quyền xem dashboard không tự động cấp quyền truy vấn raw event hoặc tải dữ liệu. Với production, có thể cần step-up authentication hoặc access request cho dữ liệu nhạy cảm.

## Cấp quyền tạm thời (JIT) và phê duyệt

Just-in-time access (JIT) cấp quyền chỉ khi có nhu cầu và trong thời gian giới hạn. Nó phù hợp với các thao tác ít xảy ra hoặc rủi ro cao như production mutation, secret rotation, resource deletion và break-glass.

Một workflow JIT:

1. Người dùng chọn action, resource và lý do.
2. IDP xác minh identity, team, service ownership và ticket/incident nếu cần.
3. Policy engine đánh giá mức rủi ro và yêu cầu approval.
4. Approver xem phạm vi, thời hạn và tác động.
5. Broker cấp lease/role tạm thời với scope đã phê duyệt.
6. Adapter thực hiện đúng action.
7. Lease hết hạn hoặc bị revoke; operation lưu kết quả.
8. Audit ghi actor, approver, principal thực thi, action, resource và thời gian.

Không cấp quyền dài hạn chỉ vì một người có thể cần nó vào một ngày nào đó. Nếu một capability được sử dụng thường xuyên, hãy đưa nó vào Golden Path với scope và guardrail chuẩn thay vì tạo ngoại lệ JIT liên tục.

## Thu hồi quyền và vòng đời adapter

Quyền cần thay đổi khi adapter được triển khai, nâng cấp, thay provider, ngừng hoạt động hoặc khi owner team thay đổi.

Các sự kiện cần kích hoạt review:

- Adapter mới được đăng ký.
- Adapter thay đổi code hoặc provider API.
- Job type mới được thêm.
- Permission bundle được nâng version.
- Service chuyển owner hoặc environment lifecycle.
- Team/identity bị vô hiệu hóa.
- Token bị nghi lộ hoặc có hoạt động bất thường.
- Adapter ngừng hoạt động hoặc bị thay thế.

Quy trình decommission adapter:

1. Chặn nhận job mới.
2. Chờ hoặc cancel job đang chạy theo policy.
3. Revoke token/lease và workload federation binding.
4. Thu hồi IAM role, Kubernetes binding, OAuth grant hoặc secret access.
5. Xóa webhook hoặc integration credential không còn dùng.
6. Kiểm tra quyền tồn dư và resource ownership.
7. Lưu audit record và cập nhật catalog.

Không chỉ xóa adapter deployment rồi giả định credential tự mất. Quyền có thể tồn tại ở provider, service account, trust policy hoặc secret store.

## Kiểm soát thay đổi quyền

Permission bundle và policy cần được quản lý như code:

- Lưu trong repository được bảo vệ.
- Review bởi owner của capability và security khi thay đổi nhạy cảm.
- Có version, changelog và test policy.
- Kiểm tra quyền thừa (unused permissions) và quyền mở rộng ngoài dự kiến.
- Có diff rõ trước/sau khi thay đổi.
- Có rollback hoặc thu hồi nhanh khi policy sai.
- Triển khai canary theo adapter hoặc environment.
- Định kỳ recertify role, scope và exception.

Một thay đổi từ read-only sang write hoặc từ staging sang production là thay đổi rủi ro đáng kể. Không nên gộp nó vào một bản cập nhật adapter thông thường mà không có review quyền.

## Audit và khả năng truy vết

Mỗi thao tác qua adapter cần để lại một chuỗi bằng chứng có thể liên kết:

- Actor ID và authentication context.
- Service ID, owner team và environment ID.
- Adapter ID, version và workload identity.
- Job type, operation ID và request ID.
- Permission bundle/policy version và decision.
- Action, resource ID, provider account/project và scope.
- Thời điểm cấp, dùng, gia hạn và thu hồi credential.
- Provider request ID và kết quả.
- Approval/ticket/incident reference nếu có.
- Lý do từ chối hoặc lỗi.

Audit phải ghi cả quyết định deny. Các lần bị từ chối có thể cho thấy portal đang đưa ra hành động không hợp lệ hoặc có nỗ lực truy cập ngoài phạm vi.

Không ghi token, password hoặc secret value. Log phải có bảo vệ chống sửa đổi và quyền đọc riêng. Với dữ liệu nhạy cảm, giữ metadata đủ để điều tra nhưng không sao chép payload vào audit.

## Phát hiện quyền thừa và hành vi bất thường

Ngoài việc kiểm tra policy lúc cấp, nền tảng nên đo quyền được sử dụng:

- Adapter có gọi action ngoài danh sách đã đăng ký không?
- Credential có truy cập resource ngoài service/environment scope không?
- Một adapter có quyền nhưng không dùng trong thời gian dài không?
- Có request delete hoặc IAM mutation tăng bất thường không?
- Token có được dùng từ audience, workload hoặc region không dự kiến không?
- Có nhiều lần deny do owner mismatch hoặc resource scope mismatch không?
- Một job có giữ lease lâu hơn thời gian dự kiến không?

Có thể so sánh permission bundle được cấp với action thực tế để xác định quyền không cần thiết. Tuy nhiên, không tự động xóa quyền chỉ vì chưa thấy dùng trong một cửa sổ ngắn; một workflow backup hoặc recovery có thể chỉ chạy định kỳ. Review cần biết lịch vận hành và yêu cầu dự phòng.

## Xử lý lỗi và ranh giới an toàn

Khi identity broker hoặc policy engine không khả dụng, hệ thống cần quyết định fail closed cho thao tác nhạy cảm. Không nên dùng token quản trị dự phòng để tiếp tục provision hoặc delete. Với thao tác read-only ít rủi ro, có thể dùng cache policy trong thời hạn ngắn nếu tổ chức đã định nghĩa rõ, nhưng phải ghi trạng thái policy evaluation degraded.

Một số tình huống:

| Tình huống | Hành vi phù hợp |
| --- | --- |
| Token hết hạn trước khi job hoàn tất | Xin lease mới sau khi kiểm tra operation còn hợp lệ; không dùng credential cũ |
| Service owner đổi giữa operation | Dừng bước mutation tiếp theo và đánh giá lại authorization |
| Resource ID không thuộc service trong context | Deny, audit và đưa vào review |
| Provider API timeout sau mutation | Tra cứu trạng thái bằng request/correlation ID trước khi retry |
| Policy engine unavailable | Fail closed cho mutation; hiển thị rõ lý do |
| Job bị cancel | Ngăn cấp lease mới, revoke credential và xử lý compensation nếu cần |
| Adapter bị compromise | Disable identity, revoke grants, isolate worker và điều tra audit |
| Permission bundle bị thu hồi | Chặn job mới; job đang chạy dừng ở checkpoint an toàn |

Adapter cần kiểm tra quyền ở phía server/provider. UI ẩn nút hoặc client-side validation không phải security boundary. Nếu provider không hỗ trợ scope đủ nhỏ, cần thêm broker/proxy hoặc tách account/project để tạo ranh giới mạnh hơn.

## Ví dụ end-to-end: tạo database cho order-api

Developer thuộc team-commerce yêu cầu tạo database cho order-api trong staging. IDP xác thực người dùng và xác minh service catalog cho biết service ID svc-7f31 do team-commerce sở hữu. Policy kiểm tra người dùng có quyền provision trong staging, quota còn đủ và profile database được phép.

Control plane tạo operation op-82d1 với job type provision-database, service ID, environment ID và resource profile. Adapter cloud-provisioner nhận operation đã xác thực. Identity broker đổi workload assertion thành temporary credential với quyền tạo database trong project staging, region và tag scope được cho phép.

Adapter tạo resource, gắn metadata do control plane xác nhận, lưu provider resource ID và phát kết quả. Secret adapter riêng cấp lease cho database credential path của service; cloud-provisioner không cần đọc secret value. Catalog cập nhật resource mapping và secret reference. Khi operation kết thúc, temporary credential hết hạn; lease secret được quản lý theo lifecycle của database.

Nếu cùng developer gửi request tới service thuộc team khác, control plane từ chối trước khi cấp credential. Nếu adapter cố truy cập resource ngoài scope, provider policy hoặc broker từ chối và audit ghi lại principal, operation, action và resource bị yêu cầu.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant I as IDP Control Plane
    participant P as Policy Engine
    participant B as Identity Broker
    participant A as Cloud Adapter
    participant C as Cloud Provider
    participant S as Secret Adapter
    D->>I: Request database for service/env
    I->>P: Actor + service + job type + scope
    P-->>I: Allow provision-database
    I->>B: Verified operation context
    B->>P: Adapter identity + resource scope
    P-->>B: Scoped role, short lease
    B->>C: Exchange for temporary credential
    C-->>B: Temporary token
    B-->>A: Scoped credential / lease
    A->>C: Create database
    C-->>A: Provider resource ID
    A-->>I: Result + resource mapping
    I->>S: Request secret lease/reference
    S-->>I: Secret reference
    I-->>D: Operation status and resource link
~~~

Ví dụ cho thấy một workflow có thể dùng nhiều adapter nhưng mỗi adapter chỉ cần capability riêng. Cloud adapter tạo resource; secret adapter cấp lease; catalog ghi metadata; không adapter nào cần quyền quản trị toàn bộ IDP hoặc toàn bộ cloud account.

## Đo hiệu quả của least privilege

Đội nền tảng và security có thể theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Adapter identity coverage | Tỷ lệ adapter có identity riêng và owner hợp lệ |
| Job-scoped credential coverage | Tỷ lệ job dùng credential có scope theo operation |
| Short-lived credential adoption | Tỷ lệ credential có thời hạn ngắn thay cho secret tĩnh |
| Excess permission count | Số action/resource scope được cấp nhưng không cần |
| Permission review completion | Tỷ lệ adapter/bundle được recertify đúng kỳ |
| Denied request rate | Tỷ lệ request bị policy từ chối, phân loại theo lý do |
| Cross-tenant access attempts | Số lần yêu cầu resource ngoài tenant/service scope |
| Credential revocation latency | Thời gian từ cancel/incident đến khi quyền bị thu hồi |
| Unused grant age | Tuổi của quyền không còn được sử dụng |
| Adapter audit coverage | Tỷ lệ action có actor, operation, resource và provider result |
| Privileged action approval coverage | Tỷ lệ thao tác nhạy cảm có approval theo policy |
| Adapter compromise blast radius | Số resource/account có thể bị ảnh hưởng bởi một identity |

Không nên tối ưu bằng cách làm tỷ lệ deny bằng zero. Deny là một phần bình thường của policy enforcement. Cần phân biệt deny hợp lệ với lỗi cấu hình gây cản trở developer. Theo dõi cả thời gian hoàn thành self-service job và số ngoại lệ giúp đánh giá liệu permission model có vừa an toàn vừa sử dụng được.

## Các lỗi thiết kế thường gặp

- **Một service account quản trị cho mọi adapter:** một credential bị lộ ảnh hưởng nhiều hệ thống.
- **Cấp quyền theo provider thay vì action:** adapter có quyền rộng hơn nhu cầu.
- **Không ràng buộc resource scope:** quyền đúng loại nhưng áp dụng sai service, tenant hoặc environment.
- **Tin service ID do client gửi:** tạo confused deputy và truy cập chéo team.
- **Dùng token người dùng cho mọi job:** credential người dùng bị chuyển đến nơi thực thi không cần thiết.
- **Token ngắn hạn nhưng quyền quá rộng:** giảm thời gian rủi ro nhưng không giảm blast radius.
- **Cấp read và write cùng lúc:** adapter quan sát có thể sửa hoặc xóa dữ liệu.
- **Adapter deploy có cluster-admin:** lỗi deployment có thể tác động toàn cluster.
- **Cấp quyền secret store tổng thể:** một adapter có thể đọc secret của service khác.
- **Dùng tag do caller tự đặt làm bằng chứng ownership:** metadata có thể bị giả mạo.
- **Không kiểm tra quyền ở bước thực thi:** operation chạy với context đã cũ sau khi owner hoặc lifecycle thay đổi.
- **Không revoke khi adapter ngừng hoạt động:** provider grant tồn tại sau khi integration bị xóa.
- **Không audit deny và token lifecycle:** khó điều tra hành vi bất thường.
- **Fail open khi policy engine lỗi:** mutation vẫn chạy bằng quyền dự phòng rộng.
- **Không có owner cho permission bundle:** quyền được mở rộng mà không ai chịu trách nhiệm.

## Lộ trình triển khai

1. **Inventory adapter và job type:** liệt kê provider, operation, resource scope, owner và credential hiện tại.
2. **Xác định system identity:** tách human, control plane, adapter và job identity.
3. **Thiết kế action/resource taxonomy:** đặt capability rõ ràng theo thao tác và loại resource.
4. **Tạo permission bundle nhỏ:** read, trigger, provision, deploy, observe, secret lease và cleanup.
5. **Thiết lập workload federation:** ưu tiên token exchange và temporary credential.
6. **Ràng buộc scope:** tenant, service, environment, account/project, namespace và resource ownership.
7. **Thêm policy evaluation:** kiểm tra actor, adapter, job type, context và thời hạn trước thao tác.
8. **Bổ sung audit/correlation:** liên kết actor, operation, adapter principal và provider request.
9. **Thử nghiệm read-only trước:** chuyển observer adapter sang identity riêng rồi mới triển khai mutation adapter.
10. **Tách production và cleanup:** dùng identity riêng, approval/JIT và kiểm tra dependency.
11. **Review quyền định kỳ:** phát hiện grant không dùng, scope rộng và credential tồn dư.
12. **Đo và cải tiến:** theo dõi deny reason, self-service completion, revocation latency và blast radius.

Có thể bắt đầu với các adapter rủi ro cao như cloud provisioner, Kubernetes deployer và secret broker. Thực hiện theo từng nhóm capability, xác minh log/audit và đường rollback trước khi thu hồi quyền cũ.

## Checklist trước khi cấp quyền cho adapter

1. Adapter có ID, owner team và workload identity riêng không?
2. Job type cụ thể và action list đã được xác định chưa?
3. Resource scope có giới hạn theo tenant, service, environment và provider account/project không?
4. Actor và service ownership có được control plane xác minh không?
5. Permission bundle có tách read, trigger, provision, deploy, observe, secret và delete không?
6. Token có audience phù hợp, thời hạn ngắn và scope hẹp không?
7. Credential có được cấp ở backend thay vì gửi qua browser không?
8. Adapter có thể tự chọn role/account hoặc mở rộng scope từ payload không?
9. Policy có kiểm tra lại trước bước mutation nhạy cảm không?
10. Có approval/JIT cho production, IAM mutation, secret rotation và deletion không?
11. Có cơ chế revoke khi job cancel, adapter decommission hoặc incident xảy ra không?
12. Audit có actor, adapter, job, service, resource, policy version và provider request ID không?
13. Có phát hiện unused grants, excessive permissions và cross-tenant attempts không?
14. Khi policy engine/broker lỗi, mutation có fail closed không?
15. Permission bundle có owner, version, changelog và review định kỳ không?

## Kết luận

Cấp quyền tối thiểu cho từng adapter và loại công việc là cách IDP giới hạn tác động của lỗi, credential bị lộ và thao tác sai phạm vi. Mỗi adapter cần identity riêng; mỗi job cần capability phù hợp; mỗi quyền phải gắn với action, resource, context và thời hạn. RBAC xác định vai trò, ABAC giới hạn theo thuộc tính; workload identity và token ngắn hạn giảm phụ thuộc vào secret tĩnh; policy evaluation, JIT, revocation và audit duy trì kiểm soát trong suốt vòng đời operation.

Khi IDP tách quyền đọc, trigger, provision, deploy, observe, secret lease và cleanup; xác minh service/owner từ nguồn có thẩm quyền; đồng thời kiểm tra lại scope trước mutation, mỗi integration chỉ có thể làm đúng phần việc được giao. Điều đó giúp developer tiếp tục tự phục vụ qua Golden Path mà không phải trao quyền quản trị rộng cho toàn bộ hệ thống nền tảng.
