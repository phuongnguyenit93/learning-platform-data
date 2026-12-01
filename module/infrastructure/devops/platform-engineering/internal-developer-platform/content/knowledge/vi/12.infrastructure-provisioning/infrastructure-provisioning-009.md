# Giữ khả năng tích hợp nhiều nhà cung cấp mà không che mất giới hạn thực tế

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Ngữ cảnh:** Internal Developer Platform (IDP) được thiết kế như một sản phẩm nội bộ cho phép developer tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template và self-service API. Platform team chịu trách nhiệm duy trì các lộ trình chuẩn (golden paths), guardrails, vận hành và cải thiện trải nghiệm nhà phát triển.

## 1. Bài toán: “đa nhà cung cấp” không có nghĩa “mọi nơi giống nhau”

Một tổ chức có một số workload chạy trên cloud A, một số chạy trên cloud B và một phần lưu dữ liệu ở hạ tầng riêng. Developer muốn mở portal và yêu cầu: **“Tạo database riêng cho invoice-api ở production, mã hóa, sao lưu, phục hồi trong thời gian cam kết và chỉ cho workload này truy cập.”**

Nếu IDP đưa ra một form duy nhất với ô chọn `provider: any` rồi tự chuyển đổi thành tài nguyên bất kỳ, thiết kế có thể che đi những khác biệt quan trọng:

- Cloud A hỗ trợ một loại **point-in-time recovery** (PITR) với giới hạn và retention cụ thể; cloud B chỉ hỗ trợ snapshot theo lịch cho profile đang chọn.
- Cloud A có dịch vụ database managed được vận hành bởi nhà cung cấp; hệ thống on-premises dùng operator do chính platform team vận hành. Hai sản phẩm có **trách nhiệm vận hành** khác nhau.
- Kết nối private khác nhau về network topology, DNS, IAM, độ trễ và phạm vi sẵn sàng.
- Cấu trúc chi phí khác nhau: có nơi tính phí theo tài nguyên dự phòng, nơi khác theo usage hoặc mức sử dụng I/O.
- Việc di chuyển giữa các provider có thể cần copy dữ liệu, thay endpoint, đổi quyền truy cập và lên kế hoạch downtime.

Một abstraction quá thấp làm developer phải biết mọi chi tiết provider. Một abstraction quá cao có thể tạo **ảo tưởng về tính tương đương** và khiến người dùng tưởng cùng một lựa chọn có cùng mức an toàn, chi phí, độ trễ và khả năng phục hồi ở mọi nơi.

**Mục tiêu của IDP không phải làm biến mất mọi khác biệt của các nhà cung cấp. Mục tiêu là đưa những năng lực phổ biến thành hợp đồng sản phẩm dễ dùng, đồng thời mô tả rõ khả năng, giới hạn, điều kiện, chi phí và trách nhiệm của từng implementation.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt portability ở cấp hợp đồng sản phẩm, API, IaC, runtime và dữ liệu.
2. Thiết kế service catalog capability có ngữ nghĩa độc lập với provider nhưng không hứa sai.
3. Biểu diễn feature matrix gồm hỗ trợ, giới hạn, điều kiện, bất định và mức cam kết.
4. Xây resolver lựa chọn implementation theo policy, region, quota, data class, cost và nhu cầu thực.
5. Công bố unsupported feature, provider-specific extension và migration plan minh bạch.
6. Thiết kế guardrails, state management, operation status và contract tests xuyên provider.
7. Đánh giá mức độ di chuyển thực tế, vendor lock-in và trải nghiệm developer.

## 2. Hiểu đúng các lớp tích hợp nhiều nhà cung cấp

“Multi-provider” có thể mang nhiều ý nghĩa. Cần nêu chính xác tầng nào đang được tích hợp.

| Tầng | Ví dụ | Mức có thể chuẩn hóa | Rủi ro nếu coi là tương đương |
|---|---|---|---|
| **Developer experience** | Portal, CLI, template, service catalog | Form, workflow, trạng thái, hướng dẫn | Form giống nhau che đi giới hạn khác nhau |
| **Product capability** | Object storage private, relational database, queue | Yêu cầu nghiệp vụ và cam kết có điều kiện | “Database” khác nhau về transaction/PITR |
| **Provisioning interface** | IaC module, API adapter, Kubernetes operator | Validate, preview, apply, observe, delete | Backend không có dry-run hoặc undo thật |
| **Infrastructure primitives** | VPC, subnet, load balancer, disk | Một phần tham số và mối quan hệ | Tên giống nhau nhưng semantics khác |
| **Runtime execution** | Container orchestration, managed compute, VM | Deployment contract, health, identity | Scheduler, autoscaling, cold start khác |
| **Data/service protocol** | S3-compatible API, SQL, AMQP, HTTP | Một số thao tác/protocol | Không đồng nghĩa durability và behavior giống |
| **Operations** | Backup, monitoring, key rotation, failover | Kỳ vọng SLO, cảnh báo và runbook | Ai trực on-call, RPO/RTO và vùng lỗi khác |
| **Financial/governance** | Pricing, tagging, audit, residency | Nhãn chargeback, policy decision | Bảng giá và quy tắc hóa đơn khác |

Một IDP có thể tích hợp **nhiều cloud provider** bằng một capability, hoặc tích hợp **nhiều loại backend trong cùng cloud** như Terraform, managed API và Kubernetes controller. Hai bài toán liên quan nhưng không đồng nhất.

### Một lời hứa cần kiểm chứng

Giả sử platform công bố capability `relational-database/standard`. Nếu contract chỉ hứa “có endpoint SQL và backup theo lịch”, có thể đáp ứng ở cả A và B. Nếu contract hứa “PITR trong vòng 7 ngày, RPO tối đa 5 phút và failover tự động”, **chỉ những implementation đã được chứng minh đáp ứng điều kiện đó** mới có thể xuất hiện như lựa chọn hợp lệ.

**Giao diện giống nhau không chứng minh hành vi tương đương.** Cần phân biệt những gì đã được kiểm thử, những gì được nhà cung cấp cam kết theo cấu hình cụ thể và những gì còn phải do team platform vận hành.

## 3. Tư duy “capability trước, provider sau”

Đầu vào của developer nên trả lời **tôi cần khả năng gì?**, không nhất thiết **hãy gọi resource API nào của cloud nào?**

Ví dụ nhu cầu sản phẩm:

> Tôi cần một nơi lưu tài liệu riêng tư cho dịch vụ billing, retention 90 ngày, hỗ trợ ghi/đọc bằng workload identity, nằm trong vùng cho phép của dữ liệu và có thể theo dõi chi phí.

IDP có thể công bố capability `object-storage/private-standard/v1`. Backend có thể là cloud A object store, cloud B object store hoặc một hệ thống on-premises được vận hành bởi platform team.

Điều đó không có nghĩa IDP luôn phải tự chọn. **Provider có thể là một ràng buộc bắt buộc** khi tenant ký hợp đồng, lưu trú dữ liệu, tập dữ liệu hiện có, topology hoặc nhu cầu triển khai của ứng dụng buộc phải dùng một nơi cụ thể.

### Mô hình kiến trúc

~~~mermaid
flowchart TB
    D["Developer Portal / CLI / GitOps"] --> API["Platform API + identity"]
    API --> CAT["Service catalog: capability contracts"]
    API --> POL["Policy: tenancy, security, residency, quota"]
    CAT --> RES["Capability resolver"]
    POL --> RES
    RES --> MATRIX["Implementation registry + constraints"]
    MATRIX --> A["Adapter A: Cloud A IaC/API"]
    MATRIX --> B["Adapter B: Cloud B IaC/API"]
    MATRIX --> C["Adapter C: On-prem operator"]
    A --> INV["Resource inventory + observed conditions"]
    B --> INV
    C --> INV
    INV --> CAT
    INV --> DX["Preview, status, outputs, costs, runbooks"]
~~~

**Capability contract** là lời hứa mà developer có quyền dựa vào. **Implementation registry** ghi từng backend thỏa lời hứa đó ở những điều kiện nào. **Resolver** chọn một implementation thích hợp hoặc giải thích vì sao không thể cấp phát. **Adapters** thực hiện hành động thực tế và báo lại kết quả kèm độ tin cậy/giới hạn.

Không nên đặt logic “nếu cloud A thì thêm public subnet” rải rác trong template của từng service. Điều đó làm quy tắc bảo mật không nhất quán và khiến đội platform khó kiểm soát.

## 4. Phân biệt bất biến của sản phẩm và khác biệt hợp lệ

Một abstraction đúng xác định rõ **invariants**: những điều phải đúng với mọi implementation được gắn nhãn hỗ trợ contract.

### Những bất biến có thể đặt ở cấp platform

- Resource có stable logical ID, owner/service/environment được xác thực.
- Access chỉ được cấp qua runtime identity có trust boundary rõ ràng.
- Bắt buộc encryption theo yêu cầu của data class.
- Không công khai tài nguyên private và có phương án xác minh effective access.
- Có audit về create/update/delete, policy và người yêu cầu.
- Có operation status và điều kiện Ready/Degraded/Retained phù hợp.
- Dữ liệu nằm trong những nơi được phép; xóa theo retention/legal hold.
- Provider implementation có runbook và owner vận hành được chỉ định.

Những điều trên là **kết quả cần đạt**, không phải các field cấu hình giống nhau ở mọi cloud.

### Những khác biệt cần thể hiện

| Khác biệt | Ví dụ | Cách công bố |
|---|---|---|
| **Availability model** | Một vùng, nhiều zone, region pair | Topology, failure domain, mức cam kết rõ |
| **Durability/backup** | Versioning, snapshot, PITR, replication | Kỳ hạn, tần suất, RPO/RTO và giới hạn |
| **Network model** | Private endpoint, VPC peering, service mesh | Điều kiện kết nối và chi phí mạng |
| **Identity** | Native cloud role, federation, mTLS | Binding model, phạm vi quyền, cách xác minh |
| **Capacity/limits** | IOPS, size, replica count, throttling | Max/min, quota và chế độ khi thiếu capacity |
| **Data semantics** | Object lock, consistency, transaction behavior | Supported, conditional hoặc unsupported |
| **Operations** | Provider managed vs operator tự vận hành | On-call owner, maintenance, upgrade, incident response |
| **Deletion behavior** | Soft delete, retention, async deletion | Các trạng thái/chi phí còn tồn tại |
| **Costs** | Throughput, request, egress, instance hours | Đơn vị tính, assumptions và coverage |
| **Regional coverage** | Vùng có/không hỗ trợ feature | Constraint có version, không hardcode trong form |

**Portability tốt bắt đầu từ việc chọn đúng ngữ nghĩa chung**, không từ việc bỏ hết tính năng riêng vào một trường “advanced options” mà không có hợp đồng.

## 5. Xây capability catalog và implementation registry

Một capability nên có **tên ổn định, phiên bản, nhu cầu đã hỗ trợ và mức cam kết**. Một implementation nên có **provider, vùng, adapter, feature, giới hạn, policy, trạng thái vận hành và chi phí**.

### Contract công khai cho developer

~~~yaml
# Ví dụ schema nội bộ minh họa, không phải API của cloud/provider cụ thể
apiVersion: platform.example.org/v1
kind: CapabilityContract
metadata:
  name: object-storage/private-standard
  version: "v1"
spec:
  resourceType: object-storage
  guarantees:
    publicAccess: blocked
    encryptionAtRest: required
    ownerMetadata: required
    lifecycleOperations: [create, update-policy, retire]
  input:
    retentionDays:
      type: integer
      min: 30
      max: 365
    regionPreference:
      type: string
      optional: true
  requiredOutput:
    - resourceRef
    - connectionRef
    - conditions
  limitsDocument: docs/capability-object-storage-v1
~~~

Đây là **lời hứa ở mức sản phẩm**: việc chặn public access và encryption bắt buộc phải được kiểm chứng, không chỉ được lưu như hai boolean. Nếu contract cho phép retention 30–365 ngày, cần định nghĩa liệu đó là lifecycle expiration, minimum immutable retention hay backup retention; không thể chỉ dựa vào tên field.

### Registry implementation thuộc quyền platform

~~~yaml
apiVersion: platform.example.org/v1
kind: CapabilityImplementation
metadata:
  id: object-store-cloud-a-v4
spec:
  provides:
    contract: object-storage/private-standard
    versions: ["v1"]
  provider: cloud-a
  provisioner:
    kind: terraform
    moduleRef: module://platform/object-store-cloud-a/v4
  supportedRegions: [region-a1, region-a2]
  constraints:
    allowedDataClasses: [public, internal]
    supportsImmutableRetention: true
    maxObjectSizeGiB: 5
    lifecycle:
      changeRegion: migration-only
      delete: asynchronous
  operations:
    preview: supported
    updatePolicy: supported
    importExisting: conditional
  operational:
    ownerTeam: platform-storage
    maturity: production-approved
    documentation: docs/implementation-cloud-a
~~~

Các tên cloud, vùng, module và giới hạn ở đây **đều giả định** để minh họa registry, không phải thông số nhà cung cấp thật. `maxObjectSizeGiB: 5` chỉ là giá trị của ví dụ. Một deployment thật cần metadata được xác thực từ nguồn đáng tin, được kiểm thử và rà soát khi provider thay đổi.

Không cho developer tự khai `supportsImmutableRetention: true` để “nâng cấp” provider. Registry và policy thuộc quyền sở hữu của platform team.

### Catalog nên có hai lớp

- **Trang capability:** developer xem nhu cầu nào được phục vụ, ví dụ, tham số, SLO/giới hạn chung và điều kiện được hỗ trợ.
- **Trang implementation:** khi cần hoặc được phép, xem provider nào đang thực thi, vùng áp dụng, các giới hạn đặc thù, maintenance window, tính di chuyển và lịch sử thay đổi.

Không nhất thiết hiển thị account ID, subnet ID, key management details hoặc topology nhạy cảm cho mọi developer. **Ẩn chi tiết kỹ thuật có rủi ro** khác với **che giấu giới hạn sản phẩm**.

## 6. Feature matrix: hỗ trợ, giới hạn và điều kiện

Một ma trận chỉ ghi hai giá trị yes/no thường không đủ. Nên dùng ít nhất:

- **Supported:** cung cấp trong phạm vi và cấu hình đã kiểm chứng.
- **Conditional:** cung cấp khi thỏa điều kiện công bố, ví dụ chỉ ở một số vùng/loại instance.
- **Unsupported:** không có hoặc không đáp ứng ngữ nghĩa hợp đồng.
- **Unknown/Unverified:** chưa có đủ bằng chứng hoặc chưa kiểm thử; không coi là Supported.
- **Deprecated:** từng hỗ trợ nhưng không nhận workload mới, còn có nghĩa vụ vận hành tài nguyên cũ.

### Ma trận minh họa cho ba backend

| Năng lực | Cloud A managed | Cloud B managed | On-prem operator |
|---|---|---|---|
| Private endpoint | Supported | Conditional: cần network profile | Conditional: chỉ trong cluster nội bộ |
| Encryption at rest | Supported | Supported | Supported nếu key service sẵn sàng |
| Immutable object retention | Supported | Unsupported trong profile ví dụ | Unknown: chưa chứng minh semantics |
| Multi-zone availability | Supported tại vùng A1 | Conditional theo region/plan | Conditional theo cluster topology |
| Cross-region replication | Conditional | Supported cho profile riêng | Unsupported |
| Auto scaling storage | Supported | Conditional theo class | Conditional theo capacity pool |
| Preview before apply | Native IaC plan | Native API partial | Operator diff partial |
| In-place region change | Unsupported | Unsupported | Unsupported |
| Managed backup | Nhà cung cấp vận hành | Nhà cung cấp vận hành | Platform team vận hành |
| Cost estimate | Partial | Partial | Nội bộ: allocation-based |

**Bảng trên là tình huống học tập**, không phản ánh khả năng thực tế của bất kỳ cloud provider nào. Khi áp dụng, cần gắn feature matrix với provider version, region, instance/storage class, ngày xác minh và nguồn bằng chứng.

### Feature có thể phụ thuộc vào các feature khác

Ví dụ, `privateEndpoint` có thể chỉ Supported khi account đã có network attachment phù hợp; `backup` yêu cầu retention tối thiểu theo data class; `autoscale` chỉ hoạt động khi có quota và monitoring. Resolver phải xét **ràng buộc tổ hợp**, không đánh giá mỗi checkbox riêng.

**Không suy ra "đáp ứng cùng API" là đáp ứng cùng SLA.** Một dịch vụ “S3-compatible” có thể khác ở consistency, object lock, multipart upload, metadata, event notifications, authentication và độ bền dữ liệu.

## 7. Yêu cầu của developer: phân biệt bắt buộc với ưu tiên

Một product request nên làm rõ **hard requirements** và **preferences**:

- **Hard requirement:** nếu không đáp ứng thì phải từ chối; ví dụ dữ liệu không rời phạm vi cho phép, encryption, RPO hoặc private connectivity.
- **Preference:** nền tảng có thể chọn phương án khác có giải thích; ví dụ ưu tiên region gần đội vận hành hoặc provider có chi phí thấp hơn.
- **Optional capability:** ứng dụng có thể hoạt động khi thiếu feature nhưng phải biết rõ sự khác biệt và chấp thuận theo contract.

Ví dụ:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceRequest
metadata:
  name: invoices-store
spec:
  serviceRef: service://billing/invoice-api
  environment: production
  capabilityRef: object-storage/private-standard@v1
  requirements:
    dataClass: internal
    encryptionAtRest: required
    privateConnectivity: required
    retention:
      mode: immutable-minimum
      days: 90
  preferences:
    preferredRegion: region-a1
    preferredProvider: cloud-a
  usage:
    expectedStoredGiB: 500
    expectedMonthlyEgressGiB: 50
~~~

**Contract và schema này chỉ là ví dụ.** Nếu capability `private-standard@v1` không thực sự cam kết immutable retention, đây có thể là yêu cầu vượt capability và phải bị từ chối hoặc dẫn developer tới capability phù hợp hơn; không được lặng lẽ thay `immutable-minimum` thành lifecycle expiration.

Giá trị như `preferredProvider` **không cấp quyền** truy cập provider và không tự ghi đè chính sách cư trú dữ liệu. Resolver dựa trên quyền, policy và registry được platform kiểm soát.

### Không tự sửa yêu cầu cứng

Nếu developer yêu cầu PITR trong 7 ngày nhưng backend chỉ có snapshot hằng ngày, hệ thống phải trả về **CapabilityNotSatisfied**, cho biết điều kiện nào không đạt. Không chuyển sang snapshot rồi báo Provisioned vì điều này thay đổi nghĩa vụ phục hồi.

Đối với ưu tiên, nền tảng có thể chọn phương án khác nhưng phải lưu và hiển thị **provider thực tế cùng lý do**, tránh tình trạng người dùng tin workload đã ở region A nhưng dữ liệu thực được cấp ở nơi khác.

## 8. Resolver: chọn một implementation có đủ bằng chứng

Resolver là nơi kiểm tra **khả năng đáp ứng ngữ nghĩa hợp đồng**, không chỉ một hàm ánh xạ `provider == X`.

### Quy trình lựa chọn

~~~mermaid
flowchart TD
    REQ["Request + requester identity"] --> AUTH["AuthZ, service owner, environment"]
    AUTH --> CONTRACT["Lookup contract/version"]
    CONTRACT --> CANDIDATES["Implementation registry candidates"]
    CANDIDATES --> POLICY["Filter: region, residency, security, tenant"]
    POLICY --> FEATURES["Filter: required features + semantics"]
    FEATURES --> OPERATIONS["Filter: lifecycle, capacity, quota, maturity"]
    OPERATIONS --> EVIDENCE["Verify conformance / evidence freshness"]
    EVIDENCE --> DECIDE{"Có candidate hợp lệ?"}
    DECIDE -->|Không| FAIL["CapabilityNotSatisfied + lý do"]
    DECIDE -->|Có| RANK["Rank theo preference/cost/latency"]
    RANK --> PLAN["Preview plan, impact, cost, provider"]
    PLAN --> APPROVE["Policy + approval nếu cần"]
    APPROVE --> APPLY["Apply/observe + inventory/catalog"]
~~~

**Filter trước, rank sau.** Không chọn phương án rẻ nhất rồi kiểm tra bảo mật bằng cách bỏ bớt yêu cầu. Nếu hai provider cùng đáp ứng hard requirements, có thể xếp hạng theo ưu tiên developer, latency, availability, chi phí ước tính và trách nhiệm vận hành.

### Pseudocode

~~~text
resolve(request, principal):
    authorize(principal, request.serviceRef, request.environment)

    contract = getContract(request.capabilityRef)
    validateRequestAgainstContract(request, contract)

    candidates = registry.listFor(contract.name, contract.version)

    rejected = []
    eligible = []

    for candidate in candidates:
        reasons = []
        reasons += evaluateResidencyAndDataPolicy(candidate, request)
        reasons += evaluateFeatureSemantics(candidate, request)
        reasons += evaluateLifecycleAndMaturity(candidate, request)
        reasons += evaluateQuotaCapacityAndTenancy(candidate, request)
        reasons += evaluateEvidenceCoverage(candidate, request)

        if reasons is not empty:
            rejected.append({candidate.id, reasons})
        else:
            eligible.append(candidate)

    if eligible is empty:
        return CapabilityNotSatisfied(
            requestedContract = contract.id,
            rejectedReasons = sanitize(rejected)
        )

    selected = rankEligible(eligible, request.preferences)
    return previewWithProviderDisclosure(selected, request)
~~~

Đây là pseudocode, không phải thư viện chạy được. Khi kiểm tra capacity, trạng thái backend có thể đổi giữa preview và apply; cần revalidation và error handling thay vì hứa cấp phát chắc chắn từ một lookup.

### Ví dụ kết quả từ chối

~~~json
{
  "code": "CAPABILITY_NOT_SATISFIED",
  "capabilityRef": "object-storage/private-standard@v1",
  "fieldPath": "spec.requirements.retention.mode",
  "requested": "immutable-minimum",
  "reason": "No approved implementation satisfies immutable retention in allowed regions",
  "availableAlternatives": [
    {
      "capabilityRef": "object-storage/compliance-retention@v1",
      "action": "select-different-capability"
    }
  ]
}
~~~

Chỉ hiển thị thông tin mà requester có quyền xem. Lý do từ chối không nên làm lộ account, topology hoặc provider configuration nhạy cảm.

## 9. Không dùng lowest common denominator một cách mù quáng

Có hai cực đoan:

1. **Chỉ giữ những feature chung thấp nhất:** mọi database trở thành “endpoint + username + password”, đánh mất PITR, failover, transaction semantics và mức bảo vệ.
2. **Giả vờ mọi provider có mọi feature:** form có một nút “high availability”, backend nào không hỗ trợ thì tự bỏ qua hoặc mô phỏng khác nghĩa.

Hướng thiết kế tốt hơn là **capability tiers hoặc profiles có hợp đồng rõ**.

| Profile ví dụ | Cam kết sản phẩm | Triển khai được ở đâu? |
|---|---|---|
| `database/dev-basic` | Test data, backup không bắt buộc, không hứa HA | Nhiều backend hợp lệ |
| `database/prod-standard` | Encryption, private access, scheduled backup, operation status | Backend đã được phê duyệt |
| `database/prod-pitr` | PITR với retention/RPO cụ thể và điều kiện kiểm chứng | Chỉ implementation đạt contract |
| `database/regulated` | Residency, audit, encryption, deletion protection và recovery đã chứng minh | Danh sách rất hạn chế |

Tất cả profile trên chỉ là **ví dụ thiết kế**. Khi công bố một profile, đội platform phải định nghĩa SLO, điều kiện, trách nhiệm, giá trị giới hạn và cách phát hiện không còn đáp ứng hợp đồng.

**Một IDP có thể rất dễ dùng mà vẫn có nhiều profile.** Mục tiêu UX là giúp developer chọn đúng loại nhu cầu, không ép họ trở thành chuyên gia provider để hiểu các khác biệt ẩn.

## 10. Adapter interface và normalized operations

Implementation adapter cần chuyển một capability có ngữ nghĩa sang API cụ thể, đồng thời **trả về những giới hạn mà nó không thể đảm bảo**.

~~~text
interface ProvisionerAdapter {
    describeCapabilities(context) -> CapabilityEvidence
    validate(request, context) -> ValidationResult
    preview(request, observedState) -> ChangePreview
    estimateCost(changePreview, assumptions) -> CostEstimate
    apply(approvedPlanRef, idempotencyKey) -> OperationRef
    observe(resourceRef, operationRef) -> ObservedState
    update(resourceRef, desired, context) -> OperationRef
    retire(resourceRef, deletionPolicy) -> OperationRef
}
~~~

Đây là interface minh họa, không phải SDK có sẵn. Không phải backend nào có thao tác `preview` đủ chi tiết hoặc trả trạng thái đồng bộ. Adapter có thể phản hồi **Partial/Unknown** kèm bằng chứng và giới hạn. Control plane phải dùng thông tin đó trong policy decision.

### Chuẩn hóa điều gì?

- Định danh logic/resourceRef, provider locator có quyền truy cập phù hợp.
- Nhóm action: create, update, replace, delete, retain, no-op, unknown.
- Operation: Requested, Planning, AwaitingApproval, Applying, Verifying, Ready, Failed, RecoveryRequired.
- Những conditions cần đạt: ResourceReady, PolicyApplied, AccessBound, BackupVerified.
- Error codes: UnsupportedFeature, PolicyViolation, QuotaExceeded, CapacityUnavailable, StalePlan, ProviderUnavailable.
- Cost estimate: period/currency, recurring/one-time, coverage, unknowns.
- Provenance: contract version, selected implementation, adapter version, state/plan revision.

### Không chuẩn hóa bằng cách làm mất thông tin

Nếu provider A cung cấp PITR còn provider B chỉ hỗ trợ snapshot, một trường `backupEnabled: true` không diễn đạt đủ khác biệt. Output cần mô tả **backup mode**, retention và trạng thái thực sự đáp ứng contract.

Nếu provider C không có API dry-run, adapter **không được phát một plan chi tiết giả**. Nó có thể báo “dự báo từ capability contract, backend không xác nhận thay đổi ở cấp từng resource”, từ đó chính sách yêu cầu approval bổ sung.
## 11. Policy và guardrails phải nhất quán về mục đích, không nhất thiết về lệnh

Một tổ chức có thể yêu cầu mọi workload production phải có encryption, private access, owner và audit. Mỗi provider có thể áp dụng các kiểm soát này qua dịch vụ và cấp khác nhau: organization policy, account-level policy, resource IAM, network gateway, admission controller hoặc operator.

Do đó, IDP nên đặt **policy ở cấp kết quả cần đạt** và ánh xạ sang các cơ chế thực thi của backend. Chỉ đặt trường `encrypted: true` trong request không chứng minh dữ liệu đã được mã hóa thực tế.

### Ba lớp thực thi nên phối hợp

| Lớp | Trách nhiệm | Kiểm tra ví dụ |
|---|---|---|
| **Product/API admission** | Xác thực caller, service owner, yêu cầu và giới hạn | Developer không sửa resource của team khác |
| **Plan/implementation policy** | Kiểm tra kế hoạch đã được chọn và guardrails backend | Bucket không public, resource không vượt region |
| **Runtime/compliance verification** | Quan sát trạng thái hiệu lực sau apply và trong vận hành | Quyền thật sự bị giới hạn, encryption hoạt động |

Một provider có thể hỗ trợ network endpoint private nhưng bắt buộc dùng loại gateway đặc thù. Provider khác có thể bảo vệ qua một policy nội bộ tương đương. Nếu cả hai đáp ứng contract, developer có thể thấy một capability chung; **thông tin về giới hạn kết nối và tác động chi phí vẫn phải được công bố**.

### Policy không phải là một flag tùy chọn

Một request phổ thông không được gửi `skipSecurityChecks: true`, tự khai `approvedBy` hoặc tự sửa registry để vượt qua guardrail. Với trường hợp ngoại lệ, nên có quy trình được ủy quyền: scope resource, lý do, approver, thời hạn, audit, điều kiện thu hồi và kiểm chứng trạng thái thực.

### Không đánh đổi cư trú dữ liệu lấy khả năng cấp phát

Nếu policy yêu cầu dữ liệu ở region A mà provider A thiếu capacity, resolver **không tự fail over sang region B trái residency** chỉ để nâng tỷ lệ request thành công. Nó phải từ chối hoặc cung cấp lựa chọn khác đã được policy cho phép.

## 12. Provider-specific extensions: dùng được nhưng không phá hợp đồng

Không phải tính năng hữu ích nào cũng có trong contract chung. Đôi khi developer thực sự cần một khả năng chỉ một provider cung cấp, chẳng hạn một phương thức backup hoặc accelerator đặc thù.

Có ba hướng thiết kế:

1. **Tạo một capability/profile riêng:** khi khác biệt thay đổi bản chất sản phẩm, ví dụ `database/pitr-7d` thay vì `database/basic`.
2. **Dùng extension được kiểm soát:** khi tính năng chỉ bổ sung mà không vi phạm bất biến chung, có schema, owner và policy cụ thể.
3. **Tạo lộ trình chuyên biệt có tài liệu:** khi workload không thể chuyển đổi một cách trung thực sang abstraction chung.

### Mẫu extension có phiên bản

~~~yaml
# Cấu trúc minh họa; các key không phải tên thật của provider
apiVersion: platform.example.org/v1
kind: DatabaseRequest
spec:
  capabilityRef: relational-db/production@v2
  requirements:
    privateConnectivity: required
    backupMode: scheduled
  providerExtension:
    provider: cloud-a
    schemaVersion: "v1"
    settings:
      specializedIndexFeature: enabled
~~~

Một extension phải thỏa:

- **Không thể vượt** security, identity, retention, residency và quota ở contract nền.
- Có typed schema, validation, docs, test và mapping version rõ.
- Chỉ được dùng với implementation đáp ứng nó, không tự động chuyển sang provider khác.
- Trạng thái được hiển thị là **provider-specific / reduced portability**.
- Khi thay provider phải đưa extension vào đánh giá migration; không âm thầm bỏ field.

**Không cho phép một blob như `rawTerraformVariables` hoặc `arbitraryCloudPolicy` trong đường self-service phổ thông** vì nó biến abstraction thành cửa hậu tới toàn bộ quyền backend.

### Nguyên tắc “escape hatch có chủ”

Trường hợp đặc biệt có thể chuyển sang support path hoặc platform engineering review. Nền tảng vẫn phải biết resource owner, source of truth, audit và cost. **Không buộc mọi nhu cầu hiếm phải được cung cấp dưới một form chung** nếu điều đó khiến bảo mật và vận hành không kiểm soát được.

## 13. Networking và identity: hai khu vực dễ tạo tương đương giả

### Network “private” không có một hình dạng duy nhất

Hai provider đều có thể quảng bá “private endpoint”, nhưng con đường kết nối có thể khác:

- Endpoint nằm trong một VPC/VNet, network segment hoặc cluster namespace cụ thể.
- Có cần peering, routing, DNS riêng, service gateway hay agent không?
- Traffic có qua Internet công cộng dù được mã hóa không, hay hoàn toàn trong mạng private theo định nghĩa của tổ chức?
- Có chi phí tính theo endpoint, lưu lượng hoặc data transfer không?
- Việc kết nối giữa account/region/tenant có được hỗ trợ không?
- Có bảo đảm network policy chặn caller không được cấp quyền và egress trái phép không?

Contract nên định nghĩa **phạm vi truy cập và điều kiện mạng** thay vì chỉ dùng một boolean `private: true`. Ví dụ: “Chỉ những workload identities được phê duyệt trong network domain staging mới kết nối được; không có public ingress; DNS được quản lý theo contract”.

### Workload identity không thể sao chép trực tiếp

Cloud A có thể dùng một cơ chế federation tới IAM role; cloud B có thể dùng managed identity; on-premises có thể dùng mTLS hoặc identity provider nội bộ. Đây có thể là các **phương thức thực thi khác nhau** cho yêu cầu chung: “workload nhận credential ngắn hạn, được giới hạn theo resource và environment”.

Nhưng phải phân biệt:

- **Service catalog identity:** mô tả service, owner và environment; không tự tạo quyền truy cập.
- **Runtime principal:** danh tính được chứng thực bởi hạ tầng đáng tin cậy.
- **Resource access binding:** quyền cụ thể giữa principal và resource.
- **Provider credentials:** kết quả trao đổi/ủy quyền, không phát tán qua catalog.
- **Authorization outcome:** quyền đã được backend áp dụng và kiểm chứng hay chưa.

Một request của developer ghi `serviceRef: billing-api` không chứng minh process đang chạy là billing-api. Resolver và adapter phải dùng identity mapping từ nguồn được xác thực.

### Ma trận identity portability

| Điều cần giữ chung | Cách backend có thể khác | Kiểm chứng |
|---|---|---|
| Workload đúng owner/environment | Token issuer, service account, managed identity | Subject, audience, tenant và trust boundary |
| Quyền tối thiểu theo resource | Native IAM, resource policy, DB roles | Effective access: allowed và denied cases |
| Credential ngắn hạn | Federation, mTLS, secret broker | Rotation, expiration và revocation |
| Tách staging/production | Account, project, namespace, principal scope | Không truy cập chéo trái policy |
| Audit có nguồn gốc | Cloud audit, Kubernetes audit, identity logs | Correlation ID tới operation/service |

**Đừng nói “cùng workload identity trên mọi provider” nếu chỉ tái sử dụng một tên chuỗi**, còn cơ chế trust và phạm vi quyền khác nhau hoặc chưa được kiểm thử.

## 14. Storage và dữ liệu: tương thích API không đồng nghĩa tương thích hành vi

Object storage, queue và database thường được chọn vì giao thức/API quen thuộc. Tuy nhiên, tính di động của client library khác xa tính di động của **dữ liệu, backup và operational semantics**.

### Object storage

Một API kiểu S3-compatible có thể cho phép GET/PUT object, nhưng chưa chứng minh các điều sau giống nhau:

- Consistency của thao tác đọc sau ghi, list và overwrite.
- Conditional requests, object versioning và retention/lock semantics.
- Cách xử lý metadata, multipart upload, tagging, event notifications.
- Giới hạn object size, request rate, storage class, retrieval latency.
- Tích hợp identity, encryption keys và audit.
- Xóa object versions, legal hold và chi phí chuyển dữ liệu.

Nếu capability product chỉ hứa GET/PUT private object, có thể nhiều backend đáp ứng. Nếu ứng dụng cần **immutable retention có kiểm chứng** hoặc event delivery theo nghĩa cụ thể, registry phải xét từng feature đó.

### Database

Dù hai backend dùng cùng SQL dialect hoặc cùng engine family, cần phân biệt:

- Version/extension, collation và timezone semantics.
- Transaction isolation, replication, failover và write consistency.
- Connection limit, connection pooling, TLS và identity.
- Backup/snapshot/PITR: retention, thời điểm khôi phục và vùng hỗ trợ.
- Performance/IOPS, storage growth, maintenance windows, patching.
- Export/import, schema migration, CDC, observability và migration cutover.

Ví dụ ứng dụng có yêu cầu **khôi phục về bất kỳ điểm nào trong bảy ngày**. Một provider chỉ có nightly snapshot không thể được đánh dấu Supported cho yêu cầu đó, ngay cả khi cả hai đều có `backupEnabled: true`.

### Queue và event streaming

Các tính năng dễ khác nhau: ordering, retention, duplicate delivery, visibility timeout, maximum payload size, throughput, dead-letter handling, transaction semantics và consumer offset. Một capability `event-queue/basic` không nên hứa exactly-once delivery chỉ dựa trên marketing của backend; cần định nghĩa ngữ nghĩa được bảo đảm tới application layer và test rõ.

## 15. Trạng thái IaC và dependency graph xuyên provider

Một lộ trình đa provider không có nghĩa một Terraform root module lớn với một state chứa mọi tài nguyên là thiết kế tốt nhất.

### Ranh giới state và ownership

- Đặt state theo owner, lifecycle, environment và phạm vi quyền phù hợp.
- Tài nguyên dùng chung như mạng hoặc identity federation có thể có state và owner riêng.
- Mỗi physical resource và field có **nguồn desired state chính thức**, tránh nhiều module/controller cùng ghi.
- Hạn chế lấy raw state của backend A làm API chung cho backend B; công bố typed outputs qua IDP inventory hoặc capability API.
- Mọi state có versioning/backup, encryption, lock và RBAC tương ứng mức dữ liệu nhạy cảm.
- Provider credentials của runner chỉ có phạm vi cần thiết, không dùng một admin identity xuyên tất cả cloud/tenant.

### Quy trình ví dụ

~~~mermaid
flowchart TB
    REQ["Service request"] --> RES["Resolved implementation + versions"]
    RES --> PLAN["Backend plan/API validation"]
    PLAN --> GATE["Policy, approval, cost and risk"]
    GATE --> OP["Platform operation record"]
    OP --> LOCK["Operation lock / state lock"]
    LOCK --> APPLY["Adapter-specific apply"]
    APPLY --> OBS["Read actual state and conditions"]
    OBS --> INVENTORY["Stable resourceRef + provider locator"]
    INVENTORY --> CAT["Service catalog projection"]
~~~

Không phải backend nào có state lock cùng cơ chế. Terraform state backend lock, Kubernetes reconciliation và managed API optimistic concurrency khác nhau. **Một operation queue ở cấp platform** giúp điều phối yêu cầu trùng, còn adapter vẫn phải áp dụng kiểm soát concurrency phù hợp backend.

### Không nên gom đa provider thành một giao dịch tưởng tượng

Một workflow có thể tạo compute ở cloud A, queue ở cloud B và identity binding ở hệ thống C. Không có bảo đảm giao dịch ACID trên tất cả. Nếu queue đã tạo nhưng network bị lỗi, cần trạng thái partial failure, checkpoints, idempotency key, compensation và runbook. **Không tự xóa dữ liệu khi rollback chỉ để đưa operation về trạng thái sạch.**

## 16. Vòng đời: tạo được không có nghĩa sửa, thay hoặc xóa được

Portability phải được đánh giá theo **toàn bộ lifecycle**, không chỉ API Create.

| Lifecycle action | Khác biệt thường gặp | Yêu cầu catalog/preview |
|---|---|---|
| Create | Quota, instance classes, async provisioning | Capacity constraints và time-to-Ready |
| Update in-place | Thuộc tính immutable giữa provider khác nhau | Mutability theo implementation |
| Scale | Auto-scaling, rate limits, sizing | Limits và tác động availability |
| Backup/restore | Snapshot, PITR, retention và restore time | RPO/RTO, evidence và test |
| Replace | ForceNew, DNS, identity, data migration | Phân loại replace/delete rõ |
| Region move | Hầu như là migration có dữ liệu/phụ thuộc | Cross-region policy, cost, cutover |
| Retire | Access revocation, backup và retention | Resource/operation statuses riêng |
| Delete | Soft delete, finalizer, delayed deletion | Conditions về xóa thực và phí còn lại |
| Import/adoption | Backend có/không hỗ trợ nhận resource có sẵn | Handover, state/owner, plan |
| Recover | Bảo đảm backup và operator runbook khác nhau | Không hứa rollback nếu chưa chứng minh |

### Ví dụ replace storage do khác semantics

Developer đổi từ provider A sang B cho bucket dùng bởi invoice-api. Nếu application chỉ dùng một logical `storageRef`, nó có thể ít phải sửa code. Nhưng platform vẫn phải:

1. Kiểm tra tính tương đương của contract mới, gồm retention, encryption và identity.
2. Tạo destination trong vùng được phép và xác minh policy.
3. Copy dữ liệu, object versions và metadata theo yêu cầu, kiểm tra integrity.
4. Chuyển app/consumer tới endpoint và credential path mới.
5. Quan sát cutover, xử lý in-flight writes/reads theo chiến lược.
6. Giữ source trong thời gian an toàn và retention, thu hồi grants cũ đúng lúc.
7. Chỉ delete source khi đạt đủ điều kiện và không còn hold/consumer.

**Một URI logic giữ nguyên không tự thực hiện data migration.** Cần rõ điểm không thể đảo ngược và chiến lược phục hồi sau khi workload bắt đầu ghi vào destination.

### Provider C không hỗ trợ thay đổi tại chỗ

Nếu user yêu cầu đổi storage class và provider C chỉ hỗ trợ replace, resolver phải trả preview `ReplaceRequired`, tác động dữ liệu/gián đoạn và approvals cần thiết. Không tự giả lập update in-place ở UI, dù provider A có thể thực hiện tại chỗ.

## 17. Chi phí đa provider: so sánh phải cùng giả định và ghi rõ phần thiếu

Chi phí là một trong những lý do phổ biến để lựa chọn provider. Nhưng tổng giá tính theo giờ của compute hoặc dung lượng storage thường **không đủ** để so sánh.

### Các hạng mục cần tách

| Nhóm | Ví dụ | Thường khó so sánh vì |
|---|---|---|
| Compute | vCPU, RAM, GPU, serverless duration | Pricing model, baseline/limits, usage |
| Storage | GiB-tháng, lớp lưu trữ, replica | Retrieval, IOPS, replication |
| Network | Ingress, egress, inter-region/inter-AZ | Đơn vị, chiều traffic, gateway |
| Managed services | Backup, HA replica, support | Phí cấu hình và mức hỗ trợ |
| Monitoring | Logs, metrics, traces | Retention, sampling và ingestion |
| Security | KMS, identity, private endpoints | Per-key, per-request, gateway |
| Migration | Data copy, dual-run, export/import | Phí một lần và thời gian cutover |
| Operations | Người trực on-call, patching, incident | Không luôn phản ánh trong hóa đơn cloud |
| Commitment/discount | Reserved capacity, hợp đồng nội bộ | Giá niêm yết khác chi phí thực |

### Ví dụ tính chi phí có giả định

Giả sử hai phương án **giả định hoàn toàn**, không phải bảng giá của provider thật:

- Phương án A: chi phí chạy ổn định 120 đơn vị tiền/tháng, backup 20, network 15; tổng **155/tháng**.
- Phương án B: chi phí chạy ổn định 100/tháng, backup 35, private endpoint 25, network 30; tổng **190/tháng**.
- Để chuyển A sang B phải trả thêm 80 tiền chuyển dữ liệu và 40 tiền chạy song song một lần; tổng migration **120**.

B rẻ hơn theo một hạng mục compute (100 so với 120) nhưng **đắt hơn theo phạm vi ước tính đầy đủ**: 190 so với 155 mỗi tháng, chưa kể migration. Cần cùng currency, cùng kỳ thời gian và cùng usage assumptions mới kết luận được.

Khi usage/egress chưa biết, biểu thị `PartialEstimate` hoặc `Unknown`. Không gán phần chưa có dữ liệu bằng 0. Một so sánh chỉ dùng list price mà không tính committed discount, taxation hoặc platform operation cost nên công bố rõ giới hạn.

### Không tối ưu bằng cách vi phạm hard requirements

Chi phí thấp không phải lý do bỏ đi encrypted storage, private network, retention hoặc vùng dữ liệu bắt buộc. Thuật toán ranking chỉ nên so sánh những implementation **đã vượt qua bộ lọc policy và capability semantics**.

## 18. Migration và exit strategy: đo portability bằng công việc thật

Tính di động không phải một cờ boolean. Có thể có các cấp:

1. **Request portability:** giữ nguyên manifest product contract khi đổi provider được hỗ trợ.
2. **Provisioning portability:** cùng API/control plane nhưng adapter khác.
3. **Application portability:** phần lớn code và deployment không cần sửa.
4. **Data portability:** có thể xuất, chuyển, kiểm tra và nạp dữ liệu đúng ngữ nghĩa.
5. **Operational portability:** backup, alert, incident, access, SLO và on-call vẫn đạt yêu cầu.
6. **Exit portability:** có phương án ra khỏi provider trong giới hạn downtime, chi phí, quyền và thời gian chấp nhận được.

Một workload có request portability cao nhưng data portability thấp vẫn có thể rất khó chuyển đổi khi dữ liệu lớn hoặc phụ thuộc nhiều tính năng provider-specific.

### Bảng đánh giá kế hoạch chuyển nhà cung cấp

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Feature bắt buộc có ở đích không? | Conformance matrix và test ở region/plan đích |
| Dữ liệu có thể xuất/nhập không? | Format, quota, API limits, tools, dry-run migration |
| Bao lâu để chuyển? | Dung lượng, băng thông, replication lag, cửa sổ downtime |
| Có thể cutover an toàn không? | Identity/DNS/network path, dual-read/write semantics |
| RPO/RTO được đáp ứng không? | Backup/replication test và runbook |
| Chi phí một lần bao nhiêu? | Egress, snapshot, dual-run, kỹ sư vận hành |
| Còn giữ gì ở provider cũ? | Retention, legal hold, audit, backups, billing |
| Sau cutover có rollback không? | Khả năng đồng bộ ngược và điểm không thể đảo ngược |

**Rời provider cần được thử nghiệm có kiểm soát, không chỉ có một sơ đồ slide.** Một chương trình platform có thể chọn những capability quan trọng và diễn tập migration với dữ liệu thử nghiệm để hiểu thực tế trước khi cần xử lý sự cố hoặc thay đổi chiến lược.

## 19. Quan sát và vận hành không được “trung lập” theo kiểu xóa mất ngữ cảnh

Một common status như `Ready` là hữu ích, nhưng khi backend xảy ra sự cố, developer và SRE cần biết **điều gì đang Ready, điều gì chưa và giới hạn quan sát**.

### Status contract minh họa

~~~yaml
apiVersion: platform.example.org/v1
kind: ProvisionedCapability
metadata:
  resourceRef: database://billing/invoice-api/prod/invoices
  serviceRef: service://billing/invoice-api
spec:
  capabilityRef: relational-db/production@v2
status:
  phase: Degraded
  implementation:
    id: db-cloud-b-v3
    provider: cloud-b
    region: region-b1
    adapterVersion: "3.4"
  observedAt: "2026-12-01T08:45:00Z"
  conditions:
    - type: ResourceProvisioned
      status: "True"
    - type: PrivateConnectivity
      status: "True"
    - type: BackupVerified
      status: "False"
      reason: RestoreTestMissing
    - type: ContractSatisfied
      status: "False"
      reason: BackupGuaranteeNotVerified
  observability:
    dashboardRef: dashboard://billing/invoice-api/prod/db
    runbookRef: runbook://platform/db-cloud-b
~~~

Đây là mô hình giả định. Nếu provider trả “backup enabled” nhưng platform chưa kiểm chứng restore theo cam kết, không thể đánh đồng với `BackupVerified=True`. Cần phân biệt **configured**, **provider reported** và **tested** theo ngữ nghĩa contract.

### SLO cần theo capability, không chỉ theo cloud

Có thể đo chung:

- Thời gian từ request được chấp nhận đến resource usable (p50/p95).
- Tỷ lệ operation create/update/delete đạt conditions.
- Tỷ lệ request bị từ chối do unsupported capability so với do quota/policy.
- Tỷ lệ lỗi adapter/provider và thời gian hồi phục.
- Drift và compliance trên các guardrails bắt buộc.
- Tỷ lệ trạng thái `Unknown`/lỗi quan sát đối với feature quan trọng.
- Sai lệch giữa cost estimate và actual theo đơn vị/usage rõ.
- Mức hoàn thiện catalog, runbook, owner và self-service completion.
- Developer satisfaction: họ hiểu được vì sao một provider được chọn và giới hạn của lựa chọn đó hay không?

Cũng cần **breakdown theo implementation/provider/region** để tránh một tỷ lệ thành công chung che giấu backend liên tục lỗi. Không công bố tên provider ở UI công khai nếu vi phạm chính sách thông tin, nhưng đội vận hành được ủy quyền phải có dữ liệu đủ để chẩn đoán.

### Quyền và dữ liệu nhạy cảm

Chỉ hiển thị physical locator, account, logs và resource attributes theo authorization. Raw Terraform state/plan, access keys, token, database password hoặc nội dung policy nhạy cảm **không phải dữ liệu catalog công khai**.

## 20. Contract testing xuyên provider: kiểm chứng lời hứa, không chỉ API trả 200

Một implementation không nên được gắn nhãn `production-approved` chỉ vì tạo resource thành công trong một lần thử. Cần **conformance suite** kiểm chứng các bất biến và giới hạn đã công bố.

### Ma trận kiểm thử

| Nhóm | Kịch bản | Kết quả mong muốn |
|---|---|---|
| Contract schema | Thiếu field bắt buộc, enum không hợp lệ | Reject với fieldPath và lý do |
| Capability support | Yêu cầu PITR ở backend không hỗ trợ | CapabilityNotSatisfied, không downgrade |
| Conditional feature | Private endpoint thiếu network prerequisite | Reject/require setup được giải thích |
| Security | Resource private không thể truy cập anonymous | Effective access bị chặn |
| Identity | Workload staging thử đọc resource production | Bị từ chối theo trust boundary |
| Region | Resource bị yêu cầu ngoài vùng cho phép | Resolver từ chối, không tự fallback trái policy |
| Availability | Simulate zone failure trong phạm vi test được phép | Đo điều kiện phục hồi đã cam kết |
| Backup | Tạo backup, thử restore dữ liệu mẫu | Khả năng phục hồi phù hợp contract |
| Drift | Sửa platform-owned field ngoài luồng | Finding/reconciliation đúng policy |
| Cost | Thiếu price cho egress | Partial/Unknown, không hiển thị 0 |
| Lifecycle | Đổi immutable field | Preview replace/migration, không báo in-place |
| Deletion | Resource chứa dữ liệu còn retention | Không xóa sớm dù API nhận request |
| Stale plan | Request/state đổi trong lúc duyệt | Không apply plan khác bản đã phê duyệt |
| Retry | Provider timeout sau create | Không tạo resource trùng |
| Error normalization | Backend trả quota/rate limit | Mã lỗi và remediation rõ, giữ nguyên chi tiết cần thiết |
| Observability | Backend báo success nhưng policy chưa hiệu lực | Không công bố Ready sớm |
| Catalog | Cùng resourceRef qua retry/migration có kiểm soát | Quan hệ owner/resource nhất quán |

### Phân lớp tests

1. **Unit tests:** resolver, policy filters, version compatibility, feature constraints và ranking.
2. **Adapter contract tests:** verify input/output/error mapping, operation states, idempotency và capability metadata.
3. **Integration tests:** cấp resource thật ở sandbox, kiểm tra quyền, encryption, network và status.
4. **Data tests:** backup/restore, retention, export/import, tính nhất quán và khả năng cutover.
5. **Lifecycle tests:** update, replace, retire, delete và xử lý missing resource.
6. **Security tests:** thử bypass registry, truyền raw provider config, giả owner, cross-tenant access.
7. **Failure-injection tests:** API timeout, capacity loss, rate limit, event duplicate, stale state và partial failure.
8. **Upgrade tests:** thay provider/module version, policy baseline và API contract mà không phá consumer.

Không dùng production data thật cho destructive experiments. Có thể xây test fixture với dữ liệu mẫu và policy sao cho có thể kiểm chứng semantics mà không ảnh hưởng khách hàng.

### Ghi nhận bằng chứng conformance

Registry nên lưu loại kiểm thử, kết quả, **provider/version/region/plan**, thời điểm test, người/automation thực hiện và trạng thái hết hiệu lực. Nếu API provider thay đổi hoặc một backend mới được đưa vào, không giả định chứng nhận cũ bao trùm mọi trường hợp.

**Unknown không phải lỗi xấu cần bị ẩn bằng mọi giá.** Nó là tín hiệu cần test thêm hoặc chuyển review; nguy hiểm chỉ xảy ra khi trình bày Unknown như Supported.

## 21. Quy trình đưa provider mới vào IDP

Thêm adapter là một thay đổi có tác động sản phẩm, bảo mật và vận hành; không chỉ là tích hợp API.

### Các bước triển khai có kiểm soát

1. **Xác định nhu cầu thật:** Những team/workload nào cần provider mới? Hard requirements là gì?
2. **Đối chiếu capability catalog:** Contract nào backend có thể đáp ứng, contract nào cần profile mới?
3. **Thiết kế trust boundary:** Account/tenant, network, workload identity, API credentials và RBAC.
4. **Xây implementation adapter:** Validate, preview, apply, observe, update, retire; xử lý lỗi và timeout.
5. **Ghi feature matrix:** Từng capability, vùng, size, limit, mutability và điều kiện hỗ trợ.
6. **Thiết lập state/operation model:** Backend state, khóa thao tác, idempotency và disaster recovery.
7. **Định nghĩa security baseline:** Encryption, private access, audit, data residency và delete protection.
8. **Định nghĩa cost model:** Recurring/one-time, billing dimensions, price freshness, coverage.
9. **Viết runbook/on-call:** Owner, SLO, backup, restore, drift, migration, break-glass và escalation.
10. **Chạy conformance tests:** Security, lifecycle, data, failure-injection, compatibility.
11. **Canary với một số workload:** Không mở cho toàn bộ tổ chức khi chưa có dữ liệu vận hành.
12. **Công bố catalog và nâng cấp:** Maturity status, hướng dẫn lựa chọn, rủi ro, supported regions.
13. **Theo dõi hiệu quả:** Độ trễ, lỗi, cost, user feedback; điều chỉnh capability/registry.
14. **Xử lý deprecation:** Thông báo, ngừng nhận mới, giữ trách nhiệm tài nguyên cũ và có exit path.

### Đừng đánh dấu production-ready theo số endpoint

Một adapter có đủ method create, update, delete chưa chứng minh backup, identity, retention và compliance đáp ứng sản phẩm. Maturity có thể là:

- `experimental`: thử nghiệm, không cho workload quan trọng.
- `preview`: giới hạn người dùng và capability.
- `production-approved`: đã đạt conformance, có SLO và runbook.
- `deprecated`: không nhận yêu cầu mới, duy trì tài nguyên hiện có trong giai đoạn chuyển đổi.

Các nhãn cần có định nghĩa và quyền phê duyệt; không để người viết adapter tự đổi thành production-approved mà bỏ qua review.

## 22. Ví dụ xuyên suốt: chọn database cho dịch vụ có dữ liệu nhạy cảm

Tổ chức có ba implementation giả định:

- **A-DB:** managed database ở cloud A, private endpoint và PITR 7 ngày trong region-a1; giá ước tính tương đối cao.
- **B-DB:** managed database ở cloud B, private endpoint trong region-b1; profile hiện có chỉ có snapshot hằng ngày.
- **C-DB:** database qua operator trên cluster nội bộ; đáp ứng private access, nhưng restore test chưa được kiểm chứng cho RPO đã yêu cầu.

Nhóm billing yêu cầu database production với:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceRequest
metadata:
  name: billing-ledger
spec:
  serviceRef: service://billing/ledger-api
  environment: production
  capabilityRef: relational-db/production-pitr@v1
  requirements:
    dataResidency: region-a1
    privateConnectivity: required
    encryption: required
    pitrDays: 7
    recovery:
      rpoMinutes: 15
  preferences:
    lowCost: true
~~~

**Tất cả dữ liệu và tên backend trong tình huống đều minh họa.** Để chính thức cam kết RPO 15 phút, cần chứng minh khả năng backup/replication và kiểm thử phù hợp chứ không chỉ thấy một flag PITR enabled.

### Resolver nên xử lý

| Candidate | Kết quả lọc | Giải thích |
|---|---|---|
| A-DB | Có thể hợp lệ nếu quota/capacity/test đạt | Ở đúng region và có PITR, nhưng còn cần kiểm tra RPO thực tế |
| B-DB | Reject | Khác region yêu cầu và không đáp ứng PITR profile |
| C-DB | Reject hoặc ReviewRequired | Chưa có bằng chứng restore/RPO; locality có thể phù hợp nhưng chưa đủ conformance |

Nếu A-DB đã đạt mọi hard requirement, giá cao hơn không phải lý do hạ cấp sang snapshot của B. Nếu A-DB hết capacity, IDP phải thông báo **không thể đáp ứng trong điều kiện hiện tại**, hoặc đề xuất thay đổi được người dùng chấp thuận và policy cho phép. Không cấp C-DB rồi âm thầm đổi điều kiện RPO.

### Preview cho developer

~~~yaml
# Kết quả tóm tắt minh họa
previewId: prev-ledger-db-019
selection:
  capability: relational-db/production-pitr@v1
  implementation: a-db-v3
  provider: cloud-a
  region: region-a1
  reason:
    - meets-data-residency
    - supports-private-endpoint
    - pitr-verified-for-requested-profile
constraints:
  - quota-and-capacity-must-be-valid-at-apply
  - backup-restore-conditions-must-be-verified
cost:
  currency: USD
  monthlyEstimate: partial
  exclusions:
    - network-egress
    - long-term-backup-growth
status: ApprovalRequired
~~~

Đây là một contract minh họa. IDP vẫn cần lưu plan integrity, policy/approval và observed conditions. Nên hiển thị các lựa chọn bị loại bằng lý do không nhạy cảm để developer hiểu vì sao B-DB không được chọn.

### Nếu sau này chuyển sang B-DB?

Đó không còn là “đổi option nhà cung cấp” đơn giản. Team phải xác nhận B-DB có profile tương đương mới, sau đó lập kế hoạch export/replication, cutover, backup, credential, data residency, egress và retention. Nếu B vẫn thiếu PITR, **migration không đáp ứng hợp đồng** và cần được từ chối hoặc thay đổi product requirement theo quy trình hợp lệ.

## 23. Bài tập tự thiết kế: portability của object storage

Một IDP đang tích hợp ba backend object storage:

| Tính năng | A | B | C |
|---|---|---|---|
| Private access | Có | Có | Có, cần network setup |
| Encryption at rest | Có | Có | Có, dùng KMS nội bộ |
| Immutable retention | Có | Không trong profile hiện tại | Chưa kiểm chứng |
| Cross-region replication | Có, theo vùng | Có, theo profile | Không |
| In-place region move | Không | Không | Không |
| Cost model | Phí storage + requests + egress | Phí storage + gateway + egress | Phí capacity + operations |
| Owner vận hành | Cloud provider + platform | Cloud provider + platform | Platform on-call |

Một nhóm muốn lưu hồ sơ ở vùng được chỉ định, **không cho xóa trước 180 ngày**, đồng thời cho phép chuyển từ A sang C về sau.

### Câu hỏi

1. Contract chung nên hứa những gì để không đánh lừa developer về retention?
2. Backend nào được đánh dấu Supported/Unsupported/Unknown cho immutable retention?
3. Có thể dùng `object-storage/private-standard` hay cần capability `compliance-retention` riêng?
4. Tại sao C không được chọn chỉ vì nó rẻ hơn theo phí storage?
5. “Dễ chuyển từ A sang C” cần bao gồm những bằng chứng về dữ liệu, policy và vận hành?
6. Một provider extension hợp lệ có thể là gì? Điều gì không được cho phép trong extension?
7. Khi cost preview thiếu egress, nên hiển thị thế nào?
8. Nếu provider A báo tài nguyên tạo thành công nhưng binding workload chưa áp dụng, status của capability là gì?
9. Nếu A và C đều có resource trong lúc migration, nguồn desired state/physical locator cần được quản lý ra sao?
10. Những kiểm thử nào sẽ chứng minh một backend mới thật sự đủ điều kiện production?

### Gợi ý lời giải

**Không nên** làm một abstraction “retentionDays=180” rồi tự ánh xạ sang lifecycle expiration ở B hoặc C; đó không phải immutable retention. Nên có một contract/profile riêng với ngữ nghĩa rõ, kiểm tra effective retention và điều kiện delete.

A có thể là Supported trong phạm vi test/region của ví dụ; B Unsupported với profile hiện tại; C Unknown cho đến khi có kiểm thử và tài liệu bảo đảm tương đương. Unknown không được coi như Supported cho dữ liệu có nghĩa vụ giữ bắt buộc.

Tính di động từ A sang C phụ thuộc **data export/import, object versions, retention history, key management, access bindings, endpoint compatibility, cutover, khả năng rollback và trách nhiệm on-call**. Nếu C không thể đáp ứng retention, migration cần bị chặn hoặc chuyển qua lựa chọn đã được phê duyệt đáp ứng chính sách; không đổi yêu cầu cứng để hợp thức hóa backend.

Cost preview cần tách phạm vi đã tính và unknown; capability chỉ Ready khi resource và các điều kiện quyền/policy bắt buộc đã đạt. Trong migration, logical resourceRef phải có mapping/version rõ với source/destination; **không được gắn hai writer vô điều kiện vào cùng một trạng thái mong muốn**.

## 24. Checklist nghiệm thu cho tích hợp đa nhà cung cấp

- [ ] Service catalog công bố capability/profile với semantics, version, giới hạn và owner rõ.
- [ ] Các yêu cầu bất biến của sản phẩm tách khỏi chi tiết triển khai từng backend.
- [ ] Implementation registry có provider, adapter version, vùng, maturity, feature constraints và evidence.
- [ ] Feature matrix phân biệt Supported, Conditional, Unsupported, Unknown và Deprecated.
- [ ] Quyền, network, data residency, quota và bảo mật là hard requirements, không bị tối ưu chi phí ghi đè.
- [ ] Developer request phân biệt requirement với preference; không âm thầm downgrade yêu cầu cứng.
- [ ] Resolver filter theo semantics/policy trước khi rank theo cost, latency và ưu tiên.
- [ ] Khi không có implementation phù hợp, API giải thích chính xác giới hạn và hướng xử lý.
- [ ] Provider-specific extension có schema, chính sách, version và cảnh báo reduced portability.
- [ ] Không cho raw provider/IaC parameter vượt guardrails qua self-service thông thường.
- [ ] Adapter chuẩn hóa operation, errors, output references và status nhưng không che unknowns.
- [ ] Identity, private connectivity và encryption được verify ở trạng thái hiệu lực.
- [ ] Tương thích protocol được phân biệt với durability, consistency, backup và operation semantics.
- [ ] IaC state, runner identity, resource ownership và concurrency được phân vùng phù hợp.
- [ ] Plan/approval gắn đúng request revision, implementation và state; stale plan không được apply.
- [ ] Cost preview có currency, kỳ tính, usage assumptions, one-time/recurring, coverage và unknowns.
- [ ] Lifecycle matrix công bố mutability, replace, migration, backup, retire và delete khác nhau.
- [ ] Data migration có integrity, RPO/RTO, cutover, quyền, retention và chi phí chuyển.
- [ ] Không coi logical URI hoặc SDK tương thích là bằng chứng portability dữ liệu.
- [ ] Trạng thái Ready/Degraded/Unknown thể hiện nguồn evidence và điều kiện chưa đạt.
- [ ] Raw secrets, state và plan được bảo vệ; catalog chỉ công bố chi tiết có quyền.
- [ ] Conformance suite kiểm tra schema, security, identity, lifecycle, backup, cost, failure và drift.
- [ ] Evidence conformance gắn với provider/region/version và được rà soát khi có thay đổi.
- [ ] Provider mới có runbook, on-call, SLO, canary, incident path và kế hoạch deprecation.
- [ ] Có metric theo backend về time-to-Ready, errors, unknown coverage, cost và developer satisfaction.

### Kết luận

**Giữ khả năng tích hợp nhiều nhà cung cấp mà không che mất giới hạn thực tế** là một yêu cầu thiết kế sản phẩm của Internal Developer Platform. IDP có thể thống nhất cách developer yêu cầu tài nguyên, theo dõi operation và tìm kết quả trong service catalog, nhưng không được biến những khác biệt về bảo mật, tính nhất quán dữ liệu, khả năng phục hồi, giới hạn vùng, chi phí và trách nhiệm vận hành thành một lời hứa sai.

Giải pháp bền vững là **capability contracts rõ ngữ nghĩa, implementation registry có bằng chứng, feature negotiation minh bạch, resolver không downgrade yêu cầu cứng, adapter báo đúng giới hạn, lifecycle/migration plan và kiểm thử conformance thực tế**. Nhờ đó, các golden paths có thể mở rộng từ một backend sang nhiều provider mà developer vẫn hiểu mình nhận được điều gì, điều gì chưa được hỗ trợ và điều gì phải đánh đổi trước khi đưa tài nguyên vào vận hành.


