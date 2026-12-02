# Kiểm soát nhiều hệ thống tự động cùng tác động vào một tài nguyên

Trong một cluster, cùng một tài nguyên có thể bị nhiều hệ thống tự động thay đổi: GitOps đồng bộ manifest, CI/CD cập nhật image, HPA thay đổi số replica, Operator điều chỉnh cấu hình, autoscaler thêm node và người vận hành thực hiện lệnh khẩn cấp. Mỗi hệ thống có thể hoạt động đúng theo nhiệm vụ riêng, nhưng khi cùng ghi vào một trường hoặc cùng thực hiện một side effect, chúng có thể ghi đè lẫn nhau, tạo trạng thái dao động hoặc chạy một hành động nhiều lần.

Ví dụ, GitOps liên tục đặt Deployment về ba replica trong khi HPA muốn tăng lên tám replica. HPA tăng số Pod, nhưng vòng đồng bộ tiếp theo lại đưa số replica về ba. Cả hai controller đều khỏe, song hệ thống không đạt trạng thái mong muốn vì quyền sở hữu trường `spec.replicas` chưa được phân định.

Kiểm soát nhiều hệ thống cùng tác động vào tài nguyên đòi hỏi xác định ai sở hữu tài nguyên hoặc từng trường, cách phát hiện cập nhật cạnh tranh, cách tuần tự hóa thao tác khi cần và cách xử lý retry mà không lặp side effect. Kubernetes cung cấp một số cơ chế như `resourceVersion`, Server-Side Apply và Lease; ứng dụng và workflow còn có thể dùng transaction, compare-and-swap, idempotency key hoặc fencing token.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, nội dung này kết nối desired state, controller reconciliation, GitOps, autoscaling, Operator và các workflow triển khai. Mục tiêu là giúp người học thiết kế ranh giới sở hữu rõ ràng để nhiều automation có thể phối hợp mà không tranh quyền ghi hoặc làm hỏng trạng thái chung.

## 1. Vì sao nhiều automation có thể xung đột?

Một tài nguyên thường có nhiều tác nhân quan tâm:

- CI/CD cập nhật image hoặc phát hành phiên bản.
- GitOps controller đồng bộ manifest từ repository.
- HPA cập nhật số replica theo metric.
- Operator điều chỉnh cấu hình của ứng dụng theo custom resource.
- Cluster autoscaler hoặc node provisioner thay đổi capacity.
- Backup, migration hoặc maintenance job thao tác trên dữ liệu.
- Người vận hành chạy lệnh `kubectl`, Terraform hoặc công cụ quản trị.
- Một service khác gọi API để cập nhật cùng bản ghi hoặc tài nguyên ngoài cluster.

Xung đột có thể xuất hiện ở nhiều mức:

1. **Cùng tài nguyên:** hai automation cùng cập nhật một Deployment hoặc một bản ghi database.
2. **Cùng trường:** một hệ thống đổi `spec.replicas`, hệ thống khác cũng đổi trường đó.
3. **Cùng side effect:** hai Job cùng gửi một khoản thanh toán, tạo snapshot hoặc gửi notification.
4. **Cùng trạng thái ngoài cluster:** Kubernetes Operator và Terraform cùng quản lý một cloud resource.
5. **Cùng chuỗi phụ thuộc:** workflow A cập nhật Secret trong khi workflow B rollout workload dùng Secret đó.

~~~mermaid
flowchart TD
    A["GitOps controller"] --> R["Shared Deployment"]
    B["CI/CD pipeline"] --> R
    C["HPA controller"] --> R
    D["Operator"] --> R
    E["Human operator"] --> R
    R --> F["Observed cluster state"]
    F --> G{"Ownership and conflict policy"}
    G --> H["Single owner per field"]
    G --> I["CAS / resourceVersion"]
    G --> J["Lock / Lease / fencing"]
    G --> K["Idempotent operation"]
~~~

Một cập nhật thành công ở API server không có nghĩa workflow tổng thể đúng. Nếu các controller liên tục sửa qua lại, tài nguyên có thể vẫn tồn tại nhưng không hội tụ về trạng thái ổn định.

## 2. Lập bản đồ tài nguyên và quyền sở hữu

Trước khi chọn lock hoặc cơ chế retry, hãy xác định chính xác tài nguyên nào được chia sẻ và ai có quyền thay đổi từng phần.

### Ownership theo resource và field

Quyền sở hữu có thể được chia ở cấp tài nguyên hoặc cấp trường:

| Tài nguyên / trường | Chủ sở hữu đề xuất | Các hệ thống khác |
|---|---|---|
| Deployment image/tag | Release pipeline hoặc GitOps | Chỉ đọc/truy vấn |
| Deployment `spec.replicas` | HPA khi autoscaling được bật | GitOps không ghi đè giá trị runtime |
| Deployment Pod template | GitOps hoặc một release controller | Các công cụ khác tạo thay đổi qua nguồn sở hữu |
| Deployment status | Kubernetes Deployment controller | Không ghi trực tiếp |
| Service selector/port | GitOps hoặc platform owner | Ứng dụng tiêu thụ |
| HPA `spec` | GitOps/platform owner | HPA controller cập nhật trạng thái và scale target |
| PVC/PV binding status | Kubernetes/storage controller | Operator chỉ quản lý phần spec được giao |
| Database schema | Migration workflow | API runtime không chạy DDL tùy tiện |
| Một bản ghi nghiệp vụ | Transaction/service sở hữu aggregate | Consumer gửi command hoặc event |

Bảng này là hợp đồng vận hành. Cần ghi rõ owner, trường được phép ghi, nguồn sự thật (source of truth), cách thay đổi khẩn cấp và cách đưa thay đổi trở lại quy trình chuẩn.

### Một writer cho mỗi trường có thẩm quyền

Nguyên tắc hữu ích là **single writer per field**: một hệ thống có quyền quyết định giá trị có thẩm quyền của một trường tại một thời điểm. Các hệ thống khác có thể đề xuất thay đổi qua API hoặc repository của owner.

Điều này không có nghĩa toàn tài nguyên chỉ được một controller chạm vào. Kubernetes vốn có nhiều controller cập nhật các phần khác nhau của cùng object. Điều cần tránh là hai hệ thống cùng tuyên bố sở hữu một trường và liên tục ghi giá trị khác nhau.

### Phân biệt desired state và observed state

- **Desired state:** cấu hình mà người dùng hoặc controller khai báo muốn đạt được.
- **Observed state:** trạng thái hệ thống hiện đang quan sát được.
- **Status:** phần controller báo cáo tiến độ và kết quả reconcile.

Không nên để automation ghi trực tiếp vào `status` của controller khác hoặc đưa giá trị runtime do controller sở hữu trở lại nguồn desired state. Chia rõ spec/status và quyền sở hữu field giúp các vòng reconcile phối hợp.

## 3. Controller reconciliation và tính hội tụ

Kubernetes controller thường hoạt động theo vòng lặp:

1. Quan sát object và sự kiện thay đổi.
2. Đọc desired state cùng trạng thái thực tế.
3. Tính toán khác biệt.
4. Thực hiện hành động cần thiết.
5. Cập nhật status hoặc phát sinh sự kiện.
6. Reconcile lại khi có thay đổi hoặc retry.

Controller không nên giả định một event chỉ được gửi đúng một lần hoặc theo thứ tự tuyệt đối. Watch có thể bị ngắt; queue có thể đưa lại cùng key; một lần reconcile có thể chạy lại sau timeout dù lần trước đã thực hiện side effect.

### Reconcile phải idempotent

Một thao tác idempotent có thể chạy nhiều lần với cùng đầu vào mà kết quả cuối không bị nhân lên ngoài ý muốn. Ví dụ:

- Đảm bảo Service tồn tại với selector mong muốn.
- Đảm bảo một ConfigMap có nội dung xác định.
- Đảm bảo một child resource có tên ổn định.
- Cập nhật status nếu nội dung thực sự thay đổi.

Không nên tạo một resource mới với tên ngẫu nhiên mỗi lần reconcile, hoặc gửi notification mỗi lần controller nhìn thấy cùng một trạng thái.

### Desired state không nên bị nhiều vòng lặp kéo qua lại

Nếu GitOps đặt replicas=3 và một script khác đặt replicas=5, hai vòng lặp sẽ liên tục sửa nhau. Tăng retry hoặc tăng tần suất reconcile không giải quyết nguyên nhân. Cần phân định owner hoặc chuyển yêu cầu thay đổi qua một giao diện có thẩm quyền.

### Không dùng status làm nơi lưu ý định của người dùng

`status` thường dành cho controller báo cáo điều đã quan sát. Nếu một workflow ghi vào status của Operator để yêu cầu hành động, trong khi Operator cũng cập nhật status, dữ liệu có thể bị mất hoặc ghi đè. Hãy đưa ý định vào spec hoặc một custom resource/API riêng theo thiết kế của controller.

## 4. Optimistic concurrency với resourceVersion

Khi hai client cùng đọc một object, cả hai có thể dựa trên cùng một phiên bản cũ:

1. Client A đọc object ở version X.
2. Client B cũng đọc version X.
3. A cập nhật và server lưu version mới.
4. B gửi update dựa trên version X.
5. API server phát hiện B đang ghi trên bản cũ và có thể trả `409 Conflict`.

Đây là optimistic concurrency: không khóa trước; hệ thống phát hiện xung đột khi ghi.

### resourceVersion

Kubernetes gắn `metadata.resourceVersion` vào object để hỗ trợ concurrency và watch. Client nên coi giá trị này là token opaque, không tự parse, tăng hoặc so sánh như một số nguyên. Với update dựa trên object cũ, API server có thể từ chối nếu resourceVersion đã thay đổi.

Ví dụ cập nhật một object bằng read-modify-write:

~~~text
GET resource
  -> read current spec and metadata.resourceVersion
  -> compute desired change
  -> UPDATE using the version that was read
  -> if 409 Conflict: GET again, recompute, retry with backoff
~~~

Không nên retry cùng payload cũ sau `409 Conflict`. Cần đọc trạng thái mới, tính lại thay đổi và kiểm tra invariant trước khi ghi.

### Phân biệt resourceVersion và generation

- `resourceVersion` thay đổi khi object được cập nhật theo cơ chế API storage; nó hỗ trợ concurrency/watch.
- `generation` tăng khi phần spec thay đổi theo semantics của Kubernetes API.
- `status.observedGeneration` cho biết controller đã quan sát generation nào.

Không dùng `generation` thay cho optimistic concurrency token. Khi xác minh controller đã xử lý spec mới, so sánh `observedGeneration` với `generation`; khi xử lý ghi cạnh tranh, dùng cơ chế resourceVersion hoặc API patch phù hợp.

### Retry có giới hạn

Khi gặp conflict tạm thời:

- Đọc lại object mới nhất.
- Tính lại phần thay đổi dựa trên dữ liệu hiện tại.
- Giữ nguyên các field thuộc owner khác.
- Dùng exponential backoff và jitter.
- Giới hạn số lần retry hoặc deadline.
- Phát metric/log khi conflict lặp lại.

Nếu conflict xuất hiện liên tục, đó có thể là dấu hiệu ownership sai hoặc hai automation đang tranh cùng field. Không che giấu bằng retry vô hạn.

## 5. Server-Side Apply và field ownership

Server-Side Apply (SSA) cho phép client gửi cấu hình khai báo và API server theo dõi field manager nào sở hữu từng trường thông qua `metadata.managedFields`.

Mỗi manager nên có tên ổn định, phản ánh hệ thống quản lý, ví dụ `gitops-controller`, `platform-operator` hoặc `release-pipeline`.

Ví dụ:

~~~bash
kubectl apply --server-side --field-manager=gitops-controller -f deployment.yaml
~~~

Nếu manager khác đang sở hữu một trường và client muốn đặt giá trị xung đột, SSA có thể trả lỗi conflict. Điều này giúp phát hiện nhiều hệ thống cùng quản lý một field.

### Xử lý field conflict

Khi gặp conflict:

1. Xác định field cụ thể bị tranh chấp.
2. Kiểm tra `managedFields` để biết manager đang sở hữu field.
3. Xác định hệ thống nào nên là owner theo ownership matrix.
4. Chỉnh manifest hoặc cấu hình controller để chỉ owner ghi field đó.
5. Chỉ dùng force ownership khi có chủ đích chuyển giao quyền sở hữu và đã đánh giá tác động.

`--force-conflicts` có thể buộc takeover field ownership. Dùng tùy tiện có thể làm một controller khác mất quyền sở hữu và gây drift hoặc vòng lặp reconcile. Đây không phải cách sửa mặc định cho mọi lỗi apply.

### ManagedFields không phải cơ chế authorization

`managedFields` ghi nhận quyền sở hữu field trong Server-Side Apply; nó không thay thế RBAC. Một client có quyền update object vẫn cần được kiểm soát bằng authorization, admission và policy. Field manager name cũng không phải danh tính được xác thực.

## 6. Ví dụ xung đột giữa GitOps và HPA

Giả sử GitOps lưu Deployment với:

~~~yaml
spec:
  replicas: 3
~~~

HPA theo dõi CPU và muốn tăng replicas lên 8. HPA cập nhật scale subresource của Deployment. Ở lần đồng bộ tiếp theo, GitOps lại áp dụng replicas=3. Số Pod tăng giảm qua lại, dù HPA và GitOps đều báo reconcile thành công.

### Cách phân định

Khi HPA là owner của số replica:

- GitOps quản lý image, Pod template, labels, probes, resources và các field cấu hình khác.
- HPA quản lý số replica runtime qua scale subresource.
- Manifest GitOps không khai báo giá trị replicas cố định sau khi chuyển quyền sở hữu.
- Công cụ GitOps được cấu hình để không liên tục sửa drift ở trường replica theo cách trái với HPA.
- Thay đổi min/max hoặc metric target của HPA đi qua nguồn cấu hình do platform/GitOps quản lý.

Ví dụ HPA:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

Khi chuyển ownership, cần kiểm tra công cụ GitOps có đang giữ lại giá trị cũ trong last-applied state hoặc drift policy hay không. Xác nhận sau thay đổi rằng HPA có thể điều chỉnh replica và vòng đồng bộ GitOps không đưa giá trị về mức cũ.

### Không để hai autoscaler cùng quản lý một scale target

Tránh cấu hình HPA và một custom autoscaler khác cùng thay đổi scale subresource của một Deployment nếu không có cơ chế phối hợp rõ ràng. Nếu cần nhiều tín hiệu scaling, hợp nhất chúng trong một controller/autoscaling policy có thẩm quyền.

## 7. Lock, Lease và leader election

Optimistic concurrency phù hợp khi xung đột không thường xuyên. Khi một thao tác cần độc quyền trong một khoảng thời gian, có thể dùng lock hoặc lease.

### Pessimistic lock

Pessimistic locking giữ quyền truy cập độc quyền trước khi thực hiện thao tác. Ví dụ database có thể dùng row lock:

~~~sql
BEGIN;

SELECT resource_id, state
FROM shared_resource
WHERE resource_id = :resource_id
FOR UPDATE;

-- Validate current state and apply the change.
UPDATE shared_resource
SET state = :new_state
WHERE resource_id = :resource_id;

COMMIT;
~~~

Transaction giữ lock cho tới commit/rollback. Cần giữ transaction ngắn để tránh lock wait kéo dài, deadlock và giảm throughput. Không mở transaction rồi chờ một thao tác mạng chậm hoặc người dùng xác nhận.

### Distributed lock và lease

Khi nhiều process chạy trên nhiều node hoặc cluster, lock phải được lưu ở một hệ thống chia sẻ có semantics nhất quán. Lease thường có thời hạn: holder phải renew định kỳ; nếu không renew trước khi hết hạn, holder khác có thể nhận lease.

Lease hữu ích cho leader election của controller. Kubernetes cung cấp resource `Lease` trong API group `coordination.k8s.io`; nhiều thành phần dùng Lease để chọn một leader trong số các replica.

~~~yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: workflow-controller-leader
  namespace: platform-system
spec:
  holderIdentity: controller-pod-a
  leaseDurationSeconds: 30
  acquireTime: "2026-12-02T10:00:00Z"
  renewTime: "2026-12-02T10:00:20Z"
  leaseTransitions: 4
~~~

Đây là ví dụ cấu trúc để minh họa các trường Lease; trong thực tế nên dùng thư viện leader-election phù hợp của Kubernetes thay vì tự triển khai việc acquire/renew bằng cách ghi YAML thủ công.

### Lease không tự bảo vệ side effect bên ngoài

Một process có thể bị pause lâu hơn lease duration, mất kết nối API server nhưng vẫn tiếp tục chạy. Process khác nhận lease và trở thành leader; process cũ sau đó tỉnh lại và vẫn cố ghi vào database hoặc cloud API.

Vì vậy, lease chỉ giúp phối hợp holder theo thời gian và không tự ngăn một holder cũ thực hiện side effect sau khi mất quyền. Với tài nguyên quan trọng, cần thêm fencing token hoặc conditional write tại chính hệ thống đích.

### Fencing token

Fencing token là số thứ tự tăng đơn điệu do hệ thống có thẩm quyền cấp cho mỗi lần nhận quyền. Hệ thống đích lưu token lớn nhất đã chấp nhận và từ chối thao tác có token cũ hơn.

Ví dụ:

1. Worker A nhận token 41.
2. A bị pause, lease hết hạn.
3. Worker B nhận token 42 và ghi thành công.
4. A tỉnh lại, gửi lệnh với token 41.
5. Resource đích từ chối token 41 vì đã chấp nhận 42.

Điểm quan trọng là fencing chỉ hiệu quả nếu resource đích kiểm tra token trên mỗi thao tác ghi. Chỉ tạo một số token ở client rồi không kiểm tra ở nơi lưu dữ liệu thì không ngăn được stale writer.

### Leader election không thay thế idempotency

Leader election giảm số replica cùng chủ động thực hiện một nhiệm vụ. Nhưng failover, retry, network partition hoặc crash sau side effect vẫn có thể làm thao tác chạy lặp. Tác vụ cần có idempotency hoặc deduplication ngay cả khi chỉ có một leader dự kiến.

## 8. Idempotency và xử lý thao tác lặp

Trong hệ thống phân tán, timeout không cho biết chắc thao tác đã thất bại. Client có thể gửi request, server commit dữ liệu rồi mất response. Khi retry, server nhận cùng thao tác lần thứ hai.

### Idempotency key

Client tạo một key duy nhất cho một ý định nghiệp vụ và gửi key đó trong mọi lần retry. Server lưu kết quả theo key với unique constraint hoặc cơ chế tương đương.

Ví dụ bảng:

~~~sql
CREATE TABLE idempotency_record (
    idempotency_key TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    response_body JSONB,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Luồng xử lý:

1. Nhận request và idempotency key.
2. Tìm hoặc tạo record cho key bằng thao tác nguyên tử.
3. Nếu key đã hoàn tất với cùng request, trả lại kết quả đã lưu.
4. Nếu key được dùng lại với payload khác, từ chối conflict.
5. Nếu key đang xử lý, trả trạng thái phù hợp hoặc cho client retry sau.
6. Commit side effect và kết quả theo transaction hoặc workflow có thể phục hồi.

Không chỉ lưu key trong RAM của một Pod; request retry có thể đến Pod khác hoặc sau khi Pod được thay thế.

### Phân biệt idempotency và deduplication

- Idempotency đảm bảo lặp lại cùng một ý định không làm thay đổi kết quả ngoài ý muốn.
- Deduplication nhận diện và bỏ qua bản tin hoặc event đã xử lý.

Hai cơ chế thường đi cùng nhau. Consumer có thể lưu event ID với unique constraint trước khi áp dụng side effect.

### Không giả định exactly-once delivery

Queue và workflow phân tán thường cung cấp delivery ít nhất một lần (at-least-once) hoặc có thể phát lại sau lỗi. Thiết kế consumer theo hướng idempotent, dùng event ID và lưu checkpoint sau khi side effect được commit. Exactly-once ở một hệ thống cụ thể không tự mở rộng thành exactly-once giữa nhiều database, broker và API ngoài.

## 9. Transaction, Outbox và Saga

Nếu nhiều automation cùng thay đổi dữ liệu nghiệp vụ, transaction giúp giữ invariant trong một database.

### Transaction cho một tài nguyên

Nếu cập nhật nhiều bảng trong cùng database, gom các thay đổi cần nguyên tử vào một transaction. Dùng unique constraint, foreign key và CHECK constraint để bảo vệ invariant ngay cả khi nhiều process ghi đồng thời.

### Transactional outbox

Một service cần cập nhật database và phát event. Nếu commit database thành công nhưng publish event thất bại, hệ thống bị lệch. Nếu publish trước rồi transaction rollback, consumer nhận event cho thay đổi chưa tồn tại.

Transactional outbox ghi thay đổi nghiệp vụ và event vào cùng transaction:

~~~mermaid
flowchart TD
    A["Business request"] --> B["Database transaction"]
    B --> C["Update business row"]
    B --> D["Insert outbox event"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message broker"]
    G --> H["Idempotent consumer"]
~~~

Publisher có thể gửi lại event nếu crash sau publish nhưng trước khi đánh dấu đã gửi. Consumer cần deduplicate bằng event ID hoặc idempotent operation.

### Saga cho nhiều hệ thống

Khi workflow cập nhật nhiều service hoặc hệ thống ngoài, một transaction ACID chung thường không khả thi. Saga chia công việc thành các bước có commit riêng và có hành động bù trừ (compensation) khi bước sau thất bại.

Ví dụ tạo đơn:

1. Tạo order ở trạng thái Pending.
2. Reserve inventory.
3. Authorize payment.
4. Chuyển order sang Confirmed.
5. Nếu payment thất bại, release inventory và chuyển order sang Failed.

Mỗi bước cần idempotency key, trạng thái workflow có thể phục hồi, timeout và chính sách retry. Compensation không phải rollback vật lý hoàn hảo; nó là một hành động nghiệp vụ mới để đưa hệ thống về trạng thái chấp nhận được.

## 10. Phối hợp CI/CD, GitOps, Operator và Terraform

Một platform có thể có nhiều công cụ quản lý tài nguyên ở các lớp khác nhau. Cần phân định nguồn sự thật và tránh hai hệ thống cùng quản lý cùng một field hoặc external object.

| Hệ thống | Trách nhiệm phù hợp | Xung đột cần tránh |
|---|---|---|
| CI build pipeline | Build, test, ký và publish image bất biến | Nhiều pipeline publish cùng tag mutable |
| Release pipeline | Chọn image digest và khởi tạo release | Ghi trực tiếp các field do HPA/Operator sở hữu |
| GitOps | Desired state được review trong repository | Drift correction ghi đè runtime-owned field |
| HPA | Replica count theo metric | Cạnh tranh với manifest cố định replicas |
| Operator | Quản lý domain resource và child resources | Một Operator khác sửa cùng child field |
| Terraform | Hạ tầng cloud theo state và plan | Operator cũng quản lý cùng cloud resource |
| Người vận hành | Thao tác break-glass có audit | Thay đổi thủ công bị GitOps hoàn tác ngoài dự kiến |

### Immutable artifact

Build một image rồi promote cùng digest qua các môi trường. Không để nhiều pipeline ghi đè cùng tag như `latest` hoặc `stable` trong khi các Deployment đang tham chiếu tag đó. Digest bất biến giúp biết chính xác artifact nào được triển khai.

### Serialize release theo môi trường hoặc tài nguyên

Nếu hai release cùng thay đổi database schema hoặc một cluster shared, pipeline có thể dùng concurrency group/lock theo key như `production/orders-api` hoặc `production/database-migration`. Lock phải được giữ đúng phạm vi và có cơ chế giải phóng khi job bị hủy.

Không khóa toàn bộ pipeline nếu chỉ một database migration cần tuần tự hóa; lock quá rộng làm giảm throughput và tạo hàng đợi không cần thiết.

### Terraform và Operator

Tránh để Terraform và Kubernetes Operator cùng quản lý một external resource. Ví dụ, nếu Operator sở hữu cloud database được khai báo qua Custom Resource, Terraform không nên đồng thời sửa cùng thuộc tính database trong state riêng.

Nếu buộc phải chia sẻ, xác định rõ field/resource boundary, import state đúng cách và có quy trình chuyển ownership. Drift detection phải phân biệt thay đổi có chủ đích của owner khác với thay đổi trái phép.

## 11. Chọn cơ chế phối hợp phù hợp

Không phải mọi xung đột đều cần distributed lock. Chọn cơ chế theo tính chất tài nguyên và mức độ cạnh tranh.

| Tình huống | Cơ chế phù hợp | Lý do |
|---|---|---|
| Hai client cập nhật cùng object hiếm khi xảy ra | Optimistic concurrency / resourceVersion | Không cần giữ lock khi không có xung đột |
| Một field có owner rõ ràng | Single-writer + Server-Side Apply | Phát hiện manager tranh quyền sở hữu |
| Một controller cần một leader | Kubernetes Lease / leader election | Chọn một replica điều phối |
| Cập nhật nhiều row trong một database | Transaction và row lock | Bảo vệ invariant trong cùng database |
| Nhiều worker xử lý cùng key | Partitioning hoặc lock theo key + idempotency | Tuần tự hóa đúng phạm vi |
| Request có thể retry sau timeout | Idempotency key | Không lặp side effect |
| Một workflow cập nhật nhiều service | Outbox/Saga | Quản lý trạng thái qua nhiều commit |
| Hai hệ thống cùng quản lý cloud resource | Phân định ownership hoặc chuyển owner | Tránh drift và reconcile loop |

### Optimistic hay pessimistic?

Ưu tiên optimistic concurrency khi xung đột ít, thao tác ngắn và có thể tính lại. Dùng lock khi thao tác dài hoặc invariant không thể bảo vệ bằng CAS/transaction đơn giản. Với lock phân tán, phải xử lý lease expiry, stale holder và fencing.

### Chọn lock key đúng phạm vi

Lock quá rộng khiến các tài nguyên độc lập chặn nhau. Lock quá hẹp có thể bỏ sót invariant cần bảo vệ. Ví dụ:

- `cluster/prod-a` khóa mọi thay đổi trong cluster, thường quá rộng.
- `namespace/shop/deployment/orders-api` chỉ tuần tự hóa release Deployment đó.
- `database/orders/schema-migration` tuần tự hóa migration của database orders.
- `customer/12345` tuần tự hóa thao tác trên một aggregate cụ thể.

Key cần ổn định, có namespace rõ và được dùng nhất quán bởi mọi writer tham gia.

## 12. Xử lý conflict, retry và thất bại giữa chừng

Khi một workflow thất bại, cần biết nó dừng ở bước nào và liệu side effect đã xảy ra chưa.

### Ma trận xử lý

| Kết quả | Hành động |
|---|---|
| `409 Conflict` từ Kubernetes API | Đọc lại object, xác định field owner, tính lại thay đổi rồi retry có giới hạn |
| SSA field ownership conflict | Xác định owner; sửa ranh giới field hoặc chuyển giao có chủ đích |
| Lock đang được giữ | Chờ có giới hạn, báo trạng thái holder và retry với backoff |
| Lease hết hạn | Dừng side effect của holder cũ; kiểm tra fencing token ở resource đích |
| Timeout sau khi gửi request | Tra cứu idempotency key/trạng thái trước khi gửi lại |
| Duplicate event | Deduplicate bằng event ID hoặc unique constraint |
| Một bước Saga thất bại | Retry theo policy hoặc chạy compensation đã định nghĩa |
| Controller reconcile liên tục | Kiểm tra ownership, desired state và khác biệt spec/status |

### Exponential backoff và jitter

Khi nhiều worker cùng retry ngay lập tức, chúng có thể tạo một đợt tải mới lên API server hoặc database. Exponential backoff tăng dần thời gian chờ; jitter thêm độ ngẫu nhiên để các worker không đồng loạt retry.

Retry cần có:

- Số lần tối đa hoặc deadline.
- Phân loại lỗi transient và permanent.
- Không retry lỗi validation/authorization không thể tự hết.
- Idempotency cho thao tác có side effect.
- Log/metric cho số lần retry và nguyên nhân.

### Crash sau side effect

Một worker có thể commit database rồi crash trước khi ghi checkpoint. Lần chạy tiếp theo sẽ thấy công việc chưa hoàn tất và có thể làm lại. Đặt side effect và checkpoint trong cùng transaction nếu cùng database; nếu không, dùng idempotency key, outbox hoặc trạng thái workflow có thể đối soát.

## 13. Tránh deadlock và lock bị treo

Lock làm giảm concurrency và có thể tạo deadlock nếu nhiều actor giữ nhiều lock theo thứ tự khác nhau.

Các biện pháp:

- Luôn lấy nhiều lock theo cùng một thứ tự.
- Giữ critical section ngắn.
- Không gọi API mạng chậm khi đang giữ database transaction lock.
- Đặt timeout cho lock wait và transaction.
- Theo dõi lock holder, thời gian giữ và wait queue.
- Dùng lease có expiry cho process phân tán, nhưng kết hợp fencing nếu stale holder có thể ghi.
- Có quy trình giải phóng lock khi job bị hủy hoặc node chết.

Không xóa lock record thủ công chỉ vì thấy nó cũ. Trước hết xác minh holder đã dừng và cơ chế lease/expiry hoạt động đúng. Xóa nhầm lock đang được dùng có thể tạo hai writer đồng thời.

## 14. Quan sát và chẩn đoán tranh chấp

Để biết automation có đang tranh chấp, cần quan sát cả control plane và workflow.

### Kubernetes signals

- API error code `409 Conflict` theo resource, verb và client.
- SSA field ownership conflicts.
- `managedFields` thay đổi bất thường.
- Deployment generation và observedGeneration không hội tụ.
- Replica count dao động giữa nhiều giá trị.
- Controller reconcile error/retry tăng.
- Lease holder thay đổi liên tục hoặc renew thất bại.
- Events cho thấy patch/update lặp hoặc resource bị tạo/xóa nhiều lần.

### Workflow signals

- Lock wait duration và lock hold duration.
- Số lần acquire/renew/release thất bại.
- Fencing token bị từ chối do stale.
- Idempotency hit, duplicate event và request replay.
- Outbox backlog, consumer lag và retry count.
- Số lần Saga compensation.
- Số lần GitOps drift correction trên cùng field.

### Log có correlation

Mỗi workflow nên ghi:

- `workflow_id` hoặc `run_id`.
- `resource_key` đã chuẩn hóa.
- `actor`/field manager.
- `operation` và field được thay đổi.
- `resourceVersion` trước/sau nếu phù hợp.
- lock/lease owner và fencing token nếu có.
- idempotency key ở dạng không nhạy cảm hoặc tokenized.
- kết quả, retry count và error code.

Không ghi credential hoặc toàn bộ payload nhạy cảm để chẩn đoán conflict. Dùng resource ID và field path có kiểm soát.

## 15. Kiểm thử nhiều automation cùng tác động

Không chỉ test từng controller riêng lẻ. Cần kiểm tra hành vi khi chúng cùng chạy trên một tài nguyên hoặc cùng nhận một event.

### Concurrent update test

1. Tạo object có trạng thái ban đầu xác định.
2. Cho hai client đọc cùng resourceVersion.
3. Cùng gửi update với thay đổi khác nhau.
4. Xác minh một update thành công và update còn lại nhận conflict hoặc merge đúng theo API semantics.
5. Client thất bại đọc lại, tính lại và retry.
6. Kiểm tra invariant cuối cùng không bị vi phạm.

### Ownership test

- Chạy GitOps sync trong khi HPA scale.
- Xác minh GitOps không reset replica.
- Thay đổi field do Operator quản lý từ một client khác.
- Xác minh SSA phát hiện field conflict hoặc policy từ chối thay đổi.
- Xác minh status do controller quản lý không bị workflow khác ghi đè.

### Lease và fencing test

- Cho leader A nhận quyền và token N.
- Pause A quá lease duration.
- Cho leader B nhận quyền và token N+1.
- B thực hiện ghi.
- Resume A và thử ghi với token N.
- Xác minh resource đích từ chối thao tác stale của A.

### Idempotency và outbox test

- Gửi cùng request nhiều lần với cùng idempotency key.
- Crash worker sau side effect nhưng trước checkpoint.
- Replay cùng event từ broker.
- Xác minh chỉ có một kết quả nghiệp vụ và consumer có thể tiếp tục.

### Fault injection có kiểm soát

Thử API server timeout, network partition, worker restart, lock holder crash, Lease renewal failure và database failover trong môi trường test. Xác định trước blast radius, deadline, điều kiện dừng và cách phục hồi. Không tạo tranh chấp hoặc kill leader tùy tiện trên production.

## 16. Runbook khi phát hiện tài nguyên dao động

Giả sử số replica của `orders-api` liên tục đổi từ 3 lên 8 rồi quay về 3.

1. Ghi nhận thời điểm, resource name, namespace và giá trị dao động.
2. Kiểm tra Deployment, HPA và sự kiện cập nhật gần thời điểm đó.
3. Xác định automation nào đang ghi `spec.replicas`: GitOps, HPA, CI/CD hay script vận hành.
4. Kiểm tra GitOps source có khai báo replicas cố định không.
5. Kiểm tra HPA target, desired replicas và metrics.
6. Kiểm tra `managedFields` và manager có liên quan nếu dùng SSA.
7. Chọn owner cho trường replica; sửa manifest hoặc drift policy.
8. Đồng bộ lại một lần theo kế hoạch và quan sát qua nhiều chu kỳ reconcile.
9. Xác minh số replica hội tụ, Service endpoint ổn định và SLI dịch vụ đạt yêu cầu.
10. Ghi lại ownership matrix để tránh tái diễn.

Các lệnh quan sát:

~~~bash
kubectl get deployment orders-api -n shop -o yaml
kubectl get hpa orders-api -n shop -o yaml
kubectl describe hpa orders-api -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
kubectl rollout status deployment/orders-api -n shop --timeout=180s
~~~

Nếu nghi ngờ xung đột field ownership, xem `metadata.managedFields` trong output object và xác định manager tương ứng. Không dùng force ownership trước khi biết hệ thống nào cần giữ quyền.

## 17. Những nhầm lẫn thường gặp

**“Hai controller cùng sửa một object thì Kubernetes tự merge mọi thứ.”** API server có semantics update/patch/apply khác nhau. Hai vòng reconcile có thể ghi đè cùng field hoặc tạo drift kéo dài.

**“resourceVersion là số thứ tự có thể tự tăng.”** Đây là token opaque do API server quản lý. Client không được tự tạo hoặc diễn giải như integer.

**“409 Conflict thì gửi lại payload cũ.”** Payload dựa trên trạng thái cũ có thể ghi đè thay đổi mới. Cần đọc lại, tính lại và kiểm tra invariant.

**“managedFields quyết định ai có quyền update.”** managedFields là metadata ownership cho Server-Side Apply, không thay thế RBAC hoặc admission.

**“Force conflicts là cách sửa SSA conflict.”** Force có thể lấy quyền sở hữu field khỏi manager khác và gây thay đổi ngoài ý muốn. Cần xác định owner trước.

**“Có Lease là không thể có hai leader cùng ghi.”** Holder cũ có thể tiếp tục chạy sau khi lease hết hạn. Resource đích cần fencing hoặc conditional write để chặn stale operation.

**“Leader election bảo đảm task chỉ chạy một lần.”** Failover và retry vẫn có thể chạy lặp. Side effect phải idempotent hoặc có deduplication.

**“Retry giúp workflow tự phục hồi.”** Retry vô hạn có thể khuếch đại tải và che giấu ownership conflict. Cần giới hạn, backoff, phân loại lỗi và telemetry.

**“Exactly-once delivery giải quyết mọi duplicate.”** Exactly-once trong một broker hoặc transaction không tự bảo đảm exactly-once qua nhiều hệ thống. Dùng idempotency và transaction boundary phù hợp.

## 18. Checklist thiết kế workflow phối hợp

| Câu hỏi | Điều kiện cần có |
|---|---|
| Tài nguyên nào được chia sẻ? | Resource key và phạm vi được xác định rõ |
| Ai là owner? | Ownership matrix theo resource/field và source of truth |
| Có nhiều writer cho cùng field không? | Single writer hoặc cơ chế conflict được thiết kế rõ |
| Cập nhật cạnh tranh được phát hiện thế nào? | resourceVersion/CAS/SSA hoặc transaction |
| Có cần độc quyền trong một khoảng thời gian? | Lock/Lease với timeout, expiry và fencing khi cần |
| Retry có tạo side effect trùng không? | Idempotency key, deduplication hoặc outbox |
| Workflow crash giữa chừng thì sao? | Checkpoint, transaction boundary và compensation |
| Có thể quan sát tranh chấp không? | Conflict/retry/lock/leader metrics và correlated logs |
| Có test cạnh tranh không? | Concurrent update, stale leader, replay và controller overlap |
| Ai xử lý break-glass? | Quy trình override có audit và trả ownership về nguồn chuẩn |

## 19. Tự kiểm tra

1. Vì sao GitOps và HPA có thể làm số replica dao động dù cả hai đều reconcile thành công?
2. Phân biệt desired state, observed state và status trong một controller.
3. `resourceVersion` giúp phát hiện cập nhật cạnh tranh như thế nào?
4. Khi nhận `409 Conflict`, vì sao phải đọc lại và tính lại thay đổi?
5. Server-Side Apply dùng `managedFields` để làm gì? Nó khác RBAC ra sao?
6. Vì sao Lease không tự ngăn một leader cũ tiếp tục ghi sau khi lease hết hạn?
7. Fencing token phải được kiểm tra ở đâu để có tác dụng?
8. Phân biệt idempotency key, deduplication và leader election.
9. Transactional outbox xử lý vấn đề database commit và publish event không đồng thời như thế nào?
10. Hãy thiết kế ownership matrix cho một Deployment được GitOps quản lý và HPA autoscale.

Kiểm soát nhiều hệ thống tự động cùng tác động vào một tài nguyên bắt đầu bằng việc phân định quyền sở hữu theo resource và field. Kết hợp single-writer, optimistic concurrency, Server-Side Apply, lock/Lease có fencing khi cần, idempotency, transaction/outbox và observability giúp các workflow phối hợp có thể dự đoán, phục hồi sau lỗi và hội tụ về trạng thái mong muốn.
