# Liên kết môi trường với phiên bản ứng dụng và tài nguyên phụ thuộc

Giả sử developer mở trang **orders-api** trong Internal Developer Platform (IDP) và thấy ứng dụng đang hoạt động ở cả testing, preproduction và production. Thông tin đó chưa đủ để trả lời những câu hỏi quan trọng: **Mỗi môi trường đang chạy đúng phiên bản nào? Bản nào vừa được promote? Database, queue và dịch vụ thanh toán nào đang được sử dụng? Có tài nguyên nào dùng chung? Nếu rollback ứng dụng thì dữ liệu và các dependency có tương thích không?**

Một lệnh triển khai có thể trả về “success” dù workload chưa cập nhật hết các replica. Một repository có thể khai báo image phiên bản mới, trong khi runtime còn phục vụ phiên bản trước. Một service có thể chạy cùng artifact tại staging và production nhưng dùng **cấu hình, dữ liệu, khóa truy cập, database engine và API phụ thuộc khác nhau**. Nếu IDP chỉ gắn nhãn “environment = prod” vào một deployment, developer khó biết điều gì thực sự đang vận hành và điều gì sẽ bị ảnh hưởng bởi thay đổi.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được xây dựng như **sản phẩm nội bộ**: developer tự tạo dịch vụ, cấp tài nguyên và triển khai theo các **golden paths**, còn nền tảng công bố hợp đồng, chính sách, service catalog, đường hỗ trợ và khả năng quan sát. Chủ đề này đi sâu vào cách biểu diễn **quan hệ giữa môi trường logic, phiên bản ứng dụng được triển khai và những tài nguyên/dependency đang được tiêu dùng**, sao cho có thể truy vết, kiểm chứng, phát hành, rollback và thu hồi an toàn.

Nguyên tắc bao trùm:

> **Một môi trường không “có phiên bản” theo nghĩa đơn giản; phiên bản thuộc về artifact và deployment, còn các tài nguyên phụ thuộc có danh tính, phiên bản, quyền sở hữu và vòng đời riêng. IDP phải liên kết những đối tượng đó bằng quan hệ có ngữ nghĩa, trạng thái và nguồn có thẩm quyền.**

Bài học trình bày mô hình dữ liệu, sơ đồ kiến trúc, mẫu khai báo, quy tắc versioning, dependency binding, desired/observed state, phát hành đa môi trường, guardrails, drift detection, sự cố, KPI và bài tập thiết kế hoàn chỉnh.

## 1. Vì sao chỉ biết tên môi trường và version string là chưa đủ?

Một bản ghi dạng “orders-api / prod / v2.4.1” là điểm bắt đầu tốt cho người đọc, nhưng có thể gây hiểu nhầm nếu không nói rõ:

1. **v2.4.1 là gì?** Git tag, image tag, image digest, Helm chart version, API version hay version khai báo trong ứng dụng?
2. **Được mong muốn hay đã thực thi?** GitOps muốn chạy v2.4.1 hay runtime đã xác nhận mọi target đang chạy nó?
3. **Phạm vi nào?** Production region A và region B có cùng version không? Canary đang chiếm bao nhiêu traffic?
4. **Cấu hình nào?** Một artifact có thể chạy với hai phiên bản feature flags hoặc config.
5. **Dữ liệu và dependency nào?** Database có schema gì, message contract nào, upstream service version nào?
6. **Thời điểm nào?** Snapshot được lấy lúc nào, có stale không, trạng thái đang rollout hay rollback?
7. **Ai chịu trách nhiệm?** Application owner, database owner và platform owner là ai?

Hãy tách hai câu hỏi:

- **“Môi trường này nên chạy gì?”** — desired state do release/config controller được tổ chức xác định.
- **“Môi trường này thực tế đang chạy và kết nối tới gì?”** — observed state từ runtime, cloud/resource APIs, telemetry và những nguồn có thẩm quyền.

Khi hai kết quả khác nhau, IDP nên **hiển thị sai lệch** thay vì âm thầm lấy giá trị vừa ghi gần nhất làm sự thật.

## 2. Mô hình danh tính: Service, Environment, Release, Deployment

Muốn thiết kế hệ thống liên kết, cần định nghĩa các đối tượng không bị trộn lẫn.

| Thực thể | Ngữ nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **Service** | Ứng dụng/thành phần logic có owner và mục tiêu nghiệp vụ. | orders-api |
| **Environment class** | Nhóm môi trường có mục đích và policy. | development, testing, preproduction, production |
| **Environment instance** | Ngữ cảnh logic cụ thể, có owner, scope, vòng đời và target. | checkout-preprod, checkout-prod |
| **Execution target** | Nơi thực thi vật lý/kỹ thuật. | account-a / cluster-east / namespace-orders |
| **Artifact** | Kết quả build bất biến có nội dung cụ thể. | OCI image xác định bằng SHA-256 digest |
| **Release candidate** | Tập artifact và bằng chứng được đề xuất promote. | release-2026-12-01-1 |
| **Deployment** | Một lần/đối tượng áp dụng artifact + config vào environment/target. | deploy-2084 |
| **Rollout** | Quá trình đưa thay đổi tới workload/traffic qua nhiều bước. | Canary 10% → 50% → 100% |
| **Configuration revision** | Phiên bản cấu hình có thẩm quyền. | cfg-orders-prod-42 |
| **Resource** | Database, queue, bucket, identity, cache, load balancer... | postgres-orders-prod-01 |
| **Resource binding** | Quan hệ có phạm vi giữa consumer và resource. | orders-api production sử dụng DB chính |
| **Dependency** | Thành phần được service gọi hoặc yêu cầu để vận hành. | payment-api, broker, managed PostgreSQL |

**Environment instance** không đồng nghĩa **deployment**. Environment vẫn là checkout-prod sau nhiều lần phát hành; deployment history thay đổi liên tục. Một môi trường có thể chạy nhiều service, một service có thể hiện diện ở nhiều môi trường, và một service trong cùng production có thể có nhiều deployments theo region, tenant hoặc chiến lược rollout.

### Những khóa định danh nên ổn định

Nên ưu tiên **serviceId, environmentId, deploymentId, artifactDigest, resourceId và providerRef** thay vì chỉ dùng tên hiển thị. Ví dụ một cluster đổi tên hoặc một namespace được chuyển sang cluster khác không làm đổi ý nghĩa logical environmentId. Các khóa ổn định giúp catalog, API và audit vẫn theo dõi đúng đối tượng.

## 3. Sơ đồ quan hệ: một service không chỉ có một version

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    ENVIRONMENT_CLASS ||--o{ ENVIRONMENT : profiles
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
    SERVICE ||--o{ DEPLOYMENT : runs_as
    ARTIFACT ||--o{ DEPLOYMENT : deployed_by
    DEPLOYMENT ||--o{ CONFIG_BINDING : configured_with
    CONFIG_REVISION ||--o{ CONFIG_BINDING : provides
    DEPLOYMENT ||--o{ RESOURCE_BINDING : consumes
    RESOURCE ||--o{ RESOURCE_BINDING : bound_to
    SERVICE ||--o{ SERVICE_DEPENDENCY : depends_on
    ENVIRONMENT ||--o{ EXECUTION_TARGET : mapped_to
    RELEASE ||--o{ RELEASE_ARTIFACT : includes
    ARTIFACT ||--o{ RELEASE_ARTIFACT : packaged_in
~~~

Sơ đồ mô tả một mô hình **khái niệm**, không bắt buộc mỗi đối tượng tương ứng một bảng vật lý. Một resource có thể được nhiều deployments sử dụng; một deployment có thể có nhiều config/secret references và một release có thể gồm nhiều artifacts. Với deployment đa vùng, có thể cần thêm **target placement, traffic allocation, tenant/scope và observed replica set**.

### Các quan hệ nhiều-nhiều cần quản lý

1. **Service ↔ Environment:** một service hoạt động ở nhiều environment; một environment có nhiều service.
2. **Artifact ↔ Deployment:** một artifact được promote qua nhiều môi trường; một service có thể chạy đồng thời hai artifacts trong canary.
3. **Deployment ↔ Resource:** một deployment dùng DB/queue/cache khác nhau; resource dùng chung có nhiều consumer.
4. **Service ↔ Service dependency:** một API gọi nhiều services, một service có nhiều consumers.
5. **Release ↔ Artifact:** bản phát hành của một hệ thống có thể gồm API image, worker image, migration bundle hoặc frontend asset.

Nếu gộp các quan hệ này vào một cột “version của environment”, IDP không thể trả lời chính xác khi rollout chưa hoàn tất, shared dependency đổi schema, hoặc một region vẫn chạy phiên bản cũ.

## 4. Phiên bản ứng dụng có nhiều tầng

Trong thực tế, một chữ “version” có thể chỉ nhiều mức khác nhau. Cần gắn **kiểu phiên bản và nguồn** khi lưu.

| Loại version | Mô tả | Nguồn có thẩm quyền thường gặp |
| --- | --- | --- |
| **Source revision** | Commit SHA hoặc revision trong Git. | Git hosting/repository. |
| **Source tag/release tag** | Tên do quy trình phát hành gán. | Git/release tooling; tag có thể bị đổi nếu thiếu bảo vệ. |
| **Build run ID** | Lần build và test cụ thể. | CI/build system. |
| **Artifact digest** | Danh tính nội dung artifact bất biến. | Artifact/container registry và build provenance. |
| **Artifact tag** | Tên tiện dụng như v2.4.1 hoặc pr-217. | Registry; có thể mutable tùy policy. |
| **Deployment revision** | Revision cụ thể được rollout. | CD/GitOps/deployment controller. |
| **Configuration revision/hash** | Tập non-secret config đã áp dụng. | Config service/GitOps và runtime observation. |
| **Secret version/reference** | Version credential được phép truy cập. | Secret manager; không lưu plaintext trong catalog. |
| **Database schema version** | Mốc schema/migrations của data store. | Migration tooling và DB actual schema/version table. |
| **API/contract version** | Hợp đồng giao tiếp với consumers/upstream. | API spec/contract registry và các kiểm thử tương thích. |
| **Dependency engine version** | PostgreSQL, Redis, Kafka, runtime... đang chạy. | Provider/runtime/resource inventory. |

Một service có thể báo phiên bản **2.4.1** trong endpoint /version, nhưng image digest chưa chắc trùng với bản dự định nếu pipeline build lại. Nên dùng **artifact digest và build provenance** làm khóa kỹ thuật cho thứ được triển khai, kết hợp **business release version** để người dùng dễ hiểu.

### Semantic Versioning có giải quyết mọi quan hệ không?

Không. Semantic Versioning là một quy ước hữu ích khi sản phẩm/contract có chính sách public API rõ. Nhiều internal services, database schemas và managed services không tuân cùng quy ước. **Không suy ra tính tương thích chỉ từ việc version tăng nhỏ hay lớn**; cần contract tests, compatibility declarations, migration strategy và bằng chứng thực tế.

## 5. Phân biệt desired, applied và observed state

Khi developer nhấn Deploy, ít nhất có ba thời điểm khác nhau:

1. **Desired:** release controller nhận yêu cầu orders-api digest B cho preprod.
2. **Applied/accepted:** pipeline hoặc Kubernetes API nhận manifest và bắt đầu rollout.
3. **Observed/verified:** runtime thực sự phục vụ digest B theo target/traffic đã định, health và policy checks đáp ứng tiêu chí.

Một bản ghi “deployed=true” thiếu ngữ nghĩa có thể che giấu khác biệt quan trọng.

| Mục | Desired | Observed | Ý nghĩa |
| --- | --- | --- | --- |
| Image digest | B | A | Rollout chưa hội tụ hoặc bị block. |
| Replicas ready | 4 | 3 | Một replica chưa sẵn sàng; chưa chắc phải rollback ngay. |
| Runtime target | region A + B | A đã cập nhật, B chưa | Multi-region rollout chưa hoàn tất. |
| Config hash | cfg-42 | cfg-41 | Config chưa apply hoặc bị drift. |
| DB schema | version 18 | version 17 | Migration chưa chạy/không thành công. |
| Policy result | yêu cầu pass | last assessment stale | Chưa có bằng chứng xác nhận. |

**Observed không nhất thiết là “mọi pods running”.** Với rolling deployment hoặc canary, một target có thể chủ đích phục vụ nhiều versions cùng lúc. Contract cần biểu diễn được **tập artifact đang hoạt động và phần traffic/replica**, không cố ép một giá trị.

## 6. Liên kết với artifact bất biến và nguồn gốc bản build

Khi phát hành qua nhiều môi trường, thực hành hữu ích là **build một lần, promote cùng artifact digest**, còn config và secret references được cung cấp theo môi trường.

~~~mermaid
flowchart LR
    SRC["Git revision + code review"]
    CI["CI tests + scan + build"]
    REG["Immutable artifact / digest + provenance"]
    TEST["Testing deployment"]
    PRE["Preproduction deployment"]
    GATE{"Release / policy gates"}
    PROD["Production rollout"]
    OBS["Runtime observations + SLI + audit"]
    SRC --> CI --> REG
    REG --> TEST
    TEST -->|"contract / integration tests"| PRE
    PRE -->|"release evidence"| GATE
    GATE -->|"allow"| PROD --> OBS
    GATE -->|"deny"| HOLD["Hold / repair / exception"]
~~~

**Digest phải được kiểm tra ở nơi thực thi**. Container tag như orders-api:v2.4.1 giúp con người nhận biết, nhưng có thể được trỏ tới image khác nếu không có immutability/registry policy. Cần ghi artifact digest cụ thể vào deployment và xác minh observed image.

### Những liên kết provenance nên lưu

- Git repository ID và source commit.
- CI build/run ID, test/scan result reference.
- Artifact registry/reference và digest.
- Release candidate ID và người/automation phê duyệt.
- Deployment request/run ID, actor, policy decision.
- Environment ID, config revision và target.
- Observed artifact/status, thời gian quan sát.

Nền tảng không nên sao chép toàn bộ log build, artifact và dữ liệu kiểm toán sang catalog nếu chỉ cần **tham chiếu tới nguồn có thẩm quyền**.

## 7. Environment và deployment không có cùng vòng đời

Một staging environment tồn tại lâu, còn deployments liên tục thay đổi. Một preview environment có thể tồn tại 24 giờ và nhận 5 revisions từ cùng PR. Một production environment có thể chạy cùng lúc canary A/B rồi rollback.

### Các sự kiện khác nhau

| Sự kiện | Đối tượng thay đổi | Đối tượng có thể giữ nguyên |
| --- | --- | --- |
| Tạo preview | Environment instance, target, resource bindings. | Service identity. |
| Build PR revision mới | Artifact và build run. | Environment và nhiều resource bindings. |
| Deploy artifact mới | Deployment/revision, observed runtime state. | Environment ID, database ID nếu vẫn phù hợp. |
| Đổi config/feature flag | Config revision; có thể thay observed behavior. | Artifact digest có thể không đổi. |
| Scale service | Desired/observed replica count và capacity. | Artifact và environment identity. |
| Database migration | Schema version và dữ liệu. | Artifact khác có thể đang chạy song song. |
| Tạo region mới | Execution target và deployments mới. | Logical production environment ID. |
| Xóa preview | Environment lifecycle, bindings, resources theo ownership. | Service identity và release history cần giữ theo policy. |

Vì vậy không được thiết kế API theo giả định **“thay environment = thay version”** hoặc **“xóa deployment = xóa hết database”**.

## 8. Tài nguyên phụ thuộc gồm những loại nào?

**Dependency** là bất kỳ thành phần mà service cần để thực hiện hành vi mong muốn. Một số phụ thuộc là resources do platform cấp; một số là services do nhóm khác sở hữu; một số là SaaS/API bên ngoài.

| Nhóm dependency | Ví dụ | Danh tính/phiên bản cần quản lý |
| --- | --- | --- |
| **Database** | PostgreSQL managed, schema orders. | Provider resource ID, engine version, schema version, ownership. |
| **Message infrastructure** | Queue, topic, broker, DLQ. | Namespace/topic ID, message contract version, consumers. |
| **Object storage** | Bucket ảnh hóa đơn hoặc test attachments. | Resource ID, region, access policy, retention. |
| **Cache/search** | Redis, search index. | Instance/index, engine version, data isolation. |
| **Internal API** | payment-api, inventory-service. | Service ID, endpoint reference, API contract/version, environment. |
| **External API** | Payment sandbox/live, email provider. | Provider, account/mode, API version, authorization và side effects. |
| **Identity/secrets** | Workload identity, secret reference, certificate. | Role/scope, secret ref/version, rotation và validity. |
| **Networking** | Gateway, ingress, DNS, route. | Route ID, network zone, policy, target. |
| **Runtime platform** | Cluster, namespace, PaaS app, serverless target. | Target ID, platform/runtime version, health. |
| **Observability** | Logs/metrics/traces, SLO dashboard. | Source provider, dashboard/alert refs, environment labels. |

Đừng trộn **dependency được khai báo** với **dependency thực tế phát hiện qua traffic**. Một API có thể khai báo gọi inventory-service nhưng thực tế không dùng trong phiên quan sát; traffic cũng có thể lộ ra dependency chưa được đăng ký. Cả hai hữu ích nếu được gắn nguồn và thời gian.

## 9. Resource binding: quan hệ có mục đích, quyền và vòng đời

Một **resource binding** nên nói nhiều hơn “có liên kết tới DB”. Nó cần cho biết **ai tiêu dùng, dùng để làm gì, theo môi trường nào, có được sở hữu/xóa không và nguồn nào xác nhận quan hệ**.

| Trường binding | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **bindingId** | Định danh ổn định của quan hệ. | bind-orders-prod-db |
| **consumerServiceId** | Service sử dụng tài nguyên. | orders-api |
| **environmentId** | Môi trường logic của consumer. | checkout-prod |
| **deploymentScope** | Bản deploy/target/tenant cụ thể nếu cần. | production / region-a |
| **resourceRef** | Provider + account + region + resource ID. | db-provider/account-a/region-a/db-42 |
| **role** | Vai trò tài nguyên đối với consumer. | primary-database |
| **accessMode** | Quyền mong muốn. | read-write qua workload identity |
| **ownership** | Dedicated, shared, externally-managed, retained. | dedicated |
| **lifecyclePolicy** | Quy tắc cấp, đổi và thu hồi. | never-delete-with-deployment |
| **sourceRef** | Nguồn quyền sở hữu/observed binding. | provision-run-804 |

**Resource binding không chứa plaintext secret.** Nó chỉ tham chiếu tới identity/secret manager và contract. Danh tính provider cần đủ để phân biệt các tài nguyên trùng tên ở khác cloud accounts, regions hoặc tenants.

### Shared resource khác dedicated resource

Một queue broker có thể phục vụ 30 services nhưng mỗi service có topic và IAM riêng. Khi orders-api staging bị xóa, phải thu hồi **topic/binding thuộc staging** theo policy, không xóa broker dùng chung. Với dedicated test database, có thể xóa cả database sau TTL; với production database, có thể cần giữ theo retention ngay cả khi không còn deployment.

**Quan hệ sử dụng và quyền sở hữu xóa là hai thuộc tính riêng.**

## 10. Dependency graph: bản đồ tác động của thay đổi

Dependency graph hữu ích khi biết **service nào phụ thuộc component nào** và **môi trường nào bị ảnh hưởng**. Nhưng graph cần có loại cạnh và độ tin cậy của quan sát, không chỉ các mũi tên chung chung.

~~~mermaid
flowchart TB
    ORDER["orders-api / production"]
    DB["orders-postgres / prod"]
    PAY["payment-api / prod"]
    INV["inventory-api / prod"]
    TOPIC["orders-events / prod"]
    BROKER["Shared messaging cluster"]
    SECRET["orders-prod workload identity"]
    EXT["External live payment provider"]
    ORDER -->|"read-write DB"| DB
    ORDER -->|"HTTP API contract v2"| PAY
    ORDER -->|"HTTP stock lookup"| INV
    ORDER -->|"publishes event schema v3"| TOPIC
    TOPIC -->|"hosted on"| BROKER
    ORDER -->|"identity binding"| SECRET
    PAY -->|"authorized integration"| EXT
~~~

Một graph đúng giúp hỏi: nếu **payment-api production** thay API contract, orders-api production có cần kiểm chứng lại? Nếu **shared messaging cluster** bị sự cố, những service nào có thể ảnh hưởng? Nếu **orders-postgres** được đề nghị xóa, còn consumers hoặc dữ liệu cần giữ không?

### Đừng kết luận tác động chỉ từ sự hiện diện của một cạnh

Một service có thể chịu lỗi dependency nhờ cache, retries hoặc degrade mode. Bản đồ quan hệ cho biết **nguy cơ lan truyền**, không tự chứng minh sự cố đã lan. Phải kết hợp runtime telemetry, traces, SLI, thời gian quan sát và hợp đồng phục hồi.

## 11. Desired dependencies và observed dependencies

IDP có thể biết dependency từ nhiều nguồn:

| Nguồn | Biết được gì | Giới hạn |
| --- | --- | --- |
| **Software template / service metadata** | Những dependency mà service khai báo cần. | Có thể lỗi thời nếu code/config đổi. |
| **IaC / environment request** | Tài nguyên mà workflow có ý định cấp và gắn. | Chưa chứng minh provider đã tạo hoặc ứng dụng đang dùng. |
| **GitOps / release manifest** | Desired endpoint/binding/config trong bản phát hành. | Runtime có thể chưa hội tụ hoặc đã drift. |
| **Cloud / DB / IAM provider** | Resource tồn tại và bindings/quyền thực ở provider. | Không biết hết ý nghĩa nghiệp vụ của mỗi quan hệ. |
| **Tracing / network telemetry** | Những lời gọi hoặc traffic quan sát được trong cửa sổ. | Thiếu traffic không có nghĩa không có dependency; sampling có thể bỏ sót. |
| **Contract registry** | Phiên bản API/message schema được công bố. | Không bảo đảm tất cả consumers thực tế tuân thủ. |
| **Application owner input** | Ý định và sự quan trọng của dependency. | Cần kiểm chứng với runtime và thay đổi định kỳ. |

Một thiết kế tốt sẽ ghi **provenance** cho cạnh quan hệ: declared, provisioned, observed, inferred; có source và observedAt. Khi các nguồn khác nhau, hiển thị thông tin bổ sung hoặc cảnh báo drift thay vì ghi đè một nguồn bằng một timestamp mới hơn.

### Đừng suy từ việc “không thấy trong trace”

Một dependency chạy theo lịch mỗi đêm có thể không xuất hiện trong tracing cửa sổ 15 phút. Nếu hệ thống tự xóa binding vì không thấy traffic, có thể gây lỗi khi job chạy sau đó. **Lifecycle quyết định từ ownership và contract có thẩm quyền**, không chỉ từ telemetry thiếu.

## 12. Phiên bản dependency không giống phiên bản ứng dụng

Một release của orders-api có thể tương thích API payment v2-v3, database schema 17-19 và message schema v3. Thông tin ấy quan trọng hơn việc chỉ biết dependency đang chạy bản mới nhất.

| Dependency | Thứ cần version | Điều cần kiểm chứng |
| --- | --- | --- |
| **Internal HTTP API** | API contract version, endpoint/method schema. | Backward/forward compatibility, consumer-driven contract tests. |
| **Message event** | Event schema và semantics khi đọc/ghi. | Consumers cũ có chịu được field mới và thay đổi semantics? |
| **Database** | Schema migration version, engine version, features. | Ứng dụng cũ/mới cùng chạy được trong giai đoạn rollout? |
| **Library trong artifact** | Dependency lockfile và SBOM/provenance. | Build có đúng dependency đã kiểm tra không? |
| **Managed service** | Engine family/version, enabled capabilities. | Driver compatibility, maintenance/upgrade window. |
| **Secret / certificate** | Reference/version và expiry. | Client có reload, issuer/audience và quyền đúng? |
| **Network interface** | Route, DNS target, policy revision. | Kết nối đúng môi trường và được phép. |

**Phiên bản mới nhất không luôn là phiên bản tương thích.** Cần nhìn vào contract và bằng chứng kiểm thử; một nâng cấp database engine hoặc API có thể yêu cầu kế hoạch phối hợp nhiều service.

## 13. Schema migration: điểm khó của rollback

Rollback container image thường đơn giản hơn rollback dữ liệu. Khi deploy ứng dụng B chạy migration xóa một cột mà ứng dụng A vẫn cần, quay lại image A **không khôi phục được cột hoặc dữ liệu đã mất**.

### Chiến lược expand-and-contract

Ví dụ muốn đổi trường customer_name sang buyer_name:

1. **Expand:** bổ sung cột/trường mới theo cách không làm hỏng consumer cũ.
2. **Transition:** ứng dụng mới có thể đọc/ghi tương thích; backfill dữ liệu có kiểm soát.
3. **Observe:** kiểm chứng cả deployment cũ và mới hoạt động trong cửa sổ rollout.
4. **Contract:** chỉ xóa trường cũ khi mọi consumer liên quan đã chuyển và rollback window cho phép.

### Bảng tương thích ví dụ

| App version | DB schema 17 | DB schema 18 | DB schema 19 |
| --- | --- | --- | --- |
| orders-api A | Hỗ trợ | Hỗ trợ nếu additive | Không hỗ trợ sau breaking removal |
| orders-api B | Có thể không hỗ trợ | Hỗ trợ | Hỗ trợ nếu contract giữ |
| orders-worker A | Hỗ trợ | Hỗ trợ nếu additive | Cần đánh giá trước khi xóa field |

Bảng chỉ minh họa, **không phải sự thật về phần mềm nào**. Trong thực tế, compatibility phải được chứng minh bằng tests và chính sách schema. IDP nên ghi **database schema version theo resource/môi trường**, liên kết migration run và biết bản ứng dụng nào còn tiêu dùng dữ liệu.

### Ownership của migration

Platform có thể cung cấp workflow, backup, policy, secrets access và audit; **application/data owner** chịu trách nhiệm về nội dung migration, tính tương thích domain và chiến lược bảo toàn dữ liệu. Không để controller IDP tự coi một migration nghiệp vụ là có thể đảo ngược chỉ vì deployment có nút Rollback.

## 14. Message contracts và sự tương thích bất đồng bộ

Với queue/topic, consumer cũ và mới thường xử lý chung một luồng trong giai đoạn phát hành. Do đó cần quản lý:

- Topic/queue resource identity và environment scope.
- Publisher service và consumer service identities.
- Schema version và registry reference.
- Producer/consumer compatibility policy.
- Consumer group, offset/backlog và retry/DLQ semantics.
- Data retention và replay/duplicate handling.
- Quyền publish/subscribe theo identity và environment.

**Đổi event schema** có thể ảnh hưởng nhiều consumers hơn đổi API HTTP trực tiếp, vì thông điệp cũ còn trong queue và được xử lý sau khi code đã rollback. Trước khi thu hồi topic hoặc triển khai breaking schema, cần biết consumers, dữ liệu tồn đọng và lịch sử contract.

### Tránh liên kết chéo môi trường

Orders-api testing không được vô tình publish vào **orders-events production** vì cùng tên topic hoặc credential. Resource binding phải có provider/account/tenant/environment và enforcement IAM/network; **không chỉ dựa vào prefix test-** trong tên.

## 15. External dependencies và các chế độ sandbox/live

Service production có thể gọi nhà cung cấp thanh toán live, còn preproduction dùng sandbox. Dù cùng artifact, **hành vi side effect phải được kiểm soát theo môi trường**.

| Trường liên kết | Ví dụ minh họa | Lưu ý |
| --- | --- | --- |
| Provider/account | payment-provider / sandbox-account | Không ghi secret vào metadata. |
| Environment scope | checkout-preprod | Không tự đổi sang production account. |
| Endpoint reference | sandbox-payment-api | Chỉ khai báo chưa đủ; network policy phải phù hợp. |
| API contract/version | payments-v2 | Kiểm thử hợp đồng và xử lý lỗi. |
| Identity reference | secret://checkout/preprod/payment | Quyền chỉ được dùng trong đúng workload/environment. |
| Side-effect policy | no-real-charges | Có thể cần negative tests để bảo đảm. |
| Observability link | dashboard/sandbox-payment | Kiểm quyền, source và thời điểm. |

Một cấu hình paymentMode=sandbox thể hiện **ý định**, nhưng không tạo ranh giới bảo mật nếu workload vẫn có credential live và network access tới endpoint thật. IDP cần cưỡng chế quyền tại **secret manager, IAM, network và integration profile**.

## 16. Configuration và secrets là phần của bản triển khai

Cùng artifact digest có thể hoạt động khác nhau khi:

- Config profile thay đổi retry budget, timeout, feature flags, log level hoặc destination.
- Secret reference trỏ tới credential/version khác.
- DNS/network route chuyển sang upstream khác.
- DB schema và dữ liệu thay đổi.

Vì vậy một deployment record cần liên kết **artifact version + config revision + secret reference + dependency bindings**.

### Ví dụ khai báo release manifest

~~~yaml
# Schema minh họa cho IDP, không phải CRD/API có sẵn.
apiVersion: platform.example.org/v1alpha1
kind: ServiceEnvironmentRelease
metadata:
  name: orders-api-preprod-rc42
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  environmentId: checkout-preprod
  targetSelector:
    region: region-a
  source:
    repositoryId: repo-orders-api
    revision: commit-abc123
    buildRunId: build-8042
  artifact:
    reference: registry.example.org/orders-api
    digest: sha256:example-placeholder
  configuration:
    profile: preproduction
    revision: cfg-orders-preprod-42
  workloadIdentityRef: identity://checkout/preprod/orders-api
  dependencyBindings:
    - role: primary-database
      resourceRef: db://account-preprod/region-a/orders-pg
      requiredSchema: orders-schema-v18
      access: read-write
    - role: event-publisher
      resourceRef: mq://sandbox-cluster/orders-events-preprod
      requiredContract: orders-event-v3
      access: publish
    - role: payment-gateway
      serviceRef: external://payments/sandbox
      requiredContract: payments-v2
  verification:
    requireRuntimeReady: true
    requireDependencyChecks: true
    requirePolicyAssessment: true
~~~

Các ID, URLs, digest và resource schemes là **ví dụ tùy biến cho bài học**, không thể đem triển khai trực tiếp. Digest thay thế không phải hash OCI hợp lệ. Giá trị requiredSchema/requiredContract là **ràng buộc mong muốn**: backend phải kiểm tra khả năng tương thích với nguồn thực, không tin client tự khai là “đã đạt”.

### Bản khai báo không chứa gì?

- DB password, API token hoặc private key dạng rõ.
- Quyền cloud admin hoặc một role tùy ý vượt policy.
- Live payment credential ở preprod.
- Bằng chứng “health=green” được nhập tay.

**Secret ref** có thể xuất hiện như metadata theo quyền, nhưng chính secret value phải thuộc secret manager; workload identity chỉ được truy cập những credential đã được cho phép.

## 17. Hợp đồng Self-service API liên kết môi trường và release

Một API tự phục vụ cần cho developer yêu cầu **deploy artifact đã được kiểm chứng vào environment hợp lệ**, trong đó resource bindings được platform cấp hoặc xác minh.

### Các bước quan trọng

1. **Authenticate requester:** actor và owner team.
2. **Validate target:** environment ID, class, region, tenant, lifecycle và status.
3. **Authorize action:** có quyền deploy/change config/bind resource không?
4. **Validate artifact:** digest, provenance, scan/test evidence và release policy.
5. **Resolve dependencies:** kiểm tra resource refs, environment scope, access modes và availability.
6. **Check compatibility:** DB schema, API/message contracts và config revision.
7. **Admit capacity/policy:** quota, IAM, network/data restrictions, change windows khi phù hợp.
8. **Start workflow:** trả request ID và trạng thái bất đồng bộ.
9. **Observe rollout:** desired/observed versions, traffic split, health và errors.
10. **Publish result:** links tới runtime, deployment, resource inventory, config và người hỗ trợ.

### Ví dụ response khi đã nhận yêu cầu

~~~json
{
  "requestId": "deploy-req-8042",
  "serviceId": "orders-api",
  "environmentId": "checkout-preprod",
  "status": "accepted",
  "desiredArtifact": "sha256:example-placeholder",
  "configRevision": "cfg-orders-preprod-42",
  "statusUrl": "https://platform.example.org/deployments/deploy-req-8042",
  "links": {
    "catalog": "https://platform.example.org/catalog/orders-api"
  }
}
~~~

**Accepted không phải Ready.** Cần theo dõi workflow cho đến khi runtime xác nhận đúng artifact/config và những dependency cần thiết đạt kiểm chứng. Mọi dữ liệu ví dụ không đại diện cho hệ thống thật.

## 18. Provision resource và deploy application: phối hợp nhưng không gộp quyền

Một golden path có thể cho phép developer “Create service + PostgreSQL + Deploy preprod” trong một yêu cầu, nhưng backend phải giữ ranh giới giữa các quyền:

| Hành động | Thẩm quyền có thể cần | Tại sao tách |
| --- | --- | --- |
| Tạo environment | Environment control plane, IAM và quota. | Không cho mọi deployer tạo account/cluster vô hạn. |
| Tạo PostgreSQL | Provisioning service/IaC/cloud policy. | Ràng buộc data classification, backup, resource plan. |
| Bind DB tới service | IAM/network/secret manager và resource owner. | Ngăn test service trỏ production DB. |
| Migrate schema | Application/data owner và migration workflow. | Có thể thay đổi dữ liệu không thể rollback. |
| Deploy artifact | CI/CD policy, application owner, runtime authorization. | Kiểm soát provenance, target, risk và rollout. |
| Thay đổi quota/region | Platform/capacity authority. | Có thể ảnh hưởng cost, data locality và SLO. |
| Xóa resource | Lifecycle controller và data/retention policy. | Không xóa shared resource hoặc dữ liệu cần giữ. |

**Cùng một màn hình không có nghĩa dùng cùng credential**. Developer có quyền yêu cầu một workflow chuẩn; backend được cấp những machine identities **riêng, có scope hẹp**, và ghi audit cho từng quyết định.

## 19. Luồng thực thi và kiểm chứng trạng thái cuối

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP Release API
    participant IAM as AuthZ / Policy
    participant INV as Environment + Resource Registry
    participant DEP as Dependency / Provider APIs
    participant CD as CD / GitOps
    participant RUN as Runtime / Monitoring
    participant CAT as Catalog

    Dev->>API: Deploy artifact B vào checkout-preprod
    API->>IAM: Kiểm quyền actor, service, environment
    IAM-->>API: Allow / deny + policy decision
    API->>INV: Resolve environment, config và resource bindings
    INV-->>API: IDs, scope, owner, version references
    API->>DEP: Kiểm DB schema, API contract, quyền và trạng thái
    DEP-->>API: Compatibility/availability evidence
    alt Không đạt contract/policy
      API-->>Dev: Rejected + reason / cách xử lý
    else Hợp lệ
      API->>CD: Start deployment run + desired version
      API-->>Dev: Accepted + request ID
      CD->>RUN: Apply artifact B + scoped config / identity
      RUN-->>CD: Observed artifact, readiness, rollout status
      CD->>INV: Update deployment observations/references
      CD->>CAT: Publish version, environment, dependency links
      CD-->>API: Ready / Degraded / Failed
      API-->>Dev: Status + logs + evidence links
    end
~~~

Điểm quan trọng: **một bước xác minh dependency thành công tại thời điểm admission không bảo đảm dependency tiếp tục healthy**. Sau khi rollout, monitoring cần theo dõi SLI/alerts và runtime state; nếu dependency đổi contract hay gặp sự cố, catalog cập nhật projection có provenance.

### Điều kiện hoàn tất có thể khác theo workload

Đối với API HTTP: đúng digest, replicas ready, routing hoạt động, smoke tests đạt. Đối với worker: consumer registration, queue permissions, xử lý test event an toàn. Đối với batch job: job run hoàn tất, output được kiểm chứng. Nền tảng nên cho **contract theo workload type** thay vì một check HTTP chung áp cho mọi service.

## 20. Release record: snapshot có thể kiểm toán, không phải bảng live state

Khi cần điều tra một incident ngày hôm qua, người vận hành muốn biết **lúc đó đã deploy gì và phụ thuộc vào đâu**, không chỉ thấy trạng thái hiện tại.

Một **release/deployment record bất biến hoặc append-only** có thể lưu:

- ServiceId/environmentId/target(s), requested release và artifact digest.
- Source commit/build provenance và test/scan evidence.
- Config revision/hash, feature flag reference và identity/secret refs ở mức metadata.
- Danh sách dependency bindings và policy/compatibility decisions tại thời điểm deploy.
- Deployment start/end, rollout steps, actor và approvals.
- Observed versions, health và trạng thái đã xác minh theo từng target.
- Những thay đổi sau đó (rollback, drift, remediation) bằng bản ghi sự kiện riêng.

**Không sao chép plaintext secrets hoặc dữ liệu khách hàng vào release record.** Nếu resource được cấp lại cùng tên nhưng khác ID, lịch sử phải phân biệt hai resource incarnations.

### “Snapshot của thời điểm” và “trạng thái hiện tại” là hai sản phẩm dữ liệu

Release history là bằng chứng những gì được quyết định và quan sát trong khoảng thời gian nhất định; catalog current view giúp truy cập trạng thái mới nhất. Hai tập thông tin phải **tham chiếu nhau** nhưng không trộn thành một trường bị ghi đè liên tục.

## 21. Mô hình đa vùng, canary và blue-green

Một môi trường production có thể chứa nhiều runtime targets và đồng thời phục vụ hai artifact versions trong quá trình thay đổi.

~~~mermaid
flowchart TB
    PROD["Environment: checkout-production"]
    R1["Region A"]
    R2["Region B"]
    STABLE["Stable orders-api artifact A"]
    CANARY["Canary orders-api artifact B"]
    DB1["Orders DB region A"]
    DB2["Orders DB region B / replica"]
    PAY["payment-api production contract"]

    PROD --> R1
    PROD --> R2
    R1 -->|"90% traffic"| STABLE
    R1 -->|"10% traffic"| CANARY
    R2 -->|"100% traffic"| STABLE
    STABLE --> DB1
    CANARY --> DB1
    STABLE -. "region scoped access" .-> DB2
    CANARY --> PAY
~~~

Sơ đồ chỉ để minh họa; mũi tên giữa stable service và DB region B thể hiện quan hệ khả dĩ cần phân quyền, **không hàm ý mọi replica được phép ghi hoặc dữ liệu có thể dùng cross-region tùy ý**.

### Trạng thái cần hiển thị

| Scope | Artifact | Traffic | Observed status |
| --- | --- | --- | --- |
| Production / region A / stable | A | 90% | Healthy |
| Production / region A / canary | B | 10% | Degraded |
| Production / region B / stable | A | 100% | Healthy |

Nếu catalog chỉ ghi “Production version B”, người xử lý sự cố sẽ không biết **region B vẫn chạy A** và chỉ 10% traffic ở A đến B. Hãy thể hiện **tập deployment/traffic targets** và thời điểm quan sát; một nhãn “overall” chỉ nên xuất hiện khi quy tắc tính đã được công bố.

### Blue-green không đồng nghĩa hai môi trường logic độc lập

Blue/green có thể là **hai deployment slots/target groups trong cùng production environment**, chuyển traffic giữa chúng. Nó cũng có thể được hiện thực bằng hai môi trường độc lập tùy kiến trúc. Mô hình IDP cần ghi rõ **logic environment, deployment slot, route và resource bindings** thay vì suy từ tên blue/green.

## 22. Kết nối sai môi trường là lỗi cấu trúc cần guardrails

Một trong những rủi ro lớn là **deployment testing được bind với production DB, queue hoặc secret** vì cấu hình gõ nhầm.

Kiểm soát phù hợp:

1. **Resolve bằng resource ID và metadata scope**, không chỉ DB_HOST dạng chuỗi.
2. **Kiểm tra environment/tenant/account/region** tại admission trước khi bind.
3. **Bảo vệ bằng IAM/workload identity:** test workload không có quyền trên resource prod.
4. **Bảo vệ bằng network policy/egress controls:** không có đường kết nối không được phép.
5. **Phân loại dữ liệu:** synthetic/test data và production data có yêu cầu khác.
6. **Kiểm tra side effects:** payment live, gửi email/SMS thật, event tới production topics phải có policy riêng.
7. **Negative tests:** thử đường truy cập bị cấm bằng canary targets an toàn; xác minh deny.
8. **Audit:** actor, policy decision và runtime resource bindings thực tế.

Một cấu hình environment=testing hoặc paymentMode=sandbox **không đủ** nếu machine identity có quyền production và network vẫn thông. Guardrail phải được cưỡng chế ở những hệ thống thực sự có quyền.

### Những trường hợp chia sẻ có chủ đích

Có những nhu cầu được duyệt để nonproduction đọc dữ liệu thống kê hoặc endpoint read-only an toàn. Khi đó cần **scope, purpose, data classification, approval, thời hạn, audit và khả năng revoke** rõ. Không vì có ngoại lệ hợp lệ mà biến cross-environment access thành mặc định.

## 23. Catalog và environment registry nên sở hữu dữ liệu nào?

Service catalog là điểm khám phá “service này thuộc ai, chạy ở đâu, phiên bản nào, phụ thuộc gì”. Nhưng **nguồn có thẩm quyền thường phân tán**.

| Thuộc tính | Nguồn có thẩm quyền điển hình | Catalog thể hiện |
| --- | --- | --- |
| Service identity/owner | Team registry/service metadata được tổ chức chọn. | Owner và team contacts, source link. |
| Environment ID/class/lifecycle | Environment registry/control plane. | Danh sách môi trường, TTL, profile và links. |
| Desired artifact/config | GitOps/release/config service. | Desired revision/hash, rollout link. |
| Observed artifact/replicas/target | Runtime/deployment controller. | Observed version/status/time theo target. |
| Resource IDs, existence, engine versions | Cloud/provider/IaC inventory. | Resource bindings và link nguồn. |
| DB schema | Migration tooling và database actual state. | Schema version + evidence/migration link. |
| API/message contract | Contract/schema registry và tests. | Version/ref, compatibility result. |
| Identity và secrets | IAM/secret manager. | Chỉ tham chiếu, quyền và trạng thái đủ xem. |
| Health/SLI/alerts | Monitoring/alerting. | Tóm tắt có observedAt/freshness, deep link. |
| Policy compliance | Policy evaluation engine. | Kết quả, policy version, thời gian, evidence. |

**Catalog có thể lưu cache/snapshot** để tìm kiếm nhanh, nhưng cần provenance, scope, timestamps, TTL/freshness và quyền xem. Không cho phép sửa “production version=2.4.1” bằng một ô nhập nếu runtime/CI mới là nguồn xác nhận. Ghi metadata thủ công có thể hợp lệ với thuộc tính catalog được giao sở hữu (ví dụ mô tả service), không phải với trạng thái hạ tầng/tuân thủ.

## 24. Trình bày current view mà không tạo nguồn sự thật cạnh tranh

Một entry của orders-api có thể hiển thị:

~~~text
Service: orders-api                 Owner: team-checkout

Environment: checkout-preprod
  Desired artifact: B                Source: GitOps
  Observed artifact: B               Source: runtime / 09:31 UTC
  Config revision: cfg-42            Source: config service
  Database: orders-pg-preprod        Engine: PostgreSQL (provider)
  Schema: orders-schema-v18          Source: migration registry
  Message topic: orders-events-preprod, contract v3
  Payment integration: sandbox, API contract v2
  Deployment: Ready                  Source: deployment controller
  Health/SLO: see monitoring         Last observed: 09:31 UTC

Environment: checkout-production
  Region A: artifact A stable, B canary; rollout in progress
  Region B: artifact A stable
  Database and integrations: production-scoped bindings

Links: release history | dependencies | resource inventory |
       runtime | configuration | alerts | policies | runbook
~~~

Đây là mô hình hiển thị giả định. Nó giúp developer đi từ **môi trường → deployments/artifacts → dependencies/resources** và mở nguồn dữ liệu khi cần xử lý. Không tuyên bố rằng **mọi dependency đều healthy** chỉ vì deployment của ứng dụng báo Ready.

### Freshness và mâu thuẫn

- **Desired B / Observed A:** trình bày rollout pending hoặc drift theo controller, không “B deployed”.
- **Runtime healthy / SLI degraded:** hai chiều trạng thái khác nhau.
- **DB schema assessment stale:** hiển thị last checked và đường verify, không tự chuyển sang pass.
- **Provider unavailable:** trạng thái Unknown/Stale, không ngầm gán “không có dependency”.
- **Hai nguồn khác ngữ nghĩa:** không dùng “last write wins” để ghi đè sự khác biệt.

## 25. Sự cố production: truy ngược theo release và dependency graph

Khi lỗi 5xx tăng sau deploy, người trực cần biết không chỉ “code mới” mà **điều gì thay đổi trong cả môi trường**.

### Hành trình điều tra gợi ý

1. Mở **serviceId + environmentId + region/tenant** bị ảnh hưởng.
2. Xác định desired/observed artifact, config revision, rollout steps và traffic allocation.
3. Tìm deployment run và release candidate gần thời điểm lỗi.
4. So sánh dependency bindings, DB schema, API contract và secret references trước/sau.
5. Kiểm tra telemetry: application traces, dependency latency/errors, resource/queue health, policy changes.
6. Xác định owner chính: application, dependency service, DB/data, runtime hoặc platform binding.
7. Chọn biện pháp giảm tác động: stop canary, route back, rollback artifact, điều chỉnh config, failover... theo rủi ro.
8. Đánh giá rollback **dữ liệu, schema và message compatibility** trước thay đổi phá hủy.
9. Cập nhật incident, audit và sau đó sửa golden path/checks nếu lỗi có thể phòng ngừa.

### Bảng phân loại nguyên nhân

| Dấu hiệu | Giả thuyết | Bằng chứng cần tìm |
| --- | --- | --- |
| 5xx tăng chỉ ở canary B | Bug hoặc khác biệt config của B. | Trace, config diff, traffic split, deployment ID. |
| Cả A và B cùng lỗi sau DB migration | Schema/data change ảnh hưởng nhiều versions. | Migration run, schema version, active consumers. |
| Một region lỗi, region khác không | Target/DB/network/secret khu vực. | Region-scoped resource bindings, provider health. |
| Service healthy nhưng payment failures tăng | Upstream dependency hoặc live integration issue. | API contract, upstream SLI, response errors. |
| Test environment gọi production topic | Sai resource binding/identity/network policy. | IAM logs, provider resource IDs, policy decision. |

**Cạnh dependency không tự chứng minh nguyên nhân.** Cần tương quan thời gian và bằng chứng telemetry, tránh quy lỗi cho service chỉ vì có liên kết trong graph.

## 26. Rollback ứng dụng, rollback config và rollback data khác nhau

Một UI có nút “Rollback” phải giải thích chính xác **đối tượng nào được hoàn tác**:

| Loại rollback | Có thể làm gì? | Không tự giải quyết |
| --- | --- | --- |
| **Artifact rollback** | Chuyển workload về digest A. | Schema hoặc dữ liệu đã bị migration thay đổi. |
| **Config rollback** | Khôi phục config revision trước. | Credential đã rotate/revoke, dữ liệu đã ghi mới. |
| **Traffic rollback** | Giảm canary traffic, chuyển sang slot stable. | Lỗi ở shared DB, queue hoặc dependency. |
| **Dependency version rollback** | Đưa API/engine về bản hỗ trợ nếu provider cho phép. | Dữ liệu/contract tương thích, downtime và nguy cơ mất dữ liệu. |
| **Data restore** | Phục hồi snapshot/backup theo quy trình. | Giao dịch phát sinh sau snapshot, consumer đồng bộ và RPO/RTO. |

IDP có thể hỗ trợ workflow rollback, nhưng phải công bố **preconditions**, quyền và rủi ro cho mỗi loại. Với production, một nút chung lặng lẽ rollback cả database mà không kiểm tra dữ liệu/consumer là thiết kế nguy hiểm.

### “Đã rollback” cần bằng chứng observed

Release controller gửi lệnh chuyển về A không đủ; runtime phải xác nhận A phục vụ đúng target, config đúng phiên bản, error/latency chấp nhận được và dependencies tương thích. Ghi history theo event thay vì sửa mất dấu bản phát hành lỗi.

## 27. Drift và reconciliation giữa môi trường, artifact và resources

**Drift** là khác biệt giữa trạng thái được quản lý và trạng thái thực, hoặc giữa metadata/bindings và nguồn có thẩm quyền.

| Drift | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Release drift** | GitOps muốn B, runtime còn A sau thời hạn hội tụ. | Kiểm tra rollout/policy, reconcile có kiểm soát. |
| **Config drift** | Production dùng endpoint khác desired config. | So sánh version/hash, actor, policy và rollback nếu phù hợp. |
| **Resource drift** | IaC ghi DB X, provider đã chuyển hoặc DB mất. | Đối chiếu provider ID, state và backup; không tự tạo lại bừa. |
| **Binding drift** | Catalog ghi service dùng DB test nhưng IAM/runtime trỏ DB prod. | Ưu tiên điều tra an toàn, cô lập sai quyền và sửa mapping. |
| **Dependency contract drift** | Payment API contract đổi mà consumer chưa được kiểm tra. | Contract tests, rollout gates và version policy. |
| **Schema drift** | DB schema thực khác migration expectation. | Kiểm tra lịch migration, data integrity, plan khắc phục. |
| **Ownership drift** | Service chuyển team nhưng DB/secret policy chưa đổi. | Quy trình transfer, đối soát IAM và billing. |

### Reconcile như thế nào?

~~~mermaid
flowchart LR
    DES["Desired: GitOps / release / config"]
    ENV["Environment + resource inventory"]
    OBS["Observed: runtime / cloud / DB / IAM"]
    COMP["Compare scoped IDs, versions, timestamps"]
    DEC{"Có drift? Mức rủi ro?"}
    SAFE["Safe auto-reconcile / retry"]
    REVIEW["Review plan, approval, recovery"]
    REPORT["Update status, evidence, catalog"]
    DES --> COMP
    ENV --> COMP
    OBS --> COMP
    COMP --> DEC
    DEC -->|"Không"| REPORT
    DEC -->|"Có, an toàn và trong policy"| SAFE --> REPORT
    DEC -->|"Có, dữ liệu/quyền phá hủy"| REVIEW --> REPORT
~~~

Không tự sửa mọi sai lệch. Một controller có quyền admin có thể gây mất dữ liệu khi tự replace database hoặc xóa shared resource. **Reconciliation phải dựa trên risk tier, ownership, resource retention và rollback/restore plan**.

## 28. Event, snapshot và đối soát lịch sử

Một IDP thường nhận events từ CI, GitOps, runtime, cloud và policy engines. Events có thể **trùng, mất, đến muộn hoặc sai thứ tự**. Khi cập nhật relationship graph cần:

1. **Stable IDs và generation/version:** mỗi deployment/resource binding có phiên bản riêng.
2. **Event ID và source revision:** dedupe các event lặp.
3. **ObservedAt và ingestedAt:** phân biệt lúc nguồn đo với lúc IDP nhận.
4. **Ordering policy:** không cho event cũ ghi đè trạng thái mới cùng scope.
5. **Idempotent updates:** retry không tạo hai deployment records hoặc hai resource bindings.
6. **Periodic reconciliation:** so sánh inventory với provider để tìm sự kiện bị mất.
7. **Tombstones/retention:** giữ dấu vết resource bị xóa đủ theo policy mà không hiển thị như đang active.
8. **Source ownership:** nguồn nào quyết định từng field, không dùng timestamp mới nhất để thay authority.

### Ví dụ sự kiện trễ

Deployment B đã Ready vào 09:05. Webhook “A Ready” từ rollout cũ đến lúc 09:06. Nếu IDP dùng **last event received wins**, catalog sẽ báo phiên bản A dù runtime đã chạy B. Cần so sánh deployment generation, source event version và observed state, hoặc truy vấn trực tiếp source khi không chắc.

### Trạng thái “không biết” là hợp lệ

Nếu cloud API không truy cập được, đừng đánh dấu resource “deleted”. Nếu không có tracing thấy upstream, đừng xóa dependency. **Unknown/Stale** có giá trị hơn một nhãn xanh hoặc một graph thiếu cạnh giả.

## 29. Security và phân quyền khi tổng hợp relationship graph

Thông tin dependency có thể tiết lộ topology, account IDs, mạng nội bộ, identity roles, thông tin về nơi lưu dữ liệu hoặc chi tiết kiểm soát bảo mật. Catalog rộng quyền hơn provider gốc có thể trở thành nơi rò rỉ.

### Những quy tắc nên thực thi

- **Theo actor và scope:** user có quyền xem service/environment nào? Có được xem config/secret references hoặc incident liên quan không?
- **Least-privilege adapters:** integration account chỉ đọc metadata cần thiết.
- **Minimize sensitive values:** không lưu DB passwords, token, private keys, raw customer data trong catalog.
- **Source authorization:** link sang cloud/secret manager vẫn phải qua quyền của hệ thống nguồn; không cấp quyền chỉ vì user mở được catalog.
- **Tenant isolation:** cache keys và queries phân biệt team, environment, tenant, region.
- **Audit:** ai xem/cập nhật bindings và ai thực hiện thao tác deploy/bind/unbind/delete.
- **Policy at enforcement point:** IAM, runtime, cloud và deployment API; ẩn một nút trên portal chưa tạo ranh giới.
- **Incident data:** giới hạn chi tiết security incidents và bằng chứng kiểm toán theo quyền.

### Truy cập cross-environment cần được kiểm chứng âm tính

Một workload testing **phải bị từ chối** khi dùng identity của nó để truy cập production DB, prod topic hay prod secret (trừ trường hợp ngoại lệ được quản trị). Nên có negative tests trên canary/test-only targets để xác minh guardrails mà không cần thử trên dữ liệu khách hàng thật.

## 30. Quản lý vòng đời: xóa deployment không đồng nghĩa xóa dependency

Liên kết đúng giúp decommission an toàn. Khi một preview hết TTL, có thể xóa deployment, namespace, test database, DNS và identity riêng; nhưng một shared broker không được xóa nếu còn consumers.

### Quy trình thu hồi

1. Xác minh service/environment ID, owner, lease và quyền xóa.
2. Liệt kê deployment slots, resource bindings, consumer graph và retention policy.
3. Ngừng ingress, background jobs và quyền truy cập mới khi phù hợp.
4. Giữ bằng chứng test/incident cần thiết theo data retention riêng.
5. Gỡ bindings, revoke test identity/secret access và xóa dedicated resources theo dependency order.
6. Không xóa shared resources khi còn consumers hoặc thiếu thẩm quyền.
7. Query provider/runtime để xác nhận deletion; xử lý pending và partial failures.
8. Cập nhật tombstones, catalog, audit, quota và chi phí theo resource inventory đã kiểm chứng.

Một resource có thể mang **ownership=shared** hoặc **retained** theo policy, không phải “orphan”. Ngược lại, database vẫn chạy mà không còn environment/owner hợp lệ là tín hiệu drift cần điều tra.

### Xử lý race với release mới

Nếu environment đang bị xóa mà một deployment request mới đến, backend cần **generation/fencing** để tránh tái sử dụng ID cũ hoặc cấp resource lên môi trường đang bị thu hồi. Chỉ tạo incarnation mới sau khi đã đối soát hoặc theo quy tắc rõ.

## 31. Đo hiệu quả: release confidence và trải nghiệm developer

Mục tiêu sản phẩm không chỉ là “đã có graph” hay “catalog hiển thị số phiên bản”; nó là **giúp developer phát hành, chẩn đoán và thay đổi tài nguyên an toàn hơn**.

| Mục tiêu | Metric gợi ý | Điều cần xác định |
| --- | --- | --- |
| **Version traceability** | Tỷ lệ deployments có source revision, artifact digest, config revision và owner đầy đủ. | Phân nhóm theo service/environment/target. |
| **Dependency coverage** | Tỷ lệ service/deployment có bindings được xác minh tới các dependency quan trọng. | Không chỉ đếm edges bất kỳ. |
| **Mapping accuracy** | Tỷ lệ resource bindings khớp provider IDs và scope thật khi đối soát. | Thiếu/stale/false mapping đều quan trọng. |
| **Desired/observed convergence** | Thời gian từ deploy intent tới verified state. | Tách rollout đang diễn ra và drift bất thường. |
| **Cross-env isolation** | Số violation IAM/network/data được xác minh. | Bảo mật không được đánh đổi để tăng adoption. |
| **Release compatibility** | Tỷ lệ releases đạt schema/API/message contract checks. | Đo cả unknown/skipped checks và policy exceptions. |
| **Change failure rate** | Tỷ lệ changes gây lỗi yêu cầu remediation theo định nghĩa. | Phân loại change type, không ngầm suy từ số alerts. |
| **Incident triage speed** | Thời gian xác định bản, dependency và owner gây ảnh hưởng. | Đo nhiệm vụ thực, không chỉ page views. |
| **Rollback confidence** | Tỷ lệ rollback/recovery drills đạt tiêu chí. | App rollback khác data recovery; ghi riêng. |
| **Metadata freshness** | Tỷ lệ observations mới trong ngân sách độ mới. | Theo provider, không một TTL cho mọi loại. |
| **Environment cleanup correctness** | Tỷ lệ môi trường hết hạn được dọn đúng, không phá shared data. | Resource inventory + provider verification. |
| **Developer experience** | Task success, thời gian tìm thông tin, số lần cần hỗ trợ. | Kết hợp telemetry và phỏng vấn. |

### Ví dụ định nghĩa version completeness

Nếu có 200 active deployments và 184 bản ghi có **service ID, environment ID, observed artifact digest, config revision, source timestamp** hợp lệ, version completeness là:

\[
\text{Version completeness}
=\frac{184}{200}\times100\%=92\%
\]

Con số hoàn toàn minh họa. Một mức coverage cao **không chứng minh phiên bản đúng** nếu data source bị stale, mapping trùng hoặc runtime quan sát sai. Cần thêm accuracy/reconciliation và các phép thử theo tình huống.

### Đo DX bằng tác vụ thực

Giao cho developer nhiệm vụ: **“Xác định orders-api production region A đang chạy digest nào, database schema nào, payment API contract nào và owner của resource đó; sau đó đánh giá rollback về artifact A có an toàn không.”** Đo khả năng hoàn tất đúng, thời gian, số nguồn phải mở và liệu user có thấy Unknown/partial states hay không.

## 32. Lộ trình đưa capability vào IDP

Không cần xây một đồ thị đa đám mây hoàn chỉnh ngay ngày đầu. Có thể triển khai dần qua các cổng kết quả:

### Giai đoạn 1 — Xác định một hành trình người dùng

Ví dụ “Tìm version đang chạy ở preprod/prod và những database/queue cần kiểm chứng trước deploy”. Quan sát developer, SRE và application owner để xác định các trường thực sự giúp ra quyết định.

### Giai đoạn 2 — Chuẩn hóa identity và owner

Thống nhất serviceId, environmentId, deployment ID, artifact digest, resource IDs và owner team. Phân biệt logical environment với cluster/namespace. Xác định nguồn có thẩm quyền cho từng thuộc tính.

### Giai đoạn 3 — Bắt đầu bằng các binding quan trọng

Lấy thông tin deployment từ CI/CD/runtime; gắn database, queue, upstream services và workload identity theo environment. Tạo deep links chính xác scope; chưa cần tự thu thập mọi dependency qua telemetry.

### Giai đoạn 4 — Khai báo contract và tự phục vụ

Cung cấp release/environment manifest có version, policy/quota và dependency requirements. Thêm API yêu cầu deploy, response bất đồng bộ và trạng thái Ready dựa trên observed evidence.

### Giai đoạn 5 — Kiểm chứng bảo mật và compatibility

Chạy schema/API/message contract tests, negative cross-environment access tests, source freshness checks và partial-failure scenarios. Không để untrusted PR code chạy với quyền provisioner.

### Giai đoạn 6 — Mở rộng qua reconciler và trải nghiệm catalog

Theo dõi event, reconciling desired/observed state, resource drift, canary/regions, rollback history, incident links và lifecycle cleanup. Đo traceability, data accuracy, lead time và DX trước khi mở rộng provider/teams.

~~~mermaid
flowchart LR
    A["Identity + source-of-truth contracts"]
    B["Service / environment / artifact mapping"]
    C["Critical resource/dependency bindings"]
    D["Self-service deploy + compatibility gates"]
    E["Observed runtime + drift reconciliation"]
    F["Catalog UX + release history + metrics"]
    A --> B --> C --> D --> E --> F
    F -. "feedback / extend" .-> A
~~~

### Tiêu chí nghiệm thu pilot

- Developer tìm được phiên bản **desired và observed** của một service trong ít nhất hai môi trường.
- Mỗi deployment thử nghiệm có artifact digest, config revision và owner rõ.
- Có links đến database/queue/upstream quan trọng với provider IDs, scopes và quyền đúng.
- Trường hợp schema không tương thích bị phát hiện hoặc bị chặn theo policy.
- Cross-environment test workload không được tự truy cập production resources.
- Khi một rollout lỗi, UI không hiển thị Ready giả hoặc xóa mất release history.
- Mọi thông tin tổng hợp có source, timestamp/freshness và kênh hỗ trợ.

## 33. Những sai lầm thường gặp

| Anti-pattern | Vì sao sai | Cách thiết kế phù hợp |
| --- | --- | --- |
| **Một environment có đúng một version string.** | Không biểu diễn canary, multi-region hay config revisions. | Service/environment/target/deployment/artifact relationships. |
| **Tag v2.4.1 được xem như digest bất biến.** | Tag có thể thay đổi nếu policy cho phép. | Pin digest, lưu build provenance và observed artifact. |
| **CI success đồng nghĩa deployment ready.** | Runtime có thể lỗi hoặc chưa rollout đủ. | Phân biệt accepted/applied/observed verified. |
| **Desired state được coi là runtime state.** | GitOps chưa hội tụ hoặc có drift. | Hiển thị desired vs observed và timestamp. |
| **Dependency chỉ lưu tên DB.** | Trùng tên theo account/region, khó phân quyền/xóa. | Provider ID, scope, owner, binding role. |
| **Tự xóa shared resource khi một service hết hạn.** | Phá những consumers khác. | Graph ownership/consumer và lifecycle policy. |
| **Graph telemetry được xem là tuyệt đối đầy đủ.** | Scheduled/rarely used dependencies bị bỏ sót. | Kết hợp declared, provisioned và observed với provenance. |
| **Rollback image được hiểu là rollback DB.** | Breaking migration có thể đã đổi dữ liệu. | Compatibility matrix và recovery plan riêng. |
| **Chỉ xem version API mà bỏ qua message schema.** | Queues có messages cũ, consumers bất đồng bộ. | Contract registry, versioned events, compatibility tests. |
| **Testing trỏ production DB do config sai.** | Rủi ro dữ liệu và side effects thật. | Enforced IAM/network/data boundaries, negative tests. |
| **Catalog tự sửa health và version hiện tại.** | Nguồn sự thật cạnh tranh với runtime. | Read-only projection có provenance/deep links. |
| **Không ghi config/secret references khi deploy.** | Không biết cùng artifact vì sao hành vi khác. | Config revision, secret metadata (không plaintext), audit. |
| **Tối ưu dashboard trước identity.** | Links trỏ nhầm service/environment. | Stable IDs, source authority và mapping validation trước. |
| **Last event received wins.** | Event cũ đến muộn ghi đè bản mới. | Generation, source revisions và reconciliation. |
| **Chỉ đo số cạnh trong graph.** | Graph lớn nhưng sai, cũ và không giúp quyết định. | Critical coverage, accuracy, freshness, DX task success. |
| **Mọi lỗi dependency đều quy cho platform.** | Ownership và domain boundaries bị mờ. | Resource/application/contract owners và support paths rõ. |

## 34. Bài tập tình huống: release orders-api qua ba môi trường

Một doanh nghiệp có **sáu nhóm backend**. Orders-api sử dụng PostgreSQL, queue orders-events, payment-api và inventory-api. Hệ thống chạy ở **testing**, **preproduction** và **production**; production có hai region. CI/CD tạo image tag v2.4.1 nhưng không ghi digest vào metadata. Các nhóm lưu cấu hình bằng nhiều file YAML, còn service catalog chỉ ghi “orders-api production = v2.4.1”.

Những sự kiện vừa xảy ra:

- Build pipeline của tag v2.4.1 được chạy lại sau khi dependency thay đổi, tạo artifact digest khác.
- GitOps preprod khai báo B, nhưng runtime vẫn chạy A do readiness fail.
- Production region A đang canary B ở 10% traffic, region B vẫn 100% A.
- Một migration đã đổi schema PostgreSQL lên phiên bản 19; orders-worker A chưa tương thích với thay đổi phá hủy.
- Payment API sandbox ở preprod có contract v2, còn production live tích hợp v3.
- Một queue dùng chung bị đề xuất xóa khi test environment hết TTL dù còn consumer khác.
- Mã PR từ fork có thể chạy trong CI job đang giữ quyền deployment production.
- On-call không biết bản nào đang chạy khi số lỗi tăng; người dùng chỉ nhìn thấy một version string.

### Yêu cầu

1. **Mô hình:** vẽ quan hệ service, environment class/instance, execution target, artifact, release, deployment, config, resources và dependencies.
2. **Identity:** chọn stable IDs cho service/environment/deployment/resource và xác định source của các IDs.
3. **Artifact:** sửa luồng build/release để lưu source revision, build run, digest và provenance; giải thích vì sao tag không đủ.
4. **Desired/observed:** biểu diễn rõ preprod mong muốn B nhưng runtime còn A; không báo deploy thành công giả.
5. **Canary/multi-region:** mô tả artifact và traffic split theo target; tại sao không thể chỉ hiển thị “production v2.4.1”?
6. **Dependency binding:** lập inventory với DB, queue, payment-api, inventory-api; gắn source, owner, scope, shared/dedicated và quyền.
7. **DB migration:** xây compatibility matrix cho orders-api A/B, orders-worker A/B và schema 18/19; thiết kế expand-and-contract.
8. **External API:** kiểm chứng v2 sandbox/v3 live và tránh việc preprod gọi payment live ngoài policy.
9. **Release gates:** đề xuất các kiểm tra artifact, schema/API/message contracts, IAM/network, config và runtime.
10. **Rollback:** nếu canary B lỗi, có thể giảm traffic về A ngay không? Điều kiện gì liên quan DB migration và messages đang tồn?
11. **Security:** sửa CI workflow cho fork PR để mã chưa tin cậy không có privileged deploy tokens.
12. **Lifecycle:** khi testing hết TTL, controller được xóa resource nào, resource nào chỉ được gỡ binding và vì sao?
13. **Catalog:** phác thảo view cho testing/preprod/prod với observed versions và source/time.
14. **Metrics:** chọn traceability, dependency mapping accuracy, compatibility coverage, convergence time, cross-env violations và DX task success.

### Một hướng giải đáp

Hãy định nghĩa **release record bất biến theo artifact digest**, một environment registry cho logical IDs, một deployment view theo target và một resource binding registry có scope/ownership. Preprod phải hiển thị desired B/observed A; production phải hiện stable A và canary B theo region. Schema migration cần giữ compatibility trong giai đoạn cả A và B chạy; không coi rollback image là dữ liệu được khôi phục. Payment integrations phải bind theo sandbox/live policy và workload identity riêng. Shared queue không thể bị xóa khi một consumer ngừng. Catalog dẫn đến CI, runtime, migration, IAM và monitoring sources thay vì tự sở hữu những trạng thái đó.

**Không có một topology đúng cho mọi tổ chức**, nhưng một lời giải đúng phải làm rõ **danh tính, nghĩa phiên bản, quan hệ dependency, nguồn dữ liệu, quyền, điều kiện sẵn sàng và đường khôi phục**.

## 35. Checklist thực hành

### Danh tính và phiên bản

- [ ] Phân biệt environment class, instance, target, deployment, release và artifact.
- [ ] Có stable serviceId/environmentId/deploymentId/resourceId.
- [ ] Mỗi release có source revision, build run và artifact digest truy vết được.
- [ ] Desired vs observed versions được lưu/hiển thị theo target và thời điểm.
- [ ] Config revisions và secret references được liên kết mà không lưu plaintext credentials.

### Dependency và dữ liệu

- [ ] Resource binding có role, owner, provider/account/region/tenant, scope và lifecycle.
- [ ] Phân biệt dedicated, shared, externally-managed và retained resources.
- [ ] Có API/message contract versions và DB schema/migration versions khi phù hợp.
- [ ] Có compatibility checks trước những thay đổi có nguy cơ phá consumers.
- [ ] Có cơ chế phát hiện dependencies khai báo, cấp phát và quan sát khác nhau.

### Bảo vệ và vận hành

- [ ] Cưỡng chế IAM/network/data environment boundaries ở backend/provider.
- [ ] Untrusted PR code không có provisioning/admin credentials.
- [ ] Release gates, rollback và data recovery có owner/điều kiện rõ ràng.
- [ ] Catalog hiển thị nguồn, timestamps, freshness và deep links.
- [ ] Xử lý webhook trùng/mất/sai thứ tự và reconciliation.
- [ ] Cleanup kiểm tra graph ownership, shared consumers và retention trước xóa.
- [ ] Có runbooks, support owners và các chỉ số đo giá trị thực cho developer.

## 36. Ghi nhớ

- **Environment là ngữ cảnh logic, artifact là nội dung build, deployment là lần triển khai vào một target**. Đừng gộp tất cả vào “version của môi trường”.
- **Một service có thể chạy nhiều versions trong cùng environment**, nhất là canary, blue-green hoặc multi-region rollout.
- **Dùng artifact digest và provenance** để xác định chính xác code chạy; tags và tên release chỉ là thông tin bổ trợ nếu không có chính sách immutability.
- **Desired, applied và observed là các trạng thái khác nhau**. Chỉ xác nhận Ready khi kết quả thực được kiểm chứng theo hợp đồng.
- **Resource binding phải có scope, owner, role và lifecycle**, đặc biệt để phân biệt dedicated với shared resources.
- **Dependency có nhiều kiểu phiên bản**: API contract, message schema, database schema, managed engine, config/secret reference; không thể suy tính tương thích chỉ từ version string.
- **Rollback image không hoàn tác database hoặc events đã phát**. Phải quản lý compatibility và dữ liệu qua những đợt phát hành xen kẽ.
- **Service catalog là điểm khám phá và liên kết** với Git/CI, runtime, providers, policy engine và monitoring; không nên tạo nguồn trạng thái cạnh tranh.
- **Security guardrails và negative tests** giúp ngăn testing/preprod truy cập dữ liệu, queue, tokens hoặc live external services của production.
- **IDP thành công khi developer tự chủ và ra quyết định tốt hơn**, được đo qua traceability, dependency accuracy, convergence, reliability, change safety và thời gian tìm thông tin.

**Câu hỏi tự ôn tập:** Khi orders-api production đang rollout canary B ở một region trong khi region còn lại chạy A, cả hai cùng truy cập PostgreSQL đã migrate schema mới và payment API production có version riêng, hãy mô tả **tối thiểu những entity IDs, artifact/config/schema/API versions, resource bindings, desired/observed states, policy checks, source links và rollback constraints** mà IDP cần thể hiện để developer biết chính xác điều gì đang chạy và có thể hành động an toàn.
