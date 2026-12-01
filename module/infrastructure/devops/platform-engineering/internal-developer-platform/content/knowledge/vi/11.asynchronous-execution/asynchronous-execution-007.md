# Ngăn hai công việc cùng thay đổi một tài nguyên theo cách xung đột

Một **Internal Developer Platform (IDP)** tốt cho phép lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn mà không phải chờ đội vận hành thực hiện thủ công. Tuy nhiên, sự tiện lợi của self-service khiến **nhiều yêu cầu có thể xuất hiện gần như đồng thời**: hai developer cùng bấm Deploy, pipeline CI triển khai phiên bản mới trong khi portal đang rollback, hoặc tác vụ tự động chỉnh quota đúng lúc một workflow đang cấp namespace.

Nếu hai job cùng ghi vào một tài nguyên mà không có quy tắc điều phối, kết quả có thể phụ thuộc vào **thứ tự hoàn thành thực tế** thay vì ý định đã được chấp nhận. Một job cũ chạy chậm có thể ghi đè job mới; hai bước cùng đọc một phiên bản rồi lần lượt cập nhật khiến thay đổi của người trước bị mất; worker hết lease vẫn có thể tiếp tục gửi lệnh tới hạ tầng.

Bài học thuộc chương **Thực thi bất đồng bộ** của mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Trong bối cảnh thiết kế IDP như một **sản phẩm nội bộ**, cần giải quyết tranh chấp để service catalog, template, self-service API, policy guardrails và execution worker đưa ra một kết quả **có thể dự đoán, được phân quyền và giải thích được cho developer**.

Mục tiêu không phải khóa toàn bộ nền tảng vào một luồng chạy chậm. Mục tiêu là **xác định đúng phạm vi tài nguyên có thể xung đột**, quy tắc thắng/thua giữa các ý định, cơ chế kiểm tra trước tác động và cách phục hồi khi job đang thực thi bị gián đoạn.

## 1. Tình huống nền: hai deploy trên cùng một dịch vụ

Giả sử `orders-api` trên môi trường `dev` đang dùng image `v1`. Hai yêu cầu tới gần nhau:

| Mốc | Operation | Điều xảy ra |
| --- | --- | --- |
| 09:00 | `op-A` | Developer A yêu cầu deploy image `v2`, worker đọc trạng thái hiện tại |
| 09:01 | `op-B` | Developer B yêu cầu deploy image `v3`; IDP chấp nhận đây là phiên bản mong muốn mới |
| 09:02 | `op-B` | Worker B cập nhật Deployment, rollout `v3` đạt `Ready` |
| 09:03 | `op-A` | Worker A vừa hết chờ quay lại, patch Deployment bằng `v2` |
| 09:04 | Cả hai | Portal có thể báo `op-B=SUCCEEDED` nhưng tài nguyên thực tế lại đang dùng `v2` |

~~~mermaid
sequenceDiagram
    actor A as Developer A
    actor B as Developer B
    participant API as IDP API
    participant Store as Job/desired-state store
    participant WA as Worker A
    participant WB as Worker B
    participant K8s as Kubernetes

    A->>API: Deploy v2
    API->>Store: op-A, desired generation 21
    Store-->>WA: Chạy op-A
    B->>API: Deploy v3
    API->>Store: op-B, desired generation 22
    Store-->>WB: Chạy op-B
    WB->>K8s: Patch image v3
    K8s-->>WB: Ready v3
    WB->>Store: op-B hoàn thành
    WA->>K8s: Patch image v2 (lệnh cũ)
    Note over K8s: v2 ghi đè v3 nếu thiếu kiểm soát
~~~

Ở đây, cả hai request có thể **hợp lệ về quyền**. Vấn đề nằm ở **concurrency**: ai được quyền thay đổi tài nguyên ở thời điểm nào, dựa trên phiên bản mục tiêu nào và kết quả nào còn có hiệu lực.

Cần phân biệt ba hiện tượng:

- **Concurrent execution:** hai job cùng chạy. Không phải lúc nào cũng sai; tạo repository cho hai service khác nhau có thể chạy song song.
- **Conflicting intent:** hai job muốn thay đổi cùng phần trạng thái theo cách không thể tự kết hợp; ví dụ cùng đặt `spec.image` thành hai digest khác nhau.
- **Lost update/stale write:** một job ghi dựa trên thông tin cũ, làm mất hoặc đảo ngược thay đổi đã được chấp nhận sau đó.

## 2. “Cùng một tài nguyên” phải được định nghĩa chính xác

Một khóa quá rộng khiến nền tảng nghẽn không cần thiết; khóa quá hẹp không chặn được xung đột.

| Thao tác | Khóa tranh chấp đề xuất | Vì sao |
| --- | --- | --- |
| Deploy image cho service | `(tenant, cluster, namespace, deployment)` hoặc ID service/môi trường đã ánh xạ | Hai image cùng ghi trường của một Deployment |
| Thay đổi replica của service | Cùng resource Deployment, nhưng có thể quản lý riêng field ownership | Replica và image có thể độc lập ở một số cơ chế, nhưng cần tránh ghi toàn object |
| Tạo repository từ template | `(tenant, provider, repository_name)` hoặc service ID toàn cục | Ngăn tạo hai repo cho cùng service |
| Cấp database | `(tenant, account, region, database_identity)` | Ngăn tạo database hoặc request tính phí trùng |
| Thay đổi quota namespace | `(cluster, namespace, quota_name)` | Hai job cùng tăng/giảm quota có thể làm mất update |
| Chỉnh service catalog entity | `(catalog_instance, entity_id)` | Tránh ghi đè metadata/owner |
| Cấp preview environment | `(tenant, preview_request_id)` | Giữ một vòng đời và hạn sử dụng cho một preview |

**Resource key phải đến từ dữ liệu được tin cậy.** Client chỉ gửi `service=orders-api`, `environment=dev`; platform tra namespace/cluster/định danh thực tế từ catalog và chính sách đã quản trị. Không để client tự chọn một chuỗi `lockKey` nhằm khóa tài nguyên người khác hoặc né khóa.

Một số xung đột không chỉ theo một tài nguyên: cấp database có thể tiêu thụ **quota chung của tenant**, đổi owner service ảnh hưởng nhiều policy, tạo namespace có thể cạnh tranh tên trên cluster. Khi đó cần thêm kiểm soát **invariant dùng chung** (quota reservation nguyên tử, unique constraint hoặc giao dịch trên aggregate), không chỉ khóa một database cụ thể.

### Nên xét xung đột ở mức trường hay mức tài nguyên?

Hai thao tác cập nhật các trường khác nhau có thể song song nếu có **field ownership**, API merge an toàn và không vi phạm bất biến chung. Chẳng hạn một controller sở hữu `replicas`, một workflow chỉ thay `image`. Tuy nhiên hai tác nhân cùng dùng thao tác **replace toàn bộ object** có thể xóa thay đổi của nhau ngay cả khi chúng định sửa hai trường khác nhau.

Khi chưa chắc, dùng khóa hoặc version trên **toàn tài nguyên**. Chỉ tách nhỏ khóa khi hiểu rõ API update, field ownership và các invariant cần giữ.

## 3. Phải quyết định ngữ nghĩa xung đột trước khi chọn khóa

Có ít nhất bốn chính sách nghiệp vụ hợp lệ; cơ chế điều phối kỹ thuật phải phục vụ chính sách đã chọn.

| Chính sách | Ý nghĩa | Ví dụ IDP | Điểm cần cảnh giác |
| --- | --- | --- | --- |
| **Serialize (FIFO)** | Thực hiện theo thứ tự yêu cầu được chấp nhận | Các thay đổi schema cần chạy tuần tự | Job cũ chậm kéo dài thời gian chờ; thứ tự theo queue phải thực sự được bảo đảm |
| **Reject on conflict** | Trả lỗi nếu có operation tương đương đang chiếm resource | Không nhận hai thao tác phá hủy DB cùng lúc | Client phải hiểu khi nào được gửi lại; cần API cho biết job đang chạy |
| **Latest desired state wins** | Phiên bản mới được chấp nhận trở thành mục tiêu, job cũ hết quyền ghi | Deploy image mới trong môi trường `dev` | Phải chặn side effect cũ ở hệ thống đích, không chỉ thay nhãn trạng thái |
| **Merge/commutative update** | Kết hợp thay đổi nếu phép toán có tính giao hoán và an toàn | Cộng quota reservation trong transaction có điều kiện | Không áp dụng cho mọi field; thay thế mảng/list thường không giao hoán |

**“Last write wins” không phải luôn là chính sách đúng.** Nó thường chỉ phản ánh thứ tự gói tin đến database, có thể khác thứ tự mà product đã thông báo. Nếu muốn “yêu cầu mới nhất được chấp nhận thắng”, phải có **phiên bản ý định được cấp nguyên tử** và cơ chế chặn công việc mang phiên bản cũ.

Đối với production, IDP có thể chọn **tuần tự + phê duyệt rõ**; đối với preview/dev, có thể chọn **latest desired state** và đánh dấu job cũ là `SUPERSEDED`. Quyết định này thuộc hợp đồng sản phẩm, cần được hiển thị trong portal/CLI và audit.

## 4. Bốn lớp bảo vệ phối hợp

Không có một distributed lock đơn lẻ đủ bảo đảm mọi thứ khi có timeout, message lặp hoặc worker mất kết nối. Một kiến trúc đáng tin thường phối hợp:

1. **Admission control:** API kiểm tra quyền, policy, quota, idempotency và conflict policy trước khi chấp nhận ý định.
2. **Durable ordering/state:** job store lưu resource key, phiên bản ý định và trạng thái job; scheduler chỉ mở các công việc đủ điều kiện.
3. **Concurrency guard:** serialize theo resource key, optimistic compare-and-set (CAS), lease hoặc fencing để tránh hai worker cùng ghi trạng thái.
4. **Side-effect guard + reconciliation:** hệ thống đích phải chấp nhận cập nhật có điều kiện hoặc có cơ chế giữ desired state hiện hành; theo dõi và sửa các kết quả lỗi thời.

~~~mermaid
flowchart LR
    D["Developer / CI"] --> API["Self-service API"]
    API --> POL["Authn, authz, policy, quota"]
    POL --> STORE[("Job store + desired version")]
    STORE --> SCHED["Scheduler theo resource key"]
    SCHED --> W["Worker quyền hạn chế"]
    W --> GUARD{"Kiểm tra version, lease, approval"}
    GUARD -->|Hợp lệ| TARGET["Kubernetes / cloud / Git"]
    GUARD -->|Lỗi thời| SKIP["SUPERSEDED / CONFLICT"]
    TARGET --> REC["Observe + reconcile"]
    REC --> STORE
    STORE --> UI["Portal: operation status"]
~~~

Những lớp này có thể nằm trong workflow engine, controller, database hoặc dịch vụ điều phối riêng. **Chức năng mới là điều quan trọng**; tên queue hoặc framework không tự tạo tính đúng đắn.

## 5. Serialize theo resource key bằng scheduler

Với thao tác cần chạy tuần tự, IDP có thể lập **logical lane** theo `resourceKey`. Các job cho cùng key được điều phối theo thứ tự được xác định; job cho các key khác nhau chạy song song.

~~~text
Lane: orders-api / dev
  op-101: Deploy v2   RUNNING
  op-102: Deploy v3   WAITING_RESOURCE
  op-103: Scale to 4  WAITING_RESOURCE

Lane: billing-api / dev
  op-201: Deploy v7   RUNNING  <-- Có thể chạy song song
~~~

Một scheduler có thể lấy job đầu tiên chưa kết thúc cho mỗi key, cấp lease cho worker, rồi mở job sau khi hoàn tất. Nếu queue hỗ trợ **partition key/message group ID** và ordering phù hợp, có thể tận dụng để giảm tranh chấp. Tuy nhiên:

- Nhiều producer có thể publish không cùng thứ tự commit.
- Message có thể được giao lại hoặc bị retry; callback từ provider không nhất thiết theo thứ tự queue.
- Worker có thể chạy lâu hơn visibility timeout.
- Một job ở đầu lane có thể chờ approval hàng ngày và gây nghẽn các job sau.
- Queue ordering không tự chặn worker cũ đã nhận lệnh rồi tiếp tục gửi side effect.

Vì vậy cần **job store là nguồn chân lý về job nào còn được quyền thực thi**. Không dựa duy nhất vào thứ tự giao message.

### Khóa theo resource, không khóa toàn nền tảng

Một `global mutex` cho mọi deploy sẽ làm hai service độc lập chờ nhau. Đúng hơn là kiểm soát theo resource key, đặt quota concurrency tổng và quota theo tenant riêng. Đối với tài nguyên chung (ví dụ cloud account quota), sử dụng reservation/transaction để bảo vệ invariant chung.

### Thời điểm nào được “nhả lane”?

Một API call trả thành công có thể chỉ nghĩa hệ thống đích **đã nhận desired config**, chưa đạt `Ready`. Hợp đồng operation phải chỉ rõ lane nhả khi:

- **Submitted:** thao tác ghi desired state đã commit; controller có trách nhiệm hội tụ về sau; hoặc
- **Converged:** tài nguyên đã đạt điều kiện Ready cho đúng generation; hoặc
- **Safe checkpoint:** chuyển quyền sở hữu rõ ràng cho thành phần khác, không còn writer cạnh tranh.

Nếu lane chỉ nhả sau khi một database được cấp hoàn chỉnh, các job liên quan có thể bị chặn lâu. Nếu nhả ngay sau submit, cần cơ chế chặn cập nhật lỗi thời tại tầng desired state/controller. Chọn mốc giải phóng dựa trên invariant và trải nghiệm developer.

## 6. Optimistic concurrency: cập nhật có điều kiện bằng version

**Optimistic concurrency control** phù hợp khi contention không thường xuyên hoặc việc chấp nhận conflict rồi thử lại an toàn. Ý tưởng: đọc bản ghi kèm `version`; khi cập nhật, yêu cầu version vẫn đúng.

Ví dụ hai job cùng đọc `version=7`. Một job cập nhật thành `version=8`. Job còn lại phải nhận conflict nếu vẫn dùng `expectedVersion=7`, thay vì âm thầm ghi đè.

~~~sql
-- Ví dụ bảng nguồn chân lý của desired state.
CREATE TABLE service_desired_state (
  tenant_id       TEXT NOT NULL,
  service_id      TEXT NOT NULL,
  environment     TEXT NOT NULL,
  desired_image   TEXT NOT NULL,
  version         BIGINT NOT NULL DEFAULT 1,
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, service_id, environment)
);

-- Compare-and-set: thao tác trả về 0 dòng khi version đã đổi.
UPDATE service_desired_state
SET desired_image = :new_image,
    version = version + 1,
    updated_at = now()
WHERE tenant_id = :tenant_id
  AND service_id = :service_id
  AND environment = :environment
  AND version = :expected_version
RETURNING version;
~~~

Nếu `RETURNING` không có dòng, worker phải **đọc lại trạng thái**, đánh giá lại ý định và conflict policy. Không tự động tăng `expected_version` rồi gửi lại cho bằng được; làm vậy có thể ghi đè quyết định mới mà người dùng không chấp thuận.

### API dùng If-Match/ETag

Một API self-service có thể công bố version của desired state qua ETag:

~~~http
GET /v1/services/orders-api/environments/dev HTTP/1.1
Authorization: Bearer <user-token>
~~~

~~~http
HTTP/1.1 200 OK
ETag: "service-dev-v7"
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "desiredImage": "registry.example.internal/orders@sha256:<digest-v1>",
  "version": 7
}
~~~

Client gửi yêu cầu dựa trên version vừa đọc:

~~~http
PUT /v1/services/orders-api/environments/dev/desired-image HTTP/1.1
Authorization: Bearer <user-token>
If-Match: "service-dev-v7"
Idempotency-Key: deploy-orders-v2
Content-Type: application/json

{"image": "registry.example.internal/orders@sha256:<digest-v2>"}
~~~

Nếu version đã khác, trả `412 Precondition Failed` hoặc `409 Conflict` theo hợp đồng. Khi thiếu precondition trên endpoint bắt buộc, có thể trả `428 Precondition Required`. ETag là ví dụ cấu trúc API; token `"service-dev-v7"` phải do server tạo/quản lý. **ETag không thay thế authorization:** API vẫn kiểm tra quyền người gọi, service catalog mapping, image policy và approval.

### CAS chỉ bảo vệ nơi thực hiện CAS

Việc CAS thành công trong database cho biết **ai sở hữu phiên bản desired state tại thời điểm commit**. Nếu worker đã đọc intent cũ và gọi Kubernetes ngoài transaction, CAS trong database không tự chặn patch đến muộn. Cần thêm **kiểm tra version trước side effect** và cơ chế tránh ghi lỗi thời ở hệ thống đích.

## 7. Claim bằng lease: một worker sở hữu attempt trong khoảng thời gian hữu hạn

Với queue hoặc scheduler nhiều worker, cần ngăn hai worker cùng xử lý một job/step. Một mô hình phổ biến là **lease có hạn sử dụng** lưu trong database:

~~~sql
-- Ví dụ PostgreSQL, cấp quyền chạy cho một step READY.
UPDATE platform_steps
SET status = 'RUNNING',
    lease_owner = :worker_id,
    lease_until = now() + interval '90 seconds',
    fencing_token = fencing_token + 1,
    attempt_count = attempt_count + 1
WHERE id = :step_id
  AND status = 'READY'
RETURNING id, job_id, fencing_token, lease_until;
~~~

Nếu không trả về dòng nào, message có thể trùng hoặc step đã được claim. Worker đang chạy cần **gia hạn lease** qua conditional update; scheduler chỉ cho phép claim lại khi lease hết hạn và job còn hợp lệ.

### Tại sao timeout của lease không đủ?

Giả sử:

1. Worker A nhận lease và bắt đầu gọi cloud API.
2. A bị treo 120 giây vì network pause; lease 90 giây hết hạn.
3. Worker B nhận lease mới và gửi cập nhật.
4. A tỉnh lại, tiếp tục gửi thao tác từ trạng thái cũ.

Cả A và B có thể tin mình được phép thao tác ở các thời điểm khác nhau. Lease giúp giới hạn **thời gian phân quyền trong bộ điều phối**, nhưng không tự rút lại lệnh A đã gửi hoặc ngăn A tiếp tục thực thi ngoài database.

## 8. Fencing token: chống worker cũ ghi đè trạng thái mới

**Fencing token** là số tăng đơn điệu mỗi lần cấp quyền sở hữu. Worker mới nhận token cao hơn; mọi ghi trạng thái bền vững phải kiểm tra đúng token hiện hành.

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Job store
    participant B as Worker B
    participant Target as Resource API

    A->>DB: Claim: fence=41
    A->>Target: Bắt đầu thao tác, request chậm
    Note over DB: Lease A hết hạn
    B->>DB: Reclaim: fence=42
    B->>Target: Thao tác theo version hiện hành
    B->>DB: Commit với fence=42
    A->>DB: Commit kết quả với fence=41
    DB-->>A: REJECT stale fencing token
~~~

Ví dụ cập nhật có điều kiện:

~~~sql
UPDATE platform_steps
SET status = 'SUCCEEDED',
    output = :verified_output,
    lease_owner = NULL,
    lease_until = NULL
WHERE id = :step_id
  AND status = 'RUNNING'
  AND fencing_token = :issued_token
  AND lease_owner = :worker_id
  AND lease_until > now()
RETURNING id;
~~~

Dấu kiểm tra `lease_until > now()` là lựa chọn bảo thủ để không chấp nhận worker quá hạn; cần quyết định khi nào cho commit và phối hợp với gia hạn lease. **Fencing token ở job store không tự bảo vệ tài nguyên bên ngoài.** Để ngăn writer cũ ở API đích, hệ thống đích phải hiểu token/phiên bản hoặc worker phải dùng update có điều kiện, version và cơ chế điều phối phù hợp.

Một worker giữ lease hợp lệ tại thời điểm **bắt đầu** gọi provider không thể chứng minh lệnh đó sẽ còn hợp lệ khi provider **áp dụng** nó. Đối với thao tác nguy hiểm, cần cơ chế bảo vệ **tại điểm commit của hệ thống đích** hoặc sử dụng controller duy nhất quản lý desired state.

## 9. Cần khóa phân tán không? Các điều kiện và giới hạn

Có thể dùng database row lock, Redis lock, advisory lock hoặc hệ thống coordination hỗ trợ lease. Mỗi lựa chọn có giới hạn:

| Cơ chế | Ưu điểm | Giới hạn cần hiểu |
| --- | --- | --- |
| **DB transaction / row lock** | Nguyên tử với dữ liệu cùng database; dễ dùng CAS | Không nên giữ transaction mở trong lúc gọi API cloud chậm |
| **Unique constraint** | Chặn tạo bản ghi/reservation trùng | Không tự điều phối chuỗi thao tác hoặc quản lý worker đang chạy |
| **Logical lock record + lease** | Có thể giữ quyền qua nhiều bước không giữ DB transaction | Hết hạn, takeover, stale worker và fencing cần xử lý |
| **Redis `SET NX PX`** | Có thể làm coordination ngắn hạn/giảm tranh chấp | Không biến side effect thành exactly-once; phải xử lý owner, release an toàn, failover và fencing |
| **Per-resource queue partition** | Giảm concurrency và giữ thứ tự trong phạm vi queue hỗ trợ | Không chắc bảo vệ callback/provider hoặc lệnh đã gửi từ worker cũ |
| **Optimistic CAS/ETag** | Chặn lost update khi tài nguyên hỗ trợ version | Conflict cần xử lý nghiệp vụ; không khóa một workflow nhiều bước |
| **Reconciliation controller** | Duy trì trạng thái mong muốn theo nguồn chân lý | Có eventual consistency; cần field ownership, RBAC, generation/version |

**Quy tắc thực hành:** chọn **ràng buộc/compare-and-set càng gần nguồn chân lý và điểm side effect càng tốt**, dùng queue/lock để giảm xung đột và điều phối tải. Một lock dùng để “có vẻ chỉ một worker chạy” nhưng không được hệ thống đích thực thi bằng version sẽ không đủ trong trường hợp worker pause, timeout và takeover.

### Tránh deadlock nếu một job cần nhiều khóa

Một workflow tạo service có thể cần khóa **service** và **tenant quota**. Job X giữ khóa service A rồi đợi quota; job Y giữ quota rồi đợi service A có thể deadlock.

Giải pháp thường dùng: kiểm tra quota/reserve bằng **giao dịch riêng ngắn**, chỉ giữ resource lock cho giai đoạn thay đổi cần bảo vệ; nếu phải lấy nhiều khóa, có **thứ tự toàn cục nhất quán**, timeout, retry có backoff và giải phóng đúng owner. Không giữ lock kéo dài suốt thời gian chờ approval hoặc rollout nếu không có lý do bắt buộc.

## 10. Dùng desired state và reconciliation để tránh job cũ ghi đè

Đối với tài nguyên sống lâu như Deployment, namespace, database cấu hình hay preview environment, cách mạnh hơn một chuỗi patch tùy ý là tách:

- **Ý định được duyệt:** desired state (Git, CRD hoặc database) và phiên bản của nó.
- **Thành phần thực thi:** controller/reconciler đọc **phiên bản mới nhất** rồi đưa tài nguyên đích về trạng thái đó.
- **Trạng thái quan sát:** observed state, condition và generation cho developer tra cứu.

~~~mermaid
flowchart LR
    R1["Deploy v2 → generation 21"] --> D[("Desired state")]
    R2["Deploy v3 → generation 22"] --> D
    D --> C["Controller: đọc latest generation"]
    C --> K8S["Kubernetes Deployment"]
    K8S --> O["Observed state / status"]
    O --> C
    O --> UI["Portal: Ready cho generation 22?"]
~~~

Trong mô hình này, `op-A` có thể hoàn thành **phần gửi ý định** của generation 21, nhưng sau khi generation 22 được chấp nhận, **controller không được dùng message cũ để đặt lại desired state về generation 21**. Nó có thể nhận event lặp/out of order, nhưng mỗi lần reconcile cần lấy desired state mới nhất.

### Ba điều kiện để báo Deploy thành công

1. **Accepted:** API nhận request, kiểm tra quyền và ghi bền vững ý định.
2. **Applied:** hệ thống đích đã quan sát/áp dụng thế hệ mong muốn.
3. **Ready:** ứng dụng đạt điều kiện sẵn sàng cho **đúng image và generation** theo hợp đồng.

Một status `Ready=True` thuộc generation cũ không chứng minh request mới đã hoàn tất. Với Kubernetes CRD thường dùng `metadata.generation` và `status.observedGeneration`; với Deployment gốc cần đọc đúng semantics của `status.observedGeneration` và trạng thái rollout, không suy ra từ một condition cũ.

### Cẩn trọng với hai chủ sở hữu

Nếu workflow patch Deployment trực tiếp **trong khi** GitOps controller cũng liên tục áp cấu hình từ Git, hai bên sẽ giằng co. Chọn **một nguồn chân lý cho mỗi trường/tài nguyên**: workflow cập nhật desired config (hoặc PR rồi chờ merge), controller chịu trách nhiệm thay đổi hạ tầng. Với các trường do Horizontal Pod Autoscaler quản lý, không để pipeline liên tục ghi replicas bằng cơ chế không tôn trọng ownership.

## 11. Cập nhật Kubernetes với version và field ownership

Kubernetes hỗ trợ cơ chế hạn chế cập nhật cạnh tranh. Khi đọc object, client nhận `metadata.resourceVersion`; có thể dùng một thao tác update có precondition version để phát hiện object đã đổi.

Ví dụ minh họa logic read-modify-write:

~~~python
async def update_deployment_image(kube, namespace, name, image):
    for attempt in range(3):
        current = await kube.get_deployment(namespace, name)
        updated = deepcopy(current)
        updated.spec.template.spec.containers["app"].image = image

        try:
            # Update/replace mang resourceVersion đọc được trong current.
            return await kube.replace_deployment(
                namespace,
                name,
                updated,
            )
        except KubernetesConflict409:
            if attempt == 2:
                raise
            # Đọc bản mới và đánh giá lại quyền/version trước khi thử tiếp.

    raise RuntimeError("Unreachable")
~~~

Đoạn này là **mã giả**: API Python thực tế biểu diễn `containers` là danh sách và phải tìm phần tử theo `name`. Ở production, sau `409`, không tự động ép image cũ lên bản mới: phải kiểm tra **desired generation của IDP** và conflict policy trước khi retry. Một `replace` toàn object có thể ảnh hưởng các trường không thuộc ownership của worker; khi phù hợp nên dùng patch có điều kiện hoặc Server-Side Apply với field manager được quản trị.

### Khác biệt giữa conflict kỹ thuật và conflict nghiệp vụ

- **Conflict kỹ thuật `409`:** phiên bản Kubernetes object đã thay đổi giữa read và write. Có thể đọc lại và tính toán bản cập nhật mới **nếu ý định vẫn được cho phép**.
- **Conflict nghiệp vụ:** ý định `v2` đã bị thay bởi `v3`. Đọc lại rồi cố ghi `v2` vẫn là sai, dù lệnh mới không gặp `409`.

Kubernetes `resourceVersion` ngăn một số kiểu lost update, nhưng không tự hiểu “deploy mới nhất trên portal thắng”. IDP phải mang **generation/operation policy** vào quyết định writer nào còn hiệu lực.

## 12. GitOps và service catalog: đồng bộ cùng một nguồn chân lý

Một Internal Developer Platform có thể lưu desired config trong Git. Nếu hai workflow cùng mở pull request sửa manifest của `orders-api/dev`, Git cung cấp cơ chế kiểm soát commit và merge conflict, nhưng **không tự định nghĩa ý định nào được chấp thuận**.

Một quy trình hợp lý:

1. API xác thực người yêu cầu và tra mapping trong service catalog.
2. Cấp `operationId`, `resourceKey` và expected desired version; ghi yêu cầu bền vững.
3. Worker tạo PR dựa trên commit SHA/branch đã đọc, chỉ thay các trường được phép.
4. Nếu branch chính thay đổi, rebase/merge với **kiểm tra conflict nghiệp vụ** và policy, thay vì force push manifest cũ.
5. Chỉ sau khi PR được duyệt/merge và phiên bản desired state mới được công nhận, controller GitOps mới triển khai.
6. Portal đối chiếu revision đã merge và trạng thái ứng dụng đạt `Ready`; job cũ bị supersede không được báo đã triển khai thành công phiên bản hiện tại.

Service catalog cũng cần version/ETag/transaction khi nhiều workflow cùng cập nhật metadata như owner, repository URL hoặc environment. Một event `ServiceUpdated` đến muộn không được ghi đè entity bằng snapshot cũ; có thể dùng versioned projection hoặc đọc lại catalog latest state.

## 13. Vòng đời job và trạng thái xung đột rõ ràng

Một state machine cho operation nên phân biệt lỗi hạ tầng với xung đột ý định:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> WAITING_RESOURCE: Key đang có operation sở hữu
    ACCEPTED --> READY: Không có xung đột
    WAITING_RESOURCE --> READY: Lane được nhả theo policy
    READY --> RUNNING: Worker claim và kiểm tra version
    RUNNING --> SUCCEEDED: Kết quả đúng generation
    RUNNING --> VERIFYING: Side effect chưa rõ sau timeout
    VERIFYING --> SUCCEEDED: Đối soát xác minh thành công
    VERIFYING --> RETRY_WAIT: An toàn để retry
    RETRY_WAIT --> READY: Đến lịch và policy còn hợp lệ
    RUNNING --> SUPERSEDED: Generation mới thắng
    WAITING_RESOURCE --> REJECTED: Chính sách từ chối cạnh tranh
    RUNNING --> CONFLICT: Precondition thất bại không thể tự giải quyết
    RUNNING --> FAILED: Lỗi cuối
    SUPERSEDED --> [*]
    REJECTED --> [*]
    CONFLICT --> [*]
    FAILED --> [*]
    SUCCEEDED --> [*]
~~~

Đây là mô hình minh họa: tên trạng thái phải thống nhất với API IDP. **`SUPERSEDED` không đồng nghĩa rollback:** nếu job cũ đã tạo tài nguyên hoặc gửi lệnh ghi, cần tiếp tục đối soát/cleanup theo ownership và chính sách trước khi kết luận hệ thống an toàn.

### Khi user bấm Cancel

Nếu developer hủy `op-A` trong lúc worker A đang patch tài nguyên, API ghi `CANCEL_REQUESTED` và ngăn các bước mới. Worker phải kiểm tra cancellation tại checkpoint, nhưng không thể giả định lệnh gửi đến Kubernetes/cloud đã dừng. Cần quan sát kết quả, bảo vệ desired generation mới và chỉ báo `CANCELED` theo đúng nghĩa đã định. Hủy operation không nên âm thầm xóa database hoặc repository có dữ liệu.

### Khi job cũ bị supersede

Portal nên có thông điệp: “Yêu cầu deploy v2 đã được thay thế bởi yêu cầu v3 của cùng service/môi trường; trạng thái cuối sẽ theo v3”. Lịch sử cần giữ chủ thể gửi, thời điểm, version và operation thay thế. Với môi trường yêu cầu review chặt, có thể từ chối yêu cầu B hoặc bắt B chờ A thay vì tự supersede.

## 14. Ví dụ hợp đồng API chống lost update

API có thể trả `409 Conflict` khi resource đang có operation không cho phép chạy song song, hoặc `412 Precondition Failed` khi caller dùng version cũ.

~~~http
POST /v1/deployments HTTP/1.1
Authorization: Bearer <user-token>
Idempotency-Key: deploy-orders-op-b
If-Match: "orders-dev-v21"
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "image": "registry.example.internal/orders@sha256:<digest-v3>"
}
~~~

Khi có xung đột không được tự động thay thế:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://platform.example.internal/problems/resource-busy",
  "title": "Resource has a conflicting operation",
  "status": 409,
  "code": "RESOURCE_OPERATION_CONFLICT",
  "resource": "orders-api/dev",
  "conflictingOperationId": "op-A",
  "action": "WAIT_OR_REVIEW"
}
~~~

Các trường `code`, `resource`, `conflictingOperationId`, `action` là mở rộng minh họa của IDP. **Không tiết lộ operationId hoặc tên tài nguyên của tenant khác** khi người gọi không có quyền; authorization phải kiểm tra trước khi phản hồi chi tiết.

Nếu chính sách cho phép xếp hàng, API có thể trả `202 Accepted` và trạng thái `WAITING_RESOURCE`, cùng vị trí hàng đợi hoặc điều kiện mở khóa có ý nghĩa. Nếu chính sách cho phép latest desired state, có thể trả generation mới và tham chiếu operation cũ đã bị supersede. **202** chỉ có nghĩa request đã được tiếp nhận bền vững; không đồng nghĩa deploy đã Ready.

### Request idempotency khác concurrency control

`Idempotency-Key` giúp một client gửi lại **cùng request** mà không tạo thêm job. Nó không ngăn **hai request hợp lệ nhưng khác key** cùng tác động lên một Deployment. Vì vậy cần cả hai:

- Dedup request theo idempotency key có phạm vi và hash payload.
- Conflict policy và phiên bản trạng thái cho những ý định khác nhau trên cùng resource.

## 15. Tạo reservation nguyên tử thay vì check-then-insert

Một lỗi phổ biến là API làm:

~~~text
1. SELECT có job RUNNING nào cho resourceKey không?
2. Nếu không → INSERT job RUNNING.
~~~

Hai request đồng thời có thể đều đọc thấy “không có” trước khi một request insert. Chỉ kiểm tra trong ứng dụng là không đủ.

Một cách đơn giản là bảng **active resource claim** với unique key:

~~~sql
CREATE TABLE resource_claims (
    resource_key    TEXT PRIMARY KEY,
    operation_id    UUID NOT NULL,
    fencing_token   BIGINT NOT NULL,
    lease_until     TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Trong transaction tạo job, thử đặt claim.
INSERT INTO resource_claims
    (resource_key, operation_id, fencing_token, lease_until)
VALUES
    (:resource_key, :operation_id, 1, now() + interval '90 seconds')
ON CONFLICT (resource_key) DO NOTHING
RETURNING resource_key;
~~~

Nếu insert không trả về dòng, thao tác phải theo **conflict policy**: xếp hàng, báo `409` hoặc tạo desired generation mới để supersede. Lược đồ này là **minh họa**, chưa xử lý trọn vẹn takeover sau lease hết hạn, fencing token tăng đơn điệu qua nhiều lần sở hữu, cleanup và việc claim có thể bị xóa rồi tạo lại.

Trong production, fencing token phải được cấp bởi một **bộ đếm có tính đơn điệu bền vững**, không reset về 1 mỗi lần xóa/reinsert claim. Một phương án là bảng resource state với `next_fence` tăng trong transaction; không xóa lịch sử phiên bản cần thiết để phát hiện stale writer.

### Bảo toàn bất biến với quota chung

Nếu hai job cùng cấp CPU cho các service khác nhau nhưng tiêu thụ cùng quota team, chúng không xung đột trên `serviceId` mà vẫn có thể vượt hạn mức tổng. Cần reservation bằng transaction trên **tenant quota aggregate**:

~~~sql
-- Pseudocode SQL: đặt trong transaction và xử lý số dòng RETURNING.
UPDATE tenant_quotas
SET reserved_cpu = reserved_cpu + :requested_cpu,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND reserved_cpu + :requested_cpu <= cpu_limit
RETURNING version;
~~~

Không có dòng nghĩa là quota đã hết hoặc đang bị tranh chấp; không tự “retry đến khi được” mà bỏ qua giới hạn. Reservation phải có owner, thời hạn, cleanup/compensation để không chiếm quota vĩnh viễn khi job thất bại.

## 16. Chuyển giao quyền sở hữu job một cách bền vững

Một mô hình job có thể lưu:

~~~json
{
  "operationId": "op-B",
  "resourceKey": "tenant-a/cluster-dev/team-orders-dev/orders-api",
  "desiredGeneration": 22,
  "status": "RUNNING",
  "currentAttempt": "attempt-2",
  "leaseOwner": "worker-17",
  "fencingToken": 42,
  "leaseUntil": "2026-12-01T09:04:30Z",
  "requesterSubject": "developer-subject-from-identity",
  "policyDecisionRef": "policy-dec-108",
  "requestedImage": "registry.example.internal/orders@sha256:<digest-v3>"
}
~~~

Job store phải lưu state transition cùng outbox event để scheduler/worker khôi phục khi tiến trình chết. Khi worker hoàn thành:

~~~sql
UPDATE platform_jobs
SET status = 'SUCCEEDED',
    result_ref = :verified_ref,
    updated_at = now()
WHERE id = :operation_id
  AND resource_key = :resource_key
  AND status = 'RUNNING'
  AND fencing_token = :fencing_token
  AND desired_generation = :expected_generation
  AND lease_owner = :worker_id;
~~~

Trong giao dịch thật cần kiểm tra **row count** và đồng bộ status trên desired state nếu được cập nhật, đặc biệt là kiểm tra `expected_generation` so với **generation hiện hành của tài nguyên** trong cùng ranh giới transaction hoặc một CAS. Nếu chỉ so với `desired_generation` lưu trong job, job cũ có thể vẫn ghi success dù resource mới đã được chấp nhận.

### Outbox và giao message lặp

Sau khi job chuyển `WAITING_RESOURCE → READY`, ghi outbox `JobReady` cùng transaction. Outbox relay có thể publish lặp, broker có thể giao lại; worker phải claim có điều kiện theo resource claim + job version. Message trùng không được tạo một quyền xử lý mới nếu operation đã ở trạng thái khác.

## 17. Không giữ lock lâu để chờ approval hoặc readiness

Một job production deploy có thể đợi phê duyệt 2 ngày. Giữ resource lock trong toàn bộ thời gian chờ làm mọi job khác trên service bị kẹt dù chưa có side effect.

Thay vào đó, tách:

1. **Intent reservation / approval:** job ở `WAITING_APPROVAL`; xác định xung đột ở cấp nghiệp vụ nhưng không cần giữ worker hay transaction lock.
2. **Execution admission:** sau approval, kiểm tra lại quyền, quota, desired generation và conflict policy; chỉ lúc đó cấp claim thực thi.
3. **Submit desired state:** commit cấu hình đã duyệt bằng CAS/PR/CRD; thiết lập owner rõ.
4. **Reconciliation/readiness:** chờ bằng durable timer/event, không giữ transaction database trong suốt thời gian rollout.
5. **Release/transition:** nhả claim khi đến checkpoint an toàn theo hợp đồng; job có thể vẫn quan sát `Ready` nhưng không còn làm writer cạnh tranh.

Với workflow engine, các bước chờ lâu cần **durable signal/timer**. Với queue + worker, lưu trạng thái `WAITING_EXTERNAL` và đánh thức theo event/resync. Cả hai đều cần kiểm tra lại policy trước side effect mới.

## 18. Hủy, retry và kết quả muộn cần được quản lý như xung đột

### Retry của job cũ

Worker A đã bị mất lease và scheduler giao cho worker B. A sau đó tỉnh lại và trả kết quả thành công. **Không dùng “ai trả về trước/đến sau thắng”.** Khi ghi job state cần so `attemptId`, fencing token và expected version. Nếu A đã tạo tài nguyên, ghi evidence để đối soát, không cho A ghi lại desired state.

### Rollback cũng là một yêu cầu thay đổi

Rollback image `v3 → v2` không nên là “khôi phục lại trạng thái cũ bất chấp version hiện hành”. Nó là **một operation mới** với expected version, người yêu cầu, quyền, phê duyệt và generation mới. Như vậy rollback không vô tình ghi đè một hotfix `v4` đã được deploy trong lúc lệnh rollback đang chờ.

### Cancel không đồng nghĩa resource chưa bị ảnh hưởng

Một job bị cancel sau khi gửi lệnh tạo database có thể vẫn nhận callback cấp database thành công. IDP phải đối soát tài nguyên, lập kế hoạch giữ/dọn phù hợp chính sách và có audit. Nếu cần xóa, thực hiện một thao tác cleanup có idempotency và phân quyền riêng; không xóa tài nguyên đã được người dùng khác tiếp quản.

## 19. Observability: đo xung đột và thời gian chờ

Quản lý concurrency không chỉ để ngăn bug; nó ảnh hưởng trực tiếp tốc độ tự phục vụ và khả năng dự đoán của nền tảng.

| Chỉ số | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `resource_conflicts_total{operation,type}` | Bao nhiêu thao tác bị tranh chấp? | Rà soát conflict policy, nhu cầu serialize |
| `resource_lane_wait_seconds` | Job phải chờ resource key bao lâu? | Phát hiện head-of-line blocking |
| `optimistic_conflict_total{resource_type}` | Bao nhiêu CAS/ETag không đạt? | Tìm hot resource, cải thiện retry/rebase |
| `stale_worker_write_rejected_total` | Bao nhiêu ghi từ fence/version cũ bị chặn? | Đánh giá worker timeout/lease |
| `superseded_operations_total{environment}` | Bao nhiêu job cũ được thay bởi generation mới? | Phân tích trải nghiệm deploy liên tục |
| `resource_reconcile_drift_seconds` | Tài nguyên lệch desired state bao lâu? | Theo dõi việc stale writes gây drift |
| `resource_claim_age_seconds` | Claim đang được giữ bao lâu? | Phát hiện orphan/stuck claims |
| `quota_reservation_expired_total` | Reservation mồ côi được giải phóng | Điều tra workflow thất bại |
| `time_to_ready_seconds` | Developer nhận kết quả dùng được khi nào? | Cân bằng tính đúng và latency |

Metric labels nên có cardinality thấp (operation type, environment, resource type), không đưa `resourceKey`, `jobId` hoặc subject người dùng trực tiếp vào metric labels. Các định danh này phù hợp với log/trace có kiểm soát truy cập.

Audit nên giữ `operationId`, `resourceKey`, `requester`, `expectedVersion`, `desiredGeneration`, `attemptId`, `fencingToken`, quyết định conflict policy, thời điểm claim/release và resource reference. Tránh ghi token, kubeconfig hoặc secret. Portal nên giải thích **job đang đợi tài nguyên, bị từ chối xung đột hay đã bị thay thế**, thay vì chỉ hiện “Deploy failed”.

## 20. Kiểm thử lỗi thời và tranh chấp trước khi phát hành

| Kịch bản | Kết quả phải đạt |
| --- | --- |
| Hai request cùng đọc version 7 rồi cùng cập nhật | Tối đa một CAS thành công; bên còn lại nhận conflict |
| Hai request đồng thời tạo claim cùng resource key | Unique constraint/transaction ngăn hai chủ sở hữu hợp lệ |
| Hai service khác resource key cùng deploy | Có thể chạy song song trong quota |
| Job A chậm, job B ghi desired generation mới | A không ghi đè B; kết quả đúng generation |
| Worker A hết lease, B takeover | A không commit job state với fence cũ |
| A đã gửi side effect rồi mất lease | B kiểm tra kết quả và idempotency trước khi thử lại |
| Outbox publish `JobReady` hai lần | Claim/inbox ngăn việc xử lý trùng |
| Queue giao lại message sau commit | Operation không bị chuyển lùi trạng thái |
| API trả 409 khi resource busy | Người dùng nhận mã lỗi, tham chiếu job có quyền xem và hướng xử lý |
| API trả 412 khi If-Match cũ | Không cập nhật resource, người dùng có thể lấy version mới |
| Cancel khi lệnh deploy đã gửi | Trạng thái phản ánh side effect thực tế và cleanup hợp lệ |
| Rollback cũ hoàn thành sau deploy hotfix | Không ghi đè hotfix mới nếu expected version đã đổi |
| Workflow đang chờ approval lâu | Không giữ DB transaction/worker lease, vẫn xử lý conflict đúng khi được duyệt |
| Hai job cấp CPU vào cùng quota team | Reservation transaction ngăn vượt hạn mức |
| GitOps và workflow cùng sửa Deployment | Quy định một owner, tránh vòng lặp ghi đè |
| Webhook callback từ generation cũ | Không cập nhật projection của generation mới |
| Tenant A đoán được resource key tenant B | Không chiếm khóa/đọc job/ghi tài nguyên vượt quyền |
| Resource claim hết hạn nhưng worker cũ còn sống | Hệ thống đích hoặc reconciliation chặn/sửa stale side effect |
| Có job kẹt và claim không giải phóng | Recovery có timeout, fencing và runbook, không giải phóng bừa |
| Provider cloud không hỗ trợ CAS | Dùng stable resource key, ID/idempotency và serialization/reconciliation, ghi rõ giới hạn đảm bảo |

### Bài tập: chọn cơ chế cho từng loại công việc

**Tình huống A — Hai image cạnh tranh.** Developer A deploy image A, một phút sau developer B deploy image B. B được chấp nhận là desired state mới. A hoàn thành muộn. Bạn thiết kế gì?  
**Gợi ý:** cấp desired generation tăng đơn điệu khi chấp nhận B, không cho A ghi lại desired config; controller áp generation B, phản hồi A là `SUPERSEDED` (hoặc trạng thái lịch sử phù hợp), xác minh image quan sát được.

**Tình huống B — Hai job cùng tăng quota.** Mỗi job muốn dành 4 CPU cho một service khác, quota tenant còn 6 CPU. Nếu cả hai đọc “còn 6” rồi ghi độc lập, chuyện gì xảy ra?  
**Gợi ý:** race dẫn đến vượt quota. Phải reserve nguyên tử trong DB hoặc quota service qua CAS/transaction, chỉ một trong hai yêu cầu được cấp 4 CPU.

**Tình huống C — Distributed lock hết hạn.** A giữ lock 60 giây, nhưng lời gọi API chậm 90 giây. B đã takeover. A có thể gây lỗi dù không còn lock không?  
**Gợi ý:** Có. A vẫn có thể gửi side effect hoặc nhận phản hồi muộn. Fencing trong DB ngăn ghi state cũ, còn API đích phải có precondition/idempotency hoặc có reconciler theo desired state mới nhất.

**Tình huống D — GitOps và portal cùng sửa manifest.** Portal patch trực tiếp Deployment khi GitOps controller liên tục sync từ Git. Người dùng thấy image đổi qua lại. Cách sửa?  
**Gợi ý:** thống nhất ownership. Portal/workflow cập nhật desired state/PR, GitOps controller áp manifest; đợi revision mới hội tụ thay vì hai writer đồng thời chỉnh cùng trường.

**Tình huống E — Rollback sau hotfix.** Một rollback được tạo khi image đang ở v3, nhưng khi được duyệt thì hotfix v4 đã triển khai. Có thể áp rollback về v2 ngay không?  
**Gợi ý:** Không tự động. Approval/expected desired version cần được kiểm tra lại; báo conflict, yêu cầu xác nhận ý định mới, ghi thành operation/generation mới hợp lệ.

## 21. Checklist thiết kế trong Internal Developer Platform

1. **Định nghĩa resource identity:** khóa được tra từ catalog/nguồn tin cậy, đúng phạm vi tenant, service, môi trường và cloud account.
2. **Định nghĩa conflict policy:** serialize, reject, latest desired state hoặc merge; thể hiện rõ trên self-service API.
3. **Bảo vệ admission:** authn, authz, quota, approval, idempotency và expected version.
4. **Cập nhật bền vững bằng transaction/CAS:** không dựa vào `SELECT rồi INSERT` tách rời khi cạnh tranh.
5. **Chặn worker cũ:** lease + fencing + attempt/version checks, không chỉ khóa có TTL.
6. **Bảo vệ side effect:** idempotency key, external version/precondition hoặc single-writer reconciliation.
7. **Giữ một owner của desired state:** tránh workflow, GitOps, HPA và controller giằng co cùng trường.
8. **Không giữ lock trong lúc chờ lâu:** tách reservation, approval, execution, readiness; có checkpoint và recovery.
9. **Cấp generation cho mỗi ý định mới:** không để callback/job cũ khẳng định generation mới đã Ready.
10. **Xử lý rollback/cancel như operation có kiểm soát:** không thay đổi tài nguyên theo snapshot cũ một cách ngầm định.
11. **Bảo vệ quota và invariant chung:** dùng reservation transaction thay vì chỉ khóa từng service.
12. **Quan sát xung đột:** đo conflict, queue wait, stale writes, drift và time-to-ready; cung cấp thông điệp hành động cho developer.
13. **Kiểm thử race thực tế:** đồng thời nhận request, mất lease, message lặp, callback đến muộn, GitOps drift, retry và provider timeout.

## Ghi nhớ

**Hai job chạy cùng lúc không nhất thiết sai; sai là khi chúng cùng sửa một tài nguyên mà thiếu quy tắc về ý định, phiên bản và quyền ghi.** IDP cần xác định resource key và conflict policy, bảo vệ state bằng transaction/CAS, quản lý worker bằng lease/fencing, giữ idempotency và đối soát side effect ở hệ thống đích. Với tài nguyên sống lâu, một desired state có version và controller chịu trách nhiệm hội tụ thường giúp tránh nhiều xung đột giữa các job bất đồng bộ.

Khi portal giải thích được vì sao job bị xếp hàng, bị từ chối, bị thay thế hoặc đã hội tụ đến đúng generation, nền tảng đáp ứng mục tiêu tự phục vụ **an toàn, có thể dự đoán và dễ vận hành** cho lập trình viên.
