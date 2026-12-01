# Phân lớp giao diện, API, điều phối công việc và hệ thống cung cấp tài nguyên

## 1. Bối cảnh và mục tiêu kiến trúc

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp nhóm phát triển thực hiện các thao tác thường gặp—tạo dịch vụ mới, chuẩn bị môi trường, yêu cầu cơ sở dữ liệu, triển khai và quan sát dịch vụ—qua những lộ trình đã được chuẩn hóa (*golden paths*). Mục tiêu không chỉ là tự động hóa vài lệnh hạ tầng, mà còn cung cấp một trải nghiệm tự phục vụ nhất quán, có thể kiểm soát và có thể hỗ trợ lâu dài.

Trong phạm vi **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, kiến trúc cần kết nối **service catalog**, **template**, **self-service API**, **chính sách bảo vệ**, **vận hành nền tảng** và **đo lường trải nghiệm nhà phát triển**. Một cách tổ chức dễ mở rộng là phân tách bốn lớp chính:

1. **Giao diện trải nghiệm**: nơi lập trình viên tìm dịch vụ, chọn template và theo dõi yêu cầu.
2. **API và control plane**: nơi xác thực, phân quyền, kiểm tra hợp đồng dữ liệu và ghi nhận ý định của người dùng.
3. **Điều phối công việc**: nơi triển khai các quy trình dài, bất đồng bộ và có khả năng tiếp tục sau lỗi.
4. **Hệ thống cung cấp tài nguyên**: nơi các adapter giao tiếp với Kubernetes, cloud, Git, CI/CD, cơ sở dữ liệu hoặc hệ thống quản lý bí mật.

Ví dụ, một lập trình viên muốn tạo `payments-api` trên môi trường `staging`. IDP có thể tạo repository từ template, đăng ký dịch vụ trong catalog, chuẩn bị namespace, cấu hình pipeline và cấp quyền kết nối cơ sở dữ liệu. Người dùng chỉ cần cung cấp vài tham số hợp lệ; phần còn lại là trách nhiệm của nền tảng. Mỗi lớp phải có ranh giới rõ để việc thêm một nhà cung cấp cloud, thay giao diện hoặc sửa quy trình triển khai không khiến toàn bộ IDP phải viết lại.

### Sơ đồ tổng quan

```mermaid
flowchart TB
    Dev["Lập trình viên / nhóm sản phẩm"] --> UI["Developer Portal / CLI / IDE"]
    UI --> API["Self-service API"]
    API --> Auth["Xác thực, phân quyền, policy"]
    API --> Catalog["Service catalog, template, metadata"]
    API --> Store["Operation store / trạng thái yêu cầu"]
    API --> Queue["Hàng đợi tác vụ"]
    Queue --> Workflow["Workflow engine / orchestrator"]
    Workflow --> Policy["Kiểm tra policy tại thời điểm thực thi"]
    Workflow --> Adapter["Resource provider adapters"]
    Adapter --> Git["Git / CI-CD / GitOps"]
    Adapter --> K8s["Kubernetes"]
    Adapter --> Cloud["Cloud / database / secrets / DNS"]
    Workflow --> Store
    Adapter --> Observe["Trạng thái tài nguyên thực tế"]
    Observe --> Workflow
    Store --> API
    API --> UI
```

Sơ đồ thể hiện **đường điều khiển** (*control plane*), không có nghĩa mọi kết nối phải nằm trong các dịch vụ triển khai riêng. Một IDP nhỏ có thể bắt đầu bằng một ứng dụng backend chia module rõ ràng, một hàng đợi và một nhóm worker. Khi quy mô, tải và nhu cầu vận hành tăng, các ranh giới logic đó mới trở thành các dịch vụ độc lập nếu có lợi ích cụ thể.

| Lớp | Trách nhiệm chính | Đầu vào | Đầu ra điển hình | Điều lớp này không nên sở hữu |
| --- | --- | --- | --- | --- |
| Giao diện | Khám phá golden path, thu thập tham số, hiển thị tiến trình | Biểu mẫu, lệnh CLI, lựa chọn template | Yêu cầu có cấu trúc; màn hình trạng thái | Thông tin xác thực cloud hoặc logic tạo tài nguyên |
| API / control plane | Hợp đồng dữ liệu, danh tính, quyền, giới hạn, lưu yêu cầu | HTTP/gRPC request kèm ngữ cảnh người gọi | `operationId`, lỗi kiểm tra dữ liệu, tài nguyên logic | Chạy trực tiếp chuỗi cấp phát dài trong HTTP request |
| Điều phối | Chuyển trạng thái, phụ thuộc giữa bước, retry, timeout, phê duyệt | Operation đã được chấp nhận | Các lệnh cấp phát và tiến trình có thể truy vết | Chi tiết SDK riêng của từng cloud |
| Cung cấp tài nguyên | Biến yêu cầu logic thành thay đổi trên hệ thống đích, quan sát kết quả | Resource spec chuẩn hóa, danh tính workload được cấp quyền | Resource ID, trạng thái, lỗi có phân loại | Quyết định trải nghiệm portal hoặc quyền truy cập cấp sản phẩm |

**Nguyên tắc xuyên suốt:** giao diện thể hiện **ý định**, API xác nhận **quyền và tính hợp lệ**, orchestrator quản lý **tiến trình**, còn provider thực hiện **thay đổi có kiểm soát** trên tài nguyên thật.

## 2. Lớp giao diện: thiết kế quanh hành trình của lập trình viên

Các kênh sử dụng thường gồm **Developer Portal**, **CLI**, và đôi khi là plugin trong IDE hoặc workflow của hệ thống chat nội bộ. Chúng có thể khác cách trình bày nhưng cần dùng cùng một hợp đồng self-service API để kết quả không phụ thuộc kênh gọi.

Một giao diện IDP hữu ích thường cung cấp:

- **Service catalog**: tra cứu dịch vụ, owner, repository, tài liệu, môi trường, dashboard, runbook và trạng thái vòng đời.
- **Template / golden path**: biểu mẫu tạo service hoặc resource có giá trị mặc định an toàn; chỉ đưa ra lựa chọn mà nhóm phát triển thực sự cần quyết định.
- **Self-service action**: thao tác như tạo môi trường, thêm database, yêu cầu quyền truy cập, triển khai phiên bản hoặc ngừng tài nguyên thử nghiệm.
- **Tiến trình và kết quả**: bước nào đang chạy, bước nào cần phê duyệt, lỗi thuộc đâu, liên kết đến log hoặc tài nguyên đã tạo, cách thử lại đúng quyền.
- **Phản hồi sản phẩm**: hướng dẫn tại chỗ, thời gian hoàn thành, thông báo lỗi có thể hành động, đường dẫn gửi phản hồi cho nhóm platform.

Ví dụ template **Tạo dịch vụ API** có thể hỏi `serviceName`, `ownerTeam`, `runtime`, `environment` và `databaseProfile`. Template không nên yêu cầu người dùng tự nhập cluster ID, tên IAM role hay chuỗi kết nối database nếu những giá trị này có thể suy ra từ policy và cấu hình nền tảng.

### Frontend validation và bảo đảm từ backend

Giao diện có thể kiểm tra định dạng tên, giúp hiển thị giới hạn quota và ước tính chi phí trước khi gửi. Tuy nhiên, **frontend validation chỉ cải thiện trải nghiệm**, không thể thay kiểm tra của API: CLI hoặc người dùng có thể gọi API mà không đi qua portal. Các giới hạn phân quyền, ngân sách và môi trường cho phép phải được xác minh lại trên server.

Thiết kế giao diện cần chấp nhận mô hình **bất đồng bộ**: bấm "Tạo" có thể trả về mã operation ngay, còn việc cấp phát mất nhiều bước. Giao diện nên điều hướng người dùng tới trang operation và cập nhật trạng thái qua polling hoặc sự kiện, thay vì giữ một HTTP request mở đến khi Terraform hay pipeline hoàn tất.

## 3. Lớp API: hợp đồng tự phục vụ và control plane

API là đường vào thống nhất cho mọi client. Nó nhận yêu cầu theo ngôn ngữ nghiệp vụ của lập trình viên—ví dụ "tạo service Java trên staging với database profile nhỏ"—rồi ánh xạ thành **đặc tả mong muốn** (*desired specification*) đã qua kiểm soát.

Trách nhiệm tối thiểu của lớp này:

1. **Authentication**: xác minh danh tính bằng cơ chế tổ chức hỗ trợ, chẳng hạn OIDC/OAuth 2.0.
2. **Authorization**: đánh giá người gọi có quyền thực hiện action đối với `ownerTeam`, môi trường và loại tài nguyên tương ứng hay không.
3. **Input validation**: kiểm tra schema, phiên bản template, tên, loại môi trường, profile tài nguyên và ràng buộc liên thuộc.
4. **Policy preflight**: kiểm tra quota, quy định mạng, loại tài nguyên được phép, bắt buộc owner/cost center, điều kiện phê duyệt.
5. **Idempotency và chống trùng lặp**: bảo vệ trước thao tác bấm lại hoặc client retry khi mất kết nối.
6. **Operation lifecycle**: ghi nhận yêu cầu vào kho trạng thái bền vững, phát công việc sang orchestrator và trả về ID để truy vấn.
7. **Audit**: ghi người yêu cầu, thời điểm, template/policy version, quyết định và liên kết correlation ID.

### Một hợp đồng API minh họa

```http
POST /v1/services HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-payments-api-staging-001

{
  "name": "payments-api",
  "ownerTeam": "payments",
  "template": "web-api",
  "templateVersion": "2.1.0",
  "runtime": "java",
  "environment": "staging",
  "resources": {
    "databaseProfile": "small-postgres"
  }
}
```

Đây là **hợp đồng thiết kế giả định**, không phải endpoint có sẵn của một sản phẩm cụ thể. Khi yêu cầu hợp lệ và đã được ghi nhận, API có thể trả về:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_7e42
Content-Type: application/json

{
  "operationId": "op_7e42",
  "status": "PENDING",
  "serviceRef": "payments/payments-api",
  "statusUrl": "/v1/operations/op_7e42"
}
```

`202 Accepted` chỉ xác nhận **hệ thống đã nhận yêu cầu để xử lý**; nó không bảo đảm tài nguyên đã tạo thành công. Client đọc `GET /v1/operations/op_7e42` để nhận trạng thái và thông báo lỗi có cấu trúc. Có thể dùng `GET /v1/services/{id}` để xem bản ghi service sau khi tạo; không nên đồng nhất một operation đã thành công với tình trạng khỏe mạnh lâu dài của dịch vụ ở runtime.

**Idempotency** cần được định nghĩa cụ thể: khóa thường gắn với người gọi hoặc tenant, action và một khoảng thời gian duy trì; cùng khóa với cùng payload trả về cùng kết quả logic, còn cùng khóa với payload khác cần bị từ chối. Bên trong orchestrator và provider vẫn phải chịu được lặp lệnh vì cơ chế hàng đợi thường cho phép giao nhận *at least once*. Một API có idempotency không có nghĩa các bước phía sau mặc nhiên chạy đúng một lần.

### Catalog, template và quyền sở hữu dữ liệu

- **Template registry** sở hữu định nghĩa golden path, schema tham số và phiên bản được chấp thuận. Workflow cần lưu **phiên bản template được chọn** để một cập nhật template về sau không làm thay đổi tác vụ đang chạy.
- **Service catalog** sở hữu metadata phục vụ khám phá: tên, owner, repository, môi trường, phụ thuộc, documentation và liên kết vận hành. Catalog có thể được đồng bộ từ Git, API hoặc hệ thống khác.
- **Operation store** sở hữu tiến trình tự phục vụ: trạng thái, các bước, lỗi, lịch sử retry, người yêu cầu và resource bindings. Nó không thay thế catalog.
- **Hệ thống đích** (Kubernetes, cloud, database…) là nguồn xác nhận trạng thái tài nguyên thực tế. Dữ liệu trong catalog hoặc operation store có thể trễ trong quá trình đồng bộ.

Một số triển khai chọn portal như Backstage hoặc xây portal riêng. Việc chọn công cụ không đổi nguyên tắc: **catalog giúp tìm và hiểu dịch vụ; orchestrator và provider mới chịu trách nhiệm thực hiện công việc**.

## 4. Lớp điều phối công việc: biến yêu cầu thành quy trình đáng tin cậy

Một action tự phục vụ hiếm khi chỉ có một bước. Tạo service có thể phụ thuộc vào việc tạo repository, đăng ký danh tính workload, cấp namespace, cấu hình database, xuất manifest, mở pull request GitOps và chờ hệ thống đích reconcile. Nếu để controller HTTP thực hiện tuần tự trong bộ nhớ, việc timeout, deploy lại backend hoặc worker chết giữa chừng có thể khiến tài nguyên bị tạo dở mà không ai biết xử lý tiếp.

**Workflow engine / orchestrator** quản lý một *operation bền vững*: mỗi bước có đầu vào, điều kiện bắt đầu, kết quả, chính sách retry và thời hạn. Có thể sử dụng workflow engine chuyên dụng, job queue kèm state machine hoặc Kubernetes controller tùy quy mô. Điều quan trọng hơn tên công cụ là khả năng **phục hồi sau restart, chống thực thi trùng và quan sát tiến trình**.

### Ví dụ chuỗi bước có phụ thuộc

```mermaid
flowchart TD
    Start([Yêu cầu được chấp nhận]) --> Validate["Recheck policy và điều kiện thực thi"]
    Validate --> Repo["Tạo repository từ template"]
    Repo --> Identity["Tạo workload identity / secret reference"]
    Identity --> Space["Chuẩn bị namespace và quota"]
    Space --> DB["Cấp database profile đã duyệt"]
    DB --> GitOps["Tạo cấu hình và thay đổi GitOps"]
    GitOps --> Ready{"Các điều kiện sẵn sàng đạt?"}
    Ready -->|Có| Register["Cập nhật catalog và output"]
    Register --> Done([SUCCEEDED])
    Ready -->|Chưa, trong hạn| Ready
    Ready -->|Hết hạn hoặc lỗi vĩnh viễn| Fail([FAILED / NEEDS_ATTENTION])
```

Sơ đồ đơn giản hóa nhánh retry. Trong triển khai thực tế, **không nên tạo vòng lặp bận** để kiểm tra `Ready`: đặt lịch kiểm tra tiếp theo với khoảng nghỉ và giới hạn thời gian, hoặc lắng nghe sự kiện từ hệ thống đích. Quy trình có thể có bước chạy song song, điều kiện phê duyệt và nhiều nhánh tùy template.

### Trạng thái operation và hành vi tương ứng

| Trạng thái | Ý nghĩa | Hành vi của nền tảng |
| --- | --- | --- |
| `PENDING` | Đã nhận, chưa bắt đầu | Xếp hàng, hiển thị mã theo dõi |
| `RUNNING` | Một hoặc nhiều bước đang thực thi | Ghi checkpoint, step status, resource ID và log liên kết |
| `WAITING_APPROVAL` | Cần quyết định của người có thẩm quyền | Hiển thị người/nhóm duyệt, thời hạn; không giữ worker chờ vô hạn |
| `WAITING_EXTERNAL` | Chờ pipeline, cloud API hoặc GitOps reconcile | Lên lịch kiểm tra lại hoặc nhận callback đã xác thực |
| `SUCCEEDED` | Các điều kiện hoàn tất của operation đều đạt | Công bố output và liên kết tài nguyên; ghi audit |
| `FAILED` | Không thể hoàn tất theo chính sách đã định | Phân loại lỗi, hiển thị bước lỗi và trạng thái phần việc đã tạo |
| `CANCELLED` | Yêu cầu được hủy theo quy tắc hợp lệ | Dừng bước chưa chạy, quyết định cần dọn dẹp tài nguyên nào |
| `NEEDS_ATTENTION` | Cần can thiệp thủ công hoặc giải quyết trạng thái không nhất quán | Tạo tín hiệu vận hành, cung cấp runbook và người chịu trách nhiệm |

Không phải IDP nào cũng cần đúng các tên trạng thái trên. Tuy nhiên, **định nghĩa trạng thái và chuyển trạng thái phải nhất quán giữa API, worker và portal**. Việc lưu trạng thái `SUCCEEDED` chỉ hợp lý sau khi các điều kiện hoàn tất đã được xác minh, không phải ngay sau khi gửi request tới cloud.

### Retry, timeout và khôi phục

- **Lỗi tạm thời**: API nhà cung cấp quá tải, mất kết nối, timeout mạng. Retry có giới hạn, dùng exponential backoff và jitter; giữ idempotency key ổn định ở bước gọi provider.
- **Lỗi vĩnh viễn**: policy từ chối, tên resource không hợp lệ, quota không cho phép và không có hướng khắc phục tự động. Dừng sớm và trả lý do rõ ràng.
- **Lỗi trạng thái chưa rõ**: request đã gửi nhưng client timeout, không biết bên cloud có tạo tài nguyên hay chưa. Trước khi tạo lại cần truy vấn theo external resource ID, tag hoặc định danh ổn định.
- **Partial failure**: repository đã tạo nhưng database cấp thất bại. Ghi rõ đầu ra từng bước và thực hiện *compensation* nếu an toàn; một số tài nguyên có dữ liệu hoặc trạng thái ngoài không thể rollback tự động.
- **Worker restart**: khi worker mới tiếp nhận, nó cần tái tạo trạng thái từ operation store/checkpoint, thay vì giả định bước trước chưa từng chạy.

Mọi operation cần có **correlation ID**, **step ID**, **resource binding** và thời điểm bắt đầu/kết thúc. Những giá trị này cho phép liên kết yêu cầu của người dùng với job, lệnh provider và sự kiện audit.

### Phân biệt orchestration và reconciliation

**Orchestration** trả lời "quy trình gồm những bước nào, theo thứ tự và điều kiện gì?". **Reconciliation** trả lời "trạng thái thực tế có đang khớp trạng thái mong muốn không, và làm sao đưa nó về đúng?". Một quy trình tạo môi trường có thể hoàn tất khi pull request cấu hình được merge, nhưng controller GitOps hoặc cloud controller vẫn tiếp tục reconcile trong suốt vòng đời môi trường. IDP cần xác định rõ bước nào chờ **resource ready**, bước nào chỉ cần **configuration submitted**, và công bố đúng mức độ hoàn tất đó cho người dùng.

## 5. Lớp cung cấp tài nguyên: adapter và các hệ thống đích

Lớp provider che giấu sự khác biệt giữa các hệ thống bên ngoài. Orchestrator nên gọi các hành động theo **hợp đồng logic ổn định**, chẳng hạn `EnsureNamespace`, `EnsureDatabase`, `CreateRepository` hoặc `SubmitDeploymentChange`. Adapter cụ thể sẽ ánh xạ sang Kubernetes API, Terraform/OpenTofu, API cloud, Git provider, hệ thống CI/CD hoặc GitOps controller.

Một giao diện adapter ở mức thiết kế có thể biểu diễn như sau:

```ts
// Pseudo-code minh họa ranh giới hợp đồng, không phụ thuộc SDK cụ thể.
type ResourceSpec = {
  logicalId: string;
  environment: string;
  ownerTeam: string;
  profile: string;
};

type ApplyResult = {
  externalId: string;
  phase: "PENDING" | "READY";
  observedVersion?: string;
};

interface ResourceProvider {
  plan(spec: ResourceSpec): Promise<{ summary: string; requiresApproval: boolean }>;
  ensure(spec: ResourceSpec, operationId: string): Promise<ApplyResult>;
  observe(externalId: string): Promise<{ phase: "PENDING" | "READY" | "ERROR" }>;
  remove(externalId: string, operationId: string): Promise<void>;
}
```

Hợp đồng này nhằm làm rõ **trách nhiệm và tính lặp an toàn**, không bắt buộc mọi provider phải hỗ trợ `plan` hoặc `remove` như nhau. Xóa database có dữ liệu, thu hồi bí mật hoặc thay đổi IAM có thể cần thủ tục phê duyệt và các chính sách riêng. Trong hệ thống thật, adapter cần quản lý lỗi typed, rate limit, quan sát trạng thái bất đồng bộ, version và thông tin truy vết mà không làm lộ credentials.

| Hệ thống đích | Cách tích hợp thường gặp | Lưu ý thiết kế |
| --- | --- | --- |
| Git và template engine | Tạo repository, render skeleton, tạo pull request | Phiên bản template, quyền repository, tránh ghi secret vào Git |
| CI/CD | Kích hoạt pipeline, truyền tham chiếu artifact, lấy kết quả | Xác minh callback, tránh tự ý chạy pipeline với quyền quá rộng |
| Kubernetes | API/controller hoặc manifest qua GitOps | Namespace, quota, RBAC, health/readiness, ownership label |
| Cloud/IaC | Terraform/OpenTofu runner, module chuẩn, API cloud | Khóa state, drift, chi phí, giới hạn concurrency và quyền cloud |
| Database / messaging | Operator hoặc API dịch vụ được quản lý | Dung lượng, backup, vòng đời dữ liệu, secret reference |
| Secret / identity | Secret manager, workload identity, policy IAM | Không trả giá trị secret về portal; ưu tiên danh tính ngắn hạn |
| DNS / network | API DNS, ingress, certificate manager | Tên duy nhất, chứng chỉ, luồng phê duyệt domain công khai |

### Tách quyền của người dùng và quyền thực thi

Một lập trình viên có thể được phép yêu cầu database `staging` nhưng không cần có quyền quản trị database trên cloud. API xét quyền nghiệp vụ của người yêu cầu; worker sử dụng **workload identity** hoặc service account được giới hạn để thao tác. Từng adapter chỉ nhận quyền cần thiết trên phạm vi resource được giao. Token và secret không đi vào payload trả về API, log hoặc manifest công khai.

### Trạng thái mong muốn, drift và vòng đời tài nguyên

Cần lưu quan hệ giữa `logicalId` (ví dụ `payments-api/staging/database`) và `externalId` thực tế (database instance, resource ARN hoặc Kubernetes UID). Định danh này giúp retry, tra cứu, thu hồi và kiểm kê đúng đối tượng. Gắn owner, environment, cost center và operation reference bằng metadata/tag/label tại hệ thống đích nếu được hỗ trợ.

Sau lần cấp phát đầu tiên, tài nguyên có thể **drift** do thay đổi bằng tay hoặc lỗi reconcile. IDP cần lựa chọn nguồn sự thật và cơ chế phát hiện drift cho từng loại tài nguyên: pull request GitOps, Terraform plan định kỳ, sự kiện cloud hoặc controller. Không nên để cả portal và GitOps cùng tự ý ghi đè một trường cấu hình mà không có quy tắc sở hữu rõ ràng.

## 6. Luồng end-to-end: từ nút "Tạo dịch vụ" đến trạng thái sẵn sàng

Giả sử nhóm `payments` cần tạo `payments-api` từ golden path `web-api`, môi trường `staging`, có PostgreSQL profile nhỏ. Một luồng tham khảo:

| Bước | Lớp thực hiện | Kết quả kiểm chứng được |
| --- | --- | --- |
| 1. Chọn template và điền biểu mẫu | Portal | Payload đúng schema; hiển thị mô tả, chi phí dự kiến và giới hạn |
| 2. Gửi yêu cầu | API | Xác thực, kiểm tra quyền/quota, ghi operation và trả `202` |
| 3. Lập workflow | Orchestrator | Snapshot phiên bản template, danh sách bước, correlation ID |
| 4. Tạo repository và cấu hình cơ bản | Git/template adapter | Repository ID, commit/PR và link source |
| 5. Tạo môi trường và các phụ thuộc | Kubernetes/cloud/database adapters | External resource ID, reference đến secret, output an toàn |
| 6. Chờ hệ thống đích | Orchestrator + observer | Xác nhận điều kiện readiness hoặc ghi lỗi/timeout cụ thể |
| 7. Đăng ký metadata và kết thúc | Catalog adapter + orchestrator | Owner, repository, tài nguyên, runbook, operation `SUCCEEDED` |
| 8. Hiển thị kết quả | Portal/CLI | Link đến service catalog, pipeline, dashboard, hướng dẫn deploy |

Một thao tác ``deploy`` tiếp theo có thể là **workflow khác**, sử dụng service đã có và kiểm soát quyền triển khai riêng. Việc tạo service mới không nhất thiết phải phát hành code vào production.

### Sequence diagram cho request bất đồng bộ

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal
    participant API
    participant Policy
    participant Store as Operation Store
    participant WF as Orchestrator
    participant Provider as Resource Adapter
    participant Target as Hệ thống đích

    Dev->>Portal: Chọn template và gửi yêu cầu
    Portal->>API: POST /v1/services + Idempotency-Key
    API->>Policy: Kiểm tra danh tính, quota, quyền
    Policy-->>API: Cho phép / từ chối
    API->>Store: Ghi operation PENDING
    API-->>Portal: 202 Accepted + operationId
    API-)WF: Phát công việc đã ghi nhận
    WF->>Store: RUNNING + checkpoint
    WF->>Policy: Kiểm tra policy lúc thực thi
    WF->>Provider: ensure(resourceSpec, operationId)
    Provider->>Target: API / GitOps / IaC
    Target-->>Provider: Resource reference hoặc trạng thái chờ
    Provider-->>WF: External ID + phase
    loop Đến khi có kết quả hoặc hết thời hạn
        WF->>Provider: observe(externalId)
        Provider-->>WF: PENDING / READY / ERROR
    end
    WF->>Store: SUCCEEDED hoặc FAILED + kết quả
    Portal->>API: GET /v1/operations/{id}
    API->>Store: Đọc trạng thái
    Store-->>API: Bước và kết quả hiện tại
    API-->>Portal: Operation status
    Portal-->>Dev: Link tài nguyên hoặc lỗi có thể xử lý
```

Trong hệ thống production, bước "ghi operation rồi phát công việc" nên có cơ chế **transactional outbox** hoặc cơ chế tương đương để không mất việc khi API lưu vào database thành công nhưng chưa kịp đẩy sự kiện lên queue. Callback từ hệ thống ngoài phải được xác thực và kiểm tra tính tương ứng với operation, không coi nội dung callback là nguồn tin đáng tin cậy mặc định.

## 7. Ranh giới dữ liệu và tính nhất quán

Một mô hình dữ liệu tối thiểu có thể chia thành:

| Thực thể | Thuộc tính quan trọng | Vì sao cần tách riêng |
| --- | --- | --- |
| `TemplateDefinition` | `templateId`, `version`, schema, workflow definition, policy requirements | Có thể nâng phiên bản độc lập với operation đang chạy |
| `Service` | `serviceId`, `ownerTeam`, repository, lifecycle, dependencies | Là đối tượng lâu dài trong catalog |
| `Environment` | `serviceId`, `environment`, desired configuration, resource refs | Cho phép một service có nhiều môi trường và cấu hình riêng |
| `Operation` | `operationId`, actor, action, payload hash, status, timestamps | Đại diện cho một yêu cầu và lịch sử thực thi riêng |
| `OperationStep` | step ID, attempt, deadline, error code, checkpoint | Phục hồi sau restart và điều tra partial failure |
| `ResourceBinding` | logical ID, provider, external ID, owner, observed status | Đối chiếu tài nguyên logic với tài nguyên thật |
| `AuditEvent` | actor, action, target, policy decision, correlation ID | Truy vết ai đã yêu cầu, ai đã duyệt và hệ thống đã làm gì |

Hợp đồng event giữa các lớp cần phiên bản hóa; sự kiện nên mang ID tham chiếu ổn định và thông tin cần thiết thay vì sao chép toàn bộ secret hoặc dữ liệu nhạy cảm. Các consumer phải chịu được message trùng, thứ tự khác dự kiến và trạng thái đến muộn. Đồng bộ catalog có thể **eventually consistent**: UI cần phân biệt "đang tạo", "đã tạo nhưng chưa có trong catalog" và "đã sẵn sàng" nếu các hệ thống chưa đồng bộ xong.

**Ownership** cũng phải rõ: ai được phép sửa cấu hình tài nguyên, đội platform hay đội ứng dụng chịu trách nhiệm vận hành, ai duyệt thay đổi nhạy cảm, và quy trình ra sao khi chuyển owner. Không có ranh giới trách nhiệm thì service catalog đẹp vẫn không giải quyết được sự cố vận hành.

## 8. Chính sách và bảo mật chạy xuyên bốn lớp

Các cơ chế bảo vệ không nên bị dồn hết vào màn hình form hoặc một bước cuối workflow. Kiểm soát thường cần đặt ở nhiều điểm:

| Điểm kiểm soát | Ví dụ chính sách | Cơ chế gợi ý |
| --- | --- | --- |
| Khi hiển thị template | Chỉ trình bày profile và environment hợp lệ với nhóm | Filter UX dựa trên quyền đã biết; luôn xác minh ở server |
| API preflight | Team chỉ được yêu cầu tài nguyên của mình; quota chưa vượt | AuthZ, RBAC/ABAC, policy engine, định mức |
| Trước bước thực thi | Phê duyệt production còn hiệu lực; giá dự kiến không vượt hạn mức | Policy recheck trước hành động nhạy cảm |
| Provider boundary | Worker chỉ được cấp quyền trên scope cần thao tác | Workload identity, least privilege, segmentation |
| Sau khi cấp phát | Resource có owner/tag, mã hóa, chính sách backup và TTL phù hợp | Reconciliation, policy-as-code, drift scanning |
| Khi xóa hoặc thay đổi lớn | Ngăn xóa dữ liệu quan trọng ngoài quy trình phê duyệt | Approval gate, dependency check, retention policy |

Các quy tắc này nên được viết thành **policy có thể kiểm thử và đánh giá tự động** khi phù hợp, đồng thời thể hiện lý do từ chối bằng câu chữ người dùng hiểu được. Ví dụ: "Môi trường `production` yêu cầu phê duyệt từ nhóm vận hành" hữu ích hơn lỗi chung `403 Forbidden`. Chi tiết nhạy cảm về hạ tầng hoặc danh tính khác vẫn phải được ẩn.

Không nên cấp token cloud có quyền rộng cho portal, lưu mật khẩu cơ sở dữ liệu trong operation store hoặc đưa giá trị secret vào output workflow. API có thể trả **tham chiếu** đến secret manager; workload ở môi trường đích truy cập bằng cơ chế danh tính phù hợp. Audit log cần che các trường bí mật và có chính sách retention.

## 9. Khả năng vận hành, giám sát và xử lý sự cố

IDP cũng là một dịch vụ production: nếu API nhận request nhưng workflow không chạy, hoặc provider chờ vô hạn, các nhóm phát triển bị chặn. Vì vậy cần quan sát theo cả **hành trình người dùng** và **sức khỏe kỹ thuật**.

| Góc quan sát | Tín hiệu nên theo dõi | Câu hỏi giúp trả lời |
| --- | --- | --- |
| Trải nghiệm | Thời gian từ submit đến resource ready; thời gian đến lần deploy đầu tiên | Người dùng có nhận được kết quả đủ nhanh không? |
| Mức độ tự phục vụ | Tỷ lệ request không cần ticket/phê duyệt thủ công; tỷ lệ dùng template chuẩn | Golden path có thực sự giảm gánh nặng không? |
| Chất lượng workflow | Success/failure rate theo action, template version và bước; thời gian `WAITING_*` | Bước nào thường gây lỗi hoặc chờ lâu? |
| API | Request rate, latency, lỗi 4xx/5xx, số request idempotent bị retry | Cổng vào có ổn định và dễ sử dụng không? |
| Queue / workers | Queue age, backlog, retry count, dead-letter events, worker capacity | Công việc có bị kẹt trước khi đến provider không? |
| Provider | Thời gian cấp phát, rate limit, drift, permission errors theo hệ thống đích | Nút thắt nằm ở nhà cung cấp nào? |
| Sản phẩm nền tảng | Tỷ lệ template bị bỏ dở, ticket hỗ trợ theo bước, phản hồi và mức hài lòng | Cần ưu tiên cải thiện phần trải nghiệm nào? |

Có thể đặt SLO theo action quan trọng, chẳng hạn **tỷ lệ tạo thành công môi trường staging trong một khoảng thời gian xác định**; ngưỡng cụ thể phải được chọn theo dữ liệu thực tế và độ khó từng loại tài nguyên, không lấy một con số chung áp đặt cho mọi workflow.

Về tracing, cần truyền `traceId`/`correlationId` từ portal qua API, queue, orchestrator và adapter. Log có cấu trúc nên gắn `operationId`, `stepId`, `provider`, `resourceLogicalId`, `attempt` và mã lỗi, đồng thời loại trừ dữ liệu nhạy cảm. Dashboard vận hành nên cho phép từ một operation lỗi truy đến bước cụ thể, log provider liên quan, resource đã tạo và runbook xử lý.

### Bảng xử lý một số tình huống lỗi

| Tình huống | Dấu hiệu | Cách xử lý có kiểm soát |
| --- | --- | --- |
| Client gửi lại request sau mất kết nối | Cùng `Idempotency-Key` xuất hiện nhiều lần | Trả operation cũ nếu payload khớp; không tạo resource trùng |
| Queue giao job lặp | Bước `ensure` được gọi ở nhiều attempt | Dùng định danh tài nguyên ổn định, kiểm tra tồn tại và checkpoint |
| Cloud trả `429` | Lỗi rate limit tăng đột ngột | Backoff, giới hạn concurrency, giảm tốc theo provider |
| GitOps manifest đã merge nhưng pod chưa Ready | Operation kẹt ở `WAITING_EXTERNAL` | Quan sát health, deadline, phân biệt lỗi triển khai và lỗi cấp phát |
| Tạo repository xong nhưng database thất bại | Các step thành công/lỗi xen kẽ | Lưu resource binding, đánh dấu partial failure, compensation nếu an toàn |
| Catalog hiển thị thiếu tài nguyên vừa tạo | Target đã Ready, đồng bộ catalog chậm | Retry đồng bộ, thông báo trạng thái rõ, không tạo lại tài nguyên |
| Policy thay đổi trong lúc chờ duyệt | Quyền hoặc quota trước đó không còn hợp lệ | Recheck tại bước nhạy cảm, từ chối có lý do và ghi audit |

## 10. Những quyết định thiết kế quan trọng

### Nên chọn kiến trúc phân lớp thế nào cho quy mô hiện tại?

**Giai đoạn nhỏ:** một backend có module API, catalog, workflow và provider tách theo interface; một database operation và queue bền vững; tích hợp một vài golden path có giá trị cao. Cách này giảm độ phức tạp triển khai và vẫn giữ được ranh giới trách nhiệm.

**Giai đoạn lớn:** khi số action, tenant, cluster và cloud tăng, có thể tách workflow workers theo loại workload, tách adapter theo miền kỹ thuật, bổ sung policy service tập trung, hệ thống event và quan sát đa tenant. Chỉ nên tách khi có nhu cầu mở rộng, quyền vận hành hoặc vòng đời phát hành khác nhau rõ ràng.

Các quyết định cần trả lời trước khi triển khai:

1. **Tài nguyên được sở hữu ở đâu?** GitOps, Terraform state, cloud controller hay API trực tiếp? Tránh hai cơ chế cùng sửa một thuộc tính.
2. **Khi nào action được coi là xong?** Sau khi submit cấu hình, sau khi provider phản hồi, hay sau readiness thực tế?
3. **Retry có an toàn không?** Bước nào phải có stable ID, kiểm tra tồn tại hoặc compensation?
4. **Ai chịu trách nhiệm khi lỗi?** Nhóm platform, nhóm sản phẩm hay hệ thống provider; thông tin nào được đưa cho từng bên?
5. **Chính sách được áp ở đâu?** Quyền người dùng, quyền worker, quota, approval, audit và kiểm tra drift phối hợp ra sao?
6. **Làm thế nào biết IDP tốt hơn?** Đo thời gian, tỷ lệ hoàn tất tự phục vụ, hỗ trợ thủ công và chất lượng trải nghiệm trước/sau khi ra mắt.

### Các lỗi kiến trúc dễ gặp

- **Portal gọi trực tiếp cloud API bằng quyền người dùng:** khó kiểm soát quota, audit, phiên bản quy trình và chia sẻ logic giữa các kênh.
- **API chờ toàn bộ công việc hoàn tất rồi mới phản hồi:** dễ timeout, khó retry và khó cho người dùng theo dõi tiến trình.
- **Workflow chứa SDK riêng của mọi provider:** thay đổi cloud làm ảnh hưởng toàn bộ quy trình; khó kiểm thử và thay adapter.
- **Chỉ lưu cờ `success/fail` cuối cùng:** không xác định được step đã cấp tài nguyên và không thể khôi phục an toàn sau sự cố.
- **Coi catalog là nguồn trạng thái runtime duy nhất:** người dùng có thể nhìn thấy trạng thái cũ và quyết định sai.
- **Tự động rollback mọi partial failure:** có nguy cơ xóa dữ liệu hoặc tài nguyên vẫn đang được sử dụng.
- **Đo số lượng template thay cho trải nghiệm:** nhiều template không đồng nghĩa với thời gian tạo dịch vụ ngắn hơn hoặc ít ticket hỗ trợ hơn.

## 11. Bài tập thiết kế kiến trúc

**Tình huống:** Một nhóm muốn thêm golden path "Tạo môi trường preview cho pull request". Môi trường có namespace Kubernetes, database thử nghiệm, URL riêng, tự hủy sau 72 giờ; giới hạn tối đa ba môi trường đang hoạt động cho mỗi team.

Hãy phác thảo thiết kế theo bốn lớp:

1. **Giao diện:** người dùng cần cung cấp dữ liệu nào? Làm sao thể hiện chi phí, TTL và trạng thái đến khi URL hoạt động?
2. **API:** schema của request, quyền theo team, kiểm tra quota, idempotency và cách trả operation ID là gì?
3. **Orchestrator:** các bước phụ thuộc nhau ra sao, lỗi database xử lý thế nào, ai thực hiện việc thu hồi sau 72 giờ, và nếu người dùng yêu cầu tạo lại thì chuyện gì xảy ra?
4. **Provider:** adapter nào tạo namespace, database, DNS và GitOps config? Resource ID/tag/owner/expiry được lưu ở đâu?

**Tiêu chí tự kiểm tra:** thiết kế phải xử lý được việc gửi lặp yêu cầu, worker restart, database được tạo nhưng DNS thất bại, quota thay đổi trong lúc tác vụ chạy và lịch dọn môi trường vẫn hoạt động khi portal không có người mở. Có thể kiểm chứng thành công qua thời gian từ yêu cầu đến URL Ready, tỷ lệ tự hủy đúng hạn và số trường hợp phải nhờ nhóm platform can thiệp.

## 12. Ghi nhớ

Phân lớp IDP là cách tạo **ranh giới trách nhiệm rõ ràng** cho một sản phẩm dành cho nhà phát triển. Portal giúp họ hiểu và yêu cầu dịch vụ; API xác minh quyền, lưu ý định và cung cấp hợp đồng ổn định; orchestrator đưa yêu cầu qua các bước có thể phục hồi; provider chuyển đặc tả thành tài nguyên có thật và quan sát kết quả. Service catalog, template, policy, audit và đo lường trải nghiệm kết nối các lớp này thành một hệ thống có thể vận hành. Khi các ranh giới được thiết kế tốt, nhóm phát triển nhận được một lộ trình tự phục vụ nhất quán, còn nhóm platform có thể thay đổi công cụ hạ tầng bên dưới mà không làm vỡ trải nghiệm ấy.
