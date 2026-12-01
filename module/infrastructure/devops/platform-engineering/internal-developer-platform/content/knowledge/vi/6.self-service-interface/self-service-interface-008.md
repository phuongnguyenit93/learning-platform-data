# Thiết kế đường dẫn đến tài liệu, log và hỗ trợ có ngữ cảnh

## 1. Khi self-service bị gián đoạn, người dùng phải đi đâu?

Giả sử một developer dùng **Internal Developer Platform (IDP)** để cấp một PostgreSQL database cho dịch vụ `orders-api` trên staging. Sau khi gửi yêu cầu, portal thông báo:

> Không thể hoàn tất bước thiết lập quyền kết nối. Mã thao tác: `op-2042`.

Ngay bên dưới chỉ có nút **Documentation**, dẫn tới trang chủ kho tài liệu dài hàng trăm bài. Developer phải tự tìm xem database đã tạo hay chưa, log ở đâu, ai chịu trách nhiệm service binding và làm thế nào xin hỗ trợ. Dù IDP có đủ tài liệu và observability, trải nghiệm vẫn **không thực sự tự phục vụ**.

Một giao diện hữu ích phải đưa người dùng tới **đúng tri thức, bằng chứng và người có thể giúp** tại thời điểm họ cần:

- **Tài liệu:** giải thích tác vụ hoặc lỗi hiện tại, với phiên bản template và môi trường phù hợp.
- **Log, trace, metrics:** chỉ tới quan sát thực tế của đúng service/resource/operation, trong khoảng thời gian liên quan.
- **Hỗ trợ:** chuyển đủ ngữ cảnh chẩn đoán được phép chia sẻ tới nhóm chịu trách nhiệm, không bắt người dùng mô tả lại toàn bộ hành trình.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** hỗ trợ lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai theo golden paths; tích hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và các chỉ số trải nghiệm developer. Vì vậy, **giao diện tự phục vụ** cần một hệ thống điều hướng theo ngữ cảnh (*contextual navigation*) chứ không phải tập hợp liên kết tĩnh.

**Nguyên tắc cốt lõi:** người dùng đang ở đâu, làm gì, với đối tượng nào, đã gặp trạng thái/lỗi gì thì các liên kết được đề xuất phải tương ứng với thông tin đó. Đường dẫn phải **mở được, có quyền truy cập đúng, có nội dung hiện hành và dẫn tới bước tiếp theo có thể hành động**.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Thiết kế các liên kết tài liệu, log và hỗ trợ theo hành trình developer.
2. Định nghĩa **context contract** gồm service, environment, operation, lỗi, phiên bản và thời gian.
3. Phân biệt tài liệu hướng dẫn, API reference, policy, runbook, activity history, log, trace và metrics.
4. Tạo deep link bền vững, có phân quyền, chống lộ thông tin và có phương án dự phòng khi đích không khả dụng.
5. Chuyển tiếp ngữ cảnh qua portal, CLI, API, Git/PR và ticket hỗ trợ.
6. Kiểm thử khả năng tìm được câu trả lời và đo thời gian developer tự phục hồi khi gặp trở ngại.

## 2. Đặt việc cần hoàn thành lên trước "thư viện liên kết"

Developer không tìm tài liệu vì thích đọc tài liệu; họ cần hoàn thành công việc. Hãy bắt đầu từ **job to be done**:

- "Tôi muốn tạo một service REST chuẩn nhưng chưa biết template nào phù hợp."
- "Tôi muốn xin database mà không biết chọn profile nào."
- "Tôi đã gửi yêu cầu và muốn biết khi nào tài nguyên sử dụng được."
- "Tôi thấy lỗi policy hoặc quota và muốn sửa ngay."
- "Deployment của tôi unhealthy, cần tìm log và runbook."
- "Tôi cần quyền production hoặc ngoại lệ bảo mật."
- "Tôi đã thử khôi phục nhưng vẫn thất bại; cần nhờ đúng nhóm hỗ trợ."

Mỗi tình huống cần một **đích đến ưu tiên**, không nhất thiết là cùng một trang.

| Câu hỏi tại thời điểm sử dụng | Đích đến nên ưu tiên | Vì sao |
| --- | --- | --- |
| "Tôi chọn capability nào?" | Hướng dẫn use case, service catalog, template description | Giúp chọn trước khi tạo |
| "Trường này có nghĩa gì?" | Giải thích cạnh trường, ví dụ hợp lệ, policy liên quan | Không buộc rời form |
| "Sẽ tạo gì và tốn bao nhiêu?" | Preview/plan, cost breakdown, giới hạn capability | Giúp quyết định có hiểu biết |
| "Tại sao bị từ chối?" | Lỗi domain + policy/rule có thể xem + cách khắc phục | Sửa đúng nguyên nhân |
| "Yêu cầu đã đến đâu?" | Operation timeline, approval/PR và next action | Không nhầm đã nhận với READY |
| "Tài nguyên có khỏe không?" | Resource status, dashboard, health checks | Đọc thực tế vận hành |
| "Bước nào bị lỗi?" | Timeline theo step → log/trace đã lọc → runbook | Giảm thời gian chẩn đoán |
| "Tôi không tự sửa được" | Hỗ trợ đúng owner, có ngữ cảnh và mức ảnh hưởng | Tránh chuyển ticket vòng quanh |

**Chỉ đặt liên kết khi nó giải quyết được câu hỏi ở bước đó.** Một menu toàn cục "Docs / Logs / Support" vẫn hữu ích, nhưng không thay thế những đường dẫn mang ngữ cảnh nằm ngay cạnh quyết định hoặc vấn đề.

## 3. Ba tầng hỗ trợ: hiểu, kiểm chứng, giải quyết

Có thể mô hình hóa trải nghiệm tự phục vụ thành ba tầng tăng dần về độ chuyên sâu.

### Tầng 1 — Giải thích và hướng dẫn

Dùng cho trường hợp developer chưa biết nên làm gì. Ví dụ:

- Nội dung giải thích ngay trong form.
- Golden path "Tạo service REST".
- Hướng dẫn kết nối PostgreSQL bằng workload identity.
- Trang về profile, quota, dữ liệu và vòng đời.
- API/CLI reference theo phiên bản.

Tài liệu phải trả lời **quyết định hiện tại** chứ không yêu cầu hiểu toàn bộ kiến trúc.

### Tầng 2 — Chứng cứ trạng thái thực tế

Dùng khi đã có request/resource/deployment và người dùng cần biết **điều gì đang xảy ra**:

- Operation timeline và failed step.
- Resource health và deployment status.
- Logs theo service, environment, operation, time window.
- Traces, metrics, error budget, events và PR checks.
- Runbook khắc phục lỗi đã được xác định.

Dữ liệu phải được chọn đúng context và thời gian, không mở dashboard trống khiến user phải tự thêm hàng loạt filter.

### Tầng 3 — Hỗ trợ có ngữ cảnh

Khi lỗi vượt phạm vi tự sửa:

- Hiển thị **đầu mối chịu trách nhiệm** theo capability/service/error type.
- Có mẫu yêu cầu hỗ trợ kèm service ID, operation ID, error code, bước thất bại và tác động.
- Cho người dùng kiểm tra thông tin sẽ chia sẻ; loại bỏ secret.
- Liên kết ticket/incident trở lại operation, giúp tiếp tục theo dõi và tránh báo lặp.

~~~mermaid
flowchart TD
    Problem["Developer cần hoàn thành một tác vụ"] --> Context["Nhận diện service + action + environment + state"]
    Context --> Help["Hướng dẫn theo ngữ cảnh"]
    Help --> Fixed{"Đã giải quyết?"}
    Fixed -- "Có" --> Continue["Tiếp tục golden path"]
    Fixed -- "Chưa" --> Evidence["Operation, log, trace, metrics"]
    Evidence --> Recovery{"Có hành động khắc phục an toàn?"}
    Recovery -- "Có" --> Continue
    Recovery -- "Không" --> Support["Hỗ trợ với context đã kiểm soát quyền"]
    Support --> History["Liên kết ticket và lịch sử operation"]
~~~

Đây là **mô hình điều hướng**, không phải quy định user bắt buộc thử toàn bộ log trước khi được hỗ trợ. Trường hợp production outage hoặc sự cố bảo mật nghiêm trọng có thể cần escalation ngay theo quy trình tổ chức.

## 4. Hợp đồng ngữ cảnh (context contract) là nền móng

Để tạo liên kết chính xác, portal phải biết không chỉ "user đang ở trang gì" mà cả **đối tượng, hành động, trạng thái và bằng chứng hiện có**.

Một context object minh họa:

~~~yaml
apiVersion: idp.example.internal/v1
kind: SupportContext
service:
  id: team-commerce/orders-api
  owner: team-commerce
environment:
  id: staging
capability:
  id: managed-relational-database
  templateVersion: "2.1"
request:
  id: req-2042
operation:
  id: op-2042
  type: database.provision
  state: FAILED
  failedStep: configure-service-binding
resource:
  id: team-commerce/staging/orders-db
error:
  code: SERVICE_BINDING_FAILED
observability:
  correlationId: corr-2042
  traceId: trace-example-2042
  occurredAt: "2026-12-01T08:04:00Z"
  timeWindow:
    from: "2026-12-01T07:59:00Z"
    to: "2026-12-01T08:09:00Z"
git:
  sourceRevision: abc123
  changeRef: PR-42
~~~

Tất cả định danh, timestamp và phiên bản trên **chỉ minh họa mô hình**, không đại diện cho hệ thống thực tế. Một request đơn giản có thể không có trace ID hoặc PR; những trường không tồn tại cần được bỏ qua hoặc thể hiện là chưa có, không tự bịa giá trị.

### Những thuộc tính quan trọng

| Nhóm | Tác dụng khi tạo link |
| --- | --- |
| `service.id` và owner | Tìm tài liệu, runbook, dashboard, nhóm hỗ trợ |
| `environment.id` | Giữ đúng namespace, cluster, policy tier và ranh giới quyền |
| `capability.id` / template version | Chọn tài liệu và troubleshooting phù hợp |
| `request.id` / `operation.id` | Điều hướng tới lịch sử chính xác |
| `operation.state` / failed step | Chọn hướng dẫn phục hồi đúng giai đoạn |
| `resource.id` | Mở đúng tài nguyên hoặc trạng thái thực |
| `error.code` | Ánh xạ tới giải thích và remediation |
| `correlationId` / `traceId` | Khoanh vùng bằng chứng vận hành |
| Khoảng thời gian | Không mở hàng ngày log không liên quan |
| PR/commit/revision | Liên kết thay đổi mong muốn và rollout thực tế |
| Danh tính người xem | Quyết định link nào được hiện và dữ liệu nào được phép truy xuất |

**Phân biệt context với authorization.** Có operation ID hoặc trace ID không có nghĩa người dùng được đọc toàn bộ log. Mỗi hệ thống đích phải thực thi quyền riêng và lọc dữ liệu theo actor.

## 5. Hành trình người dùng quyết định loại liên kết nào xuất hiện

Một lỗi UX phổ biến là đặt sẵn mọi liên kết ở mọi trang. Cách hiệu quả hơn là **contextual affordance**: hiển thị lựa chọn đúng ở nơi người dùng có thể hành động.

| Giai đoạn | Liên kết được ưu tiên | Tránh |
| --- | --- | --- |
| Chọn template | Hướng dẫn mục đích, hạn chế, ví dụ service đã dùng | Đưa thẳng link Terraform provider docs |
| Điền form | Trợ giúp ngay cạnh trường, ví dụ, policy field | Mở một FAQ tổng hợp không biết trường nào |
| Preview | Quota/cost assumptions, policy và tác động cụ thể | Một link "Learn more" không rõ đích |
| Submit accepted | Operation timeline, service activity, cách quay lại | Nút "View logs" khi chưa có log |
| Chờ approval | PR/reviewer, chính sách phê duyệt, cách bổ sung context | Runbook provisioning khi chưa bắt đầu |
| Provisioning | Bước hiện tại, timeline, thông tin chờ | Hướng dẫn sử dụng resource chưa READY |
| Failed | Error guide, log/trace đã lọc, retry/repair và support | Link tới logs toàn hệ thống từ 24 giờ qua |
| READY | Quickstart sử dụng, secret binding, dashboard, runbook vận hành | Tài liệu "Cách tạo" như hành động chính |
| DEGRADED | Health detail, alert, log/trace, runbook và on-call khi cần | Gắn nhãn lỗi provisioning cũ làm lỗi hiện tại |
| Decommission | Retention/backup, tác động, cleanup status, audit | Hướng dẫn tạo tài nguyên mới |

Cùng một capability nhưng trạng thái khác nhau thì liên kết khác nhau. Ví dụ "database được tạo" không có nghĩa developer cần mở tài liệu migration ngay; nếu service binding FAILED, đường khắc phục binding phải nổi bật trước.

## 6. Kiến trúc điều hướng: từ context đến các đích tin cậy

Nên phân tách **quyết định sẽ giới thiệu link nào** khỏi **cách render link ở portal/CLI/API/Git**.

~~~mermaid
flowchart TD
    Portal["Portal / Form / Timeline"] --> Resolver["Contextual Link Resolver"]
    CLI["CLI"] --> Resolver
    API["Platform API"] --> Resolver
    PR["PR checks / GitOps"] --> Resolver
    Resolver --> Context["Service + operation + error context"]
    Resolver --> Catalog["Service & capability catalog"]
    Resolver --> Policy["Authorization + link policy"]
    Resolver --> Docs["Docs / Runbook registry"]
    Resolver --> Obs["Observability link adapter"]
    Resolver --> Routing["Support routing directory"]
    Docs --> Result["Structured links + relevance + visibility"]
    Obs --> Result
    Routing --> Result
    Policy --> Result
    Result --> Portal
    Result --> CLI
    Result --> API
    Result --> PR
~~~

Đây là **kiến trúc logic tham khảo**. Không nhất thiết xây một microservice riêng tên Link Resolver. Hệ thống có thể bắt đầu bằng một thư viện/endpoint trung tâm rồi mở rộng. Điều quan trọng là các quy tắc tạo link, phân quyền, mapping error code và fallback được quản lý thống nhất.

### Trách nhiệm từng lớp

1. **Context collector:** gom canonical ID từ service catalog, operation store và runtime; không chỉ tin query parameters của client.
2. **Link resolver:** chọn loại link theo capability/action/state/error và ưu tiên kết quả.
3. **Docs/runbook registry:** giữ tài liệu có version, owner, đường dẫn canonical và policy.
4. **Observability adapter:** tạo truy vấn log/trace/metrics theo service, environment, operation, thời gian.
5. **Support router:** chọn đội xử lý dựa vào capability owner, service owner, error domain và mức độ ảnh hưởng.
6. **Authorization:** quyết định có hiển thị link/context không; hệ thống đích tiếp tục thực thi quyền khi truy cập.
7. **Presenter:** portal dùng nhãn/nút, CLI dùng URL và hướng dẫn terminal, API trả JSON, PR thêm check/comment phù hợp.

**Đừng để frontend tự ghép URL bằng tên hiển thị chưa được chuẩn hóa.** Một service có tên "Orders API" có thể có canonical ID `team-commerce/orders-api`; log và runbook phải dựa trên ID chuẩn, tránh trỏ nhầm tài nguyên.

## 7. Phân loại tài liệu để mỗi link dẫn tới đúng câu hỏi

Không có một tài liệu duy nhất giải quyết mọi vấn đề. Nên tổ chức kiến thức theo **vai trò sử dụng**.

| Loại tài liệu | Câu hỏi điển hình | Khi nên dẫn |
| --- | --- | --- |
| **Concept / overview** | Capability này là gì, khác lựa chọn khác thế nào? | Khám phá catalog và onboarding |
| **Golden-path tutorial** | Làm lần đầu từ đầu đến kết quả ra sao? | Trước và trong quy trình tạo |
| **How-to guide** | Thực hiện một tác vụ cụ thể thế nào? | Sau READY hoặc khi cần thao tác tiếp |
| **Reference** | Schema, tham số, API/CLI, enum có nghĩa gì? | Tại field, manifest, code example |
| **Policy / guardrail** | Vì sao bị giới hạn, khi nào cần phê duyệt? | Preview và `POLICY_DENIED` |
| **Troubleshooting guide** | Lỗi mã X có những nguyên nhân phổ biến nào? | Khi operation hoặc validation thất bại |
| **Runbook** | Điều tra và khôi phục có kiểm soát ra sao? | Khi có sự cố/operation FAILED |
| **Operational guide** | Backup, rotate, upgrade, rollback, decommission thế nào? | Quản lý resource đã tạo |
| **Service-specific docs** | Owner, dependency, SLO, dashboard, contact? | Trang service và incident |
| **Change history / ADR** | Vì sao lựa chọn thiết kế hiện tại được áp dụng? | Khi phân tích giới hạn hoặc ngoại lệ |

Một trang "database overview" không thay thế runbook cho `SERVICE_BINDING_FAILED`. Một runbook hướng operator có thể chứa lệnh đặc quyền; người dùng không đủ quyền chỉ nên thấy phần diễn giải/đường hỗ trợ phù hợp.

### Kỹ thuật viết đường dẫn theo tác vụ

**Kém:** "Xem tài liệu".

**Tốt:** "Cách kết nối PostgreSQL từ workload identity", "Giải thích giới hạn storage của staging", "Khắc phục lỗi service binding" hoặc "Xem hướng dẫn rollback deployment".

Tên link mô tả **điều người dùng sẽ nhận được**. Nếu link mở tab mới hoặc chuyển qua công cụ cần đăng nhập, giao diện nên thông báo khi tác động đến việc tiếp tục tác vụ.

## 8. Metadata tài liệu: không chỉ là đường URL

Muốn tự động chọn link, cần một registry ánh xạ tài liệu tới đối tượng và tình huống.

Ví dụ metadata giả định:

~~~yaml
id: runbook.database.service-binding-failed
kind: troubleshooting
title: "Khắc phục lỗi kết nối database với service"
owner: platform-data
canonicalUrl: "/docs/runbooks/database/service-binding-failed"
appliesTo:
  capability: managed-relational-database
  errorCodes:
    - SERVICE_BINDING_FAILED
    - TARGET_IDENTITY_NOT_READY
  workflowSteps:
    - configure-service-binding
  environments:
    - dev
    - staging
    - production
  templateVersionRange: ">=2.0 <3.0"
audience:
  - developer
  - platform-operator
visibility: internal-authenticated
review:
  status: current
  reviewedAt: "2026-11-15"
fallback:
  - "/docs/databases/troubleshooting"
~~~

Các field như `templateVersionRange` và `visibility` là **schema minh họa**, không phải tiêu chuẩn chung. Nếu tạo cơ chế thật, cần công bố kiểu version range, inheritance, permissions, ownership và cách fallback.

### Quy tắc chọn tài liệu

Có thể xếp ưu tiên theo:

1. Khớp **error code + failed step + capability version**.
2. Khớp **capability + action/state + environment**.
3. Khớp **service/template**.
4. Trang troubleshooting tổng quát.
5. Trung tâm tài liệu hoặc hỗ trợ có thể điều hướng tiếp.

Khi không có link chính xác, nên báo **chưa có hướng dẫn chuyên biệt cho lỗi này** và đưa fallback được duy trì. Không suy đoán URL từ tên error code rồi để user gặp 404.

### Versioning và tính phù hợp

Nếu developer dùng template `2.1` nhưng tài liệu mặc định nói về `3.0`, hướng dẫn có thể sai. Link resolver nên chọn đúng phiên bản khi có, hoặc đánh dấu "bài hướng dẫn dành cho phiên bản mới hơn, cần kiểm tra tương thích" khi không có tài liệu chính xác.

## 9. Thiết kế tài liệu như một phần của vòng đời capability

Khi nhóm platform phát hành một golden path mới, **khả năng hỗ trợ và tài liệu** cũng phải đi cùng phiên bản ấy.

Một capability có thể cần:

- Mô tả trường hợp phù hợp/không phù hợp và điều kiện sử dụng.
- Input schema, defaults và các giá trị được hỗ trợ.
- Cách tạo, sử dụng, sửa, nâng cấp và thu hồi.
- Ownership, SLO, giới hạn quota và phương thức tính phí nếu có.
- Quickstart sau khi resource READY.
- Những error codes phổ biến cùng remediation.
- Dashboard/log/trace paths cho resource tạo theo template.
- Runbook tự phục hồi và escalation path.
- Changelog/cảnh báo deprecation.

### Quy trình duy trì

| Thay đổi | Kiểm tra tài liệu/link cần làm |
| --- | --- |
| Tăng version template | Cập nhật ví dụ, input, outputs và mapping version |
| Đổi tên error code | Giữ alias/redirect hoặc thay mapping resolver |
| Chuyển observability provider | Cập nhật adapter URL, không thay mọi trang portal |
| Đổi đội phụ trách capability | Cập nhật owner/support route ở registry |
| Thay policy production | Cập nhật hướng dẫn quyền và approval |
| Đổi đường dẫn tài liệu | Redirect từ canonical URL cũ khi khả thi |
| Ngừng capability | Giữ hướng dẫn migration/decommission và trạng thái hỗ trợ |

Nên đặt **owner, last-reviewed và dấu hiệu nội dung hiện hành**. Một link mở được nhưng nội dung không còn đúng có thể nguy hiểm hơn link 404, đặc biệt với hướng dẫn thao tác production.

## 10. Liên kết sâu (deep link) phải chính xác, bền vững và có thể chia sẻ an toàn

Một deep link là đường dẫn tới **đúng trạng thái hoặc tài nguyên đã chọn** chứ không phải trang chủ của công cụ.

Ví dụ:

- `/services/team-commerce/orders-api` — service detail trong catalog.
- `/operations/op-2042` — timeline của một yêu cầu.
- `/operations/op-2042?step=configure-service-binding` — bước đang lỗi, nếu ứng dụng hỗ trợ.
- `/docs/runbooks/database/service-binding-failed` — runbook liên quan.
- `/deployments/dep-42` — deployment cụ thể.

Đây là URL **minh họa tương đối**. Triển khai thực phải thống nhất route, kiểm tra định danh và quyền, đồng thời hỗ trợ thay đổi tên service mà không làm mất liên kết lịch sử.

### Các quy tắc kỹ thuật

1. Dùng **canonical IDs** đã chuẩn hóa, không tạo URL bằng display name.
2. Tên route và link type có version/cam kết tương thích phù hợp.
3. Encode tham số đường dẫn và query đúng cách; không nối chuỗi thiếu kiểm soát.
4. Hạn chế query param chỉ chứa **bộ lọc hoặc định danh không nhạy cảm**.
5. Không đặt access token, password, secret, private connection string vào URL.
6. Đích phải tự kiểm tra authorization; deep link **không phải quyền truy cập**.
7. Không chấp nhận redirect đến domain tùy ý từ input người dùng, tránh *open redirect*.
8. Với link bên ngoài IDP, dùng allowlist các observability/docs/support hosts tin cậy.
9. Giữ thông báo và fallback nếu người xem thiếu quyền hoặc tài nguyên không còn tồn tại.
10. Với link trỏ tới log có retention ngắn, ghi rõ giới hạn thời gian và cung cấp đường điều tra thay thế.

### Link để chia sẻ với đồng nghiệp

Một link operation nên dùng được với **người có quyền xem operation**, không chỉ người gửi ban đầu. Khi user copy link để hỏi operator, link vẫn trỏ đúng đối tượng; operator có thể thấy phần diagnostics nhiều hơn theo quyền riêng.

Không dùng URL chứa signed token dài hạn chỉ để người khác mở không cần xác thực. Nếu có cơ chế chia sẻ có thời hạn, phải có chính sách rõ về phạm vi, expiry, revoke và audit.

## 11. Đừng nhầm activity timeline, logs, traces và metrics

Trong trải nghiệm IDP, **đường dẫn tới bằng chứng** phải chọn đúng loại dữ liệu.

| Nguồn | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Activity/operation timeline** | Workflow đã đi qua bước nào, ai/điều gì đang chờ? | `configure-service-binding` FAILED |
| **Application logs** | Ứng dụng ghi nhận gì trong một khoảng thời gian? | Lỗi kết nối database trong `orders-api` |
| **Platform/controller logs** | Thành phần provision/reconcile thực thi ra sao? | Lỗi API cấp IAM binding |
| **Distributed traces** | Request đi qua service/dependency nào, ở span nào? | Request API chậm vì database call |
| **Metrics/dashboards** | Tỷ lệ lỗi, latency, resource usage và xu hướng? | Pod readiness thấp, CPU tăng |
| **Kubernetes/cloud events** | Control plane báo điều kiện hay lịch trình nào? | ImagePullBackOff, quota, scheduling |
| **Audit events** | Ai yêu cầu/phê duyệt/thay đổi với quyền nào? | PR review hoặc grant IAM |
| **Runbook** | Có thể chẩn đoán/khắc phục theo bước nào? | Quy trình restore hoặc retry binding |

Một sự cố người dùng nhìn thấy "request tạo resource đang chờ approval" chủ yếu cần **operation timeline và PR link**, không phải application logs. Một deployment `READY` nhưng latency tăng cần **metrics và traces**, không chỉ lịch sử tạo deployment.

### Chọn loại bằng chứng theo lỗi

~~~mermaid
flowchart TD
    Issue["Vấn đề đang quan sát"] --> Type{"Loại vấn đề?"}
    Type -- "Chưa rõ tiến độ" --> Timeline["Operation timeline"]
    Type -- "Validation/policy" --> Policy["Rule explanation / policy docs"]
    Type -- "Provision step failed" --> PlatformLogs["Step events + platform logs"]
    Type -- "Runtime unhealthy" --> Runtime["Metrics + workload events + logs"]
    Type -- "Request lỗi/chậm" --> Traces["Trace + request logs"]
    Type -- "Thay đổi không rõ nguồn" --> Audit["Audit + PR/commit"]
    PlatformLogs --> Runbook["Runbook và next actions"]
    Runtime --> Runbook
    Traces --> Runbook
    Policy --> Runbook
    Runbook --> Support["Hỗ trợ nếu không tự sửa được"]
~~~

Sơ đồ mô tả thứ tự thông tin thường hữu ích; không phải sự cố nào cũng có trace hay log. Nếu thiếu telemetry, hệ thống cần nói rõ và cung cấp phương án điều tra khác.

## 12. Tạo liên kết log đúng service, môi trường và khoảng thời gian

Một nút **Xem log** hữu ích phải mở nơi có dữ liệu liên quan; nếu không user phải làm lại công việc xác định service, cluster, time range và filter.

### Ngữ cảnh để tạo truy vấn log

- **Service ID**: `team-commerce/orders-api`.
- **Environment**: `staging`.
- **Operation ID**: `op-2042`.
- **Step ID**: `configure-service-binding`.
- **Correlation ID**: `corr-2042`.
- **Resource ID**: `team-commerce/staging/orders-db`.
- **Thời điểm lỗi**: `2026-12-01T08:04:00Z`.
- **Time window**: ví dụ từ 5 phút trước đến 5 phút sau lỗi.
- **Signal source**: workload application, platform controller hoặc cloud events.

Một truy vấn log minh họa, **không phải cú pháp bắt buộc của một vendor**, có thể có ý nghĩa:

~~~text
service.id = "team-commerce/orders-api"
AND environment = "staging"
AND operation.id = "op-2042"
AND step.id = "configure-service-binding"
AND timestamp BETWEEN "2026-12-01T07:59:00Z"
                  AND "2026-12-01T08:09:00Z"
~~~

Không phải hệ thống logging nào cũng lưu đủ trường. Một adapter cần biết **field mapping thực tế** và khả năng truy vấn của backend; nếu không có `operation.id` trong application logs, có thể dùng correlation ID, resource ID hoặc time window, đồng thời nói rõ giới hạn.

### Gợi ý thời gian

- Với operation FAILED: dùng **thời điểm failed step** và khoảng đệm phù hợp.
- Với lỗi request cụ thể: dùng **trace/request timestamp**.
- Với resource DEGRADED: dùng **khoảng thời gian xảy ra cảnh báo**.
- Với lỗi xảy ra nhiều giờ trước: không mặc định mở "15 phút gần nhất".
- Với log chưa có vì retention: báo điều đó, đưa audit/timeline hoặc support alternative.

**Không tự tạo link tới "last 1 hour"** khi user đang điều tra operation thất bại hôm qua. Time context là một phần của chất lượng liên kết.

## 13. Trace, correlation ID và quan hệ với operation ID

Một **operation ID** giúp theo dõi workflow nghiệp vụ. **Trace ID** giúp theo dõi một luồng thực thi phân tán trong hệ thống observability. Hai định danh không nhất thiết giống nhau.

| Định danh | Mục tiêu | Vòng đời thường thấy |
| --- | --- | --- |
| `requestId` | Nhận diện ý định đã được ghi nhận | Từ submit đến audit |
| `operationId` | Nhận diện workflow và lịch sử xử lý | Có thể kéo dài nhiều phút/giờ |
| `correlationId` | Kết nối logs/events/requests của một hành trình | Theo quy ước nền tảng |
| `traceId` | Nhận diện distributed trace | Gắn với một trace/span graph cụ thể |
| `resourceId` | Nhận diện tài nguyên tạo ra hoặc bị thay đổi | Có thể sống lâu hơn operation |
| `deploymentId`/commit | Nhận diện một lần triển khai và revision | Theo lịch sử rollout |

### Luồng bất đồng bộ cần truyền correlation có chủ đích

Một request HTTP ngắn có thể khởi tạo workflow kéo dài hàng chục phút. Các job, message, callback và controller ở các thời điểm khác nhau không nhất thiết thuộc **cùng một trace liên tục**. Có thể dùng trace context cho các lời gọi trực tiếp và **span links**, cùng `operationId`/`correlationId` để nối các bước bất đồng bộ.

~~~mermaid
sequenceDiagram
    participant UI as Portal
    participant API as Platform API
    participant Queue as Work queue
    participant Worker as Provisioner
    participant Obs as Observability
    UI->>API: Create request (submissionId)
    API-->>UI: operationId = op-2042
    API->>Queue: Enqueue with operationId + correlationId
    Queue->>Worker: Deliver job with context
    Worker->>Obs: Logs/spans annotated with operationId
    Worker->>API: Update operation step
    UI->>API: GET op-2042
    API-->>UI: Status + permitted observability links
~~~

Nếu dùng W3C Trace Context (như `traceparent`), vẫn cần cân nhắc **trust boundary, kích thước, dữ liệu cá nhân và bảo mật** của propagated context. Không đưa token hay thông tin nhạy cảm vào baggage/metadata chỉ để tiện lọc log.

### Structured logging minh họa

~~~json
{
  "timestamp": "2026-12-01T08:04:00Z",
  "level": "ERROR",
  "component": "database-binding-controller",
  "serviceId": "team-commerce/orders-api",
  "environment": "staging",
  "operationId": "op-2042",
  "stepId": "configure-service-binding",
  "attempt": 2,
  "resourceId": "team-commerce/staging/orders-db",
  "correlationId": "corr-2042",
  "errorCode": "TARGET_IDENTITY_NOT_READY",
  "message": "Workload identity was not ready for binding"
}
~~~

Đây là ví dụ các trường nên có khi được phép; **không đưa secret, connection string có credential, token hoặc nội dung dữ liệu ứng dụng** vào log.

## 14. Mối quan hệ giữa trạng thái lỗi và runbook

Một runbook tốt trả lời **điều kiện nào cần kiểm tra, bước nào an toàn để làm, và khi nào phải dừng/escalate**. Chỉ dẫn "thử khởi động lại" không đủ cho resource production hoặc dữ liệu.

### Khung nội dung runbook cho một error code

1. **Mã và mô tả:** ví dụ `TARGET_IDENTITY_NOT_READY`.
2. **Phạm vi áp dụng:** capability, version, môi trường, loại resource.
3. **Triệu chứng:** operation ở bước nào, resource có thể tồn tại một phần không.
4. **Tác động:** tài nguyên dùng được chưa, có ảnh hưởng production/dữ liệu hay không.
5. **Điều kiện tiên quyết:** cần quyền nào để xem log hoặc retry.
6. **Điểm kiểm tra:** operation status, service identity, policy, failed step, log/trace.
7. **Cách khắc phục self-service:** nếu có và được phê chuẩn, ví dụ thử lại riêng bước binding.
8. **Các thao tác cần reviewer/operator:** cấp quyền, thay policy, cleanup hoặc restore.
9. **Dừng và escalation:** khi resource state không rõ, lỗi lặp quá số lần hoặc có nguy cơ mất dữ liệu.
10. **Xác minh phục hồi:** tiêu chí resource READY, connection check và audit.

### Đừng chuyển mọi lỗi tới runbook của operator

Developer cần **hướng dẫn ở mức hành động được phép**. Nếu họ không có quyền chạy lệnh controller, runbook có thể chỉ tới operation link và mẫu support. Chi tiết vận hành đặc quyền thuộc phần operator được kiểm soát truy cập.

Runbook cũng nên phân biệt **triệu chứng hiện tại** với **hướng dẫn chung**: một database provider `available` nhưng service binding FAILED cần kiểm tra quyền kết nối trước khi xem hướng dẫn tăng storage.

## 15. Portal: đặt link tại đúng vị trí, với thứ tự ưu tiên rõ ràng

Một mẫu UI thường đủ:

1. **Trạng thái và đối tượng:** action, target, environment, operation ID.
2. **Mô tả vấn đề hoặc mốc hiện tại:** câu ngắn giúp hiểu.
3. **Hành động chính (primary):** ví dụ "Chỉnh quota", "Bổ sung thông tin", "Mở PR" hoặc "Xem resource".
4. **Hướng dẫn theo ngữ cảnh:** runbook/reference đúng error.
5. **Bằng chứng:** "Xem log bước lỗi", "Mở trace", "Mở dashboard" khi có và được phép.
6. **Hỗ trợ:** "Liên hệ nhóm platform với ngữ cảnh thao tác" nếu không tự sửa được.

### Ví dụ màn hình operation FAILED

~~~text
Không thể hoàn tất việc cấp database
Service: orders-api      Environment: staging
Operation: op-2042       Trạng thái: FAILED
Bước lỗi: configure-service-binding
Lần cập nhật cuối: 15:04 ngày 01/12/2026

Database đã được tạo, nhưng ứng dụng chưa được cấp quyền kết nối.
Capability chưa READY.

[Thử lại bước binding] (chỉ nếu workflow và quyền cho phép)
[Hướng dẫn xử lý lỗi TARGET_IDENTITY_NOT_READY]
[Xem log của bước lỗi]  [Xem lịch sử operation]
[Nhờ platform hỗ trợ — kèm ngữ cảnh]
~~~

Đây là **minh họa nội dung UI**, không có nút nào đang chạy thật. Nếu retry không an toàn, **không hiển thị** nút ấy; thay bằng hướng dẫn/escalation đúng policy.

### Gợi ý ưu tiên thị giác

Hành động người dùng **có thể làm ngay** quan trọng hơn một nhóm 20 liên kết cùng mức. Khi lỗi nghiêm trọng, hướng xử lý và mức ảnh hưởng phải hiển thị trước log thô. Có thể có phần **Technical details** mở rộng cho người cần điều tra sâu.

Không để liên kết mở một màn hình khác mà **đánh mất ngữ cảnh**: khi quay lại, operation vẫn có URL bền vững và trạng thái được tải lại từ backend.

## 16. CLI: biến thông tin lỗi thành câu lệnh và đường dẫn sử dụng được

Developer dùng terminal cần thông báo gọn, có cấu trúc, sao chép được và hoạt động trong CI.

~~~bash
# Cú pháp minh họa, không phải CLI IDP thực tế
idp operations get op-2042
idp operations history op-2042
idp operations logs op-2042 --step configure-service-binding
idp operations links op-2042 --output json
idp services describe team-commerce/orders-api
~~~

Ví dụ thông báo CLI:

~~~text
Operation: op-2042
Service: team-commerce/orders-api / staging
State: FAILED
Step: configure-service-binding
Error: TARGET_IDENTITY_NOT_READY
Resource: team-commerce/staging/orders-db (NOT_READY)

Next actions:
  1. Read remediation: /docs/runbooks/database/service-binding-failed
  2. Inspect step logs: idp operations logs op-2042 --step configure-service-binding
  3. Open status: /operations/op-2042
  4. Contact platform support with operation ID, if unresolved
~~~

**CLI nên hỗ trợ chế độ máy đọc được** như `--output json`, ổn định về mã lỗi, link type và field names. Không buộc script parse các câu văn của output người dùng.

Nếu CLI mở trình duyệt qua lệnh `open`, hãy dùng URL từ link resolver với allowlist/đúng quyền; không tự ghép đường dẫn từ string tùy ý. Nếu link cần SSO, đừng in token để vượt qua đăng nhập.

### Khi CLI không có quyền xem log

Thông báo đúng nên là:

> Bạn có thể xem trạng thái operation, nhưng không có quyền đọc log controller chi tiết. Mở hướng dẫn xử lý hoặc gửi yêu cầu hỗ trợ kèm `op-2042`.

Không nên đưa URL log dẫn đến trang trắng rồi để user tự suy đoán quyền.

## 17. API: trả các hành động và liên kết có cấu trúc

API response có thể trả **links** và **nextActions** sau khi kiểm tra quyền để các client dùng chung ý nghĩa.

~~~json
{
  "operationId": "op-2042",
  "state": "FAILED",
  "target": {
    "serviceId": "team-commerce/orders-api",
    "environment": "staging"
  },
  "error": {
    "code": "TARGET_IDENTITY_NOT_READY",
    "failedStep": "configure-service-binding",
    "retryable": true
  },
  "links": [
    {
      "type": "operation",
      "label": "Xem lịch sử",
      "href": "/operations/op-2042"
    },
    {
      "type": "documentation",
      "label": "Khắc phục lỗi service binding",
      "href": "/docs/runbooks/database/service-binding-failed"
    },
    {
      "type": "logs",
      "label": "Xem log bước lỗi",
      "href": "/observability/links/obs-link-123"
    },
    {
      "type": "support",
      "label": "Yêu cầu hỗ trợ",
      "href": "/support/new?operationId=op-2042"
    }
  ],
  "nextActions": [
    {
      "type": "RETRY_STEP",
      "stepId": "configure-service-binding",
      "requiresAuthorization": true
    }
  ]
}
~~~

Đây là **schema minh họa**. `/observability/links/obs-link-123` có thể là endpoint redirect nội bộ kiểm tra quyền và sinh truy vấn log tạm thời, thay vì nhúng trực tiếp URL nhà cung cấp. Nếu sử dụng endpoint redirect, cần xác thực, chống open redirect và không lưu token trong link.

### Lưu ý về "có link" và "được phép thực hiện"

- `nextActions` là **gợi ý theo ngữ cảnh hiện tại**, không thay authorization khi user bấm.
- Link log có thể chỉ xuất hiện cho người có quyền.
- Tài liệu có thể công khai nội bộ hơn log nhưng vẫn phải tuân phân quyền.
- Error code là hằng số máy đọc được; label/message có thể được bản địa hóa.
- Client phải chấp nhận rằng một loại link có thể **vắng mặt** vì không có dữ liệu hoặc không đủ quyền.
- Nếu support tool chưa tích hợp, vẫn có thể đưa đường hướng dẫn đúng đội thay vì dựng link không hoạt động.

## 18. Git/PR: đưa bằng chứng và hướng sửa đến nơi review

Với GitOps, developer có thể gặp vấn đề ngay trong PR checks, không nhất thiết mở portal.

### Ví dụ: policy check thất bại

~~~text
Check: platform-policy / BLOCKED
Service: team-commerce/orders-api
Environment: production
Rule: DATABASE_BACKUP_REQUIRED
Manifest: environments/production/database.yaml
Field: spec.backupRetentionDays

Reason: Giá trị backup retention không đạt policy production.
Remediation: Chọn profile sao lưu được hỗ trợ hoặc xin ngoại lệ theo quy trình.

Documentation: /docs/policies/database-backup
Change request: /operations/op-3401
~~~

Thông điệp cần bám vào **file/field và rule vi phạm**. Không buộc reviewer mở một CI log dài mới tìm thấy nguyên nhân.

### Ví dụ: PR merge nhưng triển khai thất bại

PR được merge, GitOps controller reconcile xong, nhưng rollout chưa healthy. PR/status UI nên hiển thị:

- PR merged và commit SHA.
- Desired revision so với observed/applied revision.
- Trạng thái rollout/health thực.
- Link deployment/operation.
- Log/traces theo môi trường và thời gian lỗi.
- Runbook rollback/repair phù hợp.
- Nhóm owner/on-call khi không thể tự sửa.

**Không thay thế "rollout healthy" bằng "PR merged".** Liên kết vào runtime trạng thái và log phải xuất phát từ **deployment ID/correlation/commit thực tế**, không chỉ từ PR number.

## 19. Tài liệu, log và hỗ trợ cần cùng một ngôn ngữ miền

Trải nghiệm dễ đứt đoạn khi portal dùng "Service Binding", log dùng "IAM policy attachment", docs dùng "workload identity grant" và support team lại gọi "DB networking issue".

Nên quản lý:

- **Canonical error code** như `TARGET_IDENTITY_NOT_READY`.
- **Domain action** như `database.provision`, `deployment.rollout`.
- **Step ID** như `configure-service-binding`.
- **Capability ID** như `managed-relational-database`.
- **Resource ID** và owner theo service catalog.
- **Alias/translation** cho thuật ngữ triển khai và lời nhắn dễ hiểu.

Điều này không có nghĩa mọi kênh phải hiển thị cùng một câu chữ. Developer có thể thấy "Chưa cấp được quyền kết nối", operator thấy `IAMBindingController/EnsurePrincipal` trong log. Liên kết giữa hai lớp là **error code + step ID + correlation/operation ID**.

### Tránh phân loại dựa vào chuỗi lỗi tùy tiện

Không nên ánh xạ runbook bằng cách so khớp chuỗi `"timeout"` trong raw exception. Cùng chữ "timeout" có thể là timeout của UI, provider hoặc rollout. Mapping chính xác hơn dựa vào **typed error code** và **operation step** do backend chuẩn hóa.

## 20. Hỗ trợ có ngữ cảnh: gửi bằng chứng, không gửi bí mật

Khi developer không thể tự xử lý, form hỗ trợ nên được **điền sẵn dữ liệu chẩn đoán an toàn** từ operation/resource context.

### Một ticket hỗ trợ hữu ích

~~~yaml
# Payload minh họa, dữ liệu nhạy cảm phải được lọc
subject: "Database provisioning: service binding failed"
serviceId: team-commerce/orders-api
environment: staging
capability: managed-relational-database
operationId: op-2042
requestId: req-2042
errorCode: TARGET_IDENTITY_NOT_READY
failedStep: configure-service-binding
observedAt: "2026-12-01T08:04:00Z"
impact:
  description: "Ứng dụng chưa kết nối được database staging"
  userFacingProductionImpact: false
evidence:
  operationUrl: "/operations/op-2042"
  runbookId: runbook.database.service-binding-failed
  correlationId: corr-2042
requesterNotes: "Đã xem hướng dẫn; chưa có quyền retry binding"
routing:
  responsibleCapabilityTeam: platform-data
~~~

`platform-data` là tên nhóm **giả định**. Trong sản phẩm thật, support router phải đọc owner từ catalog/metadata đang có hiệu lực; không hardcode một đội vào mọi tình huống.

### Quy tắc chia sẻ có kiểm soát

1. **Cho user xem trước** phần thông tin gửi đi, đặc biệt khi ticket sang hệ thống khác.
2. Chỉ đính kèm **ID, trạng thái, mã lỗi, liên kết và dữ liệu chẩn đoán cần thiết**.
3. Không tự chép plaintext secret, access token, connection string hoặc log chứa PII.
4. Áp dụng quyền cho người đọc ticket và tài liệu đính kèm; support system có thể có tập người xem khác portal.
5. Có thông tin **ảnh hưởng thực tế** và những bước user đã thử, tránh chuyển ticket thiếu bối cảnh.
6. Liên kết ticket ngược lại vào operation khi có tích hợp, tránh mở nhiều ticket trùng.
7. Ghi audit việc chuyển context và cập nhật quyền/tình trạng ticket theo chính sách.
8. Cho phép user mô tả thêm, nhưng không bắt họ viết lại service ID, operation ID và lỗi đã biết.

**Một ticket "lỗi platform, giúp em" thiếu ID** khiến đội vận hành mất thời gian truy ngược; một ticket copy cả environment variables lại có nguy cơ lộ bí mật. Thiết kế tốt nằm giữa hai cực đó.

## 21. Định tuyến đúng nhóm hỗ trợ và mức độ ưu tiên

Không phải mọi request FAILED đều thuộc cùng đội. Một lỗi thiếu quota, lỗi runtime, lỗi policy và lỗi trả phí có thể có owner khác nhau.

| Tình huống | Đường giải quyết chính | Khi nào cần hỗ trợ |
| --- | --- | --- |
| Input không hợp lệ | Field guidance, schema/reference | Nếu schema hoặc thông điệp không rõ |
| Quota không đủ | Đổi profile, xin quota | Khi cần điều chỉnh hạn mức ngoài quyền |
| `POLICY_DENIED` | Policy guide, quy trình quyền/ngoại lệ | Khi cần reviewer có thẩm quyền |
| Template bug | Template owner, issue liên quan version | Khi golden path tạo ra lỗi lặp |
| Provisioner/provider lỗi | Operation timeline, runbook, platform owner | Khi retry tự động hết hoặc side effects chưa rõ |
| Deployment unhealthy | Service owner, metrics/log/traces, rollback guide | Khi ảnh hưởng user và cần on-call |
| Bảo mật/secret exposure | Kênh security incident theo chính sách | Escalate ngay, không copy secret vào ticket |
| Billing/cost anomaly | Cost breakdown, budget/FinOps contact | Khi dự báo/chargeback lệch bất thường |

### Ưu tiên theo tác động, không theo màu toast

Một lỗi database staging không có dữ liệu thật có thể phù hợp hỗ trợ không đồng bộ. Production outage có ảnh hưởng khách hàng cần quy trình incident/on-call, nếu tổ chức có. IDP nên phân biệt **support request** với **incident escalation** và đưa đường dẫn tương ứng.

Không tự công bố một SLA hoặc tên nhóm on-call chưa được cấu hình. Nếu hệ thống không có tín hiệu xác nhận người trực, hãy dùng liên kết tới quy trình chính thức được sở hữu.

### Không tạo đường vòng guardrail

Một nút "Nhờ platform cấp quyền thay" không được dùng để vượt policy mà không review. Đường hỗ trợ cho ngoại lệ phải có ownership, phạm vi, thời hạn, lý do và audit theo chính sách.

## 22. Khi link bị hỏng, thiếu quyền hoặc dữ liệu đã hết hạn

Một liên kết có ngữ cảnh vẫn có thể không mở được. Đó là phần của trải nghiệm cần thiết kế, không phải sự cố ngoài phạm vi UI.

| Tình huống | Nguyên nhân thường gặp | Phản hồi/fallback phù hợp |
| --- | --- | --- |
| Docs trả 404 | Đổi slug, xóa trang hoặc link registry cũ | Redirect, fallback hướng dẫn tổng quát và ghi nhận broken link |
| Link log mở rỗng | Sai filter, hết retention hoặc log chưa được ingest | Giải thích phạm vi thời gian, nguồn và option thay thế |
| Viewer bị 403 | User không có quyền đọc log/runbook | Giải thích quyền, hướng xin quyền hoặc support có context |
| SSO hết phiên | Chưa xác thực ở hệ thống đích | Đăng nhập lại, quay về deep link nếu còn quyền |
| Resource bị xóa | Lifecycle đã kết thúc | Mở lịch sử operation/audit thay vì link resource hiện tại |
| Operation đã archive | Hết thời hạn UI history | Thông báo retention và đường hỗ trợ/audit theo quyền |
| Provider observability đổi URL | Link cũ trỏ host không còn dùng | Adapter trung tâm/redirect được quản lý |
| Runbook sai phiên bản | Template/policy đã thay | Chọn phiên bản đúng hoặc cảnh báo chưa có bài tương thích |
| Dashboard chưa có dữ liệu | Resource mới tạo, instrumentation chưa sẵn sàng | Hiện "chưa có dữ liệu", không mặc định healthy |
| Correlation ID thiếu | Logs không được gắn ID | Chuyển sang service+environment+timestamp và nêu giới hạn |

**Không nên ẩn hoàn toàn mọi thông tin chỉ vì log link không hoạt động.** Người dùng vẫn cần operation status, error code, thời gian lỗi và đường hỗ trợ.

### Tính bền vững trong kiến trúc

Một phương án là giữ **stable internal route** như `/operations/op-2042/logs` rồi backend kiểm tra quyền và tạo truy vấn tương ứng với observability provider hiện tại. Khi đổi nhà cung cấp, chỉ adapter phải đổi; link lịch sử trong ticket/PR vẫn có thể mở. Tuy nhiên endpoint redirect cũng cần xử lý retention, caching, TTL và rủi ro mở URL không tin cậy.

## 23. Tính bảo mật, quyền riêng tư và ranh giới tin cậy của đường dẫn

Contextual links rất hữu ích nhưng có thể trở thành công cụ tiết lộ dữ liệu nếu thiết kế thiếu kiểm soát.

### Rủi ro cần nhận diện

- **IDOR:** đoán operation ID của team khác rồi mở log/resource.
- **Open redirect:** tham số URL cho phép chuyển tới domain độc hại.
- **Token leakage:** token trong query string bị lưu ở browser history, proxy hoặc analytics.
- **Sensitive data exposure:** raw logs/tickets có plaintext secret, email, payload dữ liệu khách hàng.
- **Excessive scope:** link "Xem log" mặc định truy vấn toàn cluster/thời gian không giới hạn.
- **Privilege confusion:** portal cho user quyền xem trạng thái nên vô tình cho luôn quyền retry/rollback.
- **Cross-tenant leak:** các bộ lọc service/environment thiếu namespace/team context.
- **Stale authorization:** người dùng từng thuộc team nhưng nay đã bị thu hồi quyền vẫn mở link cũ.

### Biện pháp thiết kế

1. Phân quyền trên **mỗi API lấy trạng thái, log, trace và action**; ID trong link không phải chứng nhận quyền.
2. Sinh link từ **canonical context** được xác thực, không lấy nguyên URL tùy ý do user gửi.
3. Với redirect ra vendor, kiểm soát host/schema/parameter allowlist và encode dữ liệu đúng.
4. Không nhúng credential, bearer token, secret hay signed URL dài hạn vào history/PR/ticket.
5. Giới hạn các trường context gửi sang hệ thống khác theo **mục đích và quyền**.
6. Redact/scrub secrets từ log trước khi tạo summary và attachment; cân nhắc thêm quyền theo source.
7. Khi quyền hết hoặc thay đổi, hệ thống đích phải kiểm tra lại; không tin link được tạo ngày hôm qua.
8. Tách quyền **view**, **diagnose**, **retry**, **cancel**, **approve**, **rollback**.
9. Hạn chế khả năng enumerating resource IDs, log queries và ticket metadata; có rate limit khi cần.
10. Ghi audit của hành động có side effects và truy cập nhạy cảm theo policy.

Một liên kết bị từ chối có thể là **hành vi bảo mật đúng**. UX cần giải thích đường hỗ trợ hợp lệ, không hướng user tìm cách vượt quyền.

## 24. Trợ năng và cách trình bày liên kết có thể hiểu được

Tính đúng ngữ cảnh không chỉ là truy vấn kỹ thuật, mà còn là **ngôn ngữ và khả năng tìm thấy**.

- Nhãn link mô tả đích, ví dụ "Xem log bước tạo database" thay vì "Click here".
- Giữ thứ tự đọc: vấn đề → hành động chính → hướng dẫn → bằng chứng → hỗ trợ.
- Không dùng chỉ màu/icon để phân biệt docs, logs và support.
- Các nút/link có thể thao tác bằng bàn phím, có focus rõ và nhãn cho công nghệ hỗ trợ.
- Nếu link mở tab hoặc công cụ ngoài portal, thông báo phù hợp và bảo toàn deep link quay về.
- Với log link có time window, hiển thị thời gian và múi giờ, tránh "sáng nay" mơ hồ.
- Với `403`, phân biệt "không có quyền xem" và "không có dữ liệu".
- Với link chưa sẵn sàng do provision đang chạy, dùng trạng thái disabled có giải thích hoặc không hiển thị với lý do dễ hiểu.
- Giữ văn bản hỗ trợ theo ngôn ngữ giao diện, nhưng **error code, service ID và field path** ổn định cho máy.
- Trong CLI, cung cấp URL và lệnh tương đương; với JSON, giữ keys/rel types có hợp đồng.

Không nên đặt năm nút "Learn more" liền nhau. Mỗi link phải có **nhãn giải thích giá trị nhận được**.

## 25. Tình huống A: developer tạo service từ template lần đầu

Một developer mới muốn tạo service REST qua golden path. Họ chưa biết repository layout, runtime profile và deployment pipeline.

### Đường dẫn theo bước

1. **Khám phá:** trang capability "Tạo service REST" mô tả điều kiện tiên quyết, đầu ra và giới hạn; có hướng dẫn 5 phút.
2. **Chọn template:** mỗi template có version, use case, sample project và compatibility notes.
3. **Điền form:** trường owner có giải thích ownership; runtime profile có ví dụ sizing; environment có policy.
4. **Xem preview:** link policy về repository access, CI/secret handling và quyền sẽ cấp.
5. **Submit:** operation ID, timeline; liên kết activity của service vừa tạo.
6. **READY:** quickstart "Chạy local", "Deploy staging", "Xem pipeline", "Xem logs/metrics".
7. **Lỗi:** ví dụ `REPOSITORY_CREATE_DENIED` dẫn đúng policy quyền repository và support owner.

### Không đưa log quá sớm

Khi user mới chọn template, một nút "Mở Kubernetes logs" không có ý nghĩa. Sau READY, link logs của service mới tạo là hành động tự nhiên. Đường dẫn phải phát triển theo **trạng thái của hành trình**.

### Tiêu chí thành công

Developer có thể đi từ chọn template tới service dùng được, biết tài liệu đúng version và không cần tìm thủ công owner, dashboard hoặc cách deploy. Khi lỗi, họ biết phải sửa gì hay cần nhờ ai.

## 26. Tình huống B: database được tạo nhưng service binding thất bại

Giả định developer yêu cầu database `orders-db` cho `orders-api` staging. Operation `op-2042` có lịch sử:

~~~text
08:00  Request accepted
08:01  Policy and quota validation passed
08:02  Database provider resource created
08:03  Secret reference created
08:04  Service binding failed: TARGET_IDENTITY_NOT_READY
08:04  Operation FAILED (partial resources exist)
~~~

### Những liên kết nên xuất hiện

| Ưu tiên | Link/hành động | Ngữ cảnh được mang theo |
| --- | --- | --- |
| 1 | **Xem hướng khắc phục binding** | Capability, template version, error code |
| 2 | **Xem lịch sử thao tác** | `op-2042` và failed step |
| 3 | **Xem log bước lỗi** | Controller, `op-2042`, thời gian 08:04 ± khoảng đệm |
| 4 | **Xem resource đã tạo** | Resource ID, staging, trạng thái chưa READY |
| 5 | **Thử lại binding** nếu được phép | Operation + step + trạng thái/version mới nhất |
| 6 | **Nhờ platform hỗ trợ** | Service, operation, error, impact, evidence links |

### Vì sao thứ tự quan trọng?

Nếu user chỉ có quyền xem trạng thái và đọc tài liệu nhưng không có quyền log controller, link log sẽ gây 403. Resolver có thể đưa **hướng dẫn và hỗ trợ** lên trước, hoặc vẫn hiển thị mục log kèm chỉ dẫn quyền nếu điều đó hữu ích.

**Không gợi ý "Tạo lại database"** vì database đã tồn tại và có thể đang tính phí. Một recovery operation riêng hoặc retry step có kiểm soát phù hợp hơn.

### Mẫu escalation

> Database `orders-db` đã được tạo nhưng chưa kết nối được tới `orders-api` staging. Operation `op-2042` thất bại ở `configure-service-binding` với mã `TARGET_IDENTITY_NOT_READY`. Tôi đã xem runbook; tài khoản không có quyền retry bước này. Xin đội chịu trách nhiệm capability kiểm tra binding. Không đính kèm secret.

Đây là văn bản mẫu minh họa, có thể tự điền từ context và được người gửi xem lại.

## 27. Tình huống C: triển khai production không khỏe sau PR merge

Một developer mở PR cập nhật memory và replica cho `payments-api` production. PR merge thành công nhưng rollout của revision mới failed readiness.

### Điều người dùng cần thấy

- PR URL, commit SHA, người review và trạng thái merge.
- Desired/applied revision và deployment operation.
- Runtime health khác với trạng thái PR.
- Log/time range của workload mới, events như failed scheduling hoặc readiness failure nếu có.
- Dashboard error rate/latency theo environment/revision.
- Runbook rollback hoặc repair theo chính sách.
- Service owner/on-call phù hợp với mức độ ảnh hưởng.

**Tránh câu "Triển khai đã thành công"** chỉ vì PR merge hoặc controller sync. Link quan trọng nhất là **deployment operation và health**, rồi logs/traces của đúng revision.

### Cross-channel handoff

- Portal: banner "Rollout chưa READY" và nút xem deployment.
- PR: check/comment có operation ID, error code, link dashboard.
- CLI: `idp deployments describe dep-42` và các link log/rollback.
- API: `deployment.status`, `links` và `nextActions`.
- Support: mẫu incident/change escalation với impact và chronology.

Nếu đội đang có outage, link tới incident workflow có thể là đường chính theo policy, không bắt họ xem hết hướng dẫn trước.

## 28. Tình huống D: preview environment hết TTL và không dọn được

Một developer tạo preview env cho PR `#184`, TTL 24 giờ. Operation tạo đã `SUCCEEDED`, nhưng operation thu hồi vào hôm sau thất bại; namespace và load balancer vẫn tồn tại.

### Lỗi thiết kế cần tránh

- Không hiển thị "preview đã xóa" chỉ vì TTL đã đến.
- Không ẩn lịch sử cleanup dưới operation tạo ban đầu.
- Không để chi phí phát sinh tiếp mà thiếu dấu hiệu và owner.

### Đường dẫn có ngữ cảnh

1. Trang preview hiện lifecycle `DELETING/DELETE_FAILED` và thời điểm hết hạn.
2. Link tới **cleanup operation** và bước thất bại.
3. Link policy TTL/retention, ước tính chi phí tiếp tục phát sinh nếu có dữ liệu.
4. Resource links còn tồn tại, có phân quyền.
5. Runbook cleanup an toàn và support owner; cân nhắc backup/data policy trước khi xóa.
6. Sau khi xử lý, audit và resource lifecycle cập nhật `DELETED` theo bằng chứng.

Ví dụ này nhấn mạnh: **liên kết vận hành phải theo resource lifecycle đang diễn ra**, không chỉ theo hành động "Create" cũ.

## 29. Quan sát khả năng tự giải quyết và chất lượng liên kết

Đếm số lần user click "Docs" không đủ để đánh giá thành công. Một liên kết có thể được click nhiều vì nội dung khó hiểu hoặc link sai.

| Chỉ số | Định nghĩa gợi ý | Câu hỏi sản phẩm |
| --- | --- | --- |
| **Contextual help discovery** | Tỷ lệ user thấy/sử dụng link phù hợp trong bước cần hỗ trợ | Link có dễ tìm? |
| **Time to relevant guidance** | Thời gian từ lỗi đến lúc mở đúng bài/step | Có bị lạc qua nhiều trang? |
| **Self-resolution rate** | Tỷ lệ vấn đề được giải quyết không cần ticket, theo error code | Hướng dẫn có giúp hành động? |
| **Time to recovery** | Từ failure đến operation/resource phục hồi | Đường chẩn đoán/khắc phục có hiệu quả? |
| **Support with-context completeness** | Tỷ lệ ticket có đủ operation, error, impact và link liên quan | Developer còn phải thuật lại bao nhiêu? |
| **Ticket reassignment rate** | Số lần chuyển owner/nhóm xử lý | Routing có đúng? |
| **Broken/stale link rate** | Link 404, redirect lỗi, sai version, tài liệu quá hạn | Registry có cần bảo trì? |
| **Authorization dead-end rate** | User bị 403 khi đi qua link mà không có phương án tiếp | Link policy/UX có phù hợp? |
| **Log query usefulness** | Tỷ lệ link mở đúng service/time/error, theo phản hồi hoặc kiểm thử | Context mapping có đủ tốt? |
| **Support escalation rate** | Tỷ lệ phải nhờ đội platform theo capability/risk | Thiếu self-service ở đâu? |
| **Developer confidence** | Khảo sát ngắn sau lỗi | User có hiểu nguyên nhân và tin đường dẫn? |
| **Operation-to-doc traceability** | Tỷ lệ error codes có tài liệu/runbook owner được duy trì | Coverage có đủ? |

Không dùng "support deflection" làm mục tiêu duy nhất. Với sự cố bảo mật hoặc production outage, escalation đúng thời điểm là **kết quả tốt**, không phải thất bại. Phân tích metric theo capability, lỗi, rủi ro, môi trường và nhóm người dùng để tránh tối ưu sai.

### Event telemetry minh họa

~~~json
{
  "event": "platform.contextual_link.opened",
  "operationId": "op-2042",
  "serviceId": "team-commerce/orders-api",
  "environment": "staging",
  "errorCode": "TARGET_IDENTITY_NOT_READY",
  "linkType": "troubleshooting",
  "docId": "runbook.database.service-binding-failed",
  "entryChannel": "portal",
  "contextState": "FAILED"
}
~~~

Không gửi toàn bộ log, URL có token hay dữ liệu cá nhân nhạy cảm vào analytics. Khi cần đo resolution, liên kết các event theo operation ID trong phạm vi retention/quyền và có cơ chế chống đếm trùng.

## 30. Kiểm thử link resolver và đường hỗ trợ như một capability

Các liên kết cần **contract tests**, quyền, tính khả dụng và end-to-end tests, không chỉ kiểm tra có thuộc tính `href`.

| Tình huống | Kết quả cần nghiệm thu |
| --- | --- |
| Error code có runbook đúng version | Hiện link phù hợp, nhãn mô tả đúng lỗi |
| Không có tài liệu chuyên biệt | Fallback tới troubleshooting chung và nêu giới hạn |
| Template version mới | Chọn tài liệu tương thích hoặc cảnh báo |
| Operation ở `WAITING_APPROVAL` | Dẫn tới PR/review, không mở logs provision chưa chạy |
| Provision FAILED tại step X | Link log lọc operation, step, env, khoảng thời gian |
| Trace ID không có | Không dựng trace URL giả; có fallback từ correlation ID |
| Log retention hết | Giải thích không còn log, dẫn timeline/audit/support |
| User thiếu quyền log | Không lộ dữ liệu; có cách xin quyền hoặc support |
| Service đổi tên | Canonical ID/redirect giữ link lịch sử đúng |
| PR merge nhưng rollout chưa READY | Link runtime/deployment thay vì kết luận từ PR |
| Quota/policy error | Dẫn rule/how-to tương ứng, không phải provider logs |
| Retry operation tạo resource lỗi một phần | Liên kết recovery, không khuyên submit tạo mới |
| Docs bị đổi URL | Redirect hoặc registry được cập nhật, không 404 |
| Link chứa input đặc biệt | Encode đúng; không open redirect/script injection |
| User đổi team/quyền | Destination xác thực lại; link cũ không vượt quyền |
| Support ticket được mở | Có service, operation, error, impact; không có secret |
| On-call/owner đổi | Support router dùng metadata hiện hành |
| Portal/CLI/API cùng context | Link types và ý nghĩa nhất quán |
| Dữ liệu status đang stale | Nêu thời điểm, không dẫn tới log theo thời gian giả |
| Tài nguyên bị decommission | Có lịch sử/audit và tài liệu thu hồi phù hợp |

### Tiêu chí Given–When–Then

**Given** operation `op-2042` thất bại tại `configure-service-binding`, **when** user mở trang trạng thái, **then** hệ thống đề xuất runbook khớp error code và link log giới hạn đúng operation/time window, thay vì mở trang chủ observability.

**Given** developer không có quyền đọc controller logs, **when** bấm "Xem log", **then** hệ thống từ chối theo authorization và hiển thị phương án hỗ trợ; không lộ dữ liệu hoặc URL chứa credential.

**Given** PR production đã merge nhưng deployment chưa READY, **when** mở activity từ PR, **then** user thấy deployment operation, health và log/trace phù hợp với revision, không nhầm PR merged với release healthy.

**Given** document slug đổi sau khi phát hành template mới, **when** user mở link cũ trong ticket, **then** redirect hoặc fallback đưa tới nội dung tương thích/giải thích cập nhật, không kết thúc bằng 404 không có đường đi.

**Given** user mở hỗ trợ từ operation FAILED, **when** xem preview ticket, **then** có service ID, environment, operation ID, error code, failed step, impact và các link được phép; không có secret plaintext.

**Given** log đã hết retention, **when** user mở liên kết diagnostics, **then** hệ thống báo lý do không có log và đề xuất timeline/audit hoặc đầu mối phù hợp.

## 31. Lộ trình triển khai từng bước

Thay vì khởi động bằng một "Help Center" lớn, nên xây **một hành trình từ lỗi đến phục hồi hoàn chỉnh** cho capability có giá trị cao.

1. **Chọn tình huống cụ thể:** ví dụ tạo database nhưng binding FAILED, hoặc rollout production không READY.
2. **Vẽ journey map:** tại mỗi bước user có câu hỏi gì, cần tài liệu, chứng cứ hay hỗ trợ?
3. **Chuẩn hóa context IDs:** service, environment, capability, operation, failed step, error code, timestamps và correlation.
4. **Định nghĩa link taxonomy:** documentation, runbook, logs, traces, metrics, operation, resource, policy, support, PR.
5. **Lập registry tài liệu/runbook:** owner, version applicability, canonical route, review date và fallback.
6. **Cài observability adapters:** mapping field thực tế, filter đúng source, time window, quyền và retention.
7. **Kết nối owner/support routing:** lấy từ service/capability catalog, xác định escalation theo loại lỗi và mức ảnh hưởng.
8. **Trả links và next actions qua API:** portal, CLI và Git sử dụng cùng contract, trình bày theo kênh.
9. **Kiểm thử bảo mật và broken links:** RBAC, open redirect, input encoding, secret scrub, changed ownership.
10. **Đo hành trình phục hồi:** time to guidance, resolution, reassignment, authorization dead ends và feedback.
11. **Quản lý cập nhật liên tục:** thay template, policy, observability provider hoặc owner phải cập nhật link mappings.
12. **Mở rộng theo lỗi thường gặp:** ưu tiên coverage theo tần suất và rủi ro, không tạo hàng trăm link chưa có người duy trì.

### Trách nhiệm sở hữu

| Vai trò | Phạm vi |
| --- | --- |
| **IDP product owner** | Trải nghiệm tìm hướng dẫn và phục hồi đầu cuối |
| **Capability/template owner** | Docs theo version, remediation và runbook |
| **Service owner** | Metadata service, dashboard, health, contact |
| **Platform/observability owner** | Log/trace field mapping, link adapters, retention |
| **Security/IAM owner** | Quyền truy cập, liên kết tới policy và giảm rủi ro dữ liệu |
| **Support/on-call process owner** | Đường tiếp nhận, routing và escalation hợp lệ |
| **Developer enablement/content owner** | Nội dung dễ hiểu, kiểm thử usability, freshness |

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng **mỗi tài liệu và đường hỗ trợ phải có owner thực sự**. Nhiều link nhưng không ai bảo trì sẽ làm giảm niềm tin vào IDP.

## 32. Bài tập thực hành: từ "Something went wrong" đến hỗ trợ có ngữ cảnh

**Bối cảnh:** user dùng portal tạo preview environment cho PR `#184` của `orders-api`, TTL 24 giờ. API trả `202 Accepted` và operation `op-3105`. Workflow tạo namespace, rồi rollout bị lỗi vì image không kéo được. Portal chỉ hiện toast "Something went wrong" và nút "Documentation".

### Bài làm mẫu

**Bước 1: Cụ thể hóa trạng thái**

> Preview chưa sẵn sàng. Operation `op-3105` thất bại ở bước kéo image cho revision `abc123`. Namespace đã được tạo; workload chưa READY.

**Bước 2: Tạo nhóm liên kết phù hợp**

| Mục | Đường dẫn/mục tiêu |
| --- | --- |
| Tiến trình | Timeline `op-3105`, step `pull-image` |
| Chứng cứ | Workload events, log image pull theo namespace/commit/thời gian |
| Hướng dẫn | Runbook "Khắc phục ImagePullBackOff hoặc lỗi registry access" theo template version |
| Quyền | Chính sách registry access/service account nếu lỗi liên quan |
| Khôi phục | Retry rollout hoặc cập nhật image reference theo rule hiện hành |
| Hỗ trợ | Đúng capability owner, kèm op ID, commit, failed step và error code |

**Bước 3: Chọn nội dung hiển thị cho developer**

Đầu trang ưu tiên **lỗi dễ hiểu và cách sửa**: "Image không tải được từ registry; kiểm tra image tag và quyền đọc của workload identity". Sau đó mới tới timeline và logs. Nếu lỗi do registry outage, ưu tiên status/incident và retry theo chính sách, không buộc user sửa tag vô căn cứ.

**Bước 4: Tránh hai sai lầm**

- **Không** khuyên user tạo preview environment lần nữa khi namespace cũ đang tồn tại.
- **Không** hiển thị link logs của production; context đang là preview của PR `#184`.

**Bước 5: Xác minh phục hồi**

Sau khi sửa, người dùng nhìn thấy rollout `READY`, URL preview, TTL và thời điểm hết hạn; operation cũ vẫn lưu lịch sử lỗi, retry và kết quả. Khi cleanup tới hạn, link activity dẫn tới operation thu hồi riêng.

### Câu hỏi tự đánh giá

1. Thông tin context nào phải có để tạo liên kết log đúng namespace và revision?
2. Khi trace ID vắng mặt, có thể dùng tín hiệu nào khác mà vẫn nói rõ giới hạn?
3. Nếu user thiếu quyền xem registry/controller logs, UX nên dẫn đi đâu?
4. Nếu tài liệu chỉ hỗ trợ template version mới, cần nói gì?
5. Mẫu ticket nên điền sẵn trường nào, và phải lọc gì?
6. Nếu PR merge nhưng rollout chưa ready, link từ PR tới operation nên thể hiện trạng thái nào?
7. Chỉ số nào chứng minh user thực sự khôi phục nhanh hơn, thay vì chỉ click docs nhiều hơn?

## 33. Checklist trước khi công bố hệ thống liên kết theo ngữ cảnh

- [ ] Mỗi giai đoạn self-service có câu hỏi người dùng và đích đến ưu tiên được xác định.
- [ ] Có canonical IDs cho service, resource, request/operation, deployment và environment.
- [ ] Tài liệu được phân loại theo concept, tutorial, how-to, reference, policy, troubleshooting, runbook.
- [ ] Link được chọn theo capability, template version, action, state, error code và failed step khi có.
- [ ] Docs/runbook registry có owner, canonical URL, version applicability, review date và fallback.
- [ ] Link log/trace/metrics mang đúng service, environment, operation, time window và signal source.
- [ ] Phân biệt operation timeline, runtime health, logs, metrics, traces và audit.
- [ ] Không bịa trace/log link khi thiếu metadata; có fallback hoặc nêu giới hạn.
- [ ] Không dùng link "Docs" chung chung làm hành động duy nhất khi lỗi cụ thể đã biết.
- [ ] Portal ưu tiên hành động sửa được, rồi hướng dẫn, bằng chứng và hỗ trợ.
- [ ] CLI có URL/lệnh phù hợp; API trả link types và next actions có cấu trúc; PR hiển thị check context.
- [ ] Deep link bền vững và có thể quay lại operation sau refresh, thay tên service hoặc chuyển kênh.
- [ ] Destination luôn thực thi authorization; không coi ID hoặc URL là capability token.
- [ ] Không có bearer token, secret, credential hoặc dữ liệu không được phép trong URL, log, ticket.
- [ ] Có kiểm tra chống open redirect, IDOR, query injection và rò rỉ dữ liệu xuyên team.
- [ ] Link hết retention, 403, 404 và nội dung lỗi thời đều có thông báo/fallback thích hợp.
- [ ] Support routing lấy từ ownership hiện tại và có phân biệt support thường với incident/escalation.
- [ ] Mẫu yêu cầu hỗ trợ chứa context đủ điều tra, được lọc, có preview và liên kết về operation.
- [ ] Các action retry/rollback/cancel được bảo vệ bằng quyền và logic workflow, không chỉ bằng link UI.
- [ ] Có test theo trạng thái READY/FAILED/WAITING_APPROVAL/DEGRADED và theo version.
- [ ] Có telemetry đo time to relevant guidance, self-resolution, dead ends, handoff và ticket reassignment.
- [ ] Có lịch bảo trì link mappings khi template, policy, owner và observability provider thay đổi.

## 34. Kết luận

Một Internal Developer Platform hoạt động như **sản phẩm nội bộ** không chỉ cần tạo được service hoặc cấp phát tài nguyên; nó phải giúp developer **hiểu, quan sát và phục hồi** xuyên suốt vòng đời yêu cầu. Tại mỗi điểm chạm, người dùng cần đến **đúng tài liệu**, **đúng bằng chứng vận hành** và **đúng đầu mối hỗ trợ** trong phạm vi quyền của mình.

Khi ngữ cảnh được chuẩn hóa theo service, capability, environment, operation, trạng thái, failed step và error code, IDP có thể tạo các liên kết bền vững cho portal, CLI, API và Git. Kết quả là ít lần phải tìm mò, ít ticket thiếu thông tin, thời gian giải quyết ngắn hơn và trải nghiệm developer đáng tin cậy hơn — đúng mục tiêu của một nền tảng tự phục vụ được thiết kế và vận hành như một sản phẩm.
