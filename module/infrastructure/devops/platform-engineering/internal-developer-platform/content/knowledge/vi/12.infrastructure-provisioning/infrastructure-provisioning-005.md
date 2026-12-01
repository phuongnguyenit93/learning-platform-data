# Liên kết kết quả cấp phát với danh tính dịch vụ và catalog

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, yêu cầu tài nguyên và triển khai qua những lộ trình chuẩn. Khi một yêu cầu cấp phát hoàn tất, nền tảng cần trả lời được ba câu hỏi: tài nguyên nào đã được tạo, tài nguyên đó phục vụ dịch vụ nào và ai chịu trách nhiệm quản lý nó. Nếu kết quả chỉ được lưu trong log của một pipeline hoặc dưới tên tài nguyên do nhà cung cấp trả về, service catalog khó thể hiện đầy đủ quan hệ giữa dịch vụ, môi trường, tài nguyên và owner.

Liên kết kết quả cấp phát với danh tính dịch vụ và catalog biến mỗi tài nguyên thành một phần có thể truy vết của sản phẩm nội bộ. Developer có thể mở bản ghi dịch vụ để xem database, network, compute, endpoint và trạng thái liên quan. Đội nền tảng có thể tìm tài nguyên theo service, owner hoặc môi trường; xác định ai cần được thông báo khi có sự cố; phân bổ chi phí; và thu hồi tài nguyên đúng vòng đời.

Để làm được điều đó, IDP cần định danh dịch vụ ổn định, một mô hình quan hệ rõ giữa service và resource, hợp đồng đầu ra provisioning có cấu trúc, cơ chế cập nhật catalog có tính lặp an toàn và quy trình đồng bộ khi tài nguyên thay đổi hoặc bị xóa. Tên dịch vụ, tên resource hay tag đơn lẻ không đủ để làm định danh đáng tin cậy.

## Vì sao phải liên kết provisioning với service catalog?

Một dịch vụ có thể sử dụng nhiều tài nguyên: deployment, namespace, database, bucket, queue, load balancer, DNS record và secret reference. Các tài nguyên này có thể được tạo bởi nhiều hệ thống khác nhau như workflow IaC, cloud API, Kubernetes controller hoặc dịch vụ được quản lý. Nếu không có quan hệ chuẩn, catalog chỉ biết tên repository hoặc nhóm sở hữu mà không biết hạ tầng nào đang phục vụ dịch vụ.

Việc liên kết giúp:

- **Tìm kiếm và khám phá:** từ một service catalog entry có thể xem các resource, endpoint, dependency và môi trường.
- **Xác định trách nhiệm:** mỗi resource có service owner, team, môi trường và lifecycle rõ ràng.
- **Truy vết thay đổi:** liên kết request, operation, pipeline, IaC run, provider resource ID và catalog record.
- **Hỗ trợ sự cố:** khi database hoặc network lỗi, đội vận hành biết dịch vụ nào bị ảnh hưởng và liên hệ đúng owner.
- **Quản lý chi phí:** chi phí của tài nguyên được quy về service, team, môi trường hoặc cost center.
- **Quản lý bảo mật:** policy có thể xác định dữ liệu, owner, mức độ quan trọng và phạm vi truy cập của dịch vụ.
- **Quản lý vòng đời:** khi service chuyển owner, đổi môi trường hoặc decommission, nền tảng biết những resource nào cần cập nhật hoặc thu hồi.
- **Tránh tài nguyên mồ côi:** resource không có service owner hoặc catalog relation có thể được phát hiện và đưa vào quy trình xử lý.

Catalog vì thế không chỉ là danh bạ các repository. Nó là bản đồ quan hệ giữa dịch vụ, nhóm sở hữu, môi trường, API, dependency, tài nguyên và thông tin vận hành.

## Phân biệt danh tính dịch vụ, workload identity và resource identity

Các khái niệm định danh có liên quan nhưng phục vụ mục đích khác nhau. Không nên dùng một ID thay cho tất cả.

| Loại định danh | Mục đích | Ví dụ |
| --- | --- | --- |
| Service identity | Định danh ổn định của dịch vụ trong tổ chức và catalog | service ID svc-7f31 |
| Catalog entity ID | Định danh bản ghi hoặc entity trong catalog | catalog entity component:default/order-api |
| Workload identity | Danh tính runtime để workload xác thực với API hoặc tài nguyên khác | Kubernetes service account, SPIFFE ID hoặc cloud workload principal |
| Resource identity | Định danh tài nguyên do IDP quản lý ở mức logic | resource ID res-db-42 |
| Provider resource ID | Định danh vật lý do cloud, cluster hoặc hệ thống đích cấp | cloud ARN, database instance ID, Kubernetes UID |
| Request ID | Định danh yêu cầu ban đầu từ developer hoặc automation | req-82d1 |
| Operation ID | Định danh lần thực thi bất đồng bộ | op-4c91 |
| Correlation/trace ID | Liên kết log, event và trace xuyên nhiều hệ thống | trace-91ab |

**Service identity** trả lời “tài nguyên này phục vụ dịch vụ nào?”. Nó nên tồn tại ổn định qua các lần deploy, thay đổi cấu hình hoặc thay provider. Tên hiển thị như order-api có thể đổi; service ID cần giữ nguyên hoặc có quy trình redirect/alias khi tổ chức thực hiện rename.

**Workload identity** trả lời “tiến trình đang chạy là ai khi truy cập một hệ thống?”. Nó dùng cho authentication và authorization ở runtime. Một service có thể có nhiều workload identity theo môi trường hoặc thành phần. Ngược lại, một workload identity không nên được dùng làm khóa catalog cho toàn bộ vòng đời dịch vụ, vì identity runtime có thể được xoay vòng hoặc thay khi đổi nền tảng.

**Resource identity** định danh một tài nguyên logic được IDP theo dõi. Một resource logic có thể được ánh xạ sang một provider resource ID, hoặc nhiều physical resource ID nếu implementation cần nhiều thành phần. Khi provider thay thế một database instance, logical resource ID có thể giữ nguyên trong khi provider resource ID thay đổi.

Không nên lấy tên repository, namespace hay tag làm service identity duy nhất. Tên có thể trùng giữa môi trường, đổi theo quy ước tổ chức hoặc bị tái sử dụng sau khi xóa. Nền tảng nên cấp một ID ổn định và lưu các tên/alias như thuộc tính tra cứu.

## Service catalog là nguồn liên kết nào?

Một service catalog entry nên mô tả dịch vụ và các quan hệ cần thiết để người dùng hiểu hệ thống. Tùy mô hình catalog, các entity có thể là component, API, resource, system, team, environment hoặc deployment. Điều quan trọng là IDP có quy tắc mapping nhất quán từ service identity sang catalog entity.

Một service record thường có:

- Service ID ổn định.
- Tên, mô tả, loại dịch vụ và lifecycle.
- Owner team và contact vận hành.
- Repository và source control metadata.
- Môi trường được quản lý.
- API, dependency và service relationship.
- Resource logic và physical resource liên quan.
- Pipeline, artifact, deployment và trạng thái phát hành.
- Dashboard, alert, runbook và SLO.
- Metadata phân loại dữ liệu, criticality, cost center và policy.

Ví dụ service metadata:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  serviceId: svc-7f31
  name: order-api
  displayName: Order API
  owner:
    teamId: team-commerce
    contact: commerce-oncall
  lifecycle: production
  repository: scm.example/team-commerce/order-api
spec:
  environments:
    - development
    - staging
    - production
  catalog:
    entityRef: component:commerce/order-api
  operations:
    tier: standard
    runbook: docs/runbook.md
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của một sản phẩm catalog cụ thể. Nền tảng cần xác định trường nào do team khai báo, trường nào do IDP đồng bộ và trường nào là kết quả của hệ thống bên ngoài. Không để hai hệ thống cùng chỉnh sửa cùng một trường mà không có quy tắc ownership.

Catalog nên phân biệt metadata khai báo với metadata quan sát được. Owner và mô tả có thể được khai báo trong repository hoặc portal; trạng thái tài nguyên, provider ID và thời điểm provisioning nên đến từ control plane hoặc adapter có thẩm quyền. Khi dữ liệu được đồng bộ, catalog cần giữ nguồn gốc và thời điểm cập nhật để người dùng biết thông tin có còn mới hay không.

## Mô hình quan hệ giữa service và resource

Một dịch vụ có thể có nhiều môi trường; mỗi môi trường có nhiều resource. Một resource dùng chung có thể phục vụ nhiều service. Vì vậy, mô hình không nên giả định quan hệ một service với một resource hoặc một resource chỉ thuộc một service trong mọi trường hợp.

Mô hình logic đơn giản:

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    SERVICE ||--o{ ENVIRONMENT : has
    ENVIRONMENT ||--o{ SERVICE_RESOURCE : contains
    SERVICE_RESOURCE }o--|| RESOURCE : references
    RESOURCE ||--o{ PROVIDER_BINDING : maps_to
    SERVICE }o--o{ SERVICE : depends_on
    SERVICE ||--o{ OPERATION : requests
    OPERATION ||--o{ RESOURCE_EVENT : emits
~~~

Trong mô hình này:

- **Team** là nhóm chịu trách nhiệm cho một hoặc nhiều service.
- **Service** là entity sản phẩm ổn định trong catalog.
- **Environment** biểu diễn phạm vi triển khai như development, staging hoặc production.
- **ServiceResource** là quan hệ gắn một resource với service và environment, có thể chứa vai trò như primary database hoặc internal endpoint.
- **Resource** là tài nguyên logic do IDP quản lý.
- **ProviderBinding** lưu mapping đến tài nguyên vật lý và provider/vùng tương ứng.
- **Operation** là yêu cầu hoặc lần thực thi làm thay đổi resource.
- **ResourceEvent** là lịch sử tạo, cập nhật, thay thế, phát hiện drift hoặc thu hồi.

Quan hệ service-resource có thể có thuộc tính riêng: role, dependency type, ownership mode, thời điểm liên kết và trạng thái. Điều này hữu ích khi một database được chia sẻ giữa nhiều service hoặc một load balancer phục vụ nhiều backend.

### Resource thuộc riêng service và resource dùng chung

Resource chuyên biệt, chẳng hạn database chỉ phục vụ order-api, có thể có một service owner chính. Resource dùng chung, chẳng hạn cluster, network hub hoặc message broker, có thể thuộc một platform service hoặc shared system; nhiều service khác liên kết đến nó như dependency/consumer.

Không nên gán resource dùng chung cho service đầu tiên yêu cầu nó chỉ để điền trường owner. Cách làm đó khiến chi phí, trách nhiệm và lifecycle bị hiểu sai. Hãy phân biệt:

- **Resource owner:** nhóm chịu trách nhiệm vận hành và vòng đời tài nguyên.
- **Service consumer:** dịch vụ sử dụng tài nguyên.
- **Platform owner:** nhóm quản lý năng lực dùng chung.
- **Cost allocation:** quy tắc phân bổ chi phí cho một hoặc nhiều consumer.

Nếu một tài nguyên có nhiều consumer, catalog cần lưu quan hệ tiêu thụ và một owner có thẩm quyền. Khi consumer bị xóa, không được thu hồi shared resource nếu vẫn còn consumer khác.

## Hợp đồng kết quả cấp phát

Một workflow provisioning không nên chỉ trả về chuỗi log hoặc tên tài nguyên. Nó cần xuất ra kết quả có cấu trúc để IDP có thể tạo hoặc cập nhật resource record và catalog relationship.

Một kết quả cấp phát nên có các nhóm dữ liệu:

| Nhóm | Trường tiêu biểu | Mục đích |
| --- | --- | --- |
| Correlation | request ID, operation ID, trace ID | Liên kết hành trình và log |
| Service context | service ID, catalog entity reference, owner team ID | Xác định dịch vụ và trách nhiệm |
| Environment | environment ID, environment name, region/scope | Phân biệt môi trường và phạm vi |
| Logical resource | resource ID, resource type, role | Định danh ổn định trong IDP |
| Provider binding | provider, account/project, region, physical resource ID | Truy vết implementation thực tế |
| Lifecycle | desired state, observed state, phase, timestamps | Theo dõi trạng thái và thay đổi |
| Outputs | endpoint, DNS name, connection reference, capabilities | Trả thông tin sử dụng |
| Governance | owner, cost center, data classification, policy result | Quản lý trách nhiệm, chi phí và tuân thủ |
| Provenance | module/version, provider API version, IaC run ID | Biết tài nguyên được tạo bằng cách nào |

Ví dụ response:

~~~json
{
  "requestId": "req-82d1",
  "operationId": "op-4c91",
  "service": {
    "serviceId": "svc-7f31",
    "catalogEntityRef": "component:commerce/order-api",
    "ownerTeamId": "team-commerce"
  },
  "environment": {
    "environmentId": "env-prod-01",
    "name": "production"
  },
  "resources": [
    {
      "resourceId": "res-db-42",
      "type": "database",
      "role": "primary-database",
      "provider": "cloud-a",
      "providerResourceId": "db-instance-908",
      "phase": "READY"
    }
  ],
  "outputs": {
    "endpoint": "orders-db.internal.example",
    "secretReference": "secret://team-commerce/order-api/database"
  },
  "provenance": {
    "module": "managed-relational",
    "moduleVersion": "3.2.1",
    "iacRunId": "run-441"
  }
}
~~~

Payload trên chỉ minh họa hợp đồng. Không đưa password, private key hoặc connection string chứa credential vào response catalog. Có thể trả endpoint và secret reference; quyền đọc secret được cấp riêng bằng identity và policy.

Service ID và resource ID nên được kiểm tra ở server. Client không được tự gắn một physical resource vào service bất kỳ chỉ bằng cách gửi service ID. API cần xác thực caller có quyền trên service, environment và resource scope; policy cần kiểm tra ownership và quan hệ hợp lệ.

## Quy trình liên kết kết quả với catalog

Một luồng event-driven điển hình:

1. Developer chọn service hoặc tạo service mới trong IDP.
2. IDP xác thực owner, quyền và metadata; cấp service ID nếu đây là service mới.
3. IDP tạo request và operation, gắn service ID, environment ID và catalog entity reference.
4. Provisioning workflow nhận context đã được xác thực và thực hiện cấp phát.
5. Provider adapter trả logical resource ID, physical resource ID, output và provenance.
6. Control plane xác minh tài nguyên, ghi mapping và resource state vào kho dữ liệu có thẩm quyền.
7. Resource event được phát ra với service ID, resource ID, operation ID và version.
8. Catalog integration nhận event, tạo hoặc cập nhật resource entity và relationship đến service/environment.
9. IDP kiểm tra catalog đã nhận bản cập nhật hoặc ghi nhận trạng thái đồng bộ đang chờ.
10. Developer xem kết quả trong service page cùng endpoint, resource và trạng thái.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant I as IDP
    participant P as Provisioning workflow
    participant A as Provider adapter
    participant S as Resource store
    participant C as Service catalog
    D->>I: Yêu cầu database cho service
    I->>I: Xác thực serviceId, owner, environment
    I->>P: Request + service context
    P->>A: Create resource
    A-->>P: Provider resource ID + outputs
    P->>S: Persist logical/physical mapping
    S-->>P: Resource version + event ID
    P->>C: Upsert resource và relationship
    C-->>P: Catalog entity reference
    P-->>I: Operation complete + resource link
    I-->>D: Hiển thị resource trong service page
~~~

Kho resource/control plane nên được cập nhật trước hoặc cùng một transaction logic với outbox event. Không nên chỉ phát event rồi hy vọng catalog sẽ lưu được kết quả; nếu event mất, quan hệ giữa service và resource có thể biến mất. Transactional outbox giúp ghi resource state và event record trong cùng transaction nội bộ, sau đó publisher gửi event có thể retry.

Catalog thường là hệ thống đọc/khám phá, còn control plane hoặc resource store là nguồn có thẩm quyền cho trạng thái provisioning. Nếu catalog API tạm thời lỗi, tài nguyên đã tạo vẫn phải có mapping bền vững. Integration có thể retry cập nhật catalog và hiển thị trạng thái “đang đồng bộ catalog” thay vì tạo lại resource.

## Tạo service mới và cấp phát tài nguyên trong cùng hành trình

Khi developer khởi tạo service mới, service identity có thể chưa tồn tại. IDP cần tạo service record trước hoặc trong cùng workflow để các resource sau đó có thể tham chiếu đến nó.

Một trình tự an toàn:

1. Kiểm tra tên, owner team và quyền tạo service.
2. Tạo service ID ổn định và trạng thái catalog ban đầu như PendingRegistration.
3. Tạo repository, pipeline và service metadata có service ID.
4. Tạo environment record cho từng môi trường được yêu cầu.
5. Gọi provisioning với service ID và environment ID.
6. Lưu resource mapping và liên kết catalog.
7. Cập nhật service lifecycle sang Active khi các điều kiện bắt buộc đạt.

Nếu provisioning thất bại, service record có thể vẫn tồn tại ở trạng thái BootstrapFailed hoặc NeedsAttention để developer tiếp tục hoặc retry. Không nên xóa service identity tự động nếu repository hoặc một số resource đã được tạo và cần điều tra.

Ví dụ manifest gắn context:

~~~yaml
apiVersion: platform.example/v1
kind: InfrastructureRequest
metadata:
  requestId: req-82d1
  serviceId: svc-7f31
  environmentId: env-prod-01
spec:
  ownerTeamId: team-commerce
  resources:
    - name: primary-database
      type: managed-relational
      profile: production-ha
      storage: 100Gi
      backupPolicy: daily-14d
~~~

Manifest minh họa này thể hiện service context ở cấp request. Provisioning workflow cần kiểm tra service ID và environment ID tồn tại, caller có quyền sử dụng chúng và owner trong request không mâu thuẫn với catalog. Không nên tin ownerTeamId do client gửi nếu danh tính caller không có quyền gán ownership.

## Cập nhật catalog theo cách lặp an toàn

Các hệ thống bất đồng bộ có thể gửi cùng một event nhiều lần. Catalog integration phải xử lý idempotent để event trùng không tạo nhiều resource entity hoặc relationship lặp.

Một số nguyên tắc:

- Dùng resource ID logic làm khóa ổn định của entity resource trong catalog.
- Dùng service ID và environment ID để tạo relationship có định danh rõ.
- Ghi event ID hoặc resource version đã xử lý để loại duplicate và event cũ.
- Dùng upsert thay vì luôn create mới.
- Nếu một resource đổi provider ID do replacement, cập nhật binding hiện tại và giữ lịch sử thay đổi.
- Không xóa relationship chỉ vì nhận event đến trễ có version thấp hơn.
- Khi event không theo thứ tự, đọc lại trạng thái mới nhất từ resource store trước khi cập nhật catalog.

Ví dụ event:

~~~json
{
  "eventId": "evt-551",
  "eventType": "resource.provisioned",
  "occurredAt": "2026-12-01T09:10:00Z",
  "resourceVersion": 7,
  "requestId": "req-82d1",
  "operationId": "op-4c91",
  "serviceId": "svc-7f31",
  "environmentId": "env-prod-01",
  "resource": {
    "resourceId": "res-db-42",
    "type": "database",
    "providerResourceId": "db-instance-908",
    "phase": "READY"
  }
}
~~~

Nếu catalog nhận event version 7 rồi sau đó nhận event version 6, nó không được quay trạng thái về cũ. Có thể so sánh resourceVersion, event sequence hoặc đọc state mới nhất từ nguồn có thẩm quyền. Timestamp đơn thuần không phải lúc nào cũng đủ để xác định thứ tự vì clock giữa các hệ thống có thể lệch.

## Gắn metadata, tag và cost allocation

Catalog relationship giúp truy vấn ở mức sản phẩm; tag trên tài nguyên vật lý giúp các hệ thống cloud, billing và policy hiểu ownership. Hai cơ chế bổ sung cho nhau.

Một tập metadata chuẩn có thể gồm:

| Metadata | Ví dụ | Công dụng |
| --- | --- | --- |
| service-id | svc-7f31 | Liên kết với service identity |
| service-name | order-api | Tra cứu thuận tiện, không dùng làm khóa duy nhất |
| owner-team | team-commerce | Xác định nhóm chịu trách nhiệm |
| environment | production | Phân biệt phạm vi |
| resource-role | primary-database | Hiểu vai trò của resource |
| cost-center | cc-commerce | Phân bổ chi phí |
| data-classification | confidential | Áp dụng chính sách dữ liệu |
| managed-by | idp / terraform / platform-controller | Xác định hệ thống có thẩm quyền quản lý |
| lifecycle | active / temporary / decommissioning | Quản lý vòng đời |

Tên tag và giới hạn độ dài phụ thuộc provider. Adapter có thể ánh xạ metadata chuẩn sang tag key phù hợp nhưng cần giữ một mapping ổn định. Nếu provider không hỗ trợ một trường, metadata vẫn cần được lưu trong resource store/catalog.

Không nên nhúng email cá nhân, token, thông tin nhạy cảm hoặc dữ liệu khách hàng vào tag. Tag thường được hiển thị rộng trong billing và console. Chỉ đưa metadata cần thiết cho quản lý và policy.

Với resource dùng chung, cost allocation có thể dùng tỷ lệ, mức sử dụng đo được hoặc quy tắc nội bộ. Catalog nên thể hiện resource owner và consumer relationship để giải thích vì sao chi phí được phân bổ cho các service. Không mặc định chia đều nếu cách sử dụng khác nhau.

## Ownership và chuyển giao dịch vụ

Service owner có thể thay đổi khi nhóm tái tổ chức, dịch vụ được chuyển sang đội khác hoặc một sản phẩm được tách. Service ID nên giữ ổn định qua quá trình chuyển giao; ownership là thuộc tính có lịch sử và có thể thay đổi.

Quy trình chuyển owner cần:

1. Xác minh người yêu cầu có quyền chuyển service.
2. Xác nhận team nhận có tồn tại và chấp nhận trách nhiệm.
3. Cập nhật owner trong catalog và metadata có thẩm quyền.
4. Cập nhật nhóm truy cập, on-call, alert routing và quyền vận hành.
5. Rà soát resource chuyên biệt và shared resource để xác định trách nhiệm.
6. Giữ lịch sử owner cũ/mới, người phê duyệt và thời điểm chuyển.
7. Kiểm tra dashboard, runbook, cost center và policy đã phản ánh owner mới.

Không nên thay owner bằng cách tạo service ID mới rồi gắn lại tất cả resource nếu chỉ là chuyển giao trách nhiệm. Cách đó làm đứt lịch sử, dependency và báo cáo. Nếu dịch vụ thực sự được tách thành hai service, cần tạo identity mới cho service mới và chuyển resource theo quan hệ ownership/consumer rõ ràng.

## Thay thế, di chuyển và import tài nguyên có sẵn

Không phải mọi tài nguyên đều được tạo từ đầu bởi IDP. Một nhóm có thể đã có database hoặc bucket trước khi onboarding vào catalog. Nền tảng cần hỗ trợ import/adopt có kiểm soát:

- Xác minh resource tồn tại và người yêu cầu có quyền quản lý hoặc đăng ký nó.
- Kiểm tra resource chưa được gắn với service khác theo ownership độc quyền.
- Ghi provider, account/project, region và physical resource ID.
- Tạo logical resource ID và mapping record.
- Kiểm tra cấu hình, tag, policy và drift so với baseline.
- Xác định resource được quản lý đầy đủ, chỉ quan sát hay đang trong giai đoạn chuyển quyền quản lý.
- Ghi nguồn gốc và thời điểm import.

Khi thay thế resource, logical ID có thể giữ nguyên nếu người dùng vẫn tham chiếu cùng capability. Provider binding cũ cần được đánh dấu superseded và binding mới được gắn vào cùng logical resource hoặc tạo logical resource mới nếu ngữ nghĩa thay đổi. Lịch sử phải cho biết thời điểm chuyển đổi và operation đã thực hiện.

Ví dụ, database primary được di chuyển sang một instance mới. Catalog không nên hiển thị hai database đều là primary sau migration. Workflow cần có bước cutover, cập nhật endpoint, xác minh consumer và chỉ sau đó đánh dấu binding cũ là retired.

## Thu hồi tài nguyên và cập nhật catalog

Khi service hoặc environment bị decommission, catalog và resource store cần phản ánh chính xác trạng thái. Xóa một repository hoặc đổi lifecycle sang archived không có nghĩa mọi resource đã được thu hồi.

Quy trình decommission nên:

1. Đánh dấu service/environment là Decommissioning và chặn request tạo mới nếu phù hợp.
2. Liệt kê resource và consumer dependency.
3. Xác minh owner, retention, backup, legal hold và chính sách dữ liệu.
4. Thu hồi resource chuyên biệt theo thứ tự dependency.
5. Giữ shared resource nếu còn consumer khác.
6. Xác minh provider resource đã xóa hoặc chuyển sang trạng thái retained.
7. Cập nhật resource lifecycle và catalog relationship.
8. Lưu audit history, chi phí cuối kỳ và kết quả thu hồi.
9. Chuyển service catalog entity sang Archived/Retired theo quy tắc.

Nếu resource bị xóa ngoài luồng, controller hoặc inventory sync cần phát hiện và cập nhật trạng thái Missing/Drifted. Không nên xóa resource record và lịch sử ngay lập tức; giữ tombstone hoặc trạng thái retired để event cũ không vô tình tạo lại entity đã xóa.

## Quyền truy cập và bảo vệ dữ liệu catalog

Catalog có thể chứa thông tin nhạy cảm về topology, endpoint nội bộ, owner, dependency và hệ thống quan trọng. Không phải mọi người dùng đều được xem mọi trường hoặc thực hiện mọi thao tác.

Các lớp quyền nên tách:

- Ai được xem service metadata công khai trong tổ chức.
- Ai được xem resource inventory và physical provider IDs.
- Ai được liên kết hoặc gỡ resource khỏi service.
- Ai được thay đổi owner, lifecycle, cost center hoặc classification.
- Ai được yêu cầu provisioning, update hoặc delete.
- Ai được xem endpoint và secret reference.
- Ai được đọc log, audit và thông tin sự cố.

Service identity không phải credential. Việc biết service ID không tự cấp quyền truy cập tài nguyên. API cần xác thực caller, kiểm tra quan hệ với owner/team và áp dụng authorization trên từng hành động. Workload identity được cấp riêng cho runtime và không được dùng thay cho user identity khi chỉnh catalog.

Catalog integration cần bảo vệ event và API bằng service authentication, quyền tối thiểu, schema validation và audit. Webhook/event nên có chữ ký hoặc cơ chế xác thực, chống replay theo event ID và giới hạn thông tin nhạy cảm. Không ghi secret hoặc connection string vào catalog.

## Đồng bộ trạng thái và phát hiện drift

Catalog là nơi khám phá; resource store hoặc control plane nên là nguồn có thẩm quyền cho trạng thái provisioning và provider binding. Dữ liệu catalog có thể trễ do event, API outage hoặc cache. Vì vậy, cần lưu:

- Resource version hoặc generation.
- Thời điểm state được cập nhật tại nguồn.
- Thời điểm catalog đồng bộ gần nhất.
- Nguồn dữ liệu và event ID.
- Trạng thái sync: Synced, Pending, Failed hoặc Stale.

Một tiến trình reconciliation định kỳ có thể so sánh catalog relationship với resource store và inventory từ provider:

1. Tìm logical resource đang Active.
2. Kiểm tra provider binding còn tồn tại và truy cập được.
3. So sánh service ID, owner, environment và tag với metadata chuẩn.
4. Phát hiện resource không có catalog relation, relation trỏ đến service không tồn tại hoặc provider ID bị thay đổi.
5. Phân loại drift: metadata drift, missing resource, orphan resource, duplicate relation hoặc stale catalog.
6. Tự sửa các khác biệt an toàn hoặc tạo task cần owner xác nhận.

Không nên tự động gán resource mồ côi cho service dựa trên tên gần giống. Việc adopt cần bằng chứng về ownership và phê duyệt phù hợp. Một resource không xác định được owner có thể được đưa vào hàng đợi điều tra, gắn trạng thái Unassigned và áp dụng policy hạn chế.

## Xử lý lỗi liên kết catalog

Provisioning và catalog update là hai phần có thể thất bại độc lập. Cần thiết kế để catalog outage không khiến tài nguyên bị tạo trùng hoặc mất mapping.

| Tình huống | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Resource tạo thành công nhưng catalog API lỗi | Catalog tạm ngừng hoặc timeout | Giữ mapping trong resource store/outbox, retry upsert và hiển thị CatalogSyncPending |
| Event gửi trùng | Broker redelivery hoặc publisher retry | Deduplicate bằng event ID/resource version và upsert |
| Event đến sai thứ tự | Nhiều publisher hoặc độ trễ mạng | Bỏ qua version cũ hoặc đọc lại trạng thái authoritative |
| Service ID không tồn tại | Request context sai hoặc service đã retire | Đưa operation vào NeedsReconciliation, không tự tạo service tùy ý |
| Physical resource đã tồn tại nhưng mapping chưa ghi | Worker chết giữa provider apply và persist | Tra cứu theo idempotency key/tag/provisioning correlation rồi adopt có kiểm soát |
| Owner thay đổi trong lúc provisioning | Chuyển giao song song với operation | Kiểm tra owner/version trước khi commit và cập nhật relationship |
| Resource bị xóa ngoài luồng | Thao tác thủ công hoặc provider lifecycle | Đánh dấu Missing/Drifted, điều tra consumer và không tự tạo lại nếu không có policy |
| Shared resource còn consumer nhưng service bị xóa | Xử lý decommission không kiểm tra dependency | Giữ resource và chuyển quan hệ theo ownership policy |

Transactional outbox giúp không mất event sau khi ghi resource state. Consumer nên có inbox/deduplication record hoặc lưu event version đã xử lý. Khi catalog không khả dụng lâu, backlog cần có giới hạn, retry/backoff, cảnh báo và quy trình replay.

## Ví dụ end-to-end: cấp database cho order-api

Nhóm team-commerce tạo service order-api qua IDP. Nền tảng cấp service ID svc-7f31, đăng ký catalog entity component:commerce/order-api và tạo environment production. Developer yêu cầu database managed-relational với backup hằng ngày.

IDP gửi request có service ID, environment ID, owner team và request ID. Workflow provisioning kiểm tra quyền, quota và policy; sau đó gọi module IaC. Provider tạo database có physical ID db-instance-908. Adapter xác minh encryption, backup policy, endpoint và quyền truy cập. Control plane lưu logical resource ID res-db-42, provider binding và operation result.

Resource event được ghi vào outbox cùng transaction với resource state. Publisher gửi resource.provisioned. Catalog integration upsert resource entity, tạo relationship primary-database từ service order-api đến resource res-db-42 trong environment production. Service page hiển thị database, endpoint, owner, trạng thái Ready, module/version và liên kết đến IaC run.

Khi team-commerce chuyển quyền sở hữu service sang team-orders, service ID vẫn giữ nguyên. Catalog cập nhật owner, alert routing và quyền quản lý. Database không cần tạo lại. Sau này khi database được thay thế, provider binding mới được gắn vào logical resource hoặc một resource mới theo quyết định migration; catalog giữ lịch sử để truy vết.

## API minh họa cho liên kết resource

IDP có thể cung cấp endpoint đăng ký hoặc cập nhật resource relationship. API cần kiểm tra quyền, idempotency và version.

~~~http
PUT /catalog/services/svc-7f31/resources/res-db-42
If-Match: "v6"
Idempotency-Key: req-82d1-res-db-42
Content-Type: application/json
~~~

~~~json
{
  "environmentId": "env-prod-01",
  "role": "primary-database",
  "resourceType": "database",
  "lifecycle": "active",
  "providerBinding": {
    "provider": "cloud-a",
    "region": "region-1",
    "physicalResourceId": "db-instance-908"
  }
}
~~~

Phản hồi:

~~~json
{
  "serviceId": "svc-7f31",
  "resourceId": "res-db-42",
  "relationship": "primary-database",
  "catalogEntityRef": "resource:default/res-db-42",
  "catalogSyncStatus": "SYNCED",
  "resourceVersion": 7
}
~~~

Đây là API minh họa. Nếu catalog entity và resource store là hai hệ thống riêng, endpoint có thể chỉ ghi resource relationship vào control plane rồi phát event để catalog đồng bộ. Khi đó response nên thể hiện trạng thái Pending thay vì khẳng định catalog đã cập nhật đồng bộ.

## Đo chất lượng liên kết và catalog

Đội nền tảng cần đo tính đầy đủ, độ mới và độ chính xác của quan hệ service-resource:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Resource linkage coverage | Tỷ lệ resource được quản lý có service ID và owner hợp lệ |
| Catalog sync latency | Thời gian từ resource state commit đến catalog update |
| Catalog sync failure rate | Tỷ lệ event/upsert thất bại |
| Orphan resource count | Số resource không có owner hoặc service relationship hợp lệ |
| Stale relationship rate | Tỷ lệ catalog relationship cũ hơn authoritative state |
| Duplicate entity/relationship rate | Số entity hoặc relationship trùng |
| Ownership completeness | Tỷ lệ service/resource có owner team hợp lệ |
| Provider binding coverage | Tỷ lệ logical resource có mapping physical ID đầy đủ khi cần |
| Reconciliation repair rate | Tỷ lệ drift được tự sửa hoặc xử lý thành công |
| Time to identify owner | Thời gian tìm đúng owner khi có resource hoặc incident |

Nên phân đoạn theo resource type, environment, provider và team. Một tỷ lệ linkage cao không có ý nghĩa nếu service ID sai hoặc owner đã nghỉ/không còn chịu trách nhiệm. Có thể kiểm tra tính hợp lệ của owner bằng directory/team registry được tổ chức chỉ định, nhưng không suy diễn owner từ tên repository.

## Các lỗi thiết kế thường gặp

- **Dùng tên dịch vụ làm khóa chính:** rename hoặc trùng tên làm đứt quan hệ.
- **Đồng nhất service identity với workload identity:** credential runtime bị dùng sai làm catalog key hoặc ngược lại.
- **Chỉ gắn tag provider:** không có logical resource ID, relationship hoặc lịch sử.
- **Catalog là nguồn duy nhất cho trạng thái provisioning:** catalog outage có thể làm mất khả năng phục hồi workflow.
- **Ghi physical ID trực tiếp vào repository của developer:** làm lộ chi tiết provider và gây khó khăn khi replace/migrate.
- **Tạo catalog entity mỗi lần retry:** event duplicate sinh nhiều resource record.
- **Không phân biệt owner và consumer:** xóa một service có thể thu hồi resource dùng chung.
- **Cập nhật catalog trước khi mapping được lưu bền vững:** event mất khiến resource không thể truy vết.
- **Không kiểm tra event version:** event cũ ghi đè trạng thái mới.
- **Tự động adopt resource theo tên:** có thể gắn nhầm tài nguyên thuộc service khác.
- **Xóa lịch sử khi resource bị thu hồi:** mất audit, cost và dependency history.
- **Cho rằng service ID là quyền truy cập:** API không kiểm tra authorization theo owner và scope.

## Checklist triển khai

Trước khi công bố một năng lực provisioning, hãy xác nhận:

1. Service identity có ổn định và độc lập với display name không?
2. Workload identity, service identity và resource identity có được phân biệt rõ không?
3. Mỗi request có service ID, environment ID, request ID và operation ID hợp lệ không?
4. Kết quả provisioning có logical resource ID, physical provider binding và provenance không?
5. Service catalog có relationship cho resource, environment, role và dependency không?
6. Resource owner, service owner, platform owner và consumer có được phân biệt không?
7. Resource store/control plane có nguồn trạng thái có thẩm quyền và catalog có sync timestamp/version không?
8. Catalog upsert có idempotent và xử lý event trùng/sai thứ tự không?
9. Có outbox/retry/reconciliation khi catalog API không khả dụng không?
10. Tag chuẩn có service ID, owner, environment, cost center và managed-by phù hợp không?
11. Chuyển owner, rename, import, replace, migrate và decommission có quy trình rõ không?
12. Shared resource có được giữ khi còn consumer khác không?
13. API liên kết resource có authorization, version check và audit không?
14. Có metric cho linkage coverage, sync latency, orphan resource và stale relationship không?

## Kết luận

Liên kết kết quả cấp phát với danh tính dịch vụ và catalog giúp IDP biến tài nguyên hạ tầng thành một phần có thể khám phá, truy vết và quản lý của dịch vụ. Service identity cung cấp định danh ổn định; resource identity đại diện cho tài nguyên logic; provider binding liên kết đến tài nguyên vật lý; service catalog thể hiện owner, environment, role và dependency; request/operation/event ID nối các bước thực thi thành một lịch sử có thể kiểm tra.

Kiến trúc đáng tin cậy cần lưu mapping bền vững trước khi phụ thuộc vào catalog event, cập nhật catalog theo cách idempotent, xử lý event trùng hoặc sai thứ tự, phân biệt owner với consumer và duy trì lịch sử khi resource được thay thế hay thu hồi. Khi những quan hệ này được quản lý rõ ràng, developer tìm thấy đúng tài nguyên từ trang dịch vụ, đội vận hành xác định được trách nhiệm khi có sự cố và tổ chức có thể quản lý chi phí cũng như vòng đời hạ tầng trên quy mô lớn.
