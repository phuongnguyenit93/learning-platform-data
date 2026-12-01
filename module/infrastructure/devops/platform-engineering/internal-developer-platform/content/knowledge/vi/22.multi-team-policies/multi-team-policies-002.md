# Tách tài nguyên, dữ liệu và quyền giữa các nhóm

## 1. Vì sao cần ranh giới đa nhóm trong IDP?

Internal Developer Platform (IDP) thường phục vụ nhiều đội phát triển trên cùng một hệ thống hạ tầng. Các nhóm có thể dùng chung Kubernetes cluster, cloud account, database platform, message broker, service catalog, CI/CD và nền tảng observability. Dùng chung năng lực giúp giảm chi phí và tránh mỗi nhóm tự vận hành một bộ công cụ riêng, nhưng cũng tạo ra nguy cơ một nhóm vô tình hoặc cố ý tác động tới tài nguyên, dữ liệu và quyền của nhóm khác.

Ví dụ, một developer có quyền chỉnh sửa namespace của đội mình nhưng lại có thể đọc secret của namespace khác; một job test ghi nhầm vào database production của nhóm bên cạnh; một workload tiêu thụ hết quota CPU của cluster; hoặc một pipeline dùng credential chung để triển khai nhiều dịch vụ. Những sự cố này thường bắt nguồn từ ranh giới ownership và quyền không được xác định rõ.

Chính sách đa nhóm xác định ai sở hữu tài nguyên, dữ liệu nào thuộc phạm vi nào, nhóm nào được phép thực hiện hành động gì và cách chia sẻ dependency giữa các nhóm. IDP cần biến những quy tắc này thành mô hình tenancy, template, policy, quota và workflow nhất quán.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, mục tiêu là để mỗi nhóm có thể tự phục vụ trong phạm vi được giao, hiểu rõ tài nguyên mình sở hữu và cộng tác với nhóm khác qua các quan hệ được phê duyệt. Ranh giới phải được thực thi ở lớp có thẩm quyền, có thể quan sát và có quy trình xử lý ngoại lệ.

## 2. Phân biệt organization, team, project, service và environment

Một mô hình đa nhóm cần phân biệt các khái niệm thường bị dùng lẫn nhau:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Organization | Ranh giới quản trị cấp cao nhất, gồm nhiều nhóm và chính sách chung | Công ty hoặc đơn vị kỹ thuật |
| Team | Nhóm người chịu trách nhiệm cho một miền sản phẩm hoặc tập hợp dịch vụ | `team-commerce`, `team-logistics` |
| Project | Phạm vi công việc hoặc sản phẩm được cấp ngân sách, tài nguyên và quyền | `commerce-checkout` |
| Service | Thành phần phần mềm có owner, vòng đời và giao diện vận hành | `order-status-api` |
| Environment | Phạm vi triển khai phục vụ một giai đoạn hoặc mục đích | `development`, `staging`, `production` |
| Resource | Tài nguyên hạ tầng hoặc dịch vụ mà workload sử dụng | Database, queue, bucket, cluster, secret |

Một team có thể sở hữu nhiều project; một project có thể chứa nhiều service; một service có thể có nhiều deployment ở các environment. Resource có thể thuộc trực tiếp một service, project, team hoặc được cung cấp như shared service. Mô hình này cần được phản ánh trong service catalog và hệ thống authorization.

Không nên dùng tên namespace hoặc tên repository làm bằng chứng duy nhất về ownership. Tên có thể thay đổi, trùng lặp hoặc được tạo bởi người không có thẩm quyền. IDP cần có định danh ổn định và quan hệ owner được quản lý từ nguồn có thẩm quyền.

## 3. Xác định isolation boundary theo rủi ro

Không có một mức cô lập duy nhất phù hợp cho mọi loại tài nguyên. Ranh giới cần dựa trên data classification, threat model, yêu cầu tuân thủ, mức độ quan trọng và khả năng vận hành.

### 3.1. Các mức cô lập tài nguyên

| Mức cô lập | Cách triển khai | Phù hợp khi | Giới hạn cần hiểu |
|---|---|---|---|
| Logical boundary | Prefix, label, namespace hoặc project metadata | Tổ chức tài nguyên và lọc hiển thị | Không tự tạo ranh giới bảo mật nếu IAM không thực thi |
| Namespace/tenant boundary | Kubernetes namespace, database schema, bucket prefix có policy | Nhóm có mức tin cậy tương đương và workload được kiểm soát | Một số quyền cấp cluster/account vẫn có thể vượt qua boundary |
| Dedicated resource | Database, queue, bucket hoặc runtime riêng cho team/project | Cần giảm ảnh hưởng chéo và tách quyền rõ hơn | Tăng chi phí, vận hành và số lượng tài nguyên |
| Account/project/subscription riêng | Cloud account, project hoặc subscription riêng | Cần tách IAM, quota, billing, network và audit | Vẫn cần quản lý quyền organization-level và shared control plane |
| Dedicated cluster/network/security domain | Cluster, VPC/VNet hoặc security domain riêng | Dữ liệu nhạy cảm, workload có mức tin cậy khác biệt hoặc yêu cầu tuân thủ cao | Tăng độ phức tạp vận hành và chi phí nền tảng |

Kubernetes namespace hữu ích để tổ chức workload và áp dụng RBAC, quota, network policy; nó không phải ranh giới bảo mật tuyệt đối trước cluster administrator hoặc cấu hình node/CSI sai. Database schema riêng giúp tách logic, nhưng nếu tất cả ứng dụng dùng chung credential quản trị thì boundary gần như mất tác dụng. Mỗi lớp cần được đánh giá cùng quyền thực tế.

### 3.2. Tách theo team và theo environment

Team boundary trả lời ai sở hữu workload và resource. Environment boundary trả lời workload đang chạy ở giai đoạn nào và có thể truy cập dữ liệu nào. Hai chiều này cần được kết hợp.

Ví dụ, `team-commerce` có thể có namespace development, staging và production. Developer có quyền rộng hơn ở development nhưng chỉ một nhóm deployer được phép thay đổi production. Database production phải có identity và policy riêng; việc thuộc cùng team không tự động cấp quyền đọc dữ liệu production cho mọi thành viên.

## 4. Mô hình ownership và trách nhiệm tài nguyên

Mỗi tài nguyên cần có owner rõ ràng để biết ai chịu trách nhiệm về cấu hình, chi phí, dữ liệu, vận hành và quyết định thu hồi.

Một resource record nên liên kết tối thiểu:

- Resource ID và loại tài nguyên.
- Organization, team và project sở hữu.
- Service hoặc workload consumer nếu có.
- Environment và region.
- Data classification và criticality.
- Technical owner và business/data owner khi cần.
- Cost center hoặc billing attribution.
- Lifecycle state, thời hạn và chính sách cleanup.
- Các consumer hoặc team được phép chia sẻ.

Ví dụ metadata khái niệm:

```yaml
resource:
  id: database:orders-production
  type: managed-database
  organization: engineering
  team: team-commerce
  project: commerce-checkout
  service: order-status-api
  environment: production
  dataClassification: confidential
  technicalOwner: team-commerce
  dataOwner: commerce-domain-owner
  costCenter: CC-204
  lifecycle: active
  sharing:
    - consumer: service:shipment-service
      team: team-logistics
      access: read
      approvalRef: access-request-482
```

Đây là cấu trúc minh họa, không phải schema chuẩn. IDP cần xác định nguồn dữ liệu có thẩm quyền, cách cập nhật owner và cách xử lý resource không còn owner. Không nên cho phép người gửi request tự khai một team owner bất kỳ mà backend không xác minh.

### 4.1. Owner của resource và owner của dữ liệu

Technical owner vận hành database hoặc storage; data owner quyết định mục đích sử dụng, phân loại, retention và quyền chia sẻ dữ liệu. Hai vai trò có thể thuộc cùng nhóm nhưng không phải lúc nào cũng vậy.

Một đội nền tảng có thể quản lý database service nhưng không có quyền tự quyết định ai được đọc dữ liệu nghiệp vụ bên trong. IDP cần giữ riêng trách nhiệm vận hành hạ tầng và trách nhiệm quản trị dữ liệu.

## 5. Tách tài nguyên compute và storage

Compute và storage là lớp dễ phát sinh ảnh hưởng chéo khi nhiều nhóm dùng chung cluster hoặc cloud account.

### 5.1. Compute isolation

Trong Kubernetes, IDP có thể tạo namespace theo project hoặc service, gắn RBAC, ResourceQuota, LimitRange và NetworkPolicy. Node pool có thể được phân loại theo workload hoặc mức độ tin cậy. Với workload cần cô lập mạnh, có thể dùng cluster hoặc account riêng.

Các kiểm soát nên xem xét:

- Namespace hoặc project được tạo từ catalog với owner và environment rõ.
- ResourceQuota giới hạn tổng CPU, memory, pod, storage và object theo nhóm.
- LimitRange đặt giá trị mặc định và giới hạn mỗi container.
- RBAC giới hạn ai có thể tạo, sửa, xóa workload và secret trong namespace.
- Admission policy chặn privileged container, host namespace hoặc cấu hình không được phép.
- Node selector, taint/toleration hoặc dedicated node pool khi workload cần phân vùng.
- Autoscaling và capacity planning tránh một nhóm làm cạn tài nguyên chung.

Quota cần được thiết kế cùng capacity. Nếu tổng quota được cấp vượt xa tài nguyên thực có, quota chỉ tạo cảm giác an toàn. Nền tảng cần theo dõi mức sử dụng, headroom và chính sách ưu tiên khi cluster thiếu capacity.

### 5.2. Storage isolation

Persistent volume, object storage và backup cần được gắn với owner, environment và policy truy cập. Không nên để nhiều nhóm dùng chung một bucket hoặc volume với quyền ghi rộng chỉ vì tiện cấu hình.

Với object storage, có thể dùng bucket riêng theo team/project hoặc prefix có IAM policy giới hạn. Bucket riêng thường giúp tách lifecycle, encryption, audit và retention rõ hơn; prefix chỉ đủ khi policy thực thi đúng và không có quyền bucket-level vượt phạm vi.

Với persistent volume, cần kiểm tra quyền mount, access mode, snapshot, backup và khả năng một workload mount volume của nhóm khác. Snapshot và backup cũng phải giữ nguyên phân loại dữ liệu và quyền truy cập.

## 6. Tách dữ liệu giữa các nhóm

Data isolation phải bảo vệ cả dữ liệu lưu trữ, dữ liệu truyền đi, bản sao, backup, cache và telemetry. Tách namespace ứng dụng nhưng dùng chung một database credential có quyền đọc mọi schema không tạo ra bảo vệ thực chất.

### 6.1. Chọn mô hình database phù hợp

| Mô hình | Cách tách | Ưu điểm | Rủi ro/chi phí |
|---|---|---|---|
| Instance riêng | Mỗi team/project có database instance riêng | Boundary, backup và capacity rõ | Chi phí và vận hành cao hơn |
| Database riêng trên cùng instance | Mỗi team có database riêng và credential riêng | Tách quyền ở mức database, dùng chung compute | Một số tài nguyên instance vẫn dùng chung |
| Schema riêng | Mỗi team/service có schema riêng | Nhẹ và dễ quản lý trong hệ thống nhỏ | Cần kiểm soát quyền schema, migration và connection role |
| Row-level/tenant isolation | Dùng chung bảng nhưng mọi truy vấn được giới hạn theo tenant key | Hiệu quả tài nguyên và thuận tiện cho SaaS | Lỗi query hoặc policy có thể làm lộ dữ liệu chéo tenant |

Chọn mô hình theo mức nhạy cảm và khả năng thực thi policy. Với dữ liệu confidential hoặc yêu cầu tách biệt cao, database riêng hoặc account riêng có thể phù hợp. Row-level security chỉ nên dùng khi mọi đường truy cập đều áp dụng tenant context đúng, kể cả job nền, admin tool, export và báo cáo.

### 6.2. Tenant context và chống truy cập chéo

Nếu nhiều team dùng chung database theo tenant key, ứng dụng cần lấy tenant context từ identity đã xác thực và truyền qua các lớp truy vấn. Không tin `tenant_id` do client tự gửi mà chưa kiểm tra quyền. Query cần được giới hạn ở server-side; background job và consumer cũng phải mang context tương ứng.

Các kiểm thử nên có trường hợp cố tình truy cập record của tenant khác, thiếu tenant context, thay đổi tenant ID và chạy job không có owner. Cần audit truy cập đặc quyền để phát hiện bypass row-level policy.

### 6.3. Encryption và key ownership

Mã hóa at rest và in transit là baseline, nhưng key policy cũng ảnh hưởng mức cô lập. Với dữ liệu nhạy cảm, có thể dùng key riêng theo project/team hoặc data domain, giới hạn ai được decrypt và audit việc sử dụng key.

Không nên coi việc bật encryption mặc định là đủ nếu mọi team có thể dùng cùng một key quản trị hoặc có quyền decrypt không giới hạn. Key rotation, backup, restore và disaster recovery phải được thiết kế cùng data owner.

### 6.4. Backup, restore và dữ liệu phi production

Backup của một team cần có quyền và retention phù hợp với dữ liệu nguồn. Quy trình restore phải xác định destination owner và tránh phục hồi dữ liệu production vào môi trường development khi chưa được xử lý theo chính sách.

Khi cần dữ liệu kiểm thử, ưu tiên synthetic data hoặc bản sao đã masking/de-identification theo quy trình. Không dùng quyền sở hữu cùng team làm lý do mặc định để sao chép dữ liệu production sang mọi môi trường.

## 7. Tách danh tính và quyền giữa các nhóm

Authorization cần xác định subject, action, resource và context. Vai trò team có thể là một thuộc tính, nhưng không nên là quyền truy cập vô hạn tới mọi tài nguyên của team khác.

### 7.1. RBAC theo team và project

Các vai trò thường gặp:

| Vai trò | Quyền điển hình | Giới hạn |
|---|---|---|
| Team developer | Tạo và cập nhật workload trong project được giao | Không tự cấp quyền production hoặc thay đổi IAM cấp tổ chức |
| Service owner | Quản lý metadata, deployment và dependency của service | Không mặc nhiên có quyền đọc mọi dữ liệu nghiệp vụ |
| Team operator | Xem trạng thái, xử lý vận hành trong phạm vi team | Thao tác phá hủy hoặc đặc quyền cần policy riêng |
| Data steward/owner | Phê duyệt mục đích và quyền truy cập dữ liệu | Không nhất thiết có quyền quản trị hạ tầng |
| Platform operator | Vận hành control plane và shared services | Truy cập dữ liệu tenant cần được giới hạn và audit |
| Security administrator | Quản lý policy và trust boundary | Quyền break-glass phải có kiểm soát độc lập |

Role cần được gán theo group/identity provider và có vòng đời khi thành viên chuyển team hoặc rời tổ chức. Không nên giữ quyền cũ chỉ vì tài khoản vẫn tồn tại.

### 7.2. ABAC theo thuộc tính

ABAC bổ sung điều kiện theo resource và context. Ví dụ, một developer có thể đọc log của service thuộc team mình nếu log được phân loại internal; để đọc trace có payload confidential cần role cao hơn hoặc approval; để deploy production cần là deployer của service, artifact đã qua kiểm tra và approval còn hiệu lực.

Một policy decision có thể xem xét:

- Subject team và role.
- Resource owner, project và data classification.
- Action được yêu cầu.
- Environment và region.
- Trạng thái approval hoặc exception.
- Thời gian, incident mode và risk level.

Kết hợp RBAC và ABAC giúp quyền vừa dễ quản lý theo nhóm vừa đủ chi tiết theo tài nguyên.

## 8. Tách workload identity và credential

Mỗi service hoặc workload nên có identity riêng theo team và environment. Không dùng chung một service account hoặc cloud key cho nhiều nhóm vì khi credential bị lộ sẽ khó xác định phạm vi ảnh hưởng và thu hồi đúng consumer.

Các nguyên tắc:

- Human identity, pipeline identity và workload identity tách biệt.
- Workload identity gắn với service, team, project và environment.
- Ưu tiên OIDC federation, IAM authentication hoặc credential ngắn hạn khi resource server hỗ trợ.
- Secret tĩnh phải có owner, scope, rotation và quy trình revoke.
- Không commit secret vào repository hoặc đưa credential vào image.
- Role chỉ cấp quyền tới resource cần thiết, không cấp wildcard toàn account.
- Credential của development không được dùng để truy cập production.
- Thu hồi identity và binding khi service retire hoặc chuyển owner.

Một team có thể quản lý nhiều service, nhưng mỗi workload vẫn nên có identity riêng để audit và cấp quyền theo dependency. Nếu một service cần đọc resource do team khác sở hữu, quyền đó phải đi qua workflow chia sẻ được phê duyệt.

## 9. Network isolation và giao tiếp liên nhóm

Network boundary giảm khả năng một workload truy cập tài nguyên không liên quan. Trong môi trường dùng chung, cần phân biệt ingress vào service, egress tới dependency và traffic quản trị.

Các kiểm soát có thể gồm:

- NetworkPolicy theo namespace, label và workload identity khi nền tảng hỗ trợ.
- Security group, firewall rule hoặc subnet boundary theo project/environment.
- Private endpoint cho database, storage và shared service.
- Egress allowlist hoặc proxy cho outbound tới Internet.
- Service discovery qua tên dịch vụ và registry được quản lý.
- TLS/mTLS và authorization ở service-to-service boundary.
- Tách network quản trị khỏi traffic ứng dụng.

Không nên dựa vào IP allowlist đơn lẻ để xác định team owner nếu workload có thể bị reschedule hoặc địa chỉ thay đổi. Kết hợp network location với workload identity và policy ở resource server sẽ tạo quyết định chắc chắn hơn.

## 10. Chia sẻ shared services giữa các nhóm

Không phải mọi resource đều cần được nhân bản cho từng team. Logging, metrics, artifact registry, identity provider, service catalog hoặc message platform có thể là shared service. Tuy nhiên, shared service cần multi-tenant isolation ở tầng dữ liệu và quyền.

Một shared service nên công bố:

- Provider owner và nhóm hỗ trợ.
- Các consumer được hỗ trợ và cách đăng ký.
- API, contract, version và compatibility policy.
- Mức dịch vụ, quota, giới hạn và chi phí.
- Cách phân vùng dữ liệu, credential và access policy.
- Quy trình cấp quyền, thu hồi và deprecation.
- Cách audit hoạt động theo tenant/team.

Ví dụ, một message broker dùng chung có thể cung cấp namespace/topic riêng theo team, credential riêng cho producer và consumer, quota theo project và policy publish/consume theo topic. Việc một nhóm có quyền tạo topic không có nghĩa họ được subscribe vào topic của nhóm khác.

Shared service owner chịu trách nhiệm vận hành provider; consumer owner chịu trách nhiệm về cách sử dụng và dữ liệu mình gửi; data owner quyết định việc chia sẻ dữ liệu nếu có thông tin nghiệp vụ nhạy cảm.

## 11. Cơ chế chia sẻ và truy cập chéo team

Một số tình huống nghiệp vụ cần team này đọc hoặc ghi resource của team khác. Không nên xử lý bằng cách thêm người dùng vào nhóm quản trị chung. Hãy mô hình hóa chia sẻ như một quan hệ có scope.

Một access request nên xác định:

1. Requester và team của requester.
2. Resource owner và team sở hữu.
3. Resource, environment và dữ liệu liên quan.
4. Action cụ thể: read, publish, consume, write hoặc administer.
5. Mục đích nghiệp vụ và thời hạn cần truy cập.
6. Data classification và rủi ro.
7. Approver có thẩm quyền.
8. Cách cấp quyền, audit và thu hồi.

Ví dụ, `team-logistics` cần đọc một tập thuộc tính trạng thái đơn hàng từ `orders-production`. Có thể cung cấp API contract chỉ trả các trường cần thiết thay vì cấp quyền đọc trực tiếp toàn bộ database. Nếu buộc phải cấp database access, hãy tạo role read-only, giới hạn schema/view, identity riêng và expiry.

Quyền chia sẻ nên mặc định có thời hạn hoặc được review định kỳ. Khi owner, mục đích hoặc data classification thay đổi, relationship cần được đánh giá lại.

## 12. Quota, capacity và công bằng sử dụng tài nguyên

Một nhóm có thể không truy cập dữ liệu của nhóm khác nhưng vẫn gây ảnh hưởng bằng cách tiêu thụ hết CPU, memory, storage, API rate hoặc build capacity. Đây là noisy neighbor problem.

IDP cần cung cấp quota và theo dõi sử dụng theo team/project:

- CPU, memory, pod, node pool và GPU.
- Persistent storage, object storage và snapshot.
- Database connection, storage size và throughput.
- Message topic, partition, throughput và retention.
- API request rate, concurrency và operation count.
- CI runner minutes, build concurrency và artifact storage.
- Telemetry ingest, cardinality và retention.

Quota nên đi cùng resource profile và capacity planning. Có thể có quota mặc định, quota mở rộng theo yêu cầu và ưu tiên theo criticality. Khi vượt quota, hệ thống cần giải thích lý do, mức sử dụng hiện tại và cách yêu cầu tăng hạn mức.

Không nên tăng quota chỉ vì request được gửi bởi team lớn. Việc mở rộng cần dựa trên nhu cầu, capacity, chi phí và ảnh hưởng tới các consumer khác.

## 13. Chi phí và chargeback/showback theo team

Tách tài nguyên và quyền sẽ khó vận hành nếu không biết nhóm nào tạo ra chi phí. IDP có thể gắn cost allocation metadata vào resource và hiển thị showback để nhóm hiểu mức sử dụng.

Các nguyên tắc:

- Mỗi resource có team/project/cost center hợp lệ.
- Chi phí shared service được phân bổ theo usage hoặc quy tắc công bố.
- Resource không có owner được đưa vào hàng đợi xử lý, không âm thầm gán cho team khác.
- Chi phí idle, snapshot, log retention và egress được thể hiện nếu đo được.
- Team có thể xem xu hướng và giới hạn ngân sách của phạm vi mình sở hữu.
- Thay đổi ownership cần cập nhật cost attribution từ thời điểm hiệu lực.

Showback giúp minh bạch chi phí; chargeback là bước phân bổ chi phí thực tế theo chính sách tài chính. Không nên dùng một công thức chia đều nếu mức sử dụng giữa các team khác nhau đáng kể.

## 14. Quy trình cấp phát và kiểm soát đa nhóm trong IDP

Một workflow tạo resource có thể thực hiện các bước:

1. Developer chọn project và loại resource trong catalog.
2. IDP xác định team owner từ identity và project registry.
3. Người dùng khai báo environment, data classification, capacity profile và dependency.
4. Policy engine kiểm tra quyền, region, quota, network và yêu cầu bảo vệ dữ liệu.
5. Nếu cần chia sẻ chéo team hoặc ngoại lệ, workflow thu thập approval.
6. Provisioner tạo resource với tag, identity, network và policy tương ứng.
7. Resource được đăng ký vào catalog cùng owner, cost center và lifecycle.
8. Reconciliation phát hiện drift; audit ghi lại thay đổi và access decision.

```mermaid
flowchart TD
    U[Developer selects project/resource] --> I[Resolve team and project ownership]
    I --> P[Policy: identity, data class, region, quota]
    P --> D{Decision}
    D -->|Deny| X[Explain and stop]
    D -->|Approval required| A[Owner/data owner approval]
    A -->|Rejected| X
    A -->|Approved| V[Provision with scoped identity]
    D -->|Allow| V
    V --> R[Apply network, encryption and resource policy]
    R --> C[Register owner, cost and lifecycle in catalog]
    C --> M[Audit and continuous reconciliation]
```

Portal có thể giúp người dùng chọn project và profile hợp lệ, nhưng backend và control plane vẫn phải thực thi policy. Không tin `team`, `owner` hoặc `approved` do client tự khai mà chưa xác minh từ nguồn có thẩm quyền.

## 15. Quản lý vòng đời thành viên và quyền nhóm

Ranh giới đa nhóm thay đổi khi nhân sự chuyển team, project kết thúc, service được chuyển giao hoặc nhà thầu hết thời hạn. Quyền cần được cập nhật cùng các sự kiện này.

Một quy trình joiner-mover-leaver nên bao gồm:

- Khi thành viên gia nhập team, cấp role mặc định theo nhiệm vụ và project được giao.
- Khi chuyển team, đánh giá và thu hồi quyền cũ trước khi cấp quyền mới theo chính sách.
- Khi rời tổ chức, vô hiệu hóa human identity và session, thu hồi token và quyền còn hiệu lực.
- Khi service đổi owner, cập nhật catalog, on-call, resource binding và cost attribution.
- Khi project kết thúc, đánh giá resource, data retention, backup, shared dependency và identity trước khi xóa.

Không nên giả định xóa user khỏi một group sẽ thu hồi ngay mọi credential đã phát hành hoặc mọi session đang hoạt động. Cần xác định thời gian hiệu lực, token TTL, cache và cơ chế revocation ở từng hệ thống.

## 16. Drift, audit và điều tra truy cập chéo

Resource có thể bị sửa trực tiếp qua cloud console, Kubernetes API hoặc công cụ quản trị. Một policy đúng lúc provisioning vẫn có thể bị phá vỡ sau đó.

IDP nên kết hợp:

- **Preventive controls:** IAM, admission policy, network policy và API authorization.
- **Detective controls:** quét định kỳ resource thiếu owner, quyền vượt scope, public endpoint và access bất thường.
- **Corrective controls:** khôi phục cấu hình an toàn, cô lập resource hoặc tạo workflow cho owner xử lý.
- **Audit evidence:** lưu actor, team, resource, action, policy version, approval, thời điểm và kết quả.

Audit log cần cho phép trả lời ai đã truy cập resource của team nào, qua identity nào, quyền được cấp từ đâu và có approval nào. Không ghi raw secret hoặc dữ liệu nhạy cảm không cần thiết vào audit.

Khi phát hiện truy cập chéo team, cần xác định đó là quan hệ chia sẻ hợp lệ, quyền thừa kế sai, cấu hình policy sai hay hành vi trái phép. Biện pháp có thể gồm thu hồi binding, rotate credential, cô lập workload, kiểm tra dữ liệu đã đọc/ghi và thông báo data owner theo quy trình.

## 17. Ví dụ xuyên suốt: Commerce và Logistics dùng chung dữ liệu đơn hàng

`team-commerce` sở hữu `order-status-api` và database `orders-production`. `team-logistics` sở hữu `shipment-service`, cần biết trạng thái đơn hàng để điều phối giao hàng. Hai nhóm dùng chung Kubernetes platform và observability backend.

**Tài nguyên:** IDP tạo namespace và quota riêng cho từng team. Database production thuộc project Commerce; workload của Logistics không được mount volume hoặc dùng credential database của Commerce.

**Dữ liệu:** Commerce công bố API `GET /orders/{id}/shipping-status` chỉ trả order reference, trạng thái giao hàng và địa chỉ giao nhận cần thiết. Data owner xác nhận các trường được chia sẻ và mục đích sử dụng. API ghi audit theo consumer identity.

**Quyền:** `shipment-service` có workload identity riêng của Logistics. API gateway xác thực identity, kiểm tra scope `orders.shipping-status.read` và giới hạn truy cập theo hợp đồng. Developer Logistics không được cấp quyền đọc toàn bộ database.

**Mạng:** Network policy chỉ cho phép workload Logistics gọi endpoint được công bố. Các kết nối khác tới database Commerce bị chặn. Traffic được mã hóa và có trace context để hai nhóm điều tra lỗi.

**Quota và chi phí:** Mỗi nhóm có quota compute riêng. Chi phí shared gateway và observability được phân bổ theo quy tắc showback đã công bố.

**Vòng đời:** Khi quan hệ tích hợp kết thúc, Commerce và Logistics xác nhận consumer không còn sử dụng API. IDP thu hồi scope và identity binding, cập nhật catalog, rồi đánh giá log/retention theo policy.

| Phạm vi | Commerce | Logistics | Phần dùng chung |
|---|---|---|---|
| Ownership | `order-status-api`, `orders-production` | `shipment-service` | IDP và observability platform |
| Compute | Namespace và quota riêng | Namespace và quota riêng | Cluster control plane theo mức cô lập đã chọn |
| Data | Toàn quyền theo data policy của Commerce | Chỉ dữ liệu qua API được phê duyệt | API contract và telemetry metadata |
| Identity | Identity riêng cho API và database access | Identity riêng cho shipment service | Issuer/broker và policy engine |
| Network | Database private, API gateway | Egress tới API được phép | Gateway, DNS và network control plane |
| Cost | Resource thuộc Commerce | Resource thuộc Logistics | Shared cost phân bổ theo usage |

Ví dụ này cho phép hai nhóm cộng tác mà không phải chia sẻ credential hoặc mở quyền database rộng. Hợp đồng API trở thành boundary rõ ràng giữa dữ liệu và trách nhiệm.

## 18. Những sai lầm thường gặp

- **Dùng namespace làm ranh giới bảo mật duy nhất:** quyền cluster hoặc node có thể vượt qua namespace. Hãy kết hợp IAM, RBAC, network và admission policy.
- **Không có resource owner:** khó xử lý sự cố, chi phí và thu hồi. Hãy yêu cầu owner/project metadata khi tạo resource.
- **Dùng chung credential giữa các team:** làm tăng phạm vi ảnh hưởng và khó audit. Hãy tách workload identity theo service/team/environment.
- **Cho rằng cùng team đồng nghĩa cùng quyền:** developer không nhất thiết được đọc production data. Hãy tách role theo action và data classification.
- **Chỉ tách database bằng schema nhưng dùng chung admin credential:** schema boundary không bảo vệ được khi mọi ứng dụng có quyền cao. Hãy dùng role riêng và kiểm soát ở server.
- **Dùng tenant ID từ client mà không xác minh:** có thể truy cập chéo tenant. Hãy lấy tenant context từ identity đã xác thực.
- **Mở network toàn bộ giữa các namespace:** làm mất ý nghĩa phân vùng. Hãy chỉ cho phép dependency cần thiết.
- **Không có quota hoặc capacity planning:** một team có thể làm ảnh hưởng workload khác. Hãy theo dõi và giới hạn tài nguyên.
- **Chia sẻ trực tiếp dữ liệu thay vì API contract:** consumer nhận nhiều dữ liệu và phụ thuộc cấu trúc nội bộ. Hãy công bố interface tối thiểu.
- **Không cập nhật quyền khi nhân sự chuyển nhóm:** quyền cũ tồn tại ngoài ý muốn. Hãy tích hợp joiner-mover-leaver.
- **Không audit access chéo team:** khó xác định phạm vi sự cố. Hãy ghi actor, resource, action và approval.
- **Tự động sửa mọi drift:** có thể ghi đè ngoại lệ hợp lệ hoặc thao tác phục hồi. Hãy kiểm tra owner, exception và mức tác động.

## 19. Đo lường chất lượng chính sách đa nhóm

Đội nền tảng cần đo khả năng cô lập, mức sử dụng và trải nghiệm cộng tác giữa các nhóm.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Ownership | Tỷ lệ resource có owner, resource orphan và thời gian xử lý | Có xác định được trách nhiệm không? |
| Isolation | Số lần truy cập chéo bị từ chối, policy violation và incident | Ranh giới có được thực thi không? |
| Access governance | Quyền quá rộng, access request, approval và quyền hết hạn chưa thu hồi | Quyền có đúng phạm vi và vòng đời không? |
| Data protection | Sự kiện truy cập dữ liệu sai tenant, masking coverage, restore test | Dữ liệu có được bảo vệ trong mọi bản sao không? |
| Capacity | Quota utilization, noisy-neighbor incident và capacity headroom | Tài nguyên dùng chung có công bằng không? |
| Cost | Chi phí theo team/project và shared-service allocation | Nhóm có hiểu chi phí mình tạo ra không? |
| Lifecycle | Resource stale, identity orphan, cleanup duration | Tài nguyên và quyền có được thu hồi đúng lúc không? |
| Developer experience | Thời gian cấp resource, thời gian phê duyệt và số ticket hỗ trợ | Self-service có thuận tiện mà vẫn an toàn không? |

Chỉ số cần có định nghĩa và owner. Ví dụ, số lần access denied tăng có thể phản ánh tấn công hoặc policy vừa được sửa khiến workflow hợp lệ bị chặn. Cần phân tích reason code và bối cảnh thay vì coi một con số đơn lẻ là tốt hay xấu.

## 20. Kết luận

Chính sách đa nhóm cần tách rõ ownership, tài nguyên, dữ liệu, danh tính và quyền theo team, project, service và environment. Mức cô lập có thể đi từ logical boundary tới namespace, resource riêng, cloud account hoặc security domain riêng; lựa chọn phải dựa trên rủi ro và khả năng thực thi thực tế. Database, storage, network, identity, quota và backup đều cần giữ đúng ranh giới.

IDP nên đưa các quy tắc này vào service catalog, template, policy engine, provisioning workflow, shared-service contract và reconciliation. Khi một nhóm cần truy cập tài nguyên của nhóm khác, hãy dùng quan hệ chia sẻ có scope, mục đích, owner, approval và thời hạn. Cách làm này giúp các nhóm tự chủ trên phần tài nguyên của mình, chia sẻ có kiểm soát và giảm nguy cơ một thao tác của nhóm này làm lộ dữ liệu hoặc gián đoạn dịch vụ của nhóm khác.
