# Trừu tượng hóa quá nhiều khiến người dùng không hiểu giới hạn và không thể chẩn đoán

Internal Developer Platform (IDP) cần che bớt những chi tiết hạ tầng mà developer không phải tự xử lý mỗi ngày. Một Golden Path tốt giúp tạo service, cấp database, cấu hình identity và triển khai mà không buộc người dùng phải hiểu từng API của cloud provider. Tuy nhiên, nếu platform trừu tượng hóa quá sâu, người dùng có thể không biết hệ thống đang tạo resource gì, giới hạn ở đâu, thành phần nào chịu trách nhiệm và phải kiểm tra ở đâu khi workflow thất bại.

Đây là một dạng lỗi thiết kế thường xuất hiện khi platform cố gắng cung cấp một giao diện duy nhất cho nhiều công nghệ khác nhau. Các khác biệt quan trọng giữa provider, runtime, network, storage, quota và failure semantics bị làm phẳng thành vài lựa chọn chung. Developer thấy thao tác rất đơn giản khi mọi thứ hoạt động, nhưng khi gặp lỗi chỉ nhận thông báo chung như “Provisioning failed” hoặc “Platform unavailable”. Họ không có operation ID, resource reference, trạng thái từng bước hay đường dẫn tới log phù hợp để tự chẩn đoán.

Mục tiêu của abstraction là giảm tải nhận thức và chuẩn hóa những phần lặp lại, đồng thời giữ lại thông tin cần thiết để người dùng hiểu khả năng, giới hạn và hành vi của hệ thống. Một abstraction tốt làm cho hành động phổ biến trở nên đơn giản, nhưng vẫn giải thích được nó đang làm gì, có thể thất bại ra sao và khi nào cần chuyển sang chế độ chuyên sâu.

## 1. Vì sao IDP cần trừu tượng hóa

Developer không nên phải học mọi chi tiết của từng cloud provider, Kubernetes cluster, CI/CD engine hoặc secret manager chỉ để hoàn thành một công việc thông thường. Platform team tạo abstraction để:

- Chuẩn hóa quy trình tạo và vận hành service.
- Đóng gói cấu hình an toàn thành template và Golden Path.
- Áp dụng policy, quota và security defaults nhất quán.
- Giảm số bước thủ công và số quyết định lặp lại.
- Cung cấp API ổn định trước thay đổi của provider.
- Cho phép developer tập trung vào logic sản phẩm.

Ví dụ, một form “Tạo database cho service” có thể tự động chọn subnet, encryption, backup policy, monitoring và secret reference theo môi trường. Developer chỉ cần chọn engine, tier và data classification trong phạm vi được phép.

Nhưng form đó vẫn cần giải thích tier có giới hạn gì, region nào được hỗ trợ, quota còn bao nhiêu, database có thể scale tới đâu và cách truy cập endpoint. Nếu platform che cả những thông tin này, người dùng không thể đưa ra lựa chọn đúng hoặc hiểu vì sao request bị từ chối.

## 2. Phân biệt abstraction hữu ích và abstraction quá mức

Abstraction hữu ích loại bỏ chi tiết không cần thiết cho quyết định hiện tại nhưng vẫn giữ lại contract và thông tin vận hành quan trọng. Abstraction quá mức che đi những khác biệt ảnh hưởng tới kết quả, chi phí, hiệu năng, bảo mật hoặc khả năng phục hồi.

| Abstraction hữu ích | Abstraction quá mức |
|---|---|
| Cung cấp default an toàn và giải thích được | Áp một default duy nhất cho mọi workload |
| Chuẩn hóa API nhưng giữ provider-specific capability có chủ đích | Làm phẳng mọi provider thành lowest common denominator |
| Hiển thị giới hạn, quota và compatibility | Ẩn giới hạn để giao diện trông đơn giản |
| Trả lỗi có ngữ cảnh và operation reference | Chỉ trả “request failed” |
| Có advanced view và escape hatch được kiểm soát | Không cho xem cấu hình hoặc state thực tế |
| Tách thao tác phổ biến khỏi cấu hình hiếm | Gộp nhiều thao tác có semantics khác nhau vào một nút |
| Giữ resource identity và provider reference | Ẩn hoàn toàn resource ID và ownership |

### 2.1. Dấu hiệu nhận biết

- Developer phải hỏi platform team về những giới hạn cơ bản của một capability.
- Tài liệu nói “platform tự xử lý” nhưng không mô tả phạm vi và điều kiện.
- Khi workflow lỗi, không biết lỗi thuộc portal, workflow engine, provider hay policy.
- Support phải truy cập nhiều hệ thống mới tìm được operation tương ứng.
- Người dùng phải mở ticket để thực hiện một thao tác hợp lệ nhưng không được expose.
- Provider-specific behavior bị ẩn cho tới khi xảy ra incident.
- Một thay đổi nhỏ trong abstraction làm hỏng nhiều workload khác nhau.
- Workaround riêng xuất hiện trong script hoặc tài liệu của từng team.

### 2.2. Đo mức abstraction

Không nên đo chất lượng bằng số field bị ẩn hoặc số click giảm. Cần đo task completion, thời gian chẩn đoán, số lần escalation, tỷ lệ workaround, độ rõ của error message và số incident do kỳ vọng sai.

## 3. Abstraction boundary trong kiến trúc IDP

IDP thường có nhiều lớp abstraction:

1. Developer portal và UX.
2. Service catalog và ownership model.
3. Template và Golden Path.
4. Self-service API và workflow orchestration.
5. Platform capability/resource model.
6. Provider adapters và infrastructure APIs.
7. Runtime, cloud resources và data plane.

Mỗi lớp cần biết thông tin nào nó sở hữu, thông tin nào nó chỉ chuyển tiếp và thông tin nào phải được hiển thị cho người dùng.

~~~mermaid
flowchart TB
    Dev["Developer"] --> Portal["Portal / CLI"]
    Portal --> Catalog["Service catalog"]
    Portal --> API["Self-service API"]
    API --> Workflow["Workflow orchestration"]
    Workflow --> Capability["Platform capability contract"]
    Capability --> AdapterA["Cloud adapter"]
    Capability --> AdapterB["Kubernetes adapter"]
    Capability --> AdapterC["CI/CD adapter"]
    AdapterA --> RuntimeA["Cloud resources"]
    AdapterB --> RuntimeB["Cluster workloads"]
    AdapterC --> RuntimeC["Delivery pipeline"]
    RuntimeA --> Evidence["Operation state and evidence"]
    RuntimeB --> Evidence
    RuntimeC --> Evidence
    Evidence --> Portal
~~~

Sơ đồ cho thấy kết quả và bằng chứng cần đi ngược về portal. Nếu abstraction chỉ truyền lệnh xuống provider mà không đưa operation state, resource reference và error context trở lại, developer sẽ bị mất khả năng chẩn đoán.

### 3.1. Xác định abstraction owner

Với mỗi lớp, ghi rõ:

- Owner chịu trách nhiệm về contract.
- Consumer và use case được hỗ trợ.
- Provider hoặc dependency phía dưới.
- Các giới hạn và non-goals.
- Error model và observability contract.
- Versioning và compatibility policy.

Nếu không có owner rõ, mỗi team có thể hiểu capability theo một cách khác nhau.

## 4. Không che giấu giới hạn của capability

Mọi abstraction đều có phạm vi. Một API “Tạo database” cần công bố những điều kiện ảnh hưởng tới người dùng:

- Engine và version được hỗ trợ.
- Region và environment khả dụng.
- Tier, CPU, memory, storage và connection limits.
- Backup, restore và retention.
- Encryption và key ownership.
- Network reachability và private endpoint requirements.
- Quota, cost profile và provisioning time.
- Maintenance window và upgrade policy.
- Các thao tác scale, resize hoặc restore có downtime hay không.

### 4.1. Capability contract

Capability contract nên có:

| Thành phần | Nội dung |
|---|---|
| Purpose | Capability giải quyết công việc gì |
| Inputs | Field bắt buộc, optional và default |
| Constraints | Giới hạn, quota, region, version |
| Side effects | Resource hoặc permission được tạo/thay đổi |
| Outputs | Resource reference, endpoint và operation ID |
| Lifecycle | Update, scale, backup, restore, delete |
| Failure semantics | Retryable, terminal, partial hoặc unknown |
| Observability | Logs, events, metrics và operation history |
| Support boundary | Platform, provider hay service owner chịu trách nhiệm |

### 4.2. Capability matrix

Khi nhiều provider có khác biệt, công bố ma trận thay vì giả vờ chúng giống nhau:

| Capability | Provider A | Provider B | Hành vi cần giải thích |
|---|---|---|---|
| Automated backup | Có | Có, giới hạn theo tier | Backup schedule và retention khác nhau |
| Point-in-time restore | Có | Chỉ một số region | Điều kiện và recovery window |
| Online resize | Có | Có thể restart | Downtime và maintenance behavior |
| Private endpoint | Có | Cần network integration | Phụ thuộc VPC/project |
| Cross-region replica | Có | Chưa hỗ trợ | Không được ẩn khác biệt này |

Không cần đưa mọi khác biệt vào màn hình đầu tiên. Nhưng chúng phải có trong capability detail, validation và API response.

## 5. Leaky abstraction: khi chi tiết bên dưới vẫn ảnh hưởng kết quả

Một abstraction bị “rò rỉ” khi hành vi của hệ thống phía dưới vẫn tác động trực tiếp tới người dùng, dù giao diện đã cố che nó.

### 5.1. Database provisioning

Portal chỉ có lựa chọn “small/medium/large”, nhưng provider có quota connection khác nhau. Một service hoạt động tốt ở provider A có thể hết connection trên provider B.

Giải pháp: hiển thị connection budget, tier mapping và giới hạn theo provider. Nếu capability không đáp ứng một workload, validation cần từ chối sớm và giải thích lý do.

### 5.2. Kubernetes workload

Portal cho chọn “High availability”, nhưng thực tế cần đủ node capacity, topology spread, PodDisruptionBudget và replica count. Nếu cluster không có capacity, request có thể tạo deployment nhưng pod không schedule được.

Giải pháp: contract cần định nghĩa rõ HA profile, prerequisite, capacity validation và trạng thái SCHEDULED_PENDING_CAPACITY. Không hiển thị “Ready” chỉ vì manifest đã được apply.

### 5.3. CI/CD abstraction

Một nút “Deploy” che nhiều pipeline khác nhau. Một pipeline có approval, pipeline khác deploy trực tiếp; một pipeline tạo artifact trước, pipeline khác build trong lúc deploy.

Giải pháp: chuẩn hóa intent và trạng thái chung, nhưng giữ release policy, approval requirement và artifact provenance trong operation detail.

### 5.4. Secrets và identity

Portal cho chọn “Connect to database” nhưng không nói workload identity có được hỗ trợ ở môi trường đó hay không. Người dùng tưởng secret đã được cấp trong khi service account chưa có quyền đọc.

Giải pháp: capability contract phải mô tả identity mode, permission boundary, propagation delay và cách xác minh quyền.

## 6. Thiết kế API không làm mất thông tin quan trọng

API là contract thật của abstraction. Portal đơn giản không thể bù cho API mơ hồ.

### 6.1. Input schema có validation rõ

Ví dụ API request tạo database:

~~~json
{
  "serviceId": "svc-orders",
  "environment": "production",
  "engine": "postgres",
  "version": "16",
  "sizeProfile": "medium",
  "region": "asia-southeast1",
  "dataClassification": "confidential",
  "availabilityProfile": "multi-zone"
}
~~~

API cần trả validation error có field, constraint và remediation. Không chấp nhận giá trị mơ hồ rồi để provider từ chối sau nhiều phút.

### 6.2. Error envelope có thể hành động

Ví dụ:

~~~json
{
  "code": "CAPACITY_PROFILE_UNAVAILABLE",
  "message": "Profile multi-zone chưa khả dụng tại region đã chọn.",
  "details": {
    "field": "availabilityProfile",
    "requested": "multi-zone",
    "region": "asia-southeast1",
    "supportedProfiles": ["single-zone"],
    "retryable": false
  },
  "operationId": "op-01JEXAMPLE",
  "documentationUrl": "https://platform.example.com/docs/capabilities/database"
}
~~~

Thông báo không nên lộ secret, internal hostname hoặc dữ liệu nhạy cảm. Nhưng cần đủ thông tin để người dùng hiểu điều kiện bị vi phạm và bước tiếp theo.

### 6.3. Không chuẩn hóa mất error semantics

Adapter có thể map provider error về canonical code, nhưng cần giữ:

- Provider code và request ID.
- Operation ID của platform.
- Retryability và retry-after nếu có.
- Resource reference.
- Failure stage.
- Partial/unknown outcome.

Canonical error giúp người dùng không phải học từng provider; native detail giúp operator chẩn đoán khi canonical mapping chưa đủ.

## 7. Thiết kế workflow có trạng thái quan sát được

Workflow dài không nên chỉ có hai trạng thái SUCCESS và FAILED. Người dùng cần biết operation đang ở bước nào và điều gì đang chờ.

Một state model minh họa:

~~~text
REQUESTED
  -> VALIDATING
  -> APPROVAL_PENDING
  -> PROVISIONING
  -> CONFIGURING
  -> VERIFYING
  -> READY

Failure branches:
  -> REJECTED
  -> FAILED_RETRYABLE
  -> FAILED_TERMINAL
  -> OUTCOME_UNKNOWN
  -> MANUAL_ACTION_REQUIRED
  -> ROLLING_BACK
  -> ROLLBACK_FAILED
~~~

### 7.1. Hiển thị step-level progress

Mỗi step cần có:

- Tên và mục đích.
- Bắt đầu/kết thúc.
- Trạng thái.
- Dependency hoặc prerequisite.
- Error code nếu thất bại.
- Retry hoặc remediation action.
- Resource reference được tạo hoặc thay đổi.

### 7.2. Unknown outcome

Nếu provider timeout sau khi đã commit resource, platform không được báo đơn giản là failed rồi tự tạo lại. Trạng thái OUTCOME_UNKNOWN cần cho biết platform đang xác minh provider state, operation ID và cách người dùng theo dõi.

### 7.3. Không giấu partial success

Một workflow có thể tạo database thành công nhưng thất bại ở bước cấp secret. Portal cần thể hiện database đã tồn tại và secret chưa được liên kết. Nếu chỉ báo “Create database failed”, người dùng có thể retry và tạo database thứ hai.

## 8. Error message cần giúp người dùng hành động

Một lỗi tốt trả lời bốn câu hỏi:

1. Điều gì đã xảy ra?
2. Ảnh hưởng tới resource hoặc workflow nào?
3. Người dùng có thể làm gì tiếp theo?
4. Khi nào cần chuyển cho platform team và cung cấp bằng chứng gì?

| Thông báo yếu | Thông báo có ích hơn |
|---|---|
| Provisioning failed | Provider từ chối tạo database vì quota storage của project đã đạt giới hạn |
| Deployment error | Deployment đã được tạo nhưng pod không schedule được do thiếu CPU trên node pool |
| Permission denied | Workload identity thiếu quyền secretAccessor trên secret reference đã chọn |
| Timeout | Provider chưa trả kết quả; operation đang xác minh resource state, không gửi request mới |
| Policy failed | Request vi phạm policy prod-requires-private-endpoint; chọn network profile được hỗ trợ hoặc gửi exception request |

### 8.1. Error taxonomy

Phân loại lỗi theo nguyên nhân:

- Input validation.
- Authorization.
- Policy decision.
- Quota/capacity.
- Provider/API.
- Network/dependency.
- Workflow/orchestration.
- Configuration drift.
- Partial failure.
- Unknown outcome.
- User action required.

Error taxonomy giúp dashboard, support routing và tài liệu dùng cùng một ngôn ngữ.

### 8.2. Error ownership

Mỗi nhóm lỗi cần có owner:

| Error class | Owner chính |
|---|---|
| Input invalid | Capability/API owner |
| Policy rejected | Policy owner hoặc requester để sửa input |
| Platform controller failure | Platform engineering |
| Provider outage/quota | Cloud/provider owner |
| Service configuration | Service owner cùng platform support |
| Identity/permission | Identity/security owner |

Không đẩy mọi lỗi về một hàng đợi “platform issue”.

## 9. Debuggability và operation evidence

Người dùng cần một đường đi từ request tới resource và từ error tới bằng chứng.

Mỗi operation nên có:

- Operation ID ổn định.
- Request timestamp và requester/team context phù hợp.
- Capability và version.
- Input đã redact.
- Workflow/step history.
- Provider request ID.
- Resource IDs và external links.
- Policy decision và policy version.
- Retry/compensation history.
- Final state và verification result.

### 9.1. Operation detail view

Portal có thể hiển thị:

~~~text
Operation: op-01JEXAMPLE
Capability: database.provision
Status: MANUAL_ACTION_REQUIRED

Steps:
  validate-request       SUCCEEDED
  check-policy           SUCCEEDED
  create-database        SUCCEEDED
  bind-workload-identity FAILED
  verify-connectivity    BLOCKED

Resource:
  database: db-orders-prod-01
  provider-request: req-7f92...

Next action:
  Review identity binding permission.
~~~

Đây là dữ liệu vận hành hữu ích hơn một thanh tiến trình không có chi tiết.

### 9.2. Correlation

Giữ correlation giữa:

- Portal request ID.
- Platform operation ID.
- Workflow execution ID.
- Provider request ID.
- Trace ID.
- Resource ID.
- Incident ID nếu có.

Correlation ID không nên chứa thông tin cá nhân hoặc secret. Có thể cung cấp một mã hỗ trợ để developer gửi cho platform team.

### 9.3. Explain plan

Trước khi apply thay đổi có side effect, platform nên có dry-run hoặc explain plan:

- Resource nào được tạo/sửa/xóa.
- Policy nào được áp dụng.
- Chi phí hoặc quota dự kiến.
- Dependency nào bị ảnh hưởng.
- Thao tác nào có downtime.

Explain plan làm rõ hành vi của abstraction trước khi người dùng xác nhận.

## 10. Giữ escape hatch có kiểm soát

Không phải workload nào cũng phù hợp với Golden Path chung. IDP cần cách xử lý trường hợp hợp lệ nằm ngoài abstraction.

Escape hatch có thể gồm:

- Advanced configuration trong giới hạn policy.
- Provider-specific option được công bố.
- Adapter hoặc extension có contract.
- Request exception có owner và expiry.
- Link tới native console hoặc tài liệu chuyên sâu với quyền phù hợp.
- Handoff sang team chuyên trách.

### 10.1. Escape hatch không phải bypass policy

Một lựa chọn nâng cao vẫn phải tuân thủ identity, audit, security và ownership. Không nên cung cấp nút Raw provider access dùng credential admin chung.

### 10.2. Ghi nhận nhu cầu ngoài Golden Path

Nếu nhiều team liên tục cần cùng một escape hatch, đó có thể là dấu hiệu capability contract thiếu một option hợp lệ. Theo dõi tần suất, lý do và effort xử lý để quyết định có nên mở rộng abstraction.

### 10.3. Có đường quay về

Advanced option cần mô tả khả năng quay về default profile, điều kiện migration và các field không thể đổi sau khi resource được tạo.

## 11. Progressive disclosure trong developer experience

Không cần hiển thị mọi chi tiết cho mọi người ngay từ đầu. Dùng progressive disclosure:

- Quick path: lựa chọn phổ biến với default an toàn.
- Capability details: giới hạn, compatibility và cost profile.
- Advanced settings: option cho use case đặc biệt.
- Operation details: step state, provider reference và error evidence.
- Troubleshooting: hướng dẫn theo error code và symptom.

Người mới có thể hoàn thành task thông thường mà không bị quá tải. Người có kinh nghiệm vẫn có thể truy cập thông tin chuyên sâu khi cần.

### 11.1. Hiển thị giới hạn đúng thời điểm

Giới hạn cần được hiển thị trước khi submit nếu có thể kiểm tra trước. Ví dụ, quota còn lại, region availability, version compatibility và required approval nên được validate ở form/API trước khi bắt đầu provisioning.

### 11.2. Default phải có giải thích

Một default tốt nên nói rõ:

- Vì sao được chọn.
- Áp dụng cho môi trường nào.
- Có thể thay đổi không.
- Hệ quả chi phí/availability.
- Ai phê duyệt nếu muốn đổi.

Default ẩn có thể tạo ra một hệ thống khó dự đoán.

## 12. Documentation là một phần của abstraction contract

Tài liệu cần giúp người dùng hiểu cả happy path và giới hạn.

Với mỗi capability, tài liệu nên có:

1. Capability làm gì và không làm gì.
2. Prerequisites và quyền cần thiết.
3. Input, default và validation.
4. Quota, region, version và compatibility.
5. Resource hoặc side effect được tạo.
6. Workflow states và thời gian thường gặp.
7. Error codes và remediation.
8. Cách xem operation history và logs.
9. Cách retry, cancel hoặc rollback.
10. Support boundary và thông tin cần gửi khi mở ticket.

### 12.1. Ví dụ phải thể hiện cả giới hạn

Một quickstart không nên chỉ có lệnh thành công. Cần có ví dụ lỗi quota, permission và unsupported region để developer biết platform sẽ phản hồi ra sao.

### 12.2. Đồng bộ tài liệu với version

Capability contract, API schema và docs cần có version tương thích. Khi thay đổi behavior, update release notes, migration guide và error reference.

## 13. Phân biệt lỗi do abstraction và lỗi do provider

Khi có incident, cần xác định tầng gây lỗi mà không bắt developer phải tự điều tra toàn bộ stack.

~~~mermaid
flowchart TD
    A["Developer request"] --> B{"Input valid?"}
    B -- No --> C["Return field-level validation"]
    B -- Yes --> D{"Authorization and policy pass?"}
    D -- No --> E["Show policy/permission reason"]
    D -- Yes --> F["Workflow orchestration"]
    F --> G{"Adapter call succeeds?"}
    G -- No --> H["Preserve provider error and request ID"]
    G -- Yes --> I["Verify resource state"]
    I --> J{"Resource ready?"}
    J -- Yes --> K["Return resource reference and operation evidence"]
    J -- No --> L["Show partial/unknown state and next action"]
~~~

### 13.1. Triage sequence

1. Xác định operation ID và thời điểm.
2. Kiểm tra input validation và policy decision.
3. Kiểm tra workflow step thất bại.
4. Đọc adapter/provider code và request ID.
5. Xác minh resource thực tế.
6. Kiểm tra quota, network, identity và dependency.
7. Xác định retryability và side effect.
8. Chọn retry, compensation, manual action hoặc escalation.

### 13.2. Tránh chuyển lỗi vòng quanh

Portal không nên đẩy mọi lỗi sang cloud team; cloud team không nên yêu cầu developer mở ticket mới nếu operation ID đã có đủ evidence. Hệ thống cần routing theo error class và giữ context xuyên suốt.

## 14. Ví dụ end-to-end: tạo database qua abstraction

Developer cần database cho service orders. Golden Path cung cấp profile standard và high-availability.

### 14.1. Thiết kế quá trừu tượng

Portal chỉ có một nút “Create database”. Khi request thất bại, nó hiển thị “Something went wrong”. Developer không biết:

- Engine/version nào được chọn.
- Region và availability profile nào được dùng.
- Resource đã được tạo hay chưa.
- Quota nào bị thiếu.
- Ai chịu trách nhiệm bước tiếp theo.
- Có thể retry an toàn không.

Developer retry nhiều lần, tạo thêm resource và mở ticket thiếu operation reference.

### 14.2. Thiết kế có contract rõ

Portal hiển thị:

- Engine và version được hỗ trợ.
- Profile và giới hạn connection/storage.
- Region và availability options.
- Cost estimate và quota availability.
- Data classification và network requirements.
- Expected provisioning time.

Sau khi submit, operation detail cho biết validation, policy, provisioning, identity binding và connectivity verification. Nếu database tạo thành công nhưng identity binding thất bại, portal hiển thị database reference và action cần thiết, đồng thời khóa retry tạo database mới.

### 14.3. Acceptance criteria

- Người dùng hiểu profile trước khi submit.
- Input không hợp lệ bị từ chối trước provider call.
- Mọi operation có ID và step history.
- Partial success được thể hiện chính xác.
- Retry không tạo duplicate resource.
- Provider request ID và resource reference có thể truy xuất.
- Error message có owner và next action.
- Advanced option vẫn tuân thủ policy.

## 15. Kiểm thử abstraction và khả năng chẩn đoán

Test không chỉ kiểm tra API trả 200 hoặc portal render đúng. Cần kiểm tra developer có hiểu hành vi và xử lý lỗi được không.

### 15.1. Contract tests

- Required field và default đúng.
- Capability limits được validate.
- Provider-specific constraints được expose.
- Error mapping giữ native request ID.
- API version và schema tương thích.
- Unsupported combination bị từ chối rõ ràng.

### 15.2. Failure tests

- Provider quota exceeded.
- Provider timeout sau commit.
- Permission revoked giữa workflow.
- Cluster capacity không đủ.
- Secret binding thất bại.
- Webhook đến trễ hoặc duplicate.
- Policy reject sau khi resource đã được tạo.
- Workflow engine restart giữa các step.

### 15.3. Debuggability tests

- Developer tìm được operation ID.
- Operator truy được provider request ID.
- Resource reference được hiển thị.
- Step failure có timestamp và error code.
- Retryability được phân biệt.
- Partial success và unknown outcome không bị gộp thành failed chung.
- Support có đủ evidence mà không cần yêu cầu developer gửi secret hoặc raw payload.

### 15.4. Usability tests

Cho developer thực hiện task mà không được hướng dẫn trực tiếp. Quan sát:

- Họ hiểu profile và default không?
- Họ biết giới hạn và prerequisite không?
- Họ có dự đoán được side effect không?
- Khi lỗi, họ biết bước tiếp theo không?
- Họ có thể tìm tài liệu và operation history không?

## 16. Governance và versioning cho abstraction

Abstraction là API sản phẩm nên cần governance:

- Contract owner và consumer list.
- Versioning và deprecation.
- Compatibility matrix.
- Change impact assessment.
- Conformance test.
- Error code registry.
- Capability limits registry.
- Documentation owner.
- Release notes và migration path.

### 16.1. Không thay đổi semantics âm thầm

Nếu profile standard thay đổi từ single-zone sang multi-zone, đó có thể là thay đổi chi phí và availability. Cần version hoặc thông báo rõ, đồng thời xác định resource hiện hữu có bị thay đổi hay không.

### 16.2. Deprecation

Khi bỏ option:

1. Xác định consumer đang dùng.
2. Công bố lý do và timeline.
3. Đề xuất replacement.
4. Có migration guide.
5. Theo dõi adoption.
6. Chỉ remove khi đã qua thời hạn và xử lý exception.

### 16.3. Provider capability drift

Provider có thể thêm region, version hoặc feature. Adapter cần cập nhật capability registry và test, nhưng không tự động bật feature mới cho mọi tenant nếu policy chưa cho phép.

## 17. Metrics đánh giá abstraction quality

Đo kết quả của abstraction bằng cả hiệu quả và khả năng chẩn đoán:

| Metric | Ý nghĩa |
|---|---|
| task_completion_rate | Tỷ lệ task hoàn tất không cần hỗ trợ |
| time_to_complete | Thời gian hoàn tất workflow |
| self_service_success_rate | Tỷ lệ request thành công |
| diagnostic_time | Thời gian từ lỗi tới xác định nguyên nhân |
| first_contact_resolution | Tỷ lệ support xử lý được ở lần đầu |
| escalation_rate | Tỷ lệ lỗi phải chuyển team |
| generic_error_rate | Tỷ lệ lỗi chỉ có thông báo chung |
| retry_duplicate_rate | Tỷ lệ retry tạo resource trùng |
| escape_hatch_usage | Tần suất và lý do dùng advanced path |
| undocumented_workaround_count | Số workaround ngoài platform |
| capability_mismatch_rate | Request bị từ chối muộn do giới hạn không được công bố |
| support_ticket_reopen_rate | Ticket bị mở lại do thiếu thông tin hoặc chẩn đoán sai |

Không tối ưu một metric đơn lẻ. Ví dụ, giảm số field có thể giảm thời gian điền form nhưng tăng capability mismatch và support tickets.

### 17.1. Phân tích theo capability

Tách metric theo database, deployment, secrets, networking hoặc environment provisioning để biết abstraction nào đang gây khó. Dùng cohort đủ lớn và tuân thủ privacy policy khi phân tích developer experience.

## 18. Anti-patterns

- **One API for everything:** gộp các capability có lifecycle và failure semantics khác nhau.
- **Lowest common denominator:** loại bỏ tính năng quan trọng của provider mà không có extension path.
- **Magic defaults:** áp cấu hình ẩn và không giải thích.
- **Generic error:** chỉ trả failed mà không có reason, operation ID hoặc next action.
- **Opaque workflow:** không hiển thị step state và partial success.
- **Hidden quota:** chỉ báo lỗi sau khi provider đã xử lý request.
- **No escape hatch:** buộc mọi workload dùng một profile không phù hợp.
- **Raw provider passthrough:** expose toàn bộ native API mà không có guardrail hoặc contract.
- **Shared admin adapter:** che provider complexity bằng credential có quyền quá rộng.
- **Abstraction without owner:** không ai chịu trách nhiệm về contract và compatibility.
- **Silent semantic change:** thay đổi profile hoặc default mà không có versioning.
- **Docs only happy path:** không mô tả giới hạn, lỗi và cách phục hồi.
- **Dashboard without correlation:** có metrics nhưng không nối được request với resource.
- **Retry on every failure:** có thể tạo duplicate resource sau unknown outcome.
- **Support as the only debug path:** developer phải mở ticket cho mọi lỗi có thể tự xử lý.

## 19. Checklist thiết kế abstraction có thể hiểu và chẩn đoán

Trước khi đưa capability vào IDP, hãy xác nhận:

- [ ] Problem và user task được xác định rõ.
- [ ] Abstraction boundary và owner được ghi nhận.
- [ ] Contract mô tả purpose, inputs, outputs và side effects.
- [ ] Limits, quota, region và compatibility được công bố.
- [ ] Provider-specific differences quan trọng không bị che.
- [ ] Default có giải thích và có thể kiểm tra.
- [ ] Validation diễn ra trước side effect khi có thể.
- [ ] Error code có reason, owner và next action.
- [ ] Retryability và unknown outcome được phân biệt.
- [ ] Operation ID và provider request ID được liên kết.
- [ ] Step history và partial success được hiển thị.
- [ ] Resource reference và explain plan có sẵn.
- [ ] Advanced path/escape hatch được kiểm soát.
- [ ] Documentation có happy path và failure path.
- [ ] Contract, schema và docs có version.
- [ ] Có contract, failure và debuggability tests.
- [ ] Có usability test với developer thực tế.
- [ ] Metrics đo diagnostic time và escalation.
- [ ] Support boundary và escalation path rõ.
- [ ] Policy, privacy và least privilege vẫn được enforce.

## 20. Lộ trình khắc phục abstraction quá mức

1. **Thu thập triệu chứng:** phân tích ticket, incident, workaround và lỗi generic.
2. **Map user journey:** xác định nơi developer mất thông tin hoặc không hiểu giới hạn.
3. **Trace capability contract:** nối portal field với API, workflow step, adapter và provider resource.
4. **Phân loại thông tin bị ẩn:** limit, side effect, provider difference, state, error hoặc ownership.
5. **Thiết kế lại contract:** thêm validation, capability metadata, error taxonomy và operation evidence.
6. **Tạo debug surface:** operation history, correlation IDs, resource links và explain plan.
7. **Bổ sung progressive disclosure:** quick path, details, advanced option và troubleshooting.
8. **Kiểm thử failure:** timeout, quota, permission, partial success, provider outage và retry.
9. **Thử với developer:** đo task completion và diagnostic time.
10. **Rollout theo capability:** bắt đầu với một workflow có ticket rate cao.
11. **Theo dõi kết quả:** generic error, escalation, workaround và user feedback.
12. **Governance lâu dài:** version contract, review capability drift và deprecate abstraction không còn phù hợp.

### 20.1. Ví dụ kế hoạch cải tiến

Một workflow provisioning database có tỷ lệ ticket cao vì thông báo lỗi chỉ ghi “failed”. Có thể triển khai theo wave:

- Wave 1: thêm operation ID, step history và provider request ID.
- Wave 2: thêm quota/region validation trước provisioning.
- Wave 3: phân loại partial success và unknown outcome.
- Wave 4: hiển thị capability matrix và advanced profile.
- Wave 5: thêm troubleshooting theo error code và contract tests.

Đo diagnostic time, duplicate retry rate và support escalation trước/sau mỗi wave.

## 21. Kết luận

Trừu tượng hóa là một phần cốt lõi của IDP, nhưng giá trị của nó nằm ở việc giúp developer hoàn thành công việc với ít gánh nặng hơn mà vẫn hiểu được giới hạn và kết quả. Khi abstraction che mất provider behavior, quota, side effect, error semantics và resource state, nó tạo ra trải nghiệm dễ dùng lúc bình thường nhưng khó vận hành khi có sự cố.

Một capability tốt cần contract rõ, giới hạn được công bố, error có thể hành động, operation history có thể truy vết, advanced path được kiểm soát và tài liệu bao gồm cả failure path. Hãy đo cả thời gian hoàn thành lẫn thời gian chẩn đoán. Khi người dùng biết hệ thống đang làm gì, đã thay đổi resource nào và cần làm gì tiếp theo, IDP vừa giữ được sự đơn giản vừa duy trì khả năng tự phục vụ và vận hành đáng tin cậy.
