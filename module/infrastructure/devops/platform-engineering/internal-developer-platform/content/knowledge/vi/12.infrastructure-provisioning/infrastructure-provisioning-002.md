# Ánh xạ yêu cầu sản phẩm với module IaC hoặc dịch vụ cung cấp tài nguyên

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform (IDP) như một sản phẩm nội bộ để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn.  
> **Trọng tâm:** Chuyển yêu cầu tự phục vụ ở mức sản phẩm thành thao tác hạ tầng có kiểm soát, có thể kiểm toán, lặp lại và thay đổi an toàn.

## 1. Vì sao cần lớp ánh xạ?

Giả sử nhóm phát triển ứng dụng **order-api** cần một môi trường staging:

- Chạy dịch vụ web với cấu hình **small**, tối thiểu hai bản sao.
- Có endpoint chỉ truy cập trong nội bộ.
- Sử dụng kho đối tượng riêng tư để lưu hóa đơn trong 90 ngày.
- Gắn tài nguyên với nhóm **commerce**, theo dõi trạng thái và chi phí.

Developer có thể mô tả nhu cầu đó trong developer portal hoặc qua self-service API. Nhưng bên dưới, nền tảng có thể cần tạo Kubernetes Deployment, Service và network policy; yêu cầu cloud provider cấp bucket; rồi cấu hình workload identity, quyền truy cập và dashboard.

Nếu giao diện bắt người dùng chọn từng Terraform module, subnet ID, định dạng IAM policy, resource group hay câu lệnh cloud CLI thì nền tảng chưa che được độ phức tạp của hạ tầng. Ngược lại, nếu portal chỉ có nút “Tạo” mà không có cách xác định *yêu cầu nào đi tới công cụ nào*, nền tảng sẽ khó duy trì tính nhất quán khi số nhóm và số môi trường tăng lên.

**Lớp ánh xạ** (*capability mapping / provisioning resolution*) kết nối hai thế giới:

1. **Yêu cầu sản phẩm:** mục tiêu của developer — loại tài nguyên, kích cỡ, phạm vi truy cập, dữ liệu, môi trường, chủ sở hữu.
2. **Hợp đồng năng lực:** những lựa chọn mà platform team cam kết hỗ trợ — profile, guardrails, giới hạn, trạng thái và hành vi vòng đời.
3. **Cơ chế thực thi:** module Infrastructure as Code (IaC), Kubernetes operator, cloud API hoặc dịch vụ tài nguyên được quản lý phù hợp.

Việc ánh xạ phải **minh bạch ở cấp vận hành**, **ổn định ở cấp trải nghiệm người dùng** và **có thể kiểm thử**. Developer cần biết mình nhận được năng lực gì; đội platform cần biết chính xác backend nào đã được chọn, theo phiên bản nào và dựa trên quy tắc nào.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Thiết kế bản đồ từ **product capability** đến **provisioner** và tài nguyên thực tế.
- Phân biệt khi nào dùng module IaC, API dịch vụ quản lý, controller hay cách kết hợp.
- Mô hình hóa input, output, chính sách, điều kiện tương thích và phiên bản ánh xạ.
- Tổ chức vòng đời cấp phát từ lập kế hoạch, tạo, quan sát, cập nhật đến thu hồi.
- Kiểm soát quyền hạn, trạng thái, lỗi, chi phí và drift trên nhiều backend.
- Đặt tiêu chí nghiệm thu, kiểm thử hợp đồng và chỉ số chất lượng cho tính năng ánh xạ.

## 2. Từ “ý định” đến tài nguyên: ba loại hợp đồng

Nên phân biệt ba lớp thay vì gom tất cả vào một tệp cấu hình:

| Lớp | Ai sử dụng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|---|
| **Product request** | Developer hoặc automation | Tôi cần loại năng lực nào và ở mức nào? | object-storage, class: standard-private |
| **Capability contract** | Developer, platform product, policy engine | Lựa chọn này có nghĩa gì; điều kiện và đầu ra nào được bảo đảm? | Private bucket, có versioning, được cấp quyền bằng workload identity |
| **Provisioner contract** | Platform API, resolver, controller | Backend nào thực hiện được; tham số, trạng thái và thao tác vòng đời là gì? | Terraform module object-store@3.2.1 hoặc managed object-storage service v2 |

Product request cần ít phụ thuộc vào công nghệ nhất có thể. Capability contract xác định **ngữ nghĩa của sản phẩm**; provisioner contract xác định **cách thực thi đã được kiểm soát**. Điều này cho phép platform team thay provider hoặc nâng module mà vẫn giữ lời hứa với developer, nếu có bằng chứng tương thích.

Ví dụ, lựa chọn **small** không phải một con số mơ hồ: catalog có thể công bố small trong một runtime cụ thể tương ứng với CPU/bộ nhớ, hạn mức và autoscaling xác định. Khi backend A không hỗ trợ đủ năng lực, resolver phải chọn backend tương thích khác hoặc trả lỗi rõ ràng; không được âm thầm giảm cấu hình mà vẫn báo thành công.

### Phân biệt ánh xạ với cấp phát

- **Mapping/resolution:** xác định capability được yêu cầu, backend đích, phiên bản implementation, tham số đã chuẩn hóa và ràng buộc liên quan.
- **Planning:** tính toán các thay đổi dự kiến, phụ thuộc, tác động chi phí/quyền hạn, trường hợp cần phê duyệt.
- **Provisioning:** thực hiện các thay đổi với API/IaC/controller.
- **Reconciliation:** so sánh trạng thái mong muốn và trạng thái thực, sửa sai lệch theo chính sách, phản hồi tiến độ.
- **Publication:** xuất reference tài nguyên, điều kiện sẵn sàng, hướng dẫn kết nối và quan hệ sở hữu cho service catalog.

Một phép ánh xạ có thể được tính **trước** khi cấp phát và phải đủ thông tin để kiểm tra, lý giải và audit. Nó chưa được coi là thành công chỉ vì đã tìm được tên module.

## 3. Kiến trúc đề xuất cho một IDP

~~~mermaid
flowchart TD
    Developer["Developer: Portal / API / GitOps"] --> Intake["Platform API"]
    Catalog["Service Catalog: capability + profile + contract version"] --> Intake
    Intake --> Identity["AuthN / AuthZ + chuẩn hóa request"]
    Identity --> Policy["Policy, quota, ngân sách, data residency"]
    Policy -->|Từ chối| Reject["Rejected: lý do + hướng xử lý"]
    Policy -->|Được phép| Resolver["Capability Resolver + Mapping Registry"]
    Registry["Implementation Registry: backend + version + constraints"] --> Resolver
    Resolver -->|Không có lựa chọn phù hợp| Unsupported["Unsupported / mapping conflict"]
    Resolver --> Plan["Plan + dependency graph + operation ID"]
    Plan --> Workflow["Workflow / Reconciler"]
    Workflow --> IaC["IaC Adapter: Terraform / OpenTofu"]
    Workflow --> Service["Managed Service Adapter: cloud/provider API"]
    Workflow --> Controller["Controller / Operator: cluster resources"]
    IaC --> Observe["Observe actual state + compliance"]
    Service --> Observe
    Controller --> Observe
    Observe --> Status["Status + output references + audit"]
    Observe -->|Cần reconcile| Workflow
    Status --> Developer
~~~

Ở kiến trúc này:

- **Service catalog** công bố khả năng được hỗ trợ như compute, mạng, lưu trữ và template tạo dịch vụ.
- **Mapping registry** lưu quan hệ từ capability tới các implementation có phiên bản và điều kiện áp dụng.
- **Resolver** chọn một implementation hợp lệ theo quy tắc có thể kiểm chứng.
- **Policy engine** chịu trách nhiệm cho quyền, quota, dữ liệu và các quy tắc an toàn chung, không được bị bỏ qua khi gọi trực tiếp API.
- **Provisioner adapter** cô lập giao diện backend; cùng một workflow có thể làm việc với IaC runner, cloud API hoặc controller.
- **Operation store** giữ request, lựa chọn ánh xạ, trạng thái, sự kiện và dữ liệu cần thiết để xử lý lại an toàn.

Không nhất thiết mọi IDP đều phải triển khai thành sáu dịch vụ mạng riêng. Với quy mô nhỏ, các chức năng trên có thể là module trong một control plane. Ranh giới **hợp đồng và trách nhiệm** quan trọng hơn số microservice.

## 4. Thiết kế catalog của các năng lực cấp phát

Trước khi viết thuật toán chọn module, platform team phải công bố **tập năng lực hợp lệ**.

Một entry catalog nên có các nhóm thuộc tính sau:

| Nhóm thuộc tính | Ví dụ | Lý do |
|---|---|---|
| Tên và phiên bản | object-storage / v1 | Xác định hợp đồng công khai |
| Kiểu tài nguyên | object, block, network, compute, database | Ngăn ánh xạ nhầm lớp tài nguyên |
| Profile | standard-private, archive-private | Giới hạn tập lựa chọn được hỗ trợ |
| Môi trường | dev, staging, prod | Áp dụng SLO và policy tương ứng |
| Vị trí/tuân thủ | region cho phép, mức lưu trú dữ liệu | Tránh chuyển dữ liệu sang nơi không được phép |
| Tính năng bắt buộc | encryption, private access, versioning | Đánh giá tương thích thực sự |
| Input & default | retentionDays, size, capacity | Tạo biểu mẫu và validation |
| Output | resourceRef, accessBindingRef, endpoint | Cho phép tích hợp mà không lộ bí mật |
| Vòng đời | create, update, resize, delete, retain | Tránh hứa thao tác backend không hỗ trợ |
| Chủ sở hữu và hỗ trợ | team, tài liệu, đường escalation | Vận hành như một sản phẩm nội bộ |

**Version hợp đồng** không nhất thiết trùng **version module IaC**. Một capability v1 có thể được cung cấp bởi module v3 hoặc adapter dịch vụ v2, miễn còn đạt yêu cầu contract. Ngược lại, nâng module major version có thể thay đổi ngữ nghĩa và cần migration cho các tài nguyên đã tồn tại.

### Ví dụ request từ developer

Định dạng sau là **schema minh họa dành cho bài học**, không phải chuẩn của Kubernetes, Backstage, Terraform hay nhà cung cấp nào:

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: order-api-staging
spec:
  ownerTeam: commerce
  environment: staging
  region: vn-zone-a
  template:
    name: web-api
    version: "2"
  resources:
    compute:
      capability: container-service
      profile: small
      replicas: 2
    network:
      capability: service-connectivity
      exposure: internal
      allowedCallers:
        - checkout-api
    storage:
      - name: invoices
        capability: object-storage
        profile: standard-private
        versioning: true
        retentionDays: 90
~~~

Người dùng không chọn Terraform workspace, module source, cloud account hay subnet cụ thể. Những thông tin đó được quy định qua catalog, cấu hình vùng, chính sách và implementation registry của đội platform.

### Đầu vào chuẩn hóa

Resolver nên nhận một cấu trúc **đã validate và chuẩn hóa**: owner ID hợp lệ, region được phép, profile từ catalog, giá trị mặc định đã áp dụng, danh tính người yêu cầu và phiên bản capability được pin. Ví dụ, một request không khai báo exposure có thể được chuẩn hóa thành **internal** nếu hợp đồng nói rõ đó là default.

Tuy nhiên, default không được tự tạo giả định có rủi ro cao. Hệ thống không nên tự suy đoán region cho dữ liệu chịu quy định lưu trú, hoặc tự suy đoán chính sách xóa dữ liệu production khi người dùng không khai báo.

## 5. Mapping registry: dữ liệu để lựa chọn backend

Registry nên lưu **implementation** như một đối tượng có danh tính và phiên bản, thay vì tạo chuỗi if/else rải rác trong portal, API và workflow.

Ví dụ cấu hình nội bộ minh họa:

~~~yaml
apiVersion: platform.example.org/v1
kind: CapabilityImplementation
metadata:
  name: object-storage-standard-private
  revision: "2026-11-15"
spec:
  capability: object-storage
  contractVersion: "v1"
  profile: standard-private
  supportedEnvironments:
    - dev
    - staging
    - prod
  supportedRegions:
    - vn-zone-a
  requiredFeatures:
    - private-access
    - encryption-at-rest
  supportedFeatures:
    - versioning
    - retention-days
  provisioner:
    kind: terraform-module
    source: git::https://git.example.org/platform/modules/object-store.git
    version: "v3.2.1"
    runner: platform-terraform
  parameterBindings:
    resourceName: generatedName
    region: request.spec.region
    owner: request.spec.ownerTeam
    versioning: request.spec.resources.storage.versioning
    retentionDays: request.spec.resources.storage.retentionDays
  outputBindings:
    storageRef: outputs.bucket_ref
    accessBindingRef: outputs.workload_access_ref
  ownerTeam: platform-storage
~~~

Ví dụ trên cho thấy mapping đủ thông tin để lựa chọn và gọi module; các đường dẫn như **request.spec.resources.storage.versioning** là cú pháp quy ước trong ví dụ, không phải ngôn ngữ expression có sẵn. Trong hệ thống thật cần định nghĩa, kiểm thử kiểu dữ liệu và giới hạn rõ **ngôn ngữ binding**; tuyệt đối không chạy expression tùy ý do người dùng tự cung cấp.

**Registry không thay thế catalog.** Catalog công bố những gì developer được dùng. Registry ghi nhận các cách triển khai cụ thể để hiện thực lời hứa đó. Một profile có thể có nhiều implementation cho các region hoặc thế hệ hạ tầng khác nhau.

### Thuật toán lựa chọn

Một resolver có thể đi qua các bước xác định:

1. Tìm các implementation có cùng **capability** và **contractVersion** được chấp nhận.
2. Lọc theo môi trường, region, loại runtime và những tính năng bắt buộc.
3. Loại những implementation đang bị ngừng hỗ trợ hoặc không có quyền áp dụng trong tenant/account.
4. Kiểm tra ràng buộc quota, policy và dữ liệu nhạy cảm trước khi tạo plan.
5. Chọn theo quy tắc ưu tiên **công khai, có phiên bản**: ví dụ region affinity, khả năng sẵn sàng, lớp dịch vụ và chính sách chi phí.
6. Nếu không có lựa chọn phù hợp, trả **CAPABILITY_UNAVAILABLE** cùng điều kiện thiếu. Nếu còn nhiều lựa chọn đồng hạng mà không có quy tắc phân giải, trả **MAPPING_AMBIGUOUS** và chặn cấp phát.
7. Ghi lại **mappingRevision, implementation ID/version** và lý do lựa chọn vào operation để dễ tái hiện.

Với workload production, **không tự động chuyển sang region khác** chỉ để tạo thành công khi thay đổi này ảnh hưởng cư trú dữ liệu, độ trễ hoặc hợp đồng vận hành. Fallback chỉ hợp lệ nếu được mô tả và người dùng đã đồng ý từ trước.

### Pseudocode cho resolver

~~~text
resolve(request, catalog, registry, policy):
    normalized = validateAndNormalize(request, catalog)
    authorize(normalized.owner, normalized.environment)
    enforceProductPolicy(normalized, policy)

    candidates = registry.find(
        capability = normalized.capability,
        contractVersion = normalized.contractVersion
    )
    candidates = filterSupportedRegionAndEnvironment(candidates, normalized)
    candidates = filterRequiredFeatures(candidates, normalized)
    candidates = filterActiveImplementations(candidates)

    if candidates is empty:
        return error("CAPABILITY_UNAVAILABLE", missingRequirements)

    selection = chooseByVersionedPriorityRules(candidates, normalized)
    if selection is ambiguous:
        return error("MAPPING_AMBIGUOUS", candidateIds)

    bindings = typeCheckAndBind(selection, normalized)
    plan = buildDependencyPlan(selection, bindings)
    return persistResolvedPlan(
        normalizedRequest = normalized,
        selectedImplementation = selection.idAndVersion,
        mappingRevision = selection.mappingRevision,
        plan = plan
    )
~~~

Resolver phải quyết định dựa trên dữ liệu đầu vào được lưu lại và quy tắc phiên bản xác định. Trường hợp thông tin capacity thay đổi giữa lúc lập plan và lúc apply có thể gây thất bại; đó là điều phải xử lý ở bước cấp phát, không phải lý do để giấu việc đổi backend.

## 6. Chọn module IaC, dịch vụ quản lý hay controller?

Không có một backend tối ưu cho mọi capability. **IaC** quản lý cấu hình và thay đổi cơ sở hạ tầng thông qua desired state và state/plan. **Managed service API** phù hợp khi sản phẩm tài nguyên đã được nhà cung cấp quản lý và có giao diện chuyên dụng. **Controller/operator** phù hợp khi tài nguyên cần liên tục đối soát trong cluster hoặc một control plane chạy lâu dài.

| Tiêu chí | Module IaC | Managed service API | Controller/operator |
|---|---|---|---|
| Công việc tiêu biểu | Bucket, VPC, IAM, DNS, cluster nền tảng | Tạo database instance, tenant, stream, namespace qua API sản phẩm | Deployment, service, secret reference, CRD |
| Mô hình trạng thái | State + plan/apply của runner | Resource ID và trạng thái do API trả về | Desired/observed state và reconcile loop |
| Nhịp thay đổi | Thường theo operation/batch | Bất đồng bộ theo API/provider | Thường xuyên, event-driven hoặc periodic |
| Điểm cần kiểm soát | Lock, state, plan, provider version | API quota, idempotency, eventual consistency | CRD/schema, reconciliation, quyền controller |
| Tình huống rủi ro | Trôi state, đổi module, tài nguyên bị thay thế | Rate limit, timeout, tài nguyên tạo một phần | Reconcile loop lỗi, resource finalizer kẹt |
| Cách xuất kết quả | Module outputs không nhạy cảm | Provider resource reference/endpoint | Conditions, references, observed generation |

Các công nghệ **không loại trừ nhau**. Một workflow có thể dùng IaC tạo bucket, API dịch vụ để đăng ký quyền truy cập, rồi controller tạo cấu hình kết nối ứng dụng. Trong thiết kế này, mỗi resource phải có **một chủ sở hữu desired state rõ ràng**; nếu hai cơ chế cùng chỉnh thuộc tính của một tài nguyên, chúng có thể liên tục ghi đè lẫn nhau.

### Khi ưu tiên module IaC

Dùng module IaC khi cần quản lý tài nguyên cơ sở hạ tầng có cấu hình có thể khai báo, thay đổi thông qua plan, tài nguyên phụ thuộc theo đồ thị, và có quy trình review/kiểm soát thay đổi chuẩn. Ví dụ: bucket hoặc mạng riêng có cấu hình tương đối ổn định.

Module IaC **không tự động giải quyết** quota, quyền, lưu state, khóa đồng thời, drift, policy, quá trình nâng phiên bản hay xóa dữ liệu. Những phần này thuộc nền tảng điều phối và vận hành.

### Khi ưu tiên dịch vụ cấp phát tài nguyên

Dùng adapter tới API của dịch vụ quản lý khi dịch vụ đó có hợp đồng vòng đời, khả năng quan sát, SLA riêng và logic nghiệp vụ vượt quá phạm vi cấu hình IaC; ví dụ hệ thống cấp database tenant nội bộ, Kafka topic dùng chung hoặc một dịch vụ dữ liệu có policy đặc thù.

Platform team cần kiểm tra API có tạo bất đồng bộ không, idempotency thực sự ra sao, có hỗ trợ update/delete không và cách trả trạng thái. **API trả 202 Accepted chỉ xác nhận tiếp nhận yêu cầu**, không chứng minh tài nguyên đã sẵn sàng.

### Khi ưu tiên controller/operator

Dùng controller khi tài nguyên cần được liên tục duy trì trong một hệ thống có control loop, ví dụ Deployment hoặc một Custom Resource trong Kubernetes. Controller phải có RBAC tối thiểu, quy tắc trạng thái rõ ràng, cơ chế finalizer/deletion và giới hạn phạm vi reconcile.

Đối với controller, **reconcile** không chỉ là “chạy IaC lại mỗi lần có sự kiện”. Nó cần so sánh trạng thái đã quan sát với mong muốn, hành động an toàn và công bố conditions mà người dùng hiểu được.

## 7. Ánh xạ ba năng lực: compute, mạng và lưu trữ

Để tránh thiết kế registry chung chung, hãy xem ba tình huống cần nhiều loại backend.

### 7.1. Compute: profile nhỏ thành workload được chạy

**Yêu cầu:** container-service, profile small, hai replica, môi trường staging.

**Quy tắc mapping:**

- Nếu environment chạy trên cụm container được platform hỗ trợ và profile small tồn tại, ánh xạ sang template workload đã được platform quản lý.
- Profile small được catalog gắn với request/limit CPU và RAM, chính sách autoscaling, lịch cập nhật; không yêu cầu developer chọn node group.
- Adapter dùng controller hoặc chart/module của platform để tạo/điều chỉnh Deployment, ServiceAccount, service discovery và telemetry.
- Chỉ báo Ready khi controller đã quan sát spec mới và đạt điều kiện tài nguyên đã cam kết; phân biệt **workload Ready** với **lệnh apply được chấp nhận**.

**Không được suy ra:** Kubernetes luôn là giải pháp; trong sản phẩm có cả serverless, resolver phải căn cứ runtime/capability được công bố và ràng buộc về timeout, concurrency, scale-to-zero.

### 7.2. Mạng: ý định truy cập thành chính sách kết nối

**Yêu cầu:** order-api có endpoint internal, checkout-api được phép gọi; không cho truy cập công khai.

**Quy tắc mapping:**

- Định danh nguồn là **service identity**, không chỉ IP tĩnh hoặc tên hiển thị.
- Resolver chọn implementation mạng hợp lệ cho vùng và runtime đang dùng.
- Adapter cấu hình internal Service/DNS, network policy, firewall rule hoặc service mesh authorization tùy backend.
- Nếu tạo policy cần endpoint hoặc danh tính có trước, workflow phải thể hiện quan hệ phụ thuộc.
- Kiểm thử lưu lượng từ caller được phép và caller không được phép để xác nhận chính sách thực tế.

**Không được suy ra:** kết nối mạng được cho phép đồng nghĩa với quyền đọc dữ liệu. Nhiều hệ thống còn cần mTLS, token hoặc ứng dụng tự kiểm tra authorization.

### 7.3. Lưu trữ: profile “private” thành kho dữ liệu an toàn

**Yêu cầu:** object-storage standard-private, versioning, retention 90 ngày.

**Quy tắc mapping:**

- Resolver chọn implementation đáp ứng region và tính năng bắt buộc: private access, mã hóa và policy vòng đời tương thích.
- Adapter IaC có thể tạo bucket và policy; adapter managed service có thể tạo namespace lưu trữ và cấp access binding riêng.
- Đầu ra trả **storageRef** và **accessBindingRef**, không trả access key tĩnh trực tiếp.
- Phải diễn giải chính xác retention: **lifecycle expiration, object lock/immutable retention và backup là những chức năng khác nhau**. Nếu sản phẩm hứa dữ liệu không thể bị xóa trong 90 ngày, mapping phải chọn backend và cấu hình thực sự hỗ trợ cam kết đó; đặt expirationDays=90 chưa đủ.

**Rủi ro cần chặn:** tự chuyển từ private sang public khi backend không hỗ trợ quyền riêng tư, tắt mã hóa để tiết kiệm chi phí, hoặc xóa bucket đang có dữ liệu vì thay đổi tên tài nguyên.

## 8. Ví dụ triển khai: adapter IaC

Giả sử implementation cho object-storage dùng Terraform. Một **root module do platform quản lý** có thể gọi module đã được duyệt:

~~~hcl
terraform {
  required_version = ">= 1.6.0"
}

module "object_store" {
  source = "git::https://git.example.org/platform/modules/object-store.git?ref=v3.2.1"

  resource_name  = var.generated_resource_name
  region         = var.region
  owner_team     = var.owner_team
  versioning     = var.versioning
  retention_days = var.retention_days
}

output "storage_ref" {
  value = module.object_store.storage_ref
}

output "access_binding_ref" {
  value = module.object_store.access_binding_ref
}
~~~

Đây là **đoạn minh họa cấu trúc root module**. Nó giả định module nội bộ có những biến và outputs nêu trên; không thể chạy độc lập nếu chưa định nghĩa variables, providers, backend state và module thực. Nguồn Git ví dụ không phải một kho module công khai có thật.

Luồng platform chuẩn nên bao gồm:

1. **Tạo plan dựa trên resolved mapping:** gắn request ID, resource ID, owner, implementation version và các biến đã chuẩn hóa.
2. **Kiểm tra plan:** nhận diện tạo/sửa/thay thế/xóa; chặn hành động nguy hiểm như replace bucket production nếu chưa có chính sách phê duyệt phù hợp.
3. **Chạy apply qua runner có quyền giới hạn:** môi trường thực thi được phân quyền theo account/tenant, lưu thông tin kiểm toán và kiểm soát concurrency.
4. **Lưu state an toàn:** backend state mã hóa, phân quyền, versioning/backup theo yêu cầu vận hành và khóa đồng thời hoặc biện pháp bảo vệ tương đương.
5. **Quan sát kết quả:** xác nhận resource thực tồn tại, compliance và liên kết được thiết lập; xử lý eventual consistency ở provider.
6. **Xuất output reference:** ánh xạ output của module sang output contract của capability; tránh đưa credentials ra API, portal hoặc log.

**Chú ý về state:** khóa state ngăn hai lần apply đồng thời sửa một state nhưng không tự ngăn hai state khác nhau cùng quản lý một resource. Cần ID tài nguyên và quy tắc ownership thống nhất trên registry/service catalog.

**Chú ý về secrets:** đánh dấu Terraform output là sensitive chỉ giới hạn cách hiển thị trong một số giao diện; giá trị vẫn có thể tồn tại trong state. Vì vậy nên ưu tiên **identity-based access** và tham chiếu tới secret manager thay vì chuyển raw secret qua output.

### Mapping đầu ra ở cấp sản phẩm

~~~yaml
status:
  phase: Ready
  implementation:
    id: object-storage-standard-private
    revision: "2026-11-15"
    provisionerVersion: "v3.2.1"
  resources:
    - capability: object-storage
      name: invoices
      resourceRef: storage://commerce/order-api-staging/invoices
      accessBindingRef: identity://commerce/order-api-staging/storage
  conditions:
    - type: Configured
      status: "True"
    - type: AccessPolicyVerified
      status: "True"
~~~

Các URI và status field chỉ là ví dụ. Chúng cần là **tham chiếu bền vững ở cấp platform**, có khả năng phân quyền khi tra cứu; không bắt consumer phụ thuộc vào tên bucket cloud hoặc địa chỉ cụm nếu product contract không yêu cầu.

## 9. Ví dụ triển khai: adapter dịch vụ quản lý

Giả sử IDP dùng một dịch vụ database nội bộ có API để tạo database tenant. Developer yêu cầu **managed-postgres / small / private**. Resolver chọn adapter **db-service-v2** nếu vùng, backup và SLA của dịch vụ phù hợp capability contract.

Một adapter có thể tuân theo giao diện nghiệp vụ như sau:

~~~text
interface Provisioner {
    validate(resolvedRequest) -> ValidationResult
    plan(resolvedRequest) -> PlannedChanges
    apply(operationId, desiredState) -> ProvisioningReference
    observe(provisioningReference) -> ObservedState
    update(operationId, desiredState) -> ProvisioningReference
    delete(operationId, resourceRef, deletionPolicy) -> ProvisioningReference
}
~~~

Đây là pseudocode cho **hợp đồng adapter**, không phải API chuẩn của một sản phẩm. Một implementation có thể gộp apply/update vào reconcile, hoặc không hỗ trợ plan chính xác. Nếu backend không trả plan chi tiết, giao diện phải nêu giới hạn ước lượng thay đổi; không giả lập độ chắc chắn.

Giả sử dịch vụ database nhận:

~~~http
POST /internal/v2/database-tenants
Idempotency-Key: env-order-api-staging-db-v1
Content-Type: application/json

{
  "resourceId": "commerce/order-api-staging/orders",
  "profile": "small",
  "region": "vn-zone-a",
  "privateOnly": true,
  "backupPolicy": "daily-7d"
}

HTTP/1.1 202 Accepted
Location: /internal/v2/operations/db-381

{ "operationId": "db-381", "state": "Provisioning" }
~~~

Platform workflow phải poll hoặc nhận event cho đến khi tài nguyên **Ready**, rồi kiểm chứng endpoint, quyền truy cập và policy đã được áp dụng. **Location** chứa đường dẫn operation để theo dõi; trạng thái 202 chưa có nghĩa database phục vụ được ứng dụng.

Khi timeout, adapter không được tự gửi nhiều yêu cầu POST thiếu idempotency và có nguy cơ tạo nhiều tenant. Cần truy vấn lại theo **resourceId** hoặc idempotency key nếu dịch vụ hỗ trợ, rồi đối soát kết quả.

Một resource đã có dữ liệu yêu cầu cách xử lý **update/delete** khác với resource compute tạm thời. Adapter phải tôn trọng quy tắc backup, thời gian giữ, xác nhận xóa và quy trình chuyển giao dữ liệu; không thực hiện “rollback = delete” mù quáng.

## 10. Lập kế hoạch phụ thuộc và vòng đời của nhiều tài nguyên

Một request ServiceEnvironment thường ánh xạ thành **nhiều operation phụ thuộc nhau**, không phải một lệnh gọi độc lập:

~~~mermaid
flowchart LR
    A["Validate / authorize"] --> B["Resolve mapping versions"]
    B --> C["Provision workload identity"]
    C --> D["Provision object storage"]
    C --> E["Provision internal networking"]
    D --> F["Bind storage access"]
    E --> G["Publish internal DNS"]
    F --> H["Create / update workload"]
    G --> H
    H --> I["Observe conditions + publish Ready"]
~~~

Thứ tự trên chỉ minh họa. Tùy backend, có thể tạo workload trước rồi hoàn thiện policy, hoặc chạy nhiều nhánh song song sau khi đã có identity. Resolver/workflow phải xây **đồ thị phụ thuộc** từ ràng buộc thật, không ghép nối tài nguyên theo thứ tự tên trong YAML.

### Trạng thái của operation và của resource

Cần ghi riêng:

- **Operation state:** Pending, Validating, Planned, Applying, Verifying, Succeeded, Failed, Cancelled.
- **Resource state:** Pending, Reconciling, Ready, Degraded, Deleting, Deleted, hoặc trạng thái tương ứng do hợp đồng định nghĩa.
- **Conditions:** ví dụ PolicyAccepted, NetworkReady, StorageAccessReady; mỗi condition có thời điểm quan sát, reason và thông tin hữu ích.

Một yêu cầu cập nhật có thể **Failed** trong khi workload phiên bản cũ vẫn **Ready**. Nếu trả chung một nhãn “Failed” mà không phân biệt, developer có thể tưởng ứng dụng đang ngừng hoạt động.

### Các bất biến vận hành

| Bất biến | Cách đạt được |
|---|---|
| Một resource có một owner rõ ràng | Stable resource ID, metadata team và resource inventory |
| Request lặp không tạo tài nguyên trùng | Idempotency key, state lookup, reconcile |
| Cấp phát lại sau lỗi không phá hủy dữ liệu | Tách create/update/delete; compensation theo loại dữ liệu |
| Thay đổi không vượt quyền | RBAC/ABAC tại platform API và quyền tối thiểu tại runner |
| Không đánh dấu Ready quá sớm | Kiểm tra conditions và observedGeneration |
| Không âm thầm đổi backend | Pin mapping revision, ghi lại selection, migration có chủ đích |
| Có thể truy dấu người ra quyết định | Audit request, policy decision, plan, adapter, operation |

**Rollback** với nhiều hệ thống không phải một giao dịch nguyên tử. Nếu networking thành công nhưng storage lỗi, workflow nên trả thông tin rõ về trạng thái một phần, thử lại bước lỗi theo quy tắc, hoặc chạy compensation đã được định nghĩa. Không được tự động xóa dữ liệu người dùng để “trông sạch”.

## 11. Chính sách bảo vệ đặt ở đâu trong quy trình mapping?

Việc chọn implementation là một quyết định cần thực thi chính sách, nhưng không phải nơi duy nhất có kiểm soát.

| Lớp | Chính sách tiêu biểu | Kết quả mong muốn |
|---|---|---|
| Product contract | Loại capability, giá trị mặc định, tính năng cho phép | Developer chỉ thấy lựa chọn nền tảng hỗ trợ |
| Admission | Xác thực schema, quyền team/môi trường, quota | Từ chối sớm request sai |
| Resolver | Vùng hợp lệ, bắt buộc mã hóa, private/public, phiên bản còn hỗ trợ | Không chọn backend làm sai hợp đồng |
| Plan review | Cảnh báo destroy/replace, chi phí cao, thay đổi quyền | Có phê duyệt thích hợp trước apply |
| Provisioner runtime | Quyền cloud nhỏ nhất, network boundary, secret management | Giảm tác động nếu adapter bị lỗi |
| Continuous compliance | Drift, bucket công khai, policy bị sửa ngoài luồng | Phát hiện và sửa/leo thang sai lệch |

**Nên kiểm tra hai tầng:** policy ở admission/resolution để có lỗi dễ hiểu và nhanh; ràng buộc thực tế tại backend/runtime để phòng trường hợp bug hoặc bypass lớp trên. Không tin rằng một biểu mẫu chỉ hiện option hợp lệ sẽ đủ chặn mọi đường gọi API.

Ví dụ, hợp đồng **standard-private** yêu cầu bucket không công khai. Registry chỉ được chọn module có khả năng private; runner cũng phải có policy chặn public access; hệ thống compliance xác nhận tài nguyên sau cấp phát vẫn giữ private.

Cần đặc biệt cẩn thận khi mapping sử dụng **tài khoản cloud hoặc cluster dùng chung**. Bộ phận platform có quyền rất rộng nhưng developer chỉ được xin những tài nguyên trong team scope. Adapter nên nhận một *resolved operation* đã ủy quyền, kèm owner, môi trường và resource ID, chứ không nhận raw provider configuration tùy ý từ client.

## 12. Phiên bản hóa, thay backend và migration

Sơ đồ ánh xạ không bất biến. Backend có thể đổi do giá thành, sự cố vận hành, nhu cầu compliance hoặc việc module cũ hết hỗ trợ. Phải quản lý ít nhất ba loại version:

1. **Capability contract version:** giao diện và lời hứa cho developer.
2. **Mapping revision:** các điều kiện và quy tắc chọn implementation.
3. **Implementation version:** mã module IaC, adapter hoặc controller thực thi.

Ví dụ, developer tiếp tục dùng **object-storage/v1** trong khi mapping revision mới chọn module v3.3.0 cho tài nguyên **mới**. Các tài nguyên hiện tại vẫn có thể được pin ở v3.2.1 cho đến khi có quy trình nâng cấp phù hợp.

### Hướng triển khai an toàn

- **Thử nghiệm với contract tests:** cùng một request chuẩn phải có kết quả và policy tương đương trên implementation cũ và mới.
- **Canary theo team/region:** giới hạn số operation dùng mapping revision mới; theo dõi lỗi, độ trễ và các hành động replace bất ngờ.
- **Phân biệt tạo mới với migration:** đổi mapping cho yêu cầu mới không có nghĩa tự chuyển tài nguyên cũ sang provider khác.
- **Phê duyệt thay đổi phá hủy:** di chuyển database, thay vùng lưu dữ liệu hoặc đổi loại volume cần quy trình sao lưu, chuyển dữ liệu, kiểm thử khôi phục và cutover.
- **Đường lùi hợp lệ:** rollback mapping revision cho yêu cầu chưa cấp phát; tài nguyên đã tạo trên backend mới có thể cần kế hoạch riêng, không thể chỉ đổi số phiên bản.
- **Quan sát phiên bản:** catalog và operation lưu được implementation ID/revision; có thể thống kê còn bao nhiêu tài nguyên đang ở phiên bản sắp bị loại bỏ.

Không nên hứa **zero downtime** hoặc **portable** giữa các provider chỉ vì hai adapter trả cùng output schema. Đặc tính dữ liệu, hiệu năng, HA, consistency, backup và networking có thể khác nhau. Contract tests phải bao gồm những phần là cam kết sản phẩm.

## 13. Kiểm thử hợp đồng từ request đến backend

Thử nghiệm cần chứng minh **kết quả đúng với ý định sản phẩm** chứ không chỉ module chạy mà không báo lỗi.

### Ma trận kiểm thử tối thiểu

| Kịch bản | Kiểm tra mong muốn |
|---|---|
| Request hợp lệ theo catalog | Resolver chọn đúng capability và implementation version |
| Region không hỗ trợ | Không có fallback trái chính sách; lỗi nêu region được phép |
| Profile cần tính năng chưa hỗ trợ | Không chọn implementation thiếu encryption/backup/HA tương ứng |
| Hai mapping cùng ưu tiên | Phát hiện ambiguity; không chọn ngẫu nhiên |
| Request lặp sau network timeout | Không sinh resource trùng; operation có thể tiếp tục |
| Quota/cost policy từ chối | Không thực hiện apply trước khi policy được thông qua |
| Tạo storage thành công, bind access thất bại | Có trạng thái một phần và retry/compensation an toàn |
| Provider trả 202 Accepted | Chỉ Ready sau bước observe/verify |
| Phiên bản mapping mới | Request cũ có thể truy vết; migration không tự chạy ngoài chính sách |
| Xóa môi trường có retention | Quy tắc giữ dữ liệu và quyền truy cập được tôn trọng |
| Resource bị sửa ngoài luồng | Drift được phát hiện và có hành động theo policy |
| Output chứa secret | Bị chặn khỏi API/log/catelog hoặc chuyển thành secret reference |

### Phân tầng bài kiểm thử

- **Schema/unit tests:** validate request, default, binding, chính sách version và thuật toán chọn.
- **Contract tests của adapter:** kiểm tra input, output, idempotency, trạng thái lỗi và vòng đời trên môi trường thử nghiệm.
- **Integration tests:** chạy luồng từ API tới backend, xác minh resource và quyền truy cập thật.
- **Failure-injection tests:** giả lập rate limit, timeout, provider unavailable, partial failure và mất worker giữa chừng.
- **Migration tests:** thử upgrade/downgrade cho các trường hợp có thay đổi quyền, thay thế resource và dữ liệu cần giữ.

Test chỉ so sánh YAML đã render với expected YAML có thể bỏ sót lỗi nghiêm trọng: một bucket “private” trong YAML cuối cùng vẫn có thể bị mở public bởi policy khác. Cần xác thực trạng thái hiệu lực ở backend trong kiểm thử tích hợp thích hợp.

## 14. Vận hành mapping và xử lý sự cố

Hãy xem quy tắc ánh xạ như **một thành phần sản phẩm đang vận hành**. Mỗi mapping entry cần owner, người review, mức độ hỗ trợ, dashboard và runbook.

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| CAPABILITY_UNAVAILABLE | Region/profile/feature chưa có implementation | Gợi ý lựa chọn hợp lệ hoặc mở yêu cầu bổ sung capability |
| MAPPING_AMBIGUOUS | Hai quy tắc cùng match và không có tie-break | Sửa registry/priorities, kiểm thử trước phát hành |
| PLAN_REQUIRES_REPLACEMENT | IaC dự kiến thay resource có dữ liệu | Chặn apply, đánh giá tác động và kế hoạch migration |
| PROVIDER_RATE_LIMIT | API backend bị giới hạn | Retry có backoff và jitter, giới hạn concurrency |
| OPERATION_TIMEOUT | Backend chưa hoàn thành hoặc mất event | Query theo operation/resource ID, tránh tạo lại thiếu idempotency |
| DRIFT_DETECTED | Thay đổi ngoài control plane | So sánh desired/actual, phân biệt emergency change, reconcile có kiểm soát |
| OUTPUT_BINDING_FAILED | Backend trả thiếu output bắt buộc | Giữ trạng thái chưa Ready, sửa adapter hoặc contract |
| DELETE_BLOCKED_BY_RETENTION | Dữ liệu chưa hết kỳ lưu giữ | Thu hồi compute/quyền nếu có thể, công bố dữ liệu còn giữ và ngày đủ điều kiện |

Một lỗi tốt cần nêu **mã có thể tra cứu**, resource/operation ID, điều kiện gây lỗi, trạng thái tài nguyên còn lại và hướng khắc phục. Không đẩy raw stack trace, token, secret hoặc quyền cloud nội bộ lên portal.

**Khả năng truy vết** cần nối được:

- Request ID và người/tài khoản gọi.
- Team, environment, capability/profile và version hợp đồng.
- Mapping revision, selected implementation, reason và operation ID.
- IaC run hoặc provider operation, resource IDs, trạng thái và thời gian từng bước.
- Quyết định policy, phê duyệt, chi phí dự kiến và liên kết hỗ trợ.

Khi có sự cố, platform engineer phải trả lời được “Vì sao staging tạo bằng module A nhưng production dùng dịch vụ B?”, “Thay đổi rule hôm qua ảnh hưởng yêu cầu nào?” và “Tài nguyên này có được phép xóa chưa?”.

## 15. Đánh giá chất lượng lớp ánh xạ

Chỉ số không nên dừng ở số lần chạy Terraform thành công. Hãy đo cả năng lực sản phẩm mà developer thực sự nhận được.

| Chỉ số | Cách tính/góc nhìn | Điều chỉ ra |
|---|---|---|
| **Mapping coverage** | Tỷ lệ capability/profile/region đã công bố có ít nhất một implementation được hỗ trợ | Khoảng trống giữa catalog và hạ tầng |
| **Resolution success rate** | Yêu cầu hợp lệ tìm được mapping duy nhất, đáp ứng feature | Chất lượng registry và khả năng đáp ứng nhu cầu |
| **Time to resolved plan** | Thời gian từ request hợp lệ đến plan có thể chạy | Độ trễ khâu catalog, policy, resolver |
| **Time to Ready p50/p95** | Từ request hợp lệ đến resource đạt điều kiện Ready | Hiệu quả tổng thể từng backend |
| **Provisioning failure rate** | Operation thất bại ở apply/verify, tách khỏi rejection do policy | Độ tin cậy implementation và provider |
| **Manual intervention rate** | Tỷ lệ operation chuẩn phải cần người hỗ trợ | Mức hoàn thiện của self-service |
| **Drift rate và MTTR** | Sai lệch được phát hiện và thời gian xử lý | Khả năng duy trì cam kết sau tạo |
| **Developer satisfaction** | Mức dễ chọn profile, hiểu lỗi, theo dõi trạng thái | Chất lượng trải nghiệm nội bộ |

Ví dụ, catalog công bố 12 tổ hợp capability × profile × region nhưng registry chỉ có implementation hoạt động cho 9 tổ hợp, thì **coverage = 9/12 = 75%** nếu cả 12 tổ hợp đều thực sự được công bố là hỗ trợ. Những tổ hợp có policy giới hạn theo môi trường phải được tính theo định nghĩa catalog để tránh số liệu gây hiểu nhầm.

Không gộp **Rejected do policy**, **Unsupported do mapping** và **Failed do provider** thành một lỗi chung. Mỗi nhóm dẫn tới hành động cải thiện khác nhau: thiết kế form/policy, bổ sung backend capability, hay nâng độ tin cậy của provisioning.

Mục tiêu SLO như “95% yêu cầu staging chuẩn đạt Ready trong 15 phút” chỉ là một **ví dụ cách đặt mục tiêu**. Ngưỡng thực tế phải được chọn dựa trên loại tài nguyên, dữ liệu đo được, mức độ phụ thuộc backend và cam kết nội bộ.

## 16. Tình huống thực hành: một yêu cầu, hai cách cấp phát storage

Nhóm **analytics** cần kho object storage riêng tư ở staging, hỗ trợ versioning, giữ dữ liệu trong 30 ngày. IDP có hai implementation:

- **Implementation A — Terraform module v3.2:** hỗ trợ private access, encryption, versioning và lifecycle expiration tại region vn-zone-a.
- **Implementation B — Managed storage service v2:** hỗ trợ private access, encryption và versioning tại vn-zone-a, nhưng chưa hỗ trợ cấu hình lifecycle expiration tự động.

Capability contract yêu cầu người dùng có thể khai báo **retentionDays** và nền tảng áp dụng đúng quy tắc công bố. Request điền retentionDays: 30.

### Kết quả ánh xạ

A thỏa các tính năng bắt buộc; B **chưa đáp ứng** nếu không có một thành phần bổ sung chịu trách nhiệm áp dụng lifecycle expiration. Resolver chọn A nếu A hợp lệ theo policy, quota và vùng. Không chọn B chỉ vì API của B trả về nhanh hơn hoặc phí thấp hơn.

Nếu thêm lifecycle manager được nền tảng vận hành, B có thể trở thành một **implementation tổ hợp** mới. Khi đó phải ghi rõ phụ thuộc và owner: storage API tạo namespace, lifecycle manager cấu hình quy tắc giữ dữ liệu, reconciler xác minh các điều kiện trước khi trả Ready.

Tình huống thay đổi nếu “retentionDays: 30” mang nghĩa dữ liệu **không được xóa trước 30 ngày** (immutable retention), thay vì **tự hết hạn sau 30 ngày**. Cả A và B đều phải được đánh giá lại theo ngữ nghĩa mới. Mapping không thể đúng nếu hợp đồng sản phẩm dùng một field mơ hồ.

### Câu hỏi thảo luận

1. Nếu A còn support region nhưng quota đã cạn, resolver nên trả lỗi gì và có được chuyển sang region khác không?
2. Nếu B trả 202 rồi mất phản hồi trong 10 phút, adapter xác minh tài nguyên đã tồn tại thế nào trước khi thử tạo lại?
3. Khi đổi mapping revision cho storage mới, các bucket trước đó do A quản lý được xử lý thế nào?
4. Nếu Terraform plan chuẩn bị replace bucket chứa dữ liệu, những điều kiện nào phải chặn apply?
5. Portal nên cho developer xem thông tin nào về backend mà không làm họ phụ thuộc vào chi tiết provider?

Một lời giải tốt có **quy tắc chọn có thể giải thích**, kiểm tra tính năng trên trạng thái thực, version được pin, phản hồi lỗi cụ thể và quy trình xử lý dữ liệu có chủ sở hữu.

## 17. Checklist review trước khi phát hành mapping mới

- [ ] Mỗi capability có schema, version, profile, default, hành vi vòng đời và output contract rõ ràng.
- [ ] Mapping registry có implementation ID/version, owner, region/môi trường, tập tính năng và quy tắc chọn xác định.
- [ ] Resolver không chọn ngẫu nhiên khi có nhiều implementation cùng match; lỗi unsupported/ambiguous có mã riêng.
- [ ] Policy về team, quota, network, mã hóa, dữ liệu, chi phí và quyền được kiểm tra trước khi chạy.
- [ ] Parameter bindings kiểm tra kiểu, giá trị hợp lệ và không cho chạy expression từ dữ liệu người dùng tùy ý.
- [ ] IaC runner quản lý state, lock, version, plan review và quyền thực thi tối thiểu.
- [ ] Managed service adapter xử lý idempotency, asynchronous status, timeout, rate limit và eventual consistency.
- [ ] Mỗi tài nguyên có owner, stable ID, mapping revision và cơ chế truy dấu operation.
- [ ] Workflow có đồ thị phụ thuộc và công bố trạng thái từng bước khi có partial failure.
- [ ] Output schema ổn định, không tiết lộ credential; chỉ công bố Ready khi đạt điều kiện kiểm chứng được.
- [ ] Update, replace, data retention, drift, delete và migration có chính sách riêng.
- [ ] Contract/integration tests chạy với cả yêu cầu hợp lệ, yêu cầu vi phạm và sự cố backend.
- [ ] Service catalog trỏ đến tài liệu, owner, runbook, dashboard và kênh hỗ trợ.
- [ ] Có chỉ số coverage, resolution, provisioning, time-to-ready và trải nghiệm developer để cải tiến định kỳ.

### Kết luận

Ánh xạ yêu cầu sản phẩm sang IaC hoặc dịch vụ cung cấp tài nguyên là năng lực then chốt để **Internal Developer Platform vận hành như một sản phẩm nội bộ**. Developer chọn một năng lực đã được catalog mô tả, đi theo template hoặc self-service API nhất quán; nền tảng quyết định backend dựa trên điều kiện hỗ trợ, chính sách, phiên bản và trạng thái thực.

Một lớp ánh xạ tốt tạo ra sự tự phục vụ có thể dự đoán: **yêu cầu giống nhau dưới cùng điều kiện dẫn đến quyết định có thể giải thích; thay đổi backend có kiểm soát; thất bại có thể quan sát và xử lý; dữ liệu và quyền được bảo vệ trong suốt vòng đời**.
