# Ánh xạ yêu cầu sản phẩm với module IaC hoặc dịch vụ cung cấp tài nguyên

Khi lập trình viên yêu cầu một môi trường hoặc một dịch vụ hạ tầng, họ thường mô tả kết quả cần đạt: “Tôi cần một database cho dịch vụ đơn hàng”, “Tạo môi trường thử nghiệm cho API” hoặc “Cấp một hàng đợi để xử lý sự kiện”. Họ không nhất thiết biết phải tạo bao nhiêu subnet, security group, role, storage policy hay cấu hình của từng nhà cung cấp cloud. Nhiệm vụ của Internal Developer Platform (IDP) là chuyển yêu cầu ở cấp sản phẩm thành các năng lực hạ tầng cụ thể, có thể cấp phát và vận hành an toàn.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để thực hiện điều đó, nền tảng cần ánh xạ yêu cầu sản phẩm sang module Infrastructure as Code (IaC) hoặc dịch vụ cung cấp tài nguyên phù hợp. Việc ánh xạ cần có hợp đồng đầu vào/đầu ra, quy tắc lựa chọn, kiểm tra chính sách, quản lý phụ thuộc và cách theo dõi kết quả. Bài viết trình bày cách xây dựng lớp ánh xạ này để người dùng yêu cầu theo nhu cầu công việc, còn nền tảng chịu trách nhiệm chọn cách triển khai đã được hỗ trợ.

## 1. Tách yêu cầu sản phẩm khỏi chi tiết triển khai hạ tầng

Yêu cầu sản phẩm mô tả điều ứng dụng cần để hoạt động. Module IaC hoặc provisioning provider mô tả cách tạo và cấu hình tài nguyên ở một môi trường cụ thể. Hai lớp này liên quan nhưng không nên bị đồng nhất.

Ví dụ, lập trình viên yêu cầu “database PostgreSQL dùng cho môi trường phát triển của orders-api”. Đây là yêu cầu ở cấp sản phẩm. Để đáp ứng, nền tảng có thể cần:

- Một database instance hoặc một database/schema trong dịch vụ database dùng chung.
- Network access chỉ từ workload được phép.
- Danh tính workload và quyền kết nối.
- Secret reference được tạo trong secrets manager.
- Backup hoặc retention profile phù hợp với môi trường.
- Metadata owner, môi trường, cost allocation và service catalog entry.
- Dashboard hoặc thông tin hỗ trợ cần thiết.

Một yêu cầu sản phẩm có thể tạo ra nhiều tài nguyên hạ tầng. Ngược lại, cùng một năng lực sản phẩm có thể được triển khai bằng nhiều cách. Database phát triển có thể dùng dịch vụ database dùng chung; database production có thể cần instance riêng, cấu hình backup và network isolation khác. Nếu API tự phục vụ yêu cầu người dùng khai báo trực tiếp tên subnet, loại disk hoặc IAM policy, nền tảng đã đẩy quá nhiều quyết định triển khai xuống người dùng.

### 1.1. Ba lớp cần phân biệt

| Lớp | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Yêu cầu sản phẩm | Người dùng cần kết quả gì? | Database cho `orders-api` ở môi trường `development` |
| Năng lực tài nguyên | Cần những khả năng nào để đáp ứng? | PostgreSQL, kết nối riêng, workload identity, backup profile |
| Cơ chế triển khai | Dùng module hoặc dịch vụ nào để tạo năng lực đó? | Module IaC `managed-postgres`, database provisioning service hoặc shared database platform |

Lớp năng lực tài nguyên là cầu nối quan trọng. Nó giúp nền tảng không phải gắn chặt một yêu cầu sản phẩm với một module hoặc nhà cung cấp cụ thể. Khi implementation thay đổi, yêu cầu và contract ở cấp sản phẩm có thể được giữ ổn định nếu hành vi được cung cấp vẫn đáp ứng.

### 1.2. Không ánh xạ trực tiếp theo tên tính năng

Tên tính năng như “tạo dịch vụ”, “môi trường preview” hoặc “ứng dụng xử lý đơn hàng” thường quá rộng để chọn một module IaC duy nhất. Hãy phân rã yêu cầu thành các năng lực có thể kiểm tra, ví dụ compute, network, storage, identity, data service, observability và policy.

Một yêu cầu có thể dùng một module tổng hợp hoặc nhiều module nhỏ. Lựa chọn phụ thuộc vào ranh giới ownership, khả năng tái sử dụng, trạng thái quản lý và cách xử lý lỗi. Không nên chia nhỏ chỉ vì có thể tạo nhiều module; mỗi ranh giới cần có lý do vận hành rõ ràng.

## 2. Thu thập và chuẩn hóa yêu cầu tài nguyên

Trước khi ánh xạ, cần có một request contract đủ rõ để xác định loại tài nguyên, môi trường, chủ sở hữu và yêu cầu chất lượng. Form tự phục vụ nên hỏi những thông tin mà người dùng hiểu được, đồng thời dùng metadata từ service catalog để giảm nhập lại.

### 2.1. Các nhóm thông tin đầu vào

| Nhóm | Trường ví dụ | Mục đích |
|---|---|---|
| Ngữ cảnh sản phẩm | `serviceId`, `projectId`, `purpose` | Biết tài nguyên phục vụ ứng dụng hoặc công việc nào |
| Ownership | `ownerTeam`, `technicalOwner` | Xác định người chịu trách nhiệm và kênh hỗ trợ |
| Môi trường | `environment`, `region`, `zonePreference` | Chọn profile triển khai và phạm vi dữ liệu |
| Loại năng lực | `capability`, `engine`, `interface` | Xác định dịch vụ cần cung cấp |
| Quy mô | `sizeProfile`, `expectedLoad`, `storageCapacity` | Chọn tier tài nguyên phù hợp |
| Độ tin cậy | `criticality`, `availabilityProfile`, `recoveryProfile` | Áp dụng cấu hình dự phòng, backup và hỗ trợ |
| Bảo vệ dữ liệu | `dataClassification`, `retentionProfile` | Chọn mã hóa, lưu giữ và vùng triển khai phù hợp |
| Kết nối | `consumers`, `networkExposure` | Xác định workload nào được phép truy cập |
| Chi phí | `costCenter`, `budgetProfile`, `ttl` | Phân bổ chi phí và quản lý vòng đời |

Không phải request nào cũng cần tất cả trường. Một database development có thể dùng profile mặc định theo nhóm; một database production có criticality cao cần thêm thông tin về tải, recovery và phân loại dữ liệu. Hãy dùng schema có điều kiện theo capability và môi trường thay vì một biểu mẫu dài giống nhau cho mọi loại tài nguyên.

### 2.2. Phân biệt yêu cầu bắt buộc với lựa chọn tùy chọn

Request contract nên chỉ rõ:

- Trường bắt buộc để xác định tài nguyên và owner.
- Trường có giá trị mặc định an toàn.
- Trường người dùng được phép lựa chọn trong danh mục đã hỗ trợ.
- Trường chỉ được thay đổi bởi đội nền tảng hoặc người có thẩm quyền.
- Trường được suy ra từ service catalog hoặc policy context.

Ví dụ, người dùng có thể chọn `databaseProfile: small-development` thay vì nhập số CPU, memory, disk IOPS và cấu hình backup. Nền tảng ánh xạ profile thành thông số kỹ thuật đã được kiểm tra. Nếu người dùng cần cấu hình ngoài danh mục, workflow có thể yêu cầu giải trình hoặc đi theo quy trình ngoại lệ.

### 2.3. Chuẩn hóa đơn vị và giá trị

Các giá trị đầu vào cần có định nghĩa thống nhất. Dung lượng phải có đơn vị, thời gian phải có múi giờ hoặc quy ước rõ, tên môi trường và criticality phải dùng enum đã định nghĩa. Không nên để cùng một trường có lúc nhận `small`, lúc nhận `2x`, lúc nhận `db.m6.large` mà không có schema phân biệt.

Việc chuẩn hóa cũng bao gồm kiểm tra tên, ký tự, giới hạn độ dài, vùng được phép và giá trị trùng. Dữ liệu được chuẩn hóa trước khi tạo fingerprint hoặc gọi module giúp giảm xung đột và tăng tính lặp an toàn.

## 3. Xây dựng lớp capability và resource profile

Lớp capability diễn đạt năng lực mà sản phẩm cần, không phụ thuộc vào cách một nhà cung cấp cụ thể triển khai. Resource profile là một lựa chọn được quản lý cho capability đó, chứa các thông số và chính sách đã được nền tảng kiểm tra.

### 3.1. Capability catalog

Một capability catalog có thể chứa các nhóm như:

| Capability | Kết quả cung cấp | Các profile có thể có |
|---|---|---|
| `compute.application` | Nơi chạy workload ứng dụng | `http-standard`, `worker-standard`, `batch-large` |
| `data.postgresql` | Database tương thích PostgreSQL | `development-small`, `production-ha`, `temporary-test` |
| `messaging.queue` | Hàng đợi message | `standard`, `high-throughput`, `durable` |
| `storage.object` | Lưu trữ object | `temporary`, `standard`, `archive` |
| `network.private-connectivity` | Kết nối riêng giữa workload và dịch vụ | `same-environment`, `cross-zone`, `restricted` |
| `identity.workload` | Danh tính và quyền cho workload | `application-runtime`, `job-runtime`, `read-only-consumer` |
| `observability.service` | Tín hiệu và công cụ quan sát | `standard-service`, `critical-service`, `batch-job` |

Tên capability mô tả kết quả hoặc giao diện được cung cấp. Nó không nên chứa tên module Terraform hoặc tên sản phẩm cloud nếu không cần thiết. Điều này cho phép nhiều implementation đáp ứng cùng một contract.

### 3.2. Resource profile đóng gói lựa chọn an toàn

Một profile có thể xác định:

- Kích thước hoặc tier tài nguyên.
- Mức sẵn sàng và dự phòng.
- Backup, retention và recovery policy.
- Network exposure và danh sách consumer.
- Quy tắc mã hóa và quản lý secrets.
- Giới hạn quota và cost ceiling.
- TTL hoặc điều kiện gia hạn.
- Mức hỗ trợ và thông tin owner.

Ví dụ, `production-ha` có thể yêu cầu nhiều zone, backup được kiểm tra, private network, cảnh báo và quy trình restore. `development-small` có thể dùng shared service hoặc tài nguyên nhỏ hơn, có TTL và dữ liệu giả. Tên profile chỉ hữu ích khi định nghĩa và hành vi của nó được version hóa.

### 3.3. Một capability có thể có nhiều provider

Cùng một capability có thể được đáp ứng bởi:

- Module IaC tạo tài nguyên riêng trong cloud.
- Dịch vụ nội bộ cung cấp tài nguyên dùng chung qua API.
- Nhà cung cấp managed service được tổ chức tích hợp.
- Một module composition gọi nhiều module con.

Lựa chọn provider dựa trên environment, region, data classification, criticality, quota, chi phí, mức hỗ trợ và khả năng vận hành. Người dùng không nên phải tự chọn provider nếu đây là quyết định kiến trúc thuộc trách nhiệm nền tảng.

## 4. Phân biệt module IaC với dịch vụ cung cấp tài nguyên

Module IaC và provisioning service đều có thể tạo tài nguyên, nhưng chúng cung cấp abstraction và chịu trách nhiệm ở các lớp khác nhau.

### 4.1. Module IaC

Module IaC đóng gói một tập tài nguyên và cấu hình liên quan thành giao diện tái sử dụng. Ví dụ module `private-postgresql` có thể tạo database instance, subnet association, security group, parameter group, backup configuration và output connection reference.

Một module tốt có:

- Inputs được định kiểu và mô tả rõ.
- Defaults an toàn và validation cho giá trị quan trọng.
- Outputs ổn định, không xuất secret thô.
- Version được quản lý và có changelog.
- Ownership và tài liệu hỗ trợ.
- Kiểm thử plan, policy và hành vi triển khai.
- Quy ước state, import, update và destroy.

Module IaC phù hợp khi đội nền tảng cần kiểm soát cấu hình hạ tầng, muốn tái sử dụng các thành phần đã chuẩn hóa và có hệ thống thực thi IaC cùng state management.

### 4.2. Dịch vụ cung cấp tài nguyên (provisioning service)

Provisioning service cung cấp API hoặc workflow ở mức cao hơn để người dùng yêu cầu năng lực. Dịch vụ có thể gọi IaC, cloud API, hệ thống nội bộ hoặc nhà cung cấp managed service ở phía sau.

Nó thường chịu trách nhiệm:

- Xác thực request và actor.
- Kiểm tra quyền, quota và policy.
- Chọn provider hoặc resource profile.
- Điều phối nhiều bước và xử lý bất đồng bộ.
- Lưu operation state, resource ID và audit history.
- Retry, reconciliation và cleanup.
- Trả kết quả theo contract ổn định cho portal, CLI hoặc API client.

Provisioning service phù hợp khi cần gom nhiều implementation, hỗ trợ workflow dài, áp dụng chính sách tập trung hoặc cung cấp cùng một giao diện cho nhiều loại client.

### 4.3. So sánh và kết hợp

| Khía cạnh | Module IaC | Provisioning service |
|---|---|---|
| Abstraction | Tập trung vào cấu hình và tài nguyên hạ tầng | Tập trung vào yêu cầu và kết quả sản phẩm |
| Người gọi | Pipeline, IaC runner hoặc module composition | Portal, CLI, API hoặc workflow khác |
| State | Thường gắn với IaC state backend | Operation/resource state và lịch sử yêu cầu |
| Policy | Validation, policy-as-code và guardrail ở tầng IaC | Authorization, quota, approval và mapping policy ở tầng request |
| Điều phối | Có thể dùng module composition và pipeline | Có thể điều phối nhiều provider, bước và phê duyệt |
| Vòng đời | Plan, apply, refresh, import, destroy | Request, provision, update, reconcile, decommission |
| Phạm vi lỗi | Thường gắn với một lần thực thi IaC | Có thể tổng hợp lỗi từ nhiều hệ thống và compensation |

Hai loại này thường bổ sung cho nhau. Provisioning service nhận yêu cầu sản phẩm, kiểm tra và chọn resource profile; sau đó gọi module IaC đã version hóa để tạo tài nguyên. Với một dịch vụ nội bộ có API riêng, provisioning service có thể gọi trực tiếp API đó thay vì chạy IaC.

## 5. Xây dựng quy tắc ánh xạ yêu cầu sang implementation

Mapping layer nhận request đã chuẩn hóa, xác định capability cần có, chọn profile và provider, sau đó tạo execution plan. Quy tắc cần minh bạch, có thể kiểm tra và quản lý phiên bản.

### 5.1. Các chiều đầu vào cho mapping

Một mapping rule có thể xét:

- Loại capability và profile được yêu cầu.
- Môi trường, region và data residency.
- Criticality, availability target và recovery profile.
- Data classification và retention requirement.
- Owner, project, cost center và quota.
- Provider availability và mức hỗ trợ.
- Dependency đã có, chẳng hạn network hoặc identity.
- Policy version và thời điểm áp dụng.

Không nên chọn provider chỉ dựa trên một trường như environment. Một database production có dữ liệu nhạy cảm có thể cần provider hoặc cấu hình khác với database production dùng dữ liệu không nhạy cảm.

### 5.2. Thứ tự xử lý mapping

Một quy trình có thể gồm:

1. Xác thực schema và chuẩn hóa request.
2. Lấy context từ service catalog, identity và policy engine.
3. Phân rã yêu cầu sản phẩm thành capability cần thiết.
4. Xác định profile phù hợp với môi trường và yêu cầu chất lượng.
5. Lọc provider theo region, data classification, quota và mức hỗ trợ.
6. Chọn implementation theo policy và ưu tiên đã công bố.
7. Tạo dependency graph và execution plan.
8. Chạy policy validation, cost estimate và approval nếu cần.
9. Gửi plan đến IaC runner hoặc provisioning provider.
10. Theo dõi operation và ghi kết quả vào resource catalog.

### 5.3. Thứ tự ưu tiên khi có nhiều implementation

Nếu nhiều provider cùng đáp ứng capability, cần có quy tắc chọn rõ. Ví dụ:

1. Loại bỏ provider không đáp ứng policy hoặc data residency.
2. Loại bỏ provider không có quota hoặc không được hỗ trợ ở region.
3. Ưu tiên provider chuẩn đã có owner, monitoring và runbook.
4. So sánh cost profile và yêu cầu hiệu năng.
5. Áp dụng lựa chọn mặc định theo environment hoặc workload archetype.
6. Chuyển sang exception path nếu không có lựa chọn phù hợp.

Không nên âm thầm chọn provider thay thế khi nó làm thay đổi vị trí dữ liệu, SLA, chi phí hoặc mô hình bảo mật. Nếu fallback ảnh hưởng đến yêu cầu sản phẩm, cần báo rõ hoặc yêu cầu người có thẩm quyền xác nhận.

### 5.4. Mapping phải có phiên bản

Mapping rule và profile có thể thay đổi theo thời gian. Một request cần ghi lại phiên bản rule, profile, module và provider đã dùng để có thể giải thích tại sao tài nguyên được tạo theo cấu hình đó.

Khi cập nhật mapping, cần xem xét các request mới và tài nguyên hiện có. Không nên tự động chuyển mọi tài nguyên đang chạy sang provider mới chỉ vì default profile đã thay đổi. Migration cần là một workflow riêng có đánh giá tác động.

## 6. Thiết kế contract giữa request, mapping và provider

Contract là ranh giới giúp portal và client không phụ thuộc vào chi tiết triển khai. Nó cần ổn định, có version và diễn đạt được cả kết quả thành công lẫn lỗi.

### 6.1. Ví dụ request contract ở cấp sản phẩm

```yaml
apiVersion: platform.example.io/v1
kind: ResourceRequest
metadata:
  requestId: req-2026-0412
spec:
  serviceId: orders-api
  ownerTeam: team-order-platform
  environment: development
  capability: data.postgresql
  profile: development-small
  purpose: integration-testing
  consumers:
    - orders-api
  dataClassification: internal
  costCenter: CC-ORDERS
```

Request này mô tả nhu cầu PostgreSQL cho môi trường development. Nó không chứa tên subnet, security group hoặc loại instance cụ thể. Những thông số đó thuộc mapping profile và implementation.

### 6.2. Ví dụ mapping record

```yaml
apiVersion: platform.example.io/v1
kind: CapabilityBinding
metadata:
  name: postgresql-development-small
spec:
  capability: data.postgresql
  profile: development-small
  match:
    environments: [development]
    dataClassifications: [public, internal]
    regions: [region-a, region-b]
  implementation:
    type: iac-module
    provider: cloud-platform-a
    module: platform-modules/managed-postgresql
    version: 3.4.1
  policyProfile: database-development
  outputs:
    - resourceId
    - connectionSecretRef
    - endpointReference
```

Đây là cấu trúc minh họa, không phải schema chuẩn của một công cụ cụ thể. Mapping record nên được kiểm tra trước khi publish và chỉ tham chiếu module/provider đã được phê duyệt.

### 6.3. Output contract

Kết quả nên cung cấp những thông tin mà ứng dụng cần để sử dụng tài nguyên:

- `resourceId`: định danh ổn định ở hệ thống đích.
- `capability` và `profile`: năng lực đã cấp và profile thực tế.
- `endpointReference`: tham chiếu đến endpoint hoặc cấu hình kết nối phù hợp.
- `secretReference`: tham chiếu đến secrets manager, không phải secret value.
- `owner`, `environment`, `lifecycle` và metadata catalog.
- `operationId`, trạng thái, thời điểm hoàn tất và các cảnh báo liên quan.

Không trả credential, private key hoặc secret thô trong response. Ứng dụng nên lấy bí mật bằng workload identity từ hệ thống quản lý secrets theo quyền đã cấp.

### 6.4. Tương thích ngược

Khi thay module hoặc provider, hãy giữ output contract ổn định nếu có thể. Nếu thay đổi có thể phá vỡ client, cần version API hoặc contract mới, thời gian chuyển tiếp và hướng dẫn migration. Không đổi ý nghĩa của một trường hiện có mà không đổi version hoặc công bố rõ.

## 7. Composition: ánh xạ một yêu cầu thành nhiều module có phụ thuộc

Nhiều yêu cầu sản phẩm cần nhiều capability phối hợp. Ví dụ, môi trường cho một API có thể cần compute, network, identity, secrets, database, observability và DNS. Các module có thể chạy tuần tự hoặc song song tùy dependency.

### 7.1. Biểu diễn dependency graph

```mermaid
flowchart TD
    A[Product request: orders-api environment] --> B[Validate owner, environment and policy]
    B --> C[Network capability]
    B --> D[Workload identity]
    C --> E[Database capability]
    D --> E
    C --> F[Compute capability]
    D --> F
    E --> G[Secret reference and access binding]
    F --> H[Observability integration]
    G --> H
    H --> I[Register resources in service catalog]
```

Sơ đồ là ví dụ đơn giản. Trong triển khai thực tế, một số module có thể phụ thuộc vào network ID, identity ID hoặc policy result. Những phụ thuộc này cần được biểu diễn rõ trong execution plan thay vì dựa vào thứ tự gọi ngầm.

### 7.2. Quy tắc thiết kế module composition

- Một module nên có trách nhiệm đủ rõ và outputs có ý nghĩa.
- Không để module con tự tạo lại tài nguyên dùng chung nếu có thể tham chiếu capability đã tồn tại.
- Xác định module nào sở hữu state của tài nguyên và module nào chỉ tiêu thụ output.
- Không truyền secret value qua output hoặc log của module.
- Tách resource provisioning khỏi các thao tác chỉ cập nhật metadata nếu vòng đời và owner khác nhau.
- Xác định thứ tự destroy hoặc compensation ngược với dependency graph.
- Ghi nhận resource ID sau từng bước để phục hồi khi composition thất bại giữa chừng.

### 7.3. Tránh tạo module tổng hợp quá lớn

Một module `create-everything` có thể tiện lúc đầu nhưng khó tái sử dụng và nâng cấp. Khi module tạo repository, network, database, IAM, pipeline và dashboard trong cùng state, thay đổi một thành phần có thể ảnh hưởng toàn bộ vòng đời.

Nên tách theo capability hoặc ranh giới ownership có lý do rõ ràng, sau đó dùng provisioning workflow để phối hợp. Ngược lại, cũng không nên tạo module cho từng resource nhỏ nếu việc đó làm tăng số state, dependency và gánh nặng vận hành mà không đem lại khả năng tái sử dụng.

## 8. Ví dụ module IaC và cách sử dụng an toàn

Ví dụ sau minh họa một module PostgreSQL được gọi từ một lớp composition. Cú pháp gần với Terraform; tên provider, module source và giá trị chỉ là ví dụ, cần điều chỉnh theo nền tảng thực tế.

```hcl
module "orders_database" {
  source  = "registry.example.internal/platform/managed-postgresql/cloud-a"
  version = "3.4.1"

  name_prefix       = "orders-dev"
  environment       = "development"
  owner_team        = "team-order-platform"
  network_id        = module.application_network.network_id
  subnet_ids        = module.application_network.private_subnet_ids
  workload_identity = module.orders_identity.identity_id

  size_profile      = "development-small"
  backup_profile    = "development"
  deletion_protection = false

  tags = {
    managed_by  = "internal-developer-platform"
    service_id  = "orders-api"
    project_id  = var.project_id
    cost_center = "CC-ORDERS"
  }
}
```

Một số điểm cần chú ý:

- Module version được pin để cùng một request không vô tình dùng implementation khác sau khi registry cập nhật.
- Network và identity được truyền qua output của module khác, tránh tạo lại tài nguyên dùng chung.
- `size_profile` và `backup_profile` được chọn từ danh mục đã định nghĩa.
- Tag giúp truy vết ownership và phân bổ chi phí.
- `deletion_protection` cần được xác định theo môi trường và policy; không nên để người dùng production tự tắt bảo vệ.

### 8.1. Inputs và outputs phải có contract rõ

Module nên validate các giá trị như environment, profile và owner. Output có thể gồm resource ID, endpoint reference và metadata, nhưng tránh xuất password hoặc secret value.

Ví dụ output tham chiếu:

```hcl
output "database_resource_id" {
  description = "Stable identifier of the provisioned database"
  value       = cloud_database_instance.this.id
}

output "database_endpoint" {
  description = "Private endpoint for authorized workloads"
  value       = cloud_database_instance.this.endpoint
}

output "connection_secret_ref" {
  description = "Reference to the managed secret, not the secret value"
  value       = module.database_secret.secret_reference
}
```

Tên resource và module trong ví dụ mang tính minh họa. Module thực tế cần tuân theo provider schema, secret handling và policy của tổ chức.

### 8.2. Quản lý IaC state

State backend cần được quản lý với quyền truy cập tối thiểu, encryption, locking hoặc cơ chế concurrency tương đương và backup phù hợp. Mỗi state nên có ownership và phạm vi tài nguyên rõ để tránh hai workflow cùng quản lý một resource.

Không lưu state trong repository công khai hoặc artifact không được bảo vệ. State có thể chứa metadata nhạy cảm và trong một số trường hợp chứa giá trị bí mật dù output không hiển thị chúng. Quyền đọc state cần được kiểm soát chặt hơn quyền xem plan thông thường.

## 9. Chọn giữa module IaC, shared service và provider API

Không phải mọi capability đều cần một module IaC mới. Đôi khi dịch vụ dùng chung đã cung cấp API tự phục vụ phù hợp hơn; đôi khi provider API được gọi trực tiếp trong workflow là cách đơn giản nhất.

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Tạo một tập tài nguyên cloud có cấu hình chuẩn | Module IaC | Tái sử dụng, versioning và quản lý state |
| Cấp database từ nền tảng dữ liệu dùng chung | Shared provisioning service | Provider service đã quản lý cluster, quota và vòng đời |
| Cấp namespace theo policy của cluster | Internal API hoặc module chuyên biệt | Có thể tận dụng control plane hiện có và ownership rõ |
| Điều phối nhiều provider cùng lúc | Provisioning service/workflow | Cần state, dependency, retry, approval và compensation |
| Một thao tác đơn giản có API đồng bộ, không có state phức tạp | Provider API qua adapter | Tránh tạo abstraction quá mức |
| Cần cùng capability trên nhiều cloud hoặc region | Capability contract với nhiều binding | Tách nhu cầu sản phẩm khỏi implementation cụ thể |

### 9.1. Các tiêu chí lựa chọn

Hãy đánh giá:

- Ai sở hữu resource và state lâu dài?
- Hệ thống nào có source of truth cho resource?
- Có cần điều phối nhiều bước hoặc chờ phê duyệt không?
- Có cần retry, reconciliation, compensation hoặc cleanup không?
- Provider API có ổn định và hỗ trợ idempotency không?
- Module có thể được kiểm thử và nâng cấp độc lập không?
- Có cần hỗ trợ nhiều provider hoặc môi trường không?
- Chi phí vận hành và độ phức tạp của abstraction có tương xứng không?

Tránh xây provisioning service chỉ để bọc một API đơn giản nếu không có nhu cầu về policy, workflow hoặc contract dùng chung. Ngược lại, không nên gọi provider trực tiếp từ giao diện nếu thao tác cần quyền đặc biệt, nhiều bước và khả năng phục hồi.

## 10. Policy, security và cost trong mapping

Mapping layer là điểm quan trọng để áp dụng guardrail trước khi tài nguyên được tạo. Việc kiểm tra không chỉ dựa trên dữ liệu người dùng nhập mà còn cần context từ identity, catalog, environment và policy engine.

### 10.1. Kiểm tra trước khi chọn implementation

Ví dụ các điều kiện:

| Điều kiện | Kiểm tra |
|---|---|
| Owner | Team tồn tại và actor được phép yêu cầu tài nguyên cho team đó |
| Environment | Actor có quyền tạo tài nguyên ở môi trường được yêu cầu |
| Criticality | Profile có đáp ứng yêu cầu độ tin cậy đã khai báo không |
| Data classification | Region/provider có được phép lưu trữ loại dữ liệu đó không |
| Network | Consumer và exposure có tuân theo segmentation policy không |
| Quota | Project/team còn hạn mức tài nguyên và ngân sách phù hợp không |
| Lifecycle | Tài nguyên hoặc profile đích còn được hỗ trợ không |
| Provider | Provider có sẵn sàng và được phê duyệt cho capability này không |

### 10.2. Tính chi phí trước khi provision

Mapping có thể tạo estimate dựa trên profile, region, thời lượng sử dụng và các thành phần phụ thuộc. Estimate cần nêu giả định, chẳng hạn thời gian chạy, dung lượng lưu trữ hoặc lưu lượng truyền dữ liệu.

Với tài nguyên tạm thời, TTL có thể ảnh hưởng đáng kể đến chi phí. Với production, cần xem xét chi phí dự phòng, backup, replication và observability. Không nên chỉ tính giá của tài nguyên chính mà bỏ qua network, storage, log hoặc data transfer.

### 10.3. Không để mapping trở thành cách vượt guardrail

Người dùng không nên có thể gửi `provider`, `moduleSource`, `roleArn`, `subnetId` hoặc policy document tùy ý để bỏ qua lựa chọn được nền tảng kiểm tra. Nếu cần cấu hình nâng cao, hãy đưa nó vào profile được hỗ trợ hoặc exception workflow có phê duyệt.

Mapping registry cần được bảo vệ như code triển khai hạ tầng. Chỉ người có quyền mới được thay module version, provider binding, policy profile hoặc default. Thay đổi cần review, test và audit.

## 11. Thực thi, theo dõi và phục hồi provisioning

Sau khi mapping tạo execution plan, provisioning workflow cần thực thi có kiểm soát. Hạ tầng thường được cấp phát bất đồng bộ và có thể thất bại giữa chừng.

### 11.1. Plan trước khi apply

Một quy trình IaC có thể gồm:

1. Chuẩn hóa request và lấy mapping version.
2. Render inputs cho module hoặc composition.
3. Kiểm tra schema, policy và quyền.
4. Tạo plan hoặc preview thay đổi.
5. Đánh giá chi phí và yêu cầu phê duyệt nếu cần.
6. Thực hiện apply bằng identity của workflow.
7. Lưu resource IDs và outputs an toàn.
8. Cập nhật catalog và trả kết quả cho client.

Plan cần được gắn với version của module, provider, policy và request fingerprint. Nếu đầu vào hoặc policy thay đổi giữa lúc plan và apply, workflow cần xác định có phải tạo plan mới hay xin phê duyệt lại.

### 11.2. Trạng thái operation

Một operation có thể sử dụng các trạng thái:

`accepted` → `validating` → `planning` → `awaiting_approval` → `provisioning` → `verifying` → `succeeded`.

Các nhánh lỗi có thể chuyển sang `retrying`, `failed`, `compensating`, `cleanup_pending` hoặc `cancelled` tùy kết quả và khả năng phục hồi. Không nên báo `succeeded` ngay khi lệnh IaC trả về nếu các bước xác minh, đăng ký catalog hoặc kiểm tra kết nối chưa hoàn tất.

### 11.3. Idempotency và chống tạo trùng

Request có thể được gửi lại do client timeout hoặc người dùng bấm nhiều lần. API nên hỗ trợ idempotency key và ràng buộc key với actor, capability và payload đã chuẩn hóa. Các bước provider cần resource ID hoặc external reference để có thể tra cứu kết quả khi response bị mất.

Idempotency ở request tổng thể không thay thế idempotency ở từng bước. Workflow cần lưu checkpoint, kiểm tra tài nguyên hiện có và tránh tạo trùng khi worker khởi động lại.

### 11.4. Drift detection và reconciliation

IaC state hoặc resource catalog có thể khác trạng thái thực tế nếu tài nguyên bị thay đổi ngoài workflow. Reconciliation cần so sánh desired state, recorded state và observed state, sau đó quyết định:

- Cập nhật metadata nếu thay đổi hợp lệ và nguồn có thẩm quyền xác nhận.
- Đề xuất apply để đưa tài nguyên về cấu hình mong muốn.
- Chuyển người owner xem xét nếu thay đổi có chủ ý.
- Cảnh báo khi phát hiện drift liên quan đến bảo mật hoặc chi phí.

Không tự động ghi đè mọi thay đổi thủ công mà chưa xác định ownership và chính sách. Một số thay đổi có thể là hotfix hoặc hoạt động khẩn cấp cần được nhập lại vào IaC sau đó.

### 11.5. Cleanup và decommission

Mapping nên xác định từ đầu cách cập nhật và xóa tài nguyên. Khi một capability không còn cần thiết, workflow phải kiểm tra dependency, retention, backup, data owner và deletion protection. Destroy IaC không đồng nghĩa được phép xóa dữ liệu; quyết định decommission cần có policy riêng.

## 12. Ví dụ end-to-end: cấp môi trường cho orders-api

Giả sử một lập trình viên chọn “Tạo môi trường development cho orders-api” trong portal. Họ yêu cầu API runtime, PostgreSQL nhỏ, queue và observability cơ bản.

### 12.1. Request ở cấp sản phẩm

```yaml
apiVersion: platform.example.io/v1
kind: ApplicationEnvironmentRequest
metadata:
  requestId: req-orders-dev-1042
spec:
  serviceId: orders-api
  ownerTeam: team-order-platform
  environment: development
  region: region-a
  workload:
    type: http-api
    profile: api-standard
  resources:
    - capability: data.postgresql
      profile: development-small
    - capability: messaging.queue
      profile: standard
    - capability: observability.service
      profile: standard-service
  dataClassification: internal
  costCenter: CC-ORDERS
  ttl: 30d
```

Người dùng mô tả workload và các capability cần có. Họ không phải tự chọn instance type, subnet, security group hoặc tên module.

### 12.2. Mapping và execution plan

Mapping layer kiểm tra service owner, environment, region, data classification, quota và TTL. Sau đó chọn các binding đã được hỗ trợ:

| Capability | Profile | Implementation minh họa | Phụ thuộc |
|---|---|---|---|
| `network.private-connectivity` | `development-private` | Module IaC network hoặc network service dùng chung | Project/environment context |
| `identity.workload` | `application-runtime` | Workload identity service | Service owner và trust policy |
| `compute.application` | `api-standard` | Module runtime hoặc application platform API | Network và identity |
| `data.postgresql` | `development-small` | Module managed PostgreSQL hoặc shared database API | Network, identity và quota |
| `messaging.queue` | `standard` | Messaging provisioning service | Identity và network policy |
| `observability.service` | `standard-service` | Observability onboarding API | Service metadata và workload ID |

Execution plan biểu diễn các phụ thuộc để workflow chạy đúng thứ tự. Một số thành phần độc lập có thể được cấp song song; database và queue chỉ được mở kết nối sau khi network và identity đã sẵn sàng.

### 12.3. Thực thi và đăng ký kết quả

Workflow tạo operation ID, kiểm tra policy, chạy plan, xin phê duyệt nếu cần và thực thi các binding. Mỗi provider trả về resource ID hoặc reference. Provisioning service lưu kết quả, kiểm tra kết nối, đăng ký tài nguyên vào catalog và trả cho portal:

- Trạng thái operation và các bước đã hoàn tất.
- Resource IDs và profile thực tế đã được cấp.
- Endpoint hoặc secret reference cần cho workload.
- Owner, TTL, cost metadata và thông tin hỗ trợ.
- Cảnh báo hoặc bước người dùng cần hoàn tất tiếp theo.

Nếu database được tạo nhưng queue provisioning thất bại, workflow không được tạo lại database khi retry. Nó cần tiếp tục từ checkpoint, hoặc thực hiện compensation theo policy nếu request bị hủy. Resource ID của database phải được lưu trước khi chạy bước tiếp theo.

### 12.4. Khi cần thay đổi provider

Giả sử shared database service được chọn thay module IaC cho PostgreSQL development. Nếu output contract vẫn trả `resourceId`, `endpointReference`, `secretReference`, owner và lifecycle theo cùng schema, application workflow có thể không cần thay đổi. Mapping binding và adapter thay đổi implementation ở phía sau.

Nếu provider mới thay đổi semantics như backup, network exposure hoặc thời hạn lưu giữ, contract/profile cần thể hiện khác biệt và có đánh giá tác động trước khi chuyển các request mới sang provider đó.

## 13. Kiểm thử mapping và module trước khi đưa vào danh mục

Một mapping sai có thể tạo tài nguyên ở sai region, áp dụng sai profile hoặc cấp quyền quá rộng. Vì vậy, cần kiểm tra cả schema, module, policy và hành vi end-to-end.

### 13.1. Kiểm thử schema và rule

- Request thiếu owner hoặc capability phải bị từ chối với lỗi rõ ràng.
- Profile không tồn tại hoặc đã deprecated không được chọn cho request mới.
- Data classification không tương thích với region/provider phải bị chặn.
- Quota vượt giới hạn phải trả kết quả phù hợp và không tạo side effect.
- Mapping có nhiều binding trùng hoặc không xác định được thứ tự phải thất bại trước khi provision.

### 13.2. Kiểm thử module IaC

- Validate input và default.
- Kiểm tra plan trong môi trường thử nghiệm.
- Kiểm tra output contract và không lộ secret.
- Kiểm tra upgrade giữa các version được hỗ trợ.
- Kiểm tra destroy hoặc import theo policy.
- Kiểm tra policy-as-code và các trường hợp bị từ chối.

### 13.3. Kiểm thử tích hợp và phục hồi

- Provider timeout sau khi đã tạo tài nguyên.
- Worker restart giữa hai bước composition.
- Request lặp với cùng idempotency key.
- Mapping version thay đổi giữa plan và apply.
- Một module thành công, module tiếp theo thất bại.
- Resource bị thay đổi ngoài IaC và cần reconciliation.
- Cleanup bị chặn do dependency hoặc retention policy.

Mục tiêu kiểm thử là bảo đảm không tạo tài nguyên trùng, không mất dấu resource ID, không vượt guardrail và mọi trạng thái thất bại đều có owner cùng hành động tiếp theo.

## 14. Quản trị registry module và mapping

Module registry, capability catalog và mapping rules là thành phần sản phẩm của IDP. Chúng cần được quản lý như code có vòng đời, owner và quy trình phát hành.

### 14.1. Metadata cho module

Mỗi module nên công bố:

- Tên, capability, mô tả và use case được hỗ trợ.
- Version và compatibility matrix.
- Inputs, outputs, defaults và validation.
- Provider, region và environment hỗ trợ.
- Owner, support channel và runbook.
- Policy profile và yêu cầu bảo mật.
- Chi phí tham khảo và giới hạn tài nguyên.
- Deprecation date hoặc trạng thái hỗ trợ.

### 14.2. Quy trình thay đổi

Thay đổi module hoặc mapping có thể ảnh hưởng nhiều dịch vụ. Quy trình nên gồm review code, test plan, policy check, kiểm thử integration, changelog và rollout có kiểm soát. Với thay đổi phá vỡ contract, cần version mới và migration guidance.

Không nên tự động nâng tất cả module version trong mọi project chỉ vì registry có bản mới. Tài nguyên hiện hữu có thể cần kế hoạch nâng cấp theo criticality, compatibility và owner approval.

### 14.3. Quản lý lựa chọn cũ

Khi module hoặc provider không còn được hỗ trợ:

1. Đánh dấu `deprecated` và chặn request mới nếu cần.
2. Công bố lựa chọn thay thế và thời hạn.
3. Tìm tài nguyên hiện có đang dùng binding cũ.
4. Thông báo owner và cung cấp migration path.
5. Theo dõi adoption và ngoại lệ còn tồn tại.
6. Chỉ retire khi đã xử lý phụ thuộc và trách nhiệm vận hành.

## 15. Đo lường chất lượng ánh xạ và cấp phát

Đội nền tảng cần biết mapping có đáp ứng đúng yêu cầu hay không, đồng thời có thể duy trì danh mục module và provider với chi phí hợp lý.

| Khía cạnh | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Mapping accuracy | Tỷ lệ request được ánh xạ đúng capability/profile ngay lần đầu | Đánh giá chất lượng schema và rule |
| Provisioning lead time | Thời gian từ request đến resource ready | Đánh giá toàn bộ quy trình cấp phát |
| Provisioning success | Tỷ lệ operation hoàn tất theo capability/provider | Phát hiện provider hoặc module thiếu ổn định |
| Policy rejection | Tỷ lệ request bị chặn theo từng policy reason | Nhận diện form khó hiểu hoặc nhu cầu ngoài danh mục |
| Drift rate | Số tài nguyên có observed state khác desired state | Đánh giá quản lý cấu hình và nguồn thay đổi |
| Duplicate resource rate | Tỷ lệ tạo trùng do retry hoặc request lặp | Đánh giá idempotency và reconciliation |
| Unit cost | Chi phí theo capability/profile và thời gian sử dụng | Đánh giá hiệu quả tài nguyên |
| Module adoption | Số service/project dùng từng module version | Hỗ trợ quyết định duy trì hoặc retire |
| Manual intervention | Tỷ lệ workflow cần đội nền tảng can thiệp | Đánh giá mức tự phục vụ và độ trưởng thành |

Không nên tối ưu chỉ số thời gian bằng cách bỏ kiểm tra policy hoặc giảm mức dự phòng không phù hợp. Hãy đọc chỉ số cùng criticality, môi trường, data classification và kết quả vận hành thực tế.

## 16. Những sai lầm thường gặp

- **Đưa chi tiết cloud vào form người dùng:** làm người dùng phải hiểu implementation và tăng nguy cơ chọn sai. Hãy yêu cầu theo capability/profile.
- **Ánh xạ trực tiếp một tính năng sang một module:** bỏ qua các capability phụ thuộc như identity, network, backup và observability.
- **Gắn chặt capability với một provider:** khiến việc thay implementation ảnh hưởng client và golden path. Hãy dùng contract cùng binding có version.
- **Dùng một profile cho mọi môi trường:** development, staging và production có yêu cầu khác nhau về dữ liệu, độ tin cậy, chi phí và bảo vệ.
- **Không quản lý module version:** request giống nhau có thể tạo kết quả khác nhau theo thời điểm. Hãy pin version và ghi mapping version.
- **Trộn IaC state với operation state:** khó xác định resource đã được provider tạo hay workflow đang chờ. Hãy phân biệt nguồn trạng thái và liên kết bằng resource ID.
- **Không lưu outputs sau từng bước:** retry có thể tạo tài nguyên trùng hoặc mất khả năng cleanup. Hãy checkpoint sau mỗi side effect.
- **Cho phép caller truyền provider tùy ý:** có thể vượt policy hoặc tạo tài nguyên ngoài vùng hỗ trợ. Provider binding cần do nền tảng kiểm soát.
- **Bỏ qua drift và ownership:** thay đổi ngoài IaC có thể bị ghi đè hoặc không được phát hiện. Cần reconciliation và quy trình xử lý thay đổi.
- **Không tính chi phí phụ thuộc:** network, log, backup và data transfer có thể chiếm phần đáng kể chi phí tổng.
- **Không có lộ trình retire:** module cũ tiếp tục được sử dụng dù không còn bản vá hoặc owner.

## 17. Checklist thiết kế lớp ánh xạ provisioning

Trước khi đưa một capability vào self-service catalog, hãy xác nhận:

- [ ] Request contract mô tả nhu cầu sản phẩm và không bắt người dùng khai báo chi tiết implementation không cần thiết.
- [ ] Capability và resource profile có định nghĩa, owner và version rõ ràng.
- [ ] Có mapping rule xác định provider theo environment, region, data classification, criticality, quota và policy.
- [ ] Module IaC hoặc provisioning service có contract inputs/outputs ổn định.
- [ ] Module version và mapping version được pin, ghi lại trong operation.
- [ ] Dependency graph và thứ tự tạo/dọn tài nguyên được xác định.
- [ ] Identity, network, secrets, observability và ownership được tính trong resource composition.
- [ ] Policy, cost estimate và approval được thực hiện trước side effect phù hợp.
- [ ] IaC state và operation state có ranh giới cùng quyền truy cập rõ ràng.
- [ ] Có idempotency, checkpoint, retry, reconciliation và cleanup.
- [ ] Output chỉ trả resource ID/reference cần thiết, không lộ secret value.
- [ ] Module và mapping được kiểm thử, review, version hóa và có lộ trình deprecation.
- [ ] Có metrics cho mapping accuracy, lead time, success, drift, duplicate và chi phí.

Ánh xạ yêu cầu sản phẩm với module IaC hoặc provisioning service là lớp chuyển đổi quan trọng của IDP. Khi yêu cầu được mô tả bằng capability và profile, còn implementation được quản lý bằng binding có version, nền tảng có thể thay đổi cách cấp phát mà không buộc mọi ứng dụng thay đổi theo. Kết quả là lập trình viên nhận được tài nguyên phù hợp với công việc, đội nền tảng giữ được kiểm soát về bảo mật và chi phí, và tổ chức có thể mở rộng danh mục hạ tầng theo cách nhất quán, có thể quan sát và vận hành lâu dài.
