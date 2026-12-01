# Vai trò của catalog, danh tính, chính sách và dữ liệu trạng thái

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để các thao tác self-service có thể khám phá, an toàn và đáng tin cậy, nền tảng cần phối hợp bốn năng lực xuyên suốt: **service catalog**, **quản lý danh tính**, **chính sách** và **dữ liệu trạng thái**.

Service catalog trả lời câu hỏi dịch vụ nào tồn tại, ai sở hữu và chúng liên quan với nhau ra sao. Danh tính cho biết ai hoặc thành phần nào đang gửi yêu cầu. Chính sách quyết định hành động đó có được phép thực hiện trong điều kiện hiện tại hay không. Dữ liệu trạng thái cho biết yêu cầu, workflow và tài nguyên đang ở đâu trong vòng đời. Bốn năng lực này kết hợp để biến một nút “Tạo dịch vụ” thành một quy trình có thể kiểm soát và truy vết.

Chúng không nhất thiết là bốn dịch vụ độc lập. Một triển khai có thể dùng chung cơ sở dữ liệu hoặc thư viện, miễn là trách nhiệm, nguồn dữ liệu có thẩm quyền và hợp đồng giữa các thành phần được xác định rõ.

## 1. Bức tranh phối hợp

Khi lập trình viên yêu cầu tạo một dịch vụ mới, IDP cần biết người đó thuộc team nào, team có quyền dùng template nào, tên dịch vụ có hợp lệ không, quota còn đủ không và workflow đã tạo được những tài nguyên nào. Service catalog cung cấp ngữ cảnh về owner, template và phụ thuộc; hệ thống danh tính cung cấp principal và nhóm; policy engine đánh giá điều kiện; kho trạng thái lưu yêu cầu và tiến độ thực thi.

```mermaid
flowchart TB
    DEV["Lập trình viên / hệ thống tự động"] --> API["Self-service API"]
    API --> ID["Danh tính và quyền<br/>User · Group · Workload identity"]
    API --> POL["Policy engine<br/>Quyền · Quota · Guardrail"]
    API --> CAT["Service catalog<br/>Owner · Template · Dependency"]
    API --> REQ["Kho request và job"]
    REQ --> ORCH["Workflow / Controller"]
    ORCH --> RES["Cloud · Cluster · CI/CD · Data services"]
    RES --> ORCH
    ORCH --> STATE["Dữ liệu trạng thái và sự kiện"]
    STATE --> CAT
    STATE --> API
    API --> DEV
    ID --> AUDIT["Audit và telemetry"]
    POL --> AUDIT
    ORCH --> AUDIT
```

Luồng trong sơ đồ là một mô hình logic. Trong triển khai thực tế, policy có thể được đánh giá ở API gateway, service backend, workflow worker hoặc admission controller. Catalog có thể tổng hợp dữ liệu từ nhiều hệ thống. Điều quan trọng là mỗi quyết định có thể truy về danh tính, dữ liệu và phiên bản chính sách đã sử dụng.

## 2. Service catalog: ngữ cảnh và bản đồ dịch vụ

Service catalog là danh mục có cấu trúc về các dịch vụ, thành phần phần mềm, nhóm sở hữu và mối quan hệ trong hệ sinh thái kỹ thuật. Catalog giúp lập trình viên khám phá dịch vụ hiện có, tìm owner, đọc tài liệu, hiểu phụ thuộc và lựa chọn template phù hợp khi tạo dịch vụ mới.

Một catalog hữu ích thường lưu hoặc liên kết các loại thông tin sau:

- **Định danh:** tên, ID ổn định, loại thực thể và mô tả.
- **Ownership:** team hoặc cá nhân chịu trách nhiệm, kênh hỗ trợ và đơn vị liên quan.
- **Vòng đời:** trạng thái thử nghiệm, đang hoạt động, ngừng phát triển hoặc đã ngừng hỗ trợ.
- **Mã nguồn và build:** repository, đường dẫn pipeline, artifact hoặc container image.
- **Môi trường và triển khai:** các môi trường đã đăng ký, workload, cluster hoặc deployment liên quan.
- **Quan hệ:** phụ thuộc giữa service, API, database, queue, thư viện và các thành phần khác.
- **Tài liệu vận hành:** runbook, dashboard, log, metrics, tracing và hướng dẫn xử lý sự cố.
- **Metadata quản trị:** phân loại dữ liệu, criticality, compliance scope hoặc nhãn phục vụ policy.

Catalog không nhất thiết phải sao chép toàn bộ dữ liệu từ source control, cloud hay hệ thống quan sát. Nó có thể lưu định danh và liên kết đến nguồn có thẩm quyền. Ví dụ, repository URL có thể được đồng bộ từ hệ thống quản lý mã nguồn; trạng thái deployment có thể được lấy từ hệ thống triển khai; owner có thể được quản lý qua một nguồn dữ liệu tổ chức đã xác định.

### Catalog entity và ownership

Mỗi entity cần có một định danh ổn định và owner rõ ràng. Tên hiển thị có thể thay đổi, nhưng ID dùng trong quan hệ và audit nên ổn định. Owner có thể là team thay vì một cá nhân để trách nhiệm không biến mất khi nhân sự thay đổi.

Ví dụ metadata rút gọn cho một dịch vụ:

```yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: orders-api
  id: svc-commerce-orders
  description: API xử lý đơn hàng
  owner: team-commerce
  lifecycle: production
spec:
  repository: https://git.example/commerce/orders-api
  tier: critical
  dependsOn:
    - resource: postgres-orders
    - service: customer-profile
  documentation:
    runbook: https://docs.example/runbooks/orders-api
    dashboard: https://observe.example/d/orders-api
```

Đây là ví dụ minh họa một schema nội bộ; tên field và cấu trúc cụ thể phụ thuộc vào nền tảng. Điều quan trọng là metadata phải có quy ước, owner và quy trình cập nhật. Nếu mỗi team tự dùng tên field hoặc giá trị lifecycle khác nhau, catalog sẽ khó tìm kiếm và khó dùng trong policy.

### Catalog cần dữ liệu có chất lượng

Catalog chỉ hữu ích khi thông tin đủ mới và đáng tin cậy. Một service không có owner khiến yêu cầu hỗ trợ bị gửi sai nơi. Quan hệ phụ thuộc lỗi thời làm người vận hành đánh giá sai phạm vi ảnh hưởng khi có sự cố. Một service đã ngừng hoạt động nhưng vẫn hiển thị là production có thể dẫn đến quyết định sai về bảo trì hoặc bảo mật.

Nhóm nền tảng nên định nghĩa:

1. Ai có quyền tạo và sửa từng loại entity.
2. Trường nào bắt buộc, trường nào có thể suy ra từ hệ thống nguồn.
3. Hệ thống nào là nguồn có thẩm quyền cho owner, repository, deployment và lifecycle.
4. Cách đồng bộ, xử lý xung đột và phát hiện metadata lỗi thời.
5. Cách xác nhận entity không còn tồn tại và chuyển trạng thái ngừng hoạt động.

Catalog có thể được cập nhật qua API, event, controller định kỳ hoặc workflow tạo dịch vụ. Khi một workflow tạo service thành công, nó cần đăng ký entity và các liên kết quan trọng. Nếu bước đăng ký thất bại, trạng thái job cần thể hiện rõ để có thể retry hoặc xử lý thủ công.

### Catalog hỗ trợ khám phá và policy

Catalog không chỉ là danh sách để tìm kiếm. Metadata như owner, tier, môi trường, loại dữ liệu và quan hệ phụ thuộc có thể được dùng để đưa ra quyết định. Ví dụ, policy có thể yêu cầu service tier cao phải có runbook và dashboard; dịch vụ xử lý dữ liệu nhạy cảm chỉ được tạo trong một số vùng; hoặc template production phải được owner của team phê duyệt.

Không nên xem metadata do người dùng tự khai báo là bằng chứng duy nhất cho một quyết định bảo mật quan trọng. Với thuộc tính có ảnh hưởng đến quyền hoặc tuân thủ, nền tảng cần xác thực từ nguồn tin cậy, kiểm tra tính nhất quán hoặc yêu cầu phê duyệt phù hợp.

## 3. Danh tính: ai đang yêu cầu và thành phần nào đang hành động?

Quản lý danh tính trong IDP cần phân biệt **xác thực** và **ủy quyền**. Xác thực (authentication) xác định principal đang gửi yêu cầu. Ủy quyền (authorization) quyết định principal đó được phép thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào.

Principal có thể là:

- Người dùng cá nhân đăng nhập qua hệ thống identity của tổ chức.
- Nhóm hoặc team đại diện cho phạm vi ownership và quyền dùng chung.
- Workload identity của một pipeline, controller hoặc service tự động.
- Tài khoản dịch vụ được cấp quyền giới hạn cho một tích hợp cụ thể.

Không nên dùng danh tính cá nhân cho mọi workflow tự động. Khi một worker gọi cloud API bằng credential cá nhân của người yêu cầu, việc thu hồi quyền, luân chuyển nhân sự và truy vết hành động trở nên khó khăn. Nền tảng nên dùng workload identity hoặc service account với quyền tối thiểu, đồng thời giữ lại thông tin người hoặc hệ thống đã khởi tạo workflow để audit.

### Xác thực người dùng và workload

Đối với người dùng, IDP thường tích hợp với hệ thống đăng nhập tập trung, sử dụng session hoặc token có thời hạn. API cần kiểm tra issuer, audience, chữ ký, thời hạn và các claim cần thiết theo cấu hình tin cậy. Không nên chỉ dựa vào một header do client tự gửi để xác định người gọi.

Đối với workload, nên ưu tiên cơ chế định danh ngắn hạn và có thể xác minh, chẳng hạn workload identity của nền tảng cloud hoặc token được cấp cho service account. Credential dài hạn cần được quản lý, luân chuyển và giới hạn phạm vi nếu chưa thể loại bỏ.

### Mô hình quyền

Các mô hình phổ biến gồm:

- **RBAC (Role-Based Access Control):** gán quyền theo vai trò, ví dụ `developer`, `platform-operator` hoặc `service-owner`.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính của principal, tài nguyên và ngữ cảnh, ví dụ team, môi trường, vùng hoặc mức phân loại dữ liệu.
- **Relationship-based authorization:** đánh giá quyền dựa trên quan hệ, ví dụ người dùng thuộc team đang sở hữu service hoặc được chỉ định là maintainer của repository.

Một nền tảng có thể kết hợp các cách tiếp cận này. RBAC giúp quản lý vai trò chung; thuộc tính và quan hệ giúp biểu diễn quyền theo team, service và môi trường. Mô hình càng linh hoạt càng cần được tài liệu hóa và kiểm thử để tránh tạo ra các quy tắc khó hiểu.

Ví dụ về ma trận quyền đơn giản:

| Hành động | Developer thuộc team | Service owner | Platform operator |
|---|---:|---:|---:|
| Xem catalog công khai nội bộ | Có | Có | Có |
| Tạo dịch vụ development cho team | Có, nếu đủ quota | Có | Có |
| Sửa metadata owner của service | Không mặc định | Có, theo phạm vi được giao | Có, có audit |
| Yêu cầu tài nguyên production | Theo policy và phê duyệt | Theo policy và phê duyệt | Theo quyền vận hành |
| Thay đổi policy toàn nền tảng | Không | Không | Vai trò chuyên biệt |

Ma trận chỉ minh họa. Quyền thực tế cần được thiết kế theo phân loại tài nguyên, mức độ rủi ro và quy định của tổ chức. Nguyên tắc quan trọng là quyền được cấp tối thiểu, theo phạm vi và có thể thu hồi.

### Giữ ngữ cảnh người yêu cầu xuyên suốt workflow

Khi API nhận yêu cầu, nó nên ghi nhận principal, team, nguồn gọi, thời điểm và mã tương quan. Workflow có thể thực thi bằng danh tính dịch vụ, nhưng audit phải giữ được quan hệ giữa job và người khởi tạo. Nhờ vậy, khi một namespace hoặc repository được tạo, người vận hành biết hành động bắt nguồn từ yêu cầu nào và ai chịu trách nhiệm về yêu cầu đó.

Không đưa token, mật khẩu hoặc secret vào metadata catalog, thông điệp event hay log. Chỉ truyền định danh và tham chiếu secret cần thiết; việc lấy secret thực tế phải diễn ra qua cơ chế được bảo vệ và theo quyền tối thiểu.

## 4. Chính sách: guardrail có thể thực thi

Chính sách (policy) mô tả điều kiện mà một hành động hoặc trạng thái tài nguyên phải tuân thủ. Trong IDP, policy giúp tổ chức cho phép self-service mà vẫn kiểm soát quyền truy cập, chi phí, bảo mật, vị trí dữ liệu và tiêu chuẩn vận hành.

Một số nhóm policy thường gặp:

- **Identity và access:** ai có thể tạo, đọc, sửa, xóa hoặc triển khai tài nguyên.
- **Naming và metadata:** quy tắc tên, owner bắt buộc, nhãn môi trường và thông tin phân loại.
- **Quota và cost:** số lượng tài nguyên, CPU, memory, storage, giới hạn ngân sách hoặc thời gian tồn tại.
- **Location và data residency:** vùng cloud, cluster hoặc vị trí dữ liệu được phép.
- **Security:** image registry được tin cậy, yêu cầu scan, mã hóa, network boundary và secret handling.
- **Runtime và deployment:** phiên bản runtime, cấu hình container, resource requests/limits, health check và cách phát hành.
- **Approval:** điều kiện cần phê duyệt cho production, dữ liệu nhạy cảm hoặc tài nguyên có chi phí cao.
- **Lifecycle:** yêu cầu backup, retention, owner, lịch rà soát hoặc quy tắc thu hồi tài nguyên.

### Policy là guardrail, không chỉ là hướng dẫn

Một tài liệu nói rằng “mọi service phải có owner” không đảm bảo metadata owner tồn tại. Nếu đây là yêu cầu bắt buộc, API hoặc workflow phải kiểm tra và từ chối yêu cầu thiếu owner, hoặc đưa nó vào trạng thái cần bổ sung trước khi tiếp tục.

Policy có thể được áp dụng ở nhiều thời điểm:

1. **Khi người dùng nhập yêu cầu:** kiểm tra sớm để chỉ hiển thị lựa chọn hợp lệ và giải thích điều kiện.
2. **Khi API tiếp nhận:** xác thực lại dữ liệu và quyền ở phía server; không tin kết quả kiểm tra chỉ ở giao diện.
3. **Khi workflow thực thi:** đánh giá lại những điều kiện có thể thay đổi như quota, quyền hoặc trạng thái phê duyệt.
4. **Khi tài nguyên được tạo hoặc cập nhật:** dùng admission control, controller hoặc cơ chế kiểm tra tương ứng để ngăn trạng thái không hợp lệ.
5. **Trong vận hành:** phát hiện drift, vi phạm mới hoặc tài nguyên vượt giới hạn và áp dụng quy trình khắc phục.

Kiểm tra ở giao diện cải thiện trải nghiệm, nhưng enforcement cần nằm ở ranh giới tin cậy phía server hoặc hệ thống thực thi. Nếu chỉ ẩn nút “Deploy production” trên portal, người dùng vẫn có thể gọi API trực tiếp.

### Policy as Code

Policy as Code biểu diễn quy tắc dưới dạng cấu hình hoặc mã có thể kiểm tra, version hóa, review và tự động thực thi. Điều này giúp giảm cách diễn giải khác nhau giữa portal, API và workflow. Policy nên có owner, tài liệu, ví dụ hợp lệ và không hợp lệ, bộ kiểm thử cũng như quy trình phát hành.

Ví dụ pseudo-policy:

```yaml
policy: service-metadata-required
version: 1
appliesTo: service.create
rules:
  - require: metadata.owner
  - require: metadata.name
  - allowedValues:
      field: spec.environment
      values: [development, staging]
decision:
  onViolation: deny
  message: "Cần owner hợp lệ và môi trường được hỗ trợ."
```

Đây là ví dụ mô tả cấu trúc, không phải cú pháp của một policy engine cụ thể. Policy engine thực tế cần xác định schema, cách nạp dữ liệu, ngữ nghĩa deny/allow và cách xử lý lỗi khi engine không khả dụng.

### Giải thích quyết định policy

Khi từ chối một yêu cầu, IDP nên trả thông tin đủ để người dùng biết điều kiện nào chưa đạt và cách khắc phục. Ví dụ, thay vì chỉ trả `403 Forbidden`, API có thể cho biết team chưa được cấp quyền trên môi trường production hoặc quota storage đã vượt ngưỡng. Thông tin phản hồi không được làm lộ cấu hình nhạy cảm hay chi tiết có thể hỗ trợ kẻ tấn công.

Các quyết định policy cần có audit record gồm principal, hành động, tài nguyên, kết quả, lý do, phiên bản policy và mã yêu cầu. Khi policy thay đổi, thông tin phiên bản giúp giải thích vì sao cùng một yêu cầu có thể được chấp nhận ở thời điểm trước nhưng bị từ chối ở thời điểm sau.

## 5. Dữ liệu trạng thái: biết yêu cầu và tài nguyên đang ở đâu

IDP xử lý nhiều tác vụ bất đồng bộ. Một yêu cầu tạo dịch vụ có thể kéo dài qua nhiều bước và phụ thuộc vào hệ thống bên ngoài. Vì vậy, nền tảng cần dữ liệu trạng thái đủ tin cậy để người dùng theo dõi, worker khôi phục công việc và người vận hành điều tra sự cố.

Cần phân biệt ít nhất ba loại trạng thái:

- **Request state:** trạng thái yêu cầu của người dùng, ví dụ đã tiếp nhận, bị từ chối, đang chờ phê duyệt hoặc đã hoàn tất.
- **Workflow/job state:** trạng thái điều phối và từng bước thực thi, ví dụ đang tạo repository, đang cấp namespace hoặc đang retry.
- **Resource state:** trạng thái tài nguyên thực tế và trạng thái mong muốn, ví dụ namespace tồn tại, deployment sẵn sàng hoặc database đang được provision.

Ba loại trạng thái có liên quan nhưng không đồng nhất. Request có thể được tiếp nhận thành công trong khi workflow đang chạy. Workflow có thể báo một bước hoàn tất nhưng tài nguyên vẫn chưa đạt trạng thái sẵn sàng. API cần công bố trạng thái đúng cấp để người dùng không hiểu nhầm.

### Vòng đời request và job

Một request thường có các trạng thái như:

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Rejected: validation / policy fail
    Submitted --> Accepted: accepted
    Accepted --> Queued
    Queued --> Running
    Running --> WaitingApproval
    WaitingApproval --> Running: approved
    WaitingApproval --> Cancelled: denied / cancelled
    Running --> Succeeded
    Running --> Failed
    Failed --> Queued: retry / resume
    Succeeded --> [*]
    Rejected --> [*]
    Cancelled --> [*]
```

Tên trạng thái và chuyển tiếp phụ thuộc hợp đồng của IDP. Một mô hình cần xác định rõ trạng thái kết thúc, điều kiện retry, quyền hủy, timeout và cách tiếp tục sau phê duyệt. Không nên để client tự suy luận trạng thái từ một thông báo lỗi hoặc từ việc endpoint chưa trả kết quả.

### Trạng thái mong muốn và trạng thái thực tế

Với tài nguyên được quản lý liên tục, cần phân biệt:

- **Desired state:** cấu hình mà người dùng hoặc workflow yêu cầu, chẳng hạn namespace phải tồn tại với quota và label cụ thể.
- **Observed state:** trạng thái controller đọc được từ hệ thống đích tại thời điểm gần nhất.
- **Reconciliation status:** kết quả so sánh và hành động đưa observed state về gần desired state.

Ví dụ, IDP đã lưu mong muốn tạo namespace `team-commerce-dev`. Controller gửi lệnh tạo tới cluster, nhưng API Kubernetes tạm thời không phản hồi. Desired state vẫn là “cần có namespace”; observed state có thể là “chưa xác định”; reconciliation status thể hiện đang retry. Khi kết nối phục hồi, controller kiểm tra lại tài nguyên trước khi tạo để tránh trùng lặp.

Không nên hiển thị “đã tạo thành công” chỉ vì yêu cầu đã được gửi tới provider. Trạng thái hoàn tất nên dựa trên tín hiệu xác nhận phù hợp, chẳng hạn tài nguyên tồn tại và đạt điều kiện sẵn sàng đã định nghĩa.

### Mô hình dữ liệu trạng thái tối thiểu

Một record job có thể chứa:

```json
{
  "jobId": "job-51ac",
  "requestId": "req-8f31",
  "correlationId": "corr-2d90",
  "requestedBy": "user-184",
  "team": "team-commerce",
  "operation": "service.create",
  "status": "running",
  "currentStep": "provision-namespace",
  "createdAt": "2026-12-01T09:00:00Z",
  "updatedAt": "2026-12-01T09:02:15Z",
  "attempt": 2,
  "resultRef": null,
  "errorCode": null
}
```

Ví dụ trên chỉ minh họa các trường hữu ích. Hệ thống thực tế có thể cần thêm phiên bản schema, thời hạn lưu, bước thực thi, thông tin retry, trạng thái phê duyệt và liên kết tài nguyên. Không lưu access token, mật khẩu hay secret thô trong record job.

### Sự kiện và tính nhất quán

Các lớp có thể giao tiếp bằng request đồng bộ, event hoặc kết hợp cả hai. Event như `ServiceCreationRequested`, `RepositoryCreated`, `NamespaceReady` và `ServiceRegistered` giúp tách producer khỏi consumer và hỗ trợ xử lý bất đồng bộ. Tuy nhiên, event có thể đến trễ, lặp lại hoặc sai thứ tự; consumer cần idempotent và có cơ chế kiểm tra phiên bản hoặc thứ tự sự kiện.

Khi API ghi request vào database rồi phát event, cần tránh tình trạng database đã lưu nhưng event bị mất. Một cách tiếp cận là transactional outbox: ghi trạng thái request và bản ghi event trong cùng transaction, sau đó một publisher gửi event và đánh dấu đã phát. Cách triển khai cụ thể phụ thuộc hệ thống lưu trữ và message broker.

Catalog và trạng thái tài nguyên có thể cập nhật trễ so với provider. Giao diện nên thể hiện thời điểm cập nhật hoặc trạng thái “đang đồng bộ” khi dữ liệu chưa mới. Với quyết định bảo mật, quota hoặc quyền, không nên dựa vào một bản sao catalog có thể lỗi thời nếu cần dữ liệu mới nhất từ nguồn có thẩm quyền.

## 6. Kết nối catalog, identity, policy và state trong một luồng self-service

Xét yêu cầu tạo dịch vụ `orders-api` cho `team-commerce` trong môi trường development.

1. **Khám phá:** lập trình viên tìm template API trong catalog và xem điều kiện sử dụng, owner hỗ trợ, phiên bản cùng tài liệu.
2. **Xác thực:** người dùng đăng nhập; API xác minh token và xác định principal cùng các nhóm liên quan.
3. **Ủy quyền và policy:** API kiểm tra người dùng thuộc team được phép tạo service, template còn được hỗ trợ, tên hợp lệ và quota còn đủ.
4. **Tạo request:** hệ thống lưu request, principal, tham số đã chuẩn hóa, policy version và correlation ID.
5. **Điều phối:** workflow tạo repository, pipeline và namespace bằng workload identity có quyền tối thiểu.
6. **Cập nhật state:** từng bước ghi trạng thái, kết quả và sự kiện; lỗi tạm thời được retry theo quy tắc.
7. **Đăng ký catalog:** khi tài nguyên đã được xác nhận, workflow tạo hoặc cập nhật service entity, owner, repository và liên kết vận hành.
8. **Trả kết quả:** API công bố trạng thái cuối, repository URL, resource reference và hướng dẫn tiếp theo cho người dùng.

Ở mỗi bước, các năng lực có vai trò riêng nhưng cần dùng chung định danh. Request ID và correlation ID giúp liên kết API log, workflow log, audit event và provider operation. Service ID giúp nối catalog với tài nguyên thực tế. Principal và team giúp xác định quyền cùng trách nhiệm.

## 7. Nguồn dữ liệu có thẩm quyền và đồng bộ

Một vấn đề thiết kế quan trọng là xác định nơi nào là nguồn dữ liệu có thẩm quyền cho từng thuộc tính. Nếu portal, catalog, source control và hệ thống danh tính đều cho phép sửa owner, có thể xuất hiện nhiều giá trị khác nhau.

Một bảng ownership dữ liệu minh họa:

| Dữ liệu | Nguồn có thẩm quyền có thể chọn | Catalog / IDP sử dụng như thế nào |
|---|---|---|
| Danh tính người dùng | Identity provider của tổ chức | Xác thực principal và đồng bộ thuộc tính cần thiết |
| Thành viên team | Hệ thống quản lý nhóm hoặc directory | Đánh giá quan hệ owner và quyền truy cập |
| Repository | Source control | Liên kết mã nguồn và đồng bộ metadata |
| Trạng thái deployment | CI/CD hoặc control plane triển khai | Hiển thị liên kết và trạng thái quan sát |
| Desired resource config | API hoặc kho cấu hình của IDP | Lưu ý định và điều phối reconcile |
| Observed resource state | Cloud API, Kubernetes API hoặc provider tương ứng | Hiển thị trạng thái thực tế và phát hiện drift |
| Policy version | Kho policy đã được review và phát hành | Ghi nhận quyết định cùng phiên bản áp dụng |

Đây chỉ là một cách phân công. Tổ chức có thể chọn nguồn khác, nhưng cần ghi rõ owner và quy tắc đồng bộ. Khi có xung đột, hệ thống phải biết dữ liệu nào thắng và cần báo lỗi hay ghi nhận ngoại lệ.

## 8. Bảo mật, audit và quyền riêng tư dữ liệu

Catalog và state thường chứa thông tin nhạy cảm về kiến trúc, owner, phụ thuộc, môi trường và hoạt động triển khai. Không phải mọi người dùng đều cần xem mọi chi tiết. IDP cần áp dụng quyền đọc và ghi theo phạm vi, đồng thời tránh để metadata trở thành nơi lưu bí mật.

Các nguyên tắc thiết kế quan trọng gồm:

- Chỉ thu thập thuộc tính cần thiết cho chức năng và policy.
- Phân quyền cả thao tác đọc catalog, xem job và truy cập log; dữ liệu trạng thái cũng có thể tiết lộ cấu trúc hệ thống.
- Dùng workload identity và quyền tối thiểu cho worker, controller và adapter.
- Không lưu secret thô trong catalog, event, request payload đã lưu hoặc log.
- Ghi audit cho thay đổi owner, policy, quyền, trạng thái lifecycle và thao tác cấp phát nhạy cảm.
- Xác định thời hạn lưu request, event và audit phù hợp với yêu cầu vận hành và tuân thủ.
- Bảo vệ API nội bộ và kênh giao tiếp giữa các thành phần bằng xác thực dịch vụ.
- Kiểm soát quyền truy cập vào dữ liệu lỗi và telemetry để tránh lộ thông tin cá nhân hoặc cấu hình nội bộ.

Audit cần trả lời được ai đã làm gì, trên tài nguyên nào, vào thời điểm nào, bằng danh tính nào và quyết định policy nào đã được áp dụng. Log vận hành có thể chứa stack trace hoặc dữ liệu kỹ thuật chi tiết; cần lọc và che dữ liệu nhạy cảm trước khi lưu.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Catalog không có owner hoặc owner không được cập nhật | Yêu cầu hỗ trợ và sự cố bị chuyển sai nhóm | Bắt buộc owner, đồng bộ nguồn tổ chức và kiểm tra định kỳ |
| Catalog được dùng như nguồn duy nhất cho mọi dữ liệu | Dữ liệu triển khai hoặc quyền có thể lỗi thời | Xác định source of truth theo từng thuộc tính |
| Chỉ xác thực người dùng mà không kiểm tra quyền trên tài nguyên | Người dùng hợp lệ vẫn có thể thực hiện hành động ngoài phạm vi | Thực thi authorization theo principal, action, resource và context |
| Workflow dùng credential cá nhân dài hạn | Khó thu hồi, audit và quản lý quyền | Dùng workload identity và quyền tối thiểu |
| Policy chỉ chạy ở giao diện | Có thể bị bỏ qua khi gọi API trực tiếp | Enforce ở server và lớp thực thi thích hợp |
| Policy không có version hoặc audit | Khó giải thích quyết định theo thời gian | Version hóa, review và ghi lại policy version |
| Gộp request, job và resource state thành một trường status | Người dùng thấy “thành công” dù tài nguyên chưa sẵn sàng | Tách các trạng thái theo đối tượng và công bố quan hệ rõ ràng |
| Coi event chỉ phát một lần và theo đúng thứ tự | Xử lý lặp hoặc sai thứ tự gây trạng thái sai | Thiết kế consumer idempotent và kiểm tra phiên bản sự kiện |
| Đánh dấu hoàn tất ngay sau khi gửi lệnh provider | Giao diện báo thành công trước khi tài nguyên sẵn sàng | Chờ xác nhận theo điều kiện readiness đã định nghĩa |
| Lưu secret trong catalog hoặc log | Tăng nguy cơ lộ credential | Chỉ lưu secret reference và kiểm soát truy cập |

## 10. Câu hỏi kiểm tra thiết kế

Khi đánh giá kiến trúc IDP, có thể dùng các câu hỏi sau:

1. Catalog cho biết owner, lifecycle, phụ thuộc và tài liệu của một service bằng dữ liệu nào? Ai cập nhật chúng?
2. Thuộc tính nào có nguồn dữ liệu có thẩm quyền, và hệ thống xử lý xung đột hoặc dữ liệu lỗi thời ra sao?
3. API xác thực người dùng và workload như thế nào? Quyền được đánh giá theo principal, action, resource và context nào?
4. Những policy nào được kiểm tra khi tiếp nhận, khi thực thi workflow và khi tài nguyên tồn tại?
5. Khi policy từ chối yêu cầu, người dùng nhận được lý do và hướng dẫn khắc phục nào?
6. Request, job và resource state được lưu ở đâu, có thể khôi phục sau khi worker khởi động lại không?
7. Hệ thống phân biệt desired state với observed state và phát hiện drift bằng cách nào?
8. Có thể truy vết từ người khởi tạo yêu cầu đến từng hành động của workload identity và tài nguyên được tạo không?
9. Catalog, event và log có tránh lưu secret hoặc tiết lộ dữ liệu vượt quá quyền của người xem không?

Catalog giúp IDP hiểu hệ sinh thái dịch vụ; danh tính xác định ai đang hành động; policy đặt ra điều kiện an toàn; dữ liệu trạng thái cho biết kết quả thực tế. Khi bốn năng lực được thiết kế cùng nhau, nền tảng có thể cung cấp self-service thuận tiện mà vẫn giữ được ownership, kiểm soát và khả năng giải thích cho từng thay đổi.
