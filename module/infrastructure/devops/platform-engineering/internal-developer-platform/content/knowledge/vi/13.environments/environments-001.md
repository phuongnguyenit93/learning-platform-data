# Mô hình hóa môi trường phát triển, kiểm thử, tiền sản xuất và sản xuất

Trong một **Internal Developer Platform (IDP)**, thao tác “Deploy orders-api lên staging” tưởng như đơn giản nhưng ẩn chứa nhiều câu hỏi: **staging** là một namespace, một cluster, một tài khoản cloud hay một ngữ cảnh logic? Bản build nào được phép đưa lên? Database nào được sử dụng? Quyền của ai được cấp? Khi thất bại, ai chịu trách nhiệm? Làm sao bảo đảm quy trình thử nghiệm không ảnh hưởng dữ liệu và người dùng production?

Nếu mỗi đội định nghĩa **development**, **testing**, **pre-production** và **production** theo một cách riêng, tổ chức dễ gặp cấu hình lệch chuẩn, phát hành thiếu kiểm chứng, rò rỉ dữ liệu, cấp tài nguyên mồ côi và khó truy vết sự cố. Ngược lại, cố ép tất cả môi trường thành bốn cluster giống hệt nhau cũng có thể quá đắt, thiếu linh hoạt và không phù hợp nhiều loại workload.

Mục tiêu của bài là **mô hình hóa môi trường như một khái niệm có hợp đồng, quyền sở hữu và vòng đời trong IDP**. Platform Engineering thiết kế các loại môi trường và golden paths; developer tự tạo dịch vụ, cấp tài nguyên, triển khai theo quyền; security và SRE đóng góp các guardrails và yêu cầu độ tin cậy. Cách làm này phù hợp phạm vi module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: coi nền tảng phát triển nội bộ là sản phẩm giúp lập trình viên tập trung vào logic nghiệp vụ thay vì tự lặp lại mọi thao tác hạ tầng.

## 1. Environment là gì? Không chỉ là một cluster

**Environment (môi trường)** là **ngữ cảnh logic mà một phiên bản phần mềm được xây dựng, kiểm thử, triển khai hoặc chạy trong đó**, gắn với một tập đặc tính: mục đích sử dụng, nhóm người được phép thao tác, mức cô lập, chính sách dữ liệu, tài nguyên, cấu hình, quy tắc phát hành, độ tin cậy và vòng đời.

Ví dụ, **production** có thể gồm nhiều cluster ở nhiều vùng hoặc nhiều tài khoản cloud; **testing** có thể gồm hàng trăm môi trường tạm theo pull request; **development** có thể là laptop, sandbox chia sẻ hoặc môi trường từ xa. Vì vậy:

> **Environment là ngữ cảnh và tập quy tắc; cluster, namespace, account và region là những nơi hoặc cơ chế thực thi ngữ cảnh đó.**

Một định nghĩa môi trường đủ hữu ích phải trả lời:

1. **Mục đích:** developer làm gì ở đây, loại kiểm chứng nào được hỗ trợ?
2. **Đối tượng và quyền:** ai được tạo, thay đổi, triển khai, đọc logs hoặc xóa?
3. **Workload và dữ liệu:** service nào chạy, dùng tài nguyên nào, dữ liệu có nhạy cảm không?
4. **Cô lập:** ranh giới tác động tới môi trường khác nằm ở đâu?
5. **Cấu hình và secrets:** giá trị nào được cấp theo môi trường, ai sở hữu nguồn của chúng?
6. **Phát hành:** artifact đi vào môi trường theo hợp đồng và cổng kiểm tra nào?
7. **Vận hành:** trạng thái, health, SLO/SLI, backup, hỗ trợ và audit cần có?
8. **Vòng đời:** tồn tại lâu dài hay tạm thời, bao giờ và bằng cách nào bị thu hồi?

**Môi trường không nên được suy ra chỉ từ tên namespace**. Tên như prod hoặc stage không tự đảm bảo IAM, network, encryption, dữ liệu hay deployment policy đã đúng.

## 2. Bốn loại môi trường và mục tiêu khác nhau

Các thuật ngữ phổ biến không phải chuẩn bắt buộc toàn ngành; tổ chức cần định nghĩa chính thức trong **environment contract**. Bốn loại sau là cách phân nhóm thường gặp.

### 2.1. Phát triển — Development (dev)

**Mục tiêu:** tạo vòng phản hồi ngắn cho developer khi viết và sửa mã.

- Có thể chạy local, qua container dev, môi trường từ xa của cá nhân hoặc namespace chia sẻ.
- Ưu tiên khởi động nhanh, debug, hot reload, dữ liệu giả và quyền thay đổi trong phạm vi nhỏ.
- Có thể dùng mock/stub cho hệ thống bên ngoài; không nhất thiết có cùng quy mô hạ tầng với production.
- Một số môi trường development tồn tại lâu dài; một số tạm thời và tự xóa.
- Không được mặc định quyền dev là quyền quản trị cloud hoặc được xem dữ liệu production.

**Điểm cần làm rõ:** một service có thể có nhiều dev instances cho những developer khác nhau. “Dev” có thể chỉ **loại môi trường** chứ không phải một địa chỉ duy nhất.

### 2.2. Kiểm thử — Testing (test/QA/integration)

**Mục tiêu:** kiểm chứng tính đúng của thay đổi một cách có thể lặp lại và đo được.

- Có thể phục vụ integration, contract, end-to-end, regression, performance hoặc security tests.
- Cần bộ dữ liệu có kiểm soát, chuẩn bị trạng thái ban đầu và khả năng reset môi trường.
- Mức cô lập tùy loại test: unit/contract test có thể chạy hoàn toàn trong CI; integration test cần resource thực.
- Kiểm thử tải có thể cần đặc tính tài nguyên riêng và hạn chế làm ảnh hưởng các test khác.
- Nên có khả năng tạo môi trường theo branch/pull request khi chi phí cho phép.

**Điểm cần làm rõ:** “testing” không nhất thiết là một cluster QA duy nhất. Các loại test có thể chạy ở nhiều môi trường độc lập theo mục tiêu.

### 2.3. Tiền sản xuất — Pre-production (preprod/staging)

**Mục tiêu:** kiểm chứng bản phát hành và những đặc tính vận hành quan trọng **gần với production** trước khi phát hành cho người dùng thật.

- Ưu tiên độ tương đồng ở những điểm ảnh hưởng rollout: runtime, network policy, identity model, service dependencies, CI/CD, logging, readiness và migration.
- Thường dùng để chạy smoke tests, release candidate verification, thử rollback và kiểm tra vận hành.
- Có thể sử dụng quy mô nhỏ hơn production nếu điều đó không làm vô hiệu các kiểm chứng mong muốn.
- Không nên sao chép secrets production hoặc dữ liệu khách hàng thật mà chưa có xử lý và quyền hợp pháp/phù hợp.
- Không nên xem việc “đã chạy qua staging” là bảo đảm tuyệt đối rằng production sẽ thành công.

**Điểm cần làm rõ:** staging và preprod thường được dùng thay nhau, nhưng một tổ chức có thể tách “staging cho tích hợp” với “preprod cho kiểm chứng bản phát hành”. Hợp đồng phải nói rõ ý nghĩa, không chỉ dựa vào tên.

### 2.4. Sản xuất — Production (prod)

**Mục tiêu:** phục vụ người dùng hoặc khối lượng công việc nghiệp vụ thật, theo mức tin cậy và kiểm soát được cam kết.

- Yêu cầu danh tính và phân quyền nghiêm ngặt, bảo vệ dữ liệu, khả năng khôi phục, giám sát và audit.
- Triển khai theo policy về artifact, kiểm thử, phê duyệt theo rủi ro, rollout, rollback và khả năng ứng cứu.
- Có owner ứng dụng, owner thành phần nền tảng và kênh hỗ trợ được phân định rõ.
- Có thể trải trên nhiều vùng, cụm, tài khoản hoặc tenant; một service có thể có nhiều deployment production.
- Tính sẵn sàng, RPO/RTO, SLI/SLO và phương án sự cố cần theo tác động nghiệp vụ, không chỉ theo nhãn prod.

**Điểm cần làm rõ:** production không đồng nghĩa một cluster duy nhất và cũng không có nghĩa mọi service đều cần cùng một SLO.

## 3. Ma trận so sánh dev, test, preprod và prod

| Khía cạnh | Development | Testing | Pre-production | Production |
| --- | --- | --- | --- | --- |
| **Mục tiêu chính** | Tạo và debug thay đổi. | Kiểm tra tính đúng, tích hợp và đặc tính cần đo. | Kiểm chứng release candidate và vận hành gần production. | Phục vụ workload/khách hàng thật. |
| **Người sử dụng** | Developer hoặc nhóm nhỏ. | CI, QA, developer, security/test owners. | Nhóm phát hành, application owner, SRE. | Người dùng, workload thật, on-call và chủ dịch vụ. |
| **Tốc độ thay đổi** | Rất cao, linh hoạt. | Theo test run/pipeline. | Có kiểm soát theo bản phát hành. | Theo quy tắc rủi ro, quan sát và khôi phục. |
| **Vòng đời** | Cá nhân, chia sẻ hoặc tạm thời. | Thường có thể reset/tạo lại. | Thường tương đối ổn định. | Dài hạn, thay đổi có kiểm soát. |
| **Dữ liệu** | Synthetic hoặc dữ liệu được phép dùng. | Fixtures, synthetic, dữ liệu được xử lý phù hợp. | Dữ liệu đại diện cho hành vi cần kiểm chứng nhưng bảo vệ quyền riêng tư. | Dữ liệu nghiệp vụ thật theo chính sách. |
| **Tài nguyên** | Tiết kiệm và linh hoạt. | Theo loại kiểm thử, có thể tăng tạm thời. | Tương đồng ở khía cạnh cần kiểm chứng. | Theo capacity, availability và risk. |
| **Quyền** | Self-service trong sandbox. | Service accounts/CI với phạm vi hẹp. | Phân quyền giới hạn, kiểm soát thay đổi. | Least privilege, audit, separation of duties theo chính sách. |
| **Kiểm soát release** | Build/test cơ bản. | CI gates và kết quả test. | Release validation, smoke, rollback drills thích hợp. | Release policy, kiểm chứng, progressive delivery và monitoring. |
| **Quan sát** | Logs/debug nhanh. | Test results, traces, resource telemetry. | Health, logs, readiness và hành vi kiểm chứng. | SLI/SLO, alerts, incidents, audit và customer impact. |
| **Khôi phục** | Tạo lại/reset có thể chấp nhận. | Repeatable fixtures và cleanup. | Recreate hoặc rollback theo kịch bản. | Backup, recovery, failover và xử lý dữ liệu theo yêu cầu. |

Ma trận là **mẫu khởi đầu**, không phải quyền mặc định. Ví dụ test performance có thể cần tài nguyên lớn, còn một production workload ít quan trọng có thể chấp nhận thời gian ngừng hoạt động đã công bố. Quy tắc thực tế phải được xác định theo workload, dữ liệu, rủi ro và chính sách của tổ chức.

## 4. Tách loại môi trường khỏi thực thể môi trường

Để mô hình có thể mở rộng, nên phân biệt:

- **Environment class/type:** development, testing, preproduction, production — mô tả mục đích và profile chính sách.
- **Environment instance:** một ngữ cảnh cụ thể được cấp cho team/workload, ví dụ checkout-test-pr-217 hoặc payments-prod-ap-southeast.
- **Execution target:** project/account/cluster/namespace/region mà instance sử dụng.
- **Deployment:** một phiên bản artifact và cấu hình cụ thể được triển khai vào environment instance.
- **Resource binding:** database, queue, secret reference, identity, bucket và các tài nguyên được gắn với service/environment.
- **Policy profile:** quyền, quota, network, release gates, retention và tiêu chí vận hành tương ứng.

Không nên dùng một trường duy nhất tên environment để đồng thời chứa class, cluster name, region và tenant. Một mô hình hỗn hợp như vậy khó cho tự phục vụ, phân quyền và truy vết chi phí.

### Ví dụ một tổ chức có nhiều instance

| Environment class | Instance ví dụ | Execution target | Ghi chú |
| --- | --- | --- | --- |
| Development | dev-alice-orders | Namespace trong sandbox cluster | Tạm thời, thuộc developer/team. |
| Development | checkout-dev-shared | Project cloud dành cho nhóm | Chia sẻ, có giới hạn và quyền nhóm. |
| Testing | orders-pr-217 | Namespace được tạo theo PR | Tự xóa sau khi PR đóng, dữ liệu giả. |
| Testing | orders-loadtest | Runtime dành cho performance test | Có lịch và giới hạn để không ảnh hưởng prod. |
| Pre-production | orders-preprod | Account/cluster staging | Có pipeline giống hành trình production ở các điểm quan trọng. |
| Production | orders-prod-region-a | Cluster production vùng A | Một phần của production footprint. |
| Production | orders-prod-region-b | Cluster production vùng B | Có thể dùng cho dự phòng hoặc phục vụ lưu lượng. |

Nhiều instance có thể cùng class, và một instance có thể chứa nhiều service nếu chính sách cho phép. **Loại môi trường không phải địa chỉ hạ tầng**.

## 5. Mô hình quan hệ: service, environment, deployment và resource

Trong service catalog và IDP, quan hệ này quan trọng hơn tên folder:

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    SERVICE ||--o{ DEPLOYMENT : has
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
    ENVIRONMENT_CLASS ||--o{ ENVIRONMENT : defines_profile
    DEPLOYMENT }o--|| ARTIFACT : runs
    ENVIRONMENT ||--o{ RESOURCE_BINDING : contains
    SERVICE ||--o{ RESOURCE_BINDING : consumes
    RESOURCE ||--o{ RESOURCE_BINDING : referenced_by
    ENVIRONMENT ||--o{ EXECUTION_TARGET : maps_to
    ENVIRONMENT ||--o{ POLICY_DECISION : evaluated_under
~~~

Sơ đồ biểu diễn **quan hệ khái niệm**. Trong hệ thống thực, một instance có thể ánh xạ một hoặc nhiều execution targets; một resource dùng chung có thể được tham chiếu bởi nhiều service/instances. Resource binding không có nghĩa mỗi service sở hữu một bản sao database.

### Những bội số cần hiểu

1. **Một service → nhiều deployments:** cùng orders-api có thể có staging, production và các preview instances.
2. **Một environment → nhiều deployments:** một staging dùng chung có thể chứa API, worker, gateway và các dependency.
3. **Một artifact → nhiều deployments:** cùng digest đã kiểm thử được promote sang các môi trường khác với cấu hình thích hợp.
4. **Một resource → nhiều bindings:** một broker, cluster hoặc database instance có thể có nhiều consumer; quyền xóa không thể suy từ service tạo resource đầu tiên.
5. **Một environment class → nhiều instances:** testing có thể tạo theo branch/PR, production có thể trải nhiều region.
6. **Một environment → nhiều target thực thi:** khi cần multi-region hoặc migration hạ tầng, không cần đánh đồng environment ID với cluster ID.

**Environment identity cần ổn định** dù cluster được nâng cấp hoặc service được chuyển vùng. Những khóa ánh xạ như serviceId, environmentId, deploymentId, resourceId và artifactDigest giúp truy vết đúng đối tượng.

## 6. Hợp đồng môi trường (environment contract)

Đội Platform Engineering nên công bố một **hợp đồng tạo/sử dụng môi trường**, thay vì yêu cầu developer hiểu tất cả các trường cloud.

| Nhóm trường | Cần mô tả | Vì sao quan trọng |
| --- | --- | --- |
| **Identity và owner** | Environment ID, class, team, cost center, request actor. | Truy vết, phân quyền, trách nhiệm và chi phí. |
| **Purpose và lifecycle** | Dev/test/preprod/prod, shared hay ephemeral, TTL và điều kiện xóa. | Tránh resource mồ côi và xóa nhầm. |
| **Topology** | Target/profile, region, tenant, network zone và isolation tier. | Không lộ chi tiết hạ tầng không cần thiết nhưng giữ ranh giới tác động. |
| **Workload** | Loại service, artifact, config profile và deployment strategy. | Đảm bảo cách triển khai được hỗ trợ. |
| **Data** | Data classification, nguồn dữ liệu, retention, backup và restore policy. | Ngăn sao chép dữ liệu không hợp lệ. |
| **Access** | RBAC, workload identity, secret references, approval profile. | Quyền theo actor/action/environment. |
| **Resources** | Plans, quota, limit, resource ownership và dependency. | Kiểm soát capacity và ngân sách. |
| **Observability** | Logs, metrics, traces, SLI/SLO profile, alert routing, runbook. | Có thể biết trạng thái và xử lý sự cố. |
| **Release gates** | Test, scan, change approval, progressive rollout và rollback hooks. | Cân bằng tốc độ thay đổi với rủi ro. |
| **Status** | Accepted, provisioning, ready, degraded, deleting, error và lý do. | Tự phục vụ có thể theo dõi, retry và hỗ trợ. |

### Ví dụ khai báo mang tính minh họa

Đây là một schema **giả định để giải thích thiết kế**, không phải API chuẩn của Kubernetes hay một IDP cụ thể:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentRequest
metadata:
  name: checkout-test-pr-217
spec:
  environmentClass: testing
  ownerTeam: team-checkout
  purpose: pull-request-integration
  lifecycle:
    mode: ephemeral
    ttlHours: 48
    cleanupOn: pull-request-closed
  targetProfile: shared-sandbox
  region: region-a
  data:
    classification: synthetic
    fixtureSet: orders-contract-tests-v3
  access:
    developerRole: contributor
    workloadIdentityProfile: test-restricted
  resources:
    cpuPlan: small
    databasePlan: ephemeral-small
  observability:
    profile: test-standard
~~~

Một request tương tự cho **production** có thể bị từ chối nếu người dùng không có quyền, thiếu owner, region không phù hợp hoặc policy yêu cầu phê duyệt và bảo vệ dữ liệu bổ sung. **Không nên cho phép chỉ đổi environmentClass từ testing sang production để vượt qua các guardrails**.

### Trả trạng thái như một tác vụ bất đồng bộ

~~~json
{
  "requestId": "env-req-217",
  "environmentId": "checkout-test-pr-217",
  "environmentClass": "testing",
  "status": "provisioning",
  "statusUrl": "https://platform.example.org/environments/checkout-test-pr-217",
  "ownerTeam": "team-checkout"
}
~~~

Địa chỉ và định danh chỉ phục vụ minh họa. **Provisioning không đồng nghĩa Ready**. Khi tạo xong, phải kiểm tra các điều kiện cần thiết: network/IAM có hiệu lực, database và secrets reference dùng được, runtime target sẵn sàng và policy đã được áp dụng.

## 7. Mức cô lập: một phần của hợp đồng chứ không chỉ cấu hình mạng

**Isolation** trả lời “lỗi, thay đổi hoặc quyền của môi trường này có thể ảnh hưởng nơi nào?”. Nó cần được đánh giá trên nhiều chiều:

| Chiều cô lập | Câu hỏi thiết kế | Cơ chế tham khảo |
| --- | --- | --- |
| **Compute** | Một workload tăng tải có làm cạn tài nguyên của workload khác? | Cluster/pool riêng, quotas, limits, node isolation. |
| **Network** | Môi trường test có thể gọi hoặc kết nối resource production? | Network policies, accounts/VPC, firewall, private endpoints. |
| **Identity** | Credential dev có thể ghi production không? | IAM roles tách scope, federation, short-lived credentials. |
| **Data** | Có thể truy cập hoặc làm thay đổi dữ liệu thật? | Database riêng, data access controls, masking/synthetic data. |
| **CI/CD control plane** | Một pipeline test có quyền phát hành prod? | Protected environments, separation of duties, scoped tokens. |
| **Observability** | Logs/metrics giữa tenants có lộ dữ liệu không? | RBAC, tenant isolation, retention và labels chuẩn. |
| **Cost/capacity** | Test có chiếm hết quota hoặc ngân sách chung? | Budgets, per-team quota, TTL, scheduling, throttling. |
| **Failure domain** | Sự cố control plane, zone, region có lan rộng? | Phân vùng vùng triển khai, shared vs dedicated infrastructure. |

### Các cấp tách biệt thường gặp

1. **Cùng runtime, khác namespace/project:** chi phí thấp, cấp nhanh, nhưng có thể chia sẻ control plane và failure domain.
2. **Khác node pool hoặc network segment:** giảm một số tác động tài nguyên/mạng; chưa tách hoàn toàn quản trị.
3. **Khác cluster hoặc account:** tăng mức cô lập và khả năng kiểm soát, đồng thời tăng chi phí và gánh vận hành.
4. **Khác region/provider:** phục vụ yêu cầu data locality hoặc disaster recovery, nhưng có rủi ro độ trễ và phức tạp điều phối.

Không có quy tắc rằng **mỗi environment class phải có đúng một cluster riêng**. Chọn cấp cô lập theo dữ liệu, tác động sự cố, quyền, compliance, SLO và chi phí. Các môi trường production có rủi ro cao thường cần ranh giới mạnh hơn một sandbox dev, nhưng quyết định phải có cơ sở.

## 8. Configuration và secrets phải gắn với môi trường, không gắn cứng vào artifact

Một ứng dụng có thể dùng cùng mã nguồn và artifact nhưng cần **endpoint, feature flags, sizing, secret references và chính sách lưu dữ liệu khác nhau** theo environment.

Một thiết kế lành mạnh tách ba phần:

- **Immutable artifact:** bản đã build, kiểm thử, scan và ký/ghi nhận theo digest.
- **Non-secret configuration:** giá trị được quản lý theo service/environment, có version, validation và quyền thay đổi.
- **Secrets và workload identity:** được cấp qua hệ thống có thẩm quyền, không nhúng vào image hoặc repository.

### Ví dụ cấu hình theo môi trường

~~~yaml
# Ví dụ cấu hình minh họa, không chứa secrets.
serviceId: orders-api
configProfiles:
  testing:
    logLevel: debug
    upstreamMode: stub
    replicas: 1
    maxCheckoutAmountForTest: 1000
  preproduction:
    logLevel: info
    upstreamMode: sandbox-external
    replicas: 2
  production:
    logLevel: info
    upstreamMode: live
    replicas: 6
    featureFlags:
      newCheckoutFlow: false
~~~

Các giá trị như maxCheckoutAmountForTest là **tham số của ứng dụng**, không phải policy nền tảng. Platform cung cấp cơ chế phân phối, kiểm tra schema, audit và rollback cấu hình; application owner quyết định ngữ nghĩa nghiệp vụ của từng trường.

### Nguyên tắc thiết kế

1. **Không rebuild cùng mã chỉ để đổi endpoint** nếu có thể cung cấp config theo môi trường. Cùng artifact giúp hạn chế drift do biên dịch/build khác nhau.
2. **Không nhúng mật khẩu, token hoặc private key vào image, Git hay response API.** Dùng secret references và hệ thống bảo vệ phù hợp.
3. **Không sao chép identity production sang staging.** Mỗi môi trường cần phạm vi quyền riêng và nguyên tắc ít quyền nhất.
4. **Có version và audit cho config.** Mọi thay đổi quan trọng phải truy được actor, giá trị thay đổi và thời điểm.
5. **Xác định cách áp dụng thay đổi:** hot reload hay restart/rollout; cách xử lý khi config mới không tương thích.
6. **Chặn thay đổi ngoài policy** tại backend/IAM/CI/CD; ẩn tùy chọn trong portal chưa đủ.

**Cần thận trọng:** các environment có thể khác nhau có chủ đích; “parity” không có nghĩa dùng cùng secrets, traffic, data hoặc quyền.

## 9. Quản lý dữ liệu test và preprod an toàn

Phát triển và kiểm thử cần dữ liệu có ý nghĩa để phát hiện lỗi, nhưng **lấy bản sao nguyên vẹn dữ liệu production** là lựa chọn nguy hiểm về bảo mật, quyền riêng tư và tuân thủ.

### Các chiến lược dữ liệu

| Chiến lược | Giá trị | Rủi ro / điều kiện |
| --- | --- | --- |
| **Synthetic fixtures** | Dữ liệu giả có thể tái tạo; phù hợp unit/integration/e2e. | Có thể bỏ sót phân bố và trường hợp hiếm. |
| **Deterministic seeded data** | Lặp lại kết quả test, dễ debug và reset. | Phải version bộ dữ liệu với test/spec. |
| **Generated representative datasets** | Mô phỏng volume, edge cases, kích thước và quan hệ dữ liệu. | Cần thiết kế để đủ đại diện, tránh sinh dữ liệu vô nghĩa. |
| **De-identified/masked production-derived data** | Có thể giữ đặc tính phân bố cần kiểm chứng. | Masking đơn thuần có thể vẫn cho phép tái nhận dạng; cần đánh giá bảo mật và pháp lý. |
| **Isolated external sandbox** | Thử tích hợp với payment/email/partner APIs. | Phải ngăn side effects, chi phí và gửi dữ liệu khách hàng thật. |
| **Read-only hoặc replay có kiểm soát** | Giúp tái hiện lỗi khó trong phạm vi được duyệt. | Quyền, lưu giữ, rò rỉ dữ liệu và side effects phải được kiểm soát chặt. |

### Những ranh giới dữ liệu phải hỏi

- Đâu là **nguồn dữ liệu** và ai có quyền sao chép/xử lý?
- Dữ liệu có chứa thông tin nhận dạng, tài chính, bí mật kinh doanh hay thông tin nhạy cảm khác?
- Mục tiêu kiểm thử có cần độ chính xác như production không, hay synthetic data đã đủ?
- Cơ chế masking/anonymization có **kiểm chứng rủi ro tái nhận dạng** không?
- Có cơ chế reset, retention, xóa, TTL và audit khi môi trường hết hạn không?
- Có nguy cơ gửi email/SMS, tính tiền hoặc cập nhật hệ thống bên ngoài thật từ test không?

Golden path nên mặc định **synthetic data** và tích hợp sandbox; mọi ngoại lệ dùng dữ liệu nguồn production phải đi qua phê duyệt và kiểm soát thực tế thích hợp.

## 10. Preprod parity: giống production ở điều gì?

Tiền sản xuất thường được kỳ vọng “giống production”, nhưng sao chép mọi thứ 1:1 có thể rất đắt, khó khả thi và không an toàn. Câu hỏi tốt hơn: **những khác biệt nào có thể làm bài kiểm tra phát hành mất hiệu lực?**

| Khía cạnh | Nên tương đồng ở preprod | Có thể khác khi đã hiểu rủi ro |
| --- | --- | --- |
| **Build artifact** | Cùng digest với candidate sẽ promote. | Không nên rebuild chỉ để đổi môi trường. |
| **Runtime và phiên bản** | Runtime family, cấu hình networking và cơ chế rollout quan trọng. | Số replicas, cấu hình capacity có thể nhỏ hơn. |
| **Schema và migration** | Phiên bản schema và đường migration có thể kiểm thử. | Kích thước dữ liệu có thể nhỏ hơn; cần test riêng cho hiệu năng ở scale. |
| **Auth/IAM model** | Cùng nguyên tắc identity, role, least privilege và enforcement. | Tài khoản/quyền cụ thể phải tách khỏi production. |
| **External integrations** | Cùng contract/API version và quy trình lỗi quan trọng. | Sandbox endpoints, test accounts, mô phỏng side effects. |
| **Telemetry** | Logging, tracing, health, alerts cần để kiểm chứng release. | Retention, sampling, alert routing có thể khác có chủ đích. |
| **Data behavior** | Các edge cases, quan hệ và kích thước quan trọng cho test. | Dữ liệu khách hàng thật, bí mật và retention không nên sao chép bừa bãi. |
| **Security controls** | Các kiểm tra production liên quan release và IAM. | Mức độ truy cập người dùng có thể khác để cho phép kiểm thử. |

Preprod có thể **phát hiện nhiều lỗi trước production**, nhưng không thay thế kiểm chứng ở production: traffic, dữ liệu, quota, dependency, network và hành vi người dùng có thể khác. Vì vậy deployment production nên có telemetry và rollout có kiểm soát.

### Tránh “staging được dùng như production bí mật”

Nếu staging phục vụ người dùng thật, lưu dữ liệu nhạy cảm hoặc trở thành dependency bắt buộc của production, nó cần được **phân loại và bảo vệ theo rủi ro thực**. Tên staging không làm giảm trách nhiệm bảo mật hoặc độ tin cậy.

## 11. Dòng phát hành: build một lần, promote có kiểm soát

Một nguyên tắc có ích là **build một artifact bất biến**, kiểm tra nó ở các bước phù hợp, rồi promote **cùng artifact digest** qua môi trường trong khi cấu hình được quản lý riêng.

~~~mermaid
flowchart LR
    COMMIT["Commit / Pull request"]
    BUILD["Build + tests + scan"]
    ART["Immutable artifact + digest"]
    TEST["Testing environment"]
    PRE["Pre-production"]
    GATE{"Production policy gates"}
    PROD["Production rollout"]
    OBS["SLI / health / alerts"]
    COMMIT --> BUILD --> ART
    ART --> TEST
    TEST -->|"đạt test / contract"| PRE
    PRE -->|"smoke / readiness / migration checks"| GATE
    GATE -->|"đạt quyền, policy, risk"| PROD
    PROD --> OBS
    GATE -->|"không đạt"| HOLD["Giữ release, khắc phục"]
    OBS -->|"degraded"| MIT["Stop rollout / mitigate / rollback"]
~~~

Đây là **một lộ trình tham khảo**, không phải chuỗi bắt buộc cho mọi ứng dụng. Ví dụ môi trường preview có thể build artifact riêng cho nhánh, còn production candidate phải được xác định và kiểm thử. Cổng phê duyệt theo rủi ro có thể khác nhau, và bản vá khẩn cấp có thể có lộ trình được kiểm soát riêng.

### Điều phải giữ xuyên suốt

1. **Artifact identity:** digest/version được truy vết từ build tới từng deployment.
2. **Provenance:** commit, pipeline run, kết quả kiểm thử và scan đi kèm release.
3. **Configuration profile:** mỗi môi trường có config và secrets khác nhau đúng chính sách.
4. **Authorization:** ai được promote, approve, đổi config hoặc rollback?
5. **Evidence:** policy version, test reports, change record và đánh giá rủi ro khi cần.
6. **Observed rollout state:** backend xác nhận deployment thực sự sẵn sàng, không chỉ accepted.

### Tại sao không build lại tại mỗi môi trường?

Nếu cùng commit được build nhiều lần với dependency hay cấu hình khác, artifact đem lên production có thể không còn là artifact đã kiểm thử ở preprod. **Promote digest** hạn chế lớp rủi ro này, dù vẫn phải kiểm chứng khác biệt config, dữ liệu và hạ tầng.

## 12. Cổng bảo vệ và quyền theo môi trường

Một môi trường cần **policy profile** để developer biết điều gì được tự phục vụ và điều gì yêu cầu kiểm tra/ủy quyền bổ sung.

| Hành động | Development | Testing | Pre-production | Production |
| --- | --- | --- | --- | --- |
| **Tạo environment** | Thường self-service trong quota. | CI/team tự tạo theo profile đã được duyệt. | Quyền nhóm phù hợp, có kiểm soát. | Quyền hạn hẹp, yêu cầu về risk và ownership. |
| **Deploy** | Linh hoạt, tối ưu vòng phản hồi. | CI theo test contracts. | Release candidate đã kiểm tra. | Artifact được xác minh, policy và approval theo rủi ro. |
| **Đọc secrets** | Secrets riêng, quyền tối thiểu. | Workload/test identity được giới hạn. | Tách secrets khỏi prod, audit. | Workload identity/secret access được kiểm soát chặt. |
| **Xem dữ liệu** | Synthetic hoặc dữ liệu cho phép. | Test fixtures theo phân quyền. | Dữ liệu đại diện đã được phê duyệt/xử lý. | Theo quyền nghiệp vụ và chính sách dữ liệu. |
| **Thay đổi mạng** | Theo sandbox policy. | Theo test isolation policy. | Review khi tác động lớn. | Chính sách nghiêm ngặt hơn, audit. |
| **Xóa môi trường** | Có thể tự động sau TTL. | Dọn dẹp theo run/PR. | Theo quy trình và owner. | Kiểm tra dependency, dữ liệu, backup, approval. |

**Bảng không phải chính sách IAM sẵn dùng.** Người có quyền production và phạm vi cụ thể phải được tổ chức quyết định.

### Mô hình authorization

Một quyết định có thể xét:

> **actor × action × environment class/instance × resource × context**

Ví dụ “developer thuộc team-checkout được deploy orders-api lên checkout-dev-shared, nhưng không được trực tiếp xóa database production đang được nhiều service dùng”.

**Quyền phải được thực thi tại API, CI/CD, IAM và runtime** tùy thao tác. Portal có thể ẩn nút không hợp lệ để cải thiện trải nghiệm, nhưng chỉ ẩn nút không tạo ra ranh giới bảo mật.

### Ngoại lệ

Ngoại lệ phải có lý do, owner, phạm vi, thời gian hiệu lực và audit. Không nên dùng một role admin vĩnh viễn để giải quyết mọi yêu cầu lạ; thay vào đó, cấp quyền có giới hạn hoặc một golden path đặc thù được đánh giá.

## 13. Environment lifecycle: tạo, sẵn sàng, sử dụng, thu hồi

Môi trường là một **đối tượng có vòng đời**, không chỉ một bộ tài nguyên được tạo một lần.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: policy / input invalid
    Validating --> Provisioning: authorized
    Provisioning --> Ready: contracts verified
    Provisioning --> Failed: execution error
    Failed --> Provisioning: safe retry
    Ready --> Degraded: health / dependency issue
    Degraded --> Ready: recovered
    Ready --> Updating: config / resource change
    Updating --> Ready: verified
    Updating --> Failed: error
    Ready --> Deleting: expiration / approved cleanup
    Degraded --> Deleting: approved cleanup
    Deleting --> Deleted: resources reconciled
    Deleted --> [*]
    Rejected --> [*]
~~~

Sơ đồ chỉ là ví dụ. Hệ thống thật cần phân biệt **environment status** với **deployment status**: environment có thể Ready nhưng bản rollout của một service Failed; ngược lại một service healthy không chứng minh mọi resource của environment đều đã được provision đúng.

### Hợp đồng tạo

- Validate actor, owner, class, TTL/quota, target, IAM, data profile trước khi cấp quyền.
- Có **request ID** và idempotency key để retry không tạo trùng.
- Theo dõi từng resource đã tạo và lỗi từng bước; hỗ trợ reconcile khi API cloud timeout.
- Chỉ báo Ready sau khi đạt các tiêu chí kỹ thuật đã công bố.

### Hợp đồng cập nhật

- Quản lý thay đổi config, size, network, policy version, secret reference và target.
- Cho phép drift detection và biết thay đổi nào cần downtime/restart.
- Nếu update thất bại một phần, cung cấp trạng thái và đường sửa hoặc rollback phù hợp.

### Hợp đồng thu hồi

- Kiểm tra owner, dependency, dữ liệu/backup và chính sách lưu giữ.
- Phân biệt xóa **deployment**, **environment** và **resource dùng chung**.
- Với preview environments, TTL và cleanup tự động có thể là mặc định.
- Với production, xóa phải có kiểm soát, xác nhận consumer, data retention và audit.
- Không mặc định việc xóa một namespace sẽ xóa an toàn toàn bộ resource bên ngoài hoặc secrets.

## 14. Preview và ephemeral environments

Môi trường tạm theo branch/pull request có thể rút ngắn thời gian tích hợp và kiểm thử, nhưng dễ tạo tài nguyên mồ côi nếu thiếu vòng đời.

### Ví dụ hành trình một pull request

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Git as Git / CI
    participant API as IDP Environment API
    participant Pol as IAM / Policy / Quota
    participant WF as Provisioning workflow
    participant Run as Runtime / Data fixtures

    Dev->>Git: Mở PR #217
    Git->>API: Request testing environment cho PR
    API->>Pol: Kiểm tra owner, quota, TTL, data policy
    alt Từ chối
      Pol-->>API: Nguyên nhân
      API-->>Git: Rejected + cách khắc phục
    else Hợp lệ
      Pol-->>API: Authorized
      API->>WF: Create run với idempotency key
      API-->>Git: Accepted + request ID
      WF->>Run: Tạo isolation, database, seed synthetic data
      Run-->>WF: Ready
      WF-->>Git: Preview URL + test links
      Git->>Run: Integration / E2E tests
      Run-->>Git: Kết quả test
      Dev->>Git: Merge hoặc close PR
      Git->>API: Cleanup environment
      API->>WF: Reconcile & delete theo TTL/policy
      WF-->>API: Deleted hoặc lỗi cần xử lý
    end
~~~

### Cách tránh “rác hạ tầng”

| Cơ chế | Điều cần có |
| --- | --- |
| **Stable request identity** | Cùng PR/revision/request không tạo môi trường vô hạn khi CI retry. |
| **TTL / expiration** | Hạn tồn tại được định nghĩa, có gia hạn hợp lệ khi cần. |
| **Owner và cost attribution** | Team, project, branch/PR, môi trường và chi phí có thể truy được. |
| **Quota** | Giới hạn tổng môi trường và tài nguyên đồng thời theo team. |
| **Cleanup on events** | Merge/close PR kích hoạt cleanup, nhưng có xử lý event bị mất. |
| **Periodic reconciliation** | Tìm môi trường hết hạn, mồ côi, resource ngoài hạ tầng IDP. |
| **Data safety** | Synthetic fixtures, sandbox credentials, ngăn gọi payment/email production. |
| **Observability** | Logs/test results tồn tại đủ lâu cho điều tra nhưng không kéo dài vô hạn. |

Ephemeral environments **không phải lúc nào cần**. Nếu một ứng dụng có chi phí rất cao hoặc nhiều tài nguyên dùng chung khó cô lập, có thể chọn integration test environments chia sẻ với cơ chế reset và phân quyền phù hợp.

## 15. Mapping topology: logic khác vật lý và khác tenant

Mối quan hệ giữa môi trường logic và hạ tầng thực thi thường thay đổi theo thời gian.

~~~mermaid
flowchart TB
    subgraph LOGIC["Logical environments"]
      D["checkout-dev"]
      T1["orders-test-pr-217"]
      T2["orders-test-pr-218"]
      P["orders-preprod"]
      PROD["orders-production"]
    end
    subgraph TARGETS["Execution targets"]
      SAND["Sandbox cluster / account"]
      STAGE["Preprod account / cluster"]
      RA["Production region A"]
      RB["Production region B"]
    end
    D --> SAND
    T1 --> SAND
    T2 --> SAND
    P --> STAGE
    PROD --> RA
    PROD --> RB
~~~

Đây chỉ là **một lựa chọn**. Đối với production multi-region, entity deployment có thể được mô hình hóa theo service + environment + region/target, trong khi environmentId vẫn mô tả mục tiêu production chung. Nếu có nhiều tenant yêu cầu cách ly, cần thêm tenant/scope vào khóa quan hệ và chính sách.

### Anti-pattern: env = cluster name

Giả sử đội vận hành chuyển staging từ cluster-old sang cluster-new. Nếu environment ID đồng thời là cluster name, catalog, IAM, deployment records và dashboards có thể phải đổi đồng loạt. Tách **environment identity** khỏi **execution target mapping** cho phép migration hạ tầng mà không làm thay đổi ý nghĩa của môi trường đối với developer.

### Anti-pattern: environment = branch name

Tên branch có thể đổi, chứa ký tự không hợp lệ hoặc tồn tại lâu ngoài dự kiến. Hệ thống nên có stable instance ID, nhãn nguồn branch/PR và TTL; không dùng branch string làm quyền kiểm soát hoặc resource owner duy nhất.

## 16. Service catalog và quan sát trạng thái theo môi trường

Service catalog giúp developer khám phá service, owner, môi trường nào tồn tại, bản nào đang chạy, logs, dashboards và các tài nguyên liên quan.

Một service entry có thể trả lời:

| Thuộc tính | Ví dụ | Nguồn nên có thẩm quyền |
| --- | --- | --- |
| Service identity/owner | orders-api / team-checkout | Team registry và metadata có governance. |
| Environment class/instance | preproduction / orders-preprod | Environment registry/IDP control plane. |
| Desired release | Artifact digest được yêu cầu deploy | GitOps desired state hoặc release controller. |
| Observed release | Artifact digest runtime đang chạy | Runtime/deployment provider. |
| Resource bindings | Database, queue, secret references | IaC/resource inventory/cloud APIs. |
| Health/readiness | Deployment ready/degraded | Runtime và monitoring. |
| SLI/SLO | Latency, availability, error budget | Monitoring/SLI provider. |
| Policy/assessment | Quota/IAM/backup đạt chuẩn? | Policy evaluator và bằng chứng. |
| Lifecycle/expiration | Preview hết hạn lúc nào | Environment controller. |

**Không biến catalog thành nguồn sự thật cạnh tranh**: catalog có thể tổng hợp snapshot và deep link, nhưng phải nêu rõ source, observedAt, freshness và scope. Desired release khác observed release; test healthy không chứng minh production healthy.

### Ví dụ trạng thái hai môi trường

~~~json
{
  "serviceId": "orders-api",
  "deployments": [
    {
      "environmentId": "orders-preprod",
      "environmentClass": "preproduction",
      "desiredArtifact": "sha256:releasecandidate01",
      "observedArtifact": "sha256:releasecandidate01",
      "status": "healthy",
      "source": "runtime-controller",
      "observedAt": "2026-11-20T09:30:00Z"
    },
    {
      "environmentId": "orders-production",
      "environmentClass": "production",
      "desiredArtifact": "sha256:stablebuild02",
      "observedArtifact": "sha256:stablebuild02",
      "status": "healthy",
      "source": "runtime-controller",
      "observedAt": "2026-11-20T09:29:00Z"
    }
  ]
}
~~~

Artifact digests và thời điểm ở đây chỉ để minh họa. Hợp đồng thực tế cần định dạng digest hợp lệ cho công cụ mà tổ chức sử dụng. Một service production có nhiều region cũng nên thể hiện trạng thái theo region/target nếu chúng khác nhau.

## 17. Desired state, observed state và configuration drift

Mô hình môi trường phải phân biệt ba thứ:

1. **Desired state:** cấu hình và release mà hệ thống điều khiển muốn có.
2. **Observed state:** tài nguyên, deployment và hành vi thực tế được các nguồn quan sát.
3. **Policy state:** điều kiện bắt buộc hoặc đánh giá tuân thủ đối với trạng thái tương ứng.

Ví dụ: GitOps khai báo orders-api production dùng image digest A với 4 replicas. Runtime báo 3 replicas sẵn sàng và một pod liên tục restart. Đây là **drift hoặc trạng thái chưa hội tụ**, không phải chỉ “deploy thành công” hoặc “Git đang đúng”.

### Cần đo và xử lý drift

| Loại drift | Ví dụ | Phản ứng phù hợp |
| --- | --- | --- |
| **Release drift** | Desired artifact khác observed artifact. | Truy vết rollout, reconcile và chặn kết luận completed sai. |
| **Infrastructure drift** | Cloud resource thay đổi ngoài IaC. | Phát hiện, so sánh và review trước khi sửa/xóa. |
| **Config drift** | Production config đổi trực tiếp nhưng chưa ghi vào nguồn quản lý. | Xác định actor, risk, restore desired hoặc cập nhật có review. |
| **Policy drift** | Network/IAM/backup không còn đạt kiểm soát. | Phân loại severity, sửa hoặc xin ngoại lệ có audit. |
| **Metadata drift** | Catalog owner, env target, resource binding cũ. | Đồng bộ từ nguồn có thẩm quyền và báo bản ghi không khớp. |

**Không tự reconcile mù quáng** các thay đổi production có dữ liệu hoặc tác động lớn. Controller nên có policy kiểm soát, cơ chế phát hiện xung đột, audit và đường can thiệp khi cần.

### Không dùng môi trường để “chứa” trạng thái release

Môi trường production tồn tại trước/sau nhiều deployment. Khi rollback từ release B về A, **environment ID không đổi**; deployment/release history thay đổi. Mô hình gộp environment và release thành một đối tượng sẽ gây khó khăn khi truy vết hoặc khôi phục.

## 18. Reliability và vận hành khác nhau theo môi trường

SRE và các nhóm vận hành cần giúp Platform Engineering xác định **thứ gì phải quan sát và mức độ hỗ trợ ra sao** ở từng loại môi trường.

| Chủ đề | Dev/test | Preprod | Prod |
| --- | --- | --- | --- |
| **SLO** | Có thể dùng mục tiêu nền tảng/test cụ thể; không mặc định SLO phục vụ khách hàng. | Có mục tiêu cho khả năng kiểm chứng phát hành. | SLI/SLO theo nhu cầu người dùng và mức quan trọng. |
| **Alerting** | Tập trung lỗi workflow, quota, tài nguyên bị kẹt, test failure. | Tín hiệu lỗi release candidate, readiness và dependency. | Incident/customer impact, SLI burn, saturation và recovery. |
| **Support** | Có thể theo giờ làm việc, SLA nội bộ tùy thỏa thuận. | Hỗ trợ theo lịch phát hành và mức rủi ro. | On-call và phản ứng theo criticality của service. |
| **Backup** | Có thể reset dữ liệu giả hoặc lưu trong thời gian ngắn. | Phù hợp kiểm thử restore/migration. | Theo RPO/RTO, retention và chính sách dữ liệu. |
| **Capacity** | Quota/TTL để bảo vệ tài nguyên dùng chung. | Phù hợp các kiểm tra cần thiết. | Theo tải thật, dự phòng, resilience và kế hoạch mở rộng. |
| **Audit** | Có log yêu cầu và quyền khi cấp tài nguyên. | Truy vết thử nghiệm release/policy. | Truy vết thay đổi, phân quyền và xử lý sự cố theo chính sách. |

### Hai lớp reliability khác nhau

**SLO của IDP environment capability** có thể đo tỷ lệ yêu cầu tạo môi trường testing hoàn tất đúng contract. **SLO của orders-api production** có thể đo tỷ lệ đặt hàng thành công trong một cửa sổ 30 ngày. Môi trường preprod healthy không thay thế SLO production; workflow platform khỏe không chứng minh ứng dụng không có lỗi nghiệp vụ.

### Tiêu chí “ready” nên rõ

Đối với environment instance: network, identity, resources, config và quyền đã sẵn sàng cho deployment. Đối với deployment: workload đạt health/readiness theo định nghĩa. Đối với end-to-end business flow: test hoặc SLI xác nhận hành vi người dùng. Ba kết luận có liên quan nhưng không đồng nhất.

## 19. Khi có sự cố: tìm đúng environment, artifact và owner

Giả sử orders-api production lỗi 5xx sau một lần rollout. Một mô hình môi trường tốt giúp câu hỏi được trả lời nhanh:

- Sự cố xảy ra ở **environmentId và region nào**, staging có bị ảnh hưởng không?
- **Desired artifact** và **observed artifact** là gì? Bản trước là gì?
- Có **config hoặc secret version** nào thay đổi cùng release?
- Database/queue/network resource nào được gắn với deployment đó?
- SLI, alerts, incident và log nguồn nào phản ánh tác động?
- Application team, platform capability owner và on-call có trách nhiệm gì?

### Hợp tác theo nguyên nhân

| Triệu chứng | Chủ thể thường dẫn dắt | Dữ liệu cần truy |
| --- | --- | --- |
| Code mới gây lỗi nghiệp vụ | Application owner | Commit/artifact, traces, business metrics và rollback strategy. |
| Runtime dùng chung không lập lịch được workload | Platform/infra owner | Target, quota, node capacity, controller status. |
| Quyền production không đủ | Platform/IAM cùng security, application cung cấp nhu cầu | Policy decision, actor, workload identity, denied action. |
| Database migration phá vỡ tương thích | Application/database owners phối hợp | Schema version, migration history, dữ liệu và recovery constraints. |
| Monitoring adapter của catalog bị lỗi | Platform/catalog owner | Source, freshness, error logs, mapping và deep link. |

**Không nên mặc định rollback image sẽ rollback cả dữ liệu.** Một database migration không tương thích có thể không đảo ngược an toàn. Golden path nên khuyến khích expand-and-contract, backward-compatible schema changes, backup/recovery phù hợp và kế hoạch giảm tác động.

## 20. Những lựa chọn kiến trúc và đánh đổi thường gặp

### Một cluster chung hay cluster riêng?

Nếu cùng một cluster phục vụ dev/test, lợi ích là chi phí và tốc độ cấp môi trường. Rủi ro là cạnh tranh tài nguyên và chia sẻ failure domain. Tách cluster hoặc account giúp phân quyền và cô lập mạnh hơn nhưng tăng chi phí, vận hành và cập nhật.

**Không chọn topology chỉ theo chữ dev/test/prod.** Hãy căn cứ risk, tenancy, SLO, data classification và capacity.

### Môi trường test dài hạn hay ephemeral?

Một test shared environment có thể phù hợp khi hệ thống phụ thuộc phức tạp và chi phí cao. Ephemeral environments tăng khả năng cô lập kiểm thử theo PR, nhưng cần quản lý quota, dữ liệu và cleanup mạnh. Có thể kết hợp: unit/contract test trong CI, preview cho thay đổi UI, integration shared cho hệ thống đắt đỏ.

### Staging giống production bao nhiêu?

Ưu tiên **tương đồng có mục tiêu kiểm chứng**; không ép copy dữ liệu hoặc scale. Nếu muốn đánh giá hiệu năng và khả năng chịu tải production, cần kế hoạch test phù hợp hơn một staging rất nhỏ.

### Có bắt buộc promote qua từng môi trường?

Một lộ trình test → preprod → prod phù hợp nhiều tổ chức, nhưng không phải pháp luật kỹ thuật. Một số ứng dụng có thể không cần preprod dài hạn, thay vào đó dùng test tự động + canary production có guardrails. Điều quan trọng là **bằng chứng chất lượng, quyền và khả năng khôi phục** đáp ứng rủi ro đã xác định.

## 21. Đo trải nghiệm phát triển và chất lượng environment capability

IDP là sản phẩm nội bộ; điều kiện thành công không phải “đã tạo bốn môi trường có tên đẹp”, mà là developer có thể **tạo, dùng, triển khai và thu hồi** đúng mục tiêu một cách an toàn và đáng tin cậy.

| Chỉ số | Định nghĩa gợi ý | Lưu ý |
| --- | --- | --- |
| **Environment provisioning lead time** | Từ request hợp lệ tới khi environment Ready. | Tách queue, approval, provisioning, verification. |
| **Self-service completion rate** | Tỷ lệ yêu cầu môi trường hợp lệ hoàn tất qua đường tự phục vụ. | Không bỏ qua failed/canceled/abandoned khi thiết kế mẫu số. |
| **Time to first test/deploy** | Từ tạo môi trường tới lần chạy test hoặc deploy đầu tiên thành công. | Đo theo class/workload để so sánh đúng. |
| **Provisioning error/stuck rate** | Tỷ lệ lỗi hoặc workflow mắc kẹt theo bước. | Phân biệt policy rejection hợp lệ và lỗi backend. |
| **Environment drift rate** | Số môi trường có sai lệch cần xử lý trên tổng đối tượng được theo dõi. | Định nghĩa “cần xử lý”, scope và cửa sổ quan sát. |
| **Isolation violations** | Sự kiện vượt ranh giới IAM/network/data hoặc quota. | Bảo mật quan trọng hơn tăng tốc. |
| **Ephemeral cleanup effectiveness** | Tỷ lệ môi trường hết hạn được thu hồi đúng hạn và không còn resource rò rỉ. | Tính theo resource/billing, không chỉ namespace đã xóa. |
| **Metadata/owner coverage** | Tỷ lệ env/deployment/resource có owner và mapping đúng. | Owner có thể thay đổi, cần đối soát định kỳ. |
| **Promotion fidelity** | Tỷ lệ deployment dùng đúng artifact digest đã được kiểm chứng. | Có ngoại lệ hotfix được định nghĩa rõ. |
| **Recovery readiness** | Restore/rollback/test drills thành công theo policy. | Với dữ liệu, không đánh đồng rollback image với khôi phục database. |
| **Developer satisfaction** | Mức dễ sử dụng, tự chủ, rõ quyền và trạng thái, hiệu quả hỗ trợ. | Kết hợp telemetry với phỏng vấn người dùng. |

### Thiết kế baseline và phân nhóm

Nên phân nhóm **development/testing/preproduction/production**, **ephemeral/shared**, **workload type**, **resource plan**, **team** và **mức rủi ro** trước khi so sánh. Không hợp lý khi so thời gian tạo preview namespace với thời gian tạo production isolated account mà không ghi nhận khác biệt policy và nguồn lực.

### Ví dụ đo bằng số liệu giả định

Một pilot tạo preview environment qua ticket mất **5 giờ chờ** và **25 phút thao tác**; sau khi tự phục vụ mất **8 phút chờ backend** và **7 phút khai báo**. Nếu giả định các bước tuần tự, lead time từ **325 phút** xuống **15 phút**. Các con số chỉ để minh họa phương pháp; không phải bằng chứng từ hệ thống thật.

Thời gian chờ không tương đương toàn bộ giờ công tiết kiệm. Để tính tác động kinh tế, cần tách chi phí hỗ trợ thủ công, số lần ngắt quãng và thời gian đưa tính năng vào kiểm thử.

## 22. Lộ trình triển khai mô hình môi trường trong IDP

**Bước 1 — Quan sát hiện trạng.** Chọn một service thật và lập sơ đồ các nơi hiện dùng để phát triển, test, staging, production. Ghi rõ cloud accounts, clusters, namespace, dữ liệu, quyền, owners và thời gian tạo.

**Bước 2 — Định nghĩa taxonomy.** Thống nhất tên và mục đích các class, phân biệt class với instance và execution target. Bắt đầu bằng số class thực sự cần cho workload phổ biến, không ép mọi nhóm đổi tên ngay.

**Bước 3 — Thiết kế contract.** Định nghĩa ID, owner, purpose, policy, quota, region, data, resource, config, release gates, status, lifecycle và support. Chỉ lựa chọn mà developer cần quyết định mới nên lộ ra trong UI/API.

**Bước 4 — Chọn điểm tự phục vụ đầu tiên.** Ví dụ tạo testing preview environment hoặc triển khai service staging. Dùng golden path, template và API/workflow có trạng thái, trước khi mở rộng sang production.

**Bước 5 — Guardrails trước quyền rộng.** Xác thực actor, IAM scopes, quotas, network/data isolation, secret references, audit, TTL, approval exception và quyền xóa. Không sử dụng một credential admin chung cho mọi môi trường.

**Bước 6 — Tích hợp CI/CD và quan sát.** Gắn artifact digest, config version, deployment status, logs, SLI/alerts, resource bindings và owner vào catalog; giữ nguồn có thẩm quyền rõ cho từng thuộc tính.

**Bước 7 — Kiểm thử tình huống lỗi.** Cloud API timeout, resource tạo một phần, request retry, quota exhausted, secret missing, policy reject, PR close event bị mất, production rollback và dữ liệu không thể phục hồi trực tiếp.

**Bước 8 — Đo và mở rộng.** Thu baseline, dẫn một nhóm dùng thử qua hành trình thật, đo lead time, lỗi, độ tin cậy, compliance và DX; cải tiến trước khi nhân rộng nhiều workload/regions.

### Tiêu chí nghiệm thu một golden path môi trường

- Developer được ủy quyền **tạo hoặc sử dụng environment** theo hợp đồng đã tài liệu hóa.
- Hệ thống trả request ID, trạng thái thật, lỗi dễ hiểu và đường hỗ trợ.
- Resource có owner, quota, data classification và secret handling đúng policy.
- Deployment dùng artifact được truy vết; config theo environment, không lộ bí mật.
- Catalog dẫn đến đúng deployment, resource, runtime health và owner.
- Có cách cập nhật, rollback phù hợp, dọn resource và quản lý vòng đời.
- Những giới hạn (ví dụ chỉ hỗ trợ staging, chỉ một region) được công bố minh bạch.

## 23. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| **Environment = cluster** | Khó đổi topology, không hỗ trợ nhiều instance/region. | Dùng environmentId logic, target mapping riêng. |
| **Bốn tên dev/test/stage/prod là đủ** | Không biết quyền, dữ liệu, owner hay điều kiện sẵn sàng. | Environment contract và policy profiles. |
| **Cùng một secret cho tất cả môi trường** | Một lỗ hổng dev có thể ảnh hưởng production. | Identity và secrets tách scope theo môi trường. |
| **Copy nguyên dữ liệu production vào test** | Rủi ro quyền riêng tư và truy cập trái phép. | Synthetic hoặc xử lý dữ liệu với đánh giá/phê duyệt phù hợp. |
| **Rebuild image ở mỗi giai đoạn** | Artifact production không còn là bản đã được kiểm thử. | Promote artifact digest và tách config. |
| **Gọi deployment accepted là healthy** | Trạng thái giả, developer khó debug. | Phân biệt accepted/provisioning/ready và observed readiness. |
| **Staging nhỏ nhưng tuyên bố production parity hoàn toàn** | Không phát hiện lỗi capacity/performance. | Xác định khía cạnh parity và test bổ sung. |
| **Tự xóa namespace là cleanup hoàn chỉnh** | Database/cloud resources bên ngoài còn tồn tại. | Resource inventory và reconcile theo lifecycle. |
| **Preview không có TTL/owner/quota** | Resource mồ côi và vượt ngân sách. | Expiration, governance, cleanup events + reconcile. |
| **Một tài khoản CI có quyền prod và test vô hạn** | Rủi ro vượt ranh giới, khó audit. | Scoped identities, policy gates và separation phù hợp. |
| **Mọi production change đều phải ticket dù đã đạt policy** | Tăng hàng đợi, giảm tự phục vụ. | Phân tầng theo rủi ro; phê duyệt ngoại lệ minh bạch. |
| **Catalog lưu health thủ công** | Nguồn sự thật cạnh tranh, trạng thái lỗi thời. | Dùng runtime/monitoring có provenance và freshness. |
| **Xem rollback image là rollback dữ liệu** | Migration có thể làm mất hoặc sai dữ liệu. | Schema tương thích, restore/recovery plan, test migration. |
| **Cấu hình business rule trong core platform** | Platform team trở thành nút thắt domain. | Platform phân phối config; application sở hữu semantics. |
| **Không có support contract cho environment API** | Khi provisioning lỗi, developer quay lại hỏi nhiều người. | Owner, runbook, status theo bước, retry an toàn. |

## 24. Bài tập tình huống: thiết kế mô hình môi trường cho orders-api

Một công ty có **sáu nhóm backend**. Mỗi nhóm đang dùng namespace dev riêng trong một cluster dùng chung. Test tích hợp chạy thủ công trong cùng cluster; staging có database dùng chung; production chạy ở hai vùng. Khi có pull request, developer thường chờ đội hạ tầng cấp namespace. Một số pipeline test dùng secrets production để kết nối dịch vụ bên ngoài. Có lúc staging báo “healthy” dù một migration chưa hoàn tất.

Ban lãnh đạo muốn xây IDP để người dùng **tự tạo môi trường test và triển khai** mà không làm tăng rủi ro dữ liệu.

### Yêu cầu

1. **Taxonomy:** phân biệt environment classes, instances và execution targets. Hãy đề xuất stable IDs cho dev, PR-217 test, preprod và production đa vùng.
2. **Mô hình dữ liệu:** liệt kê serviceId, environmentId, deploymentId, artifactDigest, ownerTeam, resource bindings và policy profile, giải thích quan hệ giữa chúng.
3. **Isolation:** quyết định test dùng chung cluster có đáp ứng policy không; cần bổ sung IAM, network, quota và cô lập dữ liệu như thế nào?
4. **Data/secrets:** thay kết nối production bằng sandbox và dữ liệu phù hợp; mô tả quy trình nếu cần dữ liệu đại diện cho các trường hợp khó.
5. **Golden path:** phác thảo workflow tạo preview environment từ PR, chạy test, trả status, tạo dashboard link và cleanup sau khi PR đóng.
6. **Promotion:** giải thích vì sao nên promote cùng artifact digest và config theo environment, nhưng vẫn cần kiểm chứng ở production.
7. **Preprod parity:** chỉ ra những yếu tố phải gần production để test migration và rollout; những yếu tố có thể nhỏ hơn hoặc khác có chủ đích.
8. **Failure handling:** nếu namespace tạo xong nhưng database provisioning lỗi, lần retry phải làm gì để không tạo trùng? Nếu PR close webhook bị mất, cleanup ra sao?
9. **Responsibility:** ai xử lý lỗi business code, lỗi runtime chia sẻ, policy từ chối và trạng thái catalog sai?
10. **KPI:** chọn chỉ số lead time, self-service completion, cleanup, policy compliance và mức hài lòng; định nghĩa mẫu số và mốc “Ready”.

### Phác thảo lời giải

Một phương án là dùng **testing class** với các preview instances có stable ID, owner và TTL; các instances ánh xạ tới namespace có network/IAM/quota tách biệt trong sandbox runtime. IDP nhận yêu cầu theo PR, kiểm quyền, cấp database riêng hoặc resource sandbox theo contract, seed synthetic data và trả request ID. CI chạy integration tests, hiển thị kết quả và môi trường được reconcile để xóa khi hết hạn. Preprod dùng artifact và các ràng buộc triển khai quan trọng tương đồng production nhưng giữ data, secrets và access riêng. Production có hai deployment targets theo region, policy gates và rollout/observability độc lập.

**Không có lời giải duy nhất**: nếu rủi ro của shared cluster không thể chấp nhận, có thể cần account/cluster riêng; nếu preview tốn quá nhiều chi phí, có thể kết hợp test environments chia sẻ với reset/cleanup mạnh. Quyết định phải có bằng chứng về workload, dữ liệu, rủi ro và chi phí.

## 25. Ghi nhớ

- **Environment là ngữ cảnh logic**, gắn mục đích, quyền, dữ liệu, policy, tài nguyên và vòng đời; không đồng nghĩa một cluster, namespace hoặc cloud account.
- **Development, testing, preproduction và production có mục tiêu khác nhau**: phát triển nhanh, kiểm thử lặp lại, xác nhận release gần production và phục vụ người dùng thật.
- **Tách class, instance, execution target, service, deployment và resource binding** để hỗ trợ preview environments, multi-region và shared resources mà không mất ownership.
- **Environment contract là nền tảng self-service**: input, output Ready, identity, quota, secrets, data policy, release gates, status, retry, lifecycle và hỗ trợ.
- **Giữ ranh giới IAM/network/data**, không mặc định production credentials và dữ liệu thật có thể dùng ở test. Guardrails phải thực thi tại backend và hệ thống có thẩm quyền.
- **Promote artifact bất biến, cấu hình theo môi trường** và kiểm chứng desired/observed state; preprod parity tập trung vào các đặc tính cần kiểm tra, không phải sao chép mọi thứ.
- **Ephemeral environments cần TTL, quota, owner và reconciliation**; cleanup phải tính cả resources bên ngoài runtime.
- **Health, deployment, SLO và policy là các loại trạng thái khác nhau**. Catalog liên kết đúng nguồn, thời điểm và phạm vi.
- **Đo kết quả IDP** qua thời gian tạo/triển khai, tỷ lệ tự phục vụ, chất lượng và độ tin cậy, mức cô lập, cleanup, compliance và trải nghiệm developer.

**Câu hỏi tự ôn tập:** Nếu team muốn chuyển một dịch vụ từ preprod sang production ở hai region, hãy mô tả **những định danh, artifact, config, secret, quyền, policy gate, dữ liệu, trạng thái và cơ chế khôi phục** phải được quản lý; giải thích vì sao chỉ đổi tên namespace từ staging thành production không tạo ra một mô hình môi trường an toàn.
