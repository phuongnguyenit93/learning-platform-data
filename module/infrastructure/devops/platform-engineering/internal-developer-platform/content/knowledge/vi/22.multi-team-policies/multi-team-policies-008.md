# Chuẩn hóa chủ sở hữu, nhãn và metadata phục vụ quản trị

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi nhiều team cùng sử dụng một nền tảng, service, environment, namespace, database, pipeline và shared service cần có thông tin nhất quán để xác định ai chịu trách nhiệm, tài nguyên phục vụ mục đích gì, thuộc phạm vi nào và phải tuân theo chính sách nào.

Ownership, labels và metadata là nền tảng của quản trị đa nhóm. Ownership cho biết team hoặc cá nhân nào chịu trách nhiệm với một tài nguyên. Labels phân loại tài nguyên bằng các giá trị có cấu trúc để tìm kiếm, lọc, áp dụng policy và tổng hợp chi phí. Metadata cung cấp ngữ cảnh rộng hơn như mô tả, liên kết tài liệu, nguồn tạo, lifecycle, dependency và lịch sử thay đổi.

Nếu mỗi team tự đặt tên owner, environment, cost center hoặc service tier theo cách riêng, nền tảng khó xác định quyền truy cập, định tuyến incident, phân bổ chi phí và phát hiện tài nguyên mồ côi. Chuẩn hóa không có nghĩa mọi team phải dùng một quy trình nghiệp vụ giống hệt nhau; nó tạo ra một bộ thuộc tính chung có ý nghĩa rõ, có owner quản lý và được kiểm tra tự động.

## 1. Vì sao cần chuẩn hóa ownership và metadata?

Một tài nguyên không có owner rõ ràng thường tạo ra các vấn đề liên tiếp:

- Không biết ai phê duyệt thay đổi hoặc xử lý incident.
- Không thể xác định team nào được xem log hoặc quản lý secret.
- Không biết resource có thể xóa khi hết hạn hay đang phục vụ consumer khác.
- Chi phí không được gán đúng team hoặc cost center.
- Policy về production, data classification hoặc retention không thể áp dụng nhất quán.
- Khi nhân sự rời tổ chức, không biết chuyển trách nhiệm cho ai.
- Dashboard và báo cáo bị phân mảnh vì mỗi team dùng taxonomy khác nhau.

Metadata chuẩn giúp IDP tự động hóa những quyết định này. Ví dụ, khi một environment được tạo từ template, workflow có thể kế thừa owner team, service ID, environment type, cost center và lifecycle profile từ service catalog. Controller có thể gắn các labels tương ứng lên cloud resource và namespace. Policy engine dùng cùng thuộc tính để kiểm tra quota, quyền và điều kiện cleanup.

### Các kết quả quản trị cần đạt

1. Mỗi service và resource quan trọng có owner chịu trách nhiệm.
2. Các team dùng chung taxonomy cho service, environment, criticality và data classification.
3. Metadata có nguồn sự thật và quy trình cập nhật rõ ràng.
4. Policy được thực thi tự động khi provision, deploy, thay đổi hoặc xóa tài nguyên.
5. Các báo cáo về ownership, reliability, security và cost có thể tổng hợp xuyên team.
6. Resource thiếu metadata được phát hiện và xử lý thay vì âm thầm tồn tại.

## 2. Phân biệt owner, creator, maintainer và consumer

Một tài nguyên có thể có nhiều người tương tác, nhưng các trách nhiệm này không nên bị gộp vào một trường chung.

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Owner team | Chịu trách nhiệm vòng đời, vận hành và kết quả của service/resource | Team Commerce sở hữu orders-api |
| Technical owner | Đầu mối kỹ thuật chịu trách nhiệm kiến trúc hoặc vận hành | Nhóm backend của orders-api |
| Business owner | Chịu trách nhiệm mục đích và giá trị nghiệp vụ | Product group quản lý luồng đặt hàng |
| Creator | Principal đã tạo tài nguyên hoặc gửi request ban đầu | Developer hoặc provisioning workflow |
| Maintainer | Người/team duy trì code, template hoặc cấu hình | Nhóm quản lý template Node.js |
| Consumer | Service hoặc team sử dụng tài nguyên | payment-api gọi pricing-api |
| Approver | Người có thẩm quyền duyệt một loại thay đổi | Release approver cho production |

**Creator không mặc nhiên là owner.** Một pipeline có thể tạo hàng nghìn resource; không thể dùng tài khoản pipeline làm owner chịu trách nhiệm. Tương tự, consumer của shared database không mặc nhiên sở hữu database đó.

### Owner team là trường quản trị cốt lõi

Với service do một team chịu trách nhiệm, IDP nên có một owner team chính. Có thể bổ sung technical owner hoặc business owner nếu tổ chức cần, nhưng cần định nghĩa trách nhiệm từng trường. Nếu có nhiều team cùng sở hữu, phải chỉ rõ loại ownership: primary owner, co-owner hay supporting team.

Không nên lưu một danh sách email tự do trong trường owner rồi coi đó là nguồn quyền. Owner team cần tham chiếu tới một team ID ổn định trong directory hoặc tổ chức nội bộ. Membership của team được quản lý ở nguồn có thẩm quyền; service catalog lưu liên kết và có thể cache thông tin hiển thị.

### Shared ownership

Một số thành phần như platform ingress, observability stack hoặc shared database có nhiều consumer. Cần phân biệt:

- Owner chịu trách nhiệm vận hành shared resource.
- Consumer team được phép sử dụng trong scope đã cấp.
- Supporting team hỗ trợ một phần chức năng.
- Approver có thẩm quyền thay đổi shared resource.

Không nên nhân bản owner thành tất cả consumer. Điều đó làm mất trách nhiệm cuối cùng và gây khó khăn khi có incident hoặc cần thay đổi.

## 3. Thiết kế taxonomy chung cho toàn nền tảng

Taxonomy là tập thuật ngữ và giá trị được chuẩn hóa để mô tả tài nguyên. Nó cần đủ ổn định để công cụ có thể xử lý, nhưng vẫn đủ linh hoạt cho nhiều team và loại workload.

Một taxonomy cơ bản cho IDP có thể gồm:

| Nhóm thuộc tính | Trường ví dụ | Mục đích |
|---|---|---|
| Identity | owner-team, technical-owner | Xác định trách nhiệm |
| Service classification | service-id, service-type, domain | Phân loại service và domain nghiệp vụ |
| Environment | environment, lifecycle | Phân biệt dev, test, staging, production và trạng thái vòng đời |
| Criticality | service-tier, availability-class | Áp dụng SLO, backup và change policy |
| Data governance | data-classification, retention-class | Xác định cách bảo vệ và lưu trữ dữ liệu |
| Cost management | cost-center, product, budget-owner | Phân bổ chi phí và theo dõi ngân sách |
| Compliance | compliance-scope, regulatory-domain | Xác định yêu cầu kiểm soát |
| Operations | support-channel, runbook, on-call-team | Định tuyến vận hành và incident |
| Lifecycle | created-by, created-at, expires-at | Quản lý nguồn tạo và thời hạn |
| Provenance | source-template, provisioner, repository | Truy nguyên cách tài nguyên được tạo |

Taxonomy cần có định nghĩa, kiểu dữ liệu, giá trị hợp lệ, owner của từ điển và quy tắc thay đổi. Không nên chỉ phát hành một bảng tên label mà không nói rõ semantics.

### Controlled vocabulary

Với các trường được dùng trong policy hoặc báo cáo, nên dùng tập giá trị có kiểm soát. Ví dụ:

| Trường | Giá trị tham khảo |
|---|---|
| environment | development, test, staging, production |
| service-tier | tier-1, tier-2, tier-3 |
| lifecycle | active, experimental, deprecated, decommissioning |
| data-classification | public, internal, confidential, restricted |
| service-type | api, worker, frontend, data-pipeline, platform-service |

Giá trị cần được giải thích và gắn với policy. Ví dụ, tier-1 có thể yêu cầu SLO, on-call và backup nghiêm ngặt hơn tier-3. Nếu các team tự diễn giải tier khác nhau, taxonomy sẽ không còn hữu ích.

### Tránh taxonomy quá rộng hoặc quá chi tiết

Một taxonomy có hàng trăm trường bắt buộc sẽ làm developer khó tạo service và khuyến khích điền giá trị giả. Ngược lại, chỉ có owner và environment sẽ không đủ cho cost allocation, compliance hoặc cleanup. Nên chia thành:

- Trường bắt buộc cho mọi service/resource.
- Trường bắt buộc theo loại resource hoặc environment.
- Trường tùy chọn phục vụ domain/team.
- Trường do hệ thống tự sinh và không cho người dùng tùy ý sửa.

## 4. Quy ước đặt tên và định danh ổn định

Tên giúp con người nhận diện tài nguyên; ID ổn định giúp hệ thống liên kết và kiểm soát vòng đời. Hai khái niệm này không nên thay thế nhau.

### Name và ID

- **Display name:** tên dễ đọc trong portal, có thể đổi theo thời gian.
- **Slug:** tên ngắn dùng trong URL, CLI hoặc resource name, cần quy tắc chuẩn hóa.
- **Immutable ID:** định danh duy nhất không đổi trong suốt vòng đời record.
- **External provider ID:** định danh resource do cloud provider hoặc hệ thống ngoài cấp.

Ví dụ service có display name “Order Management API”, slug orders-api và immutable ID svc-8f2a1. Nếu team đổi tên hoặc service được chuyển domain, ID vẫn giữ nguyên để audit và dependency reference không bị đứt.

### Naming convention

Một quy ước có thể bao gồm:

- Chữ thường và dấu gạch ngang cho slug.
- Không nhúng email, tên cá nhân hoặc thông tin nhạy cảm vào resource name.
- Không dùng tên môi trường như một phần duy nhất để phân biệt resource.
- Có giới hạn độ dài và ký tự theo provider.
- Có quy tắc collision và reserved words.
- Không tái sử dụng immutable ID sau khi xóa.

Ví dụ slug: orders-api, orders-preview-pr184, commerce-staging. Tên hiển thị có thể là “Orders API — Staging”; ID vẫn độc lập.

### Naming không thay thế metadata

Không nên suy ra owner từ chuỗi commerce- trong tên resource hoặc suy ra production từ hậu tố prod. Tên có thể thay đổi, resource có thể được chuyển giao và convention có thể không được tuân thủ. Policy phải dùng owner/environment metadata đã xác minh.

## 5. Labels và annotations: dùng đúng mục đích

Labels và annotations thường được dùng trong Kubernetes và nhiều nền tảng quản lý resource. Dù tên trường khác nhau giữa provider, cần phân biệt dữ liệu dùng để phân loại/matching với dữ liệu mô tả bổ sung.

### Labels

Label là cặp key/value có cấu trúc, thường dùng để:

- Chọn resource theo selector.
- Gom nhóm dashboard và báo cáo.
- Gắn owner, service, environment hoặc cost center.
- Áp dụng policy hoặc lifecycle rule.
- Tìm resource thuộc một deployment hoặc workload.

Label nên ngắn, có kiểu giá trị rõ, ổn định và ít thay đổi. Các giá trị cần dùng trong selector hoặc policy phải có controlled vocabulary.

### Annotations

Annotation thường dùng cho metadata mô tả hoặc liên kết, ví dụ:

- URL runbook hoặc dashboard.
- Ticket/request ID.
- Mô tả chi tiết mục đích resource.
- Template revision hoặc source repository.
- Thông tin provenance và ghi chú migration.
- Liên kết tới owner directory hoặc tài liệu kiến trúc.

Annotation không nên được dùng làm cơ chế authorization nếu hệ thống không bảo đảm schema, nguồn và integrity của trường đó. Một URL trong annotation cũng cần được xem là dữ liệu không tin cậy trước khi hiển thị hoặc gọi.

### Không nhét dữ liệu lớn hoặc bí mật vào label

Không lưu secret, token, email cá nhân, payload hoặc danh sách consumer dài trong label. Label có thể được sao chép vào log, metric hoặc API response và có giới hạn kích thước. Dữ liệu chi tiết nên nằm trong catalog/registry có access control; resource chỉ giữ reference phù hợp.

## 6. Định nghĩa schema metadata

Metadata schema cần nói rõ trường nào bắt buộc, trường nào do hệ thống quản lý và cách validate. Một schema thống nhất giúp portal, API, template, controller và reporting dùng cùng semantics.

### Ví dụ service metadata

~~~yaml
apiVersion: platform.example/v1
kind: ServiceMetadata
metadata:
  id: svc-8f2a1
  name: orders-api
  displayName: Order Management API
spec:
  ownership:
    ownerTeam: team-commerce
    technicalOwner: commerce-backend
    supportChannel: "#commerce-oncall"
  classification:
    domain: commerce
    serviceType: api
    serviceTier: tier-2
    dataClassification: confidential
  lifecycle:
    state: active
    createdAt: "2026-12-01T08:00:00Z"
  cost:
    costCenter: CC-420
    product: checkout
  operations:
    runbook: https://docs.example.internal/runbooks/orders-api
    dashboard: https://observe.example.internal/d/orders
  source:
    repository: https://git.example.internal/commerce/orders-api
    templateId: node-api
    templateVersion: "3.2.0"
~~~

Đây là ví dụ minh họa, không phải schema chuẩn của một sản phẩm cụ thể. Schema thực tế cần định nghĩa kiểu dữ liệu, enum, URI format, quyền sửa từng trường, validation và versioning. Các giá trị nhạy cảm như secret không được lưu trong metadata.

### Ví dụ labels trên workload

~~~yaml
metadata:
  labels:
    platform.example/service-id: svc-8f2a1
    platform.example/owner-team: team-commerce
    platform.example/environment: staging
    platform.example/service-tier: tier-2
    platform.example/cost-center: CC-420
    platform.example/managed-by: idp
  annotations:
    platform.example/runbook: https://docs.example.internal/runbooks/orders-api
    platform.example/source-revision: a1b2c3d4
~~~

Label key cần namespace để tránh xung đột với công cụ hoặc team khác. Cần kiểm tra độ dài, ký tự hợp lệ và quy tắc đồng bộ giữa catalog với provider. Nếu provider không hỗ trợ một trường, lưu giá trị chuẩn trong registry và ghi nhận mapping.

### Trường do người dùng quản lý và trường do hệ thống quản lý

Không phải metadata nào cũng được phép sửa trực tiếp:

| Trường | Nguồn cập nhật | Quyền điển hình |
|---|---|---|
| ownerTeam | Service owner hoặc ownership workflow | Team owner / approver |
| displayName | Service owner | Service metadata editor |
| serviceTier | Catalog governance hoặc service owner theo policy | Role được ủy quyền |
| environment | Provisioning workflow/provider | Hệ thống quản lý, user không tự đổi sau tạo |
| createdAt | Provisioning system | Read-only |
| createdBy | Identity của request | Read-only |
| providerResourceId | Provider adapter/controller | Read-only |
| costCenter | Finance mapping hoặc owner workflow | Role được ủy quyền |
| lastActivityAt | Telemetry/usage collector | Read-only |
| lifecycleState | Lifecycle controller | Workflow/system controlled |

Nếu cho phép người dùng tự sửa ownerTeam, environment hoặc dataClassification mà không có kiểm tra, họ có thể vô tình hoặc cố ý làm thay đổi policy. Những trường ảnh hưởng authorization, compliance và billing cần quy trình xác nhận.

## 7. Chọn nguồn sự thật cho từng loại metadata

Metadata có thể xuất hiện ở identity provider, HR directory, service catalog, repository, cloud provider, Kubernetes, CMDB và hệ thống tài chính. Nếu không xác định nguồn có thẩm quyền, các bản sao sẽ lệch nhau.

### Source of truth theo domain

| Dữ liệu | Nguồn sự thật nên xác định |
|---|---|
| User identity và employment status | Corporate identity provider / directory |
| Team membership | Directory hoặc hệ thống tổ chức có thẩm quyền |
| Service owner | Service catalog hoặc ownership registry |
| Resource state | Cloud/Kubernetes/provider API |
| Desired configuration | Git repository hoặc platform configuration store theo mô hình đã chọn |
| Cost center và budget | Finance/FinOps system |
| Repository location | Source control platform |
| Deployment revision | Release/deployment system |
| Activity/usage | Telemetry và billing/usage export |
| Runbook và support route | Service catalog hoặc documentation registry |

IDP có thể lưu bản sao để phục vụ query nhanh, nhưng cần ghi nguồn, thời điểm đồng bộ và quy tắc xử lý khi dữ liệu xung đột.

### Không đồng bộ hai chiều tùy tiện

Nếu catalog và cloud provider đều có thể sửa owner label, cần chọn bên nào là nguồn có thẩm quyền. Một mô hình phổ biến là catalog quản lý metadata nghiệp vụ, controller đồng bộ labels xuống provider; provider resource ID và observed state được đồng bộ ngược về catalog.

Không nên để mọi hệ thống ghi đè lẫn nhau theo kiểu last-write-wins mà không có ownership field. Điều đó dễ làm metadata hợp lệ bị mất khi một controller cũ ghi lại snapshot.

### Freshness và provenance

Mỗi bản sao metadata quan trọng nên có:

- sourceSystem: nguồn đã cung cấp giá trị.
- sourceVersion hoặc revision nếu có.
- observedAt/syncedAt.
- managedBy: thành phần chịu trách nhiệm đồng bộ.
- confidence hoặc trạng thái validation nếu dữ liệu được suy ra.

Nếu owner sync quá hạn hoặc provider metadata không truy cập được, policy nhạy cảm nên đánh dấu trạng thái chưa xác minh thay vì dùng dữ liệu cũ vô thời hạn.

## 8. Áp dụng metadata vào policy và authorization

Metadata chỉ tạo giá trị quản trị khi được dùng nhất quán trong quyết định. Ví dụ, policy có thể cho phép developer đọc log khi principal thuộc owner team của service; yêu cầu production approver cho service tier-1; hoặc cấm tạo resource có data classification restricted trong một môi trường không đáp ứng guardrail.

### Ví dụ policy minh họa

~~~text
ALLOW service.metadata.update
  IF principal has role service-owner
  AND resource.ownerTeam in principal.verifiedTeams

ALLOW deployment.request
  IF principal has role service-developer
  AND resource.ownerTeam in principal.verifiedTeams
  AND resource.environment in ["development", "test", "staging"]

REQUIRE approval for deployment.execute
  IF resource.environment == "production"
  OR resource.serviceTier == "tier-1"

DENY resource.delete
  IF resource.lifecycle == "protected"
  OR resource.retentionClass == "legal-hold"
~~~

Đây là pseudo-policy để minh họa, không phải cú pháp của policy engine cụ thể. Cần xác định default-deny, precedence giữa allow/deny, cách xử lý thuộc tính thiếu và nguồn claim được tin cậy.

### Metadata không phải bằng chứng tự xác thực

Một label do user tự gắn không đủ để cấp quyền. Ví dụ, người dùng không thể thêm owner-team=team-commerce vào resource của team khác để trở thành owner. Backend cần đối chiếu catalog ownership, identity membership và quyền sửa metadata.

### Policy theo criticality và data classification

Service tier và data classification có thể điều khiển:

- SLO và mức hỗ trợ on-call.
- Backup frequency và retention.
- Yêu cầu encryption và secret management.
- Approval cho production deployment.
- Diagnostic/log visibility và redaction.
- Network isolation và workload placement.
- Exception và lifecycle cleanup.

Giá trị classification phải được định nghĩa bằng tiêu chí rõ. Nếu team tự gán tier cao để nhận thêm capacity hoặc tier thấp để tránh policy, governance cần có review và audit.

## 9. Kế thừa metadata qua service, environment và resource

Một service có nhiều environment và mỗi environment có nhiều resource. IDP có thể kế thừa một số metadata từ service xuống resource để tránh developer phải nhập lại, nhưng cần xác định trường nào được kế thừa, trường nào có thể override và trường nào không được đổi.

### Ví dụ inheritance

| Trường | Service | Environment | Workload resource |
|---|---|---|---|
| serviceId | Gốc | Kế thừa, không đổi | Kế thừa |
| ownerTeam | Gốc | Kế thừa hoặc chuyển giao qua workflow | Kế thừa |
| environment | Không áp dụng | Gốc | Kế thừa |
| serviceTier | Gốc | Kế thừa | Kế thừa |
| dataClassification | Gốc | Có thể nâng mức bảo vệ, không tự hạ | Kế thừa mức hiệu lực |
| costCenter | Gốc | Có thể override qua allocation policy | Kế thừa |
| lifecycle | Gốc | Riêng theo environment | Theo resource lifecycle |
| providerResourceId | Không áp dụng | Có thể có | Do controller/provider cấp |

Nếu child resource có metadata bảo vệ nghiêm ngặt hơn parent, policy có thể áp dụng mức hạn chế hơn. Không nên cho child tự hạ data classification hoặc criticality nếu không có approval.

### Kế thừa không phải sao chép mù quáng

Metadata như owner team có thể kế thừa; createdAt, provider ID và last activity phải phản ánh resource cụ thể. Nếu sao chép mọi trường từ service, dashboard có thể hiển thị sai thời điểm tạo hoặc trạng thái. Cần phân loại field thành inherited, derived, local hoặc immutable.

### Ownership transfer

Khi service chuyển từ team A sang team B, IDP cần:

1. Xác minh yêu cầu chuyển giao và approver.
2. Cập nhật owner ở nguồn sự thật.
3. Tính lại role binding và policy scope.
4. Đồng bộ owner labels xuống resource.
5. Cập nhật support route, cost allocation và notification.
6. Xác minh team cũ mất quyền và team mới nhận đúng quyền.
7. Ghi audit trước/sau và thời điểm hiệu lực.

Không nên cập nhật owner label trên một resource duy nhất rồi coi toàn bộ service đã chuyển giao.

## 10. Chuẩn hóa metadata cho cost allocation và capacity governance

Cost allocation cần mapping nhất quán từ resource tới service, team, product và cost center. Nếu thiếu tag hoặc tag không hợp lệ, chi phí sẽ rơi vào nhóm unallocated/shared và khó quy trách nhiệm.

### Thuộc tính phục vụ FinOps

- Owner team hoặc cost owner.
- Cost center và product/business unit.
- Service ID và environment.
- Resource type và provider account/project.
- Allocation model: direct, shared hoặc proportional.
- Allocation rule/version.
- Exception hoặc reserved capacity reference.

Không nên gán toàn bộ chi phí shared cluster cho team sở hữu cluster nếu nhiều team đang sử dụng. Có thể phân bổ theo CPU/memory requests, usage thực tế, namespace quota hoặc một tỷ lệ được thống nhất. Cần ghi rõ phương pháp để báo cáo có thể giải thích.

### Metadata và capacity

Capacity planning cần biết resource thuộc workload nào, service tier nào, environment nào và ai có thể xác nhận nhu cầu. Khi resource thiếu owner hoặc service link, hệ thống khó xác định có thể thu hồi hay cần giữ cho failover.

Labels như owner, service ID, environment và workload class có thể giúp tổng hợp:

- CPU/memory request và utilization theo team.
- GPU reservation và thời gian không sử dụng.
- Storage allocation và growth.
- Database connection/capacity theo service.
- Quota usage và quota headroom.
- Shared platform overhead.

## 11. Quy trình quản trị thay đổi metadata

Metadata không phải dữ liệu tĩnh. Owner có thể chuyển team, service có thể đổi domain, cost center có thể thay đổi và classification có thể được nâng lên. Cần một lifecycle rõ cho thay đổi metadata.

### Phân loại quyền sửa

| Nhóm trường | Ví dụ | Cách cập nhật |
|---|---|---|
| User-editable | Display name, mô tả, tài liệu | Owner cập nhật, validation tự động |
| Approval-controlled | Owner team, service tier, cost center, data classification | Request, approval và audit |
| System-generated | Resource ID, createdAt, provider ID | Controller/API quản lý |
| Observed | Last activity, utilization, provider status | Telemetry/provider collector |
| Derived | Cost allocation, compliance result, lifecycle candidate | Rule engine có version |

### Quy trình cập nhật

1. Principal gửi metadata change request với field, giá trị mới và lý do.
2. API xác thực identity và quyền trên service/resource.
3. Schema validation kiểm tra kiểu, enum, format và relation.
4. Policy xác định có cần approval hoặc review bổ sung không.
5. Registry cập nhật nguồn sự thật và tăng revision.
6. Controller đồng bộ labels/annotations tới provider.
7. Reconciliation xác minh resource đã nhận metadata mới.
8. Audit lưu actor, approver, giá trị trước/sau và kết quả.

Nếu đồng bộ xuống provider thất bại, catalog cần thể hiện trạng thái SYNC_PENDING hoặc DRIFTED, không báo hoàn tất. Retry phải idempotent và không ghi đè thay đổi mới hơn.

## 12. Validation, admission control và xử lý metadata thiếu

Validation nên diễn ra tại nhiều lớp:

- Portal giúp người dùng nhập đúng và giải thích trường bắt buộc.
- API xác thực schema và quyền sửa field.
- Provisioning workflow kiểm tra policy trước khi tạo resource.
- Admission controller chặn resource thiếu metadata bắt buộc.
- Reconciliation phát hiện drift hoặc label bị xóa sau khi tạo.
- Periodic audit tìm resource cũ, owner không hợp lệ và giá trị ngoài taxonomy.

### Các quy tắc validation thường gặp

- Owner team phải tồn tại và active trong directory.
- Service ID phải tồn tại trong catalog.
- Environment phải thuộc controlled vocabulary.
- Production resource phải có service owner và support route.
- Cost center phải hợp lệ theo finance mapping.
- Data classification không được hạ thấp nếu thiếu approval.
- Expiry phải ở tương lai và không vượt maximum lifetime.
- Resource shared phải có owner và allocation model.
- URL runbook/dashboard phải thuộc domain được cho phép nếu policy yêu cầu.

### Xử lý metadata thiếu

Không phải trường nào thiếu cũng có cùng mức độ rủi ro. Có thể phân loại:

- **Block:** thiếu owner, service ID hoặc security classification bắt buộc cho resource nhạy cảm.
- **Warn:** thiếu runbook hoặc dashboard đối với service chưa production.
- **Quarantine/review:** owner không còn active, cost center không hợp lệ hoặc metadata mâu thuẫn.
- **Default có kiểm soát:** chỉ dùng với trường có default rõ và không làm thay đổi quyền hoặc security posture.

Không nên tự gán mọi resource không có owner về team Platform để làm sạch báo cáo. Điều đó che giấu orphan resource và chuyển trách nhiệm sai chỗ.

## 13. Drift detection và reconciliation

Metadata drift xảy ra khi catalog và provider không còn đồng nhất, ví dụ owner label bị xóa thủ công, environment tag sai hoặc resource được tạo ngoài IDP.

### Nguồn gây drift

- Người dùng sửa label trực tiếp trên cloud console hoặc Kubernetes.
- Terraform/automation khác ghi đè metadata.
- Controller cũ reconcile bằng schema version cũ.
- Ownership transfer chỉ cập nhật catalog mà không cập nhật provider.
- Resource được tạo thủ công ngoài IDP.
- Tag bị cắt hoặc đổi format do giới hạn provider.

### Quy trình phát hiện và xử lý

1. Collector đọc metadata thực tế từ provider.
2. Registry cung cấp desired metadata và revision.
3. Drift detector so sánh theo field ownership.
4. Phân loại drift: harmless, stale, policy violation hoặc unknown.
5. Tự sửa những field do IDP quản lý nếu policy cho phép.
6. Tạo ticket/review cho thay đổi do owner quản lý hoặc xung đột.
7. Ghi audit và đo thời gian xử lý drift.

Không nên reconcile mù mọi field. Nếu người dùng có quyền sửa display name nhưng controller coi catalog là nguồn duy nhất, thay đổi hợp lệ có thể bị ghi đè. Mỗi field cần owner và source of truth riêng.

## 14. Governance đa nhóm và trách nhiệm quản lý taxonomy

Một mô hình governance hiệu quả cần chia trách nhiệm giữa platform team, service owner, security, finance và các team phát triển.

| Nhóm | Trách nhiệm |
|---|---|
| Platform engineering | Định nghĩa schema chung, công cụ validation, registry và controller |
| Service owner | Duy trì owner, purpose, support route và metadata service |
| Team lead/manager | Xác nhận team membership và ownership transfer |
| Security/governance | Định nghĩa data classification, compliance và policy nhạy cảm |
| FinOps/Finance | Duy trì cost center, allocation rules và budget owner |
| SRE/Operations | Định nghĩa service tier, support expectation và operational metadata |
| Developer | Cung cấp purpose, repo và metadata theo yêu cầu khi tạo service |

### Quản lý taxonomy như một sản phẩm

Taxonomy cần có:

- Owner của từng domain thuộc tính.
- Định nghĩa và ví dụ cho mỗi giá trị.
- Version và changelog.
- Quy trình đề xuất giá trị mới.
- Quy tắc deprecation và migration.
- Kiểm tra tương thích với policy, dashboard và automation.
- Cách xử lý giá trị cũ hoặc không còn hợp lệ.

Không nên để một team tự thêm enum value rồi làm các policy khác không hiểu giá trị mới. Thay đổi taxonomy cần đánh giá các consumer: portal, API, controller, billing, security rules và reporting.

### Ngoại lệ

Một team có thể cần metadata đặc thù. Có thể hỗ trợ custom annotation hoặc extension namespace, nhưng không nên cho custom field ghi đè các field chuẩn như owner, environment hoặc data classification. Extension cần có owner, mô tả và retention phù hợp.

## 15. Ví dụ luồng tạo service và đồng bộ metadata

Giả sử team Commerce tạo service mới từ template Node API.

1. Developer đăng nhập qua identity provider; IDP xác minh principal và team membership.
2. Developer chọn service template và nhập tên, purpose, repository, owner team, cost center và data classification.
3. API kiểm tra owner team hợp lệ, service slug không trùng và người yêu cầu có quyền tạo service cho team.
4. Policy xác định service tier và environment profile phù hợp.
5. Workflow tạo repository, catalog entity và resource ban đầu.
6. Controller gắn labels chuẩn lên namespace, deployment và cloud resources.
7. Metadata registry lưu source template, template version, creator, owner và resource IDs.
8. Telemetry collector cập nhật last activity; cost pipeline tổng hợp usage theo service/team.
9. Audit ghi request, approver nếu có, metadata revision và kết quả provisioning.

~~~mermaid
flowchart TD
    DEV["Developer"] --> PORTAL["IDP Portal / CLI"]
    PORTAL --> ID["Identity + Team Membership"]
    ID --> FORM["Validated Service Metadata"]
    FORM --> POLICY["Schema + Policy Validation"]
    POLICY --> WF["Provisioning Workflow"]
    WF --> CAT["Service Catalog / Metadata Registry"]
    WF --> PROV["Cloud / Kubernetes Resources"]
    CAT --> SYNC["Metadata Controller"]
    SYNC --> PROV
    PROV --> OBS["Telemetry / Billing Collectors"]
    OBS --> CAT
    CAT --> REPORT["Governance / Cost / Operations Reports"]
~~~

Sơ đồ thể hiện catalog là nơi quản lý metadata nghiệp vụ, provider là nguồn observed resource state, còn controller đồng bộ các trường được IDP quản lý. Telemetry và billing đóng góp dữ liệu quan sát, không tự ý thay đổi ownership.

## 16. Ví dụ kiểm tra metadata trong pipeline

Một pipeline có thể kiểm tra metadata trước khi publish template hoặc provision resource:

~~~yaml
metadataPolicy:
  required:
    - serviceId
    - ownerTeam
    - environment
    - lifecycle
  controlledValues:
    environment:
      - development
      - test
      - staging
      - production
    lifecycle:
      - active
      - experimental
      - deprecated
      - decommissioning
  rules:
    - id: production-owner-required
      when:
        environment: production
      require:
        - ownerTeam
        - supportChannel
        - serviceTier
        - dataClassification
    - id: cost-attribution-required
      when:
        resourceManaged: true
      require:
        - costCenter
    - id: no-user-controlled-provider-id
      immutable:
        - providerResourceId
        - createdAt
        - createdBy
~~~

Đây là ví dụ mô hình hóa. Validator thật cần hỗ trợ điều kiện, schema version, nguồn thuộc tính, quyền sửa và error message rõ ràng. Không nên coi YAML policy này là cấu hình có thể triển khai trực tiếp nếu chưa được chuyển sang schema/engine của nền tảng.

## 17. Đo lường chất lượng ownership và metadata

Các chỉ số cần phản ánh độ đầy đủ, độ chính xác và khả năng sử dụng metadata trong vận hành:

| Chỉ số | Ý nghĩa |
|---|---|
| Ownership coverage | Tỷ lệ service/resource có owner hợp lệ |
| Metadata completeness | Tỷ lệ record có đủ trường bắt buộc theo resource type |
| Controlled vocabulary compliance | Tỷ lệ giá trị nằm trong taxonomy đã công bố |
| Metadata freshness | Độ mới của dữ liệu được đồng bộ từ nguồn sự thật |
| Ownership transfer completion time | Thời gian cập nhật owner và quyền trên mọi resource liên quan |
| Orphan resource count | Số resource không có owner hoặc service link hợp lệ |
| Metadata drift count | Số field lệch giữa registry và provider |
| Drift remediation time | Thời gian xử lý drift từ phát hiện tới xác minh |
| Cost attribution coverage | Tỷ lệ chi phí được gán tới team/service/cost center |
| Policy validation failure rate | Tỷ lệ request bị chặn vì metadata sai hoặc thiếu |
| Unknown/invalid owner count | Số owner không tồn tại, inactive hoặc không xác minh được |
| Exception age | Thời gian exception metadata còn hiệu lực |

Không nên tối ưu completeness bằng cách cho phép điền giá trị placeholder như unknown-team hoặc misc. Các chỉ số cần đo giá trị có thể xác minh và sử dụng được trong policy, không chỉ kiểm tra trường đã có text.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng creator làm owner | Resource trở thành mồ côi khi người tạo rời team | Owner team ổn định và creator riêng |
| Dùng email hoặc tên hiển thị làm team key | Đổi tên làm đứt liên kết và audit | Dùng immutable team ID |
| Suy owner từ resource name | Naming drift làm sai policy và báo cáo | Dùng ownership registry có xác minh |
| Cho mỗi team tự định nghĩa environment/tier | Dashboard và policy không thống nhất | Controlled vocabulary và taxonomy owner |
| Lưu secret hoặc dữ liệu cá nhân trong label | Rò rỉ qua metric/log/API | Chỉ lưu metadata cần thiết và secret reference |
| Dùng annotation làm authorization | User có thể tự sửa giá trị để mở quyền | Backend kiểm tra nguồn và binding có thẩm quyền |
| Đồng bộ hai chiều không có source of truth | Metadata ghi đè lẫn nhau | Ownership theo field và reconciliation có revision |
| Kế thừa mọi trường xuống resource | createdAt/lastActivity/owner có thể sai semantics | Phân loại inherited, derived, local và immutable |
| Không xử lý owner transfer | Team cũ còn quyền, team mới thiếu quyền | Workflow chuyển giao và kiểm tra binding |
| Cho phép hạ data classification tùy ý | Policy bảo vệ bị né tránh | Approval và audit cho thay đổi nhạy cảm |
| Không phát hiện metadata drift | Provider resource lệch khỏi catalog | Collector, drift detector và remediation |
| Tạo quá nhiều trường bắt buộc | Developer điền dữ liệu giả hoặc né platform | Bắt buộc theo loại resource và rủi ro |

## Câu hỏi tự kiểm tra

1. Vì sao creator, owner, maintainer và consumer cần được mô hình hóa riêng?
2. Owner team khác technical owner và business owner như thế nào?
3. Taxonomy và controlled vocabulary giúp quản trị đa nhóm ra sao?
4. Display name, slug, immutable ID và provider resource ID khác nhau thế nào?
5. Labels và annotations nên được dùng cho mục đích nào? Vì sao không nên lưu secret trong label?
6. Metadata schema cần phân biệt trường user-editable, system-generated, observed và derived như thế nào?
7. Làm thế nào để chọn source of truth khi cùng một metadata xuất hiện trong catalog, directory và cloud provider?
8. Vì sao metadata do client gửi lên không thể tự trở thành bằng chứng authorization?
9. Metadata nào có thể kế thừa từ service xuống environment/resource và metadata nào phải được tạo riêng?
10. Ownership transfer cần cập nhật những thành phần nào ngoài owner label?
11. Validation và admission control nên xử lý metadata thiếu hoặc không hợp lệ ra sao?
12. Metadata drift phát sinh từ đâu và reconciliation cần tránh những trường hợp ghi đè nào?
13. Cost allocation và capacity governance phụ thuộc vào metadata chuẩn như thế nào?
14. Những metric nào phản ánh metadata thực sự hữu ích thay vì chỉ có trường dữ liệu được điền?

Chuẩn hóa chủ sở hữu, nhãn và metadata giúp IDP quản trị tài nguyên xuyên nhiều team bằng cùng một ngôn ngữ. Khi owner được xác minh, taxonomy có controlled vocabulary, schema phân biệt rõ nguồn và quyền sửa, labels/annotations được dùng đúng mục đích và drift được phát hiện, nền tảng có thể áp dụng policy nhất quán cho access, security, lifecycle, cost và operations mà vẫn giữ trách nhiệm rõ ràng ở từng team.
