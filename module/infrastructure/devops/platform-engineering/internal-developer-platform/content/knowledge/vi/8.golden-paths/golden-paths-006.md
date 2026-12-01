# Thiết kế cách rời lộ trình chuẩn khi nhu cầu ứng dụng vượt phạm vi

## Mục tiêu bài học

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta xây dựng **Internal Developer Platform (IDP)** như một sản phẩm nội bộ. Nền tảng cung cấp **service catalog**, template, self-service API, cơ chế cấp tài nguyên, triển khai, chính sách bảo vệ và công cụ vận hành để lập trình viên đi theo các **lộ trình chuẩn (golden paths)**.

Golden path phù hợp cho nhu cầu lặp lại và đã được tổ chức kiểm chứng. Nhưng sẽ có ứng dụng không phù hợp hoàn toàn: workload cần GPU, dữ liệu buộc nằm trong một vùng riêng, hệ thống cũ phải dùng middleware đặc biệt, batch cần lịch chạy khác, hoặc dịch vụ có yêu cầu độ trễ vượt cấu hình runtime hiện có. Nếu IDP không có **đường rời lộ trình chuẩn (off-ramp/escape hatch)**, đội phát triển có thể trì hoãn công việc, tự dựng hạ tầng không được quản lý hoặc cố sửa các thành phần của platform ngoài hợp đồng.

Bài học này giải thích **cách thiết kế một con đường ra khỏi golden path có chủ đích, an toàn, được ghi nhận và vẫn có đường quay lại**.

Sau bài học, bạn có thể:

1. Xác định khi nào nhu cầu ứng dụng thật sự vượt phạm vi golden path, thay vì chỉ là thiếu tài liệu hoặc chưa biết dùng một tính năng sẵn có.
2. Phân biệt tùy chọn được hỗ trợ, điểm mở rộng, off-ramp có kiểm soát, ngoại lệ chính sách và cấu hình bị cấm.
3. Thiết kế quy trình off-ramp với điểm vào, xét duyệt, trạng thái, đầu ra, trách nhiệm và bằng chứng rõ ràng.
4. Duy trì các **invariant** về bảo mật, sở hữu, truy vết, triển khai và quan sát ngay cả khi đội sản phẩm vận hành công nghệ riêng.
5. Công bố **support boundary** để đội nền tảng và đội ứng dụng biết ai hỗ trợ phần nào.
6. Lập phương án đánh giá rủi ro, kiểm thử, kiểm toán, ngừng hoạt động và quay về golden path khi điều kiện thay đổi.
7. Dùng dữ liệu từ các yêu cầu off-ramp để cải tiến sản phẩm nền tảng.

**Tình huống xuyên suốt:** Đội **team-analytics** phát triển **event-enrichment-worker**, một dịch vụ làm giàu sự kiện tốc độ cao. Golden path phổ biến của công ty hỗ trợ HTTP API và worker thông thường, nhưng workload này cần thư viện xử lý chuyên dụng, runtime đặc thù, khả năng giữ trạng thái cục bộ và cách triển khai không có sẵn. Đội muốn đi ngoài đường chuẩn mà vẫn giữ identity, quản lý bí mật, audit và giám sát.

## 1. Golden path có phạm vi, không phải lời hứa đáp ứng mọi workload

Một golden path tốt là **con đường được khuyến nghị và được hỗ trợ đầy đủ cho một nhóm use case đã xác định**. Nó gom những quyết định lặp lại thành mặc định an toàn: tạo repository, cấp namespace/quota, CI/CD, service catalog, logs, metrics, trace, health check và runbook.

Ví dụ golden path **Managed HTTP API** có thể tuyên bố hỗ trợ:

- HTTP API stateless.
- Một danh sách runtime/language version đã thử nghiệm.
- Profile CPU và bộ nhớ nhất định.
- Môi trường dev, staging, production trong các cụm được quản lý.
- Rolling deployment và một số strategy khác nếu được hỗ trợ.
- Database/queue thông qua capability của nền tảng.
- Observability, quyền, policy và support theo hợp đồng đã công bố.

Một ứng dụng cần GPU scheduling, stateful runtime đặc thù hoặc xử lý realtime trên hệ thống khác có thể **không phù hợp**. Đây là giới hạn sản phẩm, không mặc nhiên là lỗi của đội ứng dụng.

### 1.1. Dấu hiệu một nhu cầu vượt phạm vi

| Tín hiệu | Ví dụ | Cần xác minh trước khi quyết định |
|---|---|---|
| **Năng lực runtime thiếu** | Batch đòi GPU hoặc kernel module đặc biệt | Nền tảng có capability được hỗ trợ khác không? |
| **Yêu cầu hiệu năng đặc thù** | Latency, throughput hay locality vượt profile | Đã đo tải thực và thử điều chỉnh profile chưa? |
| **Ràng buộc dữ liệu** | Dữ liệu không được ra khỏi vùng/tenancy cụ thể | Policy yêu cầu gì, nền tảng có môi trường tuân thủ không? |
| **Phụ thuộc hệ thống cũ** | Giao thức/driver không hỗ trợ trong template | Có adapter/gateway hoặc dịch vụ quản lý hiện có không? |
| **Đặc điểm vận hành khác** | Stateful workload cần backup/failover riêng | Có golden path stateful/managed capability chưa? |
| **Yêu cầu công cụ triển khai** | Controller chuyên biệt không dùng CD mặc định | Có thể giữ CD contract qua extension/plugin không? |
| **Nhu cầu nghiên cứu** | Thử engine xử lý dữ liệu mới có thời hạn | Có sandbox cô lập, quota và kết quả đánh giá rõ không? |

Một tuyên bố như “chúng tôi muốn dùng công cụ quen thuộc” chưa đủ để rời chuẩn. Cần phân tích tác động thực tế: công cụ mới giải quyết điểm nào không thể đáp ứng bằng API, profile hoặc extension hiện có?

### 1.2. Nguyên tắc sản phẩm: không ép, không bỏ rơi

Đội nền tảng nên tạo **paved road** cho phần lớn nhu cầu và một **off-ramp có biển chỉ dẫn** cho nhu cầu khác biệt. Người dùng cần biết:

- Golden path hỗ trợ tới đâu.
- Có lựa chọn cùng hệ sinh thái được hỗ trợ hay không.
- Nếu cần rời path, những chính sách nào vẫn bắt buộc.
- Những trách nhiệm nào chuyển sang đội ứng dụng.
- Làm sao đăng ký, xin quyền, theo dõi và hỗ trợ.
- Lúc nào có thể trở lại đường chuẩn.

Off-ramp là **một trải nghiệm được thiết kế trong IDP**, không phải nút “bỏ qua mọi kiểm tra”. Càng rời xa các năng lực được quản lý, đội ứng dụng càng phải nhận rõ trách nhiệm kỹ thuật và vận hành.

## 2. Phân biệt các loại đường ra ngoài chuẩn

**Không phải mọi thay đổi đều là off-ramp.** Nên ưu tiên dùng các mức thay đổi ít phá vỡ hợp đồng nhất.

| Cách xử lý | Khi nào chọn | Ví dụ | Cam kết hỗ trợ |
|---|---|---|---|
| **Giữ nguyên golden path** | Nhu cầu đã nằm trong phạm vi | HTTP API với resource profile mặc định | Hỗ trợ đầy đủ theo công bố |
| **Tham số được hỗ trợ** | Chỉ khác giá trị có schema/policy | Tăng replica, đổi resource profile | Hỗ trợ đầy đủ trong giới hạn |
| **Extension point** | Cần thêm hành vi nhưng giữ lõi | Custom integration test, custom metric | Platform hỗ trợ interface; team sở hữu logic |
| **Alternative supported path** | Use case thuộc một đường chuẩn khác | Chuyển từ HTTP API sang worker path | Hỗ trợ theo hợp đồng của path được chọn |
| **Managed off-ramp** | Công nghệ khác nhưng vẫn tích hợp các capability nền tảng | Tự quản lý workload runtime đặc thù, dùng IAM và telemetry chung | Hỗ trợ có điều kiện, phân định từng lớp |
| **Exception/timebox** | Cần thay đổi tạm thời ngoài hợp đồng | Mở một quyền bổ sung có hạn theo đánh giá | Theo phạm vi và điều kiện ngoại lệ |
| **Self-managed outside path** | Nhóm tự vận hành stack khác được cho phép | Controller riêng, cluster riêng, vẫn đăng ký dịch vụ | Platform chỉ hỗ trợ các giao diện tích hợp đã nhận |
| **Bị cấm bởi policy** | Vi phạm quy tắc bắt buộc | Commit secret, sử dụng quyền bị cấm | Không được cấp ngoại lệ tùy tiện |

**Unsupported khác prohibited:** một runtime có thể *chưa được nền tảng hỗ trợ* nhưng vẫn hợp lệ nếu đội sản phẩm tự vận hành trong ranh giới cho phép; còn hành vi bị quy tắc bảo mật hoặc pháp lý bắt buộc cấm thì không thể hợp thức hóa bằng cách đổi nhãn.

**Off-ramp khác policy exception:** off-ramp là **một hành trình để dùng cách triển khai khác**; exception là **quyết định cho một khác biệt cụ thể khỏi quy tắc hoặc chuẩn**. Off-ramp đôi khi cần exception, nhưng nhiều off-ramp vẫn tuân thủ toàn bộ policy bắt buộc.

### 2.1. Ví dụ phân loại đúng

Nhóm cần tăng CPU từ small lên medium: đây là **supported option**, không cần off-ramp. Nhóm muốn thêm custom metric: thường là **extension** nếu theo telemetry contract. Nhóm cần sử dụng engine xử lý stateful không có trong runtime: có thể cần **managed off-ramp**. Nhóm muốn bỏ quét secret vì CI chậm: không phải lý do hợp lệ để đi ngoài chính sách bắt buộc; cần tối ưu quét hoặc xử lý ngoại lệ theo đúng quy định khi được phép.

### 2.2. Vì sao chỉ có nút “custom” là chưa đủ?

Một form cho phép chọn “custom” rồi trả quyền quản trị hạ tầng sẽ khiến người dùng phải tự quyết định topology, bảo mật, quotas, rollback, audit và on-call. Dịch vụ vẫn có thể xuất hiện trong portal nhưng nền tảng không biết nó được tạo hay vận hành thế nào.

Do đó, mỗi off-ramp nên **xác định đích đến**: phần nào được giữ lại từ IDP, phần nào chuyển cho team và bằng chứng nào phải cung cấp. Không nên công bố “custom deployment được hỗ trợ” khi chỉ có một ô nhập YAML tùy ý.

## 3. Thiết kế kiến trúc off-ramp theo lớp

Một off-ramp đáng tin không nhất thiết phải bỏ toàn bộ nền tảng. Ta có thể giữ các **shared capabilities** và thay thế một lớp cụ thể.

~~~mermaid
flowchart TD
    User["Developer: nhu cầu đặc thù"] --> Discover["Service catalog / Portal: khám phá các path"]
    Discover --> Decide{"Golden path hiện tại đáp ứng?"}
    Decide -- "Có" --> Standard["Dùng path và tham số được hỗ trợ"]
    Decide -- "Không" --> Alternatives{"Có alternative path / extension?"}
    Alternatives -- "Có" --> Supported["Dùng capability được hỗ trợ"]
    Alternatives -- "Không" --> Review["Off-ramp request + đánh giá"]
    Review --> Gate{"Đáp ứng policy, owner, ranh giới rủi ro?"}
    Gate -- "Không" --> Reject["Từ chối / đề xuất phương án khác"]
    Gate -- "Có" --> Contract["Off-ramp contract + trách nhiệm"]
    Contract --> Integrate["Giữ shared capabilities của IDP"]
    Integrate --> Custom["Runtime / delivery riêng do team quản lý"]
    Custom --> Register["Catalog + audit + telemetry + runbook"]
    Register --> Reassess["Review định kỳ; migration hoặc chuẩn hóa capability"]
    Reassess --> Discover
~~~

Một yêu cầu được chấp thuận vẫn cần **implementation plan**, không chỉ tạo ticket. Cần ghi rõ môi trường, cấp tài nguyên, danh tính, phương thức deploy, quan sát, dữ liệu, hỗ trợ và vòng đời.

### 3.1. Bản đồ các lớp có thể giữ lại

| Lớp | Giữ qua IDP nếu khả thi | Có thể thay ở off-ramp |
|---|---|---|
| **Identity và access** | SSO, team ownership, workload identity, audit | Adapter truy cập runtime riêng, theo policy |
| **Catalog** | Service ID, owner, repository, dependencies, contacts | Trường mở rộng mô tả engine/runtime đặc biệt |
| **Source & artifact** | Repository, commit, registry được tin cậy, provenance | Toolchain build đặc thù theo kiểm tra được chấp thuận |
| **Provisioning** | Quota, cost attribution, policy, resource request record | IaC/provider riêng, nếu interface và owner rõ |
| **Deployment** | Release metadata, environment, artifact link, gate | Controller/rollout engine riêng có hợp đồng |
| **Security** | Phân loại dữ liệu, secret store, kiểm soát quyền, policy | Cách thực thi khác nhưng phải đạt yêu cầu bắt buộc |
| **Observability** | Log/metric/trace contract, service metadata, alert routing | Collector/agent hoặc custom instrumentation |
| **Operations** | Runbook link, incident/escalation integration | Backup, scaling, recovery theo tính chất workload |

Có thể chọn mô hình **bring your own runtime** nhưng vẫn sử dụng identity, registry, policy và observability của platform. Đây thường là bước hợp lý hơn việc cho toàn bộ team tự làm mọi thứ từ đầu.

### 3.2. Quyền tự chủ đi kèm nghĩa vụ hỗ trợ

Khi team được phép dùng controller riêng, nền tảng có thể vẫn cam kết identity/API/telemetry adapter hoạt động đúng. Nhưng **team tự chịu trách nhiệm** sửa logic của controller, cấu hình rollout đặc thù, giữ toolchain cập nhật và thực hiện recovery cho thành phần họ sở hữu.

Ranh giới này cần hiện trong portal, catalog và runbook để khi sự cố phát sinh, mọi người biết cần bắt đầu điều tra ở đâu.

## 4. Những invariant không được đánh mất

Một off-ramp được phép khác runtime hoặc cách deploy nhưng vẫn nên duy trì **điều kiện tối thiểu để dịch vụ có thể quản trị và truy vết**. Các invariant cụ thể do chính sách tổ chức quyết định; bảng sau là baseline gợi ý.

| Nhóm invariant | Yêu cầu tối thiểu | Bằng chứng |
|---|---|---|
| **Ownership** | Service có owner, môi trường, mô tả và kênh hỗ trợ | Catalog entry, team registry |
| **Định danh và quyền** | Người và workload được xác thực; quyền tối thiểu trong phạm vi | IAM/RBAC policy, audit log |
| **Secrets** | Không lưu plaintext trong Git, pipeline log, catalog | Secret reference, scan và kiểm soát truy cập |
| **Network & data** | Phân loại dữ liệu, network exposure và residency tuân thủ policy | Architecture review, network test, access policy |
| **Artifact provenance** | Biết bản chạy được tạo từ đâu, bằng quy trình nào | Build metadata, artifact digest, repository/commit |
| **Change tracking** | Triển khai và thay đổi quan trọng có log, người chịu trách nhiệm | Release/deployment record, audit |
| **Operations** | Có health/telemetry phù hợp, alert owner và runbook | Dashboard, smoke test, alert routing |
| **Resilience** | Có cách rollback hoặc recovery hợp lý với dữ liệu và workload | Recovery plan, kết quả diễn tập |
| **Cost & lifecycle** | Tài nguyên gắn owner, quota hoặc cơ chế theo dõi chi phí, đường hủy | Resource labels, cost allocation, lifecycle record |
| **Support boundary** | Công bố ai xử lý lỗi từng lớp | Off-ramp agreement, RACI, contacts |

Mức tối thiểu có thể nghiêm ngặt hơn với production hoặc dữ liệu nhạy cảm. Một số ứng dụng thử nghiệm được cho phép phạm vi nhỏ hơn, nhưng vẫn không được vượt policy bắt buộc.

### 4.1. Không được vượt policy bằng cách rời platform

Nếu production cấm workload privileged hoặc bắt buộc dùng identity được quản lý, việc chuyển sang cluster riêng **không tự biến yêu cầu đó thành hợp lệ**. Chính sách cần được thực thi bởi các quyền kiểm soát thích hợp: quyền cloud/account, policy-as-code, admission, pipeline gate và audit.

Portal có thể cảnh báo sớm nhưng không phải biên giới bảo mật cuối cùng. Nếu nhóm dùng công cụ riêng, cần nêu **điểm enforcement thay thế** hoặc yêu cầu bằng chứng tương đương. Không nên chấp thuận một hệ thống mà không ai có thể xác minh chính sách.

### 4.2. Tránh giả định một công nghệ quan sát cho mọi ứng dụng

Một worker xử lý message không nhất thiết có readiness endpoint HTTP. Tuy nhiên vẫn phải xác minh khả năng xử lý một message, độ trễ hàng đợi, retries/dead-letter và lỗi dependency. Một batch job cần tín hiệu hoàn tất job; một stream processor cần watermark/lag và khả năng khôi phục state.

Invariant nên mô tả **mục tiêu vận hành** hơn là bắt mọi workload dùng cùng một lệnh hoặc một endpoint.

## 5. Quy trình quyết định trước khi đi off-ramp

Một quy trình tốt phải đủ nhanh để không biến off-ramp thành hàng tuần xin phép vô nghĩa, nhưng đủ bằng chứng để kiểm soát rủi ro thực sự.

### 5.1. Sáu câu hỏi triage

1. **Vấn đề thực:** workload không đạt điều kiện nào của golden path? Có metric, trace, benchmark hoặc yêu cầu nghiệp vụ làm bằng chứng không?
2. **Phương án trong chuẩn:** có profile khác, capability mới, extension point hoặc golden path khác giải quyết được không?
3. **Khác biệt cụ thể:** cần thay runtime, provider, delivery, network, storage, telemetry hay support process?
4. **Rủi ro:** dữ liệu, quyền, chi phí, availability, compliance và khả năng vận hành bị ảnh hưởng thế nào?
5. **Trách nhiệm:** team có người duy trì hệ riêng, trực sự cố, backup/recovery và ngân sách nâng cấp không?
6. **Đường quay lại:** có sự kiện hoặc thời hạn xem lại, và cách di chuyển sang đường chuẩn/capability mới không?

Không cần một hội đồng lớn cho mọi yêu cầu. Ví dụ, dùng runtime thử nghiệm trong sandbox có thể qua approval đơn giản; triển khai production chứa dữ liệu nhạy cảm trên hệ thống không được hỗ trợ có thể cần đánh giá sâu hơn.

### 5.2. Quy tắc chọn nhánh

~~~mermaid
flowchart TD
    A["Bắt đầu: ứng dụng ngoài phạm vi?"] --> B{"Có bằng chứng nhu cầu đặc thù?"}
    B -- "Chưa" --> C["Đo, thử profile/capability hiện có"]
    B -- "Có" --> D{"Có phương án được hỗ trợ?"}
    D -- "Có" --> E["Hướng tới supported path/extension"]
    D -- "Không" --> F{"Có vi phạm chính sách bắt buộc?"}
    F -- "Có" --> G["Không chấp thuận; đề xuất thiết kế khác"]
    F -- "Không" --> H{"Tác động và phạm vi rủi ro?"}
    H -- "Thấp, thử nghiệm cô lập" --> I["Timeboxed sandbox off-ramp"]
    H -- "Đáng kể hoặc production" --> J["Architecture/security/ops review phù hợp"]
    I --> K["Ký nhận phạm vi hỗ trợ và điều kiện kiểm chứng"]
    J --> K
    K --> L["Triển khai + đăng ký catalog + verify"]
    L --> M["Review định kỳ; migrate / productize / retire"]
~~~

Đường quyết định phải giải thích được **vì sao nhánh được chọn**. Không quyết định dựa trên sở thích công cụ hoặc chức danh nhóm yêu cầu.

### 5.3. Hồ sơ off-ramp nên chứa gì?

Một mẫu yêu cầu có thể có:

~~~yaml
# Ví dụ hồ sơ ý định do IDP định nghĩa, không phải schema vendor.
apiVersion: platform.example/v1
kind: OffRampRequest
metadata:
  id: off-ramp-2026-021
  service: event-enrichment-worker
spec:
  owner: team-analytics
  currentPath: managed-worker
  targetEnvironment: staging
  reason:
    category: unsupported-runtime
    description: "Needs a specialized stateful stream processing engine"
    evidence:
      - "Load-test report in internal artifact repository"
      - "Compatibility analysis of managed-worker runtime"
  proposedArchitecture:
    runtime: team-managed-stream-processor
    deployment: custom-controller
    artifactSource: approved-registry
    identity: managed-workload-identity
    observability: platform-telemetry-contract
  sharedCapabilities:
    - service-catalog
    - identity
    - secret-management
    - artifact-registry
    - centralized-telemetry
  risk:
    dataClassification: internal
    networkExposure: internal
    recoveryOwner: team-analytics
  lifecycle:
    reviewAfterDays: 90
    returnToPathWhen: "Supported streaming capability meets requirements"
  evidencePlan:
    - policy-checks
    - deployment-audit
    - health-and-recovery-test
    - runbook-review
~~~

Các mục có dạng tài liệu minh họa, không phải lời khuyên tự động chấp thuận. Hồ sơ thực tế còn cần dữ liệu chi tiết phù hợp chính sách, reviewer, version và record phê duyệt. Không đưa credentials hoặc dữ liệu nhạy cảm vào biểu mẫu.

### 5.4. Tránh phê duyệt trừu tượng

Kết quả review phải nêu rõ: **được làm gì**, **ở môi trường nào**, **cho tới khi nào**, **cần cung cấp bằng chứng gì**, **ai chịu trách nhiệm**, và **khi nào phải dừng/review**. Một phiếu chỉ ghi “OK to use custom tech” không đủ để thực thi và hỗ trợ.

Một quyết định có thể là:

- **Approved with conditions:** cho phép engine riêng ở staging, phải dùng registry/identity/telemetry chung và có kiểm tra recovery.
- **Pilot only:** cho thử trên sandbox với dữ liệu giả, chưa cho production.
- **More evidence required:** yêu cầu benchmark hoặc đánh giá bảo mật bổ sung trước khi triển khai.
- **Redirected:** chuyển sang một capability/extension đã hỗ trợ.
- **Rejected:** không thể đáp ứng policy bắt buộc hoặc rủi ro chưa được giảm thiểu.

Quyết định nên truy xuất được trong portal và liên kết với service catalog để người vận hành biết dịch vụ đang đi qua cơ chế nào.

## 6. Thiết kế self-service API và trạng thái off-ramp

Quy trình ngoài chuẩn có thể bao gồm đánh giá con người và công việc cấp phát dài. Platform API nên trả **operation ID**, trạng thái và liên kết, thay vì đưa người dùng vào một luồng email không thể theo dõi.

### 6.1. Các trạng thái minh họa

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> TRIAGING
    TRIAGING --> REDIRECTED: Có supported alternative
    TRIAGING --> REJECTED: Vi phạm policy hoặc thiếu căn cứ
    TRIAGING --> REVIEWING: Cần đánh giá thêm
    REVIEWING --> CHANGES_REQUESTED: Cần sửa đề xuất
    CHANGES_REQUESTED --> REVIEWING
    REVIEWING --> APPROVED_CONDITIONALLY: Đủ điều kiện
    REVIEWING --> REJECTED
    APPROVED_CONDITIONALLY --> IMPLEMENTING: Bắt đầu thực hiện
    IMPLEMENTING --> VALIDATING: Hoàn tất tích hợp sơ bộ
    VALIDATING --> ACTIVE: Các bằng chứng đạt yêu cầu
    VALIDATING --> REMEDIATION_REQUIRED: Chưa đạt điều kiện
    REMEDIATION_REQUIRED --> VALIDATING
    ACTIVE --> REVIEW_DUE: Đến kỳ xem lại
    REVIEW_DUE --> ACTIVE: Gia hạn có căn cứ
    REVIEW_DUE --> MIGRATING_BACK: Có phương án quay lại
    REVIEW_DUE --> DECOMMISSIONING: Không còn nhu cầu
    MIGRATING_BACK --> CLOSED
    DECOMMISSIONING --> CLOSED
    REDIRECTED --> [*]
    REJECTED --> [*]
    CLOSED --> [*]
~~~

Các trạng thái chỉ là thiết kế gợi ý. Quan trọng hơn tên enum là **mỗi trạng thái có ý nghĩa, người chịu trách nhiệm, điều kiện chuyển và hành động tiếp theo**.

- **APPROVED_CONDITIONALLY** không có nghĩa workload đã sẵn sàng.
- **ACTIVE** chỉ đạt khi điều kiện phê duyệt và kiểm chứng thực tế đã hoàn tất.
- **REVIEW_DUE** không nên tự cho phép vượt policy chỉ vì chưa có người xử lý.
- **CLOSED** phải phản ánh đã migration hoặc decommission đúng cách và lưu bằng chứng.

### 6.2. Hợp đồng API tham khảo

~~~http
POST /platform/v1/off-ramp-requests
Idempotency-Key: team-analytics-event-worker-2026-021
Content-Type: application/json

{
  "service": "event-enrichment-worker",
  "owner": "team-analytics",
  "environment": "staging",
  "reasonCategory": "unsupported-runtime"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/off-ramp-requests/off-021
Content-Type: application/json

{
  "requestId": "off-021",
  "state": "SUBMITTED",
  "nextAction": "Complete architecture and evidence sections"
}
~~~

API có thể còn các endpoint để tải bản phân tích, ghi quyết định, duyệt condition và cập nhật review date. Phải áp **authentication, authorization theo team/role, idempotency và audit**, bao gồm ai có quyền duyệt và người đề xuất không được tự phê duyệt nếu quy định yêu cầu tách vai.

**Không gọi API này là thực thi ngoại lệ bảo mật.** Một quyết định workflow cần được liên kết với cơ chế enforcement tại provisioning, deployment và runtime. Nếu người dùng chưa được phép, hệ thống không tự cấp quyền cao chỉ vì có request.

### 6.3. Dữ liệu hiển thị trong catalog

Một service catalog entry có off-ramp nên biểu thị:

| Trường | Ý nghĩa |
|---|---|
| Service ID, owner, contacts | Ai sở hữu và ai trực |
| Runtime mode | managed path, managed off-ramp hoặc self-managed |
| Off-ramp request/reference | Liên kết tới quyết định và điều kiện |
| Approved scope | Environment/capability/tài nguyên được phép |
| Support boundary | Platform hỗ trợ phần nào; team tự chịu trách nhiệm phần nào |
| Data classification & network | Tác động bảo mật và quyền |
| Deployment/audit links | Phiên bản nào, ai triển khai, thay đổi gần nhất |
| Observability & runbook | Dashboard, logs, alert, cách khôi phục |
| Review date / lifecycle | Khi nào cần xem lại, migration hoặc retire |
| Compliance evidence | Kết quả những kiểm tra bắt buộc; truy cập có phân quyền |

Đội nền tảng không nên để off-ramp đồng nghĩa **dịch vụ vô hình** trong catalog. Nếu một workload đặc thù cần khôi phục khi production gặp sự cố, khả năng tìm owner và runbook còn quan trọng hơn nhiều dịch vụ thông thường.

## 7. Support contract và phân định trách nhiệm khi rời chuẩn

Đội ứng dụng thường nghĩ: “Nếu nền tảng cho phép dùng công nghệ này, đội nền tảng phải hỗ trợ tất cả”. Ngược lại, đội nền tảng có thể nghĩ: “Dùng ngoài chuẩn thì mọi sự cố đều do ứng dụng”. Cả hai kỳ vọng đều gây rủi ro khi không có thỏa thuận.

**Support contract** là tài liệu có phiên bản nêu **năng lực nào được hỗ trợ, phạm vi nào do đội ứng dụng tự quản lý, tiêu chí vận hành, kênh hỗ trợ và điều kiện kết thúc**. Tài liệu cần đủ ngắn để đọc khi tạo off-ramp, nhưng đủ cụ thể để dùng khi có sự cố.

### 7.1. Mẫu ma trận hỗ trợ

Ví dụ cho event-enrichment-worker chạy stream engine riêng nhưng dùng dịch vụ chung của IDP:

| Thành phần | Đội nền tảng cam kết | Team analytics cam kết |
|---|---|---|
| Developer portal và workflow | Yêu cầu, trạng thái, audit và liên kết hoạt động theo API | Cập nhật hồ sơ, theo dõi review date |
| Service catalog | Cung cấp schema và tích hợp, khả năng tra cứu | Cập nhật owner, dependency, runbook và mode |
| IAM/secrets tích hợp | Cung cấp giao diện identity/secret hợp lệ | Dùng đúng quyền, xoay vòng credential bên họ sở hữu |
| Registry/CI gates chung | Registry và policy/provenance interface hoạt động | Toolchain build riêng, kiểm thử nghiệp vụ, bảo vệ artifact |
| Runtime tùy biến | Quota/cấp phát hoặc adapter đã thỏa thuận | Engine, version, scheduler, cấu hình và patch |
| Custom controller | Hỗ trợ contract tích hợp nếu có | Vận hành controller, rollback và sửa lỗi triển khai của nó |
| Telemetry platform | Ingestion, retention và quyền đọc theo hợp đồng | Export signal đúng schema, metric/trace nghiệp vụ |
| Alert và runbook | Alert routing và công cụ ứng cứu | Định nghĩa SLI, nhận cảnh báo, diễn tập recovery |
| Data/backup | Capability quản lý được công bố nếu được sử dụng | Backup/restore phần stateful do team tự quản lý |
| Security policy | Chính sách, enforcement/validation interface | Chứng minh hệ riêng đáp ứng yêu cầu và sửa vi phạm |

Ranh giới thay đổi theo từng yêu cầu. Nếu đội nền tảng cung cấp một adapter runtime được hỗ trợ, họ có thể chịu trách nhiệm adapter; nếu đội ứng dụng tự viết adapter, trách nhiệm thuộc đội đó. Cần ghi rõ ở phiên bản support contract đang có hiệu lực.

### 7.2. Các nội dung phải được công bố

Một thỏa thuận tối thiểu gồm:

- **Mô tả phạm vi:** dịch vụ, environment, runtime, controller, phiên bản/giới hạn.
- **Shared capability:** những API/công cụ platform vẫn cung cấp.
- **Excluded capability:** tính năng golden path không còn được bảo đảm (ví dụ CD rollback tự động).
- **Trách nhiệm sự cố:** kênh nhận sự cố, escalation, quyền truy cập chẩn đoán và cách phối hợp.
- **Cam kết mức phục vụ:** SLO/SLI, thời gian phản hồi hỗ trợ nếu tổ chức có công bố; không tự suy đoán SLA.
- **Cơ chế thay đổi:** review khi đổi engine, môi trường, data classification hoặc network exposure.
- **Vòng đời:** người chấp thuận, ngày xem lại, điều kiện chuyển về chuẩn hoặc giải thể.
- **Bằng chứng:** dashboard, deployment log, audit, recovery drill, policy result.

Điểm then chốt: **nền tảng không thể cam kết SLO nghiệp vụ cho engine mà đội khác tự quản lý**, nhưng vẫn có thể cam kết API identity, registry hoặc telemetry ingestion do mình vận hành theo phạm vi xác định.

### 7.3. Quy tắc nhận và phân loại sự cố

Không được yêu cầu developer tự tìm chính xác lớp lỗi trước khi được hỗ trợ. Hãy có một entry point chung và các dấu hiệu phân loại:

- Không lấy được workload identity hoặc secret reference dù request hợp lệ → kiểm tra adapter/platform identity.
- Controller riêng không tạo workload mặc dù credential còn hiệu lực → team sở hữu controller.
- Collector trung tâm ngừng nhận telemetry của nhiều dịch vụ → team nền tảng quan sát.
- Một dịch vụ riêng không export metric vì SDK/config sai → team ứng dụng.
- Kết nối bị chặn do network policy cần thiết → cùng kiểm tra network contract, policy và request đã phê duyệt.
- Lỗi dữ liệu xảy ra sau migration của stateful engine → team chủ trì migration, đội nền tảng hỗ trợ capability dữ liệu nếu có phạm vi.

Khi có nhiều nguyên nhân, các bên cần chia sẻ **operation ID, deployment ID, service ID, trace/log correlation và mốc thay đổi** để phối hợp. Tránh thông báo lỗi chung chung dẫn tới “đội kia phụ trách”.

## 8. Cách triển khai một off-ramp mà vẫn giữ các điểm nối IDP

Một off-ramp không nhất thiết dùng cùng template hay bộ deployer. Tuy nhiên, nên có **bộ adapter tối thiểu** giúp nền tảng hiểu được dịch vụ.

### 8.1. Điểm nối danh mục dịch vụ

Ngay cả khi đội ứng dụng tự quản lý engine, catalog cần mô tả được dịch vụ, owner và cách vận hành. Có thể sử dụng descriptor mang thông tin chung như sau (cấu trúc **mang tính minh họa**, không phải schema Backstage mặc định):

~~~yaml
service:
  name: event-enrichment-worker
  owner: team-analytics
  lifecycle: production
  operatingMode: managed-off-ramp
  architecture:
    runtime: team-managed-stream-processor
    workloadType: stateful-streaming
  links:
    repository: "https://git.example/platform/event-enrichment-worker"
    builds: "https://ci.example/jobs/event-enrichment-worker"
    deployments: "https://ops.example/deployments/event-enrichment-worker"
    dashboard: "https://observe.example/d/event-enrichment-worker"
    runbook: "https://docs.example/runbooks/event-enrichment-worker"
  support:
    boundaryRef: "off-ramp-contract/off-021"
    platformContact: team-platform
    applicationContact: team-analytics
    nextReview: "2027-03-01"
~~~

Các URL có đuôi **example** chỉ là chỗ giữ chỗ. Catalog thực tế nên dùng metadata và những schema đã được tổ chức phê duyệt; dữ liệu runtime có thể được đồng bộ từ hệ vận hành thay vì để người dùng cập nhật bằng tay.

### 8.2. Contract cho deployment events

Nếu không dùng CD mặc định, controller riêng vẫn có thể phát **deployment events** về một API chung. Mục tiêu là biết phiên bản nào đang chạy, deploy thành công hay lỗi và ai thực hiện.

~~~json
{
  "eventType": "deployment.completed",
  "serviceId": "event-enrichment-worker",
  "environment": "staging",
  "deploymentId": "dep-915",
  "artifactDigest": "sha256:EXAMPLE_REAL_DIGEST_REQUIRED",
  "commitSha": "EXAMPLE_COMMIT_SHA",
  "status": "HEALTHY",
  "runtime": "team-managed-stream-processor",
  "actor": "team-analytics-cd",
  "observedAt": "2026-12-01T10:30:00Z"
}
~~~

Đây là **event schema minh họa**, không phải chuẩn của nhà cung cấp nào. Event phải có xác thực, quyền gửi theo service/môi trường, idempotency hoặc deduplication và kiểm tra dữ liệu. Không được tự báo **HEALTHY** chỉ vì lệnh tạo tài nguyên hoàn tất; cần health criterion phù hợp workload.

### 8.3. Contract về telemetry

Tối thiểu, tín hiệu từ off-ramp cần thống nhất được:

- Service name / service ID.
- Environment và phiên bản artifact/workload.
- Owner hoặc quan hệ tới catalog owner.
- Deployment ID hoặc thời gian release để tương quan sự cố.
- Logs, metrics, traces hoặc các signal thay thế phù hợp.
- Error/latency/lag/saturation và thông tin hữu ích cho recovery.

Ví dụ với stream processor, có thể theo dõi **input event rate, event processing lag, processing duration, failure/retry rate, state recovery duration, checkpoint success và storage saturation**. SLI/SLO nên gắn với trải nghiệm nghiệp vụ, ví dụ thời gian một sự kiện hoàn thành làm giàu, không ép vào HTTP request latency.

### 8.4. Contract IAM, network và secrets

Các adapter phải bảo đảm:

1. Nguồn identity được quản lý; tránh tài khoản chia sẻ tồn tại vô hạn.
2. Quyền ở phạm vi nhỏ nhất cần thiết, có vòng đời và audit.
3. Secret reference và cơ chế truy cập bí mật theo chính sách.
4. Network policy/exposure phù hợp nhu cầu thực đã duyệt.
5. Việc mở rộng quyền hoặc kết nối dữ liệu nhạy cảm phải quay lại workflow review.

**Không biến quyền tạm thời thành quyền thường trực.** Nếu một thử nghiệm cần mở kết nối trong sandbox, môi trường production vẫn phải được kiểm tra và cấp quyền riêng.

### 8.5. Resource và cost tracking

Những tài nguyên do off-ramp tạo ra nên gắn tag/label theo **service ID, owner, environment, cost center hoặc mapping phù hợp**, dù chúng nằm trong cluster khác. Khi tài nguyên không nhận được tag tự động, cần cơ chế kiểm kê thay thế. Nếu nền tảng không có khả năng thu thập chi phí từ provider riêng, contract phải nêu ai báo cáo ngân sách và dự báo tăng trưởng.

Một “đường ra” chỉ có workflow khởi tạo mà không có đường **xem, cập nhật và hủy** tài nguyên sẽ nhanh chóng trở thành nơi tích tụ cấu hình mồ côi.

## 9. Đánh giá rủi ro và bảo đảm chất lượng trước khi kích hoạt

Off-ramp ít được kiểm thử tập trung hơn golden path chính, vì vậy cần kế hoạch kiểm chứng dựa trên **rủi ro thực tế**, không phải dùng checklist cứng cho mọi dự án.

### 9.1. Ma trận rủi ro đơn giản

| Yếu tố | Rủi ro thấp hơn | Rủi ro cao hơn | Hướng kiểm tra |
|---|---|---|---|
| Environment | Sandbox có TTL và dữ liệu giả | Production phục vụ người dùng | Policy, phê duyệt theo môi trường |
| Dữ liệu | Thử nghiệm không chứa thông tin nhạy cảm | Dữ liệu cá nhân, bí mật, regulated | Data classification, residency, encryption |
| Quyền | Chỉ read một namespace | Cross-account, admin, wildcard | Authorization review, least privilege |
| Network | Chỉ nội bộ, kết nối giới hạn | Internet-facing, cross-region | Attack surface và connectivity tests |
| Phạm vi ảnh hưởng | Một job không critical | Nhiều dịch vụ phụ thuộc | Reliability/recovery drill, blast radius |
| Khả năng phục hồi | Stateless, tái tạo dễ | Stateful, yêu cầu RPO/RTO nghiêm | Backup/restore, checkpoint, consistency |
| Công nghệ | Sử dụng công cụ có kinh nghiệm | Engine mới, thiếu owner | Support plan, version lifecycle |

Điểm số rủi ro nếu sử dụng cần giải thích cách tính và người quyết định. Ma trận trên giúp **định hướng review**, không tự thay quy định của tổ chức.

### 9.2. Test dương tính và âm tính

Một plan kiểm thử nên bao gồm ít nhất:

| Tình huống | Bằng chứng đạt |
|---|---|
| Đăng ký dịch vụ hợp lệ | Catalog có owner và mode off-ramp đúng |
| Xin cấp resource đúng quyền | Tài nguyên được tạo đúng phạm vi/quota; audit tồn tại |
| Build/publish artifact | Digest, commit và nguồn build được lưu |
| Triển khai trên runtime riêng | Deployment event phản ánh trạng thái thực |
| Khởi động và xử lý dữ liệu thử | Health, processing result và telemetry đúng |
| Quyền không đủ | Request bị từ chối; không cấp tài nguyên vượt quyền |
| Secret invalid hoặc hết hạn | Workload lỗi an toàn, không lộ secret trong log |
| Artifact không đáng tin | Policy/gate ngăn triển khai nếu bắt buộc |
| Controller lỗi giữa chừng | Có trạng thái từng bước, retry/bù trừ được kiểm soát |
| Collector/telemetry lỗi | Cảnh báo mất khả năng quan sát; không xác nhận release khỏe một cách mù quáng |
| State restore sau lỗi | Dữ liệu/offset/checkpoint phục hồi theo tiêu chí đã công bố |
| Hết hạn ngoại lệ | Có review/escalation; không âm thầm gia hạn quyền |

Đối với production, test hành vi lỗi nên chạy trước trên môi trường thử đại diện. Không cố ý gây lỗi nghiêm trọng trong hệ đang phục vụ chỉ để kiểm tra.

### 9.3. Điều kiện kích hoạt ACTIVE

Một off-ramp không nên chuyển sang **ACTIVE** chỉ vì tài liệu kiến trúc được duyệt. Các điều kiện điển hình:

- Phạm vi và chính sách đã được duyệt, quyền cần thiết được cấp đúng.
- Repository và artifact có bằng chứng nguồn gốc.
- Hệ runtime thực tế hoạt động với dữ liệu thử phù hợp.
- Catalog, dashboard, alert và runbook có owner và liên kết.
- Quy trình deploy, rollback/recovery đã được kiểm tra.
- Support boundary được cả hai nhóm hiểu và chấp nhận.
- Review date, kế hoạch quay về chuẩn hoặc xử lý dài hạn đã ghi nhận.

**Definition of Done cần theo loại workload.** Một worker stream có thể đạt điều kiện khi xử lý và checkpoint một tập sự kiện thử, không cần HTTP health endpoint. Một pipeline dữ liệu batch đạt điều kiện khi chạy xong job thử và xuất kết quả đúng.

## 10. Ví dụ thực hành: event-enrichment-worker rời managed-worker path

### Bối cảnh

Đội team-analytics đang dùng golden path **managed-worker** cho một luồng nhận sự kiện, gọi enrichment service và ghi kết quả. Khi tải tăng, workload cần giữ state nội bộ và xử lý event-time theo cơ chế mà runtime managed-worker hiện tại không hỗ trợ. Benchmark trong staging cho thấy tăng CPU/replica chưa giải quyết đúng yêu cầu stateful processing.

Nhóm đề xuất dùng một **stream processor riêng** nhưng vẫn muốn tận dụng identity, secrets, registry, service catalog và observability của IDP.

### Bước 1 — Chứng minh khoảng trống năng lực

Đội lập một bảng ngắn:

| Nhu cầu | Managed worker hiện tại | Bằng chứng |
|---|---|---|
| Event-time window/stateful joins | Không có abstraction được hỗ trợ | Mô tả nghiệp vụ và compatibility review |
| Checkpoint/recovery có trạng thái | Hạn chế ở runtime hiện tại | Test recovery không đạt điều kiện |
| Throughput mục tiêu | Profile lớn hơn vẫn chưa đủ theo cách xử lý | Benchmark có cấu hình và bộ dữ liệu thử |
| Identity, secrets, catalog | Được hỗ trợ tốt | Không có lý do cần thay |
| Logs, metrics, trace | Đã có interface chung | Có thể tích hợp SDK/exporter thích hợp |

Ở bước này, có thể phát hiện một alternative supported path đáp ứng nhu cầu. Nếu có, đó là lựa chọn ưu tiên và không cần off-ramp.

### Bước 2 — Đề xuất đích kiến trúc

Đội chọn tách rõ phần sẽ đổi và phần giữ lại:

~~~mermaid
flowchart LR
    Source["Event source / message broker"] --> Processor["Custom stream engine<br/>team-analytics sở hữu"]
    Processor --> Sink["Managed datastore / output"]
    Identity["Platform identity + secrets"] --> Processor
    Registry["Approved artifact registry"] --> Controller["Team-managed controller"]
    Controller --> Processor
    Processor --> Signals["Logs / metrics / traces"]
    Signals --> Telemetry["Platform telemetry"]
    Controller --> Events["Deployment events API"]
    Events --> Catalog["Service catalog"]
    Telemetry --> Catalog
~~~

*Trong Mermaid, cụm từ trên node chỉ biểu diễn thành phần; sơ đồ không phải mô hình triển khai chi tiết. Nếu hệ thống hiển thị Mermaid không hỗ trợ xuống dòng trong node, có thể thay bằng nhãn ngắn tương đương.*

**Không cho controller riêng toàn quyền cloud account.** Nó phải dùng identity có phạm vi, cấp phát và deploy vào những tài nguyên được duyệt, đồng thời gửi deployment record về nền tảng.

### Bước 3 — Tạo bản review và cam kết hỗ trợ

- **Phạm vi ban đầu:** staging, dữ liệu thử hoặc dữ liệu đã xử lý phù hợp policy, giới hạn quota.
- **Support:** nền tảng hỗ trợ IAM/registry/telemetry contract; team-analytics hỗ trợ stream engine/controller/backup.
- **Guardrails:** không privileged theo quy định, image từ registry tin cậy, secrets qua reference, network theo allowlist.
- **Bằng chứng:** build provenance, test event processing, checkpoint restore, deployment event, dashboard.
- **Review:** ngày hẹn rà soát sau giai đoạn thử nghiệm; chỉ cân nhắc production nếu đạt tiêu chí.

### Bước 4 — Tự phục vụ các capability còn phù hợp

Đội sử dụng platform API để yêu cầu resource, identity, secret reference và telemetry namespace trong quota cho phép. Đây vẫn là self-service nhưng **API không phải hứa hỗ trợ stream engine** nếu đội tự quản lý engine đó.

API trả các resource reference, trạng thái operation và links; đội ứng dụng kết nối controller với API và chính sách đã thỏa thuận.

### Bước 5 — Kiểm tra hành trình

Đội tạo artifact được định danh, deploy staging, gửi các sự kiện thử và đo:

1. Dịch vụ nhận và xử lý đúng input có kiểm soát.
2. State/checkpoint được lưu và có thể phục hồi sau restart thử.
3. Số event chờ, processing duration, error/retry rate có signal thực tế.
4. Deployment event có artifact digest và service ID.
5. Catalog link tới owner, dashboard, runbook và support boundary.
6. Test từ chối quyền không hợp lệ và network exposure trái policy.
7. Tài nguyên nằm trong quota, có cách scale và dọn an toàn.

Nếu fail, trạng thái off-ramp vẫn là **REMEDIATION_REQUIRED** hoặc tương đương, chưa được báo ACTIVE.

### Bước 6 — Production readiness và vận hành

Khi đã vượt kiểm tra staging, đội đánh giá:

- Khả năng xử lý thay đổi schema sự kiện và backward compatibility.
- Kế hoạch sao lưu/checkpoint, phục hồi state, RPO/RTO nếu có yêu cầu.
- Cách nâng phiên bản stream engine mà không làm mất dữ liệu hoặc xử lý trùng không kiểm soát.
- Alert actionable và runbook cho lag/failed checkpoints/backpressure.
- Chính sách quyền, secret rotation, phụ thuộc broker/datastore và cost.
- Rollback ứng dụng, rollback cấu hình và recovery dữ liệu là các thao tác khác nhau.

Quyền đưa lên production dựa trên **bằng chứng và quyết định phù hợp**; không được tự suy từ việc staging pass.

### Bước 7 — Rà soát lại

Sau một chu kỳ vận hành, đội nền tảng phân tích: có bao nhiêu nhóm cần stream processor, ticket nào lặp lại, phần adapter nào đã ổn định và team nào đủ năng lực vận hành. Có ba kết quả hợp lý:

- Tiếp tục off-ramp với review date mới và lý do cụ thể.
- Chuyển từ giải pháp riêng thành **managed streaming capability** nếu nhiều team dùng và nền tảng hỗ trợ được.
- Quay về path khác hoặc decommission nếu nhu cầu không còn.

Một phương án được chấp thuận không nhất thiết phải trở thành dịch vụ được nền tảng quản lý vĩnh viễn.

## 11. Thiết kế đường quay lại (on-ramp) và kế hoạch thoát

**Exit strategy phải được viết từ đầu**, khi team còn hiểu rõ các quyết định đã chọn. Nếu đợi tới lúc runtime hết hỗ trợ hoặc nhân sự chủ chốt chuyển đội, quá trình migration sẽ khó hơn nhiều.

### 11.1. Các điểm cần giữ để không bị khóa vào giải pháp riêng

- **Service ID và owner** ổn định trong catalog dù thay runtime.
- **Source và artifact metadata** được lưu theo format có thể truy vết.
- **Mô tả dependency và hợp đồng giao tiếp** rõ ràng, test tương thích được.
- **Cấu hình hạ tầng** quản lý có version, có kế hoạch chuyển đổi.
- **Dữ liệu và state** có phương án export/transform/import, kiểm tra tính toàn vẹn.
- **Monitoring** theo mục tiêu nghiệp vụ, hạn chế gắn chặt vào tên metric nội bộ của engine.
- **Runbook** nêu rõ từng giai đoạn migration và phương án rollback.

Không thể giả định quay lại path là thao tác đổi một trường trong manifest, nhất là với **stateful workload**. Cần kiểm tra dữ liệu, message offset, ordering, delivery semantics và khả năng chạy song song.

### 11.2. Kịch bản migration có kiểm soát

Một kế hoạch có thể gồm:

1. **Khảo sát:** path mục tiêu đã hỗ trợ các yêu cầu thực sự chưa?
2. **Thiết kế tương thích:** so sánh behavior, protocol, data schema, SLO và giới hạn.
3. **Tạo môi trường mục tiêu:** provisioning qua path mới trong phạm vi được duyệt.
4. **Đồng bộ dữ liệu/state:** snapshot, backfill, CDC hoặc cơ chế thích hợp; đo tính nhất quán.
5. **Chạy song song hoặc shadow traffic:** nếu phù hợp, đối chiếu output mà không tác động tới người dùng.
6. **Chuyển traffic/consumer:** chia giai đoạn, theo dõi SLI và tính toàn vẹn.
7. **Khôi phục khi lỗi:** có điều kiện dừng và phương án quay về nếu dữ liệu/phiên bản cho phép.
8. **Thu hồi đường cũ:** sau thời gian ổn định, hủy tài nguyên riêng, xóa quyền dư và cập nhật catalog.
9. **Đóng hồ sơ off-ramp:** lưu bằng chứng, lessons learned, review cost.

Với hệ thống stateful, **rollback dữ liệu thường khó hơn rollback binary**. Kế hoạch cần định nghĩa điểm không thể quay lại, sự tương thích giữa writer/reader cũ và mới, và ai quyết định tại checkpoint đó.

### 11.3. Decommission là một kết quả hợp lệ

Khi workload hết nhu cầu hoặc thử nghiệm không đạt mục tiêu, tắt hệ riêng an toàn là một phần hành trình. Phải xem xét retention, backup, khóa/secret, network rules, service catalog, DNS, alert và chi phí. Không tự động xóa dữ liệu production chỉ vì review date hết hạn.

## 12. Đo hiệu quả của off-ramp như một phần sản phẩm IDP

Một sản phẩm nền tảng cần nhận biết khi đường chuẩn **thiếu khả năng** và khi đường ra **tạo chi phí quá lớn**.

| Chỉ số | Ý nghĩa | Điều cần chú ý |
|---|---|---|
| **Off-ramp request rate** | Tỷ lệ nhu cầu mới xin rời golden path | Phân nhóm theo use case, không đếm trùng |
| **Redirect-to-supported rate** | Bao nhiêu yêu cầu giải quyết bằng profile/path đã hỗ trợ | Có thể cho thấy vấn đề khám phá hoặc tài liệu |
| **Time to decision** | Từ yêu cầu hợp lệ đến quyết định rõ ràng | Tách chờ thông tin từ người yêu cầu và chờ reviewer |
| **Time to safe activation** | Từ chấp thuận đến dịch vụ đạt bằng chứng active | Tìm điểm ma sát trong integration/verification |
| **Exception aging** | Thời gian ngoại lệ hoạt động và tỷ lệ quá ngày review | Nhận biết nợ kỹ thuật và rủi ro tồn đọng |
| **Support load** | Ticket/sự cố theo runtime/off-ramp mode | So theo mức sử dụng và độ phức tạp |
| **Policy conformance** | Tỷ lệ off-ramp đạt invariant theo bằng chứng | Đo hiệu quả governance, không chỉ phê duyệt |
| **Recovery readiness** | Tỷ lệ workload có runbook/backup drill phù hợp | Phân biệt có tài liệu và đã kiểm thử |
| **Return/productization rate** | Bao nhiêu trường hợp quay về path hoặc thành capability mới | Đo vòng phản hồi sản phẩm |
| **Developer satisfaction** | Khả năng biết phạm vi, xin hỗ trợ, xử lý lỗi | Khảo sát kết hợp phỏng vấn |

Ví dụ: nhiều request off-ramp xin dùng canary trên runtime vốn đã hỗ trợ có thể là vấn đề **khả năng tìm thấy chức năng**, không cần xây capability mới. Ngược lại, nhiều nhóm cùng dùng engine stream riêng có thể là dấu hiệu đáng đầu tư managed capability.

**Không đặt mục tiêu đơn giản là “giảm mọi off-ramp về 0”.** Nếu có ứng dụng đặc thù hợp lệ, một off-ramp được quản trị tốt là biểu hiện của nền tảng hỗ trợ nhu cầu kinh doanh, không phải thất bại. Chất lượng được đo ở khả năng quyết định, an toàn, tính vận hành và chi phí, cùng trải nghiệm nhà phát triển.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Xem off-ramp như nút bypass policy | Tăng rủi ro bảo mật và mất audit | Giữ invariant và enforcement ở lớp có thẩm quyền |
| Ép mọi nhu cầu đặc thù vào một template | Workaround và cấu hình ngầm phát sinh | Công bố phạm vi path, alternative path và kênh off-ramp |
| Cho quyền admin để tự giải quyết | Khó kiểm soát blast radius, credentials tồn tại lâu | Cấp capability với identity/permission giới hạn |
| Phê duyệt chỉ bằng câu “OK” | Không rõ scope, owner, support, expiry | Hồ sơ quyết định cụ thể và có audit |
| Không đăng ký off-ramp trong catalog | On-call không biết service/owner và nơi xem log | Giữ metadata và links bắt buộc |
| Không có deployment/telemetry contract | Không thể truy vết từ sự cố về release | Adapter phát events và export signal nhất quán |
| Platform hứa hỗ trợ controller riêng | Chuyển trách nhiệm sai và quá tải hỗ trợ | Support contract phân lớp |
| Team nghĩ platform không hỗ trợ bất kỳ phần nào | Lãng phí capability chung và khó phối hợp | Ghi rõ shared services vẫn được cung cấp |
| Không đo trạng thái ACTIVE thật | Workload được báo thành công khi chưa chạy | DoD dựa trên health/processing và evidence |
| Không có review date hoặc return path | Ngoại lệ tồn tại vô hạn, công nghệ lỗi thời | Timebox, re-evaluate, migration/decommission |
| Coi staging pass là đủ cho production | Bỏ qua dữ liệu, blast radius và recovery | Production readiness review theo rủi ro |
| Mọi off-ramp đều thành tính năng platform | API phình to và chi phí hỗ trợ tăng | Ưu tiên theo nhu cầu chung, giá trị và khả năng vận hành |

## 14. Checklist công bố một off-ramp đủ tin cậy

### Trước khi chấp thuận

- [ ] Use case và giới hạn của golden path đã được kiểm tra.
- [ ] Đã đánh giá supported option, extension hoặc alternative path trước khi rời chuẩn.
- [ ] Có bằng chứng nhu cầu, ràng buộc và tác động thực tế.
- [ ] Xác định đầy đủ service ID, owner, environment, data classification và network exposure.
- [ ] Những invariant bảo mật/quản trị bắt buộc đã được nêu.
- [ ] Có đánh giá rủi ro theo phạm vi môi trường và dữ liệu.
- [ ] Rõ cơ chế cấp quyền, IAM, secrets và nguồn artifact.
- [ ] Có support boundary, kênh hỗ trợ và phân công on-call.
- [ ] Quyết định có phạm vi, điều kiện, người chấp thuận và review date.
- [ ] Có kế hoạch triển khai và kiểm tra đường thành công lẫn thất bại.

### Trước khi đánh dấu ACTIVE

- [ ] Service catalog có owner, runtime mode, off-ramp reference, links và contacts.
- [ ] Resource được cấp đúng quyền/quota, có audit và cách thu hồi.
- [ ] Build/release có metadata artifact/commit/deployment.
- [ ] Policy check thực tế đạt, không chỉ nhận lời cam kết.
- [ ] Workload đã xử lý thành công dữ liệu/test traffic theo DoD phù hợp.
- [ ] Logs/metrics/traces hoặc signal tương đương truy vấn được.
- [ ] Alert được định tuyến tới team chủ sở hữu và có runbook.
- [ ] Recovery/rollback/backup được kiểm chứng theo độ quan trọng của workload.
- [ ] Điều kiện kích hoạt production đã được đánh giá riêng nếu áp dụng.
- [ ] Người chịu trách nhiệm và ngày đánh giá lại được ghi nhận.

### Trong vòng đời

- [ ] Thay đổi scope/rủi ro dẫn đến review lại.
- [ ] Có theo dõi policy drift, version, vulnerabilities, chi phí và support load.
- [ ] Ngoại lệ và thời hạn hỗ trợ được rà soát, không tự gia hạn im lặng.
- [ ] Cân nhắc productization khi nhu cầu lặp lại nhiều đội.
- [ ] Có on-ramp/migration hoặc decommission plan với dữ liệu được bảo vệ.

## 15. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Chọn con đường thích hợp

Trong một IDP có golden path cho HTTP API, worker queue và batch job, các nhóm gửi yêu cầu:

1. **Team A:** API nội bộ cần profile medium thay vì small.
2. **Team B:** Worker cần contract test nghiệp vụ không có trong template.
3. **Team C:** Stream job cần stateful engine và checkpoint riêng mà nền tảng chưa hỗ trợ.
4. **Team D:** Dịch vụ muốn bỏ kiểm tra secret để pipeline chạy nhanh hơn.
5. **Team E:** API muốn triển khai canary dù môi trường hiện tại chưa có traffic router phù hợp.

Với từng trường hợp, hãy xác định: giữ path, tham số, extension, alternative path, managed off-ramp, ngoại lệ có điều kiện hay từ chối. Giải thích invariant bị ảnh hưởng, bằng chứng cần bổ sung và ranh giới trách nhiệm. Nêu cách phản hồi để người dùng hiểu quyết định mà không phải tự đoán.

### Bài tập B — Viết hồ sơ off-ramp

Bạn được giao kiến trúc dịch vụ **fraud-scoring-engine** cần accelerator phần cứng và thư viện đặc thù. Hãy lập một hồ sơ có:

- Mục tiêu nghiệp vụ và bằng chứng golden path hiện tại không phù hợp.
- Cấu hình runtime, môi trường và loại dữ liệu dự kiến.
- Shared capabilities còn dùng từ IDP.
- Những quyền/network/secrets phải cấp; nơi policy được thực thi.
- Service catalog metadata và deployment/telemetry contract.
- RACI và cam kết hỗ trợ từng thành phần.
- Positive/negative test, tiêu chí chuyển ACTIVE và yêu cầu production readiness.
- Cơ chế review và exit strategy khi nền tảng có managed GPU capability.

**Tiêu chí đạt:** người duyệt có thể quyết định từ bằng chứng; đội phát triển có thể thực hiện; người trực có thể biết ai chịu trách nhiệm và điều tra thế nào.

### Bài tập C — Thiết kế đường quay lại

Một nhóm đã vận hành Kafka connector riêng hai năm. IDP nay hỗ trợ managed connector và muốn di chuyển theo từng ứng dụng.

Hãy mô tả kế hoạch: so sánh compatibility, giữ source offsets, xác minh semantics xử lý message, chạy song song khi phù hợp, cutover, xử lý dữ liệu bị lặp/mất, rollback, làm sạch credentials và catalog, kết thúc hợp đồng off-ramp. Phải chỉ rõ **điểm không thể rollback đơn giản** và ai có quyền quyết định chuyển qua điểm đó.

### Câu hỏi tự kiểm tra

1. Vì sao off-ramp nên là một hành trình trong developer portal thay vì một quyền admin dùng chung?
2. Điều gì khác giữa một workload **unsupported** và một cấu hình bị **policy cấm**?
3. Làm sao vẫn truy vết artifact và deployment khi đội ứng dụng dùng CD controller riêng?
4. Khi off-ramp được duyệt, điều gì chứng minh nó đã đạt ACTIVE?
5. Ai xử lý khi telemetry ingestion hoạt động nhưng custom exporter của ứng dụng gửi sai schema?
6. Vì sao một ngoại lệ cần phạm vi, owner, review date và phương án thu hồi?
7. Với stateful streaming, rollback ứng dụng và recovery dữ liệu khác nhau thế nào?
8. Khi nào nhiều off-ramp giống nhau nên trở thành một managed capability?
9. Tại sao không nên đặt KPI “số off-ramp bằng 0” cho mọi nền tảng?
10. Những điều kiện nào cần xuất hiện trong support contract để trực sự cố hiệu quả?

## Kết luận

Khi nhu cầu ứng dụng vượt phạm vi golden path, **cách rời lộ trình chuẩn cần được thiết kế như một khả năng chính thức của IDP**. Một off-ramp tốt giúp lập trình viên chọn phương án phù hợp, giải thích rõ nguyên nhân, giữ những chính sách bắt buộc và tận dụng các capability chung như identity, service catalog, artifact, audit và telemetry. Nó có **hồ sơ, trạng thái, điều kiện kích hoạt, bằng chứng kiểm chứng, support boundary, owner và vòng đời**.

Nhờ vậy, đội phát triển có thể đổi công nghệ khi thật sự cần mà vẫn bảo vệ chất lượng vận hành của tổ chức. Đội nền tảng đồng thời nhận được dữ liệu để cải thiện các lộ trình chuẩn, xây capability mới và hỗ trợ quá trình quay lại đường chuẩn khi điều kiện cho phép. Off-ramp không phải kết thúc quan hệ giữa ứng dụng và nền tảng; đó là một **hợp đồng có chủ đích về sự tự chủ, trách nhiệm và khả năng hợp tác lâu dài**.


