# Quản lý tham số được phép tùy biến và cấu hình hạ tầng do nền tảng kiểm soát

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) được vận hành như sản phẩm nội bộ. Developer dùng service catalog, template và self-service API để tạo dịch vụ, xin tài nguyên và triển khai theo lộ trình chuẩn; platform team duy trì chính sách bảo vệ và chất lượng vận hành.

## 1. Bài toán: tự phục vụ đến đâu là đủ?

Nhóm phát triển dịch vụ **invoice-api** muốn tạo môi trường staging. Họ biết ứng dụng cần hai bản sao, bộ nhớ tương đối nhỏ, chỉ nhận cuộc gọi từ những dịch vụ nội bộ và có kho lưu chứng từ. Họ không cần biết ID subnet nào an toàn, khóa mã hóa nào phải sử dụng, tài khoản cloud nào được phép tạo bucket hoặc loại workload identity nào đã được duyệt.

Nếu developer phải nhập tất cả tham số hạ tầng, tự phục vụ sẽ trở thành một giao diện chuyển trách nhiệm vận hành sang người không có đầy đủ ngữ cảnh. Nhưng nếu mọi tham số đều bị khóa, developer lại phải mở ticket mỗi lần tăng số bản sao, thay lớp dung lượng hay thêm một caller hợp lệ.

Bài học này tập trung vào câu hỏi: **tham số nào được phép tùy biến, giá trị nào phải do nền tảng kiểm soát và hệ thống làm sao duy trì ranh giới đó qua portal, API, Git và backend?**

Một thiết kế tốt cho phép developer **mô tả nhu cầu trong phạm vi được hỗ trợ**, đồng thời giữ các quyết định về bảo mật, kiến trúc nền, giới hạn tiêu thụ và vận hành trong quyền kiểm soát của platform team.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân loại tham số theo quyền sở hữu và mức độ tùy biến.
- Thiết kế hợp đồng đầu vào với kiểu dữ liệu, phạm vi hợp lệ, giá trị mặc định, chính sách và tính chất thay đổi.
- Xây quy tắc kết hợp giá trị người dùng nhập với cấu hình do nền tảng quản lý, tránh ghi đè âm thầm.
- Áp dụng kiểm tra xuyên suốt portal, API, GitOps và provisioning backend.
- Xử lý thay đổi, ngoại lệ, drift, lỗi, version và vòng đời của cấu hình.
- Xác định cách kiểm thử, quan sát và đo trải nghiệm developer cho năng lực tự phục vụ.

## 2. Phân biệt tham số sản phẩm với cấu hình hạ tầng

Một **tham số sản phẩm** là đầu vào mà IDP cho phép người dùng khai báo qua một hợp đồng đã công bố; chẳng hạn compute profile **small**, từ hai đến bốn replica hoặc mức lưu dữ liệu 90 ngày. Một **cấu hình hạ tầng** có thể là giá trị kỹ thuật cần để thực hiện nhu cầu đó, như subnet cụ thể, cấu hình IAM, quy tắc mã hóa, loại instance hoặc tên tài nguyên thật.

Hai loại không có quan hệ một-một. Một tham số sản phẩm có thể được ánh xạ thành nhiều cấu hình kỹ thuật; ngược lại một cấu hình do nền tảng kiểm soát có thể phục vụ nhiều dịch vụ.

Ví dụ, developer chọn **exposure: internal**. Nền tảng có thể tạo DNS nội bộ, load balancer private, network policy và mTLS policy; lựa chọn **internal** không cần tiết lộ từng chi tiết này trong request.

### Năm nhóm tham số nên phân loại rõ

| Nhóm | Ai quyết định? | Ví dụ | Quy tắc thiết kế |
|---|---|---|---|
| **Tùy biến trực tiếp trong giới hạn** | Developer có quyền trên dịch vụ | minReplicas, maxReplicas, profile, retentionDays trong khoảng cho phép | Có schema, giới hạn, quota và kiểm tra chéo |
| **Chọn từ preset của nền tảng** | Developer chọn; platform team định nghĩa ý nghĩa | small/medium, internal/public-approved, storage class | Chỉ hiện preset được hỗ trợ tại môi trường tương ứng |
| **Yêu cầu ngoại lệ có phê duyệt** | Developer đề nghị; người có thẩm quyền xét duyệt | Public ingress cho workload đặc thù, quota vượt mức | Có lý do, phạm vi, thời hạn, audit và quyền thu hồi |
| **Nền tảng kiểm soát** | Platform team và policy engine | Subnet, encryption, firewall mặc định, IAM role, KMS key, labels quản trị | Không nhận giá trị tùy ý từ request; có kiểm tra ở backend |
| **Giá trị tính toán hoặc tham chiếu** | Nền tảng sinh ra dựa trên request và trạng thái thực | Resource ID, endpoint, workload identity reference, operation ID | Trả qua status/outputs, không coi là input của developer |

**Bí mật** như mật khẩu, token, private key không phải một nhóm tham số nhập liệu thông thường. IDP nên dùng workload identity và secret manager; khi cần cấu hình bí mật, chỉ nhận **tham chiếu có phân quyền** hoặc sử dụng kênh cấp secret được thiết kế riêng.

Phân loại này có thể thay đổi theo sản phẩm và môi trường. Chẳng hạn, **region** có thể là lựa chọn của developer ở môi trường dev nhưng bị khóa theo chính sách cư trú dữ liệu ở production. Quyền tùy biến vì vậy là một thuộc tính của **capability + environment + principal**, không nên gắn cứng vào tên field rồi áp dụng cho mọi trường hợp.

### Không đánh đồng với cấu hình ứng dụng

IDP còn liên quan đến biến môi trường ứng dụng, feature flag, tham số triển khai, secrets và runtime settings. Chúng không mặc nhiên là **cấu hình hạ tầng**. Cần phân định:

- **Thông số sản phẩm hạ tầng:** “Tôi cần tối đa bốn bản sao”, “Chỉ gọi được service B”.
- **Cấu hình do platform quyết định:** scheduler constraints, khóa mã hóa, default-deny network policy.
- **Cấu hình ứng dụng thuộc team:** feature flag, business timeout, mức log chi tiết của nghiệp vụ.
- **Thông tin bí mật:** được quản lý qua secret manager/vault và quyền sử dụng riêng.

Nếu một biến môi trường ứng dụng có thể ảnh hưởng cơ chế bảo vệ hạ tầng, ví dụ tắt xác thực TLS, không thể coi nó hoàn toàn ngoài policy chỉ vì được đóng gói dưới dạng application config.

## 3. Nguyên tắc thiết kế ranh giới tùy biến

**1. Công bố nhu cầu, không công bố toàn bộ backend.** Input nên mô tả kết quả cần có bằng ngôn ngữ sản phẩm. Chỉ đưa tham số thấp tầng ra ngoài khi đó thực sự là năng lực mà đối tượng sử dụng cần và platform có khả năng hỗ trợ.

**2. Mỗi trường có một chủ sở hữu quyết định.** Có thể một giá trị do developer chọn, một giá trị được platform tính ra; nhưng phải rõ ai được thay đổi giá trị nào và bằng cơ chế nào. Hai controller cùng sở hữu một field sẽ có nguy cơ ghi đè nhau.

**3. Giới hạn phải thực thi được.** Gợi ý trong UI không đủ: API, workflow và backend phải áp dụng schema, chính sách và kiểm tra quyền thích hợp.

**4. Không âm thầm sửa ý định người dùng.** Nếu yêu cầu maxReplicas = 20 nhưng quota chỉ cho 8, nên trả lỗi và phương án khắc phục. Tự chuyển 20 thành 8 rồi báo Ready có thể khiến developer hiểu sai mức phục vụ.

**5. Mặc định an toàn phải rõ nguồn và phiên bản.** Developer cần biết giá trị nào được sinh bởi default và khi nào thay đổi default ảnh hưởng tài nguyên hiện tại.

**6. Khả năng cập nhật là một phần của hợp đồng.** Một field có thể tùy biến khi tạo nhưng không được sửa sau đó; hoặc chỉ được đổi sau migration. Mô tả tính chất này trước khi mở form cho người dùng.

**7. Quan sát được cả mong muốn lẫn kết quả.** Nên phân biệt cấu hình yêu cầu, cấu hình hiệu lực và trạng thái đã áp dụng thực tế.

**8. Ngoại lệ là một đường điều hành chính thức.** Trường hợp hiếm cần thay policy phải có phê duyệt, lý do, thời hạn và cách kiểm tra; không thêm một tùy chọn “advanced” cho phép bỏ qua mọi kiểm soát.

## 4. Lập ma trận tùy biến cho compute, mạng và lưu trữ

Một bước thiết kế khả thi là tổ chức workshop giữa developer representative, platform engineer, security và operations để xây **ma trận ownership**. Dưới đây là ví dụ cho capability cấp phát hạ tầng:

| Chủ đề | Developer được chọn | Platform kiểm soát | Vì sao cần tách |
|---|---|---|---|
| Compute | Profile small/medium, số replica trong quota, loại workload được hỗ trợ | Node pool, image/runtime baseline, placement policy, service account policy | Bảo vệ năng lực và tính nhất quán của cụm |
| Autoscaling | Mức tối thiểu/tối đa và metric được hỗ trợ | Bộ autoscaler, giới hạn trần hệ thống, cấu hình bảo vệ chung | Tránh một dịch vụ chiếm hết tài nguyên |
| Network exposure | Internal hoặc public trong capability được cấp quyền | VPC/subnet, gateway, TLS tối thiểu, WAF, network policy cơ sở | Giữ ranh giới mạng và bảo vệ mặc định |
| Service connectivity | Danh sách caller/đích được phép trong catalog | Identity, policy thực thi, mTLS và kiểm soát egress | Tránh mở toàn mạng vì một nhu cầu nhỏ |
| Storage | Lớp lưu trữ, dung lượng, retention trong phạm vi cho phép | Mã hóa, key management, public-access block, backup baseline | Bảo vệ dữ liệu và nghĩa vụ vận hành |
| Region | Danh sách vùng được cấp phép cho workload | Region bị cấm, vị trí dành cho dữ liệu nhạy cảm, account mapping | Đảm bảo cư trú dữ liệu và tuân thủ |
| Logging/metrics | Profile quan sát hoặc mức log ứng dụng được chấp nhận | Audit bắt buộc, metrics nền, chính sách retention log hệ thống | Không để tắt bằng chứng vận hành |
| Ownership | Team/service/cost center hợp lệ mà requester đại diện | Quyền chứng thực, cơ chế ràng buộc owner, nhãn tính phí bắt buộc | Không cho khai báo owner tùy ý để né quota |

Đây là **ví dụ ma trận chính sách**, không phải quy định áp dụng mặc định cho mọi tổ chức. Quyền chọn public exposure trong staging chẳng hạn có thể bị cấm hoàn toàn, cho phép sau phê duyệt, hoặc có sẵn theo một profile kiểm soát.

Nên bổ sung vào ma trận cột **trạng thái thay đổi** (có thể sửa trực tuyến, cần restart, có thể phải thay resource, bất biến), **rủi ro dữ liệu** và **người phê duyệt ngoại lệ**.

### Ví dụ một quyết định về compute

Giả sử catalog định nghĩa:

- **small:** request 500 millicore CPU và 1 GiB RAM mỗi replica; limit tùy runtime được công bố.
- **medium:** request 1 vCPU và 2 GiB RAM mỗi replica.
- Team commerce có quota tối đa 8 vCPU và 16 GiB request memory cho môi trường staging.

Yêu cầu **medium, 4 replicas** tiêu thụ mức request tính toán 4 vCPU và 8 GiB RAM, nhưng phải cộng với tài nguyên đang sử dụng để kiểm tra quota. CPU/memory limit có thể khác request và cần kiểm soát riêng. Nếu hệ thống không đủ capacity dù request nằm trong quota, lỗi thuộc **khả năng cấp phát thực tế**, không nên tự suy ra rằng policy đầu vào sai.

## 5. Thiết kế hợp đồng input có phiên bản

Một hợp đồng hiệu quả mô tả **type**, default, allowed values, boundaries, mutability, required fields, dependencies, owner và hướng dẫn cho người sử dụng. Các giao diện portal/CLI có thể được sinh một phần từ metadata đó, nhưng định nghĩa hợp đồng không thể chỉ tồn tại trong mã frontend.

### Ví dụ request do developer cung cấp

Đây là một **schema minh họa cho IDP giả định**, không phải API có sẵn của một sản phẩm:

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-staging
spec:
  ownerTeam: billing
  environment: staging
  compute:
    profile: small
    minReplicas: 2
    maxReplicas: 4
  network:
    exposure: internal
    allowedCallers:
      - checkout-api
  storage:
    class: object-private
    retentionDays: 90
    versioning: true
~~~

Manifest chỉ thể hiện những lựa chọn cần thiết. Nó không có:

- Subnet ID, cluster admin role, cloud account ID hoặc firewall ID thô.
- Tên khóa mã hóa, chính sách IAM tùy ý hoặc quyền root.
- Tên bucket vật lý, private endpoint ID hay access key.
- Tùy chọn tắt audit, tắt encryption hoặc bỏ qua network policy.

Những giá trị không có trong request **không có nghĩa là không được cấu hình**: chúng do platform chọn theo policy, environment profile và trạng thái thực của backend.

### Ví dụ metadata cho một field

~~~yaml
apiVersion: platform.example.org/v1
kind: ParameterDefinition
metadata:
  capability: container-service
  contractVersion: "v1"
  name: maxReplicas
spec:
  path: spec.compute.maxReplicas
  type: integer
  min: 1
  max: 10
  default: 3
  required: false
  owner: developer
  mutability: update-in-place
  visibility: developer
  ui:
    label: Số bản sao tối đa
    help: Còn chịu quota của team và capacity thực tế
  validation:
    greaterThanOrEqualTo: spec.compute.minReplicas
  policyRefs:
    - policies/team-compute-quota
~~~

Mẫu trên cũng là **quy ước minh họa**: các trường owner, mutability, validation và policyRefs cần có đặc tả và bộ diễn giải rõ ràng trong IDP cụ thể. Không nên cho người dùng tự gửi bản định nghĩa tham số này cùng request rồi tự cấp quyền cho mình.

Một field catalog thường cần metadata nhiều hơn chỉ một dải min/max. Ví dụ, minReplicas >= 2 đối với workload production có mục tiêu sẵn sàng cao; trần replica còn phụ thuộc quota team; autoscaling không được vượt tài nguyên backend. Vì vậy:

- **Static validation** kiểm tra type, range, enum và cấu trúc.
- **Cross-field validation** kiểm tra quan hệ giữa các field.
- **Contextual policy** kiểm tra team, môi trường, loại dữ liệu và quyền của requester.
- **Runtime validation** kiểm tra quota/capacity và sự tồn tại của các tài nguyên phụ thuộc.

### JSON Schema để chặn cấu trúc tùy ý

Một phần spec có thể được kiểm tra bằng JSON Schema. Ví dụ sau dùng cú pháp JSON Schema 2020-12 cho **phần compute**:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["profile", "minReplicas", "maxReplicas"],
  "properties": {
    "profile": {
      "type": "string",
      "enum": ["small", "medium"]
    },
    "minReplicas": {
      "type": "integer",
      "minimum": 1,
      "maximum": 10
    },
    "maxReplicas": {
      "type": "integer",
      "minimum": 1,
      "maximum": 10
    }
  }
}
~~~

Trong trường hợp này **additionalProperties: false** chặn việc người dùng lén thêm các field như privileged, hostNetwork hoặc arbitraryNodeSelector vào đối tượng compute. Nhưng schema này **chưa** kiểm tra maxReplicas >= minReplicas hoặc quota team; các kiểm tra đó phải nằm ở lớp validation ngữ nghĩa/chính sách khác, hoặc được mô hình hóa bằng cơ chế bổ sung thích hợp.

Chặn unknown fields có thể giúp phát hiện lỗi đánh máy và giảm đường vượt policy. Cần thiết kế một chiến lược mở rộng API/phiên bản rõ ràng để không phá vỡ client khi hợp đồng tiến hóa.

## 6. Những cấu hình bắt buộc thuộc quyền quản lý của platform

Nhóm platform nên quản lý **baseline cấu hình**, thường gắn với golden path, environment profile hoặc implementation đã được duyệt.

~~~yaml
# Ví dụ cấu hình nội bộ do platform quản lý; developer không gửi tệp này
apiVersion: platform.example.org/v1
kind: EnvironmentBaseline
metadata:
  name: staging-standard
  version: "3"
spec:
  allowedRegions:
    - region-a
  compute:
    workloadIdentityRequired: true
    privilegedContainersAllowed: false
    runtimeClass: standard
  network:
    defaultDenyIngress: true
    defaultDenyEgress: true
    minimumTlsVersion: "1.2"
    publicExposureAllowed: false
  storage:
    encryptionRequired: true
    publicAccessBlocked: true
    backupProfile: standard-staging
  governance:
    auditEnabled: true
    costAllocationRequired: true
~~~

Tên region và cú pháp của baseline chỉ có tính minh họa. Một số chính sách sẽ áp dụng tại cluster, cloud organization hoặc network layer thay vì trực tiếp được cấu hình trong một YAML thống nhất. Hợp đồng phải nêu được **hiệu quả bảo vệ mong muốn**, không giả định một flag luôn thực thi được trên mọi backend.

Cấu hình thường được platform kiểm soát gồm:

**Định danh và quyền:** account/tenant đích, IAM roles, workload identity, scope được cấp, tên principal kỹ thuật và cơ chế xoay vòng credential.

**Bảo mật runtime:** security context, runtime class, admission policy, loại workload cho phép, cơ chế cập nhật image nền và các giới hạn hệ thống.

**Network baseline:** subnet, firewall, routing, gateway, TLS, DNS nội bộ, default-deny và những ranh giới giữa môi trường/tenant.

**Bảo vệ dữ liệu:** mã hóa, key management, lưu giữ tối thiểu bắt buộc, backup baseline, giới hạn truy cập, chính sách xóa.

**Quản trị:** nhãn owner/cost center do hệ thống xác nhận, audit logs, metadata kiểm soát nguồn gốc, telemetry và trạng thái compliance.

Cần tránh một ngoại lệ nguy hiểm: developer không được gán một field “platformControlled” rồi viết đè lên baseline. Quyền sở hữu phải được xác thực bằng **nguồn dữ liệu đáng tin cậy và danh tính người gọi**, không bằng cờ do chính client tự khai báo.

## 7. Thứ tự áp dụng mặc định, override và chính sách

Một lỗi thiết kế thường gặp là nói “giá trị developer ghi sẽ thắng” hoặc “giá trị policy luôn ghi đè” mà không định nghĩa rõ điều gì xảy ra khi xung đột.

Tách ba việc:

1. **Điền giá trị mặc định:** Khi developer không nhập một field được phép tùy biến, áp dụng default từ contract/environment/team preset theo thứ tự đã công bố.
2. **Tôn trọng lựa chọn rõ ràng:** Nếu developer cung cấp giá trị hợp lệ, dùng giá trị đó thay vì default.
3. **Áp dụng ràng buộc bắt buộc:** Policy xác định tập giá trị được phép và thêm cấu hình do platform quản lý. Nếu lựa chọn người dùng mâu thuẫn với policy, **từ chối yêu cầu**, không lặng lẽ chuyển thành giá trị khác.

Có thể hình dung luồng tính toán như sau:

~~~text
candidate =
    contractDefaults
    + environmentDefaultsForAllowedFields
    + authorizedTeamPreset
    + explicitDeveloperChoices

validateSchema(candidate)
validateCrossFieldConstraints(candidate)
authorizeRequesterAndTeam(candidate)
enforceMandatoryPolicies(candidate)
enforceQuotaAndCostGuardrails(candidate)

effectiveConfiguration =
    mapAllowedChoices(candidate)
    + platformOwnedBaseline
    + generatedAndResolvedReferences

verifyNoOwnershipConflict(effectiveConfiguration)
persistDesiredStateAndVersionSnapshot(effectiveConfiguration)
~~~

Dấu cộng trong pseudocode biểu diễn **merge có quy tắc**, không phải phép cộng số học. Đối với danh sách, cấu trúc lồng nhau và giá trị null phải có **quy tắc merge riêng**. Ví dụ, danh sách allowedCallers được thay thế toàn bộ hay merge theo ID? Việc không quy định có thể khiến cập nhật request làm mất quyền gọi đang cần thiết hoặc vô tình mở thêm quyền.

### Bảng nguồn giá trị (provenance)

| Thuộc tính hiệu lực | Giá trị ví dụ | Nguồn | Được developer thay đổi? |
|---|---|---|---|
| compute.profile | small | Request | Có, trong danh sách profile |
| compute.maxReplicas | 4 | Request | Có, theo quota |
| compute.minReplicas | 2 | Environment default hoặc request | Có nếu vẫn đáp ứng policy |
| network.defaultDeny | true | Platform baseline v3 | Không |
| network.allowedCallers | [checkout-api] | Request đã validate | Có, trong phạm vi được phép |
| network.subnet | subnet do resolver chọn | Platform implementation | Không |
| storage.encryption | enabled | Mandatory platform policy | Không |
| storage.resourceRef | storage://… | Platform provisioner output | Không; là kết quả cấp phát |

Người dùng nên xem được **giá trị hiệu lực** và **nguồn của giá trị** khi nguồn đó an toàn để công bố. Không cần phơi bày tài khoản cloud nội bộ hoặc chi tiết nhạy cảm; có thể hiển thị “network baseline v3 đã được áp dụng” thay cho policy implementation bên dưới.

### Omitted, null và cập nhật từng phần

Khi tạo mới, “không truyền field” thường có thể nghĩa là dùng default; khi cập nhật, “không truyền field” có thể nghĩa là giữ nguyên. **null** có thể nghĩa là xóa override để quay lại default, hoặc là giá trị không hợp lệ. API cần quy định tường minh theo từng phương thức:

- **Create:** phân biệt field required với optional/default.
- **Replace (PUT hoặc thay toàn bộ desired spec):** request mô tả toàn bộ cấu hình mong muốn.
- **Patch:** nêu rõ thao tác đổi, xóa hay đặt về default.
- **GitOps:** desired state và hành vi khi xóa field khỏi manifest phải nhất quán với contract version.

Không suy đoán rằng mọi API tuân theo cùng một quy tắc cho null hoặc patch.

## 8. Validation nhiều lớp và thông báo lỗi có thể hành động

Một portal thân thiện có thể kiểm tra sớm và hiển thị chú thích ngay trên form, nhưng **validation cuối cùng phải chạy trong backend tin cậy**.

~~~mermaid
flowchart TD
    UI["Developer Portal / CLI / Git"] --> API["Platform API: xác thực danh tính"]
    API --> SCHEMA["Schema và kiểu dữ liệu"]
    SCHEMA --> SEM["Ràng buộc giữa các trường"]
    SEM --> AUTH["Phân quyền theo team, resource, environment"]
    AUTH --> POLICY["Policy: bảo mật, dữ liệu, vùng, quota"]
    POLICY --> RESOLVE["Resolve implementation + platform baseline"]
    RESOLVE --> PLAN["Preflight / plan / guardrails backend"]
    PLAN --> APPLY["Apply / reconcile"]
    APPLY --> VERIFY["Verify effective config & publish status"]
    SCHEMA -->|Sai| ERR["Rejected với fieldPath + reason"]
    SEM -->|Sai| ERR
    AUTH -->|Sai| ERR
    POLICY -->|Sai| ERR
    RESOLVE -->|Không đáp ứng| ERR
    PLAN -->|Không an toàn| ERR
~~~

### Các nhóm kiểm tra và lỗi điển hình

| Cấp | Ví dụ lỗi | Hành động phù hợp |
|---|---|---|
| Cấu trúc | replicas là chuỗi thay vì số nguyên, field lạ | Báo vị trí field và kiểu được chấp nhận |
| Giữa các field | minReplicas = 5 nhưng maxReplicas = 3 | Nêu quy tắc min <= max |
| Quyền | User thuộc team khác muốn sửa environment | Báo thiếu quyền và kênh xin quyền |
| Chính sách môi trường | staging không cho public ingress | Chỉ rõ exposure hợp lệ và quy trình ngoại lệ |
| Quota | Tăng replica sẽ vượt CPU quota | Nêu quota, phần đang dùng, profile thay thế |
| Tương thích backend | Storage class chưa hỗ trợ retention như yêu cầu | Gợi ý class có hỗ trợ hoặc báo thiếu capability |
| Rủi ro cập nhật | Thay class buộc replace volume có dữ liệu | Chặn apply, yêu cầu kế hoạch migration |
| Trạng thái thực | Backend thiếu capacity sau khi preflight thành công | Operation ở trạng thái lỗi/đang retry, ghi rõ retry policy |

Ví dụ phản hồi API giả định:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "PARAMETER_POLICY_VIOLATION",
  "fieldPath": "spec.network.exposure",
  "requestedValue": "public",
  "allowedValues": ["internal"],
  "policyRef": "staging-network-v3",
  "message": "Staging chỉ hỗ trợ endpoint nội bộ cho capability này.",
  "remediation": "Chọn internal hoặc gửi yêu cầu ngoại lệ có phạm vi."
}
~~~

Thông điệp cần giúp developer **sửa request ngay khi có thể**. Khi lỗi liên quan quyền hoặc tài nguyên mà requester không được biết, trả thông tin vừa đủ để hỗ trợ nhưng tránh tiết lộ tên mạng, tài khoản và chính sách nhạy cảm.

Kiểm tra input thành công chưa bảo đảm cấp phát thành công: capacity có thể đổi, provider có thể timeout, hoặc kế hoạch bị chặn vì có thay thế tài nguyên. API phải phân biệt **Rejected (request không hợp lệ)** với **Failed/Degraded (thực thi hoặc trạng thái tài nguyên có vấn đề)**.

## 9. Thiết kế UX: cho người dùng hiểu giới hạn ngay từ đầu

Một trải nghiệm developer tốt không đơn giản là form có ít trường. Người dùng cần hiểu **được chọn gì, vì sao lựa chọn khác bị khóa, điều gì sẽ xảy ra và làm sao thay đổi sau này**.

### Gợi ý cho developer portal

**Tập trường theo ngữ cảnh.** Sau khi chọn staging, form chỉ hiển thị profile và region được phép. Với production, thêm thông báo về minReplicas, sao lưu, phê duyệt hoặc quy trình thay đổi.

**Giá trị mặc định có giải thích.** Ví dụ: “minReplicas = 2 (theo baseline staging v3)”. Tránh ngầm điền giá trị một cách khó phát hiện.

**Trường khóa có lý do.** Không cần lộ subnet ID thật; có thể hiển thị “Mạng nội bộ: quản lý bởi Platform Networking”.

**Hiển thị tác động trước khi tạo/sửa.** Với profile medium x 4 replica, cung cấp ước lượng tài nguyên và chi phí, cảnh báo gián đoạn hoặc cần thay volume nếu phù hợp.

**Validation nhất quán.** CLI và GitOps phải nhận được cùng lỗi có mã và fieldPath, không buộc người dùng truy cập portal để hiểu vì sao request bị từ chối.

**Links đúng điểm cần.** Gắn từng field với tài liệu hợp đồng, chính sách và kênh hỗ trợ. Khi cần ngoại lệ, người dùng phải biết ai duyệt, chờ điều kiện gì và ngoại lệ hết hạn ra sao.

**Hiển thị requested/effective/observed.** Một mục cấu hình có thể cho thấy developer đã yêu cầu maxReplicas 4, hệ thống đã nhận giá trị đó và backend hiện đang quan sát autoscaler cho phép đến 4. Ba giá trị này không nhất thiết luôn bằng nhau trong thời gian đang reconcile.

### Một API, nhiều kênh tự phục vụ

Portal, CLI và GitOps nên dựa trên **cùng schema và cùng admission/policy engine**. UI có thể dùng metadata để dựng form, nhưng không phải nơi duy nhất chặn các field hệ thống.

Nếu portal không cho truyền **spec.network.subnet** nhưng API trực tiếp lại chấp nhận giá trị đó, công cụ đã tạo đường vượt guardrails. Tương tự, GitOps controller cần đi qua cùng cơ chế phân quyền và policy; đừng coi pull request đã được review là đủ để bỏ qua kiểm soát ở lúc áp dụng.

## 10. Ngăn ghi đè cấu hình do nền tảng kiểm soát

Đây là mối quan tâm kỹ thuật lớn của bài học: **làm sao bảo đảm các field platform-owned vẫn do platform quản lý sau khi đã triển khai?**

### Tách model đầu vào khỏi model thực thi

Một thiết kế có thể có ba đối tượng logic:

1. **RequestSpec:** chỉ gồm những field trong hợp đồng developer.
2. **ResolvedSpec:** đã thêm default, phiên bản baseline, mapping, danh tính và tham số do platform tính.
3. **ObservedState:** trạng thái thực từ backend và các conditions đã kiểm chứng.

~~~mermaid
flowchart LR
    A["RequestSpec: developer-owned fields"] --> B["Validate + authorize"]
    P["Platform baseline / protected policy"] --> C["Resolve effective config"]
    B --> C
    C --> D["ResolvedSpec + version snapshot"]
    D --> E["IaC / managed API / controller"]
    E --> F["ObservedState + conditions"]
    F --> G["Drift / policy check"]
    G -->|Sửa theo policy| E
    F --> H["Service catalog + developer status"]
~~~

Ví dụ:

~~~yaml
# Trạng thái minh họa trả từ Platform API; không phải manifest đầu vào
status:
  contractVersion: "v1"
  baselineVersion: "staging-standard-v3"
  observedGeneration: 7
  phase: Ready
  effective:
    compute:
      profile: small
      minReplicas: 2
      maxReplicas: 4
    network:
      exposure: internal
      securityProfile: platform-standard
    storage:
      class: object-private
      encryption: platform-managed
  outputs:
    serviceRef: service://billing/invoice-api-staging
    storageRef: storage://billing/invoice-api-staging/invoices
  conditions:
    - type: PolicyApplied
      status: "True"
    - type: ResourcesReady
      status: "True"
~~~

**Không trả về raw secret** trong effective configuration hay status. Một số backend vẫn có thể yêu cầu tham số nhạy cảm ở quá trình provisioning; cần dùng kênh bí mật riêng, kiểm soát quyền đọc và tránh đưa dữ liệu vào log/trace/state không phù hợp.

### Field ownership ở backend

Nếu Terraform quản lý chính sách bucket, không nên đồng thời để một controller khác tự chỉnh cùng policy mà thiếu phân định thuộc tính. Nếu GitOps quản lý Deployment spec, quá trình chỉnh trực tiếp trong cluster có thể bị reconcile ghi đè.

Với Kubernetes, cơ chế **Server-Side Apply** có field ownership hỗ trợ phát hiện/xử lý một số xung đột giữa field managers, nhưng không thay thế thiết kế quyền hạn, policy admission hoặc chiến lược ownership xuyên các công cụ. Còn với Terraform, cần bảo vệ state và quản lý ranh giới giữa những root module/workspace khác nhau.

Một nguyên tắc thực dụng: **mỗi thuộc tính có một nguồn trạng thái mong muốn chính thức, còn mọi đường sửa khác phải qua quy trình được công bố**.

### Phát hiện drift

Drift là khi trạng thái thực khác mong muốn, chẳng hạn một quản trị viên mở public access trực tiếp ở cloud hoặc sửa replica tại cluster. Cần phân biệt:

- **Drift vi phạm policy:** ví dụ bucket trở thành public khi hợp đồng private; hệ thống phải cảnh báo/khắc phục theo quy tắc ưu tiên an toàn.
- **Drift vận hành tạm thời:** ví dụ SRE tăng replicas khi xử lý sự cố, có ticket và thời gian hết hạn.
- **Drift do backend/controller:** giá trị thực chưa đạt mong muốn vì capacity hoặc vì reconcile lỗi.
- **Khác biệt do giá trị hệ thống tự sinh:** resource ID/endpoint do provider tạo không nhất thiết là drift nếu hợp đồng chỉ quan tâm trạng thái đầu ra.

Tránh vòng lặp tranh chấp: nếu SRE chỉnh khẩn cấp nhưng GitOps lập tức trả về cấu hình cũ, cả hai hệ thống đều “đúng” theo nguồn của mình nhưng sự cố bị kéo dài. Cần chính sách break-glass hoặc quy trình ghi thay đổi tạm thời vào nguồn sự thật có kiểm soát.

## 11. Quản lý thay đổi tham số sau khi đã cấp phát

Không phải mọi trường đều có thể sửa với cùng mức độ an toàn. Catalog nên ghi nhận **mutability** ở cấp field hoặc nhóm field.

| Loại thay đổi | Ví dụ | Yêu cầu vận hành |
|---|---|---|
| **Thay đổi trực tiếp trong giới hạn** | maxReplicas 4 → 6 khi còn quota | Validate, reconcile và xác minh autoscaler |
| **Cần rollout hoặc restart** | Thay profile compute làm đổi requests/limits | Kế hoạch triển khai, health checks, khả năng rollback |
| **Cần tái cấp phát hoặc migration** | Chuyển loại volume, chuyển region dữ liệu | Đánh giá dữ liệu, downtime, backup và cutover |
| **Chỉ chọn khi tạo** | Một số storage mode hoặc region bất biến | Từ chối update, chỉ dẫn tạo tài nguyên mới |
| **Chỉ platform được thay** | KMS policy, IAM baseline, runtime security | Quy trình phát hành policy, canary và compliance |
| **Ngoại lệ có thời hạn** | Mở một destination egress để xử lý sự cố | Quyền đặc biệt, lý do, TTL, thu hồi và audit |

**Không coi thay đổi từ một giá trị sang giá trị khác là an toàn chỉ vì type và range hợp lệ.** Ví dụ, đổi storage class có thể buộc thay resource và mất dữ liệu nếu backend thiếu migration. Một yêu cầu update cần kiểm tra cả **thao tác chuyển trạng thái**, không chỉ hợp lệ của desired spec mới.

### Version và thay đổi default

Phải quản lý riêng:

- **Contract version:** phiên bản schema và ý nghĩa field ở giao diện developer.
- **Baseline/policy version:** quy tắc quản trị do platform kiểm soát.
- **Implementation version:** module IaC, adapter hoặc controller thực thi.
- **Resource generation:** revision của desired spec cho một tài nguyên.

Giả sử team platform đổi default maxReplicas từ 3 lên 5. Nếu một dịch vụ đã tạo trước đó không hề khai báo maxReplicas, cần quy định rõ nó **giữ effective 3 theo snapshot cũ** hay **chủ động nhận 5 trong lần nâng cấp**. Việc thay đổi default không được âm thầm tạo đợt scale rộng ngoài dự kiến.

Với **security baseline**, một số cập nhật bắt buộc có thể phải áp dụng cho cả tài nguyên cũ. Cơ chế rollout, thông báo, ngoại lệ và điều kiện khẩn cấp phải được quy định rõ thay vì mặc định mọi giá trị đều pin vĩnh viễn.

### Nâng cấp an toàn

Một luồng cập nhật mẫu:

1. Tạo desired spec mới và xác định field thay đổi.
2. Kiểm tra quyền cập nhật theo team/resource/environment.
3. Validate schema, policy, quota và ràng buộc giữa các field.
4. Tính effective config mới, so sánh với effective config cũ.
5. Xác định tác động: in-place, rollout, replace, migration hay forbidden.
6. Tạo plan, cảnh báo các thao tác ảnh hưởng dữ liệu/sẵn sàng và lấy phê duyệt nếu cần.
7. Áp dụng qua provisioner idempotent, cập nhật operation và điều kiện quan sát được.
8. Chỉ xác nhận Ready khi kết quả đạt hợp đồng; lưu phiên bản và nguồn của các giá trị hiệu lực.

## 12. Chính sách ngoại lệ và quyền thực thi

Một môi trường nghiêm ngặt vẫn cần lối thoát cho trường hợp hợp lệ nhưng nằm ngoài golden path. Chẳng hạn, một nhóm cần **public ingress cho dịch vụ thử nghiệm có thời hạn**, trong khi staging mặc định chỉ cho internal.

Thay vì thêm tùy chọn **disablePolicy: true**, có thể thiết kế một đối tượng ngoại lệ được phê duyệt:

~~~yaml
# Ví dụ phê duyệt ngoài request của developer
apiVersion: platform.example.org/v1
kind: PolicyException
metadata:
  id: exc-2026-042
spec:
  resourceRef: service://billing/invoice-api-staging
  policy: staging-public-exposure
  allowedValue: public
  approvedBy: platform-security
  reason: Thu nghiem tich hop doi tac co kiem soat
  expiresAt: "2026-12-15T00:00:00Z"
  conditions:
    - ingressViaManagedGateway
    - tlsRequired
    - auditRequired
~~~

Đây chỉ là **cấu trúc mô phỏng**. Bản ghi phê duyệt thực phải được tạo hoặc xác nhận trong hệ thống được tin cậy; client không thể gửi một đối tượng tự ghi **approvedBy** rồi được chấp nhận.

Một ngoại lệ tốt trả lời được: **ai xin, vì sao, ai duyệt, áp dụng cho tài nguyên nào, giá trị nào, đến khi nào, ai thu hồi và làm sao biết ngoại lệ còn hiệu lực?**

Với quyền cập nhật, nên phân biệt:

- **Developer:** sửa những field đã được catalog ủy quyền trong phạm vi resource của nhóm mình.
- **Team admin:** quản lý owner, quota được cấp hoặc cấu hình nhạy hơn theo chính sách.
- **Platform operator:** sửa baseline, mapping và vận hành provisioner; không tự động có quyền bypass quy trình dữ liệu.
- **Security/compliance approver:** phê duyệt ngoại lệ theo phân công.
- **Automation identity:** có quyền tối thiểu cần cho pipeline, không dùng token của cá nhân.

Dùng RBAC/ABAC theo ngữ cảnh phù hợp và kiểm tra quyền ở **mọi thao tác read/create/update/delete**. Quyền đọc output cũng cần kiểm soát vì endpoint và reference đôi khi chứa thông tin nhạy cảm.

## 13. Tính toán quota, chi phí và tác động giữa các tham số

Một tham số có thể hợp lệ riêng lẻ nhưng không hợp lệ khi kết hợp. Chẳng hạn:

- **maxReplicas** không thể được xác nhận chỉ bằng trần 10 nếu profile medium cần 2 vCPU mỗi replica và team chỉ còn 8 vCPU quota.
- **region** có thể hợp lệ với compute nhưng storage class ở vùng đó không hỗ trợ mã hóa hoặc mức backup được cam kết.
- **public exposure** có thể được phép cho một template nhưng không cho một loại workload chứa dữ liệu nhạy cảm.
- **retentionDays** có thể nằm trong min/max của schema nhưng không đủ mức tối thiểu bắt buộc cho loại hồ sơ dữ liệu.

Ví dụ công thức kiểm tra quota dạng đơn giản:

~~~text
requestedCompute = profileRequestedCpu * desiredReplicas
projectedTeamUsage = currentReservedCpu + requestedCompute - oldReservedCpu

if projectedTeamUsage > teamCpuQuota:
    reject(QUOTA_EXCEEDED)

if requestedRegion not in allowedRegionsForDataClass:
    reject(DATA_RESIDENCY_POLICY)

if storageClass lacks requiredRetentionSemantics:
    reject(CAPABILITY_NOT_SUPPORTED)
~~~

Đây chỉ là ước lượng logic cho quota. Một hệ thống thật có thể tính request/limit, oversubscription, autoscaling, tài nguyên đã reserve hoặc tài nguyên dùng chung theo những quy tắc khác. **Capacity** thực tế cũng có thể thay đổi giữa validate và provision. Không dùng một phép tính sơ bộ làm bằng chứng về tài nguyên chắc chắn sẽ cấp phát được.

### Chi phí nên xuất hiện ở thời điểm nào?

Trước khi tạo hoặc cập nhật, portal/API có thể hiển thị **ước tính** theo profile, region, thời gian sử dụng và storage class. Trong quá trình vận hành, cần phân bổ chi phí theo owner/team và phát cảnh báo khi vượt ngân sách.

Chi phí ước tính không giống hóa đơn cuối cùng, vì mức sử dụng thực, lưu lượng và storage tăng trưởng có thể thay đổi. Guardrails kinh tế nên công bố rõ: ngưỡng chỉ cảnh báo, ngưỡng chặn tạo mới và trường hợp cần duyệt. Không âm thầm giảm profile để ép request vào ngân sách vì có thể ảnh hưởng SLO ứng dụng.

## 14. Ví dụ xuyên suốt: cùng một dịch vụ ở staging và production

Giả sử template **web-api** cho phép một phần cấu hình khác nhau giữa staging và production:

| Trường | Staging | Production |
|---|---|---|
| compute.profile | small hoặc medium | small, medium, large theo quota được cấp |
| compute.minReplicas | 1–5 | Tối thiểu 2 cho loại dịch vụ đã công bố |
| compute.maxReplicas | 1–10 và không nhỏ hơn min | Theo quota/capacity và mức HA |
| network.exposure | internal | internal; public qua gateway/profile được duyệt |
| network.allowedCallers | Chọn danh tính dịch vụ hợp lệ | Chọn danh tính hợp lệ, policy chặt hơn |
| storage.retentionDays | Theo class và chính sách staging | Theo chính sách dữ liệu của production |
| storage.encryption | Bắt buộc do platform kiểm soát | Bắt buộc do platform kiểm soát |
| auditEnabled | Bắt buộc, không tùy biến | Bắt buộc, không tùy biến |

Đây là **ví dụ về phân loại**, không phải quy tắc áp dụng cho một doanh nghiệp cụ thể. Mục đích là cho thấy **cùng một tên field** có thể có giới hạn và ràng buộc khác nhau theo environment.

### Tình huống A: update hợp lệ

Developer đề nghị nâng **maxReplicas từ 4 lên 6** ở staging; catalog cho tối đa 10, quota team còn đủ. Platform API tạo kế hoạch thay autoscaling, dùng baseline mạng/lưu trữ hiện tại, sau đó reconcile và xác minh kết quả.

Trạng thái khi chưa hoàn thành nên thể hiện **Updating**; khi backend xác nhận spec mới mới trả **Ready**. Nếu backend thiếu capacity, operator có thể phản hồi **Degraded** hoặc **Failed** theo contract, trong khi các replica hiện có vẫn chạy. Không suy ra workload đã ngừng chỉ vì operation update thất bại.

### Tình huống B: update bị từ chối

Developer đặt **network.exposure: public** trong staging vốn chỉ cho internal. API báo lỗi policy tại fieldPath, giải thích giá trị hợp lệ và cách yêu cầu ngoại lệ. Hệ thống **không tự sửa public thành internal rồi âm thầm cấp phát**, vì kết quả đó không đáp ứng ý định mới của developer.

### Tình huống C: cố gắng sửa field do platform sở hữu

Developer thêm một khối như sau vào request:

~~~yaml
spec:
  network:
    exposure: internal
    subnetId: custom-subnet-123
  platform:
    auditEnabled: false
    allowPrivilegedContainers: true
~~~

API phải từ chối các field **subnetId**, **platform.auditEnabled**, **allowPrivilegedContainers** nếu chúng không thuộc hợp đồng đầu vào. Cần ngăn cả trường hợp client khai báo sai cấu trúc để làm biến mất baseline khi merge; vì vậy nên dùng schema chặt và tạo resolved config từ danh sách field cho phép, thay vì merge trực tiếp raw YAML của client vào cấu hình provider.

### Tình huống D: thay đổi chính sách platform

Platform team nâng **staging-standard-v3** lên **v4** để tăng mức bảo vệ TLS và bổ sung audit. Đây là hoạt động do platform điều phối: kiểm tra backend nào đáp ứng v4, chạy kiểm thử, triển khai canary, kiểm soát thay đổi không tương thích và công bố hiệu lực trong service catalog.

Developer không phải tự chép thủ công các field baseline vào manifest; nhưng cần xem được thông báo khi thay đổi tác động đến khả năng kết nối, thời gian gián đoạn hoặc thao tác cần chuẩn bị.

## 15. Failure modes cần thiết kế trước

| Sai lầm | Hậu quả | Cách phòng ngừa |
|---|---|---|
| Gộp raw request với provider config | Client chèn field vượt quyền | Allowlist field theo version contract; typed model riêng |
| Chỉ kiểm tra UI | CLI/API/GitOps vượt policy | Admission và authorization ở backend |
| Mặc định bị đổi nhưng không pin version | Tài nguyên cũ thay hành vi không dự kiến | Effective snapshot và chính sách nâng default |
| Tự động clamp tham số vượt quota | Developer tin service đạt năng lực không có thật | Reject kèm giới hạn và phương án |
| Không kiểm tra quan hệ field | Replicas min > max, retention mâu thuẫn class | Validation ngữ nghĩa và contextual policy |
| Cho phép sửa mọi field sau khi tạo | Thay thế database/volume ngoài ý muốn | Mutability, plan review, migration |
| Hai controller cùng sửa network policy | Drift loop, mất hoặc mở quyền | Ranh giới field ownership rõ ràng |
| Hiển thị secret như “effective config” | Lộ credential qua API, logs và dashboard | Secret reference, lọc output, phân quyền |
| Ngoại lệ không có TTL | Cấu hình rủi ro tồn tại vĩnh viễn | Đối tượng ngoại lệ có owner, expiry, audit |
| Cho phép update policy nhưng không quan sát | Backend báo apply thành công dù policy chưa hiệu lực | Conditions, compliance và kiểm thử trạng thái thực |
| Dùng field “ownerTeam” để xác thực quyền | Người dùng khai team khác để có quota/quyền | Liên kết owner với identity và policy đáng tin |
| Không có đường xử lý unknown field | Lỗi đánh máy bị bỏ qua, người dùng tin config đã áp dụng | Schema strict và lỗi fieldPath cụ thể |

Trong hệ thống cấp phát bất đồng bộ, xử lý lỗi phải bảo toàn **idempotency**: gửi lại yêu cầu sau timeout không được tạo môi trường trùng. Một thao tác thất bại giữa chừng cũng phải có trạng thái tài nguyên còn tồn tại và kế hoạch retry/compensation an toàn. Với dữ liệu, rollback không thể mặc định là xóa mọi thứ vừa tạo.

## 16. Chiến lược kiểm thử ranh giới tham số

Chất lượng của hợp đồng tùy biến phải được kiểm tra như một API sản phẩm. Không thể chỉ kiểm tra form gửi được dữ liệu hoặc Terraform plan chạy hết.

### Ma trận kiểm thử gợi ý

| Kịch bản | Kết quả kỳ vọng |
|---|---|
| Field hợp lệ trong dải và đủ quyền | Request được nhận và giá trị được giữ nguyên |
| Giá trị nằm ngoài range | Trả lỗi với fieldPath và giới hạn |
| Client gửi thêm platformOwned field | Từ chối, không truyền xuống backend |
| Team không có quyền với môi trường | Từ chối trước khi tạo resource |
| minReplicas lớn hơn maxReplicas | Lỗi ngữ nghĩa |
| Giới hạn schema hợp lệ nhưng vượt quota | Lỗi policy/quota phù hợp |
| Region không thỏa policy dữ liệu | Không tự fallback sang region khác |
| Public exposure ở môi trường bị cấm | Bị từ chối hoặc yêu cầu ngoại lệ chính thức |
| Đổi default contract version | Hành vi đối với resource cũ đúng quy tắc snapshot/migration |
| Update có nguy cơ replace volume | Tạo cảnh báo/plan; chặn khi thiếu điều kiện |
| Request lặp do retry | Không cấp phát resource trùng |
| Backend tạm chưa áp dụng policy | Không công bố Ready sớm |
| Admin sửa resource ngoài control plane | Drift được phát hiện và xử lý có kiểm soát |
| Portal, CLI, GitOps cùng một input | Cùng một policy decision và ngữ nghĩa lỗi |

Có thể tổ chức kiểm thử thành:

1. **Unit tests:** schema, defaulting, merge, field ownership, validation giữa các trường.
2. **Policy tests:** bảng các trường hợp theo team, environment, region, quyền và dữ liệu.
3. **Contract tests:** đảm bảo resolver/provisioner biến allowed input thành đúng effective config và output.
4. **Integration tests:** kiểm tra thực tế network rule, encryption, identity và quota ở backend.
5. **Upgrade tests:** xác nhận việc nâng contract/baseline không phá vỡ tài nguyên hoặc cập nhật sai semantics.
6. **Failure-injection tests:** thử timeout, retry, partial failure, drift và operation bị gián đoạn.

Một kiểm thử quan trọng là **khả năng không làm được điều bị cấm**: thử gửi raw IAM policy, field phá mã hóa hoặc private subnet ID qua tất cả kênh. Việc portal không hiển thị trường đó chưa chứng minh API thật sự an toàn.

### Property-based reasoning

Ngoài các mẫu cụ thể, có thể lập các bất biến cần giữ:

- Không có request của developer được phép đặt **auditEnabled = false** nếu baseline bắt buộc audit.
- Không có request ngoài ngoại lệ hợp lệ được phép tạo public bucket.
- Không có cập nhật hợp lệ nào có thể khiến maxReplicas nhỏ hơn minReplicas.
- Mọi resource được cấp phát đều có một owner được xác minh và mapping/contract version có thể truy vết.
- Cấu hình hiệu lực chỉ bao gồm field đã được cho phép hoặc field do platform tạo ra theo quy tắc; không có field tự phát do client chèn.

Các bất biến này giúp xây test matrix và kiểm thử ngẫu nhiên có mục đích, đặc biệt khi schema và tổ hợp profile ngày càng lớn.

## 17. Quan sát, kiểm toán và đo trải nghiệm nhà phát triển

IDP cần thể hiện cho developer **trạng thái của yêu cầu**, **cấu hình hiệu lực** và **mức độ hoàn tất**. Đội vận hành phải kiểm tra được ai thay field nào, theo hợp đồng và policy version nào.

Một operation nên lưu tối thiểu:

- Request ID, người gọi, owner/team và environment.
- Contract version, baseline version, implementation/mapping revision.
- Các trường developer yêu cầu thay đổi và kết quả validation/authorization.
- Plan và mức độ tác động, phê duyệt ngoại lệ nếu có.
- Trạng thái cấp phát, observed generation, conditions và các output reference an toàn.
- Thời gian, lỗi/mã nguyên nhân, thông tin hỗ trợ và lịch sử retry.

Audit phải có kiểm soát truy cập và chính sách lưu giữ riêng; **không log bí mật** chỉ để tăng khả năng truy vết.

### Các chỉ số hữu ích

| Chỉ số | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| **First-pass validation success** | Bao nhiêu request được nhận ngay lần đầu | Cải thiện metadata, form và tài liệu field |
| **Policy rejection by field** | Trường nào bị từ chối thường xuyên | Xem lại khả năng khám phá giới hạn và nhu cầu sản phẩm |
| **Self-service completion rate** | Bao nhiêu thay đổi thông thường hoàn thành không cần ticket | Đánh giá mức trưởng thành của golden path |
| **Exception frequency / expiry compliance** | Nhu cầu vượt chuẩn và tỷ lệ ngoại lệ được thu hồi đúng hạn | Cải tiến profile hoặc quy trình phê duyệt |
| **Drift rate on protected fields** | Bao nhiêu cấu hình platform-owned bị thay ngoài luồng | Củng cố ownership và chính sách runtime |
| **Change failure rate** | Bao nhiêu update hợp lệ khiến cấp phát hoặc vận hành lỗi | Tăng validation/plan/rollback |
| **Time to Ready p50/p95** | Độ trễ từ yêu cầu được chấp nhận đến cấu hình hiệu lực sẵn sàng | Tối ưu provisioner và khả năng quan sát |
| **Developer satisfaction** | Mức dễ hiểu default, giới hạn và lý do từ chối | Điều chỉnh giao diện và hợp đồng |

Nên phân tách **rejection do chính sách**, **lỗi người dùng nhập**, **không có capability** và **lỗi backend**; gom mọi trường hợp thành “failure rate” sẽ khiến team không biết phải cải thiện UX hay vận hành.

Nếu một field bị yêu cầu vượt giới hạn liên tục, có hai khả năng cần khảo sát: developer chưa hiểu ràng buộc hoặc chính **sản phẩm platform thiếu một capability hữu ích**. Đo lường không chỉ nhằm tăng số request thành công mà còn giúp platform team quyết định có nên đưa nhu cầu mới vào lộ trình chuẩn hay không.

## 18. Bài tập tình huống và gợi ý lời giải

Một team làm **document-processor** muốn self-service một worker đọc hàng đợi nội bộ và xuất file PDF sang object storage. Yêu cầu ban đầu:

- Chạy từ 1 đến 3 replica.
- Cần dung lượng CPU vừa phải; tăng workload theo hàng đợi.
- Không nhận lưu lượng Internet.
- Giữ file kết quả 60 ngày; dữ liệu phải được mã hóa.
- Ở staging, nhóm muốn chọn một bucket name và subnet ID cụ thể vì quen dùng hệ thống cũ.

Hãy thiết kế **hợp đồng tham số** gồm ba phần: developer-owned, platform-owned và generated outputs. Sau đó xác định:

1. Trường nào cho phép chọn trực tiếp, trường nào chỉ được chọn profile?
2. Tại sao yêu cầu truyền raw subnet ID và tên bucket vật lý có thể bị từ chối?
3. Khi minReplicas = 1 và maxReplicas = 3, cần validation gì nếu loại worker chỉ cho chạy tối đa hai concurrent job theo policy?
4. Khi đổi retentionDays từ 60 sang 30, có thể áp dụng ngay không nếu đã có dữ liệu bị ràng buộc thời gian giữ?
5. Khi platform cập nhật policy mã hóa, nguồn trạng thái mong muốn và cách quan sát nào chứng minh cấu hình mới đã hiệu lực?

### Một hướng thiết kế

**Developer-owned:** tên service, owner được xác thực, environment, worker profile, min/max replicas hợp lệ, subscription vào queue đã được cấp quyền, loại storage object-private và retention trong khoảng cho phép.

**Platform-owned:** vùng/network placement, subnet, workload identity, encryption, public-access block, binding queue/bucket, chính sách audit và hệ thống giám sát. Nếu hệ thống cần một tên bucket ổn định, có thể công bố **logical storage name** trong request, rồi platform tạo tên tài nguyên vật lý tránh trùng và phù hợp quy ước.

**Generated outputs:** service/queue/storage references, trạng thái provisioner, condition quyền truy cập và operation ID. Không công bố access key.

Với **maxReplicas = 3**, kiểm tra xem “tối đa hai concurrent job” có thật sự ràng buộc số replica hay chỉ ràng buộc mức đồng thời ở worker/queue consumer. Không tự đồng nhất hai khái niệm: một replica có thể xử lý nhiều job hoặc một worker có thể không xử lý job nào. Hợp đồng phải chỉ rõ mô hình concurrency; chỉ chặn maxReplicas > 2 nếu đó đúng là quy tắc đã công bố.

Với **retention 60 → 30**, phải hiểu đó là lifecycle expiration hay minimum immutable retention, và liệu thay đổi có ảnh hưởng dữ liệu đã tồn tại không. Nếu gây xóa dữ liệu sớm, cần chặn hoặc yêu cầu quy trình có kiểm soát theo cam kết dữ liệu.

## 19. Checklist nghiệm thu cho năng lực quản lý tham số

- [ ] Catalog công bố rõ khả năng tùy biến cho từng capability, profile và environment.
- [ ] Mỗi field có kiểu, phạm vi, default, owner, mutability và tài liệu ngữ nghĩa.
- [ ] Input model và cấu hình do platform kiểm soát là hai miền dữ liệu riêng.
- [ ] API từ chối unknown field, raw provider configuration và trường thuộc sở hữu platform.
- [ ] Defaulting/merge/null/patch có quy tắc nhất quán và có phiên bản.
- [ ] Policy về quyền, quota, data residency, mạng, mã hóa và audit được thực thi phía backend.
- [ ] Các ràng buộc giữa field, môi trường và backend được xác minh trước provision.
- [ ] Quyết định không hợp lệ trả lỗi có mã, fieldPath và hành động khắc phục.
- [ ] Requested, effective và observed configuration có thể được xem/đối chiếu theo quyền phù hợp.
- [ ] Template, portal, API, CLI và GitOps áp dụng cùng contract và policy.
- [ ] Mọi thay đổi được phân loại in-place, rollout, replace, migrate hoặc forbidden.
- [ ] Cơ chế drift, emergency override, ngoại lệ có hạn dùng và audit được định nghĩa.
- [ ] Không đưa secret vào output, log, trace hay cấu hình trả về cho user.
- [ ] Có test cho bypass field, cross-field, policy, runtime effect, update và migration.
- [ ] Có metric đánh giá mức độ tự phục vụ, rejection, drift, đổi cấu hình và trải nghiệm developer.

### Kết luận

Quản lý tham số được phép tùy biến là **quyết định thiết kế sản phẩm**, không chỉ là định nghĩa vài field YAML. Developer cần khả năng tự phục vụ đúng nhu cầu qua service catalog, template và API. Platform team cần giữ quyền kiểm soát những cấu hình ảnh hưởng đến bảo mật, vận hành, chi phí và độ tin cậy.

Khi hợp đồng công bố rõ giá trị nào được chọn, giá trị nào được sinh, ranh giới chính sách, cách xử lý cập nhật và nguồn của cấu hình hiệu lực, nền tảng có thể mở rộng self-service mà vẫn giữ được các lộ trình triển khai chuẩn và khả năng vận hành nhất quán.
