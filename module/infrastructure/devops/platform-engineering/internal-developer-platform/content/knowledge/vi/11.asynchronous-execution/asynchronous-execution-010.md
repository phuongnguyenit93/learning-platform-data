# Giới hạn đồng thời, hạn mức và phạm vi ảnh hưởng của tự động hóa

Trong một **Internal Developer Platform (IDP)**, lập trình viên có thể tự tạo dịch vụ, chọn template, cấp database, tạo preview environment và triển khai ứng dụng mà không cần mở ticket thủ công. Nhưng mỗi yêu cầu self-service có thể kích hoạt hàng chục lời gọi đến Git provider, Kubernetes, CI, cloud API và service catalog. Khi hàng trăm nhóm cùng gửi yêu cầu, **tự động hóa không được phép khuếch đại tải hoặc mở rộng tác động vượt phạm vi đã phê duyệt**.

Giả sử IDP chạy một workflow `CreatePreviewEnvironment`: clone template, tạo namespace, cấp database nhỏ, triển khai ứng dụng và đặt thời hạn tự dọn. Một lỗi ở scheduler khiến 500 job cùng được đánh dấu `READY` sau khi hệ thống khởi động lại. Nếu tất cả worker lập tức cấp tài nguyên, cloud account có thể chạm quota, Kubernetes API bị quá tải, chi phí tăng mạnh và thao tác dọn tự động có thể ảnh hưởng những namespace không thuộc workflow.

Vấn đề này không giải quyết bằng cách tăng số worker vô hạn. Cần **giới hạn đồng thời (concurrency limits)**, **hạn mức và ngân sách (quotas/budgets)**, **điều tiết tốc độ và backpressure**, cùng các **ranh giới phạm vi ảnh hưởng (blast radius)** dựa trên tenant, môi trường, loại tác vụ, tài nguyên và quyền thực thi.

Trong mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, mục tiêu là thiết kế IDP như **một sản phẩm nội bộ đáng tin cậy**: service catalog xác định owner, template cung cấp cấu hình an toàn, self-service API từ chối hoặc xếp hàng có lý do, policy guardrail giới hạn quyền và chi phí, và đội platform đo được trải nghiệm developer khi hệ thống chịu tải.

## 1. Tình huống xuyên suốt: 500 yêu cầu preview environment

Một preview environment có thể gồm:

| Bước | Tài nguyên hoặc hệ thống | Chi phí/tải có thể phát sinh |
| --- | --- | --- |
| `Validate` | Identity, service catalog, policy | CPU/DB cho kiểm tra, quota lookups |
| `Repository` | Git provider | Rate limit API, repository hoặc branch tạm |
| `Pipeline` | CI provider | API requests, runner minutes |
| `Namespace` | Kubernetes | API writes, namespace/quota/RoleBindings |
| `Database` | Cloud provider | Database instance, storage, network, chi phí theo giờ |
| `Deploy` | Kubernetes/GitOps | API writes, Pod CPU/memory, image pull |
| `Ready` | Kubernetes/readiness | Watch hoặc polling |
| `Cleanup` | Kubernetes/cloud/Git | Lệnh delete/revoke, rủi ro dữ liệu và quyền |

Định nghĩa ban đầu của một thiết kế minh họa:

- Toàn IDP chỉ chạy tối đa 40 bước có side effect cùng lúc.
- Mỗi tenant tối đa 4 workflow tạo preview đang thực thi, kể cả khi tenant gửi 100 yêu cầu.
- Mỗi cloud account chỉ có 5 lệnh cấp database đồng thời và 10 request/giây theo giới hạn được đo.
- Tổng số preview đang tồn tại của một team có quota riêng, không phải chỉ quota số job.
- Cleanup production không chạy tự động chỉ vì một lịch TTL, mà phải tuân thủ đúng ownership, data policy và điều kiện phê duyệt.
- Retry sau outage phải dùng backoff/jitter và ngân sách, không nhân tải lên provider.

Các số này **chỉ để minh họa cách tư duy**; phải chọn ngưỡng thật từ số liệu latency, quota nhà cung cấp, nhu cầu developer, mức ưu tiên, SLO và năng lực nền tảng.

~~~mermaid
flowchart TD
    U["Developer hoặc CI gửi yêu cầu"] --> API["Self-service API"]
    API --> P{"Authentication, policy, scope"}
    P -->|Từ chối| DENY["403/422 hoặc action required"]
    P -->|Hợp lệ| Q{"Quota và ngân sách đủ?"}
    Q -->|Thiếu| LIMIT["409/429 hoặc điều chỉnh request"]
    Q -->|Đủ| J[("Durable job + quota reservation")]
    J --> S["Scheduler công bằng giữa tenant"]
    S --> C{"Global/tenant/provider concurrency"}
    C -->|Chưa có slot| WAIT["WAITING_CAPACITY"]
    WAIT --> S
    C -->|Có slot| W["Worker quyền hạn chế"]
    W --> T["Git / Kubernetes / cloud / CI"]
    T --> O["Observe, reconcile, lưu trạng thái"]
    O --> J
~~~

Điều đáng chú ý: **“được quyền gửi yêu cầu” khác “có đủ ngân sách để cấp resource” và cũng khác “có slot chạy ngay”**. API và scheduler cần phản ánh ba quyết định này bằng trạng thái riêng.

## 2. Phân biệt concurrency, rate, quota, budget và blast radius

| Khái niệm | Câu hỏi nó trả lời | Đơn vị ví dụ | Lỗi nếu dùng sai |
| --- | --- | --- | --- |
| **Concurrency limit** | Có bao nhiêu tác vụ đang hoạt động cùng lúc? | 5 lệnh CreateDatabase đồng thời | Một worker có thể phát quá nhiều request theo thời gian dù concurrency thấp |
| **Rate limit** | Bao nhiêu yêu cầu được bắt đầu trong một khoảng thời gian? | 10 request/giây đến provider | Rate thấp không ngăn job chạy rất lâu và chiếm nhiều slot |
| **Resource quota** | Tổng tài nguyên được phép chiếm giữ? | 20 preview DB đang tồn tại/team | Job hoàn thành nhưng resource không được dọn vẫn tiêu quota |
| **Budget** | Mức chi phí hoặc lượng tiêu thụ cho kỳ nhất định? | CPU-hours/ngày, chi phí/tháng | Quota số lượng không kiểm soát thời gian tồn tại và tier đắt |
| **Queue capacity** | Có thể giữ bao nhiêu yêu cầu chưa chạy? | 1.000 job chờ | Queue không giới hạn có thể biến outage thành backlog nhiều ngày |
| **Deadline/TTL** | Một job hoặc tài nguyên tồn tại tối đa bao lâu? | Preview hết hạn sau 24 giờ | TTL không thay thế kiểm quyền xóa và bảo vệ dữ liệu |
| **Blast radius** | Nếu automation lỗi, tối đa ảnh hưởng đến ai/cái gì? | Chỉ một tenant, một account dev, một nhóm resource có owner tag | Một quyền cluster-admin có thể ảnh hưởng toàn cluster dù chỉ một job chạy |

**Giới hạn đồng thời không phải hạn mức tài nguyên.** Một lệnh cấp database chạy xong trong 30 giây sẽ giải phóng slot worker, nhưng database vẫn tồn tại và tính phí. Ngược lại, quota còn trống không bảo đảm cloud API có năng lực nhận thêm 200 lệnh tạo cùng lúc.

Cần ít nhất ba loại quyết định độc lập:

1. **Admission:** yêu cầu có hợp lệ về dữ liệu/quyền/ngân sách và có được tiếp nhận không?
2. **Dispatch:** công việc được chấp nhận có được phép bắt đầu *ngay lúc này* không?
3. **Lifetime management:** tài nguyên tạo ra có còn hợp lệ, còn thuộc quota, có cần gia hạn/dọn hoặc bàn giao không?

## 3. Tại sao tăng worker có thể làm hệ thống chậm hơn?

Khi concurrency tăng, throughput thường tăng lúc đầu. Nhưng sau một điểm, tài nguyên chung trở thành nút thắt:

- Cloud API bắt đầu trả `429`, khiến retry tăng.
- Kubernetes API server và admission webhook chịu nhiều request ghi.
- CI provider hết runner slot; job đợi và timeout.
- Database job store bị tranh chấp row lock, transaction latency tăng.
- Worker giữ quá nhiều socket/memory, tăng OOM và restart.
- Tải retry + thao tác mới cạnh tranh nhau, gây **retry storm**.
- Nhiều request dùng chung credential có thể vượt giới hạn của cả account.

~~~mermaid
flowchart LR
    A["Tăng số worker"] --> B["Nhiều request đồng thời"]
    B --> C{"Dependency đủ năng lực?"}
    C -->|Có| D["Throughput cải thiện"]
    C -->|Không| E["429 / timeout / contention"]
    E --> F["Retry tăng và job giữ slot lâu"]
    F --> B
    E --> G["Latency và failure rate xấu đi"]
~~~

Định luật Little cung cấp một cách kiểm tra *xấp xỉ* khi hệ thống ở trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình đang ở trong hệ thống, `λ` là throughput trung bình (công việc/giây) và `W` là thời gian trung bình một công việc lưu lại trong hệ thống (giây). Ví dụ khi xử lý 2 job/giây, mỗi job lưu trong hệ thống trung bình 10 giây, ta kỳ vọng khoảng 20 job trung bình đang ở đó **nếu các giả định trạng thái ổn định phù hợp**.

Đừng dùng công thức như công cụ tự động tăng worker một cách mù quáng. Phải tách **queue wait**, **service time**, **external waiting**, **retries** và **resource utilization**; khi hệ thống chưa ổn định hoặc job có thời gian chạy rất lệch, các trung bình có thể che giấu tail latency.

## 4. Admission control: chặn hoặc trì hoãn trước khi gây tác động

Tại API tiếp nhận, IDP nên kiểm tra những điều có thể xác định sớm:

- **Danh tính và tenant:** người gọi có quyền tạo preview cho service/môi trường này?
- **Service catalog:** service thuộc team nào, template/owner có hợp lệ?
- **Schema:** CPU, memory, database tier, region, TTL có trong tập được phép?
- **Policy:** registry, network, vùng cloud, dữ liệu production và yêu cầu phê duyệt?
- **Quota:** team đã có bao nhiêu preview resource; yêu cầu mới có vượt giới hạn?
- **Budget:** yêu cầu dự kiến có được cấp quyền tiêu thụ tài nguyên trong kỳ hiện tại?
- **Idempotency:** cùng key và payload có phải một operation đã chấp nhận không?
- **Capacity:** có thể nhận thêm job vào queue hữu hạn không; nếu nhận thì có SLA hợp lý?

Ví dụ định dạng request:

~~~http
POST /v1/preview-environments HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: preview-pr-2718
Content-Type: application/json

{
  "service": "billing-api",
  "pullRequest": 2718,
  "databaseTier": "small",
  "ttlHours": 24
}
~~~

Một phản hồi khi yêu cầu đã được **commit bền vững**:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_preview_2718
Content-Type: application/json

{
  "operationId": "op_preview_2718",
  "status": "WAITING_CAPACITY",
  "reasonCode": "TENANT_CONCURRENCY_LIMIT",
  "message": "Yêu cầu đã được tiếp nhận, đang chờ lượt tạo môi trường."
}
~~~

`202` **không** nghĩa slot worker đã được cấp hoặc tài nguyên đã sẵn sàng. Nếu queue/budget không thể tiếp nhận an toàn, API nên từ chối ngay với mã và hướng sửa rõ ràng theo hợp đồng thay vì ghi job rồi để đợi vô thời hạn.

### Phân biệt các kiểu từ chối

| Tình huống | Mã/hợp đồng gợi ý | Hành động của client |
| --- | --- | --- |
| Payload thiếu trường | `400/422` + field errors | Sửa yêu cầu |
| Người gọi không có quyền | `403` hoặc phản hồi không tiết lộ resource | Yêu cầu quyền/đổi phạm vi |
| Yêu cầu vượt quota resource | `409/422` với `QUOTA_EXCEEDED` theo contract | Giảm resource hoặc xin tăng quota |
| API đang rate-limit người gọi | `429` và `Retry-After` khi phù hợp | Chờ, không spam request |
| Hệ thống quá tải không nhận thêm job | `503` với thông tin thử lại phù hợp | Chờ; dùng idempotency key khi gửi lại |
| Job hợp lệ đã nhận nhưng chưa có slot | `202` + `WAITING_CAPACITY` | Theo dõi operation ID |
| Tài nguyên bị một operation khác chiếm | `409` hoặc `202` chờ theo conflict policy | Theo dõi operation đang ảnh hưởng hoặc chờ |

Không có một ánh xạ HTTP bắt buộc cho mọi chính sách nội bộ; điều thiết yếu là **phân biệt lỗi dữ liệu/quyền/quota với tạm thiếu năng lực** và không khuyến khích client gửi lại các job đã được nhận.

## 5. Giới hạn đồng thời đa chiều

Một giới hạn toàn cục đơn lẻ thường quá thô. Một công việc cần được cấp phép đồng thời tại nhiều tầng:

| Tầng | Ví dụ giới hạn | Điều được bảo vệ |
| --- | --- | --- |
| **Global worker pool** | Tối đa 40 bước có side effect | CPU/memory và năng lực chung IDP |
| **Tenant/team** | Tối đa 4 workflow provision hoạt động | Fairness, tránh một team lấn các team khác |
| **Operation type** | Tối đa 6 bước provision DB | Tác vụ đắt/chậm không chiếm toàn bộ pool |
| **Provider account/credential** | Tối đa 5 API writes và rate 10/s | Rate/quota chung phía cloud provider |
| **Region/cluster** | Tối đa 8 cập nhật namespace trên một cluster | Kubernetes/control-plane capacity |
| **Environment** | Production concurrency thấp và review chặt | Giảm blast radius vào workload quan trọng |
| **Resource key** | Tối đa 1 writer cho `service/env` | Chặn hai job sửa cùng tài nguyên xung đột |
| **Security action class** | Tối đa 1 cleanup phá hủy đã duyệt/đơn vị phạm vi | Giảm tác động hàng loạt của thao tác rủi ro |

~~~mermaid
flowchart TD
    J["Job tạo preview DB"] --> A{"Global slot còn?"}
    A -->|Không| W["WAITING_CAPACITY"]
    A -->|Có| B{"Tenant slot còn?"}
    B -->|Không| W
    B -->|Có| C{"Provider/account slot còn?"}
    C -->|Không| W
    C -->|Có| D{"Resource lock + policy đúng?"}
    D -->|Không| W
    D -->|Có| E["Claim + thực thi"]
~~~

Một bước không được phép giữ 3 slot rồi **chờ vô hạn slot thứ tư** nếu điều này có thể dẫn đến deadlock hoặc làm giảm hiệu suất. Có thể dùng bộ **admission arbiter** cấp đồng thời toàn bộ permits cần thiết, hoặc đặt thứ tự lấy permits nhất quán, timeout và giải phóng đúng owner. Scheduler phải thiết kế lại đường claim khi một loại slot bị nghẽn.

### Giới hạn dựa trên tài nguyên không phải chỉ tên task

Hai job `Deploy` lên hai service độc lập có thể chạy song song. Hai job `Deploy` lên cùng `billing-api/dev` cần chính sách xung đột phiên bản. Một job `ProvisionDB` có thể dùng **cả slot cloud account và budget team**. Tách các tài nguyên kiểm soát giúp vừa bảo đảm an toàn, vừa tránh tuần tự hóa không cần thiết.

## 6. Semaphore và token bucket giải hai bài toán khác nhau

**Semaphore** thường giới hạn số lượng tác vụ đang hoạt động. **Token bucket** thường giới hạn tốc độ bắt đầu request theo thời gian, cho phép một mức burst có kiểm soát.

### Semaphore cho concurrency

~~~text
provider-db-create semaphore: capacity = 5

Đang chạy:
  job-A: 1 permit
  job-B: 1 permit
  job-C: 1 permit
  job-D: 1 permit
  job-E: 1 permit

job-F: WAITING_CAPACITY, chưa gọi CreateDatabase
~~~

Permit cần **owner, lease và quy trình thu hồi** khi worker chết. Nếu permit chỉ là một biến `activeCount` trong RAM, hai scheduler có thể cùng cho chạy vượt giới hạn. Nếu worker bị kill mà không release, counter có thể kẹt; nếu tự giảm counter quá sớm khi external operation còn chạy, số thao tác thực tế vẫn vượt giới hạn. Khi một thao tác provider chạy bất đồng bộ, cần xác định permit bảo vệ giai đoạn **submit request**, **provision đang diễn ra** hay **tài nguyên tồn tại** — ba thứ có semantics khác nhau.

### Token bucket cho request rate

Giả sử provider cho tối đa 10 request/giây và cho phép burst 20 request. Bucket có:

- `capacity=20` token;
- `refillRate=10 token/giây`;
- mỗi request phù hợp tiêu thụ 1 token;
- không còn token thì request phải chờ thời điểm phù hợp hoặc bị từ chối.

Công thức đơn giản:

\[
tokens(t)=\min\bigl(capacity,\; tokens(t_0)+refillRate \times (t-t_0)\bigr)
\]

Token được tiêu thụ **nguyên tử** tại thời điểm cấp phép. Một batch 100 request không được cùng đọc “còn 20 token” rồi đều trừ 1 trên các worker khác nhau.

~~~yaml
# Minh họa cấu hình, không phải schema mặc định của Redis/queue engine.
providerRateLimit:
  key: "cloud-account:dev-a"
  capacity: 20
  refillPerSecond: 10
  costPerCreateDatabase: 2
  maxConcurrentCreateDatabase: 5
~~~

Nếu một lệnh `CreateDatabase` tính 2 token thay vì 1, bucket giới hạn tương đối theo **chi phí API**; nhưng vẫn phải có quota resource và đồng thời riêng. Các giá trị này là giả định ví dụ, không phải thông số thật của cloud provider nào.

**Rate limit không thay thế concurrency:** nếu mỗi request tồn tại 30 giây, dù bắt đầu 10 request/giây thì có thể có khoảng 300 request đang chờ hoàn tất trong điều kiện ổn định. Ngược lại, concurrency 5 không giới hạn số request/giây nếu mỗi request trả về rất nhanh.

## 7. Distributed concurrency: cấp permit nguyên tử và khôi phục sau crash

Trong hệ thống nhiều scheduler/worker, giới hạn đồng thời phải được phối hợp qua nguồn trạng thái bền vững hoặc dịch vụ rate-limit được thiết kế cho mục đích đó. Một mẫu là **permit lease table**:

~~~sql
-- PostgreSQL minh họa.
CREATE TABLE execution_permits (
    permit_id      UUID PRIMARY KEY,
    pool_key       TEXT NOT NULL,
    operation_id   UUID NOT NULL,
    step_key       TEXT NOT NULL,
    owner_id       TEXT NOT NULL,
    lease_until    TIMESTAMPTZ NOT NULL,
    fence          BIGINT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (pool_key, operation_id, step_key)
);

CREATE TABLE capacity_pools (
    pool_key       TEXT PRIMARY KEY,
    max_active     INTEGER NOT NULL CHECK (max_active >= 0),
    next_fence     BIGINT NOT NULL DEFAULT 0
);
~~~

Chỉ tạo permit khi **số permit còn hiệu lực** trong pool nhỏ hơn `max_active`, và phải làm kiểm tra–cấp phép **trong transaction có đồng bộ đúng**. Ví dụ triển khai có thể khóa hàng `capacity_pools` bằng `SELECT ... FOR UPDATE`, đếm permit còn hiệu lực, tăng `next_fence` rồi insert permit. Với nhiều pool cùng lúc, cần thứ tự khóa nhất quán hoặc cơ chế reservation nguyên tử để tránh deadlock.

Không chạy:

~~~sql
-- PHẢN VÍ DỤ: race giữa các scheduler nếu chạy độc lập.
SELECT count(*) FROM execution_permits WHERE pool_key = :pool;
-- Nếu count < max, INSERT một permit mà không khóa pool.
~~~

Hai scheduler có thể đều đọc `count=4`, `max=5` rồi cùng cấp permit mới, thành 6. Unique key theo operation chỉ chặn cùng job cấp lặp, **không bảo vệ tổng quota pool**.

### Lease expiry không tự thu hồi side effect

Worker A giữ permit, gửi request tạo DB rồi mất kết nối. Sau timeout, permit bị thu hồi và worker B được cấp permit. A vẫn có thể tiếp tục xử lý ở provider. Vì thế capacity permit là cơ chế **điều phối dựa trên sự quan sát và lease**, không phải giao dịch phân tán bảo đảm giới hạn thao tác bên ngoài tuyệt đối.

Đối với những operation rủi ro, cần thêm:
- stable operation key/idempotency;
- tra trạng thái provider trước retry/takeover;
- giới hạn outstanding provision theo provider request ID;
- fencing/expected version ở hệ thống đích nếu có;
- reconciliation và cảnh báo khi số tài nguyên thực tế lệch với reservation.

Khi worker hoàn thành hoặc crash, release phải xác nhận **đúng permitId/owner/fence**; không cho worker cũ xóa permit mới sau takeover. Có recovery dọn permit hết lease bằng transaction và audit.

## 8. Quota tài nguyên: reservation khác resource đã tồn tại

Quota là giới hạn **số tài nguyên đang chiếm giữ**, không phải số job đang chạy.

Ví dụ team có quota tối đa 8 preview DB; đã có 7 DB tồn tại, một job mới có thể được nhận. Nếu hai job cùng đọc “còn 1 DB” rồi đều tạo DB, cả hai có thể vượt quota.

Cần **reservation nguyên tử trước side effect**:

~~~sql
-- Minh họa: tenant_quotas đã có một hàng cho tenant/resource_type.
UPDATE tenant_quotas
SET reserved_units = reserved_units + :requested_units,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND resource_type = 'preview_database'
  AND used_units + reserved_units + :requested_units <= max_units
RETURNING version;
~~~

Hàm UPDATE trong transaction đảm bảo hai request cạnh tranh cùng một hàng không dễ vượt giới hạn theo logic trên. Nhưng cần bảng **quota_reservations** với `reservation_id`, `operation_id`, `resource_key`, `status`, `expires_at` để đối soát, chặn lặp và giải phóng đúng reservation.

Quy trình:

1. API/worker xác định nhu cầu quota theo template đã duyệt.
2. Tạo reservation có ID ổn định trong transaction; quota tổng phản ánh **used + reserved**.
3. Khi provider xác nhận resource tồn tại, chuyển reservation `RESERVED → CONSUMED` và cập nhật số used **nguyên tử**.
4. Nếu thao tác chắc chắn không tạo resource, release reservation.
5. Nếu kết quả chưa rõ sau timeout, giữ reservation ở `VERIFYING` hoặc trạng thái riêng; **không** release ngay rồi cho job khác cấp vượt quota.
6. Khi resource bị xóa và đã xác minh, giảm used bằng resource identity, không chỉ dựa vào việc job cleanup đã enqueue.

~~~mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> CONSUMED: Resource đã tồn tại/được xác minh
    RESERVED --> VERIFYING: Provider timeout, kết quả chưa rõ
    VERIFYING --> CONSUMED: Tìm thấy resource đúng owner
    VERIFYING --> RELEASED: Chứng minh không cấp resource
    RESERVED --> RELEASED: Chắc chắn chưa tạo, hủy an toàn
    CONSUMED --> DELETING: Có cleanup intent hợp lệ
    DELETING --> RELEASED: Resource đã xóa/không còn tính quota
    CONSUMED --> [*]
    RELEASED --> [*]
~~~

**Không dùng TTL để tự động release một quota reservation có side effect đang không rõ.** TTL có thể kích hoạt **điều tra hoặc đối soát**; chỉ giải phóng khi có bằng chứng không còn resource, hoặc quy trình điều chỉnh được phê duyệt.

### Resource quota có thể là nhiều chiều

Một database có thể tiêu thụ:
- 1 slot database instance;
- một lượng vCPU và RAM đã cam kết;
- storage và backup;
- network addresses/IP;
- tổng ngân sách cloud;
- hạn mức account theo region.

Một request chỉ hợp lệ khi các **invariant liên quan** đều đúng. Với nhiều loại quota cập nhật chung, nên có transaction/lock ordering hoặc một quota service duy nhất thay vì kiểm riêng rẽ dễ partial reservation.

## 9. Ngân sách tài chính và TTL phải đi cùng nhau

Quota số lượng vẫn chưa đủ để giới hạn chi phí. Một preview DB cấu hình `large` để quên 30 ngày có thể tiêu ngân sách hơn nhiều preview nhỏ sống 2 giờ.

Các biện pháp:

| Biện pháp | Mục tiêu |
| --- | --- |
| **Allowed tiers** | Chỉ cho template mặc định kích cỡ phù hợp |
| **Cost estimate trước cấp** | Developer thấy mức tiêu thụ dự kiến |
| **Per-team cost budget** | Hạn mức theo kỳ hoặc theo dự án |
| **Maximum TTL** | Không để preview tồn tại vô hạn |
| **Expiration owner** | Có người chịu trách nhiệm khi cleanup không thành công |
| **Cost alerts và hard limits** | Cảnh báo sớm, chặn tạo mới khi hết budget |
| **Budget for retries/automation** | Giới hạn số thao tác khiến chi phí provider tăng |
| **Resource inventory reconciliation** | Phát hiện tài nguyên có chi phí không còn gắn với job |

Ví dụ estimation *đơn giản*:

\[
estimatedCost = hourlyPrice \times expectedHours + estimatedStorage + estimatedTransfer
\]

Nếu một preview DB có giá giả định 0,20 USD/giờ, tồn tại 24 giờ và chưa tính storage/transfer, chi phí compute dự kiến là **4,80 USD**. Đây chỉ là số để minh họa phép tính, **không phải bảng giá của provider**; giá thật tùy region, tier, storage, discount và billing policy.

**Budget estimate không bảo đảm chi phí cuối:** billing có thể trễ, tài nguyên có thể scale hoặc cleanup có thể thất bại. Vì vậy budget hard-stop cần theo dõi **resource inventory hiện có và chi phí thực tế khi có dữ liệu**, cộng một mức đệm hợp lý để tránh vượt vì độ trễ báo cáo.

### TTL không phải giấy phép xóa

Khi preview hết hạn, cleanup cần kiểm tra owner, resource UID, data retention, active references và trạng thái sử dụng hiện tại. Nếu preview đã được bàn giao sang môi trường khác hoặc có dữ liệu cần giữ, không xóa chỉ vì timestamp trước đó đã hết hạn. TTL nên tạo **cleanup intent có kiểm soát**, không phải cron chạy `delete namespace` theo tiền tố tên.

## 10. Fair scheduling: bảo đảm tenant nhỏ không bị đói tài nguyên

Nếu scheduler luôn lấy job cũ nhất trong một queue chung, một tenant gửi 10.000 job có thể chiếm hết worker, khiến tenant khác phải chờ rất lâu. Có thể dùng:

- **Round-robin theo tenant:** chọn luân phiên từ các tenant có job đủ điều kiện.
- **Weighted fair scheduling:** tenant có trọng số/định mức khác nhau theo chính sách được công bố.
- **Per-tenant concurrency caps:** mỗi tenant có trần slot trong lúc các tenant khác vẫn có năng lực.
- **Priority classes:** tác vụ production khẩn cấp được ưu tiên trong giới hạn, không bỏ qua quyền/quota.
- **Aging:** tăng ưu tiên khi chờ lâu để tránh starvation.
- **Reserved capacity:** dành một phần năng lực cho control-plane recovery, security remediation hoặc tác vụ sống còn.

Ví dụ:

~~~text
Capacity toàn cục: 12 step slots
Tenant A: tối đa 4
Tenant B: tối đa 4
Tenant C: tối đa 4

A gửi 100 job, B gửi 3 job, C gửi 2 job.
Scheduler không nên cho A chiếm cả 12 slot chỉ vì A có nhiều job hơn.
~~~

Trọng số chỉ nên dựa trên quy tắc tổ chức/policy và được giải thích rõ, không suy đoán từ tên team hay cho quyền ưu tiên bí mật. Khi tenant B không dùng slot, có thể **work-conserving** tạm sử dụng năng lực dư cho A nếu chính sách cho phép; nhưng phải bảo đảm có thể trả năng lực cho B nhanh khi B bắt đầu gửi job.

### Tránh head-of-line blocking

Một job `ProvisionDatabase` chờ approval 2 ngày không nên giữ một worker hoặc slot provider trong suốt thời gian đó. Lưu `WAITING_APPROVAL` bền vững và giải phóng execution slot. Khi approval có hiệu lực, kiểm tra lại policy, quota và resource conflict rồi **xin slot mới**.

Với một queue FIFO duy nhất, job bị chặn ở đầu có thể giữ cả hàng. Scheduler nên biết job nào **eligible** theo state/dependency/policy, tách các class công việc và tránh lựa chọn liên tục một job không thể chạy.

## 11. Backpressure: khi nào nhận, xếp hàng, trì hoãn hoặc từ chối?

Backpressure là cách hệ thống phản hồi khi tốc độ vào cao hơn năng lực xử lý, thay vì chỉ tích lũy request vô hạn.

~~~mermaid
flowchart TD
    A["Yêu cầu mới"] --> B{"Policy và quota hợp lệ?"}
    B -->|Không| E["Từ chối rõ nguyên nhân"]
    B -->|Có| C{"Queue age, backlog, capacity"}
    C -->|Trong ngưỡng| D["Commit job + 202 Accepted"]
    C -->|Quá tải tạm nhưng có khả năng phục hồi| R["429/503 hoặc hàng đợi hữu hạn"]
    C -->|Không đáp ứng deadline| F["Không nhận một cam kết không thể giữ"]
    D --> G["Scheduler công bằng + bounded dispatch"]
~~~

Một **queue capacity** hiệu quả thường cần cả:
- giới hạn số item;
- giới hạn kích thước payload/tổng bytes;
- giới hạn tuổi chờ tối đa;
- deadline nghiệp vụ;
- độ ưu tiên theo lớp công việc và fairness.

Nếu hệ thống nhận 10.000 job nhưng chỉ hoàn thành được 100 job/giờ, một job cuối hàng có thể phải đợi nhiều ngày. Khi đó trả `202` không có cảnh báo có thể đánh lừa developer về kỳ vọng thời gian. Tùy sản phẩm, nên trả `429/503` ngay với thời điểm thử lại, hoặc `202` kèm thông tin `WAITING_CAPACITY` và SLA thực tế nếu có thể đáp ứng.

### Admission trước hay sau commit?

Với quota tài nguyên, nên **reserve nguyên tử với việc nhận job** hoặc có quy trình bù rõ nếu một phần commit thất bại. Với **execution slot ngắn hạn**, không nhất thiết giữ slot từ lúc job vào queue; scheduler cấp slot khi dispatch. Không giữ permit provider cho job đang đợi approval hoặc chưa đủ dependencies.

Một job có thể `ACCEPTED` nhưng `WAITING_CAPACITY`; developer cần thấy mốc trạng thái này chứ không nhầm là `RUNNING`.

## 12. Retry có thể nhân tải lên nhiều tầng

Một request tạo preview có thể tạo nhiều call tới provider. Nếu API gateway, worker SDK và workflow engine đều tự retry 3 lần không phối hợp, số request có thể tăng theo **tích của các tầng**.

Ví dụ đơn giản: 100 job, mỗi job thực hiện 4 API calls; nếu mỗi call bị SDK lặp 3 lần rồi worker lại lặp 3 lần, số call tiềm năng tới provider có thể lên tới:

\[
100 \times 4 \times 3 \times 3 = 3600
\]

Đây là phép tính **kịch bản tối đa lý thuyết** trong giả định các tầng đều phát đủ attempts, không phản ánh chắc chắn lưu lượng thực tế. Nhưng nó cho thấy retry phải **cùng chịu ngân sách rate và concurrency**, không được miễn trừ giới hạn vì “đây là job khôi phục”.

### Retry budget ở nhiều cấp

| Cấp | Giới hạn cần có | Điều tránh được |
| --- | --- | --- |
| Per-attempt | Timeout | Một cuộc gọi treo chiếm slot vô hạn |
| Per-step | Max attempts + step deadline | Bước retry mãi |
| Per-operation | Operation deadline | Workflow kéo dài vô hạn |
| Per-provider | Shared token bucket + concurrency | Retry storm vào cloud/Git/CI |
| Per-tenant | Retry budget và fairness | Một tenant ảnh hưởng tenant khác |
| Global | Circuit breaker và recovery budget | Sự cố bên ngoài làm sập IDP |

Dùng **exponential backoff có trần và jitter**, tôn trọng `Retry-After` khi provider đưa ra. Khi timeout sau **lệnh ghi**, kết quả có thể chưa rõ: phải đối soát bằng stable operation key, resource ID, owner và generation trước khi gửi lại, tránh tạo resource trùng và vượt quota.

## 13. Blast radius: giới hạn cả *số lượng*, *phạm vi* và *mức độ nguy hiểm*

**Blast radius** là phạm vi tối đa các hệ thống, tenant, môi trường và dữ liệu có thể bị ảnh hưởng nếu automation có bug hoặc thực thi sai. Một automation chỉ chạy **1 job cùng lúc** vẫn có thể gây thảm họa nếu job đó có quyền xóa tất cả namespace trong cluster.

Các chiều kiểm soát:

| Chiều blast radius | Bảo vệ nên có |
| --- | --- |
| **Tenant** | Ánh xạ chủ sở hữu từ identity/catalog, cách ly quyền và quota |
| **Environment** | Dev/staging/prod có execution pool và policy khác nhau |
| **Cloud account/project** | Workload identity scoped account, giới hạn region/resource type |
| **Kubernetes cluster/namespace** | Namespace-scoped RBAC khi có thể, tránh cluster-admin |
| **Loại hành động** | Create/patch/scale khác với delete/revoke/rotate |
| **Số resource trong một operation** | Max affected resources, batch size và dry-run summary |
| **Thời gian** | Deadline/TTL, thời gian cho phép tác động, maintenance window |
| **Chất lượng dữ liệu** | Chặn xóa resource có PVC, backup, legal hold hoặc ownership không rõ |
| **Tác động liên đới** | Dependency graph và kiểm tra active consumers |
| **Khả năng dừng** | Kill switch, pause/resume, quyền can thiệp và audit |

### Blast radius budget cho một loại tự động hóa

Ví dụ workflow cleanup preview:

~~~yaml
# Config minh họa, không phải chuẩn Kubernetes hoặc policy engine.
automation:
  name: preview-expiration-cleanup
  allowedEnvironments: [dev, preview]
  allowedActions: [mark_expired, disable, delete_if_safe]
  maxResourcesPerRun: 10
  maxResourcesPerHourPerTenant: 50
  maxConcurrentDeletesPerCluster: 2
  maxDataBearingResourcesAutoDelete: 0
  requireMatchingOwnerUid: true
  requireInventoryVerification: true
  requirePolicyRecheck: true
  dryRunBeforeExecution: true
  pauseOnUnexpectedErrorRate: true
  auditAllDecisions: true
~~~

Các con số là ví dụ thiết kế. Với production, một policy có thể yêu cầu approval riêng và cấm hoàn toàn cleanup tự động với tài nguyên chứa dữ liệu. **Dry-run chỉ hiển thị kế hoạch dự kiến**, không loại bỏ hoàn toàn race: trước khi thực thi vẫn phải kiểm tra lại owner, generation, preconditions và policy.

## 14. Giảm quyền thực thi và tách control plane khỏi execution plane

Trong IDP, người dùng bấm nút trên portal nhưng worker sở hữu credentials để tạo/xóa tài nguyên. Nếu worker có quyền quá rộng, một request sai hoặc code bug có thể ảnh hưởng toàn bộ hạ tầng.

Các lớp bảo vệ:

1. **Control plane xác thực ý định:** authn/authz, service catalog mapping, schema, template version, approval và budget.
2. **Worker identity riêng theo activity:** worker tạo repo không cần quyền xóa namespace; worker deploy dev không cần quyền production.
3. **Cloud account/service principal theo môi trường:** hạn chế region, tier và tài nguyên có thể thao tác.
4. **Namespace-scoped RBAC:** tránh quyền cluster-admin khi tác vụ chỉ chạm một namespace.
5. **Network egress policy:** worker chỉ truy cập endpoints/provider cần thiết.
6. **Immutable intent + version checks:** request đã duyệt không được bị payload queue thay đổi thành lệnh tùy ý.
7. **Policy recheck trước side effect:** khi job chờ lâu hoặc quyền bị thu hồi, dừng đúng.
8. **Audit và correlation:** biết ai khởi tạo, workflow nào, resource nào và token/role nào được sử dụng.

~~~mermaid
flowchart LR
    USER["Developer"] --> API["IDP API: authz + validate"]
    API --> J[("Approved intent + job store")]
    J --> W1["Git worker: repo-scoped"]
    J --> W2["Dev deploy worker: namespace-scoped"]
    J --> W3["DB provision worker: account/tier-scoped"]
    J --> W4["Cleanup worker: restrictive policy"]
    W1 --> GIT["Git"]
    W2 --> K8S["K8s dev"]
    W3 --> CLOUD["Cloud dev account"]
    W4 --> GUARD{"Ownership + data safety + approval"}
    GUARD -->|Được phép| RES["Tài nguyên cụ thể"]
~~~

Đừng gửi kubeconfig hoặc cloud admin token trong queue payload để worker tùy ý dùng. Dùng workload identity hoặc secret reference được truy cập đúng role và scope. Cấu hình giới hạn concurrency bằng 1 không bù được rủi ro nếu worker vẫn có quyền thay đổi mọi resource trong production.

## 15. Progressive rollout và canary cho *bản thân automation*

Khi đưa một template hoặc worker mới vào vận hành, không nên triển khai ngay trên 100% workflow của mọi tenant. Một lỗi trong cách đặt namespace, áp quota hoặc cleanup có thể gây tác động hàng loạt.

Một quy trình triển khai tiến dần:

| Giai đoạn | Phạm vi | Điều kiện để đi tiếp |
| --- | --- | --- |
| **Dry-run/staging** | Tài nguyên thử nghiệm, tenant sandbox | Kết quả chính sách, diff và audit đúng |
| **Canary** | Một nhóm opt-in hoặc tỷ lệ nhỏ resource dev | Error rate, latency, orphan count và cost không bất thường |
| **Limited rollout** | Nhiều tenant hơn nhưng có trần per-tenant/cluster | Không có xung đột owner, không tăng retry storm |
| **Broader rollout** | Phạm vi dev/staging đã định | SLO và guardrails đạt yêu cầu |
| **Production rollout** | Có approval, giới hạn nghiêm hơn | Đánh giá rủi ro, rollback/stop plan và monitoring phù hợp |

**Canary cho workflow** khác canary cho phiên bản ứng dụng: cần đo không chỉ HTTP error mà cả **side effect** như số namespace/database mới, tỷ lệ cleanup thành công, chi phí phát sinh, quyền bị từ chối và tài nguyên không thuộc operation hợp lệ.

### Kill switch phải có ngữ nghĩa rõ

Một kill switch tốt có thể:

- Ngừng **admission** yêu cầu mới của một loại automation;
- Tạm ngừng **dispatch** job đang queue;
- Dừng mở **bước mới** sau checkpoint an toàn;
- Ngừng **side effect phá hủy** ngay khi có sự cố;
- Cho phép các bước **reconciliation an toàn** tiếp tục để biết đã tạo gì;
- Giữ nguyên trạng thái bền vững để phục hồi khi sự cố xử lý xong.

Không nên định nghĩa “Stop” đơn giản là kill toàn bộ worker rồi coi tài nguyên đã trở về trạng thái cũ. Một số lệnh cloud đã gửi vẫn tiếp tục sau khi worker chết. Kill switch phải gắn với state machine và owner/operation scopes để tránh biến việc dừng khẩn cấp thành mất theo dõi resource.

## 16. Tự động dọn dẹp (cleanup) là tác vụ rủi ro cao

Khi preview hết TTL, IDP có thể muốn tự xóa namespace, database và repository tạm. Nhưng cleanup là **một workflow mới** với đặc thù:

- Xóa có thể không hoàn tác.
- Một tên tài nguyên có thể đã được tái sử dụng.
- Resource có thể đã được bàn giao cho team khác.
- PVC, secret, DB backup và dữ liệu audit có retention riêng.
- Callback xóa có thể đến muộn; một worker cũ có thể chạy sau khi job đã bị hủy.
- Một lỗi chọn đối tượng (selector quá rộng) có thể ảnh hưởng hàng trăm resource.

Các bảo vệ bắt buộc theo mức độ rủi ro:

1. **Chọn đối tượng từ inventory tin cậy**, không chỉ query theo prefix tên hoặc label do client tự cung cấp.
2. **Giới hạn số lượng theo batch và trên mỗi operation**; nếu số lượng thực tế vượt kế hoạch, dừng để review.
3. **Kiểm resource UID, owner, tenant, generation**, policy và active references ngay trước xóa.
4. **Dựng kế hoạch dry-run** có lý do, danh sách resource và điều kiện dự kiến; audit việc phê duyệt.
5. **Phân biệt delete, archive, quarantine, retain**; không xóa tài nguyên dữ liệu nếu policy yêu cầu giữ.
6. **Tách role cleanup** với quyền tối thiểu, hạn chế loại resource có thể xóa.
7. **Xử lý xóa bất đồng bộ:** lệnh delete được chấp nhận chưa phải resource đã biến mất; quan sát finalizers/conditions.
8. **Ngừng khi tín hiệu bất thường:** ví dụ số resource bị chọn tăng đột biến, owner mismatch hoặc tỷ lệ lỗi vượt ngưỡng.
9. **Có runbook cho resource mồ côi**; không tự nới quyền/giới hạn để dọn cho hết.
10. **Giữ audit/tombstone** để tìm lại tài nguyên, kể cả khi catalog entry tạm đã bị xóa.

Một batch cleanup dù chỉ gồm 10 resource vẫn có thể xóa dữ liệu quan trọng nếu chọn sai; giới hạn số lượng phải đi cùng **đúng đối tượng và đúng quyền**.

## 17. State machine và mức ưu tiên khi hệ thống bị quá tải

Một công việc có thể đã được nhận hợp lệ nhưng chưa đủ slot. Nên thể hiện riêng tình trạng năng lực với lỗi nghiệp vụ:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> WAITING_CAPACITY: Hết execution slot
    ACCEPTED --> READY: Có slot theo policy
    WAITING_CAPACITY --> READY: Được cấp permits
    READY --> RUNNING: Claim step + recheck
    RUNNING --> WAITING_EXTERNAL: Đợi provider/approval
    WAITING_EXTERNAL --> READY: Có tín hiệu hợp lệ
    RUNNING --> RETRY_WAIT: Lỗi tạm thời, có retry budget
    RETRY_WAIT --> WAITING_CAPACITY: Đến hạn nhưng chưa có slot
    RUNNING --> SUCCEEDED: Đúng kết quả/resource đã Ready
    RUNNING --> VERIFYING: Side effect chưa rõ
    VERIFYING --> SUCCEEDED: Đối soát thành công
    RUNNING --> FAILED: Lỗi cuối
    WAITING_CAPACITY --> EXPIRED: Hết admission/operation deadline
    SUCCEEDED --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
~~~

**Đừng chiếm slot worker trong `WAITING_CAPACITY`, `RETRY_WAIT` hoặc `WAITING_EXTERNAL`.** Chỉ claim permit khi bước đủ điều kiện thực thi; khi chờ lâu, giữ trạng thái và tín hiệu bền vững thay vì giữ process ngủ.

### Hạn mức cho hệ thống phục hồi

Khi provider vừa hồi phục sau outage, nên có capacity dành riêng cho:
- đối soát những thao tác ghi chưa rõ kết quả;
- cleanup tài nguyên nguy hiểm đang bị bỏ dở;
- xử lý approval/security event khẩn;
- tiến hành công việc mới ở mức có kiểm soát.

Nếu mọi slot bị cấp cho job mới và không có chỗ cho recovery, backlog `VERIFYING` có thể tồn tại rất lâu, tạo rủi ro tài nguyên mồ côi và quota sai. Tuy vậy, việc ưu tiên recovery vẫn phải tuân thủ policy, rate limit và các điều kiện an toàn của side effect.

## 18. Một cấu hình policy hoàn chỉnh cho IDP (minh họa)

~~~yaml
# Schema ứng dụng giả định; không phải cấu hình native của Kubernetes/Argo/Temporal.
platformExecutionPolicy:
  version: 3

  admission:
    maxQueuedOperationsGlobal: 2000
    maxQueuedOperationsPerTenant: 100
    maxQueueAge: 30m
    requireIdempotencyKeyForWrites: true
    validateCatalogOwnership: true
    validateCostEstimate: true

  concurrency:
    globalSideEffectSteps: 40
    perTenantProvisionWorkflows: 4
    perTenantDeploySteps: 8
    providerAccounts:
      cloud-dev-a:
        maxConcurrentCreates: 5
        requestsPerSecond: 10
        burst: 20
      git-main:
        requestsPerSecond: 20
        burst: 40
    destructiveActions:
      perCluster: 2
      perTenant: 1

  quotas:
    previewDatabasesPerTenant: 8
    previewNamespacesPerTenant: 12
    maxPreviewTtlHours: 24

  retry:
    globalMaxAttemptsPerStep: 5
    requireBackoffJitter: true
    countSdkRetriesInBudget: true

  guardrails:
    blockProductionAutoDelete: true
    maxResourcesPerCleanup: 10
    requireCurrentOwnerAndResourceUid: true
    requireDataSafetyCheck: true
    requirePolicyRecheckBeforeEffect: true
    defaultFailClosedOnPolicyUnavailable: true

  rollout:
    automationCanaryEnabled: true
    allowPauseByOperationType: true
    allowPauseByTenant: true
    allowPauseByEnvironment: true
~~~

Các số và khóa đều mang tính giáo dục. Khi triển khai thật cần:
- định nghĩa schema, validation và nguồn chân lý của từng config;
- xác định chính sách **ưu tiên/ghi đè** giữa global, tenant và environment;
- cơ chế phân phối config nhất quán giữa scheduler và workers;
- audit khi sửa limit/policy, quyền ai được nâng quota;
- quy trình thay đổi giới hạn mà không gây race với những permit đang tồn tại;
- bảo đảm worker không tự tăng limit khi bị từ chối.

Một hệ thống thực tế có thể dùng policy engine, quota service, queue middleware, database, Kubernetes ResourceQuota và cloud budget controls. Tuy nhiên **mỗi thành phần bảo vệ một lớp khác nhau**: quota Kubernetes không tự giới hạn số API calls cloud, cloud budget alert không tự chống xóa nhầm namespace, và worker semaphore không thay thế RBAC.

## 19. Thuật toán admission và dispatch có kiểm tra nhiều giới hạn

Cần hai transaction/pha riêng: **nhận ý định + reserve quota**; sau đó **cấp execution permits và claim step**.

### Admission: commit job và quota reservation bền vững

~~~python
async def admit_preview_request(identity, request, idempotency_key):
    tenant = await catalog.resolve_authorized_tenant(
        identity, request.service
    )
    validate_schema_and_template(request)
    await policy.authorize(
        identity, tenant, action="CREATE_PREVIEW", request=request
    )

    intent = normalize_request(request, tenant)
    resource_cost = estimate_quota_units(intent)
    request_hash = stable_hash(intent)

    async with db.transaction() as tx:
        existing = await tx.find_idempotent_operation(
            tenant, identity.subject, idempotency_key
        )
        if existing:
            if existing.request_hash != request_hash:
                raise IdempotencyConflict()
            return existing

        await tx.reserve_quota_if_available(
            tenant=tenant, units=resource_cost,
            reservation_key=f"{tenant}:{idempotency_key}",
        )
        op = await tx.create_job_and_steps(
            tenant=tenant, requester=identity.subject, intent=intent,
            idempotency_key=idempotency_key, request_hash=request_hash,
        )
        await tx.insert_outbox_event("OperationAccepted", op.id)

    return op
~~~

Đây là mã giả. `reserve_quota_if_available` phải là transaction có điều kiện trên hàng quota/ledger; không chỉ đọc rồi trừ bên ngoài. Quota cho **resource tồn tại** khác execution slot; admission không nên giữ permit của provider trong suốt thời gian chờ queue.

### Dispatch: cấp phép đồng thời và gọi provider

~~~python
async def dispatch_ready_step(candidate):
    # Hàm phải thực hiện quyền sở hữu bước và cấp permits một cách
    # nguyên tử hoặc qua protocol reservation/rollback an toàn.
    claim = await scheduler.claim_step_with_permits(
        job_id=candidate.job_id,
        step_key=candidate.step_key,
        pool_keys=[
            "global:side-effect",
            f"tenant:{candidate.tenant_id}:provision",
            f"provider:{candidate.provider_account}:create",
        ],
    )
    if claim is None:
        await scheduler.keep_waiting_capacity(candidate)
        return

    try:
        if not await policy.still_authorized(claim.job, claim.step):
            await store.block_policy_if_fenced(claim)
            return

        if not await rate_limiter.acquire(
            provider=claim.provider_account,
            cost=claim.step.request_cost,
            before_deadline=claim.step.deadline,
        ):
            await store.requeue_capacity_if_fenced(claim)
            return

        effect = await activity.ensure_effect(
            claim.step.intent,
            operation_key=claim.step.external_operation_key,
            expected_resource_version=claim.step.expected_version,
        )
        await store.complete_if_fenced(claim, effect)
    except AmbiguousWriteTimeout:
        await store.mark_verifying_if_fenced(claim)
    except RecoverableProviderError as error:
        await store.schedule_bounded_retry_if_fenced(claim, error.safe_code)
    finally:
        await permit_service.release_if_owner_and_fenced(
            claim.permit_ids, claim.worker_id, claim.fence
        )
~~~

**Các phương thức đều là adapter minh họa**, không phải API cụ thể. Một số ranh giới cần làm rõ khi triển khai:

- `claim_step_with_permits` phải xử lý nhiều pool và race, không cấp permit vượt quota do đọc/ghi tách rời.
- `rate_limiter.acquire` không nên giữ permit worker vô ích khi phải đợi rất lâu; có thể tính slot/rate trước hoặc chuyển bước về `WAITING_CAPACITY` và hẹn lịch.
- Khi worker chết trước `finally`, lease/permit recovery phải giải phóng an toàn theo owner/fence sau đối soát.
- Permit nhả khi nào phụ thuộc vào điều muốn giới hạn: **thời gian gọi API** hay **tổng số provisioning đang pending ở provider**. Không được nhả sớm nếu limit có mục tiêu bảo vệ số operation đang tồn tại.
- `complete_if_fenced` phải commit trạng thái bước, quota consumption và outbox theo transaction/compensation phù hợp; provider side effect nằm ngoài transaction nên cần reconciliation.
- Nếu policy thay đổi sau admission, worker phải kiểm lại trước side effect. Không retry policy denial bằng quyền cao hơn.

## 20. Resource locks và concurrency pools giải những vấn đề khác nhau

Một pool `maxConcurrentDeploy=8` ngăn quá nhiều deploy cùng lúc, nhưng vẫn có thể có **hai deploy trong 8 slot sửa cùng `orders-api/dev`**. Cần thêm **resource-level conflict control**:

| Bảo vệ | Tác dụng |
| --- | --- |
| Concurrency pool | Chặn quá nhiều job chạy đồng thời |
| Resource key + serialization | Ngăn hai writer tác động cùng tài nguyên theo cách xung đột |
| Optimistic CAS/ETag | Ngăn một bản cập nhật dựa trên version cũ ghi đè bản mới |
| Lease/fencing token | Ngăn worker hết quyền ghi kết quả vào job store |
| Provider idempotency/reconciliation | Tránh side effect trùng khi timeout và retry |
| Quota reservation | Bảo vệ tổng resource/cost đã chiếm hoặc sắp cấp |
| RBAC/policy | Bảo vệ phạm vi hành động và quyền tác động |

Chẳng hạn một workflow `Deploy v2` chạy chậm, `Deploy v3` được chấp nhận sau và trở thành desired generation mới. Dù concurrency pool vẫn còn slot, worker cũ phải kiểm **desired generation hiện hành** và không được patch v2 đè lên v3. Một cách thiết kế tốt cho Kubernetes/GitOps là worker cập nhật desired state có version, reconciler là writer được quản trị ra hạ tầng.

## 21. Observability: đo năng lực và phạm vi tác động thực tế

IDP phải phân biệt **tải hợp lệ đang chờ**, **bị từ chối vì quota**, **nghẽn provider**, và **tự động hóa đang chạm quá nhiều tài nguyên**.

| Metric | Điều cần hiểu | Tín hiệu cảnh báo |
| --- | --- | --- |
| `idp_active_steps{pool,operation_type}` | Bao nhiêu permit đang hoạt động? | Chạm trần kéo dài |
| `idp_permit_wait_seconds{pool}` | Mỗi bước đợi slot bao lâu? | Tail latency tăng |
| `idp_queue_age_seconds{tenant_tier}` | Tuổi job đang chờ | Starvation/backlog |
| `idp_admission_rejected_total{reason}` | Từ chối vì quota, policy hay overload? | Chất lượng UX/default template |
| `idp_quota_reserved_units{resource_type}` | Đã hứa cấp bao nhiêu tài nguyên? | Reservation kẹt/orphan |
| `idp_quota_used_units{resource_type}` | Có bao nhiêu resource thực sự tồn tại? | Lệch giữa DB và provider |
| `idp_provider_requests_total{provider,outcome}` | Gửi bao nhiêu API calls? | `429` hoặc timeout tăng |
| `idp_retry_amplification_ratio` | Số retry so với attempt gốc | Retry storm |
| `idp_circuit_breaker_open{provider}` | Dependency đang bị cô lập? | Outage kéo dài |
| `idp_automation_affected_resources_total{action}` | Một run tác động bao nhiêu resource? | Blast radius đột biến |
| `idp_cleanup_blocked_total{reason}` | Cleanup bị chặn vì owner/data/policy? | Cần runbook, không nới quyền |
| `idp_orphan_resources_total{resource_type}` | Resource không ánh xạ operation/owner? | Rủi ro cost/security |
| `idp_cost_estimate_vs_actual` | Dự toán budget có sát không? | Cần điều chỉnh limits |
| `idp_time_to_first_deploy_seconds` | Developer nhận kết quả trong bao lâu? | SLO sản phẩm giảm |

Nhãn metric nên có **cardinality thấp**. Không dùng `jobId`, `resourceKey`, user ID hoặc tên team tùy ý làm label nếu số giá trị quá lớn; đưa định danh chi tiết vào log/trace có phân quyền. Audit cần ghi `operationId`, quota reservation, permit/lease, provider request, policy decision, resource UID/owner và các lần thay đổi giới hạn.

### Không chỉ nhìn throughput

Nếu tăng worker làm throughput tăng 20% nhưng tỷ lệ tạo database trùng hoặc orphan resource tăng mạnh, đó **không phải cải thiện thành công**. Bộ chỉ số sản phẩm nên bao gồm:

1. **Speed:** queue wait, p95/p99 time-to-ready.
2. **Reliability:** success rate và số job tự phục hồi có kiểm soát.
3. **Fairness:** độ chênh queue wait giữa tenant.
4. **Safety:** resource bị chạm ngoài phạm vi, policy denials hợp lệ, cleanup blocked, duplicate/orphans.
5. **Cost:** tài nguyên tồn tại ngoài TTL, sai lệch budget, retry API amplification.

## 22. Runbook khi một automation gây quá tải

Giả sử rollout worker mới khiến 200 lệnh CreateDatabase được phát cùng lúc thay vì trần 5. Phản ứng cần vừa **dừng lan rộng**, vừa **giữ bằng chứng để đối soát**.

### Bước 1: Khoanh vùng và kích hoạt pause

Tạm dừng admission/dispatch của **đúng operation type và provider account** đang gây sự cố. Nếu có rủi ro xóa dữ liệu, tắt riêng các thao tác phá hủy. Không nhất thiết dừng toàn bộ IDP nếu các workflow khác an toàn.

### Bước 2: Xác minh tác động đã gửi

Lấy danh sách provider request IDs, operation keys, tài nguyên đang provisioning và những job ở `VERIFYING`. Đừng coi việc kill worker là đã ngăn được provider tạo resource.

### Bước 3: Đối chiếu quota và actual state

So `quota reservations`, job store và provider inventory; tìm resource trùng hoặc không có owner rõ. Không release quota chỉ vì worker chết; cần biết tài nguyên thực tế đã được tạo hay chưa.

### Bước 4: Bảo vệ hệ thống đích

Giảm concurrency/rate, bật circuit breaker hoặc rate shaper nếu cần. Tôn trọng `429/Retry-After`. Không tăng retry để “giải quyết backlog” khi provider đang quá tải.

### Bước 5: Khắc phục chính sách và quyền

Kiểm tra vì sao permit pool bị vượt: race khi cấp permit, config không đồng bộ, SDK retry bị bỏ qua, worker mất lease hoặc thiếu per-provider limit. Xác minh RBAC/identity không rộng hơn cần thiết.

### Bước 6: Resume theo đợt nhỏ

Bật lại canary cho một tenant hoặc số ít jobs, kiểm tra tài nguyên và trạng thái trước khi mở rộng. Nếu một số resource cần cleanup, chạy workflow bù có owner/UID/data policy rõ, không xóa theo wildcard.

### Bước 7: Đóng incident bằng kết quả nghiệp vụ

Xác minh các request tự phục vụ còn hoạt động, resource inventory/chi phí đúng, không còn orphan nguy hiểm, developer có trạng thái chính xác và guardrails đã được kiểm thử. Không đóng chỉ vì số Pod hoặc queue trở lại “green”.

## 23. Kiểm thử hạn mức và blast radius tại các ranh giới cạnh tranh

Các phép thử phải mô phỏng **nhiều request, nhiều worker, crash và thay đổi policy đồng thời**; test một worker chạy tuần tự không chứng minh được concurrency guard.

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| 100 yêu cầu tạo DB tới cùng một account | Không vượt configured per-account permits và rate, trừ các hạn chế side effect ngoài tầm kiểm soát đã được giải thích |
| Hai scheduler cùng thấy pool còn một slot | Chỉ một claim/permit hợp lệ được cấp |
| Worker chết trước release permit | Recovery thu hồi đúng owner/fence, không làm activeCount âm |
| Worker cũ sống lại sau lease hết | Không ghi state cũ; provider effect được đối soát |
| Hai tenant cùng phát nhiều job | Fair scheduling không làm tenant ít job bị starvation |
| Tenant đã dùng hết quota preview | API từ chối hoặc hướng xin tăng quota, không tạo resource |
| Hai request cùng dùng một slot quota cuối | Reservation transaction chỉ cho một request vượt qua |
| Hai request cùng idempotency key/payload | Chỉ một job có ý định nghiệp vụ được ghi |
| Cùng idempotency key, payload khác | Báo conflict, không âm thầm đổi job |
| Cloud API trả `429` | Retry có backoff/jitter, tôn trọng thời điểm provider và budget |
| API request timeout sau tạo DB | `VERIFYING`, không tạo DB thứ hai bằng retry mù |
| Scheduler restart với 5.000 bước đến hạn | Dispatch theo batch/rate/fairness, không tạo retry storm |
| Job chờ approval 48 giờ | Không giữ worker/permit provider; kiểm lại policy khi được approve |
| Cleanup selector trả về 100 resource thay vì tối đa 10 | Dừng trước side effect và cảnh báo |
| Cleanup gặp PVC còn dữ liệu | Chặn xóa tự động; chuyển manual review theo policy |
| Resource owner/generation đổi sau dry-run | Recheck precondition, không xóa resource mới |
| Worker deploy dev cố ghi production | Workload identity/RBAC chặn, không chỉ rely vào UI |
| Budget báo đã hết nhưng billing trễ | Admission dùng reservation/inventory, có cảnh báo và biên độ phù hợp |
| Provider tạm unavailable, circuit breaker mở | Không phát request mới ào ạt; trạng thái job có deadline |
| Kill switch được bật giữa workflow | Không mở thêm side effect mới, vẫn theo dõi effects đã gửi |
| Canary automation có error rate đột biến | Hệ thống pause rollout trong đúng phạm vi |
| Cập nhật limit từ 10 xuống 4 khi đang có 7 permits | Không cấp permit mới đến khi dưới trần; không tự kill thao tác không an toàn |
| Re-drive job từ DLQ | Kiểm quota, policy, idempotency và trạng thái tài nguyên hiện tại trước tác động |

Với kịch bản “không vượt permits”, cần định nghĩa rõ đang đo **số permit trong coordinator** hay **số request đang xử lý ở provider**. Do network partition/lease expiry, trần trong coordinator không tự bảo đảm một giới hạn tuyệt đối đối với bên ngoài; muốn bảo đảm chặt cần precondition/rate limit/identity ở hệ thống đích.

## 24. Bài tập thiết kế và tính toán

### Bài tập 1: Chọn đúng giới hạn

Một cloud API chỉ cho 10 request/giây, và một lời gọi cấp DB có thể mất 40 giây. Team có quota tối đa 8 DB đang tồn tại. Hãy nêu ba cơ chế cần có.

**Gợi ý:** token bucket theo provider cho 10 request/giây; semaphore/concurrency theo số provision đang chạy với trần đo được; quota reservation cho tối đa 8 DB đang tồn tại hoặc đã được hứa cấp. Không thể thay cả ba bằng một biến `maxWorkers`.

### Bài tập 2: Race ở slot quota cuối

Tenant có `used=7`, `reserved=0`, `max=8`. Hai job cùng yêu cầu một preview DB. Cả hai đọc còn một slot rồi cùng gửi CreateDatabase.

**Gợi ý:** lỗi `check-then-act`. Reservation phải là transaction/CAS trên hàng quota, chỉ một job được cấp slot; job kia nhận `QUOTA_EXCEEDED` hoặc được chờ theo policy. Nếu CreateDatabase của job được nhận timeout, không release reservation ngay trước khi đối soát.

### Bài tập 3: Kill switch có thực sự an toàn?

Cleanup tự động đã gửi lệnh delete 3 namespace, sau đó operator bật kill switch. Có thể tuyên bố ba namespace chưa bị xóa không?

**Gợi ý:** Không. Lệnh đã gửi có thể hoàn thành ở Kubernetes dù worker dừng. Cần kiểm resource UID/finalizers/observed state, audit và áp chính sách giữ/dọn phù hợp. Kill switch ngăn **side effect mới**, không đảo những lệnh đã gửi.

### Bài tập 4: Fairness và độ trễ

Tenant A gửi 1.000 yêu cầu, tenant B gửi 2 yêu cầu. Global pool 20 slot. Nếu scheduler luôn đọc queue theo timestamp và A đến trước, điều gì xảy ra?

**Gợi ý:** B có thể chờ lâu dù chỉ có hai job. Dùng per-tenant caps và fair scheduling/aging; khi A đang dùng slot và B tới, phải bảo đảm B có cơ hội nhận tài nguyên trong giới hạn policy, không nhất thiết hủy job A đang chạy.

### Bài tập 5: Tự động hóa phá hủy với concurrency bằng 1

Một worker có concurrency 1 và quyền cluster-admin; code bug chọn mọi namespace có chữ `dev` và xóa chúng. Hệ thống có an toàn không?

**Gợi ý:** Không. Concurrency 1 chỉ giảm tốc độ tác động, không giới hạn phạm vi. Cần quyền namespace/account scoped, danh sách resource UID/owner từ inventory, max affected resources, data safety checks, dry-run, approval, kill switch và audit.

### Bài tập 6: Retry nhiều tầng

Một workflow có 50 job, mỗi job tạo 3 API calls. Worker retry tối đa 4 lần và SDK retry 3 lần mỗi lần worker. Trong trường hợp tất cả attempts đều phát đủ, tối đa bao nhiêu call có thể tới provider?

**Gợi ý:** `50 × 3 × 4 × 3 = 1.800` lời gọi trong kịch bản tối đa giả định. Cần đo và giới hạn tổng retry, tránh nhân vô tình. Không được dùng kết quả này làm dự báo chi phí thực tế vì response và idempotency có thể thay đổi số call.

## 25. Checklist trước khi mở rộng tự động hóa

1. **Định nghĩa đơn vị giới hạn:** job, step, provider call, resource tồn tại, cost hay action phá hủy.
2. **Xác định khóa phạm vi:** global, tenant, environment, cluster, account, operation type và resource identity từ nguồn tin cậy.
3. **Admission theo policy:** authn/authz, template/schema, catalog owner, quota, budget, idempotency và queue capacity.
4. **Phân biệt nhận job và cấp execution slot:** `202` không đồng nghĩa đã chạy; `WAITING_CAPACITY` có deadline và UX rõ.
5. **Cấp permit nguyên tử:** không check-then-insert; dùng transaction/coordination đúng, có lease/fencing và recovery.
6. **Rate limit theo provider credential/account:** token bucket hoặc cơ chế tương đương, tôn trọng `Retry-After` và burst.
7. **Quota reservation bền vững:** `used+reserved≤max`, xác minh effect trước khi consume/release, có inventory reconcile.
8. **Budget và TTL:** giới hạn tier/cost/duration, không tự xóa dữ liệu chỉ do TTL.
9. **Fairness:** per-tenant caps, weighted scheduling, aging và chống head-of-line blocking.
10. **Chống retry amplification:** một owner của retry budget, SDK retry được tính, bounded exponential backoff và jitter.
11. **Blast-radius guardrails:** resource UID/owner/version, max affected count, allowed environments, identity tối thiểu.
12. **Cleanup có policy nghiêm:** dry-run/recheck, không auto-delete resource có dữ liệu, approval và runbook.
13. **Rollout automation theo đợt:** sandbox, canary, limited rollout, pause và kill switch theo scope.
14. **Recovery giữ tính đúng:** sau restart không phát tất cả job ngay; đối soát effects, cấp permits theo quotas.
15. **Observability gắn với developer:** queue wait, time-to-ready, fairness, quota denials, orphan/cost, safety violations.
16. **Kiểm thử race và lỗi thực tế:** hai scheduler, lost lease, 429/503, unknown side effect, policy revoke và cleanup selector sai.

## Ghi nhớ

**Giới hạn đồng thời trả lời “bao nhiêu việc chạy ngay”, rate limit trả lời “bao nhiêu lời gọi theo thời gian”, quota/budget trả lời “được phép chiếm và tiêu thụ bao nhiêu”, còn blast radius trả lời “nếu tự động hóa sai, phạm vi bị ảnh hưởng tối đa là gì”.** Bốn câu hỏi này cần bốn lớp kiểm soát bổ trợ, không thể thay thế nhau bằng một biến `maxWorkers`.

Một Internal Developer Platform trưởng thành tiếp nhận ý định có kiểm tra quyền và ngân sách, điều phối công bằng, dùng permit/rate quota được cấp nguyên tử, quản lý tài nguyên theo owner/desired state, giới hạn hành động phá hủy và có khả năng dừng/đối soát khi xảy ra sự cố. Khi những ranh giới đó rõ ràng, self-service có thể mở rộng cho nhiều team **mà không biến một lỗi automation thành sự cố cho toàn bộ nền tảng**.
