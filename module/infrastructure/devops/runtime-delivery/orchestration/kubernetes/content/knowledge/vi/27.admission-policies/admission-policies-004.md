# FailurePolicy, timeout và rủi ro làm gián đoạn thao tác cụm

Kubernetes API server là điểm tiếp nhận các yêu cầu tạo, sửa và xóa tài nguyên. Ngoài xác thực danh tính và kiểm tra RBAC, API server có thể gọi **admission controller** để áp dụng chính sách bảo mật, chuẩn hóa metadata, kiểm tra image, kiểm soát quota hoặc chặn manifest không phù hợp trước khi ghi thay đổi. Một chính sách admission thiết kế đúng giúp bảo vệ cụm; một webhook bị lỗi nhưng đặt phạm vi quá rộng lại có thể khiến **nhiều thao tác hợp lệ không thể thực hiện**.

Hãy tưởng tượng một validating webhook kiểm tra Pod trước khi được tạo. Webhook chạy dưới dạng Service trong cluster. Nếu Service bị mất endpoint, TLS certificate hết hạn, backend xử lý chậm hoặc mạng từ API server tới Service bị chặn, API server sẽ không nhận được câu trả lời hợp lệ kịp thời. Khi đó, trường **`failurePolicy`** quyết định có **từ chối yêu cầu vì lỗi gọi webhook** hay **cho yêu cầu tiếp tục qua các bước còn lại**; trường **`timeoutSeconds`** giới hạn thời gian chờ một lời gọi webhook. Chúng tạo ra đánh đổi giữa **an toàn chính sách** và **tính sẵn sàng vận hành**.

Trong chương **Admission và chính sách** thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, nội dung này kết nối với mục tiêu nắm Kubernetes từ Pod, Deployment, Service đến networking, storage, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và **vận hành an toàn**. Một quyết định `Fail`/`Ignore` không chỉ là cú pháp YAML: nó có thể ảnh hưởng Deployment rollout, controller reconciliation, Job, HPA, thao tác xử lý sự cố và khả năng phục hồi của toàn hệ thống.

**Sau bài học, bạn có thể:**

1. Phân biệt **authentication, authorization, admission** và những lỗi xuất hiện trước/sau admission.
2. Giải thích mutating/validating admission webhook, hành vi gọi backend, giới hạn độ trễ và hậu quả khi backend không sẵn sàng.
3. Phân biệt `failurePolicy: Fail` với `failurePolicy: Ignore`; hiểu rõ `Ignore` **không cho qua** một webhook đang hoạt động và chủ động trả `allowed: false`.
4. Diễn giải `timeoutSeconds` (mặc định và khoảng hợp lệ), sự khác biệt với timeout của `kubectl` và request deadline.
5. Đánh giá tác động khi webhook match Pod, Deployment, Node, Namespace, Lease, custom resources hoặc scale subresource.
6. Nhận diện các nguyên nhân lỗi webhook: TLS/CA, Service/EndpointSlice, DNS, node, NetworkPolicy, quá tải, upgrade và deadlock.
7. Thiết kế HA, rollout, rollback, selectors, policy staging, observability và break-glass mà không vô hiệu hóa bảo vệ ngoài phạm vi.
8. So sánh `failurePolicy` của webhook với `ValidatingAdmissionPolicy` dùng CEL không gọi dịch vụ ngoài.
9. Thực hành kiểm tra **read-only** cấu hình webhook và gửi một request **server-side dry-run lành tính** trong namespace sandbox; không cố tình làm hỏng webhook hoặc API server.
10. Có runbook chẩn đoán, checklist production và câu hỏi kiểm tra để review các thay đổi admission.

## 1. Admission nằm ở đâu trong đường xử lý API?

```mermaid
flowchart TD
    CLIENT["kubectl / GitOps / controller / ứng dụng"] --> TLS["API server: HTTPS & authentication"]
    TLS --> RBAC{"Authorization cho request?"}
    RBAC -- "Không" --> FORB["403 Forbidden do quyền"]
    RBAC -- "Có" --> MUT["Mutating admission: built-in + webhook"]
    MUT --> VAL["Validation: validating admission, schema/policy"]
    VAL --> STORE["Thực thi và lưu resource khi hợp lệ"]
    MUT -. "Webhook lỗi, timeout" .-> POLICY["failurePolicy: Fail hay Ignore?"]
    VAL -. "Webhook lỗi, timeout" .-> POLICY
    POLICY -- "Fail" --> ERROR["Request thất bại"]
    POLICY -- "Ignore" --> NEXT["Bỏ qua lời gọi webhook lỗi và tiếp tục các kiểm tra khác"]
```

Sơ đồ là mô hình **khái niệm**, không phải đặc tả chính xác mọi bước nội bộ của API server. Kubernetes có nhiều admission plugin, cơ chế validation và đường xử lý theo loại request. Điểm cần nhớ: **admission diễn ra sau authorization**, kiểm tra nội dung yêu cầu và có thể từ chối một thao tác dù danh tính đã có quyền RBAC tương ứng.

### 1.1. Ba lớp kiểm soát không thay thế nhau

| Lớp | Câu hỏi | Ví dụ thất bại |
| --- | --- | --- |
| Authentication | Client là ai? Credential có hợp lệ? | Token không hợp lệ/hết hạn, lỗi xác thực |
| Authorization | Danh tính có được thực hiện verb trên resource không? | Không được `create pods` trong namespace |
| Admission | Với thao tác đã có quyền, object/request có đạt policy không? | Pod dùng image không được duyệt, thiếu label bắt buộc, xin privileged |

Một lệnh `kubectl auth can-i create pods -n team-a` trả `yes` **không bảo đảm** `kubectl apply` Pod được chấp nhận. Admission có thể từ chối vì cấu hình Pod; quota/schema còn có thể làm request thất bại sau những kiểm tra khác.

### 1.2. Webhook không phải controller chạy nền

**Admission webhook** là một điểm đồng bộ trong đường xử lý yêu cầu API. API server gọi webhook qua HTTPS và chờ **AdmissionReview response** khi request khớp rules/selector.

**Controller** lại thường quan sát trạng thái đã được lưu rồi reconcile bất đồng bộ. Ví dụ Deployment controller có thể chấp nhận Deployment object rồi cố tạo Pod; nếu admission webhook chặn Pod CREATE, Deployment vẫn tồn tại nhưng không có Pod mới. Controller có thể retry và ghi Events.

**Hệ quả vận hành:** webhook chậm hoặc không đáp ứng làm **request tới API server chậm/thất bại**; nó không chỉ khiến một báo cáo policy xuất hiện muộn.

### 1.3. Mutating và validating webhook

| Loại | Có thể làm gì? | Rủi ro khi lỗi |
| --- | --- | --- |
| `MutatingWebhookConfiguration` | Trả JSONPatch để thay đổi object khi admission; có thể được gọi lại theo chính sách | Object không được thêm default/injection; hoặc request fail vì gọi webhook lỗi |
| `ValidatingWebhookConfiguration` | Trả kết quả cho phép/từ chối dựa trên yêu cầu; không thay đổi object | Policy bị bỏ qua nếu fail-open, hoặc thao tác API bị chặn nếu fail-closed |

Webhook có thể phục vụ policy bảo mật, inject sidecar, set default fields hoặc kiểm tra invariants. Nếu một **mutating webhook** được dùng để bổ sung một thuộc tính mà workload **bắt buộc phải có để an toàn**, `failurePolicy: Ignore` có thể để object đi tiếp **thiếu thuộc tính đó** khi webhook lỗi. Để tránh phụ thuộc một mutation duy nhất, cân nhắc validation độc lập, manifest GitOps tự khai báo giá trị bắt buộc và hardening tại admission có khả năng sẵn sàng cao.

## 2. AdmissionReview: ba kết quả phải phân biệt

Một webhook được gọi với dữ liệu `AdmissionReview` gồm operation, resource, namespace, object (khi áp dụng), userInfo, dryRun và thông tin request. Backend phản hồi bằng một AdmissionReview tương ứng.

### 2.1. Webhook hoạt động và trả `allowed: true`

```yaml
# Ví dụ minh họa phần response, không phải object Kubernetes để apply.
apiVersion: admission.k8s.io/v1
kind: AdmissionReview
response:
  uid: "request-uid-from-api-server"
  allowed: true
```

API server có thể tiếp tục xử lý. **Allowed ở webhook này không bảo đảm** mọi admission webhook khác hoặc validation khác đều cho phép.

### 2.2. Webhook hoạt động và chủ động trả `allowed: false`

```yaml
apiVersion: admission.k8s.io/v1
kind: AdmissionReview
response:
  uid: "request-uid-from-api-server"
  allowed: false
  status:
    message: "Image không nằm trong danh sách đã duyệt"
```

Đây là **quyết định từ chối hợp lệ của webhook**. Ngay cả khi webhook cấu hình **`failurePolicy: Ignore`**, API server **không** bỏ qua một câu trả lời `allowed: false` hợp lệ để cho workload đi tiếp.

**Quy tắc trung tâm:** `failurePolicy` xử lý **lỗi gọi/đánh giá webhook**, không phải “mức độ ưu tiên” của một quyết định deny được gửi thành công.

### 2.3. Webhook không cung cấp được response hợp lệ

Ví dụ:

```text
API server → gọi HTTPS Service webhook
   ├─ Service không có endpoint / connection refused
   ├─ TLS verification error / CA bundle sai
   ├─ Webhook trả 5xx hoặc response không hợp lệ
   ├─ Backend mất quá lâu, vượt timeout
   └─ Lỗi đường truyền, DNS, routing, node/network
```

Khi request match webhook và API server **không nhận được response hợp lệ**, `failurePolicy` quyết định:

- `Fail`: request bị từ chối/thất bại.
- `Ignore`: **bỏ qua lời gọi webhook bị lỗi** và tiếp tục đường xử lý; những chính sách khác vẫn được xét.

Thông báo lỗi cụ thể có thể là `InternalError`, `Timeout`, thông báo gọi webhook thất bại hoặc mã lỗi khác tùy thời điểm và phiên bản. Không suy diễn chỉ từ một HTTP code; cần đọc message có tên webhook và nguyên nhân.

### 2.4. Bảng so sánh không thể nhầm

| Tình trạng webhook | `failurePolicy: Fail` | `failurePolicy: Ignore` |
| --- | --- | --- |
| Response hợp lệ `allowed: true` | Cho request tiếp tục | Cho request tiếp tục |
| Response hợp lệ `allowed: false` | **Từ chối** | **Từ chối** |
| Service không truy cập được | **Thất bại/từ chối request** | Bỏ qua webhook lỗi; request có thể tiếp tục |
| TLS/CA lỗi | **Thất bại/từ chối request** | Bỏ qua webhook lỗi |
| Timeout trước khi có response | **Thất bại/từ chối request** | Bỏ qua webhook lỗi |
| Backend trả response không hợp lệ | Thường là lỗi gọi/giải mã admission, chịu failure policy | Thường bỏ qua webhook lỗi theo policy |
| Webhook không match resource/operation/selector | Không gọi webhook này | Không gọi webhook này |
| Webhook match nhưng policy nội bộ muốn deny | **Từ chối nếu trả allowed:false hợp lệ** | **Vẫn từ chối** |

Một request đi tiếp sau fail-open vẫn có thể bị chặn bởi **Pod Security Admission, ResourceQuota, một webhook khác, CEL policy, validation hoặc các bước API khác**. Vì vậy `Ignore` không phải “bỏ qua toàn bộ admission”.

## 3. `failurePolicy: Fail` — bảo toàn chính sách, tăng phụ thuộc availability

Với webhook bảo vệ bắt buộc, `Fail` thường phù hợp vì nếu không đánh giá được policy thì **không cho yêu cầu thoát khỏi kiểm soát đó**.

### 3.1. Khi nào nên ưu tiên `Fail`?

- Webhook kiểm tra một yêu cầu bảo mật **bắt buộc** mà cluster chưa có lớp thay thế.
- Quy định dữ liệu/compliance yêu cầu **không tạo object khi không xác minh được điều kiện**.
- Admission kiểm tra ServiceAccount/image/hostPath hoặc chính sách tenant có hậu quả lớn nếu bị bỏ qua.
- Đội vận hành có thể bảo đảm **backend webhook HA, timeout phù hợp, metrics, on-call và rollback**.

Tuy nhiên **Fail không tự biến chính sách thành an toàn**. Nếu webhook match toàn bộ Pod trên cluster mà backend chỉ có một replica, khi Pod đó bị xóa, webhook có thể chặn **tạo Pod thay thế cho chính nó**.

### 3.2. Fail-closed có thể thành điểm hỏng toàn cụm

```mermaid
flowchart LR
    P["Validating webhook match CREATE pods, failurePolicy=Fail"] --> SVC["Webhook Service"]
    SVC -->|"Không có Ready endpoints"| ERR["Call failed / timeout"]
    ERR --> DENY["API server từ chối CREATE Pod"]
    DENY --> CTRL["Deployment / Job / DaemonSet không tạo Pod được"]
    CTRL --> REC["Rollout, recovery, workload scaling bị ảnh hưởng"]
```

Tác động thực tế phụ thuộc **rules/operations/selectors**, không mặc định mọi request trên cluster đều bị chặn. Nếu webhook chỉ match `CREATE pods` trong namespace ứng dụng, việc đọc Pod có thể vẫn hoạt động; nhưng rollout hoặc Job mới trong các namespace khớp có thể ngừng.

### 3.3. Nếu webhook chính nó không thể được tạo lại

Vòng phụ thuộc nguy hiểm:

```text
Webhook Service mất mọi Pod Ready
             ↓
HPA/Deployment cố tạo Pod webhook mới
             ↓
Webhook lại match chính Pod mới + failurePolicy Fail
             ↓
API server gọi Service đã hỏng
             ↓
CREATE Pod webhook bị từ chối
             ↓
Webhook không thể tự phục hồi
```

Phòng ngừa bằng cách **thu hẹp phạm vi match**, thiết kế quy tắc tránh tự chặn quá trình hồi phục, tăng tính sẵn sàng của backend và quy trình break-glass có kiểm soát. Không được biến việc “loại trừ namespace webhook” thành ngoại lệ cho toàn bộ tenant nếu RBAC cho phép tenant chuyển workload vào đó.

### 3.4. `Fail` có mặc định không?

Trong cấu hình admission webhook hiện đại, `webhooks[].failurePolicy` có giá trị `Fail` hoặc `Ignore` và **mặc định là `Fail`** khi field được bỏ qua theo API semantics. Do defaulting và phiên bản, cách tốt nhất là **khai báo tường minh trong manifest production và đọc lại object đã được API server lưu**.

Nếu webhook có phạm vi rộng mà trường `failurePolicy` bị bỏ vì developer nghĩ “mặc định bỏ qua khi lỗi”, đó là lỗi thiết kế có thể làm gián đoạn API.

## 4. `failurePolicy: Ignore` — ưu tiên availability, chấp nhận rủi ro bỏ kiểm tra

`Ignore` hữu ích khi webhook có tính chất **best-effort** hoặc thời gian gián đoạn webhook phải **không chặn hoạt động cốt lõi** của cluster.

### 4.1. Các trường hợp có thể cân nhắc

- Webhook chỉ ghi nhận thông tin bổ sung hoặc cung cấp chức năng không thiết yếu.
- Validation có lớp enforce độc lập khác đáng tin cậy, như admission built-in, policy CEL hoặc kiểm tra nguồn triển khai.
- Giai đoạn rollout thử nghiệm đang **thu thập cảnh báo** trước khi chặn request.
- Tính sẵn sàng của thao tác API cao hơn lợi ích bảo mật của một kiểm tra không mang tính bắt buộc.

Đây là **quyết định về rủi ro**, không phải mặc định “webhook nào cũng để Ignore để không gây outage”.

### 4.2. Ví dụ fail-open làm suy giảm an ninh

Giả sử webhook bắt buộc xác minh image đã được ký:

```text
CREATE Deployment / Pod
   ↓
Webhook kiểm tra chữ ký image (failurePolicy Ignore)
   ↓
Webhook mất kết nối 2 phút
   ↓
Các request match có thể đi tiếp mà không qua kiểm tra chữ ký
```

Nếu **không còn cơ chế enforce độc lập**, workload có thể được tạo trong thời gian kiểm tra bị bỏ qua. Audit sẽ cần xác định object nào được chấp nhận khi webhook không khỏe và có phải đánh giá/quarantine lại không.

### 4.3. `Ignore` không đồng nghĩa bỏ qua namespace selector

Webhook chỉ được gọi khi request **match**. Hai quyết định độc lập:

1. **Phạm vi:** rules, namespaceSelector, objectSelector, matchConditions, matchPolicy.
2. **Khi lời gọi thất bại:** failurePolicy Fail hay Ignore.

Không sửa `failurePolicy` để giải quyết một lỗi policy deny hợp lệ. Nếu webhook hoạt động và trả `allowed:false`, cần sửa manifest hoặc policy, chứ không phải đổi `Fail` sang `Ignore` rồi kỳ vọng request được phép.

### 4.4. FailurePolicy phải gắn với hậu quả bỏ kiểm tra

Một cách hỏi:

> Nếu webhook không hoạt động trong một khoảng thời gian, **loại object nào có thể được tạo/sửa/xóa mà không được kiểm tra**? Hệ quả có thể phục hồi bằng audit/scan hay không?

Nếu câu trả lời là “người dùng có thể tạo privileged Pod hoặc gắn dữ liệu nhạy cảm ngoài phạm vi cho phép”, fail-open không phù hợp trừ khi có kiểm soát khác bảo đảm mục tiêu an toàn.

## 5. `timeoutSeconds` — giới hạn thời gian chờ một webhook

`timeoutSeconds` thuộc từng webhook trong `MutatingWebhookConfiguration` hoặc `ValidatingWebhookConfiguration`:

```yaml
# Mảnh webhooks[] — KHÔNG phải manifest độc lập.
- name: validate-images.policy.example.com
  failurePolicy: Fail
  timeoutSeconds: 3
```

API admission webhook chuẩn cho phép `timeoutSeconds` trong khoảng **1 đến 30 giây**; giá trị mặc định thông thường là **10 giây**. Nó đặt giới hạn thời gian chờ **một lời gọi webhook**, không phải một chu kỳ reconcile của Deployment hay thời gian tồn tại Pod.

### 5.1. Timeout được đo cho lời gọi nào?

```text
kubectl apply → API server → webhook HTTPS call
                             │
                             ├── DNS/Service/routing
                             ├── TLS handshake
                             ├── AdmissionReview handler
                             └── Response
                           timeoutSeconds
```

Nếu webhook không trả kết quả kịp trong deadline hiệu lực, API server xử lý theo `failurePolicy`. Request-level deadline của API server/client có thể khiến yêu cầu kết thúc sớm hơn; vì vậy **không thể xem timeoutSeconds như cam kết request chắc chắn chờ chính xác N giây**.

### 5.2. Thời gian timeout và thời gian request khác nhau

| Thời gian | Đối tượng | Ý nghĩa |
| --- | --- | --- |
| `webhooks[].timeoutSeconds` | Một lời gọi admission webhook | Giới hạn chờ webhook |
| Timeout HTTP client của `kubectl`/SDK | Toàn hoặc một phần request từ client | Client có thể ngừng chờ trước khi server xong |
| HPA/controller sync period | Controller reconcile theo chu kỳ | Không phải admission timeout |
| Readiness/startup probe timeout | Kiểm tra sức khỏe container | Không trực tiếp là admission timeout |
| Network ingress/load balancer timeout | Đường mạng API → backend | Có thể gây lỗi kết nối độc lập |

Thay `kubectl --request-timeout` **không sửa** một webhook đã bị hỏng hoặc TLS sai. Tăng `timeoutSeconds` cũng **không sửa** chứng chỉ hết hạn và có thể làm request thất bại **chậm hơn**.

### 5.3. Nhiều webhook có thể cộng độ trễ

Mutating admission webhooks có thể được gọi theo chuỗi hoặc được **reinvoked** tùy cấu hình; validating webhook có thể được thực thi theo cơ chế song song của API server. Vì vậy độ trễ tổng:

- Không chỉ phụ thuộc **một** webhook.
- Không thể lấy số webhook nhân timeout như một công thức chính xác cho mọi request.
- Có thể bị ảnh hưởng bởi network, latency backend, load, ordering, reinvocation và request deadlines.

Ví dụ giản lược, nếu **ba bước webhook tuần tự** mỗi bước gần 2 giây thì tổng thời gian chờ riêng các bước đó đã gần 6 giây, **chưa** tính API validation/storage. Nếu các validating webhook được xử lý song song, ảnh hưởng có thể gần với đường xử lý chậm nhất hơn là cộng đơn giản.

### 5.4. Timeout quá ngắn và quá dài đều có hại

| Thiết lập | Lợi ích | Rủi ro |
| --- | --- | --- |
| Rất ngắn (ví dụ 1 giây) | Fail nhanh khi backend chết | False timeout khi cold start, network jitter, tải cao |
| Vừa phải, đo bằng số liệu | Giảm tail latency và thời gian chờ khi lỗi | Cần capacity planning, retry/backpressure và SLO |
| Rất dài (gần 30 giây) | Chịu được backend chậm hơn | API request treo lâu hơn; nhiều in-flight requests, có thể gây nghẽn khi xảy ra sự cố |

Không có một giá trị “đúng cho mọi webhook”. Với webhook chỉ làm kiểm tra nội bộ đơn giản, cần đo p99 của handler và network trước khi chọn 2–5 giây. Với backend dùng external API chậm, nên **không đặt external HTTP call dài vào đường admission đồng bộ** nếu có thể thay bằng cache, snapshot policy, background reconciliation hoặc một cơ chế bất đồng bộ phù hợp.

### 5.5. Timeout không phải retry strategy

Admission webhook **không phải queue worker**; không được giả định API server sẽ tự retry liên tục cho đến khi external service phục hồi. Client/controller có thể retry **request API**, kéo theo admission chạy lại, nhưng đây là hành vi ở cấp gọi lại và cần thiết kế idempotency.

Một webhook làm side effect khi nhận request, rồi timeout trước khi trả response, có thể gây **side effect bị lặp** nếu client retry. Vì vậy webhook admission nên có handler ngắn, **không tạo side effect ngoài phạm vi cho phép** và sử dụng đúng `sideEffects`/dry-run semantics.

## 6. Rủi ro gián đoạn tùy phạm vi webhook match

Không phải webhook lỗi nào cũng gây outage toàn cluster. Tác động là tích của:

```text
Tác động ≈ Phạm vi request match
        × Độ phụ thuộc của operation vào webhook
        × failurePolicy / timeout / tần suất lỗi
        × Khả năng khôi phục của controllers và hạ tầng
```

Đây là **mô hình định tính**, không phải công thức tính xác suất downtime.

### 6.1. Bảng tác động theo operation/resource

| Webhook match | Khi fail-closed và backend lỗi, có thể ảnh hưởng | Cần lưu ý |
| --- | --- | --- |
| `CREATE pods` | Deployment/ReplicaSet/Job/DaemonSet tạo Pod mới; workload recovery | Object controller có thể tồn tại nhưng không tạo được Pod |
| `UPDATE pods` | Một số cập nhật Pod spec/metadata được phép | Không tự suy ra mọi cập nhật status cũng match; xét subresources |
| `CREATE deployments` | Phát hành workload mới | Pod trực tiếp có thể không bị chặn nếu rule chỉ match deployments |
| `UPDATE deployments` | Sửa image/Pod template/metadata, rollout | Tác động HPA scale tùy webhook match `deployments/scale` hay không |
| `CREATE/UPDATE jobs` | Tạo/sửa Job theo các trường cho phép | Job controller và CronJob có thể bị ảnh hưởng gián tiếp |
| `CREATE/UPDATE namespaces` | Namespace mới hoặc cập nhật labels/policy | Có thể ảnh hưởng onboarding và emergency setup |
| `DELETE namespaces` | Quy trình dọn namespace | Có thể chặn thao tác xóa khi rule match DELETE |
| `CREATE/UPDATE leases.coordination.k8s.io` | Một số leader election/coordination | Không chặn Lease nếu webhook không match resource/operation đó |
| `CREATE/UPDATE nodes` hoặc node-related resource | Chức năng quản trị node tùy request | Blast radius lớn; cần xem authorizers và admission filters |
| `CREATE/UPDATE customresources` | Operator reconciliation và ứng dụng phụ thuộc CRD | Có thể tạo vòng phụ thuộc với chính operator |
| `*/ *` wildcard rộng | Nhiều tài nguyên và request khác nhau | Cực kỳ khó dự báo khi webhook lỗi |

Một rule `resources: ["pods"]` thường **không tự match `pods/status`** nếu không liệt kê subresource tương ứng. Tương tự, HPA có thể gửi request tới `deployments/scale`, nên phải đọc **đúng rules và operations** trước khi tuyên bố webhook làm HPA ngừng hoạt động.

### 6.2. Tác động gián tiếp lớn hơn số request bị chặn

Ví dụ webhook chỉ match `CREATE pods`:

```text
Deployment đang có 6 Pod
       ↓
Node A mất, 2 Pod cần tạo lại
       ↓
ReplicaSet controller gửi CREATE Pod
       ↓
Fail-closed webhook timeout
       ↓
Hai Pod thay thế không được tạo
       ↓
Ready replicas giảm, Service có ít endpoint
       ↓
Latency/5xx có thể tăng mặc dù Pod còn lại vẫn hoạt động
```

Webhooks nằm trong **control-plane write path**, nên lỗi có thể kéo dài khả năng phục hồi sự cố node hoặc rollout đã xảy ra trước đó. Sự cố admission không nhất thiết làm các Pod đang chạy lập tức dừng, nhưng nó có thể ngăn Kubernetes đạt **trạng thái mong muốn**.

### 6.3. Webhook có thể chặn cả đường rollback

Khi một Deployment rollout bản lỗi, bạn dự định dùng `kubectl rollout undo`. Nếu webhook match các request UPDATE/PATCH cần thiết và đang fail-closed, rollback có thể **cũng bị chặn**. Nếu webhook chỉ match CREATE Pod, controller có thể nhận thay đổi ReplicaSet nhưng vẫn không tạo Pod mới được.

Do đó phương án rollback phải tính **khả năng admission backend còn hoạt động**; không chỉ dựa vào lệnh hoàn tác image.

## 7. Thiết kế phạm vi: rules, selectors và matchConditions

Một webhook chỉ có tác động nếu request **nằm trong phạm vi match** theo cấu hình và logic API server.

### 7.1. Những trường đáng review

| Trường | Tác dụng | Rủi ro sai cấu hình |
| --- | --- | --- |
| `rules[].operations` | `CREATE`, `UPDATE`, `DELETE`, `CONNECT` hoặc `*` | Match cả thao tác không cần policy |
| `rules[].apiGroups` | API group cần kiểm tra | Wildcard có thể bao trùm CRD/operator |
| `rules[].apiVersions` | API versions tương ứng | Version và `matchPolicy` ảnh hưởng tương thích |
| `rules[].resources` | Resource/subresource | `*` có thể bao gồm nhiều resource ngoài dự kiến; subresource cần xét riêng |
| `rules[].scope` | `Namespaced`, `Cluster` hoặc `*` | Vô tình áp vào resource cấp cluster |
| `namespaceSelector` | Lọc theo nhãn namespace trong các trường hợp được hỗ trợ | Namespace labels do user chỉnh được có thể mở đường né policy |
| `objectSelector` | Lọc theo nhãn object cũ/mới theo semantics webhook | Workload owner có thể tự thay label để thoát kiểm tra |
| `matchConditions` | Điều kiện CEL trên request/object/oldObject, nếu được hỗ trợ | Điều kiện sai có thể bỏ qua request quan trọng hoặc gây lỗi evaluation |
| `matchPolicy` | `Exact` hoặc `Equivalent` | Các API version tương đương có thể match khác mong đợi |
| `failurePolicy` | Fail hay Ignore khi lỗi gọi | Đánh đổi security với availability |
| `timeoutSeconds` | Giới hạn chờ webhook | Request chậm hoặc timeout quá sớm |
| `reinvocationPolicy` (mutating) | Có thể gọi lại webhook khi cần | Handler phải idempotent, không tạo side effect |
| `sideEffects` | Khai báo side effect và khả năng dry-run | Dry-run có thể bị từ chối nếu khai báo không phù hợp |

Đối với resource cluster-scoped **khác Namespace**, `namespaceSelector` không nên được xem là bộ lọc đáng tin cậy giống namespaced resources. Hãy đọc semantics cụ thể của Kubernetes và đặt `scope`/rules đúng.

### 7.2. `namespaceSelector` giúp giảm blast radius nhưng không phải security boundary tuyệt đối

Ví dụ policy chỉ kiểm tra namespace được gắn label:

```yaml
# Mảnh webhooks[] minh họa, không apply.
namespaceSelector:
  matchLabels:
    admission.example.com/enforce: "true"
```

Lợi ích: có thể rollout theo từng namespace sandbox rồi mở rộng. Nhưng nếu developer được `patch namespaces` và tự xóa label này, họ có thể né kiểm tra. Nếu policy mang tính bắt buộc, **RBAC bảo vệ namespace metadata** phải đi kèm admission.

### 7.3. `objectSelector` không đủ cho policy bảo mật bắt buộc

`objectSelector` dựa trên labels của object. Labels do bên tạo object thường kiểm soát được; nếu policy chỉ gọi webhook khi object có label `policy=enabled`, một kẻ có quyền tạo Pod có thể đơn giản **không gắn label đó**.

Nên dùng objectSelector cho **opt-in behavior**, testing hoặc workload rõ phạm vi và có validation độc lập. Không dựa một mình vào label tự chọn để enforce chính sách ngăn privileged Pod.

### 7.4. MatchConditions giúp lọc chính xác hơn nhưng vẫn phải kiểm chứng

Điều kiện CEL có thể phân biệt các operation, namespace, object và thuộc tính request được hỗ trợ. Nó có thể tránh webhook gọi không cần thiết tới resource hạ tầng, nhưng:

- Biểu thức sai có thể làm request bị xử lý theo `failurePolicy` nếu lỗi evaluation trong điều kiện phù hợp.
- Một điều kiện trả `false` có thể làm webhook **không được gọi**.
- Phải thử CREATE/UPDATE/DELETE và các API versions/subresources cần thiết.
- Không nên đưa ra giả định về thuộc tính có thể null/absent.

**Lọc đúng phạm vi là cách giảm nguy cơ outage có hệ thống**, nhưng không dùng matchConditions như một cách che lỗi của webhook backend.

### 7.5. Tránh tự chặn vòng sửa chữa

Các resource nhạy cảm cho vòng phục hồi có thể gồm:

- Deployment/Pod/Service/EndpointSlice phục vụ chính webhook.
- Các object Secret/ConfigMap/certificate mà webhook cần để chạy.
- WebhookConfiguration hoặc tài nguyên policy cần thay đổi khi incident.
- Namespace và những resource phục vụ node/controller recovery.

Không có một danh sách “bỏ qua mọi namespace hệ thống” phù hợp cho tất cả tổ chức. Hãy thiết kế **exemptions hẹp, được bảo vệ bằng RBAC và admission**, ưu tiên backend độc lập với webhook đang được kiểm tra, và có runbook break-glass được duyệt.

## 8. Đường gọi webhook: Service, TLS và các phụ thuộc hạ tầng

### 8.1. Service không đồng nghĩa endpoint khỏe

Webhook thường được đăng ký bằng `clientConfig.service`:

```text
API server
  → Service DNS / internal service routing
  → Service port
  → EndpointSlice có địa chỉ backend
  → Pod/container webhook
  → TLS certificate + AdmissionReview handler
  → Response
```

Tùy cluster, control-plane connectivity có thể đi qua một đường mạng chuyên biệt, proxy hoặc cơ chế của nhà cung cấp. **Pod khác curl tới Service thành công không chứng minh API server cũng gọi được webhook**.

### 8.2. Kiểm tra những điểm lỗi chính

| Thành phần | Ví dụ lỗi | Triệu chứng |
| --- | --- | --- |
| `Service` | Sai tên namespace/name/port | API server không tới đúng backend |
| `EndpointSlice` | Không có endpoint Ready | Webhook call refused/unavailable hoặc timeout |
| Deployment/Pod webhook | CrashLoop, không Ready, image pull fail | Mất capacity xử lý admission |
| Node scheduling | Không có node/taints/resource quota | Pod webhook Pending |
| TLS | Cert hết hạn, SAN sai, CA bundle sai | X509 verification error |
| DNS/routing/API server egress | Không phân giải/không đi tới endpoint | Lookup/connect timeout |
| NetworkPolicy/firewall | Đường control plane → webhook bị chặn | Timeout hoặc connect error |
| CPU/memory/backend | Handler chậm, OOM/restart | P99 tăng, timeout, 5xx |
| Dependency ngoài cluster | Webhook gọi registry/OPA/cloud API quá chậm | Admission latency tăng theo external service |

### 8.3. TLS phải được thiết kế cùng cách định danh Service

Khi dùng `clientConfig.service`, certificate backend cần phù hợp với hostname mà API server kỳ vọng từ thông tin Service, và `caBundle`/trust cấu hình tương ứng.

Các sai sót thường gặp:

- Webhook Deployment đổi Service name nhưng chứng chỉ không đổi SAN.
- CA bundle trong WebhookConfiguration không khớp CA ký cert backend.
- Cert hết hạn và controller rotation không hoạt động.
- Thay secret TLS nhưng webhook server không reload.
- Một replica dùng cert mới, replica khác dùng cert cũ.

**Không đặt `insecureSkipTLSVerify` như một mẹo sửa webhook**, và đừng nhầm lỗi xác minh cert với lỗi RBAC. Khi thay cert/CA phải có **kế hoạch chuyển đổi trust** để API server không mất khả năng gọi webhook.

### 8.4. Một replica duy nhất tạo single point of failure

Webhook fail-closed quan trọng nên cân nhắc:

- Nhiều replica với readiness probe kiểm tra khả năng xử lý admission thực tế.
- Pod anti-affinity/topology spread để tránh cùng một node/zone khi khả thi.
- PodDisruptionBudget phù hợp cho voluntary disruptions, nhưng **PDB không bảo vệ mọi failure**.
- Resource requests/limits đủ để tránh CPU throttling kéo dài hoặc OOM.
- RollingUpdate `maxUnavailable` phù hợp, có thể `maxSurge`, dự phòng capacity.
- HPA/node autoscaler được thiết kế cẩn thận; **không đặt toàn bộ webhook capacity phụ thuộc một scale-out mà webhook đang chặn**.
- TLS/CA rotation, monitoring và một owner/on-call rõ ràng.

Nhiều replica vẫn không chống được **lỗi chung** như CA bundle sai, network route từ API server hỏng hoặc bug trong cùng image. High availability cần xét cả **failure domain** và deployment lifecycle.

## 9. Side effects, dry-run và idempotency

Webhook nhận những request chỉ kiểm tra (server-side dry-run) và các request thực. Nếu webhook tự gửi email, cập nhật hệ thống ngoài hoặc tạo resource phụ khi nhận AdmissionReview, API dry-run có thể vô tình tạo side effect.

### 9.1. Trường `sideEffects`

Các khai báo thông dụng:

| Giá trị | Ý nghĩa | Tác động đến dry-run |
| --- | --- | --- |
| `None` | Webhook tuyên bố không có side effect | Có thể được gọi trong dry-run theo semantics API |
| `NoneOnDryRun` | Webhook có thể có side effect ở request thường nhưng **không** tạo side effect khi `dryRun=true` | Webhook phải xử lý đúng flag dryRun |
| Giá trị/thiết kế không hỗ trợ dry-run | Không thể bảo đảm an toàn | API server có thể từ chối dry-run match webhook |

Ở các phiên bản admissionregistration v1 hiện đại, giá trị hợp lệ cần theo schema API; **không dựa vào hướng dẫn cũ cho `Unknown`/`Some` để cấu hình mới**. `sideEffects` là **cam kết của người viết webhook**, không phải cơ chế API server tự phân tích và ngăn mọi side effect.

### 9.2. Server-side dry-run vẫn đi qua admission

```bash
# Chỉ dùng với ConfigMap mẫu trong namespace sandbox được duyệt.
kubectl -n admission-failure-lab create configmap admission-probe \
  --from-literal=check=healthy \
  --dry-run=server -o yaml
```

Lệnh có thể gặp lỗi webhook giống request thật **nếu request CREATE ConfigMap khớp webhook**. Nó không lưu ConfigMap đích nhưng vẫn cần API server, authorization và admission phù hợp.

**Dry-run không phải công cụ mô phỏng webhook outage**. Nếu hiện không có webhook match ConfigMap, lệnh thành công **không chứng minh** webhook khác hoạt động tốt.

### 9.3. Mutation phải có tính idempotent

Một mutating webhook có thể được gọi lại khi `reinvocationPolicy` và các thay đổi bởi admission khác khiến reinvocation cần thiết. Handler tốt cần:

- Không thêm trùng sidecar/volume/label sau mỗi lần gọi.
- Chỉ patch trường mà nó thực sự sở hữu.
- Trả response đúng UID/request version.
- Có giới hạn thời gian xử lý, không chờ ngoại vi vô hạn.
- Không phụ thuộc vào một mutation trước đó theo thứ tự webhook chưa được bảo đảm.
- Không làm side effect không thể rollback khi request về sau bị từ chối.

Một webhook tạo external resource khi nhận CREATE Pod, nhưng request cuối cùng lại bị một validating webhook khác chặn, có thể để lại **tài nguyên mồ côi**. Vì vậy, về nguyên tắc, admission handler nên tập trung vào **validation/mutation của object**, không thực hiện workflow kinh doanh dài.

## 10. Mẫu cấu hình webhook: đọc trước khi triển khai

Ví dụ sau minh họa **một ValidatingWebhookConfiguration hoàn chỉnh về cấu trúc**; nó **không thể triển khai an toàn theo nguyên văn** vì chưa có webhook Service, TLS certificate, CA trust, handler và owner thật. **KHÔNG APPLY manifest mẫu này trên bất kỳ cluster nào.**

```yaml
# CHỈ MINH HỌA — KHÔNG kubectl apply.
# Phải có Service và webhook server thực, đã kiểm thử TLS/AdmissionReview.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: demo-configmap-guard.example.com
webhooks:
  - name: validate-configmaps.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    timeoutSeconds: 3
    matchPolicy: Equivalent
    clientConfig:
      service:
        namespace: policy-system
        name: policy-webhook
        path: /validate
        port: 443
      # caBundle phải được quản lý và cấp từ trust chain thật.
    namespaceSelector:
      matchLabels:
        admission.example.com/lab: "enabled"
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["configmaps"]
        scope: Namespaced
```

Điểm đáng chú ý:

- `kind: ValidatingWebhookConfiguration` là **tài nguyên cluster-scoped**. Một lỗi ở tài nguyên này có thể ảnh hưởng tới nhiều namespace match.
- `webhooks[].name` phải là tên DNS-style phù hợp chuẩn webhook và dùng để định danh trong log/Events.
- `clientConfig.service` trỏ tới backend HTTPS; Service **chưa tồn tại** trong bài nên tuyệt đối không dùng mẫu để thử failure mode trên cluster.
- `caBundle` nếu được cấu hình phải chứa CA trust hợp lệ của server; không tự dán certificate tuỳ ý và không bỏ qua xác minh TLS.
- `admissionReviewVersions: ["v1"]` cho biết phiên bản AdmissionReview server hỗ trợ.
- `sideEffects: None` là cam kết handler không tạo side effect; **phải đúng với implementation**.
- `failurePolicy: Fail` nghĩa là **request CREATE/UPDATE ConfigMap match sẽ thất bại nếu webhook không thể phản hồi hợp lệ**.
- `timeoutSeconds: 3` giới hạn chờ mỗi lời gọi webhook tương ứng.
- `namespaceSelector` cố ý chỉ match namespace được **opt-in**; nhãn này phải được bảo vệ nếu dùng làm phạm vi security policy.
- `rules` giới hạn ở `configmaps`, không match Pod, Deployment hoặc CRD khác.

### 10.1. Thay `Fail` bằng `Ignore` thay đổi điều gì?

```yaml
# Mảnh cấu hình chỉ để so sánh.
failurePolicy: Ignore
timeoutSeconds: 3
```

Nếu backend unreachable, CREATE/UPDATE ConfigMap match có thể được API server cho **tiếp tục qua những kiểm tra còn lại**. Nếu backend reachable và phản hồi deny, request **vẫn bị từ chối**.

### 10.2. Biểu thức logic chọn policy

```text
IF policy bảo mật là bắt buộc
  AND không có lớp enforce thay thế
  AND webhook đã đạt chuẩn HA/monitoring/rollback
THEN xem xét failurePolicy = Fail

IF webhook chỉ bổ sung best-effort metadata
  OR failure mode đã được chấp thuận cho phép bypass
THEN xem xét failurePolicy = Ignore

Luôn thu hẹp rules, selector và timeout theo số liệu vận hành.
```

Đây là **khung ra quyết định**, không phải quy tắc tự động. Mức độ nghiêm trọng của policy, khả năng khắc phục khi vi phạm và blast radius quyết định lựa chọn cuối cùng.

### 10.3. Mutating webhook có các rủi ro bổ sung

Một MutatingWebhookConfiguration có các trường cấu trúc tương tự về `failurePolicy` và `timeoutSeconds` nhưng có thể thêm `reinvocationPolicy`. Giả sử webhook thường inject sidecar hoặc certificate volume:

- `Fail` khi webhook hỏng có thể khiến Pod không được tạo, bảo toàn kỳ vọng injection.
- `Ignore` khi webhook hỏng có thể tạo Pod **không có sidecar/cert cần thiết**, dẫn đến lỗi runtime hoặc mất kiểm soát bảo mật.
- Nếu sidecar injection bắt buộc, một validating policy độc lập có thể xác nhận trạng thái cuối cùng, nhưng phải tránh **phụ thuộc vòng** vào chính injector bị hỏng.
- Reinvocation có thể làm tổng thời gian và số lần gọi tăng; handler phải idempotent.

**Đừng đánh giá mutating webhook chỉ bằng “Pod vẫn tạo được”.** Phải kiểm tra Pod spec sau admission, readiness và bảo mật thực tế.

## 11. ValidatingAdmissionPolicy/CEL và sự khác biệt với webhook lỗi mạng

Kubernetes có **ValidatingAdmissionPolicy (VAP)** dùng CEL để đánh giá validation ngay trong API server, với **ValidatingAdmissionPolicyBinding** chọn phạm vi và hành động. Tính năng này đã được ổn định trong các phiên bản Kubernetes hiện đại (stable từ **v1.30**); vẫn cần xác nhận API resources và cấu hình cluster cụ thể.

### 11.1. So sánh kiến trúc

| Yếu tố | Admission webhook | ValidatingAdmissionPolicy (CEL) |
| --- | --- | --- |
| Nơi xử lý | Dịch vụ HTTPS bên ngoài API server | Biểu thức được đánh giá bởi cơ chế CEL trong API server |
| Cần Service/backend riêng | **Có** | **Không** |
| Có network/TLS tới admission service | **Có** | **Không** |
| Có `timeoutSeconds` cho network call | **Có**, 1–30 giây | **Không có timeoutSeconds kiểu webhook** |
| Có `failurePolicy` | Xử lý lỗi gọi webhook, timeout, response không hợp lệ | Xử lý lỗi đánh giá policy theo semantics VAP |
| Có thể mutate object | Mutating webhook có thể | VAP là **validation**, không mutate |
| Điều kiện/biểu thức | Logic do backend thực thi | CEL theo schema và trường API hỗ trợ |
| Rủi ro availability | Backend/service/TLS/network/dependency | Lỗi biểu thức, scope, API load/complexity của policy |
| Hoạt động khi không có binding | Webhook cấu hình trực tiếp có thể match | VAP không được thực thi nếu không có binding áp dụng |

CEL policy **loại bỏ một điểm phụ thuộc network webhook** cho các phép kiểm tra có thể diễn đạt bằng CEL. Nó **không loại bỏ mọi nguy cơ admission outage**, vì một validation logic sai hoặc được scope quá rộng vẫn có thể từ chối nhiều thao tác hợp lệ.

### 11.2. `failurePolicy` trong VAP không phải timeout mạng

Trong `ValidatingAdmissionPolicy.spec.failurePolicy`:

- `Fail`: các **lỗi đánh giá CEL/policy** có thể được xử lý như failure theo cấu hình; khi binding dùng hành động `Deny`, lỗi có thể dẫn tới từ chối request.
- `Ignore`: lỗi đánh giá policy có thể được bỏ qua.

Trường này **không kiểm soát network timeout tới một webhook Service**, vì VAP không cần webhook server. Một biểu thức CEL trả **false hợp lệ** là **vi phạm validation**, khác với **lỗi evaluate**. Hành vi từ chối/warn/audit còn do `ValidatingAdmissionPolicyBinding.spec.validationActions` điều khiển.

### 11.3. Ví dụ VAP chỉ để học cấu trúc — KHÔNG APPLY vào cluster dùng chung

```yaml
# Ví dụ giảng giải, cluster-scoped: KHÔNG APPLY nếu không phải lab cluster
# được quản lý và không được platform phê duyệt.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-configmap-team-label.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["configmaps"]
        scope: Namespaced
  validations:
    - expression: >
        object.metadata.labels != null &&
        'team' in object.metadata.labels
      message: "ConfigMap phải có nhãn team"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-configmap-team-label-lab
spec:
  policyName: require-configmap-team-label.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.com/lab: "enabled"
```

Giải thích:

1. Policy định nghĩa rule và expression CEL **không gọi backend HTTPS riêng**.
2. Binding chọn namespace được gắn label và hành động `Deny` + `Audit`.
3. Expression trả false khi ConfigMap thiếu nhãn `team` theo cách xử lý null đã khai báo.
4. `failurePolicy: Fail` liên quan lỗi đánh giá, không làm expression false trở thành lỗi timeout.
5. Chính sách/binding có phạm vi cluster, vì vậy **không được tạo trên production chỉ để làm lab**.

Nếu chỉ dùng `Warn` hoặc `Audit`, hành vi enforcement khác `Deny`; muốn policy thực sự từ chối yêu cầu thì binding cần action `Deny`. Khi thiết kế, phải tuân theo các tổ hợp `validationActions` được API phiên bản cluster cho phép.

### 11.4. Ưu tiên CEL ở đâu?

VAP phù hợp với:

- Kiểm tra sự tồn tại/giá trị label, annotation hoặc field.
- Cấm một số field sai quy chuẩn khi có đủ thông tin trong object/request.
- Áp những invariant có thể diễn tả bằng CEL được hỗ trợ.

Webhook ngoài có thể cần khi:

- Phải tích hợp một service policy đặc thù, với dữ liệu không có sẵn trong admission request.
- Cần mutation/injection mà VAP không thực hiện.
- Logic vượt khả năng CEL/schema hiện có.

Tuy nhiên, mỗi external dependency được thêm vào admission path phải được đánh giá **latency, timeout, failurePolicy và DR**. Nếu có thể tránh external call đồng bộ thì thường dễ vận hành hơn.

## 12. Chọn `Fail`/`Ignore` theo mức rủi ro và fallback

### 12.1. Ma trận quyết định

| Loại chính sách | Lựa chọn thường hợp lý để cân nhắc | Điều kiện cần |
| --- | --- | --- |
| Ngăn privileged Pod/hostPath ở tenant không tin cậy | **Fail** nếu webhook là lớp bắt buộc; ưu tiên thêm PSA độc lập | Backend HA, scope hẹp, break-glass |
| Ngăn image không được tin cậy | **Fail** nếu vi phạm có hậu quả nghiêm trọng | Cache/trust chain, giám sát và xử lý registry outage |
| Kiểm tra nhãn quản trị nội bộ không bắt buộc | Có thể **Ignore** | Có pipeline kiểm tra lại và bổ sung metadata |
| Enrich annotation phục vụ báo cáo | Có thể **Ignore** | Không coi annotation đó là yêu cầu bảo mật duy nhất |
| Bổ sung sidecar proxy bắt buộc | **Fail** hoặc xác minh độc lập | Không để Pod chạy thiếu proxy khi có lỗi |
| Phép thử policy mới ở namespace sandbox | Có thể **Ignore** với audit/warn theo phương pháp phù hợp | Giới hạn rõ label/namespace, không mở rộng vô tình |
| Webhook operator cần cho core recovery | Cần thiết kế rất cẩn thận | Không match cơ chế phục hồi của chính nó hoặc có phương án cứu hộ |

Không phải `Fail` luôn tốt hơn `Ignore`. Chẳng hạn webhook gắn nhãn báo cáo hoạt động chập chờn, `Fail` trên mọi Pod CREATE có thể gây outage lớn mà không cải thiện bảo mật đáng kể. Ngược lại, dùng `Ignore` cho chính sách chặn đặc quyền nguy hiểm mà không có lớp thay thế là một rủi ro lớn.

### 12.2. Đo blast radius trước khi chỉnh một trường

Hỏi và ghi lại:

1. Những **API groups, resources, subresources, operations** nào match?
2. Có match `Namespace`, `Node`, `Lease`, custom resources của operator hoặc object phục vụ webhook không?
3. Bao nhiêu namespace/tenant chịu ảnh hưởng? Ai có thể sửa namespace/object labels?
4. Nếu webhook mất 5 phút, request nào fail/được bỏ qua?
5. Có Pod/controller/Job mới nào không tạo được trong khoảng đó?
6. Khi node hỏng hoặc upgrade, webhook có tự tái tạo Pod không?
7. Có layer control độc lập không, hay webhook là **single security control**?
8. Có quan sát được các request **được chấp nhận trong fail-open window** để kiểm tra lại không?
9. Có runbook xử lý khi cert hết hạn/Service mất endpoints không?
10. Nếu phải rollback, người vận hành có quyền và đường truy cập phù hợp không?

### 12.3. Rủi ro an ninh và rủi ro tính sẵn sàng cần hai owner

Nhóm bảo mật thường ưu tiên **fail closed**; nhóm vận hành ưu tiên không chặn cluster recovery. Cả hai mục tiêu đều hợp lệ.

Một quyết định production phải có:

- **Security owner:** định nghĩa tác động nếu policy được bỏ qua.
- **Platform/SRE owner:** cam kết webhook availability, SLO và on-call.
- **Application owners:** biết workload nào có thể bị admission chặn khi release/scale.
- **Risk acceptance/exception:** rõ người phê duyệt, thời hạn và cách giám sát.

Không dùng một thay đổi nóng `failurePolicy: Ignore` vô thời hạn để giải quyết outage, cũng không chuyển `Ignore → Fail` trên mọi resource mà chưa test failover/timeout.

## 13. HA, rollout, rollback và bảo vệ đường cứu hộ

### 13.1. Bootstrap: cài backend khỏe trước khi đăng ký webhook

Trình tự triển khai an toàn thường là:

```mermaid
flowchart TD
    DESIGN["Review rules, security goal, fail policy và timeout"] --> BACK["Triển khai backend webhook + Service + TLS"]
    BACK --> READY{"Backend có Ready endpoints, cert hợp lệ?"}
    READY -- "Không" --> FIX["Sửa backend/trust/network, chưa đăng ký webhook"]
    READY -- "Có" --> TEST["Test AdmissionReview contract trong sandbox"]
    TEST --> LIMITED["Đăng ký webhook với scope hẹp, quan sát"]
    LIMITED --> CANARY["Canary namespace / kiểm thử upgrade và failure"]
    CANARY --> EXPAND["Mở rộng từng đợt theo SLO và phê duyệt"]
    EXPAND --> MON["Metrics, alerts, rotation, audit và rollback"]
```

**Không nên đăng ký webhook fail-closed trỏ tới Service chưa tồn tại**, dù dự định sẽ tạo Service ngay sau đó. Nếu có automation/generator, cần bảo đảm thứ tự dependency và khả năng rollback trong lúc rollout dở dang.

### 13.2. Upgrade webhook mà không làm đứt API writes

Một kế hoạch nâng cấp nên bao gồm:

- Replica đủ để chịu voluntary disruption và một node failure theo mục tiêu HA.
- Readiness chỉ báo **backend có thể xử lý AdmissionReview đúng**, không chỉ port TCP đang mở.
- Cert/CA rotation kiểu chuyển tiếp, tránh tất cả replica chuyển cert trước khi API server tin CA mới.
- Handler hỗ trợ AdmissionReview version và request types đang dùng.
- Stable API versions cho Config và webhook; không phụ thuộc API phiên bản cũ đã gỡ.
- Cập nhật webhooks rules/selectors có kiểm soát, không sửa rộng cùng lúc với thay image/cert.
- Đo latency/p95/p99, error/timeout, deny ratio và impact lên controller reconciliation.
- Rollback binary/policy/selector có sẵn, thử trong staging.

**PDB không là bảo hiểm cho tất cả sự cố**: OOM, lỗi node, mất cluster networking, cert mismatch hoặc webhook bug có thể làm mọi replica không dùng được dù PDB tồn tại.

### 13.3. Tách đường phục hồi khỏi policy nếu cần

Một webhook bị lỗi không được tự chặn:

- Tạo Pod thay thế cho webhook Service.
- Cập nhật TLS cert/Secret/controller dùng để cấp cert.
- Các thao tác cần thiết để xử lý sự cố theo runbook đã duyệt.

Nhưng **loại trừ quá rộng** có thể tạo một lỗ hổng bảo mật thường trực. Thiết kế phải giới hạn:

1. **Danh tính/namespace/workload platform-owned**.
2. Quyền tạo/sửa workload ở namespace ngoại lệ.
3. Kênh kiểm soát thay đổi và audit.
4. Khả năng đảm bảo tenant không có đường tự chuyển sang phạm vi ngoại lệ.

Các chính sách dựa trên namespace labels phải kiểm soát ai được sửa labels đó.

### 13.4. Break-glass không phải “xóa webhook cho nhanh”

Khi fail-closed đang chặn một thao tác phục hồi thiết yếu, có thể cần thay đổi webhook configuration **qua quy trình sự cố của nền tảng**. Trình tự tư duy:

1. Xác nhận webhook nào match request và lỗi nào xảy ra.
2. Đánh giá tác động bảo mật nếu tạm mở scope hoặc `Ignore`.
3. Ưu tiên **sửa Service/backend/TLS/network** để duy trì enforce khi khả thi.
4. Nếu cần exception, chỉ operator có thẩm quyền thực hiện thay đổi **tối thiểu, tạm thời, có ticket và audit**.
5. Đặt thời hạn review/rollback rõ ràng, xác nhận admission lại hoạt động và scan những object được tạo trong khoảng ngoại lệ.

**Không cung cấp lệnh xóa hàng loạt MutatingWebhookConfiguration/ValidatingWebhookConfiguration** trong runbook app. Việc vô hiệu hóa admission toàn cluster có thể mở đường cho privileged workload hoặc tạo cấu hình vi phạm.

### 13.5. Khôi phục từ fail-open cần hậu kiểm

Nếu webhook `Ignore` không kiểm tra được các request trong 10 phút:

- Lưu khoảng thời gian, webhook name và namespaces/resources match.
- Tìm audit events/object revisions trong khoảng bị ảnh hưởng.
- Chạy compliance scan các resource mới/từng sửa, không chỉ đối tượng đang báo Ready.
- Báo security owner đánh giá vi phạm, remediation và dữ liệu nhạy cảm.
- Đưa policy về cấu hình đã phê duyệt sau khi backend khỏe.

**Tính sẵn sàng được duy trì bằng fail-open không đồng nghĩa risk exposure bằng 0.**

## 14. Lab an toàn: đọc cấu hình webhook và server-side dry-run

**Mục tiêu:** trong namespace sandbox, quan sát cấu hình webhook `failurePolicy`/`timeoutSeconds` và thực hiện một request **ConfigMap CREATE dry-run** để hiểu admission có tham gia hay không. Lab **không tạo webhook mới**, không xóa/sửa WebhookConfiguration, không làm hỏng DNS/TLS/Service và không gây outage.

### 14.1. Điều kiện bắt buộc

- Đúng kubeconfig context được phê duyệt, ưu tiên **sandbox cluster**.
- Quyền đọc webhook configurations cấp cluster **nếu được cho phép**. Nếu `Forbidden`, xin bản metadata không nhạy cảm do platform cung cấp; **không tự nâng quyền**.
- Namespace sandbox riêng để test ConfigMap; quyền tạo namespace nếu cần, hoặc dùng namespace đã được cấp.
- Quyền `create configmaps` trong namespace sandbox để thử server dry-run.
- Không có policy đang cấm toàn bộ ConfigMap của namespace hoặc yêu cầu nhãn đặc thù chưa biết. Nếu bị deny, đọc reason; không tự hạ policy.

### 14.2. Bước 1 — Xác nhận context và quyền

```bash
kubectl config current-context
kubectl cluster-info

# Chỉ kiểm tra quyền, không tạo/sửa webhook.
kubectl auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i create namespaces
```

Nếu hai phép kiểm tra `list ...webhookconfigurations` trả `no`, không cần dừng toàn bộ bài. Có thể đọc manifest giảng giải và tiếp tục thử ConfigMap trong namespace được phép; không cần làm ra vẻ đã audit cấu hình cluster.

### 14.3. Bước 2 — Liệt kê webhook configuration (read-only)

**Chỉ khi được cấp quyền đọc:**

```bash
kubectl get validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl get mutatingwebhookconfigurations.admissionregistration.k8s.io
```

Xem bảng tên và vài trường quan trọng mà không xuất tràn `caBundle`/metadata:

```bash
kubectl get validatingwebhookconfigurations.admissionregistration.k8s.io \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .webhooks[*]}{"  "}{.name}{" fail="}{.failurePolicy}{" timeout="}{.timeoutSeconds}{" svc="}{.clientConfig.service.namespace}{"/"}{.clientConfig.service.name}{"\n"}{end}{end}'
```

Tương tự cho mutating:

```bash
kubectl get mutatingwebhookconfigurations.admissionregistration.k8s.io \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .webhooks[*]}{"  "}{.name}{" fail="}{.failurePolicy}{" timeout="}{.timeoutSeconds}{" svc="}{.clientConfig.service.namespace}{"/"}{.clientConfig.service.name}{"\n"}{end}{end}'
```

Nếu có giá trị trống ở output, kiểm tra **defaulting**, schema và object thực được API server trả về. Một số webhook dùng `clientConfig.url` thay vì Service; giá trị `svc=/` không tự chứng minh cấu hình sai.

### 14.4. Bước 3 — Đọc rules và phạm vi webhook cụ thể

Khi được phép đọc metadata của một configuration đã được xác định:

```bash
# Thay WEBHOOK_CONFIG_NAME bằng tên thật, không chạy nguyên placeholder.
kubectl get validatingwebhookconfiguration WEBHOOK_CONFIG_NAME \
  -o jsonpath='{range .webhooks[*]}{.name}{"\n"}{.failurePolicy}{"\n"}{.timeoutSeconds}{"\n"}{.rules}{"\n"}{.namespaceSelector}{"\n"}{.objectSelector}{"\n"}{end}'
```

Đánh giá:

1. Webhook nào có `failurePolicy: Fail`?
2. `timeoutSeconds` được khai báo rõ chưa?
3. Match `CREATE pods`, `UPDATE deployments` hay resource khác?
4. Có match namespace chứa chính backend webhook không?
5. Có wildcard `*` trên resource/API group/operation không?
6. Có namespaceSelector/objectSelector/matchConditions đáng chú ý không?
7. Có webhook dùng remote URL và thuộc network path quản lý khác cluster không?

**Không chỉnh webhook config trong lab** dù thấy khả năng rủi ro. Ghi nhận và đề xuất platform review.

### 14.5. Bước 4 — Tạo hoặc chọn namespace sandbox

Nếu bạn được quyền tạo namespace và tên `admission-failure-lab` chưa có owner:

```bash
kubectl create namespace admission-failure-lab

kubectl auth can-i create configmaps -n admission-failure-lab
kubectl auth can-i get configmaps -n admission-failure-lab
```

Nếu không có quyền tạo namespace, chọn namespace đã được cấp riêng, thay đúng tên ở tất cả lệnh tiếp theo. **Không tự gắn nhãn opt-in cho webhook bảo mật mới**, không sửa labels trên namespace hệ thống/production.

### 14.6. Bước 5 — So sánh client dry-run và server dry-run

**Client-side dry-run** thường dựng object cục bộ và **không tạo request CREATE để admission server đánh giá**:

```bash
kubectl -n admission-failure-lab create configmap admission-probe \
  --from-literal=purpose=healthcheck \
  --dry-run=client -o yaml
```

**Server-side dry-run** gửi request tới API server, yêu cầu authorization/admission phù hợp và **không persist ConfigMap đích**:

```bash
kubectl -n admission-failure-lab create configmap admission-probe \
  --from-literal=purpose=healthcheck \
  --dry-run=server -o yaml
```

Nếu server chấp thuận, output dự kiến có một ConfigMap với:

```yaml
# Trích yếu cấu trúc dự kiến, KHÔNG phải output cluster đã chạy sẵn.
kind: ConfigMap
metadata:
  name: admission-probe
data:
  purpose: healthcheck
```

**Một request server dry-run thành công chỉ chứng minh đường đánh giá request mẫu đã qua**, không chứng minh mọi webhook đều khỏe; webhook không match ConfigMap có thể không được gọi.

Nếu server dry-run thất bại với thông báo webhook timeout/service unavailable, đọc **tên webhook** và matching rules. Nếu bị từ chối vì thiếu nhãn/tài nguyên, có thể là **deny hợp lệ**. Nếu bị `Forbidden` do RBAC, đó là lỗi authorization khác. **Không đổi failurePolicy để ép bài lab thành công.**

### 14.7. Bước 6 — Xác nhận ConfigMap chưa được tạo

```bash
kubectl -n admission-failure-lab get configmap admission-probe \
  --ignore-not-found
```

Nếu lệnh không in object, đây là kết quả dự kiến vì cả hai lần tạo đều dùng dry-run. Nếu ConfigMap cùng tên đã tồn tại trước đó, không xóa bừa; tên lab phải được chọn chưa dùng và thuộc namespace riêng.

### 14.8. Bước 7 — Xác nhận backend của webhook được phép quan sát

**Chỉ với webhook Service/namespace đã được xác định từ configuration và tài khoản được phép đọc:**

```bash
# Thay WEBHOOK_NS và WEBHOOK_SERVICE bằng tên thật từ clientConfig.service.
kubectl -n WEBHOOK_NS get service WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get pods -o wide
```

Kiểm tra endpoint Ready, số replica và Events của controller, nhưng **không coi network từ một Pod bình thường là tương đương network từ API server**. Chỉ người vận hành được giao nhiệm vụ mới nên kiểm tra TLS certificate, webhook logs, metrics, node routing hoặc caBundle/cert rotation.

### 14.9. Bước 8 — Dọn namespace đã tự tạo

Vì lab chỉ dùng dry-run, **không có ConfigMap mới cần xóa**. Chỉ xóa namespace nếu **bạn tạo riêng và xác nhận không chứa resource của người khác**:

```bash
kubectl delete namespace admission-failure-lab
```

**Không xóa/sửa MutatingWebhookConfiguration, ValidatingWebhookConfiguration hoặc admission policy cluster-scoped để “dọn lab”**. Không tạo mock webhook trỏ tới Service không tồn tại để giả lập lỗi; đó là thao tác có thể chặn API writes thực.

### 14.10. Bài tập phân tích kết quả thay vì gây outage

Giả sử webhook match `CREATE configmaps` trên namespace lab, `timeoutSeconds=3`:

| Tình huống giả lập trên giấy | `Fail` | `Ignore` |
| --- | --- | --- |
| Webhook trả `allowed:true` sau 50ms | Request tiếp tục | Request tiếp tục |
| Webhook trả `allowed:false` sau 50ms | Từ chối | Từ chối |
| Webhook mất endpoints trước request | Request thất bại | Request có thể tiếp tục |
| Webhook timeout sau 3s | Request thất bại | Request có thể tiếp tục |
| Namespace không match selector | Không gọi webhook này | Không gọi webhook này |

**Phần mô phỏng là tư duy**, không thực hiện fault injection, tắt Service hoặc gây lỗi TLS thật. Mọi thử nghiệm failure injection với admission fail-closed chỉ nên thuộc kế hoạch chaos engineering được phê duyệt trên cluster chuyên dụng, có bảo đảm tách biệt và rollback.

## 15. Troubleshooting: webhook timeout và request bị từ chối

| Triệu chứng | Khả năng | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `failed calling webhook` | Backend/TLS/network/Service lỗi | Đọc tên webhook, `failurePolicy`, endpoint và logs theo quyền |
| `context deadline exceeded` hoặc timeout | Backend chậm, network timeout, request deadline | Quan sát API/webhook latency, timeout, queue và dependency |
| `no endpoints available` | Service không có backend Ready | Service selector, EndpointSlice, Pod readiness/scheduling |
| `x509: certificate signed by unknown authority` | CA bundle sai, trust chain sai | Certificate/CA rotation với owner, không bỏ TLS verify |
| `certificate has expired` | Cert hết hạn | Khôi phục rotation đã thiết kế, cảnh báo trước expiry |
| `certificate is valid for ... not ...` | SAN/hostname không khớp Service | Sửa cert và clientConfig theo quy trình |
| Backend trả 5xx | Handler crash, overload, dependency lỗi | Webhook logs, memory/CPU, downstream, SLO |
| Webhook trả `allowed:false` hợp lệ | Chính sách chủ động từ chối | Sửa object vi phạm/policy theo change process |
| `failurePolicy: Ignore` nhưng request vẫn 403 | Webhook deny hợp lệ, authz/admission khác | Phân biệt lỗi gọi và deny; đọc error reason |
| `can-i create pods=yes` nhưng Pod bị từ chối | Authorization khác admission | Đọc admission message, Pod spec và webhook |
| Deployment tạo được nhưng không có Pod | Webhook match Pod CREATE hoặc PSA | Đọc ReplicaSet Events, Pod CREATE errors |
| Rollout/rollback bị nghẽn | Webhook match update/create trong đường rollout | Xác định exact operations/subresource/rules |
| HPA tăng desired nhưng replica không tăng | Webhook match Pod CREATE, scheduler/quota khác | HPA status, ReplicaSet Events, Pod errors |
| HPA patch/scale thất bại | Có thể webhook match `deployments/scale` hoặc RBAC | Đối chiếu exact API request/subresource |
| Chỉ namespace A bị chặn | namespaceSelector/labels/policy phù hợp | Xem labels và quyền thay labels |
| Tất cả request CREATE Pod chậm | Webhook match rộng, backend chậm | Metrics admission p99, scope, timeout |
| Dry-run bị từ chối vì `sideEffects` | Webhook khai báo/thiết kế dry-run không phù hợp | Sửa contract webhook, không gửi request gây side effect |
| Policy VAP trả lỗi evaluate | CEL null/type/params/match errors | Xem VAP/binding/failurePolicy/validationActions |
| Chỉ một số replica webhook lỗi TLS | Cert rollout lệch phiên bản | TLS secret reload/cert consistency và readiness |
| Mutating injection thiếu sidecar | Webhook Ignore khi mất backend, selector không match | Xem Pod spec sau admission, failure window |
| Namespace không xóa được | Webhook match DELETE, finalizers, controller khác | Phân biệt admission error và namespace finalization |
| Webhook match chính Pod của nó | Vòng dependency self-block | Xác định scope, owner, plan break-glass có kiểm soát |

### 15.1. Runbook bước 1 — Xác định request bị lỗi

Ghi lại **không kèm token/Secret**:

```text
Thời điểm:
Cluster/context:
Danh tính client:
Operation: CREATE / UPDATE / DELETE / CONNECT
API group/version/resource/subresource:
Namespace, object name:
Webhook name trong error (nếu có):
FailurePolicy, timeoutSeconds:
HTTP/status/message sau khi loại thông tin nhạy cảm:
```

**Không lập tức chỉnh webhook config.** Phải biết request có match webhook đó không, backend có trả deny hay thật sự đã lỗi gọi.

### 15.2. Runbook bước 2 — Phân loại lỗi

```text
401 / token/credential → Authentication
403 do RBAC           → Authorization
allowed:false         → Policy deny hợp lệ
failed calling webhook / timeout / x509 → Admission dependency
Pod Pending           → Scheduler/quota/PVC/taints sau admission
Pod CrashLoop         → Runtime/app/sidecar sau khi object tạo được
```

Không đổi `failurePolicy` để chữa lỗi `ImagePullBackOff` hay RBAC `Forbidden` không liên quan admission.

### 15.3. Runbook bước 3 — Kiểm tra chính sách đã cấu hình

```bash
# Chỉ dùng khi được cấp quyền đọc webhook configuration.
kubectl get validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl get mutatingwebhookconfigurations.admissionregistration.k8s.io

# Xem namespace có phù hợp selector không.
kubectl get namespace admission-failure-lab --show-labels
```

Nếu không có quyền đọc, xin platform xem phần match và policy. Không dùng quyền impersonation hoặc token của operator khác để vượt RBAC.

### 15.4. Runbook bước 4 — Backend và networking

Sau khi tìm đúng Service:

```bash
# Thay WEBHOOK_NS / WEBHOOK_SERVICE bằng nguồn đã kiểm chứng.
kubectl -n WEBHOOK_NS get svc WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get pods -o wide
kubectl -n WEBHOOK_NS get events \
  --sort-by=.metadata.creationTimestamp
```

Đối chiếu Service selector/port, EndpointSlice ready endpoints, Pod readiness, startup failures, node topology, network path từ API server và TLS trust. Chỉ xem logs/metrics theo vai trò vận hành, tránh in request body có Secret hoặc credential.

### 15.5. Runbook bước 5 — Ứng phó không làm yếu security boundary

1. Nếu webhook **deny hợp lệ**, sửa manifest hoặc tuân thủ quy trình exception.
2. Nếu backend outage, ưu tiên **khôi phục backend/Service/TLS/capacity**.
3. Nếu request chậm, đo latency trước khi tăng timeout; xem dependency và caching.
4. Nếu policy match quá rộng, thiết kế scope hẹp hơn và test theo namespace.
5. Nếu việc phục hồi bị self-block, kích hoạt **runbook break-glass của platform**, không tự xóa all webhooks.
6. Sau phục hồi, đánh giá các request đã fail-open, rollback thay đổi tạm và ghi incident review.

## 16. Giám sát và SLO cho admission webhook

### 16.1. Đo latency ở hai phía

**Từ API server:**

- Thời gian xử lý admission webhook theo loại/operation, p50/p95/p99.
- Tỷ lệ call errors, timeouts và rejection (do policy hay call error).
- Tần suất request API bị chặn/được phép theo webhook name.
- Tác động tới API write latency, controller workqueue và rollout time.

**Từ webhook backend:**

- QPS, concurrency, queue delay và handler latency.
- Số lời gọi trả allowed/denied/error.
- HTTP 5xx, TLS handshake errors, pod restarts/OOM.
- Ready replicas, EndpointSlice endpoint count, CPU throttling.
- External dependency latency và circuit breaker/cache hit ratio.

Trong một số Kubernetes/monitoring versions, metric API server liên quan webhook có tên như `apiserver_admission_webhook_admission_duration_seconds` và `apiserver_admission_webhook_rejection_count`. **Xác minh tên, labels và tính sẵn có trên cluster thực tế** trước khi xây dashboard/alert; không giả định một metric sẽ có sẵn ở mọi managed control plane.

### 16.2. Những alert nên có

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Webhook fail-closed không có Ready backend | Nguy cơ chặn request match ngay |
| Tăng đột biến timeout/call errors | Backend/network/TLS hoặc resource pressure |
| P99 admission latency vượt SLO | API writes và controller recovery có thể chậm |
| Rejection do policy tăng bất thường | Có rollout sai hoặc policy update gây chặn |
| Fail-open event tăng | Policy đang bị bỏ qua khi call lỗi; cần hậu kiểm |
| TLS certificate sắp hết hạn | Tránh outage do rotation thất bại |
| Webhook config thay đổi rộng | Có nguy cơ tăng blast radius không được review |
| Pod webhook Ready giảm một vùng/zone | Mất dự phòng, có thể sắp thành outage |
| Deployment Pending do bị chặn Pod CREATE | Outage có thể lan từ admission sang availability app |

Không alert mọi `allowed:false` như lỗi hạ tầng. Một webhook policy đang hoạt động đúng có thể từ chối nhiều manifest sai; cần phân biệt **expected deny** và **call failure**.

### 16.3. SLO và error budget

Một webhook quan trọng nên có mục tiêu riêng cho:

- **Availability** của admission requests, phân biệt policy deny hợp lệ với backend failure.
- **Latency** p99 của webhook và tổng API write impact.
- **MTTR** khi mất endpoints/TLS lỗi.
- **Recovery coverage:** có thể rollout webhook và các phụ thuộc khi webhook gặp lỗi không?
- **Policy coverage:** tỷ lệ request đáng lẽ phải được kiểm tra mà bị fail-open.

Nếu hệ thống chỉ theo dõi “Service có 2 Pod Ready”, vẫn có thể bỏ sót handler trả 500, TLS mismatch ở API server hoặc policy từ chối sai.

### 16.4. Bằng chứng cho post-incident review

Khi có incident admission:

```text
T0: rollout/webhook change/node failure
T1: API call errors hoặc latency bắt đầu tăng
T2: webhook backend degraded/timeout
T3: Deployment/Job/CI/HPA có dấu hiệu bị ảnh hưởng
T4: backend/CA/routing restored hoặc exception đã duyệt
T5: latency/rejections về baseline
T6: security audit cho khoảng fail-open, hoàn trả baseline
```

Ghi timestamp, webhook names, operations, scope và số request ảnh hưởng; tránh xuất raw AdmissionReview chứa Secret/PVC/Pod env hoặc credential vào ticket công khai.

## 17. Checklist trước khi cho phép webhook production

1. **Xác định mục tiêu:** webhook để enforce bảo mật, defaulting bắt buộc hay best-effort metadata?
2. **Chọn `failurePolicy` tường minh:** `Fail` hoặc `Ignore` theo hậu quả khi backend không khỏe.
3. **Hiểu chính xác `Ignore`:** không vượt qua một response `allowed:false` hợp lệ.
4. **Chọn `timeoutSeconds` từ số liệu:** giá trị 1–30 giây, cân bằng p99 và thời gian chờ khi lỗi.
5. **Giới hạn `rules`:** chỉ operations/API groups/resources/subresources thật sự cần.
6. **Giới hạn scope:** ưu tiên namespaces/workloads rõ ràng, không dùng wildcard không review.
7. **Bảo vệ namespace labels:** người dùng không được tự gỡ selector để né policy bắt buộc.
8. **Đánh giá objectSelector:** không dùng label do tenant tự điều khiển làm bảo vệ duy nhất.
9. **Kiểm thử matchConditions:** kiểm tra trường null, apiVersions, errors và hiệu ứng khi không match.
10. **Xem đường tự phục hồi:** webhook có chặn Pod/Service/TLS Secret/controller của chính nó không?
11. **Cấp nhiều replica và topology phù hợp**, có capacity đủ cho rollout và một failure domain hỏng.
12. **Readiness phản ánh sức khỏe thực**, không chỉ mở cổng TCP.
13. **TLS/CA rotation an toàn**, chủ sở hữu cert rõ ràng và alert trước expiry.
14. **Đảm bảo đường network từ API server** tới Service qua firewall/CNI phù hợp.
15. **Không gọi dependency chậm trực tiếp** trong request path nếu có thể thay bằng cache/policy nội bộ.
16. **Đúng `admissionReviewVersions`**, `sideEffects`, response UID, timeout và handler idempotency.
17. **Hỗ trợ dry-run trung thực:** không tạo side effects với request dry-run.
18. **Thử cả allowed/denied/call errors** trong môi trường tách biệt, không fault-inject production.
19. **Phân biệt mutating và validating**, đặc biệt hậu quả khi injection bị bỏ qua.
20. **Cân nhắc ValidatingAdmissionPolicy/CEL** cho validation có thể làm trực tiếp trong API server.
21. **Rollout theo pha:** backend trước, scope hẹp, canary, metrics, rồi mở rộng.
22. **Kiểm thử controller flows:** Deployment rollout/undo, Job, namespace, custom resources và scale khi match.
23. **Cài monitor/alert:** latency, timeout, call failure, rejection, backend replicas/Ready endpoints.
24. **Bảo vệ quyền thay webhook config:** chỉ platform operator/CI được cập nhật resources cluster-scoped.
25. **Thiết kế break-glass được duyệt**, không xóa webhook toàn cluster theo thói quen.
26. **Có phương án hậu kiểm fail-open:** audit object đã đi qua khi webhook lỗi.
27. **Kiểm tra policy khi nâng cluster**, vì admission API/match semantics có thể thay đổi.
28. **Xem tác động giữa các webhook:** ordering, reinvocation, side effects và cumulative latency.
29. **Đo error budget và ứng phó incident:** phối hợp security, SRE và application owner.
30. **Ghi lại quyết định rủi ro:** vì sao dùng Fail/Ignore, timeout, scope, SLO và ngày review.

## 18. Bài tập tình huống và câu hỏi tự kiểm tra

### 18.1. Tình huống A — Webhook kiểm tra chữ ký image chết giữa rollout

Một validating webhook dùng `failurePolicy: Fail`, match `CREATE pods` trong namespace ứng dụng. Backend không có endpoint Ready.

**Câu hỏi:** lệnh `kubectl get pods` có luôn thất bại không? Deployment mới có thể tạo Pod không? Có nên đổi `Ignore` ngay?

**Gợi ý:** `GET` thường không đi qua admission webhook CREATE, vì vậy việc đọc có thể vẫn hoạt động. Nhưng Pod CREATE bị chặn và rollout/replacement không hoàn tất. Kiểm tra backend, Service/EndpointSlices, TLS, rules; khôi phục backend trước. Chỉ mở fail-open nếu security owner phê duyệt và có kế hoạch scan/hậu kiểm.

### 18.2. Tình huống B — Webhook trả deny dù `Ignore`

Một developer đặt `failurePolicy: Ignore` và nhận `Forbidden: image not allowed` ngay khi apply Pod.

**Câu hỏi:** cấu hình Ignore có lỗi không?

**Gợi ý:** không. Backend phản hồi `allowed:false` hợp lệ thì API server vẫn từ chối. `Ignore` chỉ liên quan lỗi không gọi/đánh giá webhook thành công.

### 18.3. Tình huống C — Timeout 30 giây khiến hệ thống “đứng”

Webhook kiểm tra metadata bằng cách gọi API bên ngoài chậm. Một số request tới backend mất 20–25 giây; webhook đặt `timeoutSeconds: 30` và `Fail`.

**Câu hỏi:** vì sao tăng timeout không phải giải pháp?

**Gợi ý:** nó khiến request giữ tài nguyên và latency tăng kéo dài; khi backend hỏng hoàn toàn, request có thể phải chờ lâu hơn trước khi fail. Cần giảm phụ thuộc external network, cache, HA, capacity, chọn deadline theo SLO và cân nhắc CEL cho validation đơn giản.

### 18.4. Tình huống D — Webhook tự chặn quá trình hồi phục

Webhook match mọi Pod CREATE và đặt Fail. Pod duy nhất của webhook bị xóa; controller không tạo được Pod thay thế.

**Câu hỏi:** vòng phụ thuộc ở đâu và cần sửa thiết kế nào?

**Gợi ý:** API server gọi chính webhook đang mất backend khi controller tạo Pod webhook mới. Cần scope/exemption an toàn cho đường phục hồi, RBAC bảo vệ ngoại lệ, nhiều replica, topology spread và runbook break-glass.

### 18.5. Tình huống E — VAP CEL trả false, failurePolicy Ignore

Một ValidatingAdmissionPolicy có expression kiểm tra label bắt buộc; expression chạy thành công và trả false. Binding dùng `validationActions: ["Deny"]`. Policy đặt `failurePolicy: Ignore`.

**Câu hỏi:** request có được tạo không?

**Gợi ý:** không. `Ignore` xử lý lỗi evaluation, không bỏ qua validation false hợp lệ khi action là Deny.

### 18.6. Tình huống F — Pod không được tạo nhưng Deployment được lưu

Webhook chỉ match `CREATE pods`; GitOps apply Deployment thành công nhưng ReplicaSet Events ghi lỗi gọi webhook.

**Câu hỏi:** vì sao không thấy Pod mới?

**Gợi ý:** admission chặn request CREATE Pod của controller, không nhất thiết chặn CREATE Deployment. Kiểm tra webhook Pod rules, backend, ReplicaSet Events và rollout status.

### 18.7. Tình huống G — Namespace selector có label tự sửa được

Webhook security chỉ match namespace có label `security/enforce=true`. Team ứng dụng có `patch namespaces` và xóa nhãn trước khi tạo Pod.

**Câu hỏi:** policy còn là ranh giới bảo mật đáng tin cậy không?

**Gợi ý:** không đủ. Label là dữ liệu điều khiển bởi principal có quyền sửa namespace, có thể trở thành đường né policy. Cần RBAC bảo vệ namespace metadata, admission enforce không dựa vào opt-in tenant tự chọn và review policy.

### 18.8. Bộ câu hỏi tự kiểm tra

1. Admission được xét trước hay sau authorization trong đường API request?
2. Mutating webhook khác validating webhook về khả năng sửa object như thế nào?
3. `failurePolicy` có hai giá trị quan trọng nào, và mặc định thông thường là gì?
4. Nếu webhook phản hồi `allowed:false` hợp lệ, `failurePolicy: Ignore` có cho request đi tiếp không?
5. Nếu webhook không có endpoint Ready và `failurePolicy: Fail`, request match sẽ ra sao?
6. Nếu cùng lỗi nhưng `Ignore`, API server có bỏ qua toàn bộ admission không?
7. `timeoutSeconds` tối thiểu/tối đa được Kubernetes admissionregistration v1 cho phép là bao nhiêu?
8. Timeout mặc định khi không khai báo thường là bao nhiêu giây?
9. `timeoutSeconds` là deadline của một webhook call hay mọi request từ client?
10. Tăng timeout có sửa được certificate SAN mismatch không?
11. Vì sao nhiều mutating webhooks có thể tăng độ trễ qua các lần gọi tuần tự hoặc reinvocation?
12. Vì sao một webhook chỉ match Pod CREATE vẫn có thể khiến Deployment rollout thất bại?
13. `GET/LIST` resource có nhất thiết đi qua webhook `CREATE pods` không?
14. Khi HPA muốn thay số replica, cần xem webhook match những subresources nào?
15. `namespaceSelector` có thể bị né như thế nào nếu tenant được sửa namespace labels?
16. Vì sao `objectSelector` không nên là lớp bảo vệ duy nhất cho policy security bắt buộc?
17. Một webhook `Fail` match cả Pod của chính backend có rủi ro vòng phụ thuộc ra sao?
18. `sideEffects: NoneOnDryRun` yêu cầu handler làm gì?
19. Server-side dry-run khác client-side dry-run ở bước admission như thế nào?
20. Vì sao server dry-run ConfigMap thành công không chứng minh mọi webhook trên cluster đều khỏe?
21. Vai trò của `clientConfig.service` và `caBundle` trong đường API server → webhook?
22. Một Service tồn tại nhưng không có EndpointSlice Ready có thể gây lỗi gì?
23. Vì sao tăng số replica không chữa được một CA bundle sai trên tất cả replica?
24. VAP/CEL có cần Service webhook HTTPS riêng không?
25. `failurePolicy` trong VAP xử lý loại lỗi nào?
26. Khi CEL expression trả false hợp lệ và binding dùng Deny, `Ignore` có bỏ qua lỗi đó không?
27. Tại sao một validating policy không được binding phù hợp sẽ không enforce như dự kiến?
28. Nêu ba điều cần làm trước khi đăng ký fail-closed webhook production.
29. Nêu hai hệ quả an ninh nếu webhook fail-open trong giai đoạn outage.
30. Nêu hai hệ quả availability nếu webhook fail-closed có backend không khỏe.
31. Vì sao phải quan sát cả admission latency và số Pod Ready/rollout status?
32. Tại sao không nên xóa tất cả ValidatingWebhookConfiguration khi gặp một lỗi gọi webhook?
33. Khi dry-run thất bại vì admission policy deny hợp lệ, có nên đổi failurePolicy không?
34. Làm thế nào phân biệt lỗi 401/403 RBAC với lỗi webhook TLS timeout?
35. Sau một giai đoạn fail-open, vì sao cần hậu kiểm object?

**Gợi ý đáp án:** (1) Sau authorization. (2) Mutating có thể patch object; validating chỉ allow/deny. (3) Fail/Ignore, thường mặc định Fail. (4) Không. (5) Request match thất bại. (6) Không, chỉ bỏ qua webhook lỗi và tiếp tục kiểm tra khác. (7) 1–30 giây. (8) 10 giây. (9) Một lời gọi webhook, còn deadline khác có thể kết thúc sớm. (10) Không. (11) Thời gian tích lũy/reinvocation. (12) Controller CREATE Pod bị admission chặn. (13) Không. (14) Exact resource/subresource, ví dụ deployments/scale nếu match. (15) Sửa/xóa nhãn opt-in. (16) Label object có thể do principal tạo kiểm soát. (17) Controller không tạo lại webhook Pod khi webhook đã hỏng. (18) Không tạo side effect khi dryRun=true. (19) Server dry-run tới API server và admission, client dry-run không thực hiện cùng đường server create. (20) Chỉ kiểm tra request match, không mọi webhook. (21) Xác định backend Service và trust TLS. (22) Unavailable/timeout/connect errors. (23) Lỗi cert/trust chung ở mọi backend. (24) Không. (25) Lỗi đánh giá policy CEL, không phải network webhook. (26) Không. (27) Binding chọn policy/actions/scope. (28) Backend+TLS khỏe, HA/readiness, scope/timeout/rollback đã review. (29) Request không được policy kiểm tra, object vi phạm đi vào cluster. (30) Chặn writes, cản rollout/recovery. (31) Đo cả control-plane và tác động workload. (32) Mở rộng lỗ hổng bảo mật và ảnh hưởng mọi tenant; cần sửa đúng nguyên nhân. (33) Không, sửa manifest/vi phạm hoặc quy trình exception. (34) Xem exact API error/message, webhook name, credential, Service/TLS và RBAC. (35) Xác định các object đi qua khi policy không được thực thi, xử lý vi phạm.

**Ghi nhớ:** **`failurePolicy` và `timeoutSeconds` là hai điều khiển có tác động trực tiếp tới tính sẵn sàng và bảo mật của Kubernetes API write path.** `Fail` chặn request match nếu webhook lỗi/timeout, bảo toàn ý định enforce nhưng có thể làm gián đoạn rollout, Job và phục hồi workload; `Ignore` bỏ qua **lỗi gọi webhook** để ưu tiên availability nhưng không bỏ qua một response `allowed:false` hợp lệ, và có thể tạo cửa sổ bỏ kiểm tra policy. `timeoutSeconds` có phạm vi **mỗi webhook call** (mặc định khoảng 10 giây, giới hạn 1–30 giây), không phải cách chữa backend/TLS hỏng. Hãy thu hẹp rules/selectors, bảo vệ đường tự phục hồi, triển khai webhook HA với TLS rotation và monitoring, cân nhắc **ValidatingAdmissionPolicy/CEL** khi phù hợp, thử **server-side dry-run lành tính** thay vì fault-inject cluster dùng chung và có runbook break-glass, rollback, hậu kiểm fail-open được phê duyệt.
