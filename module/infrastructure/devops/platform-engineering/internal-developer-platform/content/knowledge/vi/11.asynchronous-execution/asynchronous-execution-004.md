# Phân biệt lỗi tạm thời với lỗi dữ liệu hoặc chính sách cần người dùng sửa

Một **Internal Developer Platform (IDP)** cho phép lập trình viên tự tạo service, cấp tài nguyên và triển khai ứng dụng qua những lộ trình chuẩn. Vì các hoạt động này thường bất đồng bộ, một yêu cầu trên portal có thể đi qua API, hàng đợi, worker, service catalog, policy engine và nhiều hệ thống như Kubernetes, Git provider hoặc cloud API trước khi hoàn tất.

Khi job gặp lỗi, cách xử lý quyết định trực tiếp đến độ tin cậy và trải nghiệm người dùng: **lỗi mạng tạm thời có thể thử lại tự động; image digest sai phải được người dùng sửa; yêu cầu tạo tài nguyên trái chính sách phải bị chặn cho đến khi điều kiện quyền hoặc phê duyệt được đáp ứng**. Retry mọi lỗi sẽ biến hàng đợi thành vòng lặp vô ích, có thể tạo tài nguyên trùng, gây tải lên nhà cung cấp và che giấu những vấn đề bảo mật.

Trong mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, mục tiêu là xây dựng IDP như **một sản phẩm nội bộ**: lỗi phải được phân loại rõ, kết quả cho developer phải có hành động tiếp theo, worker chỉ thực thi trong phạm vi được cấp phép, còn đội vận hành phải phân biệt được sự cố hạ tầng với cấu hình hoặc chính sách cần sửa.

## 1. Phân loại theo *nguyên nhân và hành động khắc phục*

Một thông điệp `“deploy failed”` không đủ để quyết định retry hay yêu cầu hỗ trợ. Nên mô hình hóa lỗi theo những chiều sau:

| Chiều | Câu hỏi | Giá trị ví dụ |
| --- | --- | --- |
| **Nguồn gốc** | Lỗi xuất hiện tại bước và hệ thống nào? | API tiếp nhận, image registry, policy engine, Kubernetes, cloud provider |
| **Bản chất** | Lỗi có thể tự biến mất khi giữ nguyên ý định? | `TRANSIENT`, `INVALID_INPUT`, `POLICY_DENIED`, `PLATFORM_DEFECT`, `UNKNOWN_OUTCOME` |
| **Khả năng khắc phục** | Ai có thể làm gì để tiếp tục? | Worker retry, developer sửa dữ liệu, người có quyền phê duyệt, platform operator xử lý |
| **Độ chắc chắn** | Đã biết tác động bên ngoài có xảy ra chưa? | Chưa thực hiện, chắc chắn thất bại, xác minh thành công, chưa rõ |
| **Giới hạn** | Có an toàn để làm lại, còn quota retry và deadline? | Idempotent hay không, `attempts`, `deadlineAt`, yêu cầu kiểm tra trạng thái đích |

Trong thực tế, có thể dùng một taxonomy vận hành như sau:

| Nhóm | Dấu hiệu phổ biến | Hành động mặc định | Trạng thái job gợi ý |
| --- | --- | --- | --- |
| **Lỗi tạm thời** (`TRANSIENT`) | Kết nối chập chờn, rate limit, dịch vụ phụ thuộc quá tải | Retry tự động có backoff, jitter và deadline | `RETRY_SCHEDULED` |
| **Dữ liệu không hợp lệ** (`INVALID_INPUT`) | Sai schema, tag/image digest không tồn tại, cấu hình thiếu trường bắt buộc | Dừng attempt, cung cấp lỗi trường và hướng sửa | `ACTION_REQUIRED` hoặc `FAILED` |
| **Vi phạm chính sách/quyền** (`POLICY_DENIED`) | Không được deploy production, vượt hạn mức, thiếu approval | Không tự retry để vượt chính sách; yêu cầu quyền/phê duyệt hoặc điều chỉnh phạm vi hợp lệ | `BLOCKED_POLICY` hoặc `FAILED` |
| **Lỗi vận hành/cấu hình nền tảng** (`PLATFORM_DEFECT`) | RBAC của worker cấu hình sai, template nền tảng hỏng, mapping catalog sai | Dừng/escalate cho đội platform; không bắt developer sửa mã nguồn nếu họ không kiểm soát nguyên nhân | `NEEDS_PLATFORM_ACTION` |
| **Kết quả chưa xác định** (`UNKNOWN_OUTCOME`) | Timeout sau khi đã gửi lệnh tạo database hay patch Deployment | Đối soát trạng thái thực tế trước khi retry | `VERIFYING` |

**Quan trọng:** `TRANSIENT` và `UNKNOWN_OUTCOME` không đồng nghĩa. Một lần gọi API timeout có thể do mạng, nhưng **side effect đã xảy ra**. Chỉ chạy lại nếu có cơ chế idempotency hoặc đã xác minh an toàn.

## 2. Một yêu cầu deploy qua nhiều điểm kiểm tra

Giả sử lập trình viên gửi yêu cầu triển khai `orders-api` lên `dev` bằng một OCI image digest cụ thể:

~~~http
POST /v1/deployments HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: deploy-orders-20261201-01
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "image": "registry.example.internal/orders-api@sha256:<valid-digest>"
}
~~~

`<valid-digest>` là chỗ điền ví dụ cho digest hợp lệ, không phải chuỗi có thể dùng trực tiếp để deploy. Nền tảng có thể thực hiện các bước:

1. **API xác thực và kiểm tra sơ bộ:** người gọi có được yêu cầu deploy service/môi trường này không? Trường `image` có đúng định dạng không?
2. **Service catalog xác định đích:** service có thuộc team, namespace và lộ trình đã cấu hình không? Có yêu cầu vượt quota không?
3. **Policy engine kiểm tra bảo vệ:** registry có được cho phép, image có đạt điều kiện nguồn cung ứng, cần approval không?
4. **Worker xác minh artifact và chuẩn bị:** image digest có tồn tại, truy cập registry được không?
5. **Worker gửi thao tác hạ tầng:** patch Deployment hoặc cập nhật desired state bằng quyền hạn chế.
6. **Đối soát kết quả:** Deployment đã quan sát image và rollout đạt điều kiện `Ready` chưa?
7. **Cập nhật operation:** ghi kết quả bền vững, cung cấp mã lỗi và hành động tiếp theo trên portal.

~~~mermaid
flowchart TD
    A["Yêu cầu deploy"] --> V{"Schema và dữ liệu hợp lệ?"}
    V -->|Không| I["INVALID_INPUT: chỉ rõ trường cần sửa"]
    V -->|Có| P{"Quyền và policy hợp lệ?"}
    P -->|Không| D["POLICY_DENIED: sửa phạm vi hoặc yêu cầu approval"]
    P -->|Có| W["Worker thực thi với quyền hạn chế"]
    W --> E{"Kết quả có bằng chứng?"}
    E -->|Thành công| S["SUCCEEDED"]
    E -->|Lỗi tạm thời, chưa có side effect| T["RETRY_SCHEDULED có giới hạn"]
    E -->|Kết quả chưa rõ| U["VERIFYING: kiểm tra hệ thống đích"]
    E -->|Lỗi cấu hình platform| O["NEEDS_PLATFORM_ACTION"]
    U --> C{"Đối soát kết quả"}
    C -->|Đã hoàn tất| S
    C -->|Chưa hoàn tất, có thể lặp an toàn| T
    C -->|Không xác minh được, deadline hết| O
    T --> W
~~~

Ở mỗi bước, **mã lỗi từ hệ thống đích là một tín hiệu**, chưa phải quyết định cuối cùng. Ví dụ cùng HTTP `403` có thể phản ánh người dùng không có quyền yêu cầu production (**policy/user action**) hoặc ServiceAccount của worker thiếu quyền Kubernetes do cấu hình RBAC của platform (**platform action**).

## 3. Lỗi tạm thời: khi nào retry có ích?

Một lỗi thực sự tạm thời có khả năng biến mất **mà không đổi request**, ví dụ:

- Kết nối đến registry hoặc Kubernetes API bị gián đoạn ngắn.
- Cloud API trả `429 Too Many Requests` vì vượt giới hạn tốc độ trong thời điểm hiện tại.
- Dịch vụ phụ thuộc trả `503 Service Unavailable` khi đang bảo trì hoặc quá tải.
- Một phép đọc tạm thời không thấy tài nguyên vừa được tạo vì hệ thống có độ trễ đồng bộ; chỉ retry nếu hợp đồng của hệ thống cho phép độ trễ quan sát đó.
- Worker mất mạng trước khi bắt đầu side effect hoặc phát hiện hệ thống đích đang chưa sẵn sàng mà không có lỗi cấu hình.

Chính sách retry nên có đủ **điều kiện lỗi, số lần thử, thời gian giữa các lần thử, tổng deadline và giới hạn đồng thời**. Ví dụ:

~~~yaml
retryPolicy:
  retryableErrorCodes:
    - DEPENDENCY_UNAVAILABLE
    - RATE_LIMITED
    - TEMPORARY_NETWORK_FAILURE
  maxAttempts: 5
  initialBackoff: 2s
  multiplier: 2
  maxBackoff: 30s
  fullJitter: true
  totalDeadline: 5m
~~~

Đây là cấu hình **minh họa**, không phải định dạng bắt buộc của một sản phẩm queue/workflow cụ thể. Với exponential backoff, thời gian chờ nền tảng trước jitter có thể được tính:

\[
b_n = \min(b_{\max}, b_0 \times 2^{n-1})
\]

với `n` là chỉ số lần retry bắt đầu từ 1. **Full jitter** chọn ngẫu nhiên trong khoảng `[0, b_n]` để tránh hàng nghìn worker cùng retry vào một thời điểm. Nếu server cung cấp `Retry-After` hợp lệ, hãy tôn trọng thời điểm được chỉ dẫn trong giới hạn deadline và quota của hệ thống; không luôn coi đó là số giây, vì HTTP có thể gửi một ngày/giờ cụ thể.

### Retry có giới hạn và có ngân sách

Lỗi tạm thời có thể trở thành **sự cố kéo dài**. Khi hết `maxAttempts` hoặc `totalDeadline`, không để job chạy mãi. Đánh dấu lỗi cuối hoặc chuyển tới hàng đợi cần can thiệp, đồng thời giữ mã lỗi, attempt history và bằng chứng đối soát. Developer nên thấy lý do như “Kubernetes API không phản hồi trong thời gian cho phép; IDP đã dừng tự thử lại, đội platform đang điều tra”.

Số lần retry **không phải** số lần thực hiện side effect chắc chắn thất bại. Mỗi attempt có thể chết ở các thời điểm khác nhau. Cần chính sách idempotency và kiểm tra trạng thái bên ngoài trước khi lặp.

### Retry đúng phạm vi

Nếu API tạo repository thành công nhưng deploy thất bại do registry `503`, hãy retry **bước đọc image/deploy**, thay vì chạy lại nguyên quy trình tạo service từ đầu. Phụ thuộc giữa bước phải được lưu bền vững để chỉ mở khóa những bước cần chạy và bảo toàn kết quả đã được xác minh.

## 4. Lỗi dữ liệu: khi nào người dùng phải sửa yêu cầu?

Các lỗi dữ liệu có đặc điểm: cùng request, cùng môi trường và policy, chạy lại thường sẽ thất bại giống nhau. Ví dụ:

| Tình huống | Vì sao retry không giải quyết? | Điều developer có thể sửa |
| --- | --- | --- |
| Thiếu `service` hoặc sai enum môi trường | Không đáp ứng schema API | Bổ sung trường/giá trị hợp lệ |
| Image digest sai định dạng | OCI reference không hợp lệ | Cung cấp digest thật đã build |
| Image digest không tồn tại tại registry được duyệt | Artifact chưa được push hoặc bị xóa | Push image, chọn digest còn tồn tại |
| Template parameter thiếu trường bắt buộc | Không dựng được cấu hình từ template | Bổ sung tham số theo schema |
| Tên service đã được sử dụng bởi team khác | Trùng định danh nghiệp vụ | Chọn tên khác hoặc xử lý ownership theo quy trình |
| CPU/memory request không hợp lệ | Không đáp ứng quy tắc hoặc giới hạn schema | Điều chỉnh tài nguyên trong phạm vi cho phép |
| Cấu hình DB chọn region không được hỗ trợ | Giá trị không nằm trong tập cho phép | Chọn region được cung cấp |

**Phân biệt dữ liệu sai với quyền:** image **không tồn tại** thường là lỗi artifact; image **tồn tại nhưng registry không được phép** là lỗi chính sách. Một registry trả `401/403` khi xác minh image có thể là credential worker sai (lỗi platform), hoặc yêu cầu truy cập registry ngoài phạm vi (policy); cần xem nguồn quyền để phân loại.

Một API tốt kiểm tra **càng sớm càng tốt** các điều kiện có thể kiểm tra ở lúc tiếp nhận: schema, enum, template version, ownership và một phần policy. Với lỗi xác định ngay và không tạo job, có thể trả `400 Bad Request` hoặc `422 Unprocessable Content` theo hợp đồng API; điểm quan trọng là trả **mã lỗi máy đọc được và vị trí trường cần sửa**.

Ví dụ:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://platform.example.internal/problems/invalid-image",
  "title": "Image reference is invalid",
  "status": 422,
  "code": "INVALID_IMAGE_REFERENCE",
  "fieldErrors": [
    {
      "path": "image",
      "message": "Dùng OCI image theo digest từ registry được hỗ trợ."
    }
  ],
  "retryable": false,
  "action": "EDIT_REQUEST"
}
~~~

JSON trên là **hợp đồng tùy biến minh họa** theo kiểu Problem Details; `code`, `fieldErrors`, `retryable` và `action` là những thuộc tính mở rộng do IDP định nghĩa. Khi lỗi chỉ xuất hiện trong worker, API trạng thái operation nên đưa về cùng taxonomy để developer không phải đoán một chuỗi stack trace.

### Sửa yêu cầu như thế nào cho nhất quán?

Không nên thay đổi ngầm `request_snapshot` của một job đã chạy và có side effect. Một cách rõ ràng là:

1. Operation cũ kết thúc với `ACTION_REQUIRED`, giữ lỗi và artifact đã tạo.
2. Developer gửi lại request đã sửa qua endpoint chính thức; nền tảng tạo **operation mới** với idempotency key mới hoặc tạo **revision** được ghi rõ.
3. Hệ thống kiểm tra lại schema, quyền, quota và policy.
4. Bước nào có thể tái sử dụng phải được xác minh bằng định danh tài nguyên/version, không chỉ tin rằng step cũ từng `SUCCEEDED`.
5. Portal liên kết operation sửa lại với operation cũ để developer theo dõi lịch sử.

Nếu cho phép chỉnh payload ngay trong operation đang chờ, phải có state transition, version/cạnh tranh, kiểm tra lại quyền và audit về **ai đổi trường nào**; tuyệt đối không để worker đang chạy đọc nửa cấu hình cũ nửa mới.

## 5. Lỗi chính sách: không để retry vượt cổng bảo vệ

IDP thường có các chính sách về môi trường, ownership, quota, template, registry, vulnerability threshold, phê duyệt và quyền tạo tài nguyên. Những chính sách này là một phần của **lộ trình tự phục vụ được quản trị**, không phải lỗi hạ tầng cần thử lại.

Ví dụ:

- Người dùng thuộc team `orders` chỉ có quyền deploy lên `dev`, nhưng yêu cầu `production`.
- Một service yêu cầu database production khi chưa có phê duyệt còn hiệu lực.
- CPU request vượt quota của team.
- Artifact đến từ registry không nằm trong danh sách được duyệt.
- Image không đạt chính sách an toàn; developer phải build và ký lại artifact theo tiêu chuẩn của tổ chức.
- Team cố provision tài nguyên vào account/cloud region không thuộc phạm vi được quản lý.

### Chỉ ra con đường hợp lệ để tiếp tục

| Mã lỗi | Kết quả policy | Hành động phù hợp |
| --- | --- | --- |
| `APPROVAL_REQUIRED` | Chưa được phép thực thi khi thiếu approval | Hiển thị yêu cầu phê duyệt, người/cổng phê duyệt có quyền và deadline |
| `ENVIRONMENT_FORBIDDEN` | Người gọi không có quyền trên môi trường | Chọn môi trường được phép hoặc yêu cầu quyền qua quy trình |
| `TEAM_QUOTA_EXCEEDED` | Request vượt quota hiện tại | Giảm cấu hình hoặc đề nghị điều chỉnh quota |
| `REGISTRY_NOT_ALLOWED` | Nguồn artifact bị chính sách chặn | Build/push sang registry đã duyệt |
| `IMAGE_POLICY_FAILED` | Image không đạt tiêu chí ký/vulnerability | Sửa artifact theo yêu cầu và gửi lại |
| `TENANT_RESOURCE_DENIED` | Truy cập tài nguyên thuộc tenant khác | Dừng và từ chối; không hướng dẫn lách quyền |

**Một số lỗi có thể do người dùng tự sửa**, ví dụ giảm memory request. Một số cần người có thẩm quyền phê duyệt, ví dụ mở quyền production. Một số là từ chối cuối cùng, không có cơ chế “bấm retry để bỏ qua”. UX phải phân biệt điều này, không biến mọi `403` thành nút `Retry`.

### Quyền có thể thay đổi giữa tiếp nhận và thực thi

Một job có thể xếp hàng lâu. Người dùng được phép deploy lúc `10:00` nhưng quyền bị thu hồi lúc `10:05`; worker bắt đầu lúc `10:10`. Không thể mặc định một quyết định ở `10:00` tiếp tục có hiệu lực vô thời hạn.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Store as Job store
    participant Policy as Policy/approval
    participant Worker as Worker quyền hạn chế
    participant Target as Kubernetes / cloud

    Dev->>API: Yêu cầu deploy
    API->>Policy: Kiểm tra quyền tiếp nhận
    Policy-->>API: Cho phép request
    API->>Store: Lưu job/outbox
    API-->>Dev: 202 Accepted + operationId
    Note over Policy: Quyền hoặc policy thay đổi trong lúc chờ
    Worker->>Store: Claim job và lấy ý định đã lưu
    Worker->>Policy: Kiểm tra lại trước side effect
    alt Không còn được phép
        Policy-->>Worker: DENY + reason
        Worker->>Store: BLOCKED_POLICY/FAILED
    else Vẫn được phép
        Policy-->>Worker: ALLOW + quyết định
        Worker->>Target: Thực thi bằng workload identity giới hạn
        Worker->>Store: Lưu kết quả
    end
~~~

API tiếp nhận xác thực quyền **đề nghị** thao tác, worker xác thực quyền **thực hiện** thao tác. Cần kiểm tra thời hạn, phạm vi và người phê duyệt; lưu policy version và quyết định vào audit. Mã `POLICY_DENIED` không được tự biến thành `TRANSIENT` chỉ vì developer bấm thử lại nhiều lần.

## 6. Cùng HTTP status nhưng hành động khác nhau

Chỉ dùng HTTP status hoặc exception class để phân loại retry rất dễ sai. Phải xét **operation, nguồn lỗi, ngữ cảnh và bằng chứng side effect**.

| Tín hiệu | Có thể là gì? | Hướng xử lý |
| --- | --- | --- |
| `400` / `422` tại API IDP | Dữ liệu sai theo schema/business rule | Chỉ rõ trường và dừng; hiếm khi tự retry cùng payload |
| `401` | Token người dùng hết hạn hoặc credential worker hỏng | Client xác thực lại nếu lỗi client; operator sửa identity nếu lỗi workload |
| `403` | Chính sách user bị từ chối hoặc RBAC worker sai | Nếu policy: hướng phê duyệt; nếu worker RBAC: báo platform |
| `404` | Artifact thật sự không có, hoặc trạng thái chưa đồng bộ giữa các hệ thống | Phân loại theo hợp đồng API và giai đoạn; không retry mọi `404` |
| `409` | Tên tài nguyên trùng, phiên bản cạnh tranh, hoặc job đã tồn tại | Kiểm tra owner và idempotency; có trường hợp sửa input, có trường hợp đọc lại rồi thử |
| `412 Precondition Failed` | Điều kiện version/ETag không còn đúng | Lấy dữ liệu mới, quyết định cập nhật hoặc báo xung đột |
| `429` | Rate limit tạm thời | Thường retry theo `Retry-After` và ngân sách chung |
| `500` / `502` / `503` / `504` | Lỗi hệ thống đích, gateway hoặc timeout | Có thể retry sau kiểm tra side effect; nếu lặp nhiều thì escalate |
| Timeout khi tạo resource | Có thể đã tạo thành công nhưng phản hồi thất lạc | `UNKNOWN_OUTCOME`; tra cứu bằng operation key/resource ID trước khi lặp |
| Kubernetes rollout deadline exceeded | Deployment có thể đã được patch, chỉ Pod chưa Ready | Kiểm tra Deployment/conditions/image, không patch mù |
| TLS certificate không hợp lệ cố định | Cấu hình tin cậy hoặc endpoint sai | Thường là lỗi platform/security cần sửa, không retry vô hạn |
| DNS lỗi liên tục do tên endpoint sai | Lỗi cấu hình endpoint hoặc mạng | Tách lỗi tên sai với hạ tầng DNS tạm thời bằng bằng chứng |

Không thể kết luận “5xx = retry mãi” hay “4xx = developer sửa” trong mọi bối cảnh. `403` có thể là policy hay RBAC platform; `404` có thể là eventual consistency hoặc một image digest sai; `409` có thể là xung đột do thao tác được lặp lại an toàn. **Chính sách theo dependency và loại thao tác** phải quyết định sau cùng.

## 7. Timeout và kết quả không rõ: xác minh trước khi phát lại side effect

Giả sử worker gọi `CreateDatabase(serviceId, requestKey)`, cloud provider tạo database nhưng kết nối đứt ngay trước khi phản hồi. Worker không biết lệnh đã thành công. Nếu retry `CreateDatabase` với tên ngẫu nhiên mới, IDP có thể tạo hai database và phát sinh chi phí.

~~~mermaid
flowchart TD
    A["Worker gọi CreateDatabase"] --> B{"Nhận được kết quả?"}
    B -->|Thành công xác định| S["Lưu resource ID, SUCCEEDED"]
    B -->|Lỗi dữ liệu/chính sách xác định| F["Dừng: ACTION_REQUIRED/BLOCKED_POLICY"]
    B -->|Timeout/mất phản hồi| U["UNKNOWN_OUTCOME"]
    U --> R["Tra cứu theo operation key / resource ID ổn định"]
    R --> C{"Bằng chứng từ hệ thống đích"}
    C -->|Tài nguyên tồn tại và đúng intent| S
    C -->|Không tồn tại, được xác nhận an toàn để thử lại| T["Retry có idempotency, backoff và deadline"]
    C -->|Không thể xác định| H["VERIFYING hoặc NEEDS_PLATFORM_ACTION"]
    T --> A
~~~

Nguyên tắc thực tế:

1. Mỗi thao tác có **operation key ổn định**, ví dụ `operationId:stepKey` hoặc tên tài nguyên có thể kiểm tra.
2. Nếu provider hỗ trợ idempotency key, dùng key đó qua mọi attempt **cho cùng một ý định** và hiểu rõ thời hạn lưu key của provider.
3. Nếu không hỗ trợ, thực hiện `get/describe/list` có kiểm tra ownership/tags hoặc dùng `create-or-update` khi API cho phép.
4. Đừng tin một lệnh `get` trả `404` ngay lập tức nếu provider có eventual consistency; cần khoảng chờ/điều kiện xác nhận phù hợp với tài nguyên.
5. Kết quả tra cứu phải khớp **tenant, service, loại tài nguyên và cấu hình**; gặp tài nguyên cùng tên nhưng owner khác không được “nhận làm của mình”.
6. Khi không thể khẳng định an toàn, dừng ở `VERIFYING`/`NEEDS_PLATFORM_ACTION` và chuyển xử lý có kiểm soát thay vì thử lại vô hạn.

Mục tiêu là **hiệu ứng nghiệp vụ idempotent**, không giả định queue hoặc workflow engine đảm bảo exactly-once cho một API bên ngoài.

## 8. Thiết kế một bộ phân loại lỗi có giải thích được quyết định

Một worker nên trả về **kết quả có cấu trúc**, thay vì ném exception tùy ý lên portal.

Ví dụ taxonomy nội bộ:

~~~yaml
error:
  code: REGISTRY_RATE_LIMITED
  category: TRANSIENT
  source: artifact_registry
  operation: ResolveImageDigest
  retryable: true
  retryAfterSeconds: 20
  outcomeKnown: true
  userAction: NONE
  publicMessage: "Registry đang giới hạn tốc độ; hệ thống sẽ tự thử lại."
  correlationId: "corr_7b2a"
~~~

`outcomeKnown: true` ở đây áp dụng cho thao tác **đọc** digest đã bị rate limit trước khi tạo side effect. Với thao tác ghi bị timeout, nên có một trạng thái `UNKNOWN_OUTCOME` và đường đối soát riêng.

### Mã giả classifier có ngữ cảnh

Các type và adapter sau là **mã giả**, không phải API của thư viện cụ thể. Bảng phân loại thực tế cần được quản trị theo mỗi loại dependency.

~~~python
def classify_failure(error, context):
    # Quyết định đã biết từ policy engine.
    if error.kind == "PolicyDenied":
        return Decision(
            category="POLICY_DENIED",
            retry=False,
            action=error.approved_user_action,  # Có thể là REQUEST_APPROVAL.
            code=error.safe_code,
        )

    # Validation đã xác định request không hợp lệ.
    if error.kind == "ValidationError":
        return Decision(
            category="INVALID_INPUT",
            retry=False,
            action="EDIT_REQUEST",
            code=error.safe_code,
            field_errors=error.safe_field_errors,
        )

    # Cùng mã HTTP có thể mang nhiều nghĩa.
    if error.http_status == 403:
        if context.caller == "worker" and context.target == "kubernetes":
            return Decision(
                category="PLATFORM_DEFECT",
                retry=False,
                action="CONTACT_PLATFORM",
                code="WORKER_RBAC_DENIED",
            )
        return Decision(
            category="POLICY_DENIED",
            retry=False,
            action="REQUEST_ACCESS",
            code="ACCESS_DENIED",
        )

    # Ghi ra hệ thống khác rồi mất phản hồi: chưa biết tác động.
    if error.kind in ("Timeout", "ConnectionLost") and context.may_have_sent_write:
        return Decision(
            category="UNKNOWN_OUTCOME",
            retry=False,           # Chưa retry side effect ngay.
            action="VERIFY_EFFECT",
            code="WRITE_OUTCOME_UNKNOWN",
        )

    # Chỉ retry khi có lý do và điều kiện an toàn.
    if error.http_status in (429, 502, 503) and context.effect_is_retry_safe:
        return Decision(
            category="TRANSIENT",
            retry=True,
            action="BACKOFF",
            code="DEPENDENCY_TEMPORARY_FAILURE",
            retry_after=error.retry_after,
        )

    return Decision(
        category="NEEDS_TRIAGE",
        retry=False,
        action="CONTACT_PLATFORM",
        code="UNCLASSIFIED_DEPENDENCY_FAILURE",
    )
~~~

Trong code thật phải tránh suy luận sai rằng **mọi** `403` từ Kubernetes đều là lỗi platform. Nếu một worker được thiết kế cố ý **không có quyền** thực thi thao tác ngoài phạm vi, đó có thể là chính sách phòng vệ hoạt động đúng. Cần ghi lại loại job, mục tiêu được phép, ServiceAccount, policy decision và expected RBAC để kết luận “lỗi cấu hình” hay “yêu cầu bị từ chối”. Mã giả cố tình giản lược để minh họa lý do cần có `context`.

### Hai giai đoạn quyết định

Nên tách:

- **Phân loại nguyên nhân:** nguồn, mã lỗi gốc, dữ liệu kiểm chứng, tác động đã xảy ra hay chưa.
- **Quyết định vận hành:** có retry không, lúc nào, ai xử lý tiếp, hiện trạng nào hiển thị, có thể nhận revision mới không.

Một lỗi `TRANSIENT` nhưng **đã hết retry budget** phải dừng tự động và chuyển xử lý platform; bản chất có thể vẫn là tạm thời, nhưng quyết định vận hành đã thay đổi. Điều này giúp báo cáo rõ “registry gián đoạn lâu” thay vì biến thành “dữ liệu người dùng sai”.

## 9. Liên kết phân loại lỗi với state machine của job

Với các operation bất đồng bộ, không nên chỉ có `RUNNING/FAILED`. Một state machine gọn có thể biểu diễn cả **retry tự động** và **chờ hành động từ con người**:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING: Worker claim
    RUNNING --> SUCCEEDED: Đã xác minh kết quả
    RUNNING --> RETRY_SCHEDULED: Lỗi tạm thời, còn retry budget
    RETRY_SCHEDULED --> RUNNING: Đến thời điểm retry
    RUNNING --> VERIFYING: Side effect chưa rõ kết quả
    VERIFYING --> SUCCEEDED: Tìm thấy kết quả đúng
    VERIFYING --> RETRY_SCHEDULED: Xác minh an toàn để thử lại
    VERIFYING --> NEEDS_PLATFORM_ACTION: Không thể xác minh trong deadline
    RUNNING --> ACTION_REQUIRED: Dữ liệu cần sửa
    RUNNING --> BLOCKED_POLICY: Thiếu quyền hoặc phê duyệt
    RUNNING --> NEEDS_PLATFORM_ACTION: Lỗi nền tảng hoặc hết retry
    ACTION_REQUIRED --> FAILED: Kết thúc revision hiện tại
    BLOCKED_POLICY --> FAILED: Từ chối cuối/hết hạn
    BLOCKED_POLICY --> RUNNING: Approval mới hợp lệ, kiểm tra lại
    SUCCEEDED --> [*]
    FAILED --> [*]
    NEEDS_PLATFORM_ACTION --> FAILED: Đóng sau điều tra
~~~

Ở đây `ACTION_REQUIRED` và `BLOCKED_POLICY` có thể là trạng thái tạm trong một **operation hỗ trợ sửa/phê duyệt**, hoặc trạng thái cuối của một attempt mà revision mới được tạo riêng. Hãy chọn một hợp đồng nhất quán. Nếu job đã `FAILED`, đừng âm thầm đưa nó trở lại `RUNNING` khi không có yêu cầu, version và audit rõ ràng.

Đặc biệt, **không giữ worker chiếm tài nguyên** trong khi chờ người dùng chỉnh cấu hình hoặc phê duyệt. Lưu điều kiện chờ, người có trách nhiệm, hạn xử lý, rồi trả worker về pool. Khi có sự kiện sửa/phê duyệt mới, xác thực lại quyền và kiểm tra chính sách trước khi mở khóa bước.

### Ghi quyết định vào durable store

Các dữ kiện nên lưu theo từng step/attempt:

~~~json
{
  "operationId": "op_9c14",
  "step": "resolve_image",
  "attempt": 3,
  "status": "RETRY_SCHEDULED",
  "failure": {
    "category": "TRANSIENT",
    "code": "REGISTRY_RATE_LIMITED",
    "source": "artifact_registry",
    "outcome": "KNOWN_NO_WRITE"
  },
  "nextRunAt": "2026-12-01T09:05:00Z",
  "retryBudgetRemaining": 2,
  "correlationId": "corr_7b2a"
}
~~~

Khi worker quyết định `RETRY_SCHEDULED`, hãy ghi **trạng thái và thời điểm retry một cách bền vững** trước khi ack message. Dùng transactional outbox hoặc scheduler đọc trạng thái để không mất lượt retry nếu tiến trình chết sau commit. Consumer phải chấp nhận giao message lặp, claim có điều kiện và dùng idempotency ở side effect. Chỉ cập nhật job thành công khi có bằng chứng từ bước thực thi.

## 10. Thiết kế thông báo lỗi cho lập trình viên

Đội platform không nên yêu cầu developer phân tích stack trace hoặc log Kubernetes từ cluster. Giao diện self-service cần trình bày **ngôn ngữ nghiệp vụ, người chịu trách nhiệm và thao tác có thể làm**.

| Tình huống | Thông điệp nên hiển thị | Hành động khả dụng |
| --- | --- | --- |
| Registry bị rate limit, còn retry | “Registry tạm giới hạn tốc độ; nền tảng sẽ thử lại theo lịch.” | Xem tiến trình; không cần gửi lại request |
| Image digest không tồn tại | “Không tìm thấy digest đã chọn trong registry được hỗ trợ.” | Chọn/push image hợp lệ, gửi revision mới |
| Thiếu quyền deploy production | “Team của bạn chưa có quyền triển khai production.” | Xem quy trình xin quyền hoặc chọn `dev` |
| Approval chưa có | “Yêu cầu đang chờ phê duyệt từ vai trò được ủy quyền.” | Xem trạng thái phê duyệt, không tự bỏ qua |
| Worker Kubernetes RBAC bị sai | “Nền tảng chưa thể thực hiện yêu cầu; đội platform đã nhận mã sự cố.” | Theo dõi trạng thái/tạo ticket liên kết nếu cần |
| Timeout sau tạo DB, kết quả chưa rõ | “Đang xác minh kết quả cấp tài nguyên để tránh tạo trùng.” | Theo dõi trạng thái; hạn chế bấm tạo lại |
| Retry hết ngân sách | “Dịch vụ phụ thuộc chưa phục hồi trong thời gian cho phép.” | Xem mã sự cố và bước tiếp theo từ platform |

Một error response chuẩn hóa có thể gồm:

~~~json
{
  "operationId": "op_9c14",
  "status": "ACTION_REQUIRED",
  "error": {
    "code": "INVALID_IMAGE_REFERENCE",
    "category": "INVALID_INPUT",
    "message": "Image digest không hợp lệ. Chọn digest từ bản build đã xuất bản.",
    "fieldErrors": [
      {"path": "image", "reason": "EXPECTED_IMMUTABLE_DIGEST"}
    ],
    "retryable": false,
    "action": "EDIT_REQUEST",
    "documentationUrl": "/docs/deployment-images",
    "correlationId": "corr_7b2a"
  }
}
~~~

Đây là API schema minh họa. `documentationUrl` nên trỏ tới hướng dẫn nội bộ thực sự khi triển khai, không suy ra từ ví dụ này. Tránh đưa hostname nội bộ nhạy cảm, raw provider exception, token, manifest chứa secret hoặc stack trace vào phản hồi của người dùng.

**Quy tắc thiết kế UX:** nếu IDP biết chắc lỗi cần người dùng sửa, nút chính là **Edit request** hoặc **Request approval**, không phải **Retry**. Nếu nền tảng tự retry, hãy cho biết đã lên lịch khi nào. Nếu platform có trách nhiệm xử lý, hiển thị trạng thái điều tra và một mã theo dõi duy nhất.

## 11. Ai là người chịu trách nhiệm tiếp theo?

Khi phân loại lỗi, hãy chuyển từ “exception gì?” sang câu hỏi **“ai sở hữu bước tiếp theo?”**.

| Chủ thể | Trách nhiệm | Không nên phải làm |
| --- | --- | --- |
| **Developer** | Sửa tham số, chọn artifact hợp lệ, thực hiện yêu cầu quyền theo quy trình | Đọc log cluster đặc quyền để đoán lỗi hạ tầng |
| **Approver/owner** | Quyết định yêu cầu vượt quyền/quota trong phạm vi được ủy quyền | Phê duyệt qua đường tắt không audit |
| **Worker/scheduler** | Retry lỗi tạm thời, quan sát kết quả không chắc chắn, lưu trạng thái | Tự bỏ qua policy vì retry nhiều lần |
| **Platform operator** | Khắc phục identity/RBAC, mapping catalog, template/platform defect, sự cố provider kéo dài | Yêu cầu developer “thử lại cho đến khi được” |
| **Security/policy owner** | Làm rõ lý do từ chối, quy trình ngoại lệ có kiểm soát | Chuyển nguyên tắc an toàn thành lỗi tạm thời để tiện vượt qua |

Một sự kiện `NEEDS_PLATFORM_ACTION` nên tạo alert hoặc backlog vận hành **theo quy trình đã có**, với log/correlation ID và gợi ý runbook. Không mặc định mọi lỗi platform phải tự động gửi email cho toàn bộ đội; cần phân nhóm theo mức độ ảnh hưởng và tránh alert storm.

Ví dụ khi policy từ chối vì quota, developer có thể yêu cầu tăng quota. Việc **được duyệt quota mới** phải là quyết định mới có audit; không chỉ đổi trường `retryable=true` rồi chạy lại bằng quyền cũ. Chính sách cần người dùng sửa đôi khi có thể khắc phục bằng đổi cấu hình, nhưng đôi khi đúng là chặn tuyệt đối; UX phải nói rõ khác biệt.

## 12. Chặn vòng lặp retry gây hại và “retry storm”

Tự động retry là công cụ khôi phục, đồng thời cũng là nguồn gây sự cố thứ cấp nếu sử dụng sai. Hãy đặt cơ chế bảo vệ ở nhiều lớp:

1. **Giới hạn attempt và deadline:** một job không thể chiếm worker vô thời hạn. Retry budget nên có giới hạn theo loại thao tác.
2. **Backoff + jitter:** phân tán lần gọi mới để tránh dồn vào dependency vừa phục hồi.
3. **Tôn trọng rate limit:** lấy tín hiệu `Retry-After` đúng định dạng và áp concurrency cap theo provider/team.
4. **Per-tenant fairness:** giới hạn số job/attempt đồng thời để một nhóm không làm nghẽn mọi nhóm.
5. **Circuit breaker hoặc tạm ngừng phụ thuộc:** khi nhà cung cấp đang lỗi hàng loạt, giảm yêu cầu mới và cho biết hệ thống đang gián đoạn thay vì phát hàng triệu retry.
6. **Retry đúng bước:** giữ kết quả bước thành công, không chạy lại toàn bộ chuỗi tạo tài nguyên.
7. **Phân loại lỗi trước mỗi lần retry:** sau khi phát hiện lỗi thực sự không thể phục hồi hoặc policy bị thu hồi, dừng tự retry.
8. **Reconciliation khi side effect không chắc chắn:** xác nhận điều kiện đích, sau đó mới cho phép thực thi lại.

### Một policy retry “có điều kiện”

~~~python
def should_retry(decision, attempt, operation):
    if decision.category == "UNKNOWN_OUTCOME":
        return False  # Ưu tiên verify/reconcile.

    if decision.category != "TRANSIENT":
        return False

    if not operation.side_effect_is_retry_safe:
        return False

    if attempt.number >= operation.max_attempts:
        return False

    if operation.deadline_expired:
        return False

    if operation.canceled or not operation.policy_still_allows_execution:
        return False

    return True
~~~

Đây chỉ là mã giả tách phần **policy retry** khỏi phần phân loại lỗi. Trong triển khai thực, việc kiểm tra `policy_still_allows_execution` cần liên kết với hệ thống policy/approval và quyền của người dùng; không dựa trên một cờ cũ trong payload.

Không nên “đưa mọi lỗi vào DLQ rồi quên”. DLQ hoặc operation thất bại cuối phải có owner, cảnh báo, retention, nguyên nhân, công cụ điều tra và quy trình **re-drive có kiểm tra dữ liệu/policy/idempotency**. Re-drive sau khi đội platform sửa RBAC có thể hợp lệ; re-drive job bị từ chối quyền production mà chưa có approval là sai.

## 13. Ghi log, chỉ số và điều tra nguyên nhân

IDP phục vụ nhiều nhóm nên một tỷ lệ lỗi tổng hợp khó chỉ ra vấn đề nằm ở đâu. Nên phân tách theo **category, normalized error code, source, operation type và môi trường**; tránh gắn `operationId` hoặc `userId` làm label metric có cardinality cao.

Các tín hiệu hữu ích:

| Chỉ số/log | Điều gì được nhìn thấy? | Hành động gợi ý |
| --- | --- | --- |
| `idp_job_failures_total{category,source,operation}` | Tỷ lệ lỗi tạm thời, dữ liệu, policy, platform thay đổi ra sao | Ưu tiên nguyên nhân thật |
| `idp_retry_attempts_total{source,code}` | Hệ thống có đang retry quá nhiều vào một dependency? | Điều chỉnh backoff/circuit breaker |
| `idp_retry_exhausted_total{operation}` | Bao nhiêu job đã hết ngân sách mà vẫn không xong? | Điều tra provider và runbook |
| `idp_unknown_outcome_jobs` | Có bao nhiêu thao tác chưa biết đã tạo side effect hay chưa? | Đối soát và tránh tạo trùng |
| `idp_action_required_age_seconds` | Developer có đang bị kẹt vì thông điệp hoặc hướng sửa không rõ? | Cải tiến UX/tài liệu |
| `idp_policy_denials_total{policy_code}` | Quy trình guardrail có gây ma sát không? | Rà soát chính sách và hướng phê duyệt |
| `idp_platform_action_age_seconds` | Lỗi do nền tảng mất bao lâu để được giải quyết? | Cải tiến trực ca và ownership |
| `idp_job_success_rate` | Lộ trình self-service có đáng tin không? | Đo tác động với developer |

Phân biệt **denial hợp lệ** với **sự cố dịch vụ**. Một request bị chặn vì vượt quota không nên tính giống như API server sập trong chỉ số reliability của nền tảng; nhưng tỷ lệ policy denial quá cao lại là tín hiệu quan trọng cho thiết kế sản phẩm, tài liệu hoặc default template.

Log có cấu trúc nên chứa `operationId`, `stepKey`, `attempt`, `correlationId`, `source`, `errorCode`, `category`, `outcomeCertainty`, `policyDecisionId` và `retryAt` nếu có. Tránh lưu token, kubeconfig, body chứa secret hoặc thông tin nhạy cảm từ exception; chỉ cấp quyền xem log theo vai trò.

### Ví dụ phân tích

Trong một tuần có 500 request deploy:

- 45 request bị từ chối vì image không nằm trong registry được duyệt. **Vấn đề sản phẩm/chính sách hoặc quy trình build**: cải tiến template và hướng dẫn, không tăng số lần retry.
- 30 request chờ approval production quá hạn. **Vấn đề quy trình phê duyệt**: xem lại ownership, SLA và notification.
- 20 request bị `503` từ registry và tự phục hồi trong hai lần thử. **Retry đang tạo giá trị**: theo dõi độ trễ thực tế.
- 10 request fail vì worker thiếu quyền patch Deployment đúng phạm vi. **Vấn đề nền tảng**: rà soát RBAC và regression test.
- 5 request timeout khi tạo database, trạng thái chưa rõ. **Vấn đề an toàn side effect**: cần reconciliation trước khi re-drive.

Các con số chỉ là ví dụ minh họa. Nếu gộp tất cả thành “110 lỗi cần retry”, đội platform sẽ đầu tư sai chỗ và có thể tạo nhiều tài nguyên trùng.

## 14. Kiểm chứng bằng các tình huống thực tế

Bộ kiểm thử nên tập trung vào **định tuyến hành động**, chứ không chỉ kỳ vọng một exception cụ thể.

| Kịch bản | Phân loại kỳ vọng | Điều cần kiểm chứng |
| --- | --- | --- |
| Registry `503` trong thời gian ngắn, request chỉ đọc digest | `TRANSIENT` | Có backoff, retry trong deadline, không tạo request mới trên portal |
| Registry `429` có `Retry-After` | `TRANSIENT` | Tôn trọng lịch, quota, jitter và giới hạn đồng thời |
| Image digest sai schema | `INVALID_INPUT` | Không tạo job hoặc dừng ngay; chỉ rõ trường `image` |
| Image không tồn tại | `INVALID_INPUT` / `ARTIFACT_NOT_FOUND` | Không retry vô hạn một digest không có |
| Registry ngoài danh sách duyệt | `POLICY_DENIED` | Không gọi hệ thống đích bằng quyền cao; chỉ rõ đường sửa hợp lệ |
| Developer thiếu quyền production | `POLICY_DENIED` | Không retry để vượt chính sách; không lộ thông tin tenant khác |
| Approval production hết hạn trong khi chờ | `POLICY_DENIED` | Worker recheck; không thực thi với approval cũ |
| RBAC worker bị sửa sai và trả `403` | `PLATFORM_DEFECT` | Alert platform, không yêu cầu developer thay image |
| Timeout sau lệnh tạo DB | `UNKNOWN_OUTCOME` | Lookup bằng operation key/owner, không tạo trùng |
| Lease worker hết hạn giữa thao tác | Cần đối soát/fencing | Worker cũ không ghi đè job store; side effect có idempotency |
| Job retry vượt deadline | `NEEDS_PLATFORM_ACTION` hoặc terminal failure | Dừng retry, hiển thị nguyên nhân, runbook nhận việc |
| Input đã sửa nhưng gửi lại idempotency key cũ | `CONFLICT` theo API contract | Không âm thầm đổi payload của job đã cam kết |
| Lỗi provider trả `404` vì đồng bộ chậm | Phụ thuộc ngữ cảnh | Chỉ retry khi hợp đồng endpoint cho phép eventual consistency |
| Lỗi TLS chứng chỉ cố định | `PLATFORM_DEFECT` | Không tạo hàng nghìn retry vào endpoint lỗi |
| Policy engine không phản hồi | `TRANSIENT`/`DEPENDENCY_UNAVAILABLE` với fail-closed | Không suy ra `ALLOW` khi không thể xác thực quyền |

### Bài tập tình huống

**Tình huống A:** Portal báo `“Create database failed: timeout”`. Developer bấm **Retry** ba lần. Sau đó xuất hiện bốn database giống nhau. Hãy chỉ ra nguyên nhân thiết kế và phương án sửa.

**Gợi ý:** Timeout sau lệnh ghi là `UNKNOWN_OUTCOME`, không phải bằng chứng chưa tạo. Dùng operation key ổn định, idempotency của provider khi có, truy vấn resource theo tenant/service/owner, giới hạn số attempt và hiển thị trạng thái `VERIFYING`. UI không nên khuyến khích lặp request khi kết quả chưa xác định.

**Tình huống B:** Một nhóm luôn nhận `403` khi deploy `dev`. Developer đã đúng quyền trên portal, nhưng ServiceAccount mới của worker thiếu quyền `patch deployments`. Ai phải xử lý?

**Gợi ý:** So sánh policy của người gọi với quyền workload. Đó là vấn đề cấu hình execution plane do platform kiểm soát, không phải lỗi image hay thao tác tự sửa của developer. Operator phải kiểm tra RBAC được dự kiến và khắc phục trong phạm vi tối thiểu; không cấp `cluster-admin` để “chữa nhanh”.

**Tình huống C:** Một request cấp production database chờ phê duyệt trong hai ngày. Đến lúc phê duyệt, team đã bị thu hồi quyền tạo production resource. Có được retry hoạt động cấp tài nguyên?

**Gợi ý:** Không. Policy và điều kiện approval phải được kiểm tra ngay trước side effect. Yêu cầu đã tiếp nhận trước đó không bảo đảm quyền thực thi mãi mãi; đưa operation vào trạng thái bị chặn và hướng người dùng theo quy trình hợp lệ.

**Tình huống D:** Image registry thỉnh thoảng trả `503`; hệ thống tự retry và đa số job thành công sau vài phút. Developer vẫn mở ticket vì portal chỉ hiện `FAILED` mỗi khi một attempt lỗi.

**Gợi ý:** Tách trạng thái **attempt** khỏi trạng thái **operation**. Khi còn retry budget, operation nên hiển thị `RETRY_SCHEDULED` cùng mốc thử tiếp theo; chỉ báo thất bại cuối khi đã dùng hết đường khôi phục.

## 15. Checklist áp dụng trong thiết kế IDP

1. **Có taxonomy lỗi ổn định** (`TRANSIENT`, `INVALID_INPUT`, `POLICY_DENIED`, `PLATFORM_DEFECT`, `UNKNOWN_OUTCOME`) và chuẩn hóa mã từ dependency.
2. **Có ngữ cảnh để phân loại**: operation, bước, caller/worker identity, chính sách, hệ thống đích, có thể đã gửi side effect hay chưa.
3. **Có retry policy từng bước**: error allowlist, attempt/deadline, backoff + jitter, concurrency và tôn trọng rate limit.
4. **Có quy tắc chống tạo trùng**: operation key/idempotency, lease/fencing, đối soát sau timeout và không replay mù thao tác ghi.
5. **Có cổng quyền đúng thời điểm**: kiểm tra khi tiếp nhận và kiểm tra lại trước side effect; chính sách từ chối không được chuyển thành retry tự động.
6. **Có error contract cho developer**: mã lỗi an toàn, thông điệp dễ hiểu, trường cần sửa, người chịu trách nhiệm, hành động tiếp theo.
7. **Có durable state**: lưu attempt, category, next retry, deadline, audit và tín hiệu outbox trước khi ack; khôi phục được sau restart.
8. **Có quy trình platform triage**: lỗi identity/RBAC, template, provider kéo dài và unknown outcome có owner, alert, runbook và đường xử lý.
9. **Có metrics theo category/source**: phân biệt sự cố nền tảng với từ chối policy hợp lệ và ma sát trải nghiệm developer.
10. **Có kiểm thử tại ranh giới lỗi**: lost response sau side effect, approval bị thu hồi, provider rate limit, input sai, message lặp và worker restart.

### Ghi nhớ

**Retry chỉ giúp khi giữ nguyên ý định mà lỗi có khả năng tự phục hồi và việc lặp lại đủ an toàn.** Với dữ liệu sai, IDP phải chỉ ra chính xác điều developer cần sửa. Với chính sách từ chối, IDP phải bảo vệ ranh giới quyền và cung cấp con đường phê duyệt hoặc đổi phạm vi hợp lệ. Với kết quả ghi chưa rõ, phải đối soát trước khi thực thi lại. Phân loại đúng lỗi giúp lộ trình self-service vừa **đáng tin cậy, dễ hiểu, có thể vận hành**, vừa không biến quyền hạn chế và guardrail thành một vòng lặp thử lại thiếu kiểm soát.
