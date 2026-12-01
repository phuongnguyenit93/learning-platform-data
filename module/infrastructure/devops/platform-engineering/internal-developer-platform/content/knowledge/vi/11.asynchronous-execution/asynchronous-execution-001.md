# Tách tiếp nhận yêu cầu khỏi worker thực thi có quyền hạn chế

Trong **Internal Developer Platform (IDP)**, lập trình viên kỳ vọng có thể tự tạo dịch vụ, yêu cầu tài nguyên và triển khai phần mềm qua các lộ trình chuẩn mà không cần mở ticket cho đội vận hành. Một nút **Deploy** có vẻ đơn giản, nhưng phía sau nó có thể phải kiểm tra chính sách, đọc service catalog, cập nhật Deployment trên Kubernetes, chờ rollout và ghi nhật ký kiểm toán. Một số bước mất hàng phút, có thể thất bại tạm thời hoặc cần thử lại.

Đối với học phần **`DEVOPS_INTERNAL_DEVELOPER_PLATFORM`**, bài này tập trung vào một nguyên tắc thiết kế quan trọng của nền tảng như một sản phẩm nội bộ: **thành phần tiếp nhận yêu cầu chỉ xác thực, quyết định có tiếp nhận và ghi nhận công việc; worker riêng biệt mới thực hiện tác vụ với quyền tối thiểu cần thiết**. Hai thành phần có vòng đời, tài khoản dịch vụ, khả năng mở rộng và phạm vi tin cậy khác nhau.

## 1. Vì sao phải tách hai trách nhiệm?

Giả sử lập trình viên yêu cầu triển khai image mới của `orders-api` lên môi trường `dev`. Nếu HTTP handler trực tiếp sử dụng một tài khoản có quyền sửa nhiều namespace rồi chờ Kubernetes rollout hoàn tất, hệ thống gặp nhiều vấn đề cùng lúc:

- **Độ trễ và độ bền:** request có thể hết thời gian chờ dù việc triển khai vẫn chạy; mất kết nối khiến người dùng không biết có nên bấm lại hay không.
- **Ranh giới bảo mật:** API công khai với nhiều người dùng đồng thời nắm thông tin xác thực hạ tầng. Lỗi xử lý đầu vào hoặc lộ bí mật tại tầng API có thể mở rộng thành quyền sửa tài nguyên.
- **Khả năng phục hồi:** khi API pod bị khởi động lại, việc đang xử lý trong bộ nhớ có thể mất trạng thái; retry ở phía client dễ gây tác vụ trùng.
- **Khả năng vận hành:** tác vụ triển khai chậm giữ tài nguyên HTTP, khó đặt giới hạn đồng thời theo nhóm, môi trường hoặc loại yêu cầu.

Một API trả về `202 Accepted` chỉ giải quyết **cách phản hồi HTTP**. Muốn xử lý bất đồng bộ đáng tin cậy còn cần bản ghi công việc bền vững, cơ chế chuyển giao, worker có giới hạn quyền, trạng thái quan sát được và quy tắc retry rõ ràng. Việc đưa code hiện tại vào một thread chạy nền trong tiến trình API cũng chưa tạo ra những đảm bảo này.

### Ranh giới trách nhiệm

| Thành phần | Được làm | Không nên được làm |
| --- | --- | --- |
| API tiếp nhận (request API) | Xác thực người gọi, kiểm tra quyền yêu cầu, chuẩn hóa dữ liệu, áp quota, tạo job và trả mã theo dõi | Giữ kubeconfig quyền cao, chạy `kubectl` hoặc chờ rollout trong luồng HTTP |
| Job store và transactional outbox | Lưu yêu cầu, trạng thái, khóa chống trùng, sự kiện cần gửi hàng đợi | Tự quyết định thay người gọi một thay đổi hạ tầng có được phép hay không |
| Broker / queue | Phân phối tín hiệu có job cần xử lý; hỗ trợ giao lại khi worker lỗi | Trở thành nguồn chân lý của danh tính, quyền hay nội dung cấu hình tài nguyên |
| Worker thực thi | Nhận job đã lưu, xác minh lại điều kiện, dùng danh tính workload riêng để thực hiện một loại thao tác được cho phép, cập nhật kết quả | Tin tuyệt đối nội dung message; dùng tài khoản quản trị chung cho mọi thao tác |
| Policy engine / service catalog | Cung cấp quy tắc phê duyệt, ánh xạ dịch vụ → đích triển khai và cấu hình được quản trị | Chấp nhận namespace, cluster hoặc quyền đích tùy ý chỉ vì client đưa vào payload |

## 2. Kiến trúc tham chiếu

```mermaid
flowchart LR
    D["Developer / CI"] -->|POST yêu cầu| A
    D -->|GET trạng thái| A

    subgraph CP["Control plane: tiếp nhận"]
        A["API: authn, authz, validation, quota"]
        J[("Job store")]
        O[("Transactional outbox")]
        R["Outbox relay"]
        A -->|Một transaction| J
        A -->|Một transaction| O
        O --> R
        A -->|Đọc trạng thái| J
    end

    R --> Q[("Queue / broker")]

    subgraph EP["Execution plane: quyền giới hạn"]
        W["Worker: claim, recheck, execute"]
        P["Policy + service catalog"]
        T["Tài nguyên đích: namespace dev"]
        W -->|Kiểm tra mục tiêu và chính sách| P
        W -->|Workload identity / RBAC| T
    end

    Q -->|job_id| W
    W -->|Trạng thái, kết quả, audit| J
```

Đường biên quan trọng nằm giữa **nhận yêu cầu từ người dùng** và **thực hiện tác động lên hạ tầng**. Dù hàng đợi nằm trong mạng nội bộ, worker vẫn phải coi message là dữ liệu chưa đáng tin và phải kiểm tra một lần nữa trước khi sử dụng quyền thực thi.

Không phải tất cả job đều cần cùng một worker. Có thể tách worker triển khai lên `dev`, worker tạo repository, worker cấp database và worker xử lý yêu cầu đặc quyền cao. Mỗi loại được cấp quyền theo đúng API, môi trường và phạm vi tài nguyên của nó.

## 3. Một yêu cầu đi qua hệ thống như thế nào?

Ví dụ người dùng muốn triển khai phiên bản mới của `orders-api`:

1. **Người dùng gọi API.** Gateway/API xác thực token người dùng hoặc CI; lấy `subject`, `team` và tổ chức từ nguồn danh tính đã kiểm chứng, không lấy từ các trường tự khai trong JSON.
2. **Tiếp nhận có điều kiện.** API kiểm tra người gọi có quyền yêu cầu deploy `orders-api` lên `dev`; xác thực image digest, hạn mức, quy trình chuẩn và policy hiện tại. Nếu cần phê duyệt, job ở trạng thái chờ phê duyệt và chưa được cấp quyền thực thi.
3. **Ghi bền vững.** Trong cùng một transaction, API tạo job kèm dữ liệu đã chuẩn hóa và ghi một outbox event `JobRequested`. Đây là ranh giới cam kết nhận việc.
4. **Trả phản hồi nhanh.** API trả `202 Accepted`, `job_id` và địa chỉ đọc trạng thái. `Accepted` không có nghĩa là đã deploy thành công.
5. **Phát tín hiệu.** Outbox relay chuyển event lên queue; có thể gửi lặp khi relay lỗi sau khi gửi nhưng trước khi đánh dấu đã gửi.
6. **Worker giành quyền xử lý (claim).** Worker đọc `job_id`, giành lease bằng cập nhật có điều kiện và tải job từ job store. Message không mang kubeconfig, access token của người dùng hoặc mệnh lệnh shell.
7. **Worker kiểm tra trước thực thi.** Worker xác minh loại job, trạng thái phê duyệt, policy hiện hành, mapping từ catalog và quyền trên đích. Nếu quyền người dùng đã bị thu hồi lúc chờ queue, job có thể bị từ chối theo chính sách của nền tảng.
8. **Thực hiện và xác nhận.** Worker dùng workload identity và quyền Kubernetes giới hạn để patch image cho Deployment đã được xác định; theo dõi rollout với deadline rõ ràng, rồi lưu trạng thái và kết quả.
9. **Người dùng theo dõi.** Portal hoặc CLI đọc trạng thái, mốc thời gian, lỗi an toàn và đường dẫn log/audit đã được phân quyền; có thể hiển thị thông báo sau cùng mà không giữ kết nối HTTP ban đầu.

### Hợp đồng API nhỏ và rõ

Ví dụ request do người dùng gửi:

```http
POST /v1/deployments HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: deploy-orders-20261201-a17
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "image": "registry.example.com/orders/orders-api@sha256:<digest>"
}
```

`<digest>` tượng trưng cho mã băm image hợp lệ; API thực tế phải kiểm tra đầy đủ định dạng digest và chính sách registry. Người gọi **không** được tự quyết `cluster_admin`, `service_account`, `namespace` hay lệnh shell trong request. IDP tra các giá trị này từ catalog và cấu hình đã được quản trị.

Phản hồi khi job được ghi thành công:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job_8f2c
Retry-After: 3
Content-Type: application/json

{
  "jobId": "job_8f2c",
  "status": "QUEUED",
  "links": { "self": "/v1/jobs/job_8f2c" }
}
```

Theo dõi tiến trình:

```http
GET /v1/jobs/job_8f2c HTTP/1.1
Authorization: Bearer <user-access-token>
```

```json
{
  "jobId": "job_8f2c",
  "operation": "DEPLOY_IMAGE",
  "service": "orders-api",
  "environment": "dev",
  "status": "SUCCEEDED",
  "attempts": 1,
  "result": { "deployment": "orders-api", "observedImage": "sha256:<digest>" },
  "finishedAt": "2026-12-01T09:03:12Z"
}
```

API đọc job phải kiểm tra **quyền xem từng job**. Việc biết một `jobId` không cho phép đọc thông tin công việc của tenant khác. Với cùng `Idempotency-Key` trong cùng phạm vi người gọi và cùng nội dung, API trả về cùng job; nếu tái sử dụng key cho payload khác, trả lỗi xung đột (chẳng hạn `409 Conflict`).

## 4. Lưu job và chuyển giao không làm mất yêu cầu

Nếu API ghi database xong rồi tiến trình chết ngay trước khi publish message, job sẽ bị kẹt nếu không có cách khôi phục. Ngược lại, publish trước rồi ghi database thất bại có thể khiến worker nhận một job không tồn tại. **Transactional outbox** giải quyết khoảng trống này khi job store và outbox cùng nằm trong một cơ sở dữ liệu giao dịch:

```sql
BEGIN;

INSERT INTO platform_jobs
    (id, tenant_id, requester_subject, operation, payload,
     status, idempotency_key, request_hash)
VALUES
    (:job_id, :tenant_id, :subject, 'DEPLOY_IMAGE', :validated_payload,
     'QUEUED', :idempotency_key, :request_hash);

INSERT INTO outbox_events (id, aggregate_id, event_type, payload)
VALUES (:event_id, :job_id, 'JobRequested', :event_payload);

COMMIT;
```

Đây là SQL minh họa luồng giao dịch, giả định bảng và ràng buộc đã được thiết kế. Triển khai thực tế cần thêm khóa duy nhất cho phạm vi idempotency, index theo trạng thái/deadline, transaction isolation phù hợp và policy truy cập dữ liệu. Relay đọc các outbox event chưa gửi, publish rồi đánh dấu; job bị bỏ sót hoặc outbox event chưa phát có thể được phát hiện và xử lý lại.

**Chọn nguồn chân lý:** job store quản lý trạng thái và ý định đã tiếp nhận; queue chỉ chuyển **tín hiệu** như `{ "jobId": "job_8f2c", "schemaVersion": 1 }`. Nếu queue bị xóa, có thể dựng lại tín hiệu từ job/outbox. Không đặt token, mật khẩu, kubeconfig hay cả nội dung cấu hình nhạy cảm vào queue; giảm dữ liệu trong message cũng giúp quản lý phiên bản schema dễ hơn.

Nếu dùng dịch vụ queue có tính năng transaction kết hợp với storage riêng, cần kiểm tra đúng đảm bảo giao dịch của từng hệ thống. Không được mặc định rằng hai lệnh ghi trên hai hệ thống độc lập sẽ luôn cùng thành công.

## 5. Worker có quyền tối thiểu được thiết kế ra sao?

### Tách ba danh tính

| Danh tính | Vai trò | Quyền phù hợp |
| --- | --- | --- |
| **Người gọi** (`developer`/CI) | Đề xuất ý định; được xét quyền trên service và môi trường | Quyền `request deploy` theo nhóm và service, không có quyền hạ tầng trực tiếp |
| **API service identity** | Ghi job, outbox và đọc policy phục vụ tiếp nhận | Quyền đọc/ghi dữ liệu control plane cần thiết, không có quyền patch Kubernetes Deployment |
| **Worker workload identity** | Thực hiện một loại thao tác cụ thể | Chỉ quyền thao tác trên đích đã được giới hạn, token ngắn hạn; không nhận token người gọi để tái sử dụng |

Worker nên được tổ chức theo **lớp quyền**. Chẳng hạn worker deploy lên một namespace `dev` chỉ cần `get` và `patch` một Deployment; worker cấp database có cơ chế cấp quyền riêng; tác vụ tạo namespace mới cần một luồng quản trị được kiểm soát khác. Gộp tất cả vào một worker `platform-admin` làm mất phần lớn giá trị của việc tách execution plane.

### Ví dụ RBAC cho Deployment cụ thể

Giả sử worker chỉ sửa Deployment `orders-api` trong namespace đã tồn tại `team-orders-dev`. Role dưới đây là một lớp giới hạn quyền ở phía Kubernetes:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deploy-orders-dev
  namespace: team-orders-dev
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: patch-orders-api
  namespace: team-orders-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deploy-orders-dev
  namespace: team-orders-dev
subjects:
  - kind: ServiceAccount
    name: deploy-orders-dev
    namespace: team-orders-dev
roleRef:
  kind: Role
  name: patch-orders-api
  apiGroup: rbac.authorization.k8s.io
```

Role này **không** cho phép tạo namespace, đọc Secret, sửa Deployment khác hoặc làm việc trên toàn cluster. Đây là ví dụ quyền hạ tầng, chưa đủ thay thế authorization nghiệp vụ: worker vẫn cần xác minh `orders-api` và `dev` là mục tiêu được duyệt, còn tài khoản của worker chỉ nên được dùng trong workload cụ thể của nhóm/môi trường tương ứng.

Tùy kiến trúc, có thể dùng Kubernetes ServiceAccount token được chiếu vào Pod với thời hạn/audience phù hợp hoặc workload identity của hạ tầng đám mây. Cần kiểm soát việc gắn ServiceAccount vào Pod, giới hạn network egress, cô lập tenant, tránh image không được tin cậy và không mount host socket hay cluster credential dùng chung. RBAC không hạn chế được mọi hành vi mạng, container hoặc ứng dụng; nó chỉ giới hạn lệnh gọi API Kubernetes theo cấu hình quyền hiện có.

### Những ranh giới phải kiểm tra hai lần

**Lúc tiếp nhận** API kiểm tra người dùng có thể *yêu cầu* thao tác nào. **Lúc thực thi** worker kiểm tra công việc còn *được phép thực hiện* hay không. Việc kiểm tra lại đặc biệt cần khi job có thể chờ hàng phút hoặc hàng giờ: quyền của nhóm có thể bị thu hồi, môi trường bị khóa hoặc phê duyệt hết hiệu lực.

Worker phải dùng dữ liệu kiểu rõ ràng và danh sách thao tác cho phép (`DEPLOY_IMAGE`, `PROVISION_DEV_DB`, ...), tra mục tiêu thực tế từ catalog tin cậy. Không chuyển trực tiếp payload từ queue thành shell command hoặc Kubernetes manifest có thể sửa trường tùy ý. Với triển khai image, worker có thể chỉ được phép patch đúng `spec.template.spec.containers[name].image`, và cần kiểm tra image digest, registry được phép và chính sách nguồn cung ứng.

## 6. Logic xử lý: claim, kiểm tra, thực hiện, xác nhận

Mã giả dưới đây diễn đạt ranh giới trách nhiệm; các hàm `store`, `catalog`, `policy` và `k8s` là các adapter của nền tảng, không phải thư viện có sẵn:

```python
async def handle_message(message):
    # Queue chứa tham chiếu, không chứa chứng thực hay manifest tùy ý.
    job_id = parse_job_reference(message)

    # Claim bằng cập nhật có điều kiện; một worker nhận lease/fencing token.
    claim = await store.claim_if_runnable(job_id, lease_seconds=120)
    if claim is None:
        return  # Job đã hoàn tất, đang được xử lý, hoặc không còn hợp lệ.

    job = claim.job
    try:
        intent = validate_typed_intent(job.operation, job.payload)
        if intent.operation != "DEPLOY_IMAGE":
            raise PermanentError("Unsupported operation for this worker")

        target = await catalog.resolve_target(
            tenant_id=job.tenant_id,
            service=intent.service,
            environment=intent.environment,
        )
        await policy.authorize_execution(
            requester=job.requester_subject,
            tenant_id=job.tenant_id,
            approval=job.approval_record,
            intent=intent,
            target=target,
        )
        validate_immutable_image(intent.image, target.allowed_registries)

        # Kubernetes client sử dụng workload identity của worker.
        # Adapter chỉ hỗ trợ cập nhật image của Deployment được cho phép.
        await k8s.deploy_approved_image(
            namespace=target.namespace,
            deployment=target.deployment,
            container=target.container,
            image=intent.image,
            deadline_seconds=90,
        )
        await store.succeed_if_lease_owner(job_id, claim.fencing_token)

    except TemporaryError as exc:
        await store.retry_with_backoff(job_id, claim.fencing_token, exc)
    except (PolicyDenied, PermanentError) as exc:
        await store.fail_if_lease_owner(job_id, claim.fencing_token, exc.safe_code)
```

Trong hệ thống thực, cần cơ chế **gia hạn lease** cho công việc kéo dài, hoặc chia thành các bước có checkpoint, để worker khác không chiếm việc khi worker cũ vẫn đang thực hiện. `fencing_token` giúp ngăn worker sở hữu lease cũ ghi đè trạng thái; với tác động ra bên ngoài database vẫn phải có biện pháp chống thao tác lỗi thời (ví dụ kiểm tra thế hệ triển khai, `resourceVersion`, hoặc tuần tự hóa theo service/môi trường).

Worker chỉ xác nhận (ack) message sau khi kết quả hoặc quyết định retry đã được lưu bền vững. Nếu worker chết sau khi Kubernetes đã nhận patch nhưng trước khi cập nhật job, queue có thể giao lại; thiết kế phải cho phép **kiểm tra trạng thái đích và lặp lại an toàn**.

## 7. Idempotency, giao lại và điều phối đồng thời

Phần lớn queue thực tế được thiết kế theo kiểu **at-least-once delivery**: message có thể đến nhiều lần. Vì vậy **không suy ra** “một message = một lần thực thi”. Cần phân biệt ba lớp chống trùng:

1. **Request idempotency:** khóa `Idempotency-Key`, phạm vi gắn với tenant/chủ thể và hash nội dung giúp request lặp từ browser/CLI nhận lại cùng một job.
2. **Job claim:** chỉ một worker được quyền sở hữu lease hợp lệ tại một thời điểm; cập nhật trạng thái cần điều kiện trên version hoặc fencing token.
3. **Side-effect idempotency:** thao tác đích có thể làm lại an toàn, ví dụ cùng một image digest được áp lên cùng Deployment. Trước khi retry, worker đối chiếu trạng thái thực tế thay vì mặc định bước trước chưa xảy ra.

Các thao tác như “cấp thêm một database”, “gửi thông báo” hoặc “tạo repository” có thể **không tự idempotent**. Khi đó cần external idempotency key, khóa tài nguyên cố định, bước tra cứu tài nguyên đã tồn tại hoặc cơ chế bù trừ phù hợp. Đối với hai job deploy khác image lên cùng service/môi trường, cần quy tắc thứ tự: khóa theo `(service, environment)`, version mong muốn hoặc kiểm tra cạnh tranh; nếu không, job cũ có thể ghi đè phiên bản mới.

Ví dụ trạng thái:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Tiếp nhận hợp lệ
    QUEUED --> RUNNING: Worker claim
    RUNNING --> SUCCEEDED: Đã xác minh kết quả
    RUNNING --> RETRY_WAIT: Lỗi tạm thời
    RETRY_WAIT --> RUNNING: Hết backoff, claim lại
    RUNNING --> FAILED: Lỗi không thể phục hồi
    RETRY_WAIT --> FAILED: Vượt retry/deadline
    QUEUED --> CANCELED: Chưa bắt đầu, hủy được
    RUNNING --> CANCEL_REQUESTED: Yêu cầu hủy
    CANCEL_REQUESTED --> CANCELED: Đã dừng/thu hồi an toàn
    CANCEL_REQUESTED --> SUCCEEDED: Tác động đã hoàn thành
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
```

Tên trạng thái có thể khác theo nền tảng. Điều cốt lõi là transition có điều kiện, lịch sử audit giữ được và trạng thái **hủy** không được ngầm khẳng định đã hoàn tác tác động hạ tầng. Nếu Kubernetes đã triển khai thành công trước lúc hủy, IDP cần phản ánh đúng kết quả hoặc thực hiện một yêu cầu rollback riêng có kiểm soát.

## 8. Lỗi nào nên retry, lỗi nào nên dừng?

| Tình huống | Quyết định gợi ý | Lý do |
| --- | --- | --- |
| Broker giao lại cùng message | Kiểm tra job/lease rồi bỏ qua nếu đã xong | Tránh chạy lần hai vô điều kiện |
| Kết nối API server Kubernetes gián đoạn ngắn | Retry với exponential backoff + jitter | Lỗi có khả năng phục hồi; tránh đồng loạt tạo tải |
| `403 Forbidden` từ Kubernetes RBAC | Dừng và báo lỗi quyền, cảnh báo vận hành | Retry không tự bổ sung quyền; cần sửa cấu hình hoặc policy |
| Người gọi bị thu hồi quyền hoặc phê duyệt hết hạn | Dừng `POLICY_DENIED` | Trạng thái policy ở thời điểm thực thi không còn đáp ứng |
| Image digest không tồn tại hoặc registry không được duyệt | Dừng `INVALID_ARTIFACT` | Thử lại cùng payload không giải quyết sai dữ liệu |
| Worker hết thời gian rollout | Kiểm tra lại Deployment trước khi quyết định retry | Lệnh patch có thể đã thành công; rollout có thể tiếp tục sau timeout |
| Vượt số lần thử hoặc deadline | Đưa vào trạng thái thất bại cuối / dead-letter có giám sát | Tránh vòng lặp vô hạn, giữ dữ liệu điều tra |

Đặt **giới hạn retry, tổng deadline, concurrency và quota** theo loại tác vụ. Cần giới hạn riêng cho tenant hoặc môi trường để một nhóm gửi nhiều yêu cầu không làm nghẽn toàn bộ nền tảng. Có thể áp dụng rate limit lúc tiếp nhận và bulkhead tại worker. Dead-letter queue không phải “thùng rác”: phải có người sở hữu, cảnh báo, công cụ xem nguyên nhân và quy trình re-drive có kiểm tra idempotency.

## 9. Bảo vệ đường đi của dữ liệu và quyền

Một số sai lầm thường xuất hiện dù kiến trúc đã có API và queue riêng:

| Sai lầm | Hậu quả | Cách thiết kế |
| --- | --- | --- |
| Nhét token người dùng hoặc kubeconfig vào job payload | Bí mật nằm lâu trong database, broker và log | Lưu ý định và tham chiếu; worker lấy credential ngắn hạn bằng workload identity |
| Tin `namespace`, `cluster` do client gửi | Người dùng có thể trỏ job sang tài nguyên ngoài phạm vi | Catalog ánh xạ từ service và môi trường được phép; worker xác minh mapping |
| Một worker dùng quyền cluster-admin cho mọi job | Một lỗi worker có thể ảnh hưởng toàn cluster | Worker theo loại tác vụ/tenant hoặc môi trường; Kubernetes RBAC và policy riêng |
| Chỉ kiểm tra quyền lúc `POST` | Công việc trong queue vẫn chạy dù quyền đã thay đổi | Recheck policy, approval và trạng thái khóa môi trường ngay trước tác động |
| Cho phép tùy ý `command` hoặc manifest | Biến self-service API thành công cụ thực thi mã tùy ý | API nghiệp vụ theo schema chặt, allowlist thao tác và trường được sửa |
| Trả toàn bộ exception, stdout/stderr cho mọi người gọi | Lộ đường dẫn nội bộ, tên tài nguyên hoặc secret | Error code ổn định, message an toàn; log chi tiết có kiểm soát truy cập |

Không coi broker là điểm bảo vệ cuối cùng. Message có thể bị gửi nhầm, sửa schema sai hoặc phát lại. Worker phải xác thực kết nối broker, kiểm tra schema/version, nạp job từ nguồn tin cậy, kiểm tra quyền tenant và bác bỏ trạng thái không hợp lệ. Nếu hỗ trợ webhook/callback do người dùng nhập, phải kiểm tra endpoint được phép và chống SSRF; nhiều hệ thống an toàn hơn khi chỉ gửi event đến các đích đã đăng ký qua cấu hình nền tảng.

## 10. Trải nghiệm lập trình viên và khả năng quan sát

Tách worker không nên biến quy trình thành “bấm nút rồi không biết chuyện gì xảy ra”. IDP cần cung cấp cho developer:

- **Mã công việc và tiến trình rõ ràng:** `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`; lúc chạy có thể hiện bước `policy-check`, `patch`, `rollout`.
- **Thông báo lỗi có hành động tiếp theo:** chẳng hạn `IMAGE_NOT_APPROVED` kèm hướng dẫn dùng registry được hỗ trợ, thay vì stack trace.
- **Lịch sử và audit có thể truy vết:** ai yêu cầu, tenant/team, service, environment, image digest, policy/approval được áp dụng, worker identity, kết quả, thời điểm; không ghi secret.
- **Khả năng tự xử lý:** nút thử lại chỉ xuất hiện khi an toàn, liên kết tới log đã phân quyền, hướng dẫn rollback hoặc tạo yêu cầu mới nếu cần.

Truyền `correlation_id` / `trace_id` từ request đến job, outbox, message, worker và hệ thống đích. Trong log và metric, dùng job ID làm khóa truy vết; không gắn token hoặc dữ liệu nhạy cảm vào span. Để đo cả độ ổn định nền tảng lẫn trải nghiệm người dùng, theo dõi các chỉ số:

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| `queue_wait_seconds` (p50/p95/p99) | Người dùng chờ bao lâu trước khi worker bắt đầu? |
| `job_duration_seconds` theo operation/environment | Thực hiện thao tác mất bao lâu? |
| Tỷ lệ job thành công, thất bại, timeout | Lộ trình chuẩn có đáng tin cậy không? |
| Số retry, job trong DLQ, tuổi job cũ nhất | Hàng đợi có đang bị kẹt hoặc lỗi lặp không? |
| Số lần `POLICY_DENIED` / `RBAC_FORBIDDEN` | Quyền và policy có bị lệch cấu hình hoặc bị lạm dụng không? |
| Thời gian từ `request deploy` đến `ready` | Developer thực sự có được giá trị nhanh hơn không? |

Ví dụ một SLO *minh họa*: “95% deploy lên `dev` được tiếp nhận trong 2 giây; 95% job hợp lệ bắt đầu xử lý trong 30 giây”. Đây là con số để thảo luận, **không phải tiêu chuẩn bắt buộc**; cần chọn ngưỡng từ năng lực hệ thống, mức ưu tiên và kỳ vọng của người dùng. Nên tách rõ thời gian hàng đợi, thời gian worker thực thi và thời gian rollout của ứng dụng khi phân tích chậm.

## 11. Lộ trình triển khai từng bước

1. **Chọn một thao tác self-service cụ thể.** Ví dụ deploy image có digest vào một Deployment trong namespace `dev` đã có; định nghĩa API schema, quyền nghiệp vụ và nguồn ánh xạ catalog.
2. **Thiết lập job state machine và idempotency.** Định nghĩa trạng thái, ràng buộc DB, API đọc trạng thái, thời gian sống job, quyền xem và mã lỗi công khai.
3. **Tách lưu job khỏi HTTP execution.** Ghi job/outbox cùng transaction, vận hành relay, queue và worker; kiểm tra kịch bản API crash sau commit.
4. **Giới hạn quyền worker trước khi mở self-service.** Cấp ServiceAccount theo loại tác vụ và môi trường; xác minh Role bằng thử nghiệm các thao tác được phép và bị cấm; cấu hình network, workload identity và secret handling.
5. **Thêm kiểm soát độ bền.** Lease, timeout, retry phân loại, reconciliation, idempotency của side effect, dead-letter và điều phối nhiều job cùng đích.
6. **Hoàn thiện sản phẩm cho developer.** Hiển thị tiến trình, lỗi dễ hiểu, audit, quyền hủy/thử lại an toàn và dashboard theo dõi thời gian từ yêu cầu đến kết quả.

### Tình huống kiểm chứng bắt buộc

Trước khi mở rộng sang tạo service, cấp tài nguyên hay triển khai production, hãy thử tối thiểu các kịch bản: gửi lặp cùng idempotency key; gửi cùng key nhưng đổi image; API chết sau commit; relay publish trùng; worker chết sau khi patch nhưng trước khi ack; mất lease giữa rollout; hai deploy cạnh tranh trên cùng môi trường; thu hồi quyền trong lúc chờ; job của tenant A cố truy cập tenant B; worker thử sửa một Deployment khác tên. Kết quả mong đợi là **không tăng quyền, không ghi đè trái phép, không mất khả năng tra cứu trạng thái và không tạo side effect trùng ngoài kiểm soát**.

## 12. Tự đánh giá thiết kế

**Câu hỏi 1.** Nếu queue chuyển cùng một message ba lần, phần nào bảo đảm không tạo ba lần thay đổi hạ tầng?  
**Gợi ý:** request idempotency chưa đủ; cần claim/lease cùng kiểm tra kết quả đích và side-effect idempotency.

**Câu hỏi 2.** Nếu người dùng có quyền deploy lúc 09:00 nhưng bị thu hồi lúc 09:05, job bắt đầu lúc 09:10 nên làm gì?  
**Gợi ý:** quyết định theo policy của nền tảng tại thời điểm thực thi; mặc định an toàn là kiểm tra lại và từ chối khi quyền/approval không còn hiệu lực.

**Câu hỏi 3.** Worker chỉ có quyền patch một Deployment nhưng code cho phép client nhập tên Deployment bất kỳ. Điều gì ngăn lỗi và phần nào vẫn cần sửa?  
**Gợi ý:** RBAC giúp chặn tác động ngoài resource cho phép; code vẫn phải tra đích từ catalog, xác minh tenant, service và policy để tránh xử lý sai ý định, kể cả trong phạm vi Role.

**Câu hỏi 4.** Vì sao `202 Accepted` và một queue chưa đủ để bảo đảm một thao tác đã được tiếp nhận an toàn?  
**Gợi ý:** phải chứng minh job đã được ghi bền vững, có đường phát lại tín hiệu, cách đọc trạng thái, xử lý lỗi/trùng và ranh giới quyền khi worker thực thi.

### Ghi nhớ

Một Internal Developer Platform tốt cung cấp **lộ trình tự phục vụ có thể dự đoán và được quản trị**. API diễn đạt ý định của người dùng và cam kết theo dõi công việc; worker biến ý định hợp lệ thành hành động trong phạm vi quyền tối thiểu. Transactional outbox, job state machine, idempotency và audit bảo đảm tác vụ bất đồng bộ có thể phục hồi và quan sát được, còn policy kiểm tra lại cùng workload identity hạn chế tác động khi có lỗi hoặc bị khai thác.
